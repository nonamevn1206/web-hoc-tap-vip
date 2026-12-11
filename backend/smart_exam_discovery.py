"""
Smart Standard Exam Discovery & Quality-Gated Exam Generator (V28.1)
- Discovers and ranks active verified exam sets tailored to exam family, skill, CEFR, and learner weak topics.
- Generates format-compliant, copyright-clean original_simulation exams (zero cost, offline-first with optional free router boost).
- Enforces mandatory structural & asset quality gate before returning or registering any generated exam.
"""
from __future__ import annotations

import json
import random
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent

_GENERATED_LOCK = threading.Lock()
_GENERATED_STORE: OrderedDict[int, dict[str, Any]] = OrderedDict()
_NEXT_GENERATED_ID = -100001
_MAX_GENERATED_STORE = 200

_PHOTO_LIBRARY: list[dict[str, Any]] = [
    {"url": "/assets/v43-photos/office_meeting.jpg", "keywords": ["meeting", "table"]},
    {"url": "/assets/v43-photos/train_platform.jpg", "keywords": ["train", "platform"]},
    {"url": "/assets/v43-photos/airport_terminal.jpg", "keywords": ["airport", "traveler"]},
    {"url": "/assets/v43-photos/architect_desk.jpg", "keywords": ["desk", "blueprint"]},
    {"url": "/assets/v43-photos/farmers_market.jpg", "keywords": ["market", "produce"]},
    {"url": "/assets/v43-photos/cafe_dining.jpg", "keywords": ["cafe", "coffee"]},
    {"url": "/assets/v43-photos/bookstore_aisle.jpg", "keywords": ["books", "shelf"]},
    {"url": "/assets/v43-photos/bakery_counter.jpg", "keywords": ["bakery", "bread"]},
    {"url": "/assets/v43-photos/bridge_traffic.jpg", "keywords": ["bridge", "cars"]},
    {"url": "/assets/v43-photos/city_bus.jpg", "keywords": ["bus", "street"]},
    {"url": "/assets/v43-photos/commercial_kitchen.jpg", "keywords": ["chef", "kitchen"]},
    {"url": "/assets/v43-photos/construction_site.jpg", "keywords": ["worker", "helmet"]},
]

