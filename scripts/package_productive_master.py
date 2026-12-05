"""Original TOEIC productive and IELTS Speaking practice, not official forms."""
import json, sqlite3, hashlib, wave
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'web_portal/assets/master-practice'
FORMAT='https://www.ets.org/toeic/about/speaking-writing.html'
IELTS='https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-speaking'
COLS='id,slug,exam_type,skill,title,subtitle_vi,duration_mins,difficulty_label,content_json,questions_json,cefr'

def photo(name):
    return json.loads((ASSETS/'photos.json').read_text(encoding='utf8'))[name]

def writing():
    rows=[]
    for i,(name,words) in enumerate([('coffee',['cup','table']),('cat',['cat','look']),('brick',['wall','brick']),('grass',['grass','green']),('astronaut',['wear','suit'])],1):
        rows.append(dict(id=f'w{i}',number=1,display_number=i,question='Write one sentence that describes the photograph using both given words. You may change their forms.',keywords=words,photos=[photo(name)]))
    rows.extend([
        dict(id='w6',number=2,display_number=6,question='From: Maya, Facilities Coordinator\nSubject: Meeting room reservation\nThe projector in Room 3 is being repaired. Could you suggest another room for Thursday’s staff meeting? Please tell me what equipment is available.\n\nReply to Maya. Suggest a room, describe two available facilities, and ask one question about the meeting.'),
        dict(id='w7',number=2,display_number=7,question='From: Daniel, Customer Service\nSubject: Delivery delay\nA customer needs a replacement part before Friday. Our usual supplier cannot deliver until next week. Can your team help?\n\nReply to Daniel. Explain one possible solution, request two details, and give a time for your next update.'),
        dict(id='w8',number=3,display_number=8,question='Some employers let staff choose their own working hours. Others require everyone to work the same hours. Which approach do you prefer, and why? Support your opinion with reasons and examples.',target_words=300)])
    return rows

def spoken(i,part,text,prep,seconds,**extras):
    audio=extras.pop('audio_text',text)
    filename=hashlib.sha256(audio.encode()).hexdigest()+'.wav'
    return dict(id=f's{i}',number=part,display_number=i,question=text,prep_seconds=prep,response_seconds=seconds,photos=[],audio='/assets/master-practice/'+filename,audio_text=audio,**extras) if not extras else {**dict(id=f's{i}',number=part,display_number=i,question=text,prep_seconds=prep,response_seconds=seconds,photos=[],audio='/assets/master-practice/'+filename,audio_text=audio),**extras}

def toeic_speaking():
    info='WORKSHOP SCHEDULE · Tuesday\n09:00 Registration — Lobby\n09:30 Digital filing — Room A\n11:00 Customer interviews — Room B\n12:00 Lunch — Cafeteria\n13:30 Report writing — Room A\n15:00 Feedback and closing — Room B'
    return [
      spoken(1,1,'Read aloud: The town library will open its new study area on Monday. Visitors can reserve a desk at the reception counter. Please return borrowed equipment before you leave.',45,45,audio_text='Read the text on the screen aloud.'),
      spoken(2,1,'Read aloud: Thank you for calling North Lane Repairs. Our technicians are available from eight until five on weekdays. To arrange a visit, please leave your name and contact number.',45,45,audio_text='Read the second text aloud.'),
      spoken(3,2,'Describe the photograph in detail.',45,30,photos=[photo('coffee')]),
      spoken(4,2,'Describe the photograph in detail. Focus on the person, clothing and objects you can see.',45,30,photos=[photo('astronaut')]),
      spoken(5,3,'How often do you use a shared workspace?',3,15),
      spoken(6,3,'What equipment do you normally need there?',3,15),
      spoken(7,3,'What could a manager do to make a shared workspace more comfortable?',3,30),
      spoken(8,4,'Where should participants register?',3,15,information=info,reading_seconds=45),
      spoken(9,4,'At what time does the customer interviews session begin?',3,15,information=info),
      spoken(10,4,'Which two sessions are held in Room A?',3,30,information=info,audio_text='Which two sessions are held in Room A? Which two sessions are held in Room A?'),
      spoken(11,5,'Do you think companies should give employees time to learn new skills during working hours? Explain your view with reasons and examples.',45,60)]

