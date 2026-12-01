"""
OmniEnglish AI — Open-Source Self-Reasoning Examiner & 0ms Offline NLP Engine.

Supports:
  1. Local Ollama (http://localhost:11434 — qwen2.5:3b, qwen3, deepseek-r1, gemma4, llama3.2, etc.)
  2. OpenAI-Compatible Gateways (Groq, OpenRouter, HuggingFace, Custom OpenAI endpoint)
  3. Google Gemini API fallback (generativelanguage.googleapis.com)
  4. Built-in 0ms Offline NLP Examiner (IELTS TA/TR, CC, LR, GRA & Speaking FC, LR, GRA, PR)
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any

import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

WRITING_RUBRIC = {
    "role": "Senior IELTS & Academic Writing Examiner",
    "criteria": {
        "TA_TR": "Task Achievement (Task 1: accurate overview + key data comparisons) / Task Response (Task 2: clear thesis, fully developed arguments, relevant examples).",
        "CC": "Coherence & Cohesion: logical paragraphing, clear central topic per paragraph, natural cohesive devices without mechanical overuse.",
        "LR": "Lexical Resource: precise academic collocations, natural paraphrasing, zero robotic AI cliches or informal contractions.",
        "GRA": "Grammatical Range & Accuracy: controlled complex clauses, participles, conditionals, inversion, zero comma splices or S-V slips.",
    },
    "banned_cliches": [
        "in today's fast-paced world",
        "plays a pivotal role",
        "delve into",
        "double-edged sword",
        "every coin has two sides",
        "with the rapid development of",
        "in a nutshell",
    ],
}

SPEAKING_RUBRIC = {
    "role": "Senior IELTS Speaking Examiner & Pronunciation Coach",
    "criteria": {
        "FC": "Fluency & Coherence: natural pacing (120-165 WPM), minimal hesitation fillers, natural discourse markers.",
        "LR": "Lexical Resource: idiomatic spoken phrases, topic-specific collocations, natural paraphrasing.",
        "GRA": "Grammatical Range & Accuracy: spontaneous complex sentences, conditionals, relative clauses.",
        "PR": "Pronunciation: clear word stress, connected speech linking, intelligible intonation.",
    },
}

CLICHE_PATTERNS: list[tuple[str, str, str]] = [
    (
        r"\bin today'?s (?:fast-paced|modern) world\b",
        "In recent decades",
        "Cụm từ 'in today's fast-paced world' quá sáo rỗng. Hãy dùng 'In recent decades' hoặc đi thẳng vào vấn đề.",
    ),
    (
        r"\bplays? a (?:pivotal|crucial|vital) role\b",
        "exerts a marked influence on / significantly shapes",
        "Cụm 'plays a pivotal/crucial role' bị lạm dụng nặng trong văn mẫu AI. Dùng động từ mạnh cụ thể hơn.",
    ),
    (
        r"\bdelve(?:s|d|ing)? into\b",
        "examine / investigate",
        "Từ 'delve into' là dấu hiệu điển hình của văn phong AI máy móc. Thay bằng 'examine' hoặc 'address'.",
    ),
    (
        r"\bdouble[- ]edged sword\b",
        "brings both tangible benefits and notable drawbacks",
        "Tránh thành ngữ sáo 'double-edged sword' trong Academic Writing; diễn đạt trực tiếp bằng ngôn ngữ học thuật.",
    ),
    (
        r"\bevery coin has two sides\b",
        "this trend entails both advantages and limitations",
        "Không dùng thành ngữ 'every coin has two sides' trong bài luận IELTS học thuật.",
    ),
    (
        r"\bwith the rapid development of\b",
        "amid the rapid expansion of",
        "Cụm mở bài 'with the rapid development of' quá mòn. Dùng 'amid the rapid expansion of' hoặc nêu thẳng chủ thể.",
    ),
    (
        r"\bin a nutshell\b",
        "In conclusion / To summarize",
        "Không dùng 'in a nutshell' (quá thân mật) cho đoạn kết IELTS Academic.",
    ),
]

INFORMAL_CONTRACTIONS: dict[str, str] = {
    "don't": "do not",
    "doesn't": "does not",
    "didn't": "did not",
    "can't": "cannot",
    "won't": "will not",
    "isn't": "is not",
    "aren't": "are not",
    "wasn't": "was not",
    "weren't": "were not",
    "it's": "it is",
    "there's": "there is",
    "they're": "they are",
    "we're": "we are",
    "i'm": "I am",
    "kids": "children",
    "a lot of": "a substantial proportion of / numerous",
    "lots of": "a wide range of",
    "very good": "highly advantageous / exemplary",
    "very bad": "detrimental / severe",
    "very big": "substantial / considerable",
    "very important": "paramount / indispensable",
    "things": "factors / aspects",
    "stuff": "elements / materials",
}

ACADEMIC_WORDS: set[str] = {
    "fluctuate", "fluctuated", "surge", "surged", "plummet", "plummeted", "plateau",
    "proportion", "percentage", "respectively", "conversely", "nevertheless",
    "consequently", "moreover", "furthermore", "substantial", "significant",
    "marginal", "predominant", "exacerbate", "mitigate", "alleviate", "foster",
    "sustainable", "infrastructure", "productivity", "disparity", "detrimental",
    "indispensable", "prevalent", "ubiquitous", "ramification", "incentive",
    "implement", "allocate", "prioritize", "correlation", "contrast", "whereas",
    "albeit", "notwithstanding", "phenomenon", "trajectory", "demonstrate",
    "illustrate", "subsequently", "adjacent", "demolished", "converted",
    "replaced", "undergo", "culminate", "accumulate", "revenue", "expenditure",
    "regulatory", "incentivize", "empirical", "transition",
}

COHESIVE_LINKERS: list[str] = [
    "however", "nevertheless", "conversely", "whereas", "while", "although",
    "furthermore", "moreover", "consequently", "therefore", "as a result",
    "for instance", "for example", "in contrast", "meanwhile", "overall",
    "in addition", "despite", "similarly", "nonetheless",
]

SENTENCE_UPGRADE_RULES: list[tuple[str, str, str]] = [
    (
        r"\bmany people think\b",
        "It is widely contended",
        "Nâng cấp 'many people think' thành cấu trúc bị động khách quan Band 7.5+.",
    ),
    (
        r"\bgive money to\b",
        "allocate public funding to",
        "Dùng collocation chính xác trong chính sách công: 'allocate funding to'.",
    ),
    (
        r"\bmake the problem worse\b",
        "exacerbate the predicament",
        "Thay cụm động từ đơn giản bằng động từ học thuật 'exacerbate'.",
    ),
    (
        r"\bsolve the problem\b",
        "address the root cause / mitigate the issue",
        "Tránh 'solve the problem' quá phổ thông; dùng 'address/mitigate the issue'.",
    ),
    (
        r"\bgood for\b",
        "conducive to / beneficial for",
        "Nâng cấp tính từ cơ bản 'good for' thành 'conducive to'.",
    ),
    (
        r"\bbad for\b",
        "detrimental to",
        "Nâng cấp 'bad for' thành 'detrimental to' chuẩn Lexical Resource Band 8.",
    ),
    (
        r"\bmore and more\b",
        "an increasing number of / progressively more",
        "Hạn chế lặp 'more and more'; dùng 'an increasing number of'.",
    ),
    (
        r"\bincrease fast\b",
        "rose sharply / surged dramatically",
        "Task 1 cần cặp Động từ + Trạng từ miêu tả xu hướng chuẩn xác.",
    ),
    (
        r"\bgo up\b",
        "climb steadily / rise markedly",
        "Thay phrasal verb 'go up' bằng động từ Task 1 học thuật.",
    ),
    (
        r"\bgo down\b",
        "decline gradually / fall sharply",
        "Thay phrasal verb 'go down' bằng động từ Task 1 học thuật.",
    ),
]


def _round_band(val: float) -> float:
    val = max(3.5, min(9.0, float(val)))
    return round(val * 2.0) / 2.0


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def offline_evaluate_writing(essay: str, task_type: str = "task2", prompt: str = "") -> dict[str, Any]:
    text = essay.strip()
    words = re.findall(r"[A-Za-z0-9']+", text)
    word_count = len(words)
    lower_words = [w.lower() for w in words]
    unique_words = set(lower_words)
    ttr = len(unique_words) / max(1, word_count)

    sentences = _split_sentences(text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    if len(paragraphs) <= 1 and "\n" in text:
        paragraphs = [p.strip() for p in text.splitlines() if p.strip()]

    min_words = 150 if task_type == "task1" else 250
    inline_errors: list[dict[str, Any]] = []

    def add_error(
        err_type: str,
        label_vi: str,
        start: int,
        end: int,
        original: str,
        suggestion: str,
        explanation_vi: str,
        severity: int = 2,
    ) -> None:
        inline_errors.append(
            {
                "error_type": err_type,
                "error_label_vi": label_vi,
                "start": start,
                "end": end,
                "original": original,
                "suggestion": suggestion,
                "explanation_vi": explanation_vi,
                "severity": severity,
            }
        )

    for pat, repl, exp_vi in CLICHE_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            add_error(
                "cliche_robot",
                "Văn mẫu AI / Sáo rỗng",
                m.start(),
                m.end(),
                m.group(0),
                repl,
                exp_vi,
                2,
            )

    for bad, good in INFORMAL_CONTRACTIONS.items():
        pat = r"\b" + re.escape(bad) + r"\b"
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            add_error(
                "informal_or_weak",
                "Từ thân mật / Từ yếu (Band 5.0)",
                m.start(),
                m.end(),
                m.group(0),
                good,
                f"Trong bài thi IELTS Academic, tránh dùng '{m.group(0)}'. Thay bằng '{good}' để tăng điểm Lexical Resource.",
                2,
            )

    for m in re.finditer(
        r",\s+(however|therefore|moreover|furthermore|consequently)\b",
        text,
        flags=re.IGNORECASE,
    ):
        add_error(
            "comma_splice",
            "Lỗi Comma Splice (Nối 2 mệnh đề bằng dấu phẩy)",
            m.start(),
            m.end(),
            m.group(0),
            f"; {m.group(1)},",
            f"Không đặt dấu phẩy trước '{m.group(1)}' để nối hai mệnh đề độc lập. Dùng dấu chấm hoặc '; {m.group(1)},'.",
            3,
        )

    sv_patterns = [
        (r"\b(?:people|children|students|governments|countries)\s+is\b", "are", "Danh từ số nhiều phải đi với 'are', không dùng 'is'."),
        (r"\b(?:everyone|everybody|nobody|each person)\s+are\b", "is", "Đại từ bất định (everyone/each) chia động từ số ít 'is'."),
        (r"\bthere\s+is\s+(?:many|several|numerous|two|three)\b", "there are", "Cấu trúc 'there + be' với danh từ số nhiều phải dùng 'there are'."),
        (r"\bdespite\s+of\b", "despite / in spite of", "'Despite' KHÔNG bao giờ đi kèm 'of'. Dùng 'despite' hoặc 'in spite of'."),
        (r"\bdiscuss\s+about\b", "discuss", "'Discuss' là ngoại động từ, đi thẳng với tân ngữ (không dùng 'discuss about')."),
        (r"\bcan\s+able\s+to\b", "can / is able to", "Không ghép 'can' với 'able to'. Chỉ dùng một trong hai."),
    ]
    for pat, repl, exp_vi in sv_patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            add_error(
                "grammar_slip",
                "Lỗi Ngữ Pháp Cốt Lõi (GRA)",
                m.start(),
                m.end(),
                m.group(0),
                repl,
                exp_vi,
                3,
            )

    for m in re.finditer(r"(?<![A-Za-z])i(?![A-Za-z'])", text):
        add_error(
            "capitalization",
            "Lỗi viết hoa đại từ 'I'",
            m.start(),
            m.end(),
            "i",
            "I",
            "Đại từ nhân xưng 'I' luôn phải viết hoa trong mọi vị trí.",
            2,
        )

    academic_hits = sum(1 for w in unique_words if w in ACADEMIC_WORDS)
    linker_hits = sum(1 for l in COHESIVE_LINKERS if re.search(r"\b" + re.escape(l) + r"\b", text.lower()))
    avg_sent_len = word_count / max(1, len(sentences))
    complex_markers = len(
        re.findall(
            r"\b(?:which|who|that|although|whereas|while|because|since|if|unless|despite|having|compared to)\b",
            text.lower(),
        )
    )

    length_ratio = min(1.15, word_count / min_words)
    ta_tr = 4.5 + (length_ratio * 2.5) + (0.4 if len(paragraphs) >= 3 else 0.0)
    if task_type == "task1":
        has_numbers = bool(re.search(r"\d+%?", text))
        has_overview = bool(re.search(r"\b(overall|in general|noticeably|clearly)\b", text.lower()))
        if not has_overview:
            ta_tr -= 0.7
        if not has_numbers and "process" not in prompt.lower() and "map" not in prompt.lower():
            ta_tr -= 0.4
    if word_count < min_words:
        ta_tr -= 0.9

    cc = 5.0 + min(1.5, len(paragraphs) * 0.35) + min(1.5, linker_hits * 0.25)
    if len(paragraphs) < 3:
        cc -= 0.7

    lr = 4.9 + min(1.6, ttr * 2.6) + min(1.7, academic_hits * 0.22)
    lr -= min(1.3, sum(1 for e in inline_errors if e["error_type"] in ("cliche_robot", "informal_or_weak")) * 0.25)

    gra = 5.0 + min(1.6, complex_markers * 0.22) + (0.7 if 14 <= avg_sent_len <= 25 else 0.2)
    gra -= min(1.6, sum(1 for e in inline_errors if e["severity"] == 3) * 0.35)

    if word_count < 25:
        ta_tr, cc, lr, gra = 3.5, 4.0, 4.0, 4.0

    ta_tr_b = _round_band(ta_tr)
    cc_b = _round_band(cc)
    lr_b = _round_band(lr)
    gra_b = _round_band(gra)
    overall_b = _round_band((ta_tr_b + cc_b + lr_b + gra_b) / 4.0)

    upgrades: list[dict[str, str]] = []
    for sent in sentences[:8]:
        upgraded = sent
        notes: list[str] = []
        for pat, repl, note in SENTENCE_UPGRADE_RULES:
            if re.search(pat, upgraded, flags=re.IGNORECASE):
                upgraded = re.sub(pat, repl, upgraded, flags=re.IGNORECASE)
                notes.append(note)
        for bad, good in INFORMAL_CONTRACTIONS.items():
            if re.search(r"\b" + re.escape(bad) + r"\b", upgraded, flags=re.IGNORECASE):
                clean_rep = good.split("/")[0].strip()
                upgraded = re.sub(r"\b" + re.escape(bad) + r"\b", clean_rep, upgraded, flags=re.IGNORECASE)
                notes.append(f"Thay '{bad}' bằng văn phong học thuật '{clean_rep}'.")
        if notes:
            upgrades.append({"original": sent, "upgraded": upgraded, "reason_vi": " ".join(notes)})
        elif len(sent.split()) < 10 and len(upgrades) < 4:
            upgrades.append(
                {
                    "original": sent,
                    "upgraded": sent.rstrip(".") + ", which directly shapes long-term outcomes.",
                    "reason_vi": "Câu hơi ngắn và đơn giản. Nối thêm mệnh đề quan hệ không xác định ', which...' để tăng điểm Grammatical Range.",
                }
            )

    if not upgrades and sentences:
        upgrades.append(
            {
                "original": sentences[0],
                "upgraded": sentences[0],
                "reason_vi": "Câu mở bài khá tự nhiên, cấu trúc rõ ràng. Hãy duy trì độ chính xác về collocation ở các đoạn thân bài.",
            }
        )

    strengths_vi = []
    if word_count >= min_words:
        strengths_vi.append(f"Đạt chuẩn độ dài ({word_count}/{min_words} từ), đủ không gian triển khai ý.")
    if len(paragraphs) >= 4:
        strengths_vi.append(f"Chia bố cục {len(paragraphs)} đoạn mạch lạc, dễ theo dõi.")
    if academic_hits >= 4:
        strengths_vi.append(f"Sử dụng được {academic_hits} từ vựng học thuật/miêu tả dữ liệu tốt.")
    if not strengths_vi:
        strengths_vi.append("Đã truyền đạt được ý chính; cần mở rộng câu phức và từ vựng học thuật.")

    improvements_vi = []
    if word_count < min_words:
        improvements_vi.append(f"Thiếu {min_words - word_count} từ so với mức tối thiểu {min_words} từ (dễ bị trừ điểm TA/TR).")
    if inline_errors:
        improvements_vi.append(f"Phát hiện {len(inline_errors)} lỗi từ vựng/ngữ pháp/văn mẫu cần sửa ở phần Red-Pen Clinic.")
    if complex_markers < 3:
        improvements_vi.append("Mật độ câu phức còn ít; hãy chèn thêm mệnh đề quan hệ (which/where), mệnh đề phân từ (V-ing/V-ed) hoặc While/Although.")

    return {
        "engine": "Offline NLP Examiner (0ms)",
        "mode": "writing",
        "word_count": word_count,
        "min_words": min_words,
        "paragraph_count": len(paragraphs),
        "sentence_count": len(sentences),
        "academic_vocab_count": academic_hits,
        "band_overall": overall_b,
        "band_ta_tr": ta_tr_b,
        "band_cc": cc_b,
        "band_lr": lr_b,
        "band_gra": gra_b,
        "criteria": {
            "TA/TR": ta_tr_b,
            "CC": cc_b,
            "LR": lr_b,
            "GRA": gra_b,
        },
        "inline_errors": sorted(inline_errors, key=lambda x: x["start"]),
        "upgrades": upgrades,
        "strengths_vi": strengths_vi,
        "improvements_vi": improvements_vi,
        "examiner_summary_vi": (
            f"Bài viết đạt ước lượng Band {overall_b:.1f} ({word_count} từ, {len(paragraphs)} đoạn). "
            + ("Đã đạt độ dài tiêu chuẩn. " if word_count >= min_words else f"Cần viết thêm ít nhất {min_words - word_count} từ. ")
            + (f"Có {len(inline_errors)} điểm cần chỉnh ở Red-Pen Clinic." if inline_errors else "Không phát hiện lỗi sáo rỗng hay viết tắt phổ biến.")
        ),
    }


def offline_evaluate_speaking(
    transcript: str,
    part: str = "Part 2",
    prompt: str = "",
    duration_sec: int = 60,
    model_answer: str = "",
) -> dict[str, Any]:
    clean = transcript.strip()
    words = re.findall(r"[A-Za-z']+", clean.lower())
    wc = len(words)
    dur = max(10, int(duration_sec or 60))
    wpm = round((wc / dur) * 60.0, 1)

    filler_words = ["um", "uh", "er", "erm", "ah", "like"]
    filler_count = sum(words.count(f) for f in filler_words)
    filler_count += len(re.findall(r"\byou know\b", clean.lower()))

    unique_ratio = len(set(words)) / max(1, wc)
    academic_hits = sum(1 for w in set(words) if w in ACADEMIC_WORDS or len(w) >= 8)

    pronunciation_match_pct = 78.0
    if model_answer:
        model_tokens = set(re.findall(r"[A-Za-z']+", model_answer.lower()))
        if model_tokens and words:
            overlap = len(set(words) & model_tokens) / min(len(model_tokens), max(8, len(set(words))))
            pronunciation_match_pct = round(min(98.0, 58.0 + overlap * 40.0), 1)
    elif wc >= 25:
        pronunciation_match_pct = round(min(95.0, 70.0 + unique_ratio * 25.0), 1)

    fc = 5.4
    if 115 <= wpm <= 170:
        fc += 1.6
    elif 90 <= wpm < 115 or 170 < wpm <= 195:
        fc += 1.0
    else:
        fc += 0.3
    fc -= min(1.2, filler_count * 0.25)

    lr = 5.3 + min(1.8, unique_ratio * 2.2) + min(1.2, academic_hits * 0.2)
    gra = 5.4 + min(1.8, len(re.findall(r"\b(which|because|although|when|if|since|actually|honestly)\b", clean.lower())) * 0.35)
    pr = 5.2 + (pronunciation_match_pct - 55.0) / 16.0

    if wc < 10:
        fc, lr, gra, pr = 4.0, 4.0, 4.0, 4.5

    fc_b, lr_b, gra_b, pr_b = _round_band(fc), _round_band(lr), _round_band(gra), _round_band(pr)
    overall = _round_band((fc_b + lr_b + gra_b + pr_b) / 4.0)

    tips_vi = []
    if wpm < 110:
        tips_vi.append(f"Tốc độ nói hiện tại ({wpm} từ/phút) hơi chậm; mục tiêu tự nhiên là 125–160 từ/phút.")
    elif wpm > 175:
        tips_vi.append(f"Tốc độ ({wpm} từ/phút) hơi nhanh dễ nuốt âm cuối; hãy ngắt nghỉ có chủ đích ở các cụm ý.")
    else:
        tips_vi.append(f"Nhịp độ nói ({wpm} từ/phút) rất tự nhiên, nằm trong vùng vàng 120–165 từ/phút.")

    if filler_count > 2:
        tips_vi.append(f"Phát hiện {filler_count} lần ngập ngừng ('um/uh/like'). Thay bằng 'Off the top of my head...' hoặc 'To be honest...'.")
    else:
        tips_vi.append("Kiểm soát từ đệm ngập ngừng tốt!")

    upgraded_sample = clean
    for bad, good in [("very good", "genuinely rewarding"), ("very happy", "over the moon"), ("a lot of", "a wealth of"), ("like", "such as")]:
        upgraded_sample = re.sub(r"\b" + bad + r"\b", good, upgraded_sample, flags=re.IGNORECASE)

    return {
        "engine": "Offline Speaking Coach (0ms)",
        "mode": "speaking",
        "word_count": wc,
        "wpm": wpm,
        "filler_count": filler_count,
        "pronunciation_match_pct": pronunciation_match_pct,
        "band_overall": overall,
        "band_fc": fc_b,
        "band_lr": lr_b,
        "band_gra": gra_b,
        "band_pr": pr_b,
        "criteria": {
            "FC": fc_b,
            "LR": lr_b,
            "GRA": gra_b,
            "PR": pr_b,
        },
        "tips_vi": tips_vi,
        "examiner_summary_vi": f"Speaking {part} ước lượng Band {overall:.1f} ({wpm} từ/phút, {filler_count} từ đệm).",
        "upgraded_transcript": upgraded_sample if upgraded_sample != clean else (
            "To be completely honest, " + clean[:1].lower() + clean[1:] if clean else ""
        ),
        "natural_fillers": [
            "Off the top of my head, I'd say...",
            "Looking back on it, what really stood out was...",
            "To be completely honest with you...",
        ],
    }


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", raw or "")
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


async def detect_ollama_models(ollama_url: str = "http://localhost:11434") -> dict[str, Any]:
    url = (ollama_url or "http://localhost:11434").rstrip("/") + "/api/tags"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                return {"online": True, "models": models}
    except Exception as exc:
        return {"online": False, "models": [], "error": str(exc)}
    return {"online": False, "models": []}


async def _call_external_llm(settings: dict[str, str], system_prompt: str, user_prompt: str) -> str | None:
    provider = settings.get("ai_provider", "offline")
    if not provider or provider == "offline":
        return None

    timeout = httpx.Timeout(25.0, connect=4.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "ollama":
                url = settings.get("ollama_url", "http://localhost:11434").rstrip("/") + "/api/chat"
                resp = await client.post(
                    url,
                    json={
                        "model": settings.get("ollama_model", "qwen2.5:3b"),
                        "stream": False,
                        "format": "json",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    return resp.json().get("message", {}).get("content")

            elif provider in ("groq", "openrouter", "huggingface", "openai", "custom"):
                if provider == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    key = settings.get("groq_api_key", "")
                    model = settings.get("groq_model", "llama-3.3-70b-versatile")
                elif provider == "openrouter":
                    url = "https://openrouter.ai/api/v1/chat/completions"
                    key = settings.get("openrouter_api_key", "")
                    model = settings.get("openrouter_model", "deepseek/deepseek-chat")
                elif provider == "huggingface":
                    url = "https://router.huggingface.co/v1/chat/completions"
                    key = settings.get("hf_api_key", "")
                    model = settings.get("hf_model", "Qwen/Qwen2.5-72B-Instruct")
                else:
                    url = settings.get("openai_base_url", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
                    key = settings.get("openai_api_key", "")
                    model = settings.get("openai_model", "gpt-4o-mini")

                if not key:
                    return None
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "temperature": 0.3,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    return resp.json()["choices"][0]["message"]["content"]

            elif provider == "gemini":
                key = settings.get("gemini_api_key", "")
                model = settings.get("gemini_model", "gemini-2.0-flash")
                if not key:
                    return None
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
                    },
                )
                if resp.status_code == 200:
                    cands = resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        if parts:
                            return parts[0].get("text")
    except Exception:
        return None
    return None


async def evaluate_writing(settings: dict[str, str], essay: str, task_type: str = "task2", prompt: str = "") -> dict[str, Any]:
    base = offline_evaluate_writing(essay, task_type, prompt)
    provider = settings.get("ai_provider", "offline")
    if provider != "offline" and essay.strip():
        sys_p = (
            f"You are {WRITING_RUBRIC['role']}. Criteria: {json.dumps(WRITING_RUBRIC['criteria'])}. "
            "Respond ONLY in valid JSON with keys: band_overall, band_ta_tr, band_cc, band_lr, band_gra, "
            "examiner_summary_vi, strengths_vi (array of concise Vietnamese strings), "
            "improvements_vi (array of concise Vietnamese strings), "
            "upgrades (array of {original, upgraded, reason_vi}). "
            "Upgrades MUST be natural, idiomatic Band 7.5-8.5 English with zero robotic AI cliches."
        )
        usr_p = f"Task: {task_type}\nPrompt: {prompt}\nEssay:\n{essay}"
        raw = await _call_external_llm(settings, sys_p, usr_p)
        parsed = _extract_json_block(raw) if raw else None
        if parsed and "band_overall" in parsed:
            ta_tr_b = _round_band(float(parsed.get("band_ta_tr", base["band_ta_tr"])))
            cc_b = _round_band(float(parsed.get("band_cc", base["band_cc"])))
            lr_b = _round_band(float(parsed.get("band_lr", base["band_lr"])))
            gra_b = _round_band(float(parsed.get("band_gra", base["band_gra"])))
            overall_b = _round_band(float(parsed.get("band_overall", base["band_overall"])))
            base.update(
                {
                    "engine": f"{provider.upper()} ({settings.get(provider + '_model', 'LLM')})",
                    "band_overall": overall_b,
                    "band_ta_tr": ta_tr_b,
                    "band_cc": cc_b,
                    "band_lr": lr_b,
                    "band_gra": gra_b,
                    "criteria": {"TA/TR": ta_tr_b, "CC": cc_b, "LR": lr_b, "GRA": gra_b},
                    "examiner_summary_vi": parsed.get("examiner_summary_vi", base["examiner_summary_vi"]),
                    "strengths_vi": parsed.get("strengths_vi") or base["strengths_vi"],
                    "improvements_vi": parsed.get("improvements_vi") or base["improvements_vi"],
                    "upgrades": parsed.get("upgrades") or base["upgrades"],
                }
            )
    return base


async def evaluate_speaking(
    settings: dict[str, str],
    transcript: str,
    part: str = "Part 2",
    prompt: str = "",
    duration_sec: int = 60,
    model_answer: str = "",
) -> dict[str, Any]:
    base = offline_evaluate_speaking(transcript, part, prompt, duration_sec, model_answer)
    provider = settings.get("ai_provider", "offline")
    if provider != "offline" and transcript.strip():
        sys_p = (
            f"You are {SPEAKING_RUBRIC['role']}. Criteria: {json.dumps(SPEAKING_RUBRIC['criteria'])}. "
            "Respond ONLY in valid JSON with keys: band_overall, band_fc, band_lr, band_gra, band_pr, "
            "examiner_summary_vi, tips_vi (array in sharp Vietnamese), upgraded_transcript (natural Band 7.5-8.5 English)."
        )
        usr_p = f"Part: {part}\nPrompt: {prompt}\nTranscript ({duration_sec}s):\n{transcript}"
        raw = await _call_external_llm(settings, sys_p, usr_p)
        parsed = _extract_json_block(raw) if raw else None
        if parsed and "band_overall" in parsed:
            fc_b = _round_band(float(parsed.get("band_fc", base["band_fc"])))
            lr_b = _round_band(float(parsed.get("band_lr", base["band_lr"])))
            gra_b = _round_band(float(parsed.get("band_gra", base["band_gra"])))
            pr_b = _round_band(float(parsed.get("band_pr", base["band_pr"])))
            overall_b = _round_band(float(parsed.get("band_overall", base["band_overall"])))
            base.update(
                {
                    "engine": f"{provider.upper()} ({settings.get(provider + '_model', 'LLM')})",
                    "band_overall": overall_b,
                    "band_fc": fc_b,
                    "band_lr": lr_b,
                    "band_gra": gra_b,
                    "band_pr": pr_b,
                    "criteria": {"FC": fc_b, "LR": lr_b, "GRA": gra_b, "PR": pr_b},
                    "examiner_summary_vi": parsed.get("examiner_summary_vi", base["examiner_summary_vi"]),
                    "tips_vi": parsed.get("tips_vi") or base["tips_vi"],
                    "upgraded_transcript": parsed.get("upgraded_transcript") or base["upgraded_transcript"],
                }
            )
    return base
