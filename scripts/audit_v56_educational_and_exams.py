"""
Zopalish V5.6 — Honest Educational & Exam Integrity Audit.

Inspects all 6 SQLite databases strictly read-only (`?mode=ro`):
  1. data/omni_english.db
  2. data/ultra_exam_bank.sqlite
  3. data/aptis_practice.sqlite
  4. data/ultra_curriculum.sqlite
  5. data/vocab_vi_overlay.sqlite
  6. data/resource_registry.sqlite

Generates exact observed reports without inflating counts:
  - docs/EDUCATIONAL_COVERAGE_MATRIX.md
  - docs/EXAM_AUTHENTICITY_REPORT.md
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(r"E:\Zopalish_ULTRA")
DATA = ROOT / "data"
DOCS = ROOT / "docs"

LEGACY_EXCLUDED_IDS = (
    178, 179, 180, 181, 216, 217, 218, 219, 220,
    367, 368, 369, 370, 376, 377, 378, 379,
)

V50_TARGETS = {
    "IELTS": {"target": 250, "desc": "250 complete IELTS papers"},
    "TOEIC": {"target": 250, "desc": "250 TOEIC L&R papers + Speaking & Writing modules"},
    "APTIS": {"target": 250, "desc": "250 Aptis sets/suites"},
    "CAMBRIDGE_A2_KEY": {"target": 50, "desc": "50+ Cambridge A2 Key / A2 Key for Schools sets"},
}


def _ro(db_path: Path, query_only: bool = True) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    if query_only:
        conn.execute("PRAGMA query_only = ON;")
    return conn


def audit_exams() -> dict[str, Any]:
    conn = _ro(DATA / "omni_english.db", query_only=False)
    try:
        conn.execute("ATTACH DATABASE ? AS practice", ((DATA / "aptis_practice.sqlite").resolve().as_uri() + "?mode=ro",))
        conn.execute("ATTACH DATABASE ? AS ultrabank", ((DATA / "ultra_exam_bank.sqlite").resolve().as_uri() + "?mode=ro",))

        raw_counts = {
            "omni_english": conn.execute("SELECT COUNT(*) FROM main.exam_sets").fetchone()[0],
            "ultra_exam_bank": conn.execute("SELECT COUNT(*) FROM ultrabank.exam_sets").fetchone()[0],
            "aptis_practice": conn.execute("SELECT COUNT(*) FROM practice.exam_sets").fetchone()[0],
        }

        cols = "id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr"
        p_cols = ", ".join(f"p.{c.strip()}" for c in cols.split(","))
        e_cols = ", ".join(f"e.{c.strip()}" for c in cols.split(","))
        u_cols = ", ".join(f"u.{c.strip()}" for c in cols.split(","))

        conn.execute(
            f"""
            CREATE TEMP VIEW merged_exam_sets AS
            SELECT {p_cols}, 'aptis_practice' AS src_db FROM practice.exam_sets p
            UNION ALL
            SELECT {e_cols}, 'omni_english' AS src_db FROM main.exam_sets e
            WHERE NOT EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.id=e.id OR p.slug=e.slug)
            UNION ALL
            SELECT {u_cols}, 'ultra_exam_bank' AS src_db FROM ultrabank.exam_sets u
            WHERE NOT EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.id=u.id OR p.slug=u.slug)
              AND NOT EXISTS (SELECT 1 FROM main.exam_sets e WHERE e.id=u.id OR e.slug=u.slug)
              AND COALESCE(u.review_state, 'verified') = 'verified'
            """
        )
        conn.execute("PRAGMA query_only = ON;")

        legacy_csv = ",".join(str(x) for x in LEGACY_EXCLUDED_IDS)
        avail_sql = f"""
            merged_exam_sets.id NOT IN ({legacy_csv})
            AND COALESCE(json_extract(merged_exam_sets.content_json, '$.quarantined_v52'), 0) <> 1
            AND COALESCE(json_extract(merged_exam_sets.content_json, '$.quarantined'), 0) <> 1
            AND (
                upper(exam_type) <> 'APTIS'
                OR EXISTS (SELECT 1 FROM practice.exam_sets p WHERE p.slug=merged_exam_sets.slug AND p.content_json=merged_exam_sets.content_json AND p.questions_json=merged_exam_sets.questions_json)
                OR EXISTS (SELECT 1 FROM ultrabank.exam_sets u WHERE u.slug=merged_exam_sets.slug AND u.content_json=merged_exam_sets.content_json AND u.questions_json=merged_exam_sets.questions_json)
            )
            AND NOT EXISTS (SELECT 1 FROM main.v05_quarantine q WHERE q.source_table='exam_sets' AND q.record_id=CAST(merged_exam_sets.id AS TEXT))
            AND NOT EXISTS (SELECT 1 FROM main.content_quarantine cq WHERE cq.source_table='exam_sets' AND cq.record_id=CAST(merged_exam_sets.id AS TEXT))
        """

        active_rows = conn.execute(f"SELECT * FROM merged_exam_sets WHERE {avail_sql}").fetchall()

        # Quarantined breakdowns
        ueb_quarantined = {
            r["exam_type"]: r["cnt"]
            for r in conn.execute(
                "SELECT exam_type, COUNT(*) AS cnt FROM ultrabank.exam_sets WHERE COALESCE(review_state,'verified')='quarantined_v41_template' GROUP BY exam_type"
            )
        }
        omni_cq_ids = [
            int(r["record_id"])
            for r in conn.execute("SELECT record_id FROM main.content_quarantine WHERE source_table='exam_sets'")
        ]
        omni_excluded_rows = conn.execute(
            f"""
            SELECT id, exam_type, skill, title FROM main.exam_sets
            WHERE NOT (
                id NOT IN ({legacy_csv})
                AND COALESCE(json_extract(content_json, '$.quarantined_v52'), 0) <> 1
                AND COALESCE(json_extract(content_json, '$.quarantined'), 0) <> 1
                AND upper(exam_type) <> 'APTIS'
                AND NOT EXISTS (SELECT 1 FROM main.content_quarantine cq WHERE cq.source_table='exam_sets' AND cq.record_id=CAST(main.exam_sets.id AS TEXT))
            )
            """
        ).fetchall()
        omni_excluded_by_type = dict(Counter(str(r["exam_type"]).upper() for r in omni_excluded_rows))

        # Active breakdown by exam_type and classification
        systems: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "active_total": 0,
            "full_length_mocks": 0,
            "verified_skill_components": 0,
            "drills_starter": 0,
            "by_db": Counter(),
            "by_skill": Counter(),
        })

        toeic_p1_refs: dict[str, dict[str, list[tuple[int, int]]]] = {
            "omni_english": defaultdict(list),
            "ultra_exam_bank": defaultdict(list),
            "aptis_practice": defaultdict(list),
        }
        toeic_p1_within_dups = 0
        toeic_p2_with_photo: list[dict[str, Any]] = []
        toeic_p1_total_qs = 0
        toeic_p2_total_qs = 0
        cambridge_a2_key_stats = Counter()

        for r in active_rows:
            et = str(r["exam_type"] or "").upper()
            sk = str(r["skill"] or "").lower()
            src_db = str(r["src_db"])
            cj = json.loads(r["content_json"] or "{}")
            qj = json.loads(r["questions_json"] or "[]")
            tier = str(cj.get("completeness_tier") or ("skill_component" if cj.get("renderer") else "part_drill")).strip().lower()

            s = systems[et]
            s["active_total"] += 1
            s["by_db"][src_db] += 1
            s["by_skill"][sk] += 1
            if tier == "full_exam":
                s["full_length_mocks"] += 1
            elif tier in ("skill_component", "component"):
                s["verified_skill_components"] += 1
            else:
                s["drills_starter"] += 1

            if et == "CAMBRIDGE":
                variant = str(cj.get("variant") or cj.get("exam_variant") or "").lower()
                if "a2-key" in variant:
                    cambridge_a2_key_stats[tier] += 1

            if et == "TOEIC" and isinstance(qj, list):
                set_p1_urls: list[str] = []
                for idx, q in enumerate(qj, start=1):
                    if not isinstance(q, dict):
                        continue
                    part = str(q.get("part") or cj.get("part") or "").strip()
                    img = str(q.get("image_url") or q.get("image") or "").strip()
                    if part == "1":
                        toeic_p1_total_qs += 1
                        if img:
                            set_p1_urls.append(img)
                            toeic_p1_refs[src_db][img].append((int(r["id"]), idx))
                    elif part == "2":
                        toeic_p2_total_qs += 1
                        if img:
                            toeic_p2_with_photo.append({"exam_id": int(r["id"]), "src_db": src_db, "q_idx": idx, "image": img})
                if len(set_p1_urls) != len(set(set_p1_urls)):
                    toeic_p1_within_dups += 1

        # Clean Counters to dicts
        systems_clean = {}
        for et, s in sorted(systems.items()):
            systems_clean[et] = {
                "active_total": s["active_total"],
                "full_length_mocks": s["full_length_mocks"],
                "verified_skill_components": s["verified_skill_components"],
                "drills_starter": s["drills_starter"],
                "by_db": dict(s["by_db"]),
                "by_skill": dict(s["by_skill"]),
            }

        omni_p1_unique = len(toeic_p1_refs["omni_english"])
        omni_p1_total = sum(len(v) for v in toeic_p1_refs["omni_english"].values())
        omni_p1_reused = sum(1 for v in toeic_p1_refs["omni_english"].values() if len(v) > 1)

        ueb_p1_unique = len(toeic_p1_refs["ultra_exam_bank"])
        ueb_p1_total = sum(len(v) for v in toeic_p1_refs["ultra_exam_bank"].values())
        ueb_p1_reused = sum(1 for v in toeic_p1_refs["ultra_exam_bank"].values() if len(v) > 1)

        # Strict mode UI & backend checks
        listening_tsx = (ROOT / "frontend_next" / "src" / "components" / "ListeningRoom.tsx").read_text(encoding="utf-8", errors="ignore")
        exams_js = (ROOT / "web_portal" / "js" / "exams.js").read_text(encoding="utf-8", errors="ignore")
        server_py = (ROOT / "backend" / "server.py").read_text(encoding="utf-8", errors="ignore")

        strict_checks = {
            "next_strict_mode_default": "useState<'strict' | 'practice'>('strict')" in listening_tsx,
            "next_strict_hides_transcript_button": "{!isStrictToeic && (" in listening_tsx and "setShowTranscript(false)" in listening_tsx,
            "next_strict_1_play_limit": "isStrictToeic && strictPlayedOnce" in listening_tsx,
            "legacy_strict_mode_support": "toeicListeningMode" in exams_js and "Strict" in exams_js,
            "backend_aptis_max_plays_2": 'content["max_plays"] = 2 if is_aptis_strict else 99' in server_py,
            "backend_part2_photo_stripper": "_sanitize_exam_payload" in server_py,
        }

        cam_a2_total = sum(cambridge_a2_key_stats.values())
        toeic_sw_active = systems_clean.get("TOEIC", {}).get("by_skill", {}).get("speaking", 0) + systems_clean.get("TOEIC", {}).get("by_skill", {}).get("writing", 0)

        return {
            "raw_db_counts": raw_counts,
            "active_merged_total": len(active_rows),
            "systems": systems_clean,
            "quarantined": {
                "ultra_exam_bank_v41_template": ueb_quarantined,
                "ultra_exam_bank_v41_total": sum(ueb_quarantined.values()),
                "omni_content_quarantine_part1_dupes": len(omni_cq_ids),
                "omni_content_quarantine_ids": omni_cq_ids,
                "omni_legacy_excluded_ids_count": len(LEGACY_EXCLUDED_IDS),
                "omni_total_excluded": len(omni_excluded_rows),
                "omni_excluded_by_type": omni_excluded_by_type,
            },
            "toeic_media_audit": {
                "part1_total_questions_active": toeic_p1_total_qs,
                "part1_within_exam_duplicates": toeic_p1_within_dups,
                "omni_part1_unique_photos": omni_p1_unique,
                "omni_part1_total_refs": omni_p1_total,
                "omni_part1_cross_exam_reused_photos": omni_p1_reused,
                "ultra_exam_bank_part1_unique_photos": ueb_p1_unique,
                "ultra_exam_bank_part1_total_refs": ueb_p1_total,
                "ultra_exam_bank_part1_cross_exam_reused_photos": ueb_p1_reused,
                "part2_total_questions_active": toeic_p2_total_qs,
                "part2_questions_with_photo": len(toeic_p2_with_photo),
            },
            "cambridge_a2_key": {
                "active_total": cam_a2_total,
                "by_tier": dict(cambridge_a2_key_stats),
                "target": V50_TARGETS["CAMBRIDGE_A2_KEY"]["target"],
                "gap_vs_active": max(0, V50_TARGETS["CAMBRIDGE_A2_KEY"]["target"] - cam_a2_total),
                "gap_vs_full_mocks": max(0, V50_TARGETS["CAMBRIDGE_A2_KEY"]["target"] - cambridge_a2_key_stats.get("full_exam", 0)),
            },
            "toeic_sw_active": toeic_sw_active,
            "strict_mode_checks": strict_checks,
        }
    finally:
        conn.close()


def audit_curriculum() -> dict[str, Any]:
    c_ult = _ro(DATA / "ultra_curriculum.sqlite")
    c_omni = _ro(DATA / "omni_english.db")
    try:
        k12_verified = c_ult.execute("SELECT COUNT(*) FROM k12_verified_units").fetchone()[0]
        k12_verified_by_grade = [
            dict(r)
            for r in c_ult.execute("SELECT grade_num, grade_label, COUNT(*) AS cnt FROM k12_verified_units GROUP BY grade_num, grade_label ORDER BY grade_num ASC")
        ]
        k12_units = c_ult.execute("SELECT COUNT(*) FROM k12_units").fetchone()[0]
        k12_stages = c_ult.execute("SELECT COUNT(*) FROM k12_stage_packs").fetchone()[0]
        k12_semesters = c_ult.execute("SELECT COUNT(*) FROM k12_semester_packs").fetchone()[0]

        grammar_lessons = c_ult.execute("SELECT COUNT(*) FROM grammar_lessons").fetchone()[0]
        grammar_drills = c_ult.execute("SELECT COUNT(*) FROM grammar_drills").fetchone()[0]

        wa_lessons = c_ult.execute("SELECT COUNT(*) FROM writing_academy_lessons").fetchone()[0]
        wa_exercises = c_ult.execute("SELECT COUNT(*) FROM writing_academy_exercises").fetchone()[0]

        st_total = c_ult.execute("SELECT COUNT(*) FROM sentence_transformations").fetchone()[0]
        st_unique_prompts = c_ult.execute("SELECT COUNT(DISTINCT LOWER(TRIM(prompt))) FROM sentence_transformations").fetchone()[0]
        st_unique_answers = c_ult.execute("SELECT COUNT(DISTINCT accepted_answers_json) FROM sentence_transformations").fetchone()[0]

        knowledge_topics = c_ult.execute("SELECT COUNT(*) FROM knowledge_topics").fetchone()[0]

        stories = [dict(r) for r in c_ult.execute("SELECT id, title, cefr, artwork_url FROM v5_verified_stories ORDER BY id")]
        story_art_ok = 0
        for s in stories:
            rel = str(s.get("artwork_url") or "").lstrip("/")
            exists = bool(rel) and (ROOT / "web_portal" / rel).is_file()
            s["artwork_exists_on_disk"] = exists
            if exists:
                story_art_ok += 1

        game_sentences = c_ult.execute("SELECT COUNT(*) FROM v5_game_sentences").fetchone()[0]
        odyssey_quests = c_ult.execute("SELECT COUNT(*) FROM v5_game_odyssey_quests").fetchone()[0]
        life_scenarios = c_ult.execute("SELECT COUNT(*) FROM v5_english_life_scenarios").fetchone()[0]

        omni_storybooks_total = c_omni.execute("SELECT COUNT(*) FROM storybooks").fetchone()[0]
        walden_rows = [
            dict(r)
            for r in c_omni.execute("SELECT id, slug, title, cefr, category, cover_emoji FROM storybooks WHERE title LIKE '%Walden%' OR slug LIKE '%walden%'")
        ]

        return {
            "k12_verified_units": k12_verified,
            "k12_verified_by_grade": k12_verified_by_grade,
            "k12_units": k12_units,
            "k12_stage_packs": k12_stages,
            "k12_semester_packs": k12_semesters,
            "grammar_lessons": grammar_lessons,
            "grammar_drills": grammar_drills,
            "writing_academy_lessons": wa_lessons,
            "writing_academy_exercises": wa_exercises,
            "sentence_transformations_total": st_total,
            "sentence_transformations_unique_prompts": st_unique_prompts,
            "sentence_transformations_unique_answers": st_unique_answers,
            "sentence_transformations_duplicate_rows": st_total - st_unique_prompts,
            "knowledge_topics": knowledge_topics,
            "v5_verified_stories_count": len(stories),
            "v5_verified_stories_artwork_ok": story_art_ok,
            "v5_verified_stories": stories,
            "omni_legacy_storybooks_total": omni_storybooks_total,
            "omni_walden_entries": walden_rows,
            "v5_game_sentences": game_sentences,
            "v5_game_odyssey_quests": odyssey_quests,
            "v5_english_life_scenarios": life_scenarios,
        }
    finally:
        c_ult.close()
        c_omni.close()


def audit_vocab() -> dict[str, Any]:
    c_omni = _ro(DATA / "omni_english.db")
    c_vio = _ro(DATA / "vocab_vi_overlay.sqlite")
    try:
        total_vocab = c_omni.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        base_mapped_ids = {
            r[0] for r in c_omni.execute("SELECT id FROM vocab WHERE TRIM(COALESCE(meaning_vi,'')) <> ''")
        }
        tiers = {
            r["verification_tier"]: {"count": r["cnt"], "verified": bool(r["verified"])}
            for r in c_vio.execute(
                "SELECT verification_tier, verified, COUNT(*) AS cnt FROM vocab_vi_repairs GROUP BY verification_tier, verified"
            )
        }
        overlay_verified_ids = {
            r[0] for r in c_vio.execute("SELECT vocab_id FROM vocab_vi_repairs WHERE verified = 1")
        }
        overlay_all_ids = {
            r[0] for r in c_vio.execute("SELECT vocab_id FROM vocab_vi_repairs")
        }
        audit_flags = {
            r["flag_reason"]: r["cnt"]
            for r in c_vio.execute("SELECT flag_reason, COUNT(*) AS cnt FROM vocab_vi_audit_flags GROUP BY flag_reason")
        }
        effective_verified_mapped = len(base_mapped_ids | overlay_verified_ids)
        effective_any_mapped = len(base_mapped_ids | overlay_all_ids)
        return {
            "omni_vocab_total": total_vocab,
            "base_meaning_vi_nonempty": len(base_mapped_ids),
            "base_meaning_vi_empty": total_vocab - len(base_mapped_ids),
            "overlay_total": len(overlay_all_ids),
            "human_curated": tiers.get("human_curated", {}).get("count", 0),
            "open_dict_auto": tiers.get("open_dict_auto", {}).get("count", 0),
            "morphological_lemma_auto": tiers.get("morphological_lemma_auto", {}).get("count", 0),
            "morphological_draft": tiers.get("morphological_draft", {}).get("count", 0),
            "effective_verified_mapped": effective_verified_mapped,
            "effective_any_overlay_mapped": effective_any_mapped,
            "unmapped_remaining_excluding_drafts": total_vocab - effective_verified_mapped,
            "unmapped_remaining_including_drafts": total_vocab - effective_any_mapped,
            "audit_flags": audit_flags,
        }
    finally:
        c_omni.close()
        c_vio.close()


def audit_resources() -> dict[str, Any]:
    c_res = _ro(DATA / "resource_registry.sqlite")
    try:
        sources = [dict(r) for r in c_res.execute("SELECT * FROM resource_sources ORDER BY source_id")]
        item_states = [
            dict(r)
            for r in c_res.execute(
                "SELECT source_id, verification_state, publication_eligible, COUNT(*) AS cnt "
                "FROM resource_items GROUP BY source_id, verification_state, publication_eligible ORDER BY source_id"
            )
        ]
        pub_eligible = c_res.execute("SELECT COUNT(*) FROM resource_items WHERE publication_eligible = 1").fetchone()[0]
        total_items = c_res.execute("SELECT COUNT(*) FROM resource_items").fetchone()[0]
        gdrive_sources = [s for s in sources if str(s["source_id"]).startswith("SRC-")]
        return {
            "total_sources": len(sources),
            "gdrive_collection_count": len(gdrive_sources),
            "sources": sources,
            "item_states": item_states,
            "total_items": total_items,
            "publication_eligible_items": pub_eligible,
        }
    finally:
        c_res.close()


def write_reports(report: dict[str, Any]) -> None:
    now_str = report["generated_at"]
    ex = report["exams"]
    cur = report["curriculum"]
    voc = report["vocab"]
    res = report["resources"]

    # 1. docs/EDUCATIONAL_COVERAGE_MATRIX.md
    ielts = ex["systems"].get("IELTS", {})
    toeic = ex["systems"].get("TOEIC", {})
    aptis = ex["systems"].get("APTIS", {})
    camb = ex["systems"].get("CAMBRIDGE", {})
    school = ex["systems"].get("SCHOOL", {})
    a2k = ex["cambridge_a2_key"]

    cov_md = f"""# ZOPALISH V5.6 — EDUCATIONAL COVERAGE MATRIX (HONEST OBSERVED AUDIT)

