# ZOPALISH V26.3 — REAL GUIDED WRITING STUDIO, SECURE DRAFTS & TURBO CLOUD (`v2.6.3`)

- **Owner Acceptance**: `OWNER_ACCEPTED=0`
- **Android Physical Device**: `ANDROID_PHYSICAL_DEVICE=NOT_TESTED`
- **Cloudflare Live Cutover**: `BLOCKED` (missing `CLOUDFLARE_API_TOKEN` & `CLOUDFLARE_ACCOUNT_ID` on host; blueprint `cloudflare/wrangler.jsonc`, `cloudflare/worker.ts`, and `.github/workflows/cloudflare-edge.yml` prepared & validated cleanly).
- **Nemotron Live API Key**: `UNCONFIGURED_LOCAL_FALLBACK_VERIFIED (unconfigured_api_key)` (`ALLOW_PAID_OVERAGE=False`).

## V26.3 Gate Verification Matrix (`G01–G09`)
- **G01 Video Fidelity (`PASS`):** Upgraded `GuidedWritingStudio.tsx` + `ReadingWritingRoom.tsx` lazy bar + `WritingAiTutorPage.tsx` (`Zopa Writing Studio (17)`) matching embedded video UX (desktop draggable split pane, prompt/outline/vocab/notes left, paragraph-block editor with in-place scaffolds above independent textarea on right, mobile 1-column + bottom sheet). Real Chrome CDP recordings verified (`guided_writing_desktop.mp4` `407,126 B`, `guided_writing_mobile.mp4` `205,200 B`, `overflow_px: 0`, `exceptions: []`, draft + deadline timer `39:56 -> 39:56` preserved across reload).
- **G02 Template Coverage (`PASS`):** Expanded `backend/guided_writing_studio.py` to **17 distinct non-duplicate IELTS templates** (`7` Academic Task 1 + `3` General Training Task 1 + `7` Task 2), each with full metadata (`template_id`, `version`, `exam_type`, `provenance`, `license`), `>= 3` `alt_frames` per paragraph, L1–L7 mastery drill, 40-day roadmap (`GET /api/v26/writing/plan-40d`), equivalent phrasing tolerance, and zero Band 8/9 promises.
- **G03 Exam Integrity & Persistent Drafts (`PASS`):** `evaluate_paragraph_essay` counts user words only, checks Task 1 chart numbers, preserves original text, separates `error` vs `style` evidence quotes, and enforces Band `0.0` on empty/gibberish. Implemented `writingDraftStore.ts` (IndexedDB + `localStorage` fallback + guest-import) and Turso/SQLite `writing_drafts` + `writing_mastery_progress` with `401` auth guard, `idempotency_key`, and optimistic `409 Conflict` protection.
- **G04 Skills & Nemotron Router (`PASS`):** `12` Coding-Agent Skills + `21` Runtime Skills + Nemotron Router fallback & zero paid overage verified (`test_v26_1_nemotron_and_skills.py`).
- **G05 Cloud & Caching (`PARTIAL — CUTOVER BLOCKED`):** Fixed `list_exams` anonymous public `/api/exams` Turso skip + `ETag`/`304`/`s-maxage=300` (`401`/`private, no-store` on personal endpoints), delayed non-essential `lifespan()` warmups `6–25s` for Render Free 0.1 vCPU, and added Cloudflare Workers Static Assets blueprint (`wrangler.jsonc`, `worker.ts`, `cloudflare-edge.yml`). Live Cloudflare cutover `BLOCKED` pending Cloudflare credentials.
- **G06 Speed (`PASS_LAB` + Live Verified):** Frontend build `initial_js_gzip_bytes = 158,378 <= 256,000` (`GuidedWritingStudio` lazy-split `11.92 kB` gzip; Android `zopa_bundle`: `87` files, `9.30 MB`). Local warm `/api/exams` median latency `22.18 ms`. Live `https://zopalish.id.vn/` median latency improved from `10,844.0 ms` -> **`470.6 ms`** (`/api/exams?exam_type=IELTS`), `1,456.4 ms` -> **`406.2 ms`** (`APTIS`), `1,027.7 ms` -> **`305.0 ms`** (`/api/v25/ota/manifest`), and `422.5 ms` -> **`331.4 ms`** (`/api/v26/writing/templates`, `17` templates).
- **G07 Regression & Auth Security (`PASS` Web / `NOT_TESTED` Physical Android):** Removed `omni_refresh_token` from browser `localStorage`/`sessionStorage` in `api.ts` (Web relies strictly on `HttpOnly` `zopa_refresh` cookie); upgraded `MainActivity.kt` `OmniAndroidBridge` to **AndroidKeyStore AES-256-GCM** encrypted session persistence. Passed `scan_repo_secrets_and_rights.py`, `test_v25_2_ota.py` (`12/12`), `test_v25_3_games_and_quest.py` (`19` games), `validate_v25_release_gate.py`.
- **G08 Free-Tier & Security (`PASS`):** Verified `quota_monitor_v26_3.py` (`70%/85%/95%` alert & background pause), `EXPLAIN QUERY PLAN` hot index audit, `ZopaGuard` (`auto_mutate_production: False`), and `0` secrets/PII.
- **G09 Delivery (`PASS` Pending Owner Review):** `14` machine-readable JSON reports stored in `docs/v24_reports/`.

# ZOPALISH V26.1 — NEMOTRON & INTELLIGENT AGENT SKILLS ENGINE (`v2.6.1`)

