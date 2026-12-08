"""Zopalish V26.3 — Real Guided Writing Studio Engine (IELTS Academic Task 1, GT Task 1 & Task 2).

Supports 17 distinct, non-duplicate IELTS Writing templates:
- 7 IELTS Academic Task 1 (Line, Bar, Pie, Table, Process, Map, Mixed)
- 3 IELTS General Training Task 1 (Formal, Semi-Formal, Informal Letters)
- 7 IELTS Task 2 (Opinion, Discussion+Opinion, Problem/Solution, Causes/Effects, Adv/Disadv, Two-Part, Pos/Neg Development)

Includes:
- Complete template metadata (template_id, version, exam_type, task, question_type, provenance, license, review_status)
- Paragraph blocks (introduction, overview, body_1, body_2, conclusion / letter sections)
- In-place video-fidelity scaffolds (`scaffold_full`, `scaffold_short`, >= 3 distinct `alt_frames`, verified `example`, `constraints`)
- 7-level progressive mastery (L1..L7) + 40-day structured writing roadmap
- Deterministic + AI-backed 4-criteria IELTS rubric scoring with quoted evidence spans, error vs. style separation,
  Task 1 numeric fidelity verification against supplied chart numbers, Band 0.0 on empty/gibberish input, and original text preservation.
"""
from __future__ import annotations

import re
from typing import Any

from backend.writing_journal_routes import _UK_TO_US_MAP

TEMPLATE_VERSION = "26.3.0"

TEMPLATE_DISCLAIMER_VI = (
    "Khung cấu trúc giúp bạn nắm chắc bố cục mạch lạc và cụm từ học thuật chuẩn xác; "
    "điểm số chỉ mang tính ước lượng luyện tập (không phải điểm thi chính thức IELTS) "
    "và phụ thuộc vào lập luận, từ vựng, độ chính xác ngữ pháp — hệ thống không cam kết Band 8/9."
)

WRITING_LEVELS_META: list[dict[str, Any]] = [
    {"level": 1, "code": "L1", "title_vi": "Đọc hiểu công dụng & gợi ý song ngữ", "goal_vi": "Nhận diện vai trò từng câu và tiêu chí đề."},
    {"level": 2, "code": "L2", "title_vi": "Điền từ học thuật vào khung câu", "goal_vi": "Ghi nhớ từ nối, động từ miêu tả và mạo từ."},
    {"level": 3, "code": "L3", "title_vi": "Điền cụm danh từ & mệnh đề ngắn", "goal_vi": "Mở rộng diễn đạt linh hoạt theo ngữ cảnh đề."},
    {"level": 4, "code": "L4", "title_vi": "Tự viết câu hoàn chỉnh từ ý gợi ý", "goal_vi": "Ghép câu đúng ngữ pháp với ít nhất 2 cách diễn đạt."},
    {"level": 5, "code": "L5", "title_vi": "Viết từng đoạn hoàn chỉnh có khung câu", "goal_vi": "Hoàn thành Mở bài / Overview / Thân bài / Kết bài."},
    {"level": 6, "code": "L6", "title_vi": "Viết toàn bài với gợi ý rút gọn", "goal_vi": "Duy trì mạch lạc đoạn và kiểm soát số từ."},
    {"level": 7, "code": "L7", "title_vi": "Viết độc lập / Thi thử nghiêm ngặt", "goal_vi": "Không khung gợi ý, đúng đồng hồ và chuẩn IELTS 4 tiêu chí."},
]


def _slot(
    sid: str,
    label_vi: str,
    hint_full: str,
    hint_partial: str,
    suggestions: list[str],
    equivalents: list[str],
) -> dict[str, Any]:
    return {
        "id": sid,
        "label_vi": label_vi,
        "hint_full": hint_full,
        "hint_partial": hint_partial,
        "suggestions": suggestions,
        "equivalents": equivalents,
    }


def _make_task1_template(
    tid: str,
    essay_type: str,
    title_en: str,
    title_vi: str,
    sample_prompt: str,
    prompt_vi: str,
    intro_verb_sugg: list[str],
    overview_clue: str,
    body1_clue: str,
    body2_clue: str,
    scaffolds: dict[str, dict[str, Any]],
    outline_vi: list[str],
    vocab_bank: list[dict[str, str]],
    proficiency: str = "B1-C1",
) -> dict[str, Any]:
    return {
        "id": tid,
        "template_id": tid,
        "version": TEMPLATE_VERSION,
        "exam_type": "IELTS_ACADEMIC",
        "task": "task1",
        "question_type": essay_type,
        "essay_type": essay_type,
        "title_en": title_en,
        "title_vi": title_vi,
        "sample_prompt": sample_prompt,
        "prompt_vi": prompt_vi,
        "min_words": 150,
        "recommended_minutes": 20,
        "outline_vi": outline_vi,
        "vocab_bank": vocab_bank,
        "proficiency": proficiency,
        "provenance": "zopalish_original_v26_3",
        "license": "Zopalish Original Educational Content",
        "review_status": "verified",
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "paragraphs": [
            {
                "id": "p_intro",
                "paragraph_role": "introduction",
                "name_vi": "MỞ BÀI",
                "subtitle_vi": "Paraphrase đề bài + đối tượng & đơn vị thời gian",
                "scaffold_full": scaffolds["intro"]["full"],
                "scaffold_short": scaffolds["intro"]["short"],
                "alt_frames": scaffolds["intro"]["alt_frames"],
                "example": scaffolds["intro"]["example"],
                "constraints": [
                    "Không chép nguyên văn cụm từ đề bài; đổi cấu trúc động từ hoặc danh từ.",
                    "Nêu rõ đơn vị đo/thời gian hoặc phạm vi địa lý nếu biểu đồ cung cấp.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_intro_1",
                        "sentence_role": "paraphrase",
                        "guidance_vi": "Giới thiệu đối tượng và ngữ cảnh thời gian/địa điểm bằng động từ miêu tả học thuật.",
                        "explanations_vi": "Paraphrase mở đầu giúp đạt tiêu chí Lexical Resource & Task Achievement ngay câu đầu tiên.",
                        "pattern_en": "The given visual [[t1_verb]] clear variations and proportions concerning [[t1_subject]] over the reported period.",
                        "slots": [
                            _slot(
                                "t1_verb",
                                "Động từ giới thiệu biểu đồ",
                                "Dùng động từ chia số ít như illustrates / depicts / compares / outlines",
                                "i _ _ _ s t _ _ t _ s",
                                intro_verb_sugg,
                                ["illustrates", "depicts", "compares", "presents", "shows", "outlines", "demonstrates"],
                            ),
                            _slot(
                                "t1_subject",
                                "Chủ đề chính đã paraphrase",
                                "Ví dụ: energy consumption across three sectors",
                                "cụm danh từ chỉ đối tượng biểu đồ",
                                ["key figures across categories", "urban energy usage trends", "production output levels"],
                                ["energy consumption", "key figures", "production", "trends", "proportions", "data", "population", "usage", "output", "stages"],
                            ),
                        ],
                    }
                ],
            },
            {
                "id": "p_overview",
                "paragraph_role": "overview",
                "name_vi": "TỔNG QUAN",
                "subtitle_vi": "Overview — 2 đặc điểm bao quát nhất (không liệt kê số lẻ)",
                "scaffold_full": scaffolds["overview"]["full"],
                "scaffold_short": scaffolds["overview"]["short"],
                "alt_frames": scaffolds["overview"]["alt_frames"],
                "example": scaffolds["overview"]["example"],
                "constraints": [
                    "Bắt buộc có Overview rõ ràng với 2 điểm nổi bật nhất.",
                    "Không đưa số liệu chi tiết lẻ tẻ vào đoạn Overview (trừ tổng số bước trong Process).",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_ov_1",
                        "sentence_role": "overview",
                        "guidance_vi": overview_clue,
                        "explanations_vi": "Overview là yếu tố cốt lõi quyết định Task Achievement >= Band 6.0.",
                        "pattern_en": "[[t1_ov_marker]], the most striking feature is that [[t1_ov_trend]], whereas the lowest share remained relatively modest.",
                        "slots": [
                            _slot(
                                "t1_ov_marker",
                                "Từ nối mở đầu Overview",
                                "Dùng Overall, / From an overall perspective, / It is noticeable that",
                                "O _ _ r _ _ l",
                                ["Overall", "In general", "From an overall perspective"],
                                ["overall", "in general", "broadly speaking", "from an overall perspective", "it is clear that"],
                            ),
                            _slot(
                                "t1_ov_trend",
                                "Xu hướng / đặc điểm bao quát nhất",
                                "Ví dụ: renewable output experienced an upward trajectory",
                                "S + V nêu xu hướng chính",
                                ["total output rose steadily throughout the period", "the leading category consistently dominated the chart"],
                                ["rose", "increased", "declined", "dominated", "remained highest", "grew", "experienced an upward", "changed", "shifted", "stages", "urbanized"],
                            ),
                        ],
                    }
                ],
            },
            {
                "id": "p_body1",
                "paragraph_role": "body_1",
                "name_vi": "THÂN BÀI 1",
                "subtitle_vi": "Nhóm dữ liệu chính / Nửa đầu quy trình / Khu vực 1",
                "scaffold_full": scaffolds["body1"]["full"],
                "scaffold_short": scaffolds["body1"]["short"],
                "alt_frames": scaffolds["body1"]["alt_frames"],
                "example": scaffolds["body1"]["example"],
                "constraints": [
                    "Gom nhóm logic thay vì liệt kê tuần tự từng điểm dữ liệu.",
                    "Trích dẫn chính xác số liệu gốc từ đề, không tự suy diễn ngoài biểu đồ.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_b1_1",
                        "sentence_role": "comparison",
                        "guidance_vi": body1_clue,
                        "explanations_vi": "Nhóm số liệu dẫn đầu hoặc các bước khởi đầu để mạch văn rõ ràng.",
                        "pattern_en": "In terms of the primary category, figures started cleanly before [[t1_b1_move]], reaching a notable level compared to initial records.",
                        "slots": [
                            _slot(
                                "t1_b1_move",
                                "Cụm động/danh từ diễn tả biến động hoặc bước đầu",
                                "Ví dụ: climbing steadily to 45% / undergoing thermal refinement",
                                "V-ing + trạng từ miêu tả mức độ",
                                ["climbing steadily over the decade", "expanding significantly in output"],
                                ["climbing", "rising", "increasing", "falling", "dropping", "surging", "progressing", "undergoing", "transforming", "expanding"],
                            )
                        ],
                    }
                ],
            },
            {
                "id": "p_body2",
                "paragraph_role": "body_2",
                "name_vi": "THÂN BÀI 2",
                "subtitle_vi": "Nhóm còn lại / Giai đoạn sau / Điểm đối chiếu",
                "scaffold_full": scaffolds["body2"]["full"],
                "scaffold_short": scaffolds["body2"]["short"],
                "alt_frames": scaffolds["body2"]["alt_frames"],
                "example": scaffolds["body2"]["example"],
                "constraints": [
                    "Luôn tạo phép so sánh hoặc liên kết ngược chiều với Thân bài 1.",
                    "Giữ nguyên thì động từ đúng mốc thời gian (quá khứ / hiện tại / dự báo tương lai).",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_b2_1",
                        "sentence_role": "comparison",
                        "guidance_vi": body2_clue,
                        "explanations_vi": "Đối chiếu giúp tránh liệt kê cơ học và nâng điểm Coherence & Cohesion.",
                        "pattern_en": "[[t1_contrast]], the secondary group displayed a divergent pattern and converged near the end of the sequence.",
                        "slots": [
                            _slot(
                                "t1_contrast",
                                "Từ nối đối chiếu giữa 2 đoạn thân bài",
                                "Dùng By contrast / Conversely / Turning to the remaining data",
                                "B _  c _ n t r _ s t",
                                ["By contrast", "Conversely", "Meanwhile", "On the other hand"],
                                ["by contrast", "conversely", "in contrast", "meanwhile", "on the other hand", "turning to"],
                            )
                        ],
                    }
                ],
            },
        ],
    }


def _make_gt1_template(
    tid: str,
    essay_type: str,
    title_en: str,
    title_vi: str,
    sample_prompt: str,
    prompt_vi: str,
    salutation_sugg: list[str],
    opening_scaffold: dict[str, Any],
    b1_scaffold: dict[str, Any],
    b2_scaffold: dict[str, Any],
    close_scaffold: dict[str, Any],
    outline_vi: list[str],
    vocab_bank: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "id": tid,
        "template_id": tid,
        "version": TEMPLATE_VERSION,
        "exam_type": "IELTS_GT",
        "task": "task1",
        "question_type": essay_type,
        "essay_type": essay_type,
        "title_en": title_en,
        "title_vi": title_vi,
        "sample_prompt": sample_prompt,
        "prompt_vi": prompt_vi,
        "min_words": 150,
        "recommended_minutes": 20,
        "outline_vi": outline_vi,
        "vocab_bank": vocab_bank,
        "proficiency": "A2-C1",
        "provenance": "zopalish_original_v26_3",
        "license": "Zopalish Original Educational Content",
        "review_status": "verified",
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "paragraphs": [
            {
                "id": "p_letter_open",
                "paragraph_role": "letter_opening",
                "name_vi": "XƯNG HÔ & MỤC ĐÍCH THƯ",
                "subtitle_vi": "Lời chào phù hợp văn phong + nêu mục đích viết thư ngay câu đầu",
                "scaffold_full": opening_scaffold["full"],
                "scaffold_short": opening_scaffold["short"],
                "alt_frames": opening_scaffold["alt_frames"],
                "example": opening_scaffold["example"],
                "constraints": [
                    "Chọn đúng văn phong (Formal / Semi-formal / Informal) thống nhất từ đầu đến cuối.",
                    "Không lan man chào hỏi quá dài ở thư trang trọng.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_open",
                        "sentence_role": "purpose",
                        "guidance_vi": "Chào đúng người nhận và nêu trực tiếp lý do viết thư.",
                        "explanations_vi": "IELTS General Training Task 1 chấm chặt mức độ tự nhiên của tone thư.",
                        "pattern_en": "[[gt_salutation]], I am writing to [[gt_purpose]] regarding the recent matter.",
                        "slots": [
                            _slot("gt_salutation", "Lời chào mở thư", "Dear Sir or Madam / Dear Mr. Evans / Hi Sam", "Dear ... / Hi ...", salutation_sugg, ["dear sir", "dear madam", "dear mr", "dear ms", "hi", "hello", "dear"]),
                            _slot("gt_purpose", "Mục đích chính của bức thư", "request an urgent resolution / thank you warmly / explain the situation", "động từ nguyên mẫu nêu mục đích", ["report an issue and request repair", "inquire about available schedule options"], ["report", "request", "inquire", "thank", "apologize", "explain", "invite", "inform"]),
                        ],
                    }
                ],
            },
            {
                "id": "p_bullet1",
                "paragraph_role": "body_1",
                "name_vi": "Ý 1 & Ý 2 ĐỀ BÀI",
                "subtitle_vi": "Trình bày chi tiết hai gạch đầu dòng đầu tiên của đề",
                "scaffold_full": b1_scaffold["full"],
                "scaffold_short": b1_scaffold["short"],
                "alt_frames": b1_scaffold["alt_frames"],
                "example": b1_scaffold["example"],
                "constraints": ["Phải đề cập trọn vẹn cả gạch đầu dòng 1 và 2 với chi tiết hợp lý."],
                "sentences": [
                    {
                        "id": f"{tid}_s_b1",
                        "sentence_role": "explanation",
                        "guidance_vi": "Mô tả tình huống cụ thể (thời gian, địa điểm, tác động).",
                        "explanations_vi": "Thiếu một gạch đầu dòng sẽ giới hạn Task Achievement <= 5.0.",
                        "pattern_en": "Specifically, [[gt_detail_1]] since last week, which has noticeably affected daily routines.",
                        "slots": [
                            _slot("gt_detail_1", "Thông tin chi tiết bối cảnh", "Ví dụ: the heating unit stopped operating properly", "S + V mô tả sự việc", ["the facility equipment malfunctioned repeatedly"], ["stopped", "happened", "occurred", "affected", "noticed", "decided", "planned", "arrived"]),
                        ],
                    }
                ],
            },
            {
                "id": "p_bullet3",
                "paragraph_role": "body_2",
                "name_vi": "Ý 3 & ĐỀ XUẤT HÀNH ĐỘNG",
                "subtitle_vi": "Giải quyết gạch đầu dòng cuối và yêu cầu/đề nghị cụ thể",
                "scaffold_full": b2_scaffold["full"],
                "scaffold_short": b2_scaffold["short"],
                "alt_frames": b2_scaffold["alt_frames"],
                "example": b2_scaffold["example"],
                "constraints": ["Đưa ra đề xuất hành động rõ ràng, lịch sự đúng văn phong."],
                "sentences": [
                    {
                        "id": f"{tid}_s_b2",
                        "sentence_role": "request",
                        "guidance_vi": "Nêu rõ giải pháp mong muốn hoặc bước tiếp theo.",
                        "explanations_vi": "Thể hiện rõ ràng hành động kỳ vọng giúp bức thư thuyết phục.",
                        "pattern_en": "Therefore, [[gt_action]] at your earliest convenience so we can settle this promptly.",
                        "slots": [
                            _slot("gt_action", "Đề nghị hành động cụ thể", "Ví dụ: I would appreciate it if a technician could inspect it", "Mệnh đề đề nghị/mời", ["could you please arrange an appointment"], ["please", "would appreciate", "could", "suggest", "hope", "arrange", "confirm", "send"]),
                        ],
                    }
                ],
            },
            {
                "id": "p_letter_close",
                "paragraph_role": "conclusion",
                "name_vi": "KẾT THƯ & CHỮ KÝ",
                "subtitle_vi": "Câu chờ phản hồi + công thức ký tên tương ứng lời chào",
                "scaffold_full": close_scaffold["full"],
                "scaffold_short": close_scaffold["short"],
                "alt_frames": close_scaffold["alt_frames"],
                "example": close_scaffold["example"],
                "constraints": ["Dear Sir/Madam -> Yours faithfully; Dear Mr./Ms. -> Yours sincerely; Hi -> Best wishes."],
                "sentences": [
                    {
                        "id": f"{tid}_s_close",
                        "sentence_role": "conclusion",
                        "guidance_vi": "Khép thư đúng quy tắc trang trọng/thân mật.",
                        "explanations_vi": "Sai cặp chào-ký tên là lỗi register phổ biến trong IELTS GT.",
                        "pattern_en": "Thank you for your time. [[gt_signoff]],",
                        "slots": [
                            _slot("gt_signoff", "Công thức ký tên", "Yours faithfully / Yours sincerely / Warm regards", "Yours ... / Best ...", ["Yours faithfully", "Yours sincerely", "Warm regards"], ["yours faithfully", "yours sincerely", "kind regards", "best wishes", "warm regards", "best"]),
                        ],
                    }
                ],
            },
        ],
    }