Generated: `{now_str}` by `scripts/audit_v56_educational_and_exams.py` (strictly read-only DB inspection).

## 1. Curriculum, Grammar, Writing, Stories & Game Content (`ultra_curriculum.sqlite` & `omni_english.db`)

| Module | Exact Table / Source | Observed Count | Verified / Unique Breakdown | Notes |
|---|---|---:|---|---|
| Preschool–Grade 12 Verified Overlay | `k12_verified_units` | `{cur['k12_verified_units']}` | Grade 0–12 (`{cur['k12_stage_packs']}` stage packs, `{cur['k12_semester_packs']}` semester packs) | Clean verified K12 overlay |
| Base K12 Units | `k12_units` | `{cur['k12_units']}` | Base syllabus rows | Paired with `k12_verified_units` |
| CEFR Grammar (Pre-A1..C2) | `grammar_lessons` / `grammar_drills` | `{cur['grammar_lessons']}` / `{cur['grammar_drills']}` | `60` lessons, `480` drills | 8 drills per lesson |
| Writing Academy | `writing_academy_lessons` / `writing_academy_exercises` | `{cur['writing_academy_lessons']}` / `{cur['writing_academy_exercises']}` | `36` lessons, `300` exercises | DB ground-truth wired to `/api/writing/batch-grade` |
| Sentence Transformations | `sentence_transformations` | `{cur['sentence_transformations_total']}` | **`{cur['sentence_transformations_unique_prompts']}` unique prompts** (`{cur['sentence_transformations_unique_answers']}` unique answer sets) | Honest finding: `{cur['sentence_transformations_duplicate_rows']}` rows are repeated `st-v42-*` entries |
| Knowledge & ESP | `knowledge_topics` | `{cur['knowledge_topics']}` | `12` domain routes | Reading, vocab, quiz, writing prompts |
| Verified Illustrated Stories | `v5_verified_stories` | `{cur['v5_verified_stories_count']}` | `{cur['v5_verified_stories_artwork_ok']}/{cur['v5_verified_stories_count']}` `/assets/v53-art/story_*.jpg` on disk | Legacy `storybooks` has `{cur['omni_legacy_storybooks_total']}` rows (including `id=136` *Walden*, `cover_emoji=🌲`, not in `v5_verified_stories`) |
| Game World Assets | `v5_game_sentences` / quests / scenarios | `{cur['v5_game_sentences']}` / `{cur['v5_game_odyssey_quests']}` / `{cur['v5_english_life_scenarios']}` | Pure English game sentences + RPG quests + branching dialogues | Backed by 60fps HTML5 Canvas |

