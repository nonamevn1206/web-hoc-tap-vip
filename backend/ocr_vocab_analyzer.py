"""
Zopalish Intelligent OCR Text, Phrasal-Verb, Lemma & Real Dictionary Analyzer.

Extracts sentences, inflected phrasal verbs / idioms / collocations, lemmatized
tokens, and queries the real `omni_english.db` + `vocab_vi_overlay.sqlite` database
so detected vocabulary preserves context sentences, base forms, POS, IPA,
verified definitions/Vietnamese meanings, CEFR levels, and collocations.
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OCR_CACHE_DIR = PROJECT_ROOT / ".cache" / "ocr_cache"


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
