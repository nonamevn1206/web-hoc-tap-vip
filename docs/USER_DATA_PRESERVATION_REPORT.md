# User Data Preservation & Isolation Report

- **Generated (UTC)**: `2026-12-06T15:07:52.682999+00:00`
- **Overall Result**: `PASS`

## Cryptographic Byte/Hash Preservation Across Cleanup & Restart

| User | Tables Seeded (`counts`) | SHA-256 Before Cleanup | SHA-256 After Cleanup & DB Restart | Match |
|---|---|---|---|---|
| User A (`u_alice`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `edae954b20317b75d4194230024ac7e433f7c29b3d56fd0af6c35b619fc0b4b9` | `edae954b20317b75d4194230024ac7e433f7c29b3d56fd0af6c35b619fc0b4b9` | `True` |
| User B (`u_bob`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `c0a9daca03b26633ee9255f8b3cffda49e067a8454f83cabccd705ca8cc78c9e` | `c0a9daca03b26633ee9255f8b3cffda49e067a8454f83cabccd705ca8cc78c9e` | `True` |

## RBAC & Cross-User Isolation Verification

- **Unauthenticated / Guest on `/api/admin/storage-care/*`**: `401` across all 4 endpoints (`PASS`)
- **Learners (User A & User B) on `/api/admin/storage-care/*`**: `403` across all 4 endpoints (`PASS`)
- **Admin on `/api/admin/storage-care/*`**: `200` across all 4 endpoints (`PASS`)
- **Learner Settings Sanitization (`sanitize_learner_settings_payload`)**: Stripped `ai_provider`, `ollama_url`, `storage_provider`, `role` (`PASS`)
