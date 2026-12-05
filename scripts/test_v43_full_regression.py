"""Master V4.3 End-to-End & Expansion Verification Suite."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.update(
    ZOPALISH_V09_STAGE="1",
    ZOPALISH_STAGE_EPHEMERAL="1",
    MONETIZATION_ENABLED="false",
    OMNI_SKIP_PREWARM="1",
    TURSO_DATABASE_URL="",
    TURSO_AUTH_TOKEN="",
    DATABASE_URL="",
    GDRIVE_SERVICE_ACCOUNT_JSON="",
    GROQ_API_KEY="",
)

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import app  # noqa: E402


def main() -> int:
    with TestClient(app) as client:
        # 1. Health & readiness
        h = client.get("/health").json()
        assert h["version"] == "15.0.0-unified" and h["monetization_enabled"] is False
        hr = client.get("/health/ready").json()
        assert hr["ready"] is True

        # 2. Full 104-Unit Preschool-K12 Curriculum (Semesters 1 & 2 + live grading + XP persistence)
        k12u = client.get("/api/ultra/k12-units").json()
        assert k12u["total"] == 104, f"Expected 104 units, got {k12u['total']}"
        assert len(k12u["grades"]) == 13
        g3_units = client.get("/api/ultra/k12-units?grade_order=3&semester=2").json()["units"]
        assert len(g3_units) == 4 and "Trần Đức Lâm" in g3_units[0]["attribution"]
        target_u = g3_units[0]
        ans = {q["id"]: q["answer"] for q in target_u["quiz"]}
        gr = client.post("/api/ultra/k12-units/grade", json={"lesson_id": target_u["id"], "answers": ans}, headers={"X-Zopa-Client-Uid": "v43_test_learner"}).json()
        assert gr["ok"] and gr["correct"] == len(target_u["quiz"]) and gr["xp_gained"] >= 40
        k12_after = client.get("/api/ultra/k12-units?grade_order=3&semester=2", headers={"X-Zopa-Client-Uid": "v43_test_learner"}).json()
        assert k12_after["progress"][target_u["id"]]["completed"] == 1

        # 3. Expanded Grammar (60 / 480) & Writing Academy (36 / 300)
        grm = client.get("/api/ultra/grammar").json()
        assert grm["total_lessons"] >= 60 and grm["total_drills"] >= 480
        wa = client.get("/api/ultra/writing-academy").json()
        assert wa["count"] >= 36 and sum(len(l["exercises"]) for l in wa["lessons"]) >= 300

        # 4. V4.3 Authentic Exams + full_exam counts + CC0 photos & Neural Speech static serving
        ielts_full = client.get("/api/exams?exam_type=IELTS&completeness_tier=full_exam&page_size=50").json()["exams"]
        toeic_full = client.get("/api/exams?exam_type=TOEIC&completeness_tier=full_exam&page_size=50").json()["exams"]
        cam_full = client.get("/api/exams?exam_type=CAMBRIDGE&completeness_tier=full_exam&page_size=50").json()["exams"]
        assert len(ielts_full) >= 15 and len(toeic_full) >= 15 and len(cam_full) >= 10
        assert any(e.get("audio_provenance") == "synthesized_speech_neural_edge" for e in ielts_full)
        assert any(e.get("has_cc0_photo") is True for e in toeic_full)

        # Verify static asset serving for sample v43-photo & v43-speech
        p_man = json.loads((ROOT / "web_portal" / "assets" / "v43-photos" / "photos_manifest.json").read_text(encoding="utf-8"))
        s_man = json.loads((ROOT / "web_portal" / "assets" / "v43-speech" / "speech_manifest.json").read_text(encoding="utf-8"))
        assert len(p_man) >= 30 and len(s_man) == 80
        assert client.get(p_man[0]["url"]).status_code == 200
        assert client.get(s_man[0]["audio_url"]).status_code == 200

        # 5. Legacy 17 superseded exams cleanly excluded while legitimate 215 kept
        assert client.get("/api/exams/178").status_code == 404
        assert client.get("/api/exams/367").status_code == 404
        assert client.get("/api/exams/215").status_code == 200

        # 6. Vocab Batch 4 stats + curated lookup
        vs = client.get("/api/vocab/stats").json()["overlay_repair"]
        assert vs["verified_repairs"] >= 52000 and vs["tier_breakdown"]["human_curated"] >= 85
        lk = client.get("/api/vocab/lookup/bandwidth").json()
        assert lk["found"] and "băng thông" in lk["meaning_vi"].lower()

    print("PASS V4.3 Full Regression: 104 K12 Units + Grading, 60 Grammar/480 Drills, 36 WA/300 Exercises, Full Exams, 36 CC0 Photos, 80 Neural Speech, Legacy Filter & Vocab Batch 4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