def _make_task2_template(
    tid: str,
    essay_type: str,
    title_en: str,
    title_vi: str,
    sample_prompt: str,
    prompt_vi: str,
    thesis_hint: str,
    thesis_sugg: list[str],
    thesis_eq: list[str],
    b1_starter: list[str],
    b2_starter: list[str],
    scaffolds: dict[str, dict[str, Any]],
    outline_vi: list[str],
    vocab_bank: list[dict[str, str]],
    proficiency: str = "B1-C1",
) -> dict[str, Any]:
    return {
        "id": tid,
        "template_id": tid,
        "version": TEMPLATE_VERSION,
        "exam_type": "IELTS_ACADEMIC",
        "task": "task2",
        "question_type": essay_type,
        "essay_type": essay_type,
        "title_en": title_en,
        "title_vi": title_vi,
        "sample_prompt": sample_prompt,
        "prompt_vi": prompt_vi,
        "min_words": 250,
        "recommended_minutes": 40,
        "outline_vi": outline_vi,
        "vocab_bank": vocab_bank,
        "proficiency": proficiency,
        "provenance": "zopalish_original_v26_3",
        "license": "Zopalish Original Educational Content",
        "review_status": "verified",
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "paragraphs": [
            {
                "id": "p_intro",
                "paragraph_role": "introduction",
                "name_vi": "MỞ BÀI",
                "subtitle_vi": "Paraphrase bối cảnh đề + Câu Thesis trả lời trực tiếp câu hỏi",
                "scaffold_full": scaffolds["intro"]["full"],
                "scaffold_short": scaffolds["intro"]["short"],
                "alt_frames": scaffolds["intro"]["alt_frames"],
                "example": scaffolds["intro"]["example"],
                "constraints": [
                    "Paraphrase đề bài bằng từ vựng tương đương, tránh lặp nguyên câu gốc.",
                    "Câu cuối Mở bài bắt buộc trả lời trực tiếp yêu cầu của đề.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_t2_intro",
                        "sentence_role": "thesis",
                        "guidance_vi": thesis_hint,
                        "explanations_vi": "Thesis Statement rõ ràng định hướng toàn bộ hai đoạn Thân bài.",
                        "pattern_en": "In contemporary society, debate surrounds how policies reshape daily life. While various perspectives exist, [[t2_thesis]].",
                        "slots": [
                            _slot(
                                "t2_thesis",
                                "Câu luận điểm trả lời trực tiếp câu hỏi đề bài",
                                "Nêu rõ quan điểm hoặc cả 2 khía cạnh mà câu hỏi yêu cầu",
                                "I firmly contend that ... / both sides merit consideration",
                                thesis_sugg,
                                thesis_eq,
                            )
                        ],
                    }
                ],
            },
            {
                "id": "p_body1",
                "paragraph_role": "body_1",
                "name_vi": "THÂN BÀI 1",
                "subtitle_vi": scaffolds["body1"].get("subtitle_vi", "Luận điểm 1 + Giải thích nhân quả + Ví dụ"),
                "scaffold_full": scaffolds["body1"]["full"],
                "scaffold_short": scaffolds["body1"]["short"],
                "alt_frames": scaffolds["body1"]["alt_frames"],
                "example": scaffolds["body1"]["example"],
                "constraints": [
                    "Mỗi đoạn thân bài tập trung đúng 1 ý chủ đạo (Topic Sentence -> Explain -> Example).",
                    "Giải thích 'tại sao' và 'kết quả là gì' thay vì liệt kê nhiều ý hời hợt.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_t2_b1_1",
                        "sentence_role": "topic_sentence",
                        "guidance_vi": "Mở đoạn bằng từ nối rõ ràng và giải thích cơ chế nhân quả thực tế.",
                        "explanations_vi": "Topic sentence giúp giám khảo nắm ngay trọng tâm đoạn Thân bài 1.",
                        "pattern_en": "[[t2_b1_link]], a decisive factor lies in [[t2_b1_reason]], which fosters measurable progress for individuals and communities.",
                        "slots": [
                            _slot(
                                "t2_b1_link",
                                "Từ nối mở Thân bài 1",
                                "First and foremost / To begin with / On the one hand",
                                "F _ r s t  a _ d  f _ r _ m _ s t",
                                b1_starter,
                                ["first and foremost", "to begin with", "primarily", "on the one hand", "one compelling reason is that"],
                            ),
                            _slot(
                                "t2_b1_reason",
                                "Ý chính / nguyên nhân cốt lõi (cụm danh từ)",
                                "Ví dụ: equitable access to vocational education",
                                "cụm danh từ học thuật cụ thể",
                                ["equitable access to quality education", "sustainable urban infrastructure investment"],
                                ["education", "funding", "technology", "infrastructure", "skills", "policy", "health", "access", "productivity", "innovation"],
                            ),
                        ],
                    }
                ],
            },
            {
                "id": "p_body2",
                "paragraph_role": "body_2",
                "name_vi": "THÂN BÀI 2",
                "subtitle_vi": scaffolds["body2"].get("subtitle_vi", "Luận điểm 2 / Quan điểm đối lập hoặc Giải pháp"),
                "scaffold_full": scaffolds["body2"]["full"],
                "scaffold_short": scaffolds["body2"]["short"],
                "alt_frames": scaffolds["body2"]["alt_frames"],
                "example": scaffolds["body2"]["example"],
                "constraints": [
                    "Tránh mâu thuẫn với Thesis đã nêu ở Mở bài.",
                    "Phát triển ví dụ cụ thể có sức thuyết phục, không trích dẫn thống kê tự bịa.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_t2_b2_1",
                        "sentence_role": "explanation",
                        "guidance_vi": "Phát triển luận điểm thứ hai hoặc góc nhìn cân bằng để đạt Coherence & Task Response vững.",
                        "explanations_vi": "Đoạn Thân bài 2 tạo chiều sâu lập luận và xử lý vế còn lại của đề đa yêu cầu.",
                        "pattern_en": "[[t2_b2_link]], neglecting practical constraints can create unintended challenges unless clear safeguards are established.",
                        "slots": [
                            _slot(
                                "t2_b2_link",
                                "Từ nối chuyển sang Thân bài 2",
                                "Nevertheless / On the other hand / Equally important / Another vital solution",
                                "H _ w _ v _ r / F _ r t h _ r m _ r e",
                                b2_starter,
                                ["however", "nevertheless", "on the other hand", "equally important", "furthermore", "in addition", "another crucial aspect"],
                            )
                        ],
                    }
                ],
            },
            {
                "id": "p_conc",
                "paragraph_role": "conclusion",
                "name_vi": "KẾT BÀI",
                "subtitle_vi": "Tóm tắt luận điểm chính + Khẳng định lại quan điểm cá nhân",
                "scaffold_full": scaffolds["conc"]["full"],
                "scaffold_short": scaffolds["conc"]["short"],
                "alt_frames": scaffolds["conc"]["alt_frames"],
                "example": scaffolds["conc"]["example"],
                "constraints": [
                    "Tuyệt đối KHÔNG thêm luận điểm hoàn toàn mới ở Kết bài.",
                    "Diễn đạt lại Thesis bằng cấu trúc từ vựng khác Mở bài.",
                ],
                "sentences": [
                    {
                        "id": f"{tid}_s_t2_conc",
                        "sentence_role": "conclusion",
                        "guidance_vi": "Tóm tắt không thêm ý mới và không sao chép nguyên văn câu Mở bài.",
                        "explanations_vi": "Kết bài súc tích chốt lại lập trường thống nhất cho toàn bài.",
                        "pattern_en": "[[t2_conc_marker]], adopting balanced evidence-based strategies ensures long-term societal resilience.",
                        "slots": [
                            _slot(
                                "t2_conc_marker",
                                "Cụm kết bài chuẩn IELTS",
                                "In conclusion / To sum up / Taken together",
                                "I _  c _ n c _ u s _ _ n",
                                ["In conclusion", "To conclude", "Taken together"],
                                ["in conclusion", "to conclude", "to sum up", "ultimately", "taken together", "all things considered"],
                            )
                        ],
                    }
                ],
            },
        ],
    }