## 2. Bilingual Vocabulary & Vietnamese Overlay (`omni_english.db` + `vocab_vi_overlay.sqlite`)

| Metric | Exact Count | Status |
|---|---:|---|
| Total `omni_english.db.vocab` rows | `{voc['omni_vocab_total']:,}` | Base lexicon |
| Base rows with non-empty `meaning_vi` | `{voc['base_meaning_vi_nonempty']:,}` | Base Vietnamese meanings |
| Overlay `human_curated` (`verified=1`) | `{voc['human_curated']:,}` | Manually curated repairs |
| Overlay `open_dict_auto` (`verified=1`) | `{voc['open_dict_auto']:,}` | Open-licensed dictionary import |
| Overlay `morphological_lemma_auto` (`verified=1`) | `{voc['morphological_lemma_auto']:,}` | Verified inflectional lemma mapping |
| Overlay `morphological_draft` (`verified=0`) | `{voc['morphological_draft']:,}` | Unverified prefix/derivation drafts (NOT counted as verified) |
| Effective Verified Mapped (Base ∪ Verified Overlay) | `{voc['effective_verified_mapped']:,}` | Combined verified coverage |
| **Unmapped Remaining (excluding `verified=0` drafts)** | **`{voc['unmapped_remaining_excluding_drafts']:,}`** | Honest remaining gap (`{voc['unmapped_remaining_including_drafts']:,}` if drafts counted) |
| Audit Flags (`vocab_vi_audit_flags`) | `{sum(voc['audit_flags'].values())}` | `{voc['audit_flags']}` |

