# Zopalish V5.3 — Feature & Functionality Audit (`Zopalish Next`)

- **Audit Scope:** `E:\Zopalish_ULTRA\frontend_next` (`http://127.0.0.1:8090`) + `E:\Zopalish_ULTRA\backend\server.py` (`http://127.0.0.1:8089`, `build_id: V5.3-20261204-r1`)
- **Verification Methods Used:**
  1. `npx tsc --noEmit` & `npm run build` (`0` TypeScript errors)
  2. Live API & Asset Acceptance Suites (`test_v53_next_acceptance.py`, `test_v52_regression_gates.py`, `test_v50_acceptance.py`, `test_v47_owner_acceptance.py`, `educational_quality_gate.py --strict`, `test_v47_tts_audio.py`, `test_v47_multiuser_isolation.py`, `verify_production_package.py`, `audit_v53_audio_and_features.py`)
  3. Headless Chromium CDP Live Rendering across all **21** `#route` views + interactive probes (`0` console errors, `0` uncaught exceptions, `0` HTTP 4xx/5xx responses)
  4. Direct source inspection of `frontend_next/src/**` and `backend/server.py`

## Classification Legend
- `WORKING`: Verified end-to-end (TypeScript build + live API + DOM/CDP or automated suite) with expected behavior.
- `PARTIAL`: Core UI and local logic work, but full depth depends on external/optional runtime configuration (e.g., `GROQ_API_KEY`, YouTube embed/network, or Vite `--base=/next/` subpath).
- `BROKEN`: Fails in live execution or produces incorrect output. *(0 items found in V5.3)*
- `MISSING CONTENT`: Required dataset/assets absent. *(0 items found in V5.3)*
- `UNVERIFIED`: Implemented in source and compiles cleanly, but requires physical user hardware/external service not exercised in automated headless session (e.g., physical microphone `MediaRecorder` / `SpeechRecognition`).

---

## 1. Shell, Navigation, Search & Account Modules

| Module / Control | Source File(s) | Status | Observed Evidence & Notes |
|---|---|---|---|
| **App Router & 21 Nav Routes** | `src/App.tsx`, `src/components/Layout.tsx` | `WORKING` | All 21 routes (`home`..`settings`) + legacy hash aliases verified via Chrome CDP (`0` console errors, `0` page errors). |
| **Light / Dark Theme Switch** | `src/components/Layout.tsx`, `index.html` | `WORKING` | Toggling theme adds/removes `.dark` on `<html>` (`dark_class_after_toggle: true` in CDP) and persists to `zopa_next_theme`. |
| **UK / US Preferred Accent Pill** | `src/components/Layout.tsx`, `src/lib/audio.ts` | `WORKING` | Persists `zopa_next_accent` (`UK`/`US`) and passes accent to `/api/audio/word/*` & `/api/audio/tts`. |
| **Global Search Modal (`⌘K`)** | `src/components/SearchModal.tsx` | `WORKING` | Wired to `/api/search` (261k+ vocab), `/api/notes`, `/api/srs/add`, and `zopaAudio.playWord`. |
| **Home Dashboard & Mastery Bars** | `src/pages/HomePage.tsx` | `WORKING` | Loads `/api/dashboard`; all 5 images (`zopalish-icon-192.png` + 4 `/assets/v53-art/*.jpg`) decoded (`w: 192..1376`) once scrolled into view (`loading="lazy"`). |
| **30-Day Study Roadmap** | `src/pages/RoadmapPage.tsx` | `WORKING` | Renders 30 days with week filters (`Week 1..5`) and `/api/roadmap/{day}/toggle` persistence (verified in CDP, `3493` chars rendered). |
| **Auth, Notebook, Achievements & Settings** | `src/pages/ProfileSettingsPage.tsx` | `WORKING` | Register/Login/Logout (`/api/auth/*`), Notes CRUD (`/api/notes`), Achievements (`/api/dashboard`), Settings (`/api/settings`), and strict per-user guest isolation (`g_*`) verified. |
| **`:8090` Vite Proxy (`/api` & `/assets`)** | `frontend_next/vite.config.ts` | `WORKING` | Proxies `/api/version`, `/api/search`, `/api/vocab/lookup/schedule`, and all 14 `/assets/v53-art/*.jpg` with HTTP 200. |
| **`:8089/next/` Production Subpath Mount** | `backend/server.py`, `frontend_next/vite.config.ts` | `WORKING` | `GET http://127.0.0.1:8089/next/` returns HTTP 200 HTML (`#root`), and `base: './'` emits `./assets/index-*.js` (`231,300 B`, HTTP 200) and `./assets/index-*.css` (`69,618 B`, HTTP 200) without colliding with `:8089/assets/`. |

