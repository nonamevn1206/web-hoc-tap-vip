"""
OmniEnglish AI V3 — Multi-Threaded Zero-Mock Data Harvester & Curriculum Seeder.
Populates E:/OmniEnglish_AI/data/omni_english.db from:
  1. E:/OmniEnglish_AI/database.db (261,470+ real vocab + 23 verified transcripts + 54 grammar + 20 exam_sets)
  2. backend/phonics.py (44 IPA phonemes + syllabifier & phonics breakdown for 261k+ words)
  3. backend/seed_tracks.py (120 skill_tracks: 40 Writing + 50 Speaking + 30 Reading/Listening)
  4. backend/seed_grammar_exams.py (60+ grammar_modules + 32+ exam_sets totaling >= 525 real questions)
  5. Multi-threaded yt_dlp across 26+ real YouTube channels (1,500-2,500+ indexed videos + 40+ pre-warmed transcripts)
"""
from __future__ import annotations

import html
import json
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "audio_cache").mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "omni_english.db"
SCHEMA_PATH = BACKEND_DIR / "schema.sql"
LEGACY_DB_PATH = PROJECT_ROOT / "database.db"

sys.path.insert(0, str(PROJECT_ROOT))
from backend import phonics  # noqa: E402
from backend.seed_grammar_exams import collect_exam_sets, collect_grammar_modules  # noqa: E402
from backend.seed_tracks import build_120_skill_tracks  # noqa: E402

# 27 Real YouTube Channels covering all 12 domain tags
YOUTUBE_CHANNELS: list[tuple[str, str, str, str]] = [
    ("@bbclearningenglish", "BBC Learning English", "#bbc #daily #ielts #ipa", "B1"),
    ("@TEDEd", "TED-Ed", "#ted #science #ielts", "B2"),
    ("@VOALearningEnglish", "VOA Learning English", "#voa #daily", "A2"),
    ("@EnglishSpeeches", "English Speeches", "#ielts #ted #daily", "B2"),
    ("@RottenTomatoesTRAILERS", "Rotten Tomatoes Trailers", "#movie", "B1"),
    ("@kurzgesagt", "Kurzgesagt – In a Nutshell", "#science #ted #ielts", "C1"),
    ("@DailyEnglishConversation", "Daily English Conversation", "#daily", "A2"),
    ("@CambridgeEnglish", "Cambridge English", "#ielts #aptis", "B2"),
    ("@rachelsenglish", "Rachel's English", "#ipa #daily", "B1"),
    ("@mmmEnglish_Emma", "mmmEnglish", "#daily #ielts", "B1"),
    ("@LearnEnglishWithTVSeries", "Learn English With TV Series", "#movie #daily", "B1"),
    ("@EnglishwithLucy", "English with Lucy", "#ipa #daily #bbc", "B1"),
    ("@SpeakEnglishWithVanessa", "Speak English With Vanessa", "#daily", "B1"),
    ("@TED", "TED", "#ted #ielts #science", "C1"),
    ("@CrashCourse", "CrashCourse", "#science #ielts", "B2"),
    ("@veritasium", "Veritasium", "#science #tech", "B2"),
    ("@mkbhd", "Marques Brownlee (MKBHD)", "#tech", "B2"),
    ("@SmarterEveryDay", "SmarterEveryDay", "#science #tech", "B2"),
    ("@Numberphile", "Numberphile", "#science", "C1"),
    ("@Computerphile", "Computerphile", "#tech #science", "B2"),
    ("@FreeCodeCamp", "freeCodeCamp.org", "#tech", "B2"),
    ("@LearnEnglishWithBobTheCanadian", "Bob the Canadian", "#daily #toeic", "A2"),
    ("@IELTSLiz", "IELTS Liz", "#ielts #aptis", "B2"),
    ("@tofluency", "To Fluency", "#daily #ipa", "B1"),
    ("@EnglishClass101", "Learn English with EnglishClass101", "#daily #toeic #aptis", "A2"),
    ("@BritishCouncilLearnEnglish", "British Council LearnEnglish", "#aptis #bbc #daily", "B1"),
    ("@SingKingKaraoke", "Sing King", "#songs #daily", "A2"),
]

