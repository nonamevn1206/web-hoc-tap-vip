# ZOPALISH — CRITICAL CI/CD ROOT-CAUSE RECOVERY REPORT

- **Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Production URL:** `https://zopalish.id.vn/`
- **Release Tag Verified Live:** `ZOPALISH-V24-20261206-ci1` (`build_id: "ZOPALISH-V24-20261206-ci-hardened"`, `cloud_backend: "turso"`, `monetization_enabled: false`)
- **Verified Production Git Tag:** `prod-verified-3455e3a-47672377932`
- **OWNER_ACCEPTED:** `0`

---

## 1. Historical Audit & Root Causes (`Runs #1–#20`)

### 1.1 Runs `#1`–`#18` (V16–V24 Prior History)
All `18/18` historical runs of `Zopalish CI` failed identically inside the `backend-checks` job at Step 3 (`actions/setup-python@v5`), while `frontend-build` passed `18/18`:
- **Root Cause 1 (Broken Requirements Path):** `.github/workflows/ci.yml` referenced `backend/requirements.txt` (`cache-dependency-path` and `pip install -r backend/requirements.txt`), whereas `requirements.txt` lives at repository root. Every backend & security test was aborted before dependencies installed.
- **Root Cause 2 (`.gitignore` `*secret*` Shadowing Security Scanner):** `.gitignore` line 6 (`*secret*`) silently ignored `scripts/scan_repo_secrets_and_rights.py` (`TRACKED=False`). Locally it existed on disk; on a clean Ubuntu runner checkout in Run `#19` (`47670095015`), Step 8 (`python scripts/scan_repo_secrets_and_rights.py`) exited with code `2` (`ENOENT`). Fixed by adding `!scripts/scan_repo_secrets_and_rights.py` to `.gitignore` while verifying `client_secret.json` remains ignored.
- **Root Cause 3 (Ubuntu Runner vs Windows vs Render Dockerfile Parity Gaps):**
  1. `data/vocab_vi_overlay.sqlite.gz` is compressed in Git (`data/vocab_vi_overlay.sqlite` is uncompressed only by `Dockerfile` `RUN gunzip -f`, causing `/health/ready` and `ocr_vocab_analyzer` to miss the required overlay DB on clean CI checkouts unless `gunzip -kf data/vocab_vi_overlay.sqlite.gz` runs).
  2. `requirements.txt` lacked `pypdf>=5.0.0` (used by `backend/smart_classroom_v17.py`).
  3. `actions/checkout@v4` defaulted to `fetch-depth: 1`, preventing `scan_repo_secrets_and_rights.py` (`git log -n 20 -p`) from inspecting commit history.
  4. `ci.yml` `paths:` filter skipped `requirements.txt`, `Dockerfile`, `render.yaml`, `data/**`, and `android_app/**`, and lacked SQLite integrity checks, frontend JS bundle budget enforcement (`<= 250 KiB`), real Playwright Chromium E2E, Render Docker parity builds, Android debug APK verification, unified quality gating, and post-deploy verification/rollback.
  5. Run `#20` (`47670691377`) passed `Backend`, `Frontend`, `Android`, and `Docker Parity`, while `Real Chromium E2E Gate` caught a strict-mode locator conflict in `scripts/ci_e2e_chromium.py` (`get_by_role("button", name="CHƠI NGAY")` matched 10 game cards); scoped to `locator("main").get_by_role("button", name="CHƠI NGAY").first`.

### 1.2 V24 Code & Telemetry Consistency Fixes Included
- `backend/server.py`: synced `BUILD_ID` (`ZOPALISH-V24-20261206-ci-hardened`) and bumped `RELEASE_TAG` (`ZOPALISH-V24-20261206-ci1`).
- `backend/real_media_routes.py`: added `@router.get("/api/v24/animal-sounds/audit")` alias alongside `/api/media/animal-sounds/audit` (fixes `404` seen on `/api/v24/animal-sounds/audit`).

---

## 2. Hardened CI/CD, Quality Gates & Safe Rollback Architecture

ZERO `continue-on-error` flags and ZERO deleted/skipped tests across all workflows:

