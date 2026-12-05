"""Offline fixture tests, no production or external network use."""
import json, sqlite3, os, base64, wave
from pathlib import Path
from install_master_practice import all_records
from package_productive_master import install,COLS
ROOT=Path(__file__).resolve().parents[1]

def data_tests():
    rows=all_records()
    assert sum(len(json.loads(r[9])) for r in rows)==97
    assert len({q['question'] for r in rows for q in json.loads(r[9]) if r[0]!=100021 and r[0]!=100022})>=76
    for row in rows:
        qs=json.loads(row[9]);assert len({q['id'] for q in qs})==len(qs)
        for q in qs:
            if q.get('options'):assert q['answer'] in q['options'] and len(set(q['options']))==len(q['options'])
    assert [len(json.loads(r[9])) for r in rows if r[0]>=100021]==[8,11,8,30,10,10]
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE exam_sets (id INTEGER PRIMARY KEY, slug TEXT UNIQUE, exam_type TEXT, skill TEXT, title TEXT, subtitle_vi TEXT, duration_mins INTEGER, difficulty_label TEXT, content_json TEXT, questions_json TEXT, cefr TEXT)')
        db.execute("INSERT INTO exam_sets VALUES(1,'legacy','APTIS','reading','Original','','35','','{}','[]','')");db.commit()
        with db:assert install(db,rows)==16
        with db:assert install(db,rows)==0
        assert db.execute('SELECT count(*) FROM exam_sets').fetchone()==(17,)
        db.execute("UPDATE exam_sets SET title='Changed' WHERE id=100021");db.commit()
        try:
            with db:install(db,rows)
        except ValueError:pass
        else:raise AssertionError('conflict accepted')
        assert db.execute('SELECT title FROM exam_sets WHERE id=1').fetchone()==('Original',)
    lessons=json.loads((ROOT/'scripts/master_curriculum_drafts.json').read_text())
    assert len(lessons)==15 and len({x['grade'] for x in lessons})==15
    assert sum(len(x['questions']) for x in lessons)==75
    for x in lessons:
        assert x['status']=='review_required' and all(x[k] for k in ['reading','dialogue','speaking','writing','grammar','vocabulary'])
        for q in x['questions']:assert q['answer'] in q['options'] and len(q['options'])==len(set(q['options']))
    print('PASS 16 records / 97 responses, 15 draft lessons / 75 questions, SQLite fixture idempotency, conflicts and legacy preservation')
    return rows

def browser_test(rows):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=b.new_page(viewport={'width':1365,'height':900})
        page.route('**/*',lambda r:r.abort())
        page.set_content('<html><body><main id="view-exams"></main></body></html>')
        page.add_style_tag(content=(ROOT/'web_portal/css/studio.css').read_text())
        page.evaluate('''() => {const store=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)}});window.OmniUI={escapeHtml:s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),wrapClickableWords:s=>String(s),formatDuration:s=>String(s),toast:()=>{},renderLucide:()=>{},confetti:()=>{}};window.OmniState={};window.OmniSFX={play:()=>{}};window.OmniAPI={post:async(u,p)=>{window.lastSubmission=p;return {assessment_status:'ungraded'}}};}''')
        page.add_script_tag(content=(ROOT/'web_portal/js/exams.js').read_text())
        r=next(r for r in rows if r[0]==100021);exam=dict(zip(COLS.split(','),r));exam['content']=json.loads(exam.pop('content_json'));exam['questions']=json.loads(exam.pop('questions_json'))
        for q in exam['questions']:
            for p in q.get('photos',[]):p['url']='data:image/png;base64,'+base64.b64encode((ROOT/'web_portal'/p['url'].lstrip('/')).read_bytes()).decode()
        page.evaluate('(s)=>localStorage.setItem("zopalish_active_exam_session_v1",JSON.stringify(s))',dict(kind='standard',exam=exam,startedAtMs=1,endTimestampMs=4102444800000,answers={}))
        page.evaluate('window.OmniExams.resumeLockedSession()')
        assert page.locator('.ielts-response textarea').count()==8
        for i in range(1,9):
            if i<=5:page.wait_for_function("document.querySelector('.master-practice-photo')?.naturalWidth>0")
            page.locator('#essay-w'+str(i)).fill('My practice answer '+str(i))
            if i==1:page.locator('#tw-flag').click()
            if i!=8:page.locator('#tw-next').click()
        page.evaluate('window.OmniExams.resumeLockedSession()')
        assert page.locator('#essay-w8').is_visible() and page.locator('#essay-w1').input_value()=='My practice answer 1'
        page.locator('#cbt-left-pane nav button').first.click();assert page.locator('#tw-flag').get_attribute('aria-pressed')=='true'
        assert page.locator('[data-response-id=w1] output').inner_text()=='4 words'
        page.locator('#cbt-submit-btn').evaluate('(el)=>el.click()');page.locator('#cbt-cfm-ok').evaluate('(el)=>el.click()');page.wait_for_function('!!window.lastSubmission')
        assert len(page.evaluate('window.lastSubmission.answers'))==8
        assert page.locator('#essay-w1').get_attribute('readonly') is not None
        b.close()
    print('PASS Chromium fixture: TOEIC Writing 8 fields, 5 photos, navigation, flags, word counts, restore, submitted payload, readonly result')
if __name__=='__main__':browser_test(data_tests())
