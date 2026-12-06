"""
Zopa Companion — Per-User Isolated Companion Backend Router.

Exports:
  - `router`: FastAPI APIRouter for `/api/companion/*` endpoints
  - `init_zopa_companion_routes(cloud_db, resolve_user_id_fn)`: binds shared DB & auth resolver

Design principles:
  - Strictly scoped to `resolve_user_id(request)` (never trusts client-supplied user_id).
  - Zero fake stats, zero paid items, zero streak punishment.
  - Accessories & expressions unlock strictly from real XP, level, and activity counts.
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(tags=["zopa-companion"])

_cloud_db_ref: Any = None
_resolve_user_id_fn: Callable[[Request], str] | None = None

_TABLE_LOCK = asyncio.Lock()
_TABLE_READY_BACKEND: str | None = None

ALL_EXPRESSIONS: tuple[str, ...] = (
    "idle",
    "swimming",
    "greeting",
    "floating",
    "blinking",
    "looking_around",
    "following_cursor",
    "happy",
    "excited",
    "curious",
    "thinking",
    "confused",
    "sleeping",
    "waking_up",
    "reading",
    "listening",
    "speaking",
    "celebrating",
    "encouraging",
    "dancing",
    "playing",
    "discovering",
    "leveling_up",
)

STARTER_EXPRESSIONS: tuple[str, ...] = (
    "idle",
    "swimming",
    "greeting",
    "floating",
    "blinking",
    "looking_around",
    "following_cursor",
    "happy",
    "curious",
)

STARTER_ACCESSORIES: tuple[str, ...] = ("aurora_scarf", "pearl_shell")

ALL_ACCESSORIES: tuple[dict[str, Any], ...] = (
    {
        "id": "aurora_scarf",
        "name_vi": "Khăn Aurora",
        "desc_vi": "Khăn choàng cực quang ấm áp (mặc định)",
        "unlock_hint_vi": "Mở khóa sẵn cho người bạn mới",
    },
    {
        "id": "pearl_shell",
        "name_vi": "Vỏ Sò Ngọc Trai",
        "desc_vi": "Huy hiệu vỏ sò lấp lánh (mặc định)",
        "unlock_hint_vi": "Mở khóa sẵn cho người bạn mới",
    },
    {
        "id": "reading_glasses",
        "name_vi": "Kính Đọc Sách",
        "desc_vi": "Gọng kính tròn dịu mắt khi đọc truyện & bài học",
        "unlock_hint_vi": "Đạt 30 XP hoặc hoàn thành 1 bài đọc / bài học",
    },
    {
        "id": "aurora_headphones",
        "name_vi": "Tai Nghe Aurora",
        "desc_vi": "Tai nghe phát sáng theo nhịp nhạc tiếng Anh",
        "unlock_hint_vi": "Đạt 50 XP hoặc nghe 1 bài hát / audio",
    },
    {
        "id": "explorer_hat",
        "name_vi": "Mũ Thám Hiểm",
        "desc_vi": "Mũ đồng hành chinh phục các hòn đảo kiến thức",
        "unlock_hint_vi": "Đạt Cấp 2 (100 XP) hoặc 10 hoạt động học tập",
    },
    {
        "id": "diving_goggles",
        "name_vi": "Kính Lặn San Hô",
        "desc_vi": "Kính lặn đại dương giúp Zopa săn bóng nước",
        "unlock_hint_vi": "Bấm 5 bóng nước hoặc đạt 120 XP",
    },
    {
        "id": "scholar_ribbon",
        "name_vi": "Nơ Học Giả",
        "desc_vi": "Nơ ruy băng dành cho chuỗi câu trả lời chính xác",
        "unlock_hint_vi": "Trả lời đúng 10 câu hoặc đạt 200 XP",
    },
    {
        "id": "star_wand",
        "name_vi": "Đũa Phép Sao Biển",
        "desc_vi": "Đũa sao phát sáng cổ vũ khi luyện AI & Game",
        "unlock_hint_vi": "Thắng 2 trò chơi, 3 lượt AI Tutor hoặc 300 XP",
    },
    {
        "id": "pearl_crown",
        "name_vi": "Vương Miện Ngọc Trai",
        "desc_vi": "Vương miện tình bạn sâu sắc vùng Vịnh Aurora",
        "unlock_hint_vi": "Đạt Cấp 5 (400 XP) hoặc 250 điểm thân thiết",
    },
)

ALLOWED_ACCESSORY_IDS: frozenset[str] = frozenset(
    ["none", *(item["id"] for item in ALL_ACCESSORIES)]
)

ALLOWED_ROOM_THEMES: tuple[dict[str, str], ...] = (
    {
        "id": "aurora_lagoon",
        "name_vi": "Studio Cực Quang (Aurora Studio)",
        "desc_vi": "Không gian học tập ánh sáng dịu êm, tập trung cao độ",
    },
    {
        "id": "coral_library",
        "name_vi": "Phòng Đọc Ấm Áp (Warm Study Room)",
        "desc_vi": "Góc đọc sách và luyện thi yên tĩnh với tông màu ấm",
    },
    {
        "id": "starlight_cove",
        "name_vi": "Studio Đêm Tĩnh (Starlight Studio)",
        "desc_vi": "Nền tối dịu mắt cho các buổi ôn luyện buổi tối",
    },
)

ALLOWED_ROOM_THEME_IDS: frozenset[str] = frozenset(t["id"] for t in ALLOWED_ROOM_THEMES)

ALLOWED_INTENSITIES: frozenset[str] = frozenset({"gentle", "normal", "playful", "standard", "lively"})

DEFAULT_SETTINGS: dict[str, Any] = {
    "visible": True,
    "enabled": True,
    "reducedMotion": False,
    "reduced_motion": False,
    "soundEnabled": True,
    "sound_enabled": True,
    "bubblesEnabled": True,
    "bubbles_enabled": True,
    "suggestionsEnabled": True,
    "suggestions_enabled": True,
    "draggingEnabled": True,
    "dragging_enabled": True,
    "intensity": "normal",
}

# Legitimate learning & gentle care events -> (xp_base, friendship_delta, default_mood)
EVENT_REWARDS: dict[str, tuple[int, int, str]] = {
    "answer_correct": (10, 5, "celebrating"),
    "answer_incorrect": (2, 3, "encouraging"),
    "lesson_complete": (25, 12, "celebrating"),
    "pet": (2, 6, "happy"),
    "bubble_pop": (3, 4, "playing"),
    "story_read": (15, 8, "reading"),
    "music_listen": (8, 5, "listening"),
    "game_win": (20, 10, "excited"),
    "ai_reply": (6, 5, "speaking"),
}

DAILY_ACTIVITY_TARGETS: tuple[dict[str, Any], ...] = (
    {"id": "pet", "label_vi": "Vuốt ve Zopa nhẹ nhàng", "target": 3},
    {"id": "bubble_pop", "label_vi": "Chạm vỡ bóng nước vui", "target": 5},
    {"id": "answer_correct", "label_vi": "Trả lời đúng câu hỏi", "target": 5},
    {"id": "story_read", "label_vi": "Đọc truyện hoặc hoàn thành bài", "target": 1},
    {"id": "music_listen", "label_vi": "Nghe nhạc hoặc âm thanh", "target": 1},
    {"id": "ai_reply", "label_vi": "Hỏi đáp cùng Gia sư AI", "target": 1},
)

FRIENDSHIP_TIERS: tuple[dict[str, Any], ...] = (
    {"tier": 1, "key": "new_friend", "name_vi": "Bạn Mới Quen", "min_pts": 0},
    {"tier": 2, "key": "companion", "name_vi": "Bạn Đồng Hành", "min_pts": 50},
    {"tier": 3, "key": "close_friend", "name_vi": "Bạn Thân Đại Dương", "min_pts": 150},
    {"tier": 4, "key": "soulmate", "name_vi": "Tri Kỷ Aurora", "min_pts": 300},
    {"tier": 5, "key": "legend", "name_vi": "Huyền Thoại San Hô", "min_pts": 600},
)


def init_zopa_companion_routes(cloud_db: Any, resolve_user_id_fn: Callable[[Request], str]) -> None:
    """Bind shared CloudUserDB adapter and server-side user identity resolver."""
    global _cloud_db_ref, _resolve_user_id_fn
    _cloud_db_ref = cloud_db
    _resolve_user_id_fn = resolve_user_id_fn


def _get_cloud_db() -> Any:
    global _cloud_db_ref
    if _cloud_db_ref is not None:
        return _cloud_db_ref
    try:
        from backend.cloud_user_db import cloud_db as db_inst
    except ImportError:
        from cloud_user_db import cloud_db as db_inst
    _cloud_db_ref = db_inst
    return _cloud_db_ref


def _resolve_uid(request: Request) -> str:
    global _resolve_user_id_fn
    if _resolve_user_id_fn is not None:
        return str(_resolve_user_id_fn(request))
    srv = sys.modules.get("backend.server") or sys.modules.get("server")
    if srv is not None and hasattr(srv, "resolve_user_id"):
        return str(srv.resolve_user_id(request))
    try:
        from backend.server import resolve_user_id as srv_resolve
    except ImportError:
        from server import resolve_user_id as srv_resolve
    _resolve_user_id_fn = srv_resolve
    return str(srv_resolve(request))


async def _ensure_companion_table() -> Any:
    global _TABLE_READY_BACKEND
    db = _get_cloud_db()
    if not getattr(db, "_initialized", False):
        await db.init()
    if _TABLE_READY_BACKEND == db.backend:
        return db
    async with _TABLE_LOCK:
        if _TABLE_READY_BACKEND == db.backend:
            return db
        now_def = "CURRENT_TIMESTAMP::text" if db.backend == "postgres" else "(datetime('now'))"
        await db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS zopa_companion_profiles (
                user_id TEXT PRIMARY KEY,
                nickname TEXT NOT NULL DEFAULT 'Zopa',
                xp INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 1,
                friendship_pts INTEGER NOT NULL DEFAULT 0,
                current_mood TEXT NOT NULL DEFAULT 'idle',
                equipped_accessory TEXT NOT NULL DEFAULT 'aurora_scarf',
                room_theme TEXT NOT NULL DEFAULT 'aurora_lagoon',
                unlocked_accessories_json TEXT NOT NULL DEFAULT '["aurora_scarf","pearl_shell"]',
                unlocked_expressions_json TEXT NOT NULL DEFAULT '["idle","swimming","greeting","floating","blinking","looking_around","following_cursor","happy","curious"]',
                daily_activities_json TEXT NOT NULL DEFAULT '{{}}',
                settings_json TEXT NOT NULL DEFAULT '{{}}',
                updated_at TEXT NOT NULL DEFAULT {now_def}
            )
            """,
            (),
        )
        _TABLE_READY_BACKEND = db.backend
    return db


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _safe_json_loads(raw: Any, fallback: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return fallback
    try:
        parsed = json.loads(raw)
        if type(parsed) is type(fallback):
            return parsed
    except Exception:
        pass
    return fallback


def _compute_level(xp: int) -> int:
    return max(1, 1 + max(0, int(xp)) // 100)


def _compute_friendship_tier(pts: int) -> dict[str, Any]:
    val = max(0, int(pts))
    current = FRIENDSHIP_TIERS[0]
    next_tier: dict[str, Any] | None = FRIENDSHIP_TIERS[1]
    for idx, t in enumerate(FRIENDSHIP_TIERS):
        if val >= t["min_pts"]:
            current = t
            next_tier = FRIENDSHIP_TIERS[idx + 1] if idx + 1 < len(FRIENDSHIP_TIERS) else None
    return {
        "tier": current["tier"],
        "key": current["key"],
        "name_vi": current["name_vi"],
        "min_pts": current["min_pts"],
        "next_tier_name_vi": next_tier["name_vi"] if next_tier else None,
        "next_tier_min_pts": next_tier["min_pts"] if next_tier else None,
    }


def _normalize_daily_activities(raw_json: Any) -> dict[str, Any]:
    today = _today_iso()
    data = _safe_json_loads(raw_json, {})
    lifetime_raw = data.get("lifetime") if isinstance(data.get("lifetime"), dict) else {}
    today_raw = data.get("today") if (data.get("date") == today and isinstance(data.get("today"), dict)) else {}

    lifetime: dict[str, int] = {}
    today_counts: dict[str, int] = {}
    for ev in EVENT_REWARDS:
        lifetime[ev] = max(0, int(lifetime_raw.get(ev, 0) or 0))
        today_counts[ev] = max(0, int(today_raw.get(ev, 0) or 0))

    return {
        "date": today,
        "today": today_counts,
        "lifetime": lifetime,
    }


def _pick_bool(parsed: dict[str, Any], primary_key: str, alias_key: str, default: bool) -> bool:
    if primary_key in parsed and parsed[primary_key] is not None:
        return bool(parsed[primary_key])
    if alias_key in parsed and parsed[alias_key] is not None:
        return bool(parsed[alias_key])
    return default


def _normalize_settings(raw_json: Any) -> dict[str, Any]:
    parsed = _safe_json_loads(raw_json, {})
    intensity = str(parsed.get("intensity", DEFAULT_SETTINGS["intensity"])).strip().lower()
    if intensity not in ALLOWED_INTENSITIES:
        intensity = "normal"
    visible = _pick_bool(parsed, "visible", "enabled", True)
    reduced_motion = _pick_bool(parsed, "reducedMotion", "reduced_motion", False)
    sound_enabled = _pick_bool(parsed, "soundEnabled", "sound_enabled", True)
    bubbles_enabled = _pick_bool(parsed, "bubblesEnabled", "bubbles_enabled", True)
    suggestions_enabled = _pick_bool(parsed, "suggestionsEnabled", "suggestions_enabled", True)
    dragging_enabled = _pick_bool(parsed, "draggingEnabled", "dragging_enabled", True)
    return {
        "visible": visible,
        "enabled": visible,
        "reducedMotion": reduced_motion,
        "reduced_motion": reduced_motion,
        "soundEnabled": sound_enabled,
        "sound_enabled": sound_enabled,
        "bubblesEnabled": bubbles_enabled,
        "bubbles_enabled": bubbles_enabled,
        "suggestionsEnabled": suggestions_enabled,
        "suggestions_enabled": suggestions_enabled,
        "draggingEnabled": dragging_enabled,
        "dragging_enabled": dragging_enabled,
        "intensity": intensity,
    }


def _compute_unlocked_accessories(
    existing: list[str],
    xp: int,
    level: int,
    friendship_pts: int,
    lifetime: dict[str, int],
) -> list[str]:
    unlocked = set(STARTER_ACCESSORIES)
    for item in existing:
        if item in ALLOWED_ACCESSORY_IDS and item != "none":
            unlocked.add(item)

    total_events = sum(lifetime.values())
    if xp >= 30 or lifetime.get("story_read", 0) >= 1 or lifetime.get("lesson_complete", 0) >= 1:
        unlocked.add("reading_glasses")
    if xp >= 50 or lifetime.get("music_listen", 0) >= 1:
        unlocked.add("aurora_headphones")
    if level >= 2 or total_events >= 10:
        unlocked.add("explorer_hat")
    if lifetime.get("bubble_pop", 0) >= 5 or xp >= 120:
        unlocked.add("diving_goggles")
    if lifetime.get("answer_correct", 0) >= 10 or xp >= 200:
        unlocked.add("scholar_ribbon")
    if lifetime.get("game_win", 0) >= 2 or lifetime.get("ai_reply", 0) >= 3 or xp >= 300:
        unlocked.add("star_wand")
    if level >= 5 or xp >= 400 or friendship_pts >= 250:
        unlocked.add("pearl_crown")

    return [item["id"] for item in ALL_ACCESSORIES if item["id"] in unlocked]


def _compute_unlocked_expressions(
    existing: list[str],
    xp: int,
    level: int,
    lifetime: dict[str, int],
) -> list[str]:
    unlocked = set(STARTER_EXPRESSIONS)
    for item in existing:
        if item in ALL_EXPRESSIONS:
            unlocked.add(item)

    if lifetime.get("pet", 0) >= 1 or lifetime.get("bubble_pop", 0) >= 1 or xp >= 10:
        unlocked.update({"playing", "waking_up", "sleeping"})
    if lifetime.get("story_read", 0) >= 1 or lifetime.get("answer_correct", 0) >= 1 or xp >= 15:
        unlocked.update({"reading", "thinking"})
    if lifetime.get("ai_reply", 0) >= 1 or lifetime.get("answer_incorrect", 0) >= 1 or xp >= 20:
        unlocked.update({"speaking", "encouraging", "confused"})
    if lifetime.get("music_listen", 0) >= 1 or xp >= 30:
        unlocked.update({"listening", "dancing"})
    if lifetime.get("lesson_complete", 0) >= 1 or lifetime.get("game_win", 0) >= 1 or xp >= 60:
        unlocked.update({"excited", "celebrating", "discovering"})
    if level >= 2 or xp >= 100:
        unlocked.add("leveling_up")

    return [expr for expr in ALL_EXPRESSIONS if expr in unlocked]


def _sanitize_nickname(raw: str) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f<>]", "", raw or "").strip()
    return cleaned[:32] or "Zopa"


def _build_state_payload(row: dict[str, Any]) -> dict[str, Any]:
    xp = max(0, int(row.get("xp") or 0))
    level = _compute_level(xp)
    friendship_pts = max(0, int(row.get("friendship_pts") or 0))
    activities = _normalize_daily_activities(row.get("daily_activities_json"))
    settings = _normalize_settings(row.get("settings_json"))

    raw_acc = _safe_json_loads(row.get("unlocked_accessories_json"), list(STARTER_ACCESSORIES))
    unlocked_accessories = _compute_unlocked_accessories(
        [str(x) for x in raw_acc],
        xp,
        level,
        friendship_pts,
        activities["lifetime"],
    )

    raw_expr = _safe_json_loads(row.get("unlocked_expressions_json"), list(STARTER_EXPRESSIONS))
    unlocked_expressions = _compute_unlocked_expressions(
        [str(x) for x in raw_expr],
        xp,
        level,
        activities["lifetime"],
    )

    equipped = str(row.get("equipped_accessory") or "aurora_scarf").strip()
    if equipped != "none" and equipped not in unlocked_accessories:
        equipped = "aurora_scarf"

    room_theme = str(row.get("room_theme") or "aurora_lagoon").strip()
    if room_theme not in ALLOWED_ROOM_THEME_IDS:
        room_theme = "aurora_lagoon"

    mood = str(row.get("current_mood") or "idle").strip()
    if mood not in ALL_EXPRESSIONS:
        mood = "idle"

    daily_gentle_list = [
        {
            "id": item["id"],
            "label_vi": item["label_vi"],
            "count": activities["today"].get(item["id"], 0),
            "target": item["target"],
            "completed": activities["today"].get(item["id"], 0) >= item["target"],
            "lifetime_count": activities["lifetime"].get(item["id"], 0),
        }
        for item in DAILY_ACTIVITY_TARGETS
    ]

    accessories_catalog = [
        {
            **item,
            "unlocked": item["id"] in unlocked_accessories,
            "equipped": equipped == item["id"],
        }
        for item in ALL_ACCESSORIES
    ]

    return {
        "user_id": str(row["user_id"]),
        "nickname": _sanitize_nickname(str(row.get("nickname") or "Zopa")),
        "xp": xp,
        "level": level,
        "xp_in_level": xp % 100,
        "xp_for_next_level": 100,
        "friendship_pts": friendship_pts,
        "friendship_tier": _compute_friendship_tier(friendship_pts),
        "current_mood": mood,
        "equipped_accessory": equipped,
        "room_theme": room_theme,
        "room_themes": list(ALLOWED_ROOM_THEMES),
        "unlocked_accessories": unlocked_accessories,
        "accessories_catalog": accessories_catalog,
        "unlocked_expressions": unlocked_expressions,
        "all_expressions": list(ALL_EXPRESSIONS),
        "daily_activities": daily_gentle_list,
        "lifetime_counts": activities["lifetime"],
        "activity_date": activities["date"],
        "settings": settings,
        "updated_at": str(row.get("updated_at") or _now_iso()),
    }


async def _ensure_profile_row(db: Any, uid: str) -> dict[str, Any]:
    row = await db.query_one("SELECT * FROM zopa_companion_profiles WHERE user_id = ?", (uid,))
    if row is not None:
        return row
    now_s = _now_iso()
    activities_json = json.dumps(
        {
            "date": _today_iso(),
            "today": {ev: 0 for ev in EVENT_REWARDS},
            "lifetime": {ev: 0 for ev in EVENT_REWARDS},
        },
        ensure_ascii=False,
    )
    settings_json = json.dumps(DEFAULT_SETTINGS, ensure_ascii=False)
    unlocked_acc_json = json.dumps(list(STARTER_ACCESSORIES), ensure_ascii=False)
    unlocked_expr_json = json.dumps(list(STARTER_EXPRESSIONS), ensure_ascii=False)
    await db.execute(
        """
        INSERT INTO zopa_companion_profiles (
            user_id, nickname, xp, level, friendship_pts, current_mood,
            equipped_accessory, room_theme, unlocked_accessories_json,
            unlocked_expressions_json, daily_activities_json, settings_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO NOTHING
        """,
        (
            uid,
            "Zopa",
            0,
            1,
            0,
            "idle",
            "aurora_scarf",
            "aurora_lagoon",
            unlocked_acc_json,
            unlocked_expr_json,
            activities_json,
            settings_json,
            now_s,
        ),
    )
    created = await db.query_one("SELECT * FROM zopa_companion_profiles WHERE user_id = ?", (uid,))
    if created is not None:
        return created
    return {
        "user_id": uid,
        "nickname": "Zopa",
        "xp": 0,
        "level": 1,
        "friendship_pts": 0,
        "current_mood": "idle",
        "equipped_accessory": "aurora_scarf",
        "room_theme": "aurora_lagoon",
        "unlocked_accessories_json": unlocked_acc_json,
        "unlocked_expressions_json": unlocked_expr_json,
        "daily_activities_json": activities_json,
        "settings_json": settings_json,
        "updated_at": now_s,
    }


class CompanionEventPayload(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=40)
    score_delta: int = Field(0, ge=0, le=50)
    meta: dict[str, Any] = Field(default_factory=dict)


class CompanionSettingsInput(BaseModel):
    visible: bool | None = None
    enabled: bool | None = None
    reducedMotion: bool | None = None
    reduced_motion: bool | None = None
    soundEnabled: bool | None = None
    sound_enabled: bool | None = None
    bubblesEnabled: bool | None = None
    bubbles_enabled: bool | None = None
    suggestionsEnabled: bool | None = None
    suggestions_enabled: bool | None = None
    draggingEnabled: bool | None = None
    dragging_enabled: bool | None = None
    intensity: str | None = Field(None, max_length=20)


class CompanionCustomizePayload(BaseModel):
    nickname: str | None = Field(None, max_length=40)
    equipped_accessory: str | None = Field(None, max_length=40)
    room_theme: str | None = Field(None, max_length=40)
    current_mood: str | None = Field(None, max_length=40)
    settings: CompanionSettingsInput | None = None


@router.get("/api/companion/state")
async def get_companion_state(request: Request) -> dict[str, Any]:
    uid = _resolve_uid(request)
    db = await _ensure_companion_table()
    row = await _ensure_profile_row(db, uid)
    state = _build_state_payload(row)
    return {"ok": True, **state}


@router.post("/api/companion/event")
async def record_companion_event(
    payload: CompanionEventPayload,
    request: Request,
) -> dict[str, Any]:
    event_type = payload.event_type.strip().lower()
    if event_type not in EVENT_REWARDS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported companion event_type '{event_type}'.",
        )

    uid = _resolve_uid(request)
    db = await _ensure_companion_table()
    row = await _ensure_profile_row(db, uid)

    old_xp = max(0, int(row.get("xp") or 0))
    old_level = _compute_level(old_xp)
    old_friendship = max(0, int(row.get("friendship_pts") or 0))

    activities = _normalize_daily_activities(row.get("daily_activities_json"))
    prev_acc = _compute_unlocked_accessories(
        [str(x) for x in _safe_json_loads(row.get("unlocked_accessories_json"), [])],
        old_xp,
        old_level,
        old_friendship,
        activities["lifetime"],
    )
    prev_expr = _compute_unlocked_expressions(
        [str(x) for x in _safe_json_loads(row.get("unlocked_expressions_json"), [])],
        old_xp,
        old_level,
        activities["lifetime"],
    )

    base_xp, friend_gain, mood = EVENT_REWARDS[event_type]
    # Only learning-completion events accept bounded score_delta bonuses
    bonus_xp = 0
    if event_type in ("answer_correct", "lesson_complete", "game_win"):
        bonus_xp = min(25, max(0, int(payload.score_delta or 0)))

    new_xp = old_xp + base_xp + bonus_xp
    new_level = _compute_level(new_xp)
    new_friendship = old_friendship + friend_gain
    leveled_up = new_level > old_level

    activities["today"][event_type] = activities["today"].get(event_type, 0) + 1
    activities["lifetime"][event_type] = activities["lifetime"].get(event_type, 0) + 1

    new_acc = _compute_unlocked_accessories(
        prev_acc, new_xp, new_level, new_friendship, activities["lifetime"]
    )
    new_expr = _compute_unlocked_expressions(
        prev_expr, new_xp, new_level, activities["lifetime"]
    )

    final_mood = "leveling_up" if leveled_up else mood
    now_s = _now_iso()
    activities_json = json.dumps(activities, ensure_ascii=False)
    unlocked_acc_json = json.dumps(new_acc, ensure_ascii=False)
    unlocked_expr_json = json.dumps(new_expr, ensure_ascii=False)

    await db.execute(
        """
        UPDATE zopa_companion_profiles
        SET xp = ?,
            level = ?,
            friendship_pts = ?,
            current_mood = ?,
            unlocked_accessories_json = ?,
            unlocked_expressions_json = ?,
            daily_activities_json = ?,
            updated_at = ?
        WHERE user_id = ?
        """,
        (
            new_xp,
            new_level,
            new_friendship,
            final_mood,
            unlocked_acc_json,
            unlocked_expr_json,
            activities_json,
            now_s,
            uid,
        ),
    )

    updated = await db.query_one("SELECT * FROM zopa_companion_profiles WHERE user_id = ?", (uid,))
    state = _build_state_payload(updated or {**row, "xp": new_xp, "level": new_level, "friendship_pts": new_friendship, "current_mood": final_mood, "unlocked_accessories_json": unlocked_acc_json, "unlocked_expressions_json": unlocked_expr_json, "daily_activities_json": activities_json, "updated_at": now_s})

    return {
        "ok": True,
        "event_type": event_type,
        "xp_gained": base_xp + bonus_xp,
        "friendship_gained": friend_gain,
        "leveled_up": leveled_up,
        "newly_unlocked_accessories": [a for a in new_acc if a not in prev_acc],
        "newly_unlocked_expressions": [e for e in new_expr if e not in prev_expr],
        **state,
    }


