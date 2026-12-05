"""Zopalish Personalized Multi-Horizon Roadmap & Placement Persistence Engine.

Generates per-user, CEFR-calibrated, goal-aware study plans (30/40/90/180 or
custom 14–180 days), incorporates real user learning signals (`weak_topics`,
`srs_cards`, `writing_error_journal`), and persists placement history, drafts,
and custom roadmap settings cleanly via `cloud_db.user_progress`.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from typing import Any

VALID_CEFR = ("PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2")
VALID_GOALS = ("IELTS", "TOEIC", "APTIS", "CAMBRIDGE", "THPTQG", "COMMUNICATION", "ESP")
VALID_SKILLS = ("listening", "reading", "writing", "speaking", "grammar", "vocabulary")
VALID_AGE_GROUPS = ("preschool", "primary", "secondary", "university", "adult")
VALID_MINUTES = (15, 30, 45, 60)
PLAN_DAY_PRESETS = (30, 40, 90, 180)

SKILL_LABELS_VI: dict[str, str] = {
    "listening": "Nghe hiểu",
    "reading": "Đọc hiểu",
    "writing": "Viết học thuật",
    "speaking": "Nói & Phát âm",
    "grammar": "Ngữ pháp",
    "vocabulary": "Từ vựng SRS",
}

GOAL_LABELS_VI: dict[str, str] = {
    "IELTS": "IELTS Academic/General",
    "TOEIC": "TOEIC L&R / S&W",
    "APTIS": "Aptis ESOL (A1–C)",
    "CAMBRIDGE": "Cambridge A2 Key / B1",
    "THPTQG": "THPT Quốc gia & K12",
    "COMMUNICATION": "Giao tiếp & Phát âm chuẩn",
    "ESP": "Tiếng Anh chuyên ngành (ESP)",
}


def normalize_cefr(raw: str | None) -> str:
    val = (raw or "").strip().upper()
    if not val:
        return "A1"
    if val in ("PRE-A1", "PRE_A1", "PREA1"):
        return "PRE-A1"
    if val in VALID_CEFR:
        return val
    for c in VALID_CEFR:
        if val.startswith(c):
            return c
    return "A2"


def normalize_goal(raw: str | None) -> str:
    val = (raw or "IELTS").strip().upper()
    if val in VALID_GOALS:
        return val
    if "TOEIC" in val:
        return "TOEIC"
    if "APTIS" in val:
        return "APTIS"
    if "CAM" in val or "KET" in val or "PET" in val:
        return "CAMBRIDGE"
    if "THPT" in val or "K12" in val or "SCHOOL" in val:
        return "THPTQG"
    if "ESP" in val or "CHUYEN" in val or "CHUYÊN" in val or "BUSINESS" in val:
        return "ESP"
    if "COMM" in val or "GIAO" in val or "SPEAK" in val or "GENERAL" in val:
        return "COMMUNICATION"
    return "IELTS"


def normalize_skill(raw: str | None) -> str:
    val = (raw or "listening").strip().lower()
    if val in VALID_SKILLS:
        return val
    if "listen" in val or "nghe" in val:
        return "listening"
    if "read" in val or "đọc" in val:
        return "reading"
    if "writ" in val or "viết" in val:
        return "writing"
    if "speak" in val or "nói" in val or "pron" in val or "ipa" in val:
        return "speaking"
    if "gram" in val or "ngữ pháp" in val:
        return "grammar"
    if "voc" in val or "từ" in val:
        return "vocabulary"
    return "listening"


def normalize_age_group(raw: str | None) -> str:
    val = (raw or "adult").strip().lower()
    if val in VALID_AGE_GROUPS:
        return val
    if "mam" in val or "mầm" in val or "preschool" in val:
        return "preschool"
    if "tieu" in val or "tiểu" in val or "primary" in val:
        return "primary"
    if "thcs" in val or "thpt" in val or "secondary" in val or "school" in val:
        return "secondary"
    if "dai" in val or "đại" in val or "uni" in val:
        return "university"
    return "adult"


def normalize_minutes(raw: Any) -> int:
    try:
        m = int(raw)
    except Exception:
        return 30
    return min(VALID_MINUTES, key=lambda x: abs(x - m))


def normalize_plan_days(raw: Any) -> int:
    try:
        d = int(raw)
    except Exception:
        return 30
    return max(14, min(180, d))


async def collect_user_learning_signals(cloud_db: Any, uid: str) -> dict[str, Any]:
    """Gather real per-user weak topics, SRS due/mastered counts, and writing error journal stats."""
    today = date.today().isoformat()
    weak_rows: list[dict[str, Any]] = []
    try:
        weak_rows = await cloud_db.query_all(
            "SELECT tag, label_vi, miss_count, total_attempts FROM weak_topics WHERE user_id = ? ORDER BY miss_count DESC, total_attempts DESC LIMIT 5",
            (uid,),
        )
    except Exception:
        weak_rows = []

    srs_due = 0
    srs_mastered = 0
    srs_total = 0
    try:
        srs_rows = await cloud_db.query_all(
            "SELECT status, COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? GROUP BY status",
            (uid,),
        )
        for r in srs_rows:
            cnt = int(r.get("cnt") or 0)
            srs_total += cnt
            if str(r.get("status") or "") == "mastered":
                srs_mastered = cnt
        due_row = await cloud_db.query_one(
            "SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ? AND next_review_date <= ?",
            (uid, today),
        )
        srs_due = int((due_row or {}).get("cnt") or 0)
    except Exception:
        pass

    writing_errors_unresolved = 0
    writing_errors_total = 0
    recent_error_modes: list[str] = []
    try:
        wej_rows = await cloud_db.query_all(
            "SELECT resolved, mode FROM writing_error_journal WHERE owner_id = ? ORDER BY updated_at DESC LIMIT 100",
            (uid,),
        )
        writing_errors_total = len(wej_rows)
        for r in wej_rows:
            if int(r.get("resolved") or 0) == 0:
                writing_errors_unresolved += 1
                m = str(r.get("mode") or "").strip()
                if m and m not in recent_error_modes:
                    recent_error_modes.append(m)
    except Exception:
        # Table may not exist yet if user hasn't opened Writing Journal; fail safely.
        pass

    weak_topics = [
        {
            "tag": str(r.get("tag") or ""),
            "label_vi": str(r.get("label_vi") or r.get("tag") or ""),
            "miss_count": int(r.get("miss_count") or 0),
        }
        for r in weak_rows
        if r.get("tag")
    ]

    return {
        "weak_topics": weak_topics,
        "top_weak_topic": weak_topics[0]["label_vi"] if weak_topics else "",
        "srs_due_count": srs_due,
        "srs_mastered_count": srs_mastered,
        "srs_total_cards": srs_total,
        "writing_errors_unresolved": writing_errors_unresolved,
        "writing_errors_total": writing_errors_total,
        "recent_error_modes": recent_error_modes[:3],
    }


def _skill_module_blueprint(
    skill: str,
    cefr: str,
    goal: str,
    age_group: str,
    mins: int,
    signals: dict[str, Any] | None = None,
    day_num: int = 1,
) -> dict[str, Any]:
    """Map a focus skill to an authentic Zopalish route, tasks, and Zopa tip."""
    sprint = max(10, round(mins * 0.45))
    drill = max(5, mins - sprint)
    sig = signals or {}
    srs_due = int(sig.get("srs_due_count") or 0)
    wej_open = int(sig.get("writing_errors_unresolved") or 0)
    top_weak = str(sig.get("top_weak_topic") or "").strip()

    if age_group == "preschool" and skill in ("vocabulary", "speaking", "listening"):
        return {
            "route": "preschool",
            "query": "",
            "area": "Mầm non Phonics 0.65x",
            "tasks": [
                f"Nghe phát âm chậm 0.65x & chạm thẻ hình chủ đề ({sprint} phút)",
                f"Hát nhẩm bài hát Phonics & ghép tranh tương tác ({drill} phút)",
                "Nhận huy hiệu ngôi sao nhẹ nhàng cùng Zopa",
            ],
            "tip": "Chỉ cần nghe và lặp lại thật vui, không cần vội vàng đâu nhé!",
        }

    if goal == "THPTQG" and skill in ("reading", "grammar") and age_group in ("primary", "secondary"):
        return {
            "route": "k12",
            "query": "stage=primary" if age_group == "primary" else "stage=secondary",
            "area": "Giáo trình Global Success K12",
            "tasks": [
                f"Học trọng tâm Unit trình độ {cefr} theo 5 bước ({sprint} phút)",
                f"Hoàn thành bài tập trắc nghiệm & đọc hiểu chuẩn Unit ({drill} phút)",
                "Ghi chú cấu trúc mới vào Sổ tay cá nhân",
            ],
            "tip": "Đọc kỹ mục tiêu Unit trước khi làm bài tập sẽ giúp nhớ lâu gấp đôi!",
        }

    if skill == "listening":
        return {
            "route": "video",
            "query": "",
            "area": "Video Shadowing & Nghe chép chính tả",
            "tasks": [
                f"Nghe video cấp độ {cefr} không nhìn phụ đề lần đầu ({sprint} phút)",
                f"Hoàn thành 10 câu Nghe chép chính tả (Dictation) & lặp lại A-B ({drill} phút)",
                "Lưu 5 cụm từ nối âm hay nhất vào bộ nhớ SRS",
            ],
            "tip": "Dùng phím tắt A-B loop cho đoạn khó nghe để tai quen ngữ điệu tự nhiên.",
        }
    if skill == "reading":
        return {
            "route": "stories",
            "query": "",
            "area": f"Đọc hiểu song ngữ & Paraphrase ({cefr})",
            "tasks": [
                f"Đọc 1 chương truyện song ngữ hoặc bài đọc {goal} mức {cefr} ({sprint} phút)",
                f"Tra nghĩa ngay trên đoạn văn & ghi chú 6 từ khóa học thuật ({drill} phút)",
                "Tóm tắt ý chính trong 2 câu ngắn bằng tiếng Anh",
            ],
            "tip": "Tìm từ khóa đồng nghĩa (paraphrase) trước khi nhìn đáp án để tránh bẫy!",
        }
    if skill == "writing":
        err_hint = (
            f"Ôn & sửa {wej_open} lỗi đang mở trong Sổ lỗi sai Writing"
            if wej_open > 0
            else "Xem lại Sổ lỗi sai tự động để không lặp lỗi chia thì/mạo từ"
        )
        return {
            "route": "writing",
            "query": "tab=academy",
            "area": f"Writing Academy & Red-Pen ({cefr})",
            "tasks": [
                f"Viết từng câu theo khung dàn ý mức {cefr} ({sprint} phút)",
                f"Luyện 5 câu Biến đổi cấu trúc (Transformations) ({drill} phút)",
                err_hint,
            ],
            "tip": "Một đoạn văn ngắn 4–5 câu chắc ngữ pháp giá trị hơn đoạn dài nhưng sai thì!",
        }
    if skill == "speaking":
        use_ai_tutor = (day_num % 2 == 0) or goal in ("COMMUNICATION", "ESP")
        if use_ai_tutor:
            return {
                "route": "ai_tutor",
                "query": "",
                "area": f"Gia sư AI Hội thoại & Phản xạ ({cefr})",
                "tasks": [
                    f"Thực hành hội thoại tình huống thực tế cùng Gia sư AI ({sprint} phút)",
                    f"Nhờ AI chấm phản xạ và chỉnh câu tự nhiên hơn ({drill} phút)",
                    "Lưu 3 mẫu câu nói trôi chảy vào Sổ tay cá nhân",
                ],
                "tip": "Nói trọn cả cụm từ theo ngữ cảnh thay vì dịch từng chữ rời nhé!",
            }
        return {
            "route": "pronunciation",
            "query": "",
            "area": "Phòng 44 âm IPA & Phản xạ nói",
            "tasks": [
                f"Luyện 2 cặp âm dễ nhầm trên sơ đồ khẩu hình IPA ({sprint} phút)",
                f"Ghi âm tự đối chiếu & luyện hội thoại ngắn ({drill} phút)",
                "Chú ý trọng âm từ và âm cuối (/s/, /t/, /ed/)",
            ],
            "tip": "Nói chậm, tròn âm cuối trước — tốc độ tự nhiên sẽ đến sau vài ngày!",
        }
    if skill == "grammar":
        weak_line = (
            f"Ưu tiên vá lỗ hổng chuyên đề: {top_weak} ({sprint} phút)"
            if top_weak
            else f"Nắm vững công thức & ví dụ song ngữ chuyên đề {cefr} ({sprint} phút)"
        )
        return {
            "route": "vocab_grammar",
            "query": "tab=grammar",
            "area": f"Chuyên đề Ngữ pháp cốt lõi ({cefr})",
            "tasks": [
                weak_line,
                f"Giải 12 câu bài tập trọng tâm và đọc giải thích chi tiết ({drill} phút)",
                "Đặt 2 câu ví dụ về cuộc sống hằng ngày",
            ],
            "tip": "Hiểu bản chất thời điểm xảy ra hành động giúp chọn đúng thì rất nhanh.",
        }

    srs_line = (
        f"Ôn {srs_due} thẻ SM-2 đến hạn + nạp 8 từ cốt lõi {cefr} ({sprint} phút)"
        if srs_due > 0
        else f"Ôn thẻ SM-2 đến hạn + nạp 10 từ cốt lõi {cefr} ({sprint} phút)"
    )
    return {
        "route": "vocab_grammar",
        "query": "tab=srs",
        "area": f"Từ vựng SRS thông minh ({cefr})",
        "tasks": [
            srs_line,
            f"Nghe phát âm UK/US và đọc ví dụ đa nghĩa ({drill} phút)",
            "Dùng 3 từ vừa học vào câu tự đặt",
        ],
        "tip": "Ôn nhẹ đúng thời điểm SM-2 nhắc giúp ghi nhớ dài hạn mà không nhồi nhét.",
    }


def _goal_module_blueprint(goal: str, cefr: str, mins: int, age_group: str) -> dict[str, Any]:
    sprint = max(12, round(mins * 0.6))
    review = max(5, mins - sprint)
    if age_group == "preschool":
        return {
            "route": "preschool",
            "query": "",
            "focus": "phonics",
            "area": "Khám phá Mầm non & Truyện tranh",
            "tasks": [
                f"Chơi thẻ tranh 32 chủ đề + nghe âm chậm 0.65x ({sprint} phút)",
                f"Xem truyện minh họa tương tác và hát theo giai điệu ({review} phút)",
            ],
            "tip": "Học mà chơi — Zopa luôn vỗ vây cổ vũ mỗi khi bé chạm thẻ mới!",
        }
    goal_map: dict[str, dict[str, Any]] = {
        "IELTS": {
            "route": "ielts",
            "query": "",
            "focus": "ielts",
            "area": f"Phòng luyện IELTS ({cefr})",
            "tasks": [
                f"Làm 1 bài Reading/Listening IELTS phân mảnh theo năng lực {cefr} ({sprint} phút)",
                f"Phân tích transcript & lỗi sai từng câu chi tiết ({review} phút)",
                "Lưu từ vựng học thuật vào bộ thẻ SRS",
            ],
            "tip": "Ở chế độ Luyện tập, hãy bật giải thích chi tiết sau mỗi câu để tiến bộ nhanh.",
        },
        "TOEIC": {
            "route": "toeic",
            "query": "",
            "focus": "toeic",
            "area": f"Phòng luyện TOEIC L&R ({cefr})",
            "tasks": [
                f"Luyện 1 phần Part 1–7 TOEIC chuẩn hình ảnh/audio thật ({sprint} phút)",
                f"Đối chiếu bẫy từ đồng âm và từ vựng công sở ({review} phút)",
                "Kiểm tra tốc độ xử lý câu hỏi ngắn gọn",
            ],
            "tip": "Part 2 & Part 5 quyết định tốc độ toàn bài — tập nhận diện từ khóa hỏi Wh-!",
        },
        "APTIS": {
            "route": "aptis",
            "query": "",
            "focus": "aptis",
            "area": f"Phòng luyện Aptis ESOL ({cefr})",
            "tasks": [
                f"Thực hành Core Grammar & Vocabulary (25+25) hoặc Reading/Listening ({sprint} phút)",
                f"Luyện nói/viết ngắn theo đúng cấu trúc Aptis ({review} phút)",
                "Tổng hợp cụm cố định (collocations) thường gặp",
            ],
            "tip": "Aptis chú trọng collocation tự nhiên — ghi chú cặp động từ + danh từ nhé.",
        },
        "CAMBRIDGE": {
            "route": "cambridge",
            "query": "",
            "focus": "cambridge",
            "area": f"Cambridge English ({cefr})",
            "tasks": [
                f"Hoàn thành 1 kỹ năng Cambridge A2 Key / B1 chuẩn ({sprint} phút)",
                f"Nghe lại audio trọng tâm và luyện phát âm câu ngắn ({review} phút)",
                "Ôn nhanh từ vựng chủ đề đời sống",
            ],
            "tip": "Đọc kỹ hướng dẫn số lượng từ tối đa ở phần điền từ Cambridge.",
        },
        "THPTQG": {
            "route": "k12",
            "query": "stage=secondary",
            "focus": "k12",
            "area": "K12 & Đề chuẩn THPT Quốc gia",
            "tasks": [
                f"Ôn Unit Global Success trọng tâm + làm đề ngắn ({sprint} phút)",
                f"Thực hành câu hỏi viết lại câu & tìm lỗi sai ({review} phút)",
                "Chốt lại kiến thức trọng âm và phát âm đuôi",
            ],
            "tip": "Gom nhóm câu viết lại câu theo 6 cấu trúc hay ra đề nhất!",
        },
        "ESP": {
            "route": "ai_tutor",
            "query": "",
            "focus": "speaking",
            "area": f"Tiếng Anh chuyên ngành & Công việc ({cefr})",
            "tasks": [
                f"Đóng vai họp chuyên môn / thuyết trình với Gia sư AI ({sprint} phút)",
                f"Nạp 10 thuật ngữ chuyên ngành vào bộ nhớ SRS ({review} phút)",
                "Viết email chuyên nghiệp ngắn gọn (4–6 câu)",
            ],
            "tip": "Tập trung cụm thuật ngữ công việc cốt lõi trước khi mở rộng câu phức.",
        },
        "COMMUNICATION": {
            "route": "ai_tutor",
            "query": "",
            "focus": "speaking",
            "area": "Hội thoại AI & Tiếng Anh đời sống",
            "tasks": [
                f"Đóng vai tình huống với Gia sư AI & English Life Simulator ({sprint} phút)",
                f"Luyện nhịp điệu ngữ điệu tự nhiên qua Karaoke/Podcast ({review} phút)",
                "Lưu 4 mẫu câu phản xạ hay dùng ngay hôm nay",
            ],
            "tip": "Nói trọn cả cụm từ thay vì ghép từng từ rời sẽ giúp câu nghe rất tự nhiên.",
        },
    }
    return goal_map.get(goal, goal_map["IELTS"])


def _phase_info(day_num: int, total_days: int) -> tuple[str, str]:
    ratio = day_num / max(1, total_days)
    if ratio <= 0.34:
        return "foundation", "Giai đoạn 1: Xây nền tảng & Vá lỗ hổng"
    if ratio <= 0.72:
        return "acceleration", "Giai đoạn 2: Tăng tốc phản xạ & Thực chiến"
    return "mastery", "Giai đoạn 3: Tổng hợp & Bứt phá mục tiêu"


def build_personalized_roadmap(
    *,
    cefr_level: str = "",
    target_exam: str = "IELTS",
    daily_minutes: int = 30,
    weakest_skill: str = "listening",
    age_group: str = "adult",
    plan_days: int = 30,
    base_days: list[dict[str, Any]] | None = None,
    learning_signals: dict[str, Any] | None = None,
    is_assessed: bool | None = None,
) -> dict[str, Any]:
    """Generate a tailored N-day (14..180, default 30) curriculum overlay for one learner."""
    raw_cefr = (cefr_level or "").strip()
    assessed = bool(raw_cefr) if is_assessed is None else bool(is_assessed)
    cefr = normalize_cefr(raw_cefr or "A2")
    goal = normalize_goal(target_exam)
    weak = normalize_skill(weakest_skill)
    age = normalize_age_group(age_group)
    mins = normalize_minutes(daily_minutes)
    total_days = normalize_plan_days(plan_days)
    signals = learning_signals or {}

    cefr_progression = ["PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2"]
    cur_idx = cefr_progression.index(cefr)
    next_cefr = cefr_progression[min(len(cefr_progression) - 1, cur_idx + 1)]

    other_skills = [s for s in VALID_SKILLS if s != weak]
    base_map = {int(d["day_number"]): d for d in (base_days or []) if d.get("day_number")}

    days: list[dict[str, Any]] = []
    phase_counts: dict[str, dict[str, Any]] = {}

    for day_num in range(1, total_days + 1):
        week = ((day_num - 1) // 7) + 1
        phase_day = (day_num - 1) % 10
        phase_key, phase_label_vi = _phase_info(day_num, total_days)
        day_cefr = cefr if day_num <= int(total_days * 0.67) else next_cefr

        p_entry = phase_counts.setdefault(
            phase_key,
            {"id": phase_key, "label_vi": phase_label_vi, "start_day": day_num, "end_day": day_num, "days_count": 0},
        )
        p_entry["end_day"] = day_num
        p_entry["days_count"] += 1

        is_milestone = (day_num % 7 == 0) or (day_num == total_days)
        if is_milestone:
            goal_bp = _goal_module_blueprint(goal, day_cefr, mins, age)
            is_final = day_num == total_days
            focus_skill = goal_bp["focus"]
            priority_badge = "Tổng kết chặng" if is_final else f"Kiểm tra Tuần {week}"
            title_vi = (
                f"Ngày {day_num}: Tổng kết {total_days} ngày {GOAL_LABELS_VI[goal]}"
                if is_final
                else f"Ngày {day_num}: Cột mốc Tuần {week} · {SKILL_LABELS_VI[weak]} & {goal}"
            )
            subtitle_vi = (
                f"Đánh giá lại mức {day_cefr}, đối chiếu tiến bộ {SKILL_LABELS_VI[weak]} và mở khóa mục tiêu {next_cefr}."
            )
            tasks = [
                f"Làm bài đánh giá tổng hợp {GOAL_LABELS_VI[goal]} ({max(15, round(mins * 0.6))} phút)",
                f"Kiểm tra lại các điểm yếu {SKILL_LABELS_VI[weak]} trong Tuần {week}",
                "Tự thưởng phút thư giãn cùng Zopa Sanctuary",
            ]
            target_route = "roadmap" if is_final else goal_bp["route"]
            target_query = "tab=placement" if is_final else goal_bp["query"]
            zopa_tip = (
                f"Hoàn thành xuất sắc hành trình {total_days} ngày! Hãy làm lại bài kiểm tra để thấy bước nhảy CEFR của bạn."
                if is_final
                else "Kiểm tra giữa chặng không để áp lực điểm số — chỉ để điều chỉnh hướng đi thật chuẩn!"
            )
        elif phase_day in (0, 2, 5, 8):
            bp = _skill_module_blueprint(weak, day_cefr, goal, age, mins, signals=signals, day_num=day_num)
            focus_skill = weak
            priority_badge = "Ưu tiên khắc phục"
            title_vi = f"Ngày {day_num}: Tăng cường {SKILL_LABELS_VI[weak]} ({day_cefr})"
            subtitle_vi = f"{bp['area']} · Khung {mins} phút cá nhân hóa theo điểm yếu {SKILL_LABELS_VI[weak]}."
            tasks = bp["tasks"]
            target_route = bp["route"]
            target_query = bp["query"]
            zopa_tip = bp["tip"]
        elif phase_day in (1, 4, 7):
            bp = _goal_module_blueprint(goal, day_cefr, mins, age)
            focus_skill = bp["focus"]
            priority_badge = f"Mục tiêu {goal}"
            title_vi = f"Ngày {day_num}: Thực chiến {GOAL_LABELS_VI[goal]}"
            subtitle_vi = f"{bp['area']} · Trọng tâm nâng trình độ {cefr} -> {next_cefr}."
            tasks = bp["tasks"]
            target_route = bp["route"]
            target_query = bp["query"]
            zopa_tip = bp["tip"]
        else:
            sup_skill = other_skills[(day_num + week) % len(other_skills)]
            bp = _skill_module_blueprint(sup_skill, day_cefr, goal, age, mins, signals=signals, day_num=day_num)
            focus_skill = sup_skill
            priority_badge = "Cân bằng kỹ năng"
            title_vi = f"Ngày {day_num}: Củng cố {SKILL_LABELS_VI[sup_skill]}"
            subtitle_vi = f"{bp['area']} · Giữ nhịp đều {mins} phút giúp kiến thức liên kết chặt chẽ."
            tasks = bp["tasks"]
            target_route = bp["route"]
            target_query = bp["query"]
            zopa_tip = bp["tip"]

        base_row = base_map.get(day_num, {})
        days.append(
            {
                "id": base_row.get("id", day_num),
                "day_number": day_num,
                "week": week,
                "phase": phase_key,
                "phase_label_vi": phase_label_vi,
                "cefr": day_cefr,
                "focus_skill": focus_skill,
                "title_vi": title_vi,
                "subtitle_vi": subtitle_vi,
                "estimated_minutes": mins,
                "tasks_json": json.dumps(tasks, ensure_ascii=False),
                "target_route": target_route,
                "target_query": target_query,
                "priority_badge": priority_badge,
                "zopa_tip_vi": zopa_tip,
                "is_personalized": True,
            }
        )

    phases = list(phase_counts.values())

    return {
        "config": {
            "cefr_level": cefr if assessed else "",
            "curriculum_cefr": cefr,
            "is_assessed": assessed,
            "target_exam": goal,
            "daily_minutes": mins,
            "plan_days": total_days,
            "weakest_skill": weak,
            "age_group": age,
            "next_cefr_target": next_cefr,
            "weakest_skill_vi": SKILL_LABELS_VI[weak],
            "goal_label_vi": GOAL_LABELS_VI[goal],
            "phases": phases,
            "learning_signals": signals,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        "phases": phases,
        "days": days,
    }


async def save_placement_result(cloud_db: Any, uid: str, mode: str, report: dict[str, Any]) -> dict[str, Any]:
    """Persist a user's latest placement result AND append to per-user placement_history."""
    is_preschool = mode == "preschool_readiness" or (
        report.get("certified_cefr") is False and not str(report.get("overall_cefr") or report.get("cefr_level") or "").strip()
    )
    cefr = "" if is_preschool else normalize_cefr(str(report.get("overall_cefr") or report.get("cefr_level") or "A2"))
    weakest = normalize_skill(str(report.get("weakest_skill") or "listening"))
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    history_id = f"ph_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"

    record: dict[str, Any] = {
        "history_id": history_id,
        "mode": mode,
        "pathway": report.get("pathway") or mode,
        "age_group": report.get("age_group") or ("preschool" if is_preschool else "adult"),
        "goal": report.get("goal") or "general",
        "certified_cefr": bool(report.get("certified_cefr", False)),
        "cefr_level": cefr,
        "display_cefr": report.get("display_cefr") or cefr,
        "overall_band": report.get("overall_band"),
        "toeic_estimate": report.get("toeic_estimate"),
        "score": report.get("score"),
        "total": report.get("total"),
        "readiness_badge": report.get("readiness_badge"),
        "readiness_level": report.get("readiness_level"),
        "weakest_skill": weakest,
        "weakest_skill_vi": SKILL_LABELS_VI.get(weakest, weakest),
        "skills": report.get("skills"),
        "confidence": report.get("confidence"),
        "confidence_vi": report.get("confidence_vi"),
        "strengths": report.get("strengths") or [],
        "weaknesses": report.get("weaknesses") or [],
        "common_errors": report.get("common_errors") or [],
        "limitations_vi": report.get("limitations_vi") or "",
        "recommendation_vi": report.get("recommendation_vi") or report.get("recommended_focus") or "",
        "completed_at": report.get("completed_at") or now_s,
    }

    best_num = float(report.get("overall_band") or report.get("score") or 0)
    payload_json = json.dumps(record, ensure_ascii=False)
    await cloud_db.ensure_user(uid)

    # 1. Upsert latest snapshot
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'placement_result', 'latest', 1, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = excluded.best_score,
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, best_num, payload_json, now_s),
    )

    # 2. Append chronological entry in placement_history
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'placement_history', ?, 1, ?, ?, ?)
        """,
        (uid, history_id, best_num, payload_json, now_s),
    )
    return record


async def get_latest_placement(cloud_db: Any, uid: str) -> dict[str, Any] | None:
    """Fetch a user's latest placement report (adult CEFR or preschool readiness) if available."""
    row = await cloud_db.query_one(
        "SELECT meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'placement_result' AND item_key = 'latest'",
        (uid,),
    )
    if not row:
        return None
    try:
        parsed = json.loads(row.get("meta_json") or "{}")
        if isinstance(parsed, dict) and (parsed.get("cefr_level") or parsed.get("mode") == "preschool_readiness"):
            return parsed
    except Exception:
        return None
    return None


