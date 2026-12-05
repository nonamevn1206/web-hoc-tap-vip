"""End-to-end API + real headless Chrome regression test for Zopalish Master V4 (P1 + P2)."""
import base64
import itertools
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import ProxyHandler, build_opener

from fastapi.testclient import TestClient
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.update(
    ZOPALISH_V09_STAGE="1",
    ZOPALISH_STAGE_EPHEMERAL="1",
    MONETIZATION_ENABLED="false",
    OMNI_SKIP_PREWARM="1",
    TURSO_DATABASE_URL="",
    TURSO_AUTH_TOKEN="",
    DATABASE_URL="",
    GDRIVE_SERVICE_ACCOUNT_JSON="",
    GROQ_API_KEY="",
)

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EVIDENCE = ROOT / ".cache" / "ultra" / "evidence"
local_http = build_opener(ProxyHandler({}))


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def eventually(fn, timeout: float = 20.0):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        val = fn()
        if val:
            return val
        time.sleep(0.15)
    raise AssertionError(f"Timed out waiting for {fn}")


def run_api_tests() -> None:
    from backend.server import app

    with TestClient(app) as client:
        # 1. Monetization shutdown
        cfg = client.get("/api/public/commercial-config").json()
        assert cfg["monetization_enabled"] is False and cfg["plans"] == []
        assert client.post("/api/checkout/request", json={"plan": "promax"}).status_code == 403
        assert client.post("/api/promos/spin-lucky").status_code == 403
        assert client.post("/api/promos/redeem-trial", json={"code": "FREE"}).status_code == 403
        acc = client.get("/api/access/check?feature=promax").json()
        assert acc["allowed"] is True

        # 2. Combined filters & zero silent fallback
        ielts_ac = client.get("/api/exams?exam_type=IELTS&exam_variant=academic").json()
        assert ielts_ac["total"] >= 10
        assert all(e["exam_variant"] == "academic" for e in ielts_ac["exams"])

        ielts_gt = client.get("/api/exams?exam_type=IELTS&exam_variant=general-training").json()
        assert ielts_gt["total"] >= 5
        assert all(e["exam_variant"] == "general-training" for e in ielts_gt["exams"])

        # R1 IELTS Speaking & Listening drills present
        r1_spk = client.get("/api/exams/100023").json()["exam"]
        assert r1_spk["content"]["renderer"] == "recorded_productive_practice" and len(r1_spk["questions"]) == 8
        r1_lis = client.get("/api/exams/100026").json()["exam"]
        assert r1_lis["content"]["renderer"] == "master_audio_drill" and len(r1_lis["questions"]) == 10

        cam_all = client.get("/api/exams?exam_type=CAMBRIDGE").json()
        assert cam_all["total"] >= 50
        cam_schools = client.get("/api/exams?exam_type=CAMBRIDGE&exam_variant=a2-key-for-schools").json()
        assert cam_schools["total"] >= 1 and any(e["id"] == 100202 for e in cam_schools["exams"])

        toeic_img = client.get("/api/exams?exam_type=TOEIC&has_image=true").json()
        assert any(e["id"] == 100101 for e in toeic_img["exams"])
        assert any(e["id"] == 100102 for e in toeic_img["exams"])

        empty = client.get("/api/exams?exam_type=CAMBRIDGE&cefr=C2").json()
        assert empty["total"] == 0 and empty["exams"] == []

        # 3. Cambridge A2 Key scoring (Parts 1-5 objective + Parts 6-7 ungraded)
        cam_detail = client.get("/api/exams/100201").json()["exam"]
        qs = cam_detail["questions"]
        assert len(qs) == 32
        answers = {q["id"]: q["answer"] for q in qs if q.get("item_type") != "writing_prompt"}
        answers["k-p6"] = "Hi Alex, let us cycle along the river path at 9 AM on Sunday. Please bring your helmet and water."
        answers["k-p7"] = "Two friends started a sunny morning hike in the hills. Suddenly dark clouds brought heavy rain and they lost their map. Fortunately they found a warm mountain cafe and drank hot tea."
        sub = client.post("/api/exams/100201/submit", json={"answers": answers, "duration_sec": 120}).json()
        assert sub["ok"] is True
        assert sub["score_raw"] == 30.0 and sub["max_score"] == 30.0
        assert sub["score_converted"] is None
        assert sub["assessment_status"] == "raw_partial_ungraded"

    print("PASS API tests: monetization 403s, combined filters, zero silent fallback, Cambridge 30/30 + ungraded writing")


