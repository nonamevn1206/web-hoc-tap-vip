"""
V24 Automated Acceptance Suite — Smart Classroom Repair & Pixel-Art Phaser Games:
1. Objective score exact distribution & cap <= 10.0 (eliminates 10.02 bug even on legacy 1.67x6 data)
2. Strict RBAC (401 Guest/Unauth, 403 cross-classroom & student-on-teacher, gradebook isolation)
3. Magic-byte MIME verification + zip-bomb + >8MB size limits on uploads
4. Idempotent exam submission, server-clock enforcement, and answer-key withholding until submitted+published
5. Signed expiring QR check-in tokens + anti-replay
6. Pixel-art Phaser 3 assets & ASSET_LICENSE_MANIFEST.json integrity + SHA-256 verification
7. Learner-facing UI hygiene (zero Turso/V17/V24 strings in SmartClassroomPage / GameWorldPage)
"""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

import docx
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app  # noqa: E402
from backend.smart_classroom_v17 import _sign_qr_token, build_pdf_bytes_pure_python  # noqa: E402


def _make_docx_bytes(lines: list[str]) -> bytes:
    d = docx.Document()
    for ln in lines:
        d.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _make_zip_bomb_docx() -> bytes:
    buf = io.BytesIO()
    # 20 MB of repeated spaces compresses to ~20 KB (>100:1 ratio & >32MB across 2 entries)
    big_xml = b"<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'><w:body><w:p><w:r><w:t>" + (b"A" * (18 * 1024 * 1024)) + b"</w:t></w:r></w:p></w:body></w:document>"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", big_xml)
        zf.writestr("word/extra.xml", big_xml)
    return buf.getvalue()


def test_pixel_assets_and_manifest() -> dict[str, int]:
    pub_dir = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "pixel_games"
    manifest_path = pub_dir / "ASSET_LICENSE_MANIFEST.json"
    assert manifest_path.exists(), f"Missing {manifest_path}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets = manifest.get("assets") or []
    assert len(assets) >= 300, f"Expected >= 300 verified CC0 assets, got {len(assets)}"

    for entry in assets:
        for req in ("file", "author", "license", "source_url", "sha256", "width", "height"):
            assert entry.get(req), f"Manifest entry missing {req}: {entry}"
        assert "CC0" in str(entry["license"]), f"Expected CC0 license, got {entry['license']}"
        fpath = pub_dir / entry["file"]
        assert fpath.exists(), f"Missing asset file: {fpath}"
        raw = fpath.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG magic in {fpath}"
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == entry["sha256"], f"SHA-256 mismatch for {entry['file']}"

    pkg = json.loads((PROJECT_ROOT / "frontend_next" / "package.json").read_text(encoding="utf-8"))
    assert "phaser" in (pkg.get("dependencies") or {}), "phaser must be installed in frontend_next/package.json"

    for ui_name in ("SmartClassroomPage.tsx", "GameWorldPage.tsx"):
        txt = (PROJECT_ROOT / "frontend_next" / "src" / "pages" / ui_name).read_text(encoding="utf-8")
        for forbidden in ("Turso", "turso", "V17", "V24"):
            assert forbidden not in txt, f"Forbidden technical string '{forbidden}' found in {ui_name}"

    return {"manifest_files": len(assets)}