1. **`.github/workflows/ci.yml` (`Zopalish CI`):**
   - `backend-security-and-db`: `fetch-depth: 20`, root `requirements.txt` (`pypdf>=5.0.0` included), `gunzip -kf data/vocab_vi_overlay.sqlite.gz`, `compileall -q -f backend`, `PRAGMA integrity_check` across all 6 SQLite DBs (`omni_english.db`, `aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`), `scan_repo_secrets_and_rights.py`, and all 8 backend/AI/Storage/Classroom/Game verification suites (`test_v16_music_sync.py`, `eval_ai_tutor_v16.py`, `test_v17_cefr_and_ai_v3.py`, `test_v17_smart_classroom.py`, `test_v24_ai_storage.py`, `test_v24_classroom_game.py`, `test_storage_care_preservation.py`, `test_unified_master_e2e.py`).
   - `frontend-build-and-budget`: `npm ci --no-audit --no-fund`, `npx tsc --noEmit`, `npm run build`, `scripts/check_frontend_budget.py` (`146,093 B` initial JS gzip <= `256,000 B` / `250 KiB`, zero `three`/`phaser`/`ocr` initial preloads, verified brand/CC0 assets), uploads `frontend-dist` artifact.
   - `e2e-chromium-gate`: starts `uvicorn backend.server:app`, verifies `/health/ready`, runs headless Chromium Playwright `scripts/ci_e2e_chromium.py` (assets, Range `206`, `visit-signal`, Classroom `401` RBAC, `#home` desktop/mobile layout + `>=44px` header buttons, `#exams` zero blur, `#games` *Lexicon: The Hollow* & *Aether Village Chronicles* Phaser canvas mount + `0` 404s).
   - `docker-parity-check`: builds Render `Dockerfile`, boots container, verifies `/health`, `/health/ready` (`ready: true`), Zopa avatar `200`, and `ASSET_LICENSE_MANIFEST.json` `200`.
   - `android-build-check`: verifies `DEFAULT_SERVER_URL = "https://zopalish.id.vn/"` in `android_app/app/build.gradle.kts` and compiles `gradle -p android_app assembleDebug --no-daemon` (Java 17 + Gradle 8.13).
   - `release-quality-gate`: aggregates all 5 upstream jobs (`if: always()`) and fails non-zero if any gate is not `success`.
2. **`.github/workflows/post-deploy-guard.yml` & `scripts/release_guard_and_rollback.py`:**
   - Runs automatically after `Zopalish CI` completes on `main`: blocks if CI failed, runs `verify-prod` against `https://zopalish.id.vn` (`/health`, `/health/ready`, `cloud_backend == "turso"`, `monetization_enabled == False`, brand/pixel assets, Range `206`, CEFR matrix, classroom `401` RBAC, `visit-signal` `202`), and pushes a non-destructive `prod-verified-*` tag.
   - Provides manual `workflow_dispatch` `rollback-revert` (`git revert --no-edit` cleanly preserving Git history and Turso/user data, zero `--force`).

---

## 3. Verified Green GitHub Actions & Multi-Platform Status

| Target / Workflow | Commit SHA / Version | Result | Link / ID |
|---|---|---|---|
| `Zopalish CI` (`release/soft-aurora-zopa`) | `ca25801dacffa09938f7824c74a33929636cf190` | **ALL 6 JOBS `success` (GREEN)** | Run [`47671526491`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47671526491) |
| `Zopalish CI` (`main`) | `3455e3af5938b8d5e2998bb010ac57421f2f465f` | **ALL 6 JOBS `success` (GREEN)** | Run [`47672010622`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47672010622) |
| `Post-Deploy Guard & Safe Rollback` (`main`) | `3455e3af5938b8d5e2998bb010ac57421f2f465f` | **GREEN (`completed` / tagged `prod-verified-3455e3a-47672377932`)** | Run [`47672377932`](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/runs/47672377932) |
| Render Production & Turso (`https://zopalish.id.vn`) | `ZOPALISH-V24-20261206-ci1` | **PASS** (`/health` + `/health/ready` `ready: true`, `cloud_backend: turso`, `layers_verified: 6`) | `verify-prod` `ok: true` |
| Android Wrapper (`android_app`) | `versionName: 2.1.0`, `DEFAULT_SERVER_URL: https://zopalish.id.vn/` | **PASS** (`assembleDebug` verified green on CI Run `47671526491` & `47672010622`) | Job `146153273799` |
| Google Drive Root (`15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL`) | `AGY_ACCOUNT=dobietday12062007@gmail.com` | **PASS** (V24 reports, CC0 zip/manifest, screenshots, and CI/CD report synced) | `IMPORT_EXPORT` (`12m3yyzrfAO6uv6v_5V_dzYdkKDCedUTm`) |
