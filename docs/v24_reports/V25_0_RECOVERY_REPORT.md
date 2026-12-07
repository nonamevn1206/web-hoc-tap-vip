# ZOPALISH MASTER V25.0 — REAL GAME EXECUTION LOCK RECOVERY REPORT

- **Release Tag:** `ZOPALISH-V25.0-20261207` (`build_id: "ZOPALISH-V25.0-20261207-real-game-lock"`)
- **OWNER_ACCEPTED:** `0` (Owner physical visual inspection & 15-minute manual playtest remain pending before `OWNER_ACCEPTED=1`)
- **Production URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Service Worker Cache:** `zopalish-root-v25-0` (`frontend_next/public/sw.js`)
- **Android Build Version:** `versionName = "2.3.0"`, `versionCode = 5` (`android_app/app/build.gradle.kts`, CI artifact `Zopalish-Android-v2.3.0-debug.apk`)

---

## 1. G0 — Legacy Game Retirement & User Data Preservation (`PASS`)

- **Retired Count:** `20` legacy games retired (`neverwell_moor`, `gothicvania_cemetery`, `lexicon_hollow`, `aether_village`, `blob_knight`, `memory_safari`, `typeblaster`, `typeemup`, `word_sokoban`, `arcade_*`, etc.) across `21` deleted paths (`docs/v24_reports/GAME_RETIREMENT_REPORT.json`).
- **Production Legacy Enforcement:**
  - `active_legacy_games = 0`
  - `playable_legacy_routes = 0`
  - `legacy_game_preloads = 0`
  - `user_data_loss = 0`
  - Legacy `/games/*` & `/assets/pixel_games/*` routes and `/api/v25/gamehub/session` return `410 Gone` for retired game IDs.
  - Historical learner records stay isolated read-only behind `/api/v25/gamehub/legacy-history` (database tables preserved: `omni_english.db` `vocab=261470`, `k12_vocab_items=5620`; `ultra_curriculum.sqlite` `v5_game_sentences=124`, `v5_game_odyssey_quests=4`, `preschool_vocab=564`).
- **Offline Backup Archive:** `assets_staging/legacy_games_backup_v25_0/legacy_games_archive_v25_0.tar.gz` (`624` files archived, SHA-256 `ffba5c9a17a0d87350c7384f447804c1006af21be4caaf914a28a82f6f5693d6`).

---

## 2. G1–G3 — 3 New Verified Open-Source Games (`PASS`)

Source & build manifest: `docs/v24_reports/NEW_GAME_MANIFEST.json` (`frontend_next/public/games/NEW_GAME_MANIFEST.json`).

| Game ID | Title | Upstream Repo | Pinned Commit SHA | License | Built Size / Files | `index.html` SHA-256 |
|---|---|---|---|---|---:|---|
| `hellshard` | HELLSHARD: Dark Fantasy Roguelite | `https://github.com/JaynusHUB/hellshard` | `3385d9c84c13d977c6b842c57d917939cd1e1677` | MIT (Code/Generated) + CC0 Art (`CREDITS.md`) | `9,831,677 B` / `396` files | `8c8ac2fef5047c8d74377a1ae7b0f40b24613ce4ca5c94dda6ab26df92aeb555` |
| `infernal_ascent` | Infernal Ascent: Dungeon Crawler RPG | `https://github.com/JohnVonDrashek/dungeon-crawler-now` | `c64ee3c6247eafd9f0efa09403b111a6925232c7` | MIT | `3,640,512 B` / `84` files | `0aa22dbd18d01c7af2021de87e9bfe61e8201a86b14cae080679577aa002aa47` |
| `embervale` | Embervale: A Fox Tale | `https://github.com/NicholasAryelFerreira/embervale` | `4f6f53f4f847118ba58e478e5edb0ba930d048ec` | MIT (100% code-generated pixel art & chiptune) | `185,390 B` / `9` files | `546956166a0c4c1a0218de80b4fc4e1a5317b1e60b4dac7ecaf7930c79e762b9` |

---

## 3. G4–G6 — Launcher UI, Anti-Cheat Bridge & Real Chrome Gameplay Proof (`PASS`)

- **UI Architecture:**
  - `frontend_next/src/pages/GameWorldPage.tsx`: Dark Steam Big Picture / Xbox Game Pass style library + featured card + isolated read-only legacy XP panel.
  - `frontend_next/src/games/GamePlayerHost.tsx`: Full-viewport game canvas, touch D-pad & action buttons, collapsible `English Inside Gameplay` drawer (zero blocking popups, zero fake `WPM/Wave` HUD, zero `"Gửi Enter vào Game"`).
- **Anti-Cheat Session & Telemetry (`backend/zopagamehub_routes.py`, `frontend_next/public/games/zopa-v25-bridge.js`):**
  - HMAC-signed session tokens via `/api/v25/gamehub/{catalog,session,state,event,legacy-history}`.
  - Real `event.isTrusted` input counting, canvas activity, active-playtime gates (HTTP `422` when telemetry thresholds are unmet), and `event_id` idempotency.
