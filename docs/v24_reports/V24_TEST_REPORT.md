# ZOPALISH V24 — VERIFICATION & PERFORMANCE REPORT

- **Release Tag:** `ZOPALISH-V24-20261206`
- **Branch:** `release/soft-aurora-zopa`
- **OWNER_ACCEPTED:** `0` (production 3D mascot untouched; lightweight 2D avatar fallback `/assets/brand/zopa-official-avatar.png` active across shell)
- **Monetization Flag:** `MONETIZATION_ENABLED = false`

## 1. Performance Before vs After (`PERF_BEFORE_AFTER.json`)

| Metric | V19.2 Baseline (`https://zopalish.id.vn/`) | V24 Re-Gate Local (`http://127.0.0.1:8089/`) | Delta / Status |
|---|---:|---:|---|
| Initial JS gzip (`dist/index.html` entry + preloads) | `304,031 B` (`296.91 KiB`) | `146,093 B` (`142.67 KiB`) | `-51.95%` (`<= 250 KB` PASS) |
| Initial CSS gzip | `26,037 B` | `24,426 B` | `-6.19%` PASS |
| Heavy chunks loaded on `#home` (`three`, `phaser`, `ocr`) | Bundled into entry (`304 KB`) | `0` (`[]` on `#home`) | Lazy-loaded only on `#zopa`/`#games`/`#admin` PASS |
| Desktop `1440x900` cold FCP / LCP | `3396 ms` / `5772 ms` | `1076 ms` / `1520 ms` | Faster first render & image priority |
| Mobile `390x844` cold LCP / CLS | `1412 ms` / `0.4635` | `556 ms` / `0.0312` | `-93.3%` CLS PASS |
| 20 warm hash transitions (`p50` / `p95`) | `37.95 ms` / `603.80 ms` | `44.20 ms` / `210.65 ms` | `-65.1%` p95 PASS |
| `/api/v17/cefr/matrix` (`25` reqs `p50` / `p95`) | `1300.91 ms` / `1816.28 ms` (prod Turso) | `2.52 ms` / `3.24 ms` (local 120s cache) | Cached read path (`p95` impact during `visit-signal`: `-21.6%`) |
| `POST /api/v24/visit-signal` | N/A | `202 Accepted` in `4.09 ms` | Coalesced singleton lease (`coalesced_visits: 4`) |

*(Note: local `:8089` timings reflect zero WAN RTT; live production timings will be appended in Step 4 after Render deploy.)*

## 2. Module Verification Matrix (Local Acceptance Gate + Re-Gate `#216`)

### `VERIFIED_UI`
- **6-Style Design System Lock:** Busuu shell (`#f5f7fa` / `#fff` / `#1761e6` light, `#101b2d` / `#17263b` / `#477ef2` dark), Apple Editorial Home/Library rails, Brilliant interactive cards, Linear tables (`#exams`, `#classroom`, `#admin`), Apple Music Media Studio (`#music`, `#video`, `#podcasts`), Readwise Reader serif typography & font-size controls (`#stories`).
- **7 Navigation Groups & Legacy Route Map (`App.tsx`):**
  - `Trang chủ` (`#home`, alias `#dashboard`)
  - `Học tập` (`#roadmap`, `#vocab_grammar` <- `#vocab`/`#grammar`/`#study-guides`, `#pronunciation` <- `#ipa`, `#writing` <- `#writing-academy`/`#transformations`/`#error_journal`/`#esp`/`#knowledge`, `#k12`, `#preschool`)
  - `Thư viện` (`#stories`, `#music`, `#video` <- `#dictation`/`#shadowing`/`#youtube`, `#podcasts`)
  - `Luyện thi` (`#ielts` <- `#exams`, `#toeic`, `#aptis`, `#cambridge`)
  - `Lớp học` (`#classroom` <- `#smart-classroom`/`#lms`)
  - `Trò chơi` (`#games` <- `#games_rpg`/`#games_typing`/`#games_puzzle`/`#games_life`/`#gaming`, `#arena` <- `#battle`)
  - `Zopa AI` (`#ai_tutor` <- `#ai-tutor`/`#ai-clinic`/`#zopa-ai`, `#companion` <- `#zopa`)
