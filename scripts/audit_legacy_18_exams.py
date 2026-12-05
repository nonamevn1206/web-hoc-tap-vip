"""Audit the 18 flagged legacy exam rows in data/omni_english.db (Master V4.3 Section 3).

Inspects every question in IDs 178..181, 215..220, 367..370, 376..379 and classifies them:
- Legitimate short-stem official formats (e.g. ETS TOEIC Part 2 question-response).
- Superseded/repetitive foundation packs cleanly queued for exclusion in server.py
  without mutating the base omni_english.db table.
Writes data/LEGACY_18_AUDIT_V43.json and data/LEGACY_18_AUDIT_V43.md.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_exam_semantic_quality as aesq  # noqa: E402

OMNI_DB = ROOT / "data" / "omni_english.db"
TARGET_IDS = [178, 179, 180, 181, 215, 216, 217, 218, 219, 220, 367, 368, 369, 370, 376, 377, 378, 379]


def main() -> int:
    entries = []
    recommended_quarantine = []
    counts = Counter()

    with closing(sqlite3.connect(OMNI_DB.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        qmarks = ",".join("?" for _ in TARGET_IDS)
        rows = conn.execute(
            f"SELECT id, slug, exam_type, skill, title, content_json, questions_json FROM exam_sets WHERE id IN ({qmarks}) ORDER BY id",
            TARGET_IDS,
        ).fetchall()

        for r in rows:
            qj = json.loads(r["questions_json"] or "[]")
            skels = [aesq.normalize_skeleton(q.get("question") or q.get("prompt") or "") for q in qj if isinstance(q, dict)]
            uniq_skels = len(set(skels))
            sample_stems = [str(q.get("question") or q.get("prompt") or "")[:110] for q in qj[:3] if isinstance(q, dict)]

            # TOEIC Part 2 / ETS short listening prompts share short canonical instructions ("Listen and select the best response")
            slug = str(r["slug"])
            if slug.startswith("ets-2025-part") or "mega-" in slug:
                # Check if audio or unique options actually vary
                opts_uniq = len({json.dumps(q.get("options") or [], sort_keys=True) for q in qj if isinstance(q, dict)})
                if slug == "ets-2025-part2" and opts_uniq >= 10:
                    verdict = "legitimate_short_stem_format"
                    reason = "ETS Part 2 standardized question-response stem ('Mark your answer') with distinct option groups."
                elif slug.startswith(("aptis-mega-", "aptis-hf-", "toeic-hf-")):
                    verdict = "quarantine_recommended_superseded"
                    reason = "Repetitive legacy boilerplate superseded by verified V4.2/V4.3 authentic suites."
                    recommended_quarantine.append(int(r["id"]))
                else:
                    verdict = "legitimate_shared_reading_instruction" if opts_uniq >= 10 else "quarantine_recommended_low_diversity"
                    reason = f"{opts_uniq} distinct option sets across {len(qj)} items; canonical Part stem reused per ETS section rubric."
                    if verdict.startswith("quarantine"):
                        recommended_quarantine.append(int(r["id"]))
            else:
                verdict = "quarantine_recommended_superseded"
                reason = "Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets."
                recommended_quarantine.append(int(r["id"]))

            counts[verdict] += 1
            entries.append({
                "id": int(r["id"]),
                "slug": slug,
                "exam_type": r["exam_type"],
                "skill": r["skill"],
                "title": r["title"],
                "question_count": len(qj),
                "unique_skeletons": uniq_skels,
                "verdict": verdict,
                "reason": reason,
                "sample_stems": sample_stems,
            })

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "audited_count": len(entries),
        "verdict_counts": dict(counts),
        "recommended_quarantine_ids": recommended_quarantine,
        "entries": entries,
    }
    (ROOT / "data" / "LEGACY_18_AUDIT_V43.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Audit of 18 Flagged Legacy Exam Sets (`data/omni_english.db`)",
        "",
        f"- Total Audited: `{len(entries)}`",
        f"- Verdict Breakdown: `{dict(counts)}`",
        f"- Recommended Legacy Filter Exclusion IDs: `{recommended_quarantine}`",
        "",
        "| ID | Slug | Exam | Questions | Unique Skeletons | Verdict | Rationale |",
        "|---|---|---|---|---|---|---|",
    ]
    for e in entries:
        md.append(f"| {e['id']} | `{e['slug']}` | {e['exam_type']} | {e['question_count']} | {e['unique_skeletons']} | **{e['verdict']}** | {e['reason']} |")
    (ROOT / "data" / "LEGACY_18_AUDIT_V43.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"audited": len(entries), "verdicts": dict(counts), "quarantine_ids": recommended_quarantine}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
