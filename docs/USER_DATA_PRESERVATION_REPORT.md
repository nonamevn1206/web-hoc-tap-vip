# User Data Preservation & Isolation Report

- **Generated (UTC)**: `2026-12-05T06:03:57.919300+00:00`
- **Overall Result**: `PASS`

## Cryptographic Byte/Hash Preservation Across Cleanup & Restart

| User | Tables Seeded (`counts`) | SHA-256 Before Cleanup | SHA-256 After Cleanup & DB Restart | Match |
|---|---|---|---|---|
| User A (`u_alice`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `2db6431dd5df9efe82c9cbb1e5ac7a2fe72d51bf141be6ee172a6c5e7ced395e` | `2db6431dd5df9efe82c9cbb1e5ac7a2fe72d51bf141be6ee172a6c5e7ced395e` | `True` |
| User B (`u_bob`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `d37b4e4c995e44085effac95c5636fbe8b4336e7f4c01bf3ac6cac0b392e8649` | `d37b4e4c995e44085effac95c5636fbe8b4336e7f4c01bf3ac6cac0b392e8649` | `True` |

## RBAC & Cross-User Isolation Verification

- **Unauthenticated / Guest on `/api/admin/storage-care/*`**: `401` across all 4 endpoints (`PASS`)
- **Learners (User A & User B) on `/api/admin/storage-care/*`**: `403` across all 4 endpoints (`PASS`)
- **Admin on `/api/admin/storage-care/*`**: `200` across all 4 endpoints (`PASS`)
- **Learner Settings Sanitization (`sanitize_learner_settings_payload`)**: Stripped `ai_provider`, `ollama_url`, `storage_provider`, `role` (`PASS`)
