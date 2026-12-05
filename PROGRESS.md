# ZOPALISH MASTER V17 — PROGRESS LOG (`17.0.0-master`)

- **Current Version:** `17.0.0-master` (`ZOPALISH-MASTER-V17-20261205`)
- **Production URL:** `https://zopalish.id.vn/` (`cloud_backend: turso`, `monetization_enabled: false`)
- **OWNER_ACCEPTED:** `0` (awaiting owner final review)

## Completed Stages (V17)
1. **Stage 0 — Recovery & Checkpoint:** Verified pre-V17 backup `E:\Zopalish_ULTRA_Backups\checkpoint_20261205_162129_pre_v17_master.zip` (`6681` files, `4979.96 MB`).
2. **Stage 1 — Smart Classroom LMS & AI Exam Engine:** Added 7 Turso/SQLite tables in `backend/cloud_user_db.py`, implemented `backend/smart_classroom_v17.py` (RBAC, 2-classroom isolation, pure-Python PDF/DOCX/PPTX/TXT/OCR extractor, NL blueprint exam generator, grounded citations, shuffled variants, `.pdf`/`.docx`/`.csv`/`.xlsx` exports, timed online exam engine, HMAC-SHA256 QR attendance + anti-replay + audit log, present-only random oral exam), and hardened legacy LMS endpoints in `backend/server.py`.
3. **Stage 2 — CEFR Pre-A1..C2 Matrix & Zopa AI V3:** Added `backend/cefr_mastery_routes.py` (`/api/v17/cefr/matrix`, `/api/v17/cefr/adaptive-path`) and upgraded `backend/ai_engine.py` `tutor_answer` with real executable tools (`hybrid_rag_fts5`, `tool_lookup_vocab`, `tool_find_exam_set`, `tool_generate_oral_prompt`).
4. **Stage 3 — Unified Seamless Dolphin & Media Engine V2:** Sculpted continuous `LatheGeometry` spline chibi dolphin hull in `dolphinMascotController.ts`, unified legacy `ZopaDolphinRig.tsx` adapter, added playlist Next/Prev/Shuffle/Repeat controls in `SharedMusicVideoStudio.tsx` & `MusicStudioPage.tsx`, confirmed Android WebView `mediaPlaybackRequiresUserGesture = false` in `MainActivity.kt`.
5. **Stage 4 — Simplified 8-Group UI & Feature Surfaces:** Re-structured `Layout.tsx` to 8 clean collapsible groups with inline search & recent visits, preserved all legacy hash aliases in `App.tsx`, created `SmartClassroomPage.tsx`, added CEFR Pre-A1..C2 Matrix + Adaptive Steps to `RoadmapPage.tsx`, surfaced AI V3 tool badges & recommended actions in `WritingAiTutorPage.tsx`, and wired playlist step/repeat props in `PreschoolWorldPage.tsx`.
6. **Stage 5 — Build, 9 Regression Suites, APK & Cloud Release:** Built `frontend_next/dist`, passed 9/9 Python test & secret-scan suites, rebuilt Android debug APK, pushed `release/soft-aurora-zopa` & merged cleanly to `main` (no `--force`), verified Render `https://zopalish.id.vn/`, executed live Chromium QA, and synced sanitized reports to confirmed Drive root `15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL`.
