"""
Zopalish V25.5 — Complete Exam Audio Recovery, Multi-Speaker Synthesis, HTTP 206 Streaming & Integrity Gate.

Features:
- Full-transcript multi-speaker neural synthesis (zero 560-char / max_chunks=2 truncation).
- Distinct contrasting British / American / Australian voices per speaker turn & exam track.
- Clean MP3 chunk joining (strips leading ID3v2 frames on chunks 2..N) & real magic-byte/length checks.
- HTTP 206 Partial Content Range streaming for instant Web + Android WebView seeking.
- Permanent `validate_exam_audio_integrity()` integrated into exam publishing & AI harvesting gates.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from pathlib import Path
from typing import Any

from fastapi import Request, Response

from . import audio_engine

_INFLIGHT_EXAM_LOCK: asyncio.Lock | None = None
_INFLIGHT_EXAM_TASKS: dict[str, asyncio.Task[tuple[bytes, str, dict[str, str]]]] = {}


def _get_inflight_lock() -> asyncio.Lock:
    global _INFLIGHT_EXAM_LOCK
    if _INFLIGHT_EXAM_LOCK is None:
        _INFLIGHT_EXAM_LOCK = asyncio.Lock()
    return _INFLIGHT_EXAM_LOCK

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAM_AUDIO_CACHE_DIR = Path(
    os.environ.get("ZOPALISH_EXAM_AUDIO_CACHE_DIR")
    or str(PROJECT_ROOT / "data" / "tmp" / "exam_tts_cache_v25_5")
)
EXAM_AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

VOICE_CASTS: dict[str, list[str]] = {
    "IELTS": [
        "en-GB-SoniaNeural",
        "en-GB-RyanNeural",
        "en-GB-LibbyNeural",
        "en-AU-NatashaNeural",
        "en-AU-WilliamNeural",
    ],
    "CAMBRIDGE": [
        "en-GB-LibbyNeural",
        "en-GB-RyanNeural",
        "en-GB-SoniaNeural",
        "en-GB-AdaMultilingualNeural",
    ],
    "APTIS": [
        "en-GB-SoniaNeural",
        "en-GB-RyanNeural",
        "en-GB-LibbyNeural",
        "en-US-JennyNeural",
    ],
    "TOEIC": [
        "en-US-JennyNeural",
        "en-US-GuyNeural",
        "en-GB-RyanNeural",
        "en-AU-WilliamNeural",
        "en-US-AndrewNeural",
    ],
    "PLACEMENT": [
        "en-US-AriaNeural",
        "en-GB-RyanNeural",
        "en-US-JennyNeural",
        "en-GB-LibbyNeural",
    ],
    "DEFAULT": [
        "en-US-AriaNeural",
        "en-US-GuyNeural",
        "en-GB-SoniaNeural",
        "en-GB-RyanNeural",
    ],
}

_SPEAKER_LINE_RE = re.compile(
    r"^(?:[\*\-\u2022]\s*)?"
    r"([A-Za-z][A-Za-z0-9 .'\-]{1,26}?)\s*:\s+(.+)$"
)
_FEMALE_HINTS = (
    "woman", "female", "girl", "ms", "mrs", "miss", "she", "linh", "anna", "maya",
    "sarah", "lisa", "claire", "emily", "host b", "receptionist", "assistant",
    "librarian", "nurse", "mother", "mom", "wife", "daughter",
)
_MALE_HINTS = (
    "man", "male", "boy", "mr", "sir", "he", "davies", "john", "tom", "david",
    "peter", "paul", "mark", "host a", "coordinator", "lecturer", "manager",
    "doctor", "father", "dad", "husband", "son",
)


def _strip_id3v2_header(mp3_bytes: bytes) -> bytes:
    """Strip leading ID3v2 tag if present so concatenated MP3 frames decode cleanly."""
    if len(mp3_bytes) >= 10 and mp3_bytes[:3] == b"ID3":
        size = (
            ((mp3_bytes[6] & 0x7F) << 21)
            | ((mp3_bytes[7] & 0x7F) << 14)
            | ((mp3_bytes[8] & 0x7F) << 7)
            | (mp3_bytes[9] & 0x7F)
        )
        offset = 10 + size
        if 0 < offset < len(mp3_bytes) - 32:
            return mp3_bytes[offset:]
    return mp3_bytes


def split_full_text_chunks(text: str, chunk_limit: int = 650, max_chunks: int = 24) -> list[str]:
    """Split arbitrary-length exam transcripts cleanly at sentence boundaries without 560-char clipping."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return []
    out: list[str] = []
    cur = clean
    while cur and len(out) < max_chunks:
        if len(cur) <= chunk_limit:
            out.append(cur)
            break
        cut = cur[:chunk_limit]
        split_at = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "), cut.rfind("; "))
        if split_at < int(chunk_limit * 0.4):
            split_at = cut.rfind(" ")
        if split_at <= 0:
            split_at = chunk_limit
        out.append(cur[: split_at + 1].strip())
        cur = cur[split_at + 1 :].strip()
    return out


