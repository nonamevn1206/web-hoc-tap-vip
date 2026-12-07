import React, { useEffect, useRef, useState } from 'react';
import { Sparkles } from 'lucide-react';
import type { ZopaExpressionState, ZopaRoomThemeId } from '../lib/zopaBus';

export type ZopaMascotModelId = 'aqua_chibi' | 'bubble_fish' | 'chibi_dragon' | 'chibi_cat';
export type ZopaMascotClipAction = 'Idle' | 'Wave' | 'Dance' | 'Jump';
export type ZopaMascotCameraAngle = 'three_quarter' | 'front' | 'side' | 'back';

export interface ZopaMascot3DProps {
  modelId?: ZopaMascotModelId;
  action?: ZopaMascotClipAction;
  expression?: ZopaExpressionState | string;
  cameraAngle?: ZopaMascotCameraAngle;
  roomTheme?: ZopaRoomThemeId;
  reducedMotion?: boolean;
  compact?: boolean;
  height?: number;
  nickname?: string;
  className?: string;
  interactive?: boolean;
  onModelLoaded?: (clips: string[]) => void;
  onInteract?: () => void;
}

const MODEL_PATHS: Record<ZopaMascotModelId, string> = {
  aqua_chibi: '/assets/mascot/ZopaAquaChibi.gltf',
  bubble_fish: '/assets/mascot/ZopaBubbleFish.gltf',
  chibi_dragon: '/assets/mascot/ZopaChibiDragon.gltf',
  chibi_cat: '/assets/mascot/ZopaChibiCat.gltf',
};

const ANGLE_RADIANS: Record<ZopaMascotCameraAngle, number> = {
  front: 0,
  three_quarter: -0.45,
  side: Math.PI / 2,
  back: Math.PI,
};

const STUDIO_BACKDROPS: Record<
  ZopaRoomThemeId,
  { bg: string; keyHex: number; rimHex: number; hemiSky: number; hemiGround: number; ringHex: number }
> = {
  aurora_lagoon: {
    bg: 'from-slate-900 via-indigo-950 to-slate-900',
    keyHex: 0xfff8ef,
    rimHex: 0x38bdf8,
    hemiSky: 0xe0f2fe,
    hemiGround: 0x1e293b,
    ringHex: 0x2dd4bf,
  },
  coral_library: {
    bg: 'from-stone-900 via-slate-900 to-amber-950/80',
    keyHex: 0xfff3e0,
    rimHex: 0xf59e0b,
    hemiSky: 0xfef3c7,
    hemiGround: 0x292524,
    ringHex: 0xfbbf24,
  },
  starlight_cove: {
    bg: 'from-slate-950 via-violet-950 to-indigo-950',
    keyHex: 0xf8fafc,
    rimHex: 0xa78bfa,
    hemiSky: 0xeedeff,
    hemiGround: 0x0f172a,
    ringHex: 0x818cf8,
  },
};

