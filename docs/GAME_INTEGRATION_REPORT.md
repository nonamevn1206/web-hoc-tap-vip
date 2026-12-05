# Game Integration & Integrity Report — Zopalish ULTRA

- **Audited Workspace:** `E:\Zopalish_ULTRA`
- **Audit Branch:** `release/soft-aurora-zopa` (branched from `main` at `0d968b435f3b45ccc54dfd1b3cacc580406ebf29`)
- **Frontend Verification:** `npx tsc --noEmit` in `E:\Zopalish_ULTRA\frontend_next` -> **exit code 0**
- **Primary Hub:** `frontend_next/src/pages/GameWorldPage.tsx` (`GAME_CATALOG`, `SandboxedGameHost`, React Flagship Stages, `#arena` route)

---

## 1. Executive Summary

| Verification Area | Status | Evidence & Notes |
|---|---|---|
| Flagship Catalog & Covers | **PASS** | 11 flagship entries in `GAME_CATALOG` (`GameWorldPage.tsx`), all backed by illustrated JPGs in `web_portal/assets/v53-art/*.jpg` (917 KB–1.11 MB) or dedicated SVG covers in `frontend_next/public/games/*/cover.svg` (3.1–4.1 KB). Zero broken placeholder art. |
| Legacy Prototypes Isolation | **PASS** | `typeblaster` and `blob_knight` have `isLegacyPrototype: true` and remain hidden behind the default-OFF `showLegacy` (`useState(false)`) toggle in the left library rail (`Legacy / Archived Prototypes`). |
| Vendored OSS Licenses & Attribution | **PASS** | All 5 vendored game directories under `frontend_next/public/games/` contain intact `LICENSE` (MIT) and `README.md` files, plus an interactive **License & Attribution** modal in `SandboxedGameHost.tsx` displaying repo URL, commit SHA, author, year, excluded unverified assets, and full MIT license text. |
| Iframe Sandboxing & Classic Scripts | **PASS (with prod CSP note)** | `SandboxedGameHost.tsx` renders `<iframe sandbox="allow-scripts" allow="fullscreen">` (no `allow-same-origin` — opaque origin). All 5 vendored `index.html` files load classic `<script src="...">` bundles (zero `<script type="module">` CORS failures). See §5 for production CSP origin note on `onrender.com` / HTTPS origins. |
| Word Odyssey RPG | **PASS** | `frontend_next/src/games/WordOdysseyCanvas.tsx`: 24×16 tilemap (`BASE_MAP`, 48px tiles, 1152×768 world) with terrain collision (`isTileBlocked`, `collidesAt`), wooden bridges, NPC guild shrine, treasure spots, 4 biome palettes, and boss battle challenges fed by `/api/games/world-data`. |
| English Life Simulator (7 Venues) | **PASS** | `frontend_next/src/games/MiniGamesHub.tsx` (`EnglishLifePanel`, `VENUE_TABS`, `VENUE_HOTSPOTS`, `detectScenarioVenue`): all 7 required venues (`Café`, `School`, `University`, `Shops`, `Airport`, `Hotel`, `Workplace`) with 3 clickable hotspots each, animated SVG NPC (`AnimatedLifeNpcSvg`), branching dialogues, and UK/US TTS. |
| 1v1 Vocab Arena (2P WebSocket) | **PASS** | `GameWorldPage.tsx` routes `arena` (`isExternalRoute: true`) to `window.location.hash = '#arena'` (`App.tsx` -> `ArenaPage`). `ArenaPage.tsx` connects via `buildArenaWsUrl()` to `/ws/arena/{code}` (`backend/server.py` `ws_arena_multiplayer_room` -> `backend/arena_multiplayer_routes.py`), plus AI Practice Bot tab. |

---

## 2. Complete Game Catalog Inventory (`GameWorldPage.tsx`)

### 2.1 Active Flagship Games (11 Entries)

