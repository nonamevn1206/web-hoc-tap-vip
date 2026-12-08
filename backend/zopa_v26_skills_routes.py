"""Zopalish V26.1 — FastAPI Router for Nemotron Router, 21 Runtime Skills, Guided Writing & ZopaGuard."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.cloud_user_db import cloud_db
from backend.guided_writing_studio import evaluate_guided_writing, list_guided_templates
from backend.knowledge_improver_v26 import detect_knowledge_gaps, run_knowledge_improvement_tick
from backend.nemotron_router import nemotron_router
from backend.zopa_guard import run_zopa_guard_diagnosis
from backend.zopa_runtime_skills import execute_runtime_skill, list_runtime_skills_registry

router = APIRouter(prefix="/api/v26", tags=["zopa-v26-skills-nemotron"])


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


class KnowledgeTickBody(BaseModel):
    active_users_present: bool = True
    force: bool = False
    candidates: list[dict[str, Any]] | None = None


@router.get("/skills/registry")
async def get_skills_registry() -> dict[str, Any]:
    skills = list_runtime_skills_registry()
    return {
        "ok": True,
        "schema": "zopalish-v26.1-runtime-skills",
        "total_runtime_skills": len(skills),
        "skills": skills,
    }


@router.post("/skills/execute/{skill_id}")
async def post_execute_skill(skill_id: str, body: SkillExecuteBody, request: Request) -> dict[str, Any]:
    role = await _resolve_caller_role(request)
    return await execute_runtime_skill(
        skill_id=skill_id,
        payload=body.payload,
        caller_role=role,
    )


@router.get("/ai/router/status")
async def get_ai_router_status() -> dict[str, Any]:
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
async def get_guided_writing_templates(task: str | None = Query(default=None)) -> dict[str, Any]:
    items = list_guided_templates(task=task)
    return {"ok": True, "count": len(items), "templates": items}


@router.post("/writing/evaluate")
async def post_guided_writing_evaluate(body: GuidedEvaluateBody) -> dict[str, Any]:
    return evaluate_guided_writing(
        template_id=body.template_id,
        slot_values=body.slot_values,
        hint_level=body.hint_level,
        custom_paragraphs=body.custom_paragraphs,
    )


@router.get("/guard/diagnose")
async def get_guard_diagnosis(request: Request) -> dict[str, Any]:
    await _require_admin_strict(request)
    return run_zopa_guard_diagnosis()


@router.post("/knowledge/improve-tick")
async def post_knowledge_improve_tick(body: KnowledgeTickBody, request: Request) -> dict[str, Any]:
    await _require_admin_strict(request)
    return await run_knowledge_improvement_tick(
        active_users_present=body.active_users_present,
        candidates=body.candidates,
        force=body.force,
    )


@router.get("/knowledge/gaps")
async def get_knowledge_gaps(request: Request) -> dict[str, Any]:
    await _require_admin_strict(request)
    return {"ok": True, "gaps": detect_knowledge_gaps()}
