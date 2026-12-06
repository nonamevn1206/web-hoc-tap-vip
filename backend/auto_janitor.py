"""
Zopalish V14.0 — 60-Second Ephemeral Cloud Auto-Janitor.

Runs every 60 seconds inside FastAPI lifespan to prevent RAM creep on
256MB-512MB cloud instances:
  - Purges ONLY ephemeral caches (TTS RAM buffers > 10m if over soft cap,
    lookup/YouTube caches, stale *.tmp scratch files) + gc.collect().
  - NEVER touches any .db, .sqlite, .db-wal, .db-shm files or user tables!
"""
from __future__ import annotations

import asyncio
import ctypes
import gc
import os
import tempfile
import time
from typing import Any

JANITOR_INTERVAL_SEC = 60
EPHEMERAL_TTL_SEC = 600  # 10 minutes
RAM_SOFT_LIMIT_MB = 200.0

_janitor_state: dict[str, Any] = {
    "interval_sec": JANITOR_INTERVAL_SEC,
    "cycles": 0,
    "total_purged": 0,
    "last_purged_at": None,
    "last_rss_mb": 0.0,
    "user_data_protected": True,
}


def _read_rss_mb() -> float:
    try:
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status", "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        return round(int(line.split()[1]) / 1024.0, 2)
    except Exception:
        pass
    if os.name == "nt":
        try:
            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.WorkingSetSize / (1024.0 * 1024.0), 2)
        except Exception:
            pass
    return 0.0


def _purge_scratch_tmp_files(max_age_sec: int = EPHEMERAL_TTL_SEC) -> int:
    """Remove only expired scratch *.tmp files; NEVER delete *.db* / user vaults."""
    removed = 0
    tmp_root = tempfile.gettempdir()
    now = time.time()
    try:
        for entry in os.scandir(tmp_root):
            if not entry.is_file():
                continue
            low = entry.name.lower()
            if ".db" in low or ".sqlite" in low or ".wal" in low or ".shm" in low:
                continue
            if not low.startswith(("omni_tmp_", "zopalish_tmp_")):
                continue
            try:
                if now - entry.stat().st_mtime > max_age_sec:
                    os.unlink(entry.path)
                    removed += 1
            except Exception:
                pass
    except Exception:
        pass
    return removed


def get_janitor_stats() -> dict[str, Any]:
    return dict(_janitor_state)


async def run_janitor_pass(
    audio_engine: Any,
    ephemeral_caches: dict[str, Any] | None = None,
) -> dict[str, Any]:
    purged = 0
    rss = _read_rss_mb()
    audio_mb = 0.0
    if audio_engine is not None and hasattr(audio_engine, "_ram_cache"):
        try:
            audio_mb = float(audio_engine._ram_cache.stats().get("mb_used") or 0.0)
        except Exception:
            audio_mb = 0.0
    high_pressure = (rss > RAM_SOFT_LIMIT_MB) or (audio_mb > 18.0)

    if audio_engine is not None and hasattr(audio_engine, "_ram_cache"):
        cache = audio_engine._ram_cache
        if hasattr(cache, "purge_ephemeral"):
            try:
                purged += await cache.purge_ephemeral(
                    keep_top=25 if high_pressure else 50,
                    max_age_sec=300 if high_pressure else EPHEMERAL_TTL_SEC,
                )
            except Exception:
                pass

    if high_pressure and ephemeral_caches:
        for obj in ephemeral_caches.values():
            if isinstance(obj, dict) and len(obj) > 25:
                for k in list(obj.keys())[: len(obj) - 25]:
                    obj.pop(k, None)
                    purged += 1

    if high_pressure:
        try:
            from backend import ai_engine  # type: ignore
            if hasattr(ai_engine, "purge_ephemeral_caches"):
                purged += int(ai_engine.purge_ephemeral_caches(max_age_sec=300))
        except Exception:
            pass

    purged += _purge_scratch_tmp_files(max_age_sec=300 if high_pressure else EPHEMERAL_TTL_SEC)
    if high_pressure or _janitor_state["cycles"] % 5 == 0:
        gc.collect()

    _janitor_state["cycles"] += 1
    _janitor_state["total_purged"] += purged
    _janitor_state["last_rss_mb"] = rss
    if purged > 0 or _janitor_state["last_purged_at"] is None:
        _janitor_state["last_purged_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return get_janitor_stats()


async def janitor_loop(
    audio_engine: Any,
    ephemeral_caches: dict[str, Any] | None = None,
) -> None:
    while True:
        await asyncio.sleep(JANITOR_INTERVAL_SEC)
        try:
            await run_janitor_pass(audio_engine, ephemeral_caches)
        except asyncio.CancelledError:
            break
        except Exception:
            pass
