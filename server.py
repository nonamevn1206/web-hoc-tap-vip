"""
OmniEnglish AI — FastAPI Backend Server (Port 8080).
Serves the Zero-Build Web Portal (`web_portal/`) and all SQLite FTS5 + SM-2 + YouTube + AI endpoints.
"""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from youtube_transcript_api import YouTubeTranscriptApi

import ai_engine

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
WEB_DIR = BASE_DIR / "web_portal"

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

app = FastAPI(title="OmniEnglish AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn(readonly: bool = False) -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not initialized. Run harvester.py first.")
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0, check_same_thread=False)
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
        return "A2"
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
    patterns = [
        r"(?:v=|/v/|youtu\.be/|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        m = re.search(pat, s)
        if m:
            return m.group(1)
    return None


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
    for base in ("https://yt.chocolatemoo53.com", "https://inv.nadeko.net"):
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
                if len(items) >= 8:
                    return items
        except Exception:
            continue
    return []


def fetch_youtube_transcript_segments(video_id: str) -> list[dict[str, Any]]:
    api = YouTubeTranscriptApi()
    raw_items: list[Any] = []
    try:
        tr = api.fetch(video_id, languages=["en", "en-US", "en-GB", "en-AU"])
        raw_items = list(tr)
    except Exception:
        try:
            tlist = api.list(video_id)
            chosen = None
            try:
                chosen = tlist.find_transcript(["en", "en-US", "en-GB", "en-AU"])
            except Exception:
                try:
                    chosen = tlist.find_generated_transcript(["en", "en-US", "en-GB"])
                except Exception:
                    for t in tlist:
                        if (getattr(t, "language_code", "") or "").startswith("en"):
                            chosen = t
                            break
            if chosen is not None:
                raw_items = list(chosen.fetch())
        except Exception:
            raw_items = _fetch_via_invidious(video_id)

    if not raw_items:
        raw_items = _fetch_via_invidious(video_id)

    if not raw_items:
        raise HTTPException(status_code=404, detail=f"Video {video_id} không có phụ đề tiếng Anh hoặc đang bị giới hạn truy cập.")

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
        ends_sentence = joined.endswith((".", "!", "?"))
        if (ends_sentence and len(joined) >= 24) or span >= 7.5 or len(joined) >= 115:
            cleaned.append(
                {
                    "idx": len(cleaned),
                    "start": round(buf_start, 2),
                    "duration": round(max(1.5, min(14.0, span)), 2),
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
                "duration": round(max(1.5, min(14.0, buf_end - buf_start)), 2),
                "text": joined,
                "cefr": estimate_cefr(joined),
                "xray": _xray_sentence(joined),
            }
        )

    return cleaned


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
            INSERT INTO study_log(study_date, skill, minutes_spent, cards_reviewed, xp_earned)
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


class YoutubeCreatePayload(BaseModel):
    url: str
    category: str = "Daily Conversation"


class YoutubeScorePayload(BaseModel):
    mode: str = "dictation"
    score: int = Field(0, ge=0, le=100)
    last_sentence_idx: int = 0
    minutes_spent: int = 3


class GrammarCompletePayload(BaseModel):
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
# Dashboard, Roadmap & Study Log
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
            FROM study_log WHERE study_date = ?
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
            {
                "id": "q_srs",
                "title_vi": "Ôn tập 10 thẻ từ vựng SRS",
                "progress": min(10, cards_today),
                "target": 10,
                "done": cards_today >= 10,
                "xp": 30,
            },
            {
                "id": "q_time",
                "title_vi": "Tập trung học 15 phút (YouTube / Ngữ pháp)",
                "progress": min(15, mins_today),
                "target": 15,
                "done": mins_today >= 15,
                "xp": 40,
            },
            {
                "id": "q_exam",
                "title_vi": "Hoàn thành 1 bài luyện thi IELTS / TOEIC",
                "progress": min(1, int(today_exams)),
                "target": 1,
                "done": int(today_exams) >= 1,
                "xp": 50,
            },
        ]

        srs_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM user_cards GROUP BY status"
        ).fetchall()
        status_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
        due_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM user_cards WHERE next_review_date <= date('now', 'localtime')"
            ).fetchone()[0]
        )

        # 90-day heatmap
        start_90 = (date.today() - timedelta(days=89)).isoformat()
        heat_rows = conn.execute(
            """
            SELECT study_date, COALESCE(SUM(minutes_spent),0) AS mins,
                   COALESCE(SUM(cards_reviewed),0) AS cards,
                   COALESCE(SUM(xp_earned),0) AS xp
            FROM study_log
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
            heatmap.append(
                {
                    "date": d_str,
                    "minutes": int(info["mins"]),
                    "cards": int(info["cards"]),
                    "xp": xp_v,
                    "level": lvl,
                }
            )

        roadmap = [
            dict(r) for r in conn.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall()
        ]
        featured_youtube = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, video_id, title, channel_name, thumbnail_url, category, cefr,
                       duration_sec, sentence_count, last_sentence_idx, best_dictation_score, best_shadowing_score
                FROM youtube_lessons
                ORDER BY id ASC LIMIT 8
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

        weak_topics = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM weak_topics ORDER BY miss_count DESC, total_attempts DESC"
            ).fetchall()
        ]

        next_day = next((d for d in roadmap if not d["completed"]), roadmap[0] if roadmap else None)
        next_grammar = conn.execute(
            "SELECT id, slug, cefr, title_vi FROM grammar_modules WHERE completed = 0 ORDER BY order_num ASC LIMIT 1"
        ).fetchone()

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
            "heatmap": heatmap,
            "roadmap": roadmap,
            "roadmap_completed": sum(1 for d in roadmap if d["completed"]),
            "featured_youtube": featured_youtube,
            "exam_attempts": attempts,
            "weak_topics": weak_topics,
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
        conn.execute(
            "UPDATE roadmap_days SET completed = ?, completed_at = ? WHERE day_number = ?",
            (new_state, completed_at, day_number),
        )
        profile = _record_study_and_xp(
            conn,
            skill=row["focus_skill"],
            minutes_spent=15 if new_state else 0,
            xp_earned=25 if new_state else 0,
        )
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
# Vocabulary FTS5 Search (<50ms), Dictionary Lookup & Arena
# ---------------------------------------------------------------------------
def _serialize_vocab(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    try:
        d["synonyms"] = json.loads(d.pop("synonyms_json", "[]") or "[]")
    except Exception:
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
                       CASE WHEN uc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                FROM vocab_fts
                JOIN vocabulary v ON v.id = vocab_fts.rowid
                LEFT JOIN user_cards uc ON uc.vocab_id = v.id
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
            exec_params = [fts_q, *params, clean_raw, f"{clean_raw}%", limit, offset]
            rows = conn.execute(sql, exec_params).fetchall()
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT v.*,
                       CASE WHEN uc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                FROM vocabulary v
                LEFT JOIN user_cards uc ON uc.vocab_id = v.id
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
            SELECT v.*, CASE WHEN uc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
            FROM vocabulary v
            LEFT JOIN user_cards uc ON uc.vocab_id = v.id
            WHERE lower(v.word) = ?
            ORDER BY v.enriched DESC, CASE WHEN v.meaning_vi != '' THEN 0 ELSE 1 END, v.id ASC
            LIMIT 1
            """,
            (clean_word,),
        ).fetchone()

        need_fetch = row is None or (not row["ipa_uk"] and not row["audio_url"]) or row["enriched"] == 0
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
                            audio_url = ""
                            for p in entry.get("phonetics", []):
                                txt = p.get("text") or ""
                                aud = p.get("audio") or ""
                                if aud and not audio_url:
                                    audio_url = aud
                                if txt:
                                    if "-uk" in aud and not ipa_uk:
                                        ipa_uk = txt
                                    elif "-us" in aud and not ipa_us:
                                        ipa_us = txt
                                    elif not ipa_uk:
                                        ipa_uk = txt
                            if not ipa_us:
                                ipa_us = ipa_uk or entry.get("phonetic") or ""
                            if not ipa_uk:
                                ipa_uk = ipa_us

                            meanings = entry.get("meanings", [])
                            pos = meanings[0].get("partOfSpeech", "noun") if meanings else "noun"
                            defs = meanings[0].get("definitions", []) if meanings else []
                            def_en = defs[0].get("definition", "") if defs else ""
                            ex_en = defs[0].get("example", "") if defs else ""
                            syns = (meanings[0].get("synonyms", []) or (defs[0].get("synonyms", []) if defs else []))[:6]

                            if row is not None:
                                conn.execute(
                                    """
                                    UPDATE vocabulary
                                    SET ipa_uk = CASE WHEN ipa_uk = '' THEN ? ELSE ipa_uk END,
                                        ipa_us = CASE WHEN ipa_us = '' THEN ? ELSE ipa_us END,
                                        audio_url = CASE WHEN audio_url = '' THEN ? ELSE audio_url END,
                                        definition_en = CASE WHEN definition_en = '' OR definition_en LIKE 'CEFR %' THEN ? ELSE definition_en END,
                                        example_en = CASE WHEN example_en = '' THEN ? ELSE example_en END,
                                        synonyms_json = CASE WHEN synonyms_json = '[]' THEN ? ELSE synonyms_json END,
                                        enriched = 1
                                    WHERE id = ?
                                    """,
                                    (ipa_uk, ipa_us, audio_url, def_en, ex_en, json.dumps(syns, ensure_ascii=False), row["id"]),
                                )
                            else:
                                conn.execute(
                                    """
                                    INSERT OR IGNORE INTO vocabulary
                                    (word, pos, cefr, source, tags, ipa_uk, ipa_us, audio_url, definition_en, meaning_vi, example_en, synonyms_json, enriched)
                                    VALUES (?, ?, 'B2', 'dictionaryapi', '#b2', ?, ?, ?, ?, '', ?, ?, 1)
                                    """,
                                    (clean_word, pos, ipa_uk, ipa_us, audio_url, def_en, ex_en, json.dumps(syns, ensure_ascii=False)),
                                )
                            conn.commit()
                            row = conn.execute(
                                """
                                SELECT v.*, CASE WHEN uc.id IS NOT NULL THEN 1 ELSE 0 END AS in_srs
                                FROM vocabulary v
                                LEFT JOIN user_cards uc ON uc.vocab_id = v.id
                                WHERE lower(v.word) = ?
                                ORDER BY v.enriched DESC, v.id ASC LIMIT 1
                                """,
                                (clean_word,),
                            ).fetchone()
            except Exception:
                pass

        if row is None:
            return {
                "found": False,
                "id": None,
                "word": clean_word,
                "pos": "word",
                "cefr": "B2",
                "tags": "",
                "ipa_uk": "",
                "ipa_us": "",
                "audio_url": "",
                "definition_en": "Chưa có định nghĩa trong từ điển cục bộ.",
                "meaning_vi": "Chưa có nghĩa tiếng Việt",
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
        total = int(conn.execute("SELECT COUNT(*) FROM vocabulary").fetchone()[0])
        cefr_rows = conn.execute("SELECT cefr, COUNT(*) AS cnt FROM vocabulary GROUP BY cefr").fetchall()
        tag_counts = {}
        for t in ("#ielts", "#toeic", "#oxford", "#idioms", "#a1", "#a2", "#b1", "#b2", "#c1", "#c2"):
            tag_counts[t] = int(conn.execute("SELECT COUNT(*) FROM vocabulary WHERE tags LIKE ?", (f"%{t}%",)).fetchone()[0])

        srs_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM user_cards GROUP BY status").fetchall()
        srs_map = {r["status"]: int(r["cnt"]) for r in srs_rows}
        due_count = int(
            conn.execute("SELECT COUNT(*) FROM user_cards WHERE next_review_date <= date('now','localtime')").fetchone()[0]
        )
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
            f"SELECT id, word, pos, cefr, tags, ipa_uk, meaning_vi, definition_en, example_en FROM vocabulary WHERE {where_sql} ORDER BY RANDOM() LIMIT ?",
            [*params, count],
        ).fetchall()

        if len(targets) < 4:
            targets = conn.execute(
                "SELECT id, word, pos, cefr, tags, ipa_uk, meaning_vi, definition_en, example_en FROM vocabulary WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT ?",
                (count,),
            ).fetchall()

        distractor_pool = conn.execute(
            "SELECT id, meaning_vi FROM vocabulary WHERE meaning_vi != '' ORDER BY RANDOM() LIMIT 80"
        ).fetchall()
        pool_meanings = [r["meaning_vi"] for r in distractor_pool if r["meaning_vi"]]

        questions = []
        import random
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
                    "example_en": t["example_en"],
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
                   COUNT(uc.id) AS card_count,
                   SUM(CASE WHEN uc.next_review_date <= date('now','localtime') THEN 1 ELSE 0 END) AS due_count
            FROM user_decks d
            LEFT JOIN user_cards uc ON uc.deck_id = d.id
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
        conn.execute(
            "INSERT INTO user_decks(name, description) VALUES (?, ?)",
            (payload.name.strip(), payload.description.strip()),
        )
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
            vrow = conn.execute(
                "SELECT id FROM vocabulary WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1",
                (clean_w,),
            ).fetchone()
            if not vrow:
                conn.execute(
                    "INSERT OR IGNORE INTO vocabulary(word, pos, cefr, source, tags) VALUES (?, 'noun', 'B2', 'user_added', '#b2')",
                    (clean_w,),
                )
                vrow = conn.execute("SELECT id FROM vocabulary WHERE lower(word) = ? LIMIT 1", (clean_w,)).fetchone()
            vocab_id = int(vrow["id"])

        if not vocab_id:
            raise HTTPException(status_code=400, detail="Cần vocab_id hoặc word")

        conn.execute(
            """
            INSERT INTO user_cards(deck_id, vocab_id, ease_factor, interval, repetitions, next_review_date, status)
            VALUES (?, ?, 2.5, 0, 0, date('now', 'localtime'), 'learning')
            ON CONFLICT(vocab_id) DO UPDATE SET deck_id = excluded.deck_id
            """,
            (deck_id, vocab_id),
        )
        conn.commit()
        card = conn.execute(
            """
            SELECT uc.*, v.word, v.pos, v.cefr, v.ipa_uk, v.ipa_us, v.audio_url, v.definition_en, v.meaning_vi, v.example_en
            FROM user_cards uc
            JOIN vocabulary v ON v.id = uc.vocab_id
            WHERE uc.vocab_id = ?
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
            where.append("uc.deck_id = ?")
            params.append(deck_id)
        if not include_all:
            where.append("uc.next_review_date <= date('now', 'localtime')")

        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT uc.*, d.name AS deck_name,
                   v.word, v.pos, v.cefr, v.tags, v.ipa_uk, v.ipa_us, v.audio_url,
                   v.definition_en, v.meaning_vi, v.example_en, v.synonyms_json
            FROM user_cards uc
            JOIN vocabulary v ON v.id = uc.vocab_id
            JOIN user_decks d ON d.id = uc.deck_id
            WHERE {where_sql}
            ORDER BY uc.next_review_date ASC, uc.id ASC
            LIMIT ?
            """,
            [*params, limit],
        ).fetchall()

        cards = []
        for r in rows:
            item = dict(r)
            try:
                item["synonyms"] = json.loads(item.pop("synonyms_json", "[]") or "[]")
            except Exception:
                item["synonyms"] = []
            cards.append(item)

        due_total = int(
            conn.execute("SELECT COUNT(*) FROM user_cards WHERE next_review_date <= date('now','localtime')").fetchone()[0]
        )
        all_total = int(conn.execute("SELECT COUNT(*) FROM user_cards").fetchone()[0])
        return {"cards": cards, "due_count": due_total, "total_cards": all_total}
    finally:
        conn.close()


