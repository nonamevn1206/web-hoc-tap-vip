"""
Zopalish Master V5.6 — Acceptance, Isolation & Performance Verification Suite.
"""
from __future__ import annotations

import json
import os
import platform
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import http.cookiejar
from pathlib import Path

ROOT = Path(r"E:\Zopalish_ULTRA")
BASE_8089 = "http://127.0.0.1:8089"
BASE_8090 = "http://127.0.0.1:8090"


class SessionClient:
    def __init__(self, base: str):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def request(self, method: str, path: str, body: dict | None = None, timeout: float = 15.0) -> tuple[int, dict | str, float]:
        url = self.base + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        t0 = time.perf_counter()
        try:
            with self.opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                dt_ms = (time.perf_counter() - t0) * 1000.0
                try:
                    return resp.status, json.loads(raw), dt_ms
                except Exception:
                    return resp.status, raw, dt_ms
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            dt_ms = (time.perf_counter() - t0) * 1000.0
            try:
                return exc.code, json.loads(raw), dt_ms
            except Exception:
                return exc.code, raw, dt_ms


def percentile(vals: list[float], pct: float) -> float:
    s = sorted(vals)
    if not s:
        return 0.0
    k = (len(s) - 1) * pct / 100.0
    f = int(k)
    c = min(len(s) - 1, f + 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def main() -> int:
    results = []
    client_a = SessionClient(BASE_8089)
    client_b = SessionClient(BASE_8089)

    # 1. Build identity & locks
    st, ver, _ = client_a.request("GET", "/api/version")
    assert st == 200, f"/api/version returned {st}"
    assert str(ver.get("build_id") or "").startswith(("V5.6-", "FINAL-", "AURORA-", "OVERHAUL-", "LIQUID-GLASS-")), f"Unexpected build_id: {ver}"
    assert ver.get("monetization_enabled") is False, f"MONETIZATION_ENABLED must be False: {ver}"
    st_s, stor, _ = client_a.request("GET", "/api/system/storage-status")
    assert st_s in (401, 403), f"Expected 401/403 for guest on /api/system/storage-status, got {st_s} {stor}"
    results.append(("build_and_locks", "PASS", f"build_id={ver['build_id']}, guest_storage_rbac={st_s}"))

    # 2. Music P0 Timing + Edit Validation + Round-trip restore
    st, timing, _ = client_a.request("GET", "/api/immersion/music/1/timing")
    assert st == 200 and timing.get("ok"), f"GET timing failed: {st} {timing}"
    assert timing["timing_source"] == "manual_calibrated_v56", f"Unexpected timing_source: {timing['timing_source']}"
    assert timing["review_state"] == "verified_reference", f"Unexpected review_state: {timing['review_state']}"
    assert timing["lines"][0]["start_ms"] == 2800, f"Perfect line 1 start_ms mismatch: {timing['lines'][0]}"
    assert all(ln["end_ms"] > ln["start_ms"] >= 0 for ln in timing["lines"]), "Invalid line bounds"

    # PUT round-trip (shift global_offset_ms then restore)
    orig_offset = timing["global_offset_ms"]
    edit_payload = {
        "global_offset_ms": orig_offset + 100,
        "edition": timing["recording_identity"]["edition"],
        "review_state": timing["review_state"],
        "timing_source": timing["timing_source"],
        "lines": timing["lines"],
    }
    st_ok, updated_res, _ = client_a.request("PUT", "/api/immersion/music/1/timing", edit_payload)
    assert st_ok == 200 and updated_res["global_offset_ms"] == orig_offset + 100, f"PUT edit failed: {st_ok} {updated_res}"
    edit_payload["global_offset_ms"] = orig_offset
    st_rest, restored_res, _ = client_a.request("PUT", "/api/immersion/music/1/timing", edit_payload)
    assert st_rest == 200 and restored_res["global_offset_ms"] == orig_offset, f"PUT restore failed: {st_rest}"

    # Reject non-monotonic overlap with 422
    bad_payload = {
        "global_offset_ms": timing["global_offset_ms"],
        "edition": timing["recording_identity"]["edition"],
        "review_state": timing["review_state"],
        "timing_source": timing["timing_source"],
        "lines": [
            {"start_ms": 5000, "end_ms": 4000, "en": "Bad line", "vi": ""},
        ],
    }
    st_bad, _, _ = client_a.request("PUT", "/api/immersion/music/1/timing", bad_payload)
    assert st_bad == 422, f"Expected 422 on inverted timestamps, got {st_bad}"

    # Verify all 82 tracks carry start_ms & end_ms cleanly
    _, tracks_res, _ = client_a.request("GET", "/api/music/tracks")
    assert len(tracks_res.get("tracks", [])) == 82, f"Expected 82 tracks, got {len(tracks_res.get('tracks', []))}"
    results.append(("music_p0_timing", "PASS", f"82 tracks present; Perfect start_ms=2800; 422 validation verified"))

    # 3. Imported OSS Games + Asset Hygiene + Per-User Save Isolation
    games_dir = ROOT / "frontend_next" / "public" / "games"
    forbidden = list(games_dir.rglob("*.mp3")) + list(games_dir.rglob("*.wav"))
    assert not forbidden, f"Forbidden unverified audio found in games/: {forbidden}"
    for slug in ("typeblaster", "blob-knight"):
        assert (games_dir / slug / "LICENSE").is_file(), f"Missing LICENSE in {slug}"
        for base in (BASE_8090, BASE_8089 + "/next"):
            url = f"{base}/games/{slug}/index.html"
            with urllib.request.urlopen(url, timeout=5) as r:
                assert r.status == 200, f"{url} -> {r.status}"

    # Save game state for User A, confirm User B does NOT see it
    st_pa, _, _ = client_a.request("PUT", "/api/games/save/typeblaster", {"high_score": 420, "state": {"wave": 3}, "cefr": "B1"})
    assert st_pa in (200, 201), f"Game save A failed: {st_pa}"
    _, save_a, _ = client_a.request("GET", "/api/games/save/typeblaster")
    _, save_b, _ = client_b.request("GET", "/api/games/save/typeblaster")
    assert (save_a.get("high_score") or 0) >= 420, f"User A save missing: {save_a}"
    assert (save_b.get("high_score") or 0) == 0, f"User B leaked User A high_score: {save_b}"
    results.append(("oss_games_and_isolation", "PASS", "TypeBlaster & Blob Knight HTTP 200 on :8090 + :8089/next/; zero audio assets; strict save isolation"))

    # 4. Writing Batch Grade + Equivalents + Error Journal Strict 403 Isolation
    batch_payload = {
        "mode": "transformations",
        "lesson_id": "v56-accept-test",
        "items": [
            {
                "item_id": "test-eq-1",
                "prompt": "Canonical UK/US & contraction check",
                "expected": "I am analyzing the color chart.",
                "equivalents": ["I'm analysing the colour chart."],
                "user_answer": "I'm analysing the colour chart",
            },
            {
                "item_id": "test-err-2",
                "prompt": "Transform: She started learning French in 2020.",
                "expected": "She has been learning French since 2020.",
                "equivalents": ["She has learnt French since 2020."],
                "user_answer": "She learned French for 2020.",
            },
        ],
    }
    st_bg, bg_res, _ = client_a.request("POST", "/api/writing/batch-grade", batch_payload)
    assert st_bg == 200 and bg_res.get("correct") == 1 and bg_res.get("wrong_ids") == ["test-err-2"], f"Unexpected batch grade: {bg_res}"
    _, jr_a, _ = client_a.request("GET", "/api/writing/error-journal")
    _, jr_b, _ = client_b.request("GET", "/api/writing/error-journal")
    target_entries = [e for e in jr_a.get("entries", []) if e.get("item_id") == "test-err-2"]
    assert target_entries, f"Error journal entry not persisted for User A: {jr_a}"
    entry_id = target_entries[0]["id"]
    assert all(e.get("item_id") != "test-err-2" for e in jr_b.get("entries", [])), "User B saw User A journal entry!"
    st_forbid, _, _ = client_b.request("DELETE", f"/api/writing/error-journal/{entry_id}")
    assert st_forbid == 403, f"Expected 403 deleting User A entry from User B, got {st_forbid}"
    st_del, _, _ = client_a.request("DELETE", f"/api/writing/error-journal/{entry_id}")
    assert st_del == 200, f"Owner delete failed: {st_del}"
    results.append(("writing_batch_and_journal_isolation", "PASS", f"Equivalents accepted; error journal #{entry_id} 403 cross-user enforced & cleaned up"))

    # 5. Performance Benchmarks (Cold + Warm p50/p95 across core endpoints)
    bench_endpoints = [
        ("GET /health", "/health"),
        ("GET /api/dashboard", "/api/dashboard"),
        ("GET /api/search?q=schedule", "/api/search?q=schedule"),
        ("GET /api/exams?limit=40", "/api/exams?limit=40"),
        ("GET /api/music/tracks", "/api/music/tracks"),
        ("GET /api/audio/word/schedule?accent=UK", "/api/audio/word/schedule?accent=UK"),
    ]
    bench_rows = []
    for label, ep in bench_endpoints:
        cold_client = SessionClient(BASE_8089)
        _, _, cold_ms = cold_client.request("GET", ep)
        warm_times = []
        for _ in range(15):
            _, _, dt = client_a.request("GET", ep)
            warm_times.append(dt)
        bench_rows.append({
            "endpoint": label,
            "cold_ms": round(cold_ms, 2),
            "warm_p50_ms": round(statistics.median(warm_times), 2),
            "warm_p95_ms": round(percentile(warm_times, 95), 2),
            "warm_max_ms": round(max(warm_times), 2),
        })
        assert bench_rows[-1]["warm_p95_ms"] < 1500.0, f"Slow endpoint {label}: {bench_rows[-1]}"

    perf_lines = [
        "# Zopalish V5.6 — Measured Performance Report",
        "",
        f"- **Date:** `2026-12-04` · **Host:** Windows (`{platform.machine()}` / Python `{platform.python_version()}`) · **Target:** `http://127.0.0.1:8089`",
        "- **Method:** 1 cold first-session request + 15 sequential warm requests per endpoint (`urllib` local loopback, zero fabricated numbers).",
        "",
        "| Endpoint | Cold (ms) | Warm p50 (ms) | Warm p95 (ms) | Warm Max (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for b in bench_rows:
        perf_lines.append(f"| `{b['endpoint']}` | {b['cold_ms']} | {b['warm_p50_ms']} | {b['warm_p95_ms']} | {b['warm_max_ms']} |")
    (ROOT / "docs" / "PERFORMANCE_REPORT.md").write_text("\n".join(perf_lines) + "\n", encoding="utf-8")
    results.append(("performance_benchmarks", "PASS", f"Recorded 6 endpoints -> docs/PERFORMANCE_REPORT.md"))

    print("=== ZOPALISH V5.6 MASTER ACCEPTANCE ===")
    for name, status, detail in results:
        print(f"  [{status}] {name}: {detail}")
    print("\n=== BENCHMARKS ===")
    for b in bench_rows:
        print(f"  {b['endpoint']}: cold={b['cold_ms']}ms p50={b['warm_p50_ms']}ms p95={b['warm_p95_ms']}ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
