from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ZOPASPEECH_DIR = Path(__file__).resolve().parent.parent
if str(ZOPASPEECH_DIR) not in sys.path:
    sys.path.insert(0, str(ZOPASPEECH_DIR))

from zopaspeech import (  # noqa: E402
    ZopaSpeechJobStore,
    build_exercises_from_transcript,
    classify_media_kind,
    evaluate_pronunciation_deterministic,
    is_placeholder_transcript,
    parse_subtitle_payload,
    resolve_tts_voice,
    segment_by_meaning_and_pause,
)


class ZopaSpeechTests(unittest.TestCase):
    def test_srt_and_vtt_word_timings_and_placeholders_rejected(self) -> None:
        srt = (
            "1\n00:00:01,000 --> 00:00:04,500\nWelcome back to our science lesson.\n\n"
            "2\n00:00:05,000 --> 00:00:09,000\nToday we explore marine biodiversity.\n"
        )
        res = parse_subtitle_payload(srt, "lecture.srt")
        self.assertEqual(res.status, "READY")
        self.assertTrue(res.has_timestamps)
        self.assertFalse(res.has_word_timestamps)
        self.assertEqual(len(res.segments), 2)

        vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "<00:00:01.000>Hello <00:00:02.000>everyone <00:00:03.000>here\n"
        )
        wv = parse_subtitle_payload(vtt, "talk.vtt")
        self.assertEqual(wv.status, "READY")
        self.assertTrue(wv.has_word_timestamps)
        self.assertEqual(len(wv.segments[0]["words"]), 3)

        fake_srt = "1\n00:00:06,000 --> 00:00:10,000\nListening to Cool Video — click words or paste lyrics to generate interactive fill-in blanks.\n"
        fres = parse_subtitle_payload(fake_srt, "fake.srt")
        self.assertEqual(fres.status, "INVALID_PLACEHOLDER")
        self.assertTrue(is_placeholder_transcript([{"text": "Cool Video"}], title="Cool Video"))

    def test_lrc_json3_and_untimed_txt_never_fake_timestamps(self) -> None:
        lrc = "[00:12.50]First real lyric line\n[00:17.20]Second real lyric line\n"
        lr = parse_subtitle_payload(lrc, "song.lrc")
        self.assertEqual(lr.status, "READY")
        self.assertTrue(lr.has_timestamps)
        self.assertEqual(lr.segments[0]["start_sec"], 12.5)

        json3 = json.dumps({
            "events": [
                {"tStartMs": 5340000, "dDurationMs": 4000, "segs": [{"utf8": "At minute "}, {"utf8": "89 ", "tOffsetMs": 600}, {"utf8": "we conclude.", "tOffsetMs": 1200}]}
            ]
        })
        jr = parse_subtitle_payload(json3, "long.json")
        self.assertEqual(jr.status, "READY")
        self.assertTrue(jr.has_word_timestamps)
        self.assertGreater(jr.total_duration_sec, 5340.0)

        txt = "Line one without timing\nLine two without timing\n"
        tr = parse_subtitle_payload(txt, "plain.txt")
        self.assertEqual(tr.status, "UNTIMED_TEXT")
        self.assertFalse(tr.has_timestamps)
        self.assertIsNone(tr.segments[0]["start_sec"])

    def test_multi_hour_chunked_queue_resume_and_partial_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "zs.sqlite"
            store = ZopaSpeechJobStore(db_path)
            # 89 minutes = 5340s
            job = store.create_chunked_job(media_key="yt:long89m", title="89 Min Lecture", total_duration_sec=5340.0, chunk_sec=1800.0, sha256="abc")
            self.assertEqual(job["chunks_total"], 3)
            self.assertEqual(job["transcript_status"], "QUEUED")

            ch0 = store.next_pending_chunk(job["job_id"])
            self.assertIsNotNone(ch0)
            after0 = store.complete_chunk(job["job_id"], ch0["chunk_idx"], [{"start_sec": 1.0, "duration_sec": 3.0, "text": "Welcome to part one."}], has_word_timestamps=True)
            self.assertEqual(after0["transcript_status"], "PARTIAL_READY")
            self.assertGreater(after0["progress_pct"], 30.0)

            # Re-open store simulating process restart; complete remaining chunks
            store2 = ZopaSpeechJobStore(db_path)
            while True:
                nxt = store2.next_pending_chunk(job["job_id"])
                if not nxt:
                    break
                store2.complete_chunk(job["job_id"], nxt["chunk_idx"], [{"start_sec": nxt["start_sec"] + 1.0, "duration_sec": 3.0, "text": f"Chunk {nxt['chunk_idx']} speech."}], has_word_timestamps=False)
            final = store2.get_job(job["job_id"])
            self.assertEqual(final["transcript_status"], "READY")
            self.assertEqual(final["chunks_done"], 3)
            self.assertEqual(final["progress_pct"], 100.0)

            # Cached reuse check
            cached = store2.create_chunked_job(media_key="yt:long89m", title="89 Min Lecture", total_duration_sec=5340.0, chunk_sec=1800.0, sha256="abc")
            self.assertEqual(cached["job_id"], job["job_id"])

    def test_classifier_exercise_gating_and_pronunciation(self) -> None:
        self.assertEqual(classify_media_kind("TED Talk Lecture on Climate"), "lecture")
        segs = segment_by_meaning_and_pause([
            {"start_sec": 1.0, "duration_sec": 1.5, "text": "Climate change affects"},
            {"start_sec": 2.6, "duration_sec": 1.5, "text": "coastal cities."},
            {"start_sec": 6.0, "duration_sec": 2.0, "text": "Renewable energy lowers carbon emissions."},
        ])
        self.assertEqual(len(segs), 2)
        ex_ready = build_exercises_from_transcript(segs, transcript_status="READY")
        self.assertTrue(ex_ready["enabled"])
        self.assertGreaterEqual(len(ex_ready["cloze"]), 2)

        ex_blocked = build_exercises_from_transcript(segs, transcript_status="UNAVAILABLE_PLAY_ONLY")
        self.assertFalse(ex_blocked["enabled"])

        uk = resolve_tts_voice("UK", "female")
        self.assertEqual(uk["accent"], "en-GB")
        self.assertEqual(uk["voice_source"], "tts")

        sc1 = evaluate_pronunciation_deterministic("Renewable energy lowers carbon emissions", "Renewable energy lowers carbon emissions")
        sc2 = evaluate_pronunciation_deterministic("Renewable energy lowers carbon emissions", "Renewable energy")
        self.assertEqual(sc1["score"], 100.0)
        self.assertLess(sc2["score"], 60.0)
        self.assertEqual(evaluate_pronunciation_deterministic("Hello", "")["evaluation_status"], "NO_SPEECH_INPUT")


if __name__ == "__main__":
    unittest.main()
