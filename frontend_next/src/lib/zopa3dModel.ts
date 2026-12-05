import * as THREE from 'three';
import type { ZopaAccessoryId, ZopaIntensity } from './zopaBus';

export type Zopa3DPoseExpression =
  | 'idle'
  | 'swimming'
  | 'greeting'
  | 'floating'
  | 'blinking'
  | 'looking_around'
  | 'following_cursor'
  | 'happy'
  | 'excited'
  | 'curious'
  | 'thinking'
  | 'confused'
  | 'sleeping'
  | 'waking_up'
  | 'reading'
  | 'listening'
  | 'speaking'
  | 'celebrating'
  | 'encouraging'
  | 'dancing'
  | 'playing'
  | 'discovering'
  | 'leveling_up'
  | 'sleepy'
  | 'petted'
  | 'waving'
  | 'proud'
  | 'shy';

export interface ZopaBonesMap {
  root: THREE.Bone;
  spine1: THREE.Bone;
  headBone: THREE.Bone;
  spine2: THREE.Bone;
  peduncle: THREE.Bone;
  tailFluke: THREE.Bone;
  flipperL: THREE.Bone;
  flipperR: THREE.Bone;
  dorsal: THREE.Bone;
}

export interface ZopaRig3DInstance {
  rootGroup: THREE.Group;
  skinnedMesh: THREE.SkinnedMesh;
  skeleton: THREE.Skeleton;
  bones: ZopaBonesMap;
  eyeLeftGroup: THREE.Group;
  eyeRightGroup: THREE.Group;
  pupilLeft: THREE.Mesh;
  pupilRight: THREE.Mesh;
  upperLidLeft: THREE.Mesh;
  upperLidRight: THREE.Mesh;
  lowerLidLeft: THREE.Mesh;
  lowerLidRight: THREE.Mesh;
  smileMesh: THREE.Mesh;
  openMouthMesh: THREE.Group;
  cheekLeft: THREE.Mesh;
  cheekRight: THREE.Mesh;
  accessories: Record<string, THREE.Object3D>;
  bookProp: THREE.Group;
  triangleCount: number;
  meshCount: number;
  boneCount: number;
  setAccessory: (accessoryId: string, forceHeadphones?: boolean, showBook?: boolean) => void;
  updateAnimation: (params: {
    timeSec: number;
    expression: Zopa3DPoseExpression;
    intensity: ZopaIntensity;
    swimSpeed: number;
    blinkAmount: number;
    gazeX: number;
    gazeY: number;
    reducedMotion: boolean;
  }) => void;
  dispose: () => void;
}

const BONE_INDEX = {
  root: 0,
  spine1: 1,
  headBone: 2,
  spine2: 3,
  peduncle: 4,
  tailFluke: 5,
  flipperL: 6,
  flipperR: 7,
  dorsal: 8,
} as const;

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

interface BodySample {
  x: number;
  yCenter: number;
  topR: number;
  botR: number;
  sideR: number;
}

// Catmull-Rom spline curves defining the plump Pixar baby-dolphin silhouette
// Control points along u in [0..1] where u=0 is snout tip (+0.98) and u=1 is tail root (-0.98)
const SPINE_Y_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(0.0, -0.055, 0),
    new THREE.Vector3(0.10, -0.068, 0),
    new THREE.Vector3(0.22, 0.022, 0),
    new THREE.Vector3(0.38, 0.048, 0),
    new THREE.Vector3(0.58, 0.018, 0),
    new THREE.Vector3(0.80, -0.032, 0),
    new THREE.Vector3(1.0, -0.055, 0),
  ],
  false,
  'centripetal',
  0.5
);

const PROFILE_RADII_CURVE = new THREE.CatmullRomCurve3(
  [
    // Vector3(topR, botR, sideR) sampled uniformly along u
    new THREE.Vector3(0.012, 0.012, 0.014), // u=0.00 snout tip
    new THREE.Vector3(0.095, 0.078, 0.118), // u=0.06 cute short upturned rostrum
    new THREE.Vector3(0.155, 0.128, 0.175), // u=0.13 snout-melon crease (soft)
    new THREE.Vector3(0.355, 0.258, 0.330), // u=0.24 high plump Pixar melon
    new THREE.Vector3(0.405, 0.332, 0.368), // u=0.38 chubby chest & cheek fullness
    new THREE.Vector3(0.348, 0.305, 0.318), // u=0.55 mid-torso
    new THREE.Vector3(0.168, 0.155, 0.145), // u=0.76 tail taper
    new THREE.Vector3(0.078, 0.074, 0.065), // u=0.90 peduncle
    new THREE.Vector3(0.050, 0.048, 0.042), // u=1.00 fluke junction
  ],
  false,
  'centripetal',
  0.5
);

const PROFILE_US = [0.0, 0.06, 0.13, 0.24, 0.38, 0.55, 0.76, 0.90, 1.0];

function sampleCurveAtU(curve: THREE.CatmullRomCurve3, uStops: number[], u: number): THREE.Vector3 {
  const cu = clamp(u, 0, 1);
  // Map u into piecewise parameter t in [0..1] matching uStops
  let seg = 0;
  while (seg < uStops.length - 2 && cu > uStops[seg + 1]) seg++;
  const u0 = uStops[seg];
  const u1 = uStops[seg + 1];
  const localT = clamp((cu - u0) / (u1 - u0 || 1), 0, 1);
  const t = (seg + localT) / (uStops.length - 1);
  return curve.getPoint(t);
}

const SPINE_US = [0.0, 0.10, 0.22, 0.38, 0.58, 0.80, 1.0];

/**
 * Evaluates the sculpted Pixar baby-dolphin cross-section along u in [0..1]
 * where u=0 is snout tip (+0.98) and u=1 is tail peduncle tip (-0.98).
 */
function sampleDolphinCrossSection(u: number): BodySample {
  const cu = clamp(u, 0, 1);
  const x = lerp(0.98, -0.98, cu);
  const spinePt = sampleCurveAtU(SPINE_Y_CURVE, SPINE_US, cu);
  const radPt = sampleCurveAtU(PROFILE_RADII_CURVE, PROFILE_US, cu);

  // Extra soft rounded nose-cap closure at very tip (u < 0.045) so tip is completely smooth
  const tipSmooth = cu < 0.045 ? Math.pow(Math.sin((cu / 0.045) * Math.PI * 0.5), 0.78) : 1;

  return {
    x,
    yCenter: spinePt.y,
    topR: Math.max(0.008, radPt.x * (cu < 0.045 ? lerp(0.18, 1, tipSmooth) : 1)),
    botR: Math.max(0.008, radPt.y * (cu < 0.045 ? lerp(0.18, 1, tipSmooth) : 1)),
    sideR: Math.max(0.009, radPt.z * (cu < 0.045 ? lerp(0.20, 1, tipSmooth) : 1)),
  };
}

/**
 * Evaluates exact 3D skin surface coordinates at longitudinal parameter u and radial angle theta.
 * Used for both mesh generation and exact facial feature attachment.
 */
function evaluateSurfacePoint(u: number, theta: number, normalOffset = 0): THREE.Vector3 {
  const sec = sampleDolphinCrossSection(u);
  const sinT = Math.sin(theta);
  const cosT = Math.cos(theta);
  const ry = sinT >= 0 ? sec.topR : sec.botR;
  // Soft chubby cheek & flank fullness
  const cheekSwell =
    smoothstep(0.12, 0.24, u) *
    (1 - smoothstep(0.28, 0.42, u)) *
    smoothstep(0.2, -0.5, sinT) *
    0.026;
  const flankFullness = 1 + 0.055 * Math.pow(Math.abs(cosT), 2);
  const y = sec.yCenter + sinT * (ry + normalOffset);
  const z = cosT * (sec.sideR * flankFullness + cheekSwell + normalOffset);
  return new THREE.Vector3(sec.x, y, z);
}

interface SkinVertexBuilder {
  positions: number[];
  colors: number[];
  uvs: number[];
  skinIndices: number[];
  skinWeights: number[];
  indices: number[];
  morphSmile: number[];
  morphJaw: number[];
  morphBrow: number[];
}

function pushVertex(
  buf: SkinVertexBuilder,
  x: number,
  y: number,
  z: number,
  r: number,
  g: number,
  b: number,
  u: number,
  v: number,
  i0: number,
  w0: number,
  i1 = 0,
  w1 = 0,
  i2 = 0,
  w2 = 0,
  dxSmile = 0,
  dySmile = 0,
  dzSmile = 0,
  dxJaw = 0,
  dyJaw = 0,
  dzJaw = 0,
  dyBrow = 0
): number {
  const idx = buf.positions.length / 3;
  buf.positions.push(x, y, z);
  buf.colors.push(r, g, b);
  buf.uvs.push(u, v);
  buf.morphSmile.push(x + dxSmile, y + dySmile, z + dzSmile);
  buf.morphJaw.push(x + dxJaw, y + dyJaw, z + dzJaw);
  buf.morphBrow.push(x, y + dyBrow, z);

  const sum = w0 + w1 + w2 || 1;
  buf.skinIndices.push(i0, i1, i2, 0);
  buf.skinWeights.push(w0 / sum, w1 / sum, w2 / sum, 0);
  return idx;
}

