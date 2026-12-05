# ZOPALISH — WORKSTREAM 4 FINAL EXAM AUTHENTICITY & UI AUDIT

Generated from live read-only inspection of `data/omni_english.db`, `data/ultra_exam_bank.sqlite`, `data/aptis_practice.sqlite`, `scripts/audit_v56_educational_and_exams.py`, and the Workstream 4 frontend components (`ExamAcademyPage.tsx`, `ReadingWritingRoom.tsx`, `SpeakingRoom.tsx`, `ListeningRoom.tsx`).

---

## 1. Exact Database Inventory (No Inflated Counts)

Across the 3 exam databases there are **`1,378`** raw `exam_sets` rows:

| Database Source | Raw Rows | Active in `_available_exam_sql` | Quarantined / Excluded |
|---|---:|---:|---:|
| `data/omni_english.db` | `314` | `256` | `58` (`APTIS=40` legacy, `TOEIC=18` incl. `11` Part 1 duplicate sets `144–151, 367, 368, 376` & `17` legacy IDs) |
| `data/ultra_exam_bank.sqlite` | `1,032` | `398` (`verified`) | `634` (`quarantined_v41_template`: `APTIS=250`, `TOEIC=200`, `IELTS=130`, `CAMBRIDGE=54`) |
| `data/aptis_practice.sqlite` | `32` | `32` | `0` |
| **Total** | **`1,378`** | **`686`** | **`692`** |

### Active Merged Catalog Breakdown by Completeness Tier (`686` Active Sets)

| Completeness Tier | Count | Exact System Breakdown |
|---|---:|---|
| **`full_exam`** (Complete multi-skill / full papers) | **`40`** | `IELTS=15`, `TOEIC=15`, `CAMBRIDGE=10` (`5` `a2-key` + `5` `a2-key-schools`), `APTIS=0` single-row full mocks, `SCHOOL=0` |
| **`skill_component`** / `component` (Single-skill verified papers) | **`388`** | `APTIS=171`, `TOEIC=75`, `IELTS=74`, `CAMBRIDGE=68` |
| **`part_drill`** (Focused drills & starter sets) | **`258`** | `IELTS=114`, `SCHOOL=108`, `TOEIC=36`, `APTIS=0`, `CAMBRIDGE=0` |
| **Total Active Merged Catalog** | **`686`** | **`40 + 388 + 258 = 686`** |

---

## 2. Honest Comparison vs V5.0 Targets

| Examination System | V5.0 Target | `full_exam` | `skill_component` | `part_drill` | Active Total | Honest Gap Analysis |
|---|---|---:|---:|---:|---:|---|
| **IELTS** (Academic & General Training) | `250` papers | `15` | `74` | `114` | **`203`** | `-47` sets vs `250` active target (`-235` vs `250` full mocks). Explicit variant tags: `66` Academic, `21` General Training, `116` legacy/untagged sets. |
| **TOEIC** (L&R + Speaking & Writing) | `250` L&R + S&W | `15` | `75` | `36` | **`126`** | `-124` sets vs `250` active target (`-235` vs `250` full mocks). Includes `15` active S&W modules (`8` Writing, `7` Speaking). |
| **Aptis ESOL** (British Council) | `250` sets/suites | `0` | `171` | `0` | **`171`** | Delivered as `34` complete 5-skill suites (`34×5 = 170` components + `1` extra Listening practice). `-79` components vs `250` (`-216` suites vs `250` full 5-skill suites). |
| **Cambridge A2 Key / For Schools** | `>= 50` A2 Key sets | `10` | `31` | `0` | **`41`** | `21` `a2-key` + `20` `a2-key-for-schools` (`10` `full_exam`, `28` `skill_component`, `3` `component`). **`-9` sets** short of `>=50` target. |
| **Cambridge YLE + B1 PET** (Roadmap) | Roadmap coverage | `0` | `37` | `0` | **`37`** | `11` Pre-A1 Starters, `11` A1 Movers, `5` A2 Flyers, `10` B1 Preliminary (`78` total active Cambridge sets). |
| **SCHOOL** (K12 Reading) | — | `0` | `0` | `108` | **`108`** | `108` reading drills from `omni_english.db`. |

---

## 3. Media Integrity & Exam Authenticity Verification

### TOEIC Listening Part 1 & Part 2 Media Audit (Observed via `audit_v56_educational_and_exams.py`)
- **Active TOEIC Part 1 questions audited**: `143`
- **Within-exam Part 1 duplicate photos (all 3 DBs)**: **`0`** (PASS)
- **`omni_english.db` Part 1 unique photos / total refs / cross-exam reuse**: `28 / 28 / 0` (PASS)
- **`ultra_exam_bank.sqlite` Part 1 unique photos / total refs / cross-exam reuse**: `41 / 115 / 33` (HONEST PARTIAL — `41` CC0 photos cycled across `50` sets; needs `74+` additional unique CC0 photos for zero cross-exam reuse)
- **Active TOEIC Part 2 questions audited**: `235`
- **TOEIC Part 2 questions with `image` / `image_url`**: **`0`** (PASS — Part 2 zero-photo rule enforced in DB and UI)

---

