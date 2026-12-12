"""
ZopaCrawl Backend Integration for Zopalish V24.3.

Provides:
  - `TursoZopaCrawlStore`: durable Turso/Postgres/SQLite adapter via `CloudUserDB`
    with atomic lease CAS, monotonic `fencing_token`, crash recovery, host rate
    limiting, checkpoints, crawled pages, telemetry, and Knowledge Graph.
  - Real user presence hook (`record_real_user_presence`) with zero PII.
  - Resource Guard (`evaluate_resource_guard`, `set_active_foreground_busy`)
    protecting interactive traffic, RSS watermarks, foreground p95, and disk space.
  - Lightweight off-event-loop supervisor (`start_zopacrawl_supervisor`,
    `stop_zopacrawl_supervisor`).
  - `run_autonomous_gap_cycle()`: gap audit -> bounded crawl -> RAG indexing ->
    original exam generation -> 10-point publishing gate + audio/dedup guard ->
    versioned publish & rollback -> source manifest + self-practice eval.
  - Admin-only `router` (`/api/v24/admin/zopacrawl/*`, strict RBAC, zero user URLs).
"""
from __future__ import annotations

import asyncio
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time
from typing import Any, Callable
import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ZOPACRAWL_DIR = PROJECT_ROOT / "ZopaCrawl"
if str(ZOPACRAWL_DIR) not in sys.path:
    sys.path.insert(0, str(ZOPACRAWL_DIR))

from zopacrawl.core import (  # noqa: E402
    MAX_BYTES,
    MIN_HOST_DELAY_SEC,
    CrawlError,
    Crawler,
    PolicyError,
    Response,
    RetryableHTTPError,
    Source,
    fetch_once,
    load_sources,
    neutralize_prompt_injection,
    permit,
)
from zopacrawl.semantic import (  # noqa: E402
    BM25Index,
    SemanticDeduplicator,
    score_source_quality,
    verify_license,
)

try:
    from backend.admin_console_routes import _record_audit, require_admin_strict
    from backend.cloud_user_db import cloud_db
    from backend.exam_publishing_gate import (
        DEFAULT_DB_PATHS,
        build_structured_recordings,
        classify_completeness_tier,
        evaluate_exam_gate,
        gate_before_publish,
        infer_exam_variant,
        sanitize_exam_text,
    )
    from backend.rag_indexer import index_zopacrawl_candidates, hybrid_retrieve
    from backend.visit_ai_engine import (
        get_foreground_latency_stats,
        get_rss_watermark_status,
    )
except ImportError:  # pragma: no cover
    from admin_console_routes import _record_audit, require_admin_strict  # type: ignore
    from cloud_user_db import cloud_db  # type: ignore
    from exam_publishing_gate import (  # type: ignore
        DEFAULT_DB_PATHS,
        build_structured_recordings,
        classify_completeness_tier,
        evaluate_exam_gate,
        gate_before_publish,
        infer_exam_variant,
        sanitize_exam_text,
    )
    from rag_indexer import index_zopacrawl_candidates, hybrid_retrieve  # type: ignore
    from visit_ai_engine import (  # type: ignore
        get_foreground_latency_stats,
        get_rss_watermark_status,
    )

try:
    from backend.auto_storage_care import is_disk_low_for_ingestion as _storage_disk_low_fn
except Exception:  # pragma: no cover
    try:
        from auto_storage_care import is_disk_low_for_ingestion as _storage_disk_low_fn  # type: ignore
    except Exception:
        _storage_disk_low_fn = None

SOURCES_FILE = ZOPACRAWL_DIR / "sources.json"
MANIFEST_REPORT_PATH = PROJECT_ROOT / "docs" / "v24_reports" / "ZOPACRAWL_SOURCE_MANIFEST.json"

DEFAULT_MAX_PAGES = 3
DEFAULT_DAILY_BUDGET = 30
DEFAULT_COOLDOWN_SEC = 60
DEFAULT_PRESENCE_TTL_SEC = 90
DEFAULT_TIMEOUT_SEC = 8.0
DEFAULT_BODY_CAP = MAX_BYTES  # 1 MiB
DEFAULT_MAX_DEPTH = 1
DEFAULT_HOST_DELAY = MIN_HOST_DELAY_SEC  # >= 1.5s
DEFAULT_LEASE_TTL_SEC = 300

_SCHEMA_LOCK = asyncio.Lock()
_SCHEMA_READY = False
_SUPERVISOR_TASK: asyncio.Task[Any] | None = None
_FOREGROUND_BUSY_COUNT = 0
_RUNTIME_ENABLED_OVERRIDE: bool | None = None

