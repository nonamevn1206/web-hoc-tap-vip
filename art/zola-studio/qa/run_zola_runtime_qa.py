import base64
import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(r"E:\Zopalish_ULTRA")
QA_DIR = ROOT / "art/zola-studio/qa"
STUDIO_DIR = ROOT / "art/zola-studio"
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PY_EXE = str(ROOT / ".venv/Scripts/python.exe")

BACKEND_PORT = 8789
GALLERY_PORT = 8790
CDP_PORT = 9229


class SilentHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class CDPClient:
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
            raw = self.ws.recv(timeout=max(0.5, deadline - time.time()))
            msg = json.loads(raw)
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error {method}: {msg['error']}")
                return msg.get("result", {})
            self._handle_event(msg)
        raise TimeoutError(f"CDP timeout waiting for {method}")

    def pump(self, duration: float = 0.5):
        end = time.time() + duration
        while time.time() < end:
            try:
                raw = self.ws.recv(timeout=0.15)
                self._handle_event(json.loads(raw))
            except Exception:
                pass

    def _handle_event(self, msg: dict):
        method = msg.get("method", "")
        params = msg.get("params", {})
        if method == "Runtime.consoleAPICalled" and params.get("type") == "error":
            args = [str(a.get("value") or a.get("description") or "") for a in params.get("args", [])]
            self.console_errors.append(" ".join(args))
        elif method == "Runtime.exceptionThrown":
            desc = params.get("exceptionDetails", {}).get("exception", {}).get("description") or params.get("exceptionDetails", {}).get("text", "")
            self.page_errors.append(str(desc))
        elif method == "Network.responseReceived":
            resp = params.get("response", {})
            status = int(resp.get("status", 200))
            url = str(resp.get("url", ""))
            if status >= 400 and "favicon.ico" not in url:
                self.bad_responses.append({"status": status, "url": url})

    def eval(self, expr: str):
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS error: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def screenshot(self, out_path: Path):
        res = self.call("Page.captureScreenshot", {"format": "png"})
        out_path.write_bytes(base64.b64decode(res["data"]))

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def wait_http(url: str, timeout: float = 35.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status < 500:
                    return True
        except urllib.error.HTTPError as he:
            if he.code < 500:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Server at {url} did not start within {timeout}s")


def kill_tree(proc):
    if not proc:
        return
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass


def main():
    QA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_profile = tempfile.mkdtemp(prefix="zola_cdp_")
    backend_proc = None
    chrome_proc = None
    httpd = None
    cdp = None

    results = {
        "subtitle_translation": {},
        "zola_viewports": [],
        "reduced_motion": {},
        "dark_mode": {},
        "gallery": {},
        "console_errors": [],
        "page_errors": [],
        "bad_responses": [],
    }

    try:
        # 1. Start local gallery static server
        handler = functools.partial(SilentHandler, directory=str(STUDIO_DIR))
        httpd = socketserver.TCPServer(("127.0.0.1", GALLERY_PORT), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()

        # 2. Start local FastAPI backend serving dist + /api
        backend_proc = subprocess.Popen(
            [PY_EXE, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(BACKEND_PORT)],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{BACKEND_PORT}/health", timeout=40.0)

        # 3. Launch headless Chrome CDP
        chrome_proc = subprocess.Popen(
            [
                CHROME_EXE,
                "--headless=new",
                f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={tmp_profile}",
                "--disable-gpu",
                "--no-sandbox",
                "--window-size=1440,900",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=20.0)
        targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list").read().decode("utf-8"))
        page_target = next(t for t in targets if t.get("type") == "page")
        cdp = CDPClient(page_target["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Network.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

        # --- TEST A: Subtitle Translation Verification (#video) ---
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{BACKEND_PORT}/#video"})
        cdp.pump(3.5)
        # Wait up to 8s for video cards to appear, prefer 'Vulnerability'
        opened = None
        for _ in range(8):
            opened = cdp.eval('''(() => {
                const inp = document.querySelector('input[type="search"], input[placeholder*="Tìm"]');
                const cards = Array.from(document.querySelectorAll('button.zopa-card.zopa-card-interactive'));
                if (!cards.length) return null;
                const match = cards.find(c => (c.innerText || '').toLowerCase().includes('vulnerability')) || cards[0];
                match.scrollIntoView({block: 'center'});
                match.click();
                return (match.innerText || '').trim().slice(0, 90);
            })()''')
            if opened:
                break
            cdp.pump(1.0)
        cdp.pump(3.0)
        # Jump to segment containing "unraveled connection" if present, ensure Song ngữ active
        jumped_seg = cdp.eval('''(() => {
            const sn = Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').trim() === 'Song ngữ');
            if (sn) sn.click();
            const segBtns = Array.from(document.querySelectorAll('button, div[role="button"], tr, li')).filter(el => (el.innerText || '').toLowerCase().includes('unraveled connection'));
            if (segBtns.length) {
                const t = segBtns[segBtns.length - 1];
                t.scrollIntoView({block: 'center'});
                t.click();
                return t.innerText.trim().slice(0, 80);
            }
            return null;
        })()''')
        sub_check = None
        for _ in range(12):
            sub_check = cdp.eval('''(() => {
                const body = document.body.innerText || '';
                const hasSongNgu = body.includes('Song ngữ');
                const retryBtn = document.querySelector('[data-testid="retry-translate-seg-btn"]');
                const placeholder = '(Bấm vào bất kỳ từ tiếng Anh nào để tra nghĩa, nghe UK/US và lưu SRS.)';
                const loadingMsg = body.includes('Đang dịch phụ đề tiếng Việt');
                const nextBtn = Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').includes('Sau >'));
                const lines = Array.from(document.querySelectorAll('p, span, div')).map(el => (el.innerText || '').trim()).filter(t => t.length > 10 && t.length < 220);
                // Grab active subtitle box neighborhood
                const cardIdx = lines.findIndex(t => t.includes('Câu #'));
                const activeWindow = cardIdx >= 0 ? lines.slice(cardIdx, cardIdx + 12) : lines.slice(0, 8);
                return {
                    url: location.href,
                    hasSongNgu,
                    hasRetryBtn: Boolean(retryBtn),
                    hasNextSentenceBtn: Boolean(nextBtn),
                    hasPlaceholderFallback: body.includes(placeholder),
                    loadingMsg,
                    activeWindow,
                };
            })()''')
            if sub_check and sub_check.get("hasNextSentenceBtn") and not sub_check.get("hasPlaceholderFallback") and not sub_check.get("loadingMsg"):
                break
            cdp.pump(1.0)
        # Scroll subtitle display into view before screenshot
        cdp.eval('''(() => {
            const el = Array.from(document.querySelectorAll('span, div')).find(n => (n.innerText || '').includes('Câu #'));
            if (el) el.scrollIntoView({block: 'center'});
            return Boolean(el);
        })()''')
        cdp.pump(0.4)
        cdp.screenshot(QA_DIR / "video_bilingual_fixed.png")
        results["subtitle_translation"] = {"clicked_video": opened, "jumped_seg": jumped_seg, **(sub_check or {})}

        # --- TEST B: ZOLA 5-Viewport Runtime QA (?mascot=zola) ---
        viewports = [
            (1440, 900, False, "zola_desktop_light_1440.png"),
            (390, 844, True, "zola_mobile_390.png"),
            (320, 568, True, "zola_mobile_320.png"),
            (360, 800, True, "zola_mobile_360.png"),
            (768, 1024, True, "zola_tablet_768.png"),
        ]
        for w, h, mob, shot in viewports:
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mob})
            cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{BACKEND_PORT}/?mascot=zola#/"})
            cdp.pump(2.2)
            vp_res = cdp.eval('''(() => {
                const widget = document.querySelector('[data-testid="zopa-companion-widget"]');
                const zola = document.querySelector('[data-testid="zola-mascot"]');
                const img = zola ? zola.querySelector('img') : null;
                const sfxBtn = document.querySelector('[data-zopa-action="zola-sfx-toggle"]');
                const wRect = widget ? widget.getBoundingClientRect() : null;
                const sfxRect = sfxBtn ? sfxBtn.getBoundingClientRect() : null;
                return {
                    viewport: { w: window.innerWidth, h: window.innerHeight },
                    scrollWidth: document.documentElement.scrollWidth,
                    overflowX: document.documentElement.scrollWidth > window.innerWidth,
                    hasWidget: Boolean(widget),
                    rigMode: widget ? widget.getAttribute('data-zopa-rig-mode') : null,
                    hasZola: Boolean(zola),
                    zolaState: zola ? zola.getAttribute('data-zola-state') : null,
                    imgSrc: img ? img.getAttribute('src') : null,
                    naturalWidth: img ? img.naturalWidth : 0,
                    widgetRect: wRect ? { x: Math.round(wRect.left), y: Math.round(wRect.top), r: Math.round(wRect.right), b: Math.round(wRect.bottom), w: Math.round(wRect.width), h: Math.round(wRect.height) } : null,
                    sfxTouchTarget: sfxRect ? { w: Math.round(sfxRect.width), h: Math.round(sfxRect.height) } : null,
                };
            })()''')
            vp_res["screenshot"] = shot if shot in ("zola_desktop_light_1440.png", "zola_mobile_390.png", "zola_mobile_320.png", "zola_tablet_768.png") else None
            if vp_res["screenshot"]:
                cdp.screenshot(QA_DIR / vp_res["screenshot"])
            results["zola_viewports"].append(vp_res)

        # Dark mode check on 1440x900
        cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{BACKEND_PORT}/?mascot=zola#/"})
        cdp.pump(1.8)
        cdp.eval("document.documentElement.classList.add('dark'); document.body.classList.add('dark'); true;")
        # Also tap ZOLA widget to open panel and test tap feedback
        cdp.eval('''(() => {
            const z = document.querySelector('[data-testid="zola-mascot"]');
            if (z) z.click();
            return Boolean(z);
        })()''')
        cdp.pump(0.8)
        dark_res = cdp.eval('''(() => {
            const zola = document.querySelector('[data-testid="zola-mascot"]');
            const img = zola ? zola.querySelector('img') : null;
            return { isDark: document.documentElement.classList.contains('dark'), naturalWidth: img ? img.naturalWidth : 0, src: img ? img.getAttribute('src') : null };
        })()''')
        cdp.screenshot(QA_DIR / "zola_desktop_dark_1440.png")
        results["dark_mode"] = dark_res

        # Reduced-motion check
        cdp.eval("document.documentElement.classList.remove('dark'); document.body.classList.remove('dark'); true;")
        cdp.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        cdp.pump(0.6)
        rm_res = cdp.eval('''(() => {
            const zola = document.querySelector('[data-testid="zola-mascot"]');
            const img = zola ? zola.querySelector('img') : null;
            return {
                reducedMotionAttr: zola ? zola.getAttribute('data-zola-reduced-motion') : null,
                stateAttr: zola ? zola.getAttribute('data-zola-state') : null,
                imgSrc: img ? img.getAttribute('src') : null,
            };
        })()''')
        results["reduced_motion"] = rm_res
        cdp.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})

        # --- TEST C: Gallery Verification ---
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{GALLERY_PORT}/gallery.html"})
        cdp.pump(2.0)
        # Scroll through gallery to trigger any lazy images
        cdp.eval('''(async () => {
            for (let y = 0; y <= document.body.scrollHeight; y += 600) {
                window.scrollTo(0, y);
                await new Promise(r => setTimeout(r, 80));
            }
            window.scrollTo(0, 0);
            return true;
        })()''')
        cdp.pump(1.5)
        gal_res = cdp.eval('''(() => {
            const imgs = Array.from(document.querySelectorAll('img'));
            const broken = imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'));
            const audios = Array.from(document.querySelectorAll('audio'));
            return { totalImgs: imgs.length, brokenImgs: broken, totalAudios: audios.length };
        })()''')
        cdp.screenshot(QA_DIR / "gallery_preview.png")
        results["gallery"] = gal_res

        results["console_errors"] = cdp.console_errors
        results["page_errors"] = cdp.page_errors
        results["bad_responses"] = cdp.bad_responses

        out_json = QA_DIR / "runtime_qa_results.json"
        out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(results, indent=2, ensure_ascii=False))
    finally:
        if cdp:
            cdp.close()
        kill_tree(chrome_proc)
        kill_tree(backend_proc)
        if httpd:
            httpd.shutdown()


if __name__ == "__main__":
    main()
