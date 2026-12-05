"""Build or resume the private v0.9 curriculum copy. Run from any directory."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from aptis_writing_pilot import stage_pilot
from aptis_core_pilot import stage_core

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "Zopalish_v09"
BASE = ROOT / "data" / "omni_english.db"
STAGE = ROOT / ".cache" / "v09" / "curriculum.db"
PACKAGE_HASH = "87a66ae687750e1cd90ba78400bbe0f9ff73b153f8439d6762269af14de9185e"
LEGACY = ("practice_groups", "practice_items", "lessons", "media", "official_sources",
          "scoring_policy", "import_policy", "source_catalog", "curriculum_units_v05", "grade_source_map")


def save_form(db, values):
    cols = "slug,exam_type,skill,title,subtitle_vi,duration_mins,difficulty_label,cefr,content_json,questions_json"
    existing = db.execute(f"SELECT {cols} FROM exam_sets WHERE slug=?", (values[0],)).fetchone()
    if existing and existing != values:
        raise ValueError("Existing practice form differs from this edition")
    if not existing:
        db.execute(f"INSERT INTO exam_sets ({cols}) VALUES (?,?,?,?,?,?,?,?,?,?)", values)


def import_package(db):
    source = PACKAGE / "english.sqlite3"
    if hashlib.sha256(source.read_bytes()).hexdigest() != PACKAGE_HASH:
        raise ValueError("Unexpected v0.9 database digest")
    db.execute("ATTACH DATABASE ? AS pkg", (source.as_uri() + "?mode=ro",))
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("BEGIN IMMEDIATE")
    for name in LEGACY:
        dest = name if name in LEGACY[-3:] else "v05_" + name
        keys = ",".join(r[1] for r in db.execute(f"PRAGMA pkg.table_info({name})") if r[5])
        if db.execute(f"SELECT {keys} FROM pkg.{name} EXCEPT SELECT {keys} FROM main.{dest}").fetchone():
            raise ValueError(f"Restored v0.5 mapping is incomplete for {dest}")
    inserted = {}
    for name, ddl in db.execute("SELECT name,sql FROM pkg.sqlite_master WHERE type='table' AND name GLOB 'z0[6-9]_*' ORDER BY name"):
        if not db.execute("SELECT 1 FROM main.sqlite_master WHERE name=?", (name,)).fetchone():
            db.execute(ddl)
        # An existing key with different content is a conflict, never an update.
        inserted[name] = db.execute(f"INSERT OR IGNORE INTO main.{name} SELECT * FROM pkg.{name}").rowcount
        if db.execute(f"SELECT * FROM pkg.{name} EXCEPT SELECT * FROM main.{name}").fetchone():
            raise ValueError(f"Conflicting staged record in {name}")
    spec = json.loads(db.execute("SELECT data_json FROM z09_exam_specs WHERE id='aptis_esol_general_v09'").fetchone()[0])
    stage_pilot(db, spec, save_form)
    stage_core(db, spec, save_form)
    if db.execute("PRAGMA main.foreign_key_check").fetchone() or db.execute("PRAGMA main.integrity_check").fetchone() != ("ok",):
        raise ValueError("Staged database failed integrity checks")
    db.commit()
    return inserted


def main():
    STAGE.parent.mkdir(parents=True, exist_ok=True)
    if STAGE.exists():
        with closing(sqlite3.connect(STAGE.as_uri() + "?mode=rw", uri=True)) as db:
            counts = import_package(db)
    else:
        with tempfile.TemporaryDirectory(dir=STAGE.parent) as tmp:
            candidate = Path(tmp) / "curriculum.db"
            with closing(sqlite3.connect(BASE.as_uri() + "?mode=ro", uri=True)) as base, closing(sqlite3.connect(candidate, uri=True)) as db:
                base.backup(db)
                counts = import_package(db)
            # Publish only a complete copy. A concurrent first import cannot overwrite it.
            if os.name == "nt":
                candidate.rename(STAGE)
            else:
                STAGE.hardlink_to(candidate)
    print(json.dumps({"stage": str(STAGE), "rows_added": counts}, indent=2))


if __name__ == "__main__":
    main()
