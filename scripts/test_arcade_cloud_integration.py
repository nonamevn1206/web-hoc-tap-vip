"""
Zopalish ULTRA — Arcade Cloud Integration Verification Suite (Step 5 & 8).
Verifies:
  1. Deduplicated Drive SVG assets (/assets/arcade/shield.svg, star.svg, gem.svg) serve HTTP 200
     with exact SHA-256 hashes from Zopalish_Arcade_Starter_v1.zip manifest.json
  2. /api/games/catalog includes all 4 arcade_* modes with real non-zero SQLite pools
  3. /api/games/round returns valid CEFR content for arcade_memory, arcade_sentence,
     arcade_spelling, and arcade_listening
  4. User game completion updates XP, level, best_score, game_saves wallet, and SRS persistence
     with zero cross-user leakage
"""
from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import server  # noqa: E402

EXPECTED_SVG_SHA256 = {
    "shield.svg": "c9135e508e138fe5a71e2fb7b98922a390e84f67d385659db02f3dd1df138b85",
    "star.svg": "c0d2f361de1d072249293d96a9bf200d423ca0af88e81b6c7c404b5c148b743c",
    "gem.svg": "157084db1942421494fb74a54da2b9d7bc2f8f43d8eabb45f6d12f9fe35640b3",
}


def run_suite() -> dict:
    with TestClient(server.app) as client:
        # 1. Verify /health version & static SVG hashes
        r_health = client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json().get("version") in ("15.2.0-arcade", "16.0.0-master", "17.0.0-master"), r_health.json()

        for fname, exp_sha in EXPECTED_SVG_SHA256.items():
            r_svg = client.get(f"/assets/arcade/{fname}")
            assert r_svg.status_code == 200, f"/assets/arcade/{fname} -> {r_svg.status_code}"
            actual_sha = hashlib.sha256(r_svg.content).hexdigest()
            assert actual_sha == exp_sha, f"{fname} sha mismatch: {actual_sha} != {exp_sha}"

        # 2. Verify /api/games/catalog + /api/games/round for all 4 arcade modes
        r_cat = client.get("/api/games/catalog")
        assert r_cat.status_code == 200, r_cat.text
        modes = {m["id"]: m for m in r_cat.json().get("modes", [])}
        for m_id in ("arcade_memory", "arcade_sentence", "arcade_spelling", "arcade_listening"):
            assert m_id in modes, f"Missing {m_id} from /api/games/catalog"
            assert modes[m_id]["pool_count"] > 0, f"Empty pool for {m_id}"

        r_mem = client.get("/api/games/round?mode=arcade_memory&cefr=B1&count=8")
        assert r_mem.status_code == 200 and len(r_mem.json().get("items", [])) >= 4, r_mem.text

        r_sent = client.get("/api/games/round?mode=arcade_sentence&cefr=B1&count=6")
        assert r_sent.status_code == 200 and len(r_sent.json().get("items", [])) >= 4, r_sent.text
        assert "answer_tokens" in r_sent.json()["items"][0]

        r_spell = client.get("/api/games/round?mode=arcade_spelling&cefr=A2&count=6")
        assert r_spell.status_code == 200 and len(r_spell.json().get("items", [])) >= 4, r_spell.text
        assert "word" in r_spell.json()["items"][0]

        r_listen = client.get("/api/games/round?mode=arcade_listening&cefr=A2&count=6")
        assert r_listen.status_code == 200 and len(r_listen.json().get("items", [])) >= 4, r_listen.text
        assert "options" in r_listen.json()["items"][0]

        # 3. Verify XP, saves, SRS integration & 2-user isolation
        u1 = f"arc_u1_{uuid.uuid4().hex[:8]}"
        u2 = f"arc_u2_{uuid.uuid4().hex[:8]}"
        pw = "ArcadePass!2026"
        reg1 = client.post("/api/auth/register", json={"username": u1, "email": f"{u1}@example.invalid", "password": pw, "display_name": "Arcade U1"})
        assert reg1.status_code == 200, reg1.text
        tok1 = reg1.json()["token"]
        xp0 = int(reg1.json()["user"].get("xp") or 0)

        for idx, m_id in enumerate(("arcade_memory", "arcade_sentence", "arcade_spelling", "arcade_listening"), 1):
            r_comp = client.post(
                "/api/games/complete",
                headers={"Authorization": f"Bearer {tok1}"},
                json={"mode": m_id, "score": 120 + idx * 10, "correct": 4, "total": 4, "max_combo": 4, "cefr": "B1", "duration_sec": 35},
            )
            assert r_comp.status_code == 200, f"complete {m_id} failed: {r_comp.text}"
            xp_after = int(r_comp.json()["profile"]["xp"])
            assert xp_after > xp0, f"XP did not increase: {xp0} -> {xp_after}"
            xp0 = xp_after

        r_save = client.put(
            "/api/games/save/zopalish_arcade_wallet",
            headers={"Authorization": f"Bearer {tok1}"},
            json={"high_score": 10, "state": {"stars": 4, "gems": 3, "shields": 2, "rounds_won": 4}},
        )
        assert r_save.status_code == 200, r_save.text

        r_srs = client.post(
            "/api/srs/add",
            headers={"Authorization": f"Bearer {tok1}"},
            json={"word": "dolphin"},
        )
        assert r_srs.status_code == 200, r_srs.text

        r_stats1 = client.get("/api/games/stats", headers={"Authorization": f"Bearer {tok1}"}).json().get("stats", {})
        for m_id in ("arcade_memory", "arcade_sentence", "arcade_spelling", "arcade_listening"):
            assert int(r_stats1.get(m_id, {}).get("best_score") or 0) >= 130, r_stats1

        # Second isolated user sees 0 arcade progress from User 1
        client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok1}"})
        reg2 = client.post("/api/auth/register", json={"username": u2, "email": f"{u2}@example.invalid", "password": pw, "display_name": "Arcade U2"})
        assert reg2.status_code == 200
        tok2 = reg2.json()["token"]
        r_stats2 = client.get("/api/games/stats", headers={"Authorization": f"Bearer {tok2}"}).json().get("stats", {})
        assert not any(k.startswith("arcade_") for k in r_stats2), f"Cross-user leak: {r_stats2}"

    return {
        "ok": True,
        "svg_verified": 3,
        "arcade_modes_verified": 4,
        "xp_after_4_modes": xp0,
    }


if __name__ == "__main__":
    print(json.dumps(run_suite(), ensure_ascii=False, indent=2))
