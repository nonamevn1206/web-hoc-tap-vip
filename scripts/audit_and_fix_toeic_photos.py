"""
Zopalish V5.0 — TOEIC Part 1 & Exam Photo Placeholder + Official Label Fixer.

Scans `data/omni_english.db` (`exam_sets`, `exam_questions`, `grammar_modules`),
replaces inline `data:image/svg+xml` placeholders and text-only banner labels
("Office Lobby", "Warehouse forklift operation") with matched CC0/CC-BY photos
from `web_portal/assets/v43-photos/photos_manifest.json`, and replaces
unsupported "Official ..." exam branding strings with "Practice".
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
OMNI_DB = ROOT / "data" / "omni_english.db"
MANIFEST = ROOT / "web_portal" / "assets" / "v43-photos" / "photos_manifest.json"

OFFICIAL_REPLACEMENTS = [
    (re.compile(r"\bOfficial\s+TOEIC\b", re.IGNORECASE), "TOEIC Practice"),
    (re.compile(r"\bOfficial\s+IELTS\b", re.IGNORECASE), "IELTS Practice"),
    (re.compile(r"\bOfficial\s+Cambridge\b", re.IGNORECASE), "Cambridge A2 Key Practice"),
    (re.compile(r"\bOfficial\s+Aptis\b", re.IGNORECASE), "Aptis ESOL Practice"),
    (re.compile(r"\bAptis\s+ESOL\s+Official\b", re.IGNORECASE), "Aptis ESOL Practice"),
]


def _load_manifest() -> dict[str, dict[str, Any]]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {str(d["id"]): d for d in data if isinstance(d, dict) and d.get("id")}
    return data if isinstance(data, dict) else {}


def _pick_photo(text_hint: str, photos: dict[str, dict[str, Any]], idx_hint: int = 0) -> dict[str, Any]:
    low = (text_hint or "").lower()
    rules = [
        (["warehouse", "forklift", "cargo", "harbor", "shipping", "box", "crate"], "cargo_harbor"),
        (["hotel", "lobby", "reception", "front desk"], "hotel_lobby"),
        (["office", "meeting", "conference", "desk", "presentation", "printer"], "office_meeting"),
        (["cafe", "coffee", "restaurant", "dining", "waiter"], "cafe_dining"),
        (["bakery", "bread", "pastry"], "bakery_counter"),
        (["kitchen", "chef", "cooking"], "commercial_kitchen"),
        (["train", "platform", "station", "rail"], "train_platform"),
        (["subway", "metro"], "subway_station"),
        (["airport", "terminal", "flight", "boarding", "luggage"], "airport_terminal"),
        (["library", "bookshelf", "reading"], "library_reading"),
        (["bookstore", "bookshop"], "bookstore_aisle"),
        (["supermarket", "grocery", "aisle", "cart"], "supermarket_aisle"),
        (["hospital", "clinic", "doctor", "patient"], "hospital_clinic"),
        (["pharmacy", "medicine"], "pharmacy_counter"),
        (["park", "bench", "garden", "picnic"], "park_bench"),
        (["construction", "helmet", "scaffold", "worker"], "construction_site"),
        (["lab", "science", "microscope"], "science_lab"),
        (["museum", "gallery", "painting"], "museum_gallery"),
    ]
    for kws, pid in rules:
        if any(k in low for k in kws) and pid in photos:
            return photos[pid]
    fallback_ids = ["office_meeting", "cargo_harbor", "library_reading", "train_platform", "cafe_dining", "hotel_lobby"]
    available = [photos[k] for k in fallback_ids if k in photos] or list(photos.values())
    return available[idx_hint % len(available)]


def _clean_official(s: str) -> str:
    out = s
    for pat, repl in OFFICIAL_REPLACEMENTS:
        out = pat.sub(repl, out)
    return out


def _clean_banner_prompt(p: str) -> str:
    out = re.sub(r"Office\s+Lobby", "Office Conference Scene", p, flags=re.IGNORECASE)
    out = re.sub(r"Warehouse\s+forklift\s*(operation)?", "Harbor Cargo & Warehouse Scene", out, flags=re.IGNORECASE)
    return _clean_official(out)


def _walk_fix_json(obj: Any, photos: dict[str, dict[str, Any]], counter: list[int]) -> Any:
    if isinstance(obj, list):
        return [_walk_fix_json(item, photos, counter) for item in obj]
    if isinstance(obj, dict):
        d = {k: _walk_fix_json(v, photos, counter) for k, v in obj.items()}
        img = str(d.get("image_url") or "")
        hint = " ".join([
            str(d.get("prompt") or ""),
            str(d.get("image_caption") or ""),
            str(d.get("answer") or ""),
            str(d.get("explanation_vi") or ""),
        ])
        if img.startswith("data:image/svg") or "svg+xml" in img or (not img and any(k in hint.lower() for k in ("office lobby", "warehouse forklift", "tranh mô tả"))):
            ph = _pick_photo(hint, photos, counter[0])
            counter[0] += 1
            d["image_url"] = ph["url"]
            d["photo_credit"] = f"{ph.get('credit', 'Wikimedia Commons')} ({ph.get('license', 'CC0/CC-BY')})"
            d["photo_source"] = ph.get("source_url", "")
            if not d.get("image_caption") or "Office Lobby" in str(d.get("image_caption")):
                d["image_caption"] = ph.get("scene_desc", "")
        if isinstance(d.get("prompt"), str):
            d["prompt"] = _clean_banner_prompt(d["prompt"])
        if isinstance(d.get("title"), str):
            d["title"] = _clean_official(d["title"])
        return d
    if isinstance(obj, str):
        if obj.startswith("data:image/svg") or "svg+xml" in obj:
            ph = _pick_photo(obj, photos, counter[0])
            counter[0] += 1
            return ph["url"]
        return _clean_banner_prompt(obj)
    return obj


def main() -> None:
    if not OMNI_DB.exists():
        raise FileNotFoundError(f"Missing {OMNI_DB}")
    photos = _load_manifest()
    if not photos:
        raise RuntimeError("photos_manifest.json is empty")

    conn = sqlite3.connect(str(OMNI_DB), timeout=15)
    conn.row_factory = sqlite3.Row
    fixed_sets = 0
    fixed_eq = 0
    fixed_gr = 0
    counter = [0]

    for row in conn.execute("SELECT id, title, content_json, questions_json FROM exam_sets").fetchall():
        rid = row["id"]
        title = str(row["title"] or "")
        cjson = str(row["content_json"] or "")
        qjson = str(row["questions_json"] or "")

        low_all = (cjson + "\n" + qjson).lower()
        needs = (
            "svg+xml" in low_all
            or "office lobby" in low_all
            or "warehouse forklift" in low_all
            or any(pat.search(x) for x in (title, cjson, qjson) for pat, _ in OFFICIAL_REPLACEMENTS)
        )
        if not needs:
            continue

        new_title = _clean_official(title)
        try:
            new_c = json.dumps(_walk_fix_json(json.loads(cjson), photos, counter), ensure_ascii=False) if cjson.strip() else cjson
        except Exception:
            new_c = _clean_banner_prompt(cjson)
        try:
            new_q = json.dumps(_walk_fix_json(json.loads(qjson), photos, counter), ensure_ascii=False) if qjson.strip() else qjson
        except Exception:
            new_q = _clean_banner_prompt(qjson)

        conn.execute(
            "UPDATE exam_sets SET title = ?, content_json = ?, questions_json = ? WHERE id = ?",
            (new_title, new_c, new_q, rid),
        )
        fixed_sets += 1

    for row in conn.execute("SELECT id, prompt FROM exam_questions WHERE prompt LIKE '%svg+xml%' OR prompt LIKE '%Office Lobby%' OR prompt LIKE '%Warehouse forklift%' OR lower(prompt) LIKE '%official %'").fetchall():
        new_p = _clean_banner_prompt(str(row["prompt"] or ""))
        if new_p != row["prompt"]:
            conn.execute("UPDATE exam_questions SET prompt = ? WHERE id = ?", (new_p, row["id"]))
            fixed_eq += 1

    for row in conn.execute("SELECT id, examples_json FROM grammar_modules WHERE lower(examples_json) LIKE '%official %'").fetchall():
        new_ex = _clean_official(str(row["examples_json"] or ""))
        if new_ex != row["examples_json"]:
            conn.execute("UPDATE grammar_modules SET examples_json = ? WHERE id = ?", (new_ex, row["id"]))
            fixed_gr += 1

    conn.commit()

    # Post-audit verification
    rem_svg = conn.execute(
        "SELECT COUNT(*) FROM exam_sets WHERE content_json LIKE '%svg+xml%' OR questions_json LIKE '%svg+xml%' OR content_json LIKE '%Office Lobby%' OR questions_json LIKE '%Office Lobby%'"
    ).fetchone()[0]
    rem_eq_svg = conn.execute(
        "SELECT COUNT(*) FROM exam_questions WHERE prompt LIKE '%svg+xml%' OR prompt LIKE '%Office Lobby%' OR prompt LIKE '%Warehouse forklift%'"
    ).fetchone()[0]
    rem_off = conn.execute(
        "SELECT COUNT(*) FROM exam_sets WHERE lower(title || content_json || questions_json) LIKE '%official toeic%' OR lower(title || content_json || questions_json) LIKE '%official ielts%' OR lower(title || content_json || questions_json) LIKE '%official cambridge%' OR lower(title || content_json || questions_json) LIKE '%official aptis%' OR lower(title || content_json || questions_json) LIKE '%aptis esol official%'"
    ).fetchone()[0]
    conn.close()

    print(json.dumps({
        "ok": rem_svg == 0 and rem_eq_svg == 0 and rem_off == 0,
        "photos_replaced": counter[0],
        "fixed_exam_sets": fixed_sets,
        "fixed_exam_questions": fixed_eq,
        "fixed_grammar_modules": fixed_gr,
        "remaining_svg_or_lobby_sets": rem_svg,
        "remaining_svg_or_lobby_eq": rem_eq_svg,
        "remaining_official_labels": rem_off,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