# High-value IELTS/Aptis Spelling-Trap words to ensure rich #spelling arena bank
SPELLING_TRAP_WORDS: list[tuple[str, str, str, str, str]] = [
    ("accommodation", "noun", "B2", "chỗ ở, phòng lưu trú (2 chữ c, 2 chữ m)", "Hotels offer comfortable accommodation for conference guests."),
    ("questionnaire", "noun", "B2", "bảng câu hỏi khảo sát (2 chữ n)", "Please complete the feedback questionnaire before leaving."),
    ("necessary", "adjective", "B1", "cần thiết (1 chữ c, 2 chữ s)", "Protective goggles are necessary inside the chemistry lab."),
    ("environment", "noun", "B1", "môi trường (có chữ n trước m)", "Clean energy protects the marine environment."),
    ("February", "noun", "A2", "tháng Hai (có chữ r sau b)", "The annual trade summit begins in February."),
    ("Wednesday", "noun", "A1", "thứ Tư (âm d câm giữa từ)", "Library hours are extended every Wednesday evening."),
    ("government", "noun", "B1", "chính phủ (có chữ n trước m)", "The government announced new grants for solar schools."),
    ("pronunciation", "noun", "B1", "cách phát âm (KHÔNG có chữ o ở giữa)", "Clear pronunciation improves listener comprehension."),
    ("separate", "adjective", "B1", "tách biệt (2 chữ a ở giữa)", "Store raw and cooked ingredients in separate containers."),
    ("definitely", "adverb", "B1", "chắc chắn (dùng chữ i chứ không phải a)", "I will definitely attend tomorrow's seminar."),
    ("maintenance", "noun", "B2", "bảo trì, bảo dưỡng (main + tenance)", "Routine maintenance prevents unexpected server downtime."),
    ("guarantee", "noun", "B2", "sự bảo hành / đảm bảo (gua + rantee)", "All electric motors carry a five-year guarantee."),
    ("recommend", "verb", "B1", "gợi ý, khuyên dùng (1 c, 2 m)", "I strongly recommend checking train schedules ahead."),
    ("embarrass", "verb", "B2", "làm lúng túng (2 r, 2 s)", "Technical glitches rarely embarrass seasoned speakers."),
    ("committee", "noun", "B2", "ủy ban (2 m, 2 t, 2 e)", "The safety committee meets on the first Tuesday monthly."),
    ("colleague", "noun", "B1", "đồng nghiệp (2 l, đuôi gue)", "My colleague prepared the quarterly sales forecast."),
    ("parliament", "noun", "C1", "quốc hội / nghị viện (có chữ ia)", "Parliament debated the clean transport bill yesterday."),
    ("restaurant", "noun", "A2", "nhà hàng (au ở giữa)", "The riverside restaurant serves fresh seafood."),
    ("entrepreneur", "noun", "C1", "doanh nhân khởi nghiệp", "The young entrepreneur launched an agritech startup."),
    ("bureaucracy", "noun", "C1", "bộ máy hành chính quan liêu", "Digital forms reduced paperwork and bureaucracy."),
    ("occurrence", "noun", "C1", "sự việc xảy ra (2 c, 2 r)", "Solar eclipses are a rare celestial occurrence."),
    ("millennium", "noun", "C1", "thiên niên kỷ (2 l, 2 n)", "Artifacts from the first millennium were excavated."),
    ("rhythm", "noun", "B2", "nhịp điệu (không có nguyên âm chuẩn)", "She practiced speaking with natural English rhythm."),
    ("conscientious", "adjective", "C1", "tận tâm, chu đáo", "Conscientious engineers double-check every bolt."),
    ("Mediterranean", "noun", "B2", "Địa Trung Hải (1 t, 2 r)", "Olive groves thrive along the Mediterranean coast."),
    ("schedule", "noun", "B1", "lịch trình (sch)", "Our updated flight schedule avoids the night layover."),
    ("psychology", "noun", "B2", "tâm lý học (âm p đầu câm)", "Cognitive psychology explains how spaced repetition works."),
    ("receipt", "noun", "B1", "hóa đơn biên nhận (âm p câm)", "Keep your hotel receipt for expense reimbursement."),
    ("scissors", "noun", "A2", "cái kéo (sc + 2 s)", "Use sharp scissors to trim the cardboard packaging."),
    ("architecture", "noun", "B2", "kiến trúc (ch đọc /k/)", "Modern museum architecture blends timber and glass."),
]


