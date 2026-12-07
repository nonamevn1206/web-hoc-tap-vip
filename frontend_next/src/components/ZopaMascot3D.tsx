import React, { useEffect, useMemo, useRef, useState } from 'react';
import type { ZopaAccessoryId, ZopaExpressionState, ZopaRoomThemeId } from '../lib/zopaBus';
import {
  sharedZopaController,
  ZOPA_POSE_ASSETS,
  type ZopaPoseAssetKey,
} from '../lib/zopaAnimationController';

export type ZopaMascotClipAction = 'Idle' | 'Wave' | 'Dance' | 'Jump' | 'PlayBall' | 'Read' | 'Sleep';
export type ZopaMascotCameraAngle = 'three_quarter' | 'front' | 'side' | 'back';

export interface ZopaMascot3DProps {
  action?: ZopaMascotClipAction;
  expression?: ZopaExpressionState | string;
  cameraAngle?: ZopaMascotCameraAngle;
  roomTheme?: ZopaRoomThemeId;
  accessory?: ZopaAccessoryId | string;
  reducedMotion?: boolean;
  compact?: boolean;
  height?: number;
  nickname?: string;
  className?: string;
  interactive?: boolean;
  onModelLoaded?: (states: string[]) => void;
  onInteract?: (kind?: string) => void;
}

const ANGLE_RADIANS: Record<ZopaMascotCameraAngle, number> = {
  front: 0,
  three_quarter: -0.45,
  side: 1.25,
  back: Math.PI,
};

interface ZoneConfig {
  label_vi: string;
  bgGradient: string;
  keyHex: number;
  rimHex: number;
  hemiSky: number;
  hemiGround: number;
  ringHex: number;
  props: Array<{ glb: string; pos: [number, number, number]; scale: number; rotY?: number }>;
  swimmers: string[];
}

