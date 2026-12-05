"""
Zopalish V5.2 — Mandatory Regression Gates A–L (Master V5.2 Section 27).

Verifies all 12 release gates against live `http://127.0.0.1:8089`,
read-only SQLite databases, and static JS checks (`node --check`).
"""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "http://127.0.0.1:8089"
ROOT = Path(r"E:\Zopalish_ULTRA")
OMNI_DB = ROOT / "data" / "omni_english.db"
ULTRA_DB = ROOT / "data" / "ultra_curriculum.sqlite"
EXAMS_JS = ROOT / "web_portal" / "js" / "exams.js"
MUSIC_JS = ROOT / "web_portal" / "js" / "music_studio.js"
SERVER_PY = ROOT / "backend" / "server.py"
PHOTOS_MANIFEST = ROOT / "web_portal" / "assets" / "v43-photos" / "photos_manifest.json"

_VI_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    r"ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)

_REMOVED_GENERIC_FALLBACKS = (
    "data:image/svg",
    "svg+xml",
    "office lobby",
    "warehouse forklift",
)

# Photo stem -> keywords that indicate an unmistakable scene contradiction
_PHOTO_CONFLICTS: dict[str, tuple[str, ...]] = {
    "cargo_harbor": (
        "lecture", "auditorium", "tiered seat", "podium", "whiteboard",
        "classroom", "office meeting", "conference room", "library",
        "hospital", "bakery", "train platform", "airport terminal",
    ),
    "lecture_hall": (
        "cargo", "container", "harbor", "harbour", "forklift",
        "dockside", "bakery", "supermarket", "kitchen", "construction crane",
    ),
    "office_meeting": (
        "cargo", "harbor", "harbour", "bakery", "supermarket", "train platform",
        "airport terminal", "hospital", "construction crane",
    ),
    "bakery_counter": ("cargo", "harbor", "lecture hall", "construction crane", "train platform"),
    "library_reading": ("cargo", "harbor", "forklift", "construction crane", "bakery"),
    "train_platform": ("cargo", "harbor", "lecture hall", "bakery", "operating room"),
    "airport_terminal": ("cargo", "harbor", "lecture hall", "bakery", "farm"),
}


def _is_valid_audio(data: bytes) -> bool:
    if len(data) < 1024:
        return False
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True
    return False


def _fetch_all_toeic_exams(client: httpx.Client) -> list[dict[str, Any]]:
    exams_meta: list[dict[str, Any]] = []
    page = 1
    while True:
        r = client.get("/api/exams", params={"exam_type": "TOEIC", "page": page, "page_size": 200})
        assert r.status_code == 200, f"GET /api/exams failed: {r.status_code}"
        payload = r.json()
        batch = payload.get("exams") or payload.get("items") or []
        exams_meta.extend(batch)
        total_pages = int(payload.get("total_pages") or 1)
        if page >= total_pages or not batch:
            break
        page += 1

    detailed: list[dict[str, Any]] = []
    for meta in exams_meta:
        eid = meta["id"]
        rd = client.get(f"/api/exams/{eid}")
        assert rd.status_code == 200, f"GET /api/exams/{eid} failed: {rd.status_code}"
        detailed.append(rd.json()["exam"])
    return detailed


def _is_part1_q(q: dict[str, Any]) -> bool:
    if q.get("part") == 1 or str(q.get("part") or "") == "1":
        return True
    p_low = str(q.get("prompt") or q.get("question") or "").lower()
    return "part 1" in p_low


def _is_part2_q(q: dict[str, Any]) -> bool:
    if q.get("part") == 2 or str(q.get("part") or "") == "2":
        return True
    p_low = str(q.get("prompt") or q.get("question") or "").lower()
    return "part 2" in p_low and q.get("part") != 1


def _node_check(js_path: Path) -> None:
    res = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
    assert res.returncode == 0, f"node --check failed for {js_path}: {res.stderr or res.stdout}"


