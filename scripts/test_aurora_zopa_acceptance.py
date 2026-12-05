"""
Aurora + Zopa Final Acceptance Verification Suite.

Verifies live servers on http://127.0.0.1:8089 and http://127.0.0.1:8090
plus read-only SQLite data integrity without touching port 8088 or zopalish.id.vn.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
BASE_8089 = "http://127.0.0.1:8089"
BASE_8090 = "http://127.0.0.1:8090"

OMNI_DB_PATH = ROOT / "data" / "omni_english.db"
ULTRA_DB_PATH = ROOT / "data" / "ultra_curriculum.sqlite"


def _open_ro_sqlite(db_path: Path) -> sqlite3.Connection:
    assert db_path.is_file(), f"Missing SQLite DB: {db_path}"
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.execute("PRAGMA query_only = ON;")
    return conn


def wait_for_servers(timeout_sec: float = 10.0) -> None:
    """Poll :8089/health and :8090/ until both respond HTTP 200 or raise on timeout."""
    deadline = time.monotonic() + timeout_sec
    last_err: str = ""
    while time.monotonic() < deadline:
        ok_8089 = False
        ok_8090 = False
        try:
            r1 = httpx.get(f"{BASE_8089}/health", timeout=2.0)
            ok_8089 = r1.status_code == 200
            if not ok_8089:
                last_err = f"8089 /health -> {r1.status_code}"
        except Exception as exc:
            last_err = f"8089 /health error: {exc}"

        try:
            r2 = httpx.get(f"{BASE_8090}/", timeout=2.0)
            ok_8090 = r2.status_code == 200
            if not ok_8090:
                last_err = f"8090 / -> {r2.status_code}"
        except Exception as exc:
            last_err = f"8090 / error: {exc}"

        if ok_8089 and ok_8090:
            return
        time.sleep(0.4)

    raise AssertionError(f"Servers did not respond HTTP 200 within {timeout_sec}s ({last_err})")


def check_1_health_and_entry_routes() -> str:
    with httpx.Client(timeout=10.0) as client:
        r_health = client.get(f"{BASE_8089}/health")
        assert r_health.status_code == 200, f"/health status={r_health.status_code}"
        health = r_health.json()
        assert health.get("build_id") in ("LIQUID-GLASS-RELEASE-20261205-r1", "OVERHAUL-20261205-r1", "AURORA-FINAL-20261204-r1"), (
            f"Unexpected build_id: {health.get('build_id')!r}"
        )
        assert health.get("monetization_enabled") is False, (
            f"monetization_enabled must be False, got {health.get('monetization_enabled')!r}"
        )

        r_next = client.get(f"{BASE_8089}/next/")
        assert r_next.status_code == 200, f":8089/next/ status={r_next.status_code}"

        r_8090 = client.get(f"{BASE_8090}/")
        assert r_8090.status_code == 200, f":8090/ status={r_8090.status_code}"

    return (
        f"build_id={health['build_id']}, monetization_enabled={health['monetization_enabled']}, "
        ":8089/next/=200, :8090/=200"
    )


def check_2_zopa_companion_isolation() -> str:
    with (
        httpx.Client(base_url=BASE_8089, timeout=10.0) as guest_a,
        httpx.Client(base_url=BASE_8089, timeout=10.0) as guest_b,
    ):
        # Seed Guest A cookie and starter state
        r_a0 = guest_a.get("/api/companion/state")
        assert r_a0.status_code == 200, f"Guest A initial state failed: {r_a0.status_code} {r_a0.text}"
        s_a0 = r_a0.json()
        assert s_a0.get("xp") == 0, f"Guest A initial xp expected 0, got {s_a0.get('xp')}"

        # Guest A records answer_correct + pet
        r_ev1 = guest_a.post("/api/companion/event", json={"event_type": "answer_correct"})
        assert r_ev1.status_code == 200, f"Guest A answer_correct failed: {r_ev1.status_code} {r_ev1.text}"
        r_ev2 = guest_a.post("/api/companion/event", json={"event_type": "pet"})
        assert r_ev2.status_code == 200, f"Guest A pet failed: {r_ev2.status_code} {r_ev2.text}"

        r_a1 = guest_a.get("/api/companion/state")
        assert r_a1.status_code == 200, f"Guest A post-event state failed: {r_a1.status_code}"
        s_a1 = r_a1.json()
        assert s_a1.get("xp", 0) > 0, f"Guest A xp did not increase: {s_a1}"
        assert s_a1.get("friendship_pts", 0) > 0, f"Guest A friendship_pts did not increase: {s_a1}"

        # Guest B queries state -> must retain clean starter XP (0) and starter mood
        r_b0 = guest_b.get("/api/companion/state")
        assert r_b0.status_code == 200, f"Guest B state failed: {r_b0.status_code}"
        s_b0 = r_b0.json()
        assert s_b0.get("user_id") != s_a1.get("user_id"), "Guest A and Guest B collided on user_id"
        assert s_b0.get("xp") == 0, f"Guest B leaked XP: {s_b0.get('xp')}"
        assert s_b0.get("friendship_pts") == 0, f"Guest B leaked friendship_pts: {s_b0.get('friendship_pts')}"
        assert s_b0.get("current_mood") == "idle", f"Guest B unexpected starter mood: {s_b0.get('current_mood')}"

        # Guest A cannot equip locked pearl_crown
        r_lock = guest_a.put("/api/companion/customize", json={"equipped_accessory": "pearl_crown"})
        assert r_lock.status_code in (403, 400, 422), (
            f"Expected 403/400/422 equipping locked pearl_crown, got {r_lock.status_code}: {r_lock.text}"
        )

        # Valid customize persists nickname & aurora_scarf for A without affecting B
        custom_name = f"ZopaQA_{uuid.uuid4().hex[:6]}"
        r_cust = guest_a.put(
            "/api/companion/customize",
            json={"nickname": custom_name, "equipped_accessory": "aurora_scarf"},
        )
        assert r_cust.status_code == 200, f"Guest A customize failed: {r_cust.status_code} {r_cust.text}"

        r_a2 = guest_a.get("/api/companion/state")
        assert r_a2.status_code == 200
        s_a2 = r_a2.json()
        assert s_a2.get("nickname") == custom_name, f"Nickname did not persist for A: {s_a2.get('nickname')}"
        assert s_a2.get("equipped_accessory") == "aurora_scarf", (
            f"Accessory did not persist for A: {s_a2.get('equipped_accessory')}"
        )

        r_b1 = guest_b.get("/api/companion/state")
        assert r_b1.status_code == 200
        s_b1 = r_b1.json()
        assert s_b1.get("nickname") == "Zopa", f"Guest A customize leaked to Guest B: {s_b1.get('nickname')}"
        assert s_b1.get("xp") == 0, f"Guest B xp changed unexpectedly: {s_b1.get('xp')}"

    return (
        f"A xp={s_a1['xp']}, friendship={s_a1['friendship_pts']}, nickname={custom_name}; "
        f"B xp={s_b1['xp']}, mood={s_b0['current_mood']}; locked pearl_crown={r_lock.status_code}"
    )


def check_3_aptis_gv_normalization() -> str:
    with httpx.Client(base_url=BASE_8089, timeout=10.0) as client:
        r = client.get("/api/exams/300119")
        assert r.status_code == 200, f"/api/exams/300119 status={r.status_code}: {r.text}"
        data = r.json()
        exam = data.get("exam") or data
        questions: list[dict[str, Any]] = exam.get("questions") or []
        assert len(questions) == 50, f"Expected 50 questions in Aptis 300119, got {len(questions)}"

        sec1 = [q for q in questions if q.get("part") == "Section 1: Grammar"]
        sec2 = [q for q in questions if q.get("part") == "Section 2: Vocabulary"]
        assert len(sec1) == 25, f"Expected 25 questions in Section 1: Grammar, got {len(sec1)}"
        assert len(sec2) == 25, f"Expected 25 questions in Section 2: Vocabulary, got {len(sec2)}"

        task_groups = {str(q.get("task") or "").strip() for q in sec2 if str(q.get("task") or "").strip()}
        assert len(task_groups) == 5, f"Expected 5 Vocabulary task groups, got {len(task_groups)}: {sorted(task_groups)}"

        # Check 0 bracket tags like [Aptis S01 ...] and 0 references to Part 30
        aptis_tag_re = re.compile(r"\[Aptis[^\]]*\]", re.IGNORECASE)
        part30_re = re.compile(r"\bPart\s*30\b", re.IGNORECASE)

        exam_title = str(exam.get("title") or "")
        assert not aptis_tag_re.search(exam_title), f"Bracket tag in exam title: {exam_title}"
        assert not part30_re.search(exam_title), f"Part 30 in exam title: {exam_title}"

        for idx, q in enumerate(questions):
            for field in ("question", "title", "part", "section_label", "task", "task_label", "explanation_vi"):
                val = str(q.get(field) or "")
                assert not aptis_tag_re.search(val), f"Q{idx+1} {field} contains [Aptis ...] tag: {val!r}"
                assert not part30_re.search(val), f"Q{idx+1} {field} contains Part 30: {val!r}"

        serialized = json.dumps(exam, ensure_ascii=False)
        assert not aptis_tag_re.search(serialized), "Serialized exam 300119 still contains [Aptis ...] tag"
        assert not part30_re.search(serialized), "Serialized exam 300119 still contains Part 30"

    return f"50Q (Sec1 Grammar={len(sec1)}, Sec2 Vocab={len(sec2)}, {len(task_groups)} task groups), 0 [Aptis ...] tags, 0 Part 30"


def check_4_video_studio_zero_hang() -> str:
    with httpx.Client(base_url=BASE_8089, timeout=15.0) as client:
        r_list = client.get("/api/youtube/videos?limit=24")
        assert r_list.status_code == 200, f"/api/youtube/videos status={r_list.status_code}"
        list_json = r_list.json()
        videos = list_json.get("videos") or []
        assert len(videos) > 0, "Empty /api/youtube/videos list"

        r_cached_list = client.get("/api/youtube/videos?has_transcript=1&limit=5")
        assert r_cached_list.status_code == 200
        cached_videos = r_cached_list.json().get("videos") or []
        cached_vid = cached_videos[0]["video_id"] if cached_videos else "aircAruvnKk"

        r_uncached_list = client.get("/api/youtube/videos?has_transcript=0&limit=5")
        assert r_uncached_list.status_code == 200
        uncached_videos = r_uncached_list.json().get("videos") or []
        assert len(uncached_videos) > 0, "Expected at least 1 video with has_transcript=0 for non-error check"
        uncached_vid = uncached_videos[0]["video_id"]

        r_c = client.get(f"/api/youtube/lesson/{cached_vid}")
        assert r_c.status_code == 200, f"Cached lesson {cached_vid} status={r_c.status_code}: {r_c.text}"
        jc = r_c.json()
        assert isinstance(jc, dict) and "lesson" in jc and len(jc.get("segments") or []) > 0, (
            f"Cached lesson {cached_vid} missing segments: keys={list(jc.keys())}"
        )

        r_u = client.get(f"/api/youtube/lesson/{uncached_vid}")
        assert r_u.status_code == 200, f"Uncached lesson {uncached_vid} status={r_u.status_code}: {r_u.text}"
        ju = r_u.json()
        assert isinstance(ju, dict) and "lesson" in ju and isinstance(ju.get("segments"), list), (
            f"Uncached lesson {uncached_vid} returned malformed JSON: {ju}"
        )

    return (
        f"catalog={list_json.get('total')}, cached={cached_vid} (200, {len(jc['segments'])} segs), "
        f"no-transcript={uncached_vid} (200, clean JSON)"
    )


def check_5_stories_music_transforms_preschool_games() -> str:
    # 5a. Story library & story-covers SVGs
    with httpx.Client(base_url=BASE_8089, timeout=10.0) as client:
        r_stories = client.get("/api/immersion/stories?limit=100")
        assert r_stories.status_code == 200, f"/api/immersion/stories status={r_stories.status_code}"
        s_json = r_stories.json()
        stories = s_json.get("stories") or []
        assert len(stories) >= 76, f"Expected >= 76 stories, got {len(stories)}"

        for svg_name in ("walden_cover.svg", "walden_scene_1.svg"):
            r_svg = client.get(f"/assets/story-covers/{svg_name}")
            assert r_svg.status_code == 200 and "<svg" in r_svg.text.lower(), (
                f"/assets/story-covers/{svg_name} failed: status={r_svg.status_code}"
            )

        r_ele = client.get("/assets/v5-preschool/elephant.svg")
        assert r_ele.status_code == 200 and "<svg" in r_ele.text.lower(), (
            f"/assets/v5-preschool/elephant.svg failed: status={r_ele.status_code}"
        )

    # 5b. music_tracks (82 tracks, 0 overlaps, 0 < 900ms clipped lines)
    omni_conn = _open_ro_sqlite(OMNI_DB_PATH)
    try:
        music_rows = omni_conn.execute("SELECT id, title, lyrics_json FROM music_tracks ORDER BY id ASC").fetchall()
    finally:
        omni_conn.close()

    assert len(music_rows) == 82, f"Expected 82 music_tracks, got {len(music_rows)}"
    bad_music: list[str] = []
    for tid, title, raw_json in music_rows:
        parsed = json.loads(raw_json or "{}")
        lines = parsed.get("lines", []) if isinstance(parsed, dict) else parsed
        assert isinstance(lines, list) and len(lines) > 0, f"Track {tid} ({title}) has no lyric lines"
        prev_end = 0
        for idx, ln in enumerate(lines):
            if "start_ms" in ln and "end_ms" in ln:
                start_ms = int(ln["start_ms"])
                end_ms = int(ln["end_ms"])
            else:
                start_ms = int(round(float(ln.get("start", 0)) * 1000))
                end_ms = int(round(float(ln.get("end", 0)) * 1000))
            if start_ms < prev_end or end_ms <= start_ms or (end_ms - start_ms) < 900:
                bad_music.append(f"track {tid} ({title}) line {idx}: start={start_ms}, end={end_ms}, prev_end={prev_end}")
            prev_end = end_ms
    assert not bad_music, f"Found {len(bad_music)} invalid/clipped/overlapping music lines: {bad_music[:5]}"

    # 5c. sentence_transformations (>= 1100 unique prompts, 0 duplicates) + preschool tables
    ultra_conn = _open_ro_sqlite(ULTRA_DB_PATH)
    try:
        st_prompts = [
            str(r[0] or "").strip()
            for r in ultra_conn.execute("SELECT prompt FROM sentence_transformations").fetchall()
        ]
        st_total = len(st_prompts)
        st_unique = len({p.lower() for p in st_prompts if p})
        assert st_total >= 1100, f"Expected >= 1100 sentence_transformations, got {st_total}"
        assert st_unique == st_total, (
            f"Found duplicate prompts in sentence_transformations: total={st_total}, unique={st_unique}"
        )

        preschool_mins = {
            "preschool_themes": 30,
            "preschool_vocab": 500,
            "preschool_lessons": 150,
            "preschool_exercises": 1000,
            "preschool_stories": 100,
            "preschool_songs": 50,
            "preschool_videos": 100,
            "preschool_activities": 20,
        }
        preschool_counts: dict[str, int] = {}
        for tbl, min_cnt in preschool_mins.items():
            cnt = int(ultra_conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            assert cnt >= min_cnt, f"{tbl} count {cnt} < {min_cnt}"
            preschool_counts[tbl] = cnt
    finally:
        ultra_conn.close()

    # 5d. Embedded MIT games on both :8089 and :8090 with zero <script type="module">
    module_script_re = re.compile(r"<script[^>]*type\s*=\s*[\"']module[\"']", re.IGNORECASE)
    game_paths = (
        "/games/typeemup/index.html",
        "/games/typeemup/typeemup.bundle.js",
        "/games/word-sokoban/index.html",
        "/games/memory-safari/index.html",
    )
    for base in (BASE_8089, BASE_8090):
        with httpx.Client(base_url=base, timeout=10.0) as gclient:
            for gpath in game_paths:
                rg = gclient.get(gpath)
                assert rg.status_code == 200, f"{base}{gpath} returned {rg.status_code}"
                if gpath.endswith(".html"):
                    assert not module_script_re.search(rg.text), (
                        f"{base}{gpath} contains forbidden <script type=\"module\"> tag"
                    )

    return (
        f"stories={len(stories)}, music=82/82 clean, transforms={st_unique}/{st_total} unique, "
        f"preschool={preschool_counts}, games 200 on :8089+:8090 (0 type=module)"
    )


def check_6_security_locks() -> str:
    with httpx.Client(base_url=BASE_8089, timeout=10.0) as unauth:
        r_unauth = unauth.get("/api/system/storage-status")
        assert r_unauth.status_code == 401, (
            f"Unauthenticated /api/system/storage-status expected 401, got {r_unauth.status_code}: {r_unauth.text}"
        )

    with httpx.Client(base_url=BASE_8089, timeout=10.0) as student:
        uname = f"aurora_qa_{uuid.uuid4().hex[:8]}"
        r_reg = student.post(
            "/api/auth/register",
            json={
                "username": uname,
                "email": f"{uname}@test.zopalish.local",
                "password": f"AuroraQA!{uuid.uuid4().hex[:6]}",
                "display_name": "Aurora QA Student",
                "role": "student",
            },
        )
        assert r_reg.status_code == 200, f"Student register failed: {r_reg.status_code} {r_reg.text}"
        reg_json = r_reg.json()
        token = reg_json.get("token")
        assert token, f"Register response missing token: {reg_json}"
        assert (reg_json.get("user") or {}).get("role") == "student", f"Unexpected role: {reg_json}"

        r_stu = student.get("/api/system/storage-status", headers={"Authorization": f"Bearer {token}"})
        assert r_stu.status_code == 403, (
            f"Non-admin student /api/system/storage-status expected 403, got {r_stu.status_code}: {r_stu.text}"
        )

    return "unauth=401, student=403"


def main() -> int:
    wait_for_servers(timeout_sec=10.0)
    checks = [
        ("1_health_and_entry_routes", check_1_health_and_entry_routes),
        ("2_zopa_companion_isolation", check_2_zopa_companion_isolation),
        ("3_aptis_gv_normalization", check_3_aptis_gv_normalization),
        ("4_video_studio_zero_hang", check_4_video_studio_zero_hang),
        ("5_stories_music_transforms_preschool_games", check_5_stories_music_transforms_preschool_games),
        ("6_security_locks", check_6_security_locks),
    ]
    summary: list[dict[str, str]] = []
    for name, fn in checks:
        detail = fn()
        print(f"[PASS] {name}: {detail}")
        summary.append({"check": name, "status": "PASS", "detail": detail})

    print(json.dumps({"ok": True, "passed": len(summary), "checks": summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"[ERROR] {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
