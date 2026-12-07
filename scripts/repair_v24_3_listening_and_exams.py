"""
Zopalish V24.3 Listening Exams & Media Integrity Repair Script.

Repairs all 13 target exams in `data/omni_english.db` (`id=143..151, 164, 175..177`):
  - Populates structured `recordings` and `transcript` via `exam_publishing_gate.build_structured_recordings`.
  - Populates playable top-level `audio_url` (`/api/exams/listening-audio/{id}`) and per-recording
    `/api/audio/tts?text=...&accent=...` URLs matching each segment's transcript and accent.
  - Verifies every question/answer passes `exam_publishing_gate._check_answer_validity` and syncs
    `question_count` / `official_q_count`.
  - Fixes mislabeled title on `id=164` (`skill='grammar_vocab'`) while also populating its
    structured audio pronunciation `recordings` / `audio_url`.
  - Preserves `id=376` quarantined (`quarantined=True`, `review_state='quarantined_legacy'`).
  - Audits all 3 exam SQLite DBs (`omni_english.db`, `ultra_exam_bank.sqlite`, `aptis_practice.sqlite`)
    for `listen_no_audio == 0` and `PRAGMA integrity_check == 'ok'`.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import exam_publishing_gate as epg  # noqa: E402

DATA_DIR = PROJECT_ROOT / "data"
DB_PATHS: dict[str, Path] = {
    "omni_english.db": DATA_DIR / "omni_english.db",
    "ultra_exam_bank.sqlite": DATA_DIR / "ultra_exam_bank.sqlite",
    "aptis_practice.sqlite": DATA_DIR / "aptis_practice.sqlite",
}
TARGET_EXAM_IDS: tuple[int, ...] = tuple(range(143, 152)) + (164, 175, 176, 177)
PRESERVED_QUARANTINED_ID = 376


def _check_integrity(conn: sqlite3.Connection, label: str) -> str:
    row = conn.execute("PRAGMA integrity_check").fetchone()
    res = str(row[0]) if row else "unknown"
    if res.lower() != "ok":
        raise RuntimeError(f"SQLite integrity_check failed for {label}: {res}")
    return res


def _build_gv164_transcript(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build deterministic UK-accent study audio transcript segments from core items of exam 164."""
    lines: list[str] = []
    seen: set[str] = set()
    for q in questions:
        if not isinstance(q, dict):
            continue
        prompt = epg.sanitize_exam_text(str(q.get("prompt") or q.get("question") or "")).strip()
        ans = str(q.get("answer") or "").strip()
        if not prompt:
            continue
        clean_prompt = prompt.lstrip("0123456789. ")
        if clean_prompt in seen:
            continue
        seen.add(clean_prompt)
        snippet = f"{clean_prompt} Answer: {ans}." if ans else clean_prompt
        lines.append(snippet)
        if len(lines) >= 6:
            break
    if not lines:
        lines = ["Aptis Core Grammar and Vocabulary Practice."]
    return [
        {
            "speaker": "Part 1 · Core Grammar & Vocabulary",
            "accent": "UK",
            "part": 1,
            "task": 1,
            "text": " ".join(lines),
        }
    ]