function computeBodyWeights(x: number): [number, number, number, number, number, number] {
  if (x >= 0.20) {
    const t = smoothstep(0.16, 0.42, x);
    return [BONE_INDEX.spine1, 1 - t, BONE_INDEX.headBone, t, 0, 0];
  }
  if (x >= -0.22) {
    const t = smoothstep(0.20, -0.22, x);
    return [BONE_INDEX.spine1, 1 - t, BONE_INDEX.spine2, t, 0, 0];
  }
  if (x >= -0.64) {
    const t = smoothstep(-0.22, -0.64, x);
    return [BONE_INDEX.spine2, 1 - t, BONE_INDEX.peduncle, t, 0, 0];
  }
  const t = smoothstep(-0.64, -0.98, x);
  return [BONE_INDEX.peduncle, 1 - t * 0.65, BONE_INDEX.tailFluke, t * 0.65, 0, 0];
}

function computeBodyVertexColor(
  x: number,
  y: number,
  z: number,
  sinT: number,
  u: number
): [number, number, number] {
  const dorsalBright = new THREE.Color('#52EAFA');
  const dorsalMid = new THREE.Color('#27C4DF');
  const dorsalDeep = new THREE.Color('#138EB3');
  const bellyPearl = new THREE.Color('#FBFFFF');
  const cheekCoral = new THREE.Color('#FFA2A2');

  // Smooth cerulean-turquoise gradient: bright luminous aqua on melon & upper cheek, deeper ocean cyan along spine
  const topFactor = smoothstep(-0.1, 0.95, sinT);
  const backFactor = smoothstep(0.12, 0.95, u);
  const dorsalCol = dorsalBright
    .clone()
    .lerp(dorsalMid, clamp(topFactor * 0.48 + backFactor * 0.42, 0, 1))
    .lerp(dorsalDeep, clamp(topFactor * backFactor * 0.72, 0, 1));

  // Feathered creamy pearl-white belly contour curving up smoothly under cheeks & chest
  const bellyBoundary =
    x > 0.56
      ? -0.14 // cute snout lower lip & chin
      : x > 0.25
      ? -0.06 // sweeping white cheek/throat curve
      : x > -0.22
      ? 0.02 + Math.sin((x + 0.1) * 2.6) * 0.05 // plump pearl belly
      : lerp(-0.06, -0.45, smoothstep(-0.22, -0.88, x));

  const bellyBlend = smoothstep(bellyBoundary + 0.22, bellyBoundary - 0.16, sinT);
  const col = dorsalCol.lerp(bellyPearl, bellyBlend);

  // Soft warm coral-pink cheek blush right below the eye sockets (x ~ 0.49, y ~ -0.04, |z| ~ 0.29)
  const dx = (x - 0.49) / 0.16;
  const dy = (y + 0.035) / 0.12;
  const dz = (Math.abs(z) - 0.28) / 0.14;
  const cheekDist2 = dx * dx + dy * dy + dz * dz;
  if (cheekDist2 < 1.5) {
    const blush = Math.exp(-cheekDist2 * 2.1) * 0.42;
    col.lerp(cheekCoral, blush);
  }

  return [col.r, col.g, col.b];
}

/**
 * Generates subtle micro-roughness & subsurface shimmer textures in browser contexts
 * without darkening vertex colors (neutral white-grey multiplier).
 */
function createBrowserSkinMicroTextures(): {
  roughnessMap: THREE.CanvasTexture | null;
  bumpMap: THREE.CanvasTexture | null;
} {
  if (typeof document === 'undefined') {
    return { roughnessMap: null, bumpMap: null };
  }
  const size = 512;
  const rCanvas = document.createElement('canvas');
  rCanvas.width = size;
  rCanvas.height = size;
  const rCtx = rCanvas.getContext('2d');

  const bCanvas = document.createElement('canvas');
  bCanvas.width = size;
  bCanvas.height = size;
  const bCtx = bCanvas.getContext('2d');

  if (rCtx) {
    const grad = rCtx.createLinearGradient(0, 0, 0, size);
    grad.addColorStop(0, '#5a5a5a'); // glossy smooth dorsal skin
    grad.addColorStop(0.5, '#686868');
    grad.addColorStop(1, '#4c4c4c'); // pearlescent smooth belly
    rCtx.fillStyle = grad;
    rCtx.fillRect(0, 0, size, size);
    // Subtle aquatic skin sheen ripples
    for (let i = 0; i < 180; i++) {
      const rx = (i * 97) % size;
      const ry = (i * 53) % size;
      const rad = 10 + (i % 16);
      const rg = rCtx.createRadialGradient(rx, ry, 1, rx, ry, rad);
      rg.addColorStop(0, 'rgba(255,255,255,0.06)');
      rg.addColorStop(1, 'rgba(255,255,255,0)');
      rCtx.fillStyle = rg;
      rCtx.beginPath();
      rCtx.arc(rx, ry, rad, 0, Math.PI * 2);
      rCtx.fill();
    }
  }

  if (bCtx) {
    bCtx.fillStyle = '#808080';
    bCtx.fillRect(0, 0, size, size);
    for (let i = 0; i < 220; i++) {
      const bx = (i * 79) % size;
      const by = (i * 131) % size;
      bCtx.fillStyle = i % 2 === 0 ? 'rgba(255,255,255,0.025)' : 'rgba(0,0,0,0.025)';
      bCtx.beginPath();
      bCtx.arc(bx, by, 3 + (i % 5), 0, Math.PI * 2);
      bCtx.fill();
    }
  }

  const roughnessMap = new THREE.CanvasTexture(rCanvas);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;

  const bumpMap = new THREE.CanvasTexture(bCanvas);
  bumpMap.wrapS = THREE.RepeatWrapping;
  bumpMap.wrapT = THREE.RepeatWrapping;

  return { roughnessMap, bumpMap };
}

/**
 * Adds a sculpted, rounded volumetric fin mesh (dorsal, pectoral, or fluke)
 * with flared root fillet so it joins organically into the body mesh.
 */
function appendSweptFin(
  buf: SkinVertexBuilder,
  options: {
    spanSteps: number;
    chordSteps: number;
    rootBone: number;
    tipBone: number;
    pointAt: (s: number, c: number, ang: number) => {
      x: number;
      y: number;
      z: number;
      color: THREE.Color;
    };
  }
) {
  const { spanSteps, chordSteps, rootBone, tipBone, pointAt } = options;
  const ringVerts = (chordSteps + 1) * 2;
  const baseIndex = buf.positions.length / 3;

  for (let si = 0; si <= spanSteps; si++) {
    const s = si / spanSteps;
    const tipBlend = smoothstep(0.06, 0.62, s);

    for (let ri = 0; ri < ringVerts; ri++) {
      const half = ringVerts / 2;
      const isTop = ri < half;
      const c = isTop ? ri / (half - 1) : 1 - (ri - half) / (half - 1);
      const sideSign = isTop ? 1 : -1;
      const thicknessProfile = Math.pow(Math.sin(c * Math.PI), 0.78);
      const ang = sideSign * thicknessProfile;

      const pt = pointAt(s, c, ang);
      pushVertex(
        buf,
        pt.x,
        pt.y,
        pt.z,
        pt.color.r,
        pt.color.g,
        pt.color.b,
        c,
        s,
        rootBone,
        1 - tipBlend,
        tipBone,
        tipBlend
      );
    }
  }

  for (let si = 0; si < spanSteps; si++) {
    for (let ri = 0; ri < ringVerts; ri++) {
      const nextR = (ri + 1) % ringVerts;
      const a = baseIndex + si * ringVerts + ri;
      const b = baseIndex + (si + 1) * ringVerts + ri;
      const c = baseIndex + (si + 1) * ringVerts + nextR;
      const d = baseIndex + si * ringVerts + nextR;
      buf.indices.push(a, b, c, a, c, d);
    }
  }

  // Smooth rounded fin tip cap
  const tipCenter = pointAt(1, 0.48, 0);
  const tipCapIdx = pushVertex(
    buf,
    tipCenter.x,
    tipCenter.y,
    tipCenter.z,
    tipCenter.color.r,
    tipCenter.color.g,
    tipCenter.color.b,
    0.5,
    1,
    rootBone,
    0.04,
    tipBone,
    0.96
  );
  const lastRingStart = baseIndex + spanSteps * ringVerts;
  for (let ri = 0; ri < ringVerts; ri++) {
    const nextR = (ri + 1) % ringVerts;
    buf.indices.push(lastRingStart + ri, tipCapIdx, lastRingStart + nextR);
  }
}

/**
 * Builds the high-density Catmull-Rom volumetric Pixar baby-dolphin SkinnedMesh + 3 morph targets.
 */
