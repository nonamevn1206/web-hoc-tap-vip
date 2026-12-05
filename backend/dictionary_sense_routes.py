"""Zopalish V5.6+ — Grouped Headword Dictionary & Sense-Mapped Search Router.

Exports FastAPI `router` providing:
  - `GET /api/dictionary/search`
  - `GET /api/dictionary/word/{word}`

Reads cleanly from `data/vocab_vi_overlay.sqlite` (`vocab_senses_grouped` +
`vocab_senses_fts`), deduplicates bogus multi-POS clones, prioritizes curated
entries (`a`, `an`, `the`, Batch 01/02), and enforces honest Vietnamese
`review_badge` labels:
  - `human_curated` -> `Đã duyệt thủ công`
  - `open_dict_auto` / `morphological_lemma_auto` -> `Tự động xác thực`
  - unreviewed / base / `morphological_draft` -> `Chưa kiểm duyệt`
"""
from __future__ import annotations

import asyncio
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

try:
    from backend.cloud_user_db import cloud_db
    from backend import phonics
except ImportError:
    from cloud_user_db import cloud_db
    import phonics

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OVERLAY_DB_PATH = PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite"
OMNI_DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"
CEFR_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}

router = APIRouter(tags=["dictionary"])


def map_review_badge(verification_tier: str | None) -> str:
    t = (verification_tier or "").strip()
    if t == "human_curated":
        return "Đã duyệt thủ công"
    if t in ("open_dict_auto", "morphological_lemma_auto"):
        return "Tự động xác thực"
    return "Chưa kiểm duyệt"


def _resolve_uid_safe(request: Request) -> str:
    try:
        from backend.server import resolve_user_id  # type: ignore

        return resolve_user_id(request)
    except Exception:
        try:
            from server import resolve_user_id  # type: ignore

            return resolve_user_id(request)
        except Exception:
            return "guest"


