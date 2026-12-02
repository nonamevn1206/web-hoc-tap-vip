"""
Zopalish V16.0 — 1-to-1 Aligned Vietnamese Music Lyric Translator.
Fixes shifted/off-by-one Vietnamese lyric translations using Groq batch index-keyed JSON.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "omni_english.db"


def load_groq_key() -> str:
    env_p = ROOT / ".env"
    if env_p.exists():
        for ln in env_p.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("GROQ_API_KEY="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    return os.environ.get("GROQ_API_KEY", "").strip()


GROQ_KEY = load_groq_key()
MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def translate_track_lines_1to1(row: tuple) -> tuple[int, str, bool]:
    tid, title, artist, raw_json = row
    parsed = json.loads(raw_json or "[]")
    lines = parsed.get("lines", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
    sync_off = float(parsed.get("sync_offset_sec", 0.0)) if isinstance(parsed, dict) else 0.0
    if not lines or not GROQ_KEY:
        return tid, json.dumps({"lines": lines, "sync_offset_sec": sync_off}, ensure_ascii=False), False

    # Deduplicate unique English lines preserving exact order
    uniq_en: list[str] = []
    seen = set()
    for ln in lines:
        en = re.sub(r"\s+", " ", str(ln.get("en", "")).strip())
        if en and en not in seen:
            seen.add(en)
            uniq_en.append(en)

    # Process in slices of up to 45 unique lines
    vi_map: dict[str, str] = {}
    with httpx.Client(timeout=25.0) as client:
        for start_i in range(0, len(uniq_en), 45):
            chunk = uniq_en[start_i : start_i + 45]
            indexed = {str(i): txt for i, txt in enumerate(chunk)}
            prompt = (
                f"Translate these {len(chunk)} English song lyric lines from '{title}' by '{artist}' "
                f"into natural, poetic, accurate Vietnamese 1-to-1.\n"
                f"CRITICAL RULE: Return ONLY a valid JSON object mapping EVERY string index key '0'..'{len(chunk)-1}' "
                f"to its exact Vietnamese translation of THAT line ONLY. Zero shifting, zero merged lines.\n"
                f"Input JSON: {json.dumps(indexed, ensure_ascii=False)}"
            )
            for model in MODELS:
                try:
                    resp = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "temperature": 0.2,
                            "response_format": {"type": "json_object"},
                            "messages": [
                                {"role": "system", "content": "You are a bilingual music lyric translator. Output pure JSON object mapping index string -> Vietnamese line."},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        obj = json.loads(content)
                        if isinstance(obj, dict):
                            for i, txt in enumerate(chunk):
                                v = str(obj.get(str(i)) or "").strip()
                                if v:
                                    vi_map[txt] = v
                            break
                except Exception:
                    continue

    changed = False
    for ln in lines:
        en = re.sub(r"\s+", " ", str(ln.get("en", "")).strip())
        if en in vi_map:
            ln["vi"] = vi_map[en]
            changed = True

    return tid, json.dumps({"lines": lines, "sync_offset_sec": sync_off}, ensure_ascii=False), changed


def main() -> None:
    if not DB_PATH.exists():
        print("Missing DB")
        return
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute("SELECT id, title, artist, lyrics_json FROM music_tracks ORDER BY id").fetchall()
    print(f"Fixing 1-to-1 translations across {len(rows)} tracks...")

    updated = 0
    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(translate_track_lines_1to1, r) for r in rows]
        for f in as_completed(futs):
            tid, payload, chg = f.result()
            results.append((tid, payload))
            if chg:
                updated += 1

    for tid, payload in results:
        conn.execute("UPDATE music_tracks SET lyrics_json=? WHERE id=?", (payload, tid))
    conn.commit()

    # Verify Perfect & Shape of You alignment
    for title_q in ("Perfect", "Shape of You"):
        r = conn.execute("SELECT title, lyrics_json FROM music_tracks WHERE title LIKE ? LIMIT 1", (f"%{title_q}%",)).fetchone()
        if r:
            p = json.loads(r[1])
            print(f"Sample [{r[0]}]:")
            for ln in p["lines"][:3]:
                print("  EN:", ln.get("en"), "-> VI:", ln.get("vi"))
    conn.close()
    print(f"1-to-1 Lyric Sync Complete: {updated}/{len(rows)} tracks aligned.")


if __name__ == "__main__":
    main()
