"""Media classification, meaning-preserving sentence segmentation, CEFR estimation & verified exercise builder."""
from __future__ import annotations

import re
from typing import Any

_COMMON_A1 = {
    "i", "you", "we", "they", "he", "she", "it", "the", "a", "an", "and", "or", "is", "are",
    "was", "were", "have", "has", "do", "make", "go", "come", "good", "bad", "happy", "home",
    "school", "book", "friend", "day", "time", "water", "food", "love", "music", "play",
}
_ACADEMIC_C1 = {
    "nevertheless", "consequently", "furthermore", "ubiquitous", "paradigm", "methodology",
    "empirical", "hypothesis", "infrastructure", "sustainability", "legislation", "synthesis",
    "cognitive", "phenomenon", "discrepancy", "comprehensive", "unprecedented", "fluctuate",
}
_STOPWORDS = _COMMON_A1 | {
    "that", "this", "with", "from", "for", "not", "but", "what", "when", "where", "which",
    "about", "into", "over", "after", "before", "your", "their", "there", "here", "been",
    "will", "would", "could", "should", "just", "very", "more", "some", "them", "then",
}


def classify_media_kind(title: str = "", channel: str = "", tags: str = "", segments: list[dict[str, Any]] | None = None) -> str:
    blob = f"{title} {channel} {tags}".lower()
    if any(k in blob for k in ("cartoon", "kids", "nursery", "preschool", "alphabet", "phonics", "peppa", "coco")):
        return "cartoon"
    if any(k in blob for k in ("lyrics", "official video", "mv", "music", "song", "acoustic", "vevo")):
        return "song"
    if any(k in blob for k in ("podcast", "episode", "ep.", "interview", "show")):
        return "podcast"
    if any(k in blob for k in ("lecture", "ted", "course", "seminar", "keynote", "university", "ielts")):
        return "lecture"
    return "conversation"


def estimate_text_cefr(text: str) -> str:
    words = [w.lower() for w in re.findall(r"[a-zA-Z]+", text or "")]
    if not words:
        return "B1"
    avg_len = sum(len(w) for w in words) / max(1, len(words))
    c1_hits = sum(1 for w in words if w in _ACADEMIC_C1 or len(w) >= 11)
    a1_ratio = sum(1 for w in words if w in _COMMON_A1) / max(1, len(words))
    if c1_hits >= max(3, len(words) // 40) or avg_len >= 5.6:
        return "C1"
    if avg_len >= 5.0:
        return "B2"
    if a1_ratio >= 0.45 and avg_len <= 4.1:
        return "A2" if len(words) > 25 else "A1"
    return "B1"


def segment_by_meaning_and_pause(
    raw_segments: list[dict[str, Any]],
    *,
    pause_threshold_sec: float = 0.85,
    max_words: int = 20,
) -> list[dict[str, Any]]:
    """
    Re-group fragmented ASR/caption cues along sentence boundaries and audible pauses,
    without splitting clauses mid-word or inventing fake timestamps.
    """
    timed = [s for s in raw_segments if s.get("start_sec") is not None and str(s.get("text") or "").strip()]
    if not timed:
        return list(raw_segments)

    merged: list[dict[str, Any]] = []
    cur_start = float(timed[0]["start_sec"])
    cur_end = cur_start + float(timed[0].get("duration_sec") or 2.0)
    cur_parts: list[str] = [str(timed[0]["text"]).strip()]
    cur_words: list[dict[str, Any]] = list(timed[0].get("words") or [])

    for nxt in timed[1:]:
        n_st = float(nxt["start_sec"])
        n_dur = max(0.35, float(nxt.get("duration_sec") or 2.0))
        n_en = n_st + n_dur
        n_txt = str(nxt["text"]).strip()
        gap = n_st - cur_end
        cur_joined = " ".join(cur_parts)
        cur_wcount = len(cur_joined.split()) + len(n_txt.split())
        ends_sentence = bool(re.search(r"[.!?]['\"\)\]]*$", cur_joined))

        if ends_sentence or gap >= pause_threshold_sec or cur_wcount > max_words:
            dur = max(0.4, round(cur_end - cur_start, 3))
            item: dict[str, Any] = {
                "idx": len(merged),
                "start": round(cur_start, 3),
                "start_sec": round(cur_start, 3),
                "duration": dur,
                "duration_sec": dur,
                "end_sec": round(cur_start + dur, 3),
                "text": cur_joined,
                "cefr": estimate_text_cefr(cur_joined),
            }
            if cur_words:
                item["words"] = cur_words
            merged.append(item)
            cur_start = n_st
            cur_end = n_en
            cur_parts = [n_txt]
            cur_words = list(nxt.get("words") or [])
        else:
            cur_end = max(cur_end, n_en)
            cur_parts.append(n_txt)
            if nxt.get("words"):
                cur_words.extend(nxt["words"])

    last_txt = " ".join(cur_parts).strip()
    if last_txt:
        dur = max(0.4, round(cur_end - cur_start, 3))
        last_item: dict[str, Any] = {
            "idx": len(merged),
            "start": round(cur_start, 3),
            "start_sec": round(cur_start, 3),
            "duration": dur,
            "duration_sec": dur,
            "end_sec": round(cur_start + dur, 3),
            "text": last_txt,
            "cefr": estimate_text_cefr(last_txt),
        }
        if cur_words:
            last_item["words"] = cur_words
        merged.append(last_item)
    return merged


def build_exercises_from_transcript(
    segments: list[dict[str, Any]],
    *,
    transcript_status: str,
    max_items: int = 8,
) -> dict[str, Any]:
    """
    Generate cloze, dictation, and key vocabulary items strictly from VERIFIED READY/PARTIAL_READY segments.
    Returns empty disabled exercises if transcript_status is not READY/PARTIAL_READY.
    """
    if transcript_status not in ("READY", "PARTIAL_READY") or len(segments) < 2:
        return {"enabled": False, "reason": f"transcript_status={transcript_status}", "cloze": [], "dictation": [], "vocabulary": []}

    cloze: list[dict[str, Any]] = []
    dictation: list[dict[str, Any]] = []
    vocab_seen: set[str] = set()
    vocabulary: list[dict[str, Any]] = []

    for seg in segments:
        txt = str(seg.get("text") or "").strip()
        if not txt or seg.get("start_sec") is None:
            continue
        words = re.findall(r"[A-Za-z']+", txt)
        content_words = [w for w in words if len(w) >= 4 and w.lower() not in _STOPWORDS]
        for w in content_words:
            lw = w.lower()
            if lw not in vocab_seen and len(vocabulary) < 24:
                vocab_seen.add(lw)
                vocabulary.append({"word": lw, "context": txt, "start_sec": seg["start_sec"], "cefr": seg.get("cefr", "B1")})
        if content_words and len(cloze) < max_items:
            target = max(content_words, key=len)
            masked = re.sub(rf"\b{re.escape(target)}\b", "____", txt, count=1)
            if "____" in masked:
                cloze.append({
                    "idx": seg.get("idx", len(cloze)),
                    "start_sec": seg["start_sec"],
                    "duration_sec": seg.get("duration_sec", 3.0),
                    "prompt": masked,
                    "answer": target,
                    "full_text": txt,
                })
        if len(words) >= 4 and len(dictation) < max_items:
            dictation.append({
                "idx": seg.get("idx", len(dictation)),
                "start_sec": seg["start_sec"],
                "duration_sec": seg.get("duration_sec", 3.0),
                "target_text": txt,
            })

    return {
        "enabled": bool(cloze or dictation),
        "cloze": cloze,
        "dictation": dictation,
        "vocabulary": vocabulary,
    }
