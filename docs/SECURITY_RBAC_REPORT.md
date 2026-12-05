# ZOPALISH SECURITY, RBAC & 2-PLAYER ARENA REPORT

## Scope & Owned Deliverables
- `backend/admin_console_routes.py` — strict server-side RBAC (`require_admin_strict`), learner settings allowlist (`sanitize_learner_settings_payload`), SSRF-hardened AI provider config, storage diagnostics, content workflow (`draft` -> `review` -> `publish` -> `quarantine` -> `rollback`), role management, and `admin_content_audit` log.
- `backend/arena_multiplayer_routes.py` — server-authoritative 2-player multiplayer Arena REST + WebSocket backend backed by read-only `data/omni_english.db` (`arena_questions`).
- `frontend_next/src/pages/ProfileSettingsPage.tsx` — strict learner-only settings (profile/avatar, age/grade, UK/US accent, light/dark theme, font scale, Motion Mode with OS `prefers-reduced-motion` override explanation, daily goals, privacy, notifications, language, notebook, error journal, achievements). Zero AI provider, API key, storage diagnostic, or admin controls.
- `frontend_next/src/pages/AdminConsolePage.tsx` — dedicated `#admin` console gated behind `user.role === 'admin' && !user.is_guest`; non-admins receive a `403 — Chỉ dành cho Quản trị viên` lock screen with zero admin controls rendered in the DOM.

## Security Controls Implemented

### 1. Strict Server-Side RBAC (`require_admin_strict`)
- Extracts JWT exclusively from `Authorization: Bearer ...` or signed session cookies (`zopa_session`, `zopa_token`, `access_token`).
- Rejects missing, invalid, expired, or guest (`g_*` / `guest`) identities with **HTTP `401`**.
- Resolves the caller's user record directly from `CloudUserDB.users` by `sub`; ignores client-supplied `role`, `user_id`, headers (`X-User-Role`), and query flags (`?role=admin`, `?is_admin=true`).
- Rejects authenticated non-admin users (`student`, `teacher`) with **HTTP `403`**.

### 2. Learner-Only Settings Isolation (`sanitize_learner_settings_payload`)
- Allowlisted learner keys only: `display_name`, `avatar`, `age_profile`, `grade`, `accent`, `theme`, `font_scale`, `reduced_motion`, `daily_goal`, `notifications`, `privacy`, `language`.
- Technical, AI provider, API key, and storage keys (`ai_provider`, `ollama_url`, `ollama_model`, `groq_api_key`, `openrouter_api_key`, `hf_api_key`, `gemini_api_key`, `openai_base_url`, `openai_api_key`, `gdrive_*`, etc.) passed by non-admins raise **HTTP `403`** (`Admin privileges required to modify system/AI provider settings`).

### 3. SSRF Prevention & Key Masking (`/api/admin/ai-config`)
- `validate_outbound_url` enforces `http`/`https` only, rejects embedded URL credentials, rejects metadata hostnames/IPs (`169.254.169.254`, `metadata.google.internal`, `169.254.*`), and blocks private/link-local/reserved/unspecified/loopback IPs (including DNS-resolved targets).
- Loopback (`localhost` / `127.0.0.1`) is permitted **only** for `ollama_url` when `ai_provider == "ollama"` in trusted local dev mode (disabled automatically when cloud runtime environment markers or `ZOPALISH_ALLOW_LOCAL_OLLAMA=false` are set).
- Raw API keys are **never** returned by `GET` or `POST /api/admin/ai-config` (boolean `configured` flags only).

### 4. Audit & Content Workflow (`admin_content_audit`)
- Records `id`, `admin_id`, `target_type`, `target_id`, `action`, `reason`, and `created_at` in `admin_content_audit`.
- Supports content lifecycle transitions (`draft`, `review`, `publish`, `quarantine`, `rollback`), user role updates (`student` | `teacher` | `admin` while protecting `u_admin_root` and active admin self-demotion), and latest-100 audit log retrieval.

### 5. Authoritative 2-Player Arena Backend (`backend/arena_multiplayer_routes.py`)
- Generates unique 6-character room codes with 10 real questions from read-only `omni_english.db.arena_questions` (`?mode=ro`, `PRAGMA query_only = ON`).
- Strips `answer`, `answer_index`, and `explanation_vi` from room creation, room state, rejoin snapshots, and WebSocket `question` broadcasts until round reveal (`reveal` / `match_end`).
- Enforces distinct per-session `player_id` (authenticated JWT or signed `zopa_sid` cookie), 2-player cap (`409` when full), host-only start (`403` for non-host, `400` if `< 2` players when `allow_solo=false`), per-question single-answer lock (`409` on duplicate submission), speed+accuracy scoring, and automatic round advancement when both players answer or the 15-second round timer expires.

## Verification Results
- `python -m py_compile E:\Zopalish_ULTRA\backend\admin_console_routes.py E:\Zopalish_ULTRA\backend\arena_multiplayer_routes.py` -> **exit 0 (`PY_COMPILE_OK`)**.
- `npx tsc --noEmit` in `E:\Zopalish_ULTRA\frontend_next` -> **exit 0** (clean TypeScript compilation).
- FastAPI `TestClient` suite (isolated in-memory `CloudUserDB` via `OMNI_USER_DB_PATH=":memory:"` + real read-only `data/omni_english.db`):
  - `sanitize_learner_settings_payload`: **PASS** (learner keys allowed; all technical/AI/Drive keys raise HTTP `403` for non-admins).
  - RBAC matrix across all 8 `/api/admin/*` endpoints: **PASS** (`401` unauthenticated & guest `g_*`, `403` student with forged role claim/headers/query flags & teacher, `200` DB-verified admin).
  - SSRF protection & API key masking: **PASS** (`400` on `169.254.169.254`, `10.0.0.5`, `192.168.1.1`, and `openai_base_url=http://127.0.0.1:8080/v1`; `200` on local Ollama dev URL; raw `groq_api_key` absent from responses).
  - Storage diagnostics, content workflow (`draft` -> `review` -> `publish` -> `quarantine` -> `rollback`), user role update (with `u_admin_root` protection), and audit log: **PASS**.
  - 2-Player Arena end-to-end (create, list open rooms, solo start blocked `400`, join 2nd player, 3rd player rejected `409`, non-host start blocked `403`, host start `200` with answers stripped, WebSocket sync, per-question duplicate-answer lock `409`, round auto-advance & reveal across all 10 rounds, refresh/rejoin `GET /api/arena/rooms/{code}`, final `finished` state & winner): **PASS**.
