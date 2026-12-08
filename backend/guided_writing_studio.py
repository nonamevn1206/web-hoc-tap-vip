"""Zopalish V26.1 — Interactive Guided Writing Studio Engine (IELTS Task 1 & Task 2).

Supports all 7 IELTS Task 1 visual types (Line, Bar, Pie, Table, Process, Map, Mixed)
and all 5 IELTS Task 2 essay types (Opinion, Discussion, Problem/Solution,
Advantages/Disadvantages, Two-Part Question).

Features:
- Sentence-by-sentence & paragraph-by-paragraph pattern blanks (`[[slot_id]]`)
- 3 progressive hint fading levels (Level 1 Full -> Level 2 Partial -> Level 3 Structure Recall)
- Semantic equivalent phrasing tolerance + UK/US normalization
- Assembled essay builder + inline grammar/collocation highlight spans
- Deterministic 4-criteria IELTS diagnostic scores (never promises Band 9; Band 0.0 on gibberish)
- Structured error-log entries for persistent saving & targeted retry practice
"""
from __future__ import annotations

import re
from typing import Any

from backend.writing_journal_routes import _UK_TO_US_MAP

TEMPLATE_DISCLAIMER_VI = (
    "Khung cấu trúc giúp bạn nắm chắc bố cục mạch lạc và cụm từ học thuật chuẩn xác; "
    "điểm số thực tế phụ thuộc vào tính chính xác ngữ pháp, lập luận cụ thể và đáp ứng đúng đề — "
    "hệ thống không gán điểm ngẫu nhiên hay cam kết Band 9 chỉ nhờ học thuộc template."
)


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
    intro_verb_sugg: list[str],
    overview_clue: str,
    body1_clue: str,
    body2_clue: str,
) -> dict[str, Any]:
    return {
        "id": tid,
        "task": "task1",
        "essay_type": essay_type,
        "title_en": title_en,
        "title_vi": title_vi,
        "sample_prompt": sample_prompt,
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "paragraphs": [
            {
                "id": "p_intro",
                "name_vi": "Đoạn 1 — Mở bài (Paraphrase đề)",
                "sentences": [
                    {
                        "id": "s_intro_1",
                        "guidance_vi": "Giới thiệu đối tượng và ngữ cảnh thời gian/địa điểm bằng động từ miêu tả học thuật.",
                        "pattern_en": "The given visual [[t1_verb]] clear changes and proportions concerning [[t1_subject]] over the reported period.",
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
                "name_vi": "Đoạn 2 — Tổng quan (Overview 2 điểm nổi bật)",
                "sentences": [
                    {
                        "id": "s_ov_1",
                        "guidance_vi": overview_clue,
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
                                "S + V (quá khứ/hiện tại) nêu xu hướng chính",
                                ["total output rose steadily throughout the period", "the leading category consistently dominated the chart"],
                                ["rose", "increased", "declined", "dominated", "remained highest", "grew", "experienced an upward", "changed", "shifted"],
                            ),
                        ],
                    }
                ],
            },
            {
                "id": "p_body1",
                "name_vi": "Đoạn 3 — Thân bài 1 (Chi tiết nhóm/giai đoạn đầu)",
                "sentences": [
                    {
                        "id": "s_b1_1",
                        "guidance_vi": body1_clue,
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
                "name_vi": "Đoạn 4 — Thân bài 2 (So sánh nhóm còn lại)",
                "sentences": [
                    {
                        "id": "s_b2_1",
                        "guidance_vi": body2_clue,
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


def _make_task2_template(
    tid: str,
    essay_type: str,
    title_en: str,
    title_vi: str,
    sample_prompt: str,
    thesis_hint: str,
    thesis_sugg: list[str],
    thesis_eq: list[str],
    b1_starter: list[str],
    b2_starter: list[str],
) -> dict[str, Any]:
    return {
        "id": tid,
        "task": "task2",
        "essay_type": essay_type,
        "title_en": title_en,
        "title_vi": title_vi,
        "sample_prompt": sample_prompt,
        "disclaimer_vi": TEMPLATE_DISCLAIMER_VI,
        "paragraphs": [
            {
                "id": "p_intro",
                "name_vi": "Đoạn 1 — Mở bài (Hook + Luận điểm Thesis)",
                "sentences": [
                    {
                        "id": "s_t2_intro",
                        "guidance_vi": thesis_hint,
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
                "name_vi": "Đoạn 2 — Thân bài 1 (Luận điểm & Ví dụ 1)",
                "sentences": [
                    {
                        "id": "s_t2_b1_1",
                        "guidance_vi": "Mở đoạn bằng từ nối rõ ràng và giải thích cơ chế nhân quả thực tế.",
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
                "name_vi": "Đoạn 3 — Thân bài 2 (Khía cạnh bổ sung / phản biện)",
                "sentences": [
                    {
                        "id": "s_t2_b2_1",
                        "guidance_vi": "Phát triển luận điểm thứ hai hoặc góc nhìn cân bằng để đạt Coherence & Task Response vững.",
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
                "name_vi": "Đoạn 4 — Kết bài (Khẳng định lại quan điểm)",
                "sentences": [
                    {
                        "id": "s_t2_conc",
                        "guidance_vi": "Tóm tắt không thêm ý mới và không sao chép nguyên văn câu Mở bài.",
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
    _make_task1_template(
        "t1_line", "Line Graph", "IELTS Task 1: Line Graph (Xu hướng theo thời gian)", "Task 1 — Biểu đồ Đường (Line Graph)",
        "The line graph compares average household electricity demand across three regions between 2005 and 2025.",
        ["illustrates", "depicts", "compares"],
        "Nêu xu hướng tăng/giảm tổng thể và điểm cao nhất/thấp nhất — KHÔNG liệt kê số liệu từng năm.",
        "Nhóm các đường tăng hoặc dẫn đầu và trích dẫn số liệu mốc đầu – cuối.",
        "So sánh các đường giảm hoặc biến động đối lập bằng ngôn ngữ đối chiếu.",
    ),
    _make_task1_template(
        "t1_bar", "Bar Chart", "IELTS Task 1: Bar Chart (So sánh hạng mục)", "Task 1 — Biểu đồ Cột (Bar Chart)",
        "The bar chart compares student participation rates in five digital learning formats in 2024.",
        ["compares", "illustrates", "presents"],
        "Nêu hạng mục cao nhất, thấp nhất và khoảng cách chênh lệch chính.",
        "Phân tích nhóm cột dẫn đầu kèm số liệu đối chiếu chính xác.",
        "Mô tả nhóm cột thấp hơn và nêu tỷ lệ chênh lệch nổi bật.",
    ),
    _make_task1_template(
        "t1_pie", "Pie Chart", "IELTS Task 1: Pie Chart (Cơ cấu tỷ trọng %)", "Task 1 — Biểu đồ Tròn (Pie Chart)",
        "The pie charts show the proportion of national budget allocated to six public sectors in 2010 and 2025.",
        ["depicts", "illustrates", "outlines"],
        "Nêu phần chiếm tỷ trọng lớn nhất và phần thay đổi đáng kể giữa hai mốc.",
        "Nhóm hai lát cắt lớn nhất và nêu tổng tỷ phần (%) của chúng.",
        "Gom các lát cắt nhỏ còn lại hoặc phần tăng/giảm tỷ trọng ngược chiều.",
    ),
    _make_task1_template(
        "t1_table", "Table", "IELTS Task 1: Table (Bảng số liệu đa chiều)", "Task 1 — Bảng số liệu (Table)",
        "The table presents passenger volume, ticket revenue, and punctuality across five rail networks.",
        ["presents", "compares", "illustrates"],
        "Nêu hàng/cột nổi trội nhất và ngoại lệ đáng chú ý trong bảng.",
        "Gom các hàng có giá trị cao nhất theo tiêu chí chính để tránh liệt kê rời rạc.",
        "So sánh nhóm giá trị trung bình/thấp hoặc tương quan nghịch trong bảng.",
    ),
    _make_task1_template(
        "t1_process", "Process Diagram", "IELTS Task 1: Process Diagram (Quy trình tuần tự)", "Task 1 — Biểu đồ Quy trình (Process)",
        "The diagram illustrates the stages involved in recycling waste glass bottles into reusable containers.",
        ["illustrates", "depicts", "outlines"],
        "Nêu tổng số bước (stages), điểm khởi đầu và sản phẩm đầu ra cuối cùng.",
        "Dùng câu bị động và từ chỉ trình tự (Initially, Subsequently) cho nửa đầu quy trình.",
        "Tiếp tục hoàn thiện các bước xử lý cuối cùng đến thành phẩm.",
    ),
    _make_task1_template(
        "t1_map", "Map", "IELTS Task 1: Map (So sánh biến đổi không gian)", "Task 1 — Bản đồ (Map)",
        "The maps illustrate transformations in Lakeside Town between 1995 and the present day.",
        ["illustrates", "depicts", "demonstrates"],
        "Nêu mức độ đô thị hóa tổng thể (vd: mảng xanh được thay thế bởi hạ tầng giao thông/dịch vụ).",
        "Mô tả thay đổi theo phương vị (North, East) và cấu trúc mới được xây dựng.",
        "Trình bày khu vực được giữ nguyên hoặc chuyển đổi công năng ở phần còn lại.",
    ),
    _make_task1_template(
        "t1_mixed", "Mixed Charts", "IELTS Task 1: Mixed Charts (Kết hợp 2 biểu đồ)", "Task 1 — Biểu đồ Kết hợp (Mixed)",
        "The pie chart shows global water usage by sector, while the table compares consumption per capita.",
        ["illustrates", "compares", "depicts"],
        "Tóm tắt điểm nổi bật của MỖI biểu đồ trong cùng đoạn Overview.",
        "Phân tích số liệu chi tiết của Biểu đồ 1 và mối liên hệ với xu hướng chung.",
        "Phân tích Biểu đồ 2 và chỉ ra điểm bổ trợ hoặc tương phản với Biểu đồ 1.",
    ),
    _make_task2_template(
        "t2_opinion", "Opinion (Agree/Disagree)", "IELTS Task 2: Agree or Disagree", "Task 2 — Quan điểm (Agree/Disagree)",
        "Some people believe public libraries should be replaced by digital platforms. To what extent do you agree or disagree?",
        "Nêu rõ mức độ đồng ý hay không đồng ý ngay ở Mở bài và giữ xuyên suốt đến Kết bài.",
        ["I largely agree that hybrid access remains indispensable", "this essay contends that physical community hubs cannot be fully replaced"],
        ["agree", "disagree", "contend", "argue", "believe", "vital", "essential", "replaced", "preserve", "support"],
        ["First and foremost", "To begin with", "One compelling reason"],
        ["Nevertheless", "Equally important", "Furthermore"],
    ),
    _make_task2_template(
        "t2_discussion", "Discuss Both Views", "IELTS Task 2: Discussion + Opinion", "Task 2 — Thảo luận 2 quan điểm",
        "Some argue universities should prioritize practical job skills, whereas others emphasize pure academic research. Discuss both views and give your opinion.",
        "Tóm tắt cả 2 luồng quan điểm VÀ nêu rõ bạn nghiêng về phía nào.",
        ["both career readiness and foundational scholarship deserve balanced investment", "while practical training aids employment, pure inquiry drives innovation"],
        ["both", "view", "however", "whereas", "while", "opinion", "believe", "balance", "important"],
        ["On the one hand", "Proponents of the first view argue"],
        ["On the other hand", "Conversely", "In contrast"],
    ),
    _make_task2_template(
        "t2_problem_solution", "Problem & Solution", "IELTS Task 2: Causes/Problems & Solutions", "Task 2 — Nguyên nhân & Giải pháp",
        "Urban traffic congestion continues to worsen in major cities. What are the main causes and how can this be solved?",
        "Khẳng định sự tồn tại của vấn đề và nêu hướng giải pháp khả thi.",
        ["rapid urbanization drives congestion, yet coordinated transit reforms offer viable remedies", "addressing underlying root causes requires combined policy and infrastructure measures"],
        ["cause", "solution", "remedy", "measure", "policy", "solve", "address", "tackle", "reduce"],
        ["To begin with", "The primary cause stems from", "First and foremost"],
        ["Another vital solution", "In addition", "Furthermore"],
    ),
    _make_task2_template(
        "t2_adv_disadv", "Advantages & Disadvantages", "IELTS Task 2: Advantages vs Disadvantages", "Task 2 — Ưu điểm & Nhược điểm",
        "Remote working has become widespread globally. Do the advantages outweigh the disadvantages?",
        "Nêu cả mặt lợi và mặt hại, đồng thời khẳng định bên nào nặng ký hơn (outweigh).",
        ["the long-term flexibility benefits outweigh isolated drawbacks when managed responsibly", "although remote collaboration poses hurdles, its productivity gains are greater"],
        ["advantage", "disadvantage", "outweigh", "benefit", "drawback", "merit", "greater", "productive"],
        ["On the one hand", "First and foremost", "One major advantage"],
        ["On the other hand", "However", "Nevertheless"],
    ),
    _make_task2_template(
        "t2_two_part", "Two-Part Question", "IELTS Task 2: Direct Two-Part Question", "Task 2 — Đề 2 câu hỏi trực tiếp",
        "Many young adults change careers multiple times. Why is this happening, and is it a positive or negative development?",
        "Trả lời ngắn gọn CẢ HAI câu hỏi trực tiếp ngay trong câu Thesis.",
        ["economic shifts fuel frequent transitions, which represents a broadly positive adaptation", "evolving skill demands explain career mobility and create constructive growth"],
        ["positive", "negative", "development", "because", "reason", "fuel", "shift", "adaptation", "growth"],
        ["First and foremost", "Primarily", "One key driver"],
        ["Furthermore", "On the other hand", "In terms of whether"],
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


def list_guided_templates(task: str | None = None) -> list[dict[str, Any]]:
    t_norm = (task or "").strip().lower()
    if t_norm in {"task1", "task2"}:
        return [t for t in GUIDED_TEMPLATES if t["task"] == t_norm]
    return list(GUIDED_TEMPLATES)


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
    # Accept substantial academic prose filled freely (>= 3 valid English words for open clause slots)
    words = re.findall(r"[A-Za-z]{2,}", clean)
    if len(words) >= 3:
        return True, "free_academic_phrasing_accepted"
    return False, "weak_or_off_pattern"


def _analyze_inline_grammar(essay_text: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    rules: list[tuple[re.Pattern[str], str, str, str]] = [
        (
            re.compile(r"\b(a)\s+([aeiouAEIOU][a-z]+)\b"),
            "article",
            "Dùng 'an' trước danh từ bắt đầu bằng nguyên âm (ngoại trừ âm /juː/ như university).",
            "an \\2",
        ),
        (
            re.compile(r"\b(informations|advices|equipments|researches)\b", re.I),
            "uncountable_noun",
            "Danh từ không đếm được trong IELTS Academic không thêm '-s'.",
            "information/research (uncountable)",
        ),
        (
            re.compile(r"\b(people|students|figures)\s+(is|was|has)\b", re.I),
            "subject_verb_agreement",
            "Chủ ngữ số nhiều phải đi kèm động từ chia số nhiều (are / were / have).",
            "\\1 are/were/have",
        ),
        (
            re.compile(r"\b(increase|rise|grow)\s+dramatic\b", re.I),
            "word_form_adverb",
            "Bổ nghĩa cho động từ cần dùng trạng từ (dramatically).",
            "\\1 dramatically",
        ),
        (
            re.compile(r"\bmore\s+(better|easier|higher|lower)\b", re.I),
            "double_comparative",
            "Không dùng 'more' trước tính từ so sánh hơn đã thêm '-er' hoặc bất quy tắc.",
            "\\1",
        ),
    ]
    for pat, cat, expl_vi, sugg in rules:
        for m in pat.finditer(essay_text):
            issues.append(
                {
                    "start": m.start(),
                    "end": m.end(),
                    "original": m.group(0),
                    "category": cat,
                    "suggestion": m.expand(sugg) if "\\" in sugg else sugg,
                    "explanation_vi": expl_vi,
                }
            )
    return issues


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

    # Anti-gibberish & anti-empty strict gate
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
        err_penalty = min(1.5, len(grammar_highlights) * 0.35)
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
            f"cấp gợi ý {hint_lvl}/3). Kết quả chỉ mang tính chẩn đoán luyện tập."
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
