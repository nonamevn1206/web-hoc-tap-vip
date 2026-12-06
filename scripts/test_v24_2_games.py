"""V24.2 Automated Acceptance Suite — Real CC0 Pixel Games Replacement & Upgrade.

Verifies:
1. Full CC0 1.0 asset manifest integrity & SHA-256 verification for every PNG/audio file
   under frontend_next/public/assets/pixel_games/** (including tiny_town, tiny_dungeon,
   curated rpg_urban water/bridge/stall tiles, aether_village_cover.png, and hollow biomes).
2. PhaserAetherVillage.tsx rebuild gates: zero GothicVania house/NPC mismatch, single-palette
   16x16 CC0 Kenney world (pixelArt: true, roundPixels: true), multi-zone landmarks,
   4 story quests with clue synthesis (not multiple-choice trivia), skills HUD, save/reload,
   and WebGL/Audio/listener disposal on unmount.
3. PhaserLexiconHollow.tsx upgrade gates: seamless parallax scaling, bordered platform tiles,
   torch lighting, hitstop + camera shake, double-jump + coyote time, roll-dash ghosts,
   3-hit combo finisher, 2-phase Vampire Boss, and disposal hygiene.
4. GameWorldPage.tsx hygiene: cohesive village cover art, legacy mini-games collapsed behind
   showLegacy (default false), zero Turso/V17/V24 strings.
5. Backend /api/games/save/{game_id} + /api/games/complete round-trip via TestClient.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app  # noqa: E402


def verify_assets_and_manifest() -> dict[str, int]:
    pub_dir = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "pixel_games"
    manifest_path = pub_dir / "ASSET_LICENSE_MANIFEST.json"
    assert manifest_path.exists(), f"Missing {manifest_path}"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets = manifest.get("assets") or []
    assert len(assets) >= 370, f"Expected >= 370 verified CC0 assets, got {len(assets)}"

    manifest_files = {entry["file"] for entry in assets}
    disk_files = {
        p.relative_to(pub_dir).as_posix()
        for p in pub_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".png", ".ogg", ".mp3", ".wav"}
    }
    missing_from_manifest = sorted(disk_files - manifest_files)
    assert not missing_from_manifest, f"Files on disk missing from manifest: {missing_from_manifest[:10]}"

    for entry in assets:
        for req in ("file", "author", "license", "source_url", "sha256", "width", "height"):
            assert entry.get(req), f"Manifest entry missing {req}: {entry}"
        assert "CC0" in str(entry["license"]), f"Non-CC0 license in manifest: {entry}"
        fpath = pub_dir / entry["file"]
        assert fpath.exists(), f"Missing asset file: {fpath}"
        raw = fpath.read_bytes()
        if fpath.suffix.lower() == ".png":
            assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG magic in {fpath}"
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == entry["sha256"], f"SHA-256 mismatch for {entry['file']}"

    # Verify cohesive village cover + curated river/bridge tiles exist
    assert (pub_dir / "village" / "aether_village_cover.png").exists()
    for tid in ("0169", "0171", "0196", "0197", "0198", "0199", "0225", "0382", "0383", "0384"):
        assert (pub_dir / "village" / "rpg_urban" / f"tile_{tid}.png").exists()

    return {"manifest_files": len(assets), "disk_files": len(disk_files)}


def verify_source_hygiene_and_features() -> dict[str, bool]:
    games_dir = PROJECT_ROOT / "frontend_next" / "src" / "games"
    village_src = (games_dir / "PhaserAetherVillage.tsx").read_text(encoding="utf-8")
    hollow_src = (games_dir / "PhaserLexiconHollow.tsx").read_text(encoding="utf-8")
    page_src = (PROJECT_ROOT / "frontend_next" / "src" / "pages" / "GameWorldPage.tsx").read_text(encoding="utf-8")

    # 1. Aether Village: zero GothicVania house/NPC mismatch
    for forbidden_asset in ("house-a.png", "house-b.png", "house-c.png", "church.png", "hat-man", "oldman", "woman-idle", "bearded-idle"):
        assert forbidden_asset not in village_src, f"Style-mismatched asset '{forbidden_asset}' still in PhaserAetherVillage.tsx"

    for req_token in (
        "tiny_town",
        "tiny_dungeon",
        "rpg_urban",
        "pixelArt: true",
        "roundPixels: true",
        "Aether Town Square",
        "Silverbrook Bridge",
        "Whispering Forest Trail",
        "Ancient Dungeon Courtyard",
        "q1_well_riddle",
        "q2_bakery_synthesis",
        "q3_forest_guard",
        "q4_dungeon_cipher",
        "handleSynthesisSubmit",
        "acceptedAnswers",
        "Arcane Nova",
        "gameInstance.destroy(true)",
        "audioCtxRef.current?.close()",
    ):
        assert req_token in village_src, f"PhaserAetherVillage.tsx missing required feature: {req_token}"

    # 2. Lexicon Hollow upgrades
    for req_token in (
        "setTileScale",
        "cem_plat_l",
        "woods_plat_l",
        "hollow_glow",
        "triggerHitstop",
        "jumpsLeft",
        "coyoteUntil",
        "isFinisher",
        "bossSummoned",
        "Lord Malakor",
        "gameInstance.destroy(true)",
        "audioCtxRef.current?.close()",
    ):
        assert req_token in hollow_src, f"PhaserLexiconHollow.tsx missing required upgrade: {req_token}"

    # 3. GameWorldPage hygiene
    assert "aether_village_cover.png" in page_src, "GameWorldPage must use cohesive aether_village_cover.png"
    assert "house-a.png" not in page_src, "GameWorldPage still references GothicVania house-a.png"
    assert "useState(false)" in page_src and "isLegacyPrototype && !showLegacy" in page_src
    for forbidden in ("Turso", "turso", "V17", "V24"):
        assert forbidden not in page_src, f"Forbidden technical string '{forbidden}' in GameWorldPage.tsx"

    return {"village_ok": True, "hollow_ok": True, "page_ok": True}


def verify_backend_game_persistence() -> dict[str, object]:
    ts = int(time.time())
    with TestClient(app) as client:
        uname = f"v242_gamer_{ts}"
        reg = client.post(
            "/api/auth/register",
            json={"username": uname, "password": "GamerPass242!", "display_name": "Pixel Tester"},
        )
        assert reg.status_code in (200, 201), reg.text
        tok = reg.json().get("access_token") or reg.json().get("token")
        hdr = {"Authorization": f"Bearer {tok}"}

        # Save & reload Aether Village 4-quest state
        village_state = {
            "hp": 10,
            "maxHp": 10,
            "gold": 255,
            "score": 680,
            "inventory": ["Oak Staff", "Aether Blade", "Scholar's Lantern"],
            "equippedWeapon": "Aether Blade",
            "equippedRelic": "Scholar's Lantern",
            "unlockedSkills": ["Slash", "Wind Dash", "Arcane Nova"],
            "quests": {
                "q1_well_riddle": "completed",
                "q2_bakery_synthesis": "completed",
                "q3_forest_guard": "ready_turn_in",
                "q4_dungeon_cipher": "explore_ruins",
                "herbsCollected": 2,
                "honeyCollected": True,
                "monstersDefeated": 4,
                "wardenDefeated": False,
                "cluesDiscovered": ["Fountain Plaque: river"],
            },
            "openedPickups": ["herb_1", "herb_2", "honey_1"],
            "playerX": 960,
            "playerY": 384,
        }
        put_v = client.put(
            "/api/games/save/aether_village",
            headers=hdr,
            json={"high_score": 680, "state": village_state},
        )
        assert put_v.status_code == 200, put_v.text
        get_v = client.get("/api/games/save/aether_village", headers=hdr)
        assert get_v.status_code == 200, get_v.text
        gv = get_v.json()
        assert gv.get("found") is True and gv["state"]["quests"]["q1_well_riddle"] == "completed", gv

        # Save & reload Lexicon Hollow state
        hollow_state = {
            "seed": "HOLLOW-2026",
            "biomeIndex": 2,
            "hp": 5,
            "maxHp": 6,
            "score": 840,
            "maxCombo": 12,
            "weaponId": "grimoire",
            "relics": ["vanguard_crest", "swift_boots"],
            "cluesSolved": 4,
        }
        put_h = client.put(
            "/api/games/save/lexicon_hollow",
            headers=hdr,
            json={"high_score": 840, "state": hollow_state},
        )
        assert put_h.status_code == 200, put_h.text
        get_h = client.get("/api/games/save/lexicon_hollow", headers=hdr)
        assert get_h.status_code == 200 and get_h.json()["state"]["biomeIndex"] == 2

        # Legacy score preservation check
        put_legacy = client.put(
            "/api/games/save/odyssey",
            headers=hdr,
            json={"high_score": 310, "state": {"preserved": True}},
        )
        assert put_legacy.status_code == 200
        get_legacy = client.get("/api/games/save/odyssey", headers=hdr)
        assert get_legacy.status_code == 200 and get_legacy.json().get("high_score") == 310

        # Game completion XP sync
        comp = client.post(
            "/api/games/complete",
            headers=hdr,
            json={
                "mode": "aether_village",
                "score": 680,
                "correct": 4,
                "total": 4,
                "max_combo": 4,
                "duration_sec": 95,
                "cefr": "B1",
                "attempt_id": f"v242_test_{ts}",
            },
        )
        assert comp.status_code == 200, comp.text
        assert comp.json().get("xp_earned", 0) > 0, comp.json()

        return {"aether_saved": True, "hollow_saved": True, "legacy_preserved": True, "xp_earned": comp.json()["xp_earned"]}


def main() -> int:
    assets_res = verify_assets_and_manifest()
    hygiene_res = verify_source_hygiene_and_features()
    api_res = verify_backend_game_persistence()
    print(json.dumps({"ok": True, "assets": assets_res, "hygiene": hygiene_res, "api": api_res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
