"""Zopalish V25.0 Verification Suite for ZopaGameHub New Open-Source Games & Anti-Cheat Session Bridge."""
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

_TMP_DIR = Path(tempfile.mkdtemp(prefix="zopagamehub_v25_0_"))
os.environ.setdefault("OMNI_SKIP_PREWARM", "1")
os.environ["OMNI_USER_DB_PATH"] = str(_TMP_DIR / "users.db")

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import app  # noqa: E402


def main() -> None:
    try:
        games_dir = PROJECT_ROOT / "frontend_next" / "public" / "games"
        manifest_path = games_dir / "NEW_GAME_MANIFEST.json"
        assert manifest_path.is_file(), "NEW_GAME_MANIFEST.json missing"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        games = {g["id"]: g for g in manifest.get("games") or []}
        assert {"hellshard", "infernal_ascent", "embervale"} <= set(games.keys())
        assert "neverwell_moor" not in games and "gothicvania_cemetery" not in games
        assert (games_dir / "zopa-v25-bridge.js").is_file()

        with TestClient(app) as client:
            r_cat = client.get("/api/v25/gamehub/catalog")
            assert r_cat.status_code == 200, r_cat.text
            cat_games = {g["id"]: g for g in r_cat.json().get("games") or []}
            assert "neverwell_moor" not in cat_games and "gothicvania_cemetery" not in cat_games
            assert len(cat_games["hellshard"]["quests"]) >= 2

            # Legacy IDs must return 410 Gone
            assert client.get("/api/v25/gamehub/state?game_id=neverwell_moor").status_code == 410
            assert client.post("/api/v25/gamehub/session", json={"game_id": "gothicvania_cemetery"}).status_code == 410

            # Start server-signed session for embervale
            r_sess = client.post("/api/v25/gamehub/session", json={"game_id": "embervale"})
            assert r_sess.status_code == 200, r_sess.text
            sess_tok = r_sess.json()["session_token"]

            r_s0 = client.get("/api/v25/gamehub/state?game_id=embervale")
            assert r_s0.status_code == 200
            base_xp = int(r_s0.json()["xp"])

            # Forged insufficient telemetry must fail (422)
            r_fake = client.post("/api/v25/gamehub/event", json={
                "game_id": "embervale",
                "event_type": "quest_complete",
                "event_id": "fake_ev_1",
                "session_token": sess_tok,
                "quest_id": "ev_q1_brookhollow",
                "playtime_sec": 1.0,
                "actions_count": 0,
                "canvas_active": False,
            })
            assert r_fake.status_code == 422, r_fake.text

            # Real verified gameplay telemetry succeeds once and rejects duplicate XP on replay
            r_ev1 = client.post("/api/v25/gamehub/event", json={
                "game_id": "embervale",
                "event_type": "quest_complete",
                "event_id": "real_ev_1",
                "session_token": sess_tok,
                "quest_id": "ev_q1_brookhollow",
                "playtime_sec": 12.0,
                "actions_count": 10,
                "canvas_active": True,
            })
            assert r_ev1.status_code == 200, r_ev1.text
            d1 = r_ev1.json()
            assert d1["xp"] == base_xp + 25 and d1["xp_awarded"] == 25

            r_dup = client.post("/api/v25/gamehub/event", json={
                "game_id": "embervale",
                "event_type": "quest_complete",
                "event_id": "real_ev_1",
                "session_token": sess_tok,
                "quest_id": "ev_q1_brookhollow",
                "playtime_sec": 15.0,
                "actions_count": 12,
                "canvas_active": True,
            })
            assert r_dup.status_code == 200 and r_dup.json()["xp_awarded"] == 0 and r_dup.json()["xp"] == base_xp + 25

        print(json.dumps({"ok": True, "manifest_games": list(games.keys()), "xp_after_quest": d1["xp"]}, indent=2))
    finally:
        shutil.rmtree(_TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