function buildVolumetricDolphinGeometry(): {
  geometry: THREE.BufferGeometry;
  triangleCount: number;
} {
  const buf: SkinVertexBuilder = {
    positions: [],
    colors: [],
    uvs: [],
    skinIndices: [],
    skinWeights: [],
    indices: [],
    morphSmile: [],
    morphJaw: [],
    morphBrow: [],
  };

  // 1. Main Catmull-Rom Body (64 longitudinal x 44 radial smooth segments)
  const longSegs = 64;
  const radSegs = 44;

  for (let i = 0; i <= longSegs; i++) {
    const u = i / longSegs;
    const sec = sampleDolphinCrossSection(u);
    const [b0, w0, b1, w1, b2, w2] = computeBodyWeights(sec.x);

    for (let j = 0; j < radSegs; j++) {
      const theta = (j / radSegs) * Math.PI * 2;
      const sinT = Math.sin(theta);
      const pt = evaluateSurfacePoint(u, theta);
      const [r, g, b] = computeBodyVertexColor(pt.x, pt.y, pt.z, sinT, u);

      // Morph target 0: Cheek puff + smile lift
      const cheekMask =
        smoothstep(0.08, 0.22, u) *
        (1 - smoothstep(0.28, 0.42, u)) *
        smoothstep(0.35, -0.55, sinT);
      const dxSmile = 0;
      const dySmile = cheekMask * 0.022;
      const dzSmile = Math.sign(pt.z) * cheekMask * 0.024;

      // Morph target 1: Gentle joyful jaw drop on lower snout (u in 0.03..0.18, sinT < -0.1)
      const jawMask =
        smoothstep(0.02, 0.08, u) *
        (1 - smoothstep(0.14, 0.22, u)) *
        smoothstep(-0.08, -0.65, sinT);
      const dyJaw = -jawMask * 0.034;

      // Morph target 2: Curious brow lift (u in 0.16..0.28, sinT > 0.35)
      const browMask =
        smoothstep(0.14, 0.20, u) *
        (1 - smoothstep(0.25, 0.32, u)) *
        smoothstep(0.30, 0.85, sinT);
      const dyBrow = browMask * 0.024;

      pushVertex(
        buf,
        pt.x,
        pt.y,
        pt.z,
        r,
        g,
        b,
        u,
        j / radSegs,
        b0,
        w0,
        b1,
        w1,
        b2,
        w2,
        dxSmile,
        dySmile,
        dzSmile,
        0,
        dyJaw,
        0,
        dyBrow
      );
    }
  }

  for (let i = 0; i < longSegs; i++) {
    for (let j = 0; j < radSegs; j++) {
      const nextJ = (j + 1) % radSegs;
      const a = i * radSegs + j;
      const b = (i + 1) * radSegs + j;
      const c = (i + 1) * radSegs + nextJ;
      const d = i * radSegs + nextJ;
      buf.indices.push(a, d, c, a, c, b);
    }
  }

  // Smooth rounded snout tip cap & tail end cap
  const snoutTip = sampleDolphinCrossSection(0);
  const [sb0, sw0, sb1, sw1] = computeBodyWeights(snoutTip.x);
  const snoutCapIdx = pushVertex(
    buf,
    snoutTip.x + 0.012,
    snoutTip.yCenter,
    0,
    0.32,
    0.91,
    0.98,
    0,
    0.5,
    sb0,
    sw0,
    sb1,
    sw1
  );
  for (let j = 0; j < radSegs; j++) {
    const nextJ = (j + 1) % radSegs;
    buf.indices.push(snoutCapIdx, j, nextJ);
  }

  const tailEnd = sampleDolphinCrossSection(1);
  const [tb0, tw0, tb1, tw1] = computeBodyWeights(tailEnd.x);
  const tailCapIdx = pushVertex(
    buf,
    tailEnd.x - 0.01,
    tailEnd.yCenter,
    0,
    0.10,
    0.62,
    0.76,
    1,
    0.5,
    tb0,
    tw0,
    tb1,
    tw1
  );
  const tailRingStart = longSegs * radSegs;
  for (let j = 0; j < radSegs; j++) {
    const nextJ = (j + 1) % radSegs;
    buf.indices.push(tailCapIdx, tailRingStart + nextJ, tailRingStart + j);
  }

  const dorsalColBase = new THREE.Color('#2BD2EA');
  const dorsalColTip = new THREE.Color('#138BB0');
  const bellyColBase = new THREE.Color('#D4F6FA');

  // 2. Soft Pixar Rounded Swept Dorsal Fin (embedded seamlessly into torso back)
  appendSweptFin(buf, {
    spanSteps: 14,
    chordSteps: 9,
    rootBone: BONE_INDEX.spine1,
    tipBone: BONE_INDEX.dorsal,
    pointAt: (s, c, thicknessSide) => {
      // Flared root fillet at s < 0.20 blends smoothly into torso back
      const rootFillet = Math.pow(1 - s, 3) * 0.08;
      const chordLen = lerp(0.38, 0.075, Math.pow(s, 0.82)) + rootFillet;
      const sweepBack = Math.pow(s, 1.32) * 0.24;
      const xLead = -0.02 - sweepBack;
      const x = xLead - c * chordLen;
      const y = 0.27 + s * 0.31 - Math.pow(c - 0.25, 2) * 0.04 * (1 - s);
      const maxThick = lerp(0.068, 0.014, Math.pow(s, 0.72)) + rootFillet * 0.35;
      const z = thicknessSide * maxThick;
      const color = dorsalColBase.clone().lerp(dorsalColTip, s * 0.82);
      return { x, y, z, color };
    },
  });

  // 3. Left & Right Rounded Expressive Pectoral Flippers (embedded inside chest flanks)
  for (const side of [-1, 1] as const) {
    appendSweptFin(buf, {
      spanSteps: 14,
      chordSteps: 9,
      rootBone: BONE_INDEX.spine1,
      tipBone: side < 0 ? BONE_INDEX.flipperL : BONE_INDEX.flipperR,
      pointAt: (s, c, thicknessSide) => {
        const rootFillet = Math.pow(1 - s, 3) * 0.06;
        const chordLen = lerp(0.24, 0.07, Math.pow(s, 0.78)) * (1 + Math.sin(s * Math.PI) * 0.14) + rootFillet;
        const sweepBack = Math.pow(s, 1.25) * 0.20;
        const xLead = 0.18 - sweepBack;
        const x = xLead - c * chordLen;
        const zMag = 0.23 + s * 0.34;
        const z = side * zMag;
        const yDroop = -0.15 - s * 0.18 - Math.sin(s * Math.PI) * 0.028;
        const maxThick = lerp(0.046, 0.011, Math.pow(s, 0.76)) + rootFillet * 0.25;
        const y = yDroop + thicknessSide * maxThick;
        const color =
          thicknessSide >= 0
            ? dorsalColBase.clone().lerp(dorsalColTip, s * 0.72)
            : bellyColBase.clone().lerp(dorsalColTip, s * 0.60);
        return { x, y, z, color };
      },
    });
  }

  // 4. Horizontal Curved Crescent Tail Flukes (rounded Pixar lobes)
  for (const side of [-1, 1] as const) {
    appendSweptFin(buf, {
      spanSteps: 14,
      chordSteps: 9,
      rootBone: BONE_INDEX.peduncle,
      tipBone: BONE_INDEX.tailFluke,
      pointAt: (s, c, thicknessSide) => {
        const chordLen = lerp(0.21, 0.06, Math.pow(s, 0.86)) * (1 + Math.sin(s * Math.PI) * 0.30);
        const sweepBack = Math.pow(s, 1.16) * 0.25;
        const xLead = -0.89 - sweepBack;
        const x = xLead - c * chordLen;
        const z = side * (0.012 + s * 0.38);
        const maxThick = lerp(0.040, 0.010, Math.pow(s, 0.76));
        const y = -0.052 + Math.sin(s * Math.PI) * 0.024 + thicknessSide * maxThick;
        const color = dorsalColBase.clone().lerp(dorsalColTip, 0.30 + s * 0.62);
        return { x, y, z, color };
      },
    });
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(buf.positions, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(buf.colors, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(buf.uvs, 2));
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(buf.skinIndices, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(buf.skinWeights, 4));

  // Real MorphTargets relative displacement / target positions
  const posAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
  geometry.morphAttributes.position = [
    new THREE.Float32BufferAttribute(buf.morphSmile, 3),
    new THREE.Float32BufferAttribute(buf.morphJaw, 3),
    new THREE.Float32BufferAttribute(buf.morphBrow, 3),
  ];
  // Three.js morphTargetsRelative defaults to false when full positions are stored; keep explicit
  geometry.morphTargetsRelative = false;
  void posAttr;

  geometry.setIndex(buf.indices);
  geometry.computeVertexNormals();

  return {
    geometry,
    triangleCount: buf.indices.length / 3,
  };
}

/**
 * Creates a rounded 3D curved tube smile hugging the exact snout surface in headBone local space.
 */
function createSmileCurveMesh(material: THREE.Material, headOrigin: THREE.Vector3): THREE.Mesh {
  const sampleLocal = (u: number, theta: number, offset = 0.008) =>
    evaluateSurfacePoint(u, theta, offset).sub(headOrigin);

  const pts = [
    sampleLocal(0.145, -0.34),
    sampleLocal(0.095, -0.44),
    sampleLocal(0.055, -0.42),
    sampleLocal(0.036, -Math.PI * 0.5),
    sampleLocal(0.055, -Math.PI + 0.42),
    sampleLocal(0.095, -Math.PI + 0.44),
    sampleLocal(0.145, -Math.PI + 0.34),
  ];
  const curve = new THREE.CatmullRomCurve3(pts);
  const geom = new THREE.TubeGeometry(curve, 32, 0.011, 10, false);
  return new THREE.Mesh(geom, material);
}

/**
 * Creates a sculpted open happy mouth cavity + cute pink tongue in headBone local space.
 */
function createOpenHappyMouth(headOrigin: THREE.Vector3): THREE.Group {
  const group = new THREE.Group();
  group.name = 'mouth_open';

  const anchor = evaluateSurfacePoint(0.072, -Math.PI * 0.5, 0.002).sub(headOrigin);
  group.position.copy(anchor);
  group.rotation.z = -0.18;

  const cavityMat = new THREE.MeshStandardMaterial({
    color: '#6B1232',
    roughness: 0.55,
  });
  const tongueMat = new THREE.MeshPhysicalMaterial({
    color: '#FB7185',
    roughness: 0.35,
    clearcoat: 0.45,
  });

  const cavity = new THREE.Mesh(new THREE.SphereGeometry(0.068, 18, 14), cavityMat);
  cavity.scale.set(1.15, 0.72, 1.38);
  group.add(cavity);

  const tongue = new THREE.Mesh(new THREE.SphereGeometry(0.048, 16, 12), tongueMat);
  tongue.position.set(0.015, -0.022, 0);
  tongue.scale.set(1.08, 0.45, 1.12);
  group.add(tongue);

  return group;
}

/**
 * Creates a plump rounded 3D star mesh for the starfish wand accessory.
 */
function createStarGeometry(outerR: number, innerR: number, depth: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? outerR : innerR;
    const ang = (i * Math.PI) / 5 - Math.PI / 2;
    const x = Math.cos(ang) * r;
    const y = Math.sin(ang) * r;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: depth * 0.45,
    bevelSize: depth * 0.35,
    bevelSegments: 3,
  });
  geom.center();
  return geom;
}

