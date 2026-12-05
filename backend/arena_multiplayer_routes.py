"""
Zopalish V5.7 — Real 2-Player Multiplayer Arena Backend.

Server-authoritative room manager backed by read-only `omni_english.db.arena_questions`:
  - `POST /api/arena/rooms`
  - `GET  /api/arena/rooms`
  - `GET  /api/arena/rooms/{code}`
  - `POST /api/arena/rooms/{code}/join`
  - `POST /api/arena/rooms/{code}/start`
  - `POST /api/arena/rooms/{code}/answer`
  - Exports `router`, `handle_arena_ws(websocket, code)`, and `ws_arena_room(websocket, code)`.

Security & Integrity:
  - Question answer keys (`answer`, `answer_index`, `explanation_vi`) are stored
    exclusively on the server and NEVER broadcast until round reveal/completion.
  - Per-question single-answer lock prevents duplicate submissions/scoring.
  - Independent player identity via verified Bearer JWT or signed `zopa_sid` cookie.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jwt
from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from backend.cloud_user_db import cloud_db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUEST_COOKIE_NAME = "zopa_sid"
JWT_ALGO = "HS256"
ROUND_DURATION_SEC = 15
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CEFR_LEVELS = ("PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2")
ALLOWED_LEVELS = {*CEFR_LEVELS, "IELTS", "TOEIC", "K12"}

router = APIRouter(tags=["arena-multiplayer"])

# In-memory authoritative room registry keyed by 6-char uppercase room code
_ARENA_ROOMS: dict[str, dict[str, Any]] = {}
_ROOMS_LOCK = asyncio.Lock()


def _resolve_curriculum_db_path() -> Path:
    if os.environ.get("ZOPALISH_V09_STAGE") == "1":
        stage_db = PROJECT_ROOT / ".cache" / "v09" / "curriculum.db"
        if stage_db.exists():
            return stage_db
    return PROJECT_ROOT / "data" / "omni_english.db"


def _resolve_jwt_secret() -> str:
    srv = sys.modules.get("backend.server")
    if srv is not None and hasattr(srv, "JWT_SECRET"):
        sec = str(getattr(srv, "JWT_SECRET") or "").strip()
        if sec:
            return sec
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
    return "zopalish_arena_dev_fallback_secret_key_change_in_prod"


def _sign_guest_cookie(gid: str) -> str:
    secret = _resolve_jwt_secret()
    sig = hmac.new(secret.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{gid}.{sig}"


def _verify_guest_cookie(raw_cookie: str) -> str | None:
    if not raw_cookie or "." not in raw_cookie:
        return None
    gid, sig = raw_cookie.rsplit(".", 1)
    if not re.fullmatch(r"g_[A-Za-z0-9]{16,40}", gid):
        return None
    secret = _resolve_jwt_secret()
    expected = hmac.new(secret.encode("utf-8"), gid.encode("utf-8"), hashlib.sha256).hexdigest()
    if hmac.compare_digest(sig, expected):
        return gid
    return None


def _sanitize_uid(raw: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_\-\.]", "", (raw or "").strip())[:64]
    return clean or f"g_{secrets.token_hex(12)}"


def _resolve_http_player_id(request: Request, response: Response | None = None) -> str:
    secret = _resolve_jwt_secret()
    auth = (request.headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if token:
            try:
                decoded = jwt.decode(token, secret, algorithms=[JWT_ALGO])
                sub = str(decoded.get("sub") or "").strip()
                if sub:
                    return _sanitize_uid(sub)
            except Exception:
                pass

    state_uid = getattr(getattr(request, "state", None), "resolved_uid", "")
    if state_uid:
        return str(state_uid)

    cookie_gid = _verify_guest_cookie(request.cookies.get(GUEST_COOKIE_NAME, ""))
    if cookie_gid:
        return cookie_gid

    fresh_gid = f"g_{secrets.token_hex(12)}"
    if response is not None:
        response.set_cookie(
            key=GUEST_COOKIE_NAME,
            value=_sign_guest_cookie(fresh_gid),
            httponly=True,
            samesite="lax",
            path="/",
            max_age=2592000,
        )
    return fresh_gid


def _resolve_ws_player_id(websocket: WebSocket) -> str:
    secret = _resolve_jwt_secret()
    token = (websocket.query_params.get("token") or "").strip()
    if not token:
        auth = (websocket.headers.get("Authorization") or "").strip()
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    if token:
        try:
            decoded = jwt.decode(token, secret, algorithms=[JWT_ALGO])
            sub = str(decoded.get("sub") or "").strip()
            if sub:
                return _sanitize_uid(sub)
        except Exception:
            pass
    cookie_gid = _verify_guest_cookie(websocket.cookies.get(GUEST_COOKIE_NAME, ""))
    if cookie_gid:
        return cookie_gid
    return f"ws_{secrets.token_hex(10)}"


async def _resolve_display_name(player_id: str, requested_name: str = "") -> str:
    clean_req = (requested_name or "").strip()[:40]
    if clean_req:
        return clean_req
    if player_id and not player_id.startswith(("g_", "ws_")) and player_id != "guest":
        try:
            if not cloud_db._initialized:
                await cloud_db.init()
            user = await cloud_db.query_one(
                "SELECT display_name, username FROM users WHERE id = ?",
                (player_id,),
            )
            if user:
                disp = str(user.get("display_name") or user.get("username") or "").strip()
                if disp:
                    return disp[:40]
        except Exception:
            pass
    suffix = player_id[-4:] if len(player_id) >= 4 else "0001"
    return f"Người chơi #{suffix}"


def _sample_arena_questions_ro(level: str = "", count: int = 10) -> list[dict[str, Any]]:
    db_path = _resolve_curriculum_db_path()
    if not db_path.exists():
        raise HTTPException(status_code=503, detail="Curriculum database omni_english.db not found.")

    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON;")
        lvl_eff = (level or "").strip().upper()
        if lvl_eff in ("ALL", "TAT CA", "TẤT CẢ", "TỔNG HỢP"):
            lvl_eff = ""

        has_aq = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='arena_questions'"
        ).fetchone()
        out_q: list[dict[str, Any]] = []

        if has_aq:
            fetch_limit = max(count * 3, 24)
            if lvl_eff in ALLOWED_LEVELS:
                rows = conn.execute(
                    """
                    SELECT id, level, category, q_type, word, ipa, prompt, options_json, answer, explanation_vi, cefr
                    FROM arena_questions
                    WHERE upper(level) = ? OR upper(cefr) = ?
                    ORDER BY RANDOM()
                    LIMIT ?
                    """,
                    (lvl_eff, lvl_eff, fetch_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, level, category, q_type, word, ipa, prompt, options_json, answer, explanation_vi, cefr
                    FROM arena_questions
                    ORDER BY RANDOM()
                    LIMIT ?
                    """,
                    (fetch_limit,),
                ).fetchall()

            for r in rows:
                try:
                    opts = json.loads(r["options_json"] or "[]")
                except Exception:
                    opts = []
                ans = str(r["answer"] or "")
                if (
                    not isinstance(opts, list)
                    or len(opts) != 4
                    or len({str(o).strip().casefold() for o in opts}) != 4
                    or ans not in opts
                    or not all(isinstance(o, str) and 0 < len(o.strip()) <= 120 for o in opts)
                ):
                    continue
                out_q.append(
                    {
                        "id": f"aq_{r['id']}",
                        "word": str(r["word"] or ""),
                        "ipa": str(r["ipa"] or ""),
                        "cefr": str(r["cefr"] or r["level"] or "B1"),
                        "level": str(r["level"] or "B1"),
                        "category": str(r["category"] or "vocab"),
                        "q_type": str(r["q_type"] or "mcq"),
                        "prompt": str(r["prompt"] or ""),
                        "options": [str(o) for o in opts],
                        "answer": ans,
                        "answer_index": opts.index(ans),
                        "explanation_vi": str(r["explanation_vi"] or ""),
                    }
                )
                if len(out_q) >= count:
                    break

        if len(out_q) >= min(4, count):
            return out_q[:count]

        # Fallback from vocab table if arena_questions yields too few rows for a niche filter
        targets = conn.execute(
            """
            SELECT id, word, pos, cefr, ipa_uk, meaning_vi, example
            FROM vocab
            WHERE length(trim(coalesce(meaning_vi, ''))) BETWEEN 2 AND 100
              AND lower(trim(meaning_vi)) != lower(trim(word))
              AND meaning_vi NOT LIKE 'CEFR %'
              AND length(word) >= 3
            ORDER BY RANDOM()
            LIMIT ?
            """,
            (count,),
        ).fetchall()
        pool = [
            str(r["meaning_vi"])
            for r in conn.execute(
                "SELECT meaning_vi FROM vocab WHERE length(trim(coalesce(meaning_vi, ''))) BETWEEN 2 AND 100 ORDER BY RANDOM() LIMIT 80"
            ).fetchall()
            if r["meaning_vi"]
        ]
        for idx, t in enumerate(targets):
            correct = str(t["meaning_vi"])
            wrongs = list(dict.fromkeys(m for m in pool if m.strip().casefold() != correct.strip().casefold()))
            if len(wrongs) < 3:
                continue
            random.shuffle(wrongs)
            opts = [correct, *wrongs[:3]]
            random.shuffle(opts)
            out_q.append(
                {
                    "id": f"arena_{t['id']}_{idx}",
                    "word": str(t["word"]),
                    "ipa": str(t["ipa_uk"] or ""),
                    "cefr": str(t["cefr"] or "B1"),
                    "level": str(t["cefr"] or "B1"),
                    "category": "vocab",
                    "q_type": "meaning",
                    "prompt": f"Nghĩa của từ '{t['word']}' là gì?",
                    "options": opts,
                    "answer": correct,
                    "answer_index": opts.index(correct),
                    "explanation_vi": str(t["example"] or ""),
                }
            )
            if len(out_q) >= count:
                break
        return out_q[:count]
    finally:
        conn.close()


