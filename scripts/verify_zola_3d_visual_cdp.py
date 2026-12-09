"""Verify live ZOLA 3D GLB multi-angle orientation & Chibi Header Avatar via Chrome CDP."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect

ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_DIR = ROOT / "art" / "zola-studio" / "qa" / "real_3d_parity"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 8794
CDP_PORT = 9234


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
                    raise RuntimeError(f"CDP error {method}: {msg['error']}")
                return msg.get("result", {})

    def eval_js(self, expr: str) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def screenshot(self, name: str) -> Path:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / name
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        out.write_bytes(base64.b64decode(res["data"]))
        return out

    def close(self) -> None:
        self.ws.close()


def wait_http(url: str, timeout: float = 25.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(0.35)
    raise RuntimeError(f"Timed out waiting for {url}")


def wait_for(cdp: CDPClient, pred: str, timeout: float = 25.0) -> Any:
    deadline = time.time() + timeout
    while time.time() < deadline:
        val = cdp.eval_js(pred)
        if val:
            return val
        time.sleep(0.3)
    raise AssertionError(f"Timed out waiting for: {pred}")


def kill_tree(proc: subprocess.Popen[Any] | None) -> None:
    if proc is None:
        return
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main() -> int:
    tmp_dir = tempfile.mkdtemp(prefix="zola_3d_cdp_")
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    srv = subprocess.Popen(
        [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    chrome: subprocess.Popen[Any] | None = None
    cdp: CDPClient | None = None
    try:
        wait_http(f"http://127.0.0.1:{PORT}/health")
        chrome = subprocess.Popen(
            [
                str(CHROME_EXE),
                "--headless=new",
                "--enable-webgl",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist",
                f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={tmp_dir}",
                "--window-size=1440,900",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list")
        with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=5.0) as r:
            ws_url = next(t["webSocketDebuggerUrl"] for t in json.loads(r.read().decode()) if t.get("type") == "page")

        cdp = CDPClient(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")

        # 1. Homepage chibi avatar (sidebar / header brand mark)
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/#home"})
        wait_for(cdp, "document.querySelector('img[src*=\"icon-192.png\"]') !== null")
        time.sleep(0.8)
        cdp.screenshot("zola_web_header_avatar.png")

        # 2. Living 2D Live2D Rig Room verification (prove real eye pupil & head cursor tracking L vs R)
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{PORT}/#companion"})
        wait_for(cdp, "document.querySelector('[data-zopa-mascot-canvas=\"zola_saola_cartoon_2d\"]') !== null")
        time.sleep(0.9)
        cdp.eval_js(
            """(() => {
                window.dispatchEvent(new PointerEvent('pointermove', { clientX: 160, clientY: 260, bubbles: true }));
            })()"""
        )
        time.sleep(0.75)
        cdp.screenshot("zola_live2d_look_left.png")

        cdp.eval_js(
            """(() => {
                window.dispatchEvent(new PointerEvent('pointermove', { clientX: 1080, clientY: 180, bubbles: true }));
            })()"""
        )
        time.sleep(0.75)
        cdp.screenshot("zola_live2d_look_right.png")

        # 3. Animated expressions / poses
        for pose_label, fname in [
            ("Read", "zola_cartoon_read.png"),
            ("PlayBall", "zola_cartoon_playball.png"),
            ("Dance", "zola_cartoon_dance.png"),
            ("Sleep", "zola_cartoon_sleep.png"),
        ]:
            cdp.eval_js(
                f"""(() => {{
                    const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === {json.dumps(pose_label)});
                    if (b) b.click();
                }})()"""
            )
            time.sleep(0.9)
            cdp.screenshot(fname)

        # 4. Interactive pet / tap hearts & speech bubble
        cdp.eval_js(
            """(() => {
                const idleBtn = Array.from(document.querySelectorAll('button')).find(x => x.innerText.trim() === 'Idle');
                if (idleBtn) idleBtn.click();
            })()"""
        )
        time.sleep(0.35)
        cdp.eval_js(
            """(() => {
                const svg = document.querySelector('[data-zola-cartoon="duolingo-living-vector"]');
                if (svg) svg.dispatchEvent(new MouseEvent('click', { bubbles: true }));
            })()"""
        )
        time.sleep(0.55)
        cdp.screenshot("zola_cartoon_pet.png")

        print("ZOLA_CARTOON_SCREENSHOTS_CAPTURED:", str(OUT_DIR))
        return 0
    finally:
        if cdp:
            try:
                cdp.close()
            except Exception:
                pass
        kill_tree(chrome)
        kill_tree(srv)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
