# Zopalish V5.2 — Exam Media Integrity Report

Generated: `2026-12-04T10:11:39.208712+00:00`  
Build Target: `V5.2-20261204-r1`

## 1. Root Causes Fixed
1. **Single-photo collapse (`cargo_harbor.jpg`)**: 167 `image_url` references in `data/omni_english.db` (109 active across TOEIC sets before repair) had collapsed onto `/assets/v43-photos/cargo_harbor.jpg`.
2. **Bogus Part 2/3/4 photograph attachments**: 32 active TOEIC Part 2/3/4 questions (and 12 in legacy Exams 216/217 = 44 total in `omni_english.db`) carried `part=1`, `image_url`, and unrelated `scene_label` values (e.g., `University Lecture Hall Students` on `cargo_harbor.jpg`), including Exam 15 (Q3–Q6), Exam 16, Exam 23 (Q1–Q6), Exam 24 (Q1–Q6), Exam 215 (Q1–Q6), Exam 216 (Q1–Q6), Exam 217 (Q1–Q6), and Exam 228 (Q3–Q6).
3. **Mis-tagged Part 3/4 items in Exam 230**: 11 four-option Conversation/Talk items (indices 14–24) in Exam 230 were previously tagged `part=2`.
4. **Unsafe SVG fallback in `backend/server.py`**: `_sanitize_exam_payload` previously substituted `office_meeting.jpg` / `cargo_harbor.jpg` for missing/SVG URLs and lacked a `part=2` image-stripper.

## 2. BEFORE vs AFTER Integrity Metrics

| Metric | BEFORE | AFTER |
| --- | ---: | ---: |
| Active exam sets (`_available_exam_sql`) | 694 | 686 |
| Active TOEIC exam sets | 134 | 126 |
| Active `omni_english.db` Part 1 questions | 76 | 28 |
| Unique images across active `omni_english.db` Part 1 sets | 1 | 28 |
| Cross-exam Part 1 image duplicates (`omni_english.db`) | 75 | 0 |
| Within-exam Part 1 image duplicates (all 3 DBs) | 62 | 0 |
| Active TOEIC Part 2/3/4 questions with bogus `image_url` | 32 | 0 |
| Active TOEIC Part 2 items with `len(options) != 3` | 11 | 0 |
| Active caption / `cargo_harbor.jpg` mismatches | 61 | 0 |
| Active missing raster image files | 0 | 0 |
| Active inline `data:image/svg` fallbacks | 0 | 0 |
| Active `cargo_harbor.jpg` TOEIC Part 1 usages | 77 | 2 |

## 3. Repair Actions Executed (`scripts/build_v52_exam_media_integrity.py`)
- Part 1 questions rebuilt with Image-First Authoring (28 unique verified photos): **28**
  - Exam 15 (Q1–Q2): `office_meeting.jpg`, `cargo_harbor.jpg`
  - Exam 214 (Q1–Q6): `science_lab.jpg`, `cafe_dining.jpg`, `lecture_hall.jpg`, `airport_terminal.jpg`, `bakery_counter.jpg`, `library_reading.jpg`
  - Exam 228 (Q1–Q2): `commercial_kitchen.jpg`, `bicycle_lane.jpg`
  - Exam 229 (Q1–Q6): `construction_site.jpg`, `greenhouse_plants.jpg`, `park_bench.jpg`, `bookstore_aisle.jpg`, `solar_panels.jpg`, `factory_floor.png`
  - Exam 142 (Q1–Q6): `supermarket_aisle.jpg`, `pharmacy_counter.jpg`, `city_bus.jpg`, `subway_station.jpg`, `bridge_traffic.jpg`, `recording_studio.jpg`
  - Exam 143 (Q1–Q6): `woodworking_shop.jpg`, `art_studio.jpg`, `pedestrian_bridge.jpg`, `garden_picnic.jpg`, `dental_clinic.jpg`, `hospital_clinic.jpg`
- Bogus Part 2/3/4 `image_url` / `scene_label` entries stripped in `omni_english.db`: **44**
- Part tags corrected (`part=2` / `part=3` / `part=4`): **209**
- Legacy/duplicate Part 1 sets quarantined (`content_quarantine` + `content_json.quarantined_v52 = true`): **11** (`144–151, 367, 368, 376`)
- `exam_questions` rows synchronized: **309**

## 4. Raster Asset Inventory & Visual Hash Summary
- Total raster images audited in `web_portal/assets/`: **47** (36 in `v43-photos/`, 4 in `v05/photos/`, 3 in `aptis-speaking/`, 1 in `master-practice/`, 3 brand icons/logo).
- Exact SHA-256 file duplicate pairs on disk: **3** pairs (`aptis-speaking/{brick,chelsea,grass}.png` == `v05/photos/{brick,chelsea,grass}.png`).
- Near-dHash matches (`hamming_distance <= 10`): **9** entries (those 3 exact file pairs with `hd=0`, plus the 3 Zopalish brand icons/logo with `hd=0..3`). All 36 `v43-photos/` assets have pairwise `hamming_distance > 10`.
- Full per-image SHA-256, 64-bit dHash, dimensions, creator, license, verified scene description, and assigned question IDs are recorded in `docs/EXAM_MEDIA_MANIFEST.json`.