- **Owner Acceptance**: `OWNER_ACCEPTED=0`
- **Android Physical Device**: `ANDROID_PHYSICAL_DEVICE=NOT_TESTED`
- **Nemotron AI Router (`backend/nemotron_router.py` + `backend/ai_engine.py`)**: Free-first router (`nvidia/nemotron-3.5-lightning-free` via Vercel AI Gateway / OpenRouter `:free` / NVIDIA NIM trial + dormant `nemotron_4_adapter`), `ALLOW_PAID_OVERAGE=False`, rate limiter, `CLOSED -> OPEN -> HALF_OPEN` circuit breaker, SSE streaming, normalized semantic cache, PII/secret redaction, prompt-injection shield, and local RAG fallback. Verified live status on local host: `UNCONFIGURED_LOCAL_FALLBACK_VERIFIED (unconfigured_api_key)`, `cold_avg_latency_ms = 81.977`, `warm_semantic_cache_avg_ms = 0.1`, `ram_delta_kb = 105.59`, `ram_peak_kb = 219.68`, `cpu_ms = 15.62`, `total_tokens_est = 153`, `estimated_cost_usd = 0.0`.
- **Coding-Agent Skills (`.agents/skills/zopa-*/SKILL.md`)**: `12` skills with AgentSkills YAML frontmatter (`allow_secret_access: false`, `allow_destructive_commands: false`), `0` dangerous patterns in audit.
- **Zopa Runtime Skills (`backend/zopa_runtime_skills.py` + `backend/zopa_v26_skills_routes.py`)**: `21` executable skills registered under `/api/v26/skills/registry` and `/api/v26/skills/execute/{skill_id}` with strict RBAC (`401`/`403` on protected teacher/admin scopes) and secret probe blocking (`400`).
- **Interactive Guided Writing Studio (`backend/guided_writing_studio.py`, `frontend_next/src/components/GuidedWritingStudio.tsx`, `frontend_next/src/pages/WritingAiTutorPage.tsx`)**: All `12` IELTS templates (`7` Task 1 + `5` Task 2), 3-level progressive hint fading, equivalent phrasing tolerance (`equivalent_accepted_band: 7.0`), gibberish lock (`gibberish_band: 0.0`), auto-save, mistake retry, 4-criteria rubric. Verified Chrome CDP UI (`mobile: {templates: 12, hasRubric: true, overflowPx: 0}`, `desktop: {templates: 12, hasRubric: true, overflowPx: 0}`, `exceptions: []`).
- **Autonomous Knowledge Improvement & ZopaGuard (`backend/knowledge_improver_v26.py`, `backend/zopa_guard.py`)**: Active-learner-gated RAG curation (`rag_retrieval_reranking_verified_kb_only_no_weight_training`) and 12-vector read-only self-diagnosis (`auto_mutate_production: False`, `401`/`403`/`200` admin RBAC).
- **Mandatory JSON Reports (`docs/v24_reports/`)**: `ZOPA_SKILLS_REGISTRY.json`, `AI_PROVIDER_MATRIX.json`, `AI_EVALUATION_BEFORE_AFTER.json`, `SKILLS_SECURITY_AUDIT.json`, `ZERO_COST_VERIFICATION.json`.
- **Frontend Build & CI**: `initial_js_gzip_bytes = 158238 <= 256000` (`22` verified assets, Android local bundle `86 files`, `9.27 MB`); full local regression + V26.1 test suite passed (`scripts/test_v26_1_nemotron_and_skills.py`, `eval_ai_tutor_v16.py`, `test_v17_cefr_and_ai_v3.py`, `test_v25_2_ota.py`, `test_v25_3_games_and_quest.py`, `test_v25_5_exam_audio.py`, `validate_v25_release_gate.py`, `test_unified_master_e2e.py`).

# ZOPALISH V25.8 FINAL + V25.7 — OPTICAL LIQUID GLASS, 19 VERIFIED GAMES, 15-DAY SLIDING AUTH & LOCAL-FIRST ANDROID (`v2.5.1`)

- **Release Tag:** `ZOPALISH-V25.8.1-20261207` (`build_id: "ZOPALISH-V25.8.1-20261207-local-first-liquid-glass"`)
- **OWNER_ACCEPTED:** `0` | **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED` | **G08_15MIN_REAL_ANDROID:** `BLOCKED` | **OAUTH_E08:** `BLOCKED`
- **OTA Sync Compatibility:** `bundle_seq: 250850`, `min_native_version_code: 5`, `recommended_native_version_code: 8`, Android `v2.5.1` (`versionCode = 8`), `android-v2.5.1-v25.8/Zopalish-Android-v2.5.1-debug.apk`
- **Primary Evidence & Reports:** `docs/v24_reports/LIQUID_GLASS_OPTICAL_QA.json`, `docs/v24_reports/ANDROID_GESTURE_QA.json`, `docs/v24_reports/ANDROID_STARTUP_BENCHMARK.json`, `docs/v24_reports/NEW_GAME_MANIFEST.json`, `docs/v24_reports/GAME_LICENSE_MANIFEST.json`, `docs/v24_reports/GAME_CONTROL_MATRIX.json`, `docs/v24_reports/OTA_UPDATE_E2E.json`

## V25.8 FINAL Verified Summary

- **Optical Crystal Liquid Glass & Mobile 5-Tab Navigation (`index.css`, `ZopaGlassOpticsPrimitives.tsx`, `ZopaGlassInteractive.tsx`, `Layout.tsx`, `ExamAcademyPage.tsx`):**
  - Replaced semi-opaque gray pill styling with a transparent optical crystal `GlassLens` + iridescent cyan/white Fresnel rim and zero-React-rerender `requestAnimationFrame` drag kinematics driving a synchronized `scale(1.16)`/`scale(1.08)` electric-blue magnified icon/label twin grid clipped inside the lens (`avg_raf_frame_ms = 17.3 ms`, `estimated_fps = 57.8`, `react_state_rerenders_during_drag = 0`).
  - Locked mobile bottom `GlassTabBar` strictly to 5 balanced tabs (`Trang chủ`, `Học tập`, `Thư viện`, `Luyện thi`, `Cá nhân` -> `#settings`, `center_delta_px = 0.1`, `overflow_px = 0`), kept `Danh mục` exclusively on the header `<Menu />` drawer (`accidental_danh_muc_open = false`), added compact header-shrink on scroll (`scrollCompact`), mobile right-edge horizontal scroll fade on `#exams`, and `0` `#exams <main>` backdrop blur.
- **Zero-Trash 19-Game Ecosystem (`package_v25_8_games.py`, `NEW_GAME_MANIFEST.json`, `GAME_LICENSE_MANIFEST.json`, `zopaGameInput.ts`, `GameWorldPage.tsx`, `zopagamehub_routes.py`, `zopa-v25-bridge.js`):**
  - Rejected GPL-3.0 (`hextris`, `clumsy-bird`) and low-craft candidates (`canvas_td`, `forgotten_island`). Added 3 original `< 35 KB` instant HTML5 Canvas English-integrated games (`zopa_wordle_quest`, `zopa_match3_reef`, `zopa_bubble_words`) alongside 4 Chrome-CDP-verified permissive MIT/BSD-3-Clause games (`t_rex_runner`, `javascript_tetris`, `retro_highway`, `tower_platformer`), totaling **19 verified games** across distinct genres with LF-normalized `index.html` SHA-256 parity and zero uncaught runtime errors.
- **Instant Local-First Android Startup, GZip Compression & 15-Day Sliding Auth (`ZopaUpdateManager.kt`, `MainActivity.kt`, `sync_android_local_bundle.py`, `cloud_user_db.py`, `server.py`, `api.ts`, `App.tsx`, `Layout.tsx`):**
  - Bundled `86` core SPA + mascot + mini-game files (`9.25 MB`) into `android_app/app/src/main/assets/zopa_bundle/` synced via `ZopaUpdateManager.interceptWebRequest()` (verified OTA first -> APK `zopa_bundle` fallback) and guarded `MainActivity.loadPortal()` / `onReceivedError()` so cold mobile launches render immediately offline or while Render wakes without displaying a blocking server-boot error screen.
  - Added backend `GZipMiddleware(minimum_size=500)` (`/api/v25/gamehub/catalog`: `34,548 B` -> `12,029 B` wire bytes), frontend persistent SWR `localStorage` cache (`zopa_swr_v1:`), non-blocking header backend status pill (`waking`/`offline`), and **15-day sliding inactivity session expiration** (`auth_sessions.last_active_at`, `omni_last_active_at`, and Android `loadAuthSession()` -> verified HTTP `401` after backdated `>15d` idle).
  - Chrome mobile WebView emulation (`393x851` vs local Uvicorn) measured `chrome_cold_shell_ms = 575.2 ms`, `chrome_warm_swr_ms = 158.9 ms`; real physical Android APK runtime remains unverified on hardware (`ANDROID_PHYSICAL_DEVICE=NOT_TESTED`).

