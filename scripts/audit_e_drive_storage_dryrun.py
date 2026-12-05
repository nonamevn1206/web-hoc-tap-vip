"""
Zopalish ULTRA — Read-Only E:\\ Scoped Storage Cleanup Dry-Run & Dependency Auditor.

Safety guarantees:
  - 100% READ-ONLY on all audited directories: never deletes, moves, renames,
    or modifies any audited file or folder.
  - Only writes the 4 dry-run report/manifest artifacts under `E:\\Zopalish_ULTRA\\docs\\`.
  - Never touches `E:\\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE` (recorded only as PROTECTED,
    never listed or read).
  - Never reads or prints `.env`, `.key`, `.pem`, or credential/secret files.
  - Audits ONLY scoped Zopalish/OmniEnglish project and backup/patch locations on E:\\.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ULTRA_ROOT = Path(r"E:\Zopalish_ULTRA")
DOCS_DIR = ULTRA_ROOT / "docs"

REPORT_MD_PATH = DOCS_DIR / "STORAGE_CLEANUP_REPORT.md"
PLAN_CSV_PATH = DOCS_DIR / "STORAGE_CLEANUP_PLAN.csv"
DEP_GRAPH_JSON_PATH = DOCS_DIR / "STORAGE_DEPENDENCY_GRAPH.json"
ARCHIVE_MANIFEST_JSON_PATH = DOCS_DIR / "ARCHIVE_MANIFEST.json"

PROTECTED_ROOT_PATH = Path(r"E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE")

PRIMARY_SCOPED_DIRS: list[Path] = [
    Path(r"E:\Zopalish_ULTRA"),
    Path(r"E:\Zopalish_ULTRA_Backups"),
    Path(r"E:\Zopalish_CODEX"),
    Path(r"E:\OmniEnglish_AI"),
    Path(r"E:\Zopalish_Patches"),
]

SIBLING_ZOPALISH_DIRS: list[Path] = [
    Path(r"E:\Zopalish_Codex_Handoff"),
    Path(r"E:\Zopalish_FINAL_Implementation_Kit"),
    Path(r"E:\Zopalish_Source_For_ChatGPT"),
]

SIBLING_ZOPALISH_ZIPS: list[Path] = [
    Path(r"E:\Zopalish_FINAL_Implementation_Kit.zip"),
    Path(r"E:\Zopalish_MASTER_Upgrade_R1.zip"),
    Path(r"E:\Zopalish_Source_For_ChatGPT_20261204_115048.zip"),
    Path(r"E:\Zopalish_V5_6_Real_Reference_Pack.zip"),
    Path(r"E:\Zopalish_V5_Visual_Reference_Pack.zip"),
]

VALID_CLASSIFICATIONS = (
    "SAFE_REBUILDABLE",
    "EXACT_DUPLICATE",
    "OBSOLETE_BUILD",
    "ARCHIVE_REQUIRED",
    "DEPENDENCY_REQUIRED",
    "PROTECTED",
    "UNKNOWN",
)

SECRET_NAME_RE = re.compile(
    r"(^\.env($|\.)|\.(key|pem|p12|pfx|jks|keystore)$|(client_secret|service_account|credentials).*\.json$)",
    re.IGNORECASE,
)

SKIP_HASH_DIR_NAMES = {
    ".git",
    "node_modules",
    ".venv",
    "__pycache__",
    ".gradle",
    ".gradle_cache",
    ".kotlin",
}


def _is_secret_filename(name: str) -> bool:
    if name.lower() == ".env.production.example":
        return False
    return bool(SECRET_NAME_RE.search(name))


def _is_protected_path(path: Path) -> bool:
    try:
        resolved = path.resolve()
        if resolved == PROTECTED_ROOT_PATH or PROTECTED_ROOT_PATH in resolved.parents:
            return True
    except Exception:
        pass
    return _is_secret_filename(path.name)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _measure_dir_stats(root: Path, exclude_prefixes: tuple[Path, ...] = ()) -> tuple[int, int]:
    """Return (file_count, total_bytes) recursively, skipping excluded subtrees."""
    if not root.exists() or not root.is_dir():
        return (0, 0)
    if _is_protected_path(root):
        return (0, 0)

    excl = {p.resolve() for p in exclude_prefixes}
    file_count = 0
    total_bytes = 0
    stack: list[Path] = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    ep = Path(entry.path)
                    try:
                        resolved = ep.resolve()
                    except Exception:
                        resolved = ep
                    if resolved in excl:
                        continue
                    if _is_protected_path(ep) and entry.is_dir(follow_symlinks=False):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(ep)
                    elif entry.is_file(follow_symlinks=False):
                        try:
                            st = entry.stat(follow_symlinks=False)
                            file_count += 1
                            total_bytes += st.st_size
                        except OSError:
                            pass
        except OSError:
            pass
    return (file_count, total_bytes)


def _fmt_mb(num_bytes: int) -> float:
    return round(num_bytes / (1024 * 1024), 2)


def _fmt_gb(num_bytes: int) -> float:
    return round(num_bytes / (1024 * 1024 * 1024), 4)


def _collect_all_hash_candidates() -> list[dict[str, Any]]:
    """
    Walk scoped non-runtime/non-package directories and collect file paths + sizes
    to find exact byte-for-byte duplicates via SHA-256.
    """
    roots = [*PRIMARY_SCOPED_DIRS, *SIBLING_ZOPALISH_DIRS]
    records: list[dict[str, Any]] = []
    size_buckets: dict[int, list[Path]] = defaultdict(list)

    def _add_file(p: Path, size: int) -> None:
        if _is_protected_path(p):
            return
        size_buckets[size].append(p)

    for z in SIBLING_ZOPALISH_ZIPS:
        if z.is_file():
            _add_file(z, z.stat().st_size)

    for root in roots:
        if not root.is_dir() or _is_protected_path(root):
            continue
        stack: list[Path] = [root]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        ep = Path(entry.path)
                        if entry.is_dir(follow_symlinks=False):
                            if _is_protected_path(ep):
                                continue
                            if entry.name in SKIP_HASH_DIR_NAMES:
                                continue
                            stack.append(ep)
                        elif entry.is_file(follow_symlinks=False):
                            if _is_protected_path(ep):
                                continue
                            try:
                                st = entry.stat(follow_symlinks=False)
                                if st.st_size > 0:
                                    _add_file(ep, st.st_size)
                            except OSError:
                                pass
            except OSError:
                pass

    # Only hash files that share an exact byte size >= 4096 bytes (or .apk/.zip/.sqlite/.db of any size)
    sha_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for size, paths in size_buckets.items():
        if len(paths) < 2:
            continue
        has_key_ext = any(p.suffix.lower() in {".apk", ".zip", ".db", ".sqlite", ".sqlite3"} for p in paths)
        if size < 4096 and not has_key_ext:
            continue
        for p in paths:
            try:
                digest = _sha256_file(p)
                st = p.stat()
                sha_groups[digest].append(
                    {
                        "path": str(p),
                        "size_bytes": size,
                        "mtime_iso": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                    }
                )
            except OSError:
                pass

    for digest, items in sha_groups.items():
        if len(items) < 2:
            continue
        # Sort so canonical Zopalish_ULTRA active paths appear first
        items_sorted = sorted(
            items,
            key=lambda x: (
                0 if x["path"].startswith(r"E:\Zopalish_ULTRA\data\omni_english") else
                1 if x["path"].startswith(r"E:\Zopalish_ULTRA\android_app\Zopalish-Android.apk") else
                2 if x["path"].startswith(r"E:\Zopalish_ULTRA\\") else
                3 if x["path"].startswith(r"E:\Zopalish_ULTRA_Backups\\") else 4,
                x["path"],
            ),
        )
        records.append(
            {
                "sha256": digest,
                "size_bytes": items_sorted[0]["size_bytes"],
                "size_mb": _fmt_mb(items_sorted[0]["size_bytes"]),
                "copy_count": len(items_sorted),
                "wasted_bytes": items_sorted[0]["size_bytes"] * (len(items_sorted) - 1),
                "canonical_path": items_sorted[0]["path"],
                "files": items_sorted,
            }
        )

    records.sort(key=lambda r: r["wasted_bytes"], reverse=True)
    return records


def _build_dependency_graph() -> dict[str, Any]:
    """Inspect real startup scripts, DB references, Gradle config, and venv bindings."""
    script_refs: list[dict[str, Any]] = []
    candidate_scripts = [
        ULTRA_ROOT / "START_ZOPALISH.bat",
        ULTRA_ROOT / "START_ZOPALISH_PREVIEW_8089.bat",
        ULTRA_ROOT / "scripts" / "start_preview_8089.ps1",
        ULTRA_ROOT / "scripts" / "start_next_8090.ps1",
        ULTRA_ROOT / "scripts" / "render_aptis_audio.ps1",
        ULTRA_ROOT / "scripts" / "render_aptis_speaking.ps1",
        ULTRA_ROOT / "scripts" / "render_toeic_audio.ps1",
        ULTRA_ROOT / "scripts" / "render_v42_speech_audio.ps1",
        Path(r"E:\Zopalish_CODEX\START_ZOPALISH.bat"),
    ]
    path_pat = re.compile(r"([A-Za-z]:\\[^\s\"'`]+|/[^\s\"'`]+)")
    for sp in candidate_scripts:
        if not sp.is_file():
            continue
        text = sp.read_text(encoding="utf-8", errors="replace")
        targets = sorted(set(m.group(1).rstrip("',;)\"") for m in path_pat.finditer(text)))
        uses_omni_venv = r"E:\OmniEnglish_AI\.venv" in text
        script_refs.append(
            {
                "script": str(sp),
                "exists": True,
                "uses_omni_venv": uses_omni_venv,
                "referenced_paths": targets,
            }
        )

    # DB paths from Dockerfile / backend runtime
    db_files = [
        ULTRA_ROOT / "data" / "omni_english.db",
        ULTRA_ROOT / "data" / "ultra_curriculum.sqlite",
        ULTRA_ROOT / "data" / "ultra_exam_bank.sqlite",
        ULTRA_ROOT / "data" / "aptis_practice.sqlite",
        ULTRA_ROOT / "data" / "resource_registry.sqlite",
        ULTRA_ROOT / "data" / "vocab_vi_overlay.sqlite",
    ]
    db_nodes = []
    for dbp in db_files:
        db_nodes.append(
            {
                "path": str(dbp),
                "exists": dbp.is_file(),
                "size_bytes": dbp.stat().st_size if dbp.is_file() else 0,
                "used_by": [
                    str(ULTRA_ROOT / "backend" / "server.py"),
                    str(ULTRA_ROOT / "backend" / "db_registry.py"),
                    str(ULTRA_ROOT / "Dockerfile"),
                    str(ULTRA_ROOT / "scripts" / "backup_and_migration_dryrun.py"),
                ],
                "classification": "DEPENDENCY_REQUIRED",
            }
        )

    # Android Gradle config inspection
    android_root = ULTRA_ROOT / "android_app"
    local_props = android_root / "local.properties"
    wrapper_props = android_root / "gradle" / "wrapper" / "gradle-wrapper.properties"
    gradle_kts = android_root / "app" / "build.gradle.kts"
    android_sdk_dir = None
    if local_props.is_file():
        for line in local_props.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("sdk.dir="):
                android_sdk_dir = line.split("=", 1)[1].replace("\\\\", "\\").replace("\\:", ":")

    wrapper_dist = None
    if wrapper_props.is_file():
        for line in wrapper_props.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("distributionUrl="):
                wrapper_dist = line.split("=", 1)[1].replace("\\:", ":")

    omni_venv_files, omni_venv_bytes = _measure_dir_stats(Path(r"E:\OmniEnglish_AI\.venv"))
    omni_gradle_files, omni_gradle_bytes = _measure_dir_stats(Path(r"E:\OmniEnglish_AI\.gradle_cache"))

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_mode": "READ_ONLY_DRY_RUN",
        "critical_hidden_dependencies": [
            {
                "id": "dep_omni_venv",
                "target_path": r"E:\OmniEnglish_AI\.venv",
                "exists": Path(r"E:\OmniEnglish_AI\.venv").is_dir(),
                "file_count": omni_venv_files,
                "size_bytes": omni_venv_bytes,
                "size_mb": _fmt_mb(omni_venv_bytes),
                "classification": "DEPENDENCY_REQUIRED",
                "dependents": [
                    str(ULTRA_ROOT / "START_ZOPALISH.bat"),
                    str(ULTRA_ROOT / "scripts" / "start_preview_8089.ps1"),
                    str(Path(r"E:\Zopalish_CODEX\START_ZOPALISH.bat")),
                    "All backend verification, audit, and uvicorn commands in E:\\Zopalish_ULTRA",
                ],
                "impact_if_deleted": "CRITICAL BREAKAGE: Zopalish_ULTRA has no local .venv; deleting E:\\OmniEnglish_AI\\.venv stops local server startup and all Python scripts.",
            },
            {
                "id": "dep_omni_gradle_cache",
                "target_path": r"E:\OmniEnglish_AI\.gradle_cache",
                "exists": Path(r"E:\OmniEnglish_AI\.gradle_cache").is_dir(),
                "file_count": omni_gradle_files,
                "size_bytes": omni_gradle_bytes,
                "size_mb": _fmt_mb(omni_gradle_bytes),
                "classification": "SAFE_REBUILDABLE",
                "dependents": [
                    str(ULTRA_ROOT / "android_app" / "README_ANDROID.md"),
                ],
                "impact_if_deleted": "LOW (Rebuildable): Android Gradle cache re-downloads dependencies from Google/Maven if GRADLE_USER_HOME is set to E:\\OmniEnglish_AI\\.gradle_cache; current active Gradle dist is also cached under C:\\Users\\ASUS\\.gradle.",
            },
            {
                "id": "dep_ultra_cache_v09",
                "target_path": str(ULTRA_ROOT / ".cache" / "v09"),
                "exists": (ULTRA_ROOT / ".cache" / "v09").is_dir(),
                "classification": "DEPENDENCY_REQUIRED",
                "dependents": [
                    str(ULTRA_ROOT / "backend" / "server.py"),
                    str(ULTRA_ROOT / "backend" / "arena_multiplayer_routes.py"),
                    str(ULTRA_ROOT / "backend" / "music_timing_routes.py"),
                    str(ULTRA_ROOT / "START_ZOPALISH.bat"),
                ],
                "impact_if_deleted": "MEDIUM: START_ZOPALISH.bat sets ZOPALISH_V09_STAGE=1 which reads .cache/v09/curriculum.db if staged.",
            },
            {
                "id": "dep_ultra_preview_db",
                "target_path": str(ULTRA_ROOT / ".cache" / "v43_preview"),
                "exists": (ULTRA_ROOT / ".cache" / "v43_preview").is_dir(),
                "classification": "DEPENDENCY_REQUIRED",
                "dependents": [
                    str(ULTRA_ROOT / "scripts" / "start_preview_8089.ps1"),
                    str(ULTRA_ROOT / "START_ZOPALISH_PREVIEW_8089.bat"),
                ],
                "impact_if_deleted": "LOW/MEDIUM: Resets isolated preview user database used by START_ZOPALISH_PREVIEW_8089.bat (OMNI_USER_DB_PATH).",
            },
            {
                "id": "dep_dev_jwt_secret",
                "target_path": str(ULTRA_ROOT / ".cache" / "dev_jwt_secret.key"),
                "exists": (ULTRA_ROOT / ".cache" / "dev_jwt_secret.key").is_file(),
                "classification": "PROTECTED",
                "dependents": [
                    str(ULTRA_ROOT / "backend" / "server.py"),
                    str(ULTRA_ROOT / "backend" / "admin_console_routes.py"),
                    str(ULTRA_ROOT / "backend" / "arena_multiplayer_routes.py"),
                    str(ULTRA_ROOT / "backend" / "writing_journal_routes.py"),
                ],
                "impact_if_deleted": "Regenerated automatically in dev mode, but invalidates active local dev JWT sessions.",
            },
            {
                "id": "dep_v21_seeder_legacy_omni_db",
                "target_path": r"E:\OmniEnglish_AI\data\omni_english.db",
                "exists": Path(r"E:\OmniEnglish_AI\data\omni_english.db").is_file(),
                "classification": "OBSOLETE_BUILD",
                "dependents": [
                    str(ULTRA_ROOT / "backend" / "v21_mega_content_builder.py") + " (offline seeder only, NOT imported by server.py)",
                ],
                "impact_if_deleted": "ZERO impact on Zopalish_ULTRA production/preview runtime (runtime uses E:\\Zopalish_ULTRA\\data\\omni_english.db).",
            },
            {
                "id": "dep_external_backups",
                "target_path": r"E:\Zopalish_ULTRA_Backups",
                "exists": Path(r"E:\Zopalish_ULTRA_Backups").is_dir(),
                "classification": "ARCHIVE_REQUIRED",
                "dependents": [
                    str(ULTRA_ROOT / "backend" / "admin_console_routes.py") + " (read-only telemetry listing in /api/admin/deployment-center)",
                ],
                "impact_if_deleted": "Removing ALL archives eliminates local disaster-recovery checkpoints; keep latest 3 checkpoints and archive/prune older checkpoints.",
            },
        ],
        "startup_scripts": script_refs,
        "runtime_databases": db_nodes,
        "android_gradle_config": {
            "project_root": str(android_root),
            "application_id": "com.omnienglish.app",
            "default_server_url": "https://zopalish.id.vn/next/",
            "sdk_dir_local_properties": android_sdk_dir,
            "gradle_wrapper_properties_exists": wrapper_props.is_file(),
            "gradlew_bat_exists": (android_root / "gradlew.bat").is_file(),
            "gradle_distribution_url": wrapper_dist,
            "gradle_kts_exists": gradle_kts.is_file(),
            "cached_gradle_8_13_bin": r"C:\Users\ASUS\.gradle\wrapper\dists\gradle-8.13-bin\5xuhj0ry160q40clulazy9h7d\gradle-8.13\bin\gradle.bat",
            "rebuildable_dirs": [
                str(android_root / ".gradle"),
                str(android_root / ".kotlin"),
                str(android_root / "app" / "build"),
            ],
            "preserved_output_apk": str(android_root / "Zopalish-Android.apk"),
        },
        "protected_exclusions": [
            {
                "path": str(PROTECTED_ROOT_PATH),
                "classification": "PROTECTED",
                "traversed": False,
                "reason": "Explicitly protected secrets directory; never scanned, hashed, or touched.",
            },
            {
                "path": r"E:\OmniEnglish_AI\.env",
                "classification": "PROTECTED",
                "traversed": False,
                "reason": "Environment secrets file; never read or printed.",
            },
        ],
    }


def _build_archive_manifest(dup_groups: list[dict[str, Any]]) -> dict[str, Any]:
    """Inventory all backup archives, DB snapshots, and release ZIPs with SHA-256."""
    dup_by_path: dict[str, dict[str, Any]] = {}
    for g in dup_groups:
        canonical = g["canonical_path"]
        for f in g["files"]:
            if f["path"] != canonical:
                dup_by_path[f["path"]] = {"sha256": g["sha256"], "duplicate_of": canonical}

    archives: list[dict[str, Any]] = []

    def _add_archive(p: Path, category: str, retention_default: str) -> None:
        if not p.is_file() or _is_protected_path(p):
            return
        st = p.stat()
        sha = _sha256_file(p)
        dup_info = dup_by_path.get(str(p))
        retention = "EXACT_DUPLICATE" if dup_info else retention_default
        archives.append(
            {
                "category": category,
                "path": str(p),
                "filename": p.name,
                "size_bytes": st.st_size,
                "size_mb": _fmt_mb(st.st_size),
                "mtime_utc": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                "sha256": sha,
                "retention_policy": retention,
                "duplicate_of": dup_info["duplicate_of"] if dup_info else None,
            }
        )

    # 1. External Zopalish_ULTRA_Backups checkpoints (keep newest 3, cold-archive older)
    ext_dir = Path(r"E:\Zopalish_ULTRA_Backups")
    if ext_dir.is_dir():
        zips = sorted(ext_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        checkpoints = [z for z in zips if z.name.startswith("checkpoint_")]
        newest_3 = {str(p) for p in checkpoints[:3]}
        for z in zips:
            policy = "KEEP_LATEST" if str(z) in newest_3 else "ARCHIVE_COLD_OR_PRUNE"
            _add_archive(z, "external_release_checkpoint", policy)

    # 2. ULTRA Zopalish_Cloud/backups dry-run archives (keep newest 1)
    cloud_backups = ULTRA_ROOT / "Zopalish_Cloud" / "backups"
    if cloud_backups.is_dir():
        zips = sorted(cloud_backups.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        for idx, z in enumerate(zips):
            _add_archive(z, "cloud_dryrun_backup", "KEEP_LATEST" if idx == 0 else "ARCHIVE_COLD_OR_PRUNE")

    # 3. ULTRA data/backups pre-mutation SQLite snapshots
    data_backups = ULTRA_ROOT / "data" / "backups"
    if data_backups.is_dir():
        for p in sorted(data_backups.rglob("*")):
            if p.is_file():
                policy = "KEEP_PRE_OVERHAUL" if "pre_overhaul_20261205" in str(p) else "ARCHIVE_COLD_OR_PRUNE"
                _add_archive(p, "data_pre_mutation_snapshot", policy)

    # 4. ULTRA backups/
    ultra_backups = ULTRA_ROOT / "backups"
    if ultra_backups.is_dir():
        for p in sorted(ultra_backups.rglob("*")):
            if p.is_file():
                _add_archive(p, "ultra_pre_v05_backup", "ARCHIVE_COLD_OR_PRUNE")

    # 5. Root sibling Zopalish_*.zip
    for z in SIBLING_ZOPALISH_ZIPS:
        _add_archive(z, "root_zopalish_package_zip", "ARCHIVE_COLD_OR_PRUNE")

    # 6. Codex Handoff & Kit zips
    for folder, cat in [
        (Path(r"E:\Zopalish_Codex_Handoff"), "codex_handoff_zip"),
        (Path(r"E:\Zopalish_FINAL_Implementation_Kit"), "implementation_kit_archive"),
        (Path(r"E:\Zopalish_Patches"), "patches_archive"),
        (Path(r"E:\Zopalish_CODEX\backups"), "legacy_codex_backup"),
        (Path(r"E:\OmniEnglish_AI\backups"), "legacy_omni_backup"),
    ]:
        if folder.is_dir():
            for p in sorted(folder.rglob("*")):
                if p.is_file() and p.suffix.lower() in {".zip", ".db", ".sqlite", ".sqlite3"}:
                    _add_archive(p, cat, "ARCHIVE_COLD_OR_PRUNE")

    # 7. Check latest backup_manifest_latest.json metadata
    latest_cloud_manifest = None
    manifest_path = ULTRA_ROOT / "Zopalish_Cloud" / "manifests" / "backup_manifest_latest.json"
    if manifest_path.is_file():
        try:
            latest_cloud_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            latest_cloud_manifest = None

    total_archive_bytes = sum(a["size_bytes"] for a in archives)
    keep_bytes = sum(a["size_bytes"] for a in archives if a["retention_policy"] in {"KEEP_LATEST", "KEEP_PRE_OVERHAUL"})
    prunable_bytes = total_archive_bytes - keep_bytes

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_mode": "READ_ONLY_DRY_RUN",
        "total_archive_files": len(archives),
        "total_archive_bytes": total_archive_bytes,
        "total_archive_mb": _fmt_mb(total_archive_bytes),
        "total_archive_gb": _fmt_gb(total_archive_bytes),
        "keep_recommended_bytes": keep_bytes,
        "keep_recommended_mb": _fmt_mb(keep_bytes),
        "archive_or_prune_candidate_bytes": prunable_bytes,
        "archive_or_prune_candidate_mb": _fmt_mb(prunable_bytes),
        "archive_or_prune_candidate_gb": _fmt_gb(prunable_bytes),
        "latest_cloud_dryrun_manifest": latest_cloud_manifest,
        "exact_duplicate_groups": dup_groups,
        "archives": archives,
    }


def _build_cleanup_plan_rows(dup_groups: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Partition every scoped directory cleanly with zero overlapping byte counts so
    classification totals sum honestly to the measured total audited bytes.
    """
    rows: list[dict[str, Any]] = []
    idx = 1

    dup_lookup: dict[str, tuple[str, str]] = {}
    for g in dup_groups:
        canonical = g["canonical_path"]
        sha = g["sha256"]
        for f in g["files"]:
            if f["path"] != canonical:
                dup_lookup[f["path"]] = (sha, canonical)

    def add_row(
        root_scope: str,
        path: Path,
        item_type: str,
        classification: str,
        file_count: int,
        size_bytes: int,
        recoverable: bool,
        sha256: str = "",
        duplicate_of: str = "",
        dependency_blocker: str = "NONE",
        recommended_action: str = "",
        notes: str = "",
    ) -> None:
        nonlocal idx
        assert classification in VALID_CLASSIFICATIONS, f"Invalid classification: {classification}"
        rec_bytes = size_bytes if recoverable else 0
        rows.append(
            {
                "item_id": f"SC-{idx:03d}",
                "root_scope": root_scope,
                "path": str(path),
                "item_type": item_type,
                "classification": classification,
                "file_count": file_count,
                "size_bytes": size_bytes,
                "size_mb": _fmt_mb(size_bytes),
                "size_gb": _fmt_gb(size_bytes),
                "recoverable_bytes": rec_bytes,
                "recoverable_mb": _fmt_mb(rec_bytes),
                "sha256": sha256,
                "duplicate_of": duplicate_of,
                "dependency_blocker": dependency_blocker,
                "recommended_action": recommended_action,
                "notes": notes,
            }
        )
        idx += 1

    # ------------------------------------------------------------------
    # SCOPE 1: E:\Zopalish_ULTRA (partitioned non-overlappingly)
    # ------------------------------------------------------------------
    ultra = ULTRA_ROOT
    ultra_explicit_children: list[Path] = []

    # 1a. frontend_next/node_modules (SAFE_REBUILDABLE)
    nm = ultra / "frontend_next" / "node_modules"
    if nm.is_dir():
        ultra_explicit_children.append(nm)
        fc, sz = _measure_dir_stats(nm)
        add_row(
            "E:\\Zopalish_ULTRA", nm, "dir", "SAFE_REBUILDABLE", fc, sz, True,
            recommended_action="SAFE_DRYRUN_PRUNE_IF_NOT_DEV_OR_REBUILD_VIA_NPM_CI",
            notes="Rebuildable with `npm ci` inside frontend_next; compiled bundle frontend_next/dist is independent.",
        )

    # 1b. frontend_next/dist (DEPENDENCY_REQUIRED)
    fdist = ultra / "frontend_next" / "dist"
    if fdist.is_dir():
        ultra_explicit_children.append(fdist)
        fc, sz = _measure_dir_stats(fdist)
        add_row(
            "E:\\Zopalish_ULTRA", fdist, "dir", "DEPENDENCY_REQUIRED", fc, sz, False,
            dependency_blocker="backend/server.py + Dockerfile (/next/ SPA bundle)",
            recommended_action="KEEP",
            notes="Compiled production React/Vite bundle served at /next/.",
        )

    # 1c. android_app sub-items
    a_gradle = ultra / "android_app" / ".gradle"
    a_kotlin = ultra / "android_app" / ".kotlin"
    a_build = ultra / "android_app" / "app" / "build"
    a_apk_debug = ultra / "android_app" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
    a_apk_root = ultra / "android_app" / "Zopalish-Android.apk"

    for p, note in [
        (a_gradle, "Local Gradle project cache; rebuildable via gradle assembleDebug."),
        (a_kotlin, "Local Kotlin Gradle compiler cache; rebuildable."),
    ]:
        if p.is_dir():
            ultra_explicit_children.append(p)
            fc, sz = _measure_dir_stats(p)
            add_row(
                "E:\\Zopalish_ULTRA", p, "dir", "SAFE_REBUILDABLE", fc, sz, True,
                recommended_action="PRUNE_CACHE_REBUILDABLE", notes=note,
            )

    if a_apk_debug.is_file():
        ultra_explicit_children.append(a_apk_debug)
        sz = a_apk_debug.stat().st_size
        dup = dup_lookup.get(str(a_apk_debug))
        if dup:
            add_row(
                "E:\\Zopalish_ULTRA", a_apk_debug, "file", "EXACT_DUPLICATE", 1, sz, True,
                sha256=dup[0], duplicate_of=dup[1],
                recommended_action="PRUNE_OR_REBUILD_VIA_GRADLE",
                notes="Exact byte-for-byte SHA-256 copy of android_app/Zopalish-Android.apk.",
            )
        else:
            add_row(
                "E:\\Zopalish_ULTRA", a_apk_debug, "file", "SAFE_REBUILDABLE", 1, sz, True,
                sha256=_sha256_file(a_apk_debug),
                recommended_action="REBUILDABLE_GRADLE_OUTPUT",
                notes="Gradle debug APK output.",
            )

    if a_build.is_dir():
        ultra_explicit_children.append(a_build)
        fc, sz = _measure_dir_stats(a_build, exclude_prefixes=(a_apk_debug,))
        add_row(
            "E:\\Zopalish_ULTRA", a_build, "dir", "SAFE_REBUILDABLE", fc, sz, True,
            recommended_action="PRUNE_VIA_GRADLE_CLEAN",
            notes="Android Gradle build intermediates/DEX/resources (excluding app-debug.apk counted separately).",
        )

    if a_apk_root.is_file():
        ultra_explicit_children.append(a_apk_root)
        add_row(
            "E:\\Zopalish_ULTRA", a_apk_root, "file", "DEPENDENCY_REQUIRED", 1, a_apk_root.stat().st_size, False,
            sha256=_sha256_file(a_apk_root),
            dependency_blocker="backend/admin_console_routes.py (_collect_android_telemetry)",
            recommended_action="KEEP",
            notes="Canonical Android APK artifact reported in Deployment Center.",
        )

    # 1d. .cache sub-items
    cache_dir = ultra / ".cache"
    if cache_dir.is_dir():
        cache_handled: list[Path] = []
        for sub_name, cls, rec, blocker, action, note in [
            ("v09", "DEPENDENCY_REQUIRED", False, "START_ZOPALISH.bat / ZOPALISH_V09_STAGE=1", "KEEP", "Stage DB used when ZOPALISH_V09_STAGE=1."),
            ("v43_preview", "DEPENDENCY_REQUIRED", False, "scripts/start_preview_8089.ps1 (OMNI_USER_DB_PATH)", "KEEP", "Isolated local preview users.db."),
            ("dev_jwt_secret.key", "PROTECTED", False, "backend/server.py local dev JWT signer", "KEEP_PROTECTED", "Local dev JWT key; never read or expose."),
            ("tts_cache", "SAFE_REBUILDABLE", True, "NONE (repopulated on TTS demand)", "PRUNE_IF_SPACE_NEEDED", "On-disk edge-tts audio cache."),
            ("tts_tmp", "SAFE_REBUILDABLE", True, "NONE", "PRUNE_TEMP", "Temporary TTS synthesis scratch files."),
            ("ui_audit", "OBSOLETE_BUILD", True, "NONE", "ARCHIVE_OR_PRUNE", "Historical headless browser UI audit screenshots."),
            ("v42_staging_test", "OBSOLETE_BUILD", True, "NONE", "PRUNE_TEST_SCRATCH", "Completed V4.2 staging test scratch DBs."),
            ("v2-wheel-cache", "SAFE_REBUILDABLE", True, "NONE", "PRUNE_CACHE", "Cached Python wheels."),
            ("v2-audio-tools", "SAFE_REBUILDABLE", True, "NONE", "PRUNE_IF_NOT_REBUILDING_AUDIO", "Downloaded audio processing tools cache."),
            ("oss_candidates", "OBSOLETE_BUILD", True, "NONE", "ARCHIVE_OR_PRUNE", "Evaluated OSS game candidate downloads (5 games already vendored in web_portal/games)."),
            ("private-audio-v2", "ARCHIVE_REQUIRED", False, "Verify audio provenance before cleanup", "ARCHIVE_BEFORE_PRUNE", "Raw/private audio staging cache; verify before removal."),
            ("master-backups", "ARCHIVE_REQUIRED", True, "NONE", "ARCHIVE_COLD_OR_PRUNE", "Historical master backup cache inside .cache."),
            ("gutenberg_texts", "SAFE_REBUILDABLE", True, "NONE (ingested into omni_english.db)", "PRUNE_OR_ARCHIVE", "Downloaded public-domain Gutenberg source texts already ingested into DB."),
            ("lexical_sources", "SAFE_REBUILDABLE", True, "NONE (ingested into vocab_vi_overlay.sqlite)", "PRUNE_OR_ARCHIVE", "Lexical source downloads already compiled into SQLite."),
        ]:
            sp = cache_dir / sub_name
            if sp.exists():
                cache_handled.append(sp)
                ultra_explicit_children.append(sp)
                if sp.is_file():
                    fc, sz = (1, sp.stat().st_size)
                    itype = "file"
                else:
                    fc, sz = _measure_dir_stats(sp)
                    itype = "dir"
                add_row(
                    "E:\\Zopalish_ULTRA", sp, itype, cls, fc, sz, rec,
                    dependency_blocker=blocker, recommended_action=action, notes=note,
                )
        # Remainder of .cache
        fc, sz = _measure_dir_stats(cache_dir, exclude_prefixes=tuple(cache_handled))
        if fc > 0:
            ultra_explicit_children.append(cache_dir)
            # Mark remainder specifically by adding .cache_remainder note while excluding handled
            add_row(
                "E:\\Zopalish_ULTRA", cache_dir, "dir_remainder", "SAFE_REBUILDABLE", fc, sz, True,
                recommended_action="PRUNE_SCRATCH_LOGS",
                notes="Remaining JSON audit outputs and scratch files in .cache (excluding handled subdirectories).",
            )

    # 1e. data/backups, backups/, Zopalish_Cloud/backups, Zopalish_Database_v05, Zopalish_v09, incoming_resources, references
    data_backups = ultra / "data" / "backups"
    if data_backups.is_dir():
        ultra_explicit_children.append(data_backups)
        pre_overhaul = data_backups / "pre_overhaul_20261205"
        if pre_overhaul.is_dir():
            fc, sz = _measure_dir_stats(pre_overhaul)
            add_row(
                "E:\\Zopalish_ULTRA", pre_overhaul, "dir", "ARCHIVE_REQUIRED", fc, sz, False,
                recommended_action="KEEP_PRE_OVERHAUL_ROLLBACK",
                notes="Pre-overhaul 2026-12-05 DB rollback snapshots.",
            )
        fc, sz = _measure_dir_stats(data_backups, exclude_prefixes=(pre_overhaul,))
        if fc > 0:
            add_row(
                "E:\\Zopalish_ULTRA", data_backups, "dir_remainder", "ARCHIVE_REQUIRED", fc, sz, True,
                recommended_action="ARCHIVE_COLD_AND_PRUNE_OLDER_SNAPSHOTS",
                notes="Older pre-v58 / pre-stories SQLite snapshots in data/backups (keep pre_overhaul_20261205/).",
            )

    for rel, cls, rec, blocker, action, note in [
        ("backups", "ARCHIVE_REQUIRED", True, "NONE", "ARCHIVE_COLD_OR_PRUNE", "Pre-v0.5 omni_english_pre_v05.db snapshot."),
        ("Zopalish_Cloud/backups", "ARCHIVE_REQUIRED", True, "NONE (keep newest dryrun zip)", "KEEP_LATEST_PRUNE_OLDER", "Local dry-run ZIPs from backup_and_migration_dryrun.py."),
        ("Zopalish_Database_v05", "ARCHIVE_REQUIRED", True, "scripts/migrate_v05_catalog.py (already migrated into DB)", "ARCHIVE_COLD_AFTER_VERIFY", "Original v0.5 source catalog pack; integrated into data/*.sqlite."),
        ("Zopalish_v09", "ARCHIVE_REQUIRED", True, "NONE (historical v0.9 dataset)", "ARCHIVE_COLD_OR_PRUNE", "Historical v0.9 staging assets & migrations."),
        ("incoming_resources", "ARCHIVE_REQUIRED", True, "NONE (.dockerignore excluded)", "ARCHIVE_COLD_OR_PRUNE", "Staged incoming media/raw imports."),
        (".git", "PROTECTED", False, "Git repository history & release/soft-aurora-zopa branch", "KEEP_PROTECTED", "Git object store and refs; never delete."),
        ("data", "DEPENDENCY_REQUIRED", False, "backend/server.py + Dockerfile (6 core SQLite DBs)", "KEEP", "Active runtime SQLite databases and data assets (excluding data/backups)."),
        ("backend", "DEPENDENCY_REQUIRED", False, "Active FastAPI backend", "KEEP", "Primary backend Python codebase."),
        ("web_portal", "DEPENDENCY_REQUIRED", False, "Active portal assets, vendored games & legacy portal", "KEEP", "Bundled into Docker image."),
        ("frontend_next", "DEPENDENCY_REQUIRED", False, "React/Vite source (excluding node_modules & dist)", "KEEP", "Active frontend source tree."),
    ]:
        p = ultra / rel
        if p.exists():
            excl = (data_backups,) if rel == "data" else tuple(u for u in ultra_explicit_children if p in u.parents)
            ultra_explicit_children.append(p)
            fc, sz = _measure_dir_stats(p, exclude_prefixes=excl)
            add_row(
                "E:\\Zopalish_ULTRA", p, "dir", cls, fc, sz, rec,
                dependency_blocker=blocker, recommended_action=action, notes=note,
            )

    # __pycache__ inside ULTRA (excluding already excluded trees)
    pycache_fc = 0
    pycache_sz = 0
    excl_set = {p.resolve() for p in ultra_explicit_children}
    for root_dir, dirs, files in os.walk(ultra):
        rp = Path(root_dir).resolve()
        if any(rp == e or e in rp.parents for e in excl_set):
            dirs[:] = []
            continue
        if Path(root_dir).name == "__pycache__":
            for f in files:
                try:
                    pycache_fc += 1
                    pycache_sz += (Path(root_dir) / f).stat().st_size
                except OSError:
                    pass
            dirs[:] = []
    if pycache_fc > 0:
        add_row(
            "E:\\Zopalish_ULTRA", ultra / "**" / "__pycache__", "virtual_group", "SAFE_REBUILDABLE",
            pycache_fc, pycache_sz, True,
            recommended_action="PRUNE_PYCACHE",
            notes="Python bytecode __pycache__ folders in remaining ULTRA directories.",
        )

    # Remaining E:\Zopalish_ULTRA root files, scripts, docs, references, .agents, .idea
    fc, sz = _measure_dir_stats(ultra, exclude_prefixes=tuple(ultra_explicit_children))
    fc = max(0, fc - pycache_fc)
    sz = max(0, sz - pycache_sz)
    add_row(
        "E:\\Zopalish_ULTRA", ultra, "dir_remainder", "DEPENDENCY_REQUIRED", fc, sz, False,
        dependency_blocker="Root config, scripts/, docs/, references/, Docker/Render configs",
        recommended_action="KEEP",
        notes="Remaining active ULTRA workspace files (scripts, docs, references, root configs).",
    )

    # ------------------------------------------------------------------
    # SCOPE 2: E:\Zopalish_ULTRA_Backups
    # ------------------------------------------------------------------
    ext_backups = Path(r"E:\Zopalish_ULTRA_Backups")
    if ext_backups.is_dir():
        zips = sorted(ext_backups.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        checkpoints = [z for z in zips if z.name.startswith("checkpoint_")]
        keep_set = {str(z) for z in checkpoints[:3]}
        handled_ext: list[Path] = []
        keep_fc, keep_sz = 0, 0
        old_fc, old_sz = 0, 0
        for z in zips:
            handled_ext.append(z)
            sz = z.stat().st_size
            if str(z) in keep_set:
                keep_fc += 1
                keep_sz += sz
            else:
                old_fc += 1
                old_sz += sz
        if keep_fc > 0:
            add_row(
                "E:\\Zopalish_ULTRA_Backups", ext_backups, "latest_3_checkpoints", "ARCHIVE_REQUIRED",
                keep_fc, keep_sz, False,
                dependency_blocker="Latest 3 release recovery checkpoints (keep local)",
                recommended_action="KEEP_LATEST_3_CHECKPOINTS",
                notes="Newest 3 checkpoints including post_outage_placement_roadmap_rc, zopa_living_world_rc, liquid_glass_release_rc.",
            )
        if old_fc > 0:
            add_row(
                "E:\\Zopalish_ULTRA_Backups", ext_backups, "older_checkpoints_and_handoffs", "ARCHIVE_REQUIRED",
                old_fc, old_sz, True,
                recommended_action="ARCHIVE_COLD_OR_PRUNE_SUPERSEDED",
                notes=f"{old_fc} older historical checkpoint/handoff ZIPs superseded by newer checkpoints.",
            )
        rem_fc, rem_sz = _measure_dir_stats(ext_backups, exclude_prefixes=tuple(handled_ext))
        if rem_fc > 0:
            add_row(
                "E:\\Zopalish_ULTRA_Backups", ext_backups, "dir_remainder", "UNKNOWN",
                rem_fc, rem_sz, False,
                recommended_action="INSPECT_REMAINDER",
                notes="Non-ZIP files in E:\\Zopalish_ULTRA_Backups.",
            )

    # ------------------------------------------------------------------
    # SCOPE 3: E:\Zopalish_CODEX (legacy pre-ULTRA snapshot)
    # ------------------------------------------------------------------
    codex = Path(r"E:\Zopalish_CODEX")
    if codex.is_dir():
        codex_cache = codex / ".cache"
        codex_git = codex / ".git"
        handled_c: list[Path] = []
        if codex_cache.is_dir():
            handled_c.append(codex_cache)
            fc, sz = _measure_dir_stats(codex_cache)
            add_row(
                "E:\\Zopalish_CODEX", codex_cache, "dir", "SAFE_REBUILDABLE", fc, sz, True,
                recommended_action="PRUNE_LEGACY_CACHE",
                notes="Legacy .cache inside superseded E:\\Zopalish_CODEX workspace.",
            )
        if codex_git.is_dir():
            handled_c.append(codex_git)
            fc, sz = _measure_dir_stats(codex_git)
            add_row(
                "E:\\Zopalish_CODEX", codex_git, "dir", "ARCHIVE_REQUIRED", fc, sz, False,
                recommended_action="ARCHIVE_BEFORE_REMOVING_CODEX",
                notes="Legacy .git history of E:\\Zopalish_CODEX.",
            )
        fc, sz = _measure_dir_stats(codex, exclude_prefixes=tuple(handled_c))
        add_row(
            "E:\\Zopalish_CODEX", codex, "dir_remainder", "OBSOLETE_BUILD", fc, sz, True,
            dependency_blocker="NONE for E:\\Zopalish_ULTRA (codex START_ZOPALISH.bat only reads OmniEnglish_AI\\.venv)",
            recommended_action="ARCHIVE_THEN_PRUNE_SUPERSEDED_WORKSPACE",
            notes="Superseded Codex workspace; verify no unmerged changes before archiving/removing.",
        )

    # ------------------------------------------------------------------
    # SCOPE 4: E:\OmniEnglish_AI (contains critical shared .venv + .env!)
    # ------------------------------------------------------------------
    omni = Path(r"E:\OmniEnglish_AI")
    if omni.is_dir():
        omni_handled: list[Path] = []
        for sub, cls, rec, blocker, action, note in [
            (".venv", "DEPENDENCY_REQUIRED", False, "CRITICAL: Used by E:\\Zopalish_ULTRA\\START_ZOPALISH.bat, start_preview_8089.ps1, and all Python CLI tasks", "DO_NOT_DELETE", "Active shared Python 3.12 virtual environment for Zopalish_ULTRA."),
            (".gradle_cache", "SAFE_REBUILDABLE", True, "Optional GRADLE_USER_HOME referenced in android_app/README_ANDROID.md", "PRUNE_ONLY_IF_GRADLED_ELSEWHERE", "Legacy Gradle cache on E:\\; current build also uses C:\\Users\\ASUS\\.gradle."),
            (".git", "ARCHIVE_REQUIRED", False, "Historical OmniEnglish_AI git repo", "ARCHIVE_IF_RETIRING_OMNI", "Git object store for legacy OmniEnglish_AI."),
            (".env", "PROTECTED", False, "Contains sensitive environment configuration", "KEEP_PROTECTED_NEVER_EXPOSED", "Protected .env file; never read or expose."),
            ("__pycache__", "SAFE_REBUILDABLE", True, "NONE", "PRUNE_PYCACHE", "Root Python bytecode cache."),
            ("backups", "ARCHIVE_REQUIRED", True, "NONE", "ARCHIVE_COLD_OR_PRUNE", "Legacy OmniEnglish_AI backups."),
        ]:
            sp = omni / sub
            if sp.exists():
                omni_handled.append(sp)
                if sp.is_file():
                    fc, sz = (1, sp.stat().st_size)
                    itype = "file"
                else:
                    fc, sz = _measure_dir_stats(sp)
                    itype = "dir"
                add_row(
                    "E:\\OmniEnglish_AI", sp, itype, cls, fc, sz, rec,
                    dependency_blocker=blocker, recommended_action=action, notes=note,
                )
        fc, sz = _measure_dir_stats(omni, exclude_prefixes=tuple(omni_handled))
        add_row(
            "E:\\OmniEnglish_AI", omni, "dir_remainder", "OBSOLETE_BUILD", fc, sz, True,
            dependency_blocker="v21_mega_content_builder.py (offline seeder only) references OmniEnglish_AI\\data\\omni_english.db",
            recommended_action="ARCHIVE_LEGACY_APP_KEEP_VENV_AND_ENV",
            notes="Legacy OmniEnglish_AI source/data/android_app superseded by E:\\Zopalish_ULTRA; MUST preserve .venv and .env.",
        )

    # ------------------------------------------------------------------
    # SCOPE 5: E:\Zopalish_Patches
    # ------------------------------------------------------------------
    patches = Path(r"E:\Zopalish_Patches")
    if patches.is_dir():
        fc, sz = _measure_dir_stats(patches)
        add_row(
            "E:\\Zopalish_Patches", patches, "dir", "OBSOLETE_BUILD", fc, sz, True,
            recommended_action="ARCHIVE_OR_PRUNE_APPLIED_PATCHES",
            notes="Unpacked Zopalish_MASTER_Upgrade_R1 patch files already integrated into ULTRA.",
        )

    # ------------------------------------------------------------------
    # SCOPE 6: Sibling Zopalish_* directories & root Zopalish_*.zip on E:\
    # ------------------------------------------------------------------
    for sdir, cls, rec, action, note in [
        (Path(r"E:\Zopalish_Codex_Handoff"), "ARCHIVE_REQUIRED", True, "ARCHIVE_COLD_OR_PRUNE", "Handoff staging snapshots & full backup zip."),
        (Path(r"E:\Zopalish_FINAL_Implementation_Kit"), "ARCHIVE_REQUIRED", True, "ARCHIVE_COLD_OR_PRUNE", "Unpacked implementation kit references & motion catalogs."),
        (Path(r"E:\Zopalish_Source_For_ChatGPT"), "OBSOLETE_BUILD", True, "PRUNE_SOURCE_MIRROR", "Exported 2026-12-04 11:50 source snapshot created for ChatGPT review; superseded by live E:\\Zopalish_ULTRA."),
    ]:
        if sdir.is_dir():
            fc, sz = _measure_dir_stats(sdir)
            add_row(
                "E:\\Sibling_Zopalish", sdir, "dir", cls, fc, sz, rec,
                recommended_action=action, notes=note,
            )

    # Protected directory — NEVER traversed
    add_row(
        "E:\\Sibling_Zopalish", PROTECTED_ROOT_PATH, "dir", "PROTECTED", 0, 0, False,
        dependency_blocker="Owner private secrets vault",
        recommended_action="DO_NOT_TOUCH_OR_SCAN",
        notes="Explicitly protected; never traversed, stat-ed internally, or hashed.",
    )

    for z in SIBLING_ZOPALISH_ZIPS:
        if z.is_file():
            sz = z.stat().st_size
            dup = dup_lookup.get(str(z))
            add_row(
                "E:\\Sibling_Zopalish", z, "file",
                "EXACT_DUPLICATE" if dup else "ARCHIVE_REQUIRED",
                1, sz, True,
                sha256=dup[0] if dup else _sha256_file(z),
                duplicate_of=dup[1] if dup else "",
                recommended_action="ARCHIVE_COLD_OR_PRUNE",
                notes="Root Zopalish reference/kit/upgrade ZIP archive on E:\\.",
            )

    # Summaries by classification and scope
    by_class: dict[str, dict[str, Any]] = {
        c: {"file_count": 0, "size_bytes": 0, "recoverable_bytes": 0, "row_count": 0}
        for c in VALID_CLASSIFICATIONS
    }
    by_scope: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"file_count": 0, "size_bytes": 0, "recoverable_bytes": 0}
    )

    for r in rows:
        c = r["classification"]
        by_class[c]["file_count"] += r["file_count"]
        by_class[c]["size_bytes"] += r["size_bytes"]
        by_class[c]["recoverable_bytes"] += r["recoverable_bytes"]
        by_class[c]["row_count"] += 1

        sc = r["root_scope"]
        by_scope[sc]["file_count"] += r["file_count"]
        by_scope[sc]["size_bytes"] += r["size_bytes"]
        by_scope[sc]["recoverable_bytes"] += r["recoverable_bytes"]

    total_files = sum(r["file_count"] for r in rows)
    total_bytes = sum(r["size_bytes"] for r in rows)
    total_recoverable_bytes = sum(r["recoverable_bytes"] for r in rows)
    safe_immediate_bytes = (
        by_class["SAFE_REBUILDABLE"]["recoverable_bytes"]
        + by_class["EXACT_DUPLICATE"]["recoverable_bytes"]
    )

    summary = {
        "total_audited_files": total_files,
        "total_audited_bytes": total_bytes,
        "total_audited_mb": _fmt_mb(total_bytes),
        "total_audited_gb": _fmt_gb(total_bytes),
        "total_recoverable_bytes": total_recoverable_bytes,
        "total_recoverable_mb": _fmt_mb(total_recoverable_bytes),
        "total_recoverable_gb": _fmt_gb(total_recoverable_bytes),
        "safe_immediate_recoverable_bytes": safe_immediate_bytes,
        "safe_immediate_recoverable_mb": _fmt_mb(safe_immediate_bytes),
        "safe_immediate_recoverable_gb": _fmt_gb(safe_immediate_bytes),
        "by_classification": {
            k: {
                **v,
                "size_mb": _fmt_mb(v["size_bytes"]),
                "size_gb": _fmt_gb(v["size_bytes"]),
                "recoverable_mb": _fmt_mb(v["recoverable_bytes"]),
                "recoverable_gb": _fmt_gb(v["recoverable_bytes"]),
            }
            for k, v in by_class.items()
        },
        "by_scope": {
            k: {
                **v,
                "size_mb": _fmt_mb(v["size_bytes"]),
                "size_gb": _fmt_gb(v["size_bytes"]),
                "recoverable_mb": _fmt_mb(v["recoverable_bytes"]),
                "recoverable_gb": _fmt_gb(v["recoverable_bytes"]),
            }
            for k, v in by_scope.items()
        },
    }
    return rows, summary


