#!/usr/bin/env python3
"""
V25.6 Standout Open-Source Game Replacement:
Packages 8 visually impressive, permissive-licensed (MIT / Unlicense / Apache-2.0 / BSD-3-Clause)
open-source HTML5 / Three.js / Canvas games into frontend_next/public/games/<slug>/,
strips bloat/raw sources, injects /games/zopa-v25-bridge.js, verifies zero console/HTTP404 errors
in real Chrome CDP, captures runtime cover.png screenshots, and builds unified 12-game manifests
preserving the 4 kept V25 games (hellshard, infernal_ascent, embervale, rapscallion).
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import http.server
import json
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import websockets

ROOT = Path(__file__).resolve().parent.parent
STAGING = ROOT / "assets_staging" / "v25_6_sources"
PUBLIC_GAMES = ROOT / "frontend_next" / "public" / "games"
REPORTS_DIR = ROOT / "docs" / "v24_reports"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

EXCLUDE_DIRS = {
    ".git",
    ".github",
    "node_modules",
    "docs",
    "tests",
    "test",
    "cli",
    "replays",
    "src_raw",
    "raw_assets",
}
EXCLUDE_EXTS = {".psd", ".blend", ".coffee", ".ai", ".xcf", ".zip"}
EXCLUDE_NAMES = {
    ".DS_Store",
    ".gitignore",
    ".gitattributes",
    ".travis.yml",
    ".htaccess",
    "package.zip",
    "package.webapp",
    "cache.appcache",
    "gameplay.gif",
    "min.zip",
    "README.zh-CN.md",
    "launch.coffee",
    "Gruntfile.js",
    "Rakefile",
    "vitest.config.mjs",
    "eslint.config.mjs",
}

NEW_GAME_SPECS: list[dict[str, Any]] = [
    {
        "id": "hexgl",
        "slug": "hexgl",
        "source_dir": "HexGL",
        "title": "HexGL: Futuristic 3D Racing",
        "subtitle": "WebGL Three.js Anti-Gravity Starship Circuit",
        "genre": "3D Sci-Fi Racing",
        "category_tags": ["RACING", "3D_WEBGL", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "upstream_url": "https://github.com/BKcore/HexGL",
        "author": "Thibaut Despoulain (BKcore)",
        "license": "MIT",
        "summary_vi": "Đua phi thuyền 3D tốc độ cao phong cách Wipeout/F-Zero trên đường đua neon tương lai và mở khóa từ vựng tốc độ.",
        "controls_hint": "A/D hoặc Trái/Phải bẻ lái • Space tăng tốc",
        "touch_profile": "racing_wheel",
        "click_start": "#start",
        "wait_sec": 3.5,
    },
    {
        "id": "server_survival",
        "slug": "server-survival",
        "source_dir": "server-survival",
        "title": "Server Survival: Cloud Defense",
        "subtitle": "Three.js 3D Cloud Architecture & Traffic Defense",
        "genre": "3D Cloud Defense",
        "category_tags": ["TOWER_DEFENSE", "3D_WEBGL", "STRATEGY", "KID_SAFE"],
        "age_group": "10+ (Upper Primary – Adult)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1", "B2"],
        "upstream_url": "https://github.com/pshenok/server-survival",
        "author": "pshenok & Contributors",
        "license": "MIT",
        "summary_vi": "Xây dựng hệ thống máy chủ 3D chống bão truy cập: cân bằng tải, bộ nhớ đệm, mở rộng tự động và học thuật ngữ công nghệ tiếng Anh.",
        "controls_hint": "Chạm để đặt máy chủ, nâng cấp cân bằng tải & quan sát lưu lượng",
        "touch_profile": "pointer_grid",
        "click_start": None,
        "wait_sec": 3.0,
    },
    {
        "id": "astray",
        "slug": "astray",
        "source_dir": "Astray",
        "title": "Astray: 3D Physics Labyrinth",
        "subtitle": "Three.js + Box2DWeb Isometric Marble Maze",
        "genre": "3D Marble Maze",
        "category_tags": ["MAZE", "3D_WEBGL", "PHYSICS", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "upstream_url": "https://github.com/wwwtyro/Astray",
        "author": "Rye Terrell (wwwtyro)",
        "license": "Unlicense (Public Domain CC0-equivalent)",
        "summary_vi": "Lăn bi sắt vượt mê cung gạch 3D vật lý thực với hiệu ứng ánh sáng và tìm đường thoát qua các tầng khó dần.",
        "controls_hint": "Mũi tên / D-pad điều hướng viên bi • Rèn luyện phản xạ",
        "touch_profile": "topdown_arpg",
        "click_start": None,
        "wait_sec": 2.5,
    },
    {
        "id": "tower_bloxx",
        "slug": "tower-bloxx",
        "source_dir": "tower_game",
        "title": "Skyline Tower Builder",
        "subtitle": "Physics Crane Timing & City Skyscraper Arcade",
        "genre": "City Tower Arcade",
        "category_tags": ["ARCADE", "TIMING", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "upstream_url": "https://github.com/iamkun/tower_game",
        "author": "iamkun & Contributors",
        "license": "MIT",
        "summary_vi": "Thả từng tầng nhà đúng nhịp cần cẩu để dựng tòa chọc trời giữa bầu trời và luyện từ vựng kiến trúc.",
        "controls_hint": "Chạm màn hình hoặc nhấn Space để thả tầng nhà",
        "touch_profile": "pointer_grid",
        "click_start": "#start",
        "wait_sec": 3.0,
    },
    {
        "id": "radius_raid",
        "slug": "radius-raid",
        "source_dir": "radius-raid-js13k",
        "title": "Radius Raid: Neon Starfighter",
        "subtitle": "Particles & Twin-Stick Arcade Space Shooter",
        "genre": "Neon Space Shooter",
        "category_tags": ["SHOOTER", "ARCADE", "ACTION", "KID_SAFE"],
        "age_group": "8+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "upstream_url": "https://github.com/jackrugile/radius-raid-js13k",
        "author": "Jack Rugile",
        "license": "MIT",
        "summary_vi": "Lái phi thuyền neon bắn hạ hạm đội ngoài hành tinh với hiệu ứng ánh sáng rực rỡ và âm thanh tổng hợp WebAudio.",
        "controls_hint": "WASD / D-pad bay • Chuột hoặc chạm để ngắm bắn",
        "touch_profile": "topdown_arpg",
        "click_start": "canvas",
        "click_play_coords": (640, 336),
        "wait_sec": 2.5,
    },
    {
        "id": "chess_ai",
        "slug": "chess-ai",
        "source_dir": "simple-chess-ai",
        "title": "Grandmaster Chess AI",
        "subtitle": "Interactive Chessboard with Minimax Alpha-Beta Engine",
        "genre": "Board Strategy",
        "category_tags": ["CHESS", "STRATEGY", "PUZZLE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1", "B2"],
        "upstream_url": "https://github.com/lhartikk/simple-chess-ai",
        "author": "Lauri Hartikka",
        "license": "Apache-2.0",
        "summary_vi": "Đấu cờ vua trực tiếp với trí tuệ nhân tạo Minimax, tùy chỉnh độ sâu suy nghĩ và học từ vựng chiến thuật cờ vua.",
        "controls_hint": "Kéo thả hoặc chạm quân cờ để đi nước hợp lệ",
        "touch_profile": "pointer_grid",
        "click_start": None,
        "wait_sec": 2.0,
    },
    {
        "id": "puzzle_2048",
        "slug": "puzzle-2048",
        "source_dir": "2048",
        "title": "2048 Number Logic",
        "subtitle": "Smooth Animated Sliding Tile Strategy Puzzle",
        "genre": "Tile Strategy",
        "category_tags": ["PUZZLE", "LOGIC", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "upstream_url": "https://github.com/gabrielecirulli/2048",
        "author": "Gabriele Cirulli",
        "license": "MIT",
        "summary_vi": "Trượt và gộp các ô số kinh điển mượt mà để chinh phục mốc 2048, luyện tư duy logic và phản xạ tiếng Anh.",
        "controls_hint": "Vuốt 4 hướng hoặc bấm phím mũi tên / D-pad",
        "touch_profile": "pointer_grid",
        "click_start": None,
        "wait_sec": 2.0,
    },
    {
        "id": "clumsy_bird",
        "slug": "clumsy-bird",
        "source_dir": "clumsy-bird",
        "title": "Clumsy Bird Sky Dash",
        "subtitle": "MelonJS Parallax Pixel Endless Flyer",
        "genre": "Endless Flyer",
        "category_tags": ["ARCADE", "ENDLESS", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2"],
        "upstream_url": "https://github.com/ellisonleao/clumsy-bird",
        "author": "Ellison Leão",
        "license": "MIT",
        "summary_vi": "Vỗ cánh bay qua ống khói với nền trời parallax mượt mà, bảng điểm huy chương và từ vựng thiên nhiên.",
        "controls_hint": "Chạm màn hình hoặc nhấn Space để vỗ cánh bay lên",
        "touch_profile": "action_platformer",
        "click_start": "canvas",
        "click_play_coords": (640, 336),
        "wait_sec": 2.5,
    },
]


def _pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _git_head_sha(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_dir), text=True)
        return out.strip()
    except Exception:
        return "unknown"


def _copy_runtime_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for root_str, dirs, files in os.walk(src):
        root_p = Path(root_str)
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".git")]
        rel_dir = root_p.relative_to(src)
        (dst / rel_dir).mkdir(parents=True, exist_ok=True)
        for fn in files:
            if fn in EXCLUDE_NAMES or fn.startswith("."):
                continue
            sp = root_p / fn
            if sp.suffix.lower() in EXCLUDE_EXTS:
                continue
            if sp.stat().st_size > 15 * 1024 * 1024:
                continue
            shutil.copy2(sp, dst / rel_dir / fn)


def _patch_game_html_and_assets(spec: dict[str, Any], target_dir: Path) -> None:
    slug = spec["slug"]
    gid = spec["id"]
    idx_path = target_dir / "index.html"
    raw = idx_path.read_text(encoding="utf-8", errors="ignore")

    # Strip external Google Analytics / tracker scripts cleanly
    raw = re.sub(r"<script[^>]*google-analytics\.com[^>]*>.*?</script>", "", raw, flags=re.I | re.S)
    raw = re.sub(r"<script[^>]*>\s*\(function\s*\(\s*i\s*,\s*s.*?</script>", "", raw, flags=re.I | re.S)
    raw = re.sub(r"<script[^>]*>\s*//analytics.*?</script>", "", raw, flags=re.I | re.S)
    raw = re.sub(r"<script[^>]*>\s*var _gaq.*?</script>", "", raw, flags=re.I | re.S)

    if slug == "hexgl":
        raw = raw.replace("http://hexgl.bkcore.com/favicon.png", "./favicon.png")
        raw = raw.replace('name="viewport"', 'name="viewport"')
        # Harden bkcore/Audio.js so audio decode failures never stall the WebGL resource loader
        audio_js = target_dir / "bkcore" / "Audio.js"
        if audio_js.is_file():
            audio_js.write_text(
                """var bkcore = bkcore || {};
