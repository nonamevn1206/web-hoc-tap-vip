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

type DuoPoseId =
  | 'idle'
  | 'blink'
  | 'wave'
  | 'dance'
  | 'read'
  | 'sleep'
  | 'playball'
  | 'listen'
  | 'think'
  | 'encourage'
  | 'talk'
  | 'star';

const SPRITE_SRC: Record<DuoPoseId, string> = {
  idle: '/assets/zola/duo/zola_duo_idle.webp',
  blink: '/assets/zola/duo/zola_duo_blink.webp',
  wave: '/assets/zola/duo/zola_duo_wave.webp',
  dance: '/assets/zola/duo/zola_duo_dance.webp',
  read: '/assets/zola/duo/zola_duo_read.webp',
  sleep: '/assets/zola/duo/zola_duo_sleep.webp',
  playball: '/assets/zola/duo/zola_duo_playball.webp',
  listen: '/assets/zola/duo/zola_duo_listen.webp',
  think: '/assets/zola/duo/zola_duo_think.webp',
  encourage: '/assets/zola/duo/zola_duo_encourage.webp',
  talk: '/assets/zola/duo/zola_duo_talk.webp',
  star: '/assets/zola/duo/zola_duo_star.webp',
};

const CRITICAL_PRELOAD: DuoPoseId[] = ['idle', 'blink', 'talk', 'wave', 'dance', 'read', 'sleep'];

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
  const shadowRef = useRef<HTMLDivElement | null>(null);
  const zzzRef = useRef<HTMLDivElement | null>(null);

  const [petBurstCount, setPetBurstCount] = useState(0);
  const [petHearts, setPetHearts] = useState<BurstHeart[]>([]);
  const [isBlinking, setIsBlinking] = useState(false);
  const [talkOpen, setTalkOpen] = useState(false);
  const [isVisible, setIsVisible] = useState(true);

  const targetLookRef = useRef({ x: 0, y: 0 });
  const lookXSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const lookYSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const hopSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const squashSpringRef = useRef<SpringState>({ value: 1, velocity: 0 });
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
  const isListening = !strictExam && (exprLower === 'listening' || accessory === 'aurora_headphones');
  const isThinking = !strictExam && (exprLower === 'thinking' || exprLower === 'curious' || exprLower === 'confused');
  const isEncouraging = !strictExam && (exprLower === 'encouraging' || exprLower === 'wrong');
  const isSpeaking = !strictExam && (exprLower === 'speaking' || exprLower === 'speaking_started');

  // Preload core sprites for zero-flash state & blink swaps
  useEffect(() => {
    if (typeof Image === 'undefined') return;
    for (const id of CRITICAL_PRELOAD) {
      const img = new Image();
      img.src = SPRITE_SRC[id];
    }
    const timer = window.setTimeout(() => {
      (['playball', 'listen', 'think', 'encourage', 'star'] as DuoPoseId[]).forEach((id) => {
        const img = new Image();
        img.src = SPRITE_SRC[id];
      });
    }, 350);
    return () => window.clearTimeout(timer);
  }, []);

  // Resolve primary illustrated sprite ID
  const basePose: DuoPoseId = useMemo(() => {
    if (strictExam) return 'idle';
    if (petBurstCount > 0) return petBurstCount % 2 === 1 ? 'dance' : 'wave';
    if (isSleeping) return 'sleep';
    if (isStarMood) return 'star';
    if (isPlayBall) return 'playball';
    if (isListening) return 'listen';
    if (isReading) return 'read';
    if (isCelebrating) return 'dance';
    if (isWaving) return 'wave';
    if (isThinking) return 'think';
    if (isEncouraging) return 'encourage';
    if (exprLower === 'happy' || exprLower === 'excited') return 'wave';
    return 'idle';
  }, [
    strictExam,
    petBurstCount,
    isSleeping,
    isStarMood,
    isPlayBall,
    isListening,
    isReading,
    isCelebrating,
    isWaving,
    isThinking,
    isEncouraging,
    exprLower,
  ]);

  // Natural blinking on idle pose (130ms snap blink + occasional double blink)
  useEffect(() => {
    if (reducedMotion || strictExam || basePose !== 'idle' || isSpeaking) {
      setIsBlinking(false);
      return;
    }
    let alive = true;
    let t1 = 0;
    let t2 = 0;
    const scheduleBlink = (delayMs: number, allowDouble: boolean) => {
      t1 = window.setTimeout(() => {
        if (!alive) return;
        setIsBlinking(true);
        t2 = window.setTimeout(() => {
          if (!alive) return;
          setIsBlinking(false);
          const doubleNow = allowDouble && Math.random() < 0.24;
          scheduleBlink(doubleNow ? 190 : 2500 + Math.random() * 2400, !doubleNow);
        }, 125);
      }, delayMs);
    };
    scheduleBlink(2100 + Math.random() * 1400, true);
    return () => {
      alive = false;
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [reducedMotion, strictExam, basePose, isSpeaking]);

  // Lip-sync cycling while ZOLA speaks
  useEffect(() => {
    if (!isSpeaking || reducedMotion || strictExam) {
      setTalkOpen(false);
      return;
    }
    const id = window.setInterval(() => {
      setTalkOpen((v) => !v);
    }, 135);
    return () => window.clearInterval(id);
  }, [isSpeaking, reducedMotion, strictExam]);

  const activePose: DuoPoseId = useMemo(() => {
    if (isSpeaking && !strictExam && basePose === 'idle') {
      return talkOpen ? 'talk' : 'idle';
    }
    if (basePose === 'idle' && isBlinking) {
      return 'blink';
    }
    return basePose;
  }, [basePose, isBlinking, isSpeaking, talkOpen, strictExam]);

  // Pause animation when off-screen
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

  // Global cursor / touch tracking for 2.5D character lean & perspective turn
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
      const cy = rect.top + rect.height * 0.45;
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

  // Continuous 60fps spring physics (breathing, anticipation crouch, elastic hop, 2.5D perspective lean)
  useEffect(() => {
    if (reducedMotion || !isVisible) {
      if (rigRef.current) rigRef.current.style.transform = '';
      return;
    }

    let rafId = 0;
    let lastNow = performance.now();
    let t = 0;

    const frame = (now: number) => {
      rafId = requestAnimationFrame(frame);
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        lastNow = now;
        return;
      }

      const dt = Math.min(0.04, Math.max(0.001, (now - lastNow) / 1000));
      lastNow = now;
      t += dt;

      if (petMoodUntilRef.current > 0 && now > petMoodUntilRef.current) {
        petMoodUntilRef.current = 0;
        setPetBurstCount(0);
      }

      // 2.5D lean target from pointer or reading/facing mode
      let tx = targetLookRef.current.x;
      let ty = targetLookRef.current.y;
      if (isReading) {
        const p = (t * 0.8) % 1;
        tx = p < 0.8 ? -0.45 + (p / 0.8) * 0.9 : 0.45 - ((p - 0.8) / 0.2) * 0.9;
        ty = 0.25;
      } else if (isPlayBall) {
        tx = Math.sin(t * 3.1) * 0.6;
        ty = 0.2;
      } else if (flipFacing === 'left') {
        tx = -0.65;
      } else if (flipFacing === 'right') {
        tx = 0.65;
      }

      const lx = springStep(lookXSpringRef.current, tx, 150, 18, dt);
      const ly = springStep(lookYSpringRef.current, ty, 150, 18, dt);

      // Volume-preserving breathing & bouncy Duo choreography
      let targetHop = Math.sin(t * (isSleeping ? 1.5 : 2.6)) * (isSleeping ? 1.0 : 1.8);
      let targetSquash = 1.0 + Math.sin(t * (isSleeping ? 1.5 : 2.6)) * (isSleeping ? 0.018 : 0.011);
      let tiltDeg = Math.sin(t * 1.4) * 1.1 + lx * 3.2;

      if (isCelebrating || petBurstCount > 0) {
        const w = Math.sin(t * 5.6);
        const absW = Math.abs(w);
        const anticipate = absW < 0.16 ? (0.16 - absW) * 26 : 0;
        targetHop = -absW * 16 + anticipate;
        targetSquash = absW < 0.2 ? 1.075 : 1.0 - absW * 0.06;
        tiltDeg = w * 4.5 + lx * 2.5;
      } else if (isPlayBall) {
        const b = Math.abs(Math.sin(t * 3.1));
        targetHop = -b * 9;
        targetSquash = b < 0.18 ? 1.05 : 1.0 - b * 0.03;
        tiltDeg = Math.sin(t * 3.1) * 3.2;
      } else if (isWaving) {
        targetHop = -Math.abs(Math.sin(t * 4.0)) * 6;
        targetSquash = 1.0 - Math.abs(Math.sin(t * 4.0)) * 0.035;
        tiltDeg = Math.sin(t * 4.0) * 2.6 + lx * 2.4;
      } else if (isListening) {
        targetHop = -Math.abs(Math.sin(t * 4.8)) * 4;
        tiltDeg = Math.sin(t * 2.4) * 3.8;
      } else if (isSpeaking) {
        targetHop = -Math.abs(Math.sin(t * 9.0)) * 2.2;
        targetSquash = 1.0 + Math.sin(t * 9.0) * 0.018;
      }

      const curHop = springStep(hopSpringRef.current, targetHop, 260, 17, dt);
      const curSx = clamp(springStep(squashSpringRef.current, targetSquash, 290, 18, dt), 0.89, 1.13);
      const curSy = 1 / curSx;

      const rotY = lx * 10;
      const rotX = -ly * 5;
      const shiftX = lx * 4;

      if (rigRef.current) {
        rigRef.current.style.transform = `perspective(680px) translate3d(${shiftX.toFixed(2)}px, ${curHop.toFixed(2)}px, 0) rotateY(${rotY.toFixed(2)}deg) rotateX(${rotX.toFixed(2)}deg) rotateZ(${tiltDeg.toFixed(2)}deg) scale(${curSx.toFixed(4)}, ${curSy.toFixed(4)})`;
      }

      if (shadowRef.current) {
        const lift = clamp(-curHop / 22, -0.15, 1.0);
        const sScale = isSleeping ? 1.24 : 1.0 - lift * 0.28;
        const sOpacity = isSleeping ? 0.34 : 0.28 - lift * 0.13;
        shadowRef.current.style.transform = `translateX(-50%) scaleX(${sScale.toFixed(3)})`;
        shadowRef.current.style.opacity = `${clamp(sOpacity, 0.09, 0.38).toFixed(2)}`;
      }

      if (zzzRef.current && isSleeping) {
        const zp = (t * 0.52) % 1;
        zzzRef.current.style.transform = `translate3d(${(zp * 10).toFixed(1)}px, ${(-zp * 18).toFixed(1)}px, 0)`;
        zzzRef.current.style.opacity = `${(1 - zp * 0.7).toFixed(2)}`;
      }
    };

    rafId = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(rafId);
  }, [
    reducedMotion,
    isVisible,
    isSleeping,
    isReading,
    isCelebrating,
    isWaving,
    isPlayBall,
    isListening,
    isSpeaking,
    flipFacing,
    petBurstCount,
  ]);

  const handleTap = () => {
    if (!interactive || strictExam) return;
    squashSpringRef.current.value = 1.13;
    squashSpringRef.current.velocity = -1.9;
    hopSpringRef.current.velocity = -225;
    petMoodUntilRef.current = performance.now() + 1500;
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
      data-zola-pose={activePose}
      data-zola-action={action}
      data-zola-expression={expression}
      role="img"
      aria-label={`Linh vật ${nickname}`}
      onClick={handleTap}
      className={`relative inline-flex items-center justify-center select-none ${compact ? '' : 'w-full'} ${interactive && !strictExam ? 'cursor-pointer' : ''} ${className}`}
      style={size ? { width: size, height: size } : { maxWidth: 320, aspectRatio: '1 / 1' }}
    >
      {/* Dynamic Floor Contact Shadow (Shrinks When Jumping) */}
      <div
        ref={shadowRef}
        aria-hidden="true"
        className="pointer-events-none absolute bottom-[4.5%] left-1/2 h-[7%] w-[46%] rounded-full bg-emerald-950/35 blur-[4px] transition-opacity"
        style={{ transform: 'translateX(-50%)' }}
      />

      {/* Articulated Illustrated Character Rig */}
      <div
        ref={rigRef}
        className="relative z-10 flex h-full w-full items-center justify-center will-change-transform"
        style={{ transformOrigin: '50% 88%' }}
      >
        {/* Render crisp alpha-decontaminated studio Chibi Saola sprite */}
        <img
          src={SPRITE_SRC[activePose]}
          alt={`Linh vật ${nickname}`}
          draggable={false}
          className="pointer-events-none h-full w-full object-contain drop-shadow-[0_6px_12px_rgba(6,78,59,0.18)]"
        />

        {/* Preload secondary active transition sprite discreetly for instant blink/talk flip */}
        {basePose === 'idle' && !reducedMotion && (
          <img
            src={SPRITE_SRC[isSpeaking ? 'talk' : 'blink']}
            alt=""
            aria-hidden="true"
            draggable={false}
            className="pointer-events-none absolute h-0 w-0 opacity-0"
          />
        )}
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

      {(isCelebrating || petBurstCount > 0) && (
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-20">
          <span className="absolute top-[12%] left-[14%] text-base font-black text-amber-400 drop-shadow-[0_1px_1px_rgba(0,0,0,0.2)] animate-pulse">
            ★
          </span>
          <span className="absolute top-[10%] right-[14%] text-base font-black text-rose-400 drop-shadow-[0_1px_1px_rgba(0,0,0,0.2)] animate-bounce">
            ✦
          </span>
        </div>
      )}

      {/* Instant Floating Heart Particles on Pet / Tap */}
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
