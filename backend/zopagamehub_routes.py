"""FastAPI router for ZopaGameHub real open-source game bridge, XP/Save persistence, and adaptive CEFR quests."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "dist" / "games" / "GAME_LICENSE_MANIFEST.json"
MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "public" / "games" / "GAME_LICENSE_MANIFEST.json"

router = APIRouter(prefix="/api/v24/gamehub", tags=["zopagamehub"])

_cloud_db: Any = None
_resolve_user_id: Callable[[Request], str] | None = None

_QUEST_BANK: dict[str, list[dict[str, Any]]] = {
    "neverwell_moor": [
        {
            "id": "nm_q1_village",
            "cefr": "A1",
            "title_en": "Greet the Moor Watchers",
            "objective_en": "Cross the wooden bridge into Neverwell village and inspect a glowing signpost.",
            "objective_vi": "Băng qua cầu gỗ vào làng Neverwell và kiểm tra biển chỉ dẫn.",
            "vocab": [
                {"word": "bridge", "ipa": "/brɪdʒ/", "vi": "cây cầu"},
                {"word": "village", "ipa": "/ˈvɪl.ɪdʒ/", "vi": "ngôi làng"},
                {"word": "lantern", "ipa": "/ˈlæn.tən/", "vi": "đèn lồng"},
            ],
            "reward_xp": 25,
        },
        {
            "id": "nm_q2_treasure",
            "cefr": "B1",
            "title_en": "Forgotten Orchard Chest",
            "objective_en": "Explore the meadow path to locate three iron coins or open a wooden chest.",
            "objective_vi": "Khám phá lối đồng cỏ để tìm đồng xu hoặc mở rương gỗ.",
            "vocab": [
                {"word": "meadow", "ipa": "/ˈmed.əʊ/", "vi": "đồng cỏ"},
                {"word": "compass", "ipa": "/ˈkʌm.pəs/", "vi": "la bàn"},
                {"word": "treasure", "ipa": "/ˈtreʒ.ər/", "vi": "kho báu"},
            ],
            "reward_xp": 35,
        },
        {
            "id": "nm_q3_dungeon",
            "cefr": "B2",
            "title_en": "Echoes Beneath the Moor",
            "objective_en": "Venture past the northern trees, defeat patrolling snakes, and uncover the ancient gate.",
            "objective_vi": "Tiến qua rặng cây phía bắc, vượt chướng ngại và tìm cổng cổ.",
            "vocab": [
                {"word": "venture", "ipa": "/ˈven.tʃər/", "vi": "mạo hiểm tiến vào"},
                {"word": "courage", "ipa": "/ˈkʌr.ɪdʒ/", "vi": "lòng dũng cảm"},
                {"word": "ancient", "ipa": "/ˈeɪn.ʃənt/", "vi": "cổ xưa"},
            ],
            "reward_xp": 50,
        },
    ],
    "gothicvania_cemetery": [
        {
            "id": "gv_q1_gate",
            "cefr": "A2",
            "title_en": "Moonlit Graveyard Sprint",
            "objective_en": "Dash across the moonlit cemetery and defeat the first rising skeleton.",
            "objective_vi": "Chạy qua nghĩa trang dưới trăng và hạ bộ xương đầu tiên.",
            "vocab": [
                {"word": "cemetery", "ipa": "/ˈsem.ə.tri/", "vi": "nghĩa trang"},
                {"word": "moonlit", "ipa": "/ˈmuːn.lɪt/", "vi": "dưới ánh trăng"},
                {"word": "strike", "ipa": "/straɪk/", "vi": "tấn công"},
            ],
            "reward_xp": 30,
        },
        {
            "id": "gv_q2_relic",
            "cefr": "B1",
            "title_en": "Phantom Watch",
            "objective_en": "Survive the graveyard ambush and clear Level 1 without losing all health.",
            "objective_vi": "Vượt cuộc phục kích và hoàn thành Màn 1.",
            "vocab": [
                {"word": "ambush", "ipa": "/ˈæm.bʊʃ/", "vi": "phục kích"},
                {"word": "agile", "ipa": "/ˈædʒ.aɪl/", "vi": "nhanh nhẹn"},
                {"word": "relic", "ipa": "/ˈrel.ɪk/", "vi": "di vật"},
            ],
            "reward_xp": 40,
        },
        {
            "id": "gv_q3_crypt",
            "cefr": "C1",
            "title_en": "Crypt Conqueror",
            "objective_en": "Master jump-slash timing to advance to Stage 2/3 and banish the dark horde.",
            "objective_vi": "Làm chủ nhịp nhảy chém để tiến tới Màn 2/3.",
            "vocab": [
                {"word": "banish", "ipa": "/ˈbæn.ɪʃ/", "vi": "trục xuất"},
                {"word": "resilient", "ipa": "/rɪˈzɪl.jənt/", "vi": "kiên cường"},
                {"word": "sanctuary", "ipa": "/ˈsæŋk.tʃʊə.ri/", "vi": "thánh điện"},
            ],
            "reward_xp": 60,
        },
    ],
}


def init_zopagamehub_routes(cloud_db: Any, resolve_user_id: Callable[[Request], str]) -> None:
    global _cloud_db, _resolve_user_id
    _cloud_db = cloud_db
    _resolve_user_id = resolve_user_id


class GameHubEventPayload(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)
    event_type: str = Field(default="heartbeat", max_length=48)  # ready | heartbeat | quest_complete | vocab_srs | save
    cefr: str = Field(default="B1", max_length=16)
    xp_delta: int = Field(default=0, ge=0, le=200)
    quest_id: str = Field(default="", max_length=64)
    vocab_word: str = Field(default="", max_length=64)
    save_snapshot: dict[str, Any] = Field(default_factory=dict)


def _uid(request: Request) -> str:
    if _resolve_user_id is not None:
        return str(_resolve_user_id(request))
    return "guest"


@router.get("/catalog")
async def gamehub_catalog() -> dict[str, Any]:
    data: dict[str, Any] = {"schema": "zopalish-gamehub-license-manifest-1.0", "games": []}
    manifest_file = DIST_MANIFEST_PATH if DIST_MANIFEST_PATH.is_file() else MANIFEST_PATH
    if manifest_file.is_file():
        data = json.loads(manifest_file.read_text(encoding="utf-8"))
    for g in data.get("games") or []:
        gid = g.get("id", "")
        g["quests"] = _QUEST_BANK.get(gid, [])
    return {"ok": True, **data}


@router.get("/state")
async def get_gamehub_state(
    request: Request,
    game_id: str = Query(..., min_length=2, max_length=64),
) -> dict[str, Any]:
    uid = _uid(request)
    default_state = {
        "game_id": game_id,
        "xp": 0,
        "completed_quests": [],
        "inventory": ["Traveler Map"],
        "srs_words": [],
        "save_snapshot": {},
        "quests": _QUEST_BANK.get(game_id, []),
    }
    if _cloud_db is None:
        return {"ok": True, **default_state}
    row = await _cloud_db.query_one(
        "SELECT best_score, meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'gamehub_state' AND item_key = ?",
        (uid, game_id),
    )
    if not row:
        return {"ok": True, **default_state}
    try:
        meta = json.loads(row["meta_json"] or "{}")
    except Exception:
        meta = {}
    return {
        "ok": True,
        "game_id": game_id,
        "xp": int(row["best_score"] or meta.get("xp") or 0),
        "completed_quests": list(meta.get("completed_quests") or []),
        "inventory": list(meta.get("inventory") or ["Traveler Map"]),
        "srs_words": list(meta.get("srs_words") or []),
        "save_snapshot": dict(meta.get("save_snapshot") or {}),
        "updated_at": row.get("updated_at") or "",
        "quests": _QUEST_BANK.get(game_id, []),
    }


@router.post("/event")
async def record_gamehub_event(payload: GameHubEventPayload, request: Request) -> dict[str, Any]:
    uid = _uid(request)
    cur = await get_gamehub_state(request, game_id=payload.game_id)
    xp = int(cur.get("xp") or 0) + int(payload.xp_delta or 0)
    completed = list(cur.get("completed_quests") or [])
    inventory = list(cur.get("inventory") or ["Traveler Map"])
    srs_words = list(cur.get("srs_words") or [])
    save_snap = dict(cur.get("save_snapshot") or {})

    if payload.quest_id and payload.quest_id not in completed:
        completed.append(payload.quest_id)
        item_label = f"Relic:{payload.quest_id}"
        if item_label not in inventory:
            inventory.append(item_label)
    if payload.vocab_word and payload.vocab_word not in srs_words:
        srs_words.append(payload.vocab_word)
    if payload.save_snapshot:
        save_snap.update(payload.save_snapshot)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    meta = {
        "xp": xp,
        "cefr": payload.cefr,
        "last_event": payload.event_type,
        "completed_quests": completed[-30:],
        "inventory": inventory[-30:],
        "srs_words": srs_words[-80:],
        "save_snapshot": save_snap,
    }
    if _cloud_db is not None:
        await _cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'gamehub_state', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
              completed = excluded.completed,
              best_score = excluded.best_score,
              meta_json = excluded.meta_json,
              updated_at = excluded.updated_at
            """,
            (uid, payload.game_id, len(completed), xp, json.dumps(meta, ensure_ascii=False), now),
        )
    return {
        "ok": True,
        "game_id": payload.game_id,
        "xp": xp,
        "completed_quests": meta["completed_quests"],
        "inventory": meta["inventory"],
        "srs_words": meta["srs_words"],
        "save_snapshot": meta["save_snapshot"],
    }
