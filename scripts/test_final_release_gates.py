"""
Zopalish V5.7 — Final Release, Security (RBAC), Multiplayer Arena, Dictionary,
Preschool, Audio/Writing & Performance Acceptance Suite.

Usage:
  Live server verification (after Coordinator wires Phase 3 routers on :8089):
    python scripts/test_final_release_gates.py --base-url http://127.0.0.1:8089

  Isolated FastAPI TestClient smoke verification (for Phase 1+2 router modules):
    python scripts/test_final_release_gates.py --mode testclient
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import platform
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = "http://127.0.0.1:8089"


def percentile(vals: list[float], pct: float) -> float:
    s = sorted(vals)
    if not s:
        return 0.0
    k = (len(s) - 1) * pct / 100.0
    f = int(k)
    c = min(len(s) - 1, f + 1)
    return s[f] + (s[c] - s[f]) * (k - f)


class LiveSessionClient:
    def __init__(self, base_url: str) -> None:
        self.base = base_url.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.bearer_token: str | None = None

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 15.0,
    ) -> tuple[int, Any, float]:
        url = self.base + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req_headers = dict(headers or {})
        if body is not None and "Content-Type" not in req_headers:
            req_headers["Content-Type"] = "application/json"
        if self.bearer_token and "Authorization" not in req_headers:
            req_headers["Authorization"] = f"Bearer {self.bearer_token}"

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        t0 = time.perf_counter()
        try:
            with self.opener.open(req, timeout=timeout) as resp:
                raw_bytes = resp.read()
                dt_ms = (time.perf_counter() - t0) * 1000.0
                ctype = (resp.headers.get("Content-Type") or "").lower()
                if "audio/" in ctype or "application/octet-stream" in ctype:
                    return resp.status, raw_bytes, dt_ms
                raw_text = raw_bytes.decode("utf-8", errors="replace")
                try:
                    return resp.status, json.loads(raw_text), dt_ms
                except Exception:
                    return resp.status, raw_text, dt_ms
        except urllib.error.HTTPError as exc:
            raw_bytes = exc.read()
            dt_ms = (time.perf_counter() - t0) * 1000.0
            raw_text = raw_bytes.decode("utf-8", errors="replace")
            try:
                return exc.code, json.loads(raw_text), dt_ms
            except Exception:
                return exc.code, raw_text, dt_ms


def verify_preschool_static_and_live(client: LiveSessionClient | None) -> tuple[str, str]:
    page_path = ROOT / "frontend_next" / "src" / "pages" / "PreschoolWorldPage.tsx"
    src = page_path.read_text(encoding="utf-8")
    assert "SVG_CYCLE[" not in src, "Random SVG_CYCLE[...] fallback still present in PreschoolWorldPage.tsx"

    upper_letters = set(re.findall(r"upper:\s*'([A-Z])'", src))
    lower_letters = set(re.findall(r"lower:\s*'([a-z])'", src))
    assert len(upper_letters) == 26, f"Expected 26 uppercase letters in PreschoolWorldPage.tsx, got {len(upper_letters)}"
    assert len(lower_letters) == 26, f"Expected 26 lowercase letters in PreschoolWorldPage.tsx, got {len(lower_letters)}"

    preschool_dir = ROOT / "web_portal" / "assets" / "v5-preschool"
    svg_files = sorted(p.name for p in preschool_dir.glob("*.svg"))
    assert "elephant.svg" in svg_files, "elephant.svg missing from web_portal/assets/v5-preschool/"
    assert len(svg_files) >= 28, f"Expected >= 28 v5-preschool SVGs, found {len(svg_files)}"

    if client is not None:
        checked = 0
        for name in svg_files[:35]:
            st, body, _ = client.request("GET", f"/assets/v5-preschool/{name}")
            assert st == 200 and isinstance(body, str) and "<svg" in body.lower(), (
                f"Preschool SVG {name} failed HTTP 200/<svg> check: status={st}"
            )
            checked += 1
        return "PASS", f"0 SVG_CYCLE fallback, 52/52 letters, {checked}/{len(svg_files)} SVGs HTTP 200 (incl. elephant.svg)"

    return "PASS", f"Static check: 0 SVG_CYCLE fallback, 52/52 letters, {len(svg_files)} SVGs on disk (incl. elephant.svg)"


def run_live_suite(args: argparse.Namespace) -> int:
    base_url = args.base_url.rstrip("/")
    results: list[tuple[str, str, str]] = []

    guest_a = LiveSessionClient(base_url)
    guest_b = LiveSessionClient(base_url)
    guest_c = LiveSessionClient(base_url)
    student_client = LiveSessionClient(base_url)
    admin_client = LiveSessionClient(base_url)

    # Seed guest cookie on guest_a
    st_h, _, _ = guest_a.request("GET", "/health")
    assert st_h == 200, f"GET /health failed: {st_h}"
    guest_a.request("GET", "/api/dashboard")
    guest_b.request("GET", "/api/dashboard")
    guest_c.request("GET", "/api/dashboard")

    # 1. RBAC & Security (R-002..R-007)
    protected_routes = [
        ("GET", "/api/admin/overview", None),
        ("GET", "/api/admin/ai-config", None),
        ("POST", "/api/admin/ai-config", {"ai_provider": "offline"}),
        ("GET", "/api/admin/storage-diagnostics", None),
        ("GET", "/api/system/storage-status", None),
        ("POST", "/api/system/self-heal", {}),
        ("GET", "/api/ai/ollama-models", None),
    ]

    unauth_client = LiveSessionClient(base_url)
    for method, ep, body in protected_routes:
        st_u, _, _ = unauth_client.request(method, ep, body)
        assert st_u in (401, 403), f"Unauth {method} {ep} leaked status {st_u} (expected 401/403)"
        st_g, _, _ = guest_a.request(method, ep, body)
        assert st_g in (401, 403), f"Guest {method} {ep} leaked status {st_g} (expected 401/403)"

    # Register fresh ordinary student
    uname = f"gate_stu_{uuid.uuid4().hex[:8]}"
    st_reg, reg_res, _ = student_client.request(
        "POST",
        "/api/auth/register",
        {
            "username": uname,
            "email": f"{uname}@test.zopalish.local",
            "password": f"GatePass!{uuid.uuid4().hex[:6]}",
            "display_name": "Gate Student",
            "role": "student",
        },
    )
    assert st_reg == 200 and isinstance(reg_res, dict) and reg_res.get("token"), (
        f"Student register failed: {st_reg} {reg_res}"
    )
    student_client.bearer_token = reg_res["token"]
    assert reg_res.get("user", {}).get("role") == "student", f"Unexpected role: {reg_res}"

    for method, ep, body in protected_routes:
        st_s, _, _ = student_client.request(method, ep, body)
        assert st_s == 403, f"Student {method} {ep} returned {st_s} (expected 403)"

    # Learner settings isolation: technical keys -> 403, personal keys -> 200
    st_tech1, _, _ = student_client.request("POST", "/api/settings", {"ai_provider": "groq"})
    assert st_tech1 == 403, f"Learner POST /api/settings ai_provider returned {st_tech1} (expected 403)"
    st_tech2, _, _ = student_client.request("POST", "/api/settings", {"ollama_url": "http://127.0.0.1:11434"})
    assert st_tech2 == 403, f"Learner POST /api/settings ollama_url returned {st_tech2} (expected 403)"
    st_pers, pers_res, _ = student_client.request(
        "POST",
        "/api/settings",
        {"theme": "dark", "accent": "UK", "font_scale": "normal", "reduced_motion": False},
    )
    assert st_pers == 200 and isinstance(pers_res, dict) and pers_res.get("ok"), (
        f"Learner personal POST /api/settings failed: {st_pers} {pers_res}"
    )
    results.append(("rbac_unauth_guest_student", "PASS", "7 protected endpoints 401/403 for unauth/guest & 403 for student; settings allowlist enforced"))

    # Admin verification (uses env/CLI credentials if supplied)
    admin_token = (args.admin_token or os.environ.get("ZOPALISH_ADMIN_TOKEN", "")).strip()
    admin_user = (args.admin_user or os.environ.get("ADMIN_EMAIL", "") or "admin").strip()
    admin_pass = (args.admin_password or os.environ.get("ADMIN_PASSWORD", "")).strip()
    if not admin_token and admin_pass:
        st_adm_login, adm_login_res, _ = admin_client.request(
            "POST",
            "/api/auth/login",
            {"username": admin_user, "password": admin_pass},
        )
        if st_adm_login == 200 and isinstance(adm_login_res, dict):
            admin_token = str(adm_login_res.get("token") or "")

    if admin_token:
        admin_client.bearer_token = admin_token
        for ep in ("/api/admin/overview", "/api/admin/ai-config", "/api/admin/storage-diagnostics", "/api/admin/audit-log"):
            st_a, body_a, _ = admin_client.request("GET", ep)
            assert st_a == 200, f"Admin GET {ep} returned {st_a}: {body_a}"

        # SSRF metadata IP block
        st_ssrf, ssrf_res, _ = admin_client.request(
            "POST",
            "/api/admin/ai-config",
            {"ai_provider": "openai", "openai_base_url": "http://169.254.169.254/latest/meta-data/"},
        )
        assert st_ssrf in (400, 422), f"SSRF metadata URL not blocked: {st_ssrf} {ssrf_res}"

        # Content workflow draft -> publish + audit log
        wf_id = f"gate-item-{uuid.uuid4().hex[:6]}"
        for act in ("draft", "publish"):
            st_wf, wf_res, _ = admin_client.request(
                "POST",
                "/api/admin/content/workflow",
                {"target_type": "vocab", "target_id": wf_id, "action": act, "reason": "release gate check"},
            )
            assert st_wf == 200 and isinstance(wf_res, dict) and wf_res.get("ok"), (
                f"Admin workflow {act} failed: {st_wf} {wf_res}"
            )
        st_aud, aud_res, _ = admin_client.request("GET", "/api/admin/audit-log?limit=20")
        assert st_aud == 200 and any(
            e.get("target_id") == wf_id and e.get("action") == "publish"
            for e in (aud_res.get("entries") or [])
        ), f"Audit log missing workflow publish for {wf_id}: {aud_res}"
        results.append(("rbac_admin_ssrf_workflow", "PASS", "Admin 200 across console routes, 169.254.169.254 SSRF blocked, workflow draft->publish audited"))
    else:
        if args.require_admin:
            raise AssertionError("Admin token/password required (--admin-password / ADMIN_PASSWORD or --admin-token)")
        results.append(("rbac_admin_ssrf_workflow", "SKIP", "Provide ADMIN_PASSWORD/ADMIN_EMAIL or --admin-token to verify live admin login"))

    # 2. 2-Player Arena (R-030)
    st_cr, cr_res, _ = guest_a.request("POST", "/api/arena/rooms", {"display_name": "PlayerA", "level": "ALL", "question_count": 6})
    assert st_cr == 200 and isinstance(cr_res, dict) and cr_res.get("ok"), f"Create room failed: {st_cr} {cr_res}"
    code = cr_res["code"]
    room_a = cr_res["room"]
    assert room_a.get("status") == "waiting" and room_a.get("total_questions") == 6
    assert "answer" not in json.dumps(room_a.get("current_question") or {})
    assert "answer_index" not in json.dumps(room_a.get("current_question") or {})

    st_ls, ls_res, _ = guest_b.request("GET", "/api/arena/rooms")
    assert st_ls == 200 and any(r.get("code") == code for r in ls_res.get("rooms", [])), f"Room {code} missing from waiting list"

    st_jn, jn_res, _ = guest_b.request("POST", f"/api/arena/rooms/{code}/join", {"display_name": "PlayerB"})
    assert st_jn == 200 and jn_res["room"]["player_count"] == 2, f"Player B join failed: {st_jn} {jn_res}"

    st_c_full, _, _ = guest_c.request("POST", f"/api/arena/rooms/{code}/join", {"display_name": "PlayerC"})
    assert st_c_full == 409, f"Expected 409 when 3rd player joins full room, got {st_c_full}"

    st_nonhost, _, _ = guest_b.request("POST", f"/api/arena/rooms/{code}/start", {"allow_solo": False})
    assert st_nonhost == 403, f"Expected 403 for non-host start, got {st_nonhost}"

    st_start, start_res, _ = guest_a.request("POST", f"/api/arena/rooms/{code}/start", {"allow_solo": False})
    assert st_start == 200 and start_res["room"]["status"] == "active", f"Host start failed: {st_start} {start_res}"
    q0 = start_res["room"].get("current_question") or {}
    assert "answer_index" not in q0 and "answer" not in q0, f"Answer leaked in started question: {q0}"

    st_ans_a, ans_a_res, _ = guest_a.request("POST", f"/api/arena/rooms/{code}/answer", {"question_index": 0, "answer_index": 0})
    assert st_ans_a == 200 and ans_a_res.get("ok"), f"Player A answer failed: {st_ans_a} {ans_a_res}"
    st_dup_a, _, _ = guest_a.request("POST", f"/api/arena/rooms/{code}/answer", {"question_index": 0, "answer_index": 1})
    assert st_dup_a == 409, f"Duplicate answer lock failed: expected 409, got {st_dup_a}"

    st_ans_b, ans_b_res, _ = guest_b.request("POST", f"/api/arena/rooms/{code}/answer", {"question_index": 0, "answer_index": 0})
    assert st_ans_b == 200 and ans_b_res.get("round_completed") is True, f"Round 0 did not advance on B answer: {ans_b_res}"
    assert ans_b_res.get("reveal", {}).get("answer_index") is not None, f"Server reveal missing answer_index: {ans_b_res.get('reveal')}"

    st_rejoin, rejoin_res, _ = guest_b.request("GET", f"/api/arena/rooms/{code}")
    assert st_rejoin == 200 and rejoin_res["room"]["current_index"] == 1 and rejoin_res["room"]["player_count"] == 2, (
        f"Rejoin state mismatch: {rejoin_res}"
    )
    results.append(("arena_2player_authoritative", "PASS", f"Room {code}: create/list/join/409-cap/403-nonhost/start/lock/reveal/rejoin verified"))

    # 3. Dictionary 'a' & IPA Minimal Pairs (R-042..R-046)
    st_ds, ds_res, _ = guest_a.request("GET", "/api/dictionary/search?q=a")
    assert st_ds == 200 and ds_res.get("grouped") is True, f"/api/dictionary/search?q=a failed: {st_ds} {ds_res}"
    a_items = [it for it in ds_res.get("items", []) if (it.get("word_lower") or it.get("word", "").lower()) == "a"]
    assert len(a_items) == 1, f"Expected 1 grouped headword card for 'a', got {len(a_items)}: {a_items}"

    st_dw, dw_res, _ = guest_a.request("GET", "/api/dictionary/word/a")
    assert st_dw == 200 and isinstance(dw_res, dict), f"/api/dictionary/word/a failed: {st_dw} {dw_res}"
    senses_pos = [str(s.get("pos") or "").lower() for s in dw_res.get("senses", [])]
    assert "determiner" in senses_pos and "noun" in senses_pos, f"'a' missing determiner/noun senses: {senses_pos}"
    assert not any(p in senses_pos for p in ("verb", "adjective", "preposition")), (
        f"Bogus duplicate POS clones leaked into 'a': {senses_pos}"
    )
    assert dw_res.get("review_badge") == "Đã duyệt thủ công", f"Unexpected badge on curated 'a': {dw_res.get('review_badge')}"

    st_unrev, unrev_res, _ = guest_a.request("GET", "/api/dictionary/search?tier=unreviewed&limit=5")
    assert st_unrev == 200 and unrev_res.get("items"), "No unreviewed items returned"
    for it in unrev_res["items"]:
        badge = str(it.get("review_badge") or "")
        assert badge not in ("Curated", "Đã duyệt thủ công"), f"False curated badge on unreviewed word: {it}"

    st_ipa, ipa_res, _ = guest_a.request("GET", "/api/ipa/phonemes")
    assert st_ipa == 200 and ipa_res.get("count") == 44, f"Expected 44 IPA phonemes, got {st_ipa} {ipa_res.get('count')}"
    all_pairs: list[Any] = []
    for ph in ipa_res["phonemes"]:
        mps = ph.get("minimal_pairs") or []
        assert len(mps) > 0, f"Empty minimal_pairs for phoneme {ph.get('symbol')}"
        all_pairs.extend(mps)
    assert any(
        isinstance(pair, list) and len(pair) >= 2 and {str(pair[0]).lower(), str(pair[1]).lower()} == {"sheep", "ship"}
        for pair in all_pairs
    ), "Expected minimal pair ['sheep', 'ship'] missing from /api/ipa/phonemes"
    results.append(("dictionary_and_ipa_minimal_pairs", "PASS", "'a' grouped determiner+noun (0 clones), honest review badges, 44/44 IPA minimal pairs incl. sheep/ship"))

    # 4. Preschool Alphabet & Elephant (R-033, R-034)
    st_pre, pre_msg = verify_preschool_static_and_live(guest_a)
    results.append(("preschool_alphabet_and_elephant", st_pre, pre_msg))

    # 5. Audio, Music Timing, Writing Journal & Benchmarks (R-048, R-055..R-060, R-077)
    for acc in ("UK", "US"):
        st_au, au_bytes, _ = guest_a.request("GET", f"/api/audio/word/elephant?accent={acc}")
        assert st_au == 200 and isinstance(au_bytes, (bytes, bytearray)) and len(au_bytes) >= 2000, (
            f"Audio elephant ({acc}) invalid: status={st_au}, len={len(au_bytes) if isinstance(au_bytes, (bytes, bytearray)) else type(au_bytes)}"
        )

    st_mt, mt_res, _ = guest_a.request("GET", "/api/immersion/music/1/timing")
    assert st_mt == 200 and mt_res.get("ok") and all(
        ln["end_ms"] > ln["start_ms"] >= 0 for ln in mt_res.get("lines", [])
    ), f"Music timing invalid: {st_mt}"
    st_tr, tr_res, _ = guest_a.request("GET", "/api/music/tracks")
    assert st_tr == 200 and len(tr_res.get("tracks", [])) == 82, f"Expected 82 music tracks, got {len(tr_res.get('tracks', []))}"

    st_bg, bg_res, _ = guest_a.request(
        "POST",
        "/api/writing/batch-grade",
        {
            "mode": "transformations",
            "lesson_id": "final-gate-check",
            "items": [
                {
                    "item_id": "fg-eq-1",
                    "prompt": "Check UK/US spelling",
                    "expected": "I am analyzing the color chart.",
                    "equivalents": ["I'm analysing the colour chart."],
                    "user_answer": "I'm analysing the colour chart",
                },
                {
                    "item_id": "fg-err-2",
                    "prompt": "Check error journal",
                    "expected": "She has lived here for five years.",
                    "equivalents": [],
                    "user_answer": "She lived here since five years.",
                },
            ],
        },
    )
    assert st_bg == 200 and bg_res.get("correct") == 1 and bg_res.get("wrong_ids") == ["fg-err-2"], f"Writing batch-grade failed: {bg_res}"
    _, jr_a, _ = guest_a.request("GET", "/api/writing/error-journal")
    err_entry = next((e for e in jr_a.get("entries", []) if e.get("item_id") == "fg-err-2"), None)
    assert err_entry is not None, "Error journal entry not persisted"
    st_403, _, _ = guest_b.request("DELETE", f"/api/writing/error-journal/{err_entry['id']}")
    assert st_403 == 403, f"Cross-user journal delete returned {st_403} (expected 403)"
    st_200, _, _ = guest_a.request("DELETE", f"/api/writing/error-journal/{err_entry['id']}")
    assert st_200 == 200, f"Owner journal delete failed: {st_200}"
    results.append(("audio_music_writing", "PASS", "UK/US audio >=2KB, 82 tracks + monotonic timing, writing batch-grade + 403 journal isolation"))

    # Benchmarks (cold + 15 warm)
    bench_endpoints = [
        ("GET /health", "/health"),
        ("GET /api/dashboard", "/api/dashboard"),
        ("GET /api/dictionary/search?q=a", "/api/dictionary/search?q=a"),
        ("GET /api/exams?limit=40", "/api/exams?limit=40"),
        ("GET /api/music/tracks", "/api/music/tracks"),
        ("GET /api/audio/word/schedule?accent=UK", "/api/audio/word/schedule?accent=UK"),
    ]
    bench_rows: list[dict[str, Any]] = []
    for label, ep in bench_endpoints:
        cold_c = LiveSessionClient(base_url)
        st_c, _, cold_ms = cold_c.request("GET", ep)
        assert st_c == 200, f"Benchmark cold {ep} returned {st_c}"
        warm_times: list[float] = []
        for _ in range(15):
            st_w, _, dt_ms = guest_a.request("GET", ep)
            assert st_w == 200, f"Benchmark warm {ep} returned {st_w}"
            warm_times.append(dt_ms)
        bench_rows.append({
            "endpoint": label,
            "cold_ms": round(cold_ms, 2),
            "warm_p50_ms": round(statistics.median(warm_times), 2),
            "warm_p95_ms": round(percentile(warm_times, 95), 2),
            "warm_max_ms": round(max(warm_times), 2),
        })

    if not args.no_write_perf:
        perf_lines = [
            "# Zopalish V5.7 — Measured Performance Report",
            "",
            f"- **Date:** `{time.strftime('%Y-%m-%d')}` · **Host:** `{platform.system()} ({platform.machine()} / Python {platform.python_version()})` · **Target:** `{base_url}`",
            "- **Method:** 1 cold first-session request + 15 sequential warm requests per endpoint (`urllib` loopback, zero fabricated numbers).",
            "",
            "| Endpoint | Cold (ms) | Warm p50 (ms) | Warm p95 (ms) | Warm Max (ms) |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in bench_rows:
            perf_lines.append(
                f"| `{row['endpoint']}` | {row['cold_ms']} | {row['warm_p50_ms']} | {row['warm_p95_ms']} | {row['warm_max_ms']} |"
            )
        (ROOT / "docs" / "PERFORMANCE_REPORT.md").write_text("\n".join(perf_lines) + "\n", encoding="utf-8")
    results.append(("performance_benchmarks", "PASS", f"Measured {len(bench_rows)} endpoints (cold + 15 warm p50/p95)"))

    print("=== ZOPALISH FINAL RELEASE GATES (LIVE) ===")
    for name, status, detail in results:
        print(f"  [{status}] {name}: {detail}")
    print("\n=== MEASURED BENCHMARKS ===")
    for b in bench_rows:
        print(f"  {b['endpoint']}: cold={b['cold_ms']}ms p50={b['warm_p50_ms']}ms p95={b['warm_p95_ms']}ms max={b['warm_max_ms']}ms")
    return 0


def run_testclient_smoke() -> int:
    """Isolated TestClient smoke check for Phase 1+2 router modules without modifying backend/server.py."""
    import tempfile

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        tmp_db = Path(tmp_dir) / "testclient_users.sqlite"
        os.environ["OMNI_USER_DB_PATH"] = str(tmp_db)
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))

        import asyncio
        import jwt as pyjwt
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from backend.cloud_user_db import cloud_db
        from backend.admin_console_routes import (
            _resolve_jwt_secret,
            router as admin_router,
            sanitize_learner_settings_payload,
        )
        from backend.arena_multiplayer_routes import _ARENA_ROOMS, _cancel_timer, router as arena_router
        from backend.dictionary_sense_routes import router as dict_router

        secret = _resolve_jwt_secret()
        if not secret:
            secret = "zopalish-testclient-ephemeral-secret-key-32bytes"
            os.environ["JWT_SECRET"] = secret

        async def _seed_users() -> tuple[str, str]:
            await cloud_db.init()
            await cloud_db.execute(
                """
                INSERT OR REPLACE INTO users(id, username, email, password_hash, display_name, role, plan, cefr_level, target_exam, streak_days, xp, level)
                VALUES ('u_tc_admin', 'tcadmin', 'tcadmin@zopalish.local', 'x', 'TC Admin', 'admin', 'promax', 'C2', 'IELTS', 1, 100, 5)
                """,
                (),
            )
            await cloud_db.execute(
                """
                INSERT OR REPLACE INTO users(id, username, email, password_hash, display_name, role, plan, cefr_level, target_exam, streak_days, xp, level)
                VALUES ('u_tc_student', 'tcstudent', 'tcstudent@zopalish.local', 'x', 'TC Student', 'student', 'free', 'A2', 'TOEIC', 1, 20, 1)
                """,
                (),
            )
            adm_tok = pyjwt.encode({"sub": "u_tc_admin", "username": "tcadmin", "role": "admin"}, secret, algorithm="HS256")
            stu_tok = pyjwt.encode({"sub": "u_tc_student", "username": "tcstudent", "role": "student"}, secret, algorithm="HS256")
            return adm_tok, stu_tok

        adm_tok, stu_tok = asyncio.run(_seed_users())

        app = FastAPI()
        app.include_router(admin_router)
        app.include_router(arena_router)
        app.include_router(dict_router)

        tc = TestClient(app)

        # RBAC checks
        for method, ep, body in [
            ("GET", "/api/admin/ai-config", None),
            ("POST", "/api/admin/ai-config", {"ai_provider": "offline"}),
            ("GET", "/api/admin/storage-diagnostics", None),
            ("GET", "/api/admin/audit-log", None),
        ]:
            r_unauth = tc.request(method, ep, json=body)
            assert r_unauth.status_code == 401, f"Unauth {ep} -> {r_unauth.status_code}"
            r_stu = tc.request(method, ep, json=body, headers={"Authorization": f"Bearer {stu_tok}"})
            assert r_stu.status_code == 403, f"Student {ep} -> {r_stu.status_code}"
            r_adm = tc.request(method, ep, json=body, headers={"Authorization": f"Bearer {adm_tok}"})
            assert r_adm.status_code == 200, f"Admin {ep} -> {r_adm.status_code} {r_adm.text}"

        # SSRF block
        r_ssrf = tc.post(
            "/api/admin/ai-config",
            json={"ai_provider": "openai", "openai_base_url": "http://169.254.169.254/latest/meta-data/"},
            headers={"Authorization": f"Bearer {adm_tok}"},
        )
        assert r_ssrf.status_code == 400, f"SSRF not blocked: {r_ssrf.status_code}"

        # Settings sanitization check
        san = sanitize_learner_settings_payload({"theme": "dark", "accent": "UK"}, is_admin=False)
        assert san == {"theme": "dark", "accent": "UK"}
        try:
            sanitize_learner_settings_payload({"ai_provider": "groq"}, is_admin=False)
            raise AssertionError("Expected HTTPException(403) for learner ai_provider")
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 403

        # Dictionary 'a' check
        r_da = tc.get("/api/dictionary/word/a")
        assert r_da.status_code == 200
        senses_pos = [s["pos"] for s in r_da.json()["senses"]]
        assert "determiner" in senses_pos and "noun" in senses_pos
        assert not any(p in senses_pos for p in ("verb", "adjective", "preposition"))

        # Arena 2-player check via two TestClients
        tc_a = TestClient(app)
        tc_b = TestClient(app)
        try:
            r_cr = tc_a.post("/api/arena/rooms", json={"display_name": "A", "level": "ALL", "question_count": 6})
            assert r_cr.status_code == 200
            code = r_cr.json()["code"]
            assert tc_b.post(f"/api/arena/rooms/{code}/join", json={"display_name": "B"}).status_code == 200
            assert tc_a.post(f"/api/arena/rooms/{code}/start", json={"allow_solo": False}).status_code == 200
            assert tc_a.post(f"/api/arena/rooms/{code}/answer", json={"question_index": 0, "answer_index": 0}).status_code == 200
            r_ans_b = tc_b.post(f"/api/arena/rooms/{code}/answer", json={"question_index": 0, "answer_index": 0})
            assert r_ans_b.status_code == 200 and r_ans_b.json()["round_completed"] is True
        finally:
            for room in list(_ARENA_ROOMS.values()):
                _cancel_timer(room)
            _ARENA_ROOMS.clear()
            tc.close()
            tc_a.close()
            tc_b.close()
            asyncio.run(cloud_db.close())

        # Preschool static check
        st_pre, pre_msg = verify_preschool_static_and_live(None)
        print("=== ZOPALISH FINAL RELEASE GATES (TESTCLIENT SMOKE) ===")
        print("  [PASS] admin_console_routes RBAC + SSRF + settings allowlist")
        print("  [PASS] dictionary_sense_routes 'a' grouped determiner+noun (0 clones)")
        print("  [PASS] arena_multiplayer_routes 2-player create/join/start/answer/reveal")
        print(f"  [{st_pre}] {pre_msg}")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Zopalish V5.7 Final Release Gates")
    parser.add_argument("--mode", choices=("live", "testclient"), default="live")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--admin-user", default="")
    parser.add_argument("--admin-password", default="")
    parser.add_argument("--admin-token", default="")
    parser.add_argument("--require-admin", action="store_true")
    parser.add_argument("--no-write-perf", action="store_true")
    args = parser.parse_args()

    if args.mode == "testclient":
        return run_testclient_smoke()
    return run_live_suite(args)


if __name__ == "__main__":
    raise SystemExit(main())
