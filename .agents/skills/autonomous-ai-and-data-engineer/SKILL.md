---
name: autonomous-ai-and-data-engineer
description: Engineer multi-threaded Python data harvesters, SQLite WAL+FTS5 databases (261k+ vocabulary + 200+ Q&As), yt-dlp/edge-tts media pipelines, and zero-mock local LLM/RAG APIs on drive E:/ with strict token protection.
---

# Autonomous AI & Data Engineer

Replace toy mock arrays and chat-bloat data dumps with high-throughput Python harvesters, SQLite WAL + FTS5 databases on `E:/`, `yt-dlp` / `edge-tts` media pipelines, and resilient local LLM/RAG APIs.

## 1. Token Shield & Drive E:/ Storage Hygiene

### Keep Heavy Assets Out of Context & Git
- Anchor all SQLite databases, raw datasets, CSV/JSONL corpora, audio caches (`.mp3`, `.wav`), `.vtt` transcripts, and `.log` files strictly on `E:/` (e.g., `E:/OmniEnglish_AI/data/`).
- Enforce `.gitignore`, `.antigravityignore`, and `.geminiignore` blocking:
  - `*.db*`, `*.sqlite*`, `*.csv`, `*.jsonl`, `*.mp3`, `*.wav`, `*.vtt`, `*.log`
  - `__pycache__/`, `node_modules/`, `.venv/`, `audio_cache/`, `data/audio_cache/`, `raw_data/`
- **Strict Anti-Bloat Rule:** Never print large JSON or vocabulary arrays inside chat responses; write automated Python harvesters/seeders and execute them in terminal.

### Windows UTF-8 Safety
- Every Python entry script and harvester running on Windows must execute `sys.stdout.reconfigure(encoding="utf-8")` and `sys.stderr.reconfigure(encoding="utf-8")` at startup.
- Always pass `encoding="utf-8"` to `open(...)` and `Path.read_text()` / `Path.write_text()` so Vietnamese diacritics and IPA characters never trigger `cp1252` `UnicodeEncodeError`.

## 2. Multi-Threaded Harvesters & Media Pipelines

### Concurrent Ingestion (`ThreadPoolExecutor` + Backoff)
- Use `concurrent.futures.ThreadPoolExecutor(max_workers=8..16)` with explicit HTTP/subprocess timeouts, bounded retries, jittered backoff, and per-task exception isolation so one dead link never aborts a 2,000-item crawl.
- Deduplicate normalized IDs (`video_id`, `(word, pos)`) before writing and print concise milestone summaries rather than noisy per-row logs.
- Use connection pooling (`httpx.Client` / `AsyncClient` with `limits` and `timeout`) instead of spawning unclosed sockets inside loops.

### YouTube (`yt-dlp`, `youtube-transcript-api`) & Neural Audio (`edge-tts`)
- Index large YouTube playlists and channels rapidly using `yt_dlp.YoutubeDL({"extract_flat": True, "playlistend": 120, "quiet": True})` without downloading heavy video files.
- Hydrate real timestamped captions via `youtube_transcript_api` with `yt-dlp` subtitle/VTT extraction fallback and store ordered segments in `video_segments`.
- Synthesize neural UK/US speech (`edge-tts`: `en-US-AriaNeural`, `en-GB-SoniaNeural`, `-35%` slow syllable rate) into `data/audio_cache/{sha256}.mp3`.
- Write cached audio atomically (`temp_path` -> `os.replace(temp_path, final_path)`) so concurrent requests never serve corrupted half-written MP3 files.
- Cache Tier 1 human dictionary MP3s (`api.dictionaryapi.dev`) locally before falling back to Tier 2 `edge-tts` synthesis.

## 3. SQLite WAL + FTS5 Architecture & Sub-50ms Search

### Production SQLite Pragmas & Idempotent Schema
- Configure every connection with:
  - `PRAGMA journal_mode=WAL;`
  - `PRAGMA synchronous=NORMAL;`
  - `PRAGMA foreign_keys=ON;`
  - `PRAGMA busy_timeout=5000;`