## 4. Aurora Exam Center, Pronunciation Studio, Dictionary, AI Tutor & Audit Verification

1. **IDP IELTS Computer-Delivered Layout (`ReadingWritingRoom.tsx`, `ExamAcademyPage.tsx`)**:
   - Full-screen distraction-free exam shell with explicit `Thoát` button, red `IELTS` badge, and separated **`Academic`** vs **`General Training`** badges & filter pills.
   - Clean light split-pane (`.surface-paper`) with interactive **draggable horizontal resize handle (`↔` divider button)** supporting pointer drag and keyboard `ArrowLeft`/`ArrowRight` (`28%–72%`).
   - `Thi thật (Strict)` mode (default) calls `zopaBus.setStrictExam(true)` (hiding Zopa and pausing aurora animations, disabling word lookup, AI coaching, and evidence leaks); `Luyện tập (Practice)` restores dictionary lookup, highlighting, AI Red-Pen Clinic, and emits `zopaBus.emitEvent(...)`.

2. **ETS TOEIC, British Council Aptis & Cambridge English (`ExamAcademyPage.tsx`, `ReadingWritingRoom.tsx`, `ListeningRoom.tsx`, `SpeakingRoom.tsx`)**:
   - **ETS TOEIC**: Crisp dark-navy `#0f2347` header strip with white `ETS · TOEIC` badge, clean separation between `Listening & Reading (Part 1–7)` and `Speaking & Writing (S&W)`, Part 1 unique photo + 4 options, Part 2 zero photos + 3 options, Strict 1-play vs Practice replay/speed/transcript.
   - **British Council Aptis**: 4-dot British Council mark + coral `#e11d48` `Aptis` strip; **Aptis Grammar & Vocabulary (50Q)** grouped strictly into 2 Official Sections (`Section 1 · Grammar (25 câu)` & `Section 2 · Vocabulary (25 câu)` with 5 task subgroups `Synonyms`, `Definitions`, `Sentence Completion`, `Collocations`, `Word Pairs`), never exposing `Part 1..Part 30` or raw screen numbers; Aptis Listening enforces `max_plays = 2`; Aptis Speaking uses WebAudio `AnalyserNode` mic level meter (silence = `0%`) with full teardown.
   - **Cambridge English**: Roadmap strip & card badges (`Pre-A1 Starters`, `A1 Movers`, `A2 Flyers`, `A2 Key`, `A2 Key for Schools`, `B1 Preliminary`) + Part 1–7 navigation & Part 7 Storyboard.
   - **Client-Side Safety Normalization (`sanitizeExamText`)**: Strips `[Aptis ...]`, `[IELTS ...]`, `[Grammar ...]`, `Scr\d+\.\d+` / `(Screen \d+)` markers and removes developer jargon (`CBT`, `SAPI`, `V5.x`, internal IDs).
   - **Zero Empty Reading Pane & Single Question Navigator**: When `!hasPassage`, the left reading column and resize divider collapse completely, centering the `.surface-paper` question sheet. Only one compact sticky bottom navigator renders (`Answered / Review / Current`, `Prev / Next`, `localStorage` autosave timestamp, `Submit`, post-submit explanations).

3. **Articulated Pronunciation Studio (`PronunciationStudioPage.tsx`)**:
   - Interactive animated **SVG Sagittal Vocal-Tract Articulation Diagrams** (`SagittalVocalTractSvg`) across all `44` IPA phonemes (`0` missing minimal pairs in `data/omni_english.db`), animating tongue tip/blade/body/root, lip rounding/spread/closure, alveolar/palatal/velar/dental/bilabial contact markers, nasal velum lowering (`/m, n, ŋ/`), diphthong glide interpolation, and voiced/voiceless vocal-fold vibration toggle.
   - Minimal pairs listening discrimination quiz, consent-gated `MediaRecorder` + RMS level meter (no fabricated scores), word + sentence practice, and `zopaAudio.registerExternalStopper('pronunciation-studio', ...)` + `stopAll()` cleanup.

4. **Dictionary, `1,188` Transformations & Honest AI Tutor (`VocabGrammarPage.tsx`, `WritingAiTutorPage.tsx`)**:
   - `VocabGrammarPage.tsx`: Soft Aurora Glass header + `.surface-paper` word detail drawer with IPA UK/US, grouped POS senses, collocations, word forms, synonyms/antonyms, personal note editor, SRS add, `?tab=ocr` / `zopa:subnav` routing, CEFR Grammar modules, Learning History tab, and honest review badges (no `Curated` badge on unreviewed entries).
   - `WritingAiTutorPage.tsx`: `Foundation`–`Level 5`, Academic Templates, Model Answers, Inline Error Diff, `1,188` unique `sentence_transformations` rows (`data/ultra_curriculum.sqlite`), `?tab=esp|knowledge|transform|journal` + `zopa:subnav` routing, explicit rule-based labeling for offline fallback evaluation, and real `zopaBus.setAiState('listening' | 'thinking' | 'speaking' | 'idle')` tied to active fetch/voice/TTS requests.
   - **TypeScript Verification**: `cd frontend_next; npx tsc --noEmit` passed with exit code `0`.
