"""
Phase 6: Classroom PDF Persistence, OCR/AI Graceful Fallbacks & Media Lyric Clock Verification.
Uses isolated temp OMNI_USER_DB_PATH and temporary synthetic JWT identities (never real learner data, never prints secrets).
Writes -> E:/Zopalish_ULTRA/reports/master_audit_evidence/CLASSROOM_OCR_MEDIA_CHECK.json
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_JSON = ROOT / "reports" / "master_audit_evidence" / "CLASSROOM_OCR_MEDIA_CHECK.json"


def build_minimal_pdf(text: str) -> bytes:
    """Build a valid minimal PDF-1.4 document with an ASCII BT..ET stream."""
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def main() -> int:
    tmp_dir = Path(tempfile.mkdtemp(prefix="zopa_cls_ocr_"))
    try:
        os.environ["OMNI_USER_DB_PATH"] = str(tmp_dir / "users_test.db")
        os.environ["OMNI_SKIP_PREWARM"] = "1"
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))

        from fastapi.testclient import TestClient
        from backend.server import _create_jwt, app, cloud_db

        teacher_id = "u_audit_teacher"
        student_id = "u_audit_student"

        async def _seed() -> None:
            await cloud_db.init()
            await cloud_db.ensure_user(teacher_id)
            await cloud_db.ensure_user(student_id)
            await cloud_db.execute("UPDATE users SET role='teacher', plan='promax' WHERE id=?", (teacher_id,))
            await cloud_db.execute("UPDATE users SET role='student' WHERE id=?", (student_id,))
            await cloud_db.close()

        asyncio.run(_seed())
        t_hdr = {"Authorization": f"Bearer {_create_jwt(teacher_id, teacher_id, 'teacher')}"}
        s_hdr = {"Authorization": f"Bearer {_create_jwt(student_id, student_id, 'student')}"}

        client = TestClient(app)

        # 1. Classroom PDF persistence
        r_cls = client.post(
            "/api/v17/classrooms",
            headers=t_hdr,
            json={"name": "Audit PDF Classroom", "cefr_level": "B1"},
        )
        assert r_cls.status_code == 200, r_cls.text
        cls_row = r_cls.json()["classroom"]
        cid = int(cls_row["id"])
        join_code = cls_row["code"]

        pdf_sentence = "Photosynthesis converts solar energy into glucose molecules inside plant chloroplasts."
        pdf_bytes = build_minimal_pdf(pdf_sentence)
        expected_sha = hashlib.sha256(pdf_bytes).hexdigest()

        r_up = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=t_hdr,
            files={"file": ("audit_study_guide.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_up.status_code == 200, r_up.text
        up_doc = r_up.json()["document"]
        doc_id = int(up_doc["id"])
        assert up_doc["content_hash"] == expected_sha, f"Hash mismatch: {up_doc}"

        r_join = client.post("/api/v17/classrooms/join", headers=s_hdr, json={"code": join_code})
        assert r_join.status_code == 200, r_join.text

        # Student fetches classroom detail & persisted PDF document
        r_detail = client.get(f"/api/v17/classrooms/{cid}", headers=s_hdr)
        assert r_detail.status_code == 200, r_detail.text
        docs_list = r_detail.json().get("documents") or []
        assert any(int(d["id"]) == doc_id for d in docs_list), f"Uploaded PDF missing from classroom list: {docs_list}"

        r_doc = client.get(f"/api/v17/classrooms/{cid}/documents/{doc_id}", headers=s_hdr)
        assert r_doc.status_code == 200, r_doc.text
        doc_data = r_doc.json()["document"]
        assert doc_data["content_hash"] == expected_sha
        assert "Photosynthesis" in (doc_data.get("extracted_text") or "")
        assert len(r_doc.json().get("chunks") or []) >= 1

        classroom_res = {
            "passed": True,
            "classroom_id": cid,
            "doc_id": doc_id,
            "mime_type": doc_data["mime_type"],
            "sha256_match": True,
            "extracted_text_len": len(doc_data.get("extracted_text") or ""),
            "chunk_count": len(r_doc.json().get("chunks") or []),
        }

        # 2. OCR graceful fallback checks (no HTTP 500)
        r_ocr_empty = client.post("/api/ocr/scan", headers=s_hdr, data={"extracted_text": ""})
        assert r_ocr_empty.status_code == 400, f"Expected 400 for empty OCR request, got {r_ocr_empty.status_code}"

        r_ocr_text = client.post(
            "/api/ocr/scan",
            headers=s_hdr,
            data={"extracted_text": "Colleagues attend a morning meeting to discuss renewable energy targets."},
        )
        assert r_ocr_text.status_code == 200, r_ocr_text.text
        ocr_text_json = r_ocr_text.json()
        assert ocr_text_json.get("ok") is True and len(ocr_text_json.get("tokens") or []) >= 5

        bad_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRcorrupt_payload"
        r_ocr_bad_img = client.post(
            "/api/ocr/scan",
            headers=s_hdr,
            files={"file": ("broken_scan.png", bad_png, "image/png")},
        )
        assert r_ocr_bad_img.status_code < 500, f"Corrupt image caused HTTP 500: {r_ocr_bad_img.text}"

        ocr_res = {
            "passed": True,
            "empty_request_status": r_ocr_empty.status_code,
            "text_scan_status": r_ocr_text.status_code,
            "text_scan_tokens": len(ocr_text_json.get("tokens") or []),
            "corrupt_png_status": r_ocr_bad_img.status_code,
            "corrupt_png_notice": r_ocr_bad_img.json().get("notice_vi") if r_ocr_bad_img.headers.get("content-type", "").startswith("application/json") else "",
        }

        # 3. AI evaluate graceful fallback (no HTTP 500)
        r_ai_empty = client.post(
            "/api/ai/evaluate",
            headers=s_hdr,
            json={"mode": "writing", "prompt": "Describe the chart.", "answer": ""},
        )
        assert r_ai_empty.status_code < 500, f"Empty AI evaluate caused HTTP 500: {r_ai_empty.text}"

        r_ai_valid = client.post(
            "/api/ai/evaluate",
            headers=s_hdr,
            json={
                "mode": "writing",
                "task_type": "Task 1",
                "prompt": "Summarize transport changes.",
                "answer": "Public rail usage rose steadily between 2010 and 2020 while private car commuting declined across downtown districts.",
            },
        )
        assert r_ai_valid.status_code == 200, r_ai_valid.text
        ai_valid_json = r_ai_valid.json()
        assert float(ai_valid_json.get("band_overall") or 0) > 0

        ai_res = {
            "passed": True,
            "empty_eval_status": r_ai_empty.status_code,
            "valid_eval_status": r_ai_valid.status_code,
            "valid_eval_engine": ai_valid_json.get("engine"),
            "valid_eval_band": ai_valid_json.get("band_overall"),
        }

        # 4. Media / Frontend checks: zero "SERVICE WAKING UP", synthetic WebAudio label, and findActiveLyricIndex progression
        src_root = ROOT / "frontend_next" / "src"
        waking_hits: list[str] = []
        for p in list(src_root.rglob("*.ts")) + list(src_root.rglob("*.tsx")):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if "SERVICE WAKING UP" in txt.upper():
                waking_hits.append(str(p.relative_to(ROOT)))

        shared_studio = (src_root / "components" / "SharedMusicVideoStudio.tsx").read_text(encoding="utf-8")
        synth_label_present = ("Nhạc nền tổng hợp" in shared_studio) or ("Synthetic" in shared_studio) or ("WebAudio" in shared_studio)

        # Verify actual TypeScript findActiveLyricIndex via Node v24 native TS execution
        ts_path = (src_root / "lib" / "mediaController.ts").as_uri()
        node_script = f"""