def _public_question(q: dict[str, Any] | None, index: int, total: int) -> dict[str, Any] | None:
    """Strictly strip authoritative answer keys before sending question to clients."""
    if not q:
        return None
    return {
        "index": index,
        "total": total,
        "id": q.get("id"),
        "word": q.get("word", ""),
        "ipa": q.get("ipa", ""),
        "cefr": q.get("cefr", ""),
        "level": q.get("level", ""),
        "category": q.get("category", ""),
        "q_type": q.get("q_type", ""),
        "prompt": q.get("prompt", ""),
        "options": list(q.get("options") or []),
    }


def _scoreboard(room: dict[str, Any]) -> list[dict[str, Any]]:
    cur_idx = int(room.get("current_index") or 0)
    cur_answers = room.get("round_answers", {}).get(cur_idx, {})
    players_out = []
    for pid, pdata in room["players"].items():
        players_out.append(
            {
                "player_id": pid,
                "display_name": pdata["display_name"],
                "score": int(pdata["score"]),
                "correct_count": int(pdata["correct_count"]),
                "is_host": pid == room["host_id"],
                "connected": bool(pdata.get("connected", False)),
                "answered_current": pid in cur_answers,
            }
        )
    players_out.sort(key=lambda x: (-x["score"], -x["correct_count"], 0 if x["is_host"] else 1))
    return players_out


