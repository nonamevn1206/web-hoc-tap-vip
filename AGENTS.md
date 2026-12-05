# Working on Zopalish ULTRA (`E:\Zopalish_ULTRA`)

- **Sole Development Agent (Permanent Decision):** Antigravity is the sole development agent responsible for Zopalish. **Do NOT transfer development back to Codex** and do not build Codex handoff packages.
- **Active Unified Workspace:** `E:\Zopalish_ULTRA` (unified target for future deployment to `https://zopalish.id.vn/`).
- **Protected Read-Only Paths:** Never modify, delete, or overwrite `E:\OmniEnglish_AI`, `E:\Zopalish_CODEX`, or `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE`. Never touch port `8088`.
- **Follow:** `ZOPALISH_MASTER_V4_2.md`, `DESIGN.md`, `ZOPALISH_COMPLETION_MATRIX.md`, `ZOPALISH_IMPLEMENTATION_LEDGER.md`, and `PRODUCTION_READINESS_REPORT.md`.
- **Asset & Rights Discipline:** Keep restricted material (`incoming_resources/`, `.cache/private-audio-v2/`) outside Git, `web_portal/`, APK assets, and Docker images. Only items with `publication_eligible=1` in `data/resource_registry.sqlite` may be published.
- **Production & Billing Safety:** Keep `MONETIZATION_ENABLED=false` unless explicitly authorized by the project owner. Never deploy publicly to `https://zopalish.id.vn/` or alter production DBs/DNS/hosting without explicit approval.
- **Database Layers (`backend/db_registry.py`):** All 6 SQLite read-only layers (`omni_english.db`, `aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`) must remain intact (`PRAGMA integrity_check = ok`) and separate from user progression DBs (`OMNI_USER_DB_PATH` / Turso / Postgres).
