# Render Resource Usage Report

- **Generated (UTC)**: `2026-12-05T06:04:02.699026+00:00`
- **Render Plan (`render.yaml`)**: `free`
- **Paid Render Cron Jobs**: `0` (Zero paid cron needed; storage care uses startup + low-frequency activity catch-up)
- **Total Local SQLite Footprint (`data/*.db`)**: `91.371 MB`

## Memory & Bounded Execution Safeguards

- **Render Free Tier RAM Target**: 512 MB
- **Automatic Storage Care**:
  - Single `asyncio.Lock` prevents overlapping scans.
  - `/tmp` scan bounded to `max_files_per_run=500` and `max_seconds=2.5s`.
  - SHA-256 media scanner uses streaming `64 KB` chunks (constant memory, `max_seconds=3.0s`, dry-run default).
- **AI Engine**:
  - Uses shared `httpx.AsyncClient` connection pool (`max_connections=60`, `max_keepalive_connections=20`) with `OrderedDict` LRU cache capped at `256` entries (`1800s` TTL).
  - Zero local Ollama weights or PyTorch/transformers models loaded on Render.

## SQLite Layer Sizes Observed

| Database | Size |
|---|---:|
| `omni_english.db` | 91.371 MB |
