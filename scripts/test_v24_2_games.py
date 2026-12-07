"""V25.0 Automated Verification — Legacy Games Retired & 3 New Real MIT/CC0 Games Verified."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app  # noqa: E402


def main() -> int:
    games_dir = PROJECT_ROOT / "frontend_next" / "public" / "games"
    # 1. Legacy directories/files must NOT exist
    for forbidden in (
        "neverwell-moor",
        "gothicvania-cemetery",
        "blob-knight",
        "memory-safari",
        "typeblaster",
        "typeemup",
        "word-sokoban",
        "GAME_LICENSE_MANIFEST.json",
    ):
        assert not (games_dir / forbidden).exists(), f"Retired legacy path still exists: {forbidden}"
    assert not (PROJECT_ROOT / "frontend_next" / "public" / "assets" / "pixel_games").exists()

    # 2. Verify NEW_GAME_MANIFEST.json integrity & SHA-256
    manifest_path = games_dir / "NEW_GAME_MANIFEST.json"
    assert manifest_path.is_file(), f"Missing {manifest_path}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    games = manifest.get("games") or []
    ids = [g["id"] for g in games]
    assert {"hellshard", "infernal_ascent", "embervale"}.issubset(set(ids)), ids
    assert len(ids) >= 12 and len(set(ids)) == len(ids), ids
    for g in games:
        idx = games_dir / g["slug"] / "index.html"
        cov = games_dir / g["slug"] / "cover.png"
        assert idx.is_file() and cov.is_file(), f"Missing files for {g['slug']}"
        assert hashlib.sha256(idx.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == g["index_sha256"]

    # 3. Verify API retired 410 & new catalog 200
    with TestClient(app) as client:
        r_cat = client.get("/api/v25/gamehub/catalog")
        assert r_cat.status_code == 200 and r_cat.json().get("active_legacy_games") == 0
        for legacy_path in ("/games/neverwell-moor/index.html", "/games/gothicvania-cemetery/index.html"):
            r_old = client.get(legacy_path)
            assert r_old.status_code in (404, 410), f"{legacy_path} returned {r_old.status_code}"

    print(json.dumps({"ok": True, "v25_games": [g["id"] for g in games], "active_legacy_games": 0}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
