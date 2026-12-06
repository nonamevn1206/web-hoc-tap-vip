"""
Zopalish V5.7 — Strict Server-Side RBAC, Learner Settings Sanitization & Admin Console API.

Owned module exporting:
  - `router`: FastAPI APIRouter for `/api/admin/*` endpoints
  - `require_admin_strict(request)`: strict JWT/cookie DB-backed admin guard (401 vs 403)
  - `sanitize_learner_settings_payload(payload, is_admin)`: strict learner-only allowlist
"""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.cloud_user_db import cloud_db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JWT_ALGO = "HS256"
SESSION_COOKIE_NAMES = ("zopa_auth", "zopa_session", "zopa_token", "access_token")
GUEST_COOKIE_NAME = "zopa_sid"

PRIMARY_OWNER_ADMIN_EMAIL = (
    os.environ.get("ZOPALISH_ADMIN_EMAIL", "").strip()
    or "Primary Owner Admin (env ZOPALISH_ADMIN_EMAIL)"
)
SELECTED_GDRIVE_OWNER_EMAIL = (
    os.environ.get("ZOPALISH_GDRIVE_OWNER_EMAIL", "").strip()
    or "Selected Drive Owner (env ZOPALISH_GDRIVE_OWNER_EMAIL)"
)
CEFR_ORDERED_BUCKETS: tuple[str, ...] = ("PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2")

router = APIRouter(tags=["admin-console"])

_AUDIT_TABLE_LOCK = asyncio.Lock()
_AUDIT_TABLE_BACKEND: str | None = None

# Strict learner-only settings allowlist
LEARNER_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "display_name",
        "avatar",
        "age_profile",
        "grade",
        "accent",
        "theme",
        "font_scale",
        "reduced_motion",
        "daily_goal",
        "notifications",
        "privacy",
        "language",
    }
)

TECHNICAL_SETTING_KEYS: frozenset[str] = frozenset(
    {
        "ai_provider",
        "provider",
        "ollama_url",
        "ollama_model",
        "groq_api_key",
        "groq_model",
        "openrouter_api_key",
        "openrouter_model",
        "hf_api_key",
        "hf_model",
        "gemini_api_key",
        "gemini_model",
        "openai_base_url",
        "openai_api_key",
        "openai_model",
        "storage_provider",
        "cloud_root",
        "turso_database_url",
        "turso_auth_token",
        "database_url",
        "jwt_secret",
        "admin_email",
        "admin_password",
        "smtp_host",
        "smtp_port",
        "smtp_user",
        "smtp_pass",
        "google_client_id",
        "google_client_secret",
        "facebook_app_id",
        "facebook_app_secret",
        "api_key",
        "role",
        "plan",
        "xp",
        "level",
        "is_admin",
    }
)

TECHNICAL_PREFIXES = (
    "gdrive_",
    "ai_",
    "ollama_",
    "groq_",
    "openrouter_",
    "hf_",
    "gemini_",
    "openai_",
    "storage_",
    "turso_",
    "oauth_",
    "smtp_",
    "admin_",
    "system_",
)

TECHNICAL_SUFFIXES = (
    "_api_key",
    "_secret",
    "_token",
    "_url",
    "_base_url",
    "_provider",
    "_model",
    "_configured",
)

ALLOWED_AI_PROVIDERS: frozenset[str] = frozenset(
    {"offline", "groq", "openrouter", "hf", "gemini", "openai", "ollama"}
)

AI_API_KEY_FIELDS: tuple[str, ...] = (
    "groq_api_key",
    "openrouter_api_key",
    "hf_api_key",
    "gemini_api_key",
    "openai_api_key",
)

DEFAULT_AI_CONFIG: dict[str, str] = {
    "ai_provider": "offline",
    "ollama_url": "",
    "ollama_model": "qwen2.5:3b",
    "groq_api_key": "",
    "groq_model": "llama-3.3-70b-versatile",
    "openrouter_api_key": "",
    "openrouter_model": "deepseek/deepseek-chat",
    "hf_api_key": "",
    "hf_model": "Qwen/Qwen2.5-72B-Instruct",
    "gemini_api_key": "",
    "gemini_model": "gemini-2.0-flash",
    "openai_base_url": "https://api.openai.com/v1",
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
}

ALLOWED_WORKFLOW_ACTIONS: frozenset[str] = frozenset(
    {"draft", "review", "publish", "quarantine", "rollback"}
)

ALLOWED_USER_ROLES: frozenset[str] = frozenset({"student", "teacher", "admin"})

_METADATA_HOSTNAMES: frozenset[str] = frozenset(
    {
        "169.254.169.254",
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
        "instance-data",
    }
)


def _resolve_jwt_secret() -> str:
    srv = sys.modules.get("backend.server")
    if srv is not None and hasattr(srv, "JWT_SECRET"):
        sec = str(getattr(srv, "JWT_SECRET") or "").strip()
        if sec:
            return sec
    env_sec = os.environ.get("JWT_SECRET", "").strip()
    if env_sec:
        return env_sec
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    if key_file.exists():
        try:
            saved = key_file.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
        except Exception:
            pass
    return ""


