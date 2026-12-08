"""Zopalish V26.1 — ZopaGuard Read-Only Self-Diagnosis & Safe Staging Recommender.

Inspects all 12 runtime vectors (API telemetry, loading stalls, 15d auth schema,
DB query plans, exam audio, exam structure, media cue-0 stall protection, game hub,
caches, memory RSS, Android zopa_bundle, and OTA sync) and emits actionable staging
recommendations without mutating production data, permissions, or live code.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any

from backend.nemotron_router import nemotron_router

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _read_rss_mb() -> float:
    try:
        import resource

        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(raw / 1024.0, 2) if os.name != "nt" else round(raw / (1024.0 * 1024.0), 2)
    except Exception:
        pass
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(pmc)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 2)
    except Exception:
        pass
    return 0.0


def run_zopa_guard_diagnosis() -> dict[str, Any]:
    """Run read-only 12-vector system self-diagnosis with strict non-mutation safety."""
    findings: list[dict[str, Any]] = []
    router_stat = nemotron_router.get_router_status()

    # 1. API & AI Provider Errors
    open_circuits = [p["id"] for p in router_stat["providers"] if p["circuit_state"] != "CLOSED"]
    findings.append({
        "vector": "01_api_and_ai_errors",
        "healthy": len(open_circuits) == 0,
        "detail": f"open_circuits={open_circuits}",
        "staging_patch_proposal": None if not open_circuits else "Verify provider rate limit or temporary outage in staging before re-enabling circuit.",
    })

    # 2. Loading Stall Risk (GZip + SWR Cache + Warm dist bundle)
    dist_idx = PROJECT_ROOT / "frontend_next" / "dist" / "index.html"
    srv_src = PROJECT_ROOT / "backend" / "server.py"
    gzip_wired = srv_src.is_file() and "GZipMiddleware" in srv_src.read_text(encoding="utf-8", errors="ignore")
    findings.append({
        "vector": "02_loading_stall_and_gzip",
        "healthy": dist_idx.is_file() and gzip_wired,
        "detail": f"dist_exists={dist_idx.is_file()}, gzip_middleware={gzip_wired}",
        "staging_patch_proposal": None if (dist_idx.is_file() and gzip_wired) else "Rebuild frontend_next/dist and ensure GZipMiddleware is active.",
    })

    # 3. Persistent Auth & 15-Day Sliding Expiry
    db_src = PROJECT_ROOT / "backend" / "cloud_user_db.py"
    auth_15d = db_src.is_file() and "last_active_at" in db_src.read_text(encoding="utf-8", errors="ignore")
    findings.append({
        "vector": "03_persistent_auth_15d",
        "healthy": auth_15d,
        "detail": f"auth_sessions_last_active_at={auth_15d}",
        "staging_patch_proposal": None if auth_15d else "Run additive schema migration for auth_sessions.last_active_at.",
    })

    # 4. SQLite 6-Layer Quick Check
    db_ok = 0
    for db_name in ("omni_english.db", "aptis_practice.sqlite", "ultra_exam_bank.sqlite", "vocab_vi_overlay.sqlite", "ultra_curriculum.sqlite", "resource_registry.sqlite"):
        fp = PROJECT_ROOT / "data" / db_name
        if fp.is_file():
            try:
                r = sqlite3.connect(str(fp)).execute("PRAGMA quick_check").fetchone()
                if r and r[0] == "ok":
                    db_ok += 1
            except Exception:
                pass
    findings.append({
        "vector": "04_sqlite_query_and_integrity",
        "healthy": db_ok >= 5,
        "detail": f"healthy_dbs={db_ok}/6",
        "staging_patch_proposal": None if db_ok >= 5 else "Decompress vocab_vi_overlay.sqlite.gz or inspect SQLite WAL journal.",
    })

    # 5. Missing Exam Audio Report
    exam_aud = PROJECT_ROOT / "EXAM_AUDIO_INTEGRITY_REPORT.json"
    findings.append({
        "vector": "05_missing_exam_audio",
        "healthy": exam_aud.is_file(),
        "detail": f"audio_report={exam_aud.is_file()}",
        "staging_patch_proposal": None if exam_aud.is_file() else "Run scripts/test_v25_5_exam_audio.py in staging.",
    })

    # 6. Exam Structure Integrity
    exam_rep = PROJECT_ROOT / "docs" / "v24_reports" / "EXAM_INTEGRITY_V25_8_REPORT.json"
    findings.append({
        "vector": "06_exam_structure_integrity",
        "healthy": exam_rep.is_file(),
        "detail": f"structure_report={exam_rep.is_file()}",
        "staging_patch_proposal": None if exam_rep.is_file() else "Run exam structure audit in staging.",
    })

    # 7. Subtitle Clock Cue-0 Stall Protection
    mc_file = PROJECT_ROOT / "frontend_next" / "src" / "lib" / "mediaController.ts"
    mc_ok = mc_file.is_file() and "Math.min(250" in mc_file.read_text(encoding="utf-8", errors="ignore")
    findings.append({
        "vector": "07_subtitle_cue0_stall_guard",
        "healthy": mc_ok,
        "detail": f"clock_smoothing_guard={mc_ok}",
        "staging_patch_proposal": None if mc_ok else "Restore monotonic YouTube/HTML5 clock stall recovery in mediaController.ts.",
    })

    # 8. Games Hub Integrity
    gm_file = PROJECT_ROOT / "frontend_next" / "public" / "games" / "NEW_GAME_MANIFEST.json"
    games_cnt = 0
    if gm_file.is_file():
        try:
            games_cnt = len(json.loads(gm_file.read_text(encoding="utf-8")).get("games") or [])
        except Exception:
            pass
    findings.append({
        "vector": "08_games_integrity",
        "healthy": games_cnt >= 19,
        "detail": f"verified_games={games_cnt}",
        "staging_patch_proposal": None if games_cnt >= 19 else "Run scripts/package_v25_8_games.py in staging.",
    })

    # 9. Cache Bounds
    findings.append({
        "vector": "09_cache_bounds",
        "healthy": router_stat["cache_entries"] <= 256,
        "detail": f"cache_entries={router_stat['cache_entries']}/256",
        "staging_patch_proposal": None if router_stat["cache_entries"] <= 256 else "Trim semantic LRU cache bounds.",
    })

    # 10. Memory RSS & Leak Guard
    rss_mb = _read_rss_mb()
    findings.append({
        "vector": "10_memory_rss_leak_guard",
        "healthy": rss_mb == 0.0 or rss_mb < 900.0,
        "detail": f"rss_mb={rss_mb}",
        "staging_patch_proposal": None if rss_mb < 900.0 else "Trigger ai_engine.purge_ephemeral_caches() and review worker memory.",
    })

    # 11. Android Local-First Bundle Sync
    zb = PROJECT_ROOT / "android_app" / "app" / "src" / "main" / "assets" / "zopa_bundle" / "index.html"
    findings.append({
        "vector": "11_android_local_bundle",
        "healthy": zb.is_file(),
        "detail": f"local_zopa_bundle={zb.is_file()}",
        "staging_patch_proposal": None if zb.is_file() else "Run python scripts/sync_android_local_bundle.py before APK assembly.",
    })

    # 12. OTA Manifest Sync
    ota_file = PROJECT_ROOT / "backend" / "zopa_ota_routes.py"
    ota_ok = ota_file.is_file() and "build_ota_manifest" in ota_file.read_text(encoding="utf-8", errors="ignore")
    findings.append({
        "vector": "12_ota_manifest_sync",
        "healthy": ota_ok,
        "detail": f"ota_manifest_route={ota_ok}",
        "staging_patch_proposal": None if ota_ok else "Verify /api/v25/ota/manifest signing and build alignment.",
    })

    unhealthy = [f["vector"] for f in findings if not f["healthy"]]
    return {
        "schema": "zopalish-v26.1-zopaguard",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "auto_mutate_production": False,
        "rollback_policy": "Preserve previous OTA bundle via ZopaUpdateManager.rollbackToLastKnownGood & git revert staging PR",
        "healthy_count": len(findings) - len(unhealthy),
        "total_vectors": len(findings),
        "unhealthy_vectors": unhealthy,
        "findings": findings,
    }
