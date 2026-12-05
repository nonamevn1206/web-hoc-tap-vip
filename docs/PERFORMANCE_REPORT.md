# Zopalish V5.6 — Measured Performance Report

- **Date:** `2026-12-04` · **Host:** Windows (`AMD64` / Python `3.14.7`) · **Target:** `http://127.0.0.1:8089`
- **Method:** 1 cold first-session request + 15 sequential warm requests per endpoint (`urllib` local loopback, zero fabricated numbers).

| Endpoint | Cold (ms) | Warm p50 (ms) | Warm p95 (ms) | Warm Max (ms) |
|---|---:|---:|---:|---:|
| `GET /health` | 22.46 | 15.12 | 20.27 | 28.48 |
| `GET /api/dashboard` | 97.6 | 82.31 | 87.88 | 93.13 |
| `GET /api/search?q=schedule` | 24.32 | 21.12 | 31.53 | 32.67 |
| `GET /api/exams?limit=40` | 618.13 | 584.63 | 624.05 | 627.74 |
| `GET /api/music/tracks` | 29.64 | 19.66 | 32.59 | 33.43 |
| `GET /api/audio/word/schedule?accent=UK` | 5.63 | 17.07 | 24.69 | 30.54 |