async def get_placement_history(cloud_db: Any, uid: str, limit: int = 30) -> list[dict[str, Any]]:
    """Return chronological per-user placement history (newest first)."""
    rows = await cloud_db.query_all(
        "SELECT item_key, meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'placement_history' ORDER BY id DESC LIMIT ?",
        (uid, max(1, min(100, int(limit or 30)))),
    )
    history: list[dict[str, Any]] = []
    for row in rows:
        try:
            parsed = json.loads(row.get("meta_json") or "{}")
            if isinstance(parsed, dict):
                parsed.setdefault("history_id", row.get("item_key"))
                parsed.setdefault("completed_at", row.get("updated_at"))
                history.append(parsed)
        except Exception:
            continue
    return history


async def save_placement_draft(cloud_db: Any, uid: str, draft: dict[str, Any]) -> dict[str, Any]:
    """Persist per-user autosave/resume draft for comprehensive placement."""
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean = dict(draft or {})
    clean["updated_at"] = now_s
    await cloud_db.ensure_user(uid)
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'placement_draft', 'full_4skills', 0, 0, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, json.dumps(clean, ensure_ascii=False), now_s),
    )
    return clean


async def get_placement_draft(cloud_db: Any, uid: str) -> dict[str, Any] | None:
    """Load per-user autosaved comprehensive placement draft."""
    row = await cloud_db.query_one(
        "SELECT meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'placement_draft' AND item_key = 'full_4skills'",
        (uid,),
    )
    if not row:
        return None
    try:
        parsed = json.loads(row.get("meta_json") or "{}")
        if isinstance(parsed, dict) and parsed:
            parsed.setdefault("updated_at", row.get("updated_at"))
            return parsed
    except Exception:
        return None
    return None


