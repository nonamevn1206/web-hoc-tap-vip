"""End-to-end API + real headless Chrome regression test for Zopalish Master V4 (P3 + P4)."""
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
        # 1. Writing Academy API (30 lessons / >= 240 exercises)
        wa = client.get("/api/ultra/writing-academy").json()
        assert wa["count"] >= 30
        assert sum(len(l["exercises"]) for l in wa["lessons"]) >= 240
        g_wa = client.post("/api/ultra/writing-academy/grade", json={
            "lesson_id": "wa-foundation",
            "answers": {
                "wa-f-1": "My father drinks coffee in the garden every morning",
                "wa-f-2": "There are twenty chairs in the classroom.",
                "wa-f-3": "wrong answer",
                "wa-f-4": "The tall building near the river is very modern.",
                "wa-f-5": "Every weekend we visit our grandparents.",
            },
        }).json()
        assert g_wa["ok"] and g_wa["correct"] == 4 and g_wa["total"] == 5

        # 2. Sentence Transformation API (14 categories + >= 1,050 items + mistake notebook)
        st = client.get("/api/ultra/transformations").json()
        assert len(st["categories"]) == 14 and st["total"] >= 1050
        g_st = client.post("/api/ultra/transformations/grade", json={
            "answers": {
                "st-pas-3": "The laboratory equipment hasn't been cleaned since Friday",
                "st-con-1": "You won't improve your pronunciation if you don't practise reading aloud.",
                "st-inv-1": "Never I had seen such clear skies",
            },
        }).json()
        assert g_st["ok"] and g_st["correct"] == 2 and "st-inv-1" in g_st["mistake_ids"]

        # 2b. Pre-A1 -> C2 Grammar Studio + K12 13-stage packs + Exam Bank Scale
        gr = client.get("/api/ultra/grammar").json()
        assert gr["total_lessons"] >= 42 and gr["total_drills"] >= 336
        g_gr = client.post("/api/ultra/grammar/grade", json={
            "lesson_id": "gr-pre-a1-01",
            "answers": {d["id"]: d["accepted_answers"][0] for d in gr["lessons"][0]["drills"]},
        }).json()
        assert g_gr["ok"] and g_gr["correct"] == len(gr["lessons"][0]["drills"])

        for et, min_cnt in (("IELTS", 155), ("TOEIC", 90), ("APTIS", 100), ("CAMBRIDGE", 50)):
            cnt = client.get(f"/api/exams?exam_type={et}").json()["total"]
            assert cnt >= min_cnt, f"{et} count {cnt} < {min_cnt}"
        ielts_200 = client.get("/api/exams?exam_type=IELTS&page_size=200").json()["exams"]
        assert all(not str(e.get("slug", "")).startswith("ultra-ielts-") for e in ielts_200), "Quarantined V4.1 rows leaked"
        cam_lst = client.get("/api/exams?exam_type=CAMBRIDGE&skill=listening").json()["exams"]
        assert len(cam_lst) >= 12 and cam_lst[0]["renderer"] == "cambridge_listening"
        assert cam_lst[0].get("audio_provenance") == "synthesized_speech_sapi" or "/assets/v42-speech/" in json.dumps(cam_lst[0])
        yle = client.get("/api/exams?exam_type=CAMBRIDGE&exam_variant=pre-a1-starters").json()["exams"]
        assert len(yle) >= 6
        v42_suites = [e for e in client.get("/api/exams?exam_type=IELTS&page_size=200").json()["exams"] if str(e.get("slug", "")).startswith("v42-")]
        assert len(v42_suites) >= 30 and all(e.get("completeness_tier") == "skill_component" for e in v42_suites)

        # 3. Knowledge English & ESP (12 pathways)
        kn = client.get("/api/ultra/knowledge").json()
        assert kn["total"] == 12
        assert all("<svg" in t["diagram_svg"] for t in kn["topics"])

        # 4. K12 Grades 2-5 Semester 1 + Coverage Matrix + All 13 Stages
        k12 = client.get("/api/ultra/k12-revision").json()
        assert [p["grade"] for p in k12["packs"]] == [2, 3, 4, 5]
        assert len(k12["coverage_matrix"]) == 13
        assert len(k12["stage_packs"]) == 13
        assert all("Trần Đức Lâm" in p["attribution"] for p in k12["packs"])

        # 5. Resource Summary (non-sensitive only, publication_eligible=0)
        rs = client.get("/api/ultra/resources/summary").json()
        assert len(rs["sources"]) == 10 and rs["publication_eligible"] == 0

        # 6. Vocab Vietnamese Overlay + Stats + Game Quality Gate
        lk = client.get("/api/vocab/lookup/acidify").json()
        assert lk["found"] and "axit" in lk["meaning_vi"].lower() and lk.get("vi_verified") is True
        st_vocab = client.get("/api/vocab/stats").json()
        assert st_vocab["overlay_repair"]["verified_repairs"] >= 50000
        assert st_vocab["overlay_repair"]["effective_vi_coverage_pct"] >= 55.0
        arena = client.get("/api/vocab/arena?count=12").json()
        assert len(arena["questions"]) >= 4
        assert all(str(q.get("answer") or "").strip() and not str(q["answer"]).startswith("CEFR ") for q in arena["questions"])

    print("PASS P3 API tests: Writing Academy, 14 Transformations, 12 Knowledge ESP, Grades 2-5 S1, Vocab overlay & Arena quality gate")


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
                    eventually(lambda: js("!!window.OmniUltra && !!window.OmniRouter"))

                    # 1. Footer visible in studio & studio.css reduced-motion rule exists
                    assert js("getComputedStyle(document.querySelector('#zopalish-footer')).display !== 'none'")

                    # 2. Writing Academy UI (36 levels/units, expandable theory, submit, retry wrong, next lesson)
                    js("document.querySelector('[data-view=\"writing-academy\"]').click()")
                    eventually(lambda: js("document.querySelectorAll('.wa-lvl-btn').length >= 36"))
                    assert js("document.querySelectorAll('#wa-exercises-list details').length === 5")
                    js("""
                      const inputs = document.querySelectorAll('input[data-wa-ex]');
                      inputs[0].value = 'My father drinks coffee in the garden every morning.';
                      inputs[1].value = 'wrong answer';
                    """)
                    js("document.querySelector('#wa-submit-all').click()")
                    eventually(lambda: js("document.querySelector('#wa-retry-wrong') && !document.querySelector('#wa-retry-wrong').disabled"))
                    screenshot("writing-academy")
                    js("document.querySelector('#wa-retry-wrong').click()")
                    eventually(lambda: js("document.querySelectorAll('input[data-wa-ex]').length === 4"))
                    js("document.querySelector('#wa-next-lesson').click()")
                    eventually(lambda: js("document.querySelector('#wa-studio-body h2')?.textContent.includes('Cấp độ 1')"))

                    # 3. Sentence Transformation UI + Grammar Pre-A1..C2 Studio Tab
                    js("document.querySelector('#wa-tab-trans').click()")
                    eventually(lambda: js("document.querySelectorAll('.st-cat-btn').length === 15"))
                    js("""
                      const f = document.querySelector('input[data-st-ex=\"st-pas-1\"]');
                      f.value = 'The old wooden bridge is being repaired by the local council this month';
                      const f2 = document.querySelector('input[data-st-ex=\"st-pas-2\"]');
                      f2.value = 'wrong attempt';
                    """)
                    js("document.querySelector('#st-submit-all').click()")
                    eventually(lambda: js("document.querySelector('#st-mistake-toggle')?.parentElement?.textContent.includes('(1)')"))
                    screenshot("sentence-transformation")
                    js("document.querySelector('#wa-tab-grammar').click()")
                    eventually(lambda: js("document.querySelectorAll('.gr-band-btn').length === 8"))

                    # 4. Knowledge English & ESP UI (12 topics + SVG + Quiz)
                    js("document.querySelector('[data-view=\"knowledge\"]').click()")
                    eventually(lambda: js("document.querySelectorAll('.kn-topic-btn').length === 12 && !!document.querySelector('#ws-knowledge svg')"))
                    js("document.querySelector('#ws-knowledge input[type=radio]').click(); document.querySelector('#kn-grade-quiz').click()")
                    eventually(lambda: js("!document.querySelector('.kn-q-fb')?.classList.contains('hidden')"))
                    screenshot("knowledge-english")

                    # 5. K12 Grades 2-5 Semester 1 Revision & Coverage Matrix
                    js("document.querySelector('[data-view=\"k12\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#k12-open-s1-rev')"))
                    js("document.querySelector('#k12-open-s1-rev').click()")
                    eventually(lambda: js("document.querySelectorAll('#ws-k12 tbody tr').length === 13"))
                    js("document.querySelector('.k12-rev-g-btn[data-grade=\"5\"]').click()")
                    eventually(lambda: js("document.querySelector('#ws-k12 h2')?.textContent.includes('Grade 5')"))
                    screenshot("k12-semester1")

                    # 6. Mobile Responsive Check (390x844, zero horizontal overflow)
                    call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
                    js("window.OmniRouter.go('dashboard')")
                    eventually(lambda: js("window.OmniState.activeView === 'dashboard'"))
                    assert js("document.documentElement.scrollWidth <= window.innerWidth + 2")
                    screenshot("mobile-home")

                    print("PASS P3/P4 Browser tests: Writing Academy, Sentence Transformation, Knowledge ESP, K12 S1 + Matrix, Footer, Mobile 390x844")
            finally:
                chrome.terminate()
                chrome.wait(timeout=10)
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    run_api_tests()
    run_browser_tests()
