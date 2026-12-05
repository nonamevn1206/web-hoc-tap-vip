# Dictionary, IPA & Writing Workspace Audit (Workstream 6)

> **Scope & Integrity Notice:** All database counts, endpoint checks, and TypeScript checks below were directly verified against local project files (`data/omni_english.db` read-only, `data/vocab_vi_overlay.sqlite`, `data/ultra_curriculum.sqlite`) after the final edits. `backend/server.py` and other workers' files were **not** modified.

---

## 1. Root-Cause Findings (Before Fix)

1. **Duplicated `'a'` Cards & False `'Curated'` Badges (`VocabGrammarPage.tsx` + `omni_english.db`):**
   - `omni_english.db.vocab` contained **5 separate rows** for `'a'` (`10004` `adjective`, `10573` `determiner`, `11683` `preposition`, `12094` `noun`, `146869` `verb`) all sharing the identical uncurated Vietnamese gloss `'(thông tục) loại a, hạng nhất...'`.
   - Across the entire `261,470`-row `vocab` table (`173,767` distinct lowercase headwords), `26,768` `(word, meaning_vi)` groups (`72,516` rows) were duplicated across multiple POS tags.
   - `data/vocab_vi_overlay.sqlite` had `0` repairs for `'a'`, so `backend/server.py` labeled all 5 unreviewed `omni_english.db` rows as `verification_tier = 'legacy_curriculum'`, and `VocabGrammarPage.tsx` mapped `'legacy_curriculum'` to the `'Curated'` badge.
2. **Blank Minimal Pairs in `PronunciationStudioPage.tsx`:**
   - All `44` rows in `omni_english.db.ipa_phonemes` store `minimal_pairs_json` as nested 2-element arrays (e.g. `[["sheep", "ship"], ["seat", "sit"], ["leave", "live"]]`).
   - `PronunciationStudioPage.tsx` only checked `typeof mp === 'string'` or `mp.word1 / mp.a`, causing `w1` and `w2` to evaluate to `""` and render `vs —` blank rows.
3. **Silent Load Failures / Stuck Loading in `WritingAiTutorPage.tsx`:**
   - `loadWritingAcademy()`, `loadTransformations()`, and `loadKnowledge()` swallowed fetch errors (`catch { setWaLessons([]); }`), leaving `Writing Academy` stuck showing `"Đang tải 36 bài Writing Academy..."` when requests failed with no Retry action.

---

## 2. Dictionary Sense Repair & Grouped Headword Index