---

# ZOPALISH V25.8+ — PERSISTENT AUTH, EXAM INTEGRITY LOCK, TRUE VOLUMETRIC 3D ZOPA GLB, WORD-GATE FLYER & ZERO-STALL KARAOKE (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V25.8-20261207` (`build_id: "ZOPALISH-V25.8-20261207-master-ui-exam-game-3d"`)
- **OWNER_ACCEPTED:** `0` | **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED` | **G08_15MIN_REAL_ANDROID:** `BLOCKED` | **OAUTH_E08:** `BLOCKED`
- **OTA Sync Compatibility:** `bundle_seq: 250800`, `min_native_version_code: 5`, `recommended_native_version_code: 7` (`sw.js`: `zopalish-root-v25-8b`, Android `v2.5.0` `versionCode = 7`)
- **Primary Evidence & Reports:** `docs/v24_reports/EXAM_INTEGRITY_V25_8_REPORT.json`, `docs/v24_reports/NEW_GAME_MANIFEST.json`, `docs/v24_reports/GAME_LICENSE_MANIFEST.json`, `docs/v24_reports/GAME_CONTROL_MATRIX.json`, `docs/v24_reports/OTA_UPDATE_E2E.json`

## V25.8+ Verified Summary

- **Persistent Login & Zero Render Boot Screen (`cloud_user_db.py`, `server.py`, `api.ts`, `App.tsx`, `AuthModal.tsx`, `main.tsx`, `sw.js`, `MainActivity.kt`, `activity_main.xml`):**
  - Persisted `jwt_signing_secret` inside Turso/Cloud `system_settings` so server restarts never invalidate active sessions; added 90-day DB-backed `POST /api/auth/refresh`, refresh-token rotation/revocation on `/api/auth/logout`, OAuth refresh cookies, Android `SharedPreferences` session bridge (`OmniAndroidBridge`), and native `#0B1220` `@+id/zopaBootOverlay` hiding Render cold-start screens cleanly until `window.__ZOPA_APP_READY__`.
  - Fixed critical Service Worker (`sw.js`) navigation capture bug where `/games/*` iframe navigations could receive the cached `/` SPA shell instead of the game HTML.
- **Exam Integrity Lock (`audit_and_fix_exams_v25_8.py`, `server.py`, `SpeakingRoom.tsx`, `ListeningRoom.tsx`):**
  - Audited `3` SQLite exam DBs (`verified_total = 515`, `updated_aptis = 61`, `quarantined_stubs = 15`, `aptis_failures = 0`, `non_aptis_failures = 0`, `broken_assets = 0`).
  - Enforced Aptis official structure (`50` Grammar & Vocab Qs, Listening `max_plays = 2` + 4 part-grouped recordings, Reading/Writing explicit `Part 1..Part 4`, Speaking `Part 2` photo + `Part 3` 2 contrasting CC0 photos), fixed `422` on `?part=Part%201` across exam audio endpoints, and mirrored `120` verified CC0 photo files (`11.73 MB`) into `frontend_next/public/assets/`.
- **True Volumetric 3D Zopa GLB (`build_zopa_3d_glb.py`, `ZopaMascot3D.tsx`, `MASCOT_LICENSE_MANIFEST.json`):**
  - Sculpted procedural high-poly binary glTF 2.0 `frontend_next/public/assets/zopa/zopa_dolphin_3d.glb` (`875.2 KiB`, `14,870` vertices, glossy vertex-shaded Pixar chibi dolphin + graduation cap & tassel + royal scarf + golden star `Z` badge + animated `EyelidL`/`EyelidR`, `JawGroup`, `FinL`/`FinR`, `TailGroup`, `BeachBall`, `BookProp`).
  - Removed the flat `PlaneGeometry` sprite in `ZopaMascot3D.tsx` cleanly, wired `GLTFLoader` with 360° pointer orbit drag, and visually inspected 6 Chrome WebGL turntable renders + live `#companion` render (`data-zopa-mascot-canvas="zopa_volumetric_glb_3d"`).
- **Replace Slow `melonJS` (`clumsy-bird`) & Deepen In-World English (`zopa-sky-voyage`, `zopa-v25-bridge.js`, `GamePlayerHost.tsx`, `zopaGameInput.ts`, `zopagamehub_routes.py`, `GameWorldPage.tsx`):**
  - Permanently retired `clumsy-bird` (`HTTP 410 Gone`) and replaced it with original instant-boot HTML5 Canvas **`Zopa Sky Voyage: Word-Gate Flyer`** (`81,392 B`, LF `index_sha256: 7884570a40acf81a0b496d259915dd0f70bcfbfacd83675b00a1392dbc2f1586`) with built-in synonym, grammar, and TTS listening Word Gates.
  - Added Liquid Glass boot veil (`GamePlayerHost.tsx`) + automatic `gameplay_english_checkpoint` milestone triggers (`zopa-v25-bridge.js`).
- **Zero-Stall Karaoke Clock & Liquid Glass Consistency (`mediaController.ts`, `SharedMusicVideoStudio.tsx`, `index.css`, `Layout.tsx`):**
  - Fixed WebView/YouTube `getCurrentTime()` stall regression where stalled `0ms` polls overwrote active lyrics back to cue `0`; preserved `<= 250ms` normal sub-frame smoothing with monotonic stall recovery (`> 900ms`) and added `pb-28` mobile dock clearance + frosted karaoke highlight cards while keeping `0` `#exams <main>` blur.
- **Verification Summary:**
  - `tsc -b && vite build` clean (`initial_js_gzip_bytes = 156,678 B <= 256,000 B`, `22` required built assets); Chrome CDP `qa_v25_8_master_brief.py` (`console_errors_count = 0`, `overflowPx = 0` on `393x851`, `minTabHeight = 48`); ALL `25` backend/security/AI/exam/game/OTA/storage/budget checks PASS (`test_v25_2_ota.py` `12/12`, `test_v25_5_exam_audio.py`, `validate_v25_release_gate.py`, `test_unified_master_e2e.py`).

---

