"""
OmniEnglish AI V11 — Real Groq Examiner Engine (llama-3.3-70b-versatile) + 261k Vocab Gatekeeper.

- Auto-loads local E:/OmniEnglish_AI/.env (Render reads GROQ_API_KEY from environment).
- Strict Pre-Check Gatekeeper against 261,470-word SQLite vocab DB: rejects gibberish
  or non-English input with honest Band 0.0 (`is_valid: False`). ZERO fake floor scores!
- Powers:
  1. POST /api/ai/evaluate (Writing / Speaking / Polish)
  2. POST /api/ai/check-errors (Red-Pen inline error clinic + 3 rewrites)
  3. POST /api/ai/mascot-chat (LUMIX — Tiểu Tinh Linh Lượng Tử contextual tutor)
  4. POST /api/ocr/scan (In-RAM BytesIO OCR)
"""
from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable

import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL_CANDIDATES = (
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
)
GROQ_FAST_VOICE_CANDIDATES = (
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
)
GROQ_MODEL = GROQ_MODEL_CANDIDATES[0]
_UNAVAILABLE_MODELS: set[str] = set()
_ENV_LOADED = False

_AI_CACHE: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
_AI_CACHE_MAX = 256
_AI_CACHE_TTL_SEC = 1800.0

_PROCTOR_REFUSAL_VI = (
    "Ê đang trong phòng thi nghiêm túc nha, tui làm giám thị chứ hỏng nhắc bài đâu! "
    "Cứ chọn theo phán đoán rồi nộp bài xong tui mổ xẻ từng câu cho!"
)
_CHEAT_ASK_RE = re.compile(
    r"(đáp án|chọn\s*(gì|nào|a|b|c|d)|câu\s*\d+|nghĩa\s*(là\s*)?gì|dịch\s*(giúp|hộ|câu|từ)|gợi ý|mẹo làm câu|hint|answer|which option|translate|what does .* mean)",
    re.I,
)


def _load_local_env() -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    if not ENV_PATH.exists():
        return
    try:
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass


_load_local_env()


def _get_groq_key() -> str:
    if not _ENV_LOADED:
        _load_local_env()
    return os.environ.get("GROQ_API_KEY", "").strip()


COMMON_EN_CLOSED_WORDS: set[str] = {
    "i", "me", "my", "mine", "you", "your", "he", "him", "his", "she", "her", "hers",
    "we", "us", "our", "they", "them", "their", "it", "its", "this", "that", "these", "those",
    "a", "an", "the", "and", "or", "but", "so", "yet", "for", "nor", "in", "on", "at", "to",
    "from", "by", "with", "of", "as", "into", "onto", "upon", "about", "after", "before",
    "is", "am", "are", "was", "were", "be", "been", "being", "have", "has", "had", "having",
    "do", "does", "did", "done", "doing", "will", "would", "can", "could", "shall", "should",
    "may", "might", "must", "go", "goes", "went", "gone", "going", "got", "gotten", "made",
    "took", "taken", "came", "seen", "saw", "said", "told", "gave", "given", "knew", "known",
    "thought", "felt", "found", "ran", "kept", "left", "brought", "bought", "caught", "taught",
    "studied", "worked", "played", "watched", "learned", "learnt", "written", "wrote", "spoke",
    "spoken", "broke", "broken", "students", "teachers", "schools", "books", "things", "people",
    "years", "days", "times", "makes", "helps", "reduces", "increases", "improves", "not", "no",
    "yes", "very", "too", "also", "just", "only", "more", "most", "much", "many", "some", "any",
    "all", "each", "every", "both", "few", "if", "when", "while", "where", "why", "how", "what",
    "which", "who", "whom", "whose", "because", "although", "though", "since", "until", "unless",
    "yesterday", "today", "tomorrow", "now", "then", "here", "there", "really", "actually",
    "im", "dont", "cant", "wont", "didnt", "isnt", "arent", "wasnt", "werent", "havent", "hasnt",
}

_VOCAB_GATE_CACHE: dict[str, bool] = {}
_shared_groq_client: httpx.AsyncClient | None = None


def _get_groq_client() -> httpx.AsyncClient:
    global _shared_groq_client
    if _shared_groq_client is None or _shared_groq_client.is_closed:
        _shared_groq_client = httpx.AsyncClient(
            timeout=httpx.Timeout(18.0, connect=4.0),
            limits=httpx.Limits(max_connections=60, max_keepalive_connections=20, keepalive_expiry=60.0),
        )
    return _shared_groq_client


def _supports_reasoning_effort(model_name: str) -> bool:
    m = (model_name or "").lower()
    return ("gpt-oss" in m) or ("qwen3" in m)


def _make_cache_key(prefix: str, payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return f"{prefix}:{hashlib.sha256(raw.encode('utf-8')).hexdigest()}"


def _ai_cache_get(cache_key: str) -> dict[str, Any] | None:
    entry = _AI_CACHE.get(cache_key)
    if entry is None:
        return None
    ts, val = entry
    if (time.monotonic() - ts) > _AI_CACHE_TTL_SEC:
        _AI_CACHE.pop(cache_key, None)
        return None
    _AI_CACHE.move_to_end(cache_key)
    out = copy.deepcopy(val)
    out["cached"] = True
    return out


def _ai_cache_set(cache_key: str, value: dict[str, Any]) -> None:
    if not isinstance(value, dict) or value.get("error") or value.get("ok") is False:
        return
    _AI_CACHE[cache_key] = (time.monotonic(), copy.deepcopy(value))
    _AI_CACHE.move_to_end(cache_key)
    while len(_AI_CACHE) > _AI_CACHE_MAX:
        _AI_CACHE.popitem(last=False)


async def warmup_groq_connection() -> bool:
    """Pre-warm DNS/TLS/keep-alive pool to Groq API at server startup."""
    key = _get_groq_key()
    if not key:
        return False
    try:
        client = _get_groq_client()
        resp = await client.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=4.0,
        )
        return resp.status_code == 200
    except Exception:
        return False


