"""Production Staging Persistence, Migration & Rollback Verification (Master V4.2)."""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.cloud_user_db import SQLITE_SCHEMA_STATEMENTS  # noqa: E402

STAGE_DIR = ROOT / ".cache" / "v42_staging_test"
local_http = build_opener(ProxyHandler({}))


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def http_json(url: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    req = Request(url, data=data, headers=hdrs, method=method)
    with local_http.open(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def wait_ready(base: str) -> None:
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        try:
            st, body = http_json(f"{base}/health/ready")
            if st == 200 and body.get("ready"):
                return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"Staging server at {base} never became ready")


def start_uvicorn(port: int, db_path: Path) -> subprocess.Popen:
    env = os.environ.copy()
    env.update({
        "OMNI_USER_DB_PATH": str(db_path),
        "MONETIZATION_ENABLED": "false",
        "OMNI_SKIP_PREWARM": "1",
        "TURSO_DATABASE_URL": "",
        "TURSO_AUTH_TOKEN": "",
        "DATABASE_URL": "",
        "GROQ_API_KEY": "",
    })
    return subprocess.Popen(
        [sys.executable, "-B", "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> int:
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR, ignore_errors=True)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    db_path = STAGE_DIR / "staging_users.db"
    backup_path = STAGE_DIR / "staging_users.pre_migrate.backup.db"

    # 1. Seed a legacy production-like user DB
    with closing(sqlite3.connect(db_path)) as conn:
        for stmt in SQLITE_SCHEMA_STATEMENTS:
            conn.execute(stmt)
        conn.execute(
            "INSERT INTO users(id, username, display_name, password_hash, xp, level, streak_days, cefr_level) VALUES (?,?,?,?,?,?,?,?)",
            ("guest_legacy_u1", "legacy_learner", "Legacy Learner", "hash", 1420, 6, 19, "B2"),
        )
        conn.execute(
            "INSERT INTO exam_attempts(user_id, exam_id, exam_type, skill, score_raw, score_converted, max_score) VALUES (?,?,?,?,?,?,?)",
            ("guest_legacy_u1", 1, "IELTS", "reading", 34, 7.5, 40),
        )
        conn.execute(
            "INSERT INTO srs_cards(user_id, word, status, next_review_date) VALUES (?,?,?,?)",
            ("guest_legacy_u1", "ubiquitous", "reviewing", "2026-12-01"),
        )
        conn.execute(
            "INSERT INTO user_progress(user_id, kind, item_key, completed, best_score) VALUES (?,?,?,?,?)",
            ("guest_legacy_u1", "vocab", "pack_b2", 1, 92.0),
        )
        conn.commit()

    # 2. Backup pre-migration DB and capture SHA-256
    bkp_res = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts" / "backup_and_rollback.py"), "--action", "backup", "--src", str(db_path), "--dest", str(backup_path)],
        text=True,
    ))
    assert bkp_res["integrity"] == "ok" and len(bkp_res["sha256"]) == 64

    # 3. Apply additive migration
    mig_res = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts" / "migrate_user_db.py"), "--db", str(db_path), "--apply"],
        text=True,
    ))
    assert len(mig_res["changes"]) == 4 and all(c["status"] == "applied" for c in mig_res["changes"])

    # 4. Boot Server 1 -> check health, legacy preservation, submit new exam + SRS card
    p1 = free_port()
    srv1 = start_uvicorn(p1, db_path)
    try:
        b1 = f"http://127.0.0.1:{p1}"
        wait_ready(b1)
        st_h, health = http_json(f"{b1}/health")
        assert st_h == 200 and health["version"] == "15.0.0-unified" and health["monetization_enabled"] is False
        st_r, ready = http_json(f"{b1}/health/ready")
        assert st_r == 200 and ready["ready"] is True

        st_v, vstats = http_json(f"{b1}/api/vocab/stats")
        assert st_v == 200 and "tier_breakdown" in vstats["overlay_repair"]
        st_c, cam = http_json(f"{b1}/api/exams?exam_type=CAMBRIDGE")
        assert st_c == 200 and cam["total"] >= 50

        # Check legacy user history survived intact
        _, legacy_srs = http_json(f"{b1}/api/srs/cards", headers={"X-Zopa-Client-Uid": "guest_legacy_u1"})
        assert any(c["word"] == "ubiquitous" for c in legacy_srs.get("cards", []))

        # Submit a V4.2 verified Cambridge exam + add SRS card under guest_staging_u2
        _, ex_detail = http_json(f"{b1}/api/exams/300001")
        qlist = ex_detail.get("exam", {}).get("questions", [])
        answers = {str(q["id"]): q.get("answer", "") for q in qlist}
        _, sub_res = http_json(
            f"{b1}/api/exams/300001/submit",
            method="POST",
            payload={"answers": answers, "duration_sec": 95},
            headers={"X-Zopa-Client-Uid": "guest_staging_u2"},
        )
        assert sub_res.get("score_raw", 0) >= 1
        _, srs_add = http_json(
            f"{b1}/api/srs/add",
            method="POST",
            payload={"word": "resilient"},
            headers={"X-Zopa-Client-Uid": "guest_staging_u2"},
        )
        assert srs_add.get("ok") is True
    finally:
        srv1.terminate()
        srv1.wait(timeout=10)

    # 5. Restart Server 2 -> verify both legacy + newly written rows persist cleanly across restart
    p2 = free_port()
    srv2 = start_uvicorn(p2, db_path)
    try:
        b2 = f"http://127.0.0.1:{p2}"
        wait_ready(b2)
        _, u2_srs = http_json(f"{b2}/api/srs/cards", headers={"X-Zopa-Client-Uid": "guest_staging_u2"})
        assert any(c["word"] == "resilient" for c in u2_srs.get("cards", []))
        _, u2_dash = http_json(f"{b2}/api/analytics/dashboard", headers={"X-Zopa-Client-Uid": "guest_staging_u2"})
        assert int(u2_dash.get("profile", {}).get("xp", 0)) > 0
        _, leg_dash = http_json(f"{b2}/api/analytics/dashboard", headers={"X-Zopa-Client-Uid": "guest_legacy_u1"})
        assert int(leg_dash.get("profile", {}).get("xp", 0)) == 1420
    finally:
        srv2.terminate()
        srv2.wait(timeout=10)

    # 6. Test reversible migration rollback + exact SHA-256 backup restore
    rb_res = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts" / "migrate_user_db.py"), "--db", str(db_path), "--rollback"],
        text=True,
    ))
    assert len(rb_res["changes"]) == 4 and all(c["status"] == "rolled_back" for c in rb_res["changes"])

    rst_res = json.loads(subprocess.check_output(
        [
            sys.executable, str(ROOT / "scripts" / "backup_and_rollback.py"),
            "--action", "restore", "--src", str(backup_path), "--dest", str(db_path), "--sha256", bkp_res["sha256"],
        ],
        text=True,
    ))
    assert rst_res["integrity"] == "ok"

    with closing(sqlite3.connect(db_path)) as conn:
        u_rows = conn.execute("SELECT id, xp FROM users").fetchall()
        assert u_rows == [("guest_legacy_u1", 1420)]

    print(json.dumps({
        "ok": True,
        "backup_sha256": bkp_res["sha256"],
        "migrations_applied_and_rolled_back": 4,
        "restart_persistence_verified": True,
        "legacy_user_preserved": True,
        "restore_integrity": rst_res["integrity"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
