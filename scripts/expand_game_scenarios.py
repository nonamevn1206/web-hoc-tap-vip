"""Expand v5_english_life_scenarios in data/ultra_curriculum.sqlite to cover all 7 required English Life settings.

Settings covered:
1. Café (london_cafe)
2. Airport (airport_checkin)
3. Hotel (hotel_concierge)
4. University (campus_seminar)
5. School (school_classroom)
6. Shops (covent_shops)
7. Workplace (workplace_standup)

Uses sqlite3 timeout=30.0 and modifies ONLY v5_english_life_scenarios.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ultra_curriculum.sqlite"


NEW_OR_UPDATED_SCENARIOS = [
    {
        "slug": "school_classroom",
        "title": "School Science Club & Library — Đăng Ký CLB & Mượn Sách",
        "cefr": "A1",
        "setting": "School — Oakridge Secondary Library & Homeroom",
        "npc_name": "Ms. Clara",
        "art_asset": "/assets/v43-photos/school_classroom.png",
        "start_node": "welcome",
        "nodes": {
            "welcome": {
                "speaker": "Ms. Clara",
                "line_en": "Good afternoon! Welcome to the School Library and Science Club desk. How can I help you today?",
                "line_vi": "Chào buổi chiều! Chào mừng em đến bàn Thư viện & CLB Khoa học của trường. Cô có thể giúp gì cho em?",
                "choices": [
                    {
                        "text_en": "Hello Ms. Clara! Could I borrow this science workbook and join the coding club?",
                        "tone": "Polite & Enthusiastic",
                        "score": 35,
                        "feedback_vi": "Rất lễ phép và rõ ràng! Dùng 'Could I borrow...' khi hỏi mượn sách ở trường rất tự nhiên.",
                        "next": "club_schedule",
                    },
                    {
                        "text_en": "Hi! I want that book. Give me the form.",
                        "tone": "Too Direct",
                        "score": 10,
                        "feedback_vi": "Với thầy cô ở trường, nên dùng 'Could I...' hoặc 'May I...' thay vì câu mệnh lệnh 'Give me...'.",
                        "next": "club_schedule",
                    },
                    {
                        "text_en": "Excuse me, could you tell me when the School Science Club meets each week?",
                        "tone": "Curious & Respectful",
                        "score": 30,
                        "feedback_vi": "Câu hỏi gián tiếp 'Could you tell me when...' rất lịch sự và chuẩn ngữ pháp.",
                        "next": "club_schedule",
                    },
                ],
            },
            "club_schedule": {
                "speaker": "Ms. Clara",
                "line_en": "Of course! The club meets every Thursday at 3:30 PM in Room 204. Do you have your student ID card with you?",
                "line_vi": "Được chứ! CLB sinh hoạt vào mỗi thứ Năm lúc 15:30 tại phòng 204. Em có mang thẻ học sinh theo không?",
                "choices": [
                    {
                        "text_en": "Yes, here is my student card. How long may I keep the workbook?",
                        "tone": "Prepared & Polite",
                        "score": 35,
                        "feedback_vi": "Tuyệt vời! 'Here is...' và 'How long may I keep...' là mẫu câu chuẩn khi làm thủ tục mượn sách.",
                        "next": "return_policy",
                    },
                    {
                        "text_en": "I forgot my card in my locker, sorry! Can I bring it tomorrow morning?",
                        "tone": "Honest & Apologetic",
                        "score": 25,
                        "feedback_vi": "Thành thật xin lỗi và đề xuất giải pháp rõ ràng ('Can I bring it tomorrow?').",
                        "next": "return_policy",
                    },
                ],
            },
            "return_policy": {
                "speaker": "Ms. Clara",
                "line_en": "You can borrow it for two weeks, and feel free to renew it online. See you on Thursday!",
                "line_vi": "Em có thể mượn trong hai tuần và gia hạn trực tuyến nhé. Hẹn gặp em vào thứ Năm!",
                "choices": [
                    {
                        "text_en": "Thank you so much, Ms. Clara! Have a great afternoon!",
                        "tone": "Warm & Respectful",
                        "score": 30,
                        "feedback_vi": "Lời cảm ơn và chúc buổi chiều rất lịch sự, kết thúc hội thoại tự nhiên.",
                        "next": "END",
                    },
                    {
                        "text_en": "Okay, thanks. Bye.",
                        "tone": "Casual",
                        "score": 15,
                        "feedback_vi": "Đúng nghĩa nhưng hơi ngắn gọn khi nói với giáo viên.",
                        "next": "END",
                    },
                ],
            },
        },
    },
    {
        "slug": "covent_shops",
        "title": "Shops & Market — Mua Sắm, Hỏi Size & Đổi Trả Hàng",
        "cefr": "A2",
        "setting": "Shops — Covent Garden Bookshop & Bakery",
        "npc_name": "Shopkeeper Oliver",
        "art_asset": "/assets/v43-photos/bookstore_aisle.jpg",
        "start_node": "enter_shop",
        "nodes": {
            "enter_shop": {
                "speaker": "Shopkeeper Oliver",
                "line_en": "Welcome in! Are you looking for anything special today, or just browsing?",
                "line_vi": "Chào mừng quý khách! Bạn đang tìm món đồ cụ thể nào hôm nay hay chỉ đang xem qua?",
                "choices": [
                    {
                        "text_en": "I'm looking for a gift notebook and a tote bag. Do you have any in navy blue?",
                        "tone": "Natural & Clear",
                        "score": 35,
                        "feedback_vi": "Rất tự nhiên! Cụm 'I'm looking for...' và 'Do you have any in...?' chuẩn giao tiếp mua sắm.",
                        "next": "check_price",
                    },
                    {
                        "text_en": "I'm just browsing for now, thank you! I'll let you know if I need help.",
                        "tone": "Polite Shopper",
                        "score": 30,
                        "feedback_vi": "Mẫu câu cực hay khi bạn muốn tự xem đồ mà vẫn lịch sự với nhân viên.",
                        "next": "check_price",
                    },
                    {
                        "text_en": "Show me cheap things quickly.",
                        "tone": "Rude",
                        "score": 5,
                        "feedback_vi": "Hỏi thẳng 'cheap things quickly' nghe thiếu lịch sự; nên hỏi 'Could you show me items under £20?'",
                        "next": "check_price",
                    },
                ],
            },
            "check_price": {
                "speaker": "Shopkeeper Oliver",
                "line_en": "We do! This linen notebook is £12, and if you buy two items today there's a 15% student discount.",
                "line_vi": "Chúng tôi có ạ! Cuốn sổ vải lanh này giá £12, và nếu mua 2 món hôm nay sẽ được giảm 15% cho học sinh/sinh viên.",
                "choices": [
                    {
                        "text_en": "That sounds great! Could I also check your exchange policy in case my friend wants another color?",
                        "tone": "Smart & Polite",
                        "score": 35,
                        "feedback_vi": "Xuất sắc! Hỏi chính sách đổi hàng bằng 'Could I also check your exchange policy...' rất chuyên nghiệp.",
                        "next": "checkout",
                    },
                    {
                        "text_en": "Nice! Can I pay by contactless card or cash?",
                        "tone": "Friendly & Practical",
                        "score": 30,
                        "feedback_vi": "Câu hỏi thanh toán chuẩn bản xứ ('pay by contactless card').",
                        "next": "checkout",
                    },
                ],
            },
            "checkout": {
                "speaker": "Shopkeeper Oliver",
                "line_en": "Card or cash both work, and you can exchange within 14 days with the receipt. Would you like a gift bag?",
                "line_vi": "Thẻ hay tiền mặt đều được ạ, và bạn có thể đổi trong 14 ngày nếu giữ hóa đơn. Bạn có cần túi quà không?",
                "choices": [
                    {
                        "text_en": "Yes, a paper gift bag would be lovely. Thank you very much!",
                        "tone": "Gracious",
                        "score": 30,
                        "feedback_vi": "Hoàn hảo! Dùng 'would be lovely' rất lịch thiệp theo phong cách Anh.",
                        "next": "END",
                    },
                    {
                        "text_en": "No thanks, I brought my own reusable bag!",
                        "tone": "Eco-Friendly & Polite",
                        "score": 35,
                        "feedback_vi": "Tuyệt vời! Từ chối lịch sự kèm lý do bảo vệ môi trường rất tự nhiên.",
                        "next": "END",
                    },
                ],
            },
        },
    },
    {
        "slug": "workplace_standup",
        "title": "Tech Workplace — Họp Nhóm Sáng & Báo Cáo Tiến Độ Khách Hàng",
        "cefr": "B2",
        "setting": "Workplace — Canary Wharf Product Studio",
        "npc_name": "Manager Hannah",
        "art_asset": "/assets/v43-photos/office_meeting.jpg",
        "start_node": "standup",
        "nodes": {
            "standup": {
                "speaker": "Manager Hannah",
                "line_en": "Morning everyone! Let's do a quick standup before the client call. How is the dashboard prototype looking?",
                "line_vi": "Chào buổi sáng cả nhóm! Mình họp nhanh trước cuộc gọi với khách hàng nhé. Bản mẫu dashboard tiến triển thế nào rồi?",
                "choices": [
                    {
                        "text_en": "Morning Hannah! We've completed the core layout, and I'm finalizing the export filter before noon.",
                        "tone": "Clear & Proactive",
                        "score": 35,
                        "feedback_vi": "Chuẩn phong cách công sở quốc tế: báo cáo ngắn gọn việc đã xong và đầu việc sắp hoàn thành.",
                        "next": "blocker",
                    },
                    {
                        "text_en": "We hit a small API latency bottleneck yesterday, so could we align with backend for 10 minutes after this?",
                        "tone": "Transparent & Solution-Oriented",
                        "score": 35,
                        "feedback_vi": "Tuyệt vời! Nêu rõ vướng mắc kỹ thuật kèm đề xuất giải pháp ngắn gọn.",
                        "next": "blocker",
                    },
                    {
                        "text_en": "Not done yet. Too much work.",
                        "tone": "Unprofessional",
                        "score": 5,
                        "feedback_vi": "Trong môi trường Workplace, không nên trả lời cụt lủn; hãy nêu tiến độ cụ thể và thời gian dự kiến.",
                        "next": "blocker",
                    },
                ],
            },
            "blocker": {
                "speaker": "Manager Hannah",
                "line_en": "Good catch. The client asked whether we can ship analytics charts this Friday. What's your realistic estimate?",
                "line_vi": "Nắm bắt tốt đấy. Khách hàng hỏi liệu thứ Sáu này mình có kịp ra mắt biểu đồ phân tích không. Ước lượng thực tế của bạn thế nào?",
                "choices": [
                    {
                        "text_en": "If we prioritize the summary metrics first and defer custom CSV themes to Monday, Friday is achievable.",
                        "tone": "Diplomatic & Realistic",
                        "score": 35,
                        "feedback_vi": "Rất bản lĩnh! Đàm phán phạm vi công việc ('prioritize... and defer...') giúp giữ đúng cam kết.",
                        "next": "wrapup",
                    },
                    {
                        "text_en": "Sure, no problem at all—I'll stay up all night if needed.",
                        "tone": "Overpromising",
                        "score": 15,
                        "feedback_vi": "Hứa quá sức dễ gây rủi ro chất lượng; nên đưa ra mốc thực tế dựa trên phạm vi ưu tiên.",
                        "next": "wrapup",
                    },
                ],
            },
            "wrapup": {
                "speaker": "Manager Hannah",
                "line_en": "That makes complete sense. Please send me the staging link by 3 PM so I can review it before the client demo.",
                "line_vi": "Rất hợp lý. Bạn gửi giúp mình link kiểm thử trước 15:00 để mình xem trước buổi demo khách hàng nhé.",
                "choices": [
                    {
                        "text_en": "Will do! I'll drop the staging link and release notes in Slack before 3 PM.",
                        "tone": "Reliable & Crisp",
                        "score": 35,
                        "feedback_vi": "Chốt đầu việc rõ ràng ('Will do! I'll drop...') đúng chuẩn giao tiếp Workplace hiện đại.",
                        "next": "END",
                    },
                    {
                        "text_en": "Okay, I'll try to send it when I'm free.",
                        "tone": "Vague",
                        "score": 15,
                        "feedback_vi": "Nên xác nhận rõ mốc thời gian 'before 3 PM' thay vì nói chung chung 'when I'm free'.",
                        "next": "END",
                    },
                ],
            },
        },
    },
]

# Also upgrade art_asset & setting labels on existing 4 rows cleanly so all 7 settings have crisp verified art & setting tags
EXISTING_ART_FIXES = {
    "london_cafe": ("Café — Bloomsbury Coffee Roaster", "/assets/v43-photos/cafe_dining.jpg"),
    "airport_checkin": ("Airport — Heathrow Terminal 5 Check-in", "/assets/v43-photos/airport_terminal.jpg"),
    "hotel_concierge": ("Hotel — Riverside Boutique Front Desk", "/assets/v43-photos/hotel_lobby.jpg"),
    "campus_seminar": ("University — Oxford Study Commons Seminar", "/assets/v43-photos/lecture_hall.jpg"),
}


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    try:
        conn.execute("PRAGMA busy_timeout=30000;")
        conn.execute("PRAGMA journal_mode=WAL;")

        # Ensure table exists (matches existing schema)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS v5_english_life_scenarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                cefr TEXT NOT NULL,
                setting TEXT NOT NULL,
                npc_name TEXT NOT NULL,
                art_asset TEXT NOT NULL,
                start_node TEXT NOT NULL,
                nodes_json TEXT NOT NULL
            )
            """
        )

        for slug, (setting, art_asset) in EXISTING_ART_FIXES.items():
            conn.execute(
                "UPDATE v5_english_life_scenarios SET setting = ?, art_asset = ? WHERE slug = ?",
                (setting, art_asset, slug),
            )

        for sc in NEW_OR_UPDATED_SCENARIOS:
            nodes_str = json.dumps(sc["nodes"], ensure_ascii=False)
            existing = conn.execute(
                "SELECT id FROM v5_english_life_scenarios WHERE slug = ?",
                (sc["slug"],),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE v5_english_life_scenarios
                    SET title = ?, cefr = ?, setting = ?, npc_name = ?, art_asset = ?, start_node = ?, nodes_json = ?
                    WHERE slug = ?
                    """,
                    (
                        sc["title"],
                        sc["cefr"],
                        sc["setting"],
                        sc["npc_name"],
                        sc["art_asset"],
                        sc["start_node"],
                        nodes_str,
                        sc["slug"],
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO v5_english_life_scenarios
                    (slug, title, cefr, setting, npc_name, art_asset, start_node, nodes_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sc["slug"],
                        sc["title"],
                        sc["cefr"],
                        sc["setting"],
                        sc["npc_name"],
                        sc["art_asset"],
                        sc["start_node"],
                        nodes_str,
                    ),
                )

        conn.commit()
        rows = conn.execute(
            "SELECT id, slug, cefr, setting, art_asset FROM v5_english_life_scenarios ORDER BY id ASC"
        ).fetchall()
        print(f"TOTAL_SCENARIOS={len(rows)}")
        for r in rows:
            print(r)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
