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
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from youtube_transcript_api import YouTubeTranscriptApi

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import ai_engine, audio_engine, auto_janitor, auto_subtitle_ai, music_stream, phonics, placement_4skill, promo_engine, self_healing  # noqa: E402
from backend.cloud_user_db import cloud_db  # noqa: E402

DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"
WEB_DIR = PROJECT_ROOT / "web_portal"
JWT_SECRET = os.environ.get("JWT_SECRET") or secrets.token_urlsafe(48)
JWT_ALGO = "HS256"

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
def _open_ro_conn() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Curriculum database data/omni_english.db not found.")
    uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


async def run_ro_db(fn, *args, **kwargs):
    async with _RO_DB_SEMAPHORE:
        def _runner():
            conn = _open_ro_conn()
            try:
                return fn(conn, *args, **kwargs)
            finally:
                conn.close()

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
    await cloud_db.ensure_user("guest")
    await _seed_admin_account()
    _ai_warmup_task = asyncio.create_task(ai_engine.warmup_groq_connection())
    if os.environ.get("OMNI_SKIP_PREWARM", "").strip() != "1":
        _prewarm_task = asyncio.create_task(audio_engine.prewarm_top_clips())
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
    if os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip() and os.environ.get("GDRIVE_FOLDER_ID", "").strip():
        _drive_vault_task = asyncio.create_task(cloud_db.drive_vault_loop())
    try:
        yield
    finally:
        for t in (_prewarm_task, _ai_warmup_task, _watchdog_task, _janitor_task, _drive_vault_task):
            if t and not t.done():
                t.cancel()
        await audio_engine.close_audio_engine()
        await cloud_db.close()


app = FastAPI(title="OmniEnglish AI V9.0 Cloud API", version="9.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth & User Identity Helpers
# ---------------------------------------------------------------------------
def _create_jwt(user_id: str, username: str, role: str = "student") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=30)).timestamp()),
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


async def _get_oauth_config() -> dict[str, str]:
    saved = await cloud_db.get_system_setting("oauth_config", {}) or {}
    return {
        "google_client_id": (os.environ.get("GOOGLE_CLIENT_ID", "").strip() or str(saved.get("google_client_id") or "").strip()),
        "google_client_secret": (os.environ.get("GOOGLE_CLIENT_SECRET", "").strip() or str(saved.get("google_client_secret") or "").strip()),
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
            VALUES (?, ?, ?, '', ?, ?, ?, ?, 'B1', 'IELTS', 1, 20, 1, ?)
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


async def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    safe = {
        k: v
        for k, v in user.items()
        if k not in ("password_hash", "reset_code", "reset_code_exp")
    }
    safe["role"] = str(safe.get("role") or "student")
    safe["plan"] = str(safe.get("plan") or "free")
    safe["next_level_xp"] = int(safe.get("level") or 1) * 250
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    eff_plan, eff_meta = promo_engine.resolve_effective_plan(safe, cfg)
    safe["effective_plan"] = eff_plan
    safe["effective_plan_meta"] = eff_meta
    safe["global_trial_active"] = promo_engine.is_global_trial_active(cfg)
    return safe


async def require_admin(request: Request) -> dict[str, Any]:
    auth = request.headers.get("Authorization", "").strip()
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=403, detail="Yêu cầu đăng nhập Quản trị viên (Admin).")
    uid = resolve_user_id(request)
    if not uid or uid == "guest":
        raise HTTPException(status_code=403, detail="Yêu cầu quyền Quản trị viên (Admin).")
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    if not user or str(user.get("role") or "") != "admin":
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập Bảng Điều Khiển Admin.")
    return user


def _sanitize_uid(raw: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_\-\.]", "", (raw or "").strip())[:64]
    return clean or "guest"


def resolve_user_id(request: Request) -> str:
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if token:
            try:
                decoded = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
                sub = str(decoded.get("sub") or "").strip()
                if sub:
                    return _sanitize_uid(sub)
            except Exception:
                pass
    cid = (
        request.headers.get("X-Zopa-Client-Uid")
        or request.query_params.get("client_uid")
        or ""
    ).strip()
    if cid:
        return _sanitize_uid(cid if cid.startswith("guest_") else f"guest_{cid}")
    return "guest"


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
    cefr_level: str = "B1"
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


# ---------------------------------------------------------------------------
# Health, Cloud Status & Read-Only DB Proof
# ---------------------------------------------------------------------------
@app.get("/health")
async def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "zopalish",
        "version": "14.0.0",
        "cloud_backend": cloud_db.backend,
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
async def auth_register(payload: RegisterPayload) -> dict[str, Any]:
    uname = re.sub(r"[^A-Za-z0-9_\-\.]", "", payload.username.strip().lower())
    if len(uname) < 2 or uname == "guest":
        raise HTTPException(status_code=400, detail="Tên đăng nhập không hợp lệ.")
    email = payload.email.strip().lower()
    if email and email == os.getenv("ADMIN_EMAIL", "").strip().lower():
        raise HTTPException(status_code=409, detail="Email này đã được đăng ký.")
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=400, detail="Địa chỉ email không hợp lệ.")
    existing = await cloud_db.query_one("SELECT id FROM users WHERE lower(username) = ?", (uname,))
    if existing:
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã tồn tại.")
    if email:
        existing_email = await cloud_db.query_one("SELECT id FROM users WHERE lower(email) = ?", (email,))
        if existing_email:
            raise HTTPException(status_code=409, detail="Email này đã được đăng ký.")

    role = "teacher" if str(payload.role or "").strip().lower() == "teacher" else "student"
    uid = f"u_{uuid.uuid4().hex[:16]}"
    pw_hash = await _hash_password(payload.password)
    disp = (payload.display_name or payload.username).strip()[:80]
    today = date.today().isoformat()
    await cloud_db.execute(
        """
        INSERT INTO users(id, username, email, password_hash, display_name, role, plan, cefr_level, target_exam, streak_days, xp, level, last_study_date)
        VALUES (?, ?, ?, ?, ?, ?, 'free', ?, ?, 1, 20, 1, ?)
        """,
        (uid, uname, email, pw_hash, disp, role, payload.cefr_level.upper(), payload.target_exam.upper(), today),
    )
    await cloud_db.execute(
        "INSERT INTO user_decks(user_id, name, description) VALUES (?, 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định')",
        (uid,),
    )
    user = await cloud_db.query_one("SELECT * FROM users WHERE id = ?", (uid,))
    assert user is not None
    safe_user = await _sanitize_user(user)
    token = _create_jwt(uid, uname, role)
    return {"ok": True, "token": token, "user": safe_user}


