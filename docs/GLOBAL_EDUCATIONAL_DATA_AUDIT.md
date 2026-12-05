# Zopalish ULTRA — Global Educational Data Forensic Audit

- **Audit Scope**: All SQLite educational databases (`data/omni_english.db`, `data/ultra_curriculum.sqlite`, `data/vocab_vi_overlay.sqlite`, `data/ultra_exam_bank.sqlite`, `data/aptis_practice.sqlite`) and static SVG/media assets (`web_portal/assets/`).
- **Methodology**: Direct read-only SQLite queries, file-system asset inspections, and XML/shape-layer validation. Zero fabricated or extrapolated counts.

---

## 1. Dictionary & Lexical Overlay (`omni_english.db` + `vocab_vi_overlay.sqlite`)

| Metric | Measured Value | Notes |
|---|---:|---|
| `omni_english.db :: vocab` total rows | **261,470** | Full-text indexed via `vocab_fts` (`261,470` FTS5 rows) |
| Distinct lowercase headwords (`vocab`) | **173,767** | Multi-POS entries stored as separate rows in `vocab` |
| Rows with non-empty `ipa_uk` or `ipa_us` (`vocab`) | **70,123** | `26.8%` of `vocab` rows |
| Rows with non-empty `meaning_vi` (`vocab`) | **101,131** | `38.7%` of `vocab` rows |
| `vocab_vi_overlay.sqlite :: vocab_senses_grouped` | **173,761** | Grouped headwords (`9,279` multi-sense, `91,070` `has_vi=1`, `66,729` with IPA) |
| Overlay repairs & audit flags | **57,092** repairs / **43** flags | Tracked in `vocab_vi_repairs` and `vocab_vi_audit_flags` |

### Multi-POS Spot-Check (`'a'`, `'run'`, `'set'`, `'book'`)

| Word | `omni.vocab` Rows & POS | `vocab_vi_overlay` (`vocab_senses_grouped`) | Honest Quality Assessment |
|---|---|---|---|
| `'a'` | `5` rows (`adjective`, `determiner`, `preposition`, `noun`, `verb`) | `primary_pos='determiner'`, `pos_list=["determiner", "noun"]`, `sense_count=2`, `tier='human_curated'`, IPA `'/ə/ (weak), /eɪ/ (strong)'` | **Clean**: accurate bilingual gloss, IPA weak/strong forms, collocations, and example (`"I bought a book yesterday."`). |
| `'run'` | `4` rows (`noun`, `verb`, `adjective`, `common`) | `primary_pos='noun'`, `pos_list=["noun"]`, `sense_count=1`, `tier='unreviewed'`, IPA `'rʌn'` | **Gap**: `omni.vocab` stores 4 POS rows with identical noun-heavy `meaning_vi`; overlay collapses to `sense_count=1` (`noun`) without separating `verb` ("chạy"). |
| `'set'` | `4` rows (`verb`, `adjective`, `noun`, `common`) | `primary_pos='verb'`, `pos_list=["verb"]`, `sense_count=1`, `tier='unreviewed'`, IPA `''` (empty) | **Gap**: missing IPA in both `vocab` and overlay; `meaning_vi_summary` contains a math noun gloss (`"tập hợp; s. of equations..."`) attached to `primary_pos='verb'`, with typo `"admisble"`. |
| `'book'` | `4` rows (`noun`, `adjective`, `verb`, `common`) | `primary_pos='noun'`, `pos_list=["noun"]`, `sense_count=1`, `tier='unreviewed'`, IPA `'buk'` | **Gap**: `ipa_uk` is `'buk'` (missing slashes / `/bʊk/`); `example_summary` contains `"to writer a book"`; verb sense ("đặt chỗ") is not separated in `pos_list`. |

---

## 2. Grammar & Sentence Transformations (`omni_english.db` + `ultra_curriculum.sqlite`)

| Table | Measured Count | Verification Notes |
|---|---:|---|
| `omni_english.db :: grammar_modules` | **60** | Core grammar curriculum modules |
| `ultra_curriculum.sqlite :: grammar_lessons` | **60** | Structured bilingual lessons |
| `ultra_curriculum.sqlite :: grammar_drills` | **480** | Interactive practice drills |
| `ultra_curriculum.sqlite :: sentence_transformations` | **1,188** | **`1,188 / 1,188` unique prompts** (`100%` unique), **`0`** empty `accepted_answers_json`, across **17** categories (top categories: *Passive voice* 98, *Reported speech* 98, *Conditionals* 98, *Relative clauses* 98, *Inversion* 91) |

