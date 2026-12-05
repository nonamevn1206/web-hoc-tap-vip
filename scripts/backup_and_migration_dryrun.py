"""
Zopalish V5.0 — Cloud-Ready Local Backup & Migration Dry-Run.

Performs:
  1. Consistent SQLite `.backup()` snapshots of all 6 databases into `Zopalish_Cloud/backups/dryrun_<ts>/`
  2. SHA-256 verification manifest in `Zopalish_Cloud/manifests/backup_manifest_latest.json`
  3. Local compressed ZIP bundle & full round-trip restore + `PRAGMA quick_check` test
  4. GoogleDriveStorageProvider lock assertion (`ZOPALISH_GDRIVE_AUTHORIZED` defaults false)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
sys.path.insert(0, str(ROOT / "backend"))

from storage_provider import GoogleDriveStorageProvider, LocalStorageProvider  # noqa: E402

DBS = [
    ROOT / "data" / "omni_english.db",
    ROOT / "data" / "ultra_curriculum.sqlite",
    ROOT / "data" / "ultra_exam_bank.sqlite",
    ROOT / "data" / "aptis_practice.sqlite",
    ROOT / "data" / "resource_registry.sqlite",
    ROOT / "data" / "vocab_vi_overlay.sqlite",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    provider = LocalStorageProvider(ROOT / "Zopalish_Cloud")
    # Ensure GoogleDriveStorageProvider refuses unauthorized access
    gd = GoogleDriveStorageProvider()
    gd_blocked = False
    try:
        gd.list_files("databases")
    except PermissionError:
        gd_blocked = True
    assert gd_blocked, "GoogleDriveStorageProvider MUST block unauthorized calls!"

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    stage_dir = provider.root / "backups" / f"dryrun_{ts}"
    stage_dir.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []
    for db_path in DBS:
        if not db_path.exists():
            continue
        snap_path = stage_dir / db_path.name
        src = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        dst = sqlite3.connect(str(snap_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        entries.append({
            "db_name": db_path.name,
            "source_bytes": db_path.stat().st_size,
            "snapshot_bytes": snap_path.stat().st_size,
            "sha256": _sha256(snap_path),
            "relative_path": f"backups/dryrun_{ts}/{db_path.name}",
        })

    zip_path = provider.root / "backups" / f"zopalish_v50_dryrun_{ts}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for e in entries:
            p = provider.root / e["relative_path"]
            zf.write(p, arcname=p.name)

    # Round-trip restore verification into isolated temp dir
    restore_ok = 0
    with tempfile.TemporaryDirectory() as tmpd:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmpd)
        for e in entries:
            restored = Path(tmpd) / e["db_name"]
            assert restored.exists(), f"Missing restored {e['db_name']}"
            assert _sha256(restored) == e["sha256"], f"SHA-256 mismatch on {e['db_name']}"
            c = sqlite3.connect(f"file:{restored.as_posix()}?mode=ro", uri=True)
            chk = c.execute("PRAGMA quick_check").fetchone()[0]
            c.close()
            assert str(chk).lower() == "ok", f"quick_check failed on {e['db_name']}: {chk}"
            restore_ok += 1

    # Clean uncompressed snapshot directory to save disk space, keep latest zip & manifest
    shutil.rmtree(stage_dir, ignore_errors=True)

    manifest = {
        "generated_at": datetime.now().isoformat(),
        "provider": "local",
        "gdrive_authorized": False,
        "gdrive_blocked_verified": gd_blocked,
        "archive": zip_path.name,
        "archive_bytes": zip_path.stat().st_size,
        "archive_sha256": _sha256(zip_path),
        "databases_verified": restore_ok,
        "entries": entries,
    }
    manifest_file = provider.root / "manifests" / "backup_manifest_latest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({
        "ok": restore_ok == len(entries) and gd_blocked,
        "databases_verified": restore_ok,
        "archive": str(zip_path),
        "archive_bytes": zip_path.stat().st_size,
        "gdrive_blocked": gd_blocked,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
