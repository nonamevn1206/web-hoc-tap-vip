"""FastAPI router & Turso/SQLite bridge for ZopaSpeech Real Media Engine (V24.6)."""
from __future__ import annotations

import asyncio
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ZOPASPEECH_DIR = PROJECT_ROOT / "ZopaSpeech"
if str(ZOPASPEECH_DIR) not in sys.path:
    sys.path.insert(0, str(ZOPASPEECH_DIR))

from zopaspeech import (  # noqa: E402
    ZopaSpeechJobStore,
    build_exercises_from_transcript,
    classify_media_kind,
    evaluate_pronunciation_deterministic,
    extract_youtube_transcript_truthful,
    is_placeholder_transcript,
    parse_subtitle_payload,
    resolve_tts_voice,
    segment_by_meaning_and_pause,
    text_to_ipa_summary,
)
from zopaspeech.asr import extract_youtube_id  # noqa: E402

router = APIRouter(prefix="/api/zopaspeech", tags=["zopaspeech"])
JOBS_DB_PATH = PROJECT_ROOT / ".cache" / "zopaspeech_jobs.sqlite"
_JOB_STORE: ZopaSpeechJobStore | None = None


def get_job_store() -> ZopaSpeechJobStore:
    global _JOB_STORE
    if _JOB_STORE is None or _JOB_STORE.db_path != JOBS_DB_PATH:
        _JOB_STORE = ZopaSpeechJobStore(JOBS_DB_PATH)
    return _JOB_STORE


class ZopaSpeechImportPayload(BaseModel):
    url: str = Field(..., min_length=4, max_length=512)
    title: str = Field(default="", max_length=240)
    channel_name: str = Field(default="", max_length=160)
    tag: str = Field(default="#daily", max_length=64)


class ZopaSpeechSubtitlePayload(BaseModel):
    media_key: str = Field(default="", max_length=128)
    youtube_url: str = Field(default="", max_length=512)
    title: str = Field(default="", max_length=240)
    filename: str = Field(default="subtitles.srt", max_length=120)
    content: str = Field(..., min_length=2, max_length=2_000_000)


class ZopaSpeechPronunciationPayload(BaseModel):
    expected_text: str = Field(..., min_length=1, max_length=2000)
    recognized_text: str = Field(default="", max_length=2000)
    accent: str = Field(default="US", max_length=16)


def run_truthful_youtube_extraction_sync(
    url_or_id: str,
    *,
    title_hint: str = "",
    channel_hint: str = "",
) -> dict[str, Any]:
    yt_id = extract_youtube_id(url_or_id)
    if not yt_id:
        raise HTTPException(status_code=400, detail="Video ID hoặc URL YouTube không hợp lệ.")
    res = extract_youtube_transcript_truthful(
        yt_id,
        title_hint=title_hint,
        channel_hint=channel_hint,
        allow_remote_whisper=True,
    )
    store = get_job_store()
    media_key = f"yt:{yt_id}"
    sha = hashlib.sha256(
        json.dumps([s["text"] for s in res.segments], ensure_ascii=False).encode("utf-8")
    ).hexdigest() if res.segments else ""

    if res.transcript_status == "READY" and res.segments:
        job = store.create_chunked_job(
            media_key=media_key,
            title=res.title,
            total_duration_sec=res.duration_sec,
            chunk_sec=max(300.0, res.duration_sec or 300.0),
            sha256=sha,
            media_kind=res.media_kind,
        )
        if job.get("transcript_status") != "READY":
            store.complete_chunk(
                job["job_id"],
                0,
                res.segments,
                source_tier=res.source_tier,
                has_word_timestamps=res.has_word_timestamps,
            )
            job = store.get_job(job["job_id"]) or job
    else:
        job = {"job_id": "", "progress_pct": 0.0, "chunks_total": 0, "chunks_done": 0}

    exercises = build_exercises_from_transcript(
        res.segments,
        transcript_status=res.transcript_status,
    )
    return {
        "ok": True,
        "video_id": yt_id,
        "youtube_id": yt_id,
        "title": res.title,
        "channel_name": res.channel_name,
        "media_kind": res.media_kind,
        "cefr": res.cefr,
        "duration_sec": int(round(res.duration_sec)),
        "transcript_status": res.transcript_status,
        "has_transcript": 1 if res.transcript_status == "READY" else 0,
        "transcript_unavailable": res.transcript_status != "READY",
        "has_word_timestamps": res.has_word_timestamps,
        "source_tier": res.source_tier,
        "voice_source": res.voice_source,
        "sentence_count": len(res.segments),
        "segments": res.segments,
        "sentences": res.segments,
        "exercises": exercises,
        "job_id": job.get("job_id") or "",
        "progress_pct": job.get("progress_pct", 100.0 if res.transcript_status == "READY" else 0.0),
        "notice_vi": res.notice_vi,
    }


@router.post("/import")
async def import_media_truthful(payload: ZopaSpeechImportPayload) -> dict[str, Any]:
    return await asyncio.to_thread(
        run_truthful_youtube_extraction_sync,
        payload.url.strip(),
        title_hint=payload.title.strip(),
        channel_hint=payload.channel_name.strip(),
    )


