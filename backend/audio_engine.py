"""
OmniEnglish AI V9.0 — <150ms RAM-Only Neural & Dictionary Audio Engine.

- Strict 24 MB RAM-only LRU OrderedDict cache (ZERO disk writes to data/audio_cache/).
- Direct edge-tts streaming into io.BytesIO RAM buffers.
- Supports US / UK / AU accents, Tom/Anna dual-voice podcast presets, custom voice & rate.
- Pre-warms top 50 common UI/greeting/phonics clips in background on startup.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import re
import sys
import time
from collections import OrderedDict
from typing import Any

import edge_tts
import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

MAX_CACHE_BYTES = 24 * 1024 * 1024  # 24 MB strict RAM cap

VOICE_MAP: dict[str, str] = {
    "US": "en-US-AvaMultilingualNeural",
    "US_FEMALE": "en-US-AriaNeural",
    "US_MALE": "en-US-GuyNeural",
    "UK": "en-GB-AdaMultilingualNeural",
    "UK_MALE": "en-GB-RyanNeural",
    "AU": "en-AU-NatashaNeural",
    "AU_MALE": "en-AU-WilliamNeural",
    "VI": "vi-VN-HoaiMyNeural",
    "VI_MALE": "vi-VN-NamMinhNeural",
}

ALLOWED_VOICES: set[str] = {
    "en-GB-AdaMultilingualNeural",
    "en-US-AvaMultilingualNeural",
    "en-US-AndrewNeural",
    "en-US-AriaNeural",
    "en-US-GuyNeural",
    "en-GB-SoniaNeural",
    "en-GB-RyanNeural",
    "en-AU-NatashaNeural",
    "en-AU-WilliamNeural",
    "vi-VN-HoaiMyNeural",
    "vi-VN-NamMinhNeural",
}

TOP_PREWARM_CLIPS: list[tuple[str, str]] = [
    ("Chào bạn! Mình là Lumix. Bạn muốn luyện gì hôm nay?", "VI"),
    ("Tuyệt vời! Để mình hỗ trợ bạn ngay nhé.", "VI"),
    ("Nghe kỹ câu tiếng Anh mẫu sau nha!", "VI"),
    ("Bạn phát âm chuẩn hơn rồi đó, thử tiếp một câu nữa nào!", "VI"),
    ("Cố lên nha, chỉ cần thêm chút nữa thôi!", "VI"),
    ("Hey! I'm Lumix, ready whenever you are.", "US"),
    ("Nice! Let's break that sentence down naturally.", "US"),
    ("Listen to the British pronunciation carefully.", "UK"),
    ("You nailed it! Keep going.", "US"),
    ("Hello! Welcome back to Zopalish.", "US"),
    ("Good morning! Let's start today's session.", "US"),
    ("Great job! Keep up the momentum.", "US"),
    ("Listen carefully and repeat after me.", "UK"),
    ("sheep", "UK"),
    ("ship", "UK"),
    ("thought", "UK"),
    ("through", "UK"),
    ("comfortable", "UK"),
    ("vegetable", "UK"),
    ("entrepreneur", "US"),
    ("pronunciation", "US"),
    ("international", "US"),
    ("accommodation", "UK"),
    ("development", "US"),
    ("environment", "US"),
    ("significant", "UK"),
    ("consequently", "UK"),
    ("furthermore", "UK"),
    ("nevertheless", "UK"),
    ("opportunity", "US"),
    ("communication", "US"),
    ("technology", "US"),
    ("sustainability", "UK"),
    ("infrastructure", "UK"),
    ("achievement", "US"),
    ("vocabulary", "US"),
    ("fluency", "US"),
    ("coherence", "UK"),
    ("accuracy", "UK"),
    ("strategy", "US"),
    ("analysis", "US"),
    ("evidence", "UK"),
    ("hypothesis", "UK"),
    ("phenomenon", "UK"),
    ("ubiquitous", "US"),
    ("paradigm", "US"),
    ("collocation", "UK"),
    ("articulate", "US"),
    ("resilient", "US"),
    ("innovation", "US"),
    ("productivity", "US"),
    ("collaboration", "US"),
    ("perspective", "UK"),
    ("fundamental", "UK"),
    ("comprehensive", "UK"),
    ("contemporary", "UK"),
    ("demonstrate", "US"),
    ("illustrate", "US"),
    ("exacerbate", "UK"),
]


class RAMAudioLRU:
    """Thread/async-safe 24 MB bounded LRU cache storing MP3 bytes purely in RAM."""

    def __init__(self, max_bytes: int = MAX_CACHE_BYTES) -> None:
        self.max_bytes = max_bytes
        self._store: OrderedDict[str, bytes] = OrderedDict()
        self._timestamps: dict[str, float] = {}
        self._total_bytes: int = 0
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> bytes | None:
        async with self._lock:
            val = self._store.get(key)
            if val is not None:
                self._store.move_to_end(key)
                self._timestamps[key] = time.time()
            return val

    async def put(self, key: str, data: bytes) -> None:
        if not data or len(data) > self.max_bytes:
            return
        async with self._lock:
            if key in self._store:
                old = self._store.pop(key)
                self._total_bytes -= len(old)
            while self._total_bytes + len(data) > self.max_bytes and self._store:
                evk, evicted = self._store.popitem(last=False)
                self._timestamps.pop(evk, None)
                self._total_bytes -= len(evicted)
            self._store[key] = data
            self._timestamps[key] = time.time()
            self._total_bytes += len(data)

    async def purge_ephemeral(self, keep_top: int = 50, max_age_sec: int = 900) -> int:
        removed = 0
        now = time.time()
        async with self._lock:
            keys = list(self._store.keys())
            for idx, k in enumerate(keys):
                age = now - self._timestamps.get(k, now)
                if idx < max(0, len(keys) - keep_top) and age > max_age_sec:
                    old = self._store.pop(k, b"")
                    self._timestamps.pop(k, None)
                    self._total_bytes -= len(old)
                    removed += 1
        return removed

    def stats(self) -> dict[str, Any]:
        return {
            "entries": len(self._store),
            "bytes_used": self._total_bytes,
            "mb_used": round(self._total_bytes / (1024 * 1024), 2),
            "max_mb": round(self.max_bytes / (1024 * 1024), 2),
        }


_ram_cache = RAMAudioLRU(MAX_CACHE_BYTES)
_http_client: httpx.AsyncClient | None = None
_inflight: dict[str, asyncio.Future[bytes]] = {}
_inflight_lock = asyncio.Lock()


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(
            timeout=6.0,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=15),
        )
    return _http_client


async def close_audio_engine() -> None:
    global _http_client
    if _http_client is not None:
        await _http_client.aclose()
        _http_client = None


def _normalize_accent(accent: str) -> str:
    a = (accent or "US").strip().upper()
    if a in ("VI", "VN", "VI-VN", "VIETNAMESE"):
        return "VI"
    if a in ("UK", "GB", "EN-GB", "ANNA"):
        return "UK"
    if a in ("AU", "EN-AU"):
        return "AU"
    return "US"


def _resolve_voice(accent: str, voice: str = "") -> str:
    v = (voice or "").strip()
    if v in ALLOWED_VOICES:
        return v
    low = v.lower()
    if low == "tom":
        return "en-US-AndrewNeural"
    if low == "anna":
        return "en-GB-SoniaNeural"
    if low in ("aria", "female") and _normalize_accent(accent) == "US":
        return "en-US-AriaNeural"
    if low in ("guy", "male") and _normalize_accent(accent) == "US":
        return "en-US-GuyNeural"
    if low in ("ryan", "male") and _normalize_accent(accent) == "UK":
        return "en-GB-RyanNeural"
    if low in ("william", "male") and _normalize_accent(accent) == "AU":
        return "en-AU-WilliamNeural"
    if low in ("namminh", "male") and _normalize_accent(accent) == "VI":
        return "vi-VN-NamMinhNeural"
    return VOICE_MAP[_normalize_accent(accent)]


def _normalize_rate(rate: str) -> str:
    r = (rate or "+0%").strip()
    m = re.fullmatch(r"([+-]?)(\d{1,2})%", r)
    if not m:
        return "+0%"
    sign = m.group(1) or "+"
    val = min(60, max(0, int(m.group(2))))
    if val == 0:
        return "+0%"
    return f"{sign}{val}%"


def _cache_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def _synthesize_edge_tts_ram(text: str, voice: str, rate: str) -> bytes:
    buf = io.BytesIO()
    clean_rate = _normalize_rate(rate)
    communicate = edge_tts.Communicate(text, voice=voice, rate=clean_rate, pitch="+0Hz")
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            data = chunk.get("data")
            if data:
                buf.write(data)
    audio_bytes = buf.getvalue()
    if not audio_bytes:
        raise RuntimeError("edge-tts returned empty audio stream")
    return audio_bytes


async def _dedup_produce(key: str, producer) -> tuple[bytes, bool]:
    cached = await _ram_cache.get(key)
    if cached is not None:
        return cached, True

    async with _inflight_lock:
        cached = await _ram_cache.get(key)
        if cached is not None:
            return cached, True
        fut = _inflight.get(key)
        is_owner = fut is None
        if is_owner:
            loop = asyncio.get_running_loop()
            fut = loop.create_future()
            _inflight[key] = fut

    if not is_owner:
        data = await fut
        return data, True

    try:
        data = await producer()
        await _ram_cache.put(key, data)
        if not fut.done():
            fut.set_result(data)
        return data, False
    except Exception as exc:
        if not fut.done():
            fut.set_exception(exc)
        raise
    finally:
        async with _inflight_lock:
            _inflight.pop(key, None)


async def synthesize_tts_bytes(
    text: str,
    accent: str = "US",
    rate: str = "+8%",
    voice: str = "",
) -> tuple[bytes, str, float]:
    """Return `(mp3_bytes, source_header, latency_ms)` purely from RAM."""
    t0 = time.perf_counter()
    clean_text = re.sub(r"\s+", " ", (text or "").strip())[:800]
    if not clean_text:
        raise ValueError("Text is required for TTS synthesis.")

    resolved_voice = _resolve_voice(accent, voice)
    norm_rate = _normalize_rate(rate)
    key = _cache_key(f"tts|{resolved_voice}|{norm_rate}|{clean_text}")

    data, from_cache = await _dedup_produce(
        key, lambda: _synthesize_edge_tts_ram(clean_text, resolved_voice, norm_rate)
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return data, ("ram-cache" if from_cache else "edge-tts"), latency_ms


async def fetch_oxford_human_mp3(word: str, accent: str = "UK") -> bytes | None:
    """
    Fetch real human studio pronunciation MP3 (Oxford Languages CDN via gstatic)
    directly in RAM — zero anti-bot scraping, crystal-clear UK/US native speaker.
    """
    clean = re.sub(r"[^A-Za-z'\-]", "", (word or "").strip().lower()).strip("-'")
    if not clean or len(clean) > 48:
        return None
    norm = _normalize_accent(accent)
    suffixes = ["_gb_1", "_gb_2"] if norm == "UK" else ["_us_1", "_us_2"]
    client = _get_http_client()
    for base in (
        "https://ssl.gstatic.com/dictionary/static/sounds/20200429",
        "https://ssl.gstatic.com/dictionary/static/sounds/20160317",
    ):
        for sfx in suffixes:
            url = f"{base}/{clean}--{sfx}.mp3"
            try:
                resp = await client.get(url, timeout=4.0)
                if resp.status_code == 200 and len(resp.content) > 512:
                    return resp.content
            except Exception:
                continue
    return None


async def _fetch_dictionary_audio_url(word: str, accent: str) -> str:
    clean = re.sub(r"[^A-Za-z'-]", "", word or "").strip().lower()
    if not clean:
        return ""
    try:
        client = _get_http_client()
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
                ul = u.lower()
                if "-uk" in ul or "uk." in ul or "_gb_" in ul or "uk_pron" in ul:
                    return u
            return ""
        for u in urls:
            ul = u.lower()
            if "-us" in ul or "us." in ul or "_us_" in ul or "us_pron" in ul:
                return u
        return urls[0]
    except Exception:
        return ""


async def _download_audio_bytes(url: str) -> bytes | None:
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        client = _get_http_client()
        resp = await client.get(url, timeout=5.0)
        if resp.status_code == 200 and len(resp.content) > 512:
            return resp.content
    except Exception:
        return None
    return None


async def get_word_audio_bytes(
    word: str,
    accent: str = "UK",
    slow: bool = False,
    voice: str = "",
    known_audio_url: str = "",
) -> tuple[bytes, str, float]:
    """
    RAM-only 3-tier word/collocation audio (<= 2 words):
      - slow=True -> unwarped edge-tts -35% in RAM
      - slow=False -> RAM LRU -> Cambridge Human MP3 -> Free Dictionary Human MP3 -> unwarped edge-tts
    """
    t0 = time.perf_counter()
    clean_word = re.sub(r"\s+", " ", (word or "").strip())[:120]
    if not clean_word:
        raise ValueError("Word is required.")

    norm_accent = _normalize_accent(accent)
    if slow:
        return await synthesize_tts_bytes(clean_word, accent=norm_accent, rate="-35%", voice=voice)

    resolved_voice = _resolve_voice(norm_accent, voice)
    key = _cache_key(f"word2|{norm_accent}|{resolved_voice}|{clean_word.lower()}")
    cached = await _ram_cache.get(key)
    if cached is not None:
        return cached, "ram-cache", round((time.perf_counter() - t0) * 1000.0, 2)

    produced_source = "edge-tts"

    async def _produce_word() -> bytes:
        nonlocal produced_source
        word_count = len(clean_word.split())
        if not voice and word_count == 1 and norm_accent in ("UK", "US"):
            # 1) Oxford human studio recording (gstatic CDN)
            dl_ox = await fetch_oxford_human_mp3(clean_word, norm_accent)
            if dl_ox:
                produced_source = "oxford-human"
                return dl_ox
            # 2) Known DB / Free Dictionary API matching exact accent human MP3
            dict_url = known_audio_url or await _fetch_dictionary_audio_url(clean_word, norm_accent)
            if dict_url and (norm_accent != "UK" or any(k in dict_url.lower() for k in ("-uk", "uk.", "_gb_"))):
                dl_dict = await _download_audio_bytes(dict_url)
                if dl_dict:
                    produced_source = "dictionary-human"
                    return dl_dict
        produced_source = "edge-tts"
        return await _synthesize_edge_tts_ram(clean_word, resolved_voice, "+0%")

    data, from_cache = await _dedup_produce(key, _produce_word)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return data, ("ram-cache" if from_cache else produced_source), latency_ms


MICRO_REACTIONS: list[tuple[str, str]] = [
    ("Ừm...", "VI"),
    ("Nghe nè!", "VI"),
    ("Để xem nào...", "VI"),
    ("Chờ xíu nha!", "VI"),
    ("Got it!", "US"),
    ("Right away!", "US"),
    ("Hay lắm!", "VI"),
    ("Chuẩn luôn!", "VI"),
    ("Oke nè!", "VI"),
    ("Tuyệt vời!", "VI"),
]


async def prewarm_top_clips() -> dict[str, Any]:
    """Pre-warm top common UI/greeting/phonics + 10 instant micro-reaction clips into RAM LRU."""
    sem = asyncio.Semaphore(4)
    warmed = 0

    async def _warm_one(text: str, accent: str, rate: str = "+0%") -> None:
        nonlocal warmed
        async with sem:
            try:
                await synthesize_tts_bytes(text=text, accent=accent, rate=rate)
                warmed += 1
            except Exception:
                pass

    await asyncio.gather(
        *(_warm_one(t, a, "+0%") for t, a in TOP_PREWARM_CLIPS),
        *(_warm_one(t, a, "+10%") for t, a in MICRO_REACTIONS),
        synthesize_tts_bytes("Chào bạn! Mình là Lumix. Bạn muốn luyện gì hôm nay?", accent="VI", rate="+10%"),
        synthesize_tts_bytes(
            "Ê đang trong phòng thi nghiêm túc nha, tui làm giám thị chứ hỏng nhắc bài đâu! Cứ chọn theo phán đoán rồi nộp bài xong tui mổ xẻ từng câu cho!",
            accent="VI",
            rate="+10%",
        ),
    )
    return {"warmed": warmed, "cache": _ram_cache.stats()}


def get_audio_cache_stats() -> dict[str, Any]:
    return _ram_cache.stats()
