"""Acquire, validate, and mirror CC0 1.0 Quaternius 3D GLB assets for Zopa's Underwater World.

Downloads verified binary `.glb` models from `trebeljahr/quaternius-showcase` (Quaternius CC0 packs),
validates `glTF` v2 binary headers and minimum byte sizes, computes SHA-256 digests,
copies identical binaries into both `frontend_next/public/assets/zopa/glb/` and
`web_portal/assets/zopa/glb/`, and writes `docs/ZOPA_ASSET_LICENSE_MANIFEST.json`.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import struct
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_GLB_DIR = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "zopa" / "glb"
WEB_PORTAL_GLB_DIR = PROJECT_ROOT / "web_portal" / "assets" / "zopa" / "glb"
MANIFEST_PATH = PROJECT_ROOT / "docs" / "ZOPA_ASSET_LICENSE_MANIFEST.json"

RAW_BASE = "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb"
GITHUB_CONTENTS_BASE = "https://api.github.com/repos/trebeljahr/quaternius-showcase/contents/public/glb"

ASSET_SPECS: list[dict[str, str]] = [
    # Fish & marine life (CC0 Quaternius Cute Fish Pack & Fish Pack)
    {"pack": "cute_fish_pack", "file": "Clownfish.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "BlueTang.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "ButterflyFish.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "YellowTang.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "MandarinFish.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "MoorishIdol.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "RoyalGramma.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "Puffer.glb", "category": "fish"},
    {"pack": "cute_fish_pack", "file": "CoralGrouper.glb", "category": "fish"},
    {"pack": "fish_pack", "file": "Manta_ray.glb", "category": "fish"},
    {"pack": "fish_pack", "file": "Dolphin.glb", "category": "reference_dolphin"},
    # Underwater Library & Props
    {"pack": "house_interior_pack", "file": "Bookshelf.glb", "category": "library"},
    {"pack": "modular_dungeon_pack", "file": "Book_Open.glb", "category": "library"},
    {"pack": "modular_dungeon_pack", "file": "Book2.glb", "category": "library"},
    {"pack": "modular_dungeon_pack", "file": "Book3.glb", "category": "library"},
    {"pack": "modular_dungeon_pack", "file": "Chest_gold.glb", "category": "treasure"},
    # Underwater Terrain Rocks & Plants
    {"pack": "nature_pack", "file": "Rock_1.glb", "category": "environment"},
    {"pack": "nature_pack", "file": "Rock_2.glb", "category": "environment"},
    {"pack": "nature_pack", "file": "Rock_3.glb", "category": "environment"},
    {"pack": "nature_pack", "file": "Plant_1.glb", "category": "environment"},
    {"pack": "nature_pack", "file": "Plant_2.glb", "category": "environment"},
    {"pack": "nature_pack", "file": "Plant_3.glb", "category": "environment"},
    # Glowing Crystals, Star, Crown, & Potion props from rpg_items_pack
    {"pack": "rpg_items_pack", "file": "Crystal1.glb", "category": "crystal"},
    {"pack": "rpg_items_pack", "file": "Crystal2.glb", "category": "crystal"},
    {"pack": "rpg_items_pack", "file": "Crystal3.glb", "category": "crystal"},
    {"pack": "rpg_items_pack", "file": "Crown.glb", "category": "treasure"},
    {"pack": "rpg_items_pack", "file": "Star.glb", "category": "treasure"},
    {"pack": "rpg_items_pack", "file": "Potion1_Filled.glb", "category": "treasure"},
]


def discover_pack_highlights() -> dict[str, list[str]]:
    """Query GitHub API for extra crystal/crown/lantern/potion/lamp GLBs in reference packs."""
    highlights: dict[str, list[str]] = {}
    keywords = ("crystal", "crown", "lantern", "potion", "lamp", "star", "book", "shelf")
    for pack in ("rpg_items_pack", "house_interior_pack"):
        url = f"{GITHUB_CONTENTS_BASE}/{pack}"
        req = urllib.request.Request(url, headers={"User-Agent": "zopalish-cc0-acquirer/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                entries = json.loads(resp.read().decode("utf-8"))
                matched = [
                    item["name"]
                    for item in entries
                    if isinstance(item, dict)
                    and str(item.get("name", "")).endswith(".glb")
                    and any(kw in str(item.get("name", "")).lower() for kw in keywords)
                ]
                highlights[pack] = sorted(matched)
        except Exception as exc:
            highlights[pack] = [f"discovery_skipped: {exc}"]
    return highlights


def validate_glb_bytes(data: bytes, filename: str) -> tuple[str, int, int]:
    """Verify binary glTF v2 header, length consistency, and > 1 KB size."""
    if len(data) <= 1024:
        raise ValueError(f"{filename}: file too small ({len(data)} bytes <= 1024)")
    if len(data) < 12:
        raise ValueError(f"{filename}: truncated header")
    magic_bytes, version, declared_length = struct.unpack("<4sII", data[:12])
    magic = magic_bytes.decode("ascii", errors="replace")
    if magic != "glTF":
        raise ValueError(f"{filename}: invalid GLB magic {magic!r}")
    if version != 2:
        raise ValueError(f"{filename}: unsupported glTF version {version}")
    if declared_length != len(data):
        raise ValueError(
            f"{filename}: header length mismatch (header={declared_length}, actual={len(data)})"
        )
    return magic, version, declared_length


def fetch_and_install_one(spec: dict[str, str]) -> dict[str, Any]:
    pack = spec["pack"]
    filename = spec["file"]
    category = spec["category"]
    source_url = f"{RAW_BASE}/{pack}/{filename}"

    req = urllib.request.Request(
        source_url,
        headers={"User-Agent": "zopalish-cc0-acquirer/1.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise RuntimeError(f"{filename}: HTTP {resp.status}")
        data = resp.read()

    magic, version, total_len = validate_glb_bytes(data, filename)
    sha256 = hashlib.sha256(data).hexdigest()

    fe_path = FRONTEND_GLB_DIR / filename
    wp_path = WEB_PORTAL_GLB_DIR / filename
    fe_path.write_bytes(data)
    wp_path.write_bytes(data)

    return {
        "filename": filename,
        "pack": pack,
        "category": category,
        "license": "CC0-1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "author": "Quaternius",
        "source_repo": "https://github.com/trebeljahr/quaternius-showcase",
        "source_url": source_url,
        "glb_magic": magic,
        "gltf_version": version,
        "bytes": total_len,
        "sha256": sha256,
        "frontend_public_path": f"/assets/zopa/glb/{filename}",
        "web_portal_path": f"/assets/zopa/glb/{filename}",
    }


def main() -> None:
    FRONTEND_GLB_DIR.mkdir(parents=True, exist_ok=True)
    WEB_PORTAL_GLB_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    highlights = discover_pack_highlights()

    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_and_install_one, spec): spec for spec in ASSET_SPECS}
        for fut in concurrent.futures.as_completed(futures):
            spec = futures[fut]
            entry = fut.result()
            results.append(entry)
            print(
                f"[OK] {entry['pack']}/{entry['filename']} "
                f"({entry['bytes']:,} B, sha256={entry['sha256'][:12]}...)"
            )

    # Sort deterministically by ASSET_SPECS order
    order_map = {s["file"]: idx for idx, s in enumerate(ASSET_SPECS)}
    results.sort(key=lambda r: order_map.get(r["filename"], 999))

    # Cross-check parity between frontend_next/public and web_portal
    for item in results:
        fn = item["filename"]
        b1 = (FRONTEND_GLB_DIR / fn).read_bytes()
        b2 = (WEB_PORTAL_GLB_DIR / fn).read_bytes()
        if b1 != b2 or hashlib.sha256(b1).hexdigest() != item["sha256"]:
            raise RuntimeError(f"Parity/checksum mismatch for {fn}")

    manifest = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "license_summary": "All 3D GLB assets in this manifest are CC0 1.0 Universal (Public Domain) by Quaternius.",
        "total_assets": len(results),
        "total_bytes": sum(r["bytes"] for r in results),
        "github_pack_discovery": highlights,
        "assets": results,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"\nCompleted: {manifest['total_assets']} CC0 GLBs ({manifest['total_bytes']:,} bytes total) "
        f"-> {MANIFEST_PATH}"
    )


if __name__ == "__main__":
    main()
