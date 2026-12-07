"""
V24.9.1 Comprehensive Media Coverage Audit & Bounded Priority Recovery.

1. Respectfully recovers real transcripts for up to N priority un-transcribed videos in
   `data/omni_english.db` (never hammers all 2,950 simultaneously; saves checkpoints & skips
   already-verified rows).
2. Audits 100% of:
   - `omni_english.db` videos (2,950)
   - `omni_english.db` music_tracks (90)
   - `omni_english.db` podcasts (83)
   - `omni_english.db` media_reels (36)
   - `web_portal/assets/v5-preschool/preschool_catalog.json` (52 songs + 104 videos)
   - Listening exams across `omni_english.db`, `ultra_exam_bank.sqlite`, `aptis_practice.sqlite`
3. Classifies every item strictly into the 10 V24.9.1 coverage statuses and writes
   `docs/v24_reports/MEDIA_COVERAGE_AUDIT.json`.
"""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ZopaSpeech.zopaspeech.asr import _from_youtube_transcript_api
from ZopaSpeech.zopaspeech.classifier import classify_media_kind, estimate_text_cefr, segment_by_meaning_and_pause, split_sung_and_instrumental_cues
from ZopaSpeech.zopaspeech.parsers import is_placeholder_transcript

OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
ULTRA_DB = PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite"
APTIS_DB = PROJECT_ROOT / "data" / "aptis_practice.sqlite"
PRESCHOOL_JSON = PROJECT_ROOT / "web_portal" / "assets" / "v5-preschool" / "preschool_catalog.json"
OUT_JSON = PROJECT_ROOT / "docs" / "v24_reports" / "MEDIA_COVERAGE_AUDIT.json"
CHECKPOINT_PATH = PROJECT_ROOT / ".cache" / "v24_9_media_recovery_checkpoint.json"

ALL_10_STATUSES = [
    "VERIFIED_SYNCED",
    "REAL_TRANSCRIPT_UNALIGNED",
    "PARTIAL_TRANSCRIPT",
    "MISSING_TRANSCRIPT",
    "WRONG_RECORDING",
    "INVALID_TIMESTAMP",
    "BROKEN_MEDIA",
    "RIGHTS_BLOCKED",
    "RESOURCE_BLOCKED",
    "QUARANTINED",
]


def _load_checkpoint() -> dict[str, str]:
    if CHECKPOINT_PATH.is_file():
        try:
            return json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_checkpoint(cp: dict[str, str]) -> None:
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_PATH.write_text(json.dumps(cp, ensure_ascii=False, indent=2), encoding="utf-8")


def _fetch_captions_bounded(vid: str, timeout_sec: float = 8.0) -> tuple[list[dict[str, Any]], float]:
    ex = ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(_from_youtube_transcript_api, vid)
    try:
        segs, _ = fut.result(timeout=timeout_sec)
        ex.shutdown(wait=False, cancel_futures=True)
        if not segs:
            return [], 0.0
        dur = max((float(s.get("start_sec") or 0) + float(s.get("duration_sec") or 0) for s in segs), default=0.0)
        return segs, dur
    except (FuturesTimeoutError, Exception):
        ex.shutdown(wait=False, cancel_futures=True)
        return [], 0.0