def _extract_jwt_token(request: Request) -> str:
    auth = (request.headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        if tok:
            return tok
    for cookie_name in SESSION_COOKIE_NAMES:
        raw = (request.cookies.get(cookie_name) or "").strip()
        if raw:
            return raw
    return ""


async def require_admin_strict(request: Request) -> dict[str, Any]:
    """
    Strictly authenticate caller via JWT (Authorization Bearer or signed session cookie)
    and verify role == 'admin' directly against `cloud_db.users`.
      - Unauthenticated or guest (`g_*`) -> HTTP 401
      - Authenticated non-admin (`role != 'admin'`) -> HTTP 403
    Never trusts client-supplied `role`, `user_id`, headers, or query params.
    """
    token = _extract_jwt_token(request)
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    secret = _resolve_jwt_secret()
    if not secret:
        raise HTTPException(status_code=401, detail="Authentication secret unavailable.")

    try:
        decoded = jwt.decode(token, secret, algorithms=[JWT_ALGO])
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = str(decoded.get("sub") or "").strip()
    jti = str(decoded.get("jti") or "").strip()
    srv = sys.modules.get("backend.server") or sys.modules.get("server")
    if jti and srv is not None and hasattr(srv, "_is_token_revoked"):
        if await srv._is_token_revoked(jti):
            raise HTTPException(
                status_code=401,
                detail="Session has been revoked. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    clean_uid = re.sub(r"[^A-Za-z0-9_\-\.]", "", sub)[:64]
    if not clean_uid or clean_uid == "guest" or clean_uid.startswith("g_"):
        raise HTTPException(
            status_code=401,
            detail="Guest sessions cannot access administrative endpoints.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not cloud_db._initialized:
        await cloud_db.init()

    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (clean_uid,))
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated user record not found.")

    db_uid = str(user.get("id") or "")
    if not db_uid or db_uid == "guest" or db_uid.startswith("g_"):
        raise HTTPException(status_code=401, detail="Guest accounts are not permitted.")

    if str(user.get("role") or "").strip().lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required.",
        )

    return {
        k: v
        for k, v in user.items()
        if k not in ("password_hash", "reset_code", "reset_code_exp")
    }


def _is_technical_key(key: str) -> bool:
    k = key.strip().lower()
    if k in LEARNER_ALLOWED_KEYS:
        return False
    if k in TECHNICAL_SETTING_KEYS:
        return True
    if any(k.startswith(pref) for pref in TECHNICAL_PREFIXES):
        return True
    if any(k.endswith(suf) for suf in TECHNICAL_SUFFIXES):
        return True
    return False


def _sanitize_learner_value(key: str, value: Any) -> str:
    if value is None:
        return ""
    if key == "reduced_motion":
        if isinstance(value, bool):
            return "true" if value else "false"
        raw = str(value).strip().lower()
        return "true" if raw in ("true", "1", "yes", "reduced", "on") else "false"
    if key == "accent":
        val = str(value).strip().upper()
        if val and val not in ("UK", "US"):
            raise HTTPException(status_code=400, detail="Invalid accent preference (expected UK or US).")
        return val or "UK"
    if key == "theme":
        val = str(value).strip().lower()
        if val and val not in ("light", "dark", "system"):
            raise HTTPException(status_code=400, detail="Invalid theme preference.")
        return val or "light"
    if key == "font_scale":
        val = str(value).strip().lower()
        if val and val not in ("small", "normal", "large"):
            raise HTTPException(status_code=400, detail="Invalid font_scale preference.")
        return val or "normal"
    if key == "age_profile":
        val = str(value).strip().lower()
        if val and val not in ("preschool", "primary", "secondary", "adult"):
            raise HTTPException(status_code=400, detail="Invalid age_profile preference.")
        return val or "adult"
    if key == "avatar":
        val = str(value).strip()[:256]
        low = val.lower()
        if low.startswith(("javascript:", "data:text/html", "vbscript:")):
            raise HTTPException(status_code=400, detail="Invalid avatar value.")
        return val
    if key == "display_name":
        return str(value).strip()[:80]
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)[:500]
    return str(value).strip()[:500]


def sanitize_learner_settings_payload(payload: dict[str, Any], is_admin: bool = False) -> dict[str, str]:
    """
    Filter and validate `/api/settings` payloads to learner-only keys.
    If `is_admin` is False and ANY technical/provider/API-key/system key is present,
    raises HTTP 403 (`Admin privileges required to modify system/AI provider settings`).
    """
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Settings payload must be a JSON object.")

    for raw_key in payload.keys():
        key = str(raw_key or "").strip()
        if not key:
            continue
        if not is_admin and _is_technical_key(key):
            raise HTTPException(
                status_code=403,
                detail="Admin privileges required to modify system/AI provider settings",
            )

    sanitized: dict[str, str] = {}
    for raw_key, raw_val in payload.items():
        key = str(raw_key or "").strip()
        if key in LEARNER_ALLOWED_KEYS:
            sanitized[key] = _sanitize_learner_value(key, raw_val)
    return sanitized


def _is_trusted_local_dev_ollama() -> bool:
    host_platform = os.environ.get("HOST_PLATFORM", "").strip().lower()
    explicit = os.environ.get("ZOPALISH_ALLOW_LOCAL_OLLAMA", "").strip().lower()
    cloud_markers = (
        "RENDER",
        "FLY_APP_NAME",
        "RAILWAY_ENVIRONMENT",
        "K_SERVICE",
        "HEROKU_APP_NAME",
    )
    if host_platform != "local" or any(os.environ.get(k, "").strip() for k in cloud_markers):
        return False
    return explicit in ("1", "true", "yes")


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, *, allow_loopback: bool = False) -> bool:
    if ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
        return True
    if ip_obj.is_loopback:
        return not allow_loopback
    if ip_obj.is_private:
        return True
    if isinstance(ip_obj, ipaddress.IPv4Address):
        # Explicit AWS/GCP/Azure link-local metadata range 169.254.0.0/16
        if ip_obj in ipaddress.IPv4Network("169.254.0.0/16"):
            return True
    return False


def validate_outbound_url(raw_url: str, *, allow_local_ollama: bool = False) -> str:
    """
    Validate outbound AI endpoint URL against SSRF / private IP / metadata endpoints.
    Loopback (`localhost` / `127.0.0.1` / `::1`) is allowed ONLY when `allow_local_ollama=True`.
    """
    url = (raw_url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL cannot be empty.")

    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="URL scheme must be http or https.")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Embedded URL credentials are forbidden.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise HTTPException(status_code=400, detail="URL must contain a valid hostname.")

    try:
        port = parsed.port
    except ValueError:
        raise HTTPException(status_code=400, detail="URL port is invalid.")
    if port is not None and not (1 <= port <= 65535):
        raise HTTPException(status_code=400, detail="URL port out of range.")

    if hostname in _METADATA_HOSTNAMES or hostname.startswith("169.254."):
        raise HTTPException(status_code=400, detail="Access to cloud metadata endpoints is forbidden.")

    is_local_name = hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".localhost")
    if is_local_name:
        if not allow_local_ollama:
            raise HTTPException(
                status_code=400,
                detail="Loopback/localhost URLs are only permitted for local Ollama in trusted dev mode.",
            )
        return url

    # Check literal IP first
    try:
        ip_lit = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(ip_lit, allow_loopback=allow_local_ollama):
            raise HTTPException(
                status_code=400,
                detail="Private, link-local, metadata, or non-routable IP addresses are forbidden.",
            )
        return url
    except ValueError:
        pass

    # If domain resolves locally, verify resolved IPs are not private/metadata
    try:
        infos = socket.getaddrinfo(hostname, port or (443 if scheme == "https" else 80), type=socket.SOCK_STREAM)
        for info in infos:
            sockaddr = info[4]
            if not sockaddr:
                continue
            addr_str = str(sockaddr[0]).split("%", 1)[0]
            try:
                resolved_ip = ipaddress.ip_address(addr_str)
                if _is_forbidden_ip(resolved_ip, allow_loopback=allow_local_ollama):
                    raise HTTPException(
                        status_code=400,
                        detail="Target hostname resolves to a forbidden private or metadata IP.",
                    )
            except ValueError:
                continue
    except HTTPException:
        raise
    except socket.gaierror:
        # Public hostnames in offline test environments may not resolve via DNS;
        # still block obvious internal suffixes.
        if hostname.endswith((".internal", ".local", ".corp", ".lan", ".home")):
            raise HTTPException(status_code=400, detail="Internal network hostnames are forbidden.")

    return url


