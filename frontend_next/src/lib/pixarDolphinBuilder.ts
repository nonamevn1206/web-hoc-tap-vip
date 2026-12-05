import * as THREE from 'three';

export type PixarDolphinPose =
  | 'idle'
  | 'wave'
  | 'flip'
  | 'playBall'
  | 'thinking'
  | 'sleep';

export type PixarDolphinAccessory =
  | 'none'
  | 'headphones'
  | 'crown'
  | 'sailor'
  | 'starGlasses'
  | 'star_wand'
  | 'beachBall'
  | 'aurora_scarf'
  | 'pearl_shell'
  | 'diving_goggles'
  | 'reading_glasses'
  | 'explorer_hat'
  | 'scholar_ribbon';

export interface PixarDolphinRig {
  rootGroup: THREE.Group;
  bodyJoint: THREE.Group;
  headJoint: THREE.Group;
  tailMidJoint: THREE.Group;
  tailTipJoint: THREE.Group;
  flipperL: THREE.Group;
  flipperR: THREE.Group;
  dorsalFin: THREE.Mesh;
  eyeLeft: { group: THREE.Group; pupil: THREE.Mesh; lid: THREE.Mesh };
  eyeRight: { group: THREE.Group; pupil: THREE.Mesh; lid: THREE.Mesh };
  smileMesh: THREE.Mesh;
  openMouth: THREE.Group;
  accessories: Record<string, THREE.Object3D>;
  triangleCount: number;
  meshCount: number;
  applyAccessories: (opts: {
    hat?: string;
    accessoryId?: string;
    glasses?: boolean;
    ball?: boolean;
    showBook?: boolean;
  }) => void;
  update: (params: {
    timeSec: number;
    pose: PixarDolphinPose | string;
    intensity?: 'soft' | 'normal' | 'playful';
    swimSpeed?: number;
    blinkAmount?: number;
    gazeX?: number;
    gazeY?: number;
    reducedMotion?: boolean;
    flipAngle?: number;
  }) => void;
  dispose: () => void;
}

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp((x - edge0) / (edge1 - edge0 || 1), 0, 1);
  return t * t * (3 - 2 * t);
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/**
 * Generates high-resolution seamless Pixar watercolor skin CanvasTexture
 * mapping theta (around circumference) x u (snout-to-tail).
 * Dorsal sky-cerulean gradient, smooth ivory-pearl underbelly, and soft coral cheeks.
 */
