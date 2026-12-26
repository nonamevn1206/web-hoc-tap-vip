"""
V5.6 Music Timing & Calibration API Router.

Provides:
- GET /api/immersion/music/{track_id}/timing
- PUT /api/immersion/music/{track_id}/timing
"""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INSTRUMENTAL_GAP_THRESHOLD_MS = 8000
ALLOWED_REVIEW_STATES = {
    "verified_reference",
    "verified_pd_original",
    "auto_normalized_needs_review",
    "user_calibrated",
    "rights_redacted_commercial",
}
ALLOWED_TIMING_SOURCES = {
    "manual_calibrated_v56",
    "beat_grid_webaudio_v16",
    "lrc_imported_end_normalized",
    "user_calibrated",
    "rights_redacted_commercial",
}


def classify_music_timing(
    lines: list[dict[str, Any]],
    dur_sec: int,
    review_state: str,
    timing_source: str,
    license_type: str = "reference_excerpt_unverified",
) -> dict[str, Any]:
    """Compute truthful timing_status & coverage_ratio without fake-syncing incomplete lyrics."""
    count = len(lines)
    if count == 0:
        return {
            "timing_status": "UNTIMED",
            "coverage_ratio": 0.0,
            "is_monotonic": True,
            "line_count": 0,
            "license_type": license_type,
        }

    has_timestamps = True
    is_monotonic = True
    prev_end = -1
    max_end_ms = 0
    for ln in lines:
        st_raw = ln.get("start_ms")
        en_raw = ln.get("end_ms")
        if st_raw is None:
            st_raw = round(float(ln.get("start") or 0.0) * 1000) if ln.get("start") is not None else None
        if en_raw is None:
            en_raw = round(float(ln.get("end") or 0.0) * 1000) if ln.get("end") is not None else None
        if st_raw is None or en_raw is None or int(en_raw) <= int(st_raw):
            has_timestamps = False
            break
        st_i = int(st_raw)
        en_i = int(en_raw)
        if st_i < prev_end:
            is_monotonic = False
        prev_end = en_i
        if en_i > max_end_ms:
            max_end_ms = en_i

    dur_ms = max(0, int(dur_sec or 0) * 1000)
    coverage_ratio = round(min(1.0, max_end_ms / dur_ms), 3) if dur_ms > 0 else (1.0 if max_end_ms > 0 else 0.0)

    if not has_timestamps:
        status = "UNTIMED"
    elif (
        is_monotonic
        and count >= 8
        and coverage_ratio >= 0.75
        and review_state in ("verified_reference", "verified_pd_original", "user_calibrated")
    ):
        status = "VERIFIED_SYNCED"
    else:
        status = "PARTIAL"

    return {
        "timing_status": status,
        "coverage_ratio": coverage_ratio,
        "is_monotonic": is_monotonic,
        "line_count": count,
        "license_type": license_type,
        "timing_source": timing_source,
    }

router = APIRouter(tags=["music-timing"])


def _resolve_db_path() -> Path:
    if os.environ.get("ZOPALISH_V09_STAGE") == "1":
        return PROJECT_ROOT / ".cache" / "v09" / "curriculum.db"
    return PROJECT_ROOT / "data" / "omni_english.db"


def _open_ro() -> sqlite3.Connection:
    db_path = _resolve_db_path()
    if not db_path.exists():
        raise HTTPException(status_code=503, detail="Curriculum database not found.")
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _open_rw() -> sqlite3.Connection:
    db_path = _resolve_db_path()
    if not db_path.exists():
        raise HTTPException(status_code=503, detail="Curriculum database not found.")
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_music_hot_indexes() -> dict[str, Any]:
    """Safely ensure non-destructive hot indexes on music_tracks if DB is writable."""
    db_path = _resolve_db_path()
    if not db_path.exists():
        return {"applied": False, "reason": "db_missing"}
    try:
        conn = _open_rw()
        try:
            conn.execute("CREATE INDEX IF NOT EXISTS idx_music_tracks_lower_genre ON music_tracks(lower(genre), id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_music_tracks_upper_cefr ON music_tracks(upper(cefr), id)")
            conn.commit()
            return {"applied": True, "indexes": ["idx_music_tracks_lower_genre", "idx_music_tracks_upper_cefr"]}
        finally:
            conn.close()
    except sqlite3.OperationalError as exc:
        return {"applied": False, "reason": f"readonly_or_locked:{str(exc)[:80]}"}


class MusicTimingLinePayload(BaseModel):
    start_ms: int = Field(..., ge=0)
    end_ms: int = Field(..., gt=0)
    en: str = Field(..., min_length=1, max_length=500)
    vi: str = Field("", max_length=600)
    key_phrase: str | None = Field(None, max_length=200)
    words_ms: list[dict[str, Any]] | None = None
    has_word_timing: bool = False


