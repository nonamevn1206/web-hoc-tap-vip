"""Durable SQLite chunked queue for multi-hour ZopaSpeech jobs (checkpoint, resume, partial streaming)."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator
import uuid

from .classifier import estimate_text_cefr


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ZopaSpeechJobStore:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS zopaspeech_jobs (
                    job_id TEXT PRIMARY KEY,
                    media_key TEXT NOT NULL,
                    sha256 TEXT DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    media_kind TEXT NOT NULL DEFAULT 'conversation',
                    transcript_status TEXT NOT NULL DEFAULT 'QUEUED',
                    source_tier TEXT NOT NULL DEFAULT 'none',
                    total_duration_sec REAL NOT NULL DEFAULT 0.0,
                    processed_sec REAL NOT NULL DEFAULT 0.0,
                    has_word_timestamps INTEGER NOT NULL DEFAULT 0,
                    cefr TEXT NOT NULL DEFAULT 'B1',
                    notice_vi TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_zs_jobs_media ON zopaspeech_jobs(media_key, sha256)")
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS zopaspeech_chunks (
                    job_id TEXT NOT NULL,
                    chunk_idx INTEGER NOT NULL,
                    start_sec REAL NOT NULL,
                    end_sec REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    segments_json TEXT NOT NULL DEFAULT '[]',
                    error TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (job_id, chunk_idx)
                )
                """
            )

    def create_chunked_job(
        self,
        *,
        media_key: str,
        title: str,
        total_duration_sec: float,
        chunk_sec: float = 300.0,
        sha256: str = "",
        media_kind: str = "lecture",
    ) -> dict[str, Any]:
        # Cache reuse check: return existing READY job if media_key & sha256 match
        with self._connect() as db:
            cached = db.execute(
                "SELECT * FROM zopaspeech_jobs WHERE media_key = ? AND transcript_status = 'READY' ORDER BY updated_at DESC LIMIT 1",
                (media_key,),
            ).fetchone()
            if cached and (not sha256 or cached["sha256"] == sha256):
                return self.get_job(cached["job_id"]) or dict(cached)

            job_id = f"zs_{uuid.uuid4().hex[:12]}"
            now = _utc_now()
            dur = max(0.0, float(total_duration_sec))
            db.execute(
                """
                INSERT INTO zopaspeech_jobs
                (job_id, media_key, sha256, title, media_kind, transcript_status, total_duration_sec, processed_sec, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'QUEUED', ?, 0.0, ?, ?)
                """,
                (job_id, media_key, sha256, title, media_kind, dur, now, now),
            )
            step = max(60.0, float(chunk_sec))
            chunks: list[tuple[str, int, float, float, str]] = []
            cur = 0.0
            idx = 0
            while cur < dur or idx == 0:
                end = min(dur, cur + step) if dur > 0 else step
                chunks.append((job_id, idx, round(cur, 3), round(end, 3), now))
                if dur <= 0 or end >= dur:
                    break
                cur = end
                idx += 1
            db.executemany(
                "INSERT INTO zopaspeech_chunks(job_id, chunk_idx, start_sec, end_sec, updated_at) VALUES (?, ?, ?, ?, ?)",
                chunks,
            )
        return self.get_job(job_id) or {}

    def next_pending_chunk(self, job_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM zopaspeech_chunks WHERE job_id = ? AND status IN ('pending', 'retry') ORDER BY chunk_idx ASC LIMIT 1",
                (job_id,),
            ).fetchone()
            return dict(row) if row else None

    def complete_chunk(
        self,
        job_id: str,
        chunk_idx: int,
        segments: list[dict[str, Any]],
        *,
        source_tier: str = "ytdlp_json3",
        has_word_timestamps: bool = False,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._connect() as db:
            existing = db.execute(
                "SELECT status FROM zopaspeech_chunks WHERE job_id = ? AND chunk_idx = ?",
                (job_id, chunk_idx),
            ).fetchone()
            if existing and existing["status"] == "done":
                # Do NOT reprocess already completed chunks
                return self.get_job(job_id) or {}

            db.execute(
                "UPDATE zopaspeech_chunks SET status = 'done', segments_json = ?, error = '', updated_at = ? WHERE job_id = ? AND chunk_idx = ?",
                (json.dumps(segments, ensure_ascii=False), now, job_id, chunk_idx),
            )
            rows = db.execute("SELECT * FROM zopaspeech_chunks WHERE job_id = ? ORDER BY chunk_idx ASC", (job_id,)).fetchall()
            done_sec = sum(max(0.0, float(r["end_sec"]) - float(r["start_sec"])) for r in rows if r["status"] == "done")
            all_done = bool(rows) and all(r["status"] == "done" for r in rows)
            any_blocked = any(r["status"] == "blocked" for r in rows)
            all_segs: list[dict[str, Any]] = []
            for r in rows:
                if r["status"] == "done":
                    all_segs.extend(json.loads(r["segments_json"] or "[]"))
            new_status = "READY" if all_done and all_segs else ("BLOCKED" if all_done and any_blocked else ("PARTIAL_READY" if all_segs else "PROCESSING"))
            cefr = estimate_text_cefr(" ".join(str(s.get("text") or "") for s in all_segs[:25])) if all_segs else "B1"
            db.execute(
                """
                UPDATE zopaspeech_jobs
                SET transcript_status = ?, source_tier = ?, processed_sec = ?, has_word_timestamps = MAX(has_word_timestamps, ?), cefr = ?, updated_at = ?
                WHERE job_id = ?
                """,
                (new_status, source_tier, round(done_sec, 3), 1 if has_word_timestamps else 0, cefr, now, job_id),
            )
        return self.get_job(job_id) or {}

    def fail_chunk(self, job_id: str, chunk_idx: int, error: str, *, max_attempts: int = 3) -> dict[str, Any]:
        now = _utc_now()
        with self._connect() as db:
            row = db.execute("SELECT attempts FROM zopaspeech_chunks WHERE job_id = ? AND chunk_idx = ?", (job_id, chunk_idx)).fetchone()
            attempts = int((row["attempts"] if row else 0) + 1)
            st = "blocked" if attempts >= max_attempts else "retry"
            db.execute(
                "UPDATE zopaspeech_chunks SET status = ?, attempts = ?, error = ?, updated_at = ? WHERE job_id = ? AND chunk_idx = ?",
                (st, attempts, str(error)[:200], now, job_id, chunk_idx),
            )
            if st == "blocked":
                db.execute("UPDATE zopaspeech_jobs SET transcript_status = 'BLOCKED', error = ?, updated_at = ? WHERE job_id = ? AND transcript_status NOT IN ('READY', 'PARTIAL_READY')", (str(error)[:200], now, job_id))
        return self.get_job(job_id) or {}

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            job = db.execute("SELECT * FROM zopaspeech_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not job:
                return None
            chunks = db.execute("SELECT chunk_idx, start_sec, end_sec, status, attempts, error, segments_json FROM zopaspeech_chunks WHERE job_id = ? ORDER BY chunk_idx ASC", (job_id,)).fetchall()
            segments: list[dict[str, Any]] = []
            for ch in chunks:
                if ch["status"] == "done":
                    for s in json.loads(ch["segments_json"] or "[]"):
                        s = dict(s)
                        s["idx"] = len(segments)
                        segments.append(s)
            d = dict(job)
            tot = float(d.get("total_duration_sec") or 0.0)
            proc = float(d.get("processed_sec") or 0.0)
            d["progress_pct"] = round(min(100.0, (proc / tot) * 100.0), 1) if tot > 0 else (100.0 if d["transcript_status"] == "READY" else 0.0)
            d["chunks_total"] = len(chunks)
            d["chunks_done"] = sum(1 for c in chunks if c["status"] == "done")
            d["has_word_timestamps"] = bool(d.get("has_word_timestamps"))
            d["segments"] = segments
            return d
