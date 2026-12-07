"""Render 6 WebGL turntable angles & poses of zopa_dolphin_3d.glb via real Chrome CDP."""
from __future__ import annotations

import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request

import websockets
import asyncio

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\v25_8_qa")
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


HTML_VIEWER = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <style>
    html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
      background: linear-gradient(155deg, #072038 0%, #0e3a5c 48%, #1e1b4b 100%); }
    canvas { display: block; width: 100%; height: 100%; }
  </style>
  <script type="importmap">
  {
    "imports": {
      "three": "/three/build/three.module.js",
      "three/examples/jsm/": "/three/examples/jsm/"
    }
  }
  </script>
</head>
<body>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const w = 640, h = 640;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(w, h, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 50);
camera.position.set(0, 0.55, 4.35);
camera.lookAt(0, 0.22, 0);

scene.add(new THREE.HemisphereLight(0xe0f2fe, 0x0f172a, 1.85));
const key = new THREE.DirectionalLight(0xfff8ef, 2.25); key.position.set(3.2, 4.6, 4.4);
const fill = new THREE.DirectionalLight(0xe0f2fe, 1.25); fill.position.set(-2.5, 1.5, 4.2);
const rim = new THREE.DirectionalLight(0x38bdf8, 1.75); rim.position.set(-2.2, 2.6, -3.8);
scene.add(key, fill, rim);

const ped = new THREE.Mesh(
  new THREE.RingGeometry(0.95, 1.12, 48),
  new THREE.MeshBasicMaterial({ color: 0x2dd4bf, transparent: true, opacity: 0.45, side: THREE.DoubleSide })
);
ped.rotation.x = -Math.PI / 2; ped.position.y = -0.98;
scene.add(ped);

const loader = new GLTFLoader();
const gltf = await loader.loadAsync('/glb/zopa_dolphin_3d.glb');
const model = gltf.scene;
model.scale.setScalar(1.16);
const grp = new THREE.Group();
grp.position.set(0, 0.08, 0.05);
grp.add(model);
scene.add(grp);

window.renderShot = (yaw, mode) => {
  grp.rotation.y = yaw;
  const finR = model.getObjectByName('FinR');
  const finL = model.getObjectByName('FinL');
  const jaw = model.getObjectByName('JawGroup');
  const lidL = model.getObjectByName('EyelidL');
  const lidR = model.getObjectByName('EyelidR');
  const book = model.getObjectByName('BookProp');
  const ball = model.getObjectByName('BeachBall');
  if (book) book.visible = (mode === 'read');
  if (ball) ball.visible = (mode === 'celebrate' || mode === 'wave');
  if (lidL) lidL.rotation.x = -1.35;
  if (lidR) lidR.rotation.x = -1.35;
  if (finR) { finR.rotation.z = (mode === 'wave' || mode === 'celebrate') ? 0.55 : -0.32; finR.rotation.y = (mode === 'wave' || mode === 'celebrate') ? 0.25 : -0.22; }
  if (finL) { finL.rotation.z = (mode === 'celebrate') ? -0.55 : 0.32; finL.rotation.y = (mode === 'celebrate') ? -0.25 : 0.22; }
  if (jaw) jaw.rotation.x = (mode === 'celebrate') ? 0.32 : 0.14;
  renderer.render(scene, camera);
  return 'ok';
};
window.renderShot(-0.45, 'idle');
window.__ZOPA_TURNTABLE_READY__ = true;
</script>
</body>
</html>
"""


class TurntableHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0]
        if clean.startswith("/three/"):
            return str(ROOT / "frontend_next" / "node_modules" / "three" / clean[len("/three/"):].replace("/", os.sep))
        if clean == "/glb/zopa_dolphin_3d.glb":
            return str(ROOT / "frontend_next" / "public" / "assets" / "zopa" / "zopa_dolphin_3d.glb")
        return str(ROOT / "frontend_next" / "public" / clean.lstrip("/").replace("/", os.sep))

    def do_GET(self) -> None:
        if self.path.split("?")[0] == "/viewer.html":
            raw = HTML_VIEWER.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:
        pass


async def capture() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), TurntableHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    dbg_port = _free_port()
    tmp_prof = Path(tempfile.mkdtemp(prefix="zopa_tt_"))
    proc = subprocess.Popen(
        [
            CHROME_PATH,
            f"--remote-debugging-port={dbg_port}",
            f"--user-data-dir={tmp_prof}",
            "--headless=new",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--window-size=640,640",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{dbg_port}/json/list", timeout=1.0) as r:
                    pages = json.loads(r.read().decode("utf-8"))
                page = next((p for p in pages if p.get("type") == "page"), None)
                if page:
                    ws_url = page["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.2)
        if not ws_url:
            raise RuntimeError("Chrome CDP failed to open")

        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            mid = 0

            async def cdp(method: str, params: dict | None = None) -> dict:
                nonlocal mid
                mid += 1
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(await ws.recv())
                    if msg.get("id") == mid:
                        return msg.get("result", {})

            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Emulation.setDeviceMetricsOverride", {"width": 640, "height": 640, "deviceScaleFactor": 1, "mobile": False})
            await cdp("Page.navigate", {"url": f"http://127.0.0.1:{port}/viewer.html"})

            ready = False
            for _ in range(50):
                res = await cdp("Runtime.evaluate", {"expression": "Boolean(window.__ZOPA_TURNTABLE_READY__)", "returnByValue": True})
                if res.get("result", {}).get("value"):
                    ready = True
                    break
                await asyncio.sleep(0.2)
            if not ready:
                raise RuntimeError("WebGL viewer did not become ready")

            shots = [
                ("zopa_3d_front.png", 0.0, "idle"),
                ("zopa_3d_three_quarter.png", -0.48, "idle"),
                ("zopa_3d_side.png", 1.35, "idle"),
                ("zopa_3d_back.png", 3.14159, "idle"),
                ("zopa_3d_wave.png", -0.35, "wave"),
                ("zopa_3d_celebrate.png", 0.35, "celebrate"),
            ]
            for fn, yaw, mode in shots:
                await cdp("Runtime.evaluate", {"expression": f"window.renderShot({yaw}, '{mode}')", "returnByValue": True})
                await asyncio.sleep(0.1)
                sc = await cdp("Page.captureScreenshot", {"format": "png"})
                out_p = OUT_DIR / fn
                out_p.write_bytes(base64.b64decode(sc["data"]))
                print("CAPTURED:", out_p, out_p.stat().st_size)
    finally:
        proc.kill()
        srv.shutdown()
        shutil.rmtree(tmp_prof, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(capture())
