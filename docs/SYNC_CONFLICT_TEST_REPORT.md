# Zopalish ULTRA — Offline Sync, Idempotency & Conflict Preservation Test Report

- **Verified Date (UTC):** `2026-12-05T05:59:02Z`
- **Test Suite:** [`scripts/test_unified_master_e2e.py`](file:///E:/Zopalish_ULTRA/scripts/test_unified_master_e2e.py) (`E2E_EXIT=0`)
- **Backend Router:** [`backend/sync_queue_routes.py`](file:///E:/Zopalish_ULTRA/backend/sync_queue_routes.py) (`POST /api/sync/batch`, `GET /api/sync/status`)
- **Frontend Offline Controller:** [`frontend_next/src/lib/offlineSync.ts`](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/offlineSync.ts)
- **Learner UI & Storage Care Integration:** [`frontend_next/src/pages/ProfileSettingsPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ProfileSettingsPage.tsx), [`frontend_next/src/lib/storageCare.ts`](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/storageCare.ts)
- **Android Bridge:** [`android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt) (`notifyPendingSyncCount`, `getOfflinePackStorageStatus`)

---

## 1. Architecture & Isolation Controls Verified

| Control | Implementation | Verified Behavior |
|---|---|---|
| **Server-Derived Caller Identity** | `_resolve_caller_uid` delegating to `backend.server.resolve_user_id(request)` | Spoofed `user_id` fields inside batch & operation JSON bodies (`user_id: user_b_id` sent with User A's JWT) are ignored; operations are scoped strictly to `e2e_sync_a_*`. |
| **Per-User Idempotency Deduplication** | `sync_queue_operations` with `UNIQUE(owner_id, idempotency_key)` | Replaying `e2e_idem_1` for User A returns `status: "duplicate_ignored"` (`duplicate_ignored_count: 1`) without mutating state. User B submitting the exact same `e2e_idem_1` is scoped to User B and applied independently (`applied_count: 1`). |
| **Timestamp/Version Conflict Preservation** | `sync_entity_records` + `sync_conflict_archive` | When User A submits `client_updated_at = 2026-12-05T11:00:00Z` after server holds `2026-12-05T12:00:00Z`, outcome is `status: "server_newer_preserved"` (`preserved_both: true`). The newer server record (`reps: 3`) remains untouched while the stale client payload (`reps: 2`) is preserved in `sync_conflict_archive`. |
| **Cross-User Isolation** | `GET /api/sync/status` & `POST /api/sync/batch` | User A (`archived_conflicts >= 1`, `reps: 3`) and User B (`archived_conflicts == 0`, `reps: 99`) have zero cross-user leakage. |
| **Storage Care Protection** | `zopa_pending_sync_<userId>` + `zopa_offline_*` | Both `auto_storage_care.py` (`PENDING_SYNC_DATA: PRESERVE`, `USER_OFFLINE_DOWNLOADS: PRESERVE`) and `storageCare.ts` (`zopa_pending_sync_`, `zopa_offline_`) protect queued sync operations and downloaded offline packs. |

---

## 2. Offline Connectivity & Pack Integrity Verification

- **Connectivity Probe (`offlineSync.ts` `probeConnectivity`):** Evaluates `navigator.onLine` and lightweight `GET /health` latency into `online | slow | offline | backend_unavailable`, triggering reconnect flush with exponential backoff + random jitter (`computeBackoffMs`).
- **Offline Packs (`GET /api/offline/packs`, `GET /api/offline/packs/{pack_id}`):**
  - `17` packs enumerated (`youtube_embeds_online_only: true`).
  - Pack `pack_01_preschool_phonics` canonical SHA-256 recomputed and matched byte-for-byte (`sha256_matched: true`).
  - `POST /api/offline/assemble-exam` (`exam_family="IELTS"`, `cefr="B2"`, `question_count=5`): verified `offline_assembled: true`, `is_official_exam: false`, `youtube_embeds_online_only: true`, `assembled_questions: 5`, and valid 64-char `sha256`.
