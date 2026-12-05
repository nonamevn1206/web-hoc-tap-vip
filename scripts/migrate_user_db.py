"""Additive, reversible user database migration runner (Master V4.2 Section 4).

Never drops or truncates existing tables or learner records (users, exam_attempts,
srs_cards, user_decks, user_progress, weak_topics, payment_orders).
Applies indexed performance improvements and tracks migrations in `schema_migrations`.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

MIGRATIONS = [
    (
        "20261204_01_idx_exam_attempts_user_date",
        "CREATE INDEX IF NOT EXISTS idx_exam_attempts_user_date ON exam_attempts(user_id, created_at DESC)",
        "DROP INDEX IF EXISTS idx_exam_attempts_user_date",
    ),
    (
        "20261204_02_idx_srs_user_due",
        "CREATE INDEX IF NOT EXISTS idx_srs_cards_user_due ON srs_cards(user_id, next_review_date)",
        "DROP INDEX IF EXISTS idx_srs_cards_user_due",
    ),
    (
        "20261204_03_idx_user_progress_lookup",
        "CREATE INDEX IF NOT EXISTS idx_user_progress_lookup ON user_progress(user_id, kind, item_key)",
        "DROP INDEX IF EXISTS idx_user_progress_lookup",
    ),
    (
        "20261204_04_idx_weak_topics_user_miss",
        "CREATE INDEX IF NOT EXISTS idx_weak_topics_user_miss ON weak_topics(user_id, miss_count DESC)",
        "DROP INDEX IF EXISTS idx_weak_topics_user_miss",
    ),
]


def ensure_schema_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            id TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )


def table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)).fetchone())


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--rollback", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    if not args.db.is_file():
        raise FileNotFoundError(f"User DB not found: {args.db}")

    with closing(sqlite3.connect(args.db)) as conn:
        ensure_schema_table(conn)
        applied = {r[0] for r in conn.execute("SELECT id FROM schema_migrations")}
        changes = []

        if args.dry_run:
            for mid, up_sql, _ in MIGRATIONS:
                status = "already_applied" if mid in applied else "pending"
                changes.append({"id": mid, "status": status, "sql": up_sql})
        elif args.apply:
            ts = datetime.now(timezone.utc).isoformat()
            for mid, up_sql, _ in MIGRATIONS:
                if mid in applied:
                    continue
                target_tbl = up_sql.split(" ON ", 1)[1].split("(", 1)[0].strip()
                if not table_exists(conn, target_tbl):
                    changes.append({"id": mid, "status": "skipped_missing_table"})
                    continue
                conn.execute(up_sql)
                conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES(?, ?)", (mid, ts))
                changes.append({"id": mid, "status": "applied"})
            conn.commit()
        elif args.rollback:
            for mid, _, down_sql in reversed(MIGRATIONS):
                if mid not in applied:
                    continue
                conn.execute(down_sql)
                conn.execute("DELETE FROM schema_migrations WHERE id = ?", (mid,))
                changes.append({"id": mid, "status": "rolled_back"})
            conn.commit()

        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]

    import json
    print(json.dumps({"db": str(args.db), "integrity": integrity, "changes": changes}, indent=2))
    return 0 if integrity == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
