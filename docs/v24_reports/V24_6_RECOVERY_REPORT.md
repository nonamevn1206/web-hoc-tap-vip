# ZOPALISH V24.6 — UNIFIED RECOVERY, ZOPACRAWL, ZOPASPEECH & ZOPAGAMEHUB REPORT

- **Release Tag:** `ZOPALISH-V24.6-20261207` (`build_id: "ZOPALISH-V24.6-20261207-unified"`)
- **Service URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **OWNER_ACCEPTED:** `0`

---

## 1. Emergency Swarm Recovery & Pre-Existing V24.3 Verification
- Recovered and preserved all workspace deliverables from the 3 V24.3 workers (`media-ui-admin`, `zopacrawl-ai`, `perf-ocr-exams-db`), closed them cleanly without restarting from scratch, and fixed a cross-event-loop `asyncio.Lock` / `aiosqlite` close issue in `backend/auto_storage_care.py` (`_get_maintenance_lock`) and `scripts/test_v24_3_exams_storage_classroom.py`.
- Repaired all **13 unquarantined Listening exams** missing playable audio (`omni_english.db` `id=143..151, 164, 175..177`, leaving `id=376` quarantined) via `scripts/repair_v24_3_listening_and_exams.py`: **`0` unquarantined missing-audio Listening exams** across all 3 exam DBs (`omni_english.db` `37`, `ultra_exam_bank.sqlite` `124`, `aptis_practice.sqlite` `3`).

---

## 2. ZopaCrawl Engine & Autonomous AI Self-Learning (`E:\Zopalish_ULTRA\ZopaCrawl`, `backend/zopacrawl_integration.py`)
- Extracted `ZopaCrawl_v0.1.0_Starter.zip` (`18e05f527296dfa1f4df04df69119587afc488a759ebd5edcecf26742eedaa1d`), fixed `WinError 32` unclosed SQLite connections in `Store.connect()`, and expanded it into a full free, self-owned WaterCrawl alternative (zero WaterCrawl Cloud / paid crawler keys):
  - SSRF/DNS-pinning/TLS/robots/`1 MiB` body-cap, full request budget tracking (robots + redirects + retries), `Retry-After`/`429`/`503` backoff, distributed host throttling (`>= 1.5s`), prompt-injection neutralization (`core.py`, `store.py`).
  - XML Sitemap/Index & RSS/Atom parser (XXE blocked) + Wikimedia OpenSearch catalog discovery (`discovery.py`).
  - HTML-to-Markdown & structured JSON + PDF (`pypdf`) + DOCX (`python-docx`) + OCR extraction (`extractors.py`), optional policy-gated JS rendering (`js_render.py`).
  - Exact SHA-256 + shingle/cosine semantic dedup, pure-Python BM25 semantic search, Source Quality Scoring (0–100), explicit license verification (mixed/free sites stay `metadata_only` unless reviewed), and SQLite Knowledge Graph (`kg_entities`, `kg_edges`, `semantic.py`).
  - Python SDK (`ZopaCrawlClient`, `sdk.py`) and stdlib JSON-RPC 2.0 MCP Server (`mcp_server.py`).
- **Turso Adapter & Active-User Runtime:** `TursoZopaCrawlStore` with atomic lease CAS + monotonic `fencing_token`, crash recovery, 30s-throttled presence (`ttl=90s`, zero PII, zero fake keep-alive pings), real Resource Guard (`rss_watermark`, `latency_circuit_open`, `disk_low`, `foreground_busy`), autonomous `run_autonomous_gap_cycle()` (`exam_publishing_gate` + audio/dedup guard + rollback + `ZOPACRAWL_SOURCE_MANIFEST.json`), and Linear-styled Admin ZopaCrawl Dashboard in `AdminConsolePage.tsx` (lazy-loaded on `#admin` only).
- **Standalone Private GitHub Repo Check (`nonamevn1206/ZopaCrawl`):** `BLOCKED` — `gh` CLI and `GITHUB_TOKEN` are absent in this non-interactive environment; `E:\Zopalish_ULTRA\ZopaCrawl\` is cleanly vendored/standalone-ready (`pyproject.toml`, `README.md`, `LICENSE`, `.github/workflows/ci.yml`, `33/33` unit tests PASS).

---

## 3. ZopaSpeech Real Media Engine & Fake Transcript Eradication (`E:\Zopalish_ULTRA\ZopaSpeech`, `backend/zopaspeech_engine.py`)
- **Removed Fake Placeholders:** Deleted the hardcoded 1-sentence `"Listening to {title}..."` placeholder + `[:40]` cap + fake `idx * 10 + 4` timing from `/api/music/import` (`backend/server.py`) and removed the Tier 5 LLM hallucinated sentence generator from `backend/auto_subtitle_ai.py`.
- **Built `ZopaSpeech`:**
  - `parsers.py`: Real SRT, VTT (with inline word timings), LRC, JSON/`json3`, and TXT parsing; rejects placeholder phrases (`422`) and keeps untimed plain text as `UNTIMED_TEXT` (`has_timestamps=false`).
  - `asr.py` & `classifier.py`: Full multi-hour caption extraction (`yt-dlp` `json3`/`vtt` preserving word `tOffsetMs`, `youtube-transcript-api`, optional `faster-whisper` INT8 / Groq Whisper), sentence segmentation by punctuation/pause, CEFR estimation, and exercise generation gated strictly on `READY`/`PARTIAL_READY` transcripts; unavailable videos report `UNAVAILABLE_PLAY_ONLY` honestly.
  - `jobs.py`: Durable SQLite chunked queue (`zopaspeech_jobs`, `zopaspeech_chunks`) for multi-hour (89+ min) media supporting checkpoint/resume, `PARTIAL_READY` streaming, processed-second tracking, and SHA-256 cache reuse.
  - `pronunciation.py`: Real `en-GB` (`en-GB-SoniaNeural`) / `en-US` (`en-US-JennyNeural`) TTS voices (`voice_source="tts"`), deterministic IPA summary & alignment scoring (zero random scores).
- **Frontend & DB Audit:** `audit_and_quarantine_fake_media.py` verified `omni_english.db` (`2,950` videos, `42` with real transcripts, `0` stored placeholders; `90/90` valid music tracks). Added direct `.srt`/`.vtt`/`.lrc`/`.json` upload to `VideoPodcastPage.tsx` and truthful unavailable-caption handling in `MusicStudioPage.tsx`.

---

## 4. ZopaGameHub Real Open-Source Games (`frontend_next/public/games/`, `SandboxedGameHost.tsx`, `zopagamehub_routes.py`)
- Tested untouched upstream repositories in headless Chrome first, then packaged cleanly with full attribution (`GAME_LICENSE_MANIFEST.json`):
  1. **Neverwell Moor** (`https://github.com/blipjoy/nm-prototype`, commit `99e23cd262d252d7a97b1a52e11c9207ca2bccaf`, MIT / CC-BY-SA-3.0, 123 files): Top-down Pixel RPG World with village, bridge, forest, cave, combat, NPCs, and Tiled `.tmx` maps.
  2. **Gothicvania Cemetery** (`https://github.com/humancto/legacy-games`, commit `ff95c98fdbb262d24804dd6e647582d978e98d89d`, MIT + Ansimuz CC0 art, 28 files): Side-scrolling 2D Pixel Action Platformer with melee sword combat, enemies, moonlit parallax clouds, and 3 stages.