function resolveDesiredClipName(
  modelId: ZopaMascotModelId,
  action: ZopaMascotClipAction | undefined,
  expression: string | undefined,
  availableClips: string[]
): string {
  const byLower = new Map(availableClips.map((c) => [c.toLowerCase(), c]));
  const pick = (candidates: string[]) => {
    for (const c of candidates) {
      const found = byLower.get(c.toLowerCase());
      if (found) return found;
    }
    return availableClips[0] || '';
  };

  if (modelId === 'aqua_chibi' || modelId === 'chibi_dragon') {
    if (action === 'Wave') return pick(['Yes', 'Flying_Idle']);
    if (action === 'Dance' || action === 'Jump') return pick(['Fast_Flying', 'Headbutt', 'Flying_Idle']);
    if (action === 'Idle') return pick(['Flying_Idle', 'Yes']);
    const exp = String(expression || '').toLowerCase();
    if (['celebrating', 'excited', 'playing', 'leveling_up', 'dancing', 'swimming'].includes(exp)) {
      return pick(['Fast_Flying', 'Flying_Idle']);
    }
    if (['happy', 'greeting', 'encouraging', 'discovering', 'proud'].includes(exp)) {
      return pick(['Yes', 'Flying_Idle']);
    }
    return pick(['Flying_Idle', 'Idle']);
  }

  // Blob monsters (bubble_fish, chibi_cat): Idle, Walk, Jump, Dance, Yes, No, Bite_Front
  if (action === 'Wave') return pick(['Yes', 'Walk', 'Idle']);
  if (action === 'Dance') return pick(['Dance', 'Jump', 'Idle']);
  if (action === 'Jump') return pick(['Jump', 'Dance', 'Idle']);
  if (action === 'Idle') return pick(['Idle', 'Walk']);

  const exp = String(expression || '').toLowerCase();
  if (['dancing', 'listening', 'music'].includes(exp)) return pick(['Dance', 'Idle']);
  if (['celebrating', 'excited', 'leveling_up', 'playing', 'proud'].includes(exp)) {
    return pick(['Jump', 'Dance', 'Idle']);
  }
  if (['greeting', 'waking_up', 'curious', 'happy', 'encouraging', 'speaking'].includes(exp)) {
    return pick(['Yes', 'Walk', 'Idle']);
  }
  if (['swimming', 'discovering', 'following_cursor'].includes(exp)) {
    return pick(['Walk', 'Idle']);
  }
  return pick(['Idle', 'Flying_Idle']);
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
  modelId = 'aqua_chibi',
  action,
  expression = 'idle',
  cameraAngle = 'three_quarter',
  roomTheme = 'aurora_lagoon',
  reducedMotion = false,
  compact = false,
  height = 380,
  nickname = 'Zopa',
  className = '',
  interactive = true,
  onModelLoaded,
  onInteract,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [fallback2D, setFallback2D] = useState<boolean>(() => !isWebGLSupported());
  const [loadingModel, setLoadingModel] = useState<boolean>(true);
  const [availableClips, setAvailableClips] = useState<string[]>([]);

  const desiredClipRef = useRef<{
    modelId: ZopaMascotModelId;
    action?: ZopaMascotClipAction;
    expression?: string;
  }>({ modelId, action, expression });
  desiredClipRef.current = { modelId, action, expression };

  const reducedMotionRef = useRef(reducedMotion);
  reducedMotionRef.current = reducedMotion;

  const onLoadedRef = useRef(onModelLoaded);
  useEffect(() => {
    onLoadedRef.current = onModelLoaded;
  }, [onModelLoaded]);

  const onInteractRef = useRef(onInteract);
  useEffect(() => {
    onInteractRef.current = onInteract;
  }, [onInteract]);

  const mixerApiRef = useRef<{
    playClip: (clipName: string, once?: boolean) => void;
    clips: string[];
  } | null>(null);

  useEffect(() => {
    const api = mixerApiRef.current;
    if (!api || api.clips.length === 0) return;
    const clipName = resolveDesiredClipName(modelId, action, expression, api.clips);
    if (clipName) {
      api.playClip(clipName, false);
    }
  }, [modelId, action, expression]);

  useEffect(() => {
    const host = containerRef.current;
    if (!host || fallback2D) return;

    let disposed = false;
    let rafId = 0;
    let isVisible = true;
    let isTabVisible = typeof document === 'undefined' ? true : document.visibilityState !== 'hidden';
    let resizeObserver: ResizeObserver | null = null;
    let intersectionObserver: IntersectionObserver | null = null;
    let rendererRef: import('three').WebGLRenderer | null = null;
    let sceneRef: import('three').Scene | null = null;
    let mixerRef: import('three').AnimationMixer | null = null;
    let pointerCleanup: (() => void) | null = null;
    let visibilityCleanup: (() => void) | null = null;

    setLoadingModel(true);
    setAvailableClips([]);
    mixerApiRef.current = null;

    const boot = async () => {
      try {
        const [THREE, { GLTFLoader }] = await Promise.all([
          import('three'),
          import('three/examples/jsm/loaders/GLTFLoader.js'),
        ]);
        if (disposed || !containerRef.current) return;

        const theme = STUDIO_BACKDROPS[roomTheme] || STUDIO_BACKDROPS.aurora_lagoon;
        const w = Math.max(120, host.clientWidth || (compact ? 110 : 480));
        const h = Math.max(100, host.clientHeight || height);

        const renderer = new THREE.WebGLRenderer({
          antialias: !compact,
          alpha: true,
          powerPreference: 'high-performance',
        });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, compact ? 1.5 : 2));
        renderer.setSize(w, h, false);
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.1;
        renderer.domElement.style.width = '100%';
        renderer.domElement.style.height = '100%';
        renderer.domElement.style.display = 'block';
        renderer.domElement.setAttribute('data-zopa-mascot-canvas', modelId);
        host.innerHTML = '';
        host.appendChild(renderer.domElement);
        rendererRef = renderer;

        const scene = new THREE.Scene();
        sceneRef = scene;

        const camera = new THREE.PerspectiveCamera(compact ? 36 : 38, w / h, 0.1, 100);
        camera.position.set(0, 1.35, compact ? 4.4 : 4.9);
        camera.lookAt(0, 0.9, 0);

        // Studio three-point lighting
        const hemi = new THREE.HemisphereLight(theme.hemiSky, theme.hemiGround, 1.35);
        const keyLight = new THREE.DirectionalLight(theme.keyHex, 2.1);
        keyLight.position.set(2.8, 4.6, 3.8);
        const fillLight = new THREE.DirectionalLight(0xe2e8f0, 0.75);
        fillLight.position.set(-3.2, 2.2, 2.4);
        const rimLight = new THREE.DirectionalLight(theme.rimHex, 1.45);
        rimLight.position.set(-2.4, 2.8, -3.4);
        scene.add(hemi, keyLight, fillLight, rimLight);

        // Subtle studio pedestal disc
        const pedestalGeo = new THREE.RingGeometry(0.95, 1.06, 48);
        const pedestalMat = new THREE.MeshBasicMaterial({
          color: theme.ringHex,
          transparent: true,
          opacity: 0.45,
          side: THREE.DoubleSide,
        });
        const pedestal = new THREE.Mesh(pedestalGeo, pedestalMat);
        pedestal.rotation.x = -Math.PI / 2;
        pedestal.position.y = 0.01;
        scene.add(pedestal);

        const loader = new GLTFLoader();
        const gltf = await loader.loadAsync(MODEL_PATHS[modelId]);
        if (disposed) return;

        const modelRoot = gltf.scene;
        // Normalize bounding box to consistent studio framing
        const box = new THREE.Box3().setFromObject(modelRoot);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);
        const maxDim = Math.max(size.x, size.y, size.z, 0.01);
        const targetHeight = modelId === 'aqua_chibi' || modelId === 'chibi_dragon' ? 2.0 : 1.9;
        const scale = targetHeight / maxDim;
        modelRoot.scale.setScalar(scale);

        modelRoot.updateMatrixWorld(true);
        const scaledBox = new THREE.Box3().setFromObject(modelRoot);
        const scaledCenter = new THREE.Vector3();
        scaledBox.getCenter(scaledCenter);
        modelRoot.position.x -= scaledCenter.x;
        modelRoot.position.z -= scaledCenter.z;
        modelRoot.position.y -= scaledBox.min.y;

        const pivot = new THREE.Group();
        pivot.add(modelRoot);
        pivot.rotation.y = ANGLE_RADIANS[cameraAngle] ?? -0.45;
        scene.add(pivot);

        const mixer = new THREE.AnimationMixer(modelRoot);
        mixerRef = mixer;

        const clips = (gltf.animations || []).map((c) => c.name).filter(Boolean);
        const actionsByName = new Map<string, import('three').AnimationAction>();
        for (const clip of gltf.animations || []) {
          if (clip.name) {
            actionsByName.set(clip.name, mixer.clipAction(clip));
          }
        }

        let activeAction: import('three').AnimationAction | null = null;
        const playClip = (clipName: string, once = false) => {
          const next = actionsByName.get(clipName);
          if (!next) return;
          if (activeAction === next && !once) return;
          const prev = activeAction;
          activeAction = next;
          next.reset();
          if (once) {
            next.setLoop(THREE.LoopOnce, 1);
            next.clampWhenFinished = true;
          } else {
            next.setLoop(THREE.LoopRepeat, Infinity);
            next.clampWhenFinished = false;
          }
          next.fadeIn(0.28).play();
          if (prev && prev !== next) {
            prev.fadeOut(0.28);
          }
        };

        mixerApiRef.current = { playClip, clips };
        setAvailableClips(clips);
        onLoadedRef.current?.(clips);

        const initialClip = resolveDesiredClipName(
          desiredClipRef.current.modelId,
          desiredClipRef.current.action,
          desiredClipRef.current.expression,
          clips
        );
        if (initialClip) playClip(initialClip, false);

        // Pointer drag-to-orbit & tap reaction
        let dragging = false;
        let moved = false;
        let lastX = 0;
        let targetRotY = pivot.rotation.y;

        const onPointerDown = (e: PointerEvent) => {
          if (!interactive) return;
          dragging = true;
          moved = false;
          lastX = e.clientX;
        };
        const onPointerMove = (e: PointerEvent) => {
          if (!dragging) return;
          const dx = e.clientX - lastX;
          if (Math.abs(dx) > 2) moved = true;
          lastX = e.clientX;
          targetRotY += dx * 0.012;
        };
        const onPointerUp = () => {
          if (!dragging) return;
          dragging = false;
          if (!moved && interactive) {
            const tapClip = resolveDesiredClipName(modelId, 'Wave', 'happy', clips);
            if (tapClip) playClip(tapClip, false);
            onInteractRef.current?.();
          }
        };

        const domEl = renderer.domElement;
        domEl.addEventListener('pointerdown', onPointerDown);
        window.addEventListener('pointermove', onPointerMove);
        window.addEventListener('pointerup', onPointerUp);
        pointerCleanup = () => {
          domEl.removeEventListener('pointerdown', onPointerDown);
          window.removeEventListener('pointermove', onPointerMove);
          window.removeEventListener('pointerup', onPointerUp);
        };

        resizeObserver = new ResizeObserver(() => {
          if (disposed || !rendererRef || !host) return;
          const nw = Math.max(100, host.clientWidth || w);
          const nh = Math.max(90, host.clientHeight || h);
          camera.aspect = nw / nh;
          camera.updateProjectionMatrix();
          rendererRef.setSize(nw, nh, false);
        });
        resizeObserver.observe(host);

        if (typeof IntersectionObserver !== 'undefined') {
          intersectionObserver = new IntersectionObserver(
            (entries) => {
              isVisible = Boolean(entries[0]?.isIntersecting);
            },
            { threshold: 0.05 }
          );
          intersectionObserver.observe(host);
        }

        const onVisChange = () => {
          isTabVisible = document.visibilityState !== 'hidden';
        };
        document.addEventListener('visibilitychange', onVisChange);
        visibilityCleanup = () => document.removeEventListener('visibilitychange', onVisChange);

        setLoadingModel(false);
        const clock = new THREE.Clock();

        const animate = () => {
          if (disposed) return;
          rafId = window.requestAnimationFrame(animate);
          const dt = Math.min(clock.getDelta(), 0.08);
          if (!isVisible || !isTabVisible) return;

          if (!reducedMotionRef.current) {
            mixer.update(dt);
            if (!dragging && cameraAngle === 'three_quarter') {
              targetRotY += dt * 0.14;
            }
          } else {
            mixer.update(0);
          }
          pivot.rotation.y += (targetRotY - pivot.rotation.y) * Math.min(1, dt * 8);
          renderer.render(scene, camera);
        };
        animate();
      } catch {
        if (!disposed) {
          setFallback2D(true);
          setLoadingModel(false);
        }
      }
    };

    void boot();

    return () => {
      disposed = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      pointerCleanup?.();
      visibilityCleanup?.();
      resizeObserver?.disconnect();
      intersectionObserver?.disconnect();
      if (mixerRef) {
        mixerRef.stopAllAction();
      }
      if (sceneRef) {
        sceneRef.traverse((obj) => {
          const mesh = obj as import('three').Mesh;
          if (mesh.geometry) mesh.geometry.dispose();
          const mats = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [];
          for (const m of mats) {
            for (const val of Object.values(m)) {
              if (val && typeof (val as { dispose?: () => void }).dispose === 'function') {
                (val as { dispose: () => void }).dispose();
              }
            }
            m.dispose();
          }
        });
      }
      if (rendererRef) {
        rendererRef.dispose();
        rendererRef.domElement.remove();
      }
      mixerApiRef.current = null;
    };
  }, [modelId, cameraAngle, roomTheme, compact, height, fallback2D, interactive]);

  const theme = STUDIO_BACKDROPS[roomTheme] || STUDIO_BACKDROPS.aurora_lagoon;

  if (fallback2D) {
    return (
      <div
        className={`relative flex items-center justify-center overflow-hidden rounded-2xl bg-gradient-to-br ${theme.bg} p-3 ${className}`}
        style={compact ? undefined : { height }}
        data-zopa-mascot-mode="2d-fallback"
      >
        <img
          src="/assets/brand/zopa-official-cutout.png"
          alt={`Linh vật ${nickname}`}
          className={compact ? 'h-full w-full object-contain drop-shadow-md' : 'h-52 w-52 object-contain drop-shadow-2xl'}
        />
      </div>
    );
  }

  return (
    <div
      className={`relative overflow-hidden rounded-2xl bg-gradient-to-br ${theme.bg} ${className}`}
      style={compact ? undefined : { height }}
      data-zopa-mascot-mode="3d-glb"
      data-zopa-mascot-model={modelId}
    >
      <div
        ref={containerRef}
        className="h-full w-full cursor-grab active:cursor-grabbing"
        aria-label={`Mô hình 3D ${nickname} (${modelId})`}
      />
      {loadingModel && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-2 bg-slate-950/40 text-xs font-bold text-slate-200">
          <Sparkles className="h-5 w-5 animate-spin text-teal-300" />
          {!compact && <span>Đang tải studio 3D {nickname}...</span>}
        </div>
      )}
      {!compact && !loadingModel && availableClips.length > 0 && (
        <span className="pointer-events-none absolute bottom-3 left-3 rounded-full border border-white/15 bg-slate-950/60 px-2.5 py-1 font-mono text-[10px] font-semibold text-slate-200">
          CC0 3D · Kéo xoay hoặc chạm tương tác
        </span>
      )}
    </div>
  );
};

export default ZopaMascot3D;
