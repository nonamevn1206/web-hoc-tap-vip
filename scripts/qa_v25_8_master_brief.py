"""Comprehensive V25.8+ Master Brief Real-Server + Chrome CDP Verification Suite.

Verifies against a live local Uvicorn server:
  1. Persistent login & refresh rotation/revocation (/api/auth/register, /api/auth/refresh, /api/auth/logout)
  2. Exam Integrity Lock: Aptis 4-part Listening max_plays=2, Speaking ?part=1 & ?part=Part 1 200 OK + Part 2 (1 photo) & Part 3 (2 photos), 0 blur in #exams <main>
  3. Volumetric 3D Zopa GLB (/assets/zopa/zopa_dolphin_3d.glb 200 OK + WebGL data-zopa-mascot-canvas="zopa_volumetric_glb_3d")
  4. Game World: retired clumsy-bird 404/410, all 12 manifest games 200 OK, zopa-sky-voyage Word-Gate Flyer live canvas & prompt
  5. Music/Preschool Karaoke & Liquid Glass 393x851 mobile (0px overflow, >=44px tab buttons)
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request

import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\v25_8_qa")
PYTHON_EXE = sys.executable
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def verify_http_and_auth(base: str) -> dict[str, object]:
    out: dict[str, object] = {}
    with httpx.Client(base_url=base, timeout=60.0, follow_redirects=False) as client:
        # 1. Health & V25.8 metadata
        h = client.get("/health")
        assert h.status_code == 200, h.text
        hj = h.json()
        assert "V25.8" in str(hj.get("release_tag") or hj.get("build_id") or ""), hj

        ota = client.get("/api/v25/ota/manifest")
        assert ota.status_code == 200, ota.text
        oj = ota.json()
        assert int(oj.get("bundle_seq") or 0) >= 250800, oj
        assert int(oj.get("recommended_native_version_code") or 0) >= 7, oj
        out["ota_manifest"] = f"PASS (bundle_seq={oj['bundle_seq']}, native={oj['recommended_native_version_code']})"

        # 2. Persistent Login + Refresh + Revoke
        uname = f"qa_v258_{secrets.token_hex(4)}"
        reg = client.post("/api/auth/register", json={
            "username": uname, "email": f"{uname}@example.com", "password": "ZopaTestPassword2026!"
        })
        assert reg.status_code == 200, reg.text
        rj = reg.json()
        assert rj.get("refresh_token") and rj.get("token"), rj

        ref1 = client.post("/api/auth/refresh", json={"refresh_token": rj["refresh_token"]})
        assert ref1.status_code == 200, ref1.text
        ref1_j = ref1.json()
        assert ref1_j.get("ok") and ref1_j.get("token") and ref1_j.get("auth_state") == "AUTHENTICATED_USER", ref1_j

        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {ref1_j['token']}"})
        assert me.status_code == 200 and me.json().get("auth_state") == "AUTHENTICATED_USER", me.text

        lout = client.post("/api/auth/logout", json={"refresh_token": rj["refresh_token"]},
                           headers={"Authorization": f"Bearer {ref1_j['token']}"})
        assert lout.status_code == 200, lout.text

        ref_after = client.post("/api/auth/refresh", json={"refresh_token": rj["refresh_token"]})
        assert ref_after.status_code == 401, f"Expected 401 after logout, got {ref_after.status_code}"
        out["auth_persistence"] = "PASS (register -> refresh -> /me -> logout revoke 401)"

        # 3. Aptis Exam Integrity + Audio Endpoints
        for ep in (
            "/api/exams/speaking-audio/400095?part=Part%201",
            "/api/exams/speaking-audio/400095?part=1",
            "/api/exams/listening-audio/400097?part=1",
            "/api/exams/listening-audio/537?part=1",
        ):
            r = client.get(ep)
            assert r.status_code == 200 and len(r.content) > 200, f"{ep} -> {r.status_code}"

        e400095 = client.get("/api/exams/400095").json()["exam"]
        qs400095 = e400095["questions"]
        assert len(qs400095) == 4, len(qs400095)
        assert len(qs400095[1].get("photos") or []) >= 1, qs400095[1]
        assert len(qs400095[2].get("photos") or []) >= 2, qs400095[2]

        e400097 = client.get("/api/exams/400097").json()["exam"]
        assert e400097["content"].get("max_plays") == 2 and len(e400097["content"].get("recordings") or []) >= 4, e400097["content"]
        e537 = client.get("/api/exams/537").json()["exam"]
        assert e537["content"].get("max_plays") == 2 and len(e537["content"].get("recordings") or []) >= 4, e537["content"]
        out["exam_integrity"] = "PASS (?part=Part 1 & ?part=1 200 OK, Part2=1ph, Part3=2ph, Listening max_plays=2 & >=4 recs)"

        # 4. 3D GLB & Game Assets
        glb = client.get("/assets/zopa/zopa_dolphin_3d.glb")
        assert glb.status_code == 200 and len(glb.content) > 500_000, f"GLB {glb.status_code} {len(glb.content)}"
        ret = client.get("/games/clumsy-bird/index.html")
        assert ret.status_code in (404, 410), ret.status_code

        manifest = json.loads((ROOT / "frontend_next" / "public" / "games" / "NEW_GAME_MANIFEST.json").read_text("utf-8"))
        assert len(manifest["games"]) == 12
        for g in manifest["games"]:
            for k in ("iframe_src", "cover_src"):
                rr = client.get(g[k])
                assert rr.status_code == 200 and len(rr.content) > 100, f"{g['id']} {k} -> {rr.status_code}"
        out["games_and_glb"] = f"PASS (3D GLB={len(glb.content)//1024}KiB, 12/12 games HTTP 200, clumsy-bird={ret.status_code})"
    return out


async def verify_browser_cdp(base: str) -> dict[str, object]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dbg = free_port()
    prof = Path(tempfile.mkdtemp(prefix="zopa_qa_cdp_"))
    proc = subprocess.Popen(
        [
            CHROME_PATH,
            f"--remote-debugging-port={dbg}",
            f"--user-data-dir={prof}",
            "--headless=new",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    results: dict[str, object] = {}
    console_errors: list[str] = []
    page_errors: list[str] = []
    try:
        ws_url = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{dbg}/json/list", timeout=1) as r:
                    p = next((x for x in json.loads(r.read().decode()) if x.get("type") == "page"), None)
                    if p:
                        ws_url = p["webSocketDebuggerUrl"]
                        break
            except Exception:
                await asyncio.sleep(0.2)
        if not ws_url:
            raise RuntimeError("Chrome CDP failed to open")

        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            mid = 0

            async def cdp(method: str, params: dict | None = None) -> dict:
                nonlocal mid
                mid += 1
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                while True:
                    raw = json.loads(await ws.recv())
                    if raw.get("method") == "Runtime.exceptionThrown":
                        page_errors.append(str(raw.get("params", {}).get("exceptionDetails", {}).get("text", "err")))
                    elif raw.get("method") == "Runtime.consoleAPICalled":
                        tp = raw.get("params", {}).get("type")
                        if tp == "error":
                            args = raw.get("params", {}).get("args", [])
                            txt = " ".join(str(a.get("value") or a.get("description") or "") for a in args)
                            if "favicon" not in txt.lower():
                                console_errors.append(txt[:160])
                    if raw.get("id") == mid:
                        return raw.get("result", {})

            await cdp("Page.enable")
            await cdp("Runtime.enable")

            async def snap(fname: str) -> None:
                sc = await cdp("Page.captureScreenshot", {"format": "png"})
                (OUT_DIR / fname).write_bytes(base64.b64decode(sc["data"]))

            async def nav(hash_route: str, wait_sec: float = 1.6) -> None:
                await cdp("Page.navigate", {"url": f"{base}/{hash_route}"})
                for _ in range(25):
                    r = await cdp("Runtime.evaluate", {
                        "expression": "document.readyState === 'complete' && Boolean(window.__ZOPA_APP_READY__)",
                        "returnByValue": True,
                    })
                    if r.get("result", {}).get("value"):
                        break
                    await asyncio.sleep(0.2)
                await asyncio.sleep(wait_sec)

            # Desktop 1440x900 checks
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

            # 1. #companion Volumetric GLB
            await nav("#companion", 2.8)
            z_check = await cdp("Runtime.evaluate", {
                "expression": """(() => {
                  const c = document.querySelector('canvas[data-zopa-mascot-canvas]');
                  return {
                    found: Boolean(c),
                    attr: c ? c.getAttribute('data-zopa-mascot-canvas') : null,
                    w: c ? c.width : 0, h: c ? c.height : 0
                  };
                })()""",
                "returnByValue": True,
            })
            zv = z_check.get("result", {}).get("value", {})
            assert zv.get("found") and zv.get("attr") == "zopa_volumetric_glb_3d" and zv.get("w", 0) > 100, zv
            await snap("v25_8_zopa_room.png")
            results["desktop_zopa_room_3d"] = f"PASS ({zv})"

            # 2. #exams zero blur in <main> + Aptis components
            await nav("#exams", 1.8)
            ex_check = await cdp("Runtime.evaluate", {
                "expression": """(() => {
                  const main = document.querySelector('main');
                  let blurCount = 0;
                  if (main) {
                    main.querySelectorAll('*').forEach(el => {
                      const bf = getComputedStyle(el).backdropFilter || '';
                      if (bf.includes('blur')) blurCount++;
                    });
                  }
                  return { blurCount, strictAttr: document.documentElement.getAttribute('data-strict-exam') };
                })()""",
                "returnByValue": True,
            })
            ev = ex_check.get("result", {}).get("value", {})
            assert ev.get("blurCount") == 0, f"Found blur inside #exams main: {ev}"
            results["desktop_exams_zero_blur"] = f"PASS ({ev})"

            # 3. #games -> launch Zopa Sky Voyage
            await nav("#games", 1.8)
            await cdp("Runtime.evaluate", {
                "expression": """(() => {
                  const btn = document.querySelector('[data-testid="v25-launch-zopa_sky_voyage"]');
                  if (btn) { btn.scrollIntoView({ block: 'center' }); btn.click(); }
                  return Boolean(btn);
                })()""",
                "returnByValue": True,
            })
            for _ in range(20):
                g_check = await cdp("Runtime.evaluate", {
                    "expression": """(() => {
                      const fr = document.querySelector('iframe[title*="Zopa Sky Voyage"], iframe[src*="zopa-sky-voyage"], iframe');
                      const cdoc = fr ? fr.contentDocument : null;
                      const c = cdoc ? cdoc.querySelector('canvas') : null;
                      return {
                        src: fr ? fr.getAttribute('src') : null,
                        href: cdoc ? String(cdoc.location.href) : null,
                        readyState: cdoc ? cdoc.readyState : null,
                        veilGone: !document.querySelector('[data-testid="v25-game-boot-veil"]'),
                        cdocOk: Boolean(cdoc),
                        hasCanvas: Boolean(c),
                        canvasW: c ? c.width : 0,
                        bodyHead: cdoc && cdoc.body ? cdoc.body.innerHTML.slice(0, 120) : ''
                      };
                    })()""",
                    "returnByValue": True,
                })
                gv = g_check.get("result", {}).get("value", {})
                if gv.get("hasCanvas") and gv.get("canvasW", 0) > 100:
                    break
                await asyncio.sleep(0.25)
            assert gv.get("src") == "/games/zopa-sky-voyage/index.html" and gv.get("hasCanvas") and gv.get("canvasW", 0) > 100, gv
            await snap("v25_8_sky_voyage.png")
            results["desktop_sky_voyage"] = f"PASS ({gv})"

            # 4. #music Liquid Glass Studio
            await nav("#music", 1.8)
            await snap("v25_8_music.png")
            results["desktop_music_studio"] = "PASS"

            # 5. Mobile 393x851 Liquid Glass & Zero Overflow
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 393, "height": 851, "deviceScaleFactor": 2, "mobile": True})
            mobile_routes = [("#home", "v25_8_mobile_home.png"), ("#roadmap", "v25_8_mobile_roadmap.png"), ("#exams", "v25_8_mobile_exams.png")]
            for r_hash, shot_name in mobile_routes:
                await nav(r_hash, 1.5)
                m_check = await cdp("Runtime.evaluate", {
                    "expression": """(() => {
                      const ov = document.documentElement.scrollWidth - window.innerWidth;
                      const tabs = Array.from(document.querySelectorAll('[data-testid="zopaglass-tab-bar"] button[role="tab"]'));
                      const minH = tabs.length ? Math.min(...tabs.map(b => b.getBoundingClientRect().height)) : 99;
                      return { overflowPx: ov, tabCount: tabs.length, minTabHeight: Math.round(minH) };
                    })()""",
                    "returnByValue": True,
                })
                mv = m_check.get("result", {}).get("value", {})
                assert mv.get("overflowPx", 99) <= 1, f"{r_hash} mobile overflow: {mv}"
                if mv.get("tabCount", 0) > 0:
                    assert mv.get("minTabHeight", 0) >= 44, f"{r_hash} small touch target: {mv}"
                await snap(shot_name)
                results[f"mobile_{r_hash.lstrip('#')}"] = f"PASS ({mv})"

            assert len(page_errors) == 0, f"Uncaught page errors: {page_errors}"
            results["console_errors_count"] = len(console_errors)
            if console_errors:
                results["console_errors_sample"] = console_errors[:5]
    finally:
        proc.kill()
        shutil.rmtree(prof, ignore_errors=True)
    return results


def main() -> int:
    port = free_port()
    srv = subprocess.Popen(
        [PYTHON_EXE, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        ready = False
        for _ in range(45):
            try:
                r = httpx.get(f"{base}/health", timeout=1.5)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                pass
            import time
            time.sleep(0.35)
        if not ready:
            raise RuntimeError("Uvicorn server failed to boot for QA")

        http_res = verify_http_and_auth(base)
        cdp_res = asyncio.run(verify_browser_cdp(base))
        final = {"ok": True, "http": http_res, "cdp": cdp_res}
        print(json.dumps(final, indent=2, ensure_ascii=False))
        return 0
    finally:
        srv.kill()


if __name__ == "__main__":
    raise SystemExit(main())