- Connected both games via origin-checked `zopa-game-bridge.js` + `SandboxedGameHost.tsx` + `backend/zopagamehub_routes.py` (`/api/v24/gamehub/{catalog,state,event}`) with **English Inside Gameplay** adaptive CEFR story quests, IPA vocabulary cards, one-click TTS + SRS save, and Cloud XP/Relic persistence (`0 -> 30 XP` verified in Chrome).
- **Old Dolphin Mascot:** Permanently removed (`GET /assets/zopa/glb/Dolphin.glb` -> **`404`**; CC0 1.0 `RobotExpressive.glb` -> **`200 OK`, `463,988 B`**).

---

## 5. Before vs After Performance (`docs/v24_reports/V24_3_BASELINE.json` vs `V24_6_PERF_REPORT.json`)

| Metric | Target | Baseline / Idle | V24.6 Measured (Chrome + Uvicorn) |
|---|---|---:|---:|
| Initial JS gzip (`dist/index.html`) | `<= 256,000 B` | `147,010 B` | **`146,999 B`** (`0` heavy preloads on `#home`) |
| Desktop `1440x900` FCP / LCP / CLS | `LCP <= 2500ms, CLS <= 0.1` | `1968 ms` / `1968 ms` | **`892 ms` / `1336 ms` / `0.0737`** |
| Mobile `390x844` overflow | `0px` | `0px` | **`0px`** |
| Cached route transitions (`p95`) | `<= 300ms` | `39.45 ms p50` | **`93.33 ms`** |
| `GET /api/exams?exam_type=IELTS&page=1&page_size=24` | `p95 <= 500ms` | Idle `48.23ms / 64.52ms` *(Live baseline `503.75ms / 580.75ms`)* | **Under ZopaCrawl tick: `49.56ms p50 (+2.76%) / 59.67ms p95 (-7.52%)`** |
| `GET /api/v17/cefr/matrix` | `p95 <= 500ms` | Idle `15.52ms / 17.58ms` | **Under tick: `12.31ms p50 / 19.41ms p95`** |
| `GET /api/music/tracks` | `p95 <= 500ms` | Idle `15.81ms / 17.14ms` | **Under tick: `15.69ms p50 / 26.51ms p95`** |
| Audio TTS (`UK`) & Listening (`id=143`) | `<= 250ms` | N/A | **`12.83 ms`** / **`21.80 ms`** |
| Service Worker cache | `zopalish-root-v24-6` | `zopalish-root-v24-2` | **`zopalish-root-v24-6`** |

---

## 6. Verification Gates Passed Locally
- `compileall -q -f backend ZopaCrawl/zopacrawl ZopaSpeech/zopaspeech`: exit `0`
- 6-DB `PRAGMA integrity_check`: `6/6 ok`
- `scripts/scan_repo_secrets_and_rights.py`: `0` working-tree/history secrets, `0` PII emails, `0` forbidden files
- `scripts/check_frontend_budget.py`: `ok: true` (`146,999 B` gzip, `10` verified required assets, `0` `Dolphin.glb`)
- `ZopaCrawl/tests`: `33/33` PASS; `ZopaSpeech/tests`: `4/4` PASS
- Integration/regression suites: `test_v24_3_zopacrawl.py`, `test_v24_3_exams_storage_classroom.py`, `test_v24_6_zopaspeech.py`, `test_v24_6_gamehub.py`, `test_v16_music_sync.py`, `eval_ai_tutor_v16.py`, `test_v17_cefr_and_ai_v3.py`, `test_v17_smart_classroom.py`, `test_v24_ai_storage.py`, `test_v24_classroom_game.py`, `test_v24_2_ocr_exams_perf.py`, `test_v24_2_games.py`, `test_storage_care_preservation.py`, `test_unified_master_e2e.py`, and `qa_v24_6_acceptance.py` — ALL PASS exit `0`.
