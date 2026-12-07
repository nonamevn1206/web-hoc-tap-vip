"""
Zopalish V16 Hybrid RAG Indexer & Retrieval Engine.

Idempotently indexes verified internal educational tables from `omni_english.db`
and `ultra_curriculum.sqlite` into `data/knowledge_engine.sqlite` (`knowledge_chunks`
+ `knowledge_chunks_fts` FTS5 BM25 index), with deduplicated content hashes and
verified citation metadata.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OMNI_DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"
CURR_DB_PATH = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
KNOWLEDGE_DB_PATH = PROJECT_ROOT / "data" / "knowledge_engine.sqlite"

JOB_ID_INTERNAL = "JOB-V16-INTERNAL-RAG"
JOB_ID_ZOPACRAWL = "JOB-V24-ZOPACRAWL-OER"
_INDEX_LOCK = threading.Lock()
_SAFE_TOKEN_RE = re.compile(r"[A-Za-z0-9']+")
_VN_SAFE_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_text(raw: Any, max_len: int = 1800) -> str:
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    return s[:max_len]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ensure_knowledge_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_jobs (
            job_id TEXT PRIMARY KEY,
            idempotency_key TEXT NOT NULL UNIQUE,
            source_id TEXT DEFAULT '',
            filename TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'general_curriculum',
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
        )
        """
    )
    conn.execute(
        """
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
        )
        """
    )
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts
        USING fts5(chunk_id UNINDEXED, title, content, category, cefr)
        """
    )


def build_internal_knowledge_index(
    omni_db: Path = OMNI_DB_PATH,
    curr_db: Path = CURR_DB_PATH,
    knowledge_db: Path = KNOWLEDGE_DB_PATH,
) -> dict[str, Any]:
    """Populate `knowledge_engine.sqlite` from verified curriculum tables (idempotent)."""
    chunks: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    now = _now_iso()

    def _add(
        source_table: str,
        source_id: Any,
        category: str,
        cefr: str,
        title: str,
        content: str,
        license_label: str = "zopalish_curriculum",
    ) -> None:
        clean_title = _clean_text(title, 200)
        clean_content = _clean_text(content, 1800)
        if not clean_title or len(clean_content) < 20:
            return
        digest = _sha256(f"{source_table}|{clean_title}|{clean_content}")
        if digest in seen_hashes:
            return
        seen_hashes.add(digest)
        chunks.append(
            {
                "chunk_id": f"CHK-{digest[:16]}",
                "job_id": JOB_ID_INTERNAL,
                "category": category,
                "cefr": str(cefr or "B1").upper()[:8],
                "title": clean_title,
                "content": clean_content,
                "source_url": f"internal://{source_table}/{source_id}",
                "sha256": digest,
                "metadata_json": json.dumps(
                    {
                        "source_table": source_table,
                        "source_id": str(source_id),
                        "license": license_label,
                    },
                    ensure_ascii=False,
                ),
                "created_at": now,
            }
        )

    if omni_db.exists():
        oc = sqlite3.connect(f"file:{omni_db.resolve().as_posix()}?mode=ro", uri=True)
        oc.row_factory = sqlite3.Row
        try:
            for r in oc.execute("SELECT id, cefr, title_en, title_vi, summary_vi, formula, explanation_vi, traps_vi FROM grammar_modules").fetchall():
                _add(
                    "grammar_modules",
                    r["id"],
                    "grammar_module",
                    r["cefr"],
                    f"{r['title_en']} — {r['title_vi']}",
                    f"Formula: {r['formula']}. Summary: {r['summary_vi']}. Explanation: {r['explanation_vi']}. Traps: {r['traps_vi']}",
                )
            for r in oc.execute("SELECT id, unit_id, title_vi, formula, rules_vi, traps_vi FROM k12_grammar_lessons").fetchall():
                _add(
                    "k12_grammar_lessons",
                    r["id"],
                    "k12_grammar",
                    "B1",
                    f"K12 {r['title_vi']} ({r['unit_id']})",
                    f"Formula: {r['formula']}. Rules: {r['rules_vi']}. Common traps: {r['traps_vi']}",
                )
            for r in oc.execute("SELECT id, category, cefr, title, summary_vi, content_json FROM study_guides").fetchall():
                _add(
                    "study_guides",
                    r["id"],
                    f"study_guide_{r['category'] or 'general'}",
                    r["cefr"],
                    r["title"],
                    f"{r['summary_vi']}. Details: {r['content_json']}",
                )
            for r in oc.execute("SELECT id, symbol, type, name_vi, tongue_lip_guide_vi, spelling_patterns_json, minimal_pairs_json FROM ipa_phonemes").fetchall():
                _add(
                    "ipa_phonemes",
                    r["id"],
                    "pronunciation_ipa",
                    "A2",
                    f"IPA /{r['symbol']}/ — {r['name_vi']} ({r['type']})",
                    f"Articulation: {r['tongue_lip_guide_vi']}. Spelling patterns: {r['spelling_patterns_json']}. Minimal pairs: {r['minimal_pairs_json']}",
                )
        finally:
            oc.close()

    if curr_db.exists():
        cc = sqlite3.connect(f"file:{curr_db.resolve().as_posix()}?mode=ro", uri=True)
        cc.row_factory = sqlite3.Row
        try:
            for r in cc.execute("SELECT id, cefr, title, title_vi, formula, theory_vi, pitfall_vi FROM grammar_lessons").fetchall():
                _add(
                    "grammar_lessons",
                    r["id"],
                    "grammar_lesson",
                    r["cefr"],
                    f"{r['title']} ({r['title_vi']})",
                    f"Formula: {r['formula']}. Theory: {r['theory_vi']}. Pitfall: {r['pitfall_vi']}",
                )
            for r in cc.execute("SELECT id, level_code, title, title_vi, theory_vi, patterns_json, provenance FROM writing_academy_lessons").fetchall():
                _add(
                    "writing_academy_lessons",
                    r["id"],
                    "writing_academy",
                    "B2",
                    f"{r['level_code']}: {r['title']} — {r['title_vi']}",
                    f"Theory: {r['theory_vi']}. Patterns: {r['patterns_json']}",
                )
            for r in cc.execute("SELECT id, domain, cefr, title, title_vi, summary_vi, passage_en FROM knowledge_topics").fetchall():
                _add(
                    "knowledge_topics",
                    r["id"],
                    f"knowledge_{r['domain'] or 'esp'}",
                    r["cefr"],
                    f"{r['title']} — {r['title_vi']}",
                    f"{r['summary_vi']}. {r['passage_en']}",
                )
            for r in cc.execute("SELECT id, cefr, category, title, title_vi, summary_vi FROM v5_verified_stories").fetchall():
                _add(
                    "v5_verified_stories",
                    r["id"],
                    f"story_{r['category'] or 'reading'}",
                    r["cefr"],
                    f"{r['title']} — {r['title_vi']}",
                    f"{r['summary_vi']}",
                )
        finally:
            cc.close()

    # Curated verified US vs UK Grammar & Vocabulary Variants + IELTS/TOEIC Rubric Guide
    _add(
        "grammar_variants_guide",
        "us-uk-variants-1",
        "grammar_variant",
        "B2",
        "US vs UK English Grammar & Spelling Variants",
        (
            "British English (UK) and American English (US) both accept standard variants: "
            "got / gotten (past participle of get: UK prefers have got / had got; US uses have gotten for acquiring/becoming); "
            "collective nouns (UK accepts plural verb 'The team are ready', US prefers singular 'The team is ready'); "
            "spelling pairs such as colour/color, flavour/flavor, centre/center, analyse/analyze, programme/program, travelled/traveled; "
            "past simple vs present perfect with just/already/yet ('Did you eat yet?' in US vs 'Have you eaten yet?' in UK); "
            "prepositions ('at the weekend' UK vs 'on the weekend' US; 'different from/to' UK vs 'different from/than' US)."
        ),
        "zopalish_original_reference",
    )

    kconn = sqlite3.connect(str(knowledge_db), timeout=20.0)
    try:
        _ensure_knowledge_schema(kconn)
        with kconn:
            kconn.execute(
                """
                INSERT OR REPLACE INTO knowledge_jobs (
                    job_id, idempotency_key, source_id, filename, category, cefr,
                    target_folder, state, sha256, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PUBLISHED', ?, ?, ?)
                """,
                (
                    JOB_ID_INTERNAL,
                    "internal-rag-index-v16",
                    "INTERNAL_CURRICULUM",
                    "omni_english+ultra_curriculum",
                    "curriculum_rag",
                    "B1",
                    "20_KNOWLEDGE_INBOX",
                    _sha256(str(len(chunks))),
                    now,
                    now,
                ),
            )
            kconn.execute("DELETE FROM knowledge_chunks WHERE job_id = ?", (JOB_ID_INTERNAL,))
            kconn.execute("DELETE FROM knowledge_chunks_fts")
            for ch in chunks:
                kconn.execute(
                    """
                    INSERT OR REPLACE INTO knowledge_chunks (
                        chunk_id, job_id, category, cefr, title, content,
                        source_url, sha256, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ch["chunk_id"],
                        ch["job_id"],
                        ch["category"],
                        ch["cefr"],
                        ch["title"],
                        ch["content"],
                        ch["source_url"],
                        ch["sha256"],
                        ch["metadata_json"],
                        ch["created_at"],
                    ),
                )
            # Rebuild FTS index over all chunks in knowledge_chunks cleanly
            kconn.execute(
                """
                INSERT INTO knowledge_chunks_fts (chunk_id, title, content, category, cefr)
                SELECT chunk_id, title, content, category, cefr FROM knowledge_chunks
                """
            )
        total = int(kconn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0])
    finally:
        kconn.close()

    return {"ok": True, "indexed_internal_chunks": len(chunks), "total_chunks": total}


