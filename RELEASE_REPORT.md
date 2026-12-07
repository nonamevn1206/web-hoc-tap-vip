# ZOPALISH V24.2 — CRITICAL RECOVERY, TURBO PERFORMANCE & MASCOT/EXAM/PIXEL RELEASE REPORT (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V24.2-20261206` (`build_id: "ZOPALISH-V24.2-20261206-turbo"`)
- **OWNER_ACCEPTED:** `0` (Pending owner review; legacy Dolphin removed across repo/dist/live (`404`), replaced by CC0 1.0 `RobotExpressive.glb` / `Fox.glb` pending owner acceptance)
- **Service URL:** `https://zopalish.id.vn/`
- **Health Check (`200 OK`):** `status: "ok"`, `version: "17.0.0-master"`, `release_tag: "ZOPALISH-V24.2-20261206"`, `build_id: "ZOPALISH-V24.2-20261206-turbo"`, `cloud_backend: "turso"`, `monetization_enabled: false`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **V24.2 Code Commits:**
  - `release/soft-aurora-zopa`: `4afef770c7fe0fa798da692fe4bf74beb7bfafb0` (V24.2 Turbo Performance, 64MB Streaming OCR, CC0 Mascot, Cohesive Pixel RPG/Roguelite, IELTS/Exam Bank Repair)
  - `main`: `7a450b197abbb160b0bf044cec2a1711ba507957` (`prod-verified-7a450b1-47720816811`)
  - *(Prior V24 CI Recovery baseline: `ca25801dacffa09938f7824c74a33929636cf190` / `3455e3af5938b8d5e2998bb010ac57421f2f465f`)*
- **Verified Green GitHub Actions Runs:**
  - `Zopalish CI` (`release/soft-aurora-zopa`): Run `47719385075` — ALL 6 jobs `success`
  - `Zopalish CI` (`main`): Run `47720502536` — ALL 6 jobs `success`
  - `Post-Deploy Guard & Safe Rollback` (`main`): Run `47720816811` — `success`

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
- **Security Scan & CI Gates:** `scan_repo_secrets_and_rights.py` (`Working-tree secret matches: 0`, `Git-history secret matches: 0`, `Unexpected PII emails: 0`, `Forbidden tracked files: 0`); `check_frontend_budget.py` + all 10 backend/OCR/game/E2E suites green locally & on CI; Cloud Storage Care 6/6 DB `PRAGMA integrity_check = ok`, `layers_verified = 6`, `cloud_backend = turso`.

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
