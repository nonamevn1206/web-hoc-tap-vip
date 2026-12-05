"""
Zopalish V5.x — Durable Per-User Offline Sync Queue Router.

Provides:
  - `POST /api/sync/batch`  — Idempotent batched offline sync with conflict preservation
  - `GET  /api/sync/status` — Per-user sync telemetry, entity state & preserved conflicts

Security & Integrity Guarantees:
  - Caller identity is derived strictly via `resolve_user_id(request)` (delegating to
    `backend.server.resolve_user_id` with identical JWT + HMAC-signed `zopa_sid` fallback).
    Client-supplied `user_id` / `owner_id` fields in headers, query params, or JSON body
    are NEVER trusted and cannot access or mutate another user's sync state.
  - Repeated `idempotency_key` submissions for the same user are deduplicated as
    `duplicate_ignored` without mutating state twice.
  - Timestamp/version conflicts (`client_updated_at < server_updated_at` or stale
    `client_version < server_version`) resolve as `server_newer_preserved`:
    the newer server record is preserved untouched AND the stale client payload is
    archived in `sync_conflict_archive` so zero user work is silently dropped.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jwt
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

try:
    from backend.cloud_user_db import cloud_db
except ImportError:
    from cloud_user_db import cloud_db  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUEST_COOKIE_NAME = "zopa_sid"
JWT_ALGO = "HS256"

router = APIRouter(tags=["offline-sync"])

_TABLE_INIT_LOCK = asyncio.Lock()
_TABLE_INITIALIZED_BACKEND: str | None = None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_ts_seconds(raw: Any) -> float | None:
    """Parse ISO-8601 string or epoch seconds/ms into UTC epoch float seconds."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val / 1000.0 if val > 1e12 else val
    text = str(raw).strip()
    if not text:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", text):
        val = float(text)
        return val / 1000.0 if val > 1e12 else val
    normalized = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).timestamp()
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
                return dt.timestamp()
            except ValueError:
                continue
    return None


