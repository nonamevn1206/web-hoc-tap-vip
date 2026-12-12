"""
OmniEnglish AI V9.0 — Free External Cloud User Database Adapter (`CloudUserDB`).

Supports 200+ concurrent async users with zero-config priority fallback:
  1. Turso Free Cloud SQLite via HTTP v2 Pipeline (`TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`)
  2. Neon / Supabase Postgres via `asyncpg` (`DATABASE_URL`)
  3. Cloud host WAL SQLite fallback (`/tmp/hot_users.db` on Linux, RAM on Windows)
"""
from __future__ import annotations

import asyncio
import os
import re
import sys
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite
import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    import asyncpg  # type: ignore
except ImportError:
    asyncpg = None


def _mask_url(url: str) -> str:
    if not url:
        return ""
    clean = url.strip()
    if "://" in clean:
        scheme, rest = clean.split("://", 1)
        if "@" in rest:
            _, host_part = rest.split("@", 1)
            return f"{scheme}://***@{host_part[:48]}"
        if len(rest) > 28:
            return f"{scheme}://{rest[:14]}...{rest[-10:]}"
        return f"{scheme}://{rest}"
    return clean[:12] + "..." if len(clean) > 16 else clean


def _normalize_turso_pipeline_url(raw_url: str) -> str:
    base = raw_url.strip().rstrip("/")
    base = base.replace("libsql://", "https://").replace("wss://", "https://")
    if base.endswith("/v2/pipeline"):
        return base
    return base + "/v2/pipeline"


def _to_hrana_arg(val: Any) -> dict[str, Any]:
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        return {"type": "float", "value": val}
    return {"type": "text", "value": str(val)}


def _from_hrana_cell(cell: dict[str, Any]) -> Any:
    ctype = cell.get("type")
    if ctype == "null" or ctype is None:
        return None
    if ctype == "integer":
        return int(cell["value"])
    if ctype == "float":
        return float(cell["value"])
    if ctype == "text":
        return str(cell.get("value", ""))
    if ctype == "blob":
        return cell.get("base64", "")
    return cell.get("value")


