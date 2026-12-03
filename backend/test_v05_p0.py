from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.server import app

DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"


def test_database_integrity() -> None:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    assert integrity == "ok", f"integrity_check failed: {integrity}"

    fk_errs = conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert len(fk_errs) == 0, f"foreign_key_check failed: {fk_errs}"

    expected = {
        "source_catalog": 65,
        "curriculum_units_v05": 120,
        "grade_source_map": 364,
        "v05_lessons": 15,
        "v05_practice_groups": 18,
        "v05_practice_items": 49,
        "v05_media": 25,
    }
    actual = {}
    for tbl, exp_cnt in expected.items():
        cnt = conn.execute(f"SELECT COUNT(*) FROM [{tbl}]").fetchone()[0]
        actual[tbl] = cnt
        assert cnt == exp_cnt, f"Baseline count mismatch for {tbl}: {cnt} != {exp_cnt}"

    # Verify fail-closed rule: no link_only / reference_only marked downloaded
    bad_dl = conn.execute(
        "SELECT COUNT(*) FROM source_catalog WHERE access_mode IN ('link_only', 'reference_only') AND download_status != 'not_downloaded'"
    ).fetchone()[0]
    assert bad_dl == 0, f"Fail-closed violation: {bad_dl} rows downloaded"

    # Verify all 25 v05 media files physically exist on disk and match web_portal/assets/v05/
    missing = 0
    for r in conn.execute("SELECT id, local_url, file_exists FROM v05_media").fetchall():
        rel = str(r["local_url"] or "").lstrip("/")
        if not rel or not (PROJECT_ROOT / "web_portal" / rel).exists() or int(r["file_exists"]) != 1:
            missing += 1
    assert missing == 0, f"Missing v05 media files on disk: {missing}"

    linked_lessons = conn.execute("SELECT COUNT(*) FROM v05_lessons WHERE audio_url != ''").fetchone()[0]
    linked_pgs = conn.execute("SELECT COUNT(*) FROM v05_practice_groups WHERE audio_url != ''").fetchone()[0]
    assert linked_lessons == 15, f"Expected 15 lessons with linked audio_url, got {linked_lessons}"
    assert linked_pgs >= 6, f"Expected >=6 audio practice groups linked, got {linked_pgs}"

    conn.close()
    print(f"DB_INTEGRITY_PASS: {actual} | linked_lessons={linked_lessons} | linked_audio_pgs={linked_pgs} | missing_media=0")


def test_api_regression() -> None:
    with TestClient(app) as client:
        routes = [
            ("/health", 200),
            ("/api/exams", 200),
            ("/api/search?limit=5", 200),
            ("/api/vocab/arena?count=4", 200),
            ("/api/immersion/stories?limit=3", 200),
            ("/api/immersion/podcasts?limit=3", 200),
            ("/api/study-guides", 200),
            ("/api/resources/library", 200),
            ("/api/resources/library?grade=PK3", 200),
            ("/api/resources/library?exam=ielts", 200),
            ("/api/resources/library?kind=reader", 200),
            ("/api/resources/practice/V04-I-L1", 200),
        ]
        for path, exp_status in routes:
            resp = client.get(path)
            assert resp.status_code == exp_status, f"GET {path} -> {resp.status_code}: {resp.text[:200]}"

        lib = client.get("/api/resources/library").json()
        assert len(lib["catalog"]) == 65
        assert len(lib["outlines"]) == 120
        assert len(lib["lessons"]) == 15
        assert len(lib["practice_groups"]) == 18
        assert lib["summary"]["missing_media"] == 0

        pk3 = client.get("/api/resources/library?grade=PK3").json()
        assert len(pk3["outlines"]) > 0
        assert all(o["grade_id"] == "PK3" for o in pk3["outlines"])
        assert all(o["status"] == "outline_only_not_a_complete_lesson" for o in pk3["outlines"])

        pg = client.get("/api/resources/practice/V04-I-L1").json()["group"]
        assert pg["synthetic_audio"] is True
        assert pg["official_exam"] is False
        assert pg["audio_url"].startswith("/assets/v05/audio/")
        assert (PROJECT_ROOT / "web_portal" / pg["audio_url"].lstrip("/")).exists()

        # Verify audio and photo static serving
        aud_resp = client.get(pg["audio_url"])
        assert aud_resp.status_code == 200 and len(aud_resp.content) > 1000
        img_resp = client.get("/assets/v05/photos/coffee.png")
        assert img_resp.status_code == 200 and len(img_resp.content) > 1000

    print(f"API_REGRESSION_PASS: tested {len(routes)} endpoints + static v05 audio/photo serving")


if __name__ == "__main__":
    test_database_integrity()
    test_api_regression()
