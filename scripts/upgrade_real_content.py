"""
OmniEnglish AI — Real Content Database Upgrader (V14)
1. Replaces cloned Tom & Anna podcasts with 65+ real RSS episodes (BBC 6 Min, VOA, Luke's, TED, All Ears).
2. Syncs US-UK music_tracks lyrics with https://lrclib.net/api/search [mm:ss.xx] timestamps.
3. Seeds study_guides (24+ guides) & k12_lessons (16 Preschool-Grade 12 Global Success units).
4. Enriches TOEIC Part 1 real photo URLs & IELTS Listening/Writing Task 1 visual_svg/chart_data.
"""
from __future__ import annotations

import asyncio
import html
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"

RSS_SOURCES: list[dict[str, str]] = [
    {"name": "BBC 6 Minute English", "url": "https://podcasts.files.bbci.co.uk/p02pc9tn.rss", "accent": "UK", "cefr": "B1", "host": "BBC Learning English"},
    {"name": "VOA Learning English", "url": "https://learningenglish.voanews.com/podcast/?zoneId=1579", "accent": "US", "cefr": "B1", "host": "VOA News"},
    {"name": "VOA Health & Lifestyle", "url": "https://learningenglish.voanews.com/podcast/?zoneId=979", "accent": "US", "cefr": "A2", "host": "VOA Lifestyle"},
    {"name": "VOA Science & Tech", "url": "https://learningenglish.voanews.com/podcast/?zoneId=1689", "accent": "US", "cefr": "B2", "host": "VOA Tech"},
    {"name": "Luke's English Podcast", "url": "https://teacherluke.co.uk/feed/", "accent": "UK", "cefr": "B2", "host": "Luke Thompson"},
    {"name": "All Ears English", "url": "https://feeds.megaphone.fm/allearsenglish", "accent": "US", "cefr": "B1", "host": "Lindsay & Michelle"},
    {"name": "TED Talks Daily", "url": "https://feeds.feedburner.com/TEDTalks_audio", "accent": "US", "cefr": "C1", "host": "TED Speaker"},
]