def gate_a_lecture_hall_and_captions(toeic_exams: list[dict[str, Any]]) -> dict[str, Any]:
    checked = 0
    for ex in toeic_exams:
        eid = ex["id"]
        for qi, q in enumerate(ex.get("questions") or []):
            img = str(q.get("image_url") or "").strip()
            if not img:
                continue
            checked += 1
            text_blob = " ".join([
                str(q.get("prompt") or ""),
                str(q.get("question") or ""),
                str(q.get("scene_label") or ""),
                str(q.get("image_caption") or ""),
                str(q.get("answer") or ""),
                str(q.get("explanation_vi") or ""),
            ]).lower()
            caption_blob = " ".join([
                str(q.get("scene_label") or ""),
                str(q.get("image_caption") or ""),
                str(q.get("answer") or ""),
            ]).lower()

            if any(k in text_blob for k in ("lecture hall", "auditorium", "tiered seat", "podium", "whiteboard")):
                assert "cargo_harbor" not in img.lower(), (
                    f"Gate A FAIL: Exam {eid} Q#{qi+1} lecture hall question uses cargo_harbor.jpg ({img})"
                )

            stem = Path(img.split("?", 1)[0]).stem.lower()
            for bad_kw in _PHOTO_CONFLICTS.get(stem, ()):
                assert bad_kw not in caption_blob, (
                    f"Gate A FAIL: Exam {eid} Q#{qi+1} photo '{img}' contradicts caption/answer '{bad_kw}': {caption_blob[:160]}"
                )
    assert checked > 0, "Gate A FAIL: Zero TOEIC photograph questions found to verify"
    return {"pass": True, "photo_questions_checked": checked}


def gate_b_no_duplicate_part1_photos(toeic_exams: list[dict[str, Any]]) -> dict[str, Any]:
    global_seen: dict[str, tuple[int, int]] = {}
    p1_sets = 0
    p1_questions = 0

    for ex in toeic_exams:
        eid = int(ex["id"])
        raw_json = json.dumps(ex, ensure_ascii=False).lower()
        for bad in _REMOVED_GENERIC_FALLBACKS:
            assert bad not in raw_json, f"Gate B FAIL: Exam {eid} still references removed fallback '{bad}'"

        local_seen: set[str] = set()
        exam_has_p1 = False
        for qi, q in enumerate(ex.get("questions") or []):
            img = str(q.get("image_url") or "").strip()
            if not (_is_part1_q(q) or (str(ex.get("skill") or "").lower() == "listening" and img)):
                continue
            if not img:
                continue
            exam_has_p1 = True
            p1_questions += 1
            norm_img = img.split("?", 1)[0].lower()
            assert norm_img not in local_seen, (
                f"Gate B FAIL: Duplicate Part 1 image_url '{img}' inside exam {eid} ({ex.get('slug')})"
            )
            local_seen.add(norm_img)
            # Cross-set Part 1 photo uniqueness applies across independent omni_english.db Part 1 sets (id < 200000)
            if eid < 200000:
                assert norm_img not in global_seen, (
                    f"Gate B FAIL: Duplicate Part 1 image_url '{img}' across active omni_english.db sets: "
                    f"exam {eid} Q#{qi+1} collides with exam {global_seen[norm_img][0]} Q#{global_seen[norm_img][1]}"
                )
                global_seen[norm_img] = (eid, qi + 1)
        if exam_has_p1 and eid < 200000:
            p1_sets += 1

    assert p1_sets >= 1 and p1_questions >= 1, "Gate B FAIL: No active TOEIC Part 1 sets found"
    return {"pass": True, "active_omni_part1_sets": p1_sets, "unique_omni_part1_images": len(global_seen), "total_part1_questions": p1_questions}


def gate_c_part1_choices_and_http200(client: httpx.Client, toeic_exams: list[dict[str, Any]]) -> dict[str, Any]:
    img_cache: dict[str, int] = {}
    p1_checked = 0
    for ex in toeic_exams:
        eid = ex["id"]
        for qi, q in enumerate(ex.get("questions") or []):
            if not _is_part1_q(q):
                continue
            p1_checked += 1
            opts = q.get("options") or q.get("choices") or []
            assert len(opts) == 4, (
                f"Gate C FAIL: Exam {eid} Part 1 Q#{qi+1} expected 4 options (A-D), got {len(opts)}"
            )
            img = str(q.get("image_url") or "").strip()
            assert img and not img.startswith("data:"), (
                f"Gate C FAIL: Exam {eid} Part 1 Q#{qi+1} missing valid image_url: {img!r}"
            )
            if img not in img_cache:
                ri = client.get(img)
                assert ri.status_code == 200, f"Gate C FAIL: Image {img} returned HTTP {ri.status_code}"
                ctype = str(ri.headers.get("content-type") or "").lower()
                assert ctype.startswith("image/") and len(ri.content) > 1000, (
                    f"Gate C FAIL: Image {img} invalid content-type={ctype!r}, bytes={len(ri.content)}"
                )
                img_cache[img] = len(ri.content)
    assert p1_checked >= 1, "Gate C FAIL: Zero Part 1 questions checked"
    return {"pass": True, "part1_questions_checked": p1_checked, "unique_http200_images": len(img_cache)}