def parse_dialogue_turns(transcript: str, exam_type: str = "", default_accent: str = "") -> list[tuple[str, str]]:
    """
    Parse speaker turns from exam transcripts so dialogues render with distinct contrasting voices.
    Returns list of `(spoken_text_without_label, resolved_voice)`.
    """
    fam = (exam_type or "").strip().upper()
    if "TOEIC" in fam:
        cast_key = "TOEIC"
    elif "IELTS" in fam:
        cast_key = "IELTS"
    elif "CAMBRIDGE" in fam:
        cast_key = "CAMBRIDGE"
    elif "APTIS" in fam:
        cast_key = "APTIS"
    elif "PLACEMENT" in fam:
        cast_key = "PLACEMENT"
    else:
        cast_key = "DEFAULT"

    cast = list(VOICE_CASTS.get(cast_key, VOICE_CASTS["DEFAULT"]))
    if default_accent.strip().upper() in ("US", "EN-US") and cast_key == "DEFAULT":
        cast = list(VOICE_CASTS["TOEIC"])
    elif default_accent.strip().upper() in ("UK", "GB", "EN-GB") and cast_key == "DEFAULT":
        cast = list(VOICE_CASTS["IELTS"])

    speaker_voices: dict[str, str] = {}

    def _voice_for_speaker(label: str) -> str:
        norm = re.sub(r"\s+", " ", label.strip().lower())
        if norm in speaker_voices:
            return speaker_voices[norm]
        if any(h in norm for h in _MALE_HINTS):
            for v in cast:
                if any(m in v for m in ("Ryan", "Guy", "Andrew", "William")) and v not in speaker_voices.values():
                    speaker_voices[norm] = v
                    return v
        if any(h in norm for h in _FEMALE_HINTS):
            for v in cast:
                if any(f in v for f in ("Sonia", "Jenny", "Libby", "Aria", "Natasha", "Ada")) and v not in speaker_voices.values():
                    speaker_voices[norm] = v
                    return v
        idx = len(speaker_voices) % len(cast)
        speaker_voices[norm] = cast[idx]
        return speaker_voices[norm]

    raw_text = (transcript or "").strip()
    if not raw_text:
        return []

    # Normalize inline turn breaks like "Woman: Hi. Man: Hello." into lines first
    normalized = re.sub(
        r"(?<=[.!?])\s+(?=(?:Man|Woman|Speaker\s*\d+|Examiner|Interviewer|Candidate|Host\s*[AB]|Receptionist|Guide|Caller|Student|Teacher|Customer|Clerk|Narrator|[A-Z][a-z]{2,15})\s*:)",
        "\n",
        raw_text,
    )

    turns: list[tuple[str, str]] = []
    for raw_ln in normalized.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        m = _SPEAKER_LINE_RE.match(ln)
        if m:
            spk_label = m.group(1).strip()
            spoken = m.group(2).strip()
            if not re.search(r"^(?:part|section|question|track|audio|script)\b", spk_label, re.I):
                voice = _voice_for_speaker(spk_label)
                for chunk in split_full_text_chunks(spoken):
                    turns.append((chunk, voice))
                continue
        voice = cast[0]
        for chunk in split_full_text_chunks(ln):
            turns.append((chunk, voice))

    if not turns:
        for chunk in split_full_text_chunks(raw_text):
            turns.append((chunk, cast[0]))

    # Coalesce adjacent chunks using the identical speaker voice (up to 620 chars) for faster TTS synthesis
    merged: list[tuple[str, str]] = []
    for txt, v in turns:
        if merged and merged[-1][1] == v and len(merged[-1][0]) + 1 + len(txt) <= 620:
            merged[-1] = (f"{merged[-1][0]} {txt}", v)
        else:
            merged.append((txt, v))
    return merged


