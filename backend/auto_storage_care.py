"""
Zopalish Automatic Storage Care (Backend)

Provides restart-safe, idempotent, bounded automatic storage maintenance:
  - Uses `asyncio.Lock` so concurrent startup/catch-up/admin runs never collide.
  - Cleans ONLY allowlisted disposable server `/tmp` artifacts:
      `zopalish_tmp_*`, `omni_tmp_*`, `zopa_conv_*`, `zopalish_conv_*`,
      and expired `.tmp`/`.part` conversion buffers inside those prefixes.
  - Triggered safely at startup (`run_startup_maintenance()`) and via
    low-frequency activity catch-up (`maybe_run_activity_catchup()`), requiring
    ZERO paid Render Cron jobs.
  - Includes a streaming SHA-256 duplicate & reference scanner across shared media
    that ALWAYS preserves any asset referenced by lessons, manifests, or exam attempts
    (dry-run by default).
  - Exports clean `router` with RBAC-protected (`require_admin_strict`) endpoints:
      GET  /api/admin/storage-care/status
      POST /api/admin/storage-care/policy
      POST /api/admin/storage-care/dry-run
      POST /api/admin/storage-care/run
"""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

try:
    from backend.admin_console_routes import _record_audit, require_admin_strict
    from backend.cloud_user_db import cloud_db
except ImportError:
    from admin_console_routes import _record_audit, require_admin_strict  # type: ignore
    from cloud_user_db import cloud_db  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_TMP_DIR = PROJECT_ROOT / ".cache" / "tmp"
CACHE_TTS_DIR = PROJECT_ROOT / ".cache" / "tts_cache"
CACHE_OCR_DIR = PROJECT_ROOT / ".cache" / "ocr_cache"
CACHE_UPLOADS_TMP_DIR = PROJECT_ROOT / ".cache" / "uploads_tmp"
CACHE_LOGS_DIR = PROJECT_ROOT / ".cache" / "logs"
LOGS_DIR = PROJECT_ROOT / "logs"
CACHE_QUARANTINE_DIR = PROJECT_ROOT / ".cache" / "quarantine"
CACHE_STAGING_DIR = PROJECT_ROOT / ".cache" / "staging"
CACHE_ZOPACRAWL_DIR = PROJECT_ROOT / ".cache" / "zopacrawl_tmp"
CACHE_ZOPACRAWL_DL_DIR = PROJECT_ROOT / ".cache" / "zopacrawl_downloads"
CACHE_FAILED_DL_DIR = PROJECT_ROOT / ".cache" / "failed_downloads"
ROLLBACK_STASH_DIR = PROJECT_ROOT / ".cache" / "storage_rollback"
TOMBSTONE_FALLBACK_PATH = PROJECT_ROOT / ".cache" / "storage_care_tombstones.json"
STATE_FALLBACK_PATH = PROJECT_ROOT / ".cache" / "storage_care_state.json"
POLICY_FALLBACK_PATH = PROJECT_ROOT / ".cache" / "storage_care_policy.json"

router = APIRouter(tags=["storage-care"])

_MAINTENANCE_LOCKS: dict[int, asyncio.Lock] = {}


def _get_maintenance_lock() -> asyncio.Lock:
    loop_id = id(asyncio.get_running_loop())
    lock = _MAINTENANCE_LOCKS.get(loop_id)
    if lock is None:
        lock = asyncio.Lock()
        _MAINTENANCE_LOCKS[loop_id] = lock
    return lock
_LAST_CATCHUP_MONOTONIC: float = 0.0

DISPOSABLE_TMP_PREFIXES: tuple[str, ...] = (
    "zopalish_tmp_",
    "omni_tmp_",
    "zopa_conv_",
    "zopalish_conv_",
    "zopacrawl_tmp_",
    "zopacrawl_dl_",
)

CONVERSION_BUFFER_SUFFIXES: tuple[str, ...] = (
    ".tmp",
    ".part",
    ".partial",
    ".wav.tmp",
    ".mp3.tmp",
    ".ogg.tmp",
    ".dl.tmp",
    ".failed",
)

STORAGE_CATEGORIES_9: tuple[dict[str, str], ...] = (
    {"id": "PERSISTENT_USER_DATA", "disposition": "PRESERVE", "scope": "users, auth, exams, placement, SRS, notes, Zopa"},
    {"id": "PENDING_SYNC_DATA", "disposition": "PRESERVE", "scope": "offline sync queues and pending writes"},
    {"id": "USER_SAVED_MEDIA", "disposition": "PRESERVE", "scope": "learner recordings and user-saved media"},
    {"id": "USER_OFFLINE_DOWNLOADS", "disposition": "PRESERVE", "scope": "learner-selected offline packs"},
    {"id": "SHARED_EDUCATIONAL_RESOURCES", "disposition": "PRESERVE", "scope": "verified curriculum media, IPA, dictionary"},
    {"id": "REBUILDABLE_CACHE", "disposition": "DISPOSABLE", "scope": "rebuildable image/audio/media cache"},
    {"id": "TEMPORARY_FILES", "disposition": "DISPOSABLE", "scope": "expired zopalish_tmp_*/omni_tmp_*/conversion buffers"},
    {"id": "OBSOLETE_BUILD_CACHE", "disposition": "DISPOSABLE", "scope": "superseded SW caches & obsolete build artifacts"},
    {"id": "RECOVERY_BACKUPS", "disposition": "PRESERVE", "scope": "data/backups and recovery snapshots"},
)

PROTECTED_ZONES: tuple[str, ...] = (
    "data/*.db (SQLite / CloudUserDB)",
    "data/backups/ & Zopalish_Cloud/",
    "uploads/ (learner media)",
    "web_portal/ & frontend_next/dist/",
    "docs/ manifests & active referenced media",
    ".cache/dev_jwt_secret.key & .env",
)

TIER_3_CLASSIFICATION: dict[str, dict[str, Any]] = {
    "PROTECTED": {
        "purgeable": False,
        "description": "Accounts, DBs, classrooms, scores, published assets, manifests, code, secrets",
    },
    "REGENERABLE": {
        "purgeable": True,
        "rules": {
            "tts_ocr_cache_ttl_days": 7,
            "temp_uploads_ttl_hours": 24,
            "zopacrawl_cache_ttl_hours": 12,
            "redacted_logs_ttl_days": 30,
        },
        "description": "Expired TTS/OCR cache >7d, ZopaCrawl temp cache >12h, processed temp uploads >24h, redacted old logs >30d",
    },
    "QUARANTINE": {
        "purgeable": True,
        "description": "Invalid, failed-download, or orphaned quarantine/staging artifacts isolated before removal",
    },
}