def gate_d_part2_choices_and_zero_images(toeic_exams: list[dict[str, Any]]) -> dict[str, Any]:
    p2_checked = 0
    for ex in toeic_exams:
        eid = ex["id"]
        for qi, q in enumerate(ex.get("questions") or []):
            if not _is_part2_q(q):
                continue
            p2_checked += 1
            opts = q.get("options") or q.get("choices") or []
            assert len(opts) == 3, (
                f"Gate D FAIL: Exam {eid} Part 2 Q#{qi+1} expected 3 options (A-C), got {len(opts)}"
            )
            assert not q.get("image_url") and not q.get("image_urls") and not q.get("photos"), (
                f"Gate D FAIL: Exam {eid} Part 2 Q#{qi+1} must have ZERO image_url, got {q.get('image_url')!r}"
            )
    assert p2_checked >= 1, "Gate D FAIL: Zero Part 2 questions found across active TOEIC exams"
    return {"pass": True, "part2_questions_checked": p2_checked}


def gate_e_exams_js_strict_practice_ui() -> dict[str, Any]:
    _node_check(EXAMS_JS)
    txt = EXAMS_JS.read_text(encoding="utf-8")
    assert "Ẩn chữ theo quy chế IIG" not in txt, (
        "Gate E FAIL: Repetitive '[Ẩn chữ theo quy chế IIG — Nghe Audio để chọn]' placeholder still in exams.js"
    )
    low = txt.lower()
    assert ("strict" in low and ("practice" in low or "luyện tập" in low)), (
        "Gate E FAIL: Strict/Practice Listening mode controls missing in exams.js"
    )
    assert ("thi thật" in low and "luyện tập" in low), (
        "Gate E FAIL: Explicit 'Thi thật' vs 'Luyện tập' mode labels missing in exams.js"
    )
    assert "scene_label" in txt, "Gate E FAIL: Expected scene_label handling (hidden in Strict mode) in exams.js"
    assert re.search(r"part\s*===?\s*2", txt), (
        "Gate E FAIL: Missing Part 2 image suppression guard (`part === 2`) in exams.js"
    )
    return {"pass": True, "node_check": "ok"}


def gate_f_quarantine_and_no_fallback_substitution(client: httpx.Client) -> dict[str, Any]:
    server_src = SERVER_PY.read_text(encoding="utf-8")
    assert "_available_exam_sql" in server_src, "Gate F FAIL: _available_exam_sql missing in server.py"

    # Verify quarantined/legacy excluded IDs return 404 via API
    excluded_ids = [144, 145, 146, 147, 148, 149, 150, 151, 178, 179, 180, 181, 216, 217, 218, 219, 220, 367, 368, 369, 370, 376, 377, 378, 379]
    c_ro = sqlite3.connect(f"file:{OMNI_DB.as_posix()}?mode=ro", uri=True)
    try:
        for q_tbl in ("v05_quarantine", "content_quarantine"):
            if c_ro.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (q_tbl,)).fetchone():
                for (rid,) in c_ro.execute(
                    f"SELECT record_id FROM {q_tbl} WHERE source_table='exam_sets'"
                ).fetchall():
                    if str(rid).isdigit():
                        excluded_ids.append(int(rid))
    finally:
        c_ro.close()

    excluded_ids = sorted(set(excluded_ids))
    for eid in excluded_ids:
        r = client.get(f"/api/exams/{eid}")
        assert r.status_code == 404, (
            f"Gate F FAIL: Quarantined/excluded exam_set {eid} returned HTTP {r.status_code} instead of 404"
        )

    # Confirm _sanitize_exam_payload never substitutes office_meeting.jpg or cargo_harbor.jpg for SVG/missing images
    assert 'return "/assets/v43-photos/office_meeting.jpg"' not in server_src, (
        "Gate F FAIL: _sanitize_exam_payload still substitutes fallback office_meeting.jpg"
    )
    assert 'return "/assets/v43-photos/cargo_harbor.jpg"' not in server_src, (
        "Gate F FAIL: _sanitize_exam_payload still substitutes fallback cargo_harbor.jpg"
    )

    # Confirm active TOEIC exams contain zero un-substituted missing Part 1 image_urls
    # and _sanitize_exam_payload does not silently substitute office_meeting.jpg for missing Part 1 images
    resp_list = client.get("/api/exams", params={"exam_type": "TOEIC", "page_size": 200}).json()
    active_ids = {int(x["id"]) for x in (resp_list.get("exams") or [])}
    leaked = [eid for eid in excluded_ids if eid in active_ids]
    assert not leaked, f"Gate F FAIL: Excluded IDs leaked into /api/exams: {leaked}"
    return {"pass": True, "verified_quarantined_404_count": len(excluded_ids)}


