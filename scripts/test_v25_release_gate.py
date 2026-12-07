"""Zopalish V25.0 Backend Route Retirement, Anti-Cheat Bridge, and Negative-Fixture Release Gate Suite."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="zopa_v25_test_"))
os.environ.setdefault("OMNI_SKIP_PREWARM", "1")
os.environ["OMNI_USER_DB_PATH"] = str(_TMP / "users_gate.sqlite")

from backend.server import app  # noqa: E402
from scripts import validate_v25_release_gate as v25_gate  # noqa: E402


def _test_negative_validator_fixtures() -> dict[str, bool]:
    src_reports = PROJECT_ROOT / "docs" / "v24_reports"
    src_games = PROJECT_ROOT / "frontend_next" / "public" / "games"

    def _clone_fixture(tag: str) -> tuple[Path, Path, Path]:
        base = _TMP / f"fix_{tag}"
        rep = base / "reports"
        pg = base / "games"
        shutil.copytree(src_reports, rep)
        shutil.copytree(src_games, pg)
        return base, rep, pg

    # 1. Synthetic legacy directory left behind -> must FAIL
    b1, r1, g1 = _clone_fixture("legacy_dir")
    (g1 / "neverwell-moor").mkdir()
    try:
        v25_gate.validate_gate(PROJECT_ROOT, r1, g1)
        raise AssertionError("Validator failed to reject legacy directory!")
    except AssertionError:
        pass

    # 2. Synthetic forged quest in GAME_ACCEPTANCE -> must FAIL
    b2, r2, g2 = _clone_fixture("forged_quest")
    ga = json.loads((r2 / "GAME_ACCEPTANCE.json").read_text(encoding="utf-8"))
    ga["games"][0]["quest_claimed_via_real_play"] = False
    (r2 / "GAME_ACCEPTANCE.json").write_text(json.dumps(ga), encoding="utf-8")
    try:
        v25_gate.validate_gate(PROJECT_ROOT, r2, g2)
        raise AssertionError("Validator failed to reject forged quest acceptance!")
    except AssertionError:
        pass

    # 3. Synthetic Baby Bear stuck at IDLE sentence 0 -> must FAIL
    b3, r3, g3 = _clone_fixture("media_idle_0")
    me = json.loads((r3 / "MEDIA_SYNC_E2E_REPORT.json").read_text(encoding="utf-8"))
    me["baby_bear"]["init"]["idleActiveIdx"] = 0
    (r3 / "MEDIA_SYNC_E2E_REPORT.json").write_text(json.dumps(me), encoding="utf-8")
    try:
        v25_gate.validate_gate(PROJECT_ROOT, r3, g3)
        raise AssertionError("Validator failed to reject IDLE sentence 0 highlight!")
    except AssertionError:
        pass

    # 4. Missing RELEASE_GATE.json -> must FAIL
    b4, r4, g4 = _clone_fixture("missing_gate")
    (r4 / "RELEASE_GATE.json").unlink()
    try:
        v25_gate.validate_gate(PROJECT_ROOT, r4, g4)
        raise AssertionError("Validator failed to reject missing RELEASE_GATE.json!")
    except AssertionError:
        pass

    return {"negative_fixtures_rejected": True}


def main() -> int:
    try:
        with TestClient(app) as client:
            # 1. Retired routes return 410 Gone
            for route in (
                "/games/neverwell-moor/index.html",
                "/games/gothicvania-cemetery/index.html",
                "/games/blob-knight/index.html",
                "/games/GAME_LICENSE_MANIFEST.json",
                "/assets/pixel_games/ASSET_LICENSE_MANIFEST.json",
                "/api/v25/gamehub/state?game_id=neverwell_moor",
                "/api/v24/gamehub/state?game_id=gothicvania_cemetery",
            ):
                r = client.get(route)
                assert r.status_code == 410, f"Expected 410 Gone for {route}, got {r.status_code}"

            # 2. Catalog serves ONLY verified V25+ games (3 V25.0 + 9 V25.3 = 12)
            rc = client.get("/api/v25/gamehub/catalog")
            assert rc.status_code == 200
            ids = [g["id"] for g in rc.json()["games"]]
            assert {"hellshard", "infernal_ascent", "embervale"}.issubset(set(ids)), ids
            assert len(ids) >= 12 and len(set(ids)) == len(ids), ids

            # 3. Missing/forged session token rejected (403)
            r_nosess = client.post(
                "/api/v25/gamehub/event",
                json={
                    "game_id": "hellshard",
                    "event_type": "quest_complete",
                    "event_id": "forged_1",
                    "session_token": "bad.token.sig",
                    "quest_id": "hs_q1_vessel",
                    "playtime_sec": 30,
                    "actions_count": 20,
                    "canvas_active": True,
                },
            )
            assert r_nosess.status_code == 403, r_nosess.text

            # 4. Valid session, forged short telemetry rejected (422)
            sess = client.post("/api/v25/gamehub/session", json={"game_id": "hellshard"}).json()["session_token"]
            r_short = client.post(
                "/api/v25/gamehub/event",
                json={
                    "game_id": "hellshard",
                    "event_type": "quest_complete",
                    "event_id": "short_1",
                    "session_token": sess,
                    "quest_id": "hs_q1_vessel",
                    "playtime_sec": 1.0,
                    "actions_count": 1,
                    "canvas_active": True,
                },
            )
            assert r_short.status_code == 422, r_short.text

            # 5. Valid real quest passes once, replay is idempotent (0 extra XP), legacy history separate
            r_ok = client.post(
                "/api/v25/gamehub/event",
                json={
                    "game_id": "hellshard",
                    "event_type": "quest_complete",
                    "event_id": "hs_valid_1",
                    "session_token": sess,
                    "quest_id": "hs_q1_vessel",
                    "playtime_sec": 12.0,
                    "actions_count": 10,
                    "canvas_active": True,
                },
            )
            assert r_ok.status_code == 200 and r_ok.json()["xp_awarded"] == 35
            r_replay = client.post(
                "/api/v25/gamehub/event",
                json={
                    "game_id": "hellshard",
                    "event_type": "quest_complete",
                    "event_id": "hs_valid_1",
                    "session_token": sess,
                    "quest_id": "hs_q1_vessel",
                    "playtime_sec": 20.0,
                    "actions_count": 20,
                    "canvas_active": True,
                },
            )
            assert r_replay.status_code == 200 and r_replay.json()["xp_awarded"] == 0

            r_hist = client.get("/api/v25/gamehub/legacy-history")
            assert r_hist.status_code == 200 and "items" in r_hist.json()

        neg = _test_negative_validator_fixtures()
        print(json.dumps({"ok": True, "api_anticheat_and_retirement": True, **neg}, indent=2))
        return 0
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
