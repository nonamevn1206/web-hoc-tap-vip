"""
Zopalish — Comprehensive 4-Skill Placement Test Engine (A1 -> C2, 40 Minutes).
Evaluates Listening (12Q), Reading (18Q), Writing (2 Tasks), and Speaking (3 Prompts).
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from backend import ai_engine


LISTENING_PARTS: list[dict[str, Any]] = [
    {
        "id": "lp1",
        "title": "Phần 1 (A1–A2): Đặt vé tàu tại nhà ga",
        "cefr": "A1-A2",
        "accent": "UK",
        "script": (
            "Good morning, welcome to Central Station. I would like a return ticket to Oxford, please. "
            "Certainly. When are you planning to come back? On Friday afternoon, around four thirty. "
            "No problem. That will be eighteen pounds fifty. The next fast train leaves at nine fifteen from platform four."
        ),
        "questions": [
            {
                "id": "pl_l1",
                "prompt": "Where does the passenger want to travel to?",
                "options": ["London", "Oxford", "Cambridge", "Manchester"],
                "answer_index": 1,
                "explanation_vi": "Khách nói: 'I would like a return ticket to Oxford, please.'",
            },
            {
                "id": "pl_l2",
                "prompt": "How much does the return ticket cost?",
                "options": ["£14.50", "£15.80", "£18.50", "£19.15"],
                "answer_index": 2,
                "explanation_vi": "Nhân viên báo giá: 'That will be eighteen pounds fifty.' (£18.50).",
            },
            {
                "id": "pl_l3",
                "prompt": "Which platform does the 9:15 fast train depart from?",
                "options": ["Platform 2", "Platform 3", "Platform 4", "Platform 5"],
                "answer_index": 2,
                "explanation_vi": "Thông tin cuối: 'leaves at nine fifteen from platform four.'",
            },
        ],
    },
    {
        "id": "lp2",
        "title": "Phần 2 (B1): Thông báo định hướng Thư viện Đại học",
        "cefr": "B1",
        "accent": "US",
        "script": (
            "Attention new students. Please note that the main library is extending its opening hours during midterm exams. "
            "Starting next Monday, the quiet study floor on level three will remain open until midnight instead of nine PM. "
            "Remember to scan your student ID card at the entrance, and please keep food and hot drinks outside the reading rooms. "
            "Group discussion pods can be reserved online up to forty-eight hours in advance."
        ),
        "questions": [
            {
                "id": "pl_l4",
                "prompt": "Until what time will level three stay open starting next Monday?",
                "options": ["9:00 PM", "10:30 PM", "12:00 midnight", "2:00 AM"],
                "answer_index": 2,
                "explanation_vi": "Đoạn nghe nêu rõ: 'will remain open until midnight instead of nine PM.'",
            },
            {
                "id": "pl_l5",
                "prompt": "What are students NOT allowed to bring inside reading rooms?",
                "options": ["Laptops", "Student ID cards", "Notebooks", "Food and hot drinks"],
                "answer_index": 3,
                "explanation_vi": "Nhắc nhở: 'keep food and hot drinks outside the reading rooms.'",
            },
            {
                "id": "pl_l6",
                "prompt": "How far in advance can students book group discussion pods?",
                "options": ["12 hours", "24 hours", "48 hours", "7 days"],
                "answer_index": 2,
                "explanation_vi": "Có thể đặt trước: 'up to forty-eight hours in advance.'",
            },
        ],
    },
    {
        "id": "lp3",
        "title": "Phần 3 (B2): Họp điều chỉnh tiến độ dự án doanh nghiệp",
        "cefr": "B2",
        "accent": "US",
        "script": (
            "Thanks for joining the quick sync, everyone. Originally we intended to launch the mobile payment update this Thursday. "
            "However, quality assurance flagged an unexpected timeout error on older Android phones yesterday evening. "
            "Rather than rushing an unstable patch, we have pushed the public release to next Tuesday. "
            "In the meantime, Elena will coordinate beta testing with fifty volunteer customers so we can verify the fix thoroughly."
        ),
        "questions": [
            {
                "id": "pl_l7",
                "prompt": "Why was the Thursday launch postponed?",
                "options": [
                    "The marketing team requested new banners",
                    "QA discovered a timeout bug on older Android devices",
                    "Volunteer customers refused to sign agreements",
                    "The payment provider raised transaction fees",
                ],
                "answer_index": 1,
                "explanation_vi": "QA phát hiện lỗi timeout trên máy Android đời cũ ('unexpected timeout error on older Android phones').",
            },
            {
                "id": "pl_l8",
                "prompt": "When is the revised public release scheduled?",
                "options": ["This Friday", "Next Monday", "Next Tuesday", "In two weeks"],
                "answer_index": 2,
                "explanation_vi": "Lịch mới: 'pushed the public release to next Tuesday.'",
            },
            {
                "id": "pl_l9",
                "prompt": "What is Elena's immediate responsibility?",
                "options": [
                    "Rewriting server billing code",
                    "Organizing beta tests with 50 volunteer users",
                    "Canceling the Android update permanently",
                    "Presenting quarterly revenue to investors",
                ],
                "answer_index": 1,
                "explanation_vi": "Elena sẽ phụ trách 'coordinate beta testing with fifty volunteer customers'.",
            },
        ],
    },
    {
        "id": "lp4",
        "title": "Phần 4 (C1–C2): Bài giảng học thuật về Vi khí hậu đô thị",
        "cefr": "C1-C2",
        "accent": "UK",
        "script": (
            "In today's urban ecology seminar, let us examine why planting isolated street trees rarely neutralizes the urban heat island effect on its own. "
            "Dark asphalt surfaces absorb shortwave solar radiation throughout the day and release stored thermal energy long after sunset. "
            "Consequently, effective cooling requires combining high-albedo reflective pavements with contiguous shaded canopy corridors that channel cool nocturnal breezes. "
            "When cities treat greenery as decorative afterthoughts rather than aerodynamic infrastructure, peak summer temperatures scarcely budge."
        ),
        "questions": [
            {
                "id": "pl_l10",
                "prompt": "According to the lecturer, why do isolated street trees fail to cool cities sufficiently?",
                "options": [
                    "Trees reflect too much sunlight onto glass buildings",
                    "Dark asphalt continues radiating stored heat long after dusk",
                    "City trees cannot survive without artificial irrigation systems",
                    "Nocturnal winds destroy urban foliage in summer",
                ],
                "answer_index": 1,
                "explanation_vi": "Nhựa đường tối màu hấp thụ bức xạ ban ngày và tỏa nhiệt kéo dài sau khi mặt trời lặn.",
            },
            {
                "id": "pl_l11",
                "prompt": "What combination does the lecturer advocate for effective urban cooling?",
                "options": [
                    "Underground tunnels and indoor air conditioning",
                    "Reflective high-albedo surfaces paired with connected tree corridors",
                    "Wider highways and darker stone sidewalks",
                    "Artificial rain towers in commercial districts",
                ],
                "answer_index": 1,
                "explanation_vi": "Giảng viên nhấn mạnh: 'high-albedo reflective pavements with contiguous shaded canopy corridors'.",
            },
            {
                "id": "pl_l12",
                "prompt": "What does the speaker criticize in the final sentence?",
                "options": [
                    "Treating urban greenery merely as decoration instead of wind-flow infrastructure",
                    "Spending municipal budgets on solar panels",
                    "Banning private vehicles from historic downtowns",
                    "Overestimating cooling costs in winter climates",
                ],
                "answer_index": 0,
                "explanation_vi": "Phê phán việc coi cây xanh như vật trang trí phụ ('decorative afterthoughts') thay vì hạ tầng khí động học.",
            },
        ],
    },
]


READING_PASSAGES: list[dict[str, Any]] = [
    {
        "id": "rp1",
        "title": "Đoạn 1 (A1–A2): Thói quen sống xanh mỗi ngày",
        "cefr": "A1-A2",
        "passage": (
            "Small daily habits can make a big difference for our planet. Every morning, Linh takes a reusable bottle to school "
            "instead of buying plastic water bottles. After classes, she usually rides her bicycle home with two classmates because "
            "the weather is pleasant and cycling keeps them healthy. At home, her family separates paper, glass, and food waste into "
            "three different bins. Whenever they leave a room, they turn off the lights to save electricity. Although these actions look simple, "
            "Linh believes that thousands of families doing them together can keep the neighborhood clean and green."
        ),
        "questions": [
            {
                "id": "pl_r1",
                "prompt": "What does Linh carry to school every morning?",
                "options": ["A glass jar", "A reusable bottle", "Three plastic bags", "A solar lamp"],
                "answer_index": 1,
                "explanation_vi": "Câu 2: 'Linh takes a reusable bottle to school instead of buying plastic water bottles.'",
            },
            {
                "id": "pl_r2",
                "prompt": "Why does Linh ride a bicycle after classes?",
                "options": [
                    "Her school forbids buses",
                    "She lives inside the school",
                    "It is healthy and the weather is nice",
                    "Her parents sell bicycles",
                ],
                "answer_index": 2,
                "explanation_vi": "'because the weather is pleasant and cycling keeps them healthy.'",
            },
            {
                "id": "pl_r3",
                "prompt": "How many bins does Linh's family use to sort waste?",
                "options": ["Two", "Three", "Four", "Five"],
                "answer_index": 1,
                "explanation_vi": "'separates paper, glass, and food waste into three different bins.'",
            },
            {
                "id": "pl_r4",
                "prompt": "Choose the grammatically correct sentence matching Linh's routine:",
                "options": [
                    "She always turn off the lights before sleep.",
                    "She usually rides her bicycle home after school.",
                    "She don't buy plastic water bottles.",
                    "She is cycling to home yesterday.",
                ],
                "answer_index": 1,
                "explanation_vi": "Thì hiện tại đơn với chủ ngữ số ít 'She' chia động từ thêm '-s' ('rides').",
            },
            {
                "id": "pl_r5",
                "prompt": "Which word in the passage is closest in meaning to 'nice'?",
                "options": ["Simple", "Clean", "Pleasant", "Different"],
                "answer_index": 2,
                "explanation_vi": "'pleasant' = dễ chịu, đẹp (thời tiết dễ chịu).",
            },
            {
                "id": "pl_r6",
                "prompt": "Complete: 'Although these actions look simple, ___ can keep the neighborhood clean.'",
                "options": [
                    "doing them together",
                    "did it alone",
                    "to doing together",
                    "done by nobody",
                ],
                "answer_index": 0,
                "explanation_vi": "Cụm danh động từ 'doing them together' làm chủ ngữ tự nhiên và chính xác.",
            },
        ],
    },
    {
        "id": "rp2",
        "title": "Đoạn 2 (B1–B2): Làn sóng làm việc từ xa & Đô thị sáng tạo",
        "cefr": "B1-B2",
        "passage": (
            "Over the past decade, reliable high-speed internet and cloud collaboration tools have enabled millions of knowledge workers "
            "to perform their duties far away from traditional corporate headquarters. Instead of enduring long daily commutes, many "
            "software engineers, designers, and writers now choose mid-sized coastal or mountain cities that offer lower living costs and "
            "slower lifestyles. Local economies often welcome these 'digital nomads' because they spend money at cafés, coworking spaces, "
            "and neighborhood markets. Yet rapid inflows of higher-earning newcomers can also drive up housing rents, prompting city councils "
            "to balance tourism-style remote work visas with affordable housing policies for long-term residents."
        ),
        "questions": [
            {
                "id": "pl_r7",
                "prompt": "What primarily enabled knowledge workers to leave corporate headquarters?",
                "options": [
                    "Free airline tickets for engineers",
                    "Fast internet and cloud collaboration tools",
                    "Strict bans on office buildings",
                    "Shorter university degree programs",
                ],
                "answer_index": 1,
                "explanation_vi": "Câu đầu nêu rõ: 'reliable high-speed internet and cloud collaboration tools'.",
            },
            {
                "id": "pl_r8",
                "prompt": "Why do mid-sized cities initially welcome digital nomads?",
                "options": [
                    "They reduce local café prices",
                    "They boost spending at local businesses and coworking spaces",
                    "They build affordable public apartments",
                    "They eliminate traffic congestion completely",
                ],
                "answer_index": 1,
                "explanation_vi": "Họ chi tiêu tại quán cà phê, không gian làm việc chung và chợ địa phương.",
            },
            {
                "id": "pl_r9",
                "prompt": "TRUE / FALSE / NOT GIVEN: 'Digital nomads always lower housing rents in mountain cities.'",
                "options": ["TRUE", "FALSE", "NOT GIVEN"],
                "answer_index": 1,
                "explanation_vi": "Bài đọc nói ngược lại: dòng người thu nhập cao đổ về có thể 'drive up housing rents' (đẩy giá thuê tăng).",
            },
            {
                "id": "pl_r10",
                "prompt": "In context, 'enduring' in 'enduring long daily commutes' means:",
                "options": ["Avoiding happily", "Putting up with / tolerating", "Celebrating publicly", "Replacing immediately"],
                "answer_index": 1,
                "explanation_vi": "'endure' = chịu đựng (việc đi làm xa mệt mỏi hằng ngày).",
            },
            {
                "id": "pl_r11",
                "prompt": "Which sentence uses inversion or participle structure accurately for B2 level?",
                "options": [
                    "Equipped with cloud tools, employees can collaborate seamlessly across time zones.",
                    "Equipping with cloud tools, employees are collaborate across time zones.",
                    "Having been equip with cloud tools, they working smoothly.",
                    "Not only employees work remotely but also saving commute time.",
                ],
                "answer_index": 0,
                "explanation_vi": "Mệnh đề phân từ quá khứ 'Equipped with...' rút gọn chuẩn xác cho chủ ngữ 'employees'.",
            },
            {
                "id": "pl_r12",
                "prompt": "What challenge must city councils manage as remote workers arrive?",
                "options": [
                    "Shutting down all coastal cafés",
                    "Protecting housing affordability for existing residents",
                    "Forcing local shops to close earlier",
                    "Removing internet fiber from coworking spaces",
                ],
                "answer_index": 1,
                "explanation_vi": "Hội đồng thành phố phải cân bằng giữa visa làm việc từ xa và chính sách nhà ở giá hợp lý cho cư dân bản địa.",
            },
        ],
    },
    {
        "id": "rp3",
        "title": "Đoạn 3 (C1–C2): Tải nhận thức & Suy giảm tập trung sâu",
        "cefr": "C1-C2",
        "passage": (
            "Contemporary cognitive science draws a sharp distinction between passive stimulus capture and sustained executive attention. "
            "Whereas algorithmic feeds engineer micro-bursts of novelty that exploit our evolutionary vigilance for abrupt change, deep analytical "
            "reasoning demands prolonged uninterrupted immersion in a single conceptual problem. Crucially, laboratory studies on 'attention residue' "
            "demonstrate that even a brief glance at an unrelated notification leaves a measurable cognitive lag lasting fifteen minutes or more after "
            "returning to the primary task. Consequently, what feels like seamless multitasking is neurologically closer to rapid, energy-draining "
            "context switching that erodes working memory capacity and blunts original synthesis."
        ),
        "questions": [
            {
                "id": "pl_r13",
                "prompt": "How do algorithmic feeds hijack human attention according to the passage?",
                "options": [
                    "By improving working memory retention over time",
                    "By triggering evolutionary alertness through rapid bursts of novelty",
                    "By lengthening uninterrupted immersion in single problems",
                    "By eliminating all evolutionary survival instincts",
                ],
                "answer_index": 1,
                "explanation_vi": "Thuật toán khai thác sự cảnh giác tiến hóa đối với thay đổi đột ngột bằng các kích thích mới mẻ ngắn.",
            },
            {
                "id": "pl_r14",
                "prompt": "What does research on 'attention residue' reveal?",
                "options": [
                    "Checking notifications briefly accelerates subsequent problem solving",
                    "A short distraction leaves cognitive interference lasting 15+ minutes",
                    "Multitasking expands long-term working memory capacity",
                    "Human brains process two unrelated text streams simultaneously without loss",
                ],
                "answer_index": 1,
                "explanation_vi": "Chỉ liếc thông báo ngắn cũng để lại 'cognitive lag lasting fifteen minutes or more'.",
            },
            {
                "id": "pl_r15",
                "prompt": "Which phrase best captures the author's view of 'multitasking'?",
                "options": [
                    "An efficient evolutionary breakthrough",
                    "Neurologically effortless parallel thinking",
                    "Exhausting task-switching that undermines deep synthesis",
                    "A harmless habit with zero impact on memory",
                ],
                "answer_index": 2,
                "explanation_vi": "Tác giả gọi đó là 'rapid, energy-draining context switching that erodes working memory...'.",
            },
            {
                "id": "pl_r16",
                "prompt": "The verb 'blunts' in 'blunts original synthesis' is closest in meaning to:",
                "options": ["Sharpens", "Dulls / weakens", "Accelerates", "Certifies"],
                "answer_index": 1,
                "explanation_vi": "'blunt' (v) = làm cùn, làm suy giảm sắc bén.",
            },
            {
                "id": "pl_r17",
                "prompt": "Select the C1–C2 sentence with flawless negative inversion:",
                "options": [
                    "Seldom do fragmented workdays yield truly groundbreaking intellectual synthesis.",
                    "Seldom fragmented workdays yield truly groundbreaking synthesis.",
                    "Rarely we have observed such prolonged cognitive immersion.",
                    "Not until distractions stop the mind begins to synthesize deeply.",
                ],
                "answer_index": 0,
                "explanation_vi": "Đảo ngữ chuẩn với trạng từ phủ định đầu câu: 'Seldom + trợ động từ (do) + S + V nguyên thể'.",
            },
            {
                "id": "pl_r18",
                "prompt": "What is the author's overall tone in the passage?",
                "options": [
                    "Nostalgic and overly emotional",
                    "Analytical and cautionary",
                    "Dismissive of laboratory psychology",
                    "Playfully sarcastic",
                ],
                "answer_index": 1,
                "explanation_vi": "Giọng văn phân tích khoa học và cảnh báo dựa trên chứng cứ nhận thức luận.",
            },
        ],
    },
]


WRITING_TASKS: list[dict[str, Any]] = [
    {
        "id": "pl_w1",
        "title": "Task 1 (Thực tế • Tối thiểu 60 từ)",
        "cefr": "A2-B1",
        "min_words": 60,
        "prompt": (
            "Write a short email (at least 60 words) to your school library or workplace manager suggesting ONE practical improvement "
            "(for example: quieter study zones, longer evening hours, or better Wi-Fi). Explain why it would help people."
        ),
        "tips_vi": "Gợi ý: Nêu lý do viết email -> Đề xuất cụ thể -> Giải thích lợi ích thiết thực -> Lời kết lịch sự.",
    },
    {
        "id": "pl_w2",
        "title": "Task 2 (Nghị luận học thuật • Tối thiểu 150 từ)",
        "cefr": "B2-C2",
        "min_words": 150,
        "prompt": (
            "Some people argue that AI translation apps make learning foreign languages unnecessary, while others believe real fluency "
            "still brings irreplaceable cognitive and career benefits. Discuss both views and give your own opinion (at least 150 words)."
        ),
        "tips_vi": "Gợi ý: Mở bài (Paraphrase + Thesis) -> Thân bài 1 (Lợi ích ứng dụng dịch AI) -> Thân bài 2 (Giá trị không thể thay thế của việc tự giỏi ngoại ngữ) -> Kết luận rõ quan điểm.",
    },
]


SPEAKING_PROMPTS: list[dict[str, Any]] = [
    {
        "id": "pl_s1",
        "title": "Speaking 1 (A1–A2 • Giao tiếp hàng ngày)",
        "cefr": "A1-A2",
        "prompt": "Introduce yourself briefly and describe what you usually do on a typical weekend morning.",
        "guide_vi": "Nói tự nhiên khoảng 30–45 giây (tên, công việc/học tập, thói quen sáng cuối tuần).",
    },
    {
        "id": "pl_s2",
        "title": "Speaking 2 (B1–B2 • Kể chuyện & Miêu tả)",
        "cefr": "B1-B2",
        "prompt": "Describe a useful skill you learned (such as cooking, coding, or speaking English). How did you practice it and how has it helped you?",
        "guide_vi": "Nói khoảng 45–60 giây: bối cảnh học kỹ năng, cách rèn luyện và kết quả đạt được.",
    },
    {
        "id": "pl_s3",
        "title": "Speaking 3 (C1–C2 • Thảo luận chuyên sâu)",
        "cefr": "C1-C2",
        "prompt": "To what extent is digital technology replacing traditional classrooms, and what human elements of teaching remain irreplaceable?",
        "guide_vi": "Trình bày quan điểm cân bằng, dùng liên từ học thuật (Nonetheless, Conversely, Arguably) và ví dụ cụ thể.",
    },
]


def get_public_placement_4skills() -> dict[str, Any]:
    """Return full 4-skill placement paper without answer keys."""
    safe_listening = []
    for part in LISTENING_PARTS:
        safe_listening.append(
            {
                "id": part["id"],
                "title": part["title"],
                "cefr": part["cefr"],
                "accent": part["accent"],
                "audio_url": f"/api/placement/listening-audio?item_id={part['id']}",
                "script": part["script"],  # Used solely to synthesize Neural Audio via /api/placement/listening-audio
                "questions": [{k: v for k, v in q.items() if k != "answer_index"} for q in part["questions"]],
            }
        )
    safe_reading = []
    for rp in READING_PASSAGES:
        safe_reading.append(
            {
                "id": rp["id"],
                "title": rp["title"],
                "cefr": rp["cefr"],
                "passage": rp["passage"],
                "questions": [{k: v for k, v in q.items() if k != "answer_index"} for q in rp["questions"]],
            }
        )
    return {
        "id": "placement-4skills-v1",
        "exam_type": "PLACEMENT",
        "skill": "placement_4skill",
        "title": "Bài Kiểm Tra Trình Độ Toàn Diện 4 Kỹ Năng (A1 → C2)",
        "subtitle_vi": "Đánh giá chuẩn xác Nghe (12 câu) • Đọc (18 câu) • Viết (2 bài) • Nói (3 phần) trong 40 phút liên tục.",
        "duration_mins": 40,
        "listening_parts": safe_listening,
        "reading_passages": safe_reading,
        "writing_tasks": WRITING_TASKS,
        "speaking_prompts": SPEAKING_PROMPTS,
        "total_objective_questions": sum(len(p["questions"]) for p in LISTENING_PARTS) + sum(len(r["questions"]) for r in READING_PASSAGES),
    }


def band_to_cefr(band: float) -> str:
    if band < 3.5:
        return "A1"
    if band < 4.5:
        return "A2"
    if band < 5.5:
        return "B1"
    if band < 6.8:
        return "B2"
    if band < 8.0:
        return "C1"
    return "C2"


def _heuristic_productive_band(text: str, min_words: int = 40) -> float:
    words = re.findall(r"[A-Za-z']+", text or "")
    wc = len(words)
    if wc < 5:
        return 2.0
    uniq = len({w.lower() for w in words})
    ttr = uniq / max(1, wc)
    avg_len = sum(len(w) for w in words) / max(1, wc)
    long_words = sum(1 for w in words if len(w) >= 7)
    connectors = len(
        re.findall(
            r"\b(however|therefore|moreover|furthermore|although|consequently|nevertheless|additionally|because|whereas|crucially)\b",
            (text or "").lower(),
        )
    )
    len_ratio = min(1.0, wc / max(1, min_words))
    raw = 2.5 + 2.8 * len_ratio + min(1.5, long_words / max(6, wc * 0.25)) + min(1.0, connectors * 0.35) + (0.6 if ttr > 0.52 and avg_len > 4.4 else 0.0)
    return round(max(2.0, min(8.5, raw * 2) / 2), 1)


async def grade_placement_4skills(
    *,
    listening_answers: dict[str, Any],
    reading_answers: dict[str, Any],
    writing_task1: str,
    writing_task2: str,
    speaking_responses: dict[str, str],
    elapsed_sec: int,
    db_path: Path,
    settings: dict[str, str] | None = None,
) -> dict[str, Any]:
    def _grade_mcq_group(groups: list[dict[str, Any]], ans_map: dict[str, Any]) -> tuple[int, int, list[dict[str, Any]]]:
        correct = 0
        total = 0
        details: list[dict[str, Any]] = []
        for g in groups:
            for q in g["questions"]:
                total += 1
                qid = q["id"]
                raw = ans_map.get(qid)
                is_ok = False
                if raw is not None and str(raw).strip() != "":
                    if str(raw).strip().isdigit():
                        is_ok = int(raw) == int(q["answer_index"])
                    else:
                        corr_opt = str(q["options"][int(q["answer_index"])]).strip().lower()
                        is_ok = str(raw).strip().lower() == corr_opt
                if is_ok:
                    correct += 1
                details.append(
                    {
                        "id": qid,
                        "is_correct": is_ok,
                        "correct_index": q["answer_index"],
                        "correct_answer": q["options"][int(q["answer_index"])],
                        "explanation_vi": q["explanation_vi"],
                    }
                )
        return correct, total, details

    l_ok, l_tot, l_details = _grade_mcq_group(LISTENING_PARTS, listening_answers or {})
    r_ok, r_tot, r_details = _grade_mcq_group(READING_PASSAGES, reading_answers or {})

    l_band = round(max(2.0, min(9.0, 2.0 + (l_ok / max(1, l_tot)) * 7.0)) * 2) / 2
    r_band = round(max(2.0, min(9.0, 2.0 + (r_ok / max(1, r_tot)) * 7.0)) * 2) / 2

    # Evaluate Writing (combine Task 1 & Task 2 cleanly with timeout guard)
    w_combined = "\n\n".join(x.strip() for x in (writing_task1 or "", writing_task2 or "") if x and x.strip())
    w_wc = len(re.findall(r"[A-Za-z']+", w_combined))
    w_feedback_vi = ""
    if w_wc < 10:
        w_band = 2.0 if w_wc == 0 else 2.5
        w_feedback_vi = "Bài viết chưa đủ dung lượng tối thiểu để chấm câu phức và lập luận học thuật."
    else:
        try:
            res_w = await asyncio.wait_for(
                ai_engine.evaluate_submission(
                    mode="writing",
                    prompt=WRITING_TASKS[1]["prompt"],
                    answer=w_combined,
                    context={"duration_sec": max(30, elapsed_sec)},
                    settings=settings or {},
                    db_path=db_path,
                ),
                timeout=7.5,
            )
            w_band = float(res_w.get("band_overall") or _heuristic_productive_band(w_combined, 140))
            w_feedback_vi = str(res_w.get("examiner_summary_vi") or "")
        except Exception:
            w_band = _heuristic_productive_band(w_combined, 140)
            w_feedback_vi = f"Đã chấm tự động theo vốn từ vựng ({w_wc} từ), liên từ và cấu trúc câu."

    # Evaluate Speaking
    spk_texts = [str((speaking_responses or {}).get(p["id"]) or "").strip() for p in SPEAKING_PROMPTS]
    spk_combined = " ".join(x for x in spk_texts if x)
    spk_wc = len(re.findall(r"[A-Za-z']+", spk_combined))
    s_feedback_vi = ""
    if spk_wc < 8:
        s_band = 2.0 if spk_wc == 0 else 2.5
        s_feedback_vi = "Chưa ghi nhận đủ lời nói cho 3 phần Speaking."
    else:
        try:
            res_s = await asyncio.wait_for(
                ai_engine.evaluate_submission(
                    mode="speaking",
                    prompt=SPEAKING_PROMPTS[1]["prompt"],
                    answer=spk_combined,
                    context={"duration_sec": max(25, elapsed_sec // 3)},
                    settings=settings or {},
                    db_path=db_path,
                ),
                timeout=7.5,
            )
            s_band = float(res_s.get("band_overall") or _heuristic_productive_band(spk_combined, 70))
            s_feedback_vi = str(res_s.get("examiner_summary_vi") or "")
        except Exception:
            s_band = _heuristic_productive_band(spk_combined, 70)
            s_feedback_vi = f"Đã phân tích độ trôi chảy & từ vựng ({spk_wc} từ nói)."

    overall_band = round(((l_band + r_band + w_band + s_band) / 4.0) * 2) / 2
    overall_cefr = band_to_cefr(overall_band)
    toeic_est = min(990, max(120, int(round((overall_band * 110.0) / 5.0) * 5)))

    skills = {
        "listening": {
            "score": l_ok,
            "total": l_tot,
            "band": l_band,
            "cefr": band_to_cefr(l_band),
            "details": l_details,
        },
        "reading": {
            "score": r_ok,
            "total": r_tot,
            "band": r_band,
            "cefr": band_to_cefr(r_band),
            "details": r_details,
        },
        "writing": {
            "word_count": w_wc,
            "band": round(w_band, 1),
            "cefr": band_to_cefr(w_band),
            "feedback_vi": w_feedback_vi,
        },
        "speaking": {
            "word_count": spk_wc,
            "band": round(s_band, 1),
            "cefr": band_to_cefr(s_band),
            "feedback_vi": s_feedback_vi,
        },
    }

    weakest = min(skills.items(), key=lambda kv: kv[1]["band"])[0]
    weak_vi_map = {
        "listening": "Nghe chép chính tả YouTube + Video tốc độ chuẩn ở mức " + overall_cefr,
        "reading": "Đọc truyện song ngữ + luyện T/F/NG và Paraphrase theo mức " + overall_cefr,
        "writing": "AI Sửa câu Red-Pen + 30 câu chuyên đề ngữ pháp mức " + overall_cefr,
        "speaking": "Shadowing cùng LUMIX Voice Mentor + Luyện 44 âm IPA",
    }

    return {
        "ok": True,
        "overall_band": overall_band,
        "overall_cefr": overall_cefr,
        "toeic_estimate": toeic_est,
        "elapsed_sec": elapsed_sec,
        "skills": skills,
        "weakest_skill": weakest,
        "recommendation_vi": (
            f"Trình độ tổng hợp hiện tại của bạn đạt {overall_cefr} (~IELTS {overall_band} / TOEIC ~{toeic_est}). "
            f"Điểm cần ưu tiên cải thiện nhất là {weakest.upper()}: hãy luyện {weak_vi_map[weakest]}."
        ),
    }