# ZOPALISH V25.5 & V25.6 — EXAM AUDIO RECOVERY, ZOPA LIVING 3D MASCOT & 8 STANDOUT OSS GAMES (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V25.6-20261207` (`build_id: "ZOPALISH-V25.6-20261207-audio-zopa3d-games"`)
- **OWNER_ACCEPTED:** `0` | **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED` | **G08_15MIN_REAL_ANDROID:** `BLOCKED` | **BLENDER_CUSTOM_GLB_MESH:** `BLOCKED` | **OAUTH_E08:** `BLOCKED`
- **OTA Sync Compatibility:** `bundle_seq: 250600`, `min_native_version_code: 5` (`sw.js`: `zopalish-root-v25-6`, automatic sync to Android `v2.4.0` `versionCode = 6` via `ZopaUpdateManager.kt`)
- **Primary Evidence & Reports:** `EXAM_AUDIO_INTEGRITY_REPORT.json`, `docs/v24_reports/MASCOT_V25_6_ACCEPTANCE.json`, `docs/v24_reports/NEW_GAME_MANIFEST.json`, `docs/v24_reports/GAME_LICENSE_MANIFEST.json`, `docs/v24_reports/GAME_CONTROL_MATRIX.json`

## V25.5 + V25.6 Verified Summary

- **V25.5 Complete Exam Audio Recovery (`backend/exam_audio_engine.py`, `backend/server.py`, `placement_4skill.py`, `placement_adaptive.py`, `exam_publishing_gate.py`, `ListeningRoom.tsx`, `SpeakingRoom.tsx`):**
  - Removed the `560`-char truncation (`max_chunks=2`, `chunk_limit=280`) and single-speaker monotone in `get_exam_listening_audio`; built multi-speaker neural synthesis (`parse_dialogue_turns`, UK/US/AU voices, clean ID3v2-stripped MP3 concatenation), HTTP `206` Partial Content / `Accept-Ranges: bytes` / `ETag` streaming (`serve_audio_with_range`), `GET /api/exams/speaking-audio/{exam_id}`, and `GET /api/placement/listening-audio`.
  - Enforced permanent pre-publish verification in `exam_publishing_gate.py` (`media_integrity` -> `validate_exam_audio_integrity`).
  - Audited `1,378` exam sets (`530` verified published, `213` audio-requiring, `49` repaired in pass 1, `0` remaining errors, `848` quarantined); `scripts/test_v25_5_exam_audio.py` (`V25_5_EXAM_AUDIO_GATE PASSED`) and Chrome CDP (`duration: 8.112s`, `readyState: 4`, HTTP `206` verified across Listening, Speaking, and Placement).
- **V25.6 Zopa Living Mascot & Monster Purge (`ZopaAnimationController.ts`, `zopaAudioViseme.ts`, `zopaPersonality.ts`, `ZopaLivingCharacter.tsx`, `ZopaMascot3D.tsx`, `ZopaCompanion.tsx`, `ZopaRoomPage.tsx`):**
  - Purged all Quaternius monster GLTFs (`ZopaAquaChibi.gltf`, `ZopaBubbleFish.gltf`, `ZopaChibiCat.gltf`, `ZopaChibiDragon.gltf`, `Atlas_Monsters.png`) and old sprites (`/assets/mascot/ZopaAquaChibi.gltf` -> HTTP `404`).
  - Built 9 concept-locked transparent `512x512` PNG expressions + turnarounds (`frontend_next/public/assets/zopa/v25_6/zopa_*.png`), 40-state `ZopaAnimationController`, WebAudio amplitude/currentTime viseme lip-sync (`zopaAudioViseme`), 5-zone Three.js 3D Pet Room (`ZopaMascot3D.tsx`) keeping companion props strictly behind Zopa, and strict exam silence (`ListeningRoom`, `SpeakingRoom`, `ReadingWritingRoom`, `GamePlayerHost`).
  - **Limitation:** Blender CLI is not installed on host (`BLENDER_CUSTOM_GLB_MESH: BLOCKED`), so `ZopaMascot3D` renders the concept-locked Pixar-3D sprite plane + Three.js 5-zone environment rather than a custom-rigged Blender `.glb` mesh.
- **8 Standout Open-Source Game Replacements (`NEW_GAME_MANIFEST.json`, `zopaGameInput.ts`, `zopagamehub_routes.py`, `GameWorldPage.tsx`):**
  - Retired the 8 weaker V25.3 games (`canvas-td`, `out-run-racer`, `black-hole-square`, `neon-noodle-stall`, `farm-simulator`, `stolen-sword`, `last-spartan`, `finger-dancer`) and replaced them with 8 Chrome-CDP verified permissive OSS games (`hexgl` MIT 16.8 MB, `server_survival` MIT 13.6 MB, `astray` Unlicense 2.2 MB, `tower_bloxx` MIT 2.5 MB, `radius_raid` MIT 0.26 MB, `chess_ai` Apache-2.0 0.35 MB, `puzzle_2048` MIT 0.62 MB, `clumsy_bird` MIT 3.8 MB) alongside kept `hellshard`, `infernal_ascent`, `embervale`, `rapscallion` (`12/12` distinct genres, `0` console/HTTP 404 errors, `ZopaQuestModal` & `GamePlayerHost` verified, `initial_js_gzip_bytes = 156,026 B <= 256,000 B`).
  - V25.4 mobile `393x851` check passed on `#roadmap`, `#games`, `#exams` (`overflow: 0`, `svg-convex-sdf: true`, `centerDelta: 0`, `mainBlur: 0`).

---

# ZOPALISH V25.4 & V25.3 — LIQUID GLASS EXACT VISUAL FIX, MOBILE LAYOUT & 12-GAME REAL EXPANSION (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V25.4-20261207` (`build_id: "ZOPALISH-V25.4-20261207-games12-liquid-mobile"`)
- **OWNER_ACCEPTED:** `0` | **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED` | **G08_15MIN_REAL_ANDROID:** `BLOCKED` | **OAUTH_E08:** `BLOCKED`
- **OTA Sync Compatibility:** `bundle_seq: 250400`, `min_native_version_code: 5` (`sw.js`: `zopalish-root-v25-4`, automatic sync to existing Android `v2.4.0` `versionCode = 6` via `ZopaUpdateManager.kt`)
- **QA & Evidence Reports:** `reports/v25_4_qa/V25_4_MOBILE_LIQUID_QA.json`, `docs/v24_reports/GAME_EXECUTION_LEDGER.json`, `docs/v24_reports/GAME_FULLSCREEN_E2E.json`, `docs/v24_reports/GAME_LEARNING_INTEGRATION.json`, `docs/v24_reports/GAME_CANDIDATE_MATRIX.json`, `docs/v24_reports/GAME_LICENSE_MANIFEST.json`, `docs/v24_reports/GAME_CONTROL_MATRIX.json`

## V25.4 & V25.3 Verified Summary

- **V25.4 Liquid Glass Exact Fix & Mobile Layout (`zopaGlassOptics.ts`, `ZopaGlassOpticsPrimitives.tsx`, `ZopaGlassInteractive.tsx`, `Layout.tsx`, `index.css`):**
  - Replaced milky opaque tab pill with a convex-dome radial SVG `feDisplacementMap` (`data-lens-optics="svg-convex-sdf"`) refracting underlying text cleanly with crystal specular highlights & chromatic Fresnel rim (`max center_delta_px = 0.51 px <= 2.5 px` across all `9` mobile routes).
  - Rewrote `GlassTabBar` to CSS Grid equal columns + `ResizeObserver` `offsetLeft` tracking + window-level pointer listeners (`#home` drag navigated to `#ielts` cleanly without double-click or overshoot).
  - Replaced the double-container header with one slim `54px` sticky `<header>` (zero nested title pill, zero first-card overlap), removed the conflicting bottom-right Search FAB beside mobile bottom nav, enforced zero truncated Vietnamese tab labels (`Trang chủ`, `Học tập`, `Thư viện`, `Luyện thi`, `Thêm`), and verified `0px` horizontal overflow across `320x640`, `393x851`, and `844x390` landscape at `144 FPS` (`avg_frame_ms = 6.94`), with zero `#exams <main>` blur.