- **Responsive & Zero-Defects Re-Gate (`#216`):**
  - Checked `1440`, `1024`, `768`, `390`, `360` + dark mode (`#home`, `#classroom`): `0px` horizontal overflow, `0` console/page/5xx errors, `0` `Turso/V23/V24` strings leaked in learner UI.
  - Fixed `#210` findings (`#213` + `#214`): `/assets/brand/zopa-official-avatar.png` loads `200 OK` (`512x512`, `naturalWidth=512`), `ZopaCompanion` starts collapsed (`92x44px` pill, `cta_overlaps: []` on `#exams` & `#home`), `#exams` has `0` `backdrop-filter: blur` filter bars, mobile `390px`/`360px` interactive topbar/nav targets all `>= 44x44px` (`small_touch_targets: []`).

### `VERIFIED_CONTENT`
- **Autonomous Visit-Gated AI & Storage Care 2.0 (`scripts/test_v24_ai_storage.py` -> `10/10 PASS`):**
  - Coalesced single-flight visit leases, RSS (`65%/80%`) and latency pressure guards, SSRF protection (`19/19` private/loopback/metadata/scheme targets blocked), prompt-injection sanitization, atomic publish/rollback with matrix cache invalidation, `paused_checkpoint` immediate resume ordering.
  - **Storage Care 2.0 (`test_storage_care_preservation.py` -> `ok=True`):** 3 tiers (`PROTECTED`, `REGENERABLE`, `QUARANTINE`), SQLite `PRAGMA integrity_check = ok` on `omni_english.db`, `aptis_practice.sqlite`, and `ultra_exam_bank.sqlite`.
  - **Animal Sounds Audit:** `184` total (`106` ready, `48` pending, `30` `no_known_vocalization`, `34` quarantined raw assets safely isolated).
  - **HTTP Range (`206`), ETag (`304`), Out-of-Range (`416`) & SQLite Index Plans:** verified cleanly via automated tests and `EXPLAIN QUERY PLAN`.
- **Media Studio (`#music`):**
  - `America the Beautiful (Choral Vocal)` (`vinyl`, `VERIFIED_SYNCED`): `click_to_audible = 114.6 ms`, `6` seeks `raw_err p50 = 0 ms / p95 = 0 ms`, `seek_to_audible p50 = 8.4 ms / p95 = 16.42 ms`.
  - `Shape of You` (`PARTIAL`, `vinyl`): `click_to_audible = 237.1 ms`, valid cues highlighted, Auto-Stop default OFF, zero fake FFT on YouTube.

### `VERIFIED_GAMEPLAY` & **Smart Classroom**
- **Real CC0 Pixel-Art Phaser 3 Games (`#games` & `frontend_next/public/assets/pixel_games/ASSET_LICENSE_MANIFEST.json`):**
  - `339` CC0 1.0 assets bundled (`Ansimuz GothicVania Cemetery/Woods/Corridors/Town` + `Kenney Tiny Town / Tiny Dungeon`), `91` runtime asset requests observed at `200 OK` (`asset_failures: []`, `http_404s: []`).
  - **Lexicon: The Hollow:** GothicVania CC0 parallax, combat/dash/enemies/chest/save+reload checkpoint verified at **`142.0 FPS`** (desktop) / **`144.2 FPS`** (mobile `390x844`).
  - **Aether Village Chronicles:** CC0 pixel town, NPCs (Elder Aldric, Baker Clara, Merchant Finn, Capt. Thorne), 3-quest dialogue journal, save+reload verified at **`144.6 FPS`** (desktop).
  - Legacy crude mini-games moved cleanly behind collapsed Legacy Archive toggle without deleting user scores (`test_v24_classroom_game.py` -> `ALL_PASS`).