def _compute_timer_remaining(room: dict[str, Any]) -> float:
    if room["status"] != "active":
        return 0.0
    started = float(room.get("round_started_at") or 0.0)
    if started <= 0:
        return float(ROUND_DURATION_SEC)
    elapsed = max(0.0, time.monotonic() - started)
    return round(max(0.0, ROUND_DURATION_SEC - elapsed), 1)


def _serialize_room(room: dict[str, Any], caller_uid: str = "") -> dict[str, Any]:
    total = len(room["questions"])
    idx = int(room["current_index"])
    cur_q = None
    if room["status"] == "active" and 0 <= idx < total:
        cur_q = _public_question(room["questions"][idx], idx, total)

    sb = _scoreboard(room)
    return {
        "code": room["code"],
        "level": room["level"],
        "status": room["status"],
        "host_id": room["host_id"],
        "is_host": bool(caller_uid and caller_uid == room["host_id"]),
        "you_player_id": caller_uid,
        "player_count": len(room["players"]),
        "max_players": 2,
        "is_live_human": True,
        "opponent_type": "human",
        "players": sb,
        "scoreboard": sb,
        "current_index": idx,
        "total_questions": total,
        "round_duration_sec": ROUND_DURATION_SEC,
        "timer_remaining": _compute_timer_remaining(room),
        "current_question": cur_q,
        "last_reveal": room.get("last_reveal"),
        "winner": sb[0] if room["status"] == "finished" and sb else None,
        "created_at": room["created_at"],
    }


