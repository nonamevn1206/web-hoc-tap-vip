# Cloud Cost Report

- **Generated (UTC)**: `2026-12-05T06:04:02.699026+00:00`
- **Deployment Target**: Render Free Web Service (`plan: free`)

## Cost Breakdown ($0/month Baseline Architecture)

| Component | Provider / Mechanism | Paid Add-On Needed? | Notes |
|---|---|---|---|
| Web Backend & Static SPA | Render Web Service (`free`) | No (`$0`) | Single FastAPI + built SPA bundle |
| Scheduled Storage Cleanup | `auto_storage_care.py` (`startup` + low-frequency `activity_catchup`) | **No (`$0`)** | Eliminates Render Cron `$1+/mo` per job |
| User & Admin Database | Turso Free Tier / Local SQLite fallback | No (`$0`) | Adapter switches cleanly via env |
| Cloud LLM Providers | `groq` / `openrouter` / `gemini` / `hf` + `deterministic_fallback` | Optional API usage | Free tiers supported; graceful deterministic fallback when unconfigured |
| Browser & Android Storage Care | Client-side `storageCare.ts` & `StorageCareManager.kt` | **No (`$0`)** | Runs locally on user device with zero cloud egress |