async def _ensure_audit_table() -> None:
    global _AUDIT_TABLE_BACKEND
    if not cloud_db._initialized:
        await cloud_db.init()
    if _AUDIT_TABLE_BACKEND == cloud_db.backend:
        return
    async with _AUDIT_TABLE_LOCK:
        if _AUDIT_TABLE_BACKEND == cloud_db.backend:
            return
        pk_def = "SERIAL PRIMARY KEY" if cloud_db.backend == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
        now_def = "CURRENT_TIMESTAMP::text" if cloud_db.backend == "postgres" else "(datetime('now'))"
        await cloud_db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS admin_content_audit (
                id {pk_def},
                admin_id TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                action TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT {now_def}
            )
            """,
            (),
        )
        try:
            await cloud_db.execute(
                "CREATE INDEX IF NOT EXISTS idx_admin_audit_created ON admin_content_audit(id DESC)",
                (),
            )
        except Exception:
            pass
        _AUDIT_TABLE_BACKEND = cloud_db.backend


async def _record_audit(
    admin_id: str,
    target_type: str,
    target_id: str,
    action: str,
    reason: str = "",
) -> dict[str, Any]:
    await _ensure_audit_table()
    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    res = await cloud_db.execute(
        """
        INSERT INTO admin_content_audit(admin_id, target_type, target_id, action, reason, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            admin_id,
            target_type.strip()[:64],
            target_id.strip()[:128],
            action.strip()[:64],
            reason.strip()[:500],
            now_s,
        ),
    )
    row_id = res.get("last_insert_rowid")
    if row_id is not None:
        row = await cloud_db.query_one("SELECT * FROM admin_content_audit WHERE id = ?", (row_id,))
        if row:
            return row
    return {
        "id": row_id,
        "admin_id": admin_id,
        "target_type": target_type,
        "target_id": target_id,
        "action": action,
        "reason": reason,
        "created_at": now_s,
    }


def _build_admin_security_status() -> dict[str, Any]:
    return {
        "primary_owner_admin_email": PRIMARY_OWNER_ADMIN_EMAIL,
        "drive_owner_email": SELECTED_GDRIVE_OWNER_EMAIL,
        "rbac_guard": "require_admin_strict",
        "requires_db_role": "admin",
        "requires_authenticated_jwt": True,
        "email_only_auth_allowed": False,
        "password_hashing": "bcrypt",
        "password_exposed": False,
        "gdrive_authorized": os.environ.get("ZOPALISH_GDRIVE_AUTHORIZED", "false").strip().lower() == "true",
    }


