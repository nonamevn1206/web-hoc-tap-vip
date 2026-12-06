# ZOPALISH V24 — DESIGN LOCK, CLOUD LEARNING, PIXEL GAMES & PERFORMANCE RELEASE REPORT (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V24-20261206-ci1` (`build_id: "ZOPALISH-V24-20261206-ci-hardened"`)
- **OWNER_ACCEPTED:** `0` (Pending owner review; existing 3D mascot production assets untouched; lightweight 2D Zopa avatar fallback active across shell)
- **Service URL:** `https://zopalish.id.vn/`
- **Health Check (`200 OK`):** `status: "ok"`, `version: "17.0.0-master"`, `release_tag: "ZOPALISH-V24-20261206-ci1"`, `cloud_backend: "turso"`, `monetization_enabled: false`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **V24 Code Commits:**
  - `release/soft-aurora-zopa`: `7990fad697bfe3d587de28e96d8cfacac3b04e77` (V24 UI/Perf/AI/Games/Classroom) -> `ca25801dacffa09938f7824c74a33929636cf190` (CI/CD Recovery & Quality Gates)
  - `main`: `395d73d12b028fe37577ab3e81533d1bd1d88e19` -> `3455e3af5938b8d5e2998bb010ac57421f2f465f` (`prod-verified-3455e3a-47672377932`)
- **Verified Green GitHub Actions Runs:**
  - `Zopalish CI` (`release/soft-aurora-zopa`): Run `47671526491` — ALL 6 jobs `success`
  - `Zopalish CI` (`main`): Run `47672010622` — ALL 6 jobs `success`
  - `Post-Deploy Guard & Safe Rollback` (`main`): Run `47672377932` — `success`

## 1. Before vs After Performance (`docs/v24_reports/PERF_BEFORE_AFTER.json`)

| Metric | V19.2 Prod Baseline (`https://zopalish.id.vn/`) | V24 Live Prod (`https://zopalish.id.vn/`, `#219`) | Delta / Target |
|---|---:|---:|---|
| Initial JS gzip (`dist/index.html` preloads) | `304,031 B` (`296.91 KiB`) | `146,093 B` (`142.67 KiB`) | `-51.95%` (`<= 250 KB` PASS) |
| Initial CSS gzip | `26,037 B` | `24,426 B` | `-6.19%` PASS |
| Heavy chunks loaded on `#home` (`three`/`phaser`/`ocr`) | Bundled in entry | `[]` (`0` heavy chunks) | Lazy-loaded per route PASS |
| Desktop `1440x900` cold FCP / LCP | `3396 ms` / `5772 ms` | `2020 ms` / `2020 ms` (warm `340 ms`) | `-65.0%` cold LCP PASS |
| Mobile `390x844` cold LCP / CLS | `1412 ms` / `0.4635` | `1624 ms` / `0` | `CLS = 0`, `0px` overflow PASS |
| 20 warm hash transitions (`p50` / `p95`) | `37.95 ms` / `603.80 ms` | `24.80 ms` / `49.34 ms` | `-91.8%` p95 PASS |
| Warm `/api/v17/cefr/matrix` (`25` reqs `p50` / `p95`) | `1300.91 ms` / `1816.28 ms` | `210.64 ms` / `806.13 ms` | `-83.8%` p50 PASS |
| Warm `/api/music/tracks` (`25` reqs `p50`) | `230.94 ms` | `267.83 ms` | `25/25 OK` PASS |
| Warm `/api/exams/200387` (`25` reqs `p50`) | `448.83 ms` | `468.88 ms` | `25/25 OK` PASS |
| `POST /api/v24/visit-signal` | N/A | `202 Accepted` | Single-flight coalesced lease PASS |

## 2. Live Production Verification Summary (`#219`)

