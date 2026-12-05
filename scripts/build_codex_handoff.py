"""Build final secret-free portable Codex handoff archive in E:/Zopalish_ULTRA_Backups."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import zipfile

ROOT = Path(r"E:\Zopalish_ULTRA")
BACKUPS_DIR = Path(r"E:\Zopalish_ULTRA_Backups")

EXCLUDE_DIRS = {
    ".git", ".venv", "__pycache__", ".cache", "node_modules", ".pytest_cache",
    "build", ".gradle", "captures",
}
EXCLUDE_NAMES = {".env", ".env.local", ".env.production", "service-account.json"}


def should_include(path: Path) -> bool:
    for part in path.relative_to(ROOT).parts:
        if part in EXCLUDE_DIRS:
            return False
    if path.name in EXCLUDE_NAMES or path.suffix in (".pyc", ".pyo", ".tmp", ".log"):
        return False
    # Keep incoming_resources completely excluded from distributable handoff
    if "incoming_resources" in path.relative_to(ROOT).parts:
        return False
    return True


def main() -> int:
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_zip = BACKUPS_DIR / f"Zopalish_ULTRA_Codex_Handoff_{ts}.zip"

    files = [p for p in ROOT.rglob("*") if p.is_file() and should_include(p)]
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in files:
            rel = f.relative_to(ROOT)
            zf.write(f, arcname=str(Path("Zopalish_ULTRA") / rel))

    with zipfile.ZipFile(out_zip, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt entry in handoff zip: {bad}")

    size_mb = round(out_zip.stat().st_size / (1024 * 1024), 2)
    print(json.dumps({
        "handoff_zip": str(out_zip),
        "files_archived": len(files),
        "size_mb": size_mb,
        "integrity_testzip": "ok",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
