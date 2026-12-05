"""Publish original practice prompts to the local application overlay after verifying assets."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import wave

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "web_portal/assets/aptis-speaking"


def main():
    spec = json.loads((ROOT / "Zopalish_v09/aptis_spec.json").read_text(encoding="utf8"))
    speaking = next(section for section in spec["sections"] if section["id"] == "speaking")
    manifest = json.loads((ROOT / "Zopalish_v09/reference/photo_manifest.json").read_text(encoding="utf8"))
    photos = {}
    for item in manifest:
        if item["id"] not in {"cat", "brick", "grass"}:
            continue
        src = ROOT / "Zopalish_v09" / item["path"]
        assert hashlib.sha256(src.read_bytes()).hexdigest() == item["sha256"]
        shutil.copyfile(src, ASSETS / src.name)
        photos[item["id"]] = dict(url="/assets/aptis-speaking/" + src.name, credit=item["credit"],
                                  license=item["license"], source=item["source"])
    prompts = json.loads(Path(__file__).with_name("aptis_speaking_prompts.json").read_text(encoding="utf8"))
    questions = []
    for i, (text, number) in enumerate(prompts, 1):
        part = next(p for p in speaking["parts"] if p["number"] == number)
        filename = hashlib.sha256(text.encode()).hexdigest() + ".wav"
        with wave.open(str(ASSETS / filename), "rb") as audio:
            assert audio.getnframes() >= audio.getframerate()
        images = {2: ["cat"], 3: ["brick", "grass"]}.get(number, [])
        questions.append(dict(id=f"spoken-{i}", number=number, question=text, response_seconds=part["response_seconds"],
                              prep_seconds=part.get("prep_seconds", 0), photos=[photos[key] for key in images],
                              audio="/assets/aptis-speaking/" + filename))
    assert [sum(q["number"] == p["number"] for q in questions) for p in speaking["parts"]] == [3, 3, 3, 1]
    content = dict(renderer="aptis_recorded_speaking", part="Speaking · Parts 1–4",
                   volume="Zopalish · Aptis General", source_provenance="Zopalish · original practice, synthetic prompts",
                   format_source=spec["references"]["general"])
    row = (538, "zopalish-aptis-speaking-shared-spaces", "APTIS", "speaking", "Shared spaces · Aptis General Speaking",
           "Ghi âm mười câu trả lời trên thiết bị này.", speaking["minutes"], "Luyện tập",
           json.dumps(content, ensure_ascii=False), json.dumps(questions, ensure_ascii=False), "")
    uri = (ROOT / "data/aptis_practice.sqlite").as_uri() + "?mode=rw"
    with sqlite3.connect(uri, uri=True) as db:
        existing = db.execute("SELECT * FROM exam_sets WHERE slug=? OR id=?", (row[1], row[0])).fetchall()
        if existing and existing != [row]:
            raise ValueError("Catalog ID or content conflict")
        if not existing:
            db.execute("INSERT INTO exam_sets VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)


if __name__ == "__main__":
    main()