- **`VERIFIED_UI`:** 6-style design system locked (Busuu primary shell light/dark, Apple Editorial Home/Library rails, Brilliant lesson cards, Linear `#exams`/`#classroom`/`#admin`, Apple Music unified Media Studio, Readwise Reader serif `#stories`); `7` nav groups + hash redirects in `App.tsx`; `/assets/brand/zopa-official-avatar.png` (`200 OK`, `512x512`); collapsed Zopa chip (`0` CTA overlap); `0` `#exams` blur filter bars; `>= 44x44px` mobile touch targets (`0px` overflow across `1440`/`1024`/`768`/`390`/`360`); `0` `Turso/V23/V24` jargon leaks.
- **`VERIFIED_CONTENT`:** Visit-gated autonomous AI (`visit_ai_engine.py`, `test_v24_ai_storage.py`: `10/10 PASS`, `19/19` SSRF blocked, atomic publish/rollback); 3-tier Storage Care 2.0 (`test_storage_care_preservation.py`: `ok=True`, `PRAGMA integrity_check = ok` on all 3 SQLite DBs); HTTP Range `206` (`bytes 0-1023/3135302`) + immutable cache headers; `/api/media/animal-sounds/audit` (`184` total: `106` ready, `48` pending, `30` `no_known_vocalization`); Media Studio (`America the Beautiful` `click_to_audible = 268.6 ms`, `5` seeks `raw_err p50 = 0 ms / p95 = 7.2 ms`; `Shape of You` `5` seeks `raw_err p50 = 0 ms`).
- **`VERIFIED_GAMEPLAY` & Smart Classroom:** `89` live CC0 pixel-art assets `200 OK` (`339` total tracked in `ASSET_LICENSE_MANIFEST.json`, `Ansimuz GothicVania` & `Kenney Tiny Town / Tiny Dungeon`); **Lexicon: The Hollow** (`142.6 FPS` prod) & **Aether Village Chronicles** (`144.2 FPS` prod) cleanly playable; legacy crude mini-games archived behind Legacy Archive toggle without score deletion; Smart Classroom Teacher/Student E2E (`[QA-TEST-V24] Class` `ZOP-97A454`, `%PDF-1.4` upload, AI exam gen, `1.66/10 <= 10.0` submit, grading & answer publish, `ZQR1:` QR check-in + reload persistence, `401`/`403` RBAC).
- **Security Scan (`scripts/scan_repo_secrets_and_rights.py`):** `Working-tree secret matches: 0`, `Git-history secret matches: 0`, `Unexpected PII emails: 0`, `Forbidden tracked files: 0`.

## 3. Google Drive Sync (`15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL` Only)

- `IMPORT_EXPORT` (`12m3yyzrfAO6uv6v_5V_dzYdkKDCedUTm`):
  - `RELEASE_REPORT.md`: `1I20OoLbv3vzN66e1UtKCqF6DEhT-VLdp`
  - `CI_CD_RECOVERY_REPORT.md`: `1zRagOu-8rWl0ro-yc-aMh8ItyjR3-k9E`
  - `V24_TEST_REPORT.md`: `1-8hyN6jLI74e6icLvQbzFFECYE5-kAZw`
  - `PERF_BEFORE_AFTER.json`: `113il2lD3JzVkTuqoepoKIx5avwficV0z`
- `CONTENT_LICENSES` (`1VByhyZxZTyhyY8T38LFy7qCxEssHJLul`):
  - `ASSET_LICENSE_MANIFEST.json`: `1Wnh_3X8FvkW9R_s6VM07kMRZHOmoi-3I`
- `GAME_ASSETS` (`1BpVqBVaEHEF0GQaeUqrqw94zAdrHngUe`):
  - `ZOPALISH_V24_PIXEL_GAMES_CC0.zip`: `1dmXu9Urr1ZDMmOE_Fkk3IgAq-zsA6qrz`
- `IMAGES` (`1dKiDQNr8N9KD4qj9xQ31SlgJ6UbDYh9R`):
  - `prod_home_1440.png`: `1qfnUrjIrPLLV1hw5TkiM08wzWLeDKXLx`
  - `prod_music_studio.png`: `1OkGj-11V8Qa86ghOrOYEIS3z4kvaOqwp`
  - `prod_game_lexicon_hollow.png`: `1p6PbUtD2mXLExqc08yacuqvHx8ock78n`
  - `prod_game_aether_village.png`: `1rQIxgyxJDFwOk1YzgAac8kzMVNOv7SIF`
