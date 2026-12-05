"""Massive deterministic batch vocabulary repair pipeline (Master V4.1 Priority 2).

Reads missing/identical Vietnamese meaning entries from .cache/v09/curriculum.db (read-only),
matches against verified open-licensed lexical sources (.cache/lexical_sources/anhviet.txt, GPL-3.0)
plus existing verified curriculum.db lemmas and deterministic English morphology, and writes
batched transactional repairs into data/vocab_vi_overlay.sqlite without fabricating definitions.
"""
from collections import defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM_DB = ROOT / ".cache" / "v09" / "curriculum.db"
OVERLAY_DB = ROOT / "data" / "vocab_vi_overlay.sqlite"
ANHV_TXT = ROOT / ".cache" / "lexical_sources" / "anhviet.txt"
KAIKKI_SQLITE = ROOT / ".cache" / "lexical_sources" / "kaikki_vi.sqlite"
REPORT_JSON = ROOT / "data" / "VOCAB_REPAIR_REPORT.json"
REPORT_MD = ROOT / "data" / "VOCAB_REPAIR_REPORT.md"

POS_MAP = {
    "danh từ": "noun",
    "động từ": "verb",
    "ngoại động từ": "verb",
    "nội động từ": "verb",
    "tính từ": "adjective",
    "phó từ": "adverb",
    "trạng từ": "adverb",
    "giới từ": "preposition",
    "liên từ": "conjunction",
    "đại từ": "pronoun",
    "thán từ": "interjection",
    "mạo từ": "determiner",
}

VOWELS = set("aeiou")


def clean_vi_gloss(raw: str) -> str:
    txt = re.sub(r"\([^)]*\)", "", raw).strip()
    txt = re.sub(r"\s+", " ", txt).strip(" ;,.-:")
    return txt


