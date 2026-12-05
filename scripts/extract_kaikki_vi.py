"""Stream CC-BY-SA-4.0 Kaikki.org English JSONL to extract Vietnamese translations & IPA.

Output: .cache/lexical_sources/kaikki_vi.sqlite
License: CC-BY-SA-4.0 / GFDL (attribution: Kaikki.org / Wiktionary contributors)
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import requests

URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl"
ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_DB = ROOT / ".cache" / "lexical_sources" / "kaikki_vi.sqlite"


def main() -> int:
    OUT_DB.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = OUT_DB.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn = sqlite3.connect(tmp_db)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute(
        """
        CREATE TABLE kaikki_vi (
            word TEXT NOT NULL,
            word_lower TEXT NOT NULL,
            pos TEXT NOT NULL,
            meaning_vi TEXT NOT NULL,
            ipa TEXT DEFAULT '',
            sense_note TEXT DEFAULT '',
            PRIMARY KEY (word_lower, pos)
        )
        """
    )

    headers = {"User-Agent": "ZopalishLexicalBuilder/1.0 (+https://zopalish.local)", "Accept-Encoding": "gzip, deflate"}
    t0 = time.time()
    lines_seen = 0
    vi_entries = 0
    batch: list[tuple[str, str, str, str, str, str]] = []

    print(f"Streaming {URL} ...", flush=True)
    with requests.get(URL, headers=headers, stream=True, timeout=(15, 120)) as resp:
        resp.raise_for_status()
        buf = b""
        for chunk in resp.iter_content(chunk_size=1024 * 1024):
            if not chunk:
                continue
            buf += chunk
            parts = buf.split(b"\n")
            buf = parts.pop()
            for raw_line in parts:
                if not raw_line:
                    continue
                lines_seen += 1
                if b'"vi"' not in raw_line:
                    continue
                try:
                    obj = json.loads(raw_line)
                except Exception:
                    continue
                word = (obj.get("word") or "").strip()
                if not word or len(word) > 64:
                    continue
                pos = (obj.get("pos") or "other").strip().lower()
                # Gather Vietnamese translations from entry-level and sense-level
                vi_words: list[str] = []
                seen_w: set[str] = set()
                for tr in obj.get("translations") or []:
                    if tr.get("code") == "vi" or tr.get("lang_code") == "vi":
                        w = (tr.get("word") or "").strip()
                        if w and w.lower() not in seen_w and w.lower() != word.lower():
                            seen_w.add(w.lower())
                            vi_words.append(w)
                sense_note = ""
                for s in obj.get("senses") or []:
                    for tr in s.get("translations") or []:
                        if tr.get("code") == "vi" or tr.get("lang_code") == "vi":
                            w = (tr.get("word") or "").strip()
                            if w and w.lower() not in seen_w and w.lower() != word.lower():
                                seen_w.add(w.lower())
                                vi_words.append(w)
                    if not sense_note and s.get("glosses"):
                        sense_note = str(s["glosses"][0])[:160]
                if not vi_words:
                    continue
                ipa = ""
                for snd in obj.get("sounds") or []:
                    if snd.get("ipa"):
                        ipa = str(snd["ipa"]).strip()
                        break
                meaning_vi = "; ".join(vi_words[:5])
                batch.append((word, word.lower(), pos, meaning_vi, ipa, sense_note))
                vi_entries += 1
                if len(batch) >= 2000:
                    conn.executemany(
                        "INSERT OR IGNORE INTO kaikki_vi(word, word_lower, pos, meaning_vi, ipa, sense_note) VALUES(?,?,?,?,?,?)",
                        batch,
                    )
                    conn.commit()
                    batch.clear()
            if lines_seen % 100000 == 0:
                print(f"  processed {lines_seen:,} entries, vi matches={vi_entries:,}, elapsed={time.time()-t0:.1f}s", flush=True)

        if buf:
            lines_seen += 1
            if b'"vi"' in buf:
                try:
                    obj = json.loads(buf)
                    word = (obj.get("word") or "").strip()
                    pos = (obj.get("pos") or "other").strip().lower()
                    vi_words = [
                        (tr.get("word") or "").strip()
                        for tr in (obj.get("translations") or [])
                        if (tr.get("code") == "vi" or tr.get("lang_code") == "vi") and (tr.get("word") or "").strip()
                    ]
                    if word and vi_words:
                        batch.append((word, word.lower(), pos, "; ".join(dict.fromkeys(vi_words[:5])), "", ""))
                        vi_entries += 1
                except Exception:
                    pass

    if batch:
        conn.executemany(
            "INSERT OR IGNORE INTO kaikki_vi(word, word_lower, pos, meaning_vi, ipa, sense_note) VALUES(?,?,?,?,?,?)",
            batch,
        )
    conn.execute("CREATE INDEX idx_kaikki_word ON kaikki_vi(word_lower)")
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM kaikki_vi").fetchone()[0]
    distinct_words = conn.execute("SELECT COUNT(DISTINCT word_lower) FROM kaikki_vi").fetchone()[0]
    conn.close()

    if OUT_DB.exists():
        OUT_DB.unlink()
    tmp_db.replace(OUT_DB)
    print(f"Done in {time.time()-t0:.1f}s: lines={lines_seen:,}, rows={total:,}, distinct_words={distinct_words:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
