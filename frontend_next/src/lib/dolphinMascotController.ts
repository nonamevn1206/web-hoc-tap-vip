/**
 * Cute 3D Dolphin Mascot Controller — Adapted cleanly from docs/SOURCE_DOLPHIN.html.
 *
 * Implements:
 * - Lazy-loaded Three.js (`await import('three')`) so non-3D routes pay zero parse cost
 * - 4-bone articulated chibi dolphin spine + pectoral/dorsal/fluke joints + glossy toy PBR
 * - 6 poses: 'idle' | 'wave' | 'flip' | 'playBall' | 'thinking' | 'sleep'
 * - 5 real 3D accessories: 'crown' | 'sailor' | 'headphones' | 'starGlasses' | 'beachBall'
 * - React StrictMode double-canvas protection, ResizeObserver, visibilitychange pause
 * - Frame-rate-independent exponential damping + single clamped dt <= 0.05
 * - Transform reset & angle normalization after flip, cycleHat synced with setHat
 * - Full geometry/material/renderer dispose() + WebGL context-lost fallback notification
 */

export type DolphinPose = 'idle' | 'wave' | 'flip' | 'playBall' | 'thinking' | 'sleep';
export type DolphinHat = 'none' | 'crown' | 'sailor' | 'headphones';
export type DolphinQuality = 'high' | 'low';

export interface DolphinMascotState {
  pose: DolphinPose;
  hat: DolphinHat;
  glasses: boolean;
  ball: boolean;
  quality: DolphinQuality;
  reducedMotion: boolean;
  webglActive: boolean;
}

export interface DolphinControllerOptions {
  container: HTMLElement;
  initialPose?: DolphinPose;
  initialHat?: DolphinHat;
  initialGlasses?: boolean;
  initialBall?: boolean;
  quality?: DolphinQuality;
  reducedMotion?: boolean;
  interactiveClick?: boolean;
  onStateChange?: (st: DolphinMascotState) => void;
  onWebGLUnavailable?: () => void;
}

export interface DolphinMascotController {
  setPose: (pose: DolphinPose) => void;
  setHat: (hat: DolphinHat) => void;
  cycleHat: () => DolphinHat;
  toggleGlasses: (force?: boolean) => boolean;
  toggleBall: (force?: boolean) => boolean;
  setQuality: (q: DolphinQuality) => void;
  setReducedMotion: (rm: boolean) => void;
  getState: () => DolphinMascotState;
  dispose: () => void;
}

const HAT_ORDER: DolphinHat[] = ['crown', 'sailor', 'headphones', 'none'];
const FUN_POSES: DolphinPose[] = ['wave', 'flip', 'playBall'];

function damp(current: number, target: number, lambda: number, dt: number): number {
  return current + (target - current) * (1 - Math.exp(-lambda * dt));
}

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