- **V25.3 Real Game Fix, Fullscreen Player, ZopaQuest & 12-Game Expansion (`GamePlayerHost.tsx`, `zopaGameInput.ts`, `ZopaQuestModal.tsx`, `GameWorldPage.tsx`, `zopagamehub_routes.py`):**
  - Fixed `hellshard` tiny `640x360` scaling lock (`index-1zY5ENG6.js` `Math.max(.35, ...)`), added `zopa-v25-bridge.js` stuck-key release + `.level-card` observer + `Choosing 1/2/3` tactile buttons (`Chọn 1`, `Chọn 2`, `Chọn 3`), and upgraded `GamePlayerHost` to a dedicated `100dvh` fullscreen host (`zopaBus.setStrictExam(true)` hiding header, nav & Zopa mascot).
  - Verified desktop `1440x900` (`scaledStageW = 1390`, `scaledStageH = 782`, `mascotHidden = true`, `choiceBtns = [true, true, true]`) and mobile `393x851` (`iframeOk = true`, `choice1VisibleInsideViewport = true`).
  - Integrated server-signed `ZopaQuest` CEFR challenges (`/api/v25/gamehub/quest-challenge` & `/verify` with HMAC-SHA256 tokens, real gameplay telemetry, and zero soft-lock skip/retry).
  - Acquired & Chrome-CDP verified **`12/12` pure-MIT/CC0 open-source games across `12` distinct genres** (`hellshard`, `infernal_ascent`, `embervale`, `stolen_sword`, `canvas_td`, `out_run_racer`, `black_hole_square`, `last_spartan`, `farm_simulator`, `rapscallion`, `neon_noodle_stall`, `finger_dancer`) with zero V25.0 legacy restorations, `0` console/HTTP failures, and `initial_js_gzip_bytes = 155,362 B <= 256,000 B`.

---

# ZOPALISH V25.2 — LIQUID GLASS HIGH-FIDELITY, ANDROID MOBILE OVERHAUL & ZOPAUPDATE OTA (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V25.2-20261207` (`build_id: "ZOPALISH-V25.2-20261207-liquid-ota-mobile"`)
- **OWNER_ACCEPTED:** `0` | **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED` | **OAUTH_E08:** `BLOCKED`
- **Detailed Overhaul Report:** `reports/android_ui_overhaul/OVERHAUL_REPORT.md`, `docs/v24_reports/OTA_UPDATE_E2E.json`, `docs/v24_reports/LIQUID_GLASS_MOTION_PARITY.json`, `docs/v24_reports/ANDROID_GESTURE_E2E.json`, `docs/v24_reports/MOBILE_LAYOUT_REGRESSION.json`

## V25.1 / V25.2 Summary (Inheriting V25.0 Real Games, Mascot & Media Sync)

- **Liquid Glass High-Fidelity Engine (`V25.1`):** Built 16-primitive `ZopaGlass` optics/gesture suite (`zopaGlassOptics.ts`, `zopaGestures.ts`, `ZopaGlassOpticsPrimitives.tsx`, `ZopaGlassInteractive.tsx`) using Inigo Quilez SDF + Ken Perlin smootherstep SVG `feDisplacementMap` RGB dispersion + pointer-capture draggable `GlassTabBar` lens + spring bottom sheets. Chrome CDP verified `3` active SVG displacement pipelines, `144.1 FPS` (`avg_frame_ms = 6.94`), and release navigation on pointer drag without second click.
- **Android Mobile-First UI/UX Overhaul:** P0 fix for IELTS/TOEIC/Aptis/Cambridge Exam Player (`ExamQuestionNavigatorSheet`, mobile `Bài đọc | Câu hỏi` tabs preserving `scrollTop`, vertical `< md` cards on `ExamAcademyPage` with `0` `#exams <main>` blur), floating `GlassNavigation`/`GlassTabBar`/`GlassMiniPlayer`, single-row horizontally swipeable `StoryLibraryPage` + `GlassBottomSheet` filters, and compact above-the-fold `HomePage` CTA. `30/30` checks across `12` viewports (`320..1440px` + landscape `844x390`) & `100..200%` font scales passed with `<= 1px` overflow; `initial_js_gzip_bytes = 154,370 B <= 256,000 B`.
- **ZopaUpdate Self-Hosted Automatic OTA (`V25.2`):** Implemented `/api/v25/ota/{manifest,bundle-info,verify-manifest,telemetry}` with server HMAC-SHA256 signing & delta SHA-256 inventory, `sw.js` (`zopalish-root-v25-2`), `zopaUpdate.ts` + Cài đặt panel, and native Android `ZopaUpdateManager.kt` (`v2.4.0`, `versionCode = 6`) with resumable download, origin lock, no executable binary OTA, `shouldInterceptRequest`, and 10s rollback watchdog (`test_v25_2_ota.py` `12/12 PASSED`).

---

# ZOPALISH V25.0 — REAL GAME EXECUTION LOCK & MASCOT POLISH (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V25.0-20261207` (`build_id: "ZOPALISH-V25.0-20261207-real-game-lock"`)
- **OWNER_ACCEPTED:** `0` (Owner extended 15-min manual playtest & 3D mascot approval pending; 2D `#companion` uses transparent cutout `/assets/brand/zopa-official-cutout.png`)
- **Service URL:** `https://zopalish.id.vn/` | **GitHub:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **V25.0 Release Gate & Reports:** `docs/v24_reports/V25_0_RECOVERY_REPORT.md`, `docs/v24_reports/RELEASE_GATE.json`, `docs/v24_reports/GAME_RETIREMENT_REPORT.json`, `docs/v24_reports/NEW_GAME_MANIFEST.json`, `docs/v24_reports/GAME_ACCEPTANCE.json`, `docs/v24_reports/MASCOT_SHORTLIST_V25_0.json`, `docs/v24_reports/BUG_REGISTER.json`

## V25.0 Summary

- **Legacy Games Retired (`G0 PASS`):** Archived `624` legacy files + DB snapshots to `assets_staging/legacy_games_backup_v25_0/legacy_games_archive_v25_0.tar.gz` (`sha256: ffba5c9a17a0d87350c7384f447804c1006af21be4caaf914a28a82f6f5693d6`) and deleted `20` retired legacy games (`active_legacy_games=0`, `playable_legacy_routes=0`, `user_data_loss=0`). Legacy slugs return HTTP `410 Gone`; prior learner XP remains readable via `/api/v25/gamehub/legacy-history`.
- **3 Verified Open-Source Games Built (`G1–G6 PASS`):**
  1. `hellshard` (`JaynusHUB/hellshard` @ `3385d9c84c13d977c6b842c57d917939cd1e1677`, MIT + CC0) — `396` files, `9,831,677 B` (`13s · 10 thao tác` CDP verified).
  2. `infernal_ascent` (`JohnVonDrashek/dungeon-crawler-now` @ `c64ee3c6247eafd9f0efa09403b111a6925232c7`, MIT) — `84` files, `3,640,512 B` (`14s · 8 thao tác` CDP verified in `The Hub`).
  3. `embervale` (`NicholasAryelFerreira/embervale` @ `4f6f53f4f847118ba58e478e5edb0ba930d048ec`, MIT) — `9` files, `185,390 B` (`11s · 8 thao tác` CDP verified).
  - Replaced old arcade UI with Steam/Xbox Game World launcher (`GameWorldPage.tsx`, `GamePlayerHost.tsx`), HMAC session/telemetry anti-cheat (`zopa-v25-bridge.js`, `/api/v25/gamehub/*`), and removed fake `WPM/Wave` HUD & `"Gửi Enter vào Game"`.
