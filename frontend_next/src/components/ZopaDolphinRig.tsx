import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  createZopaDolphinRig3D,
  normalizeZopaAccessoryId,
  type Zopa3DPoseExpression,
  type ZopaRig3DInstance,
} from '../lib/zopa3dModel';
import type {
  ZopaAccessoryId,
  ZopaExpressionState,
  ZopaIntensity,
  ZopaRoomThemeId,
} from '../lib/zopaBus';

export type ZopaRigExpression =
  | ZopaExpressionState
  | 'sleepy'
  | 'petted'
  | 'waving'
  | 'proud'
  | 'shy';

export interface ZopaDolphinRigProps {
  expression?: ZopaRigExpression;
  accessory?: ZopaAccessoryId | string;
  size?: number;
  reducedMotion?: boolean;
  trackCursor?: boolean;
  forceHeadphones?: boolean;
  showBookProp?: boolean;
  intensity?: ZopaIntensity;
  facing?: number; // -1 (left) .. 1 (right), smoothly interpolated in true 3D yaw
  swimSpeed?: number; // 0.3 .. 2.5 multiplier when swimming/turning
  roomTheme?: ZopaRoomThemeId;
  lookTarget?: { x: number; y: number } | null; // normalized -1..1 gaze target
  orbitYaw?: number; // optional manual 360 orbit yaw (radians)
  orbitPitch?: number; // optional manual orbit pitch (radians)
  autoRotate360?: boolean; // optional smooth 360° turntable rotation
  className?: string;
  onBubbleClick?: () => void;
}

const LOGICAL_W = 220;
const LOGICAL_H = 200;

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

function getRoomRimColor(theme: ZopaRoomThemeId | undefined): number {
  switch (theme) {
    case 'aurora_lagoon':
      return 0x6ef4ff;
    case 'starlight_cove':
      return 0x93c5fd;
    case 'coral_library':
    default:
      return 0x38ddf0;
  }
}

/**
 * Explicit static 2D fallback used ONLY when WebGLRenderingContext creation fails.
 */
