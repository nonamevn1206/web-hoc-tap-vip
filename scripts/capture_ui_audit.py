"""Capture desktop (1440x900) and mobile (390x844) screenshots across key views via Chrome CDP.

Usage:
  python scripts/capture_ui_audit.py --phase before
  python scripts/capture_ui_audit.py --phase after
"""
from __future__ import annotations

import argparse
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

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
local_http = build_opener(ProxyHandler({}))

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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    args = parser.parse_args()

    out_dir = ROOT / ".cache" / "ui_audit" / args.phase
    out_dir.mkdir(parents=True, exist_ok=True)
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
                    CHROME, "--headless", "--disable-gpu", "--disable-extensions",
                    "--disable-background-networking", "--disable-dev-shm-usage",
                    "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank",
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
                                return msg["result"]

                    def js(code):
                        r = call("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True, userGesture=True)
                        return r.get("result", {}).get("value")

                    def snap(name: str):
                        (out_dir / f"{name}.png").write_bytes(
                            base64.b64decode(call("Page.captureScreenshot", format="png")["data"])
                        )

                    call("Network.enable")
                    if args.phase == "after":
                        call("Network.setBlockedURLs", urls=["https://*"])
                    call("Page.enable")
                    call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
                    call("Page.navigate", url=base)
                    eventually(lambda: js("!!window.OmniRouter && !!window.OmniExams && !!window.OmniUltra"))
                    time.sleep(0.5)
                    snap("desktop_dashboard")

                    for view_name, click_expr in (
                        ("exams", "document.querySelector(\"[data-view='ielts']\")?.click()"),
                        ("k12", "document.querySelector(\"[data-view='k12']\")?.click()"),
                        ("writing_academy", "document.querySelector(\"[data-view='writing-academy']\")?.click()"),
                        ("games", "window.OmniRouter.go('battle', 'games')"),
                        ("immersion", "document.querySelector(\"[data-view='stories']\")?.click()"),
                    ):
                        js(click_expr)
                        time.sleep(0.6)
                        snap(f"desktop_{view_name}")

                    # Mobile checks
                    call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
                    js("window.OmniRouter.go('dashboard')")
                    time.sleep(0.4)
                    snap("mobile_dashboard")
                    js("window.OmniRouter.go('exams')")
                    time.sleep(0.4)
                    snap("mobile_exams")

                    print(f"Captured {args.phase} screenshots in {out_dir}")
            finally:
                chrome.terminate()
                chrome.wait(timeout=10)
    finally:
        server.terminate()
        server.wait(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
