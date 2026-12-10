"""
Anonymize any legacy personal identifiers (email, phone-shaped username/display_name, social IDs)
inside a user SQLite database while preserving 100% of learning history (exam_attempts, srs_cards, notes, classrooms).

Safe by default: runs in --dry-run unless --apply is explicitly passed.

Usage:
  python scripts/anonymize_legacy_user_pii.py --db path/to/users.db --dry-run
  python scripts/anonymize_legacy_user_pii.py --db path/to/users.db --apply
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path


def _looks_like_phone(val: str) -> bool:
    s = (val or "").strip()
    if not s:
        return False
    digits = re.sub(r"\D", "", s)
    return 8 <= len(digits) <= 15 and bool(re.match(r"^\+?[\d\s\-().]+$", s))


def _looks_like_email(val: str) -> bool:
    s = (val or "").strip()
    return "@" in s and bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", s))


def anonymize_sqlite_db(db_path: Path, apply: bool = False) -> dict[str, int]:
    if not db_path.is_file():
        raise FileNotFoundError(f"Database file not found: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    stats = {
        "users_scanned": 0,
        "users_anonymized": 0,
        "usernames_masked": 0,
        "emails_cleared": 0,
        "social_ids_cleared": 0,
        "app_settings_pii_deleted": 0,
    }
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "users" in tables:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
            rows = conn.execute("SELECT * FROM users").fetchall()
            stats["users_scanned"] = len(rows)
            for row in rows:
                uid = str(row["id"])
                uname = str(row["username"] or "")
                email = str(row["email"] or "") if "email" in cols else ""
                disp = str(row["display_name"] or "") if "display_name" in cols else ""
                gsub = str(row["google_sub"] or "") if "google_sub" in cols else ""
                fbid = str(row["facebook_id"] or "") if "facebook_id" in cols else ""

                updates: list[str] = []
                params: list[str] = []

                if _looks_like_phone(uname) or _looks_like_email(uname):
                    updates.append("username = ?")
                    params.append(f"hocvien_{uid[-6:]}")
                    stats["usernames_masked"] += 1
                if email:
                    updates.append("email = ''")
                    stats["emails_cleared"] += 1
                if disp and (disp != "Học viên" or _looks_like_phone(disp) or _looks_like_email(disp)):
                    updates.append("display_name = 'Học viên'")
                if gsub:
                    updates.append("google_sub = ''")
                if fbid:
                    updates.append("facebook_id = ''")
                if gsub or fbid:
                    stats["social_ids_cleared"] += 1

                if updates:
                    stats["users_anonymized"] += 1
                    if apply:
                        params.append(uid)
                        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)

        if "app_settings" in tables:
            pii_keys = ("display_name", "email", "phone", "full_name", "address", "birthday")
            placeholders = ",".join("?" for _ in pii_keys)
            cnt = int(
                conn.execute(
                    f"SELECT COUNT(*) FROM app_settings WHERE lower(key) IN ({placeholders})",
                    pii_keys,
                ).fetchone()[0]
            )
            stats["app_settings_pii_deleted"] = cnt
            if apply and cnt > 0:
                conn.execute(
                    f"DELETE FROM app_settings WHERE lower(key) IN ({placeholders})",
                    pii_keys,
                )

        if apply:
            conn.commit()
        return stats
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Anonymize legacy user PII while preserving learning history.")
    parser.add_argument("--db", type=Path, required=True, help="Path to user SQLite database.")
    parser.add_argument("--apply", action="store_true", help="Write changes (default is dry-run).")
    args = parser.parse_args()

    stats = anonymize_sqlite_db(args.db, apply=bool(args.apply))
    mode = "APPLIED" if args.apply else "DRY_RUN"
    print(f"ANONYMIZE_{mode}: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
