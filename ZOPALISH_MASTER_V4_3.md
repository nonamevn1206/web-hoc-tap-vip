# Zopalish Master V4.3 — Deep Quality, Content Expansion & Live Preview Report

**Date:** `2026-12-04` · **Workspace:** `E:\Zopalish_ULTRA` · **Backend Version:** `15.0.0-unified`

## 1. Reliable Local Preview
- Created [scripts/start_preview_8089.ps1](file:///E:/Zopalish_ULTRA/scripts/start_preview_8089.ps1) and [START_ZOPALISH_PREVIEW_8089.bat](file:///E:/Zopalish_ULTRA/START_ZOPALISH_PREVIEW_8089.bat) serving unified Zopalish cleanly on `http://127.0.0.1:8089` with isolated `OMNI_USER_DB_PATH=E:\Zopalish_ULTRA\.cache\v43_preview\users.db` and `MONETIZATION_ENABLED=false` (preserving port `8088` and live `https://zopalish.id.vn/`).

## 2. Authentic Media Expansion (CC0 Photos + UK/US/AU Neural Speech)
- **36 Verified Real Scene Photos (`web_portal/assets/v43-photos/`):** Acquired cleanly via [acquire_v43_cc0_photos.py](file:///E:/Zopalish_ULTRA/scripts/acquire_v43_cc0_photos.py) (`35` Wikimedia Commons + `1` Openverse, `0` skipped, verified JPEG/PNG magic bytes & sizes >= 8KB, CC0 / Public Domain / CC-BY only).
- **80 Verified UK/US/AU Neural Speech Clips (`web_portal/assets/v43-speech/`):** Synthesized via [render_v43_neural_speech.py](file:///E:/Zopalish_ULTRA/scripts/render_v43_neural_speech.py) (`80/80` `synthesized_speech_neural_edge` across `en-GB-SoniaNeural`, `en-GB-RyanNeural`, `en-US-JennyNeural`, `en-US-GuyNeural`, `en-AU-NatashaNeural`).

## 3. Legacy 18 Audit & Authentic Exam Expansion
- **Legacy 18 Audit (`audit_legacy_18_exams.py`):** Audited all `18` previously flagged rows in `data/omni_english.db`. Retained `1` legitimate short-stem ETS TOEIC Part 2 set (`id=215`) and cleanly excluded `17` superseded/low-diversity legacy rows (`178..181`, `216..220`, `367..370`, `376..379`) in `backend/server.py`.
- **+165 Verified V4.3 Exam Sets (`IDs 400001+`):** Built by [build_v43_authentic_exams.py](file:///E:/Zopalish_ULTRA/scripts/build_v43_authentic_exams.py), expanding `data/ultra_exam_bank.sqlite` to **`383` verified sets** (`0` flags in `audit_exam_semantic_quality.py` across all `300001+` and `400001+` sets; `634` V4.1 rows remain quarantined). Active API catalog totals:
  - **All Active:** `679` sets (`IELTS: 203` [incl. `15` `full_exam`], `TOEIC: 134` [incl. `15` `full_exam`], `APTIS: 156` [30 complete 5-component suites + 6 practice], `CAMBRIDGE: 78` [incl. `10` `full_exam` A2 Key / Schools], `SCHOOL: 108`).
  - Honest gap note: Active counts remain `SKILL_COMPONENT` + initial `FULL_EXAM` waves toward the long-term `250/250/250` full-paper target rather than claiming `250` complete timed full exams exist yet.

## 4. Vocabulary Batch 4 (`vocab_repair_v43.py`)
- Updated `data/vocab_vi_overlay.sqlite` (`PRAGMA integrity_check = ok`) to **`57,088` repaired rows** (`52,553` verified, `4,535` drafts, **`84.65%` A1–C1 coverage**, **`60.50%` overall coverage**) with honest `verification_tier` counts (`human_curated: 89`, `open_dict_auto: 543`, `morphological_lemma_auto: 51,921`, `morphological_draft: 4,535`) and `26` newly flagged A1–C1 proper names/abbreviations (`104,476` unmapped base tokens left un-fabricated).

## 5. Full Preschool–K12 Curriculum (104 Units), Grammar (60) & Writing Academy (36)
- [build_v43_k12_full_curriculum.py](file:///E:/Zopalish_ULTRA/scripts/build_v43_k12_full_curriculum.py) built **`104` Semester 1 & 2 K12 units** (`8` units × `13` stages from Preschool to Grade 12, preserving `Teacher Trần Đức Lâm` syllabus attribution on Grades 2–5), expanded **Pre-A1–C2 Grammar** (`60` lessons, `480` drills), and expanded **Writing Academy** (`36` lessons, `300` exercises) wired on `/api/ultra/k12-units` and `/api/ultra/k12-units/grade`.
- [review_r1_drafts_v43.py](file:///E:/Zopalish_ULTRA/scripts/review_r1_drafts_v43.py) reviewed R1 artifacts cleanly (`0` third-party unverified drafts promoted; held in `review_required`).
