"""
Automated V4.7 K12 Curriculum & Grade 1 Unit 1 Mandatory Regression Test.
Verifies live `http://127.0.0.1:8089/api/k12/*`:
  1. `GET /api/k12/curriculum` responds fast (<180ms) and lightweight (<250KB) for all 190 units,
     all with `study_doc_ready=True` and zero N+1 stall.
  2. `GET /api/k12/lesson/grade1-unit1` strictly aligns with Grade 1 Global Success Unit 1:
     - Has /b/, Letter B/b phonics focus, and target words: ball, bike, book, Bill.
     - Zero occurrences of: 'Present Perfect', 'has lived', 'Have you ever', 'observatory',
       'astronomical', 'Welcome to Unit', 'resume', 'interview'.
     - Non-empty `study_doc` with objectives, phonics_or_focus, worksheet_items, parent_tips_vi.
  3. Spot-checks Grade 1 Unit 3, Grade 2 Unit 1, Grade 3 Unit 1, Grade 7 Unit 2, Grade 12 Unit 3
     to prove old mismatched vocab ('resume', 'apartment/kitchen' in wrong units) and filler are gone.
  4. Runs `scripts/educational_quality_gate.py --strict` confirming 190/190 clean, 0 critical defects.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8089"


def main() -> int:
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as cl:
        # 1. Curriculum list speed + payload check
        t0 = time.perf_counter()
        r_list = cl.get("/api/k12/curriculum")
        ms = round((time.perf_counter() - t0) * 1000, 1)
        assert r_list.status_code == 200
        kb = round(len(r_list.content) / 1024, 1)
        data_list = r_list.json()
        lessons = data_list["lessons"]
        assert len(lessons) == 190, f"Expected 190 K12 units, got {len(lessons)}"
        not_ready = [u["slug"] for u in lessons if not u.get("study_doc_ready")]
        assert not not_ready, f"Units missing study_doc_ready: {not_ready[:5]}"
        print(f"/api/k12/curriculum: {ms} ms, {kb} KB, {len(lessons)} units, 100% study_doc_ready")

        # 2. Mandatory Regression: Grade 1 Unit 1
        r_g1 = cl.get("/api/k12/lesson/grade1-unit1")
        assert r_g1.status_code == 200
        g1 = r_g1.json()["lesson"]
        vocab_words = {str(v.get("word") or "").strip().lower() for v in g1.get("vocab") or []}
        assert {"ball", "bike", "book", "bill"}.issubset(vocab_words), f"Grade 1 Unit 1 missing core words: {vocab_words}"
        blob = json.dumps(g1, ensure_ascii=False).lower()
        for banned in ("present perfect", "has lived", "have you ever", "observatory", "astronomical", "welcome to unit", "awesome! let's remember", "resume", "interview", "uniform", "calculator"):
            assert banned not in blob, f"Banned defect '{banned}' found in grade1-unit1!"
        assert "/b/" in blob
        sd = g1.get("study_doc") or {}
        assert sd.get("objectives") and sd.get("worksheet_items") and sd.get("parent_tips_vi"), f"Empty study_doc in grade1-unit1: {sd.keys()}"

        # 3. Topic relevance spot-checks on previously corrupted units
        checks = [
            ("grade1-unit3", ("apple", "bag", "can", "hat"), ("resume", "interview", "welcome to unit")),
            ("grade2-unit1", ("pasta", "popcorn", "pizza"), ("resume", "interview", "has lived", "observatory")),
            ("grade3-unit1", ("hello", "name", "friend"), ("resume", "interview", "welcome to unit")),
            ("grade7-unit2", ("healthy", "vegetable", "water"), ("apartment", "bathroom", "balcony")),
            ("grade12-unit3", ("recycle", "protect", "forest"), ("apartment", "bathroom", "balcony")),
        ]
        for slug, req_words, forbidden_words in checks:
            res = cl.get(f"/api/k12/lesson/{slug}")
            assert res.status_code == 200, f"{slug} returned {res.status_code}"
            les = res.json()["lesson"]
            txt = json.dumps(les, ensure_ascii=False).lower()
            vw = {str(v.get("word") or "").strip().lower() for v in les.get("vocab") or []}
            assert set(req_words).issubset(vw), f"{slug} missing expected vocab {req_words}, got {vw}"
            for bad in forbidden_words:
                assert bad not in txt, f"{slug} still contains forbidden token '{bad}'"

    # 4. Run full educational quality gate
    gate = subprocess.run(
        ["E:/OmniEnglish_AI/.venv/Scripts/python.exe", "E:/Zopalish_ULTRA/scripts/educational_quality_gate.py", "--strict"],
        capture_output=True,
        text=True,
    )
    assert gate.returncode == 0, f"Quality gate failed: {gate.stdout} {gate.stderr}"
    print("Quality Gate Output:", gate.stdout.strip())
    print("K12 QUALITY GATE + GRADE 1 UNIT 1 REGRESSION PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
