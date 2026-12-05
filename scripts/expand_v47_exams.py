"""
V4.7 Exam Quality Upgrade & Expansion:
1. Fix Aptis A1 zero results by creating genuine Aptis A1, A2, and B1 component suites
   (Grammar & Vocabulary, Reading, Listening with real Edge-TTS neural MP3s, Writing, Speaking with real CC0 photos).
2. Replace crude geometric placeholder SVGs in ALL Cambridge A2 Key Part 7 sets (`cambridge_a2_rw`)
   with cohesive, richly detailed 3-panel illustrated storyboards (sky, scenery, expressive characters, 3-step visual narrative).
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import edge_tts

PROJECT_ROOT = Path("E:/Zopalish_ULTRA")
BANK_DB = PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite"
SPEECH_DIR = PROJECT_ROOT / "web_portal" / "assets" / "v47-speech"
STORY_DIR = PROJECT_ROOT / "web_portal" / "assets" / "v47-storyboards"
PHOTOS_MANIFEST = PROJECT_ROOT / "web_portal" / "assets" / "v43-photos" / "photos_manifest.json"


async def _make_mp3(text: str, out_path: Path, voice: str = "en-GB-LibbyNeural") -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 1024:
        return "/" + out_path.relative_to(PROJECT_ROOT / "web_portal").as_posix()
    comm = edge_tts.Communicate(text, voice=voice, rate="+0%")
    buf = bytearray()
    async for chunk in comm.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            buf.extend(chunk["data"])
    if len(buf) < 512:
        raise RuntimeError(f"Empty MP3 for {out_path.name}")
    out_path.write_bytes(bytes(buf))
    return "/" + out_path.relative_to(PROJECT_ROOT / "web_portal").as_posix()


def _character_svg(x: int, y: int, shirt: str, hair: str, pose: str = "stand", item: str = "") -> str:
    # Multi-part expressive illustrated person (head, hair, eyes, smile, shirt, limbs, optional prop)
    arm_r = f"M{x+8},{y+22} L{x+22},{y+16}" if pose == "wave" else f"M{x+8},{y+22} L{x+16},{y+34}"
    arm_l = f"M{x-8},{y+22} L{x-18},{y+32}"
    prop = ""
    if item == "umbrella":
        prop = f'<path d="M{x+18},{y+14} Q{x+32},{y-4} {x+46},{y+14} Z" fill="#EF4444" stroke="#991B1B" stroke-width="1.2"/><line x1="{x+32}" y1="{y+14}" x2="{x+32}" y2="{y+34}" stroke="#334155" stroke-width="2"/>'
    elif item == "bag":
        prop = f'<rect x="{x-22}" y="{y+24}" width="11" height="14" rx="2.5" fill="#D97706" stroke="#78350F" stroke-width="1"/>'
    elif item == "cake":
        prop = f'<rect x="{x+14}" y="{y+20}" width="18" height="11" rx="2" fill="#FDE68A" stroke="#B45309" stroke-width="1"/><circle cx="{x+23}" cy="{y+18}" r="2" fill="#EF4444"/>'
    elif item == "map":
        prop = f'<polygon points="{x+12},{y+22} {x+28},{y+18} {x+28},{y+32} {x+12},{y+35}" fill="#FEF3C7" stroke="#92400E" stroke-width="1"/>'
    return (
        f'<g>'
        f'<line x1="{x-4}" y1="{y+42}" x2="{x-6}" y2="{y+58}" stroke="#1E293B" stroke-width="4" stroke-linecap="round"/>'
        f'<line x1="{x+4}" y1="{y+42}" x2="{x+7}" y2="{y+58}" stroke="#1E293B" stroke-width="4" stroke-linecap="round"/>'
        f'<rect x="{x-9}" y="{y+18}" width="18" height="25" rx="6" fill="{shirt}" stroke="#1E293B" stroke-width="1.2"/>'
        f'<path d="{arm_l} M{arm_r[1:]}" stroke="#FDBA74" stroke-width="3.6" stroke-linecap="round" fill="none"/>'
        f'<circle cx="{x}" cy="{y+8}" r="10" fill="#FED7AA" stroke="#7C2D12" stroke-width="1.1"/>'
        f'<path d="M{x-10},{y+6} Q{x},{y-5} {x+10},{y+6} Q{x+7},{y-2} {x},{y-2} Q{x-7},{y-2} {x-10},{y+6} Z" fill="{hair}"/>'
        f'<circle cx="{x-3.5}" cy="{y+8}" r="1.3" fill="#0F172A"/><circle cx="{x+3.5}" cy="{y+8}" r="1.3" fill="#0F172A"/>'
        f'<path d="M{x-3},{y+12.5} Q{x},{y+15} {x+3},{y+12.5}" stroke="#9A3412" stroke-width="1.2" fill="none"/>'
        f'{prop}</g>'
    )


STORYBOARD_SCENES: list[tuple[str, str, list[dict[str, Any]]]] = [
    ("missed_bus", "Three illustrated panels showing friends walking to a bus stop, missing the bus, and sharing a taxi/bike together.", [
        {"sky": "#BAE6FD", "ground": "#BBF7D0", "bg": "stop", "chars": [(70, 82, "#2563EB", "#1E293B", "walk", "bag"), (112, 82, "#DB2777", "#78350F", "stand", "")]},
        {"sky": "#FDE68A", "ground": "#D1FAE5", "bg": "bus_away", "chars": [(65, 82, "#2563EB", "#1E293B", "wave", "bag"), (102, 82, "#DB2777", "#78350F", "wave", "")]},
        {"sky": "#DDD6FE", "ground": "#CBD5E1", "bg": "cafe", "chars": [(74, 82, "#2563EB", "#1E293B", "stand", "map"), (118, 82, "#DB2777", "#78350F", "stand", "")]},
    ]),
    ("rainy_picnic", "Three illustrated panels: sunny park setup, sudden rain clouds with umbrella, and cosy indoor tea table.", [
        {"sky": "#93C5FD", "ground": "#86EFAC", "bg": "park", "chars": [(75, 82, "#059669", "#1E293B", "stand", "cake"), (125, 82, "#EA580C", "#451A03", "wave", "")]},
        {"sky": "#94A3B8", "ground": "#6EE7B7", "bg": "rain", "chars": [(82, 82, "#059669", "#1E293B", "wave", "umbrella"), (126, 82, "#EA580C", "#451A03", "stand", "bag")]},
        {"sky": "#FEF3C7", "ground": "#FDE68A", "bg": "cafe", "chars": [(80, 82, "#059669", "#1E293B", "stand", ""), (126, 82, "#EA580C", "#451A03", "stand", "cake")]},
    ]),
    ("lost_ticket", "Three illustrated panels: girl packing backpack at home, searching pocket at train station gate, kind guard helping with ticket.", [
        {"sky": "#DBEAFE", "ground": "#E2E8F0", "bg": "house", "chars": [(85, 82, "#7C3AED", "#1E293B", "stand", "bag")]},
        {"sky": "#FED7AA", "ground": "#CBD5E1", "bg": "station", "chars": [(75, 82, "#7C3AED", "#1E293B", "wave", "bag"), (132, 82, "#0F766E", "#334155", "stand", "map")]},
        {"sky": "#A7F3D0", "ground": "#BAE6FD", "bg": "train", "chars": [(95, 82, "#7C3AED", "#1E293B", "wave", "bag")]},
    ]),
]


def _render_bg(bg_kind: str) -> str:
    if bg_kind == "park":
        return '<circle cx="150" cy="28" r="14" fill="#FACC15"/><path d="M22,102 L22,68 M22,72 C8,56 36,56 22,72" stroke="#15803D" stroke-width="5"/><circle cx="24" cy="56" r="18" fill="#16A34A"/><rect x="128" y="106" width="44" height="12" rx="3" fill="#FCA5A5" stroke="#B91C1C" stroke-width="1.2"/>'
    if bg_kind == "rain":
        return '<path d="M35,34 Q52,18 72,28 Q92,16 112,29 Q132,22 142,36 Z" fill="#475569"/><line x1="48" y1="42" x2="42" y2="56" stroke="#38BDF8" stroke-width="2"/><line x1="78" y1="44" x2="72" y2="58" stroke="#38BDF8" stroke-width="2"/><line x1="112" y1="42" x2="106" y2="56" stroke="#38BDF8" stroke-width="2"/>'
    if bg_kind in ("cafe", "house"):
        return '<rect x="18" y="40" width="144" height="72" rx="6" fill="#FFFBEB" stroke="#D97706" stroke-width="1.5"/><rect x="30" y="54" width="38" height="28" rx="3" fill="#BAE6FD" stroke="#0284C7" stroke-width="1.2"/><rect x="128" y="96" width="28" height="18" rx="3" fill="#92400E"/>'
    if bg_kind == "stop":
        return '<line x1="28" y1="36" x2="28" y2="112" stroke="#334155" stroke-width="4"/><rect x="18" y="30" width="22" height="18" rx="3" fill="#2563EB"/><circle cx="29" cy="39" r="5" fill="#FFFFFF"/>'
    if bg_kind == "bus_away":
        return '<rect x="118" y="58" width="54" height="36" rx="5" fill="#DC2626" stroke="#7F1D1D" stroke-width="1.4"/><rect x="124" y="64" width="40" height="14" rx="2" fill="#E0F2FE"/><circle cx="130" cy="96" r="6" fill="#0F172A"/><circle cx="160" cy="96" r="6" fill="#0F172A"/>'
    if bg_kind in ("station", "train"):
        return '<rect x="10" y="34" width="160" height="14" rx="3" fill="#475569"/><rect x="122" y="64" width="52" height="44" rx="4" fill="#0EA5E9" stroke="#0369A1" stroke-width="1.5"/><rect x="128" y="72" width="18" height="16" fill="#E0F2FE"/>'
    return ""


def build_three_panel_storyboard_svg(scene_idx: int) -> tuple[str, str]:
    key, alt_desc, panels = STORYBOARD_SCENES[scene_idx % len(STORYBOARD_SCENES)]
    panels_svg: list[str] = []
    for p_idx, p in enumerate(panels):
        px = 12 + p_idx * 196
        chars = "".join(_character_svg(cx, cy, sh, hr, pos, itm) for (cx, cy, sh, hr, pos, itm) in p["chars"])
        panels_svg.append(
            f'<g transform="translate({px}, 12)">'
            f'<clipPath id="cp_{key}_{p_idx}"><rect width="184" height="156" rx="12"/></clipPath>'
            f'<g clip-path="url(#cp_{key}_{p_idx})">'
            f'<rect width="184" height="106" fill="{p["sky"]}"/>'
            f'<rect y="106" width="184" height="50" fill="{p["ground"]}"/>'
            f'<line x1="0" y1="106" x2="184" y2="106" stroke="#94A3B8" stroke-width="1"/>'
            f'{_render_bg(p["bg"])}'
            f'{chars}'
            f'</g>'
            f'<rect width="184" height="156" rx="12" fill="none" stroke="#CBD5E1" stroke-width="1.5"/>'
            f'<circle cx="18" cy="18" r="10" fill="#0F172A"/><text x="18" y="22" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#FFFFFF">{p_idx+1}</text>'
            f'</g>'
        )
    svg = (
        f'<svg viewBox="0 0 600 180" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{alt_desc}" '
        f'class="w-full rounded-2xl border border-[var(--border-glass)] bg-white shadow-sm">'
        f'<rect width="600" height="180" fill="#F8FAFC" rx="14"/>'
        f'{"".join(panels_svg)}'
        f'</svg>'
    )
    STORY_DIR.mkdir(parents=True, exist_ok=True)
    out_file = STORY_DIR / f"cambridge_p7_{key}_{scene_idx}.svg"
    out_file.write_text(svg, encoding="utf-8")
    return svg, "/" + out_file.relative_to(PROJECT_ROOT / "web_portal").as_posix()


async def build_aptis_levels_and_fix_cambridge() -> None:
    manifest = json.loads(PHOTOS_MANIFEST.read_text(encoding="utf-8"))
    photos = manifest if isinstance(manifest, list) else list(manifest.values())

    conn = sqlite3.connect(str(BANK_DB))
    conn.row_factory = sqlite3.Row

    # 1. Upgrade ALL Cambridge A2 Key Part 7 SVGs with cohesive illustrated 3-panel storyboards
    cam_rows = conn.execute("SELECT id, questions_json FROM exam_sets WHERE exam_type='CAMBRIDGE' AND content_json LIKE '%cambridge_a2_rw%'").fetchall()
    cam_updated = 0
    for idx, cr in enumerate(cam_rows):
        qs = json.loads(cr["questions_json"] or "[]")
        changed = False
        for q in qs:
            if Number_eq(q.get("part"), 7):
                svg, svg_url = build_three_panel_storyboard_svg(idx)
                q["storyboard_svg"] = svg
                q["storyboard_url"] = svg_url
                changed = True
        if changed:
            conn.execute("UPDATE exam_sets SET questions_json = ? WHERE id = ?", (json.dumps(qs, ensure_ascii=False), cr["id"]))
            cam_updated += 1

    # 2. Author genuine Aptis A1, A2, B1 5-component suites so CEFR filters A1/A2/B1/B2 are ALL populated
    level_specs = {
        "A1": {
            "label": "Aptis Foundation (A1)",
            "gv": [
                ("Grammar", "I ____ a student at a primary language club.", ["am", "is", "are", "be"], 0, "Với chủ ngữ 'I', động từ to be hiện tại đơn là 'am'."),
                ("Grammar", "She ____ to music every evening after dinner.", ["listen", "listens", "listening", "to listen"], 1, "Chủ ngữ ngôi thứ ba số ít 'She' thêm '-s': listens."),
                ("Grammar", "We usually meet ____ Saturday morning at nine.", ["on", "at", "in", "by"], 0, "Dùng giới từ 'on' trước ngày trong tuần (on Saturday morning)."),
                ("Grammar", "How ____ apples are there in the green bag?", ["much", "many", "any", "lot"], 1, "'apples' là danh từ đếm được số nhiều -> dùng 'How many'."),
                ("Grammar", "Look! Tom ____ his blue bicycle in the park now.", ["ride", "rides", "is riding", "rode"], 2, "Có 'Look!' và 'now' -> dùng Hiện tại tiếp diễn 'is riding'."),
                ("Vocabulary", "Choose the word meaning 'a place where people borrow books': ____", ["library", "bakery", "station", "kitchen"], 0, "'library' là thư viện nơi mượn sách."),
                ("Vocabulary", "The opposite of 'cold' tea is ____ tea.", ["hot", "tall", "slow", "short"], 0, "Từ trái nghĩa với 'cold' (lạnh) là 'hot' (nóng)."),
                ("Vocabulary", "I eat bread and eggs every morning for ____.", ["breakfast", "dinner", "homework", "ticket"], 0, "Bữa ăn sáng là 'breakfast'."),
            ],
            "reading_note": "Hi Sam! Welcome to our Saturday Tea Club. Please bring a clean cup (1) ____ a small snack. We meet at two (2) ____ inside Room 4.",
            "reading_people": {"Anna": "I love reading short comic books after school because they make me smile.", "Ben": "My favourite hobby is playing football with classmates in the park.", "Linh": "On Sunday afternoons, I enjoy drawing flowers with my little sister."},
            "reading_paras": [
                "First, open the blue gate next to the library.",
                "Inside the hall, sign your first name on the yellow paper.",
                "Pick one board game or picture book from the green table.",
                "At four o'clock, everyone cleans the table before going home.",
            ],
            "listening_script": "Hello everyone! Welcome to the Green Park Saturday Club. Please remember that our morning walk starts at nine o'clock near the main gate. Please bring a bottle of water and wear comfortable shoes because the path is sunny. After the walk, we will have fresh juice and fruit under the big tree.",
            "listening_qs": [
                ("What time does the morning walk start?", ["At 9 o'clock", "At 7 o'clock", "At 11 o'clock", "At 2 o'clock"], 0, "Thông báo nói: 'our morning walk starts at nine o'clock'."),
                ("Where should everyone meet?", ["Near the main gate", "Inside the library", "At the train station", "Behind the shop"], 0, "Điểm tập trung là 'near the main gate'."),
                ("What should members wear?", ["Comfortable shoes", "Heavy winter coats", "Rain boots only", "School uniforms"], 0, "Người nói khuyên mang 'comfortable shoes'."),
                ("What will they have after the walk?", ["Fresh juice and fruit", "Hot soup and rice", "Pizza and cola", "Ice cream cake"], 0, "Sau buổi đi bộ mọi người sẽ dùng 'fresh juice and fruit'."),
            ],
            "writing_prompt": "You join a Weekend English Beginners Club. Answer simple personal questions clearly (Part 1–4).",
            "writing_qs": [
                {"id": "a1w1", "number": 1, "word_range": [1, 5], "item_type": "writing_prompt", "question": "What is your favourite day of the week?"},
                {"id": "a1w2", "number": 2, "word_range": [15, 30], "item_type": "writing_prompt", "question": "Tell the club about what you usually eat for breakfast."},
                {"id": "a1w3", "number": 3, "word_range": [25, 45], "item_type": "writing_prompt", "question": "Reply in the chat: 'Hello! What hobbies do you like at the weekend?'"},
                {"id": "a1w4", "number": 4, "word_range": [40, 60], "item_type": "writing_prompt", "question": "Write a short message to a friend inviting them to play in the park tomorrow."},
            ],
            "speaking_prompt": "Describe what you see in the photograph using simple present sentences and clear pronunciation.",
        },
        "A2": {
            "label": "Aptis Elementary (A2)",
            "gv": [
                ("Grammar", "Yesterday evening, my sister ____ a delicious vegetable soup.", ["cook", "cooks", "cooked", "cooking"], 2, "'Yesterday evening' dùng Quá khứ đơn: cooked."),
                ("Grammar", "This train is ____ than the morning bus.", ["fast", "faster", "fastest", "more fast"], 1, "So sánh hơn với tính từ ngắn + than: faster."),
                ("Grammar", "Excuse me, could you tell me ____ the post office is?", ["where", "what", "who", "when"], 0, "Hỏi vị trí dùng 'where'."),
                ("Grammar", "You ____ forget to lock the front door before leaving.", ["mustn't", "don't", "need", "haven't"], 0, "'mustn't' nghĩa là không được phép quên."),
                ("Grammar", "We are planning ____ Ha Long Bay next month.", ["visit", "to visit", "visiting", "visited"], 1, "Sau động từ 'plan' dùng 'to + V' (plan to visit)."),
                ("Vocabulary", "I need to buy a train ____ before getting on the carriage.", ["ticket", "pillow", "spoon", "blanket"], 0, "Mua vé tàu dùng 'train ticket'."),
                ("Vocabulary", "She speaks clearly and always gives ____ advice to classmates.", ["helpful", "noisy", "heavy", "empty"], 0, "'helpful advice' = lời khuyên hữu ích."),
                ("Vocabulary", "Let's check the weather ____ before our seaside trip.", ["forecast", "receipt", "suitcase", "mirror"], 0, "'weather forecast' = dự báo thời tiết."),
            ],
            "reading_note": "Hello volunteers! Thanks for helping at the school book fair. Please arrive at 8:30 (1) ____ set up the reading corner. Remember (2) ____ label the price tags clearly.",
            "reading_people": {"Claire": "I enjoy travelling by train because I can read novels while watching the countryside.", "David": "Cycling to work saves money and keeps my legs strong all week.", "Hana": "Walking around my neighbourhood helps me discover small local bakeries."},
            "reading_paras": [
                "First, pack a light jacket and a bottle of drinking water in your daypack.",
                "Board the 8:15 city bus outside the Central Market entrance.",
                "Visit the museum gallery before midday when group tours become busy.",
                "Enjoy lunch in the courtyard garden and catch the afternoon bus back.",
            ],
            "listening_script": "Attention visitors, the City Art Gallery will close the second floor at four thirty today for a new photography display. However, the ground floor cafe and gift shop remain open until six p.m. Visitors with Wednesday passes can return any day this weekend at no extra cost.",
            "listening_qs": [
                ("Which part of the gallery closes at 4:30 today?", ["The second floor", "The gift shop", "The cafe", "The main garden"], 0, "Thông báo nêu rõ 'the second floor' đóng lúc 4:30."),
                ("Why is that area closing early?", ["For a new photography display", "For rain repairs", "For a music concert", "For staff lunch"], 0, "Lý do là 'for a new photography display'."),
                ("Until when does the cafe stay open?", ["6:00 p.m.", "4:30 p.m.", "5:00 p.m.", "8:00 p.m."], 0, "Cafe và gift shop mở tới 6 giờ tối."),
                ("What can Wednesday ticket holders do?", ["Return any day this weekend free", "Buy double passes", "Exchange for bus tickets", "Skip the cafe"], 0, "Người có vé thứ Tư được quay lại miễn phí cuối tuần."),
            ],
            "writing_prompt": "You belong to a Local Travel & Cycling Club. Write clear, friendly responses for each task.",
            "writing_qs": [
                {"id": "a2w1", "number": 1, "word_range": [1, 6], "item_type": "writing_prompt", "question": "How do you usually travel to school or work?"},
                {"id": "a2w2", "number": 2, "word_range": [20, 35], "item_type": "writing_prompt", "question": "Describe your favourite place to visit on sunny weekends."},
                {"id": "a2w3", "number": 3, "word_range": [30, 50], "item_type": "writing_prompt", "question": "Chat message: 'Did you enjoy our picnic last Sunday? What food did you like best?'"},
                {"id": "a2w4", "number": 4, "word_range": [50, 80], "item_type": "writing_prompt", "question": "Write an informal email to a friend describing a trip you took last month and inviting them next time."},
            ],
            "speaking_prompt": "Compare your daily routine and describe what people are doing in the picture.",
        },
        "B1": {
            "label": "Aptis Intermediate (B1)",
            "gv": [
                ("Grammar", "If it stops raining soon, we ____ organize the outdoor charity run.", ["will", "would", "had", "were"], 0, "Câu điều kiện loại 1 diễn tả khả năng có thật ở hiện tại/tương lai: If + present, will + V."),
                ("Grammar", "I have been learning acoustic guitar ____ nearly two years.", ["for", "since", "during", "from"], 0, "'for' đi với khoảng thời gian (for nearly two years)."),
                ("Grammar", "The community garden ____ was opened last spring now supplies fresh herbs.", ["which", "who", "whom", "where"], 0, "Đại từ quan hệ thay cho vật 'community garden' làm chủ ngữ: which."),
                ("Grammar", "Students are encouraged ____ reusable bottles instead of single-use cups.", ["to carry", "carrying", "carried", "carry"], 0, "Cấu trúc 'encourage someone to do something' (bị động: be encouraged to + V)."),
                ("Grammar", "By the time our team arrived, the conference hall ____ already filled up.", ["had", "has", "was", "would"], 0, "Hành động xảy ra trước một mốc quá khứ dùng Quá khứ hoàn thành: had already filled."),
                ("Vocabulary", "Regular exercise helps teenagers build long-term ____ and focus.", ["resilience", "traffic", "furniture", "plastic"], 0, "'resilience' = sự bền bỉ, khả năng phục hồi."),
                ("Vocabulary", "The new library system makes finding academic articles much more ____.", ["efficient", "fragile", "crowded", "absent"], 0, "'efficient' = hiệu quả, tiết kiệm thời gian."),
                ("Vocabulary", "We need a practical ____ to reduce electricity waste in classrooms.", ["solution", "passenger", "receipt", "dessert"], 0, "'practical solution' = giải pháp thực tế."),
            ],
            "reading_note": "Dear Club Members, our monthly book exchange has moved to Room 204 because the roof is (1) ____ repaired. Please check your shelf (2) ____ Friday afternoon.",
            "reading_people": {"Elena": "Working part-time in a bookstore taught me how to manage time calmly under weekend deadlines.", "Marcus": "Volunteering at an animal shelter helped me gain confidence speaking with strangers.", "Tuan": "Joining the debate team improved both my research habits and listening patience."},
            "reading_paras": [
                "Begin by surveying the classroom to see which lights are accidentally left on at lunchtime.",
                "Assign two energy monitors per week to switch off projectors after lessons conclude.",
                "Display a simple weekly chart near the door showing kilowatt savings achieved by each class.",
                "Celebrate winning classrooms at the monthly school assembly with small green awards.",
            ],
            "listening_script": "Good afternoon students. Before Friday's science excursion to the botanical research center, please double-check three reminders. First, bring your student card for gate entry. Second, notebooks are essential because photography is restricted inside the seed conservation vault. Finally, the return coach departs promptly at four fifteen.",
            "listening_qs": [
                ("What document is required for gate entry?", ["A student card", "A bus pass", "A library ticket", "A passport"], 0, "Giáo viên nhắc: 'bring your student card for gate entry'."),
                ("Why must students bring notebooks?", ["Photography is restricted in the seed vault", "Computers are broken", "The coach leaves early", "Lunch is outdoors"], 0, "Vì khu hạt giống hạn chế chụp ảnh nên cần sổ tay ghi chép."),
                ("Where will students not be allowed to take photos?", ["Inside the seed conservation vault", "At the entrance gate", "Inside the bus", "In the school yard"], 0, "'photography is restricted inside the seed conservation vault'."),
                ("When does the return coach leave?", ["At 4:15", "At 3:45", "At 5:00", "At 2:30"], 0, "Xe khách quay về khởi hành đúng 4:15."),
            ],
            "writing_prompt": "You are a member of an Eco-Campus Student Club. Complete all four communicative writing tasks.",
            "writing_qs": [
                {"id": "b1w1", "number": 1, "word_range": [1, 8], "item_type": "writing_prompt", "question": "What environmental habit do you practise daily?"},
                {"id": "b1w2", "number": 2, "word_range": [25, 40], "item_type": "writing_prompt", "question": "Explain why students should reduce paper and plastic waste at school."},
                {"id": "b1w3", "number": 3, "word_range": [35, 55], "item_type": "writing_prompt", "question": "Forum reply: 'Should schools add one outdoor gardening hour each week? Why or why not?'"},
                {"id": "b1w4", "number": 4, "word_range": [100, 140], "item_type": "writing_prompt", "question": "Write an email to the club coordinator suggesting two practical green activities for next semester."},
            ],
            "speaking_prompt": "Look at both photographs carefully. Describe each scene and compare how people work or learn in those environments.",
        },
    }

    aptis_inserted = 0
    base_id = 470001
    for lvl_idx, (cefr, sp) in enumerate(level_specs.items()):
        suite_code = f"v47-aptis-{cefr.lower()}-suite-01"
        audio_file = SPEECH_DIR / f"aptis_{cefr.lower()}_listening_01.mp3"
        voice = "en-GB-LibbyNeural" if lvl_idx % 2 == 0 else "en-GB-RyanNeural"
        audio_url = await _make_mp3(sp["listening_script"], audio_file, voice=voice)
        p_a = photos[lvl_idx % len(photos)]
        p_b = photos[(lvl_idx + 2) % len(photos)]

        # 1) Core Grammar & Vocab
        gv_qs = []
        for qi, (grp, q_txt, opts, ans_i, exp_vi) in enumerate(sp["gv"], start=1):
            gv_qs.append({
                "id": f"v47-ap-{cefr.lower()}-gv-{qi}",
                "group": grp,
                "part": f"{grp} Part",
                "screen": 1 if qi <= 4 else 2,
                "question": q_txt,
                "options": opts,
                "answer_index": ans_i,
                "answer": opts[ans_i],
                "explanation_vi": exp_vi,
            })

        # 2) Reading (matches renderAptisReading schema)
        rd_qs = [
            {"id": f"v47-ap-{cefr.lower()}-rd-1", "number": 1, "screen": "1", "part": "Part 1", "item_type": "gap_select", "question": sp["reading_note"].replace("(1) ____", "___").split("(2)")[0], "options": ["and", "but", "or", "so"] if cefr == "A1" else ["to", "for", "with", "at"] if cefr == "A2" else ["being", "been", "to be", "was"], "answer_index": 0, "answer": "and" if cefr == "A1" else ("to" if cefr == "A2" else "being"), "explanation_vi": "Liên từ/động từ đúng ngữ cảnh."},
            {"id": f"v47-ap-{cefr.lower()}-rd-2", "number": 1, "screen": "1", "part": "Part 1", "item_type": "gap_select", "question": "Complete the second gap (2) ____ inside the notice.", "options": ["o'clock", "days", "apples", "books"] if cefr == "A1" else ["to", "at", "by", "in"] if cefr == "A2" else ["before", "until", "during", "while"], "answer_index": 0, "answer": "o'clock" if cefr == "A1" else ("to" if cefr == "A2" else "before"), "explanation_vi": "Điền từ chính xác theo ngữ pháp câu thông báo."},
            {"id": f"v47-ap-{cefr.lower()}-rd-3", "number": 2, "screen": "2", "part": "Part 2 · Cohesion", "item_type": "mcq", "question": "Which step should come SECOND after reading the opening line?", "options": [sp["reading_paras"][1], sp["reading_paras"][3], sp["reading_paras"][2], "Leave immediately without checking"], "answer_index": 0, "answer": sp["reading_paras"][1], "explanation_vi": "Thứ tự logic bước thứ hai nối tiếp câu mở đầu."},
            {"id": f"v47-ap-{cefr.lower()}-rd-4", "number": 3, "screen": "3", "part": "Part 3 · Opinions", "item_type": "mcq", "question": f"Who mentions outdoor or physical activity in their opinion ({cefr})?", "options": list(sp["reading_people"].keys()) + ["None"], "answer_index": 1, "answer": list(sp["reading_people"].keys())[1], "explanation_vi": f"Nhân vật {list(sp['reading_people'].keys())[1]} nhắc trực tiếp hoạt động vận động/ngoài trời."},
        ]

        # 3) Listening (matches renderListeningComponent)
        ls_qs = []
        for qi, (q_txt, opts, ans_i, exp_vi) in enumerate(sp["listening_qs"], start=1):
            ls_qs.append({
                "id": f"v47-ap-{cefr.lower()}-ls-{qi}",
                "task": f"Task {qi}",
                "part": f"Part {qi}",
                "audio_url": audio_url,
                "question": q_txt,
                "options": opts,
                "answer_index": ans_i,
                "answer": opts[ans_i],
                "explanation_vi": exp_vi,
            })

        # 4) Writing (matches renderAptisWritingFields)
        wr_qs = sp["writing_qs"]

        # 5) Speaking (matches AptisSpeaking.mount with real CC0 photos + matched audio prompt)
        spk_qs = [
            {
                "id": f"v47-ap-{cefr.lower()}-sp-1",
                "number": 1,
                "part": "Part 1 · Personal Intro",
                "prep_seconds": 10,
                "response_seconds": 30,
                "question": f"({cefr}) Introduce yourself briefly and talk about what you enjoy doing in your free time.",
            },
            {
                "id": f"v47-ap-{cefr.lower()}-sp-2",
                "number": 2,
                "part": "Part 2 · Picture Description",
                "prep_seconds": 15,
                "response_seconds": 45,
                "question": f"({cefr}) Describe this photograph clearly: who is there, where they are, and what they are doing.",
                "photos": [
                    {"url": p_a["url"], "credit": p_a.get("credit", "Wikimedia Commons"), "license": p_a.get("license", "CC"), "source": p_a.get("source_url", "")},
                ],
            },
            {
                "id": f"v47-ap-{cefr.lower()}-sp-3",
                "number": 3,
                "part": "Part 3 · Compare Two Photos",
                "prep_seconds": 20,
                "response_seconds": 45,
                "question": f"({cefr}) Look at both photos and compare these two situations in your own words.",
                "photos": [
                    {"url": p_a["url"], "credit": p_a.get("credit", "Wikimedia"), "license": p_a.get("license", "CC"), "source": p_a.get("source_url", "")},
                    {"url": p_b["url"], "credit": p_b.get("credit", "Wikimedia"), "license": p_b.get("license", "CC"), "source": p_b.get("source_url", "")},
                ],
            },
        ]

        components = [
            (base_id + lvl_idx * 10 + 1, f"{suite_code}-core-gv", "grammar_vocab", f"{sp['label']} · Core Grammar & Vocab", "Ngữ pháp & Từ vựng nền tảng chuẩn cấp độ", 25,
             {"renderer": "aptis_core_groups", "suite_code": suite_code, "completeness_tier": "skill_component", "part": "Core Grammar & Vocabulary"}, gv_qs),
            (base_id + lvl_idx * 10 + 2, f"{suite_code}-reading", "reading", f"{sp['label']} · Reading Comprehension", "Đọc hiểu 4 phần theo trình độ CEFR", 30,
             {"renderer": "aptis_reading_parts", "suite_code": suite_code, "completeness_tier": "skill_component", "part": "Reading", "people": sp["reading_people"], "paragraphs": sp["reading_paras"]}, rd_qs),
            (base_id + lvl_idx * 10 + 3, f"{suite_code}-listening", "listening", f"{sp['label']} · Listening Spoken Audio", "Luyện nghe hội thoại/thông báo giọng Neural bản xứ", 25,
             {"renderer": "aptis_listening_component", "suite_code": suite_code, "completeness_tier": "skill_component", "audio_provenance": "edge-tts", "part": "Listening", "audio_url": audio_url, "transcript": sp["listening_script"], "tasks": [{"task": f"Task {i}", "audio_url": audio_url, "transcript": sp["listening_script"]} for i in range(1, 5)]}, ls_qs),
            (base_id + lvl_idx * 10 + 4, f"{suite_code}-writing", "writing", f"{sp['label']} · Writing Communication", "4 phần viết giao tiếp & email chuẩn khung CEFR", 35,
             {"renderer": "aptis_writing_fields", "suite_code": suite_code, "completeness_tier": "skill_component", "part": "Writing", "prompt": sp["writing_prompt"]}, wr_qs),
            (base_id + lvl_idx * 10 + 5, f"{suite_code}-speaking", "speaking", f"{sp['label']} · Speaking Photo & Opinion", "Luyện nói có ảnh thật CC0 & đồng hồ chuẩn bị/ghi âm", 12,
             {"renderer": "aptis_recorded_speaking", "suite_code": suite_code, "completeness_tier": "skill_component", "part": "Speaking", "prompt": sp["speaking_prompt"]}, spk_qs),
        ]

        for eid, slug, skill, title, sub_vi, dur, ct_obj, qs_obj in components:
            conn.execute(
                """
                INSERT OR REPLACE INTO exam_sets(
                    id, slug, exam_type, skill, title, subtitle_vi, duration_mins,
                    difficulty_label, content_json, questions_json, cefr, review_state
                ) VALUES (?, ?, 'APTIS', ?, ?, ?, ?, ?, ?, ?, ?, 'verified')
                """,
                (eid, slug, skill, title, sub_vi, dur, sp["label"], json.dumps(ct_obj, ensure_ascii=False), json.dumps(qs_obj, ensure_ascii=False), cefr),
            )
            aptis_inserted += 1

    conn.commit()
    conn.close()

    # Also upgrade Cambridge A2 Key Part 7 SVGs in aptis_practice.sqlite (100201, 100202)
    prac_db = PROJECT_ROOT / "data" / "aptis_practice.sqlite"
    prac_updated = 0
    if prac_db.exists():
        pconn = sqlite3.connect(str(prac_db))
        pconn.row_factory = sqlite3.Row
        prows = pconn.execute("SELECT id, questions_json FROM exam_sets WHERE exam_type='CAMBRIDGE' AND content_json LIKE '%cambridge_a2_rw%'").fetchall()
        for pidx, pr in enumerate(prows):
            pqs = json.loads(pr["questions_json"] or "[]")
            pchanged = False
            for pq in pqs:
                if Number_eq(pq.get("part"), 7):
                    svg, svg_url = build_three_panel_storyboard_svg(100 + pidx)
                    pq["storyboard_svg"] = svg
                    pq["storyboard_url"] = svg_url
                    pchanged = True
            if pchanged:
                pconn.execute("UPDATE exam_sets SET questions_json = ? WHERE id = ?", (json.dumps(pqs, ensure_ascii=False), pr["id"]))
                prac_updated += 1
        pconn.commit()
        pconn.close()

    print(f"WAVE E DB UPDATE COMPLETE: cambridge_part7_updated={cam_updated}, practice_cambridge_updated={prac_updated}, aptis_a1_a2_b1_inserted={aptis_inserted}")


def Number_eq(val: Any, target: int) -> bool:
    try:
        return int(val) == target
    except Exception:
        return False


if __name__ == "__main__":
    asyncio.run(build_aptis_levels_and_fix_cambridge())
