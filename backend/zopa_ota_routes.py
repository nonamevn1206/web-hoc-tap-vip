"""
ZopaUpdate (V25.2) Self-Hosted Automatic OTA & Delta Bundle Manifest Router.

- Never embeds private signing keys in APK/frontend; signs canonical bundle manifests
  server-side with HMAC-SHA256.
- Computes deterministic per-file SHA-256 inventory across frontend_next/dist/ so
  incremental updates only fetch changed CSS/JS/HTML assets without re-downloading
  games, audio, video, or exam assets.
- Enforces native minimum version compatibility & anti-rollback metadata.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "frontend_next" / "dist"
PUBLIC_DIR = PROJECT_ROOT / "frontend_next" / "public"
TRUSTED_ORIGIN = os.environ.get("ZOPA_OTA_ORIGIN", "https://zopalish.id.vn").rstrip("/")
MIN_NATIVE_VERSION_CODE = 5
RECOMMENDED_NATIVE_VERSION_CODE = 8
NATIVE_APK_RELEASE_URL = (
    "https://github.com/nonamevn1206/web-hoc-tap-vip/releases/download/"
    "android-v2.5.1-v25.8/Zopalish-Android-v2.5.1-debug.apk"
)

router = APIRouter(prefix="/api/v25/ota", tags=["zopa-ota-v25"])

_MANIFEST_LOCK = threading.Lock()
_CACHED_MANIFEST: dict[str, Any] | None = None
_CACHED_AT = 0.0
_TELEMETRY_LOG: list[dict[str, Any]] = []


def _ota_signing_key() -> bytes:
    raw = os.environ.get("ZOPA_OTA_SIGNING_KEY") or os.environ.get("OMNI_JWT_SECRET") or "zopa_ota_v25_server_key_seed"
    return hashlib.sha256(f"zopaupdate:{raw}".encode("utf-8")).digest()


def _release_meta() -> tuple[str, str]:
    try:
        from backend.server import ZOPALISH_BUILD_ID, ZOPALISH_RELEASE_TAG  # type: ignore

        return str(ZOPALISH_RELEASE_TAG), str(ZOPALISH_BUILD_ID)
    except Exception:
        return (
            os.environ.get("ZOPALISH_RELEASE_TAG", "ZOPALISH-V25.8.1-20261207"),
            os.environ.get("ZOPALISH_BUILD_ID", "ZOPALISH-V25.8.1-20261207-local-first-liquid-glass"),
        )


def _scan_core_bundle_files() -> list[dict[str, Any]]:
    base = DIST_DIR if (DIST_DIR / "index.html").is_file() else PUBLIC_DIR
    entries: list[dict[str, Any]] = []
    if not base.exists():
        return entries

    candidates: list[Path] = []
    for fixed in ("index.html", "manifest.json", "sw.js"):
        fp = base / fixed
        if fp.is_file():
            candidates.append(fp)

    app_assets = base / "app-assets"
    if app_assets.is_dir():
        for fp in sorted(app_assets.rglob("*")):
            if fp.is_file() and fp.suffix.lower() in {".js", ".css"}:
                candidates.append(fp)

    brand_dir = base / "assets" / "brand"
    if brand_dir.is_dir():
        for fp in sorted(brand_dir.iterdir()):
            if fp.is_file() and fp.suffix.lower() in {".png", ".ico", ".jpg", ".webp", ".svg"}:
                candidates.append(fp)

    zola_dir = base / "assets" / "zola"
    if zola_dir.is_dir():
        for fp in sorted(zola_dir.iterdir()):
            if fp.is_file() and fp.name.startswith("zola_master_") and fp.suffix.lower() in {".webp", ".png"}:
                candidates.append(fp)
        duo_dir = zola_dir / "duo"
        if duo_dir.is_dir():
            for fp in sorted(duo_dir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in {".webp", ".png"}:
                    candidates.append(fp)
        rig_dir = zola_dir / "rig"
        if rig_dir.is_dir():
            for fp in sorted(rig_dir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in {".webp", ".png"}:
                    candidates.append(fp)

    for fp in candidates:
        raw = fp.read_bytes()
        rel = "/" + fp.relative_to(base).as_posix()
        entries.append(
            {
                "path": rel,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "immutable": rel.startswith("/app-assets/"),
            }
        )
    return entries


def _canonical_sign_payload(manifest_core: dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "bundle_version": manifest_core["bundle_version"],
            "build_id": manifest_core["build_id"],
            "channel": manifest_core["channel"],
            "min_native_version_code": manifest_core["min_native_version_code"],
            "sha256_tree": manifest_core["sha256_tree"],
            "trusted_origin": manifest_core["trusted_origin"],
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hmac.new(_ota_signing_key(), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def _compute_latest_bundle_mtime() -> float:
    base = DIST_DIR if (DIST_DIR / "index.html").is_file() else PUBLIC_DIR
    if not base.exists():
        return 0.0
    mtimes = [fp.stat().st_mtime for fp in (base / "index.html",) if fp.is_file()]
    app_assets = base / "app-assets"
    if app_assets.is_dir():
        for fp in app_assets.rglob("*"):
            if fp.is_file() and fp.suffix.lower() in {".js", ".css"}:
                mtimes.append(fp.stat().st_mtime)
    return max(mtimes, default=0.0)


def build_ota_manifest(
    channel: str = "production",
    native_version_code: int = 6,
    force_refresh: bool = False,
) -> dict[str, Any]:
    global _CACHED_MANIFEST, _CACHED_AT
    _release_tag, build_id = _release_meta()
    now = time.monotonic()

    with _MANIFEST_LOCK:
        if not force_refresh and _CACHED_MANIFEST is not None and (now - _CACHED_AT) < 30.0:
            base_manifest = _CACHED_MANIFEST
        else:
            files = _scan_core_bundle_files()
            tree_digest = hashlib.sha256(
                "\n".join(f"{f['path']}:{f['sha256']}" for f in files).encode("utf-8")
            ).hexdigest()
            latest_mtime = _compute_latest_bundle_mtime()
            bundle_version = f"ZOPALISH-V27.0-{tree_digest[:10]}"
            bundle_seq = max(270000, int(latest_mtime) // 10)
            total_bytes = sum(int(f["bytes"]) for f in files)
            core = {
                "schema": "zopaupdate-manifest-v25.2",
                "bundle_version": bundle_version,
                "build_id": build_id,
                "bundle_seq": bundle_seq,
                "channel": channel,
                "published_at_utc": datetime.now(timezone.utc).isoformat(),
                "trusted_origin": TRUSTED_ORIGIN,
                "min_native_version_code": MIN_NATIVE_VERSION_CODE,
                "recommended_native_version_code": RECOMMENDED_NATIVE_VERSION_CODE,
                "native_apk_release_url": NATIVE_APK_RELEASE_URL,
                "sha256_tree": tree_digest,
                "total_core_bytes": total_bytes,
                "file_count": len(files),
                "files": files,
                "key_id": "zopa-ota-hmac-v1",
            }
            core["signature"] = _canonical_sign_payload(core)
            _CACHED_MANIFEST = core
            _CACHED_AT = now
            base_manifest = core

    result = dict(base_manifest)
    result["channel"] = channel
    result["signature"] = _canonical_sign_payload(result)
    result["native_update_required"] = int(native_version_code) < MIN_NATIVE_VERSION_CODE
    result["native_update_recommended"] = int(native_version_code) < RECOMMENDED_NATIVE_VERSION_CODE
    result["liquid_glass_version"] = "25.1-final"
    result["rollback_supported"] = True
    return result


class VerifyManifestRequest(BaseModel):
    manifest: dict[str, Any]


class TelemetryEventRequest(BaseModel):
    event: str
    bundle_version: str = ""
    native_version_code: int = 6
    detail: str = ""


@router.get("/manifest")
def get_ota_manifest(
    response: Response,
    channel: str = Query(default="production", pattern="^(production|staging|canary)$"),
    native_version_code: int = Query(default=6, ge=1, le=9999),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "public, max-age=120, s-maxage=300, stale-while-revalidate=600"
    return build_ota_manifest(channel=channel, native_version_code=native_version_code)


@router.get("/bundle-info")
def get_ota_bundle_delta(
    from_version: str = Query(default=""),
    channel: str = Query(default="production", pattern="^(production|staging|canary)$"),
    known_hashes_json: str = Query(default="{}"),
) -> dict[str, Any]:
    manifest = build_ota_manifest(channel=channel)
    try:
        known_hashes = json.loads(known_hashes_json) if known_hashes_json else {}
        if not isinstance(known_hashes, dict):
            known_hashes = {}
    except Exception:
        known_hashes = {}

    delta_files: list[dict[str, Any]] = []
    reused_count = 0
    for f in manifest["files"]:
        if known_hashes.get(f["path"]) == f["sha256"]:
            reused_count += 1
        else:
            delta_files.append(f)

    return {
        "schema": "zopaupdate-delta-v25.2",
        "from_version": from_version,
        "target_version": manifest["bundle_version"],
        "sha256_tree": manifest["sha256_tree"],
        "signature": manifest["signature"],
        "delta_count": len(delta_files),
        "reused_immutable_count": reused_count,
        "total_delta_bytes": sum(int(f["bytes"]) for f in delta_files),
        "delta_files": delta_files,
    }


@router.post("/verify-manifest")
def verify_ota_manifest(payload: VerifyManifestRequest) -> dict[str, Any]:
    m = payload.manifest
    required = ("bundle_version", "build_id", "channel", "min_native_version_code", "sha256_tree", "trusted_origin", "signature")
    for k in required:
        if k not in m:
            raise HTTPException(status_code=422, detail=f"Missing manifest field: {k}")

    if str(m["trusted_origin"]).rstrip("/") != TRUSTED_ORIGIN:
        raise HTTPException(status_code=403, detail="Untrusted OTA origin rejected")

    expected = _canonical_sign_payload(m)
    valid = hmac.compare_digest(str(m["signature"]), expected)
    if not valid:
        raise HTTPException(status_code=400, detail="Invalid manifest signature")
    return {"ok": True, "verified": True, "bundle_version": m["bundle_version"]}


@router.post("/telemetry")
def post_ota_telemetry(payload: TelemetryEventRequest) -> dict[str, Any]:
    entry = {
        "event": payload.event[:64],
        "bundle_version": payload.bundle_version[:80],
        "native_version_code": payload.native_version_code,
        "detail": payload.detail[:240],
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    _TELEMETRY_LOG.append(entry)
    if len(_TELEMETRY_LOG) > 200:
        del _TELEMETRY_LOG[:-200]
    return {"ok": True, "recorded": entry}
