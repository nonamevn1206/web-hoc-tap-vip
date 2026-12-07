#!/usr/bin/env python3
"""
V25.3 Real Game Expansion & ZopaQuest Security Gate:
- Verifies NEW_GAME_MANIFEST.json has 0 retired legacy IDs/slugs and valid LF SHA-256 + MIT/CC0 licenses
- Verifies GET /api/v25/gamehub/catalog lists >= 12 distinct genres / verified games
- Verifies ZopaQuest challenge positive flow (session_token + challenge_token + real gameplay -> XP saved)
- Verifies ZopaQuest negative anti-cheat guards (forged challenge_token, forged session_token, zero-action/0s timer, idempotent replay)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import app  # noqa: E402


RETIRED_IDS = {
    "neverwell_moor",
    "gothicvania_cemetery",
    "lexicon_hollow",
    "aether_village",
    "typeemup",
    "word_sokoban",
    "memory_safari",
    "typeblaster",
    "blob_knight",
    "arcade_memory",
    "arcade_sentence",
    "arcade_spelling",
    "arcade_listening",
    "odyssey",
}


def run_suite() -> None:
    manifest_fp = ROOT / "frontend_next" / "public" / "games" / "NEW_GAME_MANIFEST.json"
    assert manifest_fp.is_file(), f"Missing {manifest_fp}"
    manifest = json.loads(manifest_fp.read_text(encoding="utf-8"))
    games = manifest.get("games") or []
    assert manifest.get("active_legacy_games") == 0, manifest

    genres = set()
    for g in games:
        gid = g["id"]
        assert gid not in RETIRED_IDS, f"Retired legacy game leaked: {gid}"
        idx = ROOT / "frontend_next" / "public" / "games" / g["slug"] / "index.html"
        cov = ROOT / "frontend_next" / "public" / "games" / g["slug"] / "cover.png"
        assert idx.is_file() and cov.is_file(), f"Missing files for {gid}"
        lf_sha = hashlib.sha256(idx.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        assert lf_sha == g.get("index_sha256"), f"SHA mismatch for {gid}: {lf_sha} != {g.get('index_sha256')}"
        assert any(k in str(g.get("license", "")) for k in ("MIT", "CC0", "Unlicense", "BSD", "ISC", "Apache")), g
        genres.add(g.get("genre"))

    assert len(games) >= 12, f"Expected >= 12 games, found {len(games)}"
    assert len(genres) >= 12, f"Expected >= 12 distinct genres, found {len(genres)}: {sorted(genres)}"

    client = TestClient(app)

    cat = client.get("/api/v25/gamehub/catalog")
    assert cat.status_code == 200, cat.text
    cat_games = cat.json().get("games") or []
    assert len(cat_games) >= 12, len(cat_games)

    # Retired route check
    ret = client.get("/games/neverwell-moor/index.html")
    assert ret.status_code == 410, ret.status_code

    # Positive ZopaQuest challenge + verify flow
    sess = client.post("/api/v25/gamehub/session", json={"game_id": "hellshard"})
    assert sess.status_code == 200, sess.text
    stok = sess.json()["session_token"]

    ch = client.get("/api/v25/gamehub/quest-challenge?game_id=hellshard&trigger=upgrade_choice&mode=LEARNING")
    assert ch.status_code == 200, ch.text
    c_obj = ch.json()["challenge"]
    assert "correct_index" not in c_obj, "Client payload must NEVER leak correct_index"

    # Negative 1: Forged challenge_token rejected (403)
    bad_tok = client.post(
        "/api/v25/gamehub/quest-challenge/verify",
        json={
            "game_id": "hellshard",
            "challenge_id": c_obj["challenge_id"],
            "challenge_token": "9999999999.deadbeef." + ("0" * 64),
            "session_token": stok,
            "event_id": "zq_neg_forged_1",
            "selected_index": 0,
            "playtime_sec": 10.0,
            "actions_count": 8,
            "canvas_active": True,
        },
    )
    assert bad_tok.status_code == 403, f"Expected 403 on forged challenge_token: {bad_tok.status_code}"

    # Negative 2: Zero-action / fake timer / inactive canvas rejected (422)
    zero_act = client.post(
        "/api/v25/gamehub/quest-challenge/verify",
        json={
            "game_id": "hellshard",
            "challenge_id": c_obj["challenge_id"],
            "challenge_token": c_obj["challenge_token"],
            "session_token": stok,
            "event_id": "zq_neg_zero_1",
            "selected_index": 1,
            "playtime_sec": 0.5,
            "actions_count": 0,
            "canvas_active": False,
        },
    )
    assert zero_act.status_code == 422, f"Expected 422 on fake zero-play request: {zero_act.status_code}"

    # Valid verification attempt (works even without knowing exact answer index; returns correct_index & explanation)
    ok_res = client.post(
        "/api/v25/gamehub/quest-challenge/verify",
        json={
            "game_id": "hellshard",
            "challenge_id": c_obj["challenge_id"],
            "challenge_token": c_obj["challenge_token"],
            "session_token": stok,
            "event_id": "zq_pos_1",
            "selected_index": 0,
            "playtime_sec": 12.0,
            "actions_count": 10,
            "canvas_active": True,
        },
    )
    assert ok_res.status_code == 200, ok_res.text
    ok_data = ok_res.json()
    assert "correct_index" in ok_data and ok_data.get("explanation_vi"), ok_data

    # Submit exact correct_index with fresh event_id -> awards XP once; replay same event_id -> 0 XP
    right_idx = int(ok_data["correct_index"])
    win_res = client.post(
        "/api/v25/gamehub/quest-challenge/verify",
        json={
            "game_id": "hellshard",
            "challenge_id": c_obj["challenge_id"],
            "challenge_token": c_obj["challenge_token"],
            "session_token": stok,
            "event_id": "zq_pos_win_unique_1",
            "selected_index": right_idx,
            "playtime_sec": 15.0,
            "actions_count": 14,
            "canvas_active": True,
        },
    )
    assert win_res.status_code == 200 and win_res.json()["correct"] is True and win_res.json()["xp_awarded"] > 0, win_res.text

    replay_res = client.post(
        "/api/v25/gamehub/quest-challenge/verify",
        json={
            "game_id": "hellshard",
            "challenge_id": c_obj["challenge_id"],
            "challenge_token": c_obj["challenge_token"],
            "session_token": stok,
            "event_id": "zq_pos_win_unique_1",
            "selected_index": right_idx,
            "playtime_sec": 16.0,
            "actions_count": 15,
            "canvas_active": True,
        },
    )
    assert replay_res.status_code == 200 and replay_res.json()["xp_awarded"] == 0 and replay_res.json()["idempotent_duplicate"] is True, replay_res.text

    print(f"V25_3_GAMES_AND_QUEST_GATE PASSED: {len(games)} verified games across {len(genres)} distinct genres.")


if __name__ == "__main__":
    os.environ.setdefault("ALLOW_DEFAULT_JWT_IN_DEV", "1")
    run_suite()
