from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
V05_ROOT = PROJECT_ROOT / "Zopalish_Database_v05" / "zopalish_v05"
V05_DB = V05_ROOT / "english.sqlite3"
CATALOG_SQL = V05_ROOT / "catalog_migration.sql"
PHOTO_MANIFEST = V05_ROOT / "reference" / "photo_manifest.json"
LEGACY_AUDIT = V05_ROOT / "reference" / "legacy_audit.json"
LIVE_DB = PROJECT_ROOT / "data" / "omni_english.db"
BACKUP_DIR = PROJECT_ROOT / "backups"
CACHE_DIR = PROJECT_ROOT / ".cache"
MEDIA_OUT_AUDIO = PROJECT_ROOT / "web_portal" / "assets" / "v05" / "audio"
MEDIA_OUT_PHOTOS = PROJECT_ROOT / "web_portal" / "assets" / "v05" / "photos"
CHECKPOINT_PATH = PROJECT_ROOT / "backend" / "v05_checkpoint.json"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _norm_hash(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip().lower())
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]


def stage_verified_v05_media() -> dict[str, dict]:
    MEDIA_OUT_AUDIO.mkdir(parents=True, exist_ok=True)
    MEDIA_OUT_PHOTOS.mkdir(parents=True, exist_ok=True)

    photo_meta_by_name: dict[str, dict] = {}
    if PHOTO_MANIFEST.exists():
        for entry in json.loads(PHOTO_MANIFEST.read_text(encoding="utf-8")):
            fname = Path(entry["path"]).name
            photo_meta_by_name[fname] = entry

    copied: dict[str, dict] = {}
    src_audio_dir = V05_ROOT / "assets" / "audio"
    if src_audio_dir.exists():
        for mp3 in sorted(src_audio_dir.glob("*.mp3")):
            dst = MEDIA_OUT_AUDIO / mp3.name
            if not dst.exists() or dst.stat().st_size != mp3.stat().st_size:
                shutil.copy2(mp3, dst)
            copied[f"assets/audio/{mp3.name}"] = {
                "local_url": f"/assets/v05/audio/{mp3.name}",
                "sha256": _sha256_file(dst),
                "bytes": dst.stat().st_size,
                "exists": True,
                "synthetic_audio": True,
                "disclosure": "Audio tổng hợp (Synthetic TTS — không phải băng thi chính thức)",
            }

    src_photos_dir = V05_ROOT / "assets" / "photos"
    if src_photos_dir.exists():
        for png in sorted(src_photos_dir.glob("*.png")):
            dst = MEDIA_OUT_PHOTOS / png.name
            if not dst.exists() or dst.stat().st_size != png.stat().st_size:
                shutil.copy2(png, dst)
            sha = _sha256_file(dst)
            pm = photo_meta_by_name.get(png.name, {})
            if pm.get("sha256") and pm["sha256"] != sha:
                raise RuntimeError(f"Photo SHA-256 mismatch for {png.name}: {sha} != {pm['sha256']}")
            copied[f"assets/photos/{png.name}"] = {
                "local_url": f"/assets/v05/photos/{png.name}",
                "sha256": sha,
                "bytes": dst.stat().st_size,
                "exists": True,
                "synthetic_audio": False,
                "credit": pm.get("credit", ""),
                "license": pm.get("license", "CC0-1.0"),
                "source": pm.get("source", ""),
            }
    return copied


def _strip_sql_txn(sql_text: str) -> str:
    lines = []
    for ln in sql_text.splitlines():
        st = ln.strip().upper()
        if st in ("BEGIN;", "COMMIT;"):
            continue
        lines.append(ln)
    return "\n".join(lines)