def _render_report_md(
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    dep_graph: dict[str, Any],
    archive_manifest: dict[str, Any],
    dup_groups: list[dict[str, Any]],
) -> str:
    now_iso = dep_graph["generated_at_utc"]
    by_cls = summary["by_classification"]
    by_scope = summary["by_scope"]

    lines: list[str] = [
        "# Zopalish ULTRA — E:\\ Scoped Storage Cleanup Dry-Run Report",
        "",
        f"- **Generated (UTC):** `{now_iso}`",
        "- **Audit Script:** [`scripts/audit_e_drive_storage_dryrun.py`](file:///E:/Zopalish_ULTRA/scripts/audit_e_drive_storage_dryrun.py)",
        "- **Execution Mode:** **100% READ-ONLY DRY-RUN** (zero files deleted, moved, or mutated on audited paths)",
        "- **Scoped Targets:** `E:\\Zopalish_ULTRA`, `E:\\Zopalish_ULTRA_Backups`, `E:\\Zopalish_CODEX`, `E:\\OmniEnglish_AI`, `E:\\Zopalish_Patches`, plus sibling `E:\\Zopalish_*` directories and root `E:\\Zopalish_*.zip` archives (unrelated personal folders excluded).",
        "- **Protected Exclusion:** `E:\\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE` recorded solely as `PROTECTED` (never traversed, hashed, or read); `.env` / `*.key` contents never read or exposed.",
        "",
        "---",
        "",
        "## 1. Consolidated Measured Totals & Recoverable Space",
        "",
        "| Metric | Files | Bytes | MB | GB |",
        "|---|---:|---:|---:|---:|",
        f"| **Total Audited Scoped Storage** | `{summary['total_audited_files']:,}` | `{summary['total_audited_bytes']:,}` | `{summary['total_audited_mb']:,.2f}` | `{summary['total_audited_gb']:.4f}` |",
        f"| **Immediate Safe Recoverable (`SAFE_REBUILDABLE` + `EXACT_DUPLICATE`)** | `{by_cls['SAFE_REBUILDABLE']['file_count'] + by_cls['EXACT_DUPLICATE']['file_count']:,}` | `{summary['safe_immediate_recoverable_bytes']:,}` | `{summary['safe_immediate_recoverable_mb']:,.2f}` | `{summary['safe_immediate_recoverable_gb']:.4f}` |",
        f"| **Total Potential Recoverable (Incl. `OBSOLETE_BUILD` + Cold-Archivable `ARCHIVE_REQUIRED`)** | `—` | `{summary['total_recoverable_bytes']:,}` | `{summary['total_recoverable_mb']:,.2f}` | `{summary['total_recoverable_gb']:.4f}` |",
        "",
        "### Breakdown by Classification",
        "",
        "| Classification | Plan Rows | Files | Measured Bytes | Measured MB | Measured GB | Recoverable MB |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for cls in VALID_CLASSIFICATIONS:
        d = by_cls[cls]
        lines.append(
            f"| `{cls}` | `{d['row_count']}` | `{d['file_count']:,}` | `{d['size_bytes']:,}` | `{d['size_mb']:,.2f}` | `{d['size_gb']:.4f}` | `{d['recoverable_mb']:,.2f}` |"
        )

    lines.extend([
        "",
        "### Breakdown by Root Scope",
        "",
        "| Scope | Files | Measured Bytes | Measured MB | Measured GB | Recoverable MB |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for sc, d in by_scope.items():
        lines.append(
            f"| `{sc}` | `{d['file_count']:,}` | `{d['size_bytes']:,}` | `{d['size_mb']:,.2f}` | `{d['size_gb']:.4f}` | `{d['recoverable_mb']:,.2f}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Critical Hidden Dependencies (DO NOT BREAK)",
        "",
        "Mapped in [`docs/STORAGE_DEPENDENCY_GRAPH.json`](file:///E:/Zopalish_ULTRA/docs/STORAGE_DEPENDENCY_GRAPH.json):",
        "",
        "| Dependency Target | Classification | Measured Size | Dependents | Impact if Deleted |",
        "|---|---|---:|---|---|",
    ])
    for dep in dep_graph["critical_hidden_dependencies"]:
        sz_label = f"`{dep['size_mb']:,.2f} MB`" if "size_mb" in dep else "See plan"
        deps_str = "; ".join(f"`{x}`" for x in dep["dependents"][:3])
        lines.append(
            f"| `{dep['target_path']}` | `{dep['classification']}` | {sz_label} | {deps_str} | {dep['impact_if_deleted']} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Exact Byte-for-Byte Duplicate Findings (Verified SHA-256)",
        "",
        f"- **Duplicate Groups Detected:** `{len(dup_groups)}`",
        f"- **Total Redundant Duplicate Bytes:** `{sum(g['wasted_bytes'] for g in dup_groups):,}` bytes (`{_fmt_mb(sum(g['wasted_bytes'] for g in dup_groups)):,.2f}` MB)",
        "",
        "| SHA-256 (Prefix) | Size (Bytes) | Copies | Wasted MB | Canonical Keep Path | Redundant Copy Sample |",
        "|---|---:|---:|---:|---|---|",
    ])
    for g in dup_groups[:20]:
        redundant = [f["path"] for f in g["files"] if f["path"] != g["canonical_path"]]
        sample = redundant[0] if redundant else ""
        if len(redundant) > 1:
            sample += f" (+{len(redundant) - 1} more)"
        lines.append(
            f"| `{g['sha256'][:16]}...` | `{g['size_bytes']:,}` | `{g['copy_count']}` | `{_fmt_mb(g['wasted_bytes']):,.2f}` | `{g['canonical_path']}` | `{sample}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 4. Archive & Checkpoint Inventory Summary",
        "",
        f"Full inventory with SHA-256 checksums saved in [`docs/ARCHIVE_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/ARCHIVE_MANIFEST.json):",
        f"- **Total Tracked Archives/Snapshots:** `{archive_manifest['total_archive_files']}` files (`{archive_manifest['total_archive_mb']:,.2f}` MB / `{archive_manifest['total_archive_gb']:.4f}` GB)",
        f"- **Recommended Keep-Local (`KEEP_LATEST` + `KEEP_PRE_OVERHAUL`):** `{archive_manifest['keep_recommended_mb']:,.2f}` MB",
        f"- **Cold-Archive / Prune Candidates:** `{archive_manifest['archive_or_prune_candidate_mb']:,.2f}` MB (`{archive_manifest['archive_or_prune_candidate_gb']:.4f}` GB)",
        "",
        "---",
        "",
        "## 5. Top Cleanup Candidates (`docs/STORAGE_CLEANUP_PLAN.csv`)",
        "",
        "| ID | Scope | Path | Classification | Size (MB) | Recoverable (MB) | Recommended Action |",
        "|---|---|---|---|---:|---:|---|",
    ])
    top_rec = sorted([r for r in rows if r["recoverable_bytes"] > 0], key=lambda x: x["recoverable_bytes"], reverse=True)[:20]
    for r in top_rec:
        lines.append(
            f"| `{r['item_id']}` | `{r['root_scope']}` | `{r['path']}` | `{r['classification']}` | `{r['size_mb']:,.2f}` | `{r['recoverable_mb']:,.2f}` | `{r['recommended_action']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    dup_groups = _collect_all_hash_candidates()
    dep_graph = _build_dependency_graph()
    archive_manifest = _build_archive_manifest(dup_groups)
    rows, summary = _build_cleanup_plan_rows(dup_groups)
    report_md = _render_report_md(summary, rows, dep_graph, archive_manifest, dup_groups)

    # Write CSV
    fieldnames = [
        "item_id", "root_scope", "path", "item_type", "classification",
        "file_count", "size_bytes", "size_mb", "size_gb",
        "recoverable_bytes", "recoverable_mb", "sha256", "duplicate_of",
        "dependency_blocker", "recommended_action", "notes",
    ]
    with PLAN_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    DEP_GRAPH_JSON_PATH.write_text(json.dumps(dep_graph, indent=2, ensure_ascii=False), encoding="utf-8")
    ARCHIVE_MANIFEST_JSON_PATH.write_text(json.dumps(archive_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD_PATH.write_text(report_md, encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "read_only": True,
        "total_audited_files": summary["total_audited_files"],
        "total_audited_bytes": summary["total_audited_bytes"],
        "total_audited_gb": summary["total_audited_gb"],
        "safe_immediate_recoverable_mb": summary["safe_immediate_recoverable_mb"],
        "safe_immediate_recoverable_gb": summary["safe_immediate_recoverable_gb"],
        "total_recoverable_mb": summary["total_recoverable_mb"],
        "total_recoverable_gb": summary["total_recoverable_gb"],
        "duplicate_groups": len(dup_groups),
        "archives_inventoried": archive_manifest["total_archive_files"],
        "artifacts": [
            str(REPORT_MD_PATH),
            str(PLAN_CSV_PATH),
            str(DEP_GRAPH_JSON_PATH),
            str(ARCHIVE_MANIFEST_JSON_PATH),
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
