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

import { buildPixarDolphinRig, type PixarDolphinPose } from './pixarDolphinBuilder';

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

  // Soft Pixar / Toy 3D studio lighting
  scene.add(new THREE.AmbientLight(0xffffff, 1.15));
  const mainLight = new THREE.DirectionalLight(0xffffff, 1.75);
  mainLight.position.set(3.5, 5, 4.5);
  scene.add(mainLight);

  const rimLight = new THREE.DirectionalLight(0xa8ecff, 1.35);
  rimLight.position.set(-4, 3, -3);
  scene.add(rimLight);

  const bounceLight = new THREE.PointLight(0xffd6eb, 0.95, 7);
  bounceLight.position.set(0, -2, 2);
  scene.add(bounceLight);

  // Unified Seamless Pixar Chibi Dolphin Sculpt + Floating Bubbles
  const pixar = buildPixarDolphinRig(state.quality);
  const dolphinRoot = pixar.rootGroup;
  dolphinRoot.scale.setScalar(1.26);
  scene.add(dolphinRoot);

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
      baseX: ((i % 4) - 1.5) * 0.78,
      y: ((i % 3) - 1) * 0.8,
      z: -0.45 + (i % 2) * 0.65,
      speed: 0.35 + (i % 4) * 0.12,
      phase: i * 0.9,
    };
    scene.add(b);
    bubbles.push(b);
  }

  const syncAccessories = () => {
    pixar.applyAccessories({
      hat: state.hat,
      glasses: state.glasses,
      ball: state.ball,
    });
  };
  syncAccessories();

  const renderOnce = () => {
    if (!disposed) renderer.render(scene, camera);
  };

  const applyPose = (nextPose: DolphinPose) => {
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

    let blinkAmount = 0;
    if (state.pose === 'sleep') {
      blinkAmount = 1;
    } else if (t > nextBlink) {
      const bp = (t - nextBlink) / 0.16;
      if (bp < 1) {
        blinkAmount = Math.sin(bp * Math.PI);
      } else {
        nextBlink = t + 2.4 + Math.random() * 2.8;
      }
    }

    if (state.pose === 'flip') {
      flipAngle = Math.min(Math.PI * 2, flipAngle + (Math.PI * 2 * dt) / 1.15);
      dolphinRoot.position.y = Math.sin((flipAngle / (Math.PI * 2)) * Math.PI) * 0.55;
      dolphinRoot.rotation.x = damp(dolphinRoot.rotation.x, 0.08, 7, dt);
    } else {
      flipAngle = 0;
      dolphinRoot.position.y = 0;
      dolphinRoot.rotation.x = damp(dolphinRoot.rotation.x, 0.08, 7, dt);
    }
    dolphinRoot.rotation.y = damp(dolphinRoot.rotation.y, clamp(pointer.x * 0.25, -0.35, 0.35), 5, dt);

    pixar.update({
      timeSec: t,
      pose: state.pose as PixarDolphinPose,
      intensity: 'normal',
      swimSpeed: 1,
      blinkAmount,
      gazeX: pointer.x,
      gazeY: pointer.y,
      reducedMotion: state.reducedMotion,
      flipAngle: state.pose === 'flip' ? flipAngle : 0,
    });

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
