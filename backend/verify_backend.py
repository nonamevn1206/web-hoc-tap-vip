"""Verification suite for OmniEnglish AI V3 backend & FastAPI TestClient."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import DB_PATH, app  # noqa: E402


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    counts = {
        "vocab": conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0],
        "vocab_fts": conn.execute("SELECT COUNT(*) FROM vocab_fts").fetchone()[0],
        "ipa_phonemes": conn.execute("SELECT COUNT(*) FROM ipa_phonemes").fetchone()[0],
        "grammar_modules": conn.execute("SELECT COUNT(*) FROM grammar_modules").fetchone()[0],
        "skill_tracks": conn.execute("SELECT COUNT(*) FROM skill_tracks").fetchone()[0],
        "exam_sets": conn.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0],
        "videos": conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0],
        "videos_with_transcript": conn.execute("SELECT COUNT(*) FROM videos WHERE has_transcript = 1").fetchone()[0],
        "video_segments": conn.execute("SELECT COUNT(*) FROM video_segments").fetchone()[0],
    }
    exam_qs = sum(len(json.loads(r[0] or "[]")) for r in conn.execute("SELECT questions_json FROM exam_sets").fetchall())
    counts["total_exam_questions"] = exam_qs
    conn.close()

    print("DB COUNTS:", json.dumps(counts, indent=2))
    assert counts["vocab"] >= 100000, f"vocab too low: {counts['vocab']}"
    assert counts["ipa_phonemes"] == 44, f"ipa_phonemes != 44: {counts['ipa_phonemes']}"
    assert counts["grammar_modules"] >= 60, f"grammar_modules < 60: {counts['grammar_modules']}"
    assert counts["skill_tracks"] >= 120, f"skill_tracks < 120: {counts['skill_tracks']}"
    assert counts["exam_sets"] >= 15, f"exam_sets < 15: {counts['exam_sets']}"
    assert counts["total_exam_questions"] >= 500, f"exam questions < 500: {counts['total_exam_questions']}"
    assert counts["videos"] >= 1500, f"videos < 1500: {counts['videos']}"
    assert counts["videos_with_transcript"] >= 40, f"pre-warmed transcripts < 40: {counts['videos_with_transcript']}"

    client = TestClient(app)

    checks = [
        ("GET", "/", None),
        ("GET", "/api/ipa/phonemes", None),
        ("GET", "/api/ipa/breakdown/international", None),
        ("GET", "/api/spelling/arena", None),
        ("GET", "/api/audio/tts?text=international&accent=US&rate=-35%25", None),
        ("GET", "/api/audio/word/accommodation?accent=UK&slow=1", None),
        ("GET", "/api/search?q=procurement&limit=10", None),
        ("GET", "/api/vocab/lookup/accommodation", None),
        ("GET", "/api/vocab/stats", None),
        ("GET", "/api/vocab/arena?count=5", None),
        ("GET", "/api/decks", None),
        ("GET", "/api/srs/due", None),
        ("GET", "/api/youtube/videos?page=1&limit=12", None),
        ("GET", "/api/youtube/videos?tag=%23songs&page=1&limit=12", None),
        ("GET", "/api/youtube/lessons", None),
        ("GET", "/api/grammar", None),
        ("GET", "/api/tracks", None),
        ("GET", "/api/tracks?skill=writing", None),
        ("GET", "/api/tracks?skill=speaking", None),
        ("GET", "/api/tracks?skill=reading_listening", None),
        ("GET", "/api/exams?exam_type=IELTS", None),
        ("GET", "/api/exams?exam_type=TOEIC", None),
        ("GET", "/api/exams?exam_type=APTIS", None),
        ("GET", "/api/exams/1", None),
        ("GET", "/api/exams/drill/Tenses", None),
        ("GET", "/api/analytics/dashboard", None),
        ("GET", "/api/settings", None),
        ("GET", "/api/db/proof", None),
        ("POST", "/api/ai/evaluate", {"mode": "writing", "text": "In recent decades, urban rail networks have mitigated traffic congestion significantly.", "task_type": "task2"}),
        ("POST", "/api/ai/evaluate", {"mode": "speaking", "text": "To be completely honest, living near a park keeps me calm after busy workdays.", "part": "Part 2", "duration_sec": 30}),
    ]

    for method, path, payload in checks:
        resp = client.get(path) if method == "GET" else client.post(path, json=payload)
        assert resp.status_code == 200, f"{method} {path} failed with {resp.status_code}: {resp.text[:300]}"
        if "/api/audio/" in path:
            assert "audio/mpeg" in resp.headers.get("content-type", ""), f"Bad audio content-type: {resp.headers}"
            assert len(resp.content) > 500, f"Audio MP3 too small: {len(resp.content)}"
        print(f"OK {method} {path} -> {resp.status_code}")

    # Test YouTube lesson detail on first video with transcript
    vids_res = client.get("/api/youtube/videos?has_transcript=1&limit=1").json()
    first_vid = vids_res["items"][0]["video_id"]
    det = client.get(f"/api/youtube/lesson/{first_vid}")
    assert det.status_code == 200 and len(det.json()["segments"]) > 0
    print(f"OK GET /api/youtube/lesson/{first_vid} -> {len(det.json()['segments'])} segments")

    # Verify IPA breakdown payload
    bd = client.get("/api/ipa/breakdown/international").json()
    assert bd["syllables"] == "in-ter-na-tion-al", f"Unexpected syllables: {bd}"
    print("OK syllables(international) =", bd["syllables"], "| phonics =", bd["phonics_breakdown"])
    print("ALL V3 BACKEND VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