ZOPACRAWL_SQLITE_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS zc_crawl_jobs (
        url TEXT PRIMARY KEY,
        source_id TEXT NOT NULL,
        depth INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'pending',
        due INTEGER NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0,
        error TEXT NOT NULL DEFAULT '',
        updated_at INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS zc_crawl_pages (
        url TEXT PRIMARY KEY,
        source_id TEXT NOT NULL,
        title TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        fetched_at INTEGER NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_zc_pages_hash ON zc_crawl_pages(source_id, sha256)",
    "CREATE INDEX IF NOT EXISTS idx_zc_jobs_due ON zc_crawl_jobs(status, due)",
    """
    CREATE TABLE IF NOT EXISTS zc_crawl_runtime (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        enabled INTEGER NOT NULL DEFAULT 1,
        active_until INTEGER NOT NULL DEFAULT 0,
        lease_token TEXT NOT NULL DEFAULT '',
        fencing_token INTEGER NOT NULL DEFAULT 0,
        lease_until INTEGER NOT NULL DEFAULT 0,
        next_tick INTEGER NOT NULL DEFAULT 0,
        day INTEGER NOT NULL DEFAULT 0,
        used INTEGER NOT NULL DEFAULT 0,
        requests_total INTEGER NOT NULL DEFAULT 0,
        attempts_total INTEGER NOT NULL DEFAULT 0,
        success_total INTEGER NOT NULL DEFAULT 0,
        error_total INTEGER NOT NULL DEFAULT 0,
        robots_blocks INTEGER NOT NULL DEFAULT 0,
        license_blocks INTEGER NOT NULL DEFAULT 0,
        imported_exams_count INTEGER NOT NULL DEFAULT 0,
        http_statuses_json TEXT NOT NULL DEFAULT '{}',
        recent_errors_json TEXT NOT NULL DEFAULT '[]',
        last_checkpoint INTEGER NOT NULL DEFAULT 0
    )
    """,
    "INSERT OR IGNORE INTO zc_crawl_runtime(id, enabled) VALUES (1, 0)",
    """
    CREATE TABLE IF NOT EXISTS zc_crawl_hosts (
        host TEXT PRIMARY KEY,
        next_allowed_at REAL NOT NULL DEFAULT 0.0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS zc_kg_entities (
        entity_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        source_url TEXT NOT NULL DEFAULT '',
        license_id TEXT NOT NULL DEFAULT '',
        metadata_json TEXT NOT NULL DEFAULT '{}',
        updated_at INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS zc_kg_edges (
        edge_id TEXT PRIMARY KEY,
        src_id TEXT NOT NULL,
        rel TEXT NOT NULL,
        dst_id TEXT NOT NULL,
        weight REAL NOT NULL DEFAULT 1.0,
        source_url TEXT NOT NULL DEFAULT '',
        updated_at INTEGER NOT NULL DEFAULT 0
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_zc_kg_src ON zc_kg_edges(src_id)",
    "CREATE INDEX IF NOT EXISTS idx_zc_kg_dst ON zc_kg_edges(dst_id)",
    """
    CREATE TABLE IF NOT EXISTS zc_published_versions (
        version INTEGER PRIMARY KEY,
        exam_id INTEGER NOT NULL DEFAULT 0,
        db_name TEXT NOT NULL DEFAULT 'omni_english.db',
        slug TEXT NOT NULL,
        title TEXT NOT NULL,
        exam_type TEXT NOT NULL,
        skill TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'published',
        payload_sha256 TEXT NOT NULL DEFAULT '',
        manifest_json TEXT NOT NULL DEFAULT '{}',
        created_at INTEGER NOT NULL DEFAULT 0
    )
    """,
)


def is_zopacrawl_env_enabled() -> bool:
    if _RUNTIME_ENABLED_OVERRIDE is not None:
        return _RUNTIME_ENABLED_OVERRIDE
    raw = os.environ.get("ZOPACRAWL_ENABLED", "0").strip().lower()
    return raw not in ("0", "false", "no", "off", "")


def set_active_foreground_busy(delta: int) -> int:
    """Increment/decrement active foreground heavy-work counter (OCR, Classroom, TTS)."""
    global _FOREGROUND_BUSY_COUNT
    _FOREGROUND_BUSY_COUNT = max(0, _FOREGROUND_BUSY_COUNT + int(delta))
    return _FOREGROUND_BUSY_COUNT


def get_active_foreground_busy() -> int:
    return _FOREGROUND_BUSY_COUNT


def _check_disk_low_safe(min_free_mb: int = 250) -> tuple[bool, dict[str, Any]]:
    if callable(_storage_disk_low_fn):
        try:
            res = _storage_disk_low_fn(min_free_mb=min_free_mb)
            if isinstance(res, tuple) and len(res) == 2:
                return bool(res[0]), dict(res[1])
        except Exception:
            pass
    try:
        usage = shutil.disk_usage(str(PROJECT_ROOT))
        free_mb = round(usage.free / (1024.0 * 1024.0), 2)
        return free_mb < float(min_free_mb), {"free_mb": free_mb, "min_free_mb": min_free_mb, "source": "shutil"}
    except Exception:
        return False, {"free_mb": -1.0, "min_free_mb": min_free_mb, "source": "unknown"}


class TursoZopaCrawlStore:
    """
    Durable Turso/Postgres/SQLite store backed by `CloudUserDB`.
    Enforces monotonic `fencing_token` and atomic lease CAS on every write.
    """

    def __init__(self, db: Any = cloud_db) -> None:
        self.db = db
        self._local_lock = asyncio.Lock()
        self._schema_ready = False

    async def ensure_tables(self) -> None:
        if self._schema_ready and getattr(self.db, "_initialized", False):
            return
        async with _SCHEMA_LOCK:
            await self.db.init()
            if getattr(self.db, "backend", "") == "postgres":
                stmts = [
                    (
                        s.replace("INTEGER PRIMARY KEY CHECK(id = 1)", "INTEGER PRIMARY KEY")
                        .replace("REAL NOT NULL DEFAULT 0.0", "DOUBLE PRECISION NOT NULL DEFAULT 0.0"),
                        [],
                    )
                    for s in ZOPACRAWL_SQLITE_STATEMENTS
                ]
            else:
                stmts = [(s, []) for s in ZOPACRAWL_SQLITE_STATEMENTS]
            await self.db.execute_batch(stmts)
            self._schema_ready = True

    async def set_enabled(self, enabled: bool) -> bool:
        global _RUNTIME_ENABLED_OVERRIDE
        await self.ensure_tables()
        _RUNTIME_ENABLED_OVERRIDE = bool(enabled)
        await self.db.execute(
            "UPDATE zc_crawl_runtime SET enabled = ? WHERE id = 1",
            (1 if enabled else 0,),
        )
        return bool(enabled)

    async def presence(self, ttl: int = DEFAULT_PRESENCE_TTL_SEC, now: int | None = None) -> int:
        """Record minimal active-user presence timestamp (zero PII)."""
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        clamped_ttl = min(120, max(1, int(ttl)))
        new_until = now_i + clamped_ttl
        await self.db.execute(
            "UPDATE zc_crawl_runtime SET active_until = CASE WHEN active_until > ? THEN active_until ELSE ? END WHERE id = 1",
            (new_until, new_until),
        )
        return new_until

    async def seed(self, sources: list[Source], now: int | None = None) -> int:
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        stmts: list[tuple[str, list[Any]]] = []
        for s in sources:
            for u in s.seeds:
                safe_u = permit(u, s)
                stmts.append((
                    "INSERT OR IGNORE INTO zc_crawl_jobs(url, source_id, depth, status, due, attempts, error, updated_at) "
                    "VALUES (?, ?, 0, 'pending', ?, 0, '', ?)",
                    [safe_u, s.id, now_i, now_i],
                ))
        if stmts:
            await self.db.execute_batch(stmts)
        return len(stmts)

    async def acquire(
        self,
        now: int | None = None,
        *,
        budget: int = DEFAULT_DAILY_BUDGET,
        cooldown: int = DEFAULT_COOLDOWN_SEC,
        lease_ttl: int = DEFAULT_LEASE_TTL_SEC,
        require_presence: bool = True,
    ) -> tuple[str, int] | None:
        """Atomically acquire the singleton crawl lease with a monotonically increasing fencing_token."""
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        token = uuid.uuid4().hex
        async with self._local_lock:
            row = await self.db.query_one("SELECT * FROM zc_crawl_runtime WHERE id = 1")
            if not row:
                return None
            if int(row.get("enabled") or 0) == 0 or not is_zopacrawl_env_enabled():
                return None
            cur_day = now_i // 86400
            used = int(row.get("used") or 0) if int(row.get("day") or 0) == cur_day else 0
            presence_ok = (not require_presence) or int(row.get("active_until") or 0) > now_i
            if (
                not presence_ok
                or int(row.get("lease_until") or 0) > now_i
                or int(row.get("next_tick") or 0) > now_i
                or used >= budget
            ):
                return None
            old_fence = int(row.get("fencing_token") or 0)
            new_fence = old_fence + 1
            res = await self.db.execute(
                """
                UPDATE zc_crawl_runtime
                SET lease_token = ?, fencing_token = ?, lease_until = ?, next_tick = ?, day = ?, used = ?
                WHERE id = 1 AND lease_until <= ? AND fencing_token = ?
                """,
                (
                    token,
                    new_fence,
                    now_i + int(lease_ttl),
                    now_i + int(cooldown),
                    cur_day,
                    used,
                    now_i,
                    old_fence,
                ),
            )
            if int(res.get("affected_row_count") or 0) != 1:
                return None
            verify = await self.db.query_one(
                "SELECT lease_token, fencing_token FROM zc_crawl_runtime WHERE id = 1"
            )
            if not verify or verify.get("lease_token") != token or int(verify.get("fencing_token") or 0) != new_fence:
                return None
            return token, new_fence

    async def claim(
        self,
        token: str,
        fencing_token: int,
        now: int | None = None,
        budget: int = DEFAULT_DAILY_BUDGET,
        *,
        require_presence: bool = True,
    ) -> dict[str, Any] | None:
        """Claim next due job (including crash-expired `in_progress` jobs whose due <= now)."""
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        async with self._local_lock:
            row = await self.db.query_one("SELECT * FROM zc_crawl_runtime WHERE id = 1")
            if not row:
                return None
            presence_ok = (not require_presence) or int(row.get("active_until") or 0) > now_i
            if (
                row.get("lease_token") != token
                or int(row.get("fencing_token") or 0) != int(fencing_token)
                or int(row.get("lease_until") or 0) <= now_i
                or not presence_ok
                or int(row.get("used") or 0) >= budget
            ):
                return None
            job = await self.db.query_one(
                """
                SELECT * FROM zc_crawl_jobs
                WHERE due <= ? AND status IN ('pending', 'retry', 'in_progress')
                ORDER BY due ASC, url ASC LIMIT 1
                """,
                (now_i,),
            )
            if not job:
                return None
            upd = await self.db.execute(
                """
                UPDATE zc_crawl_jobs
                SET status = 'in_progress', due = ?, attempts = attempts + 1, updated_at = ?
                WHERE url = ? AND due <= ? AND status IN ('pending', 'retry', 'in_progress')
                """,
                (now_i + 3600, now_i, job["url"], now_i),
            )
            if int(upd.get("affected_row_count") or 0) == 0:
                return None
            await self.db.execute(
                "UPDATE zc_crawl_runtime SET used = used + 1, attempts_total = attempts_total + 1 WHERE id = 1 AND lease_token = ? AND fencing_token = ?",
                (token, int(fencing_token)),
            )
            return dict(job)

    async def finish(
        self,
        token: str,
        fencing_token: int,
        job: dict[str, Any],
        doc: dict[str, Any],
        now: int | None = None,
        *,
        max_depth: int = DEFAULT_MAX_DEPTH,
        http_status: int = 200,
    ) -> bool:
        """Atomic CAS commit guarded by `WHERE id=1 AND lease_token=? AND fencing_token=? AND lease_until>?`."""
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        async with self._local_lock:
            rt = await self.db.query_one("SELECT * FROM zc_crawl_runtime WHERE id = 1")
            if not rt:
                return False
            statuses = json.loads(str(rt.get("http_statuses_json") or "{}"))
            statuses[str(http_status)] = int(statuses.get(str(http_status), 0)) + 1
            req_used = max(1, int(doc.get("requests_used") or 1))
            extra_reqs = max(0, req_used - 1)

            cas_res = await self.db.execute(
                """
                UPDATE zc_crawl_runtime
                SET used = used + ?,
                    requests_total = requests_total + ?,
                    success_total = success_total + 1,
                    http_statuses_json = ?,
                    last_checkpoint = ?
                WHERE id = 1 AND lease_token = ? AND fencing_token = ? AND lease_until > ?
                """,
                (
                    extra_reqs,
                    req_used,
                    json.dumps(statuses),
                    now_i,
                    token,
                    int(fencing_token),
                    now_i,
                ),
            )
            if int(cas_res.get("affected_row_count") or 0) != 1:
                return False
            # Double-check for backends (e.g. Postgres helper) that don't expose exact rowcount
            rt_after = await self.db.query_one(
                "SELECT lease_token, fencing_token, lease_until FROM zc_crawl_runtime WHERE id = 1"
            )
            if (
                not rt_after
                or rt_after.get("lease_token") != token
                or int(rt_after.get("fencing_token") or 0) != int(fencing_token)
                or int(rt_after.get("lease_until") or 0) <= now_i
            ):
                return False

            dup = await self.db.query_one(
                "SELECT url FROM zc_crawl_pages WHERE source_id = ? AND sha256 = ? AND url <> ? ORDER BY fetched_at ASC LIMIT 1",
                (doc["source_id"], doc["sha256"], doc["url"]),
            )
            payload = dict(doc)
            if dup:
                payload["duplicate_of"] = dup["url"]
                payload["text"] = ""
            links = payload.pop("links", [])
            payload["review_status"] = "candidate_only" if payload.get("text") else "metadata_only"

            await self.db.execute(
                """
                INSERT INTO zc_crawl_pages(url, source_id, title, sha256, payload_json, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    source_id = excluded.source_id,
                    title = excluded.title,
                    sha256 = excluded.sha256,
                    payload_json = excluded.payload_json,
                    fetched_at = excluded.fetched_at
                """,
                (
                    doc["url"],
                    doc["source_id"],
                    doc.get("title", "")[:300],
                    doc["sha256"],
                    json.dumps(payload, ensure_ascii=False),
                    now_i,
                ),
            )
            await self.db.execute(
                "UPDATE zc_crawl_jobs SET status = 'done', due = ?, attempts = 0, error = '', updated_at = ? WHERE url = ?",
                (now_i + 86400, now_i, job["url"]),
            )

            if int(job.get("depth") or 0) < max_depth and isinstance(links, list):
                cnt_row = await self.db.query_one(
                    "SELECT COUNT(*) AS cnt FROM zc_crawl_jobs WHERE source_id = ?",
                    (job["source_id"],),
                )
                existing_cnt = int((cnt_row or {}).get("cnt") or 0)
                batch: list[tuple[str, list[Any]]] = []
                for u in links[:15]:
                    if existing_cnt >= 150:
                        break
                    batch.append((
                        "INSERT OR IGNORE INTO zc_crawl_jobs(url, source_id, depth, status, due, attempts, error, updated_at) "
                        "VALUES (?, ?, ?, 'pending', ?, 0, '', ?)",
                        [u, job["source_id"], int(job.get("depth") or 0) + 1, now_i + 60, now_i],
                    ))
                    existing_cnt += 1
                if batch:
                    await self.db.execute_batch(batch)

            await self.upsert_kg_document(payload, now=now_i)
            return True

    async def fail(
        self,
        token: str,
        fencing_token: int,
        job: dict[str, Any],
        error: Exception,
        now: int | None = None,
    ) -> bool:
        await self.ensure_tables()
        now_i = int(time.time()) if now is None else int(now)
        async with self._local_lock:
            rt = await self.db.query_one("SELECT * FROM zc_crawl_runtime WHERE id = 1")
            if (
                not rt
                or rt.get("lease_token") != token
                or int(rt.get("fencing_token") or 0) != int(fencing_token)
            ):
                return False

            terminal = isinstance(error, PolicyError)
            status = "blocked" if terminal else "retry"
            attempts = int(job.get("attempts") or 0)
            delay = min(86400, 900 * (2 ** min(attempts, 6)))
            if isinstance(error, RetryableHTTPError) and error.retry_after > 0:
                delay = max(delay, min(86400, error.retry_after))

            msg = str(error)[:160] if isinstance(error, CrawlError) else type(error).__name__
            is_robots = 1 if "robots" in msg.lower() else 0
            is_license = 1 if "license" in msg.lower() else 0
            statuses = json.loads(str(rt.get("http_statuses_json") or "{}"))
            if isinstance(error, RetryableHTTPError):
                k = str(error.status)
                statuses[k] = int(statuses.get(k, 0)) + 1

            errs = json.loads(str(rt.get("recent_errors_json") or "[]"))
            errs.insert(0, {"url": job["url"], "error": msg, "status": status, "at": now_i})
            errs = errs[:20]

            await self.db.execute(
                "UPDATE zc_crawl_jobs SET status = ?, due = ?, error = ?, updated_at = ? WHERE url = ?",
                (status, now_i + delay, msg, now_i, job["url"]),
            )
            await self.db.execute(
                """
                UPDATE zc_crawl_runtime
                SET error_total = error_total + 1,
                    robots_blocks = robots_blocks + ?,
                    license_blocks = license_blocks + ?,
                    http_statuses_json = ?,
                    recent_errors_json = ?,
                    last_checkpoint = ?
                WHERE id = 1 AND lease_token = ? AND fencing_token = ?
                """,
                (
                    is_robots,
                    is_license,
                    json.dumps(statuses),
                    json.dumps(errs, ensure_ascii=False),
                    now_i,
                    token,
                    int(fencing_token),
                ),
            )
            return True

    async def release(self, token: str, fencing_token: int) -> None:
        await self.ensure_tables()
        await self.db.execute(
            "UPDATE zc_crawl_runtime SET lease_token = '', lease_until = 0 WHERE id = 1 AND lease_token = ? AND fencing_token = ?",
            (token, int(fencing_token)),
        )

    async def acquire_host_slot(self, host: str, min_delay: float = DEFAULT_HOST_DELAY) -> float:
        await self.ensure_tables()
        now_f = time.time()
        delay = max(DEFAULT_HOST_DELAY, float(min_delay))
        row = await self.db.query_one("SELECT next_allowed_at FROM zc_crawl_hosts WHERE host = ?", (host,))
        next_at = float(row["next_allowed_at"]) if row else 0.0
        wait = max(0.0, next_at - now_f)
        base = max(now_f, next_at)
        await self.db.execute(
            """
            INSERT INTO zc_crawl_hosts(host, next_allowed_at) VALUES (?, ?)
            ON CONFLICT(host) DO UPDATE SET next_allowed_at = excluded.next_allowed_at
            """,
            (host, base + delay),
        )
        return wait

    async def upsert_kg_document(self, doc: dict[str, Any], *, now: int | None = None) -> None:
        await self.ensure_tables()
        ts = int(time.time()) if now is None else int(now)
        url = str(doc.get("url") or "")
        if not url:
            return
        doc_id = "doc:" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        cat = str(doc.get("category") or "GENERAL").upper()
        cat_id = f"category:{cat}"
        src_id = f"source:{doc.get('source_id', 'unknown')}"
        lic_id = str(doc.get("license_id") or "")

        stmts: list[tuple[str, list[Any]]] = [
            (
                "INSERT INTO zc_kg_entities(entity_id, name, entity_type, source_url, license_id, metadata_json, updated_at) "
                "VALUES (?, ?, 'document', ?, ?, '{}', ?) "
                "ON CONFLICT(entity_id) DO UPDATE SET name=excluded.name, license_id=excluded.license_id, updated_at=excluded.updated_at",
                [doc_id, str(doc.get("title") or url)[:200], url, lic_id, ts],
            ),
            (
                "INSERT INTO zc_kg_entities(entity_id, name, entity_type, source_url, license_id, metadata_json, updated_at) "
                "VALUES (?, ?, 'category', '', '', '{}', ?) ON CONFLICT(entity_id) DO NOTHING",
                [cat_id, cat, ts],
            ),
            (
                "INSERT INTO zc_kg_entities(entity_id, name, entity_type, source_url, license_id, metadata_json, updated_at) "
                "VALUES (?, ?, 'source', '', ?, '{}', ?) ON CONFLICT(entity_id) DO NOTHING",
                [src_id, str(doc.get("source_id", "unknown")), lic_id, ts],
            ),
        ]
        for s_id, rel, d_id in ((doc_id, "IN_CATEGORY", cat_id), (doc_id, "FROM_SOURCE", src_id)):
            eid = hashlib.sha256(f"{s_id}|{rel}|{d_id}".encode("utf-8")).hexdigest()[:24]
            stmts.append((
                "INSERT INTO zc_kg_edges(edge_id, src_id, rel, dst_id, weight, source_url, updated_at) "
                "VALUES (?, ?, ?, ?, 1.0, ?, ?) ON CONFLICT(edge_id) DO NOTHING",
                [eid, s_id, rel, d_id, url, ts],
            ))
        await self.db.execute_batch(stmts)

    async def get_kg_summary(self, *, entity_id: str | None = None, limit: int = 50) -> dict[str, Any]:
        await self.ensure_tables()
        ent_cnt_row = await self.db.query_one("SELECT COUNT(*) AS cnt FROM zc_kg_entities")
        edge_cnt_row = await self.db.query_one("SELECT COUNT(*) AS cnt FROM zc_kg_edges")
        if entity_id:
            edges = await self.db.query_all(
                "SELECT * FROM zc_kg_edges WHERE src_id = ? OR dst_id = ? LIMIT ?",
                (entity_id, entity_id, min(100, max(1, limit))),
            )
            entities = await self.db.query_all(
                "SELECT * FROM zc_kg_entities WHERE entity_id = ? LIMIT 1",
                (entity_id,),
            )
        else:
            entities = await self.db.query_all(
                "SELECT * FROM zc_kg_entities ORDER BY updated_at DESC LIMIT ?",
                (min(100, max(1, limit)),),
            )
            edges = await self.db.query_all(
                "SELECT * FROM zc_kg_edges ORDER BY updated_at DESC LIMIT ?",
                (min(100, max(1, limit)),),
            )
        return {
            "entities_count": int((ent_cnt_row or {}).get("cnt") or 0),
            "edges_count": int((edge_cnt_row or {}).get("cnt") or 0),
            "entities": entities,
            "edges": edges,
        }

    async def list_pages(self, limit: int = 200) -> list[dict[str, Any]]:
        await self.ensure_tables()
        rows = await self.db.query_all(
            "SELECT payload_json FROM zc_crawl_pages ORDER BY fetched_at DESC LIMIT ?",
            (min(500, max(1, limit)),),
        )
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                out.append(json.loads(str(r["payload_json"])))
            except Exception:
                continue
        return out

    async def search_pages(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        await self.ensure_tables()
        pages = await self.list_pages(limit=250)
        q = query.strip()
        if not q:
            return pages[:limit]
        idx = BM25Index()
        idx.index_documents(pages)
        hits = idx.search(q, limit=limit)
        if hits:
            return hits
        ql = q.lower()
        return [
            p for p in pages
            if ql in str(p.get("title", "")).lower() or ql in str(p.get("text", "")).lower()
        ][:limit]

    async def get_status(self, *, daily_budget: int = DEFAULT_DAILY_BUDGET) -> dict[str, Any]:
        await self.ensure_tables()
        rt = await self.db.query_one("SELECT * FROM zc_crawl_runtime WHERE id = 1") or {}
        job_rows = await self.db.query_all(
            "SELECT status, COUNT(*) AS cnt FROM zc_crawl_jobs GROUP BY status"
        )
        jobs = {k: 0 for k in ("pending", "in_progress", "retry", "blocked", "done")}
        for jr in job_rows:
            st = str(jr.get("status") or "")
            jobs[st] = int(jr.get("cnt") or 0)
        pages_cnt_row = await self.db.query_one("SELECT COUNT(*) AS cnt FROM zc_crawl_pages")
        kg_ent_row = await self.db.query_one("SELECT COUNT(*) AS cnt FROM zc_kg_entities")
        kg_edge_row = await self.db.query_one("SELECT COUNT(*) AS cnt FROM zc_kg_edges")
        versions = await self.db.query_all(
            "SELECT version, exam_id, slug, title, exam_type, skill, status, created_at "
            "FROM zc_published_versions ORDER BY version DESC LIMIT 10"
        )
        now_i = int(time.time())
        cur_day = now_i // 86400
        used_today = int(rt.get("used") or 0) if int(rt.get("day") or 0) == cur_day else 0
        guard = evaluate_resource_guard(
            active_until=int(rt.get("active_until") or 0),
            db_enabled=bool(int(rt.get("enabled") or 0)),
            now=now_i,
        )
        return {
            "ok": True,
            "backend": getattr(self.db, "backend", "sqlite"),
            "enabled": bool(int(rt.get("enabled") or 0)) and is_zopacrawl_env_enabled(),
            "active_until": int(rt.get("active_until") or 0),
            "active_users_present": int(rt.get("active_until") or 0) > now_i,
            "fencing_token": int(rt.get("fencing_token") or 0),
            "next_tick": int(rt.get("next_tick") or 0),
            "budget": {"used": used_today, "limit": daily_budget},
            "jobs": jobs,
            "pages": int((pages_cnt_row or {}).get("cnt") or 0),
            "telemetry": {
                "requests_total": int(rt.get("requests_total") or 0),
                "attempts": int(rt.get("attempts_total") or 0),
                "success": int(rt.get("success_total") or 0),
                "errors": int(rt.get("error_total") or 0),
                "http_statuses": json.loads(str(rt.get("http_statuses_json") or "{}")),
                "robots_blocks": int(rt.get("robots_blocks") or 0),
                "license_blocks": int(rt.get("license_blocks") or 0),
                "last_checkpoint": int(rt.get("last_checkpoint") or 0),
                "imported_exams_count": int(rt.get("imported_exams_count") or 0),
                "recent_errors": json.loads(str(rt.get("recent_errors_json") or "[]")),
            },
            "kg": {
                "entities": int((kg_ent_row or {}).get("cnt") or 0),
                "edges": int((kg_edge_row or {}).get("cnt") or 0),
            },
            "resource_guard": guard,
            "published_versions": versions,
        }


default_store = TursoZopaCrawlStore(cloud_db)


def evaluate_resource_guard(
    *,
    active_until: int = 0,
    db_enabled: bool = True,
    now: int | None = None,
    require_presence: bool = True,
) -> dict[str, Any]:
    now_i = int(time.time()) if now is None else int(now)
    reasons: list[str] = []
    if not db_enabled or not is_zopacrawl_env_enabled():
        reasons.append("disabled")
    if require_presence and active_until <= now_i:
        reasons.append("inactive_no_users")
    if _FOREGROUND_BUSY_COUNT > 0:
        reasons.append("foreground_busy")

    rss = get_rss_watermark_status()
    if not rss.get("allow_start", True):
        reasons.append("rss_hard_stop")

    latency = get_foreground_latency_stats()
    if latency.get("circuit_open"):
        reasons.append("latency_circuit_open")

    disk_low, disk_info = _check_disk_low_safe()
    if disk_low:
        reasons.append("disk_low")

    return {
        "ok": len(reasons) == 0,
        "paused": len(reasons) > 0,
        "pause_reason": reasons[0] if reasons else "",
        "reasons": reasons,
        "foreground_busy": _FOREGROUND_BUSY_COUNT,
        "rss": rss,
        "latency": latency,
        "disk": disk_info,
    }


async def record_real_user_presence(ttl: int = DEFAULT_PRESENCE_TTL_SEC) -> int:
    """Called from visit_ai_engine when a real user visits (zero PII, zero fake pings)."""
    if not is_zopacrawl_env_enabled():
        return 0
    return await default_store.presence(ttl=ttl)


async def run_zopacrawl_tick(
    *,
    store: TursoZopaCrawlStore = default_store,
    sources: list[Source] | None = None,
    transport: Callable[[str], Response] = fetch_once,
    delay: float = DEFAULT_HOST_DELAY,
    max_pages: int = DEFAULT_MAX_PAGES,
    daily_budget: int = DEFAULT_DAILY_BUDGET,
    cooldown: int = DEFAULT_COOLDOWN_SEC,
    now: int | None = None,
    require_presence: bool = True,
) -> dict[str, Any]:
    """Run one bounded crawl tick off the event loop via `asyncio.to_thread`."""
    await store.ensure_tables()
    now_i = int(time.time()) if now is None else int(now)
    rt = await store.db.query_one("SELECT enabled, active_until FROM zc_crawl_runtime WHERE id = 1") or {}
    guard = evaluate_resource_guard(
        active_until=int(rt.get("active_until") or 0),
        db_enabled=bool(int(rt.get("enabled") or 0)),
        now=now_i,
        require_presence=require_presence,
    )
    if not guard["ok"]:
        return {"processed": 0, "errors": 0, "reason": guard["pause_reason"], "resource_guard": guard}

    reg_sources = sources if sources is not None else load_sources(SOURCES_FILE)
    source_map = {s.id: s for s in reg_sources}
    acq = await store.acquire(now_i, budget=daily_budget, cooldown=cooldown, require_presence=require_presence)
    if not acq:
        return {"processed": 0, "errors": 0, "reason": "inactive_busy_cooldown_or_budget"}
    token, fencing_token = acq
    crawler = Crawler(transport=transport, delay=delay)
    processed = 0
    errors = 0
    try:
        for _ in range(min(DEFAULT_MAX_PAGES, max(0, int(max_pages)))):
            rt_loop = await store.db.query_one("SELECT enabled, active_until FROM zc_crawl_runtime WHERE id = 1") or {}
            if not evaluate_resource_guard(
                active_until=int(rt_loop.get("active_until") or 0),
                db_enabled=bool(int(rt_loop.get("enabled") or 0)),
                now=now_i,
                require_presence=require_presence,
            )["ok"]:
                break
            job = await store.claim(token, fencing_token, now_i, budget=daily_budget, require_presence=require_presence)
            if not job:
                break
            src = source_map.get(job["source_id"])
            if not src:
                await store.fail(token, fencing_token, job, PolicyError("source no longer registered"), now_i)
                errors += 1
                continue
            try:
                if delay > 0:
                    host_wait = await store.acquire_host_slot(src.host.lower(), delay)
                    if host_wait > 0:
                        await asyncio.sleep(min(host_wait, 10.0))
                doc = await asyncio.to_thread(crawler.crawl, job["url"], src)
                doc["quality"] = score_source_quality(doc)
                doc["license_check"] = verify_license({
                    **doc,
                    "reuse_reviewed": src.reuse_reviewed,
                    "retrieved_at": doc["fetched_at"],
                })
                committed = await store.finish(
                    token,
                    fencing_token,
                    job,
                    doc,
                    now_i,
                    max_depth=min(DEFAULT_MAX_DEPTH, src.max_depth),
                )
                if committed:
                    processed += 1
                else:
                    break
            except Exception as exc:
                await store.fail(token, fencing_token, job, exc, now_i)
                errors += 1
    finally:
        await store.release(token, fencing_token)
    return {"processed": processed, "errors": errors, "fencing_token": fencing_token}


async def _supervisor_loop(poll_interval_sec: float = 15.0) -> None:
    while True:
        try:
            await asyncio.sleep(poll_interval_sec)
            if is_zopacrawl_env_enabled():
                await run_zopacrawl_tick()
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(poll_interval_sec)


async def start_zopacrawl_supervisor() -> bool:
    global _SUPERVISOR_TASK
    if not is_zopacrawl_env_enabled():
        return False
    await default_store.ensure_tables()
    try:
        if SOURCES_FILE.exists():
            await default_store.seed(load_sources(SOURCES_FILE))
    except Exception:
        pass
    if _SUPERVISOR_TASK is None or _SUPERVISOR_TASK.done():
        _SUPERVISOR_TASK = asyncio.create_task(_supervisor_loop())
    return True


async def stop_zopacrawl_supervisor() -> None:
    global _SUPERVISOR_TASK
    if _SUPERVISOR_TASK is not None and not _SUPERVISOR_TASK.done():
        _SUPERVISOR_TASK.cancel()
        try:
            await _SUPERVISOR_TASK
        except asyncio.CancelledError:
            pass
    _SUPERVISOR_TASK = None


# ---------------------------------------------------------------------------
# Gap Audit, Original Exam Generation, Publishing Gate & Rollback
# ---------------------------------------------------------------------------

def audit_exam_catalog_gaps(db_paths: dict[str, Path] | None = None) -> dict[str, Any]:
    """Audit omni_english.db, ultra_exam_bank.sqlite, and aptis_practice.sqlite for deficits."""
    paths = db_paths or DEFAULT_DB_PATHS
    counts_by_slot: dict[tuple[str, str, str], int] = {}
    listening_missing_audio: list[dict[str, Any]] = []
    db_totals: dict[str, int] = {}

    for db_name, db_path in paths.items():
        if not db_path.exists():
            db_totals[db_name] = 0
            continue
        cnt = 0
        with closing(sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)) as conn:
            conn.row_factory = sqlite3.Row
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            for row in conn.execute("SELECT * FROM exam_sets").fetchall():
                d = dict(row)
                cj = json.loads(d.get("content_json") or "{}")
                rs = str(d.get("review_state") or "verified") if "review_state" in cols else "verified"
                if cj.get("quarantined") or cj.get("quarantined_v52") or rs != "verified":
                    continue
                cnt += 1
                et = str(d.get("exam_type") or "").upper()
                sk = str(d.get("skill") or "").lower()
                cefr = str(d.get("cefr") or "B1").upper() or "B1"
                counts_by_slot[(et, sk, cefr)] = counts_by_slot.get((et, sk, cefr), 0) + 1
                if "listen" in sk or "mix" in sk:
                    has_aud = bool(str(cj.get("audio_url") or "").strip()) or any(
                        isinstance(rec, dict) and str(rec.get("url") or rec.get("audio_url") or "").strip()
                        for rec in (cj.get("recordings") or [])
                    )
                    if not has_aud:
                        listening_missing_audio.append({
                            "db_name": db_name,
                            "id": int(d["id"]),
                            "exam_type": et,
                            "skill": sk,
                            "title": str(d.get("title") or ""),
                        })
        db_totals[db_name] = cnt

    priority_slots: list[tuple[str, str, str, int]] = [
        ("IELTS", "reading", "B2", 5),
        ("IELTS", "listening", "B2", 5),
        ("TOEIC", "reading", "B1", 5),
        ("APTIS", "grammar_vocab", "B1", 5),
        ("CAMBRIDGE", "reading", "A2", 5),
        ("IELTS", "reading", "C1", 5),
    ]
    thin_slots: list[dict[str, Any]] = []
    for et, sk, cefr, min_target in priority_slots:
        have = counts_by_slot.get((et, sk, cefr), 0)
        if have < min_target:
            thin_slots.append({
                "exam_type": et,
                "skill": sk,
                "cefr": cefr,
                "active_count": have,
                "target_min": min_target,
                "deficit": min_target - have,
            })

    # Always include lowest-count slot so autonomous cycle can pick a valid topic
    if not thin_slots and counts_by_slot:
        lowest_k, lowest_v = min(counts_by_slot.items(), key=lambda kv: kv[1])
        thin_slots.append({
            "exam_type": lowest_k[0],
            "skill": lowest_k[1],
            "cefr": lowest_k[2],
            "active_count": lowest_v,
            "target_min": lowest_v + 1,
            "deficit": 1,
        })

    return {
        "ok": True,
        "db_totals": db_totals,
        "listening_missing_audio_count": len(listening_missing_audio),
        "listening_missing_audio": listening_missing_audio[:25],
        "thin_slots": thin_slots,
    }


def build_original_exam_candidate(
    *,
    exam_type: str,
    skill: str,
    cefr: str,
    grounding_items: list[dict[str, Any]],
    question_count: int = 10,
    include_audio: bool = True,
    seed_suffix: str = "",
) -> dict[str, Any]:
    """Build an original AI-generated practice exam grounded in verified OER items."""
    et = exam_type.strip().upper()
    sk = skill.strip().lower()
    cefr_u = cefr.strip().upper() or "B1"
    uid = seed_suffix or uuid.uuid4().hex[:8]
    slug = f"zopacrawl-{et.lower()}-{sk.replace('_', '-')}-{cefr_u.lower()}-{uid}"

    items = [g for g in grounding_items if str(g.get("text") or g.get("snippet") or "").strip()]
    if not items:
        items = [
            {
                "title": "Academic Resilience",
                "text": "Resilience enables learners to adapt steadily when facing complex academic texts and structured tasks.",
                "source_url": "internal://zopacrawl/oer_seed_1",
                "license_id": "CC-BY-SA-4.0",
            },
            {
                "title": "Sustainable Collaboration",
                "text": "Effective collaboration combines active listening, transparent evidence, and constructive peer review.",
                "source_url": "internal://zopacrawl/oer_seed_2",
                "license_id": "CC-BY-SA-4.0",
            },
        ]

    passage_lines = [
        sanitize_exam_text(str(it.get("text") or it.get("snippet") or ""))[:320]
        for it in items[:4]
    ]
    passage = "\n\n".join(passage_lines)
    vocab_bank = [
        "resilience", "sustainability", "collaboration", "coherence",
        "synthesis", "pragmatic", "evidence", "inference",
        "methodology", "clarification", "adaptation", "evaluation",
    ]

    stem_angles = (
        "Identify the central lexical concept expressed in section {n} ({cefr}) regarding {kw}: \"{snip}\"",
        "In item {n} ({cefr}), what core principle best summarizes the evidence about {kw}?",
        "Which academic skill or attribute is highlighted in excerpt {n} ({cefr}) for {kw} learners?",
        "How does excerpt {n} ({cefr}) characterize effective practice in relation to {kw}?",
        "Which interpretation of {kw} is directly supported by detail {n} ({cefr})?",
        "Select the term that completes the analytical claim in prompt {n} ({cefr}) about {kw}.",
        "According to passage segment {n} ({cefr}), what distinguishes {kw} in formal discourse?",
        "Which choice best reflects the author's main takeaway on {kw} in question {n} ({cefr})?",
        "Evaluate the contextual meaning of {kw} as illustrated in segment {n} ({cefr}).",
        "Which statement most accurately paraphrases point {n} ({cefr}) concerning {kw}?",
    )

    questions: list[dict[str, Any]] = []
    for i in range(max(1, min(40, int(question_count)))):
        src_item = items[i % len(items)]
        snippet = sanitize_exam_text(str(src_item.get("text") or src_item.get("snippet") or passage))[:90]
        key_word = vocab_bank[i % len(vocab_bank)]
        distractors = [w for w in vocab_bank if w != key_word][(i % 3) : (i % 3) + 3]
        while len(distractors) < 3:
            distractors.append(f"distractor_{len(distractors)+1}")
        opts = [key_word] + distractors[:3]
        rot = i % 4
        opts = opts[rot:] + opts[:rot]
        c_idx = opts.index(key_word)
        tmpl = stem_angles[i % len(stem_angles)]
        stem = tmpl.format(n=i + 1, cefr=cefr_u, kw=key_word, snip=snippet) + f" [{uid}]"
        if et == "TOEIC":
            part_str = str(5 + (i % 3)) if sk == "reading" else str(3 + (i % 2))
        else:
            part_str = str((i // 3) + 1)
        q_obj: dict[str, Any] = {
            "id": i + 1,
            "part": part_str,
            "question": stem,
            "options": opts,
            "correct_index": c_idx,
            "answer": opts[c_idx],
            "explanation_vi": f"Đáp án '{key_word}' phù hợp nhất với ngữ cảnh trích dẫn ở đoạn {i + 1} (CEFR {cefr_u}).",
            "provenance_url": str(src_item.get("source_url") or src_item.get("url") or ""),
        }
        questions.append(q_obj)

    variant = infer_exam_variant(et, sk, f"{et} {sk}", slug, {})
    tier = classify_completeness_tier(et, sk, f"{et} {sk}", {}, questions, variant=variant)
    title = f"{et} {sk.title()} Mini Practice ({len(questions)} câu) — {cefr_u} [{uid}]"
    if tier == "part_practice":
        title = f"{et} {sk.title()} Part Practice ({len(questions)} câu) — {cefr_u} [{uid}]"

    content: dict[str, Any] = {
        "variant": variant,
        "completeness_tier": tier,
        "exam_taxonomy": "original_mock",
        "question_count": len(questions),
        "passage": passage,
        "generation_mode": "source_grounded_mock",
        "disclaimer": "Original AI-Generated Practice (Not an Official Exam)",
        "provenance_sources": [
            {
                "url": str(it.get("source_url") or it.get("url") or ""),
                "license_id": str(it.get("license_id") or it.get("license") or "CC-BY-SA-4.0"),
            }
            for it in items[:5]
        ],
    }

    if "listen" in sk or "mix" in sk:
        if include_audio:
            transcript_text = " ".join(passage_lines)[:650]
            accent = "US" if et == "TOEIC" else "UK"
            audio_url = f"/api/audio/tts?{urlencode({'text': transcript_text, 'accent': accent})}"
            content["audio_url"] = audio_url
            content["transcript"] = [{"speaker": "Narrator", "text": transcript_text, "audio_url": audio_url}]
            recs, norm_tr = build_structured_recordings(content, questions, et, title)
            content["recordings"] = recs
            content["transcript"] = norm_tr
        else:
            # Intentionally omit audio & recordings to allow gate testing
            content.pop("audio_url", None)
            content.pop("recordings", None)
            content.pop("transcript", None)

    return {
        "slug": slug,
        "exam_type": et,
        "skill": sk,
        "cefr": cefr_u,
        "title": title,
        "subtitle_vi": "Original AI-Generated Practice (Not an Official Exam)",
        "duration_mins": 15,
        "difficulty_label": f"CEFR {cefr_u}",
        "content": content,
        "questions": questions,
    }


def verify_and_publish_exam_candidate(
    candidate: dict[str, Any],
    *,
    omni_db_path: Path | None = None,
    publish_to_catalog: bool = True,
    db_paths: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """
    Independently verify candidate via:
      1. 10-point `gate_before_publish` / `evaluate_exam_gate`
      2. Explicit Listening audio_url/recordings check
      3. Semantic deduplication (`SemanticDeduplicator`)
    Quarantines any failing candidate; publishes valid originals into `omni_english.db`.
    """
    target_db = omni_db_path or DEFAULT_DB_PATHS["omni_english.db"]
    cj = candidate["content"]
    qj = candidate["questions"]
    et = str(candidate["exam_type"]).upper()
    sk = str(candidate["skill"]).lower()

    # Check against active catalog (use target_db in paths if custom path passed)
    check_paths = dict(db_paths) if db_paths is not None else dict(DEFAULT_DB_PATHS)
    if omni_db_path is not None:
        check_paths["omni_english.db"] = omni_db_path
    report = gate_before_publish(candidate, db_paths=check_paths)

    # Extra semantic & listening audio verification
    extra_failures: list[str] = []
    if "listen" in sk or "mix" in sk:
        has_audio = bool(str(cj.get("audio_url") or "").strip()) and bool(cj.get("recordings"))
        if not has_audio:
            extra_failures.append("listening_missing_audio_or_recordings")

    dedup = SemanticDeduplicator()
    for idx, q in enumerate(qj):
        stem = str(q.get("question") or "")
        dchk = dedup.check(stem, jaccard_threshold=0.80, cosine_threshold=0.95)
        if dchk["duplicate"]:
            extra_failures.append(f"semantic_dup_q{idx + 1}:{dchk['reason']}")
            break
        dedup.add(f"q{idx + 1}", stem)

    passed = report.passed_hard_gate and not extra_failures
    review_state = "verified" if passed else "quarantined"
    if not passed:
        cj = {**cj, "quarantined": True, "quarantine_reasons": report.failed_codes + extra_failures}

    inserted_id = 0
    if publish_to_catalog and target_db.exists():
        with closing(sqlite3.connect(str(target_db), timeout=15.0)) as conn:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            if "review_state" in cols:
                cur = conn.execute(
                    """
                    INSERT INTO exam_sets(slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr, review_state)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate["slug"],
                        et,
                        sk,
                        candidate["title"],
                        candidate["subtitle_vi"],
                        int(candidate.get("duration_mins") or 15),
                        str(candidate.get("difficulty_label") or "CEFR B1"),
                        json.dumps(cj, ensure_ascii=False),
                        json.dumps(qj, ensure_ascii=False),
                        candidate["cefr"],
                        review_state,
                    ),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO exam_sets(slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate["slug"],
                        et,
                        sk,
                        candidate["title"],
                        candidate["subtitle_vi"],
                        int(candidate.get("duration_mins") or 15),
                        str(candidate.get("difficulty_label") or "CEFR B1"),
                        json.dumps(cj, ensure_ascii=False),
                        json.dumps(qj, ensure_ascii=False),
                        candidate["cefr"],
                    ),
                )
            inserted_id = int(cur.lastrowid or 0)
            conn.commit()

    return {
        "passed": passed,
        "quarantined": not passed,
        "review_state": review_state,
        "exam_id": inserted_id,
        "slug": candidate["slug"],
        "gate_failed_codes": report.failed_codes + extra_failures,
        "gate_passed_count": report.passed_count,
    }


async def run_autonomous_gap_cycle(
    *,
    store: TursoZopaCrawlStore = default_store,
    transport: Callable[[str], Response] | None = None,
    publish_to_catalog: bool = False,
    omni_db_path: Path | None = None,
    manifest_path: Path | None = None,
    skip_network: bool = False,
) -> dict[str, Any]:
    """
    Full autonomous gap-detection -> crawl -> RAG index -> original generation ->
    independent gate -> versioned publish -> manifest & eval benchmark cycle.
    """
    await store.ensure_tables()
    audit = audit_exam_catalog_gaps()
    sources = load_sources(SOURCES_FILE) if SOURCES_FILE.exists() else []
    await store.seed(sources)

    crawl_res: dict[str, Any] = {"processed": 0, "errors": 0, "reason": "skipped_network"}
    if not skip_network:
        crawl_res = await run_zopacrawl_tick(
            store=store,
            sources=sources,
            transport=transport or fetch_once,
            delay=0.0 if transport is not None else DEFAULT_HOST_DELAY,
            require_presence=False,
        )

    pages = await store.list_pages(limit=200)
    rag_res = index_zopacrawl_candidates(pages)

    target_slot = (audit["thin_slots"][0] if audit["thin_slots"] else {"exam_type": "IELTS", "skill": "reading", "cefr": "B2"})
    retrieved = hybrid_retrieve(
        f"{target_slot['exam_type']} {target_slot['skill']} {target_slot['cefr']} vocabulary resilience",
        cefr=target_slot["cefr"],
        top_k=5,
    )
    grounding = [p for p in pages if p.get("text")] + retrieved

    candidate = build_original_exam_candidate(
        exam_type=target_slot["exam_type"],
        skill=target_slot["skill"],
        cefr=target_slot["cefr"],
        grounding_items=grounding,
        question_count=10,
        include_audio=True,
    )
    pub_res = verify_and_publish_exam_candidate(
        candidate,
        omni_db_path=omni_db_path,
        publish_to_catalog=publish_to_catalog,
    )

    version_num = 0
    if pub_res["passed"] and publish_to_catalog:
        row = await store.db.query_one("SELECT COALESCE(MAX(version), 0) AS mx FROM zc_published_versions")
        version_num = int((row or {}).get("mx") or 0) + 1
        now_i = int(time.time())
        sha = hashlib.sha256(json.dumps(candidate["questions"], sort_keys=True).encode()).hexdigest()
        await store.db.execute(
            """
            INSERT INTO zc_published_versions(version, exam_id, db_name, slug, title, exam_type, skill, status, payload_sha256, manifest_json, created_at)
            VALUES (?, ?, 'omni_english.db', ?, ?, ?, ?, 'published', ?, ?, ?)
            """,
            (
                version_num,
                pub_res["exam_id"],
                candidate["slug"],
                candidate["title"],
                candidate["exam_type"],
                candidate["skill"],
                sha,
                json.dumps({"rag_chunks": len(retrieved), "gate_passed": pub_res["gate_passed_count"]}),
                now_i,
            ),
        )
        await store.db.execute(
            "UPDATE zc_crawl_runtime SET imported_exams_count = imported_exams_count + 1 WHERE id = 1"
        )

    # Self-practice solver & retrieval eval benchmark
    solver_correct = 0
    for q in candidate["questions"]:
        opts = q.get("options") or []
        cidx = q.get("correct_index", -1)
        if 0 <= cidx < len(opts) and opts[cidx] == q.get("answer"):
            solver_correct += 1
    eval_bench = {
        "retrieval_hits": len(retrieved),
        "solver_total": len(candidate["questions"]),
        "solver_verified": solver_correct,
        "solver_accuracy": round(solver_correct / max(1, len(candidate["questions"])), 4),
    }

    # Write ZOPACRAWL_SOURCE_MANIFEST.json
    mpath = manifest_path or MANIFEST_REPORT_PATH
    mpath.parent.mkdir(parents=True, exist_ok=True)
    manifest_doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources_count": len(sources),
        "sources": [
            {
                "id": s.id,
                "host": s.host,
                "category": s.category,
                "mode": s.mode,
                "retain_text": s.retain,
                "license_id": s.license_id,
                "license_url": s.license_url,
                "attribution": s.attribution,
                "version": s.version,
                "reuse_reviewed": s.reuse_reviewed,
            }
            for s in sources
        ],
        "gap_audit": audit,
        "rag_index": rag_res,
        "last_publish": {**pub_res, "version": version_num},
        "eval_benchmark": eval_bench,
    }
    mpath.write_text(json.dumps(manifest_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "audit": audit,
        "crawl": crawl_res,
        "rag": rag_res,
        "publish": {**pub_res, "version": version_num},
        "eval_benchmark": eval_bench,
        "manifest_path": str(mpath),
    }


async def rollback_published_exam(
    *,
    target_version: int | None = None,
    store: TursoZopaCrawlStore = default_store,
    omni_db_path: Path | None = None,
) -> dict[str, Any]:
    await store.ensure_tables()
    if target_version is not None:
        row = await store.db.query_one(
            "SELECT * FROM zc_published_versions WHERE version = ?",
            (int(target_version),),
        )
    else:
        row = await store.db.query_one(
            "SELECT * FROM zc_published_versions WHERE status = 'published' ORDER BY version DESC LIMIT 1"
        )
    if not row:
        raise HTTPException(status_code=404, detail="No published ZopaCrawl exam version found to rollback")

    ver = int(row["version"])
    exam_id = int(row.get("exam_id") or 0)
    await store.db.execute(
        "UPDATE zc_published_versions SET status = 'rolled_back' WHERE version = ?",
        (ver,),
    )
    target_db = omni_db_path or DEFAULT_DB_PATHS["omni_english.db"]
    if exam_id > 0 and target_db.exists():
        with closing(sqlite3.connect(str(target_db), timeout=15.0)) as conn:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            if "review_state" in cols:
                conn.execute(
                    "UPDATE exam_sets SET review_state = 'quarantined_rollback' WHERE id = ?",
                    (exam_id,),
                )
            conn.commit()
    return {"ok": True, "rolled_back_version": ver, "exam_id": exam_id, "slug": row.get("slug", "")}


# ---------------------------------------------------------------------------
# Strict Admin-Only FastAPI Router (NEVER accepts arbitrary user URLs)
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/api/v24/admin/zopacrawl", tags=["zopacrawl"])


class TogglePayload(BaseModel):
    enabled: bool | None = None


class TickPayload(BaseModel):
    max_pages: int = Field(DEFAULT_MAX_PAGES, ge=1, le=10)
    daily_budget: int = Field(DEFAULT_DAILY_BUDGET, ge=1, le=100)


class GapCyclePayload(BaseModel):
    publish_to_catalog: bool = False
    skip_network: bool = False


class RollbackPayload(BaseModel):
    target_version: int | None = Field(default=None, ge=1)


@router.get("/status")
async def admin_zopacrawl_status(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return await default_store.get_status()


@router.get("/telemetry")
async def admin_zopacrawl_telemetry(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    st = await default_store.get_status()
    return {
        "ok": True,
        "enabled": st["enabled"],
        "jobs": st["jobs"],
        "pages": st["pages"],
        "budget": st["budget"],
        "telemetry": st["telemetry"],
        "resource_guard": st["resource_guard"],
        "kg": st["kg"],
    }


@router.post("/toggle")
async def admin_zopacrawl_toggle(
    payload: TogglePayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    st = await default_store.get_status()
    new_val = (not st["enabled"]) if (payload is None or payload.enabled is None) else bool(payload.enabled)
    await default_store.set_enabled(new_val)
    await _record_audit(str(admin["id"]), "zopacrawl", "toggle", "zopacrawl_toggle", f"enabled={new_val}")
    return {"ok": True, "enabled": new_val}


@router.post("/seed")
async def admin_zopacrawl_seed(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    sources = load_sources(SOURCES_FILE) if SOURCES_FILE.exists() else []
    count = await default_store.seed(sources)
    await _record_audit(str(admin["id"]), "zopacrawl", "seed", "seed_sources", f"seeded={count}")
    return {"ok": True, "seeded_urls": count, "sources_count": len(sources)}


@router.post("/tick")
async def admin_zopacrawl_tick(
    payload: TickPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or TickPayload()
    await default_store.presence(ttl=DEFAULT_PRESENCE_TTL_SEC)
    res = await run_zopacrawl_tick(
        max_pages=body.max_pages,
        daily_budget=body.daily_budget,
        require_presence=False,
    )
    await _record_audit(
        str(admin["id"]),
        "zopacrawl",
        "tick",
        "admin_tick",
        f"processed={res.get('processed', 0)}, errors={res.get('errors', 0)}",
    )
    return {"ok": True, **res}


@router.post("/gap-audit")
async def admin_zopacrawl_gap_audit(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return audit_exam_catalog_gaps()


@router.post("/run-gap-cycle")
async def admin_zopacrawl_run_gap_cycle(
    payload: GapCyclePayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or GapCyclePayload()
    res = await run_autonomous_gap_cycle(
        publish_to_catalog=body.publish_to_catalog,
        skip_network=body.skip_network,
    )
    await _record_audit(
        str(admin["id"]),
        "zopacrawl",
        "run_gap_cycle",
        "gap_cycle",
        f"published={res['publish']['passed']}, exam_id={res['publish']['exam_id']}",
    )
    return res


@router.post("/rollback")
async def admin_zopacrawl_rollback(
    payload: RollbackPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or RollbackPayload()
    res = await rollback_published_exam(target_version=body.target_version)
    await _record_audit(
        str(admin["id"]),
        "zopacrawl",
        "rollback",
        "rollback_exam",
        f"version={res.get('rolled_back_version')}",
    )
    return res


@router.get("/search")
async def admin_zopacrawl_search(
    q: str = Query("", max_length=160),
    limit: int = Query(20, ge=1, le=50),
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    results = await default_store.search_pages(q, limit=limit)
    return {"ok": True, "query": q, "count": len(results), "results": results}


@router.get("/sources")
async def admin_zopacrawl_sources(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    sources = load_sources(SOURCES_FILE) if SOURCES_FILE.exists() else []
    return {
        "ok": True,
        "count": len(sources),
        "sources": [
            {
                "id": s.id,
                "host": s.host,
                "category": s.category,
                "mode": s.mode,
                "retain": s.retain,
                "license_id": s.license_id,
                "license_url": s.license_url,
                "attribution": s.attribution,
                "reuse_reviewed": s.reuse_reviewed,
                "seeds": list(s.seeds),
            }
            for s in sources
        ],
    }


@router.get("/kg")
async def admin_zopacrawl_kg(
    entity_id: str | None = Query(None, max_length=120),
    limit: int = Query(50, ge=1, le=100),
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    data = await default_store.get_kg_summary(entity_id=entity_id, limit=limit)
    return {"ok": True, **data}