def apply_v05_migration(target_db: Path, staged_media: dict[str, dict]) -> dict:
    src = sqlite3.connect(str(V05_DB))
    src.row_factory = sqlite3.Row
    dst = sqlite3.connect(str(target_db))
    dst.row_factory = sqlite3.Row
    dst.execute("PRAGMA foreign_keys = ON;")

    try:
        # 1. Apply catalog_migration.sql (idempotent: CREATE TABLE IF NOT EXISTS + INSERT OR IGNORE)
        sql_body = _strip_sql_txn(CATALOG_SQL.read_text(encoding="utf-8"))
        dst.executescript(sql_body)
        dst.execute("PRAGMA foreign_keys = ON;")

        # Add FKs / lookup table if needed & verify grade_source_map FK integrity manually + PRAGMA
        # Ensure governance & additive tables exist
        dst.executescript(
            """
            CREATE TABLE IF NOT EXISTS v05_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL,
                notes TEXT
            );
            CREATE TABLE IF NOT EXISTS v05_lessons (
                id TEXT PRIMARY KEY,
                level_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                data_json TEXT NOT NULL,
                audio_url TEXT DEFAULT '',
                content_hash TEXT DEFAULT '',
                validation_status TEXT DEFAULT 'rights_verified'
            );
            CREATE TABLE IF NOT EXISTS v05_practice_groups (
                id TEXT PRIMARY KEY,
                exam TEXT NOT NULL,
                skill TEXT NOT NULL,
                part TEXT NOT NULL,
                data_json TEXT NOT NULL,
                audio_url TEXT DEFAULT '',
                validation_status TEXT DEFAULT 'rights_verified'
            );
            CREATE TABLE IF NOT EXISTS v05_practice_items (
                id TEXT PRIMARY KEY,
                group_id TEXT NOT NULL REFERENCES v05_practice_groups(id) ON DELETE CASCADE,
                type TEXT NOT NULL,
                prompt TEXT NOT NULL,
                answer_json TEXT NOT NULL,
                data_json TEXT NOT NULL,
                content_hash TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS v05_media (
                id TEXT PRIMARY KEY,
                data_json TEXT NOT NULL,
                local_url TEXT DEFAULT '',
                sha256 TEXT DEFAULT '',
                file_exists INTEGER DEFAULT 0,
                disclosure TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS v05_official_sources (
                id TEXT PRIMARY KEY,
                data_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS v05_scoring_policy (
                exam TEXT PRIMARY KEY,
                data_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS v05_import_policy (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS v05_content_hashes (
                table_name TEXT NOT NULL,
                record_id TEXT NOT NULL,
                normalized_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                PRIMARY KEY (table_name, record_id)
            );
            CREATE TABLE IF NOT EXISTS v05_quarantine (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_table TEXT NOT NULL,
                record_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                quarantined_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sc_kind ON source_catalog(kind);
            CREATE INDEX IF NOT EXISTS idx_sc_access ON source_catalog(access_mode);
            CREATE INDEX IF NOT EXISTS idx_cu_v05_grade ON curriculum_units_v05(grade_id);
            CREATE INDEX IF NOT EXISTS idx_gsm_grade ON grade_source_map(grade_id);
            CREATE INDEX IF NOT EXISTS idx_v05_pg_exam ON v05_practice_groups(exam, skill);
            """
        )

        # 2. Import verified v0.5 tables cleanly (INSERT OR IGNORE for idempotency)
        hash_rows: list[tuple[str, str, str, str]] = []

        for r in src.execute("SELECT id, level_id, topic, data_json FROM lessons").fetchall():
            d = json.loads(r["data_json"] or "{}")
            ap = (
                d.get("audio_path")
                or (d.get("audio") or {}).get("path")
                or (d.get("listening") or {}).get("audio", {}).get("path")
                or f"assets/audio/{r['id']}.mp3"
            )
            m_info = staged_media.get(ap, {})
            local_url = m_info.get("local_url", "")
            ch = _norm_hash(f"{r['level_id']}|{r['topic']}|{r['data_json']}")
            dst.execute(
                "INSERT OR REPLACE INTO v05_lessons(id, level_id, topic, data_json, audio_url, content_hash, validation_status) VALUES (?, ?, ?, ?, ?, ?, 'rights_verified')",
                (r["id"], r["level_id"], r["topic"], r["data_json"], local_url, ch),
            )
            hash_rows.append(("v05_lessons", str(r["id"]), ch, "publishable"))

        for r in src.execute("SELECT id, exam, skill, part, data_json FROM practice_groups").fetchall():
            d = json.loads(r["data_json"] or "{}")
            ap = d.get("audio_path") or (d.get("audio") or {}).get("path") or f"assets/audio/{r['id']}.mp3"
            m_info = staged_media.get(ap, {})
            dst.execute(
                "INSERT OR REPLACE INTO v05_practice_groups(id, exam, skill, part, data_json, audio_url, validation_status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (r["id"], r["exam"], r["skill"], r["part"], r["data_json"], m_info.get("local_url", ""), "rights_verified"),
            )

        for r in src.execute("SELECT id, group_id, type, prompt, answer_json, data_json FROM practice_items").fetchall():
            ch = _norm_hash(f"{r['group_id']}|{r['type']}|{r['prompt']}")
            dst.execute(
                "INSERT OR IGNORE INTO v05_practice_items(id, group_id, type, prompt, answer_json, data_json, content_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (r["id"], r["group_id"], r["type"], r["prompt"], r["answer_json"], r["data_json"], ch),
            )
            hash_rows.append(("v05_practice_items", str(r["id"]), ch, "publishable"))

        missing_media = 0
        for r in src.execute("SELECT id, data_json FROM media").fetchall():
            d = json.loads(r["data_json"] or "{}")
            rel_path = str(d.get("path") or "")
            m_info = staged_media.get(rel_path)
            if not m_info:
                missing_media += 1
            dst.execute(
                "INSERT OR IGNORE INTO v05_media(id, data_json, local_url, sha256, file_exists, disclosure) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    r["id"],
                    r["data_json"],
                    (m_info or {}).get("local_url", ""),
                    (m_info or {}).get("sha256", ""),
                    1 if (m_info and m_info.get("exists")) else 0,
                    (m_info or {}).get("disclosure", d.get("license", "")),
                ),
            )

        for r in src.execute("SELECT id, data_json FROM official_sources").fetchall():
            dst.execute("INSERT OR IGNORE INTO v05_official_sources(id, data_json) VALUES (?, ?)", (r["id"], r["data_json"]))
        for r in src.execute("SELECT exam, data_json FROM scoring_policy").fetchall():
            dst.execute("INSERT OR IGNORE INTO v05_scoring_policy(exam, data_json) VALUES (?, ?)", (r["exam"], r["data_json"]))
        for r in src.execute("SELECT key, value FROM import_policy").fetchall():
            dst.execute("INSERT OR IGNORE INTO v05_import_policy(key, value) VALUES (?, ?)", (r["key"], r["value"]))

        # Record hashes for catalog & outlines & legacy exam_sets duplicate detection
        for r in dst.execute("SELECT id, title, url, access_mode FROM source_catalog").fetchall():
            hash_rows.append(("source_catalog", str(r["id"]), _norm_hash(r["url"]), str(r["access_mode"])))
        for r in dst.execute("SELECT id, grade_id, topic, language_focus FROM curriculum_units_v05").fetchall():
            hash_rows.append(("curriculum_units_v05", str(r["id"]), _norm_hash(f"{r['grade_id']}|{r['topic']}|{r['language_focus']}"), "outline_only"))

        seen_exam_hashes: dict[str, int] = {}
        exact_exam_dups = 0
        if dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='exam_sets'").fetchone():
            for r in dst.execute("SELECT id, exam_type, skill, title, substr(content_json,1,400) AS csnip FROM exam_sets").fetchall():
                h = _norm_hash(f"{r['exam_type']}|{r['skill']}|{r['title']}|{r['csnip']}")
                if h in seen_exam_hashes:
                    exact_exam_dups += 1
                else:
                    seen_exam_hashes[h] = r["id"]
                hash_rows.append(("exam_sets", str(r["id"]), h, "existing_local"))

        dst.executemany(
            "INSERT OR REPLACE INTO v05_content_hashes(table_name, record_id, normalized_hash, status) VALUES (?, ?, ?, ?)",
            hash_rows,
        )

        # Log legacy quarantine summary metadata (NEVER import quarantined mock exams!)
        if LEGACY_AUDIT.exists() and dst.execute("SELECT COUNT(*) FROM v05_quarantine").fetchone()[0] == 0:
            aud = json.loads(LEGACY_AUDIT.read_text(encoding="utf-8"))
            dst.execute(
                "INSERT INTO v05_quarantine(source_table, record_id, reason, raw_json, quarantined_at) VALUES (?, ?, ?, ?, ?)",
                (
                    "legacy_v01_v03_audit",
                    "approved_legacy_full_mocks_0",
                    "v0.1-v0.3 unverified/stub exam packages quarantined per ANTIGRAVITY_EN.md; NOT imported as mock exams.",
                    json.dumps(aud, ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        # Validate grade_source_map references exist in source_catalog
        orphan_gsm = dst.execute(
            "SELECT COUNT(*) FROM grade_source_map g WHERE NOT EXISTS (SELECT 1 FROM source_catalog s WHERE s.id = g.source_id)"
        ).fetchone()[0]
        if orphan_gsm > 0:
            raise RuntimeError(f"Foreign key orphan rows in grade_source_map: {orphan_gsm}")

        fk_errors = dst.execute("PRAGMA foreign_key_check;").fetchall()
        integrity = dst.execute("PRAGMA integrity_check;").fetchone()[0]

        now_iso = datetime.now(timezone.utc).isoformat()
        dst.execute(
            "INSERT OR REPLACE INTO v05_migrations(version, applied_at, notes) VALUES (?, ?, ?)",
            ("v05_p0_catalog_v1", now_iso, "Additive v0.5 catalog + curriculum outlines + verified v0.4 media/practice/lessons"),
        )
        dst.commit()

        counts = {
            t: dst.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
            for t in (
                "source_catalog",
                "curriculum_units_v05",
                "grade_source_map",
                "v05_lessons",
                "v05_practice_groups",
                "v05_practice_items",
                "v05_media",
                "v05_official_sources",
                "v05_scoring_policy",
                "v05_import_policy",
                "v05_quarantine",
                "v05_content_hashes",
            )
        }
        fail_closed_bad = dst.execute(
            "SELECT COUNT(*) FROM source_catalog WHERE access_mode IN ('link_only','reference_only') AND download_status != 'not_downloaded'"
        ).fetchone()[0]

        return {
            "counts": counts,
            "integrity": integrity,
            "fk_errors": [tuple(x) for x in fk_errors],
            "orphan_grade_source_map": orphan_gsm,
            "missing_media": missing_media,
            "fail_closed_violations": fail_closed_bad,
            "exact_exam_duplicates_detected": exact_exam_dups,
        }
    finally:
        src.close()
        dst.close()


def main() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Back up live DB before touching anything
    backup_path = BACKUP_DIR / "omni_english_pre_v05.db"
    if not backup_path.exists():
        shutil.copy2(LIVE_DB, backup_path)

    # 2. Stage v0.4 verified audio + photos into web_portal/assets/v05/
    staged_media = stage_verified_v05_media()

    # 3. Test migration TWICE on disposable copy in .cache/
    disp_db = CACHE_DIR / "disposable_v05_test.db"
    shutil.copy2(LIVE_DB, disp_db)
    run1 = apply_v05_migration(disp_db, staged_media)
    run2 = apply_v05_migration(disp_db, staged_media)
    assert run1["counts"] == run2["counts"], f"Idempotency mismatch: {run1['counts']} != {run2['counts']}"
    assert run2["integrity"] == "ok"
    assert len(run2["fk_errors"]) == 0
    assert run2["orphan_grade_source_map"] == 0
    assert run2["missing_media"] == 0
    assert run2["fail_closed_violations"] == 0

    # 4. Apply verified additive migration to data/omni_english.db & VACUUM
    live_res = apply_v05_migration(LIVE_DB, staged_media)
    conn = sqlite3.connect(str(LIVE_DB))
    conn.execute("VACUUM;")
    user_tbls = [
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        if ("user" in r[0].lower() or "admin" in r[0].lower())
    ]
    conn.close()
    db_mb = round(LIVE_DB.stat().st_size / (1024 * 1024), 2)
    assert db_mb < 92.0, f"DB exceeded 92MB: {db_mb} MB"
    assert len(user_tbls) == 0, f"Unexpected user tables in static DB: {user_tbls}"

    checkpoint = {
        "phase_completed": "P0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "backup_path": str(backup_path.relative_to(PROJECT_ROOT)),
        "disposable_double_run_passed": True,
        "live_db_mb": db_mb,
        "staged_media_files": len(staged_media),
        **live_res,
        "next_phases": {
            "P1": [
                "Curriculum path UI using curriculum_units_v05 & outline vs complete badge",
                "Content validation pipeline UI (discovered -> rights_verified -> content_reviewed -> media_verified -> publishable)",
                "Admin quality & copyright coverage dashboard powered strictly by live SQL queries",
            ],
            "P2": [
                "Resumable item-level OER acquisition (Book Dash CC-BY-4.0 / eligible VOA) under quota reset",
                "Batch original mock test expansion passing official timing/length/media gates",
            ],
        },
    }
    CHECKPOINT_PATH.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")

    print("DISPOSABLE 2X PASS:", json.dumps(run2["counts"]))
    print(f"LIVE DB: mb={db_mb}, integrity={live_res['integrity']}, fk_errors={len(live_res['fk_errors'])}, missing_media={live_res['missing_media']}, fail_closed_bad={live_res['fail_closed_violations']}, exam_dups={live_res['exact_exam_duplicates_detected']}")


if __name__ == "__main__":
    main()
