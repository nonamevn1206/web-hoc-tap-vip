# ZOPALISH MASTER V4.7 — RECONSTRUCTION ARCHITECTURE & VERIFICATION SUMMARY

- **Date:** `2026-12-04`
- **Active Workspace:** `E:\Zopalish_ULTRA` (Sole Agent: Antigravity)
- **Live Preview URL:** `http://127.0.0.1:8089` (`BUILD_ID = V4.7-20261204-r1`, `MONETIZATION_ENABLED = false`)

## Key Architectural Upgrades Delivered in V4.7
1. **Hybrid UK/US TTS & Unified Media Coordinator:**
   - `backend/audio_engine.py`, `backend/server.py` (`/api/audio/tts` GET+POST, `/api/audio/stream`, `/api/audio/word/{word}`): fast `en-US-AriaNeural` / `en-GB-LibbyNeural`, bounded persistent disk cache (`.cache/tts_cache/`) + 24MB RAM LRU, 1.5s parallel Oxford lookup, Windows SAPI offline WAV fallback with honest `X-Accent-Resolved` and MIME headers.
   - `web_portal/js/api.js`, `web_portal/js/editorial_home.js`: `ZopaMediaController` + `OmniTTS` playback state machine preventing stale UI `'Đang phát...'` states, aborted-request playback leaks, and float rate failures.
2. **Server-Enforced Multi-User Isolation:**
   - HMAC-signed `zopa_sid` guest cookie middleware, strict `resolve_user_id()`, WebSocket identity resolution, `exam_sessions` attempt lifecycle with `403` ownership checks, and client logout/switch teardown (`client_vault.js`, `exams.js`).
3. **Educational Integrity Rebuild & Quality Gate (`190/190` Clean):**
   - `scripts/educational_quality_gate.py`, `scripts/k12_topic_bank.py`, `scripts/k12_topic_bank_upper.py`, `scripts/rebuild_k12_verified_curriculum.py`.
   - Non-destructive `k12_verified_units` overlay (`data/ultra_curriculum.sqlite`) eliminating 190/190 defective legacy payloads, restoring authentic Grade 1 Global Success Unit 1 (`B/b`, `/b/`, `ball`, `bike`, `book`, `Bill`), and populating `📖 Tài liệu Chủ đề` (`modules_v12.js`) across all 190 units.
4. **UI/UX Shell Reconstruction (`v47_design_system.css`):**
   - 4 collapsible sidebar groups, topbar breadcrumb & global UK/US accent toggle, asymmetric 2-column Bento Hero with integrated Cinema Voice Showcase, 4-step path strip, and `zopalish-v36-v47` cache key (`sw.js`).
5. **Examinations, Karaoke Spotlight, Video SSRF Guard & Games:**
   - `scripts/expand_v47_exams.py`: fixed zero-result Aptis A1 filter (`A1=5, A2=5, B1=5, B2=150`) with neural speech MP3s & CC0 photos; replaced crude Cambridge A2 Key Part 7 geometry with 3-panel illustrated storyboards (`web_portal/assets/v47-storyboards/`) across all 22 `cambridge_a2_rw` sets; added WebAudio live mic VU meter (`aptis_speaking.js`, `exams.js`).
   - `web_portal/js/music_studio.js`: fixed duplicate `YT.Player` race + async `trackLoadSeq` cancellation, added Karaoke Spotlight banner, `⏹ Dừng hẳn`, A–B repeat, speed selector, and persisted sync offset calibration.
   - `backend/server.py`: added `validate_youtube_import_target` SSRF allowlist and YouTube oEmbed existence verification.
   - `web_portal/js/social_lms.js`: explicit `🤖 AI Practice Bot (Mô phỏng)` opponent labeling.

## Detailed Sub-Reports
- [OWNER_ACCEPTANCE_REPORT.md](file:///E:/Zopalish_ULTRA/docs/OWNER_ACCEPTANCE_REPORT.md)
- [CURRICULUM_QUALITY_REPORT.md](file:///E:/Zopalish_ULTRA/docs/CURRICULUM_QUALITY_REPORT.md)
- [USER_ISOLATION_REPORT.md](file:///E:/Zopalish_ULTRA/docs/USER_ISOLATION_REPORT.md)
- [PERFORMANCE_REPORT.md](file:///E:/Zopalish_ULTRA/docs/PERFORMANCE_REPORT.md)
- [ZOPALISH_COMPLETION_MATRIX.md](file:///E:/Zopalish_ULTRA/ZOPALISH_COMPLETION_MATRIX.md)
- [ZOPALISH_IMPLEMENTATION_LEDGER.md](file:///E:/Zopalish_ULTRA/ZOPALISH_IMPLEMENTATION_LEDGER.md)
