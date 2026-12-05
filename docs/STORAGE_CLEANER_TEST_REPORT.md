# Storage Cleaner Test Report

- **Generated (UTC)**: `2026-12-05T10:23:33.136638+00:00`
- **Scope**: Web (`storageCare.ts`, `sw.js`, `ProfileSettingsPage.tsx`), Backend (`auto_storage_care.py`, `AdminConsolePage.tsx`), Android (`StorageCareManager.kt`, `MainActivity.kt`)

## Endpoint RBAC Matrix

| Endpoint | Unauth | Guest | Learner A | Learner B | Admin |
|---|---:|---:|---:|---:|---:|
| `GET /api/admin/storage-care/status` | 401 | 401 | 403 | 403 | 200 |
| `POST /api/admin/storage-care/policy` | 401 | 401 | 403 | 403 | 200 |
| `POST /api/admin/storage-care/dry-run` | 401 | 401 | 403 | 403 | 200 |
| `POST /api/admin/storage-care/run` | 401 | 401 | 403 | 403 | 200 |

## Web & Android Static Contract Verification

```json
{
  "web_checks": {
    "has_all_9_categories": true,
    "unknown_defaults_preserve": true,
    "has_broadcast_channel_lock": true,
    "has_storage_estimate": true,
    "has_allowlisted_caches": true,
    "profile_has_learner_section": true,
    "profile_has_analyze_and_clean_buttons": true,
    "profile_zero_admin_endpoints": true,
    "admin_has_storage_care_tab": true,
    "sw_portal_safe_prune": true,
    "sw_next_safe_prune": true
  },
  "android_checks": {
    "has_allowlisted_subdirs": true,
    "pauses_during_exam_or_recording": true,
    "never_clears_protected_dirs": true,
    "bridge_wired_in_main_activity": true
  },
  "all_passed": true
}
```
