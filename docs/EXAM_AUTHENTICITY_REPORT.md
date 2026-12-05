# ZOPALISH V5.6 — EXAM AUTHENTICITY & MEDIA INTEGRITY REPORT

Generated: `2026-12-04T12:48:22.071847+00:00` by `scripts/audit_v56_educational_and_exams.py` (strictly read-only DB inspection).

## 1. Raw Database Inventory vs Active Merged Catalog

- **`data/omni_english.db`**: `314` raw `exam_sets` rows (`58` excluded by `_available_exam_sql`: `{'APTIS': 40, 'TOEIC': 18}`, including `11` Part 1 duplicate sets `144–151, 367, 368, 376` in `content_quarantine`, `17` legacy IDs `178–181, 216–220, 367–370, 376–379`, and `40` legacy `APTIS` rows).
- **`data/ultra_exam_bank.sqlite`**: `1032` total rows = **`398`** `review_state='verified'` + **`634`** `quarantined_v41_template` (`APTIS=250`, `TOEIC=200`, `IELTS=130`, `CAMBRIDGE=54`).
- **`data/aptis_practice.sqlite`**: `32` verified override/practice rows (`APTIS=6`, `CAMBRIDGE=3`, `IELTS=18`, `TOEIC=5`).
- **Active Merged Catalog (`_available_exam_sql`)**: **`686`** active sets.

## 2. Honest Completeness Breakdown (No Count Inflation)

- **Complete Full-Length Mocks (`completeness_tier='full_exam'`)**: **`40`** sets (`IELTS=15`, `TOEIC=15`, `CAMBRIDGE A2 Key=10`, `APTIS=0` single-row full exams — Aptis is delivered as `34` complete 5-skill suites = `171` components). Note honestly that `full_exam` rows are representative multi-skill papers (`14–26` structured items, `100–145` min timers), not 200-question TOEIC L&R or 80-question IELTS L+R item dumps.
- **Verified Skill Components (`skill_component` / `component`)**: **`388`** sets.
- **Drills & Starter Sets (`part_drill`)**: **`258`** sets (`IELTS=114`, `TOEIC=36`, `SCHOOL=108`).

## 3. TOEIC Part 1 & Part 2 Media Integrity Audit

| Check | Observed Value | Status |
|---|---:|---|
| Active TOEIC Part 1 questions audited | `143` | Observed |
| Within-exam Part 1 duplicate photos (all 3 DBs) | **`0`** | **PASS (0 duplicates)** |
| `omni_english.db` Part 1 unique photos / total refs / cross-exam reuse | `28` / `28` / **`0`** | **PASS (0 cross-exam reuse)** |
| `ultra_exam_bank.sqlite` Part 1 unique photos / total refs / cross-exam reuse | `41` / `115` / **`33`** | **HONEST PARTIAL** (`41` photos cycled across `50` sets; needs `74+` unique CC0 photos for 0 cross-exam reuse) |
| Active TOEIC Part 2 questions audited | `235` | Observed |
| TOEIC Part 2 questions with `image` / `image_url` | **`0`** | **PASS (Part 2 zero-photo rule enforced)** |

## 4. Strict Exam Mode & Transcript Suppression Verification

- **Next.js `ListeningRoom.tsx` defaults to `'strict'`**: `True`
- **Strict mode hides Transcript toggle & clears transcript state**: `True`
- **Strict mode enforces 1-play limit on TOEIC**: `True`
- **Legacy `web_portal/js/exams.js` Strict mode support**: `True`
- **Backend Aptis `max_plays = 2` in strict mock**: `True`
- **Backend `_sanitize_exam_payload` Part 2 image stripping**: `True`