PROTECTED_EXTENSIONS: frozenset[str] = frozenset({
    ".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm", ".wal", ".shm",
    ".py", ".ts", ".tsx", ".js", ".jsx", ".kt", ".java", ".sql", ".key", ".env",
})

DEFAULT_POLICY: dict[str, Any] = {
    "auto_enabled": True,
    "temp_ttl_hours": 24,
    "media_lru_days": 14,
    "browser_cap_mb": 200,
    "android_cap_mb": 400,
    "catchup_interval_minutes": 360,
    "max_files_per_run": 500,
    "dedupe_dry_run_only": True,
}


class StorageCarePolicyPayload(BaseModel):
    auto_enabled: bool | None = None
    temp_ttl_hours: int | None = Field(default=None, ge=1, le=168)
    media_lru_days: int | None = Field(default=None, ge=7, le=30)
    browser_cap_mb: int | None = Field(default=None, ge=150, le=300)
    android_cap_mb: int | None = Field(default=None, ge=300, le=500)
    catchup_interval_minutes: int | None = Field(default=None, ge=30, le=1440)
    max_files_per_run: int | None = Field(default=None, ge=20, le=2000)
    dedupe_dry_run_only: bool | None = None


class StorageCareRunPayload(BaseModel):
    include_media_scan: bool = True
    temp_ttl_hours: int | None = Field(default=None, ge=0, le=168)
    extra_tmp_roots: list[str] = Field(default_factory=list)


def _clamp_int(val: Any, default: int, low: int, high: int) -> int:
    try:
        n = int(val)
    except Exception:
        n = default
    return max(low, min(high, n))


def _normalize_policy(raw: dict[str, Any] | None) -> dict[str, Any]:
    src = raw or {}
    return {
        "auto_enabled": bool(src.get("auto_enabled", DEFAULT_POLICY["auto_enabled"])),
        "temp_ttl_hours": _clamp_int(src.get("temp_ttl_hours"), 24, 1, 168),
        "media_lru_days": _clamp_int(src.get("media_lru_days"), 14, 7, 30),
        "browser_cap_mb": _clamp_int(src.get("browser_cap_mb"), 200, 150, 300),
        "android_cap_mb": _clamp_int(src.get("android_cap_mb"), 400, 300, 500),
        "catchup_interval_minutes": _clamp_int(src.get("catchup_interval_minutes"), 360, 30, 1440),
        "max_files_per_run": _clamp_int(src.get("max_files_per_run"), 500, 20, 2000),
        "dedupe_dry_run_only": bool(src.get("dedupe_dry_run_only", True)),
    }


