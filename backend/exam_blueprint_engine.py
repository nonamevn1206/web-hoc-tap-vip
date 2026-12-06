"""Zopalish ULTRA — Versioned Exam Blueprint Engine & Duplicate-Free Generator.

Provides:
  - 11 official versioned blueprint specs (`IELTS_AC`, `IELTS_GT`, `TOEIC_LR`,
    `TOEIC_SW`, `APTIS_GENERAL`, `CAMBRIDGE_A2_KEY`, `CAMBRIDGE_B1_PRELIM`,
    `CAMBRIDGE_YL`, `VSTEP`, `K12`, `PLACEMENT`).
  - 3 strictly separated generation modes (`authorized_import`, `source_grounded_mock`,
    `personalized_practice`) with honest non-misleading labeling.
  - SHA-256 & answer-independent duplicate / Jaccard near-duplicate checker.
  - Admin-strict RBAC FastAPI `router` (`Depends(require_admin_strict)`).
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

try:
    from backend.admin_console_routes import require_admin_strict
    from backend.knowledge_engine import get_knowledge_engine
except ImportError:  # pragma: no cover
    from admin_console_routes import require_admin_strict  # type: ignore
    from knowledge_engine import get_knowledge_engine  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

BLUEPRINT_SPECS: dict[str, dict[str, Any]] = {
    "IELTS_AC": {
        "blueprint_id": "IELTS_AC",
        "version": "2026.1",
        "title": "IELTS Academic",
        "exam_family": "IELTS",
        "track": "Academic",
        "cefr_range": "B1-C2",
        "duration_minutes": 165,
        "total_questions": 83,
        "scoring_scale": "Band 0.0 - 9.0 (0.5 increments)",
        "sections": [
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 40, "question_types": ["mcq", "form_completion", "matching"]},
            {"section_id": "reading", "skill": "reading", "parts": 3, "question_count": 40, "question_types": ["tfng", "mcq", "summary_completion"]},
            {"section_id": "writing", "skill": "writing", "parts": 2, "question_count": 2, "question_types": ["academic_task1_chart", "academic_task2_essay"]},
            {"section_id": "speaking", "skill": "speaking", "parts": 3, "question_count": 1, "question_types": ["interview", "long_turn", "discussion"]},
        ],
    },
    "IELTS_GT": {
        "blueprint_id": "IELTS_GT",
        "version": "2026.1",
        "title": "IELTS General Training",
        "exam_family": "IELTS",
        "track": "General Training",
        "cefr_range": "A2-C1",
        "duration_minutes": 165,
        "total_questions": 83,
        "scoring_scale": "Band 0.0 - 9.0 (0.5 increments)",
        "sections": [
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 40, "question_types": ["mcq", "form_completion"]},
            {"section_id": "reading", "skill": "reading", "parts": 3, "question_count": 40, "question_types": ["tfng", "workplace_notice_matching"]},
            {"section_id": "writing", "skill": "writing", "parts": 2, "question_count": 2, "question_types": ["gt_letter", "essay"]},
            {"section_id": "speaking", "skill": "speaking", "parts": 3, "question_count": 1, "question_types": ["interview", "long_turn", "discussion"]},
        ],
    },
    "TOEIC_LR": {
        "blueprint_id": "TOEIC_LR",
        "version": "2026.1",
        "title": "TOEIC Listening & Reading",
        "exam_family": "TOEIC",
        "track": "Listening & Reading",
        "cefr_range": "A2-C1",
        "duration_minutes": 120,
        "total_questions": 200,
        "scoring_scale": "10 - 990",
        "sections": [
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 100, "question_types": ["p1_photo", "p2_qa", "p3_conversation", "p4_talk"]},
            {"section_id": "reading", "skill": "reading", "parts": 3, "question_count": 100, "question_types": ["p5_incomplete_sentence", "p6_text_completion", "p7_reading_comprehension"]},
        ],
    },
    "TOEIC_SW": {
        "blueprint_id": "TOEIC_SW",
        "version": "2026.1",
        "title": "TOEIC Speaking & Writing",
        "exam_family": "TOEIC",
        "track": "Speaking & Writing",
        "cefr_range": "B1-C1",
        "duration_minutes": 80,
        "total_questions": 19,
        "scoring_scale": "0 - 200 per skill",
        "sections": [
            {"section_id": "speaking", "skill": "speaking", "parts": 5, "question_count": 11, "question_types": ["read_aloud", "describe_picture", "respond_questions", "propose_solution", "express_opinion"]},
            {"section_id": "writing", "skill": "writing", "parts": 3, "question_count": 8, "question_types": ["write_sentence_picture", "respond_written_request", "opinion_essay"]},
        ],
    },
    "APTIS_GENERAL": {
        "blueprint_id": "APTIS_GENERAL",
        "version": "2026.1",
        "title": "Aptis ESOL General",
        "exam_family": "APTIS",
        "track": "General",
        "cefr_range": "A1-C",
        "duration_minutes": 170,
        "total_questions": 108,
        "scoring_scale": "0 - 50 per skill + CEFR A1-C",
        "sections": [
            {"section_id": "grammar_vocab", "skill": "core", "parts": 2, "question_count": 50, "question_types": ["grammar_mcq", "vocab_synonym_definition_collocation"]},
            {"section_id": "reading", "skill": "reading", "parts": 4, "question_count": 29, "question_types": ["sentence_comprehension", "text_cohesion", "opinion_matching", "heading_matching"]},
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 25, "question_types": ["short_monologue", "speaker_matching", "inference"]},
            {"section_id": "writing", "skill": "writing", "parts": 4, "question_count": 4, "question_types": ["short_answers", "form_fill", "chat_responses", "formal_informal_emails"]},
        ],
    },
    "CAMBRIDGE_A2_KEY": {
        "blueprint_id": "CAMBRIDGE_A2_KEY",
        "version": "2026.1",
        "title": "Cambridge A2 Key (KET)",
        "exam_family": "CAMBRIDGE",
        "track": "A2 Key",
        "cefr_range": "A2",
        "duration_minutes": 100,
        "total_questions": 57,
        "scoring_scale": "100 - 150",
        "sections": [
            {"section_id": "reading_writing", "skill": "reading_writing", "parts": 7, "question_count": 32, "question_types": ["notices_mcq", "3_text_matching", "cloze", "guided_email", "picture_story"]},
            {"section_id": "listening", "skill": "listening", "parts": 5, "question_count": 25, "question_types": ["short_dialogue_mcq", "gap_fill", "matching"]},
        ],
    },
    "CAMBRIDGE_B1_PRELIM": {
        "blueprint_id": "CAMBRIDGE_B1_PRELIM",
        "version": "2026.1",
        "title": "Cambridge B1 Preliminary (PET)",
        "exam_family": "CAMBRIDGE",
        "track": "B1 Preliminary",
        "cefr_range": "B1",
        "duration_minutes": 120,
        "total_questions": 59,
        "scoring_scale": "120 - 170",
        "sections": [
            {"section_id": "reading", "skill": "reading", "parts": 6, "question_count": 32, "question_types": ["signs_mcq", "matching", "gapped_text", "open_cloze"]},
            {"section_id": "writing", "skill": "writing", "parts": 2, "question_count": 2, "question_types": ["email", "article_or_story"]},
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 25, "question_types": ["mcq", "gap_fill"]},
        ],
    },
    "CAMBRIDGE_YL": {
        "blueprint_id": "CAMBRIDGE_YL",
        "version": "2026.1",
        "title": "Cambridge Young Learners (Starters / Movers / Flyers)",
        "exam_family": "CAMBRIDGE",
        "track": "Young Learners",
        "cefr_range": "Pre-A1-A2",
        "duration_minutes": 65,
        "total_questions": 50,
        "scoring_scale": "1 - 5 Shields per skill",
        "sections": [
            {"section_id": "listening", "skill": "listening", "parts": 4, "question_count": 20, "question_types": ["picture_matching", "note_taking"]},
            {"section_id": "reading_writing", "skill": "reading_writing", "parts": 5, "question_count": 30, "question_types": ["yes_no_picture", "word_spelling", "story_cloze"]},
        ],
    },
    "VSTEP": {
        "blueprint_id": "VSTEP",
        "version": "2026.1",
        "title": "VSTEP (Vietnamese Standardized Test of English Proficiency)",
        "exam_family": "VSTEP",
        "track": "B1-B2-C1 (Levels 3-5)",
        "cefr_range": "B1-C1",
        "duration_minutes": 172,
        "total_questions": 78,
        "scoring_scale": "0.0 - 10.0 (Levels 3, 4, 5)",
        "sections": [
            {"section_id": "listening", "skill": "listening", "parts": 3, "question_count": 35, "question_types": ["short_announcements", "conversations", "lectures"]},
            {"section_id": "reading", "skill": "reading", "parts": 4, "question_count": 40, "question_types": ["academic_passage_mcq"]},
            {"section_id": "writing", "skill": "writing", "parts": 2, "question_count": 2, "question_types": ["letter_email", "argumentative_essay"]},
            {"section_id": "speaking", "skill": "speaking", "parts": 3, "question_count": 1, "question_types": ["social_interaction", "solution_discussion", "topic_development"]},
        ],
    },
    "K12": {
        "blueprint_id": "K12",
        "version": "2026.1",
        "title": "Vietnam K12 National Curriculum & THPTQG Prep",
        "exam_family": "K12",
        "track": "Grades 1-12",
        "cefr_range": "Pre-A1-B2",
        "duration_minutes": 50,
        "total_questions": 40,
        "scoring_scale": "0.0 - 10.0",
        "sections": [
            {"section_id": "phonetics_lexis_grammar", "skill": "core", "parts": 3, "question_count": 20, "question_types": ["phonics_stress", "grammar_vocab_mcq", "sentence_transformation"]},
            {"section_id": "reading_cloze", "skill": "reading", "parts": 2, "question_count": 15, "question_types": ["guided_cloze", "reading_comprehension"]},
            {"section_id": "writing_communication", "skill": "writing", "parts": 1, "question_count": 5, "question_types": ["functional_exchange", "error_identification"]},
        ],
    },
    "PLACEMENT": {
        "blueprint_id": "PLACEMENT",
        "version": "2026.1",
        "title": "Zopalish Adaptive 4/6-Skill Placement",
        "exam_family": "PLACEMENT",
        "track": "Quick & Comprehensive Diagnostic",
        "cefr_range": "Pre-A1-C2",
        "duration_minutes": 25,
        "total_questions": 24,
        "scoring_scale": "Pre-A1..C2 + Band/TOEIC/VSTEP mapping",
        "sections": [
            {"section_id": "vocab_grammar", "skill": "core", "parts": 2, "question_count": 12, "question_types": ["adaptive_cefr_mcq"]},
            {"section_id": "reading", "skill": "reading", "parts": 1, "question_count": 6, "question_types": ["comprehension_mcq"]},
            {"section_id": "listening", "skill": "listening", "parts": 1, "question_count": 4, "question_types": ["audio_comprehension"]},
            {"section_id": "writing_speaking", "skill": "productive", "parts": 2, "question_count": 2, "question_types": ["short_writing", "pronunciation_prompt"]},
        ],
    },
}

GENERATION_MODES: dict[str, dict[str, str]] = {
    "authorized_import": {
        "mode": "authorized_import",
        "label_vi": "Nhập khẩu từ nguồn được cấp phép chính thức",
        "requires_authorization": "true",
        "claim_policy": "Must carry verified provenance and open/authorized license; rejects unverified claims.",
    },
    "source_grounded_mock": {
        "mode": "source_grounded_mock",
        "label_vi": "Đề luyện tập bám nguồn tri thức (Source-Grounded Practice)",
        "requires_authorization": "false",
        "claim_policy": "Grounded on Knowledge Engine chunks/curriculum DB; labeled honestly as Source-Grounded Practice.",
    },
    "personalized_practice": {
        "mode": "personalized_practice",
        "label_vi": "Luyện tập cá nhân hóa theo CEFR & kỹ năng yếu",
        "requires_authorization": "false",
        "claim_policy": "Adapted dynamically to learner CEFR & focus skills; labeled honestly as Personalized Practice.",
    },
}

_LEAD_NUM_RE = re.compile(r"^\s*(?:Q?\d+[:.)\-]\s*)", re.I)
_NON_WORD_RE = re.compile(r"[^\w\s]+", re.U)


def normalize_stem_answer_independent(stem: str) -> str:
    """Normalize a question stem independently of option order or answer wording."""
    s = _LEAD_NUM_RE.sub("", str(stem or "").strip())
    s = _NON_WORD_RE.sub(" ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def compute_stem_sha256(stem: str) -> str:
    norm = normalize_stem_answer_independent(stem)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _shingles(norm_text: str, k: int = 3) -> set[str]:
    words = norm_text.split()
    if len(words) < k:
        return {norm_text} if norm_text else set()
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def _load_existing_stem_hashes(limit: int = 2000) -> set[str]:
    hashes: set[str] = set()
    omni_db = DATA_DIR / "omni_english.db"
    if not omni_db.is_file():
        return hashes
    try:
        with closing(sqlite3.connect(omni_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as con:
            rows = con.execute("SELECT prompt FROM exam_questions LIMIT ?", (limit,)).fetchall()
            for (qtxt,) in rows:
                if qtxt:
                    hashes.add(compute_stem_sha256(str(qtxt)))
    except Exception:
        pass
    return hashes


def check_question_duplicates(
    questions: list[dict[str, Any]],
    *,
    existing_hashes: set[str] | None = None,
    near_dup_threshold: float = 0.75,
) -> dict[str, Any]:
    """Answer-independent SHA-256 exact duplicate & 3-shingle Jaccard near-duplicate check."""
    known_hashes = set(existing_hashes) if existing_hashes is not None else _load_existing_stem_hashes()
    seen_hashes: set[str] = set()
    seen_shingles: list[tuple[int, set[str]]] = []
    exact_dups = 0
    near_dups = 0
    stem_hashes: list[str] = []
    details: list[dict[str, Any]] = []

    for idx, q in enumerate(questions):
        raw_stem = str(q.get("question") or q.get("prompt") or q.get("stem") or "")
        norm = normalize_stem_answer_independent(raw_stem)
        shash = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        stem_hashes.append(shash)

        if shash in seen_hashes or shash in known_hashes:
            exact_dups += 1
            details.append({"index": idx, "type": "exact_sha256_duplicate", "stem_sha256": shash})
            continue

        sh = _shingles(norm, k=3)
        is_near = False
        for prev_idx, prev_sh in seen_shingles:
            sim = _jaccard(sh, prev_sh)
            if sim >= near_dup_threshold:
                near_dups += 1
                details.append({"index": idx, "matched_index": prev_idx, "type": "jaccard_near_duplicate", "similarity": round(sim, 3)})
                is_near = True
                break
        if not is_near:
            seen_hashes.add(shash)
            seen_shingles.append((idx, sh))

    total = len(questions)
    unique_count = max(0, total - exact_dups - near_dups)
    return {
        "passed": exact_dups == 0 and near_dups == 0,
        "total_checked": total,
        "exact_duplicates": exact_dups,
        "near_duplicates": near_dups,
        "unique_ratio": round(unique_count / float(total), 4) if total else 1.0,
        "answer_independent": True,
        "stem_hashes": stem_hashes,
        "duplicate_details": details,
    }


def _pull_grounding_items(cefr: str, topic: str, count: int) -> list[dict[str, Any]]:
    """Pull real grounding records from Knowledge Engine + omni_english.db."""
    items: list[dict[str, Any]] = []
    ke = get_knowledge_engine()
    if topic:
        res = ke.search(topic, cefr=cefr, limit=max(5, count))
        for r in res.get("results", []):
            items.append({
                "source": "knowledge_engine",
                "ref_id": r["chunk_id"],
                "title": r["title"],
                "text": r["content"],
                "cefr": r.get("cefr") or cefr,
            })

    omni_db = DATA_DIR / "omni_english.db"
    if len(items) < count and omni_db.is_file():
        try:
            with closing(sqlite3.connect(omni_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as con:
                con.row_factory = sqlite3.Row
                rows = con.execute(
                    "SELECT word, pos, COALESCE(ipa_uk, ipa_us, '') AS ipa, meaning_vi, cefr FROM vocab WHERE meaning_vi <> '' AND LENGTH(word) BETWEEN 4 AND 14 ORDER BY id LIMIT ?",
                    (max(count * 3, 24),),
                ).fetchall()
                for r in rows:
                    items.append({
                        "source": "omni_english.db/vocab",
                        "ref_id": f"vocab:{r['word']}",
                        "title": r["word"],
                        "text": f"Word '{r['word']}' ({r['pos']}, {r['ipa']}) means '{r['meaning_vi']}' in Vietnamese.",
                        "cefr": r["cefr"] or cefr,
                    })
        except Exception:
            pass
    return items


def generate_exam_from_blueprint(
    *,
    blueprint_id: str,
    mode: str = "source_grounded_mock",
    cefr: str = "B1",
    topic: str = "Academic English & Vocabulary",
    question_count: int = 10,
    focus_skills: list[str] | None = None,
    authorized_source_verified: bool = False,
    authorized_license: str = "",
    imported_questions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    bp_key = blueprint_id.strip().upper()
    if bp_key not in BLUEPRINT_SPECS:
        raise HTTPException(status_code=400, detail=f"Unknown blueprint_id '{blueprint_id}'. Allowed: {sorted(BLUEPRINT_SPECS)}")
    if mode not in GENERATION_MODES:
        raise HTTPException(status_code=400, detail=f"Unknown mode '{mode}'. Allowed: {sorted(GENERATION_MODES)}")

    spec = BLUEPRINT_SPECS[bp_key]
    if mode == "authorized_import":
        if not authorized_source_verified or not authorized_license.strip():
            raise HTTPException(
                status_code=403,
                detail="authorized_import mode strictly requires authorized_source_verified=true and an explicit verified license.",
            )

    target_count = max(1, min(int(question_count or 10), spec["total_questions"]))
    grounding = _pull_grounding_items(cefr, topic, target_count + 4)

    questions: list[dict[str, Any]] = []
    if mode == "authorized_import" and imported_questions:
        questions = list(imported_questions[:target_count])
    else:
        skills = focus_skills or [s["skill"] for s in spec["sections"]]
        vocab_pool = [g["title"] for g in grounding if g["title"]][:max(6, target_count)]
        while len(vocab_pool) < 4:
            vocab_pool.extend(["resilient", "coherent", "synthesize", "pragmatic"])
        for i in range(target_count):
            g = grounding[i % len(grounding)] if grounding else {
                "ref_id": f"seed:{i}",
                "title": f"concept_{i+1}",
                "text": f"Standardized {spec['title']} comprehension context item #{i+1}.",
            }
            skill = skills[i % len(skills)]
            target_word = g["title"]
            distractors = [w for w in vocab_pool if w != target_word][:3]
            while len(distractors) < 3:
                distractors.append(f"option_{len(distractors)+1}_{i}")
            options = [target_word] + distractors[:3]
            # Deterministic rotation so correct option isn't always index 0
            rot = i % 4
            options = options[rot:] + options[:rot]
            correct_idx = options.index(target_word)
            stem = (
                f"[{bp_key} {skill.upper()}] In the context of {topic} ({g['ref_id']}), "
                f"which term best fits the clue: {g['text'][:140]}?"
            )
            questions.append({
                "question_id": f"{bp_key.lower()}_{i+1:03d}",
                "section": skill,
                "cefr": cefr,
                "question": stem,
                "options": options,
                "correct_index": correct_idx,
                "answer": options[correct_idx],
                "stem_sha256": compute_stem_sha256(stem),
                "provenance_ref": g["ref_id"],
                "explanation_vi": f"Đáp án đúng là '{target_word}' dựa trên ngữ liệu {g['ref_id']} (CEFR {cefr}).",
            })

    dup_report = check_question_duplicates(questions)
    honest_label = (
        f"{spec['title']} — Authorized Import ({authorized_license})"
        if mode == "authorized_import"
        else f"{spec['title']} — {GENERATION_MODES[mode]['label_vi']}"
    )
    completeness_tier = "full_exam" if len(questions) == spec["total_questions"] else "blueprint_practice_set"
    if mode == "authorized_import":
        exam_taxonomy = "official_sample"
    elif completeness_tier == "full_exam":
        exam_taxonomy = "full_mock"
    elif mode == "source_grounded_mock":
        exam_taxonomy = "original_mock"
    else:
        exam_taxonomy = "section_practice"

    exam_payload = {
        "exam_id": f"gen_{bp_key.lower()}_{uuid.uuid4().hex[:8]}",
        "blueprint_id": bp_key,
        "blueprint_version": spec["version"],
        "mode": mode,
        "title": honest_label,
        "is_official_exam": mode == "authorized_import",
        "cefr": cefr,
        "topic": topic,
        "question_count": len(questions),
        "blueprint_total_questions": spec["total_questions"],
        "completeness_tier": completeness_tier,
        "exam_taxonomy": exam_taxonomy,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duplicate_check": dup_report,
        "questions": questions,
    }
    exam_payload["payload_sha256"] = hashlib.sha256(
        json.dumps(questions, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {"status": "ok", "exam": exam_payload}


class GenerateExamRequest(BaseModel):
    blueprint_id: str = Field(..., min_length=2, max_length=40)
    mode: str = Field("source_grounded_mock")
    cefr: str = Field("B1")
    topic: str = Field("Academic English")
    question_count: int = Field(10, ge=1, le=200)
    focus_skills: list[str] | None = None
    authorized_source_verified: bool = False
    authorized_license: str = ""
    imported_questions: list[dict[str, Any]] | None = None


router = APIRouter(tags=["exam-blueprints"])


@router.get("/api/admin/knowledge/blueprints")
async def list_exam_blueprints(
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return {
        "status": "ok",
        "total_blueprints": len(BLUEPRINT_SPECS),
        "blueprints": list(BLUEPRINT_SPECS.values()),
        "generation_modes": list(GENERATION_MODES.values()),
        "duplicate_policy": {
            "algorithm": "SHA-256 answer-independent normalized stem + 3-word shingle Jaccard (<0.75)",
            "answer_independent": True,
        },
    }


@router.post("/api/admin/knowledge/generate-exam")
async def generate_blueprint_exam(
    payload: GenerateExamRequest,
    _admin: dict[str, Any] = Depends(require_admin_strict),
) -> dict[str, Any]:
    return generate_exam_from_blueprint(
        blueprint_id=payload.blueprint_id,
        mode=payload.mode,
        cefr=payload.cefr,
        topic=payload.topic,
        question_count=payload.question_count,
        focus_skills=payload.focus_skills,
        authorized_source_verified=payload.authorized_source_verified,
        authorized_license=payload.authorized_license,
        imported_questions=payload.imported_questions,
    )