def _estimate_cefr(text: str) -> str:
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


def init_schema(conn: sqlite3.Connection) -> None:
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.commit()


def import_vocabulary(conn: sqlite3.Connection) -> int:
    t0 = time.perf_counter()
    existing_cnt = int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0])
    if existing_cnt >= 260000:
        print(f"[vocab] Already populated ({existing_cnt} rows). Ensuring #spelling tags...")
        _ensure_spelling_tags(conn)
        return existing_cnt

    if not LEGACY_DB_PATH.exists():
        raise FileNotFoundError(f"Source vocabulary DB missing: {LEGACY_DB_PATH}")

    src = sqlite3.connect(str(LEGACY_DB_PATH))
    src.row_factory = sqlite3.Row

    # Temporarily drop FTS triggers for fast bulk load, then rebuild FTS5 + restore triggers
    conn.execute("DROP TRIGGER IF EXISTS vocab_ai;")
    conn.execute("DROP TRIGGER IF EXISTS vocab_ad;")
    conn.execute("DROP TRIGGER IF EXISTS vocab_au;")
    conn.execute("DELETE FROM vocab;")
    conn.commit()

    batch: list[tuple[Any, ...]] = []
    inserted = 0
    cursor = src.execute(
        """
        SELECT word, pos, cefr, tags, ipa_uk, ipa_us, audio_url, definition_en, meaning_vi, example_en, enriched
        FROM vocabulary
        ORDER BY id ASC
        """
    )
    for row in cursor:
        w = (row["word"] or "").strip()
        if not w:
            continue
        syl, phon = phonics.quick_syllables_and_phonics(w)
        aud = row["audio_url"] or ""
        tags = row["tags"] or ""
        batch.append(
            (
                w,
                row["ipa_uk"] or "",
                row["ipa_us"] or row["ipa_uk"] or "",
                syl,
                phon,
                row["pos"] or "noun",
                row["cefr"] or "B2",
                row["meaning_vi"] or "",
                row["definition_en"] or "",
                row["example_en"] or "",
                aud if "-uk" in aud.lower() else "",
                aud if ("-us" in aud.lower() or (aud and "-uk" not in aud.lower())) else "",
                tags,
                int(row["enriched"] or 0),
            )
        )
        if len(batch) >= 10000:
            conn.executemany(
                """
                INSERT OR IGNORE INTO vocab
                (word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, audio_uk_url, audio_us_url, tags, enriched)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                batch,
            )
            inserted += len(batch)
            batch.clear()

    if batch:
        conn.executemany(
            """
            INSERT OR IGNORE INTO vocab
            (word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, audio_uk_url, audio_us_url, tags, enriched)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            batch,
        )
        inserted += len(batch)
        batch.clear()

    src.close()
    _ensure_spelling_tags(conn)

    # Rebuild FTS5 index first, then restore all 3 FTS sync triggers
    conn.execute("INSERT INTO vocab_fts(vocab_fts) VALUES('rebuild');")
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS vocab_ai AFTER INSERT ON vocab BEGIN
            INSERT INTO vocab_fts(rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
            VALUES (new.id, new.word, new.ipa_uk, new.ipa_us, new.syllables, new.phonics_breakdown, new.pos, new.cefr, new.meaning_vi, new.meaning_en, new.example, new.tags);
        END;
        """
    )
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS vocab_ad AFTER DELETE ON vocab BEGIN
            INSERT INTO vocab_fts(vocab_fts, rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
            VALUES ('delete', old.id, old.word, old.ipa_uk, old.ipa_us, old.syllables, old.phonics_breakdown, old.pos, old.cefr, old.meaning_vi, old.meaning_en, old.example, old.tags);
        END;
        """
    )
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS vocab_au AFTER UPDATE ON vocab BEGIN
            INSERT INTO vocab_fts(vocab_fts, rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
            VALUES ('delete', old.id, old.word, old.ipa_uk, old.ipa_us, old.syllables, old.phonics_breakdown, old.pos, old.cefr, old.meaning_vi, old.meaning_en, old.example, old.tags);
            INSERT INTO vocab_fts(rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
            VALUES (new.id, new.word, new.ipa_uk, new.ipa_us, new.syllables, new.phonics_breakdown, new.pos, new.cefr, new.meaning_vi, new.meaning_en, new.example, new.tags);
        END;
        """
    )
    conn.commit()
    total = int(conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0])
    print(f"[vocab] Imported {total:,} words + rebuilt FTS5 in {time.perf_counter() - t0:.2f}s")
    return total


def _ensure_spelling_tags(conn: sqlite3.Connection) -> None:
    for word, pos, cefr, meaning_vi, ex in SPELLING_TRAP_WORDS:
        syl, phon = phonics.quick_syllables_and_phonics(word)
        row = conn.execute("SELECT id, tags, meaning_vi FROM vocab WHERE lower(word) = ? LIMIT 1", (word.lower(),)).fetchone()
        if row:
            tags = row["tags"] or ""
            new_tags = tags if "#spelling" in tags else f"{tags} #spelling #ielts".strip()
            new_vi = row["meaning_vi"] or meaning_vi
            conn.execute(
                "UPDATE vocab SET tags = ?, meaning_vi = ?, syllables = ?, phonics_breakdown = ? WHERE id = ?",
                (new_tags, new_vi, syl, phon, row["id"]),
            )
        else:
            conn.execute(
                """
                INSERT OR IGNORE INTO vocab
                (word, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags, enriched)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, '#spelling #ielts', 1)
                """,
                (word, syl, phon, pos, cefr, meaning_vi, f"Key spelling trap word: {word}", ex),
            )
    conn.commit()


def seed_ipa_phonemes(conn: sqlite3.Connection) -> int:
    phonemes = phonics.get_44_ipa_phonemes()
    for p in phonemes:
        conn.execute(
            """
            INSERT INTO ipa_phonemes(symbol, type, name_vi, mouth_diagram_svg, tongue_lip_guide_vi, spelling_patterns_json, minimal_pairs_json, example_words_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                type = excluded.type,
                name_vi = excluded.name_vi,
                mouth_diagram_svg = excluded.mouth_diagram_svg,
                tongue_lip_guide_vi = excluded.tongue_lip_guide_vi,
                spelling_patterns_json = excluded.spelling_patterns_json,
                minimal_pairs_json = excluded.minimal_pairs_json,
                example_words_json = excluded.example_words_json
            """,
            (
                p["symbol"],
                p["type"],
                p["name_vi"],
                p["mouth_diagram_svg"],
                p["tongue_lip_guide_vi"],
                json.dumps(p["spelling_patterns"], ensure_ascii=False),
                json.dumps(p["minimal_pairs"], ensure_ascii=False),
                json.dumps(p["example_words"], ensure_ascii=False),
            ),
        )
    conn.commit()
    cnt = int(conn.execute("SELECT COUNT(*) FROM ipa_phonemes").fetchone()[0])
    print(f"[ipa_phonemes] Seeded {cnt} IPA sounds")
    return cnt


def seed_decks_and_srs(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO user_decks(name, description) VALUES (?, ?)",
        ("Bộ thẻ của tôi", "Bộ thẻ SRS thông minh mặc định (IELTS / TOEIC / Aptis / Spelling)"),
    )
    deck_id = int(conn.execute("SELECT id FROM user_decks ORDER BY id ASC LIMIT 1").fetchone()[0])
    starter_words = [
        "accommodation", "procurement", "mitigate", "ubiquitous", "discrepancy",
        "reimburse", "itinerary", "fluctuate", "infrastructure", "sustainable",
        "exacerbate", "alleviate", "mandatory", "resilient", "pragmatic",
        "questionnaire", "pronunciation", "maintenance", "guarantee", "consensus",
        "indispensable", "expedite", "lucrative", "subsidiary", "environment",
    ]
    for w in starter_words:
        vrow = conn.execute("SELECT id FROM vocab WHERE lower(word) = ? ORDER BY enriched DESC, id ASC LIMIT 1", (w,)).fetchone()
        if vrow:
            conn.execute(
                """
                INSERT OR IGNORE INTO srs_cards(deck_id, vocab_id, ease_factor, interval, repetitions, next_review_date, status)
                VALUES (?, ?, 2.5, 0, 0, date('now', 'localtime'), 'learning')
                """,
                (deck_id, int(vrow["id"])),
            )
    conn.commit()


def seed_grammar(conn: sqlite3.Connection) -> int:
    modules = collect_grammar_modules(LEGACY_DB_PATH)
    for m in modules:
        conn.execute(
            """
            INSERT INTO grammar_modules(slug, cefr, order_num, title_vi, title_en, summary_vi, formula, explanation_vi, traps_vi, examples_json, exercises_json, completed, best_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                cefr = excluded.cefr,
                order_num = excluded.order_num,
                title_vi = excluded.title_vi,
                title_en = excluded.title_en,
                summary_vi = excluded.summary_vi,
                formula = excluded.formula,
                explanation_vi = excluded.explanation_vi,
                traps_vi = excluded.traps_vi,
                examples_json = excluded.examples_json,
                exercises_json = excluded.exercises_json
            """,
            (
                m["slug"], m["cefr"], int(m["order_num"]), m["title_vi"], m["title_en"],
                m["summary_vi"], m["formula"], m["explanation_vi"], m["traps_vi"],
                m["examples_json"], m["exercises_json"], int(m.get("completed", 0)), int(m.get("best_score", 0)),
            ),
        )
    conn.commit()
    cnt = int(conn.execute("SELECT COUNT(*) FROM grammar_modules").fetchone()[0])
    print(f"[grammar_modules] Seeded {cnt} A1-C2 modules")
    return cnt


def seed_skill_tracks(conn: sqlite3.Connection) -> int:
    tracks = build_120_skill_tracks()
    for t in tracks:
        conn.execute(
            """
            INSERT INTO skill_tracks(skill, unit_number, phase_vi, title_vi, subtitle_vi, duration_mins, guide_vi, cloze_template_json, frameworks_json, fillers_json, exercise_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(skill, unit_number) DO UPDATE SET
                phase_vi = excluded.phase_vi,
                title_vi = excluded.title_vi,
                subtitle_vi = excluded.subtitle_vi,
                duration_mins = excluded.duration_mins,
                guide_vi = excluded.guide_vi,
                cloze_template_json = excluded.cloze_template_json,
                frameworks_json = excluded.frameworks_json,
                fillers_json = excluded.fillers_json,
                exercise_json = excluded.exercise_json
            """,
            (
                t["skill"], int(t["unit_number"]), t["phase_vi"], t["title_vi"], t["subtitle_vi"],
                int(t["duration_mins"]), t["guide_vi"], t["cloze_template_json"],
                t["frameworks_json"], t["fillers_json"], t["exercise_json"],
            ),
        )
    conn.commit()
    cnt = int(conn.execute("SELECT COUNT(*) FROM skill_tracks").fetchone()[0])
    print(f"[skill_tracks] Seeded {cnt} units (40 Writing + 50 Speaking + 30 Reading/Listening)")
    return cnt


def seed_exams_and_profile(conn: sqlite3.Connection) -> tuple[int, int]:
    exam_sets = collect_exam_sets(LEGACY_DB_PATH)
    total_qs = 0
    for ex in exam_sets:
        qs = json.loads(ex["questions_json"] or "[]")
        total_qs += len(qs)
        conn.execute(
            """
            INSERT INTO exam_sets(slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                exam_type = excluded.exam_type,
                skill = excluded.skill,
                title = excluded.title,
                subtitle_vi = excluded.subtitle_vi,
                duration_mins = excluded.duration_mins,
                difficulty_label = excluded.difficulty_label,
                content_json = excluded.content_json,
                questions_json = excluded.questions_json
            """,
            (
                ex["slug"], ex["exam_type"], ex["skill"], ex["title"], ex["subtitle_vi"],
                int(ex["duration_mins"]), ex["difficulty_label"], ex["content_json"], ex["questions_json"],
            ),
        )

    weak_topics = [
        ("Tenses", "Thì động từ & Hòa hợp thì"),
        ("Prepositions", "Giới từ & Cụm giới từ"),
        ("Reading Inference", "Suy luận ngữ cảnh Đọc hiểu"),
        ("T/F/NG Logic", "Bẫy True / False / Not Given"),
        ("Paraphrase", "Nhận diện Paraphrase đồng nghĩa"),
        ("Listening Distractors", "Bẫy tự sửa & Nhiễu thông tin Nghe"),
        ("Business Vocab", "Từ vựng Thương mại & Công sở TOEIC"),
        ("Cohesion", "Liên kết mạch văn & Từ nối"),
        ("Participles", "Mệnh đề phân từ & Rút gọn"),
    ]
    for tag, label_vi in weak_topics:
        conn.execute(
            "INSERT OR IGNORE INTO weak_topics(tag, label_vi, miss_count, total_attempts) VALUES (?, ?, 0, 0)",
            (tag, label_vi),
        )

    if LEGACY_DB_PATH.exists():
        src = sqlite3.connect(str(LEGACY_DB_PATH))
        src.row_factory = sqlite3.Row
        try:
            for r in src.execute("SELECT * FROM roadmap_days ORDER BY day_number ASC").fetchall():
                conn.execute(
                    """
                    INSERT OR IGNORE INTO roadmap_days(day_number, phase_vi, title_vi, focus_skill, description_vi, completed)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    (r["day_number"], r["phase_vi"], r["title_vi"], r["focus_skill"], r["description_vi"]),
                )
        finally:
            src.close()

    today = date.today().isoformat()
    conn.execute(
        "INSERT OR IGNORE INTO user_profile(id, streak_days, xp, level, last_study_date, total_minutes) VALUES (1, 1, 0, 1, ?, 0)",
        (today,),
    )
    conn.commit()
    cnt = int(conn.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0])
    print(f"[exam_sets] Seeded {cnt} exam sets totaling {total_qs} real questions")
    return cnt, total_qs


def _scrape_channel(handle: str, channel_label: str, tags: str, default_cefr: str) -> list[dict[str, Any]]:
    url = f"https://www.youtube.com/{handle}/videos"
    ydl_opts: dict[str, Any] = {
        "extract_flat": "in_playlist",
        "playlistend": 120,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "socket_timeout": 12,
    }
    rows: list[dict[str, Any]] = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                return []
            ch_title = info.get("channel") or info.get("uploader") or channel_label
            entries = info.get("entries") or []
            for e in entries:
                if not isinstance(e, dict):
                    continue
                vid = e.get("id")
                if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(vid)):
                    continue
                title = (e.get("title") or "").strip()
                if not title or title in ("[Private video]", "[Deleted video]"):
                    continue
                dur = int(e.get("duration") or 0)
                thumbs = e.get("thumbnails") or []
                thumb = thumbs[-1].get("url") if thumbs and isinstance(thumbs[-1], dict) else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                rows.append(
                    {
                        "video_id": str(vid),
                        "title": title,
                        "channel_name": str(ch_title),
                        "thumbnail_url": str(thumb),
                        "tags": tags,
                        "cefr": default_cefr,
                        "duration_sec": dur,
                    }
                )
    except Exception as exc:
        print(f"  [yt-dlp] warn {handle}: {exc}")
    return rows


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
                    "start_sec": round(buf_start, 2),
                    "duration_sec": round(max(1.5, min(14.0, span)), 2),
                    "text": joined,
                    "cefr": _estimate_cefr(joined),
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
                "start_sec": round(buf_start, 2),
                "duration_sec": round(max(1.5, min(14.0, buf_end - buf_start)), 2),
                "text": joined,
                "cefr": _estimate_cefr(joined),
            }
        )
    return cleaned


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
    import httpx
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
                cleaned = _clean_transcript_items(items)
                if len(cleaned) >= 5:
                    return cleaned
        except Exception:
            continue
    return []