const ZONE_CONFIGS: Record<ZopaRoomThemeId, ZoneConfig> = {
  aurora_lagoon: {
    label_vi: 'Đại dương Cực Quang',
    bgGradient: 'linear-gradient(155deg, #072038 0%, #0e3a5c 48%, #1e1b4b 100%)',
    keyHex: 0xfff8ef,
    rimHex: 0x38bdf8,
    hemiSky: 0xe0f2fe,
    hemiGround: 0x0f172a,
    ringHex: 0x2dd4bf,
    props: [
      { glb: '/assets/zopa/glb/Plant_1.glb', pos: [-2.1, -0.85, -1.2], scale: 0.9 },
      { glb: '/assets/zopa/glb/Crystal1.glb', pos: [1.9, -0.85, -1.0], scale: 1.1 },
      { glb: '/assets/zopa/glb/Rock_1.glb', pos: [-1.5, -0.95, -1.7], scale: 0.9 },
      { glb: '/assets/zopa/glb/Star.glb', pos: [1.3, -0.82, 0.7], scale: 0.7 },
    ],
    swimmers: ['/assets/zopa/glb/BlueTang.glb', '/assets/zopa/glb/Clownfish.glb'],
  },
  study_room: {
    label_vi: 'Phòng học Chibi',
    bgGradient: 'linear-gradient(155deg, #172554 0%, #1e293b 55%, #0f172a 100%)',
    keyHex: 0xfff5e4,
    rimHex: 0x60a5fa,
    hemiSky: 0xdbeafe,
    hemiGround: 0x1e293b,
    ringHex: 0x38bdf8,
    props: [
      { glb: '/assets/zopa/glb/Bookshelf.glb', pos: [-2.1, -0.9, -1.6], scale: 0.9, rotY: 0.4 },
      { glb: '/assets/zopa/glb/Book_Open.glb', pos: [1.45, -0.6, 0.4], scale: 1.1, rotY: -0.35 },
      { glb: '/assets/zopa/glb/Book2.glb', pos: [-1.3, -0.78, 0.5], scale: 1.0 },
    ],
    swimmers: ['/assets/zopa/glb/RoyalGramma.glb'],
  },
  coral_library: {
    label_vi: 'Thư viện San Hô',
    bgGradient: 'linear-gradient(155deg, #1e293b 0%, #312e81 52%, #78350f 100%)',
    keyHex: 0xfff3e0,
    rimHex: 0xf59e0b,
    hemiSky: 0xfef3c7,
    hemiGround: 0x292524,
    ringHex: 0xfbbf24,
    props: [
      { glb: '/assets/zopa/glb/Bookshelf.glb', pos: [2.0, -0.9, -1.6], scale: 0.95, rotY: -0.45 },
      { glb: '/assets/zopa/glb/Book_Open.glb', pos: [-1.4, -0.62, 0.5], scale: 1.15, rotY: 0.4 },
      { glb: '/assets/zopa/glb/Plant_2.glb', pos: [-2.2, -0.88, -1.3], scale: 0.85 },
    ],
    swimmers: ['/assets/zopa/glb/ButterflyFish.glb'],
  },
  play_reef: {
    label_vi: 'Khu vui chơi Rạn Ngọc',
    bgGradient: 'linear-gradient(155deg, #064e3b 0%, #0f766e 50%, #1d4ed8 100%)',
    keyHex: 0xffffff,
    rimHex: 0x34d399,
    hemiSky: 0xccfbf1,
    hemiGround: 0x064e3b,
    ringHex: 0x5eead4,
    props: [
      { glb: '/assets/zopa/glb/Chest_gold.glb', pos: [-1.8, -0.88, -0.9], scale: 0.95, rotY: 0.4 },
      { glb: '/assets/zopa/glb/Star.glb', pos: [1.65, -0.78, 0.4], scale: 0.95 },
      { glb: '/assets/zopa/glb/Plant_3.glb', pos: [2.1, -0.88, -1.2], scale: 0.9 },
    ],
    swimmers: ['/assets/zopa/glb/Clownfish.glb', '/assets/zopa/glb/YellowTang.glb'],
  },
  starlight_cove: {
    label_vi: 'Khu nghỉ ngơi Đêm Sao',
    bgGradient: 'linear-gradient(155deg, #090d1a 0%, #1e1b4b 54%, #3b0764 100%)',
    keyHex: 0xe0e7ff,
    rimHex: 0xa78bfa,
    hemiSky: 0xeedeff,
    hemiGround: 0x0f172a,
    ringHex: 0x818cf8,
    props: [
      { glb: '/assets/zopa/glb/Crystal2.glb', pos: [-1.9, -0.88, -1.1], scale: 1.1 },
      { glb: '/assets/zopa/glb/Crystal3.glb', pos: [1.85, -0.88, -1.0], scale: 1.15 },
      { glb: '/assets/zopa/glb/Rock_2.glb', pos: [0.0, -0.98, -1.8], scale: 1.0 },
    ],
    swimmers: ['/assets/zopa/glb/Manta_ray.glb'],
  },
};

function resolvePoseAsset(
  action?: ZopaMascotClipAction,
  expression?: string,
  cameraAngle?: ZopaMascotCameraAngle
): ZopaPoseAssetKey {
  if (cameraAngle === 'back') return 'back';
  if (action === 'Sleep' || expression === 'sleeping') return 'sleepy';
  if (action === 'Read' || expression === 'reading' || expression === 'thinking') return 'thinking';
  if (action === 'Wave' || expression === 'greeting') return 'idle_wave';
  if (action === 'Jump' || action === 'Dance' || expression === 'celebrating' || expression === 'leveling_up') {
    return 'celebrating';
  }
  if (expression === 'listening') return 'listening';
  if (expression === 'happy' || expression === 'encouraging' || expression === 'proud') return 'encouraging';
  if (expression === 'confused' || expression === 'sad') return 'comforting';
  if (expression === 'speaking') return 'speaking';
  return 'front';
}

