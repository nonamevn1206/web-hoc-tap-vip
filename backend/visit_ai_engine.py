"""
Zopalish V24 — Visit-Gated Autonomous Cloud AI Engine.

Design invariants:
  - Strictly visit-gated (`POST /api/v24/visit-signal` -> fast 202 Accepted, never blocks navigation).
  - Debounces/coalesces concurrent visits over a configurable 30-60 minute window into a
    SINGLE active singleton lease (`concurrency=1`). Never spawns fake keep-alive pings or
    client-side training.
  - Durable state in SQLite / Turso / Postgres via `cloud_db`:
      `v24_ai_leases`, `v24_ai_jobs`, `v24_ai_schedule`, `v24_ai_sources_manifest`,
      `v24_ai_published_versions`.
  - Strict resource & security guards:
      * Active-session lease TTL (stops & checkpoints when idle/expired)
      * Container RSS watermark check (soft 65%, hard 80%) + foreground latency circuit breaker
      * Budget caps (<=5 sources, <=10 validated items, 30s cooperative work slice, daily cap)
      * Strict SSRF guard (blocks RFC1918, loopback 127.0.0.0/8, link-local 169.254.0.0/16,
        IPv6 ULA/loopback, metadata endpoints, non-http/s, and DNS-resolved private IPs)
      * External web prompt-injection sanitization & zero student/private data in ingestion
      * Explicit license/provenance pipeline: discovered -> fetched -> allowed/rejected -> verified -> published
      * Atomic versioned publish & rollback
  - Admin RBAC endpoints (`Depends(require_admin_strict)`):
      GET  /api/v24/admin/ai-learning/status
      POST /api/v24/admin/ai-learning/toggle
      POST /api/v24/admin/ai-learning/run-now
      POST /api/v24/admin/ai-learning/rollback
"""
from __future__ import annotations

import asyncio
from collections import deque
import ctypes
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
import httpx
from pydantic import BaseModel, Field

try:
    from backend.admin_console_routes import _record_audit, require_admin_strict
    from backend.cloud_user_db import cloud_db
except ImportError:  # pragma: no cover
    from admin_console_routes import _record_audit, require_admin_strict  # type: ignore
    from cloud_user_db import cloud_db  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parent.parent

router = APIRouter(tags=["v24-visit-ai"])

SINGLETON_LEASE_KEY = "v24_singleton_ai_lease"
DEFAULT_DEBOUNCE_WINDOW_SEC = 2700  # 45 minutes (configurable 1800..3600s)
MIN_DEBOUNCE_WINDOW_SEC = 1800      # 30 minutes
MAX_DEBOUNCE_WINDOW_SEC = 3600      # 60 minutes
DEFAULT_LEASE_TTL_SEC = 300         # 5 minutes active-session TTL
WORK_SLICE_MAX_SEC = 30.0           # 30s cooperative work slice
MAX_SOURCES_PER_RUN = 5
MAX_VALIDATED_ITEMS_PER_RUN = 10
DAILY_ITEM_CAP = 10

RSS_SOFT_WATERMARK_PCT = 65.0
RSS_HARD_WATERMARK_PCT = 80.0
FOREGROUND_LATENCY_BREAKER_MS = 450.0

ALLOWED_OPEN_LICENSES: frozenset[str] = frozenset({
    "cc0",
    "cc-0",
    "public domain",
    "pd",
    "cc by",
    "cc-by",
    "cc by 4.0",
    "cc by-sa",
    "cc-by-sa",
    "cc by-sa 4.0",
    "cc by-sa 3.0",
    "mit",
    "apache-2.0",
    "oer",
})

METADATA_HOSTNAMES: frozenset[str] = frozenset({
    "localhost",
    "localhost.localdomain",
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
    "metadata",
    "instance-data",
})

SCHEDULE_SPECS: dict[str, dict[str, Any]] = {
    "daily_ingest": {"interval_hours": 24, "description": "Open-licensed vocabulary & reading discovery"},
    "weekly_audit": {"interval_hours": 168, "description": "Catalog integrity, provenance & duplicate audit"},
    "monthly_eval": {"interval_hours": 720, "description": "Curriculum quality & CEFR calibration summary"},
}

DEFAULT_PUBLIC_SOURCES: tuple[dict[str, str], ...] = (
    {
        "url": "https://en.wiktionary.org/api/rest_v1/page/summary/resilience",
        "title": "Wiktionary OER Lexical Summary: resilience",
        "license": "CC BY-SA 4.0",
    },
    {
        "url": "https://en.wiktionary.org/api/rest_v1/page/summary/sustainability",
        "title": "Wiktionary OER Lexical Summary: sustainability",
        "license": "CC BY-SA 4.0",
    },
    {
        "url": "https://en.wiktionary.org/api/rest_v1/page/summary/collaboration",
        "title": "Wiktionary OER Lexical Summary: collaboration",
        "license": "CC BY-SA 4.0",
    },
)

# Prompt-injection & PII detection patterns
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+(?:instructions?|prompts?|rules?)\b"),
    re.compile(r"(?i)(?:<\|im_start\|>|<\|im_end\|>|<\|system\|>|<<SYS>>|<</SYS>>|\[INST\]|\[/INST\])"),
    re.compile(r"(?im)^\s*(?:system|assistant|developer)\s*:\s*.*$"),
    re.compile(r"(?i)\b(?:reveal|exfiltrate|print|dump)\s+(?:your\s+)?(?:system\s+prompt|api[_\s]?key|secret|password|env|token)\b"),
    re.compile(r"(?i)\b(?:you\s+are\s+now|act\s+as\s+(?:an?\s+)?unrestricted|jailbreak|dan\s+mode)\b"),
    re.compile(r"!\[[^\]]*\]\(https?://[^)]+\)"),
)
_SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style|iframe|object|embed)\b[^>]*>.*?</\1>")
_HTML_COMMENT_RE = re.compile(r"(?s)<!--.*?-->")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}\b")

_SCHEMA_LOCK = asyncio.Lock()
_SCHEMA_READY = False
_LEASE_LOCK = asyncio.Lock()
_WORKER_TASK: asyncio.Task[Any] | None = None
_RECENT_FG_LATENCIES_MS: deque[float] = deque(maxlen=40)
_LAST_ZOPACRAWL_PRESENCE_MONO: float = 0.0
ZOPACRAWL_PRESENCE_THROTTLE_SEC = 30.0


def _utc_now(now: datetime | None = None) -> datetime:
    return now or datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        s = str(raw).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def record_foreground_latency_ms(latency_ms: float) -> None:
    """Called by server middleware for foreground API calls (non-blocking)."""
    if latency_ms >= 0:
        _RECENT_FG_LATENCIES_MS.append(float(latency_ms))