SQLITE_SCHEMA_STATEMENTS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL DEFAULT '',
        password_hash TEXT NOT NULL DEFAULT '',
        display_name TEXT NOT NULL DEFAULT 'Học viên Omni',
        role TEXT NOT NULL DEFAULT 'student',
        plan TEXT NOT NULL DEFAULT 'free',
        google_sub TEXT NOT NULL DEFAULT '',
        facebook_id TEXT NOT NULL DEFAULT '',
        reset_code TEXT NOT NULL DEFAULT '',
        reset_code_exp TEXT NOT NULL DEFAULT '',
        cefr_level TEXT NOT NULL DEFAULT '',
        target_exam TEXT NOT NULL DEFAULT 'IELTS',
        streak_days INTEGER NOT NULL DEFAULT 1,
        xp INTEGER NOT NULL DEFAULT 0,
        level INTEGER NOT NULL DEFAULT 1,
        last_study_date TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_decks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(user_id, name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS srs_cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        deck_id INTEGER NOT NULL DEFAULT 1,
        vocab_id INTEGER NOT NULL DEFAULT 0,
        word TEXT NOT NULL,
        ease_factor REAL NOT NULL DEFAULT 2.5,
        interval INTEGER NOT NULL DEFAULT 0,
        repetitions INTEGER NOT NULL DEFAULT 0,
        next_review_date TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'learning',
        last_reviewed_at TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(user_id, word)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        item_key TEXT NOT NULL,
        completed INTEGER NOT NULL DEFAULT 0,
        best_score REAL NOT NULL DEFAULT 0,
        meta_json TEXT NOT NULL DEFAULT '{}',
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(user_id, kind, item_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS exam_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        exam_id INTEGER NOT NULL,
        exam_type TEXT NOT NULL,
        skill TEXT NOT NULL,
        score_raw REAL NOT NULL DEFAULT 0,
        score_converted REAL NOT NULL DEFAULT 0,
        max_score REAL NOT NULL DEFAULT 0,
        duration_sec INTEGER NOT NULL DEFAULT 0,
        details_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS weak_topics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        tag TEXT NOT NULL,
        label_vi TEXT NOT NULL DEFAULT '',
        miss_count INTEGER NOT NULL DEFAULT 0,
        total_attempts INTEGER NOT NULL DEFAULT 0,
        last_missed_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(user_id, tag)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS study_activity (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        study_date TEXT NOT NULL,
        skill TEXT NOT NULL DEFAULT 'general',
        minutes_spent INTEGER NOT NULL DEFAULT 0,
        cards_reviewed INTEGER NOT NULL DEFAULT 0,
        xp_earned INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classrooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        teacher_id TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'student',
        joined_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(classroom_id, user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS custom_assessments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        questions_json TEXT NOT NULL DEFAULT '[]',
        time_limit_mins INTEGER NOT NULL DEFAULT 20,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS assessment_submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        assessment_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        score REAL NOT NULL DEFAULT 0,
        max_score REAL NOT NULL DEFAULT 0,
        tab_switches INTEGER NOT NULL DEFAULT 0,
        answers_json TEXT NOT NULL DEFAULT '{}',
        submitted_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS community_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        author_name TEXT NOT NULL DEFAULT 'Học viên Omni',
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        tag TEXT NOT NULL DEFAULT '#ielts',
        likes INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        word_or_title TEXT NOT NULL,
        content TEXT NOT NULL DEFAULT '',
        tags TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_settings (
        user_id TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (user_id, key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS system_settings (
        key TEXT PRIMARY KEY,
        value_json TEXT NOT NULL DEFAULT '{}',
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS exam_sessions (
        attempt_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        exam_id INTEGER NOT NULL DEFAULT 0,
        merged_exam_ids_json TEXT NOT NULL DEFAULT '[]',
        status TEXT NOT NULL DEFAULT 'in_progress',
        answers_json TEXT NOT NULL DEFAULT '{}',
        flagged_json TEXT NOT NULL DEFAULT '[]',
        notes_text TEXT NOT NULL DEFAULT '',
        remaining_sec INTEGER NOT NULL DEFAULT 0,
        started_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        submitted_at TEXT NOT NULL DEFAULT '',
        result_json TEXT NOT NULL DEFAULT '{}'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS game_saves (
        user_id TEXT NOT NULL,
        game_id TEXT NOT NULL,
        state_json TEXT NOT NULL DEFAULT '{}',
        high_score INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        PRIMARY KEY (user_id, game_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS revoked_tokens (
        jti TEXT PRIMARY KEY,
        user_id TEXT NOT NULL DEFAULT '',
        expires_at INTEGER NOT NULL DEFAULT 0,
        revoked_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        token_jti TEXT NOT NULL,
        refresh_token_hash TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        expires_at INTEGER NOT NULL DEFAULT 0,
        last_active_at INTEGER NOT NULL DEFAULT 0,
        revoked INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        session_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        qr_nonce TEXT NOT NULL DEFAULT '',
        qr_expires_at INTEGER NOT NULL DEFAULT 0,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        instructions TEXT NOT NULL DEFAULT '',
        due_at TEXT NOT NULL DEFAULT '',
        max_points REAL NOT NULL DEFAULT 100.0,
        assessment_id INTEGER NOT NULL DEFAULT 0,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER NOT NULL,
        classroom_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'present',
        marked_via TEXT NOT NULL DEFAULT 'manual',
        token_nonce TEXT NOT NULL DEFAULT '',
        marked_by TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(session_id, user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_attendance_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        attendance_id INTEGER NOT NULL DEFAULT 0,
        session_id INTEGER NOT NULL,
        classroom_id INTEGER NOT NULL,
        student_id TEXT NOT NULL,
        prev_status TEXT NOT NULL DEFAULT '',
        new_status TEXT NOT NULL,
        changed_by TEXT NOT NULL,
        reason TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_oral_rounds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        session_id INTEGER NOT NULL DEFAULT 0,
        student_id TEXT NOT NULL,
        round_no INTEGER NOT NULL DEFAULT 1,
        topic TEXT NOT NULL DEFAULT '',
        question_text TEXT NOT NULL DEFAULT '',
        followup_json TEXT NOT NULL DEFAULT '{}',
        teacher_score REAL,
        teacher_feedback TEXT NOT NULL DEFAULT '',
        created_by TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classroom_id INTEGER NOT NULL,
        filename TEXT NOT NULL,
        mime_type TEXT NOT NULL DEFAULT 'text/plain',
        content_hash TEXT NOT NULL,
        extracted_text TEXT NOT NULL DEFAULT '',
        page_count INTEGER NOT NULL DEFAULT 1,
        chunks_json TEXT NOT NULL DEFAULT '[]',
        uploaded_by TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_exam_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        assessment_id INTEGER NOT NULL,
        classroom_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        variant_code TEXT NOT NULL DEFAULT 'ORIG',
        started_at TEXT NOT NULL,
        expires_at INTEGER NOT NULL,
        submitted_at TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'in_progress',
        answers_json TEXT NOT NULL DEFAULT '{}',
        flagged_json TEXT NOT NULL DEFAULT '[]',
        objective_score REAL NOT NULL DEFAULT 0,
        essay_ai_json TEXT NOT NULL DEFAULT '[]',
        teacher_score REAL,
        teacher_feedback TEXT NOT NULL DEFAULT '',
        max_score REAL NOT NULL DEFAULT 0,
        release_answers INTEGER NOT NULL DEFAULT 1
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_revoked_tokens_exp ON revoked_tokens(expires_at)",
    "CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id, revoked)",
    "CREATE INDEX IF NOT EXISTS idx_auth_sessions_refresh ON auth_sessions(refresh_token_hash)",
    "CREATE INDEX IF NOT EXISTS idx_srs_user_due ON srs_cards(user_id, next_review_date)",
    "CREATE INDEX IF NOT EXISTS idx_game_saves_user ON game_saves(user_id, updated_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_prog_user_kind ON user_progress(user_id, kind)",
    "CREATE INDEX IF NOT EXISTS idx_act_user_date ON study_activity(user_id, study_date)",
    "CREATE INDEX IF NOT EXISTS idx_notes_user ON user_notes(user_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_exam_attempts_user ON exam_attempts(user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_exam_attempts_user_id ON exam_attempts(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_srs_cards_user_due ON srs_cards(user_id, next_review_date)",
    "CREATE INDEX IF NOT EXISTS idx_exam_sessions_user ON exam_sessions(user_id, status, updated_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_srs_decks_user ON user_decks(user_id)",
    """
    CREATE TABLE IF NOT EXISTS writing_drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        scope TEXT NOT NULL DEFAULT 'user',
        exam_id TEXT NOT NULL,
        attempt_id TEXT NOT NULL DEFAULT 'default',
        template_id TEXT NOT NULL DEFAULT 't2_discussion',
        mode TEXT NOT NULL DEFAULT 'guided',
        revision INTEGER NOT NULL DEFAULT 1,
        paragraphs_json TEXT NOT NULL DEFAULT '{}',
        notes_text TEXT NOT NULL DEFAULT '',
        word_count INTEGER NOT NULL DEFAULT 0,
        timer_deadline_ms INTEGER NOT NULL DEFAULT 0,
        idempotency_key TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(user_id, exam_id, attempt_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_writing_drafts_user_exam ON writing_drafts(user_id, exam_id)",
    """
    CREATE TABLE IF NOT EXISTS writing_mastery_progress (
        user_id TEXT NOT NULL,
        template_id TEXT NOT NULL,
        current_level INTEGER NOT NULL DEFAULT 1,
        best_score REAL NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0,
        time_spent_sec INTEGER NOT NULL DEFAULT 0,
        srs_next_review TEXT NOT NULL DEFAULT '',
        error_log_json TEXT NOT NULL DEFAULT '[]',
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        PRIMARY KEY (user_id, template_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS legal_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_code TEXT NOT NULL UNIQUE,
        category TEXT NOT NULL DEFAULT 'copyright',
        content_url TEXT NOT NULL,
        description TEXT NOT NULL,
        contact_channel TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_legal_reports_status ON legal_reports(status, created_at DESC)",
]


POSTGRES_SCHEMA_STATEMENTS: list[str] = [
    s.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    .replace("datetime('now')", "CURRENT_TIMESTAMP::text")
    for s in SQLITE_SCHEMA_STATEMENTS
]

VAULT_TABLES = (
    "users", "user_decks", "srs_cards", "user_progress", "exam_attempts",
    "weak_topics", "study_activity", "classrooms", "classroom_members",
    "custom_assessments", "assessment_submissions", "community_posts",
    "user_notes", "app_settings", "game_saves",
)


class CloudUserDB:
    """Async multi-user Cloud Database adapter (Turso HTTP v2 -> Postgres -> Local WAL SQLite)."""

    def __init__(self) -> None:
        self.backend: str = "tmp_sqlite_fallback"
        self.connected: bool = False
        self.url_masked: str = ""
        self.error: str | None = None

        self._turso_url: str = ""
        self._turso_token: str = ""
        self._http_client: httpx.AsyncClient | None = None

        self._pg_pool: Any = None
        self._sqlite_conn: aiosqlite.Connection | None = None
        self._sqlite_path: str = ""
        self._init_lock = asyncio.Lock()
        self._write_lock = asyncio.Lock()
        self._initialized: bool = False

    async def init(self) -> None:
        if self._initialized:
            return
        async with self._init_lock:
            if self._initialized:
                return

            turso_raw = os.environ.get("TURSO_DATABASE_URL", "").strip()
            turso_tok = os.environ.get("TURSO_AUTH_TOKEN", "").strip()
            pg_url = os.environ.get("DATABASE_URL", "").strip()

            # Priority 1: Turso Free Cloud SQLite via HTTP v2 pipeline
            if turso_raw and turso_tok:
                pipeline_url = _normalize_turso_pipeline_url(turso_raw)
                self._turso_url = pipeline_url
                self._turso_token = turso_tok
                self.url_masked = _mask_url(turso_raw)
                limits = httpx.Limits(max_connections=100, max_keepalive_connections=15, keepalive_expiry=15.0)
                client = httpx.AsyncClient(
                    timeout=15.0,
                    limits=limits,
                    headers={
                        "Authorization": f"Bearer {turso_tok}",
                        "Content-Type": "application/json",
                    },
                )
                try:
                    self._http_client = client
                    await self._turso_batch(
                        [(stmt, []) for stmt in SQLITE_SCHEMA_STATEMENTS]
                    )
                    self.backend = "turso"
                    self.connected = True
                    self.error = None
                    self._initialized = True
                    await self._ensure_schema_migrations()
                    return
                except Exception as exc:
                    self.error = f"Turso init failed, falling back: {exc}"
                    self._initialized = False
                    await client.aclose()
                    self._http_client = None

            # Priority 2: Neon / Supabase Postgres
            if pg_url and asyncpg is not None:
                self.url_masked = _mask_url(pg_url)
                try:
                    self._pg_pool = await asyncpg.create_pool(
                        dsn=pg_url, min_size=2, max_size=25, command_timeout=15.0
                    )
                    async with self._pg_pool.acquire() as conn:
                        for stmt in POSTGRES_SCHEMA_STATEMENTS:
                            await conn.execute(stmt)
                    self.backend = "postgres"
                    self.connected = True
                    self.error = None
                    self._initialized = True
                    await self._ensure_schema_migrations()
                    return
                except Exception as exc:
                    self.error = f"Postgres init failed, falling back: {exc}"
                    self._initialized = False
                    if self._pg_pool is not None:
                        await self._pg_pool.close()
                        self._pg_pool = None

            custom_db = os.environ.get("OMNI_USER_DB_PATH", "").strip()
            if custom_db:
                Path(custom_db).parent.mkdir(parents=True, exist_ok=True)
                fallback_path = custom_db
            else:
                fallback_path = ":memory:" if os.name == "nt" else "/tmp/hot_users.db"
                if os.environ.get("ZOPALISH_V09_STAGE") == "1":
                    stage_dir = Path(__file__).resolve().parents[1] / ".cache" / "v09"
                    fallback_path = (":memory:" if os.environ.get("ZOPALISH_STAGE_EPHEMERAL") == "1"
                                     else str(stage_dir / "users.db"))

            self._sqlite_path = fallback_path
            self.url_masked = fallback_path
            conn = await aiosqlite.connect(fallback_path, timeout=20.0)
            conn.row_factory = aiosqlite.Row
            await conn.execute("PRAGMA journal_mode=WAL;")
            await conn.execute("PRAGMA synchronous=NORMAL;")
            await conn.execute("PRAGMA foreign_keys=ON;")
            await conn.execute("PRAGMA busy_timeout=5000;")
            for stmt in SQLITE_SCHEMA_STATEMENTS:
                await conn.execute(stmt)
            await conn.commit()
            self._sqlite_conn = conn
            self.backend = "tmp_sqlite_fallback"
            self.connected = True
            self._initialized = True
            await self._ensure_schema_migrations()

    async def close(self) -> None:
        if self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None
        if self._pg_pool is not None:
            await self._pg_pool.close()
            self._pg_pool = None
        if self._sqlite_conn is not None:
            await self._sqlite_conn.close()
            self._sqlite_conn = None
        self._initialized = False

    def get_status(self) -> dict[str, Any]:
        gdrive_ready = bool(
            os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip()
            and os.environ.get("GDRIVE_FOLDER_ID", "").strip()
        )
        return {
            "backend": self.backend,
            "connected": self.connected,
            "url_masked": self.url_masked,
            "error": self.error,
            "tiers": {
                "tier1_hot_sqlite": self._sqlite_path or None,
                "tier2_turso_sync": self.backend == "turso" and self.connected,
                "tier3_scoped_gdrive_vault": gdrive_ready,
            },
        }

    async def _vault_snapshot(self) -> bytes:
        """Export allowlisted tables from one committed database snapshot."""
        archive = sqlite3.connect(":memory:")
        try:
            columns = {}
            queries = []
            for table in VAULT_TABLES:
                ddl = next(s for s in SQLITE_SCHEMA_STATEMENTS if f"CREATE TABLE IF NOT EXISTS {table} (" in s)
                archive.execute(ddl)
                fields = [r[1] for r in archive.execute(f"PRAGMA table_info({table})")]
                columns[table] = fields
                queries.append(f"SELECT {', '.join(fields)} FROM {table}")
            if self.backend == "turso":
                statements = [(sql, []) for sql in ("BEGIN", *queries, "COMMIT")]
                records = [result["rows"] for result in (await self._turso_batch(statements))[1:-1]]
            elif self.backend == "postgres":
                async with self._pg_pool.acquire() as conn:
                    async with conn.transaction(isolation="repeatable_read", readonly=True):
                        records = [await conn.fetch(sql) for sql in queries]
            else:
                async with self._write_lock:
                    await self._sqlite_conn.execute("BEGIN")
                    try:
                        records = [await self._sqlite_conn.execute_fetchall(sql) for sql in queries]
                    finally:
                        await self._sqlite_conn.rollback()
            for table, rows in zip(VAULT_TABLES, records, strict=True):
                fields = columns[table]
                placeholders = ", ".join("?" for _ in fields)
                archive.executemany(f"INSERT INTO {table} VALUES ({placeholders})",
                                    ([row[key] for key in fields] for row in rows))
            archive.commit()
            return archive.serialize()
        finally:
            archive.close()

    async def backup_to_scoped_gdrive_vault(self) -> bool:
        """
        Tier-3 Scoped Service-Account Google Drive Vault (5m sync).
        Strictly no-op unless BOTH GDRIVE_SERVICE_ACCOUNT_JSON and GDRIVE_FOLDER_ID are configured.
        Never touches user's personal PC Drive!
        """
        sa_raw = os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip()
        folder_id = os.environ.get("GDRIVE_FOLDER_ID", "").strip()
        if os.name == "nt" or not sa_raw or not folder_id or not self.connected:
            return False
        try:
            import json as _json
            from google.oauth2 import service_account  # type: ignore
            from google.auth.transport.requests import Request as GoogleAuthRequest  # type: ignore

            sa_info = _json.loads(sa_raw) if sa_raw.startswith("{") else _json.loads(Path(sa_raw).read_text(encoding="utf-8"))
            creds = service_account.Credentials.from_service_account_info(
                sa_info, scopes=["https://www.googleapis.com/auth/drive.file"]
            )
            await asyncio.to_thread(creds.refresh, GoogleAuthRequest())
            data_bytes = await self._vault_snapshot()
            meta = _json.dumps({"name": "zopalish_hot_users_backup.db", "parents": [folder_id]})
            boundary = "===zopalish_vault==="
            body = (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n"
            ).encode("utf-8") + data_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
                    headers={
                        "Authorization": f"Bearer {creds.token}",
                        "Content-Type": f"multipart/related; boundary={boundary}",
                    },
                    content=body,
                )
                return resp.status_code in (200, 201)
        except Exception:
            return False

    async def drive_vault_loop(self) -> None:
        while True:
            await asyncio.sleep(300)
            try:
                await self.backup_to_scoped_gdrive_vault()
            except asyncio.CancelledError:
                break
            except Exception:
                pass

    async def reconnect(self) -> bool:
        """Reset hung Turso HTTP pool & re-handshake cleanly without dropping user data."""
        turso_raw = os.environ.get("TURSO_DATABASE_URL", "").strip()
        turso_tok = os.environ.get("TURSO_AUTH_TOKEN", "").strip()
        if not (turso_raw and turso_tok):
            return self.connected
        pipeline_url = _normalize_turso_pipeline_url(turso_raw)
        try:
            if self._http_client is not None:
                await self._http_client.aclose()
        except Exception:
            pass
        self._turso_url = pipeline_url
        self._turso_token = turso_tok
        self.url_masked = _mask_url(turso_raw)
        self._http_client = httpx.AsyncClient(
            timeout=15.0,
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=15, keepalive_expiry=15.0),
            headers={"Authorization": f"Bearer {turso_tok}", "Content-Type": "application/json"},
        )
        try:
            await self._turso_batch([("SELECT 1 AS ok", [])])
            self.backend = "turso"
            self.connected = True
            self.error = None
            return True
        except Exception as exc:
            self.error = f"Turso reconnect failed: {exc}"
            return False

    # -----------------------------------------------------------------------
    # Low-Level Query Execution Across Backends
    # -----------------------------------------------------------------------
    async def _turso_batch(
        self, statements: list[tuple[str, list[Any] | tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if self._http_client is None:
            raise RuntimeError("Turso HTTP client is not initialized")

        reqs: list[dict[str, Any]] = []
        for sql, params in statements:
            reqs.append(
                {
                    "type": "execute",
                    "stmt": {
                        "sql": sql,
                        "args": [_to_hrana_arg(p) for p in params],
                    },
                }
            )
        reqs.append({"type": "close"})

        resp: httpx.Response | None = None
        last_exc: Exception | None = None
        for attempt, delay in enumerate((0.0, 0.4, 1.2)):
            if delay > 0:
                await asyncio.sleep(delay)
            try:
                resp = await self._http_client.post(self._turso_url, json={"requests": reqs})
                if resp.status_code >= 500 and attempt < 2:
                    continue
                break
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last_exc = exc
                if attempt < 2:
                    try:
                        await self._http_client.aclose()
                    except Exception:
                        pass
                    self._http_client = httpx.AsyncClient(
                        timeout=15.0,
                        limits=httpx.Limits(max_connections=100, max_keepalive_connections=15, keepalive_expiry=15.0),
                        headers={
                            "Authorization": f"Bearer {self._turso_token}",
                            "Content-Type": "application/json",
                        },
                    )
                    continue
                raise RuntimeError(f"Turso transport error: {exc}") from exc
        if resp is None:
            raise RuntimeError(f"Turso transport error: {last_exc}")
        if resp.status_code >= 400:
            raise RuntimeError(f"Turso HTTP {resp.status_code}: {resp.text[:250]}")

        payload = resp.json()
        results_out: list[dict[str, Any]] = []
        for idx, item in enumerate(payload.get("results", [])):
            if idx >= len(statements):
                break
            if item.get("type") == "error":
                err_msg = (item.get("error") or {}).get("message", "Unknown Turso SQL error")
                raise RuntimeError(err_msg)
            exec_res = ((item.get("response") or {}).get("result")) or {}
            cols = [c.get("name", f"col_{i}") for i, c in enumerate(exec_res.get("cols") or [])]
            parsed_rows: list[dict[str, Any]] = []
            for raw_row in exec_res.get("rows") or []:
                row_dict = {}
                for c_idx, cell in enumerate(raw_row):
                    col_name = cols[c_idx] if c_idx < len(cols) else f"col_{c_idx}"
                    row_dict[col_name] = _from_hrana_cell(cell)
                parsed_rows.append(row_dict)
            raw_rowid = exec_res.get("last_insert_rowid")
            results_out.append(
                {
                    "rows": parsed_rows,
                    "affected_row_count": int(exec_res.get("affected_row_count") or 0),
                    "last_insert_rowid": int(raw_rowid) if raw_rowid is not None else None,
                }
            )
        return results_out

    @staticmethod
    def _pg_sql(sql: str) -> str:
        # Convert SQLite `?` placeholders to Postgres `$1, $2, ...`
        idx = 0

        def _repl(_m: re.Match[str]) -> str:
            nonlocal idx
            idx += 1
            return f"${idx}"

        return re.sub(r"\?", _repl, sql)

    async def query_all(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        if not self._initialized:
            await self.init()

        if self.backend == "turso":
            res = await self._turso_batch([(sql, params)])
            return res[0]["rows"] if res else []

        if self.backend == "postgres":
            pg_sql = self._pg_sql(sql)
            async with self._pg_pool.acquire() as conn:
                rows = await conn.fetch(pg_sql, *params)
                return [dict(r) for r in rows]

        assert self._sqlite_conn is not None
        async with self._sqlite_conn.execute(sql, tuple(params)) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def query_one(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = await self.query_all(sql, params)
        return rows[0] if rows else None

    async def execute(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> dict[str, Any]:
        if not self._initialized:
            await self.init()

        if self.backend == "turso":
            res = await self._turso_batch([(sql, params)])
            return res[0] if res else {"rows": [], "affected_row_count": 0, "last_insert_rowid": None}

        if self.backend == "postgres":
            pg_sql = self._pg_sql(sql)
            async with self._pg_pool.acquire() as conn:
                if pg_sql.lstrip().upper().startswith("INSERT") and "RETURNING" not in pg_sql.upper():
                    try:
                        row = await conn.fetchrow(pg_sql + " RETURNING id", *params)
                        return {"rows": [dict(row)] if row else [], "affected_row_count": 1, "last_insert_rowid": row["id"] if row else None}
                    except Exception:
                        status = await conn.execute(pg_sql, *params)
                        return {"rows": [], "affected_row_count": 1, "last_insert_rowid": None, "status": status}
                status = await conn.execute(pg_sql, *params)
                return {"rows": [], "affected_row_count": 1, "last_insert_rowid": None, "status": status}

        assert self._sqlite_conn is not None
        async with self._write_lock:
            cur = await self._sqlite_conn.execute(sql, tuple(params))
            last_id = cur.lastrowid
            rc = cur.rowcount
            await cur.close()
            await self._sqlite_conn.commit()
            return {"rows": [], "affected_row_count": rc, "last_insert_rowid": last_id}

    async def execute_batch(self, statements: list[tuple[str, list[Any] | tuple[Any, ...]]]) -> None:
        if not statements:
            return
        if not self._initialized:
            await self.init()

        if self.backend == "turso":
            # Send in chunks of 40 to keep payload compact
            for i in range(0, len(statements), 40):
                await self._turso_batch(statements[i : i + 40])
            return

        if self.backend == "postgres":
            async with self._pg_pool.acquire() as conn:
                async with conn.transaction():
                    for sql, params in statements:
                        await conn.execute(self._pg_sql(sql), *params)
            return

        assert self._sqlite_conn is not None
        async with self._write_lock:
            for sql, params in statements:
                await self._sqlite_conn.execute(sql, tuple(params))
            await self._sqlite_conn.commit()

    # -----------------------------------------------------------------------
    # Domain Helpers (Users, XP/Streak, SRS, Progress, Cloud Sync)
    # -----------------------------------------------------------------------
    async def _ensure_schema_migrations(self) -> None:
        alter_cols = [
            "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student'",
            "ALTER TABLE users ADD COLUMN plan TEXT NOT NULL DEFAULT 'free'",
            "ALTER TABLE users ADD COLUMN google_sub TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE users ADD COLUMN facebook_id TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE users ADD COLUMN reset_code TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE users ADD COLUMN reset_code_exp TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE auth_sessions ADD COLUMN refresh_token_hash TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE auth_sessions ADD COLUMN last_active_at INTEGER NOT NULL DEFAULT 0",
        ]
        for stmt in alter_cols:
            try:
                await self.execute(stmt, ())
            except Exception:
                pass
        try:
            await self.execute("CREATE INDEX IF NOT EXISTS idx_auth_sessions_refresh ON auth_sessions(refresh_token_hash)", ())
        except Exception:
            pass
        existing_cfg = await self.get_system_setting("commercial_config", None)
        if existing_cfg is None:
            start = datetime.now(timezone.utc)
            await self.set_system_setting(
                "commercial_config",
                {
                    "free_trial_promax_enabled": True,
                    "global_trial_enabled": True,
                    "global_trial_days": 14,
                    "global_trial_start": start.isoformat(),
                    "global_trial_end": (start + timedelta(days=14)).isoformat(),
                    "promo_codes": {"ZOPA2026": 20, "VIPPRO": 30},
                    "bank_info": {
                        "bank_id": "",
                        "account_no": "",
                        "account_name": "ZOPALISH STUDIO",
                        "pro_price_vnd": 99000,
                        "promax_price_vnd": 199000,
                    },
                },
            )
        elif "global_trial_enabled" not in existing_cfg:
            from backend import promo_engine
            row = await self.query_one("SELECT updated_at FROM system_settings WHERE key = ?", ("commercial_config",))
            start = promo_engine.parse_iso((row or {}).get("updated_at")) or datetime.now(timezone.utc)
            existing_cfg.update(
                global_trial_enabled=bool(existing_cfg.get("free_trial_promax_enabled", False)),
                global_trial_days=14, global_trial_start=start.isoformat(),
                global_trial_end=(start + timedelta(days=14)).isoformat(),
            )
            await self.set_system_setting("commercial_config", existing_cfg)

    async def get_system_setting(self, key: str, default: Any = None) -> Any:
        import json as _json
        row = await self.query_one("SELECT value_json FROM system_settings WHERE key = ?", (key,))
        if not row:
            return default
        try:
            return _json.loads(str(row.get("value_json") or "{}"))
        except Exception:
            return default

    async def set_system_setting(self, key: str, value: Any) -> None:
        import json as _json
        raw = _json.dumps(value, ensure_ascii=False)
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await self.execute(
            """
            INSERT INTO system_settings(key, value_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
            """,
            (key, raw, now_s),
        )

    async def ensure_user(self, user_id: str) -> dict[str, Any]:
        uid = (user_id or "guest").strip()[:64] or "guest"
        row = await self.query_one("SELECT * FROM users WHERE id = ?", (uid,))
        if row:
            row["next_level_xp"] = int(row.get("level") or 1) * 250
            return row

        today = date.today().isoformat()
        is_guest_uid = uid == "guest" or uid.startswith("g_")
        if uid == "guest":
            uname = "guest"
        elif is_guest_uid:
            uname = f"guest_{uid[2:14]}"
        else:
            uname = f"user_{uid[:16]}_{abs(hash(uid)) % 10000}"
        disp = "Khách — Chưa đăng nhập" if is_guest_uid else uname
        await self.execute(
            """
            INSERT INTO users(id, username, email, password_hash, display_name, cefr_level, target_exam, streak_days, xp, level, last_study_date)
            VALUES (?, ?, '', '', ?, '', 'IELTS', 1, 0, 1, ?)
            ON CONFLICT(id) DO NOTHING
            """,
            (uid, uname, disp, today),
        )
        # Seed default deck for user
        await self.execute(
            """
            INSERT INTO user_decks(user_id, name, description)
            VALUES (?, 'Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định đồng bộ Cloud')
            ON CONFLICT(user_id, name) DO NOTHING
            """,
            (uid,),
        )
        created = await self.query_one("SELECT * FROM users WHERE id = ?", (uid,))
        assert created is not None
        created["next_level_xp"] = int(created.get("level") or 1) * 250
        return created

    async def record_study_and_xp(
        self,
        user_id: str,
        skill: str = "general",
        minutes_spent: int = 0,
        cards_reviewed: int = 0,
        xp_earned: int = 0,
    ) -> dict[str, Any]:
        prof = await self.ensure_user(user_id)
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()

        streak = int(prof.get("streak_days") or 1)
        last_d = str(prof.get("last_study_date") or "")
        if last_d == yesterday:
            streak += 1
        elif last_d != today:
            streak = max(1, streak if (minutes_spent == 0 and cards_reviewed == 0 and xp_earned == 0) else 1)

        new_xp = int(prof.get("xp") or 0) + max(0, int(xp_earned))
        new_level = 1 + (new_xp // 250)

        stmts: list[tuple[str, list[Any]]] = [
            (
                "UPDATE users SET streak_days = ?, xp = ?, level = ?, last_study_date = ? WHERE id = ?",
                [streak, new_xp, new_level, today, prof["id"]],
            )
        ]
        if minutes_spent > 0 or cards_reviewed > 0 or xp_earned > 0:
            stmts.append(
                (
                    """
                    INSERT INTO study_activity(user_id, study_date, skill, minutes_spent, cards_reviewed, xp_earned)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    [prof["id"], today, skill, max(0, int(minutes_spent)), max(0, int(cards_reviewed)), max(0, int(xp_earned))],
                )
            )
        await self.execute_batch(stmts)
        updated = await self.query_one("SELECT * FROM users WHERE id = ?", (prof["id"],))
        assert updated is not None
        updated["next_level_xp"] = int(updated.get("level") or 1) * 250
        return updated

    async def merge_cloud_sync(self, user_id: str, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Idempotently merge browser IndexedDB snapshot into CloudUserDB, or pull-only on user switch."""
        prof = await self.ensure_user(user_id)
        uid = prof["id"]
        pull_only = bool(snapshot.get("pull_only"))
        source_uid = str(snapshot.get("source_user_id") or "").strip()

        if not pull_only and (not source_uid or source_uid == uid):
            stmts: list[tuple[str, list[Any]]] = []

            # 1. Profile / CEFR / XP max-merge
            client_prof = snapshot.get("profile") or {}
            if isinstance(client_prof, dict):
                merged_xp = max(int(prof.get("xp") or 0), int(client_prof.get("xp") or 0))
                merged_streak = max(int(prof.get("streak_days") or 1), int(client_prof.get("streak_days") or 1))
                merged_level = max(int(prof.get("level") or 1), 1 + (merged_xp // 250))
                cefr = str(client_prof.get("cefr_level") or prof.get("cefr_level") or "")
                target_exam = str(client_prof.get("target_exam") or prof.get("target_exam") or "IELTS")
                stmts.append(
                    (
                        "UPDATE users SET xp = ?, streak_days = ?, level = ?, cefr_level = ?, target_exam = ? WHERE id = ?",
                        [merged_xp, merged_streak, merged_level, cefr, target_exam, uid],
                    )
                )

            # 2. SRS cards merge
            cards = snapshot.get("srs_cards") or []
            if isinstance(cards, list):
                for c in cards[:300]:
                    if not isinstance(c, dict):
                        continue
                    word = str(c.get("word") or "").strip().lower()
                    if not word:
                        continue
                    vocab_id = int(c.get("vocab_id") or 0)
                    deck_id = int(c.get("deck_id") or 1)
                    ef = float(c.get("ease_factor") or 2.5)
                    interval = int(c.get("interval") or 0)
                    reps = int(c.get("repetitions") or 0)
                    next_rev = str(c.get("next_review_date") or date.today().isoformat())
                    status = str(c.get("status") or "learning")
                    last_rev = str(c.get("last_reviewed_at") or "")
                    stmts.append(
                        (
                            """
                            INSERT INTO srs_cards(user_id, deck_id, vocab_id, word, ease_factor, interval, repetitions, next_review_date, status, last_reviewed_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(user_id, word) DO UPDATE SET
                                ease_factor = CASE WHEN excluded.repetitions >= srs_cards.repetitions THEN excluded.ease_factor ELSE srs_cards.ease_factor END,
                                interval = CASE WHEN excluded.interval > srs_cards.interval THEN excluded.interval ELSE srs_cards.interval END,
                                repetitions = CASE WHEN excluded.repetitions > srs_cards.repetitions THEN excluded.repetitions ELSE srs_cards.repetitions END,
                                next_review_date = CASE WHEN excluded.repetitions >= srs_cards.repetitions THEN excluded.next_review_date ELSE srs_cards.next_review_date END,
                                status = CASE WHEN excluded.repetitions >= srs_cards.repetitions THEN excluded.status ELSE srs_cards.status END
                            """,
                            [uid, deck_id, vocab_id, word, ef, interval, reps, next_rev, status, last_rev],
                        )
                    )

            # 3. User progress merge
            progress_list = snapshot.get("user_progress") or []
            if isinstance(progress_list, list):
                for p in progress_list[:400]:
                    if not isinstance(p, dict):
                        continue
                    kind = str(p.get("kind") or "").strip()
                    item_key = str(p.get("item_key") or "").strip()
                    if not kind or not item_key:
                        continue
                    completed = 1 if p.get("completed") else 0
                    best_score = float(p.get("best_score") or 0)
                    meta = p.get("meta_json")
                    if not isinstance(meta, str):
                        meta = json.dumps(meta or {}, ensure_ascii=False)
                    stmts.append(
                        (
                            """
                            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
                                completed = MAX(user_progress.completed, excluded.completed),
                                best_score = MAX(user_progress.best_score, excluded.best_score),
                                meta_json = excluded.meta_json,
                                updated_at = excluded.updated_at
                            """,
                            [uid, kind, item_key, completed, best_score, meta, datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
                        )
                    )

            # 4. Notes merge (dedup by word_or_title)
            notes = snapshot.get("notes") or []
            if isinstance(notes, list):
                existing_notes = await self.query_all(
                    "SELECT id, word_or_title FROM user_notes WHERE user_id = ?", (uid,)
                )
                by_title = {str(n["word_or_title"]).lower(): int(n["id"]) for n in existing_notes}
                for n in notes[:200]:
                    if not isinstance(n, dict):
                        continue
                    title = str(n.get("word_or_title") or "").strip()
                    if not title:
                        continue
                    content = str(n.get("content") or "")
                    tags = str(n.get("tags") or "")
                    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    if title.lower() in by_title:
                        stmts.append(
                            (
                                "UPDATE user_notes SET content = ?, tags = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                                [content, tags, now_s, by_title[title.lower()], uid],
                            )
                        )
                    else:
                        stmts.append(
                            (
                                "INSERT INTO user_notes(user_id, word_or_title, content, tags, updated_at) VALUES (?, ?, ?, ?, ?)",
                                [uid, title, content, tags, now_s],
                            )
                        )

            if stmts:
                await self.execute_batch(stmts)

        # Return fresh authoritative cloud state for uid
        fresh_prof = await self.ensure_user(uid)
        safe_prof = {
            k: v
            for k, v in fresh_prof.items()
            if k not in ("password_hash", "reset_code", "reset_code_exp")
        }
        fresh_cards = await self.query_all("SELECT * FROM srs_cards WHERE user_id = ? ORDER BY id DESC LIMIT 300", (uid,))
        fresh_prog = await self.query_all("SELECT * FROM user_progress WHERE user_id = ?", (uid,))
        fresh_notes = await self.query_all("SELECT * FROM user_notes WHERE user_id = ? ORDER BY updated_at DESC LIMIT 200", (uid,))
        return {
            "ok": True,
            "backend": self.backend,
            "pull_only": pull_only or (bool(source_uid) and source_uid != uid),
            "user": safe_prof,
            "profile": safe_prof,
            "srs_cards": fresh_cards,
            "user_progress": fresh_prog,
            "notes": fresh_notes,
        }

    async def delete_user_cascade(self, user_id: str) -> dict[str, Any]:
        """Delete a user and all owned rows across every user-scoped table."""
        uid = (user_id or "").strip()
        if not uid:
            return {"ok": False, "deleted_user_id": "", "errors": ["empty user_id"]}

        user_tables = (
            ("srs_cards", "user_id"),
            ("user_decks", "user_id"),
            ("user_progress", "user_id"),
            ("exam_attempts", "user_id"),
            ("weak_topics", "user_id"),
            ("study_activity", "user_id"),
            ("user_notes", "user_id"),
            ("app_settings", "user_id"),
            ("classroom_members", "user_id"),
            ("assessment_submissions", "user_id"),
            ("community_posts", "user_id"),
            ("classrooms", "teacher_id"),
        )
        cleared: list[str] = []
        errors: list[str] = []
        for table, col in user_tables:
            try:
                await self.execute(f"DELETE FROM {table} WHERE {col} = ?", (uid,))
                cleared.append(table)
            except Exception as exc:
                errors.append(f"{table}: {exc}")

        await self.execute("DELETE FROM users WHERE id = ?", (uid,))
        cleared.append("users")
        return {
            "ok": True,
            "deleted_user_id": uid,
            "tables_cleared": cleared,
            "warnings": errors,
        }


cloud_db = CloudUserDB()