async def clear_placement_draft(cloud_db: Any, uid: str) -> None:
    await cloud_db.execute(
        "DELETE FROM user_progress WHERE user_id = ? AND kind = 'placement_draft' AND item_key = 'full_4skills'",
        (uid,),
    )


async def save_user_plan_config(
    cloud_db: Any,
    uid: str,
    profile: dict[str, Any] | None,
    config: dict[str, Any],
    base_days: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate and persist a user's customized N-day roadmap plan."""
    prof = profile or {}
    signals = await collect_user_learning_signals(cloud_db, uid)
    raw_cefr = str(config.get("cefr_level") if config.get("cefr_level") is not None else (prof.get("cefr_level") or ""))
    plan = build_personalized_roadmap(
        cefr_level=raw_cefr,
        target_exam=str(config.get("target_exam") or prof.get("target_exam") or "IELTS"),
        daily_minutes=config.get("daily_minutes", 30),
        weakest_skill=str(config.get("weakest_skill") or "listening"),
        age_group=str(config.get("age_group") or "adult"),
        plan_days=config.get("plan_days", 30),
        base_days=base_days,
        learning_signals=signals,
        is_assessed=bool(raw_cefr.strip()),
    )
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await cloud_db.ensure_user(uid)
    await cloud_db.execute(
        """
        INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
        VALUES (?, 'roadmap_plan', 'active', 1, ?, ?, ?)
        ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
            completed = 1,
            best_score = excluded.best_score,
            meta_json = excluded.meta_json,
            updated_at = excluded.updated_at
        """,
        (uid, float(plan["config"]["daily_minutes"]), json.dumps(plan, ensure_ascii=False), now_s),
    )
    return plan


async def get_or_build_user_plan(
    cloud_db: Any,
    uid: str,
    profile: dict[str, Any] | None,
    base_days: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return user's saved personalized plan (with fresh learning signals) or build one seamlessly."""
    signals = await collect_user_learning_signals(cloud_db, uid)
    row = await cloud_db.query_one(
        "SELECT meta_json FROM user_progress WHERE user_id = ? AND kind = 'roadmap_plan' AND item_key = 'active'",
        (uid,),
    )
    if row:
        try:
            parsed = json.loads(row.get("meta_json") or "{}")
            if isinstance(parsed, dict) and isinstance(parsed.get("days"), list) and len(parsed["days"]) >= 14:
                cfg = parsed.setdefault("config", {})
                cfg["learning_signals"] = signals
                return parsed
        except Exception:
            pass

    prof = profile or {}
    latest = await get_latest_placement(cloud_db, uid)
    assessed_cefr = str((latest or {}).get("cefr_level") or prof.get("cefr_level") or "").strip()
    cfg = {
        "cefr_level": assessed_cefr,
        "target_exam": prof.get("target_exam") or "IELTS",
        "daily_minutes": 30,
        "plan_days": 30,
        "weakest_skill": (latest or {}).get("weakest_skill") or "listening",
        "age_group": (latest or {}).get("age_group") or "adult",
    }
    return build_personalized_roadmap(
        cefr_level=str(cfg["cefr_level"]),
        target_exam=str(cfg["target_exam"]),
        daily_minutes=int(cfg["daily_minutes"]),
        weakest_skill=str(cfg["weakest_skill"]),
        age_group=str(cfg["age_group"]),
        plan_days=int(cfg["plan_days"]),
        base_days=base_days,
        learning_signals=signals,
        is_assessed=bool(assessed_cefr),
    )