- **Backup Created:** `data/backups/vocab_vi_overlay_before_sense_repair_*.sqlite` via `sqlite3.Connection.backup()` (verified with `PRAGMA quick_check = ok`). `data/omni_english.db` remained strictly read-only (`?mode=ro`).
- **Repair Script:** [repair_dictionary_senses_final.py](file:///e:/Zopalish_ULTRA/scripts/repair_dictionary_senses_final.py)
- **API Router:** [dictionary_sense_routes.py](file:///e:/Zopalish_ULTRA/backend/dictionary_sense_routes.py) exporting FastAPI `router`:
  - `GET /api/dictionary/search` (supports `q` EN/VI prefix + FTS5 `vocab_senses_fts`, `pos`, `cefr`, `tag`, `tier`, `page`/`offset`, `limit`)
  - `GET /api/dictionary/word/{word}` (returns grouped POS `senses[]`, `collocations[]`, `word_forms[]`, `examples[]`, UK/US IPA, syllables/phonics, `in_srs`, and honest `review_badge`)

### Explicit Curated Repairs & Quarantine (`vocab_vi_overlay.sqlite`)

| Headword | Action | Details |
|---|---|---|
| `a` | `human_curated` (`2` senses) | `10573` (`determiner`, `A1`, `/ə/ (weak), /eɪ/ (strong)`, `"một (mạo từ bất định dùng trước danh từ đếm được số ít bắt đầu bằng phụ âm)"`, `"I bought a book yesterday."`); `12094` (`noun`, `A1`, `/eɪ/`, `"chữ cái A (chữ đầu bảng chữ cái tiếng Anh); nốt La (trong âm nhạc); điểm A (xuất sắc)"`, `"She got an A on the biology test."`) |
| `a` clones | Quarantined (`3` rows) | `10004` (`adjective`), `11683` (`preposition`), `146869` (`verb`) flagged `bogus_duplicate_pos_clone_quarantined` and excluded from `vocab_senses_grouped` |
| `an`, `the` | `human_curated` + clones quarantined | `5081` (`an`, `determiner`), `125561` (`the`, `determiner`) curated; `7` bogus duplicate POS clones (`251509`, `9911`, `3935`, `241067`, `251483`, `131094`, `135308`) quarantined |

### Verified Database Counts (`vocab_senses_grouped`)

| Metric | Count | Notes |
|---|---|---|
| `omni_english.db.vocab` total input rows | `261,470` | Read-only source |
| Quarantined rows excluded (`vocab_vi_audit_flags`) | `17` | `10` bogus POS clones + `7` non-lexical codes |
| Identical/empty multi-POS duplicate rows collapsed | `77,629` | Deduplicated per headword to primary valid POS |
| Unique grouped headwords in `vocab_senses_grouped` | `173,761` | Indexed + backed by `vocab_senses_fts` FTS5 |
| `Đã duyệt thủ công` (`human_curated`) | `60` headwords (`93` overlay rows) | Strict curated badge |
| `Tự động xác thực` (`open_dict_auto` / `morphological_lemma_auto`) | `34,715` headwords | `295` open-dict + `34,420` lemma-auto |
| `Chưa kiểm duyệt` (`unreviewed` / `morphological_draft` / `missing`) | `138,986` headwords | `52,559` unreviewed base + `3,736` draft + `82,691` missing VI |

---

## 3. UI & Workspace Upgrades

1. **Clickable Dictionary + Word Detail Drawer + 3D Quizlet Flashcards ([VocabGrammarPage.tsx](file:///e:/Zopalish_ULTRA/frontend_next/src/pages/VocabGrammarPage.tsx)):**
   - Wired search & pagination to `GET /api/dictionary/search` (with POS, CEFR, and source filters, plus `/api/search` fallback) and detail drawer to `GET /api/dictionary/word/{word}`.
   - Every headword card and OCR match is clickable (`<button type="button">` with hover lift & `focus-visible` ring, zero nested buttons or blocking overlays) opening the **Word Detail Drawer** with grouped POS tabs, UK/US/0.65x `zopaAudio.playWord`, collocations, clickable word forms, **Lưu Sổ tay** (`POST /api/notes`), and **+ Thêm vào SRS** (`POST /api/srs/add`).
   - Replaced the misleading `'Curated'` fallback on `legacy_curriculum` rows with strict Vietnamese review badges (`Đã duyệt thủ công`, `Tự động xác thực`, `Chưa kiểm duyệt`).
   - Upgraded Quizlet Flashcards to CSS 3D flip (`M-033`, `perspective: 1000px` + `rotateY(180deg)`), automatically disabled into an instant clean face swap when `reducedMotion` (`prefers-reduced-motion` / `zopa-reduced-motion`) is enabled. Preserved `Learn`, `Quick Test`, `OCR`, and `60` Grammar modules.

2. **IPA Minimal Pairs & Listening Mini-Challenge ([PronunciationStudioPage.tsx](file:///e:/Zopalish_ULTRA/frontend_next/src/pages/PronunciationStudioPage.tsx)):**
   - Verified `44 / 44` IPA phonemes in `omni_english.db.ipa_phonemes` carry non-empty `minimal_pairs_json`.
   - Added `parseMinimalPairs()` supporting nested `["sheep", "ship"]` tuples, `{ word1, word2 }` / `{ a, b }` objects, and delimited strings, plus batch IPA hydration via `POST /api/ipa/batch`.
   - Each pair now renders real words + IPA transcriptions with individual **UK** and **US** `zopaAudio.playWord` listen buttons, plus an interactive **"Nghe & Phân biệt Minimal Pair"** listening quiz.
   - Added an explicit UK RP vs US rhotic/vowel variation notice on the 44-phoneme chart and retained the honest `MediaRecorder` + RMS self-replay notice (no fabricated pronunciation scores).

3. **Write & Improve / Grammarly Workspace & Retry States ([WritingAiTutorPage.tsx](file:///e:/Zopalish_ULTRA/frontend_next/src/pages/WritingAiTutorPage.tsx)):**
   - Preserved all `36` Writing Academy lessons (`300` exercises across Foundation–Level 5), `1,064` Sentence Transformations, `12` Knowledge/ESP tracks, User Error Journal, and offline-rubric AI Tutor.
   - Added explicit loading/error + **Thử lại** retry controls across Writing Academy, Transformations, Error Journal, and Knowledge & ESP.
   - Upgraded Writing Academy & Red-Pen Essay mode to a side-by-side workspace (focused document/exercise pane + sticky Progress/Hints/Error Journal or Suggestion sidebar) with accessible inline diff highlights (`M-008`: `<del>` strikethrough + wavy underline + `XCircle` icon vs `<ins>` solid underline + `CheckCircle2` icon).

---

## 4. Verification Results

- `py_compile` (`scripts/repair_dictionary_senses_final.py`, `backend/dictionary_sense_routes.py`): **Exit 0**
- `scripts/repair_dictionary_senses_final.py` execution + `PRAGMA quick_check`: **ok** (`173,761` grouped headwords)
- FastAPI `TestClient` checks on `backend/dictionary_sense_routes.py` (`GET /api/dictionary/search?q=a`, `q=bank`, `q=run&pos=verb&cefr=A1`, `q=một`, `GET /api/dictionary/word/a`, `404` on nonexistent word): **ALL_DICTIONARY_TESTS_PASS**
- `npx tsc --noEmit` in `frontend_next`: **Exit 0**