/**
 * Creates a sculpted Z-emblem badge for the Aurora Headphones earcups.
 */
function createZBadgeGroup(mat: THREE.Material): THREE.Group {
  const g = new THREE.Group();
  const topBar = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.01, 0.01), mat);
  topBar.position.set(0, 0.018, 0);
  const diag = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.01, 0.01), mat);
  diag.rotation.z = 0.76;
  const botBar = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.01, 0.01), mat);
  botBar.position.set(0, -0.018, 0);
  g.add(topBar, diag, botBar);
  return g;
}

/**
 * Builds a single standalone accessory group (used both on Zopa's rig and for real 3D Wardrobe thumbnails).
 */
export function buildDetailedAccessoryMesh(accessoryId: string): THREE.Group {
  const clean = normalizeZopaAccessoryId(accessoryId);

  const matAuroraScarf = new THREE.MeshPhysicalMaterial({
    color: '#2DD4BF',
    emissive: '#0F766E',
    emissiveIntensity: 0.25,
    roughness: 0.38,
    clearcoat: 0.28,
  });
  const matAuroraViolet = new THREE.MeshPhysicalMaterial({
    color: '#8B5CF6',
    emissive: '#4C1D95',
    emissiveIntensity: 0.24,
    roughness: 0.34,
    clearcoat: 0.35,
  });
  const matGold = new THREE.MeshStandardMaterial({
    color: '#FBBF24',
    metalness: 0.72,
    roughness: 0.22,
  });
  const matPearl = new THREE.MeshPhysicalMaterial({
    color: '#F8FAFC',
    emissive: '#BAE6FD',
    emissiveIntensity: 0.22,
    roughness: 0.12,
    clearcoat: 1.0,
    iridescence: 0.35,
  });
  const matDarkIndigo = new THREE.MeshPhysicalMaterial({
    color: '#312E81',
    roughness: 0.24,
    clearcoat: 0.65,
  });
  const matCyanGlow = new THREE.MeshStandardMaterial({
    color: '#38BDF8',
    emissive: '#22D3EE',
    emissiveIntensity: 0.9,
    roughness: 0.18,
  });

  if (clean === 'aurora_scarf') {
    const scarfGroup = new THREE.Group();
    scarfGroup.name = 'acc_aurora_scarf';
    const neckPts = [
      new THREE.Vector3(0.24, 0.04, 0.32),
      new THREE.Vector3(0.20, 0.32, 0.0),
      new THREE.Vector3(0.24, 0.04, -0.32),
      new THREE.Vector3(0.29, -0.25, 0.0),
      new THREE.Vector3(0.24, 0.04, 0.32),
    ];
    const collarCurve = new THREE.CatmullRomCurve3(neckPts, true);
    const collar = new THREE.Mesh(
      new THREE.TubeGeometry(collarCurve, 44, 0.052, 14, true),
      matAuroraScarf
    );
    scarfGroup.add(collar);

    const trimCurve = new THREE.CatmullRomCurve3(
      neckPts.map((p) => p.clone().multiplyScalar(1.03)),
      true
    );
    const trim = new THREE.Mesh(
      new THREE.TubeGeometry(trimCurve, 36, 0.018, 10, true),
      matAuroraViolet
    );
    scarfGroup.add(trim);

    // Flowing ribbon tails draped across chest
    const tailCurve1 = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.28, -0.22, 0.08),
      new THREE.Vector3(0.20, -0.32, 0.18),
      new THREE.Vector3(0.08, -0.37, 0.24),
    ]);
    const tail1 = new THREE.Mesh(new THREE.TubeGeometry(tailCurve1, 18, 0.036, 10, false), matAuroraViolet);
    scarfGroup.add(tail1);

    const tailCurve2 = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.29, -0.23, -0.06),
      new THREE.Vector3(0.21, -0.33, -0.15),
      new THREE.Vector3(0.11, -0.38, -0.20),
    ]);
    const tail2 = new THREE.Mesh(new THREE.TubeGeometry(tailCurve2, 18, 0.032, 10, false), matAuroraScarf);
    scarfGroup.add(tail2);

    const clasp = new THREE.Mesh(new THREE.SphereGeometry(0.034, 14, 12), matPearl);
    clasp.position.set(0.32, -0.24, 0.0);
    scarfGroup.add(clasp);
    return scarfGroup;
  }

  if (clean === 'pearl_shell') {
    const shellGroup = new THREE.Group();
    shellGroup.name = 'acc_pearl_shell';
    const shellMat = new THREE.MeshPhysicalMaterial({
      color: '#FDE68A',
      emissive: '#F59E0B',
      emissiveIntensity: 0.08,
      roughness: 0.24,
      clearcoat: 0.68,
    });
    // Fluted 7-rib scallop fan
    for (let i = -3; i <= 3; i++) {
      const rib = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.008, 0.15, 10), shellMat);
      rib.position.set(0, Math.cos(i * 0.22) * 0.04, Math.sin(i * 0.24) * 0.065);
      rib.rotation.x = i * 0.24;
      rib.rotation.z = 0.18;
      shellGroup.add(rib);
    }
    const hinge = new THREE.Mesh(new THREE.TorusGeometry(0.032, 0.012, 10, 18), matGold);
    hinge.position.set(0, -0.04, 0);
    hinge.rotation.y = Math.PI / 2;
    shellGroup.add(hinge);

    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.046, 18, 14), matPearl);
    pearl.position.set(0.026, 0.015, 0);
    shellGroup.add(pearl);
    shellGroup.position.set(0.34, -0.25, 0);
    shellGroup.rotation.set(0, 0, -0.42);
    return shellGroup;
  }

  if (clean === 'reading_glasses') {
    const glassesGroup = new THREE.Group();
    glassesGroup.name = 'acc_reading_glasses';
    const lensMat = new THREE.MeshPhysicalMaterial({
      color: '#E0F2FE',
      transparent: true,
      opacity: 0.36,
      roughness: 0.06,
      clearcoat: 1.0,
    });
    for (const side of [-1, 1] as const) {
      const rim = new THREE.Mesh(new THREE.TorusGeometry(0.088, 0.012, 12, 28), matGold);
      rim.position.set(0.35, 0.042, side * 0.225);
      rim.rotation.y = side * -0.48 + Math.PI / 2;
      glassesGroup.add(rim);

      const lens = new THREE.Mesh(new THREE.CircleGeometry(0.084, 24), lensMat);
      lens.position.copy(rim.position);
      lens.rotation.copy(rim.rotation);
      glassesGroup.add(lens);

      const hinge = new THREE.Mesh(new THREE.SphereGeometry(0.015, 10, 8), matGold);
      hinge.position.set(0.31, 0.055, side * 0.285);
      glassesGroup.add(hinge);

      const templeCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.31, 0.055, side * 0.285),
        new THREE.Vector3(0.18, 0.065, side * 0.32),
        new THREE.Vector3(0.04, 0.04, side * 0.31),
      ]);
      const temple = new THREE.Mesh(new THREE.TubeGeometry(templeCurve, 12, 0.008, 8, false), matGold);
      glassesGroup.add(temple);
    }
    const bridge = new THREE.Mesh(
      new THREE.TorusGeometry(0.125, 0.009, 8, 18, Math.PI * 0.72),
      matGold
    );
    bridge.position.set(0.41, 0.058, 0);
    bridge.rotation.set(Math.PI / 2, -0.32, Math.PI * 0.14);
    glassesGroup.add(bridge);
    return glassesGroup;
  }

  if (clean === 'aurora_headphones') {
    const hpGroup = new THREE.Group();
    hpGroup.name = 'acc_aurora_headphones';

    // Sleek Pixar purple-indigo arched headband matching reference
    const band = new THREE.Mesh(
      new THREE.TorusGeometry(0.34, 0.032, 14, 38, Math.PI * 1.08),
      matAuroraViolet
    );
    band.position.set(0.10, 0.07, 0);
    band.rotation.set(0, Math.PI / 2, -0.26);
    hpGroup.add(band);

    const bandGlow = new THREE.Mesh(
      new THREE.TorusGeometry(0.354, 0.011, 10, 34, Math.PI * 1.02),
      matCyanGlow
    );
    bandGlow.position.copy(band.position);
    bandGlow.rotation.copy(band.rotation);
    hpGroup.add(bandGlow);

    // Cute translucent aurora visor lip on forehead band
    const visor = new THREE.Mesh(
      new THREE.TorusGeometry(0.28, 0.022, 10, 28, Math.PI * 0.65),
      new THREE.MeshPhysicalMaterial({
        color: '#A5F3FC',
        emissive: '#38BDF8',
        emissiveIntensity: 0.35,
        transparent: true,
        opacity: 0.68,
        roughness: 0.1,
        clearcoat: 1.0,
      })
    );
    visor.position.set(0.22, 0.25, 0);
    visor.rotation.set(Math.PI / 2, 0.38, -Math.PI * 0.325);
    hpGroup.add(visor);

    for (const side of [-1, 1] as const) {
      const cushion = new THREE.Mesh(
        new THREE.TorusGeometry(0.088, 0.028, 12, 24),
        matDarkIndigo
      );
      cushion.position.set(0.10, 0.02, side * 0.315);
      hpGroup.add(cushion);

      const cup = new THREE.Mesh(
        new THREE.CylinderGeometry(0.102, 0.095, 0.068, 24),
        matAuroraViolet
      );
      cup.position.set(0.10, 0.02, side * 0.342);
      cup.rotation.x = Math.PI / 2;
      hpGroup.add(cup);

      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.078, 0.012, 10, 26), matCyanGlow);
      ring.position.set(0.10, 0.02, side * 0.378);
      hpGroup.add(ring);

      const zBadge = createZBadgeGroup(matCyanGlow);
      zBadge.position.set(0.10, 0.02, side * 0.382);
      zBadge.rotation.y = side > 0 ? Math.PI / 2 : -Math.PI / 2;
      hpGroup.add(zBadge);

      // Tiny golden star charm on top of earcup (reference detail)
      const starCharm = new THREE.Mesh(createStarGeometry(0.036, 0.017, 0.014), matGold);
      starCharm.position.set(0.12, 0.125, side * 0.345);
      starCharm.rotation.y = side * 0.3;
      hpGroup.add(starCharm);
    }
    return hpGroup;
  }

  if (clean === 'explorer_hat') {
    const hatGroup = new THREE.Group();
    hatGroup.name = 'acc_explorer_hat';
    const hatMat = new THREE.MeshStandardMaterial({ color: '#FDE68A', roughness: 0.62 });
    const hatBandMat = new THREE.MeshStandardMaterial({ color: '#0D9488', roughness: 0.42 });

    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.30, 0.32, 0.024, 32), hatMat);
    brim.scale.set(1.14, 1, 0.96);
    hatGroup.add(brim);

    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.185, 0.145, 28), hatMat);
    crown.position.y = 0.075;
    hatGroup.add(crown);

    const domeTop = new THREE.Mesh(
      new THREE.SphereGeometry(0.145, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5),
      hatMat
    );
    domeTop.position.y = 0.145;
    domeTop.scale.set(1, 0.45, 1);
    hatGroup.add(domeTop);

    const ribbon = new THREE.Mesh(new THREE.CylinderGeometry(0.188, 0.188, 0.034, 28), hatBandMat);
    ribbon.position.y = 0.030;
    hatGroup.add(ribbon);

    const compassBadge = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.014, 16), matGold);
    compassBadge.position.set(0.188, 0.034, 0);
    compassBadge.rotation.z = Math.PI / 2;
    hatGroup.add(compassBadge);

    hatGroup.position.set(0.10, 0.355, 0);
    hatGroup.rotation.set(0, 0, -0.14);
    return hatGroup;
  }

  if (clean === 'diving_goggles') {
    const goggleGroup = new THREE.Group();
    goggleGroup.name = 'acc_diving_goggles';
    const goggleFrameMat = new THREE.MeshPhysicalMaterial({
      color: '#0891B2',
      roughness: 0.22,
      clearcoat: 0.78,
    });
    const goggleLensMat = new THREE.MeshPhysicalMaterial({
      color: '#67E8F9',
      transparent: true,
      opacity: 0.65,
      roughness: 0.08,
      clearcoat: 1.0,
    });
    const strap = new THREE.Mesh(
      new THREE.TorusGeometry(0.305, 0.018, 12, 34),
      new THREE.MeshStandardMaterial({ color: '#0E7490', roughness: 0.48 })
    );
    strap.rotation.set(Math.PI / 2, 0.26, 0);
    strap.position.set(-0.08, -0.02, 0);
    goggleGroup.add(strap);

    for (const side of [-1, 1] as const) {
      const bezel = new THREE.Mesh(
        new THREE.TorusGeometry(0.068, 0.016, 10, 22),
        goggleFrameMat
      );
      bezel.position.set(0.20, 0.02, side * 0.095);
      bezel.rotation.y = side * -0.32 + Math.PI / 2;
      bezel.scale.set(1.22, 0.88, 1);
      goggleGroup.add(bezel);

      const glass = new THREE.Mesh(new THREE.CircleGeometry(0.064, 20), goggleLensMat);
      glass.position.copy(bezel.position);
      glass.rotation.copy(bezel.rotation);
      glass.scale.copy(bezel.scale);
      goggleGroup.add(glass);
    }

    // Mini snorkel tube on right side
    const snorkelCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.08, -0.04, 0.29),
      new THREE.Vector3(0.03, 0.08, 0.30),
      new THREE.Vector3(0.01, 0.24, 0.28),
    ]);
    const snorkel = new THREE.Mesh(
      new THREE.TubeGeometry(snorkelCurve, 14, 0.016, 10, false),
      new THREE.MeshStandardMaterial({ color: '#FB7185', roughness: 0.35 })
    );
    goggleGroup.add(snorkel);

    goggleGroup.position.set(0.14, 0.29, 0);
    goggleGroup.rotation.set(0, 0, -0.32);
    return goggleGroup;
  }

  if (clean === 'scholar_ribbon') {
    const bowGroup = new THREE.Group();
    bowGroup.name = 'acc_scholar_ribbon';
    const bowMat = new THREE.MeshPhysicalMaterial({
      color: '#4F46E5',
      roughness: 0.30,
      clearcoat: 0.38,
    });
    const bowEdgeMat = new THREE.MeshStandardMaterial({ color: '#818CF8', roughness: 0.35 });

    for (const side of [-1, 1] as const) {
      const loop = new THREE.Mesh(new THREE.TorusGeometry(0.056, 0.026, 12, 22), bowMat);
      loop.position.set(0, 0.008, side * 0.068);
      loop.rotation.y = Math.PI / 2;
      loop.scale.set(1.28, 0.78, 0.55);
      bowGroup.add(loop);

      const tail = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.095, 0.034), bowEdgeMat);
      tail.position.set(0, -0.058, side * 0.034);
      tail.rotation.x = side * 0.32;
      bowGroup.add(tail);
    }
    const knot = new THREE.Mesh(new THREE.SphereGeometry(0.034, 14, 12), matGold);
    knot.scale.set(0.85, 1.0, 1.05);
    bowGroup.add(knot);
    bowGroup.position.set(0.34, -0.24, 0);
    bowGroup.rotation.set(0, 0, -0.38);
    return bowGroup;
  }

  if (clean === 'star_wand') {
    const wandGroup = new THREE.Group();
    wandGroup.name = 'acc_star_wand';
    const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.012, 0.45, 12), matGold);
    rod.position.set(0.13, 0.06, 0);
    rod.rotation.z = -0.55;
    wandGroup.add(rod);

    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.025, 0.008, 8, 16), matCyanGlow);
    collar.position.set(0.22, 0.19, 0);
    collar.rotation.z = -0.55;
    wandGroup.add(collar);

    const starMat = new THREE.MeshPhysicalMaterial({
      color: '#FDE047',
      emissive: '#F59E0B',
      emissiveIntensity: 0.62,
      roughness: 0.20,
      clearcoat: 0.6,
    });
    const star = new THREE.Mesh(createStarGeometry(0.115, 0.052, 0.036), starMat);
    star.position.set(0.25, 0.25, 0);
    star.rotation.y = 0.45;
    wandGroup.add(star);

    const starEyeMat = new THREE.MeshBasicMaterial({ color: '#451A03' });
    for (const s of [-1, 1] as const) {
      const se = new THREE.Mesh(new THREE.SphereGeometry(0.01, 8, 8), starEyeMat);
      se.position.set(0.25 + s * 0.022, 0.26, 0.035);
      wandGroup.add(se);
    }

    wandGroup.position.set(0.02, -0.14, 0.24);
    return wandGroup;
  }

  if (clean === 'pearl_crown') {
    const crownGroup = new THREE.Group();
    crownGroup.name = 'acc_pearl_crown';
    const crownBase = new THREE.Mesh(new THREE.TorusGeometry(0.135, 0.022, 12, 28), matGold);
    crownBase.rotation.x = Math.PI / 2;
    crownGroup.add(crownBase);

    for (let i = 0; i < 6; i++) {
      const ang = (i / 6) * Math.PI * 2;
      const height = i === 0 ? 0.125 : 0.095;
      const spike = new THREE.Mesh(new THREE.ConeGeometry(0.028, height, 10), matGold);
      spike.position.set(Math.cos(ang) * 0.13, height * 0.5, Math.sin(ang) * 0.13);
      crownGroup.add(spike);

      const gem = new THREE.Mesh(
        new THREE.SphereGeometry(i === 0 ? 0.028 : 0.021, 14, 12),
        i % 2 === 0
          ? matPearl
          : new THREE.MeshPhysicalMaterial({ color: '#FB7185', roughness: 0.15, clearcoat: 0.9 })
      );
      gem.position.set(Math.cos(ang) * 0.13, height + 0.008, Math.sin(ang) * 0.13);
      crownGroup.add(gem);
    }
    crownGroup.position.set(0.11, 0.35, 0);
    crownGroup.rotation.set(0, 0, -0.16);
    return crownGroup;
  }

  // Fallback / 'none': small iridescent pearl charm preview
  const emptyGroup = new THREE.Group();
  const miniSphere = new THREE.Mesh(new THREE.SphereGeometry(0.12, 20, 16), matPearl);
  emptyGroup.add(miniSphere);
  return emptyGroup;
}