def _fetch_live_transcript(vid: str) -> tuple[str, list[dict[str, Any]]]:
    inv_segs = _fetch_via_invidious(vid)
    if len(inv_segs) >= 5:
        return vid, inv_segs
    api = YouTubeTranscriptApi()
    try:
        raw = list(api.fetch(vid, languages=["en", "en-US", "en-GB", "en-AU"]))
        segs = _clean_transcript_items(raw)
        if len(segs) >= 5:
            return vid, segs
    except Exception:
        pass
    return vid, []


def seed_youtube_videos_and_transcripts(conn: sqlite3.Connection) -> tuple[int, int]:
    t0 = time.perf_counter()

    # 1. Import 23 verified real transcript lessons from legacy database.db first
    legacy_cat_tags = {
        "Daily Conversation": "#daily #bbc",
        "IELTS/TOEFL Academic Lectures": "#ielts #ted #science",
        "Movie Clips / Storytelling": "#movie #daily",
        "Tech & Telecom": "#tech #science",
    }
    if LEGACY_DB_PATH.exists():
        src = sqlite3.connect(str(LEGACY_DB_PATH))
        src.row_factory = sqlite3.Row
        try:
            for r in src.execute("SELECT * FROM youtube_lessons ORDER BY id ASC").fetchall():
                vid = r["video_id"]
                segs = json.loads(r["sentences_json"] or "[]")
                tags = legacy_cat_tags.get(r["category"], "#daily #ielts")
                conn.execute(
                    """
                    INSERT INTO videos(video_id, title, channel_name, thumbnail_url, tags, cefr, duration_sec, has_transcript, sentence_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(video_id) DO UPDATE SET
                        has_transcript = 1,
                        sentence_count = excluded.sentence_count
                    """,
                    (
                        vid, r["title"], r["channel_name"], r["thumbnail_url"], tags,
                        r["cefr"] or "B1", int(r["duration_sec"] or 0), 1 if segs else 0, len(segs),
                    ),
                )
                v_ref_id = int(conn.execute("SELECT id FROM videos WHERE video_id = ?", (vid,)).fetchone()[0])
                for s in segs:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO video_segments(video_ref_id, idx, start_sec, duration_sec, text, cefr)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            v_ref_id, int(s.get("idx", 0)), float(s.get("start", 0.0)),
                            float(s.get("duration", 2.5)), str(s.get("text", "")), str(s.get("cefr", "B1")),
                        ),
                    )
            conn.commit()
        finally:
            src.close()

    # 2. Multi-threaded yt_dlp channel discovery across 27 channels -> 1,500-2,500+ real videos
    existing_vids = int(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0])
    songs_cnt = int(conn.execute("SELECT COUNT(*) FROM videos WHERE tags LIKE '%#songs%'").fetchone()[0])
    if existing_vids < 1500 or songs_cnt < 10:
        print(f"[youtube] Scraping {len(YOUTUBE_CHANNELS)} real YouTube channels via multi-threaded yt-dlp...")
        all_rows: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(_scrape_channel, h, ch, tags, cefr) for h, ch, tags, cefr in YOUTUBE_CHANNELS]
            for fut in as_completed(futs):
                res = fut.result()
                all_rows.extend(res)

        seen: set[str] = set()
        batch: list[tuple[Any, ...]] = []
        for row in all_rows:
            vid = row["video_id"]
            if vid in seen:
                continue
            seen.add(vid)
            batch.append(
                (
                    vid, row["title"], row["channel_name"], row["thumbnail_url"],
                    row["tags"], row["cefr"], row["duration_sec"],
                )
            )
        conn.executemany(
            """
            INSERT OR IGNORE INTO videos(video_id, title, channel_name, thumbnail_url, tags, cefr, duration_sec)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            batch,
        )
        conn.commit()
        print(f"[youtube] Indexed {len(batch)} unique channel videos in {time.perf_counter() - t0:.2f}s")

    # 3. Ensure at least 40 videos have pre-warmed real transcripts in video_segments
    tr_cnt = int(conn.execute("SELECT COUNT(*) FROM videos WHERE has_transcript = 1").fetchone()[0])
    if tr_cnt < 40:
        need = 40 - tr_cnt
        candidates = conn.execute(
            """
            SELECT id, video_id FROM videos
            WHERE has_transcript = 0 AND duration_sec BETWEEN 45 AND 900
            AND (tags LIKE '%#ted%' OR tags LIKE '%#science%' OR tags LIKE '%#daily%' OR tags LIKE '%#ipa%' OR tags LIKE '%#ielts%')
            ORDER BY RANDOM() LIMIT 45
            """
        ).fetchall()
        if len(candidates) < need:
            candidates = conn.execute(
                "SELECT id, video_id FROM videos WHERE has_transcript = 0 ORDER BY RANDOM() LIMIT 45"
            ).fetchall()

        vid_to_ref = {r["video_id"]: int(r["id"]) for r in candidates}
        print(f"[youtube] Pre-warming {need}+ additional live transcripts from {len(vid_to_ref)} candidates...")
        warmed = 0
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(_fetch_live_transcript, vid) for vid in vid_to_ref]
            for fut in as_completed(futs):
                vid, segs = fut.result()
                if not segs:
                    continue
                ref_id = vid_to_ref[vid]
                for s in segs:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO video_segments(video_ref_id, idx, start_sec, duration_sec, text, cefr)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (ref_id, s["idx"], s["start_sec"], s["duration_sec"], s["text"], s["cefr"]),
                    )
                last_end = int(round(segs[-1]["start_sec"] + segs[-1]["duration_sec"]))
                conn.execute(
                    """
                    UPDATE videos
                    SET has_transcript = 1, sentence_count = ?,
                        duration_sec = CASE WHEN duration_sec = 0 THEN ? ELSE duration_sec END
                    WHERE id = ?
                    """,
                    (len(segs), last_end, ref_id),
                )
                warmed += 1
                if tr_cnt + warmed >= 42:
                    break
        conn.commit()

    total_videos = int(conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0])
    total_tr = int(conn.execute("SELECT COUNT(*) FROM videos WHERE has_transcript = 1").fetchone()[0])
    total_segs = int(conn.execute("SELECT COUNT(*) FROM video_segments").fetchone()[0])
    print(f"[youtube] Total videos={total_videos:,}, pre-warmed transcripts={total_tr}, segments={total_segs:,}")
    return total_videos, total_tr


def main() -> None:
    print(f"=== OmniEnglish AI V3 Harvester -> {DB_PATH} ===")
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        init_schema(conn)
        vocab_cnt = import_vocabulary(conn)
        ipa_cnt = seed_ipa_phonemes(conn)
        seed_decks_and_srs(conn)
        gram_cnt = seed_grammar(conn)
        track_cnt = seed_skill_tracks(conn)
        exam_cnt, q_cnt = seed_exams_and_profile(conn)
        vid_cnt, tr_cnt = seed_youtube_videos_and_transcripts(conn)

        fts_cnt = int(conn.execute("SELECT COUNT(*) FROM vocab_fts").fetchone()[0])
        print("\n=== VERIFIED V3 DATABASE SUMMARY ===")
        print(json.dumps({
            "vocab": vocab_cnt,
            "vocab_fts": fts_cnt,
            "ipa_phonemes": ipa_cnt,
            "grammar_modules": gram_cnt,
            "skill_tracks": track_cnt,
            "exam_sets": exam_cnt,
            "total_exam_questions": q_cnt,
            "videos": vid_cnt,
            "videos_with_transcript": tr_cnt,
        }, indent=2, ensure_ascii=False))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