- **Mascot Polish & Budget (`PASS`):** Removed `Dolphin.glb`, `RobotExpressive.glb`, `Fox.glb`; deployed transparent alpha cutout `/assets/brand/zopa-official-cutout.png`; staged 4 CC0 1.0 Quaternius 3D candidates (`AquaChibi`, `BubbleFish`, `ChibiDragon`, `ChibiCat`) with 4-angle WebGL preview renders (`OWNER_ACCEPTED=0`). Initial JS gzip `145,692 B <= 256,000 B`, `sw.js` `zopalish-root-v25-0`, Android `2.3.0` (`versionCode = 5`).
- **Remaining Blockers:** `OAUTH_E08_LIVE_CONFIG = BLOCKED` (Render Google OAuth env vars); `ANDROID_PHYSICAL_DEVICE = NOT_TESTED`.

---

# ZOPALISH V24.9.1 — MEDIA CLOCK, TRANSCRIPT, OAUTH, ANDROID & MASCOT RECOVERY REPORT (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V24.9.1-20261207` (`build_id: "ZOPALISH-V24.9.1-20261207-media-lock"`)
- **OWNER_ACCEPTED:** `0` (Pending owner review; legacy Dolphin removed (`404` live), `#companion` defaults to approved 2D `/assets/brand/zopa-official-avatar.png` with 3D behind staging toggle per `MASCOT_SHORTLIST_V24_9.json`)
- **Service URL:** `https://zopalish.id.vn/`
- **Health Check (`200 OK` live):** `status: "ok"`, `version: "17.0.0-master"`, `release_tag: "ZOPALISH-V24.9.1-20261207"`, `build_id: "ZOPALISH-V24.9.1-20261207-media-lock"`, `cloud_backend: "turso"`, `monetization_enabled: false`
- **V24.9.1 Verified Commits & CI Runs:**
  - `release/soft-aurora-zopa`: `de8ce64f487fefe581c9ef2a8ee0797700644948` (CI Run `47750996599`: `completed successfully`)
  - `main`: `eaa4461b66b2d1b1bdba00c7b8e1d95de9ea7766` (CI Run `47751020332`: `completed successfully`; Post-Deploy Guard Run `47751412240`: `completed successfully`)
  - Live CDP on `https://zopalish.id.vn/`: Baby Bear (`chxQb4YRC2U`) `badge: "✓ Đồng bộ chuẩn (54%)"`, `14` cues, `idleIdx: -1`, `playing_17s: {ms: 16614, idx: 1, state: "PLAYING"}`; `#companion` `has2dStage: true, hasCanvas3d: false`; `390x844` `overflowPx: 0`, `zopaOverlay: false`; `/api/auth/oauth/health` `invalid_google_client_id_format`; `Dolphin.glb` `404`.
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Prior V24.6 Verified Release Commits:**
  - `release/soft-aurora-zopa`: `67f9b1f90f301d391fd68467005fa13d9f340282` (CI Run `47743091780`: `6/6 completed/success`)
  - `main`: `c87af23b52c8b5e4a44f4f224249c0bc3e6efdf2` (CI Run `47743097459`: `6/6 completed/success`; Post-Deploy Guard Run `47743432365`: `completed/success`)
- **Latest V24.9.1 Report & Audits:** `docs/v24_reports/V24_9_1_RECOVERY_REPORT.md`, `docs/v24_reports/MEDIA_COVERAGE_AUDIT.json`, `docs/v24_reports/MEDIA_SYNC_E2E_REPORT.json`, `docs/v24_reports/BUG_REGISTER.json`, `docs/v24_reports/MASCOT_SHORTLIST_V24_9.json`

## 0. V24.9.1 Summary (Inheriting V24.2 – V24.6)

- **Unified Media Clock & YouTube/Audio Sync (`mediaController.ts`, `SharedMusicVideoStudio.tsx`, `VideoPodcastPage.tsx`, `ListeningRoom.tsx`):** Replaced timer drift and `IDLE 00:00` sentence-0 false highlights with a 9-state playback machine (`IDLE|LOADING|READY|PLAYING|PAUSED|BUFFERING|SEEKING|ENDED|ERROR`), 8-state sync badge (`SYNCED_LIVE`, never falling back to `0%`), `O(log N)` binary-search `findActiveLyricIndex`, `YT.Player` `origin` + `onPlaybackRateChange` without parent remount churn, and genuine `el.pause()`/`el.play()` in `ListeningRoom.tsx` preserving `currentTime` (`00:04 -> 00:04` across `2.5s` pause -> `00:07` on resume; `Strict` hides transcript).
- **Preschool Media & 10-Status Audit (`repair_preschool_media_v24_9.py`, `audit_and_recover_media_coverage.py`, `PreschoolWorldPage.tsx`, `ZopaSpeech/classifier.py`):** Separated sound cues (`(chimes)`, `(gentle music)`) into `instrumental_gaps`; recovered `song-05-are-you-sleeping` (`chxQb4YRC2U`) with `14` real Baby Bear cues (`10298..113925 ms`, `cov=0.54`, zero `"Brother John"` in `lyrics_youtube`); isolated WebAudio `lyrics_timed` from YouTube `lyrics_youtube`. Audited `3,607` items (`VERIFIED_SYNCED: 533`, `REAL_TRANSCRIPT_UNALIGNED: 83`, `PARTIAL_TRANSCRIPT: 9`, `MISSING_TRANSCRIPT: 2916` [including `2,908` videos due to YouTube `IpBlocked` throttling], `WRONG_RECORDING: 2`, `QUARANTINED: 64`, `placeholder_detected: 0`).
- **OAuth Validation & Android Wrapper (`server.py`, `App.tsx`, `android_app/`):** Added `_is_valid_google_client_id()`, `/api/auth/oauth/health`, `?oauth_error=` UI alert, `WindowInsets` (`systemBars | displayCutout | ime`) and `CustomTabsIntent` + `zopalish://auth` (`versionCode = 4`, `2.2.0`; CI `android-build-check`; physical Android device `NOT_TESTED`; live Google OAuth `BLOCKED` pending valid Render Cloud Console env vars).
- **Mobile Liquid Glass & Mascot 2D Gate (`Layout.tsx`, `HomePage.tsx`, `ZopaCompanion.tsx`, `ZopaRoomPage.tsx`):** De-crowded mobile top bar (`360px`/`390px` `0px` overflow, zero `"T..."` truncation, zero Zopa overlay `< 1024px`), gated `#companion` to approved 2D avatar until `OWNER_ACCEPTED=1`, and verified `initial_js_gzip_bytes = 147,498 B <= 256,000 B` (`sw.js` `zopalish-root-v24-9-1`).

## 1. V24.2 Before vs After Performance (`docs/v24_reports/V24_2_PERF_REPORT.json` & Live Prod)

