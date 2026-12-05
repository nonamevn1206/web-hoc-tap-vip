# User Data Preservation & Isolation Report

- **Generated (UTC)**: `2026-12-05T08:15:37.063741+00:00`
- **Overall Result**: `PASS`

## Cryptographic Byte/Hash Preservation Across Cleanup & Restart

| User | Tables Seeded (`counts`) | SHA-256 Before Cleanup | SHA-256 After Cleanup & DB Restart | Match |
|---|---|---|---|---|
| User A (`u_alice`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `f4f4a48eb90405bca1f271d941d217823f6ecf70630465829247e2efab1388af` | `f4f4a48eb90405bca1f271d941d217823f6ecf70630465829247e2efab1388af` | `True` |
| User B (`u_bob`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `608f1c832f535c616c2b7b3e970ed382e88c3b99b9b502dd62415c7a85b8bee9` | `608f1c832f535c616c2b7b3e970ed382e88c3b99b9b502dd62415c7a85b8bee9` | `True` |

## RBAC & Cross-User Isolation Verification

- **Unauthenticated / Guest on `/api/admin/storage-care/*`**: `401` across all 4 endpoints (`PASS`)
- **Learners (User A & User B) on `/api/admin/storage-care/*`**: `403` across all 4 endpoints (`PASS`)
- **Admin on `/api/admin/storage-care/*`**: `200` across all 4 endpoints (`PASS`)
- **Learner Settings Sanitization (`sanitize_learner_settings_payload`)**: Stripped `ai_provider`, `ollama_url`, `storage_provider`, `role` (`PASS`)
