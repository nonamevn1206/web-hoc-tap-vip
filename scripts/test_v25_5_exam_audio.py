#!/usr/bin/env python3
"""CI Quality Gate for V25.5 Complete Exam Audio Recovery, Multi-Speaker Synthesis & HTTP 206 Streaming."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import exam_audio_engine, exam_publishing_gate  # noqa: E402
from backend.server import _normalize_exam_listening_media, app  # noqa: E402


def main() -> int:
    # 1. Verify multi-speaker dialogue parser splits turns & contrasts voices
    dialogue = (
        "Woman: Good morning, could I register for the community photography workshop? "
        "Man: Certainly. Let me check the Saturday schedule for you."
    )
    turns = exam_audio_engine.parse_dialogue_turns(dialogue, exam_type="IELTS")
    assert len(turns) >= 2, turns
    assert turns[0][1] != turns[1][1], f"Expected contrasting male/female voices, got {turns}"

    # 2. Verify permanent validator blocks missing/broken audio cleanly
    bad_exam = {
        "skill": "listening",
        "content": {"audio_url": "/assets/does-not-exist.mp3"},
        "questions": [{"id": "q1", "prompt": "Test"}],
    }
    bad_res = exam_audio_engine.validate_exam_audio_integrity(bad_exam)
    assert not bad_res["ok"] and bad_res["needs_audio"]

    # 3. Verify 100% of verified Listening/Mixed/Speaking exams pass audio integrity across DBs
    for db_rel in ("data/omni_english.db", "data/ultra_exam_bank.sqlite", "data/aptis_practice.sqlite"):
        con = sqlite3.connect(ROOT / db_rel)
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM exam_sets WHERE review_state='verified'").fetchall()
        for r in rows:
            d = dict(r)
            norm = _normalize_exam_listening_media(
                {
                    "id": d["id"],
                    "slug": d.get("slug"),
                    "exam_type": d.get("exam_type"),
                    "skill": d.get("skill"),
                    "title": d.get("title"),
                    "content": json.loads(d.get("content_json") or "{}"),
                    "questions": json.loads(d.get("questions_json") or "[]"),
                }
            )
            aud = exam_audio_engine.validate_exam_audio_integrity(norm)
            assert aud["ok"], f"Verified exam failed audio integrity in {db_rel} id={d['id']}: {aud}"
        con.close()

    # 4. Verify live HTTP 200 + 206 Partial Content across Listening, Speaking & Placement
    with TestClient(app) as client:
        r_p = client.get("/api/placement/full-4skills")
        assert r_p.status_code == 200
        lps = r_p.json()["listening_parts"]
        assert all(lp.get("audio_url") for lp in lps), "Placement 4skills missing audio_url"

        for url in (
            "/api/exams/listening-audio/12?part=1",
            lps[0]["audio_url"],
        ):
            r = client.get(url)
            assert r.status_code == 200 and exam_audio_engine.is_valid_audio_payload(r.content), f"{url} invalid"
            assert r.headers.get("x-exam-audio-full") == "true"
            r206 = client.get(url, headers={"Range": "bytes=0-1023"})
            assert r206.status_code == 206 and len(r206.content) == 1024

        # Verify speaking audio endpoint
        con = sqlite3.connect(ROOT / "data" / "omni_english.db")
        sp_id = con.execute("SELECT id FROM exam_sets WHERE lower(skill)='speaking' AND review_state='verified' LIMIT 1").fetchone()[0]
        con.close()
        rs = client.get(f"/api/exams/speaking-audio/{sp_id}")
        assert rs.status_code == 200 and exam_audio_engine.is_valid_audio_payload(rs.content)

    # 5. Verify EXAM_AUDIO_INTEGRITY_REPORT.json exists and records 0 remaining errors
    rep_path = ROOT / "EXAM_AUDIO_INTEGRITY_REPORT.json"
    assert rep_path.is_file(), f"Missing {rep_path}"
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    assert rep.get("published_100pct_audio_verified") is True, rep.get("totals")
    assert rep["totals"]["remaining_errors"] == 0

    print("V25_5_EXAM_AUDIO_GATE PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
