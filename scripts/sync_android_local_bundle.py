"""Sync compact local-first SPA shell & lightweight interactive assets into Android assets/zopa_bundle/.

Allows Android WebView cold startup to render Zopalish UI instantaneously (< 2s) offline or
while the remote cloud instance wakes up, while keeping APK size lean by excluding large optional
multi-megabyte games (hellshard, hexgl, server-survival, retro-highway, infernal-ascent, etc.).
"""
from __future__ import annotations

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "frontend_next" / "dist"
BUNDLE_DIR = PROJECT_ROOT / "android_app" / "app" / "src" / "main" / "assets" / "zopa_bundle"

STATIC_ROOT_FILES = ("index.html", "manifest.json", "sw.js")
CORE_DIRS = (
    "app-assets",
    "assets/brand",
    "assets/zopa/v25_6",
)
CORE_SINGLE_ASSETS = (
    "assets/zopa/zopa_dolphin_3d.glb",
    "games/NEW_GAME_MANIFEST.json",
    "games/zopa-v25-bridge.js",
)
COMPACT_GAMES = (
    "zopa-sky-voyage",
    "zopa-wordle-quest",
    "zopa-match3-reef",
    "zopa-bubble-words",
    "t-rex-runner",
    "javascript-tetris",
)


def main() -> int:
    if not (DIST_DIR / "index.html").is_file():
        raise FileNotFoundError(f"Missing built frontend dist: {DIST_DIR / 'index.html'}")

    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)

    for rel in STATIC_ROOT_FILES:
        src = DIST_DIR / rel
        if src.is_file():
            shutil.copy2(src, BUNDLE_DIR / rel)

    for rel_dir in CORE_DIRS:
        src_dir = DIST_DIR / rel_dir
        if src_dir.is_dir():
            shutil.copytree(src_dir, BUNDLE_DIR / rel_dir, dirs_exist_ok=True)

    for rel in CORE_SINGLE_ASSETS:
        src = DIST_DIR / rel
        if src.is_file():
            dst = BUNDLE_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    for slug in COMPACT_GAMES:
        src_dir = DIST_DIR / "games" / slug
        if src_dir.is_dir():
            shutil.copytree(src_dir, BUNDLE_DIR / "games" / slug, dirs_exist_ok=True)

    files = [p for p in BUNDLE_DIR.rglob("*") if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in files)
    assert (BUNDLE_DIR / "index.html").is_file(), "zopa_bundle/index.html missing after sync!"
    print(f"Synced {len(files)} files ({total_bytes / (1024 * 1024):.2f} MB) -> {BUNDLE_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
