"""Export lightweight, zero-PII static exam & story catalog snapshots for instant Web/Android boot.

Generates:
  - frontend_next/public/assets/catalog/exams_catalog.json
  - frontend_next/public/assets/catalog/stories_catalog.json
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend import server  # noqa: E402

OUT_DIR = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "catalog"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

    # 1. Verified active exam summaries (same schema as GET /api/exams)
    econn = server._open_ro_conn(exam_catalog=True)
    try:
        items, _by_id = server._get_exam_catalog_index(econn)
        exams = []
        for summary, _meta in items:
            row = dict(summary)
            row["best_score"] = None
            row["attempt_count"] = 0
            exams.append(row)
    finally:
        econn.close()

    exams_path = OUT_DIR / "exams_catalog.json"
    exams_bytes = json.dumps(
        {"generated_at": now_iso, "total": len(exams), "exams": exams},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    exams_path.write_bytes(exams_bytes)

    # 2. Merged verified + legacy story summaries (same schema as GET /api/immersion/stories)
    sconn = server._open_ro_conn(exam_catalog=False)
    try:
        verified_items, legacy_items = server._get_stories_catalog(sconn)
        stories = [dict(s) for s in verified_items] + [dict(s) for s in legacy_items]
    finally:
        sconn.close()

    stories_path = OUT_DIR / "stories_catalog.json"
    stories_bytes = json.dumps(
        {
            "generated_at": now_iso,
            "total": len(stories),
            "verified_count": len(verified_items),
            "stories": stories,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    stories_path.write_bytes(stories_bytes)

    ex_gz = len(gzip.compress(exams_bytes, compresslevel=6))
    st_gz = len(gzip.compress(stories_bytes, compresslevel=6))
    assert len(exams) > 0 and len(stories) > 0, "Empty catalog export!"
    print(
        json.dumps(
            {
                "ok": True,
                "exams_count": len(exams),
                "exams_raw_bytes": len(exams_bytes),
                "exams_gzip_bytes": ex_gz,
                "stories_count": len(stories),
                "stories_raw_bytes": len(stories_bytes),
                "stories_gzip_bytes": st_gz,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
