"""Scan the local staging copy without altering any curriculum or learner record."""
from collections import Counter
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / ".cache/v09/curriculum.db"
REPORT = STAGE.with_name("curriculum-quality.jsonl.gz")


def ident(name):
    return '"' + name.replace('"', '""') + '"'


def normalized(value):
    return " ".join(str(value or "").casefold().split())


def examine_form(row, published):
    content = json.loads(row["content_json"])
    questions = json.loads(row["questions_json"])
    if row["exam_type"] == "APTIS" and row["slug"] not in published:
        yield "withheld_aptis_form_without_released_renderer", ""
    if not isinstance(questions, list) or not isinstance(content, dict):
        yield "invalid_form_shape", ""
        return
    seen = set()
    for index, question in enumerate(questions, 1):
        if not isinstance(question, dict):
            yield "invalid_question_shape", str(index)
            continue
        stem = normalized(question.get("prompt") or question.get("question"))
        choices = question.get("options") or question.get("choices") or []
        signature = (stem, json.dumps(choices, sort_keys=True, ensure_ascii=False))
        if stem and signature in seen:
            yield "review_repeated_prompt_and_options", str(index)
        seen.add(signature)
        if isinstance(choices, list) and "answer_index" in question:
            key = question["answer_index"]
            if type(key) is not int or not 0 <= key < len(choices):
                yield "review_out_of_range_choice_index", str(index)
        for field in ("image_url", "audio_url"):
            url = question.get(field)
            if isinstance(url, str) and url.startswith("/assets/") and not (ROOT / "web_portal" / url[1:]).is_file():
                yield "missing_local_" + field, str(index)


def main():
    counts = Counter()
    scanned = {}
    tmp = REPORT.with_suffix(".tmp")
    with closing(sqlite3.connect(STAGE.as_uri() + "?mode=ro", uri=True)) as db, closing(
        sqlite3.connect((ROOT / "data/aptis_practice.sqlite").as_uri() + "?mode=ro", uri=True)
    ) as catalog, tmp.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as out:
        db.row_factory = sqlite3.Row
        published = {r[0] for r in catalog.execute("SELECT slug FROM exam_sets")}

        def record(table, key, reason, field=""):
            counts[reason] += 1
            out.write((json.dumps([table, key, reason, field], ensure_ascii=False) + "\n").encode())

        for spec in db.execute("PRAGMA table_list"):
            table = spec["name"]
            if spec["schema"] != "main" or spec["type"] != "table" or table.startswith("sqlite_"):
                continue
            cols = db.execute("PRAGMA table_info(" + ident(table) + ")").fetchall()
            names = [col["name"] for col in cols]
            pk = next((col["name"] for col in cols if col["pk"]), "rowid")
            json_cols = [c for c in names if c.endswith("_json")]
            fields = [pk, *json_cols]
            if table == "exam_sets":
                fields.extend(["exam_type", "slug"])
            if "meaning_vi" in names and "word" in names:
                fields.extend(["word", "meaning_vi"])
            select = ",".join(map(ident, dict.fromkeys(fields)))
            scanned[table] = 0
            for row in db.execute(f"SELECT {select} FROM {ident(table)} ORDER BY {ident(pk)}"):
                scanned[table] += 1
                key = row[pk]
                invalid = False
                for col in json_cols:
                    if row[col] in (None, ""):
                        continue
                    try:
                        json.loads(row[col])
                    except (ValueError, TypeError):
                        record(table, key, "invalid_json", col)
                        invalid = True
                if "meaning_vi" in fields:
                    meaning = normalized(row["meaning_vi"])
                    if not meaning:
                        record(table, key, "missing_vietnamese_meaning")
                    elif meaning == normalized(row["word"]):
                        record(table, key, "review_meaning_identical_to_headword")
                if table == "exam_sets" and not invalid:
                    for reason, field in examine_form(row, published):
                        record(table, key, reason, field)
    tmp.replace(REPORT)
    summary = {"rows_by_table": scanned, "findings_by_rule": dict(counts)}
    REPORT.with_name("curriculum-quality-summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print(f"{len(scanned)} tables, {scanned['exam_sets']} exam sets. {dict(counts)}")


if __name__ == "__main__":
    main()
