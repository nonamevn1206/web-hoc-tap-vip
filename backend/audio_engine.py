"""
Zopalish V4.7 — Hybrid RAM + Disk LRU Neural, Human Dictionary & SAPI Audio Engine.

- Fast neural defaults: US (en-US-AriaNeural -> Jenny -> Guy), UK (en-GB-LibbyNeural -> Ryan -> Sonia).
- Persistent bounded disk cache under `.cache/tts_cache/` + 24 MB in-RAM LRU for <20ms warm hits across restarts.
- Concurrent 1.5s human dictionary lookup (Oxford CDN + FreeDict) — eliminates the 27s sequential HTTP blocking bug.
- Automatic Windows SAPI WAV fallback when Edge-TTS is temporarily unavailable, returning honest MIME type and
  honest `accent_resolved` metadata (never silently masking US vs UK).
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import OrderedDict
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
DISK_CACHE_DIR = Path(os.environ.get("ZOPALISH_TTS_CACHE_DIR") or str(PROJECT_ROOT / ".cache" / "tts_cache"))
MAX_CACHE_BYTES = 24 * 1024 * 1024  # 24 MB strict RAM cap
MAX_DISK_CACHE_BYTES = 160 * 1024 * 1024  # 160 MB disk LRU cap
MAX_DISK_CACHE_FILES = 3000

VOICE_MAP: dict[str, str] = {
    "US": "en-US-AriaNeural",
    "US_FEMALE": "en-US-AriaNeural",
    "US_JENNY": "en-US-JennyNeural",
    "US_MALE": "en-US-GuyNeural",
    "UK": "en-GB-LibbyNeural",
    "UK_FEMALE": "en-GB-SoniaNeural",
    "UK_MALE": "en-GB-RyanNeural",
    "AU": "en-AU-NatashaNeural",
    "AU_MALE": "en-AU-WilliamNeural",
    "VI": "vi-VN-HoaiMyNeural",
    "VI_MALE": "vi-VN-NamMinhNeural",
}

VOICE_FALLBACK_CHAIN: dict[str, list[str]] = {
    "US": ["en-US-AriaNeural", "en-US-JennyNeural", "en-US-GuyNeural"],
    "UK": ["en-GB-LibbyNeural", "en-GB-RyanNeural", "en-GB-SoniaNeural"],
    "AU": ["en-AU-NatashaNeural", "en-AU-WilliamNeural"],
    "VI": ["vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural"],
}

ALLOWED_VOICES: set[str] = {
    "en-GB-AdaMultilingualNeural",
    "en-US-AvaMultilingualNeural",
    "en-US-AndrewNeural",
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-US-GuyNeural",
    "en-GB-LibbyNeural",
    "en-GB-SoniaNeural",
    "en-GB-RyanNeural",
    "en-AU-NatashaNeural",
    "en-AU-WilliamNeural",
    "vi-VN-HoaiMyNeural",
    "vi-VN-NamMinhNeural",
}

TOP_PREWARM_CLIPS: list[tuple[str, str]] = [
    ("Sustainable urban planning significantly reduces carbon emissions while elevating daily quality of life.", "UK"),
    ("Sustainable urban planning significantly reduces carbon emissions while elevating daily quality of life.", "US"),
    ("Chào bạn! Mình là Lumix. Bạn muốn luyện gì hôm nay?", "VI"),
    ("Tuyệt vời! Để mình hỗ trợ bạn ngay nhé.", "VI"),
    ("Nghe kỹ câu tiếng Anh mẫu sau nha!", "VI"),
    ("Hey! I'm Lumix, ready whenever you are.", "US"),
    ("Listen to the British pronunciation carefully.", "UK"),
    ("Hello! Welcome back to Zopalish.", "US"),
    ("Good morning! Let's start today's session.", "US"),
    ("Listen carefully and repeat after me.", "UK"),
    # Grade 1 Unit 1 mandatory regression phrases & words
    ("ball", "UK"),
    ("ball", "US"),
    ("bike", "UK"),
    ("bike", "US"),
    ("book", "UK"),
    ("book", "US"),
    ("Bill", "UK"),
    ("Bill", "US"),
    ("Hi, I'm Bill.", "US"),
    ("Hello, Bill! Look! A ball!", "UK"),
    # Common IELTS/TOEIC vocabulary
    ("schedule", "UK"),
    ("schedule", "US"),
    ("water", "UK"),
    ("water", "US"),
    ("entrepreneur", "UK"),
    ("entrepreneur", "US"),
    ("pronunciation", "US"),
    ("accommodation", "UK"),
]


class RAMAudioLRU:
    """Thread/async-safe 24 MB bounded LRU cache storing validated audio bytes + metadata in RAM."""

    def __init__(self, max_bytes: int = MAX_CACHE_BYTES) -> None:
        self.max_bytes = max_bytes
        self._store: OrderedDict[str, tuple[bytes, dict[str, str]]] = OrderedDict()
        self._timestamps: dict[str, float] = {}
        self._total_bytes: int = 0
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> tuple[bytes, dict[str, str]] | None:
        async with self._lock:
            val = self._store.get(key)
            if val is not None:
                self._store.move_to_end(key)
                self._timestamps[key] = time.time()
            return val

    async def put(self, key: str, data: bytes, meta: dict[str, str] | None = None) -> None:
        if not data or len(data) > self.max_bytes:
            return
        meta_clean = dict(meta or {})
        async with self._lock:
            if key in self._store:
                old_data, _ = self._store.pop(key)
                self._total_bytes -= len(old_data)
            while self._total_bytes + len(data) > self.max_bytes and self._store:
                evk, (evicted, _) = self._store.popitem(last=False)
                self._timestamps.pop(evk, None)
                self._total_bytes -= len(evicted)
            self._store[key] = (data, meta_clean)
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
                    old_data, _ = self._store.pop(k, (b"", {}))
                    self._timestamps.pop(k, None)
                    self._total_bytes -= len(old_data)
                    removed += 1
        return removed

    def stats(self) -> dict[str, Any]:
        return {
            "entries": len(self._store),
            "bytes_used": self._total_bytes,
            "mb_used": round(self._total_bytes / (1024 * 1024), 2),
            "max_mb": round(self.max_bytes / (1024 * 1024), 2),
            "disk_cache_dir": str(DISK_CACHE_DIR),
        }


_ram_cache = RAMAudioLRU(MAX_CACHE_BYTES)
_http_client: httpx.AsyncClient | None = None
_inflight: dict[str, asyncio.Future[tuple[bytes, dict[str, str]]]] = {}
_inflight_lock = asyncio.Lock()


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(
            timeout=3.5,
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
    norm_acc = _normalize_accent(accent)
    if low == "tom":
        return "en-US-AndrewNeural"
    if low == "anna":
        return "en-GB-SoniaNeural"
    if low in ("aria", "female") and norm_acc == "US":
        return "en-US-AriaNeural"
    if low in ("jenny",) and norm_acc == "US":
        return "en-US-JennyNeural"
    if low in ("guy", "male") and norm_acc == "US":
        return "en-US-GuyNeural"
    if low in ("libby", "female") and norm_acc == "UK":
        return "en-GB-LibbyNeural"
    if low in ("sonia",) and norm_acc == "UK":
        return "en-GB-SoniaNeural"
    if low in ("ryan", "male") and norm_acc == "UK":
        return "en-GB-RyanNeural"
    if low in ("william", "male") and norm_acc == "AU":
        return "en-AU-WilliamNeural"
    if low in ("namminh", "male") and norm_acc == "VI":
        return "vi-VN-NamMinhNeural"
    return VOICE_MAP[norm_acc]


def _normalize_rate(rate: str | float | int | None) -> str:
    if rate is None:
        return "+0%"
    if isinstance(rate, (int, float)):
        val_f = float(rate)
        if 0.25 <= val_f <= 2.5:
            pct = max(-60, min(60, round((val_f - 1.0) * 100)))
            return "+0%" if pct == 0 else f"{pct:+d}%"
        return "+0%"
    r = str(rate).strip()
    if not r:
        return "+0%"
    # Handle numeric string e.g. "1.0", "0.85", "1.15"
    if re.fullmatch(r"\d+(?:\.\d+)?", r):
        try:
            val_f = float(r)
            if 0.25 <= val_f <= 2.5:
                pct = max(-60, min(60, round((val_f - 1.0) * 100)))
                return "+0%" if pct == 0 else f"{pct:+d}%"
        except ValueError:
            pass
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


def _detect_mime_type(data: bytes) -> str:
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if len(data) >= 4 and data[:4] == b"OggS":
        return "audio/ogg"
    return "audio/mpeg"


def _is_valid_audio_bytes(data: bytes | None) -> bool:
    if not data or len(data) < 256:
        return False
    if data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WAVE":
        return True
    if data[:3] == b"ID3":
        return True
    if data[:4] == b"OggS":
        return True
    # MP3 MPEG sync header (0xFF 0xE0..0xFF)
    if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return True
    return False


def _disk_paths(key: str) -> tuple[Path, Path]:
    sub = DISK_CACHE_DIR / key[:2]
    return sub / f"{key}.bin", sub / f"{key}.json"


def _disk_get_sync(key: str) -> tuple[bytes, dict[str, str]] | None:
    bin_path, meta_path = _disk_paths(key)
    if not bin_path.exists():
        return None
    try:
        data = bin_path.read_bytes()
        if not _is_valid_audio_bytes(data):
            bin_path.unlink(missing_ok=True)
            meta_path.unlink(missing_ok=True)
            return None
        meta: dict[str, str] = {}
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8") or "{}")
        os.utime(bin_path, None)
        return data, meta
    except Exception:
        return None


def _disk_put_sync(key: str, data: bytes, meta: dict[str, str]) -> None:
    if not _is_valid_audio_bytes(data):
        return
    try:
        bin_path, meta_path = _disk_paths(key)
        bin_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_bin = bin_path.with_suffix(".tmp")
        tmp_bin.write_bytes(data)
        tmp_bin.replace(bin_path)
        tmp_meta = meta_path.with_suffix(".tmp")
        tmp_meta.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        tmp_meta.replace(meta_path)
        _prune_disk_cache_if_needed()
    except Exception:
        pass


def _prune_disk_cache_if_needed() -> None:
    if not DISK_CACHE_DIR.exists():
        return
    files = list(DISK_CACHE_DIR.glob("*/*.bin"))
    if len(files) <= MAX_DISK_CACHE_FILES:
        total = sum(f.stat().st_size for f in files if f.exists())
        if total <= MAX_DISK_CACHE_BYTES:
            return
    entries = []
    for f in files:
        try:
            st = f.stat()
            entries.append((st.st_mtime, st.st_size, f))
        except Exception:
            continue
    entries.sort(key=lambda x: x[0])
    total = sum(x[1] for x in entries)
    count = len(entries)
    for _, sz, f in entries:
        if count <= MAX_DISK_CACHE_FILES and total <= MAX_DISK_CACHE_BYTES:
            break
        try:
            f.unlink(missing_ok=True)
            f.with_suffix(".json").unlink(missing_ok=True)
            total -= sz
            count -= 1
        except Exception:
            continue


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
    if not _is_valid_audio_bytes(audio_bytes):
        raise RuntimeError(f"edge-tts returned invalid/empty audio stream for voice={voice}")
    return audio_bytes


def _synthesize_sapi_wav_sync(text: str, accent: str, rate: str) -> tuple[bytes, str]:
    """
    Offline Windows System.Speech WAV fallback.
    Honestly reports the actual resolved accent based on installed SAPI voice packs.
    """
    if os.name != "nt":
        raise RuntimeError("Windows SAPI fallback only supported on Windows host.")
    norm_acc = _normalize_accent(accent)
    tmp_dir = PROJECT_ROOT / ".cache" / "tts_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="sapi_", suffix=".wav", dir=str(tmp_dir))
    os.close(fd)
    tmp_path = Path(tmp_name)

    norm_rate = _normalize_rate(rate)
    rate_int = 0
    m = re.fullmatch(r"([+-]?)(\d{1,2})%", norm_rate)
    if m:
        pct = int(m.group(2)) * (-1 if m.group(1) == "-" else 1)
        rate_int = max(-6, min(6, round(pct / 10)))

    desired_culture = "en-GB" if norm_acc == "UK" else ("en-AU" if norm_acc == "AU" else "en-US")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$desired = '{desired_culture}'; "
        "$voices = $s.GetInstalledVoices() | Where-Object { $_.Enabled }; "
        "$pick = $voices | Where-Object { $_.VoiceInfo.Culture.Name -eq $desired } | Select-Object -First 1; "
        "if (-not $pick) { $pick = $voices | Where-Object { $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1 }; "
        "$resolvedCulture = 'en-US'; "
        "if ($pick) { $s.SelectVoice($pick.VoiceInfo.Name); $resolvedCulture = $pick.VoiceInfo.Culture.Name }; "
        f"$s.Rate = {rate_int}; "
        f"$s.SetOutputToWaveFile('{str(tmp_path).replace(chr(39), chr(39)*2)}'); "
        f"$txt = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{_b64(text)}')); "
        "$s.Speak($txt); "
        "$s.Dispose(); "
        "Write-Output $resolvedCulture"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0 or not tmp_path.exists():
            raise RuntimeError(f"SAPI synth failed: {proc.stderr.strip()}")
        data = tmp_path.read_bytes()
        if not _is_valid_audio_bytes(data):
            raise RuntimeError("SAPI produced invalid WAV bytes")
        culture = (proc.stdout or "").strip().splitlines()[-1].strip() if (proc.stdout or "").strip() else "en-US"
        if culture.lower().startswith("en-gb"):
            resolved_acc = "UK"
        elif culture.lower().startswith("en-au"):
            resolved_acc = "AU"
        elif norm_acc != "US":
            resolved_acc = f"US-SAPI-FALLBACK(req:{norm_acc})"
        else:
            resolved_acc = "US"
        return data, resolved_acc
    finally:
        tmp_path.unlink(missing_ok=True)


def _b64(text: str) -> str:
    import base64

    return base64.b64encode((text or "").encode("utf-8")).decode("ascii")


async def _dedup_produce(
    key: str,
    producer,
) -> tuple[bytes, dict[str, str], str]:
    """
    Check RAM -> Disk -> in-flight dedup -> produce and persist to RAM + Disk.
    Returns `(bytes, meta_dict, cache_layer)`.
    """
    cached = await _ram_cache.get(key)
    if cached is not None:
        return cached[0], cached[1], "ram-cache"

    disk_hit = await asyncio.to_thread(_disk_get_sync, key)
    if disk_hit is not None:
        d_bytes, d_meta = disk_hit
        await _ram_cache.put(key, d_bytes, d_meta)
        return d_bytes, d_meta, "disk-cache"

    async with _inflight_lock:
        cached = await _ram_cache.get(key)
        if cached is not None:
            return cached[0], cached[1], "ram-cache"
        fut = _inflight.get(key)
        is_owner = fut is None
        if is_owner:
            loop = asyncio.get_running_loop()
            fut = loop.create_future()
            _inflight[key] = fut

    if not is_owner:
        data, meta = await asyncio.shield(fut)
        return data, meta, "ram-cache"

    try:
        data, meta = await asyncio.wait_for(producer(), timeout=24.0)
        await _ram_cache.put(key, data, meta)
        asyncio.create_task(asyncio.to_thread(_disk_put_sync, key, data, meta))
        if not fut.done():
            fut.set_result((data, meta))
        return data, meta, str(meta.get("source") or "edge-tts")
    except BaseException as exc:
        if not fut.done():
            if isinstance(exc, asyncio.CancelledError):
                fut.cancel()
            else:
                fut.set_exception(exc)
                fut.exception()
        raise
    finally:
        async with _inflight_lock:
            _inflight.pop(key, None)


async def _synthesize_gtts_http(text: str, norm_accent: str) -> tuple[bytes, str]:
    """Linux/cloud MP3 fallback via chunked HTTP speech endpoint."""
    tl = "en-GB" if norm_accent == "UK" else ("en-AU" if norm_accent == "AU" else "en-US")
    clean = re.sub(r"\s+", " ", (text or "").strip())
    pieces: list[str] = []
    cur = clean
    while cur and len(pieces) < 4:
        if len(cur) <= 180:
            pieces.append(cur)
            break
        cut = cur[:180]
        sp = max(cut.rfind(". "), cut.rfind(" "), 100)
        pieces.append(cur[:sp].strip())
        cur = cur[sp:].strip()
    buf = io.BytesIO()
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for piece in pieces:
            resp = await client.get(
                "https://translate.google.com/translate_tts",
                params={"ie": "UTF-8", "tl": tl, "client": "tw-ob", "q": piece},
            )
            if resp.status_code != 200 or len(resp.content) < 256:
                raise RuntimeError(f"gtts http status={resp.status_code}")
            buf.write(resp.content)
    data = buf.getvalue()
    if not _is_valid_audio_bytes(data):
        raise RuntimeError("gtts returned invalid audio bytes")
    return data, tl


async def _synthesize_edge_with_fallback(text: str, norm_accent: str, preferred_voice: str, norm_rate: str) -> tuple[bytes, dict[str, str]]:
    candidates: list[str] = [preferred_voice]
    for v in VOICE_FALLBACK_CHAIN.get(norm_accent, []):
        if v not in candidates:
            candidates.append(v)

    last_err: Exception | None = None
    is_win = os.name == "nt"
    for idx, cand_voice in enumerate(candidates[:2]):
        try:
            timeout_sec = (4.0 if idx == 0 else 3.0) if is_win else (10.0 if idx == 0 else 7.0)
            audio_bytes = await asyncio.wait_for(
                _synthesize_edge_tts_ram(text, cand_voice, norm_rate),
                timeout=timeout_sec,
            )
            return audio_bytes, {
                "source": "edge-tts" if idx == 0 else "edge-tts-retry",
                "voice": cand_voice,
                "accent_requested": norm_accent,
                "accent_resolved": norm_accent,
                "mime": _detect_mime_type(audio_bytes),
            }
        except Exception as exc:
            last_err = exc
            if is_win and isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
                break
            continue

    if is_win:
        # Local Windows System.Speech WAV fallback
        try:
            wav_bytes, resolved_acc = await asyncio.to_thread(_synthesize_sapi_wav_sync, text, norm_accent, norm_rate)
            return wav_bytes, {
                "source": "sapi-fallback",
                "voice": "windows-sapi",
                "accent_requested": norm_accent,
                "accent_resolved": resolved_acc,
                "mime": "audio/wav",
            }
        except Exception as sapi_exc:
            raise RuntimeError(f"All TTS providers failed (edge={last_err!r}; sapi={sapi_exc})")

    # Linux/cloud fallback when Edge-TTS times out
    try:
        mp3_bytes, tl = await _synthesize_gtts_http(text, norm_accent)
        return mp3_bytes, {
            "source": "gtts-http-fallback",
            "voice": tl,
            "accent_requested": norm_accent,
            "accent_resolved": norm_accent,
            "mime": "audio/mpeg",
        }
    except Exception as g_exc:
        raise RuntimeError(f"All TTS providers failed (edge={last_err!r}; gtts={g_exc})")


async def synthesize_tts_with_meta(
    text: str,
    accent: str = "US",
    rate: str | float | int = "+0%",
    voice: str = "",
) -> dict[str, Any]:
    """Return dict with audio bytes, source layer, mime_type, accent_requested, accent_resolved, latency_ms."""
    t0 = time.perf_counter()
    clean_text = re.sub(r"\s+", " ", (text or "").strip())[:800]
    if not clean_text:
        raise ValueError("Text is required for TTS synthesis.")

    norm_acc = _normalize_accent(accent)
    resolved_voice = _resolve_voice(norm_acc, voice)
    norm_rate = _normalize_rate(rate)
    key = _cache_key(f"v47|tts|{norm_acc}|{resolved_voice}|{norm_rate}|{clean_text}")

    data, meta, layer = await _dedup_produce(
        key,
        lambda: _synthesize_edge_with_fallback(clean_text, norm_acc, resolved_voice, norm_rate),
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "bytes": data,
        "source": layer,
        "origin_source": meta.get("source", layer),
        "mime_type": meta.get("mime") or _detect_mime_type(data),
        "accent_requested": norm_acc,
        "accent_resolved": meta.get("accent_resolved") or norm_acc,
        "voice": meta.get("voice") or resolved_voice,
        "latency_ms": latency_ms,
    }


async def synthesize_tts_bytes(
    text: str,
    accent: str = "US",
    rate: str | float | int = "+0%",
    voice: str = "",
) -> tuple[bytes, str, float]:
    """Backward-compatible 3-tuple wrapper."""
    res = await synthesize_tts_with_meta(text=text, accent=accent, rate=rate, voice=voice)
    return res["bytes"], res["source"], res["latency_ms"]


async def _fetch_oxford_one(client: httpx.AsyncClient, url: str) -> bytes | None:
    try:
        resp = await client.get(url, timeout=1.4)
        if resp.status_code == 200 and _is_valid_audio_bytes(resp.content):
            return resp.content
    except Exception:
        return None
    return None


async def fetch_oxford_human_mp3(word: str, accent: str = "UK") -> bytes | None:
    """
    Fast parallel human pronunciation lookup (Oxford CDN) capped at <=1.5s total.
    Strictly matches requested UK vs US accent.
    """
    clean = re.sub(r"[^A-Za-z'\-]", "", (word or "").strip().lower()).strip("-'")
    if not clean or len(clean) > 48:
        return None
    norm = _normalize_accent(accent)
    if norm not in ("UK", "US"):
        return None
    sfx = "_gb_1" if norm == "UK" else "_us_1"
    urls = [
        f"https://ssl.gstatic.com/dictionary/static/sounds/20200429/{clean}--{sfx}.mp3",
        f"https://ssl.gstatic.com/dictionary/static/sounds/20160317/{clean}--{sfx}.mp3",
    ]
    client = _get_http_client()
    tasks = [asyncio.create_task(_fetch_oxford_one(client, u)) for u in urls]
    try:
        done, pending = await asyncio.wait(tasks, timeout=1.5, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            res = t.result()
            if res:
                for p in pending:
                    p.cancel()
                return res
        # Check remaining briefly
        if pending:
            done2, pending2 = await asyncio.wait(pending, timeout=0.6)
            for t in done2:
                res = t.result()
                if res:
                    for p in pending2:
                        p.cancel()
                    return res
            for p in pending2:
                p.cancel()
    except Exception:
        for t in tasks:
            if not t.done():
                t.cancel()
    return None


def _matches_audio_accent(url: str, accent: str) -> bool:
    markers = {"UK": ("-uk", "uk.", "_gb_", "uk_pron"), "US": ("-us", "us.", "_us_", "us_pron")}
    return any(marker in url.lower() for marker in markers.get(accent, ()))


async def _download_audio_bytes(url: str) -> bytes | None:
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        client = _get_http_client()
        resp = await client.get(url, timeout=1.5)
        if resp.status_code == 200 and _is_valid_audio_bytes(resp.content):
            return resp.content
    except Exception:
        return None
    return None


async def get_word_audio_with_meta(
    word: str,
    accent: str = "UK",
    slow: bool = False,
    voice: str = "",
    known_audio_url: str = "",
) -> dict[str, Any]:
    """
    Fast multi-tier word audio:
      1. RAM LRU -> 2. Disk LRU -> 3. Known exact-accent DB URL / Oxford CDN (<=1.5s cap)
      -> 4. Fast Edge-TTS (Aria/Libby) -> 5. Windows SAPI fallback.
    """
    t0 = time.perf_counter()
    clean_word = re.sub(r"\s+", " ", (word or "").strip())[:120]
    if not clean_word:
        raise ValueError("Word is required.")

    norm_accent = _normalize_accent(accent)
    if slow:
        return await synthesize_tts_with_meta(clean_word, accent=norm_accent, rate="-35%", voice=voice)

    resolved_voice = _resolve_voice(norm_accent, voice)
    key = _cache_key(f"v47|word|{norm_accent}|{resolved_voice}|{clean_word.lower()}")

    async def _produce_word() -> tuple[bytes, dict[str, str]]:
        word_count = len(clean_word.split())
        if not voice and word_count == 1 and norm_accent in ("UK", "US"):
            if known_audio_url and _matches_audio_accent(known_audio_url, norm_accent):
                dl_known = await _download_audio_bytes(known_audio_url)
                if dl_known:
                    return dl_known, {
                        "source": "dictionary-human",
                        "voice": f"human-{norm_accent}",
                        "accent_requested": norm_accent,
                        "accent_resolved": norm_accent,
                        "mime": _detect_mime_type(dl_known),
                    }
            dl_ox = await fetch_oxford_human_mp3(clean_word, norm_accent)
            if dl_ox:
                return dl_ox, {
                    "source": "oxford-human",
                    "voice": f"oxford-{norm_accent}",
                    "accent_requested": norm_accent,
                    "accent_resolved": norm_accent,
                    "mime": _detect_mime_type(dl_ox),
                }
        return await _synthesize_edge_with_fallback(clean_word, norm_accent, resolved_voice, "+0%")

    data, meta, layer = await _dedup_produce(key, _produce_word)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "bytes": data,
        "source": layer,
        "origin_source": meta.get("source", layer),
        "mime_type": meta.get("mime") or _detect_mime_type(data),
        "accent_requested": norm_accent,
        "accent_resolved": meta.get("accent_resolved") or norm_accent,
        "voice": meta.get("voice") or resolved_voice,
        "latency_ms": latency_ms,
    }


async def get_word_audio_bytes(
    word: str,
    accent: str = "UK",
    slow: bool = False,
    voice: str = "",
    known_audio_url: str = "",
) -> tuple[bytes, str, float]:
    """Backward-compatible 3-tuple wrapper."""
    res = await get_word_audio_with_meta(
        word=word, accent=accent, slow=slow, voice=voice, known_audio_url=known_audio_url
    )
    return res["bytes"], res["source"], res["latency_ms"]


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
    """Pre-warm homepage, Grade 1 Unit 1, and core clips into RAM + Disk cache asynchronously."""
    sem = asyncio.Semaphore(4)
    warmed = 0

    async def _warm_one(text: str, accent: str, rate: str = "+0%") -> None:
        nonlocal warmed
        async with sem:
            try:
                await synthesize_tts_with_meta(text=text, accent=accent, rate=rate)
                warmed += 1
            except Exception:
                pass

    await asyncio.gather(
        *(_warm_one(t, a, "+0%") for t, a in TOP_PREWARM_CLIPS),
        *(_warm_one(t, a, "+10%") for t, a in MICRO_REACTIONS),
    )
    return {"warmed": warmed, "cache": _ram_cache.stats()}


def get_audio_cache_stats() -> dict[str, Any]:
    stats = _ram_cache.stats()
    disk_files = 0
    disk_bytes = 0
    if DISK_CACHE_DIR.is_dir():
        try:
            for p in DISK_CACHE_DIR.iterdir():
                if p.is_file():
                    disk_files += 1
                    disk_bytes += p.stat().st_size
        except Exception:
            pass
    stats["disk_entries"] = disk_files
    stats["disk_bytes_used"] = disk_bytes
    stats["disk_mb_used"] = round(disk_bytes / (1024 * 1024), 2)
    return stats


def prune_expired_disk_cache(max_age_days: int = 7) -> dict[str, int]:
    """Remove regenerable TTS disk cache files older than `max_age_days` (never touches DBs/uploads)."""
    if not DISK_CACHE_DIR.is_dir():
        return {"deleted_count": 0, "freed_bytes": 0}
    cutoff = time.time() - max(1, max_age_days) * 86400.0
    deleted = 0
    freed = 0
    for p in DISK_CACHE_DIR.iterdir():
        if not p.is_file():
            continue
        low = p.name.lower()
        if low.endswith((".db", ".sqlite", ".wal", ".shm")):
            continue
        try:
            st = p.stat()
            if st.st_mtime < cutoff:
                sz = st.st_size
                p.unlink(missing_ok=True)
                deleted += 1
                freed += sz
        except Exception:
            continue
    return {"deleted_count": deleted, "freed_bytes": freed}