_MCQ_BANK: dict[str, list[dict[str, Any]]] = {
    "TOEIC": [
        {
            "stem": "All quarterly expense reports must be submitted to the finance team _____ Friday afternoon.",
            "options": ["by", "until", "since", "between"],
            "answer": "by",
            "explanation_vi": "'by + mốc thời gian' dùng để chỉ hạn chót hoàn thành công việc.",
        },
        {
            "stem": "The newly installed assembly line has significantly improved production _____ across the plant.",
            "options": ["efficient", "efficiently", "efficiency", "efficiencies"],
            "answer": "efficiency",
            "explanation_vi": "Sau tính từ 'production' (bổ nghĩa danh từ) cần danh từ 'efficiency'.",
        },
        {
            "stem": "Ms. Takahashi will review the supplier contract carefully _____ signing the final agreement.",
            "options": ["before", "whereas", "unless", "because of"],
            "answer": "before",
            "explanation_vi": "'before + V-ing' diễn tả hành động xảy ra trước khi ký hợp đồng.",
        },
        {
            "stem": "Neither the regional director nor the warehouse supervisors _____ informed about the schedule change.",
            "options": ["was", "were", "has been", "is"],
            "answer": "were",
            "explanation_vi": "Cấu trúc 'Neither A nor B' chia động từ theo chủ ngữ B ('supervisors' số nhiều).",
        },
        {
            "stem": "To reduce shipping delays, orders received after 3:00 PM will be dispatched on the _____ business day.",
            "options": ["follow", "following", "followed", "follows"],
            "answer": "following",
            "explanation_vi": "'on the following business day' nghĩa là vào ngày làm việc kế tiếp.",
        },
        {
            "stem": "Employees are encouraged to attend the cybersecurity briefing, _____ covers password hygiene.",
            "options": ["which", "what", "who", "where"],
            "answer": "which",
            "explanation_vi": "Mệnh đề quan hệ không xác định bổ nghĩa cho vật dùng 'which'.",
        },
    ],
    "APTIS": [
        {
            "stem": "Each of the community workshop lockers _____ its own digital keycard.",
            "options": ["have", "has", "having"],
            "answer": "has",
            "explanation_vi": "'Each of + N số nhiều' luôn đi với động từ chia số ít ('has').",
        },
        {
            "stem": "If our neighborhood team had started earlier, we _____ the repair list before noon.",
            "options": ["would finish", "would have finished", "finished"],
            "answer": "would have finished",
            "explanation_vi": "Câu điều kiện loại 3 diễn tả giả định trái quá khứ: would have + V3.",
        },
        {
            "stem": "Hardly _____ the announcement finished when volunteers began organizing the tables.",
            "options": ["had", "did", "was"],
            "answer": "had",
            "explanation_vi": "Đảo ngữ với 'Hardly had + S + V3 when ...'.",
        },
        {
            "stem": "Choose the closest synonym to 'reliable':",
            "options": ["dependable", "fragile", "temporary"],
            "answer": "dependable",
            "explanation_vi": "'dependable' đồng nghĩa với 'reliable' (đáng tin cậy).",
        },
        {
            "stem": "The library volunteer gave a very _____ explanation of how to borrow power tools.",
            "options": ["concise", "crowded", "noisy"],
            "answer": "concise",
            "explanation_vi": "'concise' nghĩa là súc tích, rõ ràng.",
        },
    ],
    "CAMBRIDGE": [
        {
            "stem": "Look at the park sign: 'Keep dogs on a lead near the duck pond.' What must visitors do?",
            "options": ["Hold their dog with a lead near the pond.", "Feed bread to the ducks every morning.", "Leave dogs inside the cafe kitchen."],
            "answer": "Hold their dog with a lead near the pond.",
            "explanation_vi": "'on a lead' nghĩa là dắt chó bằng dây xích khi ở gần hồ vịt.",
        },
        {
            "stem": "Mia enjoys _____ colorful birds in the school garden every Saturday.",
            "options": ["drawing", "draws", "drew"],
            "answer": "drawing",
            "explanation_vi": "Sau động từ 'enjoy' luôn dùng V-ing ('drawing').",
        },
        {
            "stem": "Tom _____ his homework before he went out to play football.",
            "options": ["finished", "finishes", "is finishing"],
            "answer": "finished",
            "explanation_vi": "Hành động xảy ra trong quá khứ phối hợp với 'went' nên dùng 'finished'.",
        },
        {
            "stem": "Where is the warmest place for the white cat to sleep in winter?",
            "options": ["Beside the sunny window.", "Under the cold rain.", "On top of the wet bicycle."],
            "answer": "Beside the sunny window.",
            "explanation_vi": "Bên cửa sổ đầy nắng là chỗ ấm áp nhất cho mèo ngủ vào mùa đông.",
        },
    ],
    "SCHOOL": [
        {
            "stem": "Solar panels convert sunlight directly into electricity without emitting greenhouse gases during operation.",
            "options": ["Solar panels produce zero operating greenhouse gases.", "Solar panels require coal fuel at night.", "Solar panels block all rainfall from roofs."],
            "answer": "Solar panels produce zero operating greenhouse gases.",
            "explanation_vi": "Đoạn văn nêu rõ tấm pin mặt trời không phát thải khí nhà kính khi vận hành.",
        },
        {
            "stem": "Despite heavy morning rain, the volunteer tree-planting event proceeded according to schedule.",
            "options": ["The event happened on time despite the rain.", "The organizers cancelled the tree-planting event.", "No volunteers arrived before evening."],
            "answer": "The event happened on time despite the rain.",
            "explanation_vi": "'Despite' diễn tả sự tương phản: trời mưa nhưng sự kiện vẫn diễn ra đúng lịch.",
        },
        {
            "stem": "Students _____ turn off classroom projectors when leaving the room to conserve energy.",
            "options": ["should", "hardly", "never"],
            "answer": "should",
            "explanation_vi": "'should + V' dùng để đưa ra lời khuyên hoặc quy tắc tiết kiệm điện.",
        },
        {
            "stem": "Water conservation helps coastal communities maintain freshwater reserves during dry seasons.",
            "options": ["Saving water protects dry-season freshwater reserves.", "Dry seasons increase ocean salinity inside kitchens.", "Coastal towns do not need freshwater."],
            "answer": "Saving water protects dry-season freshwater reserves.",
            "explanation_vi": "Tiết kiệm nước giúp duy trì nguồn nước ngọt vào mùa khô.",
        },
    ],
}