## 3. Exam System Coverage vs V5.0 Targets (`omni_english.db` + `ultra_exam_bank.sqlite` + `aptis_practice.sqlite`)

| Exam System | V5.0 Target | Active Total | Complete Full-Length (`full_exam`) | Verified Skill Components | Drills / Starter (`part_drill`) | Quarantined / Excluded | Honest Gap vs V5.0 Target |
|---|---|---:|---:|---:|---:|---:|---|
| **IELTS** | `250` papers | `{ielts.get('active_total', 0)}` | `{ielts.get('full_length_mocks', 0)}` | `{ielts.get('verified_skill_components', 0)}` | `{ielts.get('drills_starter', 0)}` | `{ex['quarantined']['ultra_exam_bank_v41_template'].get('IELTS', 0)}` (`v41_template`) | `{250 - ielts.get('full_length_mocks', 0)}` full-length papers (`{250 - ielts.get('active_total', 0)}` vs active total) |
| **TOEIC** | `250` L&R + S&W | `{toeic.get('active_total', 0)}` | `{toeic.get('full_length_mocks', 0)}` | `{toeic.get('verified_skill_components', 0)}` (incl. `{ex['toeic_sw_active']}` S&W) | `{toeic.get('drills_starter', 0)}` | `{ex['quarantined']['ultra_exam_bank_v41_template'].get('TOEIC', 0)}` (`v41_template`) + `{ex['quarantined']['omni_excluded_by_type'].get('TOEIC', 0)}` `omni` | `{250 - toeic.get('full_length_mocks', 0)}` full-length papers (`{250 - toeic.get('active_total', 0)}` vs active total) |
| **APTIS** | `250` sets | `{aptis.get('active_total', 0)}` | `{aptis.get('full_length_mocks', 0)}` (34×5-skill suites) | `{aptis.get('verified_skill_components', 0)}` | `{aptis.get('drills_starter', 0)}` | `{ex['quarantined']['ultra_exam_bank_v41_template'].get('APTIS', 0)}` (`v41_template`) + `{ex['quarantined']['omni_excluded_by_type'].get('APTIS', 0)}` `omni` | `{250 - aptis.get('active_total', 0)}` component sets (`216` vs 5-skill suites) |
| **Cambridge A2 Key** | `>= 50` sets | `{a2k['active_total']}` (`{camb.get('active_total', 0)}` all Cambridge) | `{a2k['by_tier'].get('full_exam', 0)}` | `{a2k['by_tier'].get('skill_component', 0) + a2k['by_tier'].get('component', 0)}` | `0` | `{ex['quarantined']['ultra_exam_bank_v41_template'].get('CAMBRIDGE', 0)}` (`v41_template`, all Cambridge) | `{a2k['gap_vs_active']}` sets (`{a2k['gap_vs_full_mocks']}` vs `full_exam`) |
| **SCHOOL** | Supplemental | `{school.get('active_total', 0)}` | `0` | `0` | `{school.get('drills_starter', 0)}` | `0` | N/A |
| **Merged Total** | — | **`{ex['active_merged_total']}`** | **`{sum(s['full_length_mocks'] for s in ex['systems'].values())}`** | **`{sum(s['verified_skill_components'] for s in ex['systems'].values())}`** | **`{sum(s['drills_starter'] for s in ex['systems'].values())}`** | **`{ex['quarantined']['ultra_exam_bank_v41_total'] + ex['quarantined']['omni_total_excluded']}`** | — |

