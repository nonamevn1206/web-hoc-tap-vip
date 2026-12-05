# Zopalish V5.2 — Content & Media Duplication Audit Report

Generated: `2026-12-04T10:11:39.211824+00:00`

## 1. Cross-Database BEFORE vs AFTER Duplication Summary

| Database / Metric | BEFORE | AFTER |
| --- | ---: | ---: |
| `data/omni_english.db` — total exam sets | 314 | 314 (11 quarantined in V5.2) |
| `data/omni_english.db` — active normalized question prompts | 11096 | 10552 |
| `data/omni_english.db` — duplicate normalized question prompts | 3234 | 3079 |
| `data/omni_english.db` — total `image_url` refs (non-quarantined) | 167 | 30 |
| `data/omni_english.db` — unique `image_url` values (non-quarantined) | 1 | 28 |
| `data/omni_english.db` — bogus Part 2/3/4 `image_url` refs | 32 | 0 |
| `data/ultra_exam_bank.sqlite` — total sets (read-only) | 1032 | 1032 |
| `data/ultra_exam_bank.sqlite` — unique / total `image_url` refs | 41 / 115 | 41 / 115 |
| `data/aptis_practice.sqlite` — total sets (read-only) | 32 | 32 |
| `data/aptis_practice.sqlite` — duplicate normalized prompts | 12 | 12 |

## 2. File-Level Raster Image Deduplication Audit (47 Assets)
- **36 `v43-photos/`**: 0 exact SHA-256 duplicates, 0 near-dHash duplicates (`hd <= 10`).
- **3 exact SHA-256 duplicates across folders** (`hd = 0`):
  - `/assets/aptis-speaking/brick.png` == `/assets/v05/photos/brick.png` (`7966caf324f6...`)
  - `/assets/aptis-speaking/chelsea.png` == `/assets/v05/photos/chelsea.png` (`596aa1e7cb87...`)
  - `/assets/aptis-speaking/grass.png` == `/assets/v05/photos/grass.png` (`b6b6022426b3...`)
- **3 brand logo/icon variants** (`hd = 0..3`): `zopalish-icon-192.png`, `zopalish-icon-512.png`, `zopalish-logo.png`.

## 3. Quarantine & Remaining Cross-Bank Notes
- **Quarantined in `data/omni_english.db` (`quarantined_v52`)**: Exams `144, 145, 146, 147, 148, 149, 150, 151, 367, 368, 376` (all previously cloned the same 6 Part 1 prompts onto `cargo_harbor.jpg`). Excluded cleanly by `_available_exam_sql`, while preserving any historical `exam_attempts` / `exam_sessions`.
- **Active `omni_english.db` Part 1 sets**: 28 unique photographs across Exams `15` (Q1–Q2), `214` (Q1–Q6), `228` (Q1–Q2), `229` (Q1–Q6), `142` (Q1–Q6), `143` (Q1–Q6) — **0 duplicate photographs within any exam or across these 6 sets**.
- **Read-only `ultra_exam_bank.sqlite`**: Contains 50 verified TOEIC sets (`300083–300102` cycling 5 V0.5/astronaut photos across 20 sets, and `400041–400070` cycling the 36 `v43-photos` across 30 sets, with 0 within-exam duplicates and 0 bogus Part 2/3/4 images).
