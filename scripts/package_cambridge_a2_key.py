"""Publish independently authored Cambridge A2 Key & A2 Key for Schools practice components."""
import hashlib
import json
from pathlib import Path
import sqlite3
import wave

ROOT = Path(__file__).resolve().parents[1]


def build_a2_key_rw_questions(is_schools: bool) -> tuple[dict, list[dict]]:
    if not is_schools:
        p1 = [
            ("k-p1-1", "Notice: 'CITY SWIMMING POOL — Closed every Tuesday morning until 11:00 for water testing.'", ["You cannot swim here before 11 a.m. on Tuesdays.", "The pool closes early on Tuesday evenings.", "Swimming lessons are free every Tuesday."], "A", "Biển báo ghi đóng cửa sáng thứ Ba đến 11:00."),
            ("k-p1-2", "Text message from Maya: 'Sam, the train was delayed, so I'll meet you outside the cinema at 7:15 instead of 7:00.'", ["Maya wants to buy tickets at 7:00.", "Maya will arrive fifteen minutes later than planned.", "Sam should take a different train."], "B", "7:15 muộn hơn 7:00 đúng 15 phút."),
            ("k-p1-3", "Sign in bookshop: 'Buy two travel guides, get the cheapest map half price — today only!'", ["All maps are 50% off when you buy any book.", "Maps are cheaper today if you buy two travel guides.", "Travel guides are half price all week."], "B", "Chỉ giảm 50% bản đồ khi mua hai sách hướng dẫn du lịch trong hôm nay."),
            ("k-p1-4", "Email from Chef: 'All kitchen staff must wear white aprons before entering the food preparation area.'", ["Staff can choose any apron colour.", "Aprons should be put on prior to entering the kitchen zone.", "Only visitors need to wear white aprons."], "B", "'before entering' tương đương 'prior to entering'."),
            ("k-p1-5", "Bus stop notice: 'Route 14 stops at Central Market only on Saturdays and Sundays.'", ["Route 14 skips Central Market on weekdays.", "Buses on Route 14 do not run on weekends.", "Central Market is closed on Saturdays."], "A", "Chỉ dừng cuối tuần nghĩa là ngày thường không dừng."),
            ("k-p1-6", "Library note: 'Please return borrowed laptops to the reception desk, not the book drop box.'", ["Laptops can be placed in the outside book box.", "Wait at reception to borrow a new book.", "Hand laptops back directly to staff at the desk."], "C", "Phải trả laptop tại quầy lễ tân, không bỏ vào hộp trả sách."),
        ]
        p2_intro = (
            "Read the three descriptions of weekend cookery classes.\n"
            "• A (Harbor Kitchen): Small classes on Saturday afternoons. Ingredients included; great for beginners making bread.\n"
            "• B (Green Bowl Studio): Sunday morning vegetarian workshops. Bring your own containers to take food home.\n"
            "• C (Chef Marco's Loft): Friday evening pasta masterclasses for people who already cook regularly."
        )
        p2 = [
            ("k-p2-1", "Which class takes place on a weekday evening?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "C", "Thứ Sáu tối là tối ngày trong tuần (Friday evening)."),
            ("k-p2-2", "Which class is best for someone with little cooking experience?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "A", "Harbor Kitchen ghi 'great for beginners'."),
            ("k-p2-3", "Which class asks students to bring something from home?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "B", "Green Bowl Studio yêu cầu mang hộp đựng từ nhà."),
            ("k-p2-4", "Which class focuses on meat-free dishes?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "B", "Vegetarian workshops = món chay."),
            ("k-p2-5", "Which class teaches students how to bake?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "A", "Making bread = làm bánh mì."),
            ("k-p2-6", "Which class is designed for confident cooks?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "C", "'for people who already cook regularly'."),
            ("k-p2-7", "Which class finishes before lunchtime?", ["Harbor Kitchen", "Green Bowl Studio", "Chef Marco's Loft"], "B", "Sunday morning diễn ra trước bữa trưa."),
        ]
        p3_passage = (
            "Opening a Community Tool Library\n"
            "Last spring, neighbours in Oakwood noticed that dozens of households owned expensive drills, ladders, and garden shears that sat unused in garages for most of the year. "
            "Instead of everyone buying new equipment, twenty residents donated spare tools to a small room behind the town hall. "
            "Anyone living in Oakwood can borrow up to three items for one week by paying a tiny annual membership fee of five pounds. "
            "At first, coordinator Ben Alvarez worried that tools would break or disappear, yet after twelve months almost every item came back clean and ready for the next borrower. "
            "Several retired carpenters even volunteer on Saturday mornings to sharpen blades and teach young renters basic home repairs."
        )
        p3 = [
            ("k-p3-1", "Why did residents start the Oakwood tool library?", ["Local shops stopped selling garden tools.", "Many household tools were rarely used by their owners.", "The town hall needed money for building repairs."], "B", "Dụng cụ nằm im trong gara hầu hết thời gian trong năm."),
            ("k-p3-2", "How much do members pay to join for a year?", ["Nothing at all", "Five pounds", "Three pounds per item"], "B", "'annual membership fee of five pounds'."),
            ("k-p3-3", "What was Ben Alvarez's concern at the beginning?", ["Tools might get damaged or lost.", "Not enough people would donate money.", "The town hall room would be too cold."], "A", "Ben lo ngại dụng cụ bị hỏng hoặc biến mất."),
            ("k-p3-4", "What happened during the first year?", ["Half the tools needed replacing.", "Most borrowed items were returned in good condition.", "Only retired workers used the service."], "B", "Hầu như mọi món đều được trả lại sạch sẽ."),
            ("k-p3-5", "What do retired carpenters do on Saturdays?", ["Deliver tools to people's homes", "Fix tools and show newcomers how to repair things", "Sell handmade wooden furniture"], "B", "Họ mài lưỡi dao và dạy người thuê nhà trẻ sửa chữa cơ bản."),
        ]
        p4_passage = (
            "The Night Sky Watchers\n"
            "Every August, thousands of people travel away from bright city lights to (19) ___ meteor showers in clear mountain air. "
            "You do not need an expensive telescope; warm blankets and patience are (20) ___ important. "
            "Astronomers suggest arriving an hour before midnight so your eyes can (21) ___ to the darkness. "
            "Avoid checking your phone screen, (22) ___ the bright light makes faint stars hard to see. "
            "Many local clubs also (23) ___ hot tea and star charts for families who stay (24) ___ dawn."
        )
        p4 = [
            ("k-p4-1", "Gap (19)", ["watch", "look", "listen"], "A", "'watch meteor showers' là collocation đúng."),
            ("k-p4-2", "Gap (20)", ["much", "more", "most"], "B", "So sánh hơn với 'important': 'more important'."),
            ("k-p4-3", "Gap (21)", ["adjust", "decide", "collect"], "A", "'adjust to the darkness' = thích nghi với bóng tối."),
            ("k-p4-4", "Gap (22)", ["although", "because", "unless"], "B", "Mệnh đề chỉ nguyên nhân dùng 'because'."),
            ("k-p4-5", "Gap (23)", ["provide", "spend", "allow"], "A", "'provide hot tea' = cung cấp trà nóng."),
            ("k-p4-6", "Gap (24)", ["until", "since", "during"], "A", "'stay until dawn' = ở lại cho tới bình minh."),
        ]
        p5_passage = (
            "Email from Nadia:\n"
            "Hi Leo,\n"
            "Thanks (25) ___ inviting me to your photography exhibition next Saturday! "
            "I would love (26) ___ come with my sister, who has just bought (27) ___ new camera. "
            "What time (28) ___ the gallery open in the morning? "
            "If we arrive around ten o'clock, will we have enough time (29) ___ see all the portraits before lunch? "
            "Let me know so we can book (30) ___ train tickets tonight."
        )
        p5 = [
            ("k-p5-1", "Gap (25) — Thanks ___ inviting me", "for", "Thanks for + V-ing."),
            ("k-p5-2", "Gap (26) — I would love ___ come", "to", "would love to + V."),
            ("k-p5-3", "Gap (27) — bought ___ new camera", "a", "Danh từ đếm được số ít 'new camera' cần mạo từ 'a'."),
            ("k-p5-4", "Gap (28) — What time ___ the gallery open", "does", "Câu hỏi hiện tại đơn chủ ngữ số ít 'the gallery' dùng 'does'."),
            ("k-p5-5", "Gap (29) — enough time ___ see", "to", "'enough time to + V'."),
            ("k-p5-6", "Gap (30) — book ___ train tickets", "our", "Sở hữu 'our' (vé tàu của chúng tôi) hoặc 'the' — mẫu chuẩn 'our'."),
        ]
        p6_prompt = "You want to invite your English friend Alex to go cycling with you this Sunday. Write an email to Alex. Say where you want to cycle, what time to meet, and what Alex should bring."
        p7_svg = (
            "<svg viewBox='0 0 600 180' class='w-full rounded-xl bg-white border border-slate-200'>"
            "<rect x='10' y='12' width='180' height='156' rx='10' fill='#F8FAFC' stroke='#94A3B8' stroke-width='2'/>"
            "<text x='22' y='32' font-size='12' font-weight='bold' fill='#0F172A'>1. Sunny Departure</text>"
            "<circle cx='155' cy='42' r='14' fill='#FBBF24'/><path d='M35 125 L65 85 L95 125 Z' fill='#10B981'/>"
            "<circle cx='50' cy='140' r='8' fill='#334155'/><line x1='50' y1='115' x2='50' y2='132' stroke='#334155' stroke-width='3'/>"
            "<text x='22' y='158' font-size='10' fill='#475569'>Two hikers set off happily</text>"
            "<rect x='210' y='12' width='180' height='156' rx='10' fill='#F1F5F9' stroke='#94A3B8' stroke-width='2'/>"
            "<text x='222' y='32' font-size='12' font-weight='bold' fill='#0F172A'>2. Sudden Rain</text>"
            "<ellipse cx='300' cy='58' rx='36' ry='16' fill='#64748B'/><line x1='282' y1='80' x2='276' y2='98' stroke='#3B82F6' stroke-width='2'/>"
            "<line x1='302' y1='80' x2='296' y2='98' stroke='#3B82F6' stroke-width='2'/><line x1='322' y1='80' x2='316' y2='98' stroke='#3B82F6' stroke-width='2'/>"
            "<text x='222' y='158' font-size='10' fill='#475569'>Dark clouds &amp; lost map</text>"
            "<rect x='410' y='12' width='180' height='156' rx='10' fill='#ECFDF5' stroke='#10B981' stroke-width='2'/>"
            "<text x='422' y='32' font-size='12' font-weight='bold' fill='#065F46'>3. Warm Shelter</text>"
            "<polygon points='450,95 500,62 550,95' fill='#F97316'/><rect x='462' y='95' width='76' height='45' fill='#FDBA74'/>"
            "<text x='422' y='158' font-size='10' fill='#065F46'>Hot drinks at mountain cafe</text>"
            "</svg>"
        )
        p7_prompt = "Look at the three pictures. Write the story shown in the pictures. Write 35 words or more."
    else:
        p1 = [
            ("ks-p1-1", "School notice: 'SCIENCE CLUB — Room 12B is being painted today, so meet in the library after 3:15.'", ["Science Club is cancelled this week.", "Students should go to a different room for Science Club today.", "The library closes early at 3:15."], "B", "Phòng 12B đang sơn nên chuyển sang thư viện."),
            ("ks-p1-2", "Message from Coach Dan: 'Football practice moves indoors to the gym if it rains at 4 p.m.'", ["Training will always be inside the gym.", "Players should check the weather before practice.", "Football practice starts later at 5 p.m."], "B", "Nếu trời mưa thì chuyển vào phòng gym."),
            ("ks-p1-3", "Canteen sign: 'Bring your own reusable water bottle and get free lemon water at lunch.'", ["Water bottles are on sale in the canteen.", "Students with reusable bottles do not pay for lemon water.", "Lunch is free for everyone on Friday."], "B", "Mang bình nước cá nhân sẽ được nước chanh miễn phí."),
            ("ks-p1-4", "Class note: 'Please hand in geography posters by Thursday so we can display them for Parents' Evening.'", ["Students need to finish posters before Thursday ends.", "Parents will bring posters on Thursday.", "Geography class is only for parents."], "A", "'by Thursday' = hạn chót là thứ Năm."),
            ("ks-p1-5", "Music room sign: 'Do not leave guitars near the radiator after practice.'", ["Put guitars away from the heater.", "Guitars must stay next to the radiator.", "Only teachers may play the guitars."], "A", "'radiator' là lò sưởi; không để đàn gần đó."),
            ("ks-p1-6", "Text from Linh: 'I forgot my maths workbook! Can I share yours during first period?'", ["Linh wants to borrow a ruler.", "Linh asks to look at a classmate's workbook in lesson one.", "Linh is going home to fetch her book."], "B", "'share yours during first period' = xem chung vở ở tiết 1."),
        ]
        p2_intro = (
            "Read about three after-school clubs.\n"
            "• A (Robotics Lab): Tuesday afternoons; build small solar cars in teams of three.\n"
            "• B (School Radio): Wednesday lunchtimes; interview teachers and record short music shows.\n"
            "• C (Green Gardeners): Thursday afternoons; grow vegetables outdoors and sell them at the school fair."
        )
        p2 = [
            ("ks-p2-1", "Which club meets during the midday break?", ["Robotics Lab", "School Radio", "Green Gardeners"], "B", "Wednesday lunchtimes = giờ nghỉ trưa."),
            ("ks-p2-2", "Which club lets students work outside?", ["Robotics Lab", "School Radio", "Green Gardeners"], "C", "'grow vegetables outdoors'."),
            ("ks-p2-3", "Which club involves working in small groups on machines?", ["Robotics Lab", "School Radio", "Green Gardeners"], "A", "Build small solar cars in teams of three."),
            ("ks-p2-4", "Which club raises items for a school event?", ["Robotics Lab", "School Radio", "Green Gardeners"], "C", "Sell vegetables at the school fair."),
            ("ks-p2-5", "Which club teaches audio recording skills?", ["Robotics Lab", "School Radio", "Green Gardeners"], "B", "Record short music shows."),
            ("ks-p2-6", "Which club meets on the second day of the school week?", ["Robotics Lab", "School Radio", "Green Gardeners"], "A", "Tuesday = ngày thứ hai của tuần học."),
            ("ks-p2-7", "Which club uses sunlight energy for its projects?", ["Robotics Lab", "School Radio", "Green Gardeners"], "A", "Solar cars = xe chạy năng lượng mặt trời."),
        ]
        p3_passage = (
            "Our School Newspaper Goes Digital\n"
            "For fifteen years, students at Maple High printed four hundred paper copies of The Maple Leaf every month. "
            "Last term, Year 9 editor Hana Nguyen noticed that half the printed pages ended up in recycling bins by Friday. "
            "Together with four classmates, Hana designed a clean website so students and parents could read articles on tablets or phones. "
            "At first, some teachers worried that fewer pupils would read longer stories online, yet views doubled within two months because readers could listen to short audio interviews alongside each article. "
            "The team now saves money on ink and paper and uses it to buy better microphones for student reporters."
        )
        p3 = [
            ("ks-p3-1", "Why did Hana suggest changing the school newspaper?", ["Printing took too long for teachers.", "Many paper copies were thrown away quickly.", "The school had no website at all."], "B", "Một nửa số bản in bị bỏ vào thùng tái chế trước thứ Sáu."),
            ("ks-p3-2", "How many students worked with Hana to build the site?", ["Three", "Four", "Fifteen"], "B", "'Together with four classmates'."),
            ("ks-p3-3", "Why did teachers feel uncertain at first?", ["They thought long articles might get fewer readers online.", "They did not know how to use tablets.", "The website cost too much to host."], "A", "Giáo viên lo học sinh ít đọc bài dài trên mạng."),
            ("ks-p3-4", "What helped make the digital paper more popular?", ["Free paper vouchers", "Audio interviews included with stories", "Shorter school days"], "B", "'listen to short audio interviews alongside each article'."),
            ("ks-p3-5", "What does the club buy with the money it saves?", ["New printers", "Microphones for student journalists", "Bus tickets for trips"], "B", "'buy better microphones for student reporters'."),
        ]
        p4_passage = (
            "Packing for a School Camping Trip\n"
            "Next month our class will spend two nights in Pine Valley. "
            "Remember to pack clothes that keep you dry if the weather (19) ___ suddenly. "
            "A light torch is useful when walking back to your tent (20) ___ dark. "
            "Please do not bring expensive electronics because there are (21) ___ power sockets in the forest camp. "
            "Teachers will carry first-aid kits and (22) ___ sure everyone stays on marked paths. "
            "Each group will also take turns (23) ___ simple campfire meals before playing (24) ___ games together."
        )
        p4 = [
            ("ks-p4-1", "Gap (19)", ["changes", "moves", "grows"], "A", "'weather changes' = thời tiết thay đổi."),
            ("ks-p4-2", "Gap (20)", ["after", "during", "over"], "A", "'after dark' = sau khi trời tối."),
            ("ks-p4-3", "Gap (21)", ["no", "none", "not"], "A", "'there are no power sockets'."),
            ("ks-p4-4", "Gap (22)", ["make", "do", "take"], "A", "'make sure' = đảm bảo."),
            ("ks-p4-5", "Gap (23)", ["cooking", "cook", "cooked"], "A", "'take turns + V-ing' = thay phiên nhau."),
            ("ks-p4-6", "Gap (24)", ["board", "wall", "desk"], "A", "'board games' = trò chơi cờ bàn."),
        ]
        p5_passage = (
            "Message from Tariq:\n"
            "Hi Kim,\n"
            "Are you busy (25) ___ Friday afternoon after school? "
            "Mr. Patel asked us (26) ___ tidy the art cupboard before the holidays. "
            "It shouldn't take longer (27) ___ thirty minutes if both of us help. "
            "After we finish, would you like to come to (28) ___ house for ice cream? "
            "My mum said we can watch a film (29) ___ the living room. "
            "Text me back (30) ___ you are free!"
        )
        p5 = [
            ("ks-p5-1", "Gap (25) — busy ___ Friday afternoon", "on", "Giới từ 'on' dùng trước thứ/buổi của thứ."),
            ("ks-p5-2", "Gap (26) — asked us ___ tidy", "to", "'ask someone to do something'."),
            ("ks-p5-3", "Gap (27) — longer ___ thirty minutes", "than", "'longer than'."),
            ("ks-p5-4", "Gap (28) — come to ___ house", "my", "'my house'."),
            ("ks-p5-5", "Gap (29) — watch a film ___ the living room", "in", "'in the living room'."),
            ("ks-p5-6", "Gap (30) — Text me back ___ you are free", "if", "'if you are free' = nếu bạn rảnh."),
        ]
        p6_prompt = "You borrowed your classmate Sam's English dictionary yesterday and forgot to give it back. Write a note to Sam. Apologise, say where the dictionary is now, and say when you will return it."
        p7_svg = (
            "<svg viewBox='0 0 600 180' class='w-full rounded-xl bg-white border border-slate-200'>"
            "<rect x='10' y='12' width='180' height='156' rx='10' fill='#EFF6FF' stroke='#3B82F6' stroke-width='2'/>"
            "<text x='22' y='32' font-size='12' font-weight='bold' fill='#1E3A8A'>1. Broken Bike</text>"
            "<circle cx='70' cy='115' r='16' fill='none' stroke='#1E293B' stroke-width='3'/><circle cx='130' cy='115' r='16' fill='none' stroke='#1E293B' stroke-width='3'/>"
            "<line x1='70' y1='115' x2='100' y2='85' stroke='#EF4444' stroke-width='3'/><line x1='100' y1='85' x2='130' y2='115' stroke='#EF4444' stroke-width='3'/>"
            "<text x='22' y='158' font-size='10' fill='#1E3A8A'>Flat tyre before school</text>"
            "<rect x='210' y='12' width='180' height='156' rx='10' fill='#FEF3C7' stroke='#F59E0B' stroke-width='2'/>"
            "<text x='222' y='32' font-size='12' font-weight='bold' fill='#78350F'>2. Friend Helps</text>"
            "<rect x='265' y='72' width='70' height='45' rx='8' fill='#F59E0B'/><circle cx='280' cy='125' r='9' fill='#1E293B'/><circle cx='320' cy='125' r='9' fill='#1E293B'/>"
            "<text x='222' y='158' font-size='10' fill='#78350F'>Neighbour offers a lift</text>"
            "<rect x='410' y='12' width='180' height='156' rx='10' fill='#ECFDF5' stroke='#10B981' stroke-width='2'/>"
            "<text x='422' y='32' font-size='12' font-weight='bold' fill='#065F46'>3. Arriving on Time</text>"
            "<rect x='460' y='65' width='80' height='60' fill='#A7F3D0' stroke='#059669' stroke-width='2'/>"
            "<text x='480' y='98' font-size='11' font-weight='bold' fill='#065F46'>SCHOOL</text>"
            "<text x='422' y='158' font-size='10' fill='#065F46'>Reached gate at 07:55</text>"
            "</svg>"
        )
        p7_prompt = "Look at the three pictures about a student's morning journey to school. Write the story shown in the pictures (35 words or more)."

    questions = []
    for qid, stem, opts, ans, exp in p1:
        questions.append({"id": qid, "part": 1, "item_type": "notice_mcq", "question": stem, "options": opts, "answer": opts["ABC".index(ans)], "answer_index": "ABC".index(ans), "explanation_vi": exp, "topic_tag": "Notices & Messages"})
    for qid, stem, opts, ans, exp in p2:
        questions.append({"id": qid, "part": 2, "item_type": "matching", "question": stem, "options": opts, "answer": opts["ABC".index(ans)], "answer_index": "ABC".index(ans), "explanation_vi": exp, "topic_tag": "Reading Matching"})
    for qid, stem, opts, ans, exp in p3:
        questions.append({"id": qid, "part": 3, "item_type": "reading_mcq", "question": stem, "options": opts, "answer": opts["ABC".index(ans)], "answer_index": "ABC".index(ans), "explanation_vi": exp, "topic_tag": "Reading Inference"})
    for qid, stem, opts, ans, exp in p4:
        questions.append({"id": qid, "part": 4, "item_type": "cloze_mcq", "question": stem, "options": opts, "answer": opts["ABC".index(ans)], "answer_index": "ABC".index(ans), "explanation_vi": exp, "topic_tag": "Vocabulary in Context"})
    for qid, stem, ans, exp in p5:
        questions.append({"id": qid, "part": 5, "item_type": "open_cloze", "question": stem, "answer": ans, "explanation_vi": exp, "topic_tag": "Grammar & Prepositions"})
    questions.append({"id": "k-p6" if not is_schools else "ks-p6", "part": 6, "item_type": "writing_prompt", "question": p6_prompt, "min_words": 25})
    questions.append({"id": "k-p7" if not is_schools else "ks-p7", "part": 7, "item_type": "writing_prompt", "question": p7_prompt, "storyboard_svg": p7_svg, "min_words": 35})

    content = {
        "renderer": "cambridge_a2_rw",
        "variant": "a2-key-for-schools" if is_schools else "a2-key",
        "volume": "Zopalish · Cambridge A2 Key for Schools" if is_schools else "Zopalish · Cambridge A2 Key",
        "part": "Reading & Writing · Parts 1–7",
        "completeness_tier": "component",
        "official_q_count": 32,
        "part2_stimulus": p2_intro,
        "part3_passage": p3_passage,
        "part4_passage": p4_passage,
        "part5_passage": p5_passage,
        "source_provenance": "Zopalish · original practice aligned to Cambridge A2 Key (2020+ revised format)",
        "format_source": "https://www.cambridgeenglish.org/exams-and-tests/key/",
    }
    return content, questions


def build_a2_speaking_sim() -> tuple:
    prompts = json.loads(Path(__file__).with_name("cambridge_speaking_prompts.json").read_text(encoding="utf-8"))
    audio_dir = ROOT / "web_portal" / "assets" / "cambridge-speaking"
    specs = [
        (1, "Part 1 · Interview", 5, 30),
        (1, "Part 1 · Topic Follow-up", 5, 30),
        (2, "Part 2 · Collaborative Task (Individual Simulation)", 15, 45),
    ]
    questions = []
    for idx, (num, label, prep_s, resp_s) in enumerate(specs):
        text = prompts[idx]
        fname = hashlib.sha256(text.encode("utf-8")).hexdigest() + ".wav"
        wav_path = audio_dir / fname
        assert wav_path.exists(), f"Missing synthetic prompt WAV: {wav_path}"
        with wave.open(str(wav_path), "rb") as w:
            assert w.getnframes() >= w.getframerate()
        questions.append({
            "id": f"cam-spk-{idx + 1}",
            "number": num,
            "task_type": label,
            "question": text,
            "prep_seconds": prep_s,
            "response_seconds": resp_s,
            "photos": [],
            "audio": f"/assets/cambridge-speaking/{fname}",
            "simulation_note": "Lưu ý: Trong kỳ thi Cambridge thật, Part 2 diễn ra tương tác cùng một thí sinh khác và giám khảo. Đây là chế độ mô phỏng cá nhân.",
        })
    content = {
        "renderer": "cambridge_speaking_sim",
        "variant": "a2-key",
        "volume": "Zopalish · Cambridge A2 Key",
        "part": "Speaking Simulation · Parts 1–2",
        "completeness_tier": "component",
        "synthetic_audio": True,
        "source_provenance": "Zopalish · original individual Speaking simulation (synthetic prompt audio)",
        "format_source": "https://www.cambridgeenglish.org/exams-and-tests/key/exam-format/",
    }
    return (
        100203,
        "zopalish-cambridge-a2-key-speaking-01",
        "CAMBRIDGE",
        "speaking",
        "Cambridge A2 Key · Speaking Simulation",
        "Mô phỏng cá nhân Speaking Parts 1–2 (ghi rõ khác biệt so với phòng thi có cặp thí sinh thật).",
        10,
        "A2",
        json.dumps(content, ensure_ascii=False),
        json.dumps(questions, ensure_ascii=False),
        "A2",
    )


def main():
    c1, q1 = build_a2_key_rw_questions(is_schools=False)
    c2, q2 = build_a2_key_rw_questions(is_schools=True)
    rows = [
        (
            100201,
            "zopalish-cambridge-a2-key-rw-01",
            "CAMBRIDGE",
            "reading_writing",
            "Cambridge A2 Key · Reading & Writing (Set 01)",
            "Đủ 7 phần chuẩn định dạng mới: Biển báo, Nối thông tin, Đọc hiểu, Điền từ, Email (>=25 từ), Truyện tranh (>=35 từ).",
            60,
            "A2 Key",
            json.dumps(c1, ensure_ascii=False),
            json.dumps(q1, ensure_ascii=False),
            "A2",
        ),
        (
            100202,
            "zopalish-cambridge-a2-key-schools-rw-01",
            "CAMBRIDGE",
            "reading_writing",
            "Cambridge A2 Key for Schools · Reading & Writing (Set 01)",
            "Phiên bản học đường 7 phần đầy đủ: CLB trường học, Báo trường, Trắc nghiệm điền từ & Kể chuyện theo tranh.",
            60,
            "A2 Key for Schools",
            json.dumps(c2, ensure_ascii=False),
            json.dumps(q2, ensure_ascii=False),
            "A2",
        ),
        build_a2_speaking_sim(),
    ]
    uri = (ROOT / "data/aptis_practice.sqlite").as_uri() + "?mode=rw"
    with sqlite3.connect(uri, uri=True) as db:
        for row in rows:
            db.execute(
                """
                INSERT INTO exam_sets (id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    slug=excluded.slug,
                    exam_type=excluded.exam_type,
                    skill=excluded.skill,
                    title=excluded.title,
                    subtitle_vi=excluded.subtitle_vi,
                    duration_mins=excluded.duration_mins,
                    difficulty_label=excluded.difficulty_label,
                    content_json=excluded.content_json,
                    questions_json=excluded.questions_json,
                    cefr=excluded.cefr
                """,
                row,
            )
    print(f"Packaged {len(rows)} Cambridge A2 Key / Schools sets.")


if __name__ == "__main__":
    main()
