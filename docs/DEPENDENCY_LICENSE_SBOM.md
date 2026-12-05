# ZOPALISH V5.6 — DEPENDENCY, GAME & ASSET LICENSE SBOM

- **Project:** Zopalish ULTRA (`V5.6`)
- **Inventory Date:** `2026-12-04`
- **Sources Parsed:**
  - [`requirements.txt`](file:///e:/Zopalish_ULTRA/requirements.txt)
  - [`frontend_next/package.json`](file:///e:/Zopalish_ULTRA/frontend_next/package.json)
  - [`android_app/app/build.gradle.kts`](file:///e:/Zopalish_ULTRA/android_app/app/build.gradle.kts)
  - [`docs/GAME_LICENSE_REGISTRY.json`](file:///e:/Zopalish_ULTRA/docs/GAME_LICENSE_REGISTRY.json) & [`docs/GAME_CANDIDATE_EVALUATION.md`](file:///e:/Zopalish_ULTRA/docs/GAME_CANDIDATE_EVALUATION.md)
  - [`web_portal/assets/`](file:///e:/Zopalish_ULTRA/web_portal/assets) & [`web_portal/vendor/`](file:///e:/Zopalish_ULTRA/web_portal/vendor)
  - [`data/resource_registry.sqlite`](file:///e:/Zopalish_ULTRA/data/resource_registry.sqlite)

---

## 1. Python Backend Dependencies (`requirements.txt`)

| Package Spec | Installed Version (`.venv`) | License | Role |
|---|---:|---|---|
| `fastapi>=0.115.0` | `0.165.0` | `MIT` | ASGI web framework & API routers |
| `uvicorn[standard]>=0.30.0` | `0.55.0` | `BSD-3-Clause` | ASGI server runtime |
| `httpx>=0.27.0` | `0.29.0` | `BSD-3-Clause` | Async HTTP client |
| `pydantic>=2.9.0` | `2.14.4` | `MIT` | Schema validation & serialization |
| `youtube-transcript-api>=0.6.2` | `1.2.5` | `MIT` | Caption extraction for YouTube learning |
| `yt-dlp>=2024.12.0` | `2026.11.23` | `Unlicense` | Authorized video metadata/stream resolution |
| `edge-tts>=6.1.12` | `7.4.2` | `LGPL-3.0-only AND MIT` | Neural UK/US/AU/VI TTS audio synthesis |
| `aiosqlite>=0.20.0` | `0.22.1` | `MIT` | Async SQLite access |
| `pyjwt>=2.9.0` | `2.15.1` | `MIT` | HS256 JWT token signing & verification |
| `bcrypt>=4.2.0` | `5.1.0` | `Apache-2.0` | Password hashing |
| `websockets>=13.0` | `17.4` | `BSD-3-Clause` | WebSocket support (2-player Arena) |
| `python-multipart>=0.0.12` | `0.0.34` | `Apache-2.0` | Multipart upload parsing |
| `python-docx>=1.1.2` | `1.2.0` | `MIT` | `.docx` worksheet import |
| `google-auth[requests]>=2.29` | *(Docker / runtime install)* | `Apache-2.0` | Google OAuth ID token verification |

---

## 2. Frontend Next Dependencies (`frontend_next/package.json`)

### Runtime Dependencies
| Package | Spec | Installed | License | Purpose |
|---|---|---|---:|---|
| `react` | `^18.3.1` | `18.3.1` | `MIT` | UI rendering runtime |
| `react-dom` | `^18.3.1` | `18.3.1` | `MIT` | DOM renderer |
| `framer-motion` | `^11.15.0` | `11.18.2` | `MIT` | Motion catalog (`M-001`..`M-053`) |
| `lucide-react` | `^0.469.0` | `0.469.0` | `ISC` | UI iconography |

### Development & Build Dependencies
| Package | Spec | Installed | License | Purpose |
|---|---|---|---:|---|
| `typescript` | `^5.7.2` | `5.9.3` | `Apache-2.0` | Static type checking |
| `vite` | `^6.0.7` | `6.4.6` | `MIT` | Dev server & production bundler |
| `@vitejs/plugin-react` | `^4.3.4` | `4.7.0` | `MIT` | React fast-refresh & JSX transform |
| `tailwindcss` | `^3.4.17` | `3.4.19` | `MIT` | Utility CSS framework |
| `postcss` | `^8.4.49` | `8.5.34` | `MIT` | CSS pipeline |
| `autoprefixer` | `^10.4.20` | `10.7.1` | `MIT` | Vendor prefixing |
| `@types/react` | `^18.3.0` | `18.3.32` | `MIT` | TypeScript React types |
| `@types/react-dom` | `^18.3.0` | `18.3.7` | `MIT` | TypeScript ReactDOM types |

---

## 3. Legacy Web Portal Offline Vendor Bundles (`web_portal/vendor/`)

| File | Size (bytes) | License | Upstream |
|---|---:|---|---|
| `web_portal/vendor/tailwindcss.js` | `407,279` | `MIT` | Tailwind Labs Inc. |
| `web_portal/vendor/lucide.min.js` | `521,198` | `ISC` | Lucide Contributors |
| `web_portal/vendor/chart.umd.min.js` | `205,749` | `MIT` | Chart.js Contributors (`v4.4.4`) |

---

## 4. Android App Dependencies (`android_app/app/build.gradle.kts`)

| Artifact | Version | License | Role |
|---|---:|---|---|
| `androidx.core:core-ktx` | `1.15.0` | `Apache-2.0` | Kotlin Android core extensions |
| `androidx.appcompat:appcompat` | `1.7.0` | `Apache-2.0` | AppCompatActivity & theming |
| `androidx.webkit:webkit` | `1.12.1` | `Apache-2.0` | AndroidX WebView support |
| `androidx.swiperefreshlayout:swiperefreshlayout` | `1.1.0` | `Apache-2.0` | Pull-to-refresh gesture |
| `com.google.android.material:material` | `1.12.0` | `Apache-2.0` | Material components |

---

## 5. Games License & Candidate Evaluation Matrix

Sources: [`docs/GAME_LICENSE_REGISTRY.json`](file:///e:/Zopalish_ULTRA/docs/GAME_LICENSE_REGISTRY.json) & [`docs/GAME_CANDIDATE_EVALUATION.md`](file:///e:/Zopalish_ULTRA/docs/GAME_CANDIDATE_EVALUATION.md).
All imported HTML5 games run strictly inside `SandboxedGameHost.tsx` (`sandbox="allow-scripts"`, opaque origin, `connect-src 'none'`, `media-src 'none'`, `object-src 'none'`, validated `postMessage` origin/schema).

### Imported & Evaluated Open-Source Games
| Game ID | Upstream / Commit SHA | License | Bundled Media Audit | Hub Status |
|---|---|---|---|---|
| `typeemup` | `RednibCoding/TypeEmUp` (`fea8cd5cbb2dd8faafd53c1279d683ede9f64cab`) | `MIT` (`Copyright (c) 2025 Michael Binder`, `public/games/typeemup/LICENSE`) | Unverified `music.mp3`, `shoot.mp3`, `explosion.wav`, `click.wav` **stripped**; replaced with procedural WebAudio `ZopaSFX` | **Approved (`84/100`) — Vendored** |
| `typeblaster` | `lijoraj-p-r/TypeBlaster` (`aee1e70d818715000464ae47d8c47ec42b7c0a39`) | `MIT` (`Copyright (c) 2025 Lijoraj.p.r`, `public/games/typeblaster/LICENSE`) | Unverified `bgTheme.mp3` & WAV SFX **stripped**; replaced with procedural WebAudio synth | **Demoted (`62/100`) — Hidden behind default-OFF Legacy toggle** |
| `blob_knight` | `zixygit/blob-knight` (`afeb859970d8b339ae6134483b4e4877a076def3`) | `MIT` (`Copyright (c) 2026 zixygit`, `public/games/blob-knight/LICENSE`) | `js/steam.js` & desktop wrappers omitted; 100% procedural Canvas & WebAudio SFX | **Demoted (`64/100`) — Hidden behind default-OFF Legacy toggle** |

### Rejected / Reference-Only Upstream Candidates
| Candidate | License / Gate Finding | Decision |
|---|---|---|
| `OpenWorld RPG` (`SihanXU/openworld`) | `NOASSERTION` / mixed asset licensing (~695 MB) | **REJECTED** |
| `Forest Quest RPG` (`jgzuo/forest-quest-rpg`) | No `LICENSE` file | **REJECTED** |
| `Typing Defender` (`umarfarookm/typing-defender`) | No verified `LICENSE` | **REJECTED** |
| `TypeDuel` (`8tp/typeduel`) | No `LICENSE` file; unverified backend | **REJECTED** (replaced by Zopalish FastAPI/WS Arena) |
| `BrowserQuest` (`mozilla/browserquest`) | `MPL-2.0` code / `CC BY-SA 3.0` art (archived) | **REJECTED** (reference only) |
| `ZType` (`phoboslab.org/games`) | Proprietary / no OSS redistribution license | **BENCHMARK REFERENCE ONLY** (zero code/assets copied) |
| `Monkeytype` (`monkeytypegame/monkeytype`) | `GPL-3.0` copyleft | **UX REFERENCE ONLY** (zero code/assets copied) |

### Zopalish Studio Original Game Modules (`8` modules)
- `Word Odyssey RPG` (`WordOdysseyCanvas.tsx`), `Typing Rush Classic` (`TypingRushCanvas.tsx`), `Sentence Architect` (`SentenceArchitectGame.tsx`), `Little Explorers Lab`, `Spelling Kingdom Forge`, `English Life Simulator`, `Listening Sonar Quest` (`MiniGamesHub.tsx`), and `1v1 Vocab Arena` (`ArenaPage.tsx` + `backend/arena_multiplayer_routes.py`) — all **Zopalish Studio Original**.

---

## 6. Lexical, Curriculum & Literary Datasets

| Dataset / Store | Location | License / Provenance | Governance Notes |
|---|---|---|---|
| **OVDP TudienAnhViet (`anhviet.txt`)** | `data/vocab_vi_overlay.sqlite` (imported from `.cache/lexical_sources/`) | **GPL-3.0** (Free Software Foundation) | `source_license='GPL-3.0'` preserved; auto matches tagged separately (`Tự động xác thực`) from `Đã duyệt thủ công` (`human_curated`). |
| **Project Gutenberg Classics** | `data/omni_english.db` (`immersion_stories`) | **Public Domain** | Preceded in default UI by `12` original curated V5 stories (`v5_verified_stories`). |
| **Google Drive Reference Catalog (`SRC-01..SRC-10`)** | `data/resource_registry.sqlite` (`1,717` metadata items) | **`rights_unverified`** | Strictly `publication_eligible = 0`; zero files republished; Teacher Trần Đức Lâm attribution preserved on `SRC-04..SRC-07`. |

---

## 7. `web_portal/assets/` Complete Media & Provenance Inventory

Verified across `18` asset directories + `3` root brand icons (`363` total files, `75,431,848` bytes):

| Directory / File | File Count | Total Size (bytes) | Formats | License & Provenance |
|---|---:|---:|---|---|
| `web_portal/assets/v53-art/` | `16` | `15,639,831` | `.jpg` (16) | **Zopalish Studio Original** (`game_*.jpg`, `story_*.jpg`, `hero_studio.jpg`) |
| `web_portal/assets/v43-photos/` | `37` | `7,714,178` | `.jpg` (34), `.png` (2), `.json` (1) | **CC0 / Public Domain / CC BY / CC BY-SA** (`36` photos verified in `photos_manifest.json`: `10` Public domain, `9` CC BY-SA 4.0, `4` CC BY-SA 2.0, `3` CC BY 4.0, `3` CC BY 3.0, `2` CC0, `2` CC BY 2.0, `1` CC0 1.0, `1` CC BY-SA 3.0, `1` PDM-owner; NC/ND excluded) |
| `web_portal/assets/v42-photos/` | `1` | `3,405` | `.json` (1) | Metadata manifest referencing CC0-1.0 / Public Domain photos in `v05/` and `master-practice/` |
| `web_portal/assets/v5-preschool/` | `41` | `36,308` | `.svg` (41) | **Zopalish Studio Original** internal vector graphics (`elephant.svg` + 40 semantic preschool SVGs) |
| `web_portal/assets/v5-game-art/` | `10` | `7,716` | `.svg` (10) | **Zopalish Studio Original** internal vector graphics (`GAME_ASSET_MANIFEST.md`) |
| `web_portal/assets/v5-stories/` | `6` | `4,159` | `.svg` (6) | **Zopalish Studio Original** internal vector graphics |
| `web_portal/assets/v47-storyboards/` | `22` | `162,768` | `.svg` (22) | **Zopalish Studio Original** Cambridge Part 7 storyboards |
| `web_portal/assets/ielts-writing/` | `6` | `16,493` | `.svg` (6) | **Zopalish Studio Original** Task 1 academic chart SVGs |
| `web_portal/assets/v43-speech/` | `81` | `5,633,073` | `.mp3` (80), `.json` (1) | **Synthetic Neural Speech** (`edge-tts`, `audio_provenance="synthesized_speech_neural_edge"` in `speech_manifest.json`) |
| `web_portal/assets/v42-speech/` | `28` | `12,074,474` | `.wav` (28) | **Synthetic Speech** (`synthesized_speech_sapi`, Windows System.Speech) |
| `web_portal/assets/v47-speech/` | `3` | `379,008` | `.mp3` (3) | **Synthetic Neural Speech** (`edge-tts` UK/US/VI samples) |
| `web_portal/assets/aptis-audio/` | `19` | `14,626,698` | `.wav` (19) | **Synthetic Speech** (labeled `synthesized_speech_sapi`, never misrepresented as official British Council audio) |
| `web_portal/assets/aptis-speaking/` | `13` | `2,664,737` | `.wav` (10), `.png` (3) | **Synthetic Speech & Curated Visuals** (paired with `v43-photos` / `v05` CC0 scenes) |
| `web_portal/assets/toeic-speaking/` | `11` | `5,103,516` | `.wav` (11) | **Synthetic Speech** (practice prompts, never represented as official ETS recordings) |
| `web_portal/assets/cambridge-speaking/` | `3` | `1,521,262` | `.wav` (3) | **Synthetic Speech** (practice prompts) |
| `web_portal/assets/master-practice/` | `22` | `5,550,352` | `.wav` (20), `.png` (1), `.json` (1) | `astronaut.png` (**Public Domain / NASA**, `photos.json`) + `20` synthetic practice `.wav` tracks |
| `web_portal/assets/ultra-audio/` | `16` | `819,904` | `.wav` (16) | **Synthetic Speech** (local curriculum TTS tracks) |
| `web_portal/assets/v05/` | `25` | `3,278,126` | `.mp3` (21), `.png` (4) | `4` photos (**CC0-1.0**: `coffee.png`, `chelsea.png`, `brick.png`, `grass.png`) + `21` synthetic curriculum `.mp3` tracks |
| Root brand icons (`zopalish-*.png`) | `3` | `195,840` | `.png` (3) | **Zopalish Studio Original** (`zopalish-icon-192.png`, `zopalish-icon-512.png`, `zopalish-logo.png`) |

---

## 8. Compliance Summary

1. **Zero GPL/Proprietary Contamination in Frontend Bundle:** `frontend_next` uses exclusively `MIT`, `ISC`, and `Apache-2.0` packages; `TypeEmUp`, `TypeBlaster`, and `Blob Knight` are `MIT`-licensed with unverified upstream audio stripped.
2. **Strict Separation of Unverified Sources:** `data/resource_registry.sqlite` (`SRC-01..SRC-10`) remains `rights_unverified` (`publication_eligible = 0`) and excluded from public routes and `Dockerfile`.
3. **Honest Audio/Photo Provenance:** Synthesized SAPI/Edge-TTS audio is explicitly labeled as synthetic; Wikimedia/Openverse photographs preserve per-file creator, license, source URL, and SHA-256 in `photos_manifest.json`.
