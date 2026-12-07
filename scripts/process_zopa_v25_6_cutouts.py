#!/usr/bin/env python3
"""
Clean edge-connected Flood-Fill + Despill + Anti-aliased Alpha Matting for Zopa V25.6 via Chrome CDP Canvas.
Zero external imaging packages required.
"""
from __future__ import annotations

import asyncio
import base64
import json
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import websockets

ROOT = Path(__file__).resolve().parent.parent
ART = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f")
OUT_DIR = ROOT / "frontend_next" / "public" / "assets" / "zopa" / "v25_6"
REPORTS_MASCOT = ROOT / "reports" / "v25_6_mascot"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def _pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _find_latest(prefix: str) -> Path:
    matches = sorted(ART.glob(f"{prefix}*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise FileNotFoundError(f"Missing generated render for {prefix} in {ART}")
    return matches[0]


async def process_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_MASCOT.mkdir(parents=True, exist_ok=True)

    concept_src = ROOT / "frontend_next" / "public" / "assets" / "brand" / "zopa-official-concept.jpg"
    idle_src = _find_latest("raw_idle_wave_")
    comfort_src = _find_latest("raw_comforting_")
    listen_src = _find_latest("raw_listening_")
    sleep_src = _find_latest("raw_sleepy_")
    front_src = _find_latest("turnaround_front_")
    back_src = _find_latest("turnaround_back_")

    # Copy turnaround references
    shutil.copy2(front_src, REPORTS_MASCOT / "turnaround_front.jpg")
    shutil.copy2(back_src, REPORTS_MASCOT / "turnaround_back.jpg")
    shutil.copy2(idle_src, REPORTS_MASCOT / "turnaround_three_quarter.jpg")
    shutil.copy2(sleep_src, REPORTS_MASCOT / "turnaround_side.jpg")

    # Jobs: (out_name, path, mode, crop_norm (x,y,w,h))
    jobs: list[tuple[str, Path, str, tuple[float, float, float, float]]] = [
        ("zopa_idle_wave.png", idle_src, "green", (0.0, 0.0, 1.0, 1.0)),
        ("zopa_comforting.png", comfort_src, "green", (0.0, 0.0, 1.0, 1.0)),
        ("zopa_listening.png", listen_src, "green", (0.0, 0.0, 1.0, 1.0)),
        ("zopa_sleepy.png", sleep_src, "green", (0.0, 0.0, 1.0, 1.0)),
        ("zopa_front.png", front_src, "light", (0.0, 0.0, 1.0, 1.0)),
        ("zopa_back.png", back_src, "light", (0.0, 0.0, 1.0, 1.0)),
        # Clean full-pose crops from the owner's concept sheet (avoiding adjacent elements & text)
        ("zopa_encouraging.png", concept_src, "light", (0.656, 0.025, 0.205, 0.270)),
        ("zopa_thinking.png", concept_src, "light", (0.635, 0.305, 0.228, 0.318)),
        ("zopa_celebrating.png", concept_src, "light", (0.615, 0.635, 0.260, 0.330)),
    ]

    port = _pick_port()
    prof = tempfile.mkdtemp(prefix="zopa_mat_")
    ch = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}", "--no-first-run", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        ws_u = None
        for _ in range(30):
            try:
                ps = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2).read())
                if ps:
                    ws_u = ps[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.25)
        assert ws_u, "Chrome CDP unreachable"

        async with websockets.connect(ws_u, max_size=30 * 1024 * 1024) as ws:
            seq = 0
            pend: dict[int, asyncio.Future[dict[str, Any]]] = {}

            async def rd() -> None:
                while True:
                    m = json.loads(await ws.recv())
                    if m.get("id") in pend:
                        pend.pop(m["id"]).set_result(m.get("result", {}))

            t = asyncio.create_task(rd())

            async def cdp(m: str, pr: dict[str, Any] | None = None) -> dict[str, Any]:
                nonlocal seq
                seq += 1
                f: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
                pend[seq] = f
                await ws.send(json.dumps({"id": seq, "method": m, "params": pr or {}}))
                return await asyncio.wait_for(f, timeout=45)

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Page.navigate", {"url": "about:blank"})
            await asyncio.sleep(0.3)

            for out_name, src_path, mode, crop in jobs:
                b64 = base64.b64encode(src_path.read_bytes()).decode("ascii")
                mime = "image/png" if src_path.suffix.lower() == ".png" else "image/jpeg"
                durl_js = f"""(async () => {{
                  const img = new Image();
                  img.src = 'data:{mime};base64,{b64}';
                  await new Promise((res, rej) => {{ img.onload = res; img.onerror = rej; }});
                  const sx = Math.floor(img.width * {crop[0]});
                  const sy = Math.floor(img.height * {crop[1]});
                  const sw = Math.floor(img.width * {crop[2]});
                  const sh = Math.floor(img.height * {crop[3]});
                  const c = document.createElement('canvas');
                  c.width = sw; c.height = sh;
                  const ctx = c.getContext('2d');
                  ctx.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
                  const idata = ctx.getImageData(0, 0, sw, sh);
                  const d = idata.data;
                  const vis = new Uint8Array(sw * sh);
                  const mode = {json.dumps(mode)};
                  const isBg = (i, y) => {{
                    const r = d[i], g = d[i+1], b = d[i+2];
                    if (mode === 'green') {{
                      // Saturated pure chroma-green background
                      return g > 125 && g > r + 40 && g > b + 40;
                    }}
                    // Neutral pale studio backdrop & soft cast floor shadow at bottom 14%
                    const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
                    if (y > sh * 0.85 && (mx - mn) <= 16 && mn >= 175) return true;
                    return mn >= 216 && (mx - mn) <= 22;
                  }};
                  const queue = [];
                  for (let x = 0; x < sw; x++) {{ queue.push(x); queue.push((sh - 1) * sw + x); }}
                  for (let y = 0; y < sh; y++) {{ queue.push(y * sw); queue.push(y * sw + (sw - 1)); }}
                  // Also catch enclosed pure-green pockets (e.g. between scarf tail & back)
                  if (mode === 'green') {{
                    for (let p = 0; p < sw * sh; p++) {{
                      const i = p * 4;
                      if (d[i+1] > 140 && d[i+1] > d[i] + 60 && d[i+1] > d[i+2] + 60) {{
                        queue.push(p);
                      }}
                    }}
                  }}
                  let head = 0;
                  while (head < queue.length) {{
                    const p = queue[head++];
                    if (vis[p]) continue;
                    const idx = p * 4;
                    const x = p % sw, py = (p / sw) | 0;
                    if (!isBg(idx, py)) continue;
                    vis[p] = 1;
                    if (x > 0 && !vis[p - 1]) queue.push(p - 1);
                    if (x + 1 < sw && !vis[p + 1]) queue.push(p + 1);
                    if (py > 0 && !vis[p - sw]) queue.push(p - sw);
                    if (py + 1 < sh && !vis[p + sw]) queue.push(p + sw);
                  }}
                  // Clear background + feather boundary + despill chroma-green fringe
                  let minX = sw, minY = sh, maxX = -1, maxY = -1;
                  for (let y = 0; y < sh; y++) {{
                    for (let x = 0; x < sw; x++) {{
                      const p = y * sw + x;
                      const i = p * 4;
                      if (vis[p]) {{
                        d[i + 3] = 0;
                        continue;
                      }}
                      // Check if bordering background
                      const adjBg = (x > 0 && vis[p-1]) || (x+1 < sw && vis[p+1]) || (y > 0 && vis[p-sw]) || (y+1 < sh && vis[p+sw]);
                      if (adjBg) {{
                        d[i + 3] = 175;
                      }}
                      if (mode === 'green') {{
                        const r = d[i], g = d[i+1], b = d[i+2];
                        if (g > Math.max(r, b) + 12) {{
                          const cap = Math.round(Math.max(r, b) + 10);
                          d[i + 1] = cap;
                          if (adjBg) d[i + 3] = Math.min(d[i + 3], 115);
                        }}
                      }}
                      if (d[i + 3] > 24) {{
                        if (x < minX) minX = x;
                        if (y < minY) minY = y;
                        if (x > maxX) maxX = x;
                        if (y > maxY) maxY = y;
                      }}
                    }}
                  }}
                  ctx.putImageData(idata, 0, 0);
                  const cw = Math.max(32, maxX - minX + 1);
                  const chh = Math.max(32, maxY - minY + 1);
                  const side = 512;
                  const pad = 28;
                  const scale = Math.min((side - pad * 2) / cw, (side - pad * 2) / chh);
                  const dw = Math.round(cw * scale);
                  const dh = Math.round(chh * scale);
                  const out = document.createElement('canvas');
                  out.width = side; out.height = side;
                  const octx = out.getContext('2d');
                  octx.imageSmoothingEnabled = true;
                  octx.imageSmoothingQuality = 'high';
                  octx.drawImage(c, minX, minY, cw, chh, Math.round((side - dw)/2), Math.round((side - dh)/2), dw, dh);
                  return out.toDataURL('image/png');
                }})()"""
                res = await cdp("Runtime.evaluate", {"expression": durl_js, "returnByValue": True, "awaitPromise": True})
                durl = str(((res.get("result") or {}).get("value")) or "")
                assert "," in durl, f"Failed alpha matte for {out_name}: {res}"
                raw_png = base64.b64decode(durl.split(",", 1)[1])
                (OUT_DIR / out_name).write_bytes(raw_png)
                print(f"WROTE {out_name}: {len(raw_png)} bytes")

            # Use zopa_idle_wave as official avatar & cutout; make zopa_speaking from zopa_front
            shutil.copy2(OUT_DIR / "zopa_idle_wave.png", ROOT / "frontend_next" / "public" / "assets" / "brand" / "zopa-official-cutout.png")
            shutil.copy2(OUT_DIR / "zopa_idle_wave.png", ROOT / "frontend_next" / "public" / "assets" / "brand" / "zopa-official-avatar.png")
            shutil.copy2(OUT_DIR / "zopa_front.png", OUT_DIR / "zopa_speaking.png")
            t.cancel()
    finally:
        ch.terminate()
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(process_all())
