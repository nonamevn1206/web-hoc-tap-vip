# ZOPALISH V24.2 — CRITICAL RECOVERY & TURBO PERFORMANCE REPORT

- **Release Tag:** `ZOPALISH-V24.2-20261206` (`build_id: "ZOPALISH-V24.2-20261206-turbo"`)
- **Service URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **V24.2 Code Commits:**
  - `release/soft-aurora-zopa`: `4afef770c7fe0fa798da692fe4bf74beb7bfafb0`
  - `main`: `7a450b197abbb160b0bf044cec2a1711ba507957`
  - Verified Production Git Tag: `prod-verified-7a450b1-47720816811`
- **Green GitHub Actions Runs (All Jobs `success`):**
  - `Zopalish CI` (`release/soft-aurora-zopa`): Run [`47719385075`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47719385075) — 6/6 jobs `success`
  - `Zopalish CI` (`main`): Run [`47720502536`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47720502536) — 6/6 jobs `success`
  - `Post-Deploy Guard & Safe Rollback` (`main`): Run [`47720816811`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47720816811) — `success`
- **OWNER_ACCEPTED:** `0`

---

## 1. Performance Before vs After (`V24_2_BASELINE.json` vs `V24_2_PERF_REPORT.json` & Live Prod)

| Metric | V24.2 Baseline (`https://zopalish.id.vn/`) | V24.2 Local Re-Gate (`127.0.0.1:8089`) | V24.2 Live Prod (`https://zopalish.id.vn/`) |
|---|---:|---:|---:|
| Initial JS gzip (`dist/index.html`) | `146,093 B` | `147,010 B` (`<= 256 KB` PASS) | `147,010 B` PASS |
| Heavy chunks on `#home` (`three`/`phaser`/`ocr`) | `[]` | `[]` | `[]` |
| Desktop `1440x900` cold FCP / LCP / CLS | `1968 ms` / `1968 ms` / `0.0092` | `624 ms` / `624 ms` / `0.0785` | N/A |
| Desktop `1440x900` warm FCP / LCP / CLS / INP | `484 ms` / `484 ms` / `0.0091` / `32 ms` | `224 ms` / `224 ms` / `0.0986` | N/A |
| Mobile `390x844` cold LCP / INP / CLS | `1196 ms` / `56 ms` / `0.2772` | `428 ms` / `72 ms` / `0` | N/A |
| 20 cached hash transitions (`p50` / `p95`) | N/A | `39.45 ms` / `68.91 ms` (`<= 300 ms`) | N/A |
| `GET /api/exams?exam_type=IELTS&page=1&page_size=24` payload | `135,974 B` (`161` items unpaginated) | `21,131 B` (`-84.46%`, `p50=21.4 ms`, `p95=21.98 ms`) | `21,131 B`, `24/161` items, `p50=402.15 ms` *(vs `2201.25 ms` baseline, -81.7%; 1 cold outlier `5951.9 ms`)* |
| `GET /api/v17/cefr/matrix` (`15` reqs) | `p50=564.03 ms` / `p95=922.27 ms` | `p50=1.84 ms` / `p95=2.27 ms` | Verified `200 OK` |
| Service Worker cache | `zopalish-root-v2` | `zopalish-root-v24-2` (purges legacy caches & `Dolphin.glb`) | `zopalish-root-v24-2` |

---

## 2. Recovery Summary Across All 6 P0 Areas

1. **Turbo Performance (`#home`, `api.ts`, `audio.ts`, `server.py`, `sw.js`):**
   - Added in-flight GET dedupe, short TTL caching (invalidated on mutations/auth), and route-change `AbortController` cleanup in `frontend_next/src/lib/api.ts`.
   - Added `blob:` object URL revocation & `AudioNode`/`AudioContext` release in `frontend_next/src/lib/audio.ts`.
   - Replaced heavy `/api/exams` full-blob dump with cached metadata summary index + SQL pagination (`page=1&page_size=24`, omitting `content_json`/`questions_json`), reducing payload size by **84.46%**.
   - Bumped `frontend_next/public/sw.js` and `web_portal/sw.js` to `zopalish-root-v24-2` to purge legacy caches.

2. **36 MB+ Streaming Chunked Upload & Hybrid OCR (`SmartClassroomPage.tsx`, `OcrScannerWorkspace.tsx`, `smart_classroom_v17.py`, `ocr_vocab_analyzer.py`, `server.py`):**
   - Removed fake hardcoded `20 -> 55 -> 90` upload progress (`SmartClassroomPage.tsx`) and base64/single-RAM buffering.
   - Implemented 64 MB disk-streaming 2 MB chunked uploads (`/documents/upload/{init,{job_id}/chunk,{job_id}/complete}` & `/api/ocr/jobs/...`) with real MB / total MB, MB/s speed, durable stages (`UPLOAD -> VALIDATE -> EXTRACT -> OCR -> INDEX -> COMPLETE`), SHA-256 + `OCR_ENGINE_VERSION` caching, selective low-text batch OCR (`pypdf` direct text extraction first), page-range/chapter selector, Cancel (`AbortError` handled gracefully) + Retry/Resume, and strict Classroom RBAC (`401`/`403`).
   - Verified in both automated Python test (`test_v24_2_ocr_exams_perf.py`: 36.00 MB streamed in 0.16s, SHA-256 cache hit PASS) and real Chromium Playwright (`36.50 MiB` PDF in `20` chunks, `92.02 MB/s`, `14ms` UI rAF, Cancel -> Retry/Resume -> `COMPLETE`).

