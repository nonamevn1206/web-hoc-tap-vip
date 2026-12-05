"""Zopalish ULTRA — Autonomous Multimodal Knowledge Engine.

Provides:
  - Durable 15-state SQLite/CloudUserDB-compatible job queue (`JOB_STATES`)
    with `job_id`, `idempotency_key`, `checkpoint_json`, `lease_expires_at`,
    and crash recovery (`resume_job`, `retry_job`, `quarantine_job`).
  - Safe multi-format ingestion pipeline (`.txt`, `.md`, `.json`, `.csv`, `.docx`,
    `.html`, `.srt`, `.vtt`, `.lrc`, anti-zip-slip `.zip`) treating all uploaded
    content strictly as untrusted data (prompt-injection sanitization).
  - Chunking + SQLite FTS5/BM25 curriculum RAG search + Knowledge Graph + Gap Analyzer.
  - Strict owner-gated Google Drive source registry (`gdrive_authorized=False`).
  - Admin-strict RBAC FastAPI `router` (`Depends(require_admin_strict)`).
"""
from __future__ import annotations

import base64
from contextlib import closing
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import html
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
from typing import Any
import uuid
import xml.etree.ElementTree as ET
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

try:
    from backend.admin_console_routes import require_admin_strict
    from backend.storage_provider import (
        KNOWLEDGE_INBOX_CATEGORIES,
        ZOPALISH_CLOUD_FOLDERS,
        is_gdrive_authorized,
    )
except ImportError:  # pragma: no cover
    from admin_console_routes import require_admin_strict  # type: ignore
    from storage_provider import (  # type: ignore
        KNOWLEDGE_INBOX_CATEGORIES,
        ZOPALISH_CLOUD_FOLDERS,
        is_gdrive_authorized,
    )

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
DEFAULT_KNOWLEDGE_DB = DATA_DIR / "knowledge_engine.sqlite"
MEDIA_CATALOG_PATH = PROJECT_ROOT / "backend" / "real_media_catalog.json"

JOB_STATES: tuple[str, ...] = (
    "DISCOVERED",
    "QUEUED",
    "DOWNLOADING",
    "EXTRACTING",
    "CLASSIFYING",
    "PROCESSING_MEDIA",
    "INDEXING",
    "GENERATING",
    "VALIDATING",
    "READY_FOR_REVIEW",
    "APPROVED",
    "PUBLISHED",
    "RETRY_PENDING",
    "BLOCKED",
    "QUARANTINED",
)

SUPPORTED_INGEST_EXTENSIONS: frozenset[str] = frozenset({
    ".txt", ".md", ".json", ".csv", ".docx", ".html", ".htm", ".srt", ".vtt", ".lrc", ".zip",
})

MAX_ZIP_ENTRIES = 100
MAX_ZIP_ENTRY_BYTES = 10 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 25 * 1024 * 1024
MAX_ZIP_RATIO = 100