- Pair primary lexical tables (`vocab`) with `CREATE VIRTUAL TABLE IF NOT EXISTS vocab_fts USING fts5(..., content='vocab', content_rowid='id')` plus `AFTER INSERT/DELETE/UPDATE` triggers.
- Run `INSERT INTO vocab_fts(vocab_fts) VALUES('rebuild')` after bulk imports for optimal FTS5 B-tree compaction.
- Make all seeders strictly idempotent using `executemany(...)` inside explicit transactions and `ON CONFLICT(...) DO UPDATE`.
- Add targeted composite/single-column B-tree indexes on high-cardinality filter columns (`videos(tags)`, `videos(cefr)`, `srs_cards(next_review_date)`, `study_activity(study_date)`).

### Safe FTS5 Query Sanitization & Read Endpoints
- Sanitize every user search string (`build_fts_query`) by stripping special FTS5 operators (`"`, `*`, `-`, `:`, stray `AND/OR/NOT`) and wrapping safe prefix tokens (`token*`) so arbitrary punctuation never throws `sqlite3.OperationalError`.
- Keep `/api/search` latency `< 50 ms` across 261k+ rows by returning paginated slices (`LIMIT`/`OFFSET`) and prioritizing exact/prefix matches first.
- Use `PRAGMA query_only = ON;` or dedicated read-only helpers on public search/analytics connections.

## 4. Hybrid Local LLM / Cloud Router & Zero-Mock RAG

### Multi-Provider AI Router with 0ms Offline Fallback
- Support local Ollama (`http://localhost:11434`, 4 GB VRAM models: `qwen2.5:3b`, `qwen3`, `deepseek-r1`), OpenAI-compatible APIs (Groq, OpenRouter), and Gemini using async `httpx` with strict timeouts.
- Pair external LLM providers with a **deterministic 0ms offline NLP/rubric engine** so IELTS/Speaking scoring, grammar error detection, and RAG lookups work reliably offline or without API keys.
- Never hardcode API keys in committed source files; read keys from `app_settings` or gitignored `.env` files.
- Keep prompts compact and structured (JSON schema output) to minimize token consumption and latency.

## 5. Mandatory Data & API Verification

1. **Exact Database Row Assertions:**
   - After executing any harvester/seeder, run SQL checks confirming exact `COUNT(*)` across `vocab`, `vocab_fts`, `ipa_phonemes`, `videos`, `video_segments`, `grammar_modules`, `skill_tracks`, and `exam_sets`.
   - Assert zero empty mock placeholders or broken foreign keys (`PRAGMA foreign_key_check;`).
2. **Live Endpoint & Media Verification:**
   - Test endpoints via FastAPI `TestClient` or live `uvicorn` HTTP calls after the final edit:
     - `/api/search` returns real rows in `< 50 ms`.
     - `/api/audio/tts` and `/api/audio/word/{word}` return HTTP 200 with `Content-Type: audio/mpeg` and valid non-empty MP3 bytes.
     - `/api/srs/*`, `/api/tracks`, `/api/exams`, and `/api/ai/evaluate` persist and return verified SQLite state.

## 6. Reference SQLite FTS5 & Atomic Audio Cache Patterns

```python
import os
import re
import sqlite3
import tempfile
from pathlib import Path

def build_fts_query(raw: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_']+", raw.strip())
    if not tokens:
        return ""
    return " ".join(f"{t}*" for t in tokens[:6])

def open_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

def write_bytes_atomic(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
```

### Data & Pipeline Release Checklist
- [ ] Token Shield blocks `*.db*`, `*.mp3`, `*.wav`, `*.vtt`, `*.csv`, `*.jsonl`, `*.log`, `audio_cache/` in all `*ignore` files.
- [ ] Windows UTF-8 (`sys.stdout.reconfigure(encoding="utf-8")`) active in all scripts.
- [ ] Seeders are idempotent (`ON CONFLICT DO UPDATE`) and rebuild `vocab_fts`.
- [ ] Exact row counts and live FastAPI endpoints verified in terminal after final edit.
