import base64
import json
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(r"E:\Zopalish_ULTRA")
QA_DIR = ROOT / "art/zola-studio/qa"
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PY_EXE = str(ROOT / ".venv/Scripts/python.exe")
PORT = 8791
CDP_PORT = 9231


class CDP:
    def __init__(self, ws_url: str):
        self.ws = connect(ws_url, max_size=50 * 1024 * 1024)
        self.seq = 0
        self.console_errors = []
        self.page_errors = []
        self.bad_responses = []

    def call(self, method: str, params: dict | None = None, timeout: float = 20.0):
        self.seq += 1
        cid = self.seq
        self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = json.loads(self.ws.recv(timeout=max(0.5, deadline - time.time())))
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error {method}: {msg['error']}")
                return msg.get("result", {})
            self._handle(msg)
        raise TimeoutError(f"Timeout {method}")

    def pump(self, sec: float = 1.0):
        end = time.time() + sec
        while time.time() < end:
            try:
                self._handle(json.loads(self.ws.recv(timeout=0.15)))
            except Exception:
                pass

    def _handle(self, msg: dict):
        m = msg.get("method", "")
        p = msg.get("params", {})
        if m == "Runtime.consoleAPICalled" and p.get("type") == "error":
            self.console_errors.append(str(p.get("args")))
        elif m == "Runtime.exceptionThrown":
            self.page_errors.append(str(p))
        elif m == "Network.responseReceived":
            r = p.get("response", {})
            if int(r.get("status", 200)) >= 400 and "favicon.ico" not in str(r.get("url", "")):
                self.bad_responses.append({"status": r.get("status"), "url": r.get("url")})

    def eval(self, expr: str):
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError(str(res["exceptionDetails"]))
        return res.get("result", {}).get("value")

    def shot(self, out: Path):
        res = self.call("Page.captureScreenshot", {"format": "png"})
        out.write_bytes(base64.b64decode(res["data"]))


def wait_http(url: str, timeout: float = 35.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status < 500:
                    return
        except urllib.error.HTTPError as he:
            if he.code < 500:
                return
        except Exception:
            pass
        time.sleep(0.4)
    raise RuntimeError(f"Timeout waiting for {url}")


def kill_tree(proc):
    if not proc:
        return
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except Exception:
        pass


def main():
    QA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_profile = tempfile.mkdtemp(prefix="zola_default_cdp_")
    backend_proc = None
    chrome_proc = None
    cdp = None
    try:
        backend_proc = subprocess.Popen(
            [PY_EXE, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{PORT}/health")
        chrome_proc = subprocess.Popen(
            [CHROME_EXE, "--headless=new", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp_profile}", "--disable-gpu", "--no-sandbox", "--window-size=1440,900", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list")
        targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list").read().decode("utf-8"))
        cdp = CDP(next(t for t in targets if t.get("type") == "page")["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Network.enable")

        # 1. Desktop Home WITHOUT ?mascot=zola
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/"})
        cdp.pump(2.8)
        home_info = cdp.eval('''(() => {
            const imgs = Array.from(document.querySelectorAll('img')).map(i => ({src: i.getAttribute('src'), nw: i.naturalWidth}));
            const w = document.querySelector('[data-testid="zopa-companion-widget"]');
            return {
                rigMode: w ? w.getAttribute('data-zopa-rig-mode') : null,
                variant: w ? w.getAttribute('data-mascot-variant') : null,
                imgs,
                titleText: document.body.innerText.includes('Sao La ZOLA')
            };
        })()''')
        cdp.shot(QA_DIR / "live_home_zola_default.png")

        # 2. Companion Room (#companion) WITHOUT any flags
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/#companion"})
        cdp.pump(2.8)
        # Click "Chính diện" then back to "Góc 3/4" to verify turnaround switching
        cdp.eval('''(() => {
            const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === 'Chính diện');
            if (b) b.click();
            return Boolean(b);
        })()''')
        cdp.pump(0.8)
        front_check = cdp.eval('''(() => {
            const s = document.querySelector('[data-testid="zola-room-stage"]');
            const img = s ? s.querySelector('img') : null;
            return { angle: s ? s.getAttribute('data-camera-angle') : null, src: img ? img.getAttribute('src') : null, nw: img ? img.naturalWidth : 0 };
        })()''')
        cdp.eval('''(() => {
            const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === 'Góc 3/4');
            if (b) b.click();
            return Boolean(b);
        })()''')
        cdp.pump(0.8)
        room_check = cdp.eval('''(() => {
            const h1 = document.querySelector('h1');
            const s = document.querySelector('[data-testid="zola-room-stage"]');
            const img = s ? s.querySelector('img') : null;
            return {
                heading: h1 ? h1.innerText : null,
                hasStage: Boolean(s),
                src: img ? img.getAttribute('src') : null,
                nw: img ? img.naturalWidth : 0,
                hasDolphinText: document.body.innerText.includes('Cá Heo'),
            };
        })()''')
        cdp.shot(QA_DIR / "live_room_zola_default.png")

        # 3. Mobile Home 390x844 default
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/"})
        cdp.pump(2.5)
        mob_check = cdp.eval('''(() => ({
            overflowX: document.documentElement.scrollWidth > window.innerWidth,
            hasHomeCardZola: document.body.innerText.includes('Sao La ZOLA'),
        }))()''')
        cdp.shot(QA_DIR / "live_mobile_home_zola.png")

        report = {
            "home_default_desktop": home_info,
            "room_front_turnaround": front_check,
            "room_default_stage": room_check,
            "mobile_default_home": mob_check,
            "console_errors": cdp.console_errors,
            "page_errors": cdp.page_errors,
            "bad_responses": cdp.bad_responses,
        }
        (QA_DIR / "live_default_qa.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
    finally:
        if cdp:
            try:
                cdp.ws.close()
            except Exception:
                pass
        kill_tree(chrome_proc)
        kill_tree(backend_proc)


if __name__ == "__main__":
    main()