/**
 * Builds all 9 true 3D bone-attached accessories + open 3D reading book prop.
 */
function buildAccessories(bones: ZopaBonesMap): {
  accessories: Record<string, THREE.Object3D>;
  bookProp: THREE.Group;
} {
  const accessories: Record<string, THREE.Object3D> = {};

  const scarfGroup = buildDetailedAccessoryMesh('aurora_scarf');
  bones.spine1.add(scarfGroup);
  accessories.aurora_scarf = scarfGroup;

  const shellGroup = buildDetailedAccessoryMesh('pearl_shell');
  bones.spine1.add(shellGroup);
  accessories.pearl_shell = shellGroup;

  const glassesGroup = buildDetailedAccessoryMesh('reading_glasses');
  bones.headBone.add(glassesGroup);
  accessories.reading_glasses = glassesGroup;

  const hpGroup = buildDetailedAccessoryMesh('aurora_headphones');
  bones.headBone.add(hpGroup);
  accessories.aurora_headphones = hpGroup;

  const hatGroup = buildDetailedAccessoryMesh('explorer_hat');
  bones.headBone.add(hatGroup);
  accessories.explorer_hat = hatGroup;

  const goggleGroup = buildDetailedAccessoryMesh('diving_goggles');
  bones.headBone.add(goggleGroup);
  accessories.diving_goggles = goggleGroup;
  accessories.coral_goggles = goggleGroup;

  const bowGroup = buildDetailedAccessoryMesh('scholar_ribbon');
  bones.spine1.add(bowGroup);
  accessories.scholar_ribbon = bowGroup;
  accessories.scholar_bow = bowGroup;

  const wandGroup = buildDetailedAccessoryMesh('star_wand');
  bones.flipperR.add(wandGroup);
  accessories.star_wand = wandGroup;
  accessories.starfish_wand = wandGroup;

  const crownGroup = buildDetailedAccessoryMesh('pearl_crown');
  bones.headBone.add(crownGroup);
  accessories.pearl_crown = crownGroup;

  // Open 3D Book Prop (shown when expression === 'reading' or showBookProp)
  const bookProp = new THREE.Group();
  bookProp.name = 'prop_open_book';
  const coverMat = new THREE.MeshStandardMaterial({ color: '#4338CA', roughness: 0.36 });
  const pageMat = new THREE.MeshStandardMaterial({ color: '#F8FAFC', roughness: 0.62 });
  const ribbonMat = new THREE.MeshStandardMaterial({ color: '#F43F5E', roughness: 0.38 });

  for (const side of [-1, 1] as const) {
    const cover = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.022, 0.21), coverMat);
    cover.position.set(0, 0, side * 0.108);
    cover.rotation.x = side * -0.28;
    bookProp.add(cover);

    const page = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.028, 0.19), pageMat);
    page.position.set(0, 0.02, side * 0.102);
    page.rotation.x = side * -0.25;
    bookProp.add(page);
  }
  const bookmark = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.008, 0.028), ribbonMat);
  bookmark.position.set(0.03, 0.038, 0.08);
  bookmark.rotation.x = -0.25;
  bookProp.add(bookmark);
  bookProp.position.set(0.68, -0.28, 0);
  bookProp.rotation.set(0, 0, 0.48);
  bookProp.visible = false;
  bones.spine1.add(bookProp);

  return { accessories, bookProp };
}

