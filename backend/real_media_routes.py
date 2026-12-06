"""Zopalish ULTRA — Verified Real Wildlife & Environmental Media API Router.

Exports `router = APIRouter(tags=["real-media"])` providing:
  - `GET /api/media/real-library` (supports pagination & multi-axis filters)
  - `GET /api/media/dolphin-sounds`
  - `GET /api/media/coverage-summary`

Reads verified provenance metadata from `backend/real_media_catalog.json`
and checks that each referenced local asset exists before serving.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = Path(__file__).resolve().parent / "real_media_catalog.json"
WEB_PORTAL_DIR = PROJECT_ROOT / "web_portal"
FRONTEND_PUBLIC_DIR = PROJECT_ROOT / "frontend_next" / "public"

VALID_CATEGORIES = {"all", "animals", "environment", "dolphin"}

router = APIRouter(tags=["real-media"])


def _asset_exists(asset_url: str) -> bool:
    rel = str(asset_url or "").lstrip("/")
    if not rel:
        return False
    return (WEB_PORTAL_DIR / rel).is_file() or (FRONTEND_PUBLIC_DIR / rel).is_file()


def _load_verified_catalog() -> dict[str, Any]:
    if not CATALOG_PATH.is_file():
        return {
            "version": "2.0.0",
            "generated_at": "",
            "source": "Wikimedia Commons MediaWiki API + YouTube oEmbed",
            "total_items": 0,
            "categories": {"dolphin": 0, "animals": 0, "environment": 0},
            "license_distribution": {},
            "items": [],
        }

    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items = raw.get("items") or []
    verified_items: list[dict[str, Any]] = []
    quarantined_ids: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("validation_status") != "verified_magic_bytes_and_license":
            continue
        if not _asset_exists(item.get("image_url", "")):
            continue
        raw_audio_status = str(item.get("audio_verification_status") or "").strip()
        if raw_audio_status == "quarantined_semantic_mismatch":
            quarantined_ids.append(str(item.get("content_id") or ""))
        audio_url = str(item.get("audio_url") or "").strip()
        if raw_audio_status == "quarantined_semantic_mismatch" or (audio_url and not _asset_exists(audio_url)):
            audio_url = ""
        # Normalize boolean flags cleanly for downstream consumers
        has_audio = bool(audio_url)
        has_video = bool(item.get("has_video") and item.get("video_url"))
        normalized = dict(item)
        normalized.setdefault("subcategory", "general")
        normalized.setdefault("age_group", "kids")
        normalized.setdefault("cefr", "A2")
        normalized["audio_url"] = audio_url
        normalized["has_audio"] = has_audio
        normalized["has_vocalization"] = bool(item.get("has_vocalization", has_audio)) if has_audio else False
        normalized["has_video"] = has_video
        normalized["audibly_reviewed"] = bool(item.get("audibly_reviewed", False))
        normalized["audio_verification_status"] = (
            raw_audio_status
            or ("verified_category_match" if has_audio else "unavailable_unverified")
        )
        normalized["media_type"] = (
            "photo+audio+video" if (has_audio and has_video)
            else ("photo+audio" if has_audio else ("photo+video" if has_video else "photo"))
        )
        verified_items.append(normalized)

    return {
        "version": raw.get("version", "2.1.0"),
        "generated_at": raw.get("generated_at", ""),
        "source": raw.get("source", "Wikimedia Commons MediaWiki API + YouTube oEmbed"),
        "total_items": len(verified_items),
        "categories": {
            "dolphin": sum(1 for i in verified_items if i.get("category") == "dolphin"),
            "animals": sum(1 for i in verified_items if i.get("category") == "animals"),
            "environment": sum(1 for i in verified_items if i.get("category") == "environment"),
        },
        "quarantined_ids": quarantined_ids,
        "license_distribution": raw.get("license_distribution") or {},
        "items": verified_items,
    }


def _matches_filters(
    item: dict[str, Any],
    *,
    category: str,
    subcategory: str | None,
    age_group: str | None,
    cefr: str | None,
    media_type: str | None,
    search: str | None,
    has_audio: bool | None,
    has_video: bool | None,
) -> bool:
    if category != "all" and item.get("category") != category:
        return False

    if subcategory:
        sub_target = subcategory.strip().lower()
        if str(item.get("subcategory") or "").strip().lower() != sub_target:
            return False

    if age_group and age_group.strip().lower() != "all":
        ag_target = age_group.strip().lower()
        item_ag = str(item.get("age_group") or "").strip().lower()
        item_ags = [str(x).strip().lower() for x in (item.get("age_groups") or [])]
        if item_ag != ag_target and ag_target not in item_ags:
            return False

    if cefr:
        cefr_targets = {c.strip().upper() for c in cefr.split(",") if c.strip()}
        if cefr_targets and str(item.get("cefr") or "").strip().upper() not in cefr_targets:
            return False

    if media_type:
        mt = media_type.strip().lower().replace(" ", "+")
        item_mt = str(item.get("media_type") or "").strip().lower()
        if mt == "photo":
            if not item.get("image_url"):
                return False
        elif mt == "audio":
            if not item.get("has_audio"):
                return False
        elif mt == "video":
            if not item.get("has_video"):
                return False
        elif mt == "photo+audio":
            if not (item.get("image_url") and item.get("has_audio")):
                return False
        elif mt == "photo+video":
            if not (item.get("image_url") and item.get("has_video")):
                return False
        elif mt == "photo+audio+video":
            if not (item.get("image_url") and item.get("has_audio") and item.get("has_video")):
                return False
        elif mt == "photo_only":
            if item.get("has_audio") or item.get("has_video"):
                return False
        elif mt != "all" and item_mt != mt:
            return False

    if has_audio is not None and bool(item.get("has_audio")) != has_audio:
        return False

    if has_video is not None and bool(item.get("has_video")) != has_video:
        return False

    if search:
        q = search.strip().lower()
        haystack = " ".join(
            str(item.get(k) or "")
            for k in ("content_id", "english", "vietnamese", "scientific_name", "subcategory", "description_vi")
        ).lower()
        if q not in haystack:
            return False

    return True


@router.get("/api/media/real-library")
async def get_real_media_library(
    category: str = Query("all", description="Filter by all | animals | environment | dolphin"),
    subcategory: str | None = Query(None, description="Filter by animal/environment subcategory"),
    age_group: str | None = Query(None, description="Filter by kids | teens | adults | all"),
    cefr: str | None = Query(None, description="Filter by CEFR level (e.g. A1, A2, B1, B2, C1)"),
    media_type: str | None = Query(None, description="Filter by photo | photo+audio | photo+video | photo+audio+video"),
    search: str | None = Query(None, description="Case-insensitive search across English/Vietnamese/scientific names"),
    has_audio: bool | None = Query(None, description="Filter by verified real audio availability"),
    has_video: bool | None = Query(None, description="Filter by verified YouTube oEmbed video availability"),
    page: int = Query(1, ge=1, description="1-based page number"),
    limit: int = Query(100, ge=1, le=500, description="Items per page (1-500)"),
) -> dict[str, Any]:
    """Return verified real photographs, authentic wildlife/environment audio, and validated videos."""
    cat = (category or "all").strip().lower()
    if cat not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category '{category}'. Allowed: all, animals, environment, dolphin.",
        )

    catalog = _load_verified_catalog()
    filtered = [
        item
        for item in catalog["items"]
        if _matches_filters(
            item,
            category=cat,
            subcategory=subcategory,
            age_group=age_group,
            cefr=cefr,
            media_type=media_type,
            search=search,
            has_audio=has_audio,
            has_video=has_video,
        )
    ]

    total = len(filtered)
    total_pages = max(1, math.ceil(total / limit)) if total else 1
    offset = (page - 1) * limit
    paged_items = filtered[offset : offset + limit]

    return {
        "status": "ok",
        "category": cat,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
        "counts": catalog["categories"],
        "source": catalog["source"],
        "generated_at": catalog.get("generated_at", ""),
        "license_distribution": catalog["license_distribution"],
        "items": paged_items,
    }


@router.get("/api/media/dolphin-sounds")
async def get_verified_dolphin_sounds() -> dict[str, Any]:
    """Return strictly verified authentic dolphin vocalizations and ocean ambience with attribution."""
    catalog = _load_verified_catalog()
    dolphin_items = [
        item
        for item in catalog["items"]
        if item.get("category") == "dolphin"
        and item.get("validation_status") == "verified_magic_bytes_and_license"
    ]
    return {
        "status": "ok",
        "total": len(dolphin_items),
        "source": catalog["source"],
        "note_vi": "Âm thanh cá heo và đại dương thật (CC0 / Public domain / CC BY), không dùng TTS hay sóng sin tổng hợp.",
        "items": dolphin_items,
    }


@router.get("/api/media/coverage-summary")
async def get_media_coverage_summary() -> dict[str, Any]:
    """Return granular coverage statistics across animals, dolphin acoustics, environment, and video."""
    catalog = _load_verified_catalog()
    items = catalog["items"]

    animals = [i for i in items if i.get("category") == "animals"]
    dolphins = [i for i in items if i.get("category") == "dolphin"]
    envs = [i for i in items if i.get("category") == "environment"]

    animal_subcats: dict[str, int] = {}
    for a in animals:
        sub = str(a.get("subcategory") or "unknown")
        animal_subcats[sub] = animal_subcats.get(sub, 0) + 1

    env_subcats: dict[str, int] = {}
    for e in envs:
        sub = str(e.get("subcategory") or "unknown")
        env_subcats[sub] = env_subcats.get(sub, 0) + 1

    cefr_dist: dict[str, int] = {}
    age_dist: dict[str, int] = {}
    for it in items:
        c = str(it.get("cefr") or "A2")
        cefr_dist[c] = cefr_dist.get(c, 0) + 1
        ag = str(it.get("age_group") or "kids")
        age_dist[ag] = age_dist.get(ag, 0) + 1

    quarantined_ids = list(catalog.get("quarantined_ids") or [])
    verified_photos = sum(1 for i in items if i.get("image_url"))
    verified_category_audios = sum(
        1 for i in items
        if i.get("has_audio") and i.get("audio_verification_status") == "verified_category_match"
    )
    playable_videos = sum(1 for i in items if i.get("has_video"))
    audibly_reviewed_count = sum(1 for i in items if i.get("audibly_reviewed"))

    return {
        "status": "ok",
        "version": catalog.get("version", "2.1.0"),
        "generated_at": catalog.get("generated_at", ""),
        "source": catalog["source"],
        "total_items": len(items),
        "imported_items": len(items),
        "verified_photos": verified_photos,
        "verified_category_audios": verified_category_audios,
        "quarantined_audios": len(quarantined_ids),
        "playable_videos": playable_videos,
        "audibly_reviewed_count": audibly_reviewed_count,
        "quarantined_ids": quarantined_ids,
        "categories": catalog["categories"],
        "animal_subcategories": animal_subcats,
        "environment_subcategories": env_subcats,
        "media_coverage": {
            "imported_items": len(items),
            "verified_photos": verified_photos,
            "verified_category_audios": verified_category_audios,
            "quarantined_audios": len(quarantined_ids),
            "playable_videos": playable_videos,
            "audibly_reviewed_count": audibly_reviewed_count,
            "total_animals": len(animals),
            "animal_photos": len(animals),
            "animal_audios": sum(1 for a in animals if a.get("has_audio")),
            "animal_silent_photo_only": sum(1 for a in animals if not a.get("has_audio")),
            "animal_videos": sum(1 for a in animals if a.get("has_video")),
            "dolphin_items": len(dolphins),
            "dolphin_audios": sum(1 for d in dolphins if d.get("has_audio")),
            "dolphin_videos": sum(1 for d in dolphins if d.get("has_video")),
            "environment_items": len(envs),
            "environment_audios": sum(1 for e in envs if e.get("has_audio")),
            "total_verified_audios": sum(1 for i in items if i.get("has_audio")),
            "total_verified_videos": playable_videos,
        },
        "cefr_distribution": cefr_dist,
        "age_group_distribution": age_dist,
        "license_distribution": catalog["license_distribution"],
    }


_NO_VOCALIZATION_KEYWORDS: tuple[str, ...] = (
    "do not produce",
    "do not vocalize",
    "do not emit",
    "silent",
    "non-vocal",
    "lack vocal organs",
    "lack swim bladders",
    "no vocal",
    "no airborne vocalization",
    "produce no sound",
    "produce no vocalizations",
    "lack standard vocalizations",
    "near-inaudible",
)


def _classify_animal_sound_entry(item: dict[str, Any]) -> dict[str, Any]:
    raw_status = str(item.get("audio_verification_status") or "").strip()
    reason = str(item.get("missing_media_reason") or item.get("quarantine_reason") or "").strip()
    low_reason = reason.lower()
    has_ready_audio = bool(item.get("has_audio") and item.get("audio_url") and raw_status == "verified_category_match")

    if has_ready_audio:
        audit_status = "ready"
        sound_type = str(item.get("sound_type") or "").strip() or (
            "whistle_echolocation" if item.get("category") == "dolphin" else "species_vocalization"
        )
    elif item.get("no_known_vocalization") or (
        raw_status == "unavailable_unverified" and any(kw in low_reason for kw in _NO_VOCALIZATION_KEYWORDS)
    ):
        audit_status = "no_known_vocalization"
        sound_type = "no_known_vocalization"
    else:
        audit_status = "pending"
        sound_type = str(item.get("sound_type") or "").strip() or "pending_verified_recording"

    return {
        "content_id": str(item.get("content_id") or ""),
        "species": str(item.get("english") or ""),
        "vietnamese": str(item.get("vietnamese") or ""),
        "scientific_name": str(item.get("scientific_name") or ""),
        "category": str(item.get("category") or ""),
        "subcategory": str(item.get("subcategory") or ""),
        "sound_type": sound_type,
        "status": audit_status,
        "audio_verification_status": raw_status,
        "license": str(item.get("audio_license") or item.get("license") or ""),
        "image_license": str(item.get("image_license") or item.get("license") or ""),
        "has_audio": has_ready_audio,
        "audio_url": str(item.get("audio_url") or "") if has_ready_audio else "",
        "audio_duration_sec": item.get("audio_duration_sec"),
        "reason": reason,
        "tts_fallback_allowed": False,
    }


@router.get("/api/media/animal-sounds/audit")
@router.get("/api/v24/animal-sounds/audit")
async def get_animal_sounds_audit(
    status_filter: str = Query("all", description="all | ready | pending | no_known_vocalization"),
    include_environment: bool = Query(False),
) -> dict[str, Any]:
    """
    Full animal sounds catalog audit (species, sound_type, license, ready vs pending vs
    no_known_vocalization). Never fakes TTS or synthetic tones as animal calls.
    """
    catalog = _load_verified_catalog()
    target_cats = {"animals", "dolphin"} | ({"environment"} if include_environment else set())
    entries = [
        _classify_animal_sound_entry(it)
        for it in catalog["items"]
        if it.get("category") in target_cats
    ]
    ready_count = sum(1 for e in entries if e["status"] == "ready")
    pending_count = sum(1 for e in entries if e["status"] == "pending")
    silent_count = sum(1 for e in entries if e["status"] == "no_known_vocalization")
    quarantined_count = sum(1 for e in entries if e["audio_verification_status"] == "quarantined_semantic_mismatch")

    sf = (status_filter or "all").strip().lower()
    if sf in ("ready", "pending", "no_known_vocalization"):
        filtered = [e for e in entries if e["status"] == sf]
    elif sf == "all":
        filtered = entries
    else:
        raise HTTPException(status_code=400, detail="Invalid status_filter. Use all, ready, pending, or no_known_vocalization.")

    return {
        "status": "ok",
        "tts_fallback_allowed": False,
        "total_species": len(entries),
        "ready_count": ready_count,
        "pending_count": pending_count,
        "no_known_vocalization_count": silent_count,
        "quarantined_count": quarantined_count,
        "filtered_count": len(filtered),
        "items": filtered,
    }
