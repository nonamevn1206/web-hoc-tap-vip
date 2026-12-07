"""
Zopalish — Transparent Rule-Based Adaptive CEFR Placement & Preschool Readiness Engine.

Completely independent from strict mock exam banks (`exam_sets` tables).
Provides:
  - Validated 42-item adaptive question bank across Pre-A1..C2 & 4 core skills
    (`vocabulary`, `grammar`, `reading`, `listening`) with goal/age tags.
  - Dedicated 6-item Preschool Readiness activity (`preschool_readiness`,
    `certified_cefr=False`, slow 0.65x TTS + emoji cues, zero CEFR labels).
  - Step-by-step adaptive session management (`start_adaptive_session`,
    `submit_adaptive_answer`, `finish_adaptive_session`) with zero answer
    spoilers prior to completion and honest B2 ceiling on short quizzes.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

CEFR_BANDS: tuple[str, ...] = ("Pre-A1", "A1", "A2", "B1", "B2", "C1", "C2")
ASSESSABLE_ADAPTIVE_SKILLS: tuple[str, ...] = ("vocabulary", "grammar", "reading", "listening")
ALL_SIX_SKILLS: tuple[str, ...] = ("vocabulary", "grammar", "reading", "listening", "writing", "speaking")
VALID_TAGS: tuple[str, ...] = ("general", "school", "ielts", "toeic", "aptis", "cambridge", "esp")

CEFR_TO_INDEX: dict[str, int] = {c.upper(): idx for idx, c in enumerate(CEFR_BANDS)}
CEFR_TO_BAND: dict[str, float] = {
    "Pre-A1": 2.0,
    "A1": 3.0,
    "A2": 4.0,
    "B1": 5.0,
    "B2": 6.0,
    "C1": 7.5,
    "C2": 8.5,
}

SKILL_LABELS_VI: dict[str, str] = {
    "vocabulary": "Từ vựng",
    "grammar": "Ngữ pháp",
    "reading": "Đọc hiểu",
    "listening": "Nghe hiểu",
    "writing": "Viết học thuật",
    "speaking": "Nói & Phát âm",
}

ERROR_TAG_LABELS_VI: dict[str, str] = {
    "basic_noun_recognition": "Nhận diện từ vựng cơ bản",
    "pronoun_be_agreement": "Chia động từ to-be theo đại từ",
    "present_simple_3rd": "Chia thì hiện tại đơn ngôi thứ 3 số ít",
    "basic_listening_keyword": "Nghe bắt từ khóa đơn giản",
    "everyday_collocation": "Cụm từ giao tiếp thông dụng",
    "preposition_time_place": "Giới từ chỉ thời gian & nơi chốn",
    "past_simple_irregular": "Động từ bất quy tắc quá khứ đơn",
    "present_perfect_since_for": "Phân biệt since/for trong Hiện tại hoàn thành",
    "listening_number_time": "Nghe số đếm, giá tiền và giờ giấc",
    "comparative_adjective": "Cấu trúc so sánh hơn / nhất",
    "conditional_mixed_type": "Câu điều kiện loại 2, 3 & hỗn hợp",
    "workplace_vocabulary": "Từ vựng công sở & TOEIC",
    "reading_detail_inference": "Đọc tìm ý chi tiết & suy luận ngắn",
    "listening_schedule_change": "Nghe thông báo thay đổi lịch trình",
    "modal_deduction_passive": "Động từ khuyết thiếu & Bị động",
    "academic_paraphrase": "Từ đồng nghĩa & Paraphrase học thuật",
    "contrast_connectors": "Liên từ tương phản (Despite / Although / Whereas)",
    "participle_clause": "Rút gọn mệnh đề phân từ (V-ing / V3)",
    "listening_cause_effect": "Nghe hiểu nguyên nhân – kết quả",
    "negative_inversion": "Đảo ngữ với trạng từ phủ định",
    "academic_register_precision": "Chọn từ đúng sắc thái học thuật C1–C2",
    "nuanced_inference": "Suy luận thái độ & hàm ý tác giả",
    "c2_idiomatic_collocation": "Cụm cố định & thành ngữ nâng cao",
    "listening_academic_lecture": "Nghe hiểu bài giảng học thuật",
    "esp_technical_usage": "Từ vựng tiếng Anh chuyên ngành",
}


def normalize_cefr_band(raw: str | None) -> str:
    val = (raw or "").strip().upper()
    if val in ("PRE-A1", "PRE_A1", "PREA1"):
        return "Pre-A1"
    for band in CEFR_BANDS:
        if val == band.upper():
            return band
    return "A2"


def cefr_for_user_profile(band: str) -> str:
    """Convert internal band label to `users.cefr_level` compatible token."""
    norm = normalize_cefr_band(band)
    return "PRE-A1" if norm == "Pre-A1" else norm


# ---------------------------------------------------------------------------
# Validated Adaptive Question Bank (42 unique items across Pre-A1..C2 & 4 skills)
# ---------------------------------------------------------------------------
ADAPTIVE_QUESTION_BANK: list[dict[str, Any]] = [
    # --- Pre-A1 (6 items) ---
    {
        "id": "adp_pre_v1",
        "cefr": "Pre-A1",
        "skill": "vocabulary",
        "tags": ["general", "school", "cambridge"],
        "prompt": "Choose the English word for the color of a ripe banana:",
        "options": ["Blue", "Yellow", "Black", "Purple"],
        "answer_index": 1,
        "explanation_vi": "'Yellow' nghĩa là màu vàng (như quả chuối chín).",
        "common_error_tag": "basic_noun_recognition",
    },
    {
        "id": "adp_pre_v2",
        "cefr": "Pre-A1",
        "skill": "vocabulary",
        "tags": ["general", "school", "cambridge"],
        "prompt": "Which item do you use to write on paper in class?",
        "options": ["Pillow", "Pencil", "Plate", "Shoes"],
        "answer_index": 1,
        "explanation_vi": "'Pencil' là cây bút chì dùng để viết.",
        "common_error_tag": "basic_noun_recognition",
    },
    {
        "id": "adp_pre_g1",
        "cefr": "Pre-A1",
        "skill": "grammar",
        "tags": ["general", "school", "cambridge"],
        "prompt": "Hello! My name ____ Lan.",
        "options": ["am", "are", "is", "be"],
        "answer_index": 2,
        "explanation_vi": "Chủ ngữ số ít 'My name' đi với động từ to-be 'is'.",
        "common_error_tag": "pronoun_be_agreement",
    },
    {
        "id": "adp_pre_g2",
        "cefr": "Pre-A1",
        "skill": "grammar",
        "tags": ["general", "school"],
        "prompt": "I have two ____ in my school bag.",
        "options": ["book", "books", "a book", "booking"],
        "answer_index": 1,
        "explanation_vi": "Sau số đếm 'two' (số nhiều), danh từ phải thêm '-s' -> 'books'.",
        "common_error_tag": "pronoun_be_agreement",
    },
    {
        "id": "adp_pre_r1",
        "cefr": "Pre-A1",
        "skill": "reading",
        "tags": ["general", "school", "cambridge"],
        "passage": "Tom has a small brown dog. Its name is Milo. Milo likes to run in the park.",
        "prompt": "What color is Tom's dog?",
        "options": ["White", "Brown", "Green", "Red"],
        "answer_index": 1,
        "explanation_vi": "Câu đầu cho biết: 'Tom has a small brown dog.' (màu nâu).",
        "common_error_tag": "reading_detail_inference",
    },
    {
        "id": "adp_pre_l1",
        "cefr": "Pre-A1",
        "skill": "listening",
        "tags": ["general", "school", "cambridge"],
        "accent": "UK",
        "script": "Good morning! Today is Monday. Please open your blue book to page five.",
        "prompt": "Listen to the teacher. Which page should students open?",
        "options": ["Page 2", "Page 4", "Page 5", "Page 9"],
        "answer_index": 2,
        "explanation_vi": "Giáo viên nói: 'Please open your blue book to page five.' (trang 5).",
        "common_error_tag": "basic_listening_keyword",
    },
    # --- A1 (6 items) ---
    {
        "id": "adp_a1_v1",
        "cefr": "A1",
        "skill": "vocabulary",
        "tags": ["general", "school", "cambridge"],
        "prompt": "Which place do people visit to borrow books quietly?",
        "options": ["Library", "Bakery", "Airport", "Hospital"],
        "answer_index": 0,
        "explanation_vi": "'Library' là thư viện — nơi mượn sách và đọc yên tĩnh.",
        "common_error_tag": "everyday_collocation",
    },
    {
        "id": "adp_a1_v2",
        "cefr": "A1",
        "skill": "vocabulary",
        "tags": ["general", "toeic", "aptis"],
        "prompt": "Choose the opposite of 'expensive':",
        "options": ["Heavy", "Cheap", "Noisy", "Early"],
        "answer_index": 1,
        "explanation_vi": "'Expensive' (đắt) trái nghĩa với 'cheap' (rẻ).",
        "common_error_tag": "everyday_collocation",
    },
    {
        "id": "adp_a1_g1",
        "cefr": "A1",
        "skill": "grammar",
        "tags": ["general", "school", "aptis", "cambridge"],
        "prompt": "My sister ____ to music every evening after dinner.",
        "options": ["listen", "listens", "listening", "is listen"],
        "answer_index": 1,
        "explanation_vi": "Thói quen lặp lại ('every evening') với chủ ngữ số ít 'My sister' -> 'listens'.",
        "common_error_tag": "present_simple_3rd",
    },
    {
        "id": "adp_a1_g2",
        "cefr": "A1",
        "skill": "grammar",
        "tags": ["general", "school", "toeic"],
        "prompt": "The English workshop starts ____ 9:00 a.m. on Saturday.",
        "options": ["in", "on", "at", "by"],
        "answer_index": 2,
        "explanation_vi": "Trước giờ cụ thể (9:00 a.m.) luôn dùng giới từ 'at'.",
        "common_error_tag": "preposition_time_place",
    },
    {
        "id": "adp_a1_r1",
        "cefr": "A1",
        "skill": "reading",
        "tags": ["general", "school", "cambridge"],
        "passage": (
            "Cafe Sunny opens from 7:00 a.m. to 6:00 p.m. every day except Sunday. "
            "Students get a 10% discount on tea and sandwiches on Fridays."
        ),
        "prompt": "When is Cafe Sunny closed?",
        "options": ["On Mondays", "On Fridays", "On Saturdays", "On Sundays"],
        "answer_index": 3,
        "explanation_vi": "Thông báo ghi 'every day except Sunday' (mở mỗi ngày trừ Chủ nhật).",
        "common_error_tag": "reading_detail_inference",
    },
    {
        "id": "adp_a1_l1",
        "cefr": "A1",
        "skill": "listening",
        "tags": ["general", "school", "toeic", "cambridge"],
        "accent": "US",
        "script": "Excuse me, how much is this green notebook? It is four dollars and fifty cents.",
        "prompt": "Listen to the shop conversation. How much is the green notebook?",
        "options": ["$3.50", "$4.15", "$4.50", "$5.40"],
        "answer_index": 2,
        "explanation_vi": "Nhân viên trả lời: 'four dollars and fifty cents' ($4.50).",
        "common_error_tag": "listening_number_time",
    },
    # --- A2 (6 items) ---
    {
        "id": "adp_a2_v1",
        "cefr": "A2",
        "skill": "vocabulary",
        "tags": ["general", "toeic", "aptis"],
        "prompt": "Before boarding an international flight, passengers must show their ____.",
        "options": ["passport", "receipt", "menu", "pillow"],
        "answer_index": 0,
        "explanation_vi": "'Passport' (hộ chiếu) là giấy tờ bắt buộc khi đi chuyến bay quốc tế.",
        "common_error_tag": "everyday_collocation",
    },
    {
        "id": "adp_a2_v2",
        "cefr": "A2",
        "skill": "vocabulary",
        "tags": ["general", "school", "cambridge"],
        "prompt": "Please ____ a message if nobody answers the phone.",
        "options": ["do", "leave", "make", "put"],
        "answer_index": 1,
        "explanation_vi": "Cụm từ chuẩn là 'leave a message' (để lại lời nhắn).",
        "common_error_tag": "everyday_collocation",
    },
    {
        "id": "adp_a2_g1",
        "cefr": "A2",
        "skill": "grammar",
        "tags": ["general", "school", "aptis", "cambridge"],
        "prompt": "We ____ our grandparents in Da Nang last summer.",
        "options": ["visit", "visited", "have visited", "visiting"],
        "answer_index": 1,
        "explanation_vi": "Có mốc thời gian quá khứ xác định 'last summer' -> dùng quá khứ đơn 'visited'.",
        "common_error_tag": "past_simple_irregular",
    },
    {
        "id": "adp_a2_g2",
        "cefr": "A2",
        "skill": "grammar",
        "tags": ["general", "school", "ielts", "toeic"],
        "prompt": "This train is much ____ than the bus we took yesterday.",
        "options": ["fast", "more fast", "faster", "fastest"],
        "answer_index": 2,
        "explanation_vi": "Tính từ ngắn 'fast' ở dạng so sánh hơn (+ 'than') là 'faster'.",
        "common_error_tag": "comparative_adjective",
    },
    {
        "id": "adp_a2_r1",
        "cefr": "A2",
        "skill": "reading",
        "tags": ["general", "toeic", "cambridge"],
        "passage": (
            "Notice to commuters: Due to road repairs on Oak Street, Bus Route 14 will stop at the Post Office "
            "instead of the City Museum until Friday afternoon."
        ),
        "prompt": "Why has Bus Route 14 changed its stop temporarily?",
        "options": [
            "The Post Office is closed",
            "Oak Street is under repair",
            "The City Museum moved",
            "Bus drivers are on holiday",
        ],
        "answer_index": 1,
        "explanation_vi": "Thông báo nêu lý do: 'Due to road repairs on Oak Street'.",
        "common_error_tag": "reading_detail_inference",
    },
    {
        "id": "adp_a2_l1",
        "cefr": "A2",
        "skill": "listening",
        "tags": ["general", "toeic", "aptis", "cambridge"],
        "accent": "UK",
        "script": (
            "Hi Sam, it's Maya. Our yoga class was moved from Room 2B to Room 3A because the air conditioner "
            "in 2B is broken. See you at six thirty!"
        ),
        "prompt": "Listen to Maya's voicemail. Where will the yoga class take place?",
        "options": ["Room 2A", "Room 2B", "Room 3A", "Room 6B"],
        "answer_index": 2,
        "explanation_vi": "Maya báo lớp đã chuyển sang 'Room 3A' do điều hòa ở 2B hỏng.",
        "common_error_tag": "listening_schedule_change",
    },
    # --- B1 (6 items) ---
    {
        "id": "adp_b1_v1",
        "cefr": "B1",
        "skill": "vocabulary",
        "tags": ["general", "toeic", "aptis", "esp"],
        "prompt": "To save electricity, the office automatically switches lights off when rooms are ____.",
        "options": ["crowded", "vacant", "urgent", "fragile"],
        "answer_index": 1,
        "explanation_vi": "'Vacant' nghĩa là trống, không có người dùng.",
        "common_error_tag": "workplace_vocabulary",
    },
    {
        "id": "adp_b1_v2",
        "cefr": "B1",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "aptis"],
        "prompt": "Regular exercise can significantly ____ stress levels before final exams.",
        "options": ["reduce", "produce", "increase", "insist"],
        "answer_index": 0,
        "explanation_vi": "'Reduce stress levels' = làm giảm mức độ căng thẳng.",
        "common_error_tag": "academic_paraphrase",
    },
    {
        "id": "adp_b1_g1",
        "cefr": "B1",
        "skill": "grammar",
        "tags": ["general", "school", "ielts", "aptis"],
        "prompt": "Minh has worked in this robotics lab ____ he finished university in 2021.",
        "options": ["for", "since", "during", "while"],
        "answer_index": 1,
        "explanation_vi": "'Since' đi với mốc thời gian hoặc mệnh đề quá khứ đơn trong thì Hiện tại hoàn thành.",
        "common_error_tag": "present_perfect_since_for",
    },
    {
        "id": "adp_b1_g2",
        "cefr": "B1",
        "skill": "grammar",
        "tags": ["general", "toeic", "ielts", "esp"],
        "prompt": "All safety helmets ____ inside the factory floor at all times.",
        "options": ["must wear", "must be worn", "have worn", "are wearing"],
        "answer_index": 1,
        "explanation_vi": "Chủ ngữ là vật ('safety helmets') nên phải dùng bị động với modal verb: 'must be worn'.",
        "common_error_tag": "modal_deduction_passive",
    },
    {
        "id": "adp_b1_r1",
        "cefr": "B1",
        "skill": "reading",
        "tags": ["general", "ielts", "toeic", "aptis"],
        "passage": (
            "A recent survey of 400 remote employees found that 68% feel more productive without daily commuting, "
            "yet nearly half miss informal conversations with teammates near the coffee machine."
        ),
        "prompt": "What drawback of remote work is highlighted by the survey?",
        "options": [
            "Employees spend too much money on commuting",
            "Many workers miss casual social interactions with colleagues",
            "Productivity drops by 68% when working from home",
            "Offices removed coffee machines completely",
        ],
        "answer_index": 1,
        "explanation_vi": "Gần một nửa ('nearly half') nhớ những cuộc trò chuyện thoải mái với đồng nghiệp.",
        "common_error_tag": "reading_detail_inference",
    },
    {
        "id": "adp_b1_l1",
        "cefr": "B1",
        "skill": "listening",
        "tags": ["general", "ielts", "toeic", "aptis"],
        "accent": "US",
        "script": (
            "Attention travelers on Flight 402 to Hanoi. Because of heavy fog at the destination airport, "
            "boarding has been delayed by forty-five minutes. Please keep your boarding pass ready at Gate 12."
        ),
        "prompt": "Listen to the airport announcement. Why is Flight 402 delayed?",
        "options": [
            "Gate 12 is still being cleaned",
            "There is thick fog at the destination airport",
            "Passengers lost their boarding passes",
            "The pilot requested a shorter route",
        ],
        "answer_index": 1,
        "explanation_vi": "Thông báo nêu rõ: 'Because of heavy fog at the destination airport'.",
        "common_error_tag": "listening_cause_effect",
    },
    # --- B2 (6 items) ---
    {
        "id": "adp_b2_v1",
        "cefr": "B2",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "esp", "aptis"],
        "prompt": "Without timely maintenance, minor software glitches can ____ into major service outages.",
        "options": ["escalate", "evaporate", "alleviate", "stabilize"],
        "answer_index": 0,
        "explanation_vi": "'Escalate into' = leo thang, phát triển nghiêm trọng hơn thành sự cố lớn.",
        "common_error_tag": "academic_paraphrase",
    },
    {
        "id": "adp_b2_v2",
        "cefr": "B2",
        "skill": "vocabulary",
        "tags": ["general", "toeic", "esp"],
        "prompt": "The supplier agreed to ____ our expenses after shipping the wrong components.",
        "options": ["reimburse", "hesitate", "postpone", "assemble"],
        "answer_index": 0,
        "explanation_vi": "'Reimburse expenses' = bồi hoàn / hoàn trả chi phí (từ vựng chuẩn TOEIC/Kinh doanh).",
        "common_error_tag": "workplace_vocabulary",
    },
    {
        "id": "adp_b2_g1",
        "cefr": "B2",
        "skill": "grammar",
        "tags": ["general", "ielts", "school", "aptis"],
        "prompt": "____ the strict budget limits, the design team delivered an intuitive prototype on time.",
        "options": ["Although", "Despite", "However", "Whereas"],
        "answer_index": 1,
        "explanation_vi": "Sau chỗ trống là cụm danh từ ('the strict budget limits'), nên phải dùng giới từ 'Despite'.",
        "common_error_tag": "contrast_connectors",
    },
    {
        "id": "adp_b2_g2",
        "cefr": "B2",
        "skill": "grammar",
        "tags": ["general", "ielts", "toeic", "esp"],
        "prompt": "____ with automated quality checks, engineers can detect defects before release.",
        "options": ["Equipping", "Equipped", "To equipping", "Having equip"],
        "answer_index": 1,
        "explanation_vi": "Mệnh đề phân từ quá khứ mang nghĩa bị động: '(Being) Equipped with...' cho chủ ngữ 'engineers'.",
        "common_error_tag": "participle_clause",
    },
    {
        "id": "adp_b2_r1",
        "cefr": "B2",
        "skill": "reading",
        "tags": ["general", "ielts", "esp", "toeic"],
        "passage": (
            "Urban planners increasingly favor 'sponge city' designs—combining permeable sidewalks with restored wetlands—"
            "so stormwater infiltrates the soil gradually rather than overwhelming concrete drainage pipes."
        ),
        "prompt": "What is the primary goal of a 'sponge city' design?",
        "options": [
            "Replacing all green parks with concrete drainage",
            "Allowing rainwater to soak into the ground naturally to prevent flooding",
            "Increasing sidewalk width for commercial cafés",
            "Blocking stormwater from reaching underground soil",
        ],
        "answer_index": 1,
        "explanation_vi": "Vỉa hè thấm nước và đất ngập nước giúp nước mưa ngấm dần thay vì làm quá tải cống bê tông.",
        "common_error_tag": "academic_paraphrase",
    },
    {
        "id": "adp_b2_l1",
        "cefr": "B2",
        "skill": "listening",
        "tags": ["general", "ielts", "toeic", "esp"],
        "accent": "UK",
        "script": (
            "While the marketing campaign generated a surge in trial sign-ups, our retention report shows that "
            "nearly forty percent of users abandoned onboarding at step three because the form asked for too many details."
        ),
        "prompt": "Listen to the product review. What caused users to drop out during onboarding?",
        "options": [
            "The marketing campaign reached the wrong country",
            "Step three required excessive form information",
            "The trial period lasted only one day",
            "The mobile app crashed during payment",
        ],
        "answer_index": 1,
        "explanation_vi": "Người nói giải thích: 'because the form asked for too many details' ở bước 3.",
        "common_error_tag": "listening_cause_effect",
    },
    # --- C1 (6 items) ---
    {
        "id": "adp_c1_v1",
        "cefr": "C1",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "esp"],
        "prompt": "Because the committee's wording was deliberately ____, two departments interpreted the policy differently.",
        "options": ["ambiguous", "unanimous", "coherent", "negligible"],
        "answer_index": 0,
        "explanation_vi": "'Ambiguous' = mơ hồ, có thể hiểu theo nhiều nghĩa.",
        "common_error_tag": "academic_register_precision",
    },
    {
        "id": "adp_c1_v2",
        "cefr": "C1",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "esp"],
        "prompt": "Peer review is meant to ____ methodological bias before findings reach the public.",
        "options": ["mitigate", "fabricate", "aggravate", "imitate"],
        "answer_index": 0,
        "explanation_vi": "'Mitigate' = làm giảm nhẹ, hạn chế tác động tiêu cực (thiên kiến phương pháp).",
        "common_error_tag": "academic_register_precision",
    },
    {
        "id": "adp_c1_g1",
        "cefr": "C1",
        "skill": "grammar",
        "tags": ["general", "ielts", "school"],
        "prompt": "Seldom ____ such compelling longitudinal data on bilingual memory retention.",
        "options": [
            "researchers have published",
            "have researchers published",
            "did researchers published",
            "researchers published",
        ],
        "answer_index": 1,
        "explanation_vi": "Trạng từ phủ định 'Seldom' đứng đầu câu đòi hỏi đảo trợ động từ 'have' lên trước chủ ngữ.",
        "common_error_tag": "negative_inversion",
    },
    {
        "id": "adp_c1_g2",
        "cefr": "C1",
        "skill": "grammar",
        "tags": ["general", "ielts", "esp"],
        "prompt": "Had the clinic standardized its triage protocol earlier, the backlog ____ considerably smaller.",
        "options": ["will be", "would have been", "had been", "is"],
        "answer_index": 1,
        "explanation_vi": "Đảo ngữ điều kiện loại 3 ('Had + S + V3') diễn tả kết quả giả định trong quá khứ: 'would have been'.",
        "common_error_tag": "conditional_mixed_type",
    },
    {
        "id": "adp_c1_r1",
        "cefr": "C1",
        "skill": "reading",
        "tags": ["general", "ielts", "esp"],
        "passage": (
            "Although rapid automation initially fuels fears of wholesale job elimination, historical labor transitions "
            "indicate that technologies more often unbundle tasks—displacing repetitive routines while elevating demand "
            "for judgment, empathy, and cross-disciplinary synthesis."
        ),
        "prompt": "What does the author imply about automation's impact on work?",
        "options": [
            "It eliminates every human profession within a single decade",
            "It tends to reshape task composition rather than erase all employment",
            "It reduces the value of human judgment and interdisciplinary thinking",
            "It has no historical precedent in industrial economies",
        ],
        "answer_index": 1,
        "explanation_vi": "Tác giả chỉ ra công nghệ thường 'unbundle tasks' (tái cấu trúc đầu việc) hơn là xóa sổ toàn bộ việc làm.",
        "common_error_tag": "nuanced_inference",
    },
    {
        "id": "adp_c1_l1",
        "cefr": "C1",
        "skill": "listening",
        "tags": ["general", "ielts", "esp"],
        "accent": "UK",
        "script": (
            "When evaluating renewable grids, capacity figures alone can be misleading. Without utility-scale battery storage "
            "or flexible interconnectors, midday solar surpluses are routinely curtailed before evening peak demand arrives."
        ),
        "prompt": "Listen to the energy lecture. Why can raw renewable capacity numbers be misleading?",
        "options": [
            "Solar panels produce peak electricity at midnight",
            "Surplus daytime power may go unused if grid storage is lacking",
            "Battery storage eliminates the need for transmission cables",
            "Evening electricity demand is lower than midday demand",
        ],
        "answer_index": 1,
        "explanation_vi": "Nếu thiếu pin lưu trữ quy mô lớn, điện mặt trời dư thừa buổi trưa sẽ bị cắt giảm ('curtailed').",
        "common_error_tag": "listening_academic_lecture",
    },
    # --- C2 (6 items) ---
    {
        "id": "adp_c2_v1",
        "cefr": "C2",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "esp"],
        "prompt": "Her rebuttal dismantled the opposing thesis with ____ clarity, leaving no premise unexamined.",
        "options": ["incisive", "superficial", "tentative", "derivative"],
        "answer_index": 0,
        "explanation_vi": "'Incisive' = sắc bén, đi thẳng vào cốt lõi vấn đề.",
        "common_error_tag": "c2_idiomatic_collocation",
    },
    {
        "id": "adp_c2_v2",
        "cefr": "C2",
        "skill": "vocabulary",
        "tags": ["general", "ielts", "esp"],
        "prompt": "Treating correlation as proof of causation remains a ____ fallacy in hasty policy briefings.",
        "options": ["pervasive", "benign", "ephemeral", "complacent"],
        "answer_index": 0,
        "explanation_vi": "'Pervasive fallacy' = ngụy biện phổ biến lan rộng.",
        "common_error_tag": "c2_idiomatic_collocation",
    },
    {
        "id": "adp_c2_g1",
        "cefr": "C2",
        "skill": "grammar",
        "tags": ["general", "ielts"],
        "prompt": "Not until the archival letters were cross-referenced ____ the true chronology of the treaty.",
        "options": [
            "did historians reconstruct",
            "historians reconstructed",
            "have historians reconstruct",
            "were historians reconstruct",
        ],
        "answer_index": 0,
        "explanation_vi": "Cấu trúc đảo ngữ 'Not until + mệnh đề thời gian + trợ động từ (did) + S + V nguyên thể'.",
        "common_error_tag": "negative_inversion",
    },
    {
        "id": "adp_c2_g2",
        "cefr": "C2",
        "skill": "grammar",
        "tags": ["general", "ielts", "esp"],
        "prompt": "So ____ was the acoustic damping in the chamber that even a whisper seemed to vanish instantly.",
        "options": ["thorough", "thoroughly", "thoroughness", "more thorough"],
        "answer_index": 0,
        "explanation_vi": "Đảo ngữ 'So + tính từ + be + S + that...': chủ ngữ 'the acoustic damping' đi với tính từ 'thorough'.",
        "common_error_tag": "negative_inversion",
    },
    {
        "id": "adp_c2_r1",
        "cefr": "C2",
        "skill": "reading",
        "tags": ["general", "ielts", "esp"],
        "passage": (
            "Paradoxically, metrics designed to audit institutional performance often cease to measure quality the moment "
            "practitioners optimize exclusively for the metric itself—a distortion Goodhart's Law captures succinctly."
        ),
        "prompt": "What phenomenon is described by the reference to Goodhart's Law?",
        "options": [
            "Performance audits always raise intrinsic service quality",
            "When an indicator becomes the sole target, it loses diagnostic reliability",
            "Institutions should abolish all quantitative measurements immediately",
            "Practitioners ignore external targets when budgets expand",
        ],
        "answer_index": 1,
        "explanation_vi": "Định luật Goodhart chỉ ra rằng khi chỉ số bị biến thành mục tiêu duy nhất, nó mất giá trị đo lường thực chất.",
        "common_error_tag": "nuanced_inference",
    },
    {
        "id": "adp_c2_l1",
        "cefr": "C2",
        "skill": "listening",
        "tags": ["general", "ielts", "esp"],
        "accent": "US",
        "script": (
            "While early neuroplasticity studies celebrated cortical rewiring as uniformly adaptive, contemporary clinicians "
            "caution that maladaptive reorganization can entrench chronic pain pathways unless rehabilitation is carefully paced."
        ),
        "prompt": "Listen to the neuroscience seminar. What nuance does contemporary research add?",
        "options": [
            "Adult brains are completely incapable of cortical rewiring",
            "Uncontrolled neural reorganization can reinforce chronic pain rather than heal it",
            "Rehabilitation speed has no influence on pain recovery",
            "Early studies exaggerated the speed of muscle recovery",
        ],
        "answer_index": 1,
        "explanation_vi": "Diễn giả lưu ý sự tái tổ chức thần kinh lệch hướng ('maladaptive reorganization') có thể củng cố cơn đau mạn tính.",
        "common_error_tag": "listening_academic_lecture",
    },
]


# ---------------------------------------------------------------------------
# Dedicated Preschool Readiness Items (6 visual + slow 0.65x audio cues)
# Explicitly certified_cefr=False, NEVER assigns formal CEFR labels.
# ---------------------------------------------------------------------------
PRESCHOOL_READINESS_ITEMS: list[dict[str, Any]] = [
    {
        "id": "pre_item_1",
        "emoji": "🍎",
        "spoken_text": "Red apple",
        "speech_rate": 0.65,
        "accent": "US",
        "skill": "vocabulary",
        "prompt": "Bé nghe âm thanh chậm và chạm vào thẻ Quả táo đỏ (Apple) nhé!",
        "options": ["🍎 Apple", "🍌 Banana", "🚗 Car"],
        "answer_index": 0,
        "encouragement_vi": "Tuyệt vời! Quả táo đỏ là Apple — Zopa vỗ vây khen bé!",
    },
    {
        "id": "pre_item_2",
        "emoji": "🐶",
        "spoken_text": "Happy dog",
        "speech_rate": 0.65,
        "accent": "UK",
        "skill": "listening",
        "prompt": "Nghe chú Cá heo Zopa đọc thật chậm và chọn bạn Cún con (Dog) nhé!",
        "options": ["🐱 Cat", "🐶 Dog", "🐟 Fish"],
        "answer_index": 1,
        "encouragement_vi": "Giỏi quá! Bạn cún vui vẻ là Happy Dog!",
    },
    {
        "id": "pre_item_3",
        "emoji": "🌞",
        "spoken_text": "Yellow sun",
        "speech_rate": 0.65,
        "accent": "US",
        "skill": "vocabulary",
        "prompt": "Ông Mặt trời tỏa nắng vàng ở đâu nhỉ? Bé chọn hình Sun nhé!",
        "options": ["🌙 Moon", "⭐ Star", "🌞 Sun"],
        "answer_index": 2,
        "encouragement_vi": "Xuất sắc! Ông Mặt trời tỏa nắng là Yellow Sun!",
    },
    {
        "id": "pre_item_4",
        "emoji": "🚗",
        "spoken_text": "Blue car",
        "speech_rate": 0.65,
        "accent": "UK",
        "skill": "listening",
        "prompt": "Bíp bíp! Nghe từ chậm và tìm chiếc Xe ô tô (Car) nào!",
        "options": ["🚗 Car", "🚲 Bike", "✈️ Plane"],
        "answer_index": 0,
        "encouragement_vi": "Hoan hô! Bé nhận ra chiếc Xe ô tô (Car) rất nhanh!",
    },
    {
        "id": "pre_item_5",
        "emoji": "📚",
        "spoken_text": "Open book",
        "speech_rate": 0.65,
        "accent": "US",
        "skill": "vocabulary",
        "prompt": "Chạm vào Quyển sách (Book) để mở trang truyện cùng Zopa nhé!",
        "options": ["✏️ Pencil", "📚 Book", "🎒 Bag"],
        "answer_index": 1,
        "encouragement_vi": "Đúng rồi! Quyển sách xinh là Book!",
    },
    {
        "id": "pre_item_6",
        "emoji": "🌈",
        "spoken_text": "Rainbow colors",
        "speech_rate": 0.65,
        "accent": "UK",
        "skill": "listening",
        "prompt": "Cuối cùng, bé tìm chiếc Cầu vồng rực rỡ (Rainbow) nhé!",
        "options": ["☁️ Cloud", "🌧️ Rain", "🌈 Rainbow"],
        "answer_index": 2,
        "encouragement_vi": "Chúc mừng bé hoàn thành chuyến phiêu lưu Cầu vồng!",
    },
]


def validate_question_bank() -> dict[str, Any]:
    """Verify integrity of adaptive & preschool question banks (zero duplicates, valid metadata)."""
    if len(ADAPTIVE_QUESTION_BANK) < 36:
        raise ValueError(f"Adaptive bank requires >=36 items, found {len(ADAPTIVE_QUESTION_BANK)}")

    seen_ids: set[str] = set()
    seen_prompts: set[str] = set()
    cefr_counts: dict[str, int] = {b: 0 for b in CEFR_BANDS}
    skill_counts: dict[str, int] = {s: 0 for s in ASSESSABLE_ADAPTIVE_SKILLS}

    for item in ADAPTIVE_QUESTION_BANK:
        qid = str(item.get("id") or "").strip()
        if not qid or qid in seen_ids:
            raise ValueError(f"Duplicate or empty adaptive question id: {qid!r}")
        seen_ids.add(qid)

        prompt = str(item.get("prompt") or "").strip()
        if not prompt or prompt.lower() in seen_prompts:
            raise ValueError(f"Duplicate or empty adaptive prompt for {qid}: {prompt!r}")
        seen_prompts.add(prompt.lower())

        cefr = str(item.get("cefr") or "")
        if cefr not in CEFR_BANDS:
            raise ValueError(f"Invalid CEFR {cefr!r} in {qid}")
        cefr_counts[cefr] += 1

        skill = str(item.get("skill") or "")
        if skill not in ASSESSABLE_ADAPTIVE_SKILLS:
            raise ValueError(f"Invalid skill {skill!r} in {qid}")
        skill_counts[skill] += 1

        opts = item.get("options") or []
        if not isinstance(opts, list) or len(opts) < 3 or any(not str(o).strip() for o in opts):
            raise ValueError(f"Invalid options in {qid}")
        if len({str(o).strip().lower() for o in opts}) != len(opts):
            raise ValueError(f"Duplicate options in {qid}")

        ans_idx = item.get("answer_index")
        if not isinstance(ans_idx, int) or ans_idx < 0 or ans_idx >= len(opts):
            raise ValueError(f"Invalid answer_index {ans_idx!r} in {qid}")

        if not str(item.get("explanation_vi") or "").strip():
            raise ValueError(f"Missing explanation_vi in {qid}")
        if not str(item.get("common_error_tag") or "").strip():
            raise ValueError(f"Missing common_error_tag in {qid}")

        tags = item.get("tags") or []
        if not tags or any(t not in VALID_TAGS for t in tags):
            raise ValueError(f"Invalid tags {tags!r} in {qid}")

        if skill == "listening":
            if not str(item.get("script") or "").strip():
                raise ValueError(f"Listening item {qid} missing script")
            if str(item.get("accent") or "") not in ("UK", "US", "AU"):
                raise ValueError(f"Listening item {qid} invalid accent")

    if len(PRESCHOOL_READINESS_ITEMS) != 6:
        raise ValueError(f"Preschool readiness requires 6 items, found {len(PRESCHOOL_READINESS_ITEMS)}")
    pre_ids: set[str] = set()
    for pitem in PRESCHOOL_READINESS_ITEMS:
        pid = str(pitem.get("id") or "").strip()
        if not pid or pid in pre_ids:
            raise ValueError(f"Duplicate or empty preschool id: {pid!r}")
        pre_ids.add(pid)
        if not str(pitem.get("emoji") or "").strip():
            raise ValueError(f"Preschool item {pid} missing emoji")
        if not str(pitem.get("spoken_text") or "").strip():
            raise ValueError(f"Preschool item {pid} missing spoken_text")
        if float(pitem.get("speech_rate") or 0) != 0.65:
            raise ValueError(f"Preschool item {pid} must use 0.65 speech_rate")
        popts = pitem.get("options") or []
        pans = pitem.get("answer_index")
        if not isinstance(pans, int) or pans < 0 or pans >= len(popts):
            raise ValueError(f"Preschool item {pid} invalid answer_index")

    return {
        "ok": True,
        "adaptive_total": len(ADAPTIVE_QUESTION_BANK),
        "preschool_total": len(PRESCHOOL_READINESS_ITEMS),
        "cefr_counts": cefr_counts,
        "skill_counts": skill_counts,
    }


# Validate at import time so malformed bank edits fail loudly and early.
validate_question_bank()

_BY_ID: dict[str, dict[str, Any]] = {q["id"]: q for q in ADAPTIVE_QUESTION_BANK}
_PRESCHOOL_BY_ID: dict[str, dict[str, Any]] = {p["id"]: p for p in PRESCHOOL_READINESS_ITEMS}
_SESSION_CACHE: dict[str, dict[str, Any]] = {}


def _normalize_profile_tags(pathway: str, age_group: str, goal: str, target_exam: str) -> tuple[str, str, str]:
    p_raw = (pathway or "adaptive_quick").strip().lower()
    a_raw = (age_group or "adult").strip().lower()
    g_raw = (goal or target_exam or "general").strip().lower()

    if any(k in x for x in (p_raw, a_raw, g_raw) for k in ("preschool", "mam_non", "mầm non", "kindergarten")):
        return "preschool_readiness", "preschool", "general"

    if any(k in a_raw for k in ("tiểu học", "primary", "thcs", "thpt", "secondary", "k12", "school")):
        norm_age = "primary" if ("tiểu" in a_raw or "primary" in a_raw) else "secondary"
    elif any(k in a_raw for k in ("đại học", "university", "college")):
        norm_age = "university"
    else:
        norm_age = "adult"

    if "ielts" in g_raw:
        norm_goal = "ielts"
    elif "toeic" in g_raw:
        norm_goal = "toeic"
    elif "aptis" in g_raw:
        norm_goal = "aptis"
    elif "cam" in g_raw or "ket" in g_raw or "pet" in g_raw:
        norm_goal = "cambridge"
    elif any(k in g_raw for k in ("chuyên ngành", "esp", "business", "tech", "medical")):
        norm_goal = "esp"
    elif any(k in g_raw for k in ("thpt", "school", "k12", "tiểu học", "thcs")):
        norm_goal = "school"
    else:
        norm_goal = "general"

    norm_pathway = "personalized_adaptive" if "person" in p_raw else "adaptive_quick"
    return norm_pathway, norm_age, norm_goal


def _starting_cefr_index(age_group: str, goal: str) -> int:
    # Pre-A1=0, A1=1, A2=2, B1=3
    if age_group in ("primary", "secondary") or goal in ("school", "cambridge"):
        return 1  # A1
    if goal in ("ielts", "esp") or age_group == "university":
        return 3  # B1
    return 2  # A2 for general / TOEIC / Aptis


def _to_public_question(q: dict[str, Any], index_1based: int, total: int) -> dict[str, Any]:
    pub: dict[str, Any] = {
        "id": q["id"],
        "index": index_1based,
        "total": total,
        "cefr": q["cefr"],
        "skill": q["skill"],
        "skill_vi": SKILL_LABELS_VI.get(q["skill"], q["skill"]),
        "prompt": q["prompt"],
        "options": list(q["options"]),
    }
    if q.get("passage"):
        pub["passage"] = q["passage"]
    if q.get("script"):
        pub["script"] = q["script"]
        pub["accent"] = q.get("accent", "US")
        pub["audio_url"] = f"/api/placement/listening-audio?item_id={q['id']}"
    return pub


def _to_public_preschool_item(p: dict[str, Any], index_1based: int, total: int) -> dict[str, Any]:
    return {
        "id": p["id"],
        "index": index_1based,
        "total": total,
        "emoji": p["emoji"],
        "spoken_text": p["spoken_text"],
        "speech_rate": p["speech_rate"],
        "accent": p.get("accent", "US"),
        "skill": p["skill"],
        "prompt": p["prompt"],
        "options": list(p["options"]),
    }


def _select_next_question(session: dict[str, Any]) -> dict[str, Any] | None:
    asked_ids: set[str] = set(session.get("asked_ids") or [])
    candidates = [q for q in ADAPTIVE_QUESTION_BANK if q["id"] not in asked_ids]
    if not candidates:
        return None

    goal = str(session.get("goal") or "general")
    target_idx = int(session.get("target_band_idx", 2))
    skill_stats: dict[str, dict[str, int]] = session.get("skill_stats") or {}

    # Probe weakest/least-probed skills so all 4 core skills get meaningful signal
    def _skill_priority(skill: str) -> tuple[int, float, int]:
        st = skill_stats.get(skill, {"asked": 0, "correct": 0})
        asked_n = int(st.get("asked", 0))
        acc = (int(st.get("correct", 0)) / asked_n) if asked_n > 0 else 0.5
        # Unprobed skills first (asked == 0), then lowest count + lowest accuracy
        return (0 if asked_n == 0 else 1, asked_n + acc * 0.5, ASSESSABLE_ADAPTIVE_SKILLS.index(skill))

    ordered_skills = sorted(ASSESSABLE_ADAPTIVE_SKILLS, key=_skill_priority)
    preferred_skill = ordered_skills[0]

    def _score_candidate(q: dict[str, Any]) -> tuple[int, int, int, int]:
        q_idx = CEFR_TO_INDEX[q["cefr"].upper()]
        skill_miss = 0 if q["skill"] == preferred_skill else 1
        band_dist = abs(q_idx - target_idx)
        tag_miss = 0 if goal in (q.get("tags") or ()) else 1
        return (skill_miss, band_dist, tag_miss, q_idx)

    candidates.sort(key=_score_candidate)
    return candidates[0]


async def _persist_session(cloud_db: Any, uid: str, session: dict[str, Any]) -> None:
    sid = str(session["session_id"])
    _SESSION_CACHE[f"{uid}::{sid}"] = session
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.ensure_user(uid)
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'placement_adaptive_session', ?, ?, 0, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = excluded.completed,
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, sid, 1 if session.get("finished") else 0, json.dumps(session, ensure_ascii=False), now_s),
    )


async def _load_session(cloud_db: Any, uid: str, session_id: str) -> dict[str, Any] | None:
    sid = (session_id or "").strip()
    if not sid:
        return None
    cached = _SESSION_CACHE.get(f"{uid}::{sid}")
    if cached and cached.get("user_id") == uid:
        return cached
    row = await cloud_db.query_one(
        "SELECT meta_json FROM user_progress WHERE user_id = ? AND kind = 'placement_adaptive_session' AND item_key = ?",
        (uid, sid),
    )
    if not row:
        return None
    try:
        parsed = json.loads(row.get("meta_json") or "{}")
        if isinstance(parsed, dict) and parsed.get("user_id") == uid:
            _SESSION_CACHE[f"{uid}::{sid}"] = parsed
            return parsed
    except Exception:
        return None
    return None


def get_preschool_readiness_items() -> dict[str, Any]:
    """Return all 6 preschool readiness visual/audio items without answer keys."""
    total = len(PRESCHOOL_READINESS_ITEMS)
    return {
        "ok": True,
        "mode": "preschool_readiness",
        "certified_cefr": False,
        "title_vi": "Làm quen Tiếng Anh Mầm non cùng Zopa (Không chấm điểm CEFR)",
        "instructions_vi": "Bé chạm nút loa để nghe phát âm chậm 0.65x rồi chọn bức tranh tương ứng. Không có đồng hồ đếm ngược hay áp lực điểm số!",
        "items": [_to_public_preschool_item(p, i + 1, total) for i, p in enumerate(PRESCHOOL_READINESS_ITEMS)],
    }


def evaluate_preschool_readiness(answers: dict[str, Any] | None) -> dict[str, Any]:
    """Evaluate preschool visual/audio readiness WITHOUT assigning any formal CEFR label."""
    ans_map = answers or {}
    correct = 0
    total = len(PRESCHOOL_READINESS_ITEMS)
    results: list[dict[str, Any]] = []

    for item in PRESCHOOL_READINESS_ITEMS:
        pid = item["id"]
        raw = ans_map.get(pid)
        is_ok = False
        user_idx: int | None = None
        if raw is not None and str(raw).strip() != "":
            if isinstance(raw, int) or str(raw).strip().isdigit():
                user_idx = int(raw)
                is_ok = user_idx == int(item["answer_index"])
            else:
                corr_opt = str(item["options"][int(item["answer_index"])]).strip().lower()
                is_ok = str(raw).strip().lower() == corr_opt
        if is_ok:
            correct += 1
        results.append(
            {
                "id": pid,
                "emoji": item["emoji"],
                "spoken_text": item["spoken_text"],
                "is_correct": is_ok,
                "user_answer_index": user_idx,
                "correct_index": item["answer_index"],
                "encouragement_vi": item["encouragement_vi"],
            }
        )

    if correct >= 5:
        badge = "Ngôi sao Khám phá Sẵn sàng"
        readiness_level = "ready_starter"
    elif correct >= 3:
        badge = "Chú Cá heo Tò mò"
        readiness_level = "growing"
    else:
        badge = "Mầm non Vui làm quen"
        readiness_level = "exploring"

    return {
        "ok": True,
        "mode": "preschool_readiness",
        "certified_cefr": False,
        "cefr_level": "",
        "overall_cefr": "",
        "readiness_badge": badge,
        "readiness_level": readiness_level,
        "score": correct,
        "total": total,
        "weakest_skill": "listening" if correct < 4 else "vocabulary",
        "confidence": "readiness_only",
        "confidence_vi": "Hoạt động làm quen nhẹ nhàng dành riêng cho lứa tuổi Mầm non",
        "strengths": [f"Bé tương tác vui vẻ và nhận diện được {correct}/{total} thẻ hình–âm thanh chậm 0.65x."],
        "weaknesses": (
            []
            if correct == total
            else ["Bé có thể nghe lặp lại chậm 0.65x thêm 1–2 lần các từ chưa quen để tai quen ngữ âm."]
        ),
        "common_errors": [],
        "limitations_vi": "Đây là hoạt động làm quen Mầm non (Preschool Readiness), KHÔNG đánh giá và KHÔNG cấp nhãn trình độ CEFR chính thức.",
        "recommendation_vi": "Đề xuất cho bé chơi 10–15 phút/ngày tại góc Mầm non Phonics 0.65x và Truyện tranh tương tác cùng Zopa.",
        "results": results,
        "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


async def start_adaptive_session(
    cloud_db: Any,
    uid: str,
    *,
    pathway: str = "adaptive_quick",
    age_group: str = "adult",
    goal: str = "general",
    target_exam: str = "",
    question_count: int = 12,
) -> dict[str, Any]:
    """Start an adaptive CEFR placement session (or return preschool readiness activity)."""
    norm_pathway, norm_age, norm_goal = _normalize_profile_tags(pathway, age_group, goal, target_exam)
    if norm_pathway == "preschool_readiness":
        preschool_payload = get_preschool_readiness_items()
        preschool_payload["session_id"] = f"pre_{uuid.uuid4().hex[:12]}"
        preschool_payload["pathway"] = "preschool_readiness"
        preschool_payload["age_group"] = "preschool"
        return preschool_payload

    total_q = max(10, min(14, int(question_count or 12)))
    start_idx = _starting_cefr_index(norm_age, norm_goal)
    sid = f"adp_{uuid.uuid4().hex[:14]}"

    session: dict[str, Any] = {
        "session_id": sid,
        "user_id": uid,
        "mode": norm_pathway,
        "pathway": norm_pathway,
        "age_group": norm_age,
        "goal": norm_goal,
        "total_questions": total_q,
        "starting_cefr": CEFR_BANDS[start_idx],
        "target_band_idx": start_idx,
        "correct_streak": 0,
        "asked_ids": [],
        "responses": [],
        "skill_stats": {s: {"asked": 0, "correct": 0} for s in ASSESSABLE_ADAPTIVE_SKILLS},
        "current_question_id": None,
        "finished": False,
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    first_q = _select_next_question(session)
    assert first_q is not None
    session["asked_ids"].append(first_q["id"])
    session["current_question_id"] = first_q["id"]
    await _persist_session(cloud_db, uid, session)

    return {
        "ok": True,
        "session_id": sid,
        "mode": norm_pathway,
        "pathway": norm_pathway,
        "age_group": norm_age,
        "goal": norm_goal,
        "certified_cefr": False,
        "starting_cefr": CEFR_BANDS[start_idx],
        "total_questions": total_q,
        "current_index": 1,
        "progress": {"answered": 0, "total": total_q},
        "instructions_vi": (
            "Bài đánh giá thích ứng tự động điều chỉnh độ khó theo từng câu trả lời của bạn. "
            "Không hiển thị đáp án trong quá trình làm bài để đảm bảo kết quả khách quan."
        ),
        "question": _to_public_question(first_q, 1, total_q),
    }


async def submit_adaptive_answer(
    cloud_db: Any,
    uid: str,
    *,
    session_id: str,
    question_id: str,
    answer_index: int | str,
) -> dict[str, Any]:
    """Record one adaptive answer (zero spoiler) and return next question or completion state."""
    session = await _load_session(cloud_db, uid, session_id)
    if not session:
        raise KeyError("Không tìm thấy phiên đánh giá thích ứng cho tài khoản này.")
    if session.get("finished"):
        raise ValueError("Phiên đánh giá này đã hoàn tất.")

    qid = (question_id or "").strip()
    expected_qid = str(session.get("current_question_id") or "")
    if qid != expected_qid or qid not in _BY_ID:
        raise ValueError(f"Câu hỏi không hợp lệ hoặc đã được trả lời ({qid}).")

    q = _BY_ID[qid]
    ans_idx = -1
    if isinstance(answer_index, int) or str(answer_index).strip().isdigit():
        ans_idx = int(answer_index)
    else:
        raw_text = str(answer_index).strip().lower()
        for idx, opt in enumerate(q["options"]):
            if opt.strip().lower() == raw_text:
                ans_idx = idx
                break

    if ans_idx < 0 or ans_idx >= len(q["options"]):
        raise ValueError("Chỉ số đáp án không hợp lệ.")

    is_ok = ans_idx == int(q["answer_index"])
    q_band_idx = CEFR_TO_INDEX[q["cefr"].upper()]
    cur_target_idx = int(session.get("target_band_idx", 2))
    streak = int(session.get("correct_streak", 0))

    if is_ok:
        # Step UP (+1 CEFR band) after correct streak (>=2) OR correct hard item above current level
        if q_band_idx > cur_target_idx:
            session["target_band_idx"] = min(len(CEFR_BANDS) - 1, cur_target_idx + 1)
            session["correct_streak"] = 1
        else:
            streak += 1
            if streak >= 2:
                session["target_band_idx"] = min(len(CEFR_BANDS) - 1, cur_target_idx + 1)
                session["correct_streak"] = 0
            else:
                session["correct_streak"] = streak
    else:
        # Step DOWN (-1 CEFR band) after wrong answer
        session["target_band_idx"] = max(0, cur_target_idx - 1)
        session["correct_streak"] = 0

    skill = q["skill"]
    st = session["skill_stats"].setdefault(skill, {"asked": 0, "correct": 0})
    st["asked"] = int(st.get("asked", 0)) + 1
    if is_ok:
        st["correct"] = int(st.get("correct", 0)) + 1

    session["responses"].append(
        {
            "question_id": qid,
            "skill": skill,
            "cefr": q["cefr"],
            "band_idx": q_band_idx,
            "answer_index": ans_idx,
            "correct_index": int(q["answer_index"]),
            "is_correct": is_ok,
            "common_error_tag": q["common_error_tag"],
        }
    )

    answered_n = len(session["responses"])
    total_q = int(session["total_questions"])

    if answered_n >= total_q:
        session["current_question_id"] = None
        await _persist_session(cloud_db, uid, session)
        return {
            "ok": True,
            "session_id": session_id,
            "completed": True,
            "ready_to_finish": True,
            "progress": {"answered": answered_n, "total": total_q},
            "question": None,
        }

    next_q = _select_next_question(session)
    if next_q is None:
        session["current_question_id"] = None
        await _persist_session(cloud_db, uid, session)
        return {
            "ok": True,
            "session_id": session_id,
            "completed": True,
            "ready_to_finish": True,
            "progress": {"answered": answered_n, "total": total_q},
            "question": None,
        }

    session["asked_ids"].append(next_q["id"])
    session["current_question_id"] = next_q["id"]
    await _persist_session(cloud_db, uid, session)

    return {
        "ok": True,
        "session_id": session_id,
        "completed": False,
        "ready_to_finish": False,
        "progress": {"answered": answered_n, "total": total_q},
        "current_index": answered_n + 1,
        "question": _to_public_question(next_q, answered_n + 1, total_q),
    }


def _estimate_skill_cefr_idx(responses: list[dict[str, Any]], fallback_idx: int) -> tuple[int, int, int]:
    """Return (estimated_cefr_idx, correct_count, total_count) for one assessed skill."""
    total = len(responses)
    if total == 0:
        return fallback_idx, 0, 0
    correct_items = [r for r in responses if r.get("is_correct")]
    correct = len(correct_items)

    # Weighted estimate: anchor on average attempted level adjusted by accuracy
    avg_idx = sum(int(r["band_idx"]) for r in responses) / total
    acc = correct / total
    if acc >= 0.85 and correct_items:
        raw_idx = max(avg_idx + 0.5, max(int(r["band_idx"]) for r in correct_items))
    elif acc >= 0.5:
        raw_idx = avg_idx + (acc - 0.5) * 1.2
    else:
        raw_idx = avg_idx - (0.6 - acc) * 2.2
    est_idx = max(0, min(len(CEFR_BANDS) - 1, round(raw_idx)))
    return est_idx, correct, total


async def finish_adaptive_session(cloud_db: Any, uid: str, *, session_id: str) -> dict[str, Any]:
    """Finalize adaptive session, compute honest capped CEFR, strengths/weaknesses, and error profile."""
    session = await _load_session(cloud_db, uid, session_id)
    if not session:
        raise KeyError("Không tìm thấy phiên đánh giá thích ứng cho tài khoản này.")
    if session.get("finished") and isinstance(session.get("final_report"), dict):
        return dict(session["final_report"])

    responses: list[dict[str, Any]] = list(session.get("responses") or [])
    if not responses:
        raise ValueError("Bạn cần trả lời ít nhất 1 câu trước khi hoàn tất đánh giá.")

    by_skill: dict[str, list[dict[str, Any]]] = {s: [] for s in ASSESSABLE_ADAPTIVE_SKILLS}
    error_counts: dict[str, int] = {}
    review: list[dict[str, Any]] = []

    for r in responses:
        sk = str(r["skill"])
        by_skill.setdefault(sk, []).append(r)
        q = _BY_ID.get(str(r["question_id"]))
        if not r.get("is_correct"):
            etag = str(r.get("common_error_tag") or "")
            if etag:
                error_counts[etag] = error_counts.get(etag, 0) + 1
        if q:
            review.append(
                {
                    "id": q["id"],
                    "skill": sk,
                    "skill_vi": SKILL_LABELS_VI.get(sk, sk),
                    "cefr": q["cefr"],
                    "prompt": q["prompt"],
                    "user_answer_index": r.get("answer_index"),
                    "correct_index": int(q["answer_index"]),
                    "correct_answer": q["options"][int(q["answer_index"])],
                    "is_correct": bool(r.get("is_correct")),
                    "explanation_vi": q["explanation_vi"],
                    "common_error_tag": q["common_error_tag"],
                }
            )

    fallback_idx = int(session.get("target_band_idx", 2))
    skills_report: dict[str, Any] = {}
    assessed_indices: list[int] = []
    assessed_scores: dict[str, tuple[int, float]] = {}

    for sk in ASSESSABLE_ADAPTIVE_SKILLS:
        sk_resps = by_skill.get(sk, [])
        if not sk_resps:
            skills_report[sk] = {
                "status": "unassessed",
                "cefr": None,
                "band": None,
                "score": 0,
                "total": 0,
                "label_vi": "Chưa có đủ dữ liệu câu hỏi",
            }
            continue
        est_idx, corr, tot = _estimate_skill_cefr_idx(sk_resps, fallback_idx)
        # Cap individual short-quiz skill estimate at B2 (idx 4) for conservative accuracy
        capped_idx = min(4, est_idx)
        band_label = CEFR_BANDS[capped_idx]
        skills_report[sk] = {
            "status": "assessed",
            "cefr": band_label,
            "band": CEFR_TO_BAND[band_label],
            "score": corr,
            "total": tot,
            "accuracy": round(corr / max(1, tot), 2),
        }
        assessed_indices.append(capped_idx)
        assessed_scores[sk] = (capped_idx, corr / max(1, tot))

    # Explicitly mark productive skills as unassessed in quick/adaptive mode
    for prod_sk in ("writing", "speaking"):
        skills_report[prod_sk] = {
            "status": "unassessed",
            "cefr": None,
            "band": None,
            "label_vi": "Chưa đánh giá (cần Bài đánh giá toàn diện có Viết & Nói)",
        }

    # Overall short-quiz CEFR is capped at B2 (index 4) — NEVER infers C1/C2 from a short quiz!
    avg_assessed_idx = sum(assessed_indices) / max(1, len(assessed_indices))
    overall_idx = max(0, min(4, round(avg_assessed_idx)))
    overall_band_label = CEFR_BANDS[overall_idx]
    overall_profile_cefr = cefr_for_user_profile(overall_band_label)
    overall_band = CEFR_TO_BAND[overall_band_label]
    toeic_est = min(785, max(150, int(round((overall_band * 105.0) / 5.0) * 5)))

    # Weakest & strongest among assessed skills
    weakest_skill = min(assessed_scores.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0]
    strongest_skill = max(assessed_scores.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0]

    answered_n = len(responses)
    assessed_skill_count = len(assessed_scores)
    correct_total = sum(1 for r in responses if r.get("is_correct"))
    spread = (max(assessed_indices) - min(assessed_indices)) if assessed_indices else 0

    if answered_n < 8 or assessed_skill_count < 3:
        confidence = "low"
        confidence_vi = f"Độ tin cậy thấp ({answered_n} câu, {assessed_skill_count}/4 kỹ năng trắc nghiệm; chưa có Viết & Nói)."
    elif answered_n >= 12 and assessed_skill_count == 4 and spread <= 1:
        confidence = "high"
        confidence_vi = f"Độ tin cậy khá cao cho 4 kỹ năng cốt lõi ({answered_n} câu thích ứng; chưa kiểm tra Viết & Nói)."
    else:
        confidence = "medium"
        confidence_vi = f"Độ tin cậy trung bình ({answered_n} câu thích ứng trên {assessed_skill_count} kỹ năng; chưa kiểm tra Viết & Nói)."

    strengths: list[str] = [
        f"{SKILL_LABELS_VI[strongest_skill]} đạt ước lượng {skills_report[strongest_skill]['cefr']} "
        f"({skills_report[strongest_skill]['score']}/{skills_report[strongest_skill]['total']} câu đúng)."
    ]
    for sk, val in assessed_scores.items():
        if sk != strongest_skill and val[1] >= 0.7:
            strengths.append(f"{SKILL_LABELS_VI[sk]} ổn định ở mức {skills_report[sk]['cefr']}.")

    weaknesses: list[str] = [
        f"{SKILL_LABELS_VI[weakest_skill]} là kỹ năng cần ưu tiên nhất (ước lượng {skills_report[weakest_skill]['cefr']}, "
        f"{skills_report[weakest_skill]['score']}/{skills_report[weakest_skill]['total']} câu đúng)."
    ]
    if answered_n < 10:
        weaknesses.append("Số lượng câu trả lời còn ít nên độ phân giải chưa sâu.")

    common_errors = [
        {
            "tag": tag,
            "label_vi": ERROR_TAG_LABELS_VI.get(tag, tag),
            "count": cnt,
        }
        for tag, cnt in sorted(error_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    ]

    limitations_vi = (
        "Lưu ý giới hạn đánh giá: Bài kiểm tra nhanh thích ứng chỉ đánh giá Từ vựng, Ngữ pháp, Đọc hiểu và Nghe hiểu "
        "(tối đa trần ước lượng B2, KHÔNG kết luận C1/C2 từ bài kiểm tra ngắn). Kỹ năng Viết và Nói chưa được chấm — "
        "hãy làm Bài đánh giá toàn diện để đo đủ 6 kỹ năng. Kết quả dùng để định hướng học tập, không phải chứng chỉ CEFR chính thức."
    )

    report = {
        "ok": True,
        "session_id": session_id,
        "mode": session.get("mode", "adaptive_quick"),
        "pathway": session.get("pathway", "adaptive_quick"),
        "age_group": session.get("age_group", "adult"),
        "goal": session.get("goal", "general"),
        "certified_cefr": False,
        "cefr_cap": "B2",
        "cefr_level": overall_profile_cefr,
        "overall_cefr": overall_profile_cefr,
        "display_cefr": overall_band_label,
        "overall_band": overall_band,
        "toeic_estimate": toeic_est,
        "score": correct_total,
        "total": answered_n,
        "weakest_skill": weakest_skill,
        "weakest_skill_vi": SKILL_LABELS_VI.get(weakest_skill, weakest_skill),
        "skills": skills_report,
        "confidence": confidence,
        "confidence_vi": confidence_vi,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "common_errors": common_errors,
        "limitations_vi": limitations_vi,
        "recommendation_vi": (
            f"Trình độ ước lượng hiện tại: {overall_band_label} (trần đánh giá nhanh B2). "
            f"Ưu tiên củng cố {SKILL_LABELS_VI[weakest_skill]} và thực hiện thêm Bài đánh giá toàn diện để chấm cả Viết & Nói."
        ),
        "results": review,
        "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    session["finished"] = True
    session["final_report"] = report
    await _persist_session(cloud_db, uid, session)
    return report
