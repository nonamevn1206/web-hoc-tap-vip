"""Add two independently authored IELTS Writing practice components to the local overlay."""
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from ielts_writing_expansion import build_forms, write_assets

ROOT = Path(__file__).resolve().parents[1]
FORMS = [
    (100001, "Academic", "academic", {
        "question": "The diagram shows how a community repair centre handles a donated appliance. Summarise the process, describing the main stages and the decisions that affect what happens next.",
        "steps": ["An appliance arrives with a description of its fault.",
                  "A technician inspects the wiring and tests the appliance.",
                  "If repair is feasible, the technician replaces or repairs the faulty part.",
                  "The repaired appliance undergoes a safety test. A failed test sends it back for further repair.",
                  "An appliance that passes is labelled and offered to a local household.",
                  "If repair is infeasible, usable parts are recovered and the remaining material is recycled."],
    }, "Some communities provide tools that residents can borrow for free. Others prefer to spend that money on teaching people how to repair things. Discuss both approaches and give your own opinion."),
    (100002, "General Training", "general-training", {
        "question": "You recently attended a workshop at your local library. A friend who could not attend wants to know about it. Write a letter to your friend.",
        "bullets": ["Explain why you went to the workshop.", "Describe something you learned there.",
                    "Suggest something you and your friend could do together using what you learned."],
    }, "Some people think that a town should use its empty buildings for community activities. Others think that these buildings should be sold to pay for local services. Discuss both views and give your own opinion."),
]


COLUMNS = "id,slug,exam_type,skill,title,subtitle_vi,duration_mins,difficulty_label,content_json,questions_json,cefr"


def records():
    for eid, label, variant, first, essay in [*FORMS, *build_forms()]:
        seq = 1 if eid <= 100002 else (eid - 100001 if variant == "academic" else eid - 100007)
        slug = f"zopalish-ielts-{variant}-writing-{seq:02}"
        content = dict(renderer="ielts_writing_pair", variant=variant, volume="Zopalish · IELTS " + label,
                       part="Writing · Tasks 1–2", source_provenance="Zopalish · original practice",
                       format_source=f"https://ielts.org/take-a-test/test-types/ielts-{variant}-test/ielts-{variant}-format-writing")
        title = f"IELTS {label} · Writing"
        if eid > 100002:
            content.update(task_type=first["task_type"], original_practice=True, data_note="Fictional practice data" if variant == "academic" else "Original practice scenario")
            title += f" · {seq:02} · {first['task_type'].replace('_', ' ').title()}"
        questions = [dict(first, id="task1", number=1, min_words=150, guidance_minutes=20),
                     dict(id="task2", number=2, question=essay, min_words=250, guidance_minutes=40)]
        yield (eid, slug, "IELTS", "writing", title, "Hai bài viết độc lập", 60, "Luyện tập",
               json.dumps(content, ensure_ascii=False), json.dumps(questions, ensure_ascii=False), "")


def install(db):
    rows = list(records())
    db.execute("BEGIN IMMEDIATE")
    added = 0
    for record in rows:
        existing = db.execute(f"SELECT {COLUMNS} FROM exam_sets WHERE id=? OR slug=?", record[:2]).fetchall()
        if existing and existing != [record]:
            raise ValueError(f"Conflicting local catalog entry: {record[1]}")
        if not existing:
            db.execute(f"INSERT INTO exam_sets ({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)", record)
            added += 1
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise ValueError("Catalog integrity check failed")
    return added


def main():
    path = ROOT / "data/aptis_practice.sqlite"
    if not path.is_file():
        raise FileNotFoundError("Existing practice overlay is required; do not initialize a replacement")
    write_assets()
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
        added = install(db)
    print(json.dumps({"added": added, "writing_components": len(list(records())), "official_papers": 0}))


if __name__ == "__main__":
    main()
