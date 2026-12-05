# Zopalish ULTRA — E:\ Scoped Storage Cleanup Dry-Run Report

- **Generated (UTC):** `2026-12-05T02:29:34.032467+00:00`
- **Audit Script:** [`scripts/audit_e_drive_storage_dryrun.py`](file:///E:/Zopalish_ULTRA/scripts/audit_e_drive_storage_dryrun.py)
- **Execution Mode:** **100% READ-ONLY DRY-RUN** (zero files deleted, moved, or mutated on audited paths)
- **Scoped Targets:** `E:\Zopalish_ULTRA`, `E:\Zopalish_ULTRA_Backups`, `E:\Zopalish_CODEX`, `E:\OmniEnglish_AI`, `E:\Zopalish_Patches`, plus sibling `E:\Zopalish_*` directories and root `E:\Zopalish_*.zip` archives (unrelated personal folders excluded).
- **Protected Exclusion:** `E:\Zopalish_PRIVATE_SECRETS_DO_NOT_SHARE` recorded solely as `PROTECTED` (never traversed, hashed, or read); `.env` / `*.key` contents never read or exposed.

---

## 1. Consolidated Measured Totals & Recoverable Space

| Metric | Files | Bytes | MB | GB |
|---|---:|---:|---:|---:|
| **Total Audited Scoped Storage** | `38,936` | `21,599,213,825` | `20,598.62` | `20.1158` |
| **Immediate Safe Recoverable (`SAFE_REBUILDABLE` + `EXACT_DUPLICATE`)** | `26,958` | `8,331,035,610` | `7,945.09` | `7.7589` |
| **Total Potential Recoverable (Incl. `OBSOLETE_BUILD` + Cold-Archivable `ARCHIVE_REQUIRED`)** | `—` | `17,148,833,850` | `16,354.40` | `15.9711` |

### Breakdown by Classification

| Classification | Plan Rows | Files | Measured Bytes | Measured MB | Measured GB | Recoverable MB |
|---|---:|---:|---:|---:|---:|---:|
| `SAFE_REBUILDABLE` | `15` | `26,957` | `8,323,998,830` | `7,938.38` | `7.7523` | `7,938.38` |
| `EXACT_DUPLICATE` | `1` | `1` | `7,036,780` | `6.71` | `0.0066` | `6.71` |
| `OBSOLETE_BUILD` | `7` | `2,466` | `1,566,046,864` | `1,493.50` | `1.4585` | `1,493.50` |
| `ARCHIVE_REQUIRED` | `21` | `1,632` | `10,642,551,914` | `10,149.53` | `9.9116` | `6,915.81` |
| `DEPENDENCY_REQUIRED` | `10` | `7,243` | `718,459,788` | `685.18` | `0.6691` | `0.00` |
| `PROTECTED` | `4` | `637` | `341,119,649` | `325.32` | `0.3177` | `0.00` |
| `UNKNOWN` | `0` | `0` | `0` | `0.00` | `0.0000` | `0.00` |

### Breakdown by Root Scope

| Scope | Files | Measured Bytes | Measured MB | Measured GB | Recoverable MB |
|---|---:|---:|---:|---:|---:|
| `E:\Zopalish_ULTRA` | `12,160` | `4,324,324,175` | `4,124.00` | `4.0273` | `2,085.05` |
| `E:\Zopalish_ULTRA_Backups` | `25` | `6,539,752,751` | `6,236.79` | `6.0906` | `4,760.98` |
| `E:\Zopalish_CODEX` | `10,670` | `8,679,280,733` | `8,277.21` | `8.0832` | `7,951.89` |
| `E:\OmniEnglish_AI` | `15,782` | `1,570,492,159` | `1,497.74` | `1.4626` | `1,093.60` |
| `E:\Zopalish_Patches` | `58` | `6,930,204` | `6.61` | `0.0065` | `6.61` |
| `E:\Sibling_Zopalish` | `241` | `478,433,803` | `456.27` | `0.4456` | `456.27` |

---

## 2. Critical Hidden Dependencies (DO NOT BREAK)

Mapped in [`docs/STORAGE_DEPENDENCY_GRAPH.json`](file:///E:/Zopalish_ULTRA/docs/STORAGE_DEPENDENCY_GRAPH.json):

| Dependency Target | Classification | Measured Size | Dependents | Impact if Deleted |
|---|---|---:|---|---|
| `E:\OmniEnglish_AI\.venv` | `DEPENDENCY_REQUIRED` | `79.63 MB` | `E:\Zopalish_ULTRA\START_ZOPALISH.bat`; `E:\Zopalish_ULTRA\scripts\start_preview_8089.ps1`; `E:\Zopalish_CODEX\START_ZOPALISH.bat` | CRITICAL BREAKAGE: Zopalish_ULTRA has no local .venv; deleting E:\OmniEnglish_AI\.venv stops local server startup and all Python scripts. |
| `E:\OmniEnglish_AI\.gradle_cache` | `SAFE_REBUILDABLE` | `869.57 MB` | `E:\Zopalish_ULTRA\android_app\README_ANDROID.md` | LOW (Rebuildable): Android Gradle cache re-downloads dependencies from Google/Maven if GRADLE_USER_HOME is set to E:\OmniEnglish_AI\.gradle_cache; current active Gradle dist is also cached under C:\Users\ASUS\.gradle. |
| `E:\Zopalish_ULTRA\.cache\v09` | `DEPENDENCY_REQUIRED` | See plan | `E:\Zopalish_ULTRA\backend\server.py`; `E:\Zopalish_ULTRA\backend\arena_multiplayer_routes.py`; `E:\Zopalish_ULTRA\backend\music_timing_routes.py` | MEDIUM: START_ZOPALISH.bat sets ZOPALISH_V09_STAGE=1 which reads .cache/v09/curriculum.db if staged. |
| `E:\Zopalish_ULTRA\.cache\v43_preview` | `DEPENDENCY_REQUIRED` | See plan | `E:\Zopalish_ULTRA\scripts\start_preview_8089.ps1`; `E:\Zopalish_ULTRA\START_ZOPALISH_PREVIEW_8089.bat` | LOW/MEDIUM: Resets isolated preview user database used by START_ZOPALISH_PREVIEW_8089.bat (OMNI_USER_DB_PATH). |
| `E:\Zopalish_ULTRA\.cache\dev_jwt_secret.key` | `PROTECTED` | See plan | `E:\Zopalish_ULTRA\backend\server.py`; `E:\Zopalish_ULTRA\backend\admin_console_routes.py`; `E:\Zopalish_ULTRA\backend\arena_multiplayer_routes.py` | Regenerated automatically in dev mode, but invalidates active local dev JWT sessions. |
| `E:\OmniEnglish_AI\data\omni_english.db` | `OBSOLETE_BUILD` | See plan | `E:\Zopalish_ULTRA\backend\v21_mega_content_builder.py (offline seeder only, NOT imported by server.py)` | ZERO impact on Zopalish_ULTRA production/preview runtime (runtime uses E:\Zopalish_ULTRA\data\omni_english.db). |
| `E:\Zopalish_ULTRA_Backups` | `ARCHIVE_REQUIRED` | See plan | `E:\Zopalish_ULTRA\backend\admin_console_routes.py (read-only telemetry listing in /api/admin/deployment-center)` | Removing ALL archives eliminates local disaster-recovery checkpoints; keep latest 3 checkpoints and archive/prune older checkpoints. |

---

## 3. Exact Byte-for-Byte Duplicate Findings (Verified SHA-256)

- **Duplicate Groups Detected:** `848`
- **Total Redundant Duplicate Bytes:** `2,506,118,853` bytes (`2,390.02` MB)

| SHA-256 (Prefix) | Size (Bytes) | Copies | Wasted MB | Canonical Keep Path | Redundant Copy Sample |
|---|---:|---:|---:|---|---|
| `DFE9484D4EE7B464...` | `639,872,930` | `2` | `610.23` | `E:\Zopalish_CODEX\incoming_resources\Ielts listening strategies-20250212T073903Z-001.zip` | `E:\Zopalish_ULTRA\incoming_resources\Ielts listening strategies-20250212T073903Z-001.zip` |
| `0BBCFB6481C38EF0...` | `108,682,344` | `2` | `103.65` | `E:\Zopalish_CODEX\incoming_resources\IELTS 19 Audio (2).zip` | `E:\Zopalish_ULTRA\incoming_resources\IELTS 19 Audio (2).zip` |
| `0C9C65CD80505D61...` | `91,795,456` | `2` | `87.54` | `E:\OmniEnglish_AI\data\omni_english.db` | `E:\Zopalish_CODEX\data\omni_english.db` |
| `24EB6C29DED1A694...` | `91,361,280` | `2` | `87.13` | `E:\OmniEnglish_AI\backups\omni_english_pre_v05.db` | `E:\Zopalish_CODEX\backups\omni_english_pre_v05.db` |
| `2CE797A0F88D7F06...` | `87,638,016` | `2` | `83.58` | `E:\Zopalish_CODEX\.cache\v2-audio-tools\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe` | `E:\Zopalish_ULTRA\.cache\v2-audio-tools\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe` |
| `DD6C188DDF45996A...` | `86,119,481` | `2` | `82.13` | `E:\Zopalish_CODEX\incoming_resources\basic-ielts-listening3.rar` | `E:\Zopalish_ULTRA\incoming_resources\basic-ielts-listening3.rar` |
| `7965346740F879E3...` | `79,670,337` | `2` | `75.98` | `E:\Zopalish_CODEX\incoming_resources\basic-ielts-listening2.rar` | `E:\Zopalish_ULTRA\incoming_resources\basic-ielts-listening2.rar` |
| `37FF6AE73866C35D...` | `74,855,079` | `2` | `71.39` | `E:\Zopalish_CODEX\incoming_resources\basic-ielts-listening1.rar` | `E:\Zopalish_ULTRA\incoming_resources\basic-ielts-listening1.rar` |
| `020735C4D5C38B49...` | `46,682,356` | `2` | `44.52` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\020735c4d5c38b498f8316028c08e94b8e39a01dc42e5c51c7477259d8f3afb1.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\020735c4d5c38b498f8316028c08e94b8e39a01dc42e5c51c7477259d8f3afb1.mp3` |
| `FE58BC6E2B98FCD0...` | `45,809,031` | `2` | `43.69` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\fe58bc6e2b98fcd009558093b7bd9bbd34ff8e650ba1b33c61967e20b1ad781c.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\fe58bc6e2b98fcd009558093b7bd9bbd34ff8e650ba1b33c61967e20b1ad781c.mp3` |
| `95B578CF29C5D646...` | `45,701,197` | `2` | `43.58` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\95b578cf29c5d646c2b5cf4750c2e7fd1b1b0eab7e7e332114bddd24940c090a.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\95b578cf29c5d646c2b5cf4750c2e7fd1b1b0eab7e7e332114bddd24940c090a.mp3` |
| `7A694A922FBB0A63...` | `44,700,603` | `2` | `42.63` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\7a694a922fbb0a63f4ba16c33d5fcae00d78b8f3d9ee299f2719c458fd8e1d61.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\7a694a922fbb0a63f4ba16c33d5fcae00d78b8f3d9ee299f2719c458fd8e1d61.mp3` |
| `84752B3184D53857...` | `42,012,289` | `2` | `40.07` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\84752b3184d53857ff71e2fb20c8037f079a9bbc7cb32698ea983cff67a2df8c.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\84752b3184d53857ff71e2fb20c8037f079a9bbc7cb32698ea983cff67a2df8c.mp3` |
| `A71DD15E519F9EA4...` | `41,643,022` | `2` | `39.71` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\a71dd15e519f9ea405b5ecf787a9c8164fe91e95129e6bc11a00d9b40d3ae86b.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\a71dd15e519f9ea405b5ecf787a9c8164fe91e95129e6bc11a00d9b40d3ae86b.mp3` |
| `8894DEAE008A7D31...` | `40,773,458` | `2` | `38.88` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\8894deae008a7d313a176fe90f6fc920ed867c316313fc40613e8ac999446bf0.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\8894deae008a7d313a176fe90f6fc920ed867c316313fc40613e8ac999446bf0.mp3` |
| `D56576969CDA73A7...` | `39,688,854` | `2` | `37.85` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\d56576969cda73a7a376fbe40b3ef95a22f1e041358818d3ae0df25ee1fca348.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\d56576969cda73a7a376fbe40b3ef95a22f1e041358818d3ae0df25ee1fca348.mp3` |
| `55F87AFC6A9F75A1...` | `39,274,448` | `2` | `37.46` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\55f87afc6a9f75a1cb2987b062625c2a846a7e70df324c55b707ad34b22bdef2.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\55f87afc6a9f75a1cb2987b062625c2a846a7e70df324c55b707ad34b22bdef2.mp3` |
| `0E3DA033039D7C9F...` | `38,708,949` | `2` | `36.92` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\0e3da033039d7c9fe4095c9b2442bb23e82400f59b0f46bc9bba00168bf57419.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\0e3da033039d7c9fe4095c9b2442bb23e82400f59b0f46bc9bba00168bf57419.mp3` |
| `0651360B7BE2A754...` | `38,536,541` | `2` | `36.75` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\0651360b7be2a7543c902de7c44282cfc54bced5193ce61ad8608eba6317e914.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\0651360b7be2a7543c902de7c44282cfc54bced5193ce61ad8608eba6317e914.mp3` |
| `410B597B3373E360...` | `38,064,456` | `2` | `36.30` | `E:\Zopalish_CODEX\.cache\private-audio-v2\objects\410b597b3373e3604d10b96458f70eb674b1995b5b917e17de689bf45001048c.mp3` | `E:\Zopalish_ULTRA\.cache\private-audio-v2\objects\410b597b3373e3604d10b96458f70eb674b1995b5b917e17de689bf45001048c.mp3` |

---

## 4. Archive & Checkpoint Inventory Summary

Full inventory with SHA-256 checksums saved in [`docs/ARCHIVE_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/ARCHIVE_MANIFEST.json):
- **Total Tracked Archives/Snapshots:** `62` files (`7,615.01` MB / `7.4365` GB)
- **Recommended Keep-Local (`KEEP_LATEST` + `KEEP_PRE_OVERHAUL`):** `1,620.67` MB
- **Cold-Archive / Prune Candidates:** `5,994.34` MB (`5.8538` GB)

---

## 5. Top Cleanup Candidates (`docs/STORAGE_CLEANUP_PLAN.csv`)

| ID | Scope | Path | Classification | Size (MB) | Recoverable (MB) | Recommended Action |
|---|---|---|---|---:|---:|---|
| `SC-039` | `E:\Zopalish_CODEX` | `E:\Zopalish_CODEX\.cache` | `SAFE_REBUILDABLE` | `6,764.60` | `6,764.60` | `PRUNE_LEGACY_CACHE` |
| `SC-038` | `E:\Zopalish_ULTRA_Backups` | `E:\Zopalish_ULTRA_Backups` | `ARCHIVE_REQUIRED` | `4,760.98` | `4,760.98` | `ARCHIVE_COLD_OR_PRUNE_SUPERSEDED` |
| `SC-041` | `E:\Zopalish_CODEX` | `E:\Zopalish_CODEX` | `OBSOLETE_BUILD` | `1,187.29` | `1,187.29` | `ARCHIVE_THEN_PRUNE_SUPERSEDED_WORKSPACE` |
| `SC-029` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\incoming_resources` | `ARCHIVE_REQUIRED` | `943.45` | `943.45` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-043` | `E:\OmniEnglish_AI` | `E:\OmniEnglish_AI\.gradle_cache` | `SAFE_REBUILDABLE` | `869.57` | `869.57` | `PRUNE_ONLY_IF_GRADLED_ELSEWHERE` |
| `SC-024` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\data\backups` | `ARCHIVE_REQUIRED` | `506.91` | `506.91` | `ARCHIVE_COLD_AND_PRUNE_OLDER_SNAPSHOTS` |
| `SC-050` | `E:\Sibling_Zopalish` | `E:\Zopalish_Codex_Handoff` | `ARCHIVE_REQUIRED` | `390.28` | `390.28` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-017` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\.cache\oss_candidates` | `OBSOLETE_BUILD` | `153.42` | `153.42` | `ARCHIVE_OR_PRUNE` |
| `SC-048` | `E:\OmniEnglish_AI` | `E:\OmniEnglish_AI` | `OBSOLETE_BUILD` | `136.77` | `136.77` | `ARCHIVE_LEGACY_APP_KEEP_VENV_AND_ENV` |
| `SC-001` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\frontend_next\node_modules` | `SAFE_REBUILDABLE` | `108.18` | `108.18` | `SAFE_DRYRUN_PRUNE_IF_NOT_DEV_OR_REBUILD_VIA_NPM_CI` |
| `SC-025` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\backups` | `ARCHIVE_REQUIRED` | `87.13` | `87.13` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-047` | `E:\OmniEnglish_AI` | `E:\OmniEnglish_AI\backups` | `ARCHIVE_REQUIRED` | `87.13` | `87.13` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-016` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\.cache\v2-audio-tools` | `SAFE_REBUILDABLE` | `83.62` | `83.62` | `PRUNE_IF_NOT_REBUILDING_AUDIO` |
| `SC-026` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\Zopalish_Cloud\backups` | `ARCHIVE_REQUIRED` | `70.64` | `70.64` | `KEEP_LATEST_PRUNE_OLDER` |
| `SC-015` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\.cache\v2-wheel-cache` | `SAFE_REBUILDABLE` | `29.82` | `29.82` | `PRUNE_CACHE` |
| `SC-020` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\.cache\gutenberg_texts` | `SAFE_REBUILDABLE` | `25.84` | `25.84` | `PRUNE_OR_ARCHIVE` |
| `SC-006` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\android_app\app\build` | `SAFE_REBUILDABLE` | `23.23` | `23.23` | `PRUNE_VIA_GRADLE_CLEAN` |
| `SC-051` | `E:\Sibling_Zopalish` | `E:\Zopalish_FINAL_Implementation_Kit` | `ARCHIVE_REQUIRED` | `21.24` | `21.24` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-054` | `E:\Sibling_Zopalish` | `E:\Zopalish_FINAL_Implementation_Kit.zip` | `ARCHIVE_REQUIRED` | `20.50` | `20.50` | `ARCHIVE_COLD_OR_PRUNE` |
| `SC-021` | `E:\Zopalish_ULTRA` | `E:\Zopalish_ULTRA\.cache\lexical_sources` | `SAFE_REBUILDABLE` | `14.22` | `14.22` | `PRUNE_OR_ARCHIVE` |