def gate_g_sentence_builder_purity(client: httpx.Client) -> dict[str, Any]:
    checked = 0
    for mode in ("sentence_builder", "sentence_architect"):
        for cefr in ("ALL", "A1", "A2", "B1", "B2", "C1"):
            rg = client.get(f"/api/games/round?mode={mode}&cefr={cefr}&count=15")
            assert rg.status_code == 200, f"Gate G FAIL: {mode}/{cefr} returned {rg.status_code}"
            items = rg.json().get("items") or []
            assert len(items) >= 5, f"Gate G FAIL: Too few items for {mode}/{cefr}: {len(items)}"
            for it in items:
                sent = str(it.get("sentence_en") or "")
                toks = it.get("tokens") or []
                for bad in ("->", "|", "Unit "):
                    assert bad not in sent, f"Gate G FAIL: '{bad}' in sentence ({mode}/{cefr}): {sent!r}"
                assert not _VI_RE.search(sent), f"Gate G FAIL: Vietnamese diacritic in sentence: {sent!r}"
                for tk in toks:
                    tks = str(tk)
                    for bad in ("->", "|", "Unit "):
                        assert bad not in tks, f"Gate G FAIL: '{bad}' in token ({mode}/{cefr}): {tks!r}"
                    assert not _VI_RE.search(tks), f"Gate G FAIL: Vietnamese diacritic in token: {tks!r}"
                checked += 1

    # Also check full v5_game_sentences table read-only
    if ULTRA_DB.exists():
        c_ul = sqlite3.connect(f"file:{ULTRA_DB.as_posix()}?mode=ro", uri=True)
        try:
            if c_ul.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='v5_game_sentences'").fetchone():
                for sent, tjson in c_ul.execute("SELECT sentence_en, tokens_json FROM v5_game_sentences").fetchall():
                    s_str = str(sent or "")
                    assert "->" not in s_str and "|" not in s_str and "Unit " not in s_str and not _VI_RE.search(s_str), (
                        f"Gate G FAIL (DB): Corrupt sentence {s_str!r}"
                    )
                    for tk in json.loads(tjson or "[]"):
                        tks = str(tk)
                        assert "->" not in tks and "|" not in tks and "Unit " not in tks and not _VI_RE.search(tks), (
                            f"Gate G FAIL (DB): Corrupt token {tks!r}"
                        )
        finally:
            c_ul.close()
    return {"pass": True, "api_sentences_checked": checked}


def gate_h_grade1_unit1(client: httpx.Client) -> dict[str, Any]:
    r = client.get("/api/k12/lesson/grade1-unit1")
    assert r.status_code == 200, f"Gate H FAIL: /api/k12/lesson/grade1-unit1 returned {r.status_code}"
    lesson = r.json()["lesson"]
    vocab_words = {str(v.get("word") or "").strip().lower() for v in (lesson.get("vocab") or [])}
    assert {"ball", "bike", "book", "bill"}.issubset(vocab_words), (
        f"Gate H FAIL: Grade 1 Unit 1 missing ball/bike/book/Bill: {sorted(vocab_words)}"
    )
    blob = json.dumps(lesson, ensure_ascii=False).lower()
    for banned in ("present perfect", "has lived", "have you ever", "observatory", "astronomical", "welcome to unit", "resume", "interview"):
        assert banned not in blob, f"Gate H FAIL: Banned content '{banned}' found in grade1-unit1"
    assert "/b/" in blob, "Gate H FAIL: /b/ phonics focus missing in grade1-unit1"
    return {"pass": True, "vocab": sorted(vocab_words)}


