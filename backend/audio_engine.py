"""
OmniEnglish AI — 4-Tier Neural & Dictionary Audio Engine.
Tier 1: Real Human Pronunciation MP3 from Free Dictionary API (cached locally in data/audio_cache/)
Tier 2: Microsoft Neural TTS via edge-tts (en-US-AriaNeural / en-GB-SoniaNeural / en-AU-NatashaNeural)
Tier 3: Slow syllable-rate synthesis (-35%) for Phonics & Dictation coaching
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import edge_tts
import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AUDIO_CACHE_DIR = PROJECT_ROOT / "data" / "audio_cache"
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

VOICE_MAP: dict[str, str] = {
    "US": "en-US-AriaNeural",
    "UK": "en-GB-SoniaNeural",
    "AU": "en-AU-NatashaNeural",
}


def _normalize_accent(accent: str) -> str:
    a = (accent or "US").strip().upper()
    if a in ("UK", "GB", "EN-GB"):
        return "UK"
    if a in ("AU", "EN-AU"):
        return "AU"
    return "US"


def _normalize_rate(rate: str) -> str:
    r = (rate or "+0%").strip()
    m = re.fullmatch(r"([+-]?)(\d{1,2})%", r)
    if not m:
        return "+0%"
    sign = m.group(1) or "+"
    val = min(60, max(0, int(m.group(2))))
    return f"{sign}{val}%"


def _cache_path(key: str) -> Path:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return AUDIO_CACHE_DIR / f"{digest}.mp3"


async def synthesize_tts_mp3(text: str, accent: str = "US", rate: str = "+0%") -> Path:
    """Synthesize text via Microsoft Neural edge-tts and cache MP3 on disk."""
    clean_text = re.sub(r"\s+", " ", (text or "").strip())[:800]
    if not clean_text:
        raise ValueError("Text is required for TTS synthesis.")

    norm_accent = _normalize_accent(accent)
    norm_rate = _normalize_rate(rate)
    voice = VOICE_MAP[norm_accent]
    target = _cache_path(f"tts|{voice}|{norm_rate}|{clean_text}")

    if target.exists() and target.stat().st_size > 256:
        return target

    tmp_path = target.with_suffix(".tmp")
    communicate = edge_tts.Communicate(clean_text, voice=voice, rate=norm_rate)
    await communicate.save(str(tmp_path))
    if tmp_path.exists() and tmp_path.stat().st_size > 0:
        tmp_path.replace(target)
    return target


async def _fetch_dictionary_audio_url(word: str, accent: str) -> str:
    clean = re.sub(r"[^A-Za-z'-]", "", word or "").strip().lower()
    if not clean:
        return ""
    try:
        async with httpx.AsyncClient(timeout=4.5) as client:
            resp = await client.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{clean}")
            if resp.status_code != 200:
                return ""
            data = resp.json()
            if not isinstance(data, list) or not data:
                return ""
            phonetics = data[0].get("phonetics", []) or []
            urls = [str(p.get("audio") or "").strip() for p in phonetics if p.get("audio")]
            if not urls:
                return ""
            if accent == "UK":
                for u in urls:
                    if "-uk" in u.lower() or "uk." in u.lower():
                        return u
            else:
                for u in urls:
                    if "-us" in u.lower() or "us." in u.lower():
                        return u
            return urls[0]
    except Exception:
        return ""


async def _download_mp3(url: str, target: Path) -> bool:
    if not url or not url.startswith(("http://", "https://")):
        return False
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code == 200 and len(resp.content) > 512:
                tmp_path = target.with_suffix(".tmp")
                tmp_path.write_bytes(resp.content)
                tmp_path.replace(target)
                return True
    except Exception:
        return False
    return False


async def get_word_audio_mp3(
    word: str,
    accent: str = "UK",
    slow: bool = False,
    conn: sqlite3.Connection | None = None,
) -> Path:
    """
    Tier 1: Real dictionary MP3 from api.dictionaryapi.dev (when slow=False).
    Tier 2: Microsoft Neural edge-tts MP3 (and always rate='-35%' when slow=True).
    """
    clean_word = re.sub(r"\s+", " ", (word or "").strip())[:120]
    if not clean_word:
        raise ValueError("Word is required.")

    norm_accent = _normalize_accent(accent)
    if slow:
        return await synthesize_tts_mp3(clean_word, accent=norm_accent, rate="-35%")

    cache_file = _cache_path(f"dict|{norm_accent}|{clean_word.lower()}")
    if cache_file.exists() and cache_file.stat().st_size > 256:
        return cache_file

    audio_url = ""
    if conn is not None:
        try:
            col = "audio_uk_url" if norm_accent == "UK" else "audio_us_url"
            row = conn.execute(
                f"SELECT {col} AS url FROM vocab WHERE lower(word) = ? AND {col} != '' LIMIT 1",
                (clean_word.lower(),),
            ).fetchone()
            if row:
                audio_url = str(row["url"] or "")
        except Exception:
            audio_url = ""

    if not audio_url and " " not in clean_word:
        audio_url = await _fetch_dictionary_audio_url(clean_word, norm_accent)
        if audio_url and conn is not None:
            try:
                col = "audio_uk_url" if norm_accent == "UK" else "audio_us_url"
                conn.execute(
                    f"UPDATE vocab SET {col} = ? WHERE lower(word) = ? AND {col} = ''",
                    (audio_url, clean_word.lower()),
                )
                conn.commit()
            except Exception:
                pass

    if audio_url and await _download_mp3(audio_url, cache_file):
        return cache_file

    return await synthesize_tts_mp3(clean_word, accent=norm_accent, rate="+0%")