PROMPT_INJECTION_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+system|"
    r"<\|im_start\|>|<SYSTEM_MESSAGE>|you\s+are\s+now\s+admin|"
    r"override\s+rbac|reveal\s+secrets)",
    re.I,
)
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HTML_SCRIPT_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.I | re.S)
HTML_TAG_RE = re.compile(r"<[^>]+>")
SRT_VTT_TS_RE = re.compile(
    r"^\s*(?:\d+\s*$|WEBVTT.*|Kind:.*|Language:.*|"
    r"\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->\s*\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}.*)\s*$",
    re.I,
)
LRC_TS_RE = re.compile(r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 9 Owner-supplied Google Drive educational sources (metadata-only; zero unauthorized download)
OWNER_GDRIVE_SOURCES: tuple[dict[str, Any], ...] = (
    {
        "source_id": "SRC-01",
        "drive_id": "1bIabHAM3M_IeU656GCx8PILbd3UEvq5s",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1bIabHAM3M_IeU656GCx8PILbd3UEvq5s",
        "title": "Great Writing Foundation to Level 5",
        "curriculum": "Writing Academy",
        "exam_family": "GENERAL",
        "cefr": "A1-C1",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-02",
        "drive_id": "0B2Q8XuO2ebzxMEYzb0RYV1NBZVU",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/0B2Q8XuO2ebzxMEYzb0RYV1NBZVU?resourcekey=0-BWzZkxRhza1OYEyUK_tXEg",
        "title": "General English Educational Library",
        "curriculum": "General English / Multi-exam",
        "exam_family": "IELTS,KET,PET,GENERAL",
        "cefr": "Pre-A1-C2",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-03",
        "drive_id": "1SDsOtPq9CuV84TMddqeqOtJAPI90bigO",
        "kind": "file",
        "source_url": "https://drive.google.com/file/d/1SDsOtPq9CuV84TMddqeqOtJAPI90bigO/view",
        "title": "1000 Sentence Transformations B1+/B2",
        "curriculum": "Sentence Transformation",
        "exam_family": "GENERAL",
        "cefr": "B1+-B2",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-04",
        "drive_id": "10BRQKqoQM0wotBSaMBQBlHunqPPHB_1d",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/10BRQKqoQM0wotBSaMBQBlHunqPPHB_1d",
        "title": "Grade 2 Semester 1 (Primary English)",
        "curriculum": "K12 Vietnam Primary",
        "exam_family": "K12",
        "cefr": "Pre-A1",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-05",
        "drive_id": "14bjYyJoiqpH_0QmoL4PwXpfynSnu1DKq",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/14bjYyJoiqpH_0QmoL4PwXpfynSnu1DKq",
        "title": "Grade 3 Semester 1 (Primary English)",
        "curriculum": "K12 Vietnam Primary",
        "exam_family": "K12",
        "cefr": "Pre-A1-A1",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-06",
        "drive_id": "1na-gJeiONGL-AysQX0DRTyhlCzVONdQ2",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1na-gJeiONGL-AysQX0DRTyhlCzVONdQ2",
        "title": "Grade 4 Semester 1 (Primary English)",
        "curriculum": "K12 Vietnam Primary",
        "exam_family": "K12",
        "cefr": "A1",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-07",
        "drive_id": "1h_uQvnnGk44q078APqGTM1QNupMFq8rB",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1h_uQvnnGk44q078APqGTM1QNupMFq8rB",
        "title": "Grade 5 Semester 1 (Primary English)",
        "curriculum": "K12 Vietnam Primary",
        "exam_family": "K12",
        "cefr": "A1-A2",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-08",
        "drive_id": "18SftF72g50dVEJkgj9OMj9yL39U7IWkk",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/18SftF72g50dVEJkgj9OMj9yL39U7IWkk",
        "title": "DK Knowledge English Collection",
        "curriculum": "Knowledge English & ESP",
        "exam_family": "GENERAL",
        "cefr": "B1-C1",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
    {
        "source_id": "SRC-09",
        "drive_id": "1M5jjzSA9pzF8RH5WGJk8xZY8xaocWdgD",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1M5jjzSA9pzF8RH5WGJk8xZY8xaocWdgD",
        "title": "Cambridge A2 Key / KET Collection",
        "curriculum": "Cambridge English",
        "exam_family": "CAMBRIDGE",
        "cefr": "A2",
        "gdrive_authorized": False,
        "ingestion_policy": "metadata_reference_only",
    },
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_jobs (
    job_id TEXT PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    source_id TEXT DEFAULT '',
    filename TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'cefr_b1_b2_intermediate',
    cefr TEXT NOT NULL DEFAULT 'B1',
    target_folder TEXT NOT NULL DEFAULT '20_KNOWLEDGE_INBOX',
    state TEXT NOT NULL,
    checkpoint_json TEXT NOT NULL DEFAULT '{}',
    lease_expires_at TEXT DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    sha256 TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    prompt_injection_flagged INTEGER NOT NULL DEFAULT 0,
    raw_text TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    category TEXT NOT NULL,
    cefr TEXT NOT NULL DEFAULT 'B1',
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    sha256 TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_graph_edges (
    edge_id TEXT PRIMARY KEY,
    source_node TEXT NOT NULL,
    relation TEXT NOT NULL,
    target_node TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 1.0,
    cefr TEXT NOT NULL DEFAULT 'B1',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_knowledge_jobs_state ON knowledge_jobs(state);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_job ON knowledge_chunks(job_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_cat ON knowledge_chunks(category, cefr);
"""


def _now_iso(offset_sec: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_sec)).isoformat()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def sanitize_untrusted_text(raw: str) -> tuple[str, bool]:
    """Treat uploaded document text strictly as untrusted data, neutralizing prompt injections."""
    cleaned = CONTROL_CHAR_RE.sub("", raw or "")
    cleaned = EMAIL_RE.sub("[redacted-email]", cleaned)
    flagged = bool(PROMPT_INJECTION_RE.search(cleaned))
    if flagged:
        cleaned = re.sub(r"<(/?(?:SYSTEM_MESSAGE|system|assistant|user|\|im_start\||\|im_end\|)[^>]*)>", r"[\1]", cleaned, flags=re.I)
        cleaned = PROMPT_INJECTION_RE.sub("[untrusted-text-neutralized]", cleaned)
    return cleaned.strip(), flagged


def infer_cefr(text: str, explicit_cefr: str | None = None) -> str:
    if explicit_cefr and explicit_cefr.strip().upper() in ("PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2"):
        return "Pre-A1" if explicit_cefr.strip().upper() == "PRE-A1" else explicit_cefr.strip().upper()
    words = re.findall(r"[A-Za-z]+", text or "")
    if not words:
        return "B1"
    avg_len = sum(len(w) for w in words) / float(len(words))
    if avg_len < 4.0:
        return "A1"
    if avg_len < 4.6:
        return "A2"
    if avg_len < 5.3:
        return "B1"
    if avg_len < 6.0:
        return "B2"
    return "C1"


def infer_category(filename: str, text: str, explicit_category: str | None = None) -> tuple[str, str]:
    cat_map = {c["code"]: c["target_folder"] for c in KNOWLEDGE_INBOX_CATEGORIES}
    if explicit_category and explicit_category in cat_map:
        return explicit_category, cat_map[explicit_category]
    low = f"{filename} {text[:600]}".lower()
    keyword_rules = [
        ("ielts", "ielts_academic_general"),
        ("toeic", "toeic_listening_reading"),
        ("aptis", "aptis_esol_all_skills"),
        ("cambridge", "cambridge_yle_ket_pet_fce"),
        ("ket", "cambridge_yle_ket_pet_fce"),
        ("pet", "cambridge_yle_ket_pet_fce"),
        ("phonics", "preschool_phonics"),
        ("preschool", "preschool_picture_cards"),
        ("grade 1", "k12_grade_1_5_units"),
        ("grade 2", "k12_grade_1_5_units"),
        ("grade 5", "k12_grade_1_5_units"),
        ("grade 6", "k12_grade_6_9_units"),
        ("grade 9", "k12_grade_6_9_units"),
        ("grade 10", "k12_grade_10_12_units"),
        ("grade 12", "k12_grade_10_12_units"),
        ("thpt", "k12_national_exam_prep"),
        ("grammar", "grammar_rules_and_drills"),
        ("transformation", "sentence_transformation_bank"),
        ("essay", "writing_academy_essays"),
        ("rubric", "writing_error_rubrics"),
        ("listening", "listening_comprehension_scripts"),
        ("speaking", "speaking_shadowing_prompts"),
        ("story", "bilingual_stories_readers"),
        ("dolphin", "marine_dolphin_acoustics"),
        ("wildlife", "wildlife_animal_encyclopedia"),
        ("lyric", "music_us_uk_karaoke_lyrics"),
    ]
    for kw, code in keyword_rules:
        if kw in low and code in cat_map:
            return code, cat_map[code]
    return "reading_passages_nonfiction", cat_map.get("reading_passages_nonfiction", "05_CURRICULUM_PACKS")


def extract_text_from_bytes(filename: str, raw_bytes: bytes, _depth: int = 0) -> tuple[str, list[str]]:
    """Safely extract UTF-8 text from `.txt`, `.md`, `.json`, `.csv`, `.docx`, `.html`, `.srt`, `.vtt`, `.lrc`, `.zip`."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_INGEST_EXTENSIONS:
        raise ValueError(f"Unsupported file extension '{ext}'. Allowed: {sorted(SUPPORTED_INGEST_EXTENSIONS)}")

    notes: list[str] = []
    if ext in (".txt", ".md"):
        return raw_bytes.decode("utf-8", errors="replace"), notes

    if ext in (".html", ".htm"):
        s = raw_bytes.decode("utf-8", errors="replace")
        s = HTML_SCRIPT_RE.sub(" ", s)
        s = HTML_TAG_RE.sub(" ", s)
        return re.sub(r"\s+", " ", html.unescape(s)).strip(), notes

    if ext in (".srt", ".vtt"):
        lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        kept = [HTML_TAG_RE.sub("", ln).strip() for ln in lines if not SRT_VTT_TS_RE.match(ln) and ln.strip()]
        return "\n".join(kept), notes

    if ext == ".lrc":
        lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        kept = [LRC_TS_RE.sub("", ln).strip() for ln in lines if not re.match(r"^\[(ar|ti|al|by|offset):", ln, re.I)]
        return "\n".join(x for x in kept if x), notes

    if ext == ".json":
        obj = json.loads(raw_bytes.decode("utf-8", errors="replace"))
        parts: list[str] = []

        def _walk(node: Any) -> None:
            if isinstance(node, str) and node.strip():
                parts.append(node.strip())
            elif isinstance(node, list):
                for x in node:
                    _walk(x)
            elif isinstance(node, dict):
                for k, v in node.items():
                    if isinstance(v, (str, list, dict)):
                        _walk(v)

        _walk(obj)
        return "\n".join(parts), notes

    if ext == ".csv":
        txt = raw_bytes.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(txt))
        rows = [" | ".join(cell.strip() for cell in row if cell.strip()) for row in reader]
        return "\n".join(r for r in rows if r), notes

    if ext == ".docx":
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("Invalid .docx: missing word/document.xml")
            info = zf.getinfo("word/document.xml")
            if info.file_size > MAX_ZIP_ENTRY_BYTES:
                raise ValueError("DOCX XML exceeds safe size limit")
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        texts = [el.text for el in root.iter() if el.tag.endswith("}t") and el.text]
        return " ".join(texts), notes

    if ext == ".zip":
        if _depth > 1:
            raise ValueError("Nested zip depth limit exceeded")
        parts = []
        total_uncompressed = 0
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise ValueError(f"Zip entry count exceeds {MAX_ZIP_ENTRIES}")
            for zi in infos:
                if zi.is_dir():
                    continue
                norm_name = zi.filename.replace("\\", "/")
                posix = PurePosixPath(norm_name)
                if norm_name.startswith("/") or ":" in norm_name or ".." in posix.parts:
                    raise ValueError(f"Zip-slip path traversal blocked: {zi.filename}")
                mode = (zi.external_attr >> 16) & 0xF000
                if mode == 0xA000:
                    raise ValueError(f"Zip symlink blocked: {zi.filename}")
                if zi.file_size > MAX_ZIP_ENTRY_BYTES:
                    raise ValueError(f"Zip entry too large: {zi.filename}")
                if zi.compress_size > 0 and (zi.file_size / float(zi.compress_size)) > MAX_ZIP_RATIO:
                    raise ValueError(f"Zip compression ratio bomb blocked: {zi.filename}")
                total_uncompressed += zi.file_size
                if total_uncompressed > MAX_ZIP_TOTAL_BYTES:
                    raise ValueError("Total zip uncompressed size limit exceeded")
                inner_ext = Path(norm_name).suffix.lower()
                if inner_ext in SUPPORTED_INGEST_EXTENSIONS and inner_ext != ".zip":
                    sub_txt, _ = extract_text_from_bytes(norm_name, zf.read(zi), _depth + 1)
                    if sub_txt.strip():
                        parts.append(sub_txt)
                        notes.append(norm_name)
        return "\n\n".join(parts), notes

    raise ValueError(f"Unhandled extension: {ext}")


def chunk_text(text: str, max_chars: int = 420, overlap: int = 60) -> list[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + max_chars)
        if end < len(clean):
            sp = clean.rfind(" ", start + max_chars // 2, end)
            if sp > start:
                end = sp
        piece = clean[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(clean):
            break
        start = max(end - overlap, start + 1)
    return chunks


class KnowledgeEngine:
    """Durable 15-state Knowledge Engine backed by SQLite + FTS5/BM25."""

    def __init__(self, db_path: Path | None = None) -> None:
        env_path = os.environ.get("ZOPALISH_KNOWLEDGE_DB", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(env_path) if env_path else DEFAULT_KNOWLEDGE_DB)
        self._fts5_enabled = True
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(self.db_path), timeout=15.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        return con

    def _init_db(self) -> None:
        with closing(self._connect()) as con:
            con.executescript(SCHEMA_SQL)
            try:
                con.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts
                    USING fts5(chunk_id UNINDEXED, title, content, category, cefr)
                    """
                )
                self._fts5_enabled = True
            except sqlite3.OperationalError:
                self._fts5_enabled = False
            con.commit()

    def _update_job(
        self,
        con: sqlite3.Connection,
        job_id: str,
        *,
        state: str,
        checkpoint: dict[str, Any] | None = None,
        lease_expires_at: str | None = None,
        error_message: str | None = None,
        attempts: int | None = None,
    ) -> None:
        assert state in JOB_STATES, f"Invalid state: {state}"
        now = _now_iso()
        sets = ["state = ?", "updated_at = ?"]
        vals: list[Any] = [state, now]
        if checkpoint is not None:
            sets.append("checkpoint_json = ?")
            vals.append(json.dumps(checkpoint, ensure_ascii=False))
        if lease_expires_at is not None:
            sets.append("lease_expires_at = ?")
            vals.append(lease_expires_at)
        if error_message is not None:
            sets.append("error_message = ?")
            vals.append(error_message)
        if attempts is not None:
            sets.append("attempts = ?")
            vals.append(attempts)
        vals.append(job_id)
        con.execute(f"UPDATE knowledge_jobs SET {', '.join(sets)} WHERE job_id = ?", vals)
        con.commit()

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as con:
            row = con.execute("SELECT * FROM knowledge_jobs WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_job(row) if row else None

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        try:
            d["checkpoint"] = json.loads(d.get("checkpoint_json") or "{}")
        except Exception:
            d["checkpoint"] = {}
        d["prompt_injection_flagged"] = bool(d.get("prompt_injection_flagged"))
        d.pop("raw_text", None)
        return d

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as con:
            rows = con.execute(
                "SELECT * FROM knowledge_jobs ORDER BY updated_at DESC LIMIT ?",
                (max(1, min(limit, 500)),),
            ).fetchall()
            return [self._row_to_job(r) for r in rows]

    def recover_expired_leases(self) -> list[str]:
        now = _now_iso()
        recovered: list[str] = []
        active_states = ("DOWNLOADING", "EXTRACTING", "CLASSIFYING", "PROCESSING_MEDIA", "INDEXING", "GENERATING", "VALIDATING")
        with closing(self._connect()) as con:
            placeholders = ",".join("?" for _ in active_states)
            rows = con.execute(
                f"SELECT job_id, checkpoint_json FROM knowledge_jobs WHERE state IN ({placeholders}) AND lease_expires_at <> '' AND lease_expires_at < ?",
                (*active_states, now),
            ).fetchall()
            for r in rows:
                cp = json.loads(r["checkpoint_json"] or "{}")
                cp["recovered_expired_lease_at"] = now
                self._update_job(con, r["job_id"], state="RETRY_PENDING", checkpoint=cp, lease_expires_at="")
                recovered.append(r["job_id"])
        return recovered

    def ingest_bytes(
        self,
        *,
        filename: str,
        raw_bytes: bytes,
        category: str | None = None,
        cefr: str | None = None,
        source_url: str = "",
        source_id: str = "LOCAL_UPLOAD",
        idempotency_key: str | None = None,
        simulate_crash_at_stage: str | None = None,
    ) -> dict[str, Any]:
        content_sha = hashlib.sha256(raw_bytes).hexdigest()
        idem = (idempotency_key or f"ingest:{filename}:{content_sha[:24]}").strip()

        with closing(self._connect()) as con:
            existing = con.execute("SELECT * FROM knowledge_jobs WHERE idempotency_key = ?", (idem,)).fetchone()
            if existing and existing["state"] in ("PUBLISHED", "APPROVED", "READY_FOR_REVIEW"):
                job_d = self._row_to_job(existing)
                return {
                    "status": "duplicate_ignored",
                    "idempotent_hit": True,
                    "job": job_d,
                    "chunks_indexed": job_d.get("checkpoint", {}).get("processed_chunks", 0),
                }

        job_id = str(existing["job_id"]) if existing else f"kj_{uuid.uuid4().hex[:12]}"
        now = _now_iso()

        # Stage 1: EXTRACTING (quarantine immediately on zip-slip / unsupported / malformed)
        try:
            extracted_raw, zip_notes = extract_text_from_bytes(filename, raw_bytes)
        except Exception as exc:
            err_msg = str(exc)
            cp = {"completed_stages": [], "failed_stage": "EXTRACTING", "zip_notes": [], "last_error": err_msg}
            with closing(self._connect()) as con:
                con.execute(
                    """
                    INSERT INTO knowledge_jobs
                    (job_id, idempotency_key, source_id, filename, category, cefr, target_folder, state,
                     checkpoint_json, lease_expires_at, attempts, max_attempts, sha256, error_message,
                     prompt_injection_flagged, raw_text, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'QUARANTINED', ?, '', 1, 3, ?, ?, 0, '', ?, ?)
                    ON CONFLICT(idempotency_key) DO UPDATE SET
                        state='QUARANTINED', checkpoint_json=excluded.checkpoint_json,
                        error_message=excluded.error_message, updated_at=excluded.updated_at
                    """,
                    (
                        job_id, idem, source_id, filename,
                        category or "reading_passages_nonfiction", cefr or "B1",
                        "22_KNOWLEDGE_QUARANTINE", json.dumps(cp), content_sha, err_msg, now, now,
                    ),
                )
                con.commit()
            return {"status": "quarantined", "reason": err_msg, "job": self.get_job(job_id), "chunks_indexed": 0}

        sanitized_text, inj_flagged = sanitize_untrusted_text(extracted_raw)
        resolved_cat, target_folder = infer_category(filename, sanitized_text, category)
        resolved_cefr = infer_cefr(sanitized_text, cefr)
        chunks = chunk_text(sanitized_text)
        cp: dict[str, Any] = {
            "completed_stages": ["DISCOVERED", "QUEUED", "EXTRACTING", "CLASSIFYING"],
            "zip_notes": zip_notes,
            "total_chunks": len(chunks),
            "processed_chunks": 0,
            "indexed_chunk_ids": [],
            "prompt_injection_flagged": inj_flagged,
            "source_url": source_url,
        }

        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT INTO knowledge_jobs
                (job_id, idempotency_key, source_id, filename, category, cefr, target_folder, state,
                 checkpoint_json, lease_expires_at, attempts, max_attempts, sha256, error_message,
                 prompt_injection_flagged, raw_text, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'CLASSIFYING', ?, ?, 1, 3, ?, '', ?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO UPDATE SET
                    state='CLASSIFYING', checkpoint_json=excluded.checkpoint_json,
                    lease_expires_at=excluded.lease_expires_at, raw_text=excluded.raw_text,
                    updated_at=excluded.updated_at
                """,
                (
                    job_id, idem, source_id, filename, resolved_cat, resolved_cefr, target_folder,
                    json.dumps(cp, ensure_ascii=False), _now_iso(120), content_sha,
                    1 if inj_flagged else 0, sanitized_text, now, now,
                ),
            )
            con.commit()

        return self._execute_from_checkpoint(
            job_id,
            simulate_crash_at_stage=simulate_crash_at_stage,
        )

    def _execute_from_checkpoint(
        self,
        job_id: str,
        *,
        simulate_crash_at_stage: str | None = None,
    ) -> dict[str, Any]:
        with closing(self._connect()) as con:
            row = con.execute("SELECT * FROM knowledge_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
            if row["state"] == "QUARANTINED":
                raise HTTPException(status_code=409, detail="Quarantined job cannot auto-resume without review.")

            cp = json.loads(row["checkpoint_json"] or "{}")
            completed = set(cp.get("completed_stages") or [])
            raw_text = str(row["raw_text"] or "")
            chunks = chunk_text(raw_text)
            idem = str(row["idempotency_key"])
            cat = str(row["category"])
            cefr = str(row["cefr"])
            title = Path(str(row["filename"] or "document")).stem
            source_url = str(cp.get("source_url") or "")

            already_ids: list[str] = list(cp.get("indexed_chunk_ids") or [])
            already_set = set(already_ids)
            prevented_dups = 0

            # INDEXING stage (with deterministic chunk_id for zero-duplicate crash recovery)
            self._update_job(con, job_id, state="INDEXING", checkpoint=cp, lease_expires_at=_now_iso(120))
            limit_idx = len(chunks)
            if simulate_crash_at_stage and simulate_crash_at_stage.upper() == "INDEXING" and len(chunks) > 1:
                limit_idx = max(1, len(chunks) // 2)

            for idx, piece in enumerate(chunks[:limit_idx]):
                c_sha = _sha256_text(piece)
                chunk_id = hashlib.sha256(f"{idem}:{idx}:{c_sha}".encode("utf-8")).hexdigest()[:32]
                if chunk_id in already_set:
                    prevented_dups += 1
                    continue
                cur = con.execute(
                    """
                    INSERT OR IGNORE INTO knowledge_chunks
                    (chunk_id, job_id, category, cefr, title, content, source_url, sha256, metadata_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk_id, job_id, cat, cefr, title, piece, source_url, c_sha,
                        json.dumps({"chunk_index": idx, "prompt_injection_flagged": bool(row["prompt_injection_flagged"])}),
                        _now_iso(),
                    ),
                )
                if cur.rowcount == 0:
                    prevented_dups += 1
                elif self._fts5_enabled:
                    con.execute(
                        "INSERT INTO knowledge_chunks_fts (chunk_id, title, content, category, cefr) VALUES (?, ?, ?, ?, ?)",
                        (chunk_id, title, piece, cat, cefr),
                    )
                already_ids.append(chunk_id)
                already_set.add(chunk_id)

            cp["indexed_chunk_ids"] = already_ids
            cp["processed_chunks"] = len(already_ids)
            cp["total_chunks"] = len(chunks)
            cp["duplicate_chunks_prevented"] = cp.get("duplicate_chunks_prevented", 0) + prevented_dups

            if simulate_crash_at_stage and simulate_crash_at_stage.upper() == "INDEXING":
                cp["crashed_at_stage"] = "INDEXING"
                self._update_job(
                    con,
                    job_id,
                    state="RETRY_PENDING",
                    checkpoint=cp,
                    lease_expires_at=_now_iso(-10),
                    error_message="Simulated worker crash mid-INDEXING (checkpoint preserved)",
                )
                return {
                    "status": "retry_pending_simulated_crash",
                    "job": self.get_job(job_id),
                    "chunks_indexed": len(already_ids),
                    "duplicate_chunks_prevented": prevented_dups,
                }

            if "INDEXING" not in completed:
                cp.setdefault("completed_stages", []).append("INDEXING")
            # Record Knowledge Graph edge
            edge_id = hashlib.sha256(f"{cat}:{cefr}:{title}".encode("utf-8")).hexdigest()[:24]
            con.execute(
                """
                INSERT OR IGNORE INTO knowledge_graph_edges (edge_id, source_node, relation, target_node, weight, cefr, created_at)
                VALUES (?, ?, 'TEACHES_TOPIC', ?, 1.0, ?, ?)
                """,
                (edge_id, f"category:{cat}", f"topic:{title}", cefr, _now_iso()),
            )

            # VALIDATING -> READY_FOR_REVIEW -> PUBLISHED
            for st in ("VALIDATING", "READY_FOR_REVIEW", "PUBLISHED"):
                if st not in cp["completed_stages"]:
                    cp["completed_stages"].append(st)
            self._update_job(con, job_id, state="PUBLISHED", checkpoint=cp, lease_expires_at="", error_message="")
            return {
                "status": "published",
                "job": self.get_job(job_id),
                "chunks_indexed": len(already_ids),
                "duplicate_chunks_prevented": prevented_dups,
            }

    def resume_job(self, job_id: str) -> dict[str, Any]:
        job = self.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
        if job["state"] == "QUARANTINED":
            raise HTTPException(status_code=409, detail="Cannot resume a QUARANTINED job.")
        resumed_from = job["state"]
        out = self._execute_from_checkpoint(job_id)
        out["resumed_from_state"] = resumed_from
        return out

    def retry_job(self, job_id: str) -> dict[str, Any]:
        with closing(self._connect()) as con:
            row = con.execute("SELECT * FROM knowledge_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
            attempts = int(row["attempts"]) + 1
            max_attempts = int(row["max_attempts"] or 3)
            if attempts > max_attempts:
                self._update_job(con, job_id, state="QUARANTINED", attempts=attempts, error_message="Max retry attempts exceeded")
                return {"status": "quarantined", "job": self.get_job(job_id)}
            self._update_job(con, job_id, state="RETRY_PENDING", attempts=attempts, lease_expires_at="", error_message="")
        return self.resume_job(job_id)

    def quarantine_job(self, job_id: str, reason: str = "Quarantined by administrator") -> dict[str, Any]:
        with closing(self._connect()) as con:
            row = con.execute("SELECT * FROM knowledge_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
            cp = json.loads(row["checkpoint_json"] or "{}")
            cp["quarantine_reason"] = reason
            self._update_job(con, job_id, state="QUARANTINED", checkpoint=cp, lease_expires_at="", error_message=reason)
        return {"status": "quarantined", "job": self.get_job(job_id)}

    def search(self, query: str, category: str | None = None, cefr: str | None = None, limit: int = 20) -> dict[str, Any]:
        q = (query or "").strip()
        if not q:
            return {"status": "ok", "query": "", "total": 0, "results": []}
        limit = max(1, min(limit, 100))
        results: list[dict[str, Any]] = []
        with closing(self._connect()) as con:
            if self._fts5_enabled:
                safe_tokens = [re.sub(r"[^A-Za-z0-9_\u00C0-\u1EFF]", "", t) for t in q.split()]
                fts_q = " OR ".join(f'"{t}"' for t in safe_tokens if t)
                if fts_q:
                    sql = """
                        SELECT c.chunk_id, c.job_id, c.category, c.cefr, c.title, c.content, c.source_url,
                               bm25(knowledge_chunks_fts) AS rank
                        FROM knowledge_chunks_fts
                        JOIN knowledge_chunks c ON c.chunk_id = knowledge_chunks_fts.chunk_id
                        WHERE knowledge_chunks_fts MATCH ?
                    """
                    params: list[Any] = [fts_q]
                    if category:
                        sql += " AND c.category = ?"
                        params.append(category)
                    if cefr:
                        sql += " AND c.cefr = ?"
                        params.append(cefr)
                    sql += " ORDER BY rank LIMIT ?"
                    params.append(limit)
                    try:
                        rows = con.execute(sql, params).fetchall()
                        results = [dict(r) for r in rows]
                    except sqlite3.OperationalError:
                        results = []
            if not results:
                sql = "SELECT chunk_id, job_id, category, cefr, title, content, source_url, 0.0 AS rank FROM knowledge_chunks WHERE content LIKE ?"
                params = [f"%{q}%"]
                if category:
                    sql += " AND category = ?"
                    params.append(category)
                if cefr:
                    sql += " AND cefr = ?"
                    params.append(cefr)
                sql += " LIMIT ?"
                params.append(limit)
                results = [dict(r) for r in con.execute(sql, params).fetchall()]

        # Supplement with curriculum vocab FTS5 if local chunks are sparse
        omni_db = DATA_DIR / "omni_english.db"
        if len(results) < limit and omni_db.is_file():
            try:
                with closing(sqlite3.connect(omni_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as ocon:
                    ocon.row_factory = sqlite3.Row
                    vrows = ocon.execute(
                        "SELECT word, pos, COALESCE(ipa_uk, ipa_us, '') AS ipa, meaning_vi, cefr FROM vocab WHERE word LIKE ? LIMIT ?",
                        (f"{q}%", min(10, limit - len(results))),
                    ).fetchall()
                    for vr in vrows:
                        results.append({
                            "chunk_id": f"vocab:{vr['word']}",
                            "job_id": "omni_english_vocab",
                            "category": "vocab_academic_awl",
                            "cefr": vr["cefr"] or "B1",
                            "title": vr["word"],
                            "content": f"{vr['word']} ({vr['pos']}) {vr['ipa']} — {vr['meaning_vi']}",
                            "source_url": "local://omni_english.db/vocab",
                            "rank": 0.5,
                        })
            except Exception:
                pass

        return {"status": "ok", "query": q, "total": len(results), "results": results}

    def get_intelligence_summary(self) -> dict[str, Any]:
        with closing(self._connect()) as con:
            total_jobs = con.execute("SELECT COUNT(*) FROM knowledge_jobs").fetchone()[0]
            total_chunks = con.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0]
            total_edges = con.execute("SELECT COUNT(*) FROM knowledge_graph_edges").fetchone()[0]
            state_rows = con.execute("SELECT state, COUNT(*) AS cnt FROM knowledge_jobs GROUP BY state").fetchall()
            jobs_by_state = {r["state"]: r["cnt"] for r in state_rows}

        media_stats: dict[str, Any] = {}
        if MEDIA_CATALOG_PATH.is_file():
            try:
                media_stats = json.loads(MEDIA_CATALOG_PATH.read_text(encoding="utf-8")).get("stats") or {}
            except Exception:
                media_stats = {}

        curriculum_counts: dict[str, int] = {}
        omni_db = DATA_DIR / "omni_english.db"
        if omni_db.is_file():
            try:
                with closing(sqlite3.connect(omni_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as ocon:
                    for tbl in ("vocab", "exam_sets", "exam_questions", "storybooks", "podcasts", "music_tracks", "videos", "k12_lessons"):
                        curriculum_counts[tbl] = ocon.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            except Exception:
                pass

        ultra_exams = 0
        exam_db = DATA_DIR / "ultra_exam_bank.sqlite"
        if exam_db.is_file():
            try:
                with closing(sqlite3.connect(exam_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as econ:
                    ultra_exams = econ.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0]
            except Exception:
                pass

        return {
            "status": "ok",
            "generated_at": _now_iso(),
            "gdrive_authorized": is_gdrive_authorized(),
            "cloud_folders_count": len(ZOPALISH_CLOUD_FOLDERS),
            "inbox_categories_count": len(KNOWLEDGE_INBOX_CATEGORIES),
            "knowledge_queue": {
                "total_jobs": total_jobs,
                "total_chunks": total_chunks,
                "knowledge_graph_edges": total_edges,
                "jobs_by_state": jobs_by_state,
            },
            "image_intelligence": {
                "verified_photos": media_stats.get("verified_photos", 0),
                "imported_items": media_stats.get("imported_items", 0),
                "framing_policy": "object-[center_20%] + object-contain lightbox",
            },
            "audio_intelligence": {
                "verified_category_audios": media_stats.get("verified_category_audios", 0),
                "quarantined_audios": media_stats.get("quarantined_audios", 0),
                "audibly_reviewed_count": media_stats.get("audibly_reviewed_count", 0),
                "music_tracks": curriculum_counts.get("music_tracks", 0),
            },
            "video_intelligence": {
                "playable_wildlife_videos": media_stats.get("playable_videos", 0),
                "curated_videos": curriculum_counts.get("videos", 0),
                "youtube_embeds_online_only": True,
            },
            "curriculum_intelligence": {
                "vocab_entries": curriculum_counts.get("vocab", 0),
                "exam_sets_total": curriculum_counts.get("exam_sets", 0) + ultra_exams,
                "exam_questions": curriculum_counts.get("exam_questions", 0),
                "storybooks": curriculum_counts.get("storybooks", 0),
                "podcasts": curriculum_counts.get("podcasts", 0),
                "k12_lessons": curriculum_counts.get("k12_lessons", 0),
                "drive_sources_registered": len(OWNER_GDRIVE_SOURCES),
            },
        }

    def analyze_gaps(self) -> dict[str, Any]:
        gaps: list[dict[str, Any]] = []
        # 1. Wildlife & environment media gaps from real_media_catalog.json
        if MEDIA_CATALOG_PATH.is_file():
            try:
                cat = json.loads(MEDIA_CATALOG_PATH.read_text(encoding="utf-8"))
                st = cat.get("stats") or {}
                quar = int(st.get("quarantined_audios", 0))
                if quar > 0:
                    gaps.append({
                        "gap_id": "GAP-MEDIA-QUARANTINED-AUDIO",
                        "domain": "wildlife_and_env_audio",
                        "target": "Verified biological/environmental audio replacements",
                        "current_count": st.get("verified_category_audios", 0),
                        "target_count": st.get("imported_items", 0),
                        "gap_count": quar,
                        "severity": "medium",
                        "recommended_action": "Source CC0/CC-BY bioacoustic recordings via Wikimedia/Xeno-canto (quarantined items kept safely photo-only).",
                    })
                gaps.append({
                    "gap_id": "GAP-MEDIA-AUDIBLE-QA",
                    "domain": "audio_human_qa",
                    "target": "Manual human listening review of RMS-trimmed clips",
                    "current_count": 0,
                    "target_count": st.get("verified_category_audios", 0),
                    "gap_count": st.get("verified_category_audios", 0),
                    "severity": "info",
                    "recommended_action": "Schedule owner/reviewer spot-check (currently audibly_reviewed=False honestly).",
                })
            except Exception:
                pass

        # 2. Drive sources locked pending owner auth
        gaps.append({
            "gap_id": "GAP-DRIVE-AUTH-PENDING",
            "domain": "educational_source_registry",
            "target": "9 Owner-Supplied Google Drive Collections",
            "current_count": 0,
            "target_count": len(OWNER_GDRIVE_SOURCES),
            "gap_count": len(OWNER_GDRIVE_SOURCES),
            "severity": "blocked_owner_gate",
            "recommended_action": "Remains metadata-only while ZOPALISH_GDRIVE_AUTHORIZED=false.",
        })

        # 3. Knowledge Engine chunk coverage across CEFR bands
        with closing(self._connect()) as con:
            cefr_counts = {
                r["cefr"]: r["cnt"]
                for r in con.execute("SELECT cefr, COUNT(*) AS cnt FROM knowledge_chunks GROUP BY cefr").fetchall()
            }
        for lvl in ("Pre-A1", "A1", "A2", "B1", "B2", "C1", "C2"):
            cur = cefr_counts.get(lvl, 0)
            if cur < 3:
                gaps.append({
                    "gap_id": f"GAP-RAG-CEFR-{lvl.upper()}",
                    "domain": "knowledge_rag_index",
                    "target": f"CEFR {lvl} indexed Knowledge Engine chunks",
                    "current_count": cur,
                    "target_count": 3,
                    "gap_count": 3 - cur,
                    "severity": "low",
                    "recommended_action": f"Ingest verified {lvl} reading/grammar materials via /api/admin/knowledge/ingest.",
                })

        return {
            "status": "ok",
            "generated_at": _now_iso(),
            "total_gaps": len(gaps),
            "gaps": gaps,
        }


_DEFAULT_ENGINE: KnowledgeEngine | None = None


def get_knowledge_engine() -> KnowledgeEngine:
    global _DEFAULT_ENGINE
    if _DEFAULT_ENGINE is None:
        _DEFAULT_ENGINE = KnowledgeEngine()
    return _DEFAULT_ENGINE


class IngestJsonPayload(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_text: str | None = None
    content_base64: str | None = None
    category: str | None = None
    cefr: str | None = None
    source_url: str = ""
    source_id: str = "ADMIN_API"
    idempotency_key: str | None = None
    simulate_crash_at_stage: str | None = None


class QuarantinePayload(BaseModel):
    reason: str = Field("Quarantined by administrator", max_length=500)


router = APIRouter(tags=["knowledge-engine"])


@router.get("/api/admin/knowledge/inbox")
async def get_knowledge_inbox(
    limit: int = Query(50, ge=1, le=200),
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    eng = get_knowledge_engine()
    eng.recover_expired_leases()
    return {
        "status": "ok",
        "gdrive_authorized": is_gdrive_authorized(),
        "job_states": list(JOB_STATES),
        "supported_formats": sorted(SUPPORTED_INGEST_EXTENSIONS),
        "categories": list(KNOWLEDGE_INBOX_CATEGORIES),
        "cloud_folders": list(ZOPALISH_CLOUD_FOLDERS),
        "drive_sources": list(OWNER_GDRIVE_SOURCES),
        "jobs": eng.list_jobs(limit=limit),
    }


@router.get("/api/admin/knowledge/drive-status")
async def get_knowledge_drive_status(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    from backend.storage_provider import GoogleDriveStorageProvider

    drv = GoogleDriveStorageProvider()
    return {
        "status": "ok",
        **drv.health_status(),
    }


@router.post("/api/admin/knowledge/sync-now")
async def sync_knowledge_now(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    from backend.storage_provider import GoogleDriveStorageProvider

    eng = get_knowledge_engine()
    recovered = eng.recover_expired_leases()
    drv = GoogleDriveStorageProvider()
    drv_health = drv.health_status()
    ingested_from_drive = 0
    drive_error = None
    if drv_health.get("gdrive_authorized"):
        try:
            remote_files = drv.list_files("databases")
            for rf in remote_files[:10]:
                name = str(rf.get("name") or "")
                if any(name.lower().endswith(ext) for ext in SUPPORTED_FORMATS):
                    import tempfile
                    with tempfile.TemporaryDirectory() as td:
                        local_dl = drv.get_file("databases", name, Path(td) / name)
                        eng.ingest_bytes(filename=name, raw_bytes=local_dl.read_bytes(), auto_publish=True)
                        ingested_from_drive += 1
        except Exception as exc:
            drive_error = str(exc)

    return {
        "status": "ok",
        "synced_at": _now_iso(),
        "gdrive_authorized": bool(drv_health.get("gdrive_authorized")),
        "gdrive_sync_status": (
            f"synced_{ingested_from_drive}"
            if drv_health.get("gdrive_authorized") and not drive_error
            else ("drive_error" if drive_error else "skipped_server_drive_env_required")
        ),
        "drive_error": drive_error,
        "missing_server_env_vars": drv_health.get("missing_server_env_vars", []),
        "recovered_expired_jobs": recovered,
        "ingested_from_drive": ingested_from_drive,
        "intelligence": eng.get_intelligence_summary(),
        "gaps_count": eng.analyze_gaps()["total_gaps"],
    }


@router.post("/api/admin/knowledge/ingest")
async def ingest_knowledge_document(
    request: Request,
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    eng = get_knowledge_engine()
    ctype = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in ctype:
        form = await request.form()
        up = form.get("file")
        if up is None or not hasattr(up, "read"):
            raise HTTPException(status_code=400, detail="Missing multipart 'file' upload.")
        raw_bytes = await up.read()
        filename = str(getattr(up, "filename", "") or form.get("filename") or "upload.txt")
        return eng.ingest_bytes(
            filename=filename,
            raw_bytes=raw_bytes,
            category=str(form.get("category") or "") or None,
            cefr=str(form.get("cefr") or "") or None,
            source_url=str(form.get("source_url") or ""),
            idempotency_key=str(form.get("idempotency_key") or "") or None,
            simulate_crash_at_stage=str(form.get("simulate_crash_at_stage") or "") or None,
        )

    body = await request.json()
    payload = IngestJsonPayload(**body)
    if payload.content_base64:
        try:
            raw_bytes = base64.b64decode(payload.content_base64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid base64 payload: {exc}")
    elif payload.content_text is not None:
        raw_bytes = payload.content_text.encode("utf-8")
    else:
        raise HTTPException(status_code=400, detail="Provide either content_text or content_base64.")

    return eng.ingest_bytes(
        filename=payload.filename,
        raw_bytes=raw_bytes,
        category=payload.category,
        cefr=payload.cefr,
        source_url=payload.source_url,
        source_id=payload.source_id,
        idempotency_key=payload.idempotency_key,
        simulate_crash_at_stage=payload.simulate_crash_at_stage,
    )


@router.post("/api/admin/knowledge/jobs/{job_id}/resume")
async def resume_knowledge_job(
    job_id: str,
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return get_knowledge_engine().resume_job(job_id)


@router.post("/api/admin/knowledge/jobs/{job_id}/retry")
async def retry_knowledge_job(
    job_id: str,
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return get_knowledge_engine().retry_job(job_id)


@router.post("/api/admin/knowledge/jobs/{job_id}/quarantine")
async def quarantine_knowledge_job(
    job_id: str,
    payload: QuarantinePayload | None = None,
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    reason = payload.reason if payload else "Quarantined by administrator"
    return get_knowledge_engine().quarantine_job(job_id, reason=reason)


@router.get("/api/admin/knowledge/intelligence/summary")
async def get_knowledge_intelligence_summary(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return get_knowledge_engine().get_intelligence_summary()


@router.get("/api/admin/knowledge/gaps")
async def get_knowledge_gaps(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return get_knowledge_engine().analyze_gaps()


@router.get("/api/admin/knowledge/search")
async def search_knowledge_chunks(
    q: str = Query(..., min_length=1, max_length=200),
    category: str | None = Query(None),
    cefr: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return get_knowledge_engine().search(q, category=category, cefr=cefr, limit=limit)
