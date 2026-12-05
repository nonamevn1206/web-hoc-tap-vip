"""Append the original 40-minute practice form to the verified local stage."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import wave
from stage_v09 import ROOT, STAGE, save_form


def main():
    source = Path(__file__).with_name("aptis_listening_tasks.json")
    with closing(sqlite3.connect(STAGE.as_uri() + "?mode=rw", uri=True)) as db, db:
        raw, qs = db.execute("SELECT content_json,questions_json FROM exam_sets WHERE slug='aptis-v05-listening-information-1'").fetchone()
        first = json.loads(raw)
        clips = [dict(id="1-1", url=first["audio_url"], transcript=first["transcript"], task=1, number=1)]
        questions = [dict(q, task=1, number=1) for q in json.loads(qs)]
        for index, task in enumerate(json.loads(source.read_text(encoding="utf-8")), 2):
            for i, turns in enumerate(task["clips"], 1):
                text = "\n".join(f"{name}|{line}" for name, line in turns)
                key = hashlib.sha256(text.encode()).hexdigest()
                path = ROOT / ".cache/v09/aptis-media" / (key + ".wav")
                with wave.open(str(path)) as wav:
                    if wav.getnframes() < wav.getframerate() or not any(wav.readframes(wav.getnframes())):
                        raise ValueError(f"Invalid recording: {path.name}")
                clips.append(dict(id=f"{index}-{i}", task=index, number=task["part"],
                                  url=f"/stage-aptis-media/{path.name}", transcript=text.replace("|", ": ")))
            for i, (prompt, pool, key, reason) in enumerate(task["items"], 1):
                choices = pool.split("|")
                if len(set(choices)) != len(choices) or not reason:
                    raise ValueError(prompt)
                questions.append(dict(id=f"listen-{index}-{i}", task=index, number=task["part"],
                                      question=prompt, options=choices, answer=choices[key], explanation_vi=reason,
                                      item_type={2:"speaker_match",3:"opinion_match"}.get(task["part"],"mcq")))
        assert len(clips) == 20 and len(questions) == 25 and len({q["task"] for q in questions}) == 17
        content = dict(renderer="aptis_listening_component", volume="Zopalish · Aptis General", part="Listening · Parts 1–4",
                       max_plays=first["max_plays"], recordings=clips, source_provenance="Zopalish original practice · synthetic audio")
        save_form(db, ("zopalish-aptis-listening-community", "APTIS", "listening", "Community voices · Aptis General Listening",
                       "17 nhiệm vụ · 20 bản ghi · 25 câu trả lời",40,"Luyện tập","",
                       json.dumps(content,ensure_ascii=False),json.dumps(questions,ensure_ascii=False)))
    print("Validated and staged 17 tasks, 20 recordings and 25 keyed responses.")


if __name__ == "__main__":
    main()