function drawWebGLUnavailableFallback(
  canvas: HTMLCanvasElement,
  cssW: number,
  cssH: number,
  expression: ZopaRigExpression
): void {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const dpr = typeof window !== 'undefined' ? Math.min(2, window.devicePixelRatio || 1) : 1;
  canvas.width = Math.max(1, Math.round(cssW * dpr));
  canvas.height = Math.max(1, Math.round(cssH * dpr));
  ctx.setTransform(canvas.width / LOGICAL_W, 0, 0, canvas.height / LOGICAL_H, 0, 0);
  ctx.clearRect(0, 0, LOGICAL_W, LOGICAL_H);

  const grad = ctx.createRadialGradient(118, 86, 12, 110, 100, 74);
  grad.addColorStop(0, '#A6F8FF');
  grad.addColorStop(0.55, '#38DDF0');
  grad.addColorStop(1, '#199CB8');
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.ellipse(110, 102, 62, 38, -0.1, 0, Math.PI * 2);
  ctx.fill();

  // Snout + tail silhouette
  ctx.beginPath();
  ctx.ellipse(166, 108, 20, 11, 0.1, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(52, 104);
  ctx.lineTo(24, 82);
  ctx.lineTo(36, 104);
  ctx.lineTo(24, 126);
  ctx.closePath();
  ctx.fill();

  // Eye
  ctx.fillStyle = '#0F172A';
  ctx.beginPath();
  if (expression === 'sleeping' || expression === 'sleepy') {
    ctx.lineWidth = 3;
    ctx.strokeStyle = '#0F172A';
    ctx.arc(138, 94, 7, 0.15 * Math.PI, 0.85 * Math.PI);
    ctx.stroke();
  } else {
    ctx.arc(138, 92, 6.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.beginPath();
    ctx.arc(140, 90, 2.2, 0, Math.PI * 2);
    ctx.fill();
  }
}

export const ZopaDolphinRig: React.FC<ZopaDolphinRigProps> = ({
  expression = 'idle',
  accessory = 'none',
  size = 132,
  reducedMotion = false,
  trackCursor = true,
  forceHeadphones = false,
  showBookProp = false,
  intensity = 'normal',
  facing = 1,
  swimSpeed = 1,
  roomTheme = 'coral_library',
  lookTarget = null,
  orbitYaw = 0,
  orbitPitch = 0,
  autoRotate360 = false,
  className = '',
  onBubbleClick,
}) => {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [webglActive, setWebglActive] = useState<boolean>(true);

  // Hidden DOM telemetry span refs (zero React re-renders per frame)
  const bodyTeleRef = useRef<HTMLSpanElement | null>(null);
  const tailTeleRef = useRef<HTMLSpanElement | null>(null);
  const flipperLeftTeleRef = useRef<HTMLSpanElement | null>(null);
  const flipperRightTeleRef = useRef<HTMLSpanElement | null>(null);
  const eyesTeleRef = useRef<HTMLSpanElement | null>(null);

  const propsRef = useRef({
    expression,
    accessory,
    size,
    reducedMotion,
    trackCursor,
    forceHeadphones,
    showBookProp,
    intensity,
    facing,
    swimSpeed,
    roomTheme,
    lookTarget,
    orbitYaw,
    orbitPitch,
    autoRotate360,
  });
  propsRef.current = {
    expression,
    accessory,
    size,
    reducedMotion,
    trackCursor,
    forceHeadphones,
    showBookProp,
    intensity,
    facing,
    swimSpeed,
    roomTheme,
    lookTarget,
    orbitYaw,
    orbitPitch,
    autoRotate360,
  };

  const animRef = useRef({
    elapsed: 0,
    yawAngle: facing >= 0 ? -0.34 : Math.PI + 0.34,
    autoOrbitAngle: 0,
    currentSpeed: clamp(swimSpeed, 0.3, 2.5),
    cursorGaze: { x: 0, y: 0 },
    targetGaze: { x: 0, y: 0 },
    nextBlinkAt: 3.1,
    blinkTimer: 0,
    isBlinking: false,
    blinkAmount: 0,
  });

  const isIntersectingRef = useRef(true);
  const renderOnceRef = useRef<(dt: number) => void>(() => {});
  const rig3dRef = useRef<ZopaRig3DInstance | null>(null);
  const rimLightRef = useRef<THREE.DirectionalLight | null>(null);

  // Cursor gaze tracking
  useEffect(() => {
    if (!trackCursor || reducedMotion || lookTarget) {
      animRef.current.targetGaze = { x: 0, y: 0 };
      return;
    }

    const onPointerMove = (e: PointerEvent) => {
      const el = rootRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.46;
      const dx = e.clientX - cx;
      const dy = e.clientY - cy;
      const dist = Math.hypot(dx, dy) || 1;
      const factor = Math.min(1, dist / 240);
      animRef.current.targetGaze = {
        x: (dx / dist) * factor,
        y: (dy / dist) * factor,
      };
    };

    window.addEventListener('pointermove', onPointerMove, { passive: true });
    return () => window.removeEventListener('pointermove', onPointerMove);
  }, [trackCursor, reducedMotion, lookTarget]);

  // Initialize Three.js WebGLRenderer + Volumetric 9-Bone Rig once per mount
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        alpha: true,
        preserveDrawingBuffer: true,
        powerPreference: 'high-performance',
      });
      renderer.setClearColor(0x000000, 0);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.08;
      setWebglActive(true);
    } catch {
      setWebglActive(false);
      const cssH = Math.round((propsRef.current.size * LOGICAL_H) / LOGICAL_W);
      drawWebGLUnavailableFallback(canvas, propsRef.current.size, cssH, propsRef.current.expression);
      return;
    }

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, LOGICAL_W / LOGICAL_H, 0.1, 25);
    camera.position.set(0, 0.14, 4.05);
    camera.lookAt(0, 0.02, 0);

    // Three-point + aquatic caustic lighting
    const hemiLight = new THREE.HemisphereLight(0xe0f9ff, 0x0b4a6f, 1.55);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfffef7, 1.85);
    keyLight.position.set(2.4, 3.2, 3.4);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(getRoomRimColor(propsRef.current.roomTheme), 1.35);
    rimLight.position.set(-2.6, 1.8, -2.2);
    scene.add(rimLight);
    rimLightRef.current = rimLight;

    const fillLight = new THREE.DirectionalLight(0xa5f3fc, 0.72);
    fillLight.position.set(0.2, -2.4, 2.5);
    scene.add(fillLight);

    const rig = createZopaDolphinRig3D();
    rig.setAccessory(
      normalizeZopaAccessoryId(propsRef.current.accessory),
      propsRef.current.forceHeadphones,
      propsRef.current.showBookProp || propsRef.current.expression === 'reading'
    );
    scene.add(rig.rootGroup);
    rig3dRef.current = rig;

    const renderFrame = (dt: number) => {
      if (!renderer) return;
      const p = propsRef.current;
      const st = animRef.current;

      const cssW = Math.max(24, p.size);
      const cssH = Math.max(22, Math.round((cssW * LOGICAL_H) / LOGICAL_W));
      const dpr = typeof window !== 'undefined' ? Math.min(2, window.devicePixelRatio || 1) : 1;
      const pxW = Math.round(cssW * dpr);
      const pxH = Math.round(cssH * dpr);
      if (canvas.width !== pxW || canvas.height !== pxH) {
        renderer.setPixelRatio(dpr);
        renderer.setSize(cssW, cssH, false);
        camera.aspect = cssW / cssH;
        camera.updateProjectionMatrix();
      }

      if (rimLightRef.current) {
        rimLightRef.current.color.setHex(getRoomRimColor(p.roomTheme));
      }

      // True 3D facing yaw (facing=1 -> 3/4 right view -0.34 rad; facing=-1 -> 3/4 left view PI+0.34 rad)
      const f = clamp(p.facing ?? 1, -1, 1);
      const targetYaw = f >= 0 ? -0.34 + (1 - f) * 0.45 : Math.PI + 0.34 - (1 + f) * 0.45;
      const targetSpeed = clamp(p.swimSpeed ?? 1, 0.3, 2.5);

      if (p.reducedMotion) {
        st.yawAngle = targetYaw;
        st.currentSpeed = targetSpeed;
        st.blinkAmount = p.expression === 'blinking' ? 1 : 0;
        if (!p.autoRotate360) st.autoOrbitAngle = 0;
      } else {
        st.elapsed += dt;
        const yawDiff = targetYaw - st.yawAngle;
        st.yawAngle += yawDiff * (1 - Math.exp(-dt * 6.8));
        st.currentSpeed += (targetSpeed - st.currentSpeed) * (1 - Math.exp(-dt * 5.2));
        if (p.autoRotate360) {
          st.autoOrbitAngle += dt * 0.85;
        } else {
          st.autoOrbitAngle *= Math.exp(-dt * 6);
        }

        st.blinkTimer += dt;
        if (!st.isBlinking && st.blinkTimer >= st.nextBlinkAt) {
          st.isBlinking = true;
          st.blinkTimer = 0;
        }
        if (st.isBlinking) {
          const blinkDur = 0.17;
          if (st.blinkTimer < blinkDur) {
            st.blinkAmount = Math.sin((st.blinkTimer / blinkDur) * Math.PI);
          } else {
            st.isBlinking = false;
            st.blinkTimer = 0;
            st.blinkAmount = 0;
            st.nextBlinkAt = 3.1 + Math.random() * 1.5;
          }
        } else {
          st.blinkAmount = p.expression === 'blinking' ? 1 : 0;
        }
      }

      let desiredGazeX = st.targetGaze.x;
      let desiredGazeY = st.targetGaze.y;
      if (p.lookTarget) {
        desiredGazeX = clamp(p.lookTarget.x, -1, 1);
        desiredGazeY = clamp(p.lookTarget.y, -1, 1);
      } else if (p.expression === 'thinking') {
        desiredGazeX = 0.65;
        desiredGazeY = -0.65;
      } else if (p.expression === 'confused') {
        desiredGazeX = -0.55;
        desiredGazeY = -0.4;
      } else if (p.expression === 'reading') {
        desiredGazeX = 0.35;
        desiredGazeY = 0.62;
      }

      const gazeK = p.reducedMotion ? 1 : 1 - Math.exp(-dt * 10);
      st.cursorGaze.x += (desiredGazeX - st.cursorGaze.x) * gazeK;
      st.cursorGaze.y += (desiredGazeY - st.cursorGaze.y) * gazeK;

      rig.setAccessory(
        normalizeZopaAccessoryId(p.accessory),
        p.forceHeadphones,
        p.showBookProp || p.expression === 'reading'
      );

      rig.updateAnimation({
        timeSec: st.elapsed,
        expression: p.expression as Zopa3DPoseExpression,
        intensity: p.intensity,
        swimSpeed: st.currentSpeed,
        blinkAmount: st.blinkAmount,
        gazeX: st.cursorGaze.x,
        gazeY: st.cursorGaze.y,
        reducedMotion: p.reducedMotion,
      });

      // True 3D rotation + gentle turn banking (NO 2D scaleX flattening!)
      const turnRate = clamp(targetYaw - st.yawAngle, -1.2, 1.2);
      rig.rootGroup.rotation.y = st.yawAngle + (p.orbitYaw ?? 0) + st.autoOrbitAngle;
      rig.rootGroup.rotation.x = (p.orbitPitch ?? 0) + turnRate * 0.12;
      rig.rootGroup.position.y = p.reducedMotion ? 0 : Math.sin(st.elapsed * 1.65) * 0.045;

      // Sync hidden DOM telemetry markers cleanly
      if (bodyTeleRef.current) {
        bodyTeleRef.current.style.transform = `translate3d(${(rig.rootGroup.position.x * 20).toFixed(2)}px, ${(rig.rootGroup.position.y * 40).toFixed(2)}px, 0) rotateY(${(rig.rootGroup.rotation.y * 57.3).toFixed(1)}deg)`;
      }
      if (tailTeleRef.current) {
        tailTeleRef.current.style.transform = `rotate(${(rig.bones.tailFluke.rotation.y * 57.3).toFixed(2)}deg)`;
      }
      if (flipperLeftTeleRef.current) {
        flipperLeftTeleRef.current.style.transform = `rotate(${(rig.bones.flipperL.rotation.x * 57.3).toFixed(2)}deg)`;
      }
      if (flipperRightTeleRef.current) {
        flipperRightTeleRef.current.style.transform = `rotate(${(rig.bones.flipperR.rotation.x * 57.3).toFixed(2)}deg)`;
      }
      if (eyesTeleRef.current) {
        eyesTeleRef.current.style.transform = `translate(${(st.cursorGaze.x * 3.2).toFixed(2)}px, ${(st.cursorGaze.y * 2.4).toFixed(2)}px) scaleY(${(1 - st.blinkAmount * 0.85).toFixed(3)})`;
      }

      renderer.render(scene, camera);
    };

    renderOnceRef.current = renderFrame;
    renderFrame(0.016);

    return () => {
      rig3dRef.current = null;
      rimLightRef.current = null;
      rig.dispose();
      renderer?.dispose();
    };
  }, []);

  // Re-render immediately when props change (important when reducedMotion freezes loop)
  useEffect(() => {
    if (!webglActive) {
      const canvas = canvasRef.current;
      if (canvas) {
        const cssH = Math.round((size * LOGICAL_H) / LOGICAL_W);
        drawWebGLUnavailableFallback(canvas, size, cssH, expression);
      }
      return;
    }
    renderOnceRef.current(0.016);
  }, [
    webglActive,
    expression,
    accessory,
    size,
    reducedMotion,
    forceHeadphones,
    showBookProp,
    intensity,
    facing,
    swimSpeed,
    roomTheme,
    lookTarget,
    orbitYaw,
    orbitPitch,
    autoRotate360,
  ]);

  // Animation loop with IntersectionObserver + document.hidden + reducedMotion pause
  useEffect(() => {
    if (!webglActive) return;
    const rootEl = rootRef.current;
    let rafId = 0;
    let lastMs = performance.now();

    const shouldRun = () =>
      !propsRef.current.reducedMotion &&
      !(typeof document !== 'undefined' && document.hidden) &&
      isIntersectingRef.current;

    const tick = (nowMs: number) => {
      if (!shouldRun()) {
        rafId = 0;
        return;
      }
      const dt = Math.min(0.05, Math.max(0.001, (nowMs - lastMs) / 1000));
      lastMs = nowMs;
      renderOnceRef.current(dt);
      rafId = window.requestAnimationFrame(tick);
    };

    const startIfReady = () => {
      if (rafId || !shouldRun()) return;
      lastMs = performance.now();
      rafId = window.requestAnimationFrame(tick);
    };

    const stopLoop = () => {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
      }
    };

    let observer: IntersectionObserver | null = null;
    if (rootEl && typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(
        (entries) => {
          const visible = entries.some((e) => e.isIntersecting);
          isIntersectingRef.current = visible;
          if (visible) startIfReady();
          else stopLoop();
        },
        { threshold: 0.02 }
      );
      observer.observe(rootEl);
    }

    const onVisChange = () => {
      if (document.hidden) stopLoop();
      else startIfReady();
    };
    document.addEventListener('visibilitychange', onVisChange);

    startIfReady();

    return () => {
      stopLoop();
      document.removeEventListener('visibilitychange', onVisChange);
      if (observer) observer.disconnect();
    };
  }, [reducedMotion, webglActive]);

  const cssHeight = Math.round((size * LOGICAL_H) / LOGICAL_W);

  return (
    <div
      ref={rootRef}
      role="img"
      data-zopa-expression={expression}
      data-zopa-rig="threejs-webgl-3d"
      aria-label={`Zopa Dolphin 3D (${expression})`}
      style={{ width: `${size}px`, height: `${cssHeight}px` }}
      className={`relative inline-block shrink-0 select-none ${className}`}
    >
      <canvas
        ref={canvasRef}
        data-zopa-canvas="true"
        data-zopa-webgl={webglActive ? 'true' : 'false'}
        style={{ width: `${size}px`, height: `${cssHeight}px` }}
        className="block h-full w-full"
      />

      {onBubbleClick && (
        <button
          type="button"
          data-zopa-action="rig-bubble"
          aria-label="Chạm bong bóng của Zopa"
          onClick={(e) => {
            e.stopPropagation();
            onBubbleClick();
          }}
          style={{
            left: '6%',
            top: '14%',
            width: '20%',
            height: '24%',
          }}
          className="absolute z-10 cursor-pointer rounded-full bg-transparent focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
        />
      )}

      {/* Hidden telemetry markers synchronized with real 3D bone transforms */}
      <div aria-hidden="true" className="sr-only">
        <span ref={bodyTeleRef} data-zopa-part="body" />
        <span ref={tailTeleRef} data-zopa-part="tail" />
        <span ref={flipperLeftTeleRef} data-zopa-part="flipper-left" />
        <span ref={flipperRightTeleRef} data-zopa-part="flipper-right" />
        <span ref={eyesTeleRef} data-zopa-part="eyes" />
      </div>
    </div>
  );
};

export default ZopaDolphinRig;
