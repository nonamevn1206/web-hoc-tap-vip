"""
Zopalish Wave 1C — 10-Point Automatic Examination Publishing Gate & Forensic Fingerprinting.

Validates every exam before publishing or during catalog audits across 10 deterministic gates:
  1. unique_signature         - Zero exact ordered/unordered signature duplication vs published catalog
  2. low_cross_exam_overlap   - Pairwise Jaccard stem overlap (<0.50 clean, <0.80 hard gate)
  3. official_count_match     - Exact question_count == len(parsed_questions) & blueprint count match
  4. section_structure_valid  - Valid section/part/task structure & non-repetitive internal stems
  5. media_integrity          - Listening audio/transcript/recordings + TOEIC P1 unique photo / P2 zero photo
  6. answer_key_valid         - Valid MCQ option/answer/correct_index or Writing/Speaking prompt/rubric
  7. text_quality             - Bilingual explanation_vi / rubric + sanitized text (no [Aptis ...], 'word .')
  8. track_separation         - Explicit track/variant separation (Academic/GT, L&R/S&W, Cambridge levels)
  9. truthful_completeness_tier - Honest tier: full_exam / skill_component / mini_test / part_practice
 10. truthful_title_alignment - Zero misleading Full Mock / Complete Paper / Official claims on partial sets
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
WEB_PORTAL_DIR = PROJECT_ROOT / "web_portal"

DEFAULT_DB_PATHS: dict[str, Path] = {
    "omni_english.db": DATA_DIR / "omni_english.db",
    "ultra_exam_bank.sqlite": DATA_DIR / "ultra_exam_bank.sqlite",
    "aptis_practice.sqlite": DATA_DIR / "aptis_practice.sqlite",
}

LEGACY_EXCLUDED_IDS: frozenset[int] = frozenset({
    178, 179, 180, 181, 216, 217, 218, 219, 220,
    367, 368, 369, 370, 376, 377, 378, 379,
})

# Historical test-referenced IDs preserved as canonical representatives when belonging to duplicate groups.
TEST_REFERENCED_CANONICAL_IDS: frozenset[int] = frozenset({
    15, 23, 214, 215,
    100001, 100002, 100023, 100026, 100201, 100202,
    300001, 300013, 300119, 300160, 400132,
})

OFFICIAL_MOCK_TARGETS: dict[str, int] = {
    "IELTS": 250,
    "TOEIC": 250,
    "APTIS": 250,
    "CAMBRIDGE_A2_KEY": 50,
}

# Bracket tags injected during legacy authoring (never strip numeric cloze markers like [1] or [2]).
_BRACKET_TAG_RE = re.compile(
    r"\[(?:"
    r"Aptis|IELTS|TOEIC|Cambridge|Grammar|Vocab|Vocabulary|Reading|"
    r"Academic\s+Reading|Writing|Speaking|Listening|Part\s*\d+|"
    r"Pre-A\d|A\d\s+(?:Key|Movers|Flyers)|B\d\s+Preliminary|Tuyển\s+sinh"
    r")[^\]]*\]\s*",
    re.IGNORECASE,
)
_SCR_TAG_RE = re.compile(
    r"(?:\(\s*)?\b(?:Scr|Screen)\s*\d+(?:\.\d+)?\b(?:\s*\))?[:\s-]*",
    re.IGNORECASE,
)
_LEADING_QNUM_RE = re.compile(r"^\s*(?:Q\s*\d+\s*[:.)-]|\d+\s*\.)\s*", re.IGNORECASE)
_SPACE_BEFORE_PUNCT_RE = re.compile(r"([A-Za-z0-9\)\"'\]\u00C0-\u024F\u1E00-\u1EFF])\s+([.,!?;:])")
_MULTI_WS_RE = re.compile(r"[ \t]{2,}")
_ALL_WS_RE = re.compile(r"\s+")

_OFFICIAL_BRAND_RE = re.compile(r"\bOfficial\s+(TOEIC|IELTS|Cambridge|Aptis)\b", re.IGNORECASE)
_APTIS_OFFICIAL_RE = re.compile(r"\bAptis\s+ESOL\s+Official\b", re.IGNORECASE)
_GENERIC_OFFICIAL_RE = re.compile(r"\bOfficial\b", re.IGNORECASE)

_MISLEADING_FULL_TITLE_RE = re.compile(
    r"\b(?:"
    r"Full\s+Mock|Complete\s+Multi-Skill\s+Paper|Complete\s+Full\s+Paper|"
    r"Complete\s+Workplace\s+Paper|Authentic\s+L\+R\s+Suite|Authentic\s+4-Section\s+Set|"
    r"Full\s+Paper|Full\s+Simulation|Full\s+Test|Full\s+Practice|Official"
    r")\b",
    re.IGNORECASE,
)

APTIS_VOCAB_TASKS: tuple[str, ...] = (
    "Task 1: Word Synonyms",
    "Task 2: Word Definitions",
    "Task 3: Sentence Completion",
    "Task 4: Word Collocations",
    "Task 5: Contextual Pairs",
)


def sanitize_exam_text(value: Any) -> str:
    """Clean internal bracket tags, Scr markers, 'Official' brand claims, and space-before-punctuation defects."""
    if not isinstance(value, str):
        return "" if value is None else str(value)
    if not value.strip():
        return value
    text = _BRACKET_TAG_RE.sub("", value)
    text = _SCR_TAG_RE.sub(" ", text)
    text = _OFFICIAL_BRAND_RE.sub(r"\1 Practice", text)
    text = _APTIS_OFFICIAL_RE.sub("Aptis ESOL Practice", text)
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1\2", text)
    lines = [_MULTI_WS_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"^(\d+\.)\s+", r"\1 ", cleaned)
    return cleaned


def normalize_stem(text: str) -> str:
    """Produce a canonical lowercase stem for hashing and pairwise Jaccard similarity."""
    cleaned = sanitize_exam_text(text)
    cleaned = _LEADING_QNUM_RE.sub("", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1\2", cleaned)
    cleaned = _ALL_WS_RE.sub(" ", cleaned).strip().lower()
    return cleaned


def extract_question_stems(content: dict[str, Any], questions: list[Any]) -> list[str]:
    """Extract normalized stems from questions_json, falling back to content_json prompt for 0-question tasks."""
    stems: list[str] = []
    if isinstance(questions, list):
        for q in questions:
            if not isinstance(q, dict):
                continue
            raw = (
                q.get("question")
                or q.get("prompt")
                or q.get("stem")
                or q.get("text")
                or q.get("title")
                or ""
            )
            if not raw and isinstance(q.get("jumbled_sentences"), list):
                raw = " ".join(str(x) for x in q["jumbled_sentences"])
            stems.append(normalize_stem(str(raw)))
    if not stems and isinstance(content, dict):
        raw = content.get("prompt") or content.get("prompt_en") or ""
        if not raw and isinstance(content.get("prompts"), list):
            raw = " ".join(str(x) for x in content["prompts"])
        if raw:
            stems.append(normalize_stem(str(raw)))
    return stems


def _sha256_hex(parts: list[str]) -> str:
    if not parts:
        return ""
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def extract_question_items(content: dict[str, Any], questions: list[Any]) -> list[tuple[str, tuple[str, ...]]]:
    """Extract normalized (stem, sorted_options) pairs to distinguish genuine unique items from padded clones."""
    items: list[tuple[str, tuple[str, ...]]] = []
    if isinstance(questions, list):
        for q in questions:
            if not isinstance(q, dict):
                continue
            raw = (
                q.get("question")
                or q.get("prompt")
                or q.get("stem")
                or q.get("text")
                or q.get("title")
                or ""
            )
            if not raw and isinstance(q.get("jumbled_sentences"), list):
                raw = " ".join(str(x) for x in q["jumbled_sentences"])
            opts = tuple(
                sorted(
                    normalize_stem(str(o))
                    for o in (q.get("options") or q.get("choices") or [])
                    if str(o).strip()
                )
            )
            items.append((normalize_stem(str(raw)), opts))
    if not items and isinstance(content, dict):
        raw = content.get("prompt") or content.get("prompt_en") or ""
        if not raw and isinstance(content.get("prompts"), list):
            raw = " ".join(str(x) for x in content["prompts"])
        if raw:
            items.append((normalize_stem(str(raw)), ()))
    return items


def compute_exam_fingerprints(content: dict[str, Any], questions: list[Any]) -> dict[str, Any]:
    """Compute ordered/unordered stem SHA-256, passage/transcript, image, and audio hashes."""
    stems = extract_question_stems(content, questions)
    items = extract_question_items(content, questions)
    non_empty_stems = [s for s in stems if s]
    non_empty_items = [it for it in items if it[0] or it[1]]
    ordered_sig = _sha256_hex(non_empty_stems)
    unordered_sig = _sha256_hex(sorted(non_empty_stems))

    passage_parts: list[str] = []
    for k in ("passage", "text", "article", "prompt", "prompt_en"):
        if isinstance(content.get(k), str) and content[k].strip():
            passage_parts.append(normalize_stem(content[k]))
    if isinstance(content.get("paragraphs"), list):
        for p in content["paragraphs"]:
            if isinstance(p, dict) and p.get("text"):
                passage_parts.append(normalize_stem(str(p["text"])))
            elif isinstance(p, str) and p.strip():
                passage_parts.append(normalize_stem(p))
    for k in ("transcript", "audio_script", "segments", "recordings"):
        val = content.get(k)
        if isinstance(val, list):
            for seg in val:
                if isinstance(seg, dict):
                    txt = seg.get("text") or seg.get("transcript") or ""
                    if txt:
                        passage_parts.append(normalize_stem(str(txt)))
                elif isinstance(seg, str) and seg.strip():
                    passage_parts.append(normalize_stem(seg))
        elif isinstance(val, str) and val.strip():
            passage_parts.append(normalize_stem(val))
    passage_sig = _sha256_hex(passage_parts)

    img_urls: list[str] = []
    audio_urls: list[str] = []
    for k in ("image_url", "image", "storyboard_url"):
        if isinstance(content.get(k), str) and content[k].strip():
            img_urls.append(content[k].strip().lower())
    if isinstance(content.get("photos"), list):
        for ph in content["photos"]:
            if isinstance(ph, dict) and ph.get("url"):
                img_urls.append(str(ph["url"]).strip().lower())
            elif isinstance(ph, str) and ph.strip():
                img_urls.append(ph.strip().lower())
    for k in ("audio_url", "audio"):
        if isinstance(content.get(k), str) and content[k].strip():
            audio_urls.append(content[k].strip().lower())
    for k in ("recordings", "transcript", "segments"):
        val = content.get(k)
        if isinstance(val, list):
            for seg in val:
                if isinstance(seg, dict):
                    u = str(seg.get("url") or seg.get("audio_url") or "").strip().lower()
                    if u:
                        audio_urls.append(u)

    if isinstance(questions, list):
        for q in questions:
            if not isinstance(q, dict):
                continue
            for k in ("image_url", "image", "storyboard_url"):
                if isinstance(q.get(k), str) and q[k].strip():
                    img_urls.append(q[k].strip().lower())
            if isinstance(q.get("image_urls"), list):
                for u in q["image_urls"]:
                    if isinstance(u, str) and u.strip():
                        img_urls.append(u.strip().lower())
            if isinstance(q.get("photos"), list):
                for ph in q["photos"]:
                    if isinstance(ph, dict) and ph.get("url"):
                        img_urls.append(str(ph["url"]).strip().lower())
                    elif isinstance(ph, str) and ph.strip():
                        img_urls.append(ph.strip().lower())
            for k in ("audio_url", "audio"):
                if isinstance(q.get(k), str) and q[k].strip():
                    audio_urls.append(q[k].strip().lower())

    return {
        "ordered_sig": ordered_sig,
        "unordered_sig": unordered_sig,
        "passage_sig": passage_sig,
        "image_sig": _sha256_hex(sorted(set(img_urls))),
        "audio_sig": _sha256_hex(sorted(set(audio_urls))),
        "stem_set": frozenset(non_empty_stems),
        "unique_stem_count": len(set(non_empty_stems)),
        "unique_item_count": len(set(non_empty_items)),
        "image_urls": img_urls,
        "audio_urls": audio_urls,
    }


def infer_exam_variant(exam_type: str, skill: str, title: str, slug: str, content: dict[str, Any]) -> str:
    """Infer canonical track/variant slug so Academic/GT, TOEIC L&R/S&W, and Cambridge levels stay cleanly separated."""
    et = exam_type.strip().upper()
    sk = skill.strip().lower()
    tl = title.lower()
    sl = slug.lower()
    raw = str(content.get("variant") or content.get("exam_variant") or "").strip().lower()

    if et == "IELTS":
        if raw in ("academic", "general-training"):
            return raw
        if "general" in tl or "general-training" in sl or "-gt-" in sl:
            return "general-training"
        return "academic"
    if et == "TOEIC":
        if raw in ("listening-reading", "speaking-writing", "bridge"):
            return raw
        if sk in ("speaking", "writing"):
            return "speaking-writing"
        if "bridge" in tl or "bridge" in sl:
            return "bridge"
        return "listening-reading"
    if et == "CAMBRIDGE":
        if raw in ("pre-a1-starters", "a1-movers", "a2-flyers", "a2-key", "a2-key-schools", "b1-preliminary"):
            return raw
        if "starter" in tl or "starter" in sl:
            return "pre-a1-starters"
        if "mover" in tl or "mover" in sl:
            return "a1-movers"
        if "flyer" in tl or "flyer" in sl:
            return "a2-flyers"
        if "preliminary" in tl or "pet" in tl or "b1" in sl:
            return "b1-preliminary"
        if "for schools" in tl or "schools" in sl:
            return "a2-key-schools"
        return "a2-key"
    if et == "APTIS":
        if raw:
            return raw
        if "foundation" in tl or "a1" in sl:
            return "aptis-a1"
        if "elementary" in tl or "a2" in sl:
            return "aptis-a2"
        if "intermediate" in tl or "b1" in sl:
            return "aptis-b1"
        return "aptis-general"
    if et == "SCHOOL":
        if raw:
            return raw
        if "lớp 10" in tl or "grade 10" in tl or "g10" in sl:
            return "grade-10"
        if "hsg" in tl or "specialized" in tl:
            return "hsg-10-12"
        return "thptqg"
    return raw or "standard"


def classify_completeness_tier(
    exam_type: str,
    skill: str,
    title: str,
    content: dict[str, Any],
    questions: list[Any],
    variant: str = "",
) -> str:
    """
    Truthfully classify completeness_tier without ever inflating abbreviated sets to full_exam:
      - full_exam:       Genuine official-length multi-skill/mock papers (IELTS L+R >= 80Q, TOEIC L&R >= 200Q,
                         THPTQG/Grade10 >= 40Q with >= 35 unique stems, Cambridge complete paper >= 55/70/30Q).
      - skill_component: Complete single-skill official test (IELTS R/L >= 35Q, Writing 2 tasks, Speaking >= 3 parts;
                         TOEIC Speaking 11 tasks / Writing 8 tasks / L or R >= 90Q;
                         Aptis G&V 50Q, Reading >= 20Q, Listening >= 20Q, Writing >= 4 parts, Speaking >= 4 parts;
                         Cambridge A2 Key Listening >= 25Q / R&W >= 30Q / Speaking >= 2 parts).
      - mini_test:       Multi-part or multi-skill abbreviated practice (10-39Q or 4-39Q mixed_full).
      - part_practice:   Single-part or micro drill (< 10Q single skill, or 0-question single prompt).
    """
    et = exam_type.strip().upper()
    sk = skill.strip().lower()
    q_count = len(questions) if isinstance(questions, list) else 0
    items = extract_question_items(content, questions if isinstance(questions, list) else [])
    unique_items = len({it for it in items if it[0] or it[1]})
    effective_q = min(q_count, unique_items) if q_count >= 15 and unique_items > 0 else q_count
    eff_var = variant or infer_exam_variant(et, sk, title, "", content)

    if et == "IELTS":
        if sk == "mixed_full":
            return "full_exam" if effective_q >= 80 else "mini_test"
        if sk in ("reading", "listening"):
            if effective_q >= 35:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk == "writing":
            if q_count == 2:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk == "speaking":
            if q_count >= 3:
                return "skill_component"
            return "part_practice"

    if et == "TOEIC":
        if sk == "mixed_full":
            return "full_exam" if effective_q >= 200 else "mini_test"
        if sk in ("listening", "reading"):
            if effective_q >= 90:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk == "speaking":
            return "skill_component" if q_count >= 11 else ("mini_test" if q_count >= 4 else "part_practice")
        if sk == "writing":
            return "skill_component" if q_count >= 8 else ("mini_test" if q_count >= 4 else "part_practice")

    if et == "APTIS":
        if sk == "mixed_full":
            return "full_exam" if effective_q >= 100 else "mini_test"
        if sk == "grammar_vocab":
            if effective_q >= 50:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk in ("reading", "listening"):
            if effective_q >= 20:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk in ("writing", "speaking"):
            return "skill_component" if q_count >= 4 else "part_practice"

    if et == "CAMBRIDGE":
        if sk == "mixed_full":
            min_full = 70 if eff_var == "b1-preliminary" else (30 if eff_var in ("pre-a1-starters", "a1-movers", "a2-flyers") else 55)
            return "full_exam" if effective_q >= min_full else "mini_test"
        if sk == "listening":
            if effective_q >= 25:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk == "reading_writing":
            if effective_q >= 30:
                return "skill_component"
            return "mini_test" if effective_q >= 10 else "part_practice"
        if sk == "speaking":
            return "skill_component" if q_count >= 2 else "part_practice"
        if sk == "reading":
            return "skill_component" if effective_q >= 30 else ("mini_test" if effective_q >= 10 else "part_practice")

    if et == "SCHOOL":
        if effective_q >= 40 and unique_items >= 35:
            return "full_exam"
        if effective_q >= 30 and unique_items >= 25:
            return "skill_component"
        return "mini_test" if effective_q >= 10 else "part_practice"

    if effective_q >= 40:
        return "skill_component"
    return "mini_test" if effective_q >= 10 else "part_practice"


TAXONOMY_LABELS_VI: dict[str, str] = {
    "full_mock": "Thi thử toàn phần (Full Mock)",
    "section_practice": "Luyện từng kỹ năng / phần (Section Practice)",
    "official_sample": "Đề mẫu chuẩn hóa (Official Sample)",
    "original_mock": "Đề mô phỏng biên soạn gốc (Original Mock)",
}


def classify_exam_taxonomy(
    exam_type: str,
    skill: str,
    title: str,
    content: dict[str, Any],
    questions: list[Any],
    variant: str = "",
    completeness_tier: str = "",
) -> str:
    """
    Classify an exam cleanly into one of 4 canonical V24 taxonomies:
      - official_sample: explicitly verified official/authorized sample set
      - full_mock:       full-length multi-skill/mock paper (completeness_tier == 'full_exam')
      - original_mock:   original Zopalish multi-part mock / source-grounded mock
      - section_practice: single-skill component, part practice, or targeted drill
    """
    cj = content if isinstance(content, dict) else {}
    explicit = str(cj.get("exam_taxonomy") or "").strip().lower()
    if explicit in TAXONOMY_LABELS_VI:
        return explicit

    prov = str(cj.get("source_provenance") or cj.get("source") or "").lower()
    gen_mode = str(cj.get("generation_mode") or cj.get("mode") or "").lower()
    if cj.get("is_official_sample") is True or gen_mode == "authorized_import" or "official sample" in prov:
        return "official_sample"

    tier = completeness_tier or classify_completeness_tier(exam_type, skill, title, cj, questions, variant=variant)
    if tier == "full_exam":
        return "full_mock"

    sk = (skill or "").strip().lower()
    if gen_mode == "source_grounded_mock" or cj.get("is_original_mock") is True or (sk == "mixed_full" and tier == "mini_test"):
        return "original_mock"

    return "section_practice"


def align_truthful_title(
    exam_type: str,
    skill: str,
    title: str,
    tier: str,
    q_count: int,
    unique_items: int,
    variant: str = "",
) -> str:
    """Rewrite misleading 'Full Mock' / 'Complete Paper' / 'Authentic L+R Suite' / 'Official' titles truthfully."""
    et = exam_type.strip().upper()
    sk = skill.strip().lower()
    cleaned = sanitize_exam_text(title)
    cleaned = _GENERIC_OFFICIAL_RE.sub("Practice", cleaned)

    # Genuine full_exam retains its title (with Official -> Practice).
    if tier == "full_exam":
        return cleaned

    # Extract any trailing #NN / Suite NN identifier or topic suffix.
    m_num = re.search(r"#\s*(\d+)", cleaned)
    m_suite = re.search(r"Suite\s+(\d+)", cleaned, re.IGNORECASE)
    tag_num = f"#{int(m_num.group(1)):02d}" if m_num else (f"Suite {int(m_suite.group(1)):02d}" if m_suite else "")

    m_dash = re.search(r"\s[—–-]\s+(.+)$", cleaned)
    topic_tail = m_dash.group(1).strip() if m_dash else ""

    # Guard against internally padded exams (e.g. 20 unique items repeated to 40, or 11 repeated to 25)
    is_padded = q_count >= 15 and unique_items < max(8, int(q_count * 0.55))

    if et == "SCHOOL":
        if is_padded:
            if "câu gốc /" in cleaned.lower():
                return cleaned
            m_prov = re.search(r"(Sở\s+GD&ĐT\s+[^(#—–-]+|Sở\s+[^(#—–-]+)", cleaned)
            prov = m_prov.group(1).strip() if m_prov else "Tuyển Sinh Lớp 10"
            prov = re.sub(r"\s*Mini\s+Practice.*$", "", prov, flags=re.IGNORECASE).strip()
            return f"Đề Luyện Tập {prov} Mini Practice {tag_num} ({unique_items} câu gốc / {q_count} lượt)".replace("  ", " ")
        if _MISLEADING_FULL_TITLE_RE.search(cleaned):
            base = _MISLEADING_FULL_TITLE_RE.sub("Practice", cleaned)
            return f"{base} ({q_count} câu)" if "câu" not in base.lower() else base
        return cleaned

    if is_padded:
        if "câu gốc /" in cleaned.lower():
            return cleaned
        if et == "CAMBRIDGE":
            return f"A2 Key (KET) Listening Mini Practice {tag_num} ({unique_items} câu gốc / {q_count} lượt)".replace("  ", " ")
        if et == "APTIS":
            return f"Aptis Listening Mini Practice {tag_num} ({unique_items} câu gốc / {q_count} lượt)".replace("  ", " ")

    if not _MISLEADING_FULL_TITLE_RE.search(cleaned):
        if et == "APTIS" and sk == "listening" and q_count < 20 and "mini practice" not in cleaned.lower():
            prefix = "Aptis V4.3" if "v4.3" in cleaned.lower() else "Aptis"
            if "foundation" in cleaned.lower() or "elementary" in cleaned.lower() or "intermediate" in cleaned.lower():
                head = cleaned.split("·")[0].strip()
                return f"{head} · Listening Mini Practice ({q_count} câu)"
            return f"{prefix} Listening Mini Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        return cleaned

    tier_label = "Practice" if tier == "skill_component" else ("Mini Test" if sk == "mixed_full" and et == "TOEIC" else ("Part Practice" if tier == "part_practice" else "Mini Practice"))

    if et == "IELTS":
        var_label = "General Training" if variant == "general-training" else "Academic"
        if sk == "mixed_full":
            return f"IELTS {var_label} L+R Mini Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "listening":
            if tier == "skill_component":
                return f"IELTS Listening Practice {tag_num} ({q_count} câu)".replace("  ", " ")
            return f"IELTS Listening {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "reading":
            base = f"IELTS {var_label} Reading Practice {tag_num} ({q_count} câu)".replace("  ", " ")
            if topic_tail and not re.search(r"^(?:Full|Complete|Authentic)", topic_tail, re.IGNORECASE):
                return f"{base} — {topic_tail}"
            return base
        return f"IELTS {sk.title()} {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")

    if et == "TOEIC":
        if sk == "mixed_full":
            return f"TOEIC L&R Mini Test {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "listening":
            return f"TOEIC Listening Parts 1–4 {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "reading":
            return f"TOEIC Reading Parts 5–7 {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")
        return f"TOEIC {sk.title()} {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")

    if et == "CAMBRIDGE":
        label_map = {
            "pre-a1-starters": "Pre-A1 Starters",
            "a1-movers": "A1 Movers",
            "a2-flyers": "A2 Flyers",
            "a2-key": "A2 Key (KET)",
            "a2-key-schools": "A2 Key for Schools",
            "b1-preliminary": "B1 Preliminary (PET)",
        }
        cam_lbl = label_map.get(variant, "Cambridge English")
        if sk == "mixed_full":
            return f"{cam_lbl} Mini Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "listening":
            return f"{cam_lbl} Listening Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        return f"{cam_lbl} {sk.replace('_', ' & ').title()} {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")

    if et == "APTIS":
        if sk == "listening" and q_count < 20:
            return f"Aptis Listening Mini Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        if sk == "reading" and q_count < 20:
            return f"Aptis Reading Mini Practice {tag_num} ({q_count} câu)".replace("  ", " ")
        return f"Aptis {sk.replace('_', ' & ').title()} {tier_label} {tag_num} ({q_count} câu)".replace("  ", " ")

    return f"{cleaned} ({q_count} câu)"


def build_structured_recordings(content: dict[str, Any], questions: list[Any], exam_type: str, title: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Ensure Listening exams carry non-empty structured `recordings` AND structured `transcript` in content_json."""
    def _parse_num(val: Any, default: int = 1) -> int:
        if isinstance(val, int) and not isinstance(val, bool) and val > 0:
            return val
        if isinstance(val, str):
            m = re.search(r"(\d+)", val)
            if m:
                return max(1, int(m.group(1)))
        return default

    default_audio_url = str(content.get("audio_url") or "").strip()
    exam_accent = str(content.get("accent") or ("US" if exam_type.upper() == "TOEIC" else "UK"))

    def _tts_url(text: str, accent: str) -> str:
        clean = _ALL_WS_RE.sub(" ", (text or "")).strip()
        if not clean:
            return ""
        if len(clean) > 700:
            clean = clean[:697].rsplit(" ", 1)[0] + "..."
        acc = "US" if str(accent or "").strip().upper() in ("US", "EN-US") else "UK"
        return f"/api/audio/tts?{urlencode({'text': clean, 'accent': acc})}"

    recordings: list[dict[str, Any]] = []
    existing_recs = content.get("recordings")
    if isinstance(existing_recs, list) and existing_recs:
        for idx, rec in enumerate(existing_recs):
            if not isinstance(rec, dict):
                continue
            t_num = _parse_num(rec.get("task") or rec.get("part") or rec.get("number"), idx + 1)
            txt = sanitize_exam_text(str(rec.get("text") or rec.get("transcript") or ""))
            spk = str(rec.get("speaker") or f"Part {t_num}")
            url = str(rec.get("url") or rec.get("audio_url") or default_audio_url or "").strip()
            if not url and txt:
                url = _tts_url(txt, str(rec.get("accent") or exam_accent))
            r_norm = dict(rec)
            r_norm.update({
                "id": str(rec.get("id") or f"rec-{idx + 1}"),
                "task": rec.get("task") if rec.get("task") is not None else t_num,
                "number": rec.get("number") if rec.get("number") is not None else t_num,
                "title": str(rec.get("title") or f"Part {t_num} · {spk}"),
                "url": url,
                "speaker": spk,
                "text": txt,
                "transcript": str(rec.get("transcript") or txt),
            })
            recordings.append(r_norm)

    raw_tr = content.get("transcript") or content.get("audio_script") or content.get("segments")
    norm_transcript: list[dict[str, Any]] = []

    if isinstance(raw_tr, list) and raw_tr:
        grouped: OrderedDict[tuple[int, str], dict[str, Any]] = OrderedDict()
        for idx, seg in enumerate(raw_tr):
            if isinstance(seg, dict):
                spk = str(seg.get("speaker") or f"Part {idx + 1}").strip()
                seg_url = str(seg.get("audio_url") or seg.get("url") or "").strip()
                seg_text = sanitize_exam_text(str(seg.get("text") or ""))
                seg_acc = str(seg.get("accent") or exam_accent)
                sc = dict(seg)
                sc["speaker"] = spk
                sc["text"] = seg_text
                if seg_url:
                    sc["audio_url"] = seg_url
                norm_transcript.append(sc)

                has_explicit = (
                    seg.get("task") is not None
                    or seg.get("part") is not None
                    or bool(re.search(r"\b(?:part|section|track|task)\s*\d+", spk, re.IGNORECASE))
                )
                t_num = _parse_num(seg.get("task") or seg.get("part") or spk, idx + 1) if has_explicit else (idx + 1 if seg_url else _parse_num(content.get("part"), 1))
                key = (t_num, seg_url or f"__part_{t_num}")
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
                    g["texts"].append(seg_text)
            elif isinstance(seg, str) and seg.strip():
                stxt = sanitize_exam_text(seg)
                norm_transcript.append({"speaker": f"Part {idx + 1}", "text": stxt})
        if not recordings:
            for idx, g in enumerate(grouped.values()):
                combined = "\n".join(g["texts"])
                url = g["url"] or default_audio_url or _tts_url(combined, g["accent"])
                spk_label = " / ".join(g["speakers"][:2]) if g["speakers"] else f"Part {g['number']}"
                recordings.append({
                    "id": f"rec-{idx + 1}",
                    "task": g["task"],
                    "number": g["number"],
                    "title": spk_label if re.search(r"\b(?:part|section)\b", spk_label, re.IGNORECASE) else f"Part {g['number']} · {spk_label}",
                    "url": url,
                    "speaker": spk_label,
                    "text": combined,
                    "transcript": combined,
                })
    elif isinstance(raw_tr, str) and raw_tr.strip():
        stxt = sanitize_exam_text(raw_tr)
        # Split into per-part transcript entries if questions specify parts
        lines = [ln.strip() for ln in stxt.splitlines() if ln.strip()]
        if len(lines) > 1:
            for idx, ln in enumerate(lines):
                q_url = ""
                if idx < len(questions) and isinstance(questions[idx], dict):
                    q_url = str(questions[idx].get("audio_url") or questions[idx].get("audio") or "").strip()
                norm_transcript.append({
                    "speaker": f"Part {idx + 1}",
                    "text": ln,
                    "audio_url": q_url or default_audio_url or _tts_url(ln, exam_accent),
                })
        else:
            norm_transcript.append({
                "speaker": "Speaker",
                "text": stxt,
                "audio_url": default_audio_url or _tts_url(stxt, exam_accent),
            })
        if not recordings:
            for idx, seg in enumerate(norm_transcript):
                recordings.append({
                    "id": f"rec-{idx + 1}",
                    "task": idx + 1,
                    "number": idx + 1,
                    "title": seg["speaker"] if len(norm_transcript) > 1 else (title or "Listening Track 1"),
                    "url": seg.get("audio_url") or default_audio_url,
                    "speaker": seg["speaker"],
                    "text": seg["text"],
                    "transcript": seg["text"],
                })
    elif recordings:
        for r in recordings:
            norm_transcript.append({
                "speaker": r.get("speaker") or f"Part {r.get('number', 1)}",
                "text": r.get("text") or r.get("transcript") or "",
                "audio_url": r.get("url") or "",
            })

    return recordings, norm_transcript


