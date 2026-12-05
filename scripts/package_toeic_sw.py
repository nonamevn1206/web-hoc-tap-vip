"""Publish independently authored TOEIC Speaking (11 tasks) and TOEIC Writing (8 tasks) practice sets."""
import hashlib
import json
from pathlib import Path
import sqlite3
import wave

ROOT = Path(__file__).resolve().parents[1]

PHOTOS = {
    "coffee": {
        "url": "/assets/v05/photos/coffee.png",
        "credit": "Rachel Michetti / Pikolo Espresso Bar",
        "license": "CC0-1.0",
        "source": "https://scikit-image.org/docs/stable/api/skimage.data.html",
    },
    "cat": {
        "url": "/assets/v05/photos/chelsea.png",
        "credit": "Stefan van der Walt",
        "license": "CC0-1.0",
        "source": "https://scikit-image.org/docs/stable/api/skimage.data.html",
    },
    "brick": {
        "url": "/assets/v05/photos/brick.png",
        "credit": "CC0Textures (Bricks25)",
        "license": "CC0-1.0",
        "source": "https://scikit-image.org/docs/stable/api/skimage.data.html",
    },
    "grass": {
        "url": "/assets/v05/photos/grass.png",
        "credit": "linolafett / Grass-01",
        "license": "CC0-1.0",
        "source": "https://scikit-image.org/docs/stable/api/skimage.data.html",
    },
}

CONFERENCE_SCHEDULE_HTML = (
    "<table class='w-full text-xs border-collapse border border-slate-500/30 mt-2'>"
    "<thead><tr class='bg-slate-500/10'><th class='p-2 border border-slate-500/20 text-left'>Time</th>"
    "<th class='p-2 border border-slate-500/20 text-left'>Session</th>"
    "<th class='p-2 border border-slate-500/20 text-left'>Location &amp; Fee</th></tr></thead>"
    "<tbody>"
    "<tr><td class='p-2 border border-slate-500/20'>09:00 – 10:00</td><td class='p-2 border border-slate-500/20'>Opening Keynote: Sustainable Logistics</td><td class='p-2 border border-slate-500/20'>Main Hall A · Included</td></tr>"
    "<tr><td class='p-2 border border-slate-500/20'>13:30 – 15:00</td><td class='p-2 border border-slate-500/20'>Data Analytics Workshop</td><td class='p-2 border border-slate-500/20'>Lab 204 · $25 extra fee</td></tr>"
    "<tr><td class='p-2 border border-slate-500/20'>14:15 – 15:30</td><td class='p-2 border border-slate-500/20'>Supplier Speed-Networking</td><td class='p-2 border border-slate-500/20'>Harbor Lounge · Standard pass</td></tr>"
    "<tr><td class='p-2 border border-slate-500/20'>16:00 – 17:15</td><td class='p-2 border border-slate-500/20'>Regional Founders Meetup</td><td class='p-2 border border-slate-500/20'>Room 108 · Standard pass</td></tr>"
    "</tbody></table>"
)


def build_toeic_speaking() -> tuple:
    prompts = json.loads(Path(__file__).with_name("toeic_speaking_prompts.json").read_text(encoding="utf-8"))
    assert len(prompts) == 11
    audio_dir = ROOT / "web_portal" / "assets" / "toeic-speaking"

    specs = [
        (1, "Read a text aloud", 45, 45, [], "Attention passengers on the 8:15 express train to Harbor Station. Please move away from the yellow safety line as the train approaches Platform 3.", ""),
        (2, "Read a text aloud", 45, 45, [], "Thank you for visiting the Greenleaf Design Studio. Our showroom will close at 6 PM today for a private lighting workshop and reopen tomorrow at 9 AM.", ""),
        (3, "Describe a picture", 45, 30, [PHOTOS["coffee"]], "", ""),
        (4, "Describe a picture", 45, 30, [PHOTOS["cat"]], "", ""),
        (5, "Respond to questions", 3, 15, [], "", ""),
        (6, "Respond to questions", 3, 15, [], "", ""),
        (7, "Respond to questions", 3, 30, [], "", ""),
        (8, "Respond using provided information", 3, 15, [], "", CONFERENCE_SCHEDULE_HTML),
        (9, "Respond using provided information", 3, 15, [], "", CONFERENCE_SCHEDULE_HTML),
        (10, "Respond using provided information", 3, 30, [], "", CONFERENCE_SCHEDULE_HTML),
        (11, "Express an opinion", 45, 60, [], "", ""),
    ]

    questions = []
    for idx, (num, task_label, prep_s, resp_s, photos, passage, sched_html) in enumerate(specs):
        text = prompts[idx]
        fname = hashlib.sha256(text.encode("utf-8")).hexdigest() + ".wav"
        wav_path = audio_dir / fname
        assert wav_path.exists(), f"Missing synthetic prompt WAV: {wav_path}"
        with wave.open(str(wav_path), "rb") as w:
            assert w.getnframes() >= w.getframerate()
        questions.append({
            "id": f"toeic-spk-{num}",
            "number": num,
            "task_type": task_label,
            "question": text,
            "passage": passage,
            "schedule_html": sched_html,
            "prep_seconds": prep_s,
            "response_seconds": resp_s,
            "photos": photos,
            "audio": f"/assets/toeic-speaking/{fname}",
            "synthetic_audio": True,
        })

    content = {
        "renderer": "toeic_speaking_11",
        "variant": "speaking",
        "volume": "Zopalish · ETS TOEIC S&W",
        "part": "Speaking · Tasks 1–11",
        "completeness_tier": "component",
        "official_q_count": 11,
        "synthetic_audio": True,
        "source_provenance": "Zopalish · original TOEIC Speaking practice (synthetic prompt audio)",
        "format_source": "https://www.ets.org/toeic/test-takers/prepare.html",
    }
    return (
        100101,
        "zopalish-toeic-speaking-01",
        "TOEIC",
        "speaking",
        "TOEIC Speaking · Full 11 Tasks",
        "11 nhiệm vụ Nói chuẩn định dạng (Đọc to, Mô tả tranh, Trả lời câu hỏi, Lịch trình, Nêu quan điểm).",
        20,
        "B1–B2",
        json.dumps(content, ensure_ascii=False),
        json.dumps(questions, ensure_ascii=False),
        "B1",
    )


