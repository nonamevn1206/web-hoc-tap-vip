# ZOPALISH ULTRA (Master V4.1) — HANDOFF & CONTINUATION GUIDE

## Current Verified Release (`Zopalish Master V4.1 · Complete` · 4 December 2026)

- **Active Ultra Workspace:** `E:\Zopalish_ULTRA`
- **Protected Read-Only Originals:** `E:\OmniEnglish_AI`, `E:\Zopalish_CODEX`, `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE` (completely untouched; git push disabled via `DISABLED_PROTECTED_ORIGIN`).
- **Backups & Handoff Archives:** `E:\Zopalish_ULTRA_Backups\`
- **Local Staging Startup:** Run `E:\Zopalish_ULTRA\START_ZOPALISH.bat` (auto-selects port `8089` if `8088` is occupied; runs cleanly with `ZOPALISH_V09_STAGE=1`, `ZOPALISH_STAGE_EPHEMERAL=1`, `MONETIZATION_ENABLED=false`, and empty cloud/secret env vars).

## Verified Key Metrics

- **Vocabulary (`data/vocab_vi_overlay.sqlite`):** `55,653` repaired rows (`51,099` verified + `4,554` prefix/derivational drafts + `7` flagged non-lexical tokens), pushing **A1–C1 coverage to `84.03%`** (overall `59.95%`). Remaining `104,710` entries are mostly specialized C2/compound entries.
- **Exam Catalog (`omni_english.db` + `aptis_practice.sqlite` + `ultra_exam_bank.sqlite`):** `261` IELTS, `258` TOEIC, `256` active Aptis (`50` full 5-component suites + `6` verified overrides; legacy `233, 237` quarantined), and `57` Cambridge (`Pre-A1 Starters`, `A1 Movers`, `A2 Flyers`, `A2 Key` R&W + Listening + Speaking, `B1 Preliminary`). `634` sets in `ultra_exam_bank.sqlite` passed `master_quality_gate.py` with `0` flags across `25,879` unique MCQ signatures.
- **Curriculum (`data/ultra_curriculum.sqlite`):** `30` Writing Academy lessons (`180` exercises), `1,064` unique Sentence Transformations (14 categories), `42` Pre-A1–C2 Grammar lessons (`336` drills), `13` interactive Preschool–Grade 12 stage packs, `4` Grades 2–5 S1 revision packs (`Teacher Trần Đức Lâm`), and `12` enriched Knowledge ESP pathways.
- **Google Drive Discovery (`data/resource_registry.sqlite`):** `1,717` metadata items across `SRC-01..09` + `129` `permitted_private` + `1` `rejected` audio items (`publication_eligible=0`).
- **Offline Assets & Features:** Local `web_portal/vendor/` bundles (`tailwindcss.js`, `lucide.min.js`, `chart.umd.min.js`), `8` Game Arcade modes, `[AI BOT]` vs `[LIVE]` Arena badges, Storybook scene SVGs + synced highlights, Podcast `0.75x`/`1.0x`/`1.25x` + A–B loop + Dictation diff, and deterministic `GET /api/ai/diagnostics`.

## All Verified Test Suites & Builds (After Final Edits)

- `py_compile` across `backend/server.py` and scripts: **PASS**
- `node --check` across all `web_portal/js/*.js`: **PASS**
- `PRAGMA integrity_check = ok` on all 6 SQLite DBs (`omni_english.db`, `aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`): **PASS**
- `backend/test_v09_p0.py`: **PASS**
- `backend/test_v05_p0.py`: **PASS**
- `scripts/test_ultra_p1_p2.py` (API + Chrome CDP): **PASS**
- `scripts/test_ultra_p3_p4.py` (API + Chrome CDP): **PASS**
- `scripts/test_ultra_v41_e2e.py` (6 DB checks, Wave 3 APIs, Offline Chrome Desktop + Mobile 390×844): **PASS**
- `android_app` (`gradle.bat assembleDebug` + `Medium_Phone` AVD install/launch/screencap): **PASS** (`BUILD SUCCESSFUL in 1m 18s`, `Fatal crash in com.omnienglish.app: False`, screenshot at `.cache/ui_audit/android_emulator.png`).

## Remaining Optional Enhancements (Beyond Core Scope)

1. Stream Wiktionary `kaikki.org-dictionary-English.jsonl` (`CC-BY-SA-4.0`) from an uninterrupted/fast connection if additional rare C2 definitions are desired in `vocab_vi_overlay.sqlite`.
2. Reconnect an authorized Google OAuth session if future permission-verified Drive materials are approved by copyright owners for ingestion.