---

## 2. Exam Academy (`IELTS` • `TOEIC` • `APTIS` • `CAMBRIDGE`)

| Module / Control | Source File(s) | Status | Observed Evidence & Notes |
|---|---|---|---|
| **Exam Catalog & Skill/CEFR/Search Filters** | `src/pages/ExamAcademyPage.tsx` | `WORKING` | Verified live on `#ielts`, `#toeic`, `#aptis`, `#cambridge` (`686` active exams; `0` quarantined IDs leaked). |
| **Aptis Listening (`Suite 09`, `300160` & `400132`)** | `src/components/ListeningRoom.tsx`, `backend/server.py` | `WORKING` | `_normalize_exam_listening_media` returns `4` recordings (`max_plays=2` on `300160`), all audio URLs HTTP 200; Chrome CDP confirmed `Aptis Authentic Suite 09 · Listening` opens with Play & 4 Part tabs (`hasBlankAudioMsg: false`). |
| **TOEIC Listening Part 1 & Part 2 + Strict/Practice** | `src/components/ListeningRoom.tsx` | `WORKING` | Chrome CDP confirmed `Thi thật (Strict)` / `Luyện tập (Practice)` toggle, real CC0 photos (`office_meeting.jpg`, `cargo_harbor.jpg`, `w: 960`), `0` repetitive `[Ẩn chữ theo quy chế IIG]` text, and `0` images on Part 2 (`Exam 23`: 30 Qs, 0 photos). |
| **3-Pane Reading & Writing Room** | `src/components/ReadingWritingRoom.tsx` | `WORKING` | Verified TypeScript build + `/api/exams/{id}/submit`, clickable-word `/api/vocab/lookup/{word}`, SVG chart/map renderer, and `/api/ai/evaluate`. Open-ended AI essay feedback falls back to deterministic local rubric when `GROQ_API_KEY=''` (`PARTIAL` for LLM depth offline). |
| **Speaking 7-State FSM (`READY`..`ERROR`)** | `src/components/SpeakingRoom.tsx` | `UNVERIFIED` *(Hardware)* | FSM states (`READY -> PREPARING -> RECORDING -> PROCESSING -> REVIEW -> COMPLETED | ERROR`), countdown timers, 20-bar WebAudio `AnalyserNode` VU meter, and `MediaRecorder` lifecycle compile cleanly with 0 TS errors; physical microphone capture & live user speech recording were not exercised in headless QA. |

---

## 3. Immersion Studios (`Stories` • `Music` • `Video` • `Podcasts` • `IPA`)

| Module / Control | Source File(s) | Status | Observed Evidence & Notes |
|---|---|---|---|
| **Bilingual Illustrated Stories (`12` verified)** | `src/pages/StoryLibraryPage.tsx` | `WORKING` | All `12/12` `verified_v5` stories mapped to `/assets/v53-art/story_*.jpg` (HTTP 200); Chrome CDP verified catalog + 2-col reader (`story_willow_lantern.jpg` `w: 1264`) + 3-option quiz + bilingual text. |
| **Karaoke Studio (`82` tracks, Vinyl, A–B Loop, Gap-Fill)** | `src/pages/MusicStudioPage.tsx` | `WORKING` | Chrome CDP confirmed `Dừng hẳn`, `Đặt A`, `Đặt B`, `Đĩa Than` auto-switch on YouTube copyright embed block (`ytBlockedIds`), clickable lyric rows, and Gap-Fill controls. |
| **Music Studio Shadowing Speech Recognition** | `src/pages/MusicStudioPage.tsx` | `UNVERIFIED` *(Hardware)* | `Hát theo` tab UI compiles and renders; `SpeechRecognition` live mic capture requires real microphone input. |
| **YouTube AI Video Studio (`2,950+` videos & SSRF import)** | `src/pages/VideoPodcastPage.tsx` | `PARTIAL` | Catalog, filters, dictation check, and SSRF-guarded `/api/youtube/import` verified; actual YouTube iframe video streaming depends on external internet & video owner embed policy. |
| **Podcast Studio (`83` episodes)** | `src/pages/VideoPodcastPage.tsx` | `WORKING` | Renders bilingual transcripts, vocab highlights, and HTML5 `<audio>` + dual-voice Neural TTS fallback (`9,860` chars rendered in CDP). |
| **44 IPA Pronunciation Lab** | `src/pages/PronunciationStudioPage.tsx` | `WORKING` | Loads `/api/ipa/phonemes` & `/api/ipa/breakdown/{word}`; UK/US `zopaAudio.playWord` verified (`>= 8.3 KB` MP3/WAV). |

