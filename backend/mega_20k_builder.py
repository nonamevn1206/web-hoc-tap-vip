from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import urllib.parse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"

EXTERNAL_IMG_RE = re.compile(r"(wikimedia\.org|unsplash\.com|pexels\.com|pixabay\.com)", re.I)

SCENE_PALETTES = [
    ("#1E3A8A", "#38BDF8", "Office & Meeting"),
    ("#065F46", "#34D399", "Park & Nature"),
    ("#4C1D95", "#A78BFA", "Library & Study"),
    ("#9A3412", "#FB923C", "Cafe & Conversation"),
    ("#1E293B", "#60A5FA", "Airport & Travel"),
    ("#831843", "#F472B6", "Classroom & Workshop"),
    ("#0F766E", "#2DD4BF", "City Street & Transit"),
    ("#312E81", "#818CF8", "Presentation & Data"),
]


def build_scene_svg_data_uri(label: str = "", idx: int = 0) -> str:
    c1, c2, default_lbl = SCENE_PALETTES[idx % len(SCENE_PALETTES)]
    clean_lbl = re.sub(r"[^A-Za-z0-9\s,&\-/:.]", "", (label or default_lbl).strip())[:42] or default_lbl
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/>'
        f'</linearGradient></defs>'
        f'<rect width="640" height="360" rx="24" fill="url(#g)"/>'
        f'<circle cx="520" cy="78" r="46" fill="rgba(255,255,255,0.16)"/>'
        f'<circle cx="110" cy="285" r="72" fill="rgba(255,255,255,0.10)"/>'
        f'<path d="M40 275 Q175 180 315 245 T600 225 L600 360 L40 360 Z" fill="rgba(15,23,42,0.22)"/>'
        f'<rect x="52" y="54" width="230" height="34" rx="17" fill="rgba(255,255,255,0.20)"/>'
        f'<text x="72" y="76" font-family="system-ui,Segoe UI,sans-serif" font-size="14" font-weight="700" fill="#FFFFFF">ZOPALISH CBT SCENE</text>'
        f'<text x="52" y="185" font-family="system-ui,Segoe UI,sans-serif" font-size="28" font-weight="800" fill="#FFFFFF">{clean_lbl}</text>'
        f'<text x="52" y="218" font-family="system-ui,Segoe UI,sans-serif" font-size="15" fill="rgba(255,255,255,0.88)">Official Exam Visual Illustration</text>'
        f'</svg>'
    )
    return "data:image/svg+xml;charset=utf-8," + urllib.parse.quote(svg, safe="")


def replace_external_urls(obj, idx_ref: list[int], hint_label: str = "") -> tuple[object, int]:
    changed = 0
    if isinstance(obj, dict):
        lbl = str(obj.get("scene_label") or obj.get("title") or obj.get("topic") or hint_label or "")
        out = {}
        for k, v in obj.items():
            nv, c = replace_external_urls(v, idx_ref, lbl)
            out[k] = nv
            changed += c
        return out, changed
    if isinstance(obj, list):
        out_l = []
        for item in obj:
            nv, c = replace_external_urls(item, idx_ref, hint_label)
            out_l.append(nv)
            changed += c
        return out_l, changed
    if isinstance(obj, str) and EXTERNAL_IMG_RE.search(obj):
        idx_ref[0] += 1
        return build_scene_svg_data_uri(hint_label, idx_ref[0]), 1
    return obj, 0


def clean_gloss(raw: str) -> str:
    if not raw:
        return ""
    part = raw.split(";")[0].split("|")[0].strip()
    part = re.sub(r"^\([^)]{1,28}\)\s*", "", part).strip()
    part = re.sub(r"\s+", " ", part)
    if len(part) > 58:
        part = part[:55].rsplit(" ", 1)[0].strip(" ,;.")
    if len(part) < 2 or part.lower() == "none":
        return ""
    return part


