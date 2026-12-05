# ZOPALISH V5.0 — CLOUD-READY STORAGE ARCHITECTURE

- **Abstraction Interface:** `backend/storage_provider.py` defines `StorageProvider` (`put_file`, `get_file`, `list_files`, `delete_file`, `health_status`).
- **Active Local Implementation:** `LocalStorageProvider` rooted at `E:\Zopalish_ULTRA\Zopalish_Cloud\` (`databases/`, `media/`, `exam_packs/`, `user_exports/`, `backups/`, `manifests/`).
- **Diagnostic Endpoint:** `GET /api/system/storage-status` reports active provider (`local`) and `gdrive_authorized: false`.
- **Dry-Run Snapshot Verification:** `scripts/backup_and_migration_dryrun.py` snapshotted `6` SQLite databases via `.backup()` API into `zopalish_v50_dryrun_20261204_164258.zip` (`37,002,904` bytes), verified SHA-256 checksums and `PRAGMA quick_check` on round-trip extraction.
