"""Read-only reproduction of A1-A5 bugs against public https://zopalish.id.vn + local DB delta comparison."""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect

ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_DIR = ROOT / "reports" / "master_audit_evidence"
BEFORE_DIR = OUT_DIR / "before"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PUBLIC_BASE = "https://zopalish.id.vn"
CDP_PORT = 9247

TOEIC_WRITING_IDS = [100021, 100102, 300113, 300114, 300115, 400086, 400087, 400088]


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "ZopaAuditRepro/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def collect_public_api_traces() -> dict[str, Any]:
    traces: dict[str, Any] = {"public_origin": PUBLIC_BASE, "sets": [], "anomalies": []}
    for eid in TOEIC_WRITING_IDS:
        data = fetch_json(f"{PUBLIC_BASE}/api/exams/{eid}")
        ex = data.get("exam", {})
        qs = ex.get("questions", [])
        ct = ex.get("content", {})
        q_rows = []
        for idx, q in enumerate(qs):
            photos = q.get("photos") or []
            photo_urls = [p.get("url") for p in photos if isinstance(p, dict)] if photos else ([q.get("image_url")] if q.get("image_url") else [])
            has_email = bool(q.get("email_body") or q.get("email") or q.get("source_email"))
            email_len = len(str(q.get("email_body") or q.get("email") or ""))
            kws = q.get("keywords") or []
            prompt = str(q.get("question") or q.get("prompt") or "")
            q_rows.append(
                {
                    "idx": idx,
                    "id": q.get("id"),
                    "number": q.get("number"),
                    "part": q.get("part"),
                    "min_words": q.get("min_words"),
                    "guidance_minutes": q.get("guidance_minutes"),
                    "keywords": kws,
                    "photo_urls": photo_urls,
                    "has_email_body": has_email,
                    "email_len": email_len,
                    "prompt_head": prompt[:160],
                }
            )
            # Flag A1/A2/A3/A4 anomalies
            if idx < 5 and len(kws) != 2:
                traces["anomalies"].append({"exam_id": eid, "q_idx": idx, "code": "A1_KEYWORD_COUNT", "detail": f"expected 2 keywords, got {len(kws)}: {kws}"})
            if idx in (5, 6) and not has_email:
                traces["anomalies"].append({"exam_id": eid, "q_idx": idx, "code": "A1_MISSING_EMAIL", "detail": "Q6/Q7 lacks source email_body"})
            if idx < 5 and ("describ" in prompt.lower() and any(leak in prompt.lower() for leak in ("woman", "man", "cat", "holding", "sitting", "wearing", "standing"))):
                traces["anomalies"].append({"exam_id": eid, "q_idx": idx, "code": "A1_PROMPT_LEAKS_SCENE", "detail": prompt[:120]})
            if q.get("min_words") in (5, 8, 50, 80):
                traces["anomalies"].append({"exam_id": eid, "q_idx": idx, "code": "A4_ARTIFICIAL_MIN_WORDS", "detail": f"min_words={q.get('min_words')}"})
            if idx < 5 and q.get("guidance_minutes") == 2:
                traces["anomalies"].append({"exam_id": eid, "q_idx": idx, "code": "A4_TWO_MIN_PHOTO", "detail": "guidance_minutes=2 instead of 8"})
        nums = [r["number"] for r in q_rows]
        if nums != list(range(1, len(q_rows) + 1)):
            traces["anomalies"].append({"exam_id": eid, "code": "A3_REPEATED_NUMBERS", "detail": f"numbers={nums}"})
        if len(q_rows) >= 5:
            p_urls = [tuple(r["photo_urls"]) for r in q_rows[:5]]
            if len(set(p_urls)) < 5:
                traces["anomalies"].append({"exam_id": eid, "code": "A2_SHARED_OR_DUPLICATE_PHOTOS", "detail": str(p_urls)})
        traces["sets"].append(
            {
                "id": eid,
                "slug": ex.get("slug"),
                "title": ex.get("title"),
                "duration_mins": ex.get("duration_mins"),
                "publishing_gate_status": ex.get("publishing_gate_status"),
                "completeness_tier": ex.get("completeness_tier"),
                "content_audit_status": ct.get("audit_status"),
                "questions": q_rows,
            }
        )
    return traces


class CDPClient:
    def __init__(self, ws_url: str) -> None:
        self.ws = connect(ws_url, max_size=32 * 1024 * 1024)
        self.seq = 0

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.seq += 1
        cid = self.seq
        self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def eval_js(self, expr: str) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(res["exceptionDetails"])
        return res.get("result", {}).get("value")

    def screenshot(self, fname: str) -> str:
        BEFORE_DIR.mkdir(parents=True, exist_ok=True)
        out = BEFORE_DIR / fname
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        out.write_bytes(base64.b64decode(res["data"]))
        return str(out)

    def close(self) -> None:
        self.ws.close()


def wait_for(cdp: CDPClient, pred: str, timeout: float = 20.0) -> Any:
    dl = time.time() + timeout
    while time.time() < dl:
        v = cdp.eval_js(pred)
        if v:
            return v
        time.sleep(0.3)
    raise AssertionError(f"Timeout waiting for {pred}")