function createPixarSkinTexture(): THREE.CanvasTexture {
  const w = 512;
  const h = 512;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;

  const img = ctx.createImageData(w, h);
  const data = img.data;

  for (let py = 0; py < h; py++) {
    // v = 0 -> tail, v = 1 -> snout
    const v = 1 - py / (h - 1);
    const u = 1 - v; // u = 0 snout tip, u = 1 tail end
    for (let px = 0; px < w; px++) {
      // tx in [-1, 1], theta in [0, 2PI), sinT > 0 is top (back), sinT < 0 is bottom (belly)
      const theta = (px / (w - 1)) * Math.PI * 2;
      const sinT = Math.sin(theta);
      const cosT = Math.cos(theta);

      // Belly mask curves high on the cheeks/chest and narrows softly toward peduncle
      const bellyHeight = u < 0.16 ? 0.14 : lerp(0.10, -0.34, smoothstep(0.18, 0.84, u));
      const sideSoft = 0.24 - 0.08 * Math.abs(cosT);
      const bellyMask = 1 - smoothstep(bellyHeight - sideSoft, bellyHeight + sideSoft, sinT);
      const tailFade = 1 - smoothstep(0.76, 0.92, u);
      const isBelly = bellyMask * tailFade;

      // Dorsal hue: richer ocean cyan on top fading toward bright baby sky-blue on flanks
      const dorsalHue = smoothstep(-0.1, 0.9, sinT);
      const rBack = lerp(76, 36, dorsalHue);
      const gBack = lerp(206, 174, dorsalHue);
      const bBack = lerp(250, 240, dorsalHue);

      // Soft warm cream pearl belly
      const rBelly = 255;
      const gBelly = 250;
      const bBelly = 242;

      let r = lerp(rBack, rBelly, isBelly);
      let g = lerp(gBack, gBelly, isBelly);
      let b = lerp(bBack, bBelly, isBelly);

      // Subtle glossy melon shimmer near crown
      const melonGlow =
        smoothstep(0.06, 0.14, u) *
        (1 - smoothstep(0.18, 0.30, u)) *
        smoothstep(0.35, 0.95, sinT);
      r = lerp(r, 140, melonGlow * 0.28);
      g = lerp(g, 232, melonGlow * 0.28);
      b = lerp(b, 255, melonGlow * 0.15);

      // Soft rosy watercolor cheeks right below eyes (u ~ 0.14..0.24, sides |cosT| > 0.72)
      const cheekDist =
        Math.pow((u - 0.185) / 0.055, 2) +
        Math.pow((sinT + 0.08) / 0.18, 2) +
        Math.pow((Math.abs(cosT) - 0.88) / 0.26, 2);
      const blush = Math.exp(-cheekDist * 1.45) * 0.58;
      r = lerp(r, 255, blush);
      g = lerp(g, 132, blush);
      b = lerp(b, 168, blush);

      const idx = (py * w + px) * 4;
      data[idx] = Math.round(clamp(r, 0, 255));
      data[idx + 1] = Math.round(clamp(g, 0, 255));
      data[idx + 2] = Math.round(clamp(b, 0, 255));
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Generates crisp glowing purple "Z" emblem texture for Zopa's headphones earcups.
 */
function createZEmblemTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext('2d')!;
  const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 62);
  grad.addColorStop(0, '#9333ea');
  grad.addColorStop(0.65, '#4f46e5');
  grad.addColorStop(1, '#1e1b4b');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);

  ctx.strokeStyle = '#c4b5fd';
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.arc(64, 64, 54, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 68px system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.shadowColor = '#e0e7ff';
  ctx.shadowBlur = 12;
  ctx.fillText('Z', 64, 67);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Generates curved Pixar dolphin silhouette rings along u in [0..1]
 * where z runs +0.96 (snout) -> -1.04 (tail junction).
 */
function sampleCrossSection(u: number): {
  z: number;
  yCenter: number;
  topR: number;
  botR: number;
  sideR: number;
} {
  // Smooth arch curve: playful slightly uplifted head, slender hydrodynamic mid, dipping gently to tail
  const spinePts = [
    new THREE.Vector3(0.0, -0.055, 0.96),  // u=0.00 snout tip
    new THREE.Vector3(0.0, -0.062, 0.78),  // u=0.08 snout crease
    new THREE.Vector3(0.0, 0.035, 0.56),   // u=0.20 rounded melon forehead
    new THREE.Vector3(0.0, 0.055, 0.25),   // u=0.38 graceful chest crest
    new THREE.Vector3(0.0, 0.015, -0.15),  // u=0.58 sleek torso
    new THREE.Vector3(0.0, -0.065, -0.62), // u=0.80 slender peduncle arch
    new THREE.Vector3(0.0, -0.115, -1.02), // u=1.00 fluke junction
  ];
  // Cross-section radii: cute snout -> plump rounded head -> streamlined dolphin waist -> narrow tail
  const radPts = [
    new THREE.Vector3(0.014, 0.014, 0.016), // u=0.00 snout tip
    new THREE.Vector3(0.085, 0.068, 0.105), // u=0.07 short cute rostrum
    new THREE.Vector3(0.155, 0.125, 0.165), // u=0.14 soft snout-melon bridge
    new THREE.Vector3(0.325, 0.245, 0.305), // u=0.25 expressive Pixar head dome
    new THREE.Vector3(0.345, 0.285, 0.315), // u=0.40 sleek dolphin chest (NOT spherical!)
    new THREE.Vector3(0.285, 0.245, 0.255), // u=0.58 sculpted waist
    new THREE.Vector3(0.145, 0.132, 0.118), // u=0.78 hydrodynamic tail taper
    new THREE.Vector3(0.072, 0.068, 0.056), // u=0.90 slim peduncle
    new THREE.Vector3(0.044, 0.042, 0.036), // u=1.00 tail fluke root
  ];

  const cu = clamp(u, 0, 1);
  const sCurve = new THREE.CatmullRomCurve3(spinePts, false, 'centripetal', 0.5);
  const rCurve = new THREE.CatmullRomCurve3(radPts, false, 'centripetal', 0.5);
  const sp = sCurve.getPoint(cu);
  const rd = rCurve.getPoint(cu);
  const tipCap = cu < 0.04 ? Math.pow(Math.sin((cu / 0.04) * Math.PI * 0.5), 0.75) : 1;

  return {
    z: sp.z,
    yCenter: sp.y,
    topR: Math.max(0.006, rd.x * (cu < 0.04 ? lerp(0.2, 1, tipCap) : 1)),
    botR: Math.max(0.006, rd.y * (cu < 0.04 ? lerp(0.2, 1, tipCap) : 1)),
    sideR: Math.max(0.008, rd.z * (cu < 0.04 ? lerp(0.22, 1, tipCap) : 1)),
  };
}

function evalBodySurface(u: number, theta: number): THREE.Vector3 {
  const sec = sampleCrossSection(u);
  const sinT = Math.sin(theta);
  const cosT = Math.cos(theta);
  const ry = sinT >= 0 ? sec.topR : sec.botR;
  const cheek =
    smoothstep(0.13, 0.23, u) *
    (1 - smoothstep(0.28, 0.40, u)) *
    smoothstep(0.25, -0.5, sinT) *
    0.022;
  const x = cosT * (sec.sideR + cheek);
  const y = sec.yCenter + sinT * ry;
  return new THREE.Vector3(x, y, sec.z);
}

/**
 * Builds an extruded, smoothly beveled organic curved fin or tail fluke blade.
 */
function buildSweptFinGeometry(
  pts: Array<[number, number]>,
  depth: number,
  bevelSize = 0.026
): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  shape.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) {
    const prev = pts[i - 1];
    const curr = pts[i];
    const mx = (prev[0] + curr[0]) * 0.5;
    const my = (prev[1] + curr[1]) * 0.5;
    shape.quadraticCurveTo(prev[0], prev[1], mx, my);
  }
  const last = pts[pts.length - 1];
  shape.lineTo(last[0], last[1]);
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: bevelSize,
    bevelSize: bevelSize * 0.9,
    bevelSegments: 5,
    curveSegments: 24,
  });
  geo.center();
  return geo;
}

