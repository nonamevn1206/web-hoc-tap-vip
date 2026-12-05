# Zopalish Master V4.2 — Unified Platform Report

**Date:** `2026-12-04` · **Workspace:** `E:\Zopalish_ULTRA` · **Version:** `15.0.0-unified`

## Executive Summary
Master V4.2 unifies the production-grade foundation of `https://zopalish.id.vn/` with authentic non-cloned exam media, semantically diverse curriculum modules, honest vocabulary verification tiers, refreshed responsive UI/UX, verified Android staging debug integration, and tested zero-loss DB migrations inside `E:\Zopalish_ULTRA`. Antigravity remains the sole development agent.

## Key Engineering Upgrades (Waves A–D)

### Wave A — Production Readiness & Database Unification
- Created `backend/db_registry.py` (`DB_SPECS` for all 6 SQLite layers + media directory checks).
- Fixed `Dockerfile` and `.dockerignore` so all 6 databases (`omni_english.db`, `aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`), `web_portal/vendor/`, and `web_portal/assets/` package intact without stripping `.wav`/`.mp3` exam speech assets.
- Added `OMNI_USER_DB_PATH` configurable local user DB persistence in `backend/cloud_user_db.py`, `GET /health/ready` readiness checks, `scripts/migrate_user_db.py`, `scripts/backup_and_rollback.py`, and `scripts/verify_production_package.py` (**PASS**).

### Wave B — Authentic Exams, Spoken SAPI Audio, Real Photos & Diverse Curriculum
- **Quarantined V4.1 Templates:** Quarantined all `634` combinatoric/sine-cue V4.1 rows (`id < 300000`) via `review_state='quarantined_v41_template'`; `backend/server.py` enforces `COALESCE(u.review_state, 'verified') = 'verified'`.
- **218 Verified V4.2 Exam Sets (`IDs 300001+`):** Built by `scripts/build_v42_authentic_exams.py` across Cambridge (`50`), IELTS (`32`), TOEIC (`36`), and Aptis (`100` = `20` 5-component suites), giving verified active catalog totals of **163 IELTS**, **94 TOEIC**, **106 Aptis**, and **53 Cambridge** (`0` quality/semantic audit flags on all 218 V4.2 rows; `completeness_tier='skill_component'`).
- **Authentic Media:** `render_v42_speech_audio.ps1` synthesized **28 Windows SAPI spoken English WAVs** (`Microsoft David Desktop` & `Microsoft Zira Desktop`) into `web_portal/assets/v42-speech/` (`audio_provenance='synthesized_speech_sapi'`); photo-based tasks use **5 verified CC0-1.0 / NASA Public Domain photos** (`REAL_CC0_PHOTOS`, zero SVG substitutes for photos).
- **Curriculum Diversity (`scripts/upgrade_v42_curriculum.py`):** Replaced V4.1 `st-x-*` clones with **1,008 multi-pattern Sentence Transformations** across `14 categories × 8 distinct grammatical structures × 9 scenarios` (`1,064` total preserving 56 starter rows), expanded Writing Academy to **246 exercises across 30 lessons** (`9` distinct exercise types per expanded lesson), maintained **13 K12 stages**, and enriched **12 Knowledge/ESP** pathways.

### Wave C — Vocabulary Batch 3 & Full UI/UX Redesign
- **Vocabulary (`scripts/vocab_repair_v42.py`):** Classified all overlay rows explicitly via `verification_tier` (`human_curated`: `37`, `open_dict_auto`: `544`, `morphological_lemma_auto`: `50,767`, `morphological_draft`: `4,549`) = **`55,897` repaired rows** (`51,348` verified, **84.08% A1–C1 coverage**, **60.05% overall coverage**, `PRAGMA integrity_check = ok`). FreeDict remote download returned `HTTPError` cleanly and was skipped without stalling or fabricating meanings.
- **UI/UX & Offline Parity:** Mounted live `#ai-diagnostics-panel` (`/api/ai/diagnostics`) on Home Overview (`editorial_home.js`), updated exam provenance badges (`SAPI Speech`, `CC0 Photo`, tier badge), added vocab tier badges (`Curated`, `Open Dict`, `Auto Lemma`, `Draft`), added Game Arcade XP Quest Milestone strip, bumped `sw.js` to `zopalish-v33`, and visually inspected BEFORE/AFTER desktop (`1440×900`) & mobile (`390×844`) captures.

### Wave D — Android Debug Unification, Staging Persistence & Verification
- Added `BuildConfig.DEBUG`-only `debug_server_url` intent handling in `MainActivity.kt` while keeping release builds locked to `https://zopalish.id.vn`.
- Rebuilt `E:\Zopalish_ULTRA\android_app\app\build\outputs\apk\debug\app-debug.apk` (`6,029,467` bytes) via Gradle 8.13.
- Verified live APK on `Medium_Phone` (`emulator-5554`) against `http://127.0.0.1:8089` via `adb reverse tcp:8089 tcp:8089` with runtime permissions granted, confirming clean WebView rendering (`android_v42_exams.png`) and zero fatal logcat crashes. Physical-device microphone hardware remains `UNVERIFIED`.
- Verified all 7 test/staging suites with zero failures.
