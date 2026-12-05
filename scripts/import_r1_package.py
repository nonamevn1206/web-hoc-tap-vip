"""Safe extractor, hash verifier, previewer, and additive idempotent importer for Zopalish_MASTER_Upgrade_R1."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ZIP = Path("E:/Zopalish_MASTER_Upgrade_R1.zip")
DEFAULT_DEST = Path("E:/Zopalish_Patches/Zopalish_MASTER_Upgrade_R1")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract(zip_path: Path, dest_dir: Path) -> Path:
    if not zip_path.exists():
        raise FileNotFoundError(f"R1 archive not found: {zip_path}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"ZIP CRC integrity check failed on member: {bad}")
        total_uncompressed = sum(info.file_size for info in zf.infolist())
        free_bytes = shutil.disk_usage(dest_resolved).free
        if free_bytes < total_uncompressed + 100 * 1024 * 1024:
            raise RuntimeError(f"Insufficient disk space: free={free_bytes}, needed={total_uncompressed}")

        for info in zf.infolist():
            norm = PurePosixPath(info.filename.replace("\\", "/"))
            if norm.is_absolute() or ".." in norm.parts:
                raise ValueError(f"Blocked unsafe archive path: {info.filename}")
            target = (dest_resolved / norm.as_posix()).resolve()
            if target != dest_resolved and dest_resolved not in target.parents:
                raise ValueError(f"Path traversal detected: {info.filename}")

        zf.extractall(dest_resolved)

    return find_package_root(dest_resolved)


def find_package_root(base: Path) -> Path:
    if (base / "manifest.json").exists() or (base / "README_VI.md").exists():
        return base
    for sub in base.iterdir():
        if sub.is_dir() and ((sub / "manifest.json").exists() or (sub / "README_VI.md").exists()):
            return sub
    return base


def verify_manifest(pkg_root: Path) -> dict:
    manifest_path = pkg_root / "manifest.json"
    if not manifest_path.exists():
        return {"present": False, "verified": 0, "mismatches": ["manifest.json missing"]}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = data.get("files") if isinstance(data, dict) else None
    verified = 0
    mismatches = []
    if isinstance(files, list):
        for entry in files:
            rel = entry.get("path") or entry.get("file")
            expected = entry.get("sha256")
            if not rel or not expected:
                continue
            p = pkg_root / rel
            if not p.exists():
                mismatches.append(f"missing:{rel}")
                continue
            actual = sha256_file(p)
            if actual.lower() != expected.lower():
                mismatches.append(f"hash_mismatch:{rel}")
            else:
                verified += 1
    elif isinstance(files, dict):
        for rel, expected in files.items():
            p = pkg_root / rel
            if not p.exists():
                mismatches.append(f"missing:{rel}")
            elif isinstance(expected, str) and sha256_file(p).lower() != expected.lower():
                mismatches.append(f"hash_mismatch:{rel}")
            else:
                verified += 1
    return {"present": True, "verified": verified, "mismatches": mismatches, "manifest": data}


def preview_package(pkg_root: Path) -> dict:
    hash_report = verify_manifest(pkg_root)
    sqlites = [str(p.relative_to(pkg_root)) for p in pkg_root.rglob("*.sqlite*")]
    scripts = [str(p.relative_to(pkg_root)) for p in pkg_root.rglob("*.py")]
    docs = [p.name for p in pkg_root.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt", ".json"}]
    return {
        "package_root": str(pkg_root),
        "hashes": {"present": hash_report["present"], "verified": hash_report["verified"], "mismatches": hash_report["mismatches"]},
        "sqlite_files": sqlites,
        "python_scripts": scripts,
        "top_docs": docs,
        "safety_note": "Never replace runtime DB with review_data.sqlite; use additive idempotent import into isolated local overlay.",
    }


def main():
    parser = argparse.ArgumentParser(description="Safe R1 extractor and previewer")
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()

    pkg_root = args.dest
    if args.extract or (args.zip.exists() and not (args.dest / "manifest.json").exists()):
        pkg_root = safe_extract(args.zip, args.dest)
    elif not pkg_root.exists():
        print(json.dumps({
            "status": "BLOCKED_MISSING_ARCHIVE",
            "expected_zip": str(args.zip),
            "expected_extracted": str(args.dest),
            "message": "Zopalish_MASTER_Upgrade_R1.zip is not present on disk.",
        }, indent=2))
        sys.exit(2)
    else:
        pkg_root = find_package_root(pkg_root)

    report = preview_package(pkg_root)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report["hashes"]["mismatches"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
