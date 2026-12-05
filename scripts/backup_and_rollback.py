"""Consistent SQLite backup & verified rollback tool (Master V4.2 Section 4)."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def backup_sqlite(src: Path, dest: Path) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as sconn, closing(
        sqlite3.connect(dest)
    ) as dconn:
        sconn.backup(dconn)
        integrity = dconn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Backup integrity check failed: {integrity}")
    return {"backup": str(dest), "sha256": sha256_file(dest), "integrity": integrity}


def restore_sqlite(backup: Path, target: Path, expected_sha256: str = "") -> dict:
    if expected_sha256 and sha256_file(backup) != expected_sha256:
        raise RuntimeError("Backup checksum mismatch; refusing rollback")
    tmp = target.with_suffix(".rollback.tmp")
    if tmp.exists():
        tmp.unlink()
    with closing(sqlite3.connect(backup.resolve().as_uri() + "?mode=ro", uri=True)) as sconn, closing(
        sqlite3.connect(tmp)
    ) as dconn:
        sconn.backup(dconn)
        integrity = dconn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Rollback integrity check failed: {integrity}")
    if target.exists():
        target.unlink()
    tmp.replace(target)
    return {"restored": str(target), "integrity": integrity}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--action", choices=("backup", "restore"), required=True)
    p.add_argument("--src", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    p.add_argument("--sha256", default="")
    args = p.parse_args()
    if args.action == "backup":
        res = backup_sqlite(args.src, args.dest)
    else:
        res = restore_sqlite(args.src, args.dest, args.sha256)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
