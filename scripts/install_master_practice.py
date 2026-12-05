"""Install all 16 new/reviewed practice records into existing local overlay.
Preview by default. Explicit --apply backs up overlay and commits atomically.
Never writes curriculum, production, user data or the original project.
"""
import argparse, json, sqlite3, wave
from contextlib import closing
from datetime import datetime
from pathlib import Path
from package_ielts_writing import records as writing_records
from package_productive_master import records as productive_records, install, COLS
from master_objective_content import records as objective_records
ROOT=Path(__file__).resolve().parents[1]

def all_records():
    rows=[*writing_records(),*productive_records(),*objective_records()]
    assert len(rows)==len({r[0] for r in rows})==len({r[1] for r in rows})==16
    with wave.open(str(ROOT/'web_portal/assets/master-practice/ielts-booking.wav'),'rb') as w:
        assert w.getnframes()>w.getframerate()
    return rows

def check_main(path,rows):
    if not path.is_file(): raise FileNotFoundError(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for row in rows:
            if db.execute('SELECT 1 FROM exam_sets WHERE id=? OR slug=?',row[:2]).fetchone():raise ValueError('Base/staging catalog conflict: '+row[1])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    if ROOT.name.lower()=='omnienglish_ai':raise SystemExit('Protected original project')
    path=ROOT/'data/aptis_practice.sqlite';rows=all_records()
    # Both catalogs must be present; never initialize replacement databases.
    check_main(ROOT/'data/omni_english.db',rows)
    check_main(ROOT/'.cache/v09/curriculum.db',rows)
    if not path.is_file():raise FileNotFoundError(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for row in rows:
            existing=db.execute(f'SELECT {COLS} FROM exam_sets WHERE id=? OR slug=?',row[:2]).fetchall()
            if existing and existing!=[row]:raise ValueError('Overlay conflict: '+row[1])
            print('ALREADY' if existing else 'READY',row[1])
    if not a.apply: print('Preview only; no DB changes');return
    backup=ROOT/'.cache/master-backups'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True,exist_ok=False)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        with closing(sqlite3.connect(backup/'aptis_practice.sqlite')) as dest:db.backup(dest)
        with db:
            db.execute('BEGIN IMMEDIATE');added=install(db,rows)
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise ValueError('integrity check failed')
    print(json.dumps(dict(added=added,total_package_records=len(rows),official_papers=0,backup=str(backup))))
if __name__=='__main__':main()