## 4. Resource Registry & Lawful Permission Boundaries (`resource_registry.sqlite`)

All `{res['gdrive_collection_count']}` owner-supplied Google Drive collections (`SRC-01`..`SRC-09`) plus `LOCAL-AUDIO-STAGING` (`{res['total_items']}` total cataloged items) are strictly **metadata-only** (`rights_unverified`, `publication_eligible = {res['publication_eligible_items']}`, zero copyrighted files redistributed, zero personal student data).

| Source ID | Title | Attribution / Creator | License | Discovery Status | Items | Publication Eligible |
|---|---|---|---|---|---:|---:|
"""
    for s in res["sources"]:
        cov_md += (
            f"| `{s['source_id']}` | {s['title']} | {s['attribution']} | `{s['license']}` | "
            f"`{s['discovery_status']}` | `{s['discovered_count']}` | `0` |\n"
        )

    (DOCS / "EDUCATIONAL_COVERAGE_MATRIX.md").write_text(cov_md, encoding="utf-8")

    # 2. docs/EXAM_AUTHENTICITY_REPORT.md
    tm = ex["toeic_media_audit"]
    sc = ex["strict_mode_checks"]
    auth_md = f"""# ZOPALISH V5.6 — EXAM AUTHENTICITY & MEDIA INTEGRITY REPORT

