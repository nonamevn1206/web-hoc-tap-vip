import React, { useEffect, useMemo, useRef, useState } from 'react';
import type { ZopaMascotClipAction } from './ZopaMascot3D';

export interface ZolaLivingVectorProps {
  action?: ZopaMascotClipAction;
  expression?: string;
  accessory?: string;
  flipFacing?: 'center' | 'left' | 'right';
  compact?: boolean;
  size?: number;
  reducedMotion?: boolean;
  interactive?: boolean;
  strictExam?: boolean;
  scanReading?: boolean;
  nickname?: string;
  className?: string;
  onInteract?: () => void;
}

interface BurstHeart {
  id: number;
  dx: number;
  dy: number;
}

interface SpringState {
  value: number;
  velocity: number;
}

type CelStripId = 'idle' | 'blink' | 'dance' | 'wave' | 'read' | 'listen' | 'playball' | 'sleep';

interface StripMeta {
  src: string;
  cols: number;
  rows: number;
  frames: number;
  fps: number;
}

const FRAME_SIZE = 320;
const CROSS_DISSOLVE_SEC = 0.18;

const CEL_STRIP_META: Record<CelStripId, StripMeta> = {
  idle: { src: '/assets/zola/cel/zola_cel_idle.webp', cols: 6, rows: 4, frames: 24, fps: 12 },
  blink: { src: '/assets/zola/cel/zola_cel_blink.webp', cols: 6, rows: 2, frames: 12, fps: 26 },
  dance: { src: '/assets/zola/cel/zola_cel_dance.webp', cols: 6, rows: 4, frames: 24, fps: 22 },
  wave: { src: '/assets/zola/cel/zola_cel_wave.webp', cols: 6, rows: 4, frames: 24, fps: 18 },
  read: { src: '/assets/zola/cel/zola_cel_read.webp', cols: 6, rows: 4, frames: 24, fps: 13 },
  listen: { src: '/assets/zola/cel/zola_cel_listen.webp', cols: 6, rows: 4, frames: 24, fps: 18 },
  playball: { src: '/assets/zola/cel/zola_cel_playball.webp', cols: 6, rows: 4, frames: 24, fps: 20 },
  sleep: { src: '/assets/zola/cel/zola_cel_sleep.webp', cols: 6, rows: 4, frames: 24, fps: 9 },
};

const ALL_STRIPS: CelStripId[] = ['idle', 'blink', 'dance', 'wave', 'read', 'listen', 'playball', 'sleep'];

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function springStep(state: SpringState, target: number, stiffness: number, damping: number, dt: number): number {
  const force = (target - state.value) * stiffness;
  state.velocity += force * dt;
  state.velocity *= Math.exp(-damping * dt);
  state.value += state.velocity * dt;
  return state.value;
}

function easeOutCubic(t: number): number {
  const u = clamp(t, 0, 1);
  return 1 - Math.pow(1 - u, 3);
}