/**
 * Creates a complete rigged, volumetric Pixar-inspired Three.js SkinnedMesh Baby Dolphin
 * with 9 skeleton bones, 3 morph targets, blinking 3D eyelids, gaze-tracking eyes,
 * sculpted open happy smile, and 9 bone-attached multi-part 3D accessories.
 */
export function createZopaDolphinRig3D(): ZopaRig3DInstance {
  const rootGroup = new THREE.Group();
  rootGroup.name = 'ZopaDolphinRoot';

  // 9-Bone Hierarchy
  const root = new THREE.Bone();
  root.name = 'root';
  root.position.set(0, 0, 0);

  const spine1 = new THREE.Bone();
  spine1.name = 'spine1';
  spine1.position.set(0.05, 0, 0);
  root.add(spine1);

  const headBone = new THREE.Bone();
  headBone.name = 'headBone';
  headBone.position.set(0.25, 0.02, 0);
  spine1.add(headBone);

  const spine2 = new THREE.Bone();
  spine2.name = 'spine2';
  spine2.position.set(-0.30, 0, 0);
  spine1.add(spine2);

  const peduncle = new THREE.Bone();
  peduncle.name = 'peduncle';
  peduncle.position.set(-0.34, -0.02, 0);
  spine2.add(peduncle);

  const tailFluke = new THREE.Bone();
  tailFluke.name = 'tailFluke';
  tailFluke.position.set(-0.28, -0.02, 0);
  peduncle.add(tailFluke);

  const flipperL = new THREE.Bone();
  flipperL.name = 'flipperL';
  flipperL.position.set(0.06, -0.14, -0.24);
  spine1.add(flipperL);

  const flipperR = new THREE.Bone();
  flipperR.name = 'flipperR';
  flipperR.position.set(0.06, -0.14, 0.24);
  spine1.add(flipperR);

  const dorsal = new THREE.Bone();
  dorsal.name = 'dorsal';
  dorsal.position.set(-0.14, 0.34, 0);
  spine1.add(dorsal);

  const bones: ZopaBonesMap = {
    root,
    spine1,
    headBone,
    spine2,
    peduncle,
    tailFluke,
    flipperL,
    flipperR,
    dorsal,
  };

  const boneList: THREE.Bone[] = [
    root,
    spine1,
    headBone,
    spine2,
    peduncle,
    tailFluke,
    flipperL,
    flipperR,
    dorsal,
  ];
  const skeleton = new THREE.Skeleton(boneList);

  const { geometry, triangleCount } = buildVolumetricDolphinGeometry();
  const { roughnessMap, bumpMap } = createBrowserSkinMicroTextures();

  const bodyMaterial = new THREE.MeshPhysicalMaterial({
    vertexColors: true,
    ...(roughnessMap ? { roughnessMap } : {}),
    ...(bumpMap ? { bumpMap, bumpScale: 0.004 } : {}),
    clearcoat: 0.72,
    clearcoatRoughness: 0.18,
    roughness: 0.30,
    metalness: 0.03,
    sheen: 0.35,
    sheenRoughness: 0.42,
    sheenColor: new THREE.Color('#B8FBFF'),
    iridescence: 0.12,
  });

  const skinnedMesh = new THREE.SkinnedMesh(geometry, bodyMaterial);
  skinnedMesh.name = 'ZopaDolphinSkinnedMesh';
  skinnedMesh.castShadow = true;
  skinnedMesh.receiveShadow = true;
  skinnedMesh.updateMorphTargets();
  skinnedMesh.add(root);
  skinnedMesh.bind(skeleton);
  rootGroup.add(skinnedMesh);

  // World origin of headBone at bind pose
  const headOrigin = new THREE.Vector3(0.30, 0.02, 0);

  // Glossy Pixar Eyes, Pupils, Twin Catchlights, 3D Eyelids, Rosy Cheek Blush & Mouth
  const scleraMat = new THREE.MeshPhysicalMaterial({
    color: '#0A132C',
    roughness: 0.06,
    clearcoat: 1.0,
    clearcoatRoughness: 0.04,
  });
  const irisMat = new THREE.MeshStandardMaterial({
    color: '#2563EB',
    emissive: '#0EA5E9',
    emissiveIntensity: 0.38,
    roughness: 0.18,
  });
  const glintMat = new THREE.MeshBasicMaterial({ color: '#FFFFFF' });
  const lidMat = new THREE.MeshPhysicalMaterial({
    color: '#34D3EA',
    clearcoat: 0.62,
    roughness: 0.28,
    side: THREE.DoubleSide,
  });
  const cheekMat = new THREE.MeshStandardMaterial({
    color: '#FF9898',
    emissive: '#FB7185',
    emissiveIntensity: 0.22,
    roughness: 0.45,
    transparent: true,
    opacity: 0.65,
  });
  const smileMat = new THREE.MeshStandardMaterial({
    color: '#0B3E56',
    roughness: 0.32,
  });

  const buildEye = (side: -1 | 1) => {
    const group = new THREE.Group();
    group.name = side < 0 ? 'eye_left' : 'eye_right';

    // Exact surface placement on front-lateral melon at u=0.208
    const theta = side < 0 ? Math.PI - 0.28 : 0.28;
    const surf = evaluateSurfacePoint(0.208, theta, 0.014).sub(headOrigin);
    group.position.copy(surf);
    group.rotation.y = side * 0.44;

    const eyeball = new THREE.Mesh(new THREE.SphereGeometry(0.072, 22, 18), scleraMat);
    eyeball.scale.set(0.96, 1.08, 0.68);
    group.add(eyeball);

    const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.042, 16, 14), irisMat);
    pupil.position.set(0.028, 0, side * 0.036);
    pupil.scale.set(0.84, 0.96, 0.45);
    group.add(pupil);

    // Twin crisp Pixar specular catchlights
    const glintMain = new THREE.Mesh(new THREE.SphereGeometry(0.019, 12, 10), glintMat);
    glintMain.position.set(0.046, 0.030, side * 0.043);
    glintMain.scale.set(1.15, 0.9, 0.8);
    group.add(glintMain);

    const glintSub = new THREE.Mesh(new THREE.SphereGeometry(0.010, 10, 8), glintMat);
    glintSub.position.set(0.022, -0.026, side * 0.046);
    group.add(glintSub);

    const upperLid = new THREE.Mesh(
      new THREE.SphereGeometry(0.078, 20, 14, 0, Math.PI * 2, 0, Math.PI * 0.52),
      lidMat
    );
    upperLid.scale.set(0.99, 1.10, 0.74);
    upperLid.rotation.x = side * -1.48;
    group.add(upperLid);

    const lowerLid = new THREE.Mesh(
      new THREE.SphereGeometry(0.077, 20, 14, 0, Math.PI * 2, Math.PI * 0.48, Math.PI * 0.52),
      lidMat
    );
    lowerLid.scale.set(0.99, 1.10, 0.74);
    lowerLid.rotation.x = side * 1.48;
    group.add(lowerLid);

    headBone.add(group);
    return { group, pupil, upperLid, lowerLid };
  };

  const leftEye = buildEye(-1);
  const rightEye = buildEye(1);

  const cheekLeftPos = evaluateSurfacePoint(0.24, Math.PI + 0.14, 0.008).sub(headOrigin);
  const cheekLeft = new THREE.Mesh(new THREE.SphereGeometry(0.068, 16, 12), cheekMat);
  cheekLeft.position.copy(cheekLeftPos);
  cheekLeft.scale.set(1.28, 0.72, 0.36);
  headBone.add(cheekLeft);

  const cheekRightPos = evaluateSurfacePoint(0.24, -0.14, 0.008).sub(headOrigin);
  const cheekRight = new THREE.Mesh(new THREE.SphereGeometry(0.068, 16, 12), cheekMat);
  cheekRight.position.copy(cheekRightPos);
  cheekRight.scale.set(1.28, 0.72, 0.36);
  headBone.add(cheekRight);

  const smileMesh = createSmileCurveMesh(smileMat, headOrigin);
  smileMesh.name = 'mouth_smile';
  headBone.add(smileMesh);

  const openMouthMesh = createOpenHappyMouth(headOrigin);
  openMouthMesh.visible = false;
  headBone.add(openMouthMesh);

  const { accessories, bookProp } = buildAccessories(bones);

  const setAccessory = (accessoryId: string, forceHeadphones = false, showBook = false) => {
    const clean = (accessoryId || 'none').trim();
    const seen = new Set<THREE.Object3D>();
    Object.values(accessories).forEach((obj) => {
      if (!seen.has(obj)) {
        seen.add(obj);
        obj.visible = false;
      }
    });
    if (clean !== 'none' && accessories[clean]) {
      accessories[clean].visible = true;
    }
    if (forceHeadphones && accessories.aurora_headphones) {
      accessories.aurora_headphones.visible = true;
    }
    bookProp.visible = Boolean(showBook);
  };

  // Smoothed morph influence state for gentle transitions across all 23+ expressions
  const smoothState = {
    smileMorph: 0.25,
    jawMorph: 0,
    browMorph: 0,
  };

  const updateAnimation: ZopaRig3DInstance['updateAnimation'] = ({
    timeSec,
    expression,
    intensity,
    swimSpeed,
    blinkAmount,
    gazeX,
    gazeY,
    reducedMotion,
  }) => {
    const iMult =
      intensity === 'gentle'
        ? 0.62
        : intensity === 'lively' || intensity === 'playful'
        ? 1.28
        : 1.0;

    const t = reducedMotion ? 0 : timeSec * Math.max(0.4, swimSpeed);

    let tailAmp = 0.22 * iMult;
    let tailFreq = 3.2;
    let bodyBobY = 0;
    let bodyRollZ = 0;
    let headPitch = 0;
    let headYaw = 0;
    let headRoll = 0;
    let flipAmp = 0.22 * iMult;
    let flipBias = 0;
    let smileScaleY = 1;
    let showOpenMouth = false;
    let eyeHappySquint = 0;
    let eyeSleepClose = 0;
    let cheekBoost = 1;
    let targetSmileMorph = 0.3;
    let targetJawMorph = 0;
    let targetBrowMorph = 0;

    switch (expression) {
      case 'sleeping':
      case 'sleepy':
        tailAmp = 0.06 * iMult;
        tailFreq = 1.3;
        headPitch = -0.12;
        headRoll = 0.14;
        flipAmp = 0.06;
        eyeSleepClose = expression === 'sleeping' ? 0.92 : 0.55;
        smileScaleY = 0.65;
        targetSmileMorph = 0.15;
        break;
      case 'happy':
      case 'petted':
      case 'proud':
      case 'celebrating':
      case 'leveling_up':
      case 'excited':
        tailAmp = 0.34 * iMult;
        tailFreq = 4.6;
        bodyBobY = reducedMotion ? 0 : Math.sin(t * 3.4) * 0.055 * iMult;
        headPitch = 0.09 + (reducedMotion ? 0 : Math.sin(t * 3.2) * 0.05);
        flipAmp = 0.45 * iMult;
        flipBias = 0.18;
        eyeHappySquint = expression === 'happy' || expression === 'petted' ? 0.72 : 0.42;
        showOpenMouth =
          expression === 'happy' ||
          expression === 'celebrating' ||
          expression === 'excited' ||
          expression === 'leveling_up';
        cheekBoost = 1.35;
        targetSmileMorph = 0.95;
        targetJawMorph = showOpenMouth ? 0.85 : 0.2;
        break;
      case 'dancing':
      case 'playing':
        tailAmp = 0.32 * iMult;
        tailFreq = 4.2;
        bodyBobY = reducedMotion ? 0 : Math.sin(t * 4.4) * 0.06 * iMult;
        bodyRollZ = reducedMotion ? 0 : Math.sin(t * 2.2) * 0.16 * iMult;
        headRoll = reducedMotion ? 0 : Math.cos(t * 2.2) * 0.14 * iMult;
        flipAmp = 0.52 * iMult;
        showOpenMouth = true;
        cheekBoost = 1.25;
        targetSmileMorph = 0.85;
        targetJawMorph = 0.75;
        break;
      case 'greeting':
      case 'waving':
      case 'encouraging':
        tailAmp = 0.26 * iMult;
        tailFreq = 3.6;
        headPitch = 0.07;
        headYaw = 0.12;
        flipAmp = 0.55 * iMult;
        flipBias = 0.28;
        cheekBoost = 1.2;
        targetSmileMorph = 0.75;
        break;
      case 'curious':
      case 'discovering':
      case 'thinking':
      case 'confused':
        tailAmp = 0.18 * iMult;
        tailFreq = 2.6;
        headRoll = expression === 'confused' ? -0.26 : 0.20;
        headYaw = expression === 'thinking' ? -0.14 : 0.16;
        headPitch = expression === 'thinking' ? 0.14 : 0.06;
        smileScaleY = expression === 'confused' ? -0.35 : 0.78;
        targetBrowMorph = 0.88;
        targetSmileMorph = expression === 'confused' ? 0 : 0.4;
        break;
      case 'reading':
      case 'listening':
        tailAmp = 0.12 * iMult;
        tailFreq = 2.0;
        headPitch = expression === 'reading' ? -0.16 : 0.05;
        headRoll = expression === 'listening' ? 0.12 : 0;
        targetSmileMorph = 0.45;
        break;
      case 'speaking':
        tailAmp = 0.24 * iMult;
        tailFreq = 3.2;
        showOpenMouth = reducedMotion ? true : Math.sin(t * 9.5) > 0.1;
        headPitch = reducedMotion ? 0 : Math.sin(t * 4.2) * 0.06;
        targetJawMorph = showOpenMouth ? 0.82 : 0.15;
        targetSmileMorph = 0.65;
        break;
      case 'shy':
        headPitch = -0.1;
        headYaw = -0.18;
        cheekBoost = 1.55;
        targetSmileMorph = 0.6;
        break;
      case 'blinking':
        eyeSleepClose = 0.95;
        break;
      case 'swimming':
      case 'floating':
      case 'looking_around':
      case 'following_cursor':
      case 'waking_up':
        tailAmp = expression === 'swimming' ? 0.36 * iMult : 0.20 * iMult;
        tailFreq = expression === 'swimming' ? 4.6 : 2.8;
        targetSmileMorph = 0.48;
        targetBrowMorph = expression === 'looking_around' || expression === 'waking_up' ? 0.4 : 0;
        break;
      default:
        break;
    }

    // Smooth morph target blending
    const blend = reducedMotion ? 1 : 0.18;
    smoothState.smileMorph = lerp(smoothState.smileMorph, targetSmileMorph, blend);
    smoothState.jawMorph = lerp(smoothState.jawMorph, targetJawMorph, blend);
    smoothState.browMorph = lerp(smoothState.browMorph, targetBrowMorph, blend);
    if (skinnedMesh.morphTargetInfluences) {
      skinnedMesh.morphTargetInfluences[0] = smoothState.smileMorph;
      skinnedMesh.morphTargetInfluences[1] = smoothState.jawMorph;
      skinnedMesh.morphTargetInfluences[2] = smoothState.browMorph;
    }

    // Continuous 9-bone sinusoidal swimming wave propagation
    const breath = reducedMotion ? 0 : Math.sin(t * 1.4) * 0.025;
    root.position.y = bodyBobY;
    root.rotation.x = bodyRollZ;

    spine1.scale.set(1, 1 + breath, 1 + breath * 0.85);
    spine1.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq) * tailAmp * 0.22;
    spine1.rotation.z = reducedMotion ? 0 : Math.sin(t * 1.6) * 0.045 * iMult;

    const gazeYaw = clamp(-gazeX * 0.26, -0.32, 0.32);
    const gazePitch = clamp(-gazeY * 0.20, -0.25, 0.25);
    headBone.rotation.y = headYaw + gazeYaw;
    headBone.rotation.z = headPitch + gazePitch;
    headBone.rotation.x = headRoll;

    spine2.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq - 0.85) * tailAmp * 0.45;
    peduncle.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq - 1.7) * tailAmp * 0.72;
    tailFluke.rotation.y = reducedMotion ? 0 : Math.sin(t * tailFreq - 2.45) * tailAmp * 0.85;
    peduncle.rotation.z = reducedMotion ? 0 : Math.sin(t * tailFreq * 0.85 - 1.2) * tailAmp * 0.55;
    tailFluke.rotation.z = reducedMotion ? 0 : Math.sin(t * tailFreq * 0.85 - 2.0) * tailAmp * 0.75;

    const flapWave = reducedMotion ? 0 : Math.sin(t * 2.4) * flipAmp;
    flipperL.rotation.x = 0.08 + flapWave;
    flipperL.rotation.z = -0.08 + flapWave * 0.35;
    flipperR.rotation.x = -0.08 - flapWave - flipBias;
    flipperR.rotation.z = -0.08 + (flipBias > 0 ? Math.sin(t * 5.2) * 0.25 : flapWave * 0.35);

    dorsal.rotation.x = reducedMotion ? 0 : Math.sin(t * tailFreq - 0.5) * 0.08 * iMult;

    const px = clamp(gazeX * 0.015, -0.018, 0.018);
    const py = clamp(-gazeY * 0.015, -0.018, 0.018);
    leftEye.pupil.position.set(0.028 + px * 0.35, py, -0.036);
    rightEye.pupil.position.set(0.028 + px * 0.35, py, 0.036);

    const upperClose = clamp(Math.max(blinkAmount, eyeSleepClose), 0, 1);
    const lowerClose = clamp(Math.max(blinkAmount * 0.35, eyeHappySquint), 0, 1);
    leftEye.upperLid.rotation.x = -lerp(1.48, 0.04, upperClose);
    rightEye.upperLid.rotation.x = lerp(1.48, 0.04, upperClose);
    leftEye.lowerLid.rotation.x = lerp(1.48, 0.22, lowerClose);
    rightEye.lowerLid.rotation.x = -lerp(1.48, 0.22, lowerClose);

    smileMesh.scale.set(1, smileScaleY, 1);
    openMouthMesh.visible = showOpenMouth;
    if (showOpenMouth) {
      const mouthPulse = reducedMotion ? 1 : 0.92 + Math.sin(t * 6.5) * 0.12;
      openMouthMesh.scale.set(1, mouthPulse, 1);
    }

    cheekLeft.scale.set(1.28 * cheekBoost, 0.72 * cheekBoost, 0.36);
    cheekRight.scale.set(1.28 * cheekBoost, 0.72 * cheekBoost, 0.36);

    if (accessories.star_wand?.visible && !reducedMotion) {
      accessories.star_wand.rotation.z = Math.sin(t * 2.8) * 0.14;
    }
    if (bookProp.visible && !reducedMotion) {
      bookProp.position.y = -0.28 + Math.sin(t * 2.1) * 0.02;
    }
  };

  let meshCount = 0;
  rootGroup.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) {
      meshCount += 1;
    }
  });

  const dispose = () => {
    const geometries = new Set<THREE.BufferGeometry>();
    const materials = new Set<THREE.Material>();
    const textures = new Set<THREE.Texture>();
    rootGroup.traverse((obj) => {
      const m = obj as THREE.Mesh;
      if (m.geometry) geometries.add(m.geometry);
      const mats = Array.isArray(m.material) ? m.material : m.material ? [m.material] : [];
      mats.forEach((mat) => {
        materials.add(mat);
        const phys = mat as THREE.MeshPhysicalMaterial;
        if (phys.map) textures.add(phys.map);
        if (phys.roughnessMap) textures.add(phys.roughnessMap);
        if (phys.bumpMap) textures.add(phys.bumpMap);
      });
    });
    geometries.forEach((g) => g.dispose());
    textures.forEach((t) => t.dispose());
    materials.forEach((mat) => mat.dispose());
    skeleton.dispose();
  };

  return {
    rootGroup,
    skinnedMesh,
    skeleton,
    bones,
    eyeLeftGroup: leftEye.group,
    eyeRightGroup: rightEye.group,
    pupilLeft: leftEye.pupil,
    pupilRight: rightEye.pupil,
    upperLidLeft: leftEye.upperLid,
    upperLidRight: rightEye.upperLid,
    lowerLidLeft: leftEye.lowerLid,
    lowerLidRight: rightEye.lowerLid,
    smileMesh,
    openMouthMesh,
    cheekLeft,
    cheekRight,
    accessories,
    bookProp,
    triangleCount: Math.round(triangleCount),
    meshCount,
    boneCount: boneList.length,
    setAccessory,
    updateAnimation,
    dispose,
  };
}

export function normalizeZopaAccessoryId(id: string | ZopaAccessoryId | undefined): string {
  const clean = String(id || 'none').trim();
  if (clean === 'coral_goggles') return 'diving_goggles';
  if (clean === 'scholar_bow') return 'scholar_ribbon';
  if (clean === 'starfish_wand') return 'star_wand';
  return clean;
}
