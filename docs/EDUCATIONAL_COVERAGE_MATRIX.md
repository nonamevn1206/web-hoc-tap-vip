# ZOPALISH V5.6 — EDUCATIONAL COVERAGE MATRIX (HONEST OBSERVED AUDIT)

Generated: `2026-12-04T12:48:22.071847+00:00` by `scripts/audit_v56_educational_and_exams.py` (strictly read-only DB inspection).

## 1. Curriculum, Grammar, Writing, Stories & Game Content (`ultra_curriculum.sqlite` & `omni_english.db`)

| Module | Exact Table / Source | Observed Count | Verified / Unique Breakdown | Notes |
|---|---|---:|---|---|
| Preschool–Grade 12 Verified Overlay | `k12_verified_units` | `190` | Grade 0–12 (`13` stage packs, `4` semester packs) | Clean verified K12 overlay |
| Base K12 Units | `k12_units` | `104` | Base syllabus rows | Paired with `k12_verified_units` |
| CEFR Grammar (Pre-A1..C2) | `grammar_lessons` / `grammar_drills` | `60` / `480` | `60` lessons, `480` drills | 8 drills per lesson |
| Writing Academy | `writing_academy_lessons` / `writing_academy_exercises` | `36` / `300` | `36` lessons, `300` exercises | DB ground-truth wired to `/api/writing/batch-grade` |
| Sentence Transformations | `sentence_transformations` | `1064` | **`924` unique prompts** (`904` unique answer sets) | Honest finding: `140` rows are repeated `st-v42-*` entries |
| Knowledge & ESP | `knowledge_topics` | `12` | `12` domain routes | Reading, vocab, quiz, writing prompts |
| Verified Illustrated Stories | `v5_verified_stories` | `12` | `12/12` `/assets/v53-art/story_*.jpg` on disk | Legacy `storybooks` has `62` rows (including `id=136` *Walden*, `cover_emoji=🌲`, not in `v5_verified_stories`) |
| Game World Assets | `v5_game_sentences` / quests / scenarios | `124` / `4` / `4` | Pure English game sentences + RPG quests + branching dialogues | Backed by 60fps HTML5 Canvas |

## 2. Bilingual Vocabulary & Vietnamese Overlay (`omni_english.db` + `vocab_vi_overlay.sqlite`)

| Metric | Exact Count | Status |
|---|---:|---|
| Total `omni_english.db.vocab` rows | `261,470` | Base lexicon |
| Base rows with non-empty `meaning_vi` | `101,131` | Base Vietnamese meanings |
| Overlay `human_curated` (`verified=1`) | `89` | Manually curated repairs |
| Overlay `open_dict_auto` (`verified=1`) | `543` | Open-licensed dictionary import |
| Overlay `morphological_lemma_auto` (`verified=1`) | `51,921` | Verified inflectional lemma mapping |
| Overlay `morphological_draft` (`verified=0`) | `4,535` | Unverified prefix/derivation drafts (NOT counted as verified) |
| Effective Verified Mapped (Base ∪ Verified Overlay) | `153,662` | Combined verified coverage |
| **Unmapped Remaining (excluding `verified=0` drafts)** | **`107,808`** | Honest remaining gap (`103,273` if drafts counted) |
| Audit Flags (`vocab_vi_audit_flags`) | `33` | `{'non_lexical_or_code': 7, 'proper_noun_or_abbrev': 26}` |

## 3. Exam System Coverage vs V5.0 Targets (`omni_english.db` + `ultra_exam_bank.sqlite` + `aptis_practice.sqlite`)

| Exam System | V5.0 Target | Active Total | Complete Full-Length (`full_exam`) | Verified Skill Components | Drills / Starter (`part_drill`) | Quarantined / Excluded | Honest Gap vs V5.0 Target |
|---|---|---:|---:|---:|---:|---:|---|
| **IELTS** | `250` papers | `203` | `15` | `74` | `114` | `130` (`v41_template`) | `235` full-length papers (`47` vs active total) |
| **TOEIC** | `250` L&R + S&W | `126` | `15` | `75` (incl. `15` S&W) | `36` | `200` (`v41_template`) + `18` `omni` | `235` full-length papers (`124` vs active total) |
| **APTIS** | `250` sets | `171` | `0` (34×5-skill suites) | `171` | `0` | `250` (`v41_template`) + `40` `omni` | `79` component sets (`216` vs 5-skill suites) |
| **Cambridge A2 Key** | `>= 50` sets | `41` (`78` all Cambridge) | `10` | `31` | `0` | `54` (`v41_template`, all Cambridge) | `9` sets (`40` vs `full_exam`) |
| **SCHOOL** | Supplemental | `108` | `0` | `0` | `108` | `0` | N/A |
| **Merged Total** | — | **`686`** | **`40`** | **`388`** | **`258`** | **`692`** | — |

## 4. Resource Registry & Lawful Permission Boundaries (`resource_registry.sqlite`)

All `9` owner-supplied Google Drive collections (`SRC-01`..`SRC-09`) plus `LOCAL-AUDIO-STAGING` (`1847` total cataloged items) are strictly **metadata-only** (`rights_unverified`, `publication_eligible = 0`, zero copyrighted files redistributed, zero personal student data).

| Source ID | Title | Attribution / Creator | License | Discovery Status | Items | Publication Eligible |
|---|---|---|---|---|---:|---:|
| `LOCAL-AUDIO-STAGING` | Local Private Audio Staging (Basic IELTS Listening, IELTS 19, Listening Strategies) | Private staging only — no redistribution rights | `rights_unverified` | `verified_private_staging` | `130` | `0` |
| `SRC-01` | Great Writing Foundation to Level 5 | Owner-supplied Google Drive reference | `rights_unverified` | `discovered_public_metadata` | `28` | `0` |
| `SRC-02` | General English Educational Library | Owner-supplied Google Drive reference | `rights_unverified` | `discovered_public_metadata` | `1380` | `0` |
| `SRC-03` | 1000 CÂU VIẾT LẠI CÂU CHUYÊN ANH B1+/B2.pdf | Owner-supplied Google Drive reference | `rights_unverified` | `discovered_public_metadata` | `1` | `0` |
| `SRC-04` | Grade 2 Semester 1 (Primary English) | Teacher Trần Đức Lâm (owner-supplied attribution) | `rights_unverified` | `discovered_public_metadata` | `40` | `0` |
| `SRC-05` | Grade 3 Semester 1 (Primary English) | Teacher Trần Đức Lâm (owner-supplied attribution) | `rights_unverified` | `discovered_public_metadata` | `42` | `0` |
| `SRC-06` | Grade 4 Semester 1 (Primary English) | Teacher Trần Đức Lâm (owner-supplied attribution) | `rights_unverified` | `discovered_public_metadata` | `35` | `0` |
| `SRC-07` | Grade 5 Semester 1 (Primary English) | Teacher Trần Đức Lâm (owner-supplied attribution) | `rights_unverified` | `discovered_public_metadata` | `40` | `0` |
| `SRC-08` | DK Knowledge English Collection | Owner-supplied Google Drive reference | `rights_unverified` | `discovered_public_metadata` | `12` | `0` |
| `SRC-09` | Cambridge A2 Key / KET Collection | Owner-supplied Google Drive reference | `rights_unverified` | `discovered_public_metadata` | `139` | `0` |
