# ZOPALISH — GAME SHORTLIST & CANDIDATE EVALUATION REPORT

Updated: `2026-12-04`  
Registry Counterpart: [`docs/GAME_LICENSE_REGISTRY.md`](GAME_LICENSE_REGISTRY.md)

---

## 1. Scoring Rubric & Non-Negotiable Gates

Every candidate is evaluated hands-on against source code, bundled assets, license files, and actual play loop using a 100-point rubric:

| Dimension | Max | Criteria |
|---|---:|---|
| **Controls & Responsiveness** | 20 | Physical keyboard, pointer/touch, IME safety, zero input traps, pause/resume |
| **Core Loop & Progression** | 25 | Multi-wave/level/room progression, failure/retry, meaningful challenge escalation |
| **Art Coherence & Visual Polish** | 20 | Coherent sprites/VFX/environment; rejects primitive rectangles/emojis over static images |
| **Learning Integration** | 15 | Clean CEFR A1–C2 word/sentence/POS injection, Vietnamese gloss/IPA without breaking gameplay |
| **Performance & Stability** | 10 | Smooth frame pacing, bounded particle/entity loops, clean teardown on exit |
| **Accessibility & Safety** | 10 | Reduced motion support, audio mute/pause, no trackers/ads, child-safe, strict `sandbox="allow-scripts"` |

**Non-Negotiable Gates (Pass/Fail before score applies):**
1. Verified OSI-compatible open-source license (`LICENSE` file present and compatible with self-hosting/modification).
2. Independent audit of all bundled media (`mp3`, `wav`, `png`, `jpg`, `svg`, fonts); any unverified third-party media must be stripped and replaced cleanly.
3. No trackers, telemetry beacons, cookies, Firebase/CDN scripts, or child-unsafe ads; strict `sandbox="allow-scripts"` + CSP isolation.

---

## 2. Candidate Evaluation Matrix

| Candidate | Source / Audited Commit SHA | License Gate | Media / Asset Audit | Total Score | Decision |
|---|---|---|---|---:|---|
| **TypeEmUp** (`RednibCoding/TypeEmUp`) | `fea8cd5cbb2dd8faafd53c1279d683ede9f64cab` | **PASS** (MIT, 2025 Michael Binder) | `public/music.mp3` (2.4MB), `shoot.mp3`, `explosion.wav`, `click.wav` stripped → replaced with procedural WebAudio `ZopaSFX`; bundled as classic IIFE `typeemup.bundle.js` | **86 / 100** | **APPROVED & VENDORED** (`public/games/typeemup/`) |
| **taniarascia/sokoban** (`taniarascia/sokoban`) | `23ee71c46566506d85445130c78dfae2b6347792` | **PASS** (MIT, 2021 Tania Rascia) | 100% pure Canvas & JS (`~11 KB`), zero third-party media, zero external trackers; adapted into 5-room **Word Sokoban** with POS pedestals + mobile D-pad | **85 / 100** | **APPROVED & VENDORED** (`public/games/word-sokoban/`) |
| **Memory Game** (`mmenavas/memory-game`) | `7da33da0286588f5a4770a8f6ddab7ea20f28090` | **PASS** (MIT, 2017 Maximo Mena) | Stripped unverified `images/fruits/*.jpg` & `images/gear.png`; replaced with 12 verified `/assets/v5-preschool/*.svg` assets + `postMessage` audio cue (`zopaAudio.playWord`) | **84 / 100** | **APPROVED & VENDORED** (`public/games/memory-safari/`) |
| **klevze/sokoban** (`klevze/sokoban`) | `210957e734e379ded0b6544f099abf99f5555055` | **PASS** (MIT, 2025 Gregor) | Bundled `firebase` client dependency + 12+ MB unverified audio (`Dreamcatcher.mp3`, `mixkit-cartoon-whistling-738.wav`, `369252__funwithsound__*.wav`) & PNG tilesets without asset-level licenses | **69 / 100** | **EVALUATED / NOT VENDORED** (Superseded by clean `taniarascia/sokoban`) |
| **Guess_Word** (`GziXnine/Guess_Word`) | `f46930576e2664e550f444a0da0a19304b89e635` | **PASS** (MIT, 2024 Ahmed Allam) | Uses external Google Fonts CDN (`fonts.googleapis.com`), small static word guesser without multi-stage progression or rich canvas feedback | **66 / 100** | **EVALUATED / NOT VENDORED** |
| **html5-rpg** (`aidiary/html5-rpg`) | `5580534154d58c9a3558db17692c803aab7d337d` | **PASS** (MIT, 2012 aidiary) | Legacy `http://www.google.com/jsapi` jQuery 1.3 loader, unverified `music/castle.mp3`, `field.mp3`, `*.wav`, and incomplete "Under construction..." demo map | **54 / 100** | **REJECTED** (Superseded by Zopalish `WordOdysseyCanvas.tsx`) |
| **TypeBlaster** (`lijoraj-p-r/TypeBlaster`) | `aee1e70d818715000464ae47d8c47ec42b7c0a39` | PASS (MIT, 2025) | `bgTheme.mp3` (25.7MB) + WAVs stripped; primitive geometric target circles | **62 / 100** | **DEMOTED / ARCHIVED** (Off flagship shelves; default-OFF Legacy toggle; saves preserved) |
| **Blob Knight** (`zixygit/blob-knight`) | `afeb859970d8b339ae6134483b4e4877a076def3` | PASS (MIT, 2026) | Procedural Canvas; Steamworks stubbed; primitive blob/box dungeon visuals | **64 / 100** | **DEMOTED / ARCHIVED** (Off flagship shelves; default-OFF Legacy toggle; saves preserved) |
| **OpenWorld RPG** (`SihanXU/openworld`) | Upstream repo | **FAIL** (`NOASSERTION` / mixed asset licensing) | ~695 MB weight; unverified third-party fonts/assets | — | **REJECTED** |
| **Forest Quest RPG** (`jgzuo/forest-quest-rpg`) | Upstream repo | **FAIL** (No `LICENSE` file) | Missing explicit redistribution/modification grant | — | **REJECTED** |

