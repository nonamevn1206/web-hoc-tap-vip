# Zopalish Master V4.2 — Production Readiness Report

**Date:** `2026-12-04` · **Workspace:** `E:\Zopalish_ULTRA` · **Backend Version:** `15.0.0-unified`

## 1. Read-Only Comparison vs Live Website (`https://zopalish.id.vn/`)
Inspected read-only over HTTPS before local unification:
- `GET /health` -> `200 OK` (`service="zopalish"`, `version="14.0.0"`, `cloud_backend="turso"`)
- `GET /api/vocab/stats` -> `261,470` vocabulary base records
- `GET /api/public/commercial-config` -> Google OAuth callback configured for `https://zopalish.id.vn/api/auth/google/callback`
- **Gaps fixed in Unified V4.2 (`E:\Zopalish_ULTRA`):**
  1. Original `Dockerfile` copied only `data/omni_english.db`, omitting the 5 overlay databases (`aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`). **Fixed:** `Dockerfile` now copies all 6 SQLite databases, `backend/`, and `web_portal/` (including `web_portal/assets/` and `web_portal/vendor/`).
  2. Original `.dockerignore` blocked `*.mp3` and `*.wav` globally, stripping verified exam speech assets during builds. **Fixed:** Global `*.mp3` / `*.wav` exclusions removed while retaining exclusions for `.env*`, `incoming_resources/`, `android_app/`, and `.cache/`.
  3. Added centralized DB/asset verification (`backend/db_registry.py`), `GET /health/ready`, and `scripts/verify_production_package.py`.

## 2. Configuration, Billing & Secrets Posture
- `MONETIZATION_ENABLED=false` enforced across `backend/server.py`, `render.yaml`, `Dockerfile`, and test suites.
- `render.yaml` health check updated to `/health/ready`.
- `.env.production.example` documents required runtime keys (`DATABASE_URL` / Turso, `GOOGLE_CLIENT_ID`, `GROQ_API_KEY`, `OMNI_USER_DB_PATH`) with **zero real secrets stored in repo**.
- `LICENSES_AND_DEPENDENCIES.md` documents verified open-source assets and licenses (`GPL-3.0 anhviet.txt`, `MIT`/`ISC` vendored UI libs, `CC0-1.0` & NASA Public Domain photos).
- **Live Hosting Untouched:** No deployment, DNS, Turso, Render, or billing change was executed against `https://zopalish.id.vn/`.

## 3. Data Preservation, Migrations & Rollback Verification
Verified end-to-end by `scripts/test_v42_production_staging.py`:
- **Consistent Backup & SHA-256 Restore:** `scripts/backup_and_rollback.py` uses SQLite online backup API (`sqlite3.Connection.backup()`) and verifies `PRAGMA integrity_check = ok` + SHA-256 checksum (`9dac15d97d6a92ca8c856b3db308e27561f306dca6c026bd6159c4ed269dabe6` verified in staging run).
- **Additive, Reversible Migrations:** `scripts/migrate_user_db.py` (`--apply`, `--rollback`, `--dry-run`) applies 4 indexed queries with `schema_migrations` tracking while never touching/truncating existing learner tables.
- **Restart Persistence Confirmed:** Seeded `guest_legacy_u1` (`xp=1420`, exam attempt, `ubiquitous` SRS card, progress) survived migration, live exam submit + SRS write under `guest_staging_u2`, uvicorn restart, index rollback, and SHA-256 restore.

## 4. Packaging & Verification Gate Results
- `scripts/verify_production_package.py`: **PASS** (`ready: true`, `vendor_offline_bundle: true`, `eligible_media_dirs: 12`, all 6 SQLite DBs `integrity = ok`).
- All 8 regression/E2E test suites (`test_v43_full_regression.py`, `test_v42_production_staging.py`, `backend/test_v09_p0.py`, `backend/test_v05_p0.py`, `scripts/test_ultra_p1_p2.py`, `scripts/test_ultra_p3_p4.py`, `scripts/test_ultra_v41_e2e.py`, plus `verify_production_package.py`): **PASS**.
