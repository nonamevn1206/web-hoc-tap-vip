# ZOPALISH MASTER V5.2 — CONTROLLED SWARM & INTEGRITY SUMMARY

Updated: `2026-12-04 17:43` · Build ID: `V5.2-20261204-r1` · Service Worker: `zopalish-v38-v52` · Preview: `http://127.0.0.1:8089` · Protected: `8088`, `E:\OmniEnglish_AI`, `E:\Zopalish_CODEX`, `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE`

## 1. Controlled Native Swarm Execution
Executed inside `E:\Zopalish_ULTRA` under Coordinator oversight with strict disjoint file ownership and an independent QA verifier:
- **`exam-media`**: [EXAM_MEDIA_MANIFEST.json](file:///E:/Zopalish_ULTRA/docs/EXAM_MEDIA_MANIFEST.json), [EXAM_MEDIA_INTEGRITY_REPORT.md](file:///E:/Zopalish_ULTRA/docs/EXAM_MEDIA_INTEGRITY_REPORT.md), [CONTENT_DUPLICATION_REPORT.md](file:///E:/Zopalish_ULTRA/docs/CONTENT_DUPLICATION_REPORT.md), [build_v52_exam_media_integrity.py](file:///E:/Zopalish_ULTRA/scripts/build_v52_exam_media_integrity.py), [server.py](file:///E:/Zopalish_ULTRA/backend/server.py), [start_preview_8089.ps1](file:///E:/Zopalish_ULTRA/scripts/start_preview_8089.ps1).
- **`exam-music-ui`**: [exams.js](file:///E:/Zopalish_ULTRA/web_portal/js/exams.js), [music_studio.js](file:///E:/Zopalish_ULTRA/web_portal/js/music_studio.js), [game_world.js](file:///E:/Zopalish_ULTRA/web_portal/js/game_world.js).
- **`ui-shell-ref`**: Extracted 68 visual pack files into `references/v5_visual_pack/`, refined [v47_design_system.css](file:///E:/Zopalish_ULTRA/web_portal/css/v47_design_system.css), [index.html](file:///E:/Zopalish_ULTRA/web_portal/index.html), [sw.js](file:///E:/Zopalish_ULTRA/web_portal/sw.js), and authored [DESIGN.md](file:///E:/Zopalish_ULTRA/docs/DESIGN.md) & [AGENTS.md](file:///E:/Zopalish_ULTRA/docs/AGENTS.md).
- **`qa-verifier`**: Authored & executed [test_v52_regression_gates.py](file:///E:/Zopalish_ULTRA/scripts/test_v52_regression_gates.py) (12/12 Mandatory Regression Cases A–L), re-verified all V5.0/V4.7/quality/package/syntax checks, and authored [USER_ISOLATION_REPORT.md](file:///E:/Zopalish_ULTRA/docs/USER_ISOLATION_REPORT.md), [PERFORMANCE_REPORT.md](file:///E:/Zopalish_ULTRA/docs/PERFORMANCE_REPORT.md), and [OWNER_ACCEPTANCE_REPORT.md](file:///E:/Zopalish_ULTRA/docs/OWNER_ACCEPTANCE_REPORT.md).

## 2. Verified Root Causes & BEFORE/AFTER Repairs
1. **TOEIC Part 1 & Part 2 Media Integrity (`omni_english.db` & `server.py`):**
   - Root cause fixed: old fixer matched `viewBox` substring `'box'` on inline SVGs to `cargo_harbor.jpg` across `167` references (`109` active), while `32` active Part 2/3/4 items carried bogus `part=1` and mismatched `image_url`/`scene_label`.
   - Active `omni_english.db` Part 1 questions rebuilt with Image-First Authoring: **`76 -> 28`** across **28 distinct** CC0/CC-BY Wikimedia photos in `Exams 15 (Q1–Q2), 214 (Q1–Q6), 228 (Q1–Q2), 229 (Q1–Q6), 142 (Q1–Q6), 143 (Q1–Q6)`.
   - Cross-exam `omni_english.db` Part 1 duplicates: **`75 -> 0`**; within-exam Part 1 duplicates across all 3 exam DBs: **`62 -> 0`**; caption mismatches: **`61 -> 0`**.
   - Active bogus Part 2/3/4 images stripped: **`32 -> 0`** (`44` total cleaned); `209` `part` tags fixed; `11` duplicate/unbacked Part 1 sets quarantined (`144–151, 367, 368, 376`) while preserving historical user attempts; unsafe SVG photo fallbacks removed from `_sanitize_exam_payload()`.
2. **TOEIC Listening UI (`web_portal/js/exams.js`):**
   - Compact sticky bar (`#toeic-listening-sticky-bar`) with progress counter, synced timer, compact audio controls, and **`Chế độ Thi thật (Strict)` vs `Chế độ Luyện tập (Practice)`** switch.
   - Removed repetitive `[Ẩn chữ theo quy chế IIG — Nghe Audio để chọn]` option boilerplate; Part 2 suppresses photo rendering cleanly.
3. **Music Studio (`web_portal/js/music_studio.js`):**
   - Fixed `■ Dừng hẳn` (`stopPlayback`), Vinyl/YouTube toggle (`ytEmbedBlockedIds` honors copyright embed restrictions clearly with `💿 Đĩa Than (YT chặn nhúng)`), accurate live `Đặt A`/`Đặt B`, clickable `.music-lyric-row` seek, and pre-verse Spotlight countdown (`activeLineIdx = -1` before `00:20`).
4. **Typing Rush Keyboard Focus (`web_portal/js/game_world.js`):**
   - Fixed `startCanvasLoop()` calling `cleanupRuntime({ keepKeyboard: true })` so `runtime.keyHandler` is preserved across Word Odyssey WASD, Typing Rush canvas focus, and Sentence Architect.

## 3. Verified Live Chromium Evidence & Remaining Honest Limitations
- **Live Browser Round 1 & Round 2 (`http://127.0.0.1:8089`, `0` JS console errors, `0` HTTP `4xx/5xx`):**
  - Shell `V5.2-20261204-r1` & 5 sidebar groups verified.
  - TOEIC Exam 15 (`office_meeting.jpg`, `cargo_harbor.jpg` Q1–Q2; `0` images on Q3–Q6 Part 2), Exam 23 (`30` Part 2 Qs, `0` images), Exam 214 (`6/6` distinct photos) verified; Strict hid `scene_label`, Practice showed seek/speed/transcript/jump.
  - Music Studio (`Perfect`): clean `00:00` intro state, `Đặt A=00:17`, `.music-lyric-row` direct jump (`00:20`), `⏹ Dừng hẳn` + resume (`00:00 -> 00:20`), `44` Gap-fill inputs, and `💿 Đĩa Than (YT chặn nhúng)` clearly rendered on YT embed block `150/101`.
  - Typing Rush: direct `<canvas id="tr-canvas">` click + physical keyboard `'She felt p'` without touching `#tr-mobile-input` updated `#tr-score=105`, `4 WPM`, `x10` combo, green highlighting.
  - Screenshots archived in [v52_round1_toeic_music.png](file:///E:/Zopalish_ULTRA/docs/screenshots_v52/v52_round1_toeic_music.png) and [v52_round2_typing_music.png](file:///E:/Zopalish_ULTRA/docs/screenshots_v52/v52_round2_typing_music.png).
- **Honest Section 28 Remaining Items / Limitations:**
  - Read-only `ultra_exam_bank.sqlite` (`300083–300102`, `400041–400070`) retains `0` within-exam duplicates while intentionally cycling `41` photos across its `50` TOEIC sets (`115` total image refs).
  - External copyright YouTube embed blocks (e.g. Ed Sheeran `Perfect`, error `150`/`101`) use the local Liquid Vinyl audio stream cleanly; unblocked videos toggle normally.
  - Physical Android device microphone hardware remains **`UNVERIFIED`**; final **`OWNER ACCEPTED`** state awaits owner walkthrough.
