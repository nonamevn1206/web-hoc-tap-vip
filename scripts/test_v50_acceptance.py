"""
Zopalish V5.0 — Comprehensive Owner Acceptance & Regression Test Suite.

Runs live HTTP probes against `http://127.0.0.1:8089` plus static integrity checks.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
import httpx

BASE = "http://127.0.0.1:8089"
ROOT = Path(r"E:\Zopalish_ULTRA")

_VI_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    r"ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)


def main() -> None:
    report: dict[str, dict[str, object]] = {}

    with httpx.Client(base_url=BASE, timeout=15.0) as c:
        # 1. Health & Storage Status
        r = c.get("/health")
        assert r.status_code == 200, f"/health {r.status_code}"
        h = r.json()
        assert str(h.get("build_id") or "").startswith(("V5.0-", "V5.2-", "V5.3-", "V5.6-", "FINAL-", "AURORA-", "OVERHAUL-", "LIQUID-GLASS-")), f"Bad build_id: {h}"
        assert h.get("monetization_enabled") is False, f"Monetization flag must be false: {h}"

        # Unauthenticated access to admin infrastructure diagnostics MUST be denied (401/403)
        rs = c.get("/api/system/storage-status")
        assert rs.status_code in (401, 403), f"Expected 401/403 on /api/system/storage-status for anon, got {rs.status_code}"
        report["health_and_storage"] = {"pass": True, "build_id": h["build_id"], "storage_rbac_blocked": rs.status_code}

        # 2. Pure English Sentence Builder / Architect across all CEFR levels
        checked_sentences = 0
        for mode in ("sentence_builder", "sentence_architect"):
            for cefr in ("ALL", "A1", "A2", "B1", "B2", "C1"):
                rg = c.get(f"/api/games/round?mode={mode}&cefr={cefr}&count=10")
                assert rg.status_code == 200, f"{mode}/{cefr}: {rg.status_code}"
                items = rg.json().get("items") or []
                assert len(items) >= 5, f"Too few items for {mode}/{cefr}"
                for it in items:
                    sent = str(it.get("sentence_en") or "")
                    toks = it.get("tokens") or []
                    assert "->" not in sent and "|" not in sent and "Unit " not in sent, f"Corrupt sentence: {sent}"
                    assert not _VI_RE.search(sent), f"Vietnamese char leaked into English sentence: {sent}"
                    for tk in toks:
                        assert not _VI_RE.search(str(tk)) and "->" not in str(tk), f"Corrupt token: {tk}"
                    checked_sentences += 1
        report["sentence_builder_purity"] = {"pass": True, "sentences_verified": checked_sentences}

        # 3. Game World Data & Sentences
        rwd = c.get("/api/games/world-data")
        assert rwd.status_code == 200
        wd = rwd.json()
        assert len(wd.get("quests") or []) == 4, wd
        assert len(wd.get("life_scenarios") or []) >= 4, wd
        assert int(wd.get("sentences_count") or 0) >= 120, wd
        for q in wd["quests"]:
            assert c.get(q["bg_asset"]).status_code == 200, f"Missing SVG {q['bg_asset']}"
            assert c.get(q["boss_asset"]).status_code == 200, f"Missing SVG {q['boss_asset']}"
        report["game_world_data"] = {"pass": True, "quests": 4, "scenarios": len(wd["life_scenarios"]), "sentences": wd["sentences_count"]}

        # 4. Illustrated Stories API (TOC-free, real VN, real quizzes)
        rst = c.get("/api/immersion/stories?limit=24")
        assert rst.status_code == 200
        st_payload = rst.json()
        assert int(st_payload.get("verified_count") or 0) == 12, st_payload
        rsd = c.get("/api/immersion/stories/10001")
        assert rsd.status_code == 200
        story = rsd.json()["story"]
        assert story.get("verified_v5") is True
        chapters = story.get("chapters") or []
        assert len(chapters) >= 3
        for ch in chapters:
            assert "_First Edition_" not in ch["en"] and "CHAPTER I." not in ch["en"]
            assert "Bản nguyên tác" not in ch["vi"] and len(ch["vi"]) >= 40
            assert len(ch["quiz"]["options"]) == 3
            assert c.get(ch["scene_svg"]).status_code == 200, f"Missing story SVG {ch['scene_svg']}"
        report["illustrated_stories"] = {"pass": True, "verified_stories": 12, "sample_chapters": len(chapters)}

        # 5. TOEIC Part 1 Real Photos & Zero "Official" Claims
        for eid in (15, 214):
            re1 = c.get(f"/api/exams/{eid}")
            assert re1.status_code == 200, f"/api/exams/{eid} {re1.status_code}"
            raw_txt = json.dumps(re1.json(), ensure_ascii=False)
            assert "svg+xml" not in raw_txt, f"SVG placeholder found in exam {eid}"
            assert "Office Lobby" not in raw_txt and "office lobby" not in raw_txt.lower(), f"Office Lobby text found in exam {eid}"
            assert not re.search(r"\bOfficial\s+(TOEIC|IELTS|Cambridge|Aptis)\b", raw_txt, re.I), f"Official label found in exam {eid}"
            qs = re1.json()["exam"].get("questions") or []
            p1_urls = [q.get("image_url") for q in qs if str(q.get("image_url") or "").startswith("/assets/v43-photos/")]
            assert len(p1_urls) >= 1, f"Expected CC0 photo URLs in exam {eid}"
            for purl in p1_urls[:3]:
                assert c.get(purl).status_code == 200, f"Photo asset 404: {purl}"
        report["toeic_part1_photos"] = {"pass": True, "verified_exams": [15, 214]}

    # 6. Per-User Save Isolation Test across 2 independent guest sessions
    with httpx.Client(base_url=BASE, timeout=15.0) as u1, httpx.Client(base_url=BASE, timeout=15.0) as u2:
        p1 = u1.put("/api/games/save/odyssey", json={"state": {"regionIdx": 2, "tag": "USER_ALPHA"}, "high_score": 450})
        p2 = u2.put("/api/games/save/odyssey", json={"state": {"regionIdx": 0, "tag": "USER_BETA"}, "high_score": 120})
        assert p1.status_code == 200 and p2.status_code == 200
        g1 = u1.get("/api/games/save/odyssey").json()
        g2 = u2.get("/api/games/save/odyssey").json()
        assert g1["state"].get("tag") == "USER_ALPHA" and g1["high_score"] >= 450, g1
        assert g2["state"].get("tag") == "USER_BETA" and g2["high_score"] < 450, g2
        report["game_save_isolation"] = {"pass": True, "u1_score": g1["high_score"], "u2_score": g2["high_score"]}

    # 7. UI & Static Asset Gates
    idx_html = (ROOT / "web_portal" / "index.html").read_text(encoding="utf-8")
    for grp in ("Học tập cá nhân", "Học viện Tiếng Anh", "Trung tâm Khảo thí", "Nhập vai &amp; Game World", "Trợ lý cá nhân"):
        assert grp in idx_html, f"Missing sidebar group: {grp}"
    assert 'id="ipa-studio-section"' not in idx_html, "Duplicate #ipa-studio-section still present!"
    assert 'id="view-games"' in idx_html, "Missing #view-games"
    imm_js = (ROOT / "web_portal" / "js" / "immersion.js").read_text(encoding="utf-8")
    assert "unverified_xyz" not in imm_js and "curriculum_none" not in imm_js, "Internal quiz distractor tokens still in immersion.js"
    report["ui_and_static_gates"] = {"pass": True}

    print(json.dumps({"ok": True, "suite": "test_v50_acceptance", "checks": report}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
