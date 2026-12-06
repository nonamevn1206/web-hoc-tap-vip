# ZOPALISH V24 — DESIGN LOCK, CLOUD LEARNING, PIXEL GAMES & PERFORMANCE RELEASE REPORT (`17.0.0-master`)

- **Release Tag:** `ZOPALISH-V24-20261206`
- **OWNER_ACCEPTED:** `0` (Pending owner review; existing 3D mascot production assets untouched; lightweight 2D Zopa avatar fallback active by default)
- **Service URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Git Branches:** `release/soft-aurora-zopa` -> `main` (commit & deploy SHAs will be recorded immediately after push)
- **Monetization Flag:** `MONETIZATION_ENABLED = false`
- **Verification Reports & Artifacts:**
  - `docs/v24_reports/PERF_BASELINE.json`
  - `docs/v24_reports/PERF_BEFORE_AFTER.json`
  - `docs/v24_reports/V24_TEST_REPORT.md`
  - `frontend_next/public/assets/pixel_games/ASSET_LICENSE_MANIFEST.json`

## Summary of Verified Changes in V24

1. **6-Style UI & Performance Overhaul (`#home` to `#admin`):**
   - Replaced heavy global blur/gradient shell with Busuu primary tokens (`#f5f7fa` / `#101b2d` dark), Apple Editorial rails, Brilliant interactive lesson cards, Linear data tables (`#exams`, `#classroom`, `#admin`), Apple Music Media Studio, and Readwise Reader serif reader (`#stories`).
   - Consolidated sidebar into `7` learner-facing groups + legacy hash aliases in `App.tsx`, mobile bottom bar (`>= 44x44px` touch targets, `0px` overflow at `360px`/`390px`), collapsed `ZopaCompanion` chip, and zero `Turso/V23/V24` jargon leaks.
   - Reduced initial JS gzip bundle by **`-51.95%`** (`304,031 B` -> `146,093 B` / `142.67 KiB`, zero `three`/`phaser`/`ocr` preloads on `#home`), improved mobile CLS (`0.4635` -> `0.0312`) and warm transition p95 (`603.8 ms` -> `210.65 ms`).

2. **Autonomous Visit-Gated Cloud AI & Storage Care 2.0:**
   - Added `POST /api/v24/visit-signal` (`202 Accepted` in `4.09 ms`) driving coalesced background learning with RSS memory (`65%/80%`) and foreground latency guards, SSRF blocking (`19/19` verified), injection sanitization, and atomic publish/rollback with matrix cache invalidation (`test_v24_ai_storage.py`: `10/10 PASS`).
   - Implemented 3-tier Storage Care 2.0 (`PROTECTED`/`REGENERABLE`/`QUARANTINE`), SQLite index optimization + `PRAGMA integrity_check = ok` on all 3 databases, Range `206`/ETag `304`/multi-dir `RangeCachedStaticFiles` (`server.py`), and Animal Sounds audit (`184` species: `106` ready, `48` pending, `30` `no_known_vocalization`).

3. **Smart Classroom Security/Grading P0 Fixes & Real CC0 Phaser 3 Pixel Games:**
   - Enforced `objective_score <= 10.0`, strict `401/403` RBAC isolation, magic-byte/size PDF upload validation, expiring signed `ZQR1:` QR tokens, and Linear classroom UI (verified by Playwright real Teacher/Student E2E + `test_v24_classroom_game.py` `ALL_PASS`).
   - Built **Lexicon: The Hollow** (roguelite, `142.0 FPS` desktop / `144.2 FPS` mobile) and **Aether Village Chronicles** (RPG, `144.6 FPS` desktop) on Phaser 3 with `339` verified CC0 1.0 assets (`Ansimuz GothicVania` & `Kenney Tiny Town / Tiny Dungeon`) and clean score-preserving archival of legacy crude games.

4. **Security & Hygiene Scan (`scripts/scan_repo_secrets_and_rights.py`):**
   - `Working-tree secret matches: 0`, `Git-history secret matches: 0`, `Unexpected PII emails: 0`, `Forbidden tracked files: 0`.