export const ZolaLivingVector: React.FC<ZolaLivingVectorProps> = ({
  action = 'Idle',
  expression = 'idle',
  accessory = 'aurora_scarf',
  flipFacing = 'center',
  compact = false,
  size,
  reducedMotion = false,
  interactive = true,
  strictExam = false,
  scanReading = false,
  nickname = 'ZOLA',
  className = '',
  onInteract,
}) => {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const rigRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const shadowRef = useRef<HTMLDivElement | null>(null);
  const zzzRef = useRef<HTMLDivElement | null>(null);

  const imageCacheRef = useRef<Partial<Record<CelStripId, HTMLImageElement>>>({});
  const currentDrawRef = useRef<{ strip: CelStripId; frame: number }>({ strip: 'idle', frame: 0 });
  const prevRenderedStripRef = useRef<CelStripId | null>(null);
  const transitionRef = useRef<{ fromStrip: CelStripId; fromFrame: number; elapsed: number } | null>(null);
  const lastPaintedKeyRef = useRef('');

  const [petBurstCount, setPetBurstCount] = useState(0);
  const [petHearts, setPetHearts] = useState<BurstHeart[]>([]);
  const [isVisible, setIsVisible] = useState(true);
  const [loadedTick, setLoadedTick] = useState(0);

  const targetLookRef = useRef({ x: 0, y: 0 });
  const lookXSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const lookYSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const squashSpringRef = useRef<SpringState>({ value: 1, velocity: 0 });
  const hopSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const petMoodUntilRef = useRef(0);

  const exprLower = (expression || 'idle').toLowerCase();
  const isSleeping = !strictExam && (action === 'Sleep' || exprLower === 'sleeping' || exprLower === 'app_background');
  const isReading = !strictExam && (action === 'Read' || exprLower === 'reading' || scanReading);
  const isStarMood = !strictExam && (exprLower === 'leveling_up' || exprLower === 'streak_earned');
  const isCelebrating =
    !strictExam &&
    (action === 'Dance' ||
      action === 'Jump' ||
      exprLower === 'celebrating' ||
      exprLower === 'lesson_complete' ||
      exprLower === 'correct' ||
      isStarMood);
  const isWaving = !strictExam && (action === 'Wave' || exprLower === 'greeting' || exprLower === 'onboarding' || exprLower === 'proud');
  const isPlayBall = !strictExam && (action === 'PlayBall' || exprLower === 'playing');
  const isListening = !strictExam && exprLower === 'listening';
  const isSpeaking = !strictExam && (exprLower === 'speaking' || exprLower === 'speaking_started');

  const activeStrip: CelStripId = useMemo(() => {
    if (strictExam) return 'idle';
    if (petBurstCount > 0) return petBurstCount % 2 === 1 ? 'dance' : 'wave';
    if (isSleeping) return 'sleep';
    if (isPlayBall) return 'playball';
    if (isListening) return 'listen';
    if (isReading) return 'read';
    if (isCelebrating) return 'dance';
    if (isSpeaking || isWaving || exprLower === 'happy' || exprLower === 'excited' || exprLower === 'encouraging') return 'wave';
    return 'idle';
  }, [
    strictExam,
    petBurstCount,
    isSleeping,
    isPlayBall,
    isListening,
    isReading,
    isCelebrating,
    isSpeaking,
    isWaving,
    exprLower,
  ]);

  // Preload active cel grid + blink + remaining strips cleanly in background
  useEffect(() => {
    if (typeof Image === 'undefined') return;
    let cancelled = false;
    const ensureStrip = (id: CelStripId) => {
      if (imageCacheRef.current[id]) return;
      const img = new Image();
      img.decoding = 'async';
      img.onload = () => {
        if (!cancelled) {
          setLoadedTick((n) => n + 1);
        }
      };
      img.src = CEL_STRIP_META[id].src;
      imageCacheRef.current[id] = img;
    };

    ensureStrip(activeStrip);
    ensureStrip('idle');
    ensureStrip('blink');
    const timer = window.setTimeout(() => {
      if (cancelled) return;
      for (const id of ALL_STRIPS) {
        ensureStrip(id);
      }
    }, 150);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [activeStrip]);

  // Helper to paint an exact 2D cel-grid cell onto the canvas at the given alpha
  const paintGridCell = (
    ctx: CanvasRenderingContext2D,
    canvas: HTMLCanvasElement,
    stripId: CelStripId,
    frameIdx: number,
    alpha: number
  ): CelStripId | null => {
    const chosen =
      imageCacheRef.current[stripId]?.complete && (imageCacheRef.current[stripId]?.naturalWidth ?? 0) > 0
        ? stripId
        : imageCacheRef.current.idle?.complete && (imageCacheRef.current.idle?.naturalWidth ?? 0) > 0
          ? 'idle'
          : null;
    if (!chosen) return null;
    const img = imageCacheRef.current[chosen]!;
    const meta = CEL_STRIP_META[chosen];
    const clampedFrame = ((Math.floor(frameIdx) % meta.frames) + meta.frames) % meta.frames;
    const frameW = Math.floor(img.naturalWidth / meta.cols) || FRAME_SIZE;
    const frameH = Math.floor(img.naturalHeight / meta.rows) || FRAME_SIZE;
    const col = clampedFrame % meta.cols;
    const row = Math.floor(clampedFrame / meta.cols);
    ctx.save();
    ctx.globalAlpha = clamp(alpha, 0, 1);
    ctx.drawImage(img, col * frameW, row * frameH, frameW, frameH, 0, 0, canvas.width, canvas.height);
    ctx.restore();
    return chosen;
  };

  // Paint frame immediately on initial load or when reducedMotion/strictExam applies
  const drawStripComposite = (stripId: CelStripId, frameIdx: number, force = false) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const trans = transitionRef.current;
    const transKey = trans ? `${trans.fromStrip}:${trans.fromFrame}:${Math.round(trans.elapsed * 60)}` : '';
    const paintKey = `${stripId}:${frameIdx}:${transKey}:${loadedTick}`;
    if (!force && lastPaintedKeyRef.current === paintKey) {
      return;
    }

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    let paintedStrip: CelStripId | null = null;
    if (trans && trans.elapsed < CROSS_DISSOLVE_SEC) {
      const t = easeOutCubic(trans.elapsed / CROSS_DISSOLVE_SEC);
      paintGridCell(ctx, canvas, trans.fromStrip, trans.fromFrame, 1 - t);
      paintedStrip = paintGridCell(ctx, canvas, stripId, frameIdx, t);
    } else {
      transitionRef.current = null;
      paintedStrip = paintGridCell(ctx, canvas, stripId, frameIdx, 1);
    }

    if (paintedStrip) {
      lastPaintedKeyRef.current = paintKey;
      currentDrawRef.current = { strip: paintedStrip, frame: frameIdx };
      if (wrapRef.current) {
        wrapRef.current.setAttribute('data-zola-cel', paintedStrip);
        wrapRef.current.setAttribute('data-zola-frame', String(frameIdx));
        wrapRef.current.setAttribute('data-zola-fps', String(CEL_STRIP_META[paintedStrip].fps));
      }
    }
  };

  // Trigger smooth 180ms cross-dissolve whenever activeStrip changes
  useEffect(() => {
    const prev = prevRenderedStripRef.current;
    if (prev && prev !== activeStrip && !reducedMotion && !strictExam) {
      transitionRef.current = {
        fromStrip: currentDrawRef.current.strip || prev,
        fromFrame: currentDrawRef.current.frame || 0,
        elapsed: 0,
      };
    }
    prevRenderedStripRef.current = activeStrip;
    drawStripComposite(activeStrip, 0, true);
  }, [activeStrip, loadedTick, reducedMotion, strictExam]);

  // Pause RAF when scrolled off-screen
  useEffect(() => {
    const el = wrapRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      (entries) => setIsVisible(Boolean(entries[0]?.isIntersecting)),
      { threshold: 0.05 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  // Gentle cursor / touch tracking (applies cleanly to unified character)
  useEffect(() => {
    if (reducedMotion || strictExam || isSleeping) {
      targetLookRef.current = { x: 0, y: 0 };
      return;
    }
    const onMove = (e: PointerEvent) => {
      const el = wrapRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.48;
      const dx = (e.clientX - cx) / Math.max(180, rect.width * 1.4);
      const dy = (e.clientY - cy) / Math.max(180, rect.height * 1.4);
      targetLookRef.current = {
        x: clamp(dx, -1, 1),
        y: clamp(dy, -1, 1),
      };
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [reducedMotion, strictExam, isSleeping]);

  // Main 60 FPS Continuous Phase Cel Playback + Organic Breathing + Spring Physics Loop
  useEffect(() => {
    if (reducedMotion || !isVisible || strictExam) {
      transitionRef.current = null;
      drawStripComposite(strictExam ? 'idle' : activeStrip, 0, true);
      if (rigRef.current) rigRef.current.style.transform = flipFacing === 'right' ? 'scaleX(-1)' : '';
      return;
    }

    let rafId = 0;
    let lastNow = performance.now();
    let elapsed = 0;
    let phase = 0;
    let blinkPhase = -1;
    let nextBlinkAt = 2.6 + Math.random() * 2.4;

    const frame = (now: number) => {
      rafId = requestAnimationFrame(frame);
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        lastNow = now;
        return;
      }

      const dt = Math.min(0.04, Math.max(0.001, (now - lastNow) / 1000));
      lastNow = now;
      elapsed += dt;

      if (petMoodUntilRef.current > 0 && now > petMoodUntilRef.current) {
        petMoodUntilRef.current = 0;
        setPetBurstCount(0);
      }

      if (transitionRef.current) {
        transitionRef.current.elapsed += dt;
        if (transitionRef.current.elapsed >= CROSS_DISSOLVE_SEC) {
          transitionRef.current = null;
        }
      }

      // Schedule natural 12-frame smooth blink while idling
      if (activeStrip === 'idle' && blinkPhase < 0 && elapsed >= nextBlinkAt) {
        blinkPhase = 0;
        nextBlinkAt = elapsed + 2.8 + Math.random() * 2.6;
      }

      let renderStrip: CelStripId = activeStrip;
      let renderFrame = 0;

      if (activeStrip === 'idle' && blinkPhase >= 0) {
        const blinkMeta = CEL_STRIP_META.blink;
        blinkPhase += dt * blinkMeta.fps;
        if (blinkPhase >= blinkMeta.frames) {
          blinkPhase = -1;
          renderStrip = 'idle';
          const idleMeta = CEL_STRIP_META.idle;
          phase = (phase + dt * idleMeta.fps) % idleMeta.frames;
          renderFrame = Math.floor(phase) % idleMeta.frames;
        } else {
          renderStrip = 'blink';
          renderFrame = Math.min(blinkMeta.frames - 1, Math.floor(blinkPhase));
        }
      } else {
        blinkPhase = -1;
        const meta = CEL_STRIP_META[activeStrip];
        const effectiveFps = activeStrip === 'wave' && isSpeaking ? 22 : meta.fps;
        phase = (phase + dt * effectiveFps) % meta.frames;
        renderFrame = Math.floor(phase) % meta.frames;
      }

      drawStripComposite(renderStrip, renderFrame, Boolean(transitionRef.current));

      // Unified 60 FPS continuous micro-breath + cursor spring + tap bounce
      let tx = targetLookRef.current.x;
      const ty = targetLookRef.current.y;
      if (flipFacing === 'left') tx = -0.35;
      else if (flipFacing === 'right') tx = 0.35;

      const lx = springStep(lookXSpringRef.current, clamp(tx, -1, 1), 150, 19, dt);
      const ly = springStep(lookYSpringRef.current, clamp(ty, -1, 1), 150, 19, dt);

      const curHop = springStep(hopSpringRef.current, 0, 260, 16, dt);
      const curSx = clamp(springStep(squashSpringRef.current, 1.0, 280, 17, dt), 0.9, 1.12);
      const curSy = 1 / curSx;

      const breathWave = Math.sin(elapsed * 2.4);
      const breathY = activeStrip === 'sleep' ? breathWave * 0.6 : -breathWave * 1.4;
      const breathScaleY = 1 + breathWave * 0.009;
      const totalY = curHop + breathY;

      const rotY = lx * 6.5;
      const rotX = -ly * 3.5;
      const tiltZ = lx * 2.2;
      const mirrorX = flipFacing === 'right' ? -1 : 1;

      if (rigRef.current) {
        rigRef.current.style.transform = `perspective(700px) translate3d(0, ${totalY.toFixed(2)}px, 0) rotateY(${rotY.toFixed(2)}deg) rotateX(${rotX.toFixed(2)}deg) rotateZ(${tiltZ.toFixed(2)}deg) scale(${(mirrorX * curSx).toFixed(4)}, ${(curSy * breathScaleY).toFixed(4)})`;
      }

      if (shadowRef.current) {
        const lift = clamp(-curHop / 26, -0.1, 1.0);
        const sScale = activeStrip === 'sleep' ? 1.24 : 1.0 - lift * 0.25;
        const sOpacity = activeStrip === 'sleep' ? 0.32 : 0.26 - lift * 0.1;
        shadowRef.current.style.transform = `translateX(-50%) scaleX(${sScale.toFixed(3)})`;
        shadowRef.current.style.opacity = `${clamp(sOpacity, 0.1, 0.35).toFixed(2)}`;
      }

      if (zzzRef.current && isSleeping) {
        const zp = (elapsed * 0.5) % 1;
        zzzRef.current.style.transform = `translate3d(${(zp * 10).toFixed(1)}px, ${(-zp * 18).toFixed(1)}px, 0)`;
        zzzRef.current.style.opacity = `${(1 - zp * 0.72).toFixed(2)}`;
      }
    };

    rafId = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(rafId);
  }, [activeStrip, reducedMotion, isVisible, strictExam, isSpeaking, isSleeping, flipFacing]);

  const handleTap = () => {
    if (!interactive || strictExam) return;
    squashSpringRef.current.value = 1.12;
    squashSpringRef.current.velocity = -1.9;
    hopSpringRef.current.velocity = -180;
    petMoodUntilRef.current = performance.now() + 1550;
    setPetBurstCount((c) => c + 1);
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setPetHearts((prev) => [
      ...prev.slice(-4),
      { id, dx: (Math.random() - 0.5) * 76, dy: -20 - Math.random() * 24 },
    ]);
    window.setTimeout(() => {
      setPetHearts((prev) => prev.filter((h) => h.id !== id));
    }, 950);
    onInteract?.();
  };

  return (
    <div
      ref={wrapRef}
      data-zola-cartoon="duolingo-living-vector"
      data-zola-cel={activeStrip}
      data-zola-action={action}
      data-zola-expression={expression}
      role="img"
      aria-label={`Linh vật ${nickname}`}
      onClick={handleTap}
      className={`relative inline-flex items-center justify-center select-none ${compact ? '' : 'w-full'} ${interactive && !strictExam ? 'cursor-pointer' : ''} ${className}`}
      style={size ? { width: size, height: size } : { maxWidth: 330, aspectRatio: '1 / 1' }}
    >
      {/* Dynamic Contact Ground Shadow */}
      <div
        ref={shadowRef}
        aria-hidden="true"
        className="pointer-events-none absolute bottom-[4.5%] left-1/2 h-[7%] w-[46%] rounded-full bg-emerald-950/35 blur-[4px] transition-opacity"
        style={{ transform: 'translateX(-50%)' }}
      />

      {/* Unified High-DPI 24-FPS Optical-Flow Cel Canvas (ZERO Detached Anatomy!) */}
      <div
        ref={rigRef}
        className="relative z-10 flex h-full w-full items-center justify-center will-change-transform"
        style={{ transformOrigin: '50% 88%' }}
      >
        <canvas
          ref={canvasRef}
          width={FRAME_SIZE}
          height={FRAME_SIZE}
          aria-hidden="true"
          className="pointer-events-none h-full w-full object-contain drop-shadow-[0_6px_14px_rgba(6,78,59,0.2)]"
        />
      </div>

      {/* Crisp Sticker Mood Overlays */}
      {isSleeping && (
        <div
          ref={zzzRef}
          aria-hidden="true"
          className="pointer-events-none absolute top-[18%] right-[16%] z-20 flex items-end gap-0.5 font-black text-sky-600 drop-shadow-[0_1.5px_0_#ffffff]"
        >
          <span className="text-lg leading-none">Z</span>
          <span className="mb-1.5 text-sm leading-none">z</span>
          <span className="mb-3 text-[11px] leading-none">z</span>
        </div>
      )}

      {isListening && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-[14%] right-[14%] z-20 flex gap-2 text-lg font-black text-emerald-600 drop-shadow-[0_1.5px_0_#ffffff]"
        >
          <span className="animate-bounce">♪</span>
          <span className="animate-pulse">♫</span>
        </div>
      )}

      {(isCelebrating || petBurstCount > 0 || isStarMood) && (
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-20">
          <span className="absolute top-[11%] left-[14%] text-base font-black text-amber-400 drop-shadow-[0_1px_1px_rgba(0,0,0,0.2)] animate-pulse">
            ★
          </span>
          <span className="absolute top-[10%] right-[14%] text-base font-black text-rose-400 drop-shadow-[0_1px_1px_rgba(0,0,0,0.2)] animate-bounce">
            ✦
          </span>
        </div>
      )}

      {/* Floating Hearts When Touched / Petted */}
      {petHearts.map((h) => (
        <span
          key={h.id}
          aria-hidden="true"
          className="pointer-events-none absolute top-4 left-1/2 z-30 -translate-x-1/2 text-base font-extrabold text-rose-500 drop-shadow-[0_1px_1px_#ffffff] animate-bounce"
          style={{
            transform: `translate(calc(-50% + ${h.dx}px), ${h.dy}px)`,
          }}
        >
          ♥
        </span>
      ))}
    </div>
  );
};

export default ZolaLivingVector;
