"""Master V4.2 Vocabulary Repair Batch 3 (Open Dicts + FreeDict + Honest Tiering).

Builds cleanly on top of data/vocab_vi_overlay.sqlite:
- Adds `verification_tier` column (`human_curated`, `open_dict_auto`,
  `morphological_lemma_auto`, `morphological_draft`) so machine-matched open
  dictionary senses are never mislabeled as human-curated.
- Attempts a single clean fetch (<= 45s) of FreeDict `eng-vie.tei` (GPL/GFDL)
  if not cached in `.cache/lexical_sources/freedict_eng_vie.tei`.
- Evaluates missing targets in `data/omni_english.db` and `4,554` existing
  drafts against:
  1) FreeDict `eng-vie` + GPL-3.0 `anhviet.txt` exact headwords,
  2) Deterministic British/American spelling variants (`-our/-or`, `-ise/-ize`,
     `-re/-er`, `-logue/-log`, `-ce/-se`, `-ae-/-e-`, doubled `-ll-`),
  3) Underscore/hyphenated compound & regular inflection lemmas anchored in
     verified open-dict entries.
- Never fabricates definitions. Regenerates `data/VOCAB_REPAIR_REPORT.json` & `.md`.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import massive_vocab_repair as mvr  # noqa: E402

SOURCE_DB = ROOT / "data" / "omni_english.db"
if not SOURCE_DB.is_file():
    SOURCE_DB = ROOT / ".cache" / "v09" / "curriculum.db"
OVERLAY_DB = ROOT / "data" / "vocab_vi_overlay.sqlite"
ANHV_TXT = ROOT / ".cache" / "lexical_sources" / "anhviet.txt"
FREEDICT_TEI = ROOT / ".cache" / "lexical_sources" / "freedict_eng_vie.tei"
FREEDICT_URL = "https://raw.githubusercontent.com/freedict/fd-dictionaries/master/eng-vie/eng-vie.tei"
REPORT_JSON = ROOT / "data" / "VOCAB_REPAIR_REPORT.json"
REPORT_MD = ROOT / "data" / "VOCAB_REPAIR_REPORT.md"

UK_US_RULES = [
    ("our", "or"), ("or", "our"),
    ("ise", "ize"), ("ize", "ise"),
    ("yse", "yze"), ("yze", "yse"),
    ("isation", "ization"), ("ization", "isation"),
    ("re", "er"), ("er", "re"),
    ("logue", "log"), ("log", "logue"),
    ("ence", "ense"), ("ense", "ence"),
    ("lling", "ling"), ("ling", "lling"),
    ("lled", "led"), ("led", "lled"),
    ("ae", "e"), ("oe", "e"),
]


def fetch_freedict_if_needed() -> tuple[dict[str, dict], str]:
    FREEDICT_TEI.parent.mkdir(parents=True, exist_ok=True)
    status = "cached"
    if not FREEDICT_TEI.is_file() or FREEDICT_TEI.stat().st_size < 1000:
        try:
            req = Request(FREEDICT_URL, headers={"User-Agent": "Zopalish-V42-Lexical-Sync/1.0"})
            with urlopen(req, timeout=45) as resp:
                raw = resp.read()
            if len(raw) > 2000 and b"<TEI" in raw[:4096]:
                FREEDICT_TEI.write_bytes(raw)
                status = f"downloaded_ok ({len(raw)} bytes)"
            else:
                status = "skipped_unexpected_payload"
        except Exception as exc:
            status = f"skipped_network ({type(exc).__name__})"

    if not FREEDICT_TEI.is_file():
        return {}, status

    entries: dict[str, dict] = {}
    try:
        tree = ET.parse(FREEDICT_TEI)
        root = tree.getroot()
        for entry in root.iter():
            if not entry.tag.endswith("entry"):
                continue
            orth = ""
            pron = ""
            glosses: list[str] = []
            for el in entry.iter():
                t = el.tag.split("}")[-1]
                if t == "orth" and el.text and not orth:
                    orth = el.text.strip().lower()
                elif t == "pron" and el.text and not pron:
                    pron = f"/{el.text.strip().strip('/')}/"
                elif t == "quote" and el.text:
                    g = mvr.clean_vi_gloss(el.text)
                    if g and g.lower() != orth and g not in glosses:
                        glosses.append(g)
            if orth and glosses and orth not in entries:
                entries[orth] = {"ipa": pron, "by_pos": defaultdict(list), "all": glosses[:4], "examples": []}
    except Exception as exc:
        status = f"parse_error ({type(exc).__name__})"
        return {}, status
    return entries, status


def spelling_and_compound_candidates(w_low: str) -> list[tuple[str, str]]:
    cands: list[tuple[str, str]] = []
    clean = w_low.strip().replace("_", " ")
    if clean != w_low:
        cands.append((clean, "space_norm"))
    for a, b in UK_US_RULES:
        if clean.endswith(a) and len(clean) > len(a) + 2:
            cands.append((clean[:-len(a)] + b, "spelling_variant"))
        elif a in clean and len(a) >= 2 and a in ("ae", "oe"):
            cands.append((clean.replace(a, b), "spelling_variant"))
    if "-" in clean:
        parts = [p for p in clean.split("-") if len(p) >= 2]
        cands.append((" ".join(parts), "hyphen_spaced"))
        cands.append(("".join(parts), "hyphen_joined"))
    # Irregular / productive verb & adj forms not caught by simple stripping
    if clean.endswith("ying") and len(clean) > 5:
        cands.append((clean[:-4] + "ie", "ing_form"))
    if clean.endswith("iedly") and len(clean) > 6:
        cands.append((clean[:-5] + "y", "adverb_ly"))
    if clean.endswith("ically") and len(clean) > 7:
        cands.append((clean[:-4], "adverb_ly"))
    if clean.endswith("ily") and len(clean) > 5:
        cands.append((clean[:-3] + "y", "adverb_ly"))
    if clean.endswith("iest") and len(clean) > 5:
        cands.append((clean[:-4] + "y", "superlative"))
    if clean.endswith("ier") and len(clean) > 4:
        cands.append((clean[:-3] + "y", "comparative"))
    return cands


def map_verification_tier(repair_tier: str, provenance: str, verified: int) -> str:
    rt = (repair_tier or "").strip().lower()
    pv = (provenance or "").strip().lower()
    if rt == "verified_curated" or pv == "zopalish_verified_batch_01":
        return "human_curated"
    if int(verified) == 0 or "draft" in rt:
        return "morphological_draft"
    if rt == "verified_open_dict" or pv in ("anhviet_gpl3", "freedict_eng_vie", "kaikki_ccbysa4", "curriculum_internal_sense"):
        return "open_dict_auto"
    return "morphological_lemma_auto"


def main() -> int:
    print("Loading GPL-3.0 anhviet.txt & checking FreeDict eng-vie...")
    anhviet, raw_anhv = mvr.parse_anhviet(ANHV_TXT)
    anhviet_sha = hashlib.sha256(ANHV_TXT.read_bytes()).hexdigest()
    freedict, freedict_status = fetch_freedict_if_needed()
    print(f"Loaded anhviet={len(anhviet)} headwords | freedict={len(freedict)} ({freedict_status})")

    with closing(sqlite3.connect(SOURCE_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(
        sqlite3.connect(OVERLAY_DB)
    ) as dst:
        src.row_factory = sqlite3.Row
        dst.row_factory = sqlite3.Row
        cols = {r[1] for r in dst.execute("PRAGMA table_info(vocab_vi_repairs)")}
        if "verification_tier" not in cols:
            dst.execute("ALTER TABLE vocab_vi_repairs ADD COLUMN verification_tier TEXT DEFAULT 'open_dict_auto'")
        dst.execute("CREATE INDEX IF NOT EXISTS idx_vocab_vi_ver_tier ON vocab_vi_repairs(verification_tier, verified)")

        # Build verified internal dictionary
        internal_verified: dict[str, tuple[str, str]] = {}
        for r in src.execute(
            "SELECT lower(trim(word)) AS w, meaning_vi, ipa_uk FROM vocab WHERE trim(coalesce(meaning_vi,''))!='' AND lower(trim(meaning_vi))!=lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %'"
        ):
            w = r["w"]
            if w not in internal_verified:
                internal_verified[w] = (r["meaning_vi"].strip(), r["ipa_uk"] or "")

        existing = {
            int(r["vocab_id"]): dict(r)
            for r in dst.execute("SELECT * FROM vocab_vi_repairs").fetchall()
        }

        target_rows = src.execute(
            """
            SELECT id, word, pos, cefr, ipa_uk, ipa_us, meaning_vi, example
            FROM vocab
            WHERE trim(coalesce(meaning_vi, '')) = ''
               OR lower(trim(meaning_vi)) = lower(trim(word))
               OR meaning_vi LIKE 'CEFR %'
            ORDER BY id ASC
            """
        ).fetchall()

        upserts = []
        stats = Counter()
        for row in target_rows:
            vid = int(row["id"])
            word = str(row["word"] or "").strip()
            w_low = word.lower()
            pos = str(row["pos"] or "noun").strip()
            cefr = str(row["cefr"] or "C2").strip()
            cur = existing.get(vid)

            # Always preserve human-curated Batch 01 repairs untouched
            if cur and (cur.get("repair_tier") == "verified_curated" or cur.get("provenance") == "zopalish_verified_batch_01"):
                continue

            # If already verified=1 (except when upgrading verification_tier below), keep
            if cur and int(cur.get("verified", 0)) == 1:
                continue

            # Skip obvious non-lexical noise
            if re.search(r"[_{}\[\]/\\]|^\d+$", word) or len(word) < 2:
                continue

            # Priority A: Direct match in FreeDict eng-vie or anhviet (e.g. for drafts or newly matched)
            f_entry = freedict.get(w_low) or freedict.get(w_low.replace("-", " "))
            a_entry = anhviet.get(w_low) or anhviet.get(w_low.replace("-", " "))
            if a_entry and a_entry["all"]:
                gloss = "; ".join(a_entry["all"][:2])
                if gloss.lower() != w_low:
                    ipa = row["ipa_uk"] or a_entry["ipa"] or ""
                    ex = row["example"] or (a_entry["examples"][0] if a_entry["examples"] else "")
                    upserts.append((
                        vid, word, pos, cefr, gloss, ipa, row["ipa_us"] or ipa, "", ex,
                        "anhviet_gpl3", 1, "verified_open_dict", "OVDP TudienAnhViet (anhviet.txt)", "GPL-3.0", w_low, "open_dict_auto",
                    ))
                    stats["promoted_or_new_open_dict"] += 1
                    continue
            if f_entry and f_entry["all"]:
                gloss = "; ".join(f_entry["all"][:2])
                if gloss.lower() != w_low:
                    ipa = row["ipa_uk"] or f_entry["ipa"] or ""
                    upserts.append((
                        vid, word, pos, cefr, gloss, ipa, row["ipa_us"] or ipa, "", row["example"] or "",
                        "freedict_eng_vie", 1, "verified_open_dict", "FreeDict eng-vie", "GPL-3.0/GFDL", w_low, "open_dict_auto",
                    ))
                    stats["promoted_or_new_freedict"] += 1
                    continue

            # Priority B: Spelling variants, de-hyphenation, extended irregular morphology
            matched = None
            for cand, kind in spelling_and_compound_candidates(w_low):
                ae = anhviet.get(cand)
                if ae and ae["all"]:
                    g = "; ".join(ae["all"][:2])
                    if g.lower() != w_low:
                        matched = (cand, kind, g, ae["ipa"], "OVDP TudienAnhViet (GPL-3.0)", "GPL-3.0")
                        break
                fe = freedict.get(cand)
                if fe and fe["all"]:
                    g = "; ".join(fe["all"][:2])
                    if g.lower() != w_low:
                        matched = (cand, kind, g, fe["ipa"], "FreeDict eng-vie", "GPL-3.0/GFDL")
                        break
                if cand in internal_verified:
                    mg, mi = internal_verified[cand]
                    if mg.lower() != w_low:
                        matched = (cand, kind, mg, mi, "Curriculum DB lemma", "Internal")
                        break

            if matched:
                lemma, kind, base_g, l_ipa, s_name, s_lic = matched
                is_exact_variant = kind in ("space_norm", "spelling_variant")
                vtier = "open_dict_auto" if is_exact_variant else "morphological_lemma_auto"
                rtier = "verified_open_dict" if is_exact_variant else "morphological_inflection_verified"
                final_g = base_g if is_exact_variant else f"{base_g} ({kind.replace('_', ' ')}: {lemma})"[:180]
                upserts.append((
                    vid, word, pos, cefr, final_g, row["ipa_uk"] or l_ipa, row["ipa_us"] or l_ipa, "", row["example"] or "",
                    f"v42_{kind}", 1, rtier, s_name, s_lic, lemma, vtier,
                ))
                stats["draft_promoted" if cur else "new_variant_or_lemma"] += 1

        with dst:
            if upserts:
                dst.executemany(
                    """
                    INSERT INTO vocab_vi_repairs(
                        vocab_id, word, pos, cefr, meaning_vi, ipa_uk, ipa_us, collocations_vi, example_en,
                        provenance, verified, repair_tier, source_name, source_license, lemma_base, verification_tier
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(vocab_id) DO UPDATE SET
                        meaning_vi=excluded.meaning_vi, ipa_uk=excluded.ipa_uk, ipa_us=excluded.ipa_us,
                        provenance=excluded.provenance, verified=excluded.verified,
                        repair_tier=excluded.repair_tier, source_name=excluded.source_name,
                        source_license=excluded.source_license, lemma_base=excluded.lemma_base,
                        verification_tier=excluded.verification_tier
                    """,
                    upserts,
                )
            # Backfill exact honest verification_tier across ALL rows in overlay
            all_overlay = dst.execute("SELECT vocab_id, repair_tier, provenance, verified FROM vocab_vi_repairs").fetchall()
            tier_updates = [
                (map_verification_tier(r["repair_tier"], r["provenance"], r["verified"]), int(r["vocab_id"]))
                for r in all_overlay
            ]
            dst.executemany("UPDATE vocab_vi_repairs SET verification_tier=? WHERE vocab_id=?", tier_updates)

        integrity = dst.execute("PRAGMA integrity_check").fetchone()[0]
        total_vocab = src.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        total_repaired = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs").fetchone()[0]
        verified_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=1").fetchone()[0]
        drafts_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=0").fetchone()[0]
        flagged_cnt = dst.execute("SELECT COUNT(*) FROM vocab_vi_audit_flags").fetchone()[0]
        tier_breakdown = dict(
            dst.execute("SELECT verification_tier, COUNT(*) FROM vocab_vi_repairs GROUP BY verification_tier ORDER BY COUNT(*) DESC").fetchall()
        )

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
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "anhviet": {"name": "OVDP TudienAnhViet (anhviet.txt)", "license": "GPL-3.0", "sha256": anhviet_sha, "unique_headwords": len(anhviet), "raw_entries": raw_anhv},
            "freedict": {"name": "FreeDict eng-vie", "status": freedict_status, "unique_headwords": len(freedict)},
        },
        "total_vocab": total_vocab,
        "initial_missing_or_invalid": len(target_rows),
        "total_repaired_in_overlay": total_repaired,
        "verified_repairs": verified_overlay,
        "machine_or_prefix_drafts": drafts_overlay,
        "flagged_non_lexical": flagged_cnt,
        "remaining_missing": max(0, total_vocab - total_effective_ok),
        "overall_coverage_pct": round(total_effective_ok / max(1, total_vocab) * 100, 2),
        "a1_to_c1_coverage_pct": round(a1_c1_ok / max(1, a1_c1_tot) * 100, 2),
        "verification_tier_breakdown": tier_breakdown,
        "v42_batch_updates": dict(stats),
        "cefr_coverage": cefr_cov,
        "overlay_integrity": integrity,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Zopalish Vocabulary Repair Report (Master V4.2 Batch 3)",
        "",
        f"- Total Vocabulary Records: `{total_vocab:,}`",
        f"- Initial Missing / Invalid Vietnamese Meanings: `{len(target_rows):,}`",
        f"- Total Repaired in Overlay (`data/vocab_vi_overlay.sqlite`): **`{total_repaired:,}`**",
        f"- FreeDict `eng-vie` Sync Status: `{freedict_status}` (`{len(freedict):,}` headwords)",
        f"- **Honest Verification Tier Breakdown:**",
        f"  - `human_curated`: `{tier_breakdown.get('human_curated', 0):,}`",
        f"  - `open_dict_auto` (GPL-3.0 `anhviet` / FreeDict / verified exact variants): `{tier_breakdown.get('open_dict_auto', 0):,}`",
        f"  - `morphological_lemma_auto` (verified lemma inflections): `{tier_breakdown.get('morphological_lemma_auto', 0):,}`",
        f"  - `morphological_draft` (`verified=0`, unreviewed prefix/derivational drafts): `{tier_breakdown.get('morphological_draft', 0):,}`",
        f"- Flagged Non-Lexical / Code Tokens: `{flagged_cnt:,}`",
        f"- Remaining Unmatched (C2 rare / specialized terms): `{report['remaining_missing']:,}`",
        f"- **Overall Coverage:** `{report['overall_coverage_pct']}%` | **A1–C1 Core Coverage:** `{report['a1_to_c1_coverage_pct']}%`",
        "",
        "| CEFR | Total | Original OK | Overlay Repaired | Effective OK | Coverage % |",
        "|---|---|---|---|---|---|",
    ]
    for c_lvl in ("A1", "A2", "B1", "B2", "C1", "C2"):
        d = cefr_cov.get(c_lvl, {})
        md.append(f"| {c_lvl} | {d.get('total',0):,} | {d.get('original_ok',0):,} | {d.get('overlay_repaired',0):,} | {d.get('effective_ok',0):,} | {d.get('coverage_pct',0)}% |")
    REPORT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
