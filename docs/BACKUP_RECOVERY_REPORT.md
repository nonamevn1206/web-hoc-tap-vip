# Zopalish — Backup, Snapshot & Recovery Verification Report

- **Audited Date (UTC):** `2026-12-05T02:29:00Z`
- **Storage Layer:** [`backend/storage_provider.py`](file:///E:/Zopalish_ULTRA/backend/storage_provider.py)
- **Dry-Run & Integrity Scripts:** [`scripts/backup_and_migration_dryrun.py`](file:///E:/Zopalish_ULTRA/scripts/backup_and_migration_dryrun.py), [`scripts/backup_and_rollback.py`](file:///E:/Zopalish_ULTRA/scripts/backup_and_rollback.py)
- **Latest Cloud Dry-Run Manifest:** [`Zopalish_Cloud/manifests/backup_manifest_latest.json`](file:///E:/Zopalish_ULTRA/Zopalish_Cloud/manifests/backup_manifest_latest.json)
- **Full 62-File Archive SHA-256 Manifest:** [`docs/ARCHIVE_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/ARCHIVE_MANIFEST.json)

---

## 1. Observed Local Backup & Checkpoint Inventory

All counts, sizes, and SHA-256 digests were measured directly on disk (see [`docs/ARCHIVE_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/ARCHIVE_MANIFEST.json) for all `62` inventoried archive/snapshot files totaling `7,615.01` MB / `7.4365` GB):

### A. External Release & Checkpoint Archives (`E:\Zopalish_ULTRA_Backups\`)
- **Total Files:** `25` ZIP archives (`6,539,752,751` bytes / `6,236.79` MB; excluded from git/Docker)
- **Latest 3 Checkpoints (`KEEP_LATEST`):**
  - `checkpoint_20261205_091522_post_outage_placement_roadmap_rc.zip` — `521,835,737` bytes (`2026-12-05 09:15` local)
  - `checkpoint_20261205_082639_zopa_living_world_rc.zip` — `521,351,914` bytes (`2026-12-05 08:26` local)
  - `checkpoint_20261205_075943_liquid_glass_release_rc.zip` — `504,311,809` bytes (`2026-12-05 07:59` local)
- **Earlier Archives (`22` files, `4,760.98` MB):** Historical `v41`–`overhaul_final` checkpoints and `2` `Zopalish_ULTRA_Codex_Handoff_*.zip` packages (`ARCHIVE_COLD_OR_PRUNE_SUPERSEDED`).

### B. Pre-Mutation Database Backups (`E:\Zopalish_ULTRA\data\backups\`)
- **Total Files:** `24` files (`646,361,765` bytes / `616.42` MB total)
- **`pre_overhaul_20261205/` (`KEEP_PRE_OVERHAUL`, `109.51` MB):**
  - `omni_english.db` — `95,219,712` bytes
  - `ultra_exam_bank.sqlite` — `19,390,464` bytes
  - `aptis_practice.sqlite` — `217,088` bytes
- **Root `data/backups/` (`21` files, `506.91` MB):** Pre-v58, pre-stories, pre-preschool, and sense-repair SQLite/JSON snapshots (`ARCHIVE_COLD_AND_PRUNE_OLDER_SNAPSHOTS`).

### C. Cloud Staging Dry-Run Archives (`E:\Zopalish_ULTRA\Zopalish_Cloud\backups\`)
- `zopalish_v50_dryrun_20261204_194852.zip` — `37,071,304` bytes (`KEEP_LATEST`)
- `zopalish_v50_dryrun_20261204_164258.zip` — `37,002,904` bytes (`ARCHIVE_COLD_OR_PRUNE`)

---

## 2. Dry-Run Snapshot & Round-Trip Restore Manifest

Observed in [`Zopalish_Cloud/manifests/backup_manifest_latest.json`](file:///E:/Zopalish_ULTRA/Zopalish_Cloud/manifests/backup_manifest_latest.json):
- **Generated At:** `2026-12-04T19:48:55.948254`
- **Provider:** `local` (`gdrive_authorized: false`, `gdrive_blocked_verified: true`)
- **Archive:** `zopalish_v50_dryrun_20261204_194852.zip` (`37,071,304` bytes)
- **Archive SHA-256:** `8d1f0e3b662eee16d59a27facf886bb2630c066c6cac68e20cd033a06e5b98c3`
- **Databases Snapshotted & Verified (`6 / 6` via SQLite `.backup()` + `PRAGMA quick_check` + SHA-256 round-trip extract):**

| Database | Manifest Snapshot Bytes | Manifest SHA-256 | Current Live Size (`db_registry`) |
|---|---:|---|---:|
| `omni_english.db` | `91,906,048` | `b555e48c761fe7f3a1e24b63d3729b16fa7ae2a257754225125d8c4d2abece66` | `93,564.0 KB` |
| `ultra_curriculum.sqlite` | `4,153,344` | `9c26d5efdc4e5b40363a8c14ad42385b9580069f9bb7677ae4c0a2b6577cba0a` | `5,872.0 KB` |
| `ultra_exam_bank.sqlite` | `19,357,696` | `d254a1ad82621e030c4951a8384d027adc078025a1f85e7dfd93ec5aeefd92ea` | `19,400.0 KB` |
| `aptis_practice.sqlite` | `217,088` | `baa236070a02d9004da22d38ef8412d35c94951ec4cfb4f85948908208d5d836` | `252.0 KB` |
| `resource_registry.sqlite` | `1,482,752` | `7cdf5ddbfddd9f0011b1c7b317741106c6296c7871bcceb55ea6ca66a0240da2` | `1,448.0 KB` |
| `vocab_vi_overlay.sqlite` | `23,216,128` | `27f7591a1e5434980b509299641101a135f822cd41e03a35c3245bd99b15dbe8` | `169,392.0 KB` |

> [!NOTE]
> Live SQLite databases in `data/` (notably `vocab_vi_overlay.sqlite` and `ultra_curriculum.sqlite`) expanded after the `2026-12-04T19:48:55` dry-run snapshot. Re-run `scripts/backup_and_migration_dryrun.py` before final release sign-off to refresh `backup_manifest_latest.json`.

---

## 3. Canonical 19-Folder `ZOPALISH_CLOUD` Structure & Google Drive Lock

Defined in `ZOPALISH_CLOUD_FOLDERS` inside [`backend/storage_provider.py`](file:///E:/Zopalish_ULTRA/backend/storage_provider.py) and verified via `get_cloud_blueprint()` (`folder_count: 19`). Remote synchronization remains **Not Authorized (`ZOPALISH_GDRIVE_AUTHORIZED=false`)** — `GoogleDriveStorageProvider._require_auth()` verified raising `PermissionError`:

1. `01_DATABASE_SNAPSHOTS` (`databases`) — Consistent SQLite `.backup()` snapshots of core curriculum & exam databases
2. `02_USER_DB_EXPORTS` (`user_exports`) — Per-user Turso/SQLite progress, SRS decks & study history exports
3. `03_EXAM_BANKS` (`exam_packs`) — Verified IELTS, TOEIC, Aptis ESOL, Cambridge & K12 exam packages
4. `04_EXAM_QUARANTINE` (`exam_packs`) — Quarantined duplicate/template exam rows & forensic CSV reports
5. `05_CURRICULUM_PACKS` (`databases`) — K12 units, CEFR A1-C2 grammar, Writing Academy & transformation banks
6. `06_VOCAB_DICTIONARIES` (`databases`) — 261k+ vocabulary FTS5 lexicon & Vietnamese morphological overlay DB
7. `07_PRESCHOOL_ASSETS` (`media`) — Preschool SVG/raster illustrations, phonics cards & melody JSON
8. `08_STORY_ILLUSTRATIONS` (`media`) — Editorial storybook covers, chapter scenes & bilingual reader art
9. `09_TOEIC_EXAM_MEDIA` (`media`) — Verified CC0/editorial TOEIC Part 1 photos & exam visual stimuli
10. `10_AUDIO_TTS_CACHE` (`media`) — Pre-generated IPA, edge-tts & exam listening audio bundles
11. `11_MUSIC_KARAOKE_PACKS` (`media`) — 82-track US-UK music timing JSON & karaoke sync metadata
12. `12_VIDEO_TRANSCRIPTS` (`exam_packs`) — YouTube & podcast caption packs + interactive video exercise bundles
13. `13_GAME_WORLDS` (`media`) — Offline MIT arcade game bundles & game world scenario assets
14. `14_ZOPA_COMPANION_ART` (`media`) — Zopa Dolphin mascot illustrations, underwater sanctuaries & accessories
15. `15_ANDROID_RELEASES` (`backups`) — Versioned Android APK builds, checksums & release metadata
16. `16_FRONTEND_DIST_BUNDLES` (`backups`) — Compiled React/Vite production bundles (`frontend_next/dist`)
17. `17_AUDIT_AND_MANIFESTS` (`manifests`) — SHA-256 asset, license, integrity & release verification manifests
18. `18_BACKUP_ARCHIVES` (`backups`) — Compressed ZIP pre-overhaul & release checkpoint archives
19. `19_RECOVERY_CHECKPOINTS` (`backups`) — Verified rollback snapshots & `PRAGMA quick_check` recovery proofs

---

## 4. Rollback & Recovery Procedure

1. **Pre-Rollback Verification:** `scripts/backup_and_rollback.py --action restore --src <backup.sqlite> --dest <target.sqlite> --sha256 <expected>` verifies the SHA-256 checksum before touching the destination file.
2. **Atomic Staging:** Restores via `sqlite3.Connection.backup()` into `<target>.rollback.tmp`, runs `PRAGMA integrity_check` (`== "ok"`), and only then replaces `<target>`.
3. **Production User DB Caution (`cloud_user_db.py`):** In Render free-tier Linux containers, local filesystem writes outside external Turso (`TURSO_DATABASE_URL`) or Postgres (`DATABASE_URL`) are ephemeral across restarts. Tier-3 scoped Drive vault sync (`backup_to_scoped_gdrive_vault`) stays strictly no-op on Windows (`os.name == "nt"`) and whenever `GDRIVE_SERVICE_ACCOUNT_JSON` / `GDRIVE_FOLDER_ID` are unset.