function isWebGLSupported(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') ||
          canvas.getContext('webgl') ||
          canvas.getContext('experimental-webgl'))
    );
  } catch {
    return false;
  }
}

export const ZopaMascot3D: React.FC<ZopaMascot3DProps> = ({
  action = 'Idle',
  expression = 'idle',
  cameraAngle = 'three_quarter',
  roomTheme = 'aurora_lagoon',
  reducedMotion = false,
  compact = false,
  height = 390,
  nickname = 'Zopa',
  className = '',
  interactive = true,
  onModelLoaded,
  onInteract,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [fallback2D, setFallback2D] = useState<boolean>(() => !isWebGLSupported());
  const [loadingWorld, setLoadingWorld] = useState<boolean>(true);
  const [ballImpulse, setBallImpulse] = useState<number>(0);

  const reducedMotionRef = useRef(reducedMotion);
  reducedMotionRef.current = reducedMotion;

  const angleRef = useRef<ZopaMascotCameraAngle>(cameraAngle);
  angleRef.current = cameraAngle;

  const actionRef = useRef<ZopaMascotClipAction>(action);
  actionRef.current = action;

  const expressionRef = useRef<string>(String(expression || 'idle'));
  expressionRef.current = String(expression || 'idle');

  const onLoadedRef = useRef(onModelLoaded);
  onLoadedRef.current = onModelLoaded;

  const onInteractRef = useRef(onInteract);
  onInteractRef.current = onInteract;

  const poseAssetKey = useMemo(
    () => resolvePoseAsset(action, String(expression || ''), cameraAngle),
    [action, expression, cameraAngle]
  );
  const poseUrl = ZOPA_POSE_ASSETS[poseAssetKey] || ZOPA_POSE_ASSETS.front;

  useEffect(() => {
    if (fallback2D) return;
    const host = containerRef.current;
    if (!host) return;

    let disposed = false;
    let rafId = 0;
    let isVisible = true;
    let isTabVisible = typeof document === 'undefined' ? true : document.visibilityState !== 'hidden';
    let rendererRef: import('three').WebGLRenderer | null = null;
    let sceneRef: import('three').Scene | null = null;
    let resizeObserver: ResizeObserver | null = null;
    let intersectionObserver: IntersectionObserver | null = null;
    let pointerCleanup: (() => void) | null = null;
    let visibilityCleanup: (() => void) | null = null;

    setLoadingWorld(true);

    const boot = async () => {
      try {
        const [THREE, { GLTFLoader }] = await Promise.all([
          import('three'),
          import('three/examples/jsm/loaders/GLTFLoader.js'),
        ]);
        if (disposed || !containerRef.current) return;

        const zone = ZONE_CONFIGS[roomTheme] || ZONE_CONFIGS.aurora_lagoon;
        const w = Math.max(160, host.clientWidth || (compact ? 140 : 520));
        const h = Math.max(140, host.clientHeight || height);

        const renderer = new THREE.WebGLRenderer({
          antialias: true,
          alpha: true,
          powerPreference: 'high-performance',
        });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, compact ? 1.5 : 2));
        renderer.setSize(w, h, false);
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.08;
        renderer.domElement.style.width = '100%';
        renderer.domElement.style.height = '100%';
        renderer.domElement.style.display = 'block';
        renderer.domElement.setAttribute('data-zopa-mascot-canvas', 'zopa_volumetric_glb_3d');
        renderer.domElement.setAttribute('data-zopa-zone', roomTheme);
        host.innerHTML = '';
        host.appendChild(renderer.domElement);
        rendererRef = renderer;

        const scene = new THREE.Scene();
        sceneRef = scene;

        const camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 80);
        camera.position.set(0, 0.55, compact ? 3.95 : 4.35);
        camera.lookAt(0, 0.22, 0);

        const hemi = new THREE.HemisphereLight(zone.hemiSky, zone.hemiGround, 1.85);
        const keyLight = new THREE.DirectionalLight(zone.keyHex, 2.25);
        keyLight.position.set(3.2, 4.6, 4.4);
        const fillLight = new THREE.DirectionalLight(0xe0f2fe, 1.25);
        fillLight.position.set(-2.5, 1.5, 4.2);
        const rimLight = new THREE.DirectionalLight(zone.rimHex, 1.75);
        rimLight.position.set(-2.2, 2.6, -3.8);
        scene.add(hemi, keyLight, fillLight, rimLight);

        // Luminous water stage pedestal ring
        const pedestalGeo = new THREE.RingGeometry(0.95, 1.12, 48);
        const pedestalMat = new THREE.MeshBasicMaterial({
          color: zone.ringHex,
          transparent: true,
          opacity: 0.45,
          side: THREE.DoubleSide,
        });
        const pedestal = new THREE.Mesh(pedestalGeo, pedestalMat);
        pedestal.rotation.x = -Math.PI / 2;
        pedestal.position.y = -0.98;
        scene.add(pedestal);

        // True volumetric sculpted 3D Zopa Chibi Dolphin GLB Rig
        const gltfLoader = new GLTFLoader();
        const zopaGltf = await gltfLoader.loadAsync('/assets/zopa/zopa_dolphin_3d.glb');
        if (disposed) {
          renderer.dispose();
          return;
        }
        const zopaModel = zopaGltf.scene;
        zopaModel.scale.setScalar(compact ? 1.05 : 1.14);
        const zopaGroup = new THREE.Group();
        zopaGroup.position.set(0, 0.08, 0.1);
        zopaGroup.add(zopaModel);
        scene.add(zopaGroup);

        // Bind hierarchical anatomical rig nodes from GLB
        const nodeBody = zopaModel.getObjectByName('BodyGroup');
        const nodeHead = zopaModel.getObjectByName('HeadGroup');
        const nodeFinL = zopaModel.getObjectByName('FinL');
        const nodeFinR = zopaModel.getObjectByName('FinR');
        const nodeTail = zopaModel.getObjectByName('TailGroup');
        const nodeEyelidL = zopaModel.getObjectByName('EyelidL');
        const nodeEyelidR = zopaModel.getObjectByName('EyelidR');
        const nodeJaw = zopaModel.getObjectByName('JawGroup');
        const nodeCap = zopaModel.getObjectByName('CapGroup');
        const nodeTassel = zopaModel.getObjectByName('Tassel');
        const nodeScarfTail = zopaModel.getObjectByName('ScarfTail');
        const nodeBeachBall = zopaModel.getObjectByName('BeachBall');
        const nodeBookProp = zopaModel.getObjectByName('BookProp');

        // 3D Sparkle Stars (visible on celebrate/dance) & Thinking Light Bulb Orb
        const sparkleGroup = new THREE.Group();
        const spGeo = new THREE.OctahedronGeometry(0.065, 0);
        const spMat = new THREE.MeshStandardMaterial({
          color: 0xfacc15,
          emissive: 0xf59e0b,
          emissiveIntensity: 0.75,
          roughness: 0.2,
        });
        const sparkles: import('three').Mesh[] = [];
        for (let i = 0; i < 6; i++) {
          const sp = new THREE.Mesh(spGeo, spMat);
          sparkleGroup.add(sp);
          sparkles.push(sp);
        }
        sparkleGroup.visible = false;
        zopaGroup.add(sparkleGroup);

        const bulbOrb = new THREE.Mesh(
          new THREE.SphereGeometry(0.11, 16, 16),
          new THREE.MeshStandardMaterial({
            color: 0xfef08a,
            emissive: 0xfacc15,
            emissiveIntensity: 0.9,
            roughness: 0.15,
          })
        );
        bulbOrb.position.set(0.68, 1.05, 0.22);
        bulbOrb.visible = false;
        zopaGroup.add(bulbOrb);

        // Floating ambient bubbles inside Three.js scene
        const bubbleGroup = new THREE.Group();
        const bGeo = new THREE.SphereGeometry(0.055, 12, 12);
        const bMat = new THREE.MeshStandardMaterial({
          color: 0xe0f2fe,
          transparent: true,
          opacity: 0.52,
          roughness: 0.1,
        });
        const bubbles: Array<{ mesh: import('three').Mesh; speed: number; phase: number }> = [];
        for (let i = 0; i < 12; i++) {
          const m = new THREE.Mesh(bGeo, bMat);
          m.position.set((Math.random() - 0.5) * 4.2, -1 + Math.random() * 2.6, (Math.random() - 0.5) * 2.2);
          bubbleGroup.add(m);
          bubbles.push({ mesh: m, speed: 0.3 + Math.random() * 0.45, phase: Math.random() * Math.PI * 2 });
        }
        scene.add(bubbleGroup);

        // Load real CC0 3D aquatic environment props & swimming companion fish (strictly zero monster characters)
        const propLoadPromises = zone.props.map(async (p) => {
          try {
            const g = await gltfLoader.loadAsync(p.glb);
            const root = g.scene;
            root.scale.setScalar(p.scale);
            root.position.set(...p.pos);
            if (p.rotY) root.rotation.y = p.rotY;
            scene.add(root);
          } catch {
            // Optional backdrop prop resilience
          }
        });
        const swimmerMeshes: Array<{ obj: import('three').Object3D; radius: number; speed: number; yBase: number }> = [];
        const swimmerPromises = zone.swimmers.map(async (glbUrl, idx) => {
          try {
            const g = await gltfLoader.loadAsync(glbUrl);
            const root = g.scene;
            root.scale.setScalar(0.11);
            root.position.set((idx === 0 ? -1 : 1) * 1.65, 0.48 + idx * 0.35, -1.35);
            scene.add(root);
            swimmerMeshes.push({
              obj: root,
              radius: 1.75 + idx * 0.35,
              speed: 0.42 + idx * 0.18,
              yBase: 0.45 + idx * 0.4,
            });
          } catch {
            // Optional swimmer resilience
          }
        });
        void Promise.all([...propLoadPromises, ...swimmerPromises]);

        if (disposed) {
          renderer.dispose();
          return;
        }
        setLoadingWorld(false);
        onLoadedRef.current?.(sharedZopaController.getAllStates().map((st) => st.key));

        // Interactive orbit drag & touch/ball bounce
        let userOrbitOffset = 0;
        let dragStartX = 0;
        let dragging = false;
        let movedDrag = false;
        let ballBounceTimer = 0;

        const onDown = (e: PointerEvent) => {
          if (!interactive) return;
          dragging = true;
          movedDrag = false;
          dragStartX = e.clientX;
        };
        const onMove = (e: PointerEvent) => {
          if (!dragging) return;
          const dx = e.clientX - dragStartX;
          if (Math.abs(dx) > 4) movedDrag = true;
          userOrbitOffset += dx * 0.011;
          dragStartX = e.clientX;
        };
        const onUp = () => {
          if (!dragging) return;
          dragging = false;
          if (!movedDrag) {
            ballBounceTimer = 1.0;
            setBallImpulse((n) => n + 1);
            onInteractRef.current?.('pet');
          }
        };
        renderer.domElement.addEventListener('pointerdown', onDown);
        window.addEventListener('pointermove', onMove, { passive: true });
        window.addEventListener('pointerup', onUp);
        pointerCleanup = () => {
          renderer.domElement.removeEventListener('pointerdown', onDown);
          window.removeEventListener('pointermove', onMove);
          window.removeEventListener('pointerup', onUp);
        };

        resizeObserver = new ResizeObserver((entries) => {
          const rect = entries[0]?.contentRect;
          if (!rect || rect.width < 40 || rect.height < 40 || !rendererRef) return;
          camera.aspect = rect.width / rect.height;
          camera.updateProjectionMatrix();
          rendererRef.setSize(rect.width, rect.height, false);
        });
        resizeObserver.observe(host);

        intersectionObserver = new IntersectionObserver(
          (entries) => {
            isVisible = Boolean(entries[0]?.isIntersecting);
          },
          { threshold: 0.05 }
        );
        intersectionObserver.observe(host);

        const onVis = () => {
          isTabVisible = document.visibilityState !== 'hidden';
        };
        document.addEventListener('visibilitychange', onVis);
        visibilityCleanup = () => document.removeEventListener('visibilitychange', onVis);

        let lastTime = performance.now();
        let tAccum = 0;

        const animate = (now: number) => {
          if (disposed) return;
          rafId = requestAnimationFrame(animate);
          if (!isVisible || !isTabVisible) {
            lastTime = now;
            return;
          }
          const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
          lastTime = now;
          tAccum += dt;

          const baseYaw = ANGLE_RADIANS[angleRef.current] ?? -0.45;
          const targetYaw = baseYaw + userOrbitOffset;
          zopaGroup.rotation.y += (targetYaw - zopaGroup.rotation.y) * Math.min(1, dt * 8);

          const act = actionRef.current;
          const expr = expressionRef.current.toLowerCase();
          const isSleeping = act === 'Sleep' || expr === 'sleeping';
          const isReading = act === 'Read' || expr === 'reading';
          const isThinking = expr === 'thinking';
          const isWaving = act === 'Wave' || expr === 'greeting';
          const isCelebrating = act === 'Dance' || act === 'Jump' || expr === 'celebrating' || expr === 'leveling_up';
          const isSpeaking = expr === 'speaking' || expr === 'happy' || expr === 'encouraging';
          const showBall = act === 'PlayBall' || roomTheme === 'play_reef' || ballBounceTimer > 0;

          if (nodeBookProp) nodeBookProp.visible = isReading;
          if (nodeBeachBall) nodeBeachBall.visible = showBall;
          sparkleGroup.visible = isCelebrating;
          bulbOrb.visible = isThinking;

          if (!reducedMotionRef.current) {
            if (ballBounceTimer > 0) {
              ballBounceTimer = Math.max(0, ballBounceTimer - dt * 1.4);
            }
            const hoverSpeed = isCelebrating ? 4.8 : isSleeping ? 1.1 : 2.1;
            const hoverAmp = isCelebrating ? 0.22 : isSleeping ? 0.025 : 0.075;
            const wave = Math.sin(tAccum * hoverSpeed);
            zopaGroup.position.y =
              0.08 + wave * hoverAmp + (ballBounceTimer > 0 ? Math.sin(ballBounceTimer * Math.PI) * 0.26 : 0);

            if (nodeBody) {
              nodeBody.rotation.z = isCelebrating
                ? Math.sin(tAccum * 4.5) * 0.14
                : isSleeping
                  ? 0.08
                  : Math.sin(tAccum * 1.3) * 0.04;
              nodeBody.rotation.x = isReading ? 0.12 : isSleeping ? 0.14 : Math.sin(tAccum * 1.7) * 0.03;
            }
            if (nodeHead) {
              nodeHead.rotation.y = isWaving
                ? Math.sin(tAccum * 3.0) * 0.14
                : isThinking
                  ? -0.22
                  : Math.sin(tAccum * 0.9) * 0.08;
              nodeHead.rotation.z = isThinking ? 0.18 : isCelebrating ? Math.sin(tAccum * 5) * 0.08 : 0.02;
              nodeHead.rotation.x = isSleeping ? 0.25 : isReading ? 0.18 : Math.sin(tAccum * 1.8) * 0.04;
            }

            // Flippers articulation (paddle outward-up smoothly without inward clipping)
            if (nodeFinR) {
              if (isWaving || isCelebrating) {
                nodeFinR.rotation.z = 0.55 + Math.sin(tAccum * 8.5) * 0.35;
                nodeFinR.rotation.y = 0.25;
              } else if (isReading) {
                nodeFinR.rotation.z = -0.15;
                nodeFinR.rotation.y = 0.55;
              } else {
                nodeFinR.rotation.z = -0.32 + Math.sin(tAccum * 2.2) * 0.12;
                nodeFinR.rotation.y = -0.22;
              }
            }
            if (nodeFinL) {
              if (isThinking) {
                nodeFinL.rotation.z = -0.42;
                nodeFinL.rotation.y = -0.55;
              } else if (isCelebrating) {
                nodeFinL.rotation.z = -0.55 - Math.sin(tAccum * 8.5) * 0.35;
                nodeFinL.rotation.y = -0.25;
              } else if (isReading) {
                nodeFinL.rotation.z = 0.15;
                nodeFinL.rotation.y = -0.55;
              } else {
                nodeFinL.rotation.z = 0.32 - Math.sin(tAccum * 2.2) * 0.12;
                nodeFinL.rotation.y = 0.22;
              }
            }
            if (nodeTail) {
              nodeTail.rotation.x = -0.42 + Math.sin(tAccum * (isCelebrating ? 7.5 : 3.2)) * 0.22;
            }
            if (nodeTassel) {
              nodeTassel.rotation.z = 0.18 + Math.sin(tAccum * 3.8) * 0.14;
            }
            if (nodeScarfTail) {
              nodeScarfTail.rotation.z = -0.28 + Math.sin(tAccum * 2.8) * 0.09;
            }
            if (nodeCap) {
              nodeCap.rotation.z = -0.16 + Math.sin(tAccum * 2.1) * 0.03;
            }

            // Periodic natural eyelid blink or Sleep close
            const blinkCycle = tAccum % 3.6;
            const isBlink = blinkCycle > 3.44;
            const lidRx = isSleeping ? -0.18 : isBlink ? -0.22 : -1.35;
            if (nodeEyelidL) nodeEyelidL.rotation.x += (lidRx - nodeEyelidL.rotation.x) * Math.min(1, dt * 18);
            if (nodeEyelidR) nodeEyelidR.rotation.x += (lidRx - nodeEyelidR.rotation.x) * Math.min(1, dt * 18);

            // Live mouth jaw animation when speaking / celebrating
            if (nodeJaw) {
              const targetJaw = isSpeaking || isCelebrating ? 0.24 + Math.abs(Math.sin(tAccum * 11)) * 0.22 : 0.16;
              nodeJaw.rotation.x += (targetJaw - nodeJaw.rotation.x) * Math.min(1, dt * 14);
            }

            // Bouncy BeachBall when active
            if (nodeBeachBall && showBall) {
              const ballArc = Math.abs(Math.sin(tAccum * 2.4 + ballBounceTimer * 3)) * (0.28 + ballBounceTimer * 0.55);
              nodeBeachBall.position.y = -0.52 + ballArc;
              nodeBeachBall.position.x = 0.86 - Math.sin(tAccum * 1.1) * 0.16;
              nodeBeachBall.rotation.y += dt * 1.8;
              nodeBeachBall.rotation.x += dt * 1.1;
            }

            if (isCelebrating) {
              sparkles.forEach((sp, sIdx) => {
                const a = tAccum * 2.4 + (sIdx * Math.PI * 2) / sparkles.length;
                sp.position.set(Math.cos(a) * 1.05, 0.35 + Math.sin(a * 2) * 0.45, Math.sin(a) * 0.75);
                sp.rotation.y += dt * 3;
              });
            }
            if (isThinking) {
              bulbOrb.position.y = 1.05 + Math.sin(tAccum * 3.0) * 0.06;
            }

            for (const sw of swimmerMeshes) {
              const ang = tAccum * sw.speed;
              // Keep companion fish strictly behind Zopa centerpiece (z <= -1.35) so Zopa stays 100% unobstructed
              sw.obj.position.set(
                Math.cos(ang) * sw.radius,
                sw.yBase + Math.sin(ang * 2) * 0.12,
                -1.35 - Math.abs(Math.sin(ang)) * 0.75
              );
              sw.obj.rotation.y = Math.sin(ang) >= 0 ? Math.PI * 0.5 : -Math.PI * 0.5;
            }
            for (const bb of bubbles) {
              bb.mesh.position.y += dt * bb.speed;
              bb.mesh.position.x += Math.sin(tAccum * 1.6 + bb.phase) * 0.002;
              if (bb.mesh.position.y > 1.75) bb.mesh.position.y = -1.05;
            }
          } else {
            // Reduced-motion instantaneous snap to requested angle & expression
            zopaGroup.rotation.y = targetYaw;
            if (nodeEyelidL) nodeEyelidL.rotation.x = isSleeping ? -0.18 : -1.35;
            if (nodeEyelidR) nodeEyelidR.rotation.x = isSleeping ? -0.18 : -1.35;
          }
          renderer.render(scene, camera);
        };
        rafId = requestAnimationFrame(animate);
      } catch {
        if (!disposed) {
          setFallback2D(true);
          setLoadingWorld(false);
        }
      }
    };

    void boot();

    return () => {
      disposed = true;
      if (rafId) cancelAnimationFrame(rafId);
      pointerCleanup?.();
      visibilityCleanup?.();
      resizeObserver?.disconnect();
      intersectionObserver?.disconnect();
      if (sceneRef) {
        sceneRef.traverse((obj: import('three').Object3D) => {
          const mesh = obj as import('three').Mesh;
          if (mesh.geometry) mesh.geometry.dispose();
          if (mesh.material) {
            const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
            for (const m of mats) m.dispose();
          }
        });
      }
      rendererRef?.dispose();
    };
  }, [roomTheme, compact, height, interactive, fallback2D]);

  const zoneCfg = ZONE_CONFIGS[roomTheme] || ZONE_CONFIGS.aurora_lagoon;

  if (fallback2D) {
    return (
      <div
        data-testid="zopa-3d-fallback-stage"
        onClick={() => onInteract?.('pet')}
        style={{ height: `${height}px`, background: zoneCfg.bgGradient }}
        className={`relative flex cursor-pointer flex-col items-center justify-center overflow-hidden rounded-2xl p-6 text-white ${className}`}
      >
        <img
          src={poseUrl}
          alt={`Linh vật ${nickname}`}
          className="h-56 w-56 object-contain drop-shadow-[0_18px_28px_rgba(56,189,248,0.45)]"
        />
        <p className="mt-2 text-sm font-black">{nickname} · {zoneCfg.label_vi}</p>
      </div>
    );
  }

  return (
    <div
      data-testid="zopa-3d-pet-room"
      data-zopa-zone={roomTheme}
      data-ball-bounces={ballImpulse}
      style={{ height: `${height}px`, background: zoneCfg.bgGradient }}
      className={`relative overflow-hidden rounded-2xl border border-white/15 shadow-inner ${className}`}
    >
      <div ref={containerRef} className="h-full w-full cursor-grab active:cursor-grabbing" />
      {loadingWorld && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-slate-950/35">
          <img src={poseUrl} alt={nickname} className="h-40 w-40 object-contain opacity-85" />
        </div>
      )}
      <div className="pointer-events-none absolute bottom-3 left-3 inline-flex items-center gap-1.5 rounded-full bg-slate-950/60 px-3 py-1 text-[11px] font-bold text-sky-100 backdrop-blur-xs">
        <span>Chạm để chơi bóng / vuốt ve {nickname} · Kéo để xoay {zoneCfg.label_vi}</span>
      </div>
    </div>
  );
};

export default ZopaMascot3D;