GUIDED_TEMPLATES: list[dict[str, Any]] = [
    # --- 7 IELTS ACADEMIC TASK 1 ---
    _make_task1_template(
        "t1_line", "Line Graph", "IELTS Task 1: Line Graph (Xu hướng theo thời gian)", "Task 1 — Biểu đồ Đường (Line Graph)",
        "The line graph compares average household electricity demand across three regions between 2005 and 2025.",
        "Biểu đồ đường so sánh nhu cầu điện sinh hoạt trung bình tại ba khu vực từ năm 2005 đến 2025.",
        ["illustrates", "depicts", "compares"],
        "Nêu xu hướng tăng/giảm tổng thể và đường dẫn đầu — KHÔNG liệt kê số liệu từng năm.",
        "Nhóm các đường tăng hoặc dẫn đầu và trích dẫn số liệu mốc đầu – cuối.",
        "So sánh các đường giảm hoặc biến động đối lập bằng ngôn ngữ đối chiếu.",
        {
            "intro": {
                "full": "The line graph illustrates changes in [đối tượng đo] across [các nhóm/khu vực] over a [số]-year period from [năm đầu] to [năm cuối].",
                "short": "The line graph compares [chủ đề đã paraphrase] between [năm 1] and [năm 2].",
                "alt_frames": [
                    "The given line chart provides information on how [đối tượng] fluctuated across [nhóm] from [năm 1] to [năm 2].",
                    "The line graph tracks trends in [chủ đề] among [các nhóm] over the [số]-year span ending in [năm cuối].",
                    "A breakdown of changes in [đối tượng] from [năm 1] to [năm 2] across [nhóm] is depicted in the line graph.",
                ],
                "example": "The line graph compares the average domestic electricity consumption across three geographical areas over a twenty-year timeframe between 2005 and 2025.",
            },
            "overview": {
                "full": "Overall, it is clear that [xu hướng tổng quát của đa số đường], while [đặc điểm đối lập hoặc vị trí cao nhất/thấp nhất].",
                "short": "Overall, [xu hướng chung] whereas [điểm nổi bật thứ 2].",
                "alt_frames": [
                    "From an overall perspective, while [nhóm A] experienced an upward trajectory, [nhóm B] followed an opposite/moderate path.",
                    "In general, the most noticeable feature is the marked growth in [nhóm dẫn đầu], contrasted with stability in [nhóm còn lại].",
                    "Overall, [nhóm 1] consistently registered the highest figures throughout the period despite gradual shifts in other categories.",
                ],
                "example": "Overall, total household power demand climbed steadily in Regions A and B, whereas Region C declined slightly, making Region A the largest consumer throughout the period.",
            },
            "body1": {
                "full": "In [năm bắt đầu], [nhóm A] stood at [số liệu đầu] before surging/climbing steadily to [số liệu đỉnh] in [năm]. Similarly, [nhóm B] rose from [số] to [số].",
                "short": "[Nhóm tăng trưởng]: khởi điểm [mốc đầu] -> đỉnh [mốc cao] -> kết thúc [mốc cuối].",
                "alt_frames": [
                    "Starting at [số liệu 1] in [năm đầu], [nhóm A] witnessed steady expansion, peaking at [số đỉnh] in [năm] before settling at [số cuối].",
                    "Turning to the upward trends, [nhóm A] and [nhóm B] recorded initial figures of [số 1] and [số 2], rising by roughly [chênh lệch] over the decade.",
                    "With respect to [nhóm A], consumption grew substantially between [năm 1] and [năm 2], outpacing [nhóm B] by [mức chênh].",
                ],
                "example": "At the start of the period in 2005, Region A recorded roughly 320 units before climbing gradually to reach 490 units by 2020 and remaining near 480 in 2025.",
            },
            "body2": {
                "full": "By contrast, [nhóm C] began at [số liệu], fluctuated around [số] until [năm], and eventually dropped to [số cuối].",
                "short": "By contrast, [nhóm C] biến động quanh [mốc] rồi giảm/chạm [mốc cuối].",
                "alt_frames": [
                    "Conversely, an opposite pattern was observed in [nhóm C], which fell from [số 1] in [năm 1] to merely [số 2] by [năm cuối].",
                    "Unlike the rising categories, [nhóm C] showed minimal fluctuation, hovering near [số liệu] for most of the timeframe.",
                    "In comparison, the figure for [nhóm C] remained roughly [tỷ lệ] lower than [nhóm A], ending the period at [số cuối].",
                ],
                "example": "By contrast, Region C started at 260 units in 2005, plateaued during the 2010s, and declined gently to close the period at 215 units in 2025.",
            },
        },
        [
            "Mở bài: paraphrase 'average household electricity demand' -> domestic power consumption.",
            "Overview: đường tăng vs đường giảm + đường dẫn đầu toàn giai đoạn.",
            "Thân bài 1: phân tích các đường có xu hướng tăng kèm số liệu mốc đầu – đỉnh – cuối.",
            "Thân bài 2: đối chiếu đường giảm hoặc đi ngang.",
        ],
        [
            {"term": "upward trajectory", "ipa": "/ˈʌp.wəd trəˈdʒek.tər.i/", "meaning_vi": "quỹ đạo tăng trưởng", "usage": "experienced an upward trajectory"},
            {"term": "plateau (v)", "ipa": "/ˈplæt.əʊ/", "meaning_vi": "chững lại, đi ngang", "usage": "plateaued during the mid-2010s"},
            {"term": "outpace (v)", "ipa": "/ˌaʊtˈpeɪs/", "meaning_vi": "vượt lên nhanh hơn", "usage": "outpaced all rival categories"},
        ],
    ),
    _make_task1_template(
        "t1_bar", "Bar Chart", "IELTS Task 1: Bar Chart (So sánh hạng mục)", "Task 1 — Biểu đồ Cột (Bar Chart)",
        "The bar chart compares student participation rates in five digital learning formats in 2024.",
        "Biểu đồ cột so sánh tỷ lệ học viên tham gia năm hình thức học số trong năm 2024.",
        ["compares", "illustrates", "presents"],
        "Nêu hạng mục cao nhất, thấp nhất và khoảng cách chênh lệch chính.",
        "Phân tích nhóm cột dẫn đầu kèm số liệu đối chiếu gấp mấy lần hoặc hơn bao nhiêu %.",
        "Mô tả nhóm cột trung bình/thấp và nêu tỷ lệ chênh lệch nổi bật.",
        {
            "intro": {
                "full": "The bar chart compares the percentage/proportion of [đối tượng] across [số] categories ([liệt kê ngắn]) in [năm].",
                "short": "The bar chart illustrates differences in [chủ đề] among [các nhóm].",
                "alt_frames": [
                    "Information regarding the distribution of [chủ đề] across [số] groups in [năm] is presented in the bar chart.",
                    "The chart contrasts the rates of [hành động/tỷ lệ] recorded in [số] distinct categories during [năm].",
                    "The vertical/horizontal bar chart details how [đối tượng] varied among [số] segments in [năm].",
                ],
                "example": "The bar chart compares the proportions of learners engaging in five online study modes in 2024.",
            },
            "overview": {
                "full": "Overall, [hạng mục cao nhất] was by far the most popular category, whereas [hạng mục thấp nhất] accounted for the smallest figure.",
                "short": "Overall, [cao nhất] dẫn đầu vượt trội trong khi [thấp nhất] chiếm tỷ lệ khiêm tốn nhất.",
                "alt_frames": [
                    "Broadly speaking, a clear gap separated the top two choices from the remaining formats, with [hạng mục 1] taking the clear lead.",
                    "It is immediately apparent from the chart that [nhóm A] outperformed all alternatives, while [nhóm E] trailed far behind.",
                    "In general, participation heavily favored [nhóm dẫn đầu] over [nhóm cuối], creating a wide disparity across formats.",
                ],
                "example": "Overall, interactive video lessons attracted the highest participation, whereas live audio forums recorded the lowest engagement rate.",
            },
            "body1": {
                "full": "Leading the ranking, [hạng mục 1] stood at [số liệu 1]%, closely/significantly followed by [hạng mục 2] at [số liệu 2]% (nearly double/triple [nhóm khác]).",
                "short": "Nhóm cao nhất: [cột 1] ([số]%) và [cột 2] ([số]%), so sánh tỷ lệ gấp/kém.",
                "alt_frames": [
                    "Looking at the dominant segments, [hạng mục 1] topped the chart at [số 1]%, outstripping [hạng mục 2] by [chênh lệch] percentage points.",
                    "At the upper end of the scale, roughly [số 1]% of respondents opted for [hạng mục 1], compared with [số 2]% for [hạng mục 2].",
                    "[Hạng mục 1] commanded the largest share ([số 1]%), while [hạng mục 2] occupied second place at [số 2]%.",
                ],
                "example": "Leading the distribution, interactive video sessions reached 68%, followed by mobile flashcard drills at 54%.",
            },
            "body2": {
                "full": "Turning to the less common formats, [hạng mục 3] accounted for [số liệu 3]%, while [hạng mục 4] and [hạng mục 5] registered only [số 4]% and [số 5]% respectively.",
                "short": "Nhóm còn lại: nêu [cột 3] và cặp thấp nhất kèm 'respectively'.",
                "alt_frames": [
                    "By contrast, figures were substantially smaller for [hạng mục 4] ([số 4]%) and [hạng mục 5] ([số 5]%), each sitting below a fifth of the total.",
                    "Meanwhile, moderate engagement was seen in [hạng mục 3] at [số 3]%, twice as high as [hạng mục 5] ([số 5]%).",
                    "At the lower end, [hạng mục 5] lagged behind all others at just [số 5]%, trailing [hạng mục 4] by [chênh lệch]%.",
                ],
                "example": "Turning to the remaining categories, self-paced reading modules represented 36%, whereas peer study rooms and live audio forums stood at 22% and 14% respectively.",
            },
        },
        [
            "Xác định đơn vị (% hay số tuyệt đối) và so sánh theo độ lớn từ cao xuống thấp.",
            "Overview chỉ ra top 1, bottom 1 và khoảng cách giữa hai nhóm.",
            "Dùng ngôn ngữ so sánh gấp bội ('twice as high as', 'percentage points lower').",
        ],
        [
            {"term": "percentage points", "ipa": "/pəˈsen.tɪdʒ pɔɪnts/", "meaning_vi": "điểm phần trăm (hiệu số giữa 2 mức %)", "usage": "higher by 14 percentage points"},
            {"term": "respectively", "ipa": "/rɪˈspek.tɪv.li/", "meaning_vi": "tương ứng theo thứ tự", "usage": "registered 22% and 14% respectively"},
        ],
    ),
    _make_task1_template(
        "t1_pie", "Pie Chart", "IELTS Task 1: Pie Chart (Cơ cấu tỷ trọng %)", "Task 1 — Biểu đồ Tròn (Pie Chart)",
        "The pie charts show the proportion of national budget allocated to six public sectors in 2010 and 2025.",
        "Hai biểu đồ tròn thể hiện cơ cấu tỷ trọng ngân sách quốc gia phân bổ cho sáu lĩnh vực công năm 2010 và 2025.",
        ["depicts", "illustrates", "outlines"],
        "Nêu phần chiếm tỷ trọng lớn nhất và sự dịch chuyển tỷ phần rõ rệt nhất giữa hai mốc.",
        "Gom 2–3 lát cắt lớn nhất và nêu cách diễn đạt phân số tương đương (vd: over a third, nearly a quarter).",
        "Gom các lát cắt nhỏ còn lại hoặc nhóm tăng/giảm tỷ trọng ngược chiều.",
        {
            "intro": {
                "full": "The two pie charts illustrate the breakdown of [tổng thể] across [số] categories in [năm 1] and [năm 2].",
                "short": "The charts compare the percentage shares of [chủ đề] between [năm 1] and [năm 2].",
                "alt_frames": [
                    "The pie charts depict how [ngân sách/tổng thể] was divided among [số] sectors in two separate years, [năm 1] and [năm 2].",
                    "Proportional shares of [chủ đề] across [số] distinct areas in [năm 1] and [năm 2] are shown in the pie charts.",
                    "The visual breakdown compares the relative shares allocated to [số] segments between [năm 1] and [năm 2].",
                ],
                "example": "The pie charts compare how national public expenditure was distributed across six sectors in 2010 and 2025.",
            },
            "overview": {
                "full": "Overall, [lĩnh vực lớn nhất] consistently accounted for the largest share in both years, while [lĩnh vực tăng mạnh nhất] saw the sharpest expansion.",
                "short": "Overall, [nhóm lớn nhất] luôn chiếm tỷ trọng áp đảo; [nhóm khác] tăng/giảm mạnh nhất.",
                "alt_frames": [
                    "In general, spending remained heavily concentrated on [lĩnh vực 1] and [lĩnh vực 2], whereas [lĩnh vực nhỏ] constituted a negligible fraction.",
                    "Overall, there was a notable shift away from [nhóm giảm] toward [nhóm tăng] over the fifteen-year span.",
                    "Broadly speaking, [lĩnh vực 1] dominated budget allocation in both surveyed years despite minor fluctuations elsewhere.",
                ],
                "example": "Overall, healthcare and education together absorbed over half of all funding in both years, while green infrastructure recorded the most pronounced growth.",
            },
            "body1": {
                "full": "Looking at the major components, [lĩnh vực 1] constituted [số 1]% (roughly a third/quarter) in [năm 1] before rising/falling to [số 2]% in [năm 2].",
                "short": "Hai lát cắt lớn nhất: [nhóm 1] (% năm 1 -> % năm 2) và diễn đạt phân số học thuật.",
                "alt_frames": [
                    "Together, [lĩnh vực 1] and [lĩnh vực 2] made up over [tổng]% of the total in [năm 1], shifting slightly to [tổng 2]% by [năm 2].",
                    "[Lĩnh vực 1] represented the single largest segment at [số 1]%, though its share narrowed slightly to [số 2]% fifteen years later.",
                    "Roughly one in [X] parts of the total went to [lĩnh vực 1] ([số 1]%), outranking [lĩnh vực 2] ([số 2]%).",
                ],
                "example": "Looking at the dominant shares, healthcare represented 31% of spending in 2010 and widened further to 35% by 2025, whereas education remained steady near a quarter.",
            },
            "body2": {
                "full": "By contrast, smaller slices such as [nhóm nhỏ 1] and [nhóm nhỏ 2] together accounted for under [số]% across the timeframe.",
                "short": "Các lát cắt nhỏ & biến động giảm/tăng còn lại.",
                "alt_frames": [
                    "Turning to the minor allocations, [nhóm 4] doubled from [số A]% to [số B]%, whereas [nhóm 5] shrank to merely [số C]%.",
                    "Conversely, the remaining three categories occupied smaller proportions ranging between [min]% and [max]%.",
                    "In contrast, funding for [nhóm giảm] contracted by [hiệu số] percentage points over the surveyed period.",
                ],
                "example": "By contrast, clean transit doubled its allocation from 6% to 12%, whereas administrative overhead dropped from 11% to 7% in 2025.",
            },
        },
        [
            "Chuyển đổi % hợp lý sang cách nói tỷ phần (25% ≈ a quarter, 33% ≈ a third, 50% ≈ half).",
            "Gom các lát cắt <10% vào cùng một cụm mô tả ở Thân bài 2.",
        ],
        [
            {"term": "constitute / account for", "ipa": "/ˈkɒn.stɪ.tjuːt/", "meaning_vi": "chiếm (bao nhiêu %)", "usage": "constituted nearly a third of the total"},
            {"term": "absorb (funding)", "ipa": "/əbˈzɔːb/", "meaning_vi": "tiêu tốn / chiếm phần", "usage": "absorbed over half of public spending"},
        ],
    ),
    _make_task1_template(
        "t1_table", "Table", "IELTS Task 1: Table (Bảng số liệu đa chiều)", "Task 1 — Bảng số liệu (Table)",
        "The table presents passenger volume, ticket revenue, and punctuality across five rail networks.",
        "Bảng số liệu trình bày lượng hành khách, doanh thu vé và tỷ lệ đúng giờ của năm mạng lưới đường sắt.",
        ["presents", "compares", "illustrates"],
        "Nêu hàng/cột có giá trị nổi trội nhất và ngoại lệ đáng chú ý giữa các cột.",
        "Gom các hàng dẫn đầu theo tiêu chí 1 & 2 (tránh đọc tuần tự từng ô trong bảng).",
        "So sánh nhóm giá trị trung bình/thấp hoặc tương quan nghịch giữa các cột.",
        {
            "intro": {
                "full": "The table provides comparative statistics on [số] metrics ([các cột]) across [số] [đối tượng hàng] in [thời gian].",
                "short": "The table outlines data regarding [các chỉ số] across [các hàng].",
                "alt_frames": [
                    "Detailed figures comparing [các hàng] in terms of [chỉ số 1], [chỉ số 2], and [chỉ số 3] are presented in the table.",
                    "The table breaks down performance indicators across [số] entries according to [các tiêu chí].",
                    "Statistics concerning [chủ đề chính] for [số] distinct entities are summarized in the table.",
                ],
                "example": "The table compares annual passenger throughput, fare revenue, and on-time performance across five regional rail systems.",
            },
            "overview": {
                "full": "Overall, [hàng dẫn đầu] recorded the highest volume/revenue, whereas [hàng ngoại lệ] stood out for [tiêu chí khác] despite lower scale.",
                "short": "Overall, [hàng cao nhất] vs [ngoại lệ giữa các cột].",
                "alt_frames": [
                    "It is evident from the table that larger networks generated higher revenue, though punctuality did not always correlate with passenger scale.",
                    "Overall, [hàng A] outperformed rivals on volume, while [hàng B] achieved superior efficiency metrics.",
                    "In general, substantial disparities existed across both total usage and service reliability indicators.",
                ],
                "example": "Overall, Network Alpha carried the largest passenger volume and revenue, whereas Network Delta achieved the strongest punctuality despite modest ridership.",
            },
            "body1": {
                "full": "Regarding scale, [hàng 1] ranked first with [số liệu cột 1] and [số liệu cột 2], outperforming [hàng 2] by [mức chênh].",
                "short": "Nhóm quy mô lớn nhất: [hàng 1] và [hàng 2] theo cột chính.",
                "alt_frames": [
                    "Examining the upper tier, [hàng 1] and [hàng 2] combined for the majority of ridership at [số 1] and [số 2] respectively.",
                    "In the top column ranking, [hàng 1] led comfortably ([số 1]), nearly doubling the figure for [hàng 3].",
                    "Turning to revenue and traffic, [hàng 1] headed every financial metric at [số 1], followed by [hàng 2] at [số 2].",
                ],
                "example": "Regarding passenger volume and ticket earnings, Network Alpha led with 48 million riders and $920 million, comfortably ahead of Network Beta.",
            },
            "body2": {
                "full": "Conversely, [hàng 4] and [hàng 5] posted smaller volumes ([số]), yet [hàng ngoại lệ] reached [tỷ lệ]% in [tiêu chí 3].",
                "short": "Nhóm thấp hơn & điểm tương phản giữa các cột.",
                "alt_frames": [
                    "A striking inverse pattern emerged in [cột 3], where smaller operators such as [hàng 4] scored [số]%, exceeding [hàng 1].",
                    "Meanwhile, [hàng 5] occupied the lowest position across [cột 1] and [cột 2] at just [số].",
                    "In contrast to ridership scale, reliability peaked in [hàng 4] ([số]%) while lagging in [hàng 2] ([số]%).",
                ],
                "example": "Conversely, although Network Delta served only 14 million passengers, it led all operators in punctuality at 96.4%, compared with Network Alpha's 87.1%.",
            },
        },
        [
            "Bí quyết viết Table: CHỌN lọc theo nhóm cao/thấp hoặc tương quan giữa 2 cột — không chép lại cả bảng.",
            "Luôn kiểm tra đơn vị từng cột (triệu, %, USD) để không ghép nhầm.",
        ],
        [
            {"term": "correlate with", "ipa": "/ˈkɒr.ə.leɪt/", "meaning_vi": "tương quan với", "usage": "did not strictly correlate with scale"},
            {"term": "inverse pattern", "ipa": "/ˈɪn.vɜːs ˈpæt.ən/", "meaning_vi": "xu hướng nghịch đảo", "usage": "an inverse relationship between volume and speed"},
        ],
    ),
    _make_task1_template(
        "t1_process", "Process Diagram", "IELTS Task 1: Process Diagram (Quy trình tuần tự)", "Task 1 — Biểu đồ Quy trình (Process)",
        "The diagram illustrates the stages involved in recycling waste glass bottles into reusable containers.",
        "Sơ đồ minh họa các giai đoạn tái chế chai thủy tinh bỏ đi thành sản phẩm chứa tái sử dụng.",
        ["illustrates", "depicts", "outlines"],
        "Nêu tổng số bước (stages), quy trình tuyến tính hay tuần hoàn, điểm bắt đầu và thành phẩm cuối cùng.",
        "Dùng câu bị động hiện tại đơn + từ chỉ trình tự (Initially, Subsequently) cho nửa đầu quy trình.",
        "Tiếp tục hoàn thiện các bước xử lý cuối cùng đến thành phẩm hoặc vòng lặp tái chế.",
        {
            "intro": {
                "full": "The flow diagram illustrates the sequential stages by which [nguyên liệu đầu vào] is processed/recycled into [thành phẩm].",
                "short": "The diagram outlines the multi-stage process of producing/recycling [đối tượng].",
                "alt_frames": [
                    "The diagram depicts the linear/cyclical procedure through which [đầu vào] undergoes treatment to become [thành phẩm].",
                    "How [nguyên liệu] is transformed step by step into [thành phẩm] is illustrated in the process diagram.",
                    "The visual outlines the [số]-step manufacturing/natural cycle governing [quá trình].",
                ],
                "example": "The diagram illustrates the sequential stages involved in converting discarded glass bottles into new reusable containers.",
            },
            "overview": {
                "full": "Overall, the process comprises [số] primary stages, beginning with [bước 1] and culminating in [thành phẩm cuối] (forming a closed loop).",
                "short": "Overall, quy trình gồm [X] bước, bắt đầu từ [đầu vào] đến [đầu ra].",
                "alt_frames": [
                    "In general, this cyclical sequence spans [số] distinct phases, starting from [bước đầu] before ending with [bước cuối] ready for redistribution.",
                    "Overall, the transformation requires [số] stages combining physical sorting, thermal melting, and precision molding.",
                    "From an overall standpoint, raw collection at the outset leads sequentially through cleaning and heating to finished packaging.",
                ],
                "example": "Overall, the closed-loop recycling sequence comprises six main stages, starting with post-consumer bottle collection and culminating in newly molded containers returning to retail.",
            },
            "body1": {
                "full": "Initially, [đối tượng] is collected/gathered and sorted by [tiêu chí]. Next/Subsequently, it is transported to [nơi] where [hành động bị động] occurs.",
                "short": "Bước 1 -> Bước 3 dùng câu bị động hiện tại đơn (is collected, are washed).",
                "alt_frames": [
                    "At the first stage, [nguyên liệu] is gathered from [nguồn] before being separated according to [phân loại].",
                    "The sequence commences when [nguyên liệu] undergoes washing under high pressure, after which it is crushed into [dạng trung gian].",
                    "In the initial half of the cycle, raw items are inspected, cleaned of impurities, and broken into fine fragments.",
                ],
                "example": "Initially, used glass bottles are deposited at collection points and transported to a cleaning facility, where they are washed with high-pressure water jets and sorted by color.",
            },
            "body2": {
                "full": "Following this, the crushed material is heated in a furnace at [nhiệt độ] until molten. Once melted, it is poured into molds and finally delivered to stores.",
                "short": "Giai đoạn nhiệt / tạo hình -> thành phẩm -> khép vòng.",
                "alt_frames": [
                    "At the subsequent thermal phase, the sorted glass is melted alongside additives before being blown into liquid molds to form new bottles.",
                    "Once shaped and cooled, the finished containers are filled, labeled, and dispatched to supermarkets, enabling the cycle to repeat.",
                    "In the final steps, precision molding turns molten material into standardized vessels ready for commercial reuse.",
                ],
                "example": "Following sorting, the crushed glass cullet is melted inside a high-temperature furnace and shaped in molds into new containers before being refilled and distributed for sale.",
            },
        },
        [
            "Chủ yếu dùng Hiện tại đơn thể BỊ ĐỘNG (is + V3/ed) cho quy trình nhân tạo.",
            "Dùng liên từ trình tự chuẩn: Initially, Following this, Once V3/ed, Subsequently, Finally.",
        ],
        [
            {"term": "culminate in", "ipa": "/ˈkʌl.mɪ.neɪt/", "meaning_vi": "đạt tới bước cuối là", "usage": "culminating in finished containers"},
            {"term": "sequentially", "ipa": "/sɪˈkwen.ʃəl.i/", "meaning_vi": "theo trình tự nối tiếp", "usage": "processed sequentially"},
        ],
    ),
    _make_task1_template(
        "t1_map", "Map", "IELTS Task 1: Map (So sánh biến đổi không gian)", "Task 1 — Bản đồ (Map)",
        "The maps illustrate transformations in Lakeside Town between 1995 and the present day.",
        "Hai bản đồ minh họa sự thay đổi của thị trấn Lakeside giữa năm 1995 và hiện tại.",
        ["illustrates", "depicts", "demonstrates"],
        "Nêu mức độ đô thị hóa tổng thể (mảng xanh/nông nghiệp nhường chỗ cho giao thông, nhà ở, dịch vụ).",
        "Mô tả thay đổi theo phương vị (to the north, along the river) + công trình mới xây/mở rộng.",
        "Trình bày khu vực giữ nguyên hoặc chuyển đổi công năng ở phần còn lại bản đồ.",
        {
            "intro": {
                "full": "The two maps compare the layout of [địa danh] in [năm 1] and [hiện tại / năm 2].",
                "short": "The maps illustrate major spatial developments in [địa danh].",
                "alt_frames": [
                    "The pair of maps depicts structural changes that occurred in [địa danh] between [năm 1] and [năm 2].",
                    "How [khu vực] was redeveloped from [năm 1] to [hiện tại] is shown in the two town plans.",
                    "The visual plans outline significant urban modifications across [địa danh] over a [số]-year period.",
                ],
                "example": "The maps compare the spatial layout of Lakeside Town in 1995 with its redeveloped structure at the present time.",
            },
            "overview": {
                "full": "Overall, [địa danh] underwent substantial modernization, with [khu tự nhiên cũ] largely replaced by [hạ tầng mới], while [đặc điểm tự nhiên giữ nguyên] remained intact.",
                "short": "Overall, [chủ đề] chuyển dịch từ nông thôn/tự nhiên sang hiện đại/đô thị hóa.",
                "alt_frames": [
                    "In general, the area transitioned from a quiet rural settlement into a commercialized hub featuring upgraded transport links.",
                    "Broadly speaking, the most dramatic transformation involved replacing open farmland in the [hướng] with residential and leisure facilities.",
                    "Overall, while [đặc điểm A] stayed untouched, the rest of the town became significantly more built-up and accessible.",
                ],
                "example": "Overall, Lakeside Town became noticeably more urbanized as northern woodland and farmland gave way to commercial buildings and transit links, whereas the central lake remained untouched.",
            },
            "body1": {
                "full": "In the northern/western section, the former [công trình cũ] was demolished to make way for [công trình mới]. Meanwhile, the road was widened.",
                "short": "Khu vực phía Bắc/Tây: dùng bị động quá khứ (was demolished, replaced, constructed).",
                "alt_frames": [
                    "Looking at the north of the town, farmland situated adjacent to [mốc] was cleared to construct a modern [tòa nhà mới].",
                    "A notable addition in the west was [công trình mới], built on the site previously occupied by [công trình cũ].",
                    "Running east-to-west, the original single track was converted into a dual carriageway to support heavier traffic.",
                ],
                "example": "To the north of the lake, dense woodland was cleared to construct a shopping complex and an adjacent parking facility, while the main road was extended eastward.",
            },
            "body2": {
                "full": "To the south/east, [công trình giữ nguyên] remained unchanged, whereas [công trình cũ] was converted into [công trình mới].",
                "short": "Khu vực phía Nam/Đông: giữ nguyên vs chuyển đổi công năng.",
                "alt_frames": [
                    "Turning to the southern riverbank, the historic [tòa nhà] was preserved, though nearby warehouses were repurposed into apartments.",
                    "By contrast, the southeastern corner experienced minimal alteration apart from a newly added pedestrian bridge.",
                    "Directly opposite the [mốc], old residential cottages were relocated to expand lakeside parkland.",
                ],
                "example": "To the south, the traditional town hall stayed unchanged, whereas abandoned riverside storage units were converted into waterfront cafes and a pedestrian promenade.",
            },
        },
        [
            "Thì QUÁ KHỨ ĐƠN BỊ ĐỘNG (was demolished / constructed / converted into) khi so sánh quá khứ với hiện tại.",
            "Luôn định vị theo la bàn (to the north of, in the northeastern corner, adjacent to).",
        ],
        [
            {"term": "give way to / make way for", "ipa": "/meɪk weɪ fɔːr/", "meaning_vi": "nhường chỗ cho công trình mới", "usage": "was cleared to make way for housing"},
            {"term": "repurpose (v)", "ipa": "/ˌriːˈpɜː.pəs/", "meaning_vi": "chuyển đổi công năng", "usage": "warehouses were repurposed into offices"},
        ],
    ),
    _make_task1_template(
        "t1_mixed", "Mixed Charts", "IELTS Task 1: Mixed Charts (Kết hợp 2 biểu đồ)", "Task 1 — Biểu đồ Kết hợp (Mixed)",
        "The pie chart shows global water usage by sector, while the table compares consumption per capita.",
        "Biểu đồ tròn thể hiện tỷ lệ dùng nước toàn cầu theo lĩnh vực, trong khi bảng so sánh mức tiêu thụ bình quân đầu người.",
        ["illustrates", "compares", "depicts"],
        "Tóm tắt điểm nổi bật của CẢ HAI biểu đồ trong cùng đoạn Overview.",
        "Phân tích số liệu chi tiết của Biểu đồ 1 rõ ràng.",
        "Phân tích Biểu đồ 2 và nêu mối liên hệ hoặc tương phản với Biểu đồ 1.",
        {
            "intro": {
                "full": "The [biểu đồ 1] illustrates [chủ đề 1], while the [biểu đồ 2] provides figures on [chủ đề 2].",
                "short": "Mở bài hai vế dùng 'while' hoặc 'whereas' tách bạch từng biểu đồ.",
                "alt_frames": [
                    "The two visuals present data on [chủ đề 1] in the [biểu đồ 1] alongside [chủ đề 2] in the accompanying [biểu đồ 2].",
                    "The [biểu đồ 1] breaks down [chủ đề 1], whereas the [biểu đồ 2] compares [chủ đề 2].",
                    "Comparative insights into [chủ đề 1] and [chủ đề 2] are depicted in the [biểu đồ 1] and [biểu đồ 2] respectively.",
                ],
                "example": "The pie chart illustrates the global distribution of freshwater demand by economic sector, while the table compares annual per-capita water consumption across four nations.",
            },
            "overview": {
                "full": "Overall, [nhóm dẫn đầu ở hình 1] accounted for the largest share in the first chart; meanwhile, [đặc điểm chính ở hình 2] stood out in the table/second visual.",
                "short": "Overall, 1 câu cho biểu đồ 1 + 1 câu cho biểu đồ 2.",
                "alt_frames": [
                    "In general, [hạng mục 1] dominated the first breakdown, whereas the second dataset revealed sharp disparities between [quốc gia/nhóm A] and [quốc gia/nhóm B].",
                    "From an overall perspective, [kết luận hình 1] and [kết luận hình 2] emerged as the defining patterns across the two sources.",
                    "Overall, while [biểu đồ 1] highlights sectoral concentration in [nhóm], [biểu đồ 2] underscores wide national differences.",
                ],
                "example": "Overall, agriculture consumed the overwhelming majority of global freshwater, while the table shows that average individual usage varied more than fivefold across the four surveyed countries.",
            },
            "body1": {
                "full": "Focusing first on the [biểu đồ 1], [hạng mục 1] absorbed [số liệu]%, far surpassing [hạng mục 2] ([số liệu]%) and [hạng mục 3] ([số liệu]%).",
                "short": "Phân tích trọn vẹn Biểu đồ 1 với số liệu nổi bật.",
                "alt_frames": [
                    "Turning to the [biểu đồ 1], nearly [phân số/tỷ lệ] of all resources went toward [hạng mục 1], leaving [phần còn lại]% divided between [2] and [3].",
                    "According to the [biểu đồ 1], [hạng mục 1] led comfortably at [số]%, more than double the combined share of the other sectors.",
                    "In the initial visual, [hạng mục 2] and [hạng mục 3] represented secondary shares of [số 2]% and [số 3]% respectively.",
                ],
                "example": "Focusing on the pie chart, agriculture absorbed 69% of worldwide water supply, outstripping industrial use (21%) and domestic households (10%) combined.",
            },
            "body2": {
                "full": "With regard to the [biểu đồ 2], [nước/nhóm A] registered the highest level at [số liệu], whereas [nước/nhóm D] consumed only [số liệu].",
                "short": "Phân tích Biểu đồ 2 + so sánh đối chiếu.",
                "alt_frames": [
                    "Looking at the accompanying [biểu đồ 2], per-person usage peaked in [nhóm A] ([số A]), contrasting sharply with [nhóm D] ([số D]).",
                    "In the second dataset, [nhóm B] and [nhóm C] occupied the middle range at [số B] and [số C] respectively.",
                    "Reflecting its heavy agricultural footprint, [nhóm A] recorded [số] in the table, five times higher than [nhóm D].",
                ],
                "example": "With respect to the table, Country A recorded an annual figure of 1,850 cubic meters per resident, over five times higher than Country D at 340 cubic meters.",
            },
        },
        [
            "Bố cục an toàn nhất: Thân bài 1 cho Hình 1, Thân bài 2 cho Hình 2.",
            "Overview BẮT BUỘC nhắc tới xu hướng lớn nhất của CẢ HAI hình.",
        ],
        [
            {"term": "accompanying (adj)", "ipa": "/əˈkʌm.pə.ni.ɪŋ/", "meaning_vi": "kèm theo bên cạnh", "usage": "shown in the accompanying table"},
            {"term": "fivefold (adv)", "ipa": "/ˈfaɪv.fəʊld/", "meaning_vi": "gấp năm lần", "usage": "varied fivefold across countries"},
        ],
    ),
    # --- 3 IELTS GENERAL TRAINING TASK 1 LETTERS ---
    _make_gt1_template(
        "gt1_formal", "Formal Letter (GT)", "IELTS GT Task 1: Formal Letter", "GT Task 1 — Thư Trang trọng (Formal Letter)",
        "You recently noticed recurring maintenance problems in your rented apartment. Write a letter to your landlord to explain the issues and request urgent repairs.",
        "Bạn gặp sự cố bảo trì lặp lại ở căn hộ thuê. Viết thư trang trọng cho chủ nhà giải thích vấn đề và yêu cầu sửa chữa gấp.",
        ["Dear Sir or Madam", "Dear Mr. Thompson"],
        {
            "full": "Dear Sir or Madam, I am writing to formally report/inquire about [vấn đề chính] that requires prompt attention.",
            "short": "Dear ..., I am writing to formally [mục đích thư].",
            "alt_frames": [
                "Dear Mr./Ms. [Họ], I am writing with reference to [vấn đề], which occurred recently and requires an official resolution.",
                "Dear Sir or Madam, please accept this letter as a formal request regarding [chủ đề].",
                "Dear [Tên người quản lý], I wish to draw your urgent attention to an unresolved issue concerning [chủ đề].",
            ],
            "example": "Dear Mr. Thompson, I am writing to formally report recurring heating and plumbing issues at Apartment 4B, which now require urgent repair.",
        },
        {
            "full": "Firstly, since [thời điểm], [mô tả vấn đề 1]. Furthermore, this situation has caused [hệ quả cụ thể đối với công việc/sinh hoạt].",
            "short": "Giải thích chi tiết ý 1 & tác động cụ thể (không viết tắt).",
            "alt_frames": [
                "The primary concern is that [sự cố 1], despite my earlier phone message on [ngày]. Consequently, [ảnh hưởng].",
                "Specifically, [hệ thống/dịch vụ] has failed to operate safely over the past fortnight, disrupting [sinh hoạt].",
                "To clarify the background, [vấn đề] emerged following [sự kiện], creating unnecessary inconvenience.",
            ],
            "example": "Specifically, the central boiler has shut down unexpectedly on four occasions since early November, leaving the apartment without hot water on freezing mornings.",
        },
        {
            "full": "Under the terms of our agreement / Accordingly, I would appreciate it if you could arrange [giải pháp] by [thời hạn].",
            "short": "Đề nghị hành động lịch sự bằng cấu trúc câu gián tiếp trang trọng.",
            "alt_frames": [
                "I would be grateful if a certified technician could inspect the system before [ngày] so further damage is avoided.",
                "In order to resolve this promptly, I kindly request either a full repair or a temporary replacement.",
                "Please let me know when a maintenance appointment can be scheduled this week.",
            ],
            "example": "Therefore, I would appreciate it if you could dispatch a qualified technician before Friday so the fault can be permanently resolved.",
        },
        {
            "full": "I look forward to your prompt confirmation. Yours faithfully / Yours sincerely, [Họ và tên]",
            "short": "Chờ phản hồi + Yours faithfully / Yours sincerely.",
            "alt_frames": [
                "Thank you in advance for your cooperation. Yours sincerely, [Full Name]",
                "I await your early reply regarding the repair schedule. Yours faithfully, [Full Name]",
                "Should you require further details, please contact me by phone. Yours sincerely, [Full Name]",
            ],
            "example": "I look forward to receiving your prompt confirmation regarding the inspection time. Yours sincerely, Minh Nguyen",
        },
        [
            "Formal letter tuyệt đối tránh từ viết tắt (don't -> do not, can't -> cannot).",
            "Phải giải quyết hết cả 3 gạch đầu dòng đề bài trong 2 đoạn thân bài.",
        ],
        [
            {"term": "draw your attention to", "ipa": "/drɔː/", "meaning_vi": "lưu ý quý vị về việc", "usage": "draw your urgent attention to"},
            {"term": "at your earliest convenience", "ipa": "/kənˈviː.ni.əns/", "meaning_vi": "sớm nhất khi thuận tiện", "usage": "reply at your earliest convenience"},
        ],
    ),
    _make_gt1_template(
        "gt1_semi_formal", "Semi-Formal Letter (GT)", "IELTS GT Task 1: Semi-Formal Letter", "GT Task 1 — Thư Bán trang trọng (Semi-Formal)",
        "You have been invited to speak at your former college's career workshop. Write a letter to the event coordinator explaining your topic and equipment needs.",
        "Bạn được mời nói chuyện tại hội thảo nghề nghiệp ở trường cũ. Viết thư cho điều phối viên nêu chủ đề và yêu cầu thiết bị.",
        ["Dear Ms. Carter", "Dear Daniel"],
        {
            "full": "Dear [Tên/Họ], Thank you for your kind message regarding [sự kiện/lý do]. I am writing to share [mục đích chính].",
            "short": "Dear ..., Thank you / I am writing to confirm [mục đích].",
            "alt_frames": [
                "Dear [Tên], It was wonderful to hear from you about [sự kiện], and I would be delighted to assist.",
                "Dear Mr./Ms. [Họ], I am writing in reply to your invitation concerning [chủ đề].",
                "Dear [Tên], Following our brief chat last week, I wanted to confirm the details for [kế hoạch].",
            ],
            "example": "Dear Ms. Carter, Thank you warmly for inviting me to speak at next month's Alumni Career Workshop; I am writing to confirm my topic and practical requirements.",
        },
        {
            "full": "For the session itself, I plan to focus on [chủ đề chính], highlighting [điểm hữu ích cho người nghe].",
            "short": "Trả lời gạch đầu dòng 1 & 2 bằng giọng văn lịch sự nhưng tự nhiên.",
            "alt_frames": [
                "Regarding the presentation outline, I thought students might appreciate real case studies covering [khía cạnh].",
                "During the talk, I will walk attendees through [nội dung] based on my recent work experience.",
                "My proposed theme explores [chủ đề], followed by an interactive ten-minute Q&A.",
            ],
            "example": "For the twenty-minute talk, I intend to cover practical portfolio strategies for graduates entering digital engineering, alongside common interview pitfalls.",
        },
        {
            "full": "As for technical arrangements, could you let me know whether [thiết bị/yêu cầu] will be available in the room?",
            "short": "Nêu câu hỏi / đề nghị hỗ trợ ở ý thứ 3.",
            "alt_frames": [
                "If possible, having access to a wireless projector and microphone would make the demonstration much smoother.",
                "Would it also be convenient for me to arrive thirty minutes early to test my slides?",
                "Please feel free to adjust the schedule if you prefer a shorter interactive workshop.",
            ],
            "example": "Regarding room setup, could you let me know if an HDMI projector and handheld microphone will be available on site?",
        },
        {
            "full": "Looking forward to seeing you on the day. Kind regards, [Tên của bạn]",
            "short": "Kết lịch sự vừa phải: Kind regards / Warm regards.",
            "alt_frames": [
                "Thanks again for organizing this great initiative. Best regards, [Tên]",
                "Please let me know if any extra handouts are needed. Warm regards, [Tên]",
                "I look forward to meeting everyone next month. Kind regards, [Tên]",
            ],
            "example": "I look forward to seeing you and the graduating class next month. Kind regards, Lan Tran",
        },
        [
            "Semi-formal dùng với đồng nghiệp, hàng xóm, thầy cô quen biết: lịch sự nhưng ấm áp, được dùng ít viết tắt tự nhiên.",
            "Ký tên phù hợp: Kind regards / Warm regards / Best regards.",
        ],
        [
            {"term": "delighted to (V)", "ipa": "/dɪˈlaɪ.tɪd/", "meaning_vi": "rất vui lòng được", "usage": "delighted to contribute to the workshop"},
            {"term": "on site", "ipa": "/ɒn saɪt/", "meaning_vi": "tại địa điểm tổ chức", "usage": "available on site"},
        ],
    ),
    _make_gt1_template(
        "gt1_informal", "Informal Letter (GT)", "IELTS GT Task 1: Informal Letter", "GT Task 1 — Thư Thân mật (Informal Letter)",
        "A close friend is visiting your hometown for a long weekend while you are away on a work trip. Write a letter suggesting places to visit and practical tips.",
        "Bạn thân ghé thăm thành phố bạn dịp cuối tuần dài đúng lúc bạn đi công tác. Viết thư gợi ý điểm tham quan và lưu ý hữu ích.",
        ["Hi Alex", "Dear Mai"],
        {
            "full": "Hi [Tên bạn], I was thrilled to hear you're finally coming to [địa điểm], even though I'm gutted I'll be away for work!",
            "short": "Hi [Tên], Sorry I'll miss you — here's a quick guide for your weekend.",
            "alt_frames": [
                "Hey [Tên], Thanks for your message! What great news about your trip to [thành phố] this weekend.",
                "Dear [Tên], I'm so excited you're visiting [nơi] at last — it's such a shame our schedules clashed!",
                "Hi [Tên], Hope you're doing well! I wanted to drop you a quick note before your flight.",
            ],
            "example": "Hi Alex, It's brilliant news that you're visiting Da Nang this weekend, even though I'm genuinely sorry my work trip means I won't be around in person!",
        },
        {
            "full": "You definitely shouldn't miss [địa điểm 1] in the morning — it's one of my favorite spots because [lý do thân mật].",
            "short": "Gợi ý chỗ đi chơi + cảm xúc tự nhiên (dùng từ viết tắt thoải mái).",
            "alt_frames": [
                "If the weather holds up, grab a coffee near [khu vực] and stroll along [địa danh] around sunset.",
                "Since you love great food, head straight to [chợ/quán ăn] — you have to try [món] while you're there.",
                "I've asked my cousin [tên] to leave a spare key with the concierge so check-in is super easy.",
            ],
            "example": "Since you love coastal views, you shouldn't miss walking along the peninsula road early on Saturday morning before heading to the street food quarter for lunch.",
        },
        {
            "full": "One quick tip: make sure you [lưu ý thực tế] because [lý do], and feel free to call my friend [tên] if you get stuck.",
            "short": "Mẹo nhỏ hữu ích + lời mời gặp lại.",
            "alt_frames": [
                "Just a heads-up about transport: download [ứng dụng/mẹo] ahead of time so getting around stays cheap and painless.",
                "Don't forget to pack a light rain jacket since evening showers can pop up unexpectedly.",
                "Drop me a photo when you get there, and let's catch up over dinner as soon as I'm back!",
            ],
            "example": "Just a quick heads-up: carry a bit of cash for night market stalls and book your museum ticket online so you won't wait in line.",
        },
        {
            "full": "Have an amazing time and text me once you land! Best wishes / Catch up soon, [Tên]",
            "short": "Chúc vui vẻ + Best / Catch up soon.",
            "alt_frames": [
                "Enjoy every minute of the trip! Talk soon, [Tên]",
                "Can't wait to hear all about it when I'm back. Warmly, [Tên]",
                "Have a blast this weekend! All the best, [Tên]",
            ],
            "example": "Have a fantastic time exploring, and text me once you land safely! Catch up soon, Khoa",
        },
        [
            "Informal letter BẮT BUỘC tự nhiên như viết cho bạn thân (dùng contractions: I'm, won't, shouldn't).",
            "Không dùng mẫu câu quá cứng như 'Under the terms of our agreement' trong thư bạn bè.",
        ],
        [
            {"term": "just a heads-up", "ipa": "/hedz ʌp/", "meaning_vi": "nhắc nhẹ một chút là", "usage": "Just a quick heads-up about local buses"},
            {"term": "catch up", "ipa": "/kætʃ ʌp/", "meaning_vi": "gặp gỡ trò chuyện lại", "usage": "Let's catch up properly next week"},
        ],
    ),
    # --- 7 IELTS TASK 2 ---
    _make_task2_template(
        "t2_opinion", "Opinion (Agree/Disagree)", "IELTS Task 2: Agree or Disagree", "Task 2 — Quan điểm (Agree/Disagree)",
        "Some people believe public libraries should be replaced by digital platforms. To what extent do you agree or disagree?",
        "Một số người tin rằng thư viện công cộng nên được thay thế bằng nền tảng số. Bạn đồng ý hay không đồng ý ở mức độ nào?",
        "Nêu rõ mức độ đồng ý hay không đồng ý ngay ở Mở bài và giữ xuyên suốt đến Kết bài.",
        ["I largely agree that hybrid access remains indispensable", "this essay contends that physical community hubs cannot be fully replaced"],
        ["agree", "disagree", "contend", "argue", "believe", "vital", "essential", "replaced", "preserve", "support"],
        ["First and foremost", "To begin with", "One compelling reason"],
        ["Nevertheless", "Equally important", "Furthermore"],
        {
            "intro": {
                "full": "In recent decades, [chủ đề chung] has sparked debate over whether [quan điểm A]. While [nhượng bộ ngắn], I firmly agree/disagree that [luận điểm của bạn].",
                "short": "Paraphrase đề + Nêu rõ 'I strongly agree/disagree because [lý do]'.",
                "alt_frames": [
                    "With the rapid expansion of [xu hướng], many argue that [quan điểm đề]. Personally, I believe [quan điểm] because [lý do 1] and [lý do 2].",
                    "Whether [chủ đề] represents progress or a setback remains contested. This essay contends that [luận điểm chính].",
                    "Although [quan điểm đối lập] holds certain appeal, I am convinced that [lập trường rõ ràng] delivers stronger long-term outcomes.",
                ],
                "example": "As digital archives expand rapidly, some argue that brick-and-mortar libraries have become obsolete. Although online tools improve convenience, I strongly disagree that physical libraries should be abolished, as they remain vital for equitable access and focused civic learning.",
            },
            "body1": {
                "subtitle_vi": "Lý do 1 ủng hộ lập trường chính + giải thích cơ chế & ví dụ",
                "full": "First and foremost, [ý chính 1] plays an irreplaceable role in [lĩnh vực]. Specifically, [giải thích cơ chế]. For instance, [ví dụ thực tế].",
                "short": "Topic sentence 1 -> Giải thích nguyên nhân/hệ quả -> Ví dụ cụ thể.",
                "alt_frames": [
                    "The primary reason supporting this stance is that [ý chính 1], which enables [nhóm đối tượng] to [lợi ích].",
                    "To begin with, [chủ thể] ensures [giá trị cốt lõi]. Without such access, [hệ quả tiêu cực nếu thiếu].",
                    "A compelling argument in favor of [lập trường] lies in [ý chính 1]; as a result, [kết quả rõ ràng].",
                ],
                "example": "First and foremost, physical libraries safeguard equitable educational opportunity across income groups. Many low-income students lack reliable broadband or quiet rooms at home, so free study desks and printed reference materials remain indispensable.",
            },
            "body2": {
                "subtitle_vi": "Lý do 2 (hoặc phản bác quan điểm đối lập để củng cố lập trường)",
                "full": "Furthermore, [ý chính 2] / Admittedly, proponents of [ý ngược lại] cite [lý do], yet [phản biện chặt chẽ].",
                "short": "Mở rộng ý thứ 2 hoặc thừa nhận điểm đúng của vế ngược rồi phản biện lại.",
                "alt_frames": [
                    "Beyond immediate utility, [ý chính 2] strengthens [giá trị dài hạn], as illustrated when [ví dụ].",
                    "While digital proponents rightly note [lợi ích phụ], over-reliance on screens alone often undermines [mặt quan trọng khác].",
                    "Equally important, integrating [giải pháp dung hòa] proves far more constructive than total replacement.",
                ],
                "example": "Admittedly, digital platforms allow instant search across millions of titles, yet screen-based reading frequently invites distraction and leaves elderly citizens marginalized. Pairing e-lending with physical community spaces delivers both reach and depth.",
            },
            "conc": {
                "full": "In conclusion, although [nhắc ngắn yếu tố phụ], I firmly believe that [khẳng định lại quan điểm bằng từ vựng mới].",
                "short": "In conclusion, [tóm tắt 2 lý do chính] + [chốt lại quan điểm].",
                "alt_frames": [
                    "To sum up, preserving [giá trị chính] alongside selective technology outweighs any short-term cost savings from closure.",
                    "Taken together, [ý 1] and [ý 2] demonstrate why I remain convinced that [luận điểm].",
                    "Ultimately, societies should modernize rather than dismantle [đối tượng], ensuring progress serves every citizen.",
                ],
                "example": "In conclusion, while online repositories enhance everyday convenience, physical public libraries cannot be replaced because they anchor equal access and deeper community learning.",
            },
        },
        [
            "Đoạn Mở bài & Kết bài phải thể hiện CÙNG MỘT lập trường xuyên suốt.",
            "Nếu chọn 'partly agree', dành Body 1 cho phần đồng ý và Body 2 cho giới hạn/phản đối.",
        ],
        [
            {"term": "indispensable (adj)", "ipa": "/ˌɪn.dɪˈspen.sə.bəl/", "meaning_vi": "không thể thay thế", "usage": "remains indispensable for learners"},
            {"term": "equitable access", "ipa": "/ˈek.wɪ.tə.bəl/", "meaning_vi": "quyền tiếp cận công bằng", "usage": "safeguard equitable access"},
        ],
    ),
    _make_task2_template(
        "t2_discussion", "Discuss Both Views + Opinion", "IELTS Task 2: Discuss Both Views & Opinion", "Task 2 — Thảo luận 2 quan điểm + Ý kiến cá nhân",
        "Some people believe that public libraries should focus on printed books, while others think they should prioritise digital resources. Discuss both views and give your own opinion.",
        "Một số người cho rằng thư viện công cộng nên tập trung vào sách in, trong khi những người khác cho rằng nên ưu tiên tài nguyên số. Thảo luận cả hai quan điểm và nêu ý kiến của bạn.",
        "Tóm tắt cả 2 luồng quan điểm VÀ nêu rõ bạn nghiêng về phía nào ngay ở Mở bài.",
        ["both printed collections and digital access carry clear merits, yet a balanced hybrid model serves readers best", "while both perspectives hold merit, I lean toward prioritizing digital reach alongside core print holdings"],
        ["both", "view", "however", "whereas", "while", "opinion", "believe", "balance", "important", "hybrid", "printed", "digital"],
        ["On the one hand", "Proponents of the first view argue"],
        ["On the other hand", "Conversely", "In contrast"],
        {
            "intro": {
                "full": "Some individuals claim that [view 1], while others argue that [view 2 + V-ing]. Although both views offer merits, I agree more with the [former / latter] perspective.",
                "short": "While some favor [view 1] and others prefer [view 2], I contend that [ý kiến cá nhân].",
                "alt_frames": [
                    "Opinion is divided on whether [chủ đề] should emphasize [hướng A] or prioritize [hướng B]. This essay examines both sides before arguing that [lập trường của bạn].",
                    "While proponents of [view 1] highlight [điểm mạnh 1], advocates of [view 2] emphasize [điểm mạnh 2]; personally, I believe [quan điểm].",
                    "In contemporary debate, views diverge between investing in [A] and expanding [B]. Despite valid points on each side, [lập trường] offers clearer long-term value.",
                ],
                "example": "Some individuals claim that public libraries should prioritize printed books, while others argue that expanding digital resources is more practical. Although both approaches offer clear merits, I believe integrating modern digital tools while preserving core print access serves communities best.",
            },
            "body1": {
                "subtitle_vi": "View 1 — Phân tích khách quan quan điểm thứ nhất (chỉ giải thích lý do của họ)",
                "full": "On the one hand, there are several reasons that explain why [paraphrase view 1]. It is true that [idea cho view 1] [giải thích chi tiết idea]. As a result, it is understandable why [kết nối lại với đề bài].",
                "short": "On the one hand, [view 1] xuất phát từ [lý do + giải thích + kết quả].",
                "alt_frames": [
                    "On the one hand, supporters of [view 1] contend that [lý do chính]. For instance, [ví dụ cụ thể], thereby reinforcing [lợi ích].",
                    "Proponents of the former perspective emphasize [khía cạnh 1], arguing that [cơ chế]. This explains why [nhóm đối tượng] continues to value it.",
                    "Those advocating [view 1] point out that [lợi ích 1] and [lợi ích 2], ensuring access remains independent of costly hardware.",
                ],
                "example": "On the one hand, there are compelling reasons why traditionalists value printed collections. Physical books require no personal devices or subscriptions, allowing children and seniors to read without screen fatigue or technical barriers. Consequently, maintaining paper shelves protects inclusive offline learning.",
            },
            "body2": {
                "subtitle_vi": "View 2 — Phân tích quan điểm bạn đồng ý hơn + lý giải thuyết phục",
                "full": "On the other hand, others think that [paraphrase view 2]. [idea cho view 2] [giải thích chi tiết idea + lý do bạn ủng hộ hướng này].",
                "short": "On the other hand, [view 2] + [giải thích chi tiết] + [vì sao quan điểm này thuyết phục hơn].",
                "alt_frames": [
                    "On the other hand, advocates of [view 2] argue — convincingly in my view — that [lý do mạnh]. In practice, [ví dụ], which boosts reach dramatically.",
                    "Conversely, prioritizing [view 2] addresses modern demands because [nguyên nhân]. Therefore, I align more closely with expanding this capability.",
                    "Turning to the opposing argument, [view 2] unlocks [lợi ích quy mô], enabling remote study across rural districts at lower marginal cost.",
                ],
                "example": "On the other hand, proponents of digital libraries emphasize instant searchability and remote access, which I find especially persuasive today. E-books, audio tracks, and searchable databases let students study anytime from home while allowing institutions to update materials without heavy storage expansion.",
            },
            "conc": {
                "full": "In conclusion, although [tóm tắt body 1], I still believe that [nêu lại quan điểm cá nhân + tóm tắt body 2].",
                "short": "In conclusion, despite [ý body 1], I maintain that [quan điểm + lý do body 2].",
                "alt_frames": [
                    "In summary, while [view 1] safeguards [giá trị 1], prioritizing [view 2] alongside essential print stock delivers broader social impact.",
                    "To conclude, both [hướng 1] and [hướng 2] fulfill genuine learner needs, yet I remain convinced that [lập trường cá nhân] should guide future investment.",
                    "All things considered, recognizing [lợi ích 1] does not diminish the case for [lập trường cá nhân] in an increasingly connected world.",
                ],
                "example": "In conclusion, although printed books remain valuable for distraction-free local reading, I still believe libraries should prioritize adaptable digital platforms supported by targeted physical collections.",
            },
        },
        [
            "Sách in: tiếp cận không cần thiết bị, đọc sâu, không mỏi mắt.",
            "Tài nguyên số: tìm kiếm tức thì, truy cập từ xa, cập nhật nhanh chi phí thấp.",
            "Nhất thiết đưa 'give your own opinion' rõ ràng ở Mở bài, Thân bài và Kết bài.",
        ],
        [
            {"term": "screen fatigue", "ipa": "/skriːn fəˈtiːɡ/", "meaning_vi": "mỏi mắt do nhìn màn hình", "usage": "free from screen fatigue"},
            {"term": "marginal cost", "ipa": "/ˈmɑː.dʒɪ.nəl kɒst/", "meaning_vi": "chi phí biên cho mỗi người dùng thêm", "usage": "lower marginal distribution cost"},
        ],
    ),
    _make_task2_template(
        "t2_problem_solution", "Problem & Solution", "IELTS Task 2: Problems & Solutions", "Task 2 — Vấn đề & Giải pháp (Problems & Solutions)",
        "Urban traffic congestion continues to worsen in major cities. What problems does this cause, and how can governments solve it?",
        "Ùn tắc giao thông đô thị ngày càng nghiêm trọng. Điều này gây ra những vấn đề gì và chính phủ có thể giải quyết ra sao?",
        "Xác nhận hậu quả cốt lõi của vấn đề và định hướng giải pháp khả thi ngay câu Thesis.",
        ["severe gridlock undermines productivity and public health, yet coordinated transit reforms offer viable remedies", "addressing these economic and environmental burdens requires combined policy and infrastructure measures"],
        ["problem", "solution", "remedy", "measure", "policy", "solve", "address", "tackle", "reduce", "congestion"],
        ["To begin with", "One major consequence stems from", "First and foremost"],
        ["To mitigate this challenge", "Another vital solution", "Furthermore"],
        {
            "intro": {
                "full": "In major metropolitan centers, [vấn đề đề bài] has escalated sharply. This trend creates [hệ quả tóm tắt], yet targeted measures such as [hướng giải pháp] can effectively mitigate the situation.",
                "short": "Paraphrase vấn đề + Thesis nêu cặp Problems + Solutions.",
                "alt_frames": [
                    "Rapid urban growth has intensified [vấn đề], posing serious challenges for residents; fortunately, practical policies can alleviate these pressures.",
                    "While [vấn đề] generates significant disruption, decisive public-sector intervention offers realistic pathways forward.",
                    "This essay examines the primary harms caused by [vấn đề] before outlining workable remedies for policymakers.",
                ],
                "example": "Severe traffic gridlock has become an everyday reality in fast-growing cities. Beyond delaying commuters and elevating pollution, this issue strains urban economies, though investments in mass transit and smart pricing can meaningfully relieve pressure.",
            },
            "body1": {
                "subtitle_vi": "Thân bài 1 — Phân tích 2 hệ quả/vấn đề chính (nối chặt nhân quả)",
                "full": "Regarding the resulting problems, the foremost burden is [vấn đề 1], as [giải thích cơ chế]. Additionally, [vấn đề 2] worsens when [nguyên nhân trực tiếp].",
                "short": "Problem 1 (Kinh tế/Hạ tầng) -> Giải thích -> Problem 2 (Môi trường/Sức khỏe).",
                "alt_frames": [
                    "Chief among the drawbacks is wasted human productivity, because daily delays prevent workers from [hoạt động]. Equally concerning is [hệ quả 2].",
                    "Firstly, [vấn đề] directly harms [nhóm] through [cơ chế]. Worse still, [tác động dây chuyền].",
                    "The societal cost manifests in two ways: reduced efficiency in [lĩnh vực] and heightened exposure to [rủi ro].",
                ],
                "example": "Regarding the most acute problems, prolonged commuting hours drain economic productivity as freight and workers stall on arterial roads. Simultaneously, idling engines release concentrated particulate emissions that raise respiratory illness rates across dense neighborhoods.",
            },
            "body2": {
                "subtitle_vi": "Thân bài 2 — Giải pháp thực tế tương ứng với các vấn đề vừa nêu",
                "full": "To address these difficulties, authorities should prioritize [giải pháp 1], which encourages citizens to [hành vi mới]. Complementing this, [giải pháp 2] ensures [hiệu quả bền vững].",
                "short": "Solution 1 (Giải quyết Problem 1) + Solution 2 (Tính khả thi dài hạn).",
                "alt_frames": [
                    "Turning to workable remedies, upgrading reliable public rail reduces reliance on private cars, while [chính sách phụ] funds cleaner corridors.",
                    "Governments can counter these harms by pairing infrastructure expansion with targeted incentives such as [biện pháp].",
                    "A balanced response combines immediate regulation ([biện pháp 1]) with long-term urban redesign ([biện pháp 2]).",
                ],
                "example": "To tackle both productivity loss and emissions, municipal authorities should expand punctual electric metro lines paired with peak-hour congestion charges. Revenue collected from private motorists can directly subsidize affordable transit passes for daily commuters.",
            },
            "conc": {
                "full": "In conclusion, although [vấn đề] hampers [khía cạnh], combining [giải pháp 1] and [giải pháp 2] offers a sustainable resolution.",
                "short": "Tóm tắt Problem chính + khẳng định sự khả thi của Solutions.",
                "alt_frames": [
                    "To sum up, while unchecked [vấn đề] imposes heavy social costs, sustained policy action can restore livability and efficiency.",
                    "Taken together, tackling [vấn đề] demands coordinated transit investment alongside fair demand management.",
                    "Ultimately, solving [vấn đề] rests on long-term commitment rather than isolated short-term fixes.",
                ],
                "example": "In conclusion, although urban congestion erodes economic efficiency and air quality, coordinated investment in public transit and congestion pricing provides an achievable long-term remedy.",
            },
        },
        [
            "Chú ý phân biệt đề 'Problems & Solutions' (Hậu quả & Giải pháp) với 'Causes & Solutions' (Nguyên nhân & Giải pháp).",
            "Giải pháp ở Thân bài 2 cần ăn khớp logic với vấn đề nêu ở Thân bài 1.",
        ],
        [
            {"term": "mitigate (v)", "ipa": "/ˈmɪt.ɪ.ɡeɪt/", "meaning_vi": "giảm nhẹ mức độ nghiêm trọng", "usage": "mitigate urban air pollution"},
            {"term": "arterial roads", "ipa": "/ɑːˈtɪə.ri.əl/", "meaning_vi": "trục đường huyết mạch", "usage": "stalled on arterial roads"},
        ],
    ),
    _make_task2_template(
        "t2_causes_effects", "Causes & Effects", "IELTS Task 2: Causes & Effects", "Task 2 — Nguyên nhân & Hệ quả (Causes & Effects)",
        "More young people are leaving rural areas to settle in large cities. What are the primary causes of this migration, and what effects does it have on society?",
        "Ngày càng nhiều người trẻ rời vùng nông thôn tới các thành phố lớn. Đâu là nguyên nhân chính và tác động lên xã hội?",
        "Nêu rõ nguyên nhân cốt lõi và tác động chính (tích cực/tiêu cực hoặc hai chiều) ngay Mở bài.",
        ["limited rural employment drives youth migration, creating labor shortages in villages alongside urban housing strain", "economic pull factors explain cityward movement while generating mixed consequences for both regions"],
        ["cause", "effect", "impact", "consequence", "migration", "factor", "lead to", "result in", "rural", "urban"],
        ["Primarily", "First and foremost", "One fundamental driver"],
        ["Consequently", "Turning to its effects", "As a result"],
        {
            "intro": {
                "full": "In many nations, an increasing share of [nhóm đối tượng] is choosing [xu hướng đề bài]. This shift largely stems from [nguyên nhân tóm tắt] and brings about [hệ quả chính].",
                "short": "Bối cảnh thay đổi + Thesis trả lời cả Causes và Effects.",
                "alt_frames": [
                    "Demographic patterns have shifted toward [xu hướng], driven primarily by [nguyên nhân] with far-reaching effects on [xã hội].",
                    "Why [hiện tượng] is accelerating—and how it reshapes [cộng đồng]—warrants careful analysis.",
                    "A combination of [yếu tố đẩy] and [yếu tố hút] underlies [xu hướng], yielding profound societal consequences.",
                ],
                "example": "Across developing and developed economies alike, young adults are increasingly relocating from countryside towns to major metropolises. This demographic shift stems mainly from asymmetric job opportunities and results in strained urban services alongside aging rural communities.",
            },
            "body1": {
                "subtitle_vi": "Thân bài 1 — Phân tích 2 Nguyên nhân gốc rễ (Causes)",
                "full": "Two core factors account for this trend. First, [nguyên nhân 1] compels [đối tượng] to [hành động]. Second, [nguyên nhân 2] further attracts them toward [lựa chọn].",
                "short": "Cause 1 (Yếu tố đẩy / Push factor) + Cause 2 (Yếu tố hút / Pull factor).",
                "alt_frames": [
                    "The primary catalyst behind this movement is [nguyên nhân 1]; without viable careers locally, graduates have little choice.",
                    "Equally influential is [nguyên nhân 2], as urban centers concentrate higher education and diverse career ladders.",
                    "From an economic standpoint, [nguyên nhân] motivates relocation by offering stronger upward mobility.",
                ],
                "example": "Two primary drivers explain this migration. First, rural economies often rely on seasonal agriculture with stagnant wages, pushing ambitious graduates outward. Second, major cities concentrate universities, specialized employers, and modern amenities, creating a powerful magnet for career growth.",
            },
            "body2": {
                "subtitle_vi": "Thân bài 2 — Phân tích các Tác động/Hệ quả rõ rệt (Effects)",
                "full": "This shift produces substantial consequences for both contexts. On one hand, [tác động A lên đối tượng/khu vực 1]. Conversely, [tác động B lên khu vực 2].",
                "short": "Effect 1 (lên nơi đi / cá nhân) + Effect 2 (lên nơi đến / xã hội).",
                "alt_frames": [
                    "Regarding its broader effects, cities experience acute demand for housing and healthcare, while countryside towns lose essential human capital.",
                    "Although migrants often improve personal earnings, widening regional inequality undermines community cohesion back home.",
                    "Consequently, municipalities must cope with overcrowded infrastructure while rural schools and clinics struggle to stay viable.",
                ],
                "example": "Consequently, rapid relocation reshapes both ends of the map. Rural towns face shrinking tax bases and workforce shortages needed to care for elderly residents, whereas host cities grapple with soaring rents and overcrowded public transit.",
            },
            "conc": {
                "full": "In conclusion, [hiện tượng] is primarily propelled by [nguyên nhân], resulting in [hệ quả] across the wider community.",
                "short": "Khái quát lại cặp Causes + Effects bằng từ vựng khác.",
                "alt_frames": [
                    "To conclude, unequal regional opportunity fuels migration, producing both economic vitality in cities and strain on rural viability.",
                    "Ultimately, understanding how [nguyên nhân] generates [hệ quả] highlights the need for balanced regional development.",
                    "All in all, demographic shifts driven by [nguyên nhân] inevitably alter the social fabric of both communities.",
                ],
                "example": "In conclusion, youth migration is mainly driven by disparities in employment and education, generating demographic aging in rural areas and acute infrastructure pressure in metropolitan hubs.",
            },
        },
        [
            "KHÔNG tự biến đề 'Causes & Effects' thành bài 'Solutions' (đề không hỏi giải pháp).",
            "Phân tách mạch lạc Thân bài 1 = Causes, Thân bài 2 = Effects.",
        ],
        [
            {"term": "asymmetric (adj)", "ipa": "/ˌeɪ.sɪˈmet.rɪk/", "meaning_vi": "mất cân đối, không đều", "usage": "asymmetric economic development"},
            {"term": "grapple with", "ipa": "/ˈɡræp.əl/", "meaning_vi": "vật lộn giải quyết", "usage": "grapple with housing affordability"},
        ],
    ),
    _make_task2_template(
        "t2_adv_disadv", "Advantages & Disadvantages", "IELTS Task 2: Advantages vs Disadvantages", "Task 2 — Ưu điểm & Nhược điểm (Outweigh)",
        "Remote working has become widespread globally. Do the advantages outweigh the disadvantages?",
        "Làm việc từ xa đã trở nên phổ biến trên toàn cầu. Những lợi ích có vượt trội hơn nhược điểm không?",
        "Nêu cả mặt lợi và mặt hại, đồng thời khẳng định bên nào nặng ký hơn (outweigh).",
        ["the long-term flexibility benefits outweigh isolated drawbacks when managed responsibly", "although remote collaboration poses hurdles, its productivity gains are greater"],
        ["advantage", "disadvantage", "outweigh", "benefit", "drawback", "merit", "greater", "productive"],
        ["On the one hand", "First and foremost", "One major advantage"],
        ["On the other hand", "However", "Nevertheless"],
        {
            "intro": {
                "full": "In recent years, [xu hướng] has transformed modern life. Although this shift introduces certain drawbacks such as [nhược điểm nhỏ], I contend that its advantages regarding [lợi ích] clearly outweigh them.",
                "short": "Paraphrase xu hướng + trả lời rõ bên nào lớn hơn (outweigh).",
                "alt_frames": [
                    "The widespread adoption of [xu hướng] carries both benefits and risks; nevertheless, the positive impacts prove substantially greater.",
                    "While critics raise valid concerns about [nhược điểm], this essay argues that [ưu điểm] outweighs those limitations.",
                    "Whether [xu hướng] brings net gains depends on management, yet overall advantages decisively surpass drawbacks.",
                ],
                "example": "Remote work has moved from a rare perk to a mainstream practice worldwide. Although distributed teams face challenges around isolation and coordination, I contend that flexibility and time savings clearly outweigh these drawbacks.",
            },
            "body1": {
                "subtitle_vi": "Thân bài 1 — Phân tích vế ÍT nặng ký hơn trước (vd: Disadvantages — nhượng bộ)",
                "full": "Admittedly, [hướng ít trọng số hơn] carries notable limitations. Chiefly, [nhược điểm 1], while [nhược điểm 2]. However, these risks can often be contained.",
                "short": "Nêu khía cạnh yếu hơn trước -> thừa nhận hợp lý -> chuyển cầu cho Thân bài 2.",
                "alt_frames": [
                    "On the negative side, [xu hướng] may foster [hệ quả] because [cơ chế]. Nevertheless, structured guidelines limit this risk.",
                    "Turning first to the drawbacks, [nhược điểm 1] can slow [quy trình] when communication lacks clarity.",
                    "Critics legitimately point to [nhược điểm]; yet in practice, these hurdles primarily affect poorly structured organizations.",
                ],
                "example": "Admittedly, working solely from home presents legitimate drawbacks. New hires may receive slower informal mentoring, and blurred boundaries between domestic space and office hours can elevate burnout if teams lack clear schedules.",
            },
            "body2": {
                "subtitle_vi": "Thân bài 2 — Phân tích vế VƯỢT TRỘI HƠN (Advantages — sâu sắc & trọng tâm hơn)",
                "full": "Nevertheless, the overriding advantages far surpass those concerns. Above all, [ưu điểm 1] directly elevates [lợi ích lớn]. Furthermore, [ưu điểm 2] extends opportunities across wider groups.",
                "short": "Nêu lý do vì sao Advantage lớn hơn hẳn Disadvantage (giải thích sâu hơn Body 1).",
                "alt_frames": [
                    "Conversely, the decisive merits of [xu hướng] transform both [lĩnh vực A] and [lĩnh vực B] for the better.",
                    "The strongest argument favoring [xu hướng] lies in [ưu điểm cốt lõi], generating sustained gains that outlast minor coordination issues.",
                    "Far more importantly, [lợi ích 1] reduces structural waste while empowering talent regardless of geography.",
                ],
                "example": "Nevertheless, the structural advantages are far more compelling. Eliminating daily commutes saves workers hundreds of hours annually, cuts urban emissions, and lets employers recruit skilled specialists outside expensive capital cities.",
            },
            "conc": {
                "full": "In conclusion, while [vế nhỏ] cannot be ignored, the long-term gains in [lợi ích 1] and [lợi ích 2] convincingly outweigh the drawbacks.",
                "short": "Chốt lại chắc chắn ưu điểm vượt trội nhược điểm.",
                "alt_frames": [
                    "To sum up, despite manageable drawbacks, [xu hướng] delivers net positive outcomes when paired with thoughtful oversight.",
                    "Taken together, the practical benefits clearly eclipse the limitations associated with [xu hướng].",
                    "Ultimately, because [lợi ích chính] endures over time, the advantages surpass the disadvantages.",
                ],
                "example": "In conclusion, while remote work requires intentional boundaries to prevent isolation, its sustained gains in personal autonomy, talent access, and reduced commuting clearly outweigh the disadvantages.",
            },
        },
        [
            "Mẹo ghi điểm 'outweigh': đặt vế mình coi là NHỎ HƠN ở Thân bài 1 và vế MẠNH HƠN ở Thân bài 2.",
            "Luôn dùng ngôn ngữ so sánh giá trị ('outweigh', 'surpass', 'more compelling than').",
        ],
        [
            {"term": "eclipse / surpass", "ipa": "/ɪˈklɪps/", "meaning_vi": "vượt trội hoàn toàn hơn", "usage": "benefits eclipse minor hurdles"},
            {"term": "blurred boundaries", "ipa": "/blɜːd ˈbaʊn.dər.iz/", "meaning_vi": "ranh giới bị nhòe", "usage": "blurred boundaries between work and rest"},
        ],
    ),
    _make_task2_template(
        "t2_two_part", "Two-Part Question", "IELTS Task 2: Direct Two-Part Question", "Task 2 — Đề 2 câu hỏi trực tiếp",
        "Many young adults change careers multiple times. Why is this happening, and is it a positive or negative development?",
        "Nhiều người trẻ đổi nghề nghiệp nhiều lần. Tại sao điều này xảy ra và đây là xu hướng tích cực hay tiêu cực?",
        "Trả lời ngắn gọn CẢ HAI câu hỏi trực tiếp ngay trong câu Thesis.",
        ["economic shifts fuel frequent transitions, which represents a broadly positive adaptation", "evolving skill demands explain career mobility and create constructive growth"],
        ["positive", "negative", "development", "because", "reason", "fuel", "shift", "adaptation", "growth"],
        ["First and foremost", "Primarily", "One key driver"],
        ["Furthermore", "Regarding whether this shift is beneficial", "In terms of its overall value"],
        {
            "intro": {
                "full": "Nowadays, [xu hướng đề bài] is increasingly common. This shift arises mainly because [trả lời ngắn Câu hỏi 1], and I consider it a largely [positive/negative] development.",
                "short": "Bối cảnh + Thesis trả lời ĐỦ cả Câu hỏi 1 và Câu hỏi 2.",
                "alt_frames": [
                    "Rather than following one linear path, many people now [hành động]. Driven by [nguyên nhân], this trend offers broadly constructive benefits.",
                    "Two questions emerge from [xu hướng]: its underlying drivers and its net value. Both technological change explains the shift and adaptive flexibility makes it welcome.",
                    "While [hành động] once carried stigma, evolving markets explain why it occurs and show why it proves largely beneficial.",
                ],
                "example": "Changing professions multiple times before mid-career has become commonplace among young adults. This shift is driven largely by rapid technological automation and rising living costs, and I regard it as a predominantly positive development.",
            },
            "body1": {
                "subtitle_vi": "Thân bài 1 — Trả lời trọn vẹn Câu hỏi 1 (Why / What / How)",
                "full": "Addressing the primary reasons behind this pattern, [nguyên nhân 1] pushes workers to [hành động]. Moreover, [nguyên nhân 2] incentivizes exploration across fields.",
                "short": "Tập trung 100% trả lời Câu hỏi thứ nhất với 1-2 ý phân tích sâu.",
                "alt_frames": [
                    "First and foremost, [nguyên nhân 1] rapidly reshapes industry demand, rendering rigid single-career planning unrealistic.",
                    "Why this trend accelerates stems chiefly from [nguyên nhân 1] combined with [nguyên nhân 2].",
                    "At the root of this shift lies [yếu tố], as illustrated by [ví dụ ngắn].",
                ],
                "example": "Addressing why career mobility has surged, rapid automation continually creates new specializations while rendering older administrative roles redundant. Additionally, high entry-level living expenses motivate graduates to pivot toward sectors with clearer salary progression rather than remain stagnant.",
            },
            "body2": {
                "subtitle_vi": "Thân bài 2 — Trả lời trọn vẹn Câu hỏi 2 (Đánh giá tác động / Lập trường)",
                "full": "As for whether this trend is [positive or negative], the evidence leans toward [lập trường], since [lý do 1]. Even acknowledging [rủi ro nhỏ], [lợi ích nổi trội].",
                "short": "Tập trung 100% trả lời Câu hỏi thứ hai với đánh giá cân bằng.",
                "alt_frames": [
                    "Evaluating its broader impact, switching disciplines builds cross-functional resilience that strengthens both workers and employers.",
                    "Although frequent changes can delay seniority in traditional hierarchies, broader skill versatility more than compensates over a forty-year career.",
                    "Turning to the second question, this flexibility proves constructive because individuals discover sustainable motivation instead of burning out early.",
                ],
                "example": "In terms of whether this trend is constructive, its net effect is largely positive. Cross-sector experience builds adaptable problem-solvers who bring fresh thinking into teams, even though constant retraining demands sustained personal discipline.",
            },
            "conc": {
                "full": "In conclusion, [hiện tượng] results from [tóm tắt Câu hỏi 1] and constitutes a worthwhile/positive evolution for modern society.",
                "short": "Chốt lại ngắn gọn đáp án cả hai câu hỏi.",
                "alt_frames": [
                    "To summarize, driven by [nguyên nhân], [xu hướng] should be welcomed as a practical response to changing markets.",
                    "Taken together, evolving job landscapes explain [hiện tượng], while cross-disciplinary agility renders it broadly beneficial.",
                    "Ultimately, when supported by lifelong training, [xu hướng] equips citizens to thrive amidst uncertainty.",
                ],
                "example": "In conclusion, rapid economic transformation explains why young professionals pivot careers repeatedly, and the resulting adaptability makes this a constructive development overall.",
            },
        },
        [
            "Chia đúng bố cục: Thân bài 1 = Câu hỏi 1; Thân bài 2 = Câu hỏi 2 — không trộn lẫn lộn.",
            "Nếu câu hỏi 2 là 'positive or negative development', phải chốt rõ Positive, Negative hay Mixed.",
        ],
        [
            {"term": "cross-functional resilience", "ipa": "/rɪˈzɪl.jəns/", "meaning_vi": "năng lực thích ứng liên ngành", "usage": "builds cross-functional resilience"},
            {"term": "pivot (v)", "ipa": "/ˈpɪv.ət/", "meaning_vi": "chuyển hướng nghề nghiệp", "usage": "pivot smoothly into emerging industries"},
        ],
    ),
    _make_task2_template(
        "t2_positive_negative", "Positive or Negative Development", "IELTS Task 2: Positive or Negative Development", "Task 2 — Xu hướng Tích cực hay Tiêu cực",
        "Increasingly, people rely on cashless mobile payments for nearly all daily transactions. Is this a positive or negative development?",
        "Ngày càng nhiều người dựa vào thanh toán di động không tiền mặt cho hầu hết giao dịch hằng ngày. Đây là xu hướng tích cực hay tiêu cực?",
        "Khẳng định rõ xu hướng này là tích cực, tiêu cực hay vừa có hai mặt (nhưng nghiêng về phía nào).",
        ["this cashless transition represents a broadly positive development provided digital inclusion is protected", "despite minor privacy risks, widespread mobile payment adoption is a constructive modernization"],
        ["positive", "negative", "development", "beneficial", "harmful", "welcome", "progress", "modernization", "risk", "inclusive"],
        ["First and foremost", "One compelling advantage lies in", "Chiefly"],
        ["Admittedly", "However", "Equally important"],
        {
            "intro": {
                "full": "In modern economies, [xu hướng mới] has rapidly replaced [thói quen cũ]. Although certain vulnerabilities remain, I firmly view this shift as a predominantly [positive/negative] development.",
                "short": "Paraphrase sự dịch chuyển xu hướng + Chốt rõ Positive hay Negative ngay Thesis.",
                "alt_frames": [
                    "The steady rise of [xu hướng] marks a decisive break from past practices; personally, I see this evolution as largely beneficial due to [lý do 1] and [lý do 2].",
                    "As [hiện tượng] becomes everyday norm, opinion divides over its social effects. This essay argues that its long-term benefits far outweigh isolated risks.",
                    "While adopting [xu hướng] introduces [thách thức], its efficiency gains make it a welcome step forward overall.",
                ],
                "example": "Contactless wallets and mobile transfers have rapidly displaced physical banknotes across retail markets. Although digital exclusion and cybersecurity risks warrant vigilance, I view this cashless shift as a largely positive development.",
            },
            "body1": {
                "subtitle_vi": "Thân bài 1 — Luận điểm cốt lõi bảo vệ góc nhìn chính (Positive / Negative)",
                "full": "First and foremost, [xu hướng] delivers tangible gains in [lĩnh vực 1]. Because [cơ chế hoạt động], both individuals and institutions experience [kết quả].",
                "short": "Ý mạnh nhất ủng hộ đánh giá chính + cơ chế + dẫn chứng thực tế.",
                "alt_frames": [
                    "The foremost argument viewing this as constructive lies in [lợi ích 1]; transparent records curb [vấn đề cũ] significantly.",
                    "To begin with, [xu hướng] streamlines everyday interactions by [cơ chế], saving substantial time and administrative overhead.",
                    "On a macro level, [hiện tượng] strengthens accountability as verifiable transactions reduce informal leakage.",
                ],
                "example": "First and foremost, cashless infrastructure markedly enhances speed, safety, and financial transparency. Small vendors avoid handling large sums of physical cash vulnerable to theft, while automated transaction trails simplify tax compliance and micro-credit assessment.",
            },
            "body2": {
                "subtitle_vi": "Thân bài 2 — Ý bổ sung + xử lý rủi ro phụ để lập luận chặt chẽ",
                "full": "Furthermore, [lợi ích/hệ quả 2]. Critics warn of [rủi ro]; nevertheless, [giải pháp bảo vệ chứng minh lập trường vẫn đứng vững].",
                "short": "Thêm 1 luận điểm củng cố + phản biện khéo rủi ro thường bị lo ngại.",
                "alt_frames": [
                    "Admittedly, heavy dependence on mobile apps can sideline elderly citizens or expose users during power outages; however, retaining basic fallback options resolves this concern.",
                    "Beyond mere convenience, [ý 2] enables remote commerce across rural areas once excluded from formal banking.",
                    "Even accounting for [nhược điểm nhỏ], robust encryption and consumer regulations make this transition clearly worthwhile.",
                ],
                "example": "Admittedly, abrupt elimination of cash could exclude senior residents or disrupt trade during network outages. Nevertheless, maintaining accessible offline-capable backups alongside strong privacy safeguards effectively neutralizes these vulnerabilities while preserving digital convenience.",
            },
            "conc": {
                "full": "In conclusion, while sensible safeguards remain necessary against [rủi ro], [xu hướng] represents a decidedly [positive/negative] advancement.",
                "short": "Tóm tắt nhận định + điều kiện đi kèm ngắn gọn.",
                "alt_frames": [
                    "To conclude, provided inclusive fallback options remain intact, embracing [xu hướng] brings undeniable net progress.",
                    "Taken together, efficiency and transparency ensure [xu hướng] qualifies as a constructive transformation.",
                    "Ultimately, managing minor transitional risks lets society capture the full positive value of [xu hướng].",
                ],
                "example": "In conclusion, provided accessible cash backups and data protection remain in place, the rise of mobile payments stands as a clear positive development for modern society.",
            },
        },
        [
            "Đề dạng 'Is this a positive or negative development?' cho phép chọn rõ Positive, Negative hoặc Mostly positive (kèm điều kiện bảo vệ).",
            "Tránh viết chung chung kiểu 'cái gì cũng có hai mặt' mà không nói rõ nghiêng về phía nào.",
        ],
        [
            {"term": "digital exclusion", "ipa": "/ɪkˈskluː.ʒən/", "meaning_vi": "sự bị bỏ lại về tiếp cận công nghệ", "usage": "prevent digital exclusion among seniors"},
            {"term": "neutralize (v)", "ipa": "/ˈnjuː.trə.laɪz/", "meaning_vi": "hóa giải / làm mất tác dụng xấu", "usage": "safeguards neutralize cyber vulnerabilities"},
        ],
    ),
]

