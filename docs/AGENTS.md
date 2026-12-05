# ZOPALISH — CONTROLLED NATIVE SWARM & QA WORKFLOW (`AGENTS.md`)

Build ID: `V5.2-20261204-r1` · Workspace Root: `E:\Zopalish_ULTRA`

---

## 1. Controlled Native Swarm Roles & Strict File Ownership

Zopalish V5.2 uses a coordinated multi-agent swarm over the native message board. Each worker owns a disjoint set of files so parallel edits never collide on the same source file or database table.

| Swarm Role | Responsibilities | Strict File Ownership (Write) | Explicitly Forbidden |
| :--- | :--- | :--- | :--- |
| **`coordinator`** | Orchestrates swarm roster, resolves cross-file dependencies, triggers QA after all authors complete. | Swarm board & task coordination only | Direct source/DB hacks bypassing owning workers |
| **`exam-media`** | Image-First TOEIC Part 1 authoring, SHA-256 + 64-bit dHash perceptual audit, Part 2/3/4 image stripping, quarantining legacy duplicate sets, backend sanitization & `BUILD_ID`. | `scripts/build_v52_exam_media_integrity.py`, `data/omni_english.db` (`exam_sets`, `exam_questions`, `content_quarantine` only), `backend/server.py` (`BUILD_ID`, `_sanitize_exam_payload`, `_available_exam_sql`), `scripts/start_preview_8089.ps1` (`ZOPALISH_BUILD_ID`), `docs/EXAM_MEDIA_MANIFEST.json`, `docs/EXAM_MEDIA_INTEGRITY_REPORT.md`, `docs/CONTENT_DUPLICATION_REPORT.md` | `E:\OmniEnglish_AI`, `E:\Zopalish_CODEX`, `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE`, port `8088`, live `https://zopalish.id.vn/`, frontend JS/CSS/HTML |
| **`exam-music-ui`** | TOEIC Listening Part 1 & 2 compact UI + Strict/Practice toggle, Music Studio interactive playback/A–B repeat/lyric seek repairs, Typing Rush `#tr-canvas` focus ergonomics. | `web_portal/js/exams.js`, `web_portal/js/music_studio.js`, `web_portal/js/game_world.js` | `backend/server.py`, SQLite DBs, `web_portal/index.html`, CSS files |
| **`ui-shell-ref`** | Visual reference pack extraction & inspection, V5.2 CSS utility classes, `#footer-build-id` & cache-bust updates, Service Worker cache bump, design & agent documentation. | `references/v5_visual_pack/`, `web_portal/css/v47_design_system.css`, `web_portal/index.html`, `web_portal/sw.js`, `docs/DESIGN.md`, `docs/AGENTS.md` | `web_portal/js/*.js`, `backend/server.py`, SQLite DBs |
| **`qa-verifier`** | Independent verification of Regression Gates A–L, port `8089` preview restart, syntax/compilation checks, multi-user isolation, cold/warm latency benchmarks, and honest acceptance reporting. | `scripts/test_v52_regression_gates.py`, `docs/USER_ISOLATION_REPORT.md`, `docs/PERFORMANCE_REPORT.md`, `docs/OWNER_ACCEPTANCE_REPORT.md` | Read-only on ALL application source code (`backend/*.py`, `web_portal/*`) and SQLite DBs; never touch port `8088` |
| **`monitor`** | Periodic stall detection on the shared board (`swarm_monitor` skill). | Board posts only when a stall occurs | Editing any repository files |

---

## 2. Anti-Duplication & Content Integrity Policies

1. **Single-Surface Module Rule (No Duplicate Studios)**
   - Never render duplicate workspace sections (e.g., 44 IPA Studio lives solely inside `#ws-ipa` / `#view-ipa`; legacy `#ipa-studio-section` must never be reintroduced).
2. **Image-First Authoring & Zero Unsafe Fallbacks**
   - Every active TOEIC Part 1 photograph question in `data/omni_english.db` is authored from a verified CC0/CC-BY photo in `web_portal/assets/v43-photos/photos_manifest.json` with SHA-256 + 64-bit dHash verification.
   - `_sanitize_exam_payload` in `backend/server.py` must **never** substitute unrelated fallback images (such as `cargo_harbor.jpg` or `office_meeting.jpg`) when an asset is missing or invalid.
   - TOEIC Part 2 (`q.part === 2` or 3-option Q&A) must have **zero** `image_url`, `image_urls`, or `scene_label` fields.
   - Legacy or exhausted Part 1 sets are quarantined via `_available_exam_sql` (`quarantined_v52`) rather than duplicating photos across active sets.
3. **Strict vs. Practice Listening Discipline**
   - Strict Mode (`Chế độ Thi thật`) hides written statements/transcripts, hides replay/speed controls, hides answer-revealing `scene_label` captions under Part 1 photographs, and presents clean `(A)/(B)/(C)/(D)` option tiles with **one** helper banner (`.v52-listening-helper-note`) instead of repeating boilerplate inside every option row.
4. **Pure English Curriculum & Game Tokens**
   - Sentence Builder / Sentence Architect rounds (`A1–C1`) must contain zero Vietnamese diacritics, zero `->` or `|` delimiters, and zero `Unit ` metadata leaks.
   - Grade 1 Unit 1 must remain age-appropriate (no Present Perfect; core vocabulary intact).
5. **Cache-Bust & Build Synchronization**
   - `BUILD_ID` (`backend/server.py`, `scripts/start_preview_8089.ps1`), `#footer-build-id` ([index.html](file:///E:/Zopalish_ULTRA/web_portal/index.html)), `?v=52` asset query parameters (`v47_design_system.css?v=52`, `exams.js?v=52`, `music_studio.js?v=52`, `game_world.js?v=52`), and `CACHE_NAME` `'zopalish-v38-v52'` in [sw.js](file:///E:/Zopalish_ULTRA/web_portal/sw.js) must always be updated together.

---

## 3. Independent QA & Acceptance Workflow

1. **Phase 1 — Test Authoring Before Code Freeze**
   - While authors implement their slices, `qa-verifier` writes [test_v52_regression_gates.py](file:///E:/Zopalish_ULTRA/scripts/test_v52_regression_gates.py) covering all 12 Mandatory Regression Cases (**A–L**) from Master V5.2 Section 27 against `http://127.0.0.1:8089`.
2. **Phase 2 — Isolated Preview Verification**
   - After `exam-media`, `exam-music-ui`, and `ui-shell-ref` post `[done]`, `qa-verifier` cleanly restarts **only port `8089`** (never touching port `8088`), verifies `/health` returns `build_id: "V5.2-20261204-r1"`, and executes:
     - `scripts/test_v52_regression_gates.py` (Gates A–L)
     - `scripts/test_v50_acceptance.py`
     - `scripts/educational_quality_gate.py --strict`
     - `scripts/test_v47_tts_audio.py`
     - `scripts/test_v47_multiuser_isolation.py`
     - `scripts/test_v47_k12_quality_gate.py`
     - `scripts/test_v47_owner_acceptance.py`
     - `scripts/verify_production_package.py`
     - `python -m py_compile` on `backend/*.py` and `node --check` on `web_portal/js/*.js` and `web_portal/sw.js`
3. **Defect Routing & Honest Reporting**
   - Any failure is posted directly to the owning worker (`@exam-media`, `@exam-music-ui`, or `@ui-shell-ref`) without editing another owner's files.
   - Reports (`USER_ISOLATION_REPORT.md`, `PERFORMANCE_REPORT.md`, `OWNER_ACCEPTANCE_REPORT.md`) record only directly observed measurements and **never** self-assign `OWNER ACCEPTED`.
