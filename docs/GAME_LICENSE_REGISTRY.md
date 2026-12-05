# ZOPALISH — GAME LICENSE & ASSET AUDIT REGISTRY

Updated: `2026-12-04` · Evaluation Report: [`docs/GAME_CANDIDATE_EVALUATION.md`](GAME_CANDIDATE_EVALUATION.md)

## 1. Sandbox & Security Architecture

All imported open-source HTML5 games are mounted through [`SandboxedGameHost.tsx`](../frontend_next/src/games/SandboxedGameHost.tsx) inside an opaque-origin iframe:

- **Iframe Sandbox:** `sandbox="allow-scripts"` (strictly omits `allow-same-origin`, ensuring imported HTML5 games cannot read cookies, host DOM, or host `localStorage`).
- **Classic Script Loading:** All vendored HTML5 games load classic `<script src="...">` or IIFE bundles (zero `<script type="module">` CORS issues under opaque origins).
- **CSP Header Meta:** Strict Content Security Policy with `connect-src 'none'`, `media-src 'none'`, `object-src 'none'`, `base-uri 'none'`, zero `'unsafe-eval'`, and zero external CDNs.
- **Message Validation:** Host validates `event.source === iframeRef.current?.contentWindow` and strict schema (`source === 'zopalish-game'`, `gameId`, allowed event types) before calling `zopaAudio`, `zopaBus.emitEvent`, `PUT /api/games/save/{game_id}`, or `POST /api/games/complete`.

---

## 2. Flagship Vendored Open-Source HTML5 Games (MIT Verified)

### 2.1 TypeEmUp: Space Typing Shooter
- **Game ID:** `typeemup`
- **Upstream Repository:** `https://github.com/RednibCoding/TypeEmUp`
- **Audited Commit SHA:** `fea8cd5cbb2dd8faafd53c1279d683ede9f64cab`
- **License:** MIT License (`Copyright (c) 2025 Michael Binder`) — [`frontend_next/public/games/typeemup/LICENSE`](../frontend_next/public/games/typeemup/LICENSE)
- **Vendored & Adapted Files:** `index.html`, `styles.css`, `typeemup.bundle.js` (classic IIFE), `main.js`, `game.js`, `enemy.js`, `player.js`, `audio.js`, `zopalish-adapter.js`, `cover.svg`, `LICENSE`, `README.md`
- **Excluded Unverified Assets:** `public/music.mp3` (2.44 MB), `public/shoot.mp3`, `public/explosion.wav`, `public/click.wav` → replaced with procedural WebAudio `ZopaSFX`.
- **Zopalish Adaptations:** Live CEFR A1–C2 word packs with IPA & Vietnamese gloss, rotating lock-on targeting, Boss waves, toggleable on-screen mobile touch QWERTY keyboard, and `zopaBus` reaction emits.

### 2.2 Word Sokoban: Grammar Dungeon
- **Game ID:** `word_sokoban`
- **Upstream Repository:** `https://github.com/taniarascia/sokoban`
- **Audited Commit SHA:** `23ee71c46566506d85445130c78dfae2b6347792`
- **License:** MIT License (`Copyright (c) 2021 Tania Rascia`) — [`frontend_next/public/games/word-sokoban/LICENSE`](../frontend_next/public/games/word-sokoban/LICENSE)
- **Vendored & Adapted Files:** `index.html`, `styles.css`, `sokoban.js`, `zopalish-adapter.js`, `cover.svg`, `LICENSE`, `README.md`
- **Excluded Assets:** None (upstream was 100% pure JS/Canvas with zero external media or trackers).
- **Zopalish Adaptations:** 5 BFS/A*-verified multi-room dungeon levels, Part-of-Speech (`NOUN`, `VERB`, `ADJ`, `ADV`, `PREP`) word crates & pedestals, unlockable dungeon exit gate, mobile D-pad, Undo/Reset, procedural WebAudio SFX, and `ZOPA_GAME_READY` / `ZOPA_EVENT_RUN` adapter.