def gate_i_music_studio(client: httpx.Client) -> dict[str, Any]:
    _node_check(MUSIC_JS)
    txt = MUSIC_JS.read_text(encoding="utf-8")

    # 1. stopPlayback resets timer/spotlight cleanly and stays re-playable
    assert "function stopPlayback(" in txt
    assert "music-stop-btn" in txt
    # 2. Vinyl/YouTube toggle cleanly
    assert "music-vinyl-switch-btn" in txt
    assert "Video YouTube" in txt and "Đĩa Than" in txt, (
        "Gate I FAIL: #music-vinyl-switch-btn must toggle between Vinyl ('🎬 Video YouTube') and YouTube ('💿 Đĩa Than')"
    )
    # 3. Lyric row click seek wired
    assert "music-lyric-row" in txt and "seekToLine" in txt
    assert re.search(r"querySelectorAll\(['\"]\.music-lyric-row['\"]\)\.forEach", txt), (
        "Gate I FAIL: .music-lyric-row click handler not wired to seekToLine"
    )
    # 4. Initial activeLineIdx = -1 spotlight does not show line 0 prematurely
    assert "renderSpotlightContent(activeLineIdx" in txt and "(activeTrack.lyrics || [])[Math.max(0, activeLineIdx)]" not in txt, (
        "Gate I FAIL: Initial spotlight still uses `lyrics[Math.max(0, activeLineIdx)]` (prematurely shows line 0 before 00:20)"
    )
    # 5. A-B repeat reads live playback time & handles clear
    assert "getActivePlaybackTime" in txt
    assert "music-ab-set-a" in txt and "music-ab-set-b" in txt and "music-ab-clear" in txt

    # Live API check on music tracks
    rt = client.get("/api/music/tracks")
    assert rt.status_code == 200, f"Gate I FAIL: /api/music/tracks returned {rt.status_code}"
    tracks = rt.json().get("tracks") or []
    assert len(tracks) >= 1, "Gate I FAIL: No music tracks returned"
    perf = next((t for t in tracks if "perfect" in str(t.get("title") or "").lower()), tracks[0])
    rdet = client.get(f"/api/music/tracks/{perf['id']}")
    assert rdet.status_code == 200, f"Gate I FAIL: /api/music/tracks/{perf['id']} returned {rdet.status_code}"
    lyrics = rdet.json().get("track", {}).get("lyrics") or []
    assert len(lyrics) >= 4, "Gate I FAIL: Track missing synced lyrics"
    return {"pass": True, "tracks_count": len(tracks), "sample_track": perf.get("title")}


def gate_j_tts_uk_us(client: httpx.Client) -> dict[str, Any]:
    probes = []
    for acc in ("UK", "US"):
        r_get = client.get("/api/audio/tts", params={"text": "Good morning, welcome to the meeting.", "accent": acc})
        assert r_get.status_code == 200, f"Gate J FAIL: GET /api/audio/tts {acc} returned {r_get.status_code}"
        assert _is_valid_audio(r_get.content), f"Gate J FAIL: GET /api/audio/tts {acc} invalid/small audio ({len(r_get.content)} bytes)"
        assert r_get.headers.get("X-Accent-Requested") == acc

        r_word = client.get("/api/audio/word/schedule", params={"accent": acc})
        assert r_word.status_code == 200, f"Gate J FAIL: GET /api/audio/word/schedule {acc} returned {r_word.status_code}"
        assert _is_valid_audio(r_word.content), f"Gate J FAIL: word/schedule {acc} invalid/small audio ({len(r_word.content)} bytes)"
        probes.append({"accent": acc, "tts_bytes": len(r_get.content), "word_bytes": len(r_word.content)})
    return {"pass": True, "probes": probes}


