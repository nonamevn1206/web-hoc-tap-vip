"""
Zopalish V24.3 Verification Suite:
  1. All 3 exam SQLite DBs: PRAGMA integrity_check == ok, 0 unquarantined Listening exams missing audio,
     all 13 repaired IDs (143..151, 164, 175..177) have structured recordings + audio_url + valid Qs,
     and id=376 remains quarantined.
  2. exam_publishing_gate rejects an injected missing-audio Listening exam (`media_integrity` fails).
  3. Classroom doc upload -> AI exam generation (including fast timeout fallback + schema guard) -> start -> submit/grade.
  4. Storage Care 2.0: ZopaCrawl temp/failed-download/quarantine cleanup, PROTECTED preservation, tombstone rollback,
     and `is_disk_low_for_ingestion` + ZopaCrawl Resource Guard (`disk_low`, `foreground_busy`).
  5. FastAPI server wiring: V24.3 release metadata, ZopaCrawl admin router RBAC, endpoint p95 <= 500ms,
     and playable listening-audio / TTS endpoints.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_TEST_TMP_DIR = Path(tempfile.mkdtemp(prefix="zopalish_v24_3_test_"))
os.environ.setdefault("OMNI_SKIP_PREWARM", "1")
os.environ["OMNI_USER_DB_PATH"] = str(_TEST_TMP_DIR / "v24_3_users.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend import auto_storage_care  # noqa: E402
from backend import exam_publishing_gate as epg  # noqa: E402
from backend import smart_classroom_v17  # noqa: E402
from backend import zopacrawl_integration  # noqa: E402
from backend.cloud_user_db import cloud_db  # noqa: E402
from backend.server import (  # noqa: E402
    ZOPALISH_BUILD_ID,
    ZOPALISH_RELEASE_TAG,
    _create_jwt,
    app,
)

TARGET_IDS = tuple(range(143, 152)) + (164, 175, 176, 177)


def test_1_databases_and_listening_audio() -> dict[str, object]:
    db_paths = {
        "omni_english.db": PROJECT_ROOT / "data" / "omni_english.db",
        "ultra_exam_bank.sqlite": PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite",
        "aptis_practice.sqlite": PROJECT_ROOT / "data" / "aptis_practice.sqlite",
    }
    summary: dict[str, object] = {}
    for db_name, db_path in db_paths.items():
        assert db_path.is_file(), f"Missing DB {db_path}"
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        integ = conn.execute("PRAGMA integrity_check").fetchone()[0]
        assert str(integ).lower() == "ok", f"{db_name} integrity_check={integ}"
        cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
        has_rev = "review_state" in cols

        rows = conn.execute("SELECT * FROM exam_sets ORDER BY id ASC").fetchall()
        active_listen = 0
        listen_no_audio = []
        for r in rows:
            eid = int(r["id"])
            skill = str(r["skill"] or "").lower()
            title = str(r["title"] or "").lower()
            rev = str(r["review_state"] or "verified") if has_rev else "verified"
            cj = json.loads(r["content_json"] or "{}") if r["content_json"] else {}
            qj = json.loads(r["questions_json"] or "[]") if r["questions_json"] else []

            is_unq = (
                rev == "verified"
                and not cj.get("quarantined")
                and not cj.get("quarantined_v52")
                and not (db_name == "omni_english.db" and eid in epg.LEGACY_EXCLUDED_IDS)
            )
            is_listen = ("listen" in skill) or ("mix" in skill) or ("listening" in title)
            au = str(cj.get("audio_url") or cj.get("audio") or "").strip()
            recs = cj.get("recordings") or []
            has_rec_url = isinstance(recs, list) and any(
                isinstance(x, dict) and str(x.get("url") or x.get("audio_url") or "").strip()
                for x in recs
            )
            q_has_au = any(isinstance(q, dict) and str(q.get("audio_url") or "").strip() for q in qj)
            playable = bool(au or has_rec_url or q_has_au)
            if is_unq and is_listen:
                active_listen += 1
                if not playable:
                    listen_no_audio.append(eid)

            if db_name == "omni_english.db" and eid in TARGET_IDS:
                assert au, f"Target exam {eid} missing top-level audio_url"
                assert has_rec_url, f"Target exam {eid} missing structured recordings url"
                assert cj.get("transcript"), f"Target exam {eid} missing transcript"
                assert len(qj) > 0, f"Target exam {eid} has 0 questions"
                for q in qj:
                    assert epg._check_answer_validity(q), f"Target exam {eid} invalid question {q.get('id')}"

            if db_name == "omni_english.db" and eid == 376:
                assert cj.get("quarantined") and str(rev).startswith("quarantined"), "id=376 must remain quarantined"

        conn.close()
        assert len(listen_no_audio) == 0, f"{db_name} has missing audio listening exams: {listen_no_audio}"
        summary[db_name] = {"integrity": "ok", "active_listening": active_listen, "listen_no_audio": 0}
    return summary


def test_2_publishing_gate_rejects_broken_listening() -> None:
    broken_content = {
        "variant": "toeic-lr",
        "completeness_tier": "mini_test",
        "question_count": 1,
        "official_q_count": 1,
    }
    broken_questions = [
        {
            "id": "q1",
            "part": 2,
            "prompt": "Where is the meeting room?",
            "options": ["On the second floor.", "At 3 PM.", "Yes, I did."],
            "answer": "On the second floor.",
            "answer_index": 0,
            "explanation_vi": "Trả lời câu hỏi Where.",
        }
    ]
    report = epg.evaluate_exam_gate(
        exam_id=999999,
        db_name="omni_english.db",
        slug="broken-listening-test",
        exam_type="TOEIC",
        skill="Listening",
        title="TOEIC Listening Mini Practice #99 (1 câu)",
        review_state="verified",
        content=broken_content,
        questions=broken_questions,
        check_assets_on_disk=False,
    )
    assert not report.passed_hard_gate, "Broken missing-audio listening exam should fail hard gate"
    assert "media_integrity" in report.failed_codes, f"Expected media_integrity in {report.failed_codes}"


def _seed_v24_3_test_users() -> tuple[str, str, str]:
    teacher_id = "u_v24_3_teacher"
    student_id = "u_v24_3_student"
    admin_id = "u_v24_3_admin"

    async def _seed_users() -> None:
        await cloud_db.init()
        await cloud_db.ensure_user(teacher_id)
        await cloud_db.ensure_user(student_id)
        await cloud_db.ensure_user(admin_id)
        await cloud_db.execute("UPDATE users SET role='teacher', plan='promax' WHERE id=?", (teacher_id,))
        await cloud_db.execute("UPDATE users SET role='student' WHERE id=?", (student_id,))
        await cloud_db.execute("UPDATE users SET role='admin', plan='promax' WHERE id=?", (admin_id,))
        await cloud_db.close()

    asyncio.run(_seed_users())
    return teacher_id, student_id, admin_id


def test_3_classroom_doc_to_exam_and_submit(client: TestClient, teacher_id: str, student_id: str) -> dict[str, object]:
    t_tok = _create_jwt(teacher_id, teacher_id, "teacher")
    s_tok = _create_jwt(student_id, student_id, "student")
    t_hdr = {"Authorization": f"Bearer {t_tok}"}
    s_hdr = {"Authorization": f"Bearer {s_tok}"}

    r_cls = client.post(
        "/api/v17/classrooms",
        headers=t_hdr,
        json={"name": "V24.3 Automated Exam Classroom", "cefr_level": "B2"},
    )
    assert r_cls.status_code == 200, r_cls.text
    cls_data = r_cls.json()["classroom"]
    cid = int(cls_data["id"])
    join_code = cls_data["code"]

    r_join = client.post("/api/v17/classrooms/join", headers=s_hdr, json={"code": join_code})
    assert r_join.status_code == 200, r_join.text

    sample_doc = (
        "Photosynthesis converts solar energy into chemical energy inside chloroplasts. "
        "Mitochondria generate adenosine triphosphate through cellular respiration in eukaryotic cells. "
        "Enzymes accelerate biochemical reactions by lowering activation energy barriers. "
        "Ribosomes translate messenger RNA sequences into polypeptide chains during protein synthesis. "
        "Osmosis moves water molecules across semipermeable membranes toward higher solute concentrations."
    ).encode("utf-8")
    r_up = client.post(
        f"/api/v17/classrooms/{cid}/documents",
        headers=t_hdr,
        files={"file": ("biology_notes.txt", sample_doc, "text/plain")},
    )
    assert r_up.status_code == 200, r_up.text
    doc_id = int(r_up.json()["document"]["id"])

    # Verify fast deterministic fallback when remote LLM is slow/times out
    async def _slow_llm(*args, **kwargs):
        await asyncio.sleep(5.0)
        return None, "mock_slow", "timeout"

    t0 = time.perf_counter()
    with patch.dict(os.environ, {"CLASSROOM_LLM_TIMEOUT_SEC": "2.0"}):
        with patch.object(smart_classroom_v17._CTX["ai"], "_call_cloud_llm_json", side_effect=_slow_llm):
            r_gen = client.post(
                f"/api/v17/classrooms/{cid}/exams/generate",
                headers=t_hdr,
                json={
                    "title": "Biology Unit 1 Quiz",
                    "prompt": "Tạo đề kiểm tra 5 câu gồm trắc nghiệm, đúng/sai, điền từ và tự luận",
                    "document_ids": [doc_id],
                    "question_count": 5,
                    "question_types": ["mcq_single", "true_false", "fill_blank", "essay"],
                    "publish": True,
                    "publish_answers": True,
                },
            )
    gen_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    assert r_gen.status_code == 200, r_gen.text
    gen_body = r_gen.json()
    qs = gen_body["questions"]
    assert len(qs) == 5, f"Expected 5 questions, got {len(qs)}"
    assert gen_body["validation"]["valid"] is True, gen_body["validation"]
    assert gen_ms < 5000.0, f"Generation took too long despite timeout guard: {gen_ms}ms"

    aid = int(gen_body["assessment"]["id"])
    r_start = client.post(f"/api/v17/exams/{aid}/start", headers=s_hdr)
    assert r_start.status_code == 200, r_start.text
    att_id = int(r_start.json()["attempt_id"])

    answers = {}
    for q in qs:
        if q["type"] == "essay":
            answers[q["id"]] = "Photosynthesis and cellular respiration transform energy inside cells."
        else:
            answers[q["id"]] = q["correct_answer"]

    r_sub = client.post(
        f"/api/v17/exams/attempts/{att_id}/submit",
        headers=s_hdr,
        json={"answers": answers},
    )
    assert r_sub.status_code == 200, r_sub.text
    sub_body = r_sub.json()
    assert sub_body["ok"] is True
    assert float(sub_body["objective_score"]) > 0.0
    assert float(sub_body["objective_score"]) <= float(sub_body["max_score"])
    return {"gen_ms": gen_ms, "questions": len(qs), "objective_score": sub_body["objective_score"]}


def test_4_storage_care_and_resource_guard() -> dict[str, object]:
    low_normal, info_normal = auto_storage_care.is_disk_low_for_ingestion(min_free_mb=250)
    assert isinstance(low_normal, bool) and "free_mb" in info_normal

    fake_usage = shutil._ntuple_diskusage(1024 * 1024 * 1000, 1024 * 1024 * 900, 1024 * 1024 * 100)
    with patch("backend.auto_storage_care.shutil.disk_usage", return_value=fake_usage):
        low_sim, info_sim = auto_storage_care.is_disk_low_for_ingestion(min_free_mb=250)
        assert low_sim is True and info_sim["reason"] == "low_disk_free"
        guard = zopacrawl_integration.evaluate_resource_guard(active_until=int(time.time()) + 60, db_enabled=True)
        assert guard["paused"] is True and "disk_low" in guard["reasons"]

    # Foreground busy protection
    zopacrawl_integration.set_active_foreground_busy(1)
    try:
        guard_busy = zopacrawl_integration.evaluate_resource_guard(active_until=int(time.time()) + 60, db_enabled=True)
        assert guard_busy["paused"] is True and "foreground_busy" in guard_busy["reasons"]
    finally:
        zopacrawl_integration.set_active_foreground_busy(-1)

    # Safe cleanup + tombstone rollback on ZopaCrawl temp & failed downloads
    auto_storage_care.CACHE_ZOPACRAWL_DIR.mkdir(parents=True, exist_ok=True)
    auto_storage_care.CACHE_FAILED_DL_DIR.mkdir(parents=True, exist_ok=True)
    tmp_zc = auto_storage_care.CACHE_ZOPACRAWL_DIR / "zopacrawl_tmp_expired_test.txt"
    failed_dl = auto_storage_care.CACHE_FAILED_DL_DIR / "bad_download.failed"
    tmp_zc.write_text("expired zopacrawl cache", encoding="utf-8")
    failed_dl.write_text("failed download artifact", encoding="utf-8")
    old_ts = time.time() - 48 * 3600
    os.utime(tmp_zc, (old_ts, old_ts))

    async def _run_cleanup_and_rollback() -> dict[str, object]:
        try:
            res = await auto_storage_care.run_storage_care_v24_cleanup(
                dry_run=False,
                include_tiers=["REGENERABLE", "QUARANTINE"],
                ttl_overrides={"zopacrawl_ttl_hours": 12, "temp_ttl_hours": 24, "quarantine_ttl_hours": 0},
                actor_id="test_v24_3",
                stage_rollback=True,
            )
            assert not tmp_zc.exists(), "Expired zopacrawl temp cache should be cleaned"
            assert not failed_dl.exists(), "Failed download quarantine artifact should be cleaned"
            dl_tomb = next((t for t in res["tombstones"] if t["path"] == str(failed_dl)), None)
            assert dl_tomb is not None, "Tombstone missing for failed_dl"
            rb = await auto_storage_care.rollback_storage_tombstone(dl_tomb["tombstone_id"])
            assert rb["ok"] is True and failed_dl.is_file(), "Rollback must restore failed_dl"
            failed_dl.unlink(missing_ok=True)
            return {"deleted_count": res["deleted_count"], "bytes_freed": res["bytes_freed"]}
        finally:
            await cloud_db.close()

    return asyncio.run(_run_cleanup_and_rollback())


def test_5_server_endpoints_and_audio(client: TestClient, admin_id: str) -> dict[str, object]:
    assert ZOPALISH_RELEASE_TAG.startswith(("ZOPALISH-V24.", "ZOPALISH-V25."))
    assert ZOPALISH_BUILD_ID.startswith(("ZOPALISH-V24.", "ZOPALISH-V25."))

    rh = client.get("/health")
    assert rh.status_code == 200
    assert rh.json()["release_tag"] == ZOPALISH_RELEASE_TAG
    assert rh.json()["build_id"] == ZOPALISH_BUILD_ID

    # Admin ZopaCrawl RBAC
    assert client.get("/api/v24/admin/zopacrawl/status").status_code == 401
    admin_tok = _create_jwt(admin_id, admin_id, "admin")
    r_adm = client.get("/api/v24/admin/zopacrawl/status", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_adm.status_code == 200, r_adm.text

    # Latency p95 check on hot interactive endpoints
    p95_map: dict[str, float] = {}
    for ep in ("/api/exams?exam_type=IELTS&page=1&page_size=20", "/api/v17/cefr/matrix", "/api/music/tracks"):
        times: list[float] = []
        for _ in range(15):
            t0 = time.perf_counter()
            resp = client.get(ep)
            times.append((time.perf_counter() - t0) * 1000.0)
            assert resp.status_code == 200, f"{ep} -> {resp.status_code}"
        times.sort()
        p95 = round(times[int(len(times) * 0.95) - 1], 2)
        p95_map[ep] = p95
        assert p95 <= 500.0, f"{ep} p95={p95}ms > 500ms"

    # Playable repaired listening audio & TTS endpoints
    for eid in (143, 175):
        ra = client.get(f"/api/exams/listening-audio/{eid}")
        assert ra.status_code == 200, f"listening-audio/{eid} -> {ra.status_code}"
        assert len(ra.content) > 256, f"listening-audio/{eid} returned empty audio"

    for tts_ep in ("/api/audio/tts?text=Hello+world&accent=US", "/api/tts?text=Hello+world&accent=UK"):
        rt = client.get(tts_ep)
        assert rt.status_code == 200, f"{tts_ep} -> {rt.status_code}"
        assert len(rt.content) > 256, f"{tts_ep} returned empty audio"

    return {"p95_ms": p95_map}


def main() -> None:
    try:
        r1 = test_1_databases_and_listening_audio()
        test_2_publishing_gate_rejects_broken_listening()
        teacher_id, student_id, admin_id = _seed_v24_3_test_users()
        with TestClient(app) as client:
            r3 = test_3_classroom_doc_to_exam_and_submit(client, teacher_id, student_id)
            r5 = test_5_server_endpoints_and_audio(client, admin_id)
        r4 = test_4_storage_care_and_resource_guard()

        print(
            json.dumps(
                {
                    "ok": True,
                    "dbs": r1,
                    "gate_rejects_broken_listening": True,
                    "classroom": r3,
                    "storage_care": r4,
                    "server": r5,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    finally:
        shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