| ID | Title | Runtime | Cover Asset | CEFR | Age Group | Educational Integration |
|---|---|---|---|---|---|---|
| `odyssey` | Word Odyssey RPG | React Canvas (`WordOdysseyCanvas.tsx`) | `/assets/v53-art/game_word_odyssey.jpg` (951,960 B) | A1–C1 | Primary – Adult | Quests from `/api/games/world-data`, vocab/listening/sentence boss challenges, `/api/games/save/odyssey` & `/api/games/complete` |
| `word_sokoban` | Word Sokoban: Grammar Dungeon | Sandboxed Iframe (`./games/word-sokoban/index.html`) | `./games/word-sokoban/cover.svg` (3,952 B) | A1–C2 | Primary – Adult | Push word crates onto POS pedestals (`NOUN`, `VERB`, `ADJ`, `ADV`, `PREP`) across 5 chambers; CEFR words injected via `ZOPA_INIT_PACK` |
| `typeemup` | TypeEmUp: Space Typing Shooter | Sandboxed Iframe (`./games/typeemup/index.html`) | `./games/typeemup/cover.svg` (4,104 B) | A1–C2 | Primary – Adult | Lock-on typing waves & Boss every 5 rounds; CEFR vocab + IPA + Vietnamese gloss via `ZOPA_INIT_PACK` & `ZOPA_EVENT_WORD` |
| `memory_safari` | Little Explorers Memory Safari | Sandboxed Iframe (`./games/memory-safari/index.html`) | `./games/memory-safari/cover.svg` (3,107 B) | Pre-A1 / A1 | Preschool & Primary | 3×2 / 4×3 / 4×4 Picture & Phonics flip-card modes, no countdown timer; delegates slow 0.72x pronunciation to host via `ZOPA_PLAY_WORD` -> `zopaAudio.playWord` |
| `typing_rush` | Typing Rush Starfighter | React Canvas (`TypingRushCanvas.tsx`) | `/assets/v53-art/game_typing_rush.jpg` (1,117,976 B) | A1–C1 | Primary – Adult | Full-sentence typing runner measuring WPM & accuracy from `/api/games/sentences` |
| `sentence_builder` | Sentence Architect | React Canvas (`SentenceArchitectGame.tsx`) | `/assets/v53-art/game_sentence_architect.jpg` (1,016,943 B) | A1–C1 | Primary – Adult | Token drag/tap/type bridge construction puzzle with contraction-aware normalization (`normalizeEquivalentSentence`) |
| `spelling_kingdom` | Spelling Kingdom Castle | React Canvas + Anvil (`MiniGamesHub.tsx`) | `/assets/v53-art/game_spelling_kingdom.jpg` (923,232 B) | A2–C1 | Primary – Adult | Knight castle climb with UK/US 1.0x & 0.65x audio, clickable letter anvil tiles, trap notes |
| `english_life` | English Life Simulator | React Interactive Scene (`MiniGamesHub.tsx`) | `/assets/v53-art/game_english_life.jpg` (1,032,179 B) | A1–B2 | Teen – Adult | 7 venues (`Café`, `School`, `University`, `Shops`, `Airport`, `Hotel`, `Workplace`), 3 hotspots/venue, branching NPC dialogue & tone feedback |
| `listening_adventure` | Listening Sonar Bathysphere | React Canvas (`MiniGamesHub.tsx`) | `/assets/v53-art/game_listening_sonar.jpg` (917,949 B) | A1–C1 | Mọi lứa tuổi | 5×2 Bathysphere trench grid + rotating acoustic radar synced with UK/US normal & 0.65x audio clues |
| `little_explorers` | Little Explorers Lab | React Canvas (`MiniGamesHub.tsx`) | `/assets/v53-art/game_little_explorers.jpg` (1,074,989 B) | Pre-A1 / A1 | Preschool & Primary | Child-safe untimed letter tracing canvas + phonics picture matching (`/assets/v5-preschool/*.svg`) |
| `arena` | 1v1 Vocab Arena | Route `#arena` (`ArenaPage.tsx`) | `/assets/v53-art/game_arena.jpg` (977,423 B) | A1–C2 | Primary – Adult | Real-time 2-player rooms over `/ws/arena/{code}` + REST fallback & AI Practice Bot mode |

### 2.2 Archived Legacy Prototypes (Hidden by Default)