- **Smart Classroom Real Playwright E2E + RBAC:**
  - Teacher creates class (`ZOP-063F8D`), Student joins, Teacher uploads real `%PDF-1.4` via `<input type="file">`, generates AI exam (`deterministic_fallback` badge shown honestly with source citation), Student starts/autosaves/submits (`objective_score = 3.33/10`, `answers_hidden_before_publish = true`), Teacher grades & publishes answers, QR check-in (`ZQR1:`) + oral draw, reload persistence, and `401` Guest / `403` cross-class isolation.

### `VERIFIED_PRODUCTION` (`https://zopalish.id.vn/`, `#219`)
- **Health & Tag:** `GET https://zopalish.id.vn/health` -> `200 OK`, `release_tag: "ZOPALISH-V24-20261206"`, `cloud_backend: "turso"`, `monetization_enabled: false`.
- **Assets, Range & Visit-Gated Cloud AI:**
  - `/assets/brand/zopa-official-avatar.png` (`200`, `513,560 B`), `/assets/brand/favicon.ico` (`200`), `/assets/pixel_games/ASSET_LICENSE_MANIFEST.json` (`200`), `89` CC0 pixel-art assets loaded `200 OK` (`asset_failures: []`, `0` 404s, `0` console/5xx errors).
  - HTTP Range `206 Partial Content` on `/assets/music_vocals/schumann_heink_danny_boy_1917.ogg` (`bytes 0-1023/3135302`, `Accept-Ranges: bytes`, `Cache-Control: public, max-age=31536000, immutable`).
  - `POST /api/v24/visit-signal` -> `202 Accepted` (`acquired_singleton_lease`, `lease_c4dbdc8c1c1e`).
  - `GET /api/media/animal-sounds/audit` -> `200 OK` (`184` species: `106` ready, `48` pending, `30` `no_known_vocalization`).
- **Live Render Production Performance Before vs After (`PERF_BEFORE_AFTER.json` -> `after_live_production`):**
  - Desktop `1440x900` cold: `LCP = 2020 ms` (vs `5772 ms` baseline, `-65.0%`), `FCP = 2020 ms` (vs `3396 ms`, `-40.5%`), `CLS = 0.0008`, `DCL = 1590.4 ms`, `js_transfer = 158,404 B`, `heavy_chunks_loaded_on_home: []`; warm reload: `LCP = 340 ms`, `FCP = 340 ms`.
  - Mobile `390x844` cold: `LCP = 1624 ms`, `FCP = 1624 ms`, `CLS = 0` (vs `0.4635` baseline), `0px` overflow, `small_touch_targets: []` (all `>= 44px`).
  - 20 warm hash transitions: `p50 = 24.8 ms`, `p95 = 49.34 ms` (vs `603.8 ms`, `-91.8%`).
  - 25-req warm keep-alive APIs: `/api/v17/cefr/matrix` `p50 = 210.64 ms` (vs `1300.91 ms` baseline, `-83.8%`, `p95 = 806.13 ms`), `/api/music/tracks` `p50 = 267.83 ms`, `/api/exams/200387` `p50 = 468.88 ms`.
- **Live Gameplay, Media & Classroom E2E:**
  - **Lexicon: The Hollow** (`142.6 FPS` desktop) & **Aether Village Chronicles** (`144.2 FPS` desktop) rendered live CC0 textures with `0` asset failures.
  - **Media Studio (`#music`):** `America the Beautiful` `click_to_audible = 268.6 ms`, `5` seeks `raw_err p50 = 0 ms / p95 = 7.2 ms`; `Shape of You` seek-sync verified (`5` seeks `raw_err p50 = 0 ms / p95 = 0 ms`).
  - **Smart Classroom (`#classroom`):** Live Teacher/Student E2E on test class `[QA-TEST-V24] Class` (`ZOP-97A454`, id=`11`) verified PDF upload, AI exam gen, `1.66/10 <= 10.0` submit, grading & answer publish, `ZQR1:` QR check-in + reload persistence (`qr_and_persist: ok=true`), `401` guest & `403` cross-class RBAC.

