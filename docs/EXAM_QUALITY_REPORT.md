# ZOPALISH V5.0 — EXAMINATION INTEGRITY & PHOTO AUDIT

- **TOEIC Part 1 Placeholder Cleanup:** Replaced `171` inline `data:image/svg+xml` placeholders (`67` updated `exam_sets` rows + `3` `exam_questions` prompts) with scene-matched `/assets/v43-photos/*.jpg` URLs and metadata (`photo_credit`, `photo_license`).
- **Unsupported "Official" Labeling Removal:** Replaced all `Official TOEIC/IELTS/Cambridge/Aptis` / `Aptis ESOL Official` claims across `exam_sets` (`49` hits) and `grammar_modules` (`1` hit) with transparent `Practice` wording (`0` remaining).
- **Runtime Sanitizer:** `backend/server.py:_sanitize_exam_payload` enforces defense-in-depth on `/api/exams/{exam_id}` and `/api/exams/merged`.
- **Verified Exam Suites:** `test_v47_owner_acceptance.py` passed (`Aptis A1=5, A2=5, B1=5, B2=150`; Cambridge P7 3-panel storyboards verified); `test_v50_acceptance.py` verified `exam 15` and `exam 214` serving HTTP `200` JPG assets.
- **Observed Limitation:** Full-length `250` distinct complete exam papers per system remains incremental long-term content expansion; all active practice packs pass automated integrity gates.
