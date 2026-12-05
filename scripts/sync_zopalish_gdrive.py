"""
Zopalish Section 12.4 — Idempotent Google Drive Sync & Verification Orchestrator.

Always binds `AGY_ACCOUNT=dobietday12062007@gmail.com` via the bare `gdrive` CLI.
Creates/reuses the 32-folder `ZOPALISH_CLOUD` tree and subfolders, packages
open-licensed/authorized media + recovery snapshots, uploads artifacts, verifies
Drive `md5Checksum` via `gdrive readonly info`, and round-trip downloads selected
artifacts to assert exact SHA-256 integrity.

Outputs zero secrets or OAuth tokens to stdout or `docs/GDRIVE_SYNC_MANIFEST.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import exam_blueprint_engine, offline_pack_engine, storage_provider  # noqa: E402

OWNER_DRIVE_ACCOUNT = "dobietday12062007@gmail.com"
MANIFEST_OUT = PROJECT_ROOT / "docs" / "GDRIVE_SYNC_MANIFEST.json"
DEFAULT_SCRATCH = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\scratch\gdrive_staging"
)


def _hashes(path: Path) -> tuple[str, str]:
    """Return `(md5_hex_lower, sha256_hex_upper)` for a file."""
    md5_h = hashlib.md5()
    sha_h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            md5_h.update(chunk)
            sha_h.update(chunk)
    return md5_h.hexdigest().lower(), sha_h.hexdigest().upper()


def _parse_id_from_output(raw_or_obj: Any) -> str:
    """Extract a Google Drive file/folder ID from JSON output or plain CLI text."""
    if isinstance(raw_or_obj, dict):
        return str(raw_or_obj.get("id") or "")
    text = str(raw_or_obj or "")
    for pat in (
        r"\(ID:\s*([A-Za-z0-9_-]{10,})\)",
        r"\bID:\s*([A-Za-z0-9_-]{10,})",
        r'"id"\s*:\s*"([A-Za-z0-9_-]{10,})"',
    ):
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return ""


def _run_gdrive(args: list[str], expect_json: bool = True, allow_id_text: bool = False) -> Any:
    """Execute Antigravity's `gdrive` CLI wrapper pinned to OWNER_DRIVE_ACCOUNT with rate-limit backoff."""
    env = dict(os.environ)
    env["AGY_ACCOUNT"] = OWNER_DRIVE_ACCOUNT
    exe = shutil.which("gdrive") or shutil.which("gdrive.cmd") or "gdrive.cmd"
    cmd = [exe, *args]
    out = ""
    err = ""
    combined = ""
    for attempt in range(5):
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        combined = f"{out}\n{err}".strip()
        if proc.returncode == 0:
            break
        is_rate_limit = any(
            tok in combined
            for tok in ("RATE_LIMIT_EXCEEDED", "rateLimitExceeded", "Quota exceeded", "429")
        )
        if is_rate_limit and attempt < 4:
            wait_s = 20 * (attempt + 1)
            print(f"[GDRIVE_RATE_LIMIT] waiting {wait_s}s before retry ({attempt + 1}/4)...")
            time.sleep(wait_s)
            continue
        raise RuntimeError(f"gdrive {' '.join(args)} failed (exit={proc.returncode}): {combined}")
    if not expect_json:
        return out
    if not out:
        return {}
    idx_obj = out.find("{")
    idx_arr = out.find("[")
    starts = [i for i in (idx_obj, idx_arr) if i >= 0]
    if starts:
        try:
            return json.loads(out[min(starts) :])
        except json.JSONDecodeError:
            if not allow_id_text:
                raise
    if allow_id_text:
        extracted = _parse_id_from_output(combined)
        if extracted:
            return {"id": extracted, "raw": combined}
        return {"raw": combined}
    raise RuntimeError(f"Expected JSON from gdrive {' '.join(args)}, got: {out[:400]}")


def _list_folder_items(folder_id: str | None = None) -> list[dict[str, Any]]:
    args = ["readonly", "ls"]
    if folder_id:
        args.append(folder_id)
    args.extend(["--max", "0", "--json"])
    res = _run_gdrive(args, expect_json=True)
    return res if isinstance(res, list) else []


