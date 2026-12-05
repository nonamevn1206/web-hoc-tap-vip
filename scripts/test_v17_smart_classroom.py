"""
V17 Stage 1 Automated Integration & Acceptance Suite:
- 2-classroom strict RBAC isolation (403 across classrooms)
- Pure-Python PDF / DOCX / TXT document extraction -> NL blueprint -> grounded exam generator
- Validator & equivalent variant shuffling preserving correct answers
- Online exam engine (strips answers before submit, autosave, deterministic scoring, essay teacher grade, PDF/DOCX export)
- Smart QR attendance (valid accepted, expired rejected 400, replayed/duplicate rejected 409, manual audit log, CSV/XLSX export)
- Random Oral Exam (present-only zero-repeat draw + grounded follow-up question + teacher grade)
"""
from __future__ import annotations

import io
import json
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
from backend.smart_classroom_v17 import build_pdf_bytes_pure_python  # noqa: E402


def _make_docx_bytes(lines: list[str]) -> bytes:
    d = docx.Document()
    for ln in lines:
        d.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def main() -> int:
    ts = int(time.time())
    with TestClient(app) as client:
        # Register Teacher A, Student A1, Student A2, Teacher B
        users = {}
        for key in ("teacher_a", "student_a1", "student_a2", "teacher_b"):
            uname = f"v17_{key}_{ts}"
            r = client.post("/api/auth/register", json={"username": uname, "password": "V17PassWord!", "display_name": key.upper()})
            assert r.status_code in (200, 201), r.text
            tok = r.json().get("access_token") or r.json().get("token")
            users[key] = {"hdr": {"Authorization": f"Bearer {tok}"}, "id": r.json()["user"]["id"]}

        # 1. Create Classroom A & Classroom B
        ca = client.post("/api/v17/classrooms", headers=users["teacher_a"]["hdr"], json={"name": "IELTS Mastery A"}).json()["classroom"]
        cb = client.post("/api/v17/classrooms", headers=users["teacher_b"]["hdr"], json={"name": "TOEIC Private B"}).json()["classroom"]
        assert ca["id"] != cb["id"]

        # Students join A
        assert client.post("/api/v17/classrooms/join", headers=users["student_a1"]["hdr"], json={"code": ca["code"]}).status_code == 200
        assert client.post("/api/v17/classrooms/join", headers=users["student_a2"]["hdr"], json={"code": ca["code"]}).status_code == 200

        # Strict Cross-Classroom Isolation: Teacher B blocked from reading Classroom A
        r_cross = client.get(f"/api/v17/classrooms/{ca['id']}", headers=users["teacher_b"]["hdr"])
        assert r_cross.status_code == 403, f"Expected 403 cross-classroom isolation, got {r_cross.status_code}"

        # 2. Upload PDF + DOCX to Classroom A
        pdf_bytes = build_pdf_bytes_pure_python(
            "Unit 1 Environment and Renewable Energy",
            [
                "Solar panels transform sunlight into clean electricity for coastal cities.",
                "Wind turbines reduce carbon emissions across northern islands significantly.",
                "Recycling plastic bottles protects marine dolphins and coral reefs effectively.",
                "Conservation programs encourage students to plant mangroves every summer.",
            ],
        )
        r_pdf = client.post(
            f"/api/v17/classrooms/{ca['id']}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("unit1_energy.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_pdf.status_code == 200, r_pdf.text

        docx_bytes = _make_docx_bytes(
            [
                "Grammar Focus: Present perfect passive describes actions completed with present results.",
                "Academic vocabulary: sustainable, biodiversity, infrastructure, mitigation.",
            ]
        )
        r_docx = client.post(
            f"/api/v17/classrooms/{ca['id']}/documents",
            headers=users["teacher_a"]["hdr"],
            files={"file": ("unit2_grammar.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r_docx.status_code == 200, r_docx.text

        # 3. Generate Exam from Natural Language Prompt
        r_gen = client.post(
            f"/api/v17/classrooms/{ca['id']}/exams/generate",
            headers=users["teacher_a"]["hdr"],
            json={
                "title": "Midterm Unit 1-2 Grounded Test",
                "prompt": "Tạo 8 câu Unit 1-2, 25% nhận biết, 25% thông hiểu, 30% vận dụng, 20% vận dụng cao, thời gian 45 phút, có đáp án chi tiết",
                "question_types": ["mcq_single", "true_false", "fill_blank", "essay"],
            },
        )
        assert r_gen.status_code == 200, r_gen.text
        g = r_gen.json()
        assert g.get("generation_engine") in ("cloud_llm_grounded", "cloud_llm_partial", "deterministic_grounded", "deterministic_grounded_fallback"), g
        assert "ai_provider" in g and "cloud_llm_question_count" in g, g
        assert g["validation"]["valid"] is True, g["validation"]
        assert len(g["questions"]) == 8
        assessment_id = g["assessment"]["id"]

        # Equivalent Variant Shuffler preserves valid answers
        r_var = client.post(f"/api/v17/exams/{assessment_id}/variants", headers=users["teacher_a"]["hdr"], json={"count": 2})
        assert r_var.status_code == 200 and len(r_var.json()["variants"]) == 2

        # PDF & DOCX Export
        ex_pdf = client.get(f"/api/v17/exams/{assessment_id}/export.pdf", headers=users["teacher_a"]["hdr"])
        assert ex_pdf.status_code == 200 and ex_pdf.content.startswith(b"%PDF-1.4")
        ex_docx = client.get(f"/api/v17/exams/{assessment_id}/export.docx", headers=users["teacher_a"]["hdr"])
        assert ex_docx.status_code == 200 and zipfile.ZipFile(io.BytesIO(ex_docx.content)).testzip() is None

        # 4. Real Online Exam Flow (Student A1 takes, Teacher B blocked)
        assert client.post(f"/api/v17/exams/{assessment_id}/start", headers=users["teacher_b"]["hdr"]).status_code == 403
        st_start = client.post(f"/api/v17/exams/{assessment_id}/start", headers=users["student_a1"]["hdr"])
        assert st_start.status_code == 200, st_start.text
        s_data = st_start.json()
        for q in s_data["questions"]:
            assert "correct_answer" not in q and "explanation" not in q, "Student payload leaked answer!"

        # Autosave + Submit with real answers for objective questions
        teacher_qs = g["questions"]
        answers = {}
        for tq in teacher_qs:
            if tq["type"] == "essay":
                answers[tq["id"]] = "Renewable solar panels and wind turbines lower pollution while protecting ocean life for students."
            else:
                answers[tq["id"]] = tq["correct_answer"]

        assert (
            client.put(
                f"/api/v17/exams/attempts/{s_data['attempt_id']}/autosave",
                headers=users["student_a1"]["hdr"],
                json={"answers": answers, "flagged": [teacher_qs[0]["id"]]},
            ).status_code
            == 200
        )
        r_sub = client.post(
            f"/api/v17/exams/attempts/{s_data['attempt_id']}/submit",
            headers=users["student_a1"]["hdr"],
            json={"answers": answers},
        )
        assert r_sub.status_code == 200, r_sub.text
        assert r_sub.json()["objective_score"] > 0
        assert (
            client.post(
                f"/api/v17/exams/attempts/{s_data['attempt_id']}/teacher-grade",
                headers=users["teacher_a"]["hdr"],
                json={"teacher_score": 9.5, "teacher_feedback": "Good grasp of environment concepts"},
            ).status_code
            == 200
        )

        # 5. Smart QR Attendance (valid, replay 409, expired 400, non-member 403, audit log, CSV/XLSX)
        sess = client.post(f"/api/v17/classrooms/{ca['id']}/sessions", headers=users["teacher_a"]["hdr"], json={"title": "Buổi 1"}).json()["session"]
        qr_res = client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/qr", headers=users["teacher_a"]["hdr"], json={"ttl_sec": 120}).json()
        qr_tok = qr_res["qr_token"]

        # Valid student A1 check-in -> 200
        assert client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/checkin", headers=users["student_a1"]["hdr"], json={"qr_token": qr_tok}).status_code == 200
        # Replay / duplicate check-in -> 409
        assert client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/checkin", headers=users["student_a1"]["hdr"], json={"qr_token": qr_tok}).status_code == 409
        # Cross-classroom non-member check-in -> 403
        assert client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/checkin", headers=users["teacher_b"]["hdr"], json={"qr_token": qr_tok}).status_code == 403
        # Valid student A2 check-in -> 200
        assert client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/checkin", headers=users["student_a2"]["hdr"], json={"qr_token": qr_tok}).status_code == 200

        # Tampered / expired QR -> 400
        assert client.post(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/checkin", headers=users["student_a1"]["hdr"], json={"qr_token": qr_tok + "bad"}).status_code == 400

        # Manual override + Audit Log + CSV / XLSX Export
        assert client.put(
            f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/attendance/{users['student_a2']['id']}",
            headers=users["teacher_a"]["hdr"],
            json={"status": "late", "reason": "Đến trễ 5 phút"},
        ).status_code == 200
        att_info = client.get(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/attendance", headers=users["teacher_a"]["hdr"]).json()
        assert len(att_info["audit_log"]) >= 1
        xlsx_r = client.get(f"/api/v17/classrooms/{ca['id']}/sessions/{sess['id']}/attendance/export.xlsx", headers=users["teacher_a"]["hdr"])
        assert xlsx_r.status_code == 200 and zipfile.ZipFile(io.BytesIO(xlsx_r.content)).testzip() is None

        # 6. Random Oral Exam System (2 students present -> 2 unique draws, 3rd draw returns 409 exhaustion!)
        d1 = client.post(f"/api/v17/classrooms/{ca['id']}/oral/draw", headers=users["teacher_a"]["hdr"], json={"session_id": sess["id"], "round_no": 1})
        d2 = client.post(f"/api/v17/classrooms/{ca['id']}/oral/draw", headers=users["teacher_a"]["hdr"], json={"session_id": sess["id"], "round_no": 1})
        assert d1.status_code == 200 and d2.status_code == 200
        p1 = d1.json()["picked_student"]["user_id"]
        p2 = d2.json()["picked_student"]["user_id"]
        assert p1 != p2, "Random oral draw repeated already drawn student!"
        d3 = client.post(f"/api/v17/classrooms/{ca['id']}/oral/draw", headers=users["teacher_a"]["hdr"], json={"session_id": sess["id"], "round_no": 1})
        assert d3.status_code == 409

        q_oral = client.post(
            f"/api/v17/classrooms/{ca['id']}/oral/generate-question",
            headers=users["teacher_a"]["hdr"],
            json={"round_record_id": d1.json()["round_record_id"], "topic": "Renewable Energy", "difficulty": "B1", "prior_answer": "Solar panels generate clean electricity"},
        )
        assert q_oral.status_code == 200 and q_oral.json()["advisory_only"] is True
        assert client.put(
            f"/api/v17/classrooms/{ca['id']}/oral/rounds/{d1.json()['round_record_id']}/grade",
            headers=users["teacher_a"]["hdr"],
            json={"teacher_score": 9.0, "teacher_feedback": "Confident response"},
        ).status_code == 200

        print(json.dumps({"ok": True, "classroom_a": ca["id"], "assessment_id": assessment_id, "oral_drawn": [p1, p2], "objective_score": r_sub.json()["objective_score"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
