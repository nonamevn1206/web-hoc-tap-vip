# Security & Release Readiness Audit Report — Zopalish ULTRA

- **Audited Date (UTC):** `2026-12-05T05:59:02Z`
- **Audited Workspace:** `E:\Zopalish_ULTRA`
- **Local Release Branch:** `release/soft-aurora-zopa` (`HEAD` at `0d968b435f3b45ccc54dfd1b3cacc580406ebf29`, branched from `main`)
- **Remote Push Safety:** `git remote -v` confirms `origin` fetch is `https://github.com/nonamevn1206/web-hoc-tap-vip.git` and push URL is `DISABLED_PROTECTED_ORIGIN` (no `git push` executed).
- **Render Service Blueprint:** [`render.yaml`](file:///E:/Zopalish_ULTRA/render.yaml) (`name: web-hoc-tap-vip`, `runtime: docker`, `MONETIZATION_ENABLED="false"`, `ZOPALISH_GDRIVE_AUTHORIZED="false"`, `ZOPALISH_STORAGE_PROVIDER=local`, secret placeholders via `sync: false` / `generateValue: true`).

---

## 1. Identity & Access Governance (Admin RBAC vs Drive Blueprint)

- **Owner Admin RBAC Identity (`env: ZOPALISH_ADMIN_EMAIL`):** Resolved at runtime from env metadata (`PRIMARY_OWNER_ADMIN_EMAIL`, zero raw personal email or secret in tracked source/bundles). **Email-only authorization is strictly forbidden:** `require_admin_strict` requires a verified HS256 JWT/session + server-side `CloudUserDB.users` lookup confirming `role == 'admin'` + `bcrypt` password verification. Zero admin passwords are stored, logged, or bundled in code, docs, or client assets.
- **Selected Google Drive Owner (`env: ZOPALISH_GDRIVE_OWNER_EMAIL`):** Explicitly separated from Admin RBAC and resolved at runtime from env metadata (`ZOPALISH_DRIVE_OWNER_EMAIL`) in `backend/storage_provider.py` (`oauth_configured: false`, `zero_secrets: true`, `ZOPALISH_GDRIVE_AUTHORIZED=false`).

---

## 2. Automated Secret, PII & Rights Scan (`scan_repo_secrets_and_rights.py`)

Executed (read-only):
```powershell
E:\OmniEnglish_AI\.venv\Scripts\python.exe E:\Zopalish_ULTRA\scripts\scan_repo_secrets_and_rights.py --json
```
Observed results (`347` files scanned across `backend/`, `frontend_next/src/`, `scripts/`, `docs/`, `android_app/app/src/`, plus `3,989,337` bytes of last 20 commits git history; `SCAN_EXIT=0`):
- **Working-tree secret matches (`AIza...`, `gsk_...`, `sk-...`, `libsql://` tokens, `ghp_...`, Bearer JWT, PEM keys):** **`0`** (**PASS**)
- **Git-history secret matches:** **`0`** (**PASS**)
- **Forbidden tracked files (`.env`, `.key`, `.pem`, `*credentials*`, `.zip`, `.apk`, `OWNER_BUGS`, `LEGACY_SCREENSHOTS`):** **`0`** (**PASS**)
- **GitHub hard-limit blobs (`>= 100 MB`):** **`0`** (`1` blob in `50–100 MB`: `data/omni_english.db` at `95,809,536` bytes — under 100 MB limit)
- **`.gitignore` missing probes:** **`NONE`** (**PASS**)
- **Email Pattern Scan (`unexpected_pii_emails`):** **`0`** after moving owner admin and Drive owner accounts into environment variables (`ZOPALISH_ADMIN_EMAIL`, `ZOPALISH_GDRIVE_OWNER_EMAIL`) with masked display (`zero raw personal PII emails or passwords in tracked files`).

---

## 3. Authentication, Session Cookie, RBAC & Isolation Controls

| Control Area | Implementation Verified | File & Symbol Evidence | Assessment |
|---|---|---|---|
| Password Hashing | `bcrypt.hashpw(..., bcrypt.gensalt())` offloaded via `asyncio.to_thread` | `backend/server.py`: `_hash_password` (L685) | **PASS** |
| JWT Signing & Secret Resolution | `HS256` JWT; `JWT_SECRET` read from env (`generateValue: true` in `render.yaml`), falling back to `.cache/dev_jwt_secret.key` | `backend/server.py`: `_resolve_jwt_secret` (L85–100) | **PASS** |
| Guest Session Identity & Cookie | `zopa_identity_middleware` verifies Bearer JWT `sub` or HMAC-SHA256 signed `zopa_sid` cookie (`HttpOnly`, `SameSite=lax`); ignores `?client_uid=` / `X-Zopa-Client-Uid`. | `backend/server.py`: `_sign_guest_cookie`, `_verify_guest_cookie`, `zopa_identity_middleware`, `resolve_user_id` | **PASS** |
| Strict Admin RBAC (`require_admin_strict`) | All `/api/admin/*` routes (incl. `/api/admin/analytics-summary`, `/deployment-center`, `/ai-config`, `/storage-diagnostics`, `/users`, `/content/workflow`, `/audit-log`, `/api/admin/knowledge/*`, `/api/admin/storage-care/*`) reject unauth/guests with `401` and students/teachers (including email-spoofed owner-email claims with `role='student'` + forged `X-User-Role: admin`) with `403`. | `backend/admin_console_routes.py`: `require_admin_strict`; `scripts/test_unified_master_e2e.py` | **PASS (TestClient verified)** |
| Per-User Sync Queue Isolation | `POST /api/sync/batch` and `GET /api/sync/status` derive identity strictly from `resolve_user_id(request)`, ignore spoofed payload `user_id`, deduplicate `idempotency_key` per owner, and preserve newer server state (`server_newer_preserved`) with zero cross-user leakage across User A/B. | `backend/sync_queue_routes.py`; `scripts/test_unified_master_e2e.py` | **PASS (TestClient verified)** |
| Learner Settings Isolation | `GET/POST /api/settings` enforces `LEARNER_ALLOWED_KEYS` via `sanitize_learner_settings_payload`; technical/AI/Drive/role keys raise `403`. | `backend/server.py` (L6861–6882); `backend/admin_console_routes.py` | **PASS** |
| SSRF Prevention & Key Masking | `validate_outbound_url` blocks `169.254.169.254`, metadata hostnames, embedded creds, and private/loopback IPs (loopback allowed only for `ollama` in trusted dev mode). Raw API keys are never returned. | `backend/admin_console_routes.py`: `validate_outbound_url`, `_mask_ai_config` | **PASS** |
| OAuth State CSRF Protection | Google & Facebook OAuth flows sign `state` with HMAC-SHA256 and verify via `hmac.compare_digest`. | `backend/server.py`: `_make_oauth_state`, `_verify_oauth_state` | **PASS** |

---

## 4. Data Isolation, Guardrail Flags & Storage Vault Protection

| Area | Implementation Verified | File & Symbol Evidence | Assessment |
|---|---|---|---|
| Multi-User & Placement/Roadmap Isolation | Accounts, placement attempts/drafts/history, roadmaps, Zopa progression, exam timers (`attempt_id`), SRS cards, and notes isolated per server-resolved `user_id`. | `docs/MULTI_USER_ISOLATION_REPORT.md` | **PASS** |
| Monetization & Drive Lockout | `MONETIZATION_ENABLED=false` and `ZOPALISH_GDRIVE_AUTHORIZED=false` across `render.yaml`, `Dockerfile`, `server.py`, and `storage_provider.py` (`GoogleDriveStorageProvider._require_auth()` raises `PermissionError`). | `backend/storage_provider.py`; `render.yaml`; `Dockerfile` | **PASS** |
| Iframe Sandbox Isolation | All vendored OSS games load inside `<iframe sandbox="allow-scripts">` (opaque origin, zero `allow-same-origin`). | `frontend_next/src/games/SandboxedGameHost.tsx` | **PASS** |
| Private Secrets & `.env` Protection | `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE` and `E:\OmniEnglish_AI\.env` remain untouched and classified `PROTECTED`. | `scripts/audit_e_drive_storage_dryrun.py` | **PASS** |

---

## 5. Android APK & Remaining Hardening Advisories

- **Android APK (`android_app/Zopalish-Android.apk`):** `7,037,252` bytes (~`6.71 MB`), SHA-256 `CB67417560D8ECA07770C1C938FC5B2C65DC2DED73B3228D377DA54EA5F7D020`, `usesCleartextTraffic="false"`, `DEFAULT_SERVER_URL="https://zopalish.id.vn/next/"`; physical device mic/camera runtime QA remains `UNVERIFIED` (`NOT RUN`).
- **Hardening Resolution & Open Advisories:**
  1. **Resolved:** Raw personal owner emails removed from source/docs and loaded strictly via `ZOPALISH_ADMIN_EMAIL` / `ZOPALISH_GDRIVE_OWNER_EMAIL` env vars (`scan_repo_secrets_and_rights.py` -> `0` PII hits, `EXIT=0`).
  2. Replace static fallback secret in `backend/arena_multiplayer_routes.py` (L82) with ephemeral `secrets.token_urlsafe(48)`.
  3. Add conditional `secure=True` on `zopa_sid` cookie over HTTPS and add `https://web-hoc-tap-vip.onrender.com` to CORS `allow_origins` in `backend/server.py`.
