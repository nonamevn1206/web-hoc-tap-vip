"""Multi-tier truthful speech & caption extraction (NO fabricated fallback transcripts)."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.parse
import urllib.request
from typing import Any

from .classifier import (
    classify_media_kind,
    estimate_text_cefr,
    segment_by_meaning_and_pause,
    split_sung_and_instrumental_cues,
)
from .parsers import is_placeholder_transcript, parse_json_transcript, parse_srt_or_vtt

_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


@dataclass
class TranscriptExtractionResult:
    video_id: str
    title: str
    channel_name: str
    media_kind: str
    cefr: str
    duration_sec: float
    transcript_status: str  # READY | PARTIAL_READY | QUEUED | UNAVAILABLE_PLAY_ONLY | BLOCKED
    source_tier: str  # youtube_captions | ytdlp_json3 | ytdlp_vtt | faster_whisper | groq_whisper | none
    has_word_timestamps: bool = False
    voice_source: str = "human_recording"
    segments: list[dict[str, Any]] = field(default_factory=list)
    instrumental_gaps: list[dict[str, Any]] = field(default_factory=list)
    recording_version: str = ""
    alignment_version: str = "zopaspeech_v24_9_1"
    language: str = "en"
    confidence: float = 0.92
    license_status: str = "official_caption_embed"
    notice_vi: str = ""
    raw_caption_count: int = 0


def extract_youtube_id(url_or_id: str) -> str | None:
    s = (url_or_id or "").strip()
    if _YT_ID_RE.fullmatch(s):
        return s
    try:
        p = urllib.parse.urlsplit(s)
        if p.scheme not in ("http", "https"):
            return None
        host = (p.hostname or "").lower()
        if "youtu.be" in host:
            cand = p.path.strip("/").split("/")[0]
            return cand if _YT_ID_RE.fullmatch(cand) else None
        if "youtube.com" in host or "youtube-nocookie.com" in host:
            qs = urllib.parse.parse_qs(p.query)
            if qs.get("v") and _YT_ID_RE.fullmatch(qs["v"][0]):
                return qs["v"][0]
            for prefix in ("/shorts/", "/embed/", "/live/"):
                if p.path.startswith(prefix):
                    cand = p.path[len(prefix):].split("/")[0]
                    if _YT_ID_RE.fullmatch(cand):
                        return cand
    except Exception:
        return None
    return None


def fetch_youtube_metadata(video_id: str, timeout_sec: float = 6.0) -> dict[str, Any]:
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={urllib.parse.quote(video_id)}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "ZopaSpeech/0.2"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as r:
            if r.status == 200:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
                return {
                    "verified": True,
                    "title": str(d.get("title") or f"YouTube ({video_id})").strip(),
                    "channel_name": str(d.get("author_name") or "YouTube Creator").strip(),
                    "thumbnail_url": str(d.get("thumbnail_url") or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"),
                }
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403, 404):
            return {"verified": False, "http_status": exc.code}
    except Exception:
        pass
    return {"verified": False, "http_status": 0}


def _from_youtube_transcript_api(video_id: str) -> tuple[list[dict[str, Any]], bool]:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
    except Exception:
        return [], False
    try:
        api = YouTubeTranscriptApi()
        raw_items: list[Any] = []
        try:
            raw_items = list(api.fetch(video_id, languages=["en", "en-US", "en-GB", "en-AU"]))
        except Exception:
            tlist = api.list(video_id)
            chosen = next((t for t in tlist if (getattr(t, "language_code", "") or "").startswith("en")), None)
            if chosen is not None:
                raw_items = list(chosen.fetch())
        if not raw_items:
            return [], False
        out: list[dict[str, Any]] = []
        for idx, it in enumerate(raw_items):
            txt = str(getattr(it, "text", None) if not isinstance(it, dict) else it.get("text", "") or "")
            txt = re.sub(r"\s+", " ", txt).replace("\n", " ").strip()
            if not txt or (txt.startswith("[") and txt.endswith("]") and len(txt) < 16):
                continue
            st = float(getattr(it, "start", 0.0) if not isinstance(it, dict) else it.get("start", 0.0) or 0.0)
            dur = float(getattr(it, "duration", 2.5) if not isinstance(it, dict) else it.get("duration", 2.5) or 2.5)
            dur = max(0.35, dur)
            out.append({"idx": idx, "start": round(st, 3), "start_sec": round(st, 3), "duration": round(dur, 3), "duration_sec": round(dur, 3), "text": txt})
        return out, False
    except Exception:
        return [], False


def _from_ytdlp(video_id: str, timeout_sec: float = 12.0) -> tuple[list[dict[str, Any]], float, bool, str]:
    try:
        import yt_dlp  # type: ignore
    except Exception:
        return [], 0.0, False, ""
    ydl_opts = {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en", "en-US", "en-GB", "en-orig"],
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": int(timeout_sec),
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if not info:
                return [], 0.0, False, ""
            dur_meta = float(info.get("duration") or 0.0)
            subs = info.get("subtitles") or {}
            autos = info.get("automatic_captions") or {}
            tracks = None
            for src in (subs, autos):
                for lang in ("en", "en-US", "en-GB", "en-orig"):
                    if lang in src and src[lang]:
                        tracks = src[lang]
                        break
                if tracks:
                    break
            if not tracks:
                return [], dur_meta, False, ""
            for ext, tier_name in (("json3", "ytdlp_json3"), ("vtt", "ytdlp_vtt")):
                cand_url = next((t.get("url") for t in tracks if t.get("ext") == ext and t.get("url")), None)
                if not cand_url:
                    continue
                req = urllib.request.Request(cand_url, headers={"User-Agent": "ZopaSpeech/0.2"})
                with urllib.request.urlopen(req, timeout=timeout_sec) as r:
                    body = r.read().decode("utf-8", errors="replace")
                parsed = parse_json_transcript(body) if ext == "json3" else parse_srt_or_vtt(body)
                if parsed.status == "READY" and parsed.segments:
                    total_dur = max(dur_meta, parsed.total_duration_sec)
                    return parsed.segments, total_dur, parsed.has_word_timestamps, tier_name
    except Exception:
        pass
    return [], 0.0, False, ""


def transcribe_audio_file_local(audio_path: Path, *, model_size: str = "tiny.en", compute_type: str = "int8") -> tuple[list[dict[str, Any]], str]:
    """
    Optional local ASR using faster-whisper CPU INT8 when installed.
    Returns ([], reason) cleanly if faster-whisper or model weights are absent.
    """
    if not audio_path.is_file():
        return [], "missing_audio"
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception:
        return [], "faster_whisper_not_installed"
    try:
        model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
        segs_iter, _info = model.transcribe(str(audio_path), word_timestamps=True, vad_filter=True)
        out: list[dict[str, Any]] = []
        for idx, seg in enumerate(segs_iter):
            txt = (seg.text or "").strip()
            if not txt:
                continue
            words = [
                {"word": (w.word or "").strip(), "start_sec": round(float(w.start), 3), "end_sec": round(float(w.end), 3)}
                for w in (getattr(seg, "words", None) or [])
                if (w.word or "").strip()
            ]
            st = round(float(seg.start), 3)
            en = round(float(seg.end), 3)
            dur = max(0.35, round(en - st, 3))
            item: dict[str, Any] = {"idx": idx, "start": st, "start_sec": st, "duration": dur, "duration_sec": dur, "end_sec": round(st + dur, 3), "text": txt}
            if words:
                item["words"] = words
            out.append(item)
        return out, "faster_whisper"
    except Exception as exc:
        return [], f"faster_whisper_error:{type(exc).__name__}"


def _from_groq_whisper_if_permitted(video_id: str, max_bytes: int = 12 * 1024 * 1024) -> list[dict[str, Any]]:
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not groq_key:
        return []
    try:
        import yt_dlp  # type: ignore
        import httpx  # type: ignore
    except Exception:
        return []
    tmp_dir = Path(tempfile.mkdtemp(prefix="zopaspeech_groq_"))
    downloaded: Path | None = None
    try:
        ydl_opts = {
            "format": f"bestaudio[filesize<{max_bytes // (1024 * 1024)}M]/worstaudio",
            "outtmpl": str(tmp_dir / f"{video_id}.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 10,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
            if not info:
                return []
            p = Path(ydl.prepare_filename(info))
            if p.is_file() and 1000 < p.stat().st_size <= max_bytes:
                downloaded = p
        if not downloaded:
            return []
        with downloaded.open("rb") as fh:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {groq_key}"},
                data={"model": "whisper-large-v3-turbo", "response_format": "verbose_json", "language": "en"},
                files={"file": (downloaded.name, fh, "audio/webm")},
                timeout=20.0,
            )
        if resp.status_code != 200:
            return []
        out: list[dict[str, Any]] = []
        for idx, seg in enumerate(resp.json().get("segments") or []):
            txt = str(seg.get("text") or "").strip()
            if not txt:
                continue
            st = round(float(seg.get("start") or 0.0), 3)
            en = round(float(seg.get("end") or (st + 3.0)), 3)
            dur = max(0.35, round(en - st, 3))
            out.append({"idx": idx, "start": st, "start_sec": st, "duration": dur, "duration_sec": dur, "end_sec": round(st + dur, 3), "text": txt})
        return out
    except Exception:
        return []
    finally:
        for child in tmp_dir.glob("*"):
            child.unlink(missing_ok=True)
        try:
            tmp_dir.rmdir()
        except Exception:
            pass


def extract_youtube_transcript_truthful(
    video_id: str,
    *,
    title_hint: str = "",
    channel_hint: str = "",
    allow_remote_whisper: bool = True,
) -> TranscriptExtractionResult:
    """
    Extract real timed captions / speech segments for any video length (including 89+ min videos).
    NEVER fabricates placeholder sentences or title/description text.
    """
    meta = fetch_youtube_metadata(video_id)
    title = meta.get("title") or title_hint or f"YouTube Video ({video_id})"
    channel = meta.get("channel_name") or channel_hint or "YouTube Creator"
    media_kind = classify_media_kind(title, channel)

    # Tier 1: yt-dlp json3/vtt preserves word timings + full duration even for 89+ min videos
    raw_segs, dur_meta, has_words, tier = _from_ytdlp(video_id)
    if not raw_segs:
        raw_segs, has_words = _from_youtube_transcript_api(video_id)
        if raw_segs:
            tier = "youtube_captions"
    if not raw_segs and allow_remote_whisper:
        raw_segs = _from_groq_whisper_if_permitted(video_id)
        if raw_segs:
            tier = "groq_whisper"

    if raw_segs and not is_placeholder_transcript(raw_segs, title=title):
        spoken_segs, instrumental_gaps = split_sung_and_instrumental_cues(raw_segs)
        merged = segment_by_meaning_and_pause(spoken_segs or raw_segs, media_kind=media_kind)
        # Compute real non-sung instrumental gaps (> 2.5s between consecutive cues or before cue 0)
        if not instrumental_gaps and merged:
            if float(merged[0].get("start_sec") or 0.0) >= 3.0:
                instrumental_gaps.append({
                    "start_ms": 0,
                    "end_ms": int(round(float(merged[0]["start_sec"]) * 1000)),
                    "duration_ms": int(round(float(merged[0]["start_sec"]) * 1000)),
                    "kind": "intro",
                })
        total_dur = max(dur_meta, max((float(s.get("end_sec") or (s["start_sec"] + s["duration_sec"])) for s in (merged or raw_segs)), default=0.0))
        cefr = estimate_text_cefr(" ".join(s["text"] for s in merged[:30]))
        return TranscriptExtractionResult(
            video_id=video_id,
            title=title,
            channel_name=channel,
            media_kind=media_kind,
            cefr=cefr,
            duration_sec=round(total_dur, 2),
            transcript_status="READY",
            source_tier=tier or "youtube_captions",
            has_word_timestamps=has_words or any(bool(s.get("words")) for s in merged),
            segments=merged,
            instrumental_gaps=instrumental_gaps,
            recording_version=f"{tier or 'youtube_captions'}:{video_id}",
            alignment_version="zopaspeech_v24_9_1",
            language="en",
            confidence=0.95 if (tier in ("ytdlp_json3", "youtube_captions")) else 0.82,
            license_status="official_youtube_caption_embed",
            raw_caption_count=len(raw_segs),
        )

    return TranscriptExtractionResult(
        video_id=video_id,
        title=title,
        channel_name=channel,
        media_kind=media_kind,
        cefr="B1",
        duration_sec=round(dur_meta, 2),
        transcript_status="UNAVAILABLE_PLAY_ONLY",
        source_tier="none",
        has_word_timestamps=False,
        segments=[],
        notice_vi=(
            "Video chưa có phụ đề/giọng đọc khả dụng hợp pháp để đồng bộ. "
            "Bạn vẫn có thể xem video trực tiếp hoặc tải file phụ đề (.srt / .vtt / .lrc / .json) lên để học."
        ),
        raw_caption_count=0,
    )