def _ensure_folder(name: str, parent_id: str | None, existing_children: list[dict[str, Any]]) -> tuple[str, str]:
    """Return `(folder_id, action)` where action is `'reused'` or `'created'`."""
    for item in existing_children:
        if (
            item.get("name") == name
            and item.get("mimeType") == "application/vnd.google-apps.folder"
        ):
            return str(item["id"]), "reused"
    args = ["mutate", "mkdir", name]
    if parent_id:
        args.extend(["--parent", parent_id])
    args.append("--json")
    created = _run_gdrive(args, expect_json=True, allow_id_text=True)
    fid = _parse_id_from_output(created)
    if not fid:
        refreshed = _list_folder_items(parent_id)
        for item in refreshed:
            if item.get("name") == name and item.get("mimeType") == "application/vnd.google-apps.folder":
                fid = str(item["id"])
                break
    if not fid:
        raise RuntimeError(f"mkdir {name} returned no id: {created}")
    existing_children.append(
        {"id": fid, "name": name, "mimeType": "application/vnd.google-apps.folder"}
    )
    return fid, "created"


def ensure_32_folder_tree() -> dict[str, Any]:
    """Create/reuse ZOPALISH_CLOUD and its 32 canonical numbered folders + subfolders."""
    root_matches = _run_gdrive(
        ["readonly", "search", "--name-exact", storage_provider.ZOPALISH_CLOUD_ROOT_NAME, "--json"],
        expect_json=True,
    )
    root_folders = [
        x
        for x in (root_matches if isinstance(root_matches, list) else [])
        if x.get("name") == storage_provider.ZOPALISH_CLOUD_ROOT_NAME
        and x.get("mimeType") == "application/vnd.google-apps.folder"
    ]
    if root_folders:
        root_id = str(root_folders[0]["id"])
        root_action = "reused"
    else:
        created_root = _run_gdrive(
            ["mutate", "mkdir", storage_provider.ZOPALISH_CLOUD_ROOT_NAME, "--json"],
            expect_json=True,
            allow_id_text=True,
        )
        root_id = _parse_id_from_output(created_root)
        if not root_id:
            raise RuntimeError(f"Root mkdir failed: {created_root}")
        root_action = "created"

    top_children = _list_folder_items(root_id)
    folder_map: dict[str, dict[str, Any]] = {}

    for spec in storage_provider.ZOPALISH_CLOUD_FOLDERS:
        code = str(spec["code"])
        fid, action = _ensure_folder(code, root_id, top_children)
        sub_map: dict[str, str] = {}
        subfolders = spec.get("subfolders") or []
        if subfolders:
            sub_children = _list_folder_items(fid)
            for raw_sub in subfolders:
                sub_name = str(raw_sub).strip("/")
                sfid, _ = _ensure_folder(sub_name, fid, sub_children)
                sub_map[sub_name] = sfid
        folder_map[code] = {
            "id": fid,
            "action": action,
            "local_bucket": spec.get("local_bucket"),
            "subfolders": sub_map,
        }

    verified_children = _list_folder_items(root_id)
    verified_names = sorted(
        str(x["name"])
        for x in verified_children
        if x.get("mimeType") == "application/vnd.google-apps.folder"
    )
    expected_names = sorted(str(spec["code"]) for spec in storage_provider.ZOPALISH_CLOUD_FOLDERS)
    missing = [n for n in expected_names if n not in verified_names]
    if missing:
        raise RuntimeError(f"Missing folders under ZOPALISH_CLOUD after creation: {missing}")

    return {
        "owner_account": OWNER_DRIVE_ACCOUNT,
        "root_folder_name": storage_provider.ZOPALISH_CLOUD_ROOT_NAME,
        "root_folder_id": root_id,
        "root_action": root_action,
        "top_level_folder_count": len(verified_names),
        "folders": folder_map,
    }