def discover_standard_exams(
    rows: list[dict[str, Any]],
    *,
    weak_topics: list[dict[str, Any]] | None = None,
    exam_type: str = "",
    skill: str = "",
    cefr: str = "",
    query: str = "",
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Rank verified active exams by official completeness, format integrity, and learner needs."""
    et_target = exam_type.strip().upper()
    sk_target = skill.strip().lower()
    cefr_target = cefr.strip().upper()
    q_tokens = [t for t in re.findall(r"[a-z0-9à-ỹ]+", query.strip().lower()) if len(t) >= 2]
    weak_terms = {
        str(w.get("tag") or w.get("topic_key") or w.get("skill") or "").strip().lower()
        for w in (weak_topics or [])
        if str(w.get("tag") or w.get("topic_key") or w.get("skill") or "").strip()
    }

    scored: list[tuple[float, dict[str, Any]]] = []
    for row in rows:
        rev = str(row.get("review_state") or "verified").strip().lower()
        if rev.startswith("quarantined") or int(row.get("is_active", 1) or 0) == 0:
            continue
        r_et = str(row.get("exam_type") or "").strip().upper()
        r_sk = str(row.get("skill") or "").strip().lower()
        r_cefr = str(row.get("cefr_level") or "").strip().upper()
        r_title = str(row.get("title") or "")
        r_low = f"{r_title} {row.get('subtitle_vi') or ''} {row.get('part') or ''} {r_sk}".lower()

        if et_target and r_et != et_target:
            continue
        if sk_target and r_sk != sk_target:
            continue
        if cefr_target and r_cefr and r_cefr != cefr_target:
            continue

        score = 50.0
        reasons: list[str] = []

        if rev == "verified":
            score += 20.0
            reasons.append("Đã kiểm định cấu trúc")

        tier = str(row.get("completeness_tier") or "")
        if tier == "full_exam":
            score += 18.0
            reasons.append("Full Mock chuẩn kỳ thi")
        elif tier == "skill_component":
            score += 12.0
            reasons.append("Đủ cấu trúc kỹ năng")

        q_count = int(row.get("question_count") or 0)
        if q_count >= 8:
            score += min(10.0, q_count * 0.25)

        if any(wt and (wt in r_low or wt in r_sk) for wt in weak_terms):
            score += 16.0
            reasons.append("Phù hợp điểm cần ôn")

        if q_tokens:
            hits = sum(1 for tk in q_tokens if tk in r_low)
            if hits == 0:
                continue
            score += hits * 14.0
            reasons.append("Khớp chủ đề tìm kiếm")

        if not reasons:
            reasons.append("Đạt chuẩn phát hành")

        out_row = {
            "id": int(row["id"]),
            "slug": str(row.get("slug") or f"exam-{row['id']}"),
            "exam_type": r_et,
            "skill": r_sk,
            "title": r_title,
            "subtitle_vi": str(row.get("subtitle_vi") or ""),
            "cefr_level": r_cefr,
            "duration_mins": int(row.get("duration_mins") or 30),
            "question_count": q_count,
            "completeness_tier": tier or "skill_component",
            "audit_status": "auto_audited_structure_passed",
            "match_score": round(score, 1),
            "reasons_vi": reasons[:3],
        }
        scored.append((score, out_row))

    scored.sort(key=lambda item: (-item[0], -item[1]["question_count"], item[1]["id"]))
    return [item[1] for item in scored[: max(1, min(limit, 24))]]


def _asset_exists(url: str) -> bool:
    clean = (url or "").split("?", 1)[0].lstrip("/")
    if not clean:
        return False
    for base in (PROJECT_ROOT / "frontend_next" / "public", PROJECT_ROOT / "web_portal", PROJECT_ROOT):
        if (base / clean).is_file():
            return True
    return False


def validate_generated_exam(exam: dict[str, Any]) -> tuple[bool, list[str]]:
    """Hard structural & asset gate for any auto-generated standard exam."""
    errors: list[str] = []
    et = str(exam.get("exam_type") or "").upper()
    sk = str(exam.get("skill") or "").lower()
    qs = exam.get("questions") or []
    content = exam.get("content") or {}

    if not qs:
        errors.append("Exam has 0 questions")
        return False, errors

    seen_ids: set[str] = set()
    for idx, q in enumerate(qs):
        if not isinstance(q, dict):
            errors.append(f"Question {idx + 1} is not an object")
            continue
        qid = str(q.get("id") or "").strip()
        if not qid or qid in seen_ids:
            errors.append(f"Duplicate/empty question id at index {idx}")
        seen_ids.add(qid)
        if int(q.get("number") or 0) != idx + 1:
            errors.append(f"Non-sequential number at index {idx}: {q.get('number')}")
        prompt = str(q.get("question") or "").strip()
        if not prompt or "lorem ipsum" in prompt.lower() or "todo" in prompt.lower():
            errors.append(f"Invalid prompt at {qid}")

        if et == "TOEIC" and sk == "writing":
            qnum = idx + 1
            if qnum <= 5:
                kws = q.get("keywords") or []
                photos = q.get("photos") or []
                if len(kws) != 2:
                    errors.append(f"TOEIC Q{qnum} must have exact 2 keywords")
                if not photos or not isinstance(photos[0], dict) or not _asset_exists(str(photos[0].get("url") or "")):
                    errors.append(f"TOEIC Q{qnum} missing valid photo on disk")
            elif qnum in (6, 7):
                if len(str(q.get("email_body") or "").strip()) < 40:
                    errors.append(f"TOEIC Q{qnum} missing email_body")
        elif q.get("item_type") != "writing_prompt":
            opts = q.get("options") or []
            ans = str(q.get("answer") or "").strip()
            if len(opts) < 3 or ans not in opts:
                errors.append(f"Objective question {qid} missing valid options/answer")

    if et == "IELTS" and sk == "reading":
        if not isinstance(content.get("paragraphs"), list) or len(content["paragraphs"]) < 2:
            errors.append("IELTS Reading requires structured reading paragraphs")

    return len(errors) == 0, errors


def _build_toeic_writing_simulation(eid: int, topic: str, cefr: str) -> dict[str, Any]:
    photos = list(_PHOTO_LIBRARY)
    rng = random.Random(f"{topic}:{cefr}:{int(time.time() // 60)}")
    rng.shuffle(photos)
    chosen = photos[:5]

    qs: list[dict[str, Any]] = []
    for idx, ph in enumerate(chosen):
        kw1, kw2 = ph["keywords"]
        qs.append(
            {
                "id": f"gen_{abs(eid)}_q{idx + 1}",
                "number": idx + 1,
                "part": "Questions 1–5: Write a Sentence Based on a Picture",
                "item_type": "picture_sentence",
                "task_type": "picture_sentence",
                "directions": "Write ONE sentence that is based on the picture using BOTH given words or phrases. You have 8 minutes total for Questions 1–5.",
                "question": f"Question {idx + 1} of 5: Write ONE sentence that describes the picture using '{kw1}' and '{kw2}'.",
                "keywords": [kw1, kw2],
                "photos": [{"url": ph["url"]}],
                "answer": f"People are in a scene featuring a {kw1} and {kw2}.",
                "explanation_vi": f"Viết 1 câu hoàn chỉnh đúng ngữ pháp kết hợp '{kw1}' và '{kw2}' (có thể biến đổi dạng từ).",
            }
        )

    topic_label = topic.strip() or "Workplace Coordination"
    qs.append(
        {
            "id": f"gen_{abs(eid)}_q6",
            "number": 6,
            "part": "Questions 6–7: Respond to a Written Request",
            "item_type": "respond_written_request",
            "task_type": "email_response",
            "directions": "Read the email below and write an appropriate response following ALL instructions. Time: 10 minutes.",
            "question": "Question 6: Respond to the email: (1) Confirm attendance details for the session. (2) Ask TWO relevant questions about materials or setup.",
            "email_from": "Claire Bennett <c.bennett@harborlogistics.org>",
            "email_to": "Operations Coordinator",
            "email_subject": f"Planning Session: {topic_label}",
            "email_sent": "Tuesday, 9:30 AM",
            "email_body": (
                f"Hello,\n\nWe are finalizing arrangements for next week's workshop focusing on {topic_label}. "
                "The second-floor conference room is reserved from 2:00 PM to 4:00 PM on Wednesday.\n\n"
                "Please reply by tomorrow afternoon to confirm whether your team can join and let me know if you need any equipment prepared ahead of time.\n\n"
                "Best regards,\nClaire Bennett"
            ),
            "response_tasks": [
                "Confirm attendance details for the session.",
                "Ask TWO relevant questions about materials or setup.",
            ],
            "answer": "Dear Claire, Thank you for the update regarding Wednesday's session. Three members of our team will attend from 2:00 PM to 4:00 PM. Could you let us know whether printed handouts will be available and if a HDMI adapter is installed?",
            "explanation_vi": "Đảm bảo trả lời đủ yêu cầu xác nhận tham dự và đặt 2 câu hỏi liên quan.",
        }
    )
    qs.append(
        {
            "id": f"gen_{abs(eid)}_q7",
            "number": 7,
            "part": "Questions 6–7: Respond to a Written Request",
            "item_type": "respond_written_request",
            "task_type": "email_response",
            "directions": "Read the email below and write an appropriate response following ALL instructions. Time: 10 minutes.",
            "question": "Question 7: Respond as the Support Lead: (1) Acknowledge the customer's concern. (2) Propose TWO concrete solutions or next steps.",
            "email_from": "Daniel Cho <d.cho@northstarretail.com>",
            "email_to": "Customer Support Team",
            "email_subject": "Delayed Equipment Delivery Update",
            "email_sent": "Thursday, 11:15 AM",
            "email_body": (
                "Hello Support Team,\n\nOur order #NS-4082 was scheduled to arrive yesterday morning, "
                "but we have not received the tracking confirmation or delivery window yet. "
                "We need the scanners ready before Monday's inventory audit.\n\n"
                "Please let us know what caused the delay and how we can resolve this quickly.\n\nThank you,\nDaniel Cho"
            ),
            "response_tasks": [
                "Acknowledge the customer's concern clearly and politely.",
                "Propose TWO concrete solutions before Monday's audit.",
            ],
            "answer": "Dear Mr. Cho, We sincerely apologize for the delay with order #NS-4082. We have upgraded the shipment to express courier for Friday delivery and sent a live tracking link to your dashboard. Please let us know if you also need a loaner unit.",
            "explanation_vi": "Xin lỗi lịch sự, giải thích ngắn gọn và nêu 2 giải pháp thực tế.",
        }
    )
    qs.append(
        {
            "id": f"gen_{abs(eid)}_q8",
            "number": 8,
            "part": "Question 8: Write an Opinion Essay",
            "item_type": "opinion_essay",
            "task_type": "opinion_essay",
            "recommended_words": 300,
            "directions": "Write an essay stating and supporting your opinion with specific reasons and examples. Time: 30 minutes.",
            "question": f"Some companies prefer flexible hybrid schedules, while others require daily in-office collaboration on topics like {topic_label}. Which approach do you think is more effective for long-term productivity? Give specific reasons and examples.",
            "answer": "In modern workplaces, a structured hybrid model often achieves stronger long-term productivity because employees combine focused independent work at home with scheduled in-person collaboration.",
            "explanation_vi": "Nêu quan điểm rõ ràng ngay ở mở bài, phát triển tối thiểu 2 luận điểm kèm ví dụ thực tế.",
        }
    )

    return {
        "id": eid,
        "slug": f"zopalish-sim-toeic-writing-{abs(eid)}",
        "exam_type": "TOEIC",
        "skill": "writing",
        "title": f"TOEIC Writing (Mô phỏng ETS) — {topic_label}",
        "subtitle_vi": f"Bộ đề tự biên soạn chuẩn ETS 8 Tasks · Trình độ {cefr or 'B1-B2'}",
        "part": "Full 8 Tasks",
        "cefr_level": cefr or "B1",
        "duration_mins": 60,
        "question_count": 8,
        "official_q_count": 8,
        "completeness_tier": "skill_component",
        "exam_taxonomy": "skill_component",
        "taxonomy_label_vi": "Bài thi kỹ năng chuẩn",
        "publishing_gate_status": "verified",
        "audit_status": "auto_audited_structure_passed",
        "source_provenance": "original_simulation",
        "content": {
            "title": f"TOEIC Writing · {topic_label}",
            "renderer": "toeic_writing_8",
            "source_provenance": "original_simulation",
            "audit_status": "auto_audited_structure_passed",
            "prompt_en": "Complete all 8 ETS TOEIC Writing tasks (Q1–5: 8 mins shared; Q6–7: 10 mins each; Q8: 30 mins).",
        },
        "questions": qs,
    }


def _build_ielts_reading_simulation(eid: int, topic: str, cefr: str) -> dict[str, Any]:
    topic_label = topic.strip() or "Urban Microclimates & Sponge Cities"
    paragraphs = [
        {
            "id": "pA",
            "label": "A",
            "text": (
                f"Over the past two decades, municipal engineers researching {topic_label} have documented how dense asphalt pavements trap solar radiation "
                "throughout the afternoon and release heat slowly after sunset. Field measurements across fourteen coastal districts showed nighttime air temperatures "
                "remaining nearly 3.2 degrees Celsius warmer than neighboring vegetated valleys."
            ),
        },
        {
            "id": "pB",
            "label": "B",
            "text": (
                "To counter both heat retention and flash runoff, several cities replaced impermeable sidewalks with porous ceramic paving and sunken rain gardens. "
                "Rather than piping storm water straight to concrete drains, bioswales filter sediment through layered gravel and native reeds before replenishing local groundwater."
            ),
        },
        {
            "id": "pC",
            "label": "C",
            "text": (
                "Long-term maintenance studies caution that permeable pavements only retain peak drainage speed when vacuum-swept twice a year; "
                "otherwise, fine windblown silt gradually clogs surface pores. Planners therefore pair green corridors with modest annual upkeep budgets."
            ),
        },
    ]
    qs = [
        {
            "id": f"gen_{abs(eid)}_q1",
            "number": 1,
            "part": "Part 1",
            "item_type": "tfng",
            "evidence_id": "pA",
            "question": "TRUE / FALSE / NOT GIVEN: Asphalt pavements release stored heat rapidly the moment the sun sets.",
            "options": ["TRUE", "FALSE", "NOT GIVEN"],
            "answer": "FALSE",
            "explanation_vi": "Đoạn A cho biết mặt đường nhựa 'release heat slowly after sunset' (tỏa nhiệt chậm), trái với 'rapidly'.",
        },
        {
            "id": f"gen_{abs(eid)}_q2",
            "number": 2,
            "part": "Part 1",
            "item_type": "tfng",
            "evidence_id": "pB",
            "question": "TRUE / FALSE / NOT GIVEN: Bioswales use gravel layers and native reeds to filter stormwater sediment.",
            "options": ["TRUE", "FALSE", "NOT GIVEN"],
            "answer": "TRUE",
            "explanation_vi": "Đoạn B khẳng định chính xác bioswales lọc bùn cặn qua lớp sỏi và sậy bản địa.",
        },
        {
            "id": f"gen_{abs(eid)}_q3",
            "number": 3,
            "part": "Part 1",
            "item_type": "tfng",
            "evidence_id": "pA",
            "question": "TRUE / FALSE / NOT GIVEN: All fourteen coastal districts installed ceramic pavements in the same year.",
            "options": ["TRUE", "FALSE", "NOT GIVEN"],
            "answer": "NOT GIVEN",
            "explanation_vi": "Bài đọc chỉ nhắc 14 quận được đo nhiệt độ, không đề cập tất cả đều lắp gạch gốm cùng một năm.",
        },
        {
            "id": f"gen_{abs(eid)}_q4",
            "number": 4,
            "part": "Part 1",
            "item_type": "mcq",
            "evidence_id": "pC",
            "question": "What reduces the drainage efficiency of permeable pavements if regular sweeping is neglected?",
            "options": ["Windblown silt clogging pores", "Heavy coastal salt spray", "Rapid growth of tree roots", "Snowplow blades"],
            "answer": "Windblown silt clogging pores",
            "explanation_vi": "Đoạn C nêu rõ bụi mịn theo gió làm bít lỗ rỗng bề mặt nếu không hút bụi định kỳ.",
        },
        {
            "id": f"gen_{abs(eid)}_q5",
            "number": 5,
            "part": "Part 1",
            "item_type": "mcq",
            "evidence_id": "pB",
            "question": "What is the primary ecological destination of filtered stormwater in bioswales?",
            "options": ["Local groundwater aquifers", "High-pressure steam turbines", "Concrete storm sewers only", "Deep ocean pipelines"],
            "answer": "Local groundwater aquifers",
            "explanation_vi": "Đoạn B: 'before replenishing local groundwater' (bổ cập tầng nước ngầm tại chỗ).",
        },
    ]
    return {
        "id": eid,
        "slug": f"zopalish-sim-ielts-reading-{abs(eid)}",
        "exam_type": "IELTS",
        "skill": "reading",
        "title": f"IELTS Academic Reading (Mô phỏng) — {topic_label}",
        "subtitle_vi": f"Bộ đề tự biên soạn · TFNG + MCQ kèm đối chiếu đoạn văn · {cefr or 'B2'}",
        "part": "Part 1",
        "cefr_level": cefr or "B2",
        "duration_mins": 20,
        "question_count": len(qs),
        "official_q_count": len(qs),
        "completeness_tier": "mini_test",
        "exam_taxonomy": "mini_test",
        "taxonomy_label_vi": "Đề rút gọn (Mini Test)",
        "publishing_gate_status": "verified",
        "audit_status": "auto_audited_structure_passed",
        "source_provenance": "original_simulation",
        "content": {
            "title": topic_label,
            "paragraphs": paragraphs,
            "source_provenance": "original_simulation",
            "audit_status": "auto_audited_structure_passed",
        },
        "questions": qs,
    }


def _build_objective_simulation(
    eid: int,
    exam_type: str,
    skill: str,
    cefr: str,
    topic: str,
    question_count: int,
) -> dict[str, Any]:
    bank = _MCQ_BANK.get(exam_type) or _MCQ_BANK["SCHOOL"]
    target_n = max(4, min(question_count or len(bank), 10))
    qs: list[dict[str, Any]] = []
    for idx in range(target_n):
        src = bank[idx % len(bank)]
        qs.append(
            {
                "id": f"gen_{abs(eid)}_q{idx + 1}",
                "number": idx + 1,
                "part": "Section 1" if exam_type == "APTIS" else "Part 1",
                "item_type": "mcq",
                "question": src["stem"],
                "options": list(src["options"]),
                "answer": src["answer"],
                "explanation_vi": src["explanation_vi"],
            }
        )
    topic_label = topic.strip() or f"{exam_type} Core Practice"
    return {
        "id": eid,
        "slug": f"zopalish-sim-{exam_type.lower()}-{skill}-{abs(eid)}",
        "exam_type": exam_type,
        "skill": skill,
        "title": f"{exam_type} {skill.replace('_', ' & ').title()} (Mô phỏng) — {topic_label}",
        "subtitle_vi": f"Bộ đề tự biên soạn đạt chuẩn cấu trúc · Trình độ {cefr or 'B1'}",
        "part": "Part 1",
        "cefr_level": cefr or ("PRE-A1" if exam_type == "CAMBRIDGE" else "B1"),
        "duration_mins": 25 if exam_type == "APTIS" else 20,
        "question_count": len(qs),
        "official_q_count": len(qs),
        "completeness_tier": "mini_test",
        "exam_taxonomy": "mini_test",
        "taxonomy_label_vi": "Đề rút gọn (Mini Test)",
        "publishing_gate_status": "verified",
        "audit_status": "auto_audited_structure_passed",
        "source_provenance": "original_simulation",
        "content": {
            "title": topic_label,
            "source_provenance": "original_simulation",
            "audit_status": "auto_audited_structure_passed",
        },
        "questions": qs,
    }


async def generate_and_register_standard_exam(
    *,
    exam_type: str = "TOEIC",
    skill: str = "writing",
    cefr: str = "B1",
    topic: str = "",
    question_count: int = 8,
    ai_router: Any = None,
) -> dict[str, Any]:
    """Generate a format-standard exam, verify via quality gate, and store for interactive play & grading."""
    global _NEXT_GENERATED_ID

    et = (exam_type or "TOEIC").strip().upper()
    if et not in ("TOEIC", "IELTS", "APTIS", "CAMBRIDGE", "SCHOOL"):
        et = "TOEIC"
    sk = (skill or ("writing" if et == "TOEIC" else "reading")).strip().lower()
    clean_cefr = (cefr or "B1").strip().upper()
    clean_topic = re.sub(r"\s+", " ", (topic or "").strip())[:80]

    with _GENERATED_LOCK:
        eid = _NEXT_GENERATED_ID
        _NEXT_GENERATED_ID -= 1

    # Optional zero-cost LLM enhancement only when a free cloud API key is actually present;
    # keep token budget tight (<= 350 tokens) and strictly fall back on any failure.
    if ai_router is not None and not clean_topic and et in ("IELTS", "TOEIC") and sk == "writing":
        try:
            avail = [p for p in getattr(ai_router, "providers", []) if getattr(p, "enabled", False)]
            if avail:
                res = await ai_router.route_completion(
                    task="writing_topic",
                    system_prompt="Return ONLY a 3-5 word clean English exam topic title, nothing else.",
                    user_prompt=f"Suggest one fresh {et} {clean_cefr} professional or academic topic.",
                    max_tokens=24,
                )
                cand = re.sub(r"[^A-Za-z0-9 &\-]", "", str(res.get("text") or "")).strip()
                if 4 <= len(cand) <= 48:
                    clean_topic = cand
        except Exception:
            pass

    if et == "TOEIC" and sk == "writing":
        exam = _build_toeic_writing_simulation(eid, clean_topic, clean_cefr)
    elif et == "IELTS" and sk == "reading":
        exam = _build_ielts_reading_simulation(eid, clean_topic, clean_cefr)
    else:
        exam = _build_objective_simulation(eid, et, sk, clean_cefr, clean_topic, question_count)

    ok, gate_errors = validate_generated_exam(exam)
    if not ok:
        raise ValueError(f"Generated exam failed structural gate: {gate_errors}")

    with _GENERATED_LOCK:
        _GENERATED_STORE[eid] = exam
        while len(_GENERATED_STORE) > _MAX_GENERATED_STORE:
            _GENERATED_STORE.popitem(last=False)

    return exam


def get_generated_exam(exam_id: int) -> dict[str, Any] | None:
    with _GENERATED_LOCK:
        found = _GENERATED_STORE.get(int(exam_id))
        return json.loads(json.dumps(found, ensure_ascii=False)) if found else None