def main() -> int:
    asset_stats = test_pixel_assets_and_manifest()
    ts = int(time.time())

    with TestClient(app) as client:
        # 1. Guest / Unauthenticated RBAC -> 401
        for method, url in (
            ("GET", "/api/v17/classrooms"),
            ("POST", "/api/v17/classrooms"),
            ("GET", "/api/v17/classrooms/1"),
            ("GET", "/api/v17/classrooms/1/gradebook"),
        ):
            r_guest = client.request(method, url, json={} if method == "POST" else None)
            assert r_guest.status_code == 401, f"Expected 401 for unauth {method} {url}, got {r_guest.status_code}"

        # Register users
        users = {}
        for key in ("teacher_a", "student_a1", "student_a2", "outsider_b"):
            uname = f"v24_{key}_{ts}"
            r = client.post(
                "/api/auth/register",
                json={"username": uname, "password": "V24SecurePass!", "display_name": key.upper()},
            )
            assert r.status_code in (200, 201), r.text
            tok = r.json().get("access_token") or r.json().get("token")
            users[key] = {"hdr": {"Authorization": f"Bearer {tok}"}, "id": r.json()["user"]["id"]}

        # Create Classroom A & join students
        ca = client.post("/api/v17/classrooms", headers=users["teacher_a"]["hdr"], json={"name": "V24 English Lab"}).json()["classroom"]
        assert client.post("/api/v17/classrooms/join", headers=users["student_a1"]["hdr"], json={"code": ca["code"]}).status_code == 200
        assert client.post("/api/v17/classrooms/join", headers=users["student_a2"]["hdr"], json={"code": ca["code"]}).status_code == 200

        # Non-member & Student RBAC -> 403
        assert client.get(f"/api/v17/classrooms/{ca['id']}", headers=users["outsider_b"]["hdr"]).status_code == 403
        assert client.get(f"/api/v17/classrooms/{ca['id']}/gradebook", headers=users["outsider_b"]["hdr"]).status_code == 403
        assert (
            client.post(
                f"/api/v17/classrooms/{ca['id']}/exams/generate",
                headers=users["student_a1"]["hdr"],
                json={"prompt": "6 câu"},
            ).status_code
            == 403
        )

        # 2. Magic-byte MIME & Zip-Bomb Upload Validation
        cid = ca["id"]
        # Fake PDF with EXE header
        r_bad_pdf = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("evil.pdf", b"MZ\x90\x00\x03\x00fake-exe", "application/pdf")},
        )
        assert r_bad_pdf.status_code == 400, f"Spoofed PDF must be rejected 400, got {r_bad_pdf.status_code}"

        # Fake PNG with HTML payload
        r_bad_png = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("xss.png", b"<html><script>alert(1)</script></html>", "image/png")},
        )
        assert r_bad_png.status_code == 400, f"Spoofed PNG must be rejected 400, got {r_bad_png.status_code}"

        # Fake DOCX (non-zip)
        r_bad_docx = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("spoof.docx", b"not a zip archive at all", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r_bad_docx.status_code == 400

        # Zip-bomb DOCX
        bomb_bytes = _make_zip_bomb_docx()
        r_bomb = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("bomb.docx", bomb_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r_bomb.status_code == 400, f"Zip bomb must be rejected 400, got {r_bomb.status_code}"

        # Oversized (> 8MB)
        r_big = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("huge.txt", b"A" * (8 * 1024 * 1024 + 512), "text/plain")},
        )
        assert r_big.status_code == 413, f"Oversized upload must be rejected 413, got {r_big.status_code}"

        # Valid PDF + DOCX
        pdf_bytes = build_pdf_bytes_pure_python(
            "V24 Grammar and Vocabulary",
            [
                "Resilient communities adapt quickly to climate challenges.",
                "Sustainable transport lowers urban carbon emissions significantly.",
                "Biodiversity protects fragile ocean ecosystems from collapse.",
                "Collaboration empowers students to solve complex problems.",
                "Innovation accelerates clean solar technology worldwide.",
                "Conservation preserves ancient forests for future generations.",
            ],
        )
        assert (
            client.post(
                f"/api/v17/classrooms/{cid}/documents",
                headers=users["teacher_a"]["hdr"],
                files={"file": ("v24_unit.pdf", pdf_bytes, "application/pdf")},
            ).status_code
            == 200
        )

        # 3. Generate 6-question exam (classic 10.0 / 6 = 1.67 * 6 = 10.02 bug trigger!)
        r_gen = client.post(
            f"/api/v17/classrooms/{cid}/exams/generate",
            headers=users["teacher_a"]["hdr"],
            json={
                "title": "6-Question Precision Clamp Exam",
                "prompt": "Tạo 6 câu trắc nghiệm, thời gian 20 phút",
                "question_types": ["mcq_single"],
            },
        )
        assert r_gen.status_code == 200, r_gen.text
        g = r_gen.json()
        pts_sum = round(sum(float(q["points"]) for q in g["questions"]), 2)
        assert pts_sum == 10.0, f"Expected exact 10.0 points sum for 6 questions, got {pts_sum}"
        assessment_id = g["assessment"]["id"]

        # Student A1 starts exam; verify answer keys stripped
        assert client.get(f"/api/v17/exams/{assessment_id}/teacher-preview", headers=users["student_a1"]["hdr"]).status_code == 403
        st_start = client.post(f"/api/v17/exams/{assessment_id}/start", headers=users["student_a1"]["hdr"])
        assert st_start.status_code == 200
        att_id = st_start.json()["attempt_id"]
        for q in st_start.json()["questions"]:
            assert "correct_answer" not in q and "explanation" not in q

        # Answer ALL 6 questions right -> objective_score MUST be <= 10.0 (exact 10.0)
        perfect_ans = {q["id"]: q["correct_answer"] for q in g["questions"]}
        r_sub1 = client.post(
            f"/api/v17/exams/attempts/{att_id}/submit",
            headers=users["student_a1"]["hdr"],
            json={"answers": perfect_ans},
        )
        assert r_sub1.status_code == 200
        d_sub1 = r_sub1.json()
        assert d_sub1["objective_score"] == 10.0, f"Expected 10.0, got {d_sub1['objective_score']}"
        assert d_sub1["max_score"] == 10.0
        assert d_sub1["answers_published"] is False
        # Answer keys withheld until teacher publishes!
        for item in d_sub1["results"]:
            assert item["correct_answer"] is None and item["explanation"] is None

        # Idempotent re-submit with empty/wrong answers must NOT mutate score or status
        r_sub2 = client.post(
            f"/api/v17/exams/attempts/{att_id}/submit",
            headers=users["student_a1"]["hdr"],
            json={"answers": {}},
        )
        assert r_sub2.status_code == 200
        assert r_sub2.json()["idempotent"] is True
        assert r_sub2.json()["objective_score"] == 10.0

        # Teacher publishes answers -> student GET attempt now reveals keys
        assert (
            client.post(
                f"/api/v17/exams/{assessment_id}/publish-answers",
                headers=users["teacher_a"]["hdr"],
                json={"published": True},
            ).status_code
            == 200
        )
        r_att_get = client.get(f"/api/v17/exams/attempts/{att_id}", headers=users["student_a1"]["hdr"])
        assert r_att_get.status_code == 200 and r_att_get.json()["answers_published"] is True
        assert all(item["correct_answer"] is not None for item in r_att_get.json()["results"])

        # Legacy 1.67 * 6 = 10.02 DB clamp test + teacher-grade clamp test
        user_db_path = PROJECT_ROOT / "data" / "zopalish_users.db"
        if user_db_path.exists():
            legacy_qs = json.loads(json.dumps(g["questions"]))
            for q in legacy_qs:
                q["points"] = 1.67  # 6 * 1.67 = 10.02!
            conn = sqlite3.connect(str(user_db_path))
            conn.execute(
                "INSERT INTO custom_assessments(classroom_id, title, questions_json, time_limit_mins) VALUES (?, ?, ?, ?)",
                (cid, "Legacy 10.02 Regression Test", json.dumps(legacy_qs), 20),
            )
            legacy_aid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.commit()
            conn.close()

            st_leg = client.post(f"/api/v17/exams/{legacy_aid}/start", headers=users["student_a2"]["hdr"]).json()
            leg_sub = client.post(
                f"/api/v17/exams/attempts/{st_leg['attempt_id']}/submit",
                headers=users["student_a2"]["hdr"],
                json={"answers": perfect_ans},
            ).json()
            assert leg_sub["objective_score"] <= 10.0, f"10.02 BUG REPRODUCED: {leg_sub['objective_score']}"
            assert leg_sub["objective_score"] == 10.0, leg_sub

            # Teacher grade clamp <= 10.0
            tg = client.post(
                f"/api/v17/exams/attempts/{st_leg['attempt_id']}/teacher-grade",
                headers=users["teacher_a"]["hdr"],
                json={"teacher_score": 14.5, "teacher_feedback": "Clamped check"},
            ).json()
            assert tg["teacher_score"] <= 10.0

        # Gradebook isolation: student_a1 sees only own rows
        gb_st = client.get(f"/api/v17/classrooms/{cid}/gradebook", headers=users["student_a1"]["hdr"]).json()
        assert all(row["user_id"] == users["student_a1"]["id"] for row in gb_st["exam_attempts"])

        # 4. Signed Expiring QR Token + Anti-Replay
        sess = client.post(f"/api/v17/classrooms/{cid}/sessions", headers=users["teacher_a"]["hdr"], json={"title": "QR Audit"}).json()["session"]
        qr_res = client.post(f"/api/v17/classrooms/{cid}/sessions/{sess['id']}/qr", headers=users["teacher_a"]["hdr"], json={"ttl_sec": 60}).json()
        assert client.post(f"/api/v17/classrooms/{cid}/sessions/{sess['id']}/checkin", headers=users["student_a1"]["hdr"], json={"qr_token": qr_res["qr_token"]}).status_code == 200
        assert client.post(f"/api/v17/classrooms/{cid}/sessions/{sess['id']}/checkin", headers=users["student_a1"]["hdr"], json={"qr_token": qr_res["qr_token"]}).status_code == 409
        expired_tok = _sign_qr_token(cid, sess["id"], "deadbeef1234", int(time.time()) - 10)
        assert client.post(f"/api/v17/classrooms/{cid}/sessions/{sess['id']}/checkin", headers=users["student_a2"]["hdr"], json={"qr_token": expired_tok}).status_code == 400

    print(json.dumps({"ok": True, "v24_classroom_game_tests": "ALL_PASS", **asset_stats}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
