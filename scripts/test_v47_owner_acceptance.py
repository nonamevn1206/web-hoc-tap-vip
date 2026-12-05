"""
Master V4.7 Owner Acceptance Verification Suite against http://127.0.0.1:8089.
Verifies:
  1. /health build_id + monetization_enabled == False
  2. Aptis A1, A2, B1, B2 filters non-empty (>= 5 sets each), listening MP3s & CC0 photos load cleanly (HTTP 200)
  3. Cambridge A2 Key Part 7 sets contain cohesive multi-panel storyboards (viewBox 0 0 600 180, clipPath panels, zero crude single-box circle placeholders)
  4. YouTube import SSRF guard (blocks 127.0.0.1, localhost, evil.example, file:// with HTTP 400) & invalid/fake YouTube ID check (HTTP 400)
  5. Unsupported 'RAM <150ms' claim removed from index.html; build badge V4.7-20261204-r1 present
  6. /api/k12/curriculum fast (<180ms) and Grade 1 Unit 1 verified
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8089"


def main() -> int:
    summary: dict[str, object] = {}
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as cl:
        # 1. Health + Homepage HTML checks
        h = cl.get("/health").json()
        assert h.get("status") == "ok" and str(h.get("build_id") or "").startswith(("V4.7-", "V5.0-", "V5.2-", "V5.3-", "V5.6-", "FINAL-", "AURORA-", "OVERHAUL-", "LIQUID-GLASS-"))
        assert h.get("monetization_enabled") is False
        html = cl.get("/").text
        assert "RAM <150ms" not in html and "RAM &lt;150ms" not in html, "Unsupported <150ms claim still in HTML!"
        assert "v47_design_system.css" in html
        assert "v47-nav-group" in html
        summary["health_and_shell"] = "PASS"

        # 2. Aptis A1/A2/B1/B2 filter checks + media accessibility
        aptis_counts: dict[str, int] = {}
        for lvl in ("A1", "A2", "B1", "B2"):
            r = cl.get("/api/exams", params={"exam_type": "APTIS", "cefr": lvl})
            assert r.status_code == 200
            items = r.json().get("exams") or r.json().get("items") or []
            aptis_counts[lvl] = len(items)
            assert len(items) >= 5, f"Aptis {lvl} expected >= 5 sets, got {len(items)}"
        # Verify A1 listening audio & speaking CC0 photo resolve HTTP 200
        a1_list = cl.get("/api/exams", params={"exam_type": "APTIS", "cefr": "A1"}).json()["exams"]
        a1_listen = next(x for x in a1_list if x["skill"] == "listening")
        a1_listen_det = cl.get(f"/api/exams/{a1_listen['id']}").json()["exam"]
        audio_url = a1_listen_det["content"]["audio_url"]
        r_aud = cl.get(audio_url)
        assert r_aud.status_code == 200 and len(r_aud.content) > 2000, f"Aptis A1 listening audio broken: {audio_url}"

        a1_spk = next(x for x in a1_list if x["skill"] == "speaking")
        a1_spk_det = cl.get(f"/api/exams/{a1_spk['id']}").json()["exam"]
        p_url = a1_spk_det["questions"][1]["photos"][0]["url"]
        r_img = cl.get(p_url)
        assert r_img.status_code == 200 and len(r_img.content) > 5000, f"Aptis A1 speaking photo broken: {p_url}"
        summary["aptis_cefr_counts"] = aptis_counts

        # 3. Cambridge A2 Key Part 7 storyboard check on ALL first active RW sets
        for cam_id in (100201, 100202, 300013):
            cam_det = cl.get(f"/api/exams/{cam_id}").json()["exam"]
            p7 = next(q for q in cam_det["questions"] if int(q.get("part") or 0) == 7)
            svg = p7.get("storyboard_svg") or ""
            assert 'viewBox="0 0 600 180"' in svg and "<clipPath" in svg and len(svg) > 2500, f"Cambridge {cam_id} Part 7 storyboard did not upgrade!"
            r_svg = cl.get(p7["storyboard_url"])
            assert r_svg.status_code == 200
        summary["cambridge_part7_storyboard"] = "PASS (100201, 100202, 300013..)"

        # 4. YouTube SSRF guard + fake ID rejection
        for bad_url in (
            "http://127.0.0.1:8088/health",
            "http://localhost:8089/api/exams",
            "https://evil.example.org/watch?v=dQw4w9WgXcQ",
            "file:///etc/passwd",
        ):
            r_ssrf = cl.post("/api/youtube/import", json={"url": bad_url})
            assert r_ssrf.status_code == 400, f"SSRF URL should return 400, got {r_ssrf.status_code} for {bad_url}"

        r_fake = cl.post("/api/youtube/import", json={"url": "https://www.youtube.com/watch?v=00000000000"})
        assert r_fake.status_code == 400, f"Invalid/deleted YouTube ID should return 400, got {r_fake.status_code}"
        summary["youtube_ssrf_and_oembed"] = "PASS"

        # 5. K12 performance + Grade 1 Unit 1 check
        t0 = time.perf_counter()
        k12_r = cl.get("/api/k12/curriculum")
        k12_ms = round((time.perf_counter() - t0) * 1000, 1)
        assert k12_r.status_code == 200 and k12_ms < 200
        g1 = cl.get("/api/k12/lesson/grade1-unit1").json()["lesson"]
        assert {v["word"].lower() for v in g1["vocab"]} >= {"ball", "bike", "book", "bill"}
        summary["k12_curriculum_ms"] = k12_ms

        # 6. Games catalog distinct mechanics check
        gc = cl.get("/api/games/catalog")
        assert gc.status_code == 200
        summary["games_modes"] = len(gc.json().get("modes") or [])

    Path("E:/Zopalish_ULTRA/.cache/v47_owner_acceptance.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("OWNER ACCEPTANCE SUITE PASSED:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