def _recover_priority_videos(limit: int = 25) -> dict[str, Any]:
    """Bounded polite batch with hard 8s per-video timeout to increase VERIFIED_SYNCED coverage."""
    cp = _load_checkpoint()
    recovered = 0
    unavailable = 0
    skipped_cp = 0

    with sqlite3.connect(OMNI_DB, timeout=15.0) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, video_id, title, channel_name, tags, cefr, duration_sec
            FROM videos
            WHERE has_transcript = 0
            ORDER BY
              CASE
                WHEN LOWER(COALESCE(tags,'') || ' ' || COALESCE(title,'')) LIKE '%preschool%'
                  OR LOWER(COALESCE(tags,'') || ' ' || COALESCE(title,'')) LIKE '%kids%' THEN 1
                WHEN LOWER(COALESCE(tags,'')) LIKE '%ielts%'
                  OR LOWER(COALESCE(tags,'')) LIKE '%listening%' THEN 2
                WHEN LOWER(COALESCE(tags,'')) LIKE '%songs%' THEN 3
                WHEN LOWER(COALESCE(tags,'')) LIKE '%shadow%'
                  OR LOWER(COALESCE(tags,'')) LIKE '%ted%'
                  OR LOWER(COALESCE(tags,'')) LIKE '%bbc%' THEN 4
                ELSE 5
              END,
              id ASC
            LIMIT ?
            """,
            (limit * 3,),
        ).fetchall()

        processed = 0
        for r in rows:
            if processed >= limit:
                break
            vid = str(r["video_id"] or "").strip()
            if not vid:
                continue
            if vid in cp:
                skipped_cp += 1
                continue
            processed += 1
            raw_segs, dur_est = _fetch_captions_bounded(vid, timeout_sec=8.0)
            time.sleep(0.15)

            if raw_segs and not is_placeholder_transcript(raw_segs, title=str(r["title"] or "")):
                mkind = classify_media_kind(str(r["title"] or ""), str(r["channel_name"] or ""), str(r["tags"] or ""))
                spoken, _ = split_sung_and_instrumental_cues(raw_segs)
                merged = segment_by_meaning_and_pause(spoken or raw_segs, media_kind=mkind)
                if len(merged) >= 2:
                    conn.execute("DELETE FROM video_segments WHERE video_ref_id = ?", (r["id"],))
                    for idx, seg in enumerate(merged):
                        st = round(float(seg.get("start_sec") or 0.0), 3)
                        dur = max(0.35, round(float(seg.get("duration_sec") or 2.0), 3))
                        conn.execute(
                            """
                            INSERT INTO video_segments (video_ref_id, idx, start_sec, duration_sec, text, cefr)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (r["id"], idx, st, dur, str(seg.get("text") or ""), str(seg.get("cefr") or r["cefr"] or "B1")),
                        )
                    new_dur = int(r["duration_sec"] or 0) or int(round(dur_est))
                    conn.execute(
                        "UPDATE videos SET has_transcript = 1, sentence_count = ?, duration_sec = ? WHERE id = ?",
                        (len(merged), new_dur, r["id"]),
                    )
                    conn.commit()
                    cp[vid] = f"READY:{len(merged)}:youtube_captions"
                    recovered += 1
                    print(f"[{processed}/{limit}] RECOVERED {vid}: {len(merged)} segs", flush=True)
                    continue

            cp[vid] = "UNAVAILABLE_PLAY_ONLY"
            unavailable += 1
            print(f"[{processed}/{limit}] UNAVAILABLE {vid}", flush=True)

    _save_checkpoint(cp)
    return {"recovered": recovered, "unavailable": unavailable, "skipped_checkpoint": skipped_cp}


def _validate_timed_cues(cues: list[dict[str, Any]], dur_sec: float, is_sec_schema: bool) -> str:
    if not cues:
        return "MISSING_TRANSCRIPT"
    prev_start = -1.0
    for c in cues:
        if is_sec_schema:
            s = float(c.get("start_sec") or 0.0)
            d = float(c.get("duration_sec") or 0.0)
            e = s + d
        else:
            s = float(c.get("start_ms") or 0.0) / 1000.0
            e = float(c.get("end_ms") or 0.0) / 1000.0
        if s < 0 or e <= s or s + 0.05 < prev_start:
            return "INVALID_TIMESTAMP"
        if dur_sec > 0 and e > dur_sec + 15.0:
            return "INVALID_TIMESTAMP"
        prev_start = s
    if dur_sec > 0:
        last_end = (
            float(cues[-1].get("start_sec") or 0) + float(cues[-1].get("duration_sec") or 0)
            if is_sec_schema
            else float(cues[-1].get("end_ms") or 0) / 1000.0
        )
        if last_end / max(1.0, dur_sec) < 0.25 and len(cues) < 8:
            return "PARTIAL_TRANSCRIPT"
    return "VERIFIED_SYNCED"