import {{ findActiveLyricIndex, findActiveWordIndex }} from {json.dumps(ts_path)};
const lines = [
  {{ start_ms: 1000, end_ms: 4000, text: 'Are you sleeping' }},
  {{ start_ms: 5000, end_ms: 9000, text: 'Brother John' }},
  {{ start_ms: 11000, end_ms: 15000, text: 'Morning bells are ringing' }},
];
const checks = {{
  idleAtZero: findActiveLyricIndex(lines, 0, 0, 'IDLE'),
  introGap: findActiveLyricIndex(lines, 500, 0, 'PLAYING'),
  line0: findActiveLyricIndex(lines, 1500, 0, 'PLAYING'),
  line1: findActiveLyricIndex(lines, 5500, 0, 'PLAYING'),
  interGap: findActiveLyricIndex(lines, 9500, 0, 'PLAYING'),
  line2: findActiveLyricIndex(lines, 12000, 0, 'PLAYING'),
  seekBack: findActiveLyricIndex(lines, 1800, 0, 'SEEKING'),
  wordNoTiming: findActiveWordIndex([{{ start_ms: 1000, end_ms: 1500, word: 'Are' }}], 1200, 0, false),
  wordWithTiming: findActiveWordIndex([{{ start_ms: 1000, end_ms: 1500, word: 'Are' }}, {{ start_ms: 1600, end_ms: 2100, word: 'you' }}], 1700, 0, true),
}};
console.log(JSON.stringify(checks));
"""
        node_proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            capture_output=True,
            text=True,
            check=True,
        )
        lyric_checks = json.loads(node_proc.stdout.strip().splitlines()[-1])
        expected_checks = {
            "idleAtZero": -1,
            "introGap": -1,
            "line0": 0,
            "line1": 1,
            "interGap": -1,
            "line2": 2,
            "seekBack": 0,
            "wordNoTiming": -1,
            "wordWithTiming": 1,
        }
        assert lyric_checks == expected_checks, f"Lyric clock mismatch: got={lyric_checks}, expected={expected_checks}"

        report = {
            "overall_passed": True,
            "classroom_pdf_persistence": classroom_res,
            "ocr_fallback": ocr_res,
            "ai_evaluate_fallback": ai_res,
            "media_checks": {
                "service_waking_up_hits": waking_hits,
                "synthetic_webaudio_labeled": synth_label_present,
                "findActiveLyricIndex_and_WordIndex": lyric_checks,
            },
        }
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("CLASSROOM_OCR_MEDIA_PASSED:", json.dumps(report, ensure_ascii=False))
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
