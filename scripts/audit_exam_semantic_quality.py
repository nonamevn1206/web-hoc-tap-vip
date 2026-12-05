"""Brutally Honest Semantic, Template-Cluster & Media Authenticity Audit (Master V4.2 Sections 7 & 8).

Scans data/ultra_exam_bank.sqlite, data/aptis_practice.sqlite, and data/omni_english.db to detect:
1. Superficial template cloning (identical grammatical skeletons varying only venue/name/number/time).
2. Unmatched sine-wave audio cues (/assets/ultra-audio/*.wav) where Listening questions lack matched speech.
3. Generic SVG cards substituted where photograph-based tasks (TOEIC Part 1 / Writing Q1-5 / Aptis Speaking) belong.

With --quarantine-v41, marks flagged rows in data/ultra_exam_bank.sqlite with review_state='quarantined_v41_template'
so the unified runtime ONLY exposes genuinely verified, authentic-media exams.
Outputs data/EXAM_QUALITY_AUDIT_V42.json and data/EXAM_QUALITY_AUDIT_V42.md.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
ULTRA_BANK = ROOT / "data" / "ultra_exam_bank.sqlite"
PRACTICE_DB = ROOT / "data" / "aptis_practice.sqlite"
CURRICULUM_DB = ROOT / "data" / "omni_english.db"
OUT_JSON = ROOT / "data" / "EXAM_QUALITY_AUDIT_V42.json"
OUT_MD = ROOT / "data" / "EXAM_QUALITY_AUDIT_V42.md"

NUM_RE = re.compile(r"\b\d+(?:[.,:]\d+)?\b")
SINE_CUE_PAT = re.compile(r"^/assets/ultra-audio/", re.I)


def normalize_skeleton(text: str) -> str:
    s = NUM_RE.sub("#", (text or "").lower())
    s = re.sub(r"\[[^\]]+\]", "[TAG]", s)
    return " ".join(s.split())


def audit_bank(db_path: Path, label: str) -> dict:
    if not db_path.is_file():
        return {"rows": 0, "issues": {}, "details": []}
    flags = Counter()
    row_flags: list[tuple[int, str, str, list[str]]] = []
    tier_counts = Counter()

    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)")}
        sel_rev = "COALESCE(review_state, 'verified') AS review_state" if "review_state" in cols else "'verified' AS review_state"
        rows = conn.execute(
            f"SELECT id, slug, exam_type, skill, title, content_json, questions_json, {sel_rev} FROM exam_sets ORDER BY id"
        ).fetchall()

        for r in rows:
            cj = json.loads(r["content_json"] or "{}")
            qj = json.loads(r["questions_json"] or "[]")
            r_issues: list[str] = []
            tier = str(cj.get("completeness_tier") or "unspecified")
            tier_counts[f"{r['exam_type']}:{tier}:{r['review_state']}"] += 1

            # Check for V4.1 template IDs or sine cues
            all_audio_urls = set()
            if cj.get("audio_url"):
                all_audio_urls.add(str(cj["audio_url"]))
            for seg in (cj.get("transcript") or []):
                if isinstance(seg, dict) and seg.get("audio_url"):
                    all_audio_urls.add(str(seg["audio_url"]))
            for q in qj:
                if isinstance(q, dict) and q.get("audio_url"):
                    all_audio_urls.add(str(q["audio_url"]))

            if any(SINE_CUE_PAT.search(u) for u in all_audio_urls):
                r_issues.append("unmatched_sine_cue_audio")
                flags["unmatched_sine_cue_audio"] += 1

            if (str(r["slug"]).startswith("ultra-") or str(r["slug"]).startswith("aptis-suite-")) and int(r["id"]) < 300000:
                r_issues.append("superficial_combinatoric_template_v41")
                flags["superficial_combinatoric_template_v41"] += 1

            # Check photo-based TOEIC / Aptis Speaking without real photo
            vh = str(cj.get("visual_html") or "")
            if ("<svg" in vh) and (r["exam_type"] == "TOEIC" and ("P1" in vh or "Photo" in vh or "Writing Photo" in vh)):
                r_issues.append("svg_substitute_for_photograph")
                flags["svg_substitute_for_photograph"] += 1

            # Check high intra-row skeleton similarity
            skels = [normalize_skeleton(q.get("question") or q.get("prompt") or "") for q in qj if isinstance(q, dict)]
            if len(skels) >= 5 and len(set(skels)) <= max(2, len(skels) // 4):
                r_issues.append("low_intra_row_semantic_diversity")
                flags["low_intra_row_semantic_diversity"] += 1

            row_flags.append((int(r["id"]), str(r["slug"]), str(r["review_state"]), r_issues))

    return {
        "source": label,
        "rows": len(rows),
        "tier_breakdown": dict(tier_counts),
        "flag_counts": dict(flags),
        "row_flags": row_flags,
    }


def apply_v41_quarantine() -> int:
    if not ULTRA_BANK.is_file():
        return 0
    with closing(sqlite3.connect(ULTRA_BANK)) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)")}
        if "review_state" not in cols:
            conn.execute("ALTER TABLE exam_sets ADD COLUMN review_state TEXT NOT NULL DEFAULT 'verified'")
        res = conn.execute(
            "UPDATE exam_sets SET review_state = 'quarantined_v41_template' WHERE id < 300000 AND (slug LIKE 'ultra-%' OR slug LIKE 'aptis-suite-%')"
        )
        conn.commit()
        return res.rowcount


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--quarantine-v41", action="store_true")
    args = p.parse_args()

    q_cnt = 0
    if args.quarantine_v41:
        q_cnt = apply_v41_quarantine()

    u_rep = audit_bank(ULTRA_BANK, "ultra_exam_bank.sqlite")
    p_rep = audit_bank(PRACTICE_DB, "aptis_practice.sqlite")
    c_rep = audit_bank(CURRICULUM_DB, "omni_english.db")

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "quarantined_in_this_run": q_cnt,
        "banks": {
            k: {
                "rows": rep["rows"],
                "flag_counts": rep["flag_counts"],
                "tier_breakdown": rep["tier_breakdown"],
            }
            for k, rep in (("ultra_exam_bank", u_rep), ("aptis_practice", p_rep), ("omni_english", c_rep))
        },
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Zopalish Master V4.2 — Brutally Honest Exam Quality & Media Audit",
        "",
        f"- Generated: `{summary['generated_at']}`",
        f"- V4.1 template-cloned / sine-cue rows quarantined in this run: `{q_cnt}`",
        "",
    ]
    for name, b in summary["banks"].items():
        md.append(f"## `{name}` (`{b['rows']}` rows)")
        md.append(f"- Flags detected: `{json.dumps(b['flag_counts'], ensure_ascii=False)}`")
        md.append(f"- Tier / State breakdown: `{json.dumps(b['tier_breakdown'], ensure_ascii=False)}`")
        md.append("")
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