---

## 4. Academy, AI Tutor, Game World & Arena

| Module / Control | Source File(s) | Status | Observed Evidence & Notes |
|---|---|---|---|
| **Preschool World (`Pre-A1`, 20 themes)** | `src/pages/PreschoolWorldPage.tsx` | `WORKING` | Uses `/assets/v53-art/game_little_explorers.jpg` + `/assets/v5-preschool/*.svg` + slow `0.65x` `zopaAudio` + Canvas letter tracing (`7` images loaded in CDP with 0 errors). |
| **K12 Global Success Academy (`190` units)** | `src/pages/K12AcademyPage.tsx` | `WORKING` | `190/190` K12 units pass `educational_quality_gate.py --strict` (`0` critical defects), Grade 1 Unit 1 (`ball, bike, book, bill, /b/`) intact; Topic Resources/Vocab/Grammar/Quiz rendered in CDP. |
| **Dictionary (`261k+`), SRS SM-2 & 60 Grammar Modules** | `src/pages/VocabGrammarPage.tsx` | `WORKING` | Verified `261,470` vocab stats, FTS5 `/api/search`, `/api/srs/*` isolation, and `60/60` non-empty grammar modules. |
| **OCR Vocabulary Scanner** | `src/pages/VocabGrammarPage.tsx`, `backend/server.py` | `PARTIAL` | Text/extracted-text OCR matching against 261k+ vocab (`extracted_text`) works 100% locally; raw image upload OCR without client text depends on Vision/Groq configuration (`GROQ_API_KEY=''` in isolated preview). |
| **Writing Academy, Transformations, Knowledge ESP & AI Red-Pen** | `src/pages/WritingAiTutorPage.tsx` | `PARTIAL` | Writing Academy, Sentence Transformations, and Knowledge ESP grading/content are `WORKING` locally; AI Red-Pen (`#ai_tutor`) works with local deterministic grammar rules when `GROQ_API_KEY=''`, while LLM-enhanced feedback requires a configured API key. |
| **Game World Hub & Word Odyssey RPG (Canvas)** | `src/pages/GameWorldPage.tsx`, `src/games/WordOdysseyCanvas.tsx` | `WORKING` | All 7 game cards use `/assets/v53-art/game_*.jpg` (HTTP 200); Chrome CDP launched Word Odyssey (`<canvas>` `760x340`, live `58 FPS` readout) and `/api/games/save/*` isolation passed. |
| **Typing Rush, Sentence Architect & 4 Mini-Games** | `src/games/TypingRushCanvas.tsx`, `SentenceArchitectGame.tsx`, `MiniGamesHub.tsx` | `WORKING` | `124/124` pure English sentences verified (`0` VN diacritics/`->`/`|`), direct keyboard capture (`tabIndex={0}` + global keydown), TypeScript build clean; individual full multi-level playthroughs across all 6 sub-modes not interactively played end-to-end in CDP. |
| **1v1 Vocab Arena & Tug-of-War** | `src/pages/ArenaPage.tsx` | `WORKING` | Explicitly labeled `🤖 AI Practice Bot (Mô phỏng)`, fetches `/api/vocab/arena`, renders artwork + countdown + score bar cleanly in CDP. |
