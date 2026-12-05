"""Create timestamped, non-overwriting recovery checkpoints in E:\\Zopalish_ULTRA_Backups."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BACKUPS_DIR = Path("E:/Zopalish_ULTRA_Backups")

EXCLUDE_TOP = {
    ".git",
    "incoming_resources",
    "backups",
    ".venv",
    "__pycache__",
    "node_modules",
}
EXCLUDE_REL_PREFIXES = (
    ".cache/private-audio-v2/objects",
    ".cache/v09/curriculum.db",
    ".cache/android",
    ".cache/gradle",
    ".cache/codex-checkpoints",
    ".cache/oss_candidates",
    "Zopalish_Cloud/backups",
    "data/omni_english.db",
    "android_app/.gradle",
    "android_app/app/build",
)
EXCLUDE_EXTS = {".pyc", ".pyo", ".tmp"}
EXCLUDE_NAMES = {".env", ".env.local", ".env.production", "users.db", "users.db-wal", "users.db-shm"}


def should_include(rel_posix: str, name: str) -> bool:
    if name in EXCLUDE_NAMES or name.startswith(".env."):
        return False
    if any(name.endswith(ext) for ext in EXCLUDE_EXTS):
        return False
    top = rel_posix.split("/", 1)[0]
    if top in EXCLUDE_TOP:
        return False
    for prefix in EXCLUDE_REL_PREFIXES:
        if rel_posix == prefix or rel_posix.startswith(prefix + "/"):
            return False
    if "__pycache__" in rel_posix.split("/") or "node_modules" in rel_posix.split("/"):
        return False
    return True


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_checkpoint(label: str) -> Path:
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label).strip("_") or "checkpoint"
    zip_path = BACKUPS_DIR / f"checkpoint_{ts}_{safe_label}.zip"
    if zip_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing backup: {zip_path}")

    manifest = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, dirnames, filenames in os.walk(ROOT):
            rel_dir = Path(dirpath).relative_to(ROOT)
            rel_dir_posix = rel_dir.as_posix() if str(rel_dir) != "." else ""
            dirnames[:] = [
                d for d in dirnames
                if should_include(f"{rel_dir_posix}/{d}" if rel_dir_posix else d, d)
            ]
            for fname in sorted(filenames):
                rel_posix = f"{rel_dir_posix}/{fname}" if rel_dir_posix else fname
                if not should_include(rel_posix, fname):
                    continue
                full_path = Path(dirpath) / fname
                zf.write(full_path, arcname=rel_posix)
                manifest.append({
                    "path": rel_posix,
                    "size": full_path.stat().st_size,
                    "sha256": sha256_file(full_path),
                })
        zf.writestr("CHECKPOINT_MANIFEST.json", json.dumps({
            "created_at": datetime.now().isoformat(),
            "label": safe_label,
            "file_count": len(manifest),
            "files": manifest,
        }, indent=2))

    bad = None
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
    if bad is not None:
        raise RuntimeError(f"ZIP CRC verification failed on {bad}")

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"Checkpoint created: {zip_path} ({len(manifest)} files, {size_mb:.2f} MB)")
    return zip_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create Zopalish ULTRA checkpoint ZIP")
    parser.add_argument("--label", default="milestone", help="Checkpoint label")
    args = parser.parse_args()
    create_checkpoint(args.label)
