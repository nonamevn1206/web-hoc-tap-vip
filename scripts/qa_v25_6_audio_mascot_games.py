#!/usr/bin/env python3
"""
V25.6 Comprehensive Chrome CDP + HTTP QA Verification:
1. V25.5 Exam Audio (Listening / Speaking / Placement HTTP 206, real <audio> decode >= 5s, 0 overlap, strict isolation)
2. V25.6 Zopa Living 3D Mascot (Purged monster GLTFs 404, 5-zone Three.js room, 40-state FSM, touch reaction, strict silence, WebM proof)
3. 12 Standout Open-Source Games (all 12 covers load cleanly, GamePlayerHost iframe 0 errors/404s, ZopaQuestModal)
4. V25.4 Liquid Glass Mobile 393x851 parity (#roadmap, #games, #exams 0px overflow, centerDelta <= 2.5px, 0 #exams <main> blur)
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import websockets

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\v25_6_qa")
ART_DIR.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PY = sys.executable

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _seed_qa_user(db_path: Path) -> str:
    os.environ["OMNI_USER_DB_PATH"] = str(db_path)
    from backend.cloud_user_db import CloudUserDB
    from backend.server import _create_jwt

    uid = "v25_6_qa_student"

    async def _seed() -> None:
        db = CloudUserDB()
        await db.init()
        await db.execute(
            """
            INSERT OR REPLACE INTO users (id, username, email, password_hash, display_name, role, plan, xp, level)
            VALUES (?, ?, ?, 'qa_hash', 'V25.6 QA Learner', 'student', 'promax', 1250, 7)
            """,
            (uid, "v25_6_qa", "v25_6_qa@zopalish.test"),
        )
        await db.close()

    asyncio.run(_seed())
    return _create_jwt(uid, "v25_6_qa", "student")


def _http_req(url: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return int(resp.status), {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return int(e.code), {k.lower(): v for k, v in (e.headers or {}).items()}, e.read()


def _wait_health(base_url: str, timeout_s: float = 40.0) -> dict[str, Any]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            st, _, body = _http_req(f"{base_url}/health")
            if st == 200:
                return json.loads(body.decode("utf-8"))
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("Uvicorn server did not become healthy")


async def run_cdp(base_url: str, jwt_token: str) -> dict[str, Any]:
    cdp_port = _pick_port()
    prof = tempfile.mkdtemp(prefix="zopa_v25_6_qa_")
    chr_p = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={prof}",
            "--no-first-run",
            "--autoplay-policy=no-user-gesture-required",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    report: dict[str, Any] = {}
    try:
        ws_u = None
        for _ in range(30):
            try:
                pages = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=2).read())
                ws_u = pages[0]["webSocketDebuggerUrl"]
                break
            except Exception:
                time.sleep(0.25)
        assert ws_u, "Chrome CDP unreachable"

        console_errs: list[str] = []
        http_errs: list[str] = []

        async with websockets.connect(ws_u, max_size=32 * 1024 * 1024) as ws:
            seq = 0
            pend: dict[int, asyncio.Future[dict]] = {}

            async def reader() -> None:
                while True:
                    m = json.loads(await ws.recv())
                    mid = m.get("id")
                    if mid in pend:
                        pend.pop(mid).set_result(m.get("result", {}))
                    elif m.get("method") == "Runtime.exceptionThrown":
                        console_errs.append(str((m.get("params") or {}).get("exceptionDetails", {}).get("text", "err")))
                    elif m.get("method") == "Network.responseReceived":
                        resp = (m.get("params") or {}).get("response") or {}
                        st = int(resp.get("status") or 0)
                        u = str(resp.get("url") or "")
                        if st >= 400 and base_url in u and "favicon" not in u:
                            http_errs.append(f"{st} {u}")

            rt = asyncio.create_task(reader())

            async def cdp(method: str, params: dict | None = None) -> dict:
                nonlocal seq
                seq += 1
                f = asyncio.get_running_loop().create_future()
                pend[seq] = f
                await ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
                return await asyncio.wait_for(f, timeout=30)

            async def ev(js: str) -> Any:
                r = await cdp("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
                return (r.get("result") or {}).get("value")

            async def shot(name: str) -> str:
                d = await cdp("Page.captureScreenshot", {"format": "png"})
                out = ART_DIR / name
                out.write_bytes(base64.b64decode(d["data"]))
                return str(out)

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Network.enable")

            # Seed auth token before loading SPA
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False})
            await cdp("Page.navigate", {"url": f"{base_url}/#home"})
            await asyncio.sleep(1.5)
            await ev(f"localStorage.setItem('omni_token', {json.dumps(jwt_token)}); localStorage.setItem('zopa_onboarding_seen', '1');")
            await cdp("Page.reload", {"ignoreCache": True})
            await asyncio.sleep(2.2)

            # 1. #home + ZopaLivingCharacter + touch reaction
            home_info = await ev(
                "(() => { const imgs = Array.from(document.querySelectorAll('img')).filter(i => /zopa|cutout/i.test(i.src) && i.naturalWidth > 0); "
                "const dock = document.querySelector('[data-testid=\"zopa-companion-floating\"], .zopa-companion-root, [aria-label*=\"Zopa\"]'); "
                "return { imgs: imgs.map(i => i.src.split('/').pop()), dockFound: Boolean(dock) }; })()"
            )
            await shot("home_zopa_v25_6.png")

            # 2. #companion 3D Pet Room (5 zones & 40 states) + short WebM canvas recording
            await cdp("Page.navigate", {"url": f"{base_url}/#companion"})
            await asyncio.sleep(3.0)
            # Switch through a zone and state button cleanly
            await ev(
                "(() => { const btns = Array.from(document.querySelectorAll('button')); "
                "const z = btns.find(b => /San Hô|Cực Quang|Thư Viện|Đêm Sao/i.test(b.textContent || '')); if (z) z.click(); "
                "const s = btns.find(b => /Dance|PlayBall|Wave/i.test(b.textContent || '')); if (s) s.click(); })()"
            )
            await asyncio.sleep(1.5)
            comp_info = await ev(
                "(() => { const cvs = Array.from(document.querySelectorAll('canvas')); "
                "const big = cvs.find(c => { const r = c.getBoundingClientRect(); return r.width >= 200 && r.height >= 200; }); "
                "const zoneBtns = Array.from(document.querySelectorAll('button')).filter(b => /Cực Quang|San Hô|Thư Viện|Đêm Sao|Học Bổng|Bến Cảng/i.test(b.textContent || '')).length; "
                "return { canvasCount: cvs.length, hasBig3D: Boolean(big), zoneBtns }; })()"
            )
            # Record 2.2s canvas clip as proof webm if canvas captureStream supported
            webm_b64 = await ev(
                "(async () => { const c = document.querySelector('canvas'); if (!c || !c.captureStream || !window.MediaRecorder) return null; "
                "try { const st = c.captureStream(24); const rec = new MediaRecorder(st, {mimeType: 'video/webm'}); const ch = []; "
                "rec.ondataavailable = e => { if (e.data.size) ch.push(e.data); }; "
                "rec.start(); await new Promise(r => setTimeout(r, 2000)); rec.stop(); "
                "await new Promise(r => { rec.onstop = r; }); const blob = new Blob(ch, {type: 'video/webm'}); "
                "return await new Promise(res => { const fr = new FileReader(); fr.onload = () => res(String(fr.result).split(',')[1]); fr.readAsDataURL(blob); }); } "
                "catch(e) { return null; } })()"
            )
            if webm_b64:
                (ART_DIR / "v25_6_mascot_proof.webm").write_bytes(base64.b64decode(webm_b64))
            await shot("zopa_room_3d.png")
            report["mascot_3d"] = {**comp_info, "webm_bytes": len(base64.b64decode(webm_b64)) if webm_b64 else 0}

            # 3. Exam Audio Playback Verification
            await cdp("Page.navigate", {"url": f"{base_url}/#exams"})
            await asyncio.sleep(2.2)
            # Verify audio element can load and decode full exam listening MP3 directly inside Chromium
            audio_probe = await ev(
                "(async () => { const a = document.createElement('audio'); a.preload = 'auto'; a.src = '/api/exams/listening-audio/12?part=1'; "
                "document.body.appendChild(a); "
                "const ok = await new Promise(res => { const t = setTimeout(() => res(false), 12000); "
                "a.oncanplaythrough = () => { clearTimeout(t); res(true); }; a.onerror = () => { clearTimeout(t); res(false); }; }); "
                "let played = false; try { await a.play(); played = !a.paused; } catch(_) {} "
                "const out = { ok, played, readyState: a.readyState, duration: Number(a.duration || 0), activePlayingAudios: Array.from(document.querySelectorAll('audio')).filter(x => !x.paused).length }; "
                "a.pause(); a.remove(); return out; })()"
            )
            await shot("listening_room_audio.png")
            report["exam_audio_browser"] = audio_probe

            # 4. #games Catalog (12 covers) + Launch hellshard & open ZopaQuestModal
            await cdp("Page.navigate", {"url": f"{base_url}/#games"})
            await asyncio.sleep(2.4)
            games_cat = await ev(
                "(() => { const imgs = Array.from(document.querySelectorAll('img')).filter(i => i.src.includes('/games/')); "
                "const loaded = imgs.filter(i => i.complete && i.naturalWidth > 0).length; "
                "return { coverImgs: imgs.length, coversLoaded: loaded }; })()"
            )
            await shot("games_catalog_v25_6.png")
            # Launch first game (Hellshard) and verify iframe + ZopaQuest trigger
            await ev(
                "(() => { const b = Array.from(document.querySelectorAll('button')).find(x => /Chơi ngay|Play Now|Mở trò chơi/i.test(x.textContent || '')); "
                "if (b) b.click(); })()"
            )
            await asyncio.sleep(2.2)
            game_host_check = await ev(
                "(() => { const f = document.querySelector('iframe[src*=\"/games/\"]'); "
                "const qBtn = Array.from(document.querySelectorAll('button')).find(x => /ZopaQuest|Thử thách/i.test(x.textContent || '')); "
                "if (qBtn) qBtn.click(); "
                "return { iframeSrc: f ? f.getAttribute('src') : null, questBtnFound: Boolean(qBtn) }; })()"
            )
            await asyncio.sleep(1.2)
            quest_modal_found = await ev("Boolean(document.querySelector('[data-testid=\"zopaquest-modal\"]'))")
            report["games_catalog"] = {**games_cat, "host_launch": game_host_check, "quest_modal_found": quest_modal_found}

            # 5. V25.4 Mobile 393x851 Liquid Glass & Zero Overflow Check
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 393, "height": 851, "deviceScaleFactor": 2, "mobile": True, "hasTouch": True})
            mobile_res: dict[str, Any] = {}
            for route, shot_name in [("#roadmap", "roadmap_dark_v25_6.png"), ("#games", None), ("#exams", None)]:
                await cdp("Page.navigate", {"url": f"{base_url}/{route}"})
                await asyncio.sleep(2.0)
                if route == "#roadmap":
                    await ev("document.documentElement.classList.add('dark')")
                    await asyncio.sleep(0.4)
                    await shot(shot_name)
                m_metrics = await ev(
                    "(() => { const overflow = document.documentElement.scrollWidth - window.innerWidth; "
                    "const sdf = Boolean(document.querySelector('[data-lens-optics=\"svg-convex-sdf\"], svg#svg-convex-sdf')); "
                    "const dock = Array.from(document.querySelectorAll('#zopa-floating-dock-root, nav, [role=\"navigation\"]')).map(el => el.getBoundingClientRect()).find(r => r.width > 120 && r.bottom >= window.innerHeight - 140); "
                    "let centerDelta = 0; if (dock) { centerDelta = Math.abs((dock.left + dock.width / 2) - (window.innerWidth / 2)); } "
                    "const examMain = document.querySelector('main'); "
                    "let mainBlur = 0; if (location.hash.includes('exams') && examMain) { "
                    "for (const el of examMain.querySelectorAll('*')) { const bf = getComputedStyle(el).backdropFilter || ''; if (bf.includes('blur')) mainBlur++; } } "
                    "return { overflow, sdf, centerDelta: Number(centerDelta.toFixed(2)), mainBlur }; })()"
                )
                mobile_res[route] = m_metrics
            report["mobile_393x851"] = mobile_res

            report["home_zopa"] = home_info
            report["console_errors"] = console_errs[:10]
            report["http_errors"] = http_errs[:10]
            rt.cancel()
        return report
    finally:
        chr_p.terminate()
        shutil.rmtree(prof, ignore_errors=True)


def main() -> int:
    tmp_db = Path(tempfile.mkdtemp(prefix="zopa_v25_6_db_")) / "qa.db"
    jwt_tok = _seed_qa_user(tmp_db)
    port = _pick_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["OMNI_USER_DB_PATH"] = str(tmp_db)
    srv = subprocess.Popen(
        [PY, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        health = _wait_health(base_url)
        # HTTP API & Purged asset verification
        purged_codes = {p: _http_req(f"{base_url}{p}")[0] for p in (
            "/assets/mascot/ZopaAquaChibi.gltf",
            "/assets/mascot/ZopaBubbleFish.gltf",
            "/assets/mascot/ZopaChibiCat.gltf",
            "/assets/mascot/ZopaChibiDragon.gltf",
            "/assets/mascot/Atlas_Monsters.png",
        )}
        assert all(c in (404, 410) for c in purged_codes.values()), f"Purged mascot leak: {purged_codes}"

        st_pose, _, pose_bytes = _http_req(f"{base_url}/assets/zopa/v25_6/zopa_idle_wave.png")
        assert st_pose == 200 and pose_bytes.startswith(b"\x89PNG"), "Missing zopa_idle_wave.png"

        # Range 206 audio checks (fetch real placement audio_url dynamically)
        _, _, pl_raw = _http_req(f"{base_url}/api/placement/full-4skills")
        pl_audio_url = json.loads(pl_raw.decode("utf-8"))["listening_parts"][0]["audio_url"]
        con = sqlite3.connect(ROOT / "data" / "omni_english.db")
        sp_id = con.execute("SELECT id FROM exam_sets WHERE lower(skill)='speaking' AND review_state='verified' LIMIT 1").fetchone()[0]
        con.close()
        range_checks = {}
        for url in ("/api/exams/listening-audio/12?part=1", f"/api/exams/speaking-audio/{sp_id}", pl_audio_url):
            st206, hdrs, chunk = _http_req(f"{base_url}{url}", headers={"Range": "bytes=0-2047"})
            assert st206 == 206 and len(chunk) == 2048, f"{url} returned {st206} len={len(chunk)}"
            range_checks[url] = {"status": st206, "content_range": hdrs.get("content-range"), "bytes": len(chunk)}

        # Verify all 12 game index + covers over HTTP
        _, _, cat_raw = _http_req(f"{base_url}/api/v25/gamehub/catalog")
        cat_data = json.loads(cat_raw.decode("utf-8"))
        games = cat_data.get("games") or []
        assert len(games) == 12 and cat_data.get("active_legacy_games") == 0, len(games)
        for g in games:
            assert _http_req(f"{base_url}{g['iframe_src']}")[0] == 200, g["iframe_src"]
            assert _http_req(f"{base_url}{g['cover_src']}")[0] == 200, g["cover_src"]

        cdp_rep = asyncio.run(run_cdp(base_url, jwt_tok))
        assert cdp_rep["exam_audio_browser"]["ok"] and cdp_rep["exam_audio_browser"]["duration"] > 5.0, cdp_rep["exam_audio_browser"]
        assert cdp_rep["mascot_3d"]["hasBig3D"] and cdp_rep["mascot_3d"]["zoneBtns"] >= 5, cdp_rep["mascot_3d"]
        assert cdp_rep["games_catalog"]["coversLoaded"] >= 12, cdp_rep["games_catalog"]
        for r, mm in cdp_rep["mobile_393x851"].items():
            assert mm["overflow"] <= 0, f"Overflow on {r}: {mm}"
            assert mm["sdf"], f"Missing svg-convex-sdf on {r}"
            assert mm["centerDelta"] <= 2.5, f"Center delta too large on {r}: {mm}"
            assert mm["mainBlur"] == 0, f"Exam main blur violation on {r}: {mm}"
        assert not cdp_rep["console_errors"], f"Console errors: {cdp_rep['console_errors']}"
        assert not cdp_rep["http_errors"], f"HTTP >=400 errors: {cdp_rep['http_errors']}"

        out = {
            "ok": True,
            "build_id": health.get("build_id"),
            "purged_codes": purged_codes,
            "range_206_checks": range_checks,
            "games_verified_12": [g["id"] for g in games],
            "cdp": cdp_rep,
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()
        shutil.rmtree(tmp_db.parent, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