| Metric | V24.2 Baseline (`https://zopalish.id.vn/`) | V24.2 Local Re-Gate (`127.0.0.1:8089`) | Live Prod (`https://zopalish.id.vn/`) |
|---|---:|---:|---:|
| Initial JS gzip (`dist/index.html` preloads) | `146,093 B` | `147,010 B` (`<= 256 KB` PASS) | `147,010 B` PASS |
| Heavy chunks loaded on `#home` (`three`/`phaser`/`ocr`) | `[]` | `[]` | `[]` (`0` heavy chunks) |
| Desktop `1440x900` cold FCP / LCP / CLS | `1968 ms` / `1968 ms` / `0.0092` | `624 ms` / `624 ms` / `0.0785` | N/A |
| Desktop `1440x900` warm FCP / LCP / CLS | `484 ms` / `484 ms` / `0.0091` | `224 ms` / `224 ms` / `0.0986` | N/A |
| Mobile `390x844` cold LCP / INP / CLS | `1196 ms` / `56 ms` / `0.2772` | `428 ms` / `72 ms` / `0` | `0px` overflow PASS |
| 20 cached hash transitions (`p50` / `p95`) | N/A | `39.45 ms` / `68.91 ms` (`<= 300 ms`) | N/A |
| `GET /api/exams?exam_type=IELTS&page=1&page_size=24` | `135,974 B` (`161` items) | `21,131 B` (`-84.46%`, `p50=21.4 ms`) | `21,131 B` (`24/161`), `p50=402.15 ms` *(1 cold outlier `5951.9 ms`; baseline `2201.25 ms`)* |
| `GET /api/v17/cefr/matrix` (`15` reqs `p50` / `p95`) | `564.03 ms` / `922.27 ms` | `1.84 ms` / `2.27 ms` | `200 OK` |
| Service Worker cache | `zopalish-root-v2` | `zopalish-root-v24-2` | `zopalish-root-v24-2` |

## 2. V24.2 Recovery & Verification Summary

- **Turbo Performance & Caching (`api.ts`, `audio.ts`, `server.py`, `sw.js`):** In-flight GET dedupe, short TTL cache, route `AbortController` cancellation, `blob:` URL & `AudioContext` disposal, cached metadata summary index + SQL `page`/`page_size` pagination (`-84.46%` IELTS list payload), and SW cache `zopalish-root-v24-2`.
- **64 MB Streaming Upload & Hybrid OCR (`SmartClassroomPage.tsx`, `OcrScannerWorkspace.tsx`, `smart_classroom_v17.py`, `ocr_vocab_analyzer.py`, `server.py`):** Removed fake `20->55->90` upload progress; implemented 2 MB disk-streaming chunked upload (`UPLOAD -> VALIDATE -> EXTRACT -> OCR -> INDEX -> COMPLETE`), SHA-256 + `OCR_ENGINE_VERSION` caching, selective low-text batch OCR (`pypdf` first), page-range selector, and Cancel/Retry/Resume (verified on 36.00 MB / 36.50 MiB PDF in `0.16s` backend / `92.02 MB/s` Playwright + `14ms` rAF).
- **Mascot Replacement (`ZopaMascot3D.tsx`, `ZopaRoomPage.tsx`, `MASCOT_LICENSE_MANIFEST.json`):** Backed up and removed `Dolphin.glb` (`404` on live `https://zopalish.id.vn/assets/zopa/glb/Dolphin.glb`), `DolphinMascot.tsx`, `ZopaDolphinRig.tsx`, `ZopaAquariumWorld.tsx`, `dolphinMascotController.ts`, `pixarDolphinBuilder.ts`, `zopa3dModel.ts`; mounted CC0 1.0 `RobotExpressive.glb` (`463,988 B`, `200 OK` live) and `Fox.glb` (`162,852 B`) with studio lighting, WebGL disposal, XP/care persistence (`0 -> 2` XP), and `OWNER_ACCEPTED=0`.
- **Cohesive Pixel RPG & Roguelite (`PhaserAetherVillage.tsx`, `PhaserLexiconHollow.tsx`):** Rebuilt `Aether Village Chronicles` on a single-palette 16x16 Kenney Tiny Town/Tiny Dungeon/RPG Urban `44x26` world with 4 story quests + Inventory/Skills HUD (`60.2 FPS` desktop / `60.6 FPS` mobile) and upgraded `Lexicon: The Hollow` (`60.7 FPS`), backed by `376` CC0 files in `ASSET_LICENSE_MANIFEST.json` with `0` 404s.
- **IELTS Writing & Exam Bank Repair (`repair_v24_2_exams.py`, `ReadingWritingRoom.tsx`, `server.py`):** Repaired `omni_english.db` IELTS Writing (`id=5,6,7,8,33,126..133`), Aptis Writing, `aptis_practice.sqlite` (`100001` process diagram SVG), and `ultra_exam_bank.sqlite`; fixed `ErrorFeedbackItem` rendering and deterministic IELTS Writing rubric grading (`Band 7.0`, `TA/CC/LR/GR`).
- **ZopaCrawl Engine (`ZopaCrawl/`, `zopacrawl_integration.py`, `AdminConsolePage.tsx`):** Free independent WaterCrawl alternative (`33/33` tests PASS) with Sitemap/RSS/OpenSearch discovery, HTML/PDF/DOCX/OCR extractors, BM25 semantic search, SHA-256/shingle dedup, license verifier, Knowledge Graph, Python SDK, JSON-RPC 2.0 MCP server, Turso CAS lease + monotonic `fencing_token`, active-user presence & Resource Guard, autonomous gap-audit + `exam_publishing_gate` loop, and Linear-styled Admin dashboard. *(Standalone new private repo `nonamevn1206/ZopaCrawl` is `BLOCKED` pending `gh`/PAT auth).*
- **ZopaSpeech Real Media Engine (`ZopaSpeech/`, `zopaspeech_engine.py`, `auto_subtitle_ai.py`):** Removed hardcoded 1-line fake placeholder from `/api/music/import` and Tier 5 LLM hallucinations from `auto_subtitle_ai.py`; built real SRT/VTT/LRC/JSON/TXT parser, multi-hour chunked durable job queue (`PARTIAL_READY` -> `READY`), deterministic `en-GB`/`en-US` pronunciation scoring, `.srt/.vtt/.lrc/.json` subtitle upload in `VideoPodcastPage.tsx`, and live YouTube real extraction (`R1vskiVDwl4`: `176` segments, `704s`, `ytdlp_json3`).
- **ZopaGameHub Real Open-Source Games (`public/games/`, `SandboxedGameHost.tsx`, `zopagamehub_routes.py`):** Verified untouched originals in headless Chrome (`Neverwell Moor` MIT/CC-BY-SA-3.0 + `Gothicvania Cemetery` MIT/Ansimuz CC0), integrated with origin-checked `zopa-game-bridge.js` and **English Inside Gameplay** adaptive CEFR quests/IPA/TTS/SRS (`0 -> 30 XP` Chrome bridge PASS).
- **Listening Exam & Storage Care Repairs (`repair_v24_3_listening_and_exams.py`, `auto_storage_care.py`):** Repaired all 13 unquarantined missing-audio Listening exams (`0` unquarantined missing audio across all 3 DBs); fixed cross-loop `_get_maintenance_lock()` and added low-disk ingestion pause + ZopaCrawl temp/quarantine cleanup.
- **Security Scan & V24.6 Acceptance Gate (`scripts/qa_v24_6_acceptance.py`, `V24_6_PERF_REPORT.json`):** `scan_repo_secrets_and_rights.py` (`0` issues), `146,999 B` initial JS gzip (`0` heavy preloads on `#home`), Desktop `892ms FCP / 1336ms LCP / 0.0737 CLS`, Mobile `0px` overflow, cached transitions `93.33ms p95`, interactive APIs `12–50ms` idle vs under ZopaCrawl tick (`-7.52%` to `+9ms`), TTS `12.83ms`, Listening 143 `21.8ms`, SW `zopalish-root-v24-6`, and `0` broken URLs in Chromium.

