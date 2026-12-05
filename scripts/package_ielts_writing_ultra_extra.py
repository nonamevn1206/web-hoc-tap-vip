"""Install 5 additional Ultra IELTS Writing sets (100011..100015) without colliding with R1 100001..100010."""
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]

ULTRA_EXTRA_FORMS = [
    (
        100011,
        "zopalish-ultra-ielts-academic-writing-01",
        "Academic",
        "academic",
        "B2",
        "Line Graph (Interactive)",
        {
            "question": (
                "The line graph below compares weekly public library visits and digital e-book downloads in a medium-sized city between 2016 and 2024. "
                "Summarise the information by selecting and reporting the main features, and make comparisons where relevant."
            ),
            "chart_spec": {
                "kind": "line",
                "title": "Weekly Library Usage (thousands of sessions, 2016–2024)",
                "labels": ["2016", "2018", "2020", "2022", "2024"],
                "series": [
                    {"name": "In-person visits (k)", "data": [48, 45, 22, 34, 41]},
                    {"name": "E-book downloads (k)", "data": [14, 21, 52, 49, 58]},
                    {"name": "Study room bookings (k)", "data": [11, 15, 6, 18, 26]},
                ],
            },
        },
        "Many public libraries are replacing printed books with digital workstations and coworking spaces. To what extent do the advantages of this trend outweigh the disadvantages?",
    ),
    (
        100012,
        "zopalish-ultra-ielts-academic-writing-02",
        "Academic",
        "academic",
        "B2",
        "Bar Chart & Table",
        {
            "question": (
                "The bar chart and table below show municipal household waste sorting rates and average weekly collection weights (kg per household) across four city districts in 2024. "
                "Summarise the information by selecting and reporting the main features, and make comparisons where relevant."
            ),
            "chart_spec": {
                "kind": "bar",
                "title": "Share of Household Waste Recycled vs Residual (%) — 2024",
                "labels": ["North", "Central", "Riverdale", "Harbor"],
                "series": [
                    {"name": "Recycled (%)", "data": [62, 48, 71, 39]},
                    {"name": "Composted (%)", "data": [18, 12, 16, 14]},
                    {"name": "Landfill (%)", "data": [20, 40, 13, 47]},
                ],
            },
            "table": {
                "caption": "Average weekly waste generated per household (kg)",
                "headers": ["District", "Total (kg)", "Recycled (kg)", "Composted (kg)", "Landfill (kg)"],
                "rows": [
                    ["North", "14.0", "8.7", "2.5", "2.8"],
                    ["Central", "16.5", "7.9", "2.0", "6.6"],
                    ["Riverdale", "12.8", "9.1", "2.0", "1.7"],
                    ["Harbor", "15.2", "5.9", "2.1", "7.2"],
                ],
            },
        },
        "Some people believe strict fines are the best way to reduce household waste, while others argue that free sorting equipment and education are more effective. Discuss both views and give your own opinion.",
    ),
    (
        100013,
        "zopalish-ultra-ielts-academic-writing-03",
        "Academic",
        "academic",
        "B2",
        "Facility Map",
        {
            "question": (
                "The map below illustrates the layout of Greenfield Community Park following a recent redevelopment plan. "
                "Summarise the spatial arrangement by describing the main zones and pedestrian connections."
            ),
            "chart_spec": {
                "kind": "map",
                "title": "Greenfield Community Park — Redeveloped Layout",
                "nodes": [
                    {"label": "North Cycling Gate", "x": 50, "y": 14, "color": "#10B981"},
                    {"label": "Solar Greenhouse", "x": 22, "y": 32, "color": "#06B6D4"},
                    {"label": "Wetland Boardwalk", "x": 78, "y": 34, "color": "#0EA5E9"},
                    {"label": "Central Amphitheatre", "x": 50, "y": 50, "color": "#6366F1"},
                    {"label": "Community Cafe", "x": 24, "y": 72, "color": "#F59E0B"},
                    {"label": "South Bus Plaza", "x": 50, "y": 88, "color": "#EF4444"},
                ],
            },
        },
        "Urban green spaces are increasingly designed for active sports and events rather than quiet relaxation. Is this a positive or negative development for city residents?",
    ),
    (
        100014,
        "zopalish-ultra-ielts-gt-writing-01",
        "General Training",
        "general-training",
        "B2",
        "Formal Letter",
        {
            "question": (
                "You recently bought a piece of home-office equipment online, and it arrived with a missing component. "
                "Write a formal letter to the customer service manager."
            ),
            "register": "Formal",
            "bullets": [
                "Give the order details and describe what is missing.",
                "Explain how this problem is affecting your daily work.",
                "State clearly what action you would like the company to take and by when.",
            ],
        },
        "Working remotely from home has become standard in many industries. Do the benefits for employees and employers outweigh the challenges of reduced face-to-face collaboration?",
    ),
    (
        100015,
        "zopalish-ultra-ielts-gt-writing-02",
        "General Training",
        "general-training",
        "B2",
        "Semi-Formal Letter",
        {
            "question": (
                "Your local neighbourhood association is planning to repaint the shared building lobby and renovate the bicycle shed. "
                "Write a letter to the building coordinator offering suggestions and volunteering to help."
            ),
            "register": "Semi-formal",
            "bullets": [
                "Explain why you support the planned improvements.",
                "Suggest two practical changes that would benefit residents.",
                "Say how and when you can assist with the project.",
            ],
        },
        "In many cities, older residential buildings are demolished rather than renovated. Why does this happen, and should local councils encourage renovation instead?",
    ),
]


def main():
    uri = (ROOT / "data/aptis_practice.sqlite").as_uri() + "?mode=rw"
    with sqlite3.connect(uri, uri=True) as db:
        for eid, slug, label, variant, cefr, kind, first, essay in ULTRA_EXTRA_FORMS:
            content = dict(
                renderer="ielts_writing_pair",
                variant=variant,
                volume=f"Zopalish · IELTS {label}",
                part="Writing · Tasks 1–2",
                completeness_tier="component",
                source_provenance="Zopalish · original practice",
                format_source=f"https://ielts.org/take-a-test/test-types/ielts-{variant}-test/ielts-{variant}-format-writing",
            )
            questions = [
                dict(first, id="task1", number=1, min_words=150, guidance_minutes=20),
                dict(id="task2", number=2, question=essay, min_words=250, guidance_minutes=40),
            ]
            row = (
                eid, slug, "IELTS", "writing", f"IELTS {label} · Writing ({kind})",
                "Hai bài viết độc lập", 60, "Luyện tập",
                json.dumps(content, ensure_ascii=False), json.dumps(questions, ensure_ascii=False), cefr,
            )
            db.execute(
                """
                INSERT INTO exam_sets (id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json, cefr)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    slug=excluded.slug, title=excluded.title, content_json=excluded.content_json,
                    questions_json=excluded.questions_json, cefr=excluded.cefr
                """,
                row,
            )
    print(f"Installed {len(ULTRA_EXTRA_FORMS)} Ultra IELTS Writing forms (100011..100015).")


if __name__ == "__main__":
    main()
