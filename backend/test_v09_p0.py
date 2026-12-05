"""Exercise the staging curriculum through FastAPI with an isolated user database."""
import os
from pathlib import Path
import sys
import json
import sqlite3

os.environ.update(ZOPALISH_V09_STAGE="1", ZOPALISH_STAGE_EPHEMERAL="1", OMNI_SKIP_PREWARM="1",
                  TURSO_DATABASE_URL="", TURSO_AUTH_TOKEN="", DATABASE_URL="", GDRIVE_SERVICE_ACCOUNT_JSON="")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from backend.server import app, DB_PATH


def run():
    with TestClient(app) as client:
        catalog = client.get("/api/exams").json()["exams"]
        by_slug = {e["slug"]: e for e in catalog}
        core = by_slug["zopalish-aptis-core-01"]["id"]
        writing = by_slug["zopalish-aptis-writing-repair-club"]["id"]
        assert not {"aptis-official-writing-1", "aptis-official-writing-2"}.intersection(by_slug)
        for legacy in (233, 237):
            assert client.get(f"/api/exams/{legacy}").status_code == 404
            assert client.post("/api/exams/merged", json={"exam_ids": [core, legacy]}).status_code == 404
        assert client.post("/api/exams/merged", json={"exam_ids": [core, writing], "is_full_mock": True}).status_code == 409
        plan = client.post("/api/exams/merged", json={"exam_ids": [core, writing]}).json()["exam"]
        assert plan["id"] == core and plan["remaining_components"] == [writing]
        questions = plan["questions"]
        assert len(questions) == len({q["id"] for q in questions}) == 50
        assert len({q["screen"] for q in questions}) == 30 and plan["duration_mins"] == 25
        for screen in range(26, 31):
            group = [q for q in questions if q["screen"] == screen]
            assert len(group) == 5 and len(set(group[0]["options"])) == 10
            assert all(q["options"] == group[0]["options"] for q in group)
        key = {q["id"]: q["answer"] for q in questions}
        for answers, raw in ((key, 50), ({}, 0)):
            result = client.post(f"/api/exams/{core}/submit", json={"answers": answers}).json()
            assert result["score_raw"] == raw and result["max_score"] == 50
            assert result["score_converted"] is None and result["assessment_status"] == "raw"
            assert len(result["item_results"]) == 50 and all(r["explanation_vi"] for r in result["item_results"])
        for data, status in (({}, "unanswered"), ({"answers": {"repair-emails-2": "My proposed venue is the library."}}, "ungraded")):
            result = client.post(f"/api/exams/{writing}/submit", json=data).json()
            assert result["assessment_status"] == status and result["score_raw"] is result["score_converted"] is None
        history = client.get("/api/analytics/dashboard").json()["exam_attempts"]
        assert len(history) == 4
        assert all(h["score_converted"] is None for h in history)
        assert any(json.loads(h["details_json"])["answers"].get("repair-emails-2") for h in history)
    with sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("SELECT count(*) FROM exam_sets WHERE id in (233,237)").fetchone()[0] == 2
    print("PASS quarantine, practice plan, mock gate, core shape and key, zero, unanswered, ungraded, dashboard history")


if __name__ == "__main__":
    run()