def run_browser_tests() -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(
        [sys.executable, "-B", "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    def server_ready() -> bool:
        try:
            return local_http.open(base + "/health", timeout=1).status == 200
        except Exception:
            return False

    try:
        eventually(server_ready, timeout=20)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache" / "v09", ignore_cleanup_errors=True) as profile:
            chrome = subprocess.Popen(
                [
                    CHROME,
                    "--use-fake-device-for-media-stream",
                    "--use-fake-ui-for-media-stream",
                    "--headless",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--disable-dev-shm-usage",
                    "--remote-debugging-port=0",
                    f"--user-data-dir={profile}",
                    "about:blank",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                port_file = Path(profile) / "DevToolsActivePort"
                eventually(lambda: port_file.exists())
                debug = port_file.read_text().splitlines()[0]
                target = json.load(local_http.open(f"http://127.0.0.1:{debug}/json/list", timeout=5))[0]
                with connect(target["webSocketDebuggerUrl"], proxy=None) as ws:
                    ids = itertools.count(1)

                    def call(method, **params):
                        seq = next(ids)
                        ws.send(json.dumps({"id": seq, "method": method, "params": params}))
                        while True:
                            msg = json.loads(ws.recv(timeout=20))
                            if msg.get("id") == seq:
                                if "error" in msg:
                                    raise RuntimeError(msg["error"])
                                return msg["result"]

                    def js(code):
                        reply = call(
                            "Runtime.evaluate",
                            expression=code,
                            returnByValue=True,
                            awaitPromise=True,
                            userGesture=True,
                        )
                        if "exceptionDetails" in reply:
                            raise AssertionError(reply["exceptionDetails"])
                        return reply["result"].get("value")

                    def screenshot(name: str):
                        (EVIDENCE / f"{name}.png").write_bytes(
                            base64.b64decode(call("Page.captureScreenshot", format="png")["data"])
                        )

                    call("Network.enable")
                    call("Network.setBlockedURLs", urls=["https://*"])
                    call("Page.enable")
                    call("Emulation.setDeviceMetricsOverride", width=1365, height=900, deviceScaleFactor=1, mobile=False)
                    call("Page.navigate", url=base)
                    eventually(lambda: js("!!window.OmniExams && !!window.OmniApp"))

                    # 1. Monetization hidden in UI
                    assert js("getComputedStyle(document.querySelector('[data-view=pricing]')).display === 'none'")

                    # 2. Combined filters in Browser + Empty State + Reset
                    js("document.querySelector('button[onclick*=exams]').click()")
                    eventually(lambda: js("!!document.querySelector('[data-filter=exam_variant]')"))
                    js("""
                      const et = document.querySelector('[data-filter=exam_type]');
                      et.value = 'CAMBRIDGE'; et.dispatchEvent(new Event('change'));
                    """)
                    eventually(lambda: js("document.querySelectorAll('.ex-start-btn').length >= 3 && parseInt(document.querySelector('.glass-cefr-total')?.textContent || '0', 10) >= 50"))
                    js("""
                      const ev = document.querySelector('[data-filter=exam_variant]');
                      ev.value = 'a2-key-for-schools'; ev.dispatchEvent(new Event('change'));
                    """)
                    eventually(lambda: js("document.querySelectorAll('.ex-start-btn').length >= 1"))
                    js("document.querySelector('[data-cefr=C2]').click()")
                    eventually(lambda: js("document.querySelector('#ex-lobby-stage')?.textContent.includes('Không có bài luyện phù hợp')"))
                    screenshot("filters-empty-state")
                    js("document.querySelector('[data-empty-reset]').click()")
                    eventually(lambda: js("document.querySelectorAll('.ex-lvl1-card').length === 5"))

                    # 3. IELTS Academic Line Graph Writing (R1 100003 SVG img + Ultra 100011 interactive SVG) + reload recovery + ungraded submit
                    js("document.querySelector('.ex-lvl1-card[data-sys=IELTS]').click()")
                    eventually(lambda: js("!!document.querySelector('[data-writing-variant=\"100003\"]')"))
                    js("document.querySelector('[data-writing-variant=\"100003\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                    js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                    eventually(lambda: js("!!document.querySelector('#essay-task1') && document.querySelector('.ielts-writing-figure img')?.naturalWidth > 0"))
                    js("document.querySelector('#cbt-end-early-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("!!document.querySelector('[data-writing-variant=\"100011\"]')"))
                    js("document.querySelector('[data-writing-variant=\"100011\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                    js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                    eventually(lambda: js("!!document.querySelector('#essay-task1') && !!document.querySelector('#cbt-left-pane svg polyline')"))
                    js("""
                      const f = document.querySelector('#essay-task1');
                      f.value = 'Library digital e-book downloads grew strongly from 2016 to 2024.';
                      f.dispatchEvent(new Event('input', {bubbles: true}));
                      document.querySelectorAll('#cbt-left-pane nav button')[1].click();
                    """)
                    screenshot("ielts-academic-line-chart")
                    call("Page.reload", ignoreCache=True)
                    eventually(lambda: js("document.querySelector('#essay-task1')?.value.includes('Library digital')"))
                    assert js("document.querySelector('#words-task1')?.textContent.includes('10 words')")
                    js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                    js("document.querySelector('#cbt-done-lobby-btn').click()")

                    # 4. TOEIC Writing 8 Tasks (100102) + CC0 photo decode + reload recovery + submit
                    js("document.querySelector('[data-view=toeic]').click()")
                    eventually(lambda: js("!!document.querySelector('[data-toeic-sw=\"100102\"]')"))
                    js("document.querySelector('[data-toeic-sw=\"100102\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                    js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                    eventually(lambda: js("document.querySelectorAll('#cbt-left-pane nav button').length === 8"))
                    eventually(lambda: js("document.querySelector('#cbt-left-pane img')?.complete && document.querySelector('#cbt-left-pane img')?.naturalWidth > 0"))
                    screenshot("toeic-writing-q1-photo")
                    js("""
                      const f = document.querySelector('#toeic-wr-toeic-wr-1');
                      f.value = 'A white coffee cup sits on the wooden table.';
                      f.dispatchEvent(new Event('input', {bubbles: true}));
                    """)
                    call("Page.reload", ignoreCache=True)
                    eventually(lambda: js("document.querySelector('#toeic-wr-toeic-wr-1')?.value.includes('coffee cup')"))
                    js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Chưa chấm điểm')"))
                    js("document.querySelector('#cbt-done-lobby-btn').click()")

                    # 5. TOEIC Speaking 11 Tasks (100101) mount + synthetic mic + audio prompt + end early
                    eventually(lambda: js("!!document.querySelector('[data-toeic-sw=\"100101\"]')"))
                    js("document.querySelector('[data-toeic-sw=\"100101\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#brief-chk-audio')"))
                    js("document.querySelector('#brief-chk-audio').click();document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                    eventually(lambda: js("document.querySelector('#cbt-left-pane h3')?.textContent.includes('1/11')"))
                    eventually(lambda: js("!document.querySelector('#cbt-right-pane button.pill-tab')?.disabled"))
                    js("document.querySelector('#cbt-right-pane button.pill-tab').click()")
                    eventually(lambda: js("/Đang phát|Chuẩn bị|Đang ghi/.test(document.querySelector('#cbt-right-pane [role=status]')?.textContent || '')"))
                    screenshot("toeic-speaking-11")
                    js("document.querySelector('#cbt-end-early-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("!!document.querySelector('.ex-lvl1-card') || !!document.querySelector('.ex-open-vol-btn')"))

                    # 6. Cambridge A2 Key R&W (100201) 7 parts, 3-panel SVG storyboard, reload recovery, submit 1/30
                    js("window.OmniExams.renderExamsLobby('CAMBRIDGE')")
                    eventually(lambda: js("!!document.querySelector('.ex-open-vol-btn')"))
                    js("(([...document.querySelectorAll('.ex-open-vol-btn')].find(b => b.closest('.glass-card')?.textContent.includes('Zopalish · Cambridge A2 Key'))) || document.querySelector('.ex-open-vol-btn')).click()")
                    eventually(lambda: js("!!document.querySelector('.ex-start-btn[data-id=\"100201\"]')"))
                    js("document.querySelector('.ex-start-btn[data-id=\"100201\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#brief-chk-rules')"))
                    js("document.querySelector('#brief-chk-rules').click();document.querySelector('#brief-start-exam-btn').click()")
                    eventually(lambda: js("document.querySelectorAll('#cbt-left-pane nav button').length === 7"))
                    js("document.querySelector('input[name=\"cbt-q-k-p1-1\"]').click()")
                    js("document.querySelectorAll('#cbt-left-pane nav button')[6].click()")
                    eventually(lambda: js("!!document.querySelector('#cam-left-body svg')"))
                    js("""
                      const ta = document.querySelector('#cam-wr-k-p7');
                      ta.value = 'Two friends hiked into the hills on a sunny morning before sudden rain soaked their trail map and led them to a warm cafe.';
                      ta.dispatchEvent(new Event('input', {bubbles: true}));
                    """)
                    screenshot("cambridge-a2-key-part7")
                    call("Page.reload", ignoreCache=True)
                    eventually(lambda: js("document.querySelector('#cam-wr-k-p7')?.value.includes('Two friends hiked')"))
                    js("document.querySelector('#cbt-submit-btn').click();document.querySelector('#cbt-cfm-ok').click()")
                    eventually(lambda: js("document.querySelector('#cbt-result-area')?.textContent.includes('Đúng 1/30')"))
                    screenshot("cambridge-a2-key-result")

                    print("PASS Browser tests: monetization UI hidden, combined filters & empty reset, IELTS Academic chart, TOEIC Writing 8 tasks, TOEIC Speaking 11 tasks, Cambridge A2 Key 7 parts & recovery")
            finally:
                chrome.terminate()
                chrome.wait(timeout=10)
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    run_api_tests()
    run_browser_tests()