export async function mountDolphinMascotController(
  opts: DolphinControllerOptions
): Promise<DolphinMascotController> {
  const { container } = opts;
  let disposed = false;

  const state: DolphinMascotState = {
    pose: opts.initialPose ?? 'idle',
    hat: opts.initialHat ?? 'none',
    glasses: Boolean(opts.initialGlasses),
    ball: Boolean(opts.initialBall),
    quality: opts.quality ?? 'high',
    reducedMotion: Boolean(opts.reducedMotion),
    webglActive: false,
  };

  let hatIndex = Math.max(0, HAT_ORDER.indexOf(state.hat));
  let poseTimer = 0;
  let flipAngle = 0;
  let nextBlink = 2.0;
  let clickPoseIdx = 0;
  let rafId: number | null = null;
  let elapsed = 0;
  let lastWallMs = typeof performance !== 'undefined' ? performance.now() : Date.now();
  const pointer = { x: 0, y: 0 };

  const notify = () => {
    try {
      opts.onStateChange?.({ ...state });
    } catch {
      // ignore subscriber errors
    }
  };

  let THREE: typeof import('three');
  try {
    THREE = await import('three');
  } catch {
    opts.onWebGLUnavailable?.();
    return createNoopController(state, notify);
  }
  if (disposed) {
    return createNoopController(state, notify);
  }

  // StrictMode guard: remove any leftover canvas before mounting fresh WebGLRenderer
  while (container.firstChild) {
    container.removeChild(container.firstChild);
  }

  const initW = Math.max(80, container.clientWidth || 220);
  const initH = Math.max(80, container.clientHeight || 220);

  let renderer: import('three').WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({
      antialias: state.quality === 'high',
      alpha: true,
      powerPreference: state.quality === 'low' ? 'low-power' : 'high-performance',
    });
  } catch {
    opts.onWebGLUnavailable?.();
    return createNoopController(state, notify);
  }

  state.webglActive = true;
  renderer.setSize(initW, initH);
  renderer.setPixelRatio(state.quality === 'low' ? 1 : Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  renderer.domElement.setAttribute('data-mascot-canvas', 'dolphin-3d');
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, initW / initH, 0.1, 100);
  camera.position.set(0, 0.25, 5.8);

  // Soft Pixar / Toy 3D lighting
  scene.add(new THREE.AmbientLight(0xffffff, 1.05));
  const mainLight = new THREE.DirectionalLight(0xffffff, 1.7);
  mainLight.position.set(3.5, 5, 4.5);
  scene.add(mainLight);

  const rimLight = new THREE.DirectionalLight(0xa8ecff, 1.3);
  rimLight.position.set(-4, 3, -3);
  scene.add(rimLight);

  const bounceLight = new THREE.PointLight(0xffd6eb, 0.9, 6);
  bounceLight.position.set(0, -2, 2);
  scene.add(bounceLight);

  // Glossy Toy PBR Materials
  const segScale = state.quality === 'low' ? 0.6 : 1;
  const seg = (n: number) => Math.max(8, Math.round(n * segScale));

  const blueSkinMat = new THREE.MeshPhysicalMaterial({
    color: 0x6ec6ff,
    roughness: 0.2,
    metalness: 0.02,
    clearcoat: 0.85,
    clearcoatRoughness: 0.12,
  });
  const creamBellyMat = new THREE.MeshPhysicalMaterial({
    color: 0xfffaf2,
    roughness: 0.28,
    metalness: 0.0,
    clearcoat: 0.5,
  });
  const eyeDarkMat = new THREE.MeshPhysicalMaterial({
    color: 0x1e162b,
    roughness: 0.04,
    clearcoat: 1.0,
  });
  const whiteSparkleMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const blushPinkMat = new THREE.MeshBasicMaterial({ color: 0xff85a2, transparent: true, opacity: 0.72 });
  const mouthPinkMat = new THREE.MeshStandardMaterial({ color: 0xff5c8a, roughness: 0.4 });
  const goldMat = new THREE.MeshStandardMaterial({ color: 0xffcf40, roughness: 0.22, metalness: 0.85 });
  const navyMat = new THREE.MeshStandardMaterial({ color: 0x1d3566, roughness: 0.4 });
  const whiteHatMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.3 });
  const neonCyanMat = new THREE.MeshBasicMaterial({ color: 0x00f5ff });
  const neonPinkMat = new THREE.MeshBasicMaterial({ color: 0xff4dff });

  // 1. Unified Seamless Chibi Dolphin Sculpt (Smooth Continuous Spline Lathe + Articulated Fins/Fluke)
  const dolphinRoot = new THREE.Group();
  scene.add(dolphinRoot);

  const headThoraxBone = new THREE.Group();
  dolphinRoot.add(headThoraxBone);

  // Seamless sculpted chibi head-to-chest hull using smooth spline LatheGeometry
  const headProfilePts = [
    new THREE.Vector2(0.0, 0.86),
    new THREE.Vector2(0.24, 0.80),
    new THREE.Vector2(0.56, 0.64),
    new THREE.Vector2(0.76, 0.36),
    new THREE.Vector2(0.81, 0.05),
    new THREE.Vector2(0.76, -0.26),
    new THREE.Vector2(0.62, -0.52),
    new THREE.Vector2(0.36, -0.68),
    new THREE.Vector2(0.0, -0.72),
  ];
  const headMesh = new THREE.Mesh(
    new THREE.LatheGeometry(headProfilePts, seg(40)),
    blueSkinMat
  );
  headMesh.rotation.x = Math.PI * 0.42;
  headMesh.scale.set(1.02, 1.06, 0.94);
  headThoraxBone.add(headMesh);

  // Seamless contoured cream underbelly patch
  const bellyFront = new THREE.Mesh(
    new THREE.SphereGeometry(0.66, seg(32), seg(32), 0, Math.PI * 2, 0.4, Math.PI * 0.7),
    creamBellyMat
  );
  bellyFront.scale.set(0.90, 0.78, 0.96);
  bellyFront.position.set(0, -0.20, 0.22);
  headThoraxBone.add(bellyFront);

  // Tapered natural smiling rostrum (smoothly nested into lower face)
  const snoutGroup = new THREE.Group();
  snoutGroup.position.set(0, -0.10, 0.72);
  headThoraxBone.add(snoutGroup);

  const upperSnout = new THREE.Mesh(new THREE.CapsuleGeometry(0.17, 0.24, seg(16), seg(24)), blueSkinMat);
  upperSnout.rotation.x = Math.PI / 2 - 0.08;
  upperSnout.scale.set(1.26, 1.0, 0.76);
  snoutGroup.add(upperSnout);

  const smileMouth = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.025, 10, 20, Math.PI), mouthPinkMat);
  smileMouth.rotation.x = Math.PI * 0.82;
  smileMouth.position.set(0, -0.075, 0.06);
  snoutGroup.add(smileMouth);

  const createCuteEye = (side: -1 | 1) => {
    const eyeSocket = new THREE.Group();
    eyeSocket.position.set(side * 0.48, 0.08, 0.62);
    eyeSocket.rotation.y = side * 0.42;

    const eyeball = new THREE.Mesh(new THREE.SphereGeometry(0.16, seg(24), seg(24)), eyeDarkMat);
    eyeball.scale.set(0.95, 1.12, 0.6);
    eyeSocket.add(eyeball);

    const highlightBig = new THREE.Mesh(new THREE.SphereGeometry(0.052, 12, 12), whiteSparkleMat);
    highlightBig.position.set(side * -0.04, 0.06, 0.085);
    eyeSocket.add(highlightBig);

    const highlightSmall = new THREE.Mesh(new THREE.SphereGeometry(0.025, 10, 10), whiteSparkleMat);
    highlightSmall.position.set(side * 0.045, -0.05, 0.085);
    eyeSocket.add(highlightSmall);

    const cheek = new THREE.Mesh(new THREE.CircleGeometry(0.11, 20), blushPinkMat);
    cheek.scale.set(1.35, 0.8, 1);
    cheek.position.set(side * 0.06, -0.18, 0.07);
    eyeSocket.add(cheek);

    return eyeSocket;
  };
  const leftEye = createCuteEye(-1);
  const rightEye = createCuteEye(1);
  headThoraxBone.add(leftEye, rightEye);

  const dorsalFin = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.42, 20), blueSkinMat);
  dorsalFin.scale.set(0.45, 1, 1.2);
  dorsalFin.position.set(0, 0.58, -0.35);
  dorsalFin.rotation.x = -0.55;
  headThoraxBone.add(dorsalFin);

  const createFlipperRig = (side: -1 | 1) => {
    const finJoint = new THREE.Group();
    finJoint.position.set(side * 0.68, -0.25, 0.08);
    const finMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.13, 0.34, seg(14), seg(20)), blueSkinMat);
    finMesh.scale.set(0.55, 1.0, 1.35);
    finMesh.position.set(side * 0.18, -0.18, 0);
    finMesh.rotation.z = side * 0.55;
    finJoint.add(finMesh);
    return finJoint;
  };
  const leftFinJoint = createFlipperRig(-1);
  const rightFinJoint = createFlipperRig(1);
  headThoraxBone.add(leftFinJoint, rightFinJoint);

  const midBodyBone = new THREE.Group();
  midBodyBone.position.set(0, -0.32, -0.45);
  headThoraxBone.add(midBodyBone);

  const midBodyMesh = new THREE.Mesh(new THREE.SphereGeometry(0.56, seg(28), seg(28)), blueSkinMat);
  midBodyMesh.scale.set(0.92, 0.95, 1.25);
  midBodyBone.add(midBodyMesh);

  const midBellyMesh = new THREE.Mesh(new THREE.SphereGeometry(0.48, seg(24), seg(24)), creamBellyMat);
  midBellyMesh.scale.set(0.85, 0.85, 1.15);
  midBellyMesh.position.set(0, -0.1, 0.14);
  midBodyBone.add(midBellyMesh);

  const tailStemBone = new THREE.Group();
  tailStemBone.position.set(0, -0.22, -0.52);
  midBodyBone.add(tailStemBone);

  const tailStemMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.28, 0.36, seg(16), seg(24)), blueSkinMat);
  tailStemMesh.rotation.x = Math.PI / 2.6;
  tailStemBone.add(tailStemMesh);

  const tailFlukeBone = new THREE.Group();
  tailFlukeBone.position.set(0, -0.18, -0.38);
  tailStemBone.add(tailFlukeBone);

  [-1, 1].forEach((side) => {
    const lobe = new THREE.Mesh(new THREE.CapsuleGeometry(0.12, 0.36, seg(12), seg(18)), blueSkinMat);
    lobe.scale.set(0.9, 1, 0.42);
    lobe.position.set(side * 0.24, 0, -0.08);
    lobe.rotation.z = side * -1.12;
    lobe.rotation.y = side * 0.25;
    tailFlukeBone.add(lobe);
  });

  // 2. 5 Socket Accessories
  const headSocket = new THREE.Group();
  headSocket.position.set(0, 0.72, 0.08);
  headThoraxBone.add(headSocket);

  const faceSocket = new THREE.Group();
  faceSocket.position.set(0, 0.1, 0.72);
  headThoraxBone.add(faceSocket);

  // Accessory 1: Crown
  const crownProp = new THREE.Group();
  crownProp.rotation.z = -0.18;
  crownProp.position.set(0.12, 0.02, 0);
  crownProp.add(new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.22, 0.14, 24), goldMat));
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2;
    const spike = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.18, 12), goldMat);
    spike.position.set(Math.cos(a) * 0.22, 0.14, Math.sin(a) * 0.22);
    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.032, 10, 10), neonCyanMat);
    pearl.position.set(Math.cos(a) * 0.22, 0.23, Math.sin(a) * 0.22);
    crownProp.add(spike, pearl);
  }
  headSocket.add(crownProp);

  // Accessory 2: Sailor Hat
  const sailorHatProp = new THREE.Group();
  sailorHatProp.rotation.x = -0.15;
  const hatBrim = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.36, 0.14, 28), whiteHatMat);
  const hatBand = new THREE.Mesh(new THREE.CylinderGeometry(0.365, 0.355, 0.07, 28), navyMat);
  hatBand.position.y = -0.04;
  const hatTop = new THREE.Mesh(new THREE.SphereGeometry(0.32, 24, 16), whiteHatMat);
  hatTop.scale.set(1, 0.45, 1);
  hatTop.position.y = 0.06;
  const hatBadge = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.014, 10, 20), goldMat);
  hatBadge.position.set(0, 0.02, 0.38);
  sailorHatProp.add(hatBrim, hatBand, hatTop, hatBadge);
  headSocket.add(sailorHatProp);

  // Accessory 3: Cyber Headphones
  const headphonesProp = new THREE.Group();
  headphonesProp.position.set(0, -0.68, 0.02);
  headphonesProp.add(new THREE.Mesh(new THREE.TorusGeometry(0.82, 0.045, 16, 40, Math.PI), navyMat));
  [-1, 1].forEach((side) => {
    const earCup = new THREE.Group();
    earCup.position.set(side * 0.81, -0.04, 0);
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.14, 24), navyMat);
    pad.rotation.z = Math.PI / 2;
    const neonRing = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.024, 12, 28), neonCyanMat);
    neonRing.rotation.y = Math.PI / 2;
    neonRing.position.x = side * 0.075;
    const pinkConnector = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.08, 16), neonPinkMat);
    pinkConnector.position.y = 0.22;
    earCup.add(pad, neonRing, pinkConnector);
    headphonesProp.add(earCup);
  });
  headSocket.add(headphonesProp);

  // Accessory 4: Star Sunglasses
  const starGlassesProp = new THREE.Group();
  const createStarShape = (outerR: number, innerR: number) => {
    const shape = new THREE.Shape();
    for (let i = 0; i < 10; i++) {
      const r = i % 2 === 0 ? outerR : innerR;
      const a = (i * Math.PI) / 5 + Math.PI / 2;
      if (i === 0) shape.moveTo(Math.cos(a) * r, Math.sin(a) * r);
      else shape.lineTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    shape.closePath();
    return shape;
  };
  const starLensMat = new THREE.MeshPhysicalMaterial({
    color: 0xff66c4,
    roughness: 0.1,
    metalness: 0.3,
    transparent: true,
    opacity: 0.82,
  });
  const starGeo = new THREE.ExtrudeGeometry(createStarShape(0.24, 0.11), {
    depth: 0.035,
    bevelEnabled: true,
    bevelThickness: 0.012,
    bevelSize: 0.012,
  });
  [-1, 1].forEach((side) => {
    const starFrame = new THREE.Mesh(starGeo, goldMat);
    starFrame.position.set(side * 0.42, 0, 0.02);
    starFrame.rotation.y = side * 0.35;
    const innerLens = new THREE.Mesh(new THREE.ShapeGeometry(createStarShape(0.2, 0.09)), starLensMat);
    innerLens.position.z = 0.045;
    starFrame.add(innerLens);
    starGlassesProp.add(starFrame);
  });
  const glassesBridge = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.38, 12), goldMat);
  glassesBridge.rotation.z = Math.PI / 2;
  glassesBridge.position.z = 0.08;
  starGlassesProp.add(glassesBridge);
  faceSocket.add(starGlassesProp);

  // Accessory 5: Beach Ball
  const beachBallProp = new THREE.Group();
  beachBallProp.position.set(-1.1, -0.65, 0.4);
  const ballColors = [0xff4757, 0xffd32a, 0x1e90ff, 0xffffff, 0x2ed573, 0xff6b81];
  for (let i = 0; i < 6; i++) {
    const sliceGeo = new THREE.SphereGeometry(0.36, 14, 18, (i * Math.PI) / 3, Math.PI / 3);
    const sliceMat = new THREE.MeshPhysicalMaterial({ color: ballColors[i], roughness: 0.2, clearcoat: 0.8 });
    beachBallProp.add(new THREE.Mesh(sliceGeo, sliceMat));
  }
  const ballCapTop = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 10), whiteHatMat);
  ballCapTop.position.y = 0.27;
  beachBallProp.add(ballCapTop);
  scene.add(beachBallProp);

  // Bubbles
  const bubbleCount = state.quality === 'low' ? 4 : 8;
  const bubbleMat = new THREE.MeshPhysicalMaterial({
    color: 0xdff8ff,
    roughness: 0.05,
    transmission: 0.75,
    transparent: true,
    opacity: 0.52,
  });
  const bubbles: Array<import('three').Mesh> = [];
  for (let i = 0; i < bubbleCount; i++) {
    const r = 0.05 + (i % 3) * 0.03;
    const b = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 12), bubbleMat);
    b.userData = {
      baseX: ((i % 4) - 1.5) * 0.75,
      y: ((i % 3) - 1) * 0.8,
      z: -0.4 + (i % 2) * 0.6,
      speed: 0.35 + (i % 4) * 0.12,
      phase: i * 0.9,
    };
    scene.add(b);
    bubbles.push(b);
  }

  const syncAccessories = () => {
    crownProp.visible = state.hat === 'crown';
    sailorHatProp.visible = state.hat === 'sailor';
    headphonesProp.visible = state.hat === 'headphones';
    starGlassesProp.visible = state.glasses;
    beachBallProp.visible = state.ball;
  };
  syncAccessories();

  const renderOnce = () => {
    if (!disposed) renderer.render(scene, camera);
  };

  const applyPose = (nextPose: DolphinPose) => {
    // Normalize rotation modulo 2*PI so switching out of flip never unwinds backwards
    dolphinRoot.rotation.x = dolphinRoot.rotation.x % (Math.PI * 2);
    state.pose = nextPose;
    if (nextPose === 'flip') {
      flipAngle = 0;
      poseTimer = 1.35;
    } else if (nextPose === 'wave') {
      poseTimer = 2.6;
    } else if (nextPose === 'playBall') {
      state.ball = true;
      poseTimer = 3.6;
      syncAccessories();
    } else {
      poseTimer = 0;
    }
    notify();
    if (state.reducedMotion) renderOnce();
  };

  const stepAnimation = (dt: number) => {
    elapsed += dt;
    const t = elapsed;

    if (poseTimer > 0) {
      poseTimer -= dt;
      if (poseTimer <= 0) {
        dolphinRoot.rotation.x = dolphinRoot.rotation.x % (Math.PI * 2);
        state.pose = 'idle';
        notify();
      }
    }

    bubbles.forEach((b) => {
      b.userData.y += b.userData.speed * dt;
      if (b.userData.y > 1.7) b.userData.y = -1.6;
      b.position.set(
        b.userData.baseX + Math.sin(t * 2 + b.userData.phase) * 0.14,
        b.userData.y,
        b.userData.z
      );
    });

    const waveSpeed = state.pose === 'sleep' ? 1.2 : state.pose === 'playBall' ? 5.5 : 3.2;
    const waveAmp = state.pose === 'sleep' ? 0.06 : 0.16;
    midBodyBone.rotation.x = Math.sin(t * waveSpeed) * waveAmp;
    tailStemBone.rotation.x = Math.sin(t * waveSpeed - 0.8) * (waveAmp * 1.4);
    tailFlukeBone.rotation.x = Math.sin(t * waveSpeed - 1.6) * (waveAmp * 1.9);

    // Blink / Sleep eyelids
    if (state.pose === 'sleep') {
      leftEye.scale.y = damp(leftEye.scale.y, 0.08, 7.5, dt);
      rightEye.scale.y = damp(rightEye.scale.y, 0.08, 7.5, dt);
    } else if (t > nextBlink) {
      const bp = (t - nextBlink) / 0.15;
      if (bp < 1) {
        const sy = Math.max(0.08, Math.abs(Math.cos(bp * Math.PI)));
        leftEye.scale.y = sy;
        rightEye.scale.y = sy;
      } else {
        leftEye.scale.y = 1;
        rightEye.scale.y = 1;
        nextBlink = t + 2.4 + Math.random() * 2.8;
      }
    } else {
      leftEye.scale.y = damp(leftEye.scale.y, 1, 12, dt);
      rightEye.scale.y = damp(rightEye.scale.y, 1, 12, dt);
    }

    if (state.pose === 'flip') {
      flipAngle = Math.min(Math.PI * 2, flipAngle + (Math.PI * 2 * dt) / 1.15);
      dolphinRoot.position.y = Math.sin((flipAngle / (Math.PI * 2)) * Math.PI) * 0.75;
      dolphinRoot.rotation.x = -flipAngle;
      dolphinRoot.rotation.z = damp(dolphinRoot.rotation.z, 0, 7, dt);
      leftFinJoint.rotation.z = -0.6;
      rightFinJoint.rotation.z = 0.6;
    } else {
      dolphinRoot.rotation.x = damp(dolphinRoot.rotation.x, 0.12, 7, dt);
      if (state.pose === 'wave') {
        dolphinRoot.position.y = Math.sin(t * 3) * 0.12;
        headThoraxBone.rotation.z = damp(headThoraxBone.rotation.z, -0.22, 8, dt);
        headThoraxBone.rotation.y = damp(headThoraxBone.rotation.y, 0.2, 8, dt);
        headThoraxBone.rotation.x = damp(headThoraxBone.rotation.x, 0, 8, dt);
        rightFinJoint.rotation.z = -1.65 + Math.sin(t * 15) * 0.42;
        leftFinJoint.rotation.z = damp(leftFinJoint.rotation.z, Math.sin(t * 3) * 0.15, 7, dt);
      } else if (state.pose === 'playBall') {
        const bounceCycle = Math.abs(Math.sin(t * 5.2));
        dolphinRoot.position.y = Math.cos(t * 5.2) * 0.12;
        headThoraxBone.rotation.x = -0.38 + Math.sin(t * 5.2) * 0.14;
        headThoraxBone.rotation.y = damp(headThoraxBone.rotation.y, 0, 7, dt);
        headThoraxBone.rotation.z = Math.sin(t * 2.6) * 0.1;
        leftFinJoint.rotation.z = Math.sin(t * 10) * 0.35;
        rightFinJoint.rotation.z = -Math.sin(t * 10) * 0.35;

        beachBallProp.position.x = damp(beachBallProp.position.x, 0, 10, dt);
        beachBallProp.position.y = 0.48 + bounceCycle * 0.85;
        beachBallProp.position.z = damp(beachBallProp.position.z, 0.78, 10, dt);
        beachBallProp.rotation.x += dt * 4.5;
        beachBallProp.rotation.z += dt * 2.8;
      } else if (state.pose === 'thinking') {
        dolphinRoot.position.y = Math.sin(t * 2.2) * 0.08;
        headThoraxBone.rotation.z = damp(headThoraxBone.rotation.z, 0.32, 6, dt);
        headThoraxBone.rotation.y = Math.sin(t * 1.5) * 0.18;
        headThoraxBone.rotation.x = damp(headThoraxBone.rotation.x, 0, 6, dt);
        rightFinJoint.rotation.z = damp(rightFinJoint.rotation.z, -1.1, 7, dt);
        leftFinJoint.rotation.z = damp(leftFinJoint.rotation.z, 0.1, 7, dt);
      } else if (state.pose === 'sleep') {
        dolphinRoot.position.y = Math.sin(t * 1.1) * 0.08 - 0.1;
        headThoraxBone.rotation.z = damp(headThoraxBone.rotation.z, 0.25, 4, dt);
        headThoraxBone.rotation.x = damp(headThoraxBone.rotation.x, 0.18, 4, dt);
        headThoraxBone.rotation.y = damp(headThoraxBone.rotation.y, -0.2, 4, dt);
      } else {
        dolphinRoot.position.y = Math.sin(t * 2.4) * 0.12;
        const targetYaw = clamp(pointer.x * 0.48, -0.5, 0.5);
        const targetPitch = clamp(-pointer.y * 0.3, -0.32, 0.32);
        headThoraxBone.rotation.y = damp(headThoraxBone.rotation.y, targetYaw, 6, dt);
        headThoraxBone.rotation.x = damp(headThoraxBone.rotation.x, targetPitch, 6, dt);
        headThoraxBone.rotation.z = damp(headThoraxBone.rotation.z, -targetYaw * 0.25, 6, dt);
        leftFinJoint.rotation.z = Math.sin(t * 3.2) * 0.22;
        rightFinJoint.rotation.z = -Math.sin(t * 3.2) * 0.22;
      }
    }

    if (state.pose !== 'playBall' && beachBallProp.visible) {
      beachBallProp.position.x = damp(beachBallProp.position.x, -1.05, 6, dt);
      beachBallProp.position.y = damp(beachBallProp.position.y, -0.58 + Math.sin(t * 2.8 + 1) * 0.12, 6, dt);
      beachBallProp.position.z = damp(beachBallProp.position.z, 0.35, 6, dt);
      beachBallProp.rotation.y += dt * 1.1;
    }

    renderer.render(scene, camera);
  };

  const loop = (nowMs: number) => {
    if (disposed) return;
    if (typeof document !== 'undefined' && document.hidden) {
      rafId = requestAnimationFrame(loop);
      lastWallMs = nowMs;
      return;
    }
    const dt = Math.min(0.05, Math.max(0.001, (nowMs - lastWallMs) / 1000));
    lastWallMs = nowMs;
    if (!state.reducedMotion) {
      stepAnimation(dt);
    }
    rafId = requestAnimationFrame(loop);
  };

  const onPointerMove = (e: PointerEvent) => {
    pointer.x = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
    pointer.y = -(e.clientY / Math.max(1, window.innerHeight)) * 2 + 1;
  };
  const onContainerClick = () => {
    if (opts.interactiveClick === false) return;
    applyPose(FUN_POSES[clickPoseIdx % FUN_POSES.length]);
    clickPoseIdx++;
  };
  const onContextLost = (ev: Event) => {
    ev.preventDefault();
    state.webglActive = false;
    notify();
    opts.onWebGLUnavailable?.();
  };

  window.addEventListener('pointermove', onPointerMove, { passive: true });
  container.addEventListener('click', onContainerClick);
  renderer.domElement.addEventListener('webglcontextlost', onContextLost);

  const ro =
    typeof ResizeObserver !== 'undefined'
      ? new ResizeObserver(() => {
          if (disposed) return;
          const w = Math.max(80, container.clientWidth);
          const h = Math.max(80, container.clientHeight);
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          renderer.setSize(w, h);
          if (state.reducedMotion) renderOnce();
        })
      : null;
  ro?.observe(container);

  renderOnce();
  rafId = requestAnimationFrame(loop);
  notify();

  return {
    setPose: applyPose,
    setHat(hat: DolphinHat) {
      state.hat = hat;
      const idx = HAT_ORDER.indexOf(hat);
      if (idx >= 0) hatIndex = idx;
      syncAccessories();
      notify();
      if (state.reducedMotion) renderOnce();
    },
    cycleHat() {
      hatIndex = (hatIndex + 1) % HAT_ORDER.length;
      const next = HAT_ORDER[hatIndex];
      state.hat = next;
      syncAccessories();
      notify();
      if (state.reducedMotion) renderOnce();
      return next;
    },
    toggleGlasses(force?: boolean) {
      state.glasses = typeof force === 'boolean' ? force : !state.glasses;
      syncAccessories();
      notify();
      if (state.reducedMotion) renderOnce();
      return state.glasses;
    },
    toggleBall(force?: boolean) {
      state.ball = typeof force === 'boolean' ? force : !state.ball;
      syncAccessories();
      notify();
      if (state.reducedMotion) renderOnce();
      return state.ball;
    },
    setQuality(q: DolphinQuality) {
      state.quality = q;
      renderer.setPixelRatio(q === 'low' ? 1 : Math.min(window.devicePixelRatio || 1, 2));
      notify();
    },
    setReducedMotion(rm: boolean) {
      state.reducedMotion = rm;
      notify();
      if (rm) renderOnce();
    },
    getState: () => ({ ...state }),
    dispose() {
      disposed = true;
      if (rafId !== null) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
      window.removeEventListener('pointermove', onPointerMove);
      container.removeEventListener('click', onContainerClick);
      renderer.domElement.removeEventListener('webglcontextlost', onContextLost);
      ro?.disconnect();
      scene.traverse((obj) => {
        const mesh = obj as { geometry?: { dispose?: () => void }; material?: { dispose?: () => void } | Array<{ dispose?: () => void }> };
        mesh.geometry?.dispose?.();
        if (Array.isArray(mesh.material)) {
          mesh.material.forEach((m) => m.dispose?.());
        } else {
          mesh.material?.dispose?.();
        }
      });
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    },
  };
}

function createNoopController(state: DolphinMascotState, notify: () => void): DolphinMascotController {
  return {
    setPose(pose) {
      state.pose = pose;
      notify();
    },
    setHat(hat) {
      state.hat = hat;
      notify();
    },
    cycleHat() {
      const idx = (Math.max(0, HAT_ORDER.indexOf(state.hat)) + 1) % HAT_ORDER.length;
      state.hat = HAT_ORDER[idx];
      notify();
      return state.hat;
    },
    toggleGlasses(force) {
      state.glasses = typeof force === 'boolean' ? force : !state.glasses;
      notify();
      return state.glasses;
    },
    toggleBall(force) {
      state.ball = typeof force === 'boolean' ? force : !state.ball;
      notify();
      return state.ball;
    },
    setQuality(q) {
      state.quality = q;
      notify();
    },
    setReducedMotion(rm) {
      state.reducedMotion = rm;
      notify();
    },
    getState: () => ({ ...state }),
    dispose: () => {},
  };
}
