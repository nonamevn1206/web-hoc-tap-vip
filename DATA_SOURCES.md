# ZOPALISH DATA SOURCES & TRUTHFUL CONTENT INVENTORY (`17.0.0-master`)

> Checked against local SQLite databases (`E:\Zopalish_ULTRA\data\`) and live production `https://zopalish.id.vn/` on 2026-12-05.
> All counts are directly measured database totals — no synthetic percentages or claimed external datasets.

## 1. SQLite Databases Summary

| Database | Primary Scope | Key Tables & Exact Counts | Truthful Status |
|---|---|---|---|
| `omni_english.db` | Core Vocabulary, Videos, Exams, K12, Music, Stories | `vocab`: 261,470 · `vocab_fts`: 261,470 · `videos`: 2,950 · `video_segments`: 8,088 · `exam_sets`: 314 · `exam_questions`: 11,096 · `arena_questions`: 10,000 · `k12_units`: 190 · `k12_lessons`: 182 · `k12_vocab_items`: 5,620 · `k12_grammar_lessons`: 170 · `k12_questions`: 5,250 · `music_tracks`: 86 · `storybooks`: 76 · `podcasts`: 83 · `grammar_modules`: 60 · `ipa_phonemes`: 44 · `study_guides`: 66 · `roadmap_days`: 40 | **MIXED (Verified core + partial media)** |
| `ultra_curriculum.sqlite` | Preschool, Grammar Drills, Writing Academy, Verified Readers | `preschool_themes`: 32 · `preschool_lessons`: 156 · `preschool_exercises`: 1,122 · `preschool_vocab`: 564 · `preschool_stories`: 105 · `preschool_songs`: 52 · `preschool_videos`: 104 · `sentence_transformations`: 1,188 · `grammar_lessons`: 60 · `grammar_drills`: 480 · `writing_academy_lessons`: 36 · `writing_academy_exercises`: 300 · `k12_verified_units`: 190 · `v5_verified_stories`: 12 · `knowledge_topics`: 12 · `verified_video_transcripts`: 30 | **VERIFIED_CURRICULUM** |
| `knowledge_engine.sqlite` | V16 Hybrid RAG FTS5 / BM25 Index | `knowledge_chunks`: 461 · `knowledge_chunks_fts`: 461 · `knowledge_jobs`: 1 | **VERIFIED_RAG_V16** |
| `ultra_exam_bank.sqlite` | Practice Exam Sets | `exam_sets`: 1,032 | **PRACTICE_BANK (labeled practice, not official leaked exams)** |
| `aptis_practice.sqlite` | Aptis Practice Sets | `exam_sets`: 32 | **PRACTICE_BANK (simulated / original practice)** |
| `vocab_vi_overlay.sqlite` | Vietnamese Lexicon Overlay & Senses | `vocab_senses_grouped`: 173,761 · `vocab_senses_fts`: 173,761 · `vocab_vi_repairs`: 57,092 · `vocab_vi_audit_flags`: 43 | **VERIFIED_LEXICON_OVERLAY** |
| `resource_registry.sqlite` | Rights & Import Provenance Catalog | `resource_sources`: 10 · `resource_items`: 1,847 · `resource_import_runs`: 2 | **METADATA_PROVENANCE** |

## 2. Music & Karaoke Timing Breakdown (`omni_english.db.music_tracks`)

| Status Classification | Count | License / Provenance | Honest Runtime Behavior |
|---|---:|---|---|
| `VERIFIED_SYNCED` (Full-length & reference) | **5** | 4 beat-locked V16 full songs (`aurora-ocean-voyage-v16` 125s/27 lines `original_zopalish`; `scarborough-fair-full-pd` 128s/20 lines, `greensleeves-full-pd` 124s/21 lines, `amazing-grace-full-pd` 120s/16 lines `public_domain`) + 1 calibrated reference (`Perfect` 263s `verified_reference`) | Full Karaoke highlight, click-to-seek, word timing, WebAudio/Media clock lock |
| `PARTIAL` (Unverified auto-normalized or excerpt) | **81** | Legacy `auto_normalized_needs_review` (62 tracks with full draft lines, 19 tracks with 3-line `<50%` preview excerpts) | Explicit warning banner shown; auto Karaoke jumping disabled unless opened inside Calibration editor |
| `UNTIMED` | **0** | N/A | Shows lyric text only if present |

## 3. V17 Smart Classroom & CEFR Pre-A1–C2 Endpoints
- **Smart Classroom LMS (`backend/smart_classroom_v17.py`, Turso/SQLite):** adds `classroom_sessions`, `classroom_assignments`, `classroom_attendance`, `classroom_attendance_audit`, `classroom_oral_rounds`, `classroom_documents`, `classroom_exam_attempts` in `CloudUserDB.init_db()`.
- **CEFR Mastery & Certifications (`GET /api/v17/cefr/matrix`):** live DB counts across 7 bands (`PRE-A1`, `A1`, `A2`, `B1`, `B2`, `C1`, `C2`); exam practice banks report **IELTS: 333**, **TOEIC: 344**, **APTIS: 461** (`Practice / Simulated Sets`), and **CAMBRIDGE: 132** (`Cambridge Pre-A1..C2 Level Sets`) explicitly separated from official test releases.

## 4. Rights & Privacy Compliance Guardrails
- Zero copyrighted song lyrics or official leaked IELTS/TOEIC/THPTQG papers were scraped or fabricated.
- No YouTube ripping (`yt-dlp`) or circumvention libraries are used for bulk content acquisition.
- User accounts, PII, API keys, and OAuth tokens are excluded from data exports and redacted prior to outbound LLM calls.
