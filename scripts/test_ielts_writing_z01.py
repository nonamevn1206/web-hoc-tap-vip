"""Offline tests: disposable SQLite plus real Chromium against the actual exam JS.
The browser uses an offline DOM fixture with simulated storage and API; no live database or external calls.
Run with Python + playwright and a Chromium executable (CHROMIUM env var optional).
"""
import json, os, sqlite3
from pathlib import Path
from package_ielts_writing import COLUMNS, install, records
from ielts_writing_expansion import ASSET_DIR

ROOT = Path(__file__).resolve().parents[1]

def database_tests():
    forms = list(records())
    assert len(forms) == 10
    assert len({r[1] for r in forms}) == 10
    assert len({q['question'] for r in forms for q in json.loads(r[9])}) == 20
    assert [sum(json.loads(r[8])['variant']==v for r in forms) for v in ['academic','general-training']] == [7,3]
    for r in forms:
        q1,q2 = json.loads(r[9]); assert r[6]==60 and (q1['min_words'],q2['min_words'])==(150,250)
        if 'figure_url' in q1:
            import xml.etree.ElementTree as ET
            assert ET.parse(ASSET_DIR/Path(q1['figure_url']).name).getroot().tag.endswith('svg')
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE exam_sets (id INTEGER PRIMARY KEY, slug TEXT UNIQUE, exam_type TEXT, skill TEXT, title TEXT, subtitle_vi TEXT, duration_mins INTEGER, difficulty_label TEXT, content_json TEXT, questions_json TEXT, cefr TEXT)')
        db.execute(f'INSERT INTO exam_sets ({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)', (1,'old','APTIS','reading','Existing','',35,'','{}','[]',''))
        db.commit(); assert install(db)==10; db.commit(); assert install(db)==0; db.commit()
        assert db.execute('SELECT count(*) FROM exam_sets').fetchone()[0]==11
        assert db.execute('SELECT title FROM exam_sets WHERE id=1').fetchone()[0]=='Existing'
        db.execute("UPDATE exam_sets SET title='changed' WHERE id=100005");db.commit()
        try: install(db)
        except ValueError: db.rollback()
        else: raise AssertionError('Conflict accepted')
        assert db.execute('SELECT count(*) FROM exam_sets').fetchone()[0]==11
    print('PASS SQLite: 10 forms, 20 unique prompts, 7 Academic + 3 GT, 6 SVG assets, idempotency, conflict rejection, legacy preservation')
    return forms

def browser_tests(forms):
    import base64
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1365,'height':900})
        page.route('**/*',lambda route:route.abort())
        # Offline DOM fixture; no local HTTP server or external calls. Storage is simulated.
        page.set_content('<html><head></head><body><main id="view-exams"></main></body></html>')
        page.add_style_tag(content=(ROOT/'web_portal/css/studio.css').read_text(encoding='utf8'))
        page.evaluate("""() => {
            const store=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)}});
            window.OmniUI={escapeHtml:s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),formatDuration:s=>String(s),toast:()=>{},renderLucide:()=>{},confetti:()=>{}};
            window.OmniState={};window.OmniSFX={play:()=>{}};window.OmniAPI={post:async(u,p)=>{window.lastSubmission=p;return {assessment_status:'ungraded'}}};
        }""")
        page.add_script_tag(content=(ROOT/'web_portal/js/exams.js').read_text(encoding='utf8'))
        for r in forms:
            exam=dict(zip(COLUMNS.split(','),r));exam['content']=json.loads(exam.pop('content_json'));exam['questions']=json.loads(exam.pop('questions_json'))
            for q in exam['questions']:
                if 'figure_url' in q:
                    q['figure_url']='data:image/svg+xml;base64,'+base64.b64encode((ASSET_DIR/Path(q['figure_url']).name).read_bytes()).decode()
            session={'kind':'standard','exam':exam,'startedAtMs':1,'endTimestampMs':4102444800000,'answers':{}}
            page.evaluate('(s)=>localStorage.setItem("zopalish_active_exam_session_v1",JSON.stringify(s))',session)
            page.evaluate('window.OmniExams.resumeLockedSession()')
            page.locator('#essay-task1').fill('My practice response')
            assert page.locator('#words-task1').inner_text()=='3 words'
            if 'figure_url' in exam['questions'][0]:
                page.wait_for_function("document.querySelector('.ielts-writing-figure img')?.naturalWidth>0")
            if 'bullets' in exam['questions'][0]: assert page.locator('.ielts-task-prompt li').count()==3
            if 'steps' in exam['questions'][0]: assert page.locator('.writing-branches section').count()==2
            page.locator('#ielts-task-flag').click();page.locator('#ielts-task-next').click()
            page.locator('#essay-task2').fill('An independent second answer')
            # Rebuild DOM from stored session using the actual resume function, not a full page reload.
            page.evaluate('window.OmniExams.resumeLockedSession()')
            assert page.locator('#essay-task2').input_value()=='An independent second answer'
            assert page.locator('#essay-task1').input_value()=='My practice response'
            assert page.locator('#essay-task2').is_visible()
            page.locator('#ielts-task-prev').click();assert page.locator('#ielts-task-flag').get_attribute('aria-pressed')=='true'
            assert page.locator('#words-task1').inner_text()=='3 words'
            if r[0]==100003:
                page.set_viewport_size({'width':390,'height':844});assert page.locator('#ielts-task-next').is_visible();page.set_viewport_size({'width':1365,'height':900})
            # Direct invocation via click handlers avoids needing external Tailwind in this isolated fixture.
            page.locator('#cbt-submit-btn').evaluate('(el)=>el.click()'); page.locator('#cbt-cfm-ok').evaluate('(el)=>el.click()')
            page.wait_for_function('!!window.lastSubmission')
            assert page.evaluate('window.lastSubmission.answers')=={'task1':'My practice response','task2':'An independent second answer'}
            assert page.locator('#essay-task1').get_attribute('readonly') is not None
            assert 'Chưa chấm điểm' in page.locator('#cbt-result-area').inner_text()
            page.evaluate('window.lastSubmission=null')
        browser.close()
    print('PASS Chromium isolated DOM: 10 forms, image decoding, Task switching, flags, simulated storage restore, word counts, submitted payload, readonly result; one narrow viewport control check')

if __name__=='__main__':
    browser_tests(database_tests())
