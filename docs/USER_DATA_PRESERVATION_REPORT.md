# User Data Preservation & Isolation Report

- **Generated (UTC)**: `2026-12-07T13:33:53.297370+00:00`
- **Overall Result**: `PASS`

## Cryptographic Byte/Hash Preservation Across Cleanup & Restart

| User | Tables Seeded (`counts`) | SHA-256 Before Cleanup | SHA-256 After Cleanup & DB Restart | Match |
|---|---|---|---|---|
| User A (`u_alice`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `f40962ab27e83af76d41983c64aaaf2244e648dee896d207acf1d49247ead767` | `f40962ab27e83af76d41983c64aaaf2244e648dee896d207acf1d49247ead767` | `True` |
| User B (`u_bob`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `9aa5e46b4b4c7dd18823fb4e71493a1fbc2be9199ec8e6a2316cf3ba1b01ea92` | `9aa5e46b4b4c7dd18823fb4e71493a1fbc2be9199ec8e6a2316cf3ba1b01ea92` | `True` |

## RBAC & Cross-User Isolation Verification

- **Unauthenticated / Guest on `/api/admin/storage-care/*`**: `401` across all 4 endpoints (`PASS`)
- **Learners (User A & User B) on `/api/admin/storage-care/*`**: `403` across all 4 endpoints (`PASS`)
- **Admin on `/api/admin/storage-care/*`**: `200` across all 4 endpoints (`PASS`)
- **Learner Settings Sanitization (`sanitize_learner_settings_payload`)**: Stripped `ai_provider`, `ollama_url`, `storage_provider`, `role` (`PASS`)