def _build_verified_zip(dest: Path, entries: list[tuple[Path, str]]) -> dict[str, Any]:
    """Create a compressed zip from `(src_path, arcname)` pairs and verify `testzip()`."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        seen: set[str] = set()
        for src, arc in entries:
            norm_arc = arc.replace("\\", "/")
            if norm_arc in seen or not src.is_file():
                continue
            seen.add(norm_arc)
            zf.write(src, arcname=norm_arc)
    with zipfile.ZipFile(dest, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt entry in built zip {dest}: {bad}")
        count = len(zf.namelist())
    md5_hex, sha_hex = _hashes(dest)
    return {
        "path": str(dest),
        "entries": count,
        "bytes": dest.stat().st_size,
        "md5": md5_hex,
        "sha256": sha_hex,
    }


def stage_authorized_bundles(scratch_dir: Path) -> dict[str, Any]:
    """Stage clean open-licensed media bundles, manifests, and verified recovery ZIP."""
    scratch_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = PROJECT_ROOT / "backend" / "real_media_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    items = catalog.get("items", [])

    # 1. Verified images bundle (no originals/, no quarantined photos)
    image_entries: list[tuple[Path, str]] = []
    real_media_root = PROJECT_ROOT / "web_portal" / "assets" / "real-media"
    for sub in ("animals", "dolphin", "environment"):
        sub_dir = real_media_root / sub
        if sub_dir.exists():
            for fp in sorted(sub_dir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                    image_entries.append((fp, f"real-media/{sub}/{fp.name}"))
    for extra_dir, prefix in (
        (PROJECT_ROOT / "web_portal" / "assets" / "story-covers", "story-covers"),
        (PROJECT_ROOT / "web_portal" / "assets" / "zopa", "zopa-scenes"),
    ):
        if extra_dir.exists():
            for fp in sorted(extra_dir.rglob("*")):
                if fp.is_file() and fp.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and "originals" not in fp.parts:
                    image_entries.append((fp, f"{prefix}/{fp.relative_to(extra_dir).as_posix()}"))
    img_bundle = _build_verified_zip(scratch_dir / "zopalish_verified_images_bundle.zip", image_entries)

    # 2. Verified-category non-quarantined audio bundle ONLY
    audio_entries: list[tuple[Path, str]] = []
    for item in items:
        if item.get("audio_quarantined") or not item.get("has_audio"):
            continue
        rel = str(item.get("audio_url") or "").lstrip("/")
        if rel.startswith("assets/"):
            fp = PROJECT_ROOT / "web_portal" / rel
            if fp.is_file() and "originals" not in fp.parts:
                audio_entries.append((fp, rel))
    audio_bundle = _build_verified_zip(scratch_dir / "zopalish_verified_audio_bundle.zip", audio_entries)

    # 3. CC0 3D models bundle (28 Quaternius GLBs + Pixar Zopa GLB)
    glb_entries: list[tuple[Path, str]] = []
    glb_dir = PROJECT_ROOT / "web_portal" / "assets" / "zopa" / "glb"
    if glb_dir.exists():
        for fp in sorted(glb_dir.glob("*.glb")):
            glb_entries.append((fp, f"glb/{fp.name}"))
    zopa_glb = PROJECT_ROOT / "web_portal" / "assets" / "zopa" / "models" / "zopa_dolphin_rigged.glb"
    if zopa_glb.is_file():
        glb_entries.append((zopa_glb, "models/zopa_dolphin_rigged.glb"))
    glb_bundle = _build_verified_zip(scratch_dir / "zopalish_cc0_3d_world_glbs.zip", glb_entries)

    # 4. Offline packs & Exam blueprints manifests
    offline_manifest_path = scratch_dir / "offline_packs_manifest.json"
    offline_manifest_path.write_text(
        json.dumps(offline_pack_engine.list_all_offline_packs(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    bp_manifest_path = scratch_dir / "exam_blueprints_manifest.json"
    bp_manifest_path.write_text(
        json.dumps(
            {
                "status": "ok",
                "total_blueprints": len(exam_blueprint_engine.BLUEPRINT_SPECS),
                "blueprints": list(exam_blueprint_engine.BLUEPRINT_SPECS.values()),
                "generation_modes": list(exam_blueprint_engine.GENERATION_MODES.values()),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 5. Lean verified recovery snapshot (code, DBs, docs — zero secrets/.env/originals)
    rec_entries: list[tuple[Path, str]] = []
    for rel in ("render.yaml", "Dockerfile", "requirements.txt", ".gitignore", ".dockerignore"):
        p = PROJECT_ROOT / rel
        if p.is_file():
            rec_entries.append((p, rel))
    for folder, pat in (
        ("backend", "*"),
        ("docs", "*.json"),
        ("docs", "*.csv"),
        ("docs", "*.md"),
    ):
        d = PROJECT_ROOT / folder
        if d.exists():
            for fp in sorted(d.rglob(pat)):
                if fp.is_file() and "__pycache__" not in fp.parts:
                    rec_entries.append((fp, fp.relative_to(PROJECT_ROOT).as_posix()))
    for db_name in (
        "aptis_practice.sqlite",
        "ultra_exam_bank.sqlite",
        "ultra_curriculum.sqlite",
        "resource_registry.sqlite",
        "knowledge_engine.sqlite",
        "vocab_vi_overlay.sqlite.gz",
    ):
        dp = PROJECT_ROOT / "data" / db_name
        if dp.is_file():
            rec_entries.append((dp, f"data/{db_name}"))
    recovery_bundle = _build_verified_zip(
        scratch_dir / "zopalish_cloud_recovery_snapshot_20261205.zip", rec_entries
    )

    return {
        "verified_images_bundle": img_bundle,
        "verified_audio_bundle": audio_bundle,
        "cc0_3d_glbs_bundle": glb_bundle,
        "offline_packs_manifest": str(offline_manifest_path),
        "exam_blueprints_manifest": str(bp_manifest_path),
        "recovery_snapshot": recovery_bundle,
    }


def _upload_and_verify(
    local_path: Path,
    target_folder_id: str,
    target_label: str,
    folder_items_cache: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Upload or reuse/update file in `target_folder_id` and verify Drive MD5 matches local MD5."""
    if not local_path.is_file():
        raise FileNotFoundError(f"Missing upload file: {local_path}")

    local_md5, local_sha256 = _hashes(local_path)
    local_bytes = local_path.stat().st_size

    existing_list = folder_items_cache.setdefault(
        target_folder_id, _list_folder_items(target_folder_id)
    )
    match = next(
        (x for x in existing_list if x.get("name") == local_path.name),
        None,
    )

    action = "uploaded"
    file_id = ""
    if match:
        file_id = str(match["id"])
        info = _run_gdrive(["readonly", "info", file_id, "--json"], expect_json=True)
        drive_md5 = str(info.get("md5Checksum") or "").lower()
        existing_size = int(info.get("size") or -1)
        if (drive_md5 and drive_md5 == local_md5) or (not drive_md5 and existing_size == local_bytes):
            action = "reused_size_or_checksum_match"
        else:
            upd = _run_gdrive(
                ["mutate", "update", file_id, str(local_path), "--json"],
                expect_json=True,
                allow_id_text=True,
            )
            file_id = _parse_id_from_output(upd) or file_id
            action = "updated"
    else:
        up = _run_gdrive(
            ["mutate", "upload", str(local_path), "--parent", target_folder_id, "--json"],
            expect_json=True,
            allow_id_text=True,
        )
        file_id = _parse_id_from_output(up)
        if not file_id:
            refreshed = _list_folder_items(target_folder_id)
            for item in refreshed:
                if item.get("name") == local_path.name:
                    file_id = str(item["id"])
                    break
        if not file_id:
            raise RuntimeError(f"Upload failed for {local_path.name}: {up}")
        existing_list.append({"id": file_id, "name": local_path.name})

    info_after = _run_gdrive(["readonly", "info", file_id, "--json"], expect_json=True)
    drive_md5 = str(info_after.get("md5Checksum") or "").lower()
    drive_size = int(info_after.get("size") or -1)
    size_ok = drive_size == local_bytes
    if not size_ok:
        raise RuntimeError(
            f"Size mismatch on {local_path.name}: local={local_bytes}, drive={drive_size}"
        )
    if drive_md5 and drive_md5 != local_md5:
        raise RuntimeError(
            f"MD5 mismatch on {local_path.name}: local={local_md5}, drive={drive_md5}"
        )

    return {
        "name": local_path.name,
        "target_folder": target_label,
        "target_folder_id": target_folder_id,
        "file_id": file_id,
        "web_view_link": str(info_after.get("webViewLink") or ""),
        "action": action,
        "bytes": local_bytes,
        "drive_size": drive_size,
        "size_matched": size_ok,
        "local_md5": local_md5,
        "drive_md5": drive_md5 or "not_exposed_by_cli",
        "md5_matched": (drive_md5 == local_md5) if drive_md5 else None,
        "local_sha256": local_sha256,
    }


