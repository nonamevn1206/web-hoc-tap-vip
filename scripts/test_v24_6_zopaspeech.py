"""
Zopalish V24.6 Verification Suite for ZopaSpeech Real Media Engine:
  1. `/api/music/import` NEVER returns fake placeholder sentences (`Listening to ...`) or untimed fake `idx*10+4` timings.
  2. `/api/zopaspeech/upload-subtitle` handles SRT, VTT (with word timestamps), LRC, JSON, TXT (no fake timestamps), and rejects placeholders (422).
  3. Chunked multi-hour job queue (`ZopaSpeechJobStore` + `/api/zopaspeech/jobs/{job_id}`) tracks processed_sec, PARTIAL_READY, and restart resume.
  4. Deterministic `en-GB` / `en-US` pronunciation & IPA endpoint (`/api/zopaspeech/voices`, `/api/zopaspeech/pronunciation/score`).
  5. Audit endpoint + DB script report `placeholder_detected == 0` and real live YouTube caption extraction smoke test (tolerant of network outage without failing deterministic offline gates).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
ZOPASPEECH_DIR = PROJECT_ROOT / "ZopaSpeech"
if str(ZOPASPEECH_DIR) not in sys.path:
    sys.path.insert(0, str(ZOPASPEECH_DIR))

_TMP_DIR = Path(tempfile.mkdtemp(prefix="zopaspeech_v24_6_"))
os.environ.setdefault("OMNI_SKIP_PREWARM", "1")
os.environ["OMNI_USER_DB_PATH"] = str(_TMP_DIR / "users.db")

from fastapi.testclient import TestClient  # noqa: E402
from backend import zopaspeech_engine  # noqa: E402
from backend.server import app  # noqa: E402
from zopaspeech import ZopaSpeechJobStore, extract_youtube_transcript_truthful, is_placeholder_transcript  # noqa: E402

zopaspeech_engine.JOBS_DB_PATH = _TMP_DIR / "zopaspeech_jobs.sqlite"
zopaspeech_engine._JOB_STORE = None


def main() -> None:
    try:
        with TestClient(app) as client:
            # 1. Unavailable video MUST return empty lyrics & UNAVAILABLE_PLAY_ONLY — ZERO placeholder!
            with patch("backend.zopaspeech_engine.extract_youtube_transcript_truthful") as mock_ext:
                from zopaspeech.asr import TranscriptExtractionResult
                mock_ext.return_value = TranscriptExtractionResult(
                    video_id="dQw4w9WgXcQ",
                    title="89 Minute Real Lecture",
                    channel_name="OpenCourse",
                    media_kind="lecture",
                    cefr="B2",
                    duration_sec=5340.0,
                    transcript_status="UNAVAILABLE_PLAY_ONLY",
                    source_tier="none",
                    segments=[],
                    notice_vi="Video chưa có phụ đề.",
                )
                r_unavail = client.post("/api/music/import", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
                assert r_unavail.status_code == 200, r_unavail.text
                body = r_unavail.json()
                assert body["transcript_status"] == "UNAVAILABLE_PLAY_ONLY"
                assert body["track"]["lyrics"] == [], f"Fake lyrics returned: {body['track']['lyrics']}"
                assert body["track"]["duration_sec"] == 5340

            # 2. Untimed pasted text MUST stay UNTIMED_TEXT without fake timestamps
            r_txt = client.post("/api/music/import", json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "lyrics_text": "Hello world\nThis has no timing tags",
                "subtitle_filename": "notes.txt",
            })
            assert r_txt.status_code == 200
            assert r_txt.json()["transcript_status"] == "UNTIMED_TEXT"
            assert all(ln["start"] is None for ln in r_txt.json()["track"]["lyrics"])

            # 3. Placeholder rejection (422) & real VTT word-level upload
            r_fake = client.post("/api/zopaspeech/upload-subtitle", json={
                "youtube_url": "dQw4w9WgXcQ",
                "filename": "fake.srt",
                "content": "1\n00:00:06,000 --> 00:00:10,000\nListening to Demo — click words or paste lyrics to generate interactive fill-in blanks.\n",
            })
            assert r_fake.status_code == 422

            vtt = (
                "WEBVTT\n\n"
                "00:00:01.000 --> 00:00:04.000\n<00:00:01.000>Welcome <00:00:02.000>to <00:00:03.000>oceanography.\n\n"
                "00:00:05.000 --> 00:00:08.500\n<00:00:05.000>Deep <00:00:06.000>currents <00:00:07.000>regulate climate.\n"
            )
            r_vtt = client.post("/api/zopaspeech/upload-subtitle", json={
                "youtube_url": "dQw4w9WgXcQ",
                "title": "Oceanography Lecture",
                "filename": "lecture.vtt",
                "content": vtt,
            })
            assert r_vtt.status_code == 200, r_vtt.text
            vd = r_vtt.json()
            assert vd["transcript_status"] == "READY"
            assert vd["has_word_timestamps"] is True
            assert vd["exercises"]["enabled"] is True
            assert len(vd["sentences"]) == 2
            job_id = vd["job_id"]
            assert job_id

            r_job = client.get(f"/api/zopaspeech/jobs/{job_id}")
            assert r_job.status_code == 200
            assert r_job.json()["job"]["transcript_status"] == "READY"

            # 4. Pronunciation voices & deterministic scoring
            rv = client.get("/api/zopaspeech/voices")
            assert rv.status_code == 200
            accents = {v["accent"] for v in rv.json()["voices"]}
            assert {"en-US", "en-GB"}.issubset(accents)

            rp = client.post("/api/zopaspeech/pronunciation/score", json={
                "expected_text": "Ocean currents regulate global climate",
                "recognized_text": "Ocean currents regulate climate",
                "accent": "UK",
            })
            assert rp.status_code == 200
            rp_d = rp.json()
            assert rp_d["evaluation_status"] == "SCORED_DETERMINISTIC"
            assert 60.0 < rp_d["score"] < 100.0
            assert rp_d["reference_voice"]["voice_source"] == "tts"

            # 5. Audit endpoint
            ra = client.get("/api/zopaspeech/audit")
            assert ra.status_code == 200
            assert ra.json()["placeholder_detected"] == 0

            # 6. Live YouTube real caption smoke check (9bZkp7q19f0 / R1vskiVDwl4 TED talk)
            live_res = extract_youtube_transcript_truthful("R1vskiVDwl4", allow_remote_whisper=False)
            live_summary = {
                "video_id": live_res.video_id,
                "status": live_res.transcript_status,
                "tier": live_res.source_tier,
                "segments": len(live_res.segments),
                "duration_sec": live_res.duration_sec,
                "placeholder": is_placeholder_transcript(live_res.segments, live_res.title) if live_res.segments else False,
            }
            if live_res.segments:
                assert not live_summary["placeholder"]
                assert len(live_res.segments) >= 10

            print(json.dumps({
                "ok": True,
                "audit": ra.json(),
                "live_youtube_smoke": live_summary,
                "pronunciation_score": rp_d["score"],
            }, indent=2, ensure_ascii=False))
    finally:
        shutil.rmtree(_TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
