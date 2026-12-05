# Zopalish ULTRA — Knowledge Engine Job Recovery & Idempotency Test Report

- **Verified Date (UTC):** `2026-12-05T05:59:02Z`
- **Test Suite:** [`scripts/test_unified_master_e2e.py`](file:///E:/Zopalish_ULTRA/scripts/test_unified_master_e2e.py) (`E2E_EXIT=0`)
- **Backend Engine:** [`backend/knowledge_engine.py`](file:///E:/Zopalish_ULTRA/backend/knowledge_engine.py) (`KnowledgeEngine`, `JOB_STATES`, `/api/admin/knowledge/*`)
- **Exam Blueprint Engine:** [`backend/exam_blueprint_engine.py`](file:///E:/Zopalish_ULTRA/backend/exam_blueprint_engine.py) (`BLUEPRINT_SPECS`, `check_question_duplicates`)
- **Admin UI Console:** [`frontend_next/src/pages/AdminConsolePage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/AdminConsolePage.tsx) (`Kho Tri Thức AI (Knowledge Engine)`)

---

## 1. Multi-Format Ingest & Crash Checkpoint Recovery Results

All checks executed via FastAPI `TestClient` against `server.app` with an isolated temporary SQLite database for `KnowledgeEngine`:

| Test Case | Endpoint / Method | Observed Result |
|---|---|---|
| **Multi-Format Ingest (`.md`, `.csv`, `.json`, `.txt`)** | `POST /api/admin/knowledge/ingest` | `4/4` documents ingested cleanly (`job.state == "PUBLISHED"`, `chunks_indexed >= 1`). |
| **Mid-`INDEXING` Crash Simulation** | `POST /api/admin/knowledge/ingest` (`simulate_crash_at_stage: "INDEXING"`) | Job `kj_6b8ebd97daee` halted cleanly mid-indexing in `state == "RETRY_PENDING"` with checkpoint persisted (`processed_chunks` recorded). |
| **Checkpoint Resume** | `POST /api/admin/knowledge/jobs/{job_id}/resume` | Job `kj_6b8ebd97daee` resumed from checkpoint and completed (`state == "PUBLISHED"`). |
| **Idempotent Re-Ingest Duplicate Prevention** | `POST /api/admin/knowledge/ingest` (same `idempotency_key`) | `chunks_before_reingest == 6`, `chunks_after_reingest == 6`, **`duplicates_added == 0`**. |
| **Exam Blueprint & Duplicate Stem Gate** | `GET /api/admin/knowledge/blueprints`, `POST /api/admin/knowledge/generate-exam` | `11` official blueprints available; `IELTS_AC` generated `8` questions (`is_official_exam: false`, `duplicate_check.passed: true`); explicit duplicate stem test rejected `1/2` duplicate (`exact_duplicates == 1`, `unique_ratio == 0.5`). |

---

## 2. Quarantined Media & Admin RBAC Verification

- **Quarantined Animal Audio Gate (`/api/media/real-library` & `/api/media/coverage-summary`):**
  - `364` total library items inspected; `58` quarantined IDs verified; **`0` quarantined semantic-mismatch audio clips leaked** (`leaked_audio_count: 0`, `audibly_reviewed_count: 0`).
- **Admin RBAC (`401`/`403`):**
  - `8/8` protected endpoints (`/api/admin/knowledge/{inbox,sync-now,intelligence/summary,blueprints,generate-exam}` and `/api/admin/storage-care/{status,dry-run,run}`) returned `401` for anonymous callers and `403` for student callers (including forged `X-User-Role: admin` headers).