async def _broadcast_room(room: dict[str, Any], payload: dict[str, Any]) -> None:
    msg = json.dumps(payload, ensure_ascii=False)
    dead: list[WebSocket] = []
    for ws in list(room["sockets"].keys()):
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        pid = room["sockets"].pop(ws, None)
        if pid and pid in room["players"]:
            room["players"][pid]["connected"] = any(p == pid for p in room["sockets"].values())


def _cancel_timer(room: dict[str, Any]) -> None:
    task = room.get("timer_task")
    if task is not None and not task.done():
        task.cancel()
    room["timer_task"] = None


def _schedule_round_timeout(room: dict[str, Any], expected_idx: int) -> None:
    _cancel_timer(room)

    async def _timeout_job() -> None:
        try:
            await asyncio.sleep(ROUND_DURATION_SEC)
        except asyncio.CancelledError:
            return
        async with room["lock"]:
            if room["status"] != "active" or int(room["current_index"]) != expected_idx:
                return
            await _finalize_round_locked(room, expected_idx)

    room["timer_task"] = asyncio.create_task(_timeout_job())


async def _finalize_round_locked(room: dict[str, Any], idx: int) -> dict[str, Any]:
    q = room["questions"][idx]
    ans_map = room["round_answers"].setdefault(idx, {})

    # Record missed answers for players who timed out
    for pid in list(room["players"].keys()):
        if pid not in ans_map:
            ans_map[pid] = {
                "answer_index": -1,
                "correct": False,
                "points": 0,
                "timed_out": True,
            }

    sb = _scoreboard(room)
    reveal = {
        "index": idx,
        "question_id": q["id"],
        "word": q.get("word", ""),
        "prompt": q.get("prompt", ""),
        "answer": q["answer"],
        "answer_index": q["answer_index"],
        "explanation_vi": q.get("explanation_vi", ""),
        "player_results": dict(ans_map),
        "scoreboard": sb,
    }
    room["last_reveal"] = reveal
    room["history"].append(reveal)

    await _broadcast_room(
        room,
        {
            "type": "reveal",
            **reveal,
        },
    )

    total = len(room["questions"])
    if idx + 1 >= total:
        room["status"] = "finished"
        room["finished_at"] = datetime.now(timezone.utc).isoformat()
        _cancel_timer(room)
        winner = sb[0] if sb else None
        await _broadcast_room(
            room,
            {
                "type": "match_end",
                "code": room["code"],
                "scoreboard": sb,
                "winner": winner,
                "total_questions": total,
            },
        )
    else:
        next_idx = idx + 1
        room["current_index"] = next_idx
        room["round_started_at"] = time.monotonic()
        _schedule_round_timeout(room, next_idx)
        next_q = _public_question(room["questions"][next_idx], next_idx, total)
        await _broadcast_room(
            room,
            {
                "type": "question",
                "index": next_idx,
                "total": total,
                "seconds": ROUND_DURATION_SEC,
                "question": next_q,
                "scoreboard": sb,
            },
        )

    return reveal


async def _start_match_locked(room: dict[str, Any], caller_uid: str, allow_solo: bool = False) -> None:
    if caller_uid != room["host_id"]:
        raise HTTPException(status_code=403, detail="Chỉ chủ phòng mới có quyền bắt đầu trận đấu.")
    if room["status"] != "waiting":
        raise HTTPException(status_code=409, detail="Trận đấu đã bắt đầu hoặc đã kết thúc.")
    if len(room["players"]) < 2 and not allow_solo:
        raise HTTPException(status_code=400, detail="Cần ít nhất 2 người chơi trong phòng để bắt đầu.")

    for pdata in room["players"].values():
        pdata["score"] = 0
        pdata["correct_count"] = 0

    room["status"] = "active"
    room["current_index"] = 0
    room["round_answers"] = {}
    room["last_reveal"] = None
    room["history"] = []
    room["round_started_at"] = time.monotonic()
    _schedule_round_timeout(room, 0)

    total = len(room["questions"])
    first_q = _public_question(room["questions"][0], 0, total)
    sb = _scoreboard(room)

    await _broadcast_room(
        room,
        {
            "type": "match_started",
            "code": room["code"],
            "total_questions": total,
            "seconds": ROUND_DURATION_SEC,
            "scoreboard": sb,
        },
    )
    await _broadcast_room(
        room,
        {
            "type": "question",
            "index": 0,
            "total": total,
            "seconds": ROUND_DURATION_SEC,
            "question": first_q,
            "scoreboard": sb,
        },
    )


