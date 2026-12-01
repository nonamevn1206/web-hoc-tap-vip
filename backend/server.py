"""
OmniEnglish AI V3 — Production FastAPI Server (Port 8088 / OMNI_PORT).
Serves `web_portal/` and all REST endpoints backed by `data/omni_english.db` (SQLite WAL + FTS5)
plus 4-tier Neural/Dictionary Audio, 44-IPA Phonics Lab, 120 Skill Tracks, 2,400+ YouTube Videos,
and 525+ IELTS / TOEIC / Aptis Exam Questions.
"""
from __future__ import annotations

import html
import json
import os
import random
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import uvicorn
import yt_dlp
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from youtube_transcript_api import YouTubeTranscriptApi

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import ai_engine, audio_engine, phonics  # noqa: E402

DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"
WEB_DIR = PROJECT_ROOT / "web_portal"

DEFAULT_SETTINGS: dict[str, str] = {
    "ai_provider": "offline",
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:3b",
    "groq_api_key": "",
    "groq_model": "llama-3.3-70b-versatile",
    "openrouter_api_key": "",
    "openrouter_model": "deepseek/deepseek-chat",
    "hf_api_key": "",
    "hf_model": "Qwen/Qwen2.5-72B-Instruct",
    "gemini_api_key": "",
    "gemini_model": "gemini-2.0-flash",
    "openai_base_url": "https://api.openai.com/v1",
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
}

WEAK_TOPIC_LABELS: dict[str, str] = {
    "Tenses": "Thì động từ & Hòa hợp thì",
    "Prepositions": "Giới từ & Cụm giới từ",
    "Reading Inference": "Suy luận ngữ cảnh Đọc hiểu",
    "T/F/NG Logic": "Bẫy True / False / Not Given",
    "Paraphrase": "Nhận diện Paraphrase đồng nghĩa",
    "Listening Distractors": "Bẫy tự sửa & Nhiễu thông tin Nghe",
    "Business Vocab": "Từ vựng Thương mại & Công sở TOEIC",
    "Cohesion": "Liên kết mạch văn & Từ nối",
    "Participles": "Mệnh đề phân từ & Rút gọn",
}

app = FastAPI(title="OmniEnglish AI V3 API", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn(readonly: bool = False) -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not initialized. Run backend/harvester.py first.")
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    if readonly:
        conn.execute("PRAGMA query_only = ON;")
    return conn


def build_fts_query(raw: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9\u00C0-\u1EF9]+", raw or "")
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens[:6])


def _xray_sentence(text: str) -> str:
    return re.sub(r"([bcdfghjklmnpqrstvwxyz])\s+([aeiou])", r"\1‿\2", text, flags=re.IGNORECASE)


def estimate_cefr(text: str) -> str:
    words = re.findall(r"[A-Za-z]+", text or "")
    if not words:
        return "B1"
    avg_len = sum(len(w) for w in words) / len(words)
    long_words = sum(1 for w in words if len(w) >= 8)
    wc = len(words)
    score = avg_len * 1.1 + (long_words / wc) * 8.0 + min(3.0, wc / 10.0)
    if score < 5.6:
        return "A1"
    if score < 6.8:
        return "A2"
    if score < 8.0:
        return "B1"
    if score < 9.3:
        return "B2"
    if score < 10.8:
        return "C1"
    return "C2"