| ID | Title | Runtime | Cover Asset | Toggle State |
|---|---|---|---|---|
| `typeblaster` | TypeBlaster (Archived Prototype) | Sandboxed Iframe (`./games/typeblaster/index.html`) | `./games/typeblaster/cover.svg` (3,370 B) | Hidden (`isLegacyPrototype: true`, `showLegacy = false` default) |
| `blob_knight` | Blob Knight (Archived Prototype) | Sandboxed Iframe (`./games/blob-knight/index.html`) | `./games/blob-knight/cover.svg` (3,488 B) | Hidden (`isLegacyPrototype: true`, `showLegacy = false` default) |

---

## 3. Vendored OSS Games: License, Origin, Excluded Assets & Controls

All 5 vendored games reside under `frontend_next/public/games/` and are hosted exclusively through `SandboxedGameHost.tsx`.

1. **TypeEmUp: Space Typing Shooter** (`frontend_next/public/games/typeemup/`)
   - **Upstream:** `https://github.com/RednibCoding/TypeEmUp` @ commit `fea8cd5cbb2dd8faafd53c1279d683ede9f64cab`
   - **License:** MIT (`Copyright (c) 2025 Michael Binder`) — verified in `typeemup/LICENSE`.
   - **Stripped Unverified Assets:** `public/music.mp3`, `public/shoot.mp3`, `public/explosion.wav`, `public/click.wav` replaced with procedural WebAudio SFX.
   - **Scripts:** Classic `<script src="zopalish-adapter.js">` + `<script src="typeemup.bundle.js">` (no ES module CORS issue).
   - **Controls:** Type target word letters to lock on & shoot; `Tab` to switch target; `Esc` to pause; optional mobile touch keyboard (`#mobileKb`).

2. **Word Sokoban: Grammar Dungeon** (`frontend_next/public/games/word-sokoban/`)
   - **Upstream:** `https://github.com/taniarascia/sokoban` @ commit `23ee71c46566506d85445130c78dfae2b6347792`
   - **License:** MIT (`Copyright (c) 2021 Tania Rascia`; adaptation `Copyright (c) 2026 Zopalish`) — verified in `word-sokoban/LICENSE`.
   - **Stripped Unverified Assets:** Zero external media/trackers; procedural WebAudio & HTML5 Canvas tileset.
   - **Scripts:** Classic `<script src="zopalish-adapter.js">` + `<script src="sokoban.js">`.
   - **Controls:** `WASD` / Arrow Keys or mobile D-pad (`#dpadUp/Down/Left/Right`), `Z` undo, `R` reset room, `Esc` pause.

3. **Little Explorers Memory Safari** (`frontend_next/public/games/memory-safari/`)
   - **Upstream:** `https://github.com/mmenavas/memory-game` @ commit `7da33da0286588f5a4770a8f6ddab7ea20f28090`
   - **License:** MIT (`Copyright (c) 2017 Maximo Mena`; adaptation `Copyright (c) 2026 Zopalish`) — verified in `memory-safari/LICENSE`.
   - **Stripped Unverified Assets:** `images/fruits/*.jpg` and `images/gear.png` stripped and replaced by 12 verified `/assets/v5-preschool/*.svg` assets (`apple.svg`, `ball.svg`, `cat.svg`, `dog.svg`, `duck.svg`, `elephant.svg`, `fish.svg`, `lion.svg`, `moon.svg`, `sun.svg`, `tiger.svg`, `whale.svg` — all verified present in `web_portal/assets/v5-preschool/`).
   - **Scripts:** Classic `<script src="zopalish-adapter.js">` + `<script src="memory.js">`.
   - **Controls:** Click/tap cards to flip; mode toggles (`3×2 Dễ`, `4×3 Vừa`, `4×4 Khám phá`; `Hình & Hình` / `Hình & Từ Phonics`); audio toggle & restart.

4. **TypeBlaster (Archived Legacy Prototype)** (`frontend_next/public/games/typeblaster/`)
   - **Upstream:** `https://github.com/lijoraj-p-r/TypeBlaster` @ commit `aee1e70d818715000464ae47d8c47ec42b7c0a39`
   - **License:** MIT (`Copyright (c) 2025 Lijoraj.p.r`) — verified in `typeblaster/LICENSE`.
   - **Stripped Assets:** `assets/bgTheme.mp3`, `assets/ClickSound.wav`, `assets/explotionSound.wav`, `AboutDev.html`.
   - **Scripts:** Classic `<script src="zopalish-adapter.js">` + `<script src="main.js">`.