def ielts_speaking():
    return [spoken(1,1,'What do you enjoy doing in your free time?',0,25),spoken(2,1,'How has your routine changed since you were younger?',0,30),spoken(3,1,'Do you prefer spending time indoors or outdoors? Why?',0,30),spoken(4,1,'What kind of place would you like to visit on a free day?',0,30),spoken(5,2,'Describe a useful skill you learned from another person. Say what the skill was, who taught you, how you learned it, and why it was useful.',60,120),spoken(6,3,'Why do some adults find it difficult to learn new skills?',0,50),spoken(7,3,'How can schools encourage independent learning?',0,50),spoken(8,3,'How might technology change the way people learn practical skills?',0,60)]

# Every prompt has independently authored content, no scores or CEFR calibration claimed.
def records():
    for eid,family,skill,title,minutes,renderer,qs,source in [
      (100021,'TOEIC','writing','TOEIC Writing · Original practice 01',60,'toeic_writing_fields',writing(),FORMAT),
      (100022,'TOEIC','speaking','TOEIC Speaking · Original practice 01',20,'recorded_productive_practice',toeic_speaking(),FORMAT),
      (100023,'IELTS','speaking','IELTS Speaking · Independent recording practice 01',14,'recorded_productive_practice',ielts_speaking(),IELTS)]:
        for q in qs:
            if q.get('audio'):
                with wave.open(str(ROOT/'web_portal'/q['audio'].lstrip('/')),'rb') as w:
                    if w.getnframes() <= 0: raise ValueError('empty audio')
            for p in q.get('photos',[]):
                path=ROOT/'web_portal'/p['url'].lstrip('/')
                if hashlib.sha256(path.read_bytes()).hexdigest()!=p['sha256']:raise ValueError('photo mismatch')
        content=dict(renderer=renderer,volume='Zopalish · '+family+' productive practice',part=skill.title(),source_provenance='Zopalish · original practice (not official)',format_source=source,original_practice=True,practice_only=True)
        yield (eid,f'zopalish-master-{family.lower()}-{skill}-01',family,skill,title,'Bài luyện độc lập; không quy đổi điểm chính thức.',minutes,'Luyện tập',json.dumps(content,ensure_ascii=False),json.dumps(qs,ensure_ascii=False),'')

def install(db,rows):
    added=0
    for row in rows:
        current=db.execute(f'SELECT {COLS} FROM exam_sets WHERE id=? OR slug=?',row[:2]).fetchall()
        if current and current!=[row]:raise ValueError('catalog conflict: '+row[1])
        if not current:
            db.execute(f'INSERT INTO exam_sets ({COLS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)',row);added+=1
    return added

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');p.add_argument('--curriculum',type=Path,required=True);args=p.parse_args()
    from master_objective_content import records as objective_records
    path=ROOT/'data/aptis_practice.sqlite'; rows=list(records())+list(objective_records())
    if not path.is_file() or not args.curriculum.is_file():raise FileNotFoundError('existing overlay and staging curriculum required')
    with closing(sqlite3.connect(args.curriculum.resolve().as_uri()+'?mode=ro',uri=True)) as main:
        for row in rows:
            if main.execute('SELECT 1 FROM exam_sets WHERE id=? OR slug=?',row[:2]).fetchone():raise ValueError('curriculum conflict: '+row[1])
    if not args.apply:print('Preview only: '+str(len(rows))+' practice components and drills.');return
    from datetime import datetime
    backup=ROOT/'.cache/master-backups'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        with closing(sqlite3.connect(backup/'aptis_practice.sqlite')) as dest:db.backup(dest)
        with db:
            db.execute('BEGIN IMMEDIATE');added=install(db,rows)
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise ValueError('integrity check')
    print(json.dumps({'added':added,'backup':str(backup),'official_papers':0}))
if __name__=='__main__':main()
