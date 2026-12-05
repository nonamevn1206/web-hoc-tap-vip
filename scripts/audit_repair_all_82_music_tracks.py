"""
Zopalish V5.8 — All-82 Music Track Timing Audit & Boundary Repair.

Inspects and repairs all 82 tracks in `data/omni_english.db` (`music_tracks.lyrics_json`):
1. Safely backs up `data/omni_english.db` via sqlite3 `.backup()` to
   `data/backups/omni_english_pre_v58.sqlite` and `music_tracks` JSON to
   `data/backups/music_tracks_pre_v58.json`.
2. Smooths squashed/prematurely cut lines (e.g. 10ms-500ms lines followed by dead
   instrumental slack or oversized windows) by rebalancing squashed clusters
   proportionally to word/syllable speaking time without creating overlaps.
3. Guarantees for all 82 tracks:
   - Strictly monotonic `0 <= start_ms < end_ms <= duration_sec * 1000`
   - Zero overlapping lines (`prev_end_ms <= next_start_ms`)
   - Clean breathing gaps (80ms when span allows) and >= 900ms per line
   - Updated `instrumental_gaps` (> 8000ms), `start`/`end` float mirrors,
     and `words_ms: []` / `has_word_timing: false` integrity.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
BACKUP_SQLITE = PROJECT_ROOT / "data" / "backups" / "omni_english_pre_v58.sqlite"
BACKUP_JSON = PROJECT_ROOT / "data" / "backups" / "music_tracks_pre_v58.json"

MIN_COMFORTABLE_LINE_MS = 950
GAP_BREATH_MS = 80
GAP_CAP_THRESHOLD_MS = 10000
INSTRUMENTAL_GAP_THRESHOLD_MS = 8000


def estimate_sung_ms(en_text: str) -> int:
    words = [w for w in str(en_text or "").strip().split() if w]
    return min(6800, max(1800, len(words) * 460))


def min_required_ms(en_text: str) -> int:
    words = [w for w in str(en_text or "").strip().split() if w]
    return min(2400, max(MIN_COMFORTABLE_LINE_MS, len(words) * 240))


def detect_instrumental_gaps(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    if not lines:
        return gaps
    if lines[0]["start_ms"] > INSTRUMENTAL_GAP_THRESHOLD_MS:
        gaps.append({
            "start_ms": 0,
            "end_ms": lines[0]["start_ms"],
            "duration_ms": lines[0]["start_ms"],
            "kind": "intro",
        })
    for i in range(len(lines) - 1):
        g_start = lines[i]["end_ms"]
        g_end = lines[i + 1]["start_ms"]
        dur = g_end - g_start
        if dur > INSTRUMENTAL_GAP_THRESHOLD_MS:
            gaps.append({
                "start_ms": g_start,
                "end_ms": g_end,
                "duration_ms": dur,
                "kind": "interlude",
            })
    return gaps


def repair_track_lines(raw_lines: list[dict[str, Any]], duration_sec: int) -> tuple[list[dict[str, Any]], dict[str, int]]:
    dur_ms = max(2000, int(duration_sec or 0) * 1000)
    stats = {"squashed_clusters_smoothed": 0, "overlaps_fixed": 0, "clamped_lines": 0}

    cleaned: list[dict[str, Any]] = []
    for item in raw_lines:
        if not isinstance(item, dict):
            continue
        en = str(item.get("en") or "").strip()
        if not en:
            continue
        vi = str(item.get("vi") or "").strip()
        if item.get("start_ms") is not None:
            st = int(round(float(item["start_ms"])))
        else:
            st = int(round(float(item.get("start") or 0.0) * 1000.0))
        st = max(0, min(dur_ms - 500, st))
        entry: dict[str, Any] = {
            "start_ms": st,
            "en": en,
            "vi": vi,
            "has_word_timing": False,
        }
        if item.get("key_phrase") and str(item["key_phrase"]).strip():
            entry["key_phrase"] = str(item["key_phrase"]).strip()
        cleaned.append(entry)

    n = len(cleaned)
    if n == 0:
        return [], stats

    # Pass 1: Smooth squashed clusters where lines are cramped (< min_required_ms)
    # while adjacent gap / slack is available before the next anchor line (or track end).
    i = 0
    while i < n:
        next_st = cleaned[i + 1]["start_ms"] if i + 1 < n else dur_ms
        req_i = min_required_ms(cleaned[i]["en"])
        if next_st - cleaned[i]["start_ms"] < req_i:
            # Find contiguous cluster [i .. j] that needs breathing room
            j = i
            while j + 1 < n:
                span_j = (cleaned[j + 1]["start_ms"] if j + 1 < n else dur_ms) - cleaned[j]["start_ms"]
                # Also absorb the following line if it's either cramped itself OR holds huge slack (> 7000ms)
                next_span = (cleaned[j + 2]["start_ms"] if j + 2 < n else dur_ms) - cleaned[j + 1]["start_ms"]
                if span_j < min_required_ms(cleaned[j]["en"]) or next_span > 7000:
                    j += 1
                    if next_span > 7000:
                        break
                else:
                    break

            # Allow borrowing from preceding tail if cluster hits track end (dur_ms)
            cluster_start = cleaned[i]["start_ms"]
            cluster_limit = cleaned[j + 1]["start_ms"] - GAP_BREATH_MS if (j + 1 < n) else dur_ms
            if j == n - 1:
                needed_min = sum(min_required_ms(cleaned[k]["en"]) for k in range(i, j + 1))
                if cluster_limit - cluster_start < needed_min and i > 0:
                    prev_floor = cleaned[i - 1]["start_ms"] + min_required_ms(cleaned[i - 1]["en"]) + GAP_BREATH_MS
                    shift_back = min(cluster_start - prev_floor, needed_min - (cluster_limit - cluster_start))
                    if shift_back > 0:
                        cluster_start -= shift_back
                        cleaned[i]["start_ms"] = cluster_start

            avail = max(1, cluster_limit - cluster_start)
            weights = [estimate_sung_ms(cleaned[k]["en"]) for k in range(i, j + 1)]
            target_total = sum(weights)
            # Use only as much window as genuinely needed (don't stretch over a long instrumental interlude)
            used_window = min(avail, max(target_total, sum(min_required_ms(cleaned[k]["en"]) for k in range(i, j + 1))))
            if used_window < avail and j == n - 1:
                used_window = min(avail, target_total)

            total_w = max(1, sum(weights))
            cursor = cluster_start
            for idx_k, k in enumerate(range(i, j + 1)):
                cleaned[k]["start_ms"] = int(round(cursor))
                slice_ms = (used_window * weights[idx_k]) / total_w
                cursor += max(MIN_COMFORTABLE_LINE_MS if used_window >= len(weights) * MIN_COMFORTABLE_LINE_MS else 500, slice_ms)

            stats["squashed_clusters_smoothed"] += 1
            i = j + 1
        else:
            i += 1

    # Pass 2: Enforce strictly increasing start_ms within [0, dur_ms)
    for k in range(n):
        max_start = dur_ms - (n - k) * MIN_COMFORTABLE_LINE_MS
        if max_start < 0:
            max_start = dur_ms - (n - k) * 500
        if cleaned[k]["start_ms"] > max_start:
            cleaned[k]["start_ms"] = max(0, max_start)
            stats["clamped_lines"] += 1
        if k > 0 and cleaned[k]["start_ms"] < cleaned[k - 1]["start_ms"] + MIN_COMFORTABLE_LINE_MS:
            new_st = cleaned[k - 1]["start_ms"] + MIN_COMFORTABLE_LINE_MS
            if new_st <= max_start:
                cleaned[k]["start_ms"] = new_st
                stats["overlaps_fixed"] += 1

    # Pass 3: Compute clean non-overlapping end_ms and float mirrors
    for k in range(n):
        st = cleaned[k]["start_ms"]
        if k < n - 1:
            next_st = cleaned[k + 1]["start_ms"]
            span = next_st - st
            if span > GAP_CAP_THRESHOLD_MS:
                end_ms = min(next_st - 150, st + estimate_sung_ms(cleaned[k]["en"]))
            elif span >= MIN_COMFORTABLE_LINE_MS + GAP_BREATH_MS:
                end_ms = next_st - GAP_BREATH_MS
            else:
                end_ms = next_st
        else:
            end_ms = min(dur_ms, st + max(3200, estimate_sung_ms(cleaned[k]["en"])))

        if end_ms <= st:
            end_ms = min(dur_ms, st + 500)
        if k < n - 1 and end_ms > cleaned[k + 1]["start_ms"]:
            end_ms = cleaned[k + 1]["start_ms"]
        if end_ms > dur_ms:
            end_ms = dur_ms

        cleaned[k]["end_ms"] = int(end_ms)
        cleaned[k]["start"] = round(cleaned[k]["start_ms"] / 1000.0, 3)
        cleaned[k]["end"] = round(cleaned[k]["end_ms"] / 1000.0, 3)

    return cleaned, stats


def verify_invariants(lines: list[dict[str, Any]], duration_sec: int) -> list[str]:
    errors: list[str] = []
    dur_ms = int(duration_sec or 0) * 1000
    prev_end = -1
    for i, ln in enumerate(lines):
        st = ln.get("start_ms")
        en = ln.get("end_ms")
        if not isinstance(st, int) or not isinstance(en, int):
            errors.append(f"line {i}: non-integer start_ms/end_ms")
            continue
        if not (0 <= st < en <= dur_ms):
            errors.append(f"line {i}: bounds invariant failed (0 <= {st} < {en} <= {dur_ms})")
        if st < prev_end:
            errors.append(f"line {i}: overlap ({st} < {prev_end})")
        if en - st < 900:
            errors.append(f"line {i}: duration too short ({en - st}ms)")
        prev_end = en
    return errors


def _backup_music_data(rows: list[sqlite3.Row]) -> dict[str, str]:
    BACKUP_SQLITE.parent.mkdir(parents=True, exist_ok=True)
    status: dict[str, str] = {}
    if not BACKUP_SQLITE.exists():
        src = sqlite3.connect(str(OMNI_DB), timeout=15.0)
        dst = sqlite3.connect(str(BACKUP_SQLITE), timeout=15.0)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        status["sqlite"] = f"created:{BACKUP_SQLITE.name}"
    else:
        status["sqlite"] = f"preserved:{BACKUP_SQLITE.name}"

    if not BACKUP_JSON.exists():
        payload = {
            "backed_up_at_utc": datetime.now(timezone.utc).isoformat(),
            "track_count": len(rows),
            "tracks": [dict(r) for r in rows],
        }
        BACKUP_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        status["json"] = f"created:{BACKUP_JSON.name}"
    else:
        status["json"] = f"preserved:{BACKUP_JSON.name}"
    return status


def main() -> int:
    if not OMNI_DB.exists():
        raise FileNotFoundError(f"Database not found: {OMNI_DB}")

    conn = sqlite3.connect(str(OMNI_DB), timeout=60.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 60000;")
    try:
        rows = conn.execute(
            "SELECT id, slug, title, artist, genre, cefr, youtube_id, duration_sec, lyrics_json FROM music_tracks ORDER BY id ASC"
        ).fetchall()
        assert len(rows) == 82, f"Expected 82 music tracks, found {len(rows)}"

        backup_status = _backup_music_data(rows)

        pre_short_lines = 0
        post_short_lines = 0
        tracks_repaired = 0
        total_lines = 0
        total_gaps = 0
        failures: list[dict[str, Any]] = []
        updates: list[tuple[str, int]] = []

        for r in rows:
            tid = int(r["id"])
            dur_sec = int(r["duration_sec"] or 0)
            yt_id = str(r["youtube_id"] or "").strip()
            raw_obj = json.loads(r["lyrics_json"] or "{}")
            raw_lines = raw_obj.get("lines", []) if isinstance(raw_obj, dict) else (raw_obj if isinstance(raw_obj, list) else [])

            for ln in raw_lines:
                if isinstance(ln, dict) and ln.get("start_ms") is not None and ln.get("end_ms") is not None:
                    if int(ln["end_ms"]) - int(ln["start_ms"]) < 900:
                        pre_short_lines += 1

            repaired_lines, stats = repair_track_lines(raw_lines, dur_sec)
            errs = verify_invariants(repaired_lines, dur_sec)
            if errs:
                failures.append({"id": tid, "title": r["title"], "errors": errs})

            for ln in repaired_lines:
                if ln["end_ms"] - ln["start_ms"] < 900:
                    post_short_lines += 1

            if stats["squashed_clusters_smoothed"] or stats["overlaps_fixed"] or stats["clamped_lines"]:
                tracks_repaired += 1

            gaps = detect_instrumental_gaps(repaired_lines)
            total_lines += len(repaired_lines)
            total_gaps += len(gaps)

            rec_id = (raw_obj.get("recording_identity") if isinstance(raw_obj, dict) else None) or {
                "provider": "youtube",
                "provider_id": yt_id,
                "duration_sec": dur_sec,
                "edition": "official_audio_sync",
            }
            global_offset_ms = int(raw_obj.get("global_offset_ms") or 0) if isinstance(raw_obj, dict) else 0
            timing_source = str((raw_obj.get("timing_source") if isinstance(raw_obj, dict) else None) or "lrc_imported_end_normalized")
            review_state = str((raw_obj.get("review_state") if isinstance(raw_obj, dict) else None) or "auto_normalized_needs_review")

            structured: dict[str, Any] = {
                "recording_identity": rec_id,
                "global_offset_ms": global_offset_ms,
                "sync_offset_sec": round(global_offset_ms / 1000.0, 3),
                "timing_source": timing_source,
                "review_state": review_state,
                "instrumental_gaps": gaps,
                "lines": repaired_lines,
            }
            if isinstance(raw_obj, dict) and raw_obj.get("calibration_note"):
                structured["calibration_note"] = raw_obj["calibration_note"]

            updates.append((json.dumps(structured, ensure_ascii=False), tid))

        assert not failures, f"Music timing invariant failures: {failures}"
        assert post_short_lines == 0, f"Short lines (<900ms) still remain: {post_short_lines}"

        with conn:
            conn.executemany("UPDATE music_tracks SET lyrics_json = ? WHERE id = ?", updates)

        report = {
            "ok": True,
            "backup": backup_status,
            "total_tracks": len(rows),
            "tracks_with_smoothed_boundaries": tracks_repaired,
            "total_lines": total_lines,
            "total_instrumental_gaps": total_gaps,
            "pre_short_lines_lt_900ms": pre_short_lines,
            "post_short_lines_lt_900ms": post_short_lines,
            "invariant_failures": len(failures),
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
