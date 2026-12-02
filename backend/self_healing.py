"""
OmniEnglish AI — Silent Background Cloud Cache Auto-Purge & Self-Healing Engine.

Runs an async watchdog every 180s inside FastAPI lifespan to prevent OOM on
Render 256MB-512MB instances:
  - Purges ONLY ephemeral caches (TTS RAM chunks TTL > 15m, YouTube/Lookup RAM caches,
    stale /tmp/*.tmp files), then triggers gc.collect().
  - NEVER touches user accounts, SRS cards, notes, exam attempts, or /tmp/cloud_users.db!
  - Re-handshakes Turso HTTP pipeline & Groq connectivity silently when needed.
"""
from __future__ import annotations

import asyncio
import gc
import os
import tempfile
import time
from typing import Any

import httpx

WATCHDOG_INTERVAL_SEC = 180
RAM_SOFT_LIMIT_MB = 210.0
EPHEMERAL_TTL_SEC = 900  # 15 minutes


def _get_process_rss_mb() -> float:
    try:
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status", "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        kb = int(line.split()[1])
                        return round(kb / 1024.0, 2)
    except Exception:
        pass
    return 0.0


def _purge_stale_tmp_files(max_age_sec: int = EPHEMERAL_TTL_SEC) -> int:
    """Delete only temporary *.tmp files in temp dir; NEVER touch *.db* files."""
    removed = 0
    tmp_root = tempfile.gettempdir()
    now = time.time()
    try:
        for entry in os.scandir(tmp_root):
            if not entry.is_file():
                continue
            low = entry.name.lower()
            if not (low.endswith(".tmp") or low.startswith("omni_tmp_")):
                continue
            if ".db" in low or ".sqlite" in low:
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


async def _check_groq_reachable() -> bool:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        return False
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {key}"},
            )
            return r.status_code == 200
    except Exception:
        return False


async def run_self_heal(
    cloud_db: Any,
    audio_engine: Any,
    ephemeral_caches: dict[str, Any] | None = None,
    force_purge: bool = True,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    purged_audio = 0
    purged_dict = 0

    try:
        if audio_engine is not None and hasattr(audio_engine, "_ram_cache"):
            cache = audio_engine._ram_cache
            if force_purge and hasattr(cache, "purge_ephemeral"):
                purged_audio = await cache.purge_ephemeral(keep_top=50, max_age_sec=EPHEMERAL_TTL_SEC)
    except Exception:
        pass

    if ephemeral_caches:
        for name, obj in ephemeral_caches.items():
            try:
                if isinstance(obj, dict):
                    if force_purge and len(obj) > 30:
                        excess = len(obj) - 30
                        for k in list(obj.keys())[:excess]:
                            obj.pop(k, None)
                            purged_dict += 1
            except Exception:
                pass

    purged_tmp = _purge_stale_tmp_files()
    collected = gc.collect()

    # Reset idle HTTP clients cleanly without losing user state
    turso_ok = False
    try:
        if audio_engine is not None and hasattr(audio_engine, "close_audio_engine"):
            await audio_engine.close_audio_engine()
    except Exception:
        pass

    try:
        if cloud_db is not None and hasattr(cloud_db, "reconnect"):
            turso_ok = await cloud_db.reconnect()
        elif cloud_db is not None:
            turso_ok = bool(cloud_db.get_status().get("connected"))
    except Exception:
        turso_ok = False

    groq_ok = await _check_groq_reachable()

    return {
        "ok": True,
        "rss_mb": _get_process_rss_mb(),
        "purged_items": purged_audio + purged_dict + purged_tmp,
        "purged_audio": purged_audio,
        "purged_cache_entries": purged_dict,
        "purged_tmp_files": purged_tmp,
        "gc_collected": collected,
        "turso_ok": turso_ok,
        "groq_ok": groq_ok,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


async def watchdog_loop(
    cloud_db: Any,
    audio_engine: Any,
    ephemeral_caches: dict[str, Any] | None = None,
) -> None:
    while True:
        await asyncio.sleep(WATCHDOG_INTERVAL_SEC)
        try:
            rss = _get_process_rss_mb()
            audio_mb = 0.0
            if audio_engine is not None and hasattr(audio_engine, "_ram_cache"):
                audio_mb = float(audio_engine._ram_cache.stats().get("mb_used") or 0.0)
            over_budget = (rss > RAM_SOFT_LIMIT_MB) or (audio_mb > 18.0)

            # Always trim TTL-expired audio & /tmp/*.tmp; force deeper purge if RAM high
            if audio_engine is not None and hasattr(audio_engine, "_ram_cache"):
                if hasattr(audio_engine._ram_cache, "purge_ephemeral"):
                    await audio_engine._ram_cache.purge_ephemeral(
                        keep_top=25 if over_budget else 50,
                        max_age_sec=300 if over_budget else EPHEMERAL_TTL_SEC,
                    )
            _purge_stale_tmp_files(max_age_sec=300 if over_budget else EPHEMERAL_TTL_SEC)

            if over_budget and ephemeral_caches:
                for obj in ephemeral_caches.values():
                    if isinstance(obj, dict) and len(obj) > 20:
                        for k in list(obj.keys())[: len(obj) - 20]:
                            obj.pop(k, None)
                gc.collect()

            if cloud_db is not None and hasattr(cloud_db, "reconnect"):
                st = cloud_db.get_status()
                if not st.get("connected") or st.get("backend") != "turso":
                    if os.environ.get("TURSO_DATABASE_URL") and os.environ.get("TURSO_AUTH_TOKEN"):
                        await cloud_db.reconnect()
        except asyncio.CancelledError:
            break
        except Exception:
            pass