- **Real Chrome CDP Gameplay Evidence (`scripts/qa_v25_real_games_and_mascot.py`, `docs/v24_reports/GAME_ACCEPTANCE.json`):**
  - `hellshard`: `13s · 10 thao tác`, quest claimed via real play, `0` console errors, `0` HTTP 404/500 — `qa_v25_game_hellshard.png` + `qa_v25_hellshard_gameplay.webm` (`58,410 B`).
  - `infernal_ascent`: `14s · 8 thao tác`, clicked `NEW GAME` into `The Hub`, quest claimed via real play, `0` console errors, `0` HTTP 404/500 — `qa_v25_game_infernal_ascent.png` + `qa_v25_infernal_ascent_gameplay.webm` (`71,414 B`).
  - `embervale`: `11s · 8 thao tác`, Fox movement & gameplay verified, quest claimed via real play, `0` console errors, `0` HTTP 404/500 — `qa_v25_game_embervale.png` + `qa_v25_embervale_gameplay.webm` (`45,569 B`).

---

## 4. Mascot Polish — 2D Cutout & 4 CC0 3D Staging Candidates (`PASS`, `OWNER_ACCEPTED=0`)

Source manifest: `docs/v24_reports/MASCOT_SHORTLIST_V25_0.json`.
- **Production Default (`#companion` & `PlacementTestStudio.tsx`):** Replaced ugly white-box square JPEG avatar with transparent alpha-matted PNG cutout `frontend_next/public/assets/brand/zopa-official-cutout.png` (`qa_v25_mascot_2d_polished.png`).
- **Rejected Legacy 3D Removed:** `Dolphin.glb`, `RobotExpressive.glb`, `Fox.glb` deleted.
- **4 CC0 1.0 Quaternius Staging Candidates (3D preview toggle, `OWNER_ACCEPTED=0`):**
  - `aqua_chibi` (`ZopaAquaChibi.gltf`) — rendered across 4 angles: `qa_v25_mascot_aqua_{front,side,back,three_quarter}.png`.
  - `bubble_fish` (`ZopaBubbleFish.gltf`) — `qa_v25_mascot_bubble_fish.png`.
  - `chibi_dragon` (`ZopaChibiDragon.gltf`) — `qa_v25_mascot_chibi_dragon.png`.
  - `chibi_cat` (`ZopaChibiCat.gltf`) — `qa_v25_mascot_chibi_cat.png`.

---

## 5. Release Gate & Automated Verification Results (`docs/v24_reports/RELEASE_GATE.json`)

- `scripts/check_frontend_budget.py`: `initial_js_gzip_bytes = 145692` (`<= 256000`), `16` required assets verified (`exit 0`).
- `scripts/test_v25_release_gate.py`: anti-cheat & negative fixture rejection PASS (`exit 0`).
- `scripts/validate_v25_release_gate.py`: validated `hellshard`, `infernal_ascent`, `embervale`, `owner_accepted: 0` (`exit 0`).
- `scripts/test_v24_9_media_and_oauth.py`: `MEDIA_SYNC_E2E`, `PRESCHOOL_AND_TRANSCRIPT_ALIGNMENT` (`52` songs, `20` YouTube videos, `14` Baby Bear cues, `cov=0.54`), `MEDIA_CLOCK_REGRESSION`, `LISTENING_AND_DB_AUDIT` (`228` checked, `0` placeholders), `OAUTH_VALIDATION_HEALTH` PASS (`exit 0`).
- `scripts/test_v24_6_zopaspeech.py`: `placeholder_detected: 0`, `pronunciation_score: 80.0` (`exit 0`).
- `scripts/test_v24_2_games.py`, `scripts/test_v24_6_gamehub.py`, `scripts/test_v24_classroom_game.py`: `active_legacy_games: 0`, `3` new games PASS (`exit 0`).
- `scripts/test_v24_2_ocr_exams_perf.py`: `36.00MB` streaming, pagination `total=512, p50=28.81ms, p95=39.45ms` PASS (`exit 0`).
- `scripts/scan_repo_secrets_and_rights.py`: `0` working-tree secret matches, `0` git-history secret matches, `0` forbidden tracked files (`exit 0`).

---

## 6. Honest Remaining Blockers & Untested Items

- `OAUTH_E08_LIVE_CONFIG = BLOCKED` (`docs/v24_reports/BUG_REGISTER.json`): Waiting for valid `GOOGLE_CLIENT_ID` & `GOOGLE_CLIENT_SECRET` environment variables on Render.
- `ANDROID_PHYSICAL_DEVICE = NOT_TESTED`: No physical Android device/emulator attached to local Windows runner (`ANDROID_HOME` unset); APK (`v2.3.0`, `versionCode=5`) builds via GitHub Actions `android-build-check`.
- `OWNER_ACCEPTED = 0`: Extended 15-minute manual playtest and final 3D mascot candidate selection await owner approval.
