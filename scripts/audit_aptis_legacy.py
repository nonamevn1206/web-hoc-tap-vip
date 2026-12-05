"""Audit legacy Aptis exam_sets in .cache/v09/curriculum.db vs data/aptis_practice.sqlite (read-only).

Writes data/APTIS_LEGACY_AUDIT.md and data/aptis_legacy_audit.json so invalid legacy forms
can be overridden cleanly via data/aptis_practice.sqlite / data/ultra_exam_bank.sqlite
without modifying .cache/v09/curriculum.db.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM_DB = ROOT / ".cache" / "v09" / "curriculum.db"
PRACTICE_DB = ROOT / "data" / "aptis_practice.sqlite"
OUT_MD = ROOT / "data" / "APTIS_LEGACY_AUDIT.md"
OUT_JSON = ROOT / "data" / "aptis_legacy_audit.json"

SUPPORTED_RENDERERS = {
    "", "mcq", "aptis_grammar", "aptis_vocab", "aptis_reading_p1", "aptis_reading_p2",
    "aptis_reading_p3", "aptis_reading_p4", "aptis_reading_v2", "aptis_writing",
    "aptis_listening", "aptis_listening_v2", "aptis_speaking", "aptis_mock",
    "aptis_writing_fields", "aptis_core_groups", "aptis_reading_parts",
    "aptis_audio_drill", "aptis_listening_component", "aptis_recorded_speaking",
    "ielts_listening", "ielts_reading", "ielts_writing", "ielts_writing_pair", "ielts_speaking",
    "toeic_lr", "toeic_listening", "toeic_reading", "toeic_speaking", "toeic_writing", "toeic_writing_8",
    "cambridge_a2_rw", "cambridge_listening", "cambridge_speaking", "cambridge_yle", "cambridge_b1",
}


def audit_row(row: sqlite3.Row, published_slugs: set[str], source_label: str) -> dict:
    issues: list[str] = []
    slug = str(row["slug"] or "")
    skill = str(row["skill"] or "")
    try:
        content = json.loads(row["content_json"] or "{}")
        if not isinstance(content, dict):
            issues.append("content_not_dict")
            content = {}
    except Exception as exc:
        issues.append(f"invalid_content_json:{exc}")
        content = {}

    try:
        questions = json.loads(row["questions_json"] or "[]")
        if not isinstance(questions, list):
            issues.append("questions_not_list")
            questions = []
    except Exception as exc:
        issues.append(f"invalid_questions_json:{exc}")
        questions = []

    if not questions and skill not in ("speaking", "writing"):
        issues.append("empty_questions_list")

    fmt = str(content.get("format") or content.get("renderer") or "")
    if fmt and fmt not in SUPPORTED_RENDERERS:
        issues.append(f"unsupported_renderer:{fmt}")

    if source_label == "curriculum_db" and slug not in published_slugs:
        issues.append("legacy_not_in_practice_override")

    seen_stems: set[str] = set()
    for idx, q in enumerate(questions, 1):
        if not isinstance(q, dict):
            issues.append(f"q{idx}_not_dict")
            continue
        stem = " ".join(str(q.get("prompt") or q.get("question") or q.get("task") or q.get("title") or "").lower().split())
        if not stem and not q.get("sentences") and not q.get("paragraphs") and not q.get("pairs"):
            issues.append(f"q{idx}_empty_stem")
        opts = q.get("options") or q.get("choices") or []
        sig = f"{stem}|{json.dumps(opts, sort_keys=True, ensure_ascii=False)}"
        if stem and sig in seen_stems:
            issues.append(f"q{idx}_duplicate_prompt_options")
        seen_stems.add(sig)
        if isinstance(opts, list) and opts and "answer_index" in q:
            ai = q["answer_index"]
            if not isinstance(ai, int) or not (0 <= ai < len(opts)):
                issues.append(f"q{idx}_invalid_answer_index:{ai}")
        for field in ("audio_url", "image_url"):
            u = q.get(field)
            if isinstance(u, str) and u.startswith("/assets/"):
                if not (ROOT / "web_portal" / u.lstrip("/")).is_file():
                    issues.append(f"q{idx}_missing_{field}:{u}")

    return {
        "id": int(row["id"]),
        "slug": slug,
        "exam_type": str(row["exam_type"] or ""),
        "skill": skill,
        "title": str(row["title"] or ""),
        "question_count": len(questions),
        "format": fmt,
        "source": source_label,
        "issues": issues,
        "valid_strict": len([i for i in issues if i != "legacy_not_in_practice_override"]) == 0,
    }


def main() -> int:
    results = []
    issue_counts = Counter()

    with closing(sqlite3.connect(CURRICULUM_DB.as_uri() + "?mode=ro", uri=True)) as cdb, closing(
        sqlite3.connect(PRACTICE_DB.as_uri() + "?mode=ro", uri=True)
    ) as pdb:
        cdb.row_factory = sqlite3.Row
        pdb.row_factory = sqlite3.Row
        published_slugs = {str(r["slug"]) for r in pdb.execute("SELECT slug FROM exam_sets")}

        for r in cdb.execute("SELECT id, slug, exam_type, skill, title, content_json, questions_json FROM exam_sets WHERE exam_type='APTIS' ORDER BY id"):
            item = audit_row(r, published_slugs, "curriculum_db")
            results.append(item)
            for iss in item["issues"]:
                issue_counts[iss.split(":")[0]] += 1

        for r in pdb.execute("SELECT id, slug, exam_type, skill, title, content_json, questions_json FROM exam_sets WHERE exam_type='APTIS' ORDER BY id"):
            item = audit_row(r, published_slugs, "aptis_practice_sqlite")
            results.append(item)
            for iss in item["issues"]:
                issue_counts["practice_" + iss.split(":")[0]] += 1

    legacy_rows = [r for r in results if r["source"] == "curriculum_db"]
    practice_rows = [r for r in results if r["source"] == "aptis_practice_sqlite"]
    broken_legacy = [r for r in legacy_rows if not r["valid_strict"]]

    payload = {
        "legacy_aptis_count": len(legacy_rows),
        "legacy_valid_strict": len(legacy_rows) - len(broken_legacy),
        "legacy_broken_count": len(broken_legacy),
        "practice_aptis_count": len(practice_rows),
        "issue_summary": dict(issue_counts),
        "rows": results,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Aptis Legacy & Practice Audit Report",
        "",
        f"- Legacy `.cache/v09/curriculum.db` Aptis forms: `{len(legacy_rows)}` (strict valid: `{len(legacy_rows) - len(broken_legacy)}`, broken: `{len(broken_legacy)}`)",
        f"- Verified `data/aptis_practice.sqlite` Aptis forms: `{len(practice_rows)}`",
        f"- Issue Summary: `{json.dumps(dict(issue_counts))}`",
        "",
        "| Source | ID | Slug | Skill | Qs | Format | Issues |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        md.append(
            f"| {r['source']} | {r['id']} | `{r['slug']}` | {r['skill']} | {r['question_count']} | `{r['format']}` | {', '.join(r['issues'][:4]) or 'OK'} |"
        )
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({
        "legacy_aptis_count": len(legacy_rows),
        "legacy_broken_count": len(broken_legacy),
        "practice_aptis_count": len(practice_rows),
        "issue_summary": dict(issue_counts),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
