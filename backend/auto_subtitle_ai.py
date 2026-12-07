"""
ZopaSpeech subtitle bridge for legacy auto_subtitle_ai callers.
NEVER generates fake LLM/title placeholder sentences or synthetic timestamps.
"""
from __future__ import annotations

import asyncio
from typing import Any

try:
    from backend.zopaspeech_engine import run_truthful_youtube_extraction_sync
except ImportError:
    from zopaspeech_engine import run_truthful_youtube_extraction_sync  # type: ignore


async def auto_extract_or_transcribe(yt_id: str, title_hint: str = "") -> list[dict[str, Any]]:
    res = await asyncio.to_thread(
        run_truthful_youtube_extraction_sync,
        yt_id,
        title_hint=title_hint,
    )
    if res.get("transcript_status") == "READY":
        return list(res.get("segments") or [])
    return []
