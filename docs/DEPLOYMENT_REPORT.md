# Zopalish — System & Cloud Deployment Report

- **Audited Date (UTC):** `2026-12-05T05:59:02Z`
- **Repository Root:** `E:\Zopalish_ULTRA`
- **Deployment Mode:** Local Staging / Owner-Gated Cloud Readiness (No `git push`, no live Render deploy, no Turso writes, and no Google Drive OAuth/upload executed)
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
| **Push Remote (`origin`)** | `DISABLED_PROTECTED_ORIGIN` (push-locked to block unintended pushes) |
| **Current Branch** | `release/soft-aurora-zopa` |
| **HEAD Commit** | `0d968b435f3b45ccc54dfd1b3cacc580406ebf29` — `P0: Safe v0.5 catalog integration, Resource Library API/UI & fail-closed regression tests` |
| **Working Tree Status** | Active release candidate modifications pending owner review/commit (`0` `git push` executed) |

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
| **Base Image & OS Packages** | `python:3.12-slim` + `ffmpeg`, `ca-certificates`, `curl` |
| **`MONETIZATION_ENABLED`** | `"false"` (enforced in both `render.yaml` and `Dockerfile`) |
| **`ZOPALISH_GDRIVE_AUTHORIZED`** | `"false"` (enforced in both `render.yaml` and `Dockerfile`) |
| **`ZOPALISH_STORAGE_PROVIDER`** | `local` (in both `render.yaml` and `Dockerfile`) |
| **`HOST_PLATFORM`** | `render` (in `render.yaml` and `Dockerfile`; `local` in workstation runtime) |
| **Secret Env Placeholders (`sync: false` / `generateValue: true`)** | `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`, `DATABASE_URL`, `JWT_SECRET` (`generateValue: true`), `GOOGLE_CLIENT_ID`, `GROQ_API_KEY` |
| **Live Render Deploy State** | **`Awaiting Owner Deploy Approval`** (honest pre-approval status; no live Render deploy triggered) |

---

## 4. CloudUserDB / Turso, Real Media Catalog & Live SQLite Telemetry

- **Database Adapter (`backend/cloud_user_db.py`):** Priority fallback:
  1. Turso HTTP v2 Pipeline (`TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN`)
  2. Postgres via `asyncpg` (`DATABASE_URL`)
  3. Local SQLite fallback (`:memory:` on Windows dev or `OMNI_USER_DB_PATH` when set, `/tmp/hot_users.db` on Linux).
- **Current Workstation Runtime Status:** `Not Connected (Local SQLite Fallback)` (`TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` absent; zero fabricated Turso metrics).
- **Real Media & Wildlife Audio Router (`backend/server.py` + `backend/real_media_routes.py`):**
  - `backend/server.py` mounts `real_media_routes.router` defensively (`try/except ImportError`).
  - `GET /api/media/real-library` (`364` library items) and `GET /api/media/coverage-summary` (`58` quarantined IDs) verified **`0` leaked quarantined audio** (`audibly_reviewed_count: 0`).
- **Offline Packs & Unified Master E2E (`scripts/test_unified_master_e2e.py`):**
  - `GET /api/offline/packs` returned `17` packs with SHA-256 verification (`pack_01_preschool_phonics` SHA-256 matched; `youtube_embeds_online_only: true`).
  - `POST /api/offline/assemble-exam` returned `offline_assembled: true`, `is_official_exam: false`, `assembled_questions: 5`, and valid 64-char `sha256`.
  - Rebuilt Android APK (`android_app/Zopalish-Android.apk`): `7,037,252` bytes, SHA-256 `CB67417560D8ECA07770C1C938FC5B2C65DC2DED73B3228D377DA54EA5F7D020` (physical device test `NOT RUN`).
- **Exam Bank Integrity (`docs/EXAM_BANK_INTEGRITY_REPORT.md`):** `1,378` raw rows across 3 SQLite DBs -> `499` active verified (`481` visible via `/api/exams`), `879` quarantined.

---

## 5. Google Drive `ZOPALISH_CLOUD` 32-Folder Blueprint & 35 Inbox Categories

Verified via `backend.storage_provider.get_cloud_blueprint()` and `GoogleDriveStorageProvider`:
- **Selected Storage Owner Account:** Configured via `env: ZOPALISH_GDRIVE_OWNER_EMAIL` (`ZOPALISH_DRIVE_OWNER_EMAIL`, masked/metadata only — zero raw PII emails, OAuth tokens, or secrets stored in repo).
- **Authorization & Monetization Locks:** `ZOPALISH_GDRIVE_AUTHORIZED=false` (`gdrive_authorized: false`, `gdrive_status: "Not Authorized (ZOPALISH_GDRIVE_AUTHORIZED=false)"`), `MONETIZATION_ENABLED=false` (`is_monetization_enabled() == False`); `GoogleDriveStorageProvider._require_auth()` raises `PermissionError`.
- **Canonical 32 Folders (`01_DATABASE_SNAPSHOTS` .. `32_RESOURCE_COVERAGE_REPORTS`) + 35 `KNOWLEDGE_INBOX_CATEGORIES`:**
  - Extended from 19 to 32 directories adding `20_KNOWLEDGE_INBOX`, `21_KNOWLEDGE_PARSED_INDEX`, `22_KNOWLEDGE_QUARANTINE`, `23_EXAM_BLUEPRINTS`, `24_OFFLINE_LEARNER_PACKS`, `25_SYNC_QUEUE_LEDGERS`, `26_PLACEMENT_DIAGNOSTICS`, `27_PERSONALIZED_ROADMAPS`, `28_STORAGE_CARE_TELEMETRY`, `29_SECURITY_AUDIT_LOGS`, `30_TELEMETRY_AND_METRICS`, `31_RENDER_RELEASE_BUNDLES`, and `32_RESOURCE_COVERAGE_REPORTS`.
  - Subfolder layouts (`ZOPALISH_CLOUD_SUBFOLDER_LAYOUT` + `ZOPALISH_CLOUD_FOLDERS`): `08_IMAGES` (`stories/`, `animals/`, `environment/`, `toeic_part1/`, `textures/`), `09_AUDIO` (`dolphin_vocals/`, `animal_sounds/`, `environmental_sounds/`, `tts_ipa/`, `exam_listening/`), `14_GAME_ASSETS`, `15_ZOPA_ANIMATIONS`, plus subfolders on `20_KNOWLEDGE_INBOX`, `23_EXAM_BLUEPRINTS`, `24_OFFLINE_LEARNER_PACKS`.

---

## 6. Security & RBAC Verification Summary

- All `/api/admin/*` routes (`analytics-summary`, `deployment-center`, `ai-config`, `storage-diagnostics`, `users`, `users/{id}/role`, `content/workflow`, `audit-log`) enforce `Depends(require_admin_strict)` (`401` unauthenticated/guest, `403` student/teacher/email-spoofed caller, `200` DB-verified `role='admin'`).
- Both `MONETIZATION_ENABLED=false` and `ZOPALISH_GDRIVE_AUTHORIZED=false` remain strictly enforced across `render.yaml`, `Dockerfile`, and backend runtime defaults.
