# Cloud Independence Report

- **Generated (UTC)**: `2026-12-05T06:04:02.699026+00:00`
- **Files Scanned**: `120` (`backend/`, `frontend_next/src/`, `android_app/`)
- **Owned Runtime Direct Local Violations**: `0`
- **Render Runtime Verification (`HOST_PLATFORM=render`)**: `PASS`

## Area Breakdown

| Area | Files Scanned | Guarded / Security Checks / Comments | Unclassified Direct Matches |
|---|---:|---:|---:|
| `backend/` | 49 | 14 | 20 |
| `frontend_next/src/` | 47 | 6 | 4 |
| `android_app/` | 24 | 1 | 4 |
| **Total** | **120** | **21** | **28** |

## Render Isolation Proof (`HOST_PLATFORM=render`)

- `ai_engine._is_local_ollama_allowed()` (even with `ZOPALISH_ALLOW_LOCAL_OLLAMA=true`): `False` (Blocked = `True`)
- `admin_console_routes._is_trusted_local_dev_ollama()`: `False` (Blocked = `True`)
- `detect_ollama_models()` blocked: `True`
- `validate_outbound_url("http://localhost:11434")` blocked: `True`
- Missing cloud keys fallback engine: `deterministic_fallback` (`AI đám mây chưa cấu hình — dùng phản hồi học thuật chuẩn hóa cục bộ`)

## Authorized Cloud Providers

- AI Providers: `groq`, `openrouter`, `gemini`, `hf` (all via env vars / encrypted admin settings)
- Fallback: `deterministic_fallback` (`AI đám mây chưa cấu hình — dùng phản hồi học thuật chuẩn hóa cục bộ`)
- Local Ollama: strictly gated to `HOST_PLATFORM=local` AND `ZOPALISH_ALLOW_LOCAL_OLLAMA=true`
