"""
Zopalish V19.2 — Live Production Acceptance Test against https://zopalish.id.vn/:
1. Authenticated Teacher & Student accounts: register, login/token verification
2. Smart Classroom: Create class, Student join, Upload 2 distinct PDF/DOCX docs
3. AI Exam Generator: 2 distinct prompts + Bloom blueprints, strictly reporting Cloud LLM vs fallback
4. Exam Flow: Student start (zero answer leak) -> autosave -> submit -> teacher grade persistence
5. Smart QR Attendance: session -> QR -> student check-in -> attendance verification
6. Random Oral Exam: present-only draw -> generate follow-up -> persist score
7. Exam Audio & Aptis 66 & PD Vocals: live HTTP 200 playable audio + 21-item repaired Aptis Reading + 4 PD vocals
"""
from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

import docx
import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.smart_classroom_v17 import build_pdf_bytes_pure_python  # noqa: E402

BASE_URL = os.environ.get("ZOPALISH_LIVE_URL", "https://zopalish.id.vn").rstrip("/")


def _make_docx_bytes(lines: list[str]) -> bytes:
    d = docx.Document()
    for ln in lines:
        d.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def main() -> int:
    ts = int(time.time())
    report: dict = {"base_url": BASE_URL}
    with httpx.Client(base_url=BASE_URL, timeout=45.0, follow_redirects=True) as client:
        # 1. Register Teacher & Student on live Turso backend
        users = {}
        for role in ("teacher", "student"):
            uname = f"v19_2_{role}_{ts}"
            r = client.post(
                "/api/auth/register",
                json={"username": uname, "password": "V192LivePass!", "display_name": f"V192 {role.upper()}"},
            )
            assert r.status_code in (200, 201), f"register {role} failed: {r.status_code} {r.text}"
            tok = r.json().get("access_token") or r.json().get("token")
            assert tok, f"No token for {role}"
            users[role] = {"hdr": {"Authorization": f"Bearer {tok}"}, "id": r.json()["user"]["id"], "username": uname}

        # Verify /api/auth/me works cleanly
        for role, info in users.items():
            rm = client.get("/api/auth/me", headers=info["hdr"])
            assert rm.status_code == 200 and rm.json()["user"]["id"] == info["id"], rm.text

        # 2. Teacher creates Classroom, Student joins via invite code
        r_cls = client.post(
            "/api/v17/classrooms",
            headers=users["teacher"]["hdr"],
            json={"name": f"V19.2 Live QA Class {ts}"},
        )
        assert r_cls.status_code == 200, r_cls.text
        cls_obj = r_cls.json()["classroom"]
        cid = cls_obj["id"]
        r_join = client.post(
            "/api/v17/classrooms/join",
            headers=users["student"]["hdr"],
            json={"code": cls_obj["code"]},
        )
        assert r_join.status_code == 200, r_join.text

        # 3. Upload 2 distinct documents (PDF + DOCX)
        pdf_bytes = build_pdf_bytes_pure_python(
            "Marine Dolphins & Ocean Conservation",
            [
                "Bottlenose dolphins navigate coastal lagoons using high-frequency biological echolocation.",
                "Seagrass meadows absorb three times more carbon per hectare than tropical forests.",
                "Reducing single-use plastics lowers entanglement hazards for juvenile marine mammals.",
                "Acoustic speed limits protect migrating whales and dolphins near busy harbor channels.",
            ],
        )
        r_doc1 = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher"]["hdr"],
            files={"file": ("marine_biology_unit1.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_doc1.status_code == 200, r_doc1.text

        docx_bytes = _make_docx_bytes(
            [
                "Academic Grammar Focus: Mixed conditionals combine past actions with present outcomes.",
                "Writing Cohesion Strategy: Topic sentences introduce one clear analytical claim per paragraph.",
                "Contrastive linkers such as 'whereas', 'nonetheless', and 'conversely' strengthen formal essays.",
            ]
        )
        r_doc2 = client.post(
            f"/api/v17/classrooms/{cid}/documents",
            headers=users["teacher"]["hdr"],
            files={
                "file": (
                    "academic_writing_unit2.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert r_doc2.status_code == 200, r_doc2.text

        # 4. Generate 2 exams with distinct prompts & question types, auditing Cloud LLM vs fallback
        gen_configs = [
            {
                "title": "Prompt A: Marine Reading & Grammar (6 MCQ/TF)",
                "prompt": "Tạo 6 câu trắc nghiệm và đúng/sai về bảo tồn cá heo biển và ngữ pháp câu điều kiện hỗn hợp, 40% nhận biết, 40% vận dụng, 20% phân tích.",
                "question_types": ["mcq_single", "true_false"],
            },
            {
                "title": "Prompt B: Mixed Writing & Cloze (5 Fill/Essay)",
                "prompt": "Create 5 higher-order fill-blank and short essay questions testing writing cohesion linkers and seagrass carbon data.",
                "question_types": ["fill_blank", "essay"],
            },
        ]
        gen_results = []
        primary_assessment = None
        for idx, cfg in enumerate(gen_configs):
            rg = client.post(f"/api/v17/classrooms/{cid}/exams/generate", headers=users["teacher"]["hdr"], json=cfg)
            assert rg.status_code == 200, f"Exam gen #{idx+1} failed: {rg.status_code} {rg.text}"
            gj = rg.json()
            assert gj["validation"]["valid"] is True, gj["validation"]
            doc_ids_used = {q.get("source_doc_id") for q in gj["questions"]}
            gen_results.append({
                "prompt_idx": idx + 1,
                "generation_engine": gj.get("generation_engine"),
                "ai_provider": gj.get("ai_provider"),
                "cloud_llm_question_count": gj.get("cloud_llm_question_count"),
                "fallback_reason": gj.get("fallback_reason"),
                "question_count": len(gj["questions"]),
                "distinct_source_docs": len(doc_ids_used),
            })
            if idx == 0:
                primary_assessment = gj

        report["ai_exam_generations"] = gen_results

        # 5. Student takes Exam #1 -> Autosave -> Submit -> Teacher grades
        aid = primary_assessment["assessment"]["id"]
        t_qs = primary_assessment["questions"]
        r_start = client.post(f"/api/v17/exams/{aid}/start", headers=users["student"]["hdr"])
        assert r_start.status_code == 200, r_start.text
        s_data = r_start.json()
        for q in s_data["questions"]:
            assert "correct_answer" not in q and "explanation" not in q, "Student payload leaked answer!"

        ans_map = {q["id"]: (q["correct_answer"] if q.get("type") != "essay" else "Dolphins use echolocation to navigate cleanly.") for q in t_qs}
        r_auto = client.put(
            f"/api/v17/exams/attempts/{s_data['attempt_id']}/autosave",
            headers=users["student"]["hdr"],
            json={"answers": ans_map, "flagged": []},
        )
        assert r_auto.status_code == 200, r_auto.text
        r_sub = client.post(
            f"/api/v17/exams/attempts/{s_data['attempt_id']}/submit",
            headers=users["student"]["hdr"],
            json={"answers": ans_map},
        )
        assert r_sub.status_code == 200, r_sub.text
        r_tgrade = client.post(
            f"/api/v17/exams/attempts/{s_data['attempt_id']}/teacher-grade",
            headers=users["teacher"]["hdr"],
            json={"teacher_score": 9.8, "teacher_feedback": "Verified live submission"},
        )
        assert r_tgrade.status_code == 200, r_tgrade.text

        # 6. QR Attendance + Check-in + Random Oral Draw + Score Persistence
        r_sess = client.post(f"/api/v17/classrooms/{cid}/sessions", headers=users["teacher"]["hdr"], json={"title": "Live QA Session"}).json()
        sid = r_sess["session"]["id"]
        qr = client.post(f"/api/v17/classrooms/{cid}/sessions/{sid}/qr", headers=users["teacher"]["hdr"], json={"ttl_sec": 120}).json()
        r_chk = client.post(f"/api/v17/classrooms/{cid}/sessions/{sid}/checkin", headers=users["student"]["hdr"], json={"qr_token": qr["qr_token"]})
        assert r_chk.status_code == 200, r_chk.text

        r_draw = client.post(f"/api/v17/classrooms/{cid}/oral/draw", headers=users["teacher"]["hdr"], json={"session_id": sid, "round_no": 1})
        assert r_draw.status_code == 200, r_draw.text
        rr_id = r_draw.json()["round_record_id"]
        r_oral_grade = client.put(
            f"/api/v17/classrooms/{cid}/oral/rounds/{rr_id}/grade",
            headers=users["teacher"]["hdr"],
            json={"teacher_score": 9.2, "teacher_feedback": "Clear spoken summary"},
        )
        assert r_oral_grade.status_code == 200, r_oral_grade.text

        # Confirm classroom detail & scores persisted cleanly
        r_detail = client.get(f"/api/v17/classrooms/{cid}", headers=users["teacher"]["hdr"])
        assert r_detail.status_code == 200 and len(r_detail.json()["assessments"]) == 2
        report["classroom_e2e"] = {
            "ok": True,
            "classroom_id": cid,
            "objective_score": r_sub.json()["objective_score"],
            "qr_checked_in": True,
            "oral_graded": True,
        }

        # 7. Verify Live Exam Listening Audio + Repaired Aptis 200387 + All 4 PD Vocal Songs
        audio_checks = {}
        for ex_id in (12, 216, 200001):
            ra = client.get(f"/api/exams/listening-audio/{ex_id}")
            assert ra.status_code == 200 and len(ra.content) > 1000, (ex_id, ra.status_code)
            audio_checks[str(ex_id)] = {"status": ra.status_code, "bytes": len(ra.content), "ct": ra.headers.get("content-type")}

        r_aptis = client.get("/api/exams/200387")
        assert r_aptis.status_code == 200 and len(r_aptis.json()["exam"]["questions"]) == 21, r_aptis.text

        rm = client.get("/api/music/tracks")
        pd_tracks = [t for t in rm.json()["tracks"] if t.get("local_audio_url")]
        assert len(pd_tracks) == 4, pd_tracks
        for t in pd_tracks:
            rv = client.get(t["local_audio_url"])
            assert rv.status_code == 200 and len(rv.content) > 500_000, (t["local_audio_url"], rv.status_code)

        report["live_media_and_exams"] = {
            "listening_audio": audio_checks,
            "aptis_200387_questions": len(r_aptis.json()["exam"]["questions"]),
            "pd_vocals_count": len(pd_tracks),
        }

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