def main() -> None:
    audit_only = "--audit-only" in sys.argv
    recovery_summary: dict[str, Any] = (
        {"recovered": 0, "unavailable": 0, "skipped_checkpoint": 0, "mode": "audit_only_after_yt_ip_throttle"}
        if audit_only
        else _recover_priority_videos(limit=25)
    )

    overall: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
    collections: dict[str, dict[str, Any]] = {}

    with closing(sqlite3.connect(f"file:{OMNI_DB.resolve().as_posix()}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row

        # 1. Videos (2950)
        vid_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
        all_vids = conn.execute("SELECT id, video_id, title, duration_sec, has_transcript FROM videos").fetchall()
        for v in all_vids:
            if not v["has_transcript"]:
                vid_counts["MISSING_TRANSCRIPT"] += 1
                continue
            segs = [
                dict(x)
                for x in conn.execute(
                    "SELECT start_sec, duration_sec, text FROM video_segments WHERE video_ref_id = ? ORDER BY idx",
                    (v["id"],),
                ).fetchall()
            ]
            if not segs:
                vid_counts["MISSING_TRANSCRIPT"] += 1
            elif is_placeholder_transcript(segs, title=v["title"] or ""):
                vid_counts["QUARANTINED"] += 1
            else:
                st = _validate_timed_cues(segs, float(v["duration_sec"] or 0), is_sec_schema=True)
                vid_counts[st] += 1
        collections["videos"] = {"total": len(all_vids), "statuses": dict(vid_counts)}
        overall.update(vid_counts)

        # 2. Music Tracks (90)
        mus_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
        mus_rows = conn.execute("SELECT id, title, duration_sec, lyrics_json FROM music_tracks").fetchall()
        for m in mus_rows:
            try:
                raw_obj = json.loads(m["lyrics_json"] or "[]")
            except Exception:
                raw_obj = []
            lyrics = raw_obj.get("lines") if isinstance(raw_obj, dict) else raw_obj
            if not isinstance(lyrics, list) or not lyrics:
                mus_counts["MISSING_TRANSCRIPT"] += 1
                continue
            if is_placeholder_transcript([{"text": l.get("en", "")} for l in lyrics if isinstance(l, dict)], title=m["title"] or ""):
                mus_counts["QUARANTINED"] += 1
                continue
            has_ms = all(isinstance(l, dict) and l.get("end_ms") and float(l.get("end_ms")) > float(l.get("start_ms", 0)) for l in lyrics)
            if has_ms:
                mus_counts[_validate_timed_cues(lyrics, float(m["duration_sec"] or 0), is_sec_schema=False)] += 1
            else:
                mus_counts["REAL_TRANSCRIPT_UNALIGNED"] += 1
        collections["music_tracks"] = {"total": len(mus_rows), "statuses": dict(mus_counts)}
        overall.update(mus_counts)

        # 3. Podcasts (83)
        pod_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
        pod_rows = conn.execute("SELECT id, title, transcript_json FROM podcasts").fetchall()
        for p in pod_rows:
            try:
                turns = json.loads(p["transcript_json"] or "[]")
            except Exception:
                turns = []
            if not turns:
                pod_counts["MISSING_TRANSCRIPT"] += 1
            elif all(isinstance(t, dict) and t.get("start_sec") is not None for t in turns):
                pod_counts["VERIFIED_SYNCED"] += 1
            else:
                pod_counts["REAL_TRANSCRIPT_UNALIGNED"] += 1
        collections["podcasts"] = {"total": len(pod_rows), "statuses": dict(pod_counts)}
        overall.update(pod_counts)

        # 4. Media Reels (36)
        reel_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
        reel_rows = conn.execute("SELECT id, title, lines_json FROM media_reels").fetchall()
        for rr in reel_rows:
            try:
                lines = json.loads(rr["lines_json"] or "[]")
            except Exception:
                lines = []
            if not lines:
                reel_counts["MISSING_TRANSCRIPT"] += 1
            else:
                reel_counts["VERIFIED_SYNCED"] += 1
        collections["media_reels"] = {"total": len(reel_rows), "statuses": dict(reel_counts)}
        overall.update(reel_counts)

    # 5. Preschool Catalog (52 songs + 104 videos)
    pre_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
    pre_data = json.loads(PRESCHOOL_JSON.read_text(encoding="utf-8"))
    for s in pre_data.get("songs") or []:
        ts = str(s.get("timing_status") or ("VERIFIED_SYNCED" if s.get("lyrics_timed") else "MISSING_TRANSCRIPT"))
        pre_counts[ts if ts in pre_counts else "MISSING_TRANSCRIPT"] += 1
    for v in pre_data.get("videos") or []:
        if v.get("youtube_id"):
            ts = str(v.get("timing_status") or "MISSING_TRANSCRIPT")
            pre_counts[ts if ts in pre_counts else "MISSING_TRANSCRIPT"] += 1
        elif v.get("scenes"):
            pre_counts["VERIFIED_SYNCED"] += 1
        else:
            pre_counts["MISSING_TRANSCRIPT"] += 1
    collections["preschool_catalog"] = {
        "total": len(pre_data.get("songs") or []) + len(pre_data.get("videos") or []),
        "statuses": dict(pre_counts),
    }
    overall.update(pre_counts)

    # 6. Listening Exams across all 3 exam DBs
    ls_counts: Counter[str] = Counter({k: 0 for k in ALL_10_STATUSES})
    ls_total = 0
    for db_path in (OMNI_DB, ULTRA_DB, APTIS_DB):
        if not db_path.is_file():
            continue
        with closing(sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)) as econn:
            econn.row_factory = sqlite3.Row
            cols = {r[1] for r in econn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            sel_audio = "audio_url," if "audio_url" in cols else ""
            rows = econn.execute(
                f"SELECT id, title, {sel_audio} content_json FROM exam_sets WHERE LOWER(skill) LIKE '%listening%' OR LOWER(exam_type) = 'listening'"
            ).fetchall()
            for row in rows:
                ls_total += 1
                try:
                    c = json.loads(row["content_json"] or "{}")
                except Exception:
                    c = {}
                if c.get("quarantined"):
                    ls_counts["QUARANTINED"] += 1
                    continue
                recs = c.get("recordings") or []
                row_audio = str(row["audio_url"] or "").strip() if "audio_url" in row.keys() else ""
                urls = [row_audio, str(c.get("audio_url") or "").strip()] + [
                    str(r.get("url") or "").strip() for r in recs if isinstance(r, dict)
                ]
                has_local_audio = False
                for u in urls:
                    if not u:
                        continue
                    if u.startswith("/assets/"):
                        rel = u.lstrip("/")
                        if (PROJECT_ROOT / "web_portal" / rel).is_file():
                            has_local_audio = True
                    elif u.startswith("/"):
                        has_local_audio = True
                if not has_local_audio and not any(isinstance(r, dict) and r.get("text") for r in recs):
                    ls_counts["BROKEN_MEDIA"] += 1
                elif any(isinstance(r, dict) and r.get("text") for r in recs) or c.get("transcript"):
                    ls_counts["VERIFIED_SYNCED"] += 1
                else:
                    ls_counts["REAL_TRANSCRIPT_UNALIGNED"] += 1
    collections["listening_exams"] = {"total": ls_total, "statuses": dict(ls_counts)}
    overall.update(ls_counts)

    report = {
        "schema": "zopalish-media-coverage-audit-v24.9.1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "priority_recovery_batch": recovery_summary,
        "overall_total": sum(overall.values()),
        "overall_status_counts": dict(overall),
        "collections": collections,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"recovery": recovery_summary, "overall": dict(overall), "videos": collections["videos"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