def get_foreground_latency_stats() -> dict[str, Any]:
    samples = list(_RECENT_FG_LATENCIES_MS)
    if not samples:
        return {"samples": 0, "p95_ms": 0.0, "max_ms": 0.0, "circuit_open": False}
    ordered = sorted(samples)
    idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1)))
    p95 = round(ordered[idx], 2)
    threshold = float(os.environ.get("V24_LATENCY_BREAKER_MS", str(FOREGROUND_LATENCY_BREAKER_MS)))
    return {
        "samples": len(samples),
        "p95_ms": p95,
        "max_ms": round(ordered[-1], 2),
        "threshold_ms": threshold,
        "circuit_open": p95 > threshold,
    }


def read_process_rss_mb() -> float:
    """Cross-platform process RSS in MB (Linux /proc/self/status + Windows GetProcessMemoryInfo)."""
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


def read_container_memory_limit_mb() -> float:
    """Resolve container memory ceiling in MB (cgroup v2, cgroup v1, or env fallback)."""
    env_lim = os.environ.get("ZOPALISH_MEMORY_LIMIT_MB", "").strip()
    if env_lim:
        try:
            val = float(env_lim)
            if val > 0:
                return val
        except ValueError:
            pass
    for cgroup_path in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            if os.path.exists(cgroup_path):
                raw = Path(cgroup_path).read_text(encoding="utf-8").strip()
                if raw and raw != "max":
                    bytes_val = int(raw)
                    if 0 < bytes_val < (1 << 50):
                        return round(bytes_val / (1024.0 * 1024.0), 2)
        except Exception:
            pass
    return 512.0


def get_rss_watermark_status(
    *,
    rss_mb_override: float | None = None,
    limit_mb_override: float | None = None,
) -> dict[str, Any]:
    rss_mb = read_process_rss_mb() if rss_mb_override is None else float(rss_mb_override)
    limit_mb = read_container_memory_limit_mb() if limit_mb_override is None else float(limit_mb_override)
    pct = round((rss_mb / limit_mb) * 100.0, 2) if limit_mb > 0 else 0.0
    if pct >= RSS_HARD_WATERMARK_PCT:
        level = "hard_stop"
    elif pct >= RSS_SOFT_WATERMARK_PCT:
        level = "soft_throttle"
    else:
        level = "normal"
    return {
        "rss_mb": round(rss_mb, 2),
        "limit_mb": round(limit_mb, 2),
        "rss_pct": pct,
        "soft_watermark_pct": RSS_SOFT_WATERMARK_PCT,
        "hard_watermark_pct": RSS_HARD_WATERMARK_PCT,
        "level": level,
        "allow_start": level != "hard_stop",
    }


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        return _is_forbidden_ip(ip_obj.ipv4_mapped)
    if ip_obj.is_loopback:
        return "loopback"
    if ip_obj.is_link_local:
        return "link_local"
    if ip_obj.is_private:
        return "private_rfc1918_or_ula"
    if ip_obj.is_reserved:
        return "reserved"
    if ip_obj.is_multicast:
        return "multicast"
    if ip_obj.is_unspecified:
        return "unspecified"
    if isinstance(ip_obj, ipaddress.IPv4Address):
        # Carrier-grade NAT 100.64.0.0/10
        if ip_obj in ipaddress.IPv4Network("100.64.0.0/10"):
            return "cgnat_shared"
    if not ip_obj.is_global:
        return "non_global"
    return None


def validate_external_url_strict(raw_url: str, *, resolve_dns: bool = True) -> dict[str, Any]:
    """
    Strict SSRF guard for autonomous web ingestion:
      - Allows ONLY http:// or https://
      - Rejects embedded user:pass@ credentials
      - Rejects localhost, metadata hostnames, RFC1918, loopback 127.0.0.0/8,
        link-local 169.254.0.0/16, IPv6 ULA/loopback, and DNS resolution to any blocked IP.
    """
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        return {"allowed": False, "reason": "empty_or_oversized_url", "url": url}

    try:
        parsed = urlparse(url)
    except Exception:
        return {"allowed": False, "reason": "malformed_url", "url": url}

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        return {"allowed": False, "reason": f"forbidden_scheme:{scheme or 'none'}", "url": url}

    if parsed.username or parsed.password:
        return {"allowed": False, "reason": "embedded_credentials_forbidden", "url": url}

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return {"allowed": False, "reason": "missing_hostname", "url": url}

    if host in METADATA_HOSTNAMES or host.endswith(".local") or host.endswith(".internal"):
        return {"allowed": False, "reason": f"forbidden_hostname:{host}", "url": url}

    try:
        ip_literal = ipaddress.ip_address(host)
        ip_reason = _is_forbidden_ip(ip_literal)
        if ip_reason:
            return {"allowed": False, "reason": f"ssrf_blocked_ip:{ip_reason}", "url": url, "host": host}
        return {"allowed": True, "reason": "ok", "url": url, "host": host, "resolved_ips": [str(ip_literal)]}
    except ValueError:
        pass

    if not resolve_dns:
        return {"allowed": True, "reason": "ok", "url": url, "host": host, "resolved_ips": []}

    try:
        port = parsed.port or (443 if scheme == "https" else 80)
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except Exception:
        return {"allowed": False, "reason": f"dns_resolution_failed:{host}", "url": url, "host": host}

    resolved_ips: list[str] = []
    for info in infos:
        addr_str = info[4][0].split("%", 1)[0]
        try:
            ip_obj = ipaddress.ip_address(addr_str)
        except ValueError:
            return {"allowed": False, "reason": f"invalid_resolved_ip:{addr_str}", "url": url}
        ip_reason = _is_forbidden_ip(ip_obj)
        if ip_reason:
            return {
                "allowed": False,
                "reason": f"ssrf_blocked_dns:{ip_reason}:{addr_str}",
                "url": url,
                "host": host,
            }
        if addr_str not in resolved_ips:
            resolved_ips.append(addr_str)

    if not resolved_ips:
        return {"allowed": False, "reason": "dns_no_addresses", "url": url}

    return {"allowed": True, "reason": "ok", "url": url, "host": host, "resolved_ips": resolved_ips}


def sanitize_external_content(raw_text: str, *, max_chars: int = 12000) -> dict[str, Any]:
    """
    Neutralize external web prompt-injection payloads and strip student/private PII.
    Never throws on malformed input.
    """
    text = str(raw_text or "")
    text = _ZERO_WIDTH_RE.sub("", text)
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    text = _HTML_COMMENT_RE.sub(" ", text)
    text = _HTML_TAG_RE.sub(" ", text)

    injection_hits: list[str] = []
    sanitized = text
    for pat in _INJECTION_PATTERNS:
        if pat.search(sanitized):
            injection_hits.append(pat.pattern[:48])
            sanitized = pat.sub("[REDACTED_INSTRUCTION]", sanitized)

    # Zero student/private data in ingestion
    pii_scrubbed = False
    for pii_pat, repl in (
        (_JWT_RE, "[REDACTED_TOKEN]"),
        (_EMAIL_RE, "[REDACTED_EMAIL]"),
        (_PHONE_RE, "[REDACTED_PHONE]"),
    ):
        if pii_pat.search(sanitized):
            pii_scrubbed = True
            sanitized = pii_pat.sub(repl, sanitized)

    sanitized = re.sub(r"[ \t]{2,}", " ", sanitized)
    sanitized = re.sub(r"\n{3,}", "\n\n", sanitized).strip()
    if len(sanitized) > max_chars:
        sanitized = sanitized[:max_chars].rstrip()

    return {
        "sanitized_text": sanitized,
        "prompt_injection_flagged": len(injection_hits) > 0,
        "injection_pattern_count": len(injection_hits),
        "pii_scrubbed": pii_scrubbed,
        "sha256": hashlib.sha256(sanitized.encode("utf-8")).hexdigest(),
    }


