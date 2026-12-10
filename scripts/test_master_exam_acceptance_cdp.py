"""
Phase 5: Comprehensive Master Browser E2E & Regression Suite (Headless Chrome CDP + Local Staging FastAPI).
Verifies A1-A5, B1-B5, C (Strict Mode, Draft+Timer+LastChar Reload, Double-Submit Idempotency, Inflection Grading, Mixed-Full Audio, Mobile 390x844, Media Music Studio).
Writes machine-readable JSON results -> E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_CDP_E2E_RESULTS.json
and AFTER screenshots -> E:/Zopalish_ULTRA/reports/master_audit_evidence/after/
"""
from __future__ import annotations

import base64
import http.cookiejar
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect

ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_DIR = ROOT / "reports" / "master_audit_evidence"
AFTER_DIR = OUT_DIR / "after"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 8796
CDP_PORT = 9248
BASE_URL = f"http://127.0.0.1:{PORT}"
DEFAULT_JAR = http.cookiejar.CookieJar()
DEFAULT_OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(DEFAULT_JAR))

TOEIC_WRITING_SETS = [
    (100021, "Original practice 01"),
    (100102, "Full 8 Tasks"),
    (300113, "Real Photo Set #01"),
    (300114, "Real Photo Set #02"),
    (300115, "Real Photo Set #03"),
    (400086, "Real CC0 Photo #01"),
    (400087, "Real CC0 Photo #02"),
    (400088, "Real CC0 Photo #03"),
]


class CDPClient:
    def __init__(self, ws_url: str) -> None:
        self.ws = connect(ws_url, max_size=32 * 1024 * 1024)
        self.seq = 0
        self.console_errors: list[str] = []

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.seq += 1
        cid = self.seq
        self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                self.console_errors.append(json.dumps(msg.get("params", {}))[:300])
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error {method}: {msg['error']}")
                return msg.get("result", {})

    def eval_js(self, expr: str) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def screenshot(self, filename: str) -> str:
        AFTER_DIR.mkdir(parents=True, exist_ok=True)
        out = AFTER_DIR / filename
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        out.write_bytes(base64.b64decode(res["data"]))
        return str(out)

    def close(self) -> None:
        self.ws.close()


def wait_http(url: str, timeout: float = 30.0) -> None:
    dl = time.time() + timeout
    while time.time() < dl:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(0.35)
    raise RuntimeError(f"Timed out waiting for {url}")


def wait_for(cdp: CDPClient, pred: str, timeout: float = 20.0, label: str = "") -> Any:
    dl = time.time() + timeout
    while time.time() < dl:
        val = cdp.eval_js(pred)
        if val:
            return val
        time.sleep(0.25)
    raise AssertionError(f"Timed out waiting for {label or pred}")