class MusicTimingUpdatePayload(BaseModel):
    global_offset_ms: int = Field(0, ge=-300_000, le=300_000)
    edition: str = Field("official_audio_sync", min_length=1, max_length=80)
    review_state: str = Field("user_calibrated", min_length=1, max_length=60)
    timing_source: str | None = Field(None, max_length=60)
    lines: list[MusicTimingLinePayload] = Field(..., min_length=1, max_length=1000)


def _detect_gaps(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    if not lines:
        return gaps
    if lines[0]["start_ms"] > INSTRUMENTAL_GAP_THRESHOLD_MS:
        gaps.append(
            {
                "start_ms": 0,
                "end_ms": lines[0]["start_ms"],
                "duration_ms": lines[0]["start_ms"],
                "kind": "intro",
            }
        )
    for i in range(len(lines) - 1):
        g_start = lines[i]["end_ms"]
        g_end = lines[i + 1]["start_ms"]
        if g_end - g_start > INSTRUMENTAL_GAP_THRESHOLD_MS:
            gaps.append(
                {
                    "start_ms": g_start,
                    "end_ms": g_end,
                    "duration_ms": g_end - g_start,
                    "kind": "interlude",
                }
            )
    return gaps


def _format_track_timing(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    dur_sec = int(d.get("duration_sec") or 0)
    yt_id = str(d.get("youtube_id") or "")
    try:
        parsed = json.loads(d.get("lyrics_json") or "{}")
    except Exception:
        parsed = {}

    if isinstance(parsed, list):
        raw_lines = parsed
        parsed_dict: dict[str, Any] = {}
    elif isinstance(parsed, dict):
        raw_lines = parsed.get("lines") or []
        parsed_dict = parsed
    else:
        raw_lines = []
        parsed_dict = {}

    rec_id = parsed_dict.get("recording_identity") or {
        "provider": "youtube",
        "provider_id": yt_id,
        "duration_sec": dur_sec,
        "edition": "official_audio_sync",
    }
    global_offset_ms = int(
        parsed_dict.get("global_offset_ms")
        if parsed_dict.get("global_offset_ms") is not None
        else round(float(parsed_dict.get("sync_offset_sec") or 0.0) * 1000)
    )
    timing_source = str(parsed_dict.get("timing_source") or "lrc_imported_end_normalized")
    review_state = str(parsed_dict.get("review_state") or "auto_normalized_needs_review")

    norm_lines: list[dict[str, Any]] = []
    for ln in raw_lines:
        if not isinstance(ln, dict):
            continue
        st_ms = int(ln["start_ms"]) if ln.get("start_ms") is not None else int(round(float(ln.get("start") or 0.0) * 1000))
        en_ms = int(ln["end_ms"]) if ln.get("end_ms") is not None else (int(round(float(ln["end"]) * 1000)) if ln.get("end") is not None else st_ms + 3500)
        item: dict[str, Any] = {
            "start_ms": st_ms,
            "end_ms": en_ms,
            "start": round(st_ms / 1000.0, 3),
            "end": round(en_ms / 1000.0, 3),
            "en": str(ln.get("en") or ""),
            "vi": str(ln.get("vi") or ""),
            "has_word_timing": bool(ln.get("has_word_timing") and ln.get("words_ms")),
        }
        if ln.get("section"):
            item["section"] = str(ln["section"])
        if ln.get("key_phrase"):
            item["key_phrase"] = str(ln["key_phrase"])
        if ln.get("words_ms"):
            item["words_ms"] = ln["words_ms"]
        norm_lines.append(item)

    gaps = parsed_dict.get("instrumental_gaps")
    if not isinstance(gaps, list):
        gaps = _detect_gaps(norm_lines)

    license_type = str(
        parsed_dict.get("license_type")
        or (
            "verified_pd_original"
            if review_state == "verified_pd_original"
            else "reference_excerpt_unverified"
        )
    )
    source_attribution = str(
        parsed_dict.get("source_attribution")
        or (
            rec_id.get("source_attribution")
            if isinstance(rec_id, dict) and rec_id.get("source_attribution")
            else "YouTube / Zopalish Timing Registry"
        )
    )
    meta_cls = classify_music_timing(
        norm_lines,
        dur_sec=dur_sec,
        review_state=review_state,
        timing_source=timing_source,
        license_type=license_type,
    )

    return {
        "ok": True,
        "track_id": int(d["id"]),
        "id": int(d["id"]),
        "slug": d["slug"],
        "title": d["title"],
        "artist": d["artist"],
        "genre": d["genre"],
        "cefr": d["cefr"],
        "youtube_id": yt_id,
        "duration_sec": dur_sec,
        "recording_identity": rec_id,
        "global_offset_ms": global_offset_ms,
        "sync_offset_sec": round(global_offset_ms / 1000.0, 3),
        "timing_source": timing_source,
        "review_state": review_state,
        "timing_status": meta_cls["timing_status"],
        "coverage_ratio": meta_cls["coverage_ratio"],
        "is_monotonic": meta_cls["is_monotonic"],
        "line_count": meta_cls["line_count"],
        "license_type": license_type,
        "source_attribution": source_attribution,
        "local_audio_url": str(parsed_dict.get("local_audio_url") or ""),
        "instrumental_gaps": gaps,
        "lines": norm_lines,
    }


@router.get("/api/immersion/music/{track_id}/timing")
async def get_music_timing(track_id: int) -> dict[str, Any]:
    def _q() -> dict[str, Any] | None:
        conn = _open_ro()
        try:
            row = conn.execute("SELECT * FROM music_tracks WHERE id = ?", (track_id,)).fetchone()
            return _format_track_timing(row) if row else None
        finally:
            conn.close()

    result = await asyncio.to_thread(_q)
    if not result:
        raise HTTPException(status_code=404, detail="Music track not found")
    return result


@router.put("/api/immersion/music/{track_id}/timing")
async def update_music_timing(track_id: int, payload: MusicTimingUpdatePayload) -> dict[str, Any]:
    review_state = payload.review_state.strip()
    if review_state not in ALLOWED_REVIEW_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid review_state '{review_state}'. Must be one of {sorted(ALLOWED_REVIEW_STATES)}.",
        )

    timing_source = (payload.timing_source or "manual_calibrated_v56").strip()
    if timing_source not in ALLOWED_TIMING_SOURCES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid timing_source '{timing_source}'. Must be one of {sorted(ALLOWED_TIMING_SOURCES)}.",
        )

    edition = payload.edition.strip()

    def _save() -> dict[str, Any]:
        conn = _open_rw()
        try:
            row = conn.execute("SELECT * FROM music_tracks WHERE id = ?", (track_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Music track not found")

            dur_sec = int(row["duration_sec"] or 0)
            dur_ms = dur_sec * 1000 if dur_sec > 0 else None

            normalized_lines: list[dict[str, Any]] = []
            prev_end = -1
            for idx, ln in enumerate(payload.lines):
                en_text = ln.en.strip()
                if not en_text:
                    raise HTTPException(status_code=422, detail=f"Line {idx + 1}: English lyric cannot be empty.")
                if not (0 <= ln.start_ms < ln.end_ms):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Line {idx + 1}: must satisfy 0 <= start_ms ({ln.start_ms}) < end_ms ({ln.end_ms}).",
                    )
                if dur_ms is not None and ln.end_ms > dur_ms:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Line {idx + 1}: end_ms ({ln.end_ms}) exceeds track duration ({dur_ms} ms).",
                    )
                if idx > 0 and ln.start_ms < prev_end:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Line {idx + 1}: start_ms ({ln.start_ms}) overlaps previous line end_ms ({prev_end}).",
                    )
                prev_end = ln.end_ms

                has_words = bool(ln.words_ms and len(ln.words_ms) > 0)
                entry: dict[str, Any] = {
                    "start_ms": int(ln.start_ms),
                    "end_ms": int(ln.end_ms),
                    "start": round(ln.start_ms / 1000.0, 3),
                    "end": round(ln.end_ms / 1000.0, 3),
                    "en": en_text,
                    "vi": ln.vi.strip(),
                    "has_word_timing": has_words,
                }
                if ln.key_phrase and ln.key_phrase.strip():
                    entry["key_phrase"] = ln.key_phrase.strip()
                if has_words and ln.words_ms is not None:
                    entry["words_ms"] = ln.words_ms
                normalized_lines.append(entry)

            gaps = _detect_gaps(normalized_lines)
            structured = {
                "recording_identity": {
                    "provider": "youtube",
                    "provider_id": str(row["youtube_id"] or ""),
                    "duration_sec": dur_sec,
                    "edition": edition,
                },
                "global_offset_ms": int(payload.global_offset_ms),
                "sync_offset_sec": round(int(payload.global_offset_ms) / 1000.0, 3),
                "timing_source": timing_source,
                "review_state": review_state,
                "instrumental_gaps": gaps,
                "lines": normalized_lines,
            }

            with conn:
                conn.execute(
                    "UPDATE music_tracks SET lyrics_json = ? WHERE id = ?",
                    (json.dumps(structured, ensure_ascii=False), track_id),
                )
            updated = conn.execute("SELECT * FROM music_tracks WHERE id = ?", (track_id,)).fetchone()
            assert updated is not None
            return _format_track_timing(updated)
        finally:
            conn.close()

    return await asyncio.to_thread(_save)