def _mask_ai_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Return safe AI config metadata. NEVER returns raw or partial API key strings."""
    merged = dict(DEFAULT_AI_CONFIG)
    for k, v in (cfg or {}).items():
        if k in merged and v is not None:
            merged[k] = str(v)

    keys_configured: dict[str, bool] = {}
    out: dict[str, Any] = {
        "ok": True,
        "ai_provider": merged["ai_provider"],
        "provider": merged["ai_provider"],
        "ollama_url": merged["ollama_url"],
        "ollama_model": merged["ollama_model"],
        "groq_model": merged["groq_model"],
        "openrouter_model": merged["openrouter_model"],
        "hf_model": merged["hf_model"],
        "gemini_model": merged["gemini_model"],
        "openai_base_url": merged["openai_base_url"],
        "openai_model": merged["openai_model"],
        "primary_owner_admin_email": PRIMARY_OWNER_ADMIN_EMAIL,
        "admin_security": _build_admin_security_status(),
    }
    for key_field in AI_API_KEY_FIELDS:
        is_set = bool(str(merged.get(key_field) or "").strip())
        keys_configured[key_field] = is_set
        out[f"{key_field}_configured"] = is_set
    out["keys_configured"] = keys_configured
    out["keys"] = {k: {"configured": v} for k, v in keys_configured.items()}
    return out


class AdminAiConfigPayload(BaseModel):
    ai_provider: str | None = Field(None, max_length=32)
    provider: str | None = Field(None, max_length=32)
    ollama_url: str | None = Field(None, max_length=300)
    ollama_model: str | None = Field(None, max_length=120)
    groq_api_key: str | None = Field(None, max_length=300)
    groq_model: str | None = Field(None, max_length=120)
    openrouter_api_key: str | None = Field(None, max_length=300)
    openrouter_model: str | None = Field(None, max_length=120)
    hf_api_key: str | None = Field(None, max_length=300)
    hf_model: str | None = Field(None, max_length=120)
    gemini_api_key: str | None = Field(None, max_length=300)
    gemini_model: str | None = Field(None, max_length=120)
    openai_base_url: str | None = Field(None, max_length=300)
    openai_api_key: str | None = Field(None, max_length=300)
    openai_model: str | None = Field(None, max_length=120)
    clear_keys: list[str] = Field(default_factory=list)


class ContentWorkflowPayload(BaseModel):
    target_type: str = Field(..., min_length=1, max_length=64)
    target_id: str = Field(..., min_length=1, max_length=128)
    action: str = Field(..., min_length=1, max_length=32)
    reason: str = Field("", max_length=500)


class UserRoleUpdatePayload(BaseModel):
    role: str = Field(..., min_length=1, max_length=32)
    reason: str = Field("", max_length=300)


@router.get("/api/admin/ai-config")
async def admin_get_ai_config(admin: dict[str, Any] = Depends(require_admin_strict)) -> dict[str, Any]:
    _ = admin
    if not cloud_db._initialized:
        await cloud_db.init()
    stored = await cloud_db.get_system_setting("ai_config", {}) or {}
    return _mask_ai_config(stored)


@router.post("/api/admin/ai-config")
async def admin_update_ai_config(
    payload: AdminAiConfigPayload,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    if not cloud_db._initialized:
        await cloud_db.init()
    stored = await cloud_db.get_system_setting("ai_config", {}) or {}
    cfg: dict[str, str] = dict(DEFAULT_AI_CONFIG)
    for k, v in stored.items():
        if k in cfg and v is not None:
            cfg[k] = str(v)

    requested_provider = (payload.ai_provider or payload.provider or cfg["ai_provider"]).strip().lower()
    if requested_provider not in ALLOWED_AI_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported AI provider '{requested_provider}'. Allowed: {', '.join(sorted(ALLOWED_AI_PROVIDERS))}.",
        )
    cfg["ai_provider"] = requested_provider

    if payload.ollama_url is not None and payload.ollama_url.strip():
        allow_local = requested_provider == "ollama" and _is_trusted_local_dev_ollama()
        cfg["ollama_url"] = validate_outbound_url(payload.ollama_url, allow_local_ollama=allow_local)

    if payload.openai_base_url is not None and payload.openai_base_url.strip():
        cfg["openai_base_url"] = validate_outbound_url(payload.openai_base_url, allow_local_ollama=False)

    for model_field in ("ollama_model", "groq_model", "openrouter_model", "hf_model", "gemini_model", "openai_model"):
        val = getattr(payload, model_field)
        if val is not None and val.strip():
            cfg[model_field] = val.strip()[:120]

    for key_field in AI_API_KEY_FIELDS:
        if key_field in payload.clear_keys:
            cfg[key_field] = ""
            continue
        raw_key = getattr(payload, key_field)
        if raw_key is not None:
            clean_key = raw_key.strip()
            if clean_key and "****" not in clean_key:
                cfg[key_field] = clean_key

    await cloud_db.set_system_setting("ai_config", cfg)
    audit = await _record_audit(
        str(admin["id"]),
        "system_settings",
        "ai_config",
        "update_ai_config",
        f"provider={requested_provider}",
    )
    res = _mask_ai_config(cfg)
    res["audit_id"] = audit.get("id")
    return res


@router.get("/api/admin/storage-diagnostics")
async def admin_storage_diagnostics(admin: dict[str, Any] = Depends(require_admin_strict)) -> dict[str, Any]:
    _ = admin
    try:
        from backend.storage_provider import CLOUD_BUCKETS, get_storage_provider
    except ImportError:
        from storage_provider import CLOUD_BUCKETS, get_storage_provider

    provider = get_storage_provider()

    def _collect() -> dict[str, Any]:
        health = provider.health_status()
        inventory: dict[str, list[dict[str, Any]]] = {}
        total_bytes = 0
        for bucket in CLOUD_BUCKETS:
            try:
                files = provider.list_files(bucket)
            except Exception:
                files = []
            inventory[bucket] = files[:50]
            total_bytes += sum(int(f.get("size_bytes") or 0) for f in files)
        return {
            "health": health,
            "dry_run_inventory": inventory,
            "total_stored_bytes": total_bytes,
        }

    diag = await asyncio.to_thread(_collect)
    auto_care_summary: dict[str, Any] | None = None
    try:
        from backend.auto_storage_care import get_storage_care_status
        auto_care_summary = await get_storage_care_status()
    except Exception:
        try:
            from auto_storage_care import get_storage_care_status  # type: ignore
            auto_care_summary = await get_storage_care_status()
        except Exception:
            auto_care_summary = None

    return {
        "ok": True,
        "dry_run": True,
        "storage": diag["health"],
        "dry_run_inventory": diag["dry_run_inventory"],
        "total_stored_bytes": diag["total_stored_bytes"],
        "cloud_db": cloud_db.get_status(),
        "auto_storage_care": auto_care_summary,
    }


@router.get("/api/admin/content/workflow")
async def admin_list_content_workflow(
    target_type: str = Query("", max_length=64),
    target_id: str = Query("", max_length=128),
    action: str = Query("", max_length=32),
    limit: int = Query(50, ge=1, le=200),
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    await _ensure_audit_table()
    where = ["target_type NOT IN ('system_settings', 'user') OR action IN ('draft','review','publish','quarantine','rollback')"]
    params: list[Any] = []
    if target_type.strip():
        where.append("target_type = ?")
        params.append(target_type.strip())
    if target_id.strip():
        where.append("target_id = ?")
        params.append(target_id.strip())
    if action.strip():
        where.append("action = ?")
        params.append(action.strip().lower())

    rows = await cloud_db.query_all(
        f"""
        SELECT id, admin_id, target_type, target_id, action, reason, created_at
        FROM admin_content_audit
        WHERE {' AND '.join(f'({w})' for w in where)}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*params, limit),
    )
    return {"ok": True, "entries": rows, "count": len(rows)}


@router.post("/api/admin/content/workflow")
async def admin_create_content_workflow(
    payload: ContentWorkflowPayload,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    act = payload.action.strip().lower()
    if act not in ALLOWED_WORKFLOW_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid workflow action '{act}'. Allowed: draft, review, publish, quarantine, rollback.",
        )
    entry = await _record_audit(
        str(admin["id"]),
        payload.target_type,
        payload.target_id,
        act,
        payload.reason,
    )
    return {"ok": True, "entry": entry}