/**
 * Build one complete, seamless, Pixar-style animated 3D Chibi Dolphin mascot rig
 * facing +Z locally, with rich PBR materials, expressive eyes/smile, and toggleable accessories.
 */
export function buildPixarDolphinRig(quality: 'high' | 'low' = 'high'): PixarDolphinRig {
  const segU = quality === 'low' ? 38 : 64;
  const segV = quality === 'low' ? 28 : 44;

  const skinTex = createPixarSkinTexture();
  const zEmblemTex = createZEmblemTexture();

  const skinMat = new THREE.MeshPhysicalMaterial({
    map: skinTex,
    roughness: 0.22,
    metalness: 0.02,
    clearcoat: 0.85,
    clearcoatRoughness: 0.12,
  });

  const solidBlueMat = new THREE.MeshPhysicalMaterial({
    color: 0x3ec7ff,
    roughness: 0.22,
    metalness: 0.02,
    clearcoat: 0.85,
    clearcoatRoughness: 0.12,
  });

  const scleraMat = new THREE.MeshPhysicalMaterial({
    color: 0x0b1636,
    roughness: 0.05,
    clearcoat: 1.0,
    clearcoatRoughness: 0.03,
  });

  const irisGlowMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
  const highlightMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const lidMat = new THREE.MeshPhysicalMaterial({
    color: 0x3abef5,
    roughness: 0.26,
    clearcoat: 0.7,
  });
  const mouthCavityMat = new THREE.MeshStandardMaterial({ color: 0x7c1d3d, roughness: 0.65 });
  const tongueMat = new THREE.MeshPhysicalMaterial({ color: 0xff6b94, roughness: 0.35, clearcoat: 0.45 });
  const lipLineMat = new THREE.MeshStandardMaterial({ color: 0x35405e, roughness: 0.5 });

  // Accessory Materials
  const violetBandMat = new THREE.MeshPhysicalMaterial({
    color: 0x7c3aed,
    roughness: 0.18,
    metalness: 0.25,
    clearcoat: 0.9,
  });
  const neonRimMat = new THREE.MeshPhysicalMaterial({
    color: 0x38bdf8,
    emissive: 0x38bdf8,
    emissiveIntensity: 0.55,
    transparent: true,
    opacity: 0.62,
    roughness: 0.1,
    clearcoat: 1.0,
  });
  const earPadMat = new THREE.MeshStandardMaterial({ color: 0x1e1b4b, roughness: 0.55 });
  const earLogoMat = new THREE.MeshBasicMaterial({ map: zEmblemTex });
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xffd13b,
    emissive: 0x7a4b00,
    emissiveIntensity: 0.2,
    roughness: 0.18,
    metalness: 0.88,
  });
  const whiteMat = new THREE.MeshPhysicalMaterial({ color: 0xf8fafc, roughness: 0.28, clearcoat: 0.4 });
  const navyMat = new THREE.MeshStandardMaterial({ color: 0x1e3a8a, roughness: 0.42 });

  const rootGroup = new THREE.Group();
  rootGroup.name = 'PixarDolphinRoot';

  const bodyJoint = new THREE.Group();
  rootGroup.add(bodyJoint);

  // Split smooth surface vertices across body + articulated tail segments?
  // Using a single continuous UV surface for front-to-peduncle (u in 0..0.78) + smooth nested tail segment (u in 0.72..1.0)
  // gives BOTH 100% seamless organic skin AND crisp smooth tail-wave articulation!
  const buildTubeSection = (uStart: number, uEnd: number, stepsU: number, capStart: boolean, capEnd: boolean) => {
    const pos: number[] = [];
    const uvs: number[] = [];
    const indices: number[] = [];

    for (let i = 0; i <= stepsU; i++) {
      const tU = i / stepsU;
      const u = lerp(uStart, uEnd, tU);
      const sec = sampleCrossSection(u);
      // At junction seams, slightly narrow inner cap seamlessly
      const shrink = (i === 0 && capStart) ? 0.08 : (i === stepsU && capEnd) ? 0.08 : 1.0;

      for (let j = 0; j <= segV; j++) {
        const phi = (j / segV) * Math.PI * 2;
        const p = evalBodySurface(u, phi);
        if (shrink < 1) {
          p.x *= shrink;
          p.y = lerp(sec.yCenter, p.y, shrink);
        }
        pos.push(p.x, p.y, p.z);
        uvs.push(j / segV, 1 - u);
      }
    }

    const row = segV + 1;
    for (let i = 0; i < stepsU; i++) {
      for (let j = 0; j < segV; j++) {
        const a = i * row + j;
        const b = (i + 1) * row + j;
        const c = (i + 1) * row + (j + 1);
        const d = i * row + (j + 1);
        indices.push(a, b, d);
        indices.push(b, c, d);
      }
    }

    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    g.setIndex(indices);
    g.computeVertexNormals();
    return g;
  };

  // Continuous seamless body from snout tip (0.0) -> tapered peduncle (0.80)
  const mainBodyGeo = buildTubeSection(0.0, 0.80, segU, true, true);
  const mainBodyMesh = new THREE.Mesh(mainBodyGeo, skinMat);
  bodyJoint.add(mainBodyMesh);

  // Head anchor group sitting naturally on upper front head for eyes/mouth/hats
  const headJoint = new THREE.Group();
  headJoint.position.set(0, 0.02, 0.42);
  bodyJoint.add(headJoint);

  // Dorsal crescent fin (organic curved silhouette)
  const dorsalGeo = buildSweptFinGeometry(
    [
      [0.0, -0.02],
      [0.24, 0.06],
      [-0.08, 0.40],
      [-0.22, 0.42],
      [-0.14, 0.14],
      [-0.20, -0.02],
    ],
    0.045,
    0.028
  );
  dorsalGeo.rotateY(Math.PI / 2);
  const dorsalFin = new THREE.Mesh(dorsalGeo, solidBlueMat);
  dorsalFin.position.set(0, 0.41, -0.05);
  bodyJoint.add(dorsalFin);

  // Expressive teardrop flippers
  const createFlipper = (side: -1 | 1) => {
    const pivot = new THREE.Group();
    pivot.position.set(side * 0.27, -0.14, 0.22);
    const finGeo = buildSweptFinGeometry(
      [
        [0, 0.04],
        [0.14, -0.04],
        [0.42, -0.22],
        [0.36, -0.34],
        [0.10, -0.24],
        [-0.02, -0.08],
      ],
      0.036,
      0.024
    );
    const finMesh = new THREE.Mesh(finGeo, solidBlueMat);
    finMesh.scale.set(side * 1.0, 1.0, 1.12);
    finMesh.position.set(side * 0.19, -0.13, -0.04);
    finMesh.rotation.y = side * -0.42;
    finMesh.rotation.x = 0.25;
    pivot.add(finMesh);
    return pivot;
  };
  const flipperL = createFlipper(-1);
  const flipperR = createFlipper(1);
  bodyJoint.add(flipperL, flipperR);

  // Tail Mid + Tail Fluke articulated joints
  const tailMidJoint = new THREE.Group();
  tailMidJoint.position.set(0, -0.055, -0.56);
  bodyJoint.add(tailMidJoint);

  // Overlapping tapered tail bridge shifted into tailMidJoint's local coords
  const tailBridgeGeo = buildTubeSection(0.70, 0.99, Math.max(14, Math.round(segU * 0.35)), true, true);
  tailBridgeGeo.translate(0, 0.055, 0.56);
  const tailBridgeMesh = new THREE.Mesh(tailBridgeGeo, skinMat);
  tailMidJoint.add(tailBridgeMesh);

  const tailTipJoint = new THREE.Group();
  tailTipJoint.position.set(0, -0.055, -0.45);
  tailMidJoint.add(tailTipJoint);

  // Crescent Twin Tail Flukes (sleek sculpted twin blades)
  const buildTailLobe = (side: -1 | 1) => {
    const lobeGeo = buildSweptFinGeometry(
      [
        [0.0, 0.04],
        [side * 0.26, -0.05],
        [side * 0.44, -0.22],
        [side * 0.24, -0.24],
        [side * 0.06, -0.12],
      ],
      0.030,
      0.020
    );
    lobeGeo.rotateX(Math.PI * 0.48);
    const mesh = new THREE.Mesh(lobeGeo, solidBlueMat);
    mesh.position.set(side * 0.19, 0.0, -0.12);
    return mesh;
  };
  tailTipJoint.add(buildTailLobe(-1), buildTailLobe(1));

  // Expressive Pixar Glossy Eyes + Blinking Eyelids mounted cleanly on cheek curve
  const createPixarEye = (side: -1 | 1) => {
    const eyeGrp = new THREE.Group();
    // Surface position right around u=0.20, lateral eye angle
    eyeGrp.position.set(side * 0.265, 0.068, 0.16);
    eyeGrp.rotation.y = side * 0.48;
    eyeGrp.rotation.x = -0.08;

    const eyeball = new THREE.Mesh(new THREE.SphereGeometry(0.088, 24, 24), scleraMat);
    eyeball.scale.set(0.96, 1.15, 0.56);
    eyeGrp.add(eyeball);

    // Soft sky-blue lower iris crescent highlight (makes eyes alive like Pixar!)
    const lowerIris = new THREE.Mesh(
      new THREE.RingGeometry(0.032, 0.062, 24, 1, Math.PI * 1.12, Math.PI * 0.76),
      irisGlowMat
    );
    lowerIris.position.set(0, -0.012, 0.049);
    eyeGrp.add(lowerIris);

    const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.036, 14, 14), highlightMat);
    pupil.position.set(side * -0.022, 0.034, 0.046);
    pupil.scale.set(0.92, 0.92, 0.5);
    eyeGrp.add(pupil);

    const microGlint = new THREE.Mesh(new THREE.SphereGeometry(0.016, 10, 10), highlightMat);
    microGlint.position.set(side * 0.026, -0.026, 0.048);
    eyeGrp.add(microGlint);

    // Smooth wrap eyelid dome pivoting cleanly downward for blink / sleep / happy squint
    const lid = new THREE.Mesh(
      new THREE.SphereGeometry(0.092, 20, 16, 0, Math.PI * 2, 0, Math.PI * 0.54),
      lidMat
    );
    lid.scale.set(0.98, 1.16, 0.58);
    lid.rotation.x = -Math.PI * 0.54; // open by default
    eyeGrp.add(lid);

    headJoint.add(eyeGrp);
    return { group: eyeGrp, pupil, lid };
  };

  const eyeLeft = createPixarEye(-1);
  const eyeRight = createPixarEye(1);

  // Curved natural smile seam + joyous open-mouth pink tongue for celebration/happy expressions
  const smileMesh = new THREE.Mesh(
    new THREE.TorusGeometry(0.115, 0.012, 10, 24, Math.PI * 0.92),
    lipLineMat
  );
  smileMesh.position.set(0, -0.075, 0.44);
  smileMesh.rotation.set(Math.PI * 0.72, 0, 0);
  headJoint.add(smileMesh);

  const openMouth = new THREE.Group();
  openMouth.position.set(0, -0.088, 0.415);
  const cavity = new THREE.Mesh(
    new THREE.SphereGeometry(0.095, 20, 16, 0, Math.PI * 2, 0, Math.PI * 0.55),
    mouthCavityMat
  );
  cavity.scale.set(1.15, 0.85, 0.82);
  cavity.rotation.x = Math.PI * 0.92;
  openMouth.add(cavity);

  const tongue = new THREE.Mesh(new THREE.SphereGeometry(0.062, 16, 12), tongueMat);
  tongue.scale.set(1.12, 0.42, 0.9);
  tongue.position.set(0, -0.025, 0.02);
  openMouth.add(tongue);
  openMouth.visible = false;
  headJoint.add(openMouth);

  // ================= ICONIC PIXAR ACCESSORIES =================
  const accessories: Record<string, THREE.Object3D> = {};

  // 1. Aurora Headphones + Clear Glowing Visor + Gold Star + Glowing "Z" Earcups (Matches Reference!)
  const hpGroup = new THREE.Group();
  const headband = new THREE.Mesh(
    new THREE.TorusGeometry(0.328, 0.036, 14, 36, Math.PI * 1.08),
    violetBandMat
  );
  headband.position.set(0, 0.07, -0.02);
  headband.rotation.z = -Math.PI * 0.04;
  hpGroup.add(headband);

  // Clear glowing iridescent front visor brim
  const visor = new THREE.Mesh(
    new THREE.TorusGeometry(0.305, 0.042, 12, 28, Math.PI * 0.72),
    neonRimMat
  );
  visor.position.set(0, 0.24, 0.16);
  visor.rotation.set(Math.PI * 0.62, 0, Math.PI * 0.14);
  hpGroup.add(visor);

  [-1, 1].forEach((side) => {
    const ear = new THREE.Group();
    ear.position.set(side * 0.335, 0.055, -0.02);
    ear.rotation.y = side * (Math.PI / 2);

    const cushion = new THREE.Mesh(new THREE.TorusGeometry(0.095, 0.03, 12, 24), earPadMat);
    ear.add(cushion);

    const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.098, 0.098, 0.045, 24), violetBandMat);
    shell.rotation.x = Math.PI / 2;
    shell.position.z = 0.022;
    ear.add(shell);

    const badge = new THREE.Mesh(new THREE.CircleGeometry(0.082, 24), earLogoMat);
    badge.position.z = 0.047;
    ear.add(badge);

    if (side === 1) {
      // Cute gold star pin on left temple cuff
      const starPin = new THREE.Mesh(new THREE.OctahedronGeometry(0.038, 0), goldMat);
      starPin.scale.set(1, 1, 0.45);
      starPin.position.set(-0.04, 0.11, 0.03);
      ear.add(starPin);
    }
    hpGroup.add(ear);
  });
  hpGroup.visible = false;
  headJoint.add(hpGroup);
  accessories.headphones = hpGroup;

  // 2. Royal Crown
  const crownGroup = new THREE.Group();
  crownGroup.position.set(0, 0.33, 0.02);
  const crownBase = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.125, 0.075, 24), goldMat);
  crownGroup.add(crownBase);
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2;
    const spike = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.09, 10), goldMat);
    spike.position.set(Math.cos(a) * 0.125, 0.068, Math.sin(a) * 0.125);
    crownGroup.add(spike);
    const jewel = new THREE.Mesh(
      new THREE.SphereGeometry(0.02, 10, 10),
      i % 2 === 0 ? neonRimMat : tongueMat
    );
    jewel.position.set(Math.cos(a) * 0.125, 0.115, Math.sin(a) * 0.125);
    crownGroup.add(jewel);
  }
  crownGroup.visible = false;
  headJoint.add(crownGroup);
  accessories.crown = crownGroup;

  // 3. Sailor Cap
  const sailorGroup = new THREE.Group();
  sailorGroup.position.set(0, 0.32, 0.02);
  sailorGroup.rotation.x = -0.14;
  const sailorBrim = new THREE.Mesh(new THREE.TorusGeometry(0.155, 0.038, 12, 24), whiteMat);
  sailorBrim.rotation.x = Math.PI / 2;
  sailorGroup.add(sailorBrim);
  const sailorTop = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.145, 0.085, 24), whiteMat);
  sailorTop.position.y = 0.04;
  sailorGroup.add(sailorTop);
  const sailorStripe = new THREE.Mesh(new THREE.CylinderGeometry(0.156, 0.154, 0.024, 24), navyMat);
  sailorStripe.position.y = 0.015;
  sailorGroup.add(sailorStripe);
  sailorGroup.visible = false;
  headJoint.add(sailorGroup);
  accessories.sailor = sailorGroup;

  // 4. Star Sunglasses / Scholar Reading Glasses
  const glassesGroup = new THREE.Group();
  glassesGroup.position.set(0, 0.075, 0.25);
  [-1, 1].forEach((side) => {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.088, 0.015, 10, 20), goldMat);
    ring.position.set(side * 0.195, 0, 0);
    ring.rotation.y = side * 0.35;
    glassesGroup.add(ring);
    const lens = new THREE.Mesh(
      new THREE.CircleGeometry(0.082, 20),
      new THREE.MeshPhysicalMaterial({
        color: 0xfef08a,
        transparent: true,
        opacity: 0.45,
        roughness: 0.1,
        clearcoat: 1.0,
      })
    );
    lens.position.set(side * 0.195, 0, 0.004);
    lens.rotation.y = side * 0.35;
    glassesGroup.add(lens);
  });
  const bridge = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.18, 8), goldMat);
  bridge.rotation.z = Math.PI / 2;
  bridge.position.z = 0.06;
  glassesGroup.add(bridge);
  glassesGroup.visible = false;
  headJoint.add(glassesGroup);
  accessories.starGlasses = glassesGroup;
  accessories.reading_glasses = glassesGroup;

  // 5. Starfish Glow Wand on Flipper
  const wandGroup = new THREE.Group();
  wandGroup.position.set(-0.34, -0.18, 0.12);
  wandGroup.rotation.z = 0.42;
  const wandStick = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.012, 0.42, 12), whiteMat);
  wandStick.position.y = 0.18;
  wandGroup.add(wandStick);
  const starTip = new THREE.Mesh(new THREE.OctahedronGeometry(0.085, 0), goldMat);
  starTip.scale.set(1, 1, 0.42);
  starTip.position.y = 0.42;
  wandGroup.add(starTip);
  wandGroup.visible = false;
  flipperL.add(wandGroup);
  accessories.star_wand = wandGroup;

  // 6. Aurora Ribbon Scarf around chest
  const scarfGroup = new THREE.Group();
  scarfGroup.position.set(0, -0.04, 0.25);
  scarfGroup.rotation.x = 0.25;
  const scarfRing = new THREE.Mesh(new THREE.TorusGeometry(0.31, 0.036, 12, 32), neonRimMat);
  scarfRing.rotation.x = Math.PI / 2;
  scarfGroup.add(scarfRing);
  scarfGroup.visible = false;
  bodyJoint.add(scarfGroup);
  accessories.aurora_scarf = scarfGroup;

  // 7. Beach Ball
  const ballGroup = new THREE.Group();
  ballGroup.position.set(0.38, 0.28, 0.56);
  const ballGeo = new THREE.SphereGeometry(0.24, 24, 24);
  const ballMat = new THREE.MeshPhysicalMaterial({
    color: 0xff6b94,
    roughness: 0.18,
    clearcoat: 0.9,
  });
  const ballMesh = new THREE.Mesh(ballGeo, ballMat);
  const stripe = new THREE.Mesh(new THREE.TorusGeometry(0.238, 0.035, 10, 28), goldMat);
  ballGroup.add(ballMesh, stripe);
  ballGroup.visible = false;
  rootGroup.add(ballGroup);
  accessories.beachBall = ballGroup;

  const applyAccessories = (opts: {
    hat?: string;
    accessoryId?: string;
    glasses?: boolean;
    ball?: boolean;
    showBook?: boolean;
  }) => {
    const key = (opts.accessoryId || opts.hat || 'none').trim();
    const showHp = key === 'headphones' || opts.hat === 'headphones';
    const showCrown = key === 'crown' || opts.hat === 'crown';
    const showSailor = key === 'sailor' || key === 'explorer_hat' || opts.hat === 'sailor';
    const showGlasses = Boolean(opts.glasses) || key === 'starGlasses' || key === 'reading_glasses' || key === 'diving_goggles';
    const showWand = key === 'star_wand' || key === 'starWand' || key === 'pearl_shell';
    const showScarf = key === 'aurora_scarf' || key === 'scholar_ribbon';
    const showBall = Boolean(opts.ball) || key === 'beachBall';

    hpGroup.visible = showHp;
    crownGroup.visible = showCrown;
    sailorGroup.visible = showSailor;
    glassesGroup.visible = showGlasses;
    wandGroup.visible = showWand;
    scarfGroup.visible = showScarf;
    ballGroup.visible = showBall;
  };

  let meshCount = 0;
  let triangleCount = 0;
  rootGroup.traverse((obj) => {
    const m = obj as THREE.Mesh;
    if (m.isMesh && m.geometry) {
      meshCount += 1;
      const idx = m.geometry.getIndex();
      triangleCount += idx ? idx.count / 3 : (m.geometry.attributes.position?.count || 0) / 3;
    }
  });

  const update: PixarDolphinRig['update'] = ({
    timeSec,
    pose,
    intensity = 'normal',
    swimSpeed = 1,
    blinkAmount = 0,
    gazeX = 0,
    gazeY = 0,
    reducedMotion = false,
    flipAngle = 0,
  }) => {
    const t = reducedMotion ? 0 : timeSec * clamp(swimSpeed, 0.4, 2.2);
    const mult = intensity === 'soft' ? 0.65 : intensity === 'playful' ? 1.35 : 1.0;

    let bobY = reducedMotion ? 0 : Math.sin(t * 2.1) * 0.08 * mult;
    let bodyPitch = reducedMotion ? 0 : Math.sin(t * 2.1 - 0.6) * 0.06 * mult;
    let bodyYaw = reducedMotion ? 0 : Math.sin(t * 1.4) * 0.07 * mult;
    let bodyRoll = flipAngle;
    let headPitch = reducedMotion ? 0 : Math.sin(t * 2.0) * 0.04;
    let headYaw = clamp(-gazeX * 0.25, -0.32, 0.32);
    let headRoll = 0;
    let tailFreq = 4.6;
    let tailAmp = 0.22 * mult;
    let flipSwing = reducedMotion ? 0 : Math.sin(t * 2.4) * 0.14 * mult;
    let waveArm = 0;
    let sleepClose = 0;
    let happySquint = 0;
    let mouthOpen = false;

    const p = String(pose).toLowerCase();
    if (p === 'wave' || p === 'waving' || p === 'greeting' || p === 'happy' || p === 'petted') {
      bobY = reducedMotion ? 0 : Math.abs(Math.sin(t * 3.8)) * 0.14;
      waveArm = reducedMotion ? 0.8 : 0.85 + Math.sin(t * 8.0) * 0.42;
      happySquint = 0.55;
      mouthOpen = true;
    } else if (p === 'flip' || p === 'celebrating' || p === 'dancing' || p === 'leveling_up') {
      tailFreq = 7.2;
      tailAmp = 0.34 * mult;
      happySquint = 0.42;
      mouthOpen = true;
    } else if (p === 'playball' || p === 'playing') {
      bobY = reducedMotion ? 0 : Math.abs(Math.sin(t * 3.6)) * 0.16;
      bodyPitch = -0.14;
      mouthOpen = true;
      if (ballGroup.visible) {
        ballGroup.position.set(0.38, 0.28 + Math.abs(Math.sin(t * 3.8)) * 0.38, 0.56);
        ballGroup.rotation.y = t * 2.4;
      }
    } else if (p === 'thinking' || p === 'curious' || p === 'reading' || p === 'listening') {
      headRoll = 0.20;
      headYaw += 0.14;
      headPitch = p === 'reading' ? 0.12 : -0.06;
      tailFreq = 2.4;
      tailAmp = 0.10;
    } else if (p === 'sleep' || p === 'sleeping' || p === 'sleepy') {
      bobY = reducedMotion ? 0 : Math.sin(t * 0.9) * 0.04;
      headPitch = 0.16;
      tailFreq = 1.6;
      tailAmp = 0.06;
      sleepClose = 1.0;
    }

    bodyJoint.position.y = bobY;
    bodyJoint.rotation.set(bodyPitch, bodyYaw, bodyRoll);

    headJoint.rotation.set(headPitch + clamp(-gazeY * 0.18, -0.22, 0.22), headYaw, headRoll);

    // Dual-stage undulating tail sweep
    tailMidJoint.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq) * tailAmp * 0.72;
    tailMidJoint.rotation.x = reducedMotion ? 0 : Math.sin(t * tailFreq * 0.85) * tailAmp * 0.35;
    tailTipJoint.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq - 1.1) * tailAmp * 1.1;
    tailTipJoint.rotation.x = reducedMotion ? 0 : Math.sin(t * tailFreq * 0.85 - 0.9) * tailAmp * 0.65;

    flipperL.rotation.set(flipSwing - waveArm, 0, -0.12 - waveArm * 0.65);
    flipperR.rotation.set(-flipSwing, 0, 0.12);
    dorsalFin.rotation.z = reducedMotion ? 0 : Math.sin(t * tailFreq - 0.5) * 0.04;

    const px = clamp(gazeX * 0.015, -0.016, 0.016);
    const py = clamp(-gazeY * 0.015, -0.016, 0.016);
    eyeLeft.pupil.position.set(-0.022 + px, 0.034 + py, 0.046);
    eyeRight.pupil.position.set(0.022 + px, 0.034 + py, 0.046);

    const closeVal = clamp(Math.max(blinkAmount, sleepClose, happySquint * 0.45), 0, 1);
    eyeLeft.lid.rotation.x = lerp(-Math.PI * 0.54, 0.06, closeVal);
    eyeRight.lid.rotation.x = lerp(-Math.PI * 0.54, 0.06, closeVal);

    smileMesh.visible = !mouthOpen;
    openMouth.visible = mouthOpen;
    if (mouthOpen && !reducedMotion) {
      openMouth.scale.set(1, 0.92 + Math.sin(t * 7.5) * 0.12, 1);
    }

    if (wandGroup.visible && !reducedMotion) {
      wandGroup.rotation.z = 0.42 + Math.sin(t * 3.0) * 0.16;
    }
  };

  const dispose = () => {
    const geos = new Set<THREE.BufferGeometry>();
    const mats = new Set<THREE.Material>();
    const texs = new Set<THREE.Texture>();
    rootGroup.traverse((obj) => {
      const m = obj as THREE.Mesh;
      if (m.geometry) geos.add(m.geometry);
      const list = Array.isArray(m.material) ? m.material : m.material ? [m.material] : [];
      list.forEach((mat) => {
        mats.add(mat);
        const phys = mat as THREE.MeshPhysicalMaterial;
        if (phys.map) texs.add(phys.map);
      });
    });
    geos.forEach((g) => g.dispose());
    texs.forEach((t) => t.dispose());
    mats.forEach((m) => m.dispose());
  };

  return {
    rootGroup,
    bodyJoint,
    headJoint,
    tailMidJoint,
    tailTipJoint,
    flipperL,
    flipperR,
    dorsalFin,
    eyeLeft,
    eyeRight,
    smileMesh,
    openMouth,
    accessories,
    triangleCount: Math.round(triangleCount),
    meshCount,
    applyAccessories,
    update,
    dispose,
  };
}
