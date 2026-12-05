"""Browser regression on a loopback staging server. Pass a Chromium executable and port."""
import base64
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
local_http = build_opener(ProxyHandler({}))


def eventually(fn, timeout=15):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if value := fn():
            return value
        time.sleep(0.1)
    raise AssertionError(f"Timed out waiting for {fn}")


def run(browser, port, reading=False, listening=False, microphone=False, component=False):
    base = f"http://127.0.0.1:{int(port)}"
    exams = json.load(local_http.open(base + "/api/exams?exam_type=APTIS", timeout=5))["exams"]
    pilot = next(e for e in exams if e["slug"] == "zopalish-aptis-writing-repair-club")
    if reading:
        pilot = next(e for e in exams if e["slug"] == "zopalish-aptis-reading-tool-library")
        assert pilot["question_count"] == 29 and pilot["duration_mins"] == 35
    if listening or microphone:
        pilot = next(e for e in exams if e["slug"] == "aptis-v05-listening-information-1")
    speaking = "--speaking" in sys.argv
    if speaking:
        pilot = next(e for e in exams if e["renderer"] == "aptis_recorded_speaking")
    if component:
        pilot = next(e for e in exams if e["slug"] == "zopalish-aptis-listening-community")
    with tempfile.TemporaryDirectory(dir=ROOT / ".cache" / "v09", ignore_cleanup_errors=True) as profile:
        mic_flags = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] if microphone or speaking else []
        process = subprocess.Popen([browser, *mic_flags, "--headless", "--disable-gpu", "--disable-extensions",
            "--disable-background-networking", "--disable-dev-shm-usage", "--remote-debugging-port=0",
            f"--user-data-dir={profile}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port_file = Path(profile) / "DevToolsActivePort"
            eventually(lambda: port_file.exists() or (process.poll() is not None and sys.exit("Chromium exited before startup")))
            debug = port_file.read_text().splitlines()[0]
            target = json.load(local_http.open(f"http://127.0.0.1:{debug}/json/list", timeout=5))[0]
            with connect(target["webSocketDebuggerUrl"], proxy=None) as ws:
                ids = itertools.count(1)

                def call(method, **params):
                    seq = next(ids)
                    ws.send(json.dumps(dict(id=seq, method=method, params=params)))
                    while True:
                        msg = json.loads(ws.recv(timeout=15))
                        if msg.get("id") == seq:
                            if "error" in msg:
                                raise RuntimeError(msg["error"])
                            return msg["result"]

                def js(code):
                    reply = call("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True, userGesture=True)
                    if "exceptionDetails" in reply:
                        raise AssertionError(reply["exceptionDetails"])
                    return reply["result"].get("value")

                call("Network.enable")
                call("Network.setBlockedURLs", urls=["https://*"])
                call("Page.enable")
                call("Emulation.setDeviceMetricsOverride", width=1365,height=900,deviceScaleFactor=1,mobile=False)
                call("Page.navigate", url=base)
                eventually(lambda: js("!!window.OmniExams && !!window.OmniApp"))
                js("document.querySelector('button[onclick*=exams]').click()")
                eventually(lambda: js("document.querySelector('.ex-lvl1-card[data-sys=APTIS]')?.offsetWidth"))
                js("document.querySelector('.ex-lvl1-card[data-sys=APTIS]').click()")
                def screenshot(name):
                    evidence = ROOT / ".cache/v09/evidence"
                    evidence.mkdir(exist_ok=True)
                    (evidence / (name + ".png")).write_bytes(base64.b64decode(call("Page.captureScreenshot", format="png")["data"]))
                eventually(lambda: js(f"!!document.querySelector('.ex-start-btn[data-id=\"{pilot['id']}\"]')"))
                js("document.querySelector('[data-library]').scrollIntoView()")
                assert js("getComputedStyle(document.querySelector('[data-view=pricing]')).display === 'none'")
                assert js("""(async()=>{const r=await fetch('/api/checkout/request',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
                  const a=await (await fetch('/api/access/check?feature=promax')).json(); return r.status===403 && a.allowed})()""")
                screenshot("aptis-library")
                if "--ielts-writing" in sys.argv:
                    for variant, count in (("academic",7),("general-training",3)):
                        catalog = json.load(local_http.open(base + "/api/exams?exam_type=IELTS&skill=writing&variant=" + variant))
                        reviewed = [e for e in catalog["exams"] if e.get("renderer") == "ielts_writing_pair"]
                        assert len(reviewed) >= count and all(e["variant"] == variant for e in reviewed)
                    for eid,kind in ((100001,"Academic"),(100002,"General Training")):
                        js("document.querySelector('[data-view=ielts]').click()")
                        eventually(lambda: js("document.querySelectorAll('[data-writing-variant]').length>=10"))
                        js("document.querySelector('[data-writing-variant=\"%d\"]').click()" % eid)
                        eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                        js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                        eventually(lambda: js("!!document.querySelector('#essay-task1')"))
                        assert js("document.querySelectorAll('.writing-branches section').length") == (2 if kind=="Academic" else 0)
                        if kind=="General Training":
                            assert js("document.querySelectorAll('#cbt-left-pane article li').length") == 3
                        js("""{const field=document.querySelector('#essay-task1');field.value='My practice response';field.dispatchEvent(new Event('input',{bubbles:true}));}
                          document.querySelectorAll('#cbt-left-pane nav button')[1].click()""")
                        call("Page.reload",ignoreCache=True)
                        eventually(lambda: js("document.querySelector('#essay-task1')?.value==='My practice response'"))
                        assert js("document.querySelector('#words-task1').textContent==='3 words' && !document.querySelector('[data-ielts-task=\"2\"]').hidden")
                        js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                        eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                        assert js("document.querySelector('#cbt-result-area').textContent.includes('Lexical resource')")
                        js("document.querySelector('#cbt-done-lobby-btn').click()")
                    print("PASS IELTS Academic process and General Training letter, two tasks, word count, recovery and ungraded reports")
                    return
                if "--filters" in sys.argv:
                    js("""const s=document.querySelector('[data-filter=skill]');s.value='listening';s.dispatchEvent(new Event('change'));
                       const d=document.querySelector('[data-filter=max_minutes]');d.value='15';d.dispatchEvent(new Event('change'))""")
                    eventually(lambda: js("document.querySelectorAll('.ex-start-btn').length===1 && document.querySelector('.glass-cefr-total')?.textContent.includes('1 bài')"))
                    js("document.querySelector('[data-filter=unclassified]').click()")
                    eventually(lambda: js("document.querySelector('.ex-start-btn')?.textContent.includes('Chưa phân loại')"))
                    call("Page.reload",ignoreCache=True)
                    eventually(lambda: js("!!window.OmniApp"))
                    js("document.querySelector('[data-view=aptis]').click()")
                    eventually(lambda: js("document.querySelector('[data-filter=unclassified]')?.checked && document.querySelectorAll('.ex-start-btn').length===1"))
                    js("document.querySelector('[data-cefr=PRE-A1]').click()")
                    eventually(lambda: js("document.querySelector('#ex-lobby-stage')?.textContent.includes('Không có bài phù hợp')"))
                    js("document.querySelector('[data-reset-filters]').click()")
                    eventually(lambda: js("document.querySelectorAll('.ex-start-btn').length===6"))
                    js("document.querySelector('[data-view=ielts]').click()")
                    eventually(lambda: js("!!document.querySelector('.ex-open-vol-btn')"))
                    js("""const sort=document.querySelector('[data-filter=sort]');sort.value='duration';sort.dispatchEvent(new Event('change'))""")
                    eventually(lambda: js("document.querySelectorAll('.ex-start-btn').length===12"))
                    first=js("document.querySelector('.ex-start-btn').dataset.id")
                    js("document.querySelectorAll('[data-page]')[1].click()")
                    eventually(lambda: js("document.querySelector('.ex-start-btn')?.dataset.id") not in (None,first))
                    screenshot("exam-library-filters")
                    print("PASS skill/duration/unclassified, account-scoped reload, Pre-A1 empty results, reset, sorting and pagination")
                    return
                if "--full-mock" in sys.argv:
                    js("document.querySelector('#aptis-full-mock').click()")
                    for i in range(5):
                        eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                        assert js("!document.querySelector('#brief-mode')")
                        js("""{const a=document.querySelector('#brief-chk-audio');if(a&&!a.checked)a.click();}
                            document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()""")
                        eventually(lambda: js("!!document.querySelector('#cbt-submit-btn')"))
                        if i == 4:
                            js("""const t=document.querySelector('[data-writing-part] textarea');t.value='Saturday';t.dispatchEvent(new Event('input',{bubbles:true}))""")
                        js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                        eventually(lambda: js("document.querySelector('#cbt-result-area [data-mock-report]')?.textContent.includes('%d/5')" % (i+1)))
                        if i == 1:
                            call("Page.reload",ignoreCache=True)
                            eventually(lambda: js("!!window.OmniApp"))
                            js("document.querySelector('[data-view=aptis]').click()")
                            eventually(lambda: js("document.querySelector('#aptis-full-mock')?.textContent.includes('Tiếp tục')"))
                            js("document.querySelector('#aptis-full-mock').click()")
                        elif i < 4:
                            js("document.querySelector('#cbt-next-component').click()")
                    report=js("document.querySelector('#cbt-result-area [data-mock-report]').textContent")
                    assert all(token in report for token in ['0/50','0/25','0/29','Chưa có câu trả lời','Chờ chấm']), report
                    screenshot("aptis-five-component-result")
                    print("PASS timed five-component navigation, resume between components, all five submissions and raw/unanswered/ungraded report")
                    return

                js(f"document.querySelector('.ex-start-btn[data-id=\"{pilot['id']}\"]').click()")
                eventually(lambda: js("!!document.getElementById('brief-chk-rules')"))
                if microphone:
                    js("document.querySelector('#brief-mic-test-btn').click()")
                    eventually(lambda: js("!!document.querySelector('audio[data-mic-check]')"))
                    js("document.querySelector('audio[data-mic-check]').play()")
                    eventually(lambda: js("document.querySelector('audio[data-mic-check]').ended"))
                    print("PASS Chromium synthetic microphone device, real MediaRecorder sample, signal detection and playback through ended")
                    return
                if "--practice-mode" in sys.argv:
                    js("""const mode=document.querySelector('#brief-mode');mode.value='practice';mode.dispatchEvent(new Event('change'));
                      document.querySelector('#brief-part').value='3';document.querySelector('#brief-chk-rules').click();
                      document.querySelector('#brief-start-exam-btn').click()""")
                    eventually(lambda: js("document.querySelector('#cbt-timer')?.textContent.includes('Luyện tập')"))
                    assert js("document.querySelectorAll('.cbt-pal-pill').length") == 7
                    call("Page.reload",ignoreCache=True)
                    eventually(lambda: js("document.querySelector('#cbt-timer')?.textContent.includes('Luyện tập')"))
                    assert js("document.querySelectorAll('.cbt-pal-pill').length") == 7
                    print("PASS untimed part selection and recovery")
                    return
                if speaking and "--strict-speaking" in sys.argv:
                    js("""document.querySelector('#brief-chk-audio').click();document.querySelector('#brief-chk-rules').click();
                      document.querySelector('#brief-start-exam-btn').click()""")
                    eventually(lambda: js("document.querySelector('#cbt-right-pane button')?.disabled===false"))
                    js("document.querySelector('#cbt-right-pane button').click()")
                    for n,seconds in enumerate((30,30,30,45,45,45,45,45,45,120),1):
                        if n==10:
                            eventually(lambda: js("document.querySelector('#cbt-right-pane [role=status]')?.textContent.startsWith('Chuẩn bị')"),timeout=30)
                            before=time.monotonic()
                        eventually(lambda: js("document.querySelector('#cbt-right-pane [role=status]')?.textContent.startsWith('Đang ghi')"),timeout=75)
                        if n==10: assert time.monotonic()-before>=59
                        before=time.monotonic()
                        eventually(lambda: js("document.querySelectorAll('audio[data-response]').length") == n,timeout=seconds+15)
                        assert time.monotonic()-before >= seconds-1
                        print(f"PASS automatic response {n}, {seconds}s",flush=True)
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                    print("PASS timed Speaking including 60 s preparation and automatic final submission")
                    return
                if speaking:
                    js("""const mode=document.querySelector('#brief-mode');mode.value='practice';mode.dispatchEvent(new Event('change'));
                      document.querySelector('#brief-chk-audio').click();document.querySelector('#brief-chk-rules').click();
                      document.querySelector('#brief-start-exam-btn').click()""")
                    eventually(lambda: js("document.querySelector('#cbt-right-pane button')?.disabled===false"))
                    js("document.querySelector('#cbt-right-pane button').click()")
                    for i in range(10):
                        if i==9:
                            eventually(lambda: js("document.querySelector('#cbt-right-pane [role=status]')?.textContent.startsWith('Chuẩn bị')"),timeout=30)
                            js("document.querySelectorAll('#cbt-right-pane button')[1].click()")
                        eventually(lambda: js("document.querySelector('#cbt-right-pane [role=status]')?.textContent.startsWith('Đang ghi')"),timeout=30)
                        if i in (3,6):
                            assert js("[...document.querySelectorAll('#cbt-left-pane img')].filter(img=>img.complete&&img.naturalWidth>0).length")== (1 if i==3 else 2)
                        time.sleep(.6)
                        js("document.querySelectorAll('#cbt-right-pane button')[1].click()")
                        eventually(lambda: js("document.querySelectorAll('audio[data-response]').length") == i+1)
                        if i==0:
                            call("Page.reload",ignoreCache=True)
                            eventually(lambda: js("document.querySelector('audio[data-response]') && document.querySelector('#cbt-right-pane button')?.disabled===false"))
                            js("document.querySelector('audio[data-response]').play()")
                            eventually(lambda: js("document.querySelector('audio[data-response]').ended"))
                            js("document.querySelector('#cbt-right-pane button').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                    assert js("""(async()=>{const r=await OmniAPI.get('/api/analytics/dashboard');
                      const a=r.exam_attempts.find(a=>a.skill==='speaking');
                      return a.assessment_status==='ungraded' && a.score_raw==null &&
                        Object.values(JSON.parse(a.details_json).answers).filter(Boolean).length===10})()""")
                    print("PASS ten recorded responses, prompt playback, photos, preparation, IndexedDB recovery/playback and ungraded submission (synthetic microphone, early finish in practice)")
                    return
                if listening or component:
                    js("document.querySelector('#brief-chk-audio').click()")
                js("document.querySelector('#brief-chk-rules').click(); document.querySelector('#brief-start-exam-btn').click()")
                if component:
                    js("window.k=OmniVault.scopedKey('zopalish_exam_sess_v1'); window.form=JSON.parse(localStorage[k]).exam")
                    assert js("""(async()=>{const ctx=new AudioContext(); try {
                      for(const clip of form.content.recordings){
                        const res=await fetch(clip.url); if(!res.ok)return false;
                        const buf=await ctx.decodeAudioData(await res.arrayBuffer());
                        if(buf.duration<1 || !buf.getChannelData(0).some(v=>Math.abs(v)>.005))return false;
                      }return form.content.recordings.length===20;
                    }finally{await ctx.close()}})()""")
                    js("""const i=form.questions.findIndex(q=>q.number===2);
                      document.querySelectorAll('.cbt-pal-pill')[i].click();
                      document.querySelector('[data-clip="2"]').click()""")
                    eventually(lambda: js("JSON.parse(localStorage[k]).recordingPlays?.['14-3']===1"))
                    call("Page.reload",ignoreCache=True)
                    eventually(lambda: js("document.querySelector('[data-clip=\"2\"]')?.textContent.includes('1/2')"))
                    assert js("document.querySelector('[data-clip=\"1\"]').textContent.includes('0/2')")
                    assert js("""(()=>{const f=JSON.parse(localStorage[OmniVault.scopedKey('zopalish_exam_sess_v1')]).exam;
                      return f.questions.every((q,i)=>{
                        document.querySelectorAll('.cbt-pal-pill')[i].click();
                        const card=document.querySelectorAll('.cbt-q-card')[i];
                        const sel=card.querySelector('select');
                        if(sel){sel.value=q.answer;sel.dispatchEvent(new Event('change',{bubbles:true}));return sel.value===q.answer}
                        const opt=[...card.querySelectorAll('input[type=radio]')].find(o=>o.value===q.answer);
                        opt.click();return opt.checked;
                      })})()""")
                    js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('25/25')"))
                    print("PASS Listening component: 20 decoded audible signals, speaker-specific replay/reload, all 25 keyed answers through the SPA")
                    return
                if listening:
                    call("Network.setBlockedURLs", urls=["https://*", "*V04-A-L1.mp3*"])
                    js("document.querySelector('#aptis-listen').click()")
                    eventually(lambda: js("document.querySelector('#aptis-listen-status').textContent.includes('Lỗi')"))
                    assert js("document.querySelector('#aptis-listen-status').textContent.startsWith('0/2')")
                    call("Network.setBlockedURLs", urls=["https://*"])
                    js("document.querySelector('#aptis-listen').click()")
                    eventually(lambda: js("document.querySelector('#aptis-listen-status').textContent.includes('1/2')"))
                    call("Page.reload", ignoreCache=True)
                    eventually(lambda: js("document.querySelector('#aptis-listen-status')?.textContent==='1/2 lượt phát'"))
                    js("document.querySelector('#aptis-listen').click()")
                    eventually(lambda: js("document.querySelector('#aptis-listen-status').textContent==='2/2 lượt phát'"), timeout=75)
                    assert js("document.querySelector('#aptis-listen').disabled")
                    print("PASS actual MP3 playing/ended, failed start free, persisted replay count, third play blocked")
                    return
                if reading:
                    assert js("document.querySelectorAll('.cbt-q-card:not([hidden]) select').length") == 5
                    js("document.querySelector('.aptis-note').scrollIntoView({block:'center'})")
                    screenshot("aptis-reading-note")
                    js("""const gap=document.querySelector('.cbt-q-card select'); gap.value='card';
                        gap.dispatchEvent(new Event('change',{bubbles:true}));
                        document.querySelector('[data-screen="2A"]').click();
                        const list=document.querySelector('.cbt-q-card:not([hidden]) .cbt-reorder-list');
                        list.firstElementChild.querySelector('.cbt-move-dn').click();
                        sessionStorage.order=list.innerText;
                        sessionStorage.deadline=JSON.parse(localStorage[OmniVault.scopedKey('zopalish_exam_sess_v1')]).endTimestampMs;
                        document.querySelector('[data-next]').click()""")
                    call("Page.reload", ignoreCache=True)
                    eventually(lambda: js("document.querySelector('[data-screen=\"2B\"]')?.getAttribute('aria-pressed')==='true'"))
                    js("document.querySelector('[data-prev]').click()")
                    assert js("document.querySelector('.cbt-q-card:not([hidden]) .cbt-reorder-list').innerText === sessionStorage.order")
                    assert js("JSON.parse(localStorage[OmniVault.scopedKey('zopalish_exam_sess_v1')]).endTimestampMs===Number(sessionStorage.deadline)")
                    for screen, choices in (("3", 4), ("4", 8)):
                        js(f"document.querySelector('[data-screen=\"{screen}\"]').click()")
                        assert js(f"""[...document.querySelectorAll('.cbt-q-card:not([hidden]) select')].filter(s=>s.options.length==={choices+1}).length""")==7
                    js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('1/29')"))
                    scores = js("""(async()=>{
                      const id = %d;
                      const form = await (await fetch('/api/exams/'+id)).json();
                      const items = form.questions || form.exam.questions;
                      const order = items.find(q=>q.item_type==='reorder');
                      const answers = Object.fromEntries(items.map(q=>[q.id,q.answer]));
                      const send=async()=>{const r=await fetch('/api/exams/'+id+'/submit',{method:'POST',
                        headers:{'Content-Type':'application/json'},body:JSON.stringify({answers})});
                        if(!r.ok) throw Error(r.status); const result=await r.json();return result.score_raw};
                      const full=await send();const parts=order.answer.split('|');
                      [parts[0],parts[1]]=[parts[1],parts[0]];answers[order.id]=parts.join('|');
                      const partial=await send();parts[0]=parts[1];answers[order.id]=parts.join('|');
                      return [full,partial,await send()]
                    })()""" % pilot["id"])
                    assert scores == [29,27,24], scores
                    print("PASS Reading: inline gaps, two ordering tasks, persisted order and deadline, four speakers, eight headings, submitted raw result")
                    return
                assert js("document.querySelectorAll('[data-writing-part] textarea').length") == 11
                js("""window.sessionKey = OmniVault.scopedKey('zopalish_exam_sess_v1');
                    sessionStorage.testKey = sessionKey;
                    sessionStorage.deadline = JSON.parse(localStorage[sessionKey]).endTimestampMs;
                    window.fields = [...document.querySelectorAll('[data-writing-part] textarea')];
                    window.limits = [[1,5],[1,5],[1,5],[1,5],[1,5],[20,30],[30,40],[30,40],[30,40],[40,50],[120,150]];""")
                assert js("""fields.every((field, i) => {
                    const [lo, hi] = limits[i];
                    return [lo,hi,hi+1].every(n => {
                      field.value = Array(n).fill('word').join(' ');
                      field.dispatchEvent(new Event('input', {bubbles:true}));
                      const label = document.getElementById(field.getAttribute('aria-describedby')).textContent;
                      return label.startsWith(n+' từ') && label.includes(lo+'–'+hi) &&
                        label.includes('vượt') === (n > hi) && field.value.split(' ').length === n;
                    });
                })""")
                js("document.querySelector('[data-flag]').click(); document.querySelector('#writing-next').click()")
                js("sessionStorage.answers = JSON.stringify(JSON.parse(localStorage[sessionKey]).answers)")
                call("Page.reload", ignoreCache=True)
                try:
                    eventually(lambda: js("!!document.querySelector('#writing-prev') && document.querySelector('[data-writing-part=\"2\"]')?.hidden === false"))
                except AssertionError:
                    print(js("""({ready:document.readyState,locked:window.OmniExams?.hasActiveLockedSession(),part:JSON.parse(localStorage[sessionStorage.testKey]||'{}').writingPart,
                      panel:document.getElementById('view-exams')?.textContent.slice(-300),parts:[...document.querySelectorAll('[data-writing-part]')].map(e=>[e.dataset.writingPart,e.hidden])})"""))
                    raise
                assert js("""document.querySelector('[data-flag]').checked &&
                    !document.querySelector('[data-writing-part="2"]').hidden &&
                    JSON.parse(localStorage[sessionStorage.testKey]).endTimestampMs === Number(sessionStorage.deadline) &&
                    [...document.querySelectorAll('[data-writing-part] textarea')].every(f =>
                      JSON.parse(sessionStorage.answers)[f.name.slice(6)] === f.value)""")
                call("Emulation.setDeviceMetricsOverride", width=390, height=844, mobile=True, deviceScaleFactor=1)
                js("document.querySelector('#writing-next').click(); document.querySelector('#writing-prev').click()")
                assert js("!document.querySelector('[data-writing-part=\"2\"]').hidden")
                js("document.querySelector('#cbt-submit-btn').click(); document.querySelector('#cbt-cfm-cancel').click()")
                assert js("!!localStorage[sessionStorage.testKey]")
                js("document.querySelector('#cbt-submit-btn').click(); document.querySelector('#cbt-cfm-ok').click()")
                eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                attempt = js("(async()=> (await OmniAPI.get('/api/analytics/dashboard')).exam_attempts[0])()")
                assert attempt["assessment_status"] == "ungraded" and attempt["score_converted"] is None
                assert json.loads(attempt["details_json"])["answers"] == json.loads(js("sessionStorage.answers"))
                print("PASS writing: 11 fields, 33 boundary checks, navigation, flags, reload, shared deadline, mobile viewport, submission, persisted history")
                core = next(e for e in exams if e["slug"] == "zopalish-aptis-core-01")
                js("document.querySelector('#cbt-done-lobby-btn').click()")
                js("OmniExams.renderExamsLobby('APTIS')")
                eventually(lambda: js("document.querySelectorAll('.ex-merge-chk').length >= 2"))
                for eid in (core["id"], pilot["id"]):
                    js(f"document.querySelector('.ex-merge-chk[data-id=\"{eid}\"]').click()")
                js("document.querySelector('#ex-preset-merged').click()")
                eventually(lambda: js("!!document.getElementById('brief-chk-rules')"))
                js("document.querySelector('#brief-chk-rules').click(); document.querySelector('#brief-start-exam-btn').click()")
                assert js("document.querySelectorAll('.cbt-q-card:not([hidden]) input[type=radio]').length") == 3
                assert js("document.querySelectorAll('.cbt-pal-pill').length") == 50
                js("document.querySelectorAll('.cbt-pal-pill')[25].click()")
                assert js("""[...document.querySelectorAll('.cbt-q-card:not([hidden]) select')].length === 5 &&
                    [...document.querySelectorAll('.cbt-q-card:not([hidden]) select')].every(s =>
                      new Set([...s.options].map(o => o.value).filter(Boolean)).size === 10)""")
                js("""const pick = document.querySelector('.cbt-q-card:not([hidden]) select');
                    pick.value = 'receipt'; pick.dispatchEvent(new Event('change', {bubbles:true}));
                    document.querySelector('.cbt-q-card:not([hidden]) .cbt-flag-btn').click()""")
                call("Page.reload", ignoreCache=True)
                eventually(lambda: js("document.querySelector('.cbt-q-card:not([hidden]) select')?.value === 'receipt'"))
                assert js("document.querySelector('.cbt-q-card:not([hidden]) .cbt-flag-btn').getAttribute('aria-pressed')") == "true"
                js("document.querySelector('#cbt-submit-btn').click(); document.querySelector('#cbt-cfm-ok').click()")
                eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('1/50')"))
                assert js("!!document.querySelector('#cbt-next-component')")
                call("Page.reload", ignoreCache=True)
                eventually(lambda: js("[...document.querySelectorAll('button')].some(b => b.textContent.includes('Tiếp tục hợp phần'))"))
                js("[...document.querySelectorAll('button')].find(b => b.textContent.includes('Tiếp tục hợp phần')).click()")
                eventually(lambda: js("!!document.querySelector('#brief-start-exam-btn')"))
                js("document.querySelector('#brief-chk-rules').click(); document.querySelector('#brief-start-exam-btn').click()")
                assert js("document.querySelectorAll('[data-writing-part] textarea').length") == 11
                assert js("JSON.parse(localStorage[sessionStorage.testKey]).endTimestampMs - JSON.parse(localStorage[sessionStorage.testKey]).startedAtMs") == 3000000
                # Restore an expired deadline to exercise the real timeout path.
                js("""const k = sessionStorage.testKey; const s = JSON.parse(localStorage[k]);
                    s.endTimestampMs = Date.now()-1000; localStorage[k] = JSON.stringify(s);""")
                call("Page.reload", ignoreCache=True)
                eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa có câu trả lời')"))
                print("PASS Core: 50 answer slots, grouped vocabulary, persisted selection and flag, 1/50 raw, recovered Next Skill and writing timeout")
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    browser, port = sys.argv[1:3]
    env = dict(os.environ, ZOPALISH_V09_STAGE="1", ZOPALISH_STAGE_EPHEMERAL="1", OMNI_SKIP_PREWARM="1", TURSO_DATABASE_URL="",
               TURSO_AUTH_TOKEN="", DATABASE_URL="", GDRIVE_SERVICE_ACCOUNT_JSON="", GROQ_API_KEY="")
    if "--default-catalog" in sys.argv:
        assert os.name == "nt", "Default local test requires the Windows in-memory fallback"
        env["ZOPALISH_V09_STAGE"] = "0"
    server = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "backend.server:app",
        "--host", "127.0.0.1", "--port", str(int(port)), "--no-access-log"], env=env, cwd=ROOT)
    try:
        def ready():
            if server.poll() is not None:
                raise RuntimeError("Test server failed to start")
            try:
                return local_http.open(f"http://127.0.0.1:{int(port)}/health", timeout=1).status == 200
            except OSError:
                return False
        eventually(ready)
        run(browser, port, reading="--reading" in sys.argv[3:], listening="--listening" in sys.argv[3:],
            microphone="--microphone" in sys.argv[3:], component="--listening-component" in sys.argv[3:])
    finally:
        server.terminate()
        server.wait(timeout=10)