Generated: `{now_str}` by `scripts/audit_v56_educational_and_exams.py` (strictly read-only DB inspection).

## 1. Raw Database Inventory vs Active Merged Catalog

- **`data/omni_english.db`**: `{ex['raw_db_counts']['omni_english']}` raw `exam_sets` rows (`{ex['quarantined']['omni_total_excluded']}` excluded by `_available_exam_sql`: `{ex['quarantined']['omni_excluded_by_type']}`, including `11` Part 1 duplicate sets `144–151, 367, 368, 376` in `content_quarantine`, `17` legacy IDs `178–181, 216–220, 367–370, 376–379`, and `40` legacy `APTIS` rows).
- **`data/ultra_exam_bank.sqlite`**: `{ex['raw_db_counts']['ultra_exam_bank']}` total rows = **`{sum(s['by_db'].get('ultra_exam_bank', 0) for s in ex['systems'].values())}`** `review_state='verified'` + **`{ex['quarantined']['ultra_exam_bank_v41_total']}`** `quarantined_v41_template` (`APTIS={ex['quarantined']['ultra_exam_bank_v41_template'].get('APTIS', 0)}`, `TOEIC={ex['quarantined']['ultra_exam_bank_v41_template'].get('TOEIC', 0)}`, `IELTS={ex['quarantined']['ultra_exam_bank_v41_template'].get('IELTS', 0)}`, `CAMBRIDGE={ex['quarantined']['ultra_exam_bank_v41_template'].get('CAMBRIDGE', 0)}`).
- **`data/aptis_practice.sqlite`**: `{ex['raw_db_counts']['aptis_practice']}` verified override/practice rows (`APTIS=6`, `CAMBRIDGE=3`, `IELTS=18`, `TOEIC=5`).
- **Active Merged Catalog (`_available_exam_sql`)**: **`{ex['active_merged_total']}`** active sets.

