"""Expose the existing licensed Part 1 drill in the staged exam player."""
from contextlib import closing
import hashlib
import json
import sqlite3
from stage_v09 import ROOT, STAGE, save_form


def main():
    with closing(sqlite3.connect(STAGE.as_uri() + "?mode=rw", uri=True)) as db, db:
        raw, url = db.execute("SELECT data_json,audio_url FROM v05_practice_groups WHERE id='V04-A-L1'").fetchone()
        group = json.loads(raw)
        path = ROOT / "web_portal" / url.lstrip("/")
        key = "assets/audio/" + path.name
        hashes = json.loads((ROOT / "Zopalish_v09/manifest_sha256.json").read_text())
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[key]:
            raise ValueError("Listening file differs from supplied recording")
        spec = json.loads(db.execute("SELECT data_json FROM z09_exam_specs WHERE id='aptis_esol_general_v09'").fetchone()[0])
        content = dict(renderer="aptis_audio_drill", volume="Zopalish · Listening practice", part="Part 1",
                       recording_id=group["id"], audio_url=url, max_plays=spec["listening"]["max_plays_per_recording"],
                       source_provenance="Zopalish v0.5 · Giọng tổng hợp", transcript=group["audio_text"])
        save_form(db, ("aptis-v05-listening-information-1", "APTIS", "listening", "A change of meeting place",
                       "Một câu luyện nghe · thời gian luyện tập tự chọn của Zopalish.", 3, "Luyện tập", "",
                       json.dumps(content, ensure_ascii=False), json.dumps(group["items"], ensure_ascii=False)))


if __name__ == "__main__":
    main()