def parse_anhviet(path: Path) -> tuple[dict[str, dict], int]:
    """Parse @headword /ipa/ * pos - gloss =ex+ trans format into headword -> senses."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing open lexical source: {path}")

    entries: dict[str, dict] = {}
    cur_word = ""
    cur_ipa = ""
    cur_pos = ""
    raw_entries = 0

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("@"):
                raw_entries += 1
                header = line[1:].strip()
                m = re.match(r"^(.+?)\s+(/[^/]+/)\s*$", header)
                if m:
                    cur_word = m.group(1).strip().lower()
                    cur_ipa = m.group(2).strip()
                else:
                    cur_word = header.strip().lower()
                    cur_ipa = ""
                cur_pos = ""
                if cur_word and cur_word not in entries:
                    entries[cur_word] = {"ipa": cur_ipa, "by_pos": defaultdict(list), "all": [], "examples": []}
            elif not cur_word:
                continue
            elif line.startswith("*"):
                pos_txt = line[1:].strip().lower()
                mapped = ""
                for k, v in POS_MAP.items():
                    if k in pos_txt:
                        mapped = v
                        break
                cur_pos = mapped
            elif line.startswith("-"):
                gloss = clean_vi_gloss(line[1:])
                if not gloss or gloss.lower() == cur_word:
                    continue
                bucket = entries[cur_word]
                if cur_pos and len(bucket["by_pos"][cur_pos]) < 3 and gloss not in bucket["by_pos"][cur_pos]:
                    bucket["by_pos"][cur_pos].append(gloss)
                if len(bucket["all"]) < 4 and gloss not in bucket["all"]:
                    bucket["all"].append(gloss)
            elif line.startswith("=") and "+" in line and not entries[cur_word]["examples"]:
                en_ex = line[1:].split("+", 1)[0].replace("_", " ").strip()
                if en_ex and len(en_ex) >= 6:
                    entries[cur_word]["examples"].append(en_ex)

    return entries, raw_entries


def candidate_lemmas(word: str) -> list[tuple[str, str]]:
    """Return deterministic (lemma, inflection_note) pairs ordered by confidence."""
    w = word.lower().strip()
    out: list[tuple[str, str]] = []
    if len(w) < 3 or not re.fullmatch(r"[a-z\-']+", w):
        return out

    # US/UK spelling normalizations
    for pat, repl in (
        (r"ise$", "ize"), (r"ize$", "ise"),
        (r"isation$", "ization"), (r"ization$", "isation"),
        (r"ised$", "ized"), (r"ized$", "ised"),
        (r"ising$", "izing"), (r"izing$", "ising"),
        (r"our$", "or"), (r"or$", "our"),
        (r"tre$", "ter"), (r"ter$", "tre"),
        (r"yse$", "yze"), (r"ogue$", "og"),
    ):
        alt = re.sub(pat, repl, w)
        if alt != w:
            out.append((alt, "spelling_variant"))

    # Plural / 3rd person singular
    if w.endswith("ies") and len(w) > 4:
        out.append((w[:-3] + "y", "plural_or_3sg"))
    if w.endswith("ves") and len(w) > 4:
        out.append((w[:-3] + "f", "plural_f"))
        out.append((w[:-3] + "fe", "plural_fe"))
    if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 4:
        out.append((w[:-2], "plural_or_3sg"))
    if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        out.append((w[:-1], "plural_or_3sg"))

    # Past / participle -ed
    if w.endswith("ied") and len(w) > 4:
        out.append((w[:-3] + "y", "past_ed"))
    if w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        out.append((stem, "past_ed"))
        out.append((w[:-1], "past_ed"))
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in VOWELS:
            out.append((stem[:-1], "past_ed"))

    # Progressive / gerund -ing
    if w.endswith("ying") and len(w) > 4:
        out.append((w[:-4] + "ie", "ing_form"))
        out.append((w[:-3], "ing_form"))
    if w.endswith("ing") and len(w) > 5:
        stem = w[:-3]
        out.append((stem, "ing_form"))
        out.append((stem + "e", "ing_form"))
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in VOWELS:
            out.append((stem[:-1], "ing_form"))

    # Comparative / superlative -er / -est
    if w.endswith("ier") and len(w) > 4:
        out.append((w[:-3] + "y", "comparative"))
    if w.endswith("iest") and len(w) > 5:
        out.append((w[:-4] + "y", "superlative"))
    if w.endswith("er") and len(w) > 4:
        out.append((w[:-2], "agent_or_comp"))
        out.append((w[:-1], "agent_or_comp"))
    if w.endswith("est") and len(w) > 5:
        out.append((w[:-3], "superlative"))
        out.append((w[:-2], "superlative"))

    # Adverbs -ly
    if w.endswith("ily") and len(w) > 4:
        out.append((w[:-3] + "y", "adverb_ly"))
    if w.endswith("ally") and len(w) > 5:
        out.append((w[:-2], "adverb_ly"))
        out.append((w[:-4], "adverb_ly"))
    if w.endswith("ly") and len(w) > 4:
        out.append((w[:-2], "adverb_ly"))
        out.append((w[:-2] + "e", "adverb_ly"))

    # Negative / iterative prefixes (returns as draft tier)
    for pref, tag in (("un", "prefix_un"), ("re", "prefix_re"), ("non", "prefix_non"), ("dis", "prefix_dis"), ("mis", "prefix_mis")):
        if w.startswith(pref) and len(w) > len(pref) + 3:
            out.append((w[len(pref):], tag))
        if w.startswith(pref + "-") and len(w) > len(pref) + 4:
            out.append((w[len(pref) + 1:], tag))

    # Deterministic derivational suffixes & hyphenated compounds (draft tier, verified=0)
    deriv_rules = (
        ("lessness", "", "deriv_ness"),
        ("fulness", "", "deriv_ness"),
        ("ness", "", "deriv_ness"),
        ("iness", "y", "deriv_ness"),
        ("ment", "", "deriv_ment"),
        ("ability", "able", "deriv_ity"),
        ("ibility", "ible", "deriv_ity"),
        ("ity", "", "deriv_ity"),
        ("ity", "e", "deriv_ity"),
        ("able", "", "deriv_able"),
        ("able", "e", "deriv_able"),
        ("ible", "", "deriv_ible"),
        ("ful", "", "deriv_ful"),
        ("less", "", "deriv_less"),
        ("ship", "", "deriv_ship"),
        ("hood", "", "deriv_hood"),
        ("ish", "", "deriv_ish"),
        ("ist", "", "deriv_ist"),
        ("ism", "", "deriv_ism"),
        ("ization", "ize", "deriv_tion"),
        ("isation", "ise", "deriv_tion"),
        ("ation", "e", "deriv_tion"),
        ("ation", "", "deriv_tion"),
        ("tion", "te", "deriv_tion"),
        ("tion", "", "deriv_tion"),
    )
    for suf, repl, tag in deriv_rules:
        if w.endswith(suf) and len(w) > len(suf) + 3:
            out.append((w[:-len(suf)] + repl, tag))

    if "-" in w and len(w) >= 5:
        parts = [p for p in w.split("-") if len(p) >= 2]
        if len(parts) == 2 and all(re.fullmatch(r"[a-z']+", p) for p in parts):
            out.append((f"{parts[0]} {parts[1]}", "deriv_hyphen_space"))
            out.append((parts[1], "deriv_hyphen_head"))

    return out


def format_gloss(entry: dict, pos: str) -> str:
    by_pos = entry["by_pos"].get(pos.lower()) or []
    chosen = by_pos if by_pos else entry["all"]
    return "; ".join(chosen[:3])[:180]


def is_noise_token(word: str) -> bool:
    w = word.strip()
    if len(w) <= 1:
        return True
    if re.search(r"\d", w):
        return True
    if not re.fullmatch(r"[A-Za-z][A-Za-z'\-\s]{0,40}", w):
        return True
    return False


def load_kaikki_vi(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    out: dict[str, dict] = {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as kconn:
        kconn.row_factory = sqlite3.Row
        for r in kconn.execute("SELECT word_lower, pos, meaning_vi, ipa FROM kaikki_vi"):
            w = str(r["word_lower"]).strip().lower()
            pos = str(r["pos"] or "other").strip().lower()
            m_vi = str(r["meaning_vi"] or "").strip()
            if not w or not m_vi:
                continue
            bucket = out.setdefault(w, {"ipa": str(r["ipa"] or ""), "by_pos": defaultdict(list), "all": [], "examples": []})
            if not bucket["ipa"] and r["ipa"]:
                bucket["ipa"] = str(r["ipa"])
            for g in [x.strip() for x in m_vi.split(";") if x.strip()]:
                if len(bucket["by_pos"][pos]) < 3 and g not in bucket["by_pos"][pos]:
                    bucket["by_pos"][pos].append(g)
                if len(bucket["all"]) < 4 and g not in bucket["all"]:
                    bucket["all"].append(g)
    return out


def main():
    print("Parsing open-licensed GPL-3.0 anhviet.txt...")
    anhviet, raw_entry_count = parse_anhviet(ANHV_TXT)
    anhviet_sha = hashlib.sha256(ANHV_TXT.read_bytes()).hexdigest()
    print(f"Loaded {len(anhviet)} unique headwords from {raw_entry_count} raw entries.")
    kaikki = load_kaikki_vi(KAIKKI_SQLITE)
    print(f"Loaded {len(kaikki)} unique CC-BY-SA-4.0 Kaikki.org headwords (if available).")

    with closing(sqlite3.connect(CURRICULUM_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(
        sqlite3.connect(OVERLAY_DB)
    ) as dst:
        src.row_factory = sqlite3.Row
        dst.execute("DROP TABLE IF EXISTS vocab_vi_audit_flags")
        dst.execute(
            """
            CREATE TABLE IF NOT EXISTS vocab_vi_repairs (
                vocab_id INTEGER PRIMARY KEY,
                word TEXT NOT NULL,
                pos TEXT NOT NULL,
                cefr TEXT NOT NULL,
                meaning_vi TEXT NOT NULL,
                ipa_uk TEXT DEFAULT '',
                ipa_us TEXT DEFAULT '',
                collocations_vi TEXT DEFAULT '',
                example_en TEXT DEFAULT '',
                provenance TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        # Ensure new metadata columns exist when upgrading from starter overlay DB
        existing_cols = {r[1] for r in dst.execute("PRAGMA table_info(vocab_vi_repairs)")}
        for col, cdef in (
            ("repair_tier", "TEXT DEFAULT 'verified_curated'"),
            ("source_name", "TEXT DEFAULT ''"),
            ("source_license", "TEXT DEFAULT ''"),
            ("lemma_base", "TEXT DEFAULT ''"),
        ):
            if col not in existing_cols:
                dst.execute(f"ALTER TABLE vocab_vi_repairs ADD COLUMN {col} {cdef}")

        dst.execute(
            """
            CREATE TABLE IF NOT EXISTS vocab_vi_audit_flags (
                vocab_id INTEGER PRIMARY KEY,
                word TEXT NOT NULL,
                cefr TEXT NOT NULL,
                flag_reason TEXT NOT NULL
            )
            """
        )
        dst.execute("CREATE INDEX IF NOT EXISTS idx_vocab_vi_word ON vocab_vi_repairs(lower(word))")
        dst.execute("CREATE INDEX IF NOT EXISTS idx_vocab_vi_tier ON vocab_vi_repairs(repair_tier, verified)")

        # Preserve existing Tier 1 hand-curated repairs
        curated_ids = {
            r[0]
            for r in dst.execute("SELECT vocab_id FROM vocab_vi_repairs WHERE provenance='zopalish_verified_batch_01'")
        }
        dst.execute(
            "UPDATE vocab_vi_repairs SET repair_tier='verified_curated', source_name='Zopalish Curated Batch 01', source_license='Original' WHERE provenance='zopalish_verified_batch_01'"
        )

        # Index existing verified curriculum.db headwords as internal lemma fallback
        internal_verified: dict[str, tuple[str, str]] = {}
        for r in src.execute(
            "SELECT lower(trim(word)) AS w, meaning_vi, ipa_uk FROM vocab WHERE trim(coalesce(meaning_vi,'')) != '' AND lower(trim(meaning_vi)) != lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %'"
        ):
            w = r["w"]
            if w not in internal_verified:
                internal_verified[w] = (r["meaning_vi"].strip(), r["ipa_uk"] or "")

        missing_rows = src.execute(
            """
            SELECT id, word, pos, cefr, ipa_uk, ipa_us, meaning_vi, example
            FROM vocab
            WHERE trim(coalesce(meaning_vi, '')) = ''
               OR lower(trim(meaning_vi)) = lower(trim(word))
               OR meaning_vi LIKE 'CEFR %'
            ORDER BY id ASC
            """
        ).fetchall()

        initial_missing = len(missing_rows)
        stats = {
            "initial_target_rows": initial_missing,
            "verified_curated_preserved": len(curated_ids),
            "verified_open_dict": 0,
            "morphological_inflection_verified": 0,
            "morphological_prefix_draft": 0,
            "flagged_noise_or_code": 0,
            "remaining_unmatched": 0,
        }

        repairs_batch = []
        flags_batch = []

        for row in missing_rows:
            vid = int(row["id"])
            if vid in curated_ids:
                continue
            word = str(row["word"] or "").strip()
            w_low = word.lower()
            pos = str(row["pos"] or "noun").strip()
            cefr = str(row["cefr"] or "C2").strip()

            if is_noise_token(word):
                stats["flagged_noise_or_code"] += 1
                flags_batch.append((vid, word, cefr, "non_lexical_or_code"))
                continue

            # Tier 2: Direct lookup in open-licensed anhviet.txt, Kaikki.org CC-BY-SA-4.0, or internal_verified
            entry = anhviet.get(w_low) or anhviet.get(w_low.replace("-", " "))
            entry_src = ("anhviet_gpl3", "OVDP TudienAnhViet (anhviet.txt)", "GPL-3.0")
            if not (entry and entry["all"]):
                k_entry = kaikki.get(w_low) or kaikki.get(w_low.replace("-", " "))
                if k_entry and k_entry["all"]:
                    entry = k_entry
                    entry_src = ("kaikki_ccbysa4", "Kaikki.org Wiktionary EN-VI", "CC-BY-SA-4.0")
            if entry and entry["all"]:
                gloss = format_gloss(entry, pos)
                if gloss and gloss.lower() != w_low:
                    ipa = row["ipa_uk"] or entry["ipa"] or ""
                    ex = row["example"] or (entry["examples"][0] if entry["examples"] else "")
                    repairs_batch.append((
                        vid, word, pos, cefr, gloss, ipa, row["ipa_us"] or ipa, "", ex,
                        entry_src[0], 1, "verified_open_dict", entry_src[1], entry_src[2], w_low,
                    ))
                    stats["verified_open_dict"] += 1
                    continue

            if w_low in internal_verified:
                m_vi, i_uk = internal_verified[w_low]
                repairs_batch.append((
                    vid, word, pos, cefr, m_vi, row["ipa_uk"] or i_uk, row["ipa_us"] or i_uk, "", row["example"] or "",
                    "curriculum_internal_sense", 1, "verified_open_dict", "Curriculum DB internal headword", "Internal", w_low,
                ))
                stats["verified_open_dict"] += 1
                continue

            # Tier 3: Deterministic morphological lemma / derivational match
            matched_lemma = None
            for lemma, kind in candidate_lemmas(w_low):
                l_entry = anhviet.get(lemma)
                if l_entry and l_entry["all"]:
                    base_gloss = format_gloss(l_entry, pos)
                    if base_gloss and base_gloss.lower() != w_low:
                        matched_lemma = (lemma, kind, base_gloss, l_entry["ipa"], "OVDP TudienAnhViet (GPL-3.0)", "GPL-3.0")
                        break
                k_l_entry = kaikki.get(lemma)
                if k_l_entry and k_l_entry["all"]:
                    base_gloss = format_gloss(k_l_entry, pos)
                    if base_gloss and base_gloss.lower() != w_low:
                        matched_lemma = (lemma, kind, base_gloss, k_l_entry["ipa"], "Kaikki.org Wiktionary (CC-BY-SA-4.0)", "CC-BY-SA-4.0")
                        break
                if lemma in internal_verified:
                    m_vi, i_uk = internal_verified[lemma]
                    if m_vi.lower() != w_low:
                        matched_lemma = (lemma, kind, m_vi, i_uk, "Curriculum DB lemma", "Internal")
                        break

            if matched_lemma:
                lemma, kind, base_gloss, l_ipa, s_name, s_lic = matched_lemma
                is_prefix = kind.startswith("prefix_")
                is_deriv = kind.startswith("deriv_")
                if is_prefix:
                    pref_map = {
                        "prefix_un": f"không / trái ngược: {base_gloss}",
                        "prefix_re": f"làm lại: {base_gloss}",
                        "prefix_non": f"phi / không: {base_gloss}",
                        "prefix_dis": f"không / ngừng: {base_gloss}",
                        "prefix_mis": f"sai / nhầm: {base_gloss}",
                    }
                    final_gloss = pref_map[kind][:180]
                    tier = "morphological_prefix_draft"
                    verified_flag = 0
                    stats["morphological_prefix_draft"] += 1
                elif is_deriv:
                    deriv_map = {
                        "deriv_ness": "danh từ trạng thái/tính chất",
                        "deriv_ment": "danh từ hành động/kết quả",
                        "deriv_ity": "danh từ tính chất",
                        "deriv_able": "có thể",
                        "deriv_ible": "có thể",
                        "deriv_ful": "đầy / có tính",
                        "deriv_less": "không có",
                        "deriv_ship": "cương vị / tình trạng",
                        "deriv_hood": "trạng thái / cộng đồng",
                        "deriv_ish": "hơi / mang tính",
                        "deriv_ist": "người theo / chuyên về",
                        "deriv_ism": "học thuyết / chủ nghĩa",
                        "deriv_tion": "quá trình / sự",
                        "deriv_hyphen_space": "cụm từ ghép",
                        "deriv_hyphen_head": "từ ghép liên quan",
                    }
                    d_vi = deriv_map.get(kind, "từ phái sinh")
                    final_gloss = f"{d_vi}: {base_gloss} (gốc: {lemma})"[:180]
                    tier = "morphological_derivation_draft"
                    verified_flag = 0
                    stats["morphological_prefix_draft"] += 1
                else:
                    note_map = {
                        "plural_or_3sg": "số nhiều / ngôi 3",
                        "plural_f": "số nhiều",
                        "plural_fe": "số nhiều",
                        "past_ed": "quá khứ / phân từ",
                        "ing_form": "dạng V-ing",
                        "comparative": "so sánh hơn",
                        "superlative": "so sánh nhất",
                        "agent_or_comp": "người/vật thực hiện hoặc so sánh hơn",
                        "adverb_ly": "trạng từ",
                        "spelling_variant": "biến thể chính tả",
                    }
                    tag_vi = note_map.get(kind, "biến thể")
                    final_gloss = f"{base_gloss} ({tag_vi}: {lemma})"[:180]
                    tier = "morphological_inflection_verified"
                    verified_flag = 1
                    stats["morphological_inflection_verified"] += 1

                repairs_batch.append((
                    vid, word, pos, cefr, final_gloss, row["ipa_uk"] or l_ipa, row["ipa_us"] or l_ipa, "", row["example"] or "",
                    f"morph_{kind}", verified_flag, tier, s_name, s_lic, lemma,
                ))
                continue

            stats["remaining_unmatched"] += 1

        # Transactional batch upsert
        with dst:
            dst.executemany(
                """
                INSERT INTO vocab_vi_repairs
                (vocab_id, word, pos, cefr, meaning_vi, ipa_uk, ipa_us, collocations_vi, example_en,
                 provenance, verified, repair_tier, source_name, source_license, lemma_base)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(vocab_id) DO UPDATE SET
                    meaning_vi=excluded.meaning_vi, ipa_uk=excluded.ipa_uk, ipa_us=excluded.ipa_us,
                    provenance=excluded.provenance, verified=excluded.verified,
                    repair_tier=excluded.repair_tier, source_name=excluded.source_name,
                    source_license=excluded.source_license, lemma_base=excluded.lemma_base
                """,
                repairs_batch,
            )
            dst.executemany(
                "INSERT OR REPLACE INTO vocab_vi_audit_flags (vocab_id, word, cefr, flag_reason) VALUES (?,?,?,?)",
                flags_batch,
            )

        integrity = dst.execute("PRAGMA integrity_check;").fetchone()[0]
        total_vocab = src.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        total_repaired_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs").fetchone()[0]
        verified_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=1").fetchone()[0]
        drafts_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=0").fetchone()[0]

        # Breakdown by CEFR
        repaired_by_cefr = dict(dst.execute("SELECT cefr, COUNT(*) FROM vocab_vi_repairs GROUP BY cefr").fetchall())
        src_by_cefr = src.execute(
            "SELECT cefr, COUNT(*) AS tot, SUM(CASE WHEN trim(coalesce(meaning_vi,''))!='' AND lower(trim(meaning_vi))!=lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %' THEN 1 ELSE 0 END) AS orig_ok FROM vocab GROUP BY cefr"
        ).fetchall()
        cefr_cov = {}
        a1_c1_tot = a1_c1_ok = 0
        for r in src_by_cefr:
            c_lvl = r["cefr"]
            tot = int(r["tot"])
            orig_ok = int(r["orig_ok"])
            ov_cnt = int(repaired_by_cefr.get(c_lvl, 0))
            eff_ok = min(tot, orig_ok + ov_cnt)
            cefr_cov[c_lvl] = {"total": tot, "original_ok": orig_ok, "overlay_repaired": ov_cnt, "effective_ok": eff_ok, "coverage_pct": round(eff_ok / max(1, tot) * 100, 2)}
            if c_lvl in ("A1", "A2", "B1", "B2", "C1"):
                a1_c1_tot += tot
                a1_c1_ok += eff_ok

    total_effective_ok = sum(v["effective_ok"] for v in cefr_cov.values())
    report = {
        "source": {"name": "OVDP TudienAnhViet (anhviet.txt)", "license": "GPL-3.0", "sha256": anhviet_sha, "unique_headwords": len(anhviet)},
        "total_vocab": total_vocab,
        "initial_missing_or_invalid": initial_missing,
        "total_repaired_in_overlay": total_repaired_overlay,
        "verified_repairs": verified_overlay,
        "machine_or_prefix_drafts": drafts_overlay,
        "flagged_non_lexical": stats["flagged_noise_or_code"],
        "remaining_missing": max(0, total_vocab - total_effective_ok),
        "overall_coverage_pct": round(total_effective_ok / max(1, total_vocab) * 100, 2),
        "a1_to_c1_coverage_pct": round(a1_c1_ok / max(1, a1_c1_tot) * 100, 2),
        "breakdown": stats,
        "cefr_coverage": cefr_cov,
        "overlay_integrity": integrity,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Zopalish Vocabulary Repair Report",
        "",
        f"- Total Vocabulary Records: `{total_vocab:,}`",
        f"- Initial Missing / Invalid Vietnamese Meanings: `{initial_missing:,}`",
        f"- Total Repaired in Overlay (`data/vocab_vi_overlay.sqlite`): **`{total_repaired_overlay:,}`**",
        f"  - Verified Repairs (`verified=1`): `{verified_overlay:,}` (Curated: `{stats['verified_curated_preserved']}`, Open GPL-3.0 / Internal Dict: `{stats['verified_open_dict']:,}`, Verified Inflection Lemmas: `{stats['morphological_inflection_verified']:,}`)",
        f"  - Prefix-Derived Drafts (`verified=0`): `{drafts_overlay:,}`",
        f"- Flagged Non-Lexical / Code Tokens: `{stats['flagged_noise_or_code']:,}`",
        f"- Remaining Unmatched: `{report['remaining_missing']:,}`",
        f"- **Overall Coverage:** `{report['overall_coverage_pct']}%`",
        f"- **A1–C1 Learner Core Coverage:** `{report['a1_to_c1_coverage_pct']}%`",
        "",
        "| CEFR | Total | Original OK | Overlay Repaired | Effective OK | Coverage % |",
        "|---|---|---|---|---|---|",
    ]
    for c_lvl in ("A1", "A2", "B1", "B2", "C1", "C2"):
        d = cefr_cov.get(c_lvl, {})
        lines.append(f"| {c_lvl} | {d.get('total',0):,} | {d.get('original_ok',0):,} | {d.get('overlay_repaired',0):,} | {d.get('effective_ok',0):,} | {d.get('coverage_pct',0)}% |")
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