def extract_youtube_id(url_or_id: str) -> str | None:
    s = (url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    m = re.search(r"(?:v=|/v/|youtu\.be/|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else None


def _clean_transcript_items(raw_items: list[Any]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    buf_text: list[str] = []
    buf_start: float | None = None
    buf_end: float = 0.0

    for item in raw_items:
        txt = getattr(item, "text", None) if not isinstance(item, dict) else item.get("text")
        start = float(getattr(item, "start", 0.0) if not isinstance(item, dict) else item.get("start", 0.0))
        dur = float(getattr(item, "duration", 2.5) if not isinstance(item, dict) else item.get("duration", 2.5))
        txt = html.unescape(str(txt or "")).replace("\n", " ")
        txt = re.sub(r"\[[^\]]*\]", "", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue

        if buf_start is None:
            buf_start = start
        buf_text.append(txt)
        buf_end = max(buf_end, start + max(0.8, dur))

        joined = " ".join(buf_text).strip()
        span = buf_end - buf_start
        if (joined.endswith((".", "!", "?")) and len(joined) >= 24) or span >= 7.5 or len(joined) >= 115:
            cleaned.append(
                {
                    "idx": len(cleaned),
                    "start": round(buf_start, 2),
                    "start_sec": round(buf_start, 2),
                    "duration": round(max(1.5, min(14.0, span)), 2),
                    "duration_sec": round(max(1.5, min(14.0, span)), 2),
                    "text": joined,
                    "cefr": estimate_cefr(joined),
                    "xray": _xray_sentence(joined),
                }
            )
            buf_text = []
            buf_start = None
            buf_end = 0.0

    if buf_text and buf_start is not None:
        joined = " ".join(buf_text).strip()
        cleaned.append(
            {
                "idx": len(cleaned),
                "start": round(buf_start, 2),
                "start_sec": round(buf_start, 2),
                "duration": round(max(1.5, min(14.0, buf_end - buf_start)), 2),
                "duration_sec": round(max(1.5, min(14.0, buf_end - buf_start)), 2),
                "text": joined,
                "cefr": estimate_cefr(joined),
                "xray": _xray_sentence(joined),
            }
        )
    return cleaned


def _fetch_transcript_via_ytdlp(video_id: str) -> list[dict[str, Any]]:
    ydl_opts = {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en", "en-US", "en-GB", "en-orig"],
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 10,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if not info:
                return []
            subs = info.get("subtitles") or {}
            autos = info.get("automatic_captions") or {}
            tracks = None
            for src in (subs, autos):
                for lang in ("en", "en-US", "en-GB", "en-orig"):
                    if lang in src and src[lang]:
                        tracks = src[lang]
                        break
                if tracks:
                    break
            if not tracks:
                return []
            json3_url = next((t.get("url") for t in tracks if t.get("ext") == "json3" and t.get("url")), None)
            if json3_url:
                r = httpx.get(json3_url, timeout=10.0)
                if r.status_code == 200:
                    data = r.json()
                    raw_items: list[dict[str, Any]] = []
                    for ev in data.get("events", []):
                        segs = ev.get("segs") or []
                        txt = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
                        if txt:
                            raw_items.append({
                                "text": txt,
                                "start": float(ev.get("tStartMs", 0)) / 1000.0,
                                "duration": max(1.0, float(ev.get("dDurationMs", 2500)) / 1000.0),
                            })
                    return _clean_transcript_items(raw_items)
    except Exception:
        return []
    return []


def _vtt_time_to_sec(ts: str) -> float:
    parts = ts.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return 0.0


def _parse_vtt_items(vtt_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    blocks = re.split(r"\r?\n\r?\n+", vtt_text.strip())
    last_lines: list[str] = []
    for blk in blocks:
        lines = [l.strip() for l in blk.splitlines() if l.strip()]
        ts_idx = next((i for i, l in enumerate(lines) if "-->" in l), -1)
        if ts_idx < 0:
            continue
        m = re.search(r"(\d{1,2}:[\d:\.]+)\s*-->\s*(\d{1,2}:[\d:\.]+)", lines[ts_idx])
        if not m:
            continue
        start = _vtt_time_to_sec(m.group(1))
        end = _vtt_time_to_sec(m.group(2))
        dur = end - start
        if dur <= 0.08:
            continue
        raw_lines: list[str] = []
        for l in lines[ts_idx + 1:]:
            clean = re.sub(r"<[^>]+>", "", l)
            clean = html.unescape(clean)
            clean = re.sub(r"\[[^\]]*\]", "", clean)
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                raw_lines.append(clean)
        if not raw_lines:
            continue
        if last_lines and raw_lines[0] == last_lines[-1] and len(raw_lines) > 1:
            new_part = " ".join(raw_lines[1:]).strip()
        elif last_lines and raw_lines == last_lines:
            continue
        else:
            new_part = " ".join(raw_lines).strip()
        last_lines = raw_lines
        if new_part:
            items.append({"start": start, "duration": dur, "text": new_part})
    return items


def _fetch_via_invidious(vid: str) -> list[dict[str, Any]]:
    for base in ("https://yewtu.be", "https://yt.chocolatemoo53.com"):
        try:
            r = httpx.get(f"{base}/api/v1/captions/{vid}", timeout=8.0)
            if r.status_code != 200 or "captions" not in r.text:
                continue
            caps = r.json().get("captions", [])
            en = (
                next((c for c in caps if c.get("languageCode") == "en" and "auto" not in (c.get("label") or "").lower()), None)
                or next((c for c in caps if (c.get("languageCode") or "").startswith("en")), None)
            )
            if not en:
                continue
            vtt_r = httpx.get(base + en["url"], timeout=10.0)
            if vtt_r.status_code == 200 and "WEBVTT" in vtt_r.text[:40]:
                items = _parse_vtt_items(vtt_r.text)
                if len(items) >= 5:
                    return _clean_transcript_items(items)
        except Exception:
            continue
    return []


def fetch_youtube_transcript_segments(video_id: str) -> list[dict[str, Any]]:
    inv_segs = _fetch_via_invidious(video_id)
    if inv_segs:
        return inv_segs

    api = YouTubeTranscriptApi()
    raw_items: list[Any] = []
    try:
        raw_items = list(api.fetch(video_id, languages=["en", "en-US", "en-GB", "en-AU"]))
    except Exception:
        try:
            tlist = api.list(video_id)
            chosen = None
            for t in tlist:
                if (getattr(t, "language_code", "") or "").startswith("en"):
                    chosen = t
                    break
            if chosen is not None:
                raw_items = list(chosen.fetch())
        except Exception:
            raw_items = []

    if raw_items:
        segs = _clean_transcript_items(raw_items)
        if segs:
            return segs

    ytdlp_segs = _fetch_transcript_via_ytdlp(video_id)
    if ytdlp_segs:
        return ytdlp_segs

    raise HTTPException(
        status_code=404,
        detail=f"Video {video_id} không có phụ đề tiếng Anh hoặc đang bị giới hạn truy cập.",
    )


def _get_settings_dict(conn: sqlite3.Connection) -> dict[str, str]:
    settings = dict(DEFAULT_SETTINGS)
    for row in conn.execute("SELECT key, value FROM app_settings").fetchall():
        settings[row["key"]] = row["value"]
    return settings


def _record_study_and_xp(
    conn: sqlite3.Connection,
    skill: str = "general",
    minutes_spent: int = 0,
    cards_reviewed: int = 0,
    xp_earned: int = 0,
) -> dict[str, Any]:
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    prof = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
    if prof is None:
        conn.execute(
            "INSERT INTO user_profile(id, streak_days, xp, level, last_study_date, total_minutes) VALUES (1, 1, 0, 1, ?, 0)",
            (today,),
        )
        prof = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()

    streak = int(prof["streak_days"])
    last_d = prof["last_study_date"]
    if last_d == yesterday:
        streak += 1
    elif last_d != today:
        streak = max(1, streak if (minutes_spent == 0 and cards_reviewed == 0 and xp_earned == 0) else 1)

    new_xp = int(prof["xp"]) + max(0, int(xp_earned))
    new_level = 1 + (new_xp // 250)
    new_mins = int(prof["total_minutes"]) + max(0, int(minutes_spent))

    conn.execute(
        """
        UPDATE user_profile
        SET streak_days = ?, xp = ?, level = ?, last_study_date = ?, total_minutes = ?
        WHERE id = 1
        """,
        (streak, new_xp, new_level, today, new_mins),
    )

    if minutes_spent > 0 or cards_reviewed > 0 or xp_earned > 0:
        conn.execute(
            """
            INSERT INTO study_activity(study_date, skill, minutes_spent, cards_reviewed, xp_earned)
            VALUES (?, ?, ?, ?, ?)
            """,
            (today, skill, max(0, minutes_spent), max(0, cards_reviewed), max(0, xp_earned)),
        )

    updated = dict(conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone())
    updated["next_level_xp"] = updated["level"] * 250
    return updated


# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------
class StudyLogPayload(BaseModel):
    skill: str = "general"
    minutes_spent: int = 5
    cards_reviewed: int = 0
    xp_earned: int = 15


class DeckCreatePayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = ""


class SrsAddPayload(BaseModel):
    vocab_id: int | None = None
    word: str | None = None
    deck_id: int | None = None


class SrsReviewPayload(BaseModel):
    card_id: int
    quality: int = Field(..., ge=0, le=5)


class YoutubeImportPayload(BaseModel):
    url: str
    tag: str = "#daily"
    category: str = ""


class YoutubeScorePayload(BaseModel):
    mode: str = "dictation"
    score: int = Field(0, ge=0, le=100)
    last_sentence_idx: int = 0
    minutes_spent: int = 3


class CompleteScorePayload(BaseModel):
    score: int = Field(100, ge=0, le=100)
    minutes_spent: int = 5


class ExamSubmitPayload(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    duration_sec: int = 300
    ai_score: float | None = None
    notes: str = ""


class AiEvaluatePayload(BaseModel):
    mode: str = "writing"
    text: str = ""
    task_type: str = "task2"
    part: str = "Part 2"
    prompt: str = ""
    duration_sec: int = 60
    model_answer: str = ""


# ---------------------------------------------------------------------------
# IPA, Phonics & Spelling Arena + 4-Tier Neural Audio Engine
# ---------------------------------------------------------------------------
@app.get("/api/ipa/phonemes")
def get_ipa_phonemes() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        rows = conn.execute("SELECT * FROM ipa_phonemes ORDER BY id ASC").fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["spelling_patterns"] = json.loads(d.get("spelling_patterns_json") or "[]")
            d["minimal_pairs"] = json.loads(d.get("minimal_pairs_json") or "[]")
            d["example_words"] = json.loads(d.get("example_words_json") or "[]")
            items.append(d)
        return {"phonemes": items, "count": len(items)}
    finally:
        conn.close()


@app.get("/api/ipa/breakdown/{word}")
def get_word_breakdown(word: str) -> dict[str, Any]:
    clean = re.sub(r"[^A-Za-z'\-\s]", "", word or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid word")
    info = phonics.analyze_word_phonics(clean)
    conn = get_conn(readonly=True)
    try:
        row = conn.execute(
            "SELECT ipa_uk, ipa_us, pos, cefr, meaning_vi, meaning_en FROM vocab WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1",
            (clean.lower(),),
        ).fetchone()
        if row:
            info.update(dict(row))
        else:
            info.update({"ipa_uk": "", "ipa_us": "", "pos": "word", "cefr": "B2", "meaning_vi": "", "meaning_en": ""})
        return info
    finally:
        conn.close()


@app.get("/api/spelling/arena")
def get_spelling_arena(count: int = Query(12, ge=4, le=25)) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        rows = conn.execute(
            """
            SELECT id, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example
            FROM vocab
            WHERE tags LIKE '%#spelling%' AND length(word) >= 5
            ORDER BY RANDOM() LIMIT ?
            """,
            (count,),
        ).fetchall()
        if len(rows) < count:
            extra = conn.execute(
                """
                SELECT id, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example
                FROM vocab
                WHERE meaning_vi != '' AND length(word) BETWEEN 6 AND 15 AND word NOT LIKE '% %'
                ORDER BY RANDOM() LIMIT ?
                """,
                (count - len(rows),),
            ).fetchall()
            rows = list(rows) + list(extra)

        items = []
        for r in rows:
            d = dict(r)
            if not d["syllables"] or not d["phonics_breakdown"]:
                syl, ph = phonics.quick_syllables_and_phonics(d["word"])
                d["syllables"] = d["syllables"] or syl
                d["phonics_breakdown"] = d["phonics_breakdown"] or ph
            items.append(d)
        return {"items": items, "count": len(items)}
    finally:
        conn.close()


@app.get("/api/audio/tts")
async def audio_tts(
    text: str = Query(..., min_length=1, max_length=800),
    accent: str = Query("US", max_length=10),
    rate: str = Query("+0%", max_length=10),
) -> FileResponse:
    try:
        mp3_path = await audio_engine.synthesize_tts_mp3(text=text, accent=accent, rate=rate)
        return FileResponse(str(mp3_path), media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=604800"})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Audio synthesis failed: {exc}")


@app.get("/api/audio/word/{word}")
async def audio_word(
    word: str,
    accent: str = Query("UK", max_length=10),
    slow: int = Query(0, ge=0, le=1),
) -> FileResponse:
    clean = re.sub(r"[^A-Za-z'\-\s]", "", word or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid word")
    conn = get_conn()
    try:
        mp3_path = await audio_engine.get_word_audio_mp3(clean, accent=accent, slow=bool(slow), conn=conn)
        return FileResponse(str(mp3_path), media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=604800"})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Word audio failed: {exc}")
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dashboard, Roadmap & Study Activity
# ---------------------------------------------------------------------------
@app.get("/api/analytics/dashboard")
def get_dashboard() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        prof_row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        profile = dict(prof_row) if prof_row else {
            "id": 1, "streak_days": 1, "xp": 0, "level": 1,
            "last_study_date": date.today().isoformat(), "total_minutes": 0,
        }
        profile["next_level_xp"] = profile["level"] * 250

        today = date.today().isoformat()
        today_agg = conn.execute(
            """
            SELECT COALESCE(SUM(minutes_spent),0) AS mins,
                   COALESCE(SUM(cards_reviewed),0) AS cards,
                   COALESCE(SUM(xp_earned),0) AS xp
            FROM study_activity WHERE study_date = ?
            """,
            (today,),
        ).fetchone()
        today_exams = conn.execute(
            "SELECT COUNT(*) AS c FROM exam_attempts WHERE date(created_at) = ?",
            (today,),
        ).fetchone()["c"]

        cards_today = int(today_agg["cards"])
        mins_today = int(today_agg["mins"])
        daily_quests = [
            {"id": "q_srs", "title_vi": "Ôn tập 10 thẻ từ vựng SRS", "progress": min(10, cards_today), "target": 10, "done": cards_today >= 10, "xp": 30},
            {"id": "q_time", "title_vi": "Tập trung học 15 phút (YouTube / IPA / Ngữ pháp)", "progress": min(15, mins_today), "target": 15, "done": mins_today >= 15, "xp": 40},
            {"id": "q_exam", "title_vi": "Hoàn thành 1 bài luyện thi IELTS / TOEIC / Aptis", "progress": min(1, int(today_exams)), "target": 1, "done": int(today_exams) >= 1, "xp": 50},
        ]

        srs_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM srs_cards GROUP BY status").fetchall()
        status_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
        due_count = int(conn.execute("SELECT COUNT(*) FROM srs_cards WHERE next_review_date <= date('now', 'localtime')").fetchone()[0])

        start_90 = (date.today() - timedelta(days=89)).isoformat()
        heat_rows = conn.execute(
            """
            SELECT study_date, COALESCE(SUM(minutes_spent),0) AS mins,
                   COALESCE(SUM(cards_reviewed),0) AS cards,
                   COALESCE(SUM(xp_earned),0) AS xp
            FROM study_activity
            WHERE study_date >= ?
            GROUP BY study_date
            """,
            (start_90,),
        ).fetchall()
        heat_map = {r["study_date"]: dict(r) for r in heat_rows}
        heatmap = []
        for i in range(90):
            d_str = (date.today() - timedelta(days=89 - i)).isoformat()
            info = heat_map.get(d_str, {"mins": 0, "cards": 0, "xp": 0})
            xp_v = int(info["xp"])
            lvl = 0 if xp_v == 0 else (1 if xp_v < 30 else (2 if xp_v < 70 else (3 if xp_v < 130 else 4)))
            heatmap.append({"date": d_str, "minutes": int(info["mins"]), "cards": int(info["cards"]), "xp": xp_v, "level": lvl})

        roadmap = [dict(r) for r in conn.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()]
        featured_youtube = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, video_id, title, channel_name, thumbnail_url, tags, cefr,
                       duration_sec, has_transcript, sentence_count, last_sentence_idx,
                       best_dictation_score, best_shadowing_score
                FROM videos
                ORDER BY has_transcript DESC, id ASC LIMIT 8
                """
            ).fetchall()
        ]
        attempts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT ea.*, es.title AS exam_title
                FROM exam_attempts ea
                JOIN exam_sets es ON es.id = ea.exam_id
                ORDER BY ea.created_at DESC LIMIT 30
                """
            ).fetchall()
        ]
        weak_topics = [dict(r) for r in conn.execute("SELECT * FROM weak_topics ORDER BY miss_count DESC, total_attempts DESC").fetchall()]

        next_day = next((d for d in roadmap if not d["completed"]), roadmap[0] if roadmap else None)
        next_grammar = conn.execute("SELECT id, slug, cefr, title_vi FROM grammar_modules WHERE completed = 0 ORDER BY order_num ASC LIMIT 1").fetchone()

        wr_done = int(conn.execute("SELECT COUNT(*) FROM skill_tracks WHERE skill = 'writing' AND completed = 1").fetchone()[0])
        sp_done = int(conn.execute("SELECT COUNT(*) FROM skill_tracks WHERE skill = 'speaking' AND completed = 1").fetchone()[0])
        rl_done = int(conn.execute("SELECT COUNT(*) FROM skill_tracks WHERE skill IN ('reading', 'listening') AND completed = 1").fetchone()[0])
        total_vids = int(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0])

        return {
            "profile": profile,
            "daily_quests": daily_quests,
            "quests_completed": sum(1 for q in daily_quests if q["done"]),
            "srs_summary": {
                "due_count": due_count,
                "learning": status_map.get("learning", 0),
                "reviewing": status_map.get("reviewing", 0),
                "mastered": status_map.get("mastered", 0),
                "total_cards": sum(status_map.values()),
            },
            "track_summary": {
                "writing_done": wr_done,
                "speaking_done": sp_done,
                "rl_done": rl_done,
            },
            "total_videos": total_vids,
            "heatmap": heatmap,
            "roadmap": roadmap,
            "roadmap_completed": sum(1 for d in roadmap if d["completed"]),
            "featured_youtube": featured_youtube,
            "exam_attempts": attempts,
            "weak_topics": weak_topics,
            "counts": {
                "vocab": int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]),
                "videos": total_vids,
                "grammar": int(conn.execute("SELECT COUNT(*) FROM grammar_modules").fetchone()[0]),
                "tracks": int(conn.execute("SELECT COUNT(*) FROM skill_tracks").fetchone()[0]),
                "exams": int(conn.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0]),
            },
            "quick_resume": {
                "youtube": featured_youtube[0] if featured_youtube else None,
                "roadmap_day": next_day,
                "grammar": dict(next_grammar) if next_grammar else None,
            },
        }
    finally:
        conn.close()


@app.post("/api/roadmap/{day_number}/toggle")
def toggle_roadmap_day(day_number: int) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM roadmap_days WHERE day_number = ?", (day_number,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Roadmap day not found")
        new_state = 0 if row["completed"] else 1
        completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if new_state else None
        conn.execute("UPDATE roadmap_days SET completed = ?, completed_at = ? WHERE day_number = ?", (new_state, completed_at, day_number))
        profile = _record_study_and_xp(conn, skill=row["focus_skill"], minutes_spent=15 if new_state else 0, xp_earned=25 if new_state else 0)
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM roadmap_days WHERE day_number = ?", (day_number,)).fetchone())
        return {"day": updated, "profile": profile}
    finally:
        conn.close()


@app.post("/api/study/log")
def log_study(payload: StudyLogPayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        profile = _record_study_and_xp(
            conn,
            skill=payload.skill,
            minutes_spent=payload.minutes_spent,
            cards_reviewed=payload.cards_reviewed,
            xp_earned=payload.xp_earned,
        )
        conn.commit()
        return {"ok": True, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 261k+ Vocabulary FTS5 Search, Lookup & Arena
# ---------------------------------------------------------------------------
def _serialize_vocab(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["definition_en"] = d.get("meaning_en", "")
    d["example_en"] = d.get("example", "")
    d["audio_url"] = d.get("audio_uk_url") or d.get("audio_us_url") or ""
    if not d.get("syllables") or not d.get("phonics_breakdown"):
        syl, ph = phonics.quick_syllables_and_phonics(d.get("word", ""))
        d["syllables"] = d.get("syllables") or syl
        d["phonics_breakdown"] = d.get("phonics_breakdown") or ph
    d["synonyms"] = []
    return d


@app.get("/api/search")
def search_vocab(
    q: str = Query("", max_length=100),
    tag: str = Query("", max_length=50),
    cefr: str = Query("", max_length=10),
    limit: int = Query(40, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    conn = get_conn(readonly=True)
    try:
        fts_q = build_fts_query(q)
        where_clauses: list[str] = []
        params: list[Any] = []

        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where_clauses.append("v.cefr = ?")
            params.append(cefr.upper())

        if tag:
            clean_tag = tag.strip().lower()
            if not clean_tag.startswith("#"):
                clean_tag = "#" + clean_tag
            where_clauses.append("v.tags LIKE ?")
            params.append(f"%{clean_tag}%")

        if fts_q:
            where_sql = (" AND " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT v.*, bm25(vocab_fts) AS rank,
                       CASE WHEN sc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                FROM vocab_fts
                JOIN vocab v ON v.id = vocab_fts.rowid
                LEFT JOIN srs_cards sc ON sc.vocab_id = v.id
                WHERE vocab_fts MATCH ? {where_sql}
                ORDER BY
                    CASE WHEN lower(v.word) = lower(?) THEN 0
                         WHEN lower(v.word) LIKE lower(?) THEN 1
                         ELSE 2 END,
                    CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END,
                    rank ASC
                LIMIT ? OFFSET ?
            """
            clean_raw = q.strip()
            rows = conn.execute(sql, [fts_q, *params, clean_raw, f"{clean_raw}%", limit, offset]).fetchall()
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT v.*,
                       CASE WHEN sc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                FROM vocab v
                LEFT JOIN srs_cards sc ON sc.vocab_id = v.id
                {where_sql}
                ORDER BY CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END, v.id ASC
                LIMIT ? OFFSET ?
            """
            rows = conn.execute(sql, [*params, limit, offset]).fetchall()

        items = [_serialize_vocab(r) for r in rows]
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {"items": items, "count": len(items), "elapsed_ms": elapsed_ms}
    finally:
        conn.close()


@app.get("/api/vocab/lookup/{word}")
async def lookup_word(word: str) -> dict[str, Any]:
    clean_word = re.sub(r"[^A-Za-z0-9'\-\s]", "", word).strip().lower()
    if not clean_word:
        raise HTTPException(status_code=400, detail="Invalid word")

    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT v.*, CASE WHEN sc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
            FROM vocab v
            LEFT JOIN srs_cards sc ON sc.vocab_id = v.id
            WHERE lower(v.word) = ?
            ORDER BY v.enriched DESC, CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END, v.id ASC
            LIMIT 1
            """,
            (clean_word,),
        ).fetchone()

        need_fetch = row is None or (not row["ipa_uk"] and not row["audio_uk_url"] and not row["audio_us_url"]) or row["enriched"] == 0
        if need_fetch and " " not in clean_word:
            try:
                async with httpx.AsyncClient(timeout=3.5) as client:
                    resp = await client.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{clean_word}")
                    if resp.status_code == 200:
                        data = resp.json()
                        if isinstance(data, list) and data:
                            entry = data[0]
                            ipa_uk = ""
                            ipa_us = ""
                            aud_uk = ""
                            aud_us = ""
                            for p in entry.get("phonetics", []):
                                txt = p.get("text") or ""
                                aud = p.get("audio") or ""
                                if aud:
                                    if "-uk" in aud.lower() and not aud_uk:
                                        aud_uk = aud
                                    elif "-us" in aud.lower() and not aud_us:
                                        aud_us = aud
                                    elif not aud_us:
                                        aud_us = aud
                                if txt:
                                    if "-uk" in aud.lower() and not ipa_uk:
                                        ipa_uk = txt
                                    elif "-us" in aud.lower() and not ipa_us:
                                        ipa_us = txt
                                    elif not ipa_uk:
                                        ipa_uk = txt
                            ipa_us = ipa_us or ipa_uk or entry.get("phonetic") or ""
                            ipa_uk = ipa_uk or ipa_us
                            aud_uk = aud_uk or aud_us
                            aud_us = aud_us or aud_uk

                            meanings = entry.get("meanings", [])
                            pos = meanings[0].get("partOfSpeech", "noun") if meanings else "noun"
                            defs = meanings[0].get("definitions", []) if meanings else []
                            def_en = defs[0].get("definition", "") if defs else ""
                            ex_en = defs[0].get("example", "") if defs else ""
                            syl, phon = phonics.quick_syllables_and_phonics(clean_word)

                            if row is not None:
                                conn.execute(
                                    """
                                    UPDATE vocab
                                    SET ipa_uk = CASE WHEN ipa_uk = '' THEN ? ELSE ipa_uk END,
                                        ipa_us = CASE WHEN ipa_us = '' THEN ? ELSE ipa_us END,
                                        syllables = CASE WHEN syllables = '' THEN ? ELSE syllables END,
                                        phonics_breakdown = CASE WHEN phonics_breakdown = '' THEN ? ELSE phonics_breakdown END,
                                        audio_uk_url = CASE WHEN audio_uk_url = '' THEN ? ELSE audio_uk_url END,
                                        audio_us_url = CASE WHEN audio_us_url = '' THEN ? ELSE audio_us_url END,
                                        meaning_en = CASE WHEN meaning_en = '' OR meaning_en LIKE 'CEFR %' THEN ? ELSE meaning_en END,
                                        example = CASE WHEN example = '' THEN ? ELSE example END,
                                        enriched = 1
                                    WHERE id = ?
                                    """,
                                    (ipa_uk, ipa_us, syl, phon, aud_uk, aud_us, def_en, ex_en, row["id"]),
                                )
                            else:
                                conn.execute(
                                    """
                                    INSERT OR IGNORE INTO vocab
                                    (word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, audio_uk_url, audio_us_url, tags, enriched)
                                    VALUES (?, ?, ?, ?, ?, ?, 'B2', '', ?, ?, ?, ?, '#b2', 1)
                                    """,
                                    (clean_word, ipa_uk, ipa_us, syl, phon, pos, def_en, ex_en, aud_uk, aud_us),
                                )
                            conn.commit()
                            row = conn.execute(
                                """
                                SELECT v.*, CASE WHEN sc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                                FROM vocab v
                                LEFT JOIN srs_cards sc ON sc.vocab_id = v.id
                                WHERE lower(v.word) = ?
                                ORDER BY v.enriched DESC, v.id ASC LIMIT 1
                                """,
                                (clean_word,),
                            ).fetchone()
            except Exception:
                pass

        if row is None:
            syl, phon = phonics.quick_syllables_and_phonics(clean_word)
            return {
                "found": False,
                "id": None,
                "word": clean_word,
                "pos": "word",
                "cefr": "B2",
                "tags": "",
                "ipa_uk": "",
                "ipa_us": "",
                "syllables": syl,
                "phonics_breakdown": phon,
                "audio_uk_url": "",
                "audio_us_url": "",
                "audio_url": "",
                "meaning_en": "Chưa có định nghĩa trong từ điển cục bộ.",
                "definition_en": "Chưa có định nghĩa trong từ điển cục bộ.",
                "meaning_vi": "Chưa có nghĩa tiếng Việt",
                "example": "",
                "example_en": "",
                "synonyms": [],
                "in_srs": 0,
            }

        res = _serialize_vocab(row)
        res["found"] = True
        return res
    finally:
        conn.close()


@app.get("/api/vocab/stats")
def get_vocab_stats() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        total = int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0])
        cefr_rows = conn.execute("SELECT cefr, COUNT(*) AS cnt FROM vocab GROUP BY cefr").fetchall()
        tag_counts = {}
        for t in ("#ielts", "#toeic", "#aptis", "#oxford", "#idioms", "#spelling", "#a1", "#a2", "#b1", "#b2", "#c1", "#c2"):
            tag_counts[t] = int(conn.execute("SELECT COUNT(*) FROM vocab WHERE tags LIKE ?", (f"%{t}%",)).fetchone()[0])

        srs_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM srs_cards GROUP BY status").fetchall()
        srs_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
        due_count = int(conn.execute("SELECT COUNT(*) FROM srs_cards WHERE next_review_date <= date('now','localtime')").fetchone()[0])
        return {
            "total_vocabulary": total,
            "cefr_distribution": {r["cefr"]: int(r["cnt"]) for r in cefr_rows},
            "tag_counts": tag_counts,
            "srs": {
                "learning": srs_map.get("learning", 0),
                "reviewing": srs_map.get("reviewing", 0),
                "mastered": srs_map.get("mastered", 0),
                "total": sum(srs_map.values()),
                "due": due_count,
            },
        }
    finally:
        conn.close()


@app.get("/api/vocab/arena")
def get_vocab_arena(
    tag: str = Query("", max_length=40),
    cefr: str = Query("", max_length=10),
    count: int = Query(10, ge=4, le=20),
) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["meaning_vi != ''", "length(word) >= 3"]
        params: list[Any] = []
        if tag:
            t = tag.strip().lower()
            if not t.startswith("#"):
                t = "#" + t
            where.append("tags LIKE ?")
            params.append(f"%{t}%")
        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
            params.append(cefr.upper())

        where_sql = " AND ".join(where)
        targets = conn.execute(
            f"SELECT id, word, pos, cefr, tags, ipa_uk, syllables, phonics_breakdown, meaning_vi, meaning_en, example FROM vocab WHERE {where_sql} ORDER BY RANDOM() LIMIT ?",
            [*params, count],
        ).fetchall()
        if len(targets) < 4:
            targets = conn.execute(
                "SELECT id, word, pos, cefr, tags, ipa_uk, syllables, phonics_breakdown, meaning_vi, meaning_en, example FROM vocab WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT ?",
                (count,),
            ).fetchall()

        distractor_pool = conn.execute("SELECT meaning_vi FROM vocab WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT 80").fetchall()
        pool_meanings = [r["meaning_vi"] for r in distractor_pool if r["meaning_vi"]]

        questions = []
        for idx, t in enumerate(targets):
            correct = t["meaning_vi"]
            wrongs = [m for m in pool_meanings if m != correct]
            random.shuffle(wrongs)
            opts = [correct, *wrongs[:3]]
            random.shuffle(opts)
            questions.append(
                {
                    "id": f"arena_{t['id']}_{idx}",
                    "vocab_id": t["id"],
                    "word": t["word"],
                    "pos": t["pos"],
                    "cefr": t["cefr"],
                    "ipa": t["ipa_uk"],
                    "syllables": t["syllables"],
                    "phonics_breakdown": t["phonics_breakdown"],
                    "example_en": t["example"],
                    "options": opts,
                    "answer": correct,
                    "answer_index": opts.index(correct),
                }
            )
        return {"questions": questions, "count": len(questions)}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Decks & SM-2 Spaced Repetition
# ---------------------------------------------------------------------------
@app.get("/api/decks")
def list_decks() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        rows = conn.execute(
            """
            SELECT d.*,
                   COUNT(sc.id) AS card_count,
                   SUM(CASE WHEN sc.next_review_date <= date('now','localtime') THEN 1 ELSE 0 END) AS due_count
            FROM user_decks d
            LEFT JOIN srs_cards sc ON sc.deck_id = d.id
            GROUP BY d.id
            ORDER BY d.id ASC
            """
        ).fetchall()
        return {"decks": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.post("/api/decks")
def create_deck(payload: DeckCreatePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        conn.execute("INSERT INTO user_decks(name, description) VALUES (?, ?)", (payload.name.strip(), payload.description.strip()))
        conn.commit()
        row = conn.execute("SELECT * FROM user_decks WHERE name = ?", (payload.name.strip(),)).fetchone()
        return {"deck": dict(row)}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Tên bộ thẻ đã tồn tại.")
    finally:
        conn.close()


@app.post("/api/srs/add")
def add_srs_card(payload: SrsAddPayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        deck_id = payload.deck_id
        if not deck_id:
            drow = conn.execute("SELECT id FROM user_decks ORDER BY id ASC LIMIT 1").fetchone()
            if not drow:
                conn.execute("INSERT INTO user_decks(name, description) VALUES ('Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định')")
                drow = conn.execute("SELECT id FROM user_decks ORDER BY id ASC LIMIT 1").fetchone()
            deck_id = int(drow["id"])

        vocab_id = payload.vocab_id
        if not vocab_id and payload.word:
            clean_w = payload.word.strip().lower()
            vrow = conn.execute("SELECT id FROM vocab WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1", (clean_w,)).fetchone()
            if not vrow:
                syl, ph = phonics.quick_syllables_and_phonics(clean_w)
                conn.execute(
                    "INSERT OR IGNORE INTO vocab(word, syllables, phonics_breakdown, pos, cefr, tags) VALUES (?, ?, ?, 'noun', 'B2', '#b2')",
                    (clean_w, syl, ph),
                )
                vrow = conn.execute("SELECT id FROM vocab WHERE lower(word) = ? LIMIT 1", (clean_w,)).fetchone()
            vocab_id = int(vrow["id"])

        if not vocab_id:
            raise HTTPException(status_code=400, detail="Cần vocab_id hoặc word")

        conn.execute(
            """
            INSERT INTO srs_cards(deck_id, vocab_id, ease_factor, interval, repetitions, next_review_date, status)
            VALUES (?, ?, 2.5, 0, 0, date('now', 'localtime'), 'learning')
            ON CONFLICT(vocab_id) DO UPDATE SET deck_id = excluded.deck_id
            """,
            (deck_id, vocab_id),
        )
        conn.commit()
        card = conn.execute(
            """
            SELECT sc.*, v.word, v.pos, v.cefr, v.ipa_uk, v.ipa_us, v.syllables, v.phonics_breakdown,
                   v.audio_uk_url, v.audio_us_url, v.meaning_en AS definition_en, v.meaning_vi, v.example AS example_en
            FROM srs_cards sc
            JOIN vocab v ON v.id = sc.vocab_id
            WHERE sc.vocab_id = ?
            """,
            (vocab_id,),
        ).fetchone()
        return {"ok": True, "card": dict(card)}
    finally:
        conn.close()


@app.get("/api/srs/due")
def get_srs_due(
    deck_id: int | None = Query(None),
    limit: int = Query(30, ge=1, le=100),
    include_all: bool = Query(False),
) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["1=1"]
        params: list[Any] = []
        if deck_id:
            where.append("sc.deck_id = ?")
            params.append(deck_id)
        if not include_all:
            where.append("sc.next_review_date <= date('now', 'localtime')")

        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT sc.*, d.name AS deck_name,
                   v.word, v.pos, v.cefr, v.tags, v.ipa_uk, v.ipa_us, v.syllables, v.phonics_breakdown,
                   v.audio_uk_url, v.audio_us_url, v.meaning_en AS definition_en, v.meaning_vi, v.example AS example_en
            FROM srs_cards sc
            JOIN vocab v ON v.id = sc.vocab_id
            JOIN user_decks d ON d.id = sc.deck_id
            WHERE {where_sql}
            ORDER BY sc.next_review_date ASC, sc.id ASC
            LIMIT ?
            """,
            [*params, limit],
        ).fetchall()

        cards = []
        for r in rows:
            item = dict(r)
            item["audio_url"] = item.get("audio_uk_url") or item.get("audio_us_url") or ""
            item["synonyms"] = []
            cards.append(item)

        due_total = int(conn.execute("SELECT COUNT(*) FROM srs_cards WHERE next_review_date <= date('now','localtime')").fetchone()[0])
        all_total = int(conn.execute("SELECT COUNT(*) FROM srs_cards").fetchone()[0])
        return {"cards": cards, "due_count": due_total, "total_cards": all_total}
    finally:
        conn.close()


@app.post("/api/srs/review")
def review_srs_card(payload: SrsReviewPayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM srs_cards WHERE id = ?", (payload.card_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Card not found")

        q = payload.quality
        ef = float(row["ease_factor"])
        interval = int(row["interval"])
        reps = int(row["repetitions"])

        if q < 3:
            reps = 0
            interval = 1
            status = "learning"
        else:
            if reps == 0:
                interval = 1
            elif reps == 1:
                interval = 6
            else:
                interval = max(1, round(interval * ef))
            reps += 1
            status = "mastered" if (interval >= 21 and reps >= 3) else "reviewing"

        ef = max(1.3, round(ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), 4))
        next_date = (date.today() + timedelta(days=interval)).isoformat()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            UPDATE srs_cards
            SET ease_factor = ?, interval = ?, repetitions = ?, next_review_date = ?, status = ?, last_reviewed_at = ?
            WHERE id = ?
            """,
            (ef, interval, reps, next_date, status, now_str, payload.card_id),
        )
        profile = _record_study_and_xp(conn, skill="vocab", minutes_spent=1, cards_reviewed=1, xp_earned=10)
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM srs_cards WHERE id = ?", (payload.card_id,)).fetchone())
        return {"ok": True, "card": updated, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# YouTube Studio (1,500-2,500+ Videos, Lazy Transcript Hydration, Bulk Importer)
# ---------------------------------------------------------------------------
def _resolve_video_row(conn: sqlite3.Connection, vid_or_id: str) -> sqlite3.Row | None:
    s = str(vid_or_id).strip()
    if s.isdigit():
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (int(s),)).fetchone()
        if row:
            return row
    return conn.execute("SELECT * FROM videos WHERE video_id = ?", (s,)).fetchone()


def _query_youtube_videos(
    tag: str = "",
    q: str = "",
    cefr: str = "",
    has_transcript: int | None = None,
    page: int = 1,
    limit: int = 24,
) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["1=1"]
        params: list[Any] = []
        if tag and tag.lower() != "all":
            clean_tag = tag.strip().lower()
            if not clean_tag.startswith("#"):
                clean_tag = "#" + clean_tag
            where.append("lower(tags) LIKE ?")
            params.append(f"%{clean_tag}%")
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title LIKE ? OR channel_name LIKE ? OR tags LIKE ?)")
            params.extend([like, like, like])
        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
            params.append(cefr.upper())
        if has_transcript is not None:
            where.append("has_transcript = ?")
            params.append(int(has_transcript))

        where_sql = " AND ".join(where)
        total = int(conn.execute(f"SELECT COUNT(*) FROM videos WHERE {where_sql}", params).fetchone()[0])
        offset = (page - 1) * limit
        rows = conn.execute(
            f"""
            SELECT id, video_id, title, channel_name, thumbnail_url, tags, cefr,
                   duration_sec, has_transcript, sentence_count, last_sentence_idx,
                   best_dictation_score, best_shadowing_score, created_at
            FROM videos
            WHERE {where_sql}
            ORDER BY has_transcript DESC, id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["category"] = d["tags"]
            items.append(d)
        total_pages = max(1, (total + limit - 1) // limit)
        return {
            "items": items,
            "videos": items,
            "lessons": items,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
        }
    finally:
        conn.close()


@app.get("/api/youtube/videos")
def list_youtube_videos(
    tag: str = Query("", max_length=60),
    q: str = Query("", max_length=100),
    cefr: str = Query("", max_length=10),
    has_transcript: int | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
) -> dict[str, Any]:
    return _query_youtube_videos(tag=tag, q=q, cefr=cefr, has_transcript=has_transcript, page=page, limit=limit)


@app.get("/api/youtube/lessons")
def list_youtube_lessons_alias(
    category: str = Query("", max_length=60),
    cefr: str = Query("", max_length=10),
    limit: int = Query(48, ge=1, le=100),
) -> dict[str, Any]:
    res = _query_youtube_videos(tag=category, q="", cefr=cefr, has_transcript=None, page=1, limit=limit)
    return {"lessons": res["items"], "items": res["items"], "total": res["total"]}


@app.get("/api/youtube/lesson/{vid}")
@app.get("/api/youtube/lessons/{vid}")
def get_youtube_lesson_detail(vid: str) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = _resolve_video_row(conn, vid)
        if not row:
            yt_id = extract_youtube_id(vid)
            if not yt_id:
                raise HTTPException(status_code=404, detail="YouTube video not found")
            conn.execute(
                "INSERT OR IGNORE INTO videos(video_id, title, channel_name, thumbnail_url, tags, cefr) VALUES (?, ?, 'YouTube Creator', ?, '#daily', 'B1')",
                (yt_id, f"YouTube Lesson ({yt_id})", f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM videos WHERE video_id = ?", (yt_id,)).fetchone()

        ref_id = int(row["id"])
        seg_rows = conn.execute("SELECT * FROM video_segments WHERE video_ref_id = ? ORDER BY idx ASC", (ref_id,)).fetchall()

        if not seg_rows:
            segs = fetch_youtube_transcript_segments(row["video_id"])
            for s in segs:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO video_segments(video_ref_id, idx, start_sec, duration_sec, text, cefr)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (ref_id, s["idx"], s["start_sec"], s["duration_sec"], s["text"], s["cefr"]),
                )
            last_end = int(round(segs[-1]["start_sec"] + segs[-1]["duration_sec"])) if segs else 0
            conn.execute(
                """
                UPDATE videos
                SET has_transcript = 1, sentence_count = ?,
                    duration_sec = CASE WHEN duration_sec = 0 THEN ? ELSE duration_sec END
                WHERE id = ?
                """,
                (len(segs), last_end, ref_id),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM videos WHERE id = ?", (ref_id,)).fetchone()
            seg_rows = conn.execute("SELECT * FROM video_segments WHERE video_ref_id = ? ORDER BY idx ASC", (ref_id,)).fetchall()

        sentences = []
        for sr in seg_rows:
            sentences.append(
                {
                    "idx": sr["idx"],
                    "start": sr["start_sec"],
                    "start_sec": sr["start_sec"],
                    "duration": sr["duration_sec"],
                    "duration_sec": sr["duration_sec"],
                    "text": sr["text"],
                    "cefr": sr["cefr"],
                    "xray": _xray_sentence(sr["text"]),
                }
            )
        lesson = dict(row)
        lesson["sentences"] = sentences
        lesson["segments"] = sentences
        return {"lesson": lesson, "video": lesson, "segments": sentences}
    finally:
        conn.close()


@app.post("/api/youtube/import")
@app.post("/api/youtube/create")
async def import_youtube(payload: YoutubeImportPayload) -> dict[str, Any]:
    raw_url = payload.url.strip()
    if not raw_url:
        raise HTTPException(status_code=400, detail="Cần cung cấp URL YouTube, Playlist hoặc @Channel.")

    tag = (payload.tag or payload.category or "#daily").strip().lower()
    if not tag.startswith("#"):
        tag = "#" + tag

    is_collection = any(tok in raw_url for tok in ("playlist", "list=", "/@", "/channel/", "/c/", "/videos"))
    single_vid = extract_youtube_id(raw_url) if not is_collection else None

    conn = get_conn()
    try:
        if single_vid:
            existing = conn.execute("SELECT * FROM videos WHERE video_id = ?", (single_vid,)).fetchone()
            if existing and int(existing["has_transcript"]) == 1:
                detail = get_youtube_lesson_detail(single_vid)
                return {**detail, "imported_count": 1, "created": False}

            segs = fetch_youtube_transcript_segments(single_vid)
            title = f"YouTube Lesson ({single_vid})"
            channel = "YouTube Creator"
            thumb = f"https://i.ytimg.com/vi/{single_vid}/hqdefault.jpg"
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={single_vid}&format=json")
                    if r.status_code == 200:
                        meta = r.json()
                        title = meta.get("title") or title
                        channel = meta.get("author_name") or channel
                        thumb = meta.get("thumbnail_url") or thumb
            except Exception:
                pass

            last_end = int(round(segs[-1]["start_sec"] + segs[-1]["duration_sec"])) if segs else 0
            overall_cefr = estimate_cefr(" ".join(s["text"] for s in segs[:20]))
            conn.execute(
                """
                INSERT INTO videos(video_id, title, channel_name, thumbnail_url, tags, cefr, duration_sec, has_transcript, sentence_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(video_id) DO UPDATE SET
                    title = excluded.title,
                    has_transcript = 1,
                    sentence_count = excluded.sentence_count
                """,
                (single_vid, title, channel, thumb, tag, overall_cefr, last_end, len(segs)),
            )
            ref_id = int(conn.execute("SELECT id FROM videos WHERE video_id = ?", (single_vid,)).fetchone()[0])
            for s in segs:
                conn.execute(
                    "INSERT OR IGNORE INTO video_segments(video_ref_id, idx, start_sec, duration_sec, text, cefr) VALUES (?, ?, ?, ?, ?, ?)",
                    (ref_id, s["idx"], s["start_sec"], s["duration_sec"], s["text"], s["cefr"]),
                )
            conn.commit()
            detail = get_youtube_lesson_detail(single_vid)
            return {**detail, "imported_count": 1, "created": True, "video_id": single_vid}

        # Bulk Playlist or @Channel import via yt-dlp
        target_url = raw_url
        if raw_url.startswith("@"):
            target_url = f"https://www.youtube.com/{raw_url}/videos"

        ydl_opts = {
            "extract_flat": "in_playlist",
            "playlistend": 80,
            "quiet": True,
            "no_warnings": True,
            "ignoreerrors": True,
            "socket_timeout": 12,
        }
        imported_items: list[dict[str, Any]] = []
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target_url, download=False)
            if not info:
                raise HTTPException(status_code=400, detail="Không thể trích xuất danh sách video từ URL này.")
            entries = info.get("entries") or ([info] if info.get("id") else [])
            ch_fallback = info.get("channel") or info.get("uploader") or "YouTube Channel"
            for e in entries:
                if not isinstance(e, dict):
                    continue
                vid = e.get("id")
                if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(vid)):
                    continue
                title = (e.get("title") or f"Video {vid}").strip()
                if title in ("[Private video]", "[Deleted video]"):
                    continue
                dur = int(e.get("duration") or 0)
                thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                conn.execute(
                    """
                    INSERT OR IGNORE INTO videos(video_id, title, channel_name, thumbnail_url, tags, cefr, duration_sec)
                    VALUES (?, ?, ?, ?, ?, 'B1', ?)
                    """,
                    (vid, title, e.get("channel") or ch_fallback, thumb, tag, dur),
                )
                imported_items.append({"video_id": vid, "title": title})
        conn.commit()
        if not imported_items:
            raise HTTPException(status_code=400, detail="Không tìm thấy video hợp lệ trong link vừa nhập.")
        return {"ok": True, "imported_count": len(imported_items), "count": len(imported_items), "items": imported_items[:12]}
    finally:
        conn.close()


@app.post("/api/youtube/lesson/{vid}/score")
@app.post("/api/youtube/lessons/{vid}/score")
def save_youtube_score(vid: str, payload: YoutubeScorePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = _resolve_video_row(conn, vid)
        if not row:
            raise HTTPException(status_code=404, detail="YouTube video not found")
        ref_id = int(row["id"])
        if payload.mode == "shadowing":
            new_best = max(float(row["best_shadowing_score"]), float(payload.score))
            conn.execute(
                "UPDATE videos SET best_shadowing_score = ?, last_sentence_idx = ? WHERE id = ?",
                (new_best, payload.last_sentence_idx, ref_id),
            )
        else:
            new_best = max(float(row["best_dictation_score"]), float(payload.score))
            conn.execute(
                "UPDATE videos SET best_dictation_score = ?, last_sentence_idx = ? WHERE id = ?",
                (new_best, payload.last_sentence_idx, ref_id),
            )
        xp = max(10, payload.score // 4)
        profile = _record_study_and_xp(conn, skill=f"youtube_{payload.mode}", minutes_spent=max(1, payload.minutes_spent), xp_earned=xp)
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM videos WHERE id = ?", (ref_id,)).fetchone())
        return {"ok": True, "lesson": updated, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Grammar A1-C2 (60+) & 4-Skill Mastery Tracks (120)
# ---------------------------------------------------------------------------
@app.get("/api/grammar")
def list_grammar(cefr: str = Query("", max_length=10), q: str = Query("", max_length=80)) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["1=1"]
        params: list[Any] = []
        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
            params.append(cefr.upper())
        if q.strip():
            like = f"%{q.strip()}%"
            where.append("(title_vi LIKE ? OR title_en LIKE ? OR summary_vi LIKE ? OR formula LIKE ?)")
            params.extend([like, like, like, like])
        where_sql = " AND ".join(where)
        rows = conn.execute(f"SELECT * FROM grammar_modules WHERE {where_sql} ORDER BY order_num ASC", params).fetchall()
        modules = []
        for r in rows:
            item = dict(r)
            item["examples"] = json.loads(item.pop("examples_json", "[]") or "[]")
            item["exercises"] = json.loads(item.pop("exercises_json", "[]") or "[]")
            modules.append(item)
        return {"modules": modules, "count": len(modules)}
    finally:
        conn.close()


@app.post("/api/grammar/{module_id}/complete")
def complete_grammar(module_id: int, payload: CompleteScorePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM grammar_modules WHERE id = ?", (module_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Grammar module not found")
        best = max(int(row["best_score"]), payload.score)
        conn.execute("UPDATE grammar_modules SET completed = 1, best_score = ? WHERE id = ?", (best, module_id))
        profile = _record_study_and_xp(conn, skill="grammar", minutes_spent=max(1, payload.minutes_spent), xp_earned=max(15, payload.score // 3))
        conn.commit()
        return {"ok": True, "id": module_id, "best_score": best, "profile": profile}
    finally:
        conn.close()


@app.get("/api/tracks")
def list_skill_tracks(skill: str = Query("", max_length=30)) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        sk = skill.strip().lower()
        if sk == "reading_listening":
            rows = conn.execute("SELECT * FROM skill_tracks WHERE skill IN ('reading', 'listening') ORDER BY skill ASC, unit_number ASC").fetchall()
        elif sk:
            rows = conn.execute("SELECT * FROM skill_tracks WHERE lower(skill) = ? ORDER BY unit_number ASC", (sk,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM skill_tracks ORDER BY skill ASC, unit_number ASC").fetchall()

        tracks = []
        for r in rows:
            d = dict(r)
            cloze = json.loads(d.get("cloze_template_json") or "{}")
            fws = json.loads(d.get("frameworks_json") or "[]")
            fillers = json.loads(d.get("fillers_json") or "[]")
            ex = json.loads(d.get("exercise_json") or "{}")
            d["cloze_template"] = cloze
            d["frameworks"] = fws
            d["fillers"] = fillers
            d["exercise"] = ex
            d["strategy_vi"] = d.get("guide_vi", "")
            d["prompt_en"] = ex.get("prompt", "") or cloze.get("prompt", "") or d.get("subtitle_vi", "")
            d["model_answer"] = ex.get("model_answer", "") or cloze.get("full_text", "")
            tracks.append(d)
        return {"tracks": tracks, "count": len(tracks)}
    finally:
        conn.close()


@app.post("/api/tracks/{track_id}/complete")
def complete_skill_track(track_id: int, payload: CompleteScorePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM skill_tracks WHERE id = ?", (track_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Skill track not found")
        best = max(float(row["best_score"]), float(payload.score))
        conn.execute("UPDATE skill_tracks SET completed = 1, best_score = ? WHERE id = ?", (best, track_id))
        profile = _record_study_and_xp(conn, skill=f"track_{row['skill']}", minutes_spent=max(1, payload.minutes_spent), xp_earned=max(20, payload.score // 3))
        conn.commit()
        return {"ok": True, "id": track_id, "best_score": best, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# IELTS, TOEIC & Aptis CBT Exams + Weak-Topic Drills
# ---------------------------------------------------------------------------
@app.get("/api/exams")
def list_exams(exam_type: str = Query("", max_length=20), skill: str = Query("", max_length=30)) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["1=1"]
        params: list[Any] = []
        if exam_type:
            where.append("upper(exam_type) = upper(?)")
            params.append(exam_type.strip())
        if skill:
            where.append("lower(skill) = lower(?)")
            params.append(skill.strip())
        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT e.id, e.slug, e.exam_type, e.skill, e.title, e.subtitle_vi,
                   e.duration_mins, e.difficulty_label,
                   (SELECT MAX(score_converted) FROM exam_attempts a WHERE a.exam_id = e.id) AS best_score,
                   (SELECT COUNT(*) FROM exam_attempts a WHERE a.exam_id = e.id) AS attempt_count
            FROM exam_sets e
            WHERE {where_sql}
            ORDER BY e.id ASC
            """,
            params,
        ).fetchall()
        return {"exams": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.get("/api/exams/drill/{tag:path}")
def get_weak_topic_drill(tag: str) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        target_tag = tag.strip().lower()
        rows = conn.execute("SELECT id, exam_type, skill, title, questions_json FROM exam_sets").fetchall()
        matched_questions: list[dict[str, Any]] = []
        for r in rows:
            qs = json.loads(r["questions_json"] or "[]")
            for q in qs:
                q_tag = str(q.get("topic_tag", "")).strip().lower()
                if q_tag == target_tag or target_tag in q_tag:
                    q_copy = dict(q)
                    q_copy["exam_title"] = r["title"]
                    q_copy["exam_type"] = r["exam_type"]
                    q_copy["skill"] = r["skill"]
                    matched_questions.append(q_copy)

        topic_row = conn.execute("SELECT * FROM weak_topics WHERE lower(tag) = ?", (target_tag,)).fetchone()
        return {
            "tag": tag,
            "label_vi": topic_row["label_vi"] if topic_row else WEAK_TOPIC_LABELS.get(tag, tag),
            "questions": matched_questions[:15],
            "count": len(matched_questions[:15]),
        }
    finally:
        conn.close()


@app.get("/api/exams/{exam_id}")
def get_exam_detail(exam_id: int) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        row = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Exam set not found")
        item = dict(row)
        item["content"] = json.loads(item.pop("content_json", "{}") or "{}")
        item["questions"] = json.loads(item.pop("questions_json", "[]") or "[]")
        return {"exam": item}
    finally:
        conn.close()


def _convert_exam_score(exam_type: str, raw: float, max_score: float, ai_score: float | None = None) -> float:
    if ai_score is not None:
        return round(float(ai_score), 1)
    ratio = raw / max(1.0, max_score)
    et = exam_type.upper()
    if et == "TOEIC":
        return float(round(5 + ratio * 490))
    if et == "APTIS":
        return float(round(ratio * 50))
    band = 4.0 + ratio * 5.0
    return round(band * 2.0) / 2.0


@app.post("/api/exams/{exam_id}/submit")
def submit_exam(exam_id: int, payload: ExamSubmitPayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM exam_sets WHERE id = ?", (exam_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Exam set not found")

        questions = json.loads(row["questions_json"] or "[]")
        skill = row["skill"]
        exam_type = row["exam_type"]
        item_results: list[dict[str, Any]] = []
        correct_count = 0
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if questions and skill.lower() not in ("writing", "speaking"):
            for idx, q in enumerate(questions):
                qid = str(q.get("id", f"q{idx + 1}"))
                user_ans = str(payload.answers.get(qid, "")).strip()
                expected = str(q.get("answer", "")).strip()
                is_correct = user_ans.lower() == expected.lower() and expected != ""
                if not is_correct and "answer_index" in q and user_ans.isdigit():
                    is_correct = int(user_ans) == int(q["answer_index"])
                if is_correct:
                    correct_count += 1

                tag = q.get("topic_tag") or ("Reading Inference" if "reading" in skill.lower() else "Listening Distractors")
                label_vi = WEAK_TOPIC_LABELS.get(tag, tag)
                conn.execute(
                    """
                    INSERT INTO weak_topics(tag, label_vi, miss_count, total_attempts, last_missed_at)
                    VALUES (?, ?, ?, 1, ?)
                    ON CONFLICT(tag) DO UPDATE SET
                        total_attempts = weak_topics.total_attempts + 1,
                        miss_count = weak_topics.miss_count + ?,
                        last_missed_at = CASE WHEN ? > 0 THEN ? ELSE weak_topics.last_missed_at END
                    """,
                    (tag, label_vi, 0 if is_correct else 1, now_str, 0 if is_correct else 1, 0 if is_correct else 1, now_str),
                )
                item_results.append(
                    {
                        "id": qid,
                        "user_answer": user_ans,
                        "correct_answer": expected,
                        "is_correct": is_correct,
                        "topic_tag": tag,
                        "explanation_vi": q.get("explanation_vi", ""),
                        "evidence_id": q.get("evidence_id", ""),
                    }
                )
            max_score = float(len(questions))
            raw_score = float(correct_count)
            converted = _convert_exam_score(exam_type, raw_score, max_score, payload.ai_score)
        else:
            max_score = 9.0 if exam_type.upper() == "IELTS" else (50.0 if exam_type.upper() == "APTIS" else 200.0)
            converted = float(payload.ai_score if payload.ai_score is not None else (6.5 if exam_type.upper() == "IELTS" else 35.0))
            raw_score = converted

        conn.execute(
            """
            INSERT INTO exam_attempts(exam_id, exam_type, skill, score_raw, score_converted, max_score, duration_sec, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (exam_id, exam_type, skill, raw_score, converted, max_score, max(10, payload.duration_sec), json.dumps({"item_results": item_results, "notes": payload.notes}, ensure_ascii=False)),
        )
        mins = max(2, round(payload.duration_sec / 60))
        profile = _record_study_and_xp(conn, skill=f"{exam_type.lower()}_{skill.lower()}", minutes_spent=mins, xp_earned=50)
        conn.commit()
        weak = [dict(r) for r in conn.execute("SELECT * FROM weak_topics ORDER BY miss_count DESC").fetchall()]
        return {
            "ok": True,
            "exam_id": exam_id,
            "exam_type": exam_type,
            "skill": skill,
            "score_raw": raw_score,
            "max_score": max_score,
            "score_converted": converted,
            "item_results": item_results,
            "weak_topics": weak,
            "profile": profile,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# AI Router, Settings & Database Proof
# ---------------------------------------------------------------------------
@app.post("/api/ai/evaluate")
async def ai_evaluate(payload: AiEvaluatePayload) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        settings = _get_settings_dict(conn)
    finally:
        conn.close()

    if payload.mode.lower() == "speaking":
        return await ai_engine.evaluate_speaking(
            settings=settings,
            transcript=payload.text,
            part=payload.part,
            prompt=payload.prompt,
            duration_sec=payload.duration_sec,
            model_answer=payload.model_answer,
        )
    return await ai_engine.evaluate_writing(
        settings=settings,
        essay=payload.text,
        task_type=payload.task_type,
        prompt=payload.prompt,
    )


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        settings = _get_settings_dict(conn)
        safe = {}
        for k, v in settings.items():
            if "api_key" in k and v:
                safe[k] = v[:4] + "****" + v[-4:] if len(v) > 10 else "****"
                safe[f"{k}_configured"] = True
            else:
                safe[k] = v
                if "api_key" in k:
                    safe[f"{k}_configured"] = False
        return {"settings": safe}
    finally:
        conn.close()


@app.post("/api/settings")
def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    conn = get_conn()
    try:
        for k, v in payload.items():
            if k not in DEFAULT_SETTINGS:
                continue
            val_str = str(v or "").strip()
            if "api_key" in k and "****" in val_str:
                continue
            conn.execute(
                "INSERT INTO app_settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, val_str),
            )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@app.get("/api/ai/ollama-models")
async def get_ollama_models(url: str = Query("http://localhost:11434")) -> dict[str, Any]:
    return await ai_engine.detect_ollama_models(url)


@app.get("/api/db/proof")
def get_db_proof() -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        tables = [
            "vocab", "vocab_fts", "ipa_phonemes", "user_decks", "srs_cards",
            "videos", "video_segments", "grammar_modules", "skill_tracks",
            "exam_sets", "exam_attempts", "weak_topics", "study_activity",
            "user_profile", "roadmap_days", "app_settings",
        ]
        counts = {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}
        exam_q_total = sum(
            len(json.loads(r[0] or "[]"))
            for r in conn.execute("SELECT questions_json FROM exam_sets").fetchall()
        )
        counts["total_exam_questions"] = exam_q_total
        counts["videos_with_transcript"] = int(conn.execute("SELECT COUNT(*) FROM videos WHERE has_transcript = 1").fetchone()[0])
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        size_mb = round(DB_PATH.stat().st_size / (1024 * 1024), 2) if DB_PATH.exists() else 0.0
        return {"counts": counts, "journal_mode": journal_mode, "size_mb": size_mb}
    finally:
        conn.close()


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "omnienglish-ai"}


if WEB_DIR.exists():
    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(str(WEB_DIR / "index.html"))

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web_portal")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("OMNI_PORT", "8088")))
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=True, forwarded_allow_ips="*")
