"""
Zopalish V5.8 — Video Transcript Safe-Fetch & Exam Payload Normalizer.

Exports:
  - safe_fetch_youtube_segments(vid, fetch_sync_fn, timeout_sec=5.0)
  - normalize_exam_payload_for_learner(exam_dict, questions=None)
  - seed_verified_video_transcripts(...)
"""
from __future__ import annotations

import asyncio
import inspect
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ULTRA_CURRICULUM_DB = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
OMNI_ENGLISH_DB = PROJECT_ROOT / "data" / "omni_english.db"

DEFAULT_UNAVAILABLE_NOTICE_VI = (
    "Video hiện chưa có phụ đề tiếng Anh khả dụng offline; "
    "bạn vẫn có thể phát video trực tiếp hoặc dán phụ đề thủ công."
)

APTIS_VOCAB_TASKS: tuple[str, ...] = (
    "Task 1: Word Synonyms",
    "Task 2: Word Definitions",
    "Task 3: Sentence Completion",
    "Task 4: Word Collocations",
    "Task 5: Contextual Pairs",
)

# Internal authoring/suite bracket tags to strip cleanly from learner-facing copy.
# Preserves numeric cloze blanks such as "[1]" or "Blank [1]".
_BRACKET_TAG_RE = re.compile(
    r"\[(?:"
    r"Aptis|IELTS|TOEIC|Cambridge|Grammar|Vocab|Vocabulary|Reading|"
    r"Academic\s+Reading|Writing|Speaking|Listening|Part\s*\d+|"
    r"Pre-A\d|A\d\s+(?:Key|Movers|Flyers)|B\d\s+Preliminary|Tuyển\s+sinh"
    r")[^\]]*\]\s*",
    re.IGNORECASE,
)

# Inline internal screen/task markers like "Scr26.1" or "(Screen 12)".
_SCR_TAG_RE = re.compile(
    r"(?:\(\s*)?\b(?:Scr|Screen)\s*\d+(?:\.\d+)?\b(?:\s*\))?[:\s-]*",
    re.IGNORECASE,
)

_OFFICIAL_BRAND_RE = re.compile(r"\bOfficial\s+(TOEIC|IELTS|Cambridge|Aptis)\b", re.IGNORECASE)
_APTIS_OFFICIAL_RE = re.compile(r"\bAptis\s+ESOL\s+Official\b", re.IGNORECASE)


def sanitize_learner_text(value: Any) -> str:
    """Strip internal bracket tags, Scr markers, and unsupported Official labels from text."""
    if not isinstance(value, str):
        return "" if value is None else str(value)
    text = value
    if not text.strip():
        return text
    text = _BRACKET_TAG_RE.sub("", text)
    text = _SCR_TAG_RE.sub(" ", text)
    text = _OFFICIAL_BRAND_RE.sub(r"\1 Practice", text)
    text = _APTIS_OFFICIAL_RE.sub("Aptis ESOL Practice", text)
    # Collapse duplicate spaces introduced by tag removal while preserving newlines
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(lines).strip()
    # Fix punctuation spacing like "1.  Hello" -> "1. Hello"
    cleaned = re.sub(r"^(\d+\.)\s+", r"\1 ", cleaned)
    return cleaned


def _normalize_segment_item(raw: dict[str, Any], idx: int) -> dict[str, Any] | None:
    text = str(raw.get("text") or "").strip()
    if not text:
        return None
    start_sec = float(raw.get("start_sec") if raw.get("start_sec") is not None else (raw.get("start") or 0.0))
    duration_sec = float(
        raw.get("duration_sec") if raw.get("duration_sec") is not None else (raw.get("duration") or 3.5)
    )
    duration_sec = max(0.5, duration_sec)
    item: dict[str, Any] = {
        "idx": int(raw.get("idx") if raw.get("idx") is not None else idx),
        "start": round(start_sec, 3),
        "start_sec": round(start_sec, 3),
        "duration": round(duration_sec, 3),
        "duration_sec": round(duration_sec, 3),
        "text": text,
        "cefr": str(raw.get("cefr") or "B1"),
    }
    if "xray" in raw:
        item["xray"] = raw["xray"]
    return item


