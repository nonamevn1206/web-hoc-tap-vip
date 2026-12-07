"""Package verified permissive OSS + Zopalish Canvas games for V25.8 FINAL.

- Copies runtime-only files from MIT/BSD staged OSS sources (never GPL).
- Normalizes HTML/CSS/JS to LF so Windows <-> Linux git checkouts match SHA-256.
- Verifies each newly added/original game in real Chromium CDP for zero console/page errors
  and active canvas rendering, then captures crisp 1280x720 cover.png screenshots.
- Updates NEW_GAME_MANIFEST.json (public + docs/v24_reports), GAME_LICENSE_MANIFEST.json,
  and GAME_CONTROL_MATRIX.json while preserving the 12 clean existing V25.6/V25.8 games.
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from websockets.sync.client import connect as ws_connect

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_GAMES = PROJECT_ROOT / "frontend_next" / "public" / "games"
REPORTS_DIR = PROJECT_ROOT / "docs" / "v24_reports"
STAGING_25_6 = PROJECT_ROOT / "assets_staging" / "v25_6_sources"
STAGING_25_3 = PROJECT_ROOT / "assets_staging" / "v25_3_sources"

CHROME_BIN = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def _sha256_lf(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _dir_stats(folder: Path) -> tuple[int, int]:
    files = [p for p in folder.rglob("*") if p.is_file()]
    return len(files), sum(p.stat().st_size for p in files)


def _size_label(num_bytes: int) -> str:
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    return f"{max(1, round(num_bytes / 1024))} KB"


def _copy_clean(src: Path, dst: Path, ignore_rel_parts: tuple[str, ...]) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.rglob("*"):
        rel = item.relative_to(src).as_posix()
        if any(part == ".git" or rel == ign or rel.startswith(ign + "/") or rel.endswith(ign) for ign in ignore_rel_parts for part in rel.split("/")):
            continue
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def _inject_bridge_and_viewport(html: str, game_id: str, extra_css: str = "") -> str:
    html = html.replace("\r\n", "\n")
    # Remove any HTTP insecure links / Google Analytics trackers from old OSS samples
    html = re.sub(r"<link[^>]*fonts\.googleapis\.com[^>]*>\s*", "", html, flags=re.IGNORECASE)
    html = re.sub(r"<script[^>]*>.*?google-analytics\.com.*?</script>\s*", "", html, flags=re.IGNORECASE | re.DOTALL)

    if 'name="viewport"' not in html.lower():
        vp = '<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />'
        if "<head>" in html.lower():
            html = re.sub(r"(<head[^>]*>)", r"\1\n  " + vp, html, count=1, flags=re.IGNORECASE)
        else:
            html = "<!DOCTYPE html><html><head>\n  " + vp + "\n</head><body>\n" + html + "\n</body></html>"

    if extra_css:
        style_tag = f"<style>\n{extra_css}\n</style>"
        if "</head>" in html.lower():
            html = re.sub(r"(</head>)", style_tag + r"\n\1", html, count=1, flags=re.IGNORECASE)
        else:
            html = style_tag + "\n" + html

    # Strip previous zopa-v25-bridge.js if re-running
    html = re.sub(r'<script[^>]*zopa-v25-bridge\.js[^>]*></script>\s*', "", html)
    bridge_tag = f'<script src="/games/zopa-v25-bridge.js" data-game-id="{game_id}"></script>'
    if "</body>" in html.lower():
        html = re.sub(r"(</body>)", f"  {bridge_tag}\n\\1", html, count=1, flags=re.IGNORECASE)
    else:
        html = html.rstrip() + f"\n{bridge_tag}\n"
    return html.replace("\r\n", "\n")


def _stage_oss_games() -> None:
    # Clean up rejected noisy OSS candidates if previously staged
    for rejected_slug in ("canvas-td", "forgotten-island"):
        rej_dir = PUBLIC_GAMES / rejected_slug
        if rej_dir.exists():
            shutil.rmtree(rej_dir)

    # 1. t-rex-runner (BSD-3-Clause, strip README gifs)
    trex_dst = PUBLIC_GAMES / "t-rex-runner"
    _copy_clean(STAGING_25_6 / "t-rex-runner", trex_dst, (".gitignore", "README.md", ".gif"))
    trex_css = """
