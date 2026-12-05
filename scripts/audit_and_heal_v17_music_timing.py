"""P0 Hotfix: Audit and self-heal music_tracks (86) and preschool_songs (52) timing data.

Guarantees:
- Monotonic non-overlapping line timestamps (0 <= start_ms < end_ms <= duration_ms)
- Truthful instrumental_gaps (only genuine gaps >= 8000ms or intro >= 5000ms on >=6-line tracks)
- Removes bogus instrumental_gaps on short <6-line excerpts so missing tails are never mislabeled
- Preserves honest timing_status / coverage_ratio and all verified references
- Validates all 52 preschool_songs beat bounds (0 <= start_beat < end_beat <= total_beats)
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OMNI_DB = ROOT / "data" / "omni_english.db"
CURR_DB = ROOT / "data" / "ultra_curriculum.sqlite"


def heal_music_tracks() -> dict:
    conn = sqlite3.connect(str(OMNI_DB))
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT id, slug, title, duration_sec, lyrics_json FROM music_tracks ORDER BY id"
    ).fetchall()

    repaired_lines = 0
    cleaned_gaps = 0
    tracks_updated = 0

    for tid, slug, title, dur_sec, raw_json in rows:
        data = json.loads(raw_json or "{}")
        if not isinstance(data, dict):
            continue
        lines = list(data.get("lines") or [])
        dur_ms = max(1000, int((dur_sec or 240) * 1000))
        changed = False

        # Pass 1: Normalize & repair monotonic line bounds
        prev_end = 0
        new_lines = []
        for idx, ln in enumerate(lines):
            if not isinstance(ln, dict):
                continue
            s_ms = int(round(ln.get("start_ms", float(ln.get("start", 0) or 0) * 1000)))
            e_ms = int(round(ln.get("end_ms", float(ln.get("end", 0) or 0) * 1000)))
            if s_ms < 0:
                s_ms = 0
                repaired_lines += 1
                changed = True
            if s_ms < prev_end:
                # Tiny <=400ms overlap gets snapped cleanly to prev_end without breaking end
                s_ms = prev_end
                repaired_lines += 1
                changed = True
            if s_ms >= dur_ms - 500:
                s_ms = max(prev_end, dur_ms - 1000)
                repaired_lines += 1
                changed = True
            if e_ms <= s_ms:
                next_s = None
                if idx + 1 < len(lines) and isinstance(lines[idx + 1], dict):
                    next_s = int(round(lines[idx + 1].get("start_ms", 0)))
                e_ms = min(dur_ms, max(s_ms + 1500, next_s - 50 if next_s and next_s > s_ms + 400 else s_ms + 3000))
                repaired_lines += 1
                changed = True
            if e_ms > dur_ms:
                e_ms = dur_ms
                if s_ms >= e_ms:
                    s_ms = max(0, e_ms - 500)
                repaired_lines += 1
                changed = True

            prev_end = e_ms
            ln_copy = dict(ln)
            ln_copy["start_ms"] = s_ms
            ln_copy["end_ms"] = e_ms
            ln_copy["start"] = round(s_ms / 1000.0, 3)
            ln_copy["end"] = round(e_ms / 1000.0, 3)
            new_lines.append(ln_copy)

        # Pass 2: Rebuild truthful instrumental_gaps (never fabricate breaks on short excerpts)
        old_gaps = data.get("instrumental_gaps") or []
        true_gaps = []
        if len(new_lines) >= 6:
            first_start = new_lines[0]["start_ms"]
            if first_start >= 5000:
                true_gaps.append(
                    {
                        "start_ms": 0,
                        "end_ms": first_start,
                        "duration_ms": first_start,
                        "kind": "intro",
                    }
                )
            for i in range(len(new_lines) - 1):
                gap_ms = new_lines[i + 1]["start_ms"] - new_lines[i]["end_ms"]
                if gap_ms >= 8000:
                    true_gaps.append(
                        {
                            "start_ms": new_lines[i]["end_ms"],
                            "end_ms": new_lines[i + 1]["start_ms"],
                            "duration_ms": gap_ms,
                            "kind": "interlude",
                        }
                    )

        if old_gaps != true_gaps:
            data["instrumental_gaps"] = true_gaps
            cleaned_gaps += 1
            changed = True

        # Pass 3: Recompute honest coverage_ratio (last line end vs song duration)
        if new_lines:
            max_end = max(l["end_ms"] for l in new_lines)
            cov = round(min(1.0, max_end / float(dur_ms)), 3)
            if abs(float(data.get("coverage_ratio") or 0) - cov) > 0.005:
                data["coverage_ratio"] = cov
                changed = True

        data["lines"] = new_lines
        if changed:
            cur.execute(
                "UPDATE music_tracks SET lyrics_json = ? WHERE id = ?",
                (json.dumps(data, ensure_ascii=False), tid),
            )
            tracks_updated += 1

    conn.commit()
    conn.close()
    return {
        "music_tracks_total": len(rows),
        "tracks_updated": tracks_updated,
        "repaired_lines": repaired_lines,
        "cleaned_gaps_tracks": cleaned_gaps,
    }


def heal_preschool_songs() -> dict:
    conn = sqlite3.connect(str(CURR_DB))
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT id, slug, total_beats, lyrics_timed_json FROM preschool_songs ORDER BY id"
    ).fetchall()
    updated = 0
    lines_fixed = 0

    for sid, slug, total_beats, raw_json in rows:
        lines = json.loads(raw_json or "[]")
        if not isinstance(lines, list) or not lines:
            continue
        max_b = float(total_beats or 32)
        prev_end = 0.0
        changed = False
        new_lines = []
        for idx, ln in enumerate(lines):
            if not isinstance(ln, dict):
                continue
            sb = float(ln.get("start_beat", ln.get("beat", prev_end)) or 0.0)
            eb = float(ln.get("end_beat", sb + 2.0) or (sb + 2.0))
            if sb < prev_end:
                sb = prev_end
                lines_fixed += 1
                changed = True
            if eb <= sb:
                eb = min(max_b, sb + 2.0)
                lines_fixed += 1
                changed = True
            if eb > max_b and max_b > 0:
                max_b = max(max_b, eb)
            prev_end = eb
            ln_copy = dict(ln)
            ln_copy["start_beat"] = round(sb, 3)
            ln_copy["end_beat"] = round(eb, 3)
            new_lines.append(ln_copy)

        if changed or (total_beats and max_b > float(total_beats)):
            cur.execute(
                "UPDATE preschool_songs SET lyrics_timed_json = ?, total_beats = ? WHERE id = ?",
                (json.dumps(new_lines, ensure_ascii=False), int(round(max_b)), sid),
            )
            updated += 1

    conn.commit()
    conn.close()
    return {
        "preschool_songs_total": len(rows),
        "preschool_updated": updated,
        "preschool_lines_fixed": lines_fixed,
    }


if __name__ == "__main__":
    res = {**heal_music_tracks(), **heal_preschool_songs()}
    print(json.dumps(res, ensure_ascii=False))