async def _submit_answer_locked(
    room: dict[str, Any],
    caller_uid: str,
    question_index: int | None,
    answer_index: int,
) -> dict[str, Any]:
    if caller_uid not in room["players"]:
        raise HTTPException(status_code=403, detail="Bạn chưa tham gia phòng đấu này.")
    if room["status"] != "active":
        raise HTTPException(status_code=409, detail="Trận đấu chưa bắt đầu hoặc đã kết thúc.")

    cur_idx = int(room["current_index"])
    if question_index is not None and int(question_index) != cur_idx:
        raise HTTPException(
            status_code=409,
            detail=f"Câu hỏi hiện tại là #{cur_idx + 1}, không khớp lượt #{int(question_index) + 1}.",
        )

    ans_map = room["round_answers"].setdefault(cur_idx, {})
    if caller_uid in ans_map:
        raise HTTPException(status_code=409, detail="Bạn đã gửi đáp án cho câu hỏi này rồi.")

    q = room["questions"][cur_idx]
    remaining = _compute_timer_remaining(room)
    is_correct = int(answer_index) == int(q["answer_index"])
    points = (15 + max(0, int(round(remaining)))) if is_correct else 0

    if is_correct:
        room["players"][caller_uid]["score"] += points
        room["players"][caller_uid]["correct_count"] += 1

    ans_map[caller_uid] = {
        "answer_index": int(answer_index),
        "correct": is_correct,
        "points": points,
        "timed_out": False,
    }

    await _broadcast_room(
        room,
        {
            "type": "answer_locked",
            "index": cur_idx,
            "player_id": caller_uid,
            "answered_count": len(ans_map),
            "player_count": len(room["players"]),
        },
    )

    round_completed = len(ans_map) >= len(room["players"])
    reveal: dict[str, Any] | None = None
    if round_completed:
        _cancel_timer(room)
        reveal = await _finalize_round_locked(room, cur_idx)

    return {
        "ok": True,
        "question_index": cur_idx,
        "locked": True,
        "round_completed": round_completed,
        "waiting_for_opponent": not round_completed,
        "reveal": reveal,
        "room": _serialize_room(room, caller_uid),
    }


def _generate_room_code() -> str:
    for _ in range(32):
        code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
        if code not in _ARENA_ROOMS:
            return code
    return "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))


def _prune_stale_rooms_unlocked() -> None:
    now = time.monotonic()
    stale_codes = [
        c
        for c, r in _ARENA_ROOMS.items()
        if (now - float(r.get("created_mono") or now)) > 7200 and not r["sockets"]
    ]
    for c in stale_codes:
        r = _ARENA_ROOMS.pop(c, None)
        if r:
            _cancel_timer(r)


class ArenaCreateRoomPayload(BaseModel):
    level: str = Field("ALL", max_length=24)
    display_name: str = Field("", max_length=40)
    question_count: int = Field(10, ge=4, le=20)


class ArenaJoinRoomPayload(BaseModel):
    display_name: str = Field("", max_length=40)


class ArenaStartRoomPayload(BaseModel):
    allow_solo: bool = False


class ArenaAnswerPayload(BaseModel):
    question_index: int | None = None
    index: int | None = None
    answer_index: int = Field(..., ge=-1, le=10)


@router.post("/api/arena/rooms")
async def create_arena_room(
    request: Request,
    response: Response,
    payload: ArenaCreateRoomPayload | None = None,
) -> dict[str, Any]:
    body = payload or ArenaCreateRoomPayload()
    caller_uid = _resolve_http_player_id(request, response)
    disp_name = await _resolve_display_name(caller_uid, body.display_name)
    lvl = (body.level or "ALL").strip().upper() or "ALL"
    q_count = max(4, min(20, int(body.question_count or 10)))

    questions = await asyncio.to_thread(_sample_arena_questions_ro, lvl, q_count)
    if not questions:
        raise HTTPException(status_code=503, detail="Không tải được ngân hàng câu hỏi Arena.")

    async with _ROOMS_LOCK:
        _prune_stale_rooms_unlocked()
        code = _generate_room_code()
        now_iso = datetime.now(timezone.utc).isoformat()
        room: dict[str, Any] = {
            "code": code,
            "level": lvl,
            "status": "waiting",
            "host_id": caller_uid,
            "players": {
                caller_uid: {
                    "player_id": caller_uid,
                    "display_name": disp_name,
                    "score": 0,
                    "correct_count": 0,
                    "connected": False,
                }
            },
            "questions": questions,
            "current_index": 0,
            "round_answers": {},
            "round_started_at": 0.0,
            "last_reveal": None,
            "history": [],
            "sockets": {},
            "timer_task": None,
            "lock": asyncio.Lock(),
            "created_at": now_iso,
            "created_mono": time.monotonic(),
        }
        _ARENA_ROOMS[code] = room

    return {
        "ok": True,
        "code": code,
        "room": _serialize_room(room, caller_uid),
    }