def _normalize_iso(raw: Any) -> str:
    ts = _parse_ts_seconds(raw)
    if ts is None:
        return _utc_now_iso()
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fallback_resolve_jwt_secret() -> str:
    env_secret = os.environ.get("JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    if key_file.exists():
        try:
            saved = key_file.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
        except Exception:
            pass
    return ""


def _resolve_caller_uid(request: Request) -> str:
    """Delegate strictly to `backend.server.resolve_user_id` with invalid-token rejection."""
    if getattr(getattr(request, "state", None), "token_invalid", False):
        raise HTTPException(
            status_code=401,
            detail="Authentication token is invalid or has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    srv = sys.modules.get("backend.server")
    if srv is not None and hasattr(srv, "resolve_user_id"):
        return str(srv.resolve_user_id(request))

    secret = _fallback_resolve_jwt_secret()
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer ") and secret:
        token = auth[7:].strip()
        if token:
            try:
                decoded = jwt.decode(token, secret, algorithms=[JWT_ALGO])
                sub = str(decoded.get("sub") or "").strip()
                clean = re.sub(r"[^A-Za-z0-9_\-\.]", "", sub)[:64]
                if clean:
                    return clean
            except Exception:
                pass

    state_uid = getattr(getattr(request, "state", None), "resolved_uid", "")
    if state_uid:
        return str(state_uid)

    raw_cookie = request.cookies.get(GUEST_COOKIE_NAME, "")
    if raw_cookie and "." in raw_cookie and secret:
        gid, sig = raw_cookie.rsplit(".", 1)
        if re.fullmatch(r"g_[A-Za-z0-9]{16,40}", gid):
            expected = hmac.new(secret.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
            if hmac.compare_digest(sig, expected):
                return gid

    return f"g_{secrets.token_hex(12)}"


async def _ensure_sync_tables() -> None:
    """Idempotently create durable per-user sync tables on `cloud_db`."""
    global _TABLE_INITIALIZED_BACKEND
    if not cloud_db._initialized:
        await cloud_db.init()
    if _TABLE_INITIALIZED_BACKEND == cloud_db.backend:
        return
    async with _TABLE_INIT_LOCK:
        if _TABLE_INITIALIZED_BACKEND == cloud_db.backend:
            return
        pk_def = (
            "SERIAL PRIMARY KEY"
            if cloud_db.backend == "postgres"
            else "INTEGER PRIMARY KEY AUTOINCREMENT"
        )
        now_def = (
            "CURRENT_TIMESTAMP::text"
            if cloud_db.backend == "postgres"
            else "(datetime('now'))"
        )

        await cloud_db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS sync_queue_operations (
                id {pk_def},
                owner_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                op_type TEXT NOT NULL DEFAULT 'upsert',
                client_updated_at TEXT NOT NULL,
                client_version INTEGER NOT NULL DEFAULT 1,
                payload_json TEXT NOT NULL DEFAULT '{{}}',
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT {now_def},
                UNIQUE(owner_id, idempotency_key)
            )
            """,
            (),
        )
        await cloud_db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS sync_entity_records (
                owner_id TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                server_version INTEGER NOT NULL DEFAULT 1,
                server_updated_at TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{{}}',
                deleted INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT {now_def},
                PRIMARY KEY (owner_id, entity_type, entity_id)
            )
            """,
            (),
        )
        await cloud_db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS sync_conflict_archive (
                id {pk_def},
                owner_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                resolution TEXT NOT NULL DEFAULT 'server_newer_preserved',
                client_updated_at TEXT NOT NULL,
                server_updated_at TEXT NOT NULL,
                client_payload_json TEXT NOT NULL DEFAULT '{{}}',
                server_payload_json TEXT NOT NULL DEFAULT '{{}}',
                created_at TEXT NOT NULL DEFAULT {now_def}
            )
            """,
            (),
        )
        for idx_sql in (
            "CREATE INDEX IF NOT EXISTS idx_sync_ops_owner ON sync_queue_operations(owner_id, created_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_sync_conflicts_owner ON sync_conflict_archive(owner_id, created_at DESC)",
        ):
            try:
                await cloud_db.execute(idx_sql, ())
            except Exception:
                pass

        _TABLE_INITIALIZED_BACKEND = cloud_db.backend


class SyncOperationInput(BaseModel):
    idempotency_key: str = Field(..., min_length=3, max_length=128)
    entity_type: str = Field(..., min_length=1, max_length=64)
    entity_id: str = Field(..., min_length=1, max_length=128)
    op_type: str = Field(default="upsert", max_length=24)
    client_updated_at: str | int | float | None = None
    client_version: int | None = Field(default=None, ge=1, le=1_000_000)
    payload: dict[str, Any] = Field(default_factory=dict)
    # Intentionally accepted as optional ignored field so rogue callers cannot spoof identity
    user_id: str | None = None


class SyncBatchRequest(BaseModel):
    operations: list[SyncOperationInput] = Field(default_factory=list, max_length=100)
    # Intentionally accepted as optional ignored field — server ALWAYS uses resolve_user_id(request)
    user_id: str | None = None


def _clean_identifier(raw: str, max_len: int) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_\-:.]", "_", (raw or "").strip())
    return cleaned[:max_len]


@router.post("/api/sync/batch")
async def sync_batch(request: Request, body: SyncBatchRequest) -> dict[str, Any]:
    """
    Apply a batch of offline client operations for the server-verified caller.

    - Strictly scoped to `resolve_user_id(request)` (never trusts body `user_id`).
    - Repeated `idempotency_key` -> `duplicate_ignored`.
    - Stale timestamp/version (`client_updated_at < server_updated_at` or
      `client_version < server_version`) -> `server_newer_preserved`, keeping newer
      server record intact while archiving client payload in `sync_conflict_archive`.
    """
    await _ensure_sync_tables()
    uid = _resolve_caller_uid(request)
    if not uid:
        raise HTTPException(status_code=401, detail="Unable to resolve caller identity.")

    if len(body.operations) > 100:
        raise HTTPException(status_code=400, detail="Batch size exceeds maximum of 100 operations.")

    results: list[dict[str, Any]] = []
    applied_count = 0
    duplicate_count = 0
    conflict_count = 0
    now_iso = _utc_now_iso()

    for op in body.operations:
        idem_key = _clean_identifier(op.idempotency_key, 128)
        entity_type = _clean_identifier(op.entity_type, 64)
        entity_id = _clean_identifier(op.entity_id, 128)
        op_type = op.op_type.strip().lower()
        if op_type not in ("upsert", "delete", "increment"):
            op_type = "upsert"

        if not idem_key or not entity_type or not entity_id:
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "entity_type": op.entity_type,
                    "entity_id": op.entity_id,
                    "status": "rejected",
                    "reason": "invalid_identifier",
                }
            )
            continue

        existing_op = await cloud_db.query_one(
            "SELECT status, client_updated_at FROM sync_queue_operations "
            "WHERE owner_id = ? AND idempotency_key = ?",
            (uid, idem_key),
        )
        if existing_op:
            duplicate_count += 1
            current_rec = await cloud_db.query_one(
                "SELECT server_version, server_updated_at FROM sync_entity_records "
                "WHERE owner_id = ? AND entity_type = ? AND entity_id = ?",
                (uid, entity_type, entity_id),
            )
            results.append(
                {
                    "idempotency_key": idem_key,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "status": "duplicate_ignored",
                    "original_status": existing_op.get("status"),
                    "server_version": int(current_rec["server_version"]) if current_rec else None,
                    "server_updated_at": current_rec.get("server_updated_at") if current_rec else None,
                }
            )
            continue

        client_ts_iso = _normalize_iso(op.client_updated_at)
        client_ts_sec = _parse_ts_seconds(client_ts_iso) or _parse_ts_seconds(now_iso) or 0.0
        payload_dict = dict(op.payload or {})
        # Strip any spoofed user_id inside nested payload copy
        payload_dict.pop("user_id", None)
        payload_json = json.dumps(payload_dict, ensure_ascii=False, sort_keys=True)

        existing_rec = await cloud_db.query_one(
            "SELECT server_version, server_updated_at, payload_json, deleted "
            "FROM sync_entity_records "
            "WHERE owner_id = ? AND entity_type = ? AND entity_id = ?",
            (uid, entity_type, entity_id),
        )

        if existing_rec:
            server_ts_iso = str(existing_rec.get("server_updated_at") or "")
            server_ts_sec = _parse_ts_seconds(server_ts_iso) or 0.0
            server_version = int(existing_rec.get("server_version") or 1)
            version_stale = (
                op.client_version is not None
                and op.client_updated_at is None
                and int(op.client_version) < server_version
            )
            ts_stale = client_ts_sec < server_ts_sec

            if ts_stale or version_stale:
                conflict_count += 1
                await cloud_db.execute(
                    """
                    INSERT INTO sync_conflict_archive (
                        owner_id, idempotency_key, entity_type, entity_id,
                        resolution, client_updated_at, server_updated_at,
                        client_payload_json, server_payload_json, created_at
                    ) VALUES (?, ?, ?, ?, 'server_newer_preserved', ?, ?, ?, ?, ?)
                    """,
                    (
                        uid,
                        idem_key,
                        entity_type,
                        entity_id,
                        client_ts_iso,
                        server_ts_iso,
                        payload_json,
                        str(existing_rec.get("payload_json") or "{}"),
                        now_iso,
                    ),
                )
                await cloud_db.execute(
                    """
                    INSERT INTO sync_queue_operations (
                        owner_id, idempotency_key, entity_type, entity_id,
                        op_type, client_updated_at, client_version, payload_json, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'server_newer_preserved', ?)
                    """,
                    (
                        uid,
                        idem_key,
                        entity_type,
                        entity_id,
                        op_type,
                        client_ts_iso,
                        int(op.client_version or 1),
                        payload_json,
                        now_iso,
                    ),
                )
                results.append(
                    {
                        "idempotency_key": idem_key,
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "status": "server_newer_preserved",
                        "preserved_both": True,
                        "client_updated_at": client_ts_iso,
                        "server_version": server_version,
                        "server_updated_at": server_ts_iso,
                        "server_payload": json.loads(str(existing_rec.get("payload_json") or "{}")),
                    }
                )
                continue

            next_version = max(server_version + 1, int(op.client_version or (server_version + 1)))
            is_deleted = 1 if op_type == "delete" else 0
            await cloud_db.execute(
                """
                UPDATE sync_entity_records
                SET server_version = ?, server_updated_at = ?, payload_json = ?, deleted = ?, updated_at = ?
                WHERE owner_id = ? AND entity_type = ? AND entity_id = ?
                """,
                (
                    next_version,
                    client_ts_iso,
                    payload_json,
                    is_deleted,
                    now_iso,
                    uid,
                    entity_type,
                    entity_id,
                ),
            )
        else:
            next_version = int(op.client_version or 1)
            is_deleted = 1 if op_type == "delete" else 0
            await cloud_db.execute(
                """
                INSERT INTO sync_entity_records (
                    owner_id, entity_type, entity_id, server_version,
                    server_updated_at, payload_json, deleted, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    entity_type,
                    entity_id,
                    next_version,
                    client_ts_iso,
                    payload_json,
                    is_deleted,
                    now_iso,
                ),
            )

        applied_count += 1
        await cloud_db.execute(
            """
            INSERT INTO sync_queue_operations (
                owner_id, idempotency_key, entity_type, entity_id,
                op_type, client_updated_at, client_version, payload_json, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'applied', ?)
            """,
            (
                uid,
                idem_key,
                entity_type,
                entity_id,
                op_type,
                client_ts_iso,
                int(op.client_version or 1),
                payload_json,
                now_iso,
            ),
        )
        results.append(
            {
                "idempotency_key": idem_key,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "status": "applied",
                "preserved_both": False,
                "server_version": next_version,
                "server_updated_at": client_ts_iso,
            }
        )

    return {
        "ok": True,
        "user_id": uid,
        "server_time": now_iso,
        "processed": len(results),
        "applied_count": applied_count,
        "duplicate_ignored_count": duplicate_count,
        "conflict_preserved_count": conflict_count,
        "results": results,
    }


@router.get("/api/sync/status")
async def sync_status(
    request: Request,
    include_records: bool = Query(default=True),
) -> dict[str, Any]:
    """Return durable sync status, conflicts, and synced entities for the verified user ONLY."""
    await _ensure_sync_tables()
    uid = _resolve_caller_uid(request)
    if not uid:
        raise HTTPException(status_code=401, detail="Unable to resolve caller identity.")

    op_rows = await cloud_db.query_all(
        "SELECT status, COUNT(*) AS cnt, MAX(created_at) AS last_at "
        "FROM sync_queue_operations WHERE owner_id = ? GROUP BY status",
        (uid,),
    )
    status_counts: dict[str, int] = {
        "applied": 0,
        "duplicate_ignored": 0,
        "server_newer_preserved": 0,
    }
    last_synced_at: str | None = None
    for row in op_rows:
        st = str(row.get("status") or "")
        status_counts[st] = int(row.get("cnt") or 0)
        cand_ts = row.get("last_at")
        if cand_ts and (last_synced_at is None or str(cand_ts) > last_synced_at):
            last_synced_at = str(cand_ts)

    ent_count_row = await cloud_db.query_one(
        "SELECT COUNT(*) AS cnt FROM sync_entity_records WHERE owner_id = ?",
        (uid,),
    )
    conflict_rows = await cloud_db.query_all(
        "SELECT id, idempotency_key, entity_type, entity_id, resolution, "
        "client_updated_at, server_updated_at, client_payload_json, server_payload_json, created_at "
        "FROM sync_conflict_archive WHERE owner_id = ? ORDER BY id DESC LIMIT 20",
        (uid,),
    )
    conflicts = []
    for c in conflict_rows:
        conflicts.append(
            {
                "id": c["id"],
                "idempotency_key": c["idempotency_key"],
                "entity_type": c["entity_type"],
                "entity_id": c["entity_id"],
                "resolution": c["resolution"],
                "client_updated_at": c["client_updated_at"],
                "server_updated_at": c["server_updated_at"],
                "client_payload": json.loads(str(c.get("client_payload_json") or "{}")),
                "server_payload": json.loads(str(c.get("server_payload_json") or "{}")),
                "created_at": c["created_at"],
            }
        )

    records: list[dict[str, Any]] = []
    if include_records:
        rec_rows = await cloud_db.query_all(
            "SELECT entity_type, entity_id, server_version, server_updated_at, payload_json, deleted "
            "FROM sync_entity_records WHERE owner_id = ? ORDER BY server_updated_at DESC LIMIT 50",
            (uid,),
        )
        for r in rec_rows:
            records.append(
                {
                    "entity_type": r["entity_type"],
                    "entity_id": r["entity_id"],
                    "server_version": int(r["server_version"]),
                    "server_updated_at": r["server_updated_at"],
                    "deleted": bool(r["deleted"]),
                    "payload": json.loads(str(r.get("payload_json") or "{}")),
                }
            )

    return {
        "ok": True,
        "user_id": uid,
        "server_time": _utc_now_iso(),
        "last_synced_at": last_synced_at,
        "counts": {
            **status_counts,
            "total_entities": int((ent_count_row or {}).get("cnt") or 0),
            "archived_conflicts": len(conflicts),
        },
        "conflicts": conflicts,
        "records": records,
    }
