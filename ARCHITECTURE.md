# OmniEnglish AI V3 — System Architecture

## 1. Directory Layout (`E:/OmniEnglish_AI/`)
- `backend/`: Modular FastAPI core (`__init__.py`, `schema.sql`, `phonics.py`, `audio_engine.py`, `ai_engine.py`, `harvester.py`, `server.py`).
- `data/`: `omni_english.db` (SQLite WAL + FTS5) and `data/audio_cache/` (cached MP3 speech assets).
- `web_portal/`: Zero-build SPA (`index.html`, `css/studio.css`, `js/sfx.js`, `js/ipa_lab.js`, `js/tracks.js`, `js/youtube.js`, `js/vocab_srs.js`, `js/grammar.js`, `js/exams.js`, `js/analytics.js`, `js/dashboard.js`, `js/app.js`).
- `android_app/`: Kotlin WebView hybrid wrapper (SDK 26–35, background audio service, persistent cookies, mic capture).
- `.venv/`, `.agents/`, `requirements.txt`, Token Shield ignores (`*ignore`).

## 2. Backend & SQLite Schema (`backend/`, `data/omni_english.db`)
- **Vocabulary & Phonics:** `vocab` (261k+ words with `syllables`, `phonics_breakdown`, `ipa_uk`, `ipa_us`) + `vocab_fts` (FTS5 + triggers) + `ipa_phonemes` (44 IPA sounds with SVG mouth diagrams, minimal pairs, spelling patterns).
- **Audio Engine (`audio_engine.py`):** 4-tier streaming — Tier 1 `api.dictionaryapi.dev` MP3 cache, Tier 2 `edge-tts` Neural MP3 (`en-US-AriaNeural` / `en-GB-SoniaNeural`, `-35%` slow syllable rate), cached to `data/audio_cache/{sha256}.mp3`.
- **SRS & Curriculum:** `user_decks`, `srs_cards` (SM-2), `grammar_modules` (60+ A1–C2), `skill_tracks` (120 units: 40 Writing Cloze, 50 Speaking, 30 Reading/Listening).
- **YouTube & CBT Exams:** `videos` (1,500–2,500+ indexed via `yt-dlp`) + `video_segments` (live/pre-warmed transcripts), `exam_sets` (IELTS/TOEIC/Aptis, >=500 Qs), `exam_attempts`, `weak_topics`, `study_activity`, `user_profile`, `app_settings`.
- **AI Engine (`ai_engine.py`):** Ollama / OpenAI-compatible / Gemini router + 0ms deterministic IELTS/Speaking examiner.

## 3. FastAPI Endpoints (`http://localhost:8088`)
- **IPA & Audio:** `GET /api/ipa/phonemes`, `GET /api/ipa/breakdown/{word}`, `GET /api/spelling/arena`, `GET /api/audio/tts`, `GET /api/audio/word/{word}`
- **Vocab & SRS:** `GET /api/search`, `GET /api/vocab/lookup/{word}`, `GET /api/vocab/stats`, `GET /api/vocab/arena`, `GET/POST /api/decks`, `POST /api/srs/add`, `GET /api/srs/due`, `POST /api/srs/review`
- **YouTube & Tracks:** `GET /api/youtube/videos`, `GET /api/youtube/lesson/{vid}`, `POST /api/youtube/import`, `POST /api/youtube/lesson/{vid}/score`, `GET /api/grammar`, `POST /api/grammar/{id}/complete`, `GET /api/tracks`, `POST /api/tracks/{id}/complete`
- **Exams, AI & Analytics:** `GET /api/exams`, `GET /api/exams/{id}`, `POST /api/exams/{id}/submit`, `GET /api/exams/drill/{tag}`, `POST /api/ai/evaluate`, `GET /api/analytics/dashboard`, `POST /api/study/log`, `GET/POST /api/settings`, `GET /api/ai/ollama-models`, `GET /api/db/proof`

## 4. Web Portal (`web_portal/`)
- **Stack:** Tailwind Play CDN, `Plus Jakarta Sans` + `JetBrains Mono`, Lucide, Chart.js, YouTube IFrame API (`youtube.com/embed`), `sfx.js` (`window.OmniSFX` 0 KB WebAudio feedback).
- **Themes & UX:** Aurora Midnight (`#0B0F19`) / Clean Daylight (`#F8FAFC`) toggle, `Ctrl+K` Spotlight + click-any-word popover (UK/US/slow syllable audio + `+ SRS`).
- **8 Views:** Dashboard, **IPA/Phonics/Spelling Lab** (`ipa_lab.js` 44-sound chart, Canvas waveform, Spelling Bee), YouTube Studio (Dictation + Shadowing), Vocab SRS & Arena, Grammar A1–C2, **4-Skill Tracks** (`tracks.js`), IELTS/TOEIC/Aptis CBT Room, Analytics.

## 5. Android Studio Hybrid Wrapper (`android_app/`)
- Open `E:/OmniEnglish_AI/android_app/` in Android Studio (Kotlin, compileSdk 35, minSdk 26).
- `MainActivity.kt` + `MediaPlaybackService`: hardware-accelerated WebView, persistent `CookieManager` for ad-free YouTube Premium, `RECORD_AUDIO` + `RESOURCE_AUDIO_CAPTURE`, `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, and `OmniAndroidBridge` (`setBackgroundAudio`).
- Default server URL: `http://10.0.2.2:8088` (or LAN IP / `adb reverse tcp:8088 tcp:8088`).