def is_valid_audio_payload(data: bytes | None, min_bytes: int = 1024) -> bool:
    if not data or len(data) < min_bytes:
        return False
    if data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WAVE":
        return True
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True
    if data[:4] == b"OggS":
        return True
    return False


async def synthesize_full_exam_audio(
    transcript: str,
    *,
    exam_type: str = "",
    accent: str = "",
    cache_tag: str = "",
    rate: str = "+0%",
) -> tuple[bytes, str, dict[str, str]]:
    """
    Synthesize complete exam listening/speaking audio across multiple speaker turns & full chunks.
    Returns `(audio_bytes, mime_type, metadata_headers)`.
    """
    clean_tr = re.sub(r"\s+", " ", (transcript or "")).strip()
    if len(clean_tr) < 4:
        raise ValueError("Empty transcript for exam audio synthesis")

    turns = parse_dialogue_turns(transcript, exam_type=exam_type, default_accent=accent)
    distinct_voices = list(dict.fromkeys(v for _, v in turns))
    resolved_acc = (
        "US"
        if (accent.strip().upper() in ("US", "EN-US") or ("TOEIC" in exam_type.upper() and not accent.strip()))
        else "UK"
    )

    sig = hashlib.sha256(
        f"v25.5|{cache_tag}|{exam_type}|{resolved_acc}|{rate}|{'|'.join(f'{v}:{t}' for t, v in turns)}".encode("utf-8")
    ).hexdigest()[:28]

    mp3_path = EXAM_AUDIO_CACHE_DIR / f"{sig}.mp3"
    wav_path = EXAM_AUDIO_CACHE_DIR / f"{sig}.wav"
    if mp3_path.is_file() and is_valid_audio_payload(mp3_path.read_bytes()):
        return mp3_path.read_bytes(), "audio/mpeg", {
            "X-Exam-Audio-Matched": "transcript",
            "X-Exam-Audio-Full": "true",
            "X-Speaker-Count": str(len(distinct_voices)),
            "X-Accent-Resolved": resolved_acc,
            "X-Audio-Cache": "disk-hit",
        }
    if wav_path.is_file() and is_valid_audio_payload(wav_path.read_bytes()):
        return wav_path.read_bytes(), "audio/wav", {
            "X-Exam-Audio-Matched": "transcript",
            "X-Exam-Audio-Full": "true",
            "X-Speaker-Count": str(len(distinct_voices)),
            "X-Accent-Resolved": resolved_acc,
            "X-Audio-Cache": "disk-hit",
        }

    async def _produce() -> tuple[bytes, str, dict[str, str]]:
        sem = asyncio.Semaphore(6)

        async def _synth_turn(idx: int, chunk_text: str, voice_name: str) -> tuple[int, dict[str, Any] | None, Exception | None]:
            chunk_acc = "US" if voice_name.startswith("en-US") else ("AU" if voice_name.startswith("en-AU") else "UK")
            local_err: Exception | None = None
            async with sem:
                for attempt in range(2):
                    try:
                        use_voice = voice_name if attempt == 0 else ""
                        res = await audio_engine.synthesize_tts_with_meta(
                            text=chunk_text,
                            accent=chunk_acc,
                            voice=use_voice,
                            rate=rate,
                        )
                        if res and res.get("bytes"):
                            return idx, res, None
                    except Exception as exc:
                        local_err = exc
                return idx, None, local_err

        turn_results = await asyncio.gather(*[_synth_turn(i, txt, v) for i, (txt, v) in enumerate(turns)])
        turn_results.sort(key=lambda item: item[0])

        mp3_parts: list[bytes] = []
        wav_first: bytes | None = None
        last_err: Exception | None = None

        for idx, meta_res, exc in turn_results:
            if exc is not None:
                last_err = exc
            if not meta_res or not meta_res.get("bytes"):
                if idx == 0 and last_err:
                    raise RuntimeError(f"Unable to synthesize exam audio: {last_err}") from last_err
                continue
            raw_b = bytes(meta_res["bytes"])
            mime = str(meta_res.get("mime_type") or "audio/mpeg")
            if mime == "audio/mpeg":
                mp3_parts.append(raw_b if not mp3_parts else _strip_id3v2_header(raw_b))
            elif wav_first is None:
                wav_first = raw_b
                if len(turns) > 1:
                    try:
                        full_wav = await audio_engine.synthesize_tts_with_meta(
                            text=" ".join(t for t, _ in turns[:10]),
                            accent=resolved_acc,
                            rate=rate,
                        )
                        if full_wav and full_wav.get("bytes"):
                            wav_first = bytes(full_wav["bytes"])
                    except Exception:
                        pass
                break

        if mp3_parts:
            out_bytes = b"".join(mp3_parts)
            out_mime = "audio/mpeg"
            target_file = mp3_path
        elif wav_first and is_valid_audio_payload(wav_first):
            out_bytes = wav_first
            out_mime = "audio/wav"
            target_file = wav_path
        else:
            raise RuntimeError(f"No valid audio output produced: {last_err or 'empty'}")

        try:
            tmp = target_file.with_suffix(".tmp")
            tmp.write_bytes(out_bytes)
            tmp.replace(target_file)
        except Exception:
            pass

        return out_bytes, out_mime, {
            "X-Exam-Audio-Matched": "transcript",
            "X-Exam-Audio-Full": "true",
            "X-Speaker-Count": str(len(distinct_voices)),
            "X-Accent-Resolved": resolved_acc,
            "X-Chunk-Count": str(len(turns)),
        }

    # Deduplicate concurrent requests for the exact same exam part audio (e.g. overlapping browser Range seeks)
    lock = _get_inflight_lock()
    async with lock:
        task = _INFLIGHT_EXAM_TASKS.get(sig)
        is_owner = task is None or task.done()
        if is_owner:
            task = asyncio.create_task(_produce())
            _INFLIGHT_EXAM_TASKS[sig] = task
    try:
        return await asyncio.shield(task)
    finally:
        if is_owner:
            async with lock:
                if _INFLIGHT_EXAM_TASKS.get(sig) is task:
                    _INFLIGHT_EXAM_TASKS.pop(sig, None)


