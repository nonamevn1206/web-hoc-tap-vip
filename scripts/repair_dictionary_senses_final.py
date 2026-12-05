"""Final Dictionary Sense Repair & Grouped Headword Index Builder.

Safely backs up `data/vocab_vi_overlay.sqlite` first, never mutates `data/omni_english.db`,
fixes `'a'` (plus `'an'`, `'the'`) with explicit `human_curated` senses, quarantines bogus
duplicate POS clones (`10004`, `11683`, `146869` for `'a'`), deduplicates identical
`meaning_vi` across multiple POS rows per headword, and builds indexed
`vocab_senses_grouped` + `vocab_senses_fts` in `data/vocab_vi_overlay.sqlite`.
"""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
OMNI_DB = ROOT / "data" / "omni_english.db"
OVERLAY_DB = ROOT / "data" / "vocab_vi_overlay.sqlite"
BACKUP_DIR = ROOT / "data" / "backups"

CEFR_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}

# Grammatical POS preference when collapsing identical meaning_vi across multiple POS rows.
# Generic catch-all buckets (`common`, `other`, `ielts_trap`, `vern`) sort last.
POS_PRIORITY = {
    "determiner": 1,
    "pronoun": 2,
    "preposition": 3,
    "conjunction": 4,
    "modal": 5,
    "modal auxiliary": 5,
    "be-verb": 6,
    "do-verb": 6,
    "have-verb": 6,
    "interjection": 7,
    "number": 8,
    "phrasal_verb": 9,
    "idiom": 10,
    "noun": 11,
    "verb": 12,
    "adjective": 13,
    "adverb": 14,
    "infinitive-to": 15,
    "common": 90,
    "other": 91,
    "vern": 92,
    "ielts_trap": 95,
}

# Explicit human-curated sense repairs for core function words & articles.
# Tuple: (vocab_id, word, pos, cefr, ipa_uk, ipa_us, meaning_vi, meaning_en, example_en, collocations_vi)
EXPLICIT_CURATED_REPAIRS: list[tuple[int, str, str, str, str, str, str, str, str, str]] = [
    (
        10573,
        "a",
        "determiner",
        "A1",
        "/ə/ (weak), /eɪ/ (strong)",
        "/ə/ (weak), /eɪ/ (strong)",
        "một (mạo từ bất định dùng trước danh từ đếm được số ít bắt đầu bằng phụ âm)",
        "used before singular countable nouns starting with a consonant sound when mentioning someone or something for the first time",
        "I bought a book yesterday.",
        "a book (một cuốn sách); a few (một vài); a lot of (nhiều); once a week (mỗi tuần một lần)",
    ),
    (
        12094,
        "a",
        "noun",
        "A1",
        "/eɪ/",
        "/eɪ/",
        "chữ cái A (chữ đầu bảng chữ cái tiếng Anh); nốt La (trong âm nhạc); điểm A (xuất sắc)",
        "the first letter of the English alphabet; the sixth note of the C major scale; the highest grade in school or university",
        "She got an A on the biology test.",
        "get an A (đạt điểm A); A sharp (nốt La thăng); from A to Z (từ A đến Z)",
    ),
    (
        5081,
        "an",
        "determiner",
        "A1",
        "/ən/ (weak), /æn/ (strong)",
        "/ən/ (weak), /æn/ (strong)",
        "một (mạo từ bất định dùng trước danh từ đếm được số ít bắt đầu bằng âm nguyên âm)",
        "used instead of 'a' before singular countable nouns beginning with a vowel sound",
        "She ate an apple for breakfast.",
        "an apple (một quả táo); an hour (một giờ - âm h câm); an honest person (người trung thực)",
    ),
    (
        125561,
        "the",
        "determiner",
        "A1",
        "/ðə/ (trước phụ âm), /ðiː/ (trước nguyên âm)",
        "/ðə/ (before consonants), /ðiː/ (before vowels)",
        "mạo từ xác định (chỉ người, vật hoặc sự việc đã được xác định cụ thể hoặc duy nhất)",
        "used before nouns to refer to specific or previously mentioned people, things, or unique entities",
        "The sun rises in the east.",
        "the sun (mặt trời); the best (tốt nhất); the United Kingdom (Vương quốc Anh)",
    ),
]

