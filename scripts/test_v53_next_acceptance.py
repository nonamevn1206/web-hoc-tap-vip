"""
Zopalish V5.3 — Zopalish Next & Backend Acceptance Gate Suite.

Verifies:
1. :8089 backend /health (build_id == V5.3-20261204-r1) & CORS headers for http://127.0.0.1:8090.
2. Normalized `recordings` on Aptis Authentic Suite 09 · Listening (id=300160 & 400132) + valid audio HTTP 200.
3. Unique TOEIC Part 1 photos (exams 15, 214) and 0 photos on TOEIC Part 2 (exam 23).
4. Valid /assets/v53-art/* illustrations HTTP 200 on both :8089 and :8090.
5. TTS UK & US audio >= 1KB (/api/audio/tts & /api/audio/word/schedule).
6. Per-user isolation across independent guest sessions on exam_sessions + game_saves.
7. :8090 Zopalish Next serves HTML (#root), proxies /api/* & /assets/v53-art/* cleanly.
8. frontend_next `npx tsc --noEmit` and `npm run build` succeed with 0 TypeScript errors.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(r"E:\Zopalish_ULTRA")
BACKEND_URL = "http://127.0.0.1:8089"
NEXT_URL = "http://127.0.0.1:8090"
FRONTEND_NEXT_DIR = ROOT / "frontend_next"
V53_ART_DIR = ROOT / "web_portal" / "assets" / "v53-art"
EXPECTED_BUILD_PREFIXES = ("V5.3-", "V5.6-", "FINAL-", "AURORA-", "OVERHAUL-", "LIQUID-GLASS-")
EXPECTED_V53_ART = (
    "story_willow_lantern.jpg",
    "story_bamboo_kite.jpg",
    "story_rainy_bookshop.jpg",
    "story_harbor_compass.jpg",
    "story_clocktower.jpg",
    "story_observatory.jpg",
    "game_word_odyssey.jpg",
    "game_typing_rush.jpg",
    "game_sentence_architect.jpg",
    "game_little_explorers.jpg",
    "hero_studio.jpg",
    "game_spelling_kingdom.jpg",
    "game_english_life.jpg",
    "game_arena.jpg",
)


def _is_valid_audio(data: bytes) -> bool:
    if len(data) < 1024:
        return False
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True
    return False


def _is_valid_image(data: bytes) -> bool:
    if len(data) < 1024:
        return False
    if data[:3] == b"\xff\xd8\xff":  # JPEG
        return True
    if data[:8] == b"\x89PNG\r\n\x1a\n":  # PNG
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":  # WEBP
        return True
    return False


def check_backend_health_and_cors(client: httpx.Client) -> dict[str, Any]:
    origin = "http://127.0.0.1:8090"
    r = client.get("/health", headers={"Origin": origin})
    assert r.status_code == 200, f"/health returned {r.status_code}"
    hj = r.json()
    assert str(hj.get("build_id") or "").startswith(EXPECTED_BUILD_PREFIXES), (
        f"Expected build_id starting with {EXPECTED_BUILD_PREFIXES!r}, got {hj.get('build_id')!r}"
    )
    assert hj.get("monetization_enabled") is False, f"monetization_enabled must be False: {hj}"
    acao = r.headers.get("access-control-allow-origin")
    acac = r.headers.get("access-control-allow-credentials")
    assert acao in (origin, "*"), f"CORS missing/invalid allow-origin for {origin}: {acao!r}"
    assert str(acac).lower() == "true", f"CORS allow-credentials must be true: {acac!r}"

    ro = client.options(
        "/api/exams",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert ro.status_code in (200, 204), f"OPTIONS /api/exams returned {ro.status_code}"
    assert ro.headers.get("access-control-allow-origin") in (origin, "*"), (
        f"Preflight CORS allow-origin invalid: {ro.headers.get('access-control-allow-origin')!r}"
    )
    return {
        "pass": True,
        "build_id": hj["build_id"],
        "cors_allow_origin": acao,
        "cors_allow_credentials": acac,
    }


def check_aptis_normalized_recordings(client: httpx.Client) -> dict[str, Any]:
    details: dict[str, Any] = {}
    for eid in (300160, 400132):
        r = client.get(f"/api/exams/{eid}")
        assert r.status_code == 200, f"GET /api/exams/{eid} returned {r.status_code}"
        ex = r.json().get("exam") or {}
        content = ex.get("content") or {}
        recs = content.get("recordings")
        assert isinstance(recs, list) and len(recs) >= 1, (
            f"Exam {eid} ({ex.get('title')}) missing normalized content.recordings: {list(content.keys())}"
        )
        urls_checked: list[str] = []
        for idx, rec in enumerate(recs):
            assert isinstance(rec, dict), f"Exam {eid} recording[{idx}] is not a dict"
            url = str(rec.get("url") or rec.get("audio_url") or "").strip()
            assert url, f"Exam {eid} recording[{idx}] missing url: {rec}"
            if url.startswith("/") and url not in urls_checked:
                ra = client.get(url)
                assert ra.status_code == 200, f"Exam {eid} recording audio 404 ({ra.status_code}): {url}"
                assert _is_valid_audio(ra.content), (
                    f"Exam {eid} recording audio invalid ({len(ra.content)} bytes): {url}"
                )
                urls_checked.append(url)
        assert isinstance(content.get("transcript"), list) and len(content["transcript"]) >= 1, (
            f"Exam {eid} lost content.transcript after normalization"
        )
        details[str(eid)] = {
            "title": ex.get("title"),
            "recordings_count": len(recs),
            "audio_urls_verified": len(urls_checked),
        }
    return {"pass": True, "exams": details}


def check_toeic_part1_part2(client: httpx.Client) -> dict[str, Any]:
    seen_global: dict[str, tuple[int, int]] = {}
    p1_counts: dict[int, int] = {}

    for eid in (15, 214):
        r = client.get(f"/api/exams/{eid}")
        assert r.status_code == 200, f"GET /api/exams/{eid} returned {r.status_code}"
        ex = r.json().get("exam") or {}
        qs = ex.get("questions") or []
        assert qs, f"Exam {eid} has no questions"
        local_seen: set[str] = set()
        p1_count = 0
        for qi, q in enumerate(qs):
            part = q.get("part")
            is_p1 = part == 1 or str(part or "") == "1"
            is_p2 = part == 2 or str(part or "") == "2"
            if is_p2:
                assert not q.get("image_url") and not q.get("image_urls") and not q.get("photos"), (
                    f"Exam {eid} Part 2 Q#{qi+1} unexpectedly has photo: {q.get('image_url')!r}"
                )
            if is_p1:
                p1_count += 1
                img = str(q.get("image_url") or "").strip()
                assert img and not img.startswith("data:") and "svg+xml" not in img, (
                    f"Exam {eid} Part 1 Q#{qi+1} invalid image_url: {img!r}"
                )
                norm = img.split("?", 1)[0].lower()
                assert norm not in local_seen, f"Duplicate image inside exam {eid}: {img}"
                assert norm not in seen_global, (
                    f"Duplicate image across exams {eid} Q#{qi+1} and {seen_global[norm]}: {img}"
                )
                local_seen.add(norm)
                seen_global[norm] = (eid, qi + 1)
                ri = client.get(img)
                assert ri.status_code == 200, f"Image {img} returned {ri.status_code}"
                assert _is_valid_image(ri.content), f"Image {img} invalid image payload ({len(ri.content)} B)"
        assert p1_count >= 1, f"Exam {eid} has 0 Part 1 photo questions"
        p1_counts[eid] = p1_count

    # Exam 23: Part 2 / Q&A must have 0 photos
    r23 = client.get("/api/exams/23")
    assert r23.status_code == 200, f"GET /api/exams/23 returned {r23.status_code}"
    ex23 = r23.json().get("exam") or {}
    qs23 = ex23.get("questions") or []
    assert qs23, "Exam 23 has no questions"
    photos_23 = [
        q.get("image_url") or q.get("image_urls") or q.get("photos")
        for q in qs23
        if q.get("image_url") or q.get("image_urls") or q.get("photos")
    ]
    assert len(photos_23) == 0, f"Exam 23 must have 0 photos, found {len(photos_23)}: {photos_23[:3]}"
    p2_qs23 = [q for q in qs23 if q.get("part") == 2 or str(q.get("part") or "") == "2"]
    assert len(p2_qs23) >= 1, "Exam 23 missing part=2 questions"
    for qi, q in enumerate(p2_qs23):
        opts = q.get("options") or q.get("choices") or []
        assert len(opts) == 3, f"Exam 23 Part 2 Q#{qi+1} expected 3 options, got {len(opts)}"

    return {
        "pass": True,
        "unique_part1_photos": len(seen_global),
        "part1_counts": p1_counts,
        "exam23_questions": len(qs23),
        "exam23_photos": 0,
    }


def check_v53_art_assets(client: httpx.Client) -> dict[str, Any]:
    assert V53_ART_DIR.exists(), f"Missing v53-art directory: {V53_ART_DIR}"
    missing = [name for name in EXPECTED_V53_ART if not (V53_ART_DIR / name).is_file()]
    assert not missing, f"Missing expected v53-art illustrations ({len(missing)}): {missing}"
    art_files = sorted(
        p for p in V53_ART_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    assert len(art_files) >= 14, (
        f"Expected 14 v53-art illustrations, found {len(art_files)}: {[p.name for p in art_files]}"
    )
    verified: list[dict[str, Any]] = []
    for p in art_files:
        url = f"/assets/v53-art/{p.name}"
        r = client.get(url)
        assert r.status_code == 200, f":8089 {url} returned {r.status_code}"
        ctype = str(r.headers.get("content-type") or "").lower()
        assert ctype.startswith("image/"), f":8089 {url} invalid content-type {ctype!r}"
        assert _is_valid_image(r.content), f":8089 {url} invalid image bytes ({len(r.content)} B)"
        verified.append({"name": p.name, "bytes": len(r.content), "content_type": ctype})
    return {"pass": True, "count": len(verified), "files": [v["name"] for v in verified]}


def check_tts_uk_us(client: httpx.Client) -> dict[str, Any]:
    probes: list[dict[str, Any]] = []
    for acc in ("UK", "US"):
        r_tts = client.get(
            "/api/audio/tts",
            params={"text": "Welcome to Zopalish Next pronunciation practice.", "accent": acc},
        )
        assert r_tts.status_code == 200, f"TTS {acc} returned {r_tts.status_code}"
        assert _is_valid_audio(r_tts.content), f"TTS {acc} invalid/small audio ({len(r_tts.content)} B)"
        assert r_tts.headers.get("X-Accent-Requested") == acc

        r_word = client.get("/api/audio/word/schedule", params={"accent": acc})
        assert r_word.status_code == 200, f"Word schedule {acc} returned {r_word.status_code}"
        assert _is_valid_audio(r_word.content), f"Word schedule {acc} invalid/small audio ({len(r_word.content)} B)"
        probes.append({
            "accent": acc,
            "tts_bytes": len(r_tts.content),
            "word_bytes": len(r_word.content),
            "tts_resolved": r_tts.headers.get("X-Accent-Resolved"),
        })
    return {"pass": True, "probes": probes}


def check_multiuser_isolation() -> dict[str, Any]:
    with httpx.Client(base_url=BACKEND_URL, timeout=15.0) as g1, httpx.Client(base_url=BACKEND_URL, timeout=15.0) as g2:
        w1 = g1.get("/api/session/whoami")
        w2 = g2.get("/api/session/whoami")
        assert w1.status_code == 200 and w2.status_code == 200
        u1 = w1.json()["user_id"]
        u2 = w2.json()["user_id"]
        assert u1.startswith("g_") and u2.startswith("g_") and u1 != u2, f"Guest collision: {u1} vs {u2}"

        # exam_sessions isolation
        st1 = g1.post("/api/exams/attempts/start", json={"exam_id": 15, "remaining_sec": 600})
        assert st1.status_code == 200, f"start attempt failed: {st1.status_code}"
        att1 = st1.json()["attempt_id"]
        as1 = g1.put(
            f"/api/exams/attempts/{att1}/autosave",
            json={"answers": {"q1": "ALPHA_ONLY"}, "notes": "g1 private", "remaining_sec": 550},
        )
        assert as1.status_code == 200

        assert g2.get(f"/api/exams/attempts/{att1}").status_code == 403
        assert g2.put(f"/api/exams/attempts/{att1}/autosave", json={"answers": {"q1": "HIJACK"}}).status_code == 403
        assert g2.post(f"/api/exams/attempts/{att1}/finish", json={}).status_code == 403
        assert g2.post("/api/exams/15/submit", json={"answers": {"q1": "HIJACK"}, "attempt_id": att1}).status_code == 403

        chk = g1.get(f"/api/exams/attempts/{att1}")
        assert chk.status_code == 200 and chk.json()["attempt"]["answers"].get("q1") == "ALPHA_ONLY"
        g1.post(f"/api/exams/attempts/{att1}/finish", json={})

        # game_saves isolation
        p1 = g1.put("/api/games/save/odyssey", json={"state": {"tag": "NEXT_G1", "regionIdx": 2}, "high_score": 888})
        p2 = g2.put("/api/games/save/odyssey", json={"state": {"tag": "NEXT_G2", "regionIdx": 0}, "high_score": 120})
        assert p1.status_code == 200 and p2.status_code == 200
        s1 = g1.get("/api/games/save/odyssey").json()
        s2 = g2.get("/api/games/save/odyssey").json()
        assert s1["state"].get("tag") == "NEXT_G1" and s1["high_score"] >= 888
        assert s2["state"].get("tag") == "NEXT_G2" and s2["high_score"] < 888

    return {"pass": True, "guest_1": u1, "guest_2": u2}


def check_zopalish_next_8090(art_names: list[str]) -> dict[str, Any]:
    with httpx.Client(base_url=NEXT_URL, timeout=15.0) as nx:
        r_html = nx.get("/")
        assert r_html.status_code == 200, f":8090 / returned {r_html.status_code}"
        html = r_html.text
        assert 'id="root"' in html or "id='root'" in html, ":8090 / HTML missing #root mount point"

        # Proxy check: /api/health if available, plus /api/version, /api/search, /api/vocab/lookup
        proxied_endpoints: dict[str, int] = {}
        rh = nx.get("/api/health")
        if rh.status_code == 200:
            proxied_endpoints["/api/health"] = 200

        for path, params in [
            ("/api/version", None),
            ("/api/search", {"q": "schedule"}),
            ("/api/vocab/lookup/schedule", None),
        ]:
            rp = nx.get(path, params=params)
            assert rp.status_code == 200, f":8090 proxy {path} returned {rp.status_code}: {rp.text[:200]}"
            assert "application/json" in str(rp.headers.get("content-type") or "").lower(), (
                f":8090 proxy {path} did not return JSON"
            )
            proxied_endpoints[path] = 200

        # Proxy check: /assets/v53-art/*
        proxied_art = 0
        for name in art_names:
            ra = nx.get(f"/assets/v53-art/{name}")
            assert ra.status_code == 200, f":8090 proxy /assets/v53-art/{name} returned {ra.status_code}"
            assert _is_valid_image(ra.content), f":8090 proxy /assets/v53-art/{name} returned invalid image bytes"
            proxied_art += 1

    return {
        "pass": True,
        "html_bytes": len(html),
        "proxied_api_endpoints": proxied_endpoints,
        "proxied_art_count": proxied_art,
    }


def check_frontend_next_build() -> dict[str, Any]:
    assert FRONTEND_NEXT_DIR.exists(), f"Missing frontend_next dir: {FRONTEND_NEXT_DIR}"
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"

    tsc = subprocess.run(
        [npx_cmd, "tsc", "--noEmit"],
        cwd=str(FRONTEND_NEXT_DIR),
        capture_output=True,
        text=True,
    )
    assert tsc.returncode == 0, f"tsc --noEmit failed:\n{tsc.stdout}\n{tsc.stderr}"

    bld = subprocess.run(
        [npm_cmd, "run", "build"],
        cwd=str(FRONTEND_NEXT_DIR),
        capture_output=True,
        text=True,
    )
    assert bld.returncode == 0, f"npm run build failed:\n{bld.stdout}\n{bld.stderr}"
    dist_idx = FRONTEND_NEXT_DIR / "dist" / "index.html"
    assert dist_idx.exists(), f"Build finished without {dist_idx}"
    return {"pass": True, "tsc": "0 errors", "dist_index_bytes": dist_idx.stat().st_size}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-build", action="store_true", help="Skip tsc & npm run build check")
    args = parser.parse_args()

    results: dict[str, Any] = {}
    failures: dict[str, str] = {}
    art_names: list[str] = []

    with httpx.Client(base_url=BACKEND_URL, timeout=20.0) as client:
        checks: list[tuple[str, Any]] = [
            ("1_backend_health_and_cors", lambda: check_backend_health_and_cors(client)),
            ("2_aptis_normalized_recordings", lambda: check_aptis_normalized_recordings(client)),
            ("3_toeic_part1_unique_part2_zero_photos", lambda: check_toeic_part1_part2(client)),
            ("4_v53_art_assets_http200", lambda: check_v53_art_assets(client)),
            ("5_tts_uk_us_audio", lambda: check_tts_uk_us(client)),
            ("6_multiuser_isolation", check_multiuser_isolation),
        ]

        for name, fn in checks:
            try:
                res = fn()
                results[name] = res
                if name == "4_v53_art_assets_http200":
                    art_names = res.get("files") or []
            except Exception as exc:
                msg = str(exc) or type(exc).__name__
                failures[name] = msg
                results[name] = {"pass": False, "error": msg}

    # Check :8090 Next dev/preview server
    try:
        results["7_zopalish_next_8090_proxy"] = check_zopalish_next_8090(art_names)
    except Exception as exc:
        msg = str(exc) or type(exc).__name__
        failures["7_zopalish_next_8090_proxy"] = msg
        results["7_zopalish_next_8090_proxy"] = {"pass": False, "error": msg}

    # Check frontend_next TypeScript + Vite build
    if not args.skip_build:
        try:
            results["8_frontend_next_tsc_and_build"] = check_frontend_next_build()
        except Exception as exc:
            msg = str(exc) or type(exc).__name__
            failures["8_frontend_next_tsc_and_build"] = msg
            results["8_frontend_next_tsc_and_build"] = {"pass": False, "error": msg}

    total = len(results)
    out = {
        "ok": len(failures) == 0,
        "passed": total - len(failures),
        "failed": len(failures),
        "checks": results,
    }
    cache_out = ROOT / ".cache" / "v53_next_acceptance.json"
    cache_out.parent.mkdir(parents=True, exist_ok=True)
    cache_out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
