# Zopalish — System & Cloud Deployment Report

- **Audited Date (UTC):** `2026-12-05T08:23:00Z`
- **Repository Root:** `E:\Zopalish_ULTRA`
- **Deployment Mode:** Live Cloud Production Released on `https://zopalish.id.vn/` (GitHub Pushed + Render Docker `15.2.0-arcade` + Turso Production Connected; Google Drive Render server-side sync awaiting Render env vars)
- **Primary Backend API:** [`backend/admin_console_routes.py`](file:///E:/Zopalish_ULTRA/backend/admin_console_routes.py), [`backend/sync_queue_routes.py`](file:///E:/Zopalish_ULTRA/backend/sync_queue_routes.py), [`backend/knowledge_engine.py`](file:///E:/Zopalish_ULTRA/backend/knowledge_engine.py), [`backend/exam_blueprint_engine.py`](file:///E:/Zopalish_ULTRA/backend/exam_blueprint_engine.py), [`backend/offline_pack_engine.py`](file:///E:/Zopalish_ULTRA/backend/offline_pack_engine.py)
- **Cloud Storage Layer:** [`backend/storage_provider.py`](file:///E:/Zopalish_ULTRA/backend/storage_provider.py)
- **Admin Control Plane UI:** [`frontend_next/src/pages/AdminConsolePage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/AdminConsolePage.tsx) (`Zopalish Control Plane` + `Kho Tri Thức AI (Knowledge Engine)`)

---

## 1. Identity Separation & Pre-Approval Cloud Governance

| Role / Account Purpose | Designated Identity | Enforcement & Safety State |
|---|---|---|
| **Primary Owner Admin RBAC** | `env: ZOPALISH_ADMIN_EMAIL` (`PRIMARY_OWNER_ADMIN_EMAIL`) | Metadata only; **email-only auth is strictly forbidden**. Admin access requires DB `role = 'admin'` + verified JWT/session + `bcrypt` password verification via `require_admin_strict`. Zero passwords or personal emails stored/exposed in tracked code/docs/client bundles. |
| **Selected Google Drive Owner** | `env: ZOPALISH_GDRIVE_OWNER_EMAIL` (`ZOPALISH_DRIVE_OWNER_EMAIL`) | Explicitly separated from the Admin RBAC account. `ZOPALISH_GDRIVE_AUTHORIZED=false` remains locked until explicit owner OAuth sign-off. |

---

## 2. GitHub Repository & Push Lock Status

Observed directly from `git` in `E:\Zopalish_ULTRA`:

| Property | Observed Value |
|---|---|
| **Fetch Remote (`origin`)** | `https://github.com/nonamevn1206/web-hoc-tap-vip.git` |
| **Push Remote (`origin`)** | `https://github.com/nonamevn1206/web-hoc-tap-vip.git` (restored & pushed) |
| **Current Branch** | `release/soft-aurora-zopa` |
| **Release Branch SHA** | `85c8ffefb221226a916e31df1bbcbffc14d1e045` — `Release: Zopalish Arcade Cloud Integration (4 React modes, Drive SVGs, Turso XP/SRS sync & fast storage scan)` |
| **Production `main` Merge SHA** | `dfb8e2390ed3381a5e8e673d524f5e8c6db7f90f` (`f55402e..dfb8e23`, no `--force`; rollback commits `5211493` / `9aad768` / `f55402e` preserved) |
| **Staged & Pushed Size** | `2,024` files (`417.99 MB`, largest file `95.81 MB` `data/omni_english.db`; `data/vocab_vi_overlay.sqlite.gz` = `33.13 MB`; `0` files `>= 98 MB`, `0` secrets/PII across `347` scanned files) |

> [!NOTE]
> Inside Docker containers built with `.dockerignore` (which excludes `.git/`), `GET /api/admin/deployment-center` gracefully reports `github.available: false` (`Not Available (No .git metadata in runtime)`) instead of raising an error or fabricating git hashes.

---

## 3. Render & Docker Configuration (`render.yaml`, `Dockerfile`, `.dockerignore`)

Observed from [`render.yaml`](file:///E:/Zopalish_ULTRA/render.yaml), [`Dockerfile`](file:///E:/Zopalish_ULTRA/Dockerfile), and [`.dockerignore`](file:///E:/Zopalish_ULTRA/.dockerignore):

| Setting | Value |
|---|---|
| **Service Name** | `web-hoc-tap-vip` |
| **Runtime / Plan / Region** | `docker` / `free` / `singapore` |
| **Health Check Path** | `/health/ready` |
| **Container Port** | `8080` (`uvicorn backend.server:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'`) |
| **Base Image & OS Packages** | `python:3.12-slim` + `ffmpeg`, `tesseract-ocr`, `tesseract-ocr-eng`, `tesseract-ocr-vie`, `ca-certificates`, `curl` |
| **`MONETIZATION_ENABLED`** | `"false"` (enforced in both `render.yaml` and `Dockerfile`) |
| **`ZOPALISH_GDRIVE_AUTHORIZED`** | `"false"` (enforced in both `render.yaml` and `Dockerfile`) |
| **`ZOPALISH_STORAGE_PROVIDER`** | `local` (in both `render.yaml` and `Dockerfile`) |
| **`HOST_PLATFORM`** | `render` (in `render.yaml` and `Dockerfile`; `local` in workstation runtime) |
| **Secret Env Placeholders (`sync: false` / `generateValue: true`)** | `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`, `DATABASE_URL`, `JWT_SECRET` (`generateValue: true`), `GOOGLE_CLIENT_ID`, `GROQ_API_KEY` |
| **Live Render Deploy State** | **`LIVE ON https://zopalish.id.vn/`** — `/health` returns `200 OK` (`version: "15.2.0-arcade"`, `build_id: "LIQUID-GLASS-RELEASE-20261205-r1"`, `release_tag: "UNIFIED-ROOT-AUTH-OCR-ARCADE-20261205"`, `cloud_backend: "turso"`, `monetization_enabled: false`); `/health/ready` returns `200 OK` (`ready: true`); `/assets/arcade/{shield,star,gem}.svg` `200`; all 4 `arcade_*` modes live; verified with local `:8088`/`:8089`/`:8090` stopped |

---

## 4. CloudUserDB / Turso, Real Media Catalog & Live SQLite Telemetry

- **Database Adapter (`backend/cloud_user_db.py`):** Priority fallback:
  1. Turso HTTP v2 Pipeline (`TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN`)
  2. Postgres via `asyncpg` (`DATABASE_URL`)
  3. Local SQLite fallback (`:memory:` on Windows dev or `OMNI_USER_DB_PATH` when set, `/tmp/hot_users.db` on Linux).
- **Live Production Turso Runtime (`https://zopalish.id.vn/`):** **Connected & Verified (`cloud_backend: "turso"`, `ready_layers: 6`)** — verified registration (`u_372a7519ed4641dd`, `u_e2b40725cc1d499b`), login, Zopa XP persistence (`25` vs `0`), `/api/sync/batch` idempotency (`duplicate_ignored_count: 1`), `0` cross-user leakage, `/api/offline/packs` (`17`), `/api/offline/assemble-exam` (`5` Qs), `/api/exams` (`481`), Admin RBAC (`401` anon / `403` student / `200` admin), and live Chromium QA (`44197668`) on `https://zopalish.id.vn/next/` (`0` console errors, `0` 404s, `0px` mobile `390x844` overflow).
- **Local Workstation Fallback Note:** When testing locally without Turso secrets, `cloud_user_db.py` falls back cleanly to SQLite.
- **Real Media & Wildlife Audio Router (`backend/server.py` + `backend/real_media_routes.py`):**
  - `backend/server.py` mounts `real_media_routes.router` defensively (`try/except ImportError`).
  - `GET /api/media/real-library` (`364` library items) and `GET /api/media/coverage-summary` (`58` quarantined IDs) verified **`0` leaked quarantined audio** (`audibly_reviewed_count: 0`).
- **Offline Packs & Unified Master E2E (`scripts/test_unified_master_e2e.py`):**
  - `GET /api/offline/packs` returned `17` packs with SHA-256 verification (`pack_01_preschool_phonics` SHA-256 matched; `youtube_embeds_online_only: true`).
  - `POST /api/offline/assemble-exam` returned `offline_assembled: true`, `is_official_exam: false`, `assembled_questions: 5`, and valid 64-char `sha256`.
  - Rebuilt Android APK (`android_app/Zopalish-Android.apk` targeting `https://zopalish.id.vn/`): `7,037,244` bytes, SHA-256 `972719f77d3600f8479ac1459197b3545e7881494c921b0fd9536a8f2b3a0992` (physical device test `NOT RUN`).
- **Exam Bank Integrity (`docs/EXAM_BANK_INTEGRITY_REPORT.md`):** `1,378` raw rows across 3 SQLite DBs -> `499` active verified (`481` visible via `/api/exams`), `879` quarantined.

---

## 5. Google Drive `ZOPALISH_CLOUD` 32-Folder Blueprint & 35 Inbox Categories

Verified via `backend.storage_provider.get_cloud_blueprint()` and `GoogleDriveStorageProvider`:
- **Selected Storage Owner Account:** Configured via `env: ZOPALISH_GDRIVE_OWNER_EMAIL` (`ZOPALISH_DRIVE_OWNER_EMAIL`, masked/metadata only — zero raw PII emails, OAuth tokens, or secrets stored in repo).
- **Workstation Google Drive `ZOPALISH_CLOUD` Execution ([GDRIVE_SYNC_MANIFEST.json](file:///E:/Zopalish_ULTRA/docs/GDRIVE_SYNC_MANIFEST.json)):** **EXECUTED & SHA-256 VERIFIED** via authenticated `gdrive` plugin OAuth on owner Drive (`ZOPALISH_CLOUD` Root Folder ID `197Prw0azxdcxBczCFGCcmATPk0-fB2LT`, **`32` top-level folders + canonical subfolders**, **`44` uploaded artifacts**, **`340,396,794` bytes / `340.4 MB`**, `100%` Drive size match + **`5/5` round-trip download SHA-256 verified** across `omni_english.db`, `real_media_catalog.json`, `dolphin_bottlenose.ogg`, `Zopalish-Android.apk`, and `zopalish_cloud_recovery_snapshot_20261205.zip`).
- **Live Render Server-Side Drive Status (`ZOPALISH_GDRIVE_AUTHORIZED`):** Kept honestly at `"false"` in `render.yaml` & `Dockerfile` until server-side OAuth refresh token / service account env vars are explicitly configured in Render Dashboard (zero OAuth tokens or secrets committed to repo).
- **Live Render Knowledge Engine, Blueprints & Storage Care (`https://zopalish.id.vn/`):** Verified HTTP `200` on `/api/admin/knowledge/inbox`, `/api/admin/knowledge/intelligence/summary`, `/api/admin/knowledge/blueprints` (`11` blueprints), `POST /api/admin/knowledge/generate-exam` (`gen_ielts_ac_94d054aa`, `5` deduplicated Qs), `POST /api/admin/storage-care/dry-run`, and `GET /api/admin/storage-care/status`.
- **Canonical 32 Folders (`01_DATABASE_SNAPSHOTS` .. `32_RESOURCE_COVERAGE_REPORTS`) + 35 `KNOWLEDGE_INBOX_CATEGORIES`:**
  - Extended from 19 to 32 directories adding `20_KNOWLEDGE_INBOX`, `21_KNOWLEDGE_PARSED_INDEX`, `22_KNOWLEDGE_QUARANTINE`, `23_EXAM_BLUEPRINTS`, `24_OFFLINE_LEARNER_PACKS`, `25_SYNC_QUEUE_LEDGERS`, `26_PLACEMENT_DIAGNOSTICS`, `27_PERSONALIZED_ROADMAPS`, `28_STORAGE_CARE_TELEMETRY`, `29_SECURITY_AUDIT_LOGS`, `30_TELEMETRY_AND_METRICS`, `31_RENDER_RELEASE_BUNDLES`, and `32_RESOURCE_COVERAGE_REPORTS`.
  - Subfolder layouts (`ZOPALISH_CLOUD_SUBFOLDER_LAYOUT` + `ZOPALISH_CLOUD_FOLDERS`): `08_IMAGES` (`stories/`, `animals/`, `environment/`, `toeic_part1/`, `textures/`), `09_AUDIO` (`dolphin_vocals/`, `animal_sounds/`, `environmental_sounds/`, `tts_ipa/`, `exam_listening/`), `14_GAME_ASSETS`, `15_ZOPA_ANIMATIONS`, plus subfolders on `20_KNOWLEDGE_INBOX`, `23_EXAM_BLUEPRINTS`, `24_OFFLINE_LEARNER_PACKS`.

---

## 6. Security & RBAC Verification Summary

- All `/api/admin/*` routes (`analytics-summary`, `deployment-center`, `ai-config`, `storage-diagnostics`, `users`, `users/{id}/role`, `content/workflow`, `audit-log`) enforce `Depends(require_admin_strict)` (`401` unauthenticated/guest, `403` student/teacher/email-spoofed caller, `200` DB-verified `role='admin'`).
- Both `MONETIZATION_ENABLED=false` and `ZOPALISH_GDRIVE_AUTHORIZED=false` remain strictly enforced across `render.yaml`, `Dockerfile`, and backend runtime defaults.
