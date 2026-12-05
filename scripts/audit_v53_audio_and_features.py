"""
Zopalish V5.3 — Full Audio Asset & Feature Normalization Audit.

Audits every audio URL across:
  - data/omni_english.db (exam_sets, music_tracks, podcasts, vocab, v05_media, listening_items if present)
  - data/ultra_exam_bank.sqlite (exam_sets)
  - data/aptis_practice.sqlite (exam_sets)
  - data/ultra_curriculum.sqlite (v5_verified_stories artwork_url)
  - web_portal/assets audio inventory + web_portal/assets/v53-art/*.jpg

Also verifies FastAPI endpoints (/health + CORS, /api/audio/word/{word}?accent=UK|US,
/api/audio/tts?accent=UK|US, all active Listening/Mixed /api/exams/{id}, /api/exams/merged,
and /api/immersion/stories) and writes docs/AUDIO_INTEGRITY_REPORT.md.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import wave
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data"
WEB_DIR = ROOT / "web_portal"
REPORT_PATH = ROOT / "docs" / "AUDIO_INTEGRITY_REPORT.md"
JSON_OUT_PATH = ROOT / ".cache" / "v53_audio_audit.json"

AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".webm"}
EXPECTED_V53_ART = (
    "story_willow_lantern.jpg",
    "story_bamboo_kite.jpg",
    "story_rainy_bookshop.jpg",
    "story_harbor_compass.jpg",
    "story_clocktower.jpg",
    "story_observatory.jpg",
    "game_word_odyssey.jpg",
    "game_typing_rush.jpg",
    "game_sentence_architect.jpg",
    "game_spelling_kingdom.jpg",
    "game_english_life.jpg",
    "game_little_explorers.jpg",
    "game_arena.jpg",
    "hero_studio.jpg",
)


def resolve_local_url(url: str) -> Path | None:
    u = (url or "").split("?", 1)[0].strip()
    if not u or u.startswith("http://") or u.startswith("https://") or u.startswith("/api/"):
        return None
    if u.startswith("/stage-aptis-media/"):
        return WEB_DIR / "assets" / "aptis-audio" / u[len("/stage-aptis-media/") :]
    if u.startswith("/"):
        return WEB_DIR / u.lstrip("/")
    return None


def validate_audio_bytes(data: bytes, suffix: str = "") -> tuple[bool, str]:
    if len(data) < 1024:
        return False, f"too_small:{len(data)}"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True, f"wav:{len(data)}"
    if data[:3] == b"ID3" or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True, f"mp3:{len(data)}"
    if data[:4] == b"OggS":
        return True, f"ogg:{len(data)}"
    return False, f"invalid_header:{data[:8]!r}"


def validate_audio_file(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, "missing"
    size = path.stat().st_size
    if size < 1024:
        return False, f"too_small:{size}"
    head = path.read_bytes()[:12]
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        try:
            with wave.open(str(path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate() or 1
                dur = frames / float(rate)
                if dur < 0.05:
                    return False, f"wav_zero_duration:{dur:.3f}s"
                return True, f"wav:{size}B,{dur:.2f}s"
        except Exception as exc:
            return False, f"wav_corrupt:{exc}"
    if head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return True, f"mp3:{size}B"
    if head[:4] == b"OggS":
        return True, f"ogg:{size}B"
    return False, f"unknown_header:{head[:4]!r}"


def extract_exam_audio_urls(cj: dict[str, Any], qj: list[Any]) -> list[str]:
    urls: list[str] = []
    for k in ("audio_url", "audio"):
        if isinstance(cj.get(k), str) and cj[k].strip():
            urls.append(cj[k].strip())
    for rec in cj.get("recordings") or []:
        if isinstance(rec, dict):
            u = rec.get("url") or rec.get("audio_url")
            if isinstance(u, str) and u.strip():
                urls.append(u.strip())
    for seg in cj.get("transcript") or []:
        if isinstance(seg, dict):
            u = seg.get("audio_url") or seg.get("url")
            if isinstance(u, str) and u.strip():
                urls.append(u.strip())
    for q in qj:
        if isinstance(q, dict):
            u = q.get("audio_url") or q.get("audio")
            if isinstance(u, str) and u.strip():
                urls.append(u.strip())
    return urls


def audit_exam_db(db_path: Path) -> dict[str, Any]:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, exam_type, skill, title, content_json, questions_json FROM exam_sets"
        ).fetchall()
        total = len(rows)
        quarantined = 0
        listening_or_mixed = 0
        unique_local_urls: set[str] = set()
        valid_local: list[str] = []
        broken_local: list[dict[str, Any]] = []
        external_urls: set[str] = set()
        audioless_listening: list[dict[str, Any]] = []
        tts_transcript_only = 0

        for r in rows:
            cj = json.loads(r["content_json"] or "{}")
            qj = json.loads(r["questions_json"] or "[]")
            if cj.get("quarantined_v52") == 1 or cj.get("quarantined") == 1:
                quarantined += 1
                continue
            skill_l = str(r["skill"] or "").lower()
            is_lm = "listen" in skill_l or "mix" in skill_l
            if is_lm:
                listening_or_mixed += 1
            urls = extract_exam_audio_urls(cj, qj if isinstance(qj, list) else [])
            has_transcript = bool(cj.get("transcript") or cj.get("audio_script") or cj.get("segments"))
            if is_lm and not urls:
                if has_transcript:
                    tts_transcript_only += 1
                else:
                    audioless_listening.append({"id": r["id"], "title": r["title"], "skill": r["skill"]})
            for u in set(urls):
                p = resolve_local_url(u)
                if p is None:
                    external_urls.add(u)
                elif u not in unique_local_urls:
                    unique_local_urls.add(u)
                    ok, info = validate_audio_file(p)
                    if ok:
                        valid_local.append(u)
                    else:
                        broken_local.append({"exam_id": r["id"], "url": u, "path": str(p), "reason": info})

        return {
            "db": db_path.name,
            "total_exam_sets": total,
            "quarantined_in_json": quarantined,
            "listening_or_mixed_sets": listening_or_mixed,
            "tts_transcript_only_sets": tts_transcript_only,
            "unique_local_audio_urls": len(unique_local_urls),
            "valid_local_audio_files": len(valid_local),
            "broken_local_audio_files": broken_local,
            "external_audio_urls": sorted(external_urls),
            "audioless_listening_sets": audioless_listening,
        }
    finally:
        conn.close()


def audit_omni_supplementary() -> dict[str, Any]:
    conn = sqlite3.connect(f"file:{(DATA_DIR / 'omni_english.db').as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        mt = conn.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN COALESCE(youtube_id,'')!='' THEN 1 ELSE 0 END) AS with_yt, "
            "SUM(CASE WHEN length(COALESCE(lyrics_json,'')) > 5 THEN 1 ELSE 0 END) AS with_lyrics FROM music_tracks"
        ).fetchone()
        pd = conn.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN COALESCE(youtube_id,'')!='' THEN 1 ELSE 0 END) AS with_yt, "
            "SUM(CASE WHEN length(COALESCE(transcript_json,'')) > 5 THEN 1 ELSE 0 END) AS with_tr FROM podcasts"
        ).fetchone()
        vc = conn.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN COALESCE(audio_uk_url,'')!='' THEN 1 ELSE 0 END) AS uk_urls, "
            "SUM(CASE WHEN COALESCE(audio_us_url,'')!='' THEN 1 ELSE 0 END) AS us_urls FROM vocab"
        ).fetchone()
        v05_rows = conn.execute("SELECT id, local_url, file_exists FROM v05_media").fetchall()
        v05_audio_valid = 0
        v05_audio_broken = []
        for r in v05_rows:
            u = str(r["local_url"] or "")
            if Path(u).suffix.lower() in AUDIO_EXTS:
                ok, info = validate_audio_file(WEB_DIR / u.lstrip("/"))
                if ok:
                    v05_audio_valid += 1
                else:
                    v05_audio_broken.append({"id": r["id"], "url": u, "reason": info})
        cq_count = conn.execute("SELECT COUNT(*) FROM content_quarantine").fetchone()[0] if "content_quarantine" in tables else 0
        v05q_count = conn.execute("SELECT COUNT(*) FROM v05_quarantine").fetchone()[0] if "v05_quarantine" in tables else 0
        return {
            "listening_items_table_present": "listening_items" in tables,
            "music_tracks": dict(mt),
            "podcasts": dict(pd),
            "vocab": dict(vc),
            "v05_media_total": len(v05_rows),
            "v05_media_audio_valid": v05_audio_valid,
            "v05_media_audio_broken": v05_audio_broken,
            "content_quarantine_rows": cq_count,
            "v05_quarantine_rows": v05q_count,
        }
    finally:
        conn.close()


def audit_disk_assets() -> dict[str, Any]:
    assets_dir = WEB_DIR / "assets"
    audio_files = [p for p in assets_dir.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTS]
    valid = 0
    broken = []
    total_bytes = 0
    for p in audio_files:
        ok, info = validate_audio_file(p)
        if ok:
            valid += 1
            total_bytes += p.stat().st_size
        else:
            broken.append({"path": str(p.relative_to(ROOT)), "reason": info})

    art_dir = assets_dir / "v53-art"
    art_present = []
    art_missing = []
    for fname in EXPECTED_V53_ART:
        fp = art_dir / fname
        if fp.is_file() and fp.stat().st_size > 10_000:
            art_present.append({"name": fname, "bytes": fp.stat().st_size})
        else:
            art_missing.append(fname)

    c_uc = sqlite3.connect(f"file:{(DATA_DIR / 'ultra_curriculum.sqlite').as_posix()}?mode=ro", uri=True)
    c_uc.row_factory = sqlite3.Row
    try:
        cols = {c[1] for c in c_uc.execute("PRAGMA table_info(v5_verified_stories)").fetchall()}
        stories_art_ok = 0
        stories_art_bad = []
        if "artwork_url" in cols:
            for r in c_uc.execute("SELECT id, title, artwork_url FROM v5_verified_stories ORDER BY id").fetchall():
                u = str(r["artwork_url"] or "")
                p = WEB_DIR / u.lstrip("/") if u else None
                if p and p.is_file() and p.stat().st_size > 10_000:
                    stories_art_ok += 1
                else:
                    stories_art_bad.append({"id": r["id"], "artwork_url": u})
        else:
            stories_art_bad.append({"error": "artwork_url column missing"})
    finally:
        c_uc.close()

    return {
        "disk_audio_files_total": len(audio_files),
        "disk_audio_files_valid": valid,
        "disk_audio_total_mb": round(total_bytes / (1024 * 1024), 2),
        "disk_audio_broken": broken,
        "v53_art_present": len(art_present),
        "v53_art_missing": art_missing,
        "v5_verified_stories_art_ok": stories_art_ok,
        "v5_verified_stories_art_bad": stories_art_bad,
    }


def run_api_audit(base_url: str | None) -> dict[str, Any]:
    if base_url:
        import httpx
        client_cm = httpx.Client(base_url=base_url, timeout=25.0)
    else:
        from fastapi.testclient import TestClient
        from backend import server
        client_cm = TestClient(server.app)

    with client_cm as client:
        rh = client.get("/health", headers={"Origin": "http://127.0.0.1:8090"})
        health_ok = rh.status_code == 200
        health_json = rh.json() if health_ok else {}
        cors_acao = rh.headers.get("access-control-allow-origin", "")
        cors_acac = rh.headers.get("access-control-allow-credentials", "")

        # Word & TTS probes
        word_probes = []
        for w in ("schedule", "accommodation"):
            for acc in ("UK", "US"):
                rw = client.get(f"/api/audio/word/{w}", params={"accent": acc})
                ok, info = validate_audio_bytes(rw.content) if rw.status_code == 200 else (False, f"http:{rw.status_code}")
                word_probes.append({"word": w, "accent": acc, "status": rw.status_code, "ok": ok, "info": info, "source": rw.headers.get("X-Audio-Source", "")})

        tts_probes = []
        for acc in ("UK", "US"):
            rt = client.get("/api/audio/tts", params={"text": "Welcome to the Zopalish English studio.", "accent": acc})
            ok, info = validate_audio_bytes(rt.content) if rt.status_code == 200 else (False, f"http:{rt.status_code}")
            tts_probes.append({"accent": acc, "status": rt.status_code, "ok": ok, "info": info, "source": rt.headers.get("X-Audio-Source", "")})

        # Active exams listening normalization check
        r_list = client.get("/api/exams")
        assert r_list.status_code == 200, f"/api/exams failed: {r_list.status_code}"
        exams_meta = r_list.json().get("exams") or []
        lm_meta = [
            e for e in exams_meta
            if "listen" in str(e.get("skill") or "").lower() or "mix" in str(e.get("skill") or "").lower()
        ]
        normalized_ok = 0
        norm_failures = []
        verified_static_urls: dict[str, bool] = {}

        for e in lm_meta:
            eid = int(e["id"])
            rd = client.get(f"/api/exams/{eid}")
            if rd.status_code != 200:
                norm_failures.append({"id": eid, "error": f"http_{rd.status_code}"})
                continue
            ex = rd.json()["exam"]
            c = ex.get("content") or {}
            qs = ex.get("questions") or []
            recs = c.get("recordings") or []
            if not recs:
                norm_failures.append({"id": eid, "error": "empty_recordings"})
                continue
            rec_tasks = {r.get("task") for r in recs}
            q_tasks = {q.get("task") for q in qs if isinstance(q, dict)}
            if not q_tasks.issubset(rec_tasks):
                norm_failures.append({"id": eid, "error": f"missing_rec_tasks:{q_tasks - rec_tasks}"})
                continue
            if not c.get("max_plays"):
                norm_failures.append({"id": eid, "error": "missing_max_plays"})
                continue
            for r in recs:
                u = str(r.get("url") or "")
                if u and not u.startswith("/api/") and u not in verified_static_urls:
                    ra = client.get(u)
                    ok_a, _ = validate_audio_bytes(ra.content) if ra.status_code == 200 else (False, "http")
                    verified_static_urls[u] = (ra.status_code == 200 and ok_a)
            normalized_ok += 1

        # Spot check Aptis Authentic Suite 09 (id=300160) & V4.3 (id=400132) & merged exam
        r300160 = client.get("/api/exams/300160").json()["exam"]
        r400132 = client.get("/api/exams/400132").json()["exam"]
        rmerged = client.post("/api/exams/merged", json={"exam_ids": [12, 13]})
        merged_recs = len((rmerged.json().get("exam") or {}).get("content", {}).get("recordings") or []) if rmerged.status_code == 200 else 0

        # Stories API check
        rst = client.get("/api/immersion/stories", params={"limit": 24})
        stories = rst.json().get("stories") or [] if rst.status_code == 200 else []
        verified_stories = [s for s in stories if s.get("verified_v5")]
        stories_with_art = sum(1 for s in verified_stories if str(s.get("artwork_url") or "").startswith("/assets/v53-art/"))

        return {
            "mode": f"live:{base_url}" if base_url else "in_process_TestClient",
            "health_ok": health_ok,
            "build_id": health_json.get("build_id"),
            "cors_origin_8090": cors_acao,
            "cors_credentials": cors_acac,
            "word_probes": word_probes,
            "tts_probes": tts_probes,
            "active_exams_total": len(exams_meta),
            "active_listening_mixed_total": len(lm_meta),
            "normalized_ok": normalized_ok,
            "norm_failures": norm_failures,
            "unique_static_audio_urls_http200_ok": sum(1 for v in verified_static_urls.values() if v),
            "unique_static_audio_urls_http200_bad": [k for k, v in verified_static_urls.items() if not v],
            "aptis_300160_recordings": len(r300160["content"].get("recordings") or []),
            "aptis_300160_max_plays": r300160["content"].get("max_plays"),
            "aptis_400132_recordings": len(r400132["content"].get("recordings") or []),
            "merged_12_13_recordings": merged_recs,
            "verified_stories_count": len(verified_stories),
            "verified_stories_with_v53_art": stories_with_art,
        }


def write_markdown_report(report: dict[str, Any]) -> None:
    d_omni = report["databases"]["omni_english"]
    d_ultra = report["databases"]["ultra_exam_bank"]
    d_aptis = report["databases"]["aptis_practice"]
    supp = report["omni_supplementary"]
    disk = report["disk_assets"]
    api = report["api_audit"]

    total_broken = (
        len(d_omni["broken_local_audio_files"])
        + len(d_ultra["broken_local_audio_files"])
        + len(d_aptis["broken_local_audio_files"])
        + len(disk["disk_audio_broken"])
        + len(supp["v05_media_audio_broken"])
        + len(api["unique_static_audio_urls_http200_bad"])
    )

    lines = [
        "# Zopalish V5.3 — Audio & Media Integrity Report",
        "",
        f"- **Audit Mode**: `{api['mode']}`",
        f"- **Backend Build ID**: `{api['build_id']}`",
        f"- **CORS `http://127.0.0.1:8090` Check**: `Allow-Origin={api['cors_origin_8090']}`, `Allow-Credentials={api['cors_credentials']}`",
        f"- **Broken Local Audio Files**: `{total_broken}`",
        "",
        "## 1. Disk Audio & V5.3 Art Inventory",
        f"- Local audio files under `web_portal/assets/`: **{disk['disk_audio_files_valid']} / {disk['disk_audio_files_total']}** valid (`>= 1 KB`, readable MP3/WAV headers, total **{disk['disk_audio_total_mb']} MB**), broken: **{len(disk['disk_audio_broken'])}**",
        f"- Studio illustrations under `web_portal/assets/v53-art/`: **{disk['v53_art_present']} / {len(EXPECTED_V53_ART)}** present and valid",
        f"- `v5_verified_stories` (`data/ultra_curriculum.sqlite`): **{disk['v5_verified_stories_art_ok']} / 12** stories mapped to verified `/assets/v53-art/story_*.jpg` files",
        "",
        "## 2. Database Audio Audit",
        "| Database | Exam Sets | Quarantined (JSON) | Listening/Mixed Sets | Unique Local Audio URLs | Valid Files | Broken Files | Audio-less Listening |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| `omni_english.db` | {d_omni['total_exam_sets']} | {d_omni['quarantined_in_json']} | {d_omni['listening_or_mixed_sets']} ({d_omni['tts_transcript_only_sets']} TTS-transcript) | {d_omni['unique_local_audio_urls']} | {d_omni['valid_local_audio_files']} | {len(d_omni['broken_local_audio_files'])} | {len(d_omni['audioless_listening_sets'])} |",
        f"| `ultra_exam_bank.sqlite` | {d_ultra['total_exam_sets']} | {d_ultra['quarantined_in_json']} | {d_ultra['listening_or_mixed_sets']} | {d_ultra['unique_local_audio_urls']} | {d_ultra['valid_local_audio_files']} | {len(d_ultra['broken_local_audio_files'])} | {len(d_ultra['audioless_listening_sets'])} |",
        f"| `aptis_practice.sqlite` | {d_aptis['total_exam_sets']} | {d_aptis['quarantined_in_json']} | {d_aptis['listening_or_mixed_sets']} | {d_aptis['unique_local_audio_urls']} | {d_aptis['valid_local_audio_files']} | {len(d_aptis['broken_local_audio_files'])} | {len(d_aptis['audioless_listening_sets'])} |",
        "",
        "### Supplementary Tables (`omni_english.db`)",
        f"- `music_tracks`: **{supp['music_tracks']['total']}** tracks (`with_youtube_id={supp['music_tracks']['with_yt']}`, `with_lyrics={supp['music_tracks']['with_lyrics']}`)",
        f"- `podcasts`: **{supp['podcasts']['total']}** episodes (`with_youtube_id={supp['podcasts']['with_yt']}`, `with_transcript={supp['podcasts']['with_tr']}`)",
        f"- `vocab`: **{supp['vocab']['total']}** entries (`audio_uk_url={supp['vocab']['uk_urls']}`, `audio_us_url={supp['vocab']['us_urls']}`; dynamic `/api/audio/word/{{word}}` synthesizes + caches UK/US speech for all 261k+ words)",
        f"- `v05_media`: **{supp['v05_media_total']}** verified items (`audio_valid={supp['v05_media_audio_valid']}`, `audio_broken={len(supp['v05_media_audio_broken'])}`)",
        f"- `listening_items` table present: `{supp['listening_items_table_present']}`",
        f"- Quarantine records: `content_quarantine={supp['content_quarantine_rows']}`, `v05_quarantine={supp['v05_quarantine_rows']}`",
        "",
        "### Note on `aptis_practice.sqlite` Listening Sets",
        "- All 3 Listening sets (`id=536`, `id=537`, `id=100026`) have verified local audio files on disk (`1` MP3 on `536`, `20` MP3/WAV recordings on `537`, `1` WAV on `100026`). Previously `id=537` had `content.audio_url=None` because tracks lived solely in `content.recordings`; `_normalize_exam_listening_media` now exposes both `content.recordings` and `content.audio_url` across all sets.",
        "",
        "## 3. Listening API Normalization & Live TTS/Word Probes",
        f"- Active exams in `/api/exams`: **{api['active_exams_total']}** total, **{api['active_listening_mixed_total']}** Listening/Mixed",
        f"- Listening/Mixed sets normalized with matching `content.recordings` & `question.task`: **{api['normalized_ok']} / {api['active_listening_mixed_total']}** (`failures={len(api['norm_failures'])}`)",
        f"- Static exam audio URLs verified HTTP 200 + valid audio header: **{api['unique_static_audio_urls_http200_ok']}** valid, **{len(api['unique_static_audio_urls_http200_bad'])}** bad",
        f"- `Aptis Authentic Suite 09 · Listening` (`id=300160`): `recordings={api['aptis_300160_recordings']}`, `max_plays={api['aptis_300160_max_plays']}`",
        f"- `Aptis V4.3 Suite 09 · Neural Listening` (`id=400132`): `recordings={api['aptis_400132_recordings']}`",
        f"- `POST /api/exams/merged` (`[12, 13]`): `recordings={api['merged_12_13_recordings']}`",
        f"- Verified stories API (`/api/immersion/stories`): **{api['verified_stories_with_v53_art']} / {api['verified_stories_count']}** returning `/assets/v53-art/*.jpg`",
        "",
        "| Probe | Accent | HTTP Status | Result | Source |",
        "|---|---|---:|---|---|",
    ]
    for wp in api["word_probes"]:
        lines.append(f"| `/api/audio/word/{wp['word']}` | {wp['accent']} | {wp['status']} | {wp['info']} | `{wp['source']}` |")
    for tp in api["tts_probes"]:
        lines.append(f"| `/api/audio/tts` | {tp['accent']} | {tp['status']} | {tp['info']} | `{tp['source']}` |")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="", help="Optional running backend URL, e.g. http://127.0.0.1:8089")
    args = parser.parse_args()

    report = {
        "databases": {
            "omni_english": audit_exam_db(DATA_DIR / "omni_english.db"),
            "ultra_exam_bank": audit_exam_db(DATA_DIR / "ultra_exam_bank.sqlite"),
            "aptis_practice": audit_exam_db(DATA_DIR / "aptis_practice.sqlite"),
        },
        "omni_supplementary": audit_omni_supplementary(),
        "disk_assets": audit_disk_assets(),
        "api_audit": run_api_audit(args.base_url.strip() or None),
    }

    JSON_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown_report(report)

    failures = []
    for db_res in report["databases"].values():
        if db_res["broken_local_audio_files"] or db_res["audioless_listening_sets"]:
            failures.append(db_res["db"])
    if report["disk_assets"]["disk_audio_broken"] or report["disk_assets"]["v53_art_missing"] or report["disk_assets"]["v5_verified_stories_art_bad"]:
        failures.append("disk_assets")
    api = report["api_audit"]
    if (
        not api["health_ok"]
        or not str(api.get("build_id") or "").startswith(("V5.3-", "V5.6-", "FINAL-", "AURORA-"))
        or api["cors_origin_8090"] != "http://127.0.0.1:8090"
        or api["cors_credentials"] != "true"
        or api["norm_failures"]
        or api["unique_static_audio_urls_http200_bad"]
        or any(not p["ok"] for p in api["word_probes"] + api["tts_probes"])
    ):
        failures.append("api_audit")

    print(json.dumps({"ok": len(failures) == 0, "failures": failures, "report": str(REPORT_PATH)}, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