@dataclass
class GateCheckResult:
    gate_id: int
    code: str
    passed: bool
    severity: str  # "pass", "warn", "fail"
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_id": self.gate_id,
            "code": self.code,
            "passed": self.passed,
            "severity": self.severity,
            "detail": self.detail,
        }


@dataclass
class ExamGateReport:
    exam_id: int
    db_name: str
    slug: str
    exam_type: str
    skill: str
    variant: str
    title: str
    review_state: str
    question_count: int
    unique_stem_count: int
    completeness_tier: str
    ordered_sig: str
    unordered_sig: str
    passage_sig: str
    image_sig: str
    audio_sig: str
    max_jaccard_same_type: float
    max_jaccard_peer_id: str
    checks: list[GateCheckResult] = field(default_factory=list)

    @property
    def passed_hard_gate(self) -> bool:
        return all(c.passed for c in self.checks if c.severity != "warn")

    @property
    def passed_count(self) -> int:
        return sum(1 for c in self.checks if c.passed)

    @property
    def failed_codes(self) -> list[str]:
        return [c.code for c in self.checks if not c.passed]

    def to_dict(self) -> dict[str, Any]:
        return {
            "exam_id": self.exam_id,
            "db_name": self.db_name,
            "slug": self.slug,
            "exam_type": self.exam_type,
            "skill": self.skill,
            "variant": self.variant,
            "title": self.title,
            "review_state": self.review_state,
            "question_count": self.question_count,
            "unique_stem_count": self.unique_stem_count,
            "completeness_tier": self.completeness_tier,
            "ordered_sig": self.ordered_sig,
            "unordered_sig": self.unordered_sig,
            "passage_sig": self.passage_sig,
            "image_sig": self.image_sig,
            "audio_sig": self.audio_sig,
            "max_jaccard_same_type": round(self.max_jaccard_same_type, 4),
            "max_jaccard_peer_id": self.max_jaccard_peer_id,
            "passed_hard_gate": self.passed_hard_gate,
            "passed_count": self.passed_count,
            "failed_codes": self.failed_codes,
            "checks": [c.to_dict() for c in self.checks],
        }


