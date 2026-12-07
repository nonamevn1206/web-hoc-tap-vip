"""Machine-enforceable Zopalish V25.0 Release Gate Validator.

Fails non-zero if any legacy game remains on disk, IDs collide, required evidence reports are missing,
fake placeholders are present, mascot accepted rejected models, or BUG_REGISTER/RELEASE_GATE fail.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

LEGACY_SLUGS = {
    "neverwell-moor",
    "gothicvania-cemetery",
    "blob-knight",
    "memory-safari",
    "typeblaster",
    "typeemup",
    "word-sokoban",
    "shared",
}


def validate_gate(root: Path, reports_dir: Path, public_games: Path, dist_games: Path | None = None) -> dict:
    # 1. Zero legacy games or pixel_games on disk
    for bad in LEGACY_SLUGS | {"GAME_LICENSE_MANIFEST.json", "zopa-game-bridge.js"}:
        if (public_games / bad).exists():
            raise AssertionError(f"FAIL: Retired legacy path still present in {public_games}: {bad}")
        if dist_games and (dist_games / bad).exists():
            raise AssertionError(f"FAIL: Retired legacy path still present in {dist_games}: {bad}")
    if (root / "frontend_next" / "public" / "assets" / "pixel_games").exists():
        raise AssertionError("FAIL: Legacy pixel_games folder still exists in public/assets")

    # 2. Required JSON evidence reports
    req_files = [
        "OLD_GAME_INVENTORY.json",
        "GAME_RETIREMENT_REPORT.json",
        "NEW_GAME_MANIFEST.json",
        "GAME_ACCEPTANCE.json",
        "MEDIA_COVERAGE_AUDIT.json",
        "MEDIA_SYNC_E2E_REPORT.json",
        "MASCOT_SHORTLIST_V25_0.json",
        "BUG_REGISTER.json",
        "RELEASE_GATE.json",
    ]
    loaded: dict[str, dict] = {}
    for fname in req_files:
        fp = reports_dir / fname
        if not fp.is_file():
            raise AssertionError(f"FAIL: Missing required release gate report: {fp}")
        loaded[fname] = json.loads(fp.read_text(encoding="utf-8"))

    # 3. Disjointness OLD vs NEW + manifest SHA checks
    old_inv = loaded["OLD_GAME_INVENTORY.json"]
    old_ids = {g["id"] for g in old_inv.get("retired_games", [])}
    old_slugs = {g["slug"] for g in old_inv.get("retired_games", [])}
    old_upstreams = {g["upstream"] for g in old_inv.get("retired_games", []) if g.get("upstream", "").startswith("http")}

    ret_rep = loaded["GAME_RETIREMENT_REPORT.json"]
    if ret_rep.get("active_legacy_games") != 0 or ret_rep.get("playable_legacy_routes") != 0 or ret_rep.get("user_data_loss") != 0:
        raise AssertionError(f"FAIL: GAME_RETIREMENT_REPORT not clean: {ret_rep}")

    new_man = loaded["NEW_GAME_MANIFEST.json"]
    new_games = new_man.get("games") or []
    if len(new_games) < 2 or new_man.get("active_legacy_games") != 0:
        raise AssertionError("FAIL: Need >= 2 new games and 0 active legacy games in NEW_GAME_MANIFEST.json")

    for g in new_games:
        if g["id"] in old_ids or g["slug"] in old_slugs or g.get("upstream_url") in old_upstreams:
            raise AssertionError(f"FAIL: Lineage collision with legacy game: {g['id']}")
        idx = public_games / g["slug"] / "index.html"
        cov = public_games / g["slug"] / "cover.png"
        if not idx.is_file() or not cov.is_file():
            raise AssertionError(f"FAIL: Missing game build files for {g['slug']}")
        idx_bytes = idx.read_bytes()
        raw_sha = hashlib.sha256(idx_bytes).hexdigest()
        lf_sha = hashlib.sha256(idx_bytes.replace(b"\r\n", b"\n")).hexdigest()
        if g.get("index_sha256") not in (raw_sha, lf_sha):
            raise AssertionError(f"FAIL: SHA-256 mismatch for {idx}")

    # 4. Real Gameplay Acceptance check (zero forged/empty play)
    game_acc = loaded["GAME_ACCEPTANCE.json"]
    acc_games = game_acc.get("games") or []
    if len(acc_games) < 2:
        raise AssertionError("FAIL: Fewer than 2 accepted games in GAME_ACCEPTANCE.json")
    for ag in acc_games:
        if ag.get("status") != "PASS" or not ag.get("quest_claimed_via_real_play"):
            raise AssertionError(f"FAIL: Game acceptance failed or missing real quest proof: {ag}")
        shot_val = str(ag.get("screenshot") or "")
        shot_path = Path(shot_val) if Path(shot_val).is_absolute() else (root / shot_val)
        if not shot_val or not shot_path.is_file():
            raise AssertionError(f"FAIL: Missing gameplay screenshot evidence for {ag.get('id')}: {shot_path}")

    # 5. Media Clock & Audit checks
    cov_audit = loaded["MEDIA_COVERAGE_AUDIT.json"]
    if int(cov_audit.get("placeholder_detected") or 0) != 0:
        raise AssertionError(f"FAIL: Placeholders detected in MEDIA_COVERAGE_AUDIT.json: {cov_audit.get('placeholder_detected')}")
    sync_e2e = loaded["MEDIA_SYNC_E2E_REPORT.json"]
    bb = sync_e2e.get("baby_bear", {})
    if bb.get("init", {}).get("idleActiveIdx") != -1 or not bb.get("init", {}).get("hasBabyBear") or bb.get("init", {}).get("hasBrotherJohn"):
        raise AssertionError(f"FAIL: Baby Bear media clock regression detected: {bb.get('init')}")

    # 6. Mascot Gate check (reject old GLBs & verify OWNER_ACCEPTED=0)
    mascot = loaded["MASCOT_SHORTLIST_V25_0.json"]
    if mascot.get("owner_accepted") != 0:
        raise AssertionError("FAIL: OWNER_ACCEPTED must stay 0 until explicit user sign-off")
    for bad_glb in ("Dolphin.glb", "RobotExpressive.glb", "Fox.glb"):
        if (root / "frontend_next" / "public" / "assets" / "mascot" / bad_glb).exists():
            raise AssertionError(f"FAIL: Rejected mascot file still exists: {bad_glb}")

    # 7. Bug register completeness E01..E11
    bug_ids = {b["id"] for b in loaded["BUG_REGISTER.json"].get("bugs", [])}
    missing_bugs = {f"E{i:02d}" for i in range(1, 12)} - bug_ids
    if missing_bugs:
        raise AssertionError(f"FAIL: BUG_REGISTER.json missing entries: {sorted(missing_bugs)}")

    # 8. Release Gate statuses check
    rg = loaded["RELEASE_GATE.json"]
    for gname in ("G0_RETIRE", "G1_G3_NEW_GAMES_BUILD", "G4_G6_REAL_GAMEPLAY_CHROME", "MEDIA_P0_CLOCK_AND_AUDIT", "MASCOT_M0_M3_2D_CUTOUT_AND_STAGING"):
        st = (rg.get("gates") or {}).get(gname, {}).get("status")
        if st != "PASS":
            raise AssertionError(f"FAIL: Mandatory release gate {gname} status={st!r}")

    return {"ok": True, "games_verified": [ag["id"] for ag in acc_games], "owner_accepted": rg.get("owner_accepted")}


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate Zopalish V25.0 Release Gate")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--reports-dir", default=None)
    ap.add_argument("--public-games", default=None)
    ap.add_argument("--dist-games", default=None)
    args = ap.parse_args()

    root = Path(args.root)
    reports_dir = Path(args.reports_dir) if args.reports_dir else root / "docs" / "v24_reports"
    public_games = Path(args.public_games) if args.public_games else root / "frontend_next" / "public" / "games"
    dist_games = Path(args.dist_games) if args.dist_games else (root / "frontend_next" / "dist" / "games" if (root / "frontend_next" / "dist" / "games").exists() else None)
    try:
        res = validate_gate(root, reports_dir, public_games, dist_games)
        print(json.dumps(res, indent=2))
        return 0
    except AssertionError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