def _lookup_cached_video_transcript(
    vid: str,
    curriculum_db_path: Path | None = None,
) -> tuple[list[dict[str, Any]], str, bool]:
    """Read cached transcript from ultra_curriculum.sqlite (<15ms read-only lookup)."""
    db_path = curriculum_db_path or ULTRA_CURRICULUM_DB
    if not db_path.exists():
        return [], "", False
    conn: sqlite3.Connection | None = None
    try:
        uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=0.5, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        has_tbl = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='verified_video_transcripts'"
        ).fetchone()
        if not has_tbl:
            return [], "", False
        row = conn.execute(
            "SELECT has_transcript, segments_json, notice_vi FROM verified_video_transcripts WHERE video_id = ? LIMIT 1",
            (vid,),
        ).fetchone()
        if not row:
            return [], "", False
        notice = str(row["notice_vi"] or "").strip()
        if int(row["has_transcript"] or 0) != 1:
            return [], notice, False
        raw_list = json.loads(row["segments_json"] or "[]")
        if not isinstance(raw_list, list) or not raw_list:
            return [], notice, False
        segs: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_list):
            if isinstance(item, dict):
                norm = _normalize_segment_item(item, idx)
                if norm:
                    segs.append(norm)
        if not segs:
            return [], notice, False
        return segs, "", True
    except Exception:
        return [], "", False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


async def safe_fetch_youtube_segments(
    vid: str,
    fetch_sync_fn: Callable[[str], Any] | None,
    timeout_sec: float = 5.0,
    curriculum_db_path: Path | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """
    Safely fetch YouTube transcript segments without ever raising HTTP 500 or dropping sockets.

    1. Checks `verified_video_transcripts` in `ultra_curriculum.sqlite` first (<15ms).
    2. Otherwise runs `fetch_sync_fn(vid)` under `asyncio.wait_for(..., timeout=timeout_sec)`.
    3. Catches ALL timeouts and exceptions cleanly, returning `(segments, notice_vi)`.
    """
    clean_vid = str(vid or "").strip()
    if not clean_vid:
        return [], "Mã video YouTube không hợp lệ."

    cached_segs, cached_notice, found_verified = _lookup_cached_video_transcript(
        clean_vid, curriculum_db_path=curriculum_db_path
    )
    if found_verified and cached_segs:
        return cached_segs, ""

    if fetch_sync_fn is None:
        return [], cached_notice or DEFAULT_UNAVAILABLE_NOTICE_VI

    eff_timeout = max(0.2, float(timeout_sec or 5.0))
    try:
        if inspect.iscoroutinefunction(fetch_sync_fn):
            raw_result = await asyncio.wait_for(fetch_sync_fn(clean_vid), timeout=eff_timeout)
        else:
            raw_result = await asyncio.wait_for(asyncio.to_thread(fetch_sync_fn, clean_vid), timeout=eff_timeout)
    except asyncio.TimeoutError:
        return [], (
            cached_notice
            or f"Quá thời gian tải phụ đề tự động ({eff_timeout:.0f}s). Bạn vẫn có thể phát video trực tiếp hoặc dán phụ đề thủ công."
        )
    except Exception as exc:
        detail = getattr(exc, "detail", None)
        detail_str = str(detail).strip() if detail else ""
        return [], detail_str or cached_notice or DEFAULT_UNAVAILABLE_NOTICE_VI

    if isinstance(raw_result, list) and raw_result:
        norm_segs: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_result):
            if isinstance(item, dict):
                norm = _normalize_segment_item(item, idx)
                if norm:
                    norm_segs.append(norm)
        if norm_segs:
            return norm_segs, ""

    return [], cached_notice or DEFAULT_UNAVAILABLE_NOTICE_VI


def _is_aptis_grammar_vocab(exam_dict: dict[str, Any]) -> bool:
    exam_type = str(exam_dict.get("exam_type") or "").strip().upper()
    skill = str(exam_dict.get("skill") or "").strip().lower()
    slug = str(exam_dict.get("slug") or "").strip().lower()
    content = exam_dict.get("content") if isinstance(exam_dict.get("content"), dict) else {}
    renderer = str(content.get("renderer") or "").strip().lower()
    if skill == "grammar_vocab":
        return True
    if exam_type == "APTIS" and (
        renderer == "aptis_core_groups"
        or "gv" in slug
        or "grammar" in skill
        or "vocab" in skill
    ):
        return True
    return False


def _sanitize_question_fields(q: dict[str, Any]) -> dict[str, Any]:
    qc = dict(q)
    for fld in ("question", "prompt", "stem", "text", "explanation_vi", "explanation", "part_label"):
        if isinstance(qc.get(fld), str) and qc[fld]:
            qc[fld] = sanitize_learner_text(qc[fld])
    for opt_key in ("options", "choices"):
        opts = qc.get(opt_key)
        if isinstance(opts, list):
            qc[opt_key] = [
                sanitize_learner_text(o) if isinstance(o, str) else o
                for o in opts
            ]
    if isinstance(qc.get("answer"), str) and qc["answer"]:
        qc["answer"] = sanitize_learner_text(qc["answer"])
    return qc


