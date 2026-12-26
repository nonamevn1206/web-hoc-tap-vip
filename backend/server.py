"""
OmniEnglish AI V9.0 — High-Concurrency Production FastAPI Server (200+ Async Users).

Architecture:
  - Database A (`data/omni_english.db`): STRICTLY Read-Only Curriculum (`?mode=ro` + threadpool semaphore).
    Zero `.db-wal` / `.db-shm` writes, zero user tables.
  - Database B (`CloudUserDB`): Dedicated Free External Cloud DB (Turso HTTP v2 -> Postgres -> Temp WAL SQLite).
  - Audio Engine: <150ms 24 MB RAM-only LRU + edge-tts BytesIO streaming.
  - WebSockets: Presence, Voice Rooms, and Live Vocab Battle Rooms.
  - LMS & OCR: 100% in-RAM parsing via io.BytesIO (zero disk writes).
"""
from __future__ import annotations

import asyncio
import base64
import csv
import hashlib
import hmac
import html
import io
import json
import os
import random
import re
import secrets
import smtplib
import sqlite3
import ssl
from email.message import EmailMessage
import sys
import threading
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import bcrypt
import httpx
import jwt
import uvicorn
import yt_dlp
from docx import Document as DocxDocument
from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.datastructures import Headers
from starlette.middleware.gzip import GZipMiddleware
from starlette.staticfiles import NotModifiedResponse
from starlette.types import Scope
from youtube_transcript_api import YouTubeTranscriptApi

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import ai_engine, audio_engine, auto_janitor, auto_subtitle_ai, db_registry, exam_audio_engine, exam_publishing_gate, music_stream, personalized_roadmap, phonics, placement_4skill, placement_adaptive, promo_engine, self_healing, smart_exam_discovery, video_exam_normalizer  # noqa: E402
from backend.cloud_user_db import cloud_db  # noqa: E402
try:
    from backend.nemotron_router import ai_router as _nemotron_router  # noqa: E402
except ImportError:
    _nemotron_router = None

try:
    from backend import auto_storage_care as _auto_storage_care  # noqa: E402
except ImportError:
    try:
        import auto_storage_care as _auto_storage_care  # type: ignore
    except ImportError:
        _auto_storage_care = None

try:
    from backend import visit_ai_engine as _visit_ai_engine  # noqa: E402
except ImportError:
    try:
        import visit_ai_engine as _visit_ai_engine  # type: ignore
    except ImportError:
        _visit_ai_engine = None

try:
    from backend import zopacrawl_integration as _zopacrawl_integration  # noqa: E402
except ImportError:
    try:
        import zopacrawl_integration as _zopacrawl_integration  # type: ignore
    except ImportError:
        _zopacrawl_integration = None

try:
    from backend import zopaspeech_engine as _zopaspeech_engine  # noqa: E402
except ImportError:
    try:
        import zopaspeech_engine as _zopaspeech_engine  # type: ignore
    except ImportError:
        _zopaspeech_engine = None

try:
    from backend import zopagamehub_routes as _zopagamehub_routes  # noqa: E402
except ImportError:
    try:
        import zopagamehub_routes as _zopagamehub_routes  # type: ignore
    except ImportError:
        _zopagamehub_routes = None

ZOPALISH_BUILD_ID = os.environ.get("ZOPALISH_BUILD_ID", "ZOPALISH-V25.8.1-20261207-local-first-liquid-glass")
ZOPALISH_RELEASE_TAG = os.environ.get("ZOPALISH_RELEASE_TAG", "ZOPALISH-V25.8.1-20261207")
BUILD_ID = ZOPALISH_BUILD_ID
CEFR_LEVELS = ("PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2")
MONETIZATION_ENABLED = os.environ.get("MONETIZATION_ENABLED", "false").lower() == "true"
ALLOW_THIRD_PARTY_OAUTH = os.environ.get("ALLOW_THIRD_PARTY_OAUTH", "false").strip().lower() in ("1", "true", "yes")
ALLOW_PUBLIC_SOCIAL_FEATURES = os.environ.get("ALLOW_PUBLIC_SOCIAL_FEATURES", "false").strip().lower() in ("1", "true", "yes")
LEGAL_CONTACT_EMAIL = os.environ.get("LEGAL_CONTACT_EMAIL", "legal@zopalish.id.vn").strip() or "legal@zopalish.id.vn"
ALLOW_YTDLP_SCRAPING = os.environ.get("ALLOW_YTDLP_SCRAPING", "false").strip().lower() in ("1", "true", "yes")
DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"
if os.environ.get("ZOPALISH_V09_STAGE") == "1":
    if any(os.environ.get(key) for key in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN", "DATABASE_URL", "GDRIVE_SERVICE_ACCOUNT_JSON")):
        raise RuntimeError("Local staging requires a process without cloud database or Drive vault credentials.")
    DB_PATH = PROJECT_ROOT / ".cache" / "v09" / "curriculum.db"
WEB_DIR = PROJECT_ROOT / "web_portal"
def _resolve_jwt_secret() -> str:
    env_sec = os.environ.get("JWT_SECRET", "").strip()
    if env_sec:
        return env_sec
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    try:
        if key_file.exists():
            saved = key_file.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
        key_file.parent.mkdir(parents=True, exist_ok=True)
        fresh = secrets.token_urlsafe(48)
        key_file.write_text(fresh, encoding="utf-8")
        return fresh
    except Exception:
        return secrets.token_urlsafe(48)


JWT_SECRET = _resolve_jwt_secret()
JWT_ALGO = "HS256"
GUEST_COOKIE_NAME = "zopa_sid"
AUTH_COOKIE_NAME = "zopa_auth"
REFRESH_COOKIE_NAME = "zopa_refresh"
LOGGED_OUT_COOKIE_NAME = "zopa_logged_out"
RELEASE_TAG = ZOPALISH_RELEASE_TAG

_REVOKED_JTI_RAM: dict[str, int] = {}
_LOGIN_FAIL_BUCKETS: dict[str, list[float]] = {}


def _is_guest_uid(uid: str) -> bool:
    clean = (uid or "").strip()
    return (not clean) or clean == "guest" or clean.startswith("g_")


async def _is_token_revoked(jti: str) -> bool:
    clean = (jti or "").strip()
    if not clean:
        return False
    now_ts = int(time.time())
    exp_cached = _REVOKED_JTI_RAM.get(clean)
    if exp_cached is not None:
        if exp_cached == 0 or exp_cached >= now_ts - 60:
            return True
    try:
        if not cloud_db._initialized:
            await cloud_db.init()
        row = await cloud_db.query_one("SELECT jti FROM revoked_tokens WHERE jti = ?", (clean,))
        if row:
            _REVOKED_JTI_RAM[clean] = now_ts + 86400
            return True
    except Exception:
        pass
    return False


async def _revoke_token(jti: str, user_id: str = "", exp: int = 0) -> None:
    clean = (jti or "").strip()
    if not clean:
        return
    now_ts = int(time.time())
    _REVOKED_JTI_RAM[clean] = exp or (now_ts + 30 * 86400)
    try:
        if not cloud_db._initialized:
            await cloud_db.init()
        await cloud_db.execute(
            "INSERT INTO revoked_tokens(jti, user_id, expires_at, revoked_at) VALUES (?, ?, ?, ?) ON CONFLICT(jti) DO NOTHING",
            (clean, user_id[:64], int(exp or 0), datetime.now(timezone.utc).isoformat()),
        )
        await cloud_db.execute(
            "UPDATE auth_sessions SET revoked = 1 WHERE token_jti = ?",
            (clean,),
        )
    except Exception:
        pass


def _extract_raw_jwt(request: Request) -> tuple[str, str]:
    """Return `(token, source)` checking Authorization Bearer first, then `zopa_auth` cookie."""
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        if tok:
            return tok, "bearer"
    ck = (request.cookies.get(AUTH_COOKIE_NAME) or "").strip()
    if ck:
        return ck, "cookie"
    return "", ""


def _is_https_request(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto.startswith("https")


SESSION_INACTIVITY_DAYS = 15
SESSION_INACTIVITY_SECONDS = SESSION_INACTIVITY_DAYS * 86400


def _set_auth_cookie(response: Response, token: str, request: Request, remember: bool = True) -> None:
    max_age = SESSION_INACTIVITY_SECONDS if remember else None
    secure = _is_https_request(request)
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
        max_age=max_age,
    )
    response.delete_cookie(key=LOGGED_OUT_COOKIE_NAME, path="/")


def _set_refresh_cookie(response: Response, refresh_token: str, request: Request, remember: bool = True) -> None:
    if not refresh_token:
        return
    max_age = SESSION_INACTIVITY_SECONDS if remember else 14 * 86400
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
        max_age=max_age,
    )


def _clear_auth_cookies(response: Response, request: Request, *, set_logged_out: bool = True) -> None:
    for ck in (AUTH_COOKIE_NAME, REFRESH_COOKIE_NAME, GUEST_COOKIE_NAME, "zopa_session", "zopa_token", "access_token"):
        response.delete_cookie(key=ck, path="/")
        response.delete_cookie(key=ck, path="/next")
    if set_logged_out:
        response.set_cookie(
            key=LOGGED_OUT_COOKIE_NAME,
            value="1",
            httponly=True,
            samesite="lax",
            secure=_is_https_request(request),
            path="/",
            max_age=7 * 86400,
        )


def _check_login_rate_limit(request: Request, username: str) -> None:
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "local")).split(",")[0].strip()
    key = f"{ip}:{username.strip().lower()[:40]}"
    now = time.monotonic()
    recent = [t for t in _LOGIN_FAIL_BUCKETS.get(key, []) if now - t < 300.0]
    _LOGIN_FAIL_BUCKETS[key] = recent
    if len(recent) >= 12:
        raise HTTPException(
            status_code=429,
            detail="Quá nhiều lần đăng nhập sai. Vui lòng thử lại sau ít phút.",
        )


def _record_login_failure(request: Request, username: str) -> None:
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "local")).split(",")[0].strip()
    key = f"{ip}:{username.strip().lower()[:40]}"
    now = time.monotonic()
    recent = [t for t in _LOGIN_FAIL_BUCKETS.get(key, []) if now - t < 300.0]
    recent.append(now)
    _LOGIN_FAIL_BUCKETS[key] = recent


def _clear_login_failures(request: Request, username: str) -> None:
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "local")).split(",")[0].strip()
    _LOGIN_FAIL_BUCKETS.pop(f"{ip}:{username.strip().lower()[:40]}", None)


def _require_not_revoked_bearer(request: Request) -> None:
    if getattr(getattr(request, "state", None), "token_invalid", False):
        raise HTTPException(
            status_code=401,
            detail="Phiên đăng nhập đã hết hạn hoặc đã đăng xuất. Vui lòng đăng nhập lại.",
            headers={"WWW-Authenticate": "Bearer"},
        )

# Concurrency controls for 200+ async users
_RO_DB_SEMAPHORE = asyncio.Semaphore(32)
_YT_RAM_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_YT_RAM_CACHE_MAX = 200
_LOOKUP_RAM_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_LOOKUP_RAM_CACHE_MAX = 1000

DEFAULT_SETTINGS: dict[str, str] = {
    "ai_provider": "offline",
    "ollama_url": "http://localhost:11434",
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

WEAK_TOPIC_LABELS: dict[str, str] = {
    "Tenses": "Thì động từ & Hòa hợp thì",
    "Prepositions": "Giới từ & Cụm giới từ",
    "Reading Inference": "Suy luận ngữ cảnh Đọc hiểu",
    "T/F/NG Logic": "Bẫy True / False / Not Given",
    "Paraphrase": "Nhận diện Paraphrase đồng nghĩa",
    "Listening Distractors": "Bẫy tự sửa & Nhiễu thông tin Nghe",
    "Business Vocab": "Từ vựng Thương mại & Công sở TOEIC",
    "Cohesion": "Liên kết mạch văn & Từ nối",
    "Participles": "Mệnh đề phân từ & Rút gọn",
}

PLACEMENT_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": "p1",
        "cefr": "A1",
        "prompt": "She ____ to English class every Tuesday and Thursday.",
        "options": ["go", "goes", "going", "is go"],
        "answer_index": 1,
        "explanation_vi": "Thì hiện tại đơn với chủ ngữ ngôi thứ 3 số ít 'She' dùng 'goes'.",
    },
    {
        "id": "p2",
        "cefr": "A2",
        "prompt": "We haven't seen each other ____ we graduated from high school.",
        "options": ["for", "during", "since", "while"],
        "answer_index": 2,
        "explanation_vi": "'Since' đi với mốc thời gian (mệnh đề quá khứ đơn) trong thì hiện tại hoàn thành.",
    },
    {
        "id": "p3",
        "cefr": "B1",
        "prompt": "If the company had invested earlier, it ____ a larger market share today.",
        "options": ["will hold", "would hold", "held", "had held"],
        "answer_index": 1,
        "explanation_vi": "Câu điều kiện hỗn hợp (Mixed Conditional): giả thiết quá khứ (had V3) -> kết quả hiện tại (would + V).",
    },
    {
        "id": "p4",
        "cefr": "B1",
        "prompt": "The quarterly report must be submitted ____ Friday at 5 p.m.",
        "options": ["until", "by", "within", "along"],
        "answer_index": 1,
        "explanation_vi": "'By + mốc thời gian' mang nghĩa 'trước hoặc chậm nhất vào lúc'.",
    },
    {
        "id": "p5",
        "cefr": "B2",
        "prompt": "____ the initial budget constraints, the engineering team delivered the prototype ahead of schedule.",
        "options": ["Although", "Despite", "However", "Whereas"],
        "answer_index": 1,
        "explanation_vi": "'Despite' + cụm danh từ ('the initial budget constraints'); 'Although' cần một mệnh đề.",
    },
    {
        "id": "p6",
        "cefr": "B2",
        "prompt": "Choose the closest academic synonym for 'make the problem worse':",
        "options": ["mitigate", "alleviate", "exacerbate", "stabilize"],
        "answer_index": 2,
        "explanation_vi": "'Exacerbate' nghĩa là làm trầm trọng thêm vấn đề (rất hay gặp trong IELTS Writing/Reading).",
    },
    {
        "id": "p7",
        "cefr": "C1",
        "prompt": "Seldom ____ such a comprehensive analysis of urban transport emissions.",
        "options": ["we have encountered", "have we encountered", "we encountered", "did we encountered"],
        "answer_index": 1,
        "explanation_vi": "Đảo ngữ với trạng từ phủ định đầu câu 'Seldom' -> đảo trợ động từ 'have' lên trước chủ ngữ 'we'.",
    },
    {
        "id": "p8",
        "cefr": "C1",
        "prompt": "The CEO's remarks were deliberately ____, leaving journalists guessing about the merger.",
        "options": ["ambiguous", "transparent", "unanimous", "redundant"],
        "answer_index": 0,
        "explanation_vi": "'Ambiguous' = mơ hồ, đa nghĩa; khớp ngữ cảnh khiến báo giới phải đoán.",
    },
    {
        "id": "p9",
        "cefr": "C2",
        "prompt": "Had it not been for the whistleblower's testimony, the fraud might have gone ____ for years.",
        "options": ["undetected", "undetecting", "undetect", "to undetect"],
        "answer_index": 0,
        "explanation_vi": "'Go + past participle (adj)' mang nghĩa giữ nguyên trạng thái (go undetected = không bị phát hiện).",
    },
    {
        "id": "p10",
        "cefr": "C2",
        "prompt": "Which sentence demonstrates the most natural Band 8.5+ academic cohesion?",
        "options": [
            "In today's fast-paced world, AI plays a pivotal role, however it has drawbacks.",
            "While automation boosts industrial output, it simultaneously displaces routine clerical roles.",
            "Every coin has two sides and AI is very good for people.",
            "Despite of rapid AI growth, many things remain unclear.",
        ],
        "answer_index": 1,
        "explanation_vi": "Câu B dùng mệnh đề nhượng bộ 'While...' chính xác, súc tích và không dính văn mẫu AI hay comma splice.",
    },
]


# ---------------------------------------------------------------------------
# Read-Only Curriculum DB Helper (Zero Locks / Zero WAL Creation)
# ---------------------------------------------------------------------------
_EXAM_COLS = "id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr"


_RO_THREAD_LOCAL = threading.local()
_RO_SIG_CACHE: dict[str, Any] = {"sig": None, "checked_at": 0.0}
_RO_SIG_TTL_S = 30.0


def _ro_db_files_sig() -> tuple[tuple[str, int, int], ...]:
    now = time.monotonic()
    cached = _RO_SIG_CACHE.get("sig")
    if cached is not None and (now - float(_RO_SIG_CACHE.get("checked_at") or 0.0)) < _RO_SIG_TTL_S:
        return cached
    parts: list[tuple[str, int, int]] = []
    for fname in ("omni_english.db", "aptis_practice.sqlite", "ultra_exam_bank.sqlite"):
        p = PROJECT_ROOT / "data" / fname
        try:
            st = p.stat()
            parts.append((fname, st.st_mtime_ns, st.st_size))
        except OSError:
            parts.append((fname, 0, 0))
    sig = tuple(parts)
    _RO_SIG_CACHE["sig"] = sig
    _RO_SIG_CACHE["checked_at"] = now
    return sig


def _open_ro_conn(*, exam_catalog=False) -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Curriculum database data/omni_english.db not found.")
    uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Set PRAGMA temp_store BEFORE creating any TEMP VIEW; SQLite wipes temp
    # schema objects when temp_store changes on a connection.
    conn.execute("PRAGMA temp_store = MEMORY;")
    conn.execute("PRAGMA cache_size = -16000;")
    conn.execute("PRAGMA mmap_size = 67108864;")
    if exam_catalog:
        catalog = PROJECT_ROOT / "data" / "aptis_practice.sqlite"
        conn.execute("ATTACH DATABASE ? AS practice", (catalog.resolve().as_uri() + "?mode=ro",))
        ultra_bank = PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite"
        main_has_rev = any(r[1] == "review_state" for r in conn.execute("PRAGMA main.table_info(exam_sets)").fetchall())
        prac_has_rev = any(r[1] == "review_state" for r in conn.execute("PRAGMA practice.table_info(exam_sets)").fetchall())
        if ultra_bank.exists():
            conn.execute("ATTACH DATABASE ? AS ultrabank", (ultra_bank.resolve().as_uri() + "?mode=ro",))
            has_rev = any(r[1] == "review_state" for r in conn.execute("PRAGMA ultrabank.table_info(exam_sets)").fetchall())
            all_have_rev = main_has_rev and prac_has_rev and has_rev
            cols_sql = _EXAM_COLS + (", review_state" if all_have_rev else "")
            p_cols = ", ".join(f"p.{c.strip()}" for c in cols_sql.split(","))
            e_cols = ", ".join(f"e.{c.strip()}" for c in cols_sql.split(","))
            u_cols = ", ".join(f"u.{c.strip()}" for c in cols_sql.split(","))
            rev_filter = "AND COALESCE(u.review_state, 'verified') = 'verified'" if has_rev else ""
            conn.execute(f"""CREATE TEMP VIEW exam_sets AS
                SELECT {p_cols} FROM practice.exam_sets p
                UNION ALL SELECT {e_cols} FROM main.exam_sets e
                WHERE NOT EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.id=e.id OR p.slug=e.slug)
                UNION ALL SELECT {u_cols} FROM ultrabank.exam_sets u
                WHERE NOT EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.id=u.id OR p.slug=u.slug)
                  AND NOT EXISTS (SELECT 1 FROM main.exam_sets e WHERE e.id=u.id OR e.slug=u.slug)
                  {rev_filter}""")
        else:
            all_have_rev = main_has_rev and prac_has_rev
            cols_sql = _EXAM_COLS + (", review_state" if all_have_rev else "")
            p_cols = ", ".join(f"p.{c.strip()}" for c in cols_sql.split(","))
            e_cols = ", ".join(f"e.{c.strip()}" for c in cols_sql.split(","))
            conn.execute(f"""CREATE TEMP VIEW exam_sets AS
                SELECT {p_cols} FROM practice.exam_sets p
                UNION ALL SELECT {e_cols} FROM main.exam_sets e
                WHERE NOT EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.id=e.id OR p.slug=e.slug)""")
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _get_thread_ro_conn(*, exam_catalog: bool = False) -> sqlite3.Connection:
    pool: dict[bool, tuple[tuple[tuple[str, int, int], ...], sqlite3.Connection]] | None = getattr(
        _RO_THREAD_LOCAL, "conns", None
    )
    if pool is None:
        pool = {}
        _RO_THREAD_LOCAL.conns = pool
    sig = _ro_db_files_sig()
    entry = pool.get(bool(exam_catalog))
    if entry is not None and entry[0] == sig:
        return entry[1]
    if entry is not None:
        try:
            entry[1].close()
        except Exception:
            pass
    conn = _open_ro_conn(exam_catalog=exam_catalog)
    pool[bool(exam_catalog)] = (sig, conn)
    return conn


async def run_ro_db(fn, *args, exam_catalog=False, **kwargs):
    async with _RO_DB_SEMAPHORE:
        def _runner():
            conn = _get_thread_ro_conn(exam_catalog=exam_catalog)
            try:
                return fn(conn, *args, **kwargs)
            except sqlite3.OperationalError:
                pool = getattr(_RO_THREAD_LOCAL, "conns", None)
                if isinstance(pool, dict):
                    old = pool.pop(bool(exam_catalog), None)
                    if old is not None:
                        try:
                            old[1].close()
                        except Exception:
                            pass
                conn = _get_thread_ro_conn(exam_catalog=exam_catalog)
                return fn(conn, *args, **kwargs)

        return await asyncio.to_thread(_runner)


def _ro_table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _ro_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    if not _ro_table_exists(conn, table_name):
        return set()
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}


async def ensure_hot_query_indexes_safely() -> dict[str, Any]:
    """
    Create non-destructive `CREATE INDEX IF NOT EXISTS` on hot exam_sets, music_tracks,
    and user_progress filters. Gracefully skips if a SQLite schema is read-only.
    """
    results: dict[str, Any] = {}
    try:
        if cloud_db._initialized:
            await cloud_db.execute(
                "CREATE INDEX IF NOT EXISTS idx_prog_user_kind_item ON user_progress(user_id, kind, item_key)",
                (),
            )
            await cloud_db.execute(
                "CREATE INDEX IF NOT EXISTS idx_exam_attempts_user ON exam_attempts(user_id, exam_id)",
                (),
            )
            results["cloud_db"] = "ok"
    except Exception as exc:
        results["cloud_db"] = f"skipped:{str(exc)[:80]}"

    def _apply_local() -> dict[str, Any]:
        out: dict[str, Any] = {}
        targets: list[tuple[str, Path, list[str]]] = [
            (
                "omni_english.db",
                DB_PATH,
                [
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_upper_type_cefr ON exam_sets(upper(exam_type), upper(COALESCE(cefr, '')))",
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_lower_skill ON exam_sets(lower(skill))",
                    "CREATE INDEX IF NOT EXISTS idx_music_tracks_lower_genre ON music_tracks(lower(genre), id)",
                    "CREATE INDEX IF NOT EXISTS idx_music_tracks_upper_cefr ON music_tracks(upper(cefr), id)",
                ],
            ),
            (
                "aptis_practice.sqlite",
                PROJECT_ROOT / "data" / "aptis_practice.sqlite",
                [
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_upper_type_cefr ON exam_sets(upper(exam_type), upper(COALESCE(cefr, '')))",
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_lower_skill ON exam_sets(lower(skill))",
                ],
            ),
            (
                "ultra_exam_bank.sqlite",
                PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite",
                [
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_upper_type_cefr ON exam_sets(upper(exam_type), upper(COALESCE(cefr, '')))",
                    "CREATE INDEX IF NOT EXISTS idx_exam_sets_lower_skill ON exam_sets(lower(skill))",
                ],
            ),
        ]
        for label, dbp, stmts in targets:
            if not dbp.is_file():
                out[label] = "missing"
                continue
            try:
                conn = sqlite3.connect(str(dbp), timeout=3.0)
                try:
                    for sql in stmts:
                        conn.execute(sql)
                    conn.commit()
                    out[label] = "ok"
                finally:
                    conn.close()
            except Exception as exc:
                out[label] = f"readonly_or_skipped:{str(exc)[:80]}"
        return out

    local_res = await asyncio.to_thread(_apply_local)
    results.update(local_res)
    return results


async def run_explain_query_plan_audit() -> dict[str, Any]:
    """Run EXPLAIN QUERY PLAN on hot exam_sets, music_tracks, and user_progress queries."""
    def _ro_audit() -> dict[str, Any]:
        plans: dict[str, Any] = {}
        conn = _open_ro_conn(exam_catalog=False)
        try:
            hot_queries = {
                "exam_sets_type_cefr": "SELECT count(*) FROM exam_sets WHERE upper(exam_type)='IELTS' AND upper(COALESCE(cefr,''))='B2'",
                "exam_sets_id": "SELECT id, slug, title FROM exam_sets WHERE id=1",
                "music_tracks_genre": "SELECT id, slug, title FROM music_tracks WHERE lower(genre)='pop' ORDER BY id ASC",
                "music_tracks_cefr": "SELECT id, slug, title FROM music_tracks WHERE upper(cefr)='B1' ORDER BY id ASC",
            }
            for name, q in hot_queries.items():
                try:
                    rows = [list(r) for r in conn.execute("EXPLAIN QUERY PLAN " + q).fetchall()]
                    plans[name] = rows
                except Exception as exc:
                    plans[name] = [f"error:{exc}"]
        finally:
            conn.close()
        return plans

    res = await asyncio.to_thread(_ro_audit)
    if cloud_db.backend == "tmp_sqlite_fallback" and cloud_db._sqlite_conn is not None:
        try:
            rows = await cloud_db.query_all(
                "EXPLAIN QUERY PLAN SELECT * FROM user_progress WHERE user_id = ? AND kind = ?",
                ("guest", "placement_result"),
            )
            res["user_progress_lookup"] = rows
        except Exception as exc:
            res["user_progress_lookup"] = [f"error:{exc}"]
    return res


# ---------------------------------------------------------------------------
# Lifespan: CloudUserDB + Background Audio Pre-Warming
# ---------------------------------------------------------------------------
_prewarm_task: asyncio.Task | None = None
_ai_warmup_task: asyncio.Task | None = None
_watchdog_task: asyncio.Task | None = None
_janitor_task: asyncio.Task | None = None
_drive_vault_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    global _prewarm_task, _ai_warmup_task, _watchdog_task, _janitor_task, _drive_vault_task
    await cloud_db.init()
    await _ensure_persistent_jwt_secret()
    await cloud_db.ensure_user("guest")
    await _seed_admin_account()
    if _visit_ai_engine is not None:
        try:
            await _visit_ai_engine.ensure_v24_ai_tables()
        except Exception:
            pass
    try:
        await ensure_hot_query_indexes_safely()
    except Exception:
        pass
    async def _delayed_bg(delay_s: float, coro: Any) -> Any:
        try:
            await asyncio.sleep(delay_s)
            return await coro
        except asyncio.CancelledError:
            try:
                coro.close()
            except Exception:
                pass
            raise

    async def _prewarm_catalog_caches() -> None:
        try:
            await run_ro_db(_get_exam_catalog_index, exam_catalog=True)
            await run_ro_db(_get_stories_catalog)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    _catalog_prewarm_task = asyncio.create_task(_prewarm_catalog_caches())
    _bg_delay = 0.2 if os.environ.get("ZOPA_FAST_STARTUP", "") == "1" else 18.0
    _ai_warmup_task = asyncio.create_task(_delayed_bg(6.0 if _bg_delay > 1 else _bg_delay, ai_engine.warmup_groq_connection()))
    if os.environ.get("OMNI_SKIP_PREWARM", "").strip() != "1":
        _prewarm_task = asyncio.create_task(_delayed_bg(_bg_delay, audio_engine.prewarm_top_clips()))
    _watchdog_task = asyncio.create_task(
        self_healing.watchdog_loop(
            cloud_db,
            audio_engine,
            {"yt": _YT_RAM_CACHE, "lookup": _LOOKUP_RAM_CACHE},
        )
    )
    _janitor_task = asyncio.create_task(
        auto_janitor.janitor_loop(
            audio_engine,
            {"yt": _YT_RAM_CACHE, "lookup": _LOOKUP_RAM_CACHE},
        )
    )
    _storage_care_task = None
    if _auto_storage_care is not None and hasattr(_auto_storage_care, "run_startup_maintenance"):
        _storage_care_task = asyncio.create_task(_delayed_bg(_bg_delay + 4.0, _auto_storage_care.run_startup_maintenance()))
    _zopacrawl_start_task = None
    if _zopacrawl_integration is not None and hasattr(_zopacrawl_integration, "start_zopacrawl_supervisor"):
        _zopacrawl_start_task = asyncio.create_task(_delayed_bg(_bg_delay + 7.0, _zopacrawl_integration.start_zopacrawl_supervisor()))
    if os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip() and os.environ.get("GDRIVE_FOLDER_ID", "").strip():
        _drive_vault_task = asyncio.create_task(cloud_db.drive_vault_loop())
    try:
        yield
    finally:
        for t in (_catalog_prewarm_task, _prewarm_task, _ai_warmup_task, _watchdog_task, _janitor_task, _storage_care_task, _zopacrawl_start_task, _drive_vault_task):
            if t and not t.done():
                t.cancel()
        if _zopacrawl_integration is not None and hasattr(_zopacrawl_integration, "stop_zopacrawl_supervisor"):
            try:
                await _zopacrawl_integration.stop_zopacrawl_supervisor()
            except Exception:
                pass
        await audio_engine.close_audio_engine()
        await cloud_db.close()


app = FastAPI(title="OmniEnglish AI V9.0 Cloud API", version="9.0.0", lifespan=lifespan)

_CURRICULUM_HTTP_CACHE_LOCK = threading.Lock()
_CURRICULUM_HTTP_CACHE: OrderedDict[str, tuple[float, bytes, str, str]] = OrderedDict()
_MAX_CURRICULUM_HTTP_CACHE = 160
_CURRICULUM_HTTP_TTL_S = 300.0
_PUBLIC_CURRICULUM_EXACT_PATHS = frozenset(
    {
        "/api/v17/cefr/matrix",
        "/api/ipa/phonemes",
        "/api/music/tracks",
        "/api/study-guides",
        "/api/immersion/podcasts",
    }
)


@app.middleware("http")
async def zopa_curriculum_cache_middleware(request: Request, call_next):
    if request.method != "GET":
        return await call_next(request)
    path = request.url.path or ""
    is_dict_word = path.startswith("/api/dictionary/word/") and "/" not in path[len("/api/dictionary/word/"):].strip("/")
    if path not in _PUBLIC_CURRICULUM_EXACT_PATHS and not is_dict_word:
        return await call_next(request)
    # Never serve global cached dictionary in_srs state when caller is authenticated
    has_auth = bool((request.headers.get("authorization") or "").strip() or request.cookies.get(AUTH_COOKIE_NAME))
    if is_dict_word and has_auth:
        return await call_next(request)

    cache_key = f"{path}?{request.url.query}" if request.url.query else path
    now = time.monotonic()
    with _CURRICULUM_HTTP_CACHE_LOCK:
        hit = _CURRICULUM_HTTP_CACHE.get(cache_key)
        if hit is not None:
            exp_ts, body_bytes, etag, cache_hdr = hit
            if exp_ts > now:
                _CURRICULUM_HTTP_CACHE.move_to_end(cache_key)
                if (request.headers.get("if-none-match") or "").strip() == etag:
                    return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_hdr, "X-Zopa-RAM-Cache": "HIT"})
                return Response(
                    content=body_bytes,
                    media_type="application/json",
                    headers={"ETag": etag, "Cache-Control": cache_hdr, "X-Zopa-RAM-Cache": "HIT"},
                )
            _CURRICULUM_HTTP_CACHE.pop(cache_key, None)

    resp = await call_next(request)
    ctype = (resp.headers.get("content-type") or "").lower()
    if resp.status_code == 200 and "application/json" in ctype:
        chunks = [chunk async for chunk in resp.body_iterator]
        body_bytes = b"".join(chunks)
        etag = f'W/"{hashlib.sha256(body_bytes).hexdigest()[:16]}"'
        cache_hdr = (
            "public, max-age=3600, s-maxage=86400, stale-while-revalidate=600"
            if is_dict_word
            else "public, max-age=300, s-maxage=1800, stale-while-revalidate=600"
        )
        with _CURRICULUM_HTTP_CACHE_LOCK:
            _CURRICULUM_HTTP_CACHE[cache_key] = (now + _CURRICULUM_HTTP_TTL_S, body_bytes, etag, cache_hdr)
            _CURRICULUM_HTTP_CACHE.move_to_end(cache_key)
            while len(_CURRICULUM_HTTP_CACHE) > _MAX_CURRICULUM_HTTP_CACHE:
                _CURRICULUM_HTTP_CACHE.popitem(last=False)
        headers_out = dict(resp.headers)
        headers_out.pop("content-length", None)
        headers_out["ETag"] = etag
        headers_out["Cache-Control"] = cache_hdr
        headers_out["X-Zopa-RAM-Cache"] = "MISS"
        return Response(content=body_bytes, status_code=200, media_type="application/json", headers=headers_out)
    return resp


app.add_middleware(
    GZipMiddleware,
    minimum_size=500,
)
_extra_cors = [
    o.strip() for o in os.environ.get("EXTRA_CORS_ORIGINS", "").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8090",
        "http://localhost:8090",
        "http://127.0.0.1:8089",
        "http://localhost:8089",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
        "https://zopalish.id.vn",
        "https://www.zopalish.id.vn",
        *_extra_cors,
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sign_guest_cookie(gid: str) -> str:
    sig = hmac.new(JWT_SECRET.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{gid}.{sig}"


def _verify_guest_cookie(raw_cookie: str) -> str | None:
    if not raw_cookie or "." not in raw_cookie:
        return None
    gid, sig = raw_cookie.rsplit(".", 1)
    if not re.fullmatch(r"g_[A-Za-z0-9]{16,40}", gid):
        return None
    expected = hmac.new(JWT_SECRET.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
    if hmac.compare_digest(sig, expected):
        return gid
    return None


@app.middleware("http")
async def zopa_identity_middleware(request: Request, call_next):
    uid: str | None = None
    is_auth = False
    token_invalid = False
    token_jti = ""
    token_exp = 0
    mint_cookie: str | None = None
    path = request.url.path or "/"
    explicit_logged_out = request.cookies.get(LOGGED_OUT_COOKIE_NAME) == "1"

    raw_tok, tok_source = _extract_raw_jwt(request)
    if raw_tok:
        try:
            decoded = jwt.decode(raw_tok, JWT_SECRET, algorithms=[JWT_ALGO])
            sub = str(decoded.get("sub") or "").strip()
            jti = str(decoded.get("jti") or "").strip()
            exp_val = int(decoded.get("exp") or 0)
            if jti and await _is_token_revoked(jti):
                token_invalid = True
            elif sub and not _is_guest_uid(sub):
                uid = _sanitize_uid(sub)
                is_auth = True
                token_jti = jti
                token_exp = exp_val
            else:
                token_invalid = True
        except Exception:
            if tok_source == "bearer":
                token_invalid = True
            elif path.startswith("/api/auth/") or not explicit_logged_out:
                token_invalid = True

    is_signed_out = False
    if not uid:
        cookie_gid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
        if cookie_gid and not explicit_logged_out:
            uid = cookie_gid
        elif not explicit_logged_out and (
            path == "/api/session/whoami"
            or (request.method in ("POST", "PUT", "PATCH", "DELETE") and not path.startswith("/api/auth/"))
        ):
            uid = f"g_{secrets.token_hex(12)}"
            mint_cookie = _sign_guest_cookie(uid)
        else:
            is_signed_out = True
            uid = "guest"

    request.state.resolved_uid = uid
    request.state.is_authenticated = is_auth
    request.state.is_signed_out = is_signed_out
    request.state.token_invalid = token_invalid
    request.state.token_jti = token_jti
    request.state.token_exp = token_exp

    if (
        token_invalid
        and tok_source == "bearer"
        and path.startswith("/api/")
        and path not in (
            "/api/auth/me",
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/refresh",
            "/api/auth/logout",
            "/api/auth/guest",
            "/api/auth/forgot-password",
            "/api/auth/reset-password",
            "/api/version",
        )
    ):
        return JSONResponse(
            status_code=401,
            content={"detail": "Phiên đăng nhập không hợp lệ hoặc đã đăng xuất."},
        )

    is_foreground_priority = (
        path.startswith("/api/ocr/")
        or path.startswith("/api/audio/tts")
        or path.startswith("/api/audio/stream")
        or path.startswith("/api/tts")
        or path.startswith("/api/exams/listening-audio/")
        or (
            path.startswith("/api/v17/classrooms/")
            and ("/documents" in path or "/exams/generate" in path or "/upload" in path)
        )
    )
    t_req_start = time.perf_counter()
    if is_foreground_priority and _zopacrawl_integration is not None and hasattr(_zopacrawl_integration, "set_active_foreground_busy"):
        _zopacrawl_integration.set_active_foreground_busy(1)
    try:
        response = await call_next(request)
    finally:
        if is_foreground_priority and _zopacrawl_integration is not None and hasattr(_zopacrawl_integration, "set_active_foreground_busy"):
            _zopacrawl_integration.set_active_foreground_busy(-1)
    if (
        _visit_ai_engine is not None
        and path.startswith("/api/")
        and path != "/api/v24/visit-signal"
        and not path.startswith("/api/v24/admin/zopacrawl")
    ):
        _visit_ai_engine.record_foreground_latency_ms((time.perf_counter() - t_req_start) * 1000.0)
    if mint_cookie:
        response.set_cookie(
            key=GUEST_COOKIE_NAME,
            value=mint_cookie,
            httponly=True,
            samesite="lax",
            secure=_is_https_request(request),
            path="/",
            max_age=2592000,
        )
    return response


# ---------------------------------------------------------------------------
# Auth & User Identity Helpers
# ---------------------------------------------------------------------------
async def _ensure_persistent_jwt_secret() -> None:
    """Keep JWT signing key identical across cloud container restarts using Turso/CloudUserDB."""
    global JWT_SECRET
    if os.environ.get("JWT_SECRET", "").strip():
        return
    try:
        stored = await cloud_db.get_system_setting("jwt_signing_secret", None)
        if isinstance(stored, dict) and isinstance(stored.get("secret"), str) and len(stored["secret"]) >= 32:
            JWT_SECRET = stored["secret"]
            try:
                key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
                key_file.parent.mkdir(parents=True, exist_ok=True)
                key_file.write_text(JWT_SECRET, encoding="utf-8")
            except Exception:
                pass
            return
        await cloud_db.set_system_setting("jwt_signing_secret", {"secret": JWT_SECRET})
    except Exception:
        pass


def _hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _extract_jwt_jti(token: str) -> str:
    try:
        decoded = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        return str(decoded.get("jti") or "").strip()
    except Exception:
        return ""


async def _issue_refresh_session(uid: str, token_jti: str, remember: bool = True) -> str:
    raw_refresh = f"zpr_{secrets.token_urlsafe(36)}"
    rhash = _hash_refresh_token(raw_refresh)
    ttl_sec = SESSION_INACTIVITY_SECONDS if remember else 14 * 86400
    now_ts = int(time.time())
    exp_ts = now_ts + ttl_sec
    sid = f"ses_{secrets.token_hex(12)}"
    try:
        await cloud_db.execute(
            """
            INSERT INTO auth_sessions(session_id, user_id, token_jti, refresh_token_hash, expires_at, last_active_at, revoked)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (sid, uid, token_jti, rhash, exp_ts, now_ts),
        )
    except Exception:
        pass
    return raw_refresh


def _create_jwt(user_id: str, username: str, role: str = "student", remember: bool = True) -> str:
    now = datetime.now(timezone.utc)
    ttl = timedelta(days=30) if remember else timedelta(hours=12)
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "jti": secrets.token_hex(16),
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


async def _seed_admin_account() -> None:
    admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    admin_pw = (os.environ.get("ADMIN_PASSWORD", "") or "").strip()
    if not admin_email or not admin_pw:
        return
    pw_hash = await _hash_password(admin_pw)
    today = date.today().isoformat()
    # Demote legacy admin email if it exists separately from the configured admin account
    if admin_email != "admin@omnienglish.ai":
        await cloud_db.execute(
            "UPDATE users SET role = 'student' WHERE lower(email) = 'admin@omnienglish.ai' AND id != 'u_admin_root'",
            (),
        )
    existing = await cloud_db.query_one(
        "SELECT id FROM users WHERE id = 'u_admin_root' OR lower(email) = ? ORDER BY CASE WHEN id = 'u_admin_root' THEN 0 ELSE 1 END LIMIT 1",
        (admin_email,),
    )
    if existing:
        await cloud_db.execute(
            """
            UPDATE users
            SET email = ?, password_hash = ?, role = 'admin', plan = 'promax',
                display_name = 'Quản Trị Viên Zopalish', cefr_level = 'C2'
            WHERE id = ?
            """,
            (admin_email, pw_hash, str(existing["id"])),
        )
    else:
        await cloud_db.execute(
            """
            INSERT INTO users(id, username, email, password_hash, display_name, role, plan, cefr_level, target_exam, streak_days, xp, level, last_study_date)
            VALUES ('u_admin_root', 'admin', ?, ?, 'Quản Trị Viên Zopalish', 'admin', 'promax', 'C2', 'IELTS', 365, 9999, 40, ?)
            """,
            (admin_email, pw_hash, today),
        )
        await cloud_db.execute(
            "INSERT INTO user_decks(user_id, name, description) VALUES ('u_admin_root', 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định') ON CONFLICT(user_id, name) DO NOTHING",
            (),
        )


def _public_base_url(request: Request) -> str:
    env_base = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if env_base:
        return env_base
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc or "").split(",")[0].strip()
    if host and "zopalish.id.vn" in host:
        proto = "https"
    if host:
        return f"{proto}://{host}"
    return str(request.base_url).rstrip("/")


_GOOGLE_CLIENT_ID_RE = re.compile(r"^\d{6,20}-[a-zA-Z0-9_-]{10,64}\.apps\.googleusercontent\.com$")


def _is_valid_google_client_id(cid: str) -> bool:
    return bool(_GOOGLE_CLIENT_ID_RE.fullmatch((cid or "").strip()))


def _mask_google_client_id(cid: str) -> str:
    clean = (cid or "").strip()
    if len(clean) <= 16:
        return "***" if clean else ""
    return f"{clean[:8]}...{clean[-26:]}"


async def _get_oauth_config() -> dict[str, Any]:
    saved = await cloud_db.get_system_setting("oauth_config", {}) or {}
    cid = (os.environ.get("GOOGLE_CLIENT_ID", "").strip() or str(saved.get("google_client_id") or "").strip())
    csec = (os.environ.get("GOOGLE_CLIENT_SECRET", "").strip() or str(saved.get("google_client_secret") or "").strip())
    cid_valid = _is_valid_google_client_id(cid)
    return {
        "google_client_id": cid if cid_valid else "",
        "google_client_id_raw": cid,
        "google_client_id_valid": cid_valid,
        "google_client_secret": csec,
        "google_oauth_enabled": bool(cid_valid and csec),
        "facebook_app_id": (os.environ.get("FACEBOOK_APP_ID", "").strip() or str(saved.get("facebook_app_id") or "").strip()),
        "facebook_app_secret": (os.environ.get("FACEBOOK_APP_SECRET", "").strip() or str(saved.get("facebook_app_secret") or "").strip()),
    }


def _make_oauth_state(provider: str) -> str:
    payload = {
        "p": provider,
        "nonce": secrets.token_hex(8),
        "exp": int(time.time()) + 600,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(JWT_SECRET.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    return f"{raw}.{sig}"


def _verify_oauth_state(state: str, expected_provider: str) -> bool:
    try:
        raw, sig = state.split(".", 1)
        expected_sig = hmac.new(JWT_SECRET.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(sig, expected_sig):
            return False
        pad = "=" * ((4 - len(raw) % 4) % 4)
        data = json.loads(base64.urlsafe_b64decode(raw + pad).decode("utf-8"))
        return data.get("p") == expected_provider and int(data.get("exp") or 0) >= int(time.time())
    except Exception:
        return False


async def _upsert_social_user(
    *,
    provider: str,
    provider_id: str,
    email: str,
    name: str,
) -> tuple[dict[str, Any], str]:
    id_col = "google_sub" if provider == "google" else "facebook_id"
    clean_email = email.strip().lower()
    existing = None
    if provider_id:
        existing = await cloud_db.query_one(
            f"SELECT * FROM users WHERE ({id_col} != '' AND {id_col} = ?) OR (? != '' AND lower(email) = ?) LIMIT 1",
            (provider_id, clean_email, clean_email),
        )
    elif clean_email:
        existing = await cloud_db.query_one(
            "SELECT * FROM users WHERE email != '' AND lower(email) = ? LIMIT 1",
            (clean_email,),
        )

    if existing:
        uid = str(existing["id"])
        if existing.get(id_col) and existing[id_col] != provider_id:
            raise HTTPException(status_code=403, detail="Tài khoản này đã liên kết với danh tính khác.")
        if existing.get("role") == "admin" and not existing.get(id_col):
            raise HTTPException(status_code=403, detail="Vui lòng đăng nhập quản trị bằng mật khẩu.")
        updates: list[str] = []
        params: list[Any] = []
        if provider_id and not existing.get(id_col):
            updates.append(f"{id_col} = ?")
            params.append(provider_id)
        if clean_email and not existing.get("email"):
            updates.append("email = ?")
            params.append(clean_email)
        if updates:
            await cloud_db.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", (*params, uid))
        user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    else:
        raw_base = clean_email.split("@")[0] if clean_email else f"{provider}_{provider_id[-8:]}"
        base_uname = re.sub(r"[^a-z0-9_]", "", raw_base.lower()) or f"{provider}_user"
        uname = base_uname[:24]
        dup = await cloud_db.query_one("SELECT id FROM users WHERE lower(username) = ?", (uname,))
        if dup:
            uname = f"{uname[:18]}_{uuid.uuid4().hex[:5]}"
        role = "student"
        plan = "free"
        uid = f"u_{uuid.uuid4().hex[:16]}"
        today = date.today().isoformat()
        disp = (name or uname).strip()[:80]
        await cloud_db.execute(
            f"""
            INSERT INTO users(id, username, email, password_hash, display_name, role, plan, {id_col}, cefr_level, target_exam, streak_days, xp, level, last_study_date)
            VALUES (?, ?, ?, '', ?, ?, ?, ?, '', 'IELTS', 1, 20, 1, ?)
            """,
            (uid, uname, clean_email, disp, role, plan, provider_id, today),
        )
        await cloud_db.execute(
            "INSERT INTO user_decks(user_id, name, description) VALUES (?, 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định')",
            (uid,),
        )
        user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))

    assert user is not None
    token = _create_jwt(str(user["id"]), str(user["username"]), str(user.get("role") or "student"))
    return await _sanitize_user(user), token


def _looks_like_phone(val: str) -> bool:
    s = (val or "").strip()
    if not s:
        return False
    digits = re.sub(r"\D", "", s)
    return 8 <= len(digits) <= 15 and bool(re.match(r"^\+?[\d\s\-().]+$", s))


def _looks_like_email(val: str) -> bool:
    s = (val or "").strip()
    return "@" in s and bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", s))


async def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    pii_keys = (
        "password_hash",
        "reset_code",
        "reset_code_exp",
        "email",
        "phone",
        "google_sub",
        "facebook_id",
        "full_name",
        "address",
        "birthday",
    )
    safe = {
        k: v
        for k, v in user.items()
        if k not in pii_keys
    }
    raw_uname = str(safe.get("username") or "").strip()
    if _looks_like_phone(raw_uname) or _looks_like_email(raw_uname):
        safe["username"] = f"hocvien_{str(safe.get('id') or 'anon')[-4:]}"
    raw_disp = str(safe.get("display_name") or "").strip()
    if not raw_disp or _looks_like_phone(raw_disp) or _looks_like_email(raw_disp):
        safe["display_name"] = "Học viên"
    safe["role"] = str(safe.get("role") or "student")
    safe["plan"] = str(safe.get("plan") or "free")
    safe["next_level_xp"] = int(safe.get("level") or 1) * 250
    safe["monetization_enabled"] = MONETIZATION_ENABLED
    if not MONETIZATION_ENABLED:
        safe["effective_plan"] = "free"
        safe["effective_plan_meta"] = {"source": "free_access", "monetization_enabled": False}
        safe["global_trial_active"] = False
        return safe
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    eff_plan, eff_meta = promo_engine.resolve_effective_plan(safe, cfg)
    safe["effective_plan"] = eff_plan
    safe["effective_plan_meta"] = eff_meta
    safe["global_trial_active"] = promo_engine.is_global_trial_active(cfg)
    return safe


async def require_admin(request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=403, detail="Yêu cầu đăng nhập Quản trị viên (Admin).")
    uid = resolve_user_id(request)
    if _is_guest_uid(uid):
        raise HTTPException(status_code=403, detail="Yêu cầu quyền Quản trị viên (Admin).")
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    if not user or str(user.get("role") or "") != "admin":
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập Bảng Điều Khiển Admin.")
    return user


def _sanitize_uid(raw: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_\-\.]", "", (raw or "").strip())[:64]
    return clean or f"g_{secrets.token_hex(8)}"


def resolve_user_id(request: Request) -> str:
    """
    Strictly server-derived identity:
      1. Middleware-verified authenticated JWT (`request.state.resolved_uid`)
      2. Valid non-revoked Bearer JWT `sub` or `zopa_auth` HttpOnly cookie
      3. Verified HMAC-signed HttpOnly `zopa_sid` guest session cookie
    NEVER trusts spoofable query params or headers.
    """
    state_uid = getattr(getattr(request, "state", None), "resolved_uid", "")
    if state_uid and not getattr(getattr(request, "state", None), "token_invalid", False):
        return str(state_uid)
    raw_tok, _ = _extract_raw_jwt(request)
    if raw_tok and not getattr(getattr(request, "state", None), "token_invalid", False):
        try:
            decoded = jwt.decode(raw_tok, JWT_SECRET, algorithms=[JWT_ALGO])
            sub = str(decoded.get("sub") or "").strip()
            if sub and not _is_guest_uid(sub):
                return _sanitize_uid(sub)
        except Exception:
            pass
    cookie_gid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    if cookie_gid:
        return cookie_gid
    return f"g_{secrets.token_hex(12)}"


def _resolve_ws_user_id(websocket: WebSocket) -> str:
    token = (websocket.query_params.get("token") or "").strip()
    if token:
        try:
            decoded = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
            sub = str(decoded.get("sub") or "").strip()
            if sub:
                return _sanitize_uid(sub)
        except Exception:
            pass
    cookie_gid = _verify_guest_cookie(websocket.cookies.get(GUEST_COOKIE_NAME, ""))
    if cookie_gid:
        return cookie_gid
    return f"ws_{secrets.token_hex(8)}"


async def _hash_password(password: str) -> str:
    return await asyncio.to_thread(
        lambda: bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    )


async def _verify_password(password: str, pw_hash: str) -> bool:
    if not pw_hash:
        return False
    return await asyncio.to_thread(
        lambda: bcrypt.checkpw(password.encode("utf-8"), pw_hash.encode("utf-8"))
    )


# ---------------------------------------------------------------------------
# Shared Text / Transcript / FTS Helpers
# ---------------------------------------------------------------------------
def build_fts_query(raw: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9\u00C0-\u1EF9]+", raw or "")
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens[:6])


def _xray_sentence(text: str) -> str:
    return re.sub(r"([bcdfghjklmnpqrstvwxyz])\s+([aeiou])", r"\1‿\2", text, flags=re.IGNORECASE)


def estimate_cefr(text: str) -> str:
    words = re.findall(r"[A-Za-z]+", text or "")
    if not words:
        return "B1"
    avg_len = sum(len(w) for w in words) / len(words)
    long_words = sum(1 for w in words if len(w) >= 8)
    wc = len(words)
    score = avg_len * 1.1 + (long_words / wc) * 8.0 + min(3.0, wc / 10.0)
    if score < 5.6:
        return "A1"
    if score < 6.8:
        return "A2"
    if score < 8.0:
        return "B1"
    if score < 9.3:
        return "B2"
    if score < 10.8:
        return "C1"
    return "C2"


ALLOWED_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


def validate_youtube_import_target(url_or_id: str) -> str:
    """Validate strictly against YouTube hosts / bare ID / @handle; block SSRF & local/arbitrary URLs."""
    from urllib.parse import urlparse

    s = (url_or_id or "").strip()
    if not s:
        raise HTTPException(status_code=400, detail="Vui lòng nhập đường dẫn YouTube hợp lệ.")
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    if re.fullmatch(r"@[A-Za-z0-9_.\-]{2,60}", s):
        return s
    parsed = urlparse(s)
    if parsed.scheme.lower() not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ đường dẫn https:// của YouTube (không nhận file:// hoặc giao thức lạ).")
    host = (parsed.hostname or "").strip().lower()
    if host not in ALLOWED_YT_HOSTS:
        raise HTTPException(status_code=400, detail=f"Nguồn không hợp lệ ({host or 'unknown'}). Chỉ cho phép tên miền youtube.com hoặc youtu.be.")
    return s


def extract_youtube_id(url_or_id: str) -> str | None:
    s = (url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    m = re.search(r"(?:v=|/v/|youtu\.be/|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else None


def _clean_transcript_items(raw_items: list[Any]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    buf_text: list[str] = []
    buf_start: float | None = None
    buf_end: float = 0.0

    for item in raw_items:
        txt = getattr(item, "text", None) if not isinstance(item, dict) else item.get("text")
        start = float(getattr(item, "start", 0.0) if not isinstance(item, dict) else item.get("start", 0.0))
        dur = float(getattr(item, "duration", 2.5) if not isinstance(item, dict) else item.get("duration", 2.5))
        txt = html.unescape(str(txt or "")).replace("\n", " ")
        txt = re.sub(r"\[[^\]]*\]", "", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue

        if buf_start is None:
            buf_start = start
        buf_text.append(txt)
        buf_end = max(buf_end, start + max(0.8, dur))

        joined = " ".join(buf_text).strip()
        span = buf_end - buf_start
        if (joined.endswith((".", "!", "?")) and len(joined) >= 20) or span >= 6.0 or len(joined) >= 95:
            cleaned.append(
                {
                    "idx": len(cleaned),
                    "start": round(buf_start, 2),
                    "start_sec": round(buf_start, 2),
                    "duration": round(max(1.5, min(10.0, span)), 2),
                    "duration_sec": round(max(1.5, min(10.0, span)), 2),
                    "text": joined,
                    "cefr": estimate_cefr(joined),
                    "xray": _xray_sentence(joined),
                }
            )
            buf_text = []
            buf_start = None
            buf_end = 0.0

    if buf_text and buf_start is not None:
        joined = " ".join(buf_text).strip()
        cleaned.append(
            {
                "idx": len(cleaned),
                "start": round(buf_start, 2),
                "start_sec": round(buf_start, 2),
                "duration": round(max(1.5, min(10.0, buf_end - buf_start)), 2),
                "duration_sec": round(max(1.5, min(10.0, buf_end - buf_start)), 2),
                "text": joined,
                "cefr": estimate_cefr(joined),
                "xray": _xray_sentence(joined),
            }
        )
    return cleaned


def _vtt_time_to_sec(ts: str) -> float:
    parts = ts.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return 0.0


def _parse_vtt_items(vtt_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    blocks = re.split(r"\r?\n\r?\n+", vtt_text.strip())
    last_lines: list[str] = []
    for blk in blocks:
        lines = [l.strip() for l in blk.splitlines() if l.strip()]
        ts_idx = next((i for i, l in enumerate(lines) if "-->" in l), -1)
        if ts_idx < 0:
            continue
        m = re.search(r"(\d{1,2}:[\d:\.]+)\s*-->\s*(\d{1,2}:[\d:\.]+)", lines[ts_idx])
        if not m:
            continue
        start = _vtt_time_to_sec(m.group(1))
        end = _vtt_time_to_sec(m.group(2))
        dur = end - start
        if dur <= 0.08:
            continue
        raw_lines: list[str] = []
        for l in lines[ts_idx + 1:]:
            clean = re.sub(r"<[^>]+>", "", l)
            clean = html.unescape(clean)
            clean = re.sub(r"\[[^\]]*\]", "", clean)
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                raw_lines.append(clean)
        if not raw_lines:
            continue
        if last_lines and raw_lines[0] == last_lines[-1] and len(raw_lines) > 1:
            new_part = " ".join(raw_lines[1:]).strip()
        elif last_lines and raw_lines == last_lines:
            continue
        else:
            new_part = " ".join(raw_lines).strip()
        last_lines = raw_lines
        if new_part:
            items.append({"start": start, "duration": dur, "text": new_part})
    return items


def _fetch_via_invidious(vid: str) -> list[dict[str, Any]]:
    for base in ("https://yewtu.be", "https://yt.chocolatemoo53.com"):
        try:
            r = httpx.get(f"{base}/api/v1/captions/{vid}", timeout=8.0)
            if r.status_code != 200 or "captions" not in r.text:
                continue
            caps = r.json().get("captions", [])
            en = (
                next((c for c in caps if c.get("languageCode") == "en" and "auto" not in (c.get("label") or "").lower()), None)
                or next((c for c in caps if (c.get("languageCode") or "").startswith("en")), None)
            )
            if not en:
                continue
            vtt_r = httpx.get(base + en["url"], timeout=10.0)
            if vtt_r.status_code == 200 and "WEBVTT" in vtt_r.text[:40]:
                items = _parse_vtt_items(vtt_r.text)
                if len(items) >= 5:
                    return _clean_transcript_items(items)
        except Exception:
            continue
    return []


def _fetch_transcript_via_ytdlp(video_id: str) -> list[dict[str, Any]]:
    ydl_opts = {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en", "en-US", "en-GB", "en-orig"],
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 10,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if not info:
                return []
            subs = info.get("subtitles") or {}
            autos = info.get("automatic_captions") or {}
            tracks = None
            for src in (subs, autos):
                for lang in ("en", "en-US", "en-GB", "en-orig"):
                    if lang in src and src[lang]:
                        tracks = src[lang]
                        break
                if tracks:
                    break
            if not tracks:
                return []
            json3_url = next((t.get("url") for t in tracks if t.get("ext") == "json3" and t.get("url")), None)
            if json3_url:
                r = httpx.get(json3_url, timeout=10.0)
                if r.status_code == 200:
                    data = r.json()
                    raw_items: list[dict[str, Any]] = []
                    for ev in data.get("events", []):
                        segs = ev.get("segs") or []
                        txt = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
                        if txt:
                            raw_items.append(
                                {
                                    "text": txt,
                                    "start": float(ev.get("tStartMs", 0)) / 1000.0,
                                    "duration": max(1.0, float(ev.get("dDurationMs", 2500)) / 1000.0),
                                }
                            )
                    return _clean_transcript_items(raw_items)
    except Exception:
        return []
    return []


def _fetch_transcript_via_groq_whisper(video_id: str) -> list[dict[str, Any]]:
    """Tier 4 fallback: Download compact audio <=12MB into PROJECT_ROOT/.cache & transcribe via Groq whisper-large-v3-turbo."""
    groq_key = ai_engine._get_groq_key()
    if not groq_key:
        return []
    cache_dir = Path(os.environ.get("TMPDIR") or str(PROJECT_ROOT / ".cache"))
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_tpl = str(cache_dir / f"yt_{video_id}_{secrets.token_hex(3)}.%(ext)s")
    downloaded_file: Path | None = None
    try:
        ydl_opts = {
            "format": "bestaudio[filesize<12M]/worstaudio",
            "outtmpl": out_tpl,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 10,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
            if not info:
                return []
            fname = ydl.prepare_filename(info)
            p = Path(fname)
            if p.exists() and p.stat().st_size <= 20 * 1024 * 1024:
                downloaded_file = p

        if not downloaded_file:
            return []

        with downloaded_file.open("rb") as f:
            files = {"file": (downloaded_file.name, f, "audio/webm")}
            data = {"model": "whisper-large-v3-turbo", "response_format": "verbose_json", "language": "en"}
            resp = httpx.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {groq_key}"},
                data=data,
                files=files,
                timeout=16.0,
            )
        if resp.status_code != 200:
            return []
        payload = resp.json()
        raw_items: list[dict[str, Any]] = []
        for seg in payload.get("segments") or []:
            txt = str(seg.get("text") or "").strip()
            if not txt:
                continue
            st = float(seg.get("start") or 0.0)
            en = float(seg.get("end") or (st + 4.0))
            raw_items.append({"text": txt, "start": st, "duration": max(2.0, min(6.0, en - st))})
        return _clean_transcript_items(raw_items)
    except Exception:
        return []
    finally:
        if downloaded_file and downloaded_file.exists():
            try:
                downloaded_file.unlink()
            except Exception:
                pass


def fetch_youtube_transcript_segments_sync(video_id: str) -> list[dict[str, Any]]:
    inv_segs = _fetch_via_invidious(video_id)
    if inv_segs:
        return inv_segs

    api = YouTubeTranscriptApi()
    raw_items: list[Any] = []
    try:
        raw_items = list(api.fetch(video_id, languages=["en", "en-US", "en-GB", "en-AU"]))
    except Exception:
        try:
            tlist = api.list(video_id)
            chosen = None
            for t in tlist:
                if (getattr(t, "language_code", "") or "").startswith("en"):
                    chosen = t
                    break
            if chosen is not None:
                raw_items = list(chosen.fetch())
        except Exception:
            raw_items = []

    if raw_items:
        segs = _clean_transcript_items(raw_items)
        if segs:
            return segs

    ytdlp_segs = _fetch_transcript_via_ytdlp(video_id)
    if ytdlp_segs:
        return ytdlp_segs

    whisper_segs = _fetch_transcript_via_groq_whisper(video_id)
    if whisper_segs:
        return whisper_segs

    raise HTTPException(
        status_code=404,
        detail=f"Video {video_id} không có phụ đề tiếng Anh hoặc đang bị giới hạn truy cập.",
    )


def _put_yt_ram_cache(vid: str, lesson_obj: dict[str, Any]) -> None:
    _YT_RAM_CACHE[vid] = lesson_obj
    _YT_RAM_CACHE.move_to_end(vid)
    while len(_YT_RAM_CACHE) > _YT_RAM_CACHE_MAX:
        _YT_RAM_CACHE.popitem(last=False)


# ---------------------------------------------------------------------------
# Pydantic Payloads
# ---------------------------------------------------------------------------
class RegisterPayload(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    password: str = Field(..., min_length=6, max_length=128)
    email: str = ""
    display_name: str = ""
    role: str = "student"
    cefr_level: str = ""
    target_exam: str = "IELTS"


class GoogleAuthPayload(BaseModel):
    credential: str = ""
    email: str = ""
    name: str = ""
    role: str = "student"


class ForgotPasswordPayload(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)


class ResetPasswordPayload(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)
    code: str = Field(..., min_length=4, max_length=12)
    new_password: str = Field(..., min_length=6, max_length=128)


class CheckoutRequestPayload(BaseModel):
    plan: str = "pro"
    promo_code: str = ""


class AdminSettingsPayload(BaseModel):
    free_trial_promax_enabled: bool | None = None
    promo_codes: dict[str, int] | None = None
    bank_info: dict[str, Any] | None = None
    payment_qr_image: str | None = None
    payment_bank_note: str | None = None


class AdminOAuthPayload(BaseModel):
    google_client_id: str | None = None
    google_client_secret: str | None = None
    facebook_app_id: str | None = None
    facebook_app_secret: str | None = None


class AdminUserPlanPayload(BaseModel):
    plan: str | None = None
    role: str | None = None


class PromoRedeemPayload(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)


class AdminPromoEnginePayload(BaseModel):
    action: str = Field(..., min_length=1, max_length=64)
    enabled: bool | None = None
    days: int | None = None
    start_iso: str | None = None
    end_iso: str | None = None
    code: str | None = None
    kind: str | None = None
    discount_pct: int | None = None
    trial_plan: str | None = None
    trial_days: int | None = None
    title_vi: str | None = None
    expires_at: str | None = None
    applies_to: list[str] | None = None
    user_id: str | None = None
    plan: str | None = None


class LoginPayload(BaseModel):
    username: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=1, max_length=128)
    remember: bool = False


class ChangePasswordPayload(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class CloudSyncPayload(BaseModel):
    profile: dict[str, Any] = Field(default_factory=dict)
    srs_cards: list[dict[str, Any]] = Field(default_factory=list)
    user_progress: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[dict[str, Any]] = Field(default_factory=list)
    pull_only: bool = False
    source_user_id: str = ""


class PlacementSubmitPayload(BaseModel):
    answers: dict[str, int | str] = Field(default_factory=dict)


class Full4SkillPlacementPayload(BaseModel):
    listening_answers: dict[str, int | str] = Field(default_factory=dict)
    reading_answers: dict[str, int | str] = Field(default_factory=dict)
    writing_task1: str = ""
    writing_task2: str = ""
    speaking_responses: dict[str, str] = Field(default_factory=dict)
    elapsed_sec: int = 60


class AdaptiveStartPayload(BaseModel):
    pathway: str = "adaptive_quick"
    age_group: str = "adult"
    goal: str = "general"
    target_exam: str = ""
    question_count: int = 12


class AdaptiveAnswerPayload(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=80)
    question_id: str = Field(..., min_length=1, max_length=80)
    answer_index: int | str


class AdaptiveFinishPayload(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=80)


class PreschoolSubmitPayload(BaseModel):
    answers: dict[str, int | str] = Field(default_factory=dict)


class PersonalizedRoadmapPayload(BaseModel):
    cefr_level: str | None = None
    target_exam: str | None = None
    daily_minutes: int = 30
    weakest_skill: str | None = None
    age_group: str = "adult"
    plan_days: int = 30


class StudyLogPayload(BaseModel):
    skill: str = "general"
    minutes_spent: int = 5
    cards_reviewed: int = 0
    xp_earned: int = 15


class DeckCreatePayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = ""


class SrsAddPayload(BaseModel):
    vocab_id: int | None = None
    word: str | None = None
    deck_id: int | None = None


class SrsReviewPayload(BaseModel):
    card_id: int
    quality: int = Field(..., ge=0, le=5)


class YoutubeImportPayload(BaseModel):
    url: str
    tag: str = "#daily"
    category: str = ""


class YoutubeScorePayload(BaseModel):
    mode: str = "dictation"
    score: int = Field(0, ge=0, le=100)
    last_sentence_idx: int = 0
    minutes_spent: int = 3


class CompleteScorePayload(BaseModel):
    score: int = Field(100, ge=0, le=100)
    minutes_spent: int = 5


class ExamSubmitPayload(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    duration_sec: int = 300
    ai_score: float | None = None
    notes: str = ""
    merged_exam_ids: list[int] = Field(default_factory=list)
    subset_ids: list[str] = Field(default_factory=list)
    attempt_id: str = ""


class ExamAttemptStartPayload(BaseModel):
    exam_id: int = 0
    merged_exam_ids: list[int] = Field(default_factory=list)
    remaining_sec: int = Field(0, ge=0)


class ExamAttemptAutosavePayload(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    flagged: list[str] = Field(default_factory=list)
    notes: str = ""
    remaining_sec: int = Field(0, ge=0)


class AiEvaluatePayload(BaseModel):
    mode: str = "writing"
    text: str = ""
    answer: str = ""
    task_type: str = "task2"
    part: str = "Part 2"
    prompt: str = ""
    duration_sec: int = 60
    model_answer: str = ""
    context: dict[str, Any] = Field(default_factory=dict)


class RoomCreatePayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    kind: str = "voice"
    topic: str = "IELTS Speaking & Vocab"


class CommunityPostPayload(BaseModel):
    title: str = Field(..., min_length=2, max_length=140)
    body: str = Field(..., min_length=2, max_length=4000)
    tag: str = "#ielts"
    author_name: str = ""


class NoteCreatePayload(BaseModel):
    word_or_title: str = Field(..., min_length=1, max_length=120)
    content: str = ""
    tags: str = ""


class ClassroomCreatePayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


class ClassroomJoinPayload(BaseModel):
    code: str = Field(..., min_length=3, max_length=32)


class AssessmentSubmitPayload(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    tab_switches: int = Field(0, ge=0)


class GameCompletePayload(BaseModel):
    mode: str = Field(..., min_length=2, max_length=40)
    cefr: str = Field("ALL", max_length=16)
    score: int = Field(0, ge=0)
    correct: int = Field(0, ge=0)
    total: int = Field(10, ge=1, le=50)
    max_combo: int = Field(0, ge=0)
    duration_sec: int = Field(0, ge=0)
    attempt_id: str = Field("", max_length=80)


class GameSavePayload(BaseModel):
    state: dict[str, Any] = Field(default_factory=dict)
    high_score: int = Field(0, ge=0)


# ---------------------------------------------------------------------------
# Health, Cloud Status & Read-Only DB Proof
# ---------------------------------------------------------------------------
@app.get("/health")
async def health_check(response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return {
        "status": "ok",
        "service": "zopalish",
        "version": "17.0.0-master",
        "build_id": BUILD_ID,
        "release_tag": RELEASE_TAG,
        "cloud_backend": cloud_db.backend,
        "monetization_enabled": MONETIZATION_ENABLED,
    }


@app.get("/api/system/storage-status")
async def get_system_storage_status(request: Request) -> dict[str, Any]:
    try:
        from backend.admin_console_routes import require_admin_strict
        from backend.storage_provider import get_storage_provider
    except ImportError:
        from admin_console_routes import require_admin_strict
        from storage_provider import get_storage_provider

    await require_admin_strict(request)
    provider = get_storage_provider()
    return await asyncio.to_thread(provider.health_status)


@app.get("/api/version")
async def get_api_version() -> dict[str, Any]:
    return {
        "service": "zopalish",
        "version": "17.0.0-master",
        "build_id": BUILD_ID,
        "release_tag": RELEASE_TAG,
        "monetization_enabled": MONETIZATION_ENABLED,
    }


@app.get("/api/session/whoami")
async def session_whoami(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    is_auth = bool(getattr(getattr(request, "state", None), "is_authenticated", False))
    return {
        "ok": True,
        "user_id": uid,
        "is_authenticated": is_auth,
        "guest_isolated": True,
        "build_id": BUILD_ID,
    }


@app.get("/health/ready")
async def readiness_check() -> dict[str, Any]:
    layers_info = await asyncio.to_thread(db_registry.inspect_db_layers, False)
    return {
        "status": "ready" if layers_info["ready"] else "degraded",
        "version": "17.0.0-master",
        "cloud_backend": cloud_db.backend,
        "monetization_enabled": MONETIZATION_ENABLED,
        **layers_info,
    }


@app.get("/api/cloud/status")
async def get_cloud_status() -> dict[str, Any]:
    status = cloud_db.get_status()
    status["audio_cache"] = audio_engine.get_audio_cache_stats()
    status["janitor_status"] = auto_janitor.get_janitor_stats()
    return status


@app.get("/api/db/proof")
async def get_db_proof() -> dict[str, Any]:
    def _collect(conn: sqlite3.Connection) -> dict[str, Any]:
        tables = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        user_tables_forbidden = {
            "users", "user_decks", "srs_cards", "exam_attempts",
            "weak_topics", "study_activity", "user_profile", "app_settings",
        }
        found_user_tables = sorted(user_tables_forbidden.intersection(set(tables)))

        curriculum_tables = [
            "vocab", "vocab_fts", "ipa_phonemes", "videos", "video_segments",
            "grammar_modules", "skill_tracks", "exam_sets", "roadmap_days",
            "storybooks", "podcasts", "media_reels",
        ]
        counts: dict[str, int] = {}
        for t in curriculum_tables:
            if t in tables:
                counts[t] = int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
            else:
                counts[t] = 0

        exam_q_total = 0
        if "exam_sets" in tables:
            exam_q_total = sum(
                len(json.loads(r[0] or "[]"))
                for r in conn.execute("SELECT questions_json FROM exam_sets").fetchall()
            )
        counts["total_exam_questions"] = exam_q_total
        counts["videos_with_transcript"] = (
            int(conn.execute("SELECT COUNT(*) FROM videos WHERE has_transcript = 1").fetchone()[0])
            if "videos" in tables
            else 0
        )
        if "ipa_phonemes" in tables and "youtube_video_id" in _ro_columns(conn, "ipa_phonemes"):
            counts["ipa_with_youtube"] = int(
                conn.execute("SELECT COUNT(*) FROM ipa_phonemes WHERE youtube_video_id != ''").fetchone()[0]
            )

        size_bytes = DB_PATH.stat().st_size if DB_PATH.exists() else 0
        size_mb = round(size_bytes / (1024 * 1024), 2)
        return {
            "read_only": True,
            "tables": tables,
            "user_tables_in_curriculum_db": found_user_tables,
            "zero_user_tables_verified": len(found_user_tables) == 0,
            "counts": counts,
            "size_bytes": size_bytes,
            "size_mb": size_mb,
        }

    proof = await run_ro_db(_collect)
    proof["cloud_status"] = cloud_db.get_status()
    return proof


# ---------------------------------------------------------------------------
# Auth, Placement & Cloud Sync
# ---------------------------------------------------------------------------
@app.post("/api/auth/register")
async def auth_register(payload: RegisterPayload, request: Request, response: Response) -> dict[str, Any]:
    raw_input = payload.username.strip()
    if _looks_like_phone(raw_input) or _looks_like_email(raw_input) or "@" in raw_input:
        raise HTTPException(
            status_code=400,
            detail="Không sử dụng số điện thoại hoặc email làm tên đăng nhập. Vui lòng chọn biệt danh ẩn danh (ví dụ: hocvien_01).",
        )
    uname = re.sub(r"[^A-Za-z0-9_\-\.]", "", raw_input.lower())
    if len(uname) < 2 or uname == "guest":
        raise HTTPException(status_code=400, detail="Biệt danh đăng nhập không hợp lệ.")
    if _looks_like_phone(uname):
        raise HTTPException(
            status_code=400,
            detail="Không sử dụng số điện thoại làm tên đăng nhập. Vui lòng chọn biệt danh ẩn danh (ví dụ: hocvien_01).",
        )
    # Zero-PII policy: never persist personal email or real name on account registration
    email = ""
    existing = await cloud_db.query_one("SELECT id FROM users WHERE lower(username) = ?", (uname,))
    if existing:
        raise HTTPException(status_code=409, detail="Biệt danh đăng nhập đã tồn tại.")

    role = "teacher" if str(payload.role or "").strip().lower() == "teacher" else "student"
    uid = f"u_{uuid.uuid4().hex[:16]}"
    pw_hash = await _hash_password(payload.password)
    disp = "Học viên"
    today = date.today().isoformat()
    raw_cefr = str(payload.cefr_level or "").strip().upper()
    init_cefr = raw_cefr if raw_cefr in CEFR_LEVELS else ""
    await cloud_db.execute(
        """
        INSERT INTO users(id, username, email, password_hash, display_name, role, plan, cefr_level, target_exam, streak_days, xp, level, last_study_date)
        VALUES (?, ?, ?, ?, ?, ?, 'free', ?, ?, 1, 20, 1, ?)
        """,
        (uid, uname, email, pw_hash, disp, role, init_cefr, payload.target_exam.upper(), today),
    )
    await cloud_db.execute(
        "INSERT INTO user_decks(user_id, name, description) VALUES (?, 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định')",
        (uid,),
    )
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    assert user is not None
    safe_user = await _sanitize_user(user)
    safe_user["is_guest"] = False
    token = _create_jwt(uid, uname, role, remember=False)
    refresh_token = await _issue_refresh_session(uid, _extract_jwt_jti(token), remember=False)
    _set_auth_cookie(response, token, request, remember=False)
    _set_refresh_cookie(response, refresh_token, request, remember=False)
    guest_sid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    return {
        "ok": True,
        "token": token,
        "refresh_token": refresh_token,
        "auth_state": "AUTHENTICATED_USER",
        "is_authenticated": True,
        "is_guest": False,
        "has_guest_progress": bool(guest_sid),
        "user": safe_user,
    }


@app.post("/api/auth/login")
async def auth_login(payload: LoginPayload, request: Request, response: Response) -> dict[str, Any]:
    uname = payload.username.strip().lower()
    _check_login_rate_limit(request, uname)
    user = await cloud_db.query_one(
        "SELECT * FROM users WHERE lower(username) = ? OR (email != '' AND lower(email) = ?)",
        (uname, uname),
    )
    if not user or not await _verify_password(payload.password, str(user.get("password_hash") or "")):
        _record_login_failure(request, uname)
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập, email hoặc mật khẩu.")
    _clear_login_failures(request, uname)
    safe_user = await _sanitize_user(user)
    safe_user["is_guest"] = False
    role = str(user.get("role") or "student")
    token = _create_jwt(str(user["id"]), str(user["username"]), role, remember=bool(payload.remember))
    refresh_token = await _issue_refresh_session(str(user["id"]), _extract_jwt_jti(token), remember=bool(payload.remember))
    _set_auth_cookie(response, token, request, remember=bool(payload.remember))
    _set_refresh_cookie(response, refresh_token, request, remember=bool(payload.remember))
    guest_sid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    auth_state = "ADMIN" if role == "admin" else "AUTHENTICATED_USER"
    return {
        "ok": True,
        "token": token,
        "refresh_token": refresh_token,
        "auth_state": auth_state,
        "is_authenticated": True,
        "is_guest": False,
        "has_guest_progress": bool(guest_sid),
        "user": safe_user,
    }


@app.post("/api/auth/refresh")
async def auth_refresh(request: Request, response: Response) -> dict[str, Any]:
    raw_refresh = ""
    try:
        body = await request.json()
        if isinstance(body, dict):
            raw_refresh = str(body.get("refresh_token") or "").strip()
    except Exception:
        pass
    if not raw_refresh:
        raw_refresh = str(request.cookies.get(REFRESH_COOKIE_NAME) or "").strip()
    if not raw_refresh or not raw_refresh.startswith("zpr_"):
        raise HTTPException(status_code=401, detail="Phiên làm mới không hợp lệ.")
    rhash = _hash_refresh_token(raw_refresh)
    sess = await cloud_db.query_one(
        "SELECT session_id, user_id, expires_at, last_active_at, revoked FROM auth_sessions WHERE refresh_token_hash = ? LIMIT 1",
        (rhash,),
    )
    now_ts = int(time.time())
    last_active_ts = int(sess.get("last_active_at") or 0) if sess else 0
    if sess and last_active_ts <= 0 and int(sess.get("expires_at") or 0) > 0:
        # Backfill legacy 90d row conservatively from expires_at
        last_active_ts = now_ts
    inactivity_expired = bool(sess and last_active_ts > 0 and (now_ts - last_active_ts) > SESSION_INACTIVITY_SECONDS)
    if not sess or int(sess.get("revoked") or 0) == 1 or int(sess.get("expires_at") or 0) <= now_ts or inactivity_expired:
        if sess and inactivity_expired:
            try:
                await cloud_db.execute(
                    "UPDATE auth_sessions SET revoked = 1 WHERE session_id = ?",
                    (str(sess["session_id"]),),
                )
            except Exception:
                pass
        raise HTTPException(
            status_code=401,
            detail="Phiên đăng nhập đã hết hạn sau 15 ngày không hoạt động hoặc đã bị thu hồi. Vui lòng đăng nhập lại.",
        )
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (str(sess["user_id"]),))
    if not user:
        raise HTTPException(status_code=401, detail="Tài khoản không còn tồn tại.")
    safe_user = await _sanitize_user(user)
    safe_user["is_guest"] = False
    role = str(user.get("role") or "student")
    new_token = _create_jwt(str(user["id"]), str(user["username"]), role, remember=True)
    new_jti = _extract_jwt_jti(new_token)
    try:
        await cloud_db.execute(
            "UPDATE auth_sessions SET token_jti = ?, last_active_at = ?, expires_at = ? WHERE session_id = ?",
            (new_jti, now_ts, now_ts + SESSION_INACTIVITY_SECONDS, str(sess["session_id"])),
        )
    except Exception:
        pass
    _set_auth_cookie(response, new_token, request, remember=True)
    _set_refresh_cookie(response, raw_refresh, request, remember=True)
    auth_state = "ADMIN" if role == "admin" else "AUTHENTICATED_USER"
    return {
        "ok": True,
        "token": new_token,
        "refresh_token": raw_refresh,
        "auth_state": auth_state,
        "is_authenticated": True,
        "is_guest": False,
        "user": safe_user,
    }


@app.post("/api/auth/logout")
async def auth_logout(request: Request, response: Response) -> dict[str, Any]:
    jti = str(getattr(getattr(request, "state", None), "token_jti", "") or "").strip()
    uid = str(getattr(getattr(request, "state", None), "resolved_uid", "") or "").strip()
    exp = int(getattr(getattr(request, "state", None), "token_exp", 0) or 0)
    raw_tok, _ = _extract_raw_jwt(request)
    if not jti and raw_tok:
        try:
            decoded = jwt.decode(raw_tok, JWT_SECRET, algorithms=[JWT_ALGO])
            jti = str(decoded.get("jti") or "").strip()
            uid = str(decoded.get("sub") or uid).strip()
            exp = int(decoded.get("exp") or 0)
        except Exception:
            pass
    if jti:
        await _revoke_token(jti, uid, exp)
    raw_refresh = str(request.cookies.get(REFRESH_COOKIE_NAME) or "").strip()
    if raw_refresh:
        try:
            await cloud_db.execute(
                "UPDATE auth_sessions SET revoked = 1 WHERE refresh_token_hash = ?",
                (_hash_refresh_token(raw_refresh),),
            )
        except Exception:
            pass
    _clear_auth_cookies(response, request, set_logged_out=True)
    return {"ok": True, "auth_state": "SIGNED_OUT", "is_authenticated": False, "is_guest": False}


@app.delete("/api/auth/me")
async def auth_delete_own_account(request: Request, response: Response) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập để tự xóa tài khoản và dữ liệu.")
    uid = resolve_user_id(request)
    if _is_guest_uid(uid) or uid == "u_admin_root":
        raise HTTPException(status_code=400, detail="Không áp dụng xóa cho phiên khách hoặc tài khoản quản trị gốc.")
    target = await cloud_db.query_one("SELECT id, role FROM users WHERE id = ?", (uid,))
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
    if str(target.get("role") or "").lower() == "admin":
        raise HTTPException(status_code=400, detail="Không thể tự xóa tài khoản quản trị viên tối cao.")
    jti = str(getattr(getattr(request, "state", None), "token_jti", "") or "").strip()
    exp = int(getattr(getattr(request, "state", None), "token_exp", 0) or 0)
    if jti:
        await _revoke_token(jti, uid, exp)
    await cloud_db.delete_user_cascade(uid)
    _clear_auth_cookies(response, request, set_logged_out=True)
    return {
        "ok": True,
        "deleted_user_id": uid,
        "auth_state": "SIGNED_OUT",
        "message_vi": "Đã xóa vĩnh viễn tài khoản và toàn bộ dữ liệu học tập của bạn.",
    }


@app.post("/api/auth/guest")
async def auth_start_guest(request: Request, response: Response) -> dict[str, Any]:
    gid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    if not gid:
        gid = f"g_{secrets.token_hex(12)}"
    user = await cloud_db.ensure_user(gid)
    safe_user = await _sanitize_user(user)
    safe_user["is_guest"] = True
    safe_user["display_name"] = "Khách — Chưa đăng nhập"
    safe_user["username"] = ""
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(key=LOGGED_OUT_COOKIE_NAME, path="/")
    response.set_cookie(
        key=GUEST_COOKIE_NAME,
        value=_sign_guest_cookie(gid),
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
        max_age=2592000,
    )
    return {
        "ok": True,
        "auth_state": "GUEST",
        "is_authenticated": False,
        "is_guest": True,
        "user": safe_user,
    }


@app.post("/api/auth/change-password")
async def auth_change_password(
    payload: ChangePasswordPayload, request: Request, response: Response
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập để đổi mật khẩu.")
    uid = resolve_user_id(request)
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    if not user or not await _verify_password(payload.current_password, str(user.get("password_hash") or "")):
        raise HTTPException(status_code=401, detail="Mật khẩu hiện tại không đúng.")
    new_hash = await _hash_password(payload.new_password)
    await cloud_db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, uid))
    old_jti = str(getattr(getattr(request, "state", None), "token_jti", "") or "").strip()
    old_exp = int(getattr(getattr(request, "state", None), "token_exp", 0) or 0)
    if old_jti:
        await _revoke_token(old_jti, uid, old_exp)
    role = str(user.get("role") or "student")
    new_tok = _create_jwt(uid, str(user["username"]), role, remember=True)
    _set_auth_cookie(response, new_tok, request, remember=True)
    return {"ok": True, "token": new_tok, "message_vi": "Đã đổi mật khẩu và làm mới phiên bảo mật."}


@app.post("/api/auth/migrate-guest")
async def auth_migrate_guest_progress(request: Request, response: Response) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập tài khoản chính thức trước khi đồng bộ dữ liệu Khách.")
    uid = resolve_user_id(request)
    gid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    if not gid or gid == uid:
        return {"ok": True, "migrated_counts": {"srs": 0, "notes": 0, "exams": 0}, "message_vi": "Không có dữ liệu Khách cục bộ để chuyển."}

    migrated = {"srs": 0, "notes": 0, "exams": 0}
    target_deck = await cloud_db.query_one("SELECT id FROM user_decks WHERE user_id = ? ORDER BY id ASC LIMIT 1", (uid,))
    target_deck_id = int(target_deck["id"]) if target_deck else 1
    for card in await cloud_db.query_all("SELECT * FROM srs_cards WHERE user_id = ?", (gid,)):
        exists = await cloud_db.query_one(
            "SELECT id FROM srs_cards WHERE user_id = ? AND word = ?",
            (uid, str(card.get("word") or "")),
        )
        if not exists:
            await cloud_db.execute(
                """
                INSERT INTO srs_cards(user_id, deck_id, vocab_id, word, ease_factor, interval, repetitions, next_review_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    target_deck_id,
                    int(card.get("vocab_id") or 0),
                    str(card.get("word") or ""),
                    float(card.get("ease_factor") or 2.5),
                    int(card.get("interval") or 0),
                    int(card.get("repetitions") or 0),
                    str(card.get("next_review_date") or date.today().isoformat()),
                    str(card.get("status") or "learning"),
                ),
            )
            migrated["srs"] += 1

    for note in await cloud_db.query_all("SELECT * FROM user_notes WHERE user_id = ?", (gid,)):
        exists = await cloud_db.query_one(
            "SELECT id FROM user_notes WHERE user_id = ? AND word_or_title = ?",
            (uid, str(note.get("word_or_title") or "")),
        )
        if not exists:
            await cloud_db.execute(
                "INSERT INTO user_notes(user_id, word_or_title, content, tags, updated_at) VALUES (?, ?, ?, ?, ?)",
                (
                    uid,
                    str(note.get("word_or_title") or ""),
                    str(note.get("content") or ""),
                    str(note.get("tags") or ""),
                    str(note.get("updated_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                ),
            )
            migrated["notes"] += 1

    for att in await cloud_db.query_all("SELECT * FROM exam_attempts WHERE user_id = ?", (gid,)):
        await cloud_db.execute(
            """
            INSERT INTO exam_attempts(user_id, exam_id, title, score, total_questions, duration_sec, detail_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                int(att.get("exam_id") or 0),
                str(att.get("title") or ""),
                float(att.get("score") or 0.0),
                int(att.get("total_questions") or 0),
                int(att.get("duration_sec") or 0),
                str(att.get("detail_json") or "{}"),
                str(att.get("created_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            ),
        )
        migrated["exams"] += 1

    response.delete_cookie(key=GUEST_COOKIE_NAME, path="/")
    return {
        "ok": True,
        "migrated_counts": migrated,
        "message_vi": f"Đã chuyển an toàn {migrated['srs']} thẻ từ vựng, {migrated['notes']} ghi chú, {migrated['exams']} bài thi (không ghi đè tiến độ hiện có).",
    }


@app.get("/api/auth/oauth/health")
async def auth_oauth_health(request: Request) -> dict[str, Any]:
    oauth_cfg = await _get_oauth_config()
    base = _public_base_url(request)
    raw_cid = str(oauth_cfg.get("google_client_id_raw") or "")
    cid_valid = bool(oauth_cfg.get("google_client_id_valid"))
    sec_set = bool(oauth_cfg.get("google_client_secret"))
    err = None
    if not raw_cid or not sec_set:
        err = "missing_google_oauth_credentials"
    elif not cid_valid:
        err = "invalid_google_client_id_format"
    return {
        "ok": True,
        "google_configured": bool(raw_cid and sec_set),
        "google_client_id_valid": cid_valid,
        "google_client_id_masked": _mask_google_client_id(raw_cid),
        "google_oauth_enabled": bool(oauth_cfg.get("google_oauth_enabled")),
        "callback_url": f"{base}/api/auth/google/callback",
        "error": err,
    }


@app.get("/api/auth/google/start")
async def auth_google_start(request: Request) -> RedirectResponse:
    if not ALLOW_THIRD_PARTY_OAUTH:
        return RedirectResponse("/?oauth_disabled=zero_pii", status_code=302)
    oauth_cfg = await _get_oauth_config()
    if not oauth_cfg.get("google_client_id_valid"):
        return RedirectResponse("/?oauth_error=google_client_misconfigured", status_code=302)
    cid = str(oauth_cfg["google_client_id"])
    csec = str(oauth_cfg["google_client_secret"])
    if not cid or not csec:
        return RedirectResponse("/?oauth_error=google_not_configured", status_code=302)
    base = _public_base_url(request)
    params = urlencode(
        {
            "client_id": cid,
            "redirect_uri": f"{base}/api/auth/google/callback",
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "online",
            "prompt": "select_account",
            "state": _make_oauth_state("google"),
        }
    )
    return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)


@app.get("/api/auth/google/callback")
async def auth_google_callback(
    request: Request,
    code: str = Query("", max_length=2048),
    state: str = Query("", max_length=512),
    error: str = Query("", max_length=120),
) -> RedirectResponse:
    if not ALLOW_THIRD_PARTY_OAUTH:
        return RedirectResponse("/?oauth_disabled=zero_pii", status_code=302)
    if error:
        return RedirectResponse(f"/?oauth_error={urlencode({'e': error})[2:]}", status_code=302)
    if not code or not _verify_oauth_state(state, "google"):
        return RedirectResponse("/?oauth_error=google_invalid_state", status_code=302)
    oauth_cfg = await _get_oauth_config()
    cid = oauth_cfg["google_client_id"]
    csec = oauth_cfg["google_client_secret"]
    if not cid or not csec:
        return RedirectResponse("/?oauth_error=google_not_configured", status_code=302)
    base = _public_base_url(request)
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            tok_res = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": cid,
                    "client_secret": csec,
                    "redirect_uri": f"{base}/api/auth/google/callback",
                    "grant_type": "authorization_code",
                },
            )
            if tok_res.status_code != 200:
                return RedirectResponse("/?oauth_error=google_token_failed", status_code=302)
            access_token = str((tok_res.json() or {}).get("access_token") or "")
            if not access_token:
                return RedirectResponse("/?oauth_error=google_token_empty", status_code=302)
            info_res = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_res.status_code != 200:
                return RedirectResponse("/?oauth_error=google_profile_failed", status_code=302)
            info = info_res.json() or {}
        sub = str(info.get("sub") or "").strip()
        email = str(info.get("email") or "").strip().lower()
        name = str(info.get("name") or "").strip()
        if not sub or str(info.get("email_verified")).lower() != "true":
            return RedirectResponse("/?oauth_error=google_no_profile", status_code=302)
        safe_user, jwt_tok = await _upsert_social_user(provider="google", provider_id=sub, email=email, name=name)
        q = urlencode({"oauth_token": jwt_tok, "oauth_provider": "google"})
        redir = RedirectResponse(f"/?{q}", status_code=302)
        _set_auth_cookie(redir, jwt_tok, request, remember=True)
        refresh_tok = await _issue_refresh_session(str(safe_user.get("id") or ""), secrets.token_hex(16), remember=True)
        _set_refresh_cookie(redir, refresh_tok, request, remember=True)
        return redir
    except Exception:
        return RedirectResponse("/?oauth_error=google_exchange_error", status_code=302)


@app.get("/api/auth/facebook/start")
async def auth_facebook_start(request: Request) -> RedirectResponse:
    if not ALLOW_THIRD_PARTY_OAUTH:
        return RedirectResponse("/?oauth_disabled=zero_pii", status_code=302)
    oauth_cfg = await _get_oauth_config()
    app_id = oauth_cfg["facebook_app_id"]
    app_sec = oauth_cfg["facebook_app_secret"]
    if not app_id or not app_sec:
        return RedirectResponse("/?oauth_error=facebook_not_configured", status_code=302)
    base = _public_base_url(request)
    params = urlencode(
        {
            "client_id": app_id,
            "redirect_uri": f"{base}/api/auth/facebook/callback",
            "scope": "email,public_profile",
            "response_type": "code",
            "state": _make_oauth_state("facebook"),
        }
    )
    return RedirectResponse(f"https://www.facebook.com/v20.0/dialog/oauth?{params}", status_code=302)


@app.get("/api/auth/facebook/callback")
async def auth_facebook_callback(
    request: Request,
    code: str = Query("", max_length=2048),
    state: str = Query("", max_length=512),
    error: str = Query("", max_length=120),
) -> RedirectResponse:
    if not ALLOW_THIRD_PARTY_OAUTH:
        return RedirectResponse("/?oauth_disabled=zero_pii", status_code=302)
    if error:
        return RedirectResponse(f"/?oauth_error={urlencode({'e': error})[2:]}", status_code=302)
    if not code or not _verify_oauth_state(state, "facebook"):
        return RedirectResponse("/?oauth_error=facebook_invalid_state", status_code=302)
    oauth_cfg = await _get_oauth_config()
    app_id = oauth_cfg["facebook_app_id"]
    app_sec = oauth_cfg["facebook_app_secret"]
    if not app_id or not app_sec:
        return RedirectResponse("/?oauth_error=facebook_not_configured", status_code=302)
    base = _public_base_url(request)
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            tok_res = await client.get(
                "https://graph.facebook.com/v20.0/oauth/access_token",
                params={
                    "client_id": app_id,
                    "client_secret": app_sec,
                    "redirect_uri": f"{base}/api/auth/facebook/callback",
                    "code": code,
                },
            )
            if tok_res.status_code != 200:
                return RedirectResponse("/?oauth_error=facebook_token_failed", status_code=302)
            access_token = str((tok_res.json() or {}).get("access_token") or "")
            if not access_token:
                return RedirectResponse("/?oauth_error=facebook_token_empty", status_code=302)
            info_res = await client.get(
                "https://graph.facebook.com/me",
                params={"fields": "id,name,email", "access_token": access_token},
            )
            if info_res.status_code != 200:
                return RedirectResponse("/?oauth_error=facebook_profile_failed", status_code=302)
            info = info_res.json() or {}
        fb_id = str(info.get("id") or "").strip()
        email = str(info.get("email") or "").strip().lower()
        name = str(info.get("name") or "").strip()
        if not fb_id:
            return RedirectResponse("/?oauth_error=facebook_no_profile", status_code=302)
        safe_user, jwt_tok = await _upsert_social_user(provider="facebook", provider_id=fb_id, email=email, name=name)
        q = urlencode({"oauth_token": jwt_tok, "oauth_provider": "facebook"})
        redir = RedirectResponse(f"/?{q}", status_code=302)
        _set_auth_cookie(redir, jwt_tok, request, remember=True)
        refresh_tok = await _issue_refresh_session(str(safe_user.get("id") or ""), secrets.token_hex(16), remember=True)
        _set_refresh_cookie(redir, refresh_tok, request, remember=True)
        return redir
    except Exception:
        return RedirectResponse("/?oauth_error=facebook_exchange_error", status_code=302)


@app.post("/api/auth/google")
async def auth_google(payload: GoogleAuthPayload, response: Response, request: Request) -> dict[str, Any]:
    oauth_cfg = await _get_oauth_config()
    google_cid = oauth_cfg["google_client_id"]
    if not payload.credential.strip():
        raise HTTPException(
            status_code=400,
            detail="Vui lòng dùng nút Tiếp tục với Google để chuyển sang trang đăng nhập Google chính thức.",
        )
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": payload.credential.strip()},
            )
        if r.status_code != 200:
            raise HTTPException(status_code=401, detail="Google ID token không hợp lệ.")
        info = r.json()
        if not google_cid or str(info.get("aud") or "") != google_cid:
            raise HTTPException(status_code=401, detail="Google Client ID không khớp.")
        if str(info.get("email_verified") or "").lower() != "true":
            raise HTTPException(status_code=401, detail="Email Google chưa được xác minh.")
        email = str(info.get("email") or "").strip().lower()
        name = str(info.get("name") or "").strip()
        google_sub = str(info.get("sub") or "").strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Lỗi xác thực Google: {exc}") from exc

    safe_user, token = await _upsert_social_user(provider="google", provider_id=google_sub, email=email, name=name)
    safe_user["is_guest"] = False
    refresh_tok = await _issue_refresh_session(str(safe_user.get("id") or ""), secrets.token_hex(16), remember=True)
    _set_auth_cookie(response, token, request, remember=True)
    _set_refresh_cookie(response, refresh_tok, request, remember=True)
    return {
        "ok": True,
        "token": token,
        "refresh_token": refresh_tok,
        "auth_state": "AUTHENTICATED_USER",
        "is_authenticated": True,
        "is_guest": False,
        "user": safe_user,
    }


def _send_reset_email(recipient: str, code: str) -> None:
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = recipient
    message["Subject"] = "Mã khôi phục tài khoản Zopalish"
    message.set_content(f"Mã khôi phục của bạn là {code}. Mã có hiệu lực trong 15 phút.")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=8) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USER"):
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


@app.post("/api/auth/forgot-password")
async def auth_forgot_password(payload: ForgotPasswordPayload) -> dict[str, Any]:
    if not (os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM")):
        raise HTTPException(status_code=503, detail="Email khôi phục chưa được cấu hình. Vui lòng liên hệ quản trị viên.")
    email = payload.email.strip().lower()
    user = await cloud_db.query_one("SELECT id, email FROM users WHERE lower(email) = ?", (email,))
    if user:
        code = f"{secrets.randbelow(900000) + 100000}"
        exp = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        await cloud_db.execute(
            "UPDATE users SET reset_code = ?, reset_code_exp = ? WHERE id = ?",
            (code, exp, str(user["id"])),
        )
        try:
            await asyncio.to_thread(_send_reset_email, str(user["email"]), code)
        except (OSError, smtplib.SMTPException, KeyError, ValueError):
            await cloud_db.execute("UPDATE users SET reset_code = '', reset_code_exp = '' WHERE id = ? AND reset_code = ?", (user["id"], code))
            raise HTTPException(status_code=503, detail="Tạm thời chưa gửi được email khôi phục.")
    return {"ok": True, "message_vi": "Nếu tài khoản tồn tại, bạn sẽ nhận được mã khôi phục qua email."}


@app.post("/api/auth/reset-password")
async def auth_reset_password(payload: ResetPasswordPayload) -> dict[str, Any]:
    email = payload.email.strip().lower()
    user = await cloud_db.query_one("SELECT * FROM users WHERE lower(email) = ?", (email,))
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy email.")
    if str(user.get("reset_code") or "") != payload.code.strip():
        raise HTTPException(status_code=400, detail="Mã xác nhận không đúng.")
    exp_raw = str(user.get("reset_code_exp") or "")
    try:
        if datetime.fromisoformat(exp_raw) < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Mã xác nhận đã hết hạn.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Mã xác nhận không hợp lệ.")
    pw_hash = await _hash_password(payload.new_password)
    await cloud_db.execute(
        "UPDATE users SET password_hash = ?, reset_code = '', reset_code_exp = '' WHERE id = ?",
        (pw_hash, str(user["id"])),
    )
    return {"ok": True, "message_vi": "Đặt lại mật khẩu thành công! Bạn có thể đăng nhập ngay."}


@app.get("/api/auth/me")
async def auth_me(request: Request) -> dict[str, Any]:
    oauth_cfg = await _get_oauth_config()
    google_enabled = bool(oauth_cfg.get("google_oauth_enabled"))
    is_auth = bool(getattr(getattr(request, "state", None), "is_authenticated", False))
    is_signed_out = bool(getattr(getattr(request, "state", None), "is_signed_out", False))
    token_invalid = bool(getattr(getattr(request, "state", None), "token_invalid", False))
    uid = str(getattr(getattr(request, "state", None), "resolved_uid", "") or resolve_user_id(request))

    if token_invalid or is_signed_out or (not is_auth and not _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))):
        return {
            "user": None,
            "auth_state": "SIGNED_OUT",
            "is_authenticated": False,
            "is_guest": False,
            "google_oauth_enabled": google_enabled,
            "cloud": cloud_db.get_status(),
        }

    user = await cloud_db.ensure_user(uid)
    safe_user = await _sanitize_user(user)
    if _is_guest_uid(uid) or not is_auth:
        safe_user["is_guest"] = True
        safe_user["display_name"] = "Khách — Chưa đăng nhập"
        safe_user["username"] = ""
        return {
            "user": safe_user,
            "auth_state": "GUEST",
            "is_authenticated": False,
            "is_guest": True,
            "google_oauth_enabled": google_enabled,
            "cloud": cloud_db.get_status(),
        }

    safe_user["is_guest"] = False
    role = str(safe_user.get("role") or "student")
    # Slide 15-day inactivity TTL on authenticated /me heartbeat
    jti_claim = str(getattr(getattr(request, "state", None), "token_jti", "") or "").strip()
    if jti_claim:
        try:
            now_ts = int(time.time())
            await cloud_db.execute(
                "UPDATE auth_sessions SET last_active_at = ?, expires_at = ? WHERE user_id = ? AND token_jti = ? AND revoked = 0",
                (now_ts, now_ts + SESSION_INACTIVITY_SECONDS, uid, jti_claim),
            )
        except Exception:
            pass
    return {
        "user": safe_user,
        "auth_state": "ADMIN" if role == "admin" else "AUTHENTICATED_USER",
        "is_authenticated": True,
        "is_guest": False,
        "google_oauth_enabled": google_enabled,
        "cloud": cloud_db.get_status(),
    }


@app.post("/api/auth/cloud-sync")
async def auth_cloud_sync(payload: CloudSyncPayload, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Chế độ Khách chưa đồng bộ Cloud. Hãy đăng nhập hoặc đăng ký.")
    uid = resolve_user_id(request)
    return await cloud_db.merge_cloud_sync(uid, payload.model_dump())


@app.get("/feature-flags.js")
def feature_flags():
    enabled = str(MONETIZATION_ENABLED).lower()
    return Response(f"window.MONETIZATION_ENABLED={enabled};document.documentElement.classList.toggle('paid-features',{enabled});",
                    media_type="application/javascript", headers={"Cache-Control": "no-store"})


def require_monetization():
    if not MONETIZATION_ENABLED:
        raise HTTPException(status_code=403, detail="Thanh toán đang tạm dừng.")


@app.get("/api/public/commercial-config")
async def get_public_commercial_config(request: Request) -> dict[str, Any]:
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    oauth_cfg = await _get_oauth_config()
    base = _public_base_url(request)
    if not MONETIZATION_ENABLED:
        return {"monetization_enabled": False, "plans": [], "qr_configured": False,
                "google_client_id": oauth_cfg["google_client_id"],
                "google_client_id_valid": bool(oauth_cfg.get("google_client_id_valid")),
                "google_oauth_enabled": bool(oauth_cfg.get("google_oauth_enabled")),
                "facebook_oauth_enabled": bool(oauth_cfg["facebook_app_id"] and oauth_cfg["facebook_app_secret"]),
                "google_callback_url": f"{base}/api/auth/google/callback",
                "facebook_callback_url": f"{base}/api/auth/facebook/callback"}
    qr_img = str(cfg.get("payment_qr_image") or "").strip()
    bank_note = str(cfg.get("payment_bank_note") or "").strip()
    pricing = cfg.get("bank_info") or {}
    pro_price = int(pricing.get("pro_price_vnd") or 99000)
    promax_price = int(pricing.get("promax_price_vnd") or 199000)
    return {
        "google_client_id": oauth_cfg["google_client_id"],
        "google_client_id_valid": bool(oauth_cfg.get("google_client_id_valid")),
        "google_oauth_enabled": bool(oauth_cfg.get("google_oauth_enabled")),
        "facebook_oauth_enabled": bool(oauth_cfg["facebook_app_id"] and oauth_cfg["facebook_app_secret"]),
        "google_callback_url": f"{base}/api/auth/google/callback",
        "facebook_callback_url": f"{base}/api/auth/facebook/callback",
        "qr_configured": bool(qr_img),
        "payment_bank_note": bank_note,
        "global_trial": promo_engine.get_global_trial_info(cfg),
        "holiday_promos": promo_engine.get_active_holiday_promos(cfg),
        "plans": [
            {
                "id": "free",
                "name": "Free Starter",
                "price_vnd": 0,
                "period_vi": "Miễn phí trọn đời",
                "features": [
                    "Tra 261.000+ từ vựng FTS5 & 44 âm IPA",
                    "Học Video YouTube, Truyện Gutenberg & Podcast",
                    "5 lượt chấm bài AI & 2 đề thi thử/ngày",
                ],
            },
            {
                "id": "pro",
                "name": "Zopalish Pro",
                "price_vnd": pro_price,
                "period_vi": f"{pro_price:,}đ / tháng".replace(",", "."),
                "features": [
                    "Không giới hạn Phòng thi IELTS, TOEIC, Aptis, THPTQG",
                    "Chấm Red-Pen Writing & Speaking Band 0.0-9.0 không giới hạn",
                    "LUMIX Voice Mentor thời gian thực & Ôn thẻ SRS Cloud",
                ],
            },
            {
                "id": "promax",
                "name": "Zopalish ProMax",
                "price_vnd": promax_price,
                "period_vi": f"{promax_price:,}đ / tháng".replace(",", "."),
                "features": [
                    "Toàn bộ quyền lợi Zopalish Pro + Tạo lớp học & Chấm bài .docx/.pdf AI",
                    "Ưu tiên luồng giọng nói <120ms & Kho đề dự đoán chuyên sâu",
                    "Hỗ trợ lộ trình 1-1 cùng Giáo viên & Đấu trường 1v1 không giới hạn",
                ],
            },
        ],
    }


@app.post("/api/checkout/request")
async def request_checkout(payload: CheckoutRequestPayload, request: Request) -> dict[str, Any]:
    require_monetization()
    uid = resolve_user_id(request)
    plan_id = "promax" if payload.plan.strip().lower() == "promax" else "pro"
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    pricing = cfg.get("bank_info") or {}
    base_price = int(pricing.get("promax_price_vnd" if plan_id == "promax" else "pro_price_vnd") or (199000 if plan_id == "promax" else 99000))
    code_up = payload.promo_code.strip().upper()
    eval_res = promo_engine.evaluate_promo_code(code_up, uid, cfg, target_plan=plan_id)
    discount_pct = int(eval_res["discount_pct"] or 0) if (eval_res["valid"] and eval_res["kind"] == "discount") else 0
    final_price = max(0, round(base_price * (100 - discount_pct) / 100))
    ref_code = f"ZOPA{plan_id.upper()}{secrets.token_hex(3).upper()}"
    qr_img = str(cfg.get("payment_qr_image") or "").strip()
    bank_note = str(cfg.get("payment_bank_note") or "").strip()
    return {
        "ok": True,
        "user_id": uid,
        "plan": plan_id,
        "base_price_vnd": base_price,
        "promo_valid": bool(eval_res["valid"]) if code_up else True,
        "promo_message_vi": eval_res["message_vi"] if code_up else "",
        "promo_kind": eval_res["kind"],
        "discount_pct": discount_pct,
        "final_price_vnd": final_price,
        "ref_code": ref_code,
        "qr_configured": bool(qr_img),
        "payment_qr_image": qr_img,
        "payment_bank_note": bank_note,
        "notice_vi": "" if qr_img else "Chờ Admin cập nhật mã QR chính chủ — Đang mở khóa trải nghiệm miễn phí!",
    }


@app.get("/api/promos/active")
async def get_active_promos(request: Request) -> dict[str, Any]:
    if not MONETIZATION_ENABLED:
        return {"ok": True, "holiday_promos": [], "global_trial": {}, "personal_voucher": None}
    uid = resolve_user_id(request)
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    if uid and uid != "guest":
        user = await cloud_db.ensure_user(uid)
    else:
        user = {"id": "guest", "role": "student", "plan": "free"}
    eff_plan, eff_meta = promo_engine.resolve_effective_plan(user, cfg)
    now_utc = datetime.now(timezone.utc)

    personal_voucher = None
    if uid and uid != "guest":
        v = (cfg.get("personal_vouchers") or {}).get(uid)
        if isinstance(v, dict) and v.get("owner_uid") == uid:
            exp_dt = promo_engine.parse_iso(v.get("expires_at"))
            if exp_dt and exp_dt > now_utc:
                personal_voucher = v

    custom_list: list[dict[str, Any]] = []
    custom_raw = cfg.get("custom_promos") or {}
    items_iter = custom_raw.values() if isinstance(custom_raw, dict) else (custom_raw if isinstance(custom_raw, list) else [])
    for cp in items_iter:
        if not isinstance(cp, dict) or not bool(cp.get("enabled", True)):
            continue
        exp_dt = promo_engine.parse_iso(cp.get("expires_at"))
        if exp_dt and exp_dt <= now_utc:
            continue
        custom_list.append(cp)

    return {
        "ok": True,
        "holiday_promos": promo_engine.get_active_holiday_promos(cfg),
        "global_trial": promo_engine.get_global_trial_info(cfg, now_utc),
        "personal_voucher": personal_voucher,
        "custom_promos": custom_list,
        "effective_plan": eff_plan,
        "effective_plan_meta": eff_meta,
    }


@app.post("/api/promos/spin-lucky")
async def spin_lucky_promo_box(request: Request) -> dict[str, Any]:
    require_monetization()
    uid = resolve_user_id(request)
    if not uid or uid == "guest":
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để mở Hộp Quà May Mắn.")
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    voucher, changed = promo_engine.get_or_roll_personal_lucky_voucher(uid, cfg)
    if changed:
        await cloud_db.set_system_setting("commercial_config", cfg)
    return {"ok": True, "voucher": voucher, "newly_rolled": changed}


@app.post("/api/promos/redeem-trial")
async def redeem_trial_promo(payload: PromoRedeemPayload, request: Request) -> dict[str, Any]:
    require_monetization()
    uid = resolve_user_id(request)
    if not uid or uid == "guest":
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để kích hoạt mã dùng thử.")
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    eval_res = promo_engine.evaluate_promo_code(payload.code, uid, cfg)
    if not eval_res["valid"]:
        raise HTTPException(status_code=400, detail=eval_res["message_vi"] or "Mã ưu đãi không hợp lệ.")
    if eval_res["kind"] != "trial":
        raise HTTPException(status_code=400, detail="Mã này là mã giảm giá thanh toán, vui lòng áp dụng tại trang Nâng cấp.")

    code_up = eval_res["code"]
    now_utc = datetime.now(timezone.utc)
    if eval_res["source"] == "holiday":
        redeemed_map = cfg.setdefault("redeemed_holiday_trials", {})
        user_redeemed = redeemed_map.setdefault(uid, [])
        if code_up in user_redeemed:
            raise HTTPException(status_code=400, detail=f"Bạn đã nhận ưu đãi dùng thử {code_up} rồi.")
        user_redeemed.append(code_up)
    elif eval_res["source"] == "personal_lucky":
        vouchers = cfg.setdefault("personal_vouchers", {})
        if uid in vouchers and isinstance(vouchers[uid], dict):
            vouchers[uid]["used"] = True
            vouchers[uid]["used_at"] = promo_engine.iso_utc(now_utc)

    t_plan = eval_res["trial_plan"] or "pro"
    t_days = max(1, int(eval_res["trial_days"] or 14))
    expiries = cfg.setdefault("user_plan_expiries", {})
    prev_entry = expiries.get(uid)
    base_dt = now_utc
    if isinstance(prev_entry, dict) and str(prev_entry.get("plan") or "") == t_plan:
        prev_dt = promo_engine.parse_iso(prev_entry.get("expires_at"))
        if prev_dt and prev_dt > now_utc:
            base_dt = prev_dt
    new_exp = base_dt + timedelta(days=t_days)
    expiries[uid] = {
        "plan": t_plan,
        "expires_at": promo_engine.iso_utc(new_exp),
        "source": eval_res["source"],
        "code": code_up,
    }
    await cloud_db.set_system_setting("commercial_config", cfg)
    user = await cloud_db.ensure_user(uid)
    return {
        "ok": True,
        "plan": t_plan,
        "days": t_days,
        "expires_at": promo_engine.iso_utc(new_exp),
        "message_vi": eval_res["message_vi"],
        "user": await _sanitize_user(user),
    }


@app.get("/api/access/check")
async def check_feature_access(request: Request, feature: str = Query("", max_length=80)) -> dict[str, Any]:
    if not MONETIZATION_ENABLED:
        return {"ok": True, "allowed": True, "feature": feature, "effective_plan": "free", "required_plan": "free", "reason_vi": "Miễn phí."}
    uid = resolve_user_id(request)
    if uid and uid != "guest":
        user = await cloud_db.ensure_user(uid)
    else:
        user = {"id": "guest", "role": "student", "plan": "free"}
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    eff_plan, eff_meta = promo_engine.resolve_effective_plan(user, cfg)
    res = promo_engine.check_tier_permission(eff_plan, feature)
    res["effective_plan_meta"] = eff_meta
    return res


@app.get("/api/admin/overview")
async def admin_overview(request: Request) -> dict[str, Any]:
    await require_admin(request)
    users = await cloud_db.query_all(
        """
        SELECT id, username, email, display_name, role, plan, cefr_level, target_exam, xp, streak_days, created_at
        FROM users ORDER BY created_at DESC LIMIT 200
        """
    )
    total_cnt_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM users")
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    return {
        "ok": True,
        "total_users": int((total_cnt_row or {}).get("cnt") or len(users)),
        "users": users,
        "commercial_config": cfg,
        "cloud_status": cloud_db.get_status(),
        "ram_rss_mb": round(self_healing._get_process_rss_mb(), 2),
        "audio_cache": audio_engine.get_audio_cache_stats(),
    }


@app.post("/api/admin/settings")
async def admin_update_settings(payload: AdminSettingsPayload, request: Request) -> dict[str, Any]:
    await require_admin(request)
    require_monetization()
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    if payload.free_trial_promax_enabled is not None:
        cfg["free_trial_promax_enabled"] = bool(payload.free_trial_promax_enabled)
    if payload.promo_codes is not None:
        cfg["promo_codes"] = {str(k).upper(): int(v) for k, v in payload.promo_codes.items() if str(k).strip()}
    if payload.bank_info is not None:
        cur_bank = cfg.get("bank_info") or {}
        cur_bank.update(payload.bank_info)
        cfg["bank_info"] = cur_bank
    if payload.payment_qr_image is not None:
        cfg["payment_qr_image"] = str(payload.payment_qr_image).strip()[:180000]
    if payload.payment_bank_note is not None:
        cfg["payment_bank_note"] = str(payload.payment_bank_note).strip()[:300]
    await cloud_db.set_system_setting("commercial_config", cfg)
    return {"ok": True, "commercial_config": cfg}


@app.get("/api/admin/oauth-config")
async def admin_get_oauth_config(request: Request) -> dict[str, Any]:
    await require_admin(request)
    oauth_cfg = await _get_oauth_config()
    base = _public_base_url(request)
    return {
        "ok": True,
        "google_client_id": oauth_cfg["google_client_id"],
        "google_secret_set": bool(oauth_cfg["google_client_secret"]),
        "facebook_app_id": oauth_cfg["facebook_app_id"],
        "facebook_secret_set": bool(oauth_cfg["facebook_app_secret"]),
        "google_callback_url": f"{base}/api/auth/google/callback",
        "facebook_callback_url": f"{base}/api/auth/facebook/callback",
    }


@app.post("/api/admin/oauth-config")
async def admin_save_oauth_config(payload: AdminOAuthPayload, request: Request) -> dict[str, Any]:
    await require_admin(request)
    saved = await cloud_db.get_system_setting("oauth_config", {}) or {}
    if payload.google_client_id is not None:
        clean_cid = payload.google_client_id.strip()
        if clean_cid and not _is_valid_google_client_id(clean_cid):
            raise HTTPException(
                status_code=400,
                detail="Google Client ID không hợp lệ (phải có dạng <digits>-<hash>.apps.googleusercontent.com).",
            )
        saved["google_client_id"] = clean_cid
    if payload.google_client_secret is not None and payload.google_client_secret.strip():
        saved["google_client_secret"] = payload.google_client_secret.strip()
    if payload.facebook_app_id is not None:
        saved["facebook_app_id"] = payload.facebook_app_id.strip()
    if payload.facebook_app_secret is not None and payload.facebook_app_secret.strip():
        saved["facebook_app_secret"] = payload.facebook_app_secret.strip()
    await cloud_db.set_system_setting("oauth_config", saved)
    return {"ok": True, "google_oauth_enabled": bool(_is_valid_google_client_id(str(saved.get("google_client_id") or "")) and saved.get("google_client_secret")), "facebook_oauth_enabled": bool(saved.get("facebook_app_id") and saved.get("facebook_app_secret"))}


@app.post("/api/admin/users/{user_id}/plan")
async def admin_update_user_plan(user_id: str, payload: AdminUserPlanPayload, request: Request) -> dict[str, Any]:
    await require_admin(request)
    target = await cloud_db.query_one("SELECT id, role, plan FROM users WHERE id = ?", (user_id,))
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
    if payload.plan is not None and payload.plan != target.get("plan"):
        require_monetization()
    new_plan = str(payload.plan or target.get("plan") or "free").lower()
    if new_plan not in ("free", "pro", "promax"):
        raise HTTPException(status_code=400, detail="Gói phải là free, pro hoặc promax.")
    new_role = str(payload.role or target.get("role") or "student").lower()
    if new_role not in ("student", "teacher", "admin"):
        raise HTTPException(status_code=400, detail="Vai trò không hợp lệ.")
    await cloud_db.execute("UPDATE users SET plan = ?, role = ? WHERE id = ?", (new_plan, new_role, user_id))
    updated = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    return {"ok": True, "user": await _sanitize_user(updated or {})}


@app.delete("/api/admin/users/{user_id}")
async def admin_delete_user(user_id: str, request: Request) -> dict[str, Any]:
    admin = await require_admin(request)
    uid = (user_id or "").strip()
    if not uid or uid == admin["id"] or uid == "u_admin_root":
        raise HTTPException(status_code=400, detail="Không thể xóa tài khoản quản trị viên gốc hoặc chính bạn.")

    target = await cloud_db.query_one("SELECT id, email, role FROM users WHERE id = ?", (uid,))
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
    if target.get("role") == "admin":
        raise HTTPException(status_code=400, detail="Không thể xóa tài khoản quản trị viên tối cao.")

    await cloud_db.delete_user_cascade(uid)

    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    cfg_changed = False
    for map_key in ("personal_vouchers", "user_plan_expiries", "redeemed_holiday_trials"):
        sub = cfg.get(map_key)
        if isinstance(sub, dict) and uid in sub:
            sub.pop(uid, None)
            cfg_changed = True
    if cfg_changed:
        await cloud_db.set_system_setting("commercial_config", cfg)

    return {"ok": True, "deleted_user_id": uid}


@app.post("/api/admin/promo-engine")
async def admin_promo_engine(payload: AdminPromoEnginePayload, request: Request) -> dict[str, Any]:
    await require_admin(request)
    require_monetization()
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    act = payload.action.strip().lower()
    now_utc = datetime.now(timezone.utc)

    if act == "set_global_trial":
        enabled = True if payload.enabled is None else bool(payload.enabled)
        days = max(1, int(payload.days or cfg.get("global_trial_days") or 14))
        cfg["global_trial_enabled"] = enabled
        cfg["free_trial_promax_enabled"] = enabled
        cfg["global_trial_days"] = days
        if enabled:
            start_dt = promo_engine.parse_iso(payload.start_iso) or now_utc
            end_dt = promo_engine.parse_iso(payload.end_iso) or (start_dt + timedelta(days=days))
            cfg["global_trial_start"] = promo_engine.iso_utc(start_dt)
            cfg["global_trial_end"] = promo_engine.iso_utc(end_dt)
        else:
            if payload.end_iso:
                cfg["global_trial_end"] = payload.end_iso
        await cloud_db.set_system_setting("commercial_config", cfg)
        return {"ok": True, "action": act, "commercial_config": cfg, "global_trial": promo_engine.get_global_trial_info(cfg)}

    if act == "add_custom_promo":
        code_up = (payload.code or "").strip().upper()
        if not code_up:
            raise HTTPException(status_code=400, detail="Thiếu mã code khuyến mãi.")
        kind = "trial" if (payload.kind or "discount").strip().lower() == "trial" else "discount"
        custom_map = cfg.setdefault("custom_promos", {})
        if not isinstance(custom_map, dict):
            custom_map = {}
            cfg["custom_promos"] = custom_map
        custom_map[code_up] = {
            "code": code_up,
            "kind": kind,
            "discount_pct": max(0, min(100, int(payload.discount_pct or 0))) if kind == "discount" else 0,
            "trial_plan": (payload.trial_plan or "pro").strip().lower() if kind == "trial" else "",
            "trial_days": max(1, int(payload.trial_days or 14)) if kind == "trial" else 0,
            "title_vi": (payload.title_vi or f"Mã ưu đãi {code_up}").strip()[:140],
            "expires_at": payload.expires_at.strip() if payload.expires_at else None,
            "applies_to": payload.applies_to or ["pro", "promax"],
            "enabled": True if payload.enabled is None else bool(payload.enabled),
            "created_at": promo_engine.iso_utc(now_utc),
        }
        await cloud_db.set_system_setting("commercial_config", cfg)
        return {"ok": True, "action": act, "commercial_config": cfg}

    if act == "delete_custom_promo":
        code_up = (payload.code or "").strip().upper()
        if not code_up:
            raise HTTPException(status_code=400, detail="Thiếu mã code cần xóa.")
        if isinstance(cfg.get("custom_promos"), dict):
            cfg["custom_promos"].pop(code_up, None)
        if isinstance(cfg.get("promo_codes"), dict):
            cfg["promo_codes"].pop(code_up, None)
        await cloud_db.set_system_setting("commercial_config", cfg)
        return {"ok": True, "action": act, "commercial_config": cfg}

    if act == "grant_user_trial":
        target_uid = (payload.user_id or "").strip()
        if not target_uid:
            raise HTTPException(status_code=400, detail="Thiếu user_id.")
        target = await cloud_db.query_one("SELECT id FROM users WHERE id = ?", (target_uid,))
        if not target:
            raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
        days = int(payload.days if payload.days is not None else 14)
        expiries = cfg.setdefault("user_plan_expiries", {})
        if days <= 0:
            expiries.pop(target_uid, None)
        else:
            t_plan = "promax" if (payload.plan or "pro").strip().lower() == "promax" else "pro"
            expiries[target_uid] = {
                "plan": t_plan,
                "expires_at": promo_engine.iso_utc(now_utc + timedelta(days=days)),
                "source": "admin_grant",
            }
        await cloud_db.set_system_setting("commercial_config", cfg)
        return {"ok": True, "action": act, "commercial_config": cfg}

    raise HTTPException(status_code=400, detail=f"Hành động promo-engine không hợp lệ: {act}")


@app.get("/api/placement/full-4skills")
async def get_full_4skill_placement() -> dict[str, Any]:
    return placement_4skill.get_public_placement_4skills()


@app.post("/api/placement/full-4skills/submit")
async def submit_full_4skill_placement(payload: Full4SkillPlacementPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    settings = {
        "ai_provider": request.headers.get("X-AI-Provider", ""),
        "ai_api_key": request.headers.get("X-AI-Key", ""),
        "ai_model": request.headers.get("X-AI-Model", ""),
    }
    report = await placement_4skill.grade_placement_4skills(
        listening_answers=payload.listening_answers,
        reading_answers=payload.reading_answers,
        writing_task1=payload.writing_task1,
        writing_task2=payload.writing_task2,
        speaking_responses=payload.speaking_responses,
        elapsed_sec=int(payload.elapsed_sec or 60),
        db_path=DB_PATH,
        settings=settings,
    )
    # Enrich Comprehensive report with Vocabulary & Grammar signals, confidence, strengths/weaknesses & limitations
    r_details = (report.get("skills") or {}).get("reading", {}).get("details", [])
    vocab_ids = {"pl_r5", "pl_r10", "pl_r16"}
    gram_ids = {"pl_r4", "pl_r6", "pl_r11", "pl_r17"}
    v_items = [d for d in r_details if d.get("id") in vocab_ids]
    g_items = [d for d in r_details if d.get("id") in gram_ids]
    v_ok = sum(1 for d in v_items if d.get("is_correct"))
    g_ok = sum(1 for d in g_items if d.get("is_correct"))
    w_band = float((report.get("skills") or {}).get("writing", {}).get("band") or 4.0)
    s_band = float((report.get("skills") or {}).get("speaking", {}).get("band") or 4.0)
    r_band = float((report.get("skills") or {}).get("reading", {}).get("band") or 4.0)
    v_band = round(max(2.0, min(9.0, (2.0 + (v_ok / max(1, len(v_items))) * 6.5) * 0.6 + ((r_band + s_band) / 2.0) * 0.4)) * 2) / 2
    g_band = round(max(2.0, min(9.0, (2.0 + (g_ok / max(1, len(g_items))) * 6.5) * 0.6 + ((r_band + w_band) / 2.0) * 0.4)) * 2) / 2
    report["skills"]["vocabulary"] = {
        "status": "assessed",
        "score": v_ok,
        "total": len(v_items),
        "band": v_band,
        "cefr": placement_4skill.band_to_cefr(v_band),
    }
    report["skills"]["grammar"] = {
        "status": "assessed",
        "score": g_ok,
        "total": len(g_items),
        "band": g_band,
        "cefr": placement_4skill.band_to_cefr(g_band),
    }
    for k_sk in ("listening", "reading", "writing", "speaking"):
        if k_sk in report["skills"]:
            report["skills"][k_sk]["status"] = "assessed"

    l_ans_cnt = sum(1 for v in (payload.listening_answers or {}).values() if str(v).strip() != "")
    r_ans_cnt = sum(1 for v in (payload.reading_answers or {}).values() if str(v).strip() != "")
    w_wc = int((report.get("skills") or {}).get("writing", {}).get("word_count") or 0)
    s_wc = int((report.get("skills") or {}).get("speaking", {}).get("word_count") or 0)
    if l_ans_cnt >= 9 and r_ans_cnt >= 12 and w_wc >= 40 and s_wc >= 15:
        conf_lvl = "high"
        conf_vi = f"Độ tin cậy cao: đã đánh giá đầy đủ 6 mảng năng lực (Nghe {l_ans_cnt}/12, Đọc {r_ans_cnt}/18, Viết {w_wc} từ, Nói {s_wc} từ)."
    elif (l_ans_cnt + r_ans_cnt) >= 12:
        conf_lvl = "medium"
        conf_vi = "Độ tin cậy trung bình: một số phần tự luận hoặc câu hỏi còn bỏ trống nên độ chính xác ước lượng ở mức tham khảo."
    else:
        conf_lvl = "low"
        conf_vi = "Độ tin cậy thấp: lượng dữ liệu bài làm còn ít; nên hoàn thành thêm câu hỏi để đo chính xác hơn."

    sk_sorted = sorted(
        ((k, float(v.get("band") or 0), str(v.get("cefr") or "")) for k, v in report["skills"].items() if v.get("band") is not None),
        key=lambda x: x[1],
        reverse=True,
    )
    report["certified_cefr"] = False
    report["confidence"] = conf_lvl
    report["confidence_vi"] = conf_vi
    report["strengths"] = [
        f"{personalized_roadmap.SKILL_LABELS_VI.get(sk, sk)} nổi bật nhất (Band {bnd} · {cfr})."
        for sk, bnd, cfr in sk_sorted[:2]
    ]
    report["weaknesses"] = [
        f"{personalized_roadmap.SKILL_LABELS_VI.get(sk, sk)} cần ưu tiên cải thiện (Band {bnd} · {cfr})."
        for sk, bnd, cfr in sk_sorted[-2:]
    ]
    report["common_errors"] = []
    if g_ok < len(g_items):
        report["common_errors"].append({"tag": "grammar_accuracy", "label_vi": "Cấu trúc câu phức & đảo ngữ", "count": len(g_items) - g_ok})
    if v_ok < len(v_items):
        report["common_errors"].append({"tag": "academic_paraphrase", "label_vi": "Từ vựng ngữ cảnh & đồng nghĩa", "count": len(v_items) - v_ok})
    if w_wc < 60:
        report["common_errors"].append({"tag": "writing_length", "label_vi": "Dung lượng lập luận Writing còn ngắn", "count": 1})
    if s_wc < 15:
        report["common_errors"].append({"tag": "speaking_fluency", "label_vi": "Độ dài câu trả lời Speaking còn ít", "count": 1})

    report["limitations_vi"] = (
        "Lưu ý giới hạn đánh giá: Bài đánh giá toàn diện cung cấp ước lượng năng lực học tập trên 6 kỹ năng (Nghe, Đọc, Viết, Nói, Từ vựng, Ngữ pháp) "
        "dựa trên chấm điểm tự động/AI. Đây không phải chứng chỉ quốc tế chính thức (IELTS/TOEIC/Cambridge/CEFR)."
    )

    await cloud_db.ensure_user(uid)
    await cloud_db.execute("UPDATE users SET cefr_level = ? WHERE id = ?", (report["overall_cefr"], uid))
    profile = await cloud_db.record_study_and_xp(
        uid,
        skill="placement_4skill",
        minutes_spent=max(5, int(payload.elapsed_sec or 60) // 60),
        xp_earned=120,
    )
    saved_placement = await personalized_roadmap.save_placement_result(cloud_db, uid, "full_4skills", report)
    await personalized_roadmap.clear_placement_draft(cloud_db, uid)
    base_days = await run_ro_db(lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()])
    personalized_plan = await personalized_roadmap.save_user_plan_config(
        cloud_db,
        uid,
        profile,
        {
            "cefr_level": report["overall_cefr"],
            "target_exam": profile.get("target_exam") or "IELTS",
            "daily_minutes": 30,
            "weakest_skill": report.get("weakest_skill") or "listening",
            "age_group": "adult",
        },
        base_days=base_days,
    )
    report["profile"] = {k: v for k, v in profile.items() if k != "password_hash"}
    report["placement_record"] = saved_placement
    report["personalized_roadmap"] = personalized_plan
    return report


@app.get("/api/placement/latest")
async def get_latest_placement_report(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    latest = await personalized_roadmap.get_latest_placement(cloud_db, uid)
    return {"ok": True, "placement": latest}


@app.get("/api/placement/history")
async def get_placement_history_report(request: Request, limit: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
    uid = resolve_user_id(request)
    history = await personalized_roadmap.get_placement_history(cloud_db, uid, limit=limit)
    return {"ok": True, "history": history, "count": len(history)}


@app.get("/api/placement/draft")
async def get_placement_draft_route(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    draft = await personalized_roadmap.get_placement_draft(cloud_db, uid)
    return {"ok": True, "draft": draft}


@app.post("/api/placement/draft")
async def save_placement_draft_route(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Draft payload must be a JSON object")
    draft_data = body.get("draft") if isinstance(body.get("draft"), dict) else body
    saved = await personalized_roadmap.save_placement_draft(cloud_db, uid, draft_data)
    return {"ok": True, "draft": saved}


@app.post("/api/placement/adaptive/start")
async def start_adaptive_placement(payload: AdaptiveStartPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    return await placement_adaptive.start_adaptive_session(
        cloud_db,
        uid,
        pathway=payload.pathway,
        age_group=payload.age_group,
        goal=payload.goal,
        target_exam=payload.target_exam,
        question_count=payload.question_count,
    )


@app.post("/api/placement/adaptive/answer")
async def answer_adaptive_placement(payload: AdaptiveAnswerPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    try:
        return await placement_adaptive.submit_adaptive_answer(
            cloud_db,
            uid,
            session_id=payload.session_id,
            question_id=payload.question_id,
            answer_index=payload.answer_index,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/placement/adaptive/finish")
async def finish_adaptive_placement(payload: AdaptiveFinishPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    try:
        report = await placement_adaptive.finish_adaptive_session(
            cloud_db,
            uid,
            session_id=payload.session_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await cloud_db.ensure_user(uid)
    await cloud_db.execute("UPDATE users SET cefr_level = ? WHERE id = ?", (report["overall_cefr"], uid))
    profile = await cloud_db.record_study_and_xp(uid, skill="placement_adaptive", minutes_spent=6, xp_earned=50)
    saved_placement = await personalized_roadmap.save_placement_result(cloud_db, uid, report["mode"], report)

    existing_plan = await personalized_roadmap.get_or_build_user_plan(cloud_db, uid, profile)
    existing_cfg = (existing_plan or {}).get("config") or {}
    goal_map = {
        "ielts": "IELTS",
        "toeic": "TOEIC",
        "aptis": "APTIS",
        "cambridge": "CAMBRIDGE",
        "school": "THPTQG",
        "esp": "ESP",
        "general": str(profile.get("target_exam") or "COMMUNICATION"),
    }
    target_exam = goal_map.get(str(report.get("goal") or "general"), str(profile.get("target_exam") or "IELTS"))
    base_days = await run_ro_db(lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()])
    personalized_plan = await personalized_roadmap.save_user_plan_config(
        cloud_db,
        uid,
        profile,
        {
            "cefr_level": report["overall_cefr"],
            "target_exam": target_exam,
            "daily_minutes": int(existing_cfg.get("daily_minutes") or 30),
            "plan_days": int(existing_cfg.get("plan_days") or 30),
            "weakest_skill": report.get("weakest_skill") or "listening",
            "age_group": report.get("age_group") or "adult",
        },
        base_days=base_days,
    )
    report["profile"] = {k: v for k, v in profile.items() if k != "password_hash"}
    report["placement_record"] = saved_placement
    report["personalized_roadmap"] = personalized_plan
    return report


@app.get("/api/placement/preschool")
async def get_preschool_placement() -> dict[str, Any]:
    return placement_adaptive.get_preschool_readiness_items()


@app.post("/api/placement/preschool/submit")
async def submit_preschool_placement(payload: PreschoolSubmitPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    report = placement_adaptive.evaluate_preschool_readiness(payload.answers)
    # Explicitly do NOT overwrite users.cefr_level with adult CEFR labels for preschool readiness
    profile = await cloud_db.record_study_and_xp(uid, skill="preschool_readiness", minutes_spent=3, xp_earned=25)
    saved_placement = await personalized_roadmap.save_placement_result(cloud_db, uid, "preschool_readiness", report)
    base_days = await run_ro_db(lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()])
    personalized_plan = await personalized_roadmap.save_user_plan_config(
        cloud_db,
        uid,
        profile,
        {
            "cefr_level": "",
            "target_exam": "COMMUNICATION",
            "daily_minutes": 15,
            "plan_days": 30,
            "weakest_skill": report.get("weakest_skill") or "listening",
            "age_group": "preschool",
        },
        base_days=base_days,
    )
    report["profile"] = {k: v for k, v in profile.items() if k != "password_hash"}
    report["placement_record"] = saved_placement
    report["personalized_roadmap"] = personalized_plan
    return report


@app.get("/api/placement/questions")
async def get_placement_questions(count: int = Query(10, ge=4, le=12)) -> dict[str, Any]:
    qs = []
    for q in PLACEMENT_QUESTIONS[:count]:
        qs.append({k: v for k, v in q.items() if k != "answer_index"})
    return {"questions": qs, "count": len(qs)}


@app.post("/api/placement/submit")
async def submit_placement(payload: PlacementSubmitPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    score = 0
    results: list[dict[str, Any]] = []
    for q in PLACEMENT_QUESTIONS:
        qid = q["id"]
        if qid not in payload.answers and not results and len(payload.answers) < 4:
            continue
        ans = payload.answers.get(qid)
        if ans is None:
            continue
        if isinstance(ans, int) or str(ans).strip().isdigit():
            ok = int(ans) == int(q["answer_index"])
        else:
            corr_opt = str(q["options"][int(q["answer_index"])]).strip().lower()
            ok = str(ans).strip().lower() == corr_opt
        if ok:
            score += 1
        results.append(
            {
                "id": qid,
                "cefr": q["cefr"],
                "is_correct": ok,
                "correct_index": q["answer_index"],
                "explanation_vi": q["explanation_vi"],
            }
        )

    total = max(1, len(results))
    pct = score / total
    if pct < 0.25:
        cefr = "A1"
    elif pct < 0.45:
        cefr = "A2"
    elif pct < 0.65:
        cefr = "B1"
    elif pct < 0.80:
        cefr = "B2"
    elif pct < 0.92:
        cefr = "C1"
    else:
        cefr = "C2"

    await cloud_db.ensure_user(uid)
    await cloud_db.execute("UPDATE users SET cefr_level = ? WHERE id = ?", (cefr, uid))
    profile = await cloud_db.record_study_and_xp(uid, skill="placement", minutes_spent=3, xp_earned=35)
    quick_report = {
        "ok": True,
        "certified_cefr": False,
        "score": score,
        "total": total,
        "cefr_level": cefr,
        "weakest_skill": "grammar" if pct < 0.6 else "vocabulary",
        "limitations_vi": "Đánh giá nhanh định hướng học tập, không phải chứng chỉ CEFR chính thức.",
        "results": results,
        "recommended_focus": f"Trình độ hiện tại: {cefr}. Đề xuất luyện Ngữ pháp {cefr}, Từ vựng SRS #{cefr.lower()} và IPA Phonics.",
    }
    saved_placement = await personalized_roadmap.save_placement_result(cloud_db, uid, "quick", quick_report)
    base_days = await run_ro_db(lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()])
    personalized_plan = await personalized_roadmap.save_user_plan_config(
        cloud_db,
        uid,
        profile,
        {
            "cefr_level": cefr,
            "target_exam": profile.get("target_exam") or "IELTS",
            "daily_minutes": 30,
            "weakest_skill": quick_report["weakest_skill"],
            "age_group": "adult",
        },
        base_days=base_days,
    )
    return {
        **quick_report,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
        "placement_record": saved_placement,
        "personalized_roadmap": personalized_plan,
    }


# ---------------------------------------------------------------------------
# Hybrid RAM + Disk Cached UK/US/AU/VI Audio Endpoints
# ---------------------------------------------------------------------------
def _audio_response(meta_res: dict[str, Any]) -> Response:
    return Response(
        content=meta_res["bytes"],
        media_type=meta_res["mime_type"],
        headers={
            "Cache-Control": "public, max-age=86400",
            "X-Audio-Source": str(meta_res["source"]),
            "X-Audio-Origin": str(meta_res["origin_source"]),
            "X-Accent-Requested": str(meta_res["accent_requested"]),
            "X-Accent-Resolved": str(meta_res["accent_resolved"]),
            "X-Audio-Voice": str(meta_res["voice"]),
            "X-Latency-Ms": str(meta_res["latency_ms"]),
        },
    )


class TtsPostPayload(BaseModel):
    text: str = Field(..., min_length=1, max_length=800)
    accent: str = Field("US", max_length=16)
    rate: str | float | int = "+0%"
    voice: str = Field("", max_length=40)


@app.get("/api/audio/tts")
@app.get("/api/tts")
async def audio_tts(
    text: str = Query(..., min_length=1, max_length=800),
    accent: str = Query("US", max_length=16),
    rate: str = Query("+0%", max_length=16),
    voice: str = Query("", max_length=40),
) -> Response:
    try:
        res = await audio_engine.synthesize_tts_with_meta(
            text=text, accent=accent, rate=rate, voice=voice
        )
        return _audio_response(res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Audio synthesis failed: {exc}")


@app.post("/api/audio/tts")
async def audio_tts_post(payload: TtsPostPayload) -> Response:
    try:
        res = await audio_engine.synthesize_tts_with_meta(
            text=payload.text, accent=payload.accent, rate=payload.rate, voice=payload.voice
        )
        return _audio_response(res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Audio synthesis failed: {exc}")


@app.get("/api/audio/stream")
async def audio_stream(
    text: str = Query(..., min_length=1, max_length=800),
    accent: str = Query("US", max_length=16),
    rate: str = Query("+0%", max_length=16),
    voice: str = Query("", max_length=40),
) -> StreamingResponse:
    try:
        res = await audio_engine.synthesize_tts_with_meta(
            text=text, accent=accent, rate=rate, voice=voice
        )
        audio_bytes = res["bytes"]

        async def _chunk_iter():
            mv = memoryview(audio_bytes)
            for i in range(0, len(mv), 16384):
                yield bytes(mv[i : i + 16384])

        return StreamingResponse(
            _chunk_iter(),
            media_type=res["mime_type"],
            headers={
                "Cache-Control": "public, max-age=86400",
                "X-Audio-Source": str(res["source"]),
                "X-Audio-Origin": str(res["origin_source"]),
                "X-Accent-Requested": str(res["accent_requested"]),
                "X-Accent-Resolved": str(res["accent_resolved"]),
                "X-Audio-Voice": str(res["voice"]),
                "X-Latency-Ms": str(res["latency_ms"]),
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Audio streaming failed: {exc}")


@app.get("/api/audio/word/{word}")
async def audio_word(
    word: str,
    accent: str = Query("UK", max_length=16),
    slow: int = Query(0, ge=0, le=1),
    voice: str = Query("", max_length=40),
) -> Response:
    clean = re.sub(r"[^A-Za-z'\-\s]", "", word or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid word")

    def _get_url(conn: sqlite3.Connection) -> str:
        col = "audio_uk_url" if accent.strip().upper() in ("UK", "GB", "EN-GB") else "audio_us_url"
        row = conn.execute(
            f"SELECT {col} AS url FROM vocab WHERE lower(word) = ? AND {col} != '' LIMIT 1",
            (clean.lower(),),
        ).fetchone()
        return str(row["url"] or "") if row else ""

    known_url = await run_ro_db(_get_url)
    try:
        res = await audio_engine.get_word_audio_with_meta(
            clean, accent=accent, slow=bool(slow), voice=voice, known_audio_url=known_url
        )
        return _audio_response(res)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Word audio failed: {exc}")


# ---------------------------------------------------------------------------
# IPA, Phonics & Spelling Arena
# ---------------------------------------------------------------------------
@app.get("/api/ipa/phonemes")
async def get_ipa_phonemes() -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute("SELECT * FROM ipa_phonemes ORDER BY id ASC").fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["spelling_patterns"] = json.loads(d.get("spelling_patterns_json") or "[]")
            d["minimal_pairs"] = json.loads(d.get("minimal_pairs_json") or "[]")
            d["example_words"] = json.loads(d.get("example_words_json") or "[]")
            d["youtube_video_id"] = d.get("youtube_video_id", "")
            items.append(d)
        return items

    items = await run_ro_db(_q)
    return {"phonemes": items, "count": len(items)}


@app.get("/api/ipa/breakdown/{word}")
async def get_word_breakdown(word: str) -> dict[str, Any]:
    clean = re.sub(r"[^A-Za-z'\-\s]", "", word or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid word")
    info = phonics.analyze_word_phonics(clean)

    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT ipa_uk, ipa_us, pos, cefr, meaning_vi, meaning_en FROM vocab WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1",
            (clean.lower(),),
        ).fetchone()
        return dict(row) if row else None

    row_dict = await run_ro_db(_q)
    if row_dict:
        info.update(row_dict)
    else:
        info.update({"ipa_uk": "", "ipa_us": "", "pos": "word", "cefr": "B2", "meaning_vi": "", "meaning_en": ""})
    return info


@app.post("/api/ipa/batch")
async def get_words_ipa_batch(payload: dict[str, Any]) -> dict[str, Any]:
    raw_words = payload.get("words") or []
    cleaned = []
    seen = set()
    for w in raw_words[:60]:
        c = re.sub(r"[^A-Za-z'\-]", "", str(w or "").strip().lower()).strip("-'")
        if c and c not in seen:
            seen.add(c)
            cleaned.append(c)

    if not cleaned:
        return {"ipa": {}}

    def _q(conn: sqlite3.Connection) -> dict[str, str]:
        placeholders = ",".join("?" * len(cleaned))
        rows = conn.execute(
            f"SELECT lower(word) AS w, ipa_us, ipa_uk FROM vocab WHERE lower(word) IN ({placeholders}) ORDER BY enriched DESC, id ASC",
            cleaned,
        ).fetchall()
        out: dict[str, str] = {}
        for r in rows:
            w = r["w"]
            if w not in out:
                ipa = (r["ipa_us"] or r["ipa_uk"] or "").strip()
                if ipa:
                    out[w] = ipa
        for w in cleaned:
            if w not in out:
                try:
                    info = phonics.analyze_word_phonics(w)
                    est = info.get("ipa_us") or info.get("ipa_uk") or info.get("ipa") or ""
                    if est:
                        out[w] = str(est)
                except Exception:
                    pass
        return out

    ipa_map = await run_ro_db(_q)
    return {"ipa": ipa_map}


@app.get("/api/spelling/arena")
async def get_spelling_arena(count: int = Query(12, ge=4, le=25)) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT id, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example
            FROM vocab
            WHERE tags LIKE '%#spelling%' AND length(word) >= 5
            ORDER BY RANDOM() LIMIT ?
            """,
            (count,),
        ).fetchall()
        if len(rows) < count:
            extra = conn.execute(
                """
                SELECT id, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example
                FROM vocab
                WHERE meaning_vi != '' AND length(word) BETWEEN 6 AND 15 AND word NOT LIKE '% %'
                ORDER BY RANDOM() LIMIT ?
                """,
                (count - len(rows),),
            ).fetchall()
            rows = list(rows) + list(extra)

        items = []
        for r in rows:
            d = dict(r)
            if not d["syllables"] or not d["phonics_breakdown"]:
                syl, ph = phonics.quick_syllables_and_phonics(d["word"])
                d["syllables"] = d["syllables"] or syl
                d["phonics_breakdown"] = d["phonics_breakdown"] or ph
            items.append(d)
        return items

    items = await run_ro_db(_q)
    return {"items": items, "count": len(items)}


# ---------------------------------------------------------------------------
# 261k+ Vocabulary FTS5 Search, Lookup, Stats & Arena
# ---------------------------------------------------------------------------
_VOCAB_VI_LRU: OrderedDict[str, dict[str, Any] | None] = OrderedDict()
_VOCAB_VI_LRU_MAX = 4096
_VOCAB_VI_OVERLAY_MTIME = 0.0
_OVERLAY_EMPTY = {"__miss__": True}


def _overlay_db_path() -> Path | None:
    ov_path = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
    return ov_path if ov_path.exists() else None


def _ensure_overlay_cache_fresh() -> Path | None:
    global _VOCAB_VI_OVERLAY_MTIME
    ov_path = _overlay_db_path()
    if ov_path is None:
        return None
    try:
        mtime = ov_path.stat().st_mtime
    except OSError:
        return None
    if mtime != _VOCAB_VI_OVERLAY_MTIME:
        _VOCAB_VI_LRU.clear()
        _VOCAB_VI_OVERLAY_MTIME = mtime
    return ov_path


def _prefetch_vocab_vi_repairs(rows: list[sqlite3.Row | dict[str, Any]]) -> None:
    ov_path = _ensure_overlay_cache_fresh()
    if ov_path is None or not rows:
        return
    missing_ids: list[int] = []
    missing_words: list[str] = []
    for r in rows:
        d = dict(r)
        vid = d.get("id")
        w_low = str(d.get("word") or "").strip().lower()
        key = f"{vid if vid is not None else ''}:{w_low}"
        if key not in _VOCAB_VI_LRU:
            if vid is not None:
                missing_ids.append(int(vid))
            if w_low:
                missing_words.append(w_low)
    if not missing_ids and not missing_words:
        return
    try:
        conn = sqlite3.connect(ov_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        found_by_id: dict[int, dict[str, Any]] = {}
        found_by_word: dict[str, dict[str, Any]] = {}
        if missing_ids:
            q_marks = ",".join("?" for _ in missing_ids)
            for rr in conn.execute(f"SELECT * FROM vocab_vi_repairs WHERE vocab_id IN ({q_marks})", missing_ids):
                found_by_id[int(rr["vocab_id"])] = dict(rr)
        still_words = [w for w in dict.fromkeys(missing_words)]
        if still_words:
            q_marks = ",".join("?" for _ in still_words)
            for rr in conn.execute(
                f"SELECT * FROM vocab_vi_repairs WHERE lower(word) IN ({q_marks}) ORDER BY verified DESC",
                still_words,
            ):
                wl = str(rr["word"]).strip().lower()
                if wl not in found_by_word:
                    found_by_word[wl] = dict(rr)
        conn.close()
        for r in rows:
            d = dict(r)
            vid = d.get("id")
            w_low = str(d.get("word") or "").strip().lower()
            key = f"{vid if vid is not None else ''}:{w_low}"
            rec = (found_by_id.get(int(vid)) if vid is not None else None) or found_by_word.get(w_low)
            _VOCAB_VI_LRU[key] = rec if rec else _OVERLAY_EMPTY
            _VOCAB_VI_LRU.move_to_end(key)
        while len(_VOCAB_VI_LRU) > _VOCAB_VI_LRU_MAX:
            _VOCAB_VI_LRU.popitem(last=False)
    except Exception:
        pass


def _lookup_vocab_vi_repair(vid: int | None, w_low: str) -> dict[str, Any] | None:
    ov_path = _ensure_overlay_cache_fresh()
    if ov_path is None:
        return None
    key = f"{vid if vid is not None else ''}:{w_low}"
    cached = _VOCAB_VI_LRU.get(key)
    if cached is not None:
        _VOCAB_VI_LRU.move_to_end(key)
        return None if cached is _OVERLAY_EMPTY else cached
    rec: dict[str, Any] | None = None
    try:
        conn = sqlite3.connect(ov_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        row = None
        if vid is not None:
            row = conn.execute("SELECT * FROM vocab_vi_repairs WHERE vocab_id = ? LIMIT 1", (int(vid),)).fetchone()
        if row is None and w_low:
            row = conn.execute(
                "SELECT * FROM vocab_vi_repairs WHERE lower(word) = ? ORDER BY verified DESC LIMIT 1", (w_low,)
            ).fetchone()
        if row is not None:
            rec = dict(row)
        conn.close()
    except Exception:
        return None
    _VOCAB_VI_LRU[key] = rec if rec else _OVERLAY_EMPTY
    _VOCAB_VI_LRU.move_to_end(key)
    while len(_VOCAB_VI_LRU) > _VOCAB_VI_LRU_MAX:
        _VOCAB_VI_LRU.popitem(last=False)
    return rec


def _serialize_vocab(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    vid = d.get("id")
    w_low = str(d.get("word") or "").strip().lower()
    cur_m = str(d.get("meaning_vi") or "").strip()
    rep = _lookup_vocab_vi_repair(int(vid) if vid is not None else None, w_low)
    if rep and (not cur_m or cur_m.lower() == w_low or cur_m.startswith("CEFR ")):
        is_verified = int(rep.get("verified", 1)) == 1
        d["meaning_vi"] = rep["meaning_vi"]
        d["ipa_uk"] = d.get("ipa_uk") or rep.get("ipa_uk", "")
        d["ipa_us"] = d.get("ipa_us") or rep.get("ipa_us", "")
        d["example"] = d.get("example") or rep.get("example_en", "")
        d["collocations_vi"] = rep.get("collocations_vi", "")
        d["vi_repaired"] = True
        d["vi_verified"] = is_verified
        d["vi_is_draft"] = not is_verified
        d["vi_repair_tier"] = rep.get("repair_tier") or ("verified_open_dict" if is_verified else "morphological_draft")
        d["verification_tier"] = rep.get("verification_tier") or (
            "human_curated" if d["vi_repair_tier"] == "verified_curated"
            else "open_dict_auto" if d["vi_repair_tier"] == "verified_open_dict"
            else "morphological_lemma_auto" if is_verified
            else "morphological_draft"
        )
    else:
        has_orig = bool(cur_m and cur_m.lower() != w_low and not cur_m.startswith("CEFR "))
        d["vi_repaired"] = False
        d["vi_verified"] = has_orig
        d["vi_is_draft"] = False
        d["verification_tier"] = "legacy_curriculum" if has_orig else "missing"
    d["definition_en"] = d.get("meaning_en", "")
    d["example_en"] = d.get("example", "")
    d["audio_url"] = d.get("audio_uk_url") or d.get("audio_us_url") or ""
    if not d.get("syllables") or not d.get("phonics_breakdown"):
        syl, ph = phonics.quick_syllables_and_phonics(d.get("word", ""))
        d["syllables"] = d.get("syllables") or syl
        d["phonics_breakdown"] = d.get("phonics_breakdown") or ph
    d["synonyms"] = []
    return d


@app.get("/api/search")
async def search_vocab(
    request: Request,
    q: str = Query("", max_length=100),
    tag: str = Query("", max_length=50),
    source: str = Query("", max_length=50),
    topic: str = Query("", max_length=50),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    limit: int = Query(40, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    uid = resolve_user_id(request)
    eff_cefr = (cefr or level).strip().upper()
    eff_tag = (tag or source or topic).strip()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        fts_q = build_fts_query(q)
        where_clauses: list[str] = []
        params: list[Any] = []
        if eff_cefr in CEFR_LEVELS:
            where_clauses.append("v.cefr = ? COLLATE NOCASE")
            params.append(eff_cefr)
        if eff_tag and eff_tag.lower() != "all":
            raw_tag = eff_tag.lower().lstrip("#")
            if raw_tag == "k12" and _ro_table_exists(conn, "k12_vocab_items"):
                where_clauses.append(
                    "(lower(v.tags) LIKE '%#k12%' OR lower(v.word) IN (SELECT DISTINCT lower(word) FROM k12_vocab_items))"
                )
            else:
                clean_tag = "#" + raw_tag
                where_clauses.append("lower(v.tags) LIKE ?")
                params.append(f"%{clean_tag}%")

        if fts_q:
            where_sql = (" AND " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT v.*, bm25(vocab_fts) AS rank
                FROM vocab_fts
                JOIN vocab v ON v.id = vocab_fts.rowid
                WHERE vocab_fts MATCH ? {where_sql}
                ORDER BY
                    CASE WHEN lower(v.word) = lower(?) THEN 0
                         WHEN lower(v.word) LIKE lower(?) THEN 1
                         ELSE 2 END,
                    CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END,
                    rank ASC
                LIMIT ? OFFSET ?
            """
            clean_raw = q.strip()
            rows = conn.execute(sql, [fts_q, *params, clean_raw, f"{clean_raw}%", limit, offset]).fetchall()
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT v.*
                FROM vocab v
                {where_sql}
                ORDER BY
                    CASE v.cefr WHEN 'A1' THEN 1 WHEN 'A2' THEN 2 WHEN 'B1' THEN 3 WHEN 'B2' THEN 4 WHEN 'C1' THEN 5 ELSE 6 END,
                    CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END,
                    CASE WHEN v.word GLOB '[a-z]*' AND v.word NOT GLOB '*[^a-z]*' THEN 0 ELSE 1 END,
                    length(v.word) ASC,
                    v.id ASC
                LIMIT ? OFFSET ?
            """
            rows = conn.execute(sql, [*params, limit, offset]).fetchall()
        _prefetch_vocab_vi_repairs(rows)
        return [_serialize_vocab(r) for r in rows]

    items = await run_ro_db(_q)
    srs_rows = await cloud_db.query_all("SELECT word FROM srs_cards WHERE user_id = ?", (uid,))
    srs_words = {str(r["word"]).lower() for r in srs_rows}
    for it in items:
        it["in_srs"] = 1 if str(it["word"]).lower() in srs_words else 0

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {"items": items, "count": len(items), "elapsed_ms": elapsed_ms}


@app.get("/api/vocab/lookup/{word}")
async def lookup_word(word: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    clean_word = re.sub(r"[^A-Za-z0-9'\-\s]", "", word).strip().lower()
    if not clean_word:
        raise HTTPException(status_code=400, detail="Invalid word")

    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute(
            """
            SELECT *
            FROM vocab
            WHERE lower(word) = ?
            ORDER BY CASE WHEN meaning_vi != '' THEN 0 WHEN meaning_en != '' THEN 1 ELSE 2 END, enriched DESC, id ASC
            LIMIT 1
            """,
            (clean_word,),
        ).fetchone()
        return dict(row) if row else None

    row = await run_ro_db(_q)
    in_srs_row = await cloud_db.query_one(
        "SELECT id FROM srs_cards WHERE user_id = ? AND lower(word) = ?", (uid, clean_word)
    )
    in_srs = 1 if in_srs_row else 0

    cached_lookup = _LOOKUP_RAM_CACHE.get(clean_word)
    if cached_lookup is not None:
        _LOOKUP_RAM_CACHE.move_to_end(clean_word)
        res = dict(cached_lookup)
        res["in_srs"] = in_srs
        return res

    # Live RAM enrichment if missing IPA/definition (never writes to read-only curriculum DB)
    need_fetch = row is None or (not row["ipa_uk"] and not row["audio_uk_url"] and not row["audio_us_url"]) or not row["meaning_en"] or row["enriched"] == 0
    live_patch: dict[str, Any] = {}
    if need_fetch and " " not in clean_word:
        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
                resp = await client.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{clean_word}")
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and data:
                        entry = data[0]
                        ipa_uk, ipa_us, aud_uk, aud_us = "", "", "", ""
                        for p in entry.get("phonetics", []):
                            txt = p.get("text") or ""
                            aud = p.get("audio") or ""
                            if aud:
                                if "-uk" in aud.lower() and not aud_uk:
                                    aud_uk = aud
                                elif "-us" in aud.lower() and not aud_us:
                                    aud_us = aud
                                elif not aud_us:
                                    aud_us = aud
                            if txt:
                                if "-uk" in aud.lower() and not ipa_uk:
                                    ipa_uk = txt
                                elif "-us" in aud.lower() and not ipa_us:
                                    ipa_us = txt
                                elif not ipa_uk:
                                    ipa_uk = txt
                        ipa_us = ipa_us or ipa_uk or entry.get("phonetic") or ""
                        ipa_uk = ipa_uk or ipa_us
                        aud_uk = aud_uk or aud_us
                        aud_us = aud_us or aud_uk
                        meanings = entry.get("meanings", [])
                        pos = meanings[0].get("partOfSpeech", "noun") if meanings else "noun"
                        defs = meanings[0].get("definitions", []) if meanings else []
                        def_en = defs[0].get("definition", "") if defs else ""
                        ex_en = defs[0].get("example", "") if defs else ""
                        syl, phon = phonics.quick_syllables_and_phonics(clean_word)
                        live_patch = {
                            "ipa_uk": ipa_uk,
                            "ipa_us": ipa_us,
                            "syllables": syl,
                            "phonics_breakdown": phon,
                            "pos": pos,
                            "audio_uk_url": aud_uk,
                            "audio_us_url": aud_us,
                            "meaning_en": def_en,
                            "example": ex_en,
                        }
                # Fallback to Wiktionary REST API if definition still missing
                if not live_patch.get("meaning_en"):
                    rw = await client.get(
                        f"https://en.wiktionary.org/api/rest_v1/page/definition/{clean_word}",
                        headers={"User-Agent": "OmniEnglishAI/9.0"},
                    )
                    if rw.status_code == 200:
                        wdata = rw.json().get("en") or []
                        if isinstance(wdata, list) and wdata:
                            item0 = wdata[0]
                            defs0 = item0.get("definitions") or []
                            raw_def = re.sub(r"<[^>]+>", "", str((defs0[0] or {}).get("definition") or "")).strip() if defs0 else ""
                            if raw_def:
                                syl, phon = phonics.quick_syllables_and_phonics(clean_word)
                                live_patch.setdefault("syllables", syl)
                                live_patch.setdefault("phonics_breakdown", phon)
                                live_patch.setdefault("pos", str(item0.get("partOfSpeech") or "word").lower())
                                live_patch["meaning_en"] = raw_def
        except Exception:
            pass

    if row is None:
        syl, phon = phonics.quick_syllables_and_phonics(clean_word)
        return {
            "found": bool(live_patch),
            "id": None,
            "word": clean_word,
            "pos": live_patch.get("pos", "word"),
            "cefr": "B2",
            "tags": "",
            "ipa_uk": live_patch.get("ipa_uk", ""),
            "ipa_us": live_patch.get("ipa_us", ""),
            "syllables": live_patch.get("syllables", syl),
            "phonics_breakdown": live_patch.get("phonics_breakdown", phon),
            "audio_uk_url": live_patch.get("audio_uk_url", ""),
            "audio_us_url": live_patch.get("audio_us_url", ""),
            "audio_url": live_patch.get("audio_uk_url") or live_patch.get("audio_us_url") or "",
            "meaning_en": live_patch.get("meaning_en") or "Chưa có định nghĩa trong từ điển cục bộ.",
            "definition_en": live_patch.get("meaning_en") or "Chưa có định nghĩa trong từ điển cục bộ.",
            "meaning_vi": "Chưa có nghĩa tiếng Việt",
            "example": live_patch.get("example", ""),
            "example_en": live_patch.get("example", ""),
            "synonyms": [],
            "in_srs": in_srs,
        }

    for k, v in live_patch.items():
        if v and (not row.get(k) or str(row.get(k)).startswith("CEFR ")):
            row[k] = v
    res = _serialize_vocab(row)
    res["found"] = True
    res["in_srs"] = in_srs
    if res.get("meaning_en") or res.get("meaning_vi") or res.get("ipa_uk"):
        _LOOKUP_RAM_CACHE[clean_word] = dict(res)
        _LOOKUP_RAM_CACHE.move_to_end(clean_word)
        while len(_LOOKUP_RAM_CACHE) > _LOOKUP_RAM_CACHE_MAX:
            _LOOKUP_RAM_CACHE.popitem(last=False)
    return res


@app.get("/api/vocab/stats")
async def get_vocab_stats(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        total = int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0])
        orig_ok = int(
            conn.execute(
                "SELECT COUNT(*) FROM vocab WHERE trim(coalesce(meaning_vi,'')) != '' AND lower(trim(meaning_vi)) != lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %'"
            ).fetchone()[0]
        )
        cefr_rows = conn.execute("SELECT cefr, COUNT(*) AS cnt FROM vocab GROUP BY cefr").fetchall()
        tag_counts = {}
        for t in ("#ielts", "#toeic", "#aptis", "#oxford", "#idioms", "#spelling", "#a1", "#a2", "#b1", "#b2", "#c1", "#c2"):
            tag_counts[t] = int(conn.execute("SELECT COUNT(*) FROM vocab WHERE tags LIKE ?", (f"%{t}%",)).fetchone()[0])
        overlay_stats = {
            "verified_repairs": 0,
            "draft_repairs": 0,
            "flagged_non_lexical": 0,
            "effective_vi_ok": orig_ok,
            "effective_vi_coverage_pct": round(orig_ok / max(1, total) * 100, 2),
        }
        ov_path = _overlay_db_path()
        if ov_path is not None:
            try:
                ov = sqlite3.connect(ov_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)
                v_cnt = int(ov.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified = 1").fetchone()[0])
                d_cnt = int(ov.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified = 0").fetchone()[0])
                tier_breakdown: dict[str, int] = {}
                try:
                    cols_ov = {r[1] for r in ov.execute("PRAGMA table_info(vocab_vi_repairs)")}
                    tier_col = "verification_tier" if "verification_tier" in cols_ov else "repair_tier"
                    tier_breakdown = {
                        str(r[0]): int(r[1])
                        for r in ov.execute(f"SELECT COALESCE({tier_col}, 'open_dict_auto'), COUNT(*) FROM vocab_vi_repairs GROUP BY 1")
                    }
                except Exception:
                    tier_breakdown = {}
                try:
                    f_cnt = int(ov.execute("SELECT COUNT(*) FROM vocab_vi_audit_flags").fetchone()[0])
                except Exception:
                    f_cnt = 0
                ov.close()
                eff = min(total, orig_ok + v_cnt + d_cnt)
                overlay_stats = {
                    "verified_repairs": v_cnt,
                    "draft_repairs": d_cnt,
                    "flagged_non_lexical": f_cnt,
                    "effective_vi_ok": eff,
                    "effective_vi_coverage_pct": round(eff / max(1, total) * 100, 2),
                    "tier_breakdown": tier_breakdown,
                }
            except Exception:
                pass
        return {
            "total": total,
            "cefr": {r["cefr"]: int(r["cnt"]) for r in cefr_rows},
            "tags": tag_counts,
            "overlay_repair": overlay_stats,
        }

    vocab_meta = await run_ro_db(_q)
    srs_rows = await cloud_db.query_all(
        "SELECT status, COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? GROUP BY status", (uid,)
    )
    srs_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
    today = date.today().isoformat()
    due_row = await cloud_db.query_one(
        "SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? AND next_review_date <= ?",
        (uid, today),
    )
    return {
        "total_vocabulary": vocab_meta["total"],
        "cefr_distribution": vocab_meta["cefr"],
        "tag_counts": vocab_meta["tags"],
        "overlay_repair": vocab_meta["overlay_repair"],
        "srs": {
            "learning": srs_map.get("learning", 0),
            "reviewing": srs_map.get("reviewing", 0),
            "mastered": srs_map.get("mastered", 0),
            "total": sum(srs_map.values()),
            "due": int((due_row or {}).get("cnt") or 0),
        },
    }


def _sample_arena_questions(conn: sqlite3.Connection, tag: str = "", cefr: str = "", count: int = 10, level: str = "") -> list[dict[str, Any]]:
    lvl_eff = (level or cefr or "").strip().upper()
    if lvl_eff in ("ALL", "TAT CA", "TẤT CẢ"):
        lvl_eff = ""
    if not tag.strip() and _ro_table_exists(conn, "arena_questions"):
        if lvl_eff in (*CEFR_LEVELS, "IELTS", "TOEIC", "K12"):
            aq_rows = conn.execute(
                """
                SELECT id, level, category, q_type, word, ipa, prompt, options_json, answer, explanation_vi, cefr
                FROM arena_questions
                WHERE upper(level) = ? OR upper(cefr) = ?
                ORDER BY RANDOM()
                LIMIT ?
                """,
                (lvl_eff, lvl_eff, count),
            ).fetchall()
        else:
            aq_rows = conn.execute(
                """
                SELECT id, level, category, q_type, word, ipa, prompt, options_json, answer, explanation_vi, cefr
                FROM arena_questions
                ORDER BY RANDOM()
                LIMIT ?
                """,
                (count,),
            ).fetchall()
        if len(aq_rows) >= 4:
            out_q: list[dict[str, Any]] = []
            for r in aq_rows:
                try:
                    opts = json.loads(r["options_json"] or "[]")
                except Exception:
                    opts = []
                ans = r["answer"] or ""
                if not isinstance(opts, list) or len(opts) != 4 or len({str(o).strip().casefold() for o in opts}) != 4 or ans not in opts or not all(isinstance(o, str) and 0 < len(o.strip()) <= 100 for o in opts):
                    continue
                out_q.append(
                    {
                        "id": f"aq_{r['id']}",
                        "word": r["word"],
                        "ipa": r["ipa"],
                        "cefr": r["cefr"],
                        "level": r["level"],
                        "category": r["category"],
                        "q_type": r["q_type"],
                        "prompt": r["prompt"],
                        "options": opts,
                        "answer": ans,
                        "answer_index": opts.index(ans),
                        "explanation_vi": r["explanation_vi"],
                    }
                )
            if len(out_q) >= 4:
                return out_q

    where = [
        "length(trim(coalesce(meaning_vi, ''))) BETWEEN 2 AND 100",
        "lower(trim(meaning_vi)) != lower(trim(word))",
        "meaning_vi NOT LIKE 'CEFR %'",
        "length(word) >= 3",
    ]
    params: list[Any] = []
    if tag:
        t = tag.strip().lower()
        if not t.startswith("#"):
            t = "#" + t
        where.append("tags LIKE ?")
        params.append(f"%{t}%")
    if lvl_eff in CEFR_LEVELS:
        where.append("cefr = ? COLLATE NOCASE")
        params.append(lvl_eff)
    elif lvl_eff:
        return []

    where_sql = " AND ".join(where)
    targets = conn.execute(
        f"SELECT id, word, pos, cefr, tags, ipa_uk, syllables, phonics_breakdown, meaning_vi, meaning_en, example FROM vocab WHERE {where_sql} ORDER BY RANDOM() LIMIT ?",
        [*params, count],
    ).fetchall()
    distractor_pool = conn.execute(
        "SELECT meaning_vi FROM vocab WHERE length(trim(coalesce(meaning_vi, ''))) BETWEEN 2 AND 100 AND lower(trim(meaning_vi)) != lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %' ORDER BY RANDOM() LIMIT 80"
    ).fetchall()
    pool_meanings = [r["meaning_vi"] for r in distractor_pool if r["meaning_vi"]]

    questions = []
    for idx, t in enumerate(targets):
        correct = t["meaning_vi"]
        wrongs = list(dict.fromkeys(m for m in pool_meanings if m.strip().casefold() != correct.strip().casefold()))
        if len(wrongs) < 3:
            continue
        random.shuffle(wrongs)
        opts = [correct, *wrongs[:3]]
        random.shuffle(opts)
        questions.append(
            {
                "id": f"arena_{t['id']}_{idx}",
                "vocab_id": t["id"],
                "word": t["word"],
                "pos": t["pos"],
                "cefr": t["cefr"],
                "level": t["cefr"],
                "ipa": t["ipa_uk"],
                "syllables": t["syllables"],
                "phonics_breakdown": t["phonics_breakdown"],
                "example_en": t["example"],
                "options": opts,
                "answer": correct,
                "answer_index": opts.index(correct),
            }
        )
    return questions


@app.get("/api/vocab/arena")
async def get_vocab_arena(
    tag: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=24),
    count: int = Query(10, ge=4, le=30),
) -> dict[str, Any]:
    questions = await run_ro_db(_sample_arena_questions, tag, cefr, count, level)
    return {"questions": questions, "count": len(questions)}


# ---------------------------------------------------------------------------
# SRS Decks & Cards (Backed by CloudUserDB + Hydrated from Read-Only Vocab)
# ---------------------------------------------------------------------------
async def _hydrate_srs_cards(raw_cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not raw_cards:
        return []
    words = sorted({str(c["word"]).lower() for c in raw_cards if c.get("word")})

    def _q(conn: sqlite3.Connection) -> dict[str, dict[str, Any]]:
        if not words:
            return {}
        placeholders = ",".join("?" for _ in words)
        rows = conn.execute(
            f"SELECT * FROM vocab WHERE lower(word) IN ({placeholders}) ORDER BY enriched DESC, id ASC",
            words,
        ).fetchall()
        by_word: dict[str, dict[str, Any]] = {}
        for r in rows:
            lw = str(r["word"]).lower()
            if lw not in by_word:
                by_word[lw] = _serialize_vocab(r)
        return by_word

    vocab_map = await run_ro_db(_q)
    hydrated: list[dict[str, Any]] = []
    for c in raw_cards:
        w = str(c.get("word") or "").lower()
        v = vocab_map.get(w, {})
        syl, ph = phonics.quick_syllables_and_phonics(w)
        item = {
            **c,
            "pos": v.get("pos", "word"),
            "cefr": v.get("cefr", "B2"),
            "tags": v.get("tags", ""),
            "ipa_uk": v.get("ipa_uk", ""),
            "ipa_us": v.get("ipa_us", ""),
            "syllables": v.get("syllables") or syl,
            "phonics_breakdown": v.get("phonics_breakdown") or ph,
            "audio_uk_url": v.get("audio_uk_url", ""),
            "audio_us_url": v.get("audio_us_url", ""),
            "audio_url": v.get("audio_url", ""),
            "definition_en": v.get("meaning_en", ""),
            "meaning_vi": v.get("meaning_vi", ""),
            "example_en": v.get("example", ""),
            "synonyms": [],
        }
        hydrated.append(item)
    return hydrated


@app.get("/api/srs/decks")
@app.get("/api/decks")
async def list_decks(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    decks = await cloud_db.query_all("SELECT * FROM user_decks WHERE user_id = ? ORDER BY id ASC", (uid,))
    today = date.today().isoformat()
    cards = await cloud_db.query_all("SELECT deck_id, next_review_date FROM srs_cards WHERE user_id = ?", (uid,))
    counts: dict[int, int] = {}
    dues: dict[int, int] = {}
    for c in cards:
        did = int(c.get("deck_id") or 1)
        counts[did] = counts.get(did, 0) + 1
        if str(c.get("next_review_date") or "") <= today:
            dues[did] = dues.get(did, 0) + 1
    for d in decks:
        did = int(d["id"])
        d["card_count"] = counts.get(did, 0)
        d["due_count"] = dues.get(did, 0)
    return {"decks": decks}


@app.post("/api/srs/decks")
@app.post("/api/decks")
async def create_deck(payload: DeckCreatePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    name = payload.name.strip()
    existing = await cloud_db.query_one("SELECT id FROM user_decks WHERE user_id = ? AND name = ?", (uid, name))
    if existing:
        raise HTTPException(status_code=409, detail="Tên bộ thẻ đã tồn tại.")
    await cloud_db.execute(
        "INSERT INTO user_decks(user_id, name, description) VALUES (?, ?, ?)",
        (uid, name, payload.description.strip()),
    )
    row = await cloud_db.query_one("SELECT * FROM user_decks WHERE user_id = ? AND name = ?", (uid, name))
    return {"deck": row}


@app.get("/api/srs/cards")
async def list_srs_cards(
    request: Request,
    deck_id: int | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    if deck_id:
        rows = await cloud_db.query_all(
            "SELECT * FROM srs_cards WHERE user_id = ? AND deck_id = ? ORDER BY id DESC LIMIT ?",
            (uid, deck_id, limit),
        )
    else:
        rows = await cloud_db.query_all(
            "SELECT * FROM srs_cards WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (uid, limit),
        )
    cards = await _hydrate_srs_cards(rows)
    return {"cards": cards, "count": len(cards)}


@app.post("/api/srs/add")
async def add_srs_card(payload: SrsAddPayload, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    deck_id = payload.deck_id
    if not deck_id:
        drow = await cloud_db.query_one("SELECT id FROM user_decks WHERE user_id = ? ORDER BY id ASC LIMIT 1", (uid,))
        if not drow:
            await cloud_db.execute(
                "INSERT INTO user_decks(user_id, name, description) VALUES (?, 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định')",
                (uid,),
            )
            drow = await cloud_db.query_one("SELECT id FROM user_decks WHERE user_id = ? ORDER BY id ASC LIMIT 1", (uid,))
        assert drow is not None
        deck_id = int(drow["id"])

    def _resolve_vocab(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if payload.vocab_id:
            r = conn.execute("SELECT * FROM vocab WHERE id = ?", (payload.vocab_id,)).fetchone()
            if r:
                return dict(r)
        if payload.word:
            cw = payload.word.strip().lower()
            r = conn.execute("SELECT * FROM vocab WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1", (cw,)).fetchone()
            if r:
                return dict(r)
        return None

    vrow = await run_ro_db(_resolve_vocab)
    word = (vrow["word"] if vrow else (payload.word or "")).strip().lower()
    if not word:
        raise HTTPException(status_code=400, detail="Cần vocab_id hoặc word")
    vocab_id = int(vrow["id"]) if vrow else int(payload.vocab_id or 0)
    today = date.today().isoformat()

    await cloud_db.execute(
        """
        INSERT INTO srs_cards(user_id, deck_id, vocab_id, word, ease_factor, interval, repetitions, next_review_date, status)
        VALUES (?, ?, ?, ?, 2.5, 0, 0, ?, 'learning')
        ON CONFLICT(user_id, word) DO UPDATE SET deck_id = excluded.deck_id
        """,
        (uid, deck_id, vocab_id, word, today),
    )
    card_row = await cloud_db.query_one("SELECT * FROM srs_cards WHERE user_id = ? AND word = ?", (uid, word))
    cards = await _hydrate_srs_cards([card_row] if card_row else [])
    return {"ok": True, "card": cards[0] if cards else card_row}


@app.get("/api/srs/due")
async def get_srs_due(
    request: Request,
    deck_id: int | None = Query(None),
    limit: int = Query(30, ge=1, le=100),
    include_all: bool = Query(False),
) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    today = date.today().isoformat()
    where = ["user_id = ?"]
    params: list[Any] = [uid]
    if deck_id:
        where.append("deck_id = ?")
        params.append(deck_id)
    if not include_all:
        where.append("next_review_date <= ?")
        params.append(today)

    where_sql = " AND ".join(where)
    rows = await cloud_db.query_all(
        f"SELECT * FROM srs_cards WHERE {where_sql} ORDER BY next_review_date ASC, id ASC LIMIT ?",
        [*params, limit],
    )
    decks = await cloud_db.query_all("SELECT id, name FROM user_decks WHERE user_id = ?", (uid,))
    deck_names = {int(d["id"]): d["name"] for d in decks}
    cards = await _hydrate_srs_cards(rows)
    for c in cards:
        c["deck_name"] = deck_names.get(int(c.get("deck_id") or 1), "Bộ thẻ của tôi")

    due_row = await cloud_db.query_one(
        "SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? AND next_review_date <= ?", (uid, today)
    )
    all_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ?", (uid,))
    return {
        "cards": cards,
        "due_count": int((due_row or {}).get("cnt") or 0),
        "total_cards": int((all_row or {}).get("cnt") or 0),
    }


@app.post("/api/srs/review")
async def review_srs_card(payload: SrsReviewPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one("SELECT * FROM srs_cards WHERE id = ? AND user_id = ?", (payload.card_id, uid))
    if not row:
        raise HTTPException(status_code=404, detail="Card not found")

    q = payload.quality
    ef = float(row.get("ease_factor") or 2.5)
    interval = int(row.get("interval") or 0)
    reps = int(row.get("repetitions") or 0)

    if q < 3:
        reps = 0
        interval = 1
        status = "learning"
    else:
        if reps == 0:
            interval = 1
        elif reps == 1:
            interval = 6
        else:
            interval = max(1, round(interval * ef))
        reps += 1
        status = "mastered" if (interval >= 21 and reps >= 3) else "reviewing"

    ef = max(1.3, round(ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), 4))
    next_date = (date.today() + timedelta(days=interval)).isoformat()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    await cloud_db.execute(
        """
        UPDATE srs_cards
        SET ease_factor = ?, interval = ?, repetitions = ?, next_review_date = ?, status = ?, last_reviewed_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (ef, interval, reps, next_date, status, now_str, payload.card_id, uid),
    )
    profile = await cloud_db.record_study_and_xp(uid, skill="vocab", minutes_spent=1, cards_reviewed=1, xp_earned=10)
    updated = await cloud_db.query_one("SELECT * FROM srs_cards WHERE id = ?", (payload.card_id,))
    return {
        "ok": True,
        "card": updated,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


# ---------------------------------------------------------------------------
# YouTube Studio (Read-Only Curriculum + Cloud Progress + RAM Lazy Hydration)
# ---------------------------------------------------------------------------
@app.get("/api/youtube/embed-fallback")
async def youtube_embed_fallback(q: str = Query(..., min_length=2, max_length=120), exclude: str = Query("", max_length=200)) -> dict[str, Any]:
    """Find embeddable YouTube Lyric/Audio alternatives when an official VEVO/WMG MV throws Error 101/150."""
    excluded = {x.strip() for x in exclude.split(",") if x.strip()}
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=7.0) as client:
            r = await client.get(
                "https://www.youtube.com/results",
                params={"search_query": q.strip()},
                headers={"User-Agent": "Mozilla/5.0"},
            )
            candidates = [
                vid for vid in dict.fromkeys(re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', r.text))
                if vid not in excluded
            ][:7]

            async def _probe(vid: str) -> tuple[str, int] | None:
                try:
                    rw = await client.get(f"https://www.youtube.com/watch?v={vid}", headers={"User-Agent": "Mozilla/5.0"}, timeout=4.5)
                    if '"playableInEmbed":true' in rw.text:
                        priority = 1 if "VEVO" in rw.text[:45000] else 0
                        return (vid, priority)
                except Exception:
                    return None
                return None

            checked = await asyncio.gather(*(_probe(v) for v in candidates))
            embeddable = [v for v, _ in sorted((x for x in checked if x is not None), key=lambda it: it[1])]
            return {"ok": True, "video_ids": embeddable, "primary_id": embeddable[0] if embeddable else ""}
    except Exception:
        return {"ok": False, "video_ids": [], "primary_id": ""}


@app.get("/api/youtube/videos")
async def list_youtube_videos(
    request: Request,
    tag: str = Query("", max_length=60),
    category: str = Query("", max_length=60),
    accent: str = Query("", max_length=20),
    q: str = Query("", max_length=100),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    has_transcript: int | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
) -> dict[str, Any]:
    uid = resolve_user_id(request)
    eff_tag = (tag or category).strip()
    eff_cefr = (cefr or level).strip().upper()
    eff_accent = accent.strip().upper()

    def _q(conn: sqlite3.Connection) -> tuple[list[dict[str, Any]], int]:
        where = ["1=1"]
        params: list[Any] = []
        if eff_tag and eff_tag.lower() != "all":
            clean_tag = eff_tag.lower()
            if not clean_tag.startswith("#"):
                clean_tag = "#" + clean_tag
            where.append("lower(tags) LIKE ?")
            params.append(f"%{clean_tag}%")
        if eff_accent == "UK":
            where.append(
                "(lower(tags) LIKE '%#bbc%' OR lower(tags) LIKE '%#uk%' OR lower(tags) LIKE '%british%' "
                "OR lower(channel_name) LIKE '%bbc%' OR lower(channel_name) LIKE '%luke%' "
                "OR lower(channel_name) LIKE '%lucy%' OR lower(channel_name) LIKE '%liz%')"
            )
        elif eff_accent == "US":
            where.append(
                "(lower(tags) LIKE '%#voa%' OR lower(tags) LIKE '%#us%' OR lower(tags) LIKE '%#ted%' "
                "OR lower(tags) LIKE '%american%' OR lower(channel_name) LIKE '%voa%' "
                "OR lower(channel_name) LIKE '%ted%' OR lower(channel_name) LIKE '%rachel%' "
                "OR lower(channel_name) LIKE '%vanessa%')"
            )
        elif eff_accent in ("AUS", "AU", "AUSTRALIA"):
            where.append(
                "(lower(tags) LIKE '%aus%' OR lower(tags) LIKE '%australia%' "
                "OR lower(channel_name) LIKE '%aus%' OR lower(channel_name) LIKE '%australia%' "
                "OR lower(channel_name) LIKE '%mmmenglish%')"
            )
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR channel_name LIKE ? OR tags LIKE ?)")
            params.extend([like, like, like])
        if eff_cefr in CEFR_LEVELS:
            where.append("cefr = ? COLLATE NOCASE")
            params.append(eff_cefr)
        if has_transcript is not None:
            where.append("has_transcript = ?")
            params.append(int(has_transcript))

        where_sql = " AND ".join(where)
        total = int(conn.execute(f"SELECT COUNT(*) FROM videos WHERE {where_sql}", params).fetchone()[0])
        offset = (page - 1) * limit
        rows = conn.execute(
            f"""
            SELECT id, video_id, title, channel_name, thumbnail_url, tags, cefr,
                   duration_sec, has_transcript, sentence_count, last_sentence_idx,
                   best_dictation_score, best_shadowing_score, created_at
            FROM videos
            WHERE {where_sql}
            ORDER BY has_transcript DESC, id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["category"] = d["tags"]
            items.append(d)
        return items, total

    items, total = await run_ro_db(_q)
    prog_rows = await cloud_db.query_all(
        "SELECT item_key, best_score, meta_json FROM user_progress WHERE user_id = ? AND kind = 'video'",
        (uid,),
    )
    prog_map = {str(p["item_key"]): p for p in prog_rows}
    for it in items:
        it["best_dictation_score"] = 0
        it["best_shadowing_score"] = 0
        it["last_sentence_idx"] = 0
        p = prog_map.get(str(it["video_id"]))
        if p:
            try:
                meta = json.loads(p.get("meta_json") or "{}")
            except Exception:
                meta = {}
            it["best_dictation_score"] = float(meta.get("best_dictation_score") or 0)
            it["best_shadowing_score"] = float(meta.get("best_shadowing_score") or 0)
            it["last_sentence_idx"] = int(meta.get("last_sentence_idx") or 0)

    total_pages = max(1, (total + limit - 1) // limit)
    return {
        "items": items,
        "videos": items,
        "lessons": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@app.get("/api/youtube/lessons")
async def list_youtube_lessons_alias(
    request: Request,
    category: str = Query("", max_length=60),
    cefr: str = Query("", max_length=10),
    limit: int = Query(48, ge=1, le=100),
) -> dict[str, Any]:
    res = await list_youtube_videos(
        request=request,
        tag=category,
        category="",
        accent="",
        q="",
        cefr=cefr,
        level="",
        has_transcript=None,
        page=1,
        limit=limit,
    )
    return {"lessons": res["items"], "items": res["items"], "total": res["total"]}


@app.get("/api/youtube/lesson/{vid}")
@app.get("/api/youtube/lessons/{vid}")
async def get_youtube_lesson_detail(vid: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    s = str(vid).strip()

    def _q(conn: sqlite3.Connection) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        row = None
        if s.isdigit():
            row = conn.execute("SELECT * FROM videos WHERE id = ?", (int(s),)).fetchone()
        if not row:
            row = conn.execute("SELECT * FROM videos WHERE video_id = ?", (s,)).fetchone()
        if not row:
            return None, []
        segs = conn.execute("SELECT * FROM video_segments WHERE video_ref_id = ? ORDER BY idx ASC", (row["id"],)).fetchall()
        return dict(row), [dict(sr) for sr in segs]

    row_dict, seg_rows = await run_ro_db(_q)
    yt_id = row_dict["video_id"] if row_dict else (extract_youtube_id(s) or "")

    if not row_dict and yt_id in _YT_RAM_CACHE:
        cached_lesson = dict(_YT_RAM_CACHE[yt_id])
        return {"lesson": cached_lesson, "video": cached_lesson, "segments": cached_lesson.get("sentences", [])}

    if row_dict and seg_rows:
        sentences = [
            {
                "idx": sr["idx"],
                "start": sr["start_sec"],
                "start_sec": sr["start_sec"],
                "duration": sr["duration_sec"],
                "duration_sec": sr["duration_sec"],
                "text": sr["text"],
                "cefr": sr["cefr"],
                "xray": _xray_sentence(sr["text"]),
            }
            for sr in seg_rows
        ]
        lesson = dict(row_dict)
        lesson["sentences"] = sentences
        lesson["segments"] = sentences
    else:
        if not yt_id:
            raise HTTPException(status_code=404, detail="YouTube video not found")
        if yt_id in _YT_RAM_CACHE:
            lesson = dict(_YT_RAM_CACHE[yt_id])
            sentences = lesson.get("sentences", [])
        else:
            segs, transcript_notice = await video_exam_normalizer.safe_fetch_youtube_segments(
                yt_id,
                fetch_youtube_transcript_segments_sync,
                timeout_sec=5.0,
            )
            sentences = segs
            last_end = int(round(segs[-1]["start_sec"] + segs[-1]["duration_sec"])) if segs else int((row_dict or {}).get("duration_sec") or 0)
            lesson = dict(row_dict) if row_dict else {
                "id": 0,
                "video_id": yt_id,
                "title": f"YouTube Lesson ({yt_id})",
                "channel_name": "YouTube Creator",
                "thumbnail_url": f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
                "tags": "#daily",
                "cefr": estimate_cefr(" ".join(x["text"] for x in segs[:20])) if segs else "B1",
                "duration_sec": last_end,
                "last_sentence_idx": 0,
                "best_dictation_score": 0,
                "best_shadowing_score": 0,
            }
            lesson["has_transcript"] = 1 if segs else 0
            lesson["sentence_count"] = len(segs)
            lesson["sentences"] = segs
            lesson["segments"] = segs
            if transcript_notice:
                lesson["transcript_unavailable"] = True
                lesson["notice_vi"] = transcript_notice
            else:
                _put_yt_ram_cache(yt_id, lesson)

    # Overlay cloud progress for user
    prog = await cloud_db.query_one(
        "SELECT meta_json FROM user_progress WHERE user_id = ? AND kind = 'video' AND item_key = ?",
        (uid, yt_id),
    )
    if prog:
        try:
            meta = json.loads(prog.get("meta_json") or "{}")
            lesson["best_dictation_score"] = max(float(lesson.get("best_dictation_score") or 0), float(meta.get("best_dictation_score") or 0))
            lesson["best_shadowing_score"] = max(float(lesson.get("best_shadowing_score") or 0), float(meta.get("best_shadowing_score") or 0))
            lesson["last_sentence_idx"] = int(meta.get("last_sentence_idx") or lesson.get("last_sentence_idx") or 0)
        except Exception:
            pass

    return {"lesson": lesson, "video": lesson, "segments": sentences}


_SUBTITLE_VI_CACHE: OrderedDict[str, str] = OrderedDict()


class SubtitleTranslateItem(BaseModel):
    idx: int
    text: str = Field(..., max_length=600)


class SubtitleTranslatePayload(BaseModel):
    video_id: str = Field(default="", max_length=80)
    items: list[SubtitleTranslateItem] = Field(default_factory=list)


async def _batch_translate_en_vi_gtx(texts: list[str]) -> list[str]:
    if not texts:
        return []
    delim = "\n@@ZSEP@@\n"
    joined = delim.join(t.replace("\n", " ").strip() for t in texts)
    if len(joined) > 4200:
        out: list[str] = []
        mid = max(1, len(texts) // 2)
        out.extend(await _batch_translate_en_vi_gtx(texts[:mid]))
        out.extend(await _batch_translate_en_vi_gtx(texts[mid:]))
        return out
    url = "https://translate.googleapis.com/translate_a/single"
    params = {"client": "gtx", "sl": "en", "tl": "vi", "dt": "t", "q": joined}
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        if resp.status_code != 200:
            raise RuntimeError(f"GTX HTTP {resp.status_code}")
        data = resp.json()
        raw_vi = "".join(str(part[0] or "") for part in (data[0] or []) if isinstance(part, list) and part)
    parts = [p.strip() for p in re.split(r"\s*@@\s*ZSEP\s*@@\s*", raw_vi)]
    if len(parts) == len(texts):
        return parts
    # Fallback individual fast lookup if separator shifted
    results: list[str] = []
    async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
        for txt in texts:
            r = await client.get(url, params={"client": "gtx", "sl": "en", "tl": "vi", "dt": "t", "q": txt})
            if r.status_code == 200:
                d = r.json()
                results.append("".join(str(part[0] or "") for part in (d[0] or []) if isinstance(part, list) and part).strip())
            else:
                results.append("")
    return results


@app.post("/api/youtube/translate-segments")
async def translate_youtube_segments(payload: SubtitleTranslatePayload) -> dict[str, Any]:
    items = (payload.items or [])[:25]
    if not items:
        return {"ok": True, "translations": []}

    results: dict[int, tuple[str, str]] = {}
    missing_idxs: list[int] = []
    missing_texts: list[str] = []

    for it in items:
        clean = re.sub(r"\s+", " ", (it.text or "")).strip()
        if not clean:
            results[it.idx] = ("", "empty")
            continue
        cached = _SUBTITLE_VI_CACHE.get(clean)
        if cached:
            _SUBTITLE_VI_CACHE.move_to_end(clean)
            results[it.idx] = (cached, "cache")
        else:
            missing_idxs.append(it.idx)
            missing_texts.append(clean)

    if missing_texts:
        translated_list: list[str] = []
        src_used = "gtx_en_vi"
        try:
            translated_list = await _batch_translate_en_vi_gtx(missing_texts)
        except Exception:
            translated_list = []

        if len(translated_list) != len(missing_texts) or not any(translated_list):
            # Local read-only SQLite vocab gloss fallback (works offline!)
            src_used = "vocab_gloss"
            def _gloss_batch(conn: sqlite3.Connection) -> list[str]:
                out_g: list[str] = []
                for sent in missing_texts:
                    words = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", sent)][:6]
                    glosses: list[str] = []
                    for w in words:
                        row = conn.execute("SELECT meaning_vi FROM vocab WHERE lower(word) = ? LIMIT 1", (w,)).fetchone()
                        if row and str(row[0] or "").strip():
                            glosses.append(f"{w}: {str(row[0]).split(';')[0].strip()}")
                    out_g.append(" · ".join(glosses[:3]) if glosses else "")
                return out_g
            try:
                translated_list = await run_ro_db(_gloss_batch)
            except Exception:
                translated_list = [""] * len(missing_texts)

        for idx_val, orig_txt, vi_txt in zip(missing_idxs, missing_texts, translated_list):
            clean_vi = (vi_txt or "").strip()
            if clean_vi and src_used == "gtx_en_vi":
                _SUBTITLE_VI_CACHE[orig_txt] = clean_vi
                if len(_SUBTITLE_VI_CACHE) > 8000:
                    _SUBTITLE_VI_CACHE.popitem(last=False)
            results[idx_val] = (clean_vi, src_used)

    out_items = [
        {"idx": it.idx, "vi": results.get(it.idx, ("", "none"))[0], "source": results.get(it.idx, ("", "none"))[1]}
        for it in items
    ]
    return {"ok": True, "translations": out_items}


@app.post("/api/youtube/import")
@app.post("/api/youtube/create")
async def import_youtube(payload: YoutubeImportPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    raw_url = validate_youtube_import_target(payload.url.strip())

    tag = (payload.tag or payload.category or "#daily").strip().lower()
    if not tag.startswith("#"):
        tag = "#" + tag

    is_collection = any(tok in raw_url for tok in ("playlist", "list=", "/@", "/channel/", "/c/", "/videos"))
    single_vid = extract_youtube_id(raw_url) if not is_collection else None

    if single_vid:
        def _find_existing(conn: sqlite3.Connection) -> dict[str, Any] | None:
            r = conn.execute("SELECT * FROM videos WHERE video_id = ?", (single_vid,)).fetchone()
            return dict(r) if r else None

        existing = await run_ro_db(_find_existing)
        if existing and int(existing.get("has_transcript") or 0) == 1:
            detail = await get_youtube_lesson_detail(single_vid, request)
            return {**detail, "imported_count": 1, "created": False, "video_id": single_vid}

        title = (existing or {}).get("title") or ""
        channel = (existing or {}).get("channel_name") or ""
        thumb = (existing or {}).get("thumbnail_url") or f"https://i.ytimg.com/vi/{single_vid}/hqdefault.jpg"
        oembed_verified = False
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={single_vid}&format=json")
                if r.status_code in (400, 401, 403, 404):
                    raise HTTPException(status_code=400, detail=f"Video YouTube ({single_vid}) không tồn tại, đã bị xóa hoặc ở chế độ riêng tư.")
                if r.status_code == 200:
                    meta = r.json()
                    title = meta.get("title") or title or f"YouTube Video ({single_vid})"
                    channel = meta.get("author_name") or channel or "YouTube Creator"
                    thumb = meta.get("thumbnail_url") or thumb
                    oembed_verified = True
        except HTTPException:
            raise
        except Exception:
            pass

        import_notice = ""
        try:
            segs = await asyncio.wait_for(asyncio.to_thread(fetch_youtube_transcript_segments_sync, single_vid), timeout=20.0)
        except asyncio.TimeoutError:
            segs = []
            import_notice = "Video mất quá lâu để trích phụ đề — đã mở trực tiếp ở chế độ phát ngay."
        except HTTPException as exc:
            segs = []
            import_notice = str(exc.detail or "Video chưa có phụ đề tự động; vẫn có thể phát trực tiếp.")

        if not segs and not existing and not oembed_verified:
            raise HTTPException(status_code=400, detail=f"Không thể xác minh video ({single_vid}) hoặc video không khả dụng.")

        title = title or f"YouTube Lesson ({single_vid})"
        channel = channel or "YouTube Creator"

        last_end = int(round(segs[-1]["start_sec"] + segs[-1]["duration_sec"])) if segs else 0
        overall_cefr = estimate_cefr(" ".join(s["text"] for s in segs[:20]))
        lesson_obj = {
            "id": (existing or {}).get("id") or 0,
            "video_id": single_vid,
            "title": title,
            "channel_name": channel,
            "thumbnail_url": thumb,
            "tags": tag,
            "cefr": overall_cefr if segs else "B1",
            "duration_sec": last_end,
            "has_transcript": 1 if segs else 0,
            "sentence_count": len(segs),
            "last_sentence_idx": 0,
            "best_dictation_score": 0,
            "best_shadowing_score": 0,
            "sentences": segs,
            "segments": segs,
            "transcript_unavailable": not bool(segs),
            "notice_vi": import_notice,
        }
        if segs:
            _put_yt_ram_cache(single_vid, lesson_obj)
        await cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'video_custom', ?, 0, 0, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET meta_json = excluded.meta_json, updated_at = excluded.updated_at
            """,
            (
                uid,
                single_vid,
                json.dumps({"video_id": single_vid, "title": title, "channel_name": channel, "thumbnail_url": thumb, "tags": tag, "cefr": overall_cefr}, ensure_ascii=False),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        return {"lesson": lesson_obj, "video": lesson_obj, "segments": segs, "imported_count": 1, "created": True, "video_id": single_vid}

    # Bulk Playlist or @Channel import via yt-dlp in threadpool (disabled by default for YouTube ToS compliance)
    if not ALLOW_YTDLP_SCRAPING:
        raise HTTPException(
            status_code=403,
            detail="Tính năng quét playlist/kênh YouTube ngoài API chính thức đang tắt để tuân thủ Điều khoản dịch vụ YouTube. Vui lòng dán liên kết từng video YouTube đơn lẻ.",
        )
    target_url = f"https://www.youtube.com/{raw_url}/videos" if raw_url.startswith("@") else raw_url

    def _extract_playlist() -> list[dict[str, Any]]:
        ydl_opts = {
            "extract_flat": "in_playlist",
            "playlistend": 60,
            "quiet": True,
            "no_warnings": True,
            "ignoreerrors": True,
            "socket_timeout": 12,
        }
        out: list[dict[str, Any]] = []
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target_url, download=False)
            if not info:
                return []
            entries = info.get("entries") or ([info] if info.get("id") else [])
            ch_fallback = info.get("channel") or info.get("uploader") or "YouTube Channel"
            for e in entries:
                if not isinstance(e, dict):
                    continue
                vid = e.get("id")
                if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(vid)):
                    continue
                title = (e.get("title") or f"Video {vid}").strip()
                if title in ("[Private video]", "[Deleted video]"):
                    continue
                out.append(
                    {
                        "video_id": vid,
                        "title": title,
                        "channel_name": e.get("channel") or ch_fallback,
                        "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        "tags": tag,
                        "duration_sec": int(e.get("duration") or 0),
                    }
                )
        return out

    imported_items = await asyncio.to_thread(_extract_playlist)
    if not imported_items:
        raise HTTPException(status_code=400, detail="Không tìm thấy video hợp lệ trong link vừa nhập.")

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute_batch(
        [
            (
                """
                INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
                VALUES (?, 'video_custom', ?, 0, 0, ?, ?)
                ON CONFLICT(user_id, kind, item_key) DO UPDATE SET meta_json = excluded.meta_json, updated_at = excluded.updated_at
                """,
                [uid, it["video_id"], json.dumps(it, ensure_ascii=False), now_s],
            )
            for it in imported_items[:40]
        ]
    )
    return {"ok": True, "imported_count": len(imported_items), "count": len(imported_items), "items": imported_items[:12]}


@app.post("/api/youtube/auto-sub/{vid}")
async def auto_generate_youtube_subtitles(vid: str) -> dict[str, Any]:
    s = str(vid).strip()

    def _find(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if s.isdigit():
            r = conn.execute("SELECT video_id, title FROM videos WHERE id = ?", (int(s),)).fetchone()
            if r:
                return dict(r)
        r = conn.execute("SELECT video_id, title FROM videos WHERE video_id = ?", (s,)).fetchone()
        return dict(r) if r else None

    vrow = await run_ro_db(_find)
    yt_id = vrow["video_id"] if vrow else (extract_youtube_id(s) or s)
    title_hint = (vrow or {}).get("title") or ""
    segs = await auto_subtitle_ai.auto_extract_or_transcribe(yt_id, title_hint=title_hint)
    return {"ok": bool(segs), "video_id": yt_id, "sentences": segs, "segments": segs}


@app.post("/api/youtube/lesson/{vid}/score")
@app.post("/api/youtube/lessons/{vid}/score")
async def save_youtube_score(vid: str, payload: YoutubeScorePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    s = str(vid).strip()

    def _find(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if s.isdigit():
            r = conn.execute("SELECT * FROM videos WHERE id = ?", (int(s),)).fetchone()
            if r:
                return dict(r)
        r = conn.execute("SELECT * FROM videos WHERE video_id = ?", (s,)).fetchone()
        return dict(r) if r else None

    vrow = await run_ro_db(_find)
    yt_id = vrow["video_id"] if vrow else (extract_youtube_id(s) or s)

    existing = await cloud_db.query_one(
        "SELECT best_score, meta_json FROM user_progress WHERE user_id = ? AND kind = 'video' AND item_key = ?",
        (uid, yt_id),
    )
    meta: dict[str, Any] = {}
    if existing:
        try:
            meta = json.loads(existing.get("meta_json") or "{}")
        except Exception:
            meta = {}

    if payload.mode == "shadowing":
        meta["best_shadowing_score"] = max(float(meta.get("best_shadowing_score") or 0), float(payload.score))
    else:
        meta["best_dictation_score"] = max(float(meta.get("best_dictation_score") or 0), float(payload.score))
    meta["last_sentence_idx"] = payload.last_sentence_idx
    best_overall = max(float(meta.get("best_dictation_score") or 0), float(meta.get("best_shadowing_score") or 0))

    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'video', ?, 1, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = MAX(user_progress.best_score, excluded.best_score),
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, yt_id, best_overall, json.dumps(meta, ensure_ascii=False), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    xp = max(10, payload.score // 4)
    profile = await cloud_db.record_study_and_xp(uid, skill=f"youtube_{payload.mode}", minutes_spent=max(1, payload.minutes_spent), xp_earned=xp)
    lesson_out = dict(vrow or {"video_id": yt_id})
    lesson_out.update(meta)
    return {"ok": True, "lesson": lesson_out, "profile": {k: v for k, v in profile.items() if k != "password_hash"}}


# ---------------------------------------------------------------------------
# Grammar A1-C2, 4-Skill Tracks & 40-Day Roadmap
# ---------------------------------------------------------------------------
@app.get("/api/grammar")
async def list_grammar(
    request: Request,
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    uid = resolve_user_id(request)
    eff_cefr = (cefr or level).strip().upper()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        where = ["1=1"]
        params: list[Any] = []
        if eff_cefr in CEFR_LEVELS:
            where.append("cefr = ? COLLATE NOCASE")
            params.append(eff_cefr)
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title_vi LIKE ? OR title_en LIKE ? OR summary_vi LIKE ? OR formula LIKE ?)")
            params.extend([like, like, like, like])
        where_sql = " AND ".join(where)
        rows = conn.execute(f"SELECT * FROM grammar_modules WHERE {where_sql} ORDER BY order_num ASC", params).fetchall()
        modules = []
        for r in rows:
            item = dict(r)
            item["examples"] = json.loads(item.pop("examples_json", "[]") or "[]")
            item["exercises"] = json.loads(item.pop("exercises_json", "[]") or "[]")
            modules.append(item)
        return modules

    modules = await run_ro_db(_q)
    prog_rows = await cloud_db.query_all("SELECT item_key, completed, best_score FROM user_progress WHERE user_id = ? AND kind = 'grammar'", (uid,))
    prog_map = {str(p["item_key"]): p for p in prog_rows}
    for m in modules:
        m["completed"] = 0
        m["best_score"] = 0
        p = prog_map.get(str(m["id"]))
        if p:
            m["completed"] = int(p.get("completed") or 0)
            m["best_score"] = int(p.get("best_score") or 0)
    return {"modules": modules, "count": len(modules)}


@app.post("/api/grammar/{module_id}/complete")
async def complete_grammar(module_id: int, payload: CompleteScorePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    exists = await run_ro_db(lambda c: c.execute("SELECT id FROM grammar_modules WHERE id = ?", (module_id,)).fetchone() is not None)
    if not exists:
        raise HTTPException(status_code=404, detail="Grammar module not found")

    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'grammar', ?, 1, ?, '{}', ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = MAX(user_progress.best_score, excluded.best_score),
            updated_at = excluded.updated_at
        """,
        (uid, str(module_id), float(payload.score), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    row = await cloud_db.query_one("SELECT best_score FROM user_progress WHERE user_id = ? AND kind = 'grammar' AND item_key = ?", (uid, str(module_id)))
    profile = await cloud_db.record_study_and_xp(uid, skill="grammar", minutes_spent=max(1, payload.minutes_spent), xp_earned=max(15, payload.score // 3))
    return {
        "ok": True,
        "id": module_id,
        "best_score": int((row or {}).get("best_score") or payload.score),
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


@app.get("/api/tracks")
async def list_skill_tracks(request: Request, skill: str = Query("", max_length=30)) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        sk = skill.strip().lower()
        if sk == "reading_listening":
            rows = conn.execute("SELECT * FROM skill_tracks WHERE skill IN ('reading', 'listening') ORDER BY skill ASC, unit_number ASC").fetchall()
        elif sk:
            rows = conn.execute("SELECT * FROM skill_tracks WHERE lower(skill) = ? ORDER BY unit_number ASC", (sk,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM skill_tracks ORDER BY skill ASC, unit_number ASC").fetchall()
        tracks = []
        for r in rows:
            d = dict(r)
            cloze = json.loads(d.get("cloze_template_json") or "{}")
            fws = json.loads(d.get("frameworks_json") or "[]")
            fillers = json.loads(d.get("fillers_json") or "[]")
            ex = json.loads(d.get("exercise_json") or "{}")
            d["cloze_template"] = cloze
            d["frameworks"] = fws
            d["fillers"] = fillers
            d["exercise"] = ex
            d["strategy_vi"] = d.get("guide_vi", "")
            d["prompt_en"] = ex.get("prompt", "") or cloze.get("prompt", "") or d.get("subtitle_vi", "")
            d["model_answer"] = ex.get("model_answer", "") or cloze.get("full_text", "")
            tracks.append(d)
        return tracks

    tracks = await run_ro_db(_q)
    prog_rows = await cloud_db.query_all("SELECT item_key, completed, best_score FROM user_progress WHERE user_id = ? AND kind = 'track'", (uid,))
    prog_map = {str(p["item_key"]): p for p in prog_rows}
    for t in tracks:
        t["completed"] = 0
        t["best_score"] = 0
        p = prog_map.get(str(t["id"]))
        if p:
            t["completed"] = int(p.get("completed") or 0)
            t["best_score"] = float(p.get("best_score") or 0)
    return {"tracks": tracks, "count": len(tracks)}


@app.post("/api/tracks/{track_id}/complete")
async def complete_skill_track(track_id: int, payload: CompleteScorePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await run_ro_db(lambda c: dict(r) if (r := c.execute("SELECT id, skill FROM skill_tracks WHERE id = ?", (track_id,)).fetchone()) else None)
    if not row:
        raise HTTPException(status_code=404, detail="Skill track not found")

    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'track', ?, 1, ?, '{}', ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = MAX(user_progress.best_score, excluded.best_score),
            updated_at = excluded.updated_at
        """,
        (uid, str(track_id), float(payload.score), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    prog = await cloud_db.query_one("SELECT best_score FROM user_progress WHERE user_id = ? AND kind = 'track' AND item_key = ?", (uid, str(track_id)))
    profile = await cloud_db.record_study_and_xp(uid, skill=f"track_{row['skill']}", minutes_spent=max(1, payload.minutes_spent), xp_earned=max(20, payload.score // 3))
    return {
        "ok": True,
        "id": track_id,
        "best_score": float((prog or {}).get("best_score") or payload.score),
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


async def _assemble_user_roadmap_response(uid: str) -> dict[str, Any]:
    base_days = await run_ro_db(
        lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()]
    )
    profile = await cloud_db.ensure_user(uid)
    plan = await personalized_roadmap.get_or_build_user_plan(cloud_db, uid, profile, base_days)
    latest_placement = await personalized_roadmap.get_latest_placement(cloud_db, uid)
    prog_rows = await cloud_db.query_all(
        "SELECT item_key, completed, updated_at FROM user_progress WHERE user_id = ? AND kind = 'roadmap'",
        (uid,),
    )
    prog_map = {str(p["item_key"]): p for p in prog_rows}
    days: list[dict[str, Any]] = []
    for d in plan.get("days", base_days):
        item = dict(d)
        p = prog_map.get(str(item["day_number"]))
        item["completed"] = int(p.get("completed") or 0) if p else 0
        item["best_score"] = float(item["completed"] * 100)
        item["completed_at"] = p.get("updated_at") if p and item["completed"] else None
        days.append(item)
    return {
        "roadmap": days,
        "count": len(days),
        "completed": sum(1 for d in days if d["completed"]),
        "personalized_config": plan.get("config"),
        "phases": plan.get("phases") or (plan.get("config") or {}).get("phases") or [],
        "latest_placement": latest_placement,
    }


@app.get("/api/roadmap")
async def get_roadmap(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    return await _assemble_user_roadmap_response(uid)


@app.get("/api/roadmap/personalized")
async def get_personalized_roadmap(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    return await _assemble_user_roadmap_response(uid)


@app.post("/api/roadmap/personalized")
async def update_personalized_roadmap(payload: PersonalizedRoadmapPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    profile = await cloud_db.ensure_user(uid)
    raw_cefr = str(payload.cefr_level or profile.get("cefr_level") or "").strip()
    next_cefr = personalized_roadmap.normalize_cefr(raw_cefr) if raw_cefr else ""
    next_goal = personalized_roadmap.normalize_goal(payload.target_exam or profile.get("target_exam") or "IELTS")
    if next_cefr:
        await cloud_db.execute(
            "UPDATE users SET cefr_level = ?, target_exam = ? WHERE id = ?",
            (next_cefr, next_goal, uid),
        )
    else:
        await cloud_db.execute(
            "UPDATE users SET target_exam = ? WHERE id = ?",
            (next_goal, uid),
        )
    updated_profile = await cloud_db.ensure_user(uid)
    base_days = await run_ro_db(
        lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()]
    )
    await personalized_roadmap.save_user_plan_config(
        cloud_db,
        uid,
        updated_profile,
        {
            "cefr_level": next_cefr,
            "target_exam": next_goal,
            "daily_minutes": payload.daily_minutes,
            "plan_days": payload.plan_days,
            "weakest_skill": payload.weakest_skill or "listening",
            "age_group": payload.age_group,
        },
        base_days=base_days,
    )
    res = await _assemble_user_roadmap_response(uid)
    res["ok"] = True
    res["profile"] = {k: v for k, v in updated_profile.items() if k != "password_hash"}
    return res


@app.post("/api/roadmap/{day_number}/toggle")
async def toggle_roadmap_day(day_number: int, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    day_row = await run_ro_db(
        lambda c: dict(r) if (r := c.execute("SELECT * FROM roadmap_days WHERE day_number = ?", (day_number,)).fetchone()) else None
    )
    if not day_row:
        if 1 <= day_number <= 180:
            day_row = {"day_number": day_number, "focus_skill": "general", "title_vi": f"Ngày {day_number}"}
        else:
            raise HTTPException(status_code=404, detail="Roadmap day not found")

    prev = await cloud_db.query_one("SELECT completed FROM user_progress WHERE user_id = ? AND kind = 'roadmap' AND item_key = ?", (uid, str(day_number)))
    new_state = 0 if (prev and int(prev.get("completed") or 0) == 1) else 1
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'roadmap', ?, ?, ?, '{}', ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET completed = excluded.completed, updated_at = excluded.updated_at
        """,
        (uid, str(day_number), new_state, float(new_state * 100), now_s),
    )
    profile = await cloud_db.record_study_and_xp(uid, skill=str(day_row.get("focus_skill") or "general"), minutes_spent=15 if new_state else 0, xp_earned=25 if new_state else 0)
    day_row["completed"] = new_state
    day_row["completed_at"] = now_s if new_state else None
    return {"day": day_row, "profile": {k: v for k, v in profile.items() if k != "password_hash"}}


@app.post("/api/study/log")
async def log_study(payload: StudyLogPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    profile = await cloud_db.record_study_and_xp(
        uid, skill=payload.skill, minutes_spent=payload.minutes_spent, cards_reviewed=payload.cards_reviewed, xp_earned=payload.xp_earned
    )
    return {"ok": True, "profile": {k: v for k, v in profile.items() if k != "password_hash"}}


# ---------------------------------------------------------------------------
# US-UK Music & Bilingual Karaoke Lyrics Studio
# ---------------------------------------------------------------------------
def _extract_yt_id_music(raw: str) -> str:
    txt = (raw or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", txt):
        return txt
    m = re.search(r"(?:v=|youtu\.be/|/embed/|/shorts/)([A-Za-z0-9_-]{11})", txt)
    return m.group(1) if m else ""


_MUSIC_TRACKS_CACHE_LOCK = threading.Lock()
_MUSIC_TRACKS_CACHE: dict[str, Any] = {"sig": None, "tracks": []}


def _get_cached_music_tracks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    try:
        st = DB_PATH.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = (0, 0)
    with _MUSIC_TRACKS_CACHE_LOCK:
        if _MUSIC_TRACKS_CACHE["sig"] == sig and _MUSIC_TRACKS_CACHE["tracks"]:
            return _MUSIC_TRACKS_CACHE["tracks"]

    has_tbl = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='music_tracks'"
    ).fetchone()
    if not has_tbl:
        return []
    rows = conn.execute(
        """
        SELECT id, slug, title, artist, genre, cefr, youtube_id, duration_sec, lyrics_json
        FROM music_tracks
        ORDER BY id ASC
        """
    ).fetchall()
    try:
        from backend.music_timing_routes import classify_music_timing
    except ImportError:  # pragma: no cover
        from music_timing_routes import classify_music_timing  # type: ignore

    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        try:
            raw_lyr = json.loads(d.pop("lyrics_json", "[]") or "[]")
            if isinstance(raw_lyr, dict):
                lyr = raw_lyr.get("lines") or []
                rev_state = str(raw_lyr.get("review_state") or "auto_normalized_needs_review")
                t_src = str(raw_lyr.get("timing_source") or "lrc_imported_end_normalized")
                lic_type = str(raw_lyr.get("license_type") or ("public_domain" if rev_state == "verified_pd_original" else "reference_excerpt_unverified"))
            else:
                lyr = raw_lyr if isinstance(raw_lyr, list) else []
                rev_state = "auto_normalized_needs_review"
                t_src = "lrc_imported_end_normalized"
                lic_type = "reference_excerpt_unverified"
            if not isinstance(lyr, list):
                lyr = []
        except Exception:
            lyr = []
            rev_state = "auto_normalized_needs_review"
            t_src = "lrc_imported_end_normalized"
            lic_type = "reference_excerpt_unverified"
        meta_cls = classify_music_timing(
            lyr,
            dur_sec=int(d.get("duration_sec") or 0),
            review_state=rev_state,
            timing_source=t_src,
            license_type=lic_type,
        )
        d["line_count"] = meta_cls["line_count"]
        d["timing_status"] = meta_cls["timing_status"]
        d["coverage_ratio"] = meta_cls["coverage_ratio"]
        d["review_state"] = rev_state
        d["timing_source"] = t_src
        d["license_type"] = lic_type
        d["local_audio_url"] = str(raw_lyr.get("local_audio_url") or "") if isinstance(raw_lyr, dict) else ""
        d["preview_en"] = lyr[0].get("en", "") if lyr and isinstance(lyr[0], dict) else ""
        out.append(d)

    with _MUSIC_TRACKS_CACHE_LOCK:
        _MUSIC_TRACKS_CACHE["sig"] = sig
        _MUSIC_TRACKS_CACHE["tracks"] = out
    return out


@app.get("/api/music/tracks")
async def list_music_tracks(
    genre: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    eff_cefr = (cefr or level).strip().upper()
    req_genre = genre.strip().lower()
    q_low = q.strip().lower()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        all_tracks = _get_cached_music_tracks(conn)
        out: list[dict[str, Any]] = []
        for d in all_tracks:
            if req_genre and req_genre != "all" and str(d.get("genre") or "").lower() != req_genre:
                continue
            if eff_cefr in CEFR_LEVELS and str(d.get("cefr") or "").upper() != eff_cefr:
                continue
            if q_low and q_low not in f"{d.get('title','')} {d.get('artist','')} {d.get('genre','')}".lower():
                continue
            out.append(d)
        return out

    tracks = await run_ro_db(_q)
    return {"tracks": tracks, "count": len(tracks)}


@app.get("/api/music/tracks/{track_id}")
async def get_music_track_detail(track_id: int) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM music_tracks WHERE id = ?", (track_id,)).fetchone()
        if not row:
            return None
        try:
            from backend.music_timing_routes import _format_track_timing
        except ImportError:  # pragma: no cover
            from music_timing_routes import _format_track_timing  # type: ignore
        formatted = _format_track_timing(row)
        d = dict(formatted)
        d["lyrics"] = d.pop("lines", [])
        return d

    track = await run_ro_db(_q)
    if not track:
        raise HTTPException(status_code=404, detail="Song track not found")
    return {"track": track}


@app.post("/api/music/import")
async def import_custom_music_track(payload: dict[str, Any]) -> dict[str, Any]:
    raw_url = str(payload.get("url") or payload.get("youtube_url") or "").strip()
    custom_lyrics = str(payload.get("lyrics_text") or "").strip()
    subtitle_filename = str(payload.get("subtitle_filename") or payload.get("filename") or "lyrics.txt").strip()
    yt_id = _extract_yt_id_music(raw_url)
    if not yt_id:
        raise HTTPException(status_code=400, detail="Link YouTube không hợp lệ. Vui lòng dán link youtu.be hoặc youtube.com/watch?v=...")

    title = f"YouTube Video ({yt_id})"
    artist = "YouTube Creator"
    duration_sec = 0
    lines: list[dict[str, Any]] = []
    transcript_status = "UNAVAILABLE_PLAY_ONLY"
    timing_status = "UNAVAILABLE_PLAY_ONLY"
    has_word_timestamps = False
    notice_vi = ""

    if custom_lyrics:
        if _zopaspeech_engine is not None:
            parsed = _zopaspeech_engine.parse_subtitle_payload(custom_lyrics, subtitle_filename)
            if parsed.status == "INVALID_PLACEHOLDER":
                raise HTTPException(status_code=422, detail="Từ chối phụ đề giả hoặc placeholder.")
            transcript_status = parsed.status
            has_word_timestamps = parsed.has_word_timestamps
            duration_sec = int(round(parsed.total_duration_sec))
            notice_vi = parsed.notice
            for seg in parsed.segments:
                lines.append({
                    "start": seg.get("start_sec"),
                    "duration": seg.get("duration_sec"),
                    "en": seg["text"],
                    "vi": seg.get("vi") or "",
                    "key_phrase": "",
                    "words": seg.get("words"),
                })
            timing_status = "PARTIAL" if parsed.has_timestamps else "UNTIMED_TEXT"
        else:
            raw_split = [ln.strip() for ln in custom_lyrics.splitlines() if ln.strip()]
            for ln in raw_split:
                lines.append({"start": None, "duration": None, "en": ln, "vi": "", "key_phrase": ""})
            transcript_status = "UNTIMED_TEXT" if lines else "EMPTY"
            timing_status = "UNTIMED_TEXT"
    elif _zopaspeech_engine is not None:
        extracted = await asyncio.to_thread(_zopaspeech_engine.run_truthful_youtube_extraction_sync, yt_id)
        title = extracted.get("title") or title
        artist = extracted.get("channel_name") or artist
        duration_sec = int(extracted.get("duration_sec") or 0)
        transcript_status = extracted.get("transcript_status") or "UNAVAILABLE_PLAY_ONLY"
        has_word_timestamps = bool(extracted.get("has_word_timestamps"))
        notice_vi = extracted.get("notice_vi") or ""
        for seg in extracted.get("segments") or []:
            lines.append({
                "start": seg.get("start_sec"),
                "duration": seg.get("duration_sec"),
                "en": seg["text"],
                "vi": "",
                "key_phrase": "",
                "words": seg.get("words"),
            })
        timing_status = "PARTIAL" if (lines and transcript_status == "READY") else transcript_status

    if lines and all(it.get("start") is not None for it in lines) and not notice_vi:
        # Enrich Vietnamese translations via Groq when key exists (never invents missing English lyrics)
        try:
            sample_en = "\n".join(f"{i+1}. {it['en']}" for i, it in enumerate(lines[:18]))
            sys_p = "Translate numbered English lyrics or speech lines concisely into natural Vietnamese and extract 1 key phrase per line. Return JSON {items:[{idx, vi, key_phrase}]}."
            raw_ai = await ai_engine._call_groq_json(sys_p, sample_en, json_mode=True, max_tokens=900)
            parsed = ai_engine._extract_json_block(raw_ai) or {}
            for row in parsed.get("items") or []:
                i = int(row.get("idx", 0)) - 1
                if 0 <= i < len(lines):
                    lines[i]["vi"] = str(row.get("vi") or "").strip()
                    lines[i]["key_phrase"] = str(row.get("key_phrase") or "").strip()
        except Exception:
            pass

    return {
        "ok": True,
        "transcript_status": transcript_status,
        "timing_status": timing_status,
        "has_word_timestamps": has_word_timestamps,
        "notice_vi": notice_vi,
        "track": {
            "id": -int(time.time()),
            "slug": f"custom-{yt_id}",
            "title": title,
            "artist": artist,
            "genre": "Custom Import",
            "cefr": "B1",
            "youtube_id": yt_id,
            "duration_sec": duration_sec,
            "transcript_status": transcript_status,
            "timing_status": timing_status,
            "has_word_timestamps": has_word_timestamps,
            "notice_vi": notice_vi,
            "lyrics": lines,
        },
    }


@app.get("/api/music/meta")
async def get_music_meta(
    yt_id: str = Query("", max_length=20),
    title: str = Query("", max_length=120),
    artist: str = Query("", max_length=80),
) -> dict[str, Any]:
    meta = await music_stream.resolve_artwork_and_audio(yt_id=yt_id.strip(), title=title.strip(), artist=artist.strip())
    return {
        "ok": True,
        "artwork": meta.get("artwork") or "",
        "has_audio": bool(meta.get("audio_url")),
        "source": meta.get("source") or "",
    }


@app.get("/api/music/audio-stream")
async def stream_music_audio(
    request: Request,
    yt_id: str = Query("", max_length=20),
    title: str = Query("", max_length=120),
    artist: str = Query("", max_length=80),
):
    meta = await music_stream.resolve_artwork_and_audio(yt_id=yt_id.strip(), title=title.strip(), artist=artist.strip())
    audio_url = meta.get("audio_url") or ""
    if not audio_url:
        raise HTTPException(status_code=404, detail="Không tìm thấy luồng âm thanh thay thế cho bài hát này.")

    fwd_headers = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"}
    if request.headers.get("range"):
        fwd_headers["Range"] = request.headers["range"]

    client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
    try:
        upstream = await client.send(client.build_request("GET", audio_url, headers=fwd_headers), stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        raise HTTPException(status_code=502, detail="Nguồn âm thanh chưa phản hồi.") from exc

    media_type = upstream.headers.get("content-type", "application/octet-stream").split(";", 1)[0].lower()
    if upstream.status_code not in (200, 206) or not (
        media_type.startswith(("audio/", "video/")) or media_type == "application/octet-stream"
    ):
        await upstream.aclose()
        await client.aclose()
        if upstream.status_code == 416:
            headers = {"Content-Range": upstream.headers["content-range"]} if "content-range" in upstream.headers else {}
            raise HTTPException(status_code=416, detail="Khoảng phát không hợp lệ.", headers=headers)
        raise HTTPException(status_code=502, detail="Nguồn nhạc không cung cấp luồng âm thanh.")

    async def _iter_bytes():
        try:
            async for chunk in upstream.aiter_raw(chunk_size=32768):
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    headers = {k: upstream.headers[k] for k in ("content-range", "content-length", "accept-ranges", "content-encoding") if k in upstream.headers}
    headers.update({"Cache-Control": "public, max-age=600", "Access-Control-Allow-Origin": "*", "X-Music-Source": meta.get("source") or "direct"})
    return StreamingResponse(_iter_bytes(), status_code=upstream.status_code, media_type=media_type, headers=headers)


# ---------------------------------------------------------------------------
# IELTS / TOEIC / APTIS / SCHOOL Exams & Weak-Topic Drills
# ---------------------------------------------------------------------------
def _ro_has_schema(conn: sqlite3.Connection, schema_name: str) -> bool:
    return bool(conn.execute("SELECT 1 FROM pragma_database_list WHERE name = ?", (schema_name,)).fetchone())


def _available_exam_sql(conn: sqlite3.Connection) -> str:
    ultra_clause = ""
    if _ro_has_schema(conn, "ultrabank"):
        ultra_clause = " OR EXISTS (SELECT 1 FROM ultrabank.exam_sets u WHERE u.slug=exam_sets.slug AND u.content_json=exam_sets.content_json AND u.questions_json=exam_sets.questions_json)"
    legacy_excl = "exam_sets.id NOT IN (178,179,180,181,216,217,218,219,220,367,368,369,370,376,377,378,379) AND "
    quarantine_json = (
        "COALESCE(json_extract(exam_sets.content_json, '$.quarantined_v52'), 0) <> 1 "
        "AND COALESCE(json_extract(exam_sets.content_json, '$.quarantined'), 0) <> 1 "
        "AND COALESCE(json_extract(exam_sets.content_json, '$.incomplete_needs_stimulus'), 0) <> 1 AND "
    )
    rev_state_clause = "COALESCE(exam_sets.review_state, 'verified') = 'verified' AND " if "review_state" in _ro_columns(conn, "exam_sets") else ""
    release = (
        legacy_excl
        + quarantine_json
        + rev_state_clause
        + "(upper(exam_type) <> 'APTIS' OR EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.slug=exam_sets.slug AND p.content_json=exam_sets.content_json AND p.questions_json=exam_sets.questions_json)"
        + ultra_clause
        + ")"
    )
    if _ro_table_exists(conn, "v05_quarantine"):
        release += (
            " AND NOT EXISTS (SELECT 1 FROM v05_quarantine q WHERE q.source_table='exam_sets' "
            "AND q.record_id=CAST(exam_sets.id AS TEXT))"
        )
    if _ro_table_exists(conn, "content_quarantine"):
        release += (
            " AND NOT EXISTS (SELECT 1 FROM content_quarantine cq WHERE cq.source_table='exam_sets' "
            "AND cq.record_id=CAST(exam_sets.id AS TEXT))"
        )
    return release


def _exam_has_audio(cj: dict[str, Any], qj: list[Any], skill: str) -> bool:
    if any(cj.get(k) for k in ("audio", "audio_url", "recordings", "segments", "transcript", "audio_script")):
        return True
    if any(isinstance(q, dict) and (q.get("audio") or q.get("audio_url")) for q in qj):
        return True
    return False


def _exam_has_image(cj: dict[str, Any], qj: list[Any]) -> bool:
    if any(cj.get(k) for k in ("visual_html", "chart_spec", "chart", "photos", "image", "diagram")):
        return True
    for q in qj:
        if not isinstance(q, dict):
            continue
        if any(q.get(k) for k in ("photos", "image", "image_url", "chart_spec", "panels", "steps")):
            return True
    return False


def _exam_question_types(cj: dict[str, Any], qj: list[Any]) -> set[str]:
    types: set[str] = set()
    if cj.get("renderer"):
        types.add(str(cj["renderer"]).strip().lower())
    for q in qj:
        if not isinstance(q, dict):
            continue
        for k in ("item_type", "question_type", "type"):
            v = str(q.get(k) or "").strip().lower()
            if v:
                types.add(v)
    return types


_EXAM_CATALOG_LOCK = threading.Lock()
_EXAM_CATALOG_CACHE: dict[str, Any] = {
    "sig": None,
    "sig_checked_at": 0.0,
    "epoch": 0,
    "items": [],
    "by_id": {},
}
_EXAM_DETAIL_LOCK = threading.Lock()
_EXAM_DETAIL_CACHE: OrderedDict[tuple[int, tuple[Any, ...]], dict[str, Any]] = OrderedDict()
_MAX_EXAM_DETAIL_CACHE = 64

_STORIES_CATALOG_LOCK = threading.Lock()
_STORIES_CATALOG_CACHE: dict[str, Any] = {
    "sig": None,
    "sig_checked_at": 0.0,
    "verified": [],
    "legacy": [],
}
_STORY_DETAIL_LOCK = threading.Lock()
_STORY_DETAIL_CACHE: OrderedDict[tuple[int, tuple[Any, ...]], dict[str, Any]] = OrderedDict()
_MAX_STORY_DETAIL_CACHE = 48
_CATALOG_SIG_TTL_S = 30.0


def invalidate_exam_catalog_cache() -> None:
    with _EXAM_CATALOG_LOCK:
        _EXAM_CATALOG_CACHE["epoch"] = int(_EXAM_CATALOG_CACHE.get("epoch") or 0) + 1
        _EXAM_CATALOG_CACHE["sig"] = None
        _EXAM_CATALOG_CACHE["sig_checked_at"] = 0.0
        _EXAM_CATALOG_CACHE["items"] = []
        _EXAM_CATALOG_CACHE["by_id"] = {}
    with _EXAM_DETAIL_LOCK:
        _EXAM_DETAIL_CACHE.clear()


def _exam_db_files_sig() -> tuple[Any, ...]:
    now = time.monotonic()
    cached_sig = _EXAM_CATALOG_CACHE.get("sig")
    if cached_sig is not None and (now - float(_EXAM_CATALOG_CACHE.get("sig_checked_at") or 0.0)) < _CATALOG_SIG_TTL_S:
        return cached_sig
    sig_parts: list[Any] = [int(_EXAM_CATALOG_CACHE.get("epoch") or 0)]
    for fname in ("omni_english.db", "aptis_practice.sqlite", "ultra_exam_bank.sqlite"):
        p = PROJECT_ROOT / "data" / fname
        try:
            st = p.stat()
            sig_parts.append((fname, st.st_mtime_ns, st.st_size))
        except OSError:
            sig_parts.append((fname, 0, 0))
    sig_tuple = tuple(sig_parts)
    _EXAM_CATALOG_CACHE["sig_checked_at"] = now
    return sig_tuple


def _get_exam_catalog_index_cached() -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], dict[int, dict[str, Any]]] | None:
    sig = _exam_db_files_sig()
    with _EXAM_CATALOG_LOCK:
        if _EXAM_CATALOG_CACHE["sig"] == sig and _EXAM_CATALOG_CACHE["items"]:
            return _EXAM_CATALOG_CACHE["items"], _EXAM_CATALOG_CACHE["by_id"]
    return None


def _summarize_exam_row(r: sqlite3.Row) -> tuple[dict[str, Any], dict[str, Any]]:
    d = dict(r)
    try:
        cj = json.loads(d.pop("content_json", "{}") or "{}")
    except Exception:
        cj = {}
    try:
        qj = json.loads(d.pop("questions_json", "[]") or "[]")
    except Exception:
        qj = []
    qj_list = qj if isinstance(qj, list) else []
    item_variant = str(cj.get("variant") or cj.get("exam_variant") or "").strip().lower()
    item_part = str(cj.get("part") or d.get("skill") or "")
    item_part_code = str(cj.get("part_code") or "")
    item_target = str(cj.get("target_level") or cj.get("target_band") or cj.get("target_score") or d.get("difficulty_label") or "").strip().lower()
    item_grade = str(cj.get("grade") or "").strip().lower()
    item_curr = str(cj.get("curriculum") or cj.get("edition") or "").strip().lower()
    item_sem = str(cj.get("semester") or "").strip().lower()
    item_unit = str(cj.get("unit") or "").strip().lower()
    item_topic = str(cj.get("topic") or "").strip().lower()
    item_diff = str(cj.get("difficulty") or d.get("difficulty_label") or "").strip().lower()
    item_has_audio = _exam_has_audio(cj, qj_list, str(d.get("skill") or ""))
    item_has_image = _exam_has_image(cj, qj_list)
    item_qtypes = _exam_question_types(cj, qj_list)
    item_tier = exam_publishing_gate.classify_completeness_tier(
        str(d.get("exam_type") or ""),
        str(d.get("skill") or ""),
        str(d.get("title") or ""),
        cj,
        qj_list,
        variant=item_variant,
    )
    computed_q_count = (
        sum(len(q["jumbled_sentences"]) if isinstance(q, dict) and q.get("item_type") == "reorder" and isinstance(q.get("jumbled_sentences"), list) else 1 for q in qj_list)
        if cj.get("renderer") == "aptis_reading_parts"
        else len(qj_list)
    )
    task_count = int(cj.get("task_count") or len(qj_list) or computed_q_count)
    item_taxonomy = exam_publishing_gate.classify_exam_taxonomy(
        str(d.get("exam_type") or ""),
        str(d.get("skill") or ""),
        str(d.get("title") or ""),
        cj,
        qj_list,
        variant=item_variant,
        completeness_tier=item_tier,
    )
    qj_str = json.dumps(qj_list, ensure_ascii=False)
    raw_title = str(d.get("title") or "")
    raw_sub = str(d.get("subtitle_vi") or "")
    raw_slug = str(d.get("slug") or "")
    raw_diff_lbl = str(d.get("difficulty_label") or "")

    summary = {
        "id": int(d["id"]),
        "slug": raw_slug,
        "exam_type": d.get("exam_type") or "",
        "skill": d.get("skill") or "",
        "title": exam_publishing_gate.sanitize_exam_text(video_exam_normalizer.sanitize_learner_text(raw_title)),
        "subtitle_vi": exam_publishing_gate.sanitize_exam_text(video_exam_normalizer.sanitize_learner_text(raw_sub)),
        "duration_mins": int(d.get("duration_mins") or 0),
        "difficulty_label": raw_diff_lbl,
        "cefr": str(d.get("cefr") or ""),
        "volume": cj.get("volume") or "",
        "exam_variant": item_variant,
        "variant": item_variant if item_variant in ("academic", "general-training") else (item_variant or None),
        "part": item_part,
        "part_code": item_part_code,
        "renderer": cj.get("renderer"),
        "completeness_tier": item_tier,
        "exam_taxonomy": item_taxonomy,
        "taxonomy_label_vi": exam_publishing_gate.TAXONOMY_LABELS_VI.get(item_taxonomy, ""),
        "publishing_gate_status": "verified",
        "has_audio": item_has_audio,
        "has_image": item_has_image,
        "official_q_count": computed_q_count,
        "question_count": computed_q_count,
        "task_count": task_count,
        "audio_provenance": cj.get("audio_provenance") or "",
        "has_cc0_photo": (
            "CC0" in str(cj.get("source_provenance") or "")
            or "/assets/v05/photos/" in qj_str
            or "/assets/master-practice/" in qj_str
            or "/assets/v43-photos/" in qj_str
        ),
        "source_provenance": cj.get("source_provenance") or cj.get("source") or "Bài luyện tập trên Zopalish",
    }
    meta = {
        "variant": item_variant,
        "part": item_part.lower(),
        "part_code": item_part_code.lower(),
        "q_parts": {
            p
            for qq in qj_list
            if isinstance(qq, dict)
            for p in (str(qq.get("part", "")).lower(), str(qq.get("number", "")).lower())
            if p
        },
        "qtypes": item_qtypes,
        "target": item_target,
        "grade": item_grade,
        "curr": item_curr,
        "sem": item_sem,
        "unit": item_unit,
        "topic": item_topic,
        "q_topics": " ".join(str(qq.get("topic_tag") or "") for qq in qj_list if isinstance(qq, dict)).lower(),
        "diff": item_diff,
        "tier": item_tier,
        "has_audio": item_has_audio,
        "has_image": item_has_image,
        "search_blob": f"{raw_title}\n{raw_sub}\n{raw_diff_lbl}\n{raw_slug}".lower(),
    }
    return summary, meta


def _get_exam_catalog_index(conn: sqlite3.Connection) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], dict[int, dict[str, Any]]]:
    sig = _exam_db_files_sig()
    with _EXAM_CATALOG_LOCK:
        if _EXAM_CATALOG_CACHE["sig"] == sig and _EXAM_CATALOG_CACHE["items"]:
            return _EXAM_CATALOG_CACHE["items"], _EXAM_CATALOG_CACHE["by_id"]

    rows = conn.execute(
        f"""
        SELECT id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label,
               COALESCE(cefr, '') AS cefr, content_json, questions_json
        FROM exam_sets
        WHERE {_available_exam_sql(conn)}
        ORDER BY id
        """
    ).fetchall()
    items: list[tuple[dict[str, Any], dict[str, Any]]] = []
    by_id: dict[int, dict[str, Any]] = {}
    for r in rows:
        summary, meta = _summarize_exam_row(r)
        items.append((summary, meta))
        by_id[int(summary["id"])] = summary

    with _EXAM_CATALOG_LOCK:
        _EXAM_CATALOG_CACHE["sig"] = sig
        _EXAM_CATALOG_CACHE["items"] = items
        _EXAM_CATALOG_CACHE["by_id"] = by_id
    return items, by_id


@app.get("/api/exams")
async def list_exams(
    request: Request,
    exam_type: str = Query("", max_length=24),
    exam_variant: str = Query("", max_length=40),
    variant: str = Query("", max_length=40),
    skill: str = Query("", max_length=30),
    part: str = Query("", max_length=40),
    question_type: str = Query("", max_length=40),
    cefr: str = Query("", max_length=16),
    level: str = Query("", max_length=16),
    target_level: str = Query("", max_length=40),
    grade: str = Query("", max_length=20),
    curriculum: str = Query("", max_length=40),
    semester: str = Query("", max_length=20),
    unit: str = Query("", max_length=30),
    topic: str = Query("", max_length=60),
    difficulty: str = Query("", max_length=40),
    completeness_tier: str = Query("", max_length=32),
    has_audio: str = Query("", max_length=10),
    has_image: str = Query("", max_length=10),
    status: str = Query("", max_length=24),
    q: str = Query("", max_length=80),
    max_minutes: int | None = Query(None, ge=1, le=600),
    sort: str = Query("id", pattern="^(id|duration|title)$"),
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=200),
) -> Response:
    uid = resolve_user_id(request)
    eff_cefr = (cefr or level).strip().upper()
    if eff_cefr and eff_cefr not in CEFR_LEVELS and eff_cefr not in ("UNCLASSIFIED", "ALL"):
        raise HTTPException(status_code=422, detail="Unknown CEFR filter")
    norm_variant = (exam_variant or variant).strip().lower()
    norm_part = part.strip().lower()
    norm_qtype = question_type.strip().lower()
    norm_target = target_level.strip().lower()
    norm_grade = grade.strip().lower()
    norm_curriculum = curriculum.strip().lower()
    norm_semester = semester.strip().lower()
    norm_unit = unit.strip().lower()
    norm_topic = topic.strip().lower()
    norm_diff = difficulty.strip().lower()
    norm_tier = completeness_tier.strip().lower()
    norm_audio = has_audio.strip().lower()
    norm_image = has_image.strip().lower()
    norm_status = status.strip().lower()
    q_low = q.strip().lower()
    needs_python_filter = any((
        norm_variant, norm_part, norm_qtype, norm_target, norm_grade,
        norm_curriculum, norm_semester, norm_unit, norm_topic, norm_diff, norm_tier,
        norm_audio in ("true", "false", "1", "0"),
        norm_image in ("true", "false", "1", "0"),
    ))

    def _q_in_ram(items: list[tuple[dict[str, Any], dict[str, Any]]]) -> tuple[list[dict[str, Any]], int]:
        out: list[dict[str, Any]] = []
        req_exam_type = exam_type.strip().upper()
        req_skill = skill.strip().lower()
        for summary, meta in items:
            if req_exam_type and req_exam_type != "ALL" and str(summary["exam_type"]).upper() != req_exam_type:
                continue
            if req_skill and str(summary["skill"]).lower() != req_skill:
                continue
            if eff_cefr in CEFR_LEVELS and str(summary["cefr"]).upper() != eff_cefr:
                continue
            if eff_cefr == "UNCLASSIFIED" and str(summary["cefr"]).strip() != "":
                continue
            if max_minutes is not None and int(summary["duration_mins"]) > max_minutes:
                continue
            if q_low and q_low not in meta["search_blob"]:
                continue
            if norm_variant and meta["variant"] != norm_variant:
                continue
            if norm_part and norm_part not in meta["part"] and norm_part != meta["part_code"] and norm_part not in meta["q_parts"]:
                continue
            if norm_qtype and norm_qtype not in meta["qtypes"]:
                continue
            if norm_target and norm_target not in meta["target"]:
                continue
            if norm_grade and meta["grade"] != norm_grade:
                continue
            if norm_curriculum and norm_curriculum not in meta["curr"]:
                continue
            if norm_semester and meta["sem"] != norm_semester:
                continue
            if norm_unit and norm_unit not in meta["unit"]:
                continue
            if norm_topic and norm_topic not in meta["topic"] and norm_topic not in meta["q_topics"] and norm_topic not in str(summary["title"]).lower():
                continue
            if norm_diff and norm_diff not in meta["diff"]:
                continue
            if norm_tier and meta["tier"] != norm_tier:
                continue
            if norm_audio in ("true", "1") and not meta["has_audio"]:
                continue
            if norm_audio in ("false", "0") and meta["has_audio"]:
                continue
            if norm_image in ("true", "1") and not meta["has_image"]:
                continue
            if norm_image in ("false", "0") and meta["has_image"]:
                continue
            out.append(dict(summary))

        if sort == "duration":
            out.sort(key=lambda x: (int(x["duration_mins"]), int(x["id"])))
        elif sort == "title":
            out.sort(key=lambda x: (str(x["title"]).lower(), int(x["id"])))
        return out, len(out)

    cached_idx = _get_exam_catalog_index_cached()
    if cached_idx is None:
        cached_idx = await run_ro_db(_get_exam_catalog_index, exam_catalog=True)
    exams, total = _q_in_ram(cached_idx[0])
    has_user_creds = bool(
        (request.headers.get("authorization") or "").strip()
        or request.cookies.get(AUTH_COOKIE_NAME)
        or (uid and uid != "guest" and not uid.startswith("g_"))
    )
    is_public_anon = (not has_user_creds) and (not norm_status)

    if is_public_anon:
        for e in exams:
            e["best_score"] = None
            e["attempt_count"] = 0
    else:
        attempts = await cloud_db.query_all(
            "SELECT exam_id, exam_type, score_converted FROM exam_attempts WHERE user_id = ?",
            (uid,),
        )
        best_map: dict[int, float] = {}
        cnt_map: dict[int, int] = {}
        for a in attempts:
            eid = int(a["exam_id"])
            sc = float(a.get("score_converted") or 0)
            if sc >= 0 and a["exam_type"] == "SCHOOL":
                best_map[eid] = max(best_map.get(eid, 0.0), sc)
            cnt_map[eid] = cnt_map.get(eid, 0) + 1
        for e in exams:
            eid = int(e["id"])
            e["best_score"] = best_map.get(eid)
            e["attempt_count"] = cnt_map.get(eid, 0)
        if norm_status == "attempted":
            exams = [e for e in exams if e["attempt_count"] > 0]
            total = len(exams)
        elif norm_status == "unattempted":
            exams = [e for e in exams if e["attempt_count"] == 0]
            total = len(exams)

    if page_size is not None:
        total = len(exams)
        start = (page - 1) * page_size
        exams = exams[start : start + page_size]
    has_next = bool(page_size is not None and (page * page_size) < total)
    payload_out = {"exams": exams, "total": total, "page": page, "page_size": page_size, "has_next": has_next}
    if is_public_anon:
        raw_bytes = json.dumps(payload_out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        etag = f'W/"{hashlib.sha256(raw_bytes).hexdigest()[:16]}"'
        cache_hdr = "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
        if (request.headers.get("if-none-match") or "").strip() == etag:
            return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_hdr, "Vary": "Authorization, Cookie"})
        return Response(
            content=raw_bytes,
            media_type="application/json",
            headers={"ETag": etag, "Cache-Control": cache_hdr, "Vary": "Authorization, Cookie"},
        )
    return JSONResponse(content=payload_out, headers={"Cache-Control": "private, no-store"})


class StandardExamGeneratePayload(BaseModel):
    exam_type: str = Field(default="TOEIC", max_length=24)
    skill: str = Field(default="writing", max_length=32)
    cefr: str = Field(default="B1", max_length=12)
    topic: str = Field(default="", max_length=80)
    question_count: int = Field(default=8, ge=4, le=20)


@app.get("/api/exams/discover")
async def discover_exams(
    request: Request,
    exam_type: str = Query("", max_length=24),
    skill: str = Query("", max_length=32),
    cefr: str = Query("", max_length=12),
    q: str = Query("", max_length=80),
    limit: int = Query(8, ge=1, le=24),
) -> dict[str, Any]:
    uid = resolve_user_id(request)
    weak_topics = await cloud_db.query_all(
        "SELECT tag, label_vi, miss_count FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC LIMIT 12",
        (uid,),
    )

    cached_idx = _get_exam_catalog_index_cached()
    if cached_idx is None:
        cached_idx = await run_ro_db(_get_exam_catalog_index, exam_catalog=True)
    all_rows = [
        {
            "id": s["id"],
            "slug": s["slug"],
            "exam_type": s["exam_type"],
            "skill": s["skill"],
            "title": s["title"],
            "subtitle_vi": s["subtitle_vi"],
            "part": s.get("part") or "",
            "cefr_level": s.get("cefr") or "",
            "duration_mins": s.get("duration_mins") or 30,
            "review_state": "verified",
            "completeness_tier": s.get("completeness_tier") or "",
            "question_count": s.get("question_count") or 0,
        }
        for s, _meta in cached_idx[0]
    ]
    discovered = smart_exam_discovery.discover_standard_exams(
        all_rows,
        weak_topics=weak_topics,
        exam_type=exam_type,
        skill=skill,
        cefr=cefr,
        query=q,
        limit=limit,
    )
    return {"ok": True, "recommended": discovered, "total_candidates": len(all_rows)}


@app.post("/api/exams/generate-standard")
async def generate_standard_exam_route(payload: StandardExamGeneratePayload, request: Request) -> dict[str, Any]:
    resolve_user_id(request)
    try:
        exam = await smart_exam_discovery.generate_and_register_standard_exam(
            exam_type=payload.exam_type,
            skill=payload.skill,
            cefr=payload.cefr,
            topic=payload.topic,
            question_count=payload.question_count,
            ai_router=_nemotron_router,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {
        "ok": True,
        "exam": _apply_exam_mode_filter(exam, "strict"),
        "gate": {
            "passed": True,
            "audit_status": "auto_audited_structure_passed",
            "source_provenance": "original_simulation",
        },
    }


def _apply_exam_mode_filter(item: dict[str, Any], mode: str) -> dict[str, Any]:
    out = dict(item)
    out["exam_mode"] = mode
    if mode == "strict":
        if isinstance(out.get("content"), dict):
            ct_strict = dict(out["content"])
            for secret_k in ("model_essay", "model_answer", "outline_vi", "tips_vi", "prompt_vi"):
                ct_strict.pop(secret_k, None)
            has_audio = bool(
                ct_strict.get("audio_url")
                or (isinstance(ct_strict.get("recordings"), list) and any(isinstance(rc, dict) and rc.get("url") for rc in ct_strict["recordings"]))
                or (isinstance(out.get("questions"), list) and any(isinstance(q, dict) and q.get("audio_url") for q in out["questions"]))
            )
            if has_audio:
                ct_strict.pop("transcript", None)
                ct_strict.pop("audio_script", None)
                if isinstance(ct_strict.get("recordings"), list):
                    ct_strict["recordings"] = [
                        {k: v for k, v in rc.items() if k not in ("text", "transcript")} if isinstance(rc, dict) else rc
                        for rc in ct_strict["recordings"]
                    ]
            out["content"] = ct_strict
        if isinstance(out.get("questions"), list):
            out["questions"] = [
                {
                    k: v
                    for k, v in q.items()
                    if k not in ("answer", "correct_answer", "accepted_answers", "answer_index", "explanation_vi", "prompt_vi", "transcript")
                }
                if isinstance(q, dict)
                else q
                for q in out["questions"]
            ]
    return out


@app.get("/api/exams/drill/{tag:path}")
async def get_weak_topic_drill(tag: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    target_tag = tag.strip().lower()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute("SELECT id, exam_type, skill, title, questions_json FROM exam_sets WHERE " + _available_exam_sql(conn)).fetchall()
        matched: list[dict[str, Any]] = []
        for r in rows:
            qs = json.loads(r["questions_json"] or "[]")
            for q in qs:
                q_tag = str(q.get("topic_tag", "")).strip().lower()
                if q_tag == target_tag or target_tag in q_tag:
                    q_copy = dict(q)
                    q_copy["exam_title"] = r["title"]
                    q_copy["exam_type"] = r["exam_type"]
                    q_copy["skill"] = r["skill"]
                    matched.append(q_copy)
                    if len(matched) >= 15:
                        return matched
        return matched

    matched_questions = await run_ro_db(_q, exam_catalog=True)
    topic_row = await cloud_db.query_one("SELECT * FROM weak_topics WHERE user_id = ? AND lower(tag) = ?", (uid, target_tag))
    return {
        "tag": tag,
        "label_vi": (topic_row or {}).get("label_vi") or WEAK_TOPIC_LABELS.get(tag, tag),
        "questions": matched_questions,
        "count": len(matched_questions),
    }


@app.post("/api/exams/merged")
async def build_merged_exam(payload: dict[str, Any]) -> dict[str, Any]:
    raw_ids = payload.get("exam_ids") or []
    try:
        exam_ids = [int(x) for x in raw_ids if int(x) > 0]
    except Exception:
        exam_ids = []
    # Preserve order, deduplicate
    ordered_ids: list[int] = list(dict.fromkeys(exam_ids))
    if not ordered_ids:
        raise HTTPException(status_code=400, detail="Vui lòng chọn ít nhất 1 phần thi để bắt đầu.")

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        placeholders = ",".join("?" for _ in ordered_ids)
        rows = conn.execute(
            f"SELECT * FROM exam_sets WHERE id IN ({placeholders}) AND {_available_exam_sql(conn)}",
            ordered_ids,
        ).fetchall()
        by_id = {int(r["id"]): dict(r) for r in rows}
        return [by_id[eid] for eid in ordered_ids if eid in by_id]

    parts = await run_ro_db(_q, exam_catalog=True)
    if len(parts) != len(ordered_ids):
        raise HTTPException(status_code=404, detail="Một phần đã chọn chưa sẵn sàng để luyện tập.")
    if payload.get("is_full_mock"):
        practice_order = ["aptis_core_groups", "aptis_listening_component", "aptis_reading_parts",
                          "aptis_recorded_speaking", "aptis_writing_fields"]
        renderers = [json.loads(p["content_json"]).get("renderer") for p in parts]
        if any(p["exam_type"] != "APTIS" for p in parts) or renderers != practice_order:
            raise HTTPException(status_code=409, detail="Cần đủ năm hợp phần Aptis theo trình tự của bài luyện.")
    if len({p["exam_type"] for p in parts}) != 1:
        raise HTTPException(status_code=422, detail="Hãy chọn các phần từ cùng một kỳ thi.")
    if any(json.loads(p["content_json"]).get("renderer") in ("toeic_writing_fields", "recorded_productive_practice") for p in parts):
        if not all(json.loads(p["content_json"]).get("renderer") in ("toeic_writing_fields", "recorded_productive_practice") for p in parts):
            raise HTTPException(status_code=422, detail="Choose productive practice components separately from legacy tests")
        result = await get_exam_detail(ordered_ids[0])
        result["exam"]["remaining_components"] = ordered_ids[1:]
        return result
    if any(json.loads(p["content_json"]).get("renderer") == "ielts_writing_pair" for p in parts):
        if len(parts) != 1:
            raise HTTPException(status_code=422, detail="Mỗi bài IELTS Writing có hai Task và đồng hồ riêng. Hãy mở từng bài.")
        return await get_exam_detail(ordered_ids[0])
    if any(json.loads(p["content_json"]).get("practice_only") for p in parts):
        if len(parts) != 1:
            raise HTTPException(status_code=422, detail="Open independent drills separately; they are not full mock parts")
        return await get_exam_detail(ordered_ids[0])
    structured = [json.loads(p["content_json"]).get("renderer") in ("aptis_core_groups", "aptis_writing_fields", "aptis_reading_parts", "aptis_listening_component", "aptis_recorded_speaking") for p in parts]
    if any(structured):
        if not all(structured):
            raise HTTPException(status_code=422, detail="Hãy chọn các hợp phần từ cùng bộ luyện Aptis General.")
        result = await get_exam_detail(ordered_ids[0])
        result["exam"]["remaining_components"] = ordered_ids[1:]
        return result

    exam_type = str(parts[0]["exam_type"]).upper()
    skills_set = {str(p["skill"]).lower() for p in parts}
    is_mixed = len(skills_set) > 1 or ("listening" in skills_set and "reading" in skills_set)
    combined_skill = "mixed_full" if is_mixed else str(parts[0]["skill"])

    combined_paragraphs: list[dict[str, Any]] = []
    combined_transcript: list[dict[str, Any]] = []
    combined_visuals: list[str] = []
    combined_questions: list[dict[str, Any]] = []
    total_mins = 0
    titles: list[str] = []

    for p in parts:
        eid = int(p["id"])
        total_mins += max(1, int(p.get("duration_mins") or 15))
        titles.append(str(p.get("title") or ""))
        cj = json.loads(p.get("content_json") or "{}")
        qj = json.loads(p.get("questions_json") or "[]")
        part_label = str(cj.get("part") or p.get("skill") or "")
        hide_flag = bool(cj.get("hide_text_until_answered"))
        if cj.get("visual_html"):
            combined_visuals.append(str(cj["visual_html"]))

        # Merge reading paragraphs
        if isinstance(cj.get("paragraphs"), list):
            for idx_para, para in enumerate(cj["paragraphs"]):
                if isinstance(para, dict):
                    pc = dict(para)
                    pc["id"] = f"m{eid}_{para.get('id', f'p{idx_para+1}')}"
                    pc["label"] = f"{part_label} • {para.get('label', '')}".strip(" •")
                    combined_paragraphs.append(pc)
                elif isinstance(para, str) and para.strip():
                    combined_paragraphs.append({"id": f"m{eid}_p{idx_para+1}", "label": part_label, "text": para})
        elif cj.get("passage") or cj.get("text") or cj.get("article"):
            raw_txt = str(cj.get("passage") or cj.get("text") or cj.get("article") or "")
            combined_paragraphs.append({"id": f"m{eid}_p1", "label": part_label or str(p["title"]), "text": raw_txt})

        # Merge listening transcript
        tr = cj.get("transcript") or cj.get("audio_script") or cj.get("segments") or []
        if isinstance(tr, list):
            for idx_seg, seg in enumerate(tr):
                if isinstance(seg, dict):
                    sc = dict(seg)
                    sc["speaker"] = f"[{part_label}] {seg.get('speaker', f'Line {idx_seg+1}')}"
                    combined_transcript.append(sc)
                elif isinstance(seg, str) and seg.strip():
                    combined_transcript.append({"speaker": part_label, "text": seg})
        elif isinstance(tr, str) and tr.strip():
            combined_transcript.append({"speaker": part_label, "text": tr})

        # Merge questions with non-colliding IDs
        for idx_q, q in enumerate(qj if isinstance(qj, list) else []):
            qc = dict(q)
            orig_qid = str(q.get("id", f"q{idx_q + 1}"))
            qc["id"] = f"m{eid}_{orig_qid}"
            if q.get("evidence_id"):
                qc["evidence_id"] = f"m{eid}_{q['evidence_id']}"
            if hide_flag or q.get("hide_text_until_answered"):
                qc["hide_text_until_answered"] = True
            qc["part_label"] = part_label
            combined_questions.append(qc)

    merged_title = f"{exam_type} · Luyện tập gộp ({len(parts)} phần · {len(combined_questions)} câu)"

    return {
        "exam": _normalize_exam_listening_media(_sanitize_exam_payload({
            "id": 0,
            "merged_exam_ids": ordered_ids,
            "is_full_mock": False,
            "slug": f"merged-{exam_type.lower()}-{'-'.join(map(str, ordered_ids[:5]))}",
            "exam_type": exam_type,
            "skill": combined_skill,
            "title": merged_title,
            "subtitle_vi": " • ".join(titles[:4]),
            "duration_mins": total_mins,
            "difficulty_label": "Bài luyện tập",
            "content": {
                "title": merged_title,
                "paragraphs": combined_paragraphs,
                "transcript": combined_transcript,
                "visual_html": "".join(combined_visuals),
                "merged_parts": titles,
            },
            "questions": combined_questions,
        }))
    }


@app.post("/api/exams/attempts/start")
async def start_exam_attempt(payload: ExamAttemptStartPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    attempt_id = f"att_{uuid.uuid4().hex[:16]}"
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        """
        INSERT INTO exam_sessions(attempt_id, user_id, exam_id, merged_exam_ids_json, status, remaining_sec, started_at, updated_at)
        VALUES (?, ?, ?, ?, 'in_progress', ?, ?, ?)
        """,
        (
            attempt_id,
            uid,
            int(payload.exam_id or 0),
            json.dumps(payload.merged_exam_ids or []),
            int(payload.remaining_sec or 0),
            now_s,
            now_s,
        ),
    )
    return {"ok": True, "attempt_id": attempt_id, "user_id": uid, "status": "in_progress", "started_at": now_s}


@app.get("/api/exams/attempts/active")
async def get_active_exam_attempt(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one(
        "SELECT * FROM exam_sessions WHERE user_id = ? AND status = 'in_progress' ORDER BY updated_at DESC LIMIT 1",
        (uid,),
    )
    if not row:
        return {"attempt": None}
    return {
        "attempt": {
            "attempt_id": row["attempt_id"],
            "user_id": row["user_id"],
            "exam_id": row["exam_id"],
            "merged_exam_ids": json.loads(row.get("merged_exam_ids_json") or "[]"),
            "status": row["status"],
            "answers": json.loads(row.get("answers_json") or "{}"),
            "flagged": json.loads(row.get("flagged_json") or "[]"),
            "notes": row.get("notes_text") or "",
            "remaining_sec": int(row.get("remaining_sec") or 0),
            "started_at": row["started_at"],
            "updated_at": row["updated_at"],
        }
    }


@app.get("/api/exams/attempts/{attempt_id}")
async def get_exam_attempt(attempt_id: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one("SELECT * FROM exam_sessions WHERE attempt_id = ?", (attempt_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if str(row["user_id"]) != uid:
        raise HTTPException(status_code=403, detail="Forbidden: attempt belongs to another user")
    return {
        "attempt": {
            "attempt_id": row["attempt_id"],
            "user_id": row["user_id"],
            "exam_id": row["exam_id"],
            "merged_exam_ids": json.loads(row.get("merged_exam_ids_json") or "[]"),
            "status": row["status"],
            "answers": json.loads(row.get("answers_json") or "{}"),
            "flagged": json.loads(row.get("flagged_json") or "[]"),
            "notes": row.get("notes_text") or "",
            "remaining_sec": int(row.get("remaining_sec") or 0),
            "started_at": row["started_at"],
            "updated_at": row["updated_at"],
            "submitted_at": row.get("submitted_at") or "",
        }
    }


@app.put("/api/exams/attempts/{attempt_id}/autosave")
async def autosave_exam_attempt(attempt_id: str, payload: ExamAttemptAutosavePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one("SELECT user_id, status FROM exam_sessions WHERE attempt_id = ?", (attempt_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if str(row["user_id"]) != uid:
        raise HTTPException(status_code=403, detail="Forbidden: cannot modify another user's exam attempt")
    if str(row["status"]) != "in_progress":
        raise HTTPException(status_code=409, detail="Attempt already finished")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        """
        UPDATE exam_sessions
        SET answers_json = ?, flagged_json = ?, notes_text = ?, remaining_sec = ?, updated_at = ?
        WHERE attempt_id = ? AND user_id = ?
        """,
        (
            json.dumps(payload.answers, ensure_ascii=False),
            json.dumps(payload.flagged, ensure_ascii=False),
            payload.notes[:12000],
            int(payload.remaining_sec),
            now_s,
            attempt_id,
            uid,
        ),
    )
    return {"ok": True, "attempt_id": attempt_id, "updated_at": now_s}


@app.post("/api/exams/attempts/{attempt_id}/finish")
async def finish_exam_attempt(attempt_id: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one("SELECT user_id, status FROM exam_sessions WHERE attempt_id = ?", (attempt_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if str(row["user_id"]) != uid:
        raise HTTPException(status_code=403, detail="Forbidden: cannot close another user's exam attempt")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        "UPDATE exam_sessions SET status = 'cancelled', submitted_at = ?, updated_at = ? WHERE attempt_id = ? AND user_id = ?",
        (now_s, now_s, attempt_id, uid),
    )
    return {"ok": True, "attempt_id": attempt_id, "status": "cancelled"}


def _sanitize_exam_payload(item: dict[str, Any]) -> dict[str, Any]:
    """Defense-in-depth sanitizer ensuring zero SVG fallbacks, Part 2 media stripping, and zero unsupported 'Official' labels."""
    is_toeic = str(item.get("exam_type") or "").upper() == "TOEIC"

    def _clean(v: Any) -> Any:
        if isinstance(v, list):
            return [_clean(x) for x in v]
        if isinstance(v, dict):
            d = {k: _clean(val) for k, val in v.items()}
            img = str(d.get("image_url") or "")
            if img.startswith("data:image/svg") or "svg+xml" in img:
                d.pop("image_url", None)
            if isinstance(d.get("image_urls"), list):
                d["image_urls"] = [
                    u for u in d["image_urls"]
                    if isinstance(u, str) and not u.startswith("data:image/svg") and "svg+xml" not in u
                ]
                if not d["image_urls"]:
                    d.pop("image_urls", None)
            part_val = d.get("part")
            is_part2 = part_val == 2 or str(part_val or "") == "2"
            is_toeic_non_p1 = is_toeic and (
                is_part2
                or part_val in (3, 4)
                or str(part_val or "") in ("3", "4")
            )
            if is_part2 or is_toeic_non_p1:
                for mk in ("image_url", "image_urls", "photos", "scene_label", "photo_credit", "photo_source", "image_caption"):
                    d.pop(mk, None)
            return d
        if isinstance(v, str):
            if v.startswith("data:image/svg") or "svg+xml" in v:
                return ""
            v = re.sub(r"\bOfficial\s+(TOEIC|IELTS|Cambridge|Aptis)\b", r"\1 Practice", v, flags=re.IGNORECASE)
            v = re.sub(r"\bAptis\s+ESOL\s+Official\b", "Aptis ESOL Practice", v, flags=re.IGNORECASE)
            return v
        return v

    return _clean(item)


def _normalize_exam_listening_media(item: dict[str, Any]) -> dict[str, Any]:
    """Normalize Listening/Mixed exams so content['recordings'] is always populated while preserving transcript & audio_url."""
    if not isinstance(item, dict):
        return item
    content = item.get("content")
    if not isinstance(content, dict):
        content = {}
        item["content"] = content
    questions = item.get("questions")
    if not isinstance(questions, list):
        questions = []
        item["questions"] = questions

    skill_l = str(item.get("skill") or "").lower()
    renderer = str(content.get("renderer") or "").lower()
    exam_id_val = item.get("id")
    is_speaking = "speak" in skill_l or "speaking" in renderer
    if is_speaking and not (
        "listen" in skill_l or "mix" in skill_l or "listening" in renderer or "audio_drill" in renderer
    ):
        if exam_id_val and not str(content.get("audio_url") or "").strip():
            content["audio_url"] = f"/api/exams/speaking-audio/{exam_id_val}"
        for idx, q in enumerate(questions):
            if isinstance(q, dict) and exam_id_val and not str(q.get("audio_url") or q.get("audio") or "").strip():
                q_part = q.get("part") or q.get("task") or (idx + 1)
                q["audio_url"] = f"/api/exams/speaking-audio/{exam_id_val}?part={q_part}"
        return item

    is_listening = (
        "listen" in skill_l
        or "mix" in skill_l
        or "listening" in renderer
        or "audio_drill" in renderer
    )
    if not is_listening:
        return item

    def _parse_num(val: Any, default: int = 1) -> int:
        if isinstance(val, int) and not isinstance(val, bool) and val > 0:
            return val
        if isinstance(val, str):
            m = re.search(r"(\d+)", val)
            if m:
                return max(1, int(m.group(1)))
        return default

    def _tts_fallback_url(text: str, accent: str = "UK", part_num: int = 1) -> str:
        if exam_id_val:
            acc = "US" if str(accent or "").strip().upper() in ("US", "EN-US") else "UK"
            return f"/api/exams/listening-audio/{exam_id_val}?part={max(1, int(part_num))}&accent={acc}"
        clean = re.sub(r"\s+", " ", (text or "")).strip()
        if not clean:
            return ""
        if len(clean) > 700:
            clean = clean[:697].rsplit(" ", 1)[0] + "..."
        acc = "US" if str(accent or "").strip().upper() in ("US", "EN-US") else "UK"
        return f"/api/audio/tts?{urlencode({'text': clean, 'accent': acc})}"

    default_audio_url = str(content.get("audio_url") or "").strip()
    exam_accent = str(content.get("accent") or ("US" if str(item.get("exam_type") or "").upper() == "TOEIC" else "UK"))

    q_tasks_in_order: list[int] = []
    q_first_by_task: dict[int, dict[str, Any]] = {}
    for q in questions:
        if not isinstance(q, dict):
            continue
        t_val = q.get("task")
        if t_val is None or str(t_val).strip() == "":
            t_num = _parse_num(q.get("part"), 1)
            q["task"] = t_num
        elif isinstance(t_val, str) and re.fullmatch(r"(?:task|part)?\s*\d+", t_val.strip(), re.IGNORECASE):
            t_num = _parse_num(t_val, 1)
            q["task"] = t_num
        else:
            t_num = _parse_num(t_val, 1)
        if t_num not in q_first_by_task:
            q_tasks_in_order.append(t_num)
            q_first_by_task[t_num] = q

    recordings: list[dict[str, Any]] = []
    existing_recs = content.get("recordings")
    if isinstance(existing_recs, list) and existing_recs:
        for idx, rec in enumerate(existing_recs):
            if not isinstance(rec, dict):
                continue
            t_num = _parse_num(rec.get("task") or rec.get("part") or rec.get("number"), idx + 1)
            num_val = _parse_num(rec.get("number"), t_num)
            txt = str(rec.get("text") or rec.get("transcript") or "")
            spk = str(rec.get("speaker") or f"Part {num_val}")
            url = str(rec.get("url") or rec.get("audio_url") or default_audio_url or "").strip()
            if not url and txt:
                url = _tts_fallback_url(txt, str(rec.get("accent") or exam_accent), t_num)
            r_norm = dict(rec)
            r_norm.update({
                "id": str(rec.get("id") or f"rec-{idx + 1}"),
                "task": rec.get("task") if rec.get("task") is not None else t_num,
                "number": rec.get("number") if rec.get("number") is not None else num_val,
                "title": str(rec.get("title") or f"Part {num_val} · {spk}"),
                "url": url,
                "speaker": spk,
                "text": txt,
                "transcript": str(rec.get("transcript") or txt),
            })
            recordings.append(r_norm)
    else:
        raw_tr = content.get("transcript") or content.get("audio_script") or content.get("segments")
        if isinstance(raw_tr, list) and raw_tr:
            grouped: OrderedDict[tuple[int, str], dict[str, Any]] = OrderedDict()
            for idx, seg in enumerate(raw_tr):
                if isinstance(seg, dict):
                    spk = str(seg.get("speaker") or "").strip()
                    seg_url = str(seg.get("audio_url") or seg.get("url") or "").strip()
                    seg_text = str(seg.get("text") or "").strip()
                    seg_acc = str(seg.get("accent") or exam_accent)
                    has_explicit_part = (
                        seg.get("task") is not None
                        or seg.get("part") is not None
                        or bool(re.search(r"\b(?:part|section|track|task)\s*\d+", spk, re.IGNORECASE))
                    )
                    if has_explicit_part:
                        t_num = _parse_num(seg.get("task") or seg.get("part") or spk, idx + 1)
                    elif seg_url:
                        t_num = idx + 1
                    else:
                        t_num = _parse_num(content.get("part"), 1)
                    key = (t_num, seg_url or (f"__part_{t_num}" if has_explicit_part else "__track__"))
                    if key not in grouped:
                        grouped[key] = {
                            "task": t_num,
                            "number": _parse_num(seg.get("number"), t_num),
                            "speakers": [],
                            "texts": [],
                            "url": seg_url,
                            "accent": seg_acc,
                        }
                    g = grouped[key]
                    if spk and spk not in g["speakers"]:
                        g["speakers"].append(spk)
                    if seg_text:
                        g["texts"].append(f"{spk}: {seg_text}" if spk and not has_explicit_part else seg_text)
                elif isinstance(seg, str) and seg.strip():
                    t_num = _parse_num(content.get("part"), 1)
                    key = (t_num, "__str__")
                    if key not in grouped:
                        grouped[key] = {
                            "task": t_num,
                            "number": t_num,
                            "speakers": ["Speaker"],
                            "texts": [],
                            "url": "",
                            "accent": exam_accent,
                        }
                    grouped[key]["texts"].append(seg.strip())

            for idx, g in enumerate(grouped.values()):
                combined_text = "\n".join(g["texts"])
                url = g["url"] or default_audio_url
                if not url and combined_text:
                    url = _tts_fallback_url(combined_text, g["accent"])
                spk_label = " / ".join(g["speakers"][:2]) if g["speakers"] else f"Part {g['number']}"
                title_str = spk_label if re.search(r"\b(?:part|section)\b", spk_label, re.IGNORECASE) else f"Part {g['number']} · {spk_label}"
                recordings.append({
                    "id": f"rec-{idx + 1}",
                    "task": g["task"],
                    "number": g["number"],
                    "title": title_str,
                    "url": url,
                    "speaker": spk_label,
                    "text": combined_text,
                    "transcript": combined_text,
                })
        elif isinstance(raw_tr, str) and raw_tr.strip():
            txt = raw_tr.strip()
            url = default_audio_url or _tts_fallback_url(txt, exam_accent)
            recordings.append({
                "id": "rec-1",
                "task": 1,
                "number": 1,
                "title": str(item.get("title") or "Listening Track 1"),
                "url": url,
                "speaker": "Speaker",
                "text": txt,
                "transcript": txt,
            })
        elif default_audio_url:
            recordings.append({
                "id": "rec-1",
                "task": 1,
                "number": 1,
                "title": str(item.get("title") or "Listening Track 1"),
                "url": default_audio_url,
                "speaker": "Speaker",
                "text": "",
                "transcript": "",
            })
        else:
            seen_q_urls: OrderedDict[tuple[int, str], dict[str, Any]] = OrderedDict()
            for idx, q in enumerate(questions):
                if not isinstance(q, dict):
                    continue
                q_url = str(q.get("audio_url") or q.get("audio") or "").strip()
                if not q_url:
                    continue
                t_num = _parse_num(q.get("task") or q.get("part"), idx + 1)
                key = (t_num, q_url)
                if key not in seen_q_urls:
                    txt = str(q.get("audio_prompt") or q.get("prompt") or "")
                    seen_q_urls[key] = {
                        "id": f"rec-{len(seen_q_urls) + 1}",
                        "task": t_num,
                        "number": t_num,
                        "title": f"Part {t_num}",
                        "url": q_url,
                        "speaker": f"Part {t_num}",
                        "text": txt,
                        "transcript": txt,
                    }
            recordings.extend(seen_q_urls.values())

    rec_tasks = {r.get("task") for r in recordings}
    for t_num in q_tasks_in_order:
        if t_num not in rec_tasks:
            q_rep = q_first_by_task[t_num]
            fallback_url = str(
                q_rep.get("audio_url")
                or q_rep.get("audio")
                or default_audio_url
                or (recordings[0]["url"] if recordings else "")
            ).strip()
            fallback_text = str((recordings[0]["text"] if recordings else "") or q_rep.get("audio_prompt") or "")
            if not fallback_url and fallback_text:
                fallback_url = _tts_fallback_url(fallback_text, exam_accent, t_num)
            recordings.append({
                "id": f"rec-task-{t_num}",
                "task": t_num,
                "number": t_num,
                "title": f"Part {t_num}",
                "url": fallback_url,
                "speaker": f"Part {t_num}",
                "text": fallback_text,
                "transcript": fallback_text,
            })
            rec_tasks.add(t_num)

    content["recordings"] = recordings
    if not default_audio_url and recordings and recordings[0].get("url"):
        content["audio_url"] = recordings[0]["url"]

    try:
        cur_mp = int(content.get("max_plays") or 0)
    except Exception:
        cur_mp = 0
    if cur_mp <= 0:
        is_aptis_strict = (
            str(item.get("exam_type") or "").upper() == "APTIS"
            and (
                renderer == "aptis_listening_component"
                or bool(content.get("suite_code"))
                or bool(item.get("is_full_mock"))
                or "authentic" in str(item.get("title") or "").lower()
                or "mock" in str(item.get("title") or "").lower()
            )
        )
        content["max_plays"] = 2 if is_aptis_strict else 99

    return item


def _extract_exam_transcript_for_part(content: dict[str, Any], questions: list[Any], part: int | None = None) -> str:
    """Extract clean multi-speaker transcript text from an exam set (filtered to a specific part if given)."""
    chunks: list[str] = []
    raw_tr = content.get("transcript") or content.get("audio_script") or content.get("segments") or content.get("listening_script")
    # Prefer structured multi-speaker transcript segments when available so dialogue voices stay distinct
    if isinstance(raw_tr, list) and any(isinstance(seg, dict) and seg.get("speaker") for seg in raw_tr):
        for seg in raw_tr:
            if not isinstance(seg, dict):
                continue
            s_part = seg.get("part") or seg.get("task") or seg.get("number")
            if s_part is None and seg.get("speaker"):
                mp = re.search(r"(?:part|section|track|task)\s*(\d+)", str(seg.get("speaker")), re.I)
                if mp:
                    s_part = mp.group(1)
            if part is not None and s_part is not None:
                m = re.search(r"(\d+)", str(s_part))
                if m and int(m.group(1)) != part:
                    continue
            spk = str(seg.get("speaker") or "").strip()
            txt = str(seg.get("text") or "").strip()
            if txt:
                spk_clean = re.sub(r"\s*\((?:part|section|track|task)\s*\d+\)", "", spk, flags=re.I).strip()
                if spk_clean and not re.match(r"^(?:part|section|track|task)\s*\d+$", spk_clean, re.I):
                    chunks.append(f"{spk_clean}: {txt}")
                else:
                    chunks.append(txt)

    if not chunks:
        recs = content.get("recordings")
        if isinstance(recs, list) and recs:
            for r in recs:
                if not isinstance(r, dict):
                    continue
                r_part = r.get("part") or r.get("task") or r.get("number")
                if part is not None and r_part is not None:
                    m = re.search(r"(\d+)", str(r_part))
                    if m and int(m.group(1)) != part:
                        continue
                t = str(r.get("transcript") or r.get("text") or "").strip()
                if t:
                    chunks.append(t)

    if not chunks:
        if isinstance(raw_tr, list):
            for seg in raw_tr:
                if isinstance(seg, dict):
                    s_part = seg.get("part") or seg.get("task") or seg.get("number")
                    if part is not None and s_part is not None:
                        m = re.search(r"(\d+)", str(s_part))
                        if m and int(m.group(1)) != part:
                            continue
                    spk = str(seg.get("speaker") or "").strip()
                    txt = str(seg.get("text") or "").strip()
                    if txt:
                        chunks.append(f"{spk}: {txt}" if spk and not re.search(r"\bpart\s*\d+", spk, re.I) else txt)
                elif isinstance(seg, str) and seg.strip():
                    chunks.append(seg.strip())
        elif isinstance(raw_tr, str) and raw_tr.strip():
            chunks.append(raw_tr.strip())

    if not chunks and isinstance(content.get("parts"), list):
        for p in content["parts"]:
            if not isinstance(p, dict):
                continue
            p_num = p.get("part") or p.get("number")
            if part is not None and p_num is not None:
                m = re.search(r"(\d+)", str(p_num))
                if m and int(m.group(1)) != part:
                    continue
            t = str(p.get("transcript") or p.get("script") or p.get("audio_script") or "").strip()
            if t:
                chunks.append(t)

    if not chunks and questions:
        for q in questions[:6]:
            if isinstance(q, dict):
                ap = str(q.get("audio_prompt") or q.get("transcript") or "").strip()
                if ap:
                    chunks.append(ap)

    joined = re.sub(r"[ \t]+", " ", "\n".join(chunks)).strip()
    return joined


def _split_tts_chunks(text: str, chunk_limit: int = 700, max_chunks: int = 3) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return []
    out: list[str] = []
    cur = clean
    while cur and len(out) < max_chunks:
        if len(cur) <= chunk_limit:
            out.append(cur)
            break
        cut = cur[:chunk_limit]
        split_at = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        if split_at < int(chunk_limit * 0.45):
            split_at = cut.rfind(" ")
        if split_at <= 0:
            split_at = chunk_limit
        out.append(cur[: split_at + 1].strip())
        cur = cur[split_at + 1 :].strip()
    return out


@app.get("/api/exams/listening-audio/{exam_id}")
async def get_exam_listening_audio(
    request: Request,
    exam_id: int,
    part: str | None = Query(None, max_length=32),
    accent: str = Query("", max_length=16),
) -> Response:
    part_num: int | None = None
    if part is not None and part.strip():
        pm = re.search(r"(\d+)", part)
        if pm:
            part_num = max(1, min(20, int(pm.group(1))))
    def _load(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute("SELECT id, exam_type, title, content_json, questions_json FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
        if not row and _ro_has_schema(conn, "ultrabank"):
            row = conn.execute("SELECT id, exam_type, title, content_json, questions_json FROM ultrabank.exam_sets WHERE id = ?", (exam_id,)).fetchone()
        return dict(row) if row else None

    row = await run_ro_db(_load, exam_catalog=True)
    if not row:
        raise HTTPException(status_code=404, detail="Exam set not found")

    try:
        content = json.loads(row.get("content_json") or "{}")
    except Exception:
        content = {}
    try:
        questions = json.loads(row.get("questions_json") or "[]")
    except Exception:
        questions = []
    if not isinstance(content, dict):
        content = {}
    if not isinstance(questions, list):
        questions = []

    transcript = _extract_exam_transcript_for_part(content, questions, part=part_num)
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript unavailable for exam audio synthesis")

    exam_type = str(row.get("exam_type") or "")
    resolved_acc = accent.strip().upper() if accent.strip() else str(content.get("accent") or ("US" if "TOEIC" in exam_type.upper() else "UK")).upper()
    try:
        audio_bytes, out_mime, meta_headers = await exam_audio_engine.synthesize_full_exam_audio(
            transcript,
            exam_type=exam_type,
            accent=resolved_acc,
            cache_tag=f"exam_{exam_id}_p{part_num or 0}",
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to synthesize exam audio: {exc}")

    return exam_audio_engine.serve_audio_with_range(audio_bytes, out_mime, request=request, extra_headers=meta_headers)


@app.get("/api/exams/speaking-audio/{exam_id}")
async def get_exam_speaking_audio(
    request: Request,
    exam_id: int,
    part: str | None = Query(None, max_length=32),
    accent: str = Query("", max_length=16),
) -> Response:
    part_num: int | None = None
    if part is not None and part.strip():
        pm = re.search(r"(\d+)", part)
        if pm:
            part_num = max(1, min(20, int(pm.group(1))))
    def _load(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute("SELECT id, exam_type, skill, title, content_json, questions_json FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
        if not row and _ro_has_schema(conn, "ultrabank"):
            row = conn.execute("SELECT id, exam_type, skill, title, content_json, questions_json FROM ultrabank.exam_sets WHERE id = ?", (exam_id,)).fetchone()
        return dict(row) if row else None

    row = await run_ro_db(_load, exam_catalog=True)
    if not row:
        raise HTTPException(status_code=404, detail="Speaking exam set not found")

    try:
        content = json.loads(row.get("content_json") or "{}")
    except Exception:
        content = {}
    try:
        questions = json.loads(row.get("questions_json") or "[]")
    except Exception:
        questions = []
    if not isinstance(content, dict):
        content = {}
    if not isinstance(questions, list):
        questions = []

    prompts_list: list[str] = []
    if part_num is not None and 1 <= part_num <= len(questions):
        q = questions[part_num - 1]
        if isinstance(q, dict):
            ptxt = str(q.get("question") or q.get("prompt") or "").strip()
            if ptxt:
                prompts_list.append(ptxt)
    if not prompts_list:
        for k in ("prompt", "topic_en"):
            v = str(content.get(k) or "").strip()
            if v:
                prompts_list.append(v)
        for pkey in ("prompts", "cues", "tasks"):
            arr = content.get(pkey)
            if isinstance(arr, list):
                for entry in arr[:4]:
                    if isinstance(entry, dict):
                        etx = str(entry.get("prompt") or entry.get("text") or entry.get("question") or "").strip()
                        if etx:
                            prompts_list.append(etx)
                    elif isinstance(entry, str) and entry.strip():
                        prompts_list.append(entry.strip())
        if not prompts_list:
            for q in questions[:5]:
                if isinstance(q, dict):
                    qtx = str(q.get("question") or q.get("prompt") or "").strip()
                    if qtx:
                        prompts_list.append(qtx)

    full_prompt = re.sub(r"<[^>]+>", " ", " ".join(prompts_list))
    full_prompt = re.sub(r"\s+", " ", full_prompt).strip()
    if len(full_prompt) < 10:
        raise HTTPException(status_code=404, detail="Speaking prompt unavailable for audio synthesis")

    exam_type = str(row.get("exam_type") or "")
    resolved_acc = accent.strip().upper() if accent.strip() else ("US" if "TOEIC" in exam_type.upper() else "UK")
    try:
        audio_bytes, out_mime, meta_headers = await exam_audio_engine.synthesize_full_exam_audio(
            f"Examiner: {full_prompt}",
            exam_type=exam_type,
            accent=resolved_acc,
            cache_tag=f"speaking_{exam_id}_p{part_num or 0}",
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to synthesize speaking audio: {exc}")

    return exam_audio_engine.serve_audio_with_range(audio_bytes, out_mime, request=request, extra_headers=meta_headers)


@app.get("/api/placement/listening-audio")
async def get_placement_listening_audio(
    request: Request,
    item_id: str = Query("", max_length=120),
    text: str = Query("", max_length=2500),
    accent: str = Query("US", max_length=16),
) -> Response:
    resolved_text = (text or "").strip()
    resolved_acc = (accent or "US").strip().upper()
    if item_id:
        for lp in placement_4skill.LISTENING_PARTS:
            if str(lp.get("id")) == item_id:
                resolved_text = str(lp.get("script") or resolved_text).strip()
                resolved_acc = str(lp.get("accent") or resolved_acc).upper()
                break
        if not resolved_text:
            for aq in getattr(placement_adaptive, "ADAPTIVE_QUESTION_BANK", []):
                if isinstance(aq, dict) and str(aq.get("id")) == item_id and aq.get("script"):
                    resolved_text = str(aq.get("script")).strip()
                    resolved_acc = str(aq.get("accent") or resolved_acc).upper()
                    break
    if not resolved_text:
        raise HTTPException(status_code=404, detail="Placement listening item not found")
    try:
        audio_bytes, out_mime, meta_headers = await exam_audio_engine.synthesize_full_exam_audio(
            resolved_text,
            exam_type="PLACEMENT",
            accent=resolved_acc,
            cache_tag=f"place_{item_id or 'inline'}",
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to synthesize placement audio: {exc}")
    return exam_audio_engine.serve_audio_with_range(audio_bytes, out_mime, request=request, extra_headers=meta_headers)


@app.get("/api/exams/{exam_id}")
async def get_exam_detail(
    exam_id: int,
    request: Request,
    mode: str = Query(default="strict", pattern="^(strict|practice)$"),
) -> Response:
    if exam_id < 0:
        gen_exam = smart_exam_discovery.get_generated_exam(exam_id)
        if not gen_exam:
            raise HTTPException(status_code=404, detail="Generated exam set expired or not found")
        return JSONResponse(
            content={"exam": _apply_exam_mode_filter(gen_exam, mode)},
            headers={"Cache-Control": "private, no-store"},
        )

    sig = _exam_db_files_sig()
    cache_key = (int(exam_id), sig)
    cached_raw: dict[str, Any] | None = None
    with _EXAM_DETAIL_LOCK:
        hit = _EXAM_DETAIL_CACHE.get(cache_key)
        if hit is not None:
            _EXAM_DETAIL_CACHE.move_to_end(cache_key)
            cached_raw = hit

    if cached_raw is None:
        def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
            row = conn.execute(f"SELECT * FROM exam_sets WHERE id = ? AND {_available_exam_sql(conn)}", (exam_id,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["content"] = json.loads(item.pop("content_json", "{}") or "{}")
            item["questions"] = json.loads(item.pop("questions_json", "[]") or "[]")
            item = _normalize_exam_listening_media(_sanitize_exam_payload(item))
            item = video_exam_normalizer.normalize_exam_payload_for_learner(item, item.get("questions"))
            cj_det = item.get("content") if isinstance(item.get("content"), dict) else {}
            qj_det = item.get("questions") if isinstance(item.get("questions"), list) else []
            det_variant = exam_publishing_gate.infer_exam_variant(
                str(item.get("exam_type") or ""),
                str(item.get("skill") or ""),
                str(item.get("title") or ""),
                str(item.get("slug") or ""),
                cj_det,
            )
            det_tier = exam_publishing_gate.classify_completeness_tier(
                str(item.get("exam_type") or ""),
                str(item.get("skill") or ""),
                str(item.get("title") or ""),
                cj_det,
                qj_det,
                variant=det_variant,
            )
            computed_det_q = (
                sum(len(q["jumbled_sentences"]) if isinstance(q, dict) and q.get("item_type") == "reorder" and isinstance(q.get("jumbled_sentences"), list) else 1 for q in qj_det)
                if cj_det.get("renderer") == "aptis_reading_parts"
                else len(qj_det)
            )
            item["title"] = exam_publishing_gate.sanitize_exam_text(str(item.get("title") or ""))
            item["subtitle_vi"] = exam_publishing_gate.sanitize_exam_text(str(item.get("subtitle_vi") or ""))
            item["completeness_tier"] = det_tier
            det_taxonomy = exam_publishing_gate.classify_exam_taxonomy(
                str(item.get("exam_type") or ""),
                str(item.get("skill") or ""),
                str(item.get("title") or ""),
                cj_det,
                qj_det,
                variant=det_variant,
                completeness_tier=det_tier,
            )
            item["exam_taxonomy"] = det_taxonomy
            item["taxonomy_label_vi"] = exam_publishing_gate.TAXONOMY_LABELS_VI.get(det_taxonomy, "")
            item["question_count"] = computed_det_q
            item["official_q_count"] = computed_det_q
            item["publishing_gate_status"] = "verified"
            return item

        cached_raw = await run_ro_db(_q, exam_catalog=True)
        if not cached_raw:
            raise HTTPException(status_code=404, detail="Exam set not found")
        with _EXAM_DETAIL_LOCK:
            _EXAM_DETAIL_CACHE[cache_key] = cached_raw
            _EXAM_DETAIL_CACHE.move_to_end(cache_key)
            while len(_EXAM_DETAIL_CACHE) > _MAX_EXAM_DETAIL_CACHE:
                _EXAM_DETAIL_CACHE.popitem(last=False)

    exam_cloned = json.loads(json.dumps(cached_raw, ensure_ascii=False))
    exam_out = _apply_exam_mode_filter(exam_cloned, mode)
    raw_bytes = json.dumps({"exam": exam_out}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = f'W/"{hashlib.sha256(raw_bytes).hexdigest()[:16]}"'
    cache_hdr = "public, max-age=120, s-maxage=600, stale-while-revalidate=600"
    if (request.headers.get("if-none-match") or "").strip() == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_hdr})
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": cache_hdr},
    )


_IRREGULAR_KEYWORD_FORMS: dict[str, set[str]] = {
    "look": {"look", "looks", "looked", "looking"},
    "wear": {"wear", "wears", "wore", "worn", "wearing"},
    "run": {"run", "runs", "ran", "running"},
    "sit": {"sit", "sits", "sat", "sitting"},
    "stand": {"stand", "stands", "stood", "standing"},
    "hold": {"hold", "holds", "held", "holding"},
    "drive": {"drive", "drives", "drove", "driven", "driving"},
    "ride": {"ride", "rides", "rode", "ridden", "riding"},
    "read": {"read", "reads", "reading"},
    "write": {"write", "writes", "wrote", "written", "writing"},
    "eat": {"eat", "eats", "ate", "eaten", "eating"},
    "drink": {"drink", "drinks", "drank", "drunk", "drinking"},
    "buy": {"buy", "buys", "bought", "buying"},
    "bring": {"bring", "brings", "brought", "bringing"},
    "catch": {"catch", "catches", "caught", "catching"},
    "take": {"take", "takes", "took", "taken", "taking"},
    "make": {"make", "makes", "made", "making"},
    "build": {"build", "builds", "built", "building"},
    "speak": {"speak", "speaks", "spoke", "spoken", "speaking"},
    "sleep": {"sleep", "sleeps", "slept", "sleeping"},
    "keep": {"keep", "keeps", "kept", "keeping"},
    "meet": {"meet", "meets", "met", "meeting"},
    "sort": {"sort", "sorts", "sorted", "sorting"},
    "work": {"work", "works", "worked", "working"},
    "study": {"study", "studies", "studied", "studying"},
    "wait": {"wait", "waits", "waiting", "waited"},
}


def _token_matches_keyword(kw: str, tokens: list[str]) -> bool:
    kw_low = kw.strip().lower()
    if not kw_low:
        return False
    tok_set = set(tokens)
    parts = [p for p in re.findall(r"[a-z0-9'-]+", kw_low) if p]
    if not parts:
        return False
    for part in parts:
        cands = {part, f"{part}s", f"{part}es", f"{part}d", f"{part}ed", f"{part}ing"}
        if part.endswith("e") and len(part) > 2:
            cands.update({f"{part[:-1]}ing", f"{part}d"})
        if part.endswith("y") and len(part) > 2:
            cands.update({f"{part[:-1]}ies", f"{part[:-1]}ied"})
        if part.endswith("s") and len(part) > 3:
            cands.add(part[:-1])
        if part.endswith("es") and len(part) > 4:
            cands.add(part[:-2])
        if part.endswith("ing") and len(part) > 5:
            stem = part[:-3]
            cands.update({stem, f"{stem}e", f"{stem}s"})
        if part in _IRREGULAR_KEYWORD_FORMS:
            cands.update(_IRREGULAR_KEYWORD_FORMS[part])
        if not (tok_set & cands):
            return False
    return True


def _round_half_band(val: float) -> float:
    return round(max(0.0, min(9.0, val)) * 2.0) / 2.0


def _grade_writing_with_rubric(
    *,
    exam_type: str,
    skill: str,
    questions: list[dict[str, Any]],
    answers: dict[str, Any],
    notes: str,
    ai_score: float | None = None,
) -> dict[str, Any]:
    """
    Deterministic rubric + error-feedback evaluator for single-task & pair IELTS/Aptis Writing.
    Returns item_results, rubric_feedback, score_raw, max_score, score_converted, assessment_status.
    """
    tasks = [q for q in questions if isinstance(q, dict)]
    if not tasks:
        tasks = [{"id": "task1", "part": "Writing Task", "min_words": 150, "question": ""}]

    cohesive_markers = (
        "however", "moreover", "furthermore", "therefore", "consequently", "in addition",
        "overall", "in conclusion", "whereas", "although", "while", "firstly", "secondly",
        "for example", "for instance", "respectively", "compared to", "on the other hand",
        "meanwhile", "specifically", "nevertheless",
    )
    complex_markers = ("which", "that", "although", "because", "whereas", "since", "unless", "if ", "despite", "who ")

    item_results: list[dict[str, Any]] = []
    task_bands: list[tuple[float, float]] = []  # (band, weight)
    any_non_empty = False

    for idx, q in enumerate(tasks):
        qid = str(q.get("id") or f"task{idx + 1}")
        text = str(answers.get(qid) or "").strip()
        if not text and len(tasks) == 1 and notes.strip():
            text = notes.strip()
        if not text and len(answers) == 1 and idx == 0 and next(iter(answers.values()), ""):
            # Fallback if caller keyed single task by "notes" or "task1"
            pass

        raw_min = q.get("min_words")
        if raw_min is not None:
            min_words = int(raw_min)
        elif isinstance(q.get("word_range"), list) and q.get("word_range"):
            min_words = int(q.get("word_range")[0] or 0)
        elif str(exam_type or "").upper() == "TOEIC":
            min_words = 0
        else:
            min_words = 250 if "task 2" in str(q.get("part") or "").lower() else 150
        words = re.findall(r"[A-Za-z0-9'-]+", text)
        wc = len(words)
        errors: list[dict[str, str]] = []

        if wc == 0:
            item_results.append(
                {
                    "id": qid,
                    "part": q.get("part") or f"Task {idx + 1}",
                    "user_answer": "",
                    "correct_answer": str(q.get("answer") or ""),
                    "is_correct": False,
                    "word_count": 0,
                    "min_words": min_words,
                    "band": 0.0,
                    "rubric": {"TA": 0.0, "CC": 0.0, "LR": 0.0, "GR": 0.0},
                    "error_feedback": [{"issue": "empty_submission", "message_vi": "Chưa có bài viết cho phần này."}],
                    "explanation_vi": q.get("explanation_vi") or "Hãy viết đủ số từ tối thiểu và bám sát đề bài.",
                }
            )
            w_weight = 2.0 if ("task 2" in str(q.get("part") or "").lower() or qid == "task2") else 1.0
            task_bands.append((0.0, w_weight))
            continue

        any_non_empty = True
        low_text = text.lower()
        sents = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
        paras = [p.strip() for p in re.split(r"\n\s*\n+|\n+", text) if p.strip()]
        unique_ratio = len({w.lower() for w in words}) / max(1, wc)
        long_words = sum(1 for w in words if len(w) >= 7)

        # Detect concrete writing/grammar errors
        if wc < min_words:
            errors.append({
                "issue": "under_word_count",
                "message_vi": f"Thiếu dung lượng từ ({wc}/{min_words} từ). Cần mở rộng luận điểm và dẫn chứng cụ thể.",
            })
        if re.search(r"\bi\b", text):
            errors.append({
                "issue": "lowercase_pronoun_i",
                "message_vi": "Đại từ 'I' cần viết hoa trong văn phong học thuật/chính thức.",
            })
        dup_m = re.search(r"\b([A-Za-z]{2,})\s+\1\b", low_text)
        if dup_m:
            errors.append({
                "issue": "repeated_word",
                "message_vi": f"Lặp từ liên tiếp '{dup_m.group(1)} {dup_m.group(1)}'.",
            })
        if text and text[-1] not in ".!?":
            errors.append({
                "issue": "missing_end_punctuation",
                "message_vi": "Câu cuối cùng bị thiếu dấu kết câu (., !, ?).",
            })
        if len(paras) < 2 and min_words >= 100:
            errors.append({
                "issue": "single_paragraph",
                "message_vi": "Nên tách thành ít nhất 2–4 đoạn rõ ràng (Mở bài, Tổng quan/Thân bài, Kết luận).",
            })

        # Score 4 rubric dimensions (on 0..9 scale)
        wc_ratio = min(1.15, wc / max(1, min_words))
        prompt_tokens = {
            w.lower() for w in re.findall(r"[A-Za-z]{4,}", str(q.get("question") or ""))
            if w.lower() not in {"that", "this", "with", "from", "below", "shows", "about", "write", "summarise", "summarize"}
        }
        overlap = len(prompt_tokens & {w.lower() for w in words})
        ta = 4.0 + min(3.0, wc_ratio * 2.6) + min(1.0, overlap * 0.25) + (0.5 if len(paras) >= 3 else 0.0)
        if wc < min_words * 0.6:
            ta = min(ta, 4.5)

        cohesive_hits = sum(1 for mk in cohesive_markers if mk in low_text)
        cc = 4.0 + min(2.5, cohesive_hits * 0.55) + min(1.5, len(paras) * 0.45)

        lr = 4.0 + min(2.5, unique_ratio * 3.8) + min(1.8, (long_words / max(1, wc)) * 7.5)

        complex_hits = sum(1 for mk in complex_markers if mk in low_text)
        avg_sent_len = wc / max(1, len(sents))
        gr = 4.2 + min(2.2, complex_hits * 0.45) + (1.2 if 11 <= avg_sent_len <= 24 else 0.5) - min(1.5, len(errors) * 0.35)

        ta_b = _round_half_band(ta)
        cc_b = _round_half_band(cc)
        lr_b = _round_half_band(lr)
        gr_b = _round_half_band(gr)
        task_band = _round_half_band((ta_b + cc_b + lr_b + gr_b) / 4.0)

        w_weight = 2.0 if ("task 2" in str(q.get("part") or "").lower() or qid == "task2") else 1.0
        task_bands.append((task_band, w_weight))

        if not errors:
            errors.append({
                "issue": "none",
                "message_vi": "Cấu trúc đoạn văn rõ ràng, không phát hiện lỗi chính tả/ngắt câu cơ bản.",
            })

        feedback_vi = (
            f"Số từ: {wc}/{min_words} · TA/TR {ta_b} · CC {cc_b} · LR {lr_b} · GR {gr_b} -> Band {task_band}."
        )
        item_results.append(
            {
                "id": qid,
                "part": q.get("part") or f"Task {idx + 1}",
                "user_answer": text,
                "correct_answer": str(q.get("answer") or ""),
                "is_correct": task_band >= 5.5,
                "points": task_band,
                "possible": 9.0,
                "word_count": wc,
                "min_words": min_words,
                "band": task_band,
                "rubric": {"TA": ta_b, "CC": cc_b, "LR": lr_b, "GR": gr_b},
                "error_feedback": errors,
                "feedback_vi": feedback_vi,
                "explanation_vi": q.get("explanation_vi") or feedback_vi,
            }
        )

    if not any_non_empty:
        return {
            "item_results": item_results,
            "score_raw": None,
            "max_score": None,
            "score_converted": None,
            "assessment_status": "unanswered",
            "rubric_feedback": {"overall_band": None, "tasks": item_results, "summary_vi": "Chưa nhập nội dung bài viết."},
        }

    total_w = sum(w for _, w in task_bands) or 1.0
    weighted_band = _round_half_band(sum(b * w for b, w in task_bands) / total_w)
    if ai_score is not None and 0 <= ai_score <= 9:
        weighted_band = _round_half_band(float(ai_score))

    et_upper = exam_type.upper()
    if et_upper == "TOEIC":
        toeic_raw_sum = 0.0
        toeic_max_sum = 0.0
        for q_idx, it in enumerate(item_results):
            q_src = questions[q_idx] if q_idx < len(questions) and isinstance(questions[q_idx], dict) else {}
            u_ans = str(it.get("user_answer") or "").strip()
            u_low = u_ans.lower()
            wc_item = int(it.get("word_count") or 0)
            q_num = int(q_src.get("number") or (q_idx + 1))
            if q_num <= 5 or str(q_src.get("item_type") or "") == "picture_sentence":
                max_q = 3.0
                req_kws = [str(k).strip().lower() for k in (q_src.get("keywords") or []) if str(k).strip()]
                u_tokens = re.findall(r"[a-z0-9'-]+", u_low)
                kw_hits = sum(1 for k in req_kws if _token_matches_keyword(k, u_tokens)) if u_ans else 0
                if not u_ans:
                    sc_q = 0.0
                else:
                    has_sent = wc_item >= 4 and bool(re.search(r"[a-zA-Z]", u_ans))
                    err_pen = min(1.0, len([e for e in (it.get("error_feedback") or []) if isinstance(e, dict) and e.get("issue") != "none"]) * 0.4)
                    base_q = (1.5 if kw_hits >= len(req_kws) and req_kws else (0.8 if kw_hits >= 1 else 0.4)) + (1.5 if has_sent else 0.5) - err_pen
                    sc_q = round(max(0.0, min(3.0, base_q)), 1)
                it["possible"] = max_q
                it["points"] = sc_q
                it["is_correct"] = sc_q >= 2.0
                it["rubric"] = {"Grammar": min(3.0, round(sc_q, 1)), "Keywords": float(len(req_kws) and min(3.0, round((kw_hits / len(req_kws)) * 3.0, 1)) or sc_q)}
                it["feedback_vi"] = f"Câu {q_num} (Picture Sentence, thang 0–3): {sc_q}/3 điểm (Ước lượng Rubric). Số từ: {wc_item} (không áp min 8 từ)."
            elif q_num in (6, 7) or str(q_src.get("item_type") or "") == "respond_written_request":
                max_q = 4.0
                if not u_ans:
                    sc_q = 0.0
                else:
                    sc_q = round(max(0.5, min(4.0, (float(it.get("band") or 4.5) / 9.0) * 4.0)), 1)
                it["possible"] = max_q
                it["points"] = sc_q
                it["is_correct"] = sc_q >= 2.5
                it["rubric"] = {"Quality": sc_q, "Task": 0.0 if not u_ans else min(4.0, round(3.5 if wc_item >= 35 else 2.0, 1))}
                it["feedback_vi"] = f"Câu {q_num} (Respond to Written Request, thang 0–4): {sc_q}/4 điểm (Ước lượng Rubric). Số từ: {wc_item}."
            else:
                max_q = 5.0
                if not u_ans:
                    sc_q = 0.0
                else:
                    sc_q = round(max(0.5, min(5.0, (float(it.get("band") or 4.5) / 9.0) * 5.0)), 1)
                it["possible"] = max_q
                it["points"] = sc_q
                it["is_correct"] = sc_q >= 3.0
                it["rubric"] = {"Essay": sc_q, "Development": min(5.0, round(min(5.0, wc_item / 60.0), 1))}
                it["feedback_vi"] = f"Câu {q_num} (Opinion Essay, thang 0–5): {sc_q}/5 điểm (Ước lượng Rubric). Số từ: {wc_item} (khuyến nghị ~300)."
            toeic_raw_sum += float(it["points"])
            toeic_max_sum += max_q

        max_sc = 200.0
        pct = toeic_raw_sum / max(1.0, toeic_max_sum)
        conv_sc = float(int(round((pct * 200.0) / 10.0)) * 10)
        raw_sc = round(toeic_raw_sum, 1)
        cefr_est = "C1+" if conv_sc >= 180 else ("B2" if conv_sc >= 150 else ("B1" if conv_sc >= 110 else "A2"))
        summary_vi = f"Điểm ước lượng Rubric TOEIC Writing (không phải điểm chính thức ETS): {int(conv_sc)}/200 (Thô {raw_sc}/{int(toeic_max_sum)}, CEFR {cefr_est})."
    elif et_upper == "APTIS":
        max_sc = float(len(item_results) * 5)
        raw_sc = round(sum((it["band"] / 9.0) * 5.0 for it in item_results), 2)
        conv_sc = round((weighted_band / 9.0) * 50.0, 1)
        cefr_est = "C" if weighted_band >= 7.0 else ("B2" if weighted_band >= 5.5 else ("B1" if weighted_band >= 4.0 else "A2"))
        summary_vi = f"Điểm Rubric Aptis Writing: {conv_sc}/50 (Ước lượng CEFR {cefr_est})."
    else:
        max_sc = 9.0
        raw_sc = weighted_band
        conv_sc = weighted_band
        cefr_est = "C1+" if weighted_band >= 7.0 else ("B2" if weighted_band >= 5.5 else "B1")
        summary_vi = f"Điểm Rubric IELTS Writing: Band {weighted_band} (CEFR {cefr_est})."

    return {
        "item_results": item_results,
        "score_raw": raw_sc,
        "max_score": max_sc,
        "score_converted": conv_sc,
        "assessment_status": "rubric_graded",
        "rubric_feedback": {
            "overall_band": weighted_band,
            "cefr_estimate": cefr_est,
            "summary_vi": summary_vi,
            "tasks": [
                {
                    "id": it["id"],
                    "part": it.get("part"),
                    "word_count": it["word_count"],
                    "min_words": it["min_words"],
                    "band": it["band"],
                    "points": it.get("points"),
                    "possible": it.get("possible"),
                    "rubric": it["rubric"],
                    "error_feedback": it["error_feedback"],
                }
                for it in item_results
            ],
        },
    }


@app.post("/api/exams/{exam_id}/submit")
async def submit_exam(exam_id: int, payload: ExamSubmitPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    if payload.attempt_id:
        att = await cloud_db.query_one(
            "SELECT user_id, status, result_json FROM exam_sessions WHERE attempt_id = ?",
            (payload.attempt_id,),
        )
        if att:
            if str(att["user_id"]) != uid:
                raise HTTPException(status_code=403, detail="Forbidden: attempt belongs to another user")
            if str(att.get("status") or "") == "submitted" and att.get("result_json"):
                cached_res: Any = None
                try:
                    cached_res = json.loads(str(att["result_json"]))
                except (ValueError, TypeError):
                    cached_res = None
                if isinstance(cached_res, dict) and cached_res.get("assessment_status"):
                    profile_replay = await cloud_db.ensure_user(uid)
                    weak_replay = await cloud_db.query_all("SELECT * FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC", (uid,))
                    return {
                        "ok": True,
                        "idempotent_replay": True,
                        "exam_id": exam_id,
                        **cached_res,
                        "weak_topics": weak_replay,
                        "profile": {k: v for k, v in dict(profile_replay).items() if k != "password_hash"} if profile_replay else None,
                    }
    is_writing_pair = False

    if exam_id == 0 and payload.merged_exam_ids:
        ordered_ids = list(dict.fromkeys(int(x) for x in payload.merged_exam_ids if int(x) > 0))

        def _q_merged(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            placeholders = ",".join("?" for _ in ordered_ids)
            rows = conn.execute(f"SELECT * FROM exam_sets WHERE id IN ({placeholders})", ordered_ids).fetchall()
            by_id = {int(r["id"]): dict(r) for r in rows}
            return [by_id[eid] for eid in ordered_ids if eid in by_id]

        parts = await run_ro_db(_q_merged, exam_catalog=True)
        if not parts:
            raise HTTPException(status_code=404, detail="Merged exam parts not found")
        if any(json.loads(p.get("content_json") or "{}").get("practice_only") or json.loads(p.get("content_json") or "{}").get("renderer") in ("ielts_writing_pair", "toeic_writing_fields", "recorded_productive_practice", "toeic_writing_8", "toeic_speaking_11", "cambridge_a2_rw", "cambridge_speaking_sim") for p in parts):
            raise HTTPException(status_code=422, detail="Submit independent practice components separately")
        questions = []
        skills_set = set()
        for p in parts:
            eid = int(p["id"])
            skills_set.add(str(p["skill"]).lower())
            qj = json.loads(p.get("questions_json") or "[]")
            for idx_q, q in enumerate(qj if isinstance(qj, list) else []):
                qc = dict(q)
                qc["id"] = f"m{eid}_{q.get('id', f'q{idx_q + 1}')}"
                if q.get("evidence_id"):
                    qc["evidence_id"] = f"m{eid}_{q['evidence_id']}"
                questions.append(qc)
        skill = "mixed_full" if len(skills_set) > 1 else str(parts[0]["skill"])
        exam_type = str(parts[0]["exam_type"])
    elif exam_id < 0:
        gen_exam = smart_exam_discovery.get_generated_exam(exam_id)
        if not gen_exam:
            raise HTTPException(status_code=404, detail="Generated exam set expired or not found")
        questions = gen_exam.get("questions") or []
        skill = str(gen_exam.get("skill") or "reading")
        exam_type = str(gen_exam.get("exam_type") or "TOEIC")
        renderer_val = str((gen_exam.get("content") or {}).get("renderer") or "")
        is_writing_pair = renderer_val in ("ielts_writing_pair", "aptis_writing_fields", "toeic_writing_fields", "recorded_productive_practice", "toeic_writing_8", "toeic_speaking_11")
    else:
        def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
            r = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
            return dict(r) if r else None

        row = await run_ro_db(_q, exam_catalog=True)
        if not row:
            raise HTTPException(status_code=404, detail="Exam set not found")

        questions = json.loads(row["questions_json"] or "[]")
        skill = str(row["skill"])
        exam_type = str(row["exam_type"])
        renderer_val = str(json.loads(row.get("content_json") or "{}").get("renderer") or "")
        is_writing_pair = renderer_val in ("ielts_writing_pair", "aptis_writing_fields", "toeic_writing_fields", "recorded_productive_practice", "toeic_writing_8", "toeic_speaking_11")
        if is_writing_pair:
            allowed_ids = {str(q.get("id") or f"q{idx + 1}") for idx, q in enumerate(questions) if isinstance(q, dict)}
            if set(payload.answers) - allowed_ids or set(payload.subset_ids) - allowed_ids:
                raise HTTPException(status_code=422, detail="Unknown Writing/Speaking task")
    item_results: list[dict[str, Any]] = []
    rubric_feedback: dict[str, Any] | None = None
    correct_count = 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    weak_stmts: list[tuple[str, list[Any]]] = []

    objective_qs = [
        q for q in questions
        if isinstance(q, dict)
        and q.get("item_type") != "writing_prompt"
        and (str(q.get("answer", "")).strip() != "" or "answer_index" in q)
    ] if (questions and skill.lower() not in ("writing", "speaking")) else []
    productive_qs = [
        q for q in questions
        if isinstance(q, dict) and q.get("item_type") == "writing_prompt"
    ]

    if objective_qs:
        eval_qs = objective_qs
        if payload.subset_ids:
            sub_set = {str(x) for x in payload.subset_ids}
            filtered_qs = [q for idx, q in enumerate(objective_qs) if str(q.get("id", f"q{idx + 1}")) in sub_set]
            if filtered_qs:
                eval_qs = filtered_qs
        for idx, q in enumerate(eval_qs):
            qid = str(q.get("id", f"q{idx + 1}"))
            user_ans = str(payload.answers.get(qid, "")).strip()
            expected = str(q.get("answer", "")).strip()
            norm_user = re.sub(r"\s+", " ", user_ans).strip(" .").lower()
            norm_exp = re.sub(r"\s+", " ", expected).strip(" .").lower()
            accepted = [re.sub(r"\s+", " ", str(a)).strip(" .").lower() for a in (q.get("accepted_answers") or []) if str(a).strip()]
            is_correct = (norm_user == norm_exp and norm_exp != "") or (
                bool(norm_user) and norm_user in accepted
            )
            if not is_correct and "answer_index" in q and user_ans.isdigit():
                is_correct = int(user_ans) == int(q["answer_index"])
            points, possible = int(is_correct), 1
            if exam_type == "APTIS" and q.get("item_type") == "reorder" and q.get("jumbled_sentences"):
                key, submitted = expected.split("|"), user_ans.split("|")
                possible = len(key)
                points = sum(a == b for a, b in zip(key, submitted)) if sorted(key) == sorted(submitted) else 0
                is_correct = points == possible
            correct_count += points

            tag = str(q.get("topic_tag") or ("Reading Inference" if "reading" in skill.lower() else "Listening Distractors"))
            label_vi = WEAK_TOPIC_LABELS.get(tag, tag)
            miss_inc = 0 if is_correct else 1
            weak_stmts.append(
                (
                    """
                    INSERT INTO weak_topics(user_id, tag, label_vi, miss_count, total_attempts, last_missed_at)
                    VALUES (?, ?, ?, ?, 1, ?)
                    ON CONFLICT(user_id, tag) DO UPDATE SET
                        total_attempts = weak_topics.total_attempts + 1,
                        miss_count = weak_topics.miss_count + ?,
                        last_missed_at = CASE WHEN ? > 0 THEN ? ELSE weak_topics.last_missed_at END
                    """,
                    [uid, tag, label_vi, miss_inc, now_str, miss_inc, miss_inc, now_str],
                )
            )
            item_results.append(
                {
                    "id": qid,
                    "user_answer": user_ans,
                    "correct_answer": expected,
                    "is_correct": is_correct,
                    "points": points, "possible": possible,
                    "topic_tag": tag,
                    "explanation_vi": q.get("explanation_vi", ""),
                    "evidence_id": q.get("evidence_id", ""),
                }
            )
        max_score = float(sum(item["possible"] for item in item_results))
        raw_score = float(correct_count)
        converted = round(raw_score / max_score * 10, 2) if exam_type == "SCHOOL" else None
        assessment_status = "raw_partial_ungraded" if productive_qs else "raw"
    elif skill.lower() == "writing":
        if payload.ai_score is not None and not 0 <= payload.ai_score <= 9:
            raise HTTPException(status_code=422, detail="Invalid estimated writing band")
        effective_ai_score = payload.ai_score if (payload.ai_score is not None and payload.ai_score > 0) else None
        graded_w = _grade_writing_with_rubric(
            exam_type=exam_type,
            skill=skill,
            questions=questions if isinstance(questions, list) else [],
            answers=payload.answers,
            notes=payload.notes,
            ai_score=effective_ai_score,
        )
        item_results = graded_w["item_results"]
        raw_score = graded_w["score_raw"]
        max_score = graded_w["max_score"]
        converted = graded_w["score_converted"]
        assessment_status = graded_w["assessment_status"]
        rubric_feedback = graded_w["rubric_feedback"]
    else:
        raw_score = max_score = converted = None
        has_any_response = bool(payload.notes.strip() or any(str(v).strip() for v in payload.answers.values()))
        if skill.lower() == "speaking":
            assessment_status = "pending_evaluation" if has_any_response else "ungraded_missing_recording"
        else:
            assessment_status = "ungraded" if has_any_response else "unanswered"
        if not is_writing_pair and skill.lower() == "writing" and exam_type == "IELTS" and payload.notes.strip() and payload.ai_score is not None:
            if not 0 <= payload.ai_score <= 9:
                raise HTTPException(status_code=422, detail="Invalid estimated writing band")
            converted = payload.ai_score
            assessment_status = "ai_estimate"

    assessment = {"score_raw": raw_score, "max_score": max_score, "score_converted": converted,
                  "assessment_status": assessment_status}
    details = {"assessment": assessment, "item_results": item_results, "rubric_feedback": rubric_feedback,
               "notes": payload.notes, "answers": payload.answers, "merged_exam_ids": payload.merged_exam_ids}
    if weak_stmts:
        await cloud_db.execute_batch(weak_stmts)

    await cloud_db.execute(
        """
        INSERT INTO exam_attempts(user_id, exam_id, exam_type, skill, score_raw, score_converted, max_score, duration_sec, details_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        # Legacy numeric columns are NOT NULL. Keep canonical nullable values in details.
        (uid, exam_id, exam_type, skill, raw_score if raw_score is not None else -1,
         converted if converted is not None else -1, max_score or 0, max(0, payload.duration_sec),
         json.dumps(details, ensure_ascii=False)),
    )
    if payload.attempt_id:
        now_sub = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        stored_result = json.dumps(
            {
                "exam_type": exam_type,
                "skill": skill,
                **assessment,
                "item_results": item_results,
                "rubric_feedback": rubric_feedback,
            },
            ensure_ascii=False,
        )
        await cloud_db.execute(
            """
            INSERT INTO exam_sessions(attempt_id, user_id, exam_id, merged_exam_ids_json, status, remaining_sec, started_at, submitted_at, updated_at, result_json)
            VALUES (?, ?, ?, ?, 'submitted', 0, ?, ?, ?, ?)
            ON CONFLICT(attempt_id) DO UPDATE SET
                status = 'submitted',
                submitted_at = excluded.submitted_at,
                updated_at = excluded.updated_at,
                result_json = excluded.result_json
            WHERE exam_sessions.user_id = excluded.user_id
            """,
            (
                payload.attempt_id,
                uid,
                exam_id,
                json.dumps(payload.merged_exam_ids or []),
                now_sub,
                now_sub,
                now_sub,
                stored_result,
            ),
        )
    mins = max(2, round(payload.duration_sec / 60))
    profile = await cloud_db.record_study_and_xp(uid, skill=f"{exam_type.lower()}_{skill.lower()}", minutes_spent=mins, xp_earned=50)
    weak = await cloud_db.query_all("SELECT * FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC", (uid,))
    return {
        "ok": True,
        "exam_id": exam_id,
        "exam_type": exam_type,
        "skill": skill,
        **assessment,
        "item_results": item_results,
        "rubric_feedback": rubric_feedback,
        "weak_topics": weak,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


# ---------------------------------------------------------------------------
# Immersion Suite: Storybooks (80+), Podcasts (100+), Reels & Songs (30+)
# ---------------------------------------------------------------------------
def _story_db_files_sig() -> tuple[Any, ...]:
    now = time.monotonic()
    cached_sig = _STORIES_CATALOG_CACHE.get("sig")
    if cached_sig is not None and (now - float(_STORIES_CATALOG_CACHE.get("sig_checked_at") or 0.0)) < _CATALOG_SIG_TTL_S:
        return cached_sig
    sig_parts: list[Any] = []
    for fname in ("omni_english.db", "ultra_exam_bank.sqlite"):
        p = PROJECT_ROOT / "data" / fname
        try:
            st = p.stat()
            sig_parts.append((fname, st.st_mtime_ns, st.st_size))
        except OSError:
            sig_parts.append((fname, 0, 0))
    sig_tuple = tuple(sig_parts)
    _STORIES_CATALOG_CACHE["sig_checked_at"] = now
    return sig_tuple


def _get_stories_catalog_cached() -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    sig = _story_db_files_sig()
    with _STORIES_CATALOG_LOCK:
        if _STORIES_CATALOG_CACHE["sig"] == sig and (_STORIES_CATALOG_CACHE["verified"] or _STORIES_CATALOG_CACHE["legacy"]):
            return _STORIES_CATALOG_CACHE["verified"], _STORIES_CATALOG_CACHE["legacy"]
    return None


def _get_stories_catalog(conn: sqlite3.Connection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sig = _story_db_files_sig()
    with _STORIES_CATALOG_LOCK:
        if _STORIES_CATALOG_CACHE["sig"] == sig and (_STORIES_CATALOG_CACHE["verified"] or _STORIES_CATALOG_CACHE["legacy"]):
            return _STORIES_CATALOG_CACHE["verified"], _STORIES_CATALOG_CACHE["legacy"]

    verified_items: list[dict[str, Any]] = []
    try:
        uconn = _open_ultra_ro()
        try:
            if _ro_table_exists(uconn, "v5_verified_stories"):
                cols_info = {c[1] for c in uconn.execute("PRAGMA table_info(v5_verified_stories)").fetchall()}
                art_col = ", artwork_url" if "artwork_url" in cols_info else ""
                for r in uconn.execute(
                    f"SELECT id, slug, title, title_vi, cefr, category, cover_emoji, summary_vi, word_count, created_at{art_col} FROM v5_verified_stories ORDER BY id ASC"
                ).fetchall():
                    d = dict(r)
                    d["verified_v5"] = True
                    verified_items.append(d)
        finally:
            uconn.close()
    except Exception:
        pass

    legacy_items: list[dict[str, Any]] = []
    if _ro_table_exists(conn, "storybooks"):
        rows = conn.execute(
            "SELECT id, slug, title, title_vi, cefr, category, cover_emoji, summary_vi, word_count, created_at FROM storybooks ORDER BY id ASC"
        ).fetchall()
        legacy_items = [dict(r) for r in rows]

    with _STORIES_CATALOG_LOCK:
        _STORIES_CATALOG_CACHE["sig"] = sig
        _STORIES_CATALOG_CACHE["verified"] = verified_items
        _STORIES_CATALOG_CACHE["legacy"] = legacy_items
    return verified_items, legacy_items


@app.get("/api/immersion/stories")
async def list_stories(
    request: Request,
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    category: str = Query("", max_length=50),
    q: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
) -> Response:
    eff_cefr = (cefr or level).strip().upper()
    cat_q = category.strip().lower()
    text_q = q.strip().lower()

    cached_stories = _get_stories_catalog_cached()
    if cached_stories is None:
        cached_stories = await run_ro_db(_get_stories_catalog)
    raw_verified, raw_legacy = cached_stories

    def _matches(d: dict[str, Any]) -> bool:
        if eff_cefr in CEFR_LEVELS and str(d.get("cefr", "")).upper() != eff_cefr:
            return False
        if cat_q and cat_q not in str(d.get("category", "")).lower():
            return False
        if text_q and text_q not in (str(d.get("title", "")) + str(d.get("title_vi", "")) + str(d.get("summary_vi", ""))).lower():
            return False
        return True

    verified_items = [dict(d) for d in raw_verified if _matches(d)]
    legacy_items = [dict(d) for d in raw_legacy if _matches(d)]
    combined = verified_items + legacy_items
    total = len(combined)
    offset = (page - 1) * limit
    payload_out = {
        "stories": combined[offset : offset + limit],
        "total": total,
        "verified_count": len(verified_items),
        "page": page,
        "total_pages": max(1, (total + limit - 1) // limit),
    }
    raw_bytes = json.dumps(payload_out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = f'W/"{hashlib.sha256(raw_bytes).hexdigest()[:16]}"'
    cache_hdr = "public, max-age=120, s-maxage=600, stale-while-revalidate=600"
    if (request.headers.get("if-none-match") or "").strip() == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_hdr})
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": cache_hdr},
    )


@app.get("/api/immersion/stories/{story_id}")
async def get_story_detail(story_id: int, request: Request) -> Response:
    sig = _story_db_files_sig()
    cache_key = (int(story_id), sig)
    story: dict[str, Any] | None = None
    with _STORY_DETAIL_LOCK:
        hit = _STORY_DETAIL_CACHE.get(cache_key)
        if hit is not None:
            _STORY_DETAIL_CACHE.move_to_end(cache_key)
            story = hit

    if story is None:
        def _q_verified() -> dict[str, Any] | None:
            try:
                uconn = _open_ultra_ro()
                try:
                    if _ro_table_exists(uconn, "v5_verified_stories"):
                        row = uconn.execute("SELECT * FROM v5_verified_stories WHERE id = ?", (story_id,)).fetchone()
                        if row:
                            item = dict(row)
                            item["chapters"] = json.loads(item.pop("chapters_json", "[]") or "[]")
                            item["verified_v5"] = True
                            return item
                finally:
                    uconn.close()
            except Exception:
                return None
            return None

        story = await asyncio.to_thread(_q_verified)
        if story is None:
            def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
                if not _ro_table_exists(conn, "storybooks"):
                    return None
                row = conn.execute("SELECT * FROM storybooks WHERE id = ?", (story_id,)).fetchone()
                if not row:
                    return None
                item = dict(row)
                item["chapters"] = json.loads(item.pop("chapters_json", "[]") or "[]")
                return item

            story = await run_ro_db(_q)
        if not story:
            raise HTTPException(status_code=404, detail="Storybook not found")
        with _STORY_DETAIL_LOCK:
            _STORY_DETAIL_CACHE[cache_key] = story
            _STORY_DETAIL_CACHE.move_to_end(cache_key)
            while len(_STORY_DETAIL_CACHE) > _MAX_STORY_DETAIL_CACHE:
                _STORY_DETAIL_CACHE.popitem(last=False)

    raw_bytes = json.dumps({"story": story}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = f'W/"{hashlib.sha256(raw_bytes).hexdigest()[:16]}"'
    cache_hdr = "public, max-age=300, s-maxage=1800, stale-while-revalidate=600"
    if (request.headers.get("if-none-match") or "").strip() == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_hdr})
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": cache_hdr},
    )


@app.get("/api/immersion/podcasts")
async def list_podcasts(
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    topic: str = Query("", max_length=50),
    category: str = Query("", max_length=50),
    q: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=120),
) -> dict[str, Any]:
    eff_cefr = (cefr or level).strip().upper()
    eff_topic = (topic or category).strip()

    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        if not _ro_table_exists(conn, "podcasts"):
            return {"podcasts": [], "total": 0, "page": page, "total_pages": 1}
        where = ["1=1"]
        params: list[Any] = []
        if eff_cefr in CEFR_LEVELS:
            where.append("cefr = ? COLLATE NOCASE")
            params.append(eff_cefr)
        if eff_topic and eff_topic.lower() != "all":
            tlike = f"%{eff_topic.lower()}%"
            where.append("(lower(topic_vi) LIKE ? OR lower(title) LIKE ? OR lower(host_a) LIKE ? OR lower(host_b) LIKE ?)")
            params.extend([tlike, tlike, tlike, tlike])
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR topic_vi LIKE ?)")
            params.extend([like, like])
        where_sql = " AND ".join(where)
        total = int(conn.execute(f"SELECT COUNT(*) FROM podcasts WHERE {where_sql}", params).fetchone()[0])
        offset = (page - 1) * limit
        rows = conn.execute(
            f"SELECT id, slug, title, topic_vi, cefr, duration_sec, host_a, host_b FROM podcasts WHERE {where_sql} ORDER BY id ASC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return {"podcasts": [dict(r) for r in rows], "total": total, "page": page, "total_pages": max(1, (total + limit - 1) // limit)}

    return await run_ro_db(_q)


@app.get("/api/immersion/podcasts/{podcast_id}")
async def get_podcast_detail(podcast_id: int) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if not _ro_table_exists(conn, "podcasts"):
            return None
        row = conn.execute("SELECT * FROM podcasts WHERE id = ?", (podcast_id,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["transcript"] = json.loads(item.pop("transcript_json", "[]") or "[]")
        item["vocab_highlights"] = json.loads(item.pop("vocab_highlights_json", "[]") or "[]")
        return item

    pod = await run_ro_db(_q)
    if not pod:
        raise HTTPException(status_code=404, detail="Podcast episode not found")
    return {"podcast": pod}


@app.get("/api/study-guides")
async def list_study_guides(
    category: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    eff_cefr = (cefr or level).strip().upper()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        if not _ro_table_exists(conn, "study_guides"):
            return []
        where = ["1=1"]
        params: list[Any] = []
        if category.strip():
            where.append("lower(category) = ?")
            params.append(category.strip().lower())
        if eff_cefr in CEFR_LEVELS:
            where.append("upper(cefr) = ?")
            params.append(eff_cefr)
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR summary_vi LIKE ? OR content_json LIKE ?)")
            params.extend([like, like, like])
        rows = conn.execute(
            f"SELECT id, slug, category, cefr, title, summary_vi, content_json, COALESCE(drill_questions_json, '[]') AS drill_questions_json FROM study_guides WHERE {' AND '.join(where)} ORDER BY id ASC",
            params,
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["sections"] = json.loads(d.pop("content_json", "[]") or "[]")
            drills = json.loads(d.pop("drill_questions_json", "[]") or "[]")
            d["drill_count"] = len(drills) if isinstance(drills, list) else 0
            out.append(d)
        return out

    guides = await run_ro_db(_q)
    return {"guides": guides, "total": len(guides)}


@app.get("/api/study-guides/{guide_id}")
async def get_study_guide_detail(guide_id: str) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if not _ro_table_exists(conn, "study_guides"):
            return None
        key = guide_id.strip()
        if key.isdigit():
            row = conn.execute("SELECT * FROM study_guides WHERE id = ?", (int(key),)).fetchone()
        else:
            row = conn.execute("SELECT * FROM study_guides WHERE slug = ?", (key,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["sections"] = json.loads(d.pop("content_json", "[]") or "[]")
        drills = json.loads(d.pop("drill_questions_json", "[]") or "[]")
        d["drill_questions"] = drills if isinstance(drills, list) else []
        d["drill_count"] = len(d["drill_questions"])
        return d

    guide = await run_ro_db(_q)
    if not guide:
        raise HTTPException(status_code=404, detail="Study guide not found")
    return {"guide": guide}


def _parse_grade_filter(grade: str) -> tuple[str, int | None]:
    g = (grade or "").strip().upper()
    if g in ("PK3", "PK4", "PK5"):
        return g, {"PK3": -3, "PK4": -2, "PK5": -1}[g]
    if g.startswith("G") and g[1:].isdigit():
        num = int(g[1:])
        return f"G{num:02d}", num
    if g.isdigit():
        num = int(g)
        return f"G{num:02d}", num
    return "", None


@app.get("/api/resources/library")
async def get_resources_library(
    grade: str = Query("", max_length=16),
    skill: str = Query("", max_length=32),
    exam: str = Query("", max_length=32),
    kind: str = Query("", max_length=32),
    access_mode: str = Query("", max_length=40),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    grade_id, grade_num = _parse_grade_filter(grade)
    sk = (skill or "").strip().lower()
    ex = (exam or "").strip().lower()
    kd = (kind or "").strip().lower()
    am = (access_mode or "").strip().lower()
    query = (q or "").strip().lower()

    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        if not _ro_table_exists(conn, "source_catalog"):
            return {"catalog": [], "outlines": [], "lessons": [], "practice_groups": [], "policies": {}, "summary": {}}

        media_by_id: dict[str, dict[str, Any]] = {}
        if _ro_table_exists(conn, "v05_media"):
            for mr in conn.execute("SELECT id, data_json, local_url, sha256, file_exists, disclosure FROM v05_media").fetchall():
                md = json.loads(mr["data_json"] or "{}")
                media_by_id[mr["id"]] = {
                    "id": mr["id"],
                    "local_url": mr["local_url"],
                    "credit": md.get("credit", ""),
                    "license": md.get("license", ""),
                    "source": md.get("source", ""),
                    "sha256": mr["sha256"],
                    "file_exists": bool(mr["file_exists"]),
                    "disclosure": mr["disclosure"],
                }

        # 1. Source catalog filtering
        sc_where = ["1=1"]
        sc_params: list[Any] = []
        if grade_id and _ro_table_exists(conn, "grade_source_map"):
            sc_where.append("id IN (SELECT source_id FROM grade_source_map WHERE grade_id = ?)")
            sc_params.append(grade_id)
        if sk:
            sc_where.append("lower(skills_json) LIKE ?")
            sc_params.append(f'%"{sk}"%')
        if ex:
            sc_where.append("(lower(id) LIKE ? OR lower(parent_id) = ? OR lower(title) LIKE ?)")
            sc_params.extend([f"%{ex}%", ex, f"%{ex}%"])
        if kd:
            sc_where.append("lower(kind) = ?")
            sc_params.append(kd)
        if am:
            sc_where.append("lower(access_mode) = ?")
            sc_params.append(am)
        if query:
            like = f"%{query}%"
            sc_where.append("(lower(title) LIKE ? OR lower(url) LIKE ? OR lower(notes) LIKE ? OR lower(license_hint) LIKE ?)")
            sc_params.extend([like, like, like, like])

        sc_rows = conn.execute(
            f"SELECT * FROM source_catalog WHERE {' AND '.join(sc_where)} ORDER BY id ASC",
            sc_params,
        ).fetchall()
        catalog = []
        for r in sc_rows:
            d = dict(r)
            d["skills"] = json.loads(d.pop("skills_json", "[]") or "[]")
            d["is_downloaded"] = d.get("download_status") == "downloaded"
            d["is_collection"] = d.get("kind") in ("collection", "directory")
            catalog.append(d)

        # 2. Curriculum outline-only units
        cu_where = ["1=1"]
        cu_params: list[Any] = []
        if grade_id:
            cu_where.append("grade_id = ?")
            cu_params.append(grade_id)
        if sk:
            cu_where.append("lower(skills_json) LIKE ?")
            cu_params.append(f'%"{sk}"%')
        if query:
            like = f"%{query}%"
            cu_where.append("(lower(topic) LIKE ? OR lower(language_focus) LIKE ? OR lower(outcome) LIKE ?)")
            cu_params.extend([like, like, like])
        outlines = []
        for r in conn.execute(
            f"SELECT * FROM curriculum_units_v05 WHERE {' AND '.join(cu_where)} ORDER BY grade_id ASC, sequence ASC",
            cu_params,
        ).fetchall():
            d = dict(r)
            d["skills"] = json.loads(d.pop("skills_json", "[]") or "[]")
            d["source_ids"] = json.loads(d.pop("source_ids_json", "[]") or "[]")
            outlines.append(d)

        # 3. Real verified v0.4 lessons
        ls_where = ["1=1"]
        ls_params: list[Any] = []
        if grade_id:
            ls_where.append("level_id = ?")
            ls_params.append(grade_id)
        if query:
            ls_where.append("lower(topic) LIKE ?")
            ls_params.append(f"%{query}%")
        lessons = []
        if _ro_table_exists(conn, "v05_lessons"):
            for r in conn.execute(
                f"SELECT * FROM v05_lessons WHERE {' AND '.join(ls_where)} ORDER BY id ASC",
                ls_params,
            ).fetchall():
                d = json.loads(r["data_json"] or "{}")
                pid = d.get("photo_id")
                lessons.append(
                    {
                        "id": r["id"],
                        "level_id": r["level_id"],
                        "topic": r["topic"],
                        "audio_url": r["audio_url"],
                        "synthetic_audio": bool(r["audio_url"]),
                        "audio_disclosure": "Audio tổng hợp (Synthetic TTS — không phải băng thi chính thức)",
                        "photo": media_by_id.get(pid) if pid else None,
                        "vocabulary": d.get("vocabulary") or [],
                        "grammar": d.get("grammar") or {},
                        "reading": d.get("reading") or {},
                        "listening": d.get("listening") or {},
                        "release_status": d.get("release_status", ""),
                        "calibrated": bool(d.get("calibrated", False)),
                    }
                )

        # 4. Verified v0.4 practice groups
        pg_where = ["1=1"]
        pg_params: list[Any] = []
        if ex:
            pg_where.append("lower(exam) LIKE ?")
            pg_params.append(f"%{ex}%")
        if sk:
            pg_where.append("lower(skill) = ?")
            pg_params.append(sk)
        if query:
            pg_where.append("(lower(id) LIKE ? OR lower(data_json) LIKE ?)")
            pg_params.extend([f"%{query}%", f"%{query}%"])
        practice_groups = []
        if _ro_table_exists(conn, "v05_practice_groups"):
            for r in conn.execute(
                f"""
                SELECT g.*, (SELECT COUNT(*) FROM v05_practice_items i WHERE i.group_id = g.id) AS item_count
                FROM v05_practice_groups g
                WHERE {' AND '.join(pg_where)}
                ORDER BY g.exam ASC, g.skill ASC, g.part ASC
                """,
                pg_params,
            ).fetchall():
                d = json.loads(r["data_json"] or "{}")
                pid = d.get("photo_id")
                practice_groups.append(
                    {
                        "id": r["id"],
                        "exam": r["exam"],
                        "skill": r["skill"],
                        "part": r["part"],
                        "item_count": int(r["item_count"] or 0),
                        "difficulty_hint": d.get("difficulty_hint", ""),
                        "official_exam": bool(d.get("official_exam", False)),
                        "calibrated": bool(d.get("calibrated", False)),
                        "release_status": d.get("release_status", ""),
                        "audio_url": r["audio_url"],
                        "synthetic_audio": bool(r["audio_url"]),
                        "photo": media_by_id.get(pid) if pid else None,
                    }
                )

        # 5. Live SQL summary counts + scoring policies
        scoring = {}
        if _ro_table_exists(conn, "v05_scoring_policy"):
            for sr in conn.execute("SELECT exam, data_json FROM v05_scoring_policy").fetchall():
                scoring[sr["exam"]] = json.loads(sr["data_json"] or "{}")
        import_pol = {}
        if _ro_table_exists(conn, "v05_import_policy"):
            import_pol = {ir["key"]: ir["value"] for ir in conn.execute("SELECT key, value FROM v05_import_policy").fetchall()}

        summary = {
            "source_catalog": int(conn.execute("SELECT COUNT(*) FROM source_catalog").fetchone()[0]),
            "curriculum_units_v05": int(conn.execute("SELECT COUNT(*) FROM curriculum_units_v05").fetchone()[0]),
            "grade_source_map": int(conn.execute("SELECT COUNT(*) FROM grade_source_map").fetchone()[0]),
            "v05_lessons": int(conn.execute("SELECT COUNT(*) FROM v05_lessons").fetchone()[0]) if _ro_table_exists(conn, "v05_lessons") else 0,
            "v05_practice_groups": int(conn.execute("SELECT COUNT(*) FROM v05_practice_groups").fetchone()[0]) if _ro_table_exists(conn, "v05_practice_groups") else 0,
            "v05_practice_items": int(conn.execute("SELECT COUNT(*) FROM v05_practice_items").fetchone()[0]) if _ro_table_exists(conn, "v05_practice_items") else 0,
            "v05_media": int(conn.execute("SELECT COUNT(*) FROM v05_media").fetchone()[0]) if _ro_table_exists(conn, "v05_media") else 0,
            "missing_media": int(conn.execute("SELECT COUNT(*) FROM v05_media WHERE file_exists = 0").fetchone()[0]) if _ro_table_exists(conn, "v05_media") else 0,
            "quarantine_count": int(conn.execute("SELECT COUNT(*) FROM v05_quarantine").fetchone()[0]) if _ro_table_exists(conn, "v05_quarantine") else 0,
            "access_modes": {
                r["access_mode"]: int(r["cnt"])
                for r in conn.execute("SELECT access_mode, COUNT(*) AS cnt FROM source_catalog GROUP BY access_mode").fetchall()
            },
        }
        return {
            "catalog": catalog,
            "outlines": outlines,
            "lessons": lessons,
            "practice_groups": practice_groups,
            "policies": {"scoring": scoring, "import": import_pol},
            "summary": summary,
        }

    return await run_ro_db(_q)


@app.get("/api/resources/practice/{group_id}")
async def get_v05_practice_detail(group_id: str) -> dict[str, Any]:
    gid = group_id.strip()

    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if not _ro_table_exists(conn, "v05_practice_groups"):
            return None
        row = conn.execute("SELECT * FROM v05_practice_groups WHERE id = ?", (gid,)).fetchone()
        if not row:
            return None
        d = json.loads(row["data_json"] or "{}")
        items = []
        for ir in conn.execute("SELECT * FROM v05_practice_items WHERE group_id = ? ORDER BY id ASC", (gid,)).fetchall():
            id_json = json.loads(ir["data_json"] or "{}")
            ans = json.loads(ir["answer_json"] or "null")
            items.append(
                {
                    "id": ir["id"],
                    "type": ir["type"],
                    "prompt": ir["prompt"],
                    "options": id_json.get("options") or [],
                    "accepted_answers": id_json.get("accepted_answers") or ([ans] if ans is not None else []),
                    "answer": ans,
                    "explanation_vi": id_json.get("explanation_vi") or "",
                }
            )
        photo = None
        if d.get("photo_id") and _ro_table_exists(conn, "v05_media"):
            mr = conn.execute("SELECT local_url, data_json, sha256 FROM v05_media WHERE id = ?", (d["photo_id"],)).fetchone()
            if mr:
                md = json.loads(mr["data_json"] or "{}")
                photo = {"local_url": mr["local_url"], "credit": md.get("credit", ""), "license": md.get("license", ""), "source": md.get("source", ""), "sha256": mr["sha256"]}
        return {
            "id": row["id"],
            "exam": row["exam"],
            "skill": row["skill"],
            "part": row["part"],
            "official_exam": bool(d.get("official_exam", False)),
            "calibrated": bool(d.get("calibrated", False)),
            "stimulus": d.get("stimulus") or {},
            "audio_text": d.get("audio_text") or "",
            "audio_url": row["audio_url"],
            "synthetic_audio": bool(row["audio_url"]),
            "audio_disclosure": "Audio tổng hợp từ transcript gốc (Synthetic TTS — không phải băng thi chính thức)",
            "photo": photo,
            "items": items,
        }

    detail = await run_ro_db(_q)
    if not detail:
        raise HTTPException(status_code=404, detail="Practice group not found")
    return {"group": detail}


def _load_verified_k12_overlay() -> dict[str, dict[str, Any]]:
    uc_db = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
    if not uc_db.exists():
        return {}
    conn = sqlite3.connect(f"file:{uc_db.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        has_tbl = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='k12_verified_units'"
        ).fetchone()
        if not has_tbl:
            return {}
        return {str(r["slug"]): dict(r) for r in conn.execute("SELECT * FROM k12_verified_units").fetchall()}
    finally:
        conn.close()


@app.get("/api/k12/curriculum")
async def list_k12_curriculum(
    stage: str = Query("", max_length=32),
    grade: int = Query(-1, ge=-1, le=12),
    unit: int = Query(0, ge=0, le=30),
) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        overlay = _load_verified_k12_overlay()
        lessons: list[dict[str, Any]] = []
        if _ro_table_exists(conn, "k12_units"):
            where = ["1=1"]
            params: list[Any] = []
            if stage.strip():
                where.append("lower(u.stage) = ?")
                params.append(stage.strip().lower())
            if grade >= 0:
                where.append("u.grade_num = ?")
                params.append(grade)
            if unit > 0:
                where.append("u.unit_num = ?")
                params.append(unit)

            rows = conn.execute(
                f"""
                SELECT u.id, u.slug, u.stage, u.grade_num, u.grade_label, u.unit_num, u.cefr, u.title, u.title_vi, u.badge
                FROM k12_units u
                WHERE {' AND '.join(where)}
                ORDER BY u.grade_num ASC, u.unit_num ASC, u.id ASC
                """,
                params,
            ).fetchall()

            # Preload counts & preview vocab in bulk for legacy fallback rows only when needed
            for r in rows:
                d = dict(r)
                ov = overlay.get(d["slug"])
                if ov:
                    v_list = json.loads(ov.get("vocab_json") or "[]")
                    g_list = json.loads(ov.get("grammar_json") or "[]")
                    q_list = json.loads(ov.get("quiz_json") or "[]")
                    sec_obj = json.loads(ov.get("sections_json") or "{}")
                    sd = sec_obj.get("study_doc") or {}
                    d["title"] = ov["title"]
                    d["title_vi"] = ov["title_vi"]
                    d["cefr"] = ov["cefr"]
                    d["badge"] = ov.get("badge") or "Global Success Aligned · Verified V4.7"
                    d["review_state"] = ov.get("review_state", "published")
                    d["vocab_count"] = len(v_list)
                    d["grammar_count"] = len(g_list)
                    d["quiz_count"] = len(q_list)
                    d["study_doc_ready"] = bool(isinstance(sd, dict) and len(sd) > 0)
                    d["vocab"] = [
                        {"word": v.get("word"), "ipa": v.get("ipa"), "vi": v.get("meaning_vi"), "emoji": v.get("emoji")}
                        for v in v_list[:6]
                    ]
                    d["content"] = {"badge": d["badge"], "phonics": sec_obj.get("phonics")}
                    d["quiz"] = []
                    lessons.append(d)
                    continue

                d["vocab_count"] = 0
                d["grammar_count"] = 0
                d["quiz_count"] = 0
                d["study_doc_ready"] = False
                d["vocab"] = []
                d["content"] = {"badge": d.get("badge", "")}
                d["quiz"] = []
                lessons.append(d)

        school_exams = []
        if _ro_table_exists(conn, "exam_sets"):
            erows = conn.execute(
                """SELECT id, slug, title, subtitle_vi, duration_mins, difficulty_label, COALESCE(cefr, '') AS cefr
                   FROM exam_sets
                   WHERE exam_type='SCHOOL'
                     AND COALESCE(json_extract(content_json, '$.quarantined'), 0) <> 1
                     AND COALESCE(json_extract(content_json, '$.quarantined_v52'), 0) <> 1
                     AND COALESCE(review_state, 'verified') = 'verified'
                   ORDER BY id DESC LIMIT 100"""
            ).fetchall()
            school_exams = [dict(e) for e in erows]
        return {"lessons": lessons, "school_exams": school_exams, "total": len(lessons)}

    return await run_ro_db(_q)


@app.get("/api/k12/semesters")
async def list_k12_semesters(
    grade: int = Query(-1, ge=-1, le=12),
    semester: str = Query("", max_length=16),
) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        if not _ro_table_exists(conn, "k12_semester_guides"):
            return {"semesters": [], "total": 0}
        where = ["1=1"]
        params: list[Any] = []
        if grade >= 1:
            where.append("grade_num = ?")
            params.append(grade)
        if semester.strip():
            where.append("upper(semester_code) = upper(?)")
            params.append(semester.strip())
        rows = conn.execute(
            f"""
            SELECT id, slug, grade_num, grade_label, semester_code, semester_label, cefr,
                   title_vi, summary_vi, grammar_table_json, word_forms_json, questions_json
            FROM k12_semester_guides
            WHERE {' AND '.join(where)}
            ORDER BY grade_num ASC, id ASC
            """,
            params,
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            gt = json.loads(d.pop("grammar_table_json", "[]") or "[]")
            wf = json.loads(d.pop("word_forms_json", "[]") or "[]")
            qs = json.loads(d.pop("questions_json", "[]") or "[]")
            d["grammar_count"] = len(gt) if isinstance(gt, list) else 0
            d["word_form_count"] = len(wf) if isinstance(wf, list) else 0
            d["question_count"] = len(qs) if isinstance(qs, list) else 0
            items.append(d)
        return {"semesters": items, "total": len(items)}

    return await run_ro_db(_q)


@app.get("/api/k12/semesters/{slug}")
async def get_k12_semester_detail(slug: str) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        if not _ro_table_exists(conn, "k12_semester_guides"):
            return None
        row = conn.execute(
            "SELECT * FROM k12_semester_guides WHERE slug = ?", (slug.strip(),)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["grammar_table"] = json.loads(d.pop("grammar_table_json", "[]") or "[]")
        d["word_forms"] = json.loads(d.pop("word_forms_json", "[]") or "[]")
        d["questions"] = json.loads(d.pop("questions_json", "[]") or "[]")
        d["question_count"] = len(d["questions"]) if isinstance(d["questions"], list) else 0
        return d

    sem = await run_ro_db(_q)
    if not sem:
        raise HTTPException(status_code=404, detail="K12 semester guide not found")
    return {"semester": sem}


@app.get("/api/k12/lesson/{slug}")
async def get_k12_lesson_detail(slug: str) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        clean_slug = slug.strip()
        overlay = _load_verified_k12_overlay()
        ov = overlay.get(clean_slug)
        if ov:
            sections = json.loads(ov.get("sections_json") or "{}")
            reading = json.loads(ov.get("reading_json") or "{}")
            listening = json.loads(ov.get("listening_json") or "{}")
            speaking = json.loads(ov.get("speaking_json") or "{}")
            vocab = json.loads(ov.get("vocab_json") or "[]")
            grammar = json.loads(ov.get("grammar_json") or "[]")
            quiz = json.loads(ov.get("quiz_json") or "[]")
            study_doc = sections.get("study_doc", {}) if isinstance(sections, dict) else {}
            return {
                "slug": ov["slug"],
                "stage": ov["stage"],
                "grade_num": ov["grade_num"],
                "grade_label": ov["grade_label"],
                "unit_num": ov["unit_num"],
                "cefr": ov["cefr"],
                "title": ov["title"],
                "title_vi": ov["title_vi"],
                "badge": ov.get("badge") or "Global Success Aligned · Verified V4.7",
                "review_state": ov.get("review_state", "published"),
                "sections": sections,
                "reading": reading,
                "listening": listening,
                "speaking": speaking,
                "vocab": vocab,
                "grammar": grammar,
                "quiz": quiz,
                "content": {"badge": ov.get("badge", ""), **sections},
                "study_doc": study_doc,
                "question_types": sorted(list({str(q.get("q_type") or "mcq") for q in quiz})),
            }

        if _ro_table_exists(conn, "k12_units"):
            u = conn.execute("SELECT * FROM k12_units WHERE slug = ?", (slug.strip(),)).fetchone()
            if u:
                d = dict(u)
                uid = d["id"]
                d["sections"] = json.loads(d.pop("sections_json", "{}") or "{}")
                d["reading"] = json.loads(d.pop("reading_json", "{}") or "{}")
                d["listening"] = json.loads(d.pop("listening_json", "{}") or "{}")
                d["speaking"] = json.loads(d.pop("speaking_json", "{}") or "{}")
                vrows = conn.execute("SELECT * FROM k12_vocab_items WHERE unit_id = ? ORDER BY id ASC", (uid,)).fetchall()
                grows = conn.execute("SELECT * FROM k12_grammar_lessons WHERE unit_id = ? ORDER BY id ASC", (uid,)).fetchall()
                qrows = conn.execute("SELECT * FROM k12_questions WHERE unit_id = ? ORDER BY id ASC", (uid,)).fetchall()
                d["vocab"] = [{**dict(vr), "vi": vr["meaning_vi"]} for vr in vrows]
                d["grammar"] = [
                    {**dict(gr), "examples": json.loads(gr["examples_json"] or "[]")}
                    for gr in grows
                ]
                d["quiz"] = [
                    {**dict(qr), "options": json.loads(qr["options_json"] or "[]")}
                    for qr in qrows
                ]
                d["content"] = {"badge": d.get("badge", ""), **d["sections"]}
                d["study_doc"] = d["sections"].get("study_doc", {}) if isinstance(d.get("sections"), dict) else {}
                d["question_types"] = sorted(list({str(q.get("q_type") or "mcq") for q in d["quiz"]}))
                return d

        r = conn.execute("SELECT * FROM k12_lessons WHERE slug = ?", (slug.strip(),)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["vocab"] = json.loads(d.pop("vocab_json", "[]") or "[]")
        d["quiz"] = json.loads(d.pop("quiz_json", "[]") or "[]")
        d["content"] = json.loads(d.pop("content_json", "{}") or "{}")
        return d

    lesson = await run_ro_db(_q)
    if not lesson:
        raise HTTPException(status_code=404, detail="K12 lesson not found")
    return {"lesson": lesson}


@app.get("/api/immersion/reels")
async def list_media_reels(
    kind: str = Query("", max_length=20),
    cefr: str = Query("", max_length=10),
    limit: int = Query(50, ge=1, le=100),
) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        if not _ro_table_exists(conn, "media_reels"):
            return []
        where = ["1=1"]
        params: list[Any] = []
        if kind.strip():
            where.append("lower(kind) = ?")
            params.append(kind.strip().lower())
        if cefr and cefr.upper() in CEFR_LEVELS:
            where.append("cefr = ? COLLATE NOCASE")
            params.append(cefr.upper())
        where_sql = " AND ".join(where)
        rows = conn.execute(f"SELECT * FROM media_reels WHERE {where_sql} ORDER BY id ASC LIMIT ?", [*params, limit]).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["lines"] = json.loads(d.pop("lines_json", "[]") or "[]")
            out.append(d)
        return out

    items = await run_ro_db(_q)
    return {"reels": items, "items": items, "count": len(items)}


# ---------------------------------------------------------------------------
# Dashboard & Analytics Overview (Curriculum Read-Only + CloudUserDB)
# ---------------------------------------------------------------------------
@app.get("/api/dashboard")
@app.get("/api/analytics/dashboard")
@app.get("/api/analytics/overview")
async def get_dashboard(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    profile = await cloud_db.ensure_user(uid)
    safe_profile = await _sanitize_user(profile)

    today = date.today().isoformat()
    start_90 = (date.today() - timedelta(days=89)).isoformat()

    today_acts = await cloud_db.query_all(
        "SELECT minutes_spent, cards_reviewed, xp_earned FROM study_activity WHERE user_id = ? AND study_date = ?",
        (uid, today),
    )
    mins_today = sum(int(a.get("minutes_spent") or 0) for a in today_acts)
    cards_today = sum(int(a.get("cards_reviewed") or 0) for a in today_acts)

    today_exam_row = await cloud_db.query_one(
        "SELECT COUNT(*) AS c FROM exam_attempts WHERE user_id = ? AND substr(created_at, 1, 10) = ?",
        (uid, today),
    )
    today_exams = int((today_exam_row or {}).get("c") or 0)

    daily_quests = [
        {"id": "q_srs", "title_vi": "Ôn tập 10 thẻ từ vựng SRS", "progress": min(10, cards_today), "target": 10, "done": cards_today >= 10, "xp": 30},
        {"id": "q_time", "title_vi": "Tập trung học 15 phút (YouTube / IPA / Ngữ pháp)", "progress": min(15, mins_today), "target": 15, "done": mins_today >= 15, "xp": 40},
        {"id": "q_exam", "title_vi": "Hoàn thành 1 bài luyện thi IELTS / TOEIC / Aptis", "progress": min(1, today_exams), "target": 1, "done": today_exams >= 1, "xp": 50},
    ]

    srs_rows = await cloud_db.query_all("SELECT status, COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? GROUP BY status", (uid,))
    status_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
    due_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? AND next_review_date <= ?", (uid, today))
    due_count = int((due_row or {}).get("cnt") or 0)

    act_90 = await cloud_db.query_all(
        "SELECT study_date, minutes_spent, cards_reviewed, xp_earned FROM study_activity WHERE user_id = ? AND study_date >= ?",
        (uid, start_90),
    )
    heat_map: dict[str, dict[str, int]] = {}
    for r in act_90:
        d_s = str(r["study_date"])
        cur = heat_map.setdefault(d_s, {"mins": 0, "cards": 0, "xp": 0})
        cur["mins"] += int(r.get("minutes_spent") or 0)
        cur["cards"] += int(r.get("cards_reviewed") or 0)
        cur["xp"] += int(r.get("xp_earned") or 0)
    heatmap = []
    for i in range(90):
        d_str = (date.today() - timedelta(days=89 - i)).isoformat()
        info = heat_map.get(d_str, {"mins": 0, "cards": 0, "xp": 0})
        xp_v = info["xp"]
        lvl = 0 if xp_v == 0 else (1 if xp_v < 30 else (2 if xp_v < 70 else (3 if xp_v < 130 else 4)))
        heatmap.append({"date": d_str, "minutes": info["mins"], "cards": info["cards"], "xp": xp_v, "level": lvl})

    user_prog = await cloud_db.query_all("SELECT kind, item_key, completed FROM user_progress WHERE user_id = ?", (uid,))
    roadmap_done = {p["item_key"] for p in user_prog if p["kind"] == "roadmap" and int(p["completed"] or 0) == 1}
    grammar_done = {p["item_key"] for p in user_prog if p["kind"] == "grammar" and int(p["completed"] or 0) == 1}
    track_done_ids = {p["item_key"] for p in user_prog if p["kind"] == "track" and int(p["completed"] or 0) == 1}

    attempts = await cloud_db.query_all("SELECT * FROM exam_attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 30", (uid,))
    weak_topics = await cloud_db.query_all("SELECT * FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC, total_attempts DESC", (uid,))

    def _cur_data(conn: sqlite3.Connection) -> dict[str, Any]:
        roadmap = [dict(r) for r in conn.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()]
        featured_youtube = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, video_id, title, channel_name, thumbnail_url, tags, cefr,
                       duration_sec, has_transcript, sentence_count, last_sentence_idx,
                       best_dictation_score, best_shadowing_score
                FROM videos ORDER BY has_transcript DESC, id ASC LIMIT 8
                """
            ).fetchall()
        ]
        exam_titles = {int(r["id"]): r["title"] for r in conn.execute("SELECT id, title FROM exam_sets").fetchall()}
        grammar_list = [dict(r) for r in conn.execute("SELECT id, slug, cefr, title_vi FROM grammar_modules ORDER BY order_num ASC").fetchall()]
        track_skills = {str(r["id"]): r["skill"] for r in conn.execute("SELECT id, skill FROM skill_tracks").fetchall()}

        counts = {
            "vocab": int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]),
            "videos": int(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]),
            "grammar": len(grammar_list),
            "tracks": len(track_skills),
            "exams": conn.execute("SELECT count(*) FROM exam_sets WHERE " + _available_exam_sql(conn)).fetchone()[0],
            "storybooks": int(conn.execute("SELECT COUNT(*) FROM storybooks").fetchone()[0]) if _ro_table_exists(conn, "storybooks") else 0,
            "podcasts": int(conn.execute("SELECT COUNT(*) FROM podcasts").fetchone()[0]) if _ro_table_exists(conn, "podcasts") else 0,
            "media_reels": int(conn.execute("SELECT COUNT(*) FROM media_reels").fetchone()[0]) if _ro_table_exists(conn, "media_reels") else 0,
        }
        return {
            "roadmap": roadmap,
            "featured_youtube": featured_youtube,
            "exam_titles": exam_titles,
            "grammar_list": grammar_list,
            "track_skills": track_skills,
            "counts": counts,
        }

    cur = await run_ro_db(_cur_data, exam_catalog=True)

    for d in cur["roadmap"]:
        d["completed"] = 1 if str(d["day_number"]) in roadmap_done else 0
    for a in attempts:
        details = json.loads(a["details_json"] or "{}")
        if isinstance(details.get("assessment"), dict):
            a.update(details["assessment"])
        elif a["exam_type"] != "SCHOOL":
            # Old attempts did not record calibration or productive-task grading evidence.
            a["score_converted"] = None
            if details.get("item_results"):
                a["assessment_status"] = "raw"
            else:
                a.update(score_raw=None, max_score=None, assessment_status="legacy_unverified")
        a["exam_title"] = cur["exam_titles"].get(int(a.get("exam_id") or 0), f"Exam #{a.get('exam_id')}")

    next_day = next((d for d in cur["roadmap"] if not d["completed"]), cur["roadmap"][0] if cur["roadmap"] else None)
    next_grammar = next((g for g in cur["grammar_list"] if str(g["id"]) not in grammar_done), cur["grammar_list"][0] if cur["grammar_list"] else None)

    wr_done = sum(1 for tid in track_done_ids if cur["track_skills"].get(tid) == "writing")
    sp_done = sum(1 for tid in track_done_ids if cur["track_skills"].get(tid) == "speaking")
    rl_done = sum(1 for tid in track_done_ids if cur["track_skills"].get(tid) in ("reading", "listening"))

    return {
        "profile": safe_profile,
        "cloud_status": cloud_db.get_status(),
        "daily_quests": daily_quests,
        "quests_completed": sum(1 for q in daily_quests if q["done"]),
        "srs_summary": {
            "due_count": due_count,
            "learning": status_map.get("learning", 0),
            "reviewing": status_map.get("reviewing", 0),
            "mastered": status_map.get("mastered", 0),
            "total_cards": sum(status_map.values()),
        },
        "track_summary": {"grammar_done": len(grammar_done), "writing_done": wr_done, "speaking_done": sp_done, "rl_done": rl_done},
        "total_videos": cur["counts"]["videos"],
        "heatmap": heatmap,
        "roadmap": cur["roadmap"],
        "roadmap_completed": sum(1 for d in cur["roadmap"] if d["completed"]),
        "featured_youtube": cur["featured_youtube"],
        "exam_attempts": attempts,
        "weak_topics": weak_topics,
        "counts": cur["counts"],
        "quick_resume": {
            "youtube": cur["featured_youtube"][0] if cur["featured_youtube"] else None,
            "roadmap_day": next_day,
            "grammar": next_grammar,
        },
    }


# ---------------------------------------------------------------------------
# AI Router, Settings & In-RAM Camera OCR
# ---------------------------------------------------------------------------
async def _get_user_settings(user_id: str) -> dict[str, str]:
    settings = dict(DEFAULT_SETTINGS)
    sys_ai = await cloud_db.get_system_setting("ai_config", {}) or {}
    if isinstance(sys_ai, dict):
        for k, v in sys_ai.items():
            if k in DEFAULT_SETTINGS and v is not None:
                settings[k] = str(v)
    rows = await cloud_db.query_all("SELECT key, value FROM app_settings WHERE user_id = ?", (user_id,))
    for r in rows:
        settings[str(r["key"])] = str(r["value"])
    return settings


@app.post("/api/system/self-heal")
async def trigger_self_heal(request: Request) -> dict[str, Any]:
    try:
        from backend.admin_console_routes import require_admin_strict
    except ImportError:
        from admin_console_routes import require_admin_strict
    await require_admin_strict(request)
    return await self_healing.run_self_heal(
        cloud_db,
        audio_engine,
        {"yt": _YT_RAM_CACHE, "lookup": _LOOKUP_RAM_CACHE},
        force_purge=True,
    )


# Bound AI calls per network peer and per worker, including anonymous requests.
_ai_windows = OrderedDict()
_ai_global_window = [0, 0]


@app.middleware("http")
async def limit_ai_calls(request: Request, call_next):
    if request.method == "POST" and request.url.path.startswith("/api/ai/"):
        minute = int(time.monotonic() // 60)
        peer = request.client.host if request.client else "unknown"
        if _ai_global_window[0] != minute:
            _ai_global_window[:] = [minute, 0]
            _ai_windows.clear()
        used = _ai_windows.get(peer, 0)
        if used >= 12 or _ai_global_window[1] >= 120:
            return Response(status_code=429, headers={"Retry-After": str(60 - int(time.monotonic()) % 60)})
        _ai_windows[peer] = used + 1
        _ai_global_window[1] += 1
    return await call_next(request)


@app.post("/api/ai/evaluate")
async def ai_evaluate(payload: AiEvaluatePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)
    answer_text = payload.answer or payload.text
    ctx = dict(payload.context or {})
    ctx.setdefault("task_type", payload.task_type)
    ctx.setdefault("part", payload.part)
    ctx.setdefault("duration_sec", payload.duration_sec)
    ctx.setdefault("model_answer", payload.model_answer)
    res = await ai_engine.evaluate_submission(
        mode=payload.mode,
        prompt=payload.prompt,
        answer=answer_text,
        context=ctx,
        settings=settings,
        db_path=DB_PATH,
    )
    if (
        isinstance(res, dict)
        and float(res.get("band_overall") or 0.0) <= 0.0
        and answer_text.strip()
        and "speaking" not in str(payload.mode or "").lower()
    ):
        task_part = str(payload.part or payload.task_type or "Task 1")
        min_w = 250 if "task 2" in task_part.lower() or "task2" in task_part.lower() else 150
        graded = _grade_writing_with_rubric(
            exam_type="IELTS",
            skill="writing",
            questions=[{"id": "eval1", "part": task_part, "min_words": min_w, "question": payload.prompt}],
            answers={"eval1": answer_text},
            notes="",
        )
        tasks = (graded.get("rubric_feedback") or {}).get("tasks") or []
        if tasks:
            t0 = tasks[0]
            rub = t0.get("rubric") or {}
            errs = t0.get("error_feedback") or []
            res["band_overall"] = float(t0.get("band") or 0.0)
            res["band_ta_tr"] = float(rub.get("TA") or 0.0)
            res["band_cc"] = float(rub.get("CC") or 0.0)
            res["band_lr"] = float(rub.get("LR") or 0.0)
            res["band_gra"] = float(rub.get("GR") or 0.0)
            res["engine"] = "deterministic_rubric"
            res["examiner_summary_vi"] = (graded.get("rubric_feedback") or {}).get("summary_vi") or ""
            res["inline_errors"] = [
                {"matched": e.get("issue", ""), "replacement": "", "explanation_vi": e.get("message_vi", "")}
                for e in errs
                if e.get("issue") != "none"
            ]
    return res


@app.post("/api/ai/check-errors")
async def ai_check_errors(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text") or payload.get("answer") or "")
    style = str(payload.get("target_style") or payload.get("style") or "academic")
    prompt = str(payload.get("prompt") or "")
    return await ai_engine.check_errors(text=text, target_style=style, prompt=prompt, db_path=DB_PATH)


@app.post("/api/ai/mascot-chat")
async def ai_mascot_chat(payload: dict[str, Any]) -> dict[str, Any]:
    message = str(payload.get("message") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Cần nhập tin nhắn cho LUMIX.")
    ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    hist = payload.get("history") if isinstance(payload.get("history"), list) else []
    exam_locked = bool(payload.get("exam_locked") or ctx.get("exam_locked"))
    return await ai_engine.mascot_chat(message=message, screen_context=ctx, history=hist, exam_locked=exam_locked)


def _default_learner_profile() -> dict[str, Any]:
    return {
        "target_cefr": "B1",
        "study_goal": "",
        "weak_topics": [],
        "mistake_notes": [],
        "preferred_variant": "both",
        "updated_at": None,
    }


async def _load_user_ai_profile(uid: str) -> dict[str, Any]:
    rows = await cloud_db.query_all(
        "SELECT value FROM app_settings WHERE user_id = ? AND key = ?",
        (uid, "ai_learner_profile_v1"),
    )
    prof = _default_learner_profile()
    if rows:
        try:
            saved = json.loads(str(rows[0]["value"] or "{}"))
            if isinstance(saved, dict):
                prof.update({k: saved[k] for k in prof if k in saved})
        except Exception:
            pass
    return prof


@app.get("/api/ai/learner-profile")
async def get_ai_learner_profile(request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    if str(uid).startswith("zopa_signed_out"):
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để xem hồ sơ cá nhân hóa AI.")
    prof = await _load_user_ai_profile(uid)
    srs_cnt = 0
    err_cnt = 0
    try:
        srs_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ?", (uid,))
        srs_cnt = int(srs_row["cnt"]) if srs_row else 0
    except Exception:
        srs_cnt = 0
    try:
        err_row = await cloud_db.query_one(
            "SELECT COUNT(*) AS cnt FROM user_error_journal WHERE user_id = ? AND resolved = 0",
            (uid,),
        )
        err_cnt = int(err_row["cnt"]) if err_row else 0
    except Exception:
        err_cnt = 0
    return {
        "ok": True,
        "user_id": uid,
        "profile": prof,
        "srs_cards_count": srs_cnt,
        "unresolved_mistakes_count": err_cnt,
    }


@app.put("/api/ai/learner-profile")
async def update_ai_learner_profile(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    if str(uid).startswith("zopa_signed_out"):
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để cập nhật hồ sơ cá nhân hóa AI.")
    cur = await _load_user_ai_profile(uid)
    if isinstance(payload.get("target_cefr"), str) and payload["target_cefr"].strip():
        cur["target_cefr"] = payload["target_cefr"].strip().upper()[:8]
    if isinstance(payload.get("study_goal"), str):
        cur["study_goal"] = ai_engine.redact_pii(payload["study_goal"].strip()[:300])
    if isinstance(payload.get("weak_topics"), list):
        cur["weak_topics"] = [ai_engine.redact_pii(str(t).strip()[:80]) for t in payload["weak_topics"][:12] if str(t).strip()]
    if isinstance(payload.get("mistake_notes"), list):
        cur["mistake_notes"] = [ai_engine.redact_pii(str(m).strip()[:200]) for m in payload["mistake_notes"][:20] if str(m).strip()]
    if payload.get("preferred_variant") in ("both", "US", "UK"):
        cur["preferred_variant"] = payload["preferred_variant"]
    cur["updated_at"] = datetime.now(timezone.utc).isoformat()
    await cloud_db.execute(
        "INSERT INTO app_settings (user_id, key, value) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
        (uid, "ai_learner_profile_v1", json.dumps(cur, ensure_ascii=False)),
    )
    return {"ok": True, "user_id": uid, "profile": cur}


@app.delete("/api/ai/learner-profile")
async def reset_ai_learner_profile(request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    if str(uid).startswith("zopa_signed_out"):
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để đặt lại hồ sơ cá nhân hóa AI.")
    await cloud_db.execute(
        "DELETE FROM app_settings WHERE user_id = ? AND key = ?",
        (uid, "ai_learner_profile_v1"),
    )
    return {"ok": True, "user_id": uid, "profile": _default_learner_profile(), "reset": True}


@app.post("/api/ai/tutor")
async def ai_hybrid_rag_tutor(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)
    prof = await _load_user_ai_profile(uid)
    question = str(payload.get("question") or payload.get("message") or "").strip()
    cefr = str(payload.get("cefr") or prof.get("target_cefr") or "B1").strip()
    ocr_text = str(payload.get("ocr_text") or "").strip()
    return await ai_engine.tutor_answer(
        question=question,
        cefr=cefr,
        ocr_text=ocr_text,
        history=payload.get("history") if isinstance(payload.get("history"), list) else None,
        learner_profile=prof,
        settings=settings,
    )


@app.post("/api/ai/mascot-voice-stream")
async def ai_mascot_voice_stream(payload: dict[str, Any]) -> StreamingResponse:
    message = str(payload.get("message") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Cần nội dung giọng nói cho LUMIX.")
    ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    hist = payload.get("history") if isinstance(payload.get("history"), list) else []
    exam_locked = bool(payload.get("exam_locked") or ctx.get("exam_locked"))
    return StreamingResponse(
        ai_engine.stream_mascot_voice_chunks(message=message, screen_context=ctx, history=hist, exam_locked=exam_locked),
        media_type="application/x-ndjson",
    )


@app.post("/api/ocr/scan")
async def ocr_scan(
    request: Request,
    file: UploadFile | None = File(None),
    extracted_text: str = Form(""),
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)

    try:
        from backend.ocr_vocab_analyzer import analyze_ocr_text_and_match_vocab
    except ImportError:
        from ocr_vocab_analyzer import analyze_ocr_text_and_match_vocab

    client_text = (extracted_text or "").strip()
    if client_text:
        res: dict[str, Any] = {
            "ok": True,
            "filename": file.filename if file else "camera_ocr.txt",
            "byte_size": len(client_text.encode("utf-8")),
            "ocr_mode": "browser_tesseract_ram",
            "extracted_text": client_text,
            "tokens": [],
            "matched_vocab": [],
            "notice_vi": "",
        }
    else:
        if file is None:
            raise HTTPException(status_code=400, detail="Cần chọn ảnh hoặc cung cấp văn bản OCR.")
        image_bytes = await file.read()  # Pure RAM bytes, zero permanent write
        if len(image_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Ảnh vượt quá giới hạn 10 MB.")
        res = await ai_engine.ocr_extract_bytes(
            image_bytes=image_bytes,
            filename=file.filename or "scan.jpg",
            settings=settings,
        )

    final_text = str(res.get("extracted_text") or "").strip()
    overlay_path = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
    analysis: dict[str, Any] = {
        "sentences": [],
        "tokens": [],
        "matched_vocab": [],
        "dictionary_total_entries": 0,
    }
    if final_text:
        analysis = await run_ro_db(
            lambda conn: analyze_ocr_text_and_match_vocab(
                conn,
                final_text,
                _serialize_vocab,
                overlay_path=overlay_path,
                max_items=80,
            )
        )
    else:
        cnt_row = await run_ro_db(lambda conn: conn.execute("SELECT COUNT(*) FROM vocab").fetchone())
        analysis["dictionary_total_entries"] = int(cnt_row[0]) if cnt_row else 0

    matched_vocab = analysis["matched_vocab"]
    res["tokens"] = analysis["tokens"]
    res["sentences"] = analysis["sentences"]
    res["dictionary_total_entries"] = analysis["dictionary_total_entries"]
    res["matched_vocab"] = matched_vocab
    res["words"] = matched_vocab
    res["matches"] = matched_vocab
    res["text"] = final_text
    res["raw_text"] = final_text
    if final_text:
        res["notice_vi"] = (
            f"Đã phân tích {len(analysis['sentences'])} câu, khớp {len(matched_vocab)} mục từ vựng/cụm từ "
            f"với từ điển ({analysis['dictionary_total_entries']:,} mục thực tế)."
        )
    return res


def _ocr_analyzer_mod():
    try:
        from backend import ocr_vocab_analyzer as mod
    except ImportError:
        import ocr_vocab_analyzer as mod  # type: ignore
    return mod


async def _scanner_ocr_fallback(img_bytes: bytes, filename: str) -> str:
    res = await ai_engine.ocr_extract_bytes(image_bytes=img_bytes, filename=filename)
    return str(res.get("extracted_text") or "").strip()


async def _require_scanner_job(job_id: str, uid: str) -> dict[str, Any]:
    mod = _ocr_analyzer_mod()
    job = await mod.get_streaming_job(cloud_db, job_id, include_text=True)
    if not job or job.get("scope") != "scanner":
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ OCR.")
    if str(job.get("user_id") or "") != uid:
        raise HTTPException(status_code=403, detail="Không có quyền truy cập tác vụ OCR của người dùng khác.")
    return job


@app.post("/api/ocr/jobs/init")
async def ocr_job_init(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    mod = _ocr_analyzer_mod()
    try:
        job = await mod.init_streaming_job(
            cloud_db,
            scope="scanner",
            classroom_id=0,
            user_id=uid,
            filename=str(payload.get("filename") or "document.pdf"),
            total_bytes=int(payload.get("total_bytes") or 0),
            mime_type=str(payload.get("mime_type") or ""),
            chunk_size=int(payload.get("chunk_size") or mod.DEFAULT_UPLOAD_CHUNK_BYTES),
            sha256=str(payload.get("sha256") or ""),
            page_start=int(payload["page_start"]) if payload.get("page_start") is not None else None,
            page_end=int(payload["page_end"]) if payload.get("page_end") is not None else None,
            chapter_title=str(payload.get("chapter_title") or ""),
        )
    except OverflowError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "job": job, "max_upload_bytes": mod.MAX_STREAM_UPLOAD_BYTES}


@app.put("/api/ocr/jobs/{job_id}/chunk")
async def ocr_job_chunk(
    job_id: str,
    request: Request,
    chunk_index: int = Query(0, ge=0),
    offset: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await _require_scanner_job(job_id, uid)
    mod = _ocr_analyzer_mod()
    try:
        job = await mod.stream_chunk_to_job(
            cloud_db,
            job_id=job_id,
            chunk_index=chunk_index,
            offset=offset,
            byte_iter=mod.iter_request_chunk_bytes(request),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OverflowError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    return {"ok": True, "job": job}


@app.post("/api/ocr/jobs/{job_id}/complete")
async def ocr_job_complete(
    job_id: str,
    request: Request,
    payload: dict[str, Any] | None = None,
    wait: bool = Query(False),
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await _require_scanner_job(job_id, uid)
    mod = _ocr_analyzer_mod()
    do_wait = bool(wait or (payload or {}).get("wait"))
    try:
        job = await mod.complete_streaming_job(
            cloud_db,
            job_id=job_id,
            wait=do_wait,
            ocr_callback=_scanner_ocr_fallback,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    matched_vocab: list[dict[str, Any]] = []
    if job.get("status") == "completed" and job.get("extracted_text"):
        overlay_path = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
        analysis = await run_ro_db(
            lambda conn: mod.analyze_ocr_text_and_match_vocab(
                conn,
                str(job["extracted_text"])[:16000],
                _serialize_vocab,
                overlay_path=overlay_path,
                max_items=60,
            )
        )
        matched_vocab = analysis["matched_vocab"]
    return {"ok": True, "job": job, "matched_vocab": matched_vocab}


@app.get("/api/ocr/jobs/{job_id}")
async def ocr_job_status(job_id: str, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    job = await _require_scanner_job(job_id, uid)
    matched_vocab: list[dict[str, Any]] = []
    if job.get("status") == "completed" and job.get("extracted_text"):
        mod = _ocr_analyzer_mod()
        overlay_path = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
        analysis = await run_ro_db(
            lambda conn: mod.analyze_ocr_text_and_match_vocab(
                conn,
                str(job["extracted_text"])[:16000],
                _serialize_vocab,
                overlay_path=overlay_path,
                max_items=60,
            )
        )
        matched_vocab = analysis["matched_vocab"]
    return {"ok": True, "job": job, "matched_vocab": matched_vocab}


@app.post("/api/ocr/jobs/{job_id}/cancel")
async def ocr_job_cancel(job_id: str, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await _require_scanner_job(job_id, uid)
    job = await _ocr_analyzer_mod().cancel_streaming_job(cloud_db, job_id=job_id)
    return {"ok": True, "job": job}


@app.post("/api/ocr/jobs/{job_id}/retry")
async def ocr_job_retry(
    job_id: str,
    request: Request,
    payload: dict[str, Any] | None = None,
    wait: bool = Query(False),
) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await _require_scanner_job(job_id, uid)
    mod = _ocr_analyzer_mod()
    do_wait = bool(wait or (payload or {}).get("wait"))
    job = await mod.retry_streaming_job(
        cloud_db,
        job_id=job_id,
        wait=do_wait,
        ocr_callback=_scanner_ocr_fallback,
    )
    return {"ok": True, "job": job}


@app.post("/api/ocr/analyze-document")
async def ocr_analyze_document(request: Request) -> dict[str, Any]:
    """Optional opt-in document structure & practice exercise generator strictly isolated per user."""
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    body = await request.json() or {}
    mod = _ocr_analyzer_mod()
    text = str(body.get("extracted_text") or body.get("text") or "").strip()
    job_id = str(body.get("job_id") or "").strip()
    if job_id:
        await _require_scanner_job(job_id, uid)
        raw_job = await cloud_db.query_one("SELECT chunks_json, extracted_text FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
        if raw_job:
            try:
                all_chunks = json.loads(raw_job.get("chunks_json") or "[]")
            except Exception:
                all_chunks = []
            ps = int(body["page_start"]) if body.get("page_start") is not None else None
            pe = int(body["page_end"]) if body.get("page_end") is not None else None
            ct = str(body.get("chapter_title") or "").strip()
            ranged = mod.filter_chunks_by_range(all_chunks, page_start=ps, page_end=pe, chapter_title=ct)
            if ranged:
                text = "\n".join(str(c.get("text") or "") for c in ranged if c.get("text"))
            elif not text:
                text = str(raw_job.get("extracted_text") or "").strip()
            await mod.record_job_ai_stages(cloud_db, job_id, ("AI_GENERATE", "VERIFY", "COMPLETE"))

    if not text:
        raise HTTPException(status_code=400, detail="Cần văn bản OCR hợp lệ trước khi phân tích tài liệu.")

    overlay_path = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
    vocab_res = await run_ro_db(
        lambda conn: mod.analyze_ocr_text_and_match_vocab(
            conn,
            text[:24000],
            _serialize_vocab,
            overlay_path=overlay_path,
            max_items=60,
        )
    )
    doc_analysis = mod.analyze_document_structure(text[:24000], vocab_res["matched_vocab"])
    doc_analysis["user_id"] = uid
    doc_analysis["matched_vocab"] = vocab_res["matched_vocab"]
    doc_analysis["matched_vocab_count"] = len(vocab_res["matched_vocab"])
    doc_analysis["dictionary_total_entries"] = vocab_res["dictionary_total_entries"]
    doc_analysis["sentence_count"] = len(vocab_res.get("sentences") or [])
    doc_analysis["word_count"] = len(re.findall(r"[A-Za-zÀ-ỹ0-9'-]+", text))
    return doc_analysis


@app.get("/api/settings")
async def get_settings(request: Request) -> dict[str, Any]:
    try:
        from backend.admin_console_routes import LEARNER_ALLOWED_KEYS
    except ImportError:
        from admin_console_routes import LEARNER_ALLOWED_KEYS

    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)
    safe: dict[str, Any] = {
        k: v for k, v in settings.items() if k in LEARNER_ALLOWED_KEYS
    }
    return {"settings": safe}


@app.post("/api/settings")
async def update_settings(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    try:
        from backend.admin_console_routes import sanitize_learner_settings_payload
    except ImportError:
        from admin_console_routes import sanitize_learner_settings_payload

    uid = resolve_user_id(request)
    user = await cloud_db.ensure_user(uid)
    is_admin = bool(getattr(getattr(request, "state", None), "is_authenticated", False)) and str((user or {}).get("role") or "").lower() == "admin" and uid != "guest"
    clean = sanitize_learner_settings_payload(payload, is_admin=is_admin)
    stmts: list[tuple[str, list[Any]]] = [
        (
            "INSERT INTO app_settings(user_id, key, value) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
            [uid, k, val_str],
        )
        for k, val_str in clean.items()
    ]
    if stmts:
        await cloud_db.execute_batch(stmts)
    return {"ok": True, "saved_keys": list(clean.keys())}


@app.get("/api/ai/ollama-models")
async def get_ollama_models(request: Request, url: str = Query("http://localhost:11434")) -> dict[str, Any]:
    try:
        from backend.admin_console_routes import _is_trusted_local_dev_ollama, require_admin_strict, validate_outbound_url
    except ImportError:
        from admin_console_routes import _is_trusted_local_dev_ollama, require_admin_strict, validate_outbound_url
    await require_admin_strict(request)
    safe_url = validate_outbound_url(url, allow_local_ollama=_is_trusted_local_dev_ollama())
    return await ai_engine.detect_ollama_models(safe_url)


# ---------------------------------------------------------------------------
# WebSockets: Presence, Voice Rooms & Live Vocab Battle
# ---------------------------------------------------------------------------
class RoomHub:
    def __init__(self) -> None:
        self.presence: dict[WebSocket, dict[str, Any]] = {}
        self.voice_rooms: dict[str, dict[WebSocket, dict[str, Any]]] = {}
        self.battle_rooms: dict[str, dict[str, Any]] = {}
        self.catalog_rooms: dict[str, dict[str, Any]] = {
            "ielts-speaking-club": {"room_id": "ielts-speaking-club", "name": "IELTS Speaking 7.5+ Club", "kind": "voice", "topic": "Part 2 & 3 Fluency"},
            "vocab-arena-pro": {"room_id": "vocab-arena-pro", "name": "Đấu trường Từ vựng IELTS/TOEIC", "kind": "battle", "topic": "Speed Synonym & Meaning"},
            "daily-chill-cafe": {"room_id": "daily-chill-cafe", "name": "English Coffee Chat", "kind": "voice", "topic": "Casual Conversation"},
        }

    async def broadcast_presence(self) -> None:
        users = [meta for meta in self.presence.values()]
        msg = json.dumps({"type": "presence", "online_count": len(users), "users": users[:30]}, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(self.presence.keys()):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.presence.pop(ws, None)

    async def broadcast_voice(self, room_id: str, payload: dict[str, Any]) -> None:
        room = self.voice_rooms.get(room_id) or {}
        msg = json.dumps(payload, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(room.keys()):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            room.pop(ws, None)

    def _get_or_create_battle(self, room_id: str) -> dict[str, Any]:
        if room_id not in self.battle_rooms:
            self.battle_rooms[room_id] = {
                "clients": {},  # ws -> {user_id, name, score}
                "active": False,
                "questions": [],
                "q_index": 0,
                "task": None,
            }
        return self.battle_rooms[room_id]

    async def broadcast_battle(self, room_id: str, payload: dict[str, Any]) -> None:
        room = self.battle_rooms.get(room_id)
        if not room:
            return
        msg = json.dumps(payload, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(room["clients"].keys()):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            room["clients"].pop(ws, None)

    def battle_scoreboard(self, room_id: str) -> list[dict[str, Any]]:
        room = self.battle_rooms.get(room_id)
        if not room:
            return []
        return sorted(room["clients"].values(), key=lambda x: x.get("score", 0), reverse=True)


hub = RoomHub()


@app.websocket("/ws/presence")
async def ws_presence(websocket: WebSocket) -> None:
    await websocket.accept()
    uid = _resolve_ws_user_id(websocket)
    anon_name = "Học viên" if not ALLOW_PUBLIC_SOCIAL_FEATURES else (websocket.query_params.get("name") or uid)[:40]
    hub.presence[websocket] = {"user_id": "anon" if not ALLOW_PUBLIC_SOCIAL_FEATURES else uid, "name": anon_name}
    await hub.broadcast_presence()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                if ALLOW_PUBLIC_SOCIAL_FEATURES and isinstance(data, dict) and data.get("name"):
                    hub.presence[websocket]["name"] = str(data["name"])[:40]
                if isinstance(data, dict) and data.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "online_count": len(hub.presence)}))
                    continue
            except Exception:
                pass
            await hub.broadcast_presence()
    except WebSocketDisconnect:
        hub.presence.pop(websocket, None)
        await hub.broadcast_presence()


@app.websocket("/ws/voice/{room_id}")
async def ws_voice_room(websocket: WebSocket, room_id: str) -> None:
    await websocket.accept()
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        try:
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "error",
                        "code": "PUBLIC_SOCIAL_DISABLED",
                        "detail": "Phòng thoại và chat công khai đã tắt để tuân thủ Nghị định 147/2024/NĐ-CP và an toàn trẻ em.",
                    },
                    ensure_ascii=False,
                )
            )
            await websocket.close(code=4403, reason="Public voice/chat rooms disabled")
        except Exception:
            pass
        return
    uid = _resolve_ws_user_id(websocket)
    name = (websocket.query_params.get("name") or uid)[:40]
    room = hub.voice_rooms.setdefault(room_id, {})
    room[websocket] = {"user_id": uid, "name": name, "speaking": False}
    await hub.broadcast_voice(
        room_id,
        {"type": "room_state", "room_id": room_id, "participants": list(room.values())},
    )
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                msg = {"type": "chat", "text": raw}
            mtype = msg.get("type", "chat")
            if mtype == "ptt":
                room[websocket]["speaking"] = bool(msg.get("speaking"))
                await hub.broadcast_voice(
                    room_id,
                    {"type": "room_state", "room_id": room_id, "participants": list(room.values())},
                )
            else:
                await hub.broadcast_voice(
                    room_id,
                    {
                        "type": mtype,
                        "room_id": room_id,
                        "user_id": uid,
                        "name": name,
                        "text": msg.get("text", ""),
                        "audio_b64": msg.get("audio_b64", ""),
                        "ts": int(time.time()),
                    },
                )
    except WebSocketDisconnect:
        room.pop(websocket, None)
        await hub.broadcast_voice(
            room_id,
            {"type": "room_state", "room_id": room_id, "participants": list(room.values())},
        )


async def _run_battle_countdown(room_id: str) -> None:
    room = hub.battle_rooms.get(room_id)
    if not room:
        return
    try:
        questions = room["questions"]
        for idx, q in enumerate(questions):
            room["q_index"] = idx
            safe_q = {k: v for k, v in q.items() if k != "answer_index"}
            await hub.broadcast_battle(
                room_id,
                {"type": "question", "index": idx, "total": len(questions), "question": safe_q, "seconds": 12},
            )
            for sec in range(12, 0, -3):
                await hub.broadcast_battle(room_id, {"type": "tick", "index": idx, "remaining": sec})
                await asyncio.sleep(3)
            await hub.broadcast_battle(
                room_id,
                {"type": "reveal", "index": idx, "answer": q["answer"], "answer_index": q["answer_index"], "scoreboard": hub.battle_scoreboard(room_id)},
            )
            await asyncio.sleep(2)
        await hub.broadcast_battle(room_id, {"type": "battle_end", "scoreboard": hub.battle_scoreboard(room_id)})
    finally:
        room["active"] = False


@app.websocket("/ws/battle/{room_id}")
async def ws_battle_room(websocket: WebSocket, room_id: str) -> None:
    await websocket.accept()
    uid = _resolve_ws_user_id(websocket)
    name = (websocket.query_params.get("name") or uid)[:40]
    room = hub._get_or_create_battle(room_id)
    room["clients"][websocket] = {"user_id": uid, "name": name, "score": 0}
    await hub.broadcast_battle(room_id, {"type": "scoreboard", "scoreboard": hub.battle_scoreboard(room_id), "active": room["active"]})
    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            mtype = msg.get("type")
            if mtype == "start" and not room["active"]:
                for p in room["clients"].values():
                    p["score"] = 0
                room["questions"] = await run_ro_db(_sample_arena_questions, "", "", 8)
                room["active"] = True
                room["task"] = asyncio.create_task(_run_battle_countdown(room_id))
            elif mtype == "answer" and room["active"]:
                idx = int(msg.get("index", room["q_index"]))
                ans_idx = int(msg.get("answer_index", -1))
                if 0 <= idx < len(room["questions"]):
                    q = room["questions"][idx]
                    correct = ans_idx == int(q["answer_index"])
                    if correct:
                        room["clients"][websocket]["score"] += 100
                    await hub.broadcast_battle(
                        room_id,
                        {
                            "type": "answer_ack",
                            "user_id": uid,
                            "name": name,
                            "correct": correct,
                            "scoreboard": hub.battle_scoreboard(room_id),
                        },
                    )
    except WebSocketDisconnect:
        room["clients"].pop(websocket, None)
        await hub.broadcast_battle(room_id, {"type": "scoreboard", "scoreboard": hub.battle_scoreboard(room_id), "active": room["active"]})


# ---------------------------------------------------------------------------
# Social Rooms, Community Posts, Personal Notes
# ---------------------------------------------------------------------------
@app.get("/api/social/rooms")
async def list_social_rooms() -> dict[str, Any]:
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        return {
            "rooms": [],
            "online_total": 0,
            "disabled": True,
            "reason": "Phòng giao tiếp công khai đang tắt để tuân thủ Nghị định 147/2024/NĐ-CP.",
        }
    rooms = []
    for rid, meta in hub.catalog_rooms.items():
        v_cnt = len(hub.voice_rooms.get(rid, {}))
        b_cnt = len((hub.battle_rooms.get(rid) or {}).get("clients", {}))
        rooms.append({**meta, "online": v_cnt + b_cnt})
    return {"rooms": rooms, "online_total": len(hub.presence)}


@app.post("/api/social/rooms")
async def create_social_room(payload: RoomCreatePayload) -> dict[str, Any]:
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        raise HTTPException(
            status_code=403,
            detail="Tính năng phòng giao tiếp công khai đang tắt để tuân thủ quy định phi mạng xã hội.",
        )
    slug = re.sub(r"[^a-z0-9\-]+", "-", payload.name.strip().lower()).strip("-") or f"room-{uuid.uuid4().hex[:6]}"
    if slug in hub.catalog_rooms:
        slug = f"{slug}-{uuid.uuid4().hex[:4]}"
    room_obj = {"room_id": slug, "name": payload.name.strip(), "kind": payload.kind, "topic": payload.topic.strip()}
    hub.catalog_rooms[slug] = room_obj
    return {"ok": True, "room": {**room_obj, "online": 0}}


@app.get("/api/community/posts")
async def list_community_posts(tag: str = Query("", max_length=40), limit: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        return {"posts": [], "count": 0, "disabled": True}
    if tag.strip():
        t = tag.strip().lower()
        if not t.startswith("#"):
            t = "#" + t
        rows = await cloud_db.query_all(
            "SELECT * FROM community_posts WHERE lower(tag) LIKE ? ORDER BY id DESC LIMIT ?",
            (f"%{t}%", limit),
        )
    else:
        rows = await cloud_db.query_all("SELECT * FROM community_posts ORDER BY id DESC LIMIT ?", (limit,))
    return {"posts": rows, "count": len(rows)}


@app.post("/api/community/posts")
async def create_community_post(payload: CommunityPostPayload, request: Request) -> dict[str, Any]:
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        raise HTTPException(
            status_code=403,
            detail="Tính năng diễn đàn công khai đang tắt để tuân thủ Nghị định 147/2024/NĐ-CP.",
        )
    uid = resolve_user_id(request)
    prof = await cloud_db.ensure_user(uid)
    author = (payload.author_name or prof.get("display_name") or prof.get("username") or "Học viên Omni").strip()[:60]
    tag = payload.tag.strip().lower()
    if tag and not tag.startswith("#"):
        tag = "#" + tag
    res = await cloud_db.execute(
        "INSERT INTO community_posts(user_id, author_name, title, body, tag, likes) VALUES (?, ?, ?, ?, ?, 0)",
        (uid, author, payload.title.strip(), payload.body.strip(), tag or "#ielts"),
    )
    post = await cloud_db.query_one("SELECT * FROM community_posts WHERE id = ?", (res.get("last_insert_rowid"),))
    if not post:
        post = await cloud_db.query_one("SELECT * FROM community_posts WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,))
    await cloud_db.record_study_and_xp(uid, skill="community", minutes_spent=1, xp_earned=10)
    return {"ok": True, "post": post}


@app.post("/api/community/posts/{post_id}/like")
async def like_community_post(post_id: int) -> dict[str, Any]:
    if not ALLOW_PUBLIC_SOCIAL_FEATURES:
        raise HTTPException(
            status_code=403,
            detail="Tính năng diễn đàn công khai đang tắt để tuân thủ Nghị định 147/2024/NĐ-CP.",
        )
    post = await cloud_db.query_one("SELECT * FROM community_posts WHERE id = ?", (post_id,))
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await cloud_db.execute("UPDATE community_posts SET likes = likes + 1 WHERE id = ?", (post_id,))
    updated = await cloud_db.query_one("SELECT * FROM community_posts WHERE id = ?", (post_id,))
    return {"ok": True, "post": updated}


@app.get("/api/notes")
async def list_notes(request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    rows = await cloud_db.query_all("SELECT * FROM user_notes WHERE user_id = ? ORDER BY updated_at DESC, id DESC LIMIT 200", (uid,))
    return {"notes": rows, "count": len(rows)}


@app.post("/api/notes")
async def save_note(payload: NoteCreatePayload, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = payload.word_or_title.strip()
    existing = await cloud_db.query_one(
        "SELECT id FROM user_notes WHERE user_id = ? AND lower(word_or_title) = ?",
        (uid, title.lower()),
    )
    if existing:
        await cloud_db.execute(
            "UPDATE user_notes SET content = ?, tags = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (payload.content, payload.tags.strip(), now_s, existing["id"], uid),
        )
        note = await cloud_db.query_one("SELECT * FROM user_notes WHERE id = ?", (existing["id"],))
    else:
        res = await cloud_db.execute(
            "INSERT INTO user_notes(user_id, word_or_title, content, tags, updated_at) VALUES (?, ?, ?, ?, ?)",
            (uid, title, payload.content, payload.tags.strip(), now_s),
        )
        note = await cloud_db.query_one("SELECT * FROM user_notes WHERE id = ?", (res.get("last_insert_rowid"),))
        if not note:
            note = await cloud_db.query_one("SELECT * FROM user_notes WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,))
    return {"ok": True, "note": note}


@app.delete("/api/notes/{note_id}")
async def delete_note(note_id: int, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    await cloud_db.execute("DELETE FROM user_notes WHERE id = ? AND user_id = ?", (note_id, uid))
    return {"ok": True, "id": note_id}


# ---------------------------------------------------------------------------
# Legal Notice, Copyright Takedown & Compliance Metadata (Decree 13 / 147)
# ---------------------------------------------------------------------------
class LegalReportPayload(BaseModel):
    category: str = Field(default="copyright", pattern="^(copyright|privacy|child_safety|content_error)$")
    content_url: str = Field(..., min_length=1, max_length=300)
    description: str = Field(..., min_length=10, max_length=2000)
    contact_channel: str = Field(default="", max_length=160)


_LEGAL_REPORT_LOCK = threading.Lock()
_LEGAL_REPORT_RATE: dict[str, list[float]] = {}


def _check_legal_report_rate(client_key: str) -> None:
    now = time.time()
    cutoff = now - 600.0
    with _LEGAL_REPORT_LOCK:
        hits = [ts for ts in _LEGAL_REPORT_RATE.get(client_key, []) if ts >= cutoff]
        if len(hits) >= 5:
            raise HTTPException(
                status_code=429,
                detail="Bạn đã gửi quá nhiều yêu cầu trong 10 phút qua. Vui lòng thử lại sau.",
            )
        hits.append(now)
        _LEGAL_REPORT_RATE[client_key] = hits
        if len(_LEGAL_REPORT_RATE) > 512:
            for k in list(_LEGAL_REPORT_RATE.keys()):
                if not any(t >= cutoff for t in _LEGAL_REPORT_RATE[k]):
                    _LEGAL_REPORT_RATE.pop(k, None)


@app.get("/api/legal/contact")
async def get_legal_contact() -> JSONResponse:
    return JSONResponse(
        content={
            "contact_email": LEGAL_CONTACT_EMAIL,
            "response_sla_hours": "24-72",
            "public_social_enabled": ALLOW_PUBLIC_SOCIAL_FEATURES,
            "monetization_enabled": MONETIZATION_ENABLED,
            "third_party_oauth_enabled": ALLOW_THIRD_PARTY_OAUTH,
            "ytdlp_scraping_enabled": ALLOW_YTDLP_SCRAPING,
        },
        headers={"Cache-Control": "public, max-age=300"},
    )


@app.post("/api/legal/reports")
async def submit_legal_report(payload: LegalReportPayload, request: Request) -> dict[str, Any]:
    client_ip = (
        request.headers.get("cf-connecting-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    _check_legal_report_rate(client_ip)
    ticket_code = f"ZOPA-LR-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
    await cloud_db.execute(
        """
        INSERT INTO legal_reports(ticket_code, category, content_url, description, contact_channel, status)
        VALUES (?, ?, ?, ?, ?, 'pending')
        """,
        (
            ticket_code,
            payload.category.strip(),
            payload.content_url.strip(),
            payload.description.strip(),
            payload.contact_channel.strip(),
        ),
    )
    return {
        "ok": True,
        "ticket_code": ticket_code,
        "status": "pending",
        "sla_hours": "24-72",
        "contact_email": LEGAL_CONTACT_EMAIL,
    }


@app.get("/api/admin/legal/reports")
async def admin_list_legal_reports(request: Request, limit: int = Query(100, ge=1, le=200)) -> dict[str, Any]:
    await require_admin(request)
    rows = await cloud_db.query_all(
        "SELECT id, ticket_code, category, content_url, description, contact_channel, status, created_at "
        "FROM legal_reports ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    return {"ok": True, "reports": rows, "count": len(rows)}


# ---------------------------------------------------------------------------
# Zero-PII Anonymous Study Progress Export & Restore (Portable Backup)
# ---------------------------------------------------------------------------
class AnonymousProgressImportPayload(BaseModel):
    schema_version: str = Field(default="zopalish-anonymous-backup-v1", alias="schema")
    cefr_level: str = Field(default="", max_length=12)
    target_exam: str = Field(default="IELTS", max_length=24)
    srs_cards: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    user_notes: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    weak_topics: list[dict[str, Any]] = Field(default_factory=list, max_length=200)


@app.get("/api/user/export-anonymous-progress")
async def export_anonymous_progress(request: Request) -> JSONResponse:
    _require_not_revoked_bearer(request)
    uid = resolve_user_id(request)
    user = await cloud_db.ensure_user(uid)
    srs_rows = await cloud_db.query_all(
        "SELECT word, ease_factor, interval, repetitions, next_review_date, status FROM srs_cards WHERE user_id = ? LIMIT 500",
        (uid,),
    )
    notes_rows = await cloud_db.query_all(
        "SELECT word_or_title, content, tags, updated_at FROM user_notes WHERE user_id = ? ORDER BY updated_at DESC LIMIT 200",
        (uid,),
    )
    weak_rows = await cloud_db.query_all(
        "SELECT tag, label_vi, miss_count, total_attempts FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC LIMIT 200",
        (uid,),
    )
    attempt_rows = await cloud_db.query_all(
        "SELECT exam_id, exam_type, skill, score_raw, score_converted, created_at FROM exam_attempts WHERE user_id = ? ORDER BY id DESC LIMIT 100",
        (uid,),
    )
    payload = {
        "schema": "zopalish-anonymous-backup-v1",
        "pii_included": False,
        "exported_at_utc": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cefr_level": str((user or {}).get("cefr_level") or ""),
        "target_exam": str((user or {}).get("target_exam") or "IELTS"),
        "xp": int((user or {}).get("xp") or 0),
        "streak_days": int((user or {}).get("streak_days") or 1),
        "srs_cards": [dict(r) for r in srs_rows],
        "user_notes": [dict(r) for r in notes_rows],
        "weak_topics": [dict(r) for r in weak_rows],
        "exam_attempts": [dict(r) for r in attempt_rows],
    }
    return JSONResponse(content=payload, headers={"Cache-Control": "private, no-store"})


@app.post("/api/user/import-anonymous-progress")
async def import_anonymous_progress(payload: AnonymousProgressImportPayload, request: Request) -> dict[str, Any]:
    _require_not_revoked_bearer(request)
    if payload.schema_version != "zopalish-anonymous-backup-v1":
        raise HTTPException(status_code=400, detail="Định dạng tệp sao lưu không hợp lệ (cần schema zopalish-anonymous-backup-v1).")
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)

    clean_cefr = payload.cefr_level.strip().upper()
    if clean_cefr and clean_cefr in CEFR_LEVELS:
        await cloud_db.execute("UPDATE users SET cefr_level = ? WHERE id = ?", (clean_cefr, uid))
    clean_target = payload.target_exam.strip().upper()[:24]
    if clean_target in ("IELTS", "TOEIC", "APTIS", "CAMBRIDGE", "K12", "PRESCHOOL"):
        await cloud_db.execute("UPDATE users SET target_exam = ? WHERE id = ?", (clean_target, uid))

    imported_srs = 0
    for card in payload.srs_cards[:500]:
        if not isinstance(card, dict):
            continue
        word = str(card.get("word") or "").strip()[:80]
        if not word:
            continue
        ef = max(1.3, min(3.5, float(card.get("ease_factor") or 2.5)))
        iv = max(0, min(3650, int(card.get("interval") or 0)))
        reps = max(0, min(500, int(card.get("repetitions") or 0)))
        nrd = str(card.get("next_review_date") or "")[:32]
        st = str(card.get("status") or "learning")[:24]
        await cloud_db.execute(
            """
            INSERT INTO srs_cards(user_id, deck_id, vocab_id, word, ease_factor, interval, repetitions, next_review_date, status)
            VALUES (?, 1, 0, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, word) DO NOTHING
            """,
            (uid, word, ef, iv, reps, nrd, st),
        )
        imported_srs += 1

    imported_notes = 0
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for note in payload.user_notes[:200]:
        if not isinstance(note, dict):
            continue
        title = str(note.get("word_or_title") or "").strip()[:120]
        if not title or _looks_like_phone(title) or _looks_like_email(title):
            continue
        content = str(note.get("content") or "")[:4000]
        tags = str(note.get("tags") or "")[:120]
        exists = await cloud_db.query_one(
            "SELECT id FROM user_notes WHERE user_id = ? AND lower(word_or_title) = ?",
            (uid, title.lower()),
        )
        if not exists:
            await cloud_db.execute(
                "INSERT INTO user_notes(user_id, word_or_title, content, tags, updated_at) VALUES (?, ?, ?, ?, ?)",
                (uid, title, content, tags, now_s),
            )
            imported_notes += 1

    imported_weak = 0
    for wt in payload.weak_topics[:200]:
        if not isinstance(wt, dict):
            continue
        tag = str(wt.get("tag") or "").strip()[:80]
        if not tag:
            continue
        label_vi = str(wt.get("label_vi") or tag)[:120]
        miss_cnt = max(0, min(10000, int(wt.get("miss_count") or 0)))
        tot_cnt = max(0, min(10000, int(wt.get("total_attempts") or 0)))
        await cloud_db.execute(
            """
            INSERT INTO weak_topics(user_id, tag, label_vi, miss_count, total_attempts, last_missed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, tag) DO NOTHING
            """,
            (uid, tag, label_vi, miss_cnt, tot_cnt, now_s),
        )
        imported_weak += 1

    return {
        "ok": True,
        "pii_included": False,
        "imported": {
            "srs_cards": imported_srs,
            "notes": imported_notes,
            "weak_topics": imported_weak,
        },
    }


# ---------------------------------------------------------------------------
# Teacher LMS Classrooms, In-RAM .docx/.csv/.txt Assessment Upload & Gradebook
# ---------------------------------------------------------------------------
def _extract_pdf_text_bytes(raw: bytes) -> str:
    """Zero-dependency pure-Python PDF text extraction from FlateDecode & plain text streams."""
    import zlib

    chunks: list[str] = []
    # Collect decompressed streams
    for m in re.finditer(rb"stream[\r\n]+(.*?)[\r\n]*endstream", raw, flags=re.S):
        stream_bytes = m.group(1)
        data = stream_bytes
        try:
            data = zlib.decompress(stream_bytes)
        except Exception:
            pass
        for lit in re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", data):
            try:
                chunks.append(lit.decode("utf-8", errors="ignore"))
            except Exception:
                pass
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", data, flags=re.S):
            parts = re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr)
            if parts:
                chunks.append("".join(p.decode("utf-8", errors="ignore") for p in parts))

    txt = "\n".join(c.replace("\\(", "(").replace("\\)", ")").replace("\\n", "\n") for c in chunks)
    if len(txt.strip()) < 40:
        # Fallback printable runs
        txt = "\n".join(m.decode("utf-8", errors="ignore") for m in re.findall(rb"[A-Za-z0-9\s\.\,\?\!\:\(\)\/\-']{16,}", raw))
    return txt


def _extract_raw_text_from_upload(raw: bytes, filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".docx":
        doc = DocxDocument(io.BytesIO(raw))
        return "\n".join(p.text.strip() for p in doc.paragraphs if p.text and p.text.strip())
    if ext == ".pdf":
        return _extract_pdf_text_bytes(raw)
    return raw.decode("utf-8-sig", errors="replace")


def _parse_assessment_bytes(raw: bytes, filename: str) -> list[dict[str, Any]]:
    """Parse .docx, .pdf, .csv, or .txt test files 100% in io.BytesIO RAM."""
    ext = os.path.splitext(filename or "")[1].lower()
    questions: list[dict[str, Any]] = []

    if ext == ".csv":
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for idx, row in enumerate(reader):
            q_text = str(row.get("question") or row.get("prompt") or row.get("Q") or "").strip()
            if not q_text:
                continue
            opts = [
                str(row.get(k) or "").strip()
                for k in ("A", "B", "C", "D", "option_a", "option_b", "option_c", "option_d")
                if str(row.get(k) or "").strip()
            ][:4]
            ans = str(row.get("answer") or row.get("Ans") or row.get("correct") or (opts[0] if opts else "")).strip()
            questions.append({"id": f"lms_{idx+1}", "prompt": q_text, "options": opts, "answer": ans})
        return questions

    text = _extract_raw_text_from_upload(raw, filename)
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    cur_q: dict[str, Any] | None = None
    for line in lines:
        m_q = re.match(r"^(?:Q\d*|Question\s*\d*|\d+)[\.\:\)]\s*(.+)$", line, flags=re.IGNORECASE)
        m_opt = re.match(r"^([A-Da-d])[\.\:\)]\s*(.+)$", line)
        m_ans = re.match(r"^(?:Ans|Answer|Key|Đáp án)[\.\:\s]+(.+)$", line, flags=re.IGNORECASE)

        if m_ans and cur_q is not None:
            cur_q["answer"] = m_ans.group(1).strip()
        elif m_opt and cur_q is not None:
            cur_q["options"].append(m_opt.group(2).strip())
        elif m_q:
            if cur_q:
                questions.append(cur_q)
            cur_q = {"id": f"lms_{len(questions)+1}", "prompt": m_q.group(1).strip(), "options": [], "answer": ""}
        else:
            if cur_q is None:
                cur_q = {"id": f"lms_{len(questions)+1}", "prompt": line, "options": [], "answer": ""}
            elif not cur_q["options"]:
                cur_q["prompt"] += " " + line

    if cur_q:
        questions.append(cur_q)

    for q in questions:
        ans = q.get("answer", "")
        if len(ans) == 1 and ans.upper() in ("A", "B", "C", "D") and q["options"]:
            idx = ord(ans.upper()) - ord("A")
            if 0 <= idx < len(q["options"]):
                q["answer"] = q["options"][idx]
        if not q.get("answer") and q["options"]:
            q["answer"] = q["options"][0]
    return questions


async def _parse_assessment_smart(raw: bytes, filename: str) -> list[dict[str, Any]]:
    """Use regex parser first; enrich messy .pdf/.docx/.txt via Groq AI when needed."""
    parsed = await asyncio.to_thread(_parse_assessment_bytes, raw, filename)
    if len(parsed) >= 2 and all(len(q.get("options") or []) >= 2 for q in parsed[:2]):
        return parsed
    raw_text = (await asyncio.to_thread(_extract_raw_text_from_upload, raw, filename))[:6500]
    if not raw_text.strip():
        return parsed
    try:
        sys_p = (
            "Extract all quiz/exam questions from the teacher's document into clean JSON: "
            "{questions: [{prompt, options: [str,...], answer: str}]}. Keep original wording accurately."
        )
        raw_ai = await ai_engine._call_groq_json(sys_p, raw_text, json_mode=True, max_tokens=1400)
        obj = ai_engine._extract_json_block(raw_ai) or {}
        ai_qs = obj.get("questions") or []
        out: list[dict[str, Any]] = []
        for idx, q in enumerate(ai_qs):
            pr = str(q.get("prompt") or q.get("question") or "").strip()
            if not pr:
                continue
            opts = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()][:4]
            ans = str(q.get("answer") or (opts[0] if opts else "")).strip()
            out.append({"id": f"lms_{idx+1}", "prompt": pr, "options": opts, "answer": ans})
        if out:
            return out
    except Exception:
        pass
    return parsed


_CLASSROOM_PRESENCE: dict[int, dict[str, Any]] = {}
_ACTIVITY_LABELS: dict[str, str] = {
    "dashboard": "Tổng quan",
    "ai-clinic": "Sửa câu AI",
    "youtube": "Video & IPA",
    "music": "Nhạc US-UK",
    "exams": "Phòng thi",
    "immersion": "Truyện & Podcast",
    "vocab": "Kho từ vựng",
    "social": "Lớp học & Đấu",
}


@app.post("/api/lms/presence/ping")
async def ping_classroom_presence(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    view_key = str(payload.get("view") or "dashboard").strip().lower()
    label = _ACTIVITY_LABELS.get(view_key, "Đang học")
    _CLASSROOM_PRESENCE[uid] = {"view": view_key, "label": label, "ts": time.time()}
    now = time.time()
    active_cnt = sum(1 for v in _CLASSROOM_PRESENCE.values() if now - float(v.get("ts") or 0) <= 120.0)
    return {"ok": True, "online_count": active_cnt, "activity": label}


@app.get("/api/lms/classrooms")
async def list_classrooms(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    rows = await cloud_db.query_all(
        """
        SELECT DISTINCT c.*
        FROM classrooms c
        LEFT JOIN classroom_members m ON m.classroom_id = c.id
        WHERE c.teacher_id = ? OR m.user_id = ?
        ORDER BY c.id DESC
        """,
        (uid, uid),
    )
    return {"classrooms": rows}


@app.post("/api/lms/classrooms")
async def create_classroom(payload: ClassroomCreatePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    code = "OMNI-" + secrets.token_hex(2).upper()
    res = await cloud_db.execute(
        "INSERT INTO classrooms(code, name, teacher_id) VALUES (?, ?, ?)",
        (code, payload.name.strip(), uid),
    )
    cls_row = await cloud_db.query_one("SELECT * FROM classrooms WHERE code = ?", (code,))
    if cls_row:
        await cloud_db.execute(
            "INSERT INTO classroom_members(classroom_id, user_id, role) VALUES (?, ?, 'teacher') ON CONFLICT(classroom_id, user_id) DO NOTHING",
            (cls_row["id"], uid),
        )
    return {"ok": True, "classroom": cls_row}


@app.post("/api/lms/classrooms/join")
async def join_classroom(payload: ClassroomJoinPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    code = payload.code.strip().upper()
    cls_row = await cloud_db.query_one("SELECT * FROM classrooms WHERE upper(code) = ?", (code,))
    if not cls_row:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã lớp học.")
    await cloud_db.execute(
        "INSERT INTO classroom_members(classroom_id, user_id, role) VALUES (?, ?, 'student') ON CONFLICT(classroom_id, user_id) DO NOTHING",
        (cls_row["id"], uid),
    )
    return {"ok": True, "classroom": cls_row}


@app.get("/api/lms/classrooms/{classroom_id}")
async def get_classroom_detail(classroom_id: int, request: Request) -> dict[str, Any]:
    caller_uid = resolve_user_id(request)
    cls_row = await cloud_db.query_one("SELECT * FROM classrooms WHERE id = ?", (classroom_id,))
    if not cls_row:
        raise HTTPException(status_code=404, detail="Classroom not found")
    mem_chk = await cloud_db.query_one(
        "SELECT role FROM classroom_members WHERE classroom_id = ? AND user_id = ?",
        (classroom_id, caller_uid),
    )
    if str(cls_row["teacher_id"]) != caller_uid and not mem_chk:
        raise HTTPException(status_code=403, detail="Bạn không thuộc lớp học này.")
    if caller_uid not in _CLASSROOM_PRESENCE:
        _CLASSROOM_PRESENCE[caller_uid] = {"view": "social", "label": "Lớp học & Đấu", "ts": time.time()}
    members = await cloud_db.query_all(
        """
        SELECT m.*, u.username, u.display_name, u.cefr_level, u.streak_days, u.xp
        FROM classroom_members m
        LEFT JOIN users u ON u.id = m.user_id
        WHERE m.classroom_id = ?
        """,
        (classroom_id,),
    )
    now = time.time()
    enriched_members: list[dict[str, Any]] = []
    online_count = 0
    for mem in members:
        uid_m = str(mem["user_id"])
        pres = _CLASSROOM_PRESENCE.get(uid_m)
        is_on = bool(pres and (now - float(pres.get("ts") or 0) <= 120.0))
        if is_on:
            online_count += 1
        act_row = await cloud_db.query_one(
            "SELECT COALESCE(SUM(minutes_spent), 0) AS mins FROM study_activity WHERE user_id = ?", (uid_m,)
        )
        srs_row = await cloud_db.query_one("SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ?", (uid_m,))
        vid_row = await cloud_db.query_one(
            "SELECT COALESCE(AVG(best_score), 0) AS avg_sc FROM user_progress WHERE user_id = ? AND kind IN ('video_dictation','video_shadow')",
            (uid_m,),
        )
        ex_row = await cloud_db.query_one(
            "SELECT COUNT(*) AS cnt, MAX(CASE WHEN exam_type='SCHOOL' AND score_converted>=0 THEN score_converted END) AS best_sc FROM exam_attempts WHERE user_id = ?",
            (uid_m,),
        )
        tab_row = await cloud_db.query_one(
            "SELECT COALESCE(SUM(tab_switches), 0) AS tabs FROM assessment_submissions WHERE user_id = ?", (uid_m,)
        )
        m_dict = dict(mem)
        m_dict["is_online"] = is_on
        m_dict["current_activity"] = (pres.get("label") if is_on and pres else "Ngoại tuyến")
        m_dict["study_minutes"] = int((act_row or {}).get("mins") or 0)
        m_dict["srs_count"] = int((srs_row or {}).get("cnt") or 0)
        m_dict["video_avg_score"] = round(float((vid_row or {}).get("avg_sc") or 0), 1)
        m_dict["exam_count"] = int((ex_row or {}).get("cnt") or 0)
        m_dict["best_exam_score"] = (ex_row or {}).get("best_sc")
        m_dict["tab_switches_total"] = int((tab_row or {}).get("tabs") or 0)
        enriched_members.append(m_dict)

    assessments = await cloud_db.query_all(
        "SELECT id, classroom_id, title, time_limit_mins, created_at FROM custom_assessments WHERE classroom_id = ? ORDER BY id DESC",
        (classroom_id,),
    )
    return {
        "classroom": cls_row,
        "members": enriched_members,
        "assessments": assessments,
        "online_count": online_count,
    }


@app.post("/api/lms/assessments/parse-preview")
async def parse_assessment_preview(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    if not raw or len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File đề thi không hợp lệ hoặc vượt quá 8 MB.")
    questions = await _parse_assessment_smart(raw, file.filename or "test.txt")
    if not questions:
        raise HTTPException(status_code=400, detail="Không trích xuất được câu hỏi nào từ tệp .docx/.pdf/.csv/.txt.")
    return {"ok": True, "filename": file.filename, "questions": questions, "question_count": len(questions)}


@app.post("/api/lms/assessments/publish")
async def publish_parsed_assessment(payload: dict[str, Any]) -> dict[str, Any]:
    classroom_id = int(payload.get("classroom_id") or 0)
    title = str(payload.get("title") or "").strip()
    time_limit_mins = max(5, int(payload.get("time_limit_mins") or 20))
    questions = payload.get("questions") or []
    if not classroom_id or not title or not isinstance(questions, list) or not questions:
        raise HTTPException(status_code=400, detail="Cần classroom_id, tên bài thi và danh sách câu hỏi.")
    res = await cloud_db.execute(
        "INSERT INTO custom_assessments(classroom_id, title, questions_json, time_limit_mins) VALUES (?, ?, ?, ?)",
        (classroom_id, title, json.dumps(questions, ensure_ascii=False), time_limit_mins),
    )
    row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE id = ?", (res.get("last_insert_rowid"),))
    if not row:
        row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE classroom_id = ? ORDER BY id DESC LIMIT 1", (classroom_id,))
    return {"ok": True, "assessment": row, "question_count": len(questions)}


@app.post("/api/lms/assessments/upload")
async def upload_assessment(
    classroom_id: int = Form(...),
    title: str = Form(...),
    time_limit_mins: int = Form(20),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    raw = await file.read()  # Pure RAM bytes
    if not raw or len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File đề thi không hợp lệ hoặc vượt quá 8 MB.")
    questions = await _parse_assessment_smart(raw, file.filename or "test.txt")
    if not questions:
        raise HTTPException(status_code=400, detail="Không trích xuất được câu hỏi nào từ tệp .docx/.pdf/.csv/.txt.")
    res = await cloud_db.execute(
        "INSERT INTO custom_assessments(classroom_id, title, questions_json, time_limit_mins) VALUES (?, ?, ?, ?)",
        (classroom_id, title.strip(), json.dumps(questions, ensure_ascii=False), max(5, time_limit_mins)),
    )
    row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE id = ?", (res.get("last_insert_rowid"),))
    if not row:
        row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE classroom_id = ? ORDER BY id DESC LIMIT 1", (classroom_id,))
    return {"ok": True, "assessment": row, "question_count": len(questions)}


@app.get("/api/lms/assessments/{assessment_id}")
async def get_assessment(assessment_id: int, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE id = ?", (assessment_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    cid = int(row["classroom_id"])
    cls_row = await cloud_db.query_one("SELECT teacher_id FROM classrooms WHERE id = ?", (cid,))
    mem = await cloud_db.query_one("SELECT role FROM classroom_members WHERE classroom_id = ? AND user_id = ?", (cid, uid))
    is_teacher = bool(cls_row and str(cls_row["teacher_id"]) == uid) or bool(mem and str(mem["role"]) == "teacher")
    if not is_teacher and not mem:
        raise HTTPException(status_code=403, detail="Không có quyền truy cập đề thi của lớp khác.")
    item = dict(row)
    qs = json.loads(item.pop("questions_json", "[]") or "[]")
    if not is_teacher:
        qs = [{k: v for k, v in q.items() if k not in ("correct_answer", "answer", "explanation")} for q in qs]
    item["questions"] = qs
    return {"assessment": item}


@app.post("/api/lms/assessments/{assessment_id}/submit")
async def submit_assessment(assessment_id: int, payload: AssessmentSubmitPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE id = ?", (assessment_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    questions = json.loads(row.get("questions_json") or "[]")
    correct = 0
    for idx, q in enumerate(questions):
        qid = str(q.get("id") or f"lms_{idx+1}")
        uans = str(payload.answers.get(qid, "")).strip().lower()
        exp = str(q.get("answer") or "").strip().lower()
        if uans and exp and uans == exp:
            correct += 1
    max_sc = float(len(questions))
    await cloud_db.execute(
        """
        INSERT INTO assessment_submissions(assessment_id, user_id, score, max_score, tab_switches, answers_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (assessment_id, uid, float(correct), max_sc, payload.tab_switches, json.dumps(payload.answers, ensure_ascii=False)),
    )
    profile = await cloud_db.record_study_and_xp(uid, skill="lms_exam", minutes_spent=10, xp_earned=45)
    return {
        "ok": True,
        "score": float(correct),
        "max_score": max_sc,
        "tab_switches": payload.tab_switches,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


@app.get("/api/lms/classrooms/{classroom_id}/gradebook.csv")
async def export_gradebook_csv(classroom_id: int) -> StreamingResponse:
    rows = await cloud_db.query_all(
        """
        SELECT s.id, a.title AS assessment_title, s.user_id, u.display_name, u.username,
               s.score, s.max_score, s.tab_switches, s.submitted_at
        FROM assessment_submissions s
        JOIN custom_assessments a ON a.id = s.assessment_id
        LEFT JOIN users u ON u.id = s.user_id
        WHERE a.classroom_id = ?
        ORDER BY s.submitted_at DESC
        """,
        (classroom_id,),
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Submission ID", "Assessment", "User ID", "Display Name", "Username", "Score", "Max Score", "Tab Switches", "Submitted At"])
    for r in rows:
        writer.writerow([
            r.get("id"), r.get("assessment_title"), r.get("user_id"),
            r.get("display_name") or "", r.get("username") or "",
            r.get("score"), r.get("max_score"), r.get("tab_switches"), r.get("submitted_at"),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="gradebook_class_{classroom_id}.csv"'},
    )


# ---------------------------------------------------------------------------
# Playable Real-Data English Learning Games API
# ---------------------------------------------------------------------------
_GAME_MODES_META: list[dict[str, str]] = [
    {
        "id": "vocab_blitz",
        "title": "Vocab Blitz — Ghép Nghĩa Siêu Tốc",
        "subtitle": "Đọc từ, nghe phát âm & chọn nhanh nghĩa tiếng Việt chuẩn trong 12 giây.",
        "icon": "⚡",
        "xp_rate": "10 XP / câu + Combo x4",
    },
    {
        "id": "ipa_forge",
        "title": "IPA & Spelling Forge — Đoán Từ Chuẩn IPA",
        "subtitle": "Nhìn phiên âm IPA & nghĩa Việt để ghép đúng từng chữ cái không mắc bẫy.",
        "icon": "🔤",
        "xp_rate": "10 XP / từ + Combo x4",
    },
    {
        "id": "sentence_architect",
        "title": "Sentence Architect — Xếp Câu Hoàn Chỉnh",
        "subtitle": "Sắp xếp các mảnh từ thành câu tiếng Anh chuẩn ngữ pháp & nghe lại toàn câu.",
        "icon": "🧩",
        "xp_rate": "10 XP / câu + Combo x4",
    },
    {
        "id": "echo_listening",
        "title": "Echo Listening Boss — Nghe Âm Bắt Từ",
        "subtitle": "Luyện tai nghe phân biệt các từ đồng âm & bẫy chính tả kinh điển IELTS/THPTQG.",
        "icon": "🎧",
        "xp_rate": "10 XP / câu + Combo x4",
    },
    {
        "id": "collocation_hunter",
        "title": "Collocation & Idiom Hunter — Săn Cụm Từ",
        "subtitle": "Điền đúng cụm từ học thuật, phrasal verb & idiom tự nhiên theo ngữ cảnh.",
        "icon": "🎯",
        "xp_rate": "10 XP / câu + Combo x4",
    },
    {
        "id": "spelling_forge",
        "title": "Spelling Forge — Luyện Chính Tả Nhanh",
        "subtitle": "Ghép chữ cái chuẩn xác từ nghĩa Việt đã xác minh & phiên âm IPA.",
        "icon": "⚒️",
        "xp_rate": "12 XP / từ + Combo x4",
    },
    {
        "id": "sentence_builder",
        "title": "Sentence Builder — Lắp Ghép Câu Giao Tiếp",
        "subtitle": "Lắp cụm từ thành câu hoàn chỉnh theo ngữ pháp A1–C1 & đọc to cả câu.",
        "icon": "🧱",
        "xp_rate": "12 XP / câu + Combo x4",
    },
    {
        "id": "listening_blitz",
        "title": "Listening Blitz — Phản Xạ Nghe Nhanh",
        "subtitle": "Nghe từ phát âm tốc độ thi & chọn đúng mặt chữ không bị đánh lừa.",
        "icon": "🔊",
        "xp_rate": "12 XP / câu + Combo x4",
    },
    {
        "id": "arcade_memory",
        "title": "Arcade Memory Match — Lật Thẻ Song Ngữ 3D",
        "subtitle": "Ghép cặp từ vựng Anh – Việt với hiệu ứng lật 3D & thưởng Sao/Gem.",
        "icon": "💎",
        "xp_rate": "10 XP / cặp + Combo x4",
    },
    {
        "id": "arcade_sentence",
        "title": "Arcade Sentence Builder — Xếp Thẻ Thành Câu",
        "subtitle": "Lắp thẻ từ tiếng Anh chuẩn xác theo nghĩa Việt & nghe phát âm.",
        "icon": "🧩",
        "xp_rate": "10 XP / câu + Combo x4",
    },
    {
        "id": "arcade_spelling",
        "title": "Arcade Spelling Quest — Thử Thách Chính Tả",
        "subtitle": "Ghép chữ cái hoặc gõ trực tiếp theo nghĩa Việt & phiên âm IPA.",
        "icon": "⭐",
        "xp_rate": "10 XP / từ + Combo x4",
    },
    {
        "id": "arcade_listening",
        "title": "Arcade Listening Lab — Phòng Nghe Arcade",
        "subtitle": "Nghe phát âm chuẩn UK/US & chế độ 0.7x để bắt đúng từ vựng.",
        "icon": "🎧",
        "xp_rate": "10 XP / câu + Combo x4",
    },
]


def _game_tokenize_sentence(sentence: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’-]+|[.,!?;:]", (sentence or "").strip())


_VI_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    r"ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)


def _is_clean_english_sentence(sentence: str) -> bool:
    s = (sentence or "").strip()
    if not s or len(s) < 8 or len(s) > 160:
        return False
    if "->" in s or "|" in s or "Unit " in s or "[EN]" in s or "[VI]" in s:
        return False
    if _VI_DIACRITIC_RE.search(s):
        return False
    toks = _game_tokenize_sentence(s)
    return 4 <= len(toks) <= 22


def _game_shuffle_distinct(tokens: list[str]) -> list[str]:
    if len(tokens) < 2 or len(set(tokens)) < 2:
        return list(tokens)
    out = list(tokens)
    for _ in range(12):
        random.shuffle(out)
        if out != tokens:
            return out
    for i in range(len(out) - 1):
        if out[i] != out[i + 1]:
            out[i], out[i + 1] = out[i + 1], out[i]
            break
    return out


def _game_make_spelling_traps(word: str) -> list[str]:
    w = (word or "").strip()
    low = w.lower()
    candidates: list[str] = []
    swaps = [
        ("ie", "ei"), ("ei", "ie"), ("ph", "f"), ("c", "s"), ("s", "c"),
        ("able", "ible"), ("ible", "able"), ("ance", "ence"), ("ence", "ance"),
        ("tion", "sion"), ("sion", "tion"), ("mm", "m"), ("ll", "l"),
        ("rr", "r"), ("ss", "s"), ("tt", "t"), ("pp", "p"), ("cc", "c"),
    ]
    for a, b in swaps:
        if a in low:
            candidates.append(low.replace(a, b, 1))
    for i in range(1, max(1, len(low) - 1)):
        ch = low[i]
        if ch.isalpha():
            candidates.append(low[:i] + ch + low[i:])
            if ch in "aeiou":
                for alt in "aeiou":
                    if alt != ch:
                        candidates.append(low[:i] + alt + low[i + 1:])
                        break
    if len(low) >= 5:
        candidates.append(low[:-1] + ("e" if low[-1] != "e" else ""))
    seen = {low}
    out: list[str] = []
    for c in candidates:
        c = c.strip()
        if c and c not in seen and c.isalpha():
            seen.add(c)
            out.append(c)
            if len(out) >= 3:
                break
    while len(out) < 3 and low:
        pad = low + ("s" if not low.endswith("s") else "e")
        if pad not in seen:
            seen.add(pad)
            out.append(pad)
        else:
            pad = low[:-1] + "a" if low[-1] != "a" else low[:-1] + "o"
            seen.add(pad)
            out.append(pad)
    return out[:3]


def _game_fetch_vocab_pool(conn: sqlite3.Connection, cefr: str, limit: int, alpha_len: tuple[int, int] | None = None) -> list[dict[str, Any]]:
    base_where = "length(trim(coalesce(meaning_vi,''))) > 1 AND lower(trim(meaning_vi)) != lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %' AND length(coalesce(ipa_us,'')) > 1"
    rows: list[dict[str, Any]] = []
    seen_words: set[str] = set()

    def _pull(cefr_filter: str, need: int) -> None:
        if need <= 0:
            return
        if cefr_filter != "ALL":
            sql = f"SELECT id, word, ipa_uk, ipa_us, pos, cefr, meaning_vi, example FROM vocab WHERE {base_where} AND upper(cefr) = ? ORDER BY RANDOM() LIMIT ?"
            fetched = conn.execute(sql, (cefr_filter, need * 3)).fetchall()
        else:
            sql = f"SELECT id, word, ipa_uk, ipa_us, pos, cefr, meaning_vi, example FROM vocab WHERE {base_where} ORDER BY RANDOM() LIMIT ?"
            fetched = conn.execute(sql, (need * 3,)).fetchall()
        for r in fetched:
            w = str(r["word"] or "").strip()
            wl = w.lower()
            if not w or wl in seen_words:
                continue
            if alpha_len is not None:
                lo, hi = alpha_len
                if not (w.isalpha() and lo <= len(w) <= hi):
                    continue
            seen_words.add(wl)
            rows.append(dict(r))
            if len(rows) >= limit:
                break

    _pull(cefr, limit)
    return rows[:limit]


@app.get("/api/games/catalog")
async def get_games_catalog() -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        vocab_pool = int(
            conn.execute(
                "SELECT COUNT(*) FROM vocab WHERE length(coalesce(meaning_vi,'')) > 1 AND length(coalesce(ipa_us,'')) > 1"
            ).fetchone()[0]
        )
        k12_vocab_pool = (
            int(conn.execute("SELECT COUNT(*) FROM k12_vocab_items").fetchone()[0])
            if _ro_table_exists(conn, "k12_vocab_items")
            else 0
        )
        sentences_pool = (
            int(conn.execute("SELECT COUNT(*) FROM game_sentences").fetchone()[0])
            if _ro_table_exists(conn, "game_sentences")
            else 0
        )
        try:
            uconn = _open_ultra_ro()
            try:
                if _ro_table_exists(uconn, "v5_game_sentences"):
                    sentences_pool += int(uconn.execute("SELECT COUNT(*) FROM v5_game_sentences").fetchone()[0])
            finally:
                uconn.close()
        except Exception:
            pass
        collocations_pool = (
            int(conn.execute("SELECT COUNT(*) FROM game_collocations").fetchone()[0])
            if _ro_table_exists(conn, "game_collocations")
            else 0
        )
        spelling_pool = (
            int(conn.execute("SELECT COUNT(*) FROM game_spelling_traps").fetchone()[0])
            if _ro_table_exists(conn, "game_spelling_traps")
            else 0
        )
        total_items = vocab_pool + k12_vocab_pool + sentences_pool + collocations_pool + spelling_pool
        pool_map = {
            "vocab_blitz": vocab_pool,
            "arcade_memory": vocab_pool,
            "ipa_forge": spelling_pool or vocab_pool,
            "spelling_forge": spelling_pool or vocab_pool,
            "arcade_spelling": spelling_pool or vocab_pool,
            "sentence_architect": sentences_pool or k12_vocab_pool,
            "sentence_builder": sentences_pool or k12_vocab_pool,
            "arcade_sentence": sentences_pool or k12_vocab_pool,
            "echo_listening": spelling_pool or vocab_pool,
            "listening_blitz": spelling_pool or vocab_pool,
            "arcade_listening": spelling_pool or vocab_pool,
            "collocation_hunter": collocations_pool or k12_vocab_pool,
        }
        modes = [{**m, "pool_count": pool_map.get(m["id"], vocab_pool)} for m in _GAME_MODES_META]
        return {
            "stats": {
                "vocab_pool": vocab_pool,
                "k12_vocab_pool": k12_vocab_pool,
                "sentences_pool": sentences_pool,
                "collocations_pool": collocations_pool,
                "spelling_pool": spelling_pool,
                "total_items": total_items,
            },
            "modes": modes,
        }

    return await run_ro_db(_q)


@app.get("/api/games/round")
async def get_games_round(
    mode: str = Query("vocab_blitz", max_length=40),
    cefr: str = Query("ALL", max_length=16),
    count: int = Query(10, ge=5, le=20),
) -> dict[str, Any]:
    norm_mode = (mode or "vocab_blitz").strip().lower()
    norm_cefr = (cefr or "ALL").strip().upper() or "ALL"
    valid_modes = {m["id"] for m in _GAME_MODES_META}
    if norm_mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Unsupported game mode: {mode}")

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        if norm_mode == "vocab_blitz":
            pool = _game_fetch_vocab_pool(conn, norm_cefr, max(count * 4, 50))
            targets = pool[:count]
            distractor_meanings = [
                str(r["meaning_vi"]).strip()
                for r in pool
                if str(r.get("meaning_vi") or "").strip()
            ]
            items: list[dict[str, Any]] = []
            for r in targets:
                ans = str(r.get("meaning_vi") or "").strip()
                wrongs: list[str] = []
                seen_m = {ans.lower()}
                shuffled_pool = list(distractor_meanings)
                random.shuffle(shuffled_pool)
                for m in shuffled_pool:
                    if m.lower() not in seen_m:
                        seen_m.add(m.lower())
                        wrongs.append(m)
                        if len(wrongs) >= 3:
                            break
                if len(wrongs) < 3:
                    continue
                opts = [ans] + wrongs
                random.shuffle(opts)
                items.append({
                    "id": r["id"],
                    "word": str(r["word"] or "").strip(),
                    "ipa": str(r.get("ipa_us") or r.get("ipa_uk") or "").strip(),
                    "pos": str(r.get("pos") or "").strip(),
                    "cefr": str(r.get("cefr") or "B1").strip(),
                    "example": str(r.get("example") or "").strip(),
                    "answer": ans,
                    "options": opts,
                })
            return items

        if norm_mode == "arcade_memory":
            pool = _game_fetch_vocab_pool(conn, norm_cefr, max(count * 3, 24))
            items: list[dict[str, Any]] = []
            for r in pool[:count]:
                items.append({
                    "id": r["id"],
                    "word": str(r["word"] or "").strip(),
                    "meaning_vi": str(r.get("meaning_vi") or "").strip(),
                    "ipa": str(r.get("ipa_us") or r.get("ipa_uk") or "").strip(),
                    "cefr": str(r.get("cefr") or "A1").strip(),
                    "example": str(r.get("example") or "").strip(),
                })
            return items

        if norm_mode in ("ipa_forge", "spelling_forge", "arcade_spelling", "echo_listening", "listening_blitz", "arcade_listening"):
            is_forge = norm_mode in ("ipa_forge", "spelling_forge", "arcade_spelling")
            items = []
            seen_w: set[str] = set()
            if _ro_table_exists(conn, "game_spelling_traps"):
                if norm_cefr != "ALL":
                    trows = conn.execute(
                        "SELECT * FROM game_spelling_traps WHERE upper(cefr) = ? ORDER BY RANDOM() LIMIT ?",
                        (norm_cefr, count * 2),
                    ).fetchall()
                else:
                    trows = conn.execute(
                        "SELECT * FROM game_spelling_traps ORDER BY RANDOM() LIMIT ?",
                        (count * 2,),
                    ).fetchall()
                if norm_cefr != "ALL" and len(trows) < count:
                    trows = list(trows) + conn.execute(
                        "SELECT * FROM game_spelling_traps ORDER BY RANDOM() LIMIT ?",
                        (count * 2,),
                    ).fetchall()
                for r in trows:
                    d = dict(r)
                    w = str(d.get("word") or "").strip()
                    wl = w.lower()
                    if not w or wl in seen_w:
                        continue
                    if is_forge and not (w.isalpha() and 4 <= len(w) <= 11):
                        continue
                    seen_w.add(wl)
                    try:
                        dists = [str(x).strip() for x in json.loads(d.get("distractors_json") or "[]") if str(x).strip()]
                    except Exception:
                        dists = []
                    dists = [x for x in dists if x.lower() != wl]
                    if len(dists) < 3:
                        for t in _game_make_spelling_traps(w):
                            if t.lower() != wl and t.lower() not in {x.lower() for x in dists}:
                                dists.append(t)
                            if len(dists) >= 3:
                                break
                    if is_forge:
                        items.append({
                            "id": d.get("id"),
                            "word": w,
                            "ipa": str(d.get("ipa") or "").strip(),
                            "meaning_vi": str(d.get("meaning_vi") or "").strip(),
                            "hint_sentence": str(d.get("hint_sentence") or "").strip(),
                            "trap_note_vi": str(d.get("trap_note_vi") or "").strip(),
                            "cefr": str(d.get("cefr") or "B1").strip(),
                        })
                    else:
                        opts = [w] + dists[:3]
                        random.shuffle(opts)
                        items.append({
                            "id": d.get("id"),
                            "audio_word": w,
                            "ipa": str(d.get("ipa") or "").strip(),
                            "meaning_vi": str(d.get("meaning_vi") or "").strip(),
                            "answer": w,
                            "options": opts,
                            "trap_note_vi": str(d.get("trap_note_vi") or "").strip(),
                            "cefr": str(d.get("cefr") or "B1").strip(),
                        })
                    if len(items) >= count:
                        break

            if len(items) < count:
                need = count - len(items)
                vrows = _game_fetch_vocab_pool(conn, norm_cefr, need * 2, alpha_len=(4, 11))
                for r in vrows:
                    w = str(r.get("word") or "").strip()
                    wl = w.lower()
                    if not w or wl in seen_w:
                        continue
                    seen_w.add(wl)
                    ipa = str(r.get("ipa_us") or r.get("ipa_uk") or "").strip()
                    ex = str(r.get("example") or "").strip()
                    masked_ex = re.sub(rf"\b{re.escape(w)}\b", "_____", ex, flags=re.IGNORECASE) if ex else ""
                    if is_forge:
                        items.append({
                            "id": r.get("id"),
                            "word": w,
                            "ipa": ipa,
                            "meaning_vi": str(r.get("meaning_vi") or "").strip(),
                            "hint_sentence": masked_ex,
                            "trap_note_vi": f"Chú ý phiên âm {ipa} và ghép đúng {len(w)} chữ cái.",
                            "cefr": str(r.get("cefr") or "B1").strip(),
                        })
                    else:
                        dists = _game_make_spelling_traps(w)
                        opts = [w] + dists[:3]
                        random.shuffle(opts)
                        items.append({
                            "id": r.get("id"),
                            "audio_word": w,
                            "ipa": ipa,
                            "meaning_vi": str(r.get("meaning_vi") or "").strip(),
                            "answer": w,
                            "options": opts,
                            "trap_note_vi": f"Phân biệt kỹ âm {ipa} và các bẫy chính tả gần giống.",
                            "cefr": str(r.get("cefr") or "B1").strip(),
                        })
                    if len(items) >= count:
                        break
            return items

        if norm_mode in ("sentence_architect", "sentence_builder", "arcade_sentence"):
            items = []
            seen_s: set[str] = set()
            # V5.0 Priority 1: Verified pure-English sentences from ultra_curriculum.sqlite
            try:
                uconn = _open_ultra_ro()
                try:
                    if _ro_table_exists(uconn, "v5_game_sentences"):
                        if norm_cefr != "ALL":
                            vrows = uconn.execute(
                                "SELECT * FROM v5_game_sentences WHERE upper(cefr) = ? ORDER BY RANDOM() LIMIT ?",
                                (norm_cefr, count * 2),
                            ).fetchall()
                        else:
                            vrows = uconn.execute(
                                "SELECT * FROM v5_game_sentences ORDER BY RANDOM() LIMIT ?",
                                (count * 2,),
                            ).fetchall()
                        if norm_cefr != "ALL" and len(vrows) < count:
                            vrows = list(vrows) + uconn.execute(
                                "SELECT * FROM v5_game_sentences ORDER BY RANDOM() LIMIT ?",
                                (count * 2,),
                            ).fetchall()
                        for r in vrows:
                            d = dict(r)
                            sent = str(d.get("sentence_en") or "").strip()
                            if not _is_clean_english_sentence(sent) or sent.lower() in seen_s:
                                continue
                            try:
                                toks = [str(x) for x in json.loads(d.get("tokens_json") or "[]") if str(x).strip()]
                            except Exception:
                                toks = []
                            if len(toks) < 4:
                                toks = _game_tokenize_sentence(sent)
                            if len(toks) < 4:
                                continue
                            seen_s.add(sent.lower())
                            items.append({
                                "id": f"v5_{d.get('id')}",
                                "sentence_en": sent,
                                "meaning_vi": str(d.get("meaning_vi") or "").strip(),
                                "tokens": _game_shuffle_distinct(toks),
                                "answer_tokens": toks,
                                "grammar_note_vi": str(d.get("grammar_note_vi") or "").strip(),
                                "topic": str(d.get("topic") or "General").strip(),
                                "cefr": str(d.get("cefr") or "B1").strip(),
                            })
                            if len(items) >= count:
                                break
                finally:
                    uconn.close()
            except Exception:
                pass

            if len(items) < count and _ro_table_exists(conn, "game_sentences"):
                if norm_cefr != "ALL":
                    srows = conn.execute(
                        "SELECT * FROM game_sentences WHERE upper(cefr) = ? ORDER BY RANDOM() LIMIT ?",
                        (norm_cefr, count * 2),
                    ).fetchall()
                else:
                    srows = conn.execute(
                        "SELECT * FROM game_sentences ORDER BY RANDOM() LIMIT ?",
                        (count * 2,),
                    ).fetchall()
                if norm_cefr != "ALL" and len(srows) < count:
                    srows = list(srows) + conn.execute(
                        "SELECT * FROM game_sentences ORDER BY RANDOM() LIMIT ?",
                        (count * 2,),
                    ).fetchall()
                for r in srows:
                    d = dict(r)
                    sent = str(d.get("sentence_en") or "").strip()
                    if not _is_clean_english_sentence(sent) or sent.lower() in seen_s:
                        continue
                    try:
                        toks = [str(x) for x in json.loads(d.get("tokens_json") or "[]") if str(x).strip()]
                    except Exception:
                        toks = []
                    if len(toks) < 3:
                        toks = _game_tokenize_sentence(sent)
                    if len(toks) < 3:
                        continue
                    seen_s.add(sent.lower())
                    items.append({
                        "id": d.get("id"),
                        "sentence_en": sent,
                        "meaning_vi": str(d.get("meaning_vi") or "").strip(),
                        "tokens": _game_shuffle_distinct(toks),
                        "answer_tokens": toks,
                        "grammar_note_vi": str(d.get("grammar_note_vi") or "").strip(),
                        "topic": str(d.get("topic") or "General").strip(),
                        "cefr": str(d.get("cefr") or "B1").strip(),
                    })
                    if len(items) >= count:
                        break

            if len(items) < count and _ro_table_exists(conn, "k12_vocab_items"):
                krows = conn.execute(
                    """
                    SELECT k.id, k.word, k.meaning_vi, k.example_en, u.title, u.cefr
                    FROM k12_vocab_items k
                    JOIN k12_units u ON u.id = k.unit_id
                    WHERE length(coalesce(k.example_en,'')) BETWEEN 16 AND 110
                      AND coalesce(k.pos,'') != 'ielts_trap'
                      AND k.example_en NOT LIKE '%->%'
                      AND k.example_en NOT LIKE '%|%'
                      AND k.example_en NOT LIKE 'Pay close attention%'
                      AND k.example_en NOT LIKE 'We learn the word%'
                    ORDER BY RANDOM() LIMIT ?
                    """,
                    (count * 3,),
                ).fetchall()
                for r in krows:
                    sent = str(r["example_en"] or "").strip()
                    if not _is_clean_english_sentence(sent) or sent.lower() in seen_s:
                        continue
                    toks = _game_tokenize_sentence(sent)
                    if not (4 <= len(toks) <= 15):
                        continue
                    seen_s.add(sent.lower())
                    items.append({
                        "id": r["id"],
                        "sentence_en": sent,
                        "meaning_vi": f"Từ khóa '{r['word']}': {r['meaning_vi']}",
                        "tokens": _game_shuffle_distinct(toks),
                        "answer_tokens": toks,
                        "grammar_note_vi": f"Chú ý trật tự từ và ngữ cảnh của '{r['word']}'.",
                        "topic": str(r["title"] or "K-12").strip(),
                        "cefr": str(r["cefr"] or "A2").strip(),
                    })
                    if len(items) >= count:
                        break
            return items

        # norm_mode == "collocation_hunter"
        items = []
        seen_p: set[str] = set()
        if _ro_table_exists(conn, "game_collocations"):
            if norm_cefr != "ALL":
                crows = conn.execute(
                    "SELECT * FROM game_collocations WHERE upper(cefr) = ? ORDER BY RANDOM() LIMIT ?",
                    (norm_cefr, count * 2),
                ).fetchall()
            else:
                crows = conn.execute(
                    "SELECT * FROM game_collocations ORDER BY RANDOM() LIMIT ?",
                    (count * 2,),
                ).fetchall()
            if norm_cefr != "ALL" and len(crows) < count:
                crows = list(crows) + conn.execute(
                    "SELECT * FROM game_collocations ORDER BY RANDOM() LIMIT ?",
                    (count * 2,),
                ).fetchall()
            fallback_ans = [str(r["answer_word"]).strip() for r in crows if str(r["answer_word"] or "").strip()]
            for r in crows:
                d = dict(r)
                ans = str(d.get("answer_word") or "").strip()
                phrase = str(d.get("phrase_en") or "").strip()
                if not ans or not phrase or phrase.lower() in seen_p:
                    continue
                seen_p.add(phrase.lower())
                try:
                    dists = [str(x).strip() for x in json.loads(d.get("distractors_json") or "[]") if str(x).strip()]
                except Exception:
                    dists = []
                dists = [x for x in dists if x.lower() != ans.lower()]
                for alt in fallback_ans:
                    if len(dists) >= 3:
                        break
                    if alt.lower() != ans.lower() and alt.lower() not in {x.lower() for x in dists}:
                        dists.append(alt)
                opts = [ans] + dists[:3]
                random.shuffle(opts)
                items.append({
                    "id": d.get("id"),
                    "phrase_en": phrase,
                    "prompt_blank": str(d.get("prompt_blank") or "").strip(),
                    "answer": ans,
                    "options": opts,
                    "meaning_vi": str(d.get("meaning_vi") or "").strip(),
                    "example_en": str(d.get("example_en") or "").strip(),
                    "category": str(d.get("category") or "Collocation").strip(),
                    "cefr": str(d.get("cefr") or "B1").strip(),
                })
                if len(items) >= count:
                    break

        if len(items) < count and _ro_table_exists(conn, "k12_vocab_items"):
            krows = conn.execute(
                """
                SELECT k.id, k.word, k.meaning_vi, k.example_en, k.pos, u.cefr
                FROM k12_vocab_items k
                JOIN k12_units u ON u.id = k.unit_id
                WHERE length(coalesce(k.example_en,'')) > 16
                  AND coalesce(k.pos,'') != 'ielts_trap'
                  AND k.example_en NOT LIKE 'Pay close attention%'
                  AND k.example_en NOT LIKE 'We learn the word%'
                ORDER BY RANDOM() LIMIT ?
                """,
                (count * 4,),
            ).fetchall()
            word_pool = [str(r["word"] or "").strip() for r in krows if str(r["word"] or "").strip()]
            for r in krows:
                w = str(r["word"] or "").strip()
                ex = str(r["example_en"] or "").strip()
                if not w or w.lower() in seen_p:
                    continue
                if not re.search(rf"\b{re.escape(w)}\b", ex, flags=re.IGNORECASE):
                    continue
                seen_p.add(w.lower())
                blank = re.sub(rf"\b{re.escape(w)}\b", "_____", ex, count=1, flags=re.IGNORECASE)
                dists: list[str] = []
                for cand in word_pool:
                    if cand.lower() != w.lower() and cand.lower() not in {x.lower() for x in dists}:
                        dists.append(cand)
                    if len(dists) >= 3:
                        break
                opts = [w] + dists[:3]
                random.shuffle(opts)
                items.append({
                    "id": r["id"],
                    "phrase_en": w,
                    "prompt_blank": blank,
                    "answer": w,
                    "options": opts,
                    "meaning_vi": str(r["meaning_vi"] or "").strip(),
                    "example_en": ex,
                    "category": str(r["pos"] or "Vocabulary").strip(),
                    "cefr": str(r["cefr"] or "B1").strip(),
                })
                if len(items) >= count:
                    break
        return items

    items = await run_ro_db(_q)
    if norm_cefr != "ALL":
        items = [item for item in items if str(item.get("cefr") or "").upper() == norm_cefr]
    return {
        "mode": norm_mode,
        "cefr": norm_cefr,
        "count": len(items),
        "items": items,
    }


@app.post("/api/games/complete")
async def complete_game_round(payload: GameCompletePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    mode = re.sub(r"[^a-z0-9_]", "", (payload.mode or "").strip().lower()) or "vocab_blitz"
    xp_earned = max(10, min(250, int(payload.correct) * 10 + int(payload.max_combo) * 4))
    item_key = f"game:{mode}"

    prev = await cloud_db.query_one(
        "SELECT best_score, meta_json FROM user_progress WHERE user_id = ? AND kind = 'game' AND item_key = ?",
        (uid, item_key),
    )
    prev_meta: dict[str, Any] = {}
    if prev:
        try:
            prev_meta = json.loads(prev.get("meta_json") or "{}")
        except Exception:
            prev_meta = {}

    prev_best = int(float((prev or {}).get("best_score") or 0))
    attempt_id = re.sub(r"[^A-Za-z0-9_.\-]", "", str(payload.attempt_id or ""))[:80]
    recent_attempts = [str(x) for x in (prev_meta.get("recent_attempt_ids") or [])][-19:]
    if attempt_id and attempt_id in recent_attempts:
        cur_profile = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
        safe_profile = await _sanitize_user(cur_profile or {"user_id": uid, "xp": 0, "level": 1})
        return {
            "ok": True,
            "deduplicated": True,
            "mode": mode,
            "xp_earned": 0,
            "best_score": prev_best,
            "is_new_record": False,
            "plays": int(prev_meta.get("plays") or 0),
            "profile": safe_profile,
        }

    new_score = int(payload.score)
    is_new_record = new_score > prev_best
    best_score = max(prev_best, new_score)
    plays = int(prev_meta.get("plays") or 0) + 1
    max_combo = max(int(prev_meta.get("max_combo") or 0), int(payload.max_combo))
    accuracy = round((int(payload.correct) / max(1, int(payload.total))) * 100, 1)
    if attempt_id:
        recent_attempts.append(attempt_id)

    meta = {
        "plays": plays,
        "last_score": new_score,
        "last_accuracy": accuracy,
        "max_combo": max_combo,
        "last_cefr": (payload.cefr or "ALL").strip().upper() or "ALL",
        "recent_attempt_ids": recent_attempts,
    }
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'game', ?, 1, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = MAX(user_progress.best_score, excluded.best_score),
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, item_key, float(best_score), json.dumps(meta, ensure_ascii=False), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    profile = await cloud_db.record_study_and_xp(
        uid,
        skill=f"game_{mode}",
        minutes_spent=max(1, int(payload.duration_sec) // 60),
        xp_earned=xp_earned,
    )
    safe_profile = await _sanitize_user(profile)
    return {
        "ok": True,
        "mode": mode,
        "xp_earned": xp_earned,
        "best_score": best_score,
        "is_new_record": is_new_record,
        "plays": plays,
        "profile": safe_profile,
    }


@app.get("/api/games/stats")
async def get_games_stats(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    rows = await cloud_db.query_all(
        "SELECT item_key, best_score, meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'game'",
        (uid,),
    )
    stats: dict[str, Any] = {}
    for r in rows:
        key = str(r.get("item_key") or "")
        mode_name = key[5:] if key.startswith("game:") else key
        try:
            meta = json.loads(r.get("meta_json") or "{}")
        except Exception:
            meta = {}
        stats[mode_name] = {
            "best_score": int(float(r.get("best_score") or 0)),
            "plays": int(meta.get("plays") or 0),
            "max_combo": int(meta.get("max_combo") or 0),
            "last_score": int(meta.get("last_score") or 0),
            "last_accuracy": float(meta.get("last_accuracy") or 0),
            "updated_at": r.get("updated_at") or "",
        }
    return {"stats": stats}


@app.get("/api/games/sentences")
async def get_v5_game_sentences(
    cefr: str = Query("ALL", max_length=16),
    limit: int = Query(20, ge=1, le=60),
) -> dict[str, Any]:
    norm_cefr = (cefr or "ALL").strip().upper() or "ALL"

    def _q() -> list[dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            if not _ro_table_exists(conn, "v5_game_sentences"):
                return []
            if norm_cefr != "ALL":
                rows = conn.execute(
                    "SELECT * FROM v5_game_sentences WHERE upper(cefr) = ? ORDER BY RANDOM() LIMIT ?",
                    (norm_cefr, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM v5_game_sentences ORDER BY RANDOM() LIMIT ?",
                    (limit,),
                ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                try:
                    d["tokens"] = json.loads(d.pop("tokens_json", "[]") or "[]")
                except Exception:
                    d["tokens"] = _game_tokenize_sentence(d.get("sentence_en", ""))
                out.append(d)
            return out
        finally:
            conn.close()

    items = await asyncio.to_thread(_q)
    return {"cefr": norm_cefr, "count": len(items), "items": items}


@app.get("/api/games/world-data")
async def get_v5_game_world_data() -> dict[str, Any]:
    def _q() -> dict[str, Any]:
        conn = _open_ultra_ro()
        try:
            quests: list[dict[str, Any]] = []
            if _ro_table_exists(conn, "v5_game_odyssey_quests"):
                for r in conn.execute("SELECT * FROM v5_game_odyssey_quests ORDER BY order_index ASC").fetchall():
                    d = dict(r)
                    try:
                        d["challenges"] = json.loads(d.pop("challenges_json", "[]") or "[]")
                    except Exception:
                        d["challenges"] = []
                    quests.append(d)

            scenarios: list[dict[str, Any]] = []
            if _ro_table_exists(conn, "v5_english_life_scenarios"):
                for r in conn.execute("SELECT * FROM v5_english_life_scenarios ORDER BY id ASC").fetchall():
                    d = dict(r)
                    try:
                        d["nodes"] = json.loads(d.pop("nodes_json", "{}") or "{}")
                    except Exception:
                        d["nodes"] = {}
                    scenarios.append(d)

            sent_count = (
                int(conn.execute("SELECT COUNT(*) FROM v5_game_sentences").fetchone()[0])
                if _ro_table_exists(conn, "v5_game_sentences")
                else 0
            )
            return {
                "quests": quests,
                "life_scenarios": scenarios,
                "sentences_count": sent_count,
            }
        finally:
            conn.close()

    return await asyncio.to_thread(_q)


@app.get("/api/games/save/{game_id}")
async def get_v5_game_save(game_id: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    clean_gid = re.sub(r"[^a-z0-9_]", "", (game_id or "").strip().lower())
    if not clean_gid:
        raise HTTPException(status_code=400, detail="Invalid game_id")
    row = await cloud_db.query_one(
        "SELECT game_id, state_json, high_score, updated_at FROM game_saves WHERE user_id = ? AND game_id = ?",
        (uid, clean_gid),
    )
    if not row:
        return {"ok": True, "game_id": clean_gid, "found": False, "state": {}, "high_score": 0}
    try:
        state = json.loads(row.get("state_json") or "{}")
    except Exception:
        state = {}
    return {
        "ok": True,
        "game_id": clean_gid,
        "found": True,
        "state": state if isinstance(state, dict) else {},
        "high_score": int(row.get("high_score") or 0),
        "updated_at": row.get("updated_at") or "",
    }


@app.put("/api/games/save/{game_id}")
async def put_v5_game_save(game_id: str, payload: GameSavePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    clean_gid = re.sub(r"[^a-z0-9_]", "", (game_id or "").strip().lower())
    if not clean_gid:
        raise HTTPException(status_code=400, detail="Invalid game_id")
    state_json = json.dumps(payload.state or {}, ensure_ascii=False)
    if len(state_json.encode("utf-8")) > 65536:
        raise HTTPException(status_code=413, detail="Game save state too large")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        """
        INSERT INTO game_saves(user_id, game_id, state_json, high_score, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, game_id) DO UPDATE SET
            state_json = excluded.state_json,
            high_score = MAX(game_saves.high_score, excluded.high_score),
            updated_at = excluded.updated_at
        """,
        (uid, clean_gid, state_json, int(payload.high_score), now_str),
    )
    row = await cloud_db.query_one(
        "SELECT high_score, updated_at FROM game_saves WHERE user_id = ? AND game_id = ?",
        (uid, clean_gid),
    )
    return {
        "ok": True,
        "game_id": clean_gid,
        "high_score": int((row or {}).get("high_score") or payload.high_score),
        "updated_at": (row or {}).get("updated_at") or now_str,
    }


# ---------------------------------------------------------------------------
# Ultra Educational Modules (Writing Academy, Transformations, Knowledge, K12 S1)
# ---------------------------------------------------------------------------
def _open_ultra_ro() -> sqlite3.Connection:
    ultra_db = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
    if not ultra_db.exists():
        raise HTTPException(status_code=503, detail="Ultra curriculum database not found.")
    conn = sqlite3.connect(ultra_db.resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _norm_sentence(text: str) -> str:
    s = (text or "").strip().lower()
    for a, b in (
        ("don't", "do not"), ("doesn't", "does not"), ("didn't", "did not"),
        ("won't", "will not"), ("can't", "cannot"), ("couldn't", "could not"),
        ("wouldn't", "would not"), ("hadn't", "had not"), ("hasn't", "has not"),
        ("haven't", "have not"), ("isn't", "is not"), ("aren't", "are not"),
        ("i'm", "i am"), ("it's", "it is"), ("he's", "he is"), ("she's", "she is"),
        ("we're", "we are"), ("they're", "they are"), ("i've", "i have"),
    ):
        s = re.sub(r"\b" + re.escape(a) + r"\b", b, s)
    s = re.sub(r"[.,!?;:\"'`]+", " ", s)
    return " ".join(s.split())


class UltraGradePayload(BaseModel):
    lesson_id: str = Field("", max_length=64)
    answers: dict[str, str] = Field(default_factory=dict)


@app.get("/api/ai/diagnostics")
async def get_ai_tutor_diagnostics(request: Request) -> dict[str, Any]:
    """Deterministic diagnostic profile computed solely from real learner history."""
    uid = resolve_user_id(request)
    attempts = await cloud_db.query_all(
        "SELECT exam_id, exam_type, skill, score_raw, max_score, score_converted, created_at FROM exam_attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
        (uid,),
    )
    weak_rows = await cloud_db.query_all(
        "SELECT tag, label_vi, miss_count, total_attempts FROM weak_topics WHERE user_id = ? AND miss_count > 0 ORDER BY miss_count DESC LIMIT 8",
        (uid,),
    )
    srs_rows = await cloud_db.query_all(
        "SELECT status, COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? GROUP BY status",
        (uid,),
    )
    today = date.today().isoformat()
    due_row = await cloud_db.query_one(
        "SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? AND next_review_date <= ?",
        (uid, today),
    )
    due_cnt = int((due_row or {}).get("cnt") or 0)
    srs_map = {r["status"]: int(r["cnt"]) for r in srs_rows}

    skill_scores: dict[str, list[float]] = {}
    for a in attempts:
        raw = a.get("score_raw")
        mx = a.get("max_score")
        if raw is not None and mx and float(mx) > 0:
            sk = str(a.get("skill") or "general").lower()
            skill_scores.setdefault(sk, []).append(round(float(raw) / float(mx) * 100.0, 1))

    skill_summary = {
        sk: {"attempts": len(vals), "avg_accuracy_pct": round(sum(vals) / len(vals), 1)}
        for sk, vals in skill_scores.items()
    }
    weakest_skill = min(skill_summary.items(), key=lambda kv: kv[1]["avg_accuracy_pct"])[0] if skill_summary else ""
    recommendations: list[dict[str, str]] = []
    if due_cnt > 0:
        recommendations.append({
            "priority": "high",
            "action": "vocab",
            "title_vi": f"Ôn ngay {due_cnt} thẻ từ vựng SM-2 đến hạn",
            "reason_vi": "Giữ trí nhớ dài hạn trước khi học bài mới.",
        })
    if weak_rows:
        top_w = weak_rows[0]
        recommendations.append({
            "priority": "high",
            "action": "writing-academy",
            "title_vi": f"Luyện bẫy sai nhiều nhất: {top_w.get('label_vi') or top_w['tag']}",
            "reason_vi": f"Đã sai {top_w['miss_count']}/{top_w['total_attempts']} lượt câu hỏi.",
        })
    if weakest_skill:
        recommendations.append({
            "priority": "medium",
            "action": "exams",
            "title_vi": f"Củng cố kỹ năng {weakest_skill} ({skill_summary[weakest_skill]['avg_accuracy_pct']}%)",
            "reason_vi": "Kỹ năng có độ chính xác trung bình thấp nhất trong lịch sử thi gần đây.",
        })
    if not recommendations:
        recommendations.append({
            "priority": "starter",
            "action": "writing-academy",
            "title_vi": "Khởi động với Pre-A1–C2 Grammar hoặc Sentence Transformation",
            "reason_vi": "Chưa có dữ liệu lỗi sai — hãy làm 1 bài luyện để hệ thống dựng hồ sơ năng lực.",
        })

    return {
        "user_id": uid,
        "exam_attempts_analyzed": len(attempts),
        "skill_summary": skill_summary,
        "weak_topics": weak_rows,
        "srs_due": due_cnt,
        "srs_totals": srs_map,
        "recommendations": recommendations,
    }


@app.get("/api/ultra/writing-academy")
async def get_writing_academy(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> list[dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            lessons = [dict(r) for r in conn.execute("SELECT * FROM writing_academy_lessons ORDER BY level_order ASC")]
            exs = [dict(r) for r in conn.execute("SELECT * FROM writing_academy_exercises ORDER BY lesson_id, order_index ASC")]
        finally:
            conn.close()
        ex_map: dict[str, list[dict[str, Any]]] = {}
        for ex in exs:
            ex["accepted_answers"] = json.loads(ex.pop("accepted_answers_json", "[]") or "[]")
            ex_map.setdefault(ex["lesson_id"], []).append(ex)
        for l in lessons:
            l["objectives"] = json.loads(l.pop("objectives_json", "[]") or "[]")
            l["patterns"] = json.loads(l.pop("patterns_json", "[]") or "[]")
            l["exercises"] = ex_map.get(l["id"], [])
        return lessons

    lessons = await asyncio.to_thread(_q)
    prog_rows = await cloud_db.query_all("SELECT item_key, best_score, meta_json FROM user_progress WHERE user_id = ? AND kind = 'writing_academy'", (uid,))
    progress = {r["item_key"]: {"best_score": r["best_score"], "meta": json.loads(r["meta_json"] or "{}")} for r in prog_rows}
    return {"lessons": lessons, "progress": progress, "count": len(lessons)}


@app.post("/api/ultra/writing-academy/grade")
async def grade_writing_academy(payload: UltraGradePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> list[dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            if payload.lesson_id:
                rows = conn.execute("SELECT * FROM writing_academy_exercises WHERE lesson_id = ? ORDER BY order_index ASC", (payload.lesson_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM writing_academy_exercises ORDER BY lesson_id, order_index ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    exercises = await asyncio.to_thread(_q)
    if payload.lesson_id and not exercises:
        raise HTTPException(status_code=404, detail="Writing Academy lesson not found")

    results = []
    correct = 0
    for ex in exercises:
        eid = ex["id"]
        if not payload.lesson_id and eid not in payload.answers:
            continue
        user_ans = str(payload.answers.get(eid, "")).strip()
        accepted = json.loads(ex.get("accepted_answers_json") or "[]")
        norm_u = _norm_sentence(user_ans)
        is_ok = bool(norm_u) and any(norm_u == _norm_sentence(a) for a in accepted)
        if is_ok:
            correct += 1
        results.append({
            "id": eid,
            "user_answer": user_ans,
            "is_correct": is_ok,
            "sample_answer": accepted[0] if accepted else "",
            "accepted_answers": accepted,
            "explanation_vi": ex["explanation_vi"],
        })

    total = max(1, len(results))
    pct = round(correct / total * 100, 1)
    if payload.lesson_id:
        mistakes = [r["id"] for r in results if not r["is_correct"]]
        await cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'writing_academy', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
                completed = MAX(user_progress.completed, excluded.completed),
                best_score = MAX(user_progress.best_score, excluded.best_score),
                meta_json = excluded.meta_json,
                updated_at = excluded.updated_at
            """,
            (uid, payload.lesson_id, 1 if correct == total else 0, pct, json.dumps({"mistakes": mistakes, "correct": correct, "total": total}), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
    return {"ok": True, "correct": correct, "total": len(results), "score_pct": pct, "results": results}


@app.get("/api/ultra/transformations")
async def get_transformations(
    request: Request,
    category: str = Query("", max_length=60),
    difficulty: str = Query("", max_length=16),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        conn = _open_ultra_ro()
        try:
            cats = [
                {"category": r["category"], "category_vi": r["category_vi"], "count": r["cnt"]}
                for r in conn.execute("SELECT category, category_vi, COUNT(*) AS cnt FROM sentence_transformations GROUP BY category, category_vi ORDER BY MIN(rowid)")
            ]
            where = ["1=1"]
            params: list[Any] = []
            if category.strip():
                where.append("lower(category) = lower(?)")
                params.append(category.strip())
            if difficulty.strip():
                where.append("upper(difficulty) = upper(?)")
                params.append(difficulty.strip())
            if q.strip():
                like = f"%{q.strip()}%"
                where.append("(prompt LIKE ? OR keyword LIKE ? OR category LIKE ?)")
                params.extend([like, like, like])
            items = []
            for r in conn.execute(f"SELECT * FROM sentence_transformations WHERE {' AND '.join(where)} ORDER BY rowid ASC", params):
                d = dict(r)
                d["accepted_answers"] = json.loads(d.pop("accepted_answers_json", "[]") or "[]")
                items.append(d)
            return cats, items
        finally:
            conn.close()

    categories, items = await asyncio.to_thread(_q)
    mistake_row = await cloud_db.query_one("SELECT meta_json FROM user_progress WHERE user_id = ? AND kind = 'transformations' AND item_key = 'mistakes'", (uid,))
    mistake_ids = json.loads((mistake_row or {}).get("meta_json") or "{}").get("ids", [])
    return {"categories": categories, "items": items, "total": len(items), "mistake_ids": mistake_ids}


@app.post("/api/ultra/transformations/grade")
async def grade_transformations(payload: UltraGradePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> dict[str, dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            return {r["id"]: dict(r) for r in conn.execute("SELECT * FROM sentence_transformations")}
        finally:
            conn.close()

    bank = await asyncio.to_thread(_q)
    results = []
    correct = 0
    new_mistakes = []
    cleared = set()
    for qid, raw_ans in payload.answers.items():
        item = bank.get(qid)
        if not item:
            continue
        user_ans = str(raw_ans or "").strip()
        accepted = json.loads(item.get("accepted_answers_json") or "[]")
        norm_u = _norm_sentence(user_ans)
        is_ok = bool(norm_u) and any(norm_u == _norm_sentence(a) for a in accepted)
        if is_ok:
            correct += 1
            cleared.add(qid)
        else:
            new_mistakes.append(qid)
        results.append({
            "id": qid,
            "user_answer": user_ans,
            "is_correct": is_ok,
            "sample_answer": accepted[0] if accepted else "",
            "accepted_answers": accepted,
            "explanation_vi": item["explanation_vi"],
        })

    prev_row = await cloud_db.query_one("SELECT meta_json FROM user_progress WHERE user_id = ? AND kind = 'transformations' AND item_key = 'mistakes'", (uid,))
    prev_ids = set(json.loads((prev_row or {}).get("meta_json") or "{}").get("ids", []))
    merged_mistakes = sorted((prev_ids - cleared) | set(new_mistakes))
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'transformations', 'mistakes', 0, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            best_score = MAX(user_progress.best_score, excluded.best_score),
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, float(correct), json.dumps({"ids": merged_mistakes}), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    return {"ok": True, "correct": correct, "total": len(results), "results": results, "mistake_ids": merged_mistakes}


@app.get("/api/ultra/knowledge")
async def get_knowledge_topics(domain: str = Query("", max_length=60), esp: str = Query("", max_length=60)) -> dict[str, Any]:
    def _q() -> list[dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            rows = [dict(r) for r in conn.execute("SELECT * FROM knowledge_topics ORDER BY rowid ASC")]
        finally:
            conn.close()
        out = []
        for d in rows:
            d["esp_tags"] = json.loads(d.pop("esp_tags_json", "[]") or "[]")
            d["vocab"] = json.loads(d.pop("vocab_json", "[]") or "[]")
            d["quiz"] = json.loads(d.pop("quiz_json", "[]") or "[]")
            d["discussion"] = json.loads(d.pop("discussion_json", "[]") or "[]")
            if domain.strip() and domain.strip().lower() not in d["domain"].lower():
                continue
            if esp.strip() and not any(esp.strip().lower() in t.lower() for t in d["esp_tags"]):
                continue
            out.append(d)
        return out

    topics = await asyncio.to_thread(_q)
    return {"topics": topics, "total": len(topics)}


@app.get("/api/ultra/k12-revision")
async def get_k12_revision(grade: int | None = Query(None, ge=2, le=5)) -> dict[str, Any]:
    def _q() -> dict[str, Any]:
        conn = _open_ultra_ro()
        try:
            packs_raw = (
                conn.execute("SELECT * FROM k12_semester_packs WHERE grade = ? ORDER BY grade ASC", (grade,)).fetchall()
                if grade is not None
                else conn.execute("SELECT * FROM k12_semester_packs ORDER BY grade ASC").fetchall()
            )
            packs = []
            for r in packs_raw:
                p = dict(r)
                p["units"] = json.loads(p.pop("units_json", "[]") or "[]")
                p["vocab"] = json.loads(p.pop("vocab_json", "[]") or "[]")
                p["grammar"] = json.loads(p.pop("grammar_json", "[]") or "[]")
                p["speaking_prompts"] = json.loads(p.pop("speaking_prompts_json", "[]") or "[]")
                p["listening_scripts"] = json.loads(p.pop("listening_scripts_json", "[]") or "[]")
                p["midterm_quiz"] = json.loads(p.pop("midterm_quiz_json", "[]") or "[]")
                p["final_quiz"] = json.loads(p.pop("final_quiz_json", "[]") or "[]")
                packs.append(p)
            matrix = []
            for m in conn.execute("SELECT * FROM k12_coverage_matrix ORDER BY grade_order ASC"):
                dm = dict(m)
                dm["skills"] = json.loads(dm.pop("skills_json", "[]") or "[]")
                matrix.append(dm)
            stage_packs = []
            has_stages = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='k12_stage_packs'").fetchone())
            if has_stages:
                for sp in conn.execute("SELECT * FROM k12_stage_packs ORDER BY stage_order ASC"):
                    sd = dict(sp)
                    sd["phonics_songs"] = json.loads(sd.pop("phonics_songs_json", "[]") or "[]")
                    sd["stories"] = json.loads(sd.pop("stories_json", "[]") or "[]")
                    sd["units"] = json.loads(sd.pop("units_json", "[]") or "[]")
                    sd["vocab"] = json.loads(sd.pop("vocab_json", "[]") or "[]")
                    sd["quiz"] = json.loads(sd.pop("quiz_json", "[]") or "[]")
                    stage_packs.append(sd)
            return {"packs": packs, "coverage_matrix": matrix, "stage_packs": stage_packs}
        finally:
            conn.close()

    return await asyncio.to_thread(_q)


@app.get("/api/ultra/k12-units")
async def get_k12_units(
    request: Request,
    grade_order: int | None = Query(None, ge=0, le=12),
    semester: int | None = Query(None, ge=1, le=2),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> dict[str, Any]:
        conn = _open_ultra_ro()
        try:
            if not bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='k12_units'").fetchone()):
                return {"units": [], "total": 0, "grades": []}
            where = []
            params: list[Any] = []
            if grade_order is not None:
                where.append("grade_order = ?")
                params.append(grade_order)
            if semester is not None:
                where.append("semester = ?")
                params.append(semester)
            if q.strip():
                like = f"%{q.strip().lower()}%"
                where.append("(lower(title) LIKE ? OR lower(title_vi) LIKE ? OR lower(curriculum) LIKE ?)")
                params.extend([like, like, like])
            sql = "SELECT * FROM k12_units" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY grade_order ASC, semester ASC, unit_number ASC"
            rows = conn.execute(sql, params).fetchall()
            units = []
            for r in rows:
                u = dict(r)
                u["objectives"] = json.loads(u.pop("objectives_json", "[]") or "[]")
                u["vocab"] = json.loads(u.pop("vocab_json", "[]") or "[]")
                u["grammar"] = json.loads(u.pop("grammar_json", "{}") or "{}")
                u["pronunciation"] = json.loads(u.pop("pronunciation_json", "{}") or "{}")
                u["skills"] = json.loads(u.pop("skills_json", "{}") or "{}")
                u["quiz"] = json.loads(u.pop("quiz_json", "[]") or "[]")
                units.append(u)
            grades = [
                {"grade_order": r["grade_order"], "grade_label": r["grade_label"], "stage_band": r["stage_band"], "cefr": r["cefr"], "unit_count": r["cnt"]}
                for r in conn.execute("SELECT grade_order, grade_label, stage_band, cefr, COUNT(*) AS cnt FROM k12_units GROUP BY 1,2,3,4 ORDER BY grade_order ASC")
            ]
            return {"units": units, "total": len(units), "grades": grades}
        finally:
            conn.close()

    data = await asyncio.to_thread(_q)
    prog_rows = await cloud_db.query_all("SELECT item_key, completed, best_score FROM user_progress WHERE user_id = ? AND kind = 'k12_unit'", (uid,))
    data["progress"] = {r["item_key"]: {"completed": int(r["completed"]), "best_score": r["best_score"]} for r in prog_rows}
    return data


@app.post("/api/ultra/k12-units/grade")
async def grade_k12_unit(payload: UltraGradePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)

    def _q() -> dict[str, Any] | None:
        conn = _open_ultra_ro()
        try:
            row = conn.execute("SELECT id, title, quiz_json FROM k12_units WHERE id = ?", (payload.lesson_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    unit = await asyncio.to_thread(_q)
    if not unit:
        raise HTTPException(status_code=404, detail="K12 unit not found")
    quiz = json.loads(unit.get("quiz_json") or "[]")
    correct = 0
    results = []
    for item in quiz:
        qid = str(item.get("id") or "")
        user_ans = str(payload.answers.get(qid, "")).strip()
        ans = str(item.get("answer") or "").strip()
        ok = bool(user_ans) and user_ans.casefold() == ans.casefold()
        if ok:
            correct += 1
        results.append({"id": qid, "user_answer": user_ans, "is_correct": ok, "answer": ans, "explanation_vi": item.get("explanation_vi", "")})
    total = max(1, len(quiz))
    pct = round(correct / total * 100, 1)
    xp_gain = correct * 10
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'k12_unit', ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = MAX(user_progress.completed, excluded.completed),
            best_score = MAX(user_progress.best_score, excluded.best_score),
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, payload.lesson_id, 1 if correct >= (total - 1) else 0, pct, json.dumps({"correct": correct, "total": len(quiz)}), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    if xp_gain > 0:
        await cloud_db.execute("UPDATE users SET xp = xp + ? WHERE id = ?", (xp_gain, uid))
    return {"ok": True, "unit_id": payload.lesson_id, "correct": correct, "total": len(quiz), "score_pct": pct, "xp_gained": xp_gain, "results": results}


@app.get("/api/ultra/grammar")
async def get_ultra_grammar(
    request: Request,
    cefr: str = Query("", max_length=12),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> dict[str, Any]:
        conn = _open_ultra_ro()
        try:
            has_tbl = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='grammar_lessons'").fetchone())
            if not has_tbl:
                return {"lessons": [], "cefr_bands": [], "total_lessons": 0, "total_drills": 0}
            bands = [
                {"cefr": r["cefr"], "count": r["cnt"]}
                for r in conn.execute("SELECT cefr, COUNT(*) AS cnt FROM grammar_lessons GROUP BY cefr, cefr_order ORDER BY cefr_order ASC")
            ]
            where = ["1=1"]
            params: list[Any] = []
            if cefr.strip():
                where.append("lower(cefr) = lower(?)")
                params.append(cefr.strip())
            if q.strip():
                like = f"%{q.strip()}%"
                where.append("(title LIKE ? OR title_vi LIKE ? OR formula LIKE ?)")
                params.extend([like, like, like])
            lessons = [
                dict(r)
                for r in conn.execute(
                    f"SELECT * FROM grammar_lessons WHERE {' AND '.join(where)} ORDER BY cefr_order ASC, lesson_order ASC",
                    params,
                )
            ]
            drills_by_lesson: dict[str, list[dict[str, Any]]] = {}
            total_drills = 0
            for dr in conn.execute("SELECT * FROM grammar_drills ORDER BY lesson_id, order_index ASC"):
                dd = dict(dr)
                dd["options"] = json.loads(dd.pop("options_json", "[]") or "[]")
                dd["accepted_answers"] = json.loads(dd.pop("accepted_answers_json", "[]") or "[]")
                drills_by_lesson.setdefault(dd["lesson_id"], []).append(dd)
                total_drills += 1
            for ls in lessons:
                ls["examples"] = json.loads(ls.pop("examples_json", "[]") or "[]")
                ls["drills"] = drills_by_lesson.get(ls["id"], [])
            return {
                "lessons": lessons,
                "cefr_bands": bands,
                "total_lessons": len(lessons),
                "total_drills": total_drills,
            }
        finally:
            conn.close()

    data = await asyncio.to_thread(_q)
    prog_rows = await cloud_db.query_all("SELECT item_key, best_score FROM user_progress WHERE user_id = ? AND kind = 'ultra_grammar'", (uid,))
    data["progress"] = {r["item_key"]: r["best_score"] for r in prog_rows}
    return data


@app.post("/api/ultra/grammar/grade")
async def grade_ultra_grammar(payload: UltraGradePayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    def _q() -> list[dict[str, Any]]:
        conn = _open_ultra_ro()
        try:
            if payload.lesson_id:
                rows = conn.execute("SELECT * FROM grammar_drills WHERE lesson_id = ? ORDER BY order_index ASC", (payload.lesson_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM grammar_drills ORDER BY lesson_id, order_index ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    drills = await asyncio.to_thread(_q)
    if payload.lesson_id and not drills:
        raise HTTPException(status_code=404, detail="Grammar lesson not found")

    results = []
    correct = 0
    for d in drills:
        did = d["id"]
        if not payload.lesson_id and did not in payload.answers:
            continue
        user_ans = str(payload.answers.get(did, "")).strip()
        accepted = json.loads(d.get("accepted_answers_json") or "[]")
        is_ok = bool(user_ans) and any(user_ans.lower() == str(a).strip().lower() for a in accepted)
        if is_ok:
            correct += 1
        results.append({
            "id": did,
            "user_answer": user_ans,
            "is_correct": is_ok,
            "sample_answer": accepted[0] if accepted else "",
            "explanation_vi": d["explanation_vi"],
        })
    total = max(1, len(results))
    pct = round(correct / total * 100, 1)
    if payload.lesson_id:
        await cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'ultra_grammar', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
                completed = MAX(user_progress.completed, excluded.completed),
                best_score = MAX(user_progress.best_score, excluded.best_score),
                meta_json = excluded.meta_json,
                updated_at = excluded.updated_at
            """,
            (uid, payload.lesson_id, 1 if correct == total else 0, pct, json.dumps({"correct": correct, "total": total}), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
    return {"ok": True, "correct": correct, "total": len(results), "score_pct": pct, "results": results}


@app.get("/api/ultra/resources/summary")
async def get_ultra_resource_summary() -> dict[str, Any]:
    def _q() -> dict[str, Any]:
        reg = PROJECT_ROOT / "data" / "resource_registry.sqlite"
        if not reg.exists():
            return {"sources": [], "state_counts": {}, "publication_eligible": 0}
        conn = sqlite3.connect(reg.resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            sources = [
                {
                    "source_id": r["source_id"],
                    "title": r["title"],
                    "attribution": r["attribution"],
                    "license": r["license"],
                    "discovery_status": r["discovery_status"],
                    "discovered_count": r["discovered_count"],
                }
                for r in conn.execute("SELECT source_id, title, attribution, license, discovery_status, discovered_count FROM resource_sources ORDER BY source_id")
            ]
            states = {r["verification_state"]: r["cnt"] for r in conn.execute("SELECT verification_state, COUNT(*) AS cnt FROM resource_items GROUP BY verification_state")}
            pub = conn.execute("SELECT COUNT(*) FROM resource_items WHERE publication_eligible = 1").fetchone()[0]
            return {"sources": sources, "state_counts": states, "publication_eligible": pub}
        finally:
            conn.close()

    return await asyncio.to_thread(_q)


# ---------------------------------------------------------------------------
# V5.6 + FINAL Modular Routers (Music Timing, Writing Journal, Admin, Arena, Dictionary)
# ---------------------------------------------------------------------------
try:
    from backend.music_timing_routes import router as _music_timing_router
    from backend.writing_journal_routes import router as _writing_journal_router
    from backend.admin_console_routes import router as _admin_console_router
    from backend.arena_multiplayer_routes import handle_arena_ws as _handle_arena_ws, router as _arena_multiplayer_router
    from backend.dictionary_sense_routes import router as _dictionary_sense_router
    from backend.zopa_companion_routes import init_zopa_companion_routes as _init_zopa_companion_routes, router as _zopa_companion_router
except ImportError:
    from music_timing_routes import router as _music_timing_router
    from writing_journal_routes import router as _writing_journal_router
    from admin_console_routes import router as _admin_console_router
    from arena_multiplayer_routes import handle_arena_ws as _handle_arena_ws, router as _arena_multiplayer_router
    from dictionary_sense_routes import router as _dictionary_sense_router
    from zopa_companion_routes import init_zopa_companion_routes as _init_zopa_companion_routes, router as _zopa_companion_router

_init_zopa_companion_routes(cloud_db, resolve_user_id)
app.include_router(_music_timing_router)
app.include_router(_writing_journal_router)
app.include_router(_admin_console_router)
app.include_router(_arena_multiplayer_router)
app.include_router(_dictionary_sense_router)
app.include_router(_zopa_companion_router)

try:
    from backend.smart_classroom_v17 import init_smart_classroom_v17 as _init_v17_cls, router as _v17_cls_router
    from backend.cefr_mastery_routes import init_cefr_mastery_routes as _init_v17_cefr, router as _v17_cefr_router
except ImportError:  # pragma: no cover
    from smart_classroom_v17 import init_smart_classroom_v17 as _init_v17_cls, router as _v17_cls_router  # type: ignore
    from cefr_mastery_routes import init_cefr_mastery_routes as _init_v17_cefr, router as _v17_cefr_router  # type: ignore

_init_v17_cls(cloud_db, resolve_user_id, _require_not_revoked_bearer, JWT_SECRET, ai_engine)
_init_v17_cefr(cloud_db, resolve_user_id)
app.include_router(_v17_cls_router)
app.include_router(_v17_cefr_router)

if _auto_storage_care is not None and getattr(_auto_storage_care, "router", None) is not None:
    app.include_router(_auto_storage_care.router)

if _visit_ai_engine is not None and getattr(_visit_ai_engine, "router", None) is not None:
    app.include_router(_visit_ai_engine.router)

if _zopacrawl_integration is not None and getattr(_zopacrawl_integration, "router", None) is not None:
    app.include_router(_zopacrawl_integration.router)

if _zopaspeech_engine is not None and getattr(_zopaspeech_engine, "router", None) is not None:
    app.include_router(_zopaspeech_engine.router)

if _zopagamehub_routes is not None and getattr(_zopagamehub_routes, "router", None) is not None:
    _zopagamehub_routes.init_zopagamehub_routes(cloud_db, resolve_user_id)
    app.include_router(_zopagamehub_routes.router)
    if getattr(_zopagamehub_routes, "router_v25", None) is not None:
        app.include_router(_zopagamehub_routes.router_v25)

try:
    from backend import real_media_routes as _real_media_routes
except ImportError:
    try:
        import real_media_routes as _real_media_routes  # type: ignore
    except ImportError:
        _real_media_routes = None

if _real_media_routes is not None and getattr(_real_media_routes, "router", None) is not None:
    app.include_router(_real_media_routes.router)

try:
    from backend import zopa_ota_routes as _zopa_ota_routes
except ImportError:
    try:
        import zopa_ota_routes as _zopa_ota_routes  # type: ignore
    except ImportError:
        _zopa_ota_routes = None

if _zopa_ota_routes is not None and getattr(_zopa_ota_routes, "router", None) is not None:
    app.include_router(_zopa_ota_routes.router)

for _opt_mod_name in (
    "knowledge_engine",
    "exam_blueprint_engine",
    "offline_pack_engine",
    "sync_queue_routes",
    "zopa_v26_skills_routes",
):
    _opt_mod = None
    try:
        _opt_mod = __import__(f"backend.{_opt_mod_name}", fromlist=["router"])
    except ImportError:
        try:
            _opt_mod = __import__(_opt_mod_name, fromlist=["router"])
        except ImportError:
            _opt_mod = None
    if _opt_mod is not None and getattr(_opt_mod, "router", None) is not None:
        app.include_router(_opt_mod.router)


@app.websocket("/ws/arena/{code}")
async def ws_arena_multiplayer_room(websocket: WebSocket, code: str) -> None:
    await _handle_arena_ws(websocket, code)


# ---------------------------------------------------------------------------
# Single Official Root Application Mount (+ Legacy /next/ Redirects)
# ---------------------------------------------------------------------------
NEXT_DIST_DIR = PROJECT_ROOT / "frontend_next" / "dist"
NO_CACHE_HEADERS = {"Cache-Control": "no-cache, no-store, must-revalidate"}

class RangeCachedStaticFiles(StaticFiles):
    """StaticFiles with HTTP Range (206), Accept-Ranges, ETag/304, multi-dir fallback, and immutable Cache-Control."""

    def __init__(
        self,
        *args: Any,
        cache_control: str = "public, max-age=31536000, immutable",
        extra_directories: list[str | os.PathLike[str]] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.cache_control = cache_control
        for extra in extra_directories or []:
            p_str = os.fspath(extra)
            if os.path.isdir(p_str) and p_str not in self.all_directories:
                self.all_directories.append(p_str)

    @staticmethod
    def _parse_range_header(range_header: str, file_size: int) -> tuple[int, int] | None:
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip(), re.IGNORECASE)
        if not m or file_size <= 0:
            return None
        s_raw, e_raw = m.group(1), m.group(2)
        if not s_raw and not e_raw:
            return None
        if not s_raw:
            suffix_len = int(e_raw)
            if suffix_len <= 0:
                return None
            start = max(0, file_size - suffix_len)
            end = file_size - 1
            return start, end
        start = int(s_raw)
        end = int(e_raw) if e_raw else (file_size - 1)
        if start >= file_size or start > end:
            return None
        return start, min(end, file_size - 1)

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        request_headers = Headers(scope=scope)
        base_resp = FileResponse(full_path, status_code=status_code, stat_result=stat_result)
        base_resp.headers["Accept-Ranges"] = "bytes"
        base_resp.headers["Cache-Control"] = self.cache_control
        etag = f'"{stat_result.st_size:x}-{stat_result.st_mtime_ns:x}"'
        base_resp.headers["ETag"] = etag

        range_hdr = request_headers.get("range", "").strip()
        if not range_hdr and self.is_not_modified(base_resp.headers, request_headers):
            return NotModifiedResponse(base_resp.headers)

        if range_hdr:
            file_size = int(stat_result.st_size)
            parsed = self._parse_range_header(range_hdr, file_size)
            if parsed is None:
                return Response(
                    status_code=416,
                    headers={
                        "Content-Range": f"bytes */{file_size}",
                        "Accept-Ranges": "bytes",
                        "Cache-Control": self.cache_control,
                        "ETag": etag,
                    },
                )
            start, end = parsed
            length = end - start + 1
            headers = {
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(length),
                "Accept-Ranges": "bytes",
                "Cache-Control": self.cache_control,
                "ETag": etag,
            }
            if "last-modified" in base_resp.headers:
                headers["Last-Modified"] = base_resp.headers["last-modified"]

            if scope.get("method") == "HEAD":
                return Response(status_code=206, media_type=base_resp.media_type, headers=headers)

            def _iter_slice():
                with open(full_path, "rb") as fh:
                    fh.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = fh.read(min(32768, rem))
                        if not chunk:
                            break
                        rem -= len(chunk)
                        yield chunk

            return StreamingResponse(
                _iter_slice(),
                status_code=206,
                media_type=base_resp.media_type,
                headers=headers,
            )

        return base_resp


if (NEXT_DIST_DIR / "index.html").is_file():
    @app.get("/")
    def serve_root_index() -> FileResponse:
        return FileResponse(str(NEXT_DIST_DIR / "index.html"), headers=NO_CACHE_HEADERS)

    @app.get("/sw.js")
    def serve_root_sw() -> Response:
        sw_path = NEXT_DIST_DIR / "sw.js"
        if not sw_path.is_file():
            sw_path = PROJECT_ROOT / "frontend_next" / "public" / "sw.js"
        if sw_path.is_file():
            return FileResponse(str(sw_path), media_type="application/javascript", headers=NO_CACHE_HEADERS)
        raise HTTPException(status_code=404, detail="Service Worker not found")

    @app.get("/manifest.json")
    def serve_root_manifest() -> FileResponse:
        mf = NEXT_DIST_DIR / "manifest.json"
        if not mf.is_file():
            mf = PROJECT_ROOT / "frontend_next" / "public" / "manifest.json"
        if mf.is_file():
            return FileResponse(str(mf), media_type="application/manifest+json", headers=NO_CACHE_HEADERS)
        raise HTTPException(status_code=404, detail="Manifest not found")

    @app.get("/favicon.ico")
    def serve_root_favicon() -> FileResponse:
        for cand in (
            NEXT_DIST_DIR / "favicon.ico",
            PROJECT_ROOT / "frontend_next" / "public" / "favicon.ico",
            NEXT_DIST_DIR / "assets" / "brand" / "favicon.ico",
        ):
            if cand.is_file():
                return FileResponse(str(cand), media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})
        raise HTTPException(status_code=404, detail="Favicon not found")

    @app.get("/index.html")
    def redirect_legacy_index_html() -> RedirectResponse:
        return RedirectResponse(url="/", status_code=302)

    @app.api_route("/js/{rest:path}", methods=["GET", "HEAD"])
    @app.api_route("/css/{rest:path}", methods=["GET", "HEAD"])
    @app.api_route("/vendor/{rest:path}", methods=["GET", "HEAD"])
    def legacy_portal_removed(rest: str = "") -> JSONResponse:
        return JSONResponse(status_code=410, content={"detail": "Legacy portal removed"})

    @app.get("/next")
    @app.get("/next/")
    def redirect_legacy_next_root(request: Request) -> RedirectResponse:
        qs = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(url=f"/{qs}", status_code=302)

    @app.get("/next/{rest:path}")
    def redirect_legacy_next_subpath(rest: str, request: Request) -> RedirectResponse:
        clean = (rest or "").lstrip("/")
        if clean.startswith(("app-assets/", "assets/", "games/")):
            qs = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(url=f"/{clean}{qs}", status_code=302)
        qs = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(url=f"/{qs}", status_code=302)

    app_assets_dir = NEXT_DIST_DIR / "app-assets"
    if app_assets_dir.is_dir():
        app.mount("/app-assets", RangeCachedStaticFiles(directory=str(app_assets_dir)), name="zopalish_app_assets")

    _RETIRED_GAME_SLUGS = (
        "neverwell-moor",
        "gothicvania-cemetery",
        "blob-knight",
        "memory-safari",
        "typeblaster",
        "typeemup",
        "word-sokoban",
        "clumsy-bird",
        "shared",
    )

    @app.api_route("/games/GAME_LICENSE_MANIFEST.json", methods=["GET", "HEAD"])
    @app.api_route("/games/zopa-game-bridge.js", methods=["GET", "HEAD"])
    @app.api_route("/assets/pixel_games/{rest:path}", methods=["GET", "HEAD"])
    def retired_legacy_game_manifest_gone(rest: str = "") -> JSONResponse:
        return JSONResponse(
            status_code=410,
            content={"detail": "Legacy game retired in Zopalish V25.0", "status": "RETIRED"},
            headers=NO_CACHE_HEADERS,
        )

    @app.api_route("/games/{game_slug}", methods=["GET", "HEAD"])
    @app.api_route("/games/{game_slug}/{rest:path}", methods=["GET", "HEAD"])
    def retired_legacy_game_guard(game_slug: str, rest: str = "") -> Any:
        if game_slug in _RETIRED_GAME_SLUGS:
            return JSONResponse(
                status_code=410,
                content={"detail": f"Legacy game '{game_slug}' retired in Zopalish V25.0", "status": "RETIRED"},
                headers=NO_CACHE_HEADERS,
            )
        base_games_dir = NEXT_DIST_DIR / "games"
        if not base_games_dir.is_dir():
            base_games_dir = PROJECT_ROOT / "frontend_next" / "public" / "games"
        root_resolved = base_games_dir.resolve()
        if not rest:
            direct_file = (base_games_dir / game_slug).resolve()
            if str(direct_file).startswith(str(root_resolved)) and direct_file.is_file():
                return FileResponse(str(direct_file))
        rel = rest.lstrip("/") or "index.html"
        target = (base_games_dir / game_slug / rel).resolve()
        if not str(target).startswith(str(root_resolved)):
            raise HTTPException(status_code=403, detail="Forbidden")
        if target.is_dir():
            target = target / "index.html"
        if target.is_file():
            return FileResponse(str(target))
        raise HTTPException(status_code=404, detail="Game asset not found")

    next_games_dir = NEXT_DIST_DIR / "games"
    if not next_games_dir.is_dir():
        next_games_dir = PROJECT_ROOT / "frontend_next" / "public" / "games"
    if next_games_dir.is_dir():
        app.mount("/games", StaticFiles(directory=str(next_games_dir), html=True), name="zopalish_next_games")


def _mount_multi_dir_asset(
    mount_path: str,
    subdir: str,
    name: str,
    *,
    cache_control: str = "public, max-age=86400",
) -> None:
    candidates = [
        NEXT_DIST_DIR / "assets" / subdir,
        PROJECT_ROOT / "frontend_next" / "public" / "assets" / subdir,
        WEB_DIR / "assets" / subdir,
    ]
    existing = [d for d in candidates if d.is_dir()]
    if existing:
        app.mount(
            mount_path,
            RangeCachedStaticFiles(
                directory=str(existing[0]),
                extra_directories=existing[1:],
                cache_control=cache_control,
            ),
            name=name,
        )


_mount_multi_dir_asset("/assets/music_vocals", "music_vocals", "zopalish_pd_vocals", cache_control="public, max-age=31536000, immutable")
_mount_multi_dir_asset("/assets/brand", "brand", "zopalish_brand_assets", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/mascot", "mascot", "zopalish_mascot_assets", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/arcade", "arcade", "zopalish_dist_arcade", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/zopa", "zopa", "zopalish_dist_zopa", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/zola", "zola", "zopalish_dist_zola", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/real-media", "real-media", "zopalish_real_media", cache_control="public, max-age=604800")
_mount_multi_dir_asset("/assets/v43-photos", "v43-photos", "zopalish_v43_photos", cache_control="public, max-age=86400")
_mount_multi_dir_asset("/assets/catalog", "catalog", "zopalish_dist_catalog", cache_control="public, max-age=300")

if (NEXT_DIST_DIR / "index.html").is_file():
    stage_audio = WEB_DIR / "assets/aptis-audio"
    if stage_audio.is_dir():
        app.mount("/stage-aptis-media", StaticFiles(directory=str(stage_audio)), name="staged_aptis_media")
    _fallback_asset_dirs = [
        d
        for d in (
            NEXT_DIST_DIR / "assets",
            PROJECT_ROOT / "frontend_next" / "public" / "assets",
            WEB_DIR / "assets",
        )
        if d.is_dir()
    ]
    if _fallback_asset_dirs:
        app.mount(
            "/assets",
            RangeCachedStaticFiles(
                directory=str(_fallback_asset_dirs[0]),
                extra_directories=_fallback_asset_dirs[1:],
                cache_control="public, max-age=86400",
            ),
            name="zopalish_all_assets",
        )
elif WEB_DIR.exists():
    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(str(WEB_DIR / "index.html"), headers=NO_CACHE_HEADERS)

    stage_audio = WEB_DIR / "assets/aptis-audio"
    if stage_audio.is_dir():
        app.mount("/stage-aptis-media", StaticFiles(directory=str(stage_audio)), name="staged_aptis_media")
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web_portal")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("OMNI_PORT", "8080")))
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=True, forwarded_allow_ips="*")