@app.post("/api/auth/login")
async def auth_login(payload: LoginPayload) -> dict[str, Any]:
    uname = payload.username.strip().lower()
    user = await cloud_db.query_one(
        "SELECT * FROM users WHERE lower(username) = ? OR (email != '' AND lower(email) = ?)",
        (uname, uname),
    )
    if not user or not await _verify_password(payload.password, str(user.get("password_hash") or "")):
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập, email hoặc mật khẩu.")
    safe_user = await _sanitize_user(user)
    token = _create_jwt(str(user["id"]), str(user["username"]), str(user.get("role") or "student"))
    return {"ok": True, "token": token, "user": safe_user}


@app.get("/api/auth/google/start")
async def auth_google_start(request: Request) -> RedirectResponse:
    oauth_cfg = await _get_oauth_config()
    cid = oauth_cfg["google_client_id"]
    csec = oauth_cfg["google_client_secret"]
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
        _, jwt_tok = await _upsert_social_user(provider="google", provider_id=sub, email=email, name=name)
        q = urlencode({"oauth_token": jwt_tok, "oauth_provider": "google"})
        return RedirectResponse(f"/?{q}", status_code=302)
    except Exception:
        return RedirectResponse("/?oauth_error=google_exchange_error", status_code=302)


@app.get("/api/auth/facebook/start")
async def auth_facebook_start(request: Request) -> RedirectResponse:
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
        _, jwt_tok = await _upsert_social_user(provider="facebook", provider_id=fb_id, email=email, name=name)
        q = urlencode({"oauth_token": jwt_tok, "oauth_provider": "facebook"})
        return RedirectResponse(f"/?{q}", status_code=302)
    except Exception:
        return RedirectResponse("/?oauth_error=facebook_exchange_error", status_code=302)


@app.post("/api/auth/google")
async def auth_google(payload: GoogleAuthPayload) -> dict[str, Any]:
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
    return {"ok": True, "token": token, "user": safe_user}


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
    uid = resolve_user_id(request)
    user = await cloud_db.ensure_user(uid)
    safe_user = await _sanitize_user(user)
    return {"user": safe_user, "is_guest": uid == "guest", "cloud": cloud_db.get_status()}


