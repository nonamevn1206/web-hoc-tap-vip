# Zopalish Arcade Cloud Integration Report

- **Generated (UTC):** `2026-12-05T08:08:00Z`
- **Target Version:** `15.2.0-arcade` (`UNIFIED-ROOT-AUTH-OCR-ARCADE-20261205`)
- **Connected Google Drive Account:** `dobietday12062007@gmail.com` (via existing `gdrive` OAuth plugin; zero OAuth secrets exposed in repo)

---

## 1. Google Drive Resource Verification, SHA-256 & Deduplication

All 5 Drive bundles were downloaded read-only (`gdrive readonly download`) and verified with `zipfile.ZipFile.testzip()` (`CRC_BAD=None`) against `manifest.json` inside `Zopalish_Arcade_Starter_v1.zip`:

| Drive Resource ID | Name | Size | ZIP SHA-256 | Deduplication Verdict |
|---|---|---:|---|---|
| `1ChXib0bWPIW_1IGyo3fQZuZ8YTc6eDoG` | `Zopalish_Arcade_Starter_v1.zip` | `5,443 B` | `a5db10ccf355ff5e3ecf1fc4399a8d171405a6ce5f6e937542ee5433fd65543f` | **Canonical Master Archive** (contains `README.md`, `manifest.json`, and all 6 assets) |
| `1Ujc_1jZGRNXFWqelVvP5ahvlzWzkVDRn` | `Zopalish_GAMES_v1.zip` | `2,500 B` | `—` | Exact duplicate of `GAMES/arcade.html` (`2ec28fae...`) — deduplicated |
| `1xH1IKjJksiL5Xi7_fM1szhYtie8b7JqZ` | `Zopalish_ANIMATIONS_v1.zip` | `601 B` | `376b8877acacc2b8ce09170e0c7fb6f7ff617a438598b499e23b948a4c2788f8` | Exact duplicate of `ANIMATIONS/motion.css` (`9613d5f7...`) — deduplicated |
| `14yqXt8F6vGliU1yMsDNw29F4bAZYr2Og` | `Zopalish_GAME_ASSETS_v1.zip` | `822 B` | `—` | Exact duplicate of `shield.svg`, `star.svg`, `gem.svg` — deduplicated |
| `1lUY124J2mswsr1ctudEagBSmphn6adDg` | `Zopalish_UI_ASSETS_v1.zip` | `431 B` | `aba3b0fe277b9e54b3b008df2fd6ffcb062534f61c57757e6614a525df6b82f9` | Exact duplicate of `UI_ASSETS/tokens.css` (`0cff2482...`) — deduplicated |

### Canonical File Hashes Verified Against `manifest.json` (`6/6 MATCH`)

| Archive Path | Target Location in App | Size (B) | SHA-256 |
|---|---|---:|---|
| `GAME_ASSETS/shield.svg` | `frontend_next/public/assets/arcade/shield.svg` | `270` | `c9135e508e138fe5a71e2fb7b98922a390e84f67d385659db02f3dd1df138b85` |
| `GAME_ASSETS/star.svg` | `frontend_next/public/assets/arcade/star.svg` | `212` | `c0d2f361de1d072249293d96a9bf200d423ca0af88e81b6c7c404b5c148b743c` |
| `GAME_ASSETS/gem.svg` | `frontend_next/public/assets/arcade/gem.svg` | `265` | `157084db1942421494fb74a54da2b9d7bc2f8f43d8eabb45f6d12f9fe35640b3` |
| `UI_ASSETS/tokens.css` | Merged into `frontend_next/src/games/zopalishArcade.css` | `560` | `0cff248265af4c482611bda09e246f0e71b5d287b0b5938cb057cd7fcdfff7b1` |
| `ANIMATIONS/motion.css` | Merged into `frontend_next/src/games/zopalishArcade.css` | `1,124` | `9613d5f71242ff94ba2eed4db059d1638545d20f85167c0675748f7b1b46b54d` |
| `GAMES/arcade.html` | Upgraded into 4 React/Vite interactive modes in `ZopalishArcadeQuest.tsx` | `4,946` | `2ec28fae89fe08fb206190558d3bf7d548186a4071cc5eca28ebf77a4d7cbcdc` |

---

## 2. Two Drive Root IDs Reconciliation (Zero Deletions)

| Drive Folder ID | Folder Name | Created (UTC) | Contents Observed | Status |
|---|---|---|---|---|
| `197Prw0azxdcxBczCFGCcmATPk0-fB2LT` | `ZOPALISH_CLOUD` | `2026-12-05T06:55:31Z` | `32` canonical numbered folders (`01_DATABASE_SNAPSHOTS` .. `32_RESOURCE_COVERAGE_REPORTS`), `44` uploaded artifacts (`340,396,794` B) | **PRIMARY APPROVED ROOT** (`ZOPALISH_GDRIVE_ROOT_ID`) |
| `15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL` | `ZOPALISH_CLOUD` | `2026-12-05T07:45:12Z` | `32` unnumbered folders (`GAMES`, `ANIMATIONS`, `GAME_ASSETS`, `AI_DATA`, ...) holding the ChatGPT Arcade Starter ZIPs | **PRESERVED UNTOUCHED** (`0` Drive items deleted) |

---

## 3. React/Vite & Backend Architecture Upgrade

1. **4 Integrated React Arcade Modes (`frontend_next/src/games/ZopalishArcadeQuest.tsx` + `GameWorldPage.tsx`):**
   - `arcade_memory` (**Arcade Memory Match**): 3D card flip animations (`rotateY(180deg)`), EN ↔ VI semantic pairing, combo streak shield protection, speaker playback, and end-of-round SRS capture.
   - `arcade_sentence` (**Arcade Sentence Builder**): Tactile word-tile assembly with undo/clear/audio playback sourced from verified `v5_game_sentences` / `game_sentences` / `k12_vocab_items`.
   - `arcade_spelling` (**Arcade Spelling Quest**): Anvil letter tiles + physical keyboard typing, Vietnamese meaning, IPA hint, and spell-trap resilience.
   - `arcade_listening` (**Arcade Listening Lab**): Dual-speed UK/US pronunciation (`zopaAudio.playWord` + offline `speechSynthesis` fallback) with 4 interactive choices.
2. **Upgraded Lighting, Characters & Collectibles:**
   - Integrated `ZopaDolphinRig` live mood reactions (`curious`, `happy`, `celebrating`, `encouraging`, `listening`), WebAudio feedback SFX, Liquid Glass lighting/shadows, and `/assets/arcade/{star,gem,shield}.svg` collectibles.
3. **Full Backend & Turso Persistence:**
   - Registered all 4 modes in `/api/games/catalog` and `/api/games/round` (`backend/server.py`), wired `POST /api/games/complete` (XP, Level, streaks, `user_progress`), `GET/PUT /api/games/save/{game_id}` (collectible wallet persistence), `POST /api/srs/add` (one-click SRS saving), and 4 live achievements in `GameWorldPage.tsx`.