@router.get("/api/admin/users")
async def admin_list_users(
    limit: int = Query(100, ge=1, le=300),
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    if not cloud_db._initialized:
        await cloud_db.init()
    users = await cloud_db.query_all(
        """
        SELECT id, username, email, display_name, role, plan, cefr_level, target_exam, xp, streak_days, created_at
        FROM users
        WHERE id NOT LIKE 'g_%' AND id != 'guest'
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (limit,),
    )
    cnt_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM users WHERE id NOT LIKE 'g_%' AND id != 'guest'")
    return {
        "ok": True,
        "total": int((cnt_row or {}).get("cnt") or len(users)),
        "users": users,
    }


@router.post("/api/admin/users/{user_id}/role")
async def admin_update_user_role(
    user_id: str,
    payload: UserRoleUpdatePayload,
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    uid = (user_id or "").strip()
    new_role = payload.role.strip().lower()
    if new_role not in ALLOWED_USER_ROLES:
        raise HTTPException(status_code=400, detail="Role must be student, teacher, or admin.")

    if not cloud_db._initialized:
        await cloud_db.init()

    target = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if uid == "u_admin_root" and new_role != "admin":
        raise HTTPException(status_code=400, detail="Cannot demote primary root admin account.")
    if uid == str(admin["id"]) and new_role != "admin":
        raise HTTPException(status_code=400, detail="Cannot demote your own active admin session.")

    old_role = str(target.get("role") or "student")
    await cloud_db.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, uid))
    updated = await cloud_db.query_one(
        "SELECT id, username, email, display_name, role, plan, cefr_level, target_exam, xp, streak_days, created_at FROM users WHERE id = ?",
        (uid,),
    )
    audit = await _record_audit(
        str(admin["id"]),
        "user",
        uid,
        f"role:{old_role}->{new_role}",
        payload.reason or f"Role updated from {old_role} to {new_role}",
    )
    return {"ok": True, "user": updated, "audit": audit}


@router.get("/api/admin/audit-log")
async def admin_get_audit_log(
    limit: int = Query(100, ge=1, le=100),
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    await _ensure_audit_table()
    rows = await cloud_db.query_all(
        """
        SELECT id, admin_id, target_type, target_id, action, reason, created_at
        FROM admin_content_audit
        ORDER BY id DESC
        LIMIT ?
        """,
        (min(100, limit),),
    )
    return {"ok": True, "entries": rows, "logs": rows, "count": len(rows)}


_APK_HASH_CACHE: dict[str, tuple[int, int, str]] = {}


def _mask_remote_url(raw_url: str) -> str:
    clean = (raw_url or "").strip()
    if not clean:
        return "Unavailable"
    return re.sub(r"://[^/@]+@", "://***@", clean)


def _run_git(args: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except Exception:
        return None
    return None


def _collect_github_telemetry() -> dict[str, Any]:
    git_dir = PROJECT_ROOT / ".git"
    if not git_dir.exists() or not shutil.which("git"):
        return {
            "available": False,
            "status_label": "Not Available (No .git metadata in runtime)",
            "fetch_url": "Unavailable",
            "push_url": "DISABLED_PROTECTED_ORIGIN",
            "branch": None,
            "head_sha": None,
            "head_message": None,
            "dirty_count": None,
        }

    fetch_raw = _run_git(["remote", "get-url", "origin"]) or ""
    push_raw = _run_git(["remote", "get-url", "--push", "origin"]) or ""
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"])
    head_sha = _run_git(["rev-parse", "--short", "HEAD"])
    head_msg = _run_git(["log", "-1", "--pretty=%s"])
    status_out = _run_git(["status", "--porcelain"])
    dirty_count = (
        len([line for line in status_out.splitlines() if line.strip()])
        if status_out is not None
        else None
    )
    push_safe = "DISABLED_PROTECTED_ORIGIN" if push_raw == "DISABLED_PROTECTED_ORIGIN" else _mask_remote_url(push_raw)
    return {
        "available": bool(branch or head_sha),
        "status_label": (
            "Push Protected (DISABLED_PROTECTED_ORIGIN)"
            if push_raw == "DISABLED_PROTECTED_ORIGIN"
            else "Git Telemetry Ready"
        ),
        "fetch_url": _mask_remote_url(fetch_raw),
        "push_url": push_safe,
        "branch": branch,
        "head_sha": head_sha,
        "head_message": head_msg,
        "dirty_count": dirty_count,
    }


def _parse_render_yaml() -> dict[str, Any]:
    render_path = PROJECT_ROOT / "render.yaml"
    service_name = "web-hoc-tap-vip"
    runtime = "docker"
    plan = "free"
    region = "singapore"
    health_check = "/health/ready"
    yaml_env: dict[str, str] = {}

    if render_path.is_file():
        try:
            lines = render_path.read_text(encoding="utf-8").splitlines()
            current_key: str | None = None
            for raw in lines:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("name:") or line.startswith("- name:"):
                    service_name = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("runtime:"):
                    runtime = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("plan:"):
                    plan = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("region:"):
                    region = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("healthCheckPath:"):
                    health_check = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("- key:"):
                    current_key = line.split(":", 1)[1].strip().strip("\"'")
                elif line.startswith("value:") and current_key:
                    yaml_env[current_key] = line.split(":", 1)[1].strip().strip("\"'")
                    current_key = None
                elif line.startswith("sync:") or line.startswith("generateValue:"):
                    current_key = None
        except Exception:
            pass

    host_platform = os.environ.get("HOST_PLATFORM", "").strip().lower()
    monetization_raw = os.environ.get("MONETIZATION_ENABLED", yaml_env.get("MONETIZATION_ENABLED", "false"))
    gdrive_raw = os.environ.get("ZOPALISH_GDRIVE_AUTHORIZED", yaml_env.get("ZOPALISH_GDRIVE_AUTHORIZED", "false"))
    live_state = "Live on Render" if host_platform == "render" else "Awaiting Owner Deploy Approval"

    return {
        "render_yaml_present": render_path.is_file(),
        "service": service_name,
        "runtime": runtime,
        "plan": plan,
        "region": region,
        "healthCheckPath": health_check,
        "monetization_enabled": str(monetization_raw).strip().lower() == "true",
        "gdrive_authorized": str(gdrive_raw).strip().lower() == "true",
        "host_platform": host_platform or "local",
        "live_state": live_state,
    }


def _collect_backups_telemetry() -> dict[str, Any]:
    candidates: list[tuple[str, Path]] = [
        ("data_backups", PROJECT_ROOT / "data" / "backups"),
        ("cloud_backups", PROJECT_ROOT / "Zopalish_Cloud" / "backups"),
    ]
    ext_env = os.environ.get("ZOPALISH_BACKUPS_DIR", "").strip()
    if ext_env:
        candidates.append(("external_backups", Path(ext_env)))
    elif os.environ.get("HOST_PLATFORM", "").strip().lower() == "local":
        local_bk = PROJECT_ROOT.parent / "Zopalish_ULTRA_Backups"
        if local_bk.is_dir():
            candidates.append(("external_backups", local_bk))

    items: list[dict[str, Any]] = []
    locations: dict[str, dict[str, Any]] = {}

    for label, directory in candidates:
        exists = directory.is_dir()
        count = 0
        if exists:
            try:
                for p in directory.iterdir():
                    if not p.is_file():
                        continue
                    if p.suffix.lower() not in (".zip", ".sqlite", ".db"):
                        continue
                    st = p.stat()
                    count += 1
                    items.append(
                        {
                            "location": label,
                            "filename": p.name,
                            "size_bytes": st.st_size,
                            "mtime_ts": st.st_mtime,
                            "mtime_iso": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                        }
                    )
            except Exception:
                pass
        locations[label] = {
            "available": exists,
            "path": str(directory) if label != "external_backups" or os.name == "nt" else "configured_dir",
            "file_count": count,
        }

    items.sort(key=lambda x: x["mtime_ts"], reverse=True)
    for item in items:
        item.pop("mtime_ts", None)

    return {
        "total_files": len(items),
        "locations": locations,
        "latest": items[:20],
    }


def _collect_exam_integrity_telemetry(layers_info: dict[str, Any]) -> dict[str, Any]:
    report_path = PROJECT_ROOT / "docs" / "EXAM_BANK_INTEGRITY_REPORT.md"
    metrics: dict[str, Any] = {
        "report_present": report_path.is_file(),
        "generated_utc": None,
        "raw_rows": None,
        "active_verified": None,
        "quarantined_total": None,
        "server_visible_active": None,
        "gate_passed": None,
        "gate_total": None,
    }
    if report_path.is_file():
        try:
            text = report_path.read_text(encoding="utf-8")
            m_gen = re.search(r"\*\*Generated \(UTC\)\*\*:\s*`([^`]+)`", text)
            if m_gen:
                metrics["generated_utc"] = m_gen.group(1)
            m_tot = re.search(
                r"\|\s*\*\*Total \(All 3 DBs\)\*\*\s*\|\s*\*\*(\d+)\*\*\s*\|\s*\*\*(\d+)\*\*\s*\|\s*\*\*(\d+)\*\*\s*\|\s*\*\*(\d+)\*\*",
                text,
            )
            if m_tot:
                metrics["raw_rows"] = int(m_tot.group(1))
                metrics["active_verified"] = int(m_tot.group(3))
                metrics["quarantined_total"] = int(m_tot.group(4))
            m_vis = re.search(r"\*\*`(\d+)` visible via `/api/exams`\*\*", text)
            if m_vis:
                metrics["server_visible_active"] = int(m_vis.group(1))
            m_gate = re.search(r"\*\*Passed All Hard Gates \(Gates 1–10\)\*\*:\s*\*\*`(\d+)\s*/\s*(\d+)`\*\*", text)
            if m_gate:
                metrics["gate_passed"] = int(m_gate.group(1))
                metrics["gate_total"] = int(m_gate.group(2))
        except Exception:
            pass

    layers = (layers_info or {}).get("layers") or {}
    ultra_layer = layers.get("ultra_exam_bank") or {}
    aptis_layer = layers.get("aptis_practice") or {}
    metrics["live_ultra_verified"] = ultra_layer.get("verified_exams")
    metrics["live_ultra_quarantined"] = ultra_layer.get("quarantined_exams")
    metrics["live_aptis_rows"] = aptis_layer.get("rows")
    return metrics


def _collect_android_telemetry() -> dict[str, Any]:
    apk_path = PROJECT_ROOT / "android_app" / "Zopalish-Android.apk"
    gradle_path = PROJECT_ROOT / "android_app" / "app" / "build.gradle.kts"
    main_kt_path = PROJECT_ROOT / "android_app" / "app" / "src" / "main" / "java" / "com" / "omnienglish" / "app" / "MainActivity.kt"

    default_url: str | None = None
    app_id: str | None = None
    version_name: str | None = None
    version_code: int | None = None

    if gradle_path.is_file():
        try:
            gtxt = gradle_path.read_text(encoding="utf-8")
            m_app = re.search(r'applicationId\s*=\s*"([^"]+)"', gtxt)
            m_vname = re.search(r'versionName\s*=\s*"([^"]+)"', gtxt)
            m_vcode = re.search(r"versionCode\s*=\s*(\d+)", gtxt)
            m_url = re.search(r'"DEFAULT_SERVER_URL"\s*,\s*"\\"([^\\"]+)\\""', gtxt)
            if m_app:
                app_id = m_app.group(1)
            if m_vname:
                version_name = m_vname.group(1)
            if m_vcode:
                version_code = int(m_vcode.group(1))
            if m_url:
                default_url = m_url.group(1)
        except Exception:
            pass

    if not default_url and main_kt_path.is_file():
        try:
            mtxt = main_kt_path.read_text(encoding="utf-8")
            m_url2 = re.search(r'const\s+val\s+DEFAULT_SERVER_URL\s*=\s*"([^"]+)"', mtxt)
            if m_url2:
                default_url = m_url2.group(1)
        except Exception:
            pass

    exists = apk_path.is_file()
    size_bytes: int | None = None
    sha256: str | None = None
    mtime_iso: str | None = None

    if exists:
        try:
            st = apk_path.stat()
            size_bytes = st.st_size
            mtime_iso = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat()
            cache_key = str(apk_path)
            cached = _APK_HASH_CACHE.get(cache_key)
            if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                sha256 = cached[2]
            else:
                h = hashlib.sha256()
                with apk_path.open("rb") as f:
                    for chunk in iter(lambda: f.read(65536), b""):
                        h.update(chunk)
                sha256 = h.hexdigest().upper()
                _APK_HASH_CACHE[cache_key] = (st.st_mtime_ns, st.st_size, sha256)
        except Exception:
            pass

    return {
        "exists": exists,
        "filename": apk_path.name,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "mtime_iso": mtime_iso,
        "default_server_url": default_url,
        "application_id": app_id,
        "version_name": version_name,
        "version_code": version_code,
        "physical_device_mic_verified": False,
        "physical_device_status": "UNVERIFIED",
    }


@router.get("/api/admin/deployment-center")
async def admin_deployment_center(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    if not cloud_db._initialized:
        await cloud_db.init()

    try:
        from backend import db_registry
        from backend.storage_provider import get_cloud_blueprint, is_gdrive_authorized
    except ImportError:
        import db_registry  # type: ignore
        from storage_provider import get_cloud_blueprint, is_gdrive_authorized  # type: ignore

    users_count: int | None = None
    exam_attempts_count: int | None = None
    try:
        u_row = await cloud_db.query_one(
            "SELECT COUNT(*) AS cnt FROM users WHERE id NOT LIKE 'g_%' AND id != 'guest'"
        )
        users_count = int((u_row or {}).get("cnt") or 0)
    except Exception:
        users_count = None

    try:
        e_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM exam_attempts")
        exam_attempts_count = int((e_row or {}).get("cnt") or 0)
    except Exception:
        exam_attempts_count = None

    def _collect_sync() -> dict[str, Any]:
        layers_info = db_registry.inspect_db_layers(False)
        return {
            "github": _collect_github_telemetry(),
            "render": _parse_render_yaml(),
            "gdrive_blueprint": get_cloud_blueprint(),
            "backups": _collect_backups_telemetry(),
            "exam_integrity": _collect_exam_integrity_telemetry(layers_info),
            "android": _collect_android_telemetry(),
            "layers_info": layers_info,
        }

    sync_data = await asyncio.to_thread(_collect_sync)
    db_status = cloud_db.get_status()
    backend_name = str(db_status.get("backend") or "sqlite")
    is_connected = bool(db_status.get("connected"))
    if backend_name == "turso" and is_connected:
        turso_status = "Turso Connected"
    elif backend_name == "postgres" and is_connected:
        turso_status = "Postgres Connected"
    else:
        turso_status = "Local SQLite Fallback"

    gdrive_auth = is_gdrive_authorized()
    layers_info = sync_data["layers_info"]
    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "admin_security": _build_admin_security_status(),
        "github": sync_data["github"],
        "render": sync_data["render"],
        "turso": {
            "backend": backend_name,
            "connected": is_connected,
            "status_label": turso_status,
            "url_masked": db_status.get("url_masked") or "Not Configured (Local SQLite Fallback)",
            "users_count": users_count,
            "exam_attempts_count": exam_attempts_count,
            "tiers": db_status.get("tiers") or {},
        },
        "gdrive": {
            "authorized": gdrive_auth,
            "owner_email": sync_data["gdrive_blueprint"].get("drive_owner_email", SELECTED_GDRIVE_OWNER_EMAIL),
            "status_label": (
                "Authorized"
                if gdrive_auth
                else "Not Authorized (ZOPALISH_GDRIVE_AUTHORIZED=false)"
            ),
            "storage_provider": os.environ.get("ZOPALISH_STORAGE_PROVIDER", "local"),
            "cloud_blueprint": sync_data["gdrive_blueprint"],
        },
        "backups": sync_data["backups"],
        "exam_integrity": sync_data["exam_integrity"],
        "android": sync_data["android"],
        "environment": {
            "python_version": platform.python_version(),
            "os_platform": f"{platform.system()} {platform.release()}",
            "host_platform": os.environ.get("HOST_PLATFORM", "local"),
            "port": os.environ.get("PORT", "8080"),
            "monetization_enabled": os.environ.get("MONETIZATION_ENABLED", "false").strip().lower() == "true",
            "gdrive_authorized": gdrive_auth,
            "db_ready": bool(layers_info.get("ready")),
            "vendor_offline_bundle": bool(layers_info.get("vendor_offline_bundle")),
            "eligible_media_dirs": layers_info.get("eligible_media_dirs"),
            "db_layers": {
                k: {
                    "exists": bool(v.get("exists")),
                    "size_kb": v.get("size_kb"),
                    "tables": v.get("tables"),
                }
                for k, v in (layers_info.get("layers") or {}).items()
            },
        },
    }


def _extract_catalog_items(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        for key in ("items", "entries", "records", "media", "catalog"):
            val = raw.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
    return []


def _collect_real_media_provenance() -> dict[str, Any]:
    catalog_path = PROJECT_ROOT / "backend" / "real_media_catalog.json"
    manifest_path = PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json"

    catalog_present = catalog_path.is_file()
    manifest_present = manifest_path.is_file()
    catalog_items: list[dict[str, Any]] = []
    manifest_items: list[dict[str, Any]] = []

    if catalog_present:
        try:
            catalog_items = _extract_catalog_items(json.loads(catalog_path.read_text(encoding="utf-8")))
        except Exception:
            catalog_items = []

    if manifest_present:
        try:
            manifest_items = _extract_catalog_items(json.loads(manifest_path.read_text(encoding="utf-8")))
        except Exception:
            manifest_items = []

    source_items = catalog_items or manifest_items
    category_counts: dict[str, int] = {}
    license_counts: dict[str, int] = {}
    verified_count = 0
    sample_items: list[dict[str, Any]] = []

    for item in source_items:
        cat = str(item.get("category") or "uncategorized").strip().lower()
        category_counts[cat] = category_counts.get(cat, 0) + 1

        lic = str(item.get("license") or "Unspecified").strip()
        license_counts[lic] = license_counts.get(lic, 0) + 1

        sha_ok = bool(re.fullmatch(r"[0-9a-fA-F]{64}", str(item.get("sha256") or "").strip()))
        status_val = str(item.get("validation_status") or "").strip().lower()
        if sha_ok and (
            status_val == ""
            or status_val.startswith("verified")
            or status_val in ("valid", "ok", "passed")
        ):
            verified_count += 1

        if len(sample_items) < 40:
            sample_items.append(
                {
                    "content_id": item.get("content_id") or item.get("id") or "",
                    "category": cat,
                    "english": item.get("english") or "",
                    "vietnamese": item.get("vietnamese") or "",
                    "license": lic,
                    "media_type": item.get("media_type") or "",
                    "validation_status": item.get("validation_status") or ("verified" if sha_ok else "unverified"),
                    "sha256_present": sha_ok,
                    "source_url": item.get("source_url") or "",
                }
            )

    return {
        "catalog_present": catalog_present,
        "manifest_present": manifest_present,
        "catalog_count": len(catalog_items),
        "manifest_count": len(manifest_items),
        "total_items": len(source_items),
        "verified_items": verified_count,
        "category_counts": category_counts,
        "license_counts": license_counts,
        "status": "Verified" if source_items else "Not Built Yet",
        "items": sample_items,
    }


async def _safe_count(sql: str, params: tuple[Any, ...] = ()) -> int | None:
    try:
        row = await cloud_db.query_one(sql, params)
        if not row:
            return 0
        return int(next(iter(row.values())) or 0)
    except Exception:
        return None


@router.get("/api/admin/analytics-summary")
async def admin_analytics_summary(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    _ = admin
    if not cloud_db._initialized:
        await cloud_db.init()
    await _ensure_audit_table()

    total_users = await _safe_count("SELECT COUNT(*) AS cnt FROM users")
    registered_users = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM users WHERE id NOT LIKE 'g_%' AND id != 'guest'"
    )
    guest_users = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM users WHERE id LIKE 'g_%' OR id = 'guest'"
    )

    cefr_distribution: dict[str, int] = {lvl: 0 for lvl in CEFR_ORDERED_BUCKETS}
    cefr_distribution["Chưa đánh giá"] = 0
    role_distribution: dict[str, int] = {"admin": 0, "teacher": 0, "student": 0}

    try:
        cefr_rows = await cloud_db.query_all(
            """
            SELECT UPPER(TRIM(COALESCE(cefr_level, ''))) AS lvl, COUNT(*) AS cnt
            FROM users
            WHERE id NOT LIKE 'g_%' AND id != 'guest'
            GROUP BY UPPER(TRIM(COALESCE(cefr_level, '')))
            """
        )
        for row in cefr_rows:
            lvl = str(row.get("lvl") or "").strip().upper()
            cnt = int(row.get("cnt") or 0)
            if lvl in CEFR_ORDERED_BUCKETS:
                cefr_distribution[lvl] += cnt
            else:
                cefr_distribution["Chưa đánh giá"] += cnt
    except Exception:
        pass

    try:
        role_rows = await cloud_db.query_all(
            """
            SELECT LOWER(TRIM(COALESCE(role, 'student'))) AS r, COUNT(*) AS cnt
            FROM users
            WHERE id NOT LIKE 'g_%' AND id != 'guest'
            GROUP BY LOWER(TRIM(COALESCE(role, 'student')))
            """
        )
        for row in role_rows:
            r = str(row.get("r") or "student").strip().lower()
            role_distribution[r] = int(row.get("cnt") or 0)
    except Exception:
        pass

    total_placement_results = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM user_progress WHERE kind = 'placement_result'"
    )
    active_placement_drafts = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM user_progress WHERE kind = 'placement_draft'"
    )
    personalized_roadmaps = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM user_progress WHERE kind = 'roadmap_plan'"
    )
    total_exam_attempts = await _safe_count("SELECT COUNT(*) AS cnt FROM exam_attempts")
    exam_sessions_total = await _safe_count("SELECT COUNT(*) AS cnt FROM exam_sessions")
    exam_sessions_in_progress = await _safe_count(
        "SELECT COUNT(*) AS cnt FROM exam_sessions WHERE status = 'in_progress'"
    )
    srs_cards_total = await _safe_count("SELECT COUNT(*) AS cnt FROM srs_cards")
    user_notes_total = await _safe_count("SELECT COUNT(*) AS cnt FROM user_notes")
    audit_entries_total = await _safe_count("SELECT COUNT(*) AS cnt FROM admin_content_audit")

    try:
        from backend import db_registry
        from backend.storage_provider import get_cloud_blueprint, is_gdrive_authorized
    except ImportError:
        import db_registry  # type: ignore
        from storage_provider import get_cloud_blueprint, is_gdrive_authorized  # type: ignore

    def _collect_fs() -> dict[str, Any]:
        layers_info = db_registry.inspect_db_layers(False)
        return {
            "layers_info": layers_info,
            "exam_integrity": _collect_exam_integrity_telemetry(layers_info),
            "real_media": _collect_real_media_provenance(),
            "github": _collect_github_telemetry(),
            "render": _parse_render_yaml(),
            "blueprint": get_cloud_blueprint(),
        }

    fs_data = await asyncio.to_thread(_collect_fs)
    db_status = cloud_db.get_status()
    backend_name = str(db_status.get("backend") or "sqlite")
    is_connected = bool(db_status.get("connected"))
    turso_configured = bool(
        os.environ.get("TURSO_DATABASE_URL", "").strip()
        and os.environ.get("TURSO_AUTH_TOKEN", "").strip()
    )
    if backend_name == "turso" and is_connected:
        turso_state = "Turso Connected"
    elif backend_name == "postgres" and is_connected:
        turso_state = "Postgres Connected"
    elif not turso_configured:
        turso_state = "Not Connected (Local SQLite Fallback)"
    else:
        turso_state = "Action Required (Turso Fallback)"

    gdrive_auth = is_gdrive_authorized()
    render_info = fs_data["render"]

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "admin_security": _build_admin_security_status(),
        "users": {
            "total": total_users,
            "registered": registered_users,
            "guests": guest_users,
            "role_distribution": role_distribution,
            "cefr_distribution": cefr_distribution,
        },
        "assessments": {
            "total_placement_results": total_placement_results,
            "active_placement_drafts": active_placement_drafts,
            "personalized_roadmaps": personalized_roadmaps,
            "total_exam_attempts": total_exam_attempts,
            "exam_sessions_total": exam_sessions_total,
            "exam_sessions_in_progress": exam_sessions_in_progress,
            "srs_cards_total": srs_cards_total,
            "user_notes_total": user_notes_total,
        },
        "exam_bank": fs_data["exam_integrity"],
        "real_media_provenance": fs_data["real_media"],
        "infrastructure_status": {
            "turso": {
                "status": turso_state,
                "configured": turso_configured,
                "backend": backend_name,
                "connected": is_connected,
                "url_masked": db_status.get("url_masked") or "Local SQLite Fallback",
            },
            "render": {
                "status": render_info["live_state"],
                "service": render_info["service"],
                "host_platform": render_info["host_platform"],
                "render_yaml_present": render_info["render_yaml_present"],
            },
            "google_drive": {
                "status": "Authorized" if gdrive_auth else "Action Required (ZOPALISH_GDRIVE_AUTHORIZED=false)",
                "authorized": gdrive_auth,
                "owner_email": fs_data["blueprint"].get("drive_owner_email", SELECTED_GDRIVE_OWNER_EMAIL),
                "folder_count": fs_data["blueprint"].get("folder_count"),
            },
            "github": fs_data["github"],
        },
        "audit_entries_total": audit_entries_total,
    }


@router.get("/api/v24/admin/db-query-audit")
async def admin_v24_db_query_audit(
    admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    """Run EXPLAIN QUERY PLAN audit across hot exam_sets, music_tracks, and user_progress queries."""
    _ = admin
    try:
        from backend.server import ensure_hot_query_indexes_safely, run_explain_query_plan_audit
    except ImportError:  # pragma: no cover
        from server import ensure_hot_query_indexes_safely, run_explain_query_plan_audit  # type: ignore

    index_res = await ensure_hot_query_indexes_safely()
    plans = await run_explain_query_plan_audit()
    return {
        "ok": True,
        "index_status": index_res,
        "query_plans": plans,
    }
