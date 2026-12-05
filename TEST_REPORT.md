# ZOPALISH MASTER V17 — TEST REPORT (`17.0.0-master`)

- **Date:** 2026-12-05
- **OWNER_ACCEPTED:** `0`
- **Build ID:** `LIQUID-GLASS-RELEASE-20261205-r1`
- **Release Tag:** `ZOPALISH-MASTER-V17-20261205`

## 1. Frontend Build & TypeScript Verification
- `Set-Location E:\Zopalish_ULTRA\frontend_next; npm run build` (`tsc -b && vite build`): **PASS** (`NPM_BUILD_EXIT=0`, `✓ built in 7.06s`, `2021 modules transformed`).

## 2. Automated Python Regression & Security Suites (9/9 Passed, `TOTAL_FAILED=0`)
Executed sequentially with `E:\OmniEnglish_AI\.venv\Scripts\python.exe`:

| Suite | Exit Code | Key Measured Output |
|---|---:|---|
| `scripts/test_v17_smart_classroom.py` | `0` | `ok: true`, `classroom_a: 1`, `assessment_id: 1`, 2-classroom isolation & anti-replay verified, `objective_score: 7.5` |
| `scripts/test_v17_cefr_and_ai_v3.py` | `0` | `ok: true`, `cefr_bands: 7`, IELTS `333` / TOEIC `344` / APTIS `461` / CAMBRIDGE `132`, `tools_used: ["hybrid_rag_fts5", "tool_find_exam_set"]` |
| `scripts/test_v16_music_sync.py` | `0` | `ok: true`, `total_tracks: 86`, `verified_synced_count: 5`, `partial_count: 81`, `voyage_lines: 27`, `voyage_coverage: 0.984` |
| `scripts/eval_ai_tutor_v16.py` | `0` | `grounded_citation_pass: 3/3`, `prompt_injection_blocked: 3/3`, `ungrounded_refusal: true`, `pii_redaction: true`, `two_user_isolation: true`, `p50: 68.3ms`, `p95: 134.9ms` |
| `scripts/test_arcade_cloud_integration.py` | `0` | `ok: true`, `svg_verified: 3`, `arcade_modes_verified: 4`, `xp_after_4_modes: 244` |
| `scripts/test_auth_routing_ocr_delta.py` | `0` | `ok: true`, `ocr_matched_count: 5`, `zero_secrets: true` |
| `scripts/test_storage_care_preservation.py` | `0` | `ok=True preservation_ok=True rbac_ok=True contracts_ok=True` |
| `scripts/test_unified_master_e2e.py` | `0` | `UNIFIED_MASTER_E2E_ALL_PASSED` (8/8 RBAC gates, 17 offline packs, 4 ingestion formats) |
| `scripts/scan_repo_secrets_and_rights.py` | `0` | `2154` tracked files, `0` working-tree/git-history secret matches, `0` unexpected PII emails, `0` forbidden files |

## 3. Live Production HTTPS API & Chromium Browser QA (`https://zopalish.id.vn/`)
- `GET /health`: `200 OK` (`version: "17.0.0-master"`, `cloud_backend: "turso"`, `monetization_enabled: false`)
- `scripts/verify_live_prod_delta.py`: **PASS** (`ok: true`, `arcade_live_api_ok: true`, `routing_ok: true`, `auth_turso_isolation_ok: true`, `ocr_ok: true`)
- Live API spot checks: `/api/v17/cefr/matrix` (`7` bands `PRE-A1..C2`), `/api/music/tracks` (`86`), `/api/ai/tutor` (`4` citations + `hybrid_rag_fts5`), `/api/v17/classrooms` anon (`401`).
- Playwright Chromium verification on `https://zopalish.id.vn/`:
  - **Console / Page errors:** `0`; **HTTP 404/500 failures:** `0`.
  - **Responsive overflow (`scrollWidth <= innerWidth`):** `0px` overflow at `1280x800`, `1920x1080`, `768x1024`, `390x844`, `360x800`.
  - **8-Group Sidebar & Routes:** Exact 8 top-level groups, 6 collapsible groups collapsed by default (`aria-expanded="false"`), inline search (`IELTS`, `Classroom`), legacy hashes `#arena`, `#music`, `#companion`, `#classroom`, `#roadmap` verified.
  - **Dolphin 3D Studio:** Demo controls hidden outside `#companion` (`0` on other routes, `1` on `#companion`); all 6 poses and 5 accessories toggled on screen.
  - **Music V2 & Preschool:** 20 seek jumps tested on *Aurora Ocean Voyage*; Next/Prev/Shuffle/Repeat controls verified on `#music` and `#preschool`.
  - **Smart Classroom LMS:** Created `Lop V17 QA`, uploaded `.txt`, generated 4 grounded questions (`Export PDF/DOCX/Mix`), minted 120s HMAC-SHA256 `160x160` QR SVG, verified empty-roster oral draw returns clean `409` prompt without `500`.
  - **CEFR Matrix & Zopa AI V3:** 7 bands (`PRE-A1..C2`), 11 dimensions, 4 certification banks, and Groq + `hybrid_rag_fts5` + 4 citations verified in UI.

## 4. Android Debug APK Build
- `gradle assembleDebug --no-daemon`: **PASS** (`BUILD SUCCESSFUL in 19s`)
- `android_app/Zopalish-Android.apk`: `7,037,244` bytes, SHA-256 `972719F77D3600F8479AC1459197B3545E7881494C921B0FD9536A8F2B3A0992`