def repair_target_listening_exams(conn: sqlite3.Connection) -> dict[str, Any]:
    repaired_ids: list[int] = []
    invalid_questions: dict[int, int] = {}

    for eid in TARGET_EXAM_IDS:
        row = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (eid,)).fetchone()
        if not row:
            raise RuntimeError(f"Target exam id={eid} not found in omni_english.db")

        exam_type = str(row["exam_type"] or "").strip()
        skill = str(row["skill"] or "").strip()
        title = str(row["title"] or "").strip()
        cj = json.loads(row["content_json"] or "{}")
        qj = json.loads(row["questions_json"] or "[]")
        if not isinstance(cj, dict):
            cj = {}
        if not isinstance(qj, list):
            qj = []

        # Validate/normalize question answer keys
        bad_cnt = 0
        for q in qj:
            if isinstance(q, dict) and not epg._check_answer_validity(q):
                bad_cnt += 1
        if bad_cnt:
            invalid_questions[eid] = bad_cnt

        if eid == 164:
            if skill.lower() == "grammar_vocab" and "listening" in title.lower():
                title = title.replace("Aptis Listening", "Aptis Grammar & Vocabulary")
            if not (cj.get("transcript") or cj.get("audio_script") or cj.get("segments")):
                cj["transcript"] = _build_gv164_transcript(qj)

        # Clear any empty audio_url before calling build_structured_recordings so each recording gets
        # a transcript- and accent-matched playable /api/audio/tts URL.
        if not str(cj.get("audio_url") or "").strip():
            cj.pop("audio_url", None)

        recs, norm_tr = epg.build_structured_recordings(cj, qj, exam_type, title)
        if not recs:
            raise RuntimeError(f"Failed to build structured recordings for exam id={eid}")

        cj["recordings"] = recs
        if norm_tr:
            cj["transcript"] = norm_tr
        cj["audio_url"] = f"/api/exams/listening-audio/{eid}"
        cj["audio_provenance"] = cj.get("audio_provenance") or "zopalish_tts_transcript_matched_v24_3"
        cj["question_count"] = len(qj)
        cj["official_q_count"] = len(qj)

        conn.execute(
            "UPDATE exam_sets SET title = ?, content_json = ?, questions_json = ? WHERE id = ?",
            (title, json.dumps(cj, ensure_ascii=False), json.dumps(qj, ensure_ascii=False), eid),
        )
        repaired_ids.append(eid)

    # Verify id=376 preserved quarantined
    r376 = conn.execute("SELECT id, review_state, content_json FROM exam_sets WHERE id = ?", (PRESERVED_QUARANTINED_ID,)).fetchone()
    if not r376:
        raise RuntimeError("Exam id=376 missing from omni_english.db")
    cj376 = json.loads(r376["content_json"] or "{}")
    q376_preserved = bool(cj376.get("quarantined")) and str(r376["review_state"] or "").startswith("quarantined")
    if not q376_preserved:
        raise RuntimeError(f"Exam id=376 quarantine state unexpectedly altered: {r376['review_state']}")

    return {
        "repaired_ids": repaired_ids,
        "repaired_count": len(repaired_ids),
        "invalid_questions": invalid_questions,
        "id_376_quarantined_preserved": q376_preserved,
    }


def audit_listening_audio_across_dbs() -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for db_name, db_path in DB_PATHS.items():
        if not db_path.is_file():
            continue
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        integrity = _check_integrity(conn, f"{db_name}:audit")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
        has_rev = "review_state" in cols

        rows = conn.execute("SELECT * FROM exam_sets ORDER BY id ASC").fetchall()
        active_listening_total = 0
        active_missing_audio: list[int] = []
        target_missing_audio: list[int] = []

        for r in rows:
            eid = int(r["id"])
            skill = str(r["skill"] or "").lower()
            title = str(r["title"] or "").lower()
            rev = str(r["review_state"] or "verified") if has_rev else "verified"
            cj = json.loads(r["content_json"] or "{}") if r["content_json"] else {}
            qj = json.loads(r["questions_json"] or "[]") if r["questions_json"] else []

            is_unquarantined = (
                rev == "verified"
                and not cj.get("quarantined")
                and not cj.get("quarantined_v52")
                and not (db_name == "omni_english.db" and eid in epg.LEGACY_EXCLUDED_IDS)
            )
            is_listening = ("listen" in skill) or ("mix" in skill) or ("listening" in title)

            au = str(cj.get("audio_url") or cj.get("audio") or "").strip()
            recs = cj.get("recordings") or []
            has_rec_url = isinstance(recs, list) and any(
                isinstance(x, dict) and str(x.get("url") or x.get("audio_url") or "").strip()
                for x in recs
            )
            q_has_au = any(isinstance(q, dict) and str(q.get("audio_url") or "").strip() for q in qj)
            has_playable = bool(au and has_rec_url) if db_name == "omni_english.db" and eid in TARGET_EXAM_IDS else bool(au or has_rec_url or q_has_au)

            if is_unquarantined and is_listening:
                active_listening_total += 1
                if not has_playable:
                    active_missing_audio.append(eid)

            if db_name == "omni_english.db" and eid in TARGET_EXAM_IDS and not has_playable:
                target_missing_audio.append(eid)

        conn.close()
        summary[db_name] = {
            "integrity": integrity,
            "active_listening_total": active_listening_total,
            "listen_no_audio": len(active_missing_audio),
            "active_missing_audio_ids": active_missing_audio,
            "target_missing_audio_ids": target_missing_audio,
        }
    return summary


def main() -> None:
    omni_path = DB_PATHS["omni_english.db"]
    conn = sqlite3.connect(str(omni_path))
    conn.row_factory = sqlite3.Row
    _check_integrity(conn, "omni_english.db:before")
    repair_res = repair_target_listening_exams(conn)
    conn.commit()
    _check_integrity(conn, "omni_english.db:after")
    conn.close()

    audit_res = audit_listening_audio_across_dbs()
    total_missing = sum(v["listen_no_audio"] for v in audit_res.values()) + len(
        audit_res.get("omni_english.db", {}).get("target_missing_audio_ids", [])
    )
    out = {
        "ok": total_missing == 0 and not repair_res["invalid_questions"] and repair_res["id_376_quarantined_preserved"],
        "repair": repair_res,
        "audit": audit_res,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if not out["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
