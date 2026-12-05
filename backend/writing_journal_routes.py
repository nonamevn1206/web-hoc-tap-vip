"""
Zopalish V5.6 — Writing Batch-Grade & User-Isolated Error Journal Router.

Provides:
  - `POST /api/writing/batch-grade`
  - `GET  /api/writing/error-journal`
  - `POST /api/writing/error-journal/{entry_id}/resolve`
  - `DELETE /api/writing/error-journal/{entry_id}`

Strict server-enforced user isolation:
  - Caller identity is resolved exclusively via `backend.server.resolve_user_id`
    (verified Bearer JWT `sub` or HMAC-signed HttpOnly `zopa_sid` guest cookie),
    never from client-supplied `owner_id` / `user_id` / `?client_uid=`.
  - All `writing_error_journal` rows are scoped to `owner_id`, returning
    HTTP 403 on cross-user resolve/delete and HTTP 404 when nonexistent.
"""
from __future__ import annotations

import asyncio
import difflib
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jwt
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.cloud_user_db import cloud_db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ULTRA_DB_PATH = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
GUEST_COOKIE_NAME = "zopa_sid"
JWT_ALGO = "HS256"

router = APIRouter(tags=["writing-journal"])

_TABLE_INIT_LOCK = asyncio.Lock()
_TABLE_INITIALIZED_BACKEND: str | None = None

# Bidirectional UK <-> US spelling pairs (canonicalized to US form for matching)
_UK_TO_US_MAP: dict[str, str] = {
    "colour": "color",
    "colours": "colors",
    "coloured": "colored",
    "colouring": "coloring",
    "colourful": "colorful",
    "favour": "favor",
    "favours": "favors",
    "favoured": "favored",
    "favouring": "favoring",
    "favourite": "favorite",
    "favourites": "favorites",
    "favourable": "favorable",
    "honour": "honor",
    "honours": "honors",
    "honoured": "honored",
    "honouring": "honoring",
    "honourable": "honorable",
    "humour": "humor",
    "humours": "humors",
    "humoured": "humored",
    "humorous": "humorous",
    "labour": "labor",
    "labours": "labors",
    "laboured": "labored",
    "labouring": "laboring",
    "neighbour": "neighbor",
    "neighbours": "neighbors",
    "neighbouring": "neighboring",
    "neighbourhood": "neighborhood",
    "behaviour": "behavior",
    "behaviours": "behaviors",
    "behavioural": "behavioral",
    "flavour": "flavor",
    "flavours": "flavors",
    "flavoured": "flavored",
    "harbour": "harbor",
    "harbours": "harbors",
    "rumour": "rumor",
    "rumours": "rumors",
    "rumoured": "rumored",
    "valour": "valor",
    "vigour": "vigor",
    "splendour": "splendor",
    "odour": "odor",
    "savour": "savor",
    "analyse": "analyze",
    "analyses": "analyzes",
    "analysed": "analyzed",
    "analysing": "analyzing",
    "paralyse": "paralyze",
    "paralysed": "paralyzed",
    "catalyse": "catalyze",
    "organise": "organize",
    "organises": "organizes",
    "organised": "organized",
    "organising": "organizing",
    "organisation": "organization",
    "organisations": "organizations",
    "realise": "realize",
    "realises": "realizes",
    "realised": "realized",
    "realising": "realizing",
    "recognise": "recognize",
    "recognises": "recognizes",
    "recognised": "recognized",
    "recognising": "recognizing",
    "apologise": "apologize",
    "apologises": "apologizes",
    "apologised": "apologized",
    "apologising": "apologizing",
    "emphasise": "emphasize",
    "emphasises": "emphasizes",
    "emphasised": "emphasized",
    "emphasising": "emphasizing",
    "minimise": "minimize",
    "maximise": "maximize",
    "prioritise": "prioritize",
    "prioritised": "prioritized",
    "criticise": "criticize",
    "criticised": "criticized",
    "memorise": "memorize",
    "memorised": "memorized",
    "modernise": "modernize",
    "specialise": "specialize",
    "specialised": "specialized",
    "summarise": "summarize",
    "summarised": "summarized",
    "utilisation": "utilization",
    "utilise": "utilize",
    "utilised": "utilized",
    "practise": "practice",
    "practised": "practiced",
    "practising": "practicing",
    "centre": "center",
    "centres": "centers",
    "centred": "centered",
    "theatre": "theater",
    "theatres": "theaters",
    "metre": "meter",
    "metres": "meters",
    "kilometre": "kilometer",
    "kilometres": "kilometers",
    "litre": "liter",
    "litres": "liters",
    "fibre": "fiber",
    "fibres": "fibers",
    "sombre": "somber",
    "travelling": "traveling",
    "travelled": "traveled",
    "traveller": "traveler",
    "travellers": "travelers",
    "cancelling": "canceling",
    "cancelled": "canceled",
    "labelling": "labeling",
    "labelled": "labeled",
    "modelling": "modeling",
    "modelled": "modeled",
    "quarrelling": "quarreling",
    "quarrelled": "quarreled",
    "counselled": "counseled",
    "counselling": "counseling",
    "counsellor": "counselor",
    "programme": "program",
    "programmes": "programs",
    "catalogue": "catalog",
    "catalogues": "catalogs",
    "dialogue": "dialog",
    "dialogues": "dialogs",
    "defence": "defense",
    "offence": "offense",
    "licence": "license",
    "licences": "licenses",
    "pretence": "pretense",
    "cheque": "check",
    "cheques": "checks",
    "grey": "gray",
    "plough": "plow",
    "tyre": "tire",
    "tyres": "tires",
    "aeroplane": "airplane",
    "aeroplanes": "airplanes",
    "aluminium": "aluminum",
    "jewellery": "jewelry",
    "pyjamas": "pajamas",
    "maths": "math",
    "fulfil": "fulfill",
    "fulfilled": "fulfilled",
    "fulfilment": "fulfillment",
    "skilful": "skillful",
    "wilful": "willful",
    "enrol": "enroll",
    "enrolment": "enrollment",
    "ageing": "aging",
    "judgement": "judgment",
    "acknowledgement": "acknowledgment",
    "connexion": "connection",
    "encyclopaedia": "encyclopedia",
    "paediatric": "pediatric",
    "manoeuvre": "maneuver",
    "storey": "story",
}

