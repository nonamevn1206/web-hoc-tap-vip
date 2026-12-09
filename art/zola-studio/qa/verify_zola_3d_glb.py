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
PORT = 8792
CDP_PORT = 9232


class CDP:
    def __init__(self, ws_url: str):
        self.ws = connect(ws_url, max_size=50 * 1024 * 1024)
        self.seq = 0
        self.console_errors = []
        self.page_errors = []
        self.bad_responses = []
        self.glb_statuses = []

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
            url = str(r.get("url", ""))
            st = int(r.get("status", 200))
            if "zola_saola_3d.glb" in url:
                self.glb_statuses.append({"status": st, "url": url})
            if st >= 400 and "favicon.ico" not in url:
                self.bad_responses.append({"status": st, "url": url})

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
    tmp_profile = tempfile.mkdtemp(prefix="zola_3d_cdp_")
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
            [
                CHROME_EXE,
                "--headless=new",
                f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={tmp_profile}",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--no-sandbox",
                "--window-size=1440,900",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list")
        targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list").read().decode("utf-8"))
        cdp = CDP(next(t for t in targets if t.get("type") == "page")["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Network.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/#companion"})
        cdp.pump(2.0)

        # Wait up to 15s for WebGL canvas & GLB load to finish
        canvas_info = None
        for _ in range(15):
            canvas_info = cdp.eval('''(() => {
                const c = document.querySelector('canvas[data-zopa-mascot-canvas="zola_saola_glb_3d"]');
                const fb = document.querySelector('[data-testid="zopa-3d-fallback-stage"]');
                const spinner = document.querySelector('[data-testid="zopa-3d-pet-room"] img');
                return {
                    hasCanvas: Boolean(c),
                    hasFallback2D: Boolean(fb),
                    stillLoadingOverlay: Boolean(spinner),
                    rect: c ? { w: Math.round(c.getBoundingClientRect().width), h: Math.round(c.getBoundingClientRect().height) } : null,
                };
            })()''')
            if canvas_info and canvas_info.get("hasCanvas") and not canvas_info.get("stillLoadingOverlay"):
                break
            cdp.pump(1.0)

        angles = [
            ("Góc 3/4", "zola_3d_3q.png"),
            ("Chính diện", "zola_3d_front.png"),
            ("Nghiêng", "zola_3d_side.png"),
            ("Phía sau", "zola_3d_back.png"),
        ]
        captured = []
        for label, fname in angles:
            cdp.eval(f'''(() => {{
                const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === {json.dumps(label)});
                if (b) b.click();
                return Boolean(b);
            }})()''')
            cdp.pump(1.3)
            cdp.shot(QA_DIR / fname)
            captured.append(fname)

        # Click Dance & Góc 3/4
        cdp.eval('''(() => {
            const b1 = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === "Góc 3/4");
            const b2 = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === "Dance");
            if (b1) b1.click();
            if (b2) b2.click();
            return true;
        })()''')
        cdp.pump(1.2)
        cdp.shot(QA_DIR / "zola_3d_dance.png")
        captured.append("zola_3d_dance.png")

        out = {
            "canvas_info": canvas_info,
            "glb_statuses": cdp.glb_statuses,
            "captured": captured,
            "console_errors": cdp.console_errors,
            "page_errors": cdp.page_errors,
            "bad_responses": cdp.bad_responses,
        }
        (QA_DIR / "zola_3d_qa.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(out, indent=2, ensure_ascii=False))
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