def open_public_exam(cdp: CDPClient, search_title: str) -> None:
    cdp.call("Page.navigate", {"url": f"{PUBLIC_BASE}/#exams"})
    wait_for(cdp, "document.querySelector('input[placeholder=\"Tìm tên đề thi, chủ đề...\"]') !== null", 20.0)
    cdp.eval_js("""(() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const toeicBtn = btns.find(b => b.innerText.trim() === 'TOEIC');
        if (toeicBtn) toeicBtn.click();
        const allSkill = btns.find(b => b.innerText.trim().toLowerCase() === 'tất cả');
        if (allSkill) allSkill.click();
    })()""")
    time.sleep(0.6)
    cdp.eval_js(
        f"""(() => {{
            const inp = document.querySelector('input[placeholder="Tìm tên đề thi, chủ đề..."]');
            const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            s.call(inp, {json.dumps(search_title)});
            inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
            inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }})()"""
    )
    time.sleep(1.0)
    wait_for(
        cdp,
        f"Array.from(document.querySelectorAll('button')).some(b => b.innerText.includes('Vào làm bài') && (b.closest('tr, div.rounded-2xl, div.border')?.innerText || '').includes({json.dumps(search_title)}))",
        15.0,
    )
    cdp.eval_js(
        f"""(() => {{
            const btns = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('Vào làm bài') && b.offsetParent !== null);
            const m = btns.find(b => (b.closest('tr, div.rounded-2xl, div.border')?.innerText || '').includes({json.dumps(search_title)})) || btns[0];
            m.click();
        }})()"""
    )
    wait_for(cdp, "document.querySelector('textarea') !== null", 20.0)
    time.sleep(1.0)


def capture_public_ui_repro() -> dict[str, Any]:
    tmp = tempfile.mkdtemp(prefix="zopa_repro_")
    chrome = None
    cdp = None
    ui_obs: dict[str, Any] = {"screenshots": []}
    try:
        chrome = subprocess.Popen(
            [str(CHROME_EXE), "--headless=new", "--disable-gpu", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp}", "--window-size=1366,900", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dl = time.time() + 20.0
        ws_url = None
        while time.time() < dl:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=2.0) as r:
                    ws_url = next(t["webSocketDebuggerUrl"] for t in json.loads(r.read().decode()) if t.get("type") == "page")
                    break
            except Exception:
                time.sleep(0.3)
        assert ws_url
        cdp = CDPClient(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")

        # 1. Real Photo Set #01 (A1/A2/A4/A5)
        open_public_exam(cdp, "Real Photo Set #01")
        q1_info = cdp.eval_js("""(() => {
            const imgs = Array.from(document.querySelectorAll('section img')).map(i => i.getAttribute('src'));
            const chips = Array.from(document.querySelectorAll('[data-testid="toeic-keyword-chip"], .font-mono.font-bold')).map(c => c.innerText.trim()).filter(Boolean);
            const textareas = document.querySelectorAll('textarea').length;
            const bodyTxt = document.body.innerText.slice(0, 1200);
            return { imgs, chips, textareas, hasMin8: bodyTxt.includes('min 8'), hasBadge: bodyTxt.includes('xác thực'), bodyHead: bodyTxt.slice(0, 400) };
        })()""")
        ui_obs["300113_q1"] = q1_info
        ui_obs["screenshots"].append(cdp.screenshot("a1_a2_300113_q1_before.png"))

        # Click Q2 button
        cdp.eval_js("""(() => {
            const b = Array.from(document.querySelectorAll('[data-testid="writing-task-tabs"] button')).find(x => x.innerText.includes('Câu 2') || x.innerText.includes('2'));
            if (b) b.click();
        })()""")
        time.sleep(0.5)
        q2_info = cdp.eval_js("""(() => {
            const imgs = Array.from(document.querySelectorAll('section img')).map(i => i.getAttribute('src'));
            return { imgs, passageHead: (document.querySelector('section')?.innerText || '').slice(0, 350) };
        })()""")
        ui_obs["300113_q2"] = q2_info
        ui_obs["screenshots"].append(cdp.screenshot("a2_300113_q2_before.png"))

        # 2. Original practice 01 (A3 repeated numbers & Q6/Q7 showing Câu 2/8)
        open_public_exam(cdp, "Original practice 01")
        op_tabs = cdp.eval_js("""(() => {
            const topBtns = Array.from(document.querySelectorAll('[data-testid="writing-task-tabs"] button')).map(b => b.innerText.trim());
            const b6 = Array.from(document.querySelectorAll('footer button')).find(b => b.innerText.trim() === '6');
            if (b6) b6.click();
            return { topBtns };
        })()""")
        time.sleep(0.5)
        op_q6_heading = cdp.eval_js("document.querySelector('section')?.innerText.slice(0, 260) || ''")
        ui_obs["100021_a3"] = {"top_buttons": op_tabs, "q6_left_heading": op_q6_heading}
        ui_obs["screenshots"].append(cdp.screenshot("a3_100021_q6_before.png"))

        # 3. Full 8 Tasks (A4 min 5 / min 50 words)
        open_public_exam(cdp, "Full 8 Tasks")
        f8_info = cdp.eval_js("document.body.innerText.slice(0, 900)")
        ui_obs["100102_a4"] = {"snippet": f8_info[:400]}
        ui_obs["screenshots"].append(cdp.screenshot("a4_100102_q1_before.png"))

        return ui_obs
    finally:
        if cdp:
            try: cdp.close()
            except Exception: pass
        if chrome:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(chrome.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    api_traces = collect_public_api_traces()
    try:
        ui_obs = capture_public_ui_repro()
    except Exception as exc:
        ui_obs = {"error": str(exc)}
    report = {"api_traces": api_traces, "ui_observation": ui_obs}
    out_file = OUT_DIR / "a1_a5_before_repro.json"
    out_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SAVED {out_file}: sets={len(api_traces['sets'])}, anomalies={len(api_traces['anomalies'])}, screenshots={len(ui_obs.get('screenshots', []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