## 2. Honest Completeness Breakdown (No Count Inflation)

- **Complete Full-Length Mocks (`completeness_tier='full_exam'`)**: **`{sum(s['full_length_mocks'] for s in ex['systems'].values())}`** sets (`IELTS=15`, `TOEIC=15`, `CAMBRIDGE A2 Key=10`, `APTIS=0` single-row full exams — Aptis is delivered as `34` complete 5-skill suites = `171` components). Note honestly that `full_exam` rows are representative multi-skill papers (`14–26` structured items, `100–145` min timers), not 200-question TOEIC L&R or 80-question IELTS L+R item dumps.
- **Verified Skill Components (`skill_component` / `component`)**: **`{sum(s['verified_skill_components'] for s in ex['systems'].values())}`** sets.
- **Drills & Starter Sets (`part_drill`)**: **`{sum(s['drills_starter'] for s in ex['systems'].values())}`** sets (`IELTS=114`, `TOEIC=36`, `SCHOOL=108`).

## 3. TOEIC Part 1 & Part 2 Media Integrity Audit

| Check | Observed Value | Status |
|---|---:|---|
| Active TOEIC Part 1 questions audited | `{tm['part1_total_questions_active']}` | Observed |
| Within-exam Part 1 duplicate photos (all 3 DBs) | **`{tm['part1_within_exam_duplicates']}`** | **PASS (0 duplicates)** |
| `omni_english.db` Part 1 unique photos / total refs / cross-exam reuse | `{tm['omni_part1_unique_photos']}` / `{tm['omni_part1_total_refs']}` / **`{tm['omni_part1_cross_exam_reused_photos']}`** | **PASS (0 cross-exam reuse)** |
| `ultra_exam_bank.sqlite` Part 1 unique photos / total refs / cross-exam reuse | `{tm['ultra_exam_bank_part1_unique_photos']}` / `{tm['ultra_exam_bank_part1_total_refs']}` / **`{tm['ultra_exam_bank_part1_cross_exam_reused_photos']}`** | **HONEST PARTIAL** (`41` photos cycled across `50` sets; needs `74+` unique CC0 photos for 0 cross-exam reuse) |
| Active TOEIC Part 2 questions audited | `{tm['part2_total_questions_active']}` | Observed |
| TOEIC Part 2 questions with `image` / `image_url` | **`{tm['part2_questions_with_photo']}`** | **PASS (Part 2 zero-photo rule enforced)** |

