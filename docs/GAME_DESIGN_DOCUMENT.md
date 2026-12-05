# ZOPALISH V5.0 — GAME DESIGN DOCUMENT

Build ID: `V5.0-20261204-r1` · Engine: Shared HTML5 2D Canvas `requestAnimationFrame` Loop (`web_portal/js/game_world.js`)

## Core Architecture
- **Rendering Loop:** Delta-time (`dt` clamped to `<= 0.05s`) `requestAnimationFrame` canvas loop with live rolling 500ms FPS telemetry badge (`#gw-fps-badge`).
- **Lifecycle & Accessibility:** Automatic pause on `window.blur`, `document.visibilitychange`, and `Esc`; full listener + audio + RAF teardown on workspace change; Reduced Motion speed scaling toggle (`prefers-reduced-motion` aware).
- **Audio & Feedback:** Procedural WebAudio synthesizer (`key`, `hit`, `combo`, `miss`, `victory`) + neural UK/US TTS pronunciation (`OmniTTS.playWordAccent`).
- **Keyboard Safety:** `e.isComposing`-safe physical keyboard controller respecting focused form inputs.
- **Per-User Persistence:** Server-owned `PUT/GET /api/games/save/{game_id}` bound to verified `zopa_sid` / JWT identity in `game_saves`, plus XP/streak updates via `POST /api/games/complete`.

## Implemented Modes (7 Flagship Vertical Slices)
1. **Word Odyssey RPG (`odyssey`)**: `4` CEFR regions (Willow Village A1, Azure Harbor A2, Clockwork Citadel B1, Sky Observatory B2), WASD/Arrow/Click tile movement, NPC dialogues with TTS, animated boss battles (Vocab, Grammar, Sentence, Listening), inventory charms.
2. **Typing Rush Starfighter (`typing_rush`)**: Space runner fed by `/api/games/sentences` (`124` pure English sentences), live WPM + Accuracy % + Combo multiplier + Practice/Challenge toggle.
3. **Sentence Architect (`sentence_builder`)**: Animated Sky Bridge canvas + repaired pure-English tokens from `v5_game_sentences`; supports Click Tiles, HTML5 Drag-and-Drop, and Physical Keyboard entry (`Enter` / `Backspace`).
4. **Little Explorers Lab (`little_explorers`)**: Pastel Canvas letter tracing (`A–E, S`) with pointer strokes + slow child-friendly `0.65x` TTS phonics feedback.
5. **Spelling Kingdom Forge (`spelling_kingdom`)**: Anvil spark particle FX + IPA/Vietnamese clues + direct keyboard or multi-choice rune forging.
6. **English Life Simulator (`english_life`)**: `4` branching role-play conversations (London Café, Heathrow Check-in, Riverside Hotel, Oxford Seminar) with tone analysis badges.
7. **Listening Sonar Quest (`listening_adventure`)**: Animated acoustic radar + `1.0x`/`0.65x` Neural TTS dictation challenges.
