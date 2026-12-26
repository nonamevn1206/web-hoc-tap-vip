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
        commercial = [t for t in tracks if t.get("license_type") == "commercial_embed_only"]
        assert len(verified) >= 8, f"Expected >= 8 VERIFIED_SYNCED PD/Original tracks, got {len(verified)}"
        for vt in verified:
            assert vt.get("license_type") in ("original_zopalish", "public_domain"), (
                f"VERIFIED_SYNCED track must be PD/Original, got {vt}"
            )
        assert len(commercial) >= 80, f"Expected >= 80 commercial_embed_only tracks, got {len(commercial)}"
        for ct in commercial:
            assert ct.get("line_count") == 0, f"Commercial track must not store lyrics: {ct}"
            assert ct.get("timing_status") == "UNTIMED", f"Commercial track must be UNTIMED: {ct}"
            assert ct.get("review_state") == "rights_redacted_commercial", ct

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

        # Check copyright-compliant redaction on Bohemian Rhapsody (YouTube embed only)
        bohemian = next((t for t in tracks if "Bohemian Rhapsody" in t["title"]), None)
        assert bohemian is not None
        assert bohemian["license_type"] == "commercial_embed_only", bohemian
        assert bohemian["timing_status"] == "UNTIMED", bohemian
        assert bohemian["line_count"] == 0, bohemian

        print(
            json.dumps(
                {
                    "ok": True,
                    "total_tracks": len(tracks),
                    "verified_synced_count": len(verified),
                    "commercial_redacted_count": len(commercial),
                    "voyage_lines": len(lines),
                    "voyage_coverage": voyage["coverage_ratio"],
                },
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
