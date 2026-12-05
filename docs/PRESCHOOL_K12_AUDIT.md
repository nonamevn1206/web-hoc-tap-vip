# ZOPALISH — PRESCHOOL & K12 AUDIT REPORT

Date: `2026-12-04`  
Owned & Verified Scope:
- `scripts/expand_preschool_complete.py` (`data/ultra_curriculum.sqlite` expansion + `data/backups/` backup + `preschool_catalog.json` export)
- `web_portal/assets/v5-preschool/*.svg` (`134` XML-valid vector SVG files on disk, preserving all `41` existing SVGs including `elephant.svg`)
- `frontend_next/src/lib/melodyPlayer.ts` (polyphonic WebAudio melody + chord + timed lyric player with `zopaAudio.registerExternalStopper` & `zopaBus` integration)
- `frontend_next/src/pages/PreschoolWorldPage.tsx`
- `frontend_next/src/pages/K12AcademyPage.tsx`

---

## 1. Verified SQLite Inventory (`data/ultra_curriculum.sqlite`)

All counts below were directly queried from `data/ultra_curriculum.sqlite` after running `scripts/expand_preschool_complete.py` (with pre-run backup saved to `data/backups/ultra_curriculum_pre_preschool_20261204_234132.sqlite`):

| Table / Asset | Target | Verified Count | Breakdown & Integrity Notes |
|---|---:|---:|---|
| `preschool_themes` | `>= 30` | **`32`** | `3–4` (`10`), `4–5` (`11`), `5–6` (`11`) |
| `preschool_vocab` | `>= 500` | **`564`** | **`564/564` unique words** (`svg_asset`: `150`, `inline_scene`: `365`, `number_dots`: `17`, `color_swatch`: `16`, `shape_svg`: `16`); `elephant` mapped to `/assets/v5-preschool/elephant.svg`; `0` random fallbacks |
| `preschool_lessons` | `>= 150` | **`156`** | `3–4` (`52`), `4–5` (`52`), `5–6` (`52`) |
| `preschool_exercises` | `>= 1,000` | **`1,122`** | `9` distinct types: `sound_pick` (`156`), `picture_match` (`156`), `phonics_initial` (`156`), `phonics_medial` (`156`), `phonics_final` (`156`), `cvc_blend` (`156`), `cvc_segment` (`78`), `letter_trace` (`78`), `listening_comp` (`30`) |
| `preschool_stories` | `>= 100` | **`105`** | `35` per age band (`3–4`, `4–5`, `5–6`); `word_count` verified `82–89` (`50–200` target), EN + VI lines, semantic `cover_svg`, comprehension Q&A |
| `preschool_songs` | `>= 50` | **`52`** | `16` nursery rhymes + `10` counting/action songs + `26` A–Z phonics melodies; real `[note, beats]` arrays, BPM, musical key, chord progressions, timed karaoke lyrics |
| `preschool_videos` | `>= 100` | **`104`** | `20` safe `A1` catalog references from `omni_english.db` + `84` structured interactive animated video lessons (`0` broken embeds) |
| `preschool_activities` | `>= 20` | **`22`** | Interactive Memory Safari, Sound Hunt, 8-note WebAudio Xylophone, 52-Letter Trace, CVC Blend/Segment, Counting `1–20`, and themed mini-games |
| `k12_verified_units` | `190` | **`190`** | Preserved `190/190` intact across Grades `0–12` |
| `web_portal/assets/v5-preschool/*.svg` | `>= 41` | **`134`** | All `41` original SVGs preserved + `93` new semantic SVGs; `134/134` XML-valid |

---

## 2. Architecture & UI Highlights

### A. Real Polyphonic WebAudio Music (`frontend_next/src/lib/melodyPlayer.ts`)
- Lookahead WebAudio scheduler synthesizing shaped melody timbres (`music_box`, `marimba`, `piano_soft`, `ukulele_bell`) + harmonic chord accompaniment (`C`, `F`, `G`, `G7`, etc.) with real-time beat cursor and karaoke lyric line highlighting.
- Calls `zopaAudio.stopAll()` before playback, registers `zopaAudio.registerExternalStopper('melody-player', ...)` so TTS/MP3 and WebAudio melodies never overlap, and syncs `zopaBus.setAudioPlaying(...)` + `zopaBus.emitEvent('music_listen', ...)`.

### B. Preschool World (`frontend_next/src/pages/PreschoolWorldPage.tsx`)
- **Soft Aurora Glass + Khan Academy Kids**: Frosted Soft Aurora navigation tabs with `AnimatedTabUnderline`, crisp `.surface-paper` learning stage, `>= 72px` primary touch targets, zero countdown timers, and zero punitive scoring.
- **3 Age Pathways (`3–4 tuổi`, `4–5 tuổi`, `5–6 tuổi`)**, full **52 uppercase + lowercase letters (`A–Z` & `a–z`)** with animated SVG stroke-order demo + geometric path-coverage handwriting canvas, Letter Name vs Phonics Sound vs Example Word (`Elephant` -> `/assets/v5-preschool/elephant.svg`), `156` guided lessons / `1,122` interactive drills, CVC blending & segmenting, `105` bilingual stories, `52`-song WebAudio Jukebox, `104`-entry Video Corner, and `22` Activity Playground (`Memory Safari`, `Sound Hunt`, `8-note Xylophone`).
- **Zopa Mascot Integration**: Calls `zopaBus.setModuleContext('preschool')` and emits `discovering`, `answer_correct`, `answer_incorrect`, `story_read`, `music_listen`, and `lesson_complete`.

### C. K12 & CEFR Polish (`frontend_next/src/pages/K12AcademyPage.tsx`)
- **Soft Aurora Glass Filter Pills**: `Tiểu học` (Lớp 1–5), `THCS` (Lớp 6–9), `THPT` (Lớp 10–12), `Lộ trình CEFR Pre-A1–C2`, and `Ôn tập & Kiểm tra giữa kỳ/cuối kỳ`.
- Clean curriculum, grade, semester (`HK1`/`HK2`), unit objectives, vocabulary, grammar, dialogue/reading/listening, and interactive Midterm/Final revision views powered by `/api/k12/curriculum`, `/api/k12/semesters`, and `/api/ultra/k12-revision`.
- Sanitized learner-facing copy (zero developer jargon) and wired `zopaBus.setModuleContext('k12')` + quiz/unit completion reactions.

---

## 3. Verification Results

- `E:\OmniEnglish_AI\.venv\Scripts\python.exe -m py_compile E:\Zopalish_ULTRA\scripts\expand_preschool_complete.py`: **PASS** (exit `0`).
- `E:\OmniEnglish_AI\.venv\Scripts\python.exe E:\Zopalish_ULTRA\scripts\expand_preschool_complete.py`: **PASS** (exit `0`, all assertions passed).
- XML & DB integrity check across `134` SVGs and all `8` `preschool_*` tables: **PASS** (`0` invalid SVGs, `0` unmapped vocab visuals, `0` stories outside `50–200` words, `0` songs without notes/chords/lyrics).
- `test_final_release_gates.verify_preschool_static_and_live(None)`: **PASS** (`0 SVG_CYCLE fallback, 52/52 letters, 134 SVGs on disk (incl. elephant.svg)`).
- `cd E:\Zopalish_ULTRA\frontend_next; npx tsc --noEmit`: **PASS** (exit `0`, `0` TypeScript errors).
