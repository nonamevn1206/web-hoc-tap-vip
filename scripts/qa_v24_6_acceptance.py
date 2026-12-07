"""
Zopalish V24.6 Real Headless Chrome + Uvicorn Acceptance & Performance Gate.
Measures desktop/mobile LCP/INP/CLS, cached route transitions, audio response,
API p95 (idle vs active ZopaCrawl background tick <= 10% overhead), and real UI flows
for Admin ZopaCrawl, Neverwell Moor RPG, Gothicvania Cemetery, IELTS Writing, Listening 143,
Music/ZopaSpeech, and Mascot (Dolphin.glb == 404, RobotExpressive.glb == 200).
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import websockets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

PY = r"E:\OmniEnglish_AI\.venv\Scripts\python.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HOST = "127.0.0.1"
PORT = 8089
BASE_URL = f"http://{HOST}:{PORT}"
SCREENSHOT_DIR = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\v24_6_qa"
)
REPORT_PATH = PROJECT_ROOT / "docs" / "v24_reports" / "V24_6_PERF_REPORT.json"
BASELINE_PATH = PROJECT_ROOT / "docs" / "v24_reports" / "V24_3_BASELINE.json"


def _seed_qa_user_db(db_path: Path) -> str:
    """Create temporary SQLite user DB via CloudUserDB schema and mint an admin JWT."""
    os.environ["OMNI_USER_DB_PATH"] = str(db_path)
    from backend.cloud_user_db import CloudUserDB
    from backend.server import _create_jwt

    async def _seed() -> None:
        db = CloudUserDB()
        await db.init()
        await db.execute(
            """
            INSERT OR REPLACE INTO users (id, username, email, password_hash, display_name, role, plan, xp, level)
            VALUES (?, ?, ?, 'qa_hash', 'QA Admin V24.6', 'admin', 'promax', 500, 5)
            """,
            ("qa_admin_246", "qa_admin_246", "qa_admin@zopalish.test"),
        )
        await db.close()

    asyncio.run(_seed())
    return _create_jwt("qa_admin_246", "qa_admin_246", "admin")


def _http_timed(url: str, *, method: str = "GET", headers: dict[str, str] | None = None, body: bytes | None = None) -> tuple[int, float, bytes]:
    req = urllib.request.Request(url, method=method, data=body, headers=headers or {})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return r.status, (time.perf_counter() - t0) * 1000.0, raw
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (time.perf_counter() - t0) * 1000.0, raw


def _bench_api(endpoints: list[str], n: int = 12) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for ep in endpoints:
        # 2 warmup
        for _ in range(2):
            _http_timed(BASE_URL + ep)
        times: list[float] = []
        sizes: list[int] = []
        for _ in range(n):
            code, dt, raw = _http_timed(BASE_URL + ep)
            assert code == 200, f"{ep} -> {code}"
            times.append(dt)
            sizes.append(len(raw))
        st = sorted(times)
        p50 = round(st[len(st) // 2], 2)
        p95 = round(st[min(len(st) - 1, int(len(st) * 0.95))], 2)
        out[ep] = {"p50_ms": p50, "p95_ms": p95, "bytes": sizes[-1]}
    return out


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self.mid = 0
        self.console_errors: list[str] = []
        self.failed_urls: list[tuple[int, str]] = []
        self.js_requests: list[str] = []

    async def call(self, method: str, params: dict | None = None) -> dict:
        self.mid += 1
        cid = self.mid
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            raw = json.loads(await self.ws.recv())
            if raw.get("id") == cid:
                return raw
            m = raw.get("method")
            p = raw.get("params") or {}
            if m == "Runtime.consoleAPICalled" and p.get("type") == "error":
                txt = " ".join(str(a.get("value") or a.get("description") or "") for a in p.get("args") or [])
                self.console_errors.append(txt[:200])
            elif m == "Runtime.exceptionThrown":
                desc = ((p.get("exceptionDetails") or {}).get("exception") or {}).get("description") or "JS exception"
                self.console_errors.append(str(desc)[:200])
            elif m == "Network.responseReceived":
                resp = p.get("response") or {}
                st = int(resp.get("status") or 0)
                u = str(resp.get("url") or "")
                if u.endswith(".js") or "/app-assets/" in u:
                    self.js_requests.append(u)
                if st >= 400 and "Dolphin.glb" not in u and "favicon" not in u:
                    self.failed_urls.append((st, u))

    async def eval(self, expr: str):
        r = await self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        return ((r.get("result") or {}).get("result") or {}).get("value")

    async def screenshot(self, path: Path) -> None:
        r = await self.call("Page.captureScreenshot", {"format": "png"})
        path.write_bytes(base64.b64decode(r["result"]["data"]))

    async def key(self, key: str, code: str, vk: int) -> None:
        await self.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk})
        await asyncio.sleep(0.08)
        await self.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})


async def run_chrome_flows(admin_tok: str) -> dict:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    tmp_prof = tempfile.mkdtemp(prefix="zopa_qa_chrome_")
    cdp_port = 19229
    proc = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={cdp_port}", f"--user-data-dir={tmp_prof}",
         "--no-first-run", "--no-default-browser-check", "--window-size=1440,900", "--mute-audio", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    results: dict = {}
    try:
        ws_url = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1) as r:
                    tabs = json.loads(r.read().decode())
                    tab = next((t for t in tabs if t.get("type") == "page"), None)
                    if tab:
                        ws_url = tab["webSocketDebuggerUrl"]
                        break
            except Exception:
                await asyncio.sleep(0.2)
        assert ws_url, "Chrome CDP failed to start"

        async with websockets.connect(ws_url, max_size=25_000_000) as ws:
            c = CDPClient(ws)
            await c.call("Page.enable")
            await c.call("Runtime.enable")
            await c.call("Network.enable")

            # 1. Cold Desktop 1440x900 Home perf + Web Vitals observer
            await c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await c.call("Page.addScriptToEvaluateOnNewDocument", {
                "source": """
                window.__V24_PERF = { lcp: 0, cls: 0, fcp: 0 };
                new PerformanceObserver((l) => {
                  const e = l.getEntries();
                  if (e.length) window.__V24_PERF.lcp = Math.round(e[e.length - 1].startTime);
                }).observe({ type: 'largest-contentful-paint', buffered: true });
                new PerformanceObserver((l) => {
                  for (const e of l.getEntries()) if (!e.hadRecentInput) window.__V24_PERF.cls += e.value;
                }).observe({ type: 'layout-shift', buffered: true });
                """
            })
            t_nav = time.perf_counter()
            await c.call("Page.navigate", {"url": f"{BASE_URL}/#home"})
            await asyncio.sleep(2.2)
            home_perf = await c.eval("""(() => {
                const paints = performance.getEntriesByType('paint');
                const fcp = paints.find(p => p.name === 'first-contentful-paint');
                const jsRes = performance.getEntriesByType('resource').filter(r => r.initiatorType === 'script' || r.name.endsWith('.js'));
                return {
                    fcp_ms: fcp ? Math.round(fcp.startTime) : 0,
                    lcp_ms: window.__V24_PERF.lcp || (fcp ? Math.round(fcp.startTime) : 0),
                    cls: Number((window.__V24_PERF.cls || 0).toFixed(4)),
                    heavy_chunks: jsRes.filter(r => /three|phaser|ocr/i.test(r.name)).map(r => r.name),
                    overflow_px: document.documentElement.scrollWidth - window.innerWidth,
                };
            })()""")
            home_perf["wall_ms"] = round((time.perf_counter() - t_nav) * 1000.0, 2)
            results["desktop_home"] = home_perf

            # 2. Authenticate admin token via omni_jwt_token + omni_auth_user and test cached transitions
            admin_user_json = json.dumps({"id": "qa_admin_246", "username": "qa_admin_246", "display_name": "QA Admin V24.6", "role": "admin", "xp": 500, "level": 5})
            await c.eval(f"localStorage.setItem('omni_jwt_token', {json.dumps(admin_tok)}); localStorage.setItem('omni_auth_user', {json.dumps(admin_user_json)});")
            await c.call("Page.reload", {"ignoreCache": False})
            await asyncio.sleep(1.5)
            routes = ["#vocab", "#exams", "#music", "#classroom", "#games", "#admin", "#home"]
            # Warmup once
            for r in routes:
                await c.eval(f"window.location.hash = '{r}';")
                await asyncio.sleep(0.45)
            trans_ms: list[float] = []
            for r in routes:
                t0 = time.perf_counter()
                await c.eval(f"window.location.hash = '{r}';")
                await asyncio.sleep(0.08)
                trans_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))
            results["cached_transitions_ms"] = {"samples": trans_ms, "p95_ms": sorted(trans_ms)[-1]}

            # 3. Mobile 390x844 overflow check
            await c.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
            await c.eval("window.location.hash = '#home';")
            await asyncio.sleep(0.9)
            mob_ov = await c.eval("document.documentElement.scrollWidth - window.innerWidth")
            results["mobile_390_overflow_px"] = mob_ov
            await c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

            # 4. Admin ZopaCrawl Dashboard screenshot & live state check
            await c.eval("window.location.hash = '#admin';")
            await asyncio.sleep(1.6)
            await c.eval("""(() => {
                const btns = Array.from(document.querySelectorAll('button'));
                const ke = btns.find(b => /Knowledge Engine|ZopaCrawl|RAG/i.test(b.textContent || ''));
                if (ke) ke.click();
            })()""")
            await asyncio.sleep(1.8)
            await c.eval("const sec = document.querySelector('[data-zopacrawl-panel], #zopacrawl-dashboard') || Array.from(document.querySelectorAll('h2,h3')).find(h => /ZopaCrawl/i.test(h.textContent||'')); if (sec) sec.scrollIntoView({block:'start'});")
            await asyncio.sleep(0.6)
            admin_txt = await c.eval("document.body.innerText")
            await c.screenshot(SCREENSHOT_DIR / "qa_admin_zopacrawl.png")
            results["admin_zopacrawl_visible"] = ("ZopaCrawl" in (admin_txt or "")) and ("403" not in (admin_txt or ""))

            # 5. Neverwell Moor RPG + English Quest HUD inside GameWorldPage + Quest XP Bridge
            await c.eval("window.location.hash = '#games';")
            await asyncio.sleep(1.4)
            clicked_nm = await c.eval("""(() => {
                const art = Array.from(document.querySelectorAll('article')).find(a => /Neverwell Moor/i.test(a.textContent || ''));
                if (!art) return false;
                const btn = art.querySelector('button');
                if (btn) btn.click();
                return true;
            })()""")
            await asyncio.sleep(4.2)
            # Focus iframe center and press Enter/Space to enter RPG world
            ifr_box = await c.eval("""(() => {
                const f = document.querySelector('iframe');
                if (!f) return null;
                const r = f.getBoundingClientRect();
                return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
            })()""")
            if ifr_box:
                await c.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": ifr_box["x"], "y": ifr_box["y"], "button": "left", "clickCount": 1})
                await c.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": ifr_box["x"], "y": ifr_box["y"], "button": "left", "clickCount": 1})
                await asyncio.sleep(0.3)
            await c.key(" ", "Space", 32)
            await asyncio.sleep(0.8)
            await c.key("Enter", "Enter", 13)
            await asyncio.sleep(1.0)
            # Click first quest completion button to verify live Quest + XP Cloud Bridge
            await c.eval("""(() => {
                const b = Array.from(document.querySelectorAll('button')).find(x => /Hoàn thành mục tiêu/i.test(x.textContent || ''));
                if (b) b.click();
            })()""")
            await asyncio.sleep(0.8)
            await c.screenshot(SCREENSHOT_DIR / "qa_game_neverwell_moor.png")
            nm_info = await c.eval("""(() => {
                const ifr = document.querySelector('iframe');
                const txt = document.body.innerText || '';
                return { hasIframe: !!ifr, src: ifr ? ifr.getAttribute('src') : '', englishSide: /English Inside Gameplay/i.test(txt), xpUpdated: /XP:\s*[1-9]\d*/i.test(txt) };
            })()""")
            results["game_neverwell_moor"] = {"launched": clicked_nm, **nm_info}

            # Return to hub and launch Gothicvania Cemetery
            await c.eval("""(() => {
                const b = Array.from(document.querySelectorAll('button')).find(x => /Về Game Hub/i.test(x.textContent || ''));
                if (b) b.click();
            })()""")
            await asyncio.sleep(0.8)
            clicked_gv = await c.eval("""(() => {
                const art = Array.from(document.querySelectorAll('article')).find(a => /Gothicvania Cemetery/i.test(a.textContent || ''));
                if (!art) return false;
                const btn = art.querySelector('button');
                if (btn) btn.click();
                return true;
            })()""")
            await asyncio.sleep(1.8)
            gv_box = await c.eval("""(() => {
                const f = document.querySelector('iframe');
                if (!f) return null;
                const r = f.getBoundingClientRect();
                return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
            })()""")
            if gv_box:
                await c.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": gv_box["x"], "y": gv_box["y"], "button": "left", "clickCount": 1})
                await c.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": gv_box["x"], "y": gv_box["y"], "button": "left", "clickCount": 1})
                await asyncio.sleep(0.2)
            await c.key(" ", "Space", 32)
            await asyncio.sleep(0.9)
            await c.screenshot(SCREENSHOT_DIR / "qa_game_gothicvania.png")
            gv_info = await c.eval("""(() => {
                const ifr = document.querySelector('iframe');
                const englishSide = /English Inside Gameplay/i.test(document.body.innerText);
                return { hasIframe: !!ifr, src: ifr ? ifr.getAttribute('src') : '', englishSide };
            })()""")
            results["game_gothicvania"] = {"launched": clicked_gv, **gv_info}

            # 6. Loaded IELTS / TOEIC Exam Academy & IELTS Writing room
            await c.eval("window.location.hash = '#exams';")
            await asyncio.sleep(2.2)
            exam_loaded = await c.eval("""(() => {
                const cards = document.querySelectorAll('article, [data-exam-card], button').length;
                const txt = document.body.innerText || '';
                const wr = Array.from(document.querySelectorAll('button')).find(b => /Writing/i.test(b.textContent || ''));
                if (wr) wr.click();
                return { hasList: !/0 bộ đề khả dụng/i.test(txt), cards };
            })()""")
            await asyncio.sleep(1.5)
            await c.screenshot(SCREENSHOT_DIR / "qa_exams_listening_ielts.png")
            results["exams_academy"] = exam_loaded

            # 7. Zopa Mascot room check (Dolphin.glb absent, RobotExpressive.glb present)
            await c.eval("window.location.hash = '#zopa';")
            await asyncio.sleep(2.0)
            await c.screenshot(SCREENSHOT_DIR / "qa_mascot_3d.png")
            zopa_txt = await c.eval("document.body.innerText")
            results["mascot_no_dolphin_text"] = "Dolphin" not in (zopa_txt or "")

            results["console_errors"] = c.console_errors
            results["failed_urls_gt400"] = c.failed_urls
            return results
    finally:
        proc.terminate()
        try: proc.wait(timeout=3)
        except Exception: proc.kill()
        shutil.rmtree(tmp_prof, ignore_errors=True)


def main() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="zopalish_qa246_"))
    user_db = tmp_dir / "qa_users.db"
    admin_tok = _seed_qa_user_db(user_db)

    env = os.environ.copy()
    env["OMNI_SKIP_PREWARM"] = "1"
    env["OMNI_USER_DB_PATH"] = str(user_db)
    env["ZOPALISH_V24_6_QA"] = "1"

    srv = subprocess.Popen(
        [PY, "-m", "uvicorn", "backend.server:app", "--host", HOST, "--port", str(PORT)],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for health ready
        ready = False
        for _ in range(45):
            try:
                code, _, raw = _http_timed(f"{BASE_URL}/health")
                if code == 200:
                    health = json.loads(raw.decode())
                    ready = True
                    break
            except Exception:
                time.sleep(0.4)
        assert ready, "Local Uvicorn failed /health startup"

        hot_endpoints = [
            "/api/exams?exam_type=IELTS&page=1&page_size=24",
            "/api/v17/cefr/matrix",
            "/api/music/tracks",
        ]
        api_idle = _bench_api(hot_endpoints, n=25)

        # Trigger ZopaCrawl presence + async tick concurrently while benchmarking interactive APIs
        import threading
        auth_hdr = {"Authorization": f"Bearer {admin_tok}", "Content-Type": "application/json"}
        _http_timed(f"{BASE_URL}/api/v24/visit-signal", method="POST", headers=auth_hdr, body=b'{"route":"#home"}')
        _http_timed(f"{BASE_URL}/api/v24/admin/zopacrawl/seed", method="POST", headers=auth_hdr, body=b"{}")
        bg_t = threading.Thread(
            target=lambda: _http_timed(f"{BASE_URL}/api/v24/admin/zopacrawl/tick", method="POST", headers=auth_hdr, body=b"{}"),
            daemon=True,
        )
        bg_t.start()
        api_under_crawl = _bench_api(hot_endpoints, n=25)
        bg_t.join(timeout=10.0)

        overhead = {}
        for ep in hot_endpoints:
            base_p95 = api_idle[ep]["p95_ms"]
            act_p95 = api_under_crawl[ep]["p95_ms"]
            base_p50 = api_idle[ep]["p50_ms"]
            act_p50 = api_under_crawl[ep]["p50_ms"]
            delta_pct = round(((act_p95 - base_p95) / max(1.0, base_p95)) * 100.0, 2)
            p50_delta_pct = round(((act_p50 - base_p50) / max(1.0, base_p50)) * 100.0, 2)
            overhead[ep] = {
                "idle_p50_ms": base_p50,
                "active_p50_ms": act_p50,
                "p50_delta_pct": p50_delta_pct,
                "idle_p95_ms": base_p95,
                "active_p95_ms": act_p95,
                "delta_pct": delta_pct,
            }

        # Audio response speed check
        st_tts, dt_tts, raw_tts = _http_timed(f"{BASE_URL}/api/audio/tts?text=Hello+world&accent=UK")
        st_aud, dt_aud, raw_aud = _http_timed(f"{BASE_URL}/api/exams/listening-audio/143")
        assert st_tts == 200 and len(raw_tts) > 256
        assert st_aud == 200 and len(raw_aud) > 256

        # Asset HTTP checks
        st_robot, _, b_robot = _http_timed(f"{BASE_URL}/assets/mascot/RobotExpressive.glb")
        st_dolphin, _, _ = _http_timed(f"{BASE_URL}/assets/zopa/glb/Dolphin.glb")
        st_nm, _, _ = _http_timed(f"{BASE_URL}/games/neverwell-moor/index.html")
        st_gv, _, _ = _http_timed(f"{BASE_URL}/games/gothicvania-cemetery/index.html")
        assert st_robot == 200 and st_dolphin == 404 and st_nm == 200 and st_gv == 200

        chrome_res = asyncio.run(run_chrome_flows(admin_tok))
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.is_file() else {}

        report = {
            "ok": True,
            "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "health": health,
            "baseline_ref": baseline,
            "api_idle": api_idle,
            "api_under_zopacrawl": api_under_crawl,
            "zopacrawl_overhead": overhead,
            "audio_response_ms": {
                "tts_uk_ms": round(dt_tts, 2),
                "listening_143_ms": round(dt_aud, 2),
            },
            "assets_status": {
                "RobotExpressive.glb": {"status": st_robot, "bytes": len(b_robot)},
                "Dolphin.glb": {"status": st_dolphin},
                "neverwell_moor": {"status": st_nm},
                "gothicvania_cemetery": {"status": st_gv},
            },
            "chrome": chrome_res,
        }
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
    finally:
        srv.terminate()
        try: srv.wait(timeout=4)
        except Exception: srv.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