# Bogus duplicate clones to quarantine from search results
QUARANTINED_CLONES: list[tuple[int, str, str, str]] = [
    (10004, "a", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (11683, "a", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (146869, "a", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (251509, "an", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (9911, "an", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (3935, "an", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (241067, "the", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (251483, "the", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (131094, "the", "A1", "bogus_duplicate_pos_clone_quarantined"),
    (135308, "the", "A1", "bogus_duplicate_pos_clone_quarantined"),
]

CURATED_EN_MEANINGS: dict[int, str] = {
    row[0]: row[7] for row in EXPLICIT_CURATED_REPAIRS
}


def map_review_badge(verification_tier: str) -> str:
    if verification_tier == "human_curated":
        return "Đã duyệt thủ công"
    if verification_tier in ("open_dict_auto", "morphological_lemma_auto"):
        return "Tự động xác thực"
    return "Chưa kiểm duyệt"


def normalize_meaning(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def clean_ipa(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith("/") and s.endswith("/"):
        return s
    return s


def parse_collocations(colloc_str: str) -> list[str]:
    if not colloc_str:
        return []
    parts = [p.strip() for p in re.split(r"[;|]+", colloc_str) if p.strip()]
    seen: set[str] = set()
    out: list[str] = []
    for p in parts:
        pl = p.lower()
        if pl not in seen:
            seen.add(pl)
            out.append(p)
    return out[:10]


def infer_pos_clue(meaning_vi: str) -> str | None:
    m = (meaning_vi or "").strip().lower()
    if not m:
        return None
    if m.startswith(("(động từ)", "(v)", "làm cho ", "trở nên ")):
        return "verb"
    if m.startswith(("(tính từ)", "(adj)")):
        return "adjective"
    if m.startswith(("(trạng từ)", "(adv)")):
        return "adverb"
    if m.startswith(("(giới từ)", "(prep)")):
        return "preposition"
    if m.startswith(("(liên từ)", "(conj)")):
        return "conjunction"
    if m.startswith(("(mạo từ)", "(từ hạn định)", "(det)")):
        return "determiner"
    if m.startswith(("(đại từ)", "(pron)")):
        return "pronoun"
    if m.startswith(("(danh từ)", "(n)")):
        return "noun"
    return None


def sense_sort_key(sense: dict, clue_pos: str | None = None) -> tuple:
    tier_rank = {
        "human_curated": 0,
        "open_dict_auto": 1,
        "morphological_lemma_auto": 2,
        "legacy_curriculum": 3,
        "morphological_draft": 4,
        "unreviewed": 5,
        "missing": 6,
    }.get(sense["verification_tier"], 5)
    pos = (sense["pos"] or "other").lower()
    clue_match = 0 if (clue_pos and pos == clue_pos) else 1
    has_vi = 0 if sense["meaning_vi"] else 1
    has_ox = 0 if "#oxford" in (sense.get("tags") or "").lower() else 1
    cefr_rank = CEFR_ORDER.get((sense.get("cefr") or "B2").upper(), 6)
    pos_rank = POS_PRIORITY.get(pos, 50)
    enriched_rank = 0 if sense.get("enriched") else 1
    return (
        0 if sense["verification_tier"] == "human_curated" else 1,
        clue_match,
        has_vi,
        has_ox,
        tier_rank,
        cefr_rank,
        pos_rank,
        enriched_rank,
        sense["source_vocab_id"],
    )


def backup_overlay_db(overlay_path: Path) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"vocab_vi_overlay_before_sense_repair_{ts}.sqlite"
    with closing(sqlite3.connect(str(overlay_path))) as src:
        with closing(sqlite3.connect(str(backup_path))) as dst:
            src.backup(dst)
    with closing(sqlite3.connect(str(backup_path))) as chk:
        res = chk.execute("PRAGMA quick_check").fetchone()
        if not res or res[0] != "ok":
            raise RuntimeError(f"Backup quick_check failed: {res}")
    return backup_path


def main() -> int:
    if not OMNI_DB.exists() or not OVERLAY_DB.exists():
        print("Missing required SQLite databases.", file=sys.stderr)
        return 1

    backup_path = backup_overlay_db(OVERLAY_DB)
    print(f"[backup] Created verified overlay backup: {backup_path} ({backup_path.stat().st_size:,} bytes)")

    with closing(sqlite3.connect(str(OVERLAY_DB))) as ov:
        ov.row_factory = sqlite3.Row

        # 1. Apply explicit human_curated repairs into vocab_vi_repairs
        for vid, word, pos, cefr, ipa_uk, ipa_us, m_vi, _m_en, ex_en, colloc_vi in EXPLICIT_CURATED_REPAIRS:
            ov.execute(
                """
                INSERT INTO vocab_vi_repairs (
                    vocab_id, word, pos, cefr, meaning_vi, ipa_uk, ipa_us,
                    collocations_vi, example_en, provenance, verified,
                    repair_tier, source_name, source_license, lemma_base, verification_tier
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'verified_curated', 'Zopalish Sense Repair Final', 'Original', '', 'human_curated')
                ON CONFLICT(vocab_id) DO UPDATE SET
                    word = excluded.word,
                    pos = excluded.pos,
                    cefr = excluded.cefr,
                    meaning_vi = excluded.meaning_vi,
                    ipa_uk = excluded.ipa_uk,
                    ipa_us = excluded.ipa_us,
                    collocations_vi = excluded.collocations_vi,
                    example_en = excluded.example_en,
                    provenance = excluded.provenance,
                    verified = 1,
                    repair_tier = 'verified_curated',
                    source_name = excluded.source_name,
                    verification_tier = 'human_curated'
                """,
                (vid, word, pos, cefr, m_vi, ipa_uk, ipa_us, colloc_vi, ex_en, "Zopalish Sense Repair Final (human_curated)"),
            )

        # 2. Quarantine bogus duplicate POS clones in vocab_vi_audit_flags
        for vid, word, cefr, reason in QUARANTINED_CLONES:
            ov.execute(
                """
                INSERT INTO vocab_vi_audit_flags (vocab_id, word, cefr, flag_reason)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(vocab_id) DO UPDATE SET
                    word = excluded.word,
                    cefr = excluded.cefr,
                    flag_reason = excluded.flag_reason
                """,
                (vid, word, cefr, reason),
            )
        ov.commit()

        # Load overlay repairs & quarantine flags into RAM
        repairs_by_id: dict[int, dict] = {}
        lemma_to_forms: dict[str, set[str]] = defaultdict(set)
        word_to_lemmas: dict[str, set[str]] = defaultdict(set)
        for r in ov.execute("SELECT * FROM vocab_vi_repairs"):
            d = dict(r)
            repairs_by_id[int(d["vocab_id"])] = d
            lb = str(d.get("lemma_base") or "").strip().lower()
            wl = str(d.get("word") or "").strip().lower()
            if lb and wl and lb != wl:
                lemma_to_forms[lb].add(wl)
                word_to_lemmas[wl].add(lb)

        quarantined_ids: set[int] = set()
        for r in ov.execute("SELECT vocab_id, flag_reason FROM vocab_vi_audit_flags"):
            reason = str(r["flag_reason"] or "")
            if "quarantined" in reason or reason == "non_lexical_or_code":
                quarantined_ids.add(int(r["vocab_id"]))

    # 3. Read omni_english.db read-only and group by headword
    grouped: dict[str, list[dict]] = defaultdict(list)
    total_omni_rows = 0
    skipped_quarantined = 0

    with closing(sqlite3.connect(OMNI_DB.resolve().as_uri() + "?mode=ro", uri=True)) as omni:
        omni.row_factory = sqlite3.Row
        cur = omni.execute(
            "SELECT id, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, audio_uk_url, audio_us_url, tags, enriched FROM vocab"
        )
        for row in cur:
            total_omni_rows += 1
            vid = int(row["id"])
            if vid in quarantined_ids:
                skipped_quarantined += 1
                continue

            raw_word = str(row["word"] or "").strip()
            w_low = raw_word.lower()
            if not w_low:
                continue

            cur_vi = str(row["meaning_vi"] or "").strip()
            cur_en = str(row["meaning_en"] or "").strip()
            cur_ipa_uk = str(row["ipa_uk"] or "").strip()
            cur_ipa_us = str(row["ipa_us"] or "").strip()
            cur_ex = str(row["example"] or "").strip()
            cur_pos = str(row["pos"] or "noun").strip().lower() or "noun"
            cur_cefr = str(row["cefr"] or "B2").strip().upper() or "B2"
            tags = str(row["tags"] or "").strip()
            enriched = int(row["enriched"] or 0)

            rep = repairs_by_id.get(vid)
            rep_tier = str(rep.get("verification_tier") or "") if rep else ""
            colloc_vi = ""

            if rep and rep_tier == "human_curated":
                eff_vi = str(rep["meaning_vi"] or cur_vi).strip()
                eff_pos = str(rep["pos"] or cur_pos).strip().lower()
                eff_cefr = str(rep["cefr"] or cur_cefr).strip().upper()
                eff_ipa_uk = str(rep.get("ipa_uk") or cur_ipa_uk).strip()
                eff_ipa_us = str(rep.get("ipa_us") or cur_ipa_us or eff_ipa_uk).strip()
                eff_ex = str(rep.get("example_en") or cur_ex).strip()
                eff_en = CURATED_EN_MEANINGS.get(vid, cur_en)
                colloc_vi = str(rep.get("collocations_vi") or "").strip()
                v_tier = "human_curated"
            elif rep and (not cur_vi or cur_vi.lower() == w_low or cur_vi.startswith("CEFR ")):
                is_verified = int(rep.get("verified", 1)) == 1
                eff_vi = str(rep["meaning_vi"] or "").strip()
                eff_pos = cur_pos
                eff_cefr = cur_cefr
                eff_ipa_uk = cur_ipa_uk or str(rep.get("ipa_uk") or "").strip()
                eff_ipa_us = cur_ipa_us or str(rep.get("ipa_us") or "").strip() or eff_ipa_uk
                eff_ex = cur_ex or str(rep.get("example_en") or "").strip()
                eff_en = cur_en
                colloc_vi = str(rep.get("collocations_vi") or "").strip()
                r_tier = str(rep.get("repair_tier") or "")
                if rep_tier in ("human_curated", "open_dict_auto", "morphological_lemma_auto", "morphological_draft"):
                    v_tier = rep_tier
                elif r_tier == "verified_open_dict":
                    v_tier = "open_dict_auto"
                elif is_verified:
                    v_tier = "morphological_lemma_auto"
                else:
                    v_tier = "morphological_draft"
            else:
                has_orig = bool(cur_vi and cur_vi.lower() != w_low and not cur_vi.startswith("CEFR "))
                eff_vi = cur_vi if has_orig else ""
                eff_pos = cur_pos
                eff_cefr = cur_cefr
                eff_ipa_uk = cur_ipa_uk
                eff_ipa_us = cur_ipa_us or cur_ipa_uk
                eff_ex = cur_ex
                eff_en = cur_en
                v_tier = "unreviewed" if has_orig else "missing"

            grouped[w_low].append(
                {
                    "source_vocab_id": vid,
                    "word": raw_word,
                    "pos": eff_pos,
                    "cefr": eff_cefr if eff_cefr in CEFR_ORDER else "B2",
                    "ipa_uk": clean_ipa(eff_ipa_uk),
                    "ipa_us": clean_ipa(eff_ipa_us),
                    "syllables": str(row["syllables"] or "").strip(),
                    "phonics_breakdown": str(row["phonics_breakdown"] or "").strip(),
                    "meaning_vi": eff_vi,
                    "meaning_en": eff_en,
                    "example": eff_ex,
                    "collocations_vi": colloc_vi,
                    "audio_uk_url": str(row["audio_uk_url"] or "").strip(),
                    "audio_us_url": str(row["audio_us_url"] or "").strip(),
                    "tags": tags,
                    "enriched": enriched,
                    "verification_tier": v_tier,
                    "review_badge": map_review_badge(v_tier),
                }
            )

    # 4. Deduplicate senses per headword & prepare grouped records
    records: list[tuple] = []
    collapsed_duplicate_rows = 0
    tier_counts: dict[str, int] = defaultdict(int)
    badge_counts: dict[str, int] = defaultdict(int)

    for w_low in sorted(grouped.keys()):
        raw_senses = grouped[w_low]

        # Group by normalized meaning_vi (and empty meaning_vi by meaning_en)
        by_meaning: dict[str, list[dict]] = defaultdict(list)
        for s in raw_senses:
            norm_vi = normalize_meaning(s["meaning_vi"])
            norm_en = normalize_meaning(s["meaning_en"])
            key = f"vi:{norm_vi}" if norm_vi else (f"en:{norm_en}" if norm_en else "__empty__")
            by_meaning[key].append(s)

        deduped_senses: list[dict] = []
        for m_key, candidates in by_meaning.items():
            if len(candidates) > 1:
                collapsed_duplicate_rows += len(candidates) - 1
            clue_pos = infer_pos_clue(candidates[0]["meaning_vi"])
            candidates.sort(key=lambda s: sense_sort_key(s, clue_pos=clue_pos))
            best = dict(candidates[0])
            # Merge missing metadata (e.g. IPA/example/tags/audio) from siblings before discarding duplicates
            merged_tags: set[str] = set()
            for c in candidates:
                for t in (c.get("tags") or "").split():
                    if t.startswith("#"):
                        merged_tags.add(t.lower())
                if not best["ipa_uk"] and c["ipa_uk"]:
                    best["ipa_uk"] = c["ipa_uk"]
                if not best["ipa_us"] and c["ipa_us"]:
                    best["ipa_us"] = c["ipa_us"]
                if not best["example"] and c["example"]:
                    best["example"] = c["example"]
                if not best["meaning_en"] and c["meaning_en"]:
                    best["meaning_en"] = c["meaning_en"]
                if not best["collocations_vi"] and c["collocations_vi"]:
                    best["collocations_vi"] = c["collocations_vi"]
                if not best["audio_uk_url"] and c["audio_uk_url"]:
                    best["audio_uk_url"] = c["audio_uk_url"]
                if not best["audio_us_url"] and c["audio_us_url"]:
                    best["audio_us_url"] = c["audio_us_url"]
            best["tags"] = " ".join(sorted(merged_tags))
            deduped_senses.append(best)

        # Drop pure __empty__ sense if the headword already has at least one populated sense
        if len(deduped_senses) > 1:
            non_empty = [s for s in deduped_senses if s["meaning_vi"] or s["meaning_en"]]
            if non_empty:
                deduped_senses = non_empty

        # Sort deduplicated senses: human_curated first, real POS before ielts_trap, lower CEFR first
        deduped_senses.sort(key=lambda s: sense_sort_key(s))

        # Keep clean compact sense dicts for JSON storage
        primary = deduped_senses[0]
        all_pos: list[str] = []
        all_tags: set[str] = set()
        collocations: list[str] = []
        seen_colloc: set[str] = set()
        vi_parts: list[str] = []
        en_parts: list[str] = []
        clean_senses: list[dict] = []

        for s in deduped_senses:
            if s["pos"] and s["pos"] not in all_pos:
                all_pos.append(s["pos"])
            for t in (s.get("tags") or "").split():
                if t.startswith("#"):
                    all_tags.add(t.lower())
            for c in parse_collocations(s.get("collocations_vi", "")):
                if c.lower() not in seen_colloc:
                    seen_colloc.add(c.lower())
                    collocations.append(c)
            if s["meaning_vi"] and s["meaning_vi"] not in vi_parts:
                vi_parts.append(s["meaning_vi"])
            if s["meaning_en"] and s["meaning_en"] not in en_parts:
                en_parts.append(s["meaning_en"])
            clean_senses.append(
                {
                    "vocab_id": s["source_vocab_id"],
                    "pos": s["pos"],
                    "cefr": s["cefr"],
                    "ipa_uk": s["ipa_uk"],
                    "ipa_us": s["ipa_us"],
                    "meaning_vi": s["meaning_vi"],
                    "meaning_en": s["meaning_en"],
                    "example": s["example"],
                    "collocations": parse_collocations(s.get("collocations_vi", "")),
                    "verification_tier": s["verification_tier"],
                    "review_badge": s["review_badge"],
                }
            )

        # Build word_forms from lemma relationships
        word_forms: list[dict[str, str]] = []
        seen_wf: set[str] = {w_low}
        for lb in sorted(word_to_lemmas.get(w_low, set())):
            if lb not in seen_wf:
                seen_wf.add(lb)
                word_forms.append({"word": lb, "relation": "base_lemma"})
            for sib in sorted(lemma_to_forms.get(lb, set())):
                if sib not in seen_wf and len(word_forms) < 12:
                    seen_wf.add(sib)
                    word_forms.append({"word": sib, "relation": "related_form"})
        for inf in sorted(lemma_to_forms.get(w_low, set())):
            if inf not in seen_wf and len(word_forms) < 12:
                seen_wf.add(inf)
                word_forms.append({"word": inf, "relation": "inflection"})

        head_tier = primary["verification_tier"]
        head_badge = primary["review_badge"]
        tier_counts[head_tier] += 1
        badge_counts[head_badge] += 1

        is_clean = 1 if re.fullmatch(r"[a-z][a-z'\-]*", w_low) else 0
        meaning_vi_summary = primary["meaning_vi"] or (vi_parts[0] if vi_parts else "")
        meaning_en_summary = primary["meaning_en"] or (en_parts[0] if en_parts else "")

        records.append(
            (
                w_low,
                primary["word"],
                primary["source_vocab_id"],
                primary["pos"],
                json.dumps(all_pos, ensure_ascii=False),
                primary["cefr"],
                primary["ipa_uk"],
                primary["ipa_us"],
                primary["syllables"],
                primary["phonics_breakdown"],
                meaning_vi_summary,
                meaning_en_summary,
                primary["example"],
                primary["audio_uk_url"],
                primary["audio_us_url"],
                json.dumps(collocations, ensure_ascii=False),
                json.dumps(word_forms, ensure_ascii=False),
                json.dumps(clean_senses, ensure_ascii=False),
                len(clean_senses),
                " ".join(sorted(all_tags)),
                head_tier,
                head_badge,
                1 if meaning_vi_summary else 0,
                is_clean,
                " | ".join(vi_parts),
                " | ".join(en_parts),
                " ".join(all_pos),
            )
        )

    # 5. Write vocab_senses_grouped & vocab_senses_fts into vocab_vi_overlay.sqlite
    with closing(sqlite3.connect(str(OVERLAY_DB))) as ov:
        ov.row_factory = sqlite3.Row
        ov.execute("DROP TABLE IF EXISTS vocab_senses_fts")
        ov.execute("DROP TABLE IF EXISTS vocab_senses_grouped")
        ov.execute(
            """
            CREATE TABLE vocab_senses_grouped (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word_lower TEXT NOT NULL UNIQUE,
                word TEXT NOT NULL,
                primary_vocab_id INTEGER,
                primary_pos TEXT NOT NULL,
                pos_list_json TEXT NOT NULL,
                cefr TEXT NOT NULL,
                ipa_uk TEXT DEFAULT '',
                ipa_us TEXT DEFAULT '',
                syllables TEXT DEFAULT '',
                phonics_breakdown TEXT DEFAULT '',
                meaning_vi_summary TEXT NOT NULL DEFAULT '',
                meaning_en_summary TEXT DEFAULT '',
                example_summary TEXT DEFAULT '',
                audio_uk_url TEXT DEFAULT '',
                audio_us_url TEXT DEFAULT '',
                collocations_json TEXT NOT NULL DEFAULT '[]',
                word_forms_json TEXT NOT NULL DEFAULT '[]',
                senses_json TEXT NOT NULL DEFAULT '[]',
                sense_count INTEGER NOT NULL DEFAULT 1,
                tags TEXT DEFAULT '',
                verification_tier TEXT NOT NULL DEFAULT 'unreviewed',
                review_badge TEXT NOT NULL DEFAULT 'Chưa kiểm duyệt',
                has_vi INTEGER NOT NULL DEFAULT 0,
                is_clean_headword INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        ov.execute(
            """
            CREATE VIRTUAL TABLE vocab_senses_fts USING fts5(
                word_lower,
                word,
                meaning_vi_all,
                meaning_en_all,
                pos_all,
                tags,
                tokenize='unicode61'
            )
            """
        )

        # Insert in batches
        for idx, rec in enumerate(records, start=1):
            (
                w_low,
                word,
                pvid,
                ppos,
                pos_json,
                cefr,
                ipa_uk,
                ipa_us,
                syl,
                phon,
                mvi_sum,
                men_sum,
                ex_sum,
                aud_uk,
                aud_us,
                col_json,
                wf_json,
                senses_json,
                scount,
                tags,
                v_tier,
                r_badge,
                has_vi,
                is_clean,
                vi_all,
                en_all,
                pos_all,
            ) = rec
            ov.execute(
                """
                INSERT INTO vocab_senses_grouped (
                    id, word_lower, word, primary_vocab_id, primary_pos, pos_list_json,
                    cefr, ipa_uk, ipa_us, syllables, phonics_breakdown,
                    meaning_vi_summary, meaning_en_summary, example_summary,
                    audio_uk_url, audio_us_url, collocations_json, word_forms_json,
                    senses_json, sense_count, tags, verification_tier, review_badge,
                    has_vi, is_clean_headword
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    idx, w_low, word, pvid, ppos, pos_json,
                    cefr, ipa_uk, ipa_us, syl, phon,
                    mvi_sum, men_sum, ex_sum,
                    aud_uk, aud_us, col_json, wf_json,
                    senses_json, scount, tags, v_tier, r_badge,
                    has_vi, is_clean,
                ),
            )
            ov.execute(
                """
                INSERT INTO vocab_senses_fts (rowid, word_lower, word, meaning_vi_all, meaning_en_all, pos_all, tags)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (idx, w_low, word, vi_all, en_all, pos_all, tags),
            )

        ov.execute("CREATE INDEX idx_vsg_word ON vocab_senses_grouped(word_lower)")
        ov.execute("CREATE INDEX idx_vsg_cefr ON vocab_senses_grouped(cefr, has_vi)")
        ov.execute("CREATE INDEX idx_vsg_pos ON vocab_senses_grouped(primary_pos, cefr)")
        ov.execute("CREATE INDEX idx_vsg_tier ON vocab_senses_grouped(verification_tier)")
        ov.execute("CREATE INDEX idx_vsg_rank ON vocab_senses_grouped(has_vi DESC, is_clean_headword DESC, cefr ASC, length(word_lower) ASC)")
        ov.execute("ANALYZE")
        qc = ov.execute("PRAGMA quick_check").fetchone()
        ov.commit()
        if not qc or qc[0] != "ok":
            raise RuntimeError(f"Overlay DB quick_check failed after build: {qc}")

        a_row = ov.execute("SELECT word, primary_pos, pos_list_json, sense_count, verification_tier, review_badge, senses_json FROM vocab_senses_grouped WHERE word_lower = 'a'").fetchone()

    print(f"[done] omni_english.db.vocab total rows: {total_omni_rows:,}")
    print(f"[done] Quarantined rows excluded: {skipped_quarantined:,}")
    print(f"[done] Duplicate POS rows collapsed: {collapsed_duplicate_rows:,}")
    print(f"[done] Grouped unique headwords in vocab_senses_grouped: {len(records):,}")
    print("[done] Tier breakdown:", dict(sorted(tier_counts.items())))
    print("[done] Badge breakdown:", dict(sorted(badge_counts.items())))
    if a_row:
        print("[verify 'a']:", dict(a_row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
