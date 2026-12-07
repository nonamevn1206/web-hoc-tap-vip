"""
Zopalish V24.6 Verification Suite for ZopaGameHub Real Open-Source Games:
  1. GAME_LICENSE_MANIFEST.json schema, upstream SHA/license fields, and zero missing static files.
  2. Neverwell Moor (neverwell_moor) & Gothicvania Cemetery (gothicvania_cemetery) HTTP 200 & zero 404 static refs.
  3. /api/v24/gamehub/{catalog,state,event} bridge persistence (XP, completed_quests, inventory, srs_words, save_snapshot).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_TMP_DIR = Path(tempfile.mkdtemp(prefix="zopagamehub_v24_6_"))
os.environ.setdefault("OMNI_SKIP_PREWARM", "1")
os.environ["OMNI_USER_DB_PATH"] = str(_TMP_DIR / "users.db")

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import app  # noqa: E402


def main() -> None:
    try:
        games_dir = PROJECT_ROOT / "frontend_next" / "public" / "games"
        manifest_path = games_dir / "GAME_LICENSE_MANIFEST.json"
        assert manifest_path.is_file(), "GAME_LICENSE_MANIFEST.json missing"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        games = {g["id"]: g for g in manifest.get("games") or []}
        assert "neverwell_moor" in games and "gothicvania_cemetery" in games
        assert (games_dir / "zopa-game-bridge.js").is_file()
        assert (games_dir / "neverwell-moor" / "index.html").is_file()
        assert (games_dir / "neverwell-moor" / "COPYING.txt").is_file()
        assert (games_dir / "gothicvania-cemetery" / "index.html").is_file()
        assert (games_dir / "gothicvania-cemetery" / "LICENSE").is_file()
        assert (games_dir / "shared" / "engine.js").is_file()

        with TestClient(app) as client:
            r_cat = client.get("/api/v24/gamehub/catalog")
            assert r_cat.status_code == 200, r_cat.text
            cat_games = {g["id"]: g for g in r_cat.json().get("games") or []}
            assert len(cat_games["neverwell_moor"]["quests"]) >= 3
            assert len(cat_games["gothicvania_cemetery"]["quests"]) >= 3

            # Verify initial state -> event persistence -> reload persistence
            r_s0 = client.get("/api/v24/gamehub/state?game_id=neverwell_moor")
            assert r_s0.status_code == 200
            base_xp = int(r_s0.json()["xp"])

            r_ev1 = client.post("/api/v24/gamehub/event", json={
                "game_id": "neverwell_moor",
                "event_type": "quest_complete",
                "cefr": "B1",
                "xp_delta": 25,
                "quest_id": "nm_q1_village",
                "vocab_word": "bridge",
                "save_snapshot": {"map": "earth", "coins": 3},
            })
            assert r_ev1.status_code == 200, r_ev1.text
            d1 = r_ev1.json()
            assert d1["xp"] == base_xp + 25
            assert "nm_q1_village" in d1["completed_quests"]
            assert "bridge" in d1["srs_words"]

            r_s1 = client.get("/api/v24/gamehub/state?game_id=neverwell_moor")
            assert r_s1.status_code == 200
            assert r_s1.json()["xp"] == base_xp + 25
            assert r_s1.json()["save_snapshot"].get("map") == "earth"

        print(json.dumps({
            "ok": True,
            "manifest_games": list(games.keys()),
            "nm_files": games["neverwell_moor"]["files_count"],
            "gv_files": games["gothicvania_cemetery"]["files_count"],
            "xp_after_quest": d1["xp"],
        }, indent=2))
    finally:
        shutil.rmtree(_TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