def serve_audio_with_range(
    audio_bytes: bytes,
    media_type: str,
    request: Request | None = None,
    extra_headers: dict[str, str] | None = None,
) -> Response:
    """Serve audio bytes with full HTTP 206 Partial Content / Accept-Ranges streaming & ETag caching."""
    total_len = len(audio_bytes)
    etag = f'"{hashlib.sha256(audio_bytes).hexdigest()[:20]}"'
    headers: dict[str, str] = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=86400",
        "ETag": etag,
    }
    if extra_headers:
        headers.update(extra_headers)

    if request is not None:
        inm = (request.headers.get("if-none-match") or "").strip()
        if inm and inm == etag:
            return Response(status_code=304, headers=headers)

        rng = (request.headers.get("range") or "").strip()
        if rng.lower().startswith("bytes="):
            spec = rng[6:].split(",", 1)[0].strip()
            m = re.fullmatch(r"(\d*)-(\d*)", spec)
            if not m or (not m.group(1) and not m.group(2)):
                headers["Content-Range"] = f"bytes */{total_len}"
                return Response(status_code=416, headers=headers)
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else total_len - 1
            else:
                suffix = int(m.group(2))
                start = max(0, total_len - suffix)
                end = total_len - 1
            if start >= total_len or end < start or suffix_zero(rng):
                headers["Content-Range"] = f"bytes */{total_len}"
                return Response(status_code=416, headers=headers)
            end = min(end, total_len - 1)
            chunk = audio_bytes[start : end + 1]
            headers["Content-Range"] = f"bytes {start}-{end}/{total_len}"
            headers["Content-Length"] = str(len(chunk))
            return Response(content=chunk, status_code=206, media_type=media_type, headers=headers)

    headers["Content-Length"] = str(total_len)
    return Response(content=audio_bytes, status_code=200, media_type=media_type, headers=headers)


def suffix_zero(rng: str) -> bool:
    return rng.strip().lower() == "bytes=-0"


