"""FastAPI routers (/api/v25/gamehub & hardened /api/v24/gamehub) for Zopalish V25.0 verified open-source games.

All legacy games are permanently retired (410 Gone); preserves read-only legacy XP history separately,
enforces server-signed HMAC session nonces, idempotent event_id deduplication, and minimum gameplay telemetry thresholds.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "dist" / "games" / "NEW_GAME_MANIFEST.json"
MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "public" / "games" / "NEW_GAME_MANIFEST.json"

router = APIRouter(prefix="/api/v24/gamehub", tags=["zopagamehub"])
router_v25 = APIRouter(prefix="/api/v25/gamehub", tags=["zopagamehub-v25"])

_cloud_db: Any = None
_resolve_user_id: Callable[[Request], str] | None = None

_RETIRED_LEGACY_GAME_IDS: frozenset[str] = frozenset(
    {
        "neverwell_moor",
        "gothicvania_cemetery",
        "lexicon_hollow",
        "aether_village",
        "typeemup",
        "word_sokoban",
        "memory_safari",
        "typeblaster",
        "blob_knight",
        "arcade_memory",
        "arcade_sentence",
        "arcade_spelling",
        "arcade_listening",
        "odyssey",
        "typing_rush",
        "sentence_builder",
        "spelling_kingdom",
        "english_life",
        "listening_adventure",
        "little_explorers",
    }
)

_QUEST_BANK: dict[str, list[dict[str, Any]]] = {
    "hellshard": [
        {
            "id": "hs_q1_vessel",
            "cefr": "B1",
            "title_en": "Awaken at Cinder Cemetery",
            "objective_en": "Select one of the 4 Vessels, descend into Cinder Cemetery, and defeat your first skeletons.",
            "objective_vi": "Chọn 1 trong 4 lớp nhân vật, tiến vào Cinder Cemetery và hạ gục nhóm quái đầu tiên.",
            "clue_en": "Notice the Vessel stats: Vitality, Swiftness, Resonance and Glacial Snare.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "vessel", "ipa": "/ˈves.əl/", "vi": "chiến binh chứa sức mạnh"},
                {"word": "resilient", "ipa": "/rɪˈzɪl.jənt/", "vi": "kiên cường"},
                {"word": "warden", "ipa": "/ˈwɔː.dən/", "vi": "người canh giữ"},
            ],
            "reward_xp": 35,
        },
        {
            "id": "hs_q2_cathedral",
            "cefr": "B2",
            "title_en": "Claim the First Hellshard",
            "objective_en": "Collect XP crystals, activate an upgrade, and survive combat to confront Mourning Maw.",
            "objective_vi": "Thu thập tinh thể XP, mở khóa nâng cấp và đối đầu trùm Mourning Maw.",
            "clue_en": "Use Shift (Dash) for i-frames when Mourning Maw telegraphs a sweep.",
            "min_play_sec": 12,
            "min_actions": 8,
            "vocab": [
                {"word": "shard", "ipa": "/ʃɑːd/", "vi": "mảnh vỡ"},
                {"word": "cathedral", "ipa": "/kəˈθiː.drəl/", "vi": "đại giáo đường"},
                {"word": "oblivion", "ipa": "/əˈblɪv.i.ən/", "vi": "sự lãng quên"},
            ],
            "reward_xp": 50,
        },
    ],
    "infernal_ascent": [
        {
            "id": "ia_q1_chronicler",
            "cefr": "A2",
            "title_en": "Speak with the Chronicler",
            "objective_en": "Explore The Hub town, visit the Healing Fountain, and interact with the Chronicler or Shopkeeper.",
            "objective_vi": "Khám phá thị trấn The Hub, thăm Đài hồi máu và trò chuyện cùng Chronicler hoặc Cửa hàng.",
            "clue_en": "Move with WASD and press R near NPCs or glowing portals in The Hub.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "chronicler", "ipa": "/ˈkrɒn.ɪ.klər/", "vi": "người chép sử"},
                {"word": "fountain", "ipa": "/ˈfaʊn.tɪn/", "vi": "đài phun nước"},
                {"word": "inventory", "ipa": "/ˈɪn.vən.tər.i/", "vi": "túi đồ"},
            ],
            "reward_xp": 30,
        },
        {
            "id": "ia_q2_sin_realm",
            "cefr": "B1",
            "title_en": "Enter the First Sin Realm",
            "objective_en": "Step into one of the seven portals (Wrath, Lust, Greed, etc.), dodge traps, and loot gear.",
            "objective_vi": "Bước vào cổng thế giới hầm ngục, né đòn bằng Space và thu thập chiến lợi phẩm.",
            "clue_en": "Press E to equip stronger items and L to allocate level-up stats.",
            "min_play_sec": 12,
            "min_actions": 8,
            "vocab": [
                {"word": "ascend", "ipa": "/əˈsend/", "vi": "leo lên, thăng tiến"},
                {"word": "rarity", "ipa": "/ˈreə.rə.ti/", "vi": "độ hiếm"},
                {"word": "labyrinth", "ipa": "/ˈlæb.ər.ɪnθ/", "vi": "mê cung"},
            ],
            "reward_xp": 45,
        },
    ],
    "embervale": [
        {
            "id": "ev_q1_brookhollow",
            "cefr": "A1",
            "title_en": "Visit Brookhollow & Meet the Elder",
            "objective_en": "Walk from Rua's Meadow into Brookhollow village and talk to the Elder inside the cottage.",
            "objective_vi": "Đi từ Đồng cỏ vào làng Brookhollow và trò chuyện cùng Già làng (Elder).",
            "clue_en": "Follow the stone road north to Brookhollow and press Z or Space to speak with villagers.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "meadow", "ipa": "/ˈmed.əʊ/", "vi": "đồng cỏ"},
                {"word": "village", "ipa": "/ˈvɪl.ɪdʒ/", "vi": "ngôi làng"},
                {"word": "elder", "ipa": "/ˈel.dər/", "vi": "bô lão / già làng"},
            ],
            "reward_xp": 25,
        },
        {
            "id": "ev_q2_verdant_blade",
            "cefr": "A2",
            "title_en": "Claim the Elder's Blade",
            "objective_en": "Receive the Elder's Blade and clear the slimes blocking the forest road toward Hollow Ruins.",
            "objective_vi": "Nhận Thanh kiếm cổ từ Elder và đánh bại slime cản đường tới phế tích Hollow Ruins.",
            "clue_en": "Press Z to swing your sword and M anytime to toggle chiptune audio.",
            "min_play_sec": 10,
            "min_actions": 6,
            "vocab": [
                {"word": "crown", "ipa": "/kraʊn/", "vi": "vương miện"},
                {"word": "ruins", "ipa": "/ˈruː.ɪnz/", "vi": "tàn tích"},
                {"word": "courage", "ipa": "/ˈkʌr.ɪdʒ/", "vi": "lòng can đảm"},
            ],
            "reward_xp": 40,
        },
    ],
}

_ACTIVE_GAME_IDS: frozenset[str] = frozenset(_QUEST_BANK.keys())


def _hmac_secret() -> bytes:
    sec = os.environ.get("JWT_SECRET", "").strip()
    if sec:
        return sec.encode("utf-8")
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    if key_file.is_file():
        return key_file.read_bytes()
    return b"zopalish-v25-local-ephemeral-hmac-key"


def _sign_session_token(uid: str, game_id: str, build_sha: str, exp: int, nonce: str) -> str:
    payload = f"{uid}|{game_id}|{build_sha}|{exp}|{nonce}"
    sig = hmac.new(_hmac_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{nonce}.{sig}"


def _verify_session_token(token: str, uid: str, game_id: str) -> dict[str, Any] | None:
    parts = (token or "").strip().split(".")
    if len(parts) != 3:
        return None
    exp_s, nonce, sig = parts
    try:
        exp = int(exp_s)
    except ValueError:
        return None
    if exp < int(time.time()):
        return None
    manifest = _load_manifest()
    game_meta = next((g for g in manifest.get("games", []) if g.get("id") == game_id), {})
    build_sha = str(game_meta.get("commit_sha") or "v25")
    expected_payload = f"{uid}|{game_id}|{build_sha}|{exp}|{nonce}"
    expected_sig = hmac.new(_hmac_secret(), expected_payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return {"exp": exp, "nonce": nonce, "build_sha": build_sha}


def init_zopagamehub_routes(cloud_db: Any, resolve_user_id: Callable[[Request], str]) -> None:
    global _cloud_db, _resolve_user_id
    _cloud_db = cloud_db
    _resolve_user_id = resolve_user_id


class GameSessionRequest(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)


class GameHubEventPayload(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)
    event_type: str = Field(default="heartbeat", max_length=48)  # ready | heartbeat | quest_complete | vocab_srs | save
    event_id: str = Field(default="", max_length=128)
    session_token: str = Field(default="", max_length=256)
    cefr: str = Field(default="B1", max_length=16)
    quest_id: str = Field(default="", max_length=64)
    vocab_word: str = Field(default="", max_length=64)
    playtime_sec: float = Field(default=0.0, ge=0.0, le=86400.0)
    actions_count: int = Field(default=0, ge=0, le=1000000)
    canvas_active: bool = Field(default=False)
    save_snapshot: dict[str, Any] = Field(default_factory=dict)


def _uid(request: Request) -> str:
    if _resolve_user_id is not None:
        return str(_resolve_user_id(request))
    return "guest"


def _guard_game_id(game_id: str) -> str:
    gid = (game_id or "").strip().lower()
    if gid in _RETIRED_LEGACY_GAME_IDS:
        raise HTTPException(
            status_code=410,
            detail=f"Legacy game '{gid}' was retired in Zopalish V25.0. Historical XP remains preserved under legacy history.",
        )
    if gid not in _ACTIVE_GAME_IDS:
        raise HTTPException(status_code=404, detail=f"Unknown or unapproved game_id '{gid}'.")
    return gid


def _load_manifest() -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": "zopalish-new-game-manifest-v25.0",
        "owner_accepted": 0,
        "active_legacy_games": 0,
        "games": [],
    }
    manifest_file = DIST_MANIFEST_PATH if DIST_MANIFEST_PATH.is_file() else MANIFEST_PATH
    if manifest_file.is_file():
        data = json.loads(manifest_file.read_text(encoding="utf-8"))
    # Strictly filter out any legacy IDs as defense-in-depth
    filtered = [
        g for g in (data.get("games") or [])
        if str(g.get("id") or "") in _ACTIVE_GAME_IDS and str(g.get("id") or "") not in _RETIRED_LEGACY_GAME_IDS
    ]
    for g in filtered:
        gid = g.get("id", "")
        g["quests"] = _QUEST_BANK.get(gid, [])
    data["games"] = filtered
    data["active_legacy_games"] = 0
    return data


@router.get("/catalog")
@router_v25.get("/catalog")
async def gamehub_catalog() -> dict[str, Any]:
    return {"ok": True, **_load_manifest()}


@router_v25.post("/session")
async def create_game_session(payload: GameSessionRequest, request: Request) -> dict[str, Any]:
    gid = _guard_game_id(payload.game_id)
    uid = _uid(request)
    manifest = _load_manifest()
    game_meta = next((g for g in manifest.get("games", []) if g.get("id") == gid), {})
    build_sha = str(game_meta.get("commit_sha") or "v25")
    exp = int(time.time()) + 14400  # 4h play session window
    nonce = secrets.token_hex(12)
    token = _sign_session_token(uid, gid, build_sha, exp, nonce)
    return {
        "ok": True,
        "game_id": gid,
        "build_sha": build_sha,
        "session_token": token,
        "expires_at": exp,
    }


@router_v25.get("/legacy-history")
async def get_legacy_game_history(request: Request) -> dict[str, Any]:
    """Read-only view of preserved legacy XP/progress from retired games."""
    uid = _uid(request)
    if _cloud_db is None:
        return {"ok": True, "total_legacy_xp": 0, "items": []}
    rows = await _cloud_db.query_all(
        "SELECT kind, item_key, completed, best_score, meta_json, updated_at FROM user_progress "
        "WHERE user_id = ? AND kind IN ('gamehub_state', 'game_stats') ORDER BY updated_at DESC",
        (uid,),
    )
    items: list[dict[str, Any]] = []
    total_xp = 0
    for r in rows or []:
        key = str(r.get("item_key") or "").lower()
        if key in _RETIRED_LEGACY_GAME_IDS or r.get("kind") == "game_stats":
            xp_val = int(r.get("best_score") or 0)
            total_xp += xp_val
            items.append(
                {
                    "legacy_id": key,
                    "kind": r.get("kind"),
                    "best_score": xp_val,
                    "completed": int(r.get("completed") or 0),
                    "updated_at": r.get("updated_at") or "",
                    "playable": False,
                    "status": "RETIRED_PRESERVED_READONLY",
                }
            )
    return {"ok": True, "total_legacy_xp": total_xp, "items": items}


@router.get("/state")
@router_v25.get("/state")
async def get_gamehub_state(
    request: Request,
    game_id: str = Query(..., min_length=2, max_length=64),
) -> dict[str, Any]:
    gid = _guard_game_id(game_id)
    uid = _uid(request)
    default_state = {
        "game_id": gid,
        "xp": 0,
        "completed_quests": [],
        "completed_events": [],
        "inventory": ["Zopa Lexicon Tome"],
        "srs_words": [],
        "save_snapshot": {},
        "playtime_sec": 0.0,
        "quests": _QUEST_BANK.get(gid, []),
    }
    if _cloud_db is None:
        return {"ok": True, **default_state}
    row = await _cloud_db.query_one(
        "SELECT best_score, meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'gamehub_v25_state' AND item_key = ?",
        (uid, gid),
    )
    if not row:
        return {"ok": True, **default_state}
    try:
        meta = json.loads(row["meta_json"] or "{}")
    except Exception:
        meta = {}
    return {
        "ok": True,
        "game_id": gid,
        "xp": int(row["best_score"] or meta.get("xp") or 0),
        "completed_quests": list(meta.get("completed_quests") or []),
        "completed_events": list(meta.get("completed_events") or []),
        "inventory": list(meta.get("inventory") or ["Zopa Lexicon Tome"]),
        "srs_words": list(meta.get("srs_words") or []),
        "save_snapshot": dict(meta.get("save_snapshot") or {}),
        "playtime_sec": float(meta.get("playtime_sec") or 0.0),
        "updated_at": row.get("updated_at") or "",
        "quests": _QUEST_BANK.get(gid, []),
    }


@router.post("/event")
@router_v25.post("/event")
async def record_gamehub_event(payload: GameHubEventPayload, request: Request) -> dict[str, Any]:
    gid = _guard_game_id(payload.game_id)
    uid = _uid(request)

    if not _verify_session_token(payload.session_token, uid, gid):
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing server-signed game session_token. Start a verified game session first.",
        )

    cur = await get_gamehub_state(request, game_id=gid)
    xp = int(cur.get("xp") or 0)
    completed = list(cur.get("completed_quests") or [])
    completed_events = list(cur.get("completed_events") or [])
    inventory = list(cur.get("inventory") or ["Zopa Lexicon Tome"])
    srs_words = list(cur.get("srs_words") or [])
    save_snap = dict(cur.get("save_snapshot") or {})
    best_playtime = max(float(cur.get("playtime_sec") or 0.0), float(payload.playtime_sec or 0.0))

    xp_awarded = 0
    duplicate_event = False

    if payload.event_type == "quest_complete":
        if not payload.quest_id or not payload.event_id:
            raise HTTPException(status_code=422, detail="quest_complete requires non-empty quest_id and event_id.")
        quest = next((q for q in _QUEST_BANK.get(gid, []) if q["id"] == payload.quest_id), None)
        if not quest:
            raise HTTPException(status_code=404, detail=f"Quest '{payload.quest_id}' not found for game '{gid}'.")

        min_sec = float(quest.get("min_play_sec") or 5)
        min_act = int(quest.get("min_actions") or 3)
        if float(payload.playtime_sec) < min_sec or int(payload.actions_count) < min_act or not payload.canvas_active:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Insufficient real gameplay proof for quest '{payload.quest_id}': "
                    f"need playtime>={min_sec}s, actions>={min_act}, canvas_active=True."
                ),
            )

        if payload.event_id in completed_events or payload.quest_id in completed:
            duplicate_event = True
        else:
            xp_awarded = int(quest["reward_xp"])
            xp += xp_awarded
            completed.append(payload.quest_id)
            completed_events.append(payload.event_id)
            relic = f"Relic:{payload.quest_id}"
            if relic not in inventory:
                inventory.append(relic)
    elif payload.event_type == "vocab_srs":
        w = (payload.vocab_word or "").strip().lower()
        if not w or len(w) > 48:
            raise HTTPException(status_code=422, detail="Invalid vocab_word for vocab_srs.")
        if w not in srs_words:
            srs_words.append(w)

    if payload.save_snapshot and len(json.dumps(payload.save_snapshot)) <= 16384:
        save_snap.update(payload.save_snapshot)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    meta = {
        "xp": xp,
        "cefr": payload.cefr,
        "last_event": payload.event_type,
        "playtime_sec": round(best_playtime, 1),
        "completed_quests": completed[-30:],
        "completed_events": completed_events[-60:],
        "inventory": inventory[-30:],
        "srs_words": srs_words[-80:],
        "save_snapshot": save_snap,
    }
    if _cloud_db is not None and not duplicate_event:
        await _cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'gamehub_v25_state', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
              completed = excluded.completed,
              best_score = excluded.best_score,
              meta_json = excluded.meta_json,
              updated_at = excluded.updated_at
            """,
            (uid, gid, len(completed), xp, json.dumps(meta, ensure_ascii=False), now),
        )
    return {
        "ok": True,
        "game_id": gid,
        "xp": xp,
        "xp_awarded": xp_awarded,
        "idempotent_duplicate": duplicate_event,
        "completed_quests": meta["completed_quests"],
        "inventory": meta["inventory"],
        "srs_words": meta["srs_words"],
        "save_snapshot": meta["save_snapshot"],
    }
