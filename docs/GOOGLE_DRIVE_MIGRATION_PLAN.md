# ZOPALISH V5.0 — GOOGLE DRIVE MIGRATION PLAN (LOCKED PENDING OWNER APPROVAL)

- **Safety Gate:** `GoogleDriveStorageProvider` in `backend/storage_provider.py` refuses all network/upload/listing operations with `PermissionError` unless environment variable `ZOPALISH_GDRIVE_AUTHORIZED=true` is explicitly set by the owner.
- **Zero Unauthorized Contact:** No Google account authentication, file uploads, or permission changes were performed in this build.
- **Owner Activation Checklist (Future):**
  1. Owner authorizes dedicated Google Cloud project & OAuth client / Service Account outside shared git trees.
  2. Set `ZOPALISH_GDRIVE_AUTHORIZED=true` and `ZOPALISH_STORAGE_PROVIDER=google_drive` in private environment configuration.
  3. Re-run `scripts/backup_and_migration_dryrun.py` and verify checksums in `Zopalish_Cloud/manifests/backup_manifest_latest.json`.
