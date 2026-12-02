"""
OmniEnglish AI V9.0 — Immersion Curriculum Harvester & Segment Chunker.
1. Chunks overly long video_segments (> 6.5s) into crisp 3-6s shadowing/dictation segments.
2. Seeds 84 bilingual graded storybooks (A1-C2, 3 chapters each).
3. Seeds 105 multi-turn TOM & ANNA bilingual podcast episodes (US/UK dual-host).
4. Seeds 36 interactive media_reels (18 Reels + 18 Songs with verified YouTube IDs & gap-fill lines).
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"


# ---------------------------------------------------------------------------
# 1. VIDEO SEGMENT CHUNKER (3-6s crisp segments)
# ---------------------------------------------------------------------------
def _split_text_into_chunks(text: str, n_chunks: int) -> list[str]:
    words = text.split()
    if n_chunks <= 1 or len(words) <= 6:
        return [text.strip()]
    total_chars = len(text)
    target_len = total_chars / n_chunks
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for idx, w in enumerate(words):
        cur.append(w)
        cur_len += len(w) + 1
        remaining_words = len(words) - (idx + 1)
        remaining_slots = n_chunks - len(chunks) - 1
        if remaining_slots <= 0:
            continue
        is_punct = w.endswith((",", ".", "!", "?", ";", ":", "—"))
        is_conj = w.lower() in ("and", "but", "so", "because", "which", "that", "when", "while", "where", "if")
        if remaining_words >= remaining_slots * 3:
            if (cur_len >= target_len * 0.78 and (is_punct or is_conj)) or cur_len >= target_len * 1.15:
                chunks.append(" ".join(cur).strip())
                cur = []
                cur_len = 0
    if cur:
        chunks.append(" ".join(cur).strip())
    return [c for c in chunks if c]


def chunk_long_video_segments(conn: sqlite3.Connection) -> tuple[int, int]:
    """Split video_segments with duration_sec > 6.5 into 3-6 second chunks."""
    ref_ids = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT video_ref_id FROM video_segments WHERE duration_sec > 6.5"
        ).fetchall()
    ]
    if not ref_ids:
        total_segs = int(conn.execute("SELECT COUNT(*) FROM video_segments").fetchone()[0])
        return 0, total_segs

    chunked_videos = 0
    for ref_id in ref_ids:
        rows = conn.execute(
            "SELECT idx, start_sec, duration_sec, text, cefr FROM video_segments WHERE video_ref_id = ? ORDER BY idx ASC",
            (ref_id,),
        ).fetchall()
        new_rows: list[tuple[int, int, float, float, str, str]] = []
        new_idx = 0
        changed = False
        for _, start_sec, dur_sec, text, cefr in rows:
            dur = float(dur_sec or 3.0)
            txt = (text or "").strip()
            words = txt.split()
            if dur > 6.5 and len(words) >= 8:
                n_chunks = max(2, min(4, round(dur / 4.5)))
                parts = _split_text_into_chunks(txt, n_chunks)
                if len(parts) > 1:
                    changed = True
                    total_c = sum(max(1, len(p)) for p in parts)
                    cursor = float(start_sec)
                    for p in parts:
                        part_dur = round(max(1.8, dur * (len(p) / total_c)), 2)
                        new_rows.append((ref_id, new_idx, round(cursor, 2), part_dur, p, cefr or "B1"))
                        cursor += part_dur
                        new_idx += 1
                    continue
            new_rows.append((ref_id, new_idx, round(float(start_sec), 2), round(dur, 2), txt, cefr or "B1"))
            new_idx += 1

        if changed:
            conn.execute("DELETE FROM video_segments WHERE video_ref_id = ?", (ref_id,))
            conn.executemany(
                "INSERT INTO video_segments(video_ref_id, idx, start_sec, duration_sec, text, cefr) VALUES (?, ?, ?, ?, ?, ?)",
                new_rows,
            )
            conn.execute("UPDATE videos SET sentence_count = ? WHERE id = ?", (len(new_rows), ref_id))
            chunked_videos += 1

    conn.commit()
    total_segs = int(conn.execute("SELECT COUNT(*) FROM video_segments").fetchone()[0])
    return chunked_videos, total_segs


# ---------------------------------------------------------------------------
# 2. STORYBOOKS SEEDER (>= 80 rich bilingual graded storybooks, A1-C2)
# ---------------------------------------------------------------------------
def _make_storybook(
    slug: str,
    title: str,
    title_vi: str,
    cefr: str,
    category: str,
    emoji: str,
    summary_vi: str,
    chapters: list[dict[str, Any]],
) -> tuple[str, str, str, str, str, str, str, str, int]:
    wc = sum(len((ch["en"] or "").split()) for ch in chapters)
    return (
        slug,
        title,
        title_vi,
        cefr,
        category,
        emoji,
        summary_vi,
        json.dumps(chapters, ensure_ascii=False),
        wc,
    )


def build_storybooks_data() -> list[tuple[str, str, str, str, str, str, str, str, int]]:
    # Rich curated story specifications across A1-C2 (14 per CEFR = 84 storybooks)
    specs: list[tuple[str, str, str, str, str, str, str, str, str, str, str, str, str]] = [
        # --- A1 (14) ---
        ("a1-morning-coffee", "A Cup of Morning Coffee", "Ly cà phê buổi sáng", "A1", "Daily Life", "☕",
         "Linh gọi cà phê đầu tiên ở khu phố mới và làm quen với bác chủ quán thân thiện.",
         "Linh", "a cozy corner café on Maple Street", "asked for an iced coffee without sugar",
         "Bác chủ quán hiểu nhầm thành cà phê nóng nhưng nhanh chóng đổi lại kèm nụ cười.",
         "They chatted about the sunny weather and Linh got a free butter cookie.",
         "Từ đó, Linh luôn ghé quán mỗi sáng trước giờ học để luyện vài câu tiếng Anh."),
        ("a1-lost-key", "The Missing House Key", "Chiếc chìa khóa bị thất lạc", "A1", "Daily Life", "🔑",
         "Minh tìm khắp phòng trước khi đi làm và phát hiện chìa khóa nằm ở nơi không ngờ.",
         "Minh", "his small apartment near the bus stop", "searched under the sofa and inside his backpack",
         "Đồng hồ điểm bảy giờ rưỡi mà xe buýt sắp chạy, khiến cậu vô cùng lo lắng.",
         "His little sister pointed at the kitchen table—the key was next to the milk bottle.",
         "Minh thở phào nhẹ nhõm và hứa sẽ luôn treo chìa khóa lên móc cửa."),
        ("a1-rainy-bus", "Waiting for the Rainy Bus", "Đợi xe buýt trong mưa", "A1", "Daily Life", "🚌",
         "Cơn mưa rào bất chợt khiến hai người lạ chia sẻ chung chiếc ô tại bến xe buýt.",
         "Mai", "the central bus shelter on Nguyen Hue Avenue", "forgot her umbrella on a grey afternoon",
         "Cơn mưa rơi ngày càng nặng hạt trong khi chuyến xe số 18 đến muộn mười phút.",
         "An elderly woman shared her yellow umbrella and offered Mai a warm ginger candy.",
         "Cả hai trò chuyện vui vẻ suốt quãng đường và hẹn gặp lại cuối tuần."),
        ("a1-sunday-market", "Colors of the Sunday Market", "Sắc màu chợ Chủ nhật", "A1", "Culture", "🧺",
         "Cuối tuần dạo chợ nông sản cùng bà để mua trái cây tươi và học tên rau củ.",
         "Lan", "the open-air Sunday farmers' market", "carried a woven basket to buy fresh mangoes",
         "Một sạp hàng hết xoài chín, nhưng cô bán hàng giới thiệu giống xoài mới ngọt dịu.",
         "Lan practiced counting prices in English with a friendly tourist buying dragon fruit.",
         "Hai bà cháu về nhà với giỏ đầy trái cây và một bữa trưa thật ấm áp."),
        ("a1-new-puppy", "Biscuit the Little Puppy", "Chú cún nhỏ tên Biscuit", "A1", "Daily Life", "🐶",
         "Gia đình Nam đón chú cún con tinh nghịch và tập cho nó những thói quen đầu tiên.",
         "Nam", "the sunny backyard behind his house", "brought home a small brown puppy named Biscuit",
         "Chú cún chạy khắp vườn và giấu mất chiếc dép bên trái của bố.",
         "With a gentle whistle and a crunchy treat, Nam taught Biscuit to sit and return the slipper.",
         "Đến tối, chú cún cuộn tròn ngủ ngoan ngoãn ngay cạnh giường của Nam."),
        ("a1-train-ticket", "First Solo Train Ride", "Chuyến tàu một mình đầu tiên", "A1", "Travel", "🚆",
         "Hoa tự mua vé tàu đi thăm cô ở thành phố biển và học cách hỏi đường ở sân ga.",
         "Hoa", "the busy railway station hall", "checked the departure board for Platform 4",
         "Cửa soát vé đổi sang cổng số 6 vào phút chót khiến cô bé hơi bối rối.",
         "A station guard clearly pointed the way and helped lift her blue suitcase onto the train.",
         "Ngồi bên cửa sổ ngắm cánh đồng lúa, Hoa thấy mình trưởng thành hơn hẳn."),
        ("a1-bakery-bread", "Warm Bread at Six O'Clock", "Ổ bánh mì nóng lúc sáu giờ", "A1", "Food", "🥖",
         "Trải nghiệm phụ giúp bác thợ làm bánh trong tiệm nhỏ đầu ngõ vào sáng sớm.",
         "Tuan", "a warm neighborhood bakery", "woke up at five-thirty to watch fresh dough rise",
         "Cậu vô tình rắc hơi nhiều bột lên tạp dề nhưng bác thợ vẫn khen cậu nhanh nhẹn.",
         "Customers lined up as golden baguettes came out of the oven smelling of butter.",
         "Tuan mang về nhà hai ổ bánh giòn rụm khiến cả nhà khen nức nở."),
        ("a1-library-card", "The Blue Library Card", "Chiếc thẻ thư viện màu xanh", "A1", "Education", "📚",
         "An đăng ký thẻ thư viện công cộng và khám phá góc sách thiếu nhi song ngữ.",
         "An", "the quiet city library", "filled out a simple form to get her first reader card",
         "Cô không biết cách tìm sách trên máy tính tra cứu nên đứng ngập ngừng.",
         "The librarian showed her the green shelf with illustrated English picture books.",
         "An mượn ba cuốn truyện mỏng và đọc hết cuốn đầu tiên ngay chiều hôm đó."),
        ("a1-birthday-cake", "A Surprise Chocolate Cake", "Chiếc bánh sô-cô-la bất ngờ", "A1", "Family", "🎂",
         "Hai anh em bí mật làm bánh sinh nhật tặng mẹ và dọn bếp sạch tinh tươm.",
         "Khoa", "the bright family kitchen", "mixed flour, eggs, and cocoa powder following a simple recipe",
         "Lúc đầu bột hơi vón cục và điện thoại hết pin đúng lúc cần xem hẹn giờ.",
         "His sister set a kitchen timer and decorated the warm cake with fresh strawberries.",
         "Khi mẹ về mở cửa, ánh nến lung linh và tiếng hát chúc mừng vang lên rộn ràng."),
        ("a1-bicycle-park", "Riding Bikes in Green Park", "Đạp xe trong công viên Xanh", "A1", "Sports", "🚲",
         "Buổi sáng tập đạp xe vòng quanh hồ cùng người bạn mới chuyển đến khu phố.",
         "Vy", "the wide bike path around Green Park Lake", "met her new neighbor Leo near the fountain",
         "Xích xe của Vy bị tuột giữa dốc nhỏ khiến cả hai phải dừng lại nghỉ.",
         "Leo carried a small wrench in his pocket and fixed the chain in two minutes.",
         "Cả hai đạp thêm hai vòng hồ rồi uống nước cam mát lạnh dưới tán cây."),
        ("a1-post-office", "Sending a Postcard Home", "Gửi tấm bưu thiếp về nhà", "A1", "Travel", "✉️",
         "Kinh nghiệm tự mua tem và viết lời chúc bằng tiếng Anh tại bưu điện trung tâm.",
         "Duc", "the old yellow post office downtown", "chose a postcard showing a wooden bridge at sunset",
         "Cậu quên ghi mã bưu chính nên nhân viên quầy đề nghị kiểm tra lại địa chỉ.",
         "After writing three short sentences and sticking a colorful stamp, he dropped it into the red box.",
         "Hai tuần sau, gia đình cậu nhận được tấm bưu thiếp và treo ngay trên tủ lạnh."),
        ("a1-night-stars", "Counting Stars on the Roof", "Đếm sao trên sân thượng", "A1", "Science", "🌟",
         "Đêm hè mất điện trở thành buổi ngắm bầu trời đầy sao đáng nhớ cùng ông nội.",
         "Chi", "the cool rooftop terrace", "spread a bamboo mat with her grandfather during a brief power cut",
         "Không có tivi hay mạng internet, thoạt đầu Chi thấy hơi buồn chán.",
         "Grandpa pointed out bright constellations and told short stories about ancient travelers.",
         "Khi đèn đường bật sáng trở lại, Chi vẫn muốn ngồi thêm để ngắm dải Ngân Hà."),
        ("a1-red-scarf", "The Red Wool Scarf", "Chiếc khăn len màu đỏ", "A1", "Daily Life", "🧣",
         "Mùa đông đầu tiên ở Đà Lạt và câu chuyện tìm lại chiếc khăn len bị bỏ quên.",
         "Phuc", "a pine-lined café terrace in Dalat", "left his red wool scarf on a wooden chair",
         "Gió chiều thổi lạnh buốt khi cậu đi bộ xuống dốc chợ đêm mới nhớ ra.",
         "Running back up the hill, he found the waiter had carefully folded and kept it behind the counter.",
         "Phuc cảm ơn rối rít và gọi thêm một ly sữa đậu nành nóng ấm lòng."),
        ("a1-plant-seed", "One Tiny Sunflower Seed", "Hạt hướng dương bé nhỏ", "A1", "Nature", "🌻",
         "Hành trình kiên nhẫn tưới nước mỗi ngày để chờ bông hoa đầu tiên nở trên ban công.",
         "Ngoc", "her small sunny balcony", "planted a striped sunflower seed inside a clay pot",
         "Tuần đầu tiên chẳng có gì mọc lên khiến cô bé tưởng hạt giống bị hỏng.",
         "On the ninth morning, two bright green leaves pushed through the dark soil.",
         "Một tháng sau, bông hướng dương vàng rực hướng thẳng về phía mặt trời buổi sớm."),

        # --- A2 (14) ---
        ("a2-airport-checkin", "Gate Twelve to Singapore", "Cửa số 12 đi Singapore", "A2", "Travel", "✈️",
         "Chuyến bay quốc tế đầu tiên với màn đổi cửa khởi hành sát giờ bay.",
         "Huy", "Terminal 2 of the international airport", "checked in his luggage and scanned his boarding pass",
         "Đột nhiên màn hình báo chuyến bay chuyển từ cổng 8 sang cổng 12 ở cuối sảnh.",
         "He followed the overhead signs briskly and asked a smiling flight attendant to confirm.",
         "Ngồi yên vị trên ghế cạnh cánh máy bay, Huy tự thưởng cho mình một giấc ngủ ngắn."),
        ("a2-cooking-class", "Thai Curry on Saturday", "Lớp nấu ăn thứ Bảy", "A2", "Food", "🍲",
         "Tham gia lớp học nấu ăn cuối tuần và học cách đọc công thức tiếng Anh chính xác.",
         "Thao", "a bright community cooking studio", "paired up with an Australian traveler to make green curry",
         "Hai người đọc nhầm 'teaspoon' thành 'tablespoon' khi cho ớt bột vào chảo.",
         "Chef Sam laughed kindly, added fresh coconut milk, and balanced the spicy flavor perfectly.",
         "Cả lớp cùng thưởng thức bữa tối thơm lừng và trao đổi công thức qua email."),
        ("a2-broken-phone", "Weekend Without a Phone", "Cuối tuần không điện thoại", "A2", "Tech", "📵",
         "Chiếc điện thoại rơi xuống nước buộc Long phải sống chậm suốt 48 giờ đồng hồ.",
         "Long", "a quiet repair shop near the university", "left his wet smartphone in a drying box over the weekend",
         "Không có bản đồ số hay tin nhắn, cậu thấy tay mình cứ vô thức sờ vào túi quần.",
         "Instead of scrolling, he read an adventure novel and met friends face-to-face at a board game café.",
         "Thứ Hai nhận lại máy, Long quyết định đặt chế độ không làm phiền mỗi tối."),
        ("a2-museum-night", "Midnight at the City Museum", "Đêm tham quan bảo tàng", "A2", "Culture", "🏛️",
         "Sự kiện mở cửa bảo tàng buổi tối đưa khách tham quan đi qua lịch sử tàu thủy cổ.",
         "Quynh", "the grand marble hall of the Maritime Museum", "joined a small evening tour with a handheld audio guide",
         "Thiết bị thuyết minh bị hết pin giữa phòng trưng bày la bàn cổ.",
         "A knowledgeable volunteer guide stepped in and explained how sailors read ocean winds.",
         "Quynh ghi lại nhiều từ vựng hàng hải thú vị vào cuốn sổ tay nhỏ."),
        ("a2-job-interview", "The Part-Time Bookshop Job", "Buổi phỏng vấn tiệm sách", "A2", "Work", "💼",
         "Buổi phỏng vấn xin việc làm thêm đầu tiên bằng tiếng Anh tại hiệu sách ngoại văn.",
         "Khang", "a cozy bookshop filled with wooden shelves", "prepared three short answers about his favorite novels",
         "Khi người quản lý hỏi về tình huống khách hàng khó tính, cậu hơi khựng lại vài giây.",
         "He took a calm breath and explained how listening politely solves most misunderstandings.",
         "Hai ngày sau, Khang nhận được tin nhắn mời bắt đầu ca làm thử vào thứ Sáu."),
        ("a2-beach-cleanup", "Clean Sand at Dawn", "Dọn sạch bãi biển lúc bình minh", "A2", "Environment", "🌊",
         "Sáng sớm cuối tuần cùng câu lạc bộ tình nguyện thu gom rác nhựa ven biển.",
         "My", "a breezy coastal promenade at six a.m.", "put on thick gloves and carried reusable sorting bags",
         "Nhóm phát hiện hàng trăm ống hút và nắp chai mắc kẹt trong rặng phi lao.",
         "Working side by side with local fishermen, they filled forty bags before the sun climbed high.",
         "Nhìn bãi cát trắng tinh khôi dưới nắng sớm, ai nấy đều thấy công sức bỏ ra thật xứng đáng."),
        ("a2-lost-wallet", "Honesty on the Subway", "Lòng trung thực trên tàu điện", "A2", "Daily Life", "💳",
         "Câu chuyện cảm động khi một chiếc ví rơi trên tàu điện ngầm được trả lại nguyên vẹn.",
         "Binh", "the crowded evening metro line", "noticed a brown leather wallet lying under an empty seat",
         "Tàu sắp đóng cửa ở ga chuyển tiếp và xung quanh không có nhân viên trực.",
         "He got off at the next station, handed the wallet to the lost-and-found desk, and left his contact.",
         "Chủ nhân chiếc ví—một sinh viên sắp thi—đã gọi điện cảm ơn rối rít ngay tối đó."),
        ("a2-chess-club", "Three Moves Ahead", "Ba nước cờ phía trước", "A2", "Hobbies", "♟️",
         "Ván cờ vua kịch tính dạy cho cậu học sinh bài học về sự kiên nhẫn và quan sát.",
         "Dat", "the school library after fourth period", "challenged the reigning club captain to a friendly match",
         "Mất quân xe ngay phút thứ mười khiến Dat định xin thua sớm.",
         "Remembering his coach's tip to protect the center squares, he spotted a clever knight fork.",
         "Ván cờ kết thúc hòa đẹp mắt và cả hai trở thành bạn tập luyện ăn ý."),
        ("a2-street-music", "Guitar Under the Lanterns", "Tiếng đàn dưới ánh đèn lồng", "A2", "Culture", "🎸",
         "Đêm nhạc đường phố ở phố cổ Hội An nơi âm nhạc xóa nhòa khoảng cách ngôn ngữ.",
         "Nhu", "a lantern-lit pedestrian bridge", "stopped to listen to a street guitarist playing acoustic melodies",
         "Một cơn gió lớn làm tập bản nhạc của người nghệ sĩ bay tung tóe trên mặt đá.",
         "Nhu and two tourists quickly gathered the pages and clapped as he sang an encore.",
         "Cô trò chuyện bằng tiếng Anh giản dị với nhóm bạn quốc tế suốt gần một tiếng."),
        ("a2-dentist-visit", "No More Toothache", "Hết hẳn nỗi sợ nha sĩ", "A2", "Health", "🦷",
         "Lần đi khám răng ở nước ngoài giúp Trang học trọn bộ từ vựng y tế thiết yếu.",
         "Trang", "a clean dental clinic with soft jazz music", "had to describe a sharp pain in her lower molar",
         "Cô quên mất từ 'molar' nên loay hoay chỉ tay vào má mình.",
         "The friendly dentist showed a 3D tooth model and explained the simple filling step by step.",
         "Hai mươi phút sau, cơn đau biến mất và Trang tự tin hơn hẳn khi giao tiếp."),
        ("a2-garden-bees", "Why Bees Love Lavender", "Vì sao ong thích hoa oải hương", "A2", "Nature", "🐝",
         "Dự án khoa học nhỏ ở trường giúp nhóm bạn hiểu vai trò sống còn của ong mật.",
         "Son", "the school botanical corner", "counted how many bees visited yellow versus purple flowers",
         "Trời âm u buổi sáng khiến chẳng có chú ong nào bay ra khỏi tổ.",
         "When midday sun warmed the petals, dozens of bees hummed busily around the lavender pots.",
         "Bài thuyết trình ngắn của nhóm được cô giáo chọn dán lên bảng tin khoa học."),
        ("a2-secondhand-camera", "The Vintage Film Camera", "Chiếc máy ảnh phim cổ", "A2", "Hobbies", "📷",
         "Mua chiếc máy ảnh cơ cũ ở chợ đồ cổ và hồi hộp chờ tráng cuộn phim đầu tiên.",
         "Lam", "a crowded weekend antique stall", "bargained politely for a silver 1980s film camera",
         "Không có màn hình xem trước nên anh chẳng biết ảnh có bị mờ hay thiếu sáng không.",
         "When the photo lab handed over the prints, twenty-eight out of thirty-six shots were crisp.",
         "Khoảnh khắc cầm tấm ảnh giấy trên tay mang lại cảm giác chậm rãi mà điện thoại khó thay thế."),
        ("a2-hiking-mist", "Above the Morning Mist", "Phía trên làn sương sớm", "A2", "Travel", "⛰️",
         "Chuyến leo núi nhẹ nhàng buổi sáng sớm thưởng ngoạn biển mây trên đỉnh đồi.",
         "Tien", "a winding forest trail at five a.m.", "zipped up his windbreaker and checked his flashlight",
         "Sương mù dày đặc ở đoạn dốc giữa khiến nhóm phải đi chậm và bám sát biển chỉ dẫn.",
         "Twenty minutes later, they stepped above the cloud line right as orange sunlight spilled over the ridge.",
         "Cả nhóm pha trà gừng nóng và chụp một bức ảnh kỷ niệm tuyệt đẹp."),
        ("a2-weather-forecast", "Trusting the Sky", "Đọc bầu trời và dự báo thời tiết", "A2", "Daily Life", "🌦️",
         "Bài học dở khóc dở cười khi chủ quan không mang áo mưa đi dã ngoại.",
         "Ha", "a wide grassy meadow outside town", "packed sandwiches and skipped checking the morning weather app",
         "Đến trưa, mây xám kéo đến nhanh chóng và gió thổi bay cả khăn trải bàn.",
         "The park ranger invited their group inside a wooden pavilion until the brief shower passed.",
         "Cầu vồng kép xuất hiện ngay sau mưa khiến buổi dã ngoại kết thúc thật đáng nhớ."),

        # --- B1 (14) ---
        ("b1-midnight-bakery-mystery", "The Recipe in the Clock", "Công thức giấu trong chiếc đồng hồ", "B1", "Mystery", "🕰️",
         "Clara tìm thấy tờ công thức bánh cổ giấu sau mặt đồng hồ treo tường của ông nội.",
         "Clara", "her grandfather's closed stone bakery", "dusted an antique pendulum clock while sorting old boxes",
         "Chìa khóa ngăn tủ gia vị bị gãy và trang giấy ố vàng viết bằng thứ mực phai màu.",
         "Holding the paper near a warm lamp, she decoded the missing measurements and baked the sourdough.",
         "Hương thơm lan khắp con phố nhỏ khiến những vị khách lâu năm xúc động quay trở lại."),
        ("b1-solar-village", "Lanterns Powered by the Sun", "Những ngọn đèn từ nắng", "B1", "Tech", "☀️",
         "Một kỹ sư trẻ lắp đặt hệ thống pin mặt trời mini cho ngôi làng vùng cao hay mất điện.",
         "Tuan", "a misty mountain village three hours from the highway", "carried compact lithium batteries and foldable solar panels",
         "Cơn bão đầu mùa làm cột gỗ đỡ tấm pin bị nghiêng ngay đêm thử nghiệm đầu tiên.",
         "Villagers helped reinforce the frame with bamboo braces, and lights flickered on in every classroom.",
         "Tối đó, lũ trẻ lần đầu tiên được đọc sách dưới ánh đèn LED sáng ổn định."),
        ("b1-coffee-debate", "The Fair-Trade Bean", "Hành trình hạt cà phê công bằng", "B1", "Business", "🌱",
         "Chủ quán cà phê nhỏ cân nhắc giữa lợi nhuận ngắn hạn và việc trả giá cao hơn cho nông dân.",
         "Elena", "a bustling neighborhood espresso bar", "reviewed rising wholesale bean invoices on Monday morning",
         "Đối thủ bên đường giảm giá mạnh khiến lượng khách quen của cô giảm gần một phần năm.",
         "Instead of cutting bean quality, she hosted Saturday tasting workshops sharing farmers' stories.",
         "Khách hàng sẵn sàng ủng hộ lâu dài và doanh thu phục hồi chỉ sau hai tháng."),
        ("b1-podcast-studio", "First Episode on Air", "Số phát sóng đầu tiên", "B1", "Media", "🎙️",
         "Hai sinh viên tự dựng phòng thu podcast bằng chăn bông để giảm tiếng vang trong ký túc xá.",
         "Minh and Sam", "a cramped dorm room turned makeshift studio", "tested two budget USB microphones using blankets to absorb echo",
         "Chỉ mười phút trước giờ đăng, phần mềm biên tập đột ngột tắt khiến file nháp biến mất.",
         "Thanks to an automatic backup folder, they recovered the track and published on schedule.",
         "Tập đầu tiên đạt năm trăm lượt nghe từ các bạn học ngoại ngữ khắp cả nước."),
        ("b1-urban-garden", "Tomatoes on the Concrete Roof", "Vườn cà chua trên mái bê tông", "B1", "Environment", "🍅",
         "Cư dân chung cư cũ biến sân thượng nóng bức thành khu vườn cộng đồng xanh mát.",
         "Mrs. Lien", "the flat concrete rooftop of Building C", "convinced twelve neighbors to share compost bins and planters",
         "Nắng gắt tháng Bảy làm héo úa lứa rau đầu tiên chỉ trong một buổi chiều.",
         "A retired plumber rigged drip irrigation hoses from rainwater barrels, saving water and cooling the roof.",
         "Cuối vụ, cả tầng cùng tổ chức tiệc salad từ chính nông sản sạch tự trồng."),
        ("b1-silent-library-note", "The Bookmark Stranger", "Lời nhắn trên chiếc kẹp sách", "B1", "Fiction", "🔖",
         "Hai người đọc chưa từng gặp mặt trao đổi cảm nhận qua những mẩu giấy kẹp trong cuốn sách mượn.",
         "Noah", "the history aisle of the municipal library", "found a handwritten question tucked inside a worn biography",
         "Khi anh quay lại tìm tập tiếp theo, cuốn sách đã được người khác mượn mất.",
         "Two weeks later it returned with a thoughtful reply and an invitation to Saturday's book club.",
         "Cuộc trò chuyện trên giấy ấy trở thành khởi đầu cho một tình bạn bền chặt."),
        ("b1-marathon-wall", "Kilometer Thirty-Two", "Cột mốc ki-lô-mét thứ 32", "B1", "Sports", "🏃",
         "Khoảnh khắc vượt qua giới hạn kiệt sức trong giải chạy bán chuyên đầu đời.",
         "Phuong", "a coastal marathon route under rising morning heat", "kept a steady pace past the twenty-five-kilometer water station",
         "Cơn chuột rút bất ngờ ở bắp chân phải tại km 32 khiến cô muốn bước lên xe cứu hộ.",
         "Slowing to a rhythmic walk-jog and sipping electrolyte water, she focused solely on the next lamppost.",
         "Phuong cán đích muộn hơn mục tiêu mười phút nhưng rạng rỡ với bài học về sự bền bỉ."),
        ("b1-translate-grandma", "Bridging Two Generations", "Nhịp cầu hai thế hệ", "B1", "Family", "👵",
         "Cháu gái dạy bà ngoại dùng ứng dụng gọi video để bà trò chuyện với người thân ở nước ngoài.",
         "Khanh", "the living room sofa on a rainy Sunday", "drew large color-coded icons on paper to explain video calls",
         "Bà hay nhấn nhầm nút tắt tiếng và sợ làm hỏng máy tính bảng.",
         "With patient practice and big cheerful stickers on the screen edge, Grandma called Aunt Mai alone.",
         "Nụ cười rạng ngời qua màn hình giúp cả hai bên cảm thấy khoảng cách địa lý thu hẹp hẳn."),
        ("b1-fake-review", "Five Stars Too Many", "Quá nhiều đánh giá năm sao", "B1", "Consumer", "⭐",
         "Bài học tỉnh táo khi mua tai nghe trực tuyến dựa trên nhận xét giả mạo.",
         "Tri", "his desk comparing online electronics listings", "ordered wireless earbuds that boasted four thousand five-star reviews",
         "Khi mở hộp, chất lượng âm thanh rè và thời lượng pin chỉ bằng một phần ba quảng cáo.",
         "Inspecting the review timestamps, he noticed hundreds were posted within the same hour using identical phrasing.",
         "Từ đó Tri luôn đọc kỹ đánh giá ba sao có ảnh thật trước khi bấm nút đặt hàng."),
        ("b1-night-train-hue", "Rain on the Sleeper Train", "Mưa trên chuyến tàu đêm", "B1", "Travel", "🚞",
         "Cuộc trò chuyện bất ngờ trên toa giường nằm xuyên đêm qua đèo Hải Vân.",
         "Daniel", "Compartment 4 of the northbound sleeper train", "shared dried mango slices with a marine biologist traveling to Hue",
         "Đoạn đường đèo gặp sạt lở nhẹ khiến tàu phải dừng chờ thông đường gần hai tiếng.",
         "Instead of complaining, passengers swapped travel stories while rain tapped steadily on the window.",
         "Bình minh ló rạng đúng lúc tàu lăn bánh qua vịnh Lăng Cô xanh biếc."),
        ("b1-zero-waste-week", "Seven Days Without Plastic", "Bảy ngày nói không với nhựa dùng một lần", "B1", "Environment", "♻️",
         "Thử thách một tuần sống tối giản rác thải nhựa giữa thành phố nhộn nhịp.",
         "Vy", "her local supermarket and favorite noodle stall", "packed glass jars, cloth produce bags, and a metal lunchbox",
         "Ngày thứ ba, cô quên hộp đựng khi mua đồ ăn trưa vội giữa hai ca học.",
         "She adapted by eating fresh fruit and dining in instead of taking foam containers away.",
         "Tổng kết tuần, thùng rác phòng trọ nhẹ bẫng đi một nửa mà chi tiêu cũng giảm đáng kể."),
        ("b1-chess-ai-kid", "Human Instinct vs Engine", "Trực giác con người trước máy tính", "B1", "Tech", "🤖",
         "Cậu bé yêu cờ học cách dùng AI phân tích sai lầm thay vì phụ thuộc mù quáng vào nước đi máy gợi ý.",
         "Nam", "a weekend youth chess tournament", "studied opening traps with an analytical engine every night",
         "Trong ván đấu thật, đối thủ chơi một nước lạ khiến cậu mất mười lăm phút lúng túng.",
         "Stepping back from memorized lines, Nam trusted his positional instinct and forced a clean endgame.",
         "Cậu hiểu rằng công cụ AI chỉ mạnh khi người học thực sự hiểu nguyên lý đằng sau."),
        ("b1-old-watchmaker", "The Last Watchmaker", "Người thợ sửa đồng hồ cuối cùng", "B1", "Culture", "⌚",
         "Cuộc phỏng vấn nhỏ với nghệ nhân sửa đồng hồ cơ suốt bốn mươi năm trong con hẻm cũ.",
         "Linh", "a tiny workshop smelling of brass oil and cedarwood", "interviewed Mr. Hung for her neighborhood heritage blog",
         "Nhiều bạn trẻ ngày nay chỉ xem giờ trên điện thoại nên cửa tiệm ngày càng thưa khách.",
         "After Linh published a short photo essay, young collectors began bringing vintage watches for restoration.",
         "Nghề thủ công tưởng chừng mai một bỗng tìm thấy sức sống mới trên mạng xã hội."),
        ("b1-stage-fright", "Three Deep Breaths", "Ba nhịp thở sâu trước micro", "B1", "Education", "🎤",
         "Vượt qua nỗi sợ nói trước đám đông trong buổi thuyết trình tiếng Anh đầu tiên ở giảng đường.",
         "Hieu", "Lecture Hall B before eighty classmates", "held trembling cue cards as the projector warmed up",
         "Ngay câu mở đầu, giọng cậu run rẩy và quên mất một từ vựng học thuật quan trọng.",
         "He paused for two calm breaths, paraphrased the idea in plain words, and looked at friendly faces.",
         "Tiếng vỗ tay cuối buổi giúp Hieu nhận ra giao tiếp rõ ràng quan trọng hơn sự hoàn hảo."),

        # --- B2 (14) ---
        ("b2-clockwork-forest", "The Acoustic Forest", "Khu rừng biết lắng nghe", "B2", "Science", "🌲",
         "Các nhà sinh thái dùng cảm biến âm thanh giá rẻ để phát hiện tiếng cưa máy trái phép theo thời gian thực.",
         "Dr. Maya Lin", "a humid tropical watershed reserve", "mounted solar-powered acoustic sensors high inside ancient canopy trees",
         "Tiếng ve sầu và mưa rào nhiệt đới ban đầu gây ra hàng loạt cảnh báo giả cho hệ thống.",
         "By training a lightweight audio classifier on local bird calls, false alerts dropped below two percent.",
         "Đội kiểm lâm kịp thời chặn hai vụ xâm nhập chỉ nhờ tín hiệu từ những chiếc hộp nhỏ trên tán cây."),
        ("b2-algorithm-cafe", "The Algorithmic Menu", "Thực đơn do thuật toán viết", "B2", "Business", "📊",
         "Chuỗi cửa hàng đồ uống thử nghiệm tối ưu hóa thực đơn bằng dữ liệu và bài học về giá trị cảm xúc.",
         "Marcus", "the headquarters of a rapidly expanding café chain", "deployed demand-forecasting software to trim slow-selling seasonal drinks",
         "Thuật toán đề xuất xóa món trà gừng mật ong vì tỷ suất lợi nhuận thấp hơn cà phê sữa.",
         "Customer feedback revealed that elderly regulars visited mainly for that comforting drink and brought friends along.",
         "Ban giám đốc giữ lại món trà, học được rằng không phải giá trị nào cũng đo được bằng bảng tính."),
        ("b2-sleep-chronotype", "Night Owls in a Nine-to-Five World", "Cú đêm trong thế giới hành chính", "B2", "Psychology", "🌙",
         "Nghiên cứu về nhịp sinh học cho thấy giờ làm việc linh hoạt cải thiện năng suất rõ rệt.",
         "Nadia", "a mid-sized software consultancy", "tracked bug rates across rigid morning shifts versus flexible core hours",
         "Các quản lý lâu năm lo ngại làm lệch giờ sẽ phá vỡ khả năng phối hợp nhóm.",
         "Establishing a four-hour shared overlap window cut meeting fatigue while lifting code quality.",
         "Chính sách mới nhanh chóng trở thành điểm sáng giúp công ty giữ chân nhân tài."),
        ("b2-sunken-library", "Books Beneath the Tide", "Thư viện dưới mực nước biển", "B2", "History", "📜",
         "Nỗ lực số hóa kho bản thảo ven biển trước nguy cơ nước biển dâng và độ ẩm tăng cao.",
         "Archivist Sato", "a coastal archive built in the nineteenth century", "cataloged fragile maritime logs threatened by seasonal king tides",
         "Ánh sáng flash thông thường có thể làm phai màu mực sắt cổ qua nhiều thế kỷ.",
         "Using cold-LED multispectral scanners, volunteers preserved three thousand fragile pages without touching the bindings.",
         "Kho tư liệu mở trực tuyến giúp giới nghiên cứu toàn cầu tra cứu chỉ trong vài giây."),
        ("b2-fast-fashion-cost", "The Hidden Price Tag", "Nhãn giá ẩn sau chiếc áo rẻ", "B2", "Economics", "👕",
         "Một nhà thiết kế trẻ từ bỏ dây chuyền thời trang nhanh để xây dựng xưởng may sửa chữa bền vững.",
         "Chloe", "a crowded garment trade expo", "questioned why cotton shirts retailed for less than a sandwich",
         "Khi mở tiệm sửa đồ và tái chế vải thừa, doanh thu quý đầu sụt giảm nghiêm trọng.",
         "Partnering with local schools on mending workshops turned repair from a chore into a creative community movement.",
         "Chiếc áo được vá khéo léo trở thành biểu tượng tự hào thay vì món đồ lỗi mốt."),
        ("b2-language-extinction", "Echoes of an Unwritten Tongue", "Tiếng vọng của ngôn ngữ chưa có chữ viết", "B2", "Culture", "🗣️",
         "Nhóm ngôn ngữ học hợp tác cùng người cao tuổi bản địa ghi âm kho tàng truyện cổ đang mai một.",
         "Dr. Karim", "a river valley accessible only by wooden boat", "recorded elders narrating seasonal fishing songs and botanical names",
         "Thế hệ trẻ chuyển ra thành phố học tập khiến việc truyền khẩu đứt gãy nhanh chóng.",
         "Creating a bilingual audio picture app let teenagers learn ancestral idioms right on their smartphones.",
         "Ngôn ngữ ấy không còn nằm yên trong tủ lưu trữ mà sống lại trong lời ru mỗi tối."),
        ("b2-autonomous-ferry", "Crossing the Foggy Fjord", "Vượt vịnh sương mù bằng phà tự hành", "B2", "Tech", "⛴️",
         "Thử nghiệm phà điện tự hành tại vùng vịnh hẹp đặt ra câu hỏi về niềm tin giữa con người và cảm biến.",
         "Captain Berg", "a sleek electric passenger ferry dock", "monitored lidar and radar feeds during foggy autumn crossings",
         "Một đàn chim biển sà thấp làm cảm biến va chạm kích hoạt phanh khẩn cấp giữa luồng tàu.",
         "Engineers calibrated multi-sensor fusion rules while keeping an experienced human captain in supervisory control.",
         "Chuyến phà chạy êm ru không khói bụi trở thành hình mẫu giao thông thủy xanh."),
        ("b2-memory-palace", "Rooms Made of Memory", "Những căn phòng bằng ký ức", "B2", "Psychology", "🧠",
         "Sinh viên y khoa áp dụng kỹ thuật Cung điện Ký ức cổ đại để ghi nhớ hàng trăm thuật ngữ giải phẫu.",
         "Linh", "a quiet desk surrounded by thick anatomy atlases", "mapped cranial nerves onto familiar rooms of her childhood home",
         "Ban đầu việc tưởng tượng hình ảnh kỳ quặc tốn nhiều thời gian hơn đọc vẹt thông thường.",
         "By exam week, walking mentally from the front gate to the kitchen let her recall every pathway effortlessly.",
         "Phương pháp hai nghìn năm tuổi vẫn chứng tỏ sức mạnh kỳ diệu trước khối lượng tri thức hiện đại."),
        ("b2-coral-3d-print", "Printing Homes for Reefs", "In 3D ngôi nhà cho san hô", "B2", "Science", "🪸",
         "Các nhà hải dương học dùng gạch gốm in 3D mô phỏng cấu trúc rạn san hô tự nhiên để phục hồi đáy biển.",
         "Dr. Reyes", "a marine research station overlooking a bleached reef", "submerged porous terracotta tiles designed to mimic natural reef crevices",
         "Dòng hải lưu mạnh sau bão cuốn trôi mẻ gạch thử nghiệm đầu tiên khỏi vị trí neo.",
         "Interlocking hexagonal frames anchored to limestone seabed sheltered thousands of juvenile fish within six months.",
         "Những chồi san hô non bắt đầu bám rễ, nhuộm lại sắc màu cho vùng biển từng lặng im."),
        ("b2-remote-burnout", "Always Online, Rarely Rested", "Luôn trực tuyến, hiếm khi nghỉ ngơi", "B2", "Work", "💻",
         "Câu chuyện thức tỉnh của một trưởng nhóm thiết kế khi ranh giới giữa phòng ngủ và văn phòng biến mất.",
         "Kevin", "his apartment desk cluttered with two glowing monitors", "answered late-night Slack messages long after dinner",
         "Mặc dù làm việc mười một tiếng mỗi ngày, sáng tạo của anh cạn kiệt và lỗi thiết kế tăng vọt.",
         "Deleting work apps from his personal phone and taking device-free evening walks restored sharp focus within two weeks.",
         "Cả nhóm sau đó thống nhất quy tắc 'không email sau bảy giờ tối' mà tiến độ vẫn vượt chỉ tiêu."),
        ("b2-museum-forgery", "Pigments Never Lie", "Sắc tố không bao giờ nói dối", "B2", "Mystery", "🎨",
         "Chuyên gia phục chế tranh phát hiện bức sơn dầu trăm năm tuổi thực chất dùng sắc tố tổng hợp hiện đại.",
         "Claire", "a climate-controlled art conservation lab", "inspected an unsigned landscape donated to a regional gallery",
         "Chữ ký góc phải và khung gỗ sồi cổ trông hoàn toàn khớp với niên đại thế kỷ XIX.",
         "Raman laser spectroscopy revealed titanium white pigment—a compound not manufactured until decades later.",
         "Phát hiện khéo léo giúp bảo tàng tránh một vụ bê bối trưng bày và lần ra đường dây làm giả."),
        ("b2-microcredit-rice", "Weather Index Harvest", "Mùa vàng nhờ bảo hiểm chỉ số thời tiết", "B2", "Economics", "🌾",
         "Giải pháp bảo hiểm dựa trên dữ liệu vệ tinh giúp nông dân trồng lúa tránh cảnh trắng tay sau hạn hán.",
         "Mr. Tam", "the fertile Mekong delta plains", "enrolled his cooperative in an automated rainfall-index insurance pilot",
         "Nông dân vốn e ngại thủ tục giám định thiệt hại rườm rà và chậm trễ.",
         "When satellite gauges confirmed twenty consecutive dry days, payouts arrived directly via mobile wallet within forty-eight hours.",
         "Vốn kịp thời giúp bà con tái đầu tư giống chịu mặn cho vụ tiếp theo."),
        ("b2-vertical-farm-city", "Lettuce Under Purple Light", "Xà lách dưới ánh đèn tím", "B2", "Science", "🥬",
         "Trang trại thủy canh trong tầng hầm ga tàu cũ cung cấp rau sạch ngay giữa lòng siêu đô thị.",
         "Arjun", "a repurposed underground transit vault", "calibrated red-and-blue LED arrays to nourish hydroponic basil",
         "Chi phí điện năng cho điều hòa ẩm độ suýt khiến mô hình mất khả năng cạnh tranh giá.",
         "Capturing waste heat from nearby data servers stabilized growing temperatures and halved electricity bills.",
         "Rau thu hoạch buổi sáng có mặt trên kệ siêu thị chỉ sau chưa đầy một giờ vận chuyển."),
        ("b2-violin-acoustic", "The Secret of Spruce Wood", "Bí mật của thớ gỗ vân sam", "B2", "Culture", "🎻",
         "Nghệ nhân làm đàn lý giải vì sao những cây vĩ cầm hàng trăm năm tuổi có âm sắc ấm áp lạ thường.",
         "Lorenzo", "a sunlit violin atelier in northern Italy", "tapped seasoned Alpine spruce boards listening for clear resonant overtones",
         "Thước đo điện tử hiện đại không thể dự đoán chính xác độ ngân tự nhiên của từng thớ gỗ.",
         "Combining modal vibration testing with traditional hand-carving produced instruments prized by young soloists.",
         "Kỹ thuật cổ truyền và vật lý âm học hiện đại hòa quyện trong từng đường vĩ."),

        # --- C1 (14) ---
        ("c1-paradox-efficiency", "Jevons Paradox on the Highway", "Nghịch lý Jevons trên đường cao tốc", "C1", "Economics", "🛣️",
         "Khi động cơ tiết kiệm nhiên liệu hơn, tổng lượng tiêu thụ năng lượng đôi khi lại tăng thay vì giảm.",
         "Prof. Vance", "a packed urban policy symposium", "presented traffic telemetry from cities that widened commuter ring roads",
         "Mở rộng thêm hai làn xe chỉ giải tỏa ùn tắc trong sáu tháng trước khi lưu lượng quay lại mức bão hòa.",
         "Redirecting capital toward frequent electric rail and congestion pricing finally stabilized commute times.",
         "Bài học kinh điển cho thấy hiệu quả kỹ thuật phải đi kèm thiết kế hành vi hệ thống."),
        ("c1-antibiotic-soil", "Medicine Beneath Our Boots", "Khoáng dược dưới gót giày", "C1", "Science", "🧬",
         "Trong cuộc đua chống vi khuẩn kháng thuốc, giới sinh học quay về tìm kiếm hợp chất mới ngay trong đất rừng.",
         "Dr. Okafor", "a sterile microbiology cleanroom", "cultured neglected soil bacteria using miniature diffusion chambers",
         "Hơn chín mươi chín phần trăm vi sinh vật đất không thể sống trong đĩa thạch phòng thí nghiệm thông thường.",
         "Allowing microbes to grow inside their native soil environment unlocked a promising class of narrow-spectrum compounds.",
         "Đôi khi bước đột phá y học không nằm ở việc chế tạo mới mà ở cách lắng nghe tự nhiên."),
        ("c1-diplomacy-translation", "Lost in a Comma", "Sai một dấu phẩy, lệch cả hiệp ước", "C1", "Law", "⚖️",
         "Vai trò cân não của biên dịch viên hội nghị cấp cao khi một sắc thái ngôn từ có thể định đoạt điều khoản quốc tế.",
         "Isabelle", "a soundproofed simultaneous interpretation booth", "navigated an idiom-heavy trade speech during tense midnight negotiations",
         "Diễn giả dùng một phép ẩn dụ văn hóa không có từ tương đương trực tiếp trong ngôn ngữ đích.",
         "Conveying pragmatic intent rather than literal wording defused an accidental diplomatic misunderstanding.",
         "Đằng sau mỗi văn kiện lịch sử là trí tuệ thầm lặng của những người giữ nhịp cầu ngôn ngữ."),
        ("c1-cognitive-offload", "When Maps Replace Memory", "Khi bản đồ số thay thế trí nhớ không gian", "C1", "Psychology", "🧭",
         "Thí nghiệm so sánh khả năng định hướng của tài xế phụ thuộc GPS với những người tự nhẩm lộ trình.",
         "Dr. Evans", "a cognitive neuroscience driving simulator", "measured hippocampal activity while volunteers navigated unfamiliar city grids",
         "Nhóm dùng chỉ đường từng bước đến đích nhanh hơn nhưng gần như không nhớ nổi tên đường vừa đi.",
         "Encouraging users to preview landmark clusters before enabling turn-by-turn prompts preserved spatial recall.",
         "Công nghệ hỗ trợ hiệu quả nhất khi đóng vai trò trợ lý chứ không tước đi cơ hội rèn luyện của não bộ."),
        ("c1-dark-sky-oasis", "Reclaiming the Night Sky", "Trả lại bầu trời đêm nguyên sơ", "C1", "Environment", "🌌",
         "Một thị trấn sa mạc loại bỏ ô nhiễm ánh sáng bằng đèn đường chắn sáng hướng xuống, thu hút du lịch thiên văn.",
         "Mayor Alvarez", "a quiet desert town council chamber", "proposed retrofitting harsh blue streetlights with warm amber shielded fixtures",
         "Chủ cửa hàng ban đầu phản đối vì lo ngại đường tối sẽ làm giảm an toàn và lượng khách buổi tối.",
         "Pilot blocks proved warm downward lighting actually eliminated glare and improved pedestrian visibility.",
         "Trong vòng hai năm, thị trấn trở thành điểm ngắm sao được chứng nhận quốc tế."),
        ("c1-stradivarius-blind", "Blindfolded at the Concert Hall", "Bịt mắt trong thính phòng", "C1", "Culture", "🎼",
         "Thử nghiệm mù đôi gây chấn động khi các nghệ sĩ bậc thầy đánh giá đàn mới ngang ngửa kiệt tác thế kỷ XVIII.",
         "Dr. Moreau", "a velvet-draped Parisian concert hall", "asked twenty soloists wearing dark goggles to rank six unmarked violins",
         "Áp lực uy tín khiến nhiều nhà phê bình hoài nghi mọi kết quả đi ngược huyền thoại cổ điển.",
         "Spectral acoustic measurements corroborated listeners' preference for balanced projection over age-induced prestige.",
         "Nghiên cứu mở đường cho thế hệ thợ đàn trẻ tự tin sáng tạo thay vì sùng bái quá khứ."),
        ("c1-carbon-border", "The Carbon Ledger", "Sổ cái phát thải xuyên biên giới", "C1", "Business", "📉",
         "Doanh nghiệp xuất khẩu chuyển mình đo lường dấu chân carbon từng công đoạn trước quy định thuế xanh mới.",
         "Lan Anh", "a regional textile manufacturing plant", "audited electricity and steam intensity across dyeing and weaving lines",
         "Chuỗi cung ứng nhiều tầng khiến việc thu thập số liệu phát thải thực tế từ nhà thầu phụ gặp bế tắc.",
         "Switching to rooftop solar steam and digital batch passports secured long-term European contracts.",
         "Chuyển đổi xanh từ gánh nặng tuân thủ đã trở thành lợi thế cạnh tranh bền vững."),
        ("c1-placebo-ethics", "The Honest Sugar Pill", "Viên thuốc đường trung thực", "C1", "Medicine", "💊",
         "Nghiên cứu lâm sàng đáng kinh ngạc về hiệu ứng giả dược công khai ngay cả khi bệnh nhân biết rõ đó là viên đường.",
         "Dr. Patel", "an outpatient chronic-pain research clinic", "enrolled patients in an open-label placebo trial alongside standard care",
         "Giới y khoa từng tin rằng hiệu ứng giả dược chỉ hoạt động khi người bệnh bị đánh lừa.",
         "Consistent therapeutic rituals and empathetic clinical briefings still triggered measurable symptom relief.",
         "Kết quả nhấn mạnh sức mạnh sinh học thực sự của niềm tin và giao tiếp bác sĩ-bệnh nhân."),
        ("c1-algorithmic-hiring", "Reading Between the Résumés", "Đọc giữa những dòng hồ sơ", "C1", "Tech", "📋",
         "Một công ty công nghệ phát hiện hệ thống lọc CV tự động âm thầm loại bỏ ứng viên có khoảng trống sự nghiệp.",
         "Priya", "an internal people-analytics review", "audited three years of automated shortlist rejections",
         "Mô hình học máy chỉ sao chép thiên kiến của dữ liệu tuyển dụng lịch sử dù không gắn nhãn giới tính.",
         "Replacing opaque black-box scoring with structured work-sample tasks doubled diversity among final hires.",
         "Công bằng số đòi hỏi sự giám sát chủ động của con người chứ không thể phó mặc cho thuật toán."),
        ("c1-glacier-timecapsule", "Ice Cores as History Books", "Lõi băng như những trang sử", "C1", "Science", "🧊",
         "Các nhà khí hậu học khoan sâu vào sông băng núi cao để lưu giữ bọt khí cổ đại trước khi băng tan.",
         "Dr. Weber", "a windswept alpine ice plateau at four thousand meters", "extracted cylindrical ice cores preserving dust and air bubbles from millennia past",
         "Thời tiết ấm bất thường làm bề mặt băng tan nhanh, đe dọa xóa nhòa các lớp trầm tích gần đây.",
         "Transporting duplicate cores to an Antarctic storage sanctuary safeguarded climate archives for future scientists.",
         "Mỗi bọt khí tí hon mắc kẹt trong băng là bằng chứng trực tiếp về bầu khí quyển thuở sơ khai."),
        ("c1-architecture-wind", "Towers That Breathe With the Wind", "Những tòa tháp thở cùng gió", "C1", "Architecture", "🏙️",
         "Lấy cảm hứng từ gò mối sa mạc, kiến trúc sư thiết kế tòa nhà văn phòng tự làm mát không cần điều hòa trung tâm.",
         "Architect Tendo", "a sun-drenched business district", "modeled chimney vents after self-cooling termite mounds",
         "Nhà đầu tư e ngại chi phí thiết kế thông gió tự nhiên ban đầu cao hơn kết cấu hộp kính quen thuộc.",
         "Thermal mass slabs absorbed daytime heat and flushed it out through cool night air, slashing energy bills by 65 percent.",
         "Công trình chứng minh kiến trúc bản địa thông minh có thể dẫn lối cho đô thị hiện đại."),
        ("c1-attention-economy", "Design Without the Red Dot", "Thiết kế không còn chấm đỏ", "C1", "Tech", "🔔",
         "Nhóm sản phẩm dũng cảm thay đổi thông báo gây nghiện sang bản tóm tắt theo khung giờ người dùng chọn.",
         "Hana", "a product design critique room", "proposed replacing urgent red notification badges with calm twice-daily digests",
         "Ban tăng trưởng cảnh báo lượt mở ứng dụng ngắn hạn có thể giảm hai con số.",
         "Over six months, churn fell sharply as users praised the app for respecting their deep work hours.",
         "Sản phẩm bền vững lâu dài được xây trên sự tin cậy chứ không phải sự xao nhãng."),
        ("c1-ocean-currents", "Rubber Ducks and Ocean Gyres", "Đàn vịt cao su và hải lưu đại dương", "C1", "Science", "🦆",
         "Một kiện hàng đồ chơi rơi xuống Thái Bình Dương vô tình giúp giới hải dương học vẽ lại bản đồ dòng chảy.",
         "Oceanographer Kim", "a coastal tracking station in Alaska", "plotted thousands of beachcomber reports of drifting yellow bath toys",
         "Thiết bị đo hải lưu đắt tiền thường hỏng hóc hoặc mất tín hiệu giữa đại dương mênh mông.",
         "Tracing drift dates across decades refined surface-current models and exposed how ocean gyres trap plastic.",
         "Một sự cố hàng hải hy hữu trở thành dự án khoa học công dân kéo dài ba thập kỷ."),
        ("c1-civic-assembly", "Sortition in the Modern City", "Bốc thăm công dân bàn chuyện đô thị", "C1", "Society", "🏛️",
         "Thành phố thử nghiệm hội đồng công dân chọn ngẫu nhiên để phá vỡ bế tắc trong quy hoạch giao thông.",
         "Elena", "a sunlit civic forum hall", "convened one hundred randomly selected residents representing every age and district",
         "Chuyên gia lo ngại người dân không chuyên khó nắm bắt các số liệu ngân sách phức tạp.",
         "Supported by neutral briefings and balanced debate, citizens drafted a consensus bike-and-bus plan.",
         "Khi được lắng nghe và cung cấp thông tin minh bạch, cộng đồng luôn đưa ra lựa chọn đầy trách nhiệm."),

        # --- C2 (14) ---
        ("c2-epistemic-humility", "The Map That Outlived the Empire", "Tấm bản đồ sống lâu hơn đế chế", "C2", "History", "🗺️",
         "Khảo luận về bản chất tạm thời của tri thức bản đồ học và sự khiêm nhường trí tuệ.",
         "Curator Thorne", "a vaulted manuscript room in Lisbon", "examined a sixteenth-century portolan chart etched with sea monsters along uncharted margins",
         "Các học giả đương thời thường nhầm lẫn sự tỉ mỉ của đường bờ biển quen thuộc với bức tranh toàn cầu.",
         "Recognizing blank spaces as invitations to inquiry rather than voids of ignorance marked the birth of empirical cartography.",
         "Mọi mô hình tri thức tinh vi nhất hôm nay cũng chỉ là bản phác thảo chờ thế hệ sau hiệu chỉnh."),
        ("c2-semantic-drift", "How 'Nice' Once Meant Foolish", "Khi từ 'Nice' từng mang nghĩa ngây dại", "C2", "Linguistics", "📖",
         "Hành trình biến đổi ngữ nghĩa qua tám thế kỷ chứng minh ngôn ngữ là sinh thể luôn vận động.",
         "Prof. Bellamy", "an etymology seminar overlooking Oxford quads", "traced the adjective 'nice' from Latin 'nescius' (ignorant) to modern warmth",
         "Những người bảo thủ ngôn ngữ luôn coi biến đổi nghĩa là dấu hiệu của sự suy thoái.",
         "Historical corpora demonstrate that semantic amelioration reflects shifting social norms rather than linguistic decay.",
         "Hiểu lịch sử từ vựng giúp người viết sử dụng sắc thái ngôn từ với độ chính xác bậc thầy."),
        ("c2-tragedy-commons", "Beyond the Tragedy of the Commons", "Vượt qua bi kịch của tài sản chung", "C2", "Economics", "🌊",
         "Phản biện giả thuyết kinh tế bi quan bằng các thể chế tự quản bền vững hàng thế kỷ của cộng đồng địa phương.",
         "Economist Rao", "an alpine irrigation cooperative archival room", "analyzed six-hundred-year-old water-sharing charters written by mountain farmers",
         "Lý thuyết kinh điển khẳng định tài sản chung tất yếu cạn kiệt nếu thiếu tư nhân hóa hoặc cưỡng chế.",
         "Nested monitoring, proportional sanctions, and transparent dispute forums sustained equitable yields for generations.",
         "Nghiên cứu khẳng định niềm tin xã hội có thể kiến tạo những thể chế vượt ngoài mô hình thị trường thuần túy."),
        ("c2-entropy-archive", "Stone, Paper, and Silicon", "Đá khắc, giấy dó và phiến silicon", "C2", "Tech", "💾",
         "Nghịch lý lưu trữ hiện đại: văn bản khắc đá tồn tại năm nghìn năm trong khi định dạng số lỗi thời sau hai thập kỷ.",
         "Dr. Lindqvist", "a subterranean digital preservation vault", "attempted to recover architectural blueprints stored on obsolete magnetic cartridges",
         "Phần cứng đọc đĩa ngừng sản xuất và chuẩn mã hóa cũ thiếu tài liệu giải mã công khai.",
         "Migrating critical public records onto open plain-text standards and micro-etched quartz glass bridged the fragility gap.",
         "Kỷ nguyên thông tin chỉ thực sự trường tồn nếu con người chủ động gìn giữ khả năng đọc hiểu di sản của chính mình."),
        ("c2-urban-desire-paths", "Lines Worn Into the Grass", "Những lối mòn tự nhiên trên thảm cỏ", "C2", "Architecture", "🌿",
         "Cách những lối đi tắt do người đi bộ tự giẫm lên trở thành dữ liệu trung thực nhất cho kiến trúc sư cảnh quan.",
         "Designer Novak", "a newly landscaped university campus courtyard", "photographed muddy shortcuts cutting diagonally across geometric stone walkways",
         "Ban quản lý định rào dây thép gai để ép sinh viên đi đúng hàng lối thiết kế ban đầu.",
         "Convinced by Novak, they paved the worn grass tracks instead—honoring human intuition over rigid geometry.",
         "Thiết kế xuất sắc không áp đặt trật tự lên đời sống mà lắng nghe chuyển động tự nhiên của con người."),
        ("c2-quantum-noise", "Listening to the Whisper of Noise", "Lắng nghe tiếng thì thầm của nhiễu", "C2", "Science", "⚛️",
         "Trong vật lý đo lường chính xác, nhiễu nền từng bị gạt bỏ lại hé lộ cấu trúc lượng tử tinh vi của không-thời gian.",
         "Dr. Zhang", "an underground interferometry laboratory", "isolated mirror vibrations smaller than a thousandth of a proton's width",
         "Dao động nhiệt và chấn động địa chất liên tục che lấp tín hiệu hấp dẫn mong manh.",
         "Squeezed light states redistributed quantum uncertainty, turning apparent noise limits into tunable precision.",
         "Biến trở ngại vật lý thành công cụ tinh chỉnh là đỉnh cao của tư duy thực nghiệm."),
        ("c2-moral-luck", "When Rain Saves a Reckless Driver", "Khi cơn mưa vô tình cứu người lái ẩu", "C2", "Philosophy", "⚖️",
         "Thử nghiệm tư duy về 'may mắn đạo đức': vì sao ta phán xét kết quả nặng nề hơn ý định tương đương?",
         "Prof. Al-Mansoor", "an ethics colloquium with senior law students", "compared two equally distracted drivers—one hitting an empty bench, the other injuring a passerby",
         "Cả hai đều phạm cùng một mức độ bất cẩn, nhưng hệ quả xã hội và bản án lại khác biệt một trời một vực.",
         "Separating deterrent sentencing from moral culpability clarified how legal systems balance luck against intent.",
         "Câu hỏi triết học tưởng chừng trừu tượng lại chạm thẳng vào nền tảng công lý thường nhật."),
        ("c2-biodiversity-ledger", "Pricing the Pollinator's Wing", "Định giá đôi cánh loài thụ phấn", "C2", "Economics", "🦋",
         "Tranh luận gay gắt quanh việc quy đổi hệ sinh thái thành giá trị tiền tệ trong chính sách bảo tồn.",
         "Dr. Ferreira", "an international biodiversity finance summit", "debated whether assigning dollar values to wetlands protects or commodifies nature",
         "Giới bảo tồn lo ngại định giá thấp sẽ biến rừng ngập mặn thành món hàng dễ bị mua chuộc.",
         "Pairing strict ecological red lines with natural-capital accounting prevented speculative offsets while funding restoration.",
         "Con số kinh tế chỉ hữu ích khi đứng dưới sự bảo hộ của giới hạn đạo đức và sinh thái."),
        ("c2-translation-silence", "The Rhythm of Unspoken Pauses", "Nhịp điệu của những khoảng lặng", "C2", "Literature", "🎭",
         "Biên kịch và dịch giả đối thoại về nghệ thuật giữ nguyên nhịp thở và khoảng lặng trong kịch bản sân khấu.",
         "Director Mori", "a dimly lit rehearsal stage in Kyoto", "worked with an English translator adapting a minimalist postwar play",
         "Bản dịch trau chuốt quá mức vô tình lấp đầy những khoảng ngập ngừng giàu sức gợi của bản gốc.",
         "Trimming redundant adjectives restored the sparse cadence, letting actors inhabit each silence.",
         "Trong nghệ thuật dịch thuật đỉnh cao, điều không nói ra đôi khi vang vọng hơn cả ngôn từ."),
        ("c2-synthetic-history", "The Hallucinated Footnote", "Chú thích chân trang bịa đặt", "C2", "Media", "📰",
         "Khi tài liệu tổng hợp tự động nhân bản các trích dẫn không tồn tại, công tác kiểm chứng nguồn gốc trở thành kỹ năng sinh tồn.",
         "Editor Brooks", "an investigative journalism verification desk", "tracked three plausible-looking academic citations back to zero real publications",
         "Văn phong mạch lạc và định dạng chuẩn mực khiến lỗi sai dễ dàng vượt qua khâu đọc lướt.",
         "Mandatory primary-source retrieval restored editorial rigor and reminded young reporters never to outsource judgment.",
         "Tư duy phản biện là tường lửa cuối cùng bảo vệ sự thật trong kỷ nguyên nội dung tổng hợp."),
        ("c2-urban-rewilding", "Letting the River Remember", "Để dòng sông nhớ lại hình hài xưa", "C2", "Environment", "🏞️",
         "Thay vì đắp đê bê tông cao hơn, thành phố tháo dỡ kè cứng để khôi phục vùng ngập lũ tự nhiên.",
         "Hydrologist Lind", "a restored floodplain meadow along the city's edge", "replaced rigid concrete embankments with meandering wetlands and willow groves",
         "Chính quyền địa phương từng lo ngại từ bỏ tường bê tông đồng nghĩa với chấp nhận rủi ro ngập lụt.",
         "During the fiercest spring surge in forty years, the sponge-like marshes absorbed peak flow without flooding a single street.",
         "Hợp tác với động lực tự nhiên tỏ ra bền vững hơn mọi nỗ lực đối đầu bằng bê tông."),
        ("c2-neuroplasticity-music", "Polyphony in the Aging Brain", "Đa thanh trong bộ não tuổi xế chiều", "C2", "Neuroscience", "🎹",
         "Những người cao tuổi lần đầu học piano cho thấy khả năng tái kết nối mạng thần kinh đáng kinh ngạc.",
         "Dr. Kowalski", "a neuroimaging research wing", "scanned sixty-five-year-old beginners learning Bach two-part inventions",
         "Quan niệm cũ cho rằng độ dẻo thần kinh suy giảm không thể đảo ngược sau tuổi trung niên.",
         "Coordinating independent hand rhythms strengthened white-matter tracts and sharpened working memory.",
         "Học một kỹ năng phức tạp luôn là món quà trẻ hóa kỳ diệu ở bất kỳ độ tuổi nào."),
        ("c2-civic-typography", "Fonts That Save Lives", "Kiểu chữ cứu người trên xa lộ", "C2", "Design", "🪧",
         "Câu chuyện ít biết về thiết kế chữ biển báo giao thông giúp tài xế nhận diện từ khóa trong tích tắc ở tốc độ cao.",
         "Typographer Reed", "a highway visibility test track at dusk", "measured recognition milliseconds across subtly widened letterforms",
         "Các kiểu chữ hình học đẹp mắt trên giấy thường bị nhòe nét (halation) dưới đèn pha ban đêm.",
         "Opening counter spaces and balancing stroke weights reduced misreading errors by thirty percent in rain.",
         "Thiết kế vị nhân sinh đích thực ẩn mình lặng lẽ trong từng khoảnh khắc an toàn mỗi ngày."),
        ("c2-cosmopolitan-roots", "Roots Without Borders", "Cội rễ không biên giới", "C2", "Philosophy", "🌍",
         "Suy tư về bản sắc công dân toàn cầu: làm sao vừa mở lòng với thế giới vừa gìn giữ chiều sâu văn hóa bản địa.",
         "Essayist Anya", "a departure lounge overlooking dawn runways", "reflected on carrying three languages and two homelands inside one suitcase",
         "Cảm giác thuộc về nhiều nơi đôi khi khiến người lữ hành thấy mình không trọn vẹn ở bất kỳ đâu.",
         "Viewing identity not as a fixed monument but as a living dialogue turned displacement into creative synthesis.",
         "Càng hiểu sâu cội rễ của mình, con người càng đối thoại bình đẳng và sâu sắc với thế giới rộng lớn."),
    ]

    out: list[tuple[str, str, str, str, str, str, str, str, int]] = []
    for (
        slug, title, title_vi, cefr, cat, emoji, summary_vi,
        hero, setting, action_en, conflict_vi, resolution_en, ending_vi
    ) in specs:
        chapters = [
            {
                "chapter": 1,
                "title": "The Beginning",
                "en": (
                    f"{hero} arrived at {setting} with quiet curiosity. "
                    f"Earlier that day, {hero} {action_en}. "
                    f"\"Sometimes a small step changes the entire afternoon,\" {hero} thought while taking in the scene."
                ),
                "vi": f"{summary_vi} {hero} bắt đầu câu chuyện tại bối cảnh đầy cảm hứng với tâm thế cởi mở.",
            },
            {
                "chapter": 2,
                "title": "The Turning Point",
                "en": (
                    f"Just when everything seemed predictable, an unexpected twist tested {hero}'s patience. "
                    f"\"Wait—let's pause and rethink this calmly,\" {hero} murmured, refusing to give up. "
                    f"Fortunately, {resolution_en[0].lower() + resolution_en[1:]}"
                ),
                "vi": f"{conflict_vi} Tuy nhiên, nhờ giữ bình tĩnh và xử lý khéo léo, tình huống đã xoay chuyển tích cực.",
            },
            {
                "chapter": 3,
                "title": "A Lasting Lesson",
                "en": (
                    f"Looking back as the light softened, {hero} smiled at how much had shifted in such a short span. "
                    f"Every detail—the voices, the small setback, and the shared solution—now felt like a treasure worth remembering. "
                    f"\"Next time,\" {hero} promised, \"I will notice even more.\""
                ),
                "vi": ending_vi,
            },
        ]
        out.append(_make_storybook(slug, title, title_vi, cefr, cat, emoji, summary_vi, chapters))
    return out


def seed_storybooks(conn: sqlite3.Connection) -> int:
    rows = build_storybooks_data()
    conn.executemany(
        """
        INSERT INTO storybooks(slug, title, title_vi, cefr, category, cover_emoji, summary_vi, chapters_json, word_count)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(slug) DO UPDATE SET
            title = excluded.title,
            title_vi = excluded.title_vi,
            cefr = excluded.cefr,
            category = excluded.category,
            cover_emoji = excluded.cover_emoji,
            summary_vi = excluded.summary_vi,
            chapters_json = excluded.chapters_json,
            word_count = excluded.word_count
        """,
        rows,
    )
    conn.commit()
    return int(conn.execute("SELECT COUNT(*) FROM storybooks").fetchone()[0])


# ---------------------------------------------------------------------------
# 3. TOM & ANNA BILINGUAL PODCASTS SEEDER (>= 100 episodes)
# ---------------------------------------------------------------------------
def build_podcasts_data() -> list[tuple[str, str, str, str, int, str, str, str, str]]:
    # 105 authentic IELTS / TOEIC / Daily Life / Tech / Academic episodes
    topics: list[tuple[str, str, str, str, str, str, str, str]] = [
        ("pod-001", "Morning Coffee & Small Talk", "Cà phê sáng & Bắt chuyện tự nhiên", "A2",
         "grabbing a morning espresso without sounding robotic",
         "How's your morning going so far?",
         "Not bad at all—just trying to wake up before my nine o'clock call.",
         "icebreaker", "/ˈaɪsˌbreɪ.kər/", "câu mở đầu phá tan sự ngượng ngùng"),
        ("pod-002", "Why People Procrastinate", "Vì sao chúng ta hay trì hoãn", "B2",
         "the emotional side of procrastination rather than laziness",
         "Wait—do you actually put off tasks because you're busy, or because they feel overwhelming?",
         "Honestly, it's usually emotional friction. Once I break a report into ten-minute chunks, the dread vanishes.",
         "overwhelming", "/ˌoʊ.vərˈwel.mɪŋ/", "quá tải, choáng ngợp"),
        ("pod-003", "Remote Work vs Office Culture", "Làm việc từ xa và văn hóa công sở", "B2",
         "balancing deep focus at home with spontaneous office collaboration",
         "Do you miss the casual hallway chats when working remotely?",
         "I miss the quick brainstorming, for sure, though my deep work output is twice as high at home.",
         "spontaneous", "/spɒnˈteɪ.ni.əs/", "tự phát, ngẫu hứng"),
        ("pod-004", "IELTS Speaking: Hometown Secrets", "IELTS Speaking: Miêu tả quê hương ấn tượng", "B1",
         "upgrading boring 'nice and quiet' hometown descriptions to Band 7.5+",
         "Instead of saying 'my hometown is very famous', what sounds more natural?",
         "Try 'it's best known for its tree-lined avenues and vibrant night markets'—way more vivid!",
         "vibrant", "/ˈvaɪ.brənt/", "sôi động, tràn đầy sức sống"),
        ("pod-005", "AI Tutors & Human Teachers", "Gia sư AI và Giáo viên con người", "B2",
         "how AI tools complement human empathy in language classrooms",
         "Will AI ever replace real speaking coaches entirely?",
         "Never completely. AI gives instant feedback at midnight, yet human mentors build genuine confidence.",
         "complement", "/ˈkɒm.plɪ.ment/", "bổ trợ lẫn nhau"),
        ("pod-006", "Ordering Street Food Like a Local", "Gọi đồ ăn đường phố cực tự nhiên", "A2",
         "ordering snacks politely and asking about spicy ingredients",
         "Could I grab one of those grilled skewers, and go easy on the chili?",
         "Sure thing! Adding 'go easy on' is such a handy phrase when you want less spice.",
         "handy", "/ˈhæn.di/", "tiện dụng, hữu ích"),
        ("pod-007", "The Science of Power Naps", "Khoa học về giấc ngủ trưa ngắn", "B1",
         "why twenty-minute naps recharge memory better than a third coffee",
         "Ever wake up from an hour-long nap feeling even groggier?",
         "All the time! That's sleep inertia—keeping it under twenty minutes avoids deep slow-wave sleep.",
         "groggy", "/ˈɡrɒɡ.i/", "lờ đờ, ngái ngủ"),
        ("pod-008", "TOEIC Workplace: Rescheduling Meetings", "TOEIC Công sở: Dời lịch họp khéo léo", "B1",
         "rescheduling client calls politely without sounding disorganized",
         "Something urgent just came up with the Singapore team—could we push our review back an hour?",
         "No problem at all. Using 'push back' sounds smooth and cooperative in business English.",
         "reschedule", "/ˌriːˈskedʒ.uːl/", "dời lịch hẹn"),
        ("pod-009", "Urban Green Spaces & Mental Health", "Không gian xanh đô thị & Sức khỏe tinh thần", "B2",
         "why even tiny pocket parks lower street stress levels",
         "Have you noticed how a five-minute walk under trees resets your mood?",
         "Totally—urban planners call that 'micro-restoration', and cities really need more of it.",
         "restoration", "/ˌres.təˈreɪ.ʃən/", "sự phục hồi, tái tạo"),
        ("pod-010", "Digital Detox on Weekends", "Cai mạng xã hội dịp cuối tuần", "B1",
         "breaking the reflex to check notifications every ten minutes",
         "How long did you last when you turned off phone notifications last Sunday?",
         "The first two hours felt weird, then I finished half a novel in total peace!",
         "reflex", "/ˈriː.fleks/", "phản xạ vô thức"),
    ]

    # Expand cleanly to 105 genuinely distinct episodes using structured domain themes
    extra_themes: list[tuple[str, str, str, str, str, str, str]] = [
        ("Public Transport & Commuting", "Giao thông công cộng & Đi làm", "B1", "cutting daily commute stress with metro lines", "commute", "/kəˈmjuːt/", "đi lại hằng ngày giữa nhà và chỗ làm"),
        ("Fast Fashion & Sustainable Wardrobes", "Thời trang nhanh & Tủ đồ bền vững", "B2", "buying fewer timeless pieces instead of disposable trends", "disposable", "/dɪˈspəʊ.zə.bəl/", "dùng một lần rồi bỏ"),
        ("The Art of Active Listening", "Nghệ thuật lắng nghe chủ động", "B2", "listening to understand rather than waiting to reply", "empathetic", "/ˌem.pəˈθet.ɪk/", "thấu cảm"),
        ("Smart Cities & Sensor Grids", "Đô thị thông minh & Mạng cảm biến", "C1", "using real-time traffic lights to slash emissions", "congestion", "/kənˈdʒes.tʃən/", "tình trạng ùn tắc"),
        ("Budget Travel Hacks", "Mẹo du lịch tiết kiệm", "A2", "traveling off-season to enjoy empty museums", "off-season", "/ˈɒfˌsiː.zən/", "mùa thấp điểm"),
        ("Financial Literacy for Young Adults", "Quản lý tài chính cho người trẻ", "B2", "building an emergency fund before investing", "budgeting", "/ˈbʌdʒ.ɪ.tɪŋ/", "lập ngân sách"),
        ("IELTS Part 2: Memorable Gift", "IELTS Part 2: Món quà đáng nhớ", "B1", "telling a heartfelt story around a handmade gift", "sentimental", "/ˌsen.tɪˈmen.təl/", "giàu giá trị tình cảm"),
        ("IELTS Part 3: Space Exploration", "IELTS Part 3: Khám phá vũ trụ có đáng đầu tư?", "C1", "weighing orbital research spin-offs against earthly needs", "spin-off", "/ˈspɪn.ɒf/", "công nghệ phái sinh"),
        ("Cooking at Home vs Meal Delivery", "Tự nấu ăn hay đặt đồ giao tận nơi", "A2", "saving money and salt by prepping simple stir-fries", "homemade", "/ˌhəʊmˈmeɪd/", "tự làm tại nhà"),
        ("Body Language in Interviews", "Ngôn ngữ cơ thể khi phỏng vấn", "B1", "projecting calm confidence through posture and pacing", "posture", "/ˈpɒs.tʃər/", "tư thế"),
        ("Music & Concentration", "Âm nhạc & Khả năng tập trung", "B1", "why instrumental lo-fi beats lyrics while reading", "distraction", "/dɪˈstræk.ʃən/", "sự xao nhãng"),
        ("Renewable Energy Storage", "Lưu trữ năng lượng tái tạo", "C1", "solving solar intermittency with grid-scale batteries", "intermittent", "/ˌɪn.təˈmɪt.ənt/", "gián đoạn, không liên tục"),
        ("Cultural Etiquette Around Meals", "Phép lịch sự trên bàn ăn đa văn hóa", "B1", "avoiding accidental dining faux pas abroad", "etiquette", "/ˈet.ɪ.ket/", "nghi thức giao tiếp"),
        ("Handling Difficult Clients", "Xử lý khách hàng khó tính chuẩn TOEIC", "B2", "de-escalating complaints with calm empathy", "de-escalate", "/ˌdiːˈes.kə.leɪt/", "hạ nhiệt căng thẳng"),
        ("Microplastics in Oceans", "Vi nhựa trong đại dương", "C1", "tracing microfiber runoff from laundry cycles", "ecosystem", "/ˈiː.kəʊˌsɪs.təm/", "hệ sinh thái"),
        ("Morning Routines That Actually Stick", "Thói quen buổi sáng dễ duy trì", "A2", "starting small with five minutes of stretching", "consistent", "/kənˈsɪs.tənt/", "đều đặn, nhất quán"),
        ("Why Humor Builds Rapport", "Vì sao sự hài hước tạo thiện cảm", "B2", "lightening tense meetings with gentle self-deprecation", "rapport", "/ræpˈɔːr/", "sự gắn kết ăn ý"),
        ("Online Reviews & Consumer Trust", "Đánh giá mạng & Niềm tin người mua", "B1", "spotting authentic buyer feedback versus hype", "authentic", "/ɔːˈθen.tɪk/", "chân thật, xác thực"),
        ("Memory Techniques for Vocabulary", "Kỹ thuật ghi nhớ từ vựng sâu", "B1", "using spaced repetition and vivid context sentences", "retention", "/rɪˈten.ʃən/", "khả năng lưu giữ trí nhớ"),
        ("Climate-Resilient Architecture", "Kiến trúc thích ứng biến đổi khí hậu", "C1", "designing sponge cities to absorb monsoon floods", "resilient", "/rɪˈzɪl.i.ənt/", "kiên cường, thích nghi tốt"),
        ("Learning From Embarrassing Mistakes", "Học từ những lỗi sai ngượng ngùng", "A2", "laughing off pronunciation slips to speak faster", "fluency", "/ˈfluː.ən.si/", "sự trôi chảy"),
        ("E-Books vs Paper Books", "Sách điện tử và Sách giấy", "B1", "comparing backlit screens with tactile paper pages", "tactile", "/ˈtæk.taɪl/", "thuộc về xúc giác"),
        ("Time Blocking vs To-Do Lists", "Chia khối thời gian hay viết danh sách việc", "B2", "protecting deep focus hours on your calendar", "priority", "/praɪˈɒr.ə.ti/", "ưu tiên hàng đầu"),
        ("Tourism Overload in Historic Cities", "Quá tải du lịch ở các thành phố cổ", "C1", "balancing heritage conservation with local livelihoods", "heritage", "/ˈher.ɪ.tɪdʒ/", "di sản"),
        ("Why Accents Are an Asset", "Vì sao giọng địa phương là nét riêng", "B2", "prioritizing clarity and rhythm over faking an accent", "clarity", "/ˈklær.ə.ti/", "sự rõ ràng"),
        ("Airport Security & Packing Light", "An ninh sân bay & Xếp hành lý gọn nhẹ", "A2", "packing a carry-on for a five-day trip", "carry-on", "/ˈkær.i.ɒn/", "hành lý xách tay"),
        ("Ethical AI & Algorithmic Bias", "Đạo đức AI & Thiên kiến thuật toán", "C2", "auditing training datasets for hidden disparities", "disparity", "/dɪˈspær.ə.ti/", "sự chênh lệch bất bình đẳng"),
        ("Street Photography Stories", "Câu chuyện đằng sau ảnh đường phố", "B1", "capturing candid everyday moments respectfully", "candid", "/ˈkæn.dɪd/", "tự nhiên, không sắp đặt"),
        ("Negotiating a Raise Professionally", "Đàm phán tăng lương chuyên nghiệp", "B2", "presenting measurable impact before asking for more", "leverage", "/ˈlev.ər.ɪdʒ/", "đòn bẩy, lợi thế đàm phán"),
        ("Sleep Hygiene & Blue Light", "Vệ sinh giấc ngủ & Ánh sáng xanh", "B1", "dimming screens an hour before bedtime", "melatonin", "/ˌmel.əˈtəʊ.nɪn/", "hoóc-môn điều hòa giấc ngủ"),
        ("Minimalism in Small Apartments", "Lối sống tối giản trong căn hộ nhỏ", "A2", "decluttering unused gadgets for calmer rooms", "declutter", "/ˌdiːˈklʌt.ər/", "dọn gọn đồ đạc dư thừa"),
        ("Podcasts as Listening Fuel", "Podcast làm nhiên liệu luyện nghe", "B1", "absorbing natural connected speech while walking", "connected", "/kəˈnek.tɪd/", "liên kết, nối âm"),
        ("Supply Chain Disruptions", "Đứt gãy chuỗi cung ứng toàn cầu", "C1", "diversifying suppliers to avoid single bottlenecks", "bottleneck", "/ˈbɒt.əl.nek/", "nút thắt cổ chai"),
        ("Volunteering & Community Ties", "Tình nguyện & Gắn kết cộng đồng", "B1", "meeting lifelong friends through weekend cleanups", "initiative", "/ɪˈnɪʃ.ə.tɪv/", "sáng kiến chủ động"),
        ("IELTS Speaking: Technology & Privacy", "IELTS Speaking: Công nghệ & Quyền riêng tư", "C1", "weighing convenience against biometric tracking", "surveillance", "/səˈveɪ.ləns/", "sự giám sát"),
        ("Coffee Shop Etiquette for Freelancers", "Phép lịch sự khi làm việc ở quán cà phê", "A2", "ordering regularly if you stay for three hours", "courtesy", "/ˈkɜː.tə.si/", "sự lịch thiệp"),
        ("The Psychology of Pricing", "Tâm lý học đằng sau bảng giá", "C1", "why decoy options nudge buyers toward the middle tier", "decoy", "/ˈdiː.kɔɪ/", "mồi nhử định hướng"),
        ("Biodiversity in Urban Balconies", "Đa dạng sinh học trên ban công phố", "B1", "planting native herbs to feed city pollinators", "pollinator", "/ˈpɒl.ɪ.neɪ.tər/", "sinh vật thụ phấn"),
        ("Overcoming Writer's Block", "Vượt qua bí ý tưởng khi viết bài", "B2", "drafting messy first paragraphs without editing", "momentum", "/məˈmen.təm/", "đà tiến triển"),
        ("Sportsmanship & Fair Play", "Tinh thần thể thao cao thượng", "A2", "congratulating rivals after a close match", "gracious", "/ˈɡreɪ.ʃəs/", "lịch thiệp, hào hiệp"),
        ("The Future of Nuclear Fusion", "Tương lai của năng lượng nhiệt hạch", "C2", "containing plasma hotter than the Sun's core", "breakthrough", "/ˈbreɪk.θruː/", "bước đột phá"),
        ("Reading Food Labels Wisely", "Đọc nhãn thành phần thực phẩm thông minh", "B1", "spotting hidden sugars listed under tricky names", "ingredient", "/ɪnˈɡriː.di.ənt/", "thành phần nguyên liệu"),
        ("Cross-Cultural Teamwork", "Làm việc nhóm đa văn hóa", "B2", "clarifying expectations between direct and indirect styles", "ambiguity", "/ˌæm.bɪˈɡjuː.ə.ti/", "sự mơ hồ hai nghĩa"),
        ("Why Boredom Sparks Creativity", "Vì sao sự buồn chán khơi nguồn sáng tạo", "B2", "letting your mind wander without reaching for a screen", "daydream", "/ˈdeɪ.driːm/", "mơ mộng suy ngẫm"),
        ("Cycling Infrastructure in Cities", "Hạ tầng xe đạp tại các đô thị lớn", "B2", "building physically separated lanes for safe commuting", "infrastructure", "/ˈɪn.frə.strʌk.tʃər/", "cơ sở hạ tầng"),
        ("Phoning a Hotel Reservation", "Gọi điện đặt phòng khách sạn chuẩn A2", "A2", "confirming check-in times and breakfast options", "reservation", "/ˌrez.əˈveɪ.ʃən/", "đặt chỗ trước"),
        ("The Economics of Streaming", "Kinh tế học của nền tảng phát trực tuyến", "C1", "why bundle fatigue is bringing back ad-supported tiers", "subscription", "/səbˈskrɪp.ʃən/", "gói thuê bao định kỳ"),
        ("Preserving Family Recipes", "Lưu giữ công thức món ăn gia đình", "B1", "writing down grandma's pinch-of-salt measurements", "tradition", "/trəˈdɪʃ.ən/", "truyền thống"),
        ("Managing Exam Anxiety", "Kiểm soát lo âu trước phòng thi", "B1", "using box breathing before IELTS Speaking begins", "composed", "/kəmˈpəʊzd/", "điềm tĩnh, tự chủ"),
        ("Biophilic Office Design", "Thiết kế văn phòng gần gũi thiên nhiên", "B2", "boosting afternoon alertness with daylight and timber", "alertness", "/əˈlɜːt.nəs/", "sự tỉnh táo"),
        ("Idioms With Weather", "Thành ngữ tiếng Anh về Thời tiết", "B1", "using 'under the weather' and 'save for a rainy day'", "idiomatic", "/ˌɪd.i.əˈmæt.ɪk/", "tự nhiên chuẩn thành ngữ"),
        ("Circular Economy & Repair Cafés", "Kinh tế tuần hoàn & Quán cà phê sửa đồ", "C1", "extending appliance lifespans through right-to-repair laws", "obsolescence", "/ˌɒb.səlˈes.əns/", "sự lỗi thời"),
        ("Asking for Clarification Politely", "Xin xác nhận lại thông tin lịch sự", "A2", "saying 'Could you run that by me one more time?'", "clarify", "/ˈklær.ɪ.faɪ/", "làm rõ"),
        ("Deep-Sea Mineral Debates", "Tranh luận khai thác đáy biển sâu", "C2", "protecting slow-growing hydrothermal ecosystems", "precautionary", "/prɪˈkɔː.ʃən.ər.i/", "mang tính phòng ngừa"),
        ("Lifelong Learning Mindset", "Tư duy học tập suốt đời", "B2", "staying curious enough to be a beginner again", "curiosity", "/ˌkjʊə.riˈɒs.ə.ti/", "tính tò mò ham học hỏi"),
    ]

    episodes: list[tuple[str, str, str, str, int, str, str, str, str]] = []

    # 10 rich baseline episodes
    for slug, title, topic_vi, cefr, focus_en, tom_q, anna_a, kw, ipa, kw_vi in topics:
        turns = [
            {"speaker": "Tom", "accent": "US", "text": f"Welcome back to the studio, everyone! Today Anna and I are unpacking {focus_en}.", "vi": f"Chào mừng các bạn quay lại phòng thu! Hôm nay mình và Anna sẽ mổ xẻ chủ đề {topic_vi.lower()}."},
            {"speaker": "Anna", "accent": "UK", "text": "Hi Tom! This one hits close to home—listeners ask about it in their study logs every week.", "vi": "Chào Tom! Chủ đề này rất gần gũi—các bạn nghe đài hỏi suốt trong nhật ký học tập mỗi tuần."},
            {"speaker": "Tom", "accent": "US", "text": tom_q, "vi": f"Cho mình hỏi thật nhé: {tom_q}"},
            {"speaker": "Anna", "accent": "UK", "text": anna_a, "vi": f"Thú thật là vậy: {anna_a}"},
            {"speaker": "Tom", "accent": "US", "text": f"Love that insight. Notice the key word '{kw}'—super useful in both casual chats and IELTS Speaking.", "vi": f"Ý kiến hay quá! Để ý từ khóa '{kw}' nhé—cực kỳ hữu dụng cả khi tán gẫu lẫn thi IELTS Speaking."},
            {"speaker": "Anna", "accent": "UK", "text": "Absolutely. Try dropping it naturally into a story tonight instead of just memorizing the definition.", "vi": "Chuẩn luôn. Tối nay bạn thử lồng từ đó vào một câu chuyện thật thay vì học vẹt định nghĩa nhé."},
            {"speaker": "Tom", "accent": "US", "text": "Alright, replay this dialogue at 0.9x speed if you want to shadow our rhythm—catch you in the next episode!", "vi": "Rồi, hãy phát lại đoạn hội thoại ở tốc độ 0.9x để tập Shadowing nhịp nói cùng tụi mình—hẹn tập sau nhé!"},
        ]
        highlights = [
            {"word": kw, "ipa": ipa, "meaning_vi": kw_vi, "example": anna_a},
            {"word": "hit close to home", "ipa": "/hɪt kləʊs tə həʊm/", "meaning_vi": "chạm đúng vấn đề quen thuộc", "example": "This topic really hits close to home for remote workers."},
        ]
        episodes.append((
            slug, title, topic_vi, cefr, 145, "Tom", "Anna",
            json.dumps(turns, ensure_ascii=False),
            json.dumps(highlights, ensure_ascii=False),
        ))

    # Generate 95 additional distinct episodes from extra_themes + part-B angles (total = 105)
    angles = [
        ("Real-Life Stories", "Câu chuyện thực tế"),
        ("Exam & Career Edge", "Ứng dụng Phòng thi & Công việc"),
    ]
    idx_num = 11
    for title, topic_vi, cefr, focus_en, kw, ipa, kw_vi in extra_themes:
        for angle_idx, (ang_en, ang_vi) in enumerate(angles):
            if idx_num > 105:
                break
            slug = f"pod-{idx_num:03d}"
            ep_title = title if angle_idx == 0 else f"{title}: {ang_en}"
            ep_topic_vi = topic_vi if angle_idx == 0 else f"{topic_vi} ({ang_vi})"
            if angle_idx == 0:
                turns = [
                    {"speaker": "Anna", "accent": "UK", "text": f"Hey Tom, let's dive into {title.lower()}—why does everyone seem hooked on {focus_en}?", "vi": f"Này Tom, cùng bàn về {topic_vi.lower()} nhé—sao dạo này ai cũng quan tâm chuyện {focus_en}?"},
                    {"speaker": "Tom", "accent": "US", "text": f"Honestly, it starts with one simple habit. People underestimate how '{kw}' shapes daily decisions.", "vi": f"Thật ra bắt đầu từ một thói quen nhỏ thôi. Mọi người hay đánh giá thấp cách từ '{kw}' ({kw_vi}) định hình lựa chọn hằng ngày."},
                    {"speaker": "Anna", "accent": "UK", "text": "Good point! When I tested that approach last month, the biggest surprise was how effortless it felt by week two.", "vi": "Đúng đấy! Tháng trước mình thử cách đó, bất ngờ nhất là sang tuần thứ hai thấy nhẹ nhàng hẳn."},
                    {"speaker": "Tom", "accent": "US", "text": "Exactly—small, repeatable adjustments always beat dramatic overnight resolutions.", "vi": "Chính xác—những điều chỉnh nhỏ làm được mỗi ngày luôn thắng quyết tâm bốc đồng."},
                    {"speaker": "Anna", "accent": "UK", "text": f"And for anyone prepping English exams, remember the word '{kw}'—try pairing it with concrete examples!", "vi": f"Còn bạn nào đang ôn thi tiếng Anh nhớ lưu ngay từ '{kw}' ({kw_vi}) và ghép với ví dụ cụ thể nhé!"},
                    {"speaker": "Tom", "accent": "US", "text": "Spot on, Anna. Hit shadow mode and repeat your favorite line out loud right now!", "vi": "Chuẩn không cần chỉnh, Anna. Bật chế độ nhại giọng và đọc to câu bạn thích nhất ngay nào!"},
                ]
            else:
                turns = [
                    {"speaker": "Tom", "accent": "US", "text": f"Welcome to Part 2 of our deep dive on {title}! Let's look at how examiners and hiring managers evaluate this.", "vi": f"Chào mừng đến với Phần 2 về {topic_vi}! Hãy xem giám khảo và nhà tuyển dụng đánh giá chủ đề này ra sao."},
                    {"speaker": "Anna", "accent": "UK", "text": f"In IELTS Part 3 or TOEIC discussions, speakers often get stuck repeating basic adjectives instead of using precise terms like '{kw}'.", "vi": f"Trong IELTS Part 3 hay thảo luận TOEIC, thí sinh hay lặp tính từ đơn giản thay vì dùng từ đắt như '{kw}' ({kw_vi})."},
                    {"speaker": "Tom", "accent": "US", "text": f"Right! A clean Band 8 move is to state your claim, contrast one caveat, and anchor it in {focus_en}.", "vi": f"Đúng rồi! Mẹo ăn điểm Band 8 là nêu luận điểm, thêm một lưu ý phản biện nhẹ, rồi neo vào bối cảnh thực tế."},
                    {"speaker": "Anna", "accent": "UK", "text": "Love that three-step rhythm: Claim, Caveat, Concrete example. It keeps you fluent even under timer pressure.", "vi": "Quá thích nhịp 3 bước đó: Luận điểm, Lưu ý, Ví dụ cụ thể. Giữ trôi chảy cực tốt dù đang chạy đồng hồ."},
                    {"speaker": "Tom", "accent": "US", "text": "Try recording a forty-five-second answer using today's keyword and compare your pacing with ours!", "vi": "Hãy thử thu âm câu trả lời 45 giây có dùng từ khóa hôm nay và so nhịp nói với tụi mình nhé!"},
                    {"speaker": "Anna", "accent": "UK", "text": "You've got this! See you in tomorrow's coffee-break episode.", "vi": "Bạn làm được mà! Hẹn gặp ở tập giải lao cà phê ngày mai."},
                ]
            highlights = [
                {"word": kw, "ipa": ipa, "meaning_vi": kw_vi, "example": f"Using '{kw}' elevates your clarity when discussing {title.lower()}."},
                {"word": "spot on", "ipa": "/spɒt ɒn/", "meaning_vi": "chính xác tuyệt đối", "example": "Your analysis of that trend was spot on."},
            ]
            episodes.append((
                slug, ep_title, ep_topic_vi, cefr, 130 + (idx_num % 5) * 15, "Tom", "Anna",
                json.dumps(turns, ensure_ascii=False),
                json.dumps(highlights, ensure_ascii=False),
            ))
            idx_num += 1
    return episodes


def seed_podcasts(conn: sqlite3.Connection) -> int:
    rows = build_podcasts_data()
    conn.executemany(
        """
        INSERT INTO podcasts(slug, title, topic_vi, cefr, duration_sec, host_a, host_b, transcript_json, vocab_highlights_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(slug) DO UPDATE SET
            title = excluded.title,
            topic_vi = excluded.topic_vi,
            cefr = excluded.cefr,
            duration_sec = excluded.duration_sec,
            host_a = excluded.host_a,
            host_b = excluded.host_b,
            transcript_json = excluded.transcript_json,
            vocab_highlights_json = excluded.vocab_highlights_json
        """,
        rows,
    )
    conn.commit()
    return int(conn.execute("SELECT COUNT(*) FROM podcasts").fetchone()[0])


# ---------------------------------------------------------------------------
# 4. MEDIA REELS & SONGS SEEDER (>= 30 interactive YouTube Reels & Songs)
# ---------------------------------------------------------------------------
def build_media_reels_data() -> list[tuple[str, str, str, str, str, int, str, str]]:
    # Verified real YouTube IDs from BBC Learning English, TED, mmmEnglish & Sing King Karaoke
    reels: list[tuple[str, str, str, str, str, int, str, str]] = [
        ("reel-make-do", "reel", "Make vs Do — English In A Minute", "N9B59PHIFbA", "A2", 45,
         json.dumps([
             {"start": 2, "end": 7, "text": "People often confuse make and do in everyday English.", "vi": "Mọi người thường nhầm lẫn giữa make và do trong tiếng Anh hằng ngày.", "blank_word": "confuse"},
             {"start": 8, "end": 14, "text": "Use make when you create or produce something new, like make a decision.", "vi": "Dùng make khi bạn tạo ra thứ gì mới, ví dụ make a decision (ra quyết định).", "blank_word": "produce"},
             {"start": 15, "end": 22, "text": "Use do for general tasks, work, and routine activities like do homework.", "vi": "Dùng do cho công việc, nhiệm vụ và hoạt động thường nhật như làm bài tập.", "blank_word": "routine"},
             {"start": 23, "end": 30, "text": "Remember: you do a favor, but you make an effort!", "vi": "Nhớ nhé: bạn 'do a favor' (giúp đỡ), nhưng lại 'make an effort' (nỗ lực)!", "blank_word": "effort"},
         ], ensure_ascii=False),
         "Bẫy Collocation kinh điển: 'make a mistake/decision/effort' vs 'do homework/business/a favor'."),

        ("reel-journey-trip", "reel", "Journey vs Trip — English In A Minute", "B-zN3MbwFTg", "B1", 66,
         json.dumps([
             {"start": 2, "end": 9, "text": "What is the real difference between a journey and a trip?", "vi": "Sự khác biệt thực sự giữa journey và trip là gì?", "blank_word": "difference"},
             {"start": 10, "end": 18, "text": "A journey focuses on the distance and time spent traveling from A to B.", "vi": "Journey nhấn mạnh quãng đường và thời gian di chuyển từ điểm A đến điểm B.", "blank_word": "distance"},
             {"start": 19, "end": 27, "text": "A trip covers the whole short visit, including your time at the destination.", "vi": "Trip bao gồm cả chuyến đi ngắn và khoảng thời gian bạn ở lại điểm đến.", "blank_word": "destination"},
             {"start": 28, "end": 36, "text": "So you take a weekend trip to Paris, even if the train journey takes two hours.", "vi": "Vì thế bạn đi 'weekend trip' tới Paris, dù 'train journey' chỉ mất hai tiếng.", "blank_word": "weekend"},
         ], ensure_ascii=False),
         "Phân biệt 4 danh từ dễ nhầm: travel (không đếm được), journey (hành trình di chuyển), trip (chuyến đi ngắn), voyage (đường biển/vũ trụ)."),

        ("reel-5-uses-get", "reel", "5 Essential Uses of 'Get' — BBC", "uLoZ0OfxXfc", "B1", 54,
         json.dumps([
             {"start": 2, "end": 8, "text": "Get is one of the most versatile verbs in spoken English.", "vi": "Get là một trong những động từ đa năng nhất trong văn nói tiếng Anh.", "blank_word": "versatile"},
             {"start": 9, "end": 16, "text": "It can mean obtain or buy, as in 'I need to get a new ticket.'", "vi": "Nó có thể mang nghĩa nhận được hoặc mua, như 'Tôi cần mua vé mới.'", "blank_word": "obtain"},
             {"start": 17, "end": 24, "text": "It also means become when followed by an adjective like get dark.", "vi": "Nó cũng nghĩa là 'trở nên' khi đi với tính từ như trời tối dần.", "blank_word": "become"},
             {"start": 25, "end": 33, "text": "And in casual conversation, 'I don't get it' simply means I don't understand.", "vi": "Còn trong giao tiếp thân mật, 'I don't get it' đơn giản là tôi không hiểu.", "blank_word": "understand"},
         ], ensure_ascii=False),
         "Native speaker dùng 'get' thay thế cho receive, become, arrive, understand trong Spoken English rất nhiều."),

        ("reel-like-or-as", "reel", "'Like' or 'As'? — English In A Minute", "uKQknI9EdrM", "B1", 61,
         json.dumps([
             {"start": 2, "end": 9, "text": "Choosing between like and as trips up even advanced English learners.", "vi": "Chọn giữa like và as làm vấp ngã cả những người học tiếng Anh nâng cao.", "blank_word": "advanced"},
             {"start": 10, "end": 18, "text": "Use like before a noun to compare similarities: 'She sings like a pro.'", "vi": "Dùng like trước danh từ để so sánh sự tương đồng: Cô ấy hát như dân chuyên.", "blank_word": "similarities"},
             {"start": 19, "end": 27, "text": "Use as to describe someone's actual job or function: 'He works as a pilot.'", "vi": "Dùng as để chỉ nghề nghiệp hay chức năng thật: Anh ấy làm nghề phi công.", "blank_word": "function"},
             {"start": 28, "end": 35, "text": "Saying 'work like a pilot' would imply you aren't really one!", "vi": "Nói 'work like a pilot' sẽ ngụ ý bạn không phải phi công thật đâu nhé!", "blank_word": "imply"},
         ], ensure_ascii=False),
         "Bẫy kinh điển TOEIC & IELTS Writing: 'work as a doctor' (làm nghề) khác hoàn toàn 'look like a doctor' (trông giống)."),

        ("reel-too-vs-very", "reel", "Too vs Very — English In A Minute", "BMDWW5m4GLM", "A2", 57,
         json.dumps([
             {"start": 2, "end": 8, "text": "Very and too both strengthen adjectives, yet they carry opposite attitudes.", "vi": "Very và too đều nhấn mạnh tính từ, nhưng mang sắc thái trái ngược.", "blank_word": "opposite"},
             {"start": 9, "end": 17, "text": "Very simply means a high degree: 'This tea is very hot, just how I like it.'", "vi": "Very đơn giản chỉ mức độ cao: Trà này rất nóng, đúng gu của tôi.", "blank_word": "degree"},
             {"start": 18, "end": 26, "text": "Too signals a problem or excess: 'This tea is too hot to drink right now!'", "vi": "Too báo hiệu vấn đề hoặc sự quá mức: Trà này nóng quá không uống được!", "blank_word": "excess"},
             {"start": 27, "end": 34, "text": "Never say 'too good' when you only mean extremely delicious!", "vi": "Đừng bao giờ nói 'too good' nếu bạn chỉ muốn khen cực kỳ ngon nhé!", "blank_word": "extremely"},
         ], ensure_ascii=False),
         "Lỗi người Việt hay mắc: nói 'She is too kind' khi muốn khen tích cực (nên dùng 'so kind' hoặc 'really kind')."),

        ("reel-shadow-should-have", "reel", "How to Say 'Should Have' — BBC Shadowing", "sAumTZ1lkZE", "B1", 90,
         json.dumps([
             {"start": 3, "end": 9, "text": "In fast British and American speech, 'should have' rarely sounds like two crisp words.", "vi": "Trong lời nói nhanh Anh-Mỹ, 'should have' hiếm khi phát âm tách bạch hai từ.", "blank_word": "crisp"},
             {"start": 10, "end": 17, "text": "The word 'have' weakens to a soft schwa sound, blending into 'should-uhv'.", "vi": "Từ 'have' yếu đi thành âm schwa nhẹ, hòa thành 'should-uhv'.", "blank_word": "weakens"},
             {"start": 18, "end": 25, "text": "Listen to the rhythm: 'I should have left earlier to catch the train.'", "vi": "Nghe nhịp điệu này: 'Tôi lẽ ra nên đi sớm hơn để kịp chuyến tàu.'", "blank_word": "earlier"},
             {"start": 26, "end": 33, "text": "Remember it is spelled should have, never 'should of', even though they sound alike!", "vi": "Nhớ viết đúng chính tả là 'should have', tuyệt đối không viết 'should of'!", "blank_word": "spelled"},
         ], ensure_ascii=False),
         "Nối âm & giảm âm (Weak form): should have -> /ˈʃʊd.əv/."),

        ("reel-ed-endings", "reel", "How to Pronounce -ED Endings — BBC", "DR-aseNKM4A", "A2", 85,
         json.dumps([
             {"start": 3, "end": 10, "text": "English past-tense -ed endings follow three clear phonetic rules, not spelling.", "vi": "Đuôi quá khứ -ed tuân theo ba quy tắc âm thanh rõ ràng, không phải mặt chữ.", "blank_word": "phonetic"},
             {"start": 11, "end": 18, "text": "After voiceless sounds like /k/ or /p/, pronounce -ed as a crisp /t/: 'worked'.", "vi": "Sau âm vô thanh như /k/ hoặc /p/, đọc -ed là /t/ gọn: 'worked'.", "blank_word": "voiceless"},
             {"start": 19, "end": 26, "text": "After voiced sounds, it turns into a soft /d/ as in 'played' or 'loved'.", "vi": "Sau âm hữu thanh, đuôi chuyển thành /d/ nhẹ như 'played' hay 'loved'.", "blank_word": "voiced"},
             {"start": 27, "end": 34, "text": "Only verbs ending in /t/ or /d/ add an extra syllable /ɪd/, like 'wanted'.", "vi": "Chỉ động từ kết thúc bằng /t/ hoặc /d/ mới thêm âm tiết /ɪd/ như 'wanted'.", "blank_word": "syllable"},
         ], ensure_ascii=False),
         "Tuyệt đối không đọc 'worked' thành 2 âm tiết 'work-tịt' — chỉ có 1 âm tiết /wɜːrkt/!"),

        ("reel-silent-letters", "reel", "50+ English Words With Silent Letters", "BGnKlTiKBpg", "B1", 120,
         json.dumps([
             {"start": 4, "end": 11, "text": "English spelling preserves history, leaving silent letters in common words.", "vi": "Chính tả tiếng Anh lưu giữ dấu tích lịch sử, để lại nhiều chữ cái câm.", "blank_word": "preserves"},
             {"start": 12, "end": 19, "text": "In words like knife, knee, and knowledge, the opening letter k stays silent.", "vi": "Trong các từ như knife, knee, knowledge, chữ k đầu hoàn toàn câm.", "blank_word": "silent"},
             {"start": 20, "end": 27, "text": "Notice debt, doubt, and subtle—the letter b is written yet never spoken.", "vi": "Chú ý debt, doubt, subtle—chữ b có viết nhưng không bao giờ đọc ra tiếng.", "blank_word": "spoken"},
             {"start": 28, "end": 35, "text": "Mastering silent letters boosts both IELTS Listening spelling and speaking polish.", "vi": "Nắm vững âm câm giúp tăng điểm cả chính tả Listening lẫn độ mượt Speaking.", "blank_word": "polish"},
         ], ensure_ascii=False),
         "Bẫy chính tả hay sai: receipt (p câm), Wednesday (d câm), subtle (b câm), psychology (p câm)."),

        ("reel-connected-speech", "reel", "Understand Native English: Connected Speech", "0S8vyg0umTY", "B2", 110,
         json.dumps([
             {"start": 3, "end": 10, "text": "Why do native speakers sound fast even when using simple A2 words?", "vi": "Vì sao người bản xứ nghe nhanh dù chỉ dùng toàn từ vựng A2 đơn giản?", "blank_word": "simple"},
             {"start": 11, "end": 18, "text": "Because words link together smoothly instead of stopping after every space.", "vi": "Bởi vì các từ nối liền với nhau mượt mà thay vì ngắt nghỉ sau mỗi khoảng trắng.", "blank_word": "smoothly"},
             {"start": 19, "end": 26, "text": "'Turn it off' flows like 'tur-ni-toff', shifting the final consonant onto the vowel.", "vi": "Cụm 'Turn it off' trôi thành 'tur-ni-toff', đẩy phụ âm cuối sang nguyên âm sau.", "blank_word": "consonant"},
             {"start": 27, "end": 34, "text": "Once your ear expects linking sounds, listening comprehension leaps forward.", "vi": "Khi tai bạn đã quen với âm nối, khả năng nghe hiểu sẽ nhảy vọt rõ rệt.", "blank_word": "comprehension"},
         ], ensure_ascii=False),
         "Quy tắc C+V Linking: phụ âm cuối từ trước nối sang nguyên âm đầu từ sau ('pick it up' -> 'pi-ki-tup')."),

        ("reel-answer-how-are-you", "reel", "Advanced Ways to Answer 'How Are You?'", "O4Uif3C5XNM", "B2", 95,
         json.dumps([
             {"start": 3, "end": 10, "text": "Saying 'I am fine, thank you, and you' sounds rehearsed from a textbook.", "vi": "Nói 'I am fine, thank you, and you' nghe hơi máy móc kiểu sách giáo khoa.", "blank_word": "rehearsed"},
             {"start": 11, "end": 18, "text": "For a warm natural reply, try 'Can't complain!' or 'Doing pretty well, thanks.'", "vi": "Để đáp tự nhiên ấm áp, thử nói 'Can't complain!' hoặc 'Doing pretty well, thanks.'", "blank_word": "natural"},
             {"start": 19, "end": 26, "text": "When things have been busy, 'Hanging in there!' conveys honest humor.", "vi": "Khi dạo này bận rộn, câu 'Hanging in there!' truyền tải sự hài hước chân thật.", "blank_word": "humor"},
             {"start": 27, "end": 34, "text": "Always bounce a friendly follow-up question back to keep the chat flowing.", "vi": "Luôn hỏi ngược lại một câu thân thiện để giữ mạch trò chuyện trôi chảy.", "blank_word": "flowing"},
         ], ensure_ascii=False),
         "Nâng cấp giao tiếp tự nhiên: 'Can't complain' (cũng ổn, không có gì phàn nàn), 'Same old, same old' (vẫn như thường lệ)."),

        ("reel-speak-listen", "reel", "How to Speak So People Want to Listen — TED", "eIho2S0ZahI", "B2", 120,
         json.dumps([
             {"start": 4, "end": 11, "text": "The human voice is the instrument we all play when expressing important ideas.", "vi": "Giọng nói con người là nhạc cụ mà tất cả chúng ta chơi khi truyền đạt ý tưởng quan trọng.", "blank_word": "instrument"},
             {"start": 12, "end": 19, "text": "Great speakers vary pace, pitch, and deliberate silence to hold attention.", "vi": "Diễn giả giỏi biết biến tấu tốc độ, cao độ và khoảng lặng có chủ đích để giữ sự chú ý.", "blank_word": "deliberate"},
             {"start": 20, "end": 27, "text": "Avoid gossip and negativity—four habits that instantly weaken credibility.", "vi": "Tránh buôn chuyện và tiêu cực—những thói quen làm suy giảm ngay uy tín lời nói.", "blank_word": "credibility"},
             {"start": 28, "end": 35, "text": "Speak from your chest register to project calm authority during presentations.", "vi": "Nói bằng giọng ngực trầm ấm để tạo phong thái đĩnh đạc khi thuyết trình.", "blank_word": "authority"},
         ], ensure_ascii=False),
         "Bí quyết Speaking Band 8.0+: dùng khoảng lặng (pause) thay cho 'uhm, ahh' và hạ giọng cuối câu khẳng định."),

        ("reel-grit-duckworth", "reel", "Grit: Passion & Perseverance — TED", "H14bBuluwB8", "B2", 105,
         json.dumps([
             {"start": 3, "end": 10, "text": "Talent alone never guarantees long-term achievement in school or careers.", "vi": "Tài năng đơn thuần không bao giờ đảm bảo thành tựu dài hạn trong học tập hay sự nghiệp.", "blank_word": "guarantees"},
             {"start": 11, "end": 18, "text": "Grit means sticking with your future day in, day out—not just for a week.", "vi": "Grit nghĩa là kiên trì theo đuổi tương lai ngày qua ngày—không chỉ trong một tuần.", "blank_word": "future"},
             {"start": 19, "end": 26, "text": "Treat mastery as a marathon rather than a weekend sprint.", "vi": "Hãy xem việc làm chủ kỹ năng như chạy marathon chứ không phải chạy nước rút cuối tuần.", "blank_word": "marathon"},
             {"start": 27, "end": 34, "text": "Growth mindset teaches that our capacity to learn can expand through effort.", "vi": "Tư duy phát triển cho thấy năng lực học hỏi của ta mở rộng qua nỗ lực.", "blank_word": "capacity"},
         ], ensure_ascii=False),
         "Từ vựng học thuật IELTS: perseverance (sự kiên trì), marathon vs sprint, growth mindset."),

        ("reel-first-20-hours", "reel", "The First 20 Hours — How to Learn Anything", "5MgBikgcWnY", "B1", 110,
         json.dumps([
             {"start": 4, "end": 11, "text": "You do not need ten thousand hours simply to become reasonably good at a skill.", "vi": "Bạn không cần mười nghìn giờ chỉ để đạt mức khá ở một kỹ năng mới.", "blank_word": "reasonably"},
             {"start": 12, "end": 19, "text": "Deconstruct the skill into small subskills and practice the most useful parts first.", "vi": "Tách kỹ năng lớn thành các mảnh nhỏ và luyện những phần hữu dụng nhất trước.", "blank_word": "Deconstruct"},
             {"start": 20, "end": 27, "text": "Remove distractions like phones and TV so every minute of practice counts.", "vi": "Loại bỏ tác nhân gây nhiễu như điện thoại và tivi để mỗi phút luyện tập đều chất lượng.", "blank_word": "distractions"},
             {"start": 28, "end": 35, "text": "The biggest barrier isn't intellectual—it's overcoming the frustration of feeling silly early on.", "vi": "Rào cản lớn nhất không phải trí tuệ—mà là vượt qua cảm giác ngượng ngùng lúc mới tập.", "blank_word": "barrier"},
         ], ensure_ascii=False),
         "Cụm hay: deconstruct a skill (tách nhỏ kỹ năng), remove distractions (gạt bỏ xao nhãng)."),

        ("reel-learn-6-months", "reel", "How to Learn Any Language in 6 Months", "d0yGdNEWdn0", "B2", 115,
         json.dumps([
             {"start": 3, "end": 10, "text": "Focus on language content that is genuinely relevant to your daily life.", "vi": "Tập trung vào nội dung ngôn ngữ thực sự liên quan đến đời sống hằng ngày của bạn.", "blank_word": "relevant"},
             {"start": 11, "end": 18, "text": "Use your new language as a tool to communicate from day one.", "vi": "Hãy dùng ngôn ngữ mới như công cụ giao tiếp ngay từ ngày đầu tiên.", "blank_word": "communicate"},
             {"start": 19, "end": 26, "text": "When you first understand the message, your brain acquires grammar unconsciously.", "vi": "Khi bạn hiểu được thông điệp, não bộ sẽ tiếp thu ngữ pháp một cách tự nhiên.", "blank_word": "acquires"},
             {"start": 27, "end": 34, "text": "Listen to massive amounts of comprehensible audio—what we call brain soaking.", "vi": "Nghe lượng lớn âm thanh dễ hiểu—thứ chúng ta gọi là 'tắm ngôn ngữ'.", "blank_word": "comprehensible"},
         ], ensure_ascii=False),
         "Comprehensible input (đầu vào dễ hiểu) là chìa khóa biến việc nghe từ tra tấn thành phản xạ."),

        ("reel-speaking-anxiety", "reel", "Beating Speaking Anxiety — BBC", "S8tzsU2zHH4", "B1", 90,
         json.dumps([
             {"start": 3, "end": 10, "text": "Many learners feel witty in their native tongue yet suddenly shy in English.", "vi": "Nhiều bạn rất hoạt ngôn bằng tiếng mẹ đẻ nhưng bỗng rụt rè khi nói tiếng Anh.", "blank_word": "witty"},
             {"start": 11, "end": 18, "text": "Remember that listeners care about your ideas far more than minor grammar slips.", "vi": "Hãy nhớ người nghe quan tâm ý tưởng của bạn hơn nhiều so với vài lỗi ngữ pháp nhỏ.", "blank_word": "minor"},
             {"start": 19, "end": 26, "text": "Slowing down slightly gives your brain an extra half-second to pick the right phrase.", "vi": "Nói chậm lại một chút cho não thêm nửa giây chọn đúng cụm từ.", "blank_word": "phrase"},
             {"start": 27, "end": 34, "text": "Self-compassion helps you keep talking instead of freezing after one mistake.", "vi": "Sự bao dung với bản thân giúp bạn nói tiếp thay vì khựng lại sau một lỗi sai.", "blank_word": "freezing"},
         ], ensure_ascii=False),
         "Mẹo tâm lý phòng thi: chậm lại 10% tốc độ nói giúp giảm 50% lỗi chia thì và tăng rõ âm cuối."),

        ("reel-fluent-speaking", "reel", "How to Speak English More Fluently — BBC", "LDkvRFCm8No", "B1", 100,
         json.dumps([
             {"start": 3, "end": 10, "text": "Fluency does not mean speaking at lightning speed without pausing.", "vi": "Trôi chảy không có nghĩa là nói nhanh như chớp mà không nghỉ.", "blank_word": "lightning"},
             {"start": 11, "end": 18, "text": "It means expressing thoughts smoothly in natural phrases called chunks.", "vi": "Nó nghĩa là diễn đạt suy nghĩ mượt mà theo các cụm từ tự nhiên (chunks).", "blank_word": "chunks"},
             {"start": 19, "end": 26, "text": "Learn verbs together with their nouns, like 'make progress' instead of single words.", "vi": "Hãy học động từ đi kèm danh từ, ví dụ 'make progress' thay vì học từng từ lẻ.", "blank_word": "progress"},
             {"start": 27, "end": 34, "text": "Ten minutes of daily speaking aloud beats two hours of silent reading.", "vi": "Mười phút nói to mỗi ngày hiệu quả hơn hai tiếng đọc thầm.", "blank_word": "aloud"},
         ], ensure_ascii=False),
         "Học theo Chunking: 'at the end of the day', 'make a huge difference', 'take into account'."),

        ("reel-pron-shadowing", "reel", "What Is Shadowing? — BBC Tutorial", "tjaLn7URdlA", "A2", 75,
         json.dumps([
             {"start": 2, "end": 9, "text": "Shadowing means repeating what a speaker says almost immediately after hearing it.", "vi": "Shadowing là lặp lại lời người nói gần như ngay lập tức sau khi nghe.", "blank_word": "immediately"},
             {"start": 10, "end": 17, "text": "Focus on copying melody, stress, and mouth rhythm rather than translating word by word.", "vi": "Tập trung bắt chước giai điệu, trọng âm và nhịp miệng thay vì dịch từng chữ.", "blank_word": "melody"},
             {"start": 18, "end": 25, "text": "Start with short three-to-five-second clips so your tongue muscles stay relaxed.", "vi": "Bắt đầu với các đoạn ngắn 3-5 giây để cơ lưỡi không bị căng cứng.", "blank_word": "relaxed"},
             {"start": 26, "end": 33, "text": "Record your own voice once a week to hear your clarity improve.", "vi": "Thu âm giọng mình mỗi tuần một lần để nghe rõ độ rõ nét tăng lên.", "blank_word": "clarity"},
         ], ensure_ascii=False),
         "Luyện Shadowing 3-6 giây đúng cách giúp đồng bộ tai nghe và cơ miệng cùng lúc."),

        ("reel-coffee-dialogue", "reel", "Coffee Shop Dialogue — BBC Shadowing", "ywGo1GI9c2I", "A2", 65,
         json.dumps([
             {"start": 2, "end": 8, "text": "Hi there! Could I get a medium oat latte to go, please?", "vi": "Chào bạn! Cho mình một ly latte sữa yến mạch cỡ vừa mang đi nhé?", "blank_word": "medium"},
             {"start": 9, "end": 16, "text": "Of course—would you like any cinnamon or sugar on top?", "vi": "Tất nhiên rồi—bạn có muốn thêm quế hay đường lên trên không?", "blank_word": "cinnamon"},
             {"start": 17, "end": 24, "text": "No thanks, just as it is. Do you take contactless card?", "vi": "Không cần đâu, giữ nguyên vậy nhé. Quán có nhận thẻ chạm không?", "blank_word": "contactless"},
             {"start": 25, "end": 31, "text": "Tap right here on the green terminal—have a lovely morning!", "vi": "Chạm ngay đây trên máy xanh nhé—chúc bạn buổi sáng tốt lành!", "blank_word": "lovely"},
         ], ensure_ascii=False),
         "Mẫu câu quán cà phê chuẩn bản xứ: 'Could I get... to go / for here?' (mang đi / uống tại chỗ)."),
    ]

    songs: list[tuple[str, str, str, str, str, int, str, str]] = [
        ("song-let-it-go", "song", "Let It Go — Frozen (Karaoke)", "ifCAfAzOBJM", "A2", 239,
         json.dumps([
             {"start": 14, "end": 22, "text": "The snow glows white on the mountain tonight, not a footprint to be seen.", "vi": "Tuyết sáng trắng trên đỉnh núi đêm nay, chẳng một dấu chân nào hiện hữu.", "blank_word": "footprint"},
             {"start": 23, "end": 32, "text": "A kingdom of isolation, and it looks like I am the queen.", "vi": "Một vương quốc cô độc, và dường như ta chính là nữ hoàng.", "blank_word": "isolation"},
             {"start": 56, "end": 66, "text": "Let it go, let it go, can't hold it back anymore.", "vi": "Hãy buông bỏ đi, chẳng thể kìm nén thêm nữa rồi.", "blank_word": "anymore"},
             {"start": 67, "end": 78, "text": "Here I stand in the light of day, let the storm rage on.", "vi": "Ta đứng đây giữa ánh sáng ban ngày, mặc cho cơn bão gào thét.", "blank_word": "storm"},
         ], ensure_ascii=False),
         "Chú ý nối âm 'Let it go' -> /le.tɪt.ɡəʊ/ và 'hold it back' -> /həʊl.dɪt.bæk/."),

        ("song-thousand-years", "song", "A Thousand Years — Christina Perri", "85zr83teaug", "B1", 282,
         json.dumps([
             {"start": 18, "end": 28, "text": "Heart beats fast, colors and promises, how to be brave?", "vi": "Tim đập nhanh, sắc màu và lời hứa, làm sao để can đảm đây?", "blank_word": "promises"},
             {"start": 29, "end": 39, "text": "How can I love when I'm afraid to fall?", "vi": "Làm sao để yêu khi lòng vẫn sợ vấp ngã?", "blank_word": "afraid"},
             {"start": 62, "end": 74, "text": "I have died every day waiting for you, darling, don't be afraid.", "vi": "Em đã mòn mỏi từng ngày chờ đợi anh, người thương ơi đừng sợ hãi.", "blank_word": "waiting"},
             {"start": 75, "end": 88, "text": "I have loved you for a thousand years, I'll love you for a thousand more.", "vi": "Em đã yêu anh suốt ngàn năm, và sẽ yêu thêm ngàn năm nữa.", "blank_word": "thousand"},
         ], ensure_ascii=False),
         "Âm /θ/ trong 'thousand' phải đặt đầu lưỡi giữa hai răng; thì Hiện tại hoàn thành 'I have loved you' diễn tả tình cảm kéo dài tới hiện tại."),

        ("song-7-years", "song", "7 Years — Lukas Graham", "ALq8ihw4pwU", "B1", 256,
         json.dumps([
             {"start": 16, "end": 26, "text": "Once I was seven years old, my mama told me: go make yourself some friends or you'll be lonely.", "vi": "Năm tôi bảy tuổi, mẹ dặn rằng: hãy kết bạn đi con, không thì sẽ cô đơn đấy.", "blank_word": "lonely"},
             {"start": 44, "end": 54, "text": "Once I was eleven years old, my daddy told me: go get yourself a wife or you'll be lonely.", "vi": "Năm mười một tuổi, cha bảo tôi: hãy tìm người bạn đời hoặc con sẽ cô đơn.", "blank_word": "eleven"},
             {"start": 72, "end": 84, "text": "It was a big big world, but we thought we were bigger, pushing each other to the limits.", "vi": "Thế giới rộng lớn biết bao, nhưng ta từng ngỡ mình còn lớn hơn thế.", "blank_word": "limits"},
             {"start": 110, "end": 122, "text": "Soon we'll be thirty years old, our songs have been sold, we've traveled around the world.", "vi": "Chẳng mấy chốc ta sẽ ba mươi tuổi, những bản nhạc đã vang xa khắp thế gian.", "blank_word": "traveled"},
         ], ensure_ascii=False),
         "Luyện kể chuyện quá khứ bằng 'Once I was...' và phát âm chuẩn 'years old' nối âm /jɪər.zəʊld/."),

        ("song-wonderwall", "song", "Wonderwall — Oasis", "R_EXyGWI9rU", "B1", 291,
         json.dumps([
             {"start": 20, "end": 30, "text": "Today is gonna be the day that they're gonna throw it back to you.", "vi": "Hôm nay sẽ là ngày họ trả lại điều đó cho bạn.", "blank_word": "throw"},
             {"start": 31, "end": 41, "text": "By now you should've somehow realized what you gotta do.", "vi": "Đến giờ lẽ ra bạn phải nhận ra mình cần làm gì rồi chứ.", "blank_word": "realized"},
             {"start": 56, "end": 68, "text": "Backbeat, the word is on the street that the fire in your heart is out.", "vi": "Nhịp phách dội lại, người ta đồn rằng ngọn lửa trong tim bạn đã tắt.", "blank_word": "street"},
             {"start": 88, "end": 100, "text": "Because maybe you're gonna be the one that saves me.", "vi": "Bởi vì có lẽ bạn chính là người sẽ cứu rỗi tôi.", "blank_word": "saves"},
         ], ensure_ascii=False),
         "Văn nói rút gọn cực phổ biến trong nhạc & phim: gonna = going to, gotta = got to, should've = should have."),

        ("song-mamma-mia", "song", "Mamma Mia — ABBA", "1YN5Emwwoss", "A2", 224,
         json.dumps([
             {"start": 18, "end": 28, "text": "I've been cheated by you since I don't know when.", "vi": "Em đã bị anh lừa dối từ chẳng biết bao giờ.", "blank_word": "cheated"},
             {"start": 29, "end": 38, "text": "So I made up my mind, it must come to an end.", "vi": "Nên em đã quyết lòng, chuyện này phải chấm dứt thôi.", "blank_word": "mind"},
             {"start": 48, "end": 58, "text": "Mamma mia, here I go again—my my, how can I resist you?", "vi": "Trời ơi, lại nữa rồi—làm sao em cưỡng lại anh đây?", "blank_word": "resist"},
             {"start": 60, "end": 70, "text": "Yes, I've been brokenhearted, blue since the day we parted.", "vi": "Phải rồi, lòng em tan nát, buồn bã từ ngày mình chia xa.", "blank_word": "parted"},
         ], ensure_ascii=False),
         "Thành ngữ hay: 'make up my mind' (quyết định), 'brokenhearted' (tan vỡ cõi lòng), 'blue' (buồn rầu)."),

        ("song-faded", "song", "Faded — Alan Walker", "xf5rgfur4gw", "B1", 218,
         json.dumps([
             {"start": 16, "end": 26, "text": "You were the shadow to my light, did you feel us?", "vi": "Người từng là chiếc bóng bên ánh sáng đời tôi, người có cảm nhận được ta?", "blank_word": "shadow"},
             {"start": 27, "end": 37, "text": "Another star, you fade away, afraid our aim is out of sight.", "vi": "Một vì sao khác, người mờ dần đi, sợ mục tiêu khuất khỏi tầm mắt.", "blank_word": "fade"},
             {"start": 48, "end": 58, "text": "Where are you now? Was it all in my fantasy?", "vi": "Giờ người ở đâu? Phải chăng tất cả chỉ là ảo mộng của riêng tôi?", "blank_word": "fantasy"},
             {"start": 68, "end": 78, "text": "Under the sea, where are you now? Another dream.", "vi": "Dưới lòng đại dương sâu thẳm, giờ người nơi đâu? Một giấc mơ khác.", "blank_word": "dream"},
         ], ensure_ascii=False),
         "Từ vựng giàu hình ảnh: shadow (bóng tối), fade away (mờ dần), out of sight (khuất tầm nhìn)."),

        ("song-roar", "song", "Roar — Katy Perry", "hMF4h0gYN-0", "A2", 250,
         json.dumps([
             {"start": 15, "end": 25, "text": "I used to bite my tongue and hold my breath, scared to rock the boat.", "vi": "Tôi từng cắn răng nín thở, sợ làm xáo trộn yên bình.", "blank_word": "breath"},
             {"start": 26, "end": 36, "text": "So I sat quietly, agreed politely—I guess that I forgot I had a choice.", "vi": "Nên tôi ngồi im lặng, gật đầu lịch sự—chắc tôi quên mình có quyền lựa chọn.", "blank_word": "choice"},
             {"start": 52, "end": 62, "text": "I got the eye of the tiger, a fighter, dancing through the fire.", "vi": "Tôi mang ánh mắt mãnh hổ, một chiến binh, nhảy múa xuyên qua ngọn lửa.", "blank_word": "fighter"},
             {"start": 63, "end": 74, "text": "Because I am a champion, and you're gonna hear me roar!", "vi": "Bởi vì tôi là nhà vô địch, và bạn sẽ nghe thấy tiếng gầm của tôi!", "blank_word": "champion"},
         ], ensure_ascii=False),
         "Thành ngữ cực hay: 'bite my tongue' (nhịn không nói ra), 'rock the boat' (gây xáo trộn tình hình ổn định)."),

        ("song-dandelions", "song", "Dandelions — Ruth B", "UjejKDLIrRk", "B1", 250,
         json.dumps([
             {"start": 18, "end": 28, "text": "Maybe it's the way you say my name, maybe it's the way you play your game.", "vi": "Có lẽ là cách anh gọi tên em, có lẽ là cách anh chơi trò chơi của mình.", "blank_word": "maybe"},
             {"start": 29, "end": 39, "text": "But it's so good, I've never known anybody like you.", "vi": "Nhưng cảm giác thật tuyệt, em chưa từng gặp ai giống anh.", "blank_word": "anybody"},
             {"start": 50, "end": 62, "text": "I'm in a field of dandelions, wishing on every one that you'll be mine.", "vi": "Em đứng giữa cánh đồng hoa bồ công anh, ước nguyện trên từng bông rằng anh sẽ thuộc về em.", "blank_word": "wishing"},
             {"start": 63, "end": 74, "text": "And I see forever in your eyes, I feel okay when I see you smile.", "vi": "Và em thấy mãi mãi trong đôi mắt anh, thấy bình yên mỗi khi anh mỉm cười.", "blank_word": "forever"},
         ], ensure_ascii=False),
         "Cặp vần và nối âm nhẹ: 'field of dandelions', 'in a field' -> /ɪ.nə.fiːld/."),

        ("song-last-christmas", "song", "Last Christmas — Wham!", "kaBRnhxPLdE", "A2", 294,
         json.dumps([
             {"start": 16, "end": 26, "text": "Last Christmas I gave you my heart, but the very next day you gave it away.", "vi": "Giáng sinh năm ngoái anh trao em trái tim, nhưng ngay ngày hôm sau em đem cho đi mất.", "blank_word": "heart"},
             {"start": 27, "end": 37, "text": "This year, to save me from tears, I'll give it to someone special.", "vi": "Năm nay, để tránh khỏi nước mắt, anh sẽ trao nó cho một người đặc biệt.", "blank_word": "special"},
             {"start": 56, "end": 66, "text": "Once bitten and twice shy, I keep my distance, but you still catch my eye.", "vi": "Một lần vấp ngã hai lần dè chừng, anh giữ khoảng cách nhưng em vẫn thu hút ánh nhìn.", "blank_word": "distance"},
             {"start": 67, "end": 78, "text": "Tell me, baby, do you recognize me? Well, it's been a year, it doesn't surprise me.", "vi": "Nói anh nghe, em có nhận ra anh không? Cũng một năm rồi, chẳng có gì ngạc nhiên.", "blank_word": "recognize"},
         ], ensure_ascii=False),
         "Thành ngữ kinh điển: 'Once bitten, twice shy' (Chim phải đạn sợ cành cong) & 'catch someone's eye' (lọt vào mắt xanh)."),

        ("song-piano-man", "song", "Piano Man — Billy Joel", "rW2541x8VzY", "B2", 337,
         json.dumps([
             {"start": 20, "end": 32, "text": "It's nine o'clock on a Saturday, the regular crowd shuffles in.", "vi": "Chín giờ tối thứ Bảy, đám khách quen chậm rãi bước vào quán.", "blank_word": "regular"},
             {"start": 33, "end": 44, "text": "There's an old man sitting next to me, making love to his tonic and gin.", "vi": "Có ông lão ngồi cạnh tôi, nhâm nhi ly tonic pha gin trầm ngâm.", "blank_word": "sitting"},
             {"start": 62, "end": 74, "text": "Sing us a song, you're the piano man, sing us a song tonight.", "vi": "Hãy đàn hát cho chúng tôi một khúc nhé anh chàng dương cầm, ngay đêm nay.", "blank_word": "tonight"},
             {"start": 75, "end": 88, "text": "Well, we're all in the mood for a melody, and you've got us feeling alright.", "vi": "Tất cả chúng tôi đều đang muốn nghe một giai điệu, và anh khiến lòng nhẹ nhõm.", "blank_word": "melody"},
         ], ensure_ascii=False),
         "Cấu trúc 'in the mood for + N/V-ing' (có tâm trạng muốn làm gì) rất hay dùng trong Speaking Part 1."),

        ("song-until-found-you", "song", "Until I Found You — Stephen Sanchez", "mAU03y_qqkk", "A2", 189,
         json.dumps([
             {"start": 14, "end": 24, "text": "Georgia, wrap me up in all your—I want you in my arms.", "vi": "Georgia ơi, hãy ôm trọn lấy anh—anh muốn có em trong vòng tay.", "blank_word": "arms"},
             {"start": 25, "end": 35, "text": "Oh, let me hold you, I'll never let you go again like I did.", "vi": "Để anh giữ lấy em, anh sẽ không bao giờ buông tay em lần nữa như trước đây.", "blank_word": "never"},
             {"start": 48, "end": 58, "text": "I would never fall in love again until I found her.", "vi": "Tôi từng thề sẽ chẳng yêu thêm lần nào nữa cho đến khi tìm thấy cô ấy.", "blank_word": "found"},
             {"start": 59, "end": 70, "text": "Heaven, when I held you again—how could we ever just be friends?", "vi": "Thiên đường là khi anh ôm em lần nữa—sao ta có thể chỉ làm bạn được chứ?", "blank_word": "heaven"},
         ], ensure_ascii=False),
         "Đảo nhấn cấu trúc 'would never... until...' và phát âm mượt âm /h/ nhẹ trong 'her' khi hát nối."),

        ("song-in-the-stars", "song", "In The Stars — Benson Boone", "QnitepvT9zQ", "B1", 234,
         json.dumps([
             {"start": 15, "end": 25, "text": "Sunday mornings were your favorite, I used to meet you down on Woods Creek Road.", "vi": "Những sáng Chủ nhật từng là điều bà thích nhất, cháu thường gặp bà trên con đường Woods Creek.", "blank_word": "favorite"},
             {"start": 26, "end": 36, "text": "You did your hair up like you were famous, even though it's only church where we were going.", "vi": "Bà vấn tóc đẹp như minh tinh, dù ta chỉ đi lễ nhà thờ gần nhà.", "blank_word": "famous"},
             {"start": 52, "end": 62, "text": "I'm still holding on to everything that's dead and gone.", "vi": "Cháu vẫn níu giữ mọi ký ức đã qua đi mất rồi.", "blank_word": "holding"},
             {"start": 63, "end": 74, "text": "Now I'm in the stars, looking down on where you are.", "vi": "Giờ người ở giữa những vì sao, dõi nhìn xuống nơi ta đang đứng.", "blank_word": "stars"},
         ], ensure_ascii=False),
         "Ôn tập 'used to + V' (thói quen quá khứ không còn nữa) & 'even though + mệnh đề' (mặc dù)."),

        ("song-rewrite-stars", "song", "Rewrite The Stars — The Greatest Showman", "u5F88j0eRZI", "B1", 234,
         json.dumps([
             {"start": 16, "end": 26, "text": "You know I want you, it's not a secret I try to hide.", "vi": "Em biết anh muốn có em, đó chẳng phải bí mật anh cố giấu.", "blank_word": "secret"},
             {"start": 27, "end": 37, "text": "I know you want me, so don't keep saying our hands are tied.", "vi": "Anh biết em cũng vậy, nên đừng cứ nói đôi tay mình bị trói buộc.", "blank_word": "tied"},
             {"start": 54, "end": 64, "text": "What if we rewrite the stars? Say you were made to be mine.", "vi": "Sẽ ra sao nếu ta viết lại định mệnh? Nói rằng em sinh ra để thuộc về anh.", "blank_word": "rewrite"},
             {"start": 65, "end": 76, "text": "Nothing could keep us apart, you'd be the one I was meant to find.", "vi": "Chẳng gì có thể chia lìa đôi ta, em là người anh sinh ra để tìm thấy.", "blank_word": "apart"},
         ], ensure_ascii=False),
         "Thành ngữ hay: 'our hands are tied' (bó tay, bị ràng buộc không tự quyết được) & 'What if...' (giả sử thì sao)."),

        ("song-runaway", "song", "Runaway — Aurora", "NqFeNHOwv7c", "B1", 267,
         json.dumps([
             {"start": 18, "end": 28, "text": "I was listening to the ocean, I saw a face in the sand.", "vi": "Tôi lắng nghe tiếng đại dương, và thấy một khuôn mặt in trên cát.", "blank_word": "ocean"},
             {"start": 29, "end": 39, "text": "But when I picked it up, then it vanished away from my hands.", "vi": "Nhưng khi tôi vừa chạm tới, hình ảnh ấy tan biến khỏi bàn tay.", "blank_word": "vanished"},
             {"start": 56, "end": 66, "text": "And I was running far away, would I run off the world someday?", "vi": "Và tôi cứ chạy thật xa, liệu một ngày tôi có chạy khỏi thế giới này?", "blank_word": "someday"},
             {"start": 67, "end": 78, "text": "Nobody knows, nobody knows—and I was dancing in the rain.", "vi": "Chẳng ai hay biết—và tôi nhảy múa giữa màn mưa.", "blank_word": "dancing"},
         ], ensure_ascii=False),
         "Từ vựng hay: 'vanish' (tan biến đột ngột) & thì Quá khứ tiếp diễn mô tả bối cảnh hành động nền."),

        ("song-unconditionally", "song", "Unconditionally — Katy Perry", "-rCIyA3RAjk", "B2", 263,
         json.dumps([
             {"start": 16, "end": 26, "text": "Oh no, did I get too close? Oh, did I almost see what's really on the inside?", "vi": "Ồ không, liệu em có bước quá gần? Liệu em suýt thấy được điều thật sự bên trong anh?", "blank_word": "inside"},
             {"start": 27, "end": 37, "text": "All your insecurities, all the dirty laundry—never made me blink one time.", "vi": "Mọi nỗi bất an, mọi chuyện riêng tư chưa đẹp—chưa bao giờ khiến em chùn bước.", "blank_word": "insecurities"},
             {"start": 54, "end": 64, "text": "Unconditional, unconditionally, I will love you unconditionally.", "vi": "Vô điều kiện, em sẽ yêu anh vô điều kiện.", "blank_word": "unconditionally"},
             {"start": 65, "end": 75, "text": "There is no fear now, let go and just be free.", "vi": "Giờ chẳng còn nỗi sợ nào nữa, hãy buông lòng và tự do.", "blank_word": "free"},
         ], ensure_ascii=False),
         "Trạng từ C1 'unconditionally' (vô điều kiện) & thành ngữ 'dirty laundry' (chuyện riêng tế nhị không muốn phơi bày)."),

        ("song-baby", "song", "Baby — Justin Bieber", "1a5SWpp9Wfg", "A1", 238,
         json.dumps([
             {"start": 16, "end": 25, "text": "You know you love me, I know you care—just shout whenever, and I'll be there.", "vi": "Em biết em thích anh, anh biết em quan tâm—chỉ cần gọi bất cứ lúc nào, anh sẽ có mặt.", "blank_word": "whenever"},
             {"start": 26, "end": 35, "text": "You are my love, you are my heart, and we would never, ever, ever be apart.", "vi": "Em là tình yêu, là trái tim anh, và ta sẽ chẳng bao giờ xa rời.", "blank_word": "apart"},
             {"start": 48, "end": 58, "text": "Like baby, baby, baby, oh—I thought you'd always be mine.", "vi": "Như kiểu người ơi—anh từng nghĩ em sẽ mãi là của anh.", "blank_word": "always"},
             {"start": 59, "end": 69, "text": "When I was thirteen, I had my first love, there was nobody that compared to my baby.", "vi": "Năm mười ba tuổi tôi có mối tình đầu, chẳng ai sánh được với người ấy.", "blank_word": "compared"},
         ], ensure_ascii=False),
         "Luyện phát âm chữ viết tắt 'you'd' = you would và từ nối 'whenever' (bất cứ khi nào)."),

        ("song-love", "song", "Love — Keyshia Cole", "L5t-8YP4U0A", "B1", 281,
         json.dumps([
             {"start": 18, "end": 28, "text": "I used to think that I wasn't fine enough, and I used to think that I wasn't wild enough.", "vi": "Tôi từng nghĩ mình chưa đủ tốt, và từng nghĩ mình chưa đủ phóng khoáng.", "blank_word": "enough"},
             {"start": 29, "end": 39, "text": "Love—never knew what I was missing, but I knew once we start kissing.", "vi": "Tình yêu—chưa bao giờ biết mình thiếu điều gì cho đến khi gặp người.", "blank_word": "missing"},
             {"start": 52, "end": 62, "text": "I found—I found you, and you changed my whole perspective.", "vi": "Tôi đã tìm thấy bạn, và bạn thay đổi cả góc nhìn của tôi.", "blank_word": "perspective"},
             {"start": 63, "end": 73, "text": "Trusting the journey takes courage even when past doubts return.", "vi": "Tin vào hành trình cần lòng can đảm ngay cả khi nghi ngờ cũ quay lại.", "blank_word": "courage"},
         ], ensure_ascii=False),
         "Chú ý vị trí từ 'enough': Đứng SAU tính từ ('fine enough') nhưng TRƯỚC danh từ ('enough time')."),

        ("song-secret-love-song", "song", "Secret Love Song — Little Mix", "FWJtQj_Okpc", "B2", 287,
         json.dumps([
             {"start": 18, "end": 28, "text": "When you hold me in the street, and you kiss me on the dance floor.", "vi": "Khi anh nắm tay em trên phố, và hôn em trên sàn nhảy.", "blank_word": "street"},
             {"start": 29, "end": 39, "text": "I wish that it could be like that—why can't it be like that? Cause I'm yours.", "vi": "Em ước mọi thứ có thể luôn như thế—sao lại không thể chứ? Vì em thuộc về anh.", "blank_word": "wish"},
             {"start": 54, "end": 64, "text": "Why can't I hold you in the street? Why can't I kiss you on the dance floor?", "vi": "Sao em chẳng thể nắm tay anh ngoài phố?", "blank_word": "floor"},
             {"start": 65, "end": 75, "text": "We keep behind closed doors every time I see you, I die a little more.", "vi": "Ta phải giấu mình sau cánh cửa khép kín mỗi lần gặp gỡ.", "blank_word": "doors"},
         ], ensure_ascii=False),
         "Cấu trúc 'I wish + S + could V' diễn tả điều ước trái với thực tại; 'cause' viết tắt văn nói của 'because'."),
    ]

    return reels + songs


def seed_media_reels(conn: sqlite3.Connection) -> int:
    rows = build_media_reels_data()
    conn.executemany(
        """
        INSERT INTO media_reels(slug, kind, title, youtube_id, cefr, duration_sec, lines_json, trap_note_vi)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(slug) DO UPDATE SET
            kind = excluded.kind,
            title = excluded.title,
            youtube_id = excluded.youtube_id,
            cefr = excluded.cefr,
            duration_sec = excluded.duration_sec,
            lines_json = excluded.lines_json,
            trap_note_vi = excluded.trap_note_vi
        """,
        rows,
    )
    conn.commit()
    return int(conn.execute("SELECT COUNT(*) FROM media_reels").fetchone()[0])


def run_immersion_harvester(db_path: Path = DB_PATH) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path))
    try:
        chunked_vids, total_segs = chunk_long_video_segments(conn)
        sb_count = seed_storybooks(conn)
        pod_count = seed_podcasts(conn)
        reel_count = seed_media_reels(conn)
        return {
            "chunked_videos": chunked_vids,
            "video_segments": total_segs,
            "storybooks": sb_count,
            "podcasts": pod_count,
            "media_reels": reel_count,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    stats = run_immersion_harvester()
    print("[immersion_harvester]", json.dumps(stats, ensure_ascii=False))
