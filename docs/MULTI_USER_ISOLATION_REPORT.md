# Zopalish ULTRA — Multi-User Isolation & Ownership Verification Report

- **Generated Date (UTC):** `2026-12-05T03:20:00Z`
- **Scope:** Strict per-user session identity, ownership enforcement, cross-user tamper protection (`401` / `403` / `404`), and zero shared state bleed across accounts, placement attempts, roadmaps, Zopa progression, exam timers, SRS, notes, and recordings.
- **Primary Automated Suites:**
  - [`scripts/test_v47_multiuser_isolation.py`](file:///E:/Zopalish_ULTRA/scripts/test_v47_multiuser_isolation.py)
  - [`scripts/test_placement_personalized_roadmap.py`](file:///E:/Zopalish_ULTRA/scripts/test_placement_personalized_roadmap.py)
  - [`scripts/test_v52_regression_gates.py`](file:///E:/Zopalish_ULTRA/scripts/test_v52_regression_gates.py) (Gate L)

---

## 1. Identity Resolution & Anti-Spoofing (`backend/server.py`)

| Control | Mechanism Verified | File & Symbol Evidence |
|---|---|---|
| **Guest Session Cookie** | `zopa_identity_middleware` issues distinct `g_<24hex>` IDs inside HMAC-SHA256 signed `HttpOnly`, `SameSite=lax` cookies (`zopa_sid`). | `backend/server.py`: `_sign_guest_cookie`, `_verify_guest_cookie`, `zopa_identity_middleware` |
| **JWT Authenticated Identity** | `resolve_user_id(request)` decodes HS256 JWT from `Authorization: Bearer ...` or signed session cookie, resolving `sub` strictly on the server. | `backend/server.py`: `resolve_user_id` |
| **Anti-Spoof Parameter Rejection** | Client-supplied `?client_uid=` query params and `X-Zopa-Client-Uid` headers are ignored; callers cannot impersonate another `user_id`. | `backend/server.py`: `resolve_user_id`; verified by `test_v47_multiuser_isolation.py` (`anti_spoof_client_uid`) |
| **Unassessed Initial State** | New guests and newly registered users initialize with `cefr_level = ""` (`Chưa đánh giá`) — never pre-assigned a fake `B1`. | `backend/cloud_user_db.py`: `users.cefr_level DEFAULT ''`; verified by `test_placement_personalized_roadmap.py` |

---

## 2. Per-Module Ownership & Isolation Matrix

### A. Accounts, Roles & Admin RBAC (`backend/admin_console_routes.py`, `backend/cloud_user_db.py`)
- **Primary Owner Admin Identity:** Resolved from `env: ZOPALISH_ADMIN_EMAIL` (`PRIMARY_OWNER_ADMIN_EMAIL`, masked/strictly separated from Drive storage owner `env: ZOPALISH_GDRIVE_OWNER_EMAIL`).
- **No Email-Only Auth:** `require_admin_strict(request)` rejects missing/expired/guest (`g_*`) tokens with **HTTP `401`**, queries `cloud_db.users` by `sub`, and rejects non-admin roles (`student`, `teacher`) with **HTTP `403`** even if client headers or query params claim `role=admin`.
- **Settings Isolation:** `sanitize_learner_settings_payload(payload, is_admin=False)` restricts `/api/settings` to `LEARNER_ALLOWED_KEYS` (`display_name`, `avatar`, `age_profile`, `grade`, `accent`, `theme`, `font_scale`, `reduced_motion`, `daily_goal`, `notifications`, `privacy`, `language`) and rejects any AI provider, API key, role, plan, or Drive key with **HTTP `403`**.

### B. Placement Attempts, Drafts & History (`backend/server.py`, `backend/placement_adaptive.py`, `backend/personalized_roadmap.py`)
- **Adaptive Placement Sessions:** `/api/placement/adaptive/start`, `/answer`, and `/finish` bind `session_id` to `user_id`; cross-user access or hijacking returns **HTTP `404`**. Questions strip `answer_index`, `correct_index`, and `explanation_vi`.
- **Placement Drafts & History:** Autosaved drafts (`kind = 'placement_draft'`) and completed results (`kind = 'placement_result'`) are stored in `user_progress` keyed by `(user_id, kind, item_key)`. `/api/placement/latest`, `/api/placement/history`, and `GET/POST /api/placement/draft` isolate rows strictly by `WHERE user_id = ?`.

### C. Personalized 30–180+ Day Roadmaps (`backend/personalized_roadmap.py`)
- **Per-User Plan Storage:** Custom roadmaps (`kind = 'roadmap_plan'`, `plan_days` `30`/`40`/`90`/`180`/custom) and day completion toggles (`/api/roadmap/{day}/toggle`) are persisted per `user_id` in `user_progress`.
- **Isolated Learning Signals:** Real signals aggregate strictly from `WHERE user_id = ?` (`weak_topics`, `srs_cards`) and `WHERE owner_id = ?` (`writing_error_journal`). Toggling Day 1 or Day 45 for User A leaves User B's roadmap at `0` completed.

### D. Zopa Companion Progression (`backend/zopa_companion_routes.py`)
- **Server-Bound Resolver:** `init_zopa_companion_routes(cloud_db, resolve_user_id)` binds `resolve_user_id(request)` and ignores any client-supplied `user_id`.
- **Isolated Companion Profile:** `zopa_companion_profiles` (`user_id TEXT PRIMARY KEY`) isolates nickname, XP, level, friendship points, current mood, equipped accessory, unlocked accessories, and room theme per user.

### E. Exam Timers, Autosave & Submissions (`backend/server.py`, `backend/cloud_user_db.py`)
- **Per-Attempt `exam_sessions` Isolation:** Each attempt receives a unique UUID `attempt_id` bound to `user_id` with independent `answers_json`, `flagged_json`, `notes_text`, and `remaining_sec`.
- **Cross-User `403 Forbidden`:** Any `GET /api/exams/attempts/{id}`, `PUT /autosave`, `POST /finish`, or `POST /api/exams/{exam_id}/submit` referencing another user's `attempt_id` returns **HTTP `403`**.
- **Concurrent Safety:** User A submitting an exam does not mutate User B's `in_progress` status, answers, notes, or remaining timer.

### F. SRS Flashcards, Notes, Game Saves & Recordings
- **SRS & Decks (`backend/cloud_user_db.py`):** `user_decks` (`UNIQUE(user_id, name)`) and `srs_cards` (`UNIQUE(user_id, word)`) enforce per-user isolation on `/api/srs/*`.
- **User Notes (`backend/server.py` L7190–7228):** `GET /api/notes`, `POST /api/notes`, and `DELETE /api/notes/{note_id}` enforce `WHERE user_id = ?` (and `AND user_id = ?` on `UPDATE`/`DELETE`).
- **Game Saves (`backend/cloud_user_db.py`):** `game_saves` (`PRIMARY KEY (user_id, game_id)`) isolates arcade saves and high scores per user/guest session.
- **Voice Recordings (`frontend_next/src/components/SpeakingRoom.tsx`, `PronunciationStudioPage.tsx`, `VideoPodcastPage.tsx`):** `MediaRecorder` audio blobs remain strictly in client RAM (`URL.createObjectURL` revoked on unmount/reset) and are never shared across users on the server; AI evaluation calls send only the active authenticated user's transcript.

---

## 3. Automated Isolation Verification Evidence

| Verification Script | Verified Assertions | Observed Status |
|---|---|---|
| [`scripts/test_v47_multiuser_isolation.py`](file:///E:/Zopalish_ULTRA/scripts/test_v47_multiuser_isolation.py) | `guest_cookie_isolation`, `anti_spoof_client_uid`, `concurrent_exam_attempts` (independent `attempt_id`, `answers`, `notes`, `remaining_sec`), `cross_user_403_protection` (`GET`, `PUT /autosave`, `POST /finish`, `POST /submit`), `srs_isolation` | **PASS** (verified in V5.2 & V5.7 cycles) |
| [`scripts/test_placement_personalized_roadmap.py`](file:///E:/Zopalish_ULTRA/scripts/test_placement_personalized_roadmap.py) | Empty unassessed `cefr_level == ""`, cross-user adaptive hijack -> `404`, draft isolation (`dg_b.draft is None`), `/api/placement/latest` & `/history` isolation, 90-day roadmap & Day 45 toggle isolation (`User A = 2`, `User B = 0`) | **PASS** (exit `0` in final pre-deploy RC) |
| [`scripts/test_v52_regression_gates.py`](file:///E:/Zopalish_ULTRA/scripts/test_v52_regression_gates.py) | Gate L independent guest sessions (`zopa_sid` isolation on exam attempts -> `403`, and `game_saves` isolation `GUEST_ALPHA` vs `GUEST_BETA`) | **PASS** (`12/12` gates passed) |
| Admin RBAC & Analytics Matrix (`backend/admin_console_routes.py`) | Strict `401` (unauth/guest) & `403` (student/teacher/forged headers) across `/api/admin/*` including `GET /api/admin/analytics-summary` | **PASS** (verified via isolated FastAPI `TestClient`) |