def ensure_knowledge_index_ready(knowledge_db: Path = KNOWLEDGE_DB_PATH) -> None:
    """Thread-safe Render safeguard: auto-build internal FTS5 RAG index if absent/empty."""
    needs_build = not knowledge_db.exists()
    if not needs_build:
        try:
            chk = sqlite3.connect(f"file:{knowledge_db.resolve().as_posix()}?mode=ro", uri=True, timeout=5.0)
            row = chk.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()
            chk.close()
            needs_build = not row or int(row[0]) == 0
        except Exception:
            needs_build = True
    if not needs_build:
        return
    with _INDEX_LOCK:
        build_internal_knowledge_index(knowledge_db=knowledge_db)


def hybrid_retrieve(
    query: str,
    cefr: str = "",
    top_k: int = 5,
    knowledge_db: Path = KNOWLEDGE_DB_PATH,
) -> list[dict[str, Any]]:
    """
    Hybrid FTS5 BM25 + lexical/CEFR scoring retrieval over verified knowledge chunks.
    Returns structured citations containing chunk_id, title, source_table, cefr, snippet, score.
    """
    ensure_knowledge_index_ready(knowledge_db)
    if not knowledge_db.exists() or not str(query or "").strip():
        return []

    raw_tokens = [
        t.lower()
        for t in _VN_SAFE_TOKEN_RE.findall(str(query))
        if len(t) >= 2 and t.lower() not in {"the", "and", "for", "with", "la", "gi", "cua", "cho", "nhu"}
    ]
    if not raw_tokens:
        raw_tokens = [t.lower() for t in _SAFE_TOKEN_RE.findall(str(query)) if len(t) >= 2]
    if not raw_tokens:
        return []

    # Build safe OR FTS query (escaping quotes, max 10 distinct keywords)
    uniq_tokens: list[str] = []
    for tok in raw_tokens:
        if tok not in uniq_tokens:
            uniq_tokens.append(tok)
        if len(uniq_tokens) >= 10:
            break
    fts_expr = " OR ".join(f'"{t}"' for t in uniq_tokens)
    target_cefr = str(cefr or "").strip().upper()

    conn = sqlite3.connect(f"file:{knowledge_db.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        has_fts = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='knowledge_chunks_fts'"
        ).fetchone()
        if not has_fts:
            return []

        rows = conn.execute(
            """
            SELECT kc.chunk_id, kc.title, kc.content, kc.category, kc.cefr, kc.source_url, kc.metadata_json,
                   bm25(knowledge_chunks_fts) AS bm25_raw
            FROM knowledge_chunks_fts f
            JOIN knowledge_chunks kc ON kc.chunk_id = f.chunk_id
            WHERE knowledge_chunks_fts MATCH ?
            ORDER BY bm25(knowledge_chunks_fts) ASC
            LIMIT ?
            """,
            (fts_expr, max(12, top_k * 4)),
        ).fetchall()

        scored: list[tuple[float, dict[str, Any]]] = []
        for r in rows:
            meta = {}
            try:
                meta = json.loads(r["metadata_json"] or "{}")
            except Exception:
                meta = {}
            haystack = f"{r['title']} {r['content']} {r['category']}".lower()
            lex_hits = sum(1 for tok in uniq_tokens if tok in haystack)
            lex_ratio = lex_hits / max(1, len(uniq_tokens))
            bm25_score = max(0.0, -float(r["bm25_raw"] or 0.0))
            cefr_boost = 0.25 if target_cefr and str(r["cefr"] or "").upper() == target_cefr else 0.0
            total_score = round(bm25_score * 0.45 + lex_ratio * 2.5 + cefr_boost, 4)

            content_str = str(r["content"] or "")
            snippet = content_str[:280] + ("..." if len(content_str) > 280 else "")
            scored.append(
                (
                    total_score,
                    {
                        "chunk_id": str(r["chunk_id"]),
                        "title": str(r["title"]),
                        "category": str(r["category"]),
                        "cefr": str(r["cefr"]),
                        "source_table": str(meta.get("source_table") or r["category"]),
                        "license": str(meta.get("license") or "zopalish_curriculum"),
                        "source_url": str(r["source_url"] or ""),
                        "snippet": snippet,
                        "score": total_score,
                    },
                )
            )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:top_k]]
    finally:
        conn.close()