def normalize_exam_payload_for_learner(
    exam_dict: dict[str, Any],
    questions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Normalize exam payload & questions for learner-facing delivery:
      1. Strips internal bracket tags ([Aptis ...], [TOEIC ...], Scr26.1, etc.).
      2. For Aptis Grammar & Vocabulary sets, structures questions into the
         2 Official British Council Sections:
           - Section 1 · Grammar (25 câu) -> part="Section 1: Grammar", group="Grammar", Q1-25
           - Section 2 · Vocabulary (25 câu) -> part="Section 2: Vocabulary", group="Vocabulary",
             grouped into the 5 official Vocabulary tasks (5 questions each, Q26-50).
         Removes raw `screen` numbers so `Part 1..Part 30` is never exposed.
    Mutates `exam_dict` (and `questions` list if provided) and returns `exam_dict`.
    """
    if not isinstance(exam_dict, dict):
        return exam_dict

    for top_fld in ("title", "subtitle_vi"):
        if isinstance(exam_dict.get(top_fld), str) and exam_dict[top_fld]:
            exam_dict[top_fld] = sanitize_learner_text(exam_dict[top_fld])

    content = exam_dict.get("content")
    if isinstance(content, dict):
        for cfld in ("title", "instructions", "instructions_vi", "part"):
            if isinstance(content.get(cfld), str) and content[cfld]:
                content[cfld] = sanitize_learner_text(content[cfld])
        if isinstance(content.get("paragraphs"), list):
            cleaned_paras: list[Any] = []
            for p in content["paragraphs"]:
                if isinstance(p, dict):
                    pc = dict(p)
                    if isinstance(pc.get("label"), str):
                        pc["label"] = sanitize_learner_text(pc["label"])
                    if isinstance(pc.get("text"), str):
                        pc["text"] = sanitize_learner_text(pc["text"])
                    cleaned_paras.append(pc)
                elif isinstance(p, str):
                    cleaned_paras.append(sanitize_learner_text(p))
                else:
                    cleaned_paras.append(p)
            content["paragraphs"] = cleaned_paras

    raw_qs = questions if questions is not None else (exam_dict.get("questions") or [])
    if not isinstance(raw_qs, list):
        raw_qs = []

    is_aptis_gv = _is_aptis_grammar_vocab(exam_dict)
    total_q = len(raw_qs)
    norm_qs: list[dict[str, Any]] = []

    for idx, raw_q in enumerate(raw_qs):
        if not isinstance(raw_q, dict):
            norm_qs.append(raw_q)
            continue
        q = _sanitize_question_fields(raw_q)

        if is_aptis_gv:
            q.pop("screen", None)
            q["number"] = idx + 1
            if total_q == 50:
                if idx < 25:
                    q["part"] = "Section 1: Grammar"
                    q["group"] = "Grammar"
                    q["section_label"] = "Section 1 · Grammar (25 câu)"
                else:
                    q["part"] = "Section 2: Vocabulary"
                    q["group"] = "Vocabulary"
                    q["section_label"] = "Section 2 · Vocabulary (25 câu)"
                    task_idx = min(4, (idx - 25) // 5)
                    task_label = APTIS_VOCAB_TASKS[task_idx]
                    q["task"] = task_label
                    q["task_label"] = task_label
            else:
                grp_raw = str(q.get("group") or q.get("part") or "").strip().lower()
                is_vocab = "vocab" in grp_raw or (not grp_raw and idx >= total_q // 2)
                if is_vocab:
                    q["part"] = "Section 2: Vocabulary"
                    q["group"] = "Vocabulary"
                    q["section_label"] = "Section 2 · Vocabulary"
                else:
                    q["part"] = "Section 1: Grammar"
                    q["group"] = "Grammar"
                    q["section_label"] = "Section 1 · Grammar"

        norm_qs.append(q)

    if is_aptis_gv:
        if not isinstance(content, dict):
            content = {}
            exam_dict["content"] = content
        if total_q == 50:
            content["part"] = "Section 1 · Grammar (25 câu) & Section 2 · Vocabulary (25 câu)"
            content["sections"] = [
                {
                    "key": "Section 1: Grammar",
                    "title": "Section 1 · Grammar (25 câu)",
                    "question_range": [1, 25],
                },
                {
                    "key": "Section 2: Vocabulary",
                    "title": "Section 2 · Vocabulary (25 câu)",
                    "question_range": [26, 50],
                    "tasks": list(APTIS_VOCAB_TASKS),
                },
            ]
        else:
            content["part"] = "Section 1 · Grammar & Section 2 · Vocabulary"

    if questions is not None:
        questions[:] = norm_qs
    exam_dict["questions"] = norm_qs
    return exam_dict


def seed_verified_video_transcripts(
    curriculum_db_path: Path | None = None,
    omni_db_path: Path | None = None,
    limit: int = 30,
) -> dict[str, int]:
    """
    Create and seed `verified_video_transcripts` in `data/ultra_curriculum.sqlite`
    for the top `limit` catalog videos without transcripts (using real segments
    if available in local tables, or honest offline metadata without fabricating captions).
    """
    c_path = curriculum_db_path or ULTRA_CURRICULUM_DB
    o_path = omni_db_path or OMNI_ENGLISH_DB
    if not c_path.exists() or not o_path.exists():
        raise FileNotFoundError("Required curriculum/omni database missing.")

    ro_omni = sqlite3.connect(f"file:{o_path.resolve().as_posix()}?mode=ro", uri=True, timeout=15.0)
    ro_omni.row_factory = sqlite3.Row
    rw_curr = sqlite3.connect(str(c_path), timeout=15.0)
    rw_curr.row_factory = sqlite3.Row

    try:
        rw_curr.execute(
            """
            CREATE TABLE IF NOT EXISTS verified_video_transcripts (
                video_id TEXT PRIMARY KEY,
                title TEXT DEFAULT '',
                channel_name TEXT DEFAULT '',
                cefr TEXT DEFAULT 'B1',
                duration_sec INTEGER DEFAULT 0,
                has_transcript INTEGER DEFAULT 0,
                segments_json TEXT DEFAULT '[]',
                notice_vi TEXT DEFAULT '',
                source TEXT DEFAULT 'verified_cache',
                updated_at TEXT DEFAULT ''
            )
            """
        )

        # Also index any real segments from omni_english.db (video_segments) if present
        top_no_tr = ro_omni.execute(
            """
            SELECT id, video_id, title, channel_name, cefr, duration_sec
            FROM videos
            WHERE COALESCE(has_transcript, 0) = 0
            ORDER BY id ASC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()

        now_iso = datetime.now(timezone.utc).isoformat()
        seeded_total = 0
        with_real_segments = 0
        metadata_only = 0

        with rw_curr:
            for r in top_no_tr:
                vid = str(r["video_id"] or "").strip()
                if not vid:
                    continue
                seg_rows = ro_omni.execute(
                    "SELECT idx, start_sec, duration_sec, text, cefr FROM video_segments WHERE video_ref_id = ? ORDER BY idx ASC",
                    (int(r["id"]),),
                ).fetchall()
                segs: list[dict[str, Any]] = []
                for idx, sr in enumerate(seg_rows):
                    norm = _normalize_segment_item(dict(sr), idx)
                    if norm:
                        segs.append(norm)

                has_tr = 1 if segs else 0
                if has_tr:
                    with_real_segments += 1
                    notice = ""
                    source = "omni_video_segments"
                else:
                    metadata_only += 1
                    notice = DEFAULT_UNAVAILABLE_NOTICE_VI
                    source = "verified_metadata_no_caption"

                rw_curr.execute(
                    """
                    INSERT INTO verified_video_transcripts
                        (video_id, title, channel_name, cefr, duration_sec, has_transcript, segments_json, notice_vi, source, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(video_id) DO UPDATE SET
                        title = excluded.title,
                        channel_name = excluded.channel_name,
                        cefr = excluded.cefr,
                        duration_sec = excluded.duration_sec,
                        has_transcript = CASE WHEN verified_video_transcripts.has_transcript = 1 THEN 1 ELSE excluded.has_transcript END,
                        segments_json = CASE WHEN verified_video_transcripts.has_transcript = 1 THEN verified_video_transcripts.segments_json ELSE excluded.segments_json END,
                        notice_vi = CASE WHEN verified_video_transcripts.has_transcript = 1 THEN '' ELSE excluded.notice_vi END,
                        source = CASE WHEN verified_video_transcripts.has_transcript = 1 THEN verified_video_transcripts.source ELSE excluded.source END,
                        updated_at = excluded.updated_at
                    """,
                    (
                        vid,
                        str(r["title"] or ""),
                        str(r["channel_name"] or ""),
                        str(r["cefr"] or "B1"),
                        int(r["duration_sec"] or 0),
                        has_tr,
                        json.dumps(segs, ensure_ascii=False),
                        notice,
                        source,
                        now_iso,
                    ),
                )
                seeded_total += 1

        return {
            "seeded_total": seeded_total,
            "with_real_segments": with_real_segments,
            "metadata_only_honest_fallback": metadata_only,
        }
    finally:
        ro_omni.close()
        rw_curr.close()


if __name__ == "__main__":
    stats = seed_verified_video_transcripts(limit=30)
    print(json.dumps(stats, ensure_ascii=False))