_CONTRACTION_PAIRS: tuple[tuple[str, str], ...] = (
    ("don't", "do not"),
    ("doesn't", "does not"),
    ("didn't", "did not"),
    ("won't", "will not"),
    ("wouldn't", "would not"),
    ("can't", "cannot"),
    ("can not", "cannot"),
    ("couldn't", "could not"),
    ("shouldn't", "should not"),
    ("mustn't", "must not"),
    ("needn't", "need not"),
    ("mightn't", "might not"),
    ("shan't", "shall not"),
    ("isn't", "is not"),
    ("aren't", "are not"),
    ("wasn't", "was not"),
    ("weren't", "were not"),
    ("haven't", "have not"),
    ("hasn't", "has not"),
    ("hadn't", "had not"),
    ("i'm", "i am"),
    ("you're", "you are"),
    ("we're", "we are"),
    ("they're", "they are"),
    ("it's", "it is"),
    ("he's", "he is"),
    ("she's", "she is"),
    ("that's", "that is"),
    ("there's", "there is"),
    ("here's", "here is"),
    ("what's", "what is"),
    ("who's", "who is"),
    ("where's", "where is"),
    ("when's", "when is"),
    ("how's", "how is"),
    ("i've", "i have"),
    ("you've", "you have"),
    ("we've", "we have"),
    ("they've", "they have"),
    ("could've", "could have"),
    ("would've", "would have"),
    ("should've", "should have"),
    ("i'll", "i will"),
    ("you'll", "you will"),
    ("he'll", "he will"),
    ("she'll", "she will"),
    ("it'll", "it will"),
    ("we'll", "we will"),
    ("they'll", "they will"),
    ("that'll", "that will"),
    ("there'll", "there will"),
    ("i'd", "i would"),
    ("you'd", "you would"),
    ("he'd", "he would"),
    ("she'd", "she would"),
    ("we'd", "we would"),
    ("they'd", "they would"),
    ("let's", "let us"),
)


def _fallback_resolve_jwt_secret() -> str:
    env_sec = os.environ.get("JWT_SECRET", "").strip()
    if env_sec:
        return env_sec
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    if key_file.exists():
        try:
            saved = key_file.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
        except Exception:
            pass
    return ""