## 3. Google Drive Sync (`15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL` Only)

- `IMPORT_EXPORT` (`12m3yyzrfAO6uv6v_5V_dzYdkKDCedUTm`):
  - `RELEASE_REPORT.md`: `1I20OoLbv3vzN66e1UtKCqF6DEhT-VLdp`
  - `V24_2_RECOVERY_REPORT.md`: `1RPLYlD5bQGJN2je3d4ySWv3uX_mTngmu`
  - `V24_2_PERF_REPORT.json`: `1xavi_qbtv3WKaBe7FjeofWmZxhuVUIrl`
  - `CI_CD_RECOVERY_REPORT.md`: `1zRagOu-8rWl0ro-yc-aMh8ItyjR3-k9E`
  - `V24_TEST_REPORT.md`: `1-8hyN6jLI74e6icLvQbzFFECYE5-kAZw`
  - `PERF_BEFORE_AFTER.json`: `113il2lD3JzVkTuqoepoKIx5avwficV0z`
- `CONTENT_LICENSES` (`1VByhyZxZTyhyY8T38LFy7qCxEssHJLul`):
  - `ASSET_LICENSE_MANIFEST.json`: `1Wnh_3X8FvkW9R_s6VM07kMRZHOmoi-3I`
  - `MASCOT_LICENSE_MANIFEST.json`: `10jlfxsJQBHzLGpAulICiF2Gf3AupFp4y`
- `GAME_ASSETS` (`1BpVqBVaEHEF0GQaeUqrqw94zAdrHngUe`):
  - `ZOPALISH_V24_PIXEL_GAMES_CC0.zip`: `1dmXu9Urr1ZDMmOE_Fkk3IgAq-zsA6qrz`
- `IMAGES` (`1dKiDQNr8N9KD4qj9xQ31SlgJ6UbDYh9R`):
  - `prod_home_1440.png`: `1qfnUrjIrPLLV1hw5TkiM08wzWLeDKXLx`
  - `prod_music_studio.png`: `1OkGj-11V8Qa86ghOrOYEIS3z4kvaOqwp`
  - `prod_game_lexicon_hollow.png`: `1p6PbUtD2mXLExqc08yacuqvHx8ock78n`
  - `prod_game_aether_village.png`: `1rQIxgyxJDFwOk1YzgAac8kzMVNOv7SIF`
  - `zopa_robot_local.png`: `1jv5se7uL7flf2QWi189I9701j1RuSJC2`
  - `zopa_fox_local.png`: `1RQVLtYpIX_6xWyZg5JkouNFGGChVlhGh`
  - `aether_village_local.png`: `12eU6iyt7ztnQm2yhBF4Y7XME7V8ZZsoB`
  - `ielts_5_submitted_local.png`: `166w6OSjXXJcMg4xw0wOc0ee4_EKoNyVg`
- **V24.6 Drive Artifacts (`15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL`):**
  - `V24_6_RECOVERY_REPORT.md`: `1Jomy0VBvHm1m1dGWSQT5zt3D_upVYxNY`
  - `V24_6_PERF_REPORT.json`: `1aI4gyZuuDC7bumHQqAZwqup2HFdyNwR0`
  - `ZOPACRAWL_SOURCE_MANIFEST.json`: `11xuUMIgIaKY6MBfXSEuEaYZrUnMsrLX3`
  - `ZOPASPEECH_MEDIA_AUDIT.json`: `1xn68gbFBM5WooiMsiZI1MH4BMIulpUL1`
  - `GAME_LICENSE_MANIFEST.json`: `1QnIEDttmpWLWEn3PUiofODuqf4xdUOuY`
  - `qa_admin_zopacrawl.png`: `1NtPOQvad_npN9uWgiDGnyFyu0GY61k-z`
  - `qa_game_neverwell_moor.png`: `1W5FFy7xWVcYOTZFAi_tt-nLc4U8RhIIz`
  - `qa_game_gothicvania.png`: `1fUhepBZNBd9unKihSE07qmAnws5HTKtT`
  - `qa_exams_listening_ielts.png`: `1BYuHpvDg4V-olcJxIsVA07YQ8anIQnz6`
  - `qa_mascot_3d.png`: `1_NjP57r7jRehyefDVrY3ruTJrW4bZ3Zq`

## 4. V24.6 Verified Commits, CI Runs & Live Production Parity

- **Initial V24.6 Feature Commits:**
  - `release/soft-aurora-zopa`: `835ce6c56c0f8b4c2b0ed864ccd19ae44be8123d` (CI Run `47741449328`: `6/6 success`)
  - `main`: `fdd0d23c65bdead24e184210be91c1f5d54c7ff9` (CI Run `47741463288`: `6/6 success`; Post-Deploy Guard Run `47741911222`: `success`)
- **Final V24.6 Docker & CI Parity Commits (Live Deployed):**
  - `release/soft-aurora-zopa`: `67f9b1f90f301d391fd68467005fa13d9f340282` (CI Run `47743091780`: `6/6 completed/success` including `docker-parity-check`)
  - `main`: `c87af23b52c8b5e4a44f4f224249c0bc3e6efdf2` (CI Run `47743097459`: `6/6 completed/success`; Post-Deploy Guard Run `47743432365`: `completed/success`)
- **Live Render Checks (`https://zopalish.id.vn/`, verified after `c87af23` rollout):**
  - `GET /health` -> `200 OK` (`release_tag: "ZOPALISH-V24.6-20261207"`, `build_id: "ZOPALISH-V24.6-20261207-unified"`, `cloud_backend: "turso"`)
  - `GET /assets/mascot/RobotExpressive.glb` -> `200 OK` (`450,369 B` compressed transfer) | `GET /assets/zopa/glb/Dolphin.glb` -> `404`
  - `GET /games/neverwell-moor/index.html` -> `200 OK` (`3,514 B`) | `GET /games/gothicvania-cemetery/index.html` -> `200 OK` (`1,192 B`)
  - `GET /api/zopaspeech/audit` -> `200 OK` (`videos_total: 2950`, `videos_with_real_transcript: 42`, `placeholder_detected: 0`)
  - `GET /api/v24/gamehub/catalog` -> `200 OK` (`schema: "zopalish-gamehub-license-manifest-1.0"`, `neverwell_moor` present)
  - `GET /api/v24/admin/zopacrawl/status` -> `401` (`Authentication required.`)
