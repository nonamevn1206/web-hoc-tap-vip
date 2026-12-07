#!/usr/bin/env python3
"""
V25.1 + V25.2 Real Chrome CDP QA:
- Native Chrome DevTools Protocol (websockets + headless=new Chrome)
- Liquid Glass SDF SVG feDisplacementMap optics & rAF frame-time telemetry
- Pointer-capture GlassTabBar GlassLens drag gesture -> release navigation + .webm proof
- Android mobile-first responsive matrix (320..1440px, landscape 844x390, light/dark, fontScale 100..200%)
- P0 Exam Player mobile passage vs questions split + independent scrollTop preservation + QuestionNavigatorSheet
- StoryLibrary single-row horizontal shelves + GlassBottomSheet filter + ProfileSettings OTA panel
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import websockets

ROOT = Path(__file__).resolve().parent.parent
REPORTS_V24 = ROOT / "docs" / "v24_reports"
SCREENSHOTS_OVERHAUL = ROOT / "reports" / "android_ui_overhaul" / "screenshots"
VISUAL_COMPARE_DIR = REPORTS_V24 / "LIQUID_GLASS_VISUAL_COMPARISON"
VIDEO_MANIFEST_DIR = REPORTS_V24 / "ANDROID_REAL_GESTURE_VIDEO"
ARTIFACT_VIDEO_DIR = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\v25_1_qa"
)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

VIEWPORT_MATRIX = [
    (320, 640, "compact_320", False),
    (360, 800, "android_360", True),
    (375, 812, "iphone_mini_375", True),
    (393, 851, "pixel_7_393", True),
    (412, 915, "pixel_xl_412", True),
    (430, 932, "pro_max_430", True),
    (480, 854, "phablet_480", True),
    (600, 960, "small_tablet_600", True),
    (768, 1024, "tablet_768", False),
    (1024, 1366, "tablet_lg_1024", False),
    (1440, 900, "desktop_1440", False),
    (844, 390, "landscape_mobile_844x390", True),
]


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_ready(base: str, timeout: float = 40.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/health/ready", timeout=3.0) as r:
                if r.status == 200 and json.loads(r.read().decode("utf-8")).get("ready"):
                    return
        except Exception:
            pass
        time.sleep(0.4)
    raise RuntimeError(f"Server at {base} did not become ready within {timeout}s")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


async def run_cdp_qa(base: str) -> None:
    ARTIFACT_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_OVERHAUL.mkdir(parents=True, exist_ok=True)
    VISUAL_COMPARE_DIR.mkdir(parents=True, exist_ok=True)

    cdp_port = _pick_free_port()
    profile_dir = tempfile.mkdtemp(prefix="zopa_v25_1_cdp_")
    chrome_proc = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-timer-throttling",
            "--autoplay-policy=no-user-gesture-required",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        ws_url = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5) as r:
                    pages = json.loads(r.read().decode("utf-8"))
                    if pages:
                        ws_url = pages[0]["webSocketDebuggerUrl"]
                        break
            except Exception:
                time.sleep(0.3)
        if not ws_url:
            raise RuntimeError("Chrome CDP websocket unreachable")

        viewport_results: list[dict[str, Any]] = []
        font_scale_results: list[dict[str, Any]] = []
        ci_parity: dict[str, Any] = {}
        optics_audit: dict[str, Any] = {}
        frame_stats: dict[str, Any] = {}
        gesture_audit: dict[str, Any] = {}
        stories_audit: dict[str, Any] = {}
        exam_mobile_audit: dict[str, Any] = {}
        ota_ui_audit: dict[str, Any] = {}
        screenshots: dict[str, str] = {}
        console_errors: list[str] = []
        http_failures: list[str] = []

        async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
            seq = 0
            pending: dict[int, asyncio.Future[dict]] = {}
            sc_frames: list[Path] = []
            sc_dir: Path | None = None

            async def reader() -> None:
                while True:
                    msg = json.loads(await ws.recv())
                    mid = msg.get("id")
                    if mid in pending:
                        f = pending.pop(mid)
                        if not f.done():
                            f.set_result(msg.get("result", {}))
                    else:
                        mname = msg.get("method")
                        params = msg.get("params") or {}
                        if mname == "Page.screencastFrame" and sc_dir is not None:
                            sid = params.get("sessionId")
                            data_b64 = params.get("data", "")
                            if data_b64:
                                fp = sc_dir / f"frame_{len(sc_frames):03d}.png"
                                fp.write_bytes(base64.b64decode(data_b64))
                                sc_frames.append(fp)
                            if sid is not None:
                                await ws.send(
                                    json.dumps(
                                        {
                                            "id": 900000 + len(sc_frames),
                                            "method": "Page.screencastFrameAck",
                                            "params": {"sessionId": sid},
                                        }
                                    )
                                )
                        elif mname == "Runtime.exceptionThrown":
                            console_errors.append(str(params.get("exceptionDetails", {}).get("text", "Exception")))
                        elif mname == "Network.responseReceived":
                            resp = params.get("response") or {}
                            st = int(resp.get("status") or 0)
                            u = str(resp.get("url") or "")
                            if st >= 500:
                                http_failures.append(f"{st} {u}")

            rt = asyncio.create_task(reader())

            async def cdp(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
                nonlocal seq
                seq += 1
                mid = seq
                f: asyncio.Future[dict] = asyncio.get_running_loop().create_future()
                pending[mid] = f
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                return await asyncio.wait_for(f, timeout=30.0)

            async def ev(js: str) -> Any:
                r = await cdp("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
                if "exceptionDetails" in r:
                    raise RuntimeError(f"JS exception: {r['exceptionDetails']}")
                return (r.get("result") or {}).get("value")

            async def goto(url: str, wait_s: float = 0.85) -> None:
                await cdp("Page.navigate", {"url": url})
                await asyncio.sleep(wait_s)
                for _ in range(25):
                    ready = await ev("document.readyState === 'complete' && Boolean(document.querySelector('#root')?.children.length)")
                    if ready:
                        break
                    await asyncio.sleep(0.2)

            async def set_viewport(w: int, h: int, mobile: bool) -> None:
                await cdp(
                    "Emulation.setDeviceMetricsOverride",
                    {"width": w, "height": h, "deviceScaleFactor": 2 if mobile else 1, "mobile": mobile},
                )

            async def save_shot(name: str) -> str:
                r = await cdp("Page.captureScreenshot", {"format": "png"})
                raw = base64.b64decode(r["data"])
                p1 = SCREENSHOTS_OVERHAUL / f"{name}.png"
                p2 = VISUAL_COMPARE_DIR / f"{name}.png"
                p1.write_bytes(raw)
                shutil.copy2(p1, p2)
                return str(p1.relative_to(ROOT).as_posix())

            async def save_webm(frames: list[Path], out_name: str) -> str:
                if not frames:
                    return ""
                step = max(1, len(frames) // 20)
                picks = [base64.b64encode(fp.read_bytes()).decode("ascii") for fp in frames[::step][:20]]
                data_url = await ev(
                    f"""(async () => {{
                      if (typeof MediaRecorder === 'undefined') return '';
                      const imgs = await Promise.all({json.dumps(picks)}.map(b64 => new Promise((res, rej) => {{
                        const im = new Image(); im.onload = () => res(im); im.onerror = rej;
                        im.src = 'data:image/png;base64,' + b64;
                      }})));
                      const c = document.createElement('canvas'); c.width = 394; c.height = 852;
                      const ctx = c.getContext('2d');
                      const stream = c.captureStream(8);
                      const rec = new MediaRecorder(stream, {{ mimeType: 'video/webm' }});
                      const chunks = [];
                      rec.ondataavailable = (e) => {{ if (e.data.size) chunks.push(e.data); }};
                      const done = new Promise(res => rec.onstop = res);
                      rec.start();
                      for (const im of imgs) {{
                        ctx.drawImage(im, 0, 0, 394, 852);
                        await new Promise(r => setTimeout(r, 110));
                      }}
                      rec.stop();
                      await done;
                      const blob = new Blob(chunks, {{ type: 'video/webm' }});
                      return await new Promise(res => {{
                        const fr = new FileReader();
                        fr.onloadend = () => res(String(fr.result || ''));
                        fr.readAsDataURL(blob);
                      }});
                    }})()"""
                )
                if isinstance(data_url, str) and "," in data_url:
                    wp = ARTIFACT_VIDEO_DIR / out_name
                    wp.write_bytes(base64.b64decode(data_url.split(",", 1)[1]))
                    return str(wp)
                return ""

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Network.enable")

            # 1. CI Parity Pre-check on 1440x900
            await set_viewport(1440, 900, False)
            await goto(f"{base}/#home", 1.2)
            ci_desktop = await ev(
                """(() => {
                  const overflow = document.documentElement.scrollWidth - window.innerWidth;
                  const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src);
                  const heavy = scripts.filter(s => /vendor-(three|phaser|ocr)/.test(s));
                  const zopaImgs = Array.from(document.querySelectorAll('img')).filter(i => (i.getAttribute('src') || '').includes('zopa-official-avatar'));
                  const brokenZopa = zopaImgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src);
                  return { overflow, heavy, zopaCount: zopaImgs.length, brokenZopa };
                })()"""
            )
            assert ci_desktop["overflow"] <= 0 and not ci_desktop["heavy"] and ci_desktop["zopaCount"] >= 1 and not ci_desktop["brokenZopa"], ci_desktop
            ci_parity["desktop_home"] = ci_desktop

            # 2. Multi-viewport matrix across 12 viewports
            for w, h, label, mobile in VIEWPORT_MATRIX:
                await set_viewport(w, h, mobile)
                routes = ("#home", "#stories", "#exams") if w <= 430 else ("#home", "#exams")
                for route in routes:
                    await goto(f"{base}/{route}", 0.7)
                    m = await ev(
                        f"""(() => {{
                          const sw = document.documentElement.scrollWidth;
                          const iw = window.innerWidth;
                          const overflow = sw - iw;
                          let examsBlurs = 0;
                          if ({json.dumps(route == '#exams')}) {{
                            const main = document.querySelector('main');
                            if (main) {{
                              examsBlurs = Array.from(main.querySelectorAll('*')).filter(el => {{
                                const bf = getComputedStyle(el).backdropFilter || '';
                                return bf && bf !== 'none' && bf.includes('blur');
                              }}).length;
                            }}
                          }}
                          let smallBtns = [];
                          if ({json.dumps(mobile and route == '#home' and w == 393)}) {{
                            smallBtns = Array.from(document.querySelectorAll('header button'))
                              .filter(b => {{ const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0; }})
                              .map(b => ({{ label: b.getAttribute('aria-label') || b.innerText.trim(), w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height) }}))
                              .filter(x => x.h < 44 || x.w < 44);
                          }}
                          return {{ overflow, sw, iw, examsBlurs, smallBtns }};
                        }})()"""
                    )
                    assert m["overflow"] <= 1, f"Horizontal overflow on {label} {route}: {m}"
                    assert m["examsBlurs"] == 0, f"#exams blur violation on {label}: {m}"
                    if m["smallBtns"]:
                        raise AssertionError(f"Mobile header button < 44px on {label}: {m['smallBtns']}")
                    viewport_results.append({"viewport": label, "w": w, "h": h, "route": route, **m})

                if label == "landscape_mobile_844x390":
                    await goto(f"{base}/#home", 0.6)
                    screenshots["mobile_landscape_844x390"] = await save_shot("mobile_landscape_844x390")

            # 3. 393x851 Mobile Deep Verification + Screencast Video
            await set_viewport(393, 851, True)
            await goto(f"{base}/#home", 0.9)

            optics_audit = await ev(
                """(() => {
                  const filters = document.querySelectorAll('svg filter feDisplacementMap').length;
                  const surfaces = document.querySelectorAll('.zopa-liquid-surface').length;
                  const continueBtn = document.querySelector('[data-testid="home-continue-learning-btn"]');
                  const btnRect = continueBtn ? continueBtn.getBoundingClientRect() : null;
                  const tabBar = document.querySelector('[data-testid="zopaglass-tab-bar"]');
                  const tabRect = tabBar ? tabBar.getBoundingClientRect() : null;
                  return {
                    svgDisplacementFilters: filters,
                    liquidSurfaces: surfaces,
                    continueBtnAboveFold: Boolean(btnRect && btnRect.top < window.innerHeight),
                    tabBarMounted: Boolean(tabRect && tabRect.width > 200),
                    tabBox: tabRect ? { x: tabRect.left, y: tabRect.top, w: tabRect.width, h: tabRect.height } : null,
                  };
                })()"""
            )
            assert optics_audit["svgDisplacementFilters"] >= 1, optics_audit
            assert optics_audit["liquidSurfaces"] >= 1, optics_audit
            assert optics_audit["tabBarMounted"] and optics_audit["tabBox"], optics_audit
            screenshots["mobile_home_light"] = await save_shot("mobile_home_light")

            await ev("document.documentElement.classList.add('dark')")
            await asyncio.sleep(0.3)
            screenshots["mobile_home_dark"] = await save_shot("mobile_home_dark")
            await ev("document.documentElement.classList.remove('dark')")
            await asyncio.sleep(0.2)

            frame_stats = await ev(
                """(() => new Promise(resolve => {
                  const deltas = [];
                  let last = performance.now();
                  let count = 0;
                  function step(now) {
                    deltas.push(now - last);
                    last = now;
                    window.scrollBy(0, 12);
                    count += 1;
                    if (count < 40) requestAnimationFrame(step);
                    else {
                      window.scrollTo(0, 0);
                      const sorted = deltas.slice(1).sort((a, b) => a - b);
                      const avg = sorted.reduce((s, v) => s + v, 0) / sorted.length;
                      const p95 = sorted[Math.floor(sorted.length * 0.95)] || avg;
                      resolve({
                        frames: sorted.length,
                        avg_frame_ms: Number(avg.toFixed(2)),
                        p95_frame_ms: Number(p95.toFixed(2)),
                        estimated_fps: Number((1000 / Math.max(1, avg)).toFixed(1)),
                      });
                    }
                  }
                  requestAnimationFrame(step);
                }))()"""
            )

            for scale in (100, 125, 150, 200):
                await ev(f"document.documentElement.style.fontSize = '{16 * scale / 100}px'")
                await asyncio.sleep(0.15)
                ov = await ev("document.documentElement.scrollWidth - window.innerWidth")
                assert ov <= 2, f"Font scale {scale}% overflowed: {ov}px"
                font_scale_results.append({"scale_pct": scale, "overflow": ov})
            await ev("document.documentElement.style.fontSize = ''")
            await asyncio.sleep(0.2)

            # Start screencast recording for real gesture video proof
            sc_dir = ARTIFACT_VIDEO_DIR / "sc_mobile"
            if sc_dir.exists():
                shutil.rmtree(sc_dir)
            sc_dir.mkdir(parents=True)
            sc_frames.clear()
            await cdp("Page.startScreencast", {"format": "png", "quality": 85, "everyNthFrame": 1})

            # Real pointer-capture drag across GlassTabBar from tab 0 -> tab 2
            tb = optics_audit["tabBox"]
            sx = tb["x"] + tb["w"] * 0.14
            ex = tb["x"] + tb["w"] * 0.52
            dy = tb["y"] + tb["h"] * 0.5
            await cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": sx, "y": dy})
            await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": sx, "y": dy, "button": "left", "buttons": 1, "clickCount": 1})
            await asyncio.sleep(0.1)
            for s_idx in range(1, 13):
                nx = sx + (ex - sx) * (s_idx / 12.0)
                await cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": nx, "y": dy, "buttons": 1})
                await asyncio.sleep(0.03)
            await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": ex, "y": dy, "button": "left", "buttons": 0, "clickCount": 1})
            await asyncio.sleep(0.85)
            after_drag_hash = await ev("window.location.hash")
            gesture_audit["tab_bar_drag"] = {
                "start_x": round(sx, 1),
                "end_x": round(ex, 1),
                "hash_after_release": after_drag_hash,
                "navigated_without_second_click": after_drag_hash not in ("", "#home"),
            }
            assert gesture_audit["tab_bar_drag"]["navigated_without_second_click"], f"TabBar drag failed: {gesture_audit}"

            # 4. StoryLibrary single-row shelves & bottom sheet filters
            await goto(f"{base}/#stories", 0.9)
            stories_audit = await ev(
                """(() => {
                  const shelf = document.querySelector('[data-testid="stories-shelf-strip"]');
                  const cat = document.querySelector('[data-testid="stories-category-strip"]');
                  const checkRow = (el) => {
                    if (!el) return { exists: false };
                    const btns = Array.from(el.querySelectorAll('button')).filter(b => b.offsetParent !== null);
                    const tops = btns.map(b => Math.round(b.getBoundingClientRect().top));
                    return {
                      exists: true,
                      buttonCount: btns.length,
                      singleRow: tops.length === 0 || (Math.max(...tops) - Math.min(...tops) <= 6),
                      scrollWidth: el.scrollWidth,
                      clientWidth: el.clientWidth,
                    };
                  };
                  return {
                    shelf: checkRow(shelf),
                    categories: checkRow(cat),
                    overflow: document.documentElement.scrollWidth - window.innerWidth,
                  };
                })()"""
            )
            assert stories_audit["shelf"].get("singleRow") and stories_audit["categories"].get("singleRow"), stories_audit
            assert stories_audit["overflow"] <= 1, stories_audit
            screenshots["mobile_stories_shelf"] = await save_shot("mobile_stories_shelf")

            await ev("document.querySelector('[data-testid=\"stories-filter-sheet-btn\"]')?.click()")
            await asyncio.sleep(0.55)
            sheet_open = await ev("Boolean(document.querySelector('[data-glass-primitive=\"bottom-sheet\"]'))")
            assert sheet_open, "StoryLibrary GlassBottomSheet did not open"
            screenshots["mobile_stories_filter_sheet"] = await save_shot("mobile_stories_filter_sheet")
            await ev("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))")
            await asyncio.sleep(0.35)

            # 5. P0 Exam Player Mobile Overhaul (Passage | Questions split + scrollTop + QuestionNavigatorSheet)
            await ev("window.location.hash = '#exams'")
            await asyncio.sleep(1.2)
            # Wait up to 12s for /api/exams list to finish loading and click a Reading exam cleanly
            clicked_exam = False
            read_filter_clicked = False
            for _ in range(30):
                if not read_filter_clicked:
                    read_filter_clicked = bool(await ev(
                        """(() => {
                          const readTab = Array.from(document.querySelectorAll('button')).find(x => /^Reading$/i.test((x.innerText || '').trim()));
                          if (!readTab) return false;
                          readTab.click();
                          return true;
                        })()"""
                    ))
                    if read_filter_clicked:
                        await asyncio.sleep(0.9)
                clicked_exam = bool(await ev(
                    """(() => {
                      const btns = Array.from(document.querySelectorAll('button')).filter(x => {
                        if (!/Vào làm bài/i.test(x.innerText || '')) return false;
                        const r = x.getBoundingClientRect();
                        return r.width > 0 && r.height > 0;
                      });
                      if (!btns.length) return false;
                      btns[0].click();
                      return true;
                    })()"""
                ))
                if clicked_exam:
                    break
                await asyncio.sleep(0.4)
            if not clicked_exam:
                dbg = await ev("({hash: location.hash, main: (document.querySelector('main')?.innerText || '').slice(0, 400)})")
                raise AssertionError(f"Could not find visible 'Vào làm bài' button on #exams: {dbg}")
            for _ in range(30):
                has_tabs = await ev("Boolean(document.querySelector('[data-testid=\"mobile-exam-pane-tabs\"]'))")
                if has_tabs:
                    break
                await asyncio.sleep(0.3)
            assert has_tabs, "mobile-exam-pane-tabs did not render in ReadingWritingRoom"
            await asyncio.sleep(0.5)

            passage_info = await ev(
                """(() => {
                  const p = document.querySelector('[data-testid="exam-passage-pane"]');
                  if (!p) return { exists: false };
                  p.scrollTop = 180;
                  const r = p.getBoundingClientRect();
                  return { exists: true, height: Math.round(r.height), scrollTopSet: Math.round(p.scrollTop), scrollHeight: p.scrollHeight };
                })()"""
            )
            assert passage_info["exists"] and passage_info["height"] >= 260, passage_info
            screenshots["mobile_exam_passage"] = await save_shot("mobile_exam_passage")

            await ev(
                """(() => {
                  const btn = Array.from(document.querySelectorAll('[data-testid="mobile-exam-pane-tabs"] button')).find(x => /Câu hỏi/.test(x.innerText || ''));
                  btn?.click();
                })()"""
            )
            await asyncio.sleep(0.45)
            await ev("document.querySelector('[data-testid=\"mobile-qnav-open-btn\"]')?.click()")
            await asyncio.sleep(0.55)
            qnav_open = await ev("Boolean(document.querySelector('[data-testid=\"mobile-qnav-sheet-content\"]'))")
            assert qnav_open, "mobile-qnav-sheet-content did not open"
            screenshots["mobile_exam_qnav_sheet"] = await save_shot("mobile_exam_qnav_sheet")
            await ev("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))")
            await asyncio.sleep(0.35)

            await ev(
                """(() => {
                  const btn = Array.from(document.querySelectorAll('[data-testid="mobile-exam-pane-tabs"] button')).find(x => /Bài đọc/.test(x.innerText || ''));
                  btn?.click();
                })()"""
            )
            await asyncio.sleep(0.45)
            restored_scroll = await ev("document.querySelector('[data-testid=\"exam-passage-pane\"]')?.scrollTop ?? -1")
            exam_mobile_audit = {
                "passage_pane": passage_info,
                "restored_scroll_top": round(float(restored_scroll)),
                "scroll_preserved": restored_scroll >= 100 if passage_info["scrollTopSet"] >= 100 else True,
            }
            assert exam_mobile_audit["scroll_preserved"], f"Passage scrollTop not preserved: {exam_mobile_audit}"

            # 6. Profile Settings V25.2 OTA panel
            await goto(f"{base}/#settings", 0.9)
            ota_ui_audit = await ev(
                """(() => {
                  const sec = document.querySelector('[data-testid="settings-ota-section"]');
                  if (!sec) return { visible: false };
                  sec.scrollIntoView({ behavior: 'instant', block: 'center' });
                  const btn = document.querySelector('[data-testid="ota-check-now-btn"]');
                  btn?.click();
                  const r = sec.getBoundingClientRect();
                  return { visible: r.height > 40, preview: sec.innerText.slice(0, 260) };
                })()"""
            )
            await asyncio.sleep(0.8)
            assert ota_ui_audit["visible"], "settings-ota-section missing on #settings"
            screenshots["mobile_settings_ota"] = await save_shot("mobile_settings_ota")

            await cdp("Page.stopScreencast")
            video_path_str = await save_webm(sc_frames, "zopaglass_android_gesture_proof.webm")

            rt.cancel()

        assert not console_errors, f"Console/JS exceptions: {console_errors}"
        assert not http_failures, f"HTTP 5xx failures: {http_failures}"

        video_file = Path(video_path_str) if video_path_str else (ARTIFACT_VIDEO_DIR / "zopaglass_android_gesture_proof.webm")
        video_bytes = video_file.stat().st_size if video_file.is_file() else 0
        video_sha = hashlib.sha256(video_file.read_bytes()).hexdigest() if video_file.is_file() else ""
        assert video_bytes > 5_000, f"Gesture .webm recording too small or missing: {video_bytes} B"

        now_utc = datetime.now(timezone.utc).isoformat()
        _write_json(
            REPORTS_V24 / "LIQUID_GLASS_MOTION_PARITY.json",
            {
                "schema": "zopalish-v25.1-liquid-glass-parity",
                "generated_at_utc": now_utc,
                "ci_parity": ci_parity,
                "optics": optics_audit,
                "frame_timing": frame_stats,
                "screenshots": screenshots,
                "passed": True,
            },
        )
        _write_json(
            REPORTS_V24 / "ANDROID_GESTURE_E2E.json",
            {
                "schema": "zopalish-v25.1-android-gesture-e2e",
                "generated_at_utc": now_utc,
                "gestures": gesture_audit,
                "exam_mobile_overhaul": exam_mobile_audit,
                "stories_mobile_overhaul": stories_audit,
                "ota_settings_ui": ota_ui_audit,
                "passed": True,
            },
        )
        _write_json(
            REPORTS_V24 / "MOBILE_LAYOUT_REGRESSION.json",
            {
                "schema": "zopalish-v25.2-mobile-layout-regression",
                "generated_at_utc": now_utc,
                "viewport_count": len(VIEWPORT_MATRIX),
                "viewports": viewport_results,
                "font_scales": font_scale_results,
                "console_error_count": len(console_errors),
                "http_5xx_count": len(http_failures),
                "passed": True,
            },
        )
        _write_json(
            VIDEO_MANIFEST_DIR / "MANIFEST.json",
            {
                "schema": "zopalish-v25.1-gesture-video-manifest",
                "generated_at_utc": now_utc,
                "artifact_video_path": str(video_file),
                "bytes": video_bytes,
                "sha256": video_sha,
                "frames_captured": len(sc_frames),
                "note": "Raw .webm stored in Antigravity artifacts outside git repository per repo cleanliness policy.",
            },
        )
        print(
            f"QA_V25_1_LIQUID_AND_MOBILE PASSED: {len(viewport_results)} viewport checks, "
            f"fps={frame_stats.get('estimated_fps')}, video={video_bytes} B"
        )
    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            chrome_proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)


def main() -> None:
    port = _pick_free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ)
    env.setdefault("ALLOW_DEFAULT_JWT_IN_DEV", "1")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_ready(base)
        asyncio.run(run_cdp_qa(base))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
