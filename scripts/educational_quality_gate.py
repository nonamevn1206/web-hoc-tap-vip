"""
Educational Quality Gate for Zopalish K12 Curriculum (Preschool -> Grade 12).
Checks both `data/omni_english.db` (`k12_units`) and `data/ultra_curriculum.sqlite` (`k12_verified_units` overlay),
detects level-inappropriate grammar (e.g., Present Perfect / observatory in Grade 0-2), generic boilerplate,
empty Topic Resources (`study_doc`), duplicate quiz options, and writes:
  - `E:/Zopalish_ULTRA/docs/CURRICULUM_QUALITY_REPORT.md`
  - `E:/Zopalish_ULTRA/.cache/v47_curriculum_audit.json`
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("E:/Zopalish_ULTRA")
OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
ULTRA_DB = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
REPORT_MD = PROJECT_ROOT / "docs" / "CURRICULUM_QUALITY_REPORT.md"
AUDIT_JSON = PROJECT_ROOT / ".cache" / "v47_curriculum_audit.json"


def _load_effective_units() -> list[dict[str, Any]]:
    c_ro = sqlite3.connect(f"file:{OMNI_DB.as_posix()}?mode=ro", uri=True)
    c_ro.row_factory = sqlite3.Row

    # Load verified overlay if present
    overlay: dict[str, dict[str, Any]] = {}
    if ULTRA_DB.exists():
        c_ul = sqlite3.connect(f"file:{ULTRA_DB.as_posix()}?mode=ro", uri=True)
        c_ul.row_factory = sqlite3.Row
        has_tbl = c_ul.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='k12_verified_units'"
        ).fetchone()
        if has_tbl:
            for r in c_ul.execute("SELECT * FROM k12_verified_units").fetchall():
                d = dict(r)
                d["_source"] = "ultra_verified_overlay"
                overlay[d["slug"]] = d
        c_ul.close()

    rows = c_ro.execute("SELECT * FROM k12_units ORDER BY grade_num ASC, unit_num ASC").fetchall()
    units: list[dict[str, Any]] = []
    for r in rows:
        slug = r["slug"]
        if slug in overlay:
            ov = overlay[slug]
            units.append(
                {
                    "slug": slug,
                    "grade_num": int(ov["grade_num"]),
                    "grade_label": ov["grade_label"],
                    "unit_num": int(ov["unit_num"]),
                    "stage": ov["stage"],
                    "title": ov["title"],
                    "title_vi": ov["title_vi"],
                    "cefr": ov["cefr"],
                    "review_state": ov.get("review_state", "published"),
                    "sections": json.loads(ov.get("sections_json") or "{}"),
                    "reading": json.loads(ov.get("reading_json") or "{}"),
                    "listening": json.loads(ov.get("listening_json") or "{}"),
                    "speaking": json.loads(ov.get("speaking_json") or "{}"),
                    "vocab": json.loads(ov.get("vocab_json") or "[]"),
                    "grammar": json.loads(ov.get("grammar_json") or "[]"),
                    "quiz": json.loads(ov.get("quiz_json") or "[]"),
                    "_source": "k12_verified_units",
                }
            )
            continue

        uid = r["id"]
        vrows = [dict(x) for x in c_ro.execute("SELECT * FROM k12_vocab_items WHERE unit_id = ?", (uid,)).fetchall()]
        grows = [dict(x) for x in c_ro.execute("SELECT * FROM k12_grammar_lessons WHERE unit_id = ?", (uid,)).fetchall()]
        qrows = [dict(x) for x in c_ro.execute("SELECT * FROM k12_questions WHERE unit_id = ?", (uid,)).fetchall()]
        units.append(
            {
                "slug": slug,
                "grade_num": int(r["grade_num"]),
                "grade_label": r["grade_label"],
                "unit_num": int(r["unit_num"]),
                "stage": r["stage"],
                "title": r["title"],
                "title_vi": r["title_vi"],
                "cefr": r["cefr"],
                "review_state": "legacy",
                "sections": json.loads(r["sections_json"] or "{}"),
                "reading": json.loads(r["reading_json"] or "{}"),
                "listening": json.loads(r["listening_json"] or "{}"),
                "speaking": json.loads(r["speaking_json"] or "{}"),
                "vocab": vrows,
                "grammar": grows,
                "quiz": [
                    {**qr, "options": json.loads(qr.get("options_json") or "[]")}
                    for qr in qrows
                ],
                "_source": "omni_legacy",
            }
        )
    c_ro.close()
    return units


def audit_unit(u: dict[str, Any]) -> list[dict[str, str]]:
    defects: list[dict[str, str]] = []
    gnum = u["grade_num"]
    reading_text = str((u.get("reading") or {}).get("text") or "")
    dial = (u.get("listening") or {}).get("dialogue") or []
    dial_text = " ".join(str(x.get("text") or "") for x in dial if isinstance(x, dict))
    grammar_titles = " ".join(str(g.get("title") or "") + " " + str(g.get("formula") or "") for g in (u.get("grammar") or []))
    all_text = f"{reading_text} {dial_text} {grammar_titles}".lower()

    # Rule 1: Generic boilerplate reading or dialogue
    if "welcome to unit " in reading_text.lower() or "in this lesson for grade" in reading_text.lower():
        defects.append({"code": "GENERIC_TEMPLATE_READING", "severity": "critical", "detail": "Reading uses generic 'Welcome to Unit' filler."})
    if "awesome! let's remember:" in dial_text.lower():
        defects.append({"code": "GENERIC_DIALOGUE_TEMPLATE", "severity": "critical", "detail": "Dialogue uses robotic 'Awesome! Let's remember:' boilerplate."})

    # Rule 2: Level-inappropriate grammar / C1 vocabulary in Preschool - Grade 4
    if gnum <= 4:
        banned = ["present perfect", "has lived", "have lived", "have you ever", "observatory", "astronomical", "passive voice", "conditional type"]
        for tok in banned:
            if tok in all_text:
                defects.append({"code": "AGE_LEVEL_MISMATCH", "severity": "critical", "detail": f"Grade {gnum} contains advanced/off-topic '{tok}'."})

    # Rule 3: Grade 0-2 must NOT force long multi-paragraph academic essays (>100 words)
    if gnum <= 2 and len(reading_text.split()) > 105:
        defects.append({"code": "READING_TOO_LONG_FOR_GRADE", "severity": "major", "detail": f"Grade {gnum} reading has {len(reading_text.split())} words (target short chant/mini-story <=100w)."})

    # Rule 4: Grade 1 Unit 1 specific mandatory regression check
    if u["slug"] == "grade1-unit1":
        vocab_words = {str(v.get("word") or "").strip().lower() for v in (u.get("vocab") or [])}
        if not {"ball", "bike", "book", "bill"}.issubset(vocab_words):
            defects.append({"code": "G1U1_VOCAB_MISMATCH", "severity": "critical", "detail": f"Grade 1 Unit 1 missing core Global Success vocab ball/bike/book/Bill (found {sorted(vocab_words)})."})

    # Rule 5: Topic Resources (`study_doc`) non-empty & structured
    study_doc = (u.get("sections") or {}).get("study_doc") or {}
    if not isinstance(study_doc, dict) or not study_doc.get("objectives") or not study_doc.get("summary_vi"):
        defects.append({"code": "EMPTY_TOPIC_RESOURCES", "severity": "critical", "detail": "Topic Resources tab (study_doc) is empty or missing objectives/summary."})

    # Rule 6: Vocab & Quiz integrity
    if len(u.get("vocab") or []) < 4:
        defects.append({"code": "INSUFFICIENT_VOCAB", "severity": "critical", "detail": f"Only {len(u.get('vocab') or [])} vocabulary items."})
    quizzes = u.get("quiz") or []
    if len(quizzes) < 3:
        defects.append({"code": "INSUFFICIENT_QUIZ", "severity": "major", "detail": f"Only {len(quizzes)} practice questions."})
    for idx, q in enumerate(quizzes):
        opts = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
        if opts and len(set(opts)) < len(opts):
            defects.append({"code": "DUPLICATE_QUIZ_OPTIONS", "severity": "major", "detail": f"Quiz #{idx+1} has duplicate options."})

    # Rule 7: Phonics Sound-Letter integrity for Grade 1-2 units referencing a target letter
    if gnum in (1, 2):
        m_ph = re.search(r"(?:Letter|Âm|Sound)\s+([A-Za-z])\b", str(u.get("title") or ""))
        if m_ph:
            target_ch = m_ph.group(1).lower()
            vocab_words = [str(v.get("word") or "").strip().lower() for v in (u.get("vocab") or [])]
            matches = [w for w in vocab_words if target_ch in w]
            if len(matches) < 2:
                defects.append({"code": "PHONICS_LETTER_MISMATCH", "severity": "critical", "detail": f"Phonics unit targets '{target_ch.upper()}' but only {len(matches)} vocab words match."})

    return defects


def run_audit() -> dict[str, Any]:
    units = _load_effective_units()
    results = []
    crit_units = 0
    clean_units = 0
    by_grade: dict[int, dict[str, int]] = {}
    code_counts: dict[str, int] = {}

    for u in units:
        defects = audit_unit(u)
        has_crit = any(d["severity"] == "critical" for d in defects)
        if has_crit:
            crit_units += 1
        elif not defects:
            clean_units += 1
        g = u["grade_num"]
        gs = by_grade.setdefault(g, {"total": 0, "clean": 0, "critical": 0, "overlay": 0, "legacy": 0})
        gs["total"] += 1
        if has_crit:
            gs["critical"] += 1
        elif not defects:
            gs["clean"] += 1
        if u["_source"] == "k12_verified_units":
            gs["overlay"] += 1
        else:
            gs["legacy"] += 1
        for d in defects:
            code_counts[d["code"]] = code_counts.get(d["code"], 0) + 1
        results.append({
            "slug": u["slug"],
            "grade_num": g,
            "title": u["title"],
            "source": u["_source"],
            "review_state": u["review_state"],
            "defect_count": len(defects),
            "critical_count": sum(1 for d in defects if d["severity"] == "critical"),
            "defects": defects,
        })

    # V5.0 Cross-module checks: Grammar Modules + Game Sentences + Verified Stories
    c_omni = sqlite3.connect(f"file:{OMNI_DB.as_posix()}?mode=ro", uri=True)
    empty_grammar = int(c_omni.execute(
        "SELECT COUNT(*) FROM grammar_modules WHERE length(coalesce(explanation_vi,'')) < 20 OR length(coalesce(traps_vi,'')) < 10"
    ).fetchone()[0])
    total_grammar = int(c_omni.execute("SELECT COUNT(*) FROM grammar_modules").fetchone()[0])
    c_omni.close()

    game_sent_total, game_sent_bad = 0, 0
    story_total, story_bad = 0, 0
    if ULTRA_DB.exists():
        c_ul = sqlite3.connect(f"file:{ULTRA_DB.as_posix()}?mode=ro", uri=True)
        c_ul.row_factory = sqlite3.Row
        if c_ul.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='v5_game_sentences'").fetchone():
            for r in c_ul.execute("SELECT sentence_en, tokens_json FROM v5_game_sentences").fetchall():
                game_sent_total += 1
                toks = json.loads(r["tokens_json"] or "[]")
                if "->" in r["sentence_en"] or "|" in r["sentence_en"] or not all(re.match(r"^[A-Za-z0-9'’\-.,!?;:]+$", str(t)) for t in toks):
                    game_sent_bad += 1
        if c_ul.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='v5_verified_stories'").fetchone():
            for r in c_ul.execute("SELECT chapters_json FROM v5_verified_stories").fetchall():
                story_total += 1
                txt = str(r["chapters_json"] or "")
                if "_First Edition_" in txt or "CHAPTER I." in txt or "unverified_xyz" in txt or "curriculum_none" in txt or "Bản nguyên tác" in txt:
                    story_bad += 1
        c_ul.close()

    v5_gates = {
        "grammar_modules_total": total_grammar,
        "grammar_modules_empty": empty_grammar,
        "v5_game_sentences_total": game_sent_total,
        "v5_game_sentences_bad": game_sent_bad,
        "v5_verified_stories_total": story_total,
        "v5_verified_stories_bad": story_bad,
    }

    summary = {
        "total_units": len(units),
        "clean_units": clean_units,
        "critical_defect_units": crit_units,
        "code_counts": code_counts,
        "by_grade": by_grade,
        "v5_gates": v5_gates,
        "sample_defects": [r for r in results if r["critical_count"] > 0][:15],
    }

    AUDIT_JSON.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_JSON.write_text(json.dumps({"summary": summary, "units": results}, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write human-readable markdown report
    lines = [
        "# ZOPALISH CURRICULUM QUALITY REPORT (Educational Quality Gate)",
        "",
        f"- **Total K12 Units Audited:** {summary['total_units']}",
        f"- **Clean / Verified Passing Units:** {summary['clean_units']}",
        f"- **Units with Critical Defects:** {summary['critical_defect_units']}",
        "",
        "## Defect Breakdown by Rule Code",
        "",
        "| Rule Code | Count |",
        "|---|---|",
    ]
    for k, v in sorted(code_counts.items()):
        lines.append(f"| `{k}` | {v} |")
    if not code_counts:
        lines.append("| `NONE` | 0 |")

    lines.extend([
        "",
        "## Coverage by Grade",
        "",
        "| Grade | Total | Clean | Critical Defects | Verified Overlay | Legacy Raw |",
        "|---:|---:|---:|---:|---:|---:|",
    ])
    for g in sorted(by_grade):
        gs = by_grade[g]
        g_name = "Preschool" if g == 0 else f"Grade {g}"
        lines.append(f"| {g_name} | {gs['total']} | {gs['clean']} | {gs['critical']} | {gs['overlay']} | {gs['legacy']} |")

    lines.extend([
        "",
        "## V5.0 Cross-Module Integrity Gates",
        "",
        f"- **Grammar Modules:** {v5_gates['grammar_modules_total']} total, {v5_gates['grammar_modules_empty']} empty explanations/traps",
        f"- **Verified Game Sentences:** {v5_gates['v5_game_sentences_total']} total, {v5_gates['v5_game_sentences_bad']} mixed/corrupted",
        f"- **Verified Stories:** {v5_gates['v5_verified_stories_total']} total, {v5_gates['v5_verified_stories_bad']} defective",
    ])

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = run_audit()
    vg = s["v5_gates"]
    print(json.dumps({"total": s["total_units"], "clean": s["clean_units"], "critical": s["critical_defect_units"], "codes": s["code_counts"], "v5_gates": vg}, ensure_ascii=False))
    strict_fail = s["critical_defect_units"] > 0 or vg["grammar_modules_empty"] > 0 or vg["v5_game_sentences_bad"] > 0 or vg["v5_verified_stories_bad"] > 0
    sys.exit(1 if "--strict" in sys.argv and strict_fail else 0)