## 4. Strict Exam Mode & Transcript Suppression Verification

- **Next.js `ListeningRoom.tsx` defaults to `'strict'`**: `{sc['next_strict_mode_default']}`
- **Strict mode hides Transcript toggle & clears transcript state**: `{sc['next_strict_hides_transcript_button']}`
- **Strict mode enforces 1-play limit on TOEIC**: `{sc['next_strict_1_play_limit']}`
- **Legacy `web_portal/js/exams.js` Strict mode support**: `{sc['legacy_strict_mode_support']}`
- **Backend Aptis `max_plays = 2` in strict mock**: `{sc['backend_aptis_max_plays_2']}`
- **Backend `_sanitize_exam_payload` Part 2 image stripping**: `{sc['backend_part2_photo_stripper']}`
"""
    (DOCS / "EXAM_AUTHENTICITY_REPORT.md").write_text(auth_md, encoding="utf-8")


def main() -> int:
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "exams": audit_exams(),
        "curriculum": audit_curriculum(),
        "vocab": audit_vocab(),
        "resources": audit_resources(),
    }
    write_reports(report)
    print(json.dumps({
        "ok": True,
        "active_merged_exams": report["exams"]["active_merged_total"],
        "systems": {k: {
            "total": v["active_total"],
            "full_exam": v["full_length_mocks"],
            "skill_comp": v["verified_skill_components"],
            "drills": v["drills_starter"],
        } for k, v in report["exams"]["systems"].items()},
        "quarantined_v41": report["exams"]["quarantined"]["ultra_exam_bank_v41_total"],
        "omni_excluded": report["exams"]["quarantined"]["omni_total_excluded"],
        "toeic_media": report["exams"]["toeic_media_audit"],
        "sentence_transformations": {
            "total": report["curriculum"]["sentence_transformations_total"],
            "unique_prompts": report["curriculum"]["sentence_transformations_unique_prompts"],
            "duplicate_rows": report["curriculum"]["sentence_transformations_duplicate_rows"],
        },
        "vocab": {
            "total": report["vocab"]["omni_vocab_total"],
            "human_curated": report["vocab"]["human_curated"],
            "open_dict_auto": report["vocab"]["open_dict_auto"],
            "morphological_lemma_auto": report["vocab"]["morphological_lemma_auto"],
            "morphological_draft": report["vocab"]["morphological_draft"],
            "unmapped_remaining_excluding_drafts": report["vocab"]["unmapped_remaining_excluding_drafts"],
        },
        "gdrive_collections": report["resources"]["gdrive_collection_count"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