5. **Blob Knight (Archived Legacy Prototype)** (`frontend_next/public/games/blob-knight/`)
   - **Upstream:** `https://github.com/zixygit/blob-knight` @ commit `afeb859970d8b339ae6134483b4e4877a076def3`
   - **License:** MIT (`Copyright (c) 2026 zixygit`) — verified in `blob-knight/LICENSE`.
   - **Stripped Assets:** `js/steam.js` (Steamworks bridge), `src-tauri/`, Playwright fixtures.
   - **Scripts:** Classic `<script src="js/*.js">` + `<script src="zopalish-rpg-adapter.js">`.

---

## 4. Security & Educational Telemetry Integration

- **Iframe Sandbox:** `SandboxedGameHost.tsx` renders `<iframe sandbox="allow-scripts" allow="fullscreen">` (lines 674–683). Because `allow-same-origin` is omitted, the iframe runs in an opaque origin with **no access** to parent `document`, `window.localStorage`, `document.cookie`, or JWT tokens.
- **PostMessage Validation:** `SandboxedGameHost.tsx` (`onMessage`, lines 319–457) checks `event.source === iframeRef.current.contentWindow`, `data.source === 'zopalish-game'`, `data.gameId === gameId`, and validates/clamps numeric telemetry (`score`, `accuracy`, `stageOrDepth`, `wordsCompleted`, `totalClamped` `[1..50]`) before calling `apiPut('/api/games/save/{gameId}')` and `apiPost('/api/games/complete')`.
- **Audio Focus:** Mounting/unmuting a sandboxed game invokes `cancelAllHostTts()` (`zopaAudio.stopAll()` + `window.speechSynthesis.cancel()`), preventing overlapping host TTS with in-game audio.
- **GameWorldPage.tsx Polish Applied:** Expanded catalog search filter (`GameWorldPage.tsx` lines 558–565) to match `item.subtitle` and `item.categoryLabel` in addition to `item.title` and `item.desc`, improving discoverability for terms like `"Sokoban"`, `"Bathysphere"`, `"Phonics"`, or `"2-Player"`.

---

## 5. Known Limitations & Recommendations

1. **Iframe Meta-CSP `'self'` vs Opaque Origin / Production HTTPS Hosts:**
   Each vendored `index.html` under `frontend_next/public/games/*/index.html` embeds:
   `default-src 'self' http://127.0.0.1:* http://localhost:*; script-src 'self' http://127.0.0.1:* http://localhost:*; ... img-src 'self' data: http://127.0.0.1:* http://localhost:*; connect-src 'none';`
   In browsers where `<iframe sandbox="allow-scripts">` (opaque origin `null`) evaluates `'self'` against the opaque origin rather than the document URL origin, `http://127.0.0.1:* http://localhost:*` covers local dev (`8089`/`8090`), whereas production HTTPS hosts (`https://web-hoc-tap-vip.onrender.com`, `https://zopalish.id.vn`) rely on the browser treating `'self'` as the document URL's scheme+host. Recommend verifying all 3 active vendored iframes (`typeemup`, `word-sokoban`, `memory-safari` — especially `/assets/v5-preschool/*.svg` image loading in `memory-safari`) over HTTPS on Render staging, and explicitly adding `https:` or the production origin if any Chromium CSP warning appears.
2. **Relative `./games/...` Resolution vs Trailing Slash on `/next`:**
   `SandboxedGameHost.tsx` uses `./games/<slug>/index.html` and `./games/<slug>/cover.svg`. `backend/server.py` (lines 8712–8721) mounts both `/games` (`NEXT_DIST_DIR/games`) and `/next` (`NEXT_DIST_DIR`), so both `/next` (`./games/...` -> `/games/...`) and `/next/` (`./games/...` -> `/next/games/...`) resolve cleanly. Note that `frontend_next/dist` must be rebuilt (`npm run build`) before Docker packaging so updated assets/code are included.
3. **2P Arena In-Memory Room State:**
   `backend/arena_multiplayer_routes.py` stores `_ARENA_ROOMS` in-memory in a single Python process. Multi-worker Uvicorn scaling would require Redis/DB room state; single-worker Render Docker deployment (`Dockerfile` CMD) works directly with in-memory rooms.