@app.post("/api/auth/cloud-sync")
async def auth_cloud_sync(payload: CloudSyncPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    return await cloud_db.merge_cloud_sync(uid, payload.model_dump())


@app.get("/api/public/commercial-config")
async def get_public_commercial_config(request: Request) -> dict[str, Any]:
    cfg = await cloud_db.get_system_setting("commercial_config", {}) or {}
    oauth_cfg = await _get_oauth_config()
    base = _public_base_url(request)
    qr_img = str(cfg.get("payment_qr_image") or "").strip()
    bank_note = str(cfg.get("payment_bank_note") or "").strip()
    pricing = cfg.get("bank_info") or {}
    pro_price = int(pricing.get("pro_price_vnd") or 99000)
    promax_price = int(pricing.get("promax_price_vnd") or 199000)
    return {
        "google_client_id": oauth_cfg["google_client_id"],
        "google_oauth_enabled": bool(oauth_cfg["google_client_id"] and oauth_cfg["google_client_secret"]),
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
        saved["google_client_id"] = payload.google_client_id.strip()
    if payload.google_client_secret is not None and payload.google_client_secret.strip():
        saved["google_client_secret"] = payload.google_client_secret.strip()
    if payload.facebook_app_id is not None:
        saved["facebook_app_id"] = payload.facebook_app_id.strip()
    if payload.facebook_app_secret is not None and payload.facebook_app_secret.strip():
        saved["facebook_app_secret"] = payload.facebook_app_secret.strip()
    await cloud_db.set_system_setting("oauth_config", saved)
    return {"ok": True, "google_oauth_enabled": bool(saved.get("google_client_id") and saved.get("google_client_secret")), "facebook_oauth_enabled": bool(saved.get("facebook_app_id") and saved.get("facebook_app_secret"))}


@app.post("/api/admin/users/{user_id}/plan")
async def admin_update_user_plan(user_id: str, payload: AdminUserPlanPayload, request: Request) -> dict[str, Any]:
    await require_admin(request)
    target = await cloud_db.query_one("SELECT id, role, plan FROM users WHERE id = ?", (user_id,))
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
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
    await cloud_db.ensure_user(uid)
    await cloud_db.execute("UPDATE users SET cefr_level = ? WHERE id = ?", (report["overall_cefr"], uid))
    profile = await cloud_db.record_study_and_xp(
        uid,
        skill="placement_4skill",
        minutes_spent=max(5, int(payload.elapsed_sec or 60) // 60),
        xp_earned=120,
    )
    report["profile"] = profile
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
    return {
        "ok": True,
        "score": score,
        "total": total,
        "cefr_level": cefr,
        "results": results,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
        "recommended_focus": f"Trình độ hiện tại: {cefr}. Đề xuất luyện Ngữ pháp {cefr}, Từ vựng SRS #{cefr.lower()} và IPA Phonics.",
    }


# ---------------------------------------------------------------------------
# <150ms RAM-Only Audio Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/audio/tts")
async def audio_tts(
    text: str = Query(..., min_length=1, max_length=800),
    accent: str = Query("US", max_length=16),
    rate: str = Query("+0%", max_length=12),
    voice: str = Query("", max_length=40),
) -> Response:
    try:
        audio_bytes, source, latency_ms = await audio_engine.synthesize_tts_bytes(
            text=text, accent=accent, rate=rate, voice=voice
        )
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "Cache-Control": "public, max-age=604800",
                "X-Audio-Source": source,
                "X-Latency-Ms": str(latency_ms),
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Audio synthesis failed: {exc}")


@app.get("/api/audio/stream")
async def audio_stream(
    text: str = Query(..., min_length=1, max_length=800),
    accent: str = Query("US", max_length=16),
    rate: str = Query("+10%", max_length=12),
    voice: str = Query("", max_length=40),
) -> StreamingResponse:
    try:
        audio_bytes, source, latency_ms = await audio_engine.synthesize_tts_bytes(
            text=text, accent=accent, rate=rate, voice=voice
        )
        async def _chunk_iter():
            mv = memoryview(audio_bytes)
            for i in range(0, len(mv), 16384):
                yield bytes(mv[i : i + 16384])

        return StreamingResponse(
            _chunk_iter(),
            media_type="audio/mpeg",
            headers={
                "Cache-Control": "public, max-age=604800",
                "X-Audio-Source": source,
                "X-Latency-Ms": str(latency_ms),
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
        audio_bytes, source, latency_ms = await audio_engine.get_word_audio_bytes(
            clean, accent=accent, slow=bool(slow), voice=voice, known_audio_url=known_url
        )
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "Cache-Control": "public, max-age=604800",
                "X-Audio-Source": source,
                "X-Latency-Ms": str(latency_ms),
            },
        )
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
def _serialize_vocab(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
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
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where_clauses.append("v.cefr = ?")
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
        cefr_rows = conn.execute("SELECT cefr, COUNT(*) AS cnt FROM vocab GROUP BY cefr").fetchall()
        tag_counts = {}
        for t in ("#ielts", "#toeic", "#aptis", "#oxford", "#idioms", "#spelling", "#a1", "#a2", "#b1", "#b2", "#c1", "#c2"):
            tag_counts[t] = int(conn.execute("SELECT COUNT(*) FROM vocab WHERE tags LIKE ?", (f"%{t}%",)).fetchone()[0])
        return {"total": total, "cefr": {r["cefr"]: int(r["cnt"]) for r in cefr_rows}, "tags": tag_counts}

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
        if lvl_eff in ("A1", "A2", "B1", "B2", "C1", "C2", "IELTS", "TOEIC", "K12"):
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
                if not opts or ans not in opts:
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

    where = ["meaning_vi != ''", "length(word) >= 3"]
    params: list[Any] = []
    if tag:
        t = tag.strip().lower()
        if not t.startswith("#"):
            t = "#" + t
        where.append("tags LIKE ?")
        params.append(f"%{t}%")
    if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
        where.append("cefr = ?")
        params.append(cefr.upper())

    where_sql = " AND ".join(where)
    targets = conn.execute(
        f"SELECT id, word, pos, cefr, tags, ipa_uk, syllables, phonics_breakdown, meaning_vi, meaning_en, example FROM vocab WHERE {where_sql} ORDER BY RANDOM() LIMIT ?",
        [*params, count],
    ).fetchall()
    if len(targets) < 4:
        targets = conn.execute(
            "SELECT id, word, pos, cefr, tags, ipa_uk, syllables, phonics_breakdown, meaning_vi, meaning_en, example FROM vocab WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT ?",
            (count,),
        ).fetchall()

    distractor_pool = conn.execute("SELECT meaning_vi FROM vocab WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT 80").fetchall()
    pool_meanings = [r["meaning_vi"] for r in distractor_pool if r["meaning_vi"]]

    questions = []
    for idx, t in enumerate(targets):
        correct = t["meaning_vi"]
        wrongs = [m for m in pool_meanings if m != correct]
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
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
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
    res = await list_youtube_videos(request=request, tag=category, q="", cefr=cefr, has_transcript=None, page=1, limit=limit)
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
            transcript_notice = ""
            try:
                segs = await asyncio.to_thread(fetch_youtube_transcript_segments_sync, yt_id)
            except HTTPException as exc:
                segs = []
                transcript_notice = str(exc.detail or "Video chưa có phụ đề tự động; bạn vẫn có thể phát trực tiếp hoặc dán phụ đề thủ công.")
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


@app.post("/api/youtube/import")
@app.post("/api/youtube/create")
async def import_youtube(payload: YoutubeImportPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    raw_url = payload.url.strip()
    if not raw_url:
        raise HTTPException(status_code=400, detail="Cần cung cấp URL YouTube, Playlist hoặc @Channel.")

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

        import_notice = ""
        try:
            segs = await asyncio.wait_for(asyncio.to_thread(fetch_youtube_transcript_segments_sync, single_vid), timeout=20.0)
        except asyncio.TimeoutError:
            segs = []
            import_notice = "Video mất quá lâu để trích phụ đề — đã mở trực tiếp ở chế độ phát ngay."
        except HTTPException as exc:
            segs = []
            import_notice = str(exc.detail or "Video chưa có phụ đề tự động; vẫn có thể phát trực tiếp.")
        title = (existing or {}).get("title") or f"YouTube Lesson ({single_vid})"
        channel = (existing or {}).get("channel_name") or "YouTube Creator"
        thumb = (existing or {}).get("thumbnail_url") or f"https://i.ytimg.com/vi/{single_vid}/hqdefault.jpg"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={single_vid}&format=json")
                if r.status_code == 200:
                    meta = r.json()
                    title = meta.get("title") or title
                    channel = meta.get("author_name") or channel
                    thumb = meta.get("thumbnail_url") or thumb
        except Exception:
            pass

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

    # Bulk Playlist or @Channel import via yt-dlp in threadpool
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
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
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


@app.get("/api/roadmap")
async def get_roadmap(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    days = await run_ro_db(lambda c: [dict(r) for r in c.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()])
    prog_rows = await cloud_db.query_all("SELECT item_key, completed, updated_at FROM user_progress WHERE user_id = ? AND kind = 'roadmap'", (uid,))
    prog_map = {str(p["item_key"]): p for p in prog_rows}
    for d in days:
        d["completed"] = 0
        d["best_score"] = 0
        p = prog_map.get(str(d["day_number"]))
        d["completed"] = int(p.get("completed") or 0) if p else 0
        d["completed_at"] = (p.get("updated_at") if p and d["completed"] else None)
    return {"roadmap": days, "count": len(days), "completed": sum(1 for d in days if d["completed"])}


@app.post("/api/roadmap/{day_number}/toggle")
async def toggle_roadmap_day(day_number: int, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    day_row = await run_ro_db(lambda c: dict(r) if (r := c.execute("SELECT * FROM roadmap_days WHERE day_number = ?", (day_number,)).fetchone()) else None)
    if not day_row:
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


@app.get("/api/music/tracks")
async def list_music_tracks(
    genre: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    eff_cefr = (cefr or level).strip().upper()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        has_tbl = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='music_tracks'"
        ).fetchone()
        if not has_tbl:
            return []
        where = ["1=1"]
        params: list[Any] = []
        if genre and genre.lower() != "all":
            where.append("lower(genre) = lower(?)")
            params.append(genre.strip())
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("upper(cefr) = ?")
            params.append(eff_cefr)
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR artist LIKE ? OR genre LIKE ?)")
            params.extend([like, like, like])
        rows = conn.execute(
            f"""
            SELECT id, slug, title, artist, genre, cefr, youtube_id, duration_sec, lyrics_json
            FROM music_tracks
            WHERE {' AND '.join(where)}
            ORDER BY id ASC
            """,
            params,
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                raw_lyr = json.loads(d.pop("lyrics_json", "[]") or "[]")
                lyr = raw_lyr.get("lines") if isinstance(raw_lyr, dict) else raw_lyr
                if not isinstance(lyr, list):
                    lyr = []
            except Exception:
                lyr = []
            d["line_count"] = len(lyr)
            d["preview_en"] = lyr[0].get("en", "") if lyr and isinstance(lyr[0], dict) else ""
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
        d = dict(row)
        try:
            parsed = json.loads(d.pop("lyrics_json", "[]") or "[]")
            if isinstance(parsed, dict):
                d["lyrics"] = parsed.get("lines") or []
                d["sync_offset_sec"] = float(parsed.get("sync_offset_sec") or 0.0)
            else:
                d["lyrics"] = parsed if isinstance(parsed, list) else []
                d["sync_offset_sec"] = 0.0
        except Exception:
            d["lyrics"] = []
            d["sync_offset_sec"] = 0.0
        return d

    track = await run_ro_db(_q)
    if not track:
        raise HTTPException(status_code=404, detail="Song track not found")
    return {"track": track}


@app.post("/api/music/import")
async def import_custom_music_track(payload: dict[str, Any]) -> dict[str, Any]:
    raw_url = str(payload.get("url") or payload.get("youtube_url") or "").strip()
    custom_lyrics = str(payload.get("lyrics_text") or "").strip()
    yt_id = _extract_yt_id_music(raw_url)
    if not yt_id:
        raise HTTPException(status_code=400, detail="Link YouTube không hợp lệ. Vui lòng dán link youtu.be hoặc youtube.com/watch?v=...")

    title = f"YouTube Song ({yt_id})"
    artist = "US-UK Artist"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={yt_id}&format=json")
            if r.status_code == 200:
                meta = r.json()
                title = str(meta.get("title") or title).strip()
                artist = str(meta.get("author_name") or artist).strip()
    except Exception:
        pass

    lines: list[dict[str, Any]] = []
    if not custom_lyrics:
        try:
            from youtube_transcript_api import YouTubeTranscriptApi

            ytt = YouTubeTranscriptApi()
            fetched = ytt.fetch(yt_id, languages=["en", "en-US", "en-GB"])
            for idx, item in enumerate(list(fetched)[:40]):
                txt = re.sub(r"\s+", " ", str(getattr(item, "text", item.get("text", "") if isinstance(item, dict) else ""))).strip()
                if not txt or txt.startswith("["):
                    continue
                st = float(getattr(item, "start", item.get("start", idx * 8.0) if isinstance(item, dict) else idx * 8.0))
                lines.append({"start": round(st, 1), "en": txt, "vi": "", "key_phrase": ""})
        except Exception:
            pass

    if custom_lyrics and not lines:
        raw_split = [ln.strip() for ln in custom_lyrics.splitlines() if ln.strip()][:40]
        for idx, ln in enumerate(raw_split):
            lines.append({"start": float(idx * 10 + 4), "en": ln, "vi": "", "key_phrase": ""})

    if lines:
        # Enrich Vietnamese translations via Groq when key exists
        try:
            sample_en = "\n".join(f"{i+1}. {it['en']}" for i, it in enumerate(lines[:18]))
            sys_p = "Translate numbered English song lyrics concisely into natural Vietnamese and extract 1 key phrase per line. Return JSON {items:[{idx, vi, key_phrase}]}."
            raw_ai = await ai_engine._call_groq_json(sys_p, sample_en, json_mode=True, max_tokens=900)
            parsed = ai_engine._extract_json_block(raw_ai) or {}
            for row in parsed.get("items") or []:
                i = int(row.get("idx", 0)) - 1
                if 0 <= i < len(lines):
                    lines[i]["vi"] = str(row.get("vi") or "").strip()
                    lines[i]["key_phrase"] = str(row.get("key_phrase") or "").strip()
        except Exception:
            pass

    if not lines:
        lines = [
            {"start": 6.0, "en": f"Listening to {title} — click words or paste lyrics to generate interactive fill-in blanks.", "vi": "Video nhạc YouTube đã sẵn sàng! Bạn có thể dán lời bài hát hoặc bật phụ đề tiếng Anh.", "key_phrase": "listening to"},
        ]

    return {
        "ok": True,
        "track": {
            "id": -int(time.time()),
            "slug": f"custom-{yt_id}",
            "title": title,
            "artist": artist,
            "genre": "Custom Import",
            "cefr": "B1",
            "youtube_id": yt_id,
            "duration_sec": 240,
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
@app.get("/api/exams")
async def list_exams(
    request: Request,
    exam_type: str = Query("", max_length=20),
    skill: str = Query("", max_length=30),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
    uid = resolve_user_id(request)
    eff_cefr = (cefr or level).strip().upper()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        where = ["1=1"]
        params: list[Any] = []
        if exam_type and exam_type.upper() != "ALL":
            where.append("upper(exam_type) = upper(?)")
            params.append(exam_type.strip())
        if skill:
            where.append("lower(skill) = lower(?)")
            params.append(skill.strip())
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("upper(COALESCE(cefr, '')) = ?")
            params.append(eff_cefr)
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR subtitle_vi LIKE ? OR difficulty_label LIKE ?)")
            params.extend([like, like, like])
        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label,
                   COALESCE(cefr, '') AS cefr, content_json, questions_json
            FROM exam_sets
            WHERE {where_sql}
            ORDER BY id ASC
            """,
            params,
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                cj = json.loads(d.pop("content_json", "{}") or "{}")
            except Exception:
                cj = {}
            try:
                qj = json.loads(d.pop("questions_json", "[]") or "[]")
            except Exception:
                qj = []
            d["volume"] = cj.get("volume") or ""
            d["part"] = cj.get("part") or d.get("skill") or ""
            d["part_code"] = cj.get("part_code") or ""
            d["official_q_count"] = cj.get("official_q_count") or (len(qj) if isinstance(qj, list) else 0)
            d["source_provenance"] = cj.get("source_provenance") or cj.get("source") or "Bài luyện tập trên Zopalish"
            d["question_count"] = len(qj) if isinstance(qj, list) else 0
            out.append(d)
        return out

    exams = await run_ro_db(_q)
    attempts = await cloud_db.query_all("SELECT exam_id, score_converted FROM exam_attempts WHERE user_id = ?", (uid,))
    best_map: dict[int, float] = {}
    cnt_map: dict[int, int] = {}
    for a in attempts:
        eid = int(a["exam_id"])
        sc = float(a.get("score_converted") or 0)
        best_map[eid] = max(best_map.get(eid, 0.0), sc)
        cnt_map[eid] = cnt_map.get(eid, 0) + 1
    for e in exams:
        eid = int(e["id"])
        e["best_score"] = best_map.get(eid)
        e["attempt_count"] = cnt_map.get(eid, 0)
    return {"exams": exams}


@app.get("/api/exams/drill/{tag:path}")
async def get_weak_topic_drill(tag: str, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    target_tag = tag.strip().lower()

    def _q(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute("SELECT id, exam_type, skill, title, questions_json FROM exam_sets").fetchall()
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

    matched_questions = await run_ro_db(_q)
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
            f"SELECT * FROM exam_sets WHERE id IN ({placeholders})",
            ordered_ids,
        ).fetchall()
        by_id = {int(r["id"]): dict(r) for r in rows}
        return [by_id[eid] for eid in ordered_ids if eid in by_id]

    parts = await run_ro_db(_q)
    if not parts:
        raise HTTPException(status_code=404, detail="Không tìm thấy các phần thi đã chọn.")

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

    is_full_mock = bool(payload.get("is_full_mock")) or (exam_type == "TOEIC" and len(combined_questions) >= 180)
    if exam_type == "TOEIC" and len(combined_questions) >= 190:
        total_mins = 120

    merged_title = (
        f"{exam_type} Full Timed Exam ({len(combined_questions)} câu)"
        if is_full_mock
        else f"{exam_type} Đề gộp ({len(parts)} phần · {len(combined_questions)} câu)"
    )

    return {
        "exam": {
            "id": 0,
            "merged_exam_ids": ordered_ids,
            "is_full_mock": is_full_mock,
            "slug": f"merged-{exam_type.lower()}-{'-'.join(map(str, ordered_ids[:5]))}",
            "exam_type": exam_type,
            "skill": combined_skill,
            "title": merged_title,
            "subtitle_vi": " • ".join(titles[:4]),
            "duration_mins": total_mins,
            "difficulty_label": "Official Blueprint",
            "content": {
                "title": merged_title,
                "paragraphs": combined_paragraphs,
                "transcript": combined_transcript,
                "visual_html": "".join(combined_visuals),
                "merged_parts": titles,
            },
            "questions": combined_questions,
        }
    }


@app.get("/api/exams/{exam_id}")
async def get_exam_detail(exam_id: int) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["content"] = json.loads(item.pop("content_json", "{}") or "{}")
        item["questions"] = json.loads(item.pop("questions_json", "[]") or "[]")
        return item

    exam = await run_ro_db(_q)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam set not found")
    return {"exam": exam}


def _convert_exam_score(
    exam_type: str, raw: float, max_score: float, ai_score: float | None = None, is_full_toeic: bool = False
) -> float:
    if ai_score is not None:
        return round(float(ai_score), 1)
    ratio = raw / max(1.0, max_score)
    et = exam_type.upper()
    if et == "TOEIC":
        if is_full_toeic or max_score >= 101:
            pts = 10 + ratio * 980
            return float(min(990, max(10, round(pts / 5.0) * 5)))
        pts = 5 + ratio * 490
        return float(min(495, max(5, round(pts / 5.0) * 5)))
    if et == "APTIS":
        return float(round(ratio * 50))
    if et == "SCHOOL":
        return round(ratio * 10.0, 2)
    band = 4.0 + ratio * 5.0
    return round(band * 2.0) / 2.0


@app.post("/api/exams/{exam_id}/submit")
async def submit_exam(exam_id: int, payload: ExamSubmitPayload, request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)

    if exam_id == 0 and payload.merged_exam_ids:
        ordered_ids = list(dict.fromkeys(int(x) for x in payload.merged_exam_ids if int(x) > 0))

        def _q_merged(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            placeholders = ",".join("?" for _ in ordered_ids)
            rows = conn.execute(f"SELECT * FROM exam_sets WHERE id IN ({placeholders})", ordered_ids).fetchall()
            by_id = {int(r["id"]): dict(r) for r in rows}
            return [by_id[eid] for eid in ordered_ids if eid in by_id]

        parts = await run_ro_db(_q_merged)
        if not parts:
            raise HTTPException(status_code=404, detail="Merged exam parts not found")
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
    else:
        def _q(conn: sqlite3.Connection) -> dict[str, Any] | None:
            r = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
            return dict(r) if r else None

        row = await run_ro_db(_q)
        if not row:
            raise HTTPException(status_code=404, detail="Exam set not found")

        questions = json.loads(row["questions_json"] or "[]")
        skill = str(row["skill"])
        exam_type = str(row["exam_type"])
    item_results: list[dict[str, Any]] = []
    correct_count = 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    weak_stmts: list[tuple[str, list[Any]]] = []

    if questions and skill.lower() not in ("writing", "speaking"):
        if payload.subset_ids:
            sub_set = {str(x) for x in payload.subset_ids}
            filtered_qs = [q for idx, q in enumerate(questions) if str(q.get("id", f"q{idx + 1}")) in sub_set]
            if filtered_qs:
                questions = filtered_qs
        for idx, q in enumerate(questions):
            qid = str(q.get("id", f"q{idx + 1}"))
            user_ans = str(payload.answers.get(qid, "")).strip()
            expected = str(q.get("answer", "")).strip()
            is_correct = user_ans.lower() == expected.lower() and expected != ""
            if not is_correct and "answer_index" in q and user_ans.isdigit():
                is_correct = int(user_ans) == int(q["answer_index"])
            if is_correct:
                correct_count += 1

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
                    "topic_tag": tag,
                    "explanation_vi": q.get("explanation_vi", ""),
                    "evidence_id": q.get("evidence_id", ""),
                }
            )
        max_score = float(len(questions))
        raw_score = float(correct_count)
        converted = _convert_exam_score(exam_type, raw_score, max_score, payload.ai_score)
    else:
        max_score = 9.0 if exam_type.upper() == "IELTS" else (50.0 if exam_type.upper() == "APTIS" else (10.0 if exam_type.upper() == "SCHOOL" else 200.0))
        converted = float(payload.ai_score if payload.ai_score is not None else (6.5 if exam_type.upper() == "IELTS" else 35.0))
        raw_score = converted

    if weak_stmts:
        await cloud_db.execute_batch(weak_stmts)

    await cloud_db.execute(
        """
        INSERT INTO exam_attempts(user_id, exam_id, exam_type, skill, score_raw, score_converted, max_score, duration_sec, details_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (uid, exam_id, exam_type, skill, raw_score, converted, max_score, max(10, payload.duration_sec), json.dumps({"item_results": item_results, "notes": payload.notes}, ensure_ascii=False)),
    )
    mins = max(2, round(payload.duration_sec / 60))
    profile = await cloud_db.record_study_and_xp(uid, skill=f"{exam_type.lower()}_{skill.lower()}", minutes_spent=mins, xp_earned=50)
    weak = await cloud_db.query_all("SELECT * FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC", (uid,))
    return {
        "ok": True,
        "exam_id": exam_id,
        "exam_type": exam_type,
        "skill": skill,
        "score_raw": raw_score,
        "max_score": max_score,
        "score_converted": converted,
        "item_results": item_results,
        "weak_topics": weak,
        "profile": {k: v for k, v in profile.items() if k != "password_hash"},
    }


# ---------------------------------------------------------------------------
# Immersion Suite: Storybooks (80+), Podcasts (100+), Reels & Songs (30+)
# ---------------------------------------------------------------------------
@app.get("/api/immersion/stories")
async def list_stories(
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    category: str = Query("", max_length=50),
    q: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
) -> dict[str, Any]:
    eff_cefr = (cefr or level).strip().upper()

    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
        if not _ro_table_exists(conn, "storybooks"):
            return {"stories": [], "total": 0, "page": page, "total_pages": 1}
        where = ["1=1"]
        params: list[Any] = []
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
            params.append(eff_cefr)
        if category.strip():
            where.append("lower(category) LIKE ?")
            params.append(f"%{category.strip().lower()}%")
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR title_vi LIKE ? OR summary_vi LIKE ?)")
            params.extend([like, like, like])
        where_sql = " AND ".join(where)
        total = int(conn.execute(f"SELECT COUNT(*) FROM storybooks WHERE {where_sql}", params).fetchone()[0])
        offset = (page - 1) * limit
        rows = conn.execute(
            f"SELECT id, slug, title, title_vi, cefr, category, cover_emoji, summary_vi, word_count, created_at FROM storybooks WHERE {where_sql} ORDER BY id ASC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return {"stories": [dict(r) for r in rows], "total": total, "page": page, "total_pages": max(1, (total + limit - 1) // limit)}

    return await run_ro_db(_q)


@app.get("/api/immersion/stories/{story_id}")
async def get_story_detail(story_id: int) -> dict[str, Any]:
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
    return {"story": story}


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
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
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
        if eff_cefr in ("A1", "A2", "B1", "B2", "C1", "C2"):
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


@app.get("/api/k12/curriculum")
async def list_k12_curriculum(
    stage: str = Query("", max_length=32),
    grade: int = Query(-1, ge=-1, le=12),
    unit: int = Query(0, ge=0, le=30),
) -> dict[str, Any]:
    def _q(conn: sqlite3.Connection) -> dict[str, Any]:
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
                SELECT u.*,
                       (SELECT COUNT(*) FROM k12_vocab_items v WHERE v.unit_id = u.id) AS vocab_count,
                       (SELECT COUNT(*) FROM k12_grammar_lessons g WHERE g.unit_id = u.id) AS grammar_count,
                       (SELECT COUNT(*) FROM k12_questions q WHERE q.unit_id = u.id) AS quiz_count
                FROM k12_units u
                WHERE {' AND '.join(where)}
                ORDER BY u.grade_num ASC, u.unit_num ASC, u.id ASC
                """,
                params,
            ).fetchall()
            for r in rows:
                d = dict(r)
                d["sections"] = json.loads(d.pop("sections_json", "{}") or "{}")
                study_doc_obj = (
                    d["sections"].pop("study_doc", None)
                    if isinstance(d.get("sections"), dict)
                    else None
                )
                d["study_doc_ready"] = bool(isinstance(study_doc_obj, dict) and len(study_doc_obj) > 0)
                d["reading"] = json.loads(d.pop("reading_json", "{}") or "{}")
                d["listening"] = json.loads(d.pop("listening_json", "{}") or "{}")
                d["speaking"] = json.loads(d.pop("speaking_json", "{}") or "{}")
                d["content"] = {"badge": d.get("badge", ""), **d["sections"]}
                pv = conn.execute(
                    "SELECT word, ipa, meaning_vi AS vi, emoji FROM k12_vocab_items WHERE unit_id = ? ORDER BY id ASC LIMIT 6",
                    (d["id"],),
                ).fetchall()
                d["vocab"] = [dict(x) for x in pv]
                d["quiz"] = []
                lessons.append(d)

        school_exams = []
        if _ro_table_exists(conn, "exam_sets"):
            erows = conn.execute(
                "SELECT id, slug, title, subtitle_vi, duration_mins, difficulty_label, COALESCE(cefr, '') AS cefr FROM exam_sets WHERE exam_type='SCHOOL' ORDER BY id DESC LIMIT 100"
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
        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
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
            "exams": len(exam_titles),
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

    cur = await run_ro_db(_cur_data)

    for d in cur["roadmap"]:
        d["completed"] = 1 if str(d["day_number"]) in roadmap_done else 0
    for a in attempts:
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
        "track_summary": {"writing_done": wr_done, "speaking_done": sp_done, "rl_done": rl_done},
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
    rows = await cloud_db.query_all("SELECT key, value FROM app_settings WHERE user_id = ?", (user_id,))
    for r in rows:
        settings[str(r["key"])] = str(r["value"])
    return settings


@app.post("/api/system/self-heal")
async def trigger_self_heal() -> dict[str, Any]:
    return await self_healing.run_self_heal(
        cloud_db,
        audio_engine,
        {"yt": _YT_RAM_CACHE, "lookup": _LOOKUP_RAM_CACHE},
        force_purge=True,
    )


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
    return await ai_engine.evaluate_submission(
        mode=payload.mode,
        prompt=payload.prompt,
        answer=answer_text,
        context=ctx,
        settings=settings,
        db_path=DB_PATH,
    )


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
    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)

    client_text = (extracted_text or "").strip()
    if client_text:
        raw_tokens = re.findall(r"[A-Za-z][A-Za-z'\-]{2,24}", client_text)
        seen_t: set[str] = set()
        tokens: list[str] = []
        for tok in raw_tokens:
            low = tok.lower().strip("-'")
            if len(low) >= 3 and low not in seen_t:
                seen_t.add(low)
                tokens.append(low)
            if len(tokens) >= 60:
                break
        res: dict[str, Any] = {
            "ok": True,
            "filename": file.filename if file else "camera_ocr.txt",
            "byte_size": len(client_text.encode("utf-8")),
            "ocr_mode": "browser_tesseract_ram",
            "extracted_text": client_text,
            "tokens": tokens,
            "matched_vocab": [],
            "notice_vi": f"Đã quét {len(tokens)} từ tiếng Anh và đối chiếu trực tiếp với kho 261k+ từ.",
        }
    else:
        if file is None:
            raise HTTPException(status_code=400, detail="Cần chọn ảnh hoặc cung cấp văn bản OCR.")
        image_bytes = await file.read()  # Pure RAM bytes, zero disk write
        if len(image_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Ảnh vượt quá giới hạn 10 MB.")
        res = await ai_engine.ocr_extract_bytes(image_bytes=image_bytes, filename=file.filename or "scan.jpg", settings=settings)

    tokens = res.get("tokens") or []
    matched_vocab: list[dict[str, Any]] = []
    if tokens:
        def _match(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            placeholders = ",".join("?" for _ in tokens)
            rows = conn.execute(
                f"SELECT * FROM vocab WHERE lower(word) IN ({placeholders}) ORDER BY CASE WHEN meaning_vi != '' THEN 0 WHEN meaning_en != '' THEN 1 ELSE 2 END, enriched DESC, id ASC",
                tokens,
            ).fetchall()
            seen_w: set[str] = set()
            matched: list[dict[str, Any]] = []
            for r in rows:
                lw = str(r["word"]).lower()
                if lw not in seen_w:
                    seen_w.add(lw)
                    matched.append(_serialize_vocab(r))
            return matched

        matched_vocab = await run_ro_db(_match)

    res["matched_vocab"] = matched_vocab
    res["words"] = matched_vocab
    res["matches"] = matched_vocab
    res["text"] = res.get("extracted_text", "")
    res["raw_text"] = res.get("extracted_text", "")
    return res


@app.get("/api/settings")
async def get_settings(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    settings = await _get_user_settings(uid)
    safe: dict[str, Any] = {}
    for k, v in settings.items():
        if "api_key" in k and v:
            safe[k] = v[:4] + "****" + v[-4:] if len(v) > 10 else "****"
            safe[f"{k}_configured"] = True
        else:
            safe[k] = v
            if "api_key" in k:
                safe[f"{k}_configured"] = False
    return {"settings": safe}


@app.post("/api/settings")
async def update_settings(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    await cloud_db.ensure_user(uid)
    stmts: list[tuple[str, list[Any]]] = []
    for k, v in payload.items():
        if k not in DEFAULT_SETTINGS:
            continue
        val_str = str(v or "").strip()
        if "api_key" in k and "****" in val_str:
            continue
        stmts.append(
            (
                "INSERT INTO app_settings(user_id, key, value) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                [uid, k, val_str],
            )
        )
    if stmts:
        await cloud_db.execute_batch(stmts)
    return {"ok": True}


@app.get("/api/ai/ollama-models")
async def get_ollama_models(url: str = Query("http://localhost:11434")) -> dict[str, Any]:
    return await ai_engine.detect_ollama_models(url)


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
    uid = _sanitize_uid(websocket.query_params.get("user_id", "guest"))
    name = (websocket.query_params.get("name") or uid)[:40]
    hub.presence[websocket] = {"user_id": uid, "name": name}
    await hub.broadcast_presence()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                if isinstance(data, dict) and data.get("name"):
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
    uid = _sanitize_uid(websocket.query_params.get("user_id", "guest"))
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
    uid = _sanitize_uid(websocket.query_params.get("user_id", "guest"))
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
    rooms = []
    for rid, meta in hub.catalog_rooms.items():
        v_cnt = len(hub.voice_rooms.get(rid, {}))
        b_cnt = len((hub.battle_rooms.get(rid) or {}).get("clients", {}))
        rooms.append({**meta, "online": v_cnt + b_cnt})
    return {"rooms": rooms, "online_total": len(hub.presence)}


@app.post("/api/social/rooms")
async def create_social_room(payload: RoomCreatePayload) -> dict[str, Any]:
    slug = re.sub(r"[^a-z0-9\-]+", "-", payload.name.strip().lower()).strip("-") or f"room-{uuid.uuid4().hex[:6]}"
    if slug in hub.catalog_rooms:
        slug = f"{slug}-{uuid.uuid4().hex[:4]}"
    room_obj = {"room_id": slug, "name": payload.name.strip(), "kind": payload.kind, "topic": payload.topic.strip()}
    hub.catalog_rooms[slug] = room_obj
    return {"ok": True, "room": {**room_obj, "online": 0}}


@app.get("/api/community/posts")
async def list_community_posts(tag: str = Query("", max_length=40), limit: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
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
    post = await cloud_db.query_one("SELECT * FROM community_posts WHERE id = ?", (post_id,))
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await cloud_db.execute("UPDATE community_posts SET likes = likes + 1 WHERE id = ?", (post_id,))
    updated = await cloud_db.query_one("SELECT * FROM community_posts WHERE id = ?", (post_id,))
    return {"ok": True, "post": updated}


@app.get("/api/notes")
async def list_notes(request: Request) -> dict[str, Any]:
    uid = resolve_user_id(request)
    rows = await cloud_db.query_all("SELECT * FROM user_notes WHERE user_id = ? ORDER BY updated_at DESC, id DESC LIMIT 200", (uid,))
    return {"notes": rows, "count": len(rows)}


@app.post("/api/notes")
async def save_note(payload: NoteCreatePayload, request: Request) -> dict[str, Any]:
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
    uid = resolve_user_id(request)
    await cloud_db.execute("DELETE FROM user_notes WHERE id = ? AND user_id = ?", (note_id, uid))
    return {"ok": True, "id": note_id}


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
    if caller_uid not in _CLASSROOM_PRESENCE:
        _CLASSROOM_PRESENCE[caller_uid] = {"view": "social", "label": "Lớp học & Đấu", "ts": time.time()}

    cls_row = await cloud_db.query_one("SELECT * FROM classrooms WHERE id = ?", (classroom_id,))
    if not cls_row:
        raise HTTPException(status_code=404, detail="Classroom not found")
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
            "SELECT COUNT(*) AS cnt, COALESCE(MAX(score_converted), 0) AS best_sc FROM exam_attempts WHERE user_id = ?",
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
        m_dict["best_exam_score"] = round(float((ex_row or {}).get("best_sc") or 0), 1)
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
async def get_assessment(assessment_id: int) -> dict[str, Any]:
    row = await cloud_db.query_one("SELECT * FROM custom_assessments WHERE id = ?", (assessment_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    item = dict(row)
    item["questions"] = json.loads(item.pop("questions_json", "[]") or "[]")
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
]


def _game_tokenize_sentence(sentence: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’-]+|[.,!?;:]", (sentence or "").strip())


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
    base_where = "length(coalesce(meaning_vi,'')) > 1 AND length(coalesce(ipa_us,'')) > 1"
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
    if len(rows) < limit and cefr != "ALL":
        _pull("ALL", limit)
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
            "ipa_forge": spelling_pool or vocab_pool,
            "sentence_architect": sentences_pool or k12_vocab_pool,
            "echo_listening": spelling_pool or vocab_pool,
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
            if len(pool) < count + 3:
                pool = _game_fetch_vocab_pool(conn, "ALL", max(count * 4, 50))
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

        if norm_mode in ("ipa_forge", "echo_listening"):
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
                    if norm_mode == "ipa_forge" and not (w.isalpha() and 4 <= len(w) <= 11):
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
                    if norm_mode == "ipa_forge":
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
                    if norm_mode == "ipa_forge":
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

        if norm_mode == "sentence_architect":
            items = []
            seen_s: set[str] = set()
            if _ro_table_exists(conn, "game_sentences"):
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
                    if not sent or sent.lower() in seen_s:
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
                      AND k.example_en NOT LIKE 'Pay close attention%'
                      AND k.example_en NOT LIKE 'We learn the word%'
                    ORDER BY RANDOM() LIMIT ?
                    """,
                    (count * 3,),
                ).fetchall()
                for r in krows:
                    sent = str(r["example_en"] or "").strip()
                    if not sent or sent.lower() in seen_s:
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
    new_score = int(payload.score)
    is_new_record = new_score > prev_best
    best_score = max(prev_best, new_score)
    plays = int(prev_meta.get("plays") or 0) + 1
    max_combo = max(int(prev_meta.get("max_combo") or 0), int(payload.max_combo))
    accuracy = round((int(payload.correct) / max(1, int(payload.total))) * 100, 1)

    meta = {
        "plays": plays,
        "last_score": new_score,
        "last_accuracy": accuracy,
        "max_combo": max_combo,
        "last_cefr": (payload.cefr or "ALL").strip().upper() or "ALL",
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


# ---------------------------------------------------------------------------
# Static Web Portal Mount
# ---------------------------------------------------------------------------
if WEB_DIR.exists():
    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(str(WEB_DIR / "index.html"))

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web_portal")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("OMNI_PORT", "8080")))
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=True, forwarded_allow_ips="*")