@router.get("/api/arena/rooms")
async def list_open_arena_rooms() -> dict[str, Any]:
    rooms_out: list[dict[str, Any]] = []
    for code, room in list(_ARENA_ROOMS.items()):
        if room["status"] == "waiting" and len(room["players"]) < 2:
            host = room["players"].get(room["host_id"], {})
            rooms_out.append(
                {
                    "code": code,
                    "level": room["level"],
                    "status": room["status"],
                    "host_id": room["host_id"],
                    "host_name": host.get("display_name") or "Chủ phòng",
                    "player_count": len(room["players"]),
                    "max_players": 2,
                    "total_questions": len(room["questions"]),
                    "is_live_human": True,
                    "opponent_type": "human",
                    "created_at": room["created_at"],
                }
            )
    rooms_out.sort(key=lambda r: r["created_at"], reverse=True)
    return {"ok": True, "rooms": rooms_out, "count": len(rooms_out)}


@router.get("/api/arena/rooms/{code}")
async def get_arena_room(code: str, request: Request, response: Response) -> dict[str, Any]:
    clean_code = (code or "").strip().upper()
    room = _ARENA_ROOMS.get(clean_code)
    if not room:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng đấu.")
    caller_uid = _resolve_http_player_id(request, response)
    async with room["lock"]:
        return {
            "ok": True,
            "code": clean_code,
            "room": _serialize_room(room, caller_uid),
        }


@router.post("/api/arena/rooms/{code}/join")
async def join_arena_room(
    code: str,
    request: Request,
    response: Response,
    payload: ArenaJoinRoomPayload | None = None,
) -> dict[str, Any]:
    clean_code = (code or "").strip().upper()
    room = _ARENA_ROOMS.get(clean_code)
    if not room:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng đấu.")

    body = payload or ArenaJoinRoomPayload()
    caller_uid = _resolve_http_player_id(request, response)
    disp_name = await _resolve_display_name(caller_uid, body.display_name)

    async with room["lock"]:
        if caller_uid in room["players"]:
            if body.display_name.strip():
                room["players"][caller_uid]["display_name"] = disp_name
            room_data = _serialize_room(room, caller_uid)
        else:
            if room["status"] != "waiting":
                raise HTTPException(status_code=409, detail="Trận đấu đã bắt đầu hoặc đã kết thúc.")
            if len(room["players"]) >= 2:
                raise HTTPException(status_code=409, detail="Phòng đã đủ 2 người chơi.")
            room["players"][caller_uid] = {
                "player_id": caller_uid,
                "display_name": disp_name,
                "score": 0,
                "correct_count": 0,
                "connected": False,
            }
            room_data = _serialize_room(room, caller_uid)
            await _broadcast_room(
                room,
                {
                    "type": "player_joined",
                    "code": clean_code,
                    "player_id": caller_uid,
                    "display_name": disp_name,
                    "players": room_data["players"],
                    "player_count": len(room["players"]),
                },
            )

    return {"ok": True, "code": clean_code, "room": room_data}


@router.post("/api/arena/rooms/{code}/start")
async def start_arena_room(
    code: str,
    request: Request,
    response: Response,
    payload: ArenaStartRoomPayload | None = None,
) -> dict[str, Any]:
    clean_code = (code or "").strip().upper()
    room = _ARENA_ROOMS.get(clean_code)
    if not room:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng đấu.")

    body = payload or ArenaStartRoomPayload()
    caller_uid = _resolve_http_player_id(request, response)
    async with room["lock"]:
        await _start_match_locked(room, caller_uid, allow_solo=bool(body.allow_solo))
        room_data = _serialize_room(room, caller_uid)
    return {"ok": True, "code": clean_code, "room": room_data}