def _check_answer_validity(q: dict[str, Any]) -> bool:
    opts = q.get("options") or q.get("choices") or []
    if not opts:
        # Productive / open-ended / reorder item
        return bool(
            q.get("prompt")
            or q.get("question")
            or q.get("text")
            or q.get("jumbled_sentences")
            or q.get("sample_response")
            or q.get("model_answer")
        )
    cidx = q.get("correct_index")
    if isinstance(cidx, int) and not isinstance(cidx, bool) and 0 <= cidx < len(opts):
        return True
    ans = q.get("answer")
    if ans is None:
        return False
    if isinstance(ans, int) and not isinstance(ans, bool) and 0 <= ans < len(opts):
        return True
    ans_str = str(ans).strip()
    if ans_str in [str(o).strip() for o in opts]:
        return True
    if ans_str.upper() in ("A", "B", "C", "D", "E") and (ord(ans_str.upper()) - 65) < len(opts):
        return True
    return False


def evaluate_exam_gate(
    *,
    exam_id: int,
    db_name: str,
    slug: str,
    exam_type: str,
    skill: str,
    title: str,
    review_state: str,
    content: dict[str, Any],
    questions: list[Any],
    exact_sig_count: int = 1,
    max_jaccard_same_type: float = 0.0,
    max_jaccard_peer_id: str = "",
    check_assets_on_disk: bool = True,
) -> ExamGateReport:
    """Run all 10 Publishing Gate checks on a single exam row."""
    et = exam_type.strip().upper()
    sk = skill.strip().lower()
    qj = questions if isinstance(questions, list) else []
    q_count = len(qj)
    fp = compute_exam_fingerprints(content, qj)
    variant = infer_exam_variant(et, sk, title, slug, content)
    expected_tier = classify_completeness_tier(et, sk, title, content, qj, variant=variant)
    stored_tier = str(content.get("completeness_tier") or "").strip().lower()

    checks: list[GateCheckResult] = []

    # Gate 1: Zero exact duplicate signature vs published catalog
    g1_ok = exact_sig_count <= 1
    checks.append(GateCheckResult(
        1, "unique_signature", g1_ok, "pass" if g1_ok else "fail",
        "Unique stem signature" if g1_ok else f"Exact signature appears {exact_sig_count} times in active catalog",
    ))

    # Gate 2: Low cross-exam question overlap (<0.50 clean, <0.80 hard gate)
    if max_jaccard_same_type >= 0.80:
        checks.append(GateCheckResult(
            2, "low_cross_exam_overlap", False, "fail",
            f"Clone overlap Jaccard={max_jaccard_same_type:.3f} >= 0.80 with {max_jaccard_peer_id}",
        ))
    elif max_jaccard_same_type >= 0.50:
        checks.append(GateCheckResult(
            2, "low_cross_exam_overlap", True, "warn",
            f"Shared passage/item pool Jaccard={max_jaccard_same_type:.3f} (0.50-0.79) with {max_jaccard_peer_id}",
        ))
    else:
        checks.append(GateCheckResult(
            2, "low_cross_exam_overlap", True, "pass",
            f"Max same-type Jaccard={max_jaccard_same_type:.3f} (<0.50)",
        ))

    # Gate 3: Official / exact question count verification (never inflated)
    stored_qc = content.get("question_count")
    stored_off = content.get("official_q_count")
    qc_ok = (stored_qc is None or int(stored_qc) == q_count) and (stored_off is None or int(stored_off) == q_count)
    checks.append(GateCheckResult(
        3, "official_count_match", qc_ok, "pass" if qc_ok else "fail",
        f"Exact question_count={q_count}" if qc_ok else f"Count mismatch: len={q_count}, question_count={stored_qc}, official_q_count={stored_off}",
    ))

    # Gate 4: Section / part structure & internal non-repetition
    struct_err = ""
    struct_warn = ""
    if q_count == 0:
        if sk not in ("writing", "speaking") or not (content.get("prompt") or content.get("prompt_en") or content.get("prompts")):
            struct_err = "Zero questions and no writing/speaking prompt"
    elif q_count >= 15 and fp["unique_item_count"] < max(8, int(q_count * 0.55)):
        if expected_tier in ("full_exam", "skill_component"):
            struct_err = f"Internal item repetition: {fp['unique_item_count']} unique items across {q_count} slots"
        else:
            struct_warn = f"Internal item repetition disclosed: {fp['unique_item_count']} unique items across {q_count} slots"
    elif et == "APTIS" and sk == "grammar_vocab" and q_count == 50:
        g_cnt = sum(1 for q in qj if isinstance(q, dict) and "grammar" in str(q.get("part") or q.get("group") or "").lower())
        v_cnt = sum(1 for q in qj if isinstance(q, dict) and "vocab" in str(q.get("part") or q.get("group") or "").lower())
        if (g_cnt and v_cnt) and (g_cnt != 25 or v_cnt != 25):
            struct_err = f"Aptis G&V expected 25G+25V, got {g_cnt}G+{v_cnt}V"
    elif et == "TOEIC":
        for qi, q in enumerate(qj):
            if not isinstance(q, dict):
                continue
            p = str(q.get("part") or "")
            opts = q.get("options") or q.get("choices") or []
            if p == "1" and opts and len(opts) != 4:
                struct_err = f"TOEIC Part 1 Q{qi+1} has {len(opts)} options (expected 4)"
                break
            if p == "2" and opts and len(opts) != 3:
                struct_err = f"TOEIC Part 2 Q{qi+1} has {len(opts)} options (expected 3)"
                break
    g4_ok = not struct_err
    checks.append(GateCheckResult(
        4, "section_structure_valid", g4_ok,
        "fail" if struct_err else ("warn" if struct_warn else "pass"),
        struct_err or struct_warn or "Structure & task counts valid",
    ))

    # Gate 5: Complete media integrity
    media_err = ""
    is_listening_exam = ("listen" in sk or "mix" in sk or "listening" in str(content.get("renderer") or "").lower())
    if is_listening_exam:
        has_tr = bool(content.get("transcript") or content.get("audio_script") or content.get("segments") or content.get("recordings"))
        has_aud = bool(fp["audio_urls"])
        if not has_aud and not has_tr:
            media_err = "Listening exam missing both audio URL and transcript/recordings"
        elif not has_tr:
            media_err = "Listening exam missing transcript/recordings metadata"
    if not media_err and et == "TOEIC":
        p1_imgs: list[str] = []
        for qi, q in enumerate(qj):
            if not isinstance(q, dict):
                continue
            part = str(q.get("part") or "")
            img = str(q.get("image_url") or q.get("image") or "").strip()
            if img.startswith("data:image/svg") or "svg+xml" in img:
                media_err = f"Removed SVG placeholder in Q{qi+1}"
                break
            if part == "1":
                if not img:
                    media_err = f"TOEIC Part 1 Q{qi+1} missing photo"
                    break
                norm_img = img.split("?", 1)[0].lower()
                if norm_img in p1_imgs:
                    media_err = f"Duplicate Part 1 photo inside exam: {img}"
                    break
                p1_imgs.append(norm_img)
            elif part in ("2", "3", "4") and (img or q.get("image_urls") or q.get("photos")):
                media_err = f"TOEIC Part {part} Q{qi+1} must have zero photos"
                break
    if not media_err and check_assets_on_disk:
        for asset_url in fp["image_urls"] + fp["audio_urls"]:
            if asset_url.startswith("/assets/"):
                fpath = WEB_PORTAL_DIR / asset_url.split("?", 1)[0].lstrip("/")
                if not fpath.exists():
                    media_err = f"Missing local asset on disk: {asset_url}"
                    break
    g5_ok = not media_err
    checks.append(GateCheckResult(
        5, "media_integrity", g5_ok, "pass" if g5_ok else "fail",
        "Media & asset integrity verified" if g5_ok else media_err,
    ))

    # Gate 6: Answer key, scoring & option validity
    bad_ans = 0
    for q in qj:
        if isinstance(q, dict) and not _check_answer_validity(q):
            bad_ans += 1
    g6_ok = bad_ans == 0
    checks.append(GateCheckResult(
        6, "answer_key_valid", g6_ok, "pass" if g6_ok else "fail",
        "All items have valid answer keys / rubrics" if g6_ok else f"{bad_ans} questions have invalid answer key/options",
    ))

    # Gate 7: Bilingual explanation & clean sanitized text
    missing_expl = 0
    if sk not in ("writing", "speaking"):
        for q in qj:
            if isinstance(q, dict):
                opts = q.get("options") or q.get("choices") or []
                qtype = str(q.get("item_type") or q.get("type") or "").lower()
                if not opts or any(k in qtype for k in ("writing", "speaking", "essay", "open")):
                    continue
                expl = str(q.get("explanation_vi") or q.get("explanation") or "").strip()
                if not expl:
                    missing_expl += 1
    blob = json.dumps({"title": title, "c": content, "q": qj}, ensure_ascii=False)
    has_leak = bool(_BRACKET_TAG_RE.search(blob) or _SCR_TAG_RE.search(blob))
    has_punct_gap = bool(_SPACE_BEFORE_PUNCT_RE.search(title) or any(
        _SPACE_BEFORE_PUNCT_RE.search(str(q.get("question") or q.get("prompt") or ""))
        for q in qj if isinstance(q, dict)
    ))
    text_issues: list[str] = []
    if missing_expl > 0:
        text_issues.append(f"{missing_expl} questions missing explanation_vi")
    if has_leak:
        text_issues.append("internal bracket/Scr tag leakage detected")
    if has_punct_gap:
        text_issues.append("space-before-punctuation defect detected")
    g7_ok = not text_issues
    checks.append(GateCheckResult(
        7, "text_quality", g7_ok, "pass" if g7_ok else "fail",
        "Clean sanitized text & explanations" if g7_ok else "; ".join(text_issues),
    ))

    # Gate 8: Variant / track separation
    stored_var = str(content.get("variant") or content.get("exam_variant") or "").strip().lower()
    g8_ok = bool(stored_var) and stored_var == variant
    checks.append(GateCheckResult(
        8, "track_separation", g8_ok, "pass" if g8_ok else "fail",
        f"variant={stored_var}" if g8_ok else f"Missing or mismatched variant (stored={stored_var!r}, expected={variant!r})",
    ))

    # Gate 9: Truthful completeness_tier classification
    g9_ok = stored_tier == expected_tier
    checks.append(GateCheckResult(
        9, "truthful_completeness_tier", g9_ok, "pass" if g9_ok else "fail",
        f"tier={stored_tier}" if g9_ok else f"Misleading tier={stored_tier!r}, expected={expected_tier!r}",
    ))

    # Gate 10: Truthful title alignment
    title_bad = False
    if expected_tier != "full_exam" and _MISLEADING_FULL_TITLE_RE.search(title):
        title_bad = True
    if _OFFICIAL_BRAND_RE.search(title) or _APTIS_OFFICIAL_RE.search(title) or _GENERIC_OFFICIAL_RE.search(title):
        title_bad = True
    g10_ok = not title_bad
    checks.append(GateCheckResult(
        10, "truthful_title_alignment", g10_ok, "pass" if g10_ok else "fail",
        "Title aligns with tier & question count" if g10_ok else f"Misleading title for tier={expected_tier} (q={q_count}): {title}",
    ))

    return ExamGateReport(
        exam_id=exam_id,
        db_name=db_name,
        slug=slug,
        exam_type=et,
        skill=sk,
        variant=variant,
        title=title,
        review_state=review_state,
        question_count=q_count,
        unique_stem_count=fp["unique_stem_count"],
        completeness_tier=expected_tier,
        ordered_sig=fp["ordered_sig"],
        unordered_sig=fp["unordered_sig"],
        passage_sig=fp["passage_sig"],
        image_sig=fp["image_sig"],
        audio_sig=fp["audio_sig"],
        max_jaccard_same_type=max_jaccard_same_type,
        max_jaccard_peer_id=max_jaccard_peer_id,
        checks=checks,
    )


