# ZOPALISH USER ISOLATION REPORT — V5.2

- **Build ID:** `V5.2-20261204-r1` (`http://127.0.0.1:8089`)
- **Verification Scripts:**
  - `E:\Zopalish_ULTRA\scripts\test_v47_multiuser_isolation.py` — **PASS** (`2026-12-04 17:14:42`)
  - `E:\Zopalish_ULTRA\scripts\test_v52_regression_gates.py` (Gate L) — **PASS** (`12/12` gates passed)
- **Overall Status:** **PASS**

## Isolation Architecture Verified
1. **Per-Session Guest Cookie & Anti-Spoofing (`backend/server.py`):**
   - `zopa_identity_middleware` issues distinct `g_<24hex>` session IDs inside HMAC-SHA256-signed HttpOnly `SameSite=Lax` cookies (`zopa_sid`).
   - Unverified `?client_uid=` query parameters and `X-Zopa-Client-Uid` headers are ignored; callers always resolve to their own server-signed identity.
2. **Per-Attempt Exam Ownership (`backend/cloud_user_db.py`, `backend/server.py`, `web_portal/js/exams.js`):**
   - `exam_sessions` records are keyed by UUID `attempt_id` bound to server-resolved `user_id`.
   - Quarantining superseded Part 1 exam sets (`144–151, 367, 368, 376`) in `content_quarantine` / `content_json.quarantined_v52` preserves historical user attempt records without exposing unsafe sets in `/api/exams`.
   - Cross-user `GET`, `PUT /autosave`, `POST /finish`, and `POST /submit` targeting another user's `attempt_id` return **HTTP `403 Forbidden`**.
3. **Per-User Game Saves & SRS Isolation (`backend/server.py`):**
   - `GET/PUT /api/games/save/{game_id}` and `/api/srs/*` scope all reads and writes by server-derived `user_id`.

## Observed Automated Test Results (V5.2)
- **`test_v47_multiuser_isolation.py`:**
  - `guest_cookie_isolation`: **PASS** (distinct `g_*` IDs across independent guest clients)
  - `anti_spoof_client_uid`: **PASS** (`?client_uid=` and `X-Zopa-Client-Uid` rejected/ignored)
  - `concurrent_exam_attempts`: **PASS** (registered Users A & B concurrently took the same IELTS exam with independent `attempt_id`s, autosaves, notes, and timers; User A submitting left User B's `in_progress` attempt untouched)
  - `cross_user_403_protection`: **PASS** (cross-user `GET`, `PUT /autosave`, `POST /finish`, `POST /submit` all returned `403`)
  - `srs_isolation`: **PASS** (independent SRS cards invisible across users)
- **`test_v52_regression_gates.py` Gate L:**
  - Independent guest sessions (`g_d977b7fda2a2a0c252df6961` vs `g_1397b80ec71fa0e2f3dea5eb`) verified isolated across both exam attempts (`403` on cross-guest read/autosave/finish/submit) and `PUT/GET /api/games/save/odyssey` (`GUEST_ALPHA` score `777` vs `GUEST_BETA` score `111`).
