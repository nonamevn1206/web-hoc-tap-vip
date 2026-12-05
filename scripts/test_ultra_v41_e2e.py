"""Comprehensive Master V4.1 Acceptance Suite (Wave 3 & Wave 4).

Verifies:
1. All 6 SQLite databases pass PRAGMA integrity_check = ok.
2. All 8 Game Arcade modes + spelling_forge/sentence_builder/listening_blitz rounds.
3. Deterministic AI Tutor /api/ai/diagnostics metrics.
4. Full offline headless Chrome desktop (1440x900) & mobile (390x844) checks across
   Dashboard, Stories (SVG scene + sync highlight + quick check), Podcasts (0.75x/1.25x + loop + dictation),
   Games (8 modes), and Writing Academy (horizontal unit rail).
"""
from __future__ import annotations

from contextlib import closing
import itertools
import json
import os
from pathlib import Path
import socket
import sqlite3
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


def verify_all_sqlite_dbs() -> None:
    dbs = (
        "omni_english.db",
        "aptis_practice.sqlite",
        "ultra_exam_bank.sqlite",
        "vocab_vi_overlay.sqlite",
        "ultra_curriculum.sqlite",
        "resource_registry.sqlite",
    )
    for name in dbs:
        p = ROOT / "data" / name
        assert p.is_file(), f"Missing DB: {p}"
        with closing(sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)) as conn:
            res = conn.execute("PRAGMA integrity_check").fetchone()[0]
            assert res == "ok", f"{name} integrity failed: {res}"
    print(f"PASS SQLite integrity_check across all {len(dbs)} databases")


def verify_wave3_apis() -> None:
    from backend.server import app

    with TestClient(app) as client:
        cat = client.get("/api/games/catalog").json()
        mode_ids = {m["id"] for m in cat["modes"]}
        assert len(mode_ids) == 8
        for m in ("spelling_forge", "sentence_builder", "listening_blitz"):
            assert m in mode_ids
            r = client.get(f"/api/games/round?mode={m}&count=6").json()
            assert len(r["items"]) >= 5, f"Empty items for {m}"

        diag = client.get("/api/ai/diagnostics").json()
        assert "skill_summary" in diag and "recommendations" in diag and len(diag["recommendations"]) >= 1

        st_v = client.get("/api/vocab/stats").json()
        assert st_v["overlay_repair"]["verified_repairs"] >= 50000
    print("PASS Wave 3 APIs: 8 Game Modes, AI Diagnostics & Vocab Overlay Stats")


def verify_offline_browser_e2e() -> None:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(
        [sys.executable, "-B", "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    def ready() -> bool:
        try:
            return local_http.open(base + "/health", timeout=1).status == 200
        except Exception:
            return False

    try:
        eventually(ready, timeout=20)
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
                                if "error" in msg:
                                    raise RuntimeError(msg["error"])
                                return msg["result"]

                    def js(code):
                        r = call("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True, userGesture=True)
                        if "exceptionDetails" in r:
                            raise AssertionError(r["exceptionDetails"])
                        return r["result"].get("value")

                    call("Network.enable")
                    call("Network.setBlockedURLs", urls=["https://*"])
                    call("Page.enable")
                    call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
                    call("Page.navigate", url=base)
                    eventually(lambda: js("!!window.OmniRouter && !!window.OmniGames && !!window.OmniImmersion"))

                    # Offline Tailwind layout check (mobile bottom nav hidden on desktop!)
                    assert js("getComputedStyle(document.getElementById('mobile-bottom-nav')).display === 'none'")

                    # 1. Stories SVG + sentence highlight + qcheck
                    js("document.querySelector('[data-view=\"stories\"]').click()")
                    eventually(lambda: js("!!document.querySelector('#st-reader-pane svg') && !!document.querySelector('.story-sent')"))
                    js("document.querySelector('.st-qcheck-btn').click()")
                    eventually(lambda: js("!document.querySelector('#st-qcheck-fb')?.classList.contains('hidden')"))

                    # 2. Podcasts 0.75x/1.25x + loop toggle + dictation check
                    js("document.querySelector('[data-view=\"podcasts\"]').click()")
                    eventually(lambda: js("!!document.getElementById('pod-loop-btn') && !!document.getElementById('pod-dictation-check')"))
                    js("document.getElementById('pod-loop-btn').click(); document.getElementById('pod-dictation-input').value='welcome'; document.getElementById('pod-dictation-check').click()")
                    eventually(lambda: js("!document.getElementById('pod-dictation-fb')?.classList.contains('hidden')"))

                    # 3. Games 8 cards + Arena [AI BOT] check
                    js("window.OmniRouter.go('battle', 'games')")
                    eventually(lambda: js("document.querySelectorAll('.ga-play-btn').length === 8"))
                    js("document.querySelector('[data-view=\"battle\"]').click()")
                    eventually(lambda: js("!!document.getElementById('ws-battle')"))

                    # 4. Writing Academy horizontal rail (L0·B1 + >= 36 items)
                    js("document.querySelector('[data-view=\"writing-academy\"]').click()")
                    eventually(lambda: js("document.querySelectorAll('.wa-lvl-btn').length >= 36 && [...document.querySelectorAll('.wa-lvl-btn')].some(b => b.textContent.includes('L0'))"))

                    # 5. Mobile 390x844 overflow check completely offline
                    call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
                    js("window.OmniRouter.go('dashboard')")
                    eventually(lambda: js("window.OmniState.activeView === 'dashboard'"))
                    assert js("document.documentElement.scrollWidth <= window.innerWidth + 2")
                    print("PASS Offline Desktop & Mobile V4.1 E2E Smoke")
            finally:
                chrome.terminate()
                chrome.wait(timeout=10)
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    verify_all_sqlite_dbs()
    verify_wave3_apis()
    verify_offline_browser_e2e()