def validate_catalog(db_paths: dict[str, Path] | None = None, check_assets_on_disk: bool = True) -> list[ExamGateReport]:
    """Read-only full-catalog validation across all active rows of the 3 exam SQLite DBs."""
    paths = db_paths or DEFAULT_DB_PATHS
    records: list[dict[str, Any]] = []

    for db_name, db_path in paths.items():
        if not db_path.exists():
            continue
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            q_ids: set[int] = set()
            for qt in ("v05_quarantine", "content_quarantine"):
                if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (qt,)).fetchone():
                    for (rid,) in conn.execute(f"SELECT record_id FROM {qt} WHERE source_table='exam_sets'").fetchall():
                        if str(rid).isdigit():
                            q_ids.add(int(rid))
            for r in conn.execute("SELECT * FROM exam_sets ORDER BY id ASC").fetchall():
                d = dict(r)
                cj = json.loads(d.get("content_json") or "{}")
                qj = json.loads(d.get("questions_json") or "[]")
                rs = str(d.get("review_state") or "verified") if "review_state" in cols else "verified"
                if (
                    (db_name == "omni_english.db" and (d["id"] in LEGACY_EXCLUDED_IDS or d["id"] in q_ids))
                    or cj.get("quarantined")
                    or cj.get("quarantined_v52")
                    or rs != "verified"
                ):
                    continue
                fp = compute_exam_fingerprints(cj, qj if isinstance(qj, list) else [])
                records.append({
                    "db_name": db_name,
                    "id": int(d["id"]),
                    "slug": str(d.get("slug") or ""),
                    "exam_type": str(d.get("exam_type") or "").upper(),
                    "skill": str(d.get("skill") or "").lower(),
                    "title": str(d.get("title") or ""),
                    "review_state": rs,
                    "cj": cj,
                    "qj": qj if isinstance(qj, list) else [],
                    "fp": fp,
                })
        finally:
            conn.close()

    sig_counts: dict[str, int] = defaultdict(int)
    for rec in records:
        if rec["fp"]["ordered_sig"]:
            sig_counts[rec["fp"]["ordered_sig"]] += 1

    by_ets: dict[tuple[str, str], list[int]] = defaultdict(list)
    for idx, rec in enumerate(records):
        if rec["fp"]["stem_set"]:
            by_ets[(rec["exam_type"], rec["skill"])].append(idx)

    max_jacc: list[tuple[float, str]] = [(0.0, "") for _ in records]
    for idxs in by_ets.values():
        for a_pos in range(len(idxs)):
            i = idxs[a_pos]
            si = records[i]["fp"]["stem_set"]
            for b_pos in range(a_pos + 1, len(idxs)):
                j = idxs[b_pos]
                sj = records[j]["fp"]["stem_set"]
                inter = len(si & sj)
                if not inter:
                    continue
                jacc = inter / len(si | sj)
                if jacc > max_jacc[i][0]:
                    max_jacc[i] = (jacc, f"{records[j]['db_name']}:{records[j]['id']}")
                if jacc > max_jacc[j][0]:
                    max_jacc[j] = (jacc, f"{records[i]['db_name']}:{records[i]['id']}")

    reports: list[ExamGateReport] = []
    for idx, rec in enumerate(records):
        osig = rec["fp"]["ordered_sig"]
        mj, peer = max_jacc[idx]
        reports.append(evaluate_exam_gate(
            exam_id=rec["id"],
            db_name=rec["db_name"],
            slug=rec["slug"],
            exam_type=rec["exam_type"],
            skill=rec["skill"],
            title=rec["title"],
            review_state=rec["review_state"],
            content=rec["cj"],
            questions=rec["qj"],
            exact_sig_count=sig_counts.get(osig, 1) if osig else 1,
            max_jaccard_same_type=mj,
            max_jaccard_peer_id=peer,
            check_assets_on_disk=check_assets_on_disk,
        ))
    return reports


