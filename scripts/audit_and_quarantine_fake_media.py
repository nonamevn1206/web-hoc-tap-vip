"""Audit and quarantine fake/placeholder media transcripts without deleting original rows."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
ZOPASPEECH_DIR = PROJECT_ROOT / "ZopaSpeech"
if str(ZOPASPEECH_DIR) not in sys.path:
    sys.path.insert(0, str(ZOPASPEECH_DIR))

from zopaspeech.parsers import is_placeholder_transcript  # noqa: E402

OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
CURR_DB = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
REPORT_OUT = PROJECT_ROOT / "docs" / "v24_reports" / "ZOPASPEECH_MEDIA_AUDIT.json"


def audit_and_quarantine() -> dict[str, object]:
    now = datetime.now(timezone.utc).isoformat()
    report: dict[str, object] = {
        "audited_at_utc": now,
        "omni_videos": {"total": 0, "real_transcript": 0, "quarantined_placeholders": []},
        "omni_music": {"total": 0, "valid_tracks": 0, "flagged_tracks": []},
        "curriculum_vvt": {"total": 0, "quarantined_placeholders": []},
        "preschool_videos": {"total": 0, "catalog_reference_count": 0},
        "preschool_songs": {"total": 0, "timed_count": 0},
    }

    with closing(sqlite3.connect(str(OMNI_DB), timeout=15.0)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS media_transcript_quarantine (
                item_key TEXT PRIMARY KEY,
                source_table TEXT NOT NULL,
                reason TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                quarantined_at TEXT NOT NULL
            )
            """
        )
        vrows = conn.execute("SELECT id, video_id, title, duration_sec, has_transcript FROM videos").fetchall()
        report["omni_videos"]["total"] = len(vrows)
        real_cnt = 0
        q_vids: list[dict[str, object]] = []
        for r in vrows:
            if int(r["has_transcript"] or 0) != 1:
                continue
            segs = [dict(x) for x in conn.execute("SELECT idx, start_sec, duration_sec, text FROM video_segments WHERE video_ref_id = ? ORDER BY idx", (r["id"],)).fetchall()]
            if is_placeholder_transcript(segs, title=str(r["title"] or "")):
                q_vids.append({"id": int(r["id"]), "video_id": str(r["video_id"]), "title": str(r["title"])})
                conn.execute(
                    """
                    INSERT OR REPLACE INTO media_transcript_quarantine(item_key, source_table, reason, snapshot_json, quarantined_at)
                    VALUES (?, 'videos', 'placeholder_or_empty_transcript', ?, ?)
                    """,
                    (f"videos:{r['video_id']}", json.dumps({"row": dict(r), "segments": segs}, ensure_ascii=False), now),
                )
                conn.execute("UPDATE videos SET has_transcript = 0 WHERE id = ?", (r["id"],))
            else:
                real_cnt += 1
        report["omni_videos"]["real_transcript"] = real_cnt
        report["omni_videos"]["quarantined_placeholders"] = q_vids

        mrows = conn.execute("SELECT id, slug, title, duration_sec, lyrics_json FROM music_tracks").fetchall()
        report["omni_music"]["total"] = len(mrows)
        valid_m = 0
        flagged_m: list[dict[str, object]] = []
        for mr in mrows:
            try:
                lyrics = json.loads(mr["lyrics_json"] or "[]")
            except Exception:
                lyrics = []
            if not lyrics or is_placeholder_transcript(lyrics, title=str(mr["title"] or "")):
                flagged_m.append({"id": int(mr["id"]), "slug": str(mr["slug"]), "title": str(mr["title"])})
                conn.execute(
                    """
                    INSERT OR REPLACE INTO media_transcript_quarantine(item_key, source_table, reason, snapshot_json, quarantined_at)
                    VALUES (?, 'music_tracks', 'placeholder_or_empty_lyrics', ?, ?)
                    """,
                    (f"music:{mr['id']}", json.dumps({"id": mr["id"], "slug": mr["slug"], "title": mr["title"]}, ensure_ascii=False), now),
                )
            else:
                valid_m += 1
        report["omni_music"]["valid_tracks"] = valid_m
        report["omni_music"]["flagged_tracks"] = flagged_m
        conn.commit()

    if CURR_DB.is_file():
        with closing(sqlite3.connect(str(CURR_DB), timeout=15.0)) as uc:
            uc.row_factory = sqlite3.Row
            vvt_rows = uc.execute("SELECT video_id, title, has_transcript, segments_json FROM verified_video_transcripts").fetchall()
            report["curriculum_vvt"]["total"] = len(vvt_rows)
            q_vvt: list[str] = []
            for vr in vvt_rows:
                try:
                    segs = json.loads(vr["segments_json"] or "[]")
                except Exception:
                    segs = []
                if int(vr["has_transcript"] or 0) == 1 and is_placeholder_transcript(segs, title=str(vr["title"] or "")):
                    q_vvt.append(str(vr["video_id"]))
                    uc.execute("UPDATE verified_video_transcripts SET has_transcript = 0 WHERE video_id = ?", (vr["video_id"],))
            report["curriculum_vvt"]["quarantined_placeholders"] = q_vvt

            pv_rows = uc.execute("SELECT id, video_kind FROM preschool_videos").fetchall()
            report["preschool_videos"]["total"] = len(pv_rows)
            report["preschool_videos"]["catalog_reference_count"] = sum(1 for x in pv_rows if str(x["video_kind"] or "") == "catalog_reference")

            ps_rows = uc.execute("SELECT id, lyrics_timed_json FROM preschool_songs").fetchall()
            report["preschool_songs"]["total"] = len(ps_rows)
            report["preschool_songs"]["timed_count"] = sum(
                1 for x in ps_rows if x["lyrics_timed_json"] and len(json.loads(x["lyrics_timed_json"] or "[]")) >= 3
            )
            uc.commit()

    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(audit_and_quarantine(), indent=2, ensure_ascii=False))