def build_toeic_writing() -> tuple:
    questions = [
        {
            "id": "toeic-wr-1",
            "number": 1,
            "task_type": "Write a sentence based on a picture",
            "question": "Write ONE sentence that is based on the picture, using the two given words or phrases.",
            "keywords": ["cup", "table"],
            "photos": [PHOTOS["coffee"]],
            "min_words": 5,
            "guidance_minutes": 2,
        },
        {
            "id": "toeic-wr-2",
            "number": 2,
            "task_type": "Write a sentence based on a picture",
            "question": "Write ONE sentence that describes the picture using both given words (you may change word forms).",
            "keywords": ["cat", "look"],
            "photos": [PHOTOS["cat"]],
            "min_words": 5,
            "guidance_minutes": 2,
        },
        {
            "id": "toeic-wr-3",
            "number": 3,
            "task_type": "Write a sentence based on a picture",
            "question": "Write ONE sentence about the surface shown, using both given words.",
            "keywords": ["wall", "build"],
            "photos": [PHOTOS["brick"]],
            "min_words": 5,
            "guidance_minutes": 2,
        },
        {
            "id": "toeic-wr-4",
            "number": 4,
            "task_type": "Write a sentence based on a picture",
            "question": "Write ONE sentence describing the scene, using both given words.",
            "keywords": ["green", "outside"],
            "photos": [PHOTOS["grass"]],
            "min_words": 5,
            "guidance_minutes": 1,
        },
        {
            "id": "toeic-wr-5",
            "number": 5,
            "task_type": "Write a sentence based on a picture",
            "question": "Write ONE sentence describing the drink in the cup, using both given words.",
            "keywords": ["morning", "serve"],
            "photos": [PHOTOS["coffee"]],
            "min_words": 5,
            "guidance_minutes": 1,
        },
        {
            "id": "toeic-wr-6",
            "number": 6,
            "task_type": "Respond to a written request",
            "question": "Reply to the customer email below as a representative of Northside Coworking. Include at least ONE question and TWO pieces of information.",
            "email_from": "minh.tran@example.com",
            "email_subject": "Booking a quiet meeting room for Friday",
            "email_body": (
                "Hello Northside Team,\n"
                "My startup team of six people needs a quiet meeting room with a projector this Friday from 2:00 PM to 4:00 PM. "
                "Could you tell me your hourly rate and whether tea or coffee is included? Thank you!"
            ),
            "min_words": 50,
            "guidance_minutes": 10,
        },
        {
            "id": "toeic-wr-7",
            "number": 7,
            "task_type": "Respond to a written request",
            "question": "Reply to the HR coordinator's message below as an employee. Ask TWO questions and make ONE request.",
            "email_from": "hr@harborlogistics.example",
            "email_subject": "Upcoming Safety & First-Aid Training",
            "email_body": (
                "Dear Staff,\n"
                "Our annual workplace safety workshop will take place next Wednesday in Training Room B. "
                "Please reply if you have scheduling conflicts or need specific accessibility support."
            ),
            "min_words": 50,
            "guidance_minutes": 10,
        },
        {
            "id": "toeic-wr-8",
            "number": 8,
            "task_type": "Write an opinion essay",
            "question": (
                "Some employers prefer hiring candidates with broad experience across several roles, while others prefer specialists with deep skills in a single area. "
                "Which type of employee is more valuable to a modern company? Give reasons and examples to support your opinion."
            ),
            "min_words": 300,
            "guidance_minutes": 30,
        },
    ]

    content = {
        "renderer": "toeic_writing_8",
        "variant": "writing",
        "volume": "Zopalish · ETS TOEIC S&W",
        "part": "Writing · Tasks 1–8",
        "completeness_tier": "component",
        "official_q_count": 8,
        "source_provenance": "Zopalish · original TOEIC Writing practice",
        "format_source": "https://www.ets.org/toeic/test-takers/prepare.html",
    }
    return (
        100102,
        "zopalish-toeic-writing-01",
        "TOEIC",
        "writing",
        "TOEIC Writing · Full 8 Tasks",
        "8 nhiệm vụ Viết chuẩn định dạng (Q1–5 Viết câu theo ảnh & từ khóa, Q6–7 Phản hồi email, Q8 Luận quan điểm).",
        60,
        "B1–B2",
        json.dumps(content, ensure_ascii=False),
        json.dumps(questions, ensure_ascii=False),
        "B1",
    )


def main():
    uri = (ROOT / "data/aptis_practice.sqlite").as_uri() + "?mode=rw"
    rows = [build_toeic_speaking(), build_toeic_writing()]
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
    print(f"Packaged {len(rows)} TOEIC S&W practice sets.")


if __name__ == "__main__":
    main()