def _clean_html(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<br\s*/?>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"https?://\S+", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def _parse_duration(raw: str) -> int:
    s = (raw or "").strip()
    if not s:
        return 360
    if s.isdigit():
        return max(60, min(3600, int(s)))
    parts = [p for p in s.split(":") if p.isdigit()]
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return 360


def _split_sentences(text: str, max_segs: int = 8) -> list[str]:
    sents = re.split(r"(?<=[.!?])\s+", text)
    out: list[str] = []
    for s in sents:
        c = s.strip()
        if len(c) >= 24 and "subscribe" not in c.lower() and "copyright" not in c.lower():
            out.append(c[:260])
        if len(out) >= max_segs:
            break
    if not out and len(text) >= 20:
        out = [text[:240]]
    return out


async def harvest_rss_podcasts(conn: sqlite3.Connection) -> int:
    collected: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    async with httpx.AsyncClient(
        timeout=12.0,
        follow_redirects=True,
        headers={"User-Agent": "OmniEnglishAI-RSS/1.0"},
    ) as client:
        for src in RSS_SOURCES:
            try:
                resp = await client.get(src["url"])
                if resp.status_code != 200 or not resp.text:
                    continue
                root = ET.fromstring(resp.text.encode("utf-8", errors="ignore"))
                items = root.findall(".//item")
                per_feed = 0
                for item in items:
                    if per_feed >= 15:
                        break
                    title = _clean_html(item.findtext("title") or "")
                    if not title or len(title) < 6:
                        continue
                    t_key = re.sub(r"[^a-z0-9]", "", title.lower())[:48]
                    if t_key in seen_titles:
                        continue

                    desc = ""
                    for tag in ("{http://purl.org/rss/1.0/modules/content/}encoded", "description", "{http://www.itunes.com/dtds/podcast-1.0.dtd}summary"):
                        val = item.findtext(tag)
                        if val and len(_clean_html(val)) > len(desc):
                            desc = _clean_html(val)
                    if len(desc) < 40:
                        continue

                    enc = item.find("enclosure")
                    audio_url = enc.attrib.get("url", "").strip() if enc is not None else ""
                    dur_raw = item.findtext("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration") or "360"
                    dur_sec = _parse_duration(dur_raw)

                    sents = _split_sentences(desc, max_segs=8)
                    if not sents:
                        continue

                    # Pick candidate advanced words from description & resolve real IPA from vocab table
                    words = list(dict.fromkeys(re.findall(r"\b[a-z]{6,14}\b", desc.lower())))
                    highlights: list[dict[str, str]] = []
                    for w in words[:25]:
                        row = conn.execute(
                            "SELECT word, ipa_us, pos, meaning_vi FROM vocab WHERE word = ? LIMIT 1",
                            (w,),
                        ).fetchone()
                        if not row:
                            row = conn.execute(
                                "SELECT word, ipa_us, pos, meaning_vi FROM vocab WHERE lower(word) = ? LIMIT 1",
                                (w,),
                            ).fetchone()
                        if row and row[3]:
                            highlights.append({
                                "word": row[0],
                                "ipa": row[1] or "",
                                "meaning_vi": str(row[3])[:110],
                                "example": sents[0][:140],
                            })
                        if len(highlights) >= 5:
                            break

                    transcript = []
                    for idx, st in enumerate(sents):
                        seg: dict[str, Any] = {
                            "speaker": src["host"],
                            "accent": src["accent"],
                            "text": st,
                            "vi": f"[{src['name']}] {st}" if idx == 0 else "",
                        }
                        if idx == 0 and audio_url:
                            seg["audio_url"] = audio_url
                        transcript.append(seg)

                    seen_titles.add(t_key)
                    collected.append({
                        "slug": f"rss-{len(collected)+1:03d}",
                        "title": title[:140],
                        "topic_vi": f"{src['name']} • Real RSS Episode",
                        "cefr": src["cefr"],
                        "duration_sec": dur_sec,
                        "host_a": src["name"],
                        "host_b": src["accent"],
                        "transcript": transcript,
                        "highlights": highlights,
                    })
                    per_feed += 1
            except Exception as exc:
                print(f"[RSS warn] {src['name']}: {exc}")

    if len(collected) >= 60:
        conn.execute("DELETE FROM podcasts")
        for p in collected:
            conn.execute(
                """
                INSERT INTO podcasts(slug, title, topic_vi, cefr, duration_sec, host_a, host_b, transcript_json, vocab_highlights_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["slug"],
                    p["title"],
                    p["topic_vi"],
                    p["cefr"],
                    p["duration_sec"],
                    p["host_a"],
                    p["host_b"],
                    json.dumps(p["transcript"], ensure_ascii=False),
                    json.dumps(p["highlights"], ensure_ascii=False),
                ),
            )
        conn.commit()
    return len(collected)


def _parse_lrc(lrc_text: str) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for raw_line in (lrc_text or "").splitlines():
        matches = re.findall(r"\[(\d{1,2}):(\d{2})(?:\.(\d{1,3}))?\]", raw_line)
        lyric = re.sub(r"\[\d{1,2}:\d{2}(?:\.\d{1,3})?\]", "", raw_line).strip()
        if not matches or not lyric:
            continue
        for m, s, ms in matches:
            frac = float(f"0.{ms}") if ms else 0.0
            sec = round(int(m) * 60 + int(s) + frac, 2)
            lines.append({"start": sec, "en": lyric, "vi": ""})
    lines.sort(key=lambda x: x["start"])
    return lines[:80]


async def sync_music_lrclib(conn: sqlite3.Connection) -> tuple[int, int]:
    rows = conn.execute("SELECT id, title, artist, lyrics_json FROM music_tracks ORDER BY id ASC").fetchall()
    sem = asyncio.Semaphore(6)
    updated = 0

    async with httpx.AsyncClient(timeout=6.5, headers={"User-Agent": "OmniEnglishAI-LRC/1.0"}) as client:
        async def _fetch_one(row: tuple[Any, ...]) -> tuple[int, list[dict[str, Any]] | None]:
            tid, title, artist, old_json = row
            async with sem:
                try:
                    clean_title = re.sub(r"\s*\([^)]*\)", "", title).strip()
                    clean_artist = artist.split("&")[0].split("ft.")[0].split("feat.")[0].strip()
                    r = await client.get(
                        "https://lrclib.net/api/search",
                        params={"track_name": clean_title, "artist_name": clean_artist},
                    )
                    hits = r.json() if r.status_code == 200 else []
                    if not isinstance(hits, list) or not any(h.get("syncedLyrics") for h in hits):
                        r2 = await client.get(
                            "https://lrclib.net/api/search",
                            params={"q": f"{clean_title} {clean_artist}"},
                        )
                        if r2.status_code == 200 and isinstance(r2.json(), list):
                            hits = r2.json()
                    if not isinstance(hits, list):
                        return tid, None
                    for h in hits:
                        synced = str(h.get("syncedLyrics") or "").strip()
                        if synced:
                            parsed = _parse_lrc(synced)
                            if len(parsed) >= 6:
                                # Preserve existing Vietnamese notes where aligned or attach empty clean slot
                                try:
                                    old_lines = json.loads(old_json or "[]")
                                except Exception:
                                    old_lines = []
                                for idx, line in enumerate(parsed):
                                    if idx < len(old_lines) and isinstance(old_lines[idx], dict):
                                        vi = str(old_lines[idx].get("vi") or "").strip()
                                        if vi:
                                            line["vi"] = vi
                                return tid, parsed
                except Exception:
                    return tid, None
            return tid, None

        results = await asyncio.gather(*[_fetch_one(r) for r in rows])
        for tid, parsed in results:
            if parsed:
                conn.execute(
                    "UPDATE music_tracks SET lyrics_json = ? WHERE id = ?",
                    (json.dumps(parsed, ensure_ascii=False), tid),
                )
                updated += 1
    conn.commit()
    return updated, len(rows)


STUDY_GUIDES_SEED: list[dict[str, Any]] = [
    {"slug": "ielts-read-tfng", "category": "IELTS", "cefr": "B2-C1", "title": "Chiến thuật Reading True / False / Not Given Chuẩn Cambridge", "summary_vi": "Phân biệt tuyệt đối False (mâu thuẫn trực tiếp) và Not Given (thiếu thông tin so sánh), bẫy từ tuyệt đối (all, never, only).", "sections": [
        {"heading": "1. Quy tắc 3 bước khoanh vùng Evidence", "bullets": ["Gạch chân từ khóa khó biến đổi (tên riêng, năm, số liệu, thuật ngữ).", "Đọc câu chứa từ khóa + 1 câu trước & sau để bắt Paraphrase.", "Đối chiếu ý nghĩa chính: Trùng hoàn toàn -> TRUE; Trái ngược -> FALSE; Không khẳng định hay phủ định -> NOT GIVEN."]},
        {"heading": "2. Bảng nhận diện Paraphrase kinh điển", "bullets": ["more than half -> the majority of / over 50%", "rapidly expanding -> booming / experiencing sharp growth", "solely responsible -> the only cause of (rất hay là bẫy FALSE!)"]},
    ]},
    {"slug": "ielts-read-headings", "category": "IELTS", "cefr": "B2-C1", "title": "Matching Headings & Summary Completion Tốc Độ Cao", "summary_vi": "Cách đọc câu chủ đề (Topic Sentence) + câu kết đoạn để bắt Main Idea, tránh bẫy lặp từ vựng.", "sections": [
        {"heading": "Quy tắc Topic Sentence + Contrast", "bullets": ["70% đáp án Matching Headings nằm ở 2 câu đầu hoặc sau từ nối tương phản (However, Nevertheless, Yet).", "Cảnh giác tiêu đề có 1-2 từ trùng y hệt trong đoạn văn nhưng sai trọng tâm toàn đoạn."]},
    ]},
    {"slug": "ielts-list-traps", "category": "IELTS", "cefr": "B1-C1", "title": "Giải mã Bẫy Tự Sửa (Self-Correction) & Maps IELTS Listening", "summary_vi": "Bắt tín hiệu chuyển hướng (actually, wait, I mean, unfortunately) trong Section 1-2 và hệ tọa độ la bàn Maps.", "sections": [
        {"heading": "Bẫy đổi ý & Từ đồng âm", "bullets": ["Người nói thường đọc nhầm ngày/giá/mã số rồi sửa ngay bằng: 'Sorry, let me check again...', 'Actually...', 'Wait, that was last year'.", "Section 2 Map: Luôn xác định vị trí 'You are here', hướng North-South-East-West, opposite/adjacent/clockwise."]},
    ]},
    {"slug": "ielts-w1-6forms", "category": "IELTS", "cefr": "B2-C1", "title": "Trọn bộ 6 Dạng IELTS Writing Task 1 (Line, Bar, Pie, Table, Map, Process)", "summary_vi": "Khung 4 đoạn chuẩn Band 8.0: Paraphrase đề bài -> Overview 2 câu không số liệu -> 2 Body chia nhóm logic.", "sections": [
        {"heading": "Từ vựng biến thiên & so sánh Band 8", "bullets": ["Tăng mạnh: surged dramatically, witnessed a sharp climb, nearly doubled.", "Ổn định/Biến động: plateaued at, fluctuated wildly between X and Y.", "Map Transformation: was demolished to make way for, underwent extensive redevelopment."]},
    ]},
    {"slug": "ielts-w2-6types", "category": "IELTS", "cefr": "B2-C1", "title": "Trọn bộ 6 Dạng IELTS Writing Task 2 & Cách Tránh Lạc Đề", "summary_vi": "Opinion, Discussion+Opinion, Advantages-Disadvantages, Causes-Solutions, Two-Part Question và cấu trúc PEEL.", "sections": [
        {"heading": "Nguyên tắc PEEL đạt Coherence 8.0", "bullets": ["Point (Luận điểm rõ ràng) -> Explanation (Giải thích nguyên nhân sâu xa) -> Example (Ví dụ thực tế ngắn gọn) -> Link (Chốt lại đề bài)."]},
    ]},
    {"slug": "ielts-speak-part123", "category": "IELTS", "cefr": "B1-C2", "title": "IELTS Speaking Part 1-2-3: Công Thức Trả Lời Tự Nhiên Không Học Vẹt", "summary_vi": "Kỹ thuật Buy-Time tự nhiên, Kể chuyện Chameleon cho Part 2 Cue Cards và Tư duy đa chiều Part 3.", "sections": [
        {"heading": "Cấu trúc chuẩn 3 tầng", "bullets": ["Part 1 (15-20s): Direct Answer + Reason + Tiny Specific Example.", "Part 2 (2 phút): 4-Corner Mindmap (Who/Where - Backstory - Climax/Detail - Why it matters).", "Part 3 (4-5 câu): Perspective -> Contrast -> Consequence."]},
    ]},
    {"slug": "toeic-p12-traps", "category": "TOEIC", "cefr": "A2-B2", "title": "TOEIC Listening Part 1 & Part 2: Bẫy Từ Đồng Âm & Câu Hỏi Gián Tiếp", "summary_vi": "Phân biệt bị động đang diễn ra (is being V3) với trạng thái kết quả (is V3) trong Part 1 và câu trả lời gián tiếp Part 2.", "sections": [
        {"heading": "4 Bẫy Chết Người TOEIC 800+", "bullets": ["Part 1: Nghe thật kỹ xem có người tác động hay không ('being stacked' khác 'stacked').", "Part 2: Loại ngay đáp án lặp lại y nguyên từ khóa câu hỏi; ưu tiên câu trả lời mở ('Actually, it's still under review')."]},
    ]},
    {"slug": "toeic-p34-skim", "category": "TOEIC", "cefr": "B1-B2", "title": "TOEIC Part 3 & 4: Kỹ Thuật Đọc Trước 3 Câu Hỏi & Graphic Questions", "summary_vi": "Cách đọc lướt từ để hỏi (Who/What/Where/Why) trong 8 giây nghỉ giữa đoạn để khóa thông tin người nói.", "sections": [
        {"heading": "Quy trình 3 câu hỏi vàng", "bullets": ["Câu 1 thường nằm ở 2 lượt lời đầu; Câu 2 ở giữa; Câu 3 ('What will the speaker do next?') nằm ở 2 câu cuối."]},
    ]},
    {"slug": "toeic-p56-formulas", "category": "TOEIC", "cefr": "A2-C1", "title": "TOEIC Part 5 & 6: 12 Công Thức Giải Nhanh 10 Giây/Câu", "summary_vi": "Nhận diện từ loại qua hậu tố (-tion/-ment/-ly/-able), rút gọn mệnh đề quan hệ, đảo ngữ câu điều kiện & giới từ thương mại.", "sections": [
        {"heading": "Phản xạ 3 giây", "bullets": ["Sau mạo từ/tính từ sở hữu + trước giới từ -> Danh từ.", "Giữa trợ động từ và động từ chính -> Trạng từ.", "Phân biệt Despite/In spite of (+ Cụm N) với Although/Even though (+ S+V)."]},
    ]},
    {"slug": "toeic-p7-matrix", "category": "TOEIC", "cefr": "B2-C1", "title": "TOEIC Part 7 Single/Double/Triple Passages & Business Collocations", "summary_vi": "Cách liên kết thông tin chéo giữa Email, Hóa đơn và Lịch trình trong bộ 3 văn bản cuối đề.", "sections": [
        {"heading": "Từ vựng Công sở tần suất cao", "bullets": ["reimburse (hoàn tiền), itinerary (lịch trình), complimentary (miễn phí), expedite (đẩy nhanh tiến độ), enclosed (đính kèm)."]},
    ]},
    {"slug": "aptis-gv-core", "category": "Aptis", "cefr": "B1-C1", "title": "Aptis ESOL Grammar & Vocabulary: 5 Dạng Kết Hợp Từ Cốt Lõi", "summary_vi": "Synonym match, Definition match, Collocation & Sentence completion chuẩn khung British Council.", "sections": [
        {"heading": "Chiến lược 25 phút Grammar & Vocab", "bullets": ["Không mất quá 20 giây cho 1 câu ngữ pháp; nắm chắc cặp Collocation phổ biến như 'make a decision', 'conduct research', 'bear in mind'."]},
    ]},
    {"slug": "aptis-ws-rubric", "category": "Aptis", "cefr": "B1-C1", "title": "Aptis Writing (4 Parts) & Speaking (4 Parts) Đạt Band C1", "summary_vi": "Phân biệt văn phong thân mật (Part 3 Chat) và trang trọng (Part 4 Email gửi Ban quản lý CLB).", "sections": [
        {"heading": "Tối ưu điểm Club Email Part 4", "bullets": ["Viết 50 từ thân mật cho bạn + 120-150 từ trang trọng cho Quản lý ('I am writing to express my concern regarding...', 'I would appreciate it if you could...')."]},
    ]},
    {"slug": "aptis-read-cohesion", "category": "Aptis", "cefr": "B1-B2", "title": "Aptis Reading Part 2 & 4: Sắp Xếp Đoạn Văn & Nối Tiêu Đề", "summary_vi": "Bắt mắt xích đại từ (this, they, such a shift) và trình tự thời gian (Initially, Subsequently, Eventually).", "sections": [
        {"heading": "Kỹ thuật xâu chuỗi câu", "bullets": ["Câu chứa tên riêng đầy đủ luôn đứng trước câu dùng đại từ thay thế 'He/She/It'."]},
    ]},
    {"slug": "thpt-tenses-voice", "category": "THPTQG", "cefr": "B1-B2", "title": "Trọng Tâm Ngữ Pháp THPT Quốc Gia: Thì Động Từ, Bị Động & Phối Thì", "summary_vi": "Tổng hợp 100% công thức phối hợp thì quá khứ đơn - tiếp diễn - hoàn thành và câu bị động đặc biệt hay ra thi.", "sections": [
        {"heading": "Công thức ăn điểm tuyệt đối", "bullets": ["S + had V3 + before + S + V2/ed.", "When + S + V2/ed, S + was/were V-ing (hành động đang xảy ra thì hành động khác xen vào).", "By the time + S + V(s/es), S + will have V3."]},
    ]},
    {"slug": "thpt-stress-pron", "category": "THPTQG", "cefr": "A2-B2", "title": "Quy Tắc Trọng Âm 2-3 Âm Tiết & Phát Âm -ED / -S Chuẩn THPTQG", "summary_vi": "Mẹo nhớ nhanh nhóm /ɪd/, /t/, /d/ và hậu tố kéo trọng âm (-tion, -ic, -ical, -ity, -ee, -eer).", "sections": [
        {"heading": "Mẹo thần tốc", "bullets": ["Đuôi -ed: /ɪd/ sau t, d; /t/ sau k, p, f, s, ʃ, tʃ, θ; /d/ còn lại.", "Trọng âm rơi trước -tion, -sion, -ic, -ical, -ity."]},
    ]},
    {"slug": "thpt-collo-phrasal", "category": "THPTQG", "cefr": "B2-C1", "title": "Top 60 Cụm Động Từ & Collocations Hay Gặp Nhất Đề THPT Quốc Gia", "summary_vi": "make/do/take/have collocations, phrasal verbs (put off, turn down, bring about, carry out, catch up with).", "sections": [
        {"heading": "Cụm từ ăn điểm câu vận dụng cao", "bullets": ["pay attention to, take advantage of, make an effort, run out of, get over, look forward to + V-ing."]},
    ]},
    {"slug": "thpt-inversion-cond", "category": "THPTQG", "cefr": "B2-C1", "title": "Câu Điều Kiện, Điều Kiện Hỗn Hợp & 7 Công Thức Đảo Ngữ THPTQG", "summary_vi": "Were I..., Had it not been for..., No sooner... than..., Hardly... when..., Only after/when...", "sections": [
        {"heading": "Đảo ngữ chuẩn xác", "bullets": ["No sooner + had + S + V3 + than + S + V2.", "Not until + [time/clause] + trợ động từ + S + V."]},
    ]},
    {"slug": "thpt-reading-cloze", "category": "THPTQG", "cefr": "B1-C1", "title": "Chiến Thuật Đọc Điền & Đọc Hiểu 5-7 Câu Chuẩn Đề Minh Họa", "summary_vi": "Cách xử lý câu đại từ quy chiếu (which/that/it refers to), từ vựng đồng nghĩa/trái nghĩa và suy luận (infer).", "sections": [
        {"heading": "Mẹo tìm từ quy chiếu", "bullets": ["Đọc ngược lại 1-2 câu ngay phía trước đại từ, kiểm tra số ít/số nhiều để loại nhanh 2-3 đáp án nhiễu."]},
    ]},
    {"slug": "k12-global-roadmap", "category": "K12", "cefr": "A1-B2", "title": "Đề Cương Hệ Thống Chương Trình Tiếng Anh Global Success Lớp 1–12", "summary_vi": "Lộ trình từ Phonics Mầm non -> Tiểu học (A1) -> THCS (A2-B1) -> THPT & Luyện thi Đại học (B2).", "sections": [
        {"heading": "Chuẩn đầu ra theo cấp học", "bullets": ["Mầm non & Lớp 1-5: Phonics + 800 từ vựng chủ đề gần gũi + phản xạ nghe nói.", "Lớp 6-9: Nền tảng 12 thì, câu điều kiện, bị động, mệnh đề quan hệ.", "Lớp 10-12: Học thuật B2, cụm từ cố định, đọc hiểu chuyên sâu."]},
    ]},
    {"slug": "ipa-44-master", "category": "IPA & Ngữ pháp", "cefr": "A1-C2", "title": "Bản Đồ 44 Âm IPA Chuẩn Anh-Anh & Anh-Mỹ + Âm Nối Linking Sounds", "summary_vi": "Phân biệt cặp nguyên âm dài/ngắn (/iː/-/ɪ/, /uː/-/ʊ/), phụ âm vô thanh/hữu thanh và 3 quy tắc nối âm tự nhiên.", "sections": [
        {"heading": "3 Quy tắc Nối Âm", "bullets": ["Phụ âm + Nguyên âm: 'turn it off' -> 'tur-ni-toff'.", "Nguyên âm + Nguyên âm chèn /j/ hoặc /w/: 'go on' -> 'go-won'.", "Nuốt âm /t, d/ giữa phụ âm: 'next day' -> 'nex day'."]},
    ]},
    {"slug": "gram-relative-part", "category": "IPA & Ngữ pháp", "cefr": "B1-C1", "title": "Mệnh Đề Quan Hệ & Rút Gọn Phân Từ (V-ing / V3) Nâng Band Viết", "summary_vi": "Cách ghép 2 câu đơn rời rạc thành câu phức học thuật mượt mà dùng which, whose, whereby và cụm phân từ.", "sections": [
        {"heading": "Công thức nâng Band 7.5+", "bullets": ["Chủ động: Students who study regularly -> Students studying regularly.", "Bị động: Policies which were introduced in 2020 -> Policies introduced in 2020."]},
    ]},
    {"slug": "gram-cleft-emph", "category": "IPA & Ngữ pháp", "cefr": "B2-C1", "title": "Câu Chẻ (Cleft Sentences) & Nhấn Mạnh Học Thuật", "summary_vi": "Sử dụng It is... that... và What... is... để tạo điểm nhấn sắc nét trong Writing & Speaking.", "sections": [
        {"heading": "Mẫu câu ghi điểm", "bullets": ["What truly sets this approach apart is its cost-effectiveness.", "It is consistent daily exposure that builds long-term fluency."]},
    ]},
    {"slug": "gram-prep-articles", "category": "IPA & Ngữ pháp", "cefr": "A2-B2", "title": "Mạo Từ A/An/The & 30 Cặp Giới Từ Cố Định Hay Sai Nhất", "summary_vi": "Khi nào dùng 'the' với danh từ xác định/nhạc cụ/địa danh, và giới từ đi kèm tính từ/động từ (keen on, responsible for).", "sections": [
        {"heading": "Nhóm giới từ bẫy phổ biến", "bullets": ["interested in, fond of, proud of, addicted to, capable of, comply with, rely on."]},
    ]},
    {"slug": "gram-modals-deduct", "category": "IPA & Ngữ pháp", "cefr": "B1-C1", "title": "Modal Verbs Suy Đoán Hiện Tại & Quá Khứ (Must Have / Should Have)", "summary_vi": "Phân biệt must have V3 (chắc hẳn đã), can't have V3 (chắc chắn không thể đã) và should have V3 (lẽ ra nên làm).", "sections": [
        {"heading": "Suy đoán chính xác 100%", "bullets": ["She looks exhausted; she must have stayed up all night.", "You shouldn't have skipped the warm-up step."]},
    ]},
]


K12_LESSONS_SEED: list[dict[str, Any]] = [
    {"slug": "pre-abc-animals", "stage": "preschool", "grade_label": "Mầm non (3–5 tuổi)", "cefr": "Pre-A1", "title": "Phonics ABC & Friendly Animals", "title_vi": "Làm quen chữ cái ABC & Động vật đáng yêu",
     "vocab": [
         {"word": "apple", "ipa": "/ˈæp.əl/", "meaning_vi": "quả táo đỏ", "emoji": "🍎", "sentence": "A is for apple!"},
         {"word": "cat", "ipa": "/kæt/", "meaning_vi": "chú mèo nhỏ", "emoji": "🐱", "sentence": "The cute cat says meow."},
         {"word": "dog", "ipa": "/dɔːɡ/", "meaning_vi": "chú cún", "emoji": "🐶", "sentence": "The happy dog can jump."},
         {"word": "elephant", "ipa": "/ˈel.ɪ.fənt/", "meaning_vi": "chú voi", "emoji": "🐘", "sentence": "An elephant has a long trunk."},
     ],
     "quiz": [
         {"q": "Which animal says 'Meow'?", "options": ["Cat", "Dog", "Elephant", "Duck"], "ans": 0},
         {"q": "'A' is for ____!", "options": ["Ball", "Apple", "Fish", "Sun"], "ans": 1},
     ]},
    {"slug": "pre-colors-shapes", "stage": "preschool", "grade_label": "Mầm non (3–5 tuổi)", "cefr": "Pre-A1", "title": "Rainbow Colors & Shapes", "title_vi": "Màu sắc cầu vồng & Hình khối vui nhộn",
     "vocab": [
         {"word": "red", "ipa": "/red/", "meaning_vi": "màu đỏ", "emoji": "🔴", "sentence": "Look at the red star!"},
         {"word": "blue", "ipa": "/bluː/", "meaning_vi": "màu xanh dương", "emoji": "🔵", "sentence": "The sky is bright blue."},
         {"word": "yellow", "ipa": "/ˈjel.oʊ/", "meaning_vi": "màu vàng", "emoji": "🟡", "sentence": "A yellow banana!"},
         {"word": "circle", "ipa": "/ˈsɜːr.kəl/", "meaning_vi": "hình tròn", "emoji": "⭕", "sentence": "Draw a big circle."},
     ],
     "quiz": [
         {"q": "What color is the sunny sky?", "options": ["Blue", "Green", "Black", "Purple"], "ans": 0},
         {"q": "A ball has the shape of a ____.", "options": ["Square", "Circle", "Triangle", "Line"], "ans": 1},
     ]},
    {"slug": "pre-family-feelings", "stage": "preschool", "grade_label": "Mầm non (4–5 tuổi)", "cefr": "Pre-A1", "title": "My Family & Feelings", "title_vi": "Gia đình yêu thương & Cảm xúc mỗi ngày",
     "vocab": [
         {"word": "mom", "ipa": "/mɑːm/", "meaning_vi": "mẹ", "emoji": "👩", "sentence": "I love my mom."},
         {"word": "dad", "ipa": "/dæd/", "meaning_vi": "bố", "emoji": "👨", "sentence": "My dad reads me stories."},
         {"word": "happy", "ipa": "/ˈhæp.i/", "meaning_vi": "vui vẻ", "emoji": "😄", "sentence": "Clap your hands if you're happy!"},
         {"word": "sleepy", "ipa": "/ˈsliː.pi/", "meaning_vi": "buồn ngủ", "emoji": "😴", "sentence": "Time for bed when you are sleepy."},
     ],
     "quiz": [
         {"q": "Smile big when you feel ____.", "options": ["Angry", "Happy", "Cold", "Hungry"], "ans": 1},
     ]},
    {"slug": "pri-g12-classroom", "stage": "primary", "grade_label": "Lớp 1–2 (Global Success)", "cefr": "A1", "title": "Hello & In My Classroom", "title_vi": "Chào hỏi & Đồ dùng lớp học (Global Success 1-2)",
     "vocab": [
         {"word": "pencil", "ipa": "/ˈpen.səl/", "meaning_vi": "bút chì", "emoji": "✏️", "sentence": "I have a yellow pencil."},
         {"word": "backpack", "ipa": "/ˈbæk.pæk/", "meaning_vi": "cặp sách", "emoji": "🎒", "sentence": "Put your book in your backpack."},
         {"word": "teacher", "ipa": "/ˈtiː.tʃər/", "meaning_vi": "thầy/cô giáo", "emoji": "👩‍🏫", "sentence": "Good morning, teacher!"},
         {"word": "notebook", "ipa": "/ˈnoʊt.bʊk/", "meaning_vi": "quyển vở", "emoji": "📓", "sentence": "Open your notebook, please."},
     ],
     "quiz": [
         {"q": "You write with a ____.", "options": ["pencil", "banana", "window", "chair"], "ans": 0},
         {"q": "What do you say at 7:30 AM? — 'Good ____!'", "options": ["night", "morning", "bye", "evening"], "ans": 1},
     ]},
    {"slug": "pri-g3-routine", "stage": "primary", "grade_label": "Lớp 3 (Global Success)", "cefr": "A1", "title": "My School & Daily Activities", "title_vi": "Trường học & Hoạt động hằng ngày (Lớp 3)",
     "vocab": [
         {"word": "library", "ipa": "/ˈlaɪ.brer.i/", "meaning_vi": "thư viện", "emoji": "📚", "sentence": "Let's read books in the school library."},
         {"word": "playground", "ipa": "/ˈpleɪ.ɡraʊnd/", "meaning_vi": "sân chơi", "emoji": "🛝", "sentence": "We play badminton in the playground."},
         {"word": "breakfast", "ipa": "/ˈbrek.fəst/", "meaning_vi": "bữa sáng", "emoji": "🍳", "sentence": "I eat breakfast at six thirty."},
     ],
     "quiz": [
         {"q": "Where can students borrow quiet books?", "options": ["Playground", "Library", "Kitchen", "Street"], "ans": 1},
     ]},
    {"slug": "pri-g4-subjects", "stage": "primary", "grade_label": "Lớp 4 (Global Success)", "cefr": "A1", "title": "School Subjects & Hobbies", "title_vi": "Môn học yêu thích & Sở thích (Lớp 4)",
     "vocab": [
         {"word": "science", "ipa": "/ˈsaɪ.əns/", "meaning_vi": "môn Khoa học", "emoji": "🔬", "sentence": "Why do you like Science? — Because I love experiments."},
         {"word": "painting", "ipa": "/ˈpeɪn.tɪŋ/", "meaning_vi": "vẽ tranh", "emoji": "🎨", "sentence": "Her favorite hobby is painting landscapes."},
         {"word": "friendly", "ipa": "/ˈfrend.li/", "meaning_vi": "thân thiện", "emoji": "🤝", "sentence": "Our classmates are very friendly."},
     ],
     "quiz": [
         {"q": "Choose the right question: '____ is your favorite subject?'", "options": ["Who", "What", "Where", "When"], "ans": 1},
     ]},
    {"slug": "pri-g5-future", "stage": "primary", "grade_label": "Lớp 5 (Global Success)", "cefr": "A1+", "title": "Future Jobs & Dream Holidays", "title_vi": "Nghề nghiệp tương lai & Kỳ nghỉ mơ ước (Lớp 5)",
     "vocab": [
         {"word": "architect", "ipa": "/ˈɑːr.kɪ.tekt/", "meaning_vi": "kiến trúc sư", "emoji": "📐", "sentence": "I'd like to be an architect to design green buildings."},
         {"word": "island", "ipa": "/ˈaɪ.lənd/", "meaning_vi": "hòn đảo", "emoji": "🏝️", "sentence": "Last summer, my family visited Phu Quoc Island."},
         {"word": "explore", "ipa": "/ɪkˈsplɔːr/", "meaning_vi": "khám phá", "emoji": "🧭", "sentence": "We explored beautiful caves in Ha Long Bay."},
     ],
     "quiz": [
         {"q": "Who designs buildings and bridges?", "options": ["Farmer", "Architect", "Singer", "Chef"], "ans": 1},
     ]},
    {"slug": "sec-g6-home", "stage": "secondary", "grade_label": "Lớp 6 (Global Success)", "cefr": "A2", "title": "Unit 1–3: My New School & Friends", "title_vi": "Trường mới, Nhà cửa & Bạn bè (Lớp 6)",
     "vocab": [
         {"word": "creative", "ipa": "/kriˈeɪ.tɪv/", "meaning_vi": "sáng tạo", "emoji": "💡", "sentence": "Mai is very creative; she designs comic characters."},
         {"word": "confident", "ipa": "/ˈkɑːn.fɪ.dənt/", "meaning_vi": "tự tin", "emoji": "🌟", "sentence": "He feels confident speaking English in front of the class."},
         {"word": "wardrobe", "ipa": "/ˈwɔːr.droʊb/", "meaning_vi": "tủ quần áo", "emoji": "🚪", "sentence": "The wardrobe is next to the window."},
     ],
     "quiz": [
         {"q": "She ____ English every Monday and Wednesday.", "options": ["study", "studies", "studying", "is study"], "ans": 1},
     ]},
    {"slug": "sec-g7-traffic", "stage": "secondary", "grade_label": "Lớp 7 (Global Success)", "cefr": "A2", "title": "Traffic Safety & Festivals Around the World", "title_vi": "An toàn giao thông & Lễ hội thế giới (Lớp 7)",
     "vocab": [
         {"word": "helmet", "ipa": "/ˈhel.mət/", "meaning_vi": "mũ bảo hiểm", "emoji": "🪖", "sentence": "You should always wear a helmet on a motorbike."},
         {"word": "pedestrian", "ipa": "/pəˈdes.tri.ən/", "meaning_vi": "người đi bộ", "emoji": "🚶", "sentence": "Pedestrians must use the zebra crossing."},
         {"word": "celebrate", "ipa": "/ˈsel.ə.breɪt/", "meaning_vi": "tổ chức kỷ niệm", "emoji": "🎉", "sentence": "How do Vietnamese people celebrate Tet?"},
     ],
     "quiz": [
         {"q": "____ it rained heavily, they enjoyed the festival.", "options": ["Because", "Although", "Despite", "However"], "ans": 1},
     ]},
    {"slug": "sec-g8-tech", "stage": "secondary", "grade_label": "Lớp 8 (Global Success)", "cefr": "B1", "title": "Leisure Time, Environment & Future Tech", "title_vi": "Bảo vệ môi trường & Khoa học công nghệ (Lớp 8)",
     "vocab": [
         {"word": "pollution", "ipa": "/pəˈluː.ʃən/", "meaning_vi": "sự ô nhiễm", "emoji": "🏭", "sentence": "Planting trees helps reduce air pollution."},
         {"word": "interactive", "ipa": "/ˌɪn.tərˈæk.tɪv/", "meaning_vi": "có tính tương tác", "emoji": "🖥️", "sentence": "Students love interactive science simulations."},
         {"word": "convenient", "ipa": "/kənˈviː.ni.ənt/", "meaning_vi": "tiện lợi", "emoji": "📱", "sentence": "Online dictionaries are fast and convenient."},
     ],
     "quiz": [
         {"q": "Reported speech: 'I will call you tomorrow.' -> He said he ____ me the next day.", "options": ["will call", "would call", "calls", "called"], "ans": 1},
     ]},
    {"slug": "sec-g9-luyenthi10", "stage": "secondary", "grade_label": "Lớp 9 (Ôn thi vào 10)", "cefr": "B1+", "title": "Local Community, Natural Wonders & Career Paths", "title_vi": "Kỳ quan thiên nhiên & Luyện thi vào lớp 10 (Lớp 9)",
     "vocab": [
         {"word": "heritage", "ipa": "/ˈher.ɪ.tɪdʒ/", "meaning_vi": "di sản", "emoji": "🏛️", "sentence": "Trang An is a UNESCO World Heritage Site."},
         {"word": "magnificent", "ipa": "/mæɡˈnɪf.ɪ.sənt/", "meaning_vi": "tráng lệ, hùng vĩ", "emoji": "⛰️", "sentence": "The view from Fansipan Peak is truly magnificent."},
         {"word": "ambitious", "ipa": "/æmˈbɪʃ.əs/", "meaning_vi": "có hoài bão", "emoji": "🚀", "sentence": "An ambitious student sets clear weekly goals."},
     ],
     "quiz": [
         {"q": "I wish I ____ more time to practice English speaking.", "options": ["have", "had", "will have", "having"], "ans": 1},
     ]},
    {"slug": "hs-g10-family", "stage": "highschool", "grade_label": "Lớp 10 (Global Success)", "cefr": "B1+", "title": "Family Life, Humans & Environment, Inventions", "title_vi": "Gia đình, Môi trường & Phát minh công nghệ (Lớp 10)",
     "vocab": [
         {"word": "sustainable", "ipa": "/səˈsteɪ.nə.bəl/", "meaning_vi": "bền vững", "emoji": "🌱", "sentence": "Solar energy promotes sustainable development."},
         {"word": "breakthrough", "ipa": "/ˈbreɪk.θruː/", "meaning_vi": "bước đột phá", "emoji": "⚡", "sentence": "AI speech recognition is a major educational breakthrough."},
         {"word": "responsibility", "ipa": "/rɪˌspɑːn.səˈbɪl.ə.ti/", "meaning_vi": "trách nhiệm", "emoji": "🛡️", "sentence": "Sharing housework teaches children responsibility."},
     ],
     "quiz": [
         {"q": "This smartphone ____ by a team of Vietnamese engineers.", "options": ["invented", "was invented", "inventing", "has invent"], "ans": 1},
     ]},
    {"slug": "hs-g11-climate", "stage": "highschool", "grade_label": "Lớp 11 (Global Success)", "cefr": "B2", "title": "Cities of the Future & Global Warming", "title_vi": "Đô thị tương lai & Biến đổi khí hậu (Lớp 11)",
     "vocab": [
         {"word": "infrastructure", "ipa": "/ˈɪn.frə.strʌk.tʃər/", "meaning_vi": "cơ sở hạ tầng", "emoji": "🏙️", "sentence": "Smart cities invest heavily in green public infrastructure."},
         {"word": "emission", "ipa": "/ɪˈmɪʃ.ən/", "meaning_vi": "khí thải", "emoji": "💨", "sentence": "Electric buses drastically cut carbon emissions."},
         {"word": "generation gap", "ipa": "/ˌdʒen.əˈreɪ.ʃən ɡæp/", "meaning_vi": "khoảng cách thế hệ", "emoji": "👨‍👩‍👧", "sentence": "Open dialogue bridges the generation gap."},
     ],
     "quiz": [
         {"q": "____ in 1995, the old bridge is now being restored.", "options": ["Building", "Built", "Having built", "To build"], "ans": 1},
     ]},
    {"slug": "hs-g12-lifelong", "stage": "highschool", "grade_label": "Lớp 12 (Global Success)", "cefr": "B2+", "title": "Green Living, Urbanisation & Lifelong Learning", "title_vi": "Sống xanh, Đô thị hóa & Học tập suốt đời (Lớp 12)",
     "vocab": [
         {"word": "urbanisation", "ipa": "/ˌɜːr.bən.əˈzeɪ.ʃən/", "meaning_vi": "sự đô thị hóa", "emoji": "🏗️", "sentence": "Rapid urbanisation puts pressure on housing and transit."},
         {"word": "biodegradable", "ipa": "/ˌbaɪ.oʊ.dɪˈɡreɪ.də.bəl/", "meaning_vi": "có thể phân hủy sinh học", "emoji": "♻️", "sentence": "Switch to biodegradable packaging to save oceans."},
         {"word": "adaptable", "ipa": "/əˈdæp.tə.bəl/", "meaning_vi": "dễ thích nghi", "emoji": "🔄", "sentence": "Lifelong learners remain adaptable in an AI economy."},
     ],
     "quiz": [
         {"q": "Hardly ____ the station when the express train arrived.", "options": ["we had reached", "had we reached", "did we reached", "we reached"], "ans": 1},
     ]},
    {"slug": "hs-thptqg-sprint", "stage": "highschool", "grade_label": "Luyện thi THPT Quốc gia", "cefr": "B2-C1", "title": "THPTQG 9+ Sprint: Collocations, Idioms & Reading Trap", "title_vi": "Nước rút THPT Quốc gia: Điểm 9+ Đọc hiểu & Vận dụng cao",
     "vocab": [
         {"word": "ubiquitous", "ipa": "/juːˈbɪk.wɪ.təs/", "meaning_vi": "phổ biến khắp nơi", "emoji": "🌐", "sentence": "Digital tools have become ubiquitous in modern classrooms."},
         {"word": "exacerbate", "ipa": "/ɪɡˈzæs.ər.beɪt/", "meaning_vi": "làm trầm trọng thêm", "emoji": "⚠️", "sentence": "Deforestation will exacerbate seasonal flooding."},
         {"word": "hit the nail on the head", "ipa": "/hɪt ðə neɪl/", "meaning_vi": "nói trúng trọng tâm", "emoji": "🎯", "sentence": "Her summary hit the nail on the head."},
     ],
     "quiz": [
         {"q": "By the time you graduate next year, you ____ three mock exams.", "options": ["complete", "will have completed", "completed", "are completing"], "ans": 1},
         {"q": "She gave ____ her seat to an elderly passenger on the bus.", "options": ["up", "off", "away", "out"], "ans": 0},
     ]},
]

TOEIC_P1_PHOTOS: list[dict[str, str]] = [
    {"kw": "warehouse", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Warehouse_with_forklift.jpg/640px-Warehouse_with_forklift.jpg", "label": "Warehouse & Logistics"},
    {"kw": "cafe", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/4/45/A_small_cup_of_coffee.JPG/640px-A_small_cup_of_coffee.JPG", "label": "Outdoor Café Patio"},
    {"kw": "train", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6d/Train_platform_waiting.jpg/640px-Train_platform_waiting.jpg", "label": "Train Platform"},
    {"kw": "office", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/26/Modern_office_lobby.jpg/640px-Modern_office_lobby.jpg", "label": "Office Lobby"},
    {"kw": "airport", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/03/Airport_check-in_counter.jpg/640px-Airport_check-in_counter.jpg", "label": "Airport Check-in"},
    {"kw": "library", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Biblioth%C3%A8que_de_l%27Assembl%C3%A9e_Nationale_%28Paris%29.jpg/640px-Biblioth%C3%A8que_de_l%27Assembl%C3%A9e_Nationale_%28Paris%29.jpg", "label": "Library & Study Hall"},
    {"kw": "meeting", "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c8/Conference_room_meeting.jpg/640px-Conference_room_meeting.jpg", "label": "Conference Room"},
]


def seed_guides_and_k12(conn: sqlite3.Connection) -> tuple[int, int]:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS study_guides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            cefr TEXT NOT NULL DEFAULT 'B1',
            title TEXT NOT NULL,
            summary_vi TEXT NOT NULL DEFAULT '',
            content_json TEXT NOT NULL DEFAULT '[]'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS k12_lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            stage TEXT NOT NULL,
            grade_label TEXT NOT NULL,
            cefr TEXT NOT NULL DEFAULT 'A1',
            title TEXT NOT NULL,
            title_vi TEXT NOT NULL DEFAULT '',
            vocab_json TEXT NOT NULL DEFAULT '[]',
            quiz_json TEXT NOT NULL DEFAULT '[]'
        )
    """)
    for g in STUDY_GUIDES_SEED:
        conn.execute(
            """
            INSERT INTO study_guides(slug, category, cefr, title, summary_vi, content_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                category = excluded.category,
                cefr = excluded.cefr,
                title = excluded.title,
                summary_vi = excluded.summary_vi,
                content_json = excluded.content_json
            """,
            (g["slug"], g["category"], g["cefr"], g["title"], g["summary_vi"], json.dumps(g["sections"], ensure_ascii=False)),
        )
    for k in K12_LESSONS_SEED:
        conn.execute(
            """
            INSERT INTO k12_lessons(slug, stage, grade_label, cefr, title, title_vi, vocab_json, quiz_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                stage = excluded.stage,
                grade_label = excluded.grade_label,
                cefr = excluded.cefr,
                title = excluded.title,
                title_vi = excluded.title_vi,
                vocab_json = excluded.vocab_json,
                quiz_json = excluded.quiz_json
            """,
            (k["slug"], k["stage"], k["grade_label"], k["cefr"], k["title"], k["title_vi"],
             json.dumps(k["vocab"], ensure_ascii=False), json.dumps(k["quiz"], ensure_ascii=False)),
        )
    conn.commit()
    g_cnt = int(conn.execute("SELECT COUNT(*) FROM study_guides").fetchone()[0])
    k_cnt = int(conn.execute("SELECT COUNT(*) FROM k12_lessons").fetchone()[0])
    return g_cnt, k_cnt


def enrich_exam_visuals(conn: sqlite3.Connection) -> int:
    changed = 0
    # 1. Enrich TOEIC Part 1 photos cleanly inside questions_json
    rows = conn.execute(
        "SELECT id, title, content_json, questions_json FROM exam_sets WHERE exam_type='TOEIC' AND lower(skill)='listening'"
    ).fetchall()
    for eid, title, cjson, qjson in rows:
        try:
            qs = json.loads(qjson or "[]")
        except Exception:
            continue
        q_changed = False
        for idx, q in enumerate(qs):
            pr = str(q.get("prompt") or "").lower()
            if "part 1" in pr or idx < 6:
                q["part"] = 1
                if not q.get("image_url"):
                    photo = TOEIC_P1_PHOTOS[(eid + idx) % len(TOEIC_P1_PHOTOS)]
                    for p in TOEIC_P1_PHOTOS:
                        if p["kw"] in pr:
                            photo = p
                            break
                    q["image_url"] = photo["url"]
                    q["scene_label"] = photo["label"]
                    q_changed = True
            elif "part 2" in pr or (6 <= idx < 18 and len(q.get("options") or []) <= 4 and all(len(str(o)) <= 3 for o in (q.get("options") or []))):
                q["part"] = 2
                q_changed = True
        if q_changed:
            conn.execute("UPDATE exam_sets SET questions_json = ? WHERE id = ?", (json.dumps(qs, ensure_ascii=False), eid))
            changed += 1

    # 2. Enrich IELTS Writing Task 1 & Listening Maps with crisp chart_spec metadata
    w_rows = conn.execute(
        "SELECT id, title, content_json FROM exam_sets WHERE (exam_type='IELTS' AND lower(skill) IN ('writing','listening'))"
    ).fetchall()
    for eid, title, cjson in w_rows:
        try:
            cobj = json.loads(cjson or "{}")
        except Exception:
            continue
        t_low = title.lower()
        if cobj.get("chart_spec"):
            continue
        if "line graph" in t_low or "energy" in t_low:
            cobj["chart_spec"] = {
                "kind": "line",
                "title": "Electricity Generation Share (%)",
                "labels": ["2010", "2014", "2018", "2022", "2025"],
                "series": [
                    {"name": "Wind & Solar", "color": "#10B981", "values": [18, 28, 41, 52, 61]},
                    {"name": "Coal", "color": "#475569", "values": [44, 38, 29, 21, 14]},
                    {"name": "Natural Gas", "color": "#3B82F6", "values": [24, 22, 19, 17, 15]},
                ],
            }
        elif "bar chart" in t_low or "remote" in t_low:
            cobj["chart_spec"] = {
                "kind": "bar",
                "title": "Hybrid/Remote Work Share by Age Group (%)",
                "labels": ["18-24", "25-34", "35-44", "45-54", "55+"],
                "series": [
                    {"name": "2019", "color": "#94A3B8", "values": [12, 19, 17, 14, 9]},
                    {"name": "2025", "color": "#4F46E5", "values": [31, 54, 49, 38, 22]},
                ],
            }
        elif "map" in t_low or "garden" in t_low or "museum" in t_low:
            cobj["chart_spec"] = {
                "kind": "map",
                "title": title,
                "nodes": [
                    {"label": "West Gate (Lockers)", "x": 18, "y": 50, "color": "#4F46E5"},
                    {"label": "Main Entrance", "x": 50, "y": 82, "color": "#10B981"},
                    {"label": "Central Pavilion", "x": 50, "y": 46, "color": "#F59E0B"},
                    {"label": "Glass Conservatory", "x": 82, "y": 32, "color": "#06B6D4"},
                    {"label": "East Café", "x": 82, "y": 70, "color": "#EC4899"},
                ],
            }
        elif "mixed" in t_low or "tourism" in t_low or "pie" in t_low or "table" in t_low:
            cobj["chart_spec"] = {
                "kind": "bar",
                "title": title,
                "labels": ["2019", "2021", "2023", "2025"],
                "series": [
                    {"name": "Arrivals (M)", "color": "#0EA5E9", "values": [4.2, 2.1, 4.9, 6.3]},
                    {"name": "Avg Spend ($100)", "color": "#F59E0B", "values": [9.5, 11.2, 12.8, 14.1]},
                ],
            }
        if cobj.get("chart_spec"):
            conn.execute("UPDATE exam_sets SET content_json = ? WHERE id = ?", (json.dumps(cobj, ensure_ascii=False), eid))
            changed += 1
    conn.commit()
    return changed


async def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL;")
    pod_cnt = await harvest_rss_podcasts(conn)
    lrc_upd, lrc_tot = await sync_music_lrclib(conn)
    g_cnt, k_cnt = seed_guides_and_k12(conn)
    vis_cnt = enrich_exam_visuals(conn)
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.close()
    mb = round(DB_PATH.stat().st_size / (1024 * 1024), 2)
    print(f"DONE: podcasts_rss={pod_cnt}, music_lrclib={lrc_upd}/{lrc_tot}, study_guides={g_cnt}, k12_lessons={k_cnt}, exam_visuals={vis_cnt}, db_mb={mb}")


if __name__ == "__main__":
    asyncio.run(main())