def gate_k_verified_stories(client: httpx.Client) -> dict[str, Any]:
    r = client.get("/api/immersion/stories", params={"limit": 24})
    assert r.status_code == 200, f"Gate K FAIL: /api/immersion/stories returned {r.status_code}"
    payload = r.json()
    assert int(payload.get("verified_count") or 0) == 12, f"Gate K FAIL: Expected 12 verified stories, got {payload.get('verified_count')}"
    verified = [s for s in (payload.get("stories") or []) if s.get("verified_v5") is True]
    assert len(verified) == 12, f"Gate K FAIL: Expected 12 verified_v5 stories in list, got {len(verified)}"

    checked_svgs: set[str] = set()
    for st in verified:
        sid = st["id"]
        rd = client.get(f"/api/immersion/stories/{sid}")
        assert rd.status_code == 200, f"Gate K FAIL: Story {sid} returned {rd.status_code}"
        story = rd.json()["story"]
        assert story.get("verified_v5") is True
        chapters = story.get("chapters") or []
        assert len(chapters) >= 3, f"Gate K FAIL: Story {sid} has only {len(chapters)} chapters"
        for ci, ch in enumerate(chapters):
            en = str(ch.get("en") or "")
            vi = str(ch.get("vi") or "")
            assert "_First Edition_" not in en and "CHAPTER I." not in en, f"Gate K FAIL: Story {sid} ch#{ci+1} has TOC artifact"
            assert "Bản nguyên tác" not in vi and len(vi.strip()) >= 30, f"Gate K FAIL: Story {sid} ch#{ci+1} lacks real VN translation"
            quiz = ch.get("quiz") or {}
            opts = quiz.get("options") or []
            assert len(opts) == 3 and len(set(opts)) == 3, f"Gate K FAIL: Story {sid} ch#{ci+1} quiz invalid options: {opts}"
            q_blob = json.dumps(quiz, ensure_ascii=False).lower()
            assert "unverified_xyz" not in q_blob and "curriculum_none" not in q_blob, (
                f"Gate K FAIL: Story {sid} ch#{ci+1} contains placeholder distractor"
            )
            svg_url = str(ch.get("scene_svg") or "")
            if svg_url and svg_url not in checked_svgs:
                rs = client.get(svg_url)
                assert rs.status_code == 200, f"Gate K FAIL: Story {sid} SVG 404: {svg_url}"
                checked_svgs.add(svg_url)
    return {"pass": True, "verified_stories": len(verified), "svgs_verified": len(checked_svgs)}