def _resolve_caller_uid(request: Request) -> str:
    """Delegate to `backend.server.resolve_user_id` when mounted, with identical fallback."""
    srv = sys.modules.get("backend.server")
    if srv is not None and hasattr(srv, "resolve_user_id"):
        return str(srv.resolve_user_id(request))

    secret = _fallback_resolve_jwt_secret()
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer ") and secret:
        token = auth[7:].strip()
        if token:
            try:
                decoded = jwt.decode(token, secret, algorithms=[JWT_ALGO])
                sub = str(decoded.get("sub") or "").strip()
                clean = re.sub(r"[^A-Za-z0-9_\-\.]", "", sub)[:64]
                if clean:
                    return clean
            except Exception:
                pass

    state_uid = getattr(getattr(request, "state", None), "resolved_uid", "")
    if state_uid:
        return str(state_uid)

    raw_cookie = request.cookies.get(GUEST_COOKIE_NAME, "")
    if raw_cookie and "." in raw_cookie and secret:
        gid, sig = raw_cookie.rsplit(".", 1)
        if re.fullmatch(r"g_[A-Za-z0-9]{16,40}", gid):
            expected = hmac.new(secret.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
            if hmac.compare_digest(sig, expected):
                return gid

    return f"g_{secrets.token_hex(12)}"


async def _ensure_journal_table() -> None:
    """Create `writing_error_journal` idempotently on `cloud_db`."""
    global _TABLE_INITIALIZED_BACKEND
    if not cloud_db._initialized:
        await cloud_db.init()
    if _TABLE_INITIALIZED_BACKEND == cloud_db.backend:
        return
    async with _TABLE_INIT_LOCK:
        if _TABLE_INITIALIZED_BACKEND == cloud_db.backend:
            return
        pk_def = "SERIAL PRIMARY KEY" if cloud_db.backend == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
        now_def = "CURRENT_TIMESTAMP::text" if cloud_db.backend == "postgres" else "(datetime('now'))"
        await cloud_db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS writing_error_journal (
                id {pk_def},
                owner_id TEXT NOT NULL,
                lesson_id TEXT NOT NULL DEFAULT '',
                item_id TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL DEFAULT 'writing_academy',
                prompt TEXT NOT NULL DEFAULT '',
                user_answer TEXT NOT NULL DEFAULT '',
                expected_answer TEXT NOT NULL DEFAULT '',
                accepted_variants_json TEXT NOT NULL DEFAULT '[]',
                resolved INTEGER NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT {now_def}
            )
            """,
            (),
        )
        try:
            await cloud_db.execute(
                "CREATE INDEX IF NOT EXISTS idx_wej_owner ON writing_error_journal(owner_id, resolved, updated_at DESC)",
                (),
            )
        except Exception:
            pass
        _TABLE_INITIALIZED_BACKEND = cloud_db.backend


def normalize_writing_answer(text: str) -> str:
    """
    Normalize whitespace, casing, punctuation, common English contractions,
    and UK/US spelling variants for fair deterministic grading.
    """
    s = (text or "").strip().lower()
    if not s:
        return ""
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    for contracted, expanded in _CONTRACTION_PAIRS:
        s = re.sub(r"\b" + re.escape(contracted) + r"\b", expanded, s)
    s = re.sub(r"[.,!?;:\"'`()\[\]{}—–\-]+", " ", s)
    tokens = [_UK_TO_US_MAP.get(tok, tok) for tok in s.split()]
    return " ".join(tokens)


def _build_diff_hint(user_ans: str, expected: str) -> str:
    u_raw = (user_ans or "").strip()
    if not u_raw:
        return "Chưa nhập câu trả lời."
    if not expected:
        return ""
    u_words = normalize_writing_answer(u_raw).split()
    e_words = normalize_writing_answer(expected).split()
    sm = difflib.SequenceMatcher(None, u_words, e_words)
    missing: list[str] = []
    extra: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete"):
            extra.extend(u_words[i1:i2])
        if tag in ("replace", "insert"):
            missing.extend(e_words[j1:j2])
    parts: list[str] = []
    if missing:
        parts.append("Thiếu/cần sửa thành: " + " ".join(missing[:6]))
    if extra:
        parts.append("Thừa/chưa khớp: " + " ".join(extra[:6]))
    return " · ".join(parts) if parts else "Kiểm tra lại trật tự từ hoặc chính tả."


def _load_ultra_ground_truth(
    lesson_id: str,
    item_ids: list[str],
    mode: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Read authoritative accepted answers from `ultra_curriculum.sqlite` (read-only)."""
    if not ULTRA_DB_PATH.is_file():
        return {}, []
    conn = sqlite3.connect(ULTRA_DB_PATH.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        by_id: dict[str, dict[str, Any]] = {}
        lesson_rows: list[dict[str, Any]] = []
        if lesson_id and mode == "writing_academy":
            for r in conn.execute(
                "SELECT id, lesson_id, prompt, accepted_answers_json, explanation_vi FROM writing_academy_exercises WHERE lesson_id = ? ORDER BY order_index ASC",
                (lesson_id,),
            ):
                d = dict(r)
                d["accepted_answers"] = json.loads(d.pop("accepted_answers_json", "[]") or "[]")
                lesson_rows.append(d)
                by_id[d["id"]] = d

        clean_ids = [i for i in dict.fromkeys(item_ids) if i and i not in by_id]
        if clean_ids:
            placeholders = ",".join("?" for _ in clean_ids)
            for r in conn.execute(
                f"SELECT id, lesson_id, prompt, accepted_answers_json, explanation_vi FROM writing_academy_exercises WHERE id IN ({placeholders})",
                clean_ids,
            ):
                d = dict(r)
                d["accepted_answers"] = json.loads(d.pop("accepted_answers_json", "[]") or "[]")
                by_id[d["id"]] = d

            remaining = [i for i in clean_ids if i not in by_id]
            if remaining:
                ph2 = ",".join("?" for _ in remaining)
                for r in conn.execute(
                    f"SELECT id, category, prompt, accepted_answers_json, explanation_vi FROM sentence_transformations WHERE id IN ({ph2})",
                    remaining,
                ):
                    d = dict(r)
                    d["accepted_answers"] = json.loads(d.pop("accepted_answers_json", "[]") or "[]")
                    d["lesson_id"] = d.get("category", "")
                    by_id[d["id"]] = d
        return by_id, lesson_rows
    finally:
        conn.close()


class BatchGradeItem(BaseModel):
    item_id: str = Field(..., min_length=1, max_length=128)
    lesson_id: str = Field("", max_length=128)
    prompt: str = Field("", max_length=2000)
    user_answer: str = Field("", max_length=4000)
    expected: str = Field("", max_length=4000)
    equivalents: list[str] = Field(default_factory=list)
    explanation_vi: str = Field("", max_length=2000)


class BatchGradeRequest(BaseModel):
    mode: str = Field("writing_academy", max_length=64)
    lesson_id: str = Field("", max_length=128)
    items: list[BatchGradeItem] = Field(default_factory=list)
    answers: dict[str, str] | list[dict[str, Any]] | None = None


def _coerce_items(payload: BatchGradeRequest) -> list[BatchGradeItem]:
    items = list(payload.items)
    if items:
        return items
    if isinstance(payload.answers, dict):
        return [
            BatchGradeItem(item_id=str(k), lesson_id=payload.lesson_id, user_answer=str(v or ""))
            for k, v in payload.answers.items()
        ]
    if isinstance(payload.answers, list):
        out: list[BatchGradeItem] = []
        for raw in payload.answers:
            if not isinstance(raw, dict):
                continue
            iid = str(raw.get("item_id") or raw.get("id") or "").strip()
            if not iid:
                continue
            out.append(
                BatchGradeItem(
                    item_id=iid,
                    lesson_id=str(raw.get("lesson_id") or payload.lesson_id or ""),
                    prompt=str(raw.get("prompt") or ""),
                    user_answer=str(raw.get("user_answer") or raw.get("answer") or ""),
                    expected=str(raw.get("expected") or raw.get("expected_answer") or ""),
                    equivalents=[str(x) for x in (raw.get("equivalents") or raw.get("accepted_variants") or []) if x],
                    explanation_vi=str(raw.get("explanation_vi") or ""),
                )
            )
        return out
    return []


@router.post("/api/writing/batch-grade")
async def batch_grade_writing(payload: BatchGradeRequest, request: Request) -> dict[str, Any]:
    caller_uid = _resolve_caller_uid(request)
    await _ensure_journal_table()

    mode = (payload.mode or "writing_academy").strip() or "writing_academy"
    coerced = _coerce_items(payload)
    item_ids = [it.item_id for it in coerced]

    db_map, lesson_rows = await asyncio.to_thread(
        _load_ultra_ground_truth, payload.lesson_id.strip(), item_ids, mode
    )

    if not coerced and lesson_rows:
        coerced = [
            BatchGradeItem(
                item_id=row["id"],
                lesson_id=row.get("lesson_id", payload.lesson_id),
                prompt=row.get("prompt", ""),
                user_answer="",
                explanation_vi=row.get("explanation_vi", ""),
            )
            for row in lesson_rows
        ]

    if not coerced:
        raise HTTPException(status_code=400, detail="No writing items or answers provided.")

    results: list[dict[str, Any]] = []
    wrong_ids: list[str] = []
    correct_count = 0
    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    for it in coerced:
        db_row = db_map.get(it.item_id)
        if db_row:
            accepted_variants = [str(a).strip() for a in db_row.get("accepted_answers", []) if str(a).strip()]
            primary_expected = accepted_variants[0] if accepted_variants else it.expected.strip()
            prompt_text = it.prompt.strip() or str(db_row.get("prompt") or "")
            explanation_vi = it.explanation_vi.strip() or str(db_row.get("explanation_vi") or "")
            eff_lesson_id = it.lesson_id.strip() or payload.lesson_id.strip() or str(db_row.get("lesson_id") or "")
        else:
            raw_variants: list[str] = []
            if it.expected.strip():
                raw_variants.append(it.expected.strip())
            for eq in it.equivalents:
                eq_s = str(eq or "").strip()
                if eq_s and eq_s not in raw_variants:
                    raw_variants.append(eq_s)
            accepted_variants = raw_variants
            primary_expected = accepted_variants[0] if accepted_variants else ""
            prompt_text = it.prompt.strip()
            explanation_vi = it.explanation_vi.strip()
            eff_lesson_id = it.lesson_id.strip() or payload.lesson_id.strip()

        user_ans = (it.user_answer or "").strip()
        norm_user = normalize_writing_answer(user_ans)

        matched_variant = ""
        is_correct = False
        equivalent_matched = False

        if norm_user and accepted_variants:
            for idx, variant in enumerate(accepted_variants):
                if norm_user == normalize_writing_answer(variant):
                    is_correct = True
                    matched_variant = variant
                    equivalent_matched = idx > 0 or (user_ans != primary_expected)
                    break

        if is_correct:
            correct_count += 1
            diff_hint = ""
        else:
            wrong_ids.append(it.item_id)
            diff_hint = _build_diff_hint(user_ans, primary_expected)
            existing = await cloud_db.query_one(
                """
                SELECT id, attempts FROM writing_error_journal
                WHERE owner_id = ? AND mode = ? AND lesson_id = ? AND item_id = ?
                """,
                (caller_uid, mode, eff_lesson_id, it.item_id),
            )
            variants_json = json.dumps(accepted_variants, ensure_ascii=False)
            if existing:
                new_attempts = int(existing.get("attempts") or 0) + 1
                await cloud_db.execute(
                    """
                    UPDATE writing_error_journal
                    SET prompt = ?, user_answer = ?, expected_answer = ?, accepted_variants_json = ?,
                        resolved = 0, attempts = ?, updated_at = ?
                    WHERE id = ? AND owner_id = ?
                    """,
                    (
                        prompt_text,
                        user_ans,
                        primary_expected,
                        variants_json,
                        new_attempts,
                        now_s,
                        int(existing["id"]),
                        caller_uid,
                    ),
                )
            else:
                await cloud_db.execute(
                    """
                    INSERT INTO writing_error_journal (
                        owner_id, lesson_id, item_id, mode, prompt, user_answer,
                        expected_answer, accepted_variants_json, resolved, attempts, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?)
                    """,
                    (
                        caller_uid,
                        eff_lesson_id,
                        it.item_id,
                        mode,
                        prompt_text,
                        user_ans,
                        primary_expected,
                        variants_json,
                        now_s,
                    ),
                )

        results.append(
            {
                "item_id": it.item_id,
                "id": it.item_id,
                "lesson_id": eff_lesson_id,
                "prompt": prompt_text,
                "user_answer": user_ans,
                "passed": is_correct,
                "is_correct": is_correct,
                "equivalent_matched": equivalent_matched,
                "matched_variant": matched_variant,
                "expected": primary_expected,
                "sample_answer": primary_expected,
                "accepted_variants": accepted_variants,
                "accepted_answers": accepted_variants,
                "diff_hint": diff_hint,
                "explanation_vi": explanation_vi,
            }
        )

    total = len(results)
    score_pct = round((correct_count / max(1, total)) * 100, 1)
    return {
        "ok": True,
        "total": total,
        "correct": correct_count,
        "score_pct": score_pct,
        "wrong_ids": wrong_ids,
        "results": results,
    }


def _serialize_journal_row(row: dict[str, Any]) -> dict[str, Any]:
    raw_variants = row.get("accepted_variants_json") or "[]"
    try:
        variants = json.loads(raw_variants) if isinstance(raw_variants, str) else list(raw_variants)
    except Exception:
        variants = []
    return {
        "id": int(row["id"]),
        "lesson_id": str(row.get("lesson_id") or ""),
        "item_id": str(row.get("item_id") or ""),
        "mode": str(row.get("mode") or "writing_academy"),
        "prompt": str(row.get("prompt") or ""),
        "user_answer": str(row.get("user_answer") or ""),
        "expected_answer": str(row.get("expected_answer") or ""),
        "accepted_variants": variants,
        "resolved": bool(int(row.get("resolved") or 0)),
        "attempts": int(row.get("attempts") or 1),
        "updated_at": str(row.get("updated_at") or ""),
    }


@router.get("/api/writing/error-journal")
async def get_writing_error_journal(
    request: Request,
    mode: str = Query("", max_length=64),
    resolved: str = Query("all", max_length=16),
) -> dict[str, Any]:
    caller_uid = _resolve_caller_uid(request)
    await _ensure_journal_table()

    where = ["owner_id = ?"]
    params: list[Any] = [caller_uid]
    if mode.strip():
        where.append("mode = ?")
        params.append(mode.strip())
    res_flag = resolved.strip().lower()
    if res_flag in ("0", "false", "open", "unresolved"):
        where.append("resolved = 0")
    elif res_flag in ("1", "true", "resolved"):
        where.append("resolved = 1")

    rows = await cloud_db.query_all(
        f"""
        SELECT id, owner_id, lesson_id, item_id, mode, prompt, user_answer,
               expected_answer, accepted_variants_json, resolved, attempts, updated_at
        FROM writing_error_journal
        WHERE {' AND '.join(where)}
        ORDER BY resolved ASC, updated_at DESC, id DESC
        LIMIT 500
        """,
        tuple(params),
    )
    entries = [_serialize_journal_row(r) for r in rows]
    return {"ok": True, "total": len(entries), "entries": entries}


@router.post("/api/writing/error-journal/{entry_id}/resolve")
async def resolve_writing_error_journal_entry(entry_id: int, request: Request) -> dict[str, Any]:
    caller_uid = _resolve_caller_uid(request)
    await _ensure_journal_table()

    row = await cloud_db.query_one(
        "SELECT * FROM writing_error_journal WHERE id = ?",
        (entry_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="Writing error journal entry not found.")
    if str(row.get("owner_id") or "") != caller_uid:
        raise HTTPException(status_code=403, detail="Forbidden: entry belongs to another user.")

    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.execute(
        "UPDATE writing_error_journal SET resolved = 1, updated_at = ? WHERE id = ? AND owner_id = ?",
        (now_s, entry_id, caller_uid),
    )
    updated = await cloud_db.query_one(
        "SELECT * FROM writing_error_journal WHERE id = ? AND owner_id = ?",
        (entry_id, caller_uid),
    )
    assert updated is not None
    return {"ok": True, "entry": _serialize_journal_row(updated)}


@router.delete("/api/writing/error-journal/{entry_id}")
async def delete_writing_error_journal_entry(entry_id: int, request: Request) -> dict[str, Any]:
    caller_uid = _resolve_caller_uid(request)
    await _ensure_journal_table()

    row = await cloud_db.query_one(
        "SELECT id, owner_id FROM writing_error_journal WHERE id = ?",
        (entry_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="Writing error journal entry not found.")
    if str(row.get("owner_id") or "") != caller_uid:
        raise HTTPException(status_code=403, detail="Forbidden: entry belongs to another user.")

    await cloud_db.execute(
        "DELETE FROM writing_error_journal WHERE id = ? AND owner_id = ?",
        (entry_id, caller_uid),
    )
    return {"ok": True, "deleted_id": entry_id}