---

## 3. Detailed Notes on Vendored Flagship OSS Adaptations

### 3.1 TypeEmUp (`RednibCoding/TypeEmUp`, `fea8cd5c`) — **86 / 100**
- Classic IIFE bundle (`typeemup.bundle.js`) under `sandbox="allow-scripts"` + strict CSP (`connect-src 'none'`, `media-src 'none'`).
- Includes rotating lock-on brackets, 5-round Boss waves, live CEFR A1–C2 vocabulary + IPA + Vietnamese gloss, toggleable **on-screen mobile touch QWERTY bar**, and `zopaBus` reaction emits (`answer_correct`, `answer_incorrect`, `game_win`).

### 3.2 Word Sokoban (`taniarascia/sokoban`, `23ee71c4`) — **85 / 100**
- Adapted from MIT `taniarascia/sokoban` into a 5-room Grammar Dungeon where every room was BFS/A*-verified solvable.
- Players push labeled English word crates (`NOUN`, `VERB`, `ADJ`, `ADV`, `PREP`) onto matching Part-of-Speech pedestals to unlock the glowing Dungeon Gate, with mobile D-pad, `WASD`/Arrows, Undo (`Z`), Reset (`R`), procedural WebAudio SFX, and `ZOPA_GAME_READY` / `ZOPA_EVENT_WORD` / `ZOPA_EVENT_RUN`.

### 3.3 Memory Safari (`mmenavas/memory-game`, `7da33da0`) — **84 / 100**
- Adapted from MIT `mmenavas/memory-game` using 12 verified `/assets/v5-preschool/*.svg` illustrations (`apple`, `ball`, `cat`, `dog`, `duck`, `elephant`, `fish`, `lion`, `moon`, `sun`, `tiger`, `whale`).
- Zero timers/pressure for young learners; supports `Picture & Picture` (3–4 yrs) and `Picture & Phonics Word` (4–6+ yrs) across `3×2`, `4×3`, `4×4` boards, delegating spoken pronunciation to `zopaAudio.playWord(...)` via `ZOPA_PLAY_WORD`.

### 3.4 Demoted / Archived Prototypes (`typeblaster` & `blob_knight`)
- Kept off flagship shelves behind the default-OFF **"Legacy / Archived Prototypes"** toggle while preserving existing user saves in `game_saves` and `user_progress`.