_TEMPLATES_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in GUIDED_TEMPLATES}


def _normalize_uk_us(text: str) -> str:
    tokens = re.findall(r"[A-Za-z]+|[^A-Za-z]+", str(text or ""))
    out: list[str] = []
    for tok in tokens:
        low = tok.lower()
        out.append(_UK_TO_US_MAP.get(low, tok))
    return "".join(out)


def list_guided_templates(task: str | None = None, exam_type: str | None = None) -> list[dict[str, Any]]:
    t_norm = (task or "").strip().lower()
    e_norm = (exam_type or "").strip().upper()
    out = list(GUIDED_TEMPLATES)
    if t_norm in {"task1", "task2"}:
        out = [t for t in out if t["task"] == t_norm]
    if e_norm in {"IELTS_ACADEMIC", "IELTS_GT"}:
        out = [t for t in out if t["exam_type"] == e_norm]
    return out


def get_40_day_writing_plan(cefr: str = "B1") -> dict[str, Any]:
    """Generate a personalized 40-day IELTS Writing progressive mastery & SRS roadmap."""
    cefr_up = (cefr or "B1").strip().upper()
    if cefr_up not in {"A2", "B1", "B2", "C1"}:
        cefr_up = "B1"
    start_level = 1 if cefr_up in {"A2", "B1"} else (2 if cefr_up == "B2" else 3)

    phases = [
        {"days": "1-10", "focus": "Nền tảng Task 1 Biểu đồ & Quy trình (L1 -> L4)", "levels": [start_level, min(7, start_level + 2)], "templates": ["t1_line", "t1_bar", "t1_pie", "t1_table"]},
        {"days": "11-18", "focus": "Process, Map, Mixed & GT Letters (L3 -> L5)", "levels": [3, 5], "templates": ["t1_process", "t1_map", "t1_mixed", "gt1_formal", "gt1_semi_formal", "gt1_informal"]},
        {"days": "19-28", "focus": "Task 2 Lập luận theo đoạn & SRS lỗi sai (L4 -> L6)", "levels": [4, 6], "templates": ["t2_opinion", "t2_discussion", "t2_problem_solution", "t2_causes_effects"]},
        {"days": "29-35", "focus": "Đề đa yêu cầu & Viết khung rút gọn (L5 -> L6)", "levels": [5, 6], "templates": ["t2_adv_disadv", "t2_two_part", "t2_positive_negative"]},
        {"days": "36-40", "focus": "Thi thử độc lập 60 phút & Tổng ôn SRS (L7)", "levels": [7], "templates": ["t1_mixed", "t2_discussion", "t2_adv_disadv", "t2_opinion"]},
    ]
    days: list[dict[str, Any]] = []
    for d in range(1, 41):
        ph = next(p for p in phases if d in range(int(p["days"].split("-")[0]), int(p["days"].split("-")[1]) + 1))
        tpl_id = ph["templates"][(d - 1) % len(ph["templates"])]
        tpl = _TEMPLATES_BY_ID[tpl_id]
        target_lvl = min(7, start_level + ((d - 1) // 6))
        is_srs_day = (d % 4 == 0)
        days.append(
            {
                "day": d,
                "phase": ph["focus"],
                "template_id": tpl_id,
                "title_vi": tpl["title_vi"],
                "target_level": target_lvl,
                "level_code": f"L{target_lvl}",
                "srs_review_due": is_srs_day,
                "estimated_minutes": 25 if tpl["task"] == "task1" else 35,
            }
        )
    return {
        "ok": True,
        "cefr": cefr_up,
        "total_days": 40,
        "levels": WRITING_LEVELS_META,
        "phases": phases,
        "days": days,
        "disclaimer_vi": "Lộ trình thích ứng theo lỗi sai thực tế (SRS); không mở khóa thành thạo nếu chưa hoàn thành bài tập kiểm định.",
    }


def _match_slot_equivalent(user_val: str, slot_spec: dict[str, Any]) -> tuple[bool, str]:
    clean = _normalize_uk_us(user_val).strip()
    if len(clean) < 2:
        return False, "too_short"
    if not re.search(r"[a-zA-Z]{2,}", clean):
        return False, "non_english_or_gibberish"
    low = clean.lower()
    for eq in slot_spec.get("equivalents") or []:
        eq_norm = _normalize_uk_us(eq).lower().strip()
        if eq_norm in low or low in eq_norm:
            return True, f"equivalent_matched:{eq}"
    words = re.findall(r"[A-Za-z]{2,}", clean)
    if len(words) >= 3:
        return True, "free_academic_phrasing_accepted"
    return False, "weak_or_off_pattern"


def _analyze_inline_grammar(essay_text: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    rules: list[tuple[re.Pattern[str], str, str, str, str]] = [
        (
            re.compile(r"\b(a)\s+([aeiouAEIOU][a-z]+)\b"),
            "article",
            "error",
            "Dùng 'an' trước danh từ bắt đầu bằng nguyên âm (ngoại trừ âm /juː/ như university).",
            "an \\2",
        ),
        (
            re.compile(r"\b(informations|advices|equipments|researches)\b", re.I),
            "uncountable_noun",
            "error",
            "Danh từ không đếm được trong IELTS Academic không thêm '-s'.",
            "information/research (uncountable)",
        ),
        (
            re.compile(r"\b(people|students|figures|individuals)\s+(is|was|has)\b", re.I),
            "subject_verb_agreement",
            "error",
            "Chủ ngữ số nhiều phải đi kèm động từ chia số nhiều (are / were / have).",
            "\\1 are/were/have",
        ),
        (
            re.compile(r"\b(increase|rise|grow)\s+dramatic\b", re.I),
            "word_form_adverb",
            "error",
            "Bổ nghĩa cho động từ cần dùng trạng từ (dramatically).",
            "\\1 dramatically",
        ),
        (
            re.compile(r"\bmore\s+(better|easier|higher|lower)\b", re.I),
            "double_comparative",
            "error",
            "Không dùng 'more' trước tính từ so sánh hơn đã thêm '-er' hoặc bất quy tắc.",
            "\\1",
        ),
        (
            re.compile(r"\b(very\s+(?:good|bad|big|important))\b", re.I),
            "lexical_upgrade",
            "style",
            "Gợi ý phong cách: thay 'very + adj' bằng từ học thuật đặc tả hơn (beneficial, detrimental, substantial, vital).",
            "vital / substantial",
        ),
    ]
    for pat, cat, kind, expl_vi, sugg in rules:
        for m in pat.finditer(essay_text):
            if cat == "article" and m.group(2).lower().startswith(("uni", "eu", "use", "one")):
                continue
            issues.append(
                {
                    "start": m.start(),
                    "end": m.end(),
                    "original": m.group(0),
                    "quote": m.group(0),
                    "category": cat,
                    "kind": kind,
                    "suggestion": m.expand(sugg) if "\\" in sugg else sugg,
                    "explanation_vi": expl_vi,
                }
            )
    return issues


def _is_gibberish_prose(text: str) -> bool:
    clean = str(text or "").strip()
    if len(clean) < 12:
        return True
    words = re.findall(r"[A-Za-z']{2,}", clean)
    if len(words) < 5:
        return True
    alpha_chars = sum(1 for c in clean if c.isalpha())
    non_alpha = sum(1 for c in clean if not c.isalnum() and not c.isspace())
    if alpha_chars == 0 or non_alpha / max(1, len(clean)) > 0.30:
        return True
    vowel_words = sum(1 for w in words if re.search(r"[aeiouyAEIOUY]", w))
    if vowel_words / len(words) < 0.70:
        return True
    unique_ratio = len({w.lower() for w in words}) / len(words)
    if len(words) >= 20 and unique_ratio < 0.22:
        return True
    return False


def evaluate_guided_writing(
    *,
    template_id: str,
    slot_values: dict[str, str],
    hint_level: int = 1,
    custom_paragraphs: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble paragraphs, check semantic slot equivalents, highlight errors, and score 4 IELTS criteria."""
    tpl = _TEMPLATES_BY_ID.get(template_id) or GUIDED_TEMPLATES[0]
    hint_lvl = max(1, min(3, int(hint_level or 1)))
    slots_checked: list[dict[str, Any]] = []
    assembled_paragraphs: list[str] = []
    error_log_items: list[dict[str, str]] = []

    for p_idx, para in enumerate(tpl["paragraphs"]):
        p_sentences: list[str] = []
        for sent in para["sentences"]:
            rendered = sent["pattern_en"]
            for sl in sent["slots"]:
                sid = sl["id"]
                raw_val = str(slot_values.get(sid) or "").strip()
                matched, match_note = _match_slot_equivalent(raw_val, sl)
                slots_checked.append(
                    {
                        "slot_id": sid,
                        "label_vi": sl["label_vi"],
                        "user_value": raw_val,
                        "passed": matched,
                        "match_note": match_note,
                        "sample_suggestions": sl["suggestions"][:2],
                    }
                )
                if not matched and raw_val:
                    error_log_items.append(
                        {
                            "slot_id": sid,
                            "original": raw_val,
                            "expected_hint": sl["suggestions"][0],
                            "explanation_vi": f"Cụm '{raw_val}' ở mục '{sl['label_vi']}' chưa phù hợp văn phong/chủ đề; gợi ý tương đương: {sl['suggestions'][0]}.",
                        }
                    )
                fill = raw_val if raw_val else f"[{sid}]"
                rendered = rendered.replace(f"[[{sid}]]", fill)
            p_sentences.append(rendered)

        if custom_paragraphs and p_idx < len(custom_paragraphs) and str(custom_paragraphs[p_idx] or "").strip():
            assembled_paragraphs.append(str(custom_paragraphs[p_idx]).strip())
        else:
            assembled_paragraphs.append(" ".join(p_sentences))

    assembled_essay = "\n\n".join(assembled_paragraphs)
    words = re.findall(r"[A-Za-z]{2,}", assembled_essay)
    total_words = len(words)
    unique_words = len({w.lower() for w in words})
    ttr = (unique_words / total_words) if total_words else 0.0

    grammar_highlights = _analyze_inline_grammar(assembled_essay)
    for gh in grammar_highlights:
        error_log_items.append(
            {
                "slot_id": gh["category"],
                "original": gh["original"],
                "expected_hint": gh["suggestion"],
                "explanation_vi": gh["explanation_vi"],
            }
        )

    filled_count = sum(1 for x in slots_checked if str(x["user_value"]).strip())
    passed_count = sum(1 for x in slots_checked if x["passed"])
    total_slots = max(1, len(slots_checked))
    non_alpha_ratio = sum(1 for ch in "".join(slot_values.values()) if not ch.isalnum() and not ch.isspace()) / max(
        1, len("".join(slot_values.values()))
    )

    if filled_count == 0 or (passed_count == 0 and non_alpha_ratio > 0.35):
        rubric = {
            "task_achievement": 0.0,
            "coherence_cohesion": 0.0,
            "lexical_resource": 0.0,
            "grammatical_range": 0.0,
            "overall_estimate": 0.0,
        }
        status_note_vi = "Chưa có nội dung hợp lệ để chấm Band — vui lòng điền cụm từ tiếng Anh vào các ô gợi ý."
    else:
        completion_ratio = passed_count / total_slots
        real_errs = [gh for gh in grammar_highlights if gh.get("kind") == "error"]
        err_penalty = min(1.5, len(real_errs) * 0.35)
        length_bonus = min(1.0, total_words / (150.0 if tpl["task"] == "task1" else 220.0))
        base = 4.5 + (completion_ratio * 2.0) + (length_bonus * 1.0)
        ta = round(max(3.5, min(8.0, base - (0.5 if completion_ratio < 0.7 else 0.0))), 1)
        cc = round(max(4.0, min(8.0, base + (0.2 if completion_ratio >= 0.8 else -0.2))), 1)
        lr = round(max(4.0, min(8.0, base + (0.4 if ttr >= 0.55 else -0.2))), 1)
        gr = round(max(3.5, min(8.0, base - err_penalty)), 1)
        ov = round(((ta + cc + lr + gr) / 4.0) * 2.0) / 2.0
        rubric = {
            "task_achievement": ta,
            "coherence_cohesion": cc,
            "lexical_resource": lr,
            "grammatical_range": gr,
            "overall_estimate": ov,
        }
        status_note_vi = (
            f"Đã chấm 4 tiêu chí cho khung {tpl['essay_type']} ({passed_count}/{total_slots} ô đạt tương đương, "
            f"cấp gợi ý {hint_lvl}/3). Kết quả chỉ mang tính ước lượng luyện tập."
        )

    return {
        "ok": True,
        "template_id": tpl["id"],
        "task": tpl["task"],
        "essay_type": tpl["essay_type"],
        "hint_level": hint_lvl,
        "word_count": total_words,
        "unique_words": unique_words,
        "slots_checked": slots_checked,
        "assembled_paragraphs": assembled_paragraphs,
        "assembled_essay": assembled_essay,
        "grammar_highlights": grammar_highlights,
        "rubric": rubric,
        "error_log_items": error_log_items,
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "feedback_vi": status_note_vi,
    }


def evaluate_paragraph_essay(
    *,
    template_id: str,
    paragraphs: dict[str, str],
    mode: str = "guided",
    custom_prompt: str = "",
    chart_numbers: list[str | int | float] | None = None,
) -> dict[str, Any]:
    """Evaluate paragraph-block essay written by learner (preserves original text, checks evidence & Task 1 data)."""
    tpl = _TEMPLATES_BY_ID.get(template_id) or GUIDED_TEMPLATES[0]
    min_words = int(tpl.get("min_words") or (150 if tpl["task"] == "task1" else 250))

    para_order: list[dict[str, Any]] = []
    user_chunks: list[str] = []
    para_word_counts: dict[str, int] = {}
    for p in tpl["paragraphs"]:
        pid = p["id"]
        txt = str((paragraphs or {}).get(pid) or "").strip()
        wc = len(re.findall(r"\b[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*\b", txt))
        para_word_counts[pid] = wc
        if txt:
            user_chunks.append(txt)
        para_order.append({"id": pid, "name_vi": p["name_vi"], "word_count": wc, "has_content": bool(txt)})

    original_essay = "\n\n".join(user_chunks).strip()
    total_words = sum(para_word_counts.values())
    words_alpha = re.findall(r"[A-Za-z]{2,}", original_essay)
    unique_words = len({w.lower() for w in words_alpha})

    if _is_gibberish_prose(original_essay):
        return {
            "ok": True,
            "template_id": tpl["id"],
            "mode": mode,
            "rubric_version": "ielts_26.3_deterministic",
            "model_used": "zopa_rubric_validator_v26_3",
            "is_practice_estimate": True,
            "word_count": total_words,
            "min_words": min_words,
            "paragraph_word_counts": para_word_counts,
            "paragraph_status": para_order,
            "original_essay": original_essay,
            "rubric": {
                "task_achievement": 0.0,
                "coherence_cohesion": 0.0,
                "lexical_resource": 0.0,
                "grammatical_range": 0.0,
                "overall_estimate": 0.0,
            },
            "evidence_items": [
                {
                    "criterion": "TA/TR",
                    "kind": "error",
                    "quote": original_essay[:80] or "(trống)",
                    "explanation_vi": "Bài làm chưa đủ câu tiếng Anh hợp lệ hoặc chứa ký tự lặp vô nghĩa nên hệ thống giữ mức Band 0.0.",
                    "suggestion": "Viết ít nhất 2-3 câu tiếng Anh hoàn chỉnh bám sát yêu cầu đề.",
                }
            ],
            "grammar_highlights": [],
            "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
            "feedback_vi": "Bài viết chưa hợp lệ để ước lượng điểm IELTS (Band 0.0).",
        }

    grammar_issues = _analyze_inline_grammar(original_essay)
    evidence_items: list[dict[str, str]] = []
    for gi in grammar_issues:
        evidence_items.append(
            {
                "criterion": "GRA" if gi["kind"] == "error" else "LR",
                "kind": gi["kind"],
                "quote": gi["quote"],
                "explanation_vi": gi["explanation_vi"],
                "suggestion": gi["suggestion"],
            }
        )

    # Paragraph completeness & structural evidence
    non_empty_paras = sum(1 for item in para_order if item["has_content"])
    if non_empty_paras < len(tpl["paragraphs"]):
        missing_names = [item["name_vi"] for item in para_order if not item["has_content"]]
        evidence_items.append(
            {
                "criterion": "CC",
                "kind": "error",
                "quote": f"Thiếu {len(missing_names)} đoạn",
                "explanation_vi": f"Còn thiếu đoạn {', '.join(missing_names)} so với bố cục chuẩn của dạng {tpl['essay_type']}.",
                "suggestion": f"Bổ sung tối thiểu 1-2 câu hoàn chỉnh cho {missing_names[0]}.",
            }
        )
    else:
        first_sent = original_essay.split(".")[0][:120].strip()
        evidence_items.append(
            {
                "criterion": "CC",
                "kind": "strength",
                "quote": first_sent,
                "explanation_vi": f"Đã hoàn thiện đủ {non_empty_paras}/{len(tpl['paragraphs'])} khối đoạn mạch lạc.",
                "suggestion": "Giữ độ chuyển ý mượt giữa Thân bài 1 và Thân bài 2.",
            }
        )

    # Word count check
    if total_words < min_words:
        evidence_items.append(
            {
                "criterion": "TA/TR",
                "kind": "error",
                "quote": f"{total_words}/{min_words} từ",
                "explanation_vi": f"Tổng số từ ({total_words}) đang dưới ngưỡng khuyến nghị tối thiểu {min_words} từ, có thể làm giảm điểm Task Achievement.",
                "suggestion": f"Mở rộng thêm giải thích nhân quả hoặc ví dụ cụ thể (~{min_words - total_words} từ nữa).",
            }
        )

    # Task 1 figure grounding verification when reference chart numbers are given
    if tpl["task"] == "task1" and chart_numbers:
        expected = {str(x).strip() for x in chart_numbers if str(x).strip()}
        essay_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", original_essay))
        matched_nums = sorted(expected & essay_nums)
        if not matched_nums:
            evidence_items.append(
                {
                    "criterion": "TA/TR",
                    "kind": "error",
                    "quote": "Không thấy số liệu đối chiếu từ biểu đồ",
                    "explanation_vi": f"Task 1 yêu cầu trích dẫn số liệu thực từ đề ({', '.join(sorted(expected)[:5])}) thay vì chỉ mô tả chung chung.",
                    "suggestion": "Bổ sung số liệu mốc đầu/đỉnh/cuối chính xác.",
                }
            )
        else:
            evidence_items.append(
                {
                    "criterion": "TA/TR",
                    "kind": "strength",
                    "quote": ", ".join(matched_nums[:5]),
                    "explanation_vi": f"Đã đối chiếu chính xác {len(matched_nums)} số liệu thực từ biểu đồ.",
                    "suggestion": "Đảm bảo không gộp nhầm đơn vị % với số tuyệt đối.",
                }
            )

    # Deterministic 4-criteria IELTS estimate (practice diagnostic, capped modestly <= 8.0)
    ttr = unique_words / max(1, len(words_alpha))
    len_ratio = min(1.0, total_words / float(min_words))
    para_ratio = non_empty_paras / max(1, len(tpl["paragraphs"]))
    real_err_cnt = sum(1 for x in evidence_items if x["kind"] == "error")
    linkers = len(re.findall(r"\b(overall|however|nevertheless|furthermore|moreover|consequently|on the other hand|first and foremost|in conclusion|to sum up|by contrast|conversely)\b", original_essay, re.I))
    complex_markers = len(re.findall(r"\b(although|whereas|while|because|since|which|whose|provided|unless|thereby)\b", original_essay, re.I))

    ta = round(max(3.5, min(8.0, 3.8 + (len_ratio * 2.2) + (para_ratio * 1.4) - (0.5 if real_err_cnt >= 3 else 0.0))), 1)
    cc = round(max(3.5, min(8.0, 4.0 + (para_ratio * 1.8) + min(1.5, linkers * 0.35))), 1)
    lr = round(max(3.5, min(8.0, 4.0 + (ttr * 2.8) + min(1.0, len_ratio * 0.8))), 1)
    gr = round(max(3.5, min(8.0, 4.2 + min(1.8, complex_markers * 0.35) - min(1.8, sum(1 for g in grammar_issues if g["kind"] == "error") * 0.45))), 1)
    ov = round(((ta + cc + lr + gr) / 4.0) * 2.0) / 2.0

    prompt_ref = (custom_prompt or tpl["sample_prompt"])[:140]
    return {
        "ok": True,
        "template_id": tpl["id"],
        "task": tpl["task"],
        "essay_type": tpl["essay_type"],
        "mode": mode,
        "prompt_excerpt": prompt_ref,
        "rubric_version": "ielts_26.3_deterministic",
        "model_used": "zopa_rubric_validator_v26_3",
        "is_practice_estimate": True,
        "word_count": total_words,
        "min_words": min_words,
        "unique_words": unique_words,
        "paragraph_word_counts": para_word_counts,
        "paragraph_status": para_order,
        "original_essay": original_essay,
        "rubric": {
            "task_achievement": ta,
            "coherence_cohesion": cc,
            "lexical_resource": lr,
            "grammatical_range": gr,
            "overall_estimate": ov,
        },
        "evidence_items": evidence_items,
        "grammar_highlights": grammar_issues,
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "feedback_vi": (
            f"Ước lượng luyện tập: Band {ov} ({total_words}/{min_words} từ, {non_empty_paras}/{len(tpl['paragraphs'])} đoạn). "
            "Bản viết gốc của bạn được giữ nguyên; xem chi tiết lỗi và gợi ý phong cách ở từng trích dẫn."
        ),
    }