@router.put("/api/companion/customize")
async def customize_companion(
    payload: CompanionCustomizePayload,
    request: Request,
) -> dict[str, Any]:
    uid = _resolve_uid(request)
    db = await _ensure_companion_table()
    row = await _ensure_profile_row(db, uid)
    current_state = _build_state_payload(row)

    next_nickname = (
        _sanitize_nickname(payload.nickname)
        if payload.nickname is not None
        else current_state["nickname"]
    )

    next_accessory = current_state["equipped_accessory"]
    if payload.equipped_accessory is not None:
        req_acc = payload.equipped_accessory.strip().lower() or "none"
        if req_acc not in ALLOWED_ACCESSORY_IDS:
            raise HTTPException(status_code=400, detail=f"Unknown accessory '{req_acc}'.")
        if req_acc != "none" and req_acc not in current_state["unlocked_accessories"]:
            raise HTTPException(
                status_code=403,
                detail=f"Accessory '{req_acc}' is not unlocked yet.",
            )
        next_accessory = req_acc

    next_room_theme = current_state["room_theme"]
    if payload.room_theme is not None:
        req_theme = payload.room_theme.strip().lower()
        if req_theme not in ALLOWED_ROOM_THEME_IDS:
            raise HTTPException(status_code=400, detail=f"Invalid room_theme '{req_theme}'.")
        next_room_theme = req_theme

    next_mood = current_state["current_mood"]
    if payload.current_mood is not None:
        req_mood = payload.current_mood.strip().lower()
        if req_mood not in ALL_EXPRESSIONS:
            raise HTTPException(status_code=400, detail=f"Invalid mood '{req_mood}'.")
        next_mood = req_mood

    next_settings = dict(current_state["settings"])
    if payload.settings is not None:
        s_in = payload.settings
        if s_in.visible is not None or s_in.enabled is not None:
            val = bool(s_in.visible if s_in.visible is not None else s_in.enabled)
            next_settings["visible"] = val
            next_settings["enabled"] = val
        if s_in.reducedMotion is not None or s_in.reduced_motion is not None:
            val = bool(s_in.reducedMotion if s_in.reducedMotion is not None else s_in.reduced_motion)
            next_settings["reducedMotion"] = val
            next_settings["reduced_motion"] = val
        if s_in.soundEnabled is not None or s_in.sound_enabled is not None:
            val = bool(s_in.soundEnabled if s_in.soundEnabled is not None else s_in.sound_enabled)
            next_settings["soundEnabled"] = val
            next_settings["sound_enabled"] = val
        if s_in.bubblesEnabled is not None or s_in.bubbles_enabled is not None:
            val = bool(s_in.bubblesEnabled if s_in.bubblesEnabled is not None else s_in.bubbles_enabled)
            next_settings["bubblesEnabled"] = val
            next_settings["bubbles_enabled"] = val
        if s_in.suggestionsEnabled is not None or s_in.suggestions_enabled is not None:
            val = bool(
                s_in.suggestionsEnabled
                if s_in.suggestionsEnabled is not None
                else s_in.suggestions_enabled
            )
            next_settings["suggestionsEnabled"] = val
            next_settings["suggestions_enabled"] = val
        if s_in.draggingEnabled is not None or s_in.dragging_enabled is not None:
            val = bool(
                s_in.draggingEnabled
                if s_in.draggingEnabled is not None
                else s_in.dragging_enabled
            )
            next_settings["draggingEnabled"] = val
            next_settings["dragging_enabled"] = val
        if s_in.intensity is not None:
            req_intensity = s_in.intensity.strip().lower()
            if req_intensity not in ALLOWED_INTENSITIES:
                raise HTTPException(
                    status_code=400,
                    detail="Intensity must be 'gentle', 'normal', 'playful', 'standard', or 'lively'.",
                )
            next_settings["intensity"] = req_intensity

    now_s = _now_iso()
    await db.execute(
        """
        UPDATE zopa_companion_profiles
        SET nickname = ?,
            equipped_accessory = ?,
            room_theme = ?,
            current_mood = ?,
            settings_json = ?,
            updated_at = ?
        WHERE user_id = ?
        """,
        (
            next_nickname,
            next_accessory,
            next_room_theme,
            next_mood,
            json.dumps(next_settings, ensure_ascii=False),
            now_s,
            uid,
        ),
    )

    updated = await db.query_one("SELECT * FROM zopa_companion_profiles WHERE user_id = ?", (uid,))
    state = _build_state_payload(updated or row)
    return {"ok": True, **state}