def main() -> None:
    rng = random.Random(20261202)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS arena_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL,
            category TEXT NOT NULL,
            q_type TEXT NOT NULL,
            word TEXT NOT NULL,
            ipa TEXT DEFAULT '',
            prompt TEXT NOT NULL,
            options_json TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation_vi TEXT DEFAULT '',
            cefr TEXT DEFAULT 'B1'
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS exam_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_type TEXT NOT NULL,
            skill TEXT NOT NULL,
            cefr TEXT DEFAULT 'B1',
            exam_set_id INTEGER,
            prompt TEXT NOT NULL,
            options_json TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation_vi TEXT DEFAULT ''
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_arena_level ON arena_questions(level)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_arena_cefr ON arena_questions(cefr)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_exam_q_type ON exam_questions(exam_type, skill)")

    cur.execute("DELETE FROM arena_questions")
    cur.execute("DELETE FROM exam_questions")

    # 1. Build 10,000 arena_questions across A1..C2, IELTS, TOEIC, K12
    band_targets = [
        ("A1", "A1", 1600),
        ("A2", "A2", 1600),
        ("B1", "B1", 1600),
        ("B2", "B2", 1400),
        ("C1", "C1", 900),
        ("C2", "C2", 900),
    ]
    arena_rows: list[tuple] = []

    def build_band_rows(candidates: list[dict], level_label: str, limit_n: int, cat: str) -> list[tuple]:
        meanings_pool = list({c["meaning"] for c in candidates if c["meaning"]})
        words_pool = list({c["word"] for c in candidates})
        if len(meanings_pool) < 6 or len(words_pool) < 6:
            return []
        built = []
        idx = 0
        for item in candidates:
            if len(built) >= limit_n:
                break
            w = item["word"]
            m = item["meaning"]
            ipa = item.get("ipa") or ""
            cefr = item.get("cefr") or "B1"
            ex = item.get("example") or ""
            mode = idx % 3
            if mode == 2 and ex and re.search(rf"\b{re.escape(w)}\b", ex, re.I):
                blanked = re.sub(rf"\b{re.escape(w)}\b", "_____", ex, count=1, flags=re.I)
                wrongs = []
                for _ in range(18):
                    cand_w = rng.choice(words_pool)
                    if cand_w.lower() != w.lower() and cand_w not in wrongs:
                        wrongs.append(cand_w)
                    if len(wrongs) == 3:
                        break
                if len(wrongs) < 3:
                    continue
                opts = [w, *wrongs]
                rng.shuffle(opts)
                built.append((
                    level_label, cat, "context_fill", w, ipa,
                    f'Điền từ phù hợp vào chỗ trống:\n"{blanked}"',
                    json.dumps(opts, ensure_ascii=False),
                    w,
                    f'"{w}" ({ipa or cefr}) nghĩa là: {m}.',
                    cefr,
                ))
            elif idx % 2 == 0:
                wrongs = []
                for _ in range(18):
                    cand_m = rng.choice(meanings_pool)
                    if cand_m != m and cand_m not in wrongs:
                        wrongs.append(cand_m)
                    if len(wrongs) == 3:
                        break
                if len(wrongs) < 3:
                    continue
                opts = [m, *wrongs]
                rng.shuffle(opts)
                built.append((
                    level_label, cat, "en_to_vi", w, ipa,
                    f'Nghĩa tiếng Việt chính xác của "{w}" là gì?',
                    json.dumps(opts, ensure_ascii=False),
                    m,
                    f'"{w}" ({ipa or cefr}) = {m}.',
                    cefr,
                ))
            else:
                wrongs = []
                for _ in range(18):
                    cand_w = rng.choice(words_pool)
                    if cand_w.lower() != w.lower() and cand_w not in wrongs:
                        wrongs.append(cand_w)
                    if len(wrongs) == 3:
                        break
                if len(wrongs) < 3:
                    continue
                opts = [w, *wrongs]
                rng.shuffle(opts)
                built.append((
                    level_label, cat, "vi_to_en", w, ipa,
                    f'Từ tiếng Anh nào có nghĩa là "{m}"?',
                    json.dumps(opts, ensure_ascii=False),
                    w,
                    f'Đáp án đúng là "{w}" ({ipa or cefr}).',
                    cefr,
                ))
            idx += 1
        return built

    for cefr_val, lvl_lbl, target_n in band_targets:
        rows = cur.execute(
            """
            SELECT word, ipa_uk, cefr, meaning_vi, example
            FROM vocab
            WHERE cefr = ? AND meaning_vi != ''
              AND length(word) BETWEEN 3 AND 14
              AND word GLOB '[a-z]*' AND word NOT GLOB '*[^a-z]*'
            ORDER BY length(word) ASC, id ASC
            LIMIT ?
            """,
            (cefr_val, target_n * 3),
        ).fetchall()
        cleaned = []
        seen_w = set()
        for r in rows:
            w = r["word"].strip()
            if w in seen_w:
                continue
            mg = clean_gloss(r["meaning_vi"])
            if not mg:
                continue
            seen_w.add(w)
            cleaned.append({
                "word": w,
                "ipa": (r["ipa_uk"] or "").strip(),
                "cefr": cefr_val,
                "meaning": mg,
                "example": (r["example"] or "").strip(),
            })
        rng.shuffle(cleaned)
        arena_rows.extend(build_band_rows(cleaned, lvl_lbl, target_n, f"CEFR {lvl_lbl}"))

    # IELTS (~700) & TOEIC (~700)
    for track_lvl, cefr_filter, limit_n, min_len in [
        ("IELTS", ("B2", "C1"), 700, 6),
        ("TOEIC", ("B1", "B2"), 700, 4),
    ]:
        rows = cur.execute(
            f"""
            SELECT word, ipa_uk, cefr, meaning_vi, example
            FROM vocab
            WHERE cefr IN (?, ?) AND meaning_vi != ''
              AND length(word) BETWEEN ? AND 14
              AND word GLOB '[a-z]*' AND word NOT GLOB '*[^a-z]*'
            ORDER BY RANDOM()
            LIMIT ?
            """,
            (cefr_filter[0], cefr_filter[1], min_len, limit_n * 3),
        ).fetchall()
        cleaned = []
        seen_w = set()
        for r in rows:
            w = r["word"].strip()
            if w in seen_w:
                continue
            mg = clean_gloss(r["meaning_vi"])
            if not mg:
                continue
            seen_w.add(w)
            cleaned.append({
                "word": w,
                "ipa": (r["ipa_uk"] or "").strip(),
                "cefr": r["cefr"],
                "meaning": mg,
                "example": (r["example"] or "").strip(),
            })
        arena_rows.extend(build_band_rows(cleaned, track_lvl, limit_n, f"{track_lvl} Core"))

    # K12 (~600 from k12_vocab_items)
    k12_rows = cur.execute(
        "SELECT word, ipa, meaning_vi, example_en FROM k12_vocab_items WHERE meaning_vi != '' AND word != ''"
    ).fetchall()
    k12_cands = []
    seen_k12 = set()
    for r in k12_rows:
        w = (r["word"] or "").strip()
        mg = clean_gloss(r["meaning_vi"] or "")
        if not w or not mg or w.lower() in seen_k12:
            continue
        seen_k12.add(w.lower())
        k12_cands.append({
            "word": w,
            "ipa": (r["ipa"] or "").strip(),
            "cefr": "A1",
            "meaning": mg,
            "example": (r["example_en"] or "").strip(),
        })
    rng.shuffle(k12_cands)
    arena_rows.extend(build_band_rows(k12_cands, "K12", 600, "SGK K12 Global Success"))

    cur.executemany(
        """
        INSERT INTO arena_questions (level, category, q_type, word, ipa, prompt, options_json, answer, explanation_vi, cefr)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        arena_rows,
    )

    # 2. Populate exam_questions + replace broken wikimedia/unsplash URLs in exam_sets
    exam_rows = cur.execute(
        "SELECT id, exam_type, skill, cefr, title, content_json, questions_json FROM exam_sets"
    ).fetchall()
    eq_inserts: list[tuple] = []
    idx_ref = [0]
    fixed_sets = 0

    for er in exam_rows:
        eid = er["id"]
        etype = (er["exam_type"] or "IELTS").upper()
        skill = (er["skill"] or "reading").lower()
        cefr = (er["cefr"] or "B2").upper()
        title = er["title"] or etype
        c_raw = er["content_json"] or "{}"
        q_raw = er["questions_json"] or "[]"

        dirty = False
        if EXTERNAL_IMG_RE.search(c_raw):
            try:
                c_obj = json.loads(c_raw)
                c_obj, ch1 = replace_external_urls(c_obj, idx_ref, title)
                if ch1:
                    c_raw = json.dumps(c_obj, ensure_ascii=False)
                    dirty = True
            except Exception:
                pass
        if EXTERNAL_IMG_RE.search(q_raw):
            try:
                q_obj = json.loads(q_raw)
                q_obj, ch2 = replace_external_urls(q_obj, idx_ref, title)
                if ch2:
                    q_raw = json.dumps(q_obj, ensure_ascii=False)
                    dirty = True
            except Exception:
                pass
        if dirty:
            cur.execute("UPDATE exam_sets SET content_json = ?, questions_json = ? WHERE id = ?", (c_raw, q_raw, eid))
            fixed_sets += 1

        try:
            q_list = json.loads(q_raw)
        except Exception:
            q_list = []
        if isinstance(q_list, list):
            for q in q_list:
                if not isinstance(q, dict):
                    continue
                prompt = str(q.get("prompt") or q.get("question") or q.get("stem") or q.get("title") or "").strip()
                if not prompt:
                    continue
                opts = q.get("options") or q.get("choices") or []
                ans = str(q.get("answer") if q.get("answer") is not None else (q.get("correct_answer") or "")).strip()
                exp = str(q.get("explanation_vi") or q.get("explanation") or "").strip()
                eq_inserts.append((
                    etype, skill, cefr, eid, prompt[:400],
                    json.dumps(opts, ensure_ascii=False), ans[:200], exp[:320],
                ))

    cur.executemany(
        """
        INSERT INTO exam_questions (exam_type, skill, cefr, exam_set_id, prompt, options_json, answer, explanation_vi)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        eq_inserts,
    )

    # 3. Top up k12_questions if < 5200 using clean k12_vocab_items
    k12_q_cnt = cur.execute("SELECT COUNT(*) FROM k12_questions").fetchone()[0]
    if k12_q_cnt < 5200:
        unit_items = cur.execute(
            "SELECT unit_id, word, meaning_vi, audio_key FROM k12_vocab_items WHERE meaning_vi != '' AND word != ''"
        ).fetchall()
        meanings_k12 = list({clean_gloss(u["meaning_vi"]) for u in unit_items if clean_gloss(u["meaning_vi"])})
        need = 5250 - k12_q_cnt
        extra_k12 = []
        for u in unit_items:
            if len(extra_k12) >= need:
                break
            mg = clean_gloss(u["meaning_vi"])
            if not mg:
                continue
            wrongs = [m for m in rng.sample(meanings_k12, min(10, len(meanings_k12))) if m != mg][:3]
            if len(wrongs) < 3:
                continue
            opts = [mg, *wrongs]
            rng.shuffle(opts)
            extra_k12.append((
                u["unit_id"], "vocab_mcq", "vocabulary",
                f'Từ "{u["word"]}" trong chương trình SGK có nghĩa là gì?',
                u["word"], json.dumps(opts, ensure_ascii=False), mg,
                f'"{u["word"]}" nghĩa là: {mg}.',
            ))
        cur.executemany(
            """
            INSERT INTO k12_questions (unit_id, q_type, skill, prompt, audio_word, options_json, answer, explanation_vi)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            extra_k12,
        )

    conn.commit()
    cur.execute("VACUUM;")
    conn.commit()

    c_arena = cur.execute("SELECT COUNT(*) FROM arena_questions").fetchone()[0]
    c_exam = cur.execute("SELECT COUNT(*) FROM exam_questions").fetchone()[0]
    c_k12 = cur.execute("SELECT COUNT(*) FROM k12_questions").fetchone()[0]
    total_q = c_arena + c_exam + c_k12

    ext_left = cur.execute(
        """
        SELECT COUNT(*) FROM exam_sets
        WHERE content_json LIKE '%wikimedia%' OR content_json LIKE '%unsplash%'
           OR questions_json LIKE '%wikimedia%' OR questions_json LIKE '%unsplash%'
        """
    ).fetchone()[0]
    user_tbls = [
        r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        if "user" in r[0].lower() or "admin" in r[0].lower()
    ]
    conn.close()
    size_mb = round(os.path.getsize(DB_PATH) / (1024 * 1024), 2)
    print(f"arena_questions={c_arena} | exam_questions={c_exam} | k12_questions={c_k12} | TOTAL={total_q}")
    print(f"fixed_exam_sets_imgs={fixed_sets} | external_img_urls_left={ext_left} | user_tables={len(user_tbls)} | db_mb={size_mb}")


if __name__ == "__main__":
    main()