3. **Complete Removal of Old Dolphin Mascot & New CC0 3D Mascot (`ZopaMascot3D.tsx`, `ZopaRoomPage.tsx`, `MASCOT_LICENSE_MANIFEST.json`):**
   - Archived legacy dolphin files to `E:\Zopalish_ULTRA_Backups\v24_2_legacy_dolphin_backup\` and deleted `Dolphin.glb` across `public/`, `dist/`, `web_portal/assets/`, and `web_portal/next/assets/`, plus `DolphinMascot.tsx`, `ZopaDolphinRig.tsx`, `ZopaAquariumWorld.tsx`, `dolphinMascotController.ts`, `pixarDolphinBuilder.ts`, `zopa3dModel.ts`, and ocean-scene clutter.
   - Live production `GET https://zopalish.id.vn/assets/zopa/glb/Dolphin.glb` returns **`404`**.
   - Mounted verified **CC0 1.0** `RobotExpressive.glb` (`463,988 B`, 14 skeletal animations) and `Fox.glb` (`162,852 B`, 3 animations) at `/assets/mascot/` (`GET https://zopalish.id.vn/assets/mascot/RobotExpressive.glb` -> `200 OK`), lazy-loaded in `ZopaMascot3D.tsx` with studio lighting, WebGL disposal on unmount, `IntersectionObserver` pause, 2D fallback, and full XP/level/care persistence (`0 -> 2` XP verified).

4. **Cohesive CC0 Pixel RPG & Action Roguelite (`PhaserAetherVillage.tsx`, `PhaserLexiconHollow.tsx`, `GameWorldPage.tsx`):**
   - Replaced the green/tan-cross checkerboard village & GothicVania house style mismatch with a single-palette 16x16 **Kenney Tiny Town + Tiny Dungeon + RPG Urban** cohesive town (`44x26` `TILE=32`: Town Square fountain, bordered paths, 3 cottages with chimney smoke, Silverbrook Bridge + river, Whispering Forest fireflies, Ancient Dungeon Courtyard), 4 story quests with typed English clue synthesis, Inventory/Equipment/Skills HUD, keyboard + touch D-pad, and save/reload (`test_v24_2_games.py` PASS: `376` CC0 files, `0` 404s, `60.2 FPS` desktop / `60.6 FPS` mobile).
   - Upgraded `PhaserLexiconHollow.tsx` with seamless integer parallax, bordered platform caps, warm torch lighting, hitstop/shake, double-jump, dash ghosts, 3-hit combo, and 2-phase Vampire Boss (`60.7 FPS`, `0` 404s).

5. **IELTS Writing & Exam Bank Repair (`ReadingWritingRoom.tsx`, `ExamAcademyPage.tsx`, `repair_v24_2_exams.py`, `server.py`):**
   - Fixed `omni_english.db` IELTS Writing sets (`id=5,6,7,8,33,126..133`), Aptis Writing sets, `aptis_practice.sqlite` (`100001` 6-stage process diagram SVG), and `ultra_exam_bank.sqlite` (`verified_empty_remaining=0`, `PRAGMA integrity_check = ok`).
   - Verified `id=5`, `id=6`, `id=7`, and `id=100001` in Chromium: single matching chart per task (zero `Westfield Library Floorplan` bleed), interactive `<textarea>`, live word count (`150+`/`250+`), timer, autosave + reload restore, non-`0/0` counts, and deterministic IELTS Writing rubric grading (`Band 7.0`, `TA/CC/LR/GR`, readable Vietnamese `error_feedback`, `0` console/React errors).

6. **Local & CI Suites Passed:**
   - All 12 automated verification scripts (2 build/security gates: `scan_repo_secrets_and_rights.py`, `check_frontend_budget.py`; plus 10 backend/OCR/game/E2E suites: `test_v16_music_sync.py`, `eval_ai_tutor_v16.py`, `test_v17_cefr_and_ai_v3.py`, `test_v17_smart_classroom.py`, `test_v24_ai_storage.py`, `test_v24_classroom_game.py`, `test_v24_2_ocr_exams_perf.py`, `test_v24_2_games.py`, `test_storage_care_preservation.py`, `test_unified_master_e2e.py`) passed exit `0` locally and on Ubuntu GitHub Actions.