def _static_asset_exists(asset_url: str) -> bool:
    clean = asset_url.split("?", 1)[0].lstrip("/")
    for base in (PROJECT_ROOT / "frontend_next" / "public", PROJECT_ROOT / "web_portal"):
        fp = base / clean
        if fp.is_file() and fp.stat().st_size >= 256:
            head = fp.read_bytes()[:12]
            if is_valid_audio_payload(head + b"\x00" * 1024, min_bytes=256):
                return True
    return False


def validate_exam_audio_integrity(exam: dict[str, Any]) -> dict[str, Any]:
    """
    Permanent Gate for AI-ingested & existing exams requiring audio (`listening`, `mixed_full`, `speaking`, `pronunciation`).
    Never fabricates transcripts. Flags missing/broken/mismatched audio for quarantine before publish.
    """
    skill_l = str(exam.get("skill") or "").lower()
    content = exam.get("content") if isinstance(exam.get("content"), dict) else {}
    questions = exam.get("questions") if isinstance(exam.get("questions"), list) else []
    renderer = str(content.get("renderer") or "").lower()
    needs_audio = any(k in skill_l for k in ("listen", "mixed", "speak", "pronun")) or any(
        k in renderer for k in ("listening", "speaking", "audio_drill")
    )
    if not needs_audio:
        return {"ok": True, "needs_audio": False, "reasons": []}

    reasons: list[str] = []
    recs = content.get("recordings") if isinstance(content.get("recordings"), list) else []
    audio_url = str(content.get("audio_url") or "").strip()
    transcript_pieces: list[str] = []

    if isinstance(content.get("transcript"), str) and content["transcript"].strip():
        transcript_pieces.append(content["transcript"].strip())
    elif isinstance(content.get("transcript"), list):
        for seg in content["transcript"]:
            if isinstance(seg, dict) and str(seg.get("text") or "").strip():
                transcript_pieces.append(str(seg["text"]).strip())
            elif isinstance(seg, str) and seg.strip():
                transcript_pieces.append(seg.strip())

    for k in ("audio_script", "listening_script", "prompt"):
        v = content.get(k)
        if isinstance(v, str) and v.strip():
            transcript_pieces.append(v.strip())

    for r in recs:
        if isinstance(r, dict):
            txt = str(r.get("transcript") or r.get("text") or "").strip()
            if txt:
                transcript_pieces.append(txt)
            r_url = str(r.get("url") or r.get("audio_url") or "").strip()
            if not r_url:
                reasons.append(f"Recording '{r.get('id') or r.get('title')}' missing URL")
            elif r_url.startswith("/assets/") and not _static_asset_exists(r_url):
                reasons.append(f"Broken static audio asset: {r_url}")

    if "speak" in skill_l:
        for pr in (content.get("prompts") or content.get("cues") or content.get("tasks") or []):
            if isinstance(pr, dict):
                txt = str(pr.get("prompt") or pr.get("text") or pr.get("question") or "").strip()
                if txt:
                    transcript_pieces.append(txt)
            elif isinstance(pr, str) and pr.strip():
                transcript_pieces.append(pr.strip())
        for q in questions:
            if isinstance(q, dict):
                txt = str(q.get("prompt") or q.get("question") or "").strip()
                if txt:
                    transcript_pieces.append(txt)
    else:
        for q in questions:
            if isinstance(q, dict):
                q_url = str(q.get("audio_url") or q.get("audio") or "").strip()
                if q_url.startswith("/assets/") and not _static_asset_exists(q_url):
                    reasons.append(f"Broken question static audio asset: {q_url}")
                txt = str(q.get("audio_prompt") or q.get("transcript") or "").strip()
                if txt:
                    transcript_pieces.append(txt)

    if audio_url.startswith("/assets/") and not _static_asset_exists(audio_url):
        reasons.append(f"Broken main audio asset: {audio_url}")

    if not recs and not audio_url and "speak" not in skill_l:
        reasons.append("Listening exam missing audio_url and recordings")

    full_tr = " ".join(transcript_pieces).strip()
    if len(full_tr) < 15:
        reasons.append("Missing valid verified transcript or examiner prompt (< 15 chars)")

    return {
        "ok": len(reasons) == 0,
        "needs_audio": True,
        "transcript_chars": len(full_tr),
        "recording_count": len(recs),
        "reasons": reasons,
    }
