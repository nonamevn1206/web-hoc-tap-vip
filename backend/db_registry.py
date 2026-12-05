"""Centralized Unified Database & Asset Registry for Zopalish Master V4.2.

Manages consistent read-only access, table validation, and readiness checks across:
1. data/omni_english.db (base curriculum, 261k+ vocab FTS5, immersion stories/podcasts, IPA)
2. data/aptis_practice.sqlite (verified Aptis / IELTS / TOEIC S&W / Cambridge practice overrides)
3. data/ultra_exam_bank.sqlite (Master V4.2 quality-gated exam suites & components)
4. data/vocab_vi_overlay.sqlite (open-licensed Vietnamese repairs & morphology audit flags)
5. data/ultra_curriculum.sqlite (Writing Academy, Sentence Transformations, Grammar, K12, ESP)
6. data/resource_registry.sqlite (Drive discovery & private-resource copyright gate metadata)
"""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
WEB_DIR = PROJECT_ROOT / "web_portal"

DB_SPECS: dict[str, dict[str, Any]] = {
    "omni_english": {
        "path": DATA_DIR / "omni_english.db",
        "required": True,
        "role": "Core 261k+ vocab, IPA, base exams, stories, podcasts, music, K12 units",
    },
    "aptis_practice": {
        "path": DATA_DIR / "aptis_practice.sqlite",
        "required": True,
        "role": "Verified Aptis, IELTS Writing, TOEIC S&W, Cambridge A2 Key overrides",
    },
    "ultra_exam_bank": {
        "path": DATA_DIR / "ultra_exam_bank.sqlite",
        "required": False,
        "role": "Master V4.2 quality-gated exam sets (review_state='verified' filter)",
    },
    "vocab_vi_overlay": {
        "path": DATA_DIR / "vocab_vi_overlay.sqlite",
        "required": True,
        "role": "Open-licensed Vietnamese vocabulary overlay & audit flags",
    },
    "ultra_curriculum": {
        "path": DATA_DIR / "ultra_curriculum.sqlite",
        "required": True,
        "role": "Writing Academy, Transformations, Pre-A1..C2 Grammar, 13 K12 Stages, Knowledge ESP",
    },
    "resource_registry": {
        "path": DATA_DIR / "resource_registry.sqlite",
        "required": False,
        "role": "Google Drive discovery & copyright-gate metadata (no copyrighted files served)",
    },
}

ELIGIBLE_ASSET_DIRS = (
    WEB_DIR / "vendor",
    WEB_DIR / "assets" / "v05" / "photos",
    WEB_DIR / "assets" / "v05" / "audio",
    WEB_DIR / "assets" / "master-practice",
    WEB_DIR / "assets" / "ielts-writing",
    WEB_DIR / "assets" / "aptis-audio",
    WEB_DIR / "assets" / "aptis-speaking",
    WEB_DIR / "assets" / "toeic-speaking",
    WEB_DIR / "assets" / "cambridge-speaking",
    WEB_DIR / "assets" / "v42-speech",
    WEB_DIR / "assets" / "v43-photos",
    WEB_DIR / "assets" / "v43-speech",
)


def inspect_db_layers(check_integrity: bool = False) -> dict[str, Any]:
    layers: dict[str, Any] = {}
    all_required_ok = True
    for name, spec in DB_SPECS.items():
        p: Path = spec["path"]
        exists = p.is_file()
        entry: dict[str, Any] = {
            "exists": exists,
            "required": bool(spec["required"]),
            "size_kb": round(p.stat().st_size / 1024, 1) if exists else 0.0,
            "role": spec["role"],
        }
        if exists:
            try:
                with closing(sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)) as c:
                    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
                    entry["tables"] = len(tables)
                    if check_integrity:
                        entry["integrity"] = c.execute("PRAGMA integrity_check").fetchone()[0]
                    if name == "vocab_vi_overlay":
                        entry["verified_repairs"] = c.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=1").fetchone()[0]
                        entry["draft_repairs"] = c.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=0").fetchone()[0]
                    elif name == "ultra_exam_bank":
                        cols = {r[1] for r in c.execute("PRAGMA table_info(exam_sets)")}
                        if "review_state" in cols:
                            entry["verified_exams"] = c.execute("SELECT COUNT(*) FROM exam_sets WHERE COALESCE(review_state,'verified')='verified'").fetchone()[0]
                            entry["quarantined_exams"] = c.execute("SELECT COUNT(*) FROM exam_sets WHERE COALESCE(review_state,'verified')<>'verified'").fetchone()[0]
                        else:
                            entry["verified_exams"] = c.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0]
                            entry["quarantined_exams"] = 0
                    elif name == "aptis_practice":
                        entry["rows"] = c.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0]
                    elif name == "ultra_curriculum":
                        entry["writing_lessons"] = c.execute("SELECT COUNT(*) FROM writing_academy_lessons").fetchone()[0]
                        entry["transformations"] = c.execute("SELECT COUNT(*) FROM sentence_transformations").fetchone()[0]
            except Exception as exc:
                entry["error"] = str(exc)[:160]
                if spec["required"]:
                    all_required_ok = False
        elif spec["required"]:
            all_required_ok = False
        layers[name] = entry

    vendor_ok = all((WEB_DIR / "vendor" / f).is_file() for f in ("tailwindcss.js", "lucide.min.js", "chart.umd.min.js"))
    media_dirs_present = sum(1 for d in ELIGIBLE_ASSET_DIRS if d.is_dir())
    return {
        "ready": all_required_ok and vendor_ok,
        "layers": layers,
        "vendor_offline_bundle": vendor_ok,
        "eligible_media_dirs": media_dirs_present,
    }
