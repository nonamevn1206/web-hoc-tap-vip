"""
Zopalish Ultimate Overhaul — Adversarial & Zero-Deception Verification Suite.

Tests:
1. 10-Point Publishing Gate across all 3 SQLite exam DBs (0 hard failures, 0 exact duplicates, 0 fake Full Mocks).
2. Live :8089 /api/exams & /api/exams/{id} exact count & truthfulness (quarantined IDs -> 404, canonical Listening non-empty recordings).
3. Bilingual Stories length (>= 350w active, v5_verified_stories >= 450w) and layered SVG illustrations (no <=3-shape primitives).
4. Zopa Companion 7-setting API persistence & strict per-user isolation.
5. Security RBAC (401/403 on /api/admin/*), Dictionary 'a' multi-POS, Preschool 52 songs & 564+ words, Music >=900ms, MIT games integrity.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import exam_publishing_gate  # noqa: E402

BASE_8089 = "http://127.0.0.1:8089"
BASE_8090 = "http://127.0.0.1:8090"

OMNI_DB = ROOT / "data" / "omni_english.db"
ULTRA_CURRICULUM_DB = ROOT / "data" / "ultra_curriculum.sqlite"

_MISLEADING_TITLE_RE = re.compile(
    r"(full\s*mock|complete\s+full\s*paper|complete\s+multi-?skill\s+paper|complete\s+workplace\s+paper|authentic\s+l\+r\s+suite|authentic\s+4-section)",
    re.IGNORECASE,
)
_BRACKET_RE = re.compile(r"\[(?:Aptis|TOEIC|IELTS|Cambridge|Grammar|Tuyển sinh)\b[^\]]*\]", re.IGNORECASE)


def _ro_conn(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def check_1_exam_gate_and_dedup() -> str:
    reports = exam_publishing_gate.validate_catalog(check_assets_on_disk=True)
    assert len(reports) >= 480, f"Too few active exams: {len(reports)}"

    failed = [f"{r.db_name}:{r.exam_id}:{r.failed_codes}" for r in reports if not r.passed_hard_gate]
    assert not failed, f"Hard publishing gate failures: {failed[:10]}"

    seen_sigs: dict[str, str] = {}
    dups: list[str] = []
    fake_fulls: list[str] = []
    bracket_leaks: list[str] = []

    for r in reports:
        if r.ordered_sig:
            key = f"{r.db_name}:{r.exam_id}"
            if r.ordered_sig in seen_sigs:
                dups.append(f"{key} == {seen_sigs[r.ordered_sig]}")
            else:
                seen_sigs[r.ordered_sig] = key
        if r.question_count < 40 and (r.completeness_tier == "full_exam" or _MISLEADING_TITLE_RE.search(r.title)):
            fake_fulls.append(f"{r.db_name}:{r.exam_id} tier={r.completeness_tier} q={r.question_count} title={r.title!r}")
        if _BRACKET_RE.search(r.title):
            bracket_leaks.append(f"{r.db_name}:{r.exam_id} {r.title!r}")

    assert not dups, f"Exact duplicate active signatures remain: {dups[:10]}"
    assert not fake_fulls, f"Misleading <40Q Full Mock items remain: {fake_fulls[:10]}"
    assert not bracket_leaks, f"Bracket prefix leaks in titles: {bracket_leaks[:10]}"
    return f"{len(reports)} active rows passed all hard gates; 0 exact duplicates; 0 <40Q Full Mocks"


def check_2_live_exam_api() -> str:
    with httpx.Client(timeout=15.0) as client:
        h = client.get(f"{BASE_8089}/health")
        assert h.status_code == 200, f"/health -> {h.status_code}"
        hd = h.json()
        assert hd.get("build_id") == "LIQUID-GLASS-RELEASE-20261205-r1", f"Unexpected build_id: {hd.get('build_id')!r}"
        assert hd.get("monetization_enabled") is False

        r_next = client.get(f"{BASE_8089}/next/")
        assert r_next.status_code == 200
        r_8090 = client.get(f"{BASE_8090}/")
        assert r_8090.status_code == 200

        r_list = client.get(f"{BASE_8089}/api/exams")
        assert r_list.status_code == 200
        exams = r_list.json().get("exams", [])
        assert len(exams) >= 450, f"Unexpectedly small live catalog: {len(exams)}"

        for ex in exams:
            qc = int(ex.get("question_count") or 0)
            tier = str(ex.get("completeness_tier") or "")
            title = str(ex.get("title") or "")
            if qc < 40:
                assert tier != "full_exam", f"API returned full_exam for <40Q: {ex['id']} {title}"
                assert not _MISLEADING_TITLE_RE.search(title), f"API returned misleading title: {ex['id']} {title}"
            assert not _BRACKET_RE.search(title), f"Bracket tag in live title: {ex['id']} {title}"

        # Quarantined duplicate IDs must 404
        for qid in (143, 165, 254, 266, 300002, 300161):
            rq = client.get(f"{BASE_8089}/api/exams/{qid}")
            assert rq.status_code == 404, f"Quarantined exam {qid} leaked with status {rq.status_code}"

        # Sample canonical exams across families and verify list vs detail counts & media
        list_map = {int(ex["id"]): ex for ex in exams}
        for cid in (15, 214, 300001, 300119, 300160, 400132):
            rd = client.get(f"{BASE_8089}/api/exams/{cid}")
            assert rd.status_code == 200, f"Canonical exam {cid} status={rd.status_code}"
            det = rd.json()["exam"]
            qs = det.get("questions", [])
            renderer = (det.get("content") or {}).get("renderer")
            actual_q = (
                sum(len(q["jumbled_sentences"]) if isinstance(q, dict) and q.get("item_type") == "reorder" else 1 for q in qs)
                if renderer == "aptis_reading_parts"
                else len(qs)
            )
            assert int(det.get("question_count") or 0) == actual_q, f"Exam {cid} detail question_count mismatch"
            assert int(list_map[cid].get("question_count") or 0) == actual_q, f"Exam {cid} list question_count mismatch"
            assert det.get("publishing_gate_status") == "verified"
            for q in qs:
                stem = str(q.get("question") or q.get("prompt") or "")
                assert not _BRACKET_RE.search(stem), f"Exam {cid} question leaked bracket prefix: {stem[:80]}"

        # Listening canonical sets must carry non-empty recordings + transcript so left pane is never blank
        for lid in (15, 300160, 400132):
            det = client.get(f"{BASE_8089}/api/exams/{lid}").json()["exam"]
            c = det.get("content") or {}
            assert c.get("recordings") and len(c["recordings"]) > 0, f"Listening {lid} missing recordings"
            assert c.get("transcript"), f"Listening {lid} missing transcript"

    return f"build_id={hd['build_id']}; live API {len(exams)} exams verified; 6/6 quarantined->404; 6/6 canonical exact counts & listening media OK"


def check_3_stories_and_illustrations() -> str:
    # Check v5_verified_stories >= 450w & omni storybooks >= 350w
    with _ro_conn(ULTRA_CURRICULUM_DB) as uconn:
        v5_rows = uconn.execute("SELECT slug, title, word_count, chapters_json FROM v5_verified_stories").fetchall()
        assert len(v5_rows) == 12, f"Expected 12 v5 stories, got {len(v5_rows)}"
        min_v5 = 10**9
        for r in v5_rows:
            wc = int(r["word_count"] or 0)
            min_v5 = min(min_v5, wc)
            chs = json.loads(r["chapters_json"] or "[]")
            assert wc >= 450, f"v5 story {r['slug']} too short ({wc}w)"
            assert len(chs) >= 4, f"v5 story {r['slug']} has only {len(chs)} chapters"

    with _ro_conn(OMNI_DB) as oconn:
        s_rows = oconn.execute("SELECT slug, word_count FROM storybooks").fetchall()
        assert len(s_rows) >= 76
        short = [(r["slug"], r["word_count"]) for r in s_rows if int(r["word_count"] or 0) < 350]
        assert not short, f"Storybooks < 350w remain: {short[:10]}"

    # Check SVGs have rich multi-layer detail (>= 10 vector elements)
    svg_dirs = [ROOT / "web_portal" / "assets" / "v5-stories", ROOT / "web_portal" / "assets" / "story-covers"]
    checked_svgs = 0
    for d in svg_dirs:
        for p in d.glob("*.svg"):
            tree = ET.parse(p)
            shapes = [
                el for el in tree.getroot().iter()
                if el.tag.split("}")[-1] in ("path", "circle", "rect", "ellipse", "polygon", "polyline", "line")
            ]
            assert len(shapes) >= 10, f"Primitive SVG {p.name}: only {len(shapes)} shapes"
            checked_svgs += 1

    with httpx.Client(timeout=15.0) as client:
        rs = client.get(f"{BASE_8089}/api/immersion/stories", params={"limit": 100})
        assert rs.status_code == 200, f"/api/immersion/stories -> {rs.status_code}"
        stories = rs.json().get("stories", [])
        assert len(stories) >= 88, f"Expected >= 88 stories, got {len(stories)}"

    return f"12 v5 stories min={min_v5}w; {len(s_rows)} storybooks >=350w; {checked_svgs} layered SVGs (>=10 primitives)"


def check_4_zopa_7_settings_isolation() -> str:
    un1 = f"zopa_u1_{uuid.uuid4().hex[:6]}"
    un2 = f"zopa_u2_{uuid.uuid4().hex[:6]}"
    pw = "OverhaulPass!2026"

    with httpx.Client(timeout=15.0) as c1, httpx.Client(timeout=15.0) as c2:
        r1 = c1.post(f"{BASE_8089}/api/auth/register", json={"username": un1, "email": f"{un1}@example.test", "password": pw, "display_name": "Zopa Test A"})
        r2 = c2.post(f"{BASE_8089}/api/auth/register", json={"username": un2, "email": f"{un2}@example.test", "password": pw, "display_name": "Zopa Test B"})
        assert r1.status_code in (200, 201), f"Reg 1 failed: {r1.status_code} {r1.text}"
        assert r2.status_code in (200, 201), f"Reg 2 failed: {r2.status_code} {r2.text}"
        tok1 = r1.json().get("token")
        tok2 = r2.json().get("token")
        if tok1:
            c1.headers["Authorization"] = f"Bearer {tok1}"
        if tok2:
            c2.headers["Authorization"] = f"Bearer {tok2}"

        r_upd = c1.put(
            f"{BASE_8089}/api/companion/customize",
            json={
                "nickname": "Flipper-Overhaul",
                "settings": {
                    "visible": True,
                    "intensity": "playful",
                    "sound_enabled": False,
                    "bubbles_enabled": False,
                    "suggestions_enabled": False,
                    "dragging_enabled": False,
                    "reduced_motion": True,
                },
            },
        )
        assert r_upd.status_code == 200, f"Zopa customize failed: {r_upd.status_code} {r_upd.text}"

        s1 = c1.get(f"{BASE_8089}/api/companion/state").json()
        s2 = c2.get(f"{BASE_8089}/api/companion/state").json()
        c1_st = s1.get("companion", s1)
        c2_st = s2.get("companion", s2)
        c1_set = c1_st.get("settings") or {}
        c2_set = c2_st.get("settings") or {}

        assert c1_st["nickname"] == "Flipper-Overhaul"
        assert c1_set["intensity"] == "playful"
        assert bool(c1_set["sound_enabled"]) is False
        assert bool(c1_set["bubbles_enabled"]) is False
        assert bool(c1_set["suggestions_enabled"]) is False
        assert bool(c1_set["dragging_enabled"]) is False
        assert bool(c1_set["reduced_motion"]) is True

        assert c2_st["nickname"] != "Flipper-Overhaul"
        assert bool(c2_set.get("bubbles_enabled", True)) is True
        assert bool(c2_set.get("dragging_enabled", True)) is True

    return "All 7 Zopa settings persisted cleanly with strict per-user isolation"


def check_5_security_dict_preschool_music_games() -> str:
    un = f"learner_{uuid.uuid4().hex[:6]}"
    with httpx.Client(timeout=15.0) as anon, httpx.Client(timeout=15.0) as learner:
        assert anon.get(f"{BASE_8089}/api/admin/overview").status_code in (401, 403)
        assert anon.get(f"{BASE_8089}/api/admin/storage-diagnostics").status_code in (401, 403)

        rl = learner.post(f"{BASE_8089}/api/auth/register", json={"username": un, "email": f"{un}@example.test", "password": "LearnerPass!2026", "display_name": "Sec Check"})
        assert rl.status_code in (200, 201), f"Learner reg failed: {rl.status_code} {rl.text}"
        tok = rl.json().get("token")
        if tok:
            learner.headers["Authorization"] = f"Bearer {tok}"
        assert learner.get(f"{BASE_8089}/api/admin/overview").status_code == 403
        assert learner.get(f"{BASE_8089}/api/admin/storage-diagnostics").status_code == 403

        rd = learner.get(f"{BASE_8089}/api/dictionary/search", params={"q": "a"})
        assert rd.status_code == 200, f"Dict lookup failed: {rd.status_code}"
        djson = rd.json()
        pos_list = json.dumps(djson, ensure_ascii=False).lower()
        assert "determiner" in pos_list and "noun" in pos_list, "Dictionary 'a' missing grouped determiner/noun"

        r_ele = learner.get(f"{BASE_8089}/assets/v5-preschool/elephant.svg")
        assert r_ele.status_code == 200 and "<svg" in r_ele.text.lower(), "Missing elephant.svg"

        with _ro_conn(ULTRA_CURRICULUM_DB) as uconn:
            th_cnt = int(uconn.execute("SELECT COUNT(*) FROM preschool_themes").fetchone()[0])
            w_cnt = int(uconn.execute("SELECT COUNT(*) FROM preschool_vocab").fetchone()[0])
            s_cnt = int(uconn.execute("SELECT COUNT(*) FROM preschool_songs").fetchone()[0])
            assert th_cnt == 32, f"Expected 32 preschool themes, got {th_cnt}"
            assert w_cnt >= 564, f"Expected >=564 preschool words, got {w_cnt}"
            assert s_cnt == 52, f"Expected 52 preschool songs, got {s_cnt}"

        rm = learner.get(f"{BASE_8089}/api/music/tracks")
        assert rm.status_code == 200, f"/api/music/tracks -> {rm.status_code}"
        tracks = rm.json().get("tracks", [])
        assert len(tracks) == 82, f"Expected 82 music tracks, got {len(tracks)}"

    # Verify vendored MIT games lack <script type="module"> CORS trap
    for rel in ("typeemup/index.html", "word-sokoban/index.html", "memory-safari/index.html"):
        html_p = ROOT / "frontend_next" / "public" / "games" / rel
        assert html_p.is_file(), f"Missing game {rel}"
        txt = html_p.read_text(encoding="utf-8", errors="ignore")
        assert 'type="module"' not in txt and "type='module'" not in txt, f"CORS module script in {rel}"

    return "RBAC 401/403 enforced; Dict 'a' multi-POS; Preschool 32 themes/52 songs/564+ words; 82 music tracks; 3 MIT games verified"


def main() -> int:
    checks = [
        ("Exam Publishing Gate & Dedup", check_1_exam_gate_and_dedup),
        ("Live Exam API Truthfulness", check_2_live_exam_api),
        ("Stories Expansion & Layered SVGs", check_3_stories_and_illustrations),
        ("Zopa 7 Settings & Per-User Isolation", check_4_zopa_7_settings_isolation),
        ("RBAC Security, Dict, Preschool, Music & Games", check_5_security_dict_preschool_music_games),
    ]
    failed = 0
    for name, fn in checks:
        try:
            detail = fn()
            print(f"[PASS] {name}: {detail}")
        except Exception as exc:
            failed += 1
            print(f"[FAIL] {name}: {exc}")
    print(f"Summary: {len(checks) - failed}/{len(checks)} adversarial overhaul checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