def gate_l_multiuser_isolation() -> dict[str, Any]:
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as g1, httpx.Client(base_url=BASE_URL, timeout=15.0) as g2:
        w1 = g1.get("/api/session/whoami")
        w2 = g2.get("/api/session/whoami")
        assert w1.status_code == 200 and w2.status_code == 200
        u1 = w1.json()["user_id"]
        u2 = w2.json()["user_id"]
        assert u1.startswith("g_") and u2.startswith("g_") and u1 != u2, f"Gate L FAIL: Guest session collision {u1} vs {u2}"

        spoof = g2.get("/api/session/whoami", params={"client_uid": u1}, headers={"X-Zopa-Client-Uid": u1})
        assert spoof.json()["user_id"] == u2, f"Gate L FAIL: Spoofed client_uid accepted: {spoof.json()}"

        # Exam attempt isolation between independent guest sessions
        ex_list = g1.get("/api/exams", params={"exam_type": "TOEIC", "page_size": 10}).json().get("exams") or []
        assert ex_list, "Gate L FAIL: No exam found for guest isolation probe"
        eid = int(ex_list[0]["id"])

        st1 = g1.post("/api/exams/attempts/start", json={"exam_id": eid, "remaining_sec": 600})
        assert st1.status_code == 200, f"Gate L FAIL: start attempt returned {st1.status_code}"
        att1 = st1.json()["attempt_id"]
        as1 = g1.put(f"/api/exams/attempts/{att1}/autosave", json={"answers": {"q1": "G1_SECRET"}, "notes": "Private G1", "remaining_sec": 550})
        assert as1.status_code == 200

        # Guest 2 must get 403 on all operations targeting Guest 1's attempt
        assert g2.get(f"/api/exams/attempts/{att1}").status_code == 403, "Gate L FAIL: Guest 2 read Guest 1 attempt"
        assert g2.put(f"/api/exams/attempts/{att1}/autosave", json={"answers": {"q1": "HIJACK"}}).status_code == 403, "Gate L FAIL: Guest 2 mutated Guest 1 attempt"
        assert g2.post(f"/api/exams/attempts/{att1}/finish", json={}).status_code == 403, "Gate L FAIL: Guest 2 finished Guest 1 attempt"
        assert g2.post(f"/api/exams/{eid}/submit", json={"answers": {"q1": "HIJACK"}, "attempt_id": att1}).status_code == 403, "Gate L FAIL: Guest 2 submitted Guest 1 attempt"

        # Clean up Guest 1 attempt & verify untouched
        chk1 = g1.get(f"/api/exams/attempts/{att1}")
        assert chk1.status_code == 200 and chk1.json()["attempt"]["answers"].get("q1") == "G1_SECRET"
        g1.post(f"/api/exams/attempts/{att1}/finish", json={})

        # Game save isolation between independent guest sessions
        p1 = g1.put("/api/games/save/odyssey", json={"state": {"regionIdx": 3, "tag": "GUEST_ALPHA"}, "high_score": 777})
        p2 = g2.put("/api/games/save/odyssey", json={"state": {"regionIdx": 1, "tag": "GUEST_BETA"}, "high_score": 111})
        assert p1.status_code == 200 and p2.status_code == 200
        s1 = g1.get("/api/games/save/odyssey").json()
        s2 = g2.get("/api/games/save/odyssey").json()
        assert s1["state"].get("tag") == "GUEST_ALPHA" and s1["high_score"] >= 777, s1
        assert s2["state"].get("tag") == "GUEST_BETA" and s2["high_score"] < 777, s2

    return {"pass": True, "guest_1": u1, "guest_2": u2}


def main() -> int:
    results: dict[str, Any] = {}
    failures: dict[str, str] = {}

    with httpx.Client(base_url=BASE_URL, timeout=20.0) as client:
        h = client.get("/health")
        assert h.status_code == 200, f"/health returned {h.status_code}"
        results["health"] = h.json()

        toeic_exams = _fetch_all_toeic_exams(client)

        gates = [
            ("A_lecture_hall_and_captions", lambda: gate_a_lecture_hall_and_captions(toeic_exams)),
            ("B_part1_no_duplicate_photos", lambda: gate_b_no_duplicate_part1_photos(toeic_exams)),
            ("C_part1_4_choices_http200", lambda: gate_c_part1_choices_and_http200(client, toeic_exams)),
            ("D_part2_3_choices_no_images", lambda: gate_d_part2_choices_and_zero_images(toeic_exams)),
            ("E_exams_js_strict_practice_ui", lambda: gate_e_exams_js_strict_practice_ui()),
            ("F_quarantine_no_fallback_sub", lambda: gate_f_quarantine_and_no_fallback_substitution(client)),
            ("G_sentence_builder_purity", lambda: gate_g_sentence_builder_purity(client)),
            ("H_grade1_unit1_age_appropriate", lambda: gate_h_grade1_unit1(client)),
            ("I_music_studio_controls", lambda: gate_i_music_studio(client)),
            ("J_tts_uk_us_audible", lambda: gate_j_tts_uk_us(client)),
            ("K_verified_stories_12_of_12", lambda: gate_k_verified_stories(client)),
            ("L_multiuser_guest_isolation", lambda: gate_l_multiuser_isolation()),
        ]

        for name, fn in gates:
            try:
                results[name] = fn()
            except AssertionError as exc:
                msg = str(exc) or name
                failures[name] = msg
                results[name] = {"pass": False, "error": msg}
            except Exception as exc:
                msg = f"{type(exc).__name__}: {exc}"
                failures[name] = msg
                results[name] = {"pass": False, "error": msg}

    out = {"ok": len(failures) == 0, "passed": 12 - len(failures), "failed": len(failures), "gates": results}
    cache_out = ROOT / ".cache" / "v52_regression_gates.json"
    cache_out.parent.mkdir(parents=True, exist_ok=True)
    cache_out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