@router.post("/api/arena/rooms/{code}/answer")
async def submit_arena_answer(
    code: str,
    payload: ArenaAnswerPayload,
    request: Request,
    response: Response,
) -> dict[str, Any]:
    clean_code = (code or "").strip().upper()
    room = _ARENA_ROOMS.get(clean_code)
    if not room:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng đấu.")

    caller_uid = _resolve_http_player_id(request, response)
    q_idx = payload.question_index if payload.question_index is not None else payload.index
    async with room["lock"]:
        return await _submit_answer_locked(room, caller_uid, q_idx, payload.answer_index)


async def handle_arena_ws(websocket: WebSocket, code: str) -> None:
    clean_code = (code or "").strip().upper()
    await websocket.accept()
    room = _ARENA_ROOMS.get(clean_code)
    if not room:
        await websocket.send_text(json.dumps({"type": "error", "detail": "Không tìm thấy phòng đấu."}))
        await websocket.close(code=4004)
        return

    caller_uid = _resolve_ws_player_id(websocket)
    req_name = (websocket.query_params.get("name") or "").strip()[:40]
    disp_name = await _resolve_display_name(caller_uid, req_name)

    async with room["lock"]:
        if caller_uid not in room["players"]:
            if room["status"] != "waiting" or len(room["players"]) >= 2:
                await websocket.send_text(
                    json.dumps({"type": "error", "detail": "Phòng đã đủ 2 người hoặc đang diễn ra."})
                )
                await websocket.close(code=4003)
                return
            room["players"][caller_uid] = {
                "player_id": caller_uid,
                "display_name": disp_name,
                "score": 0,
                "correct_count": 0,
                "connected": True,
            }
        else:
            room["players"][caller_uid]["connected"] = True
            if req_name:
                room["players"][caller_uid]["display_name"] = disp_name

        room["sockets"][websocket] = caller_uid
        snapshot = _serialize_room(room, caller_uid)
        await websocket.send_text(json.dumps({"type": "room_state", **snapshot}, ensure_ascii=False))
        await _broadcast_room(
            room,
            {
                "type": "room_state",
                "code": clean_code,
                "status": room["status"],
                "players": snapshot["players"],
                "scoreboard": snapshot["scoreboard"],
                "player_count": snapshot["player_count"],
                "current_index": snapshot["current_index"],
                "total_questions": snapshot["total_questions"],
                "timer_remaining": snapshot["timer_remaining"],
                "current_question": snapshot["current_question"],
            },
        )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                continue
            if not isinstance(msg, dict):
                continue
            mtype = str(msg.get("type") or "").strip().lower()
            if mtype == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
                continue
            if mtype == "start":
                async with room["lock"]:
                    try:
                        await _start_match_locked(room, caller_uid, allow_solo=bool(msg.get("allow_solo")))
                    except HTTPException as exc:
                        await websocket.send_text(
                            json.dumps({"type": "error", "detail": exc.detail}, ensure_ascii=False)
                        )
            elif mtype == "answer":
                async with room["lock"]:
                    try:
                        q_idx = msg.get("question_index", msg.get("index"))
                        ans_idx = int(msg.get("answer_index", -1))
                        res = await _submit_answer_locked(
                            room,
                            caller_uid,
                            int(q_idx) if q_idx is not None else None,
                            ans_idx,
                        )
                        await websocket.send_text(
                            json.dumps(
                                {
                                    "type": "answer_ack",
                                    "question_index": res["question_index"],
                                    "locked": True,
                                    "round_completed": res["round_completed"],
                                },
                                ensure_ascii=False,
                            )
                        )
                    except HTTPException as exc:
                        await websocket.send_text(
                            json.dumps({"type": "error", "detail": exc.detail}, ensure_ascii=False)
                        )
    except WebSocketDisconnect:
        async with room["lock"]:
            room["sockets"].pop(websocket, None)
            if caller_uid in room["players"]:
                room["players"][caller_uid]["connected"] = any(
                    pid == caller_uid for pid in room["sockets"].values()
                )
            sb = _scoreboard(room)
            await _broadcast_room(
                room,
                {
                    "type": "room_state",
                    "code": clean_code,
                    "status": room["status"],
                    "players": sb,
                    "scoreboard": sb,
                    "player_count": len(room["players"]),
                },
            )


async def ws_arena_room(websocket: WebSocket, code: str) -> None:
    """Alias for `handle_arena_ws` matching router export conventions."""
    await handle_arena_ws(websocket, code)