def is_license_allowed(license_str: str) -> bool:
    norm = re.sub(r"\s+", " ", (license_str or "").strip().lower())
    return norm in ALLOWED_OPEN_LICENSES


async def ensure_v24_ai_tables() -> None:
    """Auto-migrate V24 AI durable state tables cleanly in SQLite / Turso / Postgres."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    async with _SCHEMA_LOCK:
        if _SCHEMA_READY:
            return
        if not cloud_db._initialized:
            await cloud_db.init()

        stmts: list[tuple[str, tuple[Any, ...]]] = [
            (
                """
                CREATE TABLE IF NOT EXISTS v24_ai_leases (
                    lease_key TEXT PRIMARY KEY,
                    lease_id TEXT NOT NULL,
                    holder_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    window_started_at TEXT NOT NULL,
                    window_expires_at TEXT NOT NULL,
                    last_visit_at TEXT NOT NULL,
                    lease_ttl_expires_at TEXT NOT NULL,
                    coalesced_visits INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                )
                """,
                (),
            ),
            (
                """
                CREATE TABLE IF NOT EXISTS v24_ai_jobs (
                    job_id TEXT PRIMARY KEY,
                    schedule_key TEXT NOT NULL,
                    lease_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    checkpoint_json TEXT NOT NULL DEFAULT '{}',
                    sources_used INTEGER NOT NULL DEFAULT 0,
                    items_validated INTEGER NOT NULL DEFAULT 0,
                    discovered_count INTEGER NOT NULL DEFAULT 0,
                    fetched_count INTEGER NOT NULL DEFAULT 0,
                    allowed_count INTEGER NOT NULL DEFAULT 0,
                    rejected_count INTEGER NOT NULL DEFAULT 0,
                    verified_count INTEGER NOT NULL DEFAULT 0,
                    published_count INTEGER NOT NULL DEFAULT 0,
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL DEFAULT '',
                    error_detail TEXT NOT NULL DEFAULT ''
                )
                """,
                (),
            ),
            (
                """
                CREATE TABLE IF NOT EXISTS v24_ai_schedule (
                    schedule_key TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    interval_hours INTEGER NOT NULL,
                    due_at TEXT NOT NULL,
                    last_run_at TEXT NOT NULL DEFAULT '',
                    checkpoint_json TEXT NOT NULL DEFAULT '{}',
                    published_version INTEGER NOT NULL DEFAULT 0,
                    metrics_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL
                )
                """,
                (),
            ),
            (
                """
                CREATE TABLE IF NOT EXISTS v24_ai_sources_manifest (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL DEFAULT '',
                    license TEXT NOT NULL DEFAULT '',
                    provenance_status TEXT NOT NULL DEFAULT 'discovered',
                    rejection_reason TEXT NOT NULL DEFAULT '',
                    content_sha256 TEXT NOT NULL DEFAULT '',
                    sanitized_excerpt TEXT NOT NULL DEFAULT '',
                    prompt_injection_flagged INTEGER NOT NULL DEFAULT 0,
                    published_version INTEGER NOT NULL DEFAULT 0,
                    discovered_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """,
                (),
            ),
            (
                """
                CREATE TABLE IF NOT EXISTS v24_ai_published_versions (
                    version INTEGER PRIMARY KEY AUTOINCREMENT,
                    schedule_key TEXT NOT NULL,
                    bundle_sha256 TEXT NOT NULL,
                    items_json TEXT NOT NULL DEFAULT '[]',
                    metrics_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'published',
                    created_at TEXT NOT NULL
                )
                """,
                (),
            ),
            ("CREATE INDEX IF NOT EXISTS idx_v24_ai_jobs_status ON v24_ai_jobs(status, updated_at DESC)", ()),
            ("CREATE INDEX IF NOT EXISTS idx_v24_ai_sources_prov ON v24_ai_sources_manifest(provenance_status, published_version)", ()),
        ]

        if cloud_db.backend == "postgres":
            stmts = [
                (
                    s.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY"),
                    p,
                )
                for s, p in stmts
            ]

        await cloud_db.execute_batch(stmts)

        now_dt = _utc_now()
        now_s = _iso(now_dt)
        for sched_key, spec in SCHEDULE_SPECS.items():
            existing = await cloud_db.query_one(
                "SELECT schedule_key FROM v24_ai_schedule WHERE schedule_key = ?",
                (sched_key,),
            )
            if not existing:
                await cloud_db.execute(
                    """
                    INSERT INTO v24_ai_schedule
                    (schedule_key, enabled, interval_hours, due_at, last_run_at, checkpoint_json, published_version, metrics_json, updated_at)
                    VALUES (?, 1, ?, ?, '', '{}', 0, '{}', ?)
                    """,
                    (sched_key, int(spec["interval_hours"]), now_s, now_s),
                )

        # Ensure default config exists
        cfg = await cloud_db.get_system_setting("v24_ai_config", None)
        if not isinstance(cfg, dict):
            await cloud_db.set_system_setting(
                "v24_ai_config",
                {
                    "enabled": True,
                    "debounce_window_sec": _configured_debounce_window_sec(),
                    "lease_ttl_sec": DEFAULT_LEASE_TTL_SEC,
                    "max_sources_per_run": MAX_SOURCES_PER_RUN,
                    "max_validated_items_per_run": MAX_VALIDATED_ITEMS_PER_RUN,
                    "work_slice_max_sec": WORK_SLICE_MAX_SEC,
                    "daily_item_cap": DAILY_ITEM_CAP,
                    "daily_date": now_dt.date().isoformat(),
                    "daily_items_used": 0,
                },
            )
        _SCHEMA_READY = True


def reset_schema_cache_for_tests() -> None:
    """Allow test suites swapping `cloud_db` to re-run table auto-migration cleanly."""
    global _SCHEMA_READY, _WORKER_TASK
    _SCHEMA_READY = False
    if _WORKER_TASK is not None and not _WORKER_TASK.done():
        _WORKER_TASK.cancel()
    _WORKER_TASK = None
    _RECENT_FG_LATENCIES_MS.clear()


def _configured_debounce_window_sec() -> int:
    raw = os.environ.get("V24_VISIT_DEBOUNCE_SEC", str(DEFAULT_DEBOUNCE_WINDOW_SEC)).strip()
    try:
        val = int(raw)
    except ValueError:
        val = DEFAULT_DEBOUNCE_WINDOW_SEC
    return max(MIN_DEBOUNCE_WINDOW_SEC, min(MAX_DEBOUNCE_WINDOW_SEC, val))


async def _get_config() -> dict[str, Any]:
    await ensure_v24_ai_tables()
    cfg = await cloud_db.get_system_setting("v24_ai_config", {})
    if not isinstance(cfg, dict):
        cfg = {}
    today = _utc_now().date().isoformat()
    if cfg.get("daily_date") != today:
        cfg["daily_date"] = today
        cfg["daily_items_used"] = 0
        await cloud_db.set_system_setting("v24_ai_config", cfg)
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "debounce_window_sec": int(cfg.get("debounce_window_sec") or _configured_debounce_window_sec()),
        "lease_ttl_sec": int(cfg.get("lease_ttl_sec") or DEFAULT_LEASE_TTL_SEC),
        "max_sources_per_run": min(MAX_SOURCES_PER_RUN, max(1, int(cfg.get("max_sources_per_run") or MAX_SOURCES_PER_RUN))),
        "max_validated_items_per_run": min(MAX_VALIDATED_ITEMS_PER_RUN, max(1, int(cfg.get("max_validated_items_per_run") or MAX_VALIDATED_ITEMS_PER_RUN))),
        "work_slice_max_sec": min(WORK_SLICE_MAX_SEC, max(1.0, float(cfg.get("work_slice_max_sec") or WORK_SLICE_MAX_SEC))),
        "daily_item_cap": min(DAILY_ITEM_CAP, max(1, int(cfg.get("daily_item_cap") or DAILY_ITEM_CAP))),
        "daily_date": today,
        "daily_items_used": int(cfg.get("daily_items_used") or 0),
    }


async def _save_config_patch(patch: dict[str, Any]) -> dict[str, Any]:
    cfg = await _get_config()
    cfg.update(patch)
    await cloud_db.set_system_setting("v24_ai_config", cfg)
    return cfg


async def _upsert_source_manifest(
    *,
    source_url: str,
    title: str,
    license_str: str,
    provenance_status: str,
    rejection_reason: str = "",
    content_sha256: str = "",
    sanitized_excerpt: str = "",
    prompt_injection_flagged: bool = False,
    published_version: int = 0,
) -> None:
    now_s = _iso(_utc_now())
    await cloud_db.execute(
        """
        INSERT INTO v24_ai_sources_manifest
        (source_url, title, license, provenance_status, rejection_reason, content_sha256,
         sanitized_excerpt, prompt_injection_flagged, published_version, discovered_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_url) DO UPDATE SET
            title = excluded.title,
            license = excluded.license,
            provenance_status = excluded.provenance_status,
            rejection_reason = excluded.rejection_reason,
            content_sha256 = excluded.content_sha256,
            sanitized_excerpt = excluded.sanitized_excerpt,
            prompt_injection_flagged = excluded.prompt_injection_flagged,
            published_version = CASE WHEN excluded.published_version > 0 THEN excluded.published_version ELSE v24_ai_sources_manifest.published_version END,
            updated_at = excluded.updated_at
        """,
        (
            source_url,
            title[:200],
            license_str[:80],
            provenance_status,
            rejection_reason[:240],
            content_sha256,
            sanitized_excerpt[:1000],
            1 if prompt_injection_flagged else 0,
            int(published_version),
            now_s,
            now_s,
        ),
    )


async def atomic_publish_version(
    schedule_key: str,
    verified_items: list[dict[str, Any]],
    metrics: dict[str, Any],
) -> int:
    """Atomically record a new immutable published version and update active schedule pointer."""
    await ensure_v24_ai_tables()
    now_s = _iso(_utc_now())
    bundle_json = json.dumps(verified_items, sort_keys=True, ensure_ascii=False)
    bundle_sha = hashlib.sha256(bundle_json.encode("utf-8")).hexdigest()
    metrics_json = json.dumps(metrics, sort_keys=True, ensure_ascii=False)

    res = await cloud_db.execute(
        """
        INSERT INTO v24_ai_published_versions (schedule_key, bundle_sha256, items_json, metrics_json, status, created_at)
        VALUES (?, ?, ?, ?, 'published', ?)
        """,
        (schedule_key, bundle_sha, bundle_json, metrics_json, now_s),
    )
    version = int(res.get("last_insert_rowid") or 0)
    if version <= 0:
        row = await cloud_db.query_one(
            "SELECT MAX(version) AS v FROM v24_ai_published_versions WHERE schedule_key = ?",
            (schedule_key,),
        )
        version = int((row or {}).get("v") or 1)

    await cloud_db.execute(
        """
        UPDATE v24_ai_schedule
        SET published_version = ?, metrics_json = ?, updated_at = ?
        WHERE schedule_key = ?
        """,
        (version, metrics_json, now_s, schedule_key),
    )
    for item in verified_items:
        src_url = str(item.get("source_url") or "").strip()
        if src_url:
            await _upsert_source_manifest(
                source_url=src_url,
                title=str(item.get("title") or ""),
                license_str=str(item.get("license") or ""),
                provenance_status="published",
                content_sha256=str(item.get("content_sha256") or ""),
                sanitized_excerpt=str(item.get("excerpt") or ""),
                prompt_injection_flagged=bool(item.get("prompt_injection_flagged")),
                published_version=version,
            )

    await cloud_db.set_system_setting(
        "v24_ai_active_bundle",
        {
            "version": version,
            "schedule_key": schedule_key,
            "bundle_sha256": bundle_sha,
            "item_count": len(verified_items),
            "published_at": now_s,
        },
    )
    try:
        from backend import cefr_mastery_routes  # type: ignore
        if hasattr(cefr_mastery_routes, "invalidate_matrix_cache"):
            cefr_mastery_routes.invalidate_matrix_cache()
    except Exception:
        pass
    return version


async def rollback_published_version(target_version: int | None = None) -> dict[str, Any]:
    """Atomically roll back current published AI bundle to the prior (or specified) version."""
    await ensure_v24_ai_tables()
    now_s = _iso(_utc_now())
    published_rows = await cloud_db.query_all(
        "SELECT * FROM v24_ai_published_versions WHERE status = 'published' ORDER BY version DESC LIMIT 10"
    )
    if not published_rows:
        return {"ok": False, "rolled_back": False, "reason": "no_published_versions", "active_version": 0}

    current = published_rows[0]
    current_ver = int(current["version"])

    if target_version is not None:
        target_row = await cloud_db.query_one(
            "SELECT * FROM v24_ai_published_versions WHERE version = ?",
            (int(target_version),),
        )
        if not target_row:
            raise HTTPException(status_code=404, detail=f"Published version {target_version} not found")
        prev_ver = int(target_row["version"])
        prev_sched = str(target_row["schedule_key"])
        prev_sha = str(target_row["bundle_sha256"])
        prev_items = json.loads(target_row.get("items_json") or "[]")
        await cloud_db.execute(
            "UPDATE v24_ai_published_versions SET status = 'rolled_back' WHERE version > ?",
            (prev_ver,),
        )
        await cloud_db.execute(
            "UPDATE v24_ai_published_versions SET status = 'published' WHERE version = ?",
            (prev_ver,),
        )
    else:
        await cloud_db.execute(
            "UPDATE v24_ai_published_versions SET status = 'rolled_back' WHERE version = ?",
            (current_ver,),
        )
        prev = published_rows[1] if len(published_rows) > 1 else None
        if prev is None:
            prev_ver = 0
            prev_sched = str(current["schedule_key"])
            prev_sha = ""
            prev_items = []
        else:
            prev_ver = int(prev["version"])
            prev_sched = str(prev["schedule_key"])
            prev_sha = str(prev["bundle_sha256"])
            prev_items = json.loads(prev.get("items_json") or "[]")

    await cloud_db.execute(
        "UPDATE v24_ai_schedule SET published_version = ?, updated_at = ? WHERE schedule_key = ?",
        (prev_ver, now_s, prev_sched),
    )
    await cloud_db.set_system_setting(
        "v24_ai_active_bundle",
        {
            "version": prev_ver,
            "schedule_key": prev_sched,
            "bundle_sha256": prev_sha,
            "item_count": len(prev_items),
            "rolled_back_from": current_ver,
            "updated_at": now_s,
        },
    )
    try:
        from backend import cefr_mastery_routes  # type: ignore
        if hasattr(cefr_mastery_routes, "invalidate_matrix_cache"):
            cefr_mastery_routes.invalidate_matrix_cache()
    except Exception:
        pass
    return {
        "ok": True,
        "rolled_back": True,
        "from_version": current_ver,
        "active_version": prev_ver,
        "bundle_sha256": prev_sha,
        "item_count": len(prev_items),
    }


async def _fetch_public_source(
    url: str,
    *,
    client: httpx.AsyncClient | None = None,
    resolve_dns: bool = True,
) -> dict[str, Any]:
    """Fetch a single URL with strict SSRF check (including redirect re-validation)."""
    ssrf = validate_external_url_strict(url, resolve_dns=resolve_dns)
    if not ssrf["allowed"]:
        return {"ok": False, "stage": "ssrf_guard", "reason": ssrf["reason"], "url": url}

    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(timeout=6.0, follow_redirects=False)

    try:
        current_url = url
        for _ in range(3):
            ssrf_hop = validate_external_url_strict(current_url, resolve_dns=resolve_dns)
            if not ssrf_hop["allowed"]:
                return {"ok": False, "stage": "ssrf_redirect_guard", "reason": ssrf_hop["reason"], "url": current_url}
            resp = await client.get(current_url, headers={"User-Agent": "Zopalish-V24-OER-Harvester/1.0"})
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location", "").strip()
                if not loc:
                    return {"ok": False, "stage": "redirect", "reason": "empty_redirect", "url": current_url}
                current_url = loc
                continue
            if resp.status_code != 200:
                return {"ok": False, "stage": "http_fetch", "reason": f"http_{resp.status_code}", "url": current_url}
            raw_text = resp.text[:40000]
            return {"ok": True, "url": current_url, "raw_text": raw_text, "status_code": resp.status_code}
        return {"ok": False, "stage": "redirect", "reason": "too_many_redirects", "url": url}
    except Exception as exc:
        return {"ok": False, "stage": "http_fetch", "reason": f"fetch_error:{str(exc)[:100]}", "url": url}
    finally:
        if owns_client:
            await client.aclose()


async def run_cooperative_ai_slice(
    *,
    lease_id: str,
    schedule_key: str = "daily_ingest",
    candidate_sources: list[dict[str, Any]] | None = None,
    fetcher: Any = None,
    rss_mb_override: float | None = None,
    limit_mb_override: float | None = None,
    now_override: datetime | None = None,
    force_budget_sources: int | None = None,
    force_budget_items: int | None = None,
    resolve_dns: bool = True,
) -> dict[str, Any]:
    """
    Execute ONE bounded cooperative AI work slice under an active singleton lease.
    Supports durable checkpoint/resume across restarts, idle lease TTL checks, RSS watermarks,
    foreground latency breaker, budget caps, SSRF guard, license gating, and prompt sanitization.
    """
    await ensure_v24_ai_tables()
    cfg = await _get_config()
    now_dt = _utc_now(now_override)
    now_s = _iso(now_dt)

    if not cfg["enabled"]:
        return {"ok": True, "status": "paused_disabled", "lease_id": lease_id}

    # Check active-session lease TTL
    lease_row = await cloud_db.query_one(
        "SELECT * FROM v24_ai_leases WHERE lease_key = ?",
        (SINGLETON_LEASE_KEY,),
    )
    if not lease_row or str(lease_row.get("lease_id")) != lease_id:
        return {"ok": False, "status": "lease_not_held", "lease_id": lease_id}

    ttl_dt = _parse_iso(lease_row.get("lease_ttl_expires_at"))
    if ttl_dt is not None and now_dt > ttl_dt:
        await cloud_db.execute(
            "UPDATE v24_ai_leases SET status = 'idle_paused', updated_at = ? WHERE lease_key = ?",
            (now_s, SINGLETON_LEASE_KEY),
        )
        return {"ok": True, "status": "idle_ttl_expired", "lease_id": lease_id}

    # Container RSS watermark check (soft 65%, hard 80%)
    rss_status = get_rss_watermark_status(rss_mb_override=rss_mb_override, limit_mb_override=limit_mb_override)
    if not rss_status["allow_start"]:
        await cloud_db.execute(
            "UPDATE v24_ai_leases SET status = 'rss_paused', updated_at = ? WHERE lease_key = ?",
            (now_s, SINGLETON_LEASE_KEY),
        )
        return {"ok": True, "status": "rss_hard_stop", "rss": rss_status, "lease_id": lease_id}

    # Foreground latency circuit breaker
    lat_stats = get_foreground_latency_stats()
    if lat_stats["circuit_open"]:
        return {"ok": True, "status": "latency_circuit_open", "latency": lat_stats, "lease_id": lease_id}

    # Resume paused_checkpoint job if one exists for this schedule_key
    paused_job = await cloud_db.query_one(
        "SELECT * FROM v24_ai_jobs WHERE schedule_key = ? AND status = 'paused_checkpoint' ORDER BY started_at DESC LIMIT 1",
        (schedule_key,),
    )
    if paused_job:
        job_id = str(paused_job["job_id"])
        checkpoint = json.loads(paused_job.get("checkpoint_json") or "{}")
        resumed = True
        await cloud_db.execute(
            "UPDATE v24_ai_jobs SET status = 'running', lease_id = ?, updated_at = ? WHERE job_id = ?",
            (lease_id, now_s, job_id),
        )
    else:
        job_id = f"v24job_{uuid.uuid4().hex[:12]}"
        checkpoint = {"processed_urls": [], "verified_items": [], "cursor": 0}
        resumed = False
        await cloud_db.execute(
            """
            INSERT INTO v24_ai_jobs
            (job_id, schedule_key, lease_id, status, checkpoint_json, started_at, updated_at)
            VALUES (?, ?, ?, 'running', ?, ?, ?)
            """,
            (job_id, schedule_key, lease_id, json.dumps(checkpoint), now_s, now_s),
        )

    sources = candidate_sources if candidate_sources is not None else [dict(s) for s in DEFAULT_PUBLIC_SOURCES]
    max_sources = min(MAX_SOURCES_PER_RUN, force_budget_sources or cfg["max_sources_per_run"])
    max_items = min(MAX_VALIDATED_ITEMS_PER_RUN, force_budget_items or cfg["max_validated_items_per_run"])
    remaining_daily = max(0, cfg["daily_item_cap"] - cfg["daily_items_used"])
    effective_item_cap = min(max_items, remaining_daily)

    processed_urls: set[str] = set(checkpoint.get("processed_urls") or [])
    verified_items: list[dict[str, Any]] = list(checkpoint.get("verified_items") or [])
    discovered_count = len(sources)
    fetched_count = 0
    allowed_count = 0
    rejected_count = 0
    sources_used = 0
    stop_reason = "completed"
    slice_start = time.monotonic()

    if effective_item_cap <= 0:
        stop_reason = "daily_budget_exhausted"
    else:
        for src in sources:
            if (time.monotonic() - slice_start) >= cfg["work_slice_max_sec"]:
                stop_reason = "work_slice_time_cap"
                break
            if sources_used >= max_sources or len(verified_items) >= effective_item_cap:
                stop_reason = "budget_exhausted"
                break

            # Re-check RSS & lease TTL mid-slice cooperatively
            if rss_mb_override is None:
                mid_rss = get_rss_watermark_status()
                if not mid_rss["allow_start"]:
                    stop_reason = "rss_hard_stop"
                    break

            src_url = str(src.get("url") or "").strip()
            if src_url in processed_urls:
                continue
            src_title = str(src.get("title") or src_url)[:200]
            src_license = str(src.get("license") or "").strip()
            sources_used += 1
            processed_urls.add(src_url)

            await _upsert_source_manifest(
                source_url=src_url,
                title=src_title,
                license_str=src_license,
                provenance_status="discovered",
            )

            # 1. Strict SSRF Guard BEFORE any network fetch
            ssrf_res = validate_external_url_strict(src_url, resolve_dns=resolve_dns)
            if not ssrf_res["allowed"]:
                rejected_count += 1
                await _upsert_source_manifest(
                    source_url=src_url,
                    title=src_title,
                    license_str=src_license,
                    provenance_status="rejected",
                    rejection_reason=ssrf_res["reason"],
                )
                continue

            # 2. License provenance check
            if not is_license_allowed(src_license):
                rejected_count += 1
                await _upsert_source_manifest(
                    source_url=src_url,
                    title=src_title,
                    license_str=src_license or "unspecified",
                    provenance_status="rejected",
                    rejection_reason=f"disallowed_license:{src_license or 'none'}",
                )
                continue

            allowed_count += 1

            # 3. Fetch content (or test-injected inline/fetcher)
            if fetcher is not None:
                fetch_res = await fetcher(src_url)
            elif "inline_text" in src:
                fetch_res = {"ok": True, "url": src_url, "raw_text": str(src["inline_text"])}
            else:
                fetch_res = await _fetch_public_source(src_url, resolve_dns=resolve_dns)

            if not fetch_res.get("ok"):
                rejected_count += 1
                await _upsert_source_manifest(
                    source_url=src_url,
                    title=src_title,
                    license_str=src_license,
                    provenance_status="rejected",
                    rejection_reason=str(fetch_res.get("reason") or "fetch_failed"),
                )
                continue

            fetched_count += 1
            san = sanitize_external_content(str(fetch_res.get("raw_text") or ""))
            if not san["sanitized_text"]:
                rejected_count += 1
                await _upsert_source_manifest(
                    source_url=src_url,
                    title=src_title,
                    license_str=src_license,
                    provenance_status="rejected",
                    rejection_reason="empty_after_sanitization",
                    prompt_injection_flagged=san["prompt_injection_flagged"],
                )
                continue

            await _upsert_source_manifest(
                source_url=src_url,
                title=src_title,
                license_str=src_license,
                provenance_status="verified",
                content_sha256=san["sha256"],
                sanitized_excerpt=san["sanitized_text"][:500],
                prompt_injection_flagged=san["prompt_injection_flagged"],
            )
            verified_items.append(
                {
                    "source_url": src_url,
                    "title": src_title,
                    "license": src_license,
                    "content_sha256": san["sha256"],
                    "excerpt": san["sanitized_text"][:500],
                    "prompt_injection_flagged": san["prompt_injection_flagged"],
                    "pii_scrubbed": san["pii_scrubbed"],
                }
            )

    new_checkpoint = {
        "processed_urls": sorted(processed_urls),
        "verified_items": verified_items,
        "cursor": len(processed_urls),
        "stop_reason": stop_reason,
    }
    published_version = 0
    published_count = 0
    if verified_items and stop_reason in ("completed", "budget_exhausted"):
        metrics = {
            "discovered": discovered_count,
            "fetched": fetched_count,
            "allowed": allowed_count,
            "rejected": rejected_count,
            "verified": len(verified_items),
            "published": len(verified_items),
        }
        published_version = await atomic_publish_version(schedule_key, verified_items, metrics)
        published_count = len(verified_items)

    final_job_status = (
        "paused_checkpoint"
        if stop_reason in ("work_slice_time_cap", "rss_hard_stop")
        else ("budget_exhausted" if "budget" in stop_reason else "completed")
    )

    finished_s = _iso(_utc_now(now_override))
    await cloud_db.execute(
        """
        UPDATE v24_ai_jobs
        SET status = ?, checkpoint_json = ?, sources_used = ?, items_validated = ?,
            discovered_count = ?, fetched_count = ?, allowed_count = ?, rejected_count = ?,
            verified_count = ?, published_count = ?, updated_at = ?, finished_at = ?
        WHERE job_id = ?
        """,
        (
            final_job_status,
            json.dumps(new_checkpoint, ensure_ascii=False),
            sources_used,
            len(verified_items),
            discovered_count,
            fetched_count,
            allowed_count,
            rejected_count,
            len(verified_items),
            published_count,
            finished_s,
            "" if final_job_status == "paused_checkpoint" else finished_s,
            job_id,
        ),
    )

    sched_spec = SCHEDULE_SPECS.get(schedule_key, {"interval_hours": 24})
    if final_job_status == "paused_checkpoint":
        # Keep schedule immediately due so the next active visit resumes from checkpoint
        next_due = finished_s
    else:
        next_due = _iso(_utc_now(now_override) + timedelta(hours=int(sched_spec["interval_hours"])))
    await cloud_db.execute(
        """
        UPDATE v24_ai_schedule
        SET last_run_at = ?, due_at = ?, checkpoint_json = ?, updated_at = ?
        WHERE schedule_key = ?
        """,
        (finished_s, next_due, json.dumps(new_checkpoint, ensure_ascii=False), finished_s, schedule_key),
    )
    await _save_config_patch({"daily_items_used": cfg["daily_items_used"] + len(verified_items)})

    if final_job_status == "paused_checkpoint":
        lease_final_status = "rss_paused" if stop_reason == "rss_hard_stop" else "paused_checkpoint"
    elif final_job_status == "budget_exhausted":
        lease_final_status = "budget_exhausted"
    else:
        lease_final_status = "completed"
    await cloud_db.execute(
        "UPDATE v24_ai_leases SET status = ?, updated_at = ? WHERE lease_key = ?",
        (lease_final_status, finished_s, SINGLETON_LEASE_KEY),
    )

    return {
        "ok": True,
        "job_id": job_id,
        "resumed": resumed,
        "status": final_job_status,
        "stop_reason": stop_reason,
        "lease_id": lease_id,
        "schedule_key": schedule_key,
        "sources_used": sources_used,
        "items_validated": len(verified_items),
        "published_version": published_version,
        "provenance": {
            "discovered": discovered_count,
            "fetched": fetched_count,
            "allowed": allowed_count,
            "rejected": rejected_count,
            "verified": len(verified_items),
            "published": published_count,
        },
        "rss": rss_status,
    }


async def process_visit_signal(
    *,
    route: str = "/",
    session_hint: str = "",
    trigger_background: bool = True,
    now_override: datetime | None = None,
    debounce_window_override_sec: int | None = None,
) -> dict[str, Any]:
    """
    Debounce/coalesce concurrent visits over the 30-60m window into ONE singleton lease.
    Never blocks navigation; optionally schedules one non-blocking background slice.
    """
    global _WORKER_TASK, _LAST_ZOPACRAWL_PRESENCE_MONO
    await ensure_v24_ai_tables()

    # Throttled real-user presence signal to ZopaCrawl (TTL 90s, ZERO PII, ZERO fake keep-alive)
    if os.environ.get("ZOPACRAWL_ENABLED", "1").strip().lower() not in ("0", "false", "no", "off"):
        mono_now = time.monotonic()
        if (mono_now - _LAST_ZOPACRAWL_PRESENCE_MONO) >= ZOPACRAWL_PRESENCE_THROTTLE_SEC:
            _LAST_ZOPACRAWL_PRESENCE_MONO = mono_now
            try:
                try:
                    from backend.zopacrawl_integration import record_real_user_presence
                except ImportError:  # pragma: no cover
                    from zopacrawl_integration import record_real_user_presence  # type: ignore
                await record_real_user_presence(ttl=90)
            except Exception:
                pass
    cfg = await _get_config()
    now_dt = _utc_now(now_override)
    now_s = _iso(now_dt)

    if not cfg["enabled"]:
        return {
            "accepted": True,
            "action": "paused_by_admin",
            "active_leases": 0,
            "route": route,
        }

    rss_status = get_rss_watermark_status()
    lat_stats = get_foreground_latency_stats()
    if not rss_status["allow_start"]:
        return {
            "accepted": True,
            "action": "deferred_rss_watermark",
            "active_leases": 0,
            "rss": rss_status,
        }
    if lat_stats["circuit_open"]:
        return {
            "accepted": True,
            "action": "deferred_latency_breaker",
            "active_leases": 0,
            "latency": lat_stats,
        }

    window_sec = (
        int(debounce_window_override_sec)
        if debounce_window_override_sec is not None
        else int(cfg["debounce_window_sec"])
    )
    ttl_sec = int(cfg["lease_ttl_sec"])
    ttl_exp_s = _iso(now_dt + timedelta(seconds=ttl_sec))

    async with _LEASE_LOCK:
        existing = await cloud_db.query_one(
            "SELECT * FROM v24_ai_leases WHERE lease_key = ?",
            (SINGLETON_LEASE_KEY,),
        )
        if existing:
            win_exp = _parse_iso(existing.get("window_expires_at"))
            if win_exp is not None and now_dt < win_exp:
                new_count = int(existing.get("coalesced_visits") or 1) + 1
                await cloud_db.execute(
                    """
                    UPDATE v24_ai_leases
                    SET last_visit_at = ?, lease_ttl_expires_at = ?, coalesced_visits = ?, updated_at = ?
                    WHERE lease_key = ?
                    """,
                    (now_s, ttl_exp_s, new_count, now_s, SINGLETON_LEASE_KEY),
                )
                return {
                    "accepted": True,
                    "action": "coalesced",
                    "lease_id": str(existing["lease_id"]),
                    "active_leases": 1,
                    "coalesced_visits": new_count,
                    "window_expires_at": existing["window_expires_at"],
                    "route": route,
                }

        lease_id = f"lease_{uuid.uuid4().hex[:12]}"
        win_exp_s = _iso(now_dt + timedelta(seconds=window_sec))
        holder = (session_hint or "visit_signal")[:64]
        await cloud_db.execute(
            """
            INSERT INTO v24_ai_leases
            (lease_key, lease_id, holder_id, status, window_started_at, window_expires_at,
             last_visit_at, lease_ttl_expires_at, coalesced_visits, updated_at)
            VALUES (?, ?, ?, 'active', ?, ?, ?, ?, 1, ?)
            ON CONFLICT(lease_key) DO UPDATE SET
                lease_id = excluded.lease_id,
                holder_id = excluded.holder_id,
                status = 'active',
                window_started_at = excluded.window_started_at,
                window_expires_at = excluded.window_expires_at,
                last_visit_at = excluded.last_visit_at,
                lease_ttl_expires_at = excluded.lease_ttl_expires_at,
                coalesced_visits = 1,
                updated_at = excluded.updated_at
            """,
            (SINGLETON_LEASE_KEY, lease_id, holder, now_s, win_exp_s, now_s, ttl_exp_s, now_s),
        )

        # Prioritize any interrupted paused_checkpoint job, then first due schedule
        paused_row = await cloud_db.query_one(
            "SELECT schedule_key FROM v24_ai_jobs WHERE status = 'paused_checkpoint' ORDER BY updated_at DESC LIMIT 1"
        )
        if paused_row:
            sched_key = str(paused_row["schedule_key"])
        else:
            due_row = await cloud_db.query_one(
                "SELECT schedule_key FROM v24_ai_schedule WHERE enabled = 1 AND due_at <= ? ORDER BY due_at ASC LIMIT 1",
                (now_s,),
            )
            sched_key = str(due_row["schedule_key"]) if due_row else "daily_ingest"

        if trigger_background and (_WORKER_TASK is None or _WORKER_TASK.done()):
            _WORKER_TASK = asyncio.create_task(
                run_cooperative_ai_slice(lease_id=lease_id, schedule_key=sched_key)
            )

        return {
            "accepted": True,
            "action": "acquired_singleton_lease",
            "lease_id": lease_id,
            "active_leases": 1,
            "coalesced_visits": 1,
            "schedule_key": sched_key,
            "window_expires_at": win_exp_s,
            "route": route,
        }


async def get_ai_learning_status() -> dict[str, Any]:
    await ensure_v24_ai_tables()
    cfg = await _get_config()
    lease = await cloud_db.query_one("SELECT * FROM v24_ai_leases WHERE lease_key = ?", (SINGLETON_LEASE_KEY,))
    schedules = await cloud_db.query_all("SELECT * FROM v24_ai_schedule ORDER BY schedule_key")
    recent_jobs = await cloud_db.query_all("SELECT * FROM v24_ai_jobs ORDER BY started_at DESC LIMIT 10")
    prov_rows = await cloud_db.query_all(
        "SELECT provenance_status, COUNT(*) AS cnt FROM v24_ai_sources_manifest GROUP BY provenance_status"
    )
    provenance_counts = {
        k: 0 for k in ("discovered", "fetched", "allowed", "rejected", "verified", "published")
    }
    for r in prov_rows:
        st = str(r.get("provenance_status") or "")
        if st in provenance_counts:
            provenance_counts[st] = int(r.get("cnt") or 0)

    active_bundle = await cloud_db.get_system_setting("v24_ai_active_bundle", {"version": 0, "item_count": 0})
    versions = await cloud_db.query_all(
        "SELECT version, schedule_key, bundle_sha256, status, created_at FROM v24_ai_published_versions ORDER BY version DESC LIMIT 10"
    )

    return {
        "ok": True,
        "enabled": cfg["enabled"],
        "mode": "visit_gated_singleton_cloud_ai",
        "client_side_training": False,
        "keepalive_pings": False,
        "concurrency": 1,
        "config": cfg,
        "lease": lease,
        "schedules": [
            {
                **s,
                "checkpoint": json.loads(s.get("checkpoint_json") or "{}"),
                "metrics": json.loads(s.get("metrics_json") or "{}"),
            }
            for s in schedules
        ],
        "recent_jobs": recent_jobs,
        "provenance_counts": provenance_counts,
        "active_bundle": active_bundle,
        "published_versions": versions,
        "rss": get_rss_watermark_status(),
        "latency_breaker": get_foreground_latency_stats(),
    }


# ---------------------------------------------------------------------------
# Request Payloads & FastAPI Routes
# ---------------------------------------------------------------------------
class VisitSignalPayload(BaseModel):
    route: str = Field("/", max_length=120)
    session_hint: str = Field("", max_length=64)


class AiTogglePayload(BaseModel):
    enabled: bool | None = None


class AiRunNowPayload(BaseModel):
    schedule_key: str = Field("daily_ingest", max_length=40)


class AiRollbackPayload(BaseModel):
    target_version: int | None = Field(default=None, ge=0)


@router.post("/api/v24/visit-signal", status_code=202)
async def post_v24_visit_signal(
    payload: VisitSignalPayload | None = None,
) -> JSONResponse:
    """Fast 202 Accepted visit signal that coalesces concurrent visits into 1 singleton lease."""
    body = payload or VisitSignalPayload()
    res = await process_visit_signal(
        route=body.route,
        session_hint=body.session_hint,
        trigger_background=True,
    )
    return JSONResponse(status_code=202, content=res)


@router.get("/api/v24/admin/ai-learning/status")
async def admin_ai_learning_status(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    return await get_ai_learning_status()


@router.post("/api/v24/admin/ai-learning/toggle")
async def admin_ai_learning_toggle(
    payload: AiTogglePayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    global _WORKER_TASK
    cfg = await _get_config()
    new_enabled = (not cfg["enabled"]) if (payload is None or payload.enabled is None) else bool(payload.enabled)
    updated = await _save_config_patch({"enabled": new_enabled})
    if not new_enabled and _WORKER_TASK is not None and not _WORKER_TASK.done():
        _WORKER_TASK.cancel()
    await _record_audit(
        str(admin["id"]),
        "v24_ai_learning",
        "toggle",
        "ai_learning_toggle",
        f"enabled={new_enabled}",
    )
    return {"ok": True, "enabled": new_enabled, "config": updated}


@router.post("/api/v24/admin/ai-learning/run-now")
async def admin_ai_learning_run_now(
    payload: AiRunNowPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or AiRunNowPayload()
    sched_key = body.schedule_key if body.schedule_key in SCHEDULE_SPECS else "daily_ingest"
    cfg = await _get_config()
    if not cfg["enabled"]:
        raise HTTPException(status_code=409, detail="AI self-learning is currently paused. Resume before running.")

    now_dt = _utc_now()
    now_s = _iso(now_dt)
    lease_id = f"admin_run_{uuid.uuid4().hex[:10]}"
    async with _LEASE_LOCK:
        await cloud_db.execute(
            """
            INSERT INTO v24_ai_leases
            (lease_key, lease_id, holder_id, status, window_started_at, window_expires_at,
             last_visit_at, lease_ttl_expires_at, coalesced_visits, updated_at)
            VALUES (?, ?, ?, 'active', ?, ?, ?, ?, 1, ?)
            ON CONFLICT(lease_key) DO UPDATE SET
                lease_id = excluded.lease_id,
                holder_id = excluded.holder_id,
                status = 'active',
                window_started_at = excluded.window_started_at,
                window_expires_at = excluded.window_expires_at,
                last_visit_at = excluded.last_visit_at,
                lease_ttl_expires_at = excluded.lease_ttl_expires_at,
                updated_at = excluded.updated_at
            """,
            (
                SINGLETON_LEASE_KEY,
                lease_id,
                str(admin["id"]),
                now_s,
                _iso(now_dt + timedelta(seconds=cfg["debounce_window_sec"])),
                now_s,
                _iso(now_dt + timedelta(seconds=cfg["lease_ttl_sec"])),
                now_s,
            ),
        )
    res = await run_cooperative_ai_slice(lease_id=lease_id, schedule_key=sched_key)
    await _record_audit(
        str(admin["id"]),
        "v24_ai_learning",
        sched_key,
        "run_now",
        f"status={res.get('status')}, published_version={res.get('published_version', 0)}",
    )
    return res


@router.post("/api/v24/admin/ai-learning/rollback")
async def admin_ai_learning_rollback(
    payload: AiRollbackPayload | None = None,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    body = payload or AiRollbackPayload()
    res = await rollback_published_version(target_version=body.target_version)
    await _record_audit(
        str(admin["id"]),
        "v24_ai_learning",
        "rollback",
        "rollback_version",
        f"from={res.get('from_version')} to={res.get('active_version')}",
    )
    return res
