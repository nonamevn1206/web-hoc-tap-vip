"""Zopalish V26.3 — FastAPI Router for Nemotron Router, 21 Runtime Skills, Guided Writing Studio, Persistent Drafts & ZopaGuard."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from backend.cloud_user_db import cloud_db
from backend.guided_writing_studio import (
    evaluate_guided_writing,
    evaluate_paragraph_essay,
    get_40_day_writing_plan,
    list_guided_templates,
)
from backend.knowledge_improver_v26 import detect_knowledge_gaps, run_knowledge_improvement_tick
from backend.nemotron_router import nemotron_router
from backend.zopa_guard import run_zopa_guard_diagnosis
from backend.zopa_runtime_skills import execute_runtime_skill, list_runtime_skills_registry

router = APIRouter(prefix="/api/v26", tags=["zopa-v26-skills-nemotron"])

PUBLIC_CACHE_HEADER = "public, max-age=300, s-maxage=600, stale-while-revalidate=1800"
PRIVATE_NO_STORE_HEADER = "private, no-store"


def _json_cached_response(request: Request, payload: dict[str, Any], *, cache_control: str = PUBLIC_CACHE_HEADER) -> Response:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = f'W/"{hashlib.sha256(raw).hexdigest()[:16]}"'
    inm = (request.headers.get("if-none-match") or "").strip()
    if inm and inm == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_control})
    return Response(
        content=raw,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": cache_control},
    )


async def _resolve_caller_role(request: Request) -> str:
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        return "anonymous"
    try:
        from backend.server import resolve_user_id

        uid = resolve_user_id(request)
        if not uid or uid.startswith("g_"):
            return "anonymous"
        user = await cloud_db.query_one("SELECT role FROM users WHERE id = ?", (uid,))
        return str((user or {}).get("role") or "student").strip().lower()
    except Exception:
        return "anonymous"


async def _require_authenticated_user_id(request: Request) -> str:
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Authentication required for persistent user drafts.")
    from backend.server import resolve_user_id

    uid = resolve_user_id(request)
    if not uid or uid == "guest" or uid.startswith("g_"):
        raise HTTPException(status_code=401, detail="Sign in required for cloud draft sync.")
    return uid


async def _require_admin_strict(request: Request) -> dict[str, Any]:
    if not getattr(getattr(request, "state", None), "is_authenticated", False):
        raise HTTPException(status_code=401, detail="Authentication required.")
    from backend.server import require_admin

    return await require_admin(request)


class SkillExecuteBody(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)


class StreamChatBody(BaseModel):
    task: str = "english_tutor"
    system_prompt: str = "You are Zopa English Tutor. Answer concisely in clear Vietnamese and English."
    user_prompt: str = Field(..., min_length=2, max_length=4000)


class GuidedEvaluateBody(BaseModel):
    template_id: str = "t1_line"
    slot_values: dict[str, str] = Field(default_factory=dict)
    hint_level: int = Field(default=1, ge=1, le=3)
    custom_paragraphs: list[str] | None = None


class EssayEvaluateBody(BaseModel):
    template_id: str = "t2_discussion"
    paragraphs: dict[str, str] = Field(default_factory=dict)
    mode: str = "guided"
    custom_prompt: str = ""
    chart_numbers: list[str | int | float] | None = None


class WritingDraftPutBody(BaseModel):
    exam_id: str = Field(..., min_length=1, max_length=120)
    attempt_id: str = Field(default="default", min_length=1, max_length=80)
    template_id: str = Field(default="t2_discussion", max_length=64)
    mode: str = Field(default="guided", max_length=32)
    expected_revision: int = Field(default=0, ge=0)
    force_overwrite: bool = False
    paragraphs: dict[str, str] = Field(default_factory=dict)
    notes_text: str = Field(default="", max_length=12000)
    word_count: int = Field(default=0, ge=0)
    timer_deadline_ms: int = Field(default=0, ge=0)
    idempotency_key: str = Field(default="", max_length=120)


class GuestDraftImportItem(BaseModel):
    exam_id: str
    attempt_id: str = "default"
    template_id: str = "t2_discussion"
    mode: str = "guided"
    paragraphs: dict[str, str] = Field(default_factory=dict)
    notes_text: str = ""
    word_count: int = 0
    timer_deadline_ms: int = 0
    updated_at: str = ""


class GuestDraftImportBody(BaseModel):
    drafts: list[GuestDraftImportItem] = Field(default_factory=list)


class MasteryRecordBody(BaseModel):
    template_id: str = Field(..., min_length=1, max_length=64)
    current_level: int = Field(default=1, ge=1, le=7)
    score: float = Field(default=0.0, ge=0.0, le=9.0)
    time_spent_sec: int = Field(default=0, ge=0)
    srs_next_review: str = ""
    error_log: list[dict[str, Any]] = Field(default_factory=list)


class KnowledgeTickBody(BaseModel):
    active_users_present: bool = True
    force: bool = False
    candidates: list[dict[str, Any]] | None = None


@router.get("/skills/registry")
async def get_skills_registry(request: Request) -> Response:
    skills = list_runtime_skills_registry()
    payload = {
        "ok": True,
        "schema": "zopalish-v26.3-runtime-skills",
        "total_runtime_skills": len(skills),
        "skills": skills,
    }
    return _json_cached_response(request, payload)


@router.post("/skills/execute/{skill_id}")
async def post_execute_skill(skill_id: str, body: SkillExecuteBody, request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    role = await _resolve_caller_role(request)
    return await execute_runtime_skill(
        skill_id=skill_id,
        payload=body.payload,
        caller_role=role,
    )


@router.get("/ai/router/status")
async def get_ai_router_status(response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True, **nemotron_router.get_router_status()}


@router.post("/ai/chat/stream")
async def post_ai_chat_stream(body: StreamChatBody) -> StreamingResponse:
    return StreamingResponse(
        nemotron_router.stream_response(
            task=body.task,
            system_prompt=body.system_prompt,
            user_prompt=body.user_prompt,
            local_fallback_fn=lambda u: f"Zopa Local RAG Response: {u[:280]}",
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/writing/templates")
async def get_guided_writing_templates(
    request: Request,
    task: str | None = Query(default=None),
    exam_type: str | None = Query(default=None),
) -> Response:
    items = list_guided_templates(task=task, exam_type=exam_type)
    payload = {"ok": True, "schema": "zopalish-v26.3-writing-templates", "count": len(items), "templates": items}
    return _json_cached_response(request, payload)


@router.get("/writing/plan-40d")
async def get_writing_40d_plan(request: Request, cefr: str = Query(default="B1")) -> Response:
    payload = get_40_day_writing_plan(cefr=cefr)
    return _json_cached_response(request, payload)


@router.post("/writing/evaluate")
async def post_guided_writing_evaluate(body: GuidedEvaluateBody, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    return evaluate_guided_writing(
        template_id=body.template_id,
        slot_values=body.slot_values,
        hint_level=body.hint_level,
        custom_paragraphs=body.custom_paragraphs,
    )


@router.post("/writing/evaluate-essay")
async def post_guided_essay_evaluate(body: EssayEvaluateBody, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    return evaluate_paragraph_essay(
        template_id=body.template_id,
        paragraphs=body.paragraphs,
        mode=body.mode,
        custom_prompt=body.custom_prompt,
        chart_numbers=body.chart_numbers,
    )


def _format_draft_row(row: dict[str, Any]) -> dict[str, Any]:
    try:
        paragraphs = json.loads(row.get("paragraphs_json") or "{}")
    except Exception:
        paragraphs = {}
    return {
        "scope": row.get("scope") or "user",
        "exam_id": row.get("exam_id") or "",
        "attempt_id": row.get("attempt_id") or "default",
        "template_id": row.get("template_id") or "t2_discussion",
        "mode": row.get("mode") or "guided",
        "revision": int(row.get("revision") or 1),
        "paragraphs": paragraphs if isinstance(paragraphs, dict) else {},
        "notes_text": row.get("notes_text") or "",
        "word_count": int(row.get("word_count") or 0),
        "timer_deadline_ms": int(row.get("timer_deadline_ms") or 0),
        "idempotency_key": row.get("idempotency_key") or "",
        "updated_at": row.get("updated_at") or "",
    }


@router.get("/writing/drafts")
async def get_user_writing_drafts(
    request: Request,
    response: Response,
    exam_id: str | None = Query(default=None),
    attempt_id: str | None = Query(default=None),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    uid = await _require_authenticated_user_id(request)
    if exam_id:
        att = (attempt_id or "default").strip()
        row = await cloud_db.query_one(
            "SELECT * FROM writing_drafts WHERE user_id = ? AND exam_id = ? AND attempt_id = ?",
            (uid, exam_id.strip(), att),
        )
        return {"ok": True, "draft": _format_draft_row(row) if row else None}
    rows = await cloud_db.query_all(
        "SELECT * FROM writing_drafts WHERE user_id = ? ORDER BY updated_at DESC LIMIT 50",
        (uid,),
    )
    return {"ok": True, "drafts": [_format_draft_row(r) for r in rows]}


@router.put("/writing/drafts")
async def put_user_writing_draft(body: WritingDraftPutBody, request: Request, response: Response) -> Response:
    uid = await _require_authenticated_user_id(request)
    eid = body.exam_id.strip()
    att = body.attempt_id.strip() or "default"
    existing = await cloud_db.query_one(
        "SELECT * FROM writing_drafts WHERE user_id = ? AND exam_id = ? AND attempt_id = ?",
        (uid, eid, att),
    )

    if existing and body.idempotency_key and existing.get("idempotency_key") == body.idempotency_key:
        return JSONResponse(
            status_code=200,
            content={"ok": True, "idempotent_replay": True, "draft": _format_draft_row(existing)},
            headers={"Cache-Control": PRIVATE_NO_STORE_HEADER},
        )

    current_rev = int(existing.get("revision") or 0) if existing else 0
    if existing and not body.force_overwrite and body.expected_revision != current_rev:
        return JSONResponse(
            status_code=409,
            content={
                "ok": False,
                "conflict": True,
                "detail": f"Draft conflict: client expected revision {body.expected_revision}, server is at revision {current_rev}.",
                "server_draft": _format_draft_row(existing),
            },
            headers={"Cache-Control": PRIVATE_NO_STORE_HEADER},
        )

    next_rev = current_rev + 1
    p_json = json.dumps(body.paragraphs or {}, ensure_ascii=False)
    if existing:
        await cloud_db.execute(
            """
            UPDATE writing_drafts
            SET template_id = ?, mode = ?, revision = ?, paragraphs_json = ?, notes_text = ?,
                word_count = ?, timer_deadline_ms = ?, idempotency_key = ?, updated_at = datetime('now')
            WHERE user_id = ? AND exam_id = ? AND attempt_id = ?
            """,
            (
                body.template_id,
                body.mode,
                next_rev,
                p_json,
                body.notes_text,
                int(body.word_count),
                int(body.timer_deadline_ms),
                body.idempotency_key,
                uid,
                eid,
                att,
            ),
        )
    else:
        await cloud_db.execute(
            """
            INSERT INTO writing_drafts
            (user_id, scope, exam_id, attempt_id, template_id, mode, revision, paragraphs_json, notes_text, word_count, timer_deadline_ms, idempotency_key)
            VALUES (?, 'user', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                eid,
                att,
                body.template_id,
                body.mode,
                next_rev,
                p_json,
                body.notes_text,
                int(body.word_count),
                int(body.timer_deadline_ms),
                body.idempotency_key,
            ),
        )

    saved = await cloud_db.query_one(
        "SELECT * FROM writing_drafts WHERE user_id = ? AND exam_id = ? AND attempt_id = ?",
        (uid, eid, att),
    )
    return JSONResponse(
        status_code=200,
        content={"ok": True, "draft": _format_draft_row(saved or {})},
        headers={"Cache-Control": PRIVATE_NO_STORE_HEADER},
    )