async def _load_policy() -> dict[str, Any]:
    try:
        if cloud_db._initialized:
            stored = await cloud_db.get_system_setting("storage_care_policy", None)
            if isinstance(stored, dict):
                return _normalize_policy(stored)
    except Exception:
        pass
    if POLICY_FALLBACK_PATH.is_file():
        try:
            return _normalize_policy(json.loads(POLICY_FALLBACK_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return dict(DEFAULT_POLICY)


async def _save_policy(policy: dict[str, Any]) -> dict[str, Any]:
    clean = _normalize_policy(policy)
    try:
        if not cloud_db._initialized:
            await cloud_db.init()
        await cloud_db.set_system_setting("storage_care_policy", clean)
    except Exception:
        pass
    try:
        POLICY_FALLBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        POLICY_FALLBACK_PATH.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return clean


async def _load_state() -> dict[str, Any]:
    default_state: dict[str, Any] = {
        "last_run_at": None,
        "last_trigger": None,
        "last_deleted_count": 0,
        "last_freed_bytes": 0,
        "total_freed_bytes": 0,
        "runs_count": 0,
        "last_duplicate_scan": None,
    }
    try:
        if cloud_db._initialized:
            stored = await cloud_db.get_system_setting("storage_care_state", None)
            if isinstance(stored, dict):
                default_state.update(stored)
                return default_state
    except Exception:
        pass
    if STATE_FALLBACK_PATH.is_file():
        try:
            loaded = json.loads(STATE_FALLBACK_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                default_state.update(loaded)
        except Exception:
            pass
    return default_state


async def _save_state(state: dict[str, Any]) -> None:
    try:
        if cloud_db._initialized:
            await cloud_db.set_system_setting("storage_care_state", state)
    except Exception:
        pass
    try:
        STATE_FALLBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_FALLBACK_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _is_allowlisted_disposable_name(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low:
        return False
    return any(low.startswith(pref) for pref in DISPOSABLE_TMP_PREFIXES)


def _is_inside_protected_root(candidate: Path) -> bool:
    try:
        resolved = candidate.resolve()
    except Exception:
        return True
    protected_dirs = [
        PROJECT_ROOT / "data",
        PROJECT_ROOT / "Zopalish_Cloud",
        PROJECT_ROOT / "uploads",
        PROJECT_ROOT / "web_portal",
        PROJECT_ROOT / "frontend_next",
        PROJECT_ROOT / "android_app",
        PROJECT_ROOT / "backend",
        PROJECT_ROOT / "docs",
    ]
    for pdir in protected_dirs:
        try:
            p_res = pdir.resolve()
            if resolved == p_res or p_res in resolved.parents:
                return True
        except Exception:
            continue
    return False


def _resolve_safe_tmp_roots(extra_roots: list[str] | None = None) -> list[Path]:
    roots: list[Path] = []
    sys_tmp = Path(tempfile.gettempdir())
    for cand in [sys_tmp, CACHE_TMP_DIR]:
        if cand.exists() and cand.is_dir() and not _is_inside_protected_root(cand):
            roots.append(cand)
    for raw in extra_roots or []:
        p = Path(raw)
        try:
            resolved = p.resolve()
        except Exception:
            continue
        if not resolved.exists() or not resolved.is_dir():
            continue
        # Only allow extra tmp roots that are inside system temp or project .cache/tmp
        allowed_bases = [sys_tmp.resolve(), CACHE_TMP_DIR.resolve()]
        if any(resolved == base or base in resolved.parents for base in allowed_bases):
            if not _is_inside_protected_root(resolved):
                roots.append(resolved)
    # Deduplicate while preserving order
    uniq: list[Path] = []
    seen: set[str] = set()
    for r in roots:
        key = str(r.resolve())
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    return uniq


def _scan_disposable_tmp(
    ttl_hours: int = 24,
    max_files: int = 500,
    max_seconds: float = 2.5,
    extra_roots: list[str] | None = None,
) -> dict[str, Any]:
    now = time.time()
    ttl_sec = max(0, ttl_hours) * 3600.0
    deadline = time.monotonic() + max_seconds
    candidates: list[dict[str, Any]] = []
    skipped_recent = 0
    total_reclaimable = 0

    for root in _resolve_safe_tmp_roots(extra_roots):
        if time.monotonic() > deadline or len(candidates) >= max_files:
            break
        try:
            entries = list(root.iterdir())
        except Exception:
            continue
        for entry in entries:
            if time.monotonic() > deadline or len(candidates) >= max_files:
                break
            name = entry.name
            is_prefixed = _is_allowlisted_disposable_name(name)
            is_conv_buf = (
                is_prefixed
                or (root == CACHE_TMP_DIR and name.lower().endswith(CONVERSION_BUFFER_SUFFIXES))
            )
            if not is_conv_buf:
                continue
            if _is_inside_protected_root(entry):
                continue

            try:
                st = entry.stat()
            except Exception:
                continue

            age_sec = max(0.0, now - st.st_mtime)
            if age_sec < ttl_sec:
                skipped_recent += 1
                continue

            size_bytes = 0
            if entry.is_file():
                size_bytes = st.st_size
            elif entry.is_dir():
                try:
                    for sub in entry.rglob("*"):
                        if sub.is_file():
                            size_bytes += sub.stat().st_size
                except Exception:
                    pass

            candidates.append(
                {
                    "path": str(entry),
                    "name": name,
                    "is_dir": entry.is_dir(),
                    "size_bytes": size_bytes,
                    "age_hours": round(age_sec / 3600.0, 2),
                    "category": "TEMPORARY_FILES",
                    "disposition": "DISPOSABLE",
                }
            )
            total_reclaimable += size_bytes

    return {
        "candidates": candidates,
        "candidate_count": len(candidates),
        "skipped_within_ttl": skipped_recent,
        "bytes_reclaimable": total_reclaimable,
    }


def _collect_referenced_media_tokens() -> set[str]:
    """
    Collect filenames and relative paths referenced by educational manifests,
    lessons, and exam attempts so shared media scans NEVER mark them safe to prune.
    """
    refs: set[str] = set()
    manifest_files = (
        PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json",
        PROJECT_ROOT / "docs" / "EXAM_MEDIA_MANIFEST.json",
        PROJECT_ROOT / "docs" / "ASSET_QUALITY_MANIFEST.json",
        PROJECT_ROOT / "docs" / "EXAM_CONTENT_MANIFEST.json",
    )
    media_exts = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".mp3", ".ogg", ".wav", ".mp4", ".glb")
    token_rx = re.compile(r"[A-Za-z0-9_./\\-]{4,220}")

    def _harvest_tokens(blob: str) -> None:
        if not blob:
            return
        for tok in token_rx.findall(blob):
            low = tok.lower()
            if low.endswith(media_exts):
                norm = low.replace("\\", "/").lstrip("./")
                refs.add(norm)
                refs.add(Path(norm).name)

    for mf in manifest_files:
        if not mf.is_file():
            continue
        try:
            _harvest_tokens(mf.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue

    # Read-only scan of SQLite exam/lesson tables if present
    db_candidates = (
        PROJECT_ROOT / "data" / "omni_english.db",
        PROJECT_ROOT / "data" / "ultra_exam_bank.db",
    )
    for dbp in db_candidates:
        if not dbp.is_file():
            continue
        try:
            conn = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True, timeout=1.5)
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
            ]
            for tbl in tables[:12]:
                try:
                    rows = conn.execute(f"SELECT * FROM \"{tbl}\" LIMIT 300").fetchall()
                    for row in rows:
                        _harvest_tokens(" ".join(str(x) for x in row if x))
                except Exception:
                    continue
            conn.close()
        except Exception:
            continue

    return refs


def _sha256_file_streaming(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def scan_shared_media_duplicates(
    max_files: int = 1200,
    max_seconds: float = 3.0,
) -> dict[str, Any]:
    """
    Streaming SHA-256 duplicate & reference scanner across shared media.
    Always dry-run / read-only; referenced assets are strictly marked PRESERVE.
    """
    deadline = time.monotonic() + max_seconds
    refs = _collect_referenced_media_tokens()
    media_roots = [
        PROJECT_ROOT / "web_portal" / "assets",
        PROJECT_ROOT / "frontend_next" / "public" / "assets",
        PROJECT_ROOT / "data" / "media",
    ]

    by_size: dict[int, list[Path]] = {}
    scanned_files = 0
    total_bytes = 0

    for root in media_roots:
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if time.monotonic() > deadline or scanned_files >= max_files:
                break
            if not p.is_file():
                continue
            try:
                sz = p.stat().st_size
            except Exception:
                continue
            scanned_files += 1
            total_bytes += sz
            by_size.setdefault(sz, []).append(p)

    by_hash: dict[str, list[dict[str, Any]]] = {}
    hashed_files = 0
    for sz, paths in by_size.items():
        if len(paths) < 2 or sz == 0:
            continue
        for p in paths:
            if time.monotonic() > deadline:
                break
            try:
                digest = _sha256_file_streaming(p)
                hashed_files += 1
            except Exception:
                continue
            rel = str(p.relative_to(PROJECT_ROOT)).replace("\\", "/")
            is_ref = (p.name.lower() in refs) or (rel.lower() in refs)
            by_hash.setdefault(digest, []).append(
                {
                    "path": rel,
                    "size_bytes": sz,
                    "referenced": is_ref,
                    "disposition": "PRESERVE" if is_ref else "SHARED_DUPLICATE_CANDIDATE",
                }
            )

    duplicate_groups: list[dict[str, Any]] = []
    reclaimable_if_manual = 0
    preserved_referenced_groups = 0

    for digest, items in by_hash.items():
        if len(items) < 2:
            continue
        any_ref = any(it["referenced"] for it in items)
        if any_ref:
            preserved_referenced_groups += 1
        sz = items[0]["size_bytes"]
        if not any_ref:
            reclaimable_if_manual += sz * (len(items) - 1)
        duplicate_groups.append(
            {
                "sha256": digest,
                "count": len(items),
                "size_bytes_each": sz,
                "any_referenced": any_ref,
                "disposition": "PRESERVE" if any_ref else "DRY_RUN_REVIEW",
                "files": items,
            }
        )

    return {
        "dry_run_only": True,
        "scanned_files": scanned_files,
        "hashed_candidates": hashed_files,
        "total_scanned_bytes": total_bytes,
        "duplicate_groups_count": len(duplicate_groups),
        "preserved_referenced_groups": preserved_referenced_groups,
        "unreferenced_duplicate_bytes": reclaimable_if_manual,
        "duplicate_groups": duplicate_groups[:30],
    }


async def run_dry_run_scan(
    *,
    include_media_scan: bool = True,
    temp_ttl_hours: int | None = None,
    extra_tmp_roots: list[str] | None = None,
) -> dict[str, Any]:
    policy = await _load_policy()
    ttl = policy["temp_ttl_hours"] if temp_ttl_hours is None else temp_ttl_hours
    max_files = policy["max_files_per_run"]

    def _work() -> dict[str, Any]:
        tmp_scan = _scan_disposable_tmp(
            ttl_hours=ttl,
            max_files=max_files,
            extra_roots=extra_tmp_roots,
        )
        media_scan = (
            scan_shared_media_duplicates(max_files=1200)
            if include_media_scan
            else None
        )
        return {"tmp_scan": tmp_scan, "media_scan": media_scan}

    res = await asyncio.to_thread(_work)
    return {
        "ok": True,
        "dry_run": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy": policy,
        "tmp_cleanup_preview": res["tmp_scan"],
        "shared_media_duplicates": res["media_scan"],
        "protected_zones": list(PROTECTED_ZONES),
        "categories": list(STORAGE_CATEGORIES_9),
    }


async def run_safe_cleanup(
    *,
    trigger: str = "manual",
    temp_ttl_hours: int | None = None,
    extra_tmp_roots: list[str] | None = None,
    include_media_scan: bool = False,
) -> dict[str, Any]:
    global _LAST_CATCHUP_MONOTONIC
    if _get_maintenance_lock().locked() and trigger in ("startup", "activity_catchup"):
        return {
            "ok": True,
            "skipped": True,
            "reason": "maintenance_lock_busy",
            "trigger": trigger,
        }

    async with _get_maintenance_lock():
        policy = await _load_policy()
        ttl = policy["temp_ttl_hours"] if temp_ttl_hours is None else temp_ttl_hours
        max_files = policy["max_files_per_run"]

        def _delete_tmp() -> dict[str, Any]:
            scan = _scan_disposable_tmp(
                ttl_hours=ttl,
                max_files=max_files,
                extra_roots=extra_tmp_roots,
            )
            deleted: list[dict[str, Any]] = []
            freed_bytes = 0
            errors: list[str] = []
            for item in scan["candidates"]:
                p = Path(item["path"])
                if not _is_allowlisted_disposable_name(p.name):
                    continue
                if _is_inside_protected_root(p):
                    continue
                try:
                    if p.is_dir():
                        shutil.rmtree(p, ignore_errors=False)
                    elif p.is_file():
                        p.unlink(missing_ok=True)
                    deleted.append(
                        {
                            "name": item["name"],
                            "size_bytes": item["size_bytes"],
                            "category": "TEMPORARY_FILES",
                        }
                    )
                    freed_bytes += int(item["size_bytes"] or 0)
                except Exception as exc:
                    errors.append(f"{item['name']}: {exc}")

            media_scan = (
                scan_shared_media_duplicates(max_files=1200)
                if include_media_scan
                else None
            )
            return {
                "deleted": deleted,
                "deleted_count": len(deleted),
                "freed_bytes": freed_bytes,
                "skipped_within_ttl": scan["skipped_within_ttl"],
                "errors": errors,
                "media_scan": media_scan,
            }

        res = await asyncio.to_thread(_delete_tmp)
        now_iso = datetime.now(timezone.utc).isoformat()
        state = await _load_state()
        state["last_run_at"] = now_iso
        state["last_trigger"] = trigger
        state["last_deleted_count"] = res["deleted_count"]
        state["last_freed_bytes"] = res["freed_bytes"]
        state["total_freed_bytes"] = int(state.get("total_freed_bytes") or 0) + res["freed_bytes"]
        state["runs_count"] = int(state.get("runs_count") or 0) + 1
        if res["media_scan"] is not None:
            state["last_duplicate_scan"] = {
                "scanned_files": res["media_scan"]["scanned_files"],
                "duplicate_groups_count": res["media_scan"]["duplicate_groups_count"],
                "preserved_referenced_groups": res["media_scan"]["preserved_referenced_groups"],
                "unreferenced_duplicate_bytes": res["media_scan"]["unreferenced_duplicate_bytes"],
            }
        await _save_state(state)
        _LAST_CATCHUP_MONOTONIC = time.monotonic()

        return {
            "ok": True,
            "dry_run": False,
            "trigger": trigger,
            "executed_at": now_iso,
            "deleted_count": res["deleted_count"],
            "freed_bytes": res["freed_bytes"],
            "freed_mb": round(res["freed_bytes"] / (1024 * 1024), 4),
            "skipped_within_ttl": res["skipped_within_ttl"],
            "deleted_items": res["deleted"][:50],
            "errors": res["errors"],
            "shared_media_duplicates": res["media_scan"],
            "state": state,
        }


async def run_startup_maintenance() -> dict[str, Any]:
    """
    Safe entrypoint called by FastAPI startup lifespan (wired in server.py).
    Runs bounded `/tmp` cleanup if auto_enabled=True without blocking Render startup.
    """
    policy = await _load_policy()
    if not policy["auto_enabled"]:
        return {"ok": True, "skipped": True, "reason": "auto_enabled=false"}
    return await run_safe_cleanup(trigger="startup", include_media_scan=False)


async def maybe_run_activity_catchup() -> dict[str, Any] | None:
    """
    Low-frequency activity-triggered catch-up (NO paid Render Cron required).
    Only executes if `catchup_interval_minutes` has elapsed since last run.
    """
    policy = await _load_policy()
    if not policy["auto_enabled"]:
        return None
    interval_sec = policy["catchup_interval_minutes"] * 60.0
    if _LAST_CATCHUP_MONOTONIC > 0 and (time.monotonic() - _LAST_CATCHUP_MONOTONIC) < interval_sec:
        return None
    if _get_maintenance_lock().locked():
        return None
    return await run_safe_cleanup(trigger="activity_catchup", include_media_scan=False)


async def get_storage_care_status() -> dict[str, Any]:
    policy = await _load_policy()
    state = await _load_state()
    preview = await asyncio.to_thread(
        _scan_disposable_tmp,
        policy["temp_ttl_hours"],
        policy["max_files_per_run"],
    )
    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host_platform": os.environ.get("HOST_PLATFORM", "local").strip().lower() or "local",
        "scheduler_mode": "startup_and_low_frequency_catchup_no_paid_cron",
        "render_cron_required": False,
        "lock_active": _get_maintenance_lock().locked(),
        "policy": policy,
        "state": state,
        "tmp_preview": {
            "candidate_count": preview["candidate_count"],
            "bytes_reclaimable": preview["bytes_reclaimable"],
            "skipped_within_ttl": preview["skipped_within_ttl"],
            "sample_candidates": preview["candidates"][:20],
        },
        "categories": list(STORAGE_CATEGORIES_9),
        "protected_zones": list(PROTECTED_ZONES),
    }


@router.get("/api/admin/storage-care/status")
async def admin_storage_care_status(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    return await get_storage_care_status()


@router.post("/api/admin/storage-care/policy")
async def admin_storage_care_update_policy(
    payload: StorageCarePolicyPayload,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    cur = await _load_policy()
    patch = payload.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail="No storage care policy fields provided.")
    cur.update(patch)
    saved = await _save_policy(cur)
    audit = await _record_audit(
        str(admin["id"]),
        "system_settings",
        "storage_care_policy",
        "update_storage_care_policy",
        json.dumps(patch, ensure_ascii=False),
    )
    return {"ok": True, "policy": saved, "audit_id": audit.get("id")}


@router.post("/api/admin/storage-care/dry-run")
async def admin_storage_care_dry_run(
    payload: StorageCareRunPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    body = payload or StorageCareRunPayload()
    return await run_dry_run_scan(
        include_media_scan=body.include_media_scan,
        temp_ttl_hours=body.temp_ttl_hours,
        extra_tmp_roots=body.extra_tmp_roots,
    )


@router.post("/api/admin/storage-care/run")
async def admin_storage_care_run(
    payload: StorageCareRunPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or StorageCareRunPayload()
    res = await run_safe_cleanup(
        trigger="admin_manual",
        temp_ttl_hours=body.temp_ttl_hours,
        extra_tmp_roots=body.extra_tmp_roots,
        include_media_scan=body.include_media_scan,
    )
    audit = await _record_audit(
        str(admin["id"]),
        "storage_care",
        "tmp_cleanup",
        "run_safe_cleanup",
        f"deleted={res.get('deleted_count', 0)}, freed_bytes={res.get('freed_bytes', 0)}",
    )
    res["audit_id"] = audit.get("id")
    return res


# ---------------------------------------------------------------------------
# V24 Storage Care 2.0 (3-Tier Classification, Ref/Lock Guard, Tombstones)
# ---------------------------------------------------------------------------
_TOMBSTONE_SCHEMA_READY = False


def _read_rss_mb_v24() -> float:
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
            class _PMC(ctypes.Structure):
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

            pmc = _PMC()
            pmc.cb = ctypes.sizeof(_PMC)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 2)
        except Exception:
            pass
    return 0.0


def _capture_disk_and_rss_stats() -> dict[str, Any]:
    usage = shutil.disk_usage(str(PROJECT_ROOT))
    return {
        "rss_mb": _read_rss_mb_v24(),
        "disk_total_bytes": int(usage.total),
        "disk_used_bytes": int(usage.used),
        "disk_free_bytes": int(usage.free),
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }


def is_disk_low_for_ingestion(
    min_free_mb: int = 250,
    *,
    max_cache_mb: int | None = None,
) -> tuple[bool, dict[str, Any]]:
    """
    Check whether free disk space (or optional ZopaCrawl cache budget) is too low
    for new ingestion. ZopaCrawl pauses ingestion automatically when low=True.
    """
    threshold_mb = max(1, int(min_free_mb))
    usage = shutil.disk_usage(str(PROJECT_ROOT))
    free_mb = round(usage.free / (1024.0 * 1024.0), 2)
    total_mb = round(usage.total / (1024.0 * 1024.0), 2)
    used_mb = round(usage.used / (1024.0 * 1024.0), 2)
    rss_mb = _read_rss_mb_v24()

    cache_bytes = 0
    if max_cache_mb is not None and max_cache_mb > 0:
        for cdir in (CACHE_ZOPACRAWL_DIR, CACHE_ZOPACRAWL_DL_DIR, CACHE_FAILED_DL_DIR, CACHE_QUARANTINE_DIR):
            if cdir.is_dir():
                for p in cdir.rglob("*"):
                    if p.is_file():
                        try:
                            cache_bytes += p.stat().st_size
                        except OSError:
                            pass
    cache_mb = round(cache_bytes / (1024.0 * 1024.0), 2)
    cache_over_budget = bool(max_cache_mb is not None and max_cache_mb > 0 and cache_mb >= float(max_cache_mb))
    disk_low = free_mb < float(threshold_mb)
    is_low = disk_low or cache_over_budget
    reason = "low_disk_free" if disk_low else ("cache_budget_exceeded" if cache_over_budget else "ok")
    return is_low, {
        "low": is_low,
        "reason": reason,
        "free_mb": free_mb,
        "min_free_mb": threshold_mb,
        "total_mb": total_mb,
        "used_mb": used_mb,
        "cache_mb": cache_mb,
        "max_cache_mb": max_cache_mb,
        "rss_mb": rss_mb,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def check_disk_budget_for_ingestion(min_free_mb: int = 250) -> tuple[bool, dict[str, Any]]:
    """Alias for `is_disk_low_for_ingestion`."""
    return is_disk_low_for_ingestion(min_free_mb=min_free_mb)


def _has_active_lock_marker(path: Path) -> bool:
    name = path.name.lower()
    if name.endswith((".lock", ".lck")):
        return True
    for lock_cand in (
        Path(str(path) + ".lock"),
        Path(str(path) + ".lck"),
        path.parent / f".{path.name}.lock",
        path.parent / ".active.lock",
    ):
        if lock_cand.exists():
            return True
    return False


def classify_path_tier(path: Path) -> tuple[str, str]:
    """
    Classify a filesystem path strictly into PROTECTED | REGENERABLE | QUARANTINE.
    Any DB/code/manifest/account/published-asset/secret path ALWAYS resolves to PROTECTED.
    """
    try:
        resolved = path.resolve()
    except Exception:
        return "PROTECTED", "unresolvable_fail_safe"

    low_name = resolved.name.lower()
    if _is_inside_protected_root(resolved):
        return "PROTECTED", "protected_root"
    if low_name in (".env", "dev_jwt_secret.key") or any(low_name.endswith(ext) for ext in PROTECTED_EXTENSIONS):
        return "PROTECTED", "protected_extension_or_secret"
    if ".db" in low_name or ".sqlite" in low_name:
        return "PROTECTED", "database_file"

    for q_root, q_subcat in (
        (CACHE_QUARANTINE_DIR, "staging_or_quarantine_artifact"),
        (CACHE_STAGING_DIR, "staging_or_quarantine_artifact"),
        (CACHE_FAILED_DL_DIR, "failed_download"),
    ):
        try:
            qr = q_root.resolve()
            if resolved == qr or qr in resolved.parents:
                return "QUARANTINE", q_subcat
        except Exception:
            pass

    for r_root, subcat in (
        (CACHE_TTS_DIR, "tts_cache"),
        (CACHE_OCR_DIR, "ocr_cache"),
        (CACHE_UPLOADS_TMP_DIR, "temp_upload"),
        (CACHE_TMP_DIR, "temp_upload"),
        (CACHE_ZOPACRAWL_DIR, "zopacrawl_cache"),
        (CACHE_ZOPACRAWL_DL_DIR, "zopacrawl_cache"),
        (CACHE_LOGS_DIR, "old_log"),
        (LOGS_DIR, "old_log"),
    ):
        try:
            rr = r_root.resolve()
            if resolved == rr or rr in resolved.parents:
                return "REGENERABLE", subcat
        except Exception:
            pass

    if low_name.startswith(("zopacrawl_tmp_", "zopacrawl_dl_")):
        return "REGENERABLE", "zopacrawl_cache"
    if _is_allowlisted_disposable_name(resolved.name):
        return "REGENERABLE", "temp_upload"
    if low_name.endswith((".part", ".partial", ".corrupt", ".quarantine", ".failed", ".dl.tmp")):
        return "QUARANTINE", "failed_download_or_invalid_artifact"
    return "PROTECTED", "default_fail_safe_protected"


async def _ensure_tombstone_table() -> None:
    global _TOMBSTONE_SCHEMA_READY
    if _TOMBSTONE_SCHEMA_READY:
        return
    try:
        if not cloud_db._initialized:
            await cloud_db.init()
        ddl = """
        CREATE TABLE IF NOT EXISTS v24_storage_tombstones (
            tombstone_id TEXT PRIMARY KEY,
            path TEXT NOT NULL,
            tier TEXT NOT NULL,
            subcategory TEXT NOT NULL DEFAULT '',
            size_bytes INTEGER NOT NULL DEFAULT 0,
            sha256 TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            actor_id TEXT NOT NULL DEFAULT 'system',
            rollback_path TEXT NOT NULL DEFAULT '',
            restored INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
        await cloud_db.execute(ddl, ())
        _TOMBSTONE_SCHEMA_READY = True
    except Exception:
        pass


async def _record_tombstone_entry(entry: dict[str, Any]) -> None:
    await _ensure_tombstone_table()
    try:
        await cloud_db.execute(
            """
            INSERT INTO v24_storage_tombstones
            (tombstone_id, path, tier, subcategory, size_bytes, sha256, reason, actor_id, rollback_path, restored, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                entry["tombstone_id"],
                entry["path"],
                entry["tier"],
                entry.get("subcategory", ""),
                int(entry.get("size_bytes") or 0),
                entry.get("sha256", ""),
                entry.get("reason", ""),
                entry.get("actor_id", "system"),
                entry.get("rollback_path", ""),
                entry["created_at"],
            ),
        )
    except Exception:
        pass
    try:
        TOMBSTONE_FALLBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        existing: list[dict[str, Any]] = []
        if TOMBSTONE_FALLBACK_PATH.is_file():
            existing = json.loads(TOMBSTONE_FALLBACK_PATH.read_text(encoding="utf-8"))
        if not isinstance(existing, list):
            existing = []
        existing.append(entry)
        TOMBSTONE_FALLBACK_PATH.write_text(
            json.dumps(existing[-500:], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def _ttl_seconds_for_item(tier: str, subcat: str, overrides: dict[str, int] | None = None) -> float:
    ov = overrides or {}
    if tier == "QUARANTINE":
        hours = int(ov.get("quarantine_ttl_hours", 0))
        return max(0, hours) * 3600.0
    if subcat == "zopacrawl_cache":
        if "zopacrawl_ttl_hours" in ov:
            return max(0, int(ov["zopacrawl_ttl_hours"])) * 3600.0
        if "temp_ttl_hours" in ov:
            return max(0, int(ov["temp_ttl_hours"])) * 3600.0
        return 12 * 3600.0
    if subcat in ("tts_cache", "ocr_cache"):
        days = int(ov.get("cache_ttl_days", 7))
        return max(0, days) * 86400.0
    if subcat == "old_log":
        days = int(ov.get("log_ttl_days", 30))
        return max(0, days) * 86400.0
    hours = int(ov.get("temp_ttl_hours", 24))
    return max(0, hours) * 3600.0


def build_storage_inventory_sync(
    *,
    extra_roots: list[str] | None = None,
    ttl_overrides: dict[str, int] | None = None,
    max_items: int = 1500,
) -> dict[str, Any]:
    """
    Read-only dry-run inventory classifying project caches, temp uploads, quarantine staging,
    and protected roots into PROTECTED / REGENERABLE / QUARANTINE with ref-count & lock checks.
    """
    now = time.time()
    refs = _collect_referenced_media_tokens()
    stats_now = _capture_disk_and_rss_stats()

    tier_summary: dict[str, dict[str, Any]] = {
        "PROTECTED": {"count": 0, "bytes": 0, "purgeable": False, "sample": []},
        "REGENERABLE": {"count": 0, "eligible_count": 0, "bytes": 0, "eligible_bytes": 0, "purgeable": True, "sample": []},
        "QUARANTINE": {"count": 0, "eligible_count": 0, "bytes": 0, "eligible_bytes": 0, "purgeable": True, "sample": []},
    }
    candidates: list[dict[str, Any]] = []
    locked_items: list[dict[str, Any]] = []

    # Summarize protected roots cleanly without deleting anything
    protected_dirs = [
        PROJECT_ROOT / "data",
        PROJECT_ROOT / "uploads",
        PROJECT_ROOT / "web_portal" / "assets",
        PROJECT_ROOT / "frontend_next" / "public" / "assets",
        PROJECT_ROOT / "docs",
        PROJECT_ROOT / "backend",
    ]
    for pdir in protected_dirs:
        if not pdir.is_dir():
            continue
        p_bytes = 0
        p_count = 0
        for item in pdir.rglob("*"):
            if p_count >= 1500:
                break
            if item.is_file():
                try:
                    p_bytes += item.stat().st_size
                    p_count += 1
                except Exception:
                    continue
        tier_summary["PROTECTED"]["count"] += p_count
        tier_summary["PROTECTED"]["bytes"] += p_bytes
        tier_summary["PROTECTED"]["sample"].append(
            {
                "path": str(pdir.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "tier": "PROTECTED",
                "file_count": p_count,
                "size_bytes": p_bytes,
            }
        )

    # Scan regenerable & quarantine roots (prioritize transient temp/zopacrawl/failed-dl ahead of bulk TTS/OCR cache)
    scan_roots: list[Path] = [
        CACHE_ZOPACRAWL_DIR,
        CACHE_ZOPACRAWL_DL_DIR,
        CACHE_FAILED_DL_DIR,
        CACHE_UPLOADS_TMP_DIR,
        CACHE_TMP_DIR,
        CACHE_QUARANTINE_DIR,
        CACHE_STAGING_DIR,
        CACHE_TTS_DIR,
        CACHE_OCR_DIR,
        CACHE_LOGS_DIR,
        LOGS_DIR,
        Path(tempfile.gettempdir()),
    ]
    for er in extra_roots or []:
        ep = Path(er)
        if ep.exists() and ep.is_dir():
            scan_roots.append(ep)

    seen_paths: set[str] = set()
    sys_tmp_res = Path(tempfile.gettempdir()).resolve()
    scanned = 0

    for root in scan_roots:
        if not root.exists() or not root.is_dir() or scanned >= max_items:
            continue
        is_sys_tmp = root.resolve() == sys_tmp_res
        try:
            entries = list(root.iterdir()) if is_sys_tmp else list(root.rglob("*"))
        except Exception:
            continue

        for entry in entries:
            if scanned >= max_items:
                break
            if not entry.is_file():
                continue
            try:
                res_str = str(entry.resolve())
            except Exception:
                continue
            if res_str in seen_paths:
                continue
            seen_paths.add(res_str)

            # In shared system /tmp, ONLY inspect allowlisted prefixes
            if is_sys_tmp and not _is_allowlisted_disposable_name(entry.name):
                continue

            tier, subcat = classify_path_tier(entry)
            if tier == "PROTECTED":
                continue

            scanned += 1
            try:
                st = entry.stat()
            except Exception:
                continue

            sz = int(st.st_size)
            age_sec = max(0.0, now - st.st_mtime)
            ttl_sec = _ttl_seconds_for_item(tier, subcat, ttl_overrides)
            expired = age_sec >= ttl_sec
            is_locked = _has_active_lock_marker(entry)
            is_ref = entry.name.lower() in refs
            eligible = expired and (not is_locked) and (not is_ref)

            tier_summary[tier]["count"] += 1
            tier_summary[tier]["bytes"] += sz
            if eligible:
                tier_summary[tier]["eligible_count"] += 1
                tier_summary[tier]["eligible_bytes"] += sz

            rec = {
                "path": str(entry),
                "name": entry.name,
                "tier": tier,
                "subcategory": subcat,
                "size_bytes": sz,
                "age_hours": round(age_sec / 3600.0, 2),
                "expired": expired,
                "locked": is_locked,
                "referenced": is_ref,
                "eligible_for_cleanup": eligible,
            }
            if is_locked or is_ref:
                locked_items.append(rec)
            elif eligible:
                candidates.append(rec)
            if len(tier_summary[tier]["sample"]) < 20:
                tier_summary[tier]["sample"].append(rec)

    return {
        "ok": True,
        "dry_run": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "classification_spec": TIER_3_CLASSIFICATION,
        "tiers": tier_summary,
        "eligible_count": len(candidates),
        "eligible_bytes": sum(c["size_bytes"] for c in candidates),
        "locked_or_referenced_count": len(locked_items),
        "candidates": candidates[:200],
        "locked_items": locked_items[:50],
        "telemetry": stats_now,
    }


async def run_storage_care_v24_cleanup(
    *,
    dry_run: bool = False,
    include_tiers: list[str] | None = None,
    extra_roots: list[str] | None = None,
    ttl_overrides: dict[str, int] | None = None,
    actor_id: str = "admin",
    stage_rollback: bool = True,
) -> dict[str, Any]:
    """
    Execute Storage Care 2.0 bounded cleanup with strict PROTECTED guard, active-lock/ref checks,
    tombstone audit logging, rollback stash, real bytes_freed, and before/after RSS/disk stats.
    """
    allowed_tiers = {t.upper() for t in (include_tiers or ["REGENERABLE", "QUARANTINE"])}
    # Rollback guard: NEVER allow PROTECTED in cleanup tiers
    skipped_protected_requests = [t for t in allowed_tiers if t == "PROTECTED"]
    target_tiers = allowed_tiers.intersection({"REGENERABLE", "QUARANTINE"})

    before_stats = await asyncio.to_thread(_capture_disk_and_rss_stats)
    inv = await asyncio.to_thread(
        build_storage_inventory_sync,
        extra_roots=extra_roots,
        ttl_overrides=ttl_overrides,
    )

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "bytes_freed": 0,
            "would_free_bytes": inv["eligible_bytes"],
            "would_delete_count": inv["eligible_count"],
            "skipped_protected_tiers": skipped_protected_requests,
            "locked_or_referenced_count": inv["locked_or_referenced_count"],
            "before": before_stats,
            "after": before_stats,
            "inventory": inv,
        }

    async with _get_maintenance_lock():
        tombstones: list[dict[str, Any]] = []
        deleted_items: list[dict[str, Any]] = []
        skipped_items: list[dict[str, Any]] = []
        bytes_freed = 0
        errors: list[str] = []

        def _execute_deletes() -> None:
            nonlocal bytes_freed
            for cand in inv["candidates"]:
                p = Path(cand["path"])
                tier, subcat = classify_path_tier(p)
                if tier == "PROTECTED" or tier not in target_tiers:
                    skipped_items.append({"path": str(p), "reason": "protected_or_excluded_tier"})
                    continue
                if _has_active_lock_marker(p):
                    skipped_items.append({"path": str(p), "reason": "active_lock_detected"})
                    continue
                if not p.is_file():
                    continue
                try:
                    sz = p.stat().st_size
                    sha = _sha256_file_streaming(p) if sz <= 10 * 1024 * 1024 else ""
                    tid = f"tomb_{uuid.uuid4().hex[:12]}"
                    rollback_path = ""
                    if stage_rollback and tier == "QUARANTINE" and sz <= 5 * 1024 * 1024:
                        stash_dir = ROLLBACK_STASH_DIR / tid
                        stash_dir.mkdir(parents=True, exist_ok=True)
                        stash_file = stash_dir / p.name
                        shutil.copy2(p, stash_file)
                        rollback_path = str(stash_file)
                    p.unlink(missing_ok=True)
                    bytes_freed += int(sz)
                    tomb = {
                        "tombstone_id": tid,
                        "path": str(p),
                        "tier": tier,
                        "subcategory": subcat,
                        "size_bytes": int(sz),
                        "sha256": sha,
                        "reason": f"storage_care_2.0:{subcat}",
                        "actor_id": actor_id,
                        "rollback_path": rollback_path,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                    tombstones.append(tomb)
                    deleted_items.append({"path": str(p), "tier": tier, "size_bytes": int(sz), "tombstone_id": tid})
                except Exception as exc:
                    errors.append(f"{p.name}: {exc}")

        await asyncio.to_thread(_execute_deletes)
        for tomb in tombstones:
            await _record_tombstone_entry(tomb)

        after_stats = await asyncio.to_thread(_capture_disk_and_rss_stats)
        return {
            "ok": True,
            "dry_run": False,
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "deleted_count": len(deleted_items),
            "bytes_freed": bytes_freed,
            "freed_mb": round(bytes_freed / (1024 * 1024), 4),
            "skipped_protected_tiers": skipped_protected_requests,
            "skipped_count": len(skipped_items) + inv["locked_or_referenced_count"],
            "tombstones_recorded": len(tombstones),
            "tombstones": tombstones[:50],
            "deleted_items": deleted_items[:50],
            "errors": errors,
            "before": before_stats,
            "after": after_stats,
            "rss_before_mb": before_stats["rss_mb"],
            "rss_after_mb": after_stats["rss_mb"],
            "disk_free_before_bytes": before_stats["disk_free_bytes"],
            "disk_free_after_bytes": after_stats["disk_free_bytes"],
        }


async def rollback_storage_tombstone(tombstone_id: str) -> dict[str, Any]:
    """Restore a quarantined file from rollback stash using its tombstone_id."""
    await _ensure_tombstone_table()
    row = None
    try:
        row = await cloud_db.query_one(
            "SELECT * FROM v24_storage_tombstones WHERE tombstone_id = ?",
            (tombstone_id,),
        )
    except Exception:
        row = None
    if not row and TOMBSTONE_FALLBACK_PATH.is_file():
        try:
            items = json.loads(TOMBSTONE_FALLBACK_PATH.read_text(encoding="utf-8"))
            if isinstance(items, list):
                row = next((it for it in items if isinstance(it, dict) and it.get("tombstone_id") == tombstone_id), None)
        except Exception:
            row = None
    if not row:
        raise HTTPException(status_code=404, detail="Tombstone not found")
    stash = Path(str(row.get("rollback_path") or ""))
    dest = Path(str(row.get("path") or ""))
    if not stash.is_file():
        raise HTTPException(status_code=409, detail="No rollback stash file available for this tombstone")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(stash, dest)
    try:
        await cloud_db.execute(
            "UPDATE v24_storage_tombstones SET restored = 1 WHERE tombstone_id = ?",
            (tombstone_id,),
        )
    except Exception:
        pass
    return {"ok": True, "tombstone_id": tombstone_id, "restored_path": str(dest)}


class V24StorageCleanupPayload(BaseModel):
    dry_run: bool = False
    include_tiers: list[str] = Field(default_factory=lambda: ["REGENERABLE", "QUARANTINE"])
    extra_roots: list[str] = Field(default_factory=list)
    cache_ttl_days: int | None = Field(default=None, ge=0, le=90)
    temp_ttl_hours: int | None = Field(default=None, ge=0, le=168)
    log_ttl_days: int | None = Field(default=None, ge=0, le=365)
    stage_rollback: bool = True


class V24StorageRollbackPayload(BaseModel):
    tombstone_id: str = Field(..., min_length=4, max_length=64)


@router.get("/api/v24/storage/inventory")
async def v24_storage_inventory(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    return await asyncio.to_thread(build_storage_inventory_sync)


@router.post("/api/v24/storage/cleanup")
async def v24_storage_cleanup(
    payload: V24StorageCleanupPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or V24StorageCleanupPayload()
    overrides: dict[str, int] = {}
    if body.cache_ttl_days is not None:
        overrides["cache_ttl_days"] = body.cache_ttl_days
    if body.temp_ttl_hours is not None:
        overrides["temp_ttl_hours"] = body.temp_ttl_hours
    if body.log_ttl_days is not None:
        overrides["log_ttl_days"] = body.log_ttl_days

    res = await run_storage_care_v24_cleanup(
        dry_run=body.dry_run,
        include_tiers=body.include_tiers,
        extra_roots=body.extra_roots,
        ttl_overrides=overrides or None,
        actor_id=str(admin["id"]),
        stage_rollback=body.stage_rollback,
    )
    if not body.dry_run:
        audit = await _record_audit(
            str(admin["id"]),
            "storage_care_v24",
            "cleanup",
            "v24_storage_cleanup",
            f"deleted={res.get('deleted_count', 0)}, bytes_freed={res.get('bytes_freed', 0)}",
        )
        res["audit_id"] = audit.get("id")
    return res


@router.get("/api/v24/storage/ingestion-budget")
async def v24_storage_ingestion_budget(
    min_free_mb: int = 250,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    low, info = await asyncio.to_thread(is_disk_low_for_ingestion, min_free_mb)
    return {"ok": True, "pause_ingestion": low, **info}


@router.post("/api/v24/storage/rollback")
async def v24_storage_rollback(
    payload: V24StorageRollbackPayload,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    res = await rollback_storage_tombstone(payload.tombstone_id)
    await _record_audit(
        str(admin["id"]),
        "storage_care_v24",
        "rollback",
        "v24_storage_rollback",
        f"tombstone_id={payload.tombstone_id}",
    )
    return res
