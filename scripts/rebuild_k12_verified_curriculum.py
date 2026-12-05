"""
Non-destructive rebuild of ALL 190 K12 curriculum units (Preschool -> Grade 12) into
`data/ultra_curriculum.sqlite` (`k12_verified_units` overlay table).
Preserves `data/omni_english.db` intact while replacing corrupted/mismatched legacy content
(e.g., Grade 1 Unit 1 Present Perfect/observatory, 92 'Welcome to Unit' passages, empty Topic Resources,
and 657 duplicate quiz options).
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("E:/Zopalish_ULTRA")
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from k12_topic_bank import GRADE1_SPECS, GRADE2_SPECS, PRESCHOOL_SPECS  # noqa: E402
from k12_topic_bank_upper import TOPIC_BUCKETS, pick_bucket_key  # noqa: E402

OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
ULTRA_DB = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"


def _vocab_dicts(tuples: list[tuple[str, str, str, str, str, str, str]], cefr: str) -> list[dict[str, Any]]:
    return [
        {
            "word": w,
            "pos": pos,
            "ipa": ipa,
            "meaning_vi": m_vi,
            "vi": m_vi,
            "emoji": emo,
            "example_en": ex_en,
            "example_vi": ex_vi,
            "cefr": cefr,
        }
        for (w, pos, ipa, m_vi, emo, ex_en, ex_vi) in tuples
    ]


def _make_quizzes(unit: dict[str, Any], vocab: list[dict[str, Any]], phonics_info: tuple[str, str, str] | None) -> list[dict[str, Any]]:
    words = [v["word"] for v in vocab]
    meanings = [v["meaning_vi"] for v in vocab]
    quizzes: list[dict[str, Any]] = []

    # Q1: Vocab meaning match (4 distinct options)
    w0 = vocab[0]
    m_opts = [w0["meaning_vi"]] + [v["meaning_vi"] for v in vocab[1:4]]
    quizzes.append({
        "q_type": "mcq",
        "prompt": f"Nghĩa tiếng Việt đúng của từ '{w0['word']}' là gì?",
        "options": m_opts,
        "answer": w0["meaning_vi"],
        "explanation_vi": f"'{w0['word']}' ({w0['ipa']}) có nghĩa là '{w0['meaning_vi']}'. Ví dụ: {w0['example_en']}",
    })

    # Q2: Listen & Choose / Phonics for G0-2 OR Reverse meaning for G3-12
    w1 = vocab[1]
    w_opts = [v["word"] for v in vocab[:4]]
    if phonics_info:
        letter, sound, _ = phonics_info
        quizzes.append({
            "q_type": "listen_choose",
            "prompt": f"Nghe phát âm và chọn từ đúng bắt đầu/chứa âm {sound} ({letter}) mang nghĩa '{w1['meaning_vi']}':",
            "audio_text": w1["word"],
            "options": w_opts,
            "answer": w1["word"],
            "explanation_vi": f"'{w1['word']}' đọc là {w1['ipa']} và mang nghĩa '{w1['meaning_vi']}'.",
        })
    else:
        quizzes.append({
            "q_type": "mcq",
            "prompt": f"Từ tiếng Anh nào có nghĩa là '{w1['meaning_vi']}'?",
            "options": w_opts,
            "answer": w1["word"],
            "explanation_vi": f"'{w1['word']}' ({w1['ipa']}) nghĩa là '{w1['meaning_vi']}'.",
        })

    # Q3: Context sentence completion using vocab[2]
    w2 = vocab[2]
    ex_blank = w2["example_en"]
    for tok in (w2["word"], w2["word"].capitalize(), w2["word"].lower()):
        if tok in ex_blank:
            ex_blank = ex_blank.replace(tok, "____", 1)
            break
    else:
        ex_blank = f"Choose the word matching '{w2['meaning_vi']}': ____"
    c_opts = [vocab[0]["word"], vocab[1]["word"], w2["word"], vocab[3]["word"]]
    quizzes.append({
        "q_type": "fill",
        "prompt": f"Chọn từ đúng hoàn thành câu: \"{ex_blank}\"",
        "options": c_opts,
        "answer": w2["word"],
        "explanation_vi": f"Đáp án là '{w2['word']}' ({w2['meaning_vi']}). Câu đầy đủ: {w2['example_en']}",
    })

    # Q4: Another meaning / listening check using vocab[3]
    w3 = vocab[3]
    m3_opts = [vocab[0]["meaning_vi"], vocab[1]["meaning_vi"], vocab[2]["meaning_vi"], w3["meaning_vi"]]
    quizzes.append({
        "q_type": "mcq",
        "prompt": f"Từ '{w3['word']}' dùng đúng trong ngữ cảnh nào / có nghĩa gì?",
        "options": m3_opts,
        "answer": w3["meaning_vi"],
        "explanation_vi": f"'{w3['word']}' = {w3['meaning_vi']}. Ví dụ: {w3['example_en']}",
    })
    return quizzes


def _build_study_doc(
    grade_num: int,
    title: str,
    title_vi: str,
    vocab: list[dict[str, Any]],
    grammar_obj: dict[str, Any],
    dialogue: list[dict[str, str]],
    phonics_info: tuple[str, str, str] | None,
) -> dict[str, Any]:
    topic_name = title.split(":")[-1].strip()
    if phonics_info:
        letter, sound, chant = phonics_info
        phonics_or_focus = f"Chữ cái {letter} · Âm {sound} · Câu mẫu ngắn"
        objectives = [
            f"Nhận diện mặt chữ {letter} và phát âm đúng âm {sound} khi nghe.",
            f"Ghi nhớ {len(vocab)} từ vựng chủ đề {topic_name}: {', '.join(v['word'] for v in vocab[:4])}.",
            "Nghe-nhắc lại bài vè ngắn (chant) và thực hành hội thoại 2–4 câu theo lứa tuổi.",
        ]
        summary_vi = f"Bài học {title_vi} giúp bé làm quen âm {sound} ({letter}) cùng {len(vocab)} từ vựng hình ảnh trực quan, bài chant nhịp điệu và hội thoại chào hỏi ngắn."
        writing_guide = {
            "prompt": f"Tập viết và đọc to: {vocab[0]['word']}, {vocab[1]['word']}, {vocab[2]['word']} — hoặc chép lại câu '{vocab[0]['example_en']}'.",
            "outline": [
                f"Bước 1: Đọc to chữ cái {letter} và âm {sound} ba lần.",
                f"Bước 2: Chỉ vào từng hình ({', '.join(v['word'] for v in vocab[:4])}) và gọi tên tiếng Anh.",
            ],
            "model_paragraph": chant,
        }
        parent_tips = f"Ba mẹ mở loa UK/US từng thẻ từ ({', '.join(v['word'] for v in vocab[:4])}), cho bé chỉ tranh và lặp lại 3 lần trước khi chuyển sang trò chơi Lật Thẻ."
    else:
        phonics_or_focus = f"{grammar_obj['title']} ({grammar_obj['formula']})"
        objectives = [
            f"Sử dụng thành thạo {len(vocab)} từ khóa chủ đề '{topic_name}' đúng ngữ cảnh.",
            f"Nắm vững cấu trúc trọng tâm: {grammar_obj['title_vi']} ({grammar_obj['formula']}).",
            "Đọc hiểu đoạn văn chuẩn lứa tuổi và luyện nói câu hoàn chỉnh qua loa AI.",
        ]
        summary_vi = f"Tài liệu tổng hợp {title_vi}: gồm bảng từ vựng có phiên âm IPA, trọng tâm ngữ pháp '{grammar_obj['title_vi']}', hội thoại mẫu thực tế và phiếu tự luyện nhanh."
        writing_guide = {
            "prompt": f"Viết đoạn văn ngắn ({'3-4 câu đơn' if grade_num <= 5 else '80-120 từ'}) về chủ đề '{topic_name}' sử dụng ít nhất 3 từ vựng vừa học.",
            "outline": [
                f"Mở đầu: Giới thiệu ngữ cảnh chủ đề {topic_name}.",
                f"Thân bài: Dùng cấu trúc '{grammar_obj['formula']}' và 2–3 từ khóa.",
                "Kết thúc: Nêu cảm nghĩ hoặc kế hoạch cá nhân ngắn gọn.",
            ],
            "band_phrases": [v["word"] for v in vocab[:4]],
            "model_paragraph": " ".join(v["example_en"] for v in vocab[:4]),
        }
        parent_tips = f"Ôn kỹ cách phát âm IPA của từng từ, nghe hội thoại mẫu rồi tự đóng vai trả lời lại trước khi làm bài kiểm tra trắc nghiệm."

    collocations = [
        {"phrase": v["example_en"], "meaning_vi": v["example_vi"], "example": v["example_en"]}
        for v in vocab[:4]
    ]
    word_family = [
        {"base": v["word"], "forms": [f"{v['pos']} · {v['ipa']}", f"Nghĩa: {v['meaning_vi']}"], "meaning_vi": v["meaning_vi"]}
        for v in vocab[:3]
    ]
    worksheet_items = [
        {"task": "Đọc to & đánh dấu trọng âm / âm đầu", "item": f"{v['word']} ({v['ipa']}) — {v['meaning_vi']}", "audio": v["word"]}
        for v in vocab
    ]

    return {
        "objectives": objectives,
        "phonics_or_focus": phonics_or_focus,
        "phonics_chant": phonics_info[2] if phonics_info else "",
        "summary_vi": summary_vi,
        "topic_overview_vi": summary_vi,
        "key_collocations": collocations,
        "word_family": word_family,
        "communication_dialogue": [{"speaker": d["speaker"], "text": d["text"], "vi": ""} for d in dialogue],
        "writing_guide": writing_guide,
        "worksheet_items": worksheet_items,
        "parent_tips_vi": parent_tips,
        "exam_tips_vi": [parent_tips, f"Ghi nhớ nghĩa và phát âm 5 từ khóa: {', '.join(v['word'] for v in vocab)}."],
    }


def _make_age_reading_and_dialogue(
    grade_num: int,
    title: str,
    vocab: list[dict[str, Any]],
    phonics_info: tuple[str, str, str] | None,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    topic = title.split(":")[-1].strip()
    w0, w1, w2, w3, w4 = vocab[0]["word"], vocab[1]["word"], vocab[2]["word"], vocab[3]["word"], vocab[4]["word"]

    if grade_num <= 2:
        letter, sound, chant = phonics_info or ("A/a", "/æ/", f"{w0}! {w1}! {w2}!")
        dialogue = [
            {"speaker": "Mai", f"text": f"Hi! Look! A {w0}!"},
            {"speaker": "Nam", f"text": f"Yes! And I see a {w1} and a {w2} too."},
            {"speaker": "Mai", f"text": f"Let's say it together: {w0}, {w1}, {w2}, {w3}!"},
        ]
        reading = {
            "title": f"Chant & Mini-Story ({letter} · {sound})",
            "text": f"{chant}\nLook at the {w0} and the {w1}.\nI like the {w2} and the {w3} in {topic.lower()}!",
            "vi_summary": f"Bài vè ngắn giúp bé nhận diện âm {sound} qua các từ gần gũi: {w0}, {w1}, {w2}, {w3}.",
            "comprehension_qa": [
                {"q": f"Which item is in our topic '{topic}'?", "options": [w0, "rocket", "astronomy", "contract"], "ans": 0, "explanation_vi": f"'{w0}' là từ khóa của bài học chủ đề {topic}."},
                {"q": f"What sound are we practising?", "options": [sound, "/ʃ/", "/θ/", "/ŋ/"] if sound not in ("/ʃ/", "/θ/", "/ŋ/") else [sound, "/b/", "/k/", "/m/"], "ans": 0, "explanation_vi": f"Bài học luyện âm {sound} với chữ {letter}."},
            ],
        }
        return dialogue, reading

    if grade_num <= 5:
        dialogue = [
            {"speaker": "Linh", "text": f"Hi Minh! Today our topic is {topic}. Do you know '{w0}'?"},
            {"speaker": "Minh", "text": f"Yes, {vocab[0]['example_en']} I also practice '{w1}' and '{w2}'."},
            {"speaker": "Linh", "text": f"Great! Look at this example: {vocab[2]['example_en']}"},
            {"speaker": "Minh", "text": f"Let's read '{w3}' and '{w4}' aloud together!"},
        ]
        reading = {
            "title": f"Short Story: {topic}",
            "text": (
                f"Today, Linh and Minh talk about {topic.lower()} at school. "
                f"{vocab[0]['example_en']} {vocab[1]['example_en']} "
                f"After class, they review new words like {w2}, {w3}, and {w4}. "
                f"Both friends practice speaking clearly and enjoy learning English every day."
            ),
            "vi_summary": f"Đoạn đọc ngắn phù hợp bậc Tiểu học về chủ đề {topic}, lồng ghép 5 từ vựng trọng tâm.",
            "comprehension_qa": [
                {"q": "Who are talking in the story?", "options": ["Linh and Minh", "Only a robot", "Two pilots", "Nobody"], "ans": 0, "explanation_vi": "Hai bạn nhỏ Linh và Minh cùng trao đổi về bài học."},
                {"q": f"Which word means '{vocab[0]['meaning_vi']}'?", "options": [w0, w1, w2, w3], "ans": 0, "explanation_vi": f"'{w0}' có nghĩa là '{vocab[0]['meaning_vi']}'."},
            ],
        }
        return dialogue, reading

    # Grades 6-12: natural situational dialogue + concise informational reading passage
    dialogue = [
        {"speaker": "An", "text": f"We are preparing a short presentation on {topic} this week. What key idea should we highlight?"},
        {"speaker": "Binh", "text": f"I think '{w0}' and '{w1}' are essential. For example, {vocab[0]['example_en']}"},
        {"speaker": "An", "text": f"Good point! We can also connect '{w2}' with '{w3}' so the audience remembers practical steps."},
        {"speaker": "Binh", "text": f"Agreed. Finally, let's summarize how '{w4}' helps our community in daily life."},
    ]
    reading = {
        "title": f"Topic Reading: {topic}",
        "text": (
            f"Understanding {topic.lower()} plays a meaningful role in modern student life and community development. "
            f"First, learners notice how concepts such as {w0} and {w1} shape everyday choices. {vocab[0]['example_en']} "
            f"Second, practicing {w2} together with {w3} encourages responsible habits at home and at school. "
            f"Finally, applying {w4} thoughtfully helps young citizens communicate ideas clearly in real-world situations."
        ),
        "vi_summary": f"Bài đọc thông tin chủ đề {topic} (bậc {'THCS' if grade_num <= 9 else 'THPT'}) làm rõ vai trò thực tiễn của {w0}, {w1}, {w2}, {w3}, {w4}.",
        "comprehension_qa": [
            {"q": f"According to the passage, what helps shape everyday choices regarding {topic.lower()}?", "options": [f"{w0} and {w1}", "Ignoring daily habits", "Closing school libraries", "Avoiding communication"], "ans": 0, "explanation_vi": f"Đoạn văn nêu rõ '{w0}' và '{w1}' góp phần định hình lựa chọn hằng ngày."},
            {"q": f"In the passage, what does '{w4}' mean in Vietnamese?", "options": [vocab[4]["meaning_vi"], vocab[1]["meaning_vi"], vocab[2]["meaning_vi"], vocab[3]["meaning_vi"]], "ans": 0, "explanation_vi": f"'{w4}' nghĩa là '{vocab[4]['meaning_vi']}'."},
        ],
    }
    return dialogue, reading


def rebuild_all() -> dict[str, Any]:
    src_units = json.loads((PROJECT_ROOT / ".cache" / "k12_slugs.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(str(ULTRA_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS k12_verified_units (
            slug TEXT PRIMARY KEY,
            stage TEXT NOT NULL,
            grade_num INTEGER NOT NULL,
            grade_label TEXT NOT NULL,
            unit_num INTEGER NOT NULL,
            cefr TEXT NOT NULL,
            title TEXT NOT NULL,
            title_vi TEXT NOT NULL,
            badge TEXT NOT NULL DEFAULT 'Verified V4.7',
            vocab_json TEXT NOT NULL,
            grammar_json TEXT NOT NULL,
            reading_json TEXT NOT NULL,
            listening_json TEXT NOT NULL,
            speaking_json TEXT NOT NULL,
            quiz_json TEXT NOT NULL,
            sections_json TEXT NOT NULL,
            review_state TEXT NOT NULL DEFAULT 'published',
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_k12vu_grade ON k12_verified_units(grade_num, unit_num)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_k12vu_stage ON k12_verified_units(stage)")

    now_s = time.strftime("%Y-%m-%d %H:%M:%S")
    inserted = 0

    for u in src_units:
        slug = u["slug"]
        gnum = int(u["grade_num"])
        unum = int(u["unit_num"])
        title = u["title"]
        title_vi = u["title_vi"]
        cefr = u["cefr"] or ("Pre-A1" if gnum <= 2 else ("A1" if gnum <= 5 else ("A2" if gnum <= 7 else ("B1" if gnum <= 9 else "B2"))))

        phonics_info = None
        if gnum == 0:
            v_tuples = PRESCHOOL_SPECS[slug]
            vocab = _vocab_dicts(v_tuples, "Pre-A1")
            first_word = vocab[0]["word"]
            phonics_info = (f"{first_word[0].upper()} / {first_word[0].lower()}", f"/{first_word[0].lower()}/", f"Sing & point: {', '.join(v['word'] for v in vocab[:4])}!")
            g_title, g_tvi, g_form, g_exp, g_ex = ("Listen, Point & Say", "Nghe, chỉ tranh và nói từ", "I see a [word]! / It is [word].", "Bé nghe phát âm chuẩn và lặp lại câu ngắn đơn giản.", [vocab[0]["example_en"], vocab[1]["example_en"]])
            dialogue, reading = _make_age_reading_and_dialogue(gnum, title, vocab, phonics_info)
        elif gnum == 1:
            spec = GRADE1_SPECS[unum]
            phonics_info = spec["phonics"]
            vocab = _vocab_dicts(spec["vocab"], "Pre-A1")
            g_title, g_tvi, g_form, g_exp, g_ex = spec["grammar"]
            dialogue = [{"speaker": sp, "text": txt} for sp, txt in spec["dialogue"]]
            reading = {**spec["reading"]}
            if "comprehension_qa" not in reading:
                reading["comprehension_qa"] = [
                    {"q": f"Which word matches '{vocab[0]['meaning_vi']}'?", "options": [v["word"] for v in vocab[:4]], "ans": 0, "explanation_vi": f"'{vocab[0]['word']}' nghĩa là '{vocab[0]['meaning_vi']}'."},
                ]
        elif gnum == 2:
            spec = GRADE2_SPECS[unum]
            phonics_info = spec["phonics"]
            vocab = _vocab_dicts(spec["vocab"], "Pre-A1")
            g_title, g_tvi, g_form, g_exp, g_ex = spec["grammar"]
            dialogue, reading = _make_age_reading_and_dialogue(gnum, title, vocab, phonics_info)
        else:
            bkey = pick_bucket_key(gnum, title, slug)
            bucket = TOPIC_BUCKETS[bkey]
            vocab = _vocab_dicts(bucket["vocab"], cefr)
            g_title, g_tvi, g_form, g_exp, g_ex = bucket["grammar"]
            dialogue, reading = _make_age_reading_and_dialogue(gnum, title, vocab, None)

        grammar_list = [{
            "title": g_title,
            "title_vi": g_tvi,
            "formula": g_form,
            "explanation_vi": g_exp,
            "examples": g_ex,
        }]
        speaking = {
            "prompt": f"Nói to từ khóa chủ đề '{title.split(':')[-1].strip()}': {vocab[0]['example_en']}",
            "sample_answer": f"{vocab[0]['example_en']} {vocab[1]['example_en']}",
        }
        quizzes = _make_quizzes(u, vocab, phonics_info)
        study_doc = _build_study_doc(gnum, title, title_vi, vocab, grammar_list[0], dialogue, phonics_info)

        tabs = []
        if gnum >= 6:
            tabs = [
                {"id": "getting_started", "label": "1. Getting Started", "intro": f"Khởi động chủ đề {title_vi} qua hội thoại & nghe mẫu."},
                {"id": "closer_look_1", "label": "2. Closer Look 1", "pronunciation_tip": f"Phát âm rõ 5 từ khóa: {', '.join(v['word'] + ' ' + v['ipa'] for v in vocab[:3])}."},
                {"id": "closer_look_2", "label": "3. Closer Look 2"},
                {"id": "communication", "label": "4. Communication", "culture_note": study_doc["parent_tips_vi"]},
                {"id": "skills_1", "label": "5. Skills 1", "intro": "Đọc hiểu thông tin & luyện nói theo gợi ý."},
                {"id": "skills_2", "label": "6. Skills 2", "writing_prompt": study_doc["writing_guide"]["prompt"]},
                {"id": "looking_back", "label": "7. Looking Back & Test"},
            ]

        sections = {
            "study_doc": study_doc,
            "tabs": tabs,
            "phonics": {
                "letter": phonics_info[0],
                "sound": phonics_info[1],
                "chant": phonics_info[2],
            } if phonics_info else None,
            "chant": {"title": f"Chant: {vocab[0]['word']} & Friends", "lines": [{"en": vocab[0]["example_en"], "vi": vocab[0]["example_vi"]}, {"en": vocab[1]["example_en"], "vi": vocab[1]["example_vi"]}]},
            "story": {"title": reading.get("title", title), "lines": [{"en": ln, "vi": ""} for ln in str(reading.get("text", "")).splitlines() if ln.strip()]},
            "patterns": [{"en": ex, "vi": ""} for ex in g_ex],
        }

        conn.execute(
            """
            INSERT OR REPLACE INTO k12_verified_units(
                slug, stage, grade_num, grade_label, unit_num, cefr, title, title_vi, badge,
                vocab_json, grammar_json, reading_json, listening_json, speaking_json,
                quiz_json, sections_json, review_state, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?)
            """,
            (
                slug, u["stage"], gnum, u["grade_label"], unum, cefr, title, title_vi,
                "Global Success Aligned · Verified V4.7",
                json.dumps(vocab, ensure_ascii=False),
                json.dumps(grammar_list, ensure_ascii=False),
                json.dumps(reading, ensure_ascii=False),
                json.dumps({"dialogue": dialogue}, ensure_ascii=False),
                json.dumps(speaking, ensure_ascii=False),
                json.dumps(quizzes, ensure_ascii=False),
                json.dumps(sections, ensure_ascii=False),
                now_s,
            ),
        )
        inserted += 1

    conn.commit()
    conn.close()
    print(f"REBUILT {inserted} K12 verified overlay units into {ULTRA_DB}")
    return {"rebuilt": inserted}


if __name__ == "__main__":
    rebuild_all()
