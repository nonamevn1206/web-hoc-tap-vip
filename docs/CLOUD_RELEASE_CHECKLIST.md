# ZOPALISH V5.6 — CLOUD, RENDER STAGING, GOOGLE DRIVE DRY-RUN & ANDROID RELEASE CHECKLIST

Updated: `2026-12-04` · Target Build: `V5.6` · Deployment Mode: **Staging-Ready (No Remote Push / No Live Deploy Executed)**

## 1. Private GitHub & Secret Exclusion (`.gitignore`)

Verified with `git check-ignore -v` against `E:\Zopalish_ULTRA\.gitignore`:
- **Secrets & Environment Files Excluded:** `.env`, `.env.*` (with `!.env.production.example` template allowed), `*.key`, `*.pem`, `*secret*`, `*credentials*.json`, `*service_account*.json`.
- **Local Runtime Caches, Backups & User DBs Excluded:** `.cache/`, `Zopalish_Cloud/backups/`, `Zopalish_Cloud/databases/`, `Zopalish_Cloud/user_exports/`, `backups/`, `data/backups/`, `*.zip`, `*.db-wal`, `*.db-shm`, `*.db-journal`, `Zopalish_v09/`, `incoming_resources/`, `node_modules/`, `frontend_next/node_modules/`, `.venv/`.
- **Android Build Artifacts Excluded:** `android_app/.gradle/`, `android_app/build/`, `android_app/app/build/`, `android_app/*.apk`, `android_app/local.properties`.
- **Required Staging Runtime Assets Explicitly Allowed:** `data/omni_english.db`, `data/aptis_practice.sqlite`, `data/ultra_exam_bank.sqlite`, `data/vocab_vi_overlay.sqlite`, `data/ultra_curriculum.sqlite`, `data/resource_registry.sqlite`, and `frontend_next/dist/`.

## 2. Render Staging & Docker Configuration (`render.yaml`, `Dockerfile`)

- **`render.yaml`:**
  - Service `zopalish-unified` (`runtime: docker`, `plan: free`, `region: singapore`, `healthCheckPath: /health/ready`).
  - `PORT: 8080`, `HOST_PLATFORM: render`, `MONETIZATION_ENABLED: "false"`, `ZOPALISH_GDRIVE_AUTHORIZED: "false"`, `ZOPALISH_STORAGE_PROVIDER: local`.
  - Secret placeholders (`sync: false` or `generateValue: true`): `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`, `DATABASE_URL`, `JWT_SECRET`, `GOOGLE_CLIENT_ID`, `GROQ_API_KEY`.
- **`Dockerfile`:**
  - Base `python:3.12-slim` with `ffmpeg ca-certificates curl`, `PORT=8080`, `MONETIZATION_ENABLED=false`, `ZOPALISH_GDRIVE_AUTHORIZED=false`, `ZOPALISH_STORAGE_PROVIDER=local`, `HOST_PLATFORM=render`.
  - Copies `backend/`, `web_portal/`, `frontend_next/dist/` (so `backend/server.py` mounts Zopalish Next at `/next/` alongside `/` and `/api/*`), plus all 6 read-only SQLite DBs under `data/`.
  - Starts `uvicorn backend.server:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'`.
- **GitHub Push / Live Render Deploy Status:** **NOT EXECUTED** (by design; owner triggers `git push` and Render sync after final review).

## 3. Local Backup & Google Drive Lock Dry-Run (`scripts/backup_and_migration_dryrun.py`)

Executed `E:\OmniEnglish_AI\.venv\Scripts\python.exe E:\Zopalish_ULTRA\scripts\backup_and_migration_dryrun.py`:
- **Result:** `ok: true`
- **Google Drive Safety Gate (`ZOPALISH_GDRIVE_AUTHORIZED=false`):** `gdrive_blocked: true` (`GoogleDriveStorageProvider.list_files("databases")` raised `PermissionError`; zero network or Google Drive account operations performed).
- **Databases Snapshotted (`.backup()` API) & Verified (`PRAGMA quick_check` + SHA-256 round-trip ZIP restore):** **`6/6` PASS**
  - Archive: `Zopalish_Cloud/backups/zopalish_v50_dryrun_20261204_194852.zip` (`37,071,304` bytes, SHA-256: `8d1f0e3b662eee16d59a27facf886bb2630c066c6cac68e20cd033a06e5b98c3`)
  - Manifest: `Zopalish_Cloud/manifests/backup_manifest_latest.json`
    - `omni_english.db`: `91,906,048` bytes (`b555e48c761fe7f3a1e24b63d3729b16fa7ae2a257754225125d8c4d2abece66`)
    - `ultra_curriculum.sqlite`: `4,153,344` bytes (`9c26d5efdc4e5b40363a8c14ad42385b9580069f9bb7677ae4c0a2b6577cba0a`)
    - `ultra_exam_bank.sqlite`: `19,357,696` bytes (`d254a1ad82621e030c4951a8384d027adc078025a1f85e7dfd93ec5aeefd92ea`)
    - `aptis_practice.sqlite`: `217,088` bytes (`baa236070a02d9004da22d38ef8412d35c94951ec4cfb4f85948908208d5d836`)
    - `resource_registry.sqlite`: `1,482,752` bytes (`7cdf5ddbfddd9f0011b1c7b317741106c6296c7871bcceb55ea6ca66a0240da2`)
    - `vocab_vi_overlay.sqlite`: `23,216,128` bytes (`27f7591a1e5434980b509299641101a135f822cd41e03a35c3245bd99b15dbe8`)

## 4. Android Debug APK Build & Verification (`android_app/`)

- **Command:** `$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'; $env:GRADLE_USER_HOME = 'E:\OmniEnglish_AI\.gradle_cache'; & 'C:\Users\ASUS\.gradle\wrapper\dists\gradle-8.13-bin\5xuhj0ry160q40clulazy9h7d\gradle-8.13\bin\gradle.bat' -p E:\Zopalish_ULTRA\android_app assembleDebug --no-daemon`
- **Gradle Result:** `BUILD SUCCESSFUL in 38s` (`37` actionable tasks: `13` executed, `24` up-to-date, exit `0`).
- **Default Zopalish Next Target:** `https://zopalish.id.vn/next/` (`MainActivity.DEFAULT_SERVER_URL` & `BuildConfig.DEFAULT_SERVER_URL`, with `normalizeServerUrlInput` preserving `/next/` for debug overrides and zero hardcoded secrets).
- **Outputs:**
  - `E:\Zopalish_ULTRA\android_app\app\build\outputs\apk\debug\app-debug.apk`
  - `E:\Zopalish_ULTRA\android_app\Zopalish-Android.apk` (synced identical copy)
- **Exact File Size:** **`7,036,780` bytes**
- **Exact SHA-256:** **`9512952D1C088A06FA60DEFA97CCC7283A5C1ACF67DE67F48576EBFF5F980F24`**
- **APK Archive Integrity:** `zipfile.ZipFile.testzip() is None` (`854` entries, `AndroidManifest.xml` & `classes.dex`, `classes2.dex`, `classes3.dex` present).
- **Physical Android Hardware Status:**
  - Physical Android microphone capture (`RECORD_AUDIO` / `MediaRecorder` / WebRTC `RESOURCE_AUDIO_CAPTURE`): **`UNVERIFIED`** (`physical device mic: UNVERIFIED`; requires real Android handset QA before Play Store / APK release).