def gate_before_publish(
    exam_dict: dict[str, Any],
    db_paths: dict[str, Path] | None = None,
) -> ExamGateReport:
    """Validate a candidate exam payload against the active catalog before publishing."""
    paths = db_paths or DEFAULT_DB_PATHS
    cj = exam_dict.get("content") if isinstance(exam_dict.get("content"), dict) else json.loads(exam_dict.get("content_json") or "{}")
    qj = exam_dict.get("questions") if isinstance(exam_dict.get("questions"), list) else json.loads(exam_dict.get("questions_json") or "[]")
    fp = compute_exam_fingerprints(cj, qj)
    et = str(exam_dict.get("exam_type") or "").upper()
    sk = str(exam_dict.get("skill") or "").lower()
    cand_id = int(exam_dict.get("id") or 0)

    sig_count = 1
    max_j = 0.0
    peer = ""
    for db_name, db_path in paths.items():
        if not db_path.exists():
            continue
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            for r in conn.execute("SELECT id, exam_type, skill, content_json, questions_json FROM exam_sets").fetchall():
                if int(r["id"]) == cand_id:
                    continue
                rcj = json.loads(r["content_json"] or "{}")
                if rcj.get("quarantined") or rcj.get("quarantined_v52"):
                    continue
                if "review_state" in cols:
                    rs_row = conn.execute("SELECT review_state FROM exam_sets WHERE id=?", (r["id"],)).fetchone()
                    if rs_row and str(rs_row[0] or "verified") != "verified":
                        continue
                rqj = json.loads(r["questions_json"] or "[]")
                rfp = compute_exam_fingerprints(rcj, rqj if isinstance(rqj, list) else [])
                if fp["ordered_sig"] and rfp["ordered_sig"] == fp["ordered_sig"]:
                    sig_count += 1
                if str(r["exam_type"] or "").upper() == et and str(r["skill"] or "").lower() == sk:
                    if fp["stem_set"] and rfp["stem_set"]:
                        inter = len(fp["stem_set"] & rfp["stem_set"])
                        if inter:
                            j = inter / len(fp["stem_set"] | rfp["stem_set"])
                            if j > max_j:
                                max_j = j
                                peer = f"{db_name}:{r['id']}"
        finally:
            conn.close()

    return evaluate_exam_gate(
        exam_id=cand_id,
        db_name="candidate",
        slug=str(exam_dict.get("slug") or ""),
        exam_type=et,
        skill=sk,
        title=str(exam_dict.get("title") or ""),
        review_state="candidate",
        content=cj,
        questions=qj,
        exact_sig_count=sig_count,
        max_jaccard_same_type=max_j,
        max_jaccard_peer_id=peer,
    )
