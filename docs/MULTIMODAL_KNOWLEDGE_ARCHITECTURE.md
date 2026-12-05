# Zopalish ULTRA — Multimodal Knowledge & Offline Architecture

1. **Forensic Real Media Pipeline (`scripts/audit_and_repair_media_semantics.py`, `backend/real_media_routes.py`):**
   - Queries Wikimedia Commons API (`categories|imageinfo`) across all wildlife, dolphin, and environment audio clips.
   - Quarantines music/songs/speech/Spoken Wikipedia/ringtones/wrong-species (`audio_verification_status=quarantined_semantic_mismatch`, `audio_url=''`) and trims verified audio via `ffmpeg-static` RMS envelope + EBU R128 `loudnorm`.
2. **Autonomous Knowledge Engine (`backend/knowledge_engine.py`):**
   - 15-state durable SQLite queue with `idempotency_key`, `checkpoint_json`, `lease_expires_at`, and zero-duplicate crash recovery.
   - Safe multi-format parser (anti-zip-slip `.zip`, `.docx`, `.srt`, `.vtt`, `.lrc`, `.html`, `.json`, `.csv`, `.md`, `.txt`) + prompt-injection neutralization + FTS5/BM25 RAG search.
3. **Exam Blueprint Engine (`backend/exam_blueprint_engine.py`):**
   - 11 official specs (`IELTS_AC`..`PLACEMENT`), 3 generation modes, and answer-independent SHA-256/Jaccard deduplication.
4. **Offline Learning Packs (`backend/offline_pack_engine.py`):**
   - 17 SHA-256 verified offline packs + local exam assembler (`Luyện tập tổng hợp ngoại tuyến (Assembled Local Practice)`) with honest `youtube_embeds_online_only=true`.