def _open_overlay_ro() -> sqlite3.Connection:
    if not OVERLAY_DB_PATH.exists():
        raise FileNotFoundError(f"Missing overlay DB: {OVERLAY_DB_PATH}")
    conn = sqlite3.connect(OVERLAY_DB_PATH.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    return conn


def _parse_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def _split_examples(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = [p.strip() for p in str(raw).split("|") if p.strip()]
    seen: set[str] = set()
    out: list[str] = []
    for p in parts:
        pl = p.lower()
        if pl not in seen:
            seen.add(pl)
            out.append(p)
    return out[:10]


def _prefix_upper_bound(prefix: str) -> str:
    if not prefix:
        return ""
    return prefix[:-1] + chr(ord(prefix[-1]) + 1)


def _build_fts_query(raw_q: str) -> str:
    tokens = re.findall(r"[^\W_]+", (raw_q or "").strip(), flags=re.UNICODE)
    cleaned = [t.replace('"', "") for t in tokens if t]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        tok = cleaned[0]
        return f'"{tok}"*'
    return " AND ".join(f'"{t}"*' for t in cleaned[:6])


def _serialize_grouped_row(row: sqlite3.Row | dict[str, Any], include_full_detail: bool = False) -> dict[str, Any]:
    d = dict(row)
    raw_senses = _parse_json_list(d.get("senses_json"))
    senses: list[dict[str, Any]] = []
    examples: list[str] = []
    seen_ex: set[str] = set()

    for s in raw_senses:
        if not isinstance(s, dict):
            continue
        tier = str(s.get("verification_tier") or "unreviewed")
        ex_str = str(s.get("example") or "").strip()
        for piece in _split_examples(ex_str):
            if piece.lower() not in seen_ex:
                seen_ex.add(piece.lower())
                examples.append(piece)
        senses.append(
            {
                "vocab_id": s.get("vocab_id"),
                "pos": s.get("pos") or "noun",
                "cefr": s.get("cefr") or d.get("cefr") or "B2",
                "ipa_uk": s.get("ipa_uk") or "",
                "ipa_us": s.get("ipa_us") or "",
                "meaning_vi": s.get("meaning_vi") or "",
                "meaning_en": s.get("meaning_en") or "",
                "example": ex_str,
                "collocations": s.get("collocations") if isinstance(s.get("collocations"), list) else [],
                "verification_tier": tier,
                "review_badge": map_review_badge(tier),
            }
        )

    pos_list = [str(p) for p in _parse_json_list(d.get("pos_list_json")) if p]
    collocations = [str(c) for c in _parse_json_list(d.get("collocations_json")) if c]
    word_forms = _parse_json_list(d.get("word_forms_json"))
    head_tier = str(d.get("verification_tier") or "unreviewed")
    head_badge = map_review_badge(head_tier)

    word = str(d.get("word") or "")
    syl = str(d.get("syllables") or "")
    phon = str(d.get("phonics_breakdown") or "")
    if (not syl or not phon) and word:
        try:
            q_syl, q_phon = phonics.quick_syllables_and_phonics(word)
            syl = syl or q_syl
            phon = phon or q_phon
        except Exception:
            pass

    out: dict[str, Any] = {
        "id": d.get("primary_vocab_id"),
        "word": word,
        "word_lower": d.get("word_lower") or word.lower(),
        "pos": d.get("primary_pos") or (pos_list[0] if pos_list else "noun"),
        "primary_pos": d.get("primary_pos") or (pos_list[0] if pos_list else "noun"),
        "pos_list": pos_list,
        "cefr": d.get("cefr") or "B2",
        "ipa_uk": d.get("ipa_uk") or "",
        "ipa_us": d.get("ipa_us") or "",
        "syllables": syl,
        "phonics_breakdown": phon,
        "meaning_vi": d.get("meaning_vi_summary") or "",
        "meaning_en": d.get("meaning_en_summary") or "",
        "definition_en": d.get("meaning_en_summary") or "",
        "example": d.get("example_summary") or (examples[0] if examples else ""),
        "example_en": d.get("example_summary") or (examples[0] if examples else ""),
        "examples": examples,
        "collocations": collocations,
        "word_forms": word_forms,
        "senses": senses,
        "sense_count": int(d.get("sense_count") or len(senses) or 1),
        "tags": d.get("tags") or "",
        "verification_tier": head_tier,
        "review_badge": head_badge,
        "audio_uk_url": d.get("audio_uk_url") or "",
        "audio_us_url": d.get("audio_us_url") or "",
        "audio_url": d.get("audio_uk_url") or d.get("audio_us_url") or "",
        "in_srs": 0,
    }
    if include_full_detail:
        out["found"] = True
    return out


def _apply_filters(
    where_clauses: list[str],
    params: list[Any],
    eff_cefr: str,
    eff_pos: str,
    eff_tag: str,
    eff_tier: str,
) -> None:
    if eff_cefr in CEFR_LEVELS:
        where_clauses.append("g.cefr = ?")
        params.append(eff_cefr)
    if eff_pos:
        p_low = eff_pos.lower()
        where_clauses.append("(lower(g.primary_pos) = ? OR lower(g.pos_list_json) LIKE ?)")
        params.extend([p_low, f'%"{p_low}"%'])
    if eff_tag and eff_tag.lower() != "all":
        raw_tag = "#" + eff_tag.lower().lstrip("#")
        where_clauses.append("lower(g.tags) LIKE ?")
        params.append(f"%{raw_tag}%")
    if eff_tier:
        where_clauses.append("g.verification_tier = ?")
        params.append(eff_tier)


@router.get("/api/dictionary/search")
async def search_dictionary_grouped(
    request: Request,
    q: str = Query("", max_length=120),
    pos: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    level: str = Query("", max_length=10),
    tag: str = Query("", max_length=50),
    source: str = Query("", max_length=50),
    topic: str = Query("", max_length=50),
    tier: str = Query("", max_length=40),
    limit: int = Query(36, ge=1, le=100),
    offset: int = Query(0, ge=0),
    page: int = Query(1, ge=1),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    uid = _resolve_uid_safe(request)
    eff_cefr = (cefr or level).strip().upper()
    eff_pos = pos.strip().lower()
    eff_tag = (tag or source or topic).strip()
    eff_tier = tier.strip()
    eff_offset = offset if offset > 0 or page <= 1 else (page - 1) * limit
    q_clean = q.strip()
    q_low = q_clean.lower()

    def _query() -> tuple[list[dict[str, Any]], int]:
        with closing(_open_overlay_ro()) as conn:
            where_clauses: list[str] = []
            params: list[Any] = []
            _apply_filters(where_clauses, params, eff_cefr, eff_pos, eff_tag, eff_tier)
            filter_sql = (" AND " + " AND ".join(where_clauses)) if where_clauses else ""

            if not q_low:
                where_top = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
                total = conn.execute(f"SELECT COUNT(*) FROM vocab_senses_grouped g {where_top}", params).fetchone()[0]
                rows = conn.execute(
                    f"""
                    SELECT g.*
                    FROM vocab_senses_grouped g
                    {where_top}
                    ORDER BY
                        CASE WHEN g.verification_tier = 'human_curated' THEN 0
                             WHEN g.has_vi = 1 THEN 1
                             ELSE 2 END,
                        g.is_clean_headword DESC,
                        CASE g.cefr WHEN 'A1' THEN 1 WHEN 'A2' THEN 2 WHEN 'B1' THEN 3 WHEN 'B2' THEN 4 WHEN 'C1' THEN 5 ELSE 6 END,
                        length(g.word_lower) ASC,
                        g.id ASC
                    LIMIT ? OFFSET ?
                    """,
                    [*params, limit, eff_offset],
                ).fetchall()
                return [_serialize_grouped_row(r) for r in rows], int(total)

            is_ascii_word = bool(re.fullmatch(r"[a-z0-9'\-]+", q_low))
            if is_ascii_word:
                upper = _prefix_upper_bound(q_low)
                prefix_rows = conn.execute(
                    f"""
                    SELECT g.*
                    FROM vocab_senses_grouped g
                    WHERE g.word_lower >= ? AND g.word_lower < ? {filter_sql}
                    ORDER BY
                        CASE WHEN g.word_lower = ? THEN 0 ELSE 1 END,
                        CASE WHEN g.verification_tier = 'human_curated' THEN 0
                             WHEN g.has_vi = 1 THEN 1
                             ELSE 2 END,
                        g.is_clean_headword DESC,
                        CASE g.cefr WHEN 'A1' THEN 1 WHEN 'A2' THEN 2 WHEN 'B1' THEN 3 WHEN 'B2' THEN 4 WHEN 'C1' THEN 5 ELSE 6 END,
                        length(g.word_lower) ASC,
                        g.word_lower ASC
                    LIMIT ? OFFSET ?
                    """,
                    [q_low, upper, *params, q_low, limit, eff_offset],
                ).fetchall()
                prefix_total = conn.execute(
                    f"SELECT COUNT(*) FROM vocab_senses_grouped g WHERE g.word_lower >= ? AND g.word_lower < ? {filter_sql}",
                    [q_low, upper, *params],
                ).fetchone()[0]

                items = [_serialize_grouped_row(r) for r in prefix_rows]
                seen_words = {it["word_lower"] for it in items}

                # Supplement with FTS5 matches when searching multi-char queries and prefix hits are sparse
                if len(q_low) >= 2 and len(items) < limit:
                    fts_q = _build_fts_query(q_clean)
                    if fts_q:
                        rem = limit - len(items)
                        fts_offset = max(0, eff_offset - int(prefix_total))
                        fts_rows = conn.execute(
                            f"""
                            SELECT g.*, bm25(vocab_senses_fts) AS rank
                            FROM vocab_senses_fts
                            JOIN vocab_senses_grouped g ON g.id = vocab_senses_fts.rowid
                            WHERE vocab_senses_fts MATCH ?
                              AND NOT (g.word_lower >= ? AND g.word_lower < ?)
                              {filter_sql}
                            ORDER BY
                                CASE WHEN g.verification_tier = 'human_curated' THEN 0
                                     WHEN g.has_vi = 1 THEN 1
                                     ELSE 2 END,
                                rank ASC,
                                length(g.word_lower) ASC
                            LIMIT ? OFFSET ?
                            """,
                            [fts_q, q_low, upper, *params, rem, fts_offset],
                        ).fetchall()
                        for r in fts_rows:
                            ser = _serialize_grouped_row(r)
                            if ser["word_lower"] not in seen_words:
                                seen_words.add(ser["word_lower"])
                                items.append(ser)

                return items, int(prefix_total)

            # Vietnamese or multi-word FTS5 search
            fts_q = _build_fts_query(q_clean)
            if not fts_q:
                return [], 0
            total = conn.execute(
                f"""
                SELECT COUNT(*)
                FROM vocab_senses_fts
                JOIN vocab_senses_grouped g ON g.id = vocab_senses_fts.rowid
                WHERE vocab_senses_fts MATCH ? {filter_sql}
                """,
                [fts_q, *params],
            ).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT g.*, bm25(vocab_senses_fts) AS rank
                FROM vocab_senses_fts
                JOIN vocab_senses_grouped g ON g.id = vocab_senses_fts.rowid
                WHERE vocab_senses_fts MATCH ? {filter_sql}
                ORDER BY
                    CASE WHEN g.word_lower = ? THEN 0
                         WHEN g.word_lower LIKE ? THEN 1
                         ELSE 2 END,
                    CASE WHEN g.verification_tier = 'human_curated' THEN 0
                         WHEN g.has_vi = 1 THEN 1
                         ELSE 2 END,
                    rank ASC,
                    length(g.word_lower) ASC
                LIMIT ? OFFSET ?
                """,
                [fts_q, *params, q_low, f"{q_low}%", limit, eff_offset],
            ).fetchall()
            return [_serialize_grouped_row(r) for r in rows], int(total)

    items, total = await asyncio.to_thread(_query)

    try:
        srs_rows = await cloud_db.query_all("SELECT word FROM srs_cards WHERE user_id = ?", (uid,))
        srs_words = {str(r["word"]).lower() for r in srs_rows}
        for it in items:
            it["in_srs"] = 1 if str(it["word"]).lower() in srs_words else 0
    except Exception:
        pass

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "items": items,
        "total": total,
        "count": len(items),
        "page": (eff_offset // limit) + 1,
        "limit": limit,
        "offset": eff_offset,
        "grouped": True,
        "elapsed_ms": elapsed_ms,
    }


@router.get("/api/dictionary/word/{word}")
async def get_dictionary_word_detail(word: str, request: Request) -> dict[str, Any]:
    uid = _resolve_uid_safe(request)
    clean_word = re.sub(r"[^A-Za-z0-9'\-\s]", "", word or "").strip().lower()
    if not clean_word:
        raise HTTPException(status_code=400, detail="Invalid word")

    def _query_word() -> dict[str, Any] | None:
        with closing(_open_overlay_ro()) as conn:
            row = conn.execute(
                "SELECT * FROM vocab_senses_grouped WHERE word_lower = ? LIMIT 1",
                (clean_word,),
            ).fetchone()
            if row:
                return _serialize_grouped_row(row, include_full_detail=True)
        return None

    detail = await asyncio.to_thread(_query_word)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Word '{clean_word}' not found in dictionary")

    try:
        in_srs_row = await cloud_db.query_one(
            "SELECT id FROM srs_cards WHERE user_id = ? AND lower(word) = ?",
            (uid, clean_word),
        )
        detail["in_srs"] = 1 if in_srs_row else 0
    except Exception:
        detail["in_srs"] = 0

    return detail
