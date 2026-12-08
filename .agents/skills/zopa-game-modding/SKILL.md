---
name: zopa-game-modding
description: Permissive-license HTML5 game packaging, GPL exclusion, Zopa v25 bridge telemetry, ZopaQuest English integration, and LF SHA-256 verification skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: gamehub
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Game Modding (Coding-Agent Skill)

> Scope distinction: Coding-agent packaging guide in `.agents/skills/` (distinct from runtime `game_quest_generator` skill).

## Key Paths
- `scripts/package_v25_8_games.py`, `frontend_next/public/games/NEW_GAME_MANIFEST.json`, `frontend_next/public/games/zopa-v25-bridge.js`
- `frontend_next/src/games/zopaGameInput.ts`, `frontend_next/src/pages/GameWorldPage.tsx`, `backend/zopagamehub_routes.py`

## Execution Workflow
1. Audit upstream licenses first; strictly reject GPL (`GPL-2.0`, `GPL-3.0`) and allow only MIT, BSD, Apache-2.0, Unlicense, or CC0.
2. Normalize `index.html` line endings to LF (`\n`), inject `zopa-v25-bridge.js` with `data-game-id`, and strip insecure `http://` external font/tracker links.
3. Verify active `<canvas>` / stage rendering and `0` console errors in headless Chrome CDP before adding to manifests.
4. Synchronize `NEW_GAME_MANIFEST.json`, `GAME_LICENSE_MANIFEST.json`, `GAME_CONTROL_MATRIX.json`, `zopaGameInput.ts`, and `zopagamehub_routes.py`.

## Safety & Security Guardrails
- Never pass raw JWTs or user secrets into game iframe bridges; keep retired legacy IDs returning HTTP `410`.

## Acceptance Criteria
- `scripts/test_v25_3_games_and_quest.py` and `scripts/validate_v25_release_gate.py` pass cleanly.