def upload_and_verify_all(tree: dict[str, Any], scratch_dir: Path) -> dict[str, Any]:
    staged = stage_authorized_bundles(scratch_dir)
    folders = tree["folders"]

    def f_id(code: str, sub: str | None = None) -> tuple[str, str]:
        if sub:
            return folders[code]["subfolders"][sub], f"{code}/{sub}"
        return folders[code]["id"], code

    upload_plan: list[tuple[Path, tuple[str, str]]] = [
        # 01_DATABASE_SNAPSHOTS
        (PROJECT_ROOT / "data" / "omni_english.db", f_id("01_DATABASE_SNAPSHOTS")),
        (PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite", f_id("01_DATABASE_SNAPSHOTS")),
        (PROJECT_ROOT / "data" / "ultra_curriculum.sqlite", f_id("01_DATABASE_SNAPSHOTS")),
        (PROJECT_ROOT / "data" / "aptis_practice.sqlite", f_id("01_DATABASE_SNAPSHOTS")),
        (PROJECT_ROOT / "data" / "resource_registry.sqlite", f_id("01_DATABASE_SNAPSHOTS")),
        (PROJECT_ROOT / "data" / "knowledge_engine.sqlite", f_id("01_DATABASE_SNAPSHOTS")),
        # 04_EXAM_QUARANTINE
        (PROJECT_ROOT / "docs" / "EXAM_BANK_INTEGRITY_REPORT.md", f_id("04_EXAM_QUARANTINE")),
        (PROJECT_ROOT / "docs" / "EXAM_DUPLICATE_GROUPS.csv", f_id("04_EXAM_QUARANTINE")),
        (PROJECT_ROOT / "docs" / "EXAM_QUARANTINE_REPORT.csv", f_id("04_EXAM_QUARANTINE")),
        (PROJECT_ROOT / "docs" / "EXAM_FORMAT_VALIDATION.csv", f_id("04_EXAM_QUARANTINE")),
        # 06_VOCAB_DICTIONARIES
        (PROJECT_ROOT / "data" / "vocab_vi_overlay.sqlite.gz", f_id("06_VOCAB_DICTIONARIES")),
        # 07_PRESCHOOL_ASSETS
        (PROJECT_ROOT / "web_portal" / "assets" / "v5-preschool" / "preschool_catalog.json", f_id("07_PRESCHOOL_ASSETS")),
        # 08_STORY_ILLUSTRATIONS & subfolders
        (PROJECT_ROOT / "backend" / "real_media_catalog.json", f_id("08_STORY_ILLUSTRATIONS")),
        (Path(staged["verified_images_bundle"]["path"]), f_id("08_STORY_ILLUSTRATIONS")),
        (PROJECT_ROOT / "web_portal" / "assets" / "real-media" / "animals" / "animal_dog.jpeg", f_id("08_STORY_ILLUSTRATIONS", "animals")),
        (PROJECT_ROOT / "web_portal" / "assets" / "real-media" / "environment" / "env_school_desk.jpeg", f_id("08_STORY_ILLUSTRATIONS", "environment")),
        (PROJECT_ROOT / "web_portal" / "assets" / "real-media" / "environment" / "env_household_door.jpeg", f_id("08_STORY_ILLUSTRATIONS", "environment")),
        # 10_AUDIO_TTS_CACHE & dolphin_vocals/
        (Path(staged["verified_audio_bundle"]["path"]), f_id("10_AUDIO_TTS_CACHE")),
        (PROJECT_ROOT / "web_portal" / "assets" / "real-media" / "dolphin" / "dolphin_bottlenose.ogg", f_id("10_AUDIO_TTS_CACHE", "dolphin_vocals")),
        # 14_ZOPA_COMPANION_ART/3d_models
        (PROJECT_ROOT / "web_portal" / "assets" / "zopa" / "models" / "zopa_dolphin_rigged.glb", f_id("14_ZOPA_COMPANION_ART", "3d_models")),
        (Path(staged["cc0_3d_glbs_bundle"]["path"]), f_id("14_ZOPA_COMPANION_ART", "3d_models")),
        # 15_ANDROID_RELEASES
        (PROJECT_ROOT / "android_app" / "Zopalish-Android.apk", f_id("15_ANDROID_RELEASES")),
        (PROJECT_ROOT / "docs" / "ANDROID_BUILD_REPORT.md", f_id("15_ANDROID_RELEASES")),
        # 17_AUDIT_AND_MANIFESTS
        (PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "ASSET_QUALITY_MANIFEST.json", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "ZOPA_ASSET_LICENSE_MANIFEST.json", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "FINAL_ACCEPTANCE_REPORT.md", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "REQUIREMENTS.csv", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "DEPLOYMENT_REPORT.md", f_id("17_AUDIT_AND_MANIFESTS")),
        (PROJECT_ROOT / "docs" / "SECURITY_TEST_REPORT.md", f_id("17_AUDIT_AND_MANIFESTS")),
        # 19_RECOVERY_CHECKPOINTS
        (Path(staged["recovery_snapshot"]["path"]), f_id("19_RECOVERY_CHECKPOINTS")),
        # 23_EXAM_BLUEPRINTS
        (Path(staged["exam_blueprints_manifest"]), f_id("23_EXAM_BLUEPRINTS")),
        (PROJECT_ROOT / "docs" / "EXAM_CONTENT_MANIFEST.json", f_id("23_EXAM_BLUEPRINTS")),
        # 24_OFFLINE_LEARNER_PACKS/manifests
        (Path(staged["offline_packs_manifest"]), f_id("24_OFFLINE_LEARNER_PACKS", "manifests")),
        # 28_STORAGE_CARE_TELEMETRY
        (PROJECT_ROOT / "docs" / "AUTOMATIC_STORAGE_POLICY.json", f_id("28_STORAGE_CARE_TELEMETRY")),
        (PROJECT_ROOT / "docs" / "STORAGE_CLEANUP_REPORT.md", f_id("28_STORAGE_CARE_TELEMETRY")),
        (PROJECT_ROOT / "docs" / "STORAGE_CLEANUP_PLAN.csv", f_id("28_STORAGE_CARE_TELEMETRY")),
        # 31_RENDER_RELEASE_BUNDLES
        (PROJECT_ROOT / "Dockerfile", f_id("31_RENDER_RELEASE_BUNDLES")),
        (PROJECT_ROOT / "render.yaml", f_id("31_RENDER_RELEASE_BUNDLES")),
        (PROJECT_ROOT / "requirements.txt", f_id("31_RENDER_RELEASE_BUNDLES")),
        # 32_RESOURCE_COVERAGE_REPORTS
        (PROJECT_ROOT / "docs" / "ANIMAL_MEDIA_COVERAGE.csv", f_id("32_RESOURCE_COVERAGE_REPORTS")),
        (PROJECT_ROOT / "docs" / "ANIMAL_VIDEO_VALIDATION.csv", f_id("32_RESOURCE_COVERAGE_REPORTS")),
        (PROJECT_ROOT / "docs" / "PRESCHOOL_K12_MEDIA_AUDIT.md", f_id("32_RESOURCE_COVERAGE_REPORTS")),
        (PROJECT_ROOT / "docs" / "EDUCATIONAL_SOURCE_REGISTRY.json", f_id("32_RESOURCE_COVERAGE_REPORTS")),
    ]

    folder_items_cache: dict[str, list[dict[str, Any]]] = {}
    uploaded_records: list[dict[str, Any]] = []
    for path, (fid, label) in upload_plan:
        if not path.is_file():
            continue
        time.sleep(0.35)
        rec = _upload_and_verify(path, fid, label, folder_items_cache)
        uploaded_records.append(rec)
        print(
            f"[GDRIVE_OK] {rec['target_folder']}/{rec['name']} "
            f"bytes={rec['bytes']} size_ok={rec['size_matched']} ({rec['action']})"
        )

    # Round-trip download verification on key files (proving true byte-for-byte SHA-256 integrity)
    verify_targets = {
        "omni_english.db",
        "Zopalish-Android.apk",
        "real_media_catalog.json",
        "dolphin_bottlenose.ogg",
        "zopalish_cloud_recovery_snapshot_20261205.zip",
    }
    dl_dir = scratch_dir / "roundtrip_verify"
    if dl_dir.exists():
        shutil.rmtree(dl_dir)
    dl_dir.mkdir(parents=True, exist_ok=True)

    roundtrip_results: list[dict[str, Any]] = []
    for rec in uploaded_records:
        if rec["name"] in verify_targets:
            out_file = dl_dir / rec["name"]
            _run_gdrive(
                ["readonly", "download", rec["file_id"], "--out", str(out_file)],
                expect_json=False,
            )
            _, dl_sha256 = _hashes(out_file)
            matched = dl_sha256 == rec["local_sha256"]
            if not matched:
                raise RuntimeError(
                    f"Roundtrip SHA-256 mismatch on {rec['name']}: {dl_sha256} != {rec['local_sha256']}"
                )
            roundtrip_results.append(
                {
                    "name": rec["name"],
                    "file_id": rec["file_id"],
                    "bytes": out_file.stat().st_size,
                    "sha256": dl_sha256,
                    "roundtrip_sha256_matched": True,
                }
            )
            print(f"[ROUNDTRIP_SHA256_OK] {rec['name']} sha256={dl_sha256}")

    total_bytes = sum(r["bytes"] for r in uploaded_records)
    return {
        "bundles": staged,
        "uploaded_count": len(uploaded_records),
        "total_bytes_uploaded": total_bytes,
        "all_size_matched": all(r["size_matched"] for r in uploaded_records),
        "all_roundtrip_sha256_matched": len(roundtrip_results) == len(verify_targets) and all(r["roundtrip_sha256_matched"] for r in roundtrip_results),
        "uploads": uploaded_records,
        "roundtrip_verifications": roundtrip_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Zopalish Google Drive ZOPALISH_CLOUD sync tool")
    parser.add_argument("--step", choices=("folders", "upload", "all"), default="all")
    parser.add_argument("--scratch-dir", default=str(DEFAULT_SCRATCH))
    args = parser.parse_args()

    scratch_dir = Path(args.scratch_dir)
    tree: dict[str, Any] | None = None
    if args.step == "upload" and MANIFEST_OUT.is_file():
        try:
            prev = json.loads(MANIFEST_OUT.read_text(encoding="utf-8"))
            cached_tree = prev.get("cloud_tree") or {}
            if (
                cached_tree.get("owner_account") == OWNER_DRIVE_ACCOUNT
                and cached_tree.get("top_level_folder_count") == 32
                and cached_tree.get("root_folder_id")
            ):
                tree = cached_tree
        except Exception:
            tree = None
    if tree is None:
        tree = ensure_32_folder_tree()
    manifest: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "owner_drive_account": OWNER_DRIVE_ACCOUNT,
        "workstation_oauth_authorized": True,
        "cloud_tree": tree,
    }

    if args.step in ("upload", "all"):
        upload_summary = upload_and_verify_all(tree, scratch_dir)
        manifest["upload_summary"] = upload_summary

    MANIFEST_OUT.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"MANIFEST_WRITTEN={MANIFEST_OUT}")
    print(
        f"ZOPALISH_CLOUD_ROOT_ID={tree['root_folder_id']} "
        f"TOP_FOLDERS={tree['top_level_folder_count']} "
        f"UPLOADED_FILES={manifest.get('upload_summary', {}).get('uploaded_count', 0)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
