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

### `VERIFIED_PRODUCTION`
- Pending live Render deployment verification on `https://zopalish.id.vn/` (Step 4).