@router.post("/upload-subtitle")
async def upload_subtitle_file(payload: ZopaSpeechSubtitlePayload) -> dict[str, Any]:
    parsed = parse_subtitle_payload(payload.content, payload.filename)
    if parsed.status == "INVALID_PLACEHOLDER":
        raise HTTPException(status_code=422, detail="Từ chối nội dung phụ đề giả / placeholder.")
    if parsed.status == "EMPTY" or not parsed.segments:
        raise HTTPException(status_code=400, detail="Không tìm thấy câu phụ đề hợp lệ trong nội dung đã tải.")

    segments = (
        segment_by_meaning_and_pause(parsed.segments)
        if parsed.has_timestamps
        else parsed.segments
    )
    yt_id = extract_youtube_id(payload.youtube_url or payload.media_key) or ""
    media_key = payload.media_key.strip() or (f"yt:{yt_id}" if yt_id else f"sub:{hashlib.sha256(payload.content.encode('utf-8')).hexdigest()[:12]}")
    media_kind = classify_media_kind(payload.title, segments=segments)
    sha = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()

    store = get_job_store()
    if parsed.status == "READY" and parsed.has_timestamps:
        job = store.create_chunked_job(
            media_key=media_key,
            title=payload.title or payload.filename,
            total_duration_sec=parsed.total_duration_sec,
            chunk_sec=max(300.0, parsed.total_duration_sec or 300.0),
            sha256=sha,
            media_kind=media_kind,
        )
        if job.get("transcript_status") != "READY":
            store.complete_chunk(
                job["job_id"],
                0,
                segments,
                source_tier=f"user_upload_{parsed.format}",
                has_word_timestamps=parsed.has_word_timestamps,
            )
            job = store.get_job(job["job_id"]) or job
    else:
        job = {"job_id": "", "progress_pct": 0.0}

    exercises = build_exercises_from_transcript(segments, transcript_status=parsed.status)
    return {
        "ok": True,
        "media_key": media_key,
        "youtube_id": yt_id,
        "format": parsed.format,
        "transcript_status": parsed.status,
        "has_timestamps": parsed.has_timestamps,
        "has_word_timestamps": parsed.has_word_timestamps,
        "duration_sec": int(round(parsed.total_duration_sec)),
        "sentence_count": len(segments),
        "segments": segments,
        "sentences": segments,
        "exercises": exercises,
        "job_id": job.get("job_id") or "",
        "notice_vi": parsed.notice,
    }


@router.get("/jobs/{job_id}")
async def get_zopaspeech_job(job_id: str) -> dict[str, Any]:
    job = get_job_store().get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tiến trình ZopaSpeech.")
    return {"ok": True, "job": job}


@router.get("/voices")
async def list_pronunciation_voices() -> dict[str, Any]:
    return {
        "ok": True,
        "voices": [
            resolve_tts_voice("US", "female"),
            resolve_tts_voice("US", "male"),
            resolve_tts_voice("UK", "female"),
            resolve_tts_voice("UK", "male"),
        ],
    }


@router.post("/pronunciation/score")
async def score_pronunciation(payload: ZopaSpeechPronunciationPayload) -> dict[str, Any]:
    voice = resolve_tts_voice(payload.accent)
    ev = evaluate_pronunciation_deterministic(payload.expected_text, payload.recognized_text)
    return {
        **ev,
        "reference_voice": voice,
        "ipa_summary": text_to_ipa_summary(payload.expected_text),
    }


@router.get("/audit")
async def audit_media_catalog() -> dict[str, Any]:
    """Summarize truthful vs quarantined/missing transcripts across local curriculum & omni DBs."""
    omni_db = PROJECT_ROOT / "data" / "omni_english.db"
    summary: dict[str, Any] = {
        "ok": True,
        "videos_total": 0,
        "videos_with_real_transcript": 0,
        "placeholder_detected": 0,
        "coverage_statuses": {},
    }
    if omni_db.is_file():
        with closing(sqlite3.connect(f"file:{omni_db.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)) as conn:
            conn.row_factory = sqlite3.Row
            summary["videos_total"] = int(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0])
            rows = conn.execute("SELECT id, title FROM videos WHERE has_transcript = 1").fetchall()
            real_ok = 0
            bad = 0
            for r in rows:
                segs = [dict(x) for x in conn.execute("SELECT text, start_sec, duration_sec FROM video_segments WHERE video_ref_id = ?", (r["id"],)).fetchall()]
                if is_placeholder_transcript(segs, title=r["title"]):
                    bad += 1
                else:
                    real_ok += 1
            summary["videos_with_real_transcript"] = real_ok
            summary["placeholder_detected"] = bad

    audit_path = PROJECT_ROOT / "docs" / "v24_reports" / "MEDIA_COVERAGE_AUDIT.json"
    if audit_path.is_file():
        try:
            audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
            summary["coverage_statuses"] = audit_data.get("overall_status_counts") or {}
            summary["by_collection"] = audit_data.get("collections") or {}
            summary["audit_generated_at"] = audit_data.get("generated_at_utc") or ""
        except Exception:
            pass
    return summary