@app.post("/api/srs/review")
def review_srs_card(payload: SrsReviewPayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM user_cards WHERE id = ?", (payload.card_id,)).fetchone()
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
            UPDATE user_cards
            SET ease_factor = ?, interval = ?, repetitions = ?, next_review_date = ?, status = ?, last_reviewed_at = ?
            WHERE id = ?
            """,
            (ef, interval, reps, next_date, status, now_str, payload.card_id),
        )
        profile = _record_study_and_xp(conn, skill="vocab", minutes_spent=1, cards_reviewed=1, xp_earned=10)
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM user_cards WHERE id = ?", (payload.card_id,)).fetchone())
        return {"ok": True, "card": updated, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# YouTube Studio (Dictation & AI Shadowing)
# ---------------------------------------------------------------------------
@app.get("/api/youtube/lessons")
def list_youtube_lessons(
    category: str = Query("", max_length=60),
    cefr: str = Query("", max_length=10),
) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        where = ["1=1"]
        params: list[Any] = []
        if category and category.lower() != "all":
            where.append("category = ?")
            params.append(category)
        if cefr and cefr.upper() in ("A1", "A2", "B1", "B2", "C1", "C2"):
            where.append("cefr = ?")
            params.append(cefr.upper())
        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT id, video_id, title, channel_name, thumbnail_url, category, cefr,
                   duration_sec, sentence_count, last_sentence_idx,
                   best_dictation_score, best_shadowing_score, created_at
            FROM youtube_lessons
            WHERE {where_sql}
            ORDER BY id DESC
            """,
            params,
        ).fetchall()
        return {"lessons": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.get("/api/youtube/lessons/{lesson_id}")
def get_youtube_lesson(lesson_id: int) -> dict[str, Any]:
    conn = get_conn(readonly=True)
    try:
        row = conn.execute("SELECT * FROM youtube_lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="YouTube lesson not found")
        item = dict(row)
        item["sentences"] = json.loads(item.pop("sentences_json", "[]") or "[]")
        return {"lesson": item}
    finally:
        conn.close()


@app.post("/api/youtube/create")
async def create_youtube_lesson(payload: YoutubeCreatePayload) -> dict[str, Any]:
    vid = extract_youtube_id(payload.url)
    if not vid:
        raise HTTPException(status_code=400, detail="URL YouTube không hợp lệ.")

    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM youtube_lessons WHERE video_id = ?", (vid,)).fetchone()
        if existing:
            item = dict(existing)
            item["sentences"] = json.loads(item.pop("sentences_json", "[]") or "[]")
            return {"lesson": item, "created": False}

        sentences = fetch_youtube_transcript_segments(vid)
        title = f"YouTube Lesson ({vid})"
        channel = "YouTube Creator"
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json")
                if r.status_code == 200:
                    meta = r.json()
                    title = meta.get("title") or title
                    channel = meta.get("author_name") or channel
                    thumb = meta.get("thumbnail_url") or thumb
        except Exception:
            pass

        last_s = sentences[-1]
        total_dur = int(round(last_s["start"] + last_s["duration"]))
        sample_text = " ".join(s["text"] for s in sentences[:20])
        overall_cefr = estimate_cefr(sample_text)

        conn.execute(
            """
            INSERT INTO youtube_lessons
            (video_id, title, channel_name, thumbnail_url, category, cefr, duration_sec, sentences_json, sentence_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid,
                title,
                channel,
                thumb,
                payload.category or "Daily Conversation",
                overall_cefr,
                total_dur,
                json.dumps(sentences, ensure_ascii=False),
                len(sentences),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM youtube_lessons WHERE video_id = ?", (vid,)).fetchone()
        item = dict(row)
        item["sentences"] = sentences
        return {"lesson": item, "created": True}
    finally:
        conn.close()


@app.post("/api/youtube/lessons/{lesson_id}/score")
def save_youtube_score(lesson_id: int, payload: YoutubeScorePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM youtube_lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="YouTube lesson not found")
        if payload.mode == "shadowing":
            new_best = max(int(row["best_shadowing_score"]), payload.score)
            conn.execute(
                "UPDATE youtube_lessons SET best_shadowing_score = ?, last_sentence_idx = ? WHERE id = ?",
                (new_best, payload.last_sentence_idx, lesson_id),
            )
        else:
            new_best = max(int(row["best_dictation_score"]), payload.score)
            conn.execute(
                "UPDATE youtube_lessons SET best_dictation_score = ?, last_sentence_idx = ? WHERE id = ?",
                (new_best, payload.last_sentence_idx, lesson_id),
            )

        xp = max(10, payload.score // 4)
        profile = _record_study_and_xp(
            conn,
            skill=f"youtube_{payload.mode}",
            minutes_spent=max(1, payload.minutes_spent),
            xp_earned=xp,
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM youtube_lessons WHERE id = ?", (lesson_id,)).fetchone())
        updated.pop("sentences_json", None)
        return {"ok": True, "lesson": updated, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Grammar A1-C2
# ---------------------------------------------------------------------------
@app.get("/api/grammar")
def list_grammar(
    cefr: str = Query("", max_length=10),
    q: str = Query("", max_length=80),
) -> dict[str, Any]:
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
        rows = conn.execute(
            f"SELECT * FROM grammar_modules WHERE {where_sql} ORDER BY order_num ASC",
            params,
        ).fetchall()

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
def complete_grammar(module_id: int, payload: GrammarCompletePayload) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM grammar_modules WHERE id = ?", (module_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Grammar module not found")
        best = max(int(row["best_score"]), payload.score)
        conn.execute(
            "UPDATE grammar_modules SET completed = 1, best_score = ? WHERE id = ?",
            (best, module_id),
        )
        profile = _record_study_and_xp(
            conn,
            skill="grammar",
            minutes_spent=max(1, payload.minutes_spent),
            xp_earned=max(15, payload.score // 3),
        )
        conn.commit()
        return {"ok": True, "id": module_id, "best_score": best, "profile": profile}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# IELTS & TOEIC CBT Exams + Weak-Topic Drills
# ---------------------------------------------------------------------------
@app.get("/api/exams")
def list_exams(
    exam_type: str = Query("", max_length=20),
    skill: str = Query("", max_length=30),
) -> dict[str, Any]:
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
    if exam_type.upper() == "TOEIC":
        return float(round(5 + ratio * 490))
    # IELTS 4.0 .. 9.0 rounded to 0.5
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

        if questions and skill.lower() in ("reading", "listening"):
            for idx, q in enumerate(questions):
                qid = str(q.get("id", f"q{idx + 1}"))
                user_ans = str(payload.answers.get(qid, "")).strip()
                expected = str(q.get("answer", "")).strip()
                is_correct = user_ans.lower() == expected.lower() and expected != ""
                if not is_correct and "answer_index" in q and user_ans.isdigit():
                    is_correct = int(user_ans) == int(q["answer_index"])
                if is_correct:
                    correct_count += 1

                tag = q.get("topic_tag") or ("Reading Inference" if skill.lower() == "reading" else "Listening Distractors")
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
                    (
                        tag,
                        label_vi,
                        0 if is_correct else 1,
                        now_str,
                        0 if is_correct else 1,
                        0 if is_correct else 1,
                        now_str,
                    ),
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
            # Writing or Speaking evaluated by AI Examiner
            max_score = 9.0 if exam_type.upper() == "IELTS" else 200.0
            converted = float(payload.ai_score if payload.ai_score is not None else 6.5)
            raw_score = converted

        details = {
            "item_results": item_results,
            "notes": payload.notes,
        }
        conn.execute(
            """
            INSERT INTO exam_attempts(exam_id, exam_type, skill, score_raw, score_converted, max_score, duration_sec, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                exam_id,
                exam_type,
                skill,
                raw_score,
                converted,
                max_score,
                max(10, payload.duration_sec),
                json.dumps(details, ensure_ascii=False),
            ),
        )
        mins = max(2, round(payload.duration_sec / 60))
        profile = _record_study_and_xp(
            conn,
            skill=f"{exam_type.lower()}_{skill.lower()}",
            minutes_spent=mins,
            xp_earned=50,
        )
        conn.commit()
        weak = [
            dict(r) for r in conn.execute("SELECT * FROM weak_topics ORDER BY miss_count DESC").fetchall()
        ]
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
# Open-Source AI Evaluation & Settings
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
                """
                INSERT INTO app_settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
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
            "vocabulary",
            "vocab_fts",
            "user_decks",
            "user_cards",
            "grammar_modules",
            "youtube_lessons",
            "exam_sets",
            "exam_attempts",
            "weak_topics",
            "user_profile",
            "study_log",
            "roadmap_days",
            "app_settings",
        ]
        counts = {}
        for t in tables:
            counts[t] = int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        size_mb = round(DB_PATH.stat().st_size / (1024 * 1024), 2) if DB_PATH.exists() else 0.0
        return {"counts": counts, "journal_mode": journal_mode, "size_mb": size_mb}
    finally:
        conn.close()


# Serve static files from web_portal/ if present
if WEB_DIR.exists():
    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(str(WEB_DIR / "index.html"))

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web_portal")


if __name__ == "__main__":
    import os
    port = int(os.environ.get("OMNI_PORT", "8088"))
    uvicorn.run(app, host="0.0.0.0", port=port)
