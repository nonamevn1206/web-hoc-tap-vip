"""Zopalish CI Frontend Performance Budget & Built Asset Gate."""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "frontend_next" / "dist"
INDEX_HTML = DIST_DIR / "index.html"

MAX_INITIAL_JS_GZIP_BYTES = 250 * 1024  # 256,000 B (strict 250 KiB cap)
FORBIDDEN_INITIAL_PRELOADS = ("vendor-three", "vendor-phaser", "vendor-ocr")
REQUIRED_BUILT_ASSETS = (
    DIST_DIR / "assets" / "brand" / "zopa-official-avatar.png",
    DIST_DIR / "assets" / "brand" / "zopa-official-cutout.png",
    DIST_DIR / "assets" / "brand" / "favicon.ico",
    DIST_DIR / "games" / "NEW_GAME_MANIFEST.json",
    DIST_DIR / "games" / "zopa-v25-bridge.js",
    DIST_DIR / "games" / "hellshard" / "index.html",
    DIST_DIR / "games" / "hellshard" / "cover.png",
    DIST_DIR / "games" / "infernal-ascent" / "index.html",
    DIST_DIR / "games" / "infernal-ascent" / "cover.png",
    DIST_DIR / "games" / "embervale" / "index.html",
    DIST_DIR / "games" / "embervale" / "cover.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_idle_wave.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_encouraging.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_thinking.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_celebrating.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_listening.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_speaking.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_comforting.png",
    DIST_DIR / "assets" / "zopa" / "v25_6" / "zopa_sleepy.png",
    DIST_DIR / "assets" / "zopa" / "zopa_dolphin_3d.glb",
    DIST_DIR / "assets" / "mascot" / "MASCOT_LICENSE_MANIFEST.json",
    DIST_DIR / "assets" / "music_vocals" / "schumann_heink_danny_boy_1917.ogg",
)
FORBIDDEN_BUILT_ASSETS = (
    DIST_DIR / "assets" / "zopa" / "glb" / "Dolphin.glb",
    DIST_DIR / "assets" / "mascot" / "RobotExpressive.glb",
    DIST_DIR / "assets" / "mascot" / "Fox.glb",
    DIST_DIR / "assets" / "mascot" / "ZopaAquaChibi.gltf",
    DIST_DIR / "assets" / "mascot" / "ZopaBubbleFish.gltf",
    DIST_DIR / "assets" / "mascot" / "ZopaChibiCat.gltf",
    DIST_DIR / "assets" / "mascot" / "ZopaChibiDragon.gltf",
    DIST_DIR / "assets" / "mascot" / "Atlas_Monsters.png",
    DIST_DIR / "assets" / "pixel_games",
    DIST_DIR / "games" / "neverwell-moor",
    DIST_DIR / "games" / "gothicvania-cemetery",
    DIST_DIR / "games" / "blob-knight",
    DIST_DIR / "games" / "memory-safari",
    DIST_DIR / "games" / "typeblaster",
    DIST_DIR / "games" / "typeemup",
    DIST_DIR / "games" / "word-sokoban",
    DIST_DIR / "games" / "GAME_LICENSE_MANIFEST.json",
)


def main() -> int:
    if not INDEX_HTML.exists():
        print(f"FAIL: Missing built HTML: {INDEX_HTML}", file=sys.stderr)
        return 1

    html = INDEX_HTML.read_text(encoding="utf-8")
    js_refs = sorted(
        set(
            re.findall(r'(?:src|href)=["\'](/app-assets/[^"\']+\.js)["\']', html)
        )
    )
    if not js_refs:
        print("FAIL: No /app-assets/*.js references found in dist/index.html", file=sys.stderr)
        return 1

    for ref in js_refs:
        for bad in FORBIDDEN_INITIAL_PRELOADS:
            if bad in ref:
                print(
                    f"FAIL: Heavy chunk '{bad}' preloaded on initial entry: {ref}",
                    file=sys.stderr,
                )
                return 1

    total_raw = 0
    total_gzip = 0
    chunks: list[dict[str, object]] = []
    for ref in js_refs:
        path = DIST_DIR / ref.lstrip("/")
        if not path.exists():
            print(f"FAIL: Referenced initial JS chunk missing on disk: {path}", file=sys.stderr)
            return 1
        data = path.read_bytes()
        gz = len(gzip.compress(data, compresslevel=9))
        total_raw += len(data)
        total_gzip += gz
        chunks.append({"file": path.name, "bytes": len(data), "gzip_bytes": gz})

    if total_gzip > MAX_INITIAL_JS_GZIP_BYTES:
        print(
            f"FAIL: Initial JS gzip {total_gzip} B exceeds budget {MAX_INITIAL_JS_GZIP_BYTES} B",
            file=sys.stderr,
        )
        return 1

    for asset in REQUIRED_BUILT_ASSETS:
        if not asset.exists() or asset.stat().st_size == 0:
            print(f"FAIL: Missing or empty required built asset: {asset}", file=sys.stderr)
            return 1

    for forbidden in FORBIDDEN_BUILT_ASSETS:
        if forbidden.exists():
            print(f"FAIL: Legacy forbidden asset present in dist: {forbidden}", file=sys.stderr)
            return 1

    print(
        json.dumps(
            {
                "ok": True,
                "initial_js_raw_bytes": total_raw,
                "initial_js_gzip_bytes": total_gzip,
                "budget_bytes": MAX_INITIAL_JS_GZIP_BYTES,
                "chunks": chunks,
                "required_assets_verified": len(REQUIRED_BUILT_ASSETS),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
