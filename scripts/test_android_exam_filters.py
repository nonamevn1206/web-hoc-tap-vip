"""Verify the debug WebView on the isolated emulator through an adb-forwarded CDP port."""
import base64
import itertools
import json
from pathlib import Path
import sys
import time
from urllib.request import ProxyHandler, build_opener

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
http = build_opener(ProxyHandler({}))
targets = json.load(http.open(f"http://127.0.0.1:{int(sys.argv[1])}/json/list",timeout=4))
target = next(t for t in targets if t["url"].startswith("http://127.0.0.1:8088/"))
with connect(target["webSocketDebuggerUrl"], proxy=None) as ws:
    ids = itertools.count(1)

    def call(method, **params):
        seq = next(ids)
        ws.send(json.dumps(dict(id=seq,method=method,params=params)))
        while True:
            msg = json.loads(ws.recv(timeout=15))
            if msg.get("id") == seq:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def js(expr):
        result = call("Runtime.evaluate",expression=expr,returnByValue=True,awaitPromise=True,userGesture=True)
        if "exceptionDetails" in result:
            raise AssertionError(result["exceptionDetails"])
        return result["result"].get("value")

    def wait(expr):
        for _ in range(300):
            if js("Boolean(" + expr + ")"): return
            time.sleep(.1)
        raise AssertionError(expr)

    call("Network.enable")
    call("Network.setBlockedURLs",urls=["https://*", "*/api/music/audio-stream*", "*/api/tts/*"])
    call("Page.reload", ignoreCache=True)
    wait("window.OmniApp && window.OmniExams")
    assert js("location.origin === 'http://127.0.0.1:8088'")
    if js("window.OmniExams.hasActiveLockedSession()"):
        wait("document.querySelector('.aptis-note select')?.value==='card'")
        js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
        wait("document.querySelector('#cbt-done-lobby-btn')")
        js("document.querySelector('#cbt-done-lobby-btn').click()")
    js("document.querySelector('button[onclick*=exams]').click()")
    wait("document.querySelector('[data-reset-filters]')")
    js("document.querySelector('[data-reset-filters]').click()")
    wait("document.querySelector('.ex-lvl1-card[data-sys=APTIS]')")
    js("document.querySelector('.ex-lvl1-card[data-sys=APTIS]').click()")
    wait("document.querySelectorAll('.ex-start-btn').length === 6")
    assert js("getComputedStyle(document.querySelector('[data-view=pricing]')).display==='none'")
    js("""const skill=document.querySelector('[data-filter=skill]');skill.value='reading';
          skill.dispatchEvent(new Event('change'));document.querySelector('[data-filter=unclassified]').click()""")
    wait("document.querySelectorAll('.ex-start-btn').length===1 && document.querySelector('.ex-start-btn').textContent.includes('35')")
    js("document.querySelector('.ex-start-btn').click()")
    wait("document.querySelector('#brief-chk-rules')")
    js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
    wait("document.querySelectorAll('.aptis-note select').length===5")
    js("const gap=document.querySelector('.aptis-note select');gap.value='card';gap.dispatchEvent(new Event('change',{bubbles:true}))")
    call("Page.reload",ignoreCache=True)
    wait("document.querySelector('.aptis-note select')?.value==='card'")
    js("document.querySelector('.aptis-note').scrollIntoView({block:'center'})")
    screenshot = ROOT / ".cache/v09/evidence/android-aptis-reading.png"
    screenshot.write_bytes(base64.b64decode(call("Page.captureScreenshot",format="png")["data"]))
    print("PASS Android WebView library, monetization navigation, combined filters, Reading inline controls and answer recovery")