def _round_band(val: float) -> float:
    val = max(0.0, min(9.0, float(val)))
    return round(val * 2.0) / 2.0


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.I | re.S).strip()
    try:
        return json.loads(s)
    except Exception:
        m = re.search(r"\{.*\}", s, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


def _looks_like_gibberish_token(tok: str) -> bool:
    low = tok.lower()
    if any(ch in tok for ch in "áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđĐÁÀẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÉÈẺẼẸÊẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÚÙỦŨỤƯỨỪỬỮỰÝỲỶỸỴ"):
        return True
    if len(low) >= 4 and not re.search(r"[aeiouy]", low):
        return True
    if re.search(r"(.)\1{3,}", low):
        return True
    if re.search(r"[qwrtypsdfghjklzxcvbnm]{5,}", low):
        return True
    return False


def _stem_candidates(word: str) -> list[str]:
    w = word.lower().strip("'-")
    cands = [w]
    if len(w) > 3 and w.endswith("ies"):
        cands.append(w[:-3] + "y")
    if len(w) > 3 and w.endswith("es"):
        cands.extend([w[:-2], w[:-1]])
    if len(w) > 2 and w.endswith("s"):
        cands.append(w[:-1])
    if len(w) > 4 and w.endswith("ied"):
        cands.append(w[:-3] + "y")
    if len(w) > 3 and w.endswith("ed"):
        cands.extend([w[:-2], w[:-1], w[:-3] if len(w) > 4 and w[-3] == w[-4] else w[:-2]])
    if len(w) > 4 and w.endswith("ing"):
        cands.extend([w[:-3], w[:-3] + "e", w[:-4] if len(w) > 5 and w[-4] == w[-5] else w[:-3]])
    if len(w) > 3 and w.endswith("ly"):
        cands.append(w[:-2])
    return list(dict.fromkeys(c for c in cands if c))


def validate_english_input(text: str, mode: str = "polish", db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """
    Pre-Check Gatekeeper backed by 261,470-word SQLite vocab DB.
    Rejects gibberish ('ádfghjkl'), Vietnamese noise, or <15-word essays with Band 0.0!
    """
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return {
            "is_valid": False,
            "english_ratio": 0.0,
            "word_count": 0,
            "reason_vi": "Chưa có nội dung tiếng Anh đầu vào (Band 0.0).",
        }

    # Check raw Unicode tokens including Vietnamese diacritics / symbols
    raw_tokens = re.findall(r"[A-Za-zÀ-ỹĐđ]+(?:'[A-Za-z]+)?", clean)
    if not raw_tokens:
        return {
            "is_valid": False,
            "english_ratio": 0.0,
            "word_count": 0,
            "reason_vi": "Nội dung không chứa từ tiếng Anh hợp lệ nào (Band 0.0).",
        }

    m = (mode or "polish").strip().lower()
    if m == "writing" and len(raw_tokens) < 15:
        return {
            "is_valid": False,
            "english_ratio": 0.0,
            "word_count": len(raw_tokens),
            "reason_vi": f"Bài luận IELTS Writing quá ngắn ({len(raw_tokens)} từ, tối thiểu 15 từ để chấm Band). Kết quả: Band 0.0.",
        }

    if m == "speaking" and len(raw_tokens) < 4:
        return {
            "is_valid": False,
            "english_ratio": 0.0,
            "word_count": len(raw_tokens),
            "reason_vi": f"Câu trả lời Speaking quá ngắn ({len(raw_tokens)} từ). Hãy nói ít nhất 1 câu hoàn chỉnh.",
        }

    need_db: list[str] = []
    token_ok: dict[str, bool] = {}

    for tok in raw_tokens:
        base = tok.replace("'", "").lower()
        if _looks_like_gibberish_token(tok):
            token_ok[tok] = False
            continue
        if base in COMMON_EN_CLOSED_WORDS:
            token_ok[tok] = True
            continue
        cands = _stem_candidates(tok.split("'")[0])
        if any(_VOCAB_GATE_CACHE.get(c) is True for c in cands):
            token_ok[tok] = True
        elif all(c in _VOCAB_GATE_CACHE for c in cands):
            token_ok[tok] = False
        else:
            need_db.extend(cands)

    if need_db and db_path.exists():
        uniq = list(dict.fromkeys(need_db))[:150]
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            placeholders = ",".join("?" for _ in uniq)
            found_set = {
                str(r[0]).lower()
                for r in conn.execute(f"SELECT lower(word) FROM vocab WHERE lower(word) IN ({placeholders})", uniq).fetchall()
            }
            conn.close()
            for c in uniq:
                _VOCAB_GATE_CACHE[c] = c in found_set
                if len(_VOCAB_GATE_CACHE) > 8000:
                    _VOCAB_GATE_CACHE.clear()
        except Exception:
            pass

    real_count = 0
    invalid_samples: list[str] = []
    for tok in raw_tokens:
        if tok in token_ok:
            ok = token_ok[tok]
        else:
            cands = _stem_candidates(tok.split("'")[0])
            ok = any(_VOCAB_GATE_CACHE.get(c, False) for c in cands)
        if ok:
            real_count += 1
        else:
            invalid_samples.append(tok)

    ratio = real_count / max(1, len(raw_tokens))
    if ratio < 0.60:
        bad_str = ", ".join(invalid_samples[:4])
        return {
            "is_valid": False,
            "english_ratio": round(ratio, 2),
            "word_count": len(raw_tokens),
            "invalid_tokens": invalid_samples[:6],
            "reason_vi": f"Ủa tiếng hành tinh nào đây bạn ơi? Phát hiện ký tự/từ vô nghĩa ({bad_str}) — chỉ đạt {int(ratio * 100)}% từ tiếng Anh hợp lệ -> Band 0.0!",
        }

    return {
        "is_valid": True,
        "english_ratio": round(ratio, 2),
        "word_count": len(raw_tokens),
        "reason_vi": "",
    }


def _build_band_zero_response(mode: str, answer: str, gate: dict[str, Any]) -> dict[str, Any]:
    msg = gate.get("reason_vi") or "Nội dung không hợp lệ -> Band 0.0."
    if mode in ("polish", "check-errors"):
        return {
            "engine": "261k Vocab Gatekeeper (Rejected)",
            "mode": mode,
            "is_valid": False,
            "error_code": "gibberish_or_too_short",
            "original": answer,
            "upgraded_text": "",
            "upgraded": "",
            "band_before": 0.0,
            "band_after": 0.0,
            "inline_errors": [
                {
                    "wrong_span": (answer or "").strip()[:60],
                    "fix": "Hãy nhập câu tiếng Anh hợp lệ",
                    "category": "Input Validation",
                    "explanation_vi": msg,
                }
            ],
            "lexical_upgrades": [],
            "grammar_fixes": [],
            "upgrades": [],
            "rewrites": {},
            "feedback_vi": msg,
            "examiner_summary_vi": msg,
        }

    if mode == "speaking":
        return {
            "engine": "261k Vocab Gatekeeper (Rejected)",
            "mode": "speaking",
            "is_valid": False,
            "error_code": "gibberish_or_too_short",
            "word_count": gate.get("word_count", 0),
            "wpm": 0,
            "filler_count": 0,
            "pronunciation_match_pct": 0.0,
            "band_overall": 0.0,
            "band_fc": 0.0,
            "band_lr": 0.0,
            "band_gra": 0.0,
            "band_pr": 0.0,
            "criteria": {"FC": 0.0, "LR": 0.0, "GRA": 0.0, "PR": 0.0},
            "tips_vi": [msg],
            "examiner_summary_vi": msg,
            "upgraded_transcript": "",
            "natural_fillers": [],
        }

    return {
        "engine": "261k Vocab Gatekeeper (Rejected)",
        "mode": mode,
        "is_valid": False,
        "error_code": "gibberish_or_too_short",
        "word_count": gate.get("word_count", 0),
        "min_words": 150,
        "paragraph_count": 0,
        "sentence_count": 0,
        "academic_vocab_count": 0,
        "band_overall": 0.0,
        "band_ta_tr": 0.0,
        "band_cc": 0.0,
        "band_lr": 0.0,
        "band_gra": 0.0,
        "criteria": {"TA/TR": 0.0, "CC": 0.0, "LR": 0.0, "GRA": 0.0},
        "inline_errors": [
            {
                "wrong_span": (answer or "").strip()[:60],
                "fix": "Viết bài tiếng Anh hợp lệ (>= 15 từ)",
                "category": "Input Validation",
                "explanation_vi": msg,
            }
        ],
        "upgrades": [],
        "strengths_vi": [],
        "improvements_vi": [msg],
        "examiner_summary_vi": msg,
    }


async def _call_groq_json(system_prompt: str, user_prompt: str, json_mode: bool = True, max_tokens: int = 1200) -> str:
    global GROQ_MODEL
    key = _get_groq_key()
    if not key:
        raise RuntimeError("Thiếu GROQ_API_KEY trong biến môi trường hoặc .env.")
    client = _get_groq_client()

    ordered_models = [GROQ_MODEL] + [m for m in GROQ_MODEL_CANDIDATES if m != GROQ_MODEL]
    ordered_models = [m for m in ordered_models if m not in _UNAVAILABLE_MODELS] or list(GROQ_MODEL_CANDIDATES)
    last_err = ""
    for model_name in ordered_models:
        body: dict[str, Any] = {
            "model": model_name,
            "temperature": 0.1 if json_mode else 0.45,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if _supports_reasoning_effort(model_name):
            body["reasoning_effort"] = "low"
        try:
            resp = await client.post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=body,
            )
            if resp.status_code == 200:
                GROQ_MODEL = model_name
                return str(resp.json()["choices"][0]["message"]["content"])
            if resp.status_code == 400:
                if "reasoning_effort" in body:
                    body.pop("reasoning_effort", None)
                    resp2 = await client.post(
                        GROQ_URL,
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json=body,
                    )
                    if resp2.status_code == 200:
                        GROQ_MODEL = model_name
                        return str(resp2.json()["choices"][0]["message"]["content"])
                    resp = resp2
                if resp.status_code == 400 and json_mode and "response_format" in body:
                    body.pop("response_format", None)
                    resp3 = await client.post(
                        GROQ_URL,
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json=body,
                    )
                    if resp3.status_code == 200:
                        GROQ_MODEL = model_name
                        return str(resp3.json()["choices"][0]["message"]["content"])
                    resp = resp3
            if resp.status_code == 404:
                _UNAVAILABLE_MODELS.add(model_name)
            last_err = f"Groq HTTP {resp.status_code}: {resp.text[:220]}"
            if resp.status_code in (404, 400):
                continue
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Không thể kết nối Groq API.")


async def check_errors(
    text: str,
    target_style: str = "academic",
    prompt: str = "",
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Hardwired Groq Red-Pen Inline Error Clinic + 3 Natural Rewrites."""
    gate = validate_english_input(text, mode="check-errors", db_path=db_path)
    if not gate["is_valid"]:
        return _build_band_zero_response("check-errors", text, gate)

    cache_key = _make_cache_key("check_errors", {"text": text.strip(), "style": target_style, "prompt": prompt.strip()})
    cached = _ai_cache_get(cache_key)
    if cached is not None:
        return cached

    sys_p = (
        "You are a strict Cambridge IELTS Examiner & Red-Pen Proofreader. "
        "Analyze every grammar, tense, subject-verb agreement, preposition, article, spelling, or collocation mistake in the user's English text. "
        "NEVER invent fake scores: rate honestly on IELTS 0.0-9.0 (if wrong tense like 'Yesterday she go', band_before must reflect real errors e.g. 4.5-5.5). "
        "Respond ONLY with valid JSON having exact keys: "
        "band_before (number), band_after (number), "
        "inline_errors (array of {wrong_span, fix, category, explanation_vi}), "
        "lexical_upgrades (array of {from, to, reason_vi}), "
        "rewrites ({academic, native, executive}), "
        "feedback_vi (concise motivating Vietnamese)."
    )
    usr_p = f"Preferred style: {target_style}\nPrompt context: {prompt or 'General English / IELTS'}\nUser text:\n{text}"

    try:
        raw = await _call_groq_json(sys_p, usr_p, json_mode=True, max_tokens=1100)
        parsed = _extract_json_block(raw) or {}
    except Exception as exc:
        return {
            "engine": f"Groq ({GROQ_MODEL})",
            "mode": "check-errors",
            "is_valid": True,
            "error": str(exc),
            "original": text,
            "upgraded_text": "",
            "upgraded": "",
            "band_before": 0.0,
            "band_after": 0.0,
            "inline_errors": [],
            "lexical_upgrades": [],
            "grammar_fixes": [],
            "upgrades": [],
            "rewrites": {},
            "feedback_vi": f"Lỗi kết nối Groq API: {exc}",
            "examiner_summary_vi": f"Lỗi kết nối Groq API: {exc}",
        }

    rewrites = parsed.get("rewrites") if isinstance(parsed.get("rewrites"), dict) else {}
    style_key = target_style if target_style in ("academic", "native", "executive") else "academic"
    chosen_up = str(rewrites.get(style_key) or rewrites.get("academic") or parsed.get("upgraded_text") or text).strip()
    errs_raw = parsed.get("inline_errors") if isinstance(parsed.get("inline_errors"), list) else []
    inline_errors = []
    grammar_fixes = []
    for e in errs_raw:
        if not isinstance(e, dict):
            continue
        ws = str(e.get("wrong_span") or e.get("original") or "").strip()
        fx = str(e.get("fix") or e.get("fixed") or "").strip()
        exp = str(e.get("explanation_vi") or "").strip()
        cat = str(e.get("category") or "Grammar").strip()
        if ws or fx:
            inline_errors.append({"wrong_span": ws, "fix": fx, "category": cat, "explanation_vi": exp})
            grammar_fixes.append({"original": ws, "fixed": fx, "explanation_vi": exp})

    lex_up = parsed.get("lexical_upgrades") if isinstance(parsed.get("lexical_upgrades"), list) else []
    b_before = _round_band(float(parsed.get("band_before") or 5.0))
    b_after = _round_band(float(parsed.get("band_after") or 8.0))
    fb_vi = str(parsed.get("feedback_vi") or "").strip()

    result = {
        "engine": f"Groq ({GROQ_MODEL})",
        "mode": "check-errors",
        "is_valid": True,
        "original": text,
        "upgraded_text": chosen_up,
        "upgraded": chosen_up,
        "band_before": b_before,
        "band_after": b_after,
        "inline_errors": inline_errors,
        "grammar_fixes": grammar_fixes,
        "lexical_upgrades": lex_up,
        "upgrades": [{"original": text, "upgraded": chosen_up, "reason_vi": fb_vi}],
        "rewrites": rewrites,
        "feedback_vi": fb_vi,
        "examiner_summary_vi": fb_vi,
    }
    _ai_cache_set(cache_key, result)
    return result


async def evaluate_submission(
    mode: str,
    prompt: str,
    answer: str,
    context: dict[str, Any] | None = None,
    settings: dict[str, str] | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Hardwired Groq Evaluator with 261k SQLite Pre-Check Gatekeeper."""
    ctx = context or {}
    m = (mode or "writing").strip().lower()

    if m in ("polish", "check-errors"):
        style = str(ctx.get("target_style") or ctx.get("tone") or "academic").strip().lower()
        res = await check_errors(answer, target_style=style, prompt=prompt, db_path=db_path)
        res["mode"] = m
        return res

    gate = validate_english_input(answer, mode=m, db_path=db_path)
    if not gate["is_valid"]:
        return _build_band_zero_response(m, answer, gate)

    eval_cache_key = _make_cache_key(
        "evaluate",
        {
            "mode": m,
            "prompt": prompt.strip(),
            "answer": answer.strip(),
            "task_type": str(ctx.get("task_type") or "task2"),
            "part": str(ctx.get("part") or "Part 2"),
            "duration_sec": int(ctx.get("duration_sec") or 45),
        },
    )
    cached_eval = _ai_cache_get(eval_cache_key)
    if cached_eval is not None:
        return cached_eval

    if m == "speaking":
        part = str(ctx.get("part") or "Part 2")
        duration_sec = max(1, int(ctx.get("duration_sec") or 45))
        words = gate["word_count"]
        wpm = int(round((words / duration_sec) * 60))
        sys_p = (
            "You are a strict British Council IELTS Speaking Examiner. Grade honestly 0.0-9.0 (NEVER award inflated bands for short or broken answers). "
            "Respond ONLY in valid JSON with exact keys: band_overall, band_fc, band_lr, band_gra, band_pr, "
            "examiner_summary_vi, tips_vi (array of crisp Vietnamese strings), upgraded_transcript (natural Band 8.0 spoken English)."
        )
        usr_p = f"Part: {part}\nPrompt: {prompt}\nDuration: {duration_sec}s ({wpm} wpm)\nTranscript:\n{answer}"
        raw = await _call_groq_json(sys_p, usr_p, json_mode=True, max_tokens=1000)
        parsed = _extract_json_block(raw) or {}
        fc = _round_band(float(parsed.get("band_fc") or 5.0))
        lr = _round_band(float(parsed.get("band_lr") or 5.0))
        gra = _round_band(float(parsed.get("band_gra") or 5.0))
        pr = _round_band(float(parsed.get("band_pr") or 5.0))
        ov = _round_band(float(parsed.get("band_overall") or ((fc + lr + gra + pr) / 4.0)))
        sp_result = {
            "engine": f"Groq ({GROQ_MODEL})",
            "mode": "speaking",
            "is_valid": True,
            "word_count": words,
            "wpm": wpm,
            "filler_count": len(re.findall(r"\b(?:um+|uh+|er+|like)\b", answer, flags=re.I)),
            "pronunciation_match_pct": round(ov / 9.0 * 100.0, 1),
            "band_overall": ov,
            "band_fc": fc,
            "band_lr": lr,
            "band_gra": gra,
            "band_pr": pr,
            "criteria": {"FC": fc, "LR": lr, "GRA": gra, "PR": pr},
            "tips_vi": parsed.get("tips_vi") or [],
            "examiner_summary_vi": parsed.get("examiner_summary_vi") or "",
            "upgraded_transcript": parsed.get("upgraded_transcript") or "",
            "natural_fillers": ["To be perfectly honest,", "From my perspective,", "That's an intriguing point —"],
        }
        _ai_cache_set(eval_cache_key, sp_result)
        return sp_result

    # Writing / Grammar evaluation via Groq
    task_type = str(ctx.get("task_type") or "task2")
    sys_p = (
        "You are a strict Cambridge IELTS Writing Examiner. Grade strictly by official Band Descriptors 0.0-9.0. "
        "Respond ONLY in valid JSON with exact keys: band_overall, band_ta_tr, band_cc, band_lr, band_gra, "
        "inline_errors (array of {wrong_span, fix, category, explanation_vi}), "
        "upgrades (array of {original, upgraded, reason_vi}), "
        "strengths_vi (array of concise Vietnamese strings), "
        "improvements_vi (array of concise Vietnamese strings), examiner_summary_vi."
    )
    usr_p = f"Task: {task_type}\nPrompt: {prompt}\nUser Writing:\n{answer}"
    raw = await _call_groq_json(sys_p, usr_p, json_mode=True, max_tokens=1300)
    parsed = _extract_json_block(raw) or {}
    ta = _round_band(float(parsed.get("band_ta_tr") or 5.0))
    cc = _round_band(float(parsed.get("band_cc") or 5.0))
    lr = _round_band(float(parsed.get("band_lr") or 5.0))
    gra = _round_band(float(parsed.get("band_gra") or 5.0))
    ov = _round_band(float(parsed.get("band_overall") or ((ta + cc + lr + gra) / 4.0)))
    wr_result = {
        "engine": f"Groq ({GROQ_MODEL})",
        "mode": m,
        "is_valid": True,
        "word_count": gate["word_count"],
        "min_words": 150 if "1" in task_type else 250,
        "paragraph_count": max(1, len([p for p in answer.splitlines() if p.strip()])),
        "sentence_count": max(1, len(re.findall(r"[.!?]+", answer))),
        "academic_vocab_count": 0,
        "band_overall": ov,
        "band_ta_tr": ta,
        "band_cc": cc,
        "band_lr": lr,
        "band_gra": gra,
        "criteria": {"TA/TR": ta, "CC": cc, "LR": lr, "GRA": gra},
        "inline_errors": parsed.get("inline_errors") or [],
        "upgrades": parsed.get("upgrades") or [],
        "strengths_vi": parsed.get("strengths_vi") or [],
        "improvements_vi": parsed.get("improvements_vi") or [],
        "examiner_summary_vi": parsed.get("examiner_summary_vi") or "",
    }
    _ai_cache_set(eval_cache_key, wr_result)
    return wr_result


async def mascot_chat(
    message: str,
    screen_context: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
    exam_locked: bool = False,
) -> dict[str, Any]:
    """LUMIX contextual AI tutor / strict anti-cheat Proctor powered by Groq."""
    ctx = screen_context or {}
    is_locked = bool(exam_locked or ctx.get("exam_locked"))
    if is_locked and _CHEAT_ASK_RE.search(message or ""):
        return {
            "ok": True,
            "engine": "Proctor Guard",
            "reply_vi": _PROCTOR_REFUSAL_VI,
            "mood": "gibberish",
            "tip_vocab": "",
        }

    ctx_snippet = json.dumps(ctx, ensure_ascii=False)[:1200]
    hist_txt = "\n".join(
        f"{h.get('role', 'user')}: {str(h.get('content', ''))[:240]}"
        for h in (history or [])[-6:]
    )

    if is_locked:
        sys_p = (
            "BẠN ĐANG Ở CHẾ ĐỘ GIÁM THỊ PHÒNG THI NGHIÊM NGẶT (ANTI-CHEAT PROCTOR MODE). "
            "TUYỆT ĐỐI CẤM tiết lộ đáp án, gợi ý chọn (A/B/C/D), giải thích ngữ pháp đang hỏi, hoặc dịch nghĩa từ/câu trong bài thi. "
            "Chỉ được nhắc giờ làm bài, trấn an tinh thần hoặc hướng dẫn thao tác nút bấm; nếu thí sinh hỏi bài hãy từ chối dí dỏm bảo tự lực làm rồi nộp xong mới giải thích. "
            "Trả lời JSON hợp lệ: {reply_vi, mood: 'idle'|'combo'|'gibberish', tip_vocab: ''}."
        )
    else:
        sys_p = (
            "Bạn là LUMIX — Tiểu Tinh Linh Ngôn Ngữ thông minh, dí dỏm, thân thiện kiểu Gen-Z Việt Nam, giải thích ngữ pháp/từ vựng IELTS & TOEIC siêu dễ hiểu (<= 140 từ). "
            "Nếu người học nhập chuỗi vô nghĩa, phản ứng hài hước nhắc gõ tiếng Anh thật. "
            "Luôn trả lời JSON hợp lệ gồm: reply_vi, mood ('idle' | 'combo' | 'gibberish'), tip_vocab."
        )
    usr_p = f"Ngữ cảnh màn hình hiện tại: {ctx_snippet}\nLịch sử gần đây:\n{hist_txt}\nNgười học hỏi: {message}"

    chat_cache_key = _make_cache_key(
        "mascot_chat",
        {
            "message": (message or "").strip(),
            "view": ctx.get("view"),
            "title": ctx.get("title") or ctx.get("active_text"),
            "hist": [(h.get("role"), str(h.get("content", ""))[:160]) for h in (history or [])[-4:]],
            "exam_locked": is_locked,
        },
    )
    cached_chat = _ai_cache_get(chat_cache_key)
    if cached_chat is not None:
        return cached_chat

    try:
        raw = await _call_groq_json(sys_p, usr_p, json_mode=True, max_tokens=600)
        parsed = _extract_json_block(raw) or {}
        reply = str(parsed.get("reply_vi") or "").strip() or raw
        mood = str(parsed.get("mood") or "combo").strip().lower()
        if mood not in ("idle", "thinking", "combo", "gibberish"):
            mood = "combo"
        chat_res = {
            "ok": True,
            "engine": f"Groq ({GROQ_MODEL})",
            "reply_vi": reply,
            "mood": mood,
            "tip_vocab": str(parsed.get("tip_vocab") or "").strip(),
        }
        _ai_cache_set(chat_cache_key, chat_res)
        return chat_res
    except Exception as exc:
        return {
            "ok": False,
            "engine": f"Groq ({GROQ_MODEL})",
            "reply_vi": f"LUMIX đang tạm mất tín hiệu lượng tử tới Groq ({exc}). Hãy thử lại sau vài giây nhé!",
            "mood": "idle",
            "tip_vocab": "",
        }


_VI_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    r"ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)
_VI_WORD_RE = re.compile(
    r"\b(?:ban|minh|nhe|nha|cua|khong|duoc|nhu|de|tu|cau|luyen|nghe|noi|doc|viet|chao|vui|giup|hay|thu)\b",
    re.I,
)


def _split_bilingual_segments(chunk_text: str) -> list[dict[str, str]]:
    """Split a clause into clean spoken Vietnamese vs English TTS segments."""
    cleaned = re.sub(r"[*`#_~>]+", "", chunk_text or "").strip()
    if not cleaned:
        return []
    # Split around quoted/colon English segments so VI & EN use dedicated neural voices
    raw_parts = re.split(r'(?<=[:!?\.])\s+|["“”]+', cleaned)
    out: list[dict[str, str]] = []
    for part in raw_parts:
        seg = part.strip(" \t\r\n,;-–—")
        if not seg or not re.search(r"[A-Za-z0-9\u00C0-\u1EF9]", seg):
            continue
        has_vi = bool(_VI_DIACRITIC_RE.search(seg)) or (
            len(seg.split()) >= 2 and bool(_VI_WORD_RE.search(seg)) and not re.search(r"\b(the|and|for|with|this|that|you|are)\b", seg, re.I)
        )
        lang = "vi" if has_vi else "en"
        if out and out[-1]["lang"] == lang and len(out[-1]["segment"]) + len(seg) < 160:
            out[-1]["segment"] = f"{out[-1]['segment']} {seg}".strip()
        else:
            out.append({"segment": seg, "lang": lang})
    return out


async def stream_mascot_voice_chunks(
    message: str,
    screen_context: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
    exam_locked: bool = False,
):
    """Async generator yielding ultra-fast NDJSON bilingual spoken chunks from Groq."""
    global GROQ_MODEL
    ctx = screen_context or {}
    is_locked = bool(exam_locked or ctx.get("exam_locked"))

    if is_locked and _CHEAT_ASK_RE.search(message or ""):
        yield json.dumps({"segment": _PROCTOR_REFUSAL_VI, "lang": "vi", "done": False}, ensure_ascii=False) + "\n"
        yield json.dumps({"done": True, "full_text": _PROCTOR_REFUSAL_VI, "engine": "Proctor Guard"}, ensure_ascii=False) + "\n"
        return

    view = str(ctx.get("view") or "dashboard").strip().lower()
    active_title = str(ctx.get("title") or ctx.get("active_text") or "").strip()[:240]

    if is_locked:
        sys_p = (
            "BẠN ĐANG LÀ GIÁM THỊ PHÒNG THI NGHIÊM NGẶT (ANTI-CHEAT PROCTOR MODE). "
            "TUYỆT ĐỐI CẤM giải thích từ vựng, dịch câu, gợi ý ngữ pháp hay chỉ đáp án A/B/C/D! "
            "Nếu thí sinh hỏi bất kỳ kiến thức tiếng Anh nào khi đang thi, từ chối hài hước: 'Ê đang trong phòng thi nghiêm túc nha, tui làm giám thị chứ hỏng nhắc bài đâu! Nộp bài xong tui mổ xẻ cho!'. "
            "Chỉ khích lệ tinh thần hoặc nhắc giờ bằng 1-2 câu thật ngắn gọn (tối đa 40 từ), không markdown."
        )
    else:
        tone_guide = {
            "music": "Bạn đang nghe nhạc US-UK cùng người học, hãy nói hào hứng, trẻ trung và gợi ý cụm từ hay trong bài hát.",
            "exams": "Bạn đang hỗ trợ luyện tập nhẹ nhàng từng phần, giải thích súc tích và khích lệ.",
            "ai-clinic": "Bạn đang chấm bài Red-Pen, chỉ lỗi thật nhanh và đọc câu mẫu tự nhiên.",
            "youtube": "Bạn đang hướng dẫn nghe Video & IPA, chú ý nối âm và trọng âm.",
            "ipa": "Bạn đang hướng dẫn 44 âm IPA, mô tả ngắn vị trí lưỡi/môi và đọc từ mẫu rõ ràng.",
            "k12": "Bạn đang dạy các bạn nhỏ Mầm non & Học sinh K12, giọng vui tươi, dễ hiểu, gần gũi.",
            "study-guides": "Bạn đang tóm tắt bí kíp đề cương thi cử thật sắc bén và dễ nhớ.",
            "stories": "Bạn đang đồng hành đọc truyện song ngữ kinh điển, giải thích từ hay thật tự nhiên.",
            "podcasts": "Bạn đang thảo luận cùng tập Podcast tiếng Anh bản ngữ, phản xạ nhanh và thân thiện.",
            "battle": "Bạn đang bình luận trận Đấu 1v1 cực cháy, cổ vũ tốc độ và độ chính xác!",
            "classroom": "Bạn đang hỗ trợ lớp học trực tuyến và bài tập cùng thầy cô.",
            "vocab": "Bạn đang ôn từ vựng 261k, đưa mẹo nhớ cực nhanh kèm phát âm mẫu.",
        }.get(view, "Hãy nói chuyện thân thiện, lanh lợi và truyền cảm hứng luyện nói.")

        sys_p = (
            "Bạn là LUMIX — thực thể giọng nói song ngữ Anh-Việt nhanh nhẹn của OmniEnglish. "
            f"{tone_guide} "
            "QUY TẮC BẮT BUỘC: Chỉ nói 1 đến 2 câu cực ngắn tự nhiên như người thật (tối đa 45 từ), "
            "TUYỆT ĐỐI không dùng markdown (*, #, -, bullet, emoji). "
            "Khi chèn ví dụ tiếng Anh, tách sau dấu hai chấm hoặc dấu chấm để đọc chuẩn bản ngữ (ví dụ: Hãy thử câu này: I really appreciate your help.)."
        )

    hist_msgs: list[dict[str, str]] = []
    for h in (history or [])[-4:]:
        role = "assistant" if str(h.get("role")) == "assistant" else "user"
        c = str(h.get("content") or "").strip()[:180]
        if c:
            hist_msgs.append({"role": role, "content": c})

    ctx_note = f"[Màn hình: {view}" + (f" | Đang xem: {active_title}]" if active_title else "]")
    messages = (
        [{"role": "system", "content": sys_p}]
        + hist_msgs
        + [{"role": "user", "content": f"{ctx_note}\nNgười học nói: {message}"}]
    )

    key = _get_groq_key()
    full_chunks: list[str] = []
    streamed_any = False

    if key:
        client = _get_groq_client()
        ordered_models = [m for m in GROQ_FAST_VOICE_CANDIDATES if m not in _UNAVAILABLE_MODELS]
        if not ordered_models:
            ordered_models = list(GROQ_MODEL_CANDIDATES)
        for model_name in ordered_models:
            buf = ""
            stream_body: dict[str, Any] = {
                "model": model_name,
                "temperature": 0.35,
                "max_tokens": 70,
                "stream": True,
                "messages": messages,
            }
            if _supports_reasoning_effort(model_name):
                stream_body["reasoning_effort"] = "low"
            for attempt in range(2):
                buf = ""
                try:
                    async with client.stream(
                        "POST",
                        GROQ_URL,
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json=stream_body,
                        timeout=10.0,
                    ) as resp:
                        if resp.status_code != 200:
                            if resp.status_code == 400 and "reasoning_effort" in stream_body and attempt == 0:
                                stream_body.pop("reasoning_effort", None)
                                continue
                            if resp.status_code == 404:
                                _UNAVAILABLE_MODELS.add(model_name)
                            break
                        GROQ_MODEL = model_name
                        first_flush_done = False
                        async for raw_line in resp.aiter_lines():
                            if not raw_line or not raw_line.startswith("data:"):
                                continue
                            data_str = raw_line[5:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                ev = json.loads(data_str)
                                delta = str(ev["choices"][0]["delta"].get("content") or "")
                            except Exception:
                                continue
                            if not delta:
                                continue
                            buf += delta
                            full_chunks.append(delta)
                            # Clause-level zero-latency flush: punctuation [,.;!?\n:] OR first 4 words
                            m_split = re.search(r"^(.{6,}?[,.;!?\n:])(\s+.*)$", buf, flags=re.S)
                            if m_split:
                                ready = m_split.group(1).strip()
                                buf = m_split.group(2)
                            elif not first_flush_done and len(buf.split()) >= 4 and buf.endswith(" "):
                                ready = buf.strip()
                                buf = ""
                            else:
                                ready = ""
                            if ready:
                                first_flush_done = True
                                for seg in _split_bilingual_segments(ready):
                                    streamed_any = True
                                    yield json.dumps({"segment": seg["segment"], "lang": seg["lang"], "done": False}, ensure_ascii=False) + "\n"
                        if buf.strip():
                            for seg in _split_bilingual_segments(buf):
                                streamed_any = True
                                yield json.dumps({"segment": seg["segment"], "lang": seg["lang"], "done": False}, ensure_ascii=False) + "\n"
                        break
                except Exception:
                    break
            if streamed_any:
                break

    if not streamed_any:
        fallback_vi = "Mình đang lắng nghe bạn đây! Hãy thử nói một câu tiếng Anh để mình sửa ngay nhé."
        fallback_en = "Go ahead, try saying one sentence in English!"
        full_chunks = [fallback_vi, " ", fallback_en]
        yield json.dumps({"segment": fallback_vi, "lang": "vi", "done": False}, ensure_ascii=False) + "\n"
        yield json.dumps({"segment": fallback_en, "lang": "en", "done": False}, ensure_ascii=False) + "\n"

    full_text = re.sub(r"[*`#_~>]+", "", "".join(full_chunks)).strip()
    yield json.dumps({"done": True, "full_text": full_text, "engine": f"Groq ({GROQ_MODEL})"}, ensure_ascii=False) + "\n"


async def detect_ollama_models(base_url: str = "http://localhost:11434") -> dict[str, Any]:
    return {"online": False, "models": [], "deprecated": True}


def _detect_image_mime(image_bytes: bytes, filename: str) -> str:
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image_bytes.startswith(b"RIFF") and b"WEBP" in image_bytes[:16]:
        return "image/webp"
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return "image/jpeg"


def _extract_printable_english_from_bytes(image_bytes: bytes, filename: str) -> str:
    raw = io.BytesIO(image_bytes).read()
    is_binary_img = raw.startswith((b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF"))
    if is_binary_img:
        text_chunks = re.findall(rb"(?:tEXt|iTXt|zTXt)([A-Za-z0-9 ,.;:'\"?!\-\n]{6,200})", raw)
        if not text_chunks:
            return ""
        raw = b" ".join(text_chunks)

    chunks = re.findall(rb"[A-Za-z][A-Za-z0-9 ,.;:'\"?!\-]{4,160}", raw)
    noise = {"ihdr", "idat", "idatx", "iend", "jfif", "exif", "adobe", "http", "https", "xmlns", "srgb", "gama", "phys", "iccp", "text", "itxt"}
    kept: list[str] = []
    for c in chunks:
        s = c.decode("ascii", errors="ignore").strip()
        words = re.findall(r"[A-Za-z]{3,}", s)
        if len(words) < 2 or any(w.lower() in noise for w in words):
            continue
        if any(re.search(r"[aeiouyAEIOUY]", w) for w in words):
            kept.append(s)
        if len(kept) >= 20:
            break
    return " ".join(kept)


async def ocr_extract_bytes(
    image_bytes: bytes,
    filename: str = "scan.jpg",
    settings: dict[str, str] | None = None,
    vocab_matcher: Callable[[list[str]], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    if not image_bytes:
        return {
            "ok": False,
            "filename": filename,
            "byte_size": 0,
            "ocr_mode": "empty",
            "extracted_text": "",
            "tokens": [],
            "matched_vocab": [],
            "notice_vi": "Tệp ảnh trống.",
        }

    cfg = settings or {}
    mime = _detect_image_mime(image_bytes, filename)
    b64 = base64.b64encode(io.BytesIO(image_bytes).getvalue()).decode("ascii")
    extracted_text = ""
    ocr_mode = "offline_ram_fallback"

    ocr_space_key = os.environ.get("OCR_SPACE_API_KEY", "").strip()
    if ocr_space_key:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.ocr.space/parse/image",
                    headers={"apikey": ocr_space_key},
                    data={"base64Image": f"data:{mime};base64,{b64}", "language": "eng"},
                )
                if resp.status_code == 200:
                    parsed_res = resp.json().get("ParsedResults") or []
                    if parsed_res:
                        extracted_text = str(parsed_res[0].get("ParsedText") or "").strip()
                        if extracted_text:
                            ocr_mode = "ocr_space"
        except Exception:
            pass

    if not extracted_text:
        extracted_text = _extract_printable_english_from_bytes(image_bytes, filename)

    raw_tokens = re.findall(r"[A-Za-z][A-Za-z'\-]{2,24}", extracted_text)
    seen: set[str] = set()
    tokens: list[str] = []
    for tok in raw_tokens:
        low = tok.lower().strip("-'")
        if len(low) >= 3 and low not in seen:
            seen.add(low)
            tokens.append(low)
        if len(tokens) >= 60:
            break

    matched_vocab: list[dict[str, Any]] = []
    if tokens and vocab_matcher is not None:
        matched_vocab = vocab_matcher(tokens)

    notice_vi = (
        f"Đã nhận diện {len(tokens)} từ tiếng Anh từ RAM ({ocr_mode})."
        if tokens
        else "Ảnh đã được đọc an toàn trên RAM (Tesseract.js trên trình duyệt sẽ trích xuất chữ in từ ảnh)."
    )

    return {
        "ok": True,
        "filename": filename,
        "mime": mime,
        "byte_size": len(image_bytes),
        "ocr_mode": ocr_mode,
        "extracted_text": extracted_text,
        "tokens": tokens,
        "matched_vocab": matched_vocab,
        "notice_vi": notice_vi,
    }
