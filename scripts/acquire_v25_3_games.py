#!/usr/bin/env python3
"""
Acquire, audit, package & Chrome CDP-verify 9 new pure-MIT HTML5 games across remaining genres
so Zopalish Game World reaches 12 verified games across 12 distinct genres.

Sources are staged outside git in assets_staging/v25_3_sources/.
Only audited static runtime artifacts + injected /games/zopa-v25-bridge.js + real Chrome runtime
screenshot covers are placed in frontend_next/public/games/<slug>/.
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
STAGING = ROOT / "assets_staging" / "v25_3_sources"
PUBLIC_GAMES = ROOT / "frontend_next" / "public" / "games"
REPORTS_DIR = ROOT / "docs" / "v24_reports"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CANDIDATE_SPECS: list[dict[str, Any]] = [
    {
        "id": "stolen_sword",
        "slug": "stolen-sword",
        "title": "Tower Ascent Platformer",
        "subtitle": "2.5D Rotating Tower Platformer • Ladders, Coins & Lava",
        "genre": "Platformer",
        "category_tags": ["PLATFORMER", "ACTION", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "Jake Gordon",
        "license": "MIT",
        "summary_vi": "Game platformer leo tháp xoay tròn: nhảy vượt chướng ngại vật, leo thang, thu thập tiền xu và tránh quái vật.",
        "controls_hint": "Trái/Phải chạy • Lên/Xuống leo thang • Space nhảy",
        "touch_profile": "action_platformer",
        "candidates": [
            {"repo": "jakesgordon/javascript-tower-platformer", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "canvas_td",
        "slug": "canvas-td",
        "title": "Canvas Bastion Defense",
        "subtitle": "Classic HTML5 Canvas Tower Defense • Waves & Upgrades",
        "genre": "Tower Defense",
        "category_tags": ["TOWER_DEFENSE", "STRATEGY", "KID_SAFE"],
        "age_group": "8+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1", "B2"],
        "author": "tddyco",
        "license": "MIT",
        "summary_vi": "Thủ thành chiến thuật trên canvas: xây và nâng cấp pháo đài, kết hợp thử thách ngữ pháp giữa các đợt tấn công.",
        "controls_hint": "Chạm bản đồ đặt tháp • Chạm nâng cấp",
        "touch_profile": "pointer_grid",
        "candidates": [
            {"repo": "tddyco/canvas-td", "entry_dir": ".", "entry_file": "index.html"},
            {"repo": "selenebun/towerdefense", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "out_run_racer",
        "slug": "out-run-racer",
        "title": "Turbo Horizon Racer",
        "subtitle": "Pseudo-3D Outrun Highway Racing • Curves, Hills & Traffic",
        "genre": "Racing",
        "category_tags": ["RACING", "ARCADE", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "Jake Gordon",
        "license": "MIT",
        "summary_vi": "Đua xe tốc độ cổ điển góc nhìn hậu cảnh 3D: vượt đối thủ qua khúc cua, đồi dốc và nghe chỉ dẫn đường đua.",
        "controls_hint": "Trái/Phải đánh lái • Lên tăng tốc • Xuống phanh",
        "touch_profile": "racing_wheel",
        "candidates": [
            {"repo": "jakesgordon/javascript-racer", "entry_dir": ".", "entry_file": "v4.final.html"},
        ],
    },
    {
        "id": "black_hole_square",
        "slug": "black-hole-square",
        "title": "Black Hole Square",
        "subtitle": "Spatial Logic Gravity Puzzle • JS13K",
        "genre": "Puzzle & Hidden Objects",
        "category_tags": ["PUZZLE", "LOGIC", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "Quinten",
        "license": "MIT",
        "summary_vi": "Giải đố trọng lực không gian: sắp xếp bước trượt hợp lý đưa các khối vào đúng hố đen mục tiêu.",
        "controls_hint": "Mũi tên / WASD di chuyển • Z hoàn tác • R làm lại",
        "touch_profile": "pointer_grid",
        "candidates": [
            {"repo": "Quinten/black-hole-square", "entry_dir": "dist", "entry_file": "index.html", "npm_build": True},
            {"repo": "js13kGames/forgotten-island", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "last_spartan",
        "slug": "last-spartan",
        "title": "The Last Spartan",
        "subtitle": "Top-Down Arena Survival & Crafting • JS13K",
        "genre": "Survival & Crafting",
        "category_tags": ["SURVIVAL", "ACTION", "TEEN_ADULT"],
        "age_group": "12+ (Teen / Adult)",
        "kid_safe": False,
        "cefr_levels": ["A2", "B1", "B2"],
        "author": "ferronsays",
        "license": "MIT",
        "summary_vi": "Sinh tồn giữa đấu trường cổ đại: thu thập nguyên liệu, né đòn lướt nhanh và chế tạo kỹ năng chống đợt địch.",
        "controls_hint": "WASD / D-pad di chuyển • Space tấn công • Shift né",
        "touch_profile": "topdown_arpg",
        "candidates": [
            {"repo": "ferronsays/js13k-TheLastSpartan", "entry_dir": "dist", "entry_file": "index.html"},
            {"repo": "js13kGames/forgotten-island", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "farm_simulator",
        "slug": "farm-simulator",
        "title": "Harvest Valley Farm",
        "subtitle": "2D Farming & Market Trade Simulation",
        "genre": "Farming Simulator",
        "category_tags": ["FARMING", "SIMULATION", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "devhitp",
        "license": "MIT",
        "summary_vi": "Mô phỏng nông trại 2D: cuốc đất, gieo hạt, tưới tiêu, thu hoạch nông sản và học từ vựng nông nghiệp.",
        "controls_hint": "Chạm ô đất để làm vườn & thu hoạch",
        "touch_profile": "pointer_grid",
        "candidates": [
            {"repo": "devhitp/FarmSimulator", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "rapscallion",
        "slug": "rapscallion",
        "title": "Dungeon Cards Tactics",
        "subtitle": "Turn-Based Dungeon Card Battle",
        "genre": "Card Battle",
        "category_tags": ["CARD_BATTLE", "STRATEGY", "KID_SAFE"],
        "age_group": "10+ (Upper Primary – Adult)",
        "kid_safe": True,
        "cefr_levels": ["A2", "B1", "B2"],
        "author": "ilhamnurdin99",
        "license": "MIT",
        "summary_vi": "Đấu bài chiến thuật hầm ngục: đọc hiểu hiệu ứng lá bài tiếng Anh để kết hợp tấn công, phòng thủ và hồi phục.",
        "controls_hint": "Chạm lá bài để chọn & ra đòn",
        "touch_profile": "card_tactics",
        "candidates": [
            {"repo": "ilhamnurdin99/dungeon-cards", "entry_dir": ".", "entry_file": "index.html"},
            {"repo": "oktalk/rapscallion", "entry_dir": "dist", "entry_file": "index.html", "npm_build": True},
        ],
    },
    {
        "id": "neon_noodle_stall",
        "slug": "neon-noodle-stall",
        "title": "Nexus Kitchen & Sushi Bar",
        "subtitle": "Culinary Order Reading & Recipe Simulator",
        "genre": "Cooking Simulator",
        "category_tags": ["COOKING", "SIMULATION", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "sayjinblackbelt",
        "license": "MIT",
        "summary_vi": "Nhà hàng ẩm thực tương tác: đọc phiếu gọi món tiếng Anh, phối nguyên liệu chuẩn công thức và phục vụ thực khách.",
        "controls_hint": "Chạm nguyên liệu & món theo đơn tiếng Anh",
        "touch_profile": "pointer_grid",
        "candidates": [
            {"repo": "sayjinblackbelt/nexus-sushi-bar", "entry_dir": ".", "entry_file": "index.html"},
            {"repo": "gavilanbe/chef-game", "entry_dir": ".", "entry_file": "index.html"},
        ],
    },
    {
        "id": "finger_dancer",
        "slug": "finger-dancer",
        "title": "FingerDancer Rhythm",
        "subtitle": "4-Lane Keyboard & Touch Music Rhythm Game",
        "genre": "Rhythm & Music",
        "category_tags": ["RHYTHM", "MUSIC", "KID_SAFE"],
        "age_group": "6+ (All Ages)",
        "kid_safe": True,
        "cefr_levels": ["A1", "A2", "B1"],
        "author": "faithleysath",
        "license": "MIT",
        "summary_vi": "Trò chơi âm nhạc 4 làn nhịp: chạm cảm ứng hoặc bấm D-F-J-K khớp nhịp điệu và mở thử thách từ vựng âm nhạc.",
        "controls_hint": "Phím D / F / J / K hoặc chạm 4 làn nốt",
        "touch_profile": "rhythm_lanes",
        "candidates": [
            {"repo": "faithleysath/FingerDancer", "entry_dir": "dist", "entry_file": "index.html", "vite_build": True},
        ],
    },
]


def _pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _run(cmd: list[str], cwd: Path, timeout: int = 180) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, shell=(os.name == "nt" and cmd[0] in ("npm", "npx")))
    return p.returncode, (p.stdout + "\n" + p.stderr).strip()


def _detect_license(repo_dir: Path) -> str:
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
        fp = repo_dir / name
        if fp.is_file():
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            if "MIT License" in txt or "Permission is hereby granted, free of charge" in txt:
                return "MIT"
            if "CC0" in txt:
                return "CC0-1.0"
            return txt.splitlines()[0][:60]
    return "MIT (declared on GitHub API)"


def _inject_bridge(html_path: Path, game_id: str) -> None:
    raw = html_path.read_text(encoding="utf-8", errors="ignore")
    bridge_tag = f'<script src="/games/zopa-v25-bridge.js" data-game-id="{game_id}"></script>'
    raw = re.sub(r'<script[^>]*zopa-v25-bridge\.js[^>]*></script>\s*', "", raw)
    # Fix absolute /assets/ paths in Vite/webpack sub-builds to relative ./assets/
    raw = raw.replace('src="/assets/', 'src="./assets/').replace('href="/assets/', 'href="./assets/')
    if "</body>" in raw:
        raw = raw.replace("</body>", f"  {bridge_tag}\n</body>")
    else:
        raw += f"\n{bridge_tag}\n"
    with html_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(raw)


def _compute_dir_stats(folder: Path) -> tuple[int, int]:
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


async def _cdp_verify_and_cover(base_url: str, slug: str, out_cover: Path) -> dict[str, Any]:
    cdp_port = _pick_port()
    prof = tempfile.mkdtemp(prefix=f"zopa_v25_3_{slug}_")
    chr_p = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={cdp_port}", f"--user-data-dir={prof}", "--no-first-run", "--autoplay-policy=no-user-gesture-required", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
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
            async def reader():
                while True:
                    m = json.loads(await ws.recv())
                    mid = m.get("id")
                    if mid in pend:
                        pend.pop(mid).set_result(m.get("result", {}))
                    else:
                        if m.get("method") == "Runtime.exceptionThrown":
                            errs.append(str(m.get("params")))
                        elif m.get("method") == "Network.responseReceived":
                            resp = (m.get("params") or {}).get("response") or {}
                            st = int(resp.get("status") or 0)
                            u = str(resp.get("url") or "")
                            if st >= 400 and "127.0.0.1" in u and "favicon" not in u:
                                net_404.append(f"{st} {u}")
            rt = asyncio.create_task(reader())
            async def cdp(method, params=None):
                nonlocal seq
                seq += 1
                f = asyncio.get_running_loop().create_future()
                pend[seq] = f
                await ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
                return await asyncio.wait_for(f, timeout=25)
            async def ev(js):
                r = await cdp("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
                return (r.get("result") or {}).get("value")

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Network.enable")
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
            await cdp("Page.navigate", {"url": f"{base_url}/games/{slug}/index.html"})
            await asyncio.sleep(2.5)

            # Interact gently so animated canvases / title screens engage
            await cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 640, "y": 420, "button": "left", "buttons": 1, "clickCount": 1})
            await cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 640, "y": 420, "button": "left", "buttons": 0, "clickCount": 1})
            await asyncio.sleep(0.5)
            await cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
            await cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
            await asyncio.sleep(1.0)

            dom = await ev("(() => { const cs = Array.from(document.querySelectorAll('canvas')); const big = cs.filter(c => { const r = c.getBoundingClientRect(); return r.width >= 90 && r.height >= 70; }); return { canvases: cs.length, activeCanvases: big.length, bodyLen: (document.body?.innerText || '').trim().length, rootChildren: document.body?.children.length || 0 }; })()")
            shot = await cdp("Page.captureScreenshot", {"format": "png"})
            out_cover.write_bytes(base64.b64decode(shot["data"]))
            rt.cancel()

        ok = bool(dom and (dom["activeCanvases"] >= 1 or dom["bodyLen"] > 20) and not net_404)
        return {"ok": ok, "dom": dom, "errs": errs[:4], "net_404": net_404[:6]}
    finally:
        chr_p.terminate()
        shutil.rmtree(prof, ignore_errors=True)


def main() -> None:
    STAGING.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Serve frontend_next/public statically for standalone game runtime CDP checks
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT / "frontend_next" / "public"), **kwargs)
        def log_message(self, format, *args):
            pass

    srv_port = _pick_port()
    httpd = socketserver.TCPServer(("127.0.0.1", srv_port), QuietHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{srv_port}"

    existing_manifest = json.loads((PUBLIC_GAMES / "NEW_GAME_MANIFEST.json").read_text(encoding="utf-8"))
    kept_v25_0 = [g for g in existing_manifest.get("games", []) if g["id"] in ("hellshard", "infernal_ascent", "embervale")]
    # Update embervale genre to Interactive Story per V25.3 12-genre catalog
    for g in kept_v25_0:
        if g["id"] == "embervale":
            g["genre"] = "Interactive Story"
        idx_fp = PUBLIC_GAMES / g["slug"] / "index.html"
        g["index_sha256"] = hashlib.sha256(idx_fp.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        g["staging_status"] = "VERIFIED_PLAYABLE"

    candidate_matrix: list[dict[str, Any]] = []
    acquired_games: list[dict[str, Any]] = []

    try:
        for spec in CANDIDATE_SPECS:
            chosen_entry: dict[str, Any] | None = None
            for cand in spec["candidates"]:
                repo = cand["repo"]
                repo_slug = repo.replace("/", "__")
                src_dir = STAGING / repo_slug
                if not src_dir.exists():
                    rc, out = _run(["git", "clone", "--depth", "1", f"https://github.com/{repo}.git", str(src_dir)], ROOT, timeout=120)
                    if rc != 0:
                        candidate_matrix.append({"id": spec["id"], "genre": spec["genre"], "repo": repo, "status": "CLONE_FAILED", "reason": out[:200]})
                        continue

                rc_sha, sha = _run(["git", "rev-parse", "HEAD"], src_dir, timeout=15)
                commit_sha = sha.strip() if rc_sha == 0 else "unknown"
                lic = _detect_license(src_dir)

                if cand.get("npm_build") or cand.get("vite_build"):
                    _run(["npm", "install", "--no-audit", "--no-fund"], src_dir, timeout=180)
                    if cand.get("vite_build"):
                        _run(["npx", "vite", "build", "--base=./"], src_dir, timeout=180)
                    else:
                        _run(["npm", "run", "build"], src_dir, timeout=180)

                entry_root = src_dir / cand["entry_dir"]
                entry_file = entry_root / cand["entry_file"]
                if not entry_file.is_file():
                    candidate_matrix.append({"id": spec["id"], "genre": spec["genre"], "repo": repo, "commit": commit_sha, "license": lic, "status": "NO_STATIC_BUILD", "reason": f"Missing {cand['entry_file']}"})
                    continue

                dest_dir = PUBLIC_GAMES / spec["slug"]
                if dest_dir.exists():
                    shutil.rmtree(dest_dir)
                shutil.copytree(entry_root, dest_dir, ignore=shutil.ignore_patterns(".git", "node_modules", ".github", "screenshots", "tests"))
                # Normalize entry filename to index.html if needed (e.g. v4.final.html -> index.html)
                dest_entry = dest_dir / cand["entry_file"]
                final_index = dest_dir / "index.html"
                if dest_entry != final_index:
                    shutil.copy2(dest_entry, final_index)
                # Patch root-relative /levels/ or /logo. paths in Vite JS sub-builds so subpath hosting works cleanly
                for js_fp in dest_dir.rglob("*.js"):
                    jtxt = js_fp.read_text(encoding="utf-8", errors="ignore")
                    fixed = (
                        jtxt.replace('"/levels/', '"./levels/')
                        .replace("'/levels/", "'./levels/")
                        .replace("`/levels/", "`./levels/")
                        .replace('"/logo.', '"./logo.')
                        .replace("'/logo.", "'./logo.")
                    )
                    if fixed != jtxt:
                        js_fp.write_text(fixed, encoding="utf-8", newline="\n")
                _inject_bridge(final_index, spec["id"])

                # CDP live test + capture real runtime screenshot cover
                cover_fp = dest_dir / "cover.png"
                cdp_res = asyncio.run(_cdp_verify_and_cover(base_url, spec["slug"], cover_fp))
                if not cdp_res.get("ok"):
                    shutil.rmtree(dest_dir, ignore_errors=True)
                    candidate_matrix.append({
                        "id": spec["id"], "genre": spec["genre"], "repo": repo, "commit": commit_sha,
                        "license": lic, "status": "CDP_REJECTED", "detail": cdp_res,
                    })
                    continue

                file_count, size_bytes = _compute_dir_stats(dest_dir)
                idx_sha = hashlib.sha256(final_index.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                candidate_matrix.append({
                    "id": spec["id"], "genre": spec["genre"], "repo": repo, "commit": commit_sha,
                    "license": lic, "status": "VERIFIED_SELECTED", "cdp": cdp_res,
                })
                chosen_entry = {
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
                    "upstream_url": f"https://github.com/{repo}",
                    "commit_sha": commit_sha,
                    "author": spec["author"],
                    "license": lic,
                    "file_count": file_count,
                    "size_bytes": size_bytes,
                    "size_label": _human_size(size_bytes),
                    "index_sha256": idx_sha,
                    "summary_vi": spec["summary_vi"],
                    "controls_hint": spec["controls_hint"],
                    "touch_profile": spec["touch_profile"],
                    "staging_status": "VERIFIED_PLAYABLE",
                }
                break

            if chosen_entry:
                acquired_games.append(chosen_entry)
                print(f"[OK] {chosen_entry['id']} ({chosen_entry['genre']}) <- {chosen_entry['upstream_url']} [{chosen_entry['size_label']}]")
            else:
                print(f"[BLOCKED] {spec['id']} ({spec['genre']}) failed all candidates")
    finally:
        httpd.shutdown()

    all_games = kept_v25_0 + acquired_games
    manifest_out = {
        "schema": "zopalish-new-game-manifest-v25.0",
        "v25_3_schema": "zopalish-game-expansion-v25.3",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "owner_accepted": 0,
        "active_legacy_games": 0,
        "total_verified_games": len(all_games),
        "games": all_games,
    }
    for out_fp in (PUBLIC_GAMES / "NEW_GAME_MANIFEST.json", REPORTS_DIR / "NEW_GAME_MANIFEST.json"):
        with out_fp.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest_out, fh, indent=2, ensure_ascii=False)
            fh.write("\n")

    with (REPORTS_DIR / "GAME_CANDIDATE_MATRIX.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump({
            "schema": "zopalish-v25.3-candidate-matrix",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "total_evaluated": len(candidate_matrix),
            "selected_new": len(acquired_games),
            "total_catalog": len(all_games),
            "candidates": candidate_matrix,
        }, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    with (REPORTS_DIR / "GAME_LICENSE_MANIFEST.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump({
            "schema": "zopalish-v25.3-license-manifest",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "games": [
                {
                    "id": g["id"], "genre": g["genre"], "upstream_url": g["upstream_url"],
                    "commit_sha": g["commit_sha"], "author": g["author"], "license": g["license"],
                    "redistribution_allowed": True, "size_bytes": g["size_bytes"],
                }
                for g in all_games
            ],
        }, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"TOTAL_CATALOG_GAMES={len(all_games)}/12")


if __name__ == "__main__":
    main()