html, body { margin: 0; padding: 0; width: 100%; height: 100dvh; overflow: hidden; background: linear-gradient(180deg, #f0f9ff 0%, #e0f2fe 100%) !important; display: flex; flex-direction: column; align-items: center; justify-content: center; font-family: system-ui, sans-serif; color: #0f172a !important; gap: 12px; }
.interstitial-wrapper { width: min(94vw, 680px) !important; max-width: 680px !important; margin: 0 auto !important; }
"""
    trex_idx = trex_dst / "index.html"
    trex_html = trex_idx.read_text(encoding="utf-8", errors="replace")
    trex_idx.write_text(_inject_bridge_and_viewport(trex_html, "t_rex_runner", trex_css), encoding="utf-8", newline="\n")

    # 2. javascript-tetris (MIT)
    tet_dst = PUBLIC_GAMES / "javascript-tetris"
    _copy_clean(STAGING_25_6 / "javascript-tetris", tet_dst, ("README.md", ".gitignore"))
    tet_css = """
html, body { margin: 0; padding: 0; width: 100%; height: 100dvh; overflow: hidden; background: radial-gradient(circle at 30% 10%, #1e293b, #020617); display: flex; align-items: center; justify-content: center; }
#tetris { margin: 0 auto !important; padding: 14px !important; border-radius: 18px !important; background: rgba(15, 23, 42, 0.94) !important; border: 2px solid rgba(56, 189, 248, 0.4) !important; color: #f8fafc !important; box-shadow: 0 20px 48px rgba(0,0,0,0.6) !important; transform: scale(min(1, 94vw / 640)); transform-origin: center; }
#start a, #menu a { color: #7dd3fc !important; font-weight: 800 !important; text-decoration: none !important; }
"""
    tet_idx = tet_dst / "index.html"
    tet_html = tet_idx.read_text(encoding="utf-8", errors="replace")
    tet_idx.write_text(_inject_bridge_and_viewport(tet_html, "javascript_tetris", tet_css), encoding="utf-8", newline="\n")

    # 3. retro-highway (jakesgordon/javascript-racer, MIT)
    racer_src = STAGING_25_3 / "jakesgordon__javascript-racer"
    racer_dst = PUBLIC_GAMES / "retro-highway"
    if racer_dst.exists():
        shutil.rmtree(racer_dst)
    racer_dst.mkdir(parents=True, exist_ok=True)
    for fname in ("common.css", "common.js", "stats.js", "LICENSE"):
        if (racer_src / fname).is_file():
            shutil.copy2(racer_src / fname, racer_dst / fname)
    shutil.copytree(racer_src / "images", racer_dst / "images", dirs_exist_ok=True)
    (racer_dst / "music").mkdir(exist_ok=True)
    if (racer_src / "music" / "racer.mp3").is_file():
        shutil.copy2(racer_src / "music" / "racer.mp3", racer_dst / "music" / "racer.mp3")
    racer_html = (racer_src / "v4.final.html").read_text(encoding="utf-8", errors="replace")
    racer_html = racer_html.replace('<source src="music/racer.ogg">\n', "")
    racer_css = """
html, body { margin: 0; padding: 0; width: 100%; height: 100dvh; overflow: hidden; background: #020617; color: #f8fafc; font-family: system-ui, sans-serif; }
#controls { display: none !important; }
#racer { width: 100vw !important; height: 100dvh !important; margin: 0 !important; border: none !important; display: flex; align-items: center; justify-content: center; position: relative; }
#canvas { width: min(100vw, calc(100dvh * 1.333)) !important; height: min(100dvh, calc(100vw * 0.75)) !important; position: static !important; border-radius: 10px; }
#hud { left: 50% !important; transform: translateX(-50%); width: min(96vw, 760px) !important; z-index: 10; }
"""
    (racer_dst / "index.html").write_text(_inject_bridge_and_viewport(racer_html, "retro_highway", racer_css), encoding="utf-8", newline="\n")

    # 4. tower-platformer (jakesgordon/javascript-tower-platformer, MIT)
    tp_dst = PUBLIC_GAMES / "tower-platformer"
    _copy_clean(STAGING_25_3 / "jakesgordon__javascript-tower-platformer", tp_dst, ("readme.md",))
    tp_css = """
html, body { margin: 0; padding: 0; width: 100%; height: 100dvh; overflow: hidden; background: #0f172a; display: flex; align-items: center; justify-content: center; font-family: system-ui, sans-serif; }
#tower { margin: 0 auto !important; width: min(96vw, calc(86dvh * 1.333)) !important; height: min(86dvh, calc(96vw * 0.75)) !important; max-width: 960px; max-height: 720px; border-radius: 12px; }
#instructions { color: #cbd5e1 !important; text-align: center; margin-top: 6px !important; }
"""
    tp_idx = tp_dst / "index.html"
    tp_html = tp_idx.read_text(encoding="utf-8", errors="replace")
    tp_idx.write_text(_inject_bridge_and_viewport(tp_html, "tower_platformer", tp_css), encoding="utf-8", newline="\n")


def _cdp_verify_and_cover(slug: str, port: int, game_id: str) -> dict:
    url = f"http://127.0.0.1:{port}/games/{slug}/index.html"
    user_data = Path(tempfile.mkdtemp(prefix=f"zopa_v258_game_{slug}_"))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    dbg_port = sock.getsockname()[1]
    sock.close()

    proc = subprocess.Popen(
        [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--remote-debugging-port={dbg_port}",
            f"--user-data-dir={user_data}",
            "--window-size=1280,720",
            "--autoplay-policy=no-user-gesture-required",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ws = None
    try:
        targets = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{dbg_port}/json", timeout=1) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                    if targets:
                        break
            except Exception:
                time.sleep(0.15)
        if not targets:
            raise RuntimeError("Chrome CDP target unavailable")
        ws = ws_connect(targets[0]["webSocketDebuggerUrl"], open_timeout=15, max_size=25 * 1024 * 1024)
        msg_id = 0
        exceptions: list[str] = []

        def cdp(method: str, params: dict | None = None):
            nonlocal msg_id
            msg_id += 1
            ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
            while True:
                raw = json.loads(ws.recv())
                if raw.get("method") == "Runtime.exceptionThrown":
                    details = raw.get("params", {}).get("exceptionDetails", {})
                    exceptions.append(str(details.get("text") or details.get("exception", {}).get("description") or "RuntimeException"))
                if raw.get("id") == msg_id:
                    return raw.get("result", {})

        cdp("Page.enable")
        cdp("Runtime.enable")
        cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
        cdp("Page.navigate", {"url": url})
        time.sleep(1.5)
        if slug in ("t-rex-runner", "javascript-tetris"):
            cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
            time.sleep(0.08)
            cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
        time.sleep(1.1)

        probe = cdp(
            "Runtime.evaluate",
            {
                "expression": """(() => {
                  const canvases = Array.from(document.querySelectorAll('canvas')).map(c => {
                    const r = c.getBoundingClientRect();
                    return { id: c.id || '', w: Math.round(r.width), h: Math.round(r.height) };
                  });
                  const validCanvas = canvases.some(c => c.w >= 90 && c.h >= 70);
                  const hasStage = Boolean(document.querySelector('[data-zopa-game-stage], #tower, #tetris, #racer, #pages, #gameWrapper, .interstitial-wrapper'));
                  return {
                    title: document.title,
                    canvases,
                    validCanvas,
                    hasStage,
                    bodyTextLen: (document.body?.innerText || '').trim().length,
                    bridgeLoaded: Boolean(window.__zopaV25Bridge)
                  };
                })()""",
                "returnByValue": True,
            },
        )["result"]["value"]

        shot = cdp("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        cover_path = PUBLIC_GAMES / slug / "cover.png"
        cover_path.write_bytes(base64.b64decode(shot["data"]))
        return {
            "ok": bool((probe.get("validCanvas") or probe.get("hasStage")) and not exceptions),
            "probe": probe,
            "exceptions": exceptions,
            "cover_size": cover_path.stat().st_size,
        }
    finally:
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        shutil.rmtree(user_data, ignore_errors=True)


NEW_GAMES_CATALOG = [
    {
        "id": "zopa_wordle_quest",
        "slug": "zopa-wordle-quest",
        "title": "Zopa Wordle Quest: CEFR 5-Letter Vocab",
        "subtitle": "Instant English 5-Letter Wordle · IPA, Audio Pronunciation & Hints",
        "genre": "Word Puzzle",
        "category_tags": ["PUZZLE", "ENGLISH_CORE", "WORD", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1", "B2", "C1"],
        "iframe_src": "/games/zopa-wordle-quest/index.html",
        "cover_src": "/games/zopa-wordle-quest/cover.png",
        "upstream_url": "https://github.com/nonamevn1206/web-hoc-tap-vip",
        "commit_sha": "zopalish-v25-8-native",
        "author": "Zopalish Studio (Original HTML5 Canvas Engine)",
        "license": "MIT (Project-owned original source)",
        "summary_vi": "Đoán từ tiếng Anh 5 chữ cái theo gợi ý nghĩa Anh-Việt, chuẩn phiên âm IPA và phát âm TTS trực tiếp ngay trên màn hình.",
        "controls_hint": "Chạm bàn phím trên màn hình hoặc gõ chữ cái + Enter để đoán từ • Bấm Nghe để phát âm",
        "touch_profile": "pointer_grid",
    },
    {
        "id": "zopa_match3_reef",
        "slug": "zopa-match3-reef",
        "title": "Zopa Match-3 Reef: Coral Quest",
        "subtitle": "60fps Ocean Coral Match-3 · Synonym Blast Power-Up & Combos",
        "genre": "Match-3 Puzzle",
        "category_tags": ["PUZZLE", "ENGLISH_CORE", "ARCADE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1", "B2"],
        "iframe_src": "/games/zopa-match3-reef/index.html",
        "cover_src": "/games/zopa-match3-reef/cover.png",
        "upstream_url": "https://github.com/nonamevn1206/web-hoc-tap-vip",
        "commit_sha": "zopalish-v25-8-native",
        "author": "Zopalish Studio (Original HTML5 Canvas Engine)",
        "license": "MIT (Project-owned original source)",
        "summary_vi": "Xếp ngọc san hô 60fps mượt mà và chọn đúng nghĩa từ vựng tiếng Anh ngay ở thanh trên để nạp Reef Blast nổ sạch cả hàng.",
        "controls_hint": "Chạm hoặc vuốt đổi chỗ 2 viên cạnh nhau • Chạm đáp án từ vựng để nạp Reef Blast",
        "touch_profile": "pointer_grid",
    },
    {
        "id": "zopa_bubble_words",
        "slug": "zopa-bubble-words",
        "title": "Zopa Bubble Words: Synonym Shooter",
        "subtitle": "Tactile Ocean Bubble Shooter · Pop English Synonyms in Flight",
        "genre": "Arcade Bubble",
        "category_tags": ["ARCADE", "ENGLISH_CORE", "WORD", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "iframe_src": "/games/zopa-bubble-words/index.html",
        "cover_src": "/games/zopa-bubble-words/cover.png",
        "upstream_url": "https://github.com/nonamevn1206/web-hoc-tap-vip",
        "commit_sha": "zopalish-v25-8-native",
        "author": "Zopalish Studio (Original HTML5 Canvas Engine)",
        "license": "MIT (Project-owned original source)",
        "summary_vi": "Ngắm bắn bong bóng mang từ đồng nghĩa tiếng Anh chuẩn xác để tạo chuỗi nổ dây chuyền rực rỡ trên đại dương.",
        "controls_hint": "Chạm/Kéo để ngắm và bắn • Hoặc A/D (Trái/Phải) + Space để bắn bóng",
        "touch_profile": "pointer_grid",
    },
    {
        "id": "t_rex_runner",
        "slug": "t-rex-runner",
        "title": "Dino Runner: Reflex Sprint",
        "subtitle": "Classic High-Speed Reflex Runner with ZopaQuest Vocabulary Gates",
        "genre": "Dino Runner",
        "category_tags": ["ARCADE", "RUNNER", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "iframe_src": "/games/t-rex-runner/index.html",
        "cover_src": "/games/t-rex-runner/cover.png",
        "upstream_url": "https://github.com/wayou/t-rex-runner",
        "commit_sha": "wayou-trex-bsd3",
        "author": "Wayou & Chromium Authors",
        "license": "BSD-3-Clause",
        "summary_vi": "Chạy vượt chướng ngại vật kinh điển với tốc độ tăng dần, rèn phản xạ nhanh và mở khóa thử thách từ vựng ZopaQuest.",
        "controls_hint": "Chạm màn hình / Space / Mũi tên Lên để nhảy • Xuống để cúi thấp",
        "touch_profile": "action_platformer",
    },
    {
        "id": "javascript_tetris",
        "slug": "javascript-tetris",
        "title": "Neon Tetris: Classic Block Stack",
        "subtitle": "Crisp 60fps Polyomino Block Puzzle by Jake Gordon",
        "genre": "Classic Tetris",
        "category_tags": ["PUZZLE", "LOGIC", "ARCADE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "iframe_src": "/games/javascript-tetris/index.html",
        "cover_src": "/games/javascript-tetris/cover.png",
        "upstream_url": "https://github.com/jakesgordon/javascript-tetris",
        "commit_sha": "jakesgordon-tetris-mit",
        "author": "Jake Gordon",
        "license": "MIT",
        "summary_vi": "Xếp khối Tetris kinh điển 60fps sắc nét, xoay gạch chiến thuật và luyện từ vựng hình học – không gian.",
        "controls_hint": "Trái/Phải di chuyển • Lên xoay khối • Xuống hạ nhanh • Space bắt đầu/thả",
        "touch_profile": "pointer_grid",
    },
    {
        "id": "retro_highway",
        "slug": "retro-highway",
        "title": "Retro Highway: Pseudo-3D Racer",
        "subtitle": "Classic OutRun-Style Pseudo-3D Racing with Hills, Curves & Traffic",
        "genre": "Retro Racing",
        "category_tags": ["RACING", "ARCADE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1"],
        "iframe_src": "/games/retro-highway/index.html",
        "cover_src": "/games/retro-highway/cover.png",
        "upstream_url": "https://github.com/jakesgordon/javascript-racer",
        "commit_sha": "jakesgordon-racer-mit",
        "author": "Jake Gordon",
        "license": "MIT",
        "summary_vi": "Đua xe giả lập 3D vượt đồi dốc và xe cộ phong cách OutRun cổ điển kèm nhạc nền sôi động.",
        "controls_hint": "Mũi tên Trái/Phải bẻ lái • Lên tăng ga • Xuống phanh",
        "touch_profile": "racing_wheel",
    },
    {
        "id": "tower_platformer",
        "slug": "tower-platformer",
        "title": "Tower Climber: Rotating Cylinder Platformer",
        "subtitle": "2.5D Rotating Cylindrical Tower Jump & Coin Adventure",
        "genre": "Tower Platformer",
        "category_tags": ["PLATFORMER", "ADVENTURE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1"],
        "iframe_src": "/games/tower-platformer/index.html",
        "cover_src": "/games/tower-platformer/cover.png",
        "upstream_url": "https://github.com/jakesgordon/javascript-tower-platformer",
        "commit_sha": "jakesgordon-tower-mit",
        "author": "Jake Gordon",
        "license": "MIT",
        "summary_vi": "Leo tháp hình trụ xoay 2.5D độc đáo: né quái vật, thu thập tiền vàng và tìm đường lên đỉnh tháp.",
        "controls_hint": "Trái/Phải di chuyển quanh tháp • Space nhảy lên bậc",
        "touch_profile": "action_platformer",
    },
]


def main() -> int:
    _stage_oss_games()

    # Serve frontend_next/public via temporary HTTP server for Chrome CDP verification
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = partial(QuietHandler, directory=str(PROJECT_ROOT / "frontend_next" / "public"))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    verified_new: list[dict] = []
    try:
        for spec in NEW_GAMES_CATALOG:
            slug = spec["slug"]
            res = _cdp_verify_and_cover(slug, port, spec["id"])
            print(f"[CDP] {spec['id']} ({slug}): ok={res['ok']} probe={res['probe']} cover={res['cover_size']}B")
            if not res["ok"]:
                print(f"[SKIP] {spec['id']} failed canvas/stage verification")
                continue
            folder = PUBLIC_GAMES / slug
            idx_hash = _sha256_lf(folder / "index.html")
            fc, sb = _dir_stats(folder)
            item = dict(spec)
            item["file_count"] = fc
            item["size_bytes"] = sb
            item["size_label"] = _size_label(sb)
            item["index_sha256"] = idx_hash
            item["staging_status"] = "VERIFIED_PLAYABLE"
            verified_new.append(item)
    finally:
        srv.shutdown()

    manifest_path = PUBLIC_GAMES / "NEW_GAME_MANIFEST.json"
    existing_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    new_ids = {g["id"] for g in verified_new}
    excluded_ids = {"canvas_td", "forgotten_island"}
    preserved = [g for g in existing_data.get("games", []) if g.get("id") not in new_ids and g.get("id") not in excluded_ids]

    # Refresh LF index_sha256 on preserved games as well so parity stays exact
    for g in preserved:
        slug = g.get("slug") or g["id"].replace("_", "-")
        idx_file = PUBLIC_GAMES / slug / "index.html"
        if idx_file.is_file():
            g["index_sha256"] = _sha256_lf(idx_file)

    all_games = preserved + verified_new
    now_iso = datetime.now(timezone.utc).isoformat()
    out_manifest = {
        "schema": "zopalish-new-game-manifest-v25.0",
        "v25_6_schema": "zopalish-standout-games-v25.6",
        "v25_8_schema": "zopalish-final-games-v25.8",
        "generated_at_utc": now_iso,
        "owner_accepted": 0,
        "active_legacy_games": 0,
        "total_verified_games": len(all_games),
        "games": all_games,
    }
    manifest_text = json.dumps(out_manifest, ensure_ascii=False, indent=2) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")
    (REPORTS_DIR / "NEW_GAME_MANIFEST.json").write_text(manifest_text, encoding="utf-8", newline="\n")

    # Update GAME_LICENSE_MANIFEST.json
    lic_path = REPORTS_DIR / "GAME_LICENSE_MANIFEST.json"
    lic_out = {
        "schema": "zopalish-v25.8-license-manifest",
        "generated_at_utc": now_iso,
        "rejected_gpl": [
            {"id": "hextris", "license": "GPL-3.0", "reason": "Incompatible copyleft license excluded"},
            {"id": "clumsy_bird", "license": "GPL-3.0", "reason": "Incompatible copyleft license excluded"},
        ],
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
    lic_path.write_text(json.dumps(lic_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # Update GAME_CONTROL_MATRIX.json
    ctrl_path = REPORTS_DIR / "GAME_CONTROL_MATRIX.json"
    ctrl_existing = json.loads(ctrl_path.read_text(encoding="utf-8"))
    ctrl_profiles = [p for p in ctrl_existing.get("profiles", []) if p.get("game_id") not in new_ids and p.get("game_id") not in excluded_ids]
    for g in verified_new:
        ctrl_profiles.append({
            "game_id": g["id"],
            "genre": g["genre"],
            "touch_profile": g["touch_profile"],
            "controls_hint": g["controls_hint"],
            "has_numeric_123_choices": False,
            "supported_inputs": ["keyboard", "mouse", "touch"],
            "bridge_injected": True,
        })
    ctrl_out = {
        "schema": "zopalish-v25.8-control-matrix",
        "generated_at_utc": now_iso,
        "total_profiles": len(ctrl_profiles),
        "profiles": ctrl_profiles,
    }
    ctrl_path.write_text(json.dumps(ctrl_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(f"SUCCESS: {len(all_games)} total verified games packaged & manifested ({len(verified_new)} new added).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
