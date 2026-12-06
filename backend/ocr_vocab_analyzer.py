"""
Zopalish Intelligent OCR Text, Phrasal-Verb, Lemma & Real Dictionary Analyzer.

Extracts sentences, inflected phrasal verbs / idioms / collocations, lemmatized
tokens, and queries the real `omni_english.db` + `vocab_vi_overlay.sqlite` database
so detected vocabulary preserves context sentences, base forms, POS, IPA,
verified definitions/Vietnamese meanings, CEFR levels, and collocations.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from typing import Any, Awaitable, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OCR_CACHE_DIR = PROJECT_ROOT / ".cache" / "ocr_cache"
OCR_UPLOAD_DIR = OCR_CACHE_DIR / "uploads"
OCR_RESULT_CACHE_DIR = OCR_CACHE_DIR / "results"

MAX_STREAM_UPLOAD_BYTES = 64 * 1024 * 1024  # 64 MB
DEFAULT_UPLOAD_CHUNK_BYTES = 2 * 1024 * 1024  # 2 MB
OCR_ENGINE_VERSION = "v24.2-pypdf-tess-hybrid-1"
OCR_BATCH_PAGES = 3
LOW_TEXT_CHAR_THRESHOLD = 40

MAX_ZIP_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
MAX_ZIP_ENTRY_BYTES = 16 * 1024 * 1024
MAX_ZIP_ENTRIES = 500
MAX_ZIP_RATIO = 100.0
ALLOWED_STREAM_EXTENSIONS: frozenset[str] = frozenset(
    {".pdf", ".docx", ".pptx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp"}
)

_OCR_SCHEMA_LOCK = asyncio.Lock()
_OCR_SCHEMA_READY_KEY: str | None = None
_ACTIVE_OCR_TASKS: dict[str, asyncio.Task[Any]] = {}
_CANCELLED_JOBS: set[str] = set()


def prune_expired_ocr_cache(max_age_days: int = 7) -> dict[str, int]:
    """Prune expired regenerable OCR scratch artifacts (> max_age_days)."""
    if not OCR_CACHE_DIR.is_dir():
        return {"deleted_count": 0, "freed_bytes": 0}
    cutoff = time.time() - max(1, max_age_days) * 86400.0
    deleted = 0
    freed = 0
    for p in OCR_CACHE_DIR.iterdir():
        if not p.is_file():
            continue
        if p.name.lower().endswith((".db", ".sqlite", ".wal", ".shm")):
            continue
        try:
            st = p.stat()
            if st.st_mtime < cutoff:
                sz = st.st_size
                p.unlink(missing_ok=True)
                deleted += 1
                freed += sz
        except Exception:
            continue
    return {"deleted_count": deleted, "freed_bytes": freed}

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "and", "or", "but", "if", "then", "than", "of", "in", "on", "at",
        "to", "for", "from", "by", "with", "about", "into", "over", "after", "before",
        "is", "am", "are", "was", "were", "be", "been", "being", "has", "have", "had",
        "do", "does", "did", "will", "would", "can", "could", "may", "might", "shall",
        "should", "must", "it", "its", "this", "that", "these", "those", "he", "she",
        "they", "we", "you", "i", "me", "him", "her", "us", "them", "my", "your", "his",
        "our", "their", "not", "no", "yes", "so", "as", "very", "just", "also",
    }
)

IRREGULAR_LEMMAS: dict[str, str] = {
    "ran": "run", "running": "run",
    "went": "go", "gone": "go", "going": "go", "goes": "go",
    "saw": "see", "seen": "see", "seeing": "see",
    "took": "take", "taken": "take", "taking": "take", "takes": "take",
    "made": "make", "making": "make", "makes": "make",
    "came": "come", "coming": "come", "comes": "come",
    "gave": "give", "given": "give", "giving": "give",
    "got": "get", "gotten": "get", "getting": "get",
    "kept": "keep", "keeping": "keep",
    "held": "hold", "holding": "hold",
    "found": "find", "finding": "find",
    "brought": "bring", "bringing": "bring",
    "carried": "carry", "carrying": "carry",
    "caught": "catch", "catching": "catch",
    "taught": "teach", "teaching": "teach",
    "thought": "think", "thinking": "think",
    "wrote": "write", "written": "write", "writing": "write",
    "spoke": "speak", "spoken": "speak", "speaking": "speak",
    "broke": "break", "broken": "break", "breaking": "break",
    "chose": "choose", "chosen": "choose", "choosing": "choose",
    "fell": "fall", "fallen": "fall", "falling": "fall",
    "grew": "grow", "grown": "grow", "growing": "grow",
    "knew": "know", "known": "know", "knowing": "know",
    "left": "leave", "leaving": "leave",
    "met": "meet", "meeting": "meet",
    "paid": "pay", "paying": "pay",
    "read": "read", "reading": "read",
    "said": "say", "saying": "say",
    "sent": "send", "sending": "send",
    "spent": "spend", "spending": "spend",
    "stood": "stand", "standing": "stand",
    "told": "tell", "telling": "tell",
    "understood": "understand", "understanding": "understand",
    "wore": "wear", "worn": "wear", "wearing": "wear",
    "won": "win", "winning": "win",
    "built": "build", "building": "build",
    "felt": "feel", "feeling": "feel",
    "children": "child", "people": "person", "men": "man", "women": "woman",
    "mice": "mouse", "teeth": "tooth", "feet": "foot", "geese": "goose",
    "better": "good", "best": "good", "worse": "bad", "worst": "bad",
    "libraries": "library", "stories": "story", "studies": "study", "families": "family",
}

PHRASAL_EXPRESSION_SPECS: tuple[dict[str, Any], ...] = (
    {
        "base": "look after",
        "patterns": (r"\b(?:look|looks|looking|looked)\s+after\b",),
        "pos": "phrasal verb",
        "meaning_vi": "chăm sóc, trông nom",
        "meaning_en": "to take care of someone or something",
        "cefr": "B1",
        "collocations": ["look after children", "look after patients", "look after yourself"],
    },
    {
        "base": "look forward to",
        "patterns": (r"\b(?:look|looks|looking|looked)\s+forward\s+to\b",),
        "pos": "phrasal verb",
        "meaning_vi": "mong đợi, háo hức",
        "meaning_en": "to feel excited and pleased about something that is going to happen",
        "cefr": "B1",
        "collocations": ["look forward to hearing", "look forward to seeing"],
    },
    {
        "base": "take care of",
        "patterns": (r"\b(?:take|takes|taking|took|taken)\s+care\s+of\b",),
        "pos": "idiom / phrase",
        "meaning_vi": "chăm sóc, đảm nhận",
        "meaning_en": "to care for or be responsible for someone or something",
        "cefr": "A2",
        "collocations": ["take care of health", "take care of the environment"],
    },
    {
        "base": "give up",
        "patterns": (r"\b(?:give|gives|giving|gave|given)\s+up\b",),
        "pos": "phrasal verb",
        "meaning_vi": "từ bỏ, bỏ cuộc",
        "meaning_en": "to stop doing or trying something",
        "cefr": "B1",
        "collocations": ["give up smoking", "never give up"],
    },
    {
        "base": "carry out",
        "patterns": (r"\b(?:carry|carries|carrying|carried)\s+out\b",),
        "pos": "phrasal verb",
        "meaning_vi": "tiến hành, thực hiện",
        "meaning_en": "to conduct or complete a task, research, or plan",
        "cefr": "B2",
        "collocations": ["carry out research", "carry out a survey"],
    },
    {
        "base": "find out",
        "patterns": (r"\b(?:find|finds|finding|found)\s+out\b",),
        "pos": "phrasal verb",
        "meaning_vi": "tìm ra, phát hiện",
        "meaning_en": "to discover a fact or piece of information",
        "cefr": "A2",
        "collocations": ["find out the truth", "find out more"],
    },
    {
        "base": "come up with",
        "patterns": (r"\b(?:come|comes|coming|came)\s+up\s+with\b",),
        "pos": "phrasal verb",
        "meaning_vi": "nghĩ ra, đề xuất (ý tưởng)",
        "meaning_en": "to suggest or think of an idea or plan",
        "cefr": "B2",
        "collocations": ["come up with an idea", "come up with a solution"],
    },
    {
        "base": "make up",
        "patterns": (r"\b(?:make|makes|making|made)\s+up\b",),
        "pos": "phrasal verb",
        "meaning_vi": "chiếm tỷ lệ / bịa chuyện / làm hòa",
        "meaning_en": "to form a whole, invent a story, or reconcile",
        "cefr": "B1",
        "collocations": ["make up 40%", "make up one's mind"],
    },
    {
        "base": "set up",
        "patterns": (r"\b(?:set|sets|setting)\s+up\b",),
        "pos": "phrasal verb",
        "meaning_vi": "thiết lập, thành lập",
        "meaning_en": "to establish or arrange something",
        "cefr": "B1",
        "collocations": ["set up a business", "set up a system"],
    },
    {
        "base": "turn down",
        "patterns": (r"\b(?:turn|turns|turning|turned)\s+down\b",),
        "pos": "phrasal verb",
        "meaning_vi": "từ chối / vặn nhỏ",
        "meaning_en": "to refuse an offer or reduce volume/level",
        "cefr": "B1",
        "collocations": ["turn down an offer", "turn down the volume"],
    },
    {
        "base": "put off",
        "patterns": (r"\b(?:put|puts|putting)\s+off\b",),
        "pos": "phrasal verb",
        "meaning_vi": "trì hoãn",
        "meaning_en": "to postpone or delay something to a later time",
        "cefr": "B2",
        "collocations": ["put off a meeting", "put off doing something"],
    },
    {
        "base": "get over",
        "patterns": (r"\b(?:get|gets|getting|got|gotten)\s+over\b",),
        "pos": "phrasal verb",
        "meaning_vi": "vượt qua, hồi phục",
        "meaning_en": "to recover from an illness or difficult experience",
        "cefr": "B1",
        "collocations": ["get over a cold", "get over disappointment"],
    },
    {
        "base": "run out of",
        "patterns": (r"\b(?:run|runs|running|ran)\s+out\s+of\b",),
        "pos": "phrasal verb",
        "meaning_vi": "cạn kiệt, hết sạch",
        "meaning_en": "to use all of a supply and have none left",
        "cefr": "B1",
        "collocations": ["run out of time", "run out of energy"],
    },
    {
        "base": "take part in",
        "patterns": (r"\b(?:take|takes|taking|took|taken)\s+part\s+in\b",),
        "pos": "collocation",
        "meaning_vi": "tham gia vào",
        "meaning_en": "to participate in an event or activity",
        "cefr": "B1",
        "collocations": ["take part in activities", "take part in a competition"],
    },
    {
        "base": "pay attention to",
        "patterns": (r"\b(?:pay|pays|paying|paid)\s+attention\s+to\b",),
        "pos": "collocation",
        "meaning_vi": "chú ý tới",
        "meaning_en": "to listen, watch, or consider carefully",
        "cefr": "A2",
        "collocations": ["pay close attention to", "pay attention to details"],
    },
    {
        "base": "point out",
        "patterns": (r"\b(?:point|points|pointing|pointed)\s+out\b",),
        "pos": "phrasal verb",
        "meaning_vi": "chỉ ra, lưu ý",
        "meaning_en": "to direct attention to a specific fact or error",
        "cefr": "B1",
        "collocations": ["point out an error", "point out that"],
    },
)


def split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    return [p.strip() for p in parts if p.strip()]


def candidate_lemmas(token: str) -> list[str]:
    """Generate ordered candidate base lemmas for an English word."""
    low = token.lower().strip("-'")
    cands: list[str] = []

    def add(v: str) -> None:
        if v and len(v) >= 2 and v not in cands:
            cands.append(v)

    add(low)
    if low in IRREGULAR_LEMMAS:
        add(IRREGULAR_LEMMAS[low])
    if len(low) > 4 and low.endswith("ies"):
        add(low[:-3] + "y")
    if len(low) > 4 and low.endswith("ied"):
        add(low[:-3] + "y")
    if len(low) > 4 and low.endswith("es"):
        add(low[:-2])
        add(low[:-1])
    if len(low) > 3 and low.endswith("s") and not low.endswith("ss"):
        add(low[:-1])
    if len(low) > 4 and low.endswith("ed"):
        add(low[:-2])
        add(low[:-1])
        if len(low) > 5 and low[-3] == low[-4]:
            add(low[:-3])
    if len(low) > 5 and low.endswith("ing"):
        stem = low[:-3]
        add(stem)
        add(stem + "e")
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            add(stem[:-1])
    if len(low) > 5 and low.endswith("ly"):
        add(low[:-2])
    return cands


def analyze_ocr_text_and_match_vocab(
    conn: sqlite3.Connection,
    text: str,
    serialize_fn: Any,
    overlay_path: Path | None = None,
    max_items: int = 80,
) -> dict[str, Any]:
    """Extract multi-word expressions, lemmatized vocabulary, sentences & real dictionary entries."""
    sentences = split_sentences(text)
    dict_total_row = conn.execute("SELECT COUNT(*) FROM vocab").fetchone()
    dict_total = int(dict_total_row[0]) if dict_total_row else 0

    matched_items: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    phrase_consumed_spans: dict[int, list[tuple[int, int]]] = {}

    # 1. Phrasal verbs, idioms & collocations across each sentence
    for s_idx, sent in enumerate(sentences):
        for spec in PHRASAL_EXPRESSION_SPECS:
            for pat in spec["patterns"]:
                for m in re.finditer(pat, sent, flags=re.IGNORECASE):
                    base_form = spec["base"]
                    if base_form in seen_keys:
                        continue
                    seen_keys.add(base_form)
                    phrase_consumed_spans.setdefault(s_idx, []).append((m.start(), m.end()))
                    matched_items.append(
                        {
                            "id": None,
                            "word": base_form,
                            "original_form": m.group(0),
                            "base_form": base_form,
                            "pos": spec["pos"],
                            "ipa": "",
                            "ipa_uk": "",
                            "ipa_us": "",
                            "meaning_en": spec["meaning_en"],
                            "meaning_vi": spec["meaning_vi"],
                            "contextual_meaning": spec["meaning_vi"],
                            "cefr": spec["cefr"],
                            "example_en": sent,
                            "context_sentence": sent,
                            "collocations": spec["collocations"],
                            "match_type": "phrasal_verb_or_collocation",
                            "source_type": "contextual_phrase",
                        }
                    )
                    break

    # 2. Content tokens with lemmatization & sentence provenance
    token_records: list[tuple[str, str, list[str]]] = []
    seen_tokens: set[str] = set()
    for s_idx, sent in enumerate(sentences):
        spans = phrase_consumed_spans.get(s_idx, [])
        for m in re.finditer(r"[A-Za-z][A-Za-z'\-]{1,24}", sent):
            inside_phrase = any(a <= m.start() and m.end() <= b for a, b in spans)
            raw_tok = m.group(0)
            low = raw_tok.lower().strip("-'")
            if len(low) < 3 or low in STOPWORDS:
                continue
            if inside_phrase and low in {"look", "looked", "looking", "looks", "after", "take", "took", "give", "gave", "up", "out", "over", "off", "down", "part", "care"}:
                continue
            if low in seen_tokens:
                continue
            seen_tokens.add(low)
            cands = candidate_lemmas(low)
            token_records.append((raw_tok, sent, cands))
            if len(token_records) >= max_items:
                break
        if len(token_records) >= max_items:
            break

    all_cands: list[str] = []
    cand_set: set[str] = set()
    for _, _, cands in token_records:
        for c in cands:
            if c not in cand_set:
                cand_set.add(c)
                all_cands.append(c)

    db_by_word: dict[str, dict[str, Any]] = {}
    if all_cands:
        for offset in range(0, len(all_cands), 80):
            chunk = all_cands[offset : offset + 80]
            ph = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"""
                SELECT * FROM vocab
                WHERE lower(word) IN ({ph})
                ORDER BY
                  CASE WHEN meaning_vi != '' THEN 0 WHEN meaning_en != '' THEN 1 ELSE 2 END,
                  enriched DESC,
                  id ASC
                """,
                chunk,
            ).fetchall()
            for r in rows:
                lw = str(r["word"] or "").strip().lower()
                if lw and lw not in db_by_word:
                    db_by_word[lw] = serialize_fn(r)

    # Optional overlay Vietnamese enhancement from vocab_vi_overlay.sqlite if present
    overlay_by_word: dict[str, str] = {}
    if overlay_path and overlay_path.is_file() and all_cands:
        try:
            oc = sqlite3.connect(f"file:{overlay_path}?mode=ro", uri=True)
            oc.row_factory = sqlite3.Row
            has_tbl = oc.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='vocab_vi_repairs'"
            ).fetchone()
            if has_tbl:
                for offset in range(0, len(all_cands), 80):
                    chunk = all_cands[offset : offset + 80]
                    ph = ",".join("?" for _ in chunk)
                    for orow in oc.execute(
                        f"SELECT lower(word) AS w, meaning_vi FROM vocab_vi_repairs WHERE lower(word) IN ({ph}) AND meaning_vi != ''",
                        chunk,
                    ).fetchall():
                        overlay_by_word.setdefault(str(orow["w"]), str(orow["meaning_vi"]))
            oc.close()
        except Exception:
            pass

    for raw_tok, sent, cands in token_records:
        chosen = None
        chosen_lemma = cands[0] if cands else raw_tok.lower()
        for c in cands:
            if c in db_by_word:
                chosen = dict(db_by_word[c])
                chosen_lemma = c
                break
        if not chosen:
            continue
        if chosen_lemma in seen_keys:
            continue
        seen_keys.add(chosen_lemma)
        if not chosen.get("meaning_vi") and overlay_by_word.get(chosen_lemma):
            chosen["meaning_vi"] = overlay_by_word[chosen_lemma]
        ipa = str(chosen.get("ipa") or "")
        chosen["original_form"] = raw_tok
        chosen["base_form"] = chosen_lemma
        chosen["ipa_uk"] = str(chosen.get("ipa_uk") or ipa)
        chosen["ipa_us"] = str(chosen.get("ipa_us") or ipa)
        chosen["context_sentence"] = sent
        chosen["contextual_meaning"] = str(chosen.get("meaning_vi") or chosen.get("meaning_en") or "")
        chosen["match_type"] = "lemma_dictionary" if chosen_lemma != raw_tok.lower() else "exact_dictionary"
        chosen["source_type"] = "dictionary"
        matched_items.append(chosen)
        if len(matched_items) >= max_items:
            break

    return {
        "sentences": sentences,
        "tokens": [m["base_form"] for m in matched_items],
        "matched_vocab": matched_items,
        "dictionary_total_entries": dict_total,
    }


def analyze_document_structure(
    text: str,
    matched_vocab: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identify topics, paragraphs, questions, grammar notes & practice prompts privately for caller."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", (text or "").strip()) if p.strip()]
    if not paragraphs and (text or "").strip():
        paragraphs = [text.strip()]
    sentences = split_sentences(text)
    questions = [s for s in sentences if s.endswith("?") or re.match(r"^(?:Q?\d+[.)]|[A-D][.)])\s+", s)]

    grammar_notes: list[str] = []
    if re.search(r"\b(had\s+\w+ed|have\s+\w+ed|has\s+\w+ed)\b", text, re.I):
        grammar_notes.append("Thì hoàn thành (Present / Past Perfect)")
    if re.search(r"\b(looked\s+after|look\s+after|give\s+up|take\s+care\s+of|carry\s+out|find\s+out)\b", text, re.I):
        grammar_notes.append("Cụm động từ (Phrasal Verbs & Collocations)")
    if re.search(r"\b(was|were|is|are|been)\s+[a-z]+(ed|en)\b", text, re.I):
        grammar_notes.append("Cấu trúc bị động (Passive Voice)")
    if not grammar_notes and sentences:
        grammar_notes.append("Cấu trúc câu trần thuật tiếng Anh tiêu chuẩn")

    top_words = [m["word"] for m in matched_vocab[:5] if m.get("word")]
    summary = (
        f"Tài liệu gồm {len(paragraphs)} đoạn văn, {len(sentences)} câu, {len(matched_vocab)} mục từ vựng/cụm từ khớp từ điển."
        if sentences
        else "Chưa có nội dung văn bản để phân tích."
    )

    practice_prompts: list[dict[str, Any]] = []
    for idx, m in enumerate(matched_vocab[:5], 1):
        ctx = str(m.get("context_sentence") or "").strip()
        orig = str(m.get("original_form") or m.get("word") or "").strip()
        if ctx and orig:
            blanked = re.sub(re.escape(orig), "______", ctx, count=1, flags=re.IGNORECASE)
            practice_prompts.append(
                {
                    "id": f"ocr_q_{idx}",
                    "prompt": blanked,
                    "answer": orig,
                    "base_form": m.get("base_form") or orig,
                    "meaning_vi": m.get("meaning_vi") or "",
                }
            )

    return {
        "ok": True,
        "published_globally": False,
        "summary_vi": summary,
        "paragraphs": paragraphs[:20],
        "detected_questions": questions[:20],
        "grammar_structures": grammar_notes,
        "key_topics": top_words,
        "practice_prompts": practice_prompts,
    }


# ---------------------------------------------------------------------------
# V24.2 Streaming 64MB+ Chunked Upload, Hybrid PDF/OCR & Durable Job Engine
# ---------------------------------------------------------------------------
def _safe_filename(name: str | None, fallback: str = "document.pdf") -> str:
    base = Path(str(name or fallback)).name.strip()
    return base or fallback


def _job_part_path(job_id: str) -> Path:
    OCR_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", job_id)
    return OCR_UPLOAD_DIR / f"{safe_id}.part"


def _cache_json_path(sha256: str, engine_version: str = OCR_ENGINE_VERSION) -> Path:
    OCR_RESULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ver_slug = re.sub(r"[^A-Za-z0-9_.-]", "_", engine_version)
    return OCR_RESULT_CACHE_DIR / f"{sha256}_{ver_slug}.json"


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _safe_xml_fromstring_bytes(xml_bytes: bytes) -> ET.Element:
    if b"<!DOCTYPE" in xml_bytes[:1024].upper() or b"<!ENTITY" in xml_bytes[:4096].upper():
        raise ValueError("XML trong tài liệu chứa khai báo thực thể không được phép.")
    return ET.fromstring(xml_bytes)


def validate_file_header_from_disk(
    file_path: Path,
    filename: str,
    declared_content_type: str | None = None,
) -> tuple[bool, str, str]:
    """
    Validate extension, magic bytes, and zip-bomb invariants directly from disk
    without loading large files (36MB+) into RAM.
    Returns (ok, mime_type_or_empty, error_detail_or_empty).
    """
    if not file_path.is_file():
        return False, "", "Không tìm thấy tệp tải lên trên đĩa."
    size = file_path.stat().st_size
    if size <= 0:
        return False, "", "Tệp tải lên rỗng."
    if size > MAX_STREAM_UPLOAD_BYTES:
        return False, "", f"Tệp vượt quá giới hạn tối đa {MAX_STREAM_UPLOAD_BYTES // (1024 * 1024)} MB."

    safe_name = _safe_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_STREAM_EXTENSIONS:
        return False, "", f"Định dạng tệp '{ext or 'unknown'}' không được hỗ trợ."

    with file_path.open("rb") as fh:
        head = fh.read(64)

    head_low = head.lstrip().lower()
    if head.startswith((b"MZ", b"\x7fELF", b"#!/")) or head_low.startswith((b"<script", b"<!doctype html", b"<html")):
        return False, "", "Tệp chứa nội dung thực thi hoặc HTML không hợp lệ."

    ct = (declared_content_type or "").split(";")[0].strip().lower()

    if ext == ".pdf":
        if b"%PDF-" not in head[:32]:
            return False, "", "Chữ ký tệp (magic bytes) không phải PDF hợp lệ."
        if ct and ct not in ("application/pdf", "application/x-pdf", "application/octet-stream"):
            return False, "", "MIME type khai báo không khớp định dạng PDF."
        return True, "application/pdf", ""

    if ext in (".docx", ".pptx"):
        if not head.startswith((b"PK\x03\x04", b"PK\x05\x06")):
            return False, "", f"Chữ ký tệp không phải {ext.upper()} hợp lệ."
        try:
            with zipfile.ZipFile(file_path) as zf:
                infos = zf.infolist()
                if len(infos) > MAX_ZIP_ENTRIES:
                    return False, "", "Tệp nén vượt quá số lượng thành phần cho phép."
                total_uncomp = 0
                names: list[str] = []
                for info in infos:
                    if ".." in info.filename.split("/") or info.filename.startswith(("/", "\\")):
                        return False, "", "Đường dẫn bên trong tệp nén không hợp lệ."
                    if info.file_size > MAX_ZIP_ENTRY_BYTES:
                        return False, "", "Thành phần giải nén vượt quá kích thước an toàn."
                    total_uncomp += max(0, int(info.file_size))
                    names.append(info.filename)
                if total_uncomp > MAX_ZIP_UNCOMPRESSED_BYTES or (total_uncomp / max(1, size)) > MAX_ZIP_RATIO:
                    return False, "", "Phát hiện tệp nén bất thường (vượt ngưỡng chống zip-bomb)."
                if ext == ".docx" and "word/document.xml" not in names:
                    return False, "", "Tệp DOCX thiếu cấu trúc word/document.xml."
                if ext == ".pptx" and not any(re.match(r"ppt/slides/slide\d+\.xml$", n) for n in names):
                    return False, "", "Tệp PPTX thiếu slide hợp lệ."
        except Exception:
            return False, "", f"Không thể đọc cấu trúc nén {ext.upper()} hợp lệ."
        mime = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            if ext == ".docx"
            else "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
        return True, mime, ""

    if ext == ".png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "", "Chữ ký tệp không phải PNG hợp lệ."
        return True, "image/png", ""

    if ext in (".jpg", ".jpeg"):
        if not head.startswith(b"\xff\xd8\xff"):
            return False, "", "Chữ ký tệp không phải JPEG hợp lệ."
        return True, "image/jpeg", ""

    if ext == ".webp":
        if not (head.startswith(b"RIFF") and len(head) >= 12 and head[8:12] == b"WEBP"):
            return False, "", "Chữ ký tệp không phải WEBP hợp lệ."
        return True, "image/webp", ""

    # .txt / .md — validate sample up to 64KB
    with file_path.open("rb") as fh:
        sample_bytes = fh.read(65536)
    if b"\x00" in sample_bytes or sample_bytes.startswith(
        (b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF")
    ):
        return False, "", "Tệp văn bản chứa dữ liệu nhị phân không hợp lệ."
    try:
        decoded = sample_bytes.decode("utf-8")
    except UnicodeDecodeError:
        decoded = sample_bytes.decode("latin-1", errors="ignore")
    sample = decoded[:2000]
    if sample:
        printable = sum(1 for ch in sample if ch.isprintable() or ch in "\r\n\t")
        if (printable / len(sample)) < 0.85:
            return False, "", "Tệp văn bản không phải mã hóa ký tự đọc được."
    return True, ("text/markdown" if ext == ".md" else "text/plain"), ""


def compute_file_sha256_streaming(file_path: Path, block_size: int = 1048576) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            buf = fh.read(block_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _normalize_table_and_text_layout(raw_text: str) -> str:
    """Preserve EN/VI diacritics and multi-column/table rows cleanly."""
    if not raw_text:
        return ""
    lines = raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out_lines: list[str] = []
    for ln in lines:
        cleaned = ln.replace("\x00", "").rstrip()
        if not cleaned.strip():
            out_lines.append("")
            continue
        # Preserve tabular spacing (tabs or >=3 consecutive spaces separating cells)
        if "\t" in cleaned or re.search(r"\S\s{3,}\S", cleaned):
            cells = [c.strip() for c in re.split(r"\t+|\s{3,}", cleaned.strip()) if c.strip()]
            if len(cells) >= 2:
                out_lines.append(" | ".join(cells))
                continue
        out_lines.append(re.sub(r"[ \t]{2,}", " ", cleaned.strip()))
    # Collapse excessive blank lines
    merged = "\n".join(out_lines)
    return re.sub(r"\n{3,}", "\n\n", merged).strip()


def _detect_chapters_from_pages(pages_meta: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = []
    heading_re = re.compile(
        r"^(?:chapter|unit|lesson|part|module|section|chương|bài|phần|chuyên\s*đề)\s*[0-9IVXLC]+(?:[:.\-\s]+.*)?$",
        re.IGNORECASE,
    )
    for pm in pages_meta:
        pg = int(pm.get("page") or 1)
        lines = [ln.strip() for ln in str(pm.get("preview") or "").splitlines() if ln.strip()]
        found_title = ""
        for ln in lines[:5]:
            if len(ln) <= 90 and heading_re.match(ln):
                found_title = ln
                break
        if found_title:
            if chapters and chapters[-1]["chapter_title"].lower() == found_title.lower():
                chapters[-1]["page_end"] = pg
            else:
                if chapters:
                    chapters[-1]["page_end"] = max(chapters[-1]["page_start"], pg - 1)
                chapters.append({"chapter_title": found_title, "page_start": pg, "page_end": pg})
    if chapters and pages_meta:
        chapters[-1]["page_end"] = int(pages_meta[-1].get("page") or chapters[-1]["page_end"])
    return chapters


def _find_tesseract_bin() -> str | None:
    which_tess = shutil.which("tesseract")
    if which_tess:
        return which_tess
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.is_file():
        return str(win_default)
    return None


def _run_tesseract_on_image_bytes(image_bytes: bytes, lang: str = "eng+vie") -> str:
    tess_bin = _find_tesseract_bin()
    if not tess_bin or not image_bytes:
        return ""
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tf:
            tf.write(image_bytes)
            tmp_path = tf.name
        proc = subprocess.run(
            [tess_bin, tmp_path, "stdout", "-l", lang, "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return _normalize_table_and_text_layout(proc.stdout)
        # Fallback to eng-only if vie traineddata missing
        if lang != "eng":
            proc2 = subprocess.run(
                [tess_bin, tmp_path, "stdout", "-l", "eng", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc2.returncode == 0 and proc2.stdout.strip():
                return _normalize_table_and_text_layout(proc2.stdout)
    except Exception:
        return ""
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass
    return ""


def _extract_pdf_stream_fallback_from_disk(file_path: Path) -> tuple[list[str], int]:
    """
    Bounded-RAM streaming PDF parser fallback for synthetic or non-standard PDFs.
    Reads in 2MB chunks with 8KB overlap so 36MB+ files never spike RAM.
    """
    chunk_size = 2 * 1024 * 1024
    overlap = 8192
    tail = b""
    page_count = 0
    segments: list[str] = []
    with file_path.open("rb") as fh:
        while True:
            buf = fh.read(chunk_size)
            if not buf:
                break
            window = tail + buf
            # Count pages in newly read portion only (avoid double-counting overlap)
            page_count += max(0, buf.count(b"/Type /Page") - buf.count(b"/Type /Pages"))
            # Extract uncompressed BT..ET blocks in window
            win_latin = window.decode("latin-1", errors="ignore")
            for m in re.finditer(r"BT(.*?)ET", win_latin, re.S):
                for tm in re.finditer(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*(?:Tj|TJ)", m.group(1)):
                    tok = tm.group(1).replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
                    if re.search(r"[A-Za-zÀ-ỹ0-9]", tok):
                        segments.append(tok)
                        if len(segments) >= 24000:
                            break
                if len(segments) >= 24000:
                    break
            tail = window[-overlap:] if len(window) >= overlap else window

    page_count = max(1, page_count)
    # Deduplicate consecutive overlap tokens cleanly
    deduped: list[str] = []
    for seg in segments:
        if not deduped or deduped[-1] != seg:
            deduped.append(seg)
    if not deduped:
        return [""] * page_count, page_count

    per_page = max(1, (len(deduped) + page_count - 1) // page_count)
    pages_text: list[str] = []
    for i in range(0, len(deduped), per_page):
        pages_text.append(_normalize_table_and_text_layout(" ".join(deduped[i : i + per_page])))
    return pages_text, max(page_count, len(pages_text))


def _build_chunks_from_pages(
    pages_text: list[str],
    chapters: list[dict[str, Any]],
    *,
    max_chunks: int = 800,
) -> list[dict[str, Any]]:
    def _chapter_for_page(pg: int) -> str:
        for ch in chapters:
            if int(ch["page_start"]) <= pg <= int(ch["page_end"]):
                return str(ch["chapter_title"])
        return ""

    raw_chunks: list[dict[str, Any]] = []
    for pg_idx, ptext in enumerate(pages_text, start=1):
        clean_p = (ptext or "").strip()
        if not clean_p:
            continue
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", clean_p) if len(s.strip()) >= 12]
        if not sents:
            sents = [clean_p[:500]]
        chap = _chapter_for_page(pg_idx)
        for s in sents:
            raw_chunks.append(
                {
                    "page": pg_idx,
                    "chapter": chap,
                    "text": s[:500],
                    "sha256": hashlib.sha256(s.encode("utf-8")).hexdigest()[:16],
                }
            )
    if len(raw_chunks) <= max_chunks:
        for i, ch in enumerate(raw_chunks):
            ch["chunk_idx"] = i
        return raw_chunks

    # Evenly sample across the entire document so every page/chapter remains represented
    step = len(raw_chunks) / float(max_chunks)
    sampled: list[dict[str, Any]] = []
    for i in range(max_chunks):
        item = dict(raw_chunks[min(len(raw_chunks) - 1, int(i * step))])
        item["chunk_idx"] = i
        sampled.append(item)
    return sampled


async def ensure_streaming_ocr_tables(db: Any) -> None:
    global _OCR_SCHEMA_READY_KEY
    key = f"{id(db)}:{getattr(db, 'backend', 'sqlite')}"
    if _OCR_SCHEMA_READY_KEY == key:
        return
    async with _OCR_SCHEMA_LOCK:
        if _OCR_SCHEMA_READY_KEY == key:
            return
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS ocr_streaming_jobs (
                job_id TEXT PRIMARY KEY,
                scope TEXT NOT NULL DEFAULT 'scanner',
                classroom_id INTEGER NOT NULL DEFAULT 0,
                user_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL DEFAULT '',
                total_bytes INTEGER NOT NULL DEFAULT 0,
                bytes_received INTEGER NOT NULL DEFAULT 0,
                chunk_size INTEGER NOT NULL DEFAULT 2097152,
                received_chunks_json TEXT NOT NULL DEFAULT '[]',
                sha256 TEXT NOT NULL DEFAULT '',
                ocr_engine_version TEXT NOT NULL DEFAULT 'v24.2-pypdf-tess-hybrid-1',
                stage TEXT NOT NULL DEFAULT 'UPLOAD',
                status TEXT NOT NULL DEFAULT 'uploading',
                processed_pages INTEGER NOT NULL DEFAULT 0,
                total_pages INTEGER NOT NULL DEFAULT 0,
                ocr_pages INTEGER NOT NULL DEFAULT 0,
                native_pages INTEGER NOT NULL DEFAULT 0,
                cache_hit INTEGER NOT NULL DEFAULT 0,
                document_id INTEGER NOT NULL DEFAULT 0,
                page_start INTEGER,
                page_end INTEGER,
                chapter_title TEXT NOT NULL DEFAULT '',
                extracted_text TEXT NOT NULL DEFAULT '',
                chapters_json TEXT NOT NULL DEFAULT '[]',
                pages_meta_json TEXT NOT NULL DEFAULT '[]',
                chunks_json TEXT NOT NULL DEFAULT '[]',
                analysis_json TEXT NOT NULL DEFAULT '{}',
                error_message TEXT NOT NULL DEFAULT '',
                stage_history_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS ocr_document_cache (
                cache_key TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                ocr_engine_version TEXT NOT NULL,
                filename TEXT NOT NULL DEFAULT '',
                mime_type TEXT NOT NULL DEFAULT '',
                page_count INTEGER NOT NULL DEFAULT 1,
                native_pages INTEGER NOT NULL DEFAULT 0,
                ocr_pages INTEGER NOT NULL DEFAULT 0,
                extracted_text TEXT NOT NULL DEFAULT '',
                chapters_json TEXT NOT NULL DEFAULT '[]',
                pages_meta_json TEXT NOT NULL DEFAULT '[]',
                chunks_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        _OCR_SCHEMA_READY_KEY = key


def serialize_streaming_job(row: dict[str, Any], *, include_text: bool = True) -> dict[str, Any]:
    def _loads(raw: Any, default: Any) -> Any:
        try:
            return json.loads(raw) if raw else default
        except Exception:
            return default

    total_b = int(row.get("total_bytes") or 0)
    recv_b = int(row.get("bytes_received") or 0)
    total_p = int(row.get("total_pages") or 0)
    proc_p = int(row.get("processed_pages") or 0)
    stage = str(row.get("stage") or "UPLOAD")

    if stage == "UPLOAD":
        pct = round(min(40.0, (recv_b / max(1, total_b)) * 40.0), 1) if total_b > 0 else 0.0
    elif stage == "VALIDATE":
        pct = 45.0
    elif stage in ("EXTRACT", "OCR"):
        page_ratio = (proc_p / max(1, total_p)) if total_p > 0 else 0.5
        pct = round(45.0 + page_ratio * 40.0, 1)
    elif stage == "INDEX":
        pct = 90.0
    elif stage == "AI_GENERATE":
        pct = 94.0
    elif stage == "VERIFY":
        pct = 98.0
    elif stage == "COMPLETE":
        pct = 100.0
    else:
        pct = 0.0

    out: dict[str, Any] = {
        "job_id": str(row["job_id"]),
        "scope": str(row.get("scope") or "scanner"),
        "classroom_id": int(row.get("classroom_id") or 0),
        "user_id": str(row.get("user_id") or ""),
        "filename": str(row.get("filename") or ""),
        "mime_type": str(row.get("mime_type") or ""),
        "total_bytes": total_b,
        "bytes_received": recv_b,
        "chunk_size": int(row.get("chunk_size") or DEFAULT_UPLOAD_CHUNK_BYTES),
        "received_chunks": _loads(row.get("received_chunks_json"), []),
        "sha256": str(row.get("sha256") or ""),
        "ocr_engine_version": str(row.get("ocr_engine_version") or OCR_ENGINE_VERSION),
        "stage": stage,
        "status": str(row.get("status") or "uploading"),
        "progress_pct": pct,
        "processed_pages": proc_p,
        "total_pages": total_p,
        "ocr_pages": int(row.get("ocr_pages") or 0),
        "native_pages": int(row.get("native_pages") or 0),
        "cache_hit": bool(int(row.get("cache_hit") or 0)),
        "document_id": int(row.get("document_id") or 0),
        "page_start": row.get("page_start"),
        "page_end": row.get("page_end"),
        "chapter_title": str(row.get("chapter_title") or ""),
        "chapters": _loads(row.get("chapters_json"), []),
        "pages_meta": _loads(row.get("pages_meta_json"), []),
        "analysis": _loads(row.get("analysis_json"), {}),
        "error_message": str(row.get("error_message") or ""),
        "stage_history": _loads(row.get("stage_history_json"), []),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }
    if include_text:
        out["extracted_text"] = str(row.get("extracted_text") or "")
        out["chunks_count"] = len(_loads(row.get("chunks_json"), []))
    return out


async def _append_job_stage(db: Any, job_id: str, stage: str, status: str, extra_sql: str = "", extra_params: tuple[Any, ...] = ()) -> None:
    row = await db.query_one("SELECT stage_history_json FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    try:
        hist = json.loads((row or {}).get("stage_history_json") or "[]")
    except Exception:
        hist = []
    if not hist or hist[-1].get("stage") != stage:
        hist.append({"stage": stage, "at": _now_iso()})
    await db.execute(
        f"UPDATE ocr_streaming_jobs SET stage = ?, status = ?, stage_history_json = ?, updated_at = ? {extra_sql} WHERE job_id = ?",
        (stage, status, json.dumps(hist), _now_iso(), *extra_params, job_id),
    )


async def init_streaming_job(
    db: Any,
    *,
    scope: str,
    classroom_id: int,
    user_id: str,
    filename: str,
    total_bytes: int,
    mime_type: str = "",
    chunk_size: int = DEFAULT_UPLOAD_CHUNK_BYTES,
    sha256: str = "",
    page_start: int | None = None,
    page_end: int | None = None,
    chapter_title: str = "",
) -> dict[str, Any]:
    await ensure_streaming_ocr_tables(db)
    safe_name = _safe_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_STREAM_EXTENSIONS:
        raise ValueError(f"Định dạng tệp '{ext or 'unknown'}' không được hỗ trợ.")
    if total_bytes <= 0:
        raise ValueError("Kích thước tệp tải lên phải lớn hơn 0 byte.")
    if total_bytes > MAX_STREAM_UPLOAD_BYTES:
        raise OverflowError(f"Tệp vượt quá giới hạn tối đa {MAX_STREAM_UPLOAD_BYTES // (1024 * 1024)} MB.")

    eff_chunk = max(65536, min(8 * 1024 * 1024, int(chunk_size or DEFAULT_UPLOAD_CHUNK_BYTES)))
    job_id = f"ocrj_{uuid.uuid4().hex[:16]}"
    part_path = _job_part_path(job_id)
    part_path.parent.mkdir(parents=True, exist_ok=True)
    # Create empty sparse/zero-byte part file on disk
    with part_path.open("wb"):
        pass

    hist = json.dumps([{"stage": "UPLOAD", "at": _now_iso()}])
    await db.execute(
        """
        INSERT INTO ocr_streaming_jobs(
            job_id, scope, classroom_id, user_id, filename, mime_type, total_bytes, bytes_received,
            chunk_size, received_chunks_json, sha256, ocr_engine_version, stage, status,
            page_start, page_end, chapter_title, stage_history_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, '[]', ?, ?, 'UPLOAD', 'uploading', ?, ?, ?, ?, ?, ?)
        """,
        (
            job_id,
            scope,
            int(classroom_id),
            user_id,
            safe_name,
            (mime_type or "").split(";")[0].strip().lower()[:120],
            int(total_bytes),
            eff_chunk,
            (sha256 or "").strip().lower()[:64],
            OCR_ENGINE_VERSION,
            page_start,
            page_end,
            (chapter_title or "").strip()[:140],
            hist,
            _now_iso(),
            _now_iso(),
        ),
    )
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    return serialize_streaming_job(dict(row))


async def stream_chunk_to_job(
    db: Any,
    *,
    job_id: str,
    chunk_index: int,
    offset: int | None,
    byte_iter: Any,
) -> dict[str, Any]:
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        raise KeyError("Không tìm thấy tác vụ tải lên.")
    if row["status"] == "cancelled":
        raise PermissionError("Tác vụ đã bị huỷ.")
    if row["status"] == "completed":
        return serialize_streaming_job(dict(row))

    chunk_size = int(row.get("chunk_size") or DEFAULT_UPLOAD_CHUNK_BYTES)
    total_bytes = int(row.get("total_bytes") or 0)
    write_offset = int(offset) if offset is not None else max(0, int(chunk_index)) * chunk_size
    if write_offset < 0 or write_offset >= MAX_STREAM_UPLOAD_BYTES:
        raise OverflowError("Vị trí chunk vượt quá giới hạn 64 MB.")

    part_path = _job_part_path(job_id)
    if not part_path.is_file():
        part_path.parent.mkdir(parents=True, exist_ok=True)
        with part_path.open("wb"):
            pass

    written = 0
    with part_path.open("r+b") as fh:
        fh.seek(write_offset)
        async for piece in byte_iter:
            if not piece:
                continue
            if write_offset + written + len(piece) > MAX_STREAM_UPLOAD_BYTES:
                raise OverflowError("Dữ liệu vượt quá giới hạn tối đa 64 MB.")
            fh.write(piece)
            written += len(piece)

    disk_size = part_path.stat().st_size
    try:
        chunks = set(json.loads(row.get("received_chunks_json") or "[]"))
    except Exception:
        chunks = set()
    chunks.add(int(chunk_index))
    new_recv = max(int(row.get("bytes_received") or 0), min(max(disk_size, write_offset + written), total_bytes or disk_size))
    await db.execute(
        "UPDATE ocr_streaming_jobs SET bytes_received = ?, received_chunks_json = ?, updated_at = ? WHERE job_id = ?",
        (new_recv, json.dumps(sorted(chunks)), _now_iso(), job_id),
    )
    updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    return serialize_streaming_job(dict(updated))


async def _lookup_cached_ocr(db: Any, sha256: str) -> dict[str, Any] | None:
    cache_key = f"{sha256}:{OCR_ENGINE_VERSION}"
    row = await db.query_one("SELECT * FROM ocr_document_cache WHERE cache_key = ?", (cache_key,))
    if row:
        return dict(row)
    jp = _cache_json_path(sha256, OCR_ENGINE_VERSION)
    if jp.is_file():
        try:
            data = json.loads(jp.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("extracted_text"):
                return data
        except Exception:
            pass
    return None


async def _store_cached_ocr(
    db: Any,
    *,
    sha256: str,
    filename: str,
    mime_type: str,
    page_count: int,
    native_pages: int,
    ocr_pages: int,
    extracted_text: str,
    chapters_json: str,
    pages_meta_json: str,
    chunks_json: str,
) -> None:
    cache_key = f"{sha256}:{OCR_ENGINE_VERSION}"
    await db.execute(
        """
        INSERT INTO ocr_document_cache(
            cache_key, sha256, ocr_engine_version, filename, mime_type, page_count,
            native_pages, ocr_pages, extracted_text, chapters_json, pages_meta_json, chunks_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(cache_key) DO UPDATE SET
            extracted_text = excluded.extracted_text,
            page_count = excluded.page_count,
            native_pages = excluded.native_pages,
            ocr_pages = excluded.ocr_pages,
            chapters_json = excluded.chapters_json,
            pages_meta_json = excluded.pages_meta_json,
            chunks_json = excluded.chunks_json
        """,
        (
            cache_key,
            sha256,
            OCR_ENGINE_VERSION,
            filename,
            mime_type,
            page_count,
            native_pages,
            ocr_pages,
            extracted_text,
            chapters_json,
            pages_meta_json,
            chunks_json,
            _now_iso(),
        ),
    )


async def _extract_pdf_hybrid_from_disk(
    db: Any,
    job_id: str,
    file_path: Path,
    ocr_callback: Callable[[bytes, str], Awaitable[str]] | None = None,
) -> dict[str, Any]:
    """
    Fast pypdf native text extraction first; ONLY OCR low-text scanned pages (<40 chars)
    in small 2-4 page batches with cooperative cancellation & durable progress updates.
    """
    import pypdf  # type: ignore

    pages_text: list[str] = []
    scanned_indices: list[int] = []
    total_pages = 0
    native_pages = 0
    ocr_pages = 0

    try:
        reader = await asyncio.to_thread(pypdf.PdfReader, str(file_path))
        total_pages = max(1, len(reader.pages))
        await db.execute(
            "UPDATE ocr_streaming_jobs SET total_pages = ?, processed_pages = 0, updated_at = ? WHERE job_id = ?",
            (total_pages, _now_iso(), job_id),
        )

        # Pass 1: Fast native text extraction in small page batches
        for start_idx in range(0, total_pages, OCR_BATCH_PAGES):
            if job_id in _CANCELLED_JOBS:
                raise asyncio.CancelledError()
            end_idx = min(total_pages, start_idx + OCR_BATCH_PAGES)

            def _extract_batch(s: int, e: int) -> list[str]:
                out_b: list[str] = []
                for pi in range(s, e):
                    try:
                        txt = reader.pages[pi].extract_text() or ""
                    except Exception:
                        txt = ""
                    out_b.append(_normalize_table_and_text_layout(txt))
                return out_b

            batch_texts = await asyncio.to_thread(_extract_batch, start_idx, end_idx)
            for rel_i, txt in enumerate(batch_texts):
                p_idx = start_idx + rel_i
                pages_text.append(txt)
                if len(txt.strip()) >= LOW_TEXT_CHAR_THRESHOLD:
                    native_pages += 1
                else:
                    scanned_indices.append(p_idx)

            await db.execute(
                "UPDATE ocr_streaming_jobs SET processed_pages = ?, native_pages = ?, updated_at = ? WHERE job_id = ?",
                (end_idx if not scanned_indices else max(0, end_idx - len(scanned_indices)), native_pages, _now_iso(), job_id),
            )
            await asyncio.sleep(0)

        # Pass 2: Selective OCR ONLY on low-text scanned pages (<40 chars) in 2-4 page batches
        if scanned_indices:
            await _append_job_stage(db, job_id, "OCR", "processing")
            for b_start in range(0, len(scanned_indices), OCR_BATCH_PAGES):
                if job_id in _CANCELLED_JOBS:
                    raise asyncio.CancelledError()
                batch_idxs = scanned_indices[b_start : b_start + OCR_BATCH_PAGES]
                for p_idx in batch_idxs:
                    if job_id in _CANCELLED_JOBS:
                        raise asyncio.CancelledError()
                    ocr_text_parts: list[str] = []
                    try:
                        def _get_page_imgs(pi: int) -> list[bytes]:
                            imgs: list[bytes] = []
                            pg_obj = reader.pages[pi]
                            for im in getattr(pg_obj, "images", []) or []:
                                data = getattr(im, "data", b"")
                                if data:
                                    imgs.append(data)
                            return imgs

                        page_imgs = await asyncio.to_thread(_get_page_imgs, p_idx)
                        for im_i, img_bytes in enumerate(page_imgs[:4]):
                            txt_piece = await asyncio.to_thread(_run_tesseract_on_image_bytes, img_bytes, "eng+vie")
                            if not txt_piece and ocr_callback is not None:
                                txt_piece = await ocr_callback(img_bytes, f"page_{p_idx+1}_{im_i}.png")
                            if txt_piece:
                                ocr_text_parts.append(txt_piece)
                    except Exception:
                        pass
                    combined_ocr = "\n".join(p for p in ocr_text_parts if p).strip()
                    if combined_ocr:
                        pages_text[p_idx] = (pages_text[p_idx] + "\n" + combined_ocr).strip() if pages_text[p_idx] else combined_ocr
                    elif not pages_text[p_idx]:
                        pages_text[p_idx] = f"[Scanned Page {p_idx + 1}: OCR queued — no embedded readable text layer]"
                    ocr_pages += 1

                done_pages = native_pages + ocr_pages
                await db.execute(
                    "UPDATE ocr_streaming_jobs SET processed_pages = ?, ocr_pages = ?, updated_at = ? WHERE job_id = ?",
                    (min(total_pages, done_pages), ocr_pages, _now_iso(), job_id),
                )
                await asyncio.sleep(0)
    except asyncio.CancelledError:
        raise
    except Exception:
        # Fallback for synthetic/non-standard PDFs (still streamed in 2MB chunks)
        pages_text, total_pages = await asyncio.to_thread(_extract_pdf_stream_fallback_from_disk, file_path)
        native_pages = sum(1 for p in pages_text if len(p.strip()) >= LOW_TEXT_CHAR_THRESHOLD)
        ocr_pages = max(0, len(pages_text) - native_pages)
        await db.execute(
            "UPDATE ocr_streaming_jobs SET total_pages = ?, processed_pages = ?, native_pages = ?, ocr_pages = ?, updated_at = ? WHERE job_id = ?",
            (total_pages, total_pages, native_pages, ocr_pages, _now_iso(), job_id),
        )

    return {
        "pages_text": pages_text,
        "total_pages": max(1, total_pages),
        "native_pages": native_pages,
        "ocr_pages": ocr_pages,
    }


async def _run_job_pipeline(
    db: Any,
    job_id: str,
    *,
    ocr_callback: Callable[[bytes, str], Awaitable[str]] | None = None,
    classroom_insert_fn: Callable[[dict[str, Any]], Awaitable[int]] | None = None,
) -> dict[str, Any]:
    _CANCELLED_JOBS.discard(job_id)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        raise KeyError("Không tìm thấy tác vụ.")
    part_path = _job_part_path(job_id)
    filename = str(row["filename"])
    declared_ct = str(row.get("mime_type") or "")

    try:
        # 1. VALIDATE
        await _append_job_stage(db, job_id, "VALIDATE", "processing")
        ok_val, mime_type, err_msg = await asyncio.to_thread(
            validate_file_header_from_disk, part_path, filename, declared_ct
        )
        if not ok_val:
            await _append_job_stage(db, job_id, "FAILED", "failed", ", error_message = ?", (err_msg,))
            updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
            return serialize_streaming_job(dict(updated))

        sha256 = await asyncio.to_thread(compute_file_sha256_streaming, part_path)
        await db.execute(
            "UPDATE ocr_streaming_jobs SET mime_type = ?, sha256 = ?, updated_at = ? WHERE job_id = ?",
            (mime_type, sha256, _now_iso(), job_id),
        )

        # 2. Check SHA-256 + OCR_ENGINE_VERSION cache
        cached = await _lookup_cached_ocr(db, sha256)
        if cached:
            await _append_job_stage(db, job_id, "INDEX", "processing")
            page_count = int(cached.get("page_count") or 1)
            extracted_text = str(cached.get("extracted_text") or "")
            chapters_json = str(cached.get("chapters_json") or "[]")
            pages_meta_json = str(cached.get("pages_meta_json") or "[]")
            chunks_json = str(cached.get("chunks_json") or "[]")
            native_pages = int(cached.get("native_pages") or page_count)
            ocr_pages = int(cached.get("ocr_pages") or 0)

            doc_id = 0
            if classroom_insert_fn is not None:
                doc_id = await classroom_insert_fn(
                    {
                        "classroom_id": int(row["classroom_id"]),
                        "user_id": str(row["user_id"]),
                        "filename": filename,
                        "mime_type": mime_type,
                        "content_hash": sha256,
                        "extracted_text": extracted_text,
                        "page_count": page_count,
                        "chunks_json": chunks_json,
                    }
                )
            await _append_job_stage(
                db,
                job_id,
                "COMPLETE",
                "completed",
                ", cache_hit = 1, total_pages = ?, processed_pages = ?, native_pages = ?, ocr_pages = ?, "
                "extracted_text = ?, chapters_json = ?, pages_meta_json = ?, chunks_json = ?, document_id = ?, error_message = ''",
                (
                    page_count,
                    page_count,
                    native_pages,
                    ocr_pages,
                    extracted_text[:120000],
                    chapters_json,
                    pages_meta_json,
                    chunks_json,
                    doc_id,
                ),
            )
            updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
            return serialize_streaming_job(dict(updated))

        # 3. EXTRACT (+ OCR if scanned PDF or image)
        await _append_job_stage(db, job_id, "EXTRACT", "processing")
        low = filename.lower()
        pages_text: list[str] = []
        total_pages = 1
        native_pages = 0
        ocr_pages = 0

        if low.endswith(".pdf"):
            pdf_res = await _extract_pdf_hybrid_from_disk(db, job_id, part_path, ocr_callback=ocr_callback)
            pages_text = pdf_res["pages_text"]
            total_pages = pdf_res["total_pages"]
            native_pages = pdf_res["native_pages"]
            ocr_pages = pdf_res["ocr_pages"]
        elif low.endswith(".docx"):
            def _read_docx() -> tuple[list[str], int]:
                try:
                    import docx  # type: ignore

                    doc = docx.Document(str(part_path))
                    paras = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
                    for tbl in getattr(doc, "tables", []):
                        for row_t in tbl.rows:
                            cells = [c.text.strip() for c in row_t.cells]
                            if any(cells):
                                paras.append(" | ".join(cells))
                    txt = _normalize_table_and_text_layout("\n".join(paras))
                    pgs = max(1, (len(paras) // 18) + 1)
                    return [txt], pgs
                except Exception:
                    with zipfile.ZipFile(part_path) as zf:
                        root = _safe_xml_fromstring_bytes(zf.read("word/document.xml"))
                        parts = [el.text for el in root.iter() if el.text and el.text.strip()]
                        return [_normalize_table_and_text_layout(" ".join(parts))], 1

            pages_text, total_pages = await asyncio.to_thread(_read_docx)
            native_pages = total_pages
        elif low.endswith(".pptx"):
            def _read_pptx() -> tuple[list[str], int]:
                slides: list[str] = []
                with zipfile.ZipFile(part_path) as zf:
                    slide_names = sorted(
                        [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                        key=lambda s: int(re.findall(r"\d+", s)[0]),
                    )
                    for sname in slide_names:
                        root = _safe_xml_fromstring_bytes(zf.read(sname))
                        parts = [el.text.strip() for el in root.iter() if el.text and el.text.strip()]
                        if parts:
                            slides.append(_normalize_table_and_text_layout(" ".join(parts)))
                return slides or [""], max(1, len(slides))

            pages_text, total_pages = await asyncio.to_thread(_read_pptx)
            native_pages = total_pages
        elif low.endswith((".png", ".jpg", ".jpeg", ".webp")):
            await _append_job_stage(db, job_id, "OCR", "processing")
            img_bytes = await asyncio.to_thread(part_path.read_bytes)
            txt = await asyncio.to_thread(_run_tesseract_on_image_bytes, img_bytes, "eng+vie")
            if not txt and ocr_callback is not None:
                txt = await ocr_callback(img_bytes, filename)
            pages_text = [txt or ""]
            total_pages = 1
            ocr_pages = 1
        else:
            def _read_txt() -> str:
                with part_path.open("rb") as fh:
                    raw = fh.read(2 * 1024 * 1024)
                return _normalize_table_and_text_layout(raw.decode("utf-8", errors="ignore"))

            pages_text = [await asyncio.to_thread(_read_txt)]
            total_pages = 1
            native_pages = 1

        if job_id in _CANCELLED_JOBS:
            raise asyncio.CancelledError()

        # 4. INDEX
        await _append_job_stage(db, job_id, "INDEX", "processing")
        pages_meta: list[dict[str, Any]] = []
        for idx_p, pt in enumerate(pages_text, start=1):
            pages_meta.append(
                {
                    "page": idx_p,
                    "char_count": len(pt.strip()),
                    "is_scanned": len(pt.strip()) < LOW_TEXT_CHAR_THRESHOLD,
                    "preview": pt.strip()[:260],
                }
            )
        chapters = _detect_chapters_from_pages(pages_meta)
        chunks = _build_chunks_from_pages(pages_text, chapters, max_chunks=800)
        full_text = "\n\n".join(
            f"--- Page {i + 1} ---\n{pt}" if len(pages_text) > 1 else pt
            for i, pt in enumerate(pages_text)
            if pt.strip()
        ).strip()
        if not full_text:
            full_text = f"[{filename}] Đã xử lý {total_pages} trang."

        extracted_capped = full_text[:120000]
        chapters_json = json.dumps(chapters, ensure_ascii=False)
        pages_meta_json = json.dumps(pages_meta[:400], ensure_ascii=False)
        chunks_json = json.dumps(chunks, ensure_ascii=False)

        await _store_cached_ocr(
            db,
            sha256=sha256,
            filename=filename,
            mime_type=mime_type,
            page_count=total_pages,
            native_pages=native_pages,
            ocr_pages=ocr_pages,
            extracted_text=extracted_capped,
            chapters_json=chapters_json,
            pages_meta_json=pages_meta_json,
            chunks_json=chunks_json,
        )

        doc_id = 0
        if classroom_insert_fn is not None:
            doc_id = await classroom_insert_fn(
                {
                    "classroom_id": int(row["classroom_id"]),
                    "user_id": str(row["user_id"]),
                    "filename": filename,
                    "mime_type": mime_type,
                    "content_hash": sha256,
                    "extracted_text": extracted_capped,
                    "page_count": total_pages,
                    "chunks_json": chunks_json,
                }
            )

        await _append_job_stage(
            db,
            job_id,
            "COMPLETE",
            "completed",
            ", cache_hit = 0, total_pages = ?, processed_pages = ?, native_pages = ?, ocr_pages = ?, "
            "extracted_text = ?, chapters_json = ?, pages_meta_json = ?, chunks_json = ?, document_id = ?, error_message = ''",
            (
                total_pages,
                total_pages,
                native_pages,
                ocr_pages,
                extracted_capped,
                chapters_json,
                pages_meta_json,
                chunks_json,
                doc_id,
            ),
        )
        updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
        return serialize_streaming_job(dict(updated))
    except asyncio.CancelledError:
        await _append_job_stage(db, job_id, "CANCELLED", "cancelled", ", error_message = ?", ("Người dùng đã huỷ tác vụ.",))
        updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
        return serialize_streaming_job(dict(updated))
    except Exception as exc:
        await _append_job_stage(db, job_id, "FAILED", "failed", ", error_message = ?", (str(exc)[:300],))
        updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
        return serialize_streaming_job(dict(updated))


async def complete_streaming_job(
    db: Any,
    *,
    job_id: str,
    wait: bool = False,
    ocr_callback: Callable[[bytes, str], Awaitable[str]] | None = None,
    classroom_insert_fn: Callable[[dict[str, Any]], Awaitable[int]] | None = None,
) -> dict[str, Any]:
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        raise KeyError("Không tìm thấy tác vụ tải lên.")
    if row["status"] == "cancelled":
        raise PermissionError("Tác vụ đã bị huỷ. Vui lòng Thử lại (Retry) trước khi hoàn tất.")
    if row["status"] == "completed":
        return serialize_streaming_job(dict(row))

    part_path = _job_part_path(job_id)
    if not part_path.is_file() or part_path.stat().st_size <= 0:
        raise ValueError("Chưa có dữ liệu chunk nào được tải lên.")

    if wait:
        return await _run_job_pipeline(
            db,
            job_id,
            ocr_callback=ocr_callback,
            classroom_insert_fn=classroom_insert_fn,
        )

    existing = _ACTIVE_OCR_TASKS.get(job_id)
    if existing is None or existing.done():
        await _append_job_stage(db, job_id, "VALIDATE", "processing")
        task = asyncio.create_task(
            _run_job_pipeline(
                db,
                job_id,
                ocr_callback=ocr_callback,
                classroom_insert_fn=classroom_insert_fn,
            )
        )
        _ACTIVE_OCR_TASKS[job_id] = task

        def _cleanup(_t: asyncio.Task[Any]) -> None:
            _ACTIVE_OCR_TASKS.pop(job_id, None)

        task.add_done_callback(_cleanup)
    updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    return serialize_streaming_job(dict(updated))


async def cancel_streaming_job(db: Any, *, job_id: str) -> dict[str, Any]:
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        raise KeyError("Không tìm thấy tác vụ.")
    _CANCELLED_JOBS.add(job_id)
    task = _ACTIVE_OCR_TASKS.get(job_id)
    if task is not None and not task.done():
        task.cancel()
        try:
            await asyncio.sleep(0)
        except Exception:
            pass
    await _append_job_stage(db, job_id, "CANCELLED", "cancelled", ", error_message = ?", ("Đã huỷ theo yêu cầu người dùng.",))
    updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    return serialize_streaming_job(dict(updated))


async def retry_streaming_job(
    db: Any,
    *,
    job_id: str,
    wait: bool = False,
    ocr_callback: Callable[[bytes, str], Awaitable[str]] | None = None,
    classroom_insert_fn: Callable[[dict[str, Any]], Awaitable[int]] | None = None,
) -> dict[str, Any]:
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        raise KeyError("Không tìm thấy tác vụ.")
    _CANCELLED_JOBS.discard(job_id)

    part_path = _job_part_path(job_id)
    total_bytes = int(row.get("total_bytes") or 0)
    bytes_received = int(row.get("bytes_received") or 0)
    disk_size = part_path.stat().st_size if part_path.is_file() else 0

    # If upload was incomplete, resume at UPLOAD stage cleanly preserving bytes_received
    if disk_size <= 0 or (total_bytes > 0 and bytes_received < total_bytes):
        await _append_job_stage(db, job_id, "UPLOAD", "uploading", ", error_message = ''", ())
        updated = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
        return serialize_streaming_job(dict(updated))

    return await complete_streaming_job(
        db,
        job_id=job_id,
        wait=wait,
        ocr_callback=ocr_callback,
        classroom_insert_fn=classroom_insert_fn,
    )


def filter_chunks_by_range(
    chunks: list[dict[str, Any]],
    *,
    page_start: int | None = None,
    page_end: int | None = None,
    chapter_title: str = "",
) -> list[dict[str, Any]]:
    if not chunks:
        return []
    out = list(chunks)
    if page_start is not None or page_end is not None:
        ps = max(1, int(page_start or 1))
        pe = int(page_end) if page_end is not None else 10**9
        if pe < ps:
            ps, pe = pe, ps
        ranged = [c for c in out if ps <= int(c.get("page") or 1) <= pe]
        if ranged:
            out = ranged
    ct = (chapter_title or "").strip().lower()
    if ct:
        ch_matched = [c for c in out if ct in str(c.get("chapter") or "").lower()]
        if ch_matched:
            out = ch_matched
    return out


async def get_streaming_job(db: Any, job_id: str, *, include_text: bool = True) -> dict[str, Any] | None:
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT * FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        return None
    return serialize_streaming_job(dict(row), include_text=include_text)


async def record_job_ai_stages(db: Any, job_id: str, stages: tuple[str, ...] = ("AI_GENERATE", "VERIFY", "COMPLETE")) -> None:
    if not job_id:
        return
    await ensure_streaming_ocr_tables(db)
    row = await db.query_one("SELECT job_id FROM ocr_streaming_jobs WHERE job_id = ?", (job_id,))
    if not row:
        return
    for st in stages:
        final_status = "completed" if st == "COMPLETE" else "processing"
        await _append_job_stage(db, job_id, st, final_status)


async def iter_request_chunk_bytes(request: Any):
    """Yield incoming chunk bytes from raw body stream or multipart UploadFile without buffering 36MB in RAM."""
    ct = str(request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in ct:
        form = await request.form()
        up = form.get("file") or form.get("chunk")
        if up is not None and hasattr(up, "read"):
            while True:
                piece = await up.read(262144)
                if not piece:
                    break
                yield piece
            return
    async for piece in request.stream():
        if piece:
            yield piece


def reset_ocr_schema_cache_for_tests() -> None:
    global _OCR_SCHEMA_READY_KEY
    _OCR_SCHEMA_READY_KEY = None
    _CANCELLED_JOBS.clear()
    for t in list(_ACTIVE_OCR_TASKS.values()):
        if not t.done():
            t.cancel()
    _ACTIVE_OCR_TASKS.clear()