---

## 3. Pronunciation IPA (`omni_english.db`)

| Metric | Measured Value | Notes |
|---|---:|---|
| `ipa_phonemes` total phonemes | **44** | Full 44-phoneme English IPA chart (monophthongs, diphthongs, consonants) |
| Phonemes with `minimal_pairs_json` | **44 / 44** | Every phoneme includes minimal-pair contrast lists |
| Sagittal SVG articulators (`mouth_diagram_svg`) | **44 / 44** | Inline vector vocal-tract / mouth diagrams rendered in `PronunciationStudioPage.tsx` (`12` SVG/sagittal UI hooks) |

---

## 4. Bilingual Stories & Vector Illustrations (`ultra_curriculum.sqlite` + `omni_english.db`)

Story expansion and primitive SVG replacement were executed via [`scripts/expand_short_stories_and_art.py`](file:///E:/Zopalish_ULTRA/scripts/expand_short_stories_and_art.py).

### A. `v5_verified_stories` (`ultra_curriculum.sqlite` — 12 stories)

| Metric | Before Expansion | After Expansion |
|---|---:|---:|
| Total stories | 12 | **12** |
| Chapters per story | 3 | **4–5** |
| Minimum word count | 133 (`The Lantern in Willow Meadow`) | **467** |
| Median word count | 165 | **515** |
| Maximum word count | 184 | **608** |
| Total word count | 1,939 | **6,263** |
| Stories `< 350` words | 12 | **0** |

### B. `storybooks` (`omni_english.db` — 76 stories, incl. 14 expanded `<350w` A1 & Preschool books)

| Metric | Before Expansion | After Expansion |
|---|---:|---:|
| Total stories | 76 | **76** |
| Chapters per story | 2–18 | **2–18** (expanded A1/Preschool books have **5** chapters) |
| Minimum word count | 76 (`Choo-Choo Red Train`) | **444** (`a2-story-06-community-library`; all 14 expanded stories `>= 450w`) |
| Median word count | 8,761 | **8,761** |
| Maximum word count | 18,334 | **18,334** |
| Total word count | 601,706 | **606,385** |
| Stories `< 350` words | 14 | **0** |

### C. Combined Library Totals (`v5_verified_stories` + `storybooks` = `88` stories) & Preschool Micro-Stories

- **Combined `88` `/api/immersion/stories` catalog**: Total words increased from **603,645** to **612,648** (`min=444`, `median=6,056`, `max=18,334`); **`0` stories remain `< 350` words** (`1` untouched A2 book sits at `444` words).
- **Separate Preschool World (`preschool_stories` in `ultra_curriculum.sqlite`)**: **105** age-targeted mini-stories (`min=82`, `median=85`, `max=89`, `total=8,918` words), designed separately for early-childhood read-along in `PreschoolWorldPage.tsx`.
- **SVG & Illustration Audit**:
  - `web_portal/assets/v5-stories/*.svg` (**6** files): upgraded from 4–6 primitive shapes to multi-layered `640x360` scenes (`>= 21` SVG shape elements per file, XML-validated).
  - `web_portal/assets/story-covers/*.svg` (**76** files): upgraded from 4–15 primitive shapes to multi-layered `600x800` book illustrations (`>= 24` SVG shape elements per file, XML-validated).
  - `web_portal/assets/v53-art/story_*.jpg` (**7** story covers): verified present (`56 KB – 1.23 MB`).

---

## 5. Preschool World (`ultra_curriculum.sqlite` + `web_portal/assets/v5-preschool/`)

| Dataset / Asset | Measured Value | Notes |
|---|---:|---|
| `preschool_themes` | **32** | Complete thematic sequence |
| `preschool_vocab` | **564** | `414` with `inline_svg` + `150` with `svg_asset` = **564 / 564** illustrated words (`100%`) |
| `web_portal/assets/v5-preschool/` SVGs | **134** | Verified on disk, including `elephant.svg` (`1,322` bytes) |
| `preschool_songs` | **52** | Polyphonic WebAudio songs (`melody_notes_json`, `chords_json`, `lyrics_timed_json`, `bpm`, `instrument_preset`) |
| `preschool_videos` | **104** | Curated preschool video items |
| `preschool_activities` | **22** | Interactive activities (`PreschoolWorldPage.tsx` includes canvas stroke tracing + WebAudio melody playback) |

---

## 6. K12 Academy (`ultra_curriculum.sqlite` + `omni_english.db`)

| Table | Measured Value | Grade / Cleanliness Notes |
|---|---:|---|
| `ultra_curriculum.sqlite :: k12_verified_units` | **190** | `review_state = 'published'` for all `190 / 190` units across grades `0–12` (`0`: 20, `1`: 16, `2`: 16, `3`: 20, `4`: 20, `5`: 20, `6`: 12, `7`: 12, `8`: 12, `9`: 12, `10`: 10, `11`: 10, `12`: 10) |
| `omni_english.db :: k12_units` | **190** | Mirrors `grade_num` `0–12` distribution (`190` units) |
| `omni_english.db :: k12_lessons` / `vocab` / `grammar` / `questions` | **182** / **5,620** / **170** / **5,250** | Plus `48` `k12_semester_guides` |
| Cleanliness probe (`k12_verified_units`) | **0** dirty markers / **0** empty vocab or quiz | Zero `[Aptis...]`, `Scr`, `TODO`, `FIXME`, or `placeholder` artifacts detected |

---

## 7. Music & Video Immersion (`omni_english.db` + `ultra_curriculum.sqlite`)

| Dataset | Measured Value | Notes |
|---|---:|---|
| `omni_english.db :: music_tracks` | **82** | `3,205` timed lyric segments across 82 tracks; **`0` clips `< 900ms`** (`min=950.0ms`, `0` timeline overlaps) |
| `omni_english.db :: videos` | **2,950** | **`42` videos** have `has_transcript = 1` (`8,088` `video_segments`, **`0` segments `< 0.9s`**); **`2,908` videos** lack offline segments |
| `ultra_curriculum.sqlite :: verified_video_transcripts` | **30** | Metadata-verified YouTube entries (`has_transcript = 0`, `0` offline segments; includes honest `notice_vi` fallback guidance) |

---

## 8. Exam Catalog & Security / Cloud Lock Status

- **Exam Catalog** (cross-reference [`docs/EXAM_BANK_INTEGRITY_REPORT.md`](file:///E:/Zopalish_ULTRA/docs/EXAM_BANK_INTEGRITY_REPORT.md)): `1,378` total `exam_sets` rows -> `499` active verified (`481` visible via `/api/exams`: `10` `full_exam` in School, `158` `skill_component`, `223` `mini_test`, `90` `part_practice`; `0` `full_exam` in IELTS/TOEIC/APTIS/CAMBRIDGE).
- **Google Drive Lock Status**: `ZOPALISH_GDRIVE_AUTHORIZED` defaults to `"false"` in [`backend/storage_provider.py`](file:///E:/Zopalish_ULTRA/backend/storage_provider.py#L135-L152) (`gdrive_status: "locked_pending_owner_authorization"`).
- **Monetization Lock Status**: `MONETIZATION_ENABLED` defaults to `"false"` in [`backend/server.py`](file:///E:/Zopalish_ULTRA/backend/server.py#L78) and [`.env.production.example`](file:///E:/Zopalish_ULTRA/.env.production.example#L6).

---

## 9. Honest Remaining Gaps

1. **Dictionary Multi-POS & Typo Hygiene**: Unreviewed entries in `vocab_vi_overlay.sqlite` (e.g., `'run'`, `'set'`, `'book'`) still collapse multi-POS senses to a single primary POS, omit IPA on high-frequency verbs like `'set'`, or carry legacy dictionary typos (`"admisble"`, `"to writer a book"`). Only `9,279 / 173,761` overlay entries have `sense_count > 1`.
2. **Offline Video Transcript Coverage**: Only `42 / 2,950` videos in `omni_english.db` have timed offline `video_segments`; the `30` entries in `verified_video_transcripts` carry `has_transcript = 0` metadata notices rather than bundled captions.
3. **Complete Mock Exams Shortfall**: As documented in `EXAM_BANK_INTEGRITY_REPORT.md`, IELTS, TOEIC, Aptis, and Cambridge currently have `0` composite `full_exam` rows in the catalog (all complete single-skill sets are truthfully labeled `Bài thi kỹ năng chuẩn`, and shortened packs are labeled `Đề rút gọn (Mini Test)` or `Luyện theo phần`).
4. **External Media / YouTube Availability**: `videos` and `music_tracks` reference external `youtube_id` playback; offline-only deployments require network access for YouTube embeds, whereas local TTS, WebAudio melodies, SVG scenes, and local `.wav`/`.mp3` exam tracks work offline.
