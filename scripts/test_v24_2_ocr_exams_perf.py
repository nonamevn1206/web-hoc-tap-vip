"""
Zopalish V24.2 Verification Suite:
  - Text PDF, Scanned PDF (<40 char pages), Multi-page Hybrid PDF, Table & EN/VI layout
  - Real 36MB+ PDF Streaming Chunked Upload (Classroom & Scanner) + >64MB 413 rejection
  - Cancel & Retry/Resume, SHA-256 + OCR_ENGINE_VERSION cache hit
  - Chapter / Page-Range AI exam generation + AI_GENERATE -> VERIFY -> COMPLETE stages
  - Strict Private Classroom RBAC (401/403) & Scanner job isolation (403)
  - Exam DB Repair (id=5, 100001, 31, 233, 0 empty verified), Paginated /api/exams perf,
    Rubric + error-feedback grading on /api/exams/{id}/submit, /assets/mascot, companion themes.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _build_pdf_pages_bytes(pages_text: list[str], *, pad_target_bytes: int = 0) -> bytes:
    """Build a valid multi-page PDF 1.4 using pure Python (optionally padded with PDF comments to >= pad_target_bytes)."""
    objs: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_obj_ids: list[int] = []
    # Placeholder for 2 (Pages) and 3 (Font)
    objs.append(b"")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    next_id = 4
    for ptxt in pages_text:
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_obj_ids.append(page_id)

        ops = [b"BT", b"/F1 11 Tf", b"48 750 Td"]
        for line in ptxt.splitlines() or [""]:
            safe = line.encode("latin-1", errors="replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            ops.append(b"(" + safe + b") Tj")
            ops.append(b"0 -15 Td")
        ops.append(b"ET")
        stream_data = b"\n".join(ops)

        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_dict = f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii") + stream_data + b"\nendstream"
        objs.append(page_dict)
        objs.append(content_dict)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objs[1] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>".encode("ascii")

    out = bytearray(b"%PDF-1.4\n")
    if pad_target_bytes > 0:
        # Add harmless PDF comment lines to reach realistic multi-MB size without corrupting PDF structure
        pad_line = b"% ZOPALISH_V24_2_STREAM_PAYLOAD_" + (b"X" * 960) + b"\n"
        while len(out) < pad_target_bytes:
            out.extend(pad_line)

    offsets: list[int] = [0]
    for idx, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def _stream_upload_classroom(
    client: TestClient,
    headers: dict[str, str],
    cid: int,
    filename: str,
    pdf_bytes: bytes,
    *,
    chunk_size: int = 2 * 1024 * 1024,
) -> dict:
    init_r = client.post(
        f"/api/v17/classrooms/{cid}/documents/upload/init",
        headers=headers,
        json={"filename": filename, "total_bytes": len(pdf_bytes), "mime_type": "application/pdf", "chunk_size": chunk_size},
    )
    assert init_r.status_code == 200, init_r.text
    job = init_r.json()["job"]
    job_id = job["job_id"]

    total_chunks = max(1, (len(pdf_bytes) + chunk_size - 1) // chunk_size)
    for idx in range(total_chunks):
        start = idx * chunk_size
        end = min(len(pdf_bytes), start + chunk_size)
        put_r = client.put(
            f"/api/v17/classrooms/{cid}/documents/upload/{job_id}/chunk?chunk_index={idx}&offset={start}",
            headers={**headers, "Content-Type": "application/octet-stream"},
            content=pdf_bytes[start:end],
        )
        assert put_r.status_code == 200, put_r.text

    comp_r = client.post(
        f"/api/v17/classrooms/{cid}/documents/upload/{job_id}/complete",
        headers=headers,
        json={"wait": True},
    )
    assert comp_r.status_code == 200, comp_r.text
    job_res = comp_r.json()["job"]
    for _ in range(40):
        if job_res["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)
        job_res = client.get(f"/api/v17/classrooms/{cid}/documents/jobs/{job_id}", headers=headers).json()["job"]
    assert job_res["status"] == "completed", job_res
    return job_res


def main() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="zopa_v24_2_test_"))
    os.environ["OMNI_SKIP_PREWARM"] = "1"
    for env_k in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN", "DATABASE_URL"):
        os.environ.pop(env_k, None)

    from backend import cloud_user_db, ocr_vocab_analyzer, server, smart_classroom_v17

    # Swap cloud_db to isolated temporary SQLite DB so production user DB stays untouched
    test_cloud_db = cloud_user_db.CloudUserDB()
    server.cloud_db = test_cloud_db
    smart_classroom_v17._CTX["db"] = test_cloud_db
    ocr_vocab_analyzer.reset_ocr_schema_cache_for_tests()

    results: dict[str, object] = {}

    with TestClient(server.app) as client:
        # Register Teacher, Student, Outsider
        def _reg(prefix: str, role: str) -> tuple[str, dict[str, str]]:
            uname = f"{prefix}_{secrets.token_hex(4)}"
            r = client.post(
                "/api/auth/register",
                json={"username": uname, "password": "Password123!", "display_name": uname, "role": role},
            )
            assert r.status_code == 200, r.text
            tok = r.json().get("access_token") or r.json().get("token")
            assert tok, r.json()
            return r.json()["user"]["id"], {"Authorization": f"Bearer {tok}"}

        teacher_id, teacher_hdr = _reg("t_v242", "teacher")
        student_id, student_hdr = _reg("s_v242", "student")
        outsider_id, outsider_hdr = _reg("o_v242", "teacher")

        # Create classroom & join student
        cls_r = client.post("/api/v17/classrooms", headers=teacher_hdr, json={"name": "V24.2 Streaming OCR Lab"})
        assert cls_r.status_code == 200, cls_r.text
        cid = int(cls_r.json()["classroom"]["id"])
        join_code = cls_r.json()["classroom"]["code"]
        assert client.post("/api/v17/classrooms/join", headers=student_hdr, json={"code": join_code}).status_code == 200

        # 1. Text PDF with EN/VI + table layout + chapters
        text_pdf = _build_pdf_pages_bytes(
            [
                "Chapter 1: Renewable Energy\nSolar power and wind turbines reduce carbon emissions.\nSource   2020   2024\nSolar    18GW   62GW",
                "Chapter 2: Urban Transit\nHigh-speed rail improves regional mobility and reduces traffic congestion significantly.",
            ]
        )
        job_text = _stream_upload_classroom(client, teacher_hdr, cid, "energy_chapters.pdf", text_pdf)
        assert job_text["total_pages"] == 2
        assert job_text["native_pages"] == 2
        assert job_text["ocr_pages"] == 0
        assert "|" in job_text["extracted_text"], "Expected table layout column separator"
        assert len(job_text["chapters"]) >= 2, job_text["chapters"]

        # Range-filtered AI exam gen (Chapter 2 / page 2 only) + verify AI_GENERATE -> VERIFY -> COMPLETE stages
        gen_r = client.post(
            f"/api/v17/classrooms/{cid}/exams/generate",
            headers=teacher_hdr,
            json={
                "title": "Chapter 2 Quiz",
                "prompt": "Tao 3 cau hoi trac nghiem",
                "question_count": 3,
                "page_start": 2,
                "page_end": 2,
                "chapter_title": "Chapter 2",
                "job_id": job_text["job_id"],
            },
        )
        assert gen_r.status_code == 200, gen_r.text
        qs = gen_r.json()["questions"]
        assert len(qs) == 3 and all(int(q["source_page"]) == 2 for q in qs), qs
        job_after_gen = client.get(f"/api/v17/classrooms/{cid}/documents/jobs/{job_text['job_id']}", headers=teacher_hdr).json()["job"]
        stages_seen = [s["stage"] for s in job_after_gen["stage_history"]]
        assert "AI_GENERATE" in stages_seen and "VERIFY" in stages_seen and stages_seen[-1] == "COMPLETE", stages_seen
        results["text_pdf_and_range_gen"] = "PASS"

        # 2. Hybrid Multi-Page PDF (2 native pages >=40 chars + 2 scanned low-text pages <40 chars)
        hybrid_pdf = _build_pdf_pages_bytes(
            [
                "Page one has plenty of clear native English textbook content about marine biology and coral ecosystems.",
                "Page two also has rich native text covering climate resilience and sustainable urban planning policies.",
                "Img",  # < 40 chars -> scanned page
                " ",    # < 40 chars -> scanned page
            ]
        )
        job_hybrid = _stream_upload_classroom(client, teacher_hdr, cid, "hybrid_4pages.pdf", hybrid_pdf)
        assert job_hybrid["total_pages"] == 4
        assert job_hybrid["native_pages"] == 2, job_hybrid
        assert job_hybrid["ocr_pages"] == 2, job_hybrid
        assert job_hybrid["processed_pages"] == 4
        results["hybrid_selective_ocr"] = "PASS"

        # 3. SHA-256 + OCR_ENGINE_VERSION Cache Hit
        job_cache = _stream_upload_classroom(client, teacher_hdr, cid, "energy_chapters_copy.pdf", text_pdf)
        assert job_cache["cache_hit"] is True, job_cache
        assert job_cache["sha256"] == job_text["sha256"]
        results["sha256_cache_hit"] = "PASS"

        # 4. Real 36MB+ PDF Streaming Chunked Upload (Classroom + Scanner) & >64MB rejection
        over_r = client.post(
            f"/api/v17/classrooms/{cid}/documents/upload/init",
            headers=teacher_hdr,
            json={"filename": "too_big.pdf", "total_bytes": 65 * 1024 * 1024},
        )
        assert over_r.status_code == 413

        pdf_36mb = _build_pdf_pages_bytes(
            [
                "Unit 1: Advanced Academic Reading. Environmental conservation requires coordinated international investment.",
                "Unit 2: Quantitative Data Analysis. Renewable capacity grew substantially between 2018 and 2024.",
            ],
            pad_target_bytes=36 * 1024 * 1024,
        )
        assert len(pdf_36mb) >= 36 * 1024 * 1024
        t0 = time.perf_counter()
        job_36 = _stream_upload_classroom(client, teacher_hdr, cid, "textbook_36mb.pdf", pdf_36mb)
        elapsed_36 = round(time.perf_counter() - t0, 2)
        assert job_36["bytes_received"] == len(pdf_36mb)
        assert job_36["total_pages"] == 2
        assert job_36["status"] == "completed"

        # Scanner /api/ocr/jobs/* streaming with 36MB PDF
        sc_init = client.post(
            "/api/ocr/jobs/init",
            headers=student_hdr,
            json={"filename": "scanner_36mb.pdf", "total_bytes": len(pdf_36mb), "chunk_size": 2 * 1024 * 1024},
        )
        assert sc_init.status_code == 200, sc_init.text
        sc_jid = sc_init.json()["job"]["job_id"]
        csize = 2 * 1024 * 1024
        for idx, start in enumerate(range(0, len(pdf_36mb), csize)):
            end = min(len(pdf_36mb), start + csize)
            pr = client.put(
                f"/api/ocr/jobs/{sc_jid}/chunk?chunk_index={idx}&offset={start}",
                headers=student_hdr,
                content=pdf_36mb[start:end],
            )
            assert pr.status_code == 200, pr.text
        sc_comp = client.post(f"/api/ocr/jobs/{sc_jid}/complete", headers=student_hdr, json={"wait": True})
        assert sc_comp.status_code == 200 and sc_comp.json()["job"]["status"] == "completed"
        # Same SHA-256 as classroom upload -> cache_hit!
        assert sc_comp.json()["job"]["cache_hit"] is True
        results["real_36mb_streaming"] = f"PASS ({len(pdf_36mb)/(1024*1024):.2f}MB in {elapsed_36}s)"

        # 5. Cancel & Retry / Resume
        c_pdf = _build_pdf_pages_bytes(["Resumable PDF page one with valid academic vocabulary content."])
        half = max(16, len(c_pdf) // 2)
        r_init = client.post(
            f"/api/v17/classrooms/{cid}/documents/upload/init",
            headers=teacher_hdr,
            json={"filename": "resume_test.pdf", "total_bytes": len(c_pdf), "chunk_size": half},
        ).json()["job"]
        r_jid = r_init["job_id"]
        assert client.put(
            f"/api/v17/classrooms/{cid}/documents/upload/{r_jid}/chunk?chunk_index=0&offset=0",
            headers=teacher_hdr,
            content=c_pdf[:half],
        ).status_code == 200
        can_r = client.post(f"/api/v17/classrooms/{cid}/documents/jobs/{r_jid}/cancel", headers=teacher_hdr)
        assert can_r.status_code == 200 and can_r.json()["job"]["status"] == "cancelled"
        ret_r = client.post(f"/api/v17/classrooms/{cid}/documents/jobs/{r_jid}/retry", headers=teacher_hdr, json={"wait": True})
        assert ret_r.status_code == 200 and ret_r.json()["job"]["status"] == "uploading"
        assert client.put(
            f"/api/v17/classrooms/{cid}/documents/upload/{r_jid}/chunk?chunk_index=1&offset={half}",
            headers=teacher_hdr,
            content=c_pdf[half:],
        ).status_code == 200
        fin_r = client.post(f"/api/v17/classrooms/{cid}/documents/upload/{r_jid}/complete", headers=teacher_hdr, json={"wait": True})
        assert fin_r.status_code == 200 and fin_r.json()["job"]["status"] == "completed"
        results["cancel_and_retry_resume"] = "PASS"

        # 6. Strict Private Classroom RBAC & Scanner Job Ownership
        client.cookies.clear()
        gr = client.post(f"/api/v17/classrooms/{cid}/documents/upload/init", json={"filename": "x.pdf", "total_bytes": 100})
        assert gr.status_code == 401, (gr.status_code, gr.text)
        sr = client.post(f"/api/v17/classrooms/{cid}/documents/upload/init", headers=student_hdr, json={"filename": "x.pdf", "total_bytes": 100})
        assert sr.status_code == 403, (sr.status_code, sr.text)
        or_r = client.post(f"/api/v17/classrooms/{cid}/documents/upload/init", headers=outsider_hdr, json={"filename": "x.pdf", "total_bytes": 100})
        assert or_r.status_code == 403, (or_r.status_code, or_r.text)
        jr = client.get(f"/api/v17/classrooms/{cid}/documents/jobs/{job_text['job_id']}", headers=outsider_hdr)
        assert jr.status_code == 403, (jr.status_code, jr.text)
        jsr = client.get(f"/api/v17/classrooms/{cid}/documents/jobs/{job_text['job_id']}", headers=student_hdr)
        assert jsr.status_code == 200, (jsr.status_code, jsr.text)
        scr = client.get(f"/api/ocr/jobs/{sc_jid}", headers=outsider_hdr)
        assert scr.status_code == 403, (scr.status_code, scr.text)
        results["private_rbac_isolation"] = "PASS"

        # 7. Paginated /api/exams Perf + Zero Empty Exams + Payload Trim + Mascot Mount
        # Warm cache first, then measure 15 requests
        warm_r = client.get("/api/exams?exam_type=IELTS&page=1&page_size=12")
        assert warm_r.status_code == 200
        lat_ms = []
        for _ in range(15):
            ts = time.perf_counter()
            rr = client.get("/api/exams?exam_type=IELTS&page=1&page_size=12")
            lat_ms.append((time.perf_counter() - ts) * 1000.0)
            assert rr.status_code == 200
        lat_ms.sort()
        p50 = round(lat_ms[len(lat_ms) // 2], 2)
        p95 = round(lat_ms[int(len(lat_ms) * 0.95)], 2)
        body_ex = warm_r.json()
        assert "has_next" in body_ex and body_ex["page"] == 1 and body_ex["page_size"] == 12
        assert len(body_ex["exams"]) <= 12
        for item in body_ex["exams"]:
            assert "content_json" not in item and "questions_json" not in item
            assert item["question_count"] >= 1 and item["task_count"] >= 1
            assert "has_audio" in item and "has_image" in item

        # Check ALL pages across all exam types for zero empty verified sets
        all_r = client.get("/api/exams?page=1&page_size=200").json()
        all_items = list(all_r["exams"])
        pg = 2
        while len(all_items) < all_r["total"]:
            nxt = client.get(f"/api/exams?page={pg}&page_size=200").json()
            if not nxt["exams"]:
                break
            all_items.extend(nxt["exams"])
            pg += 1
        zero_q = [e["id"] for e in all_items if int(e.get("question_count") or 0) <= 0]
        assert not zero_q, f"Found verified exams with 0 questions: {zero_q}"
        results["exams_pagination_and_zero_empty"] = f"PASS (total={all_r['total']}, p50={p50}ms, p95={p95}ms)"

        # 8. IELTS Writing id=5 & 100001 + Aptis Writing id=31 & 233 + Rubric Submit Grading
        d5 = client.get("/api/exams/5").json()["exam"]
        assert d5["content"]["renderer"] == "ielts_writing_pair"
        assert len(d5["questions"]) == 1 and d5["questions"][0]["item_type"] == "writing_prompt"
        assert bool(d5["content"].get("chart_spec")) and not d5["content"].get("visual_html")

        d100001 = client.get("/api/exams/100001").json()["exam"]
        assert d100001["content"]["renderer"] == "ielts_writing_pair"
        assert len(d100001["questions"]) == 2
        assert all(q["item_type"] == "writing_prompt" for q in d100001["questions"])

        d533 = client.get("/api/exams/533").json()["exam"]
        assert d533["content"]["renderer"] == "aptis_writing_fields" and len(d533["questions"]) >= 4
        d300122 = client.get("/api/exams/300122").json()["exam"]
        assert d300122["content"]["renderer"] == "aptis_writing_fields" and len(d300122["questions"]) >= 4
        with sqlite3.connect(str(PROJECT_ROOT / "data" / "omni_english.db")) as oconn:
            for o_eid in (31, 233):
                ocj = json.loads(oconn.execute("SELECT content_json FROM exam_sets WHERE id=?", (o_eid,)).fetchone()[0])
                oqj = json.loads(oconn.execute("SELECT questions_json FROM exam_sets WHERE id=?", (o_eid,)).fetchone()[0])
                assert ocj.get("renderer") == "aptis_writing_fields" and len(oqj) >= 2

        sample_essay_1 = (
            "The line graph compares the share of electricity generated from four energy sources in Germany between 2000 and 2024. "
            "Overall, coal declined steadily while wind and solar power expanded significantly over the 24-year period.\n\n"
            "In 2000, coal dominated electricity production at 51 percent, whereas wind and solar together accounted for less than 3 percent. "
            "However, by 2024, wind surged to 31 percent and solar reached 19 percent, while coal fell sharply to 22 percent. "
            "Meanwhile, natural gas rose moderately from 12 percent to 18 percent across the same timeframe. "
            "In conclusion, Germany experienced a substantial transition toward renewable electricity generation."
        )
        sample_essay_2 = sample_essay_1 + " Furthermore, governments should balance community tool libraries with practical repair workshops so residents gain long-term technical confidence and lower household waste."

        eval_r = client.post(
            "/api/ai/evaluate",
            headers=student_hdr,
            json={"mode": "writing", "task_type": "task1", "part": "Task 1", "prompt": d5["questions"][0]["question"], "answer": sample_essay_1},
        )
        assert eval_r.status_code == 200, eval_r.text
        ev_j = eval_r.json()
        assert float(ev_j.get("band_overall") or 0) >= 4.0 and float(ev_j.get("band_ta_tr") or 0) >= 4.0, ev_j

        sub5 = client.post(
            "/api/exams/5/submit",
            headers=student_hdr,
            json={"answers": {d5["questions"][0]["id"]: sample_essay_1}, "ai_score": 0, "duration_sec": 900},
        )
        assert sub5.status_code == 200, sub5.text
        s5j = sub5.json()
        assert s5j["assessment_status"] == "rubric_graded" and 4.0 <= float(s5j["score_converted"]) <= 9.0
        assert s5j["rubric_feedback"]["tasks"][0]["rubric"]["TA"] > 0

        sub100 = client.post(
            "/api/exams/100001/submit",
            headers=student_hdr,
            json={"answers": {"task1": sample_essay_1, "task2": sample_essay_2}, "duration_sec": 1800},
        )
        assert sub100.status_code == 200, sub100.text
        s100j = sub100.json()
        assert s100j["assessment_status"] == "rubric_graded" and len(s100j["rubric_feedback"]["tasks"]) == 2

        sub533 = client.post(
            "/api/exams/533/submit",
            headers=student_hdr,
            json={
                "answers": {
                    d533["questions"][0]["id"]: "My name is Alex.",
                    d533["questions"][-1]["id"]: sample_essay_1,
                },
                "duration_sec": 600,
            },
        )
        assert sub533.status_code == 200, sub533.text
        assert sub533.json()["assessment_status"] == "rubric_graded"
        results["writing_repair_and_rubric_grading"] = "PASS"

        # 9. /assets/mascot + V25.6 Zopa poses + monster purge verification
        m_man = client.get("/assets/mascot/MASCOT_LICENSE_MANIFEST.json")
        m_zopa = client.get("/assets/zopa/v25_6/zopa_idle_wave.png")
        m_purged = client.get("/assets/mascot/ZopaAquaChibi.gltf")
        assert m_man.status_code == 200 and m_zopa.status_code == 200
        assert m_purged.status_code in (404, 410), f"Purged mascot still served: {m_purged.status_code}"
        comp = client.get("/api/companion/state", headers=student_hdr)
        assert comp.status_code == 200, comp.text
        cj_comp = comp.json()
        themes_list = cj_comp.get("room_themes") or cj_comp.get("companion", {}).get("room_themes") or []
        theme_ids = {t["id"] for t in themes_list}
        theme_names = " ".join(t["name_vi"] for t in themes_list)
        assert {"aurora_lagoon", "coral_library", "starlight_cove"} <= theme_ids, cj_comp
        assert "Studio" in theme_names, themes_list
        results["mascot_mount_and_companion_themes"] = "PASS"

    # Cleanup temp artifacts
    ocr_vocab_analyzer.reset_ocr_schema_cache_for_tests()
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(json.dumps({"ok": True, "v24_2_ocr_exams_perf": results}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