def index_zopacrawl_candidates(
    items: list[dict[str, Any]],
    *,
    knowledge_db: Path = KNOWLEDGE_DB_PATH,
) -> dict[str, Any]:
    """
    Index verified `reuse_allowed` `candidate_only` ZopaCrawl items into `knowledge_engine.sqlite`.
    Strictly skips `metadata_only`, unreviewed, or empty-text items and treats content as untrusted data.
    """
    ensure_knowledge_index_ready(knowledge_db)
    now = _now_iso()
    accepted: list[dict[str, Any]] = []
    skipped = 0

    for item in items:
        if not isinstance(item, dict):
            skipped += 1
            continue
        mode = str(item.get("mode") or "metadata_only").strip().lower()
        rev = str(item.get("review_status") or "metadata_only").strip().lower()
        lic_id = str(item.get("license_id") or "").strip()
        lic_url = str(item.get("license_url") or "").strip()
        raw_text = _clean_text(item.get("text") or "", 1800)
        title = _clean_text(item.get("title") or "", 200)
        url = str(item.get("url") or "").strip()

        if (
            mode != "reuse_allowed"
            or rev != "candidate_only"
            or not lic_id
            or not lic_url.startswith("https://")
            or len(raw_text) < 40
            or not url.startswith("https://")
        ):
            skipped += 1
            continue

        cefr = "B1"
        m_cefr = re.search(r"\b(A1|A2|B1|B2|C1|C2)\b", f"{title} {raw_text}")
        if m_cefr:
            cefr = m_cefr.group(1)

        digest = _sha256(f"zopacrawl|{url}|{raw_text}")
        accepted.append({
            "chunk_id": f"ZOPA-{digest[:16]}",
            "job_id": JOB_ID_ZOPACRAWL,
            "category": f"zopacrawl_{str(item.get('category') or 'oer').lower()}",
            "cefr": cefr,
            "title": title or url,
            "content": raw_text,
            "source_url": url,
            "sha256": digest,
            "metadata_json": json.dumps(
                {
                    "source_table": "zc_crawl_pages",
                    "source_id": str(item.get("source_id") or ""),
                    "license": lic_id,
                    "license_url": lic_url,
                    "attribution": str(item.get("attribution") or ""),
                    "review_status": "candidate_only",
                    "untrusted_data": True,
                },
                ensure_ascii=False,
            ),
            "created_at": now,
        })

    with _INDEX_LOCK:
        kconn = sqlite3.connect(str(knowledge_db), timeout=20.0)
        try:
            _ensure_knowledge_schema(kconn)
            with kconn:
                kconn.execute(
                    """
                    INSERT OR REPLACE INTO knowledge_jobs (
                        job_id, idempotency_key, source_id, filename, category, cefr,
                        target_folder, state, sha256, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PUBLISHED', ?, ?, ?)
                    """,
                    (
                        JOB_ID_ZOPACRAWL,
                        "zopacrawl-oer-rag-v24",
                        "ZOPACRAWL_OER",
                        "zopacrawl_candidates",
                        "oer_rag",
                        "B1",
                        "20_KNOWLEDGE_INBOX",
                        _sha256(str(len(accepted))),
                        now,
                        now,
                    ),
                )
                for ch in accepted:
                    kconn.execute(
                        """
                        INSERT OR REPLACE INTO knowledge_chunks (
                            chunk_id, job_id, category, cefr, title, content,
                            source_url, sha256, metadata_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ch["chunk_id"],
                            ch["job_id"],
                            ch["category"],
                            ch["cefr"],
                            ch["title"],
                            ch["content"],
                            ch["source_url"],
                            ch["sha256"],
                            ch["metadata_json"],
                            ch["created_at"],
                        ),
                    )
                kconn.execute("DELETE FROM knowledge_chunks_fts")
                kconn.execute(
                    """
                    INSERT INTO knowledge_chunks_fts (chunk_id, title, content, category, cefr)
                    SELECT chunk_id, title, content, category, cefr FROM knowledge_chunks
                    """
                )
            total = int(kconn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0])
        finally:
            kconn.close()

    return {
        "ok": True,
        "indexed_candidates": len(accepted),
        "skipped": skipped,
        "total_chunks": total,
    }


if __name__ == "__main__":
    print(json.dumps(build_internal_knowledge_index(), ensure_ascii=False, indent=2))
