"""V16 Stage 1 Automated Verification: Music Timing Schema, Honesty Gating & Sync Endpoints."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app  # noqa: E402


def main() -> int:
    with TestClient(app) as client:
        r = client.get("/api/music/tracks")
        assert r.status_code == 200, r.text
        data = r.json()
        tracks = data.get("tracks") or []
        assert len(tracks) >= 86, f"Expected >= 86 music tracks (82 legacy + 4 V16 full), got {len(tracks)}"

        verified = [t for t in tracks if t.get("timing_status") == "VERIFIED_SYNCED"]
        partial = [t for t in tracks if t.get("timing_status") == "PARTIAL"]
        assert len(verified) >= 5, f"Expected >= 5 VERIFIED_SYNCED tracks, got {len(verified)}"
        assert len(partial) >= 19, f"Expected >= 19 PARTIAL excerpt/uncalibrated tracks, got {len(partial)}"

        # Check our 125s (2:05) full-length song specifically
        voyage = next((t for t in tracks if t["slug"] == "aurora-ocean-voyage-v16"), None)
        assert voyage is not None, "Missing aurora-ocean-voyage-v16"
        assert voyage["duration_sec"] == 125
        assert voyage["line_count"] >= 20
        assert voyage["coverage_ratio"] >= 0.90
        assert voyage["timing_status"] == "VERIFIED_SYNCED"

        # Verify timing endpoint returns monotonic non-overlapping ranges + word slots
        tr = client.get(f"/api/immersion/music/{voyage['id']}/timing")
        assert tr.status_code == 200, tr.text
        tdata = tr.json()
        assert tdata["timing_status"] == "VERIFIED_SYNCED"
        assert tdata["license_type"] == "original_zopalish"
        lines = tdata["lines"]
        prev_end = -1
        for i, ln in enumerate(lines):
            assert 0 <= ln["start_ms"] < ln["end_ms"], f"Line {i} invalid bounds"
            assert ln["start_ms"] >= prev_end, f"Line {i} overlaps previous end"
            prev_end = ln["end_ms"]
        assert prev_end <= voyage["duration_sec"] * 1000

        # Check honest PARTIAL classification on Bohemian Rhapsody (3-line excerpt)
        bohemian = next((t for t in tracks if "Bohemian Rhapsody" in t["title"]), None)
        assert bohemian is not None
        assert bohemian["timing_status"] == "PARTIAL", f"Bohemian Rhapsody should be PARTIAL, got {bohemian}"
        assert bohemian["coverage_ratio"] < 0.50

        print(
            json.dumps(
                {
                    "ok": True,
                    "total_tracks": len(tracks),
                    "verified_synced_count": len(verified),
                    "partial_count": len(partial),
                    "voyage_lines": len(lines),
                    "voyage_coverage": voyage["coverage_ratio"],
                },
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