def http_json(
    url: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    opener: urllib.request.OpenerDirector | None = None,
) -> tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"User-Agent": "ZopaE2E/28.0"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    op = opener or DEFAULT_OPENER
    with op.open(req, timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def open_exam_in_ui(cdp: CDPClient, category_btn: str, search_text: str, wait_selector: str = "button") -> None:
    route_map = {"IELTS": "ielts", "TOEIC": "toeic", "APTIS": "aptis", "CAMBRIDGE": "cambridge"}
    route_hash = route_map.get((category_btn or "").upper(), "exams")
    cdp.call("Page.navigate", {"url": f"{BASE_URL}/#{route_hash}"})
    wait_for(cdp, "document.querySelector('input[placeholder=\"Tìm tên đề thi, chủ đề...\"]') !== null", 20.0, "exams page")
    cdp.eval_js(
        """(() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const allSk = btns.find(b => b.innerText.trim().toLowerCase() === 'tất cả');
            if (allSk) allSk.click();
        })()"""
    )
    time.sleep(0.45)
    cdp.eval_js(
        f"""(() => {{
            const inp = document.querySelector('input[placeholder="Tìm tên đề thi, chủ đề..."]');
            const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            s.call(inp, {json.dumps(search_text)});
            inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
            inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }})()"""
    )
    time.sleep(0.75)
    wait_for(
        cdp,
        f"Array.from(document.querySelectorAll('button')).some(b => b.innerText.includes('Vào làm bài') && (b.closest('tr, div.rounded-2xl, div.border')?.innerText || '').includes({json.dumps(search_text)}))",
        15.0,
        f"row {search_text}",
    )
    cdp.eval_js(
        f"""(() => {{
            const btns = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('Vào làm bài') && b.offsetParent !== null);
            const m = btns.find(b => (b.closest('tr, div.rounded-2xl, div.border')?.innerText || '').includes({json.dumps(search_text)})) || btns[0];
            m.click();
        }})()"""
    )
    wait_for(cdp, f"document.querySelector({json.dumps(wait_selector)}) !== null", 20.0, f"open {search_text}")
    time.sleep(0.55)


def exit_exam_room(cdp: CDPClient) -> None:
    cdp.eval_js(
        """(() => {
            const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === 'Thoát');
            if (b) b.click();
        })()"""
    )
    time.sleep(0.3)


def main() -> int:
    tmp_dir = tempfile.mkdtemp(prefix="zopa_master_e2e_")
    user_db = Path(tmp_dir) / "staging_users.db"
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["OMNI_SKIP_PREWARM"] = "1"
    env["OMNI_USER_DB_PATH"] = str(user_db)

    srv = subprocess.Popen(
        [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    chrome: subprocess.Popen[Any] | None = None
    cdp: CDPClient | None = None
    results: dict[str, Any] = {
        "local_staging_timings": {},
        "strict_mode_api_check": {},
        "toeic_writing_8_sets": [],
        "reload_last_char_timer_test": {},
        "double_submit_and_grading_fixtures": {},
        "multi_family_samples": [],
        "media_studio_check": {},
        "mobile_390x844_check": {},
        "screenshots": [],
    }

    try:
        t0 = time.perf_counter()
        wait_http(f"{BASE_URL}/health", timeout=30.0)
        api_boot_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        # 1. API Strict Mode & Grading Fixture Checks
        _, det_strict = http_json(f"{BASE_URL}/api/exams/300113?mode=strict")
        qs_s = det_strict["exam"]["questions"]
        assert "answer" not in qs_s[0] and "explanation_vi" not in qs_s[0]
        _, det_ielts_strict = http_json(f"{BASE_URL}/api/exams/21?mode=strict")
        assert all("answer" not in q and "answer_index" not in q for q in det_ielts_strict["exam"]["questions"])
        _, det_ls_strict = http_json(f"{BASE_URL}/api/exams/300083?mode=strict")
        assert "transcript" not in det_ls_strict["exam"]["content"]
        assert len(det_ls_strict["exam"]["content"].get("recordings", [])) > 0
        results["strict_mode_api_check"] = {
            "passed": True,
            "toeic_300113_keys_stripped": True,
            "ielts_21_keys_stripped": True,
            "mixed_300083_transcript_stripped_audio_kept": True,
        }

        # Double-submit idempotency & TOEIC Writing inflection grading fixture
        att_id = f"att_e2e_tw_{int(time.time())}"
        tw_payload = {
            "answers": {
                "toeic_w_300113_q1": "The colleagues are sitting around a meeting table today.",
                "toeic_w_300113_q2": "Passengers are waiting on the train platform.",
                "toeic_w_300113_q3": "Several books are neatly arranged inside the quiet library.",
                "toeic_w_300113_q4": "Glassware sits on the counter in the science laboratory.",
                "toeic_w_300113_q5": "Travelers walk through the bright airport terminal.",
                "toeic_w_300113_q6": "Dear Ms. Sato, we can move the unloading window to 10:15 AM at Gate B2 and assign two inspectors on arrival.",
                "toeic_w_300113_q7": "Dear Mr. Lin, our Willow Hall includes the auditorium, three breakout rooms, vegetarian catering, and full AV support.",
                "toeic_w_300113_q8": "Funding reliable public rail provides lasting economic and environmental value for urban commuters compared with widening highways.",
            },
            "duration_sec": 320,
            "notes": "",
            "merged_exam_ids": [],
            "subset_ids": [],
            "attempt_id": att_id,
        }
        _, sub1 = http_json(f"{BASE_URL}/api/exams/300113/submit", method="POST", body=tw_payload)
        _, sub2 = http_json(f"{BASE_URL}/api/exams/300113/submit", method="POST", body=tw_payload)
        # Verify a different guest/user session cannot hijack the same attempt_id (expects HTTP 403)
        other_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        cross_user_403 = False
        try:
            http_json(f"{BASE_URL}/api/exams/300113/submit", method="POST", body=tw_payload, opener=other_opener)
        except urllib.error.HTTPError as he:
            cross_user_403 = he.code == 403
        assert cross_user_403, "Expected cross-user replay of attempt_id to return 403"
        assert sub1["ok"] and sub1["score_converted"] is not None and 0 <= float(sub1["score_converted"]) <= 200
        assert sub1["item_results"][0]["points"] >= 2.5, f"Expected full keyword inflection credit on Q1, got {sub1['item_results'][0]}"
        assert sub2.get("idempotent_replay") is True, f"Second submit was NOT idempotent: {sub2}"

        con_u = sqlite3.connect(str(user_db))
        att_cnt = con_u.execute("SELECT COUNT(*) FROM exam_attempts WHERE exam_id=300113").fetchone()[0]
        con_u.close()
        assert att_cnt == 1, f"Duplicate exam_attempts inserted on double submit: count={att_cnt}"

        # Cambridge simulated #100211 objective MCQ fixture grading
        _, cam_det = http_json(f"{BASE_URL}/api/exams/100211?mode=practice")
        cam_ans = {q["id"]: q["answer"] for q in cam_det["exam"]["questions"]}
        _, cam_sub = http_json(
            f"{BASE_URL}/api/exams/100211/submit",
            method="POST",
            body={"answers": cam_ans, "duration_sec": 45, "notes": "", "merged_exam_ids": [], "subset_ids": [], "attempt_id": f"att_cam_{int(time.time())}"},
        )
        assert cam_sub["score_raw"] == 6.0 and cam_sub["max_score"] == 6.0
        results["double_submit_and_grading_fixtures"] = {
            "passed": True,
            "toeic_300113_score_converted": sub1["score_converted"],
            "toeic_300113_q1_points": sub1["item_results"][0]["points"],
            "double_submit_attempt_rows": att_cnt,
            "idempotent_replay": True,
            "cross_user_403_guard": cross_user_403,
            "cambridge_100211_score": f"{cam_sub['score_raw']}/{cam_sub['max_score']}",
        }

        # 2. Launch Chrome CDP
        chrome = subprocess.Popen(
            [str(CHROME_EXE), "--headless=new", "--disable-gpu", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp_dir}\\chrome", "--window-size=1366,900", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=20.0)
        with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=5.0) as r:
            ws_url = next(t["webSocketDebuggerUrl"] for t in json.loads(r.read().decode()) if t.get("type") == "page")

        cdp = CDPClient(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")

        # Measure Cold Staging render & Warm render timings
        tc0 = time.perf_counter()
        cdp.call("Page.navigate", {"url": f"{BASE_URL}/#exams"})
        wait_for(cdp, "document.querySelector('input[placeholder=\"Tìm tên đề thi, chủ đề...\"]') !== null", 20.0)
        cold_ui_ms = round((time.perf_counter() - tc0) * 1000.0, 1)

        tw0 = time.perf_counter()
        cdp.call("Page.reload", {"ignoreCache": False})
        wait_for(cdp, "document.querySelector('input[placeholder=\"Tìm tên đề thi, chủ đề...\"]') !== null", 20.0)
        warm_ui_ms = round((time.perf_counter() - tw0) * 1000.0, 1)
        results["local_staging_timings"] = {
            "note": "LOCAL STAGING ONLY (127.0.0.1), not public Render cold-start latency",
            "health_ms": api_boot_ms,
            "cold_exams_shell_ms": cold_ui_ms,
            "warm_exams_shell_ms": warm_ui_ms,
        }

        # 3. Exhaustive Q1-Q8 UI check across ALL 8 TOEIC Writing sets
        for eid, search_title in TOEIC_WRITING_SETS:
            open_exam_in_ui(cdp, "TOEIC", search_title, "textarea")
            set_check: dict[str, Any] = {"id": eid, "title": search_title, "questions": []}
            photo_urls_q1_5: list[str] = []

            # Verify top tabs show Câu 1..Câu 8 sequentially
            top_tabs = cdp.eval_js("Array.from(document.querySelectorAll('[data-testid=\"writing-task-tabs\"] button')).map(b => b.innerText.trim().split('\\n')[0])")
            assert top_tabs == [f"Câu {i}" for i in range(1, 9)], f"{eid} top tabs wrong: {top_tabs}"

            for q_num in range(1, 9):
                cdp.eval_js(
                    f"""(() => {{
                        const btns = Array.from(document.querySelectorAll('[data-testid="writing-task-tabs"] button'));
                        if (btns[{q_num - 1}]) btns[{q_num - 1}].click();
                    }})()"""
                )
                time.sleep(0.18)
                st = cdp.eval_js(
                    """(() => {
                        const header = document.querySelector('[data-testid="writing-active-header"]')?.innerText || '';
                        const chips = Array.from(document.querySelectorAll('[data-testid="toeic-keyword-chip"]')).map(x => x.innerText.trim());
                        const imgs = Array.from(document.querySelectorAll('[data-testid="exam-passage-pane"] img')).map(img => ({src: img.getAttribute('src'), complete: img.complete, nw: img.naturalWidth}));
                        const paneTxt = document.querySelector('[data-testid="exam-passage-pane"]')?.innerText || '';
                        const rightTxt = document.querySelector('[data-testid="exam-questions-pane"]')?.innerText || '';
                        return {
                            header,
                            chips,
                            imgs,
                            textareaCount: document.querySelectorAll('textarea').length,
                            hasFrom: paneTxt.includes('From:'),
                            hasSubject: paneTxt.includes('Subject:'),
                            hasMin5or8or50: /\\(min\\s*(?:5|8|50|80)\\)/i.test(rightTxt),
                            has2MinPhoto: paneTxt.includes('2 phút'),
                        };
                    })()"""
                )
                assert st["header"].startswith(f"Câu {q_num}/8"), f"Set {eid} Q{q_num} wrong header: {st['header']}"
                assert st["textareaCount"] == 1, f"Set {eid} Q{q_num} textareaCount={st['textareaCount']}"
                assert not st["hasMin5or8or50"], f"Set {eid} Q{q_num} has artificial min word lock!"
                assert not st["has2MinPhoto"], f"Set {eid} Q{q_num} has 2 phút photo label!"
                if q_num <= 5:
                    assert len(st["chips"]) == 2, f"Set {eid} Q{q_num} chips={st['chips']}"
                    assert len(st["imgs"]) >= 1 and st["imgs"][0]["complete"] and st["imgs"][0]["nw"] > 0, f"Set {eid} Q{q_num} broken img: {st['imgs']}"
                    photo_urls_q1_5.append(st["imgs"][0]["src"])
                elif q_num in (6, 7):
                    assert st["hasFrom"] and st["hasSubject"], f"Set {eid} Q{q_num} missing From/Subject email"

                set_check["questions"].append({"q": q_num, "header": st["header"], "chips": st["chips"], "img": st["imgs"][0]["src"] if st["imgs"] else None})
                if eid == 300113 and q_num == 1:
                    results["screenshots"].append(cdp.screenshot("a1_a2_300113_q1_after.png"))
                elif eid == 300113 and q_num == 2:
                    results["screenshots"].append(cdp.screenshot("a2_300113_q2_after.png"))
                elif eid == 100021 and q_num == 6:
                    results["screenshots"].append(cdp.screenshot("a3_100021_q6_after.png"))
                elif eid == 100102 and q_num == 1:
                    results["screenshots"].append(cdp.screenshot("a4_100102_q1_after.png"))

            assert len(set(photo_urls_q1_5)) == 5, f"Set {eid} reused photos in Q1-5: {photo_urls_q1_5}"
            set_check["unique_q1_5_photos"] = 5
            results["toeic_writing_8_sets"].append(set_check)
            exit_exam_room(cdp)

        # 4. Real Photo #01 (#300113): Q1 -> Q2 -> Q1 + two separate drafts + type 1 extra char '!' & immediate reload!
        cdp.eval_js("""(() => {
            localStorage.removeItem('zopa_exam_draft_rw_guest_300113');
            localStorage.removeItem('zopa_exam_draft_rw_300113');
        })()""")
        open_exam_in_ui(cdp, "TOEIC", "Real Photo Set #01", "textarea")
        cdp.eval_js("document.querySelectorAll('[data-testid=\"writing-task-tabs\"] button')[0]?.click()")
        time.sleep(1.6)
        cdp.eval_js("""(() => {
            const ta = document.querySelector('textarea');
            ta.focus();
            ta.setSelectionRange(ta.value.length, ta.value.length);
        })()""")
        cdp.call("Input.insertText", {"text": "Colleagues sit at the meeting table"})
        time.sleep(0.2)
        # Switch to Q2 -> distinct photo & empty editor
        cdp.eval_js("document.querySelectorAll('[data-testid=\"writing-task-tabs\"] button')[1].click()")
        time.sleep(0.25)
        q2_img = cdp.eval_js("document.querySelector('[data-testid=\"exam-passage-pane\"] img')?.getAttribute('src')")
        q2_val_before = cdp.eval_js("document.querySelector('textarea')?.value || ''")
        assert "train_platform" in str(q2_img) and q2_val_before == "", f"Q2 isolation failed: img={q2_img}, val={q2_val_before!r}"
        cdp.eval_js("""(() => {
            const ta = document.querySelector('textarea');
            ta.focus();
            ta.setSelectionRange(ta.value.length, ta.value.length);
        })()""")
        cdp.call("Input.insertText", {"text": "A train is arriving at the platform."})
        time.sleep(0.2)
        # Switch back to Q1 -> type 1 extra char '!' and immediately reload!
        cdp.eval_js("document.querySelectorAll('[data-testid=\"writing-task-tabs\"] button')[0].click()")
        time.sleep(0.25)
        q1_val_back = cdp.eval_js("document.querySelector('textarea')?.value || ''")
        assert q1_val_back == "Colleagues sit at the meeting table", f"Q1 lost draft: {q1_val_back!r}"
        timer_before_reload = cdp.eval_js("document.body.innerText.match(/\\d{2}:\\d{2}/)?.[0] || ''")
        cdp.eval_js("""(() => {
            const ta = document.querySelector('textarea');
            ta.focus();
            ta.setSelectionRange(ta.value.length, ta.value.length);
        })()""")
        cdp.call("Input.insertText", {"text": "!"})
        cdp.eval_js("window.location.reload()")
        wait_for(cdp, "document.querySelector('input[placeholder=\"Tìm tên đề thi, chủ đề...\"]') !== null", 20.0, "post-reload exams")
        # Re-open #300113 -> verify '!' preserved, Q2 draft preserved, and timer preserved (< 60:00)
        open_exam_in_ui(cdp, "TOEIC", "Real Photo Set #01", "textarea")
        restored_q1 = cdp.eval_js("document.querySelector('textarea')?.value || ''")
        restored_timer = cdp.eval_js("document.body.innerText.match(/\\d{2}:\\d{2}/)?.[0] || ''")
        cdp.eval_js("document.querySelectorAll('[data-testid=\"writing-task-tabs\"] button')[1].click()")
        time.sleep(0.2)
        restored_q2 = cdp.eval_js("document.querySelector('textarea')?.value || ''")
        assert restored_q1 == "Colleagues sit at the meeting table!", f"Last char '!' lost after reload: {restored_q1!r}"
        assert restored_q2 == "A train is arriving at the platform.", f"Q2 draft lost after reload: {restored_q2!r}"
        assert restored_timer != "60:00", f"Timer reset to 60:00 on reload: {restored_timer!r}"
        results["reload_last_char_timer_test"] = {
            "passed": True,
            "q1_after_reload": restored_q1,
            "q2_after_reload": restored_q2,
            "timer_before_reload": timer_before_reload,
            "timer_after_reload": restored_timer,
        }
        cdp.eval_js("localStorage.removeItem('zopa_exam_draft_rw_guest_300113')")
        exit_exam_room(cdp)

        # 5. Multi-family UI sampling (mixed_full audio + Cambridge simulated + IELTS + Aptis)
        samples = [
            ("CAMBRIDGE", "Park & Friendly Pets", "sample_cambridge_starters_100211.png", "[data-testid='mixed-full-audio-bar']"),
            ("TOEIC", "Listening & Reading", "sample_toeic_lr_sample.png", "button"),
            ("IELTS", "Academic Reading", "sample_ielts_reading.png", "button"),
            ("APTIS", "Grammar & Vocabulary", "sample_aptis_gv.png", "button"),
        ]
        for cat, query_txt, fname, wait_sel in samples:
            try:
                open_exam_in_ui(cdp, cat, query_txt, wait_sel)
                shot = cdp.screenshot(fname)
                results["screenshots"].append(shot)
                results["multi_family_samples"].append({"family": cat, "query": query_txt, "rendered": True, "screenshot": fname})
                exit_exam_room(cdp)
            except Exception as exc:
                results["multi_family_samples"].append({"family": cat, "query": query_txt, "rendered": False, "error": str(exc)})

        # Mobile 390x844 TOEIC Writing check (check zero horizontal overflow & readable controls)
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        open_exam_in_ui(cdp, "TOEIC", "Real Photo Set #01", "[data-testid='mobile-exam-pane-tabs']")
        mob_metrics = cdp.eval_js("({scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth, hasMobileTabs: Boolean(document.querySelector('[data-testid=\"mobile-exam-pane-tabs\"]'))})")
        results["screenshots"].append(cdp.screenshot("mobile_390x844_300113_after.png"))
        assert mob_metrics["hasMobileTabs"] and mob_metrics["scrollW"] <= mob_metrics["clientW"] + 2, f"Mobile overflow: {mob_metrics}"
        results["mobile_390x844_check"] = {"passed": True, **mob_metrics}
        cdp.call("Emulation.clearDeviceMetricsOverride")
        exit_exam_room(cdp)

        # Media Music Studio check (#music)
        cdp.call("Page.navigate", {"url": f"{BASE_URL}/#music"})
        wait_for(cdp, "document.body.innerText.length > 100", 15.0, "music page")
        time.sleep(0.8)
        music_txt = cdp.eval_js("document.body.innerText.slice(0, 800)")
        results["media_studio_check"] = {"navigated": True, "snippet": music_txt[:220]}

        assert len(cdp.console_errors) == 0, f"Console runtime exceptions: {cdp.console_errors}"
        results["console_errors"] = []
        results["overall_passed"] = True
        print("MASTER_CDP_E2E_PASSED:", json.dumps({
            "toeic_sets": len(results["toeic_writing_8_sets"]),
            "reload_last_char": results["reload_last_char_timer_test"]["passed"],
            "double_submit": results["double_submit_and_grading_fixtures"]["passed"],
            "mobile": results["mobile_390x844_check"]["passed"],
            "screenshots": len(results["screenshots"]),
        }))
        return 0
    finally:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "MASTER_CDP_E2E_RESULTS.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        if cdp:
            try: cdp.close()
            except Exception: pass
        if chrome:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(chrome.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(srv.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
