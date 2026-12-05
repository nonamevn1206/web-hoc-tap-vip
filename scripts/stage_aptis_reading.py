"""Add the original Reading pilot to an existing v0.9 staging copy."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from stage_v09 import STAGE, save_form


def main():
    form = json.loads(Path(__file__).with_name("aptis_reading_form.json").read_text(encoding="utf-8"))
    questions = form.pop("questions")
    with closing(sqlite3.connect(STAGE.as_uri() + "?mode=rw", uri=True)) as db, db:
        spec = json.loads(db.execute("SELECT data_json FROM z09_exam_specs WHERE id='aptis_esol_general_v09'").fetchone()[0])
        reading = next(s for s in spec["sections"] if s["id"] == "reading")
        form.update(renderer="aptis_reading_parts", volume="Zopalish · Aptis General", part="Reading · Parts 1–4",
                    format_source=spec["references"]["general"], source_provenance="Bài đọc gốc do Zopalish biên soạn")
        save_form(db, ("zopalish-aptis-reading-tool-library", "APTIS", "reading", "The tool library · Aptis General Reading",
                       "Bốn phần đọc với một đồng hồ chung.", reading["minutes"], "Luyện tập", "",
                       json.dumps(form, ensure_ascii=False), json.dumps(questions, ensure_ascii=False)))
    print(f"Reading practice available: {len(questions)} tasks, {reading['minutes']} minutes")


if __name__ == "__main__":
    main()
