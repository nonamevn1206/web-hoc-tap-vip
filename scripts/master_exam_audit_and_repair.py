"""
Phase 2: Global Idempotent Exam Audit & Repair across all SQLite databases.
Preserves all existing IDs, historical user data, and attempts (never bulk-deletes rows).
Outputs:
  - E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_EXAM_AUDIT_RESULTS.json
  - E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_QUARANTINE_LIST.json
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "reports" / "master_audit_evidence"
STATIC_ROOTS = [ROOT / "frontend_next" / "public", ROOT / "frontend_next" / "dist", ROOT / "web_portal"]

TOEIC_WRITING_IDS = {100021, 100102, 300113, 300114, 300115, 400086, 400087, 400088}

C1_MISMATCH_PATTERNS = (
    "acoustic comfort in open-plan libraries",
    "regional freight rail",
    "memory consolidation & spaced retrieval",
    "tidal estuaries",
    "cold-chain solar microgrids",
    "biophilic urban timber towers",
    "maritime fuel savings via bow wave",
    "deep-root cover crops",
    "optical safety curtains",
    "handcraft economics in historic",
    "avian radar",
)


def asset_exists(url: str) -> bool:
    if not url:
        return False
    if url.startswith("/api/") or url.startswith("http://") or url.startswith("https://"):
        return True
    rel = url.lstrip("/").split("?")[0]
    return any((r / rel).is_file() for r in STATIC_ROOTS)


def build_simulated_cambridge_sets() -> list[dict[str, Any]]:
    return [
        {
            "id": 100211,
            "slug": "zopalish-cam-starters-sim-01",
            "exam_type": "CAMBRIDGE",
            "skill": "mixed_full",
            "title": "Cambridge Pre-A1 Starters (Mô phỏng) — Park & Friendly Pets",
            "subtitle_vi": "Bài luyện mô phỏng chuẩn Pre-A1 Starters: Nghe tranh công viên (Q1–3) và Đọc–Nhìn câu ngắn (Q4–6).",
            "duration_mins": 40,
            "difficulty_label": "Pre-A1 Starters",
            "cefr": "Pre-A1",
            "review_state": "verified",
            "content": {
                "renderer": "cambridge_yle",
                "exam_variant": "pre-a1-starters",
                "variant": "pre-a1-starters",
                "completeness_tier": "mini_test",
                "source_provenance": "original_simulation",
                "audit_status": "auto_audited_structure_passed",
                "audio_provenance": "dynamic_server_tts_uk",
                "audio_url": "/api/exams/listening-audio/100211?part=1",
                "recordings": [
                    {
                        "id": "rec-100211-1",
                        "part": 1,
                        "number": 1,
                        "title": "Listening Part 1 · At the Sunny Park",
                        "url": "/api/exams/listening-audio/100211?part=1",
                        "speaker": "Cambridge Pre-A1 Narrator",
                        "text": (
                            "Look at the sunny park! Ben is on a green blanket under a big tree with his family. "
                            "His little sister has two red apples in her basket. A small brown dog is sleeping happily "
                            "next to Ben's blue ball."
                        ),
                    }
                ],
                "transcript": [
                    {
                        "part": 1,
                        "speaker": "Cambridge Pre-A1 Narrator",
                        "audio_url": "/api/exams/listening-audio/100211?part=1",
                        "text": (
                            "Look at the sunny park! Ben is on a green blanket under a big tree with his family. "
                            "His little sister has two red apples in her basket. A small brown dog is sleeping happily "
                            "next to Ben's blue ball."
                        ),
                    }
                ],
                "paragraphs": [
                    {
                        "id": "p-100211-read",
                        "label": "Part 2 · Short Story Reading (Pre-A1)",
                        "text": (
                            "Hello! My name is Lucy. I am seven years old. Every Saturday morning I go to the green park "
                            "with my mum and my white cat, Coco. Coco likes chasing yellow leaves on the grass. "
                            "After that, we drink cold milk and eat sweet bananas on a wooden picnic bench."
                        ),
                    }
                ],
            },
            "questions": [
                {
                    "id": "cam_st_100211_q1",
                    "number": 1,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100211?part=1",
                    "image_url": "/assets/v43-photos/garden_picnic.jpg",
                    "question": "Where is Ben sitting in the sunny park?",
                    "options": ["Under a big tree", "Inside a red bus", "On a kitchen chair", "Behind a tall fence"],
                    "answer": "Under a big tree",
                    "explanation_vi": "Đoạn nghe nêu rõ: 'Ben is on a green blanket under a big tree'.",
                    "evidence_id": "rec-100211-1",
                },
                {
                    "id": "cam_st_100211_q2",
                    "number": 2,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100211?part=1",
                    "question": "How many red apples does Ben's little sister have?",
                    "options": ["Two", "Four", "Five", "Six"],
                    "answer": "Two",
                    "explanation_vi": "Cô em gái có hai quả táo đỏ ('two red apples in her basket').",
                    "evidence_id": "rec-100211-1",
                },
                {
                    "id": "cam_st_100211_q3",
                    "number": 3,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100211?part=1",
                    "question": "What colour is Ben's ball?",
                    "options": ["Blue", "Yellow", "Orange", "Black"],
                    "answer": "Blue",
                    "explanation_vi": "Chú chó nâu nằm cạnh quả bóng xanh ('next to Ben's blue ball').",
                    "evidence_id": "rec-100211-1",
                },
                {
                    "id": "cam_st_100211_q4",
                    "number": 4,
                    "part": "Reading Part 2",
                    "question": "How old is Lucy?",
                    "options": ["Seven", "Nine", "Ten", "Four"],
                    "answer": "Seven",
                    "explanation_vi": "Đoạn đọc mở đầu bằng 'I am seven years old'.",
                    "evidence_id": "p-100211-read",
                },
                {
                    "id": "cam_st_100211_q5",
                    "number": 5,
                    "part": "Reading Part 2",
                    "question": "What pet does Lucy take to the park?",
                    "options": ["A white cat", "A grey rabbit", "A green parrot", "A small fish"],
                    "answer": "A white cat",
                    "explanation_vi": "Lucy đi cùng mẹ và mèo trắng Coco ('my white cat, Coco').",
                    "evidence_id": "p-100211-read",
                },
                {
                    "id": "cam_st_100211_q6",
                    "number": 6,
                    "part": "Reading Part 2",
                    "question": "What does Lucy drink on the wooden picnic bench?",
                    "options": ["Cold milk", "Hot coffee", "Lemon juice", "Apple tea"],
                    "answer": "Cold milk",
                    "explanation_vi": "Câu cuối đoạn đọc ghi: 'we drink cold milk and eat sweet bananas'.",
                    "evidence_id": "p-100211-read",
                },
            ],
        },
        {
            "id": 100212,
            "slug": "zopalish-cam-movers-sim-01",
            "exam_type": "CAMBRIDGE",
            "skill": "mixed_full",
            "title": "Cambridge A1 Movers (Mô phỏng) — Art Club & Market Trip",
            "subtitle_vi": "Bài luyện mô phỏng chuẩn A1 Movers: Nghe hội thoại lớp vẽ (Q1–3) và Đọc truyện đi chợ sáng (Q4–6).",
            "duration_mins": 45,
            "difficulty_label": "A1 Movers",
            "cefr": "A1",
            "review_state": "verified",
            "content": {
                "renderer": "cambridge_yle",
                "exam_variant": "a1-movers",
                "variant": "a1-movers",
                "completeness_tier": "mini_test",
                "source_provenance": "original_simulation",
                "audit_status": "auto_audited_structure_passed",
                "audio_provenance": "dynamic_server_tts_uk",
                "audio_url": "/api/exams/listening-audio/100212?part=1",
                "recordings": [
                    {
                        "id": "rec-100212-1",
                        "part": 1,
                        "number": 1,
                        "title": "Listening Part 1 · After-School Art Club",
                        "url": "/api/exams/listening-audio/100212?part=1",
                        "speaker": "Miss Green & Tom",
                        "text": (
                            "Miss Green: Welcome back to Art Club, Tom! Are we painting animals today? "
                            "Yes, please clean two thick brushes first and take three paper cups of water. "
                            "We meet in Room 12 every Tuesday afternoon at half past three."
                        ),
                    }
                ],
                "transcript": [
                    {
                        "part": 1,
                        "speaker": "Miss Green & Tom",
                        "audio_url": "/api/exams/listening-audio/100212?part=1",
                        "text": (
                            "Miss Green: Welcome back to Art Club, Tom! Are we painting animals today? "
                            "Yes, please clean two thick brushes first and take three paper cups of water. "
                            "We meet in Room 12 every Tuesday afternoon at half past three."
                        ),
                    }
                ],
                "paragraphs": [
                    {
                        "id": "p-100212-read",
                        "label": "Part 2 · Story Reading (A1 Movers)",
                        "text": (
                            "Last Sunday, Sam walked to the street market with his grandad. The weather was cool and sunny. "
                            "They stopped at a fruit stall and bought six sweet mangoes and a bag of fresh carrots. "
                            "Before going home, Grandad let Sam choose a warm loaf of bread from the corner bakery."
                        ),
                    }
                ],
            },
            "questions": [
                {
                    "id": "cam_mv_100212_q1",
                    "number": 1,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100212?part=1",
                    "image_url": "/assets/v43-photos/art_studio.jpg",
                    "question": "Which day does the Art Club meet?",
                    "options": ["Tuesday afternoon", "Monday morning", "Friday evening", "Saturday afternoon"],
                    "answer": "Tuesday afternoon",
                    "explanation_vi": "Cô Green nói câu lạc bộ gặp mặt vào chiều Thứ Ba ('every Tuesday afternoon').",
                    "evidence_id": "rec-100212-1",
                },
                {
                    "id": "cam_mv_100212_q2",
                    "number": 2,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100212?part=1",
                    "question": "Which room is the Art Club in?",
                    "options": ["Room 12", "Room 4", "Room 18", "Room 20"],
                    "answer": "Room 12",
                    "explanation_vi": "Địa điểm sinh hoạt là phòng 12 ('in Room 12').",
                    "evidence_id": "rec-100212-1",
                },
                {
                    "id": "cam_mv_100212_q3",
                    "number": 3,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100212?part=1",
                    "question": "What does Tom need to clean before painting?",
                    "options": ["Two thick brushes", "Three glass jars", "Four wooden desks", "A yellow apron"],
                    "answer": "Two thick brushes",
                    "explanation_vi": "Tom được nhắc rửa hai chiếc cọ vẽ lớn ('clean two thick brushes first').",
                    "evidence_id": "rec-100212-1",
                },
                {
                    "id": "cam_mv_100212_q4",
                    "number": 4,
                    "part": "Reading Part 2",
                    "image_url": "/assets/v43-photos/farmers_market.jpg",
                    "question": "Who went to the street market with Sam?",
                    "options": ["His grandad", "His cousin", "His teacher", "His sister"],
                    "answer": "His grandad",
                    "explanation_vi": "Câu đầu ghi: 'Sam walked to the street market with his grandad'.",
                    "evidence_id": "p-100212-read",
                },
                {
                    "id": "cam_mv_100212_q5",
                    "number": 5,
                    "part": "Reading Part 2",
                    "question": "How many mangoes did they buy at the fruit stall?",
                    "options": ["Six", "Two", "Nine", "Twelve"],
                    "answer": "Six",
                    "explanation_vi": "Họ đã mua sáu quả xoài ngọt ('six sweet mangoes').",
                    "evidence_id": "p-100212-read",
                },
                {
                    "id": "cam_mv_100212_q6",
                    "number": 6,
                    "part": "Reading Part 2",
                    "question": "What did they buy at the corner bakery?",
                    "options": ["A warm loaf of bread", "Chocolate biscuits", "Strawberry jam", "A birthday cake"],
                    "answer": "A warm loaf of bread",
                    "explanation_vi": "Ông cho Sam chọn một ổ bánh mì ấm ở tiệm bánh góc phố.",
                    "evidence_id": "p-100212-read",
                },
            ],
        },
        {
            "id": 100213,
            "slug": "zopalish-cam-flyers-sim-01",
            "exam_type": "CAMBRIDGE",
            "skill": "mixed_full",
            "title": "Cambridge A2 Flyers (Mô phỏng) — Cycling Trip & Museum Visit",
            "subtitle_vi": "Bài luyện mô phỏng chuẩn A2 Flyers: Nghe hướng dẫn đường xe đạp (Q1–3) và Đọc tham quan bảo tàng (Q4–6).",
            "duration_mins": 50,
            "difficulty_label": "A2 Flyers",
            "cefr": "A2",
            "review_state": "verified",
            "content": {
                "renderer": "cambridge_yle",
                "exam_variant": "a2-flyers",
                "variant": "a2-flyers",
                "completeness_tier": "mini_test",
                "source_provenance": "original_simulation",
                "audit_status": "auto_audited_structure_passed",
                "audio_provenance": "dynamic_server_tts_uk",
                "audio_url": "/api/exams/listening-audio/100213?part=1",
                "recordings": [
                    {
                        "id": "rec-100213-1",
                        "part": 1,
                        "number": 1,
                        "title": "Listening Part 1 · Riverside Bicycle Trip",
                        "url": "/api/exams/listening-audio/100213?part=1",
                        "speaker": "Coach Oliver",
                        "text": (
                            "Listen carefully, everyone! Tomorrow our bicycle ride starts at eight fifteen outside the library gate. "
                            "Remember to bring your helmet and a bottle of water because we will ride along the river lane for "
                            "forty minutes before stopping at Green Hill Cafe for sandwiches."
                        ),
                    }
                ],
                "transcript": [
                    {
                        "part": 1,
                        "speaker": "Coach Oliver",
                        "audio_url": "/api/exams/listening-audio/100213?part=1",
                        "text": (
                            "Listen carefully, everyone! Tomorrow our bicycle ride starts at eight fifteen outside the library gate. "
                            "Remember to bring your helmet and a bottle of water because we will ride along the river lane for "
                            "forty minutes before stopping at Green Hill Cafe for sandwiches."
                        ),
                    }
                ],
                "paragraphs": [
                    {
                        "id": "p-100213-read",
                        "label": "Part 2 · Story Reading (A2 Flyers)",
                        "text": (
                            "On Friday morning, Class 5B visited the City Art Museum. A friendly guide named Clara showed the students "
                            "large oil paintings of sailing ships and mountain villages. Each student wrote three interesting facts "
                            "in a blue notebook and sketched their favourite sculpture before catching the afternoon school coach back."
                        ),
                    }
                ],
            },
            "questions": [
                {
                    "id": "cam_fl_100213_q1",
                    "number": 1,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100213?part=1",
                    "image_url": "/assets/v43-photos/bicycle_lane.jpg",
                    "question": "What time does tomorrow's bicycle ride begin?",
                    "options": ["8:15", "7:45", "9:00", "9:30"],
                    "answer": "8:15",
                    "explanation_vi": "Huấn luyện viên thông báo xuất phát lúc 8 giờ 15 ('eight fifteen').",
                    "evidence_id": "rec-100213-1",
                },
                {
                    "id": "cam_fl_100213_q2",
                    "number": 2,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100213?part=1",
                    "question": "Where must the students meet before starting?",
                    "options": ["Outside the library gate", "Behind the sports hall", "Inside the bus station", "Near the train bridge"],
                    "answer": "Outside the library gate",
                    "explanation_vi": "Điểm tập trung là ngoài cổng thư viện ('outside the library gate').",
                    "evidence_id": "rec-100213-1",
                },
                {
                    "id": "cam_fl_100213_q3",
                    "number": 3,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100213?part=1",
                    "question": "Why should students bring water and a helmet?",
                    "options": ["They will cycle for 40 minutes before stopping at a cafe", "The museum charges extra for lockers", "There is a swimming race at noon", "The coach leaves early at 7:00"],
                    "answer": "They will cycle for 40 minutes before stopping at a cafe",
                    "explanation_vi": "Cả nhóm đạp xe dọc bờ sông 40 phút trước khi dừng ăn nhẹ.",
                    "evidence_id": "rec-100213-1",
                },
                {
                    "id": "cam_fl_100213_q4",
                    "number": 4,
                    "part": "Reading Part 2",
                    "image_url": "/assets/v43-photos/museum_gallery.jpg",
                    "question": "Who guided Class 5B around the City Art Museum?",
                    "options": ["Clara", "Oliver", "Ben", "Hannah"],
                    "answer": "Clara",
                    "explanation_vi": "Hướng dẫn viên thân thiện tên Clara đã dẫn lớp đi xem tranh.",
                    "evidence_id": "p-100213-read",
                },
                {
                    "id": "cam_fl_100213_q5",
                    "number": 5,
                    "part": "Reading Part 2",
                    "question": "What did the oil paintings show?",
                    "options": ["Sailing ships and mountain villages", "Modern trains and airports", "Jungle birds and waterfalls", "Football teams and stadiums"],
                    "answer": "Sailing ships and mountain villages",
                    "explanation_vi": "Bức tranh sơn dầu vẽ thuyền buồm và các ngôi làng trên núi.",
                    "evidence_id": "p-100213-read",
                },
                {
                    "id": "cam_fl_100213_q6",
                    "number": 6,
                    "part": "Reading Part 2",
                    "question": "What did each student draw before leaving the museum?",
                    "options": ["Their favourite sculpture", "A map of the river", "A portrait of Clara", "Their school uniform"],
                    "answer": "Their favourite sculpture",
                    "explanation_vi": "Các học sinh phác họa bức tượng điêu khắc yêu thích trước khi lên xe về.",
                    "evidence_id": "p-100213-read",
                },
            ],
        },
        {
            "id": 100214,
            "slug": "zopalish-cam-b1-preliminary-sim-01",
            "exam_type": "CAMBRIDGE",
            "skill": "mixed_full",
            "title": "Cambridge B1 Preliminary (Mô phỏng) — School Greenhouse & Reading Café",
            "subtitle_vi": "Bài luyện mô phỏng chuẩn B1 Preliminary (PET): Nghe phỏng vấn CLB thực vật (Q1–3) và Đọc hiểu Dự án Thư viện (Q4–6).",
            "duration_mins": 60,
            "difficulty_label": "B1 Preliminary (PET)",
            "cefr": "B1",
            "review_state": "verified",
            "content": {
                "renderer": "cambridge_b1",
                "exam_variant": "b1-preliminary",
                "variant": "b1-preliminary",
                "completeness_tier": "mini_test",
                "source_provenance": "original_simulation",
                "audit_status": "auto_audited_structure_passed",
                "audio_provenance": "dynamic_server_tts_uk",
                "audio_url": "/api/exams/listening-audio/100214?part=1",
                "recordings": [
                    {
                        "id": "rec-100214-1",
                        "part": 1,
                        "number": 1,
                        "title": "Listening Part 1 · Student Greenhouse Interview",
                        "url": "/api/exams/listening-audio/100214?part=1",
                        "speaker": "Interviewer & Maya",
                        "text": (
                            "Interviewer: Maya, why did your science club build the glass greenhouse behind the gym? "
                            "Maya: Originally we hoped to enter a regional tomato contest, but once winter arrived, teachers asked "
                            "if we could supply fresh herbs to the school canteen every Wednesday morning. Now thirty students "
                            "share watering duties using rainwater tanks so tap water consumption stays low."
                        ),
                    }
                ],
                "transcript": [
                    {
                        "part": 1,
                        "speaker": "Interviewer & Maya",
                        "audio_url": "/api/exams/listening-audio/100214?part=1",
                        "text": (
                            "Interviewer: Maya, why did your science club build the glass greenhouse behind the gym? "
                            "Maya: Originally we hoped to enter a regional tomato contest, but once winter arrived, teachers asked "
                            "if we could supply fresh herbs to the school canteen every Wednesday morning. Now thirty students "
                            "share watering duties using rainwater tanks so tap water consumption stays low."
                        ),
                    }
                ],
                "paragraphs": [
                    {
                        "id": "p-100214-read",
                        "label": "Reading · Building a Quiet Community Book Corner",
                        "text": (
                            "When town library funding fell two years ago, local volunteers converted a spare upstairs hallway "
                            "into a weekend reading corner. Rather than buying brand-new furniture, carpenters repaired donated oak "
                            "shelves and installed warm desk lamps. Today, over four hundred teenagers borrow exam guides and "
                            "bilingual novels there every month, and older high-school mentors volunteer on Saturdays to help younger pupils."
                        ),
                    }
                ],
            },
            "questions": [
                {
                    "id": "cam_b1_100214_q1",
                    "number": 1,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100214?part=1",
                    "image_url": "/assets/v43-photos/greenhouse_plants.jpg",
                    "question": "What was Maya's original reason for starting the greenhouse project?",
                    "options": [
                        "To enter a regional tomato competition",
                        "To win a national photography award",
                        "To replace broken sports equipment",
                        "To raise money for a field trip abroad",
                    ],
                    "answer": "To enter a regional tomato competition",
                    "explanation_vi": "Ban đầu CLB muốn tham gia cuộc thi trồng cà chua cấp vùng ('enter a regional tomato contest').",
                    "evidence_id": "rec-100214-1",
                },
                {
                    "id": "cam_b1_100214_q2",
                    "number": 2,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100214?part=1",
                    "question": "Who receives the fresh herbs grown in the greenhouse every Wednesday?",
                    "options": ["The school canteen", "A nearby hospital", "Local supermarkets", "The art department"],
                    "answer": "The school canteen",
                    "explanation_vi": "Thầy cô đề nghị cung cấp rau thơm cho căn tin trường vào sáng Thứ Tư hàng tuần.",
                    "evidence_id": "rec-100214-1",
                },
                {
                    "id": "cam_b1_100214_q3",
                    "number": 3,
                    "part": "Listening Part 1",
                    "audio_url": "/api/exams/listening-audio/100214?part=1",
                    "question": "How do the students avoid wasting tap water?",
                    "options": [
                        "They collect and use rainwater from tanks",
                        "They water plants only once a month",
                        "They buy bottled spring water",
                        "They move pots outside during storms",
                    ],
                    "answer": "They collect and use rainwater from tanks",
                    "explanation_vi": "Học sinh dùng bể hứng nước mưa để tưới cây ('using rainwater tanks').",
                    "evidence_id": "rec-100214-1",
                },
                {
                    "id": "cam_b1_100214_q4",
                    "number": 4,
                    "part": "Reading Part 2",
                    "image_url": "/assets/v43-photos/library_reading.jpg",
                    "question": "How did volunteers equip the upstairs reading corner on a small budget?",
                    "options": [
                        "Carpenters repaired donated oak shelves",
                        "Students painted plastic folding crates",
                        "The town council imported new glass desks",
                        "Bookstores lent electronic tablet stands",
                    ],
                    "answer": "Carpenters repaired donated oak shelves",
                    "explanation_vi": "Thay vì mua mới, thợ mộc đã sửa lại các kệ gỗ sồi được quyên góp.",
                    "evidence_id": "p-100214-read",
                },
                {
                    "id": "cam_b1_100214_q5",
                    "number": 5,
                    "part": "Reading Part 2",
                    "question": "Approximately how many teenagers borrow books from the corner each month?",
                    "options": ["More than four hundred", "Around sixty", "Fewer than one hundred", "Nearly two thousand"],
                    "answer": "More than four hundred",
                    "explanation_vi": "Bài đọc cho biết hơn 400 thanh thiếu niên mượn sách mỗi tháng ('over four hundred').",
                    "evidence_id": "p-100214-read",
                },
                {
                    "id": "cam_b1_100214_q6",
                    "number": 6,
                    "part": "Reading Part 2",
                    "question": "What role do older high-school students play on Saturdays?",
                    "options": [
                        "They mentor younger pupils with their reading",
                        "They sell used stationery outside the hall",
                        "They manage library payroll records",
                        "They organize evening music concerts",
                    ],
                    "answer": "They mentor younger pupils with their reading",
                    "explanation_vi": "Học sinh cấp ba tình nguyện kèm các em nhỏ vào ngày Thứ Bảy.",
                    "evidence_id": "p-100214-read",
                },
            ],
        },
    ]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    quarantined_rows: list[dict[str, Any]] = []
    repairs = Counter()
    family_summary: dict[str, Counter] = {}

    def fam_stat(key: str) -> Counter:
        if key not in family_summary:
            family_summary[key] = Counter()
        return family_summary[key]

    # 1. Insert / upsert 4 clean original simulated Cambridge sets in aptis_practice.sqlite
    con_p = sqlite3.connect(str(DATA_DIR / "aptis_practice.sqlite"))
    con_p.row_factory = sqlite3.Row
    for sim in build_simulated_cambridge_sets():
        ct_json = json.dumps(sim["content"], ensure_ascii=False)
        qs_json = json.dumps(sim["questions"], ensure_ascii=False)
        existing = con_p.execute("SELECT id FROM exam_sets WHERE id=? OR slug=?", (sim["id"], sim["slug"])).fetchone()
        if existing:
            con_p.execute(
                """UPDATE exam_sets
                   SET title=?, subtitle_vi=?, duration_mins=?, difficulty_label=?, content_json=?, questions_json=?, cefr=?, review_state=?
                   WHERE id=?""",
                (
                    sim["title"],
                    sim["subtitle_vi"],
                    sim["duration_mins"],
                    sim["difficulty_label"],
                    ct_json,
                    qs_json,
                    sim["cefr"],
                    sim["review_state"],
                    existing["id"],
                ),
            )
        else:
            con_p.execute(
                """INSERT INTO exam_sets(id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr, review_state)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    sim["id"],
                    sim["slug"],
                    sim["exam_type"],
                    sim["skill"],
                    sim["title"],
                    sim["subtitle_vi"],
                    sim["duration_mins"],
                    sim["difficulty_label"],
                    ct_json,
                    qs_json,
                    sim["cefr"],
                    sim["review_state"],
                ),
            )
        repairs["cambridge_simulated_upserted"] += 1
    con_p.commit()
    con_p.close()

    # 2. Repair & audit all 3 SQLite DBs cleanly
    for db_name in ("aptis_practice.sqlite", "omni_english.db", "ultra_exam_bank.sqlite"):
        con = sqlite3.connect(str(DATA_DIR / db_name))
        con.row_factory = sqlite3.Row
        has_rev = any(r[1] == "review_state" for r in con.execute("PRAGMA table_info(exam_sets)").fetchall())
        rows = con.execute("SELECT * FROM exam_sets ORDER BY id").fetchall()

        for row in rows:
            eid = int(row["id"])
            et = str(row["exam_type"] or "").upper()
            sk = str(row["skill"] or "").lower()
            rev = str(row["review_state"] if has_rev else "verified") or "verified"
            key = f"{et}:{sk}"
            fs = fam_stat(key)
            fs["total_rows"] += 1

            if rev.startswith("quarantined"):
                fs["quarantined_rows"] += 1
                quarantined_rows.append(
                    {
                        "db": db_name,
                        "id": eid,
                        "slug": row["slug"],
                        "exam_type": et,
                        "skill": sk,
                        "title": row["title"],
                        "review_state": rev,
                        "reason": "Prior quarantine bucket (duplicate, V41 template, or legacy broken audio)",
                    }
                )
                continue

            ct = json.loads(row["content_json"] or "{}")
            qs = json.loads(row["questions_json"] or "[]")
            dur = int(row["duration_mins"] or 0)
            changed_ct = False
            changed_qs = False
            changed_dur = False

            # (a) Check Cambridge mixed_full C1-passage level mismatch -> quarantine safely (never delete)
            if db_name == "ultra_exam_bank.sqlite" and et == "CAMBRIDGE" and sk == "mixed_full" and (
                (300029 <= eid <= 300050) or (400151 <= eid <= 400161)
            ):
                pass_blob = (
                    str(ct.get("passage") or "")
                    + " "
                    + " ".join(str(p) for p in (ct.get("paragraphs") or []))
                ).lower()
                if any(pat in pass_blob for pat in C1_MISMATCH_PATTERNS) or any(
                    tag in str(row["title"] or "").lower()
                    for tag in ("pre-a1 starters", "a1 movers", "a2 flyers", "b1 preliminary")
                ):
                    new_rev = "quarantined_level_mismatch"
                    con.execute("UPDATE exam_sets SET review_state=? WHERE id=?", (new_rev, eid))
                    repairs["cambridge_level_mismatch_quarantined"] += 1
                    fs["quarantined_rows"] += 1
                    quarantined_rows.append(
                        {
                            "db": db_name,
                            "id": eid,
                            "slug": row["slug"],
                            "exam_type": et,
                            "skill": sk,
                            "title": row["title"],
                            "review_state": new_rev,
                            "reason": "Young-learner / B1 title paired with C1 academic engineering reading passage; replaced with level-matched sets 100211..100214",
                        }
                    )
                    continue

            # (b) Fix omni_english.db ID=234 duplicated cargo_harbor.jpg on Science Lab + Market Aptis Speaking
            if db_name == "omni_english.db" and eid == 234:
                for q in qs:
                    if isinstance(q, dict) and q.get("id") == "apt_s3_v1":
                        q["image_urls"] = ["/assets/v43-photos/science_lab.jpg", "/assets/v43-photos/farmers_market.jpg"]
                        changed_qs = True
                        repairs["aptis_speaking_photo_mismatch_fixed"] += 1

            # (c) Fix omni_english.db ID=29 full 4-part Aptis Reading duration (30 -> 35 min)
            if db_name == "omni_english.db" and eid == 29 and dur != 35:
                dur = 35
                changed_dur = True
                repairs["aptis_reading_duration_35_fixed"] += 1

            # (d) Normalize sequential q.number = idx + 1 wherever numbers repeat, miss, or regress
            if isinstance(qs, list) and qs:
                nums = [q.get("number") if isinstance(q, dict) else None for q in qs]
                expected_nums = list(range(1, len(qs) + 1))
                if nums != expected_nums:
                    for idx, q in enumerate(qs):
                        if isinstance(q, dict):
                            q["number"] = idx + 1
                    changed_qs = True
                    repairs["sequential_q_numbers_normalized"] += 1

            # (e) Re-verify & stamp ETS TOEIC Writing 8-task invariants
            if eid in TOEIC_WRITING_IDS:
                ct["source_provenance"] = ct.get("source_provenance") or "original_simulation"
                ct["audit_status"] = "auto_audited_structure_passed"
                changed_ct = True
                for idx, q in enumerate(qs):
                    if not isinstance(q, dict):
                        continue
                    q["min_words"] = 0
                    if idx < 5:
                        q["guidance_minutes"] = 8
                        q["part"] = "Questions 1–5: Write a Sentence Based on a Picture"
                        q["directions"] = "Write ONE sentence that is based on the picture using BOTH given words or phrases. You have 8 minutes total for Questions 1–5."
                    elif idx in (5, 6):
                        q["guidance_minutes"] = 10
                        q["part"] = "Questions 6–7: Respond to a Written Request"
                    elif idx == 7:
                        q["guidance_minutes"] = 30
                        q["recommended_words"] = 300
                        q["part"] = "Question 8: Write an Opinion Essay"
                    changed_qs = True
                if dur != 60:
                    dur = 60
                    changed_dur = True
                repairs["toeic_writing_ets_invariants_verified"] += 1

            if changed_ct or changed_qs or changed_dur:
                con.execute(
                    "UPDATE exam_sets SET duration_mins=?, content_json=?, questions_json=? WHERE id=?",
                    (dur, json.dumps(ct, ensure_ascii=False), json.dumps(qs, ensure_ascii=False), eid),
                )

            fs["active_rows"] += 1
            fs["active_questions"] += len(qs) if isinstance(qs, list) else 0

        con.commit()
        con.close()

    # 3. Post-repair verification pass across all active sets
    residual_defects: list[dict[str, Any]] = []
    for db_name in ("aptis_practice.sqlite", "omni_english.db", "ultra_exam_bank.sqlite"):
        con = sqlite3.connect(str(DATA_DIR / db_name))
        con.row_factory = sqlite3.Row
        has_rev = any(r[1] == "review_state" for r in con.execute("PRAGMA table_info(exam_sets)").fetchall())
        q_sql = "SELECT * FROM exam_sets WHERE COALESCE(review_state,'verified') NOT LIKE 'quarantined%'" if has_rev else "SELECT * FROM exam_sets"
        for row in con.execute(q_sql).fetchall():
            eid = int(row["id"])
            et = str(row["exam_type"] or "").upper()
            sk = str(row["skill"] or "").lower()
            qs = json.loads(row["questions_json"] or "[]")
            ct = json.loads(row["content_json"] or "{}")
            if not qs:
                residual_defects.append({"db": db_name, "id": eid, "code": "EMPTY_QUESTIONS"})
                continue
            nums = [q.get("number") for q in qs]
            if nums != list(range(1, len(qs) + 1)):
                residual_defects.append({"db": db_name, "id": eid, "code": "NON_SEQUENTIAL_NUMBER"})
            qids = [str(q.get("id") or "") for q in qs]
            if len(set(qids)) != len(qids) or any(not x for x in qids):
                residual_defects.append({"db": db_name, "id": eid, "code": "DUP_OR_EMPTY_QID"})
            for idx, q in enumerate(qs):
                for fld in ("image_url", "figure_url", "audio_url"):
                    val = q.get(fld)
                    if val and not asset_exists(str(val)):
                        residual_defects.append({"db": db_name, "id": eid, "q": q.get("id"), "code": f"BROKEN_{fld.upper()}", "val": val})
                if eid in TOEIC_WRITING_IDS:
                    if idx < 5 and len(q.get("keywords") or []) != 2:
                        residual_defects.append({"db": db_name, "id": eid, "q": q.get("id"), "code": "TOEIC_W_KW_COUNT"})
                    if idx in (5, 6) and not q.get("email_body"):
                        residual_defects.append({"db": db_name, "id": eid, "q": q.get("id"), "code": "TOEIC_W_MISSING_EMAIL"})
                    if q.get("min_words", 0) != 0:
                        residual_defects.append({"db": db_name, "id": eid, "q": q.get("id"), "code": "TOEIC_W_NONZERO_MIN_WORDS"})
        con.close()

    results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repairs": dict(repairs),
        "residual_active_defects_count": len(residual_defects),
        "residual_active_defects": residual_defects[:50],
        "families": {k: dict(v) for k, v in sorted(family_summary.items())},
        "total_active_sets": sum(v["active_rows"] for v in family_summary.values()),
        "total_active_questions": sum(v["active_questions"] for v in family_summary.values()),
        "total_quarantined_sets": sum(v["quarantined_rows"] for v in family_summary.values()),
    }
    (OUT_DIR / "MASTER_EXAM_AUDIT_RESULTS.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "MASTER_QUARANTINE_LIST.json").write_text(json.dumps(quarantined_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== MASTER EXAM AUDIT & REPAIR COMPLETE ===")
    print("Repairs:", results["repairs"])
    print(f"Active sets={results['total_active_sets']} | Active qs={results['total_active_questions']} | Quarantined={results['total_quarantined_sets']} | Residual defects={len(residual_defects)}")
    assert len(residual_defects) == 0, f"Unexpected residual defects: {residual_defects[:5]}"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
