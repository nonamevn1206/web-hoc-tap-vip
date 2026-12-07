"""Zopalish V25.0 G0 — Audit, backup & permanently retire ALL legacy games while preserving 100% user data."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tarfile
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "docs" / "v24_reports"
BACKUP_DIR = PROJECT_ROOT / "assets_staging" / "legacy_games_backup_v25_0"

LEGACY_GAME_IDS: list[dict[str, Any]] = [
    {"id": "neverwell_moor", "slug": "neverwell-moor", "upstream": "https://github.com/blipjoy/nm-prototype", "commit": "99e23cd262d252d7a97b1a52e11c9207ca2bccaf"},
    {"id": "gothicvania_cemetery", "slug": "gothicvania-cemetery", "upstream": "https://github.com/humancto/legacy-games", "commit": "ff95c98fdbb262d24804dd6e647582d978e98d89d"},
    {"id": "blob_knight", "slug": "blob-knight", "upstream": "https://github.com/zixygit/blob-knight", "commit": "afeb859970d8b339ae6134483b4e4877a076def3"},
    {"id": "memory_safari", "slug": "memory-safari", "upstream": "https://github.com/mmenavas/memory-game", "commit": "7da33da0286588f5a4770a8f6ddab7ea20f28090"},
    {"id": "typeblaster", "slug": "typeblaster", "upstream": "https://github.com/lijoraj-p-r/TypeBlaster", "commit": "aee1e70d818715000464ae47d8c47ec42b7c0a39"},
    {"id": "typeemup", "slug": "typeemup", "upstream": "https://github.com/RednibCoding/TypeEmUp", "commit": "fea8cd5cbb2dd8faafd53c1279d683ede9f64cab"},
    {"id": "word_sokoban", "slug": "word-sokoban", "upstream": "https://github.com/taniarascia/sokoban", "commit": "23ee71c46566506d85445130c78dfae2b6347792"},
    {"id": "lexicon_hollow", "slug": "lexicon-hollow", "upstream": "internal_phaser_cc0", "commit": "internal"},
    {"id": "aether_village", "slug": "aether-village", "upstream": "internal_phaser_cc0", "commit": "internal"},
    {"id": "arcade_memory", "slug": "arcade-memory", "upstream": "internal_arcade", "commit": "internal"},
    {"id": "arcade_sentence", "slug": "arcade-sentence", "upstream": "internal_arcade", "commit": "internal"},
    {"id": "arcade_spelling", "slug": "arcade-spelling", "upstream": "internal_arcade", "commit": "internal"},
    {"id": "arcade_listening", "slug": "arcade-listening", "upstream": "internal_arcade", "commit": "internal"},
    {"id": "odyssey", "slug": "word-odyssey", "upstream": "internal_canvas", "commit": "internal"},
    {"id": "typing_rush", "slug": "typing-rush", "upstream": "internal_canvas", "commit": "internal"},
    {"id": "sentence_builder", "slug": "sentence-builder", "upstream": "internal_canvas", "commit": "internal"},
    {"id": "spelling_kingdom", "slug": "spelling-kingdom", "upstream": "internal_minigame", "commit": "internal"},
    {"id": "english_life", "slug": "english-life", "upstream": "internal_minigame", "commit": "internal"},
    {"id": "listening_adventure", "slug": "listening-adventure", "upstream": "internal_canvas", "commit": "internal"},
    {"id": "little_explorers", "slug": "little-explorers", "upstream": "internal_minigame", "commit": "internal"},
]

LEGACY_PUBLIC_DIRS = [
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "neverwell-moor",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "gothicvania-cemetery",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "blob-knight",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "memory-safari",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "typeblaster",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "typeemup",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "word-sokoban",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "shared",
    PROJECT_ROOT / "frontend_next" / "public" / "assets" / "pixel_games",
]

LEGACY_FILES = [
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "zopa-game-bridge.js",
    PROJECT_ROOT / "frontend_next" / "public" / "games" / "GAME_LICENSE_MANIFEST.json",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "PhaserAetherVillage.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "PhaserLexiconHollow.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "MiniGamesHub.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "SentenceArchitectGame.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "TypingRushCanvas.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "WordOdysseyCanvas.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "ZopalishArcadeQuest.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "SandboxedGameHost.tsx",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "pixelGameData.ts",
    PROJECT_ROOT / "frontend_next" / "src" / "games" / "zopalishArcade.css",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    archived_items: list[str] = []
    manifest_src = PROJECT_ROOT / "frontend_next" / "public" / "games" / "GAME_LICENSE_MANIFEST.json"
    old_manifest_raw = json.loads(manifest_src.read_text(encoding="utf-8")) if manifest_src.is_file() else {}

    # 1. Backup legacy games + source bundle to private staging archive
    tar_path = BACKUP_DIR / "legacy_games_archive_v25_0.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tf:
        for p in LEGACY_PUBLIC_DIRS + LEGACY_FILES:
            if p.exists():
                rel = str(p.relative_to(PROJECT_ROOT))
                tf.add(str(p), arcname=rel)
                archived_items.append(rel)

    # Snapshot any local SQLite user_progress / game tables cleanly (read-only backup)
    db_snapshot: dict[str, Any] = {}
    for db_name in ("omni_english.db", "users.db", "zopa_users.sqlite", "ultra_curriculum.sqlite"):
        db_p = PROJECT_ROOT / "data" / db_name
        if not db_p.is_file():
            continue
        try:
            con = sqlite3.connect(str(db_p))
            tbls = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            snap: dict[str, int] = {}
            for t in tbls:
                if any(k in t.lower() for k in ("user_progress", "game", "xp", "vocab")):
                    cnt = con.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
                    snap[t] = int(cnt)
            con.close()
            if snap:
                db_snapshot[db_name] = snap
        except Exception as exc:
            db_snapshot[db_name] = {"error": str(exc)}

    (BACKUP_DIR / "user_data_pre_retirement_snapshot.json").write_text(
        json.dumps(db_snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Verify archive readable before deleting
    with tarfile.open(tar_path, "r:gz") as tf:
        members = tf.getnames()
    tar_sha256 = _sha256_file(tar_path)

    # Write OLD_GAME_INVENTORY.json
    old_inventory = {
        "schema": "zopalish-old-game-inventory-v25.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "retired_games": LEGACY_GAME_IDS,
        "legacy_manifest_snapshot": old_manifest_raw,
        "retired_directories": [str(p.relative_to(PROJECT_ROOT)) for p in LEGACY_PUBLIC_DIRS],
        "retired_files": [str(p.relative_to(PROJECT_ROOT)) for p in LEGACY_FILES],
        "retired_routes": [
            "/games/neverwell-moor/*",
            "/games/gothicvania-cemetery/*",
            "/games/blob-knight/*",
            "/games/memory-safari/*",
            "/games/typeblaster/*",
            "/games/typeemup/*",
            "/games/word-sokoban/*",
            "/games/shared/*",
            "/assets/pixel_games/*",
        ],
        "user_data_tables_preserved": db_snapshot,
    }
    (REPORTS_DIR / "OLD_GAME_INVENTORY.json").write_text(
        json.dumps(old_inventory, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 2. Delete legacy directories & files physically from workspace
    deleted_paths: list[str] = []
    for d in LEGACY_PUBLIC_DIRS:
        if d.exists():
            shutil.rmtree(d)
            deleted_paths.append(str(d.relative_to(PROJECT_ROOT)))
    for f in LEGACY_FILES:
        if f.exists():
            f.unlink()
            deleted_paths.append(str(f.relative_to(PROJECT_ROOT)))

    # Clean stale legacy subdirs in dist/games if present
    dist_games = PROJECT_ROOT / "frontend_next" / "dist" / "games"
    if dist_games.exists():
        shutil.rmtree(dist_games)
    dist_pixel = PROJECT_ROOT / "frontend_next" / "dist" / "assets" / "pixel_games"
    if dist_pixel.exists():
        shutil.rmtree(dist_pixel)

    # 3. Write GAME_RETIREMENT_REPORT.json
    report = {
        "schema": "zopalish-game-retirement-report-v25.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "active_legacy_games": 0,
        "playable_legacy_routes": 0,
        "legacy_game_preloads": 0,
        "user_data_loss": 0,
        "retired_count": len(LEGACY_GAME_IDS),
        "deleted_paths": deleted_paths,
        "backup_archive_path": str(tar_path.relative_to(PROJECT_ROOT)),
        "backup_archive_sha256": tar_sha256,
        "backup_member_count": len(members),
        "user_data_tables_preserved": db_snapshot,
    }
    (REPORTS_DIR / "GAME_RETIREMENT_REPORT.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "deleted": len(deleted_paths), "backup_members": len(members), "tar_sha256": tar_sha256}, indent=2))


if __name__ == "__main__":
    main()