### 2.3 Little Explorers Memory Safari
- **Game ID:** `memory_safari`
- **Upstream Repository:** `https://github.com/mmenavas/memory-game`
- **Audited Commit SHA:** `7da33da0286588f5a4770a8f6ddab7ea20f28090`
- **License:** MIT License (`Copyright (c) 2017 Maximo Mena`) — [`frontend_next/public/games/memory-safari/LICENSE`](../frontend_next/public/games/memory-safari/LICENSE)
- **Vendored & Adapted Files:** `index.html`, `styles.css`, `memory.js`, `zopalish-adapter.js`, `cover.svg`, `LICENSE`, `README.md`
- **Excluded Unverified Assets:** `images/fruits/*.jpg`, `images/gear.png`, `images/card.svg` → stripped and replaced with 12 verified `/assets/v5-preschool/*.svg` illustrations (`apple.svg`, `ball.svg`, `cat.svg`, `dog.svg`, `duck.svg`, `elephant.svg`, `fish.svg`, `lion.svg`, `moon.svg`, `sun.svg`, `tiger.svg`, `whale.svg`).
- **Zopalish Adaptations:** Child-safe zero-timer flip-card boards (`3×2`, `4×3`, `4×4`), Picture-Picture and Picture-Phonics modes, and `ZOPA_PLAY_WORD` `postMessage` cue invoking `zopaAudio.playWord(...)` on the host.

---

## 3. Archived / Demoted MIT Prototypes (Default-OFF Legacy Shelf)

### 3.1 TypeBlaster (`typeblaster`)
- **Upstream:** `https://github.com/lijoraj-p-r/TypeBlaster` (`aee1e70d818715000464ae47d8c47ec42b7c0a39`, MIT 2025)
- **Status:** Demoted off flagship shelves; accessible only via default-OFF Archive toggle to preserve legacy `game_saves`. Unverified MP3/WAV files stripped.

### 3.2 Blob Knight (`blob_knight`)
- **Upstream:** `https://github.com/zixygit/blob-knight` (`afeb859970d8b339ae6134483b4e4877a076def3`, MIT 2026)
- **Status:** Demoted off flagship shelves; accessible only via default-OFF Archive toggle to preserve legacy `game_saves`. `js/steam.js` omitted/stubbed.

---

## 4. Zopalish Studio Original Game Modules

| Game ID | Title | Component | Cover Asset | License |
|---|---|---|---|---|
| `odyssey` | Word Odyssey RPG | `frontend_next/src/games/WordOdysseyCanvas.tsx` | `/assets/v53-art/game_word_odyssey.jpg` | Zopalish Studio Original |
| `typing_rush` | Typing Rush Starfighter | `frontend_next/src/games/TypingRushCanvas.tsx` | `/assets/v53-art/game_typing_rush.jpg` | Zopalish Studio Original |
| `sentence_builder` | Sentence Architect | `frontend_next/src/games/SentenceArchitectGame.tsx` | `/assets/v53-art/game_sentence_architect.jpg` | Zopalish Studio Original |
| `little_explorers` | Little Explorers Lab | `frontend_next/src/games/MiniGamesHub.tsx` | `/assets/v53-art/game_little_explorers.jpg` | Zopalish Studio Original |
| `spelling_kingdom` | Spelling Kingdom Castle | `frontend_next/src/games/MiniGamesHub.tsx` | `/assets/v53-art/game_spelling_kingdom.jpg` | Zopalish Studio Original |
| `english_life` | English Life Simulator | `frontend_next/src/games/MiniGamesHub.tsx` | `/assets/v53-art/game_english_life.jpg` | Zopalish Studio Original |
| `listening_adventure` | Listening Sonar Bathysphere | `frontend_next/src/games/MiniGamesHub.tsx` | `/assets/v53-art/game_listening_sonar.jpg` | Zopalish Studio Original |
| `arena` | 1v1 Vocab Arena | `frontend_next/src/pages/ArenaPage.tsx` | `/assets/v53-art/game_arena.jpg` | Zopalish Studio Original |
