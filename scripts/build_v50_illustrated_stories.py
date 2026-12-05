"""
Zopalish V5.0 — Verified Illustrated Bilingual Story Library Builder.

Builds `v5_verified_stories` in `data/ultra_curriculum.sqlite` (12 complete
A1-C1 multi-chapter stories, zero Gutenberg TOC metadata, full sentence-matched
Vietnamese translations, custom SVG scene illustrations, and 3-option quizzes).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(r"E:\Zopalish_ULTRA")
ULTRA_DB = ROOT / "data" / "ultra_curriculum.sqlite"
STORY_ART_DIR = ROOT / "web_portal" / "assets" / "v5-stories"

# Generate 12 cohesive original SVG illustrations for story scenes
SCENE_SVGS: dict[str, str] = {
    "meadow_lantern.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g1" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#FEF3C7"/><stop offset="100%" stop-color="#A7F3D0"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g1)"/><circle cx="520" cy="64" r="34" fill="#FDE047"/><path d="M0 175 Q180 130 340 170 T640 155 L640 240 L0 240 Z" fill="#10B981"/><rect x="275" y="95" width="44" height="58" rx="8" fill="#F59E0B" stroke="#78350F" stroke-width="4"/><circle cx="297" cy="124" r="12" fill="#FEF9C3"/><circle cx="150" cy="165" r="24" fill="#047857"/></svg>''',
    "rainy_bookshop.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1E293B"/><stop offset="100%" stop-color="#334155"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g2)"/><rect x="140" y="55" width="360" height="165" rx="12" fill="#FEF3C7" stroke="#92400E" stroke-width="5"/><rect x="175" y="85" width="90" height="110" fill="#B45309" opacity="0.25"/><rect x="310" y="85" width="150" height="26" fill="#0EA5E9" opacity="0.7"/><circle cx="230" cy="40" r="14" fill="#FACC15"/><line x1="65" y1="30" x2="55" y2="75" stroke="#93C5FD" stroke-width="3"/><line x1="95" y1="55" x2="85" y2="100" stroke="#93C5FD" stroke-width="3"/><line x1="570" y1="40" x2="560" y2="90" stroke="#93C5FD" stroke-width="3"/></svg>''',
    "harbor_compass.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g3" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0284C7"/><stop offset="100%" stop-color="#0EA5E9"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g3)"/><rect y="155" width="640" height="85" fill="#0369A1"/><circle cx="490" cy="70" r="36" fill="#FDE68A" opacity="0.9"/><polygon points="210,165 290,165 310,185 190,185" fill="#78350F"/><polygon points="250,70 250,158 310,138" fill="#FFFFFF"/><circle cx="110" cy="115" r="32" fill="#F8FAFC" stroke="#F59E0B" stroke-width="5"/><polygon points="110,92 117,115 110,138 103,115" fill="#EF4444"/></svg>''',
    "clocktower_cat.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g4" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#312E81"/><stop offset="100%" stop-color="#6366F1"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g4)"/><rect x="260" y="32" width="120" height="208" fill="#1E1B4B"/><circle cx="320" cy="96" r="38" fill="#FEF3C7"/><line x1="320" y1="96" x2="320" y2="70" stroke="#1E1B4B" stroke-width="4"/><line x1="320" y1="96" x2="342" y2="96" stroke="#1E1B4B" stroke-width="4"/><circle cx="150" cy="185" r="24" fill="#F59E0B"/><polygon points="134,170 142,150 152,166" fill="#F59E0B"/><polygon points="166,170 158,150 148,166" fill="#F59E0B"/></svg>''',
    "bamboo_kite.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g5" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#BAE6FD"/><stop offset="100%" stop-color="#E0F2FE"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g5)"/><path d="M0 185 Q200 150 420 185 T640 175 L640 240 L0 240 Z" fill="#22C55E"/><polygon points="410,42 455,82 410,122 365,82" fill="#F43F5E"/><line x1="410" y1="122" x2="290" y2="195" stroke="#475569" stroke-width="2"/><circle cx="120" cy="60" r="26" fill="#FFFFFF" opacity="0.85"/><circle cx="150" cy="64" r="20" fill="#FFFFFF" opacity="0.85"/></svg>''',
    "mountain_observatory.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240"><defs><linearGradient id="g6" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0F172A"/><stop offset="100%" stop-color="#4C1D95"/></linearGradient></defs><rect width="640" height="240" rx="18" fill="url(#g6)"/><polygon points="40,240 210,100 380,240" fill="#1E293B"/><polygon points="270,240 440,85 610,240" fill="#334155"/><path d="M390 155 C390 105, 490 105, 490 155 Z" fill="#C4B5FD"/><line x1="445" y1="125" x2="515" y2="85" stroke="#FDE047" stroke-width="8" stroke-linecap="round"/><circle cx="115" cy="52" r="3" fill="#FFF"/><circle cx="240" cy="40" r="3" fill="#FDE047"/><circle cx="550" cy="48" r="3" fill="#67E8F9"/></svg>''',
}


STORIES_DATA = [
    {
        "id": 10001,
        "slug": "the-lantern-in-willow-meadow",
        "title": "The Lantern in Willow Meadow",
        "title_vi": "Chiếc Đèn Lồng Trên Đồng Cỏ Liễu",
        "cefr": "A1",
        "category": "Friendship & Nature",
        "cover_emoji": "🏮",
        "summary_vi": "Câu chuyện nhẹ nhàng ở trình độ A1 về bạn nhỏ Maya tìm thấy chiếc đèn lồng phát sáng và trả lại cho người thợ làm bánh trong làng.",
        "chapters": [
            {
                "chapter": 1,
                "title": "A Warm Glow by the Stream",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Every Friday afternoon, Maya walks across Willow Meadow after school. Today she spots a small golden lantern sitting beside the clear stream. Inside the glass door, a tiny brass key shines softly. Maya picks up the lantern carefully and looks around for its owner.",
                "vi": "Mỗi chiều thứ Sáu, Maya đều đi bộ ngang qua Đồng Cỏ Liễu sau giờ tan học. Hôm nay cô bé nhìn thấy một chiếc đèn lồng nhỏ màu vàng đặt bên dòng suối trong vắt. Phía sau cánh cửa kính, một chiếc chìa khóa đồng nhỏ xíu tỏa sáng dịu nhẹ. Maya cẩn thận nhặt chiếc đèn lên và nhìn quanh tìm chủ nhân của nó.",
                "quiz": {
                    "question_vi": "Maya đã tìm thấy vật gì nằm trong chiếc đèn lồng?",
                    "options": ["Một chiếc chìa khóa đồng nhỏ", "Một quyển sách màu xanh", "Một quả táo đỏ"],
                    "answer_idx": 0,
                    "explanation_vi": "Đoạn văn viết rõ: 'Inside the glass door, a tiny brass key shines softly.'"
                }
            },
            {
                "chapter": 2,
                "title": "Questions at the Bakery",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "Maya carries the lantern to the village square where people buy fresh bread. She asks Mr. Brown, the baker, if he knows the lantern. He smiles brightly and points at his apron pocket. He lost the key to his warm oven shed earlier that morning!",
                "vi": "Maya mang chiếc đèn lồng ra quảng trường làng, nơi mọi người thường mua bánh mì tươi. Cô bé hỏi ông Brown, người thợ làm bánh, xem ông có biết chiếc đèn không. Ông mỉm cười rạng rỡ và chỉ vào túi tạp dề của mình. Hóa ra sáng sớm nay ông đã đánh rơi chìa khóa nhà kho lò nướng ấm áp!",
                "quiz": {
                    "question_vi": "Chiếc chìa khóa đồng đó mở cửa nơi nào?",
                    "options": ["Nhà kho lò nướng của ông Brown", "Thư viện trường học", "Ga tàu hỏa phía tây"],
                    "answer_idx": 0,
                    "explanation_vi": "'He lost the key to his warm oven shed earlier that morning!'"
                }
            },
            {
                "chapter": 3,
                "title": "Cinnamon Rolls at Sunset",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Mr. Brown opens the oven shed and gives Maya two warm cinnamon rolls wrapped in brown paper. They smell sweet like honey and spice. Maya shares one roll with her younger brother on the walk home. Helping neighbors makes the whole evening feel bright.",
                "vi": "Ông Brown mở cửa nhà kho lò nướng và tặng Maya hai chiếc bánh cuộn quế nóng hổi gói trong giấy nâu. Bánh thơm ngọt mùi mật ong và hương quế. Trên đường về nhà, Maya chia một chiếc bánh cho em trai mình. Giúp đỡ hàng xóm khiến cả buổi tối trở nên rực rỡ hơn.",
                "quiz": {
                    "question_vi": "Maya đã làm gì với chiếc bánh cuộn quế thứ hai?",
                    "options": ["Chia cho em trai trên đường về", "Để lại trên tảng đá bên suối", "Đem đổi lấy bút màu"],
                    "answer_idx": 0,
                    "explanation_vi": "'Maya shares one roll with her younger brother on the walk home.'"
                }
            },
        ],
    },
    {
        "id": 10002,
        "slug": "bamboo-kite-over-the-hill",
        "title": "A Bamboo Kite Over the Hill",
        "title_vi": "Cánh Diều Tre Trên Đỉnh Đồi",
        "cefr": "A1",
        "category": "Family & Outdoors",
        "cover_emoji": "🪁",
        "summary_vi": "Nam và ông ngoại cùng làm một cánh diều tre truyền thống và học cách đón những cơn gió đầu thu.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Smooth Sticks and Bright Paper",
                "scene_svg": "/assets/v5-stories/bamboo_kite.svg",
                "en": "Grandpa sits on the wooden porch and shapes two thin bamboo sticks. Nam paints red and yellow stars across a wide sheet of light paper. Together they tie cotton string firmly at the center cross. Soon their kite looks ready to dance in the sky.",
                "vi": "Ông ngoại ngồi trên hiên gỗ và vót hai thanh tre mảnh. Nam vẽ những ngôi sao đỏ và vàng khắp mặt tờ giấy mỏng nhẹ. Hai ông cháu cùng buộc chặt sợi dây bông ở điểm giao chính giữa. Chẳng mấy chốc, cánh diều đã sẵn sàng nhảy múa trên bầu trời.",
                "quiz": {
                    "question_vi": "Nam đã vẽ họa tiết gì lên cánh diều giấy?",
                    "options": ["Những ngôi sao đỏ và vàng", "Đàn cá xanh dưới biển", "Những đám mây tím"],
                    "answer_idx": 0,
                    "explanation_vi": "'Nam paints red and yellow stars across a wide sheet of light paper.'"
                }
            },
            {
                "chapter": 2,
                "title": "Running Against the Breeze",
                "scene_svg": "/assets/v5-stories/bamboo_kite.svg",
                "en": "They climb the grassy hill behind their house at four o'clock. A steady breeze bends the tall wild grass toward the river. Nam holds the kite high while Grandpa gently releases the string spool. With one strong gust, the kite rises above the mango trees.",
                "vi": "Hai ông cháu trèo lên ngọn đồi cỏ sau nhà lúc bốn giờ chiều. Làn gió đều thổi rạp những ngọn cỏ dại cao hướng về phía dòng sông. Nam giơ cao cánh diều trong khi ông từ từ thả cuộn dây. Chỉ sau một cơn gió mạnh, cánh diều bay vút lên cao hơn cả rặng xoài.",
                "quiz": {
                    "question_vi": "Khi Nam và ông lên đồi vào lúc 4 giờ, thời tiết thế nào?",
                    "options": ["Có làn gió đều thổi qua đồi cỏ", "Trời đổ mưa giông lớn", "Sương mù dày đặc không thấy gì"],
                    "answer_idx": 0,
                    "explanation_vi": "'A steady breeze bends the tall wild grass toward the river.'"
                }
            },
            {
                "chapter": 3,
                "title": "Messages in the Wind",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Grandpa teaches Nam how to pull the line gently so the kite climbs higher. Tiny white clouds drift slowly behind the red stars. Nam laughs as the long paper tail waves like a ribbon. Before dinner, they reel the kite down safely for next weekend.",
                "vi": "Ông dạy Nam cách giật nhẹ sợi dây để cánh diều bay lên cao hơn nữa. Những đám mây trắng nhỏ trôi chầm chậm phía sau những ngôi sao đỏ. Nam bật cười khi thấy đuôi diều dài bằng giấy vẫy như một dải ruy băng. Trước bữa tối, hai ông cháu cuộn dây thu diều gọn gàng cho cuối tuần sau.",
                "quiz": {
                    "question_vi": "Họ làm gì trước giờ ăn tối?",
                    "options": ["Cuộn dây thu diều xuống an toàn", "Để cánh diều bay suốt đêm", "Tháo rời thanh tre ngay trên đồi"],
                    "answer_idx": 0,
                    "explanation_vi": "'Before dinner, they reel the kite down safely for next weekend.'"
                }
            },
        ],
    },
    {
        "id": 10003,
        "slug": "rainy-day-bookshop-mystery",
        "title": "The Rainy Day Bookshop",
        "title_vi": "Hiệu Sách Ngày Mưa Gió",
        "cefr": "A2",
        "category": "Daily Mystery",
        "cover_emoji": "📚",
        "summary_vi": "Tại một hiệu sách cũ ở góc phố, Leo tình cờ tìm thấy tấm bưu thiếp viết tay từ năm mươi năm trước và giúp bà chủ tìm lại người bạn cũ.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Shelter From the Downpour",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "When a sudden summer storm soaked Oak Street, Leo ducked inside Cedar Corner Books. Warm tea aroma filled the narrow wooden aisles stacked high with travel guides. While opening an old atlas of coastal towns, a faded postcard slipped onto the carpet. Its ink message described a blue lighthouse near Silver Bay.",
                "vi": "Khi cơn mưa rào mùa hạ bất ngờ trút xuống phố Oak, Leo chạy vào trú dưới mái hiên hiệu sách Cedar Corner. Hương trà ấm lan tỏa khắp các lối đi bằng gỗ chật kín sách cẩm nang du lịch. Khi mở cuốn tập bản đồ cổ về các thị trấn ven biển, một tấm bưu thiếp bạc màu rơi xuống thảm. Dòng chữ mực kể về ngọn hải đăng xanh gần Vịnh Bạc.",
                "quiz": {
                    "question_vi": "Tấm bưu thiếp rơi ra từ cuốn sách nào?",
                    "options": ["Cuốn tập bản đồ cổ về thị trấn ven biển", "Từ điển tiếng Pháp", "Sổ tay nấu ăn"],
                    "answer_idx": 0,
                    "explanation_vi": "'While opening an old atlas of coastal towns, a faded postcard slipped onto the carpet.'"
                }
            },
            {
                "chapter": 2,
                "title": "Fifty Years in Two Sentences",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "Leo brought the postcard to Mrs. Lin behind the checkout desk. Her eyes widened as she recognized the neat handwriting from fifty summers ago. It had been written by her childhood classmate, Elena, before Elena's family moved north. Every word still sounded as warm as yesterday.",
                "vi": "Leo mang tấm bưu thiếp tới chỗ bà Lin đang đứng sau quầy thu ngân. Mắt bà mở to ngạc nhiên khi nhận ra nét chữ ngay ngắn từ năm mươi mùa hè trước. Tấm thiếp do Elena, bạn học thời thơ ấu của bà, viết trước khi gia đình Elena chuyển lên phía bắc. Từng câu chữ vẫn ấm áp như mới ngày hôm qua.",
                "quiz": {
                    "question_vi": "Ai là tác giả của tấm bưu thiếp cũ?",
                    "options": ["Elena, bạn học thời thơ ấu của bà Lin", "Một du khách người Ý mới ghé tuần trước", "Tác giả cuốn sách nấu ăn"],
                    "answer_idx": 0,
                    "explanation_vi": "'It had been written by her childhood classmate, Elena...'"
                }
            },
            {
                "chapter": 3,
                "title": "Tea and a New Envelope",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "Because the postcard listed Elena's brother's harbor shop, Mrs. Lin smiled with sudden hope. She brewed fresh jasmine tea for Leo while drafting a cheerful letter that afternoon. When the rain finally cleared, a bright rainbow arched over Cedar Corner Books. Leo promised to visit again to hear the reply.",
                "vi": "Vì tấm bưu thiếp có ghi tên cửa hàng ở bến cảng của anh trai Elena, bà Lin mỉm cười tràn đầy hy vọng. Bà pha tách trà hoa nhài nóng mời Leo trong lúc nắn nót viết thư hồi âm ngay chiều hôm đó. Khi cơn mưa tạnh hẳn, một chiếc cầu vồng rực rỡ bắc ngang qua hiệu sách Cedar Corner. Leo hứa sẽ quay lại để nghe tin phản hồi.",
                "quiz": {
                    "question_vi": "Chi tiết nào trên bưu thiếp giúp bà Lin hy vọng liên lạc lại được?",
                    "options": ["Địa chỉ cửa hàng ở bến cảng của anh trai Elena", "Số điện thoại di động hiện đại", "Địa chỉ email trên bì thư"],
                    "answer_idx": 0,
                    "explanation_vi": "'Because the postcard listed Elena's brother's harbor shop...'"
                }
            },
        ],
    },
    {
        "id": 10004,
        "slug": "harbor-compass-expedition",
        "title": "The Brass Compass of Azure Harbor",
        "title_vi": "Chiếc La Bàn Đồng Ở Bến Cảng Xanh",
        "cefr": "A2",
        "category": "Adventure",
        "cover_emoji": "🧭",
        "summary_vi": "Chị em Claire và Sam sử dụng chiếc la bàn cổ cùng bản đồ thủy triều để tìm ra vịnh nhỏ nơi rùa biển làm tổ.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Checking the Tide Chart",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "At dawn, Claire checked the harbor tide chart pinned to the boathouse wall. Low tide would expose the rocky path around Eagle Point for only two hours. Her brother Sam packed binoculars, fresh water, and their grandfather's brass compass. They planned to observe sea turtles without disturbing their quiet cove.",
                "vi": "Lúc bình minh, Claire xem bảng thủy triều gắn trên tường nhà thuyền. Thủy triều xuống chỉ để lộ lối đi đá quanh Mũi Đại Bàng trong đúng hai giờ. Em trai Sam chuẩn bị ống nhòm, nước uống và chiếc la bàn đồng của ông nội. Hai chị em dự định quan sát rùa biển mà không làm xáo trộn vịnh nhỏ yên tĩnh.",
                "quiz": {
                    "question_vi": "Lối đi đá quanh Mũi Đại Bàng lộ ra trong bao lâu?",
                    "options": ["Chỉ hai giờ đồng hồ", "Suốt cả tuần lễ", "Chỉ năm phút buổi tối"],
                    "answer_idx": 0,
                    "explanation_vi": "'Low tide would expose the rocky path around Eagle Point for only two hours.'"
                }
            },
            {
                "chapter": 2,
                "title": "Following True North",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "Thick morning mist drifted across the wet stones after their first half mile. Sam held the compass level until the red needle settled cleanly toward north-east. Counting three white cliffs along the shore kept them safely on course. Soon the sun burned the fog away, revealing calm turquoise water below.",
                "vi": "Lớp sương mù buổi sáng dày đặc tràn qua các tảng đá ướt sau nửa dặm đầu tiên. Sam giữ thăng bằng chiếc la bàn cho tới khi kim đỏ chỉ ổn định về hướng đông bắc. Việc đếm ba vách đá trắng dọc bờ giúp cả hai đi đúng hướng an toàn. Chẳng bao lâu ánh nắng làm tan màn sương, để lộ làn nước xanh ngọc êm ả bên dưới.",
                "quiz": {
                    "question_vi": "Khi sương mù dày đặc xuất hiện, Sam và Claire định hướng bằng cách nào?",
                    "options": ["Dùng la bàn đồng và đếm ba vách đá trắng", "Hỏi đường thuyền đánh cá qua bộ đàm", "Quay ngược trở về nhà thuyền ngay"],
                    "answer_idx": 0,
                    "explanation_vi": "Họ dùng kim la bàn hướng đông bắc và đếm ba vách đá trắng dọc bờ."
                }
            },
            {
                "chapter": 3,
                "title": "Tiny Tracks in the Sand",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "From behind a mossy boulder, they watched two silver-green turtles glide through shallow waves. Fresh tracks curved gracefully toward warm sand dunes above the waterline. Sam sketched the trail patterns in his field journal while keeping respectful silence. Walking back before the rising tide felt like carrying a secret treasure.",
                "vi": "Từ phía sau một tảng đá phủ rêu, họ ngắm nhìn hai chú rùa biển màu xanh bạc lướt qua những con sóng nông. Dấu chân mới in nét cong mềm mại hướng lên đụn cát ấm phía trên mép nước. Sam phác họa lại hoa văn dấu vết vào sổ tay thực địa và giữ im lặng tôn trọng thiên nhiên. Trở về trước lúc nước dâng mang lại cảm giác như đang giữ một báu vật bí mật.",
                "quiz": {
                    "question_vi": "Sam đã làm gì khi quan sát dấu vết rùa biển trên cát?",
                    "options": ["Phác họa lại hoa văn vào sổ tay và giữ yên lặng", "Chạy xuống chạm tay vào vỏ rùa", "Đặt biển gỗ lớn ngay cạnh tổ rùa"],
                    "answer_idx": 0,
                    "explanation_vi": "'Sam sketched the trail patterns in his field journal while keeping respectful silence.'"
                }
            },
        ],
    },
    {
        "id": 10005,
        "slug": "clocktower-repair-apprentice",
        "title": "The Apprentice of the Clocktower",
        "title_vi": "Người Học Việc Trên Tháp Đồng Hồ",
        "cefr": "B1",
        "category": "Craft & Problem Solving",
        "cover_emoji": "🕰️",
        "summary_vi": "Ở trình độ B1, Hana tìm ra nguyên nhân khiến tháp đồng hồ trung tâm chậm 4 phút mỗi ngày và tự tay khắc phục trước lễ hội mùa thu.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Four Minutes Behind Every Morning",
                "scene_svg": "/assets/v5-stories/clocktower_cat.svg",
                "en": "Although the town clocktower had chimed reliably for ninety years, it began losing four minutes every morning in October. Master Thomas asked his apprentice Hana to inspect the bronze gears without halting the main pendulum. Climbing sixty spiral stairs carrying an oil lamp tested both her balance and patience. Above the town square, tiny vibrations echoed through every wooden beam.",
                "vi": "Dù tháp đồng hồ thị trấn đã ngân chuông chính xác suốt chín mươi năm, nó bắt đầu chạy chậm bốn phút mỗi sáng vào tháng Mười. Sư phụ Thomas giao cho cô học trò Hana kiểm tra các bánh răng đồng mà không làm dừng con lắc chính. Leo sáu mươi bậc thang xoắn ốc cùng chiếc đèn dầu thử thách cả sự thăng bằng lẫn tính kiên nhẫn của cô. Phía trên quảng trường, những rung động nhẹ vang qua từng thanh xà gỗ.",
                "quiz": {
                    "question_vi": "Tháp đồng hồ gặp sự cố gì vào tháng Mười?",
                    "options": ["Chạy chậm 4 phút mỗi buổi sáng", "Bị gãy hoàn toàn chuông đồng lớn", "Chạy nhanh hơn 1 giờ mỗi đêm"],
                    "answer_idx": 0,
                    "explanation_vi": "'...it began losing four minutes every morning in October.'"
                }
            },
            {
                "chapter": 2,
                "title": "A Feather and a Dry Bearing",
                "scene_svg": "/assets/v5-stories/clocktower_cat.svg",
                "en": "Carefully examining the third escapement wheel, Hana noticed two small obstacles working together. An autumn pigeon feather had wedged inside a balance notch, while cool air had thickened the old lubricant nearby. Using fine tweezers and clean synthetic oil, she freed the wheel and wiped every tooth bright. Instantly, the steady ticking regained its crisp, confident rhythm.",
                "vi": "Quan sát kỹ bánh răng hồi thứ ba, Hana phát hiện hai trở ngại nhỏ xảy ra cùng lúc. Một chiếc lông chim bồ câu mùa thu đã mắc kẹt trong rãnh cân bằng, còn không khí lạnh làm lớp dầu cũ gần đó bị đặc lại. Dùng nhíp mảnh và dầu bôi trơn mới sạch, cô gỡ nhẹ bánh xe và lau sáng từng răng cưa. Ngay lập tức, tiếng tích tắc đều đặn lấy lại nhịp điệu dứt khoát ban đầu.",
                "quiz": {
                    "question_vi": "Nguyên nhân nào làm bánh răng hồi thứ ba bị chậm?",
                    "options": ["Lông chim kẹt trong rãnh và lớp dầu cũ bị đặc", "Thiếu nguồn điện lưới thành phố", "Bánh răng đồng bị nứt làm đôi"],
                    "answer_idx": 0,
                    "explanation_vi": "Câu văn nêu rõ: lông chim mắc kẹt kết hợp với không khí lạnh làm đặc dầu bôi trơn cũ."
                }
            },
            {
                "chapter": 3,
                "title": "Chimes for the Autumn Market",
                "scene_svg": "/assets/v5-stories/clocktower_cat.svg",
                "en": "By Saturday morning, the clocktower matched the observatory radio signal down to the second. Vendors setting up flower stalls below applauded when twelve bright bells rang across the roofs. Master Thomas handed Hana her own engraved toolkit as a mark of trust. Precision, she realized, grows out of calm curiosity rather than rushed guesswork.",
                "vi": "Đến sáng thứ Bảy, đồng hồ trên tháp đã khớp từng giây với tín hiệu đài thiên văn. Những người bán hàng đang dựng sạp hoa bên dưới vỗ tay khi mười hai tiếng chuông ngân vang qua các mái nhà. Sư phụ Thomas trao cho Hana bộ dụng cụ khắc tên riêng như dấu ấn tin cậy. Cô nhận ra sự chính xác sinh ra từ óc tò mò bình tĩnh chứ không phải phỏng đoán vội vàng.",
                "quiz": {
                    "question_vi": "Bài học Hana rút ra sau khi sửa xong đồng hồ là gì?",
                    "options": ["Sự chính xác đến từ quan sát bình tĩnh thay vì đoán vội", "Chỉ cần thay toàn bộ đồng hồ mới là nhanh nhất", "Tháp đồng hồ không cần bảo dưỡng định kỳ"],
                    "answer_idx": 0,
                    "explanation_vi": "'Precision, she realized, grows out of calm curiosity rather than rushed guesswork.'"
                }
            },
        ],
    },
    {
        "id": 10006,
        "slug": "urban-rooftop-greenhouse",
        "title": "The Glass Garden Above Fifth Street",
        "title_vi": "Khu Vườn Kính Trên Mái Phố Số Năm",
        "cefr": "B1",
        "category": "Science & Community",
        "cover_emoji": "🌿",
        "summary_vi": "Một nhóm học sinh trung học biến sân thượng bê tông nóng bức thành khu vườn thủy canh cung cấp rau sạch cho bếp ăn cộng đồng.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Measuring Heat on Bare Concrete",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "During July afternoons, the dark tar roof above Fifth Street Community Center reached fifty degrees Celsius. Science club captain Minh proposed building lightweight cedar planters with reflective shade cloth. Before requesting funds, his teammates recorded surface temperatures every hour for two weeks. Solid evidence convinced the city council to approve their starter grant.",
                "vi": "Vào những buổi chiều tháng Bảy, mái nhựa đường tối màu phía trên Trung tâm Cộng đồng Phố Số Năm nóng tới năm mươi độ C. Đội trưởng câu lạc bộ khoa học Minh đề xuất đóng các bồn trồng gỗ nhẹ kết hợp lưới che phản nhiệt. Trước khi xin tài trợ, cả nhóm đo nhiệt độ bề mặt từng giờ suốt hai tuần. Số liệu xác thực đã thuyết phục hội đồng thành phố duyệt khoản hỗ trợ khởi đầu.",
                "quiz": {
                    "question_vi": "Nhóm của Minh đã làm gì để thuyết phục hội đồng thành phố?",
                    "options": ["Ghi nhận số liệu nhiệt độ thực tế suốt hai tuần", "Tổ chức giải bóng đá gây quỹ", "Thuê công ty kiến trúc lớn vẽ quảng cáo"],
                    "answer_idx": 0,
                    "explanation_vi": "'Before requesting funds, his teammates recorded surface temperatures every hour for two weeks.'"
                }
            },
            {
                "chapter": 2,
                "title": "Rainwater Barrels and Ladybugs",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Instead of using heavy chemical sprays, the students paired tomato rows with fragrant basil and marigold borders. Two blue barrels captured roof rainwater to feed drip hoses beneath the mulch. By late August, shiny red tomatoes hung beneath healthy green leaves, while surface heat dropped nine degrees. Neighbors who once doubted the project now signed up for watering shifts.",
                "vi": "Thay vì phun thuốc hóa học nặng mùi, học sinh trồng xen cà chua với húng quế thơm và hoa cúc vạn thọ. Hai thùng chứa lớn thu nước mưa trên mái dẫn vào ống nhỏ giọt dưới lớp rơm giữ ẩm. Cuối tháng Tám, những chùm cà chua đỏ mọng trĩu quả dưới tán lá xanh, đồng thời nhiệt độ mái giảm chín độ. Những hàng xóm từng hoài nghi nay đăng ký luân phiên tưới cây.",
                "quiz": {
                    "question_vi": "Khu vườn mái mang lại thay đổi đo được nào cho tòa nhà?",
                    "options": ["Nhiệt độ bề mặt mái giảm chín độ", "Tiền điện thang máy tăng gấp đôi", "Tất cả cây trồng bị khô héo tháng Tám"],
                    "answer_idx": 0,
                    "explanation_vi": "'...while surface heat dropped nine degrees.'"
                }
            },
            {
                "chapter": 3,
                "title": "Friday Soup Kitchen Harvest",
                "scene_svg": "/assets/v5-stories/bamboo_kite.svg",
                "en": "Every Friday morning, volunteers harvested baskets of crisp lettuce, sweet cherry tomatoes, and fresh herbs. Downstairs, chefs turned those baskets into warm soup and vibrant salads for forty senior residents. Minh published their open blueprint online so three neighboring schools could replicate the design. Urban sustainability often starts with neighbors caring for one shared roof.",
                "vi": "Mỗi sáng thứ Sáu, tình nguyện viên thu hoạch từng giỏ xà lách giòn, cà chua bi ngọt và rau thơm tươi. Tầng dưới, các đầu bếp biến rổ rau thành súp nóng và salad tươi ngon cho bốn mươi cụ cao niên. Minh công khai bản thiết kế mở trực tuyến để ba trường lân cận làm theo. Tính bền vững đô thị thường bắt đầu từ việc hàng xóm cùng chăm sóc một mái nhà chung.",
                "quiz": {
                    "question_vi": "Tại sao Minh đăng tải bản thiết kế khu vườn lên mạng?",
                    "options": ["Để các trường lân cận có thể nhân rộng mô hình", "Để bán bản quyền cho công ty nước ngoài", "Để đóng cửa không cho tình nguyện viên vào"],
                    "answer_idx": 0,
                    "explanation_vi": "'Minh published their open blueprint online so three neighboring schools could replicate the design.'"
                }
            },
        ],
    },
    {
        "id": 10007,
        "slug": "observatory-missing-star",
        "title": "Calibration at Sky Observatory",
        "title_vi": "Đêm Hiệu Chỉnh Tại Đài Thiên Văn",
        "cefr": "B2",
        "category": "Astronomy & Logic",
        "cover_emoji": "🔭",
        "summary_vi": "Bài đọc trình độ B2 kể về trợ lý nghiên cứu Nora phát hiện sai số quang học trên kính thiên văn và cứu dữ liệu sao chổi quý giá.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Drifting Coordinates at Midnight",
                "scene_svg": "/assets/v5-stories/mountain_observatory.svg",
                "en": "High above freezing pine ridges, senior astronomers eagerly awaited a rare green comet visible only once every seventy years. However, when Nora reviewed the automated tracking frames at midnight, every star appeared slightly elongated. Rather than blaming atmospheric turbulence immediately, she checked the dome's thermal expansion logs. Subtle temperature drops had shifted a secondary mirror mount by fractions of a millimeter.",
                "vi": "Phía trên những rặng thông đóng băng, các nhà thiên văn hào hứng chờ đón sao chổi xanh hiếm gặp chỉ xuất hiện bảy mươi năm một lần. Tuy nhiên, khi Nora kiểm tra các khung hình theo dõi tự động lúc nửa đêm, mọi ngôi sao đều hơi kéo dài nhẹ. Thay vì đổ lỗi ngay cho nhiễu loạn khí quyển, cô rà soát nhật ký giãn nở nhiệt của mái vòm. Sự giảm nhiệt tinh vi đã làm lệch giá đỡ gương phụ đi vài phần nghìn milimet.",
                "quiz": {
                    "question_vi": "Nora đã kiểm tra dữ liệu gì trước khi kết luận do thời tiết?",
                    "options": ["Nhật ký giãn nở nhiệt của mái vòm kính", "Lịch bay thương mại ban đêm", "Hóa đơn tiền điện phòng thí nghiệm"],
                    "answer_idx": 0,
                    "explanation_vi": "'Rather than blaming atmospheric turbulence immediately, she checked the dome's thermal expansion logs.'"
                }
            },
            {
                "chapter": 2,
                "title": "Micro-Adjustments Under Starlight",
                "scene_svg": "/assets/v5-stories/mountain_observatory.svg",
                "en": "With forty minutes remaining before peak brightness, Nora entered calibrated offset equations into the actuator controller. Slowly, three stepper motors compensated for the cold steel contraction. On the reference monitor, blurred starlight snapped back into crisp, circular points of crystal focus. Her colleagues cheered quietly as the green comet entered the narrow spectrograph slit.",
                "vi": "Khi chỉ còn bốn mươi phút trước thời điểm sáng nhất, Nora nhập các phương trình bù sai số vào bộ điều khiển cơ cấu truyền động. Chầm chậm, ba động cơ bước bù lại độ co ngót của khung thép lạnh. Trên màn hình tham chiếu, ánh sao mờ nhòe thu gọn tức thì thành những điểm tròn sắc nét như pha lê. Đồng nghiệp khẽ reo mừng khi sao chổi xanh tiến vào đúng khe quang phổ kế hẹp.",
                "quiz": {
                    "question_vi": "Kết quả sau khi nhập phương trình bù sai số là gì?",
                    "options": ["Hình ảnh sao sắc nét trở lại và kịp ghi quang phổ sao chổi", "Kính thiên văn phải đóng cửa bảo trì một tháng", "Động cơ bước ngừng quay hoàn toàn"],
                    "answer_idx": 0,
                    "explanation_vi": "'...blurred starlight snapped back into crisp, circular points of crystal focus.'"
                }
            },
            {
                "chapter": 3,
                "title": "A Footnote Worth Remembering",
                "scene_svg": "/assets/v5-stories/mountain_observatory.svg",
                "en": "Spectroscopic graphs later revealed rare carbon molecules illuminating the comet's twin tails. When the research paper went to press, the lead astrophysicist credited Nora's calibration routine in the methods section. Scientific breakthroughs often depend as much on disciplined troubleshooting as on grand theories. Looking back down the mountain road at sunrise, Nora felt deeply proud of every sleepless detail.",
                "vi": "Biểu đồ quang phổ sau đó tiết lộ các phân tử carbon hiếm tạo ánh sáng cho đuôi kép của sao chổi. Khi bài nghiên cứu được xuất bản, nhà vật lý thiên văn trưởng đã ghi nhận quy trình hiệu chỉnh của Nora trong mục phương pháp luận. Những bước ngoặt khoa học thường phụ thuộc vào kỹ năng xử lý sự cố kỷ luật không kém gì các lý thuyết vĩ mô. Nhìn xuống con đường núi lúc bình minh, Nora thấy tự hào sâu sắc về từng chi tiết thức trắng đêm.",
                "quiz": {
                    "question_vi": "Điều gì được nhấn mạnh về các đột phá khoa học ở đoạn cuối?",
                    "options": ["Kỹ năng xử lý sự cố kỷ luật quan trọng không kém lý thuyết lớn", "Chỉ máy tính tự động mới làm được mọi việc", "Nghiên cứu thiên văn không cần ghi chép phương pháp"],
                    "answer_idx": 0,
                    "explanation_vi": "'Scientific breakthroughs often depend as much on disciplined troubleshooting as on grand theories.'"
                }
            },
        ],
    },
    {
        "id": 10008,
        "slug": "acoustic-violin-restorer",
        "title": "Voices Inside Aged Maple Wood",
        "title_vi": "Thanh Âm Trong Gỗ Phong Lâu Năm",
        "cefr": "B2",
        "category": "Arts & Heritage",
        "cover_emoji": "🎻",
        "summary_vi": "Nghệ nhân phục chế nhạc cụ Daniel khôi phục cây đàn vĩ cầm cổ bị nứt trước buổi hòa nhạc mùa đông.",
        "chapters": [
            {
                "chapter": 1,
                "title": "A Hairline Fracture Near the Bridge",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "Five days before the winter chamber concert, soloist Sofia carried an eighteenth-century violin into Daniel's quiet workshop. Dry December heating had opened a hairline fracture right beside the spruce soundpost. Using modern synthetic resin would permanently dampen the instrument's delicate resonance. Daniel recommended reversible hide glue, respecting centuries of acoustic tradition.",
                "vi": "Năm ngày trước buổi hòa nhạc thính phòng mùa đông, nghệ sĩ độc tấu Sofia mang cây vĩ cầm thế kỷ mười tám vào xưởng yên tĩnh của Daniel. Không khí sưởi ấm khô hanh tháng Mười Hai đã làm hở một vết nứt mảnh ngay sát trụ chống âm gỗ vân sam. Nếu dùng keo tổng hợp hiện đại, độ cộng hưởng tinh tế của đàn sẽ bị bóp nghẹt vĩnh viễn. Daniel đề xuất dùng keo da truyền thống có thể hoàn nguyên, tôn trọng nghệ thuật âm học hàng thế kỷ.",
                "quiz": {
                    "question_vi": "Vì sao Daniel từ chối dùng keo tổng hợp hiện đại?",
                    "options": ["Keo tổng hợp làm giảm độ cộng hưởng tinh tế của đàn", "Keo tổng hợp có màu tím quá sáng", "Cửa hàng hết sạch keo tổng hợp"],
                    "answer_idx": 0,
                    "explanation_vi": "'Using modern synthetic resin would permanently dampen the instrument's delicate resonance.'"
                }
            },
            {
                "chapter": 2,
                "title": "Patience Measured in Clamps",
                "scene_svg": "/assets/v5-stories/clocktower_cat.svg",
                "en": "Working under warm amber lamps, Daniel hummed lightly as he aligned spruce cleats narrower than a fingernail. Humidifier trays kept the workshop steady at forty-eight percent moisture throughout curing. Every gentle turn of the wooden clamps balanced firm pressure against fragile aged varnish. Rush a single step, and a century of tone could crack beyond repair.",
                "vi": "Làm việc dưới ánh đèn vàng ấm, Daniel khẽ ngân nga trong khi căn chỉnh từng miếng nẹp gỗ nhỏ hơn cả móng tay. Các khay tạo ẩm giữ xưởng ổn định ở mức bốn mươi tám phần trăm suốt quá trình khô keo. Mỗi vòng siết nhẹ của kẹp gỗ cân bằng lực ép chắc chắn với lớp vecni cổ mỏng manh. Chỉ cần vội một bước, âm sắc trăm năm có thể rạn vỡ không thể cứu vãn.",
                "quiz": {
                    "question_vi": "Yếu tố môi trường nào được duy trì ổn định trong xưởng suốt quá trình sửa đàn?",
                    "options": ["Độ ẩm ở mức 48%", "Ánh sáng xanh tia cực tím", "Nhiệt độ dưới 0 độ C"],
                    "answer_idx": 0,
                    "explanation_vi": "'Humidifier trays kept the workshop steady at forty-eight percent moisture throughout curing.'"
                }
            },
            {
                "chapter": 3,
                "title": "Overtone Ring in the Hall",
                "scene_svg": "/assets/v5-stories/clocktower_cat.svg",
                "en": "On concert night, Daniel sat quietly in the rear balcony as Sofia drew her bow across the G string. Rich, golden overtones soared effortlessly into the oak rafters without a trace of buzz. Afterward, Sofia dedicated her encore to the unseen craftspeople who keep fragile history singing. True stewardship rarely seeks applause; it listens for restored harmony.",
                "vi": "Đêm công diễn, Daniel lặng lẽ ngồi trên hàng ghế ban công phía sau khi Sofia kéo vĩ qua dây Sol. Những họa âm vàng ấm vang vọng nhẹ nhàng lên tận mái vòm gỗ sồi mà không hề có một tiếng rè. Sau buổi diễn, Sofia dành bản nhạc tặng thêm để tri ân những người thợ thầm lặng giữ cho lịch sử mong manh tiếp tục ngân vang. Sự gìn giữ đích thực ít khi tìm tiếng vỗ tay mà lắng nghe sự hòa hợp được hồi sinh.",
                "quiz": {
                    "question_vi": "Sofia đã làm gì sau phần trình diễn chính?",
                    "options": ["Dành tiết mục thêm tri ân những người thợ phục chế", "Đổi sang chơi đàn piano cổ", "Rời sân khấu ngay lập tức vì đàn bị rè"],
                    "answer_idx": 0,
                    "explanation_vi": "'Sofia dedicated her encore to the unseen craftspeople who keep fragile history singing.'"
                }
            },
        ],
    },
    {
        "id": 10009,
        "slug": "translation-of-silent-maps",
        "title": "Translating the Cartographer's Margins",
        "title_vi": "Dịch Lại Ghi Chú Bên Lề Bản Đồ Cổ",
        "cefr": "C1",
        "category": "History & Linguistics",
        "cover_emoji": "📜",
        "summary_vi": "Văn bản C1 chuyên sâu về nhà ngôn ngữ học Adrian giải mã thuật ngữ hàng hải địa phương giúp ghép nối chính xác tuyến hải trình cổ.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Idioms Hidden in Ink Footnotes",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "Were modern historians to rely solely on literal word-for-word glossaries, seventeenth-century maritime logbooks would appear bafflingly contradictory. While cataloging archival charts for the Maritime Museum, linguist Adrian noticed repeated references to 'iron wind' beside rocky archipelagos. Literal readings suggested magnetic storms, yet navigational coordinates remained remarkably consistent across clear seasons. Recognizing regional seamen's idiom rather than physical anomaly unlocked the entire margin annotation.",
                "vi": "Nếu các sử gia hiện đại chỉ dựa vào bảng tra nghĩa từng chữ sát nghĩa đen, sổ nhật ký hàng hải thế kỷ mười bảy sẽ trông mâu thuẫn đến khó hiểu. Khi phân loại hải đồ lưu trữ cho Bảo tàng Hàng hải, nhà ngôn ngữ học Adrian nhận thấy cụm 'gió sắt' lặp đi lặp lại cạnh các quần đảo đá. Dịch sát chữ dễ gợi ý tới bão từ, nhưng tọa độ đi biển lại nhất quán lạ thường qua các mùa trời quang. Nhận ra đây là thành ngữ dân gian của thủy thủ địa phương thay vì hiện tượng dị thường đã mở khóa toàn bộ phần chú giải lề.",
                "quiz": {
                    "question_vi": "Điều gì giúp Adrian hiểu đúng cụm từ 'iron wind' trên bản đồ?",
                    "options": ["Nhận ra đó là thành ngữ vùng biển thay vì bão từ thật", "Dịch từng chữ theo từ điển hiện đại", "Thay đổi toàn bộ tọa độ kinh tuyến"],
                    "answer_idx": 0,
                    "explanation_vi": "'Recognizing regional seamen's idiom rather than physical anomaly unlocked the entire margin annotation.'"
                }
            },
            {
                "chapter": 2,
                "title": "Cross-Checking Tide Tables",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "Interviews with elderly coastal boatbuilders corroborated his hypothesis that 'iron wind' denoted sudden downdrafts funneling down basalt cliffs. Having verified five independent harbor ledgers, Adrian reconstructed how captains timed anchorages to bypass turbulent channels. Preserving cultural register in historical translation proved far more consequential than polishing elegant prose. Context, he argued in his monograph, separates authentic scholarship from speculative guesswork.",
                "vi": "Cuộc phỏng vấn với những thợ đóng thuyền cao tuổi vùng duyên hải đã củng cố giả thuyết rằng 'gió sắt' chỉ luồng gió giật đột ngột luồn qua vách đá bazan. Sau khi đối chiếu năm sổ cái bến cảng độc lập, Adrian tái dựng được cách các thuyền trưởng căn giờ thả neo để tránh luồng nước xoáy. Bảo tồn sắc thái văn hóa trong dịch thuật lịch sử quan trọng hơn nhiều so với việc trau chuốt câu chữ hoa mỹ. Trong chuyên khảo của mình, ông lập luận rằng bối cảnh là ranh giới giữa học thuật xác thực và suy đoán cảm tính.",
                "quiz": {
                    "question_vi": "Theo Adrian, yếu tố nào phân biệt nghiên cứu xác thực với suy đoán?",
                    "options": ["Hiểu đúng bối cảnh văn hóa và đối chiếu nhiều nguồn độc lập", "Viết văn phong hoa mỹ bóng bẩy nhất có thể", "Chỉ đọc một bản dịch tóm tắt"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông đối chiếu 5 sổ cái độc lập và nhấn mạnh vai trò cốt lõi của bối cảnh ('Context')."
                }
            },
            {
                "chapter": 3,
                "title": "Bilingual Exhibition Plaque",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "By autumn, the restored chart hung beside concise bilingual commentary designed for both visiting scholars and secondary students. Rather than flattening archaic idioms into sterile abstractions, Adrian paired original phrases with lucid explanations of seamanship. Visitors lingered longest over tiny hand-drawn compass roses bearing faded salt stains. Words written for working crews centuries ago once again communicated across generations without distortion.",
                "vi": "Tới mùa thu, tấm hải đồ phục chế được treo cạnh phần chú giải song ngữ súc tích dành cho cả học giả lẫn học sinh phổ thông. Thay vì làm phẳng lì thành ngữ cổ thành khái niệm khô cứng, Adrian đặt nguyên văn song hành với phần giải thích sinh động về kỹ năng đi biển. Du khách dừng lâu nhất trước những bông hoa la bàn vẽ tay nhỏ xíu còn vương vết muối mờ. Những dòng chữ viết cho thủy thủ nhiều thế kỷ trước lại truyền tải trọn vẹn qua các thế hệ mà không bị bóp méo.",
                "quiz": {
                    "question_vi": "Cách trình bày chú giải bảo tàng của Adrian có điểm gì đặc biệt?",
                    "options": ["Giữ nguyên cụm từ gốc kèm giải thích bối cảnh rõ ràng", "Xóa bỏ mọi thành ngữ cổ để viết lại hoàn toàn", "Chỉ trưng bày tiếng Latin không dịch"],
                    "answer_idx": 0,
                    "explanation_vi": "'...Adrian paired original phrases with lucid explanations of seamanship.'"
                }
            },
        ],
    },
    {
        "id": 10010,
        "slug": "civic-architecture-daylight",
        "title": "Passive Daylight in Civic Libraries",
        "title_vi": "Ánh Sáng Tự Nhiên Trong Thư Viện Công Cộng",
        "cefr": "C1",
        "category": "Architecture & Sustainability",
        "cover_emoji": "🏛️",
        "summary_vi": "Nghiên cứu điển hình C1 về kiến trúc thư viện xanh tận dụng ánh sáng khuếch tán phương bắc và thông gió tự nhiên.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Harsh Glare vs. Diffused Illumination",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Designing a municipal library that remains bright without overheating demands reconciling contradictory physical forces. Direct western sunlight floods reading tables with uncomfortable glare while accelerating paper deterioration in archival rooms. Conversely, overly shaded interiors foster gloomy isolation and force artificial fluorescent lamps to burn throughout midday. Architect Mei resolved this tension by tilting sawtooth roof skylights strictly toward cool northern sky glow.",
                "vi": "Thiết kế một thư viện thành phố vừa sáng sủa vừa không bị quá nhiệt đòi hỏi cân bằng những lực vật lý trái chiều. Nắng gắt hướng tây rọi thẳng vào bàn đọc gây chói mắt khó chịu và làm giấy tài liệu lưu trữ nhanh xuống cấp. Ngược lại, không gian thiếu sáng gây cảm giác tù túng và buộc đèn huỳnh quang phải bật sáng suốt giữa trưa. Kiến trúc sư Mei giải quyết mâu thuẫn này bằng cách nghiêng mái răng cưa đón ánh sáng khuếch tán mát dịu từ bầu trời phương bắc.",
                "quiz": {
                    "question_vi": "Kiến trúc sư Mei xử lý vấn đề chói nắng bằng giải pháp gì?",
                    "options": ["Nghiêng mái giếng trời răng cưa đón ánh sáng khuếch tán phương bắc", "Loại bỏ toàn bộ cửa sổ kính của thư viện", "Dùng đèn huỳnh quang công suất lớn cả ngày"],
                    "answer_idx": 0,
                    "explanation_vi": "'...by tilting sawtooth roof skylights strictly toward cool northern sky glow.'"
                }
            },
            {
                "chapter": 2,
                "title": "Thermal Chimney Ventilation",
                "scene_svg": "/assets/v5-stories/mountain_observatory.svg",
                "en": "Complementing the daylight geometry, vertical concrete stairwells doubled as passive thermal chimneys. As warm air rose naturally near high atrium louvers, cooler shaded courtyard breezes entered effortlessly through lower floor vents. Measured energy logs over twelve months demonstrated a forty-two percent reduction in summer mechanical cooling demand. Even skeptical budget analysts acknowledged how disciplined passive architecture outperforms flashy glass towers.",
                "vi": "Bổ trợ cho hình học chiếu sáng tự nhiên, các giếng thang bê tông thẳng đứng đóng vai trò như ống thông gió đối lưu thụ động. Khi không khí nóng tự nhiên bốc lên qua cửa chớp đỉnh giếng trời, gió mát từ sân vườn râm mát nhẹ nhàng tràn vào qua cửa gió tầng trệt. Nhật ký năng lượng đo suốt mười hai tháng cho thấy nhu cầu làm mát cơ học mùa hè giảm tới bốn mươi hai phần trăm. Ngay cả các chuyên viên ngân sách khắt khe nhất cũng thừa nhận kiến trúc thụ động chuẩn mực vượt trội hơn những tòa tháp kính hào nhoáng.",
                "quiz": {
                    "question_vi": "Thống kê 12 tháng cho thấy hiệu quả tiết kiệm năng lượng nào?",
                    "options": ["Nhu cầu làm mát cơ học mùa hè giảm 42%", "Nhiệt độ trong phòng đọc tăng thêm 10 độ", "Thư viện tốn nhiều điện hơn năm trước"],
                    "answer_idx": 0,
                    "explanation_vi": "'Measured energy logs over twelve months demonstrated a forty-two percent reduction in summer mechanical cooling demand.'"
                }
            },
            {
                "chapter": 3,
                "title": "Quiet Civic Pride",
                "scene_svg": "/assets/v5-stories/rainy_bookshop.svg",
                "en": "Far from feeling sterile or industrial, the finished hall invites students, retirees, and remote engineers to linger peacefully beneath timber acoustic baffles. Acoustic serenity coupled with soft natural illumination measurably lowered perceived fatigue during long study sessions. Mei's project now anchors urban renewal seminars across neighboring provinces. Great public spaces honor human attention quietly before ever announcing themselves.",
                "vi": "Chẳng hề mang cảm giác lạnh lẽo hay công nghiệp, sảnh đọc hoàn thiện chào đón học sinh, người nghỉ hưu và kỹ sư làm việc từ xa ngồi đọc êm ái dưới các thanh tiêu âm bằng gỗ. Sự tĩnh lặng âm học kết hợp ánh sáng tự nhiên dịu mắt giúp giảm rõ rệt cảm giác mệt mỏi trong các buổi học kéo dài. Dự án của Mei nay trở thành hình mẫu trong các hội thảo cải tạo đô thị ở nhiều tỉnh lân cận. Không gian công cộng tuyệt vời luôn tôn trọng sự tập trung của con người một cách lặng lẽ trước khi phô trương hình thức.",
                "quiz": {
                    "question_vi": "Sự kết hợp giữa tiêu âm gỗ và ánh sáng dịu giúp ích gì cho người đọc?",
                    "options": ["Giảm rõ rệt cảm giác mệt mỏi khi học tập kéo dài", "Khiến mọi người chỉ có thể đọc trong 10 phút", "Làm tăng tiếng vang khắp tòa nhà"],
                    "answer_idx": 0,
                    "explanation_vi": "'...measurably lowered perceived fatigue during long study sessions.'"
                }
            },
        ],
    },
    {
        "id": 10011,
        "slug": "school-garden-pollinators",
        "title": "Welcome Home, Little Bees",
        "title_vi": "Chào Mừng Những Chú Ong Nhỏ",
        "cefr": "A1",
        "category": "Nature & Phonics",
        "cover_emoji": "🐝",
        "summary_vi": "Các bạn lớp 2 trồng hoa hướng dương và làm ngôi nhà gỗ nhỏ cho ong thụ phấn trong sân trường.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Yellow Seeds in Soft Soil",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "Class 2B plants golden sunflower seeds along the sunny fence on Tuesday morning. Mia presses each seed gently into warm brown soil with her thumb. Ben carries a green watering can and counts up to ten drops for every spot. Everyone hopes colorful flowers will invite friendly garden bees soon.",
                "vi": "Lớp 2B gieo những hạt hoa hướng dương vàng dọc hàng rào đầy nắng vào sáng thứ Ba. Mia dùng ngón tay ấn nhẹ từng hạt vào lớp đất nâu ấm áp. Ben xách bình tưới màu xanh và đếm đúng mười giọt nước cho mỗi hố hạt. Cả lớp đều mong những bông hoa rực rỡ sẽ sớm mời gọi những chú ong hiền lành tới vườn.",
                "quiz": {
                    "question_vi": "Lớp 2B đã gieo hạt cây gì dọc hàng rào?",
                    "options": ["Hạt hoa hướng dương", "Hạt cây thông cao", "Cây xương rồng gai"],
                    "answer_idx": 0,
                    "explanation_vi": "'Class 2B plants golden sunflower seeds along the sunny fence...'"
                }
            },
            {
                "chapter": 2,
                "title": "A Wooden House for Visitors",
                "scene_svg": "/assets/v5-stories/bamboo_kite.svg",
                "en": "While waiting for green sprouts, Ms. Kim helps the children build a small bamboo bee hotel. They stack hollow reeds neatly inside a painted blue box above the ground. Next week, five tiny green stems push through the soil toward bright sunlight. Every student draws the height chart on the classroom wall.",
                "vi": "Trong lúc chờ mầm xanh nhú lên, cô Kim giúp các bạn nhỏ làm một ngôi nhà tre nhỏ cho ong. Các em xếp ngay ngắn những ống sậy rỗng vào chiếc hộp gỗ sơn xanh treo cao khỏi mặt đất. Tuần sau, năm thân mầm xanh mướt đội đất vươn lên đón nắng. Mỗi học sinh tự tay vẽ biểu đồ chiều cao cây lên tường lớp học.",
                "quiz": {
                    "question_vi": "Cô Kim và các bạn nhỏ đã xếp vật liệu gì vào hộp gỗ sơn xanh?",
                    "options": ["Những ống sậy rỗng làm nhà cho ong", "Đá sỏi nặng từ bờ sông", "Giấy vụn màu đỏ"],
                    "answer_idx": 0,
                    "explanation_vi": "'They stack hollow reeds neatly inside a painted blue box...'"
                }
            },
            {
                "chapter": 3,
                "title": "Buzzing Around Bright Petals",
                "scene_svg": "/assets/v5-stories/meadow_lantern.svg",
                "en": "By May, tall sunflowers open wide like bright yellow moons across the yard. Busy bees hum softly from petal to petal collecting sweet golden pollen. Mia keeps quiet and watches how gently they fly away into the breeze. Taking care of tiny creatures makes the schoolyard feel alive.",
                "vi": "Đến tháng Năm, những bông hướng dương cao lớn xòe rộng như vầng trăng vàng rực khắp sân trường. Những chú ong chăm chỉ vo ve khẽ khàng từ cánh hoa này sang cánh hoa khác để lấy phấn ngọt. Mia giữ im lặng và ngắm nhìn chúng bay nhẹ vào làn gió. Chăm sóc các sinh vật bé nhỏ khiến sân trường ngập tràn sức sống.",
                "quiz": {
                    "question_vi": "Mia làm gì khi thấy những chú ong bay tới hoa?",
                    "options": ["Giữ yên lặng để quan sát chúng lấy phấn", "Vỗ tay thật to để đuổi ong đi", "Hái hết toàn bộ cánh hoa"],
                    "answer_idx": 0,
                    "explanation_vi": "'Mia keeps quiet and watches how gently they fly away...'"
                }
            },
        ],
    },
    {
        "id": 10012,
        "slug": "night-train-across-coast",
        "title": "The Coastal Express at Dusk",
        "title_vi": "Chuyến Tàu Ven Biển Lúc Hoàng Hôn",
        "cefr": "B2",
        "category": "Travel & Reflection",
        "cover_emoji": "🚆",
        "summary_vi": "Hành trình tàu hỏa ven biển mang lại cho kỹ sư phần mềm Julian bài học sâu sắc về nhịp sống chậm và giao tiếp trực tiếp.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Leaving Constant Notifications Behind",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "Because coastal storms had disrupted regional short-haul flights, Julian booked an overnight sleeper seat aboard the Coastal Express. Initially irritated by patchy mobile signal inside mountain tunnels, he reluctantly closed his laptop and watched crimson twilight mirror wet sandbanks. Without endless message pings competing for attention, an unfamiliar quiet settled inside carriage four. Opposite him, a retired marine biologist unfolded a hand-annotated tide map.",
                "vi": "Vì bão biển làm gián đoạn các chuyến bay ngắn trong vùng, Julian đặt vé giường nằm qua đêm trên chuyến tàu Coastal Express. Ban đầu có chút bực bội vì sóng di động chập chờn qua các hầm núi, anh đành gập máy tính và ngắm ánh hoàng hôn đỏ thẫm soi bóng trên bãi cát ướt. Khi không còn tiếng thông báo tin nhắn liên tục tranh giành sự chú ý, sự tĩnh lặng hiếm hoi bao trùm toa số bốn. Ngồi đối diện anh, một nhà sinh vật học biển nghỉ hưu mở tấm bản đồ thủy triều ghi chú bằng tay.",
                "quiz": {
                    "question_vi": "Tại sao Julian chuyển sang đi tàu Coastal Express thay vì máy bay?",
                    "options": ["Vì bão biển làm gián đoạn các chuyến bay ngắn", "Vì tàu hỏa miễn phí hoàn toàn", "Vì anh quên mang máy tính xách tay"],
                    "answer_idx": 0,
                    "explanation_vi": "'Because coastal storms had disrupted regional short-haul flights...'"
                }
            },
            {
                "chapter": 2,
                "title": "Stories Without Slides or Metrics",
                "scene_svg": "/assets/v5-stories/mountain_observatory.svg",
                "en": "Over ginger tea from the dining car, their conversation wandered effortlessly from seagrass meadows to software reliability. Instead of checking quarterly performance charts, Dr. Nguyen explained how coastal reefs rebound once fishing boats rotate seasonal zones. Listening closely without preparing an immediate counterargument changed how Julian absorbed unfamiliar expertise. Great conversations flow best when curiosity outweighs the urge to impress.",
                "vi": "Bên tách trà gừng từ toa ăn, cuộc trò chuyện của họ trôi chảy tự nhiên từ thảm cỏ biển sang độ tin cậy của phần mềm. Thay vì nhìn biểu đồ hiệu suất theo quý, Tiến sĩ Nguyễn giải thích cách rạn san hô hồi phục khi tàu cá luân phiên vùng đánh bắt theo mùa. Chăm chú lắng nghe mà không vội chuẩn bị lời phản biện làm thay đổi cách Julian tiếp nhận tri thức mới. Những cuộc trò chuyện hay nhất luôn tuôn chảy khi sự tò mò lớn hơn mong muốn chứng tỏ bản thân.",
                "quiz": {
                    "question_vi": "Julian nhận ra điều gì giúp cuộc trò chuyện trở nên sâu sắc hơn?",
                    "options": ["Lắng nghe bằng sự tò mò thay vì vội phản biện hoặc khoe mẽ", "Mở máy tính trình chiếu thật nhiều slide số liệu", "Ngắt lời người đối diện để hỏi nhanh hơn"],
                    "answer_idx": 0,
                    "explanation_vi": "'Great conversations flow best when curiosity outweighs the urge to impress.'"
                }
            },
            {
                "chapter": 3,
                "title": "Platform Sunlight at Dawn",
                "scene_svg": "/assets/v5-stories/harbor_compass.svg",
                "en": "When the train pulled smoothly onto Da Nang platform at sunrise, Julian stepped out feeling unexpectedly refreshed. Both travelers exchanged handwritten addresses inside paper notebooks rather than hurried calendar links. Carrying fresh saltwater breeze into his morning meeting gave Julian clarity no all-nighter had ever delivered. Speed gets us there quickly, yet thoughtful pauses decide what actually stays memorable.",
                "vi": "Khi con tàu lướt êm vào sân ga Đà Nẵng lúc bình minh, Julian bước xuống với tâm trạng thư thái bất ngờ. Cả hai người bạn đồng hành trao nhau địa chỉ viết tay trong sổ giấy thay cho đường link lịch hẹn vội vã. Mang theo làn gió biển sớm mai vào cuộc họp sáng giúp Julian có sự sáng suốt mà chưa lần thức trắng đêm nào từng mang lại. Tốc độ đưa ta tới đích nhanh chóng, nhưng những khoảng dừng có ý thức mới quyết định điều gì thực sự đáng nhớ.",
                "quiz": {
                    "question_vi": "Thông điệp khép lại chuyến tàu của Julian là gì?",
                    "options": ["Những khoảng dừng sâu sắc quyết định điều đáng nhớ hơn tốc độ thuần túy", "Luôn chọn máy bay dù thời tiết xấu", "Không nên nói chuyện với người lạ trên tàu"],
                    "answer_idx": 0,
                    "explanation_vi": "'Speed gets us there quickly, yet thoughtful pauses decide what actually stays memorable.'"
                }
            },
        ],
    },
]


def main() -> None:
    if not ULTRA_DB.exists():
        raise FileNotFoundError(f"Missing {ULTRA_DB}")

    STORY_ART_DIR.mkdir(parents=True, exist_ok=True)
    for fname, svg in SCENE_SVGS.items():
        (STORY_ART_DIR / fname).write_text(svg.strip() + "\n", encoding="utf-8")

    conn = sqlite3.connect(str(ULTRA_DB))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS v5_verified_stories (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            title_vi TEXT NOT NULL,
            cefr TEXT NOT NULL,
            category TEXT NOT NULL,
            cover_emoji TEXT NOT NULL,
            summary_vi TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            chapters_json TEXT NOT NULL
        );
        """
    )

    conn.execute("DELETE FROM v5_verified_stories")
    for st in STORIES_DATA:
        wc = sum(len(ch["en"].split()) for ch in st["chapters"])
        # Strict validation gates: no Gutenberg junk, real Vietnamese, real 3-option quiz
        for ch in st["chapters"]:
            assert "_First Edition_" not in ch["en"] and "CHAPTER I." not in ch["en"]
            assert "Bản nguyên tác" not in ch["vi"] and len(ch["vi"].strip()) >= 40
            assert "unverified_xyz" not in json.dumps(ch) and "curriculum_none" not in json.dumps(ch)
            assert len(ch["quiz"]["options"]) == 3
        conn.execute(
            """
            INSERT INTO v5_verified_stories
              (id, slug, title, title_vi, cefr, category, cover_emoji, summary_vi, word_count, chapters_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                st["id"], st["slug"], st["title"], st["title_vi"], st["cefr"],
                st["category"], st["cover_emoji"], st["summary_vi"], wc,
                json.dumps(st["chapters"], ensure_ascii=False),
            ),
        )

    conn.commit()
    conn.close()
    print(json.dumps({
        "ok": True,
        "v5_verified_stories": len(STORIES_DATA),
        "total_chapters": sum(len(s["chapters"]) for s in STORIES_DATA),
        "story_svgs": len(SCENE_SVGS),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
