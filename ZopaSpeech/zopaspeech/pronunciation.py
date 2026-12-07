"""Deterministic UK/US pronunciation, TTS voice routing & transcript alignment scoring."""
from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any

VOICE_CATALOG: dict[str, dict[str, str]] = {
    "US": {"accent": "en-US", "female": "en-US-JennyNeural", "male": "en-US-GuyNeural", "voice_source": "tts"},
    "UK": {"accent": "en-GB", "female": "en-GB-SoniaNeural", "male": "en-GB-RyanNeural", "voice_source": "tts"},
}

_IPA_CORE: dict[str, tuple[str, str]] = {
    "pronunciation": ("/prəˌnʌn.siˈeɪ.ʃən/", "pro-nun-ci-A-tion"),
    "schedule": ("/ˈʃed.juːl/", "SHED-yool (UK) / SKED-jool (US)"),
    "water": ("/ˈwɔː.tər/", "WAW-ter"),
    "hello": ("/həˈləʊ/", "hel-LOW"),
    "language": ("/ˈlæŋ.ɡwɪdʒ/", "LANG-gwij"),
    "education": ("/ˌedʒ.uˈkeɪ.ʃən/", "ed-u-CA-tion"),
    "listening": ("/ˈlɪs.ən.ɪŋ/", "LIS-en-ing"),
    "practice": ("/ˈpræk.tɪs/", "PRAC-tiss"),
    "important": ("/ɪmˈpɔː.tənt/", "im-POR-tant"),
    "vocabulary": ("/vəʊˈkæb.jə.lər.i/", "vo-CAB-u-lar-y"),
}


def resolve_tts_voice(accent: str = "US", gender: str = "female") -> dict[str, str]:
    acc = "UK" if str(accent or "").upper() in ("UK", "EN-GB", "GB", "BRITISH") else "US"
    g = "male" if str(gender or "").lower() == "male" else "female"
    entry = VOICE_CATALOG[acc]
    return {
        "accent": entry["accent"],
        "voice": entry[g],
        "voice_source": "tts",
        "human_recording": "false",
    }


def text_to_ipa_summary(text: str) -> list[dict[str, str]]:
    words = re.findall(r"[A-Za-z']+", (text or "").lower())
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for w in words:
        if w in seen:
            continue
        seen.add(w)
        if w in _IPA_CORE:
            ipa, stress = _IPA_CORE[w]
        else:
            ipa = f"/{w}/"
            stress = w.upper() if len(w) <= 4 else f"{w[:3].upper()}-{w[3:]}"
        out.append({"word": w, "ipa": ipa, "stress": stress})
        if len(out) >= 24:
            break
    return out


def evaluate_pronunciation_deterministic(
    expected_text: str,
    recognized_text: str,
    *,
    engine_available: bool = True,
) -> dict[str, Any]:
    """
    Deterministic word/phoneme alignment scorer — NEVER invents random pronunciation scores.
    If no real recognition transcript is supplied, returns honest evaluation_status='NO_SPEECH_INPUT'.
    """
    exp_words = re.findall(r"[a-zA-Z']+", (expected_text or "").lower())
    rec_words = re.findall(r"[a-zA-Z']+", (recognized_text or "").lower())
    if not exp_words:
        return {"ok": False, "evaluation_status": "MISSING_TARGET", "score": None, "word_feedback": []}
    if not engine_available:
        return {"ok": False, "evaluation_status": "ASR_UNAVAILABLE", "score": None, "word_feedback": []}
    if not rec_words:
        return {
            "ok": False,
            "evaluation_status": "NO_SPEECH_INPUT",
            "score": None,
            "word_feedback": [],
            "notice": "Cần có âm thanh hoặc bản ghi nhận diện giọng nói hợp lệ để chấm phát âm.",
        }

    sm = SequenceMatcher(None, exp_words, rec_words)
    feedback: list[dict[str, Any]] = []
    matched = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i1, i2):
                matched += 1
                feedback.append({"word": exp_words[k], "status": "accurate", "heard": exp_words[k], "similarity": 1.0})
        elif tag == "replace":
            for idx_off, k in enumerate(range(i1, i2)):
                heard = rec_words[j1 + idx_off] if (j1 + idx_off) < j2 else ""
                sim = round(SequenceMatcher(None, exp_words[k], heard).ratio(), 3) if heard else 0.0
                if sim >= 0.75:
                    matched += sim
                feedback.append({
                    "word": exp_words[k],
                    "status": "close" if sim >= 0.6 else "mispronounced",
                    "heard": heard,
                    "similarity": sim,
                })
        elif tag == "delete":
            for k in range(i1, i2):
                feedback.append({"word": exp_words[k], "status": "omitted", "heard": "", "similarity": 0.0})

    score = round(min(100.0, (matched / max(1, len(exp_words))) * 100.0), 1)
    return {
        "ok": True,
        "evaluation_status": "SCORED_DETERMINISTIC",
        "score": score,
        "accuracy_ratio": round(matched / max(1, len(exp_words)), 3),
        "expected_words": len(exp_words),
        "recognized_words": len(rec_words),
        "word_feedback": feedback,
        "ipa": text_to_ipa_summary(expected_text),
    }
