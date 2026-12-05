import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { GLTFExporter } from '../frontend_next/node_modules/three/examples/jsm/exporters/GLTFExporter.js';
import { createZopaDolphinRig3D } from '../frontend_next/src/lib/zopa3dModel.ts';

// Node ESM polyfill for FileReader if GLTFExporter uses readAsArrayBuffer
if (typeof globalThis.FileReader === 'undefined') {
  globalThis.FileReader = class NodeFileReader {
    constructor() {
      this.result = null;
      this.onload = null;
      this.onloadend = null;
      this.onerror = null;
    }
    readAsArrayBuffer(blob) {
      blob
        .arrayBuffer()
        .then((buf) => {
          this.result = buf;
          if (typeof this.onload === 'function') this.onload({ target: this });
          if (typeof this.onloadend === 'function') this.onloadend({ target: this });
        })
        .catch((err) => {
          if (typeof this.onerror === 'function') this.onerror(err);
        });
    }
    readAsDataURL(blob) {
      blob
        .arrayBuffer()
        .then((buf) => {
          const b64 = Buffer.from(buf).toString('base64');
          this.result = `data:${blob.type || 'application/octet-stream'};base64,${b64}`;
          if (typeof this.onload === 'function') this.onload({ target: this });
          if (typeof this.onloadend === 'function') this.onloadend({ target: this });
        })
        .catch((err) => {
          if (typeof this.onerror === 'function') this.onerror(err);
        });
    }
  };
}

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, '..');

const OUT_PATHS = [
  path.join(ROOT, 'frontend_next', 'public', 'assets', 'zopa', 'models', 'zopa_dolphin_rigged.glb'),
  path.join(ROOT, 'web_portal', 'assets', 'zopa', 'models', 'zopa_dolphin_rigged.glb'),
];

async function main() {
  const rig = createZopaDolphinRig3D();
  // Export default clean rigged dolphin + starter aurora_scarf visible so rigged model looks complete
  rig.setAccessory('none', false, false);
  rig.updateAnimation({
    timeSec: 0,
    expression: 'idle',
    intensity: 'normal',
    swimSpeed: 1,
    blinkAmount: 0,
    gazeX: 0,
    gazeY: 0,
    reducedMotion: true,
  });
  rig.rootGroup.updateMatrixWorld(true);

  const exporter = new GLTFExporter();
  const glbArrayBuffer = await new Promise((resolve, reject) => {
    exporter.parse(
      rig.rootGroup,
      (result) => {
        if (result instanceof ArrayBuffer) {
          resolve(result);
        } else {
          reject(new Error('Expected binary ArrayBuffer from GLTFExporter'));
        }
      },
      (err) => reject(err),
      { binary: true, onlyVisible: false }
    );
  });

  const buffer = Buffer.from(glbArrayBuffer);
  const magic = buffer.subarray(0, 4).toString('ascii');
  if (magic !== 'glTF') {
    throw new Error(`Invalid GLB header magic: ${magic}`);
  }

  for (const outPath of OUT_PATHS) {
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, buffer);
  }

  console.log(
    JSON.stringify(
      {
        status: 'OK',
        glbMagic: magic,
        bytes: buffer.byteLength,
        meshCount: rig.meshCount,
        triangleCount: rig.triangleCount,
        boneCount: rig.boneCount,
        outputs: OUT_PATHS,
      },
      null,
      2
    )
  );

  rig.dispose();
}

main().catch((err) => {
  console.error('GLB export failed:', err);
  process.exit(1);
});