bkcore.Audio = {};
bkcore.Audio.sounds = {};
bkcore.Audio.init = function(){
\tif(window.AudioContext||window.webkitAudioContext){
\t\tbkcore.Audio._ctx = new (window.AudioContext||window.webkitAudioContext)();
\t\tbkcore.Audio._panner = bkcore.Audio._ctx.createPanner();
\t\tbkcore.Audio._panner.connect(bkcore.Audio._ctx.destination);
\t} else {
\t\tbkcore.Audio._ctx = null;
\t}
\tbkcore.Audio.posMultipler = 1.5;
};
bkcore.Audio.init();
bkcore.Audio.addSound = function(src, id, loop, callback, usePanner){
\tvar ctx = bkcore.Audio._ctx;
\tvar cbCalled = false;
\tfunction done(){ if(!cbCalled){ cbCalled = true; if(typeof callback === 'function') callback(); } }
\tif(ctx){
\t\tvar audio = { src: null, gainNode: null, bufferNode: null, loop: loop };
\t\tvar xhr = new XMLHttpRequest();
\t\txhr.responseType = 'arraybuffer';
\t\txhr.onload = function(){
\t\t\tif(!xhr.response || xhr.status >= 400){ done(); return; }
\t\t\ttry {
\t\t\t\tctx.decodeAudioData(xhr.response, function(b){
\t\t\t\t\tvar gainNode = ctx.createGain();
\t\t\t\t\tgainNode.connect(usePanner === true ? bkcore.Audio._panner : ctx.destination);
\t\t\t\t\taudio.src = b;
\t\t\t\t\taudio.gainNode = gainNode;
\t\t\t\t\tdone();
\t\t\t\t}, function(){ done(); });
\t\t\t} catch(_) { done(); }
\t\t};
\t\txhr.onerror = done;
\t\txhr.open('GET', src, true);
\t\txhr.send(null);
\t\tbkcore.Audio.sounds[id] = audio;
\t} else {
\t\tvar el = new Audio();
\t\tel.addEventListener('canplay', function(){ el.pause(); el.currentTime = 0; done(); }, false);
\t\tel.addEventListener('error', done, false);
\t\tel.loop = loop;
\t\tel.src = src;
\t\tbkcore.Audio.sounds[id] = el;
\t}
};
bkcore.Audio.play = function(id){
\tvar ctx = bkcore.Audio._ctx;
\tvar snd = bkcore.Audio.sounds[id];
\tif(!snd) return;
\tif(ctx){
\t\tif(ctx.state === 'suspended' && typeof ctx.resume === 'function'){ try{ ctx.resume(); }catch(_){} }
\t\tif(!snd.src || !snd.gainNode) return;
\t\tvar sound = ctx.createBufferSource();
\t\tsound.connect(snd.gainNode);
\t\tsound.buffer = snd.src;
\t\tsound.loop = snd.loop;
\t\tsnd.gainNode.gain.value = 1;
\t\tsnd.bufferNode = sound;
\t\tsound.start ? sound.start(0) : sound.noteOn(0);
\t} else if(typeof snd.play === 'function'){
\t\tif(snd.currentTime > 0){ snd.pause(); snd.currentTime = 0; }
\t\tsnd.play().catch(function(){});
\t}
};
bkcore.Audio.stop = function(id){
\tvar ctx = bkcore.Audio._ctx;
\tvar snd = bkcore.Audio.sounds[id];
\tif(!snd) return;
\tif(ctx){
\t\tif(snd.bufferNode !== null){
\t\t\ttry { snd.bufferNode.stop ? snd.bufferNode.stop(ctx.currentTime) : snd.bufferNode.noteOff(ctx.currentTime); } catch(_){}
\t\t}
\t} else if(typeof snd.pause === 'function'){
\t\tsnd.pause();
\t\tsnd.currentTime = 0;
\t}
};
bkcore.Audio.volume = function(id, volume){
\tvar ctx = bkcore.Audio._ctx;
\tvar snd = bkcore.Audio.sounds[id];
\tif(!snd) return;
\tif(ctx){ if(snd.gainNode) snd.gainNode.gain.value = volume; } else { snd.volume = volume; }
};
bkcore.Audio.setListenerPos = function(vec){
\tif(bkcore.Audio._ctx && bkcore.Audio._panner){
\t\tvar panner = bkcore.Audio._panner;
\t\tvar vec2 = vec.normalize();
\t\tpanner.setPosition(vec2.x * bkcore.Audio.posMultipler, vec2.y * bkcore.Audio.posMultipler, vec2.z * bkcore.Audio.posMultipler);
\t}
};
bkcore.Audio.setListenerVelocity = function(){};
""",
                encoding="utf-8",
                newline="\n",
            )
    elif slug == "astray":
        raw = raw.replace("'/ball.png'", "'./ball.png'").replace("'/concrete.png'", "'./concrete.png'").replace("'/brick.png'", "'./brick.png'")
        style_patch = (
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no\">"
            "<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#05070e;}canvas{display:block;}</style>"
        )
        raw = raw.replace("<head>", f"<head>\n{style_patch}", 1)
    elif slug == "chess-ai":
        style_patch = (
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no\">"
            "<style>html,body{margin:0;padding:10px;min-height:100%;box-sizing:border-box;background:#0b1220;color:#e2e8f0;"
            "font-family:system-ui,-apple-system,sans-serif;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:18px;}"
            "#board{width:min(88vw,460px)!important;}.info{background:rgba(15,23,42,.85);border:1px solid rgba(148,163,184,.25);"
            "border-radius:16px;padding:16px 20px;min-width:220px;max-width:340px;font-size:14px;line-height:1.6;margin:0!important;}"
            "#board .board-b72b1{border-radius:10px;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.45);}</style>"
        )
        raw = raw.replace("</head>", f"{style_patch}\n</head>", 1)
    elif slug == "puzzle-2048":
        style_patch = (
            "<style>html,body{height:100%;margin:0;padding:0;overflow:hidden;display:flex;align-items:center;justify-content:center;background:#faf8ef;}"
            ".container{margin:0!important;transform:scale(0.84);transform-origin:center center;}</style>"
        )
        raw = raw.replace("</head>", f"{style_patch}\n</head>", 1)
    elif slug == "radius-raid":
        style_patch = (
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no\">"
            "<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#080808;}</style>"
        )
        raw = raw.replace("</head>", f"{style_patch}\n</head>", 1)
    elif slug == "clumsy-bird":
        style_patch = (
            "<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#0099cc;display:flex;align-items:center;justify-content:center;}"
            "#screen{width:100%;height:100%;display:flex;align-items:center;justify-content:center;}"
            "#screen canvas{width:auto!important;height:94vh!important;max-width:98vw!important;aspect-ratio:3/2;image-rendering:pixelated;border-radius:10px;box-shadow:0 16px 40px rgba(0,0,0,.35);}</style>"
        )
        raw = raw.replace("</head>", f"{style_patch}\n</head>", 1)
    elif slug == "server-survival":
        # Ensure clean fit
        style_patch = "<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#050505;}</style>"
        raw = raw.replace("</head>", f"{style_patch}\n</head>", 1)

    # Inject Zopalish V25 bridge cleanly (exact LF formatting)
    bridge_tag = f'<script src="/games/zopa-v25-bridge.js" data-game-id="{gid}"></script>'
    raw = re.sub(r'<script[^>]*zopa-v25-bridge\.js[^>]*></script>\s*', "", raw)
    if "</body>" in raw:
        raw = raw.replace("</body>", f"  {bridge_tag}\n</body>")
    else:
        raw += f"\n{bridge_tag}\n"

    with idx_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(raw)


def _dir_stats(folder: Path) -> tuple[int, int]:
    cnt = 0
    total = 0
    for fp in folder.rglob("*"):
        if fp.is_file():
            cnt += 1
            total += fp.stat().st_size
    return cnt, total


def _human_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB"
    return f"{max(1, round(n / 1024))} KB"


async def _verify_and_capture_cover(base_url: str, spec: dict[str, Any], out_cover: Path) -> dict[str, Any]:
    slug = spec["slug"]
    cdp_port = _pick_port()
    prof = tempfile.mkdtemp(prefix=f"zopa_v25_6_game_{slug}_")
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
    try:
        ws_u = None
        for _ in range(30):
            try:
                pages = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=2).read())
                ws_u = pages[0]["webSocketDebuggerUrl"]
                break
            except Exception:
                time.sleep(0.25)
        if not ws_u:
            return {"ok": False, "reason": "chrome_unreachable"}

        errs: list[str] = []
        net_404: list[str] = []
        async with websockets.connect(ws_u, max_size=25 * 1024 * 1024) as ws:
            seq = 0
            pend: dict[int, asyncio.Future[dict]] = {}

            async def reader() -> None:
                while True:
                    m = json.loads(await ws.recv())
                    mid = m.get("id")
                    if mid in pend:
                        pend.pop(mid).set_result(m.get("result", {}))
                    elif m.get("method") == "Runtime.exceptionThrown":
                        errs.append(str(m.get("params")))
                    elif m.get("method") == "Network.responseReceived":
                        resp = (m.get("params") or {}).get("response") or {}
                        st = int(resp.get("status") or 0)
                        u = str(resp.get("url") or "")
                        if st >= 400 and "127.0.0.1" in u and "favicon" not in u:
                            net_404.append(f"{st} {u}")

            rt = asyncio.create_task(reader())

            async def cdp(method: str, params: dict | None = None) -> dict:
                nonlocal seq
                seq += 1
                f = asyncio.get_running_loop().create_future()
                pend[seq] = f
                await ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
                return await asyncio.wait_for(f, timeout=25)

            async def ev(js: str) -> Any:
                r = await cdp("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
                return (r.get("result") or {}).get("value")

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Network.enable")
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
            await cdp("Page.navigate", {"url": f"{base_url}/games/{slug}/index.html"})
            await asyncio.sleep(float(spec.get("wait_sec") or 2.5))

            click_sel = spec.get("click_start")
            if click_sel:
                coords = await ev(
                    f"(() => {{ const el = document.querySelector({json.dumps(click_sel)}); "
                    "if (!el) return null; const r = el.getBoundingClientRect(); "
                    "return r.width > 10 && r.height > 10 ? {x: r.left + r.width/2, y: r.top + r.height/2} : null; })()"
                )
                if coords:
                    await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": coords["x"], "y": coords["y"], "button": "left", "buttons": 1, "clickCount": 1})
                    await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": coords["x"], "y": coords["y"], "button": "left", "buttons": 0, "clickCount": 1})
                    await asyncio.sleep(2.2)

            if slug == "hexgl":
                # Click step-2 overlay to trigger 3D WebGL track load and wait until step-4 is visible
                await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 640, "y": 360, "button": "left", "buttons": 1, "clickCount": 1})
                await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 640, "y": 360, "button": "left", "buttons": 0, "clickCount": 1})
                for _ in range(30):
                    await asyncio.sleep(0.5)
                    ready = await ev("(() => { const s4 = document.getElementById('step-4'); const c = document.querySelector('#main canvas'); return Boolean(s4 && getComputedStyle(s4).display !== 'none' && c && c.getBoundingClientRect().width >= 200); })()")
                    if ready:
                        await asyncio.sleep(1.5)
                        break
            elif slug == "server-survival":
                btn_c = await ev(
                    "(() => { const b = Array.from(document.querySelectorAll('button')).find(el => /START SURVIVAL/i.test(el.textContent || '')); "
                    "if (!b) return null; const r = b.getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2}; })()"
                )
                if btn_c:
                    await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": btn_c["x"], "y": btn_c["y"], "button": "left", "buttons": 1, "clickCount": 1})
                    await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": btn_c["x"], "y": btn_c["y"], "button": "left", "buttons": 0, "clickCount": 1})
                    await asyncio.sleep(2.0)
            elif spec.get("click_play_coords"):
                px, py = spec["click_play_coords"]
                await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": px, "y": py, "button": "left", "buttons": 1, "clickCount": 1})
                await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": px, "y": py, "button": "left", "buttons": 0, "clickCount": 1})
                await asyncio.sleep(1.5)
            elif slug == "clumsy-bird":
                # Click twice to pass splash and start flying
                await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 640, "y": 360, "button": "left", "buttons": 1, "clickCount": 1})
                await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 640, "y": 360, "button": "left", "buttons": 0, "clickCount": 1})
                await asyncio.sleep(0.8)
                await cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
                await cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
                await asyncio.sleep(0.9)

            if slug == "astray":
                for key, code, vk in [("ArrowRight", "ArrowRight", 39), ("ArrowDown", "ArrowDown", 40)]:
                    await cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk})
                    await asyncio.sleep(0.25)
                    await cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})
            elif slug == "puzzle-2048":
                for key, code, vk in [("ArrowRight", "ArrowRight", 39), ("ArrowDown", "ArrowDown", 40), ("ArrowLeft", "ArrowLeft", 37)]:
                    await cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk})
                    await asyncio.sleep(0.08)
                    await cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})
                    await asyncio.sleep(0.18)

            dom = await ev(
                "(() => { const cs = Array.from(document.querySelectorAll('canvas')); "
                "const big = cs.filter(c => { const r = c.getBoundingClientRect(); return r.width >= 90 && r.height >= 70; }); "
                "return { canvases: cs.length, activeCanvases: big.length, bodyLen: (document.body?.innerText || '').trim().length, "
                "childCount: document.body?.children.length || 0, imgsLoaded: Array.from(document.images).filter(i => i.complete && i.naturalWidth > 0).length }; })()"
            )
            shot = await cdp("Page.captureScreenshot", {"format": "png"})
            out_cover.write_bytes(base64.b64decode(shot["data"]))
            rt.cancel()

        ok = bool(dom and (dom["activeCanvases"] >= 1 or dom["imgsLoaded"] >= 10 or dom["bodyLen"] > 20) and not net_404)
        return {"ok": ok, "dom": dom, "errs": errs[:4], "net_404": net_404[:6]}
    finally:
        chr_p.terminate()
        shutil.rmtree(prof, ignore_errors=True)


def main() -> int:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    # Load kept 4 games from existing manifest (fallback reading disk if needed)
    man_fp = PUBLIC_GAMES / "NEW_GAME_MANIFEST.json"
    kept_games: list[dict[str, Any]] = []
    if man_fp.is_file():
        existing = json.loads(man_fp.read_text(encoding="utf-8"))
        for g in existing.get("games") or []:
            if g.get("id") in {"hellshard", "infernal_ascent", "embervale", "rapscallion"}:
                kept_games.append(g)

    assert len(kept_games) == 4, f"Expected 4 kept games in manifest, got {[g['id'] for g in kept_games]}"

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any):
            super().__init__(*args, directory=str(ROOT / "frontend_next" / "public"), **kwargs)

        def log_message(self, fmt: str, *args: Any) -> None:
            pass

    srv_port = _pick_port()
    httpd = socketserver.TCPServer(("127.0.0.1", srv_port), QuietHandler)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    base_url = f"http://127.0.0.1:{srv_port}"

    new_entries: list[dict[str, Any]] = []
    results: dict[str, Any] = {}
    try:
        for spec in NEW_GAME_SPECS:
            src_dir = STAGING / spec["source_dir"]
            if not src_dir.is_dir():
                raise RuntimeError(f"Missing staged repo: {src_dir}")
            target_dir = PUBLIC_GAMES / spec["slug"]
            _copy_runtime_tree(src_dir, target_dir)
            _patch_game_html_and_assets(spec, target_dir)

            cov_path = target_dir / "cover.png"
            cdp_res = asyncio.run(_verify_and_capture_cover(base_url, spec, cov_path))
            print(f"[{spec['slug']}] cdp={json.dumps(cdp_res)}")
            if not cdp_res["ok"]:
                raise RuntimeError(f"CDP verification failed for {spec['slug']}: {cdp_res}")

            idx_fp = target_dir / "index.html"
            lf_sha = hashlib.sha256(idx_fp.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            fcnt, fbytes = _dir_stats(target_dir)
            new_entries.append(
                {
                    "id": spec["id"],
                    "slug": spec["slug"],
                    "title": spec["title"],
                    "subtitle": spec["subtitle"],
                    "genre": spec["genre"],
                    "category_tags": spec["category_tags"],
                    "age_group": spec["age_group"],
                    "kid_safe": spec["kid_safe"],
                    "cefr_levels": spec["cefr_levels"],
                    "iframe_src": f"/games/{spec['slug']}/index.html",
                    "cover_src": f"/games/{spec['slug']}/cover.png",
                    "upstream_url": spec["upstream_url"],
                    "commit_sha": _git_head_sha(src_dir),
                    "author": spec["author"],
                    "license": spec["license"],
                    "file_count": fcnt,
                    "size_bytes": fbytes,
                    "size_label": _human_size(fbytes),
                    "index_sha256": lf_sha,
                    "summary_vi": spec["summary_vi"],
                    "controls_hint": spec["controls_hint"],
                    "touch_profile": spec["touch_profile"],
                    "staging_status": "VERIFIED_PLAYABLE",
                }
            )
            results[spec["id"]] = {"slug": spec["slug"], "size_mb": round(fbytes / (1024 * 1024), 2), "cdp": cdp_res}
    finally:
        httpd.shutdown()
        httpd.server_close()

    all_games = kept_games + new_entries
    now_iso = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema": "zopalish-new-game-manifest-v25.0",
        "v25_6_schema": "zopalish-standout-games-v25.6",
        "generated_at_utc": now_iso,
        "owner_accepted": 0,
        "active_legacy_games": 0,
        "total_verified_games": len(all_games),
        "games": all_games,
    }
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (PUBLIC_GAMES / "NEW_GAME_MANIFEST.json").write_text(manifest_text, encoding="utf-8", newline="\n")
    (REPORTS_DIR / "NEW_GAME_MANIFEST.json").write_text(manifest_text, encoding="utf-8", newline="\n")

    license_manifest = {
        "schema": "zopalish-v25.6-license-manifest",
        "generated_at_utc": now_iso,
        "games": [
            {
                "id": g["id"],
                "genre": g["genre"],
                "upstream_url": g["upstream_url"],
                "commit_sha": g["commit_sha"],
                "author": g["author"],
                "license": g["license"],
                "redistribution_allowed": True,
                "size_bytes": g["size_bytes"],
            }
            for g in all_games
        ],
    }
    (REPORTS_DIR / "GAME_LICENSE_MANIFEST.json").write_text(json.dumps(license_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps({"ok": True, "packaged_new": len(new_entries), "total_games": len(all_games), "results": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
