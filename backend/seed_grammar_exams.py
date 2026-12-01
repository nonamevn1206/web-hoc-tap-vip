"""
OmniEnglish AI — 60+ A1-C2 Grammar Modules (10 per CEFR level) & 525+ Exam Questions (IELTS, TOEIC, Aptis).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from backend.seed_aptis_and_more import _mcq, build_extra_exam_sets

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _extra_6_grammar_modules() -> list[dict[str, Any]]:
    """1 extra high-impact module per CEFR level (A1..C2) to bring 54 -> 60 (10 per level)."""
    return [
        {
            "slug": "a1-possessive-pronouns-adjectives",
            "cefr": "A1",
            "order_num": 10,
            "title_vi": "Tính từ & Đại từ Sở hữu (My vs Mine, Its vs It's)",
            "title_en": "Possessive Adjectives vs Possessive Pronouns",
            "summary_vi": "Phân biệt rõ 'my book' với 'mine', tránh nhầm 'its' (sở hữu) và 'it's' (it is).",
            "formula": "my/your/his/her/its/our/their + Noun  |  mine/yours/his/hers/ours/theirs (đứng độc lập)",
            "explanation_vi": "Tính từ sở hữu luôn phải có danh từ theo sau. Đại từ sở hữu đứng một mình thay cho cả cụm (my phone -> mine). Đặc biệt 'its' KHÔNG có dấu nháy đơn!",
            "traps_vi": "Bẫy 1: Viết 'The dog wagged it's tail' (SAI -> phải là 'its tail'). Bẫy 2: Viết 'This seat is my' (SAI -> 'mine').",
            "examples_json": json.dumps([
                {"en": "This is my laptop, and that charger on the desk is mine too.", "vi": "Đây là laptop của tôi, và cục sạc trên bàn kia cũng là của tôi."},
                {"en": "The company updated its privacy policy yesterday.", "vi": "Công ty đã cập nhật chính sách bảo mật của mình hôm qua."},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "The museum opened ____ new wing last month.", "options": ["its", "it's", "it", "hers"], "answer_index": 0, "explanation_vi": "Tính từ sở hữu của vật là 'its' (không có dấu nháy)."},
                {"prompt": "My suitcase is black; which one is ____?", "options": ["yours", "your", "you", "you're"], "answer_index": 0, "explanation_vi": "Đứng cuối câu không có danh từ theo sau dùng đại từ sở hữu 'yours'."},
            ], ensure_ascii=False),
        },
        {
            "slug": "a2-used-to-habits",
            "cefr": "A2",
            "order_num": 20,
            "title_vi": "Thói quen Quá khứ (Used to + V vs Be used to + V-ing)",
            "title_en": "Past Habits: Used to vs Be Used to",
            "summary_vi": "Diễn đạt điều từng làm trong quá khứ và phân biệt với 'quen với việc gì' ở hiện tại.",
            "formula": "S + used to + V (đã từng)  |  S + be/get used to + V-ing/N (quen với)",
            "explanation_vi": "'Used to + V' nói về thói quen hoặc trạng thái đã chấm dứt trong quá khứ. 'Be used to + V-ing' nói về việc đã quen thuộc không còn bỡ ngỡ.",
            "traps_vi": "Cấu trúc phủ định/nghi vấn phải bỏ 'd': 'Did you use to...?' / 'didn't use to...'.",
            "examples_json": json.dumps([
                {"en": "I used to commute by motorbike, but now I take the metro.", "vi": "Tôi từng đi làm bằng xe máy, nhưng giờ tôi đi tàu điện."},
                {"en": "She is used to working in fast-paced newsrooms.", "vi": "Cô ấy đã quen với việc làm việc trong tòa soạn nhịp độ cao."},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "Did your grandfather ____ live near the harbor?", "options": ["use to", "used to", "using to", "uses to"], "answer_index": 0, "explanation_vi": "Sau 'Did' động từ trở về nguyên mẫu 'use to'."},
                {"prompt": "After six months in London, Minh is used to ____ on the left.", "options": ["driving", "drive", "drove", "driven"], "answer_index": 0, "explanation_vi": "'be used to' đi với V-ing."},
            ], ensure_ascii=False),
        },
        {
            "slug": "b1-modals-deduction",
            "cefr": "B1",
            "order_num": 30,
            "title_vi": "Động từ Khuyết thiếu Suy đoán (Must / Might / Can't)",
            "title_en": "Modals of Deduction (Present & Past)",
            "summary_vi": "Suy luận logic mức độ chắc chắn (95% chắc chắn -> must; 50% -> might; 0% -> can't).",
            "formula": "Hiện tại: must/might/can't + V  |  Quá khứ: must/might/can't + have + V3",
            "explanation_vi": "Không dùng 'mustn't' để suy đoán phủ định! Phủ định chắc chắn của 'must' trong suy đoán là 'can't' (Ví dụ: She can't be at home—her car is gone).",
            "traps_vi": "Sai lầm phổ biến: 'He mustn't have forgotten' -> SAI! Phải dùng 'He can't have forgotten'.",
            "examples_json": json.dumps([
                {"en": "The pavement is soaking wet; it must have rained overnight.", "vi": "Vỉa hè ướt sũng; chắc hẳn đêm qua trời đã mưa."},
                {"en": "You can't be hungry already—we finished lunch twenty minutes ago!", "vi": "Chắc chắn bạn chưa thể đói đâu—chúng ta mới ăn trưa 20 phút trước!"},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "All the office lights are off. Everyone ____ home already.", "options": ["must have gone", "mustn't have gone", "should go", "can go"], "answer_index": 0, "explanation_vi": "Suy đoán chắc chắn sự việc đã xảy ra trong quá khứ: must have + V3."},
                {"prompt": "That ____ be Sarah at the gate; she flew to Singapore this morning.", "options": ["can't", "mustn't", "shouldn't", "needn't"], "answer_index": 0, "explanation_vi": "Suy đoán phủ định chắc chắn dùng 'can't'."},
            ], ensure_ascii=False),
        },
        {
            "slug": "b2-participle-clauses-advanced",
            "cefr": "B2",
            "order_num": 40,
            "title_vi": "Mệnh đề Phân từ Rút gọn & Lỗi Treo Chủ ngữ (Dangling Modifiers)",
            "title_en": "Participle Clauses & Avoiding Dangling Modifiers",
            "summary_vi": "Rút gọn câu nâng band Writing lên 7.5+ mà không mắc lỗi lệch chủ ngữ.",
            "formula": "Chủ động: V-ing / Having + V3, S + V  |  Bị động: V3/ed, S + V",
            "explanation_vi": "Khi đặt cụm V-ing hoặc V3 ở đầu câu, chủ ngữ đứng ngay sau dấu phẩy BẮT BUỘC phải là chủ thể thực hiện/chịu tác động của phân từ đó.",
            "traps_vi": "Lỗi Dangling: 'Walking down the street, the skyscrapers looked huge' (Tòa nhà không thể đi bộ!). Phải sửa thành '...we saw huge skyscrapers'.",
            "examples_json": json.dumps([
                {"en": "Having analyzed three decades of rainfall data, the team published its forecast.", "vi": "Sau khi phân tích 30 năm dữ liệu mưa, nhóm nghiên cứu công bố dự báo."},
                {"en": "Built from cross-laminated timber, the pavilion stores carbon rather than emitting it.", "vi": "Được xây từ gỗ ép chéo, gian triển lãm lưu giữ carbon thay vì phát thải."},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "____ in 1922, the lighthouse still guides coastal ships today.", "options": ["Electrified", "Electrifying", "Having electrify", "To electrifying"], "answer_index": 0, "explanation_vi": "Ngọn hải đăng chịu tác động bị động (được điện khí hóa) -> dùng V3 'Electrified'."},
                {"prompt": "____ the security badge, Leo walked straight through the lobby.", "options": ["Having scanned", "Scanned", "Being scan", "To scanning"], "answer_index": 0, "explanation_vi": "Leo chủ động quét thẻ trước khi đi qua -> 'Having scanned'."},
            ], ensure_ascii=False),
        },
        {
            "slug": "c1-cleft-sentences-emphasis",
            "cefr": "C1",
            "order_num": 50,
            "title_vi": "Câu Chẻ Nhấn mạnh (It-Cleft, Wh-Cleft & All-Cleft)",
            "title_en": "Cleft Sentences for Academic Emphasis",
            "summary_vi": "Nhấn mạnh đúng trọng tâm luận điểm trong IELTS Writing & Speaking Part 3.",
            "formula": "It is/was + [X] + that/who...  |  What + S + V + is/was + [X]",
            "explanation_vi": "Câu chẻ giúp làm nổi bật nguyên nhân, giải pháp hoặc đối tượng tương phản trong bài nghị luận mà vẫn giữ giọng văn tự nhiên, thuyết phục.",
            "traps_vi": "Không dùng 'which' sau 'It is X...'; luôn dùng 'that' hoặc 'who' (cho người).",
            "examples_json": json.dumps([
                {"en": "It is consistent daily exposure, rather than cramming, that builds lasting fluency.", "vi": "Chính sự tiếp xúc đều đặn mỗi ngày, chứ không phải học nhồi, mới tạo ra sự trôi chảy bền vững."},
                {"en": "What urban commuters need most is reliable last-mile bus connections.", "vi": "Điều người đi làm đô thị cần nhất là kết nối xe buýt chặng cuối đáng tin cậy."},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "It was the revised shipping schedule ____ prevented the factory shutdown.", "options": ["that", "which", "whom", "whose"], "answer_index": 0, "explanation_vi": "Câu chẻ 'It was... that...' dùng 'that' cho vật/sự việc."},
                {"prompt": "____ matters most to young researchers is access to open datasets.", "options": ["What", "That", "Which", "How"], "answer_index": 0, "explanation_vi": "Cấu trúc Wh-cleft mở đầu bằng 'What' (= The thing that)."},
            ], ensure_ascii=False),
        },
        {
            "slug": "c2-subjunctive-hedging-inversion",
            "cefr": "C2",
            "order_num": 60,
            "title_vi": "Thức Giả định Học thuật & Ngôn ngữ Giảm nhẹ (Subjunctive & Hedging)",
            "title_en": "Mandative Subjunctive & C2 Academic Hedging",
            "summary_vi": "Viết đề xuất chính sách chuẩn Band 8.5–9.0 với thức giả định và ngôn ngữ thận trọng.",
            "formula": "It is imperative that + S + (should) + V-bare  |  tend to / arguably / appear to",
            "explanation_vi": "Sau động từ/tính từ yêu cầu (recommend, stipulate, imperative, vital) + 'that', động từ chia ở dạng nguyên mẫu không 'to' bất kể chủ ngữ số ít hay số nhiều.",
            "traps_vi": "Viết 'It is vital that the government allocates...' (C1 được chấp nhận ở Anh nhưng C2 chuẩn thức giả định là 'allocate' hoặc 'should allocate').",
            "examples_json": json.dumps([
                {"en": "The treaty stipulates that every signatory disclose annual methane emissions.", "vi": "Hiệp ước quy định mọi quốc gia ký kết phải công khai lượng phát thải khí mê-tan hằng năm."},
                {"en": "While automation may arguably displace clerical tasks, it appears to expand high-skill roles.", "vi": "Dù tự động hóa có thể thay thế việc văn phòng, nó dường như mở rộng nhóm việc làm kỹ năng cao."},
            ], ensure_ascii=False),
            "exercises_json": json.dumps([
                {"prompt": "The safety board recommended that the lab ____ ventilated continuously.", "options": ["be", "is", "was", "to be"], "answer_index": 0, "explanation_vi": "Thức giả định sau 'recommended that' dùng động từ nguyên mẫu 'be'."},
                {"prompt": "Contract law requires that the supplier ____ notice thirty days ahead.", "options": ["give", "gives", "gave", "giving"], "answer_index": 0, "explanation_vi": "Sau 'requires that', động từ giữ nguyên thể 'give'."},
            ], ensure_ascii=False),
        },
    ]


def _extra_75_exam_sets() -> list[dict[str, Any]]:
    """Adds 2 extra sets (35 IELTS Reading Qs + 40 TOEIC Part 5/6 Qs = 75 Qs) to guarantee >525 total."""
    passage_climate = (
        "Passage A — Permafrost Carbon Feedback: Beneath Arctic tundra lies roughly 1,500 billion metric tons of frozen organic carbon—nearly double the amount currently in Earth's atmosphere. As polar summers lengthen, thawing permafrost awakens dormant microbes that decompose ancient plant roots into carbon dioxide and methane, amplifying planetary warming in a self-reinforcing loop.\n\n"
        "Passage B — Cognitive Offloading & Memory: When university students know a digital archive stores every lecture slide, they remember fewer verbatim facts yet excel at recalling where to locate information—a division of labor psychologists term 'transactive memory'. Far from eroding intelligence, external tools free working memory for higher-order synthesis, provided learners resist constant notification fragmentation."
    )
    ielts_qs_35 = [
        _mcq("irx1", "1. Approximately how much carbon is locked in Arctic permafrost?", ["1,500 billion metric tons", "150 billion tons", "500 million tons", "3,000 trillion tons"], 0, "Văn bản: 'roughly 1,500 billion metric tons'.", "Reading Inference"),
        _mcq("irx2", "2. Permafrost carbon compares to atmospheric carbon by being:", ["Nearly double the atmospheric amount", "Half the atmospheric amount", "Identical", "Negligible"], 0, "'nearly double the amount currently in Earth's atmosphere'.", "Paraphrase"),
        _mcq("irx3", "3. What wakes up when Arctic permafrost thaws?", ["Dormant microbes", "Volcanic vents", "Coral reefs", "Deep-sea crabs"], 0, "'awakens dormant microbes'.", "Reading Inference"),
        _mcq("irx4", "4. Decomposing ancient roots release carbon dioxide and:", ["Methane", "Helium", "Ozone", "Nitrogen"], 0, "'into carbon dioxide and methane'.", "Reading Inference"),
        _mcq("irx5", "5. Why is the process called a 'self-reinforcing loop'?", ["Warming causes thaw, which releases gases that cause further warming", "Winter snow freezes oceans permanently", "Trees absorb all methane instantly", "Microbes cool the soil"], 0, "Cơ chế phản hồi dương khuếch đại nhiệt.", "Reading Inference"),
        _mcq("irx6", "6. 'Transactive memory' in Passage B refers to:", ["Remembering where to retrieve stored information rather than every fact", "Forgetting passwords daily", "Memorizing phonebooks", "Deleting lecture slides"], 0, "'recalling where to locate information'.", "Paraphrase"),
        _mcq("irx7", "7. According to Passage B, external digital tools help working memory by:", ["Freeing capacity for higher-order synthesis", "Eliminating the need to think", "Blocking all notifications automatically", "Doubling typing speed"], 0, "'free working memory for higher-order synthesis'.", "Reading Inference"),
        _mcq("irx8", "8. What caveat does Passage B add for learners using digital archives?", ["They must avoid constant notification interruptions", "They must print every slide", "They should abandon university", "They should never take notes"], 0, "'provided learners resist constant notification fragmentation'.", "Reading Inference"),
        _mcq("irx9", "9. TRUE / FALSE / NOT GIVEN: Dormant microbes break down ancient animal bones in Passage A.", ["TRUE", "FALSE", "NOT GIVEN"], 1, "Bài ghi 'ancient plant roots', không phải bones -> FALSE.", "T/F/NG Logic"),
        _mcq("irx10", "10. TRUE / FALSE / NOT GIVEN: External storage inevitably destroys human intelligence according to Passage B.", ["TRUE", "FALSE", "NOT GIVEN"], 1, "'Far from eroding intelligence...' -> FALSE.", "T/F/NG Logic"),
        _mcq("irx11", "11. TRUE / FALSE / NOT GIVEN: Passage A specifies the exact year permafrost will finish thawing.", ["TRUE", "FALSE", "NOT GIVEN"], 2, "Không hề nhắc năm cụ thể -> NOT GIVEN.", "T/F/NG Logic"),
        _mcq("irx12", "12. 'verbatim facts' in Passage B means:", ["Word-for-word exact details", "Mathematical formulas", "False rumors", "Spoken jokes"], 0, "verbatim = nguyên văn từng chữ.", "Paraphrase"),
        _mcq("irx13", "13. 'dormant' in Passage A is closest in meaning to:", ["Inactive / sleeping", "Explosive", "Artificial", "Toxic"], 0, "dormant = ngủ yên, tạm ngừng hoạt động.", "Paraphrase"),
        _mcq("irx14", "14. 'fragmentation' in Passage B refers to:", ["Broken focus from frequent interruptions", "Hard-drive disk formatting", "Glass shattering", "Team conflict"], 0, "notification fragmentation = sự phân mảnh chú ý.", "Paraphrase"),
        _mcq("irx15", "15. Which passage discusses planetary climate feedback?", ["Passage A", "Passage B", "Both equally"], 0, "Passage A nói về Permafrost Carbon Feedback.", "Reading Inference"),
    ]
    # Add 20 more Cambridge Academic Collocation & Summary questions tied to Passages A & B
    extra_20 = [
        ("16. Which gas mentioned in Passage A has potent short-term warming effects?", ["Methane", "Argon", "Neon", "Hydrogen"], 0, "Methane được nêu cùng CO2.", "Reading Inference"),
        ("17. Polar summers are described in Passage A as:", ["Lengthening", "Shortening", "Freezing", "Disappearing"], 0, "'As polar summers lengthen'.", "Reading Inference"),
        ("18. 'organic carbon' in tundra originates primarily from:", ["Ancient plant roots", "Plastic debris", "Ocean salt", "Meteor dust"], 0, "'ancient plant roots'.", "Reading Inference"),
        ("19. What triggers microbial decomposition in Arctic soil?", ["Thawing temperatures", "Solar eclipses", "Ocean tides", "Wind turbines"], 0, "'thawing permafrost awakens dormant microbes'.", "Reading Inference"),
        ("20. In Passage B, students with reliable digital slide archives excel at:", ["Locating where facts are stored", "Reciting every slide verbatim", "Ignoring exams", "Coding apps"], 0, "'recalling where to locate information'.", "Paraphrase"),
        ("21. Psychologists call shared memory between people and tools:", ["Transactive memory", "Photographic memory", "Muscle memory", "Short-term echo"], 0, "Thuật ngữ trong Passage B: transactive memory.", "Reading Inference"),
        ("22. 'amplifying' in Passage A could best be replaced by:", ["Intensifying", "Halving", "Concealing", "Postponing"], 0, "amplify = tăng cường/khuếch đại.", "Paraphrase"),
        ("23. 'eroding' in Passage B means:", ["Gradually wearing down / weakening", "Building up", "Measuring", "Celebrating"], 0, "erode = xói mòn/làm suy giảm.", "Paraphrase"),
        ("24. 'synthesis' in Passage B refers to:", ["Combining ideas into coherent understanding", "Chemical burning", "Audio recording", "File compression"], 0, "higher-order synthesis = tổng hợp tư duy bậc cao.", "Paraphrase"),
        ("25. TRUE / FALSE / NOT GIVEN: Permafrost holds less carbon than Earth's current atmosphere.", ["TRUE", "FALSE", "NOT GIVEN"], 1, "Bài nói gấp đôi ('nearly double') -> FALSE.", "T/F/NG Logic"),
        ("26. TRUE / FALSE / NOT GIVEN: Transactive memory also exists in couples who divide household knowledge.", ["TRUE", "FALSE", "NOT GIVEN"], 2, "Bài chỉ nói về sinh viên và kho lưu trữ số -> NOT GIVEN.", "T/F/NG Logic"),
        ("27. YES / NO / NOT GIVEN: The author of Passage B views digital note archives as inherently harmful.", ["YES", "NO", "NOT GIVEN"], 1, "Tác giả viết 'Far from eroding intelligence...' -> NO.", "T/F/NG Logic"),
        ("28. Best title for Passage A:", ["Arctic Thaw and Self-Reinforcing Carbon Emissions", "How Tundra Plants Evolved", "Deep Ocean Mining", "Solar Radiation on Equator"], 0, "Tóm lược đúng chủ đề vòng lặp carbon từ băng tan.", "Cohesion"),
        ("29. Best title for Passage B:", ["How External Archives Reshape Human Memory", "Why Students Skip Lectures", "Smartphone Battery Science", "Banning Laptops in Class"], 0, "Tóm lược đúng vai trò trí nhớ tương tác với công cụ số.", "Cohesion"),
        ("30. 'provided learners resist...' introduces a:", ["Condition", "Concession", "Time sequence", "Contrast"], 0, "'provided (that)' = với điều kiện là.", "Cohesion"),
        ("31. What does 'division of labor' mean in Passage B?", ["Sharing tasks between human memory and external tools", "Factory union strikes", "Hiring teaching assistants", "Splitting exam grades"], 0, "Phân công nhiệm vụ giữa não bộ và công cụ lưu trữ.", "Paraphrase"),
        ("32. In Passage A, 'beneath Arctic tundra' indicates:", ["Underground frozen layers", "High altitude clouds", "Tropical canopies", "Urban sewers"], 0, "beneath = bên dưới lớp đất lãnh nguyên.", "Prepositions"),
        ("33. Which word in Passage B means 'exact word-for-word'?", ["verbatim", "transactive", "external", "constant"], 0, "verbatim.", "Paraphrase"),
        ("34. Which word in Passage A means 'frozen permanently underground'?", ["permafrost", "tundra", "microbes", "roots"], 0, "permafrost = tầng đất đóng băng vĩnh cửu.", "Paraphrase"),
        ("35. Both passages illustrate that complex systems:", ["Depend on feedback loops or cognitive balance", "Are completely static", "Never change over time", "Require zero oversight"], 0, "Cả hai bài nhấn mạnh tính tương tác động trong hệ thống.", "Reading Inference"),
    ]
    for p, o, a, e, t in extra_20:
        ielts_qs_35.append(_mcq(f"irx{len(ielts_qs_35)+1}", p, o, a, e, t))

    toeic_40_items = [
        ("The logistics software flags shipping delays ____ they occur.", ["whenever", "despite", "during", "among"], 0, "'whenever' = bất cứ khi nào (+ S + V).", "Cohesion"),
        ("All laboratory instruments must be calibrated ____ to ISO-9001 guidelines.", ["according", "related", "dependent", "familiar"], 0, "'according to' = theo đúng hướng dẫn.", "Prepositions"),
        ("Ms. Patel's presentation was both concise and ____ persuasive.", ["remarkably", "remarkable", "remark", "remarks"], 0, "Trạng từ bổ nghĩa tính từ 'persuasive'.", "Business Vocab"),
        ("The downtown branch will remain open late ____ accommodate holiday shoppers.", ["to", "for", "so", "with"], 0, "'to + V' chỉ mục đích.", "Cohesion"),
        ("Because the supplier lowered raw steel prices, production costs fell ____.", ["correspondingly", "correspond", "correspondent", "correspondence"], 0, "Trạng từ 'correspondingly' (tương ứng).", "Business Vocab"),
        ("____ of the budget revisions were approved unanimously by the committee.", ["All", "Every", "Each", "Much"], 0, "'All of the revisions + were'.", "Tenses"),
        ("Passengers are advised to keep valuables in ____ carry-on luggage.", ["their", "theirs", "them", "they"], 0, "Tính từ sở hữu 'their'.", "Tenses"),
        ("The architect proposed a bold ____ to the cramped reception lobby.", ["redesign", "redesigning", "redesigned", "redesigns"], 0, "Sau 'a bold' cần danh từ 'redesign'.", "Business Vocab"),
        ("____ the initial software glitches, user adoption surpassed 80 percent.", ["Notwithstanding", "Although", "Because", "Unless"], 0, "'Notwithstanding + N' = mặc dù.", "Cohesion"),
        ("The interns completed the inventory count much faster than ____ expected.", ["anyone", "someone", "no one", "everyone"], 0, "Sau so sánh 'than' -> 'anyone expected'.", "Tenses"),
        ("A complimentary shuttle operates ____ the convention center and major hotels.", ["between", "among", "within", "along"], 0, "'between A and B'.", "Prepositions"),
        ("Please attach an updated résumé ____ submitting the online application.", ["when", "during", "until", "since"], 0, "'when + V-ing'.", "Cohesion"),
        ("The CFO declined to comment ____ the rumored acquisition.", ["on", "at", "for", "by"], 0, "'comment on' = bình luận về.", "Prepositions"),
        ("Our newest battery pack holds a charge ____ twice as long as earlier models.", ["nearly", "near", "nearness", "nearing"], 0, "'nearly twice as long'.", "Business Vocab"),
        ("Had the courier arrived ten minutes earlier, the director ____ the parcel personally.", ["would have signed", "signed", "will sign", "signs"], 0, "Điều kiện loại 3.", "Tenses"),
        ("Frequent software audits help protect client databases ____ unauthorized breaches.", ["against", "over", "into", "onto"], 0, "'protect X against Y'.", "Prepositions"),
        ("The museum gift shop offers a 15% discount to ____ holding an annual pass.", ["those", "that", "which", "whom"], 0, "'those holding...' = những người sở hữu thẻ.", "Cohesion"),
        ("To avoid late fees, utility bills should be settled ____ the fifteenth of each month.", ["by", "until", "during", "since"], 0, "'by + mốc thời hạn' = trước hoặc đúng ngày.", "Prepositions"),
        ("Mr. Watanabe has been ____ as lead negotiator for the Osaka contract.", ["designated", "designate", "designating", "designation"], 0, "Bị động 'has been designated' (được chỉ định).", "Business Vocab"),
        ("The conference rooms are equipped with ____ acoustic panels to block corridor noise.", ["sound-absorbing", "sound-absorbed", "absorbent-sound", "absorb-sound"], 0, "Tính từ ghép N-V-ing: 'sound-absorbing'.", "Participles"),
        ("____ you experience any billing discrepancy, please email our support desk.", ["Should", "Had", "Were", "Did"], 0, "Đảo ngữ điều kiện loại 1 'Should you experience...'.", "Tenses"),
        ("The marketing campaign was canceled due to ____ returns in test markets.", ["disappointing", "disappointed", "disappoint", "disappointment"], 0, "Tính từ V-ing mô tả bản chất kết quả gây thất vọng.", "Participles"),
        ("Each department head is responsible ____ submitting quarterly staffing forecasts.", ["for", "of", "to", "with"], 0, "'responsible for + V-ing'.", "Prepositions"),
        ("The newly paved cycling lane runs ____ the western bank of the canal.", ["along", "between", "within", "among"], 0, "'run along' = chạy dọc theo.", "Prepositions"),
        ("Orders placed after 4 p.m. will be processed on the ____ business day.", ["following", "followed", "follow", "follows"], 0, "'the following business day' = ngày làm việc kế tiếp.", "Business Vocab"),
        ("Only after the safety valve was replaced ____ operations safely.", ["could the plant resume", "the plant could resume", "resumed the plant", "did resume"], 0, "Đảo ngữ 'Only after... + could S + V'.", "Tenses"),
        ("The training manual provides clear, ____ instructions for calibrating sensors.", ["step-by-step", "step-to-step", "stepped", "stepping"], 0, "Cụm tính từ 'step-by-step'.", "Business Vocab"),
        ("Neither the printer ____ the scanner is connected to the guest Wi-Fi.", ["nor", "or", "and", "but"], 0, "Cặp liên từ 'Neither... nor'.", "Cohesion"),
        ("Sales representatives must log client feedback accurately ____ management can track trends.", ["so that", "in order to", "because of", "despite"], 0, "'so that + mệnh đề'.", "Cohesion"),
        ("The hotel's rooftop terrace offers ____ views of the illuminated skyline.", ["panoramic", "panorama", "panoramically", "panoramas"], 0, "Tính từ 'panoramic' đứng trước 'views'.", "Business Vocab"),
        ("Ms. Gomez has worked at Horizon Logistics ____ the company's founding in 2014.", ["since", "for", "from", "during"], 0, "'since + mốc thời gian quá khứ' đi với Hiện tại hoàn thành.", "Prepositions"),
        ("Once the revised blueprint ____ signed, construction crews may break ground.", ["is", "will be", "were", "being"], 0, "Mệnh đề 'Once' không dùng 'will'.", "Tenses"),
        ("We appreciate your ____ while we upgrade our payment portal this weekend.", ["patience", "patient", "patiently", "patiences"], 0, "Sau 'your' cần danh từ 'patience'.", "Business Vocab"),
        ("The auditorium seats up to 450 attendees, ____ it ideal for regional summits.", ["making", "made", "makes", "make"], 0, "Mệnh đề phân từ ', making it ideal...'.", "Participles"),
        ("Travelers must present valid photo identification ____ boarding the express ferry.", ["prior to", "instead", "except", "aside"], 0, "'prior to + V-ing' = trước khi.", "Prepositions"),
        ("Because of tighter customs checks, express parcels are taking ____ longer than usual.", ["slightly", "slight", "slightness", "slighted"], 0, "Trạng từ 'slightly' bổ nghĩa cho 'longer'.", "Business Vocab"),
        ("The sustainability award recognizes firms that ____ measurable energy reductions.", ["achieve", "achieving", "achievement", "achievable"], 0, "Động từ số nhiều sau 'that' thay cho 'firms'.", "Tenses"),
        ("Please double-check that all electrical appliances are unplugged ____ leaving.", ["before", "until", "since", "unless"], 0, "'before + V-ing'.", "Prepositions"),
        ("Our regional director speaks Mandarin ____ fluently as she speaks English.", ["as", "so", "more", "very"], 0, "So sánh bằng 'as fluently as'.", "Tenses"),
        ("The workshop handouts have been uploaded online to ____ paper waste.", ["minimize", "minimum", "minimal", "minimally"], 0, "Sau 'to' cần động từ nguyên mẫu 'minimize'.", "Business Vocab"),
    ]

    return [
        {
            "slug": "ielts-reading-pack-5-climate-cognition",
            "exam_type": "IELTS",
            "skill": "reading",
            "title": "IELTS Reading Pack 5: Băng Tan Bắc Cực & Trí Nhớ Số (35 Câu)",
            "subtitle_vi": "Luyện 35 câu đọc hiểu học thuật C1 về biến đổi khí hậu và tâm lý học nhận thức.",
            "duration_mins": 40,
            "difficulty_label": "Band 7.5–8.5",
            "content_json": json.dumps({"passage": passage_climate}, ensure_ascii=False),
            "questions_json": json.dumps(ielts_qs_35, ensure_ascii=False),
        },
        {
            "slug": "toeic-part5-corporate-sprint-40",
            "exam_type": "TOEIC",
            "skill": "reading",
            "title": "TOEIC Part 5 Corporate Sprint: 40 Câu Cận Đề Thật (650–950)",
            "subtitle_vi": "40 câu trắc nghiệm tốc độ cao về giới từ, đảo ngữ, phân từ và từ loại thương mại.",
            "duration_mins": 20,
            "difficulty_label": "TOEIC 750–950",
            "content_json": json.dumps({"instructions_vi": "Hoàn thành 40 câu TOEIC Part 5 trong 20 phút (30 giây/câu)."}, ensure_ascii=False),
            "questions_json": json.dumps([_mcq(f"tcs_{i+1}", f"{i+1}. {p}", o, a, e, t) for i, (p, o, a, e, t) in enumerate(toeic_40_items)], ensure_ascii=False),
        },
    ]


def collect_grammar_modules(legacy_db: Path) -> list[dict[str, Any]]:
    modules: list[dict[str, Any]] = []
    if legacy_db.exists():
        src = sqlite3.connect(str(legacy_db))
        src.row_factory = sqlite3.Row
        try:
            for r in src.execute("SELECT * FROM grammar_modules ORDER BY order_num ASC").fetchall():
                d = dict(r)
                d.pop("id", None)
                d["completed"] = 0
                d["best_score"] = 0
                modules.append(d)
        finally:
            src.close()

    existing_slugs = {m["slug"] for m in modules}
    for extra in _extra_6_grammar_modules():
        if extra["slug"] not in existing_slugs:
            modules.append({**extra, "completed": 0, "best_score": 0})
    return modules


def collect_exam_sets(legacy_db: Path) -> list[dict[str, Any]]:
    sets: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    if legacy_db.exists():
        src = sqlite3.connect(str(legacy_db))
        src.row_factory = sqlite3.Row
        try:
            for r in src.execute("SELECT * FROM exam_sets ORDER BY id ASC").fetchall():
                d = dict(r)
                d.pop("id", None)
                sets.append(d)
                seen_slugs.add(d["slug"])
        finally:
            src.close()

    for s in build_extra_exam_sets() + _extra_75_exam_sets():
        if s["slug"] not in seen_slugs:
            sets.append(s)
            seen_slugs.add(s["slug"])
    return sets