@router.post("/writing/drafts/import-guest")
async def post_import_guest_drafts(body: GuestDraftImportBody, request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    uid = await _require_authenticated_user_id(request)
    imported = 0
    skipped_newer_server = 0
    for item in body.drafts[:30]:
        eid = item.exam_id.strip()
        att = (item.attempt_id or "default").strip()
        if not eid:
            continue
        existing = await cloud_db.query_one(
            "SELECT id, word_count FROM writing_drafts WHERE user_id = ? AND exam_id = ? AND attempt_id = ?",
            (uid, eid, att),
        )
        if existing and int(existing.get("word_count") or 0) > 0:
            skipped_newer_server += 1
            continue
        p_json = json.dumps(item.paragraphs or {}, ensure_ascii=False)
        if existing:
            await cloud_db.execute(
                """
                UPDATE writing_drafts
                SET template_id = ?, mode = ?, revision = revision + 1, paragraphs_json = ?,
                    notes_text = ?, word_count = ?, timer_deadline_ms = ?, updated_at = datetime('now')
                WHERE user_id = ? AND exam_id = ? AND attempt_id = ?
                """,
                (item.template_id, item.mode, p_json, item.notes_text, int(item.word_count), int(item.timer_deadline_ms), uid, eid, att),
            )
        else:
            await cloud_db.execute(
                """
                INSERT INTO writing_drafts
                (user_id, scope, exam_id, attempt_id, template_id, mode, revision, paragraphs_json, notes_text, word_count, timer_deadline_ms, idempotency_key)
                VALUES (?, 'user', ?, ?, ?, ?, 1, ?, ?, ?, ?, 'guest_import')
                """,
                (uid, eid, att, item.template_id, item.mode, p_json, item.notes_text, int(item.word_count), int(item.timer_deadline_ms)),
            )
        imported += 1
    return {"ok": True, "imported": imported, "skipped_existing": skipped_newer_server}


@router.get("/writing/mastery")
async def get_writing_mastery(request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    uid = await _require_authenticated_user_id(request)
    rows = await cloud_db.query_all(
        "SELECT * FROM writing_mastery_progress WHERE user_id = ? ORDER BY updated_at DESC",
        (uid,),
    )
    items = []
    for r in rows:
        try:
            err_log = json.loads(r.get("error_log_json") or "[]")
        except Exception:
            err_log = []
        items.append(
            {
                "template_id": r["template_id"],
                "current_level": int(r.get("current_level") or 1),
                "best_score": float(r.get("best_score") or 0.0),
                "attempts": int(r.get("attempts") or 0),
                "time_spent_sec": int(r.get("time_spent_sec") or 0),
                "srs_next_review": r.get("srs_next_review") or "",
                "error_log": err_log,
                "updated_at": r.get("updated_at") or "",
            }
        )
    return {"ok": True, "mastery": items}


@router.post("/writing/mastery/record")
async def post_record_writing_mastery(body: MasteryRecordBody, request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    uid = await _require_authenticated_user_id(request)
    existing = await cloud_db.query_one(
        "SELECT * FROM writing_mastery_progress WHERE user_id = ? AND template_id = ?",
        (uid, body.template_id),
    )
    best = max(float(body.score), float((existing or {}).get("best_score") or 0.0))
    lvl = max(int(body.current_level), int((existing or {}).get("current_level") or 1))
    attempts = int((existing or {}).get("attempts") or 0) + 1
    total_sec = int((existing or {}).get("time_spent_sec") or 0) + int(body.time_spent_sec)
    err_json = json.dumps(body.error_log[-30:], ensure_ascii=False)
    if existing:
        await cloud_db.execute(
            """
            UPDATE writing_mastery_progress
            SET current_level = ?, best_score = ?, attempts = ?, time_spent_sec = ?, srs_next_review = ?, error_log_json = ?, updated_at = datetime('now')
            WHERE user_id = ? AND template_id = ?
            """,
            (lvl, best, attempts, total_sec, body.srs_next_review, err_json, uid, body.template_id),
        )
    else:
        await cloud_db.execute(
            """
            INSERT INTO writing_mastery_progress
            (user_id, template_id, current_level, best_score, attempts, time_spent_sec, srs_next_review, error_log_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, body.template_id, lvl, best, attempts, total_sec, body.srs_next_review, err_json),
        )
    return {"ok": True, "template_id": body.template_id, "current_level": lvl, "best_score": best, "attempts": attempts}


@router.get("/guard/diagnose")
async def get_guard_diagnosis(request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    await _require_admin_strict(request)
    return run_zopa_guard_diagnosis()


@router.post("/knowledge/improve-tick")
async def post_knowledge_improve_tick(body: KnowledgeTickBody, request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    await _require_admin_strict(request)
    return await run_knowledge_improvement_tick(
        active_users_present=body.active_users_present,
        candidates=body.candidates,
        force=body.force,
    )


@router.get("/knowledge/gaps")
async def get_knowledge_gaps(request: Request, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = PRIVATE_NO_STORE_HEADER
    await _require_admin_strict(request)
    return {"ok": True, "gaps": detect_knowledge_gaps()}
