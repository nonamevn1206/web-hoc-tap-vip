# User Data Preservation & Isolation Report

- **Generated (UTC)**: `2026-12-05T09:34:27.545261+00:00`
- **Overall Result**: `PASS`

## Cryptographic Byte/Hash Preservation Across Cleanup & Restart

| User | Tables Seeded (`counts`) | SHA-256 Before Cleanup | SHA-256 After Cleanup & DB Restart | Match |
|---|---|---|---|---|
| User A (`u_alice`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `6eda7d3183e463b62e9a6bfad041e221789d1ec2736150520dc1c65b96ad5de1` | `6eda7d3183e463b62e9a6bfad041e221789d1ec2736150520dc1c65b96ad5de1` | `True` |
| User B (`u_bob`) | `{"users": 1, "user_progress": 2, "exam_attempts": 1, "exam_sessions": 1, "user_notes": 1, "srs_cards": 1, "game_saves": 1, "app_settings": 1}` | `8bafd913f22a65171d929ae8183181caace72e9eee6b1e6fd41b79520eeaf254` | `8bafd913f22a65171d929ae8183181caace72e9eee6b1e6fd41b79520eeaf254` | `True` |

## RBAC & Cross-User Isolation Verification

- **Unauthenticated / Guest on `/api/admin/storage-care/*`**: `401` across all 4 endpoints (`PASS`)
- **Learners (User A & User B) on `/api/admin/storage-care/*`**: `403` across all 4 endpoints (`PASS`)
- **Admin on `/api/admin/storage-care/*`**: `200` across all 4 endpoints (`PASS`)
- **Learner Settings Sanitization (`sanitize_learner_settings_payload`)**: Stripped `ai_provider`, `ollama_url`, `storage_provider`, `role` (`PASS`)
