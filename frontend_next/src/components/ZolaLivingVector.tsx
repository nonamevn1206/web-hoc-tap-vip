import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import type { ZopaMascotClipAction } from './ZopaMascot3D';
import { ZOLA_RIG_MANIFEST } from '../lib/zolaRigManifest';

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

const RIG_ASSET_URLS = [
  '/assets/zola/rig/rig_head.webp',
  '/assets/zola/rig/rig_torso.webp',
  '/assets/zola/rig/rig_ear_left.webp',
  '/assets/zola/rig/rig_ear_right.webp',
  '/assets/zola/rig/rig_tail.webp',
  '/assets/zola/rig/rig_scarf_ribbon.webp',
  '/assets/zola/rig/rig_paw_front.webp',
  '/assets/zola/rig/rig_iris_left.webp',
  '/assets/zola/rig/rig_iris_right.webp',
  '/assets/zola/rig/rig_mouth_open.webp',
  '/assets/zola/rig/rig_headphones.webp',
  '/assets/zola/rig/rig_ball.webp',
  '/assets/zola/duo/zola_duo_sleep.webp',
];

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
  const uid = useId().replace(/:/g, '');
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  // Skeletal Multi-Bone Live2D Refs (60 FPS DOM-direct updates, zero React re-renders per frame)
  const shadowRef = useRef<SVGEllipseElement | null>(null);
  const rootBoneRef = useRef<SVGGElement | null>(null);
  const tailBoneRef = useRef<SVGGElement | null>(null);
  const scarfBoneRef = useRef<SVGGElement | null>(null);
  const pawBoneRef = useRef<SVGGElement | null>(null);
  const headBoneRef = useRef<SVGGElement | null>(null);
  const earLBoneRef = useRef<SVGGElement | null>(null);
  const earRBoneRef = useRef<SVGGElement | null>(null);
  const irisLMoveRef = useRef<SVGGElement | null>(null);
  const irisRMoveRef = useRef<SVGGElement | null>(null);
  const lidLRef = useRef<SVGGElement | null>(null);
  const lidRRef = useRef<SVGGElement | null>(null);
  const mouthBoneRef = useRef<SVGGElement | null>(null);
  const bookBoneRef = useRef<SVGGElement | null>(null);
  const ballBoneRef = useRef<SVGGElement | null>(null);
  const sleepWrapRef = useRef<HTMLDivElement | null>(null);
  const zzzRef = useRef<HTMLDivElement | null>(null);

  const [petBurstCount, setPetBurstCount] = useState(0);
  const [petHearts, setPetHearts] = useState<BurstHeart[]>([]);
  const [isVisible, setIsVisible] = useState(true);

  const targetLookRef = useRef({ x: 0, y: 0 });
  const lookXSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const lookYSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const hopSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const squashSpringRef = useRef<SpringState>({ value: 1, velocity: 0 });
  const headRotSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const earSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const tailSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const pawSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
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
  const isWaving =
    !strictExam &&
    (action === 'Wave' || exprLower === 'greeting' || exprLower === 'onboarding' || exprLower === 'proud' || petBurstCount > 0);
  const isPlayBall = !strictExam && (action === 'PlayBall' || exprLower === 'playing');
  const isListening = !strictExam && (exprLower === 'listening' || accessory === 'aurora_headphones');
  const isThinking = !strictExam && (exprLower === 'thinking' || exprLower === 'curious' || exprLower === 'confused');
  const isEncouraging = !strictExam && (exprLower === 'encouraging' || exprLower === 'wrong');
  const isSpeaking = !strictExam && (exprLower === 'speaking' || exprLower === 'speaking_started');

  const showHappySquintEyes = !strictExam && !isSleeping && (isCelebrating || petBurstCount > 0 || exprLower === 'correct');

  // Preload all painted rig textures once for instant switching
  useEffect(() => {
    if (typeof Image === 'undefined') return;
    for (const url of RIG_ASSET_URLS) {
      const img = new Image();
      img.src = url;
    }
  }, []);

  // Pause loop when off-screen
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

  // Global cursor / touch pointer eye-tracking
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
      const cx = rect.left + rect.width * 0.45;
      const cy = rect.top + rect.height * 0.4;
      const dx = (e.clientX - cx) / Math.max(140, rect.width * 1.1);
      const dy = (e.clientY - cy) / Math.max(140, rect.height * 1.1);
      targetLookRef.current = {
        x: clamp(dx, -1, 1),
        y: clamp(dy, -1, 1),
      };
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [reducedMotion, strictExam, isSleeping]);

  // 60 FPS Multi-Bone Damped Spring Rig Loop
  useEffect(() => {
    const { pivots, eyes } = ZOLA_RIG_MANIFEST;
    if (reducedMotion || !isVisible) {
      if (rootBoneRef.current) rootBoneRef.current.setAttribute('transform', '');
      if (headBoneRef.current) headBoneRef.current.setAttribute('transform', '');
      if (irisLMoveRef.current) irisLMoveRef.current.setAttribute('transform', '');
      if (irisRMoveRef.current) irisRMoveRef.current.setAttribute('transform', '');
      if (lidLRef.current) lidLRef.current.setAttribute('transform', 'translate(0 -92)');
      if (lidRRef.current) lidRRef.current.setAttribute('transform', 'translate(0 -98)');
      return;
    }

    let rafId = 0;
    let lastNow = performance.now();
    let t = 0;
    let nextBlinkAt = 2.0 + Math.random() * 2.2;
    let blinkTimer = 0;
    let doubleBlinkQueued = false;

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

      // 1. Sleep Pose (curled full-body painted sprite with cozy chest breathing heave + Zzz)
      if (isSleeping) {
        const heave = Math.sin(t * 1.45);
        const sx = 1.0 + heave * 0.02;
        const sy = 1.0 - heave * 0.025;
        if (sleepWrapRef.current) {
          sleepWrapRef.current.style.transform = `scale(${sx.toFixed(4)}, ${sy.toFixed(4)})`;
        }
        if (zzzRef.current) {
          const zp = (t * 0.5) % 1;
          zzzRef.current.style.transform = `translate3d(${(zp * 10).toFixed(1)}px, ${(-zp * 18).toFixed(1)}px, 0)`;
          zzzRef.current.style.opacity = `${(1 - zp * 0.72).toFixed(2)}`;
        }
        return;
      }

      // 2. Eye Gaze Target (cursor / reading / live bouncing ball / thinking / micro-saccade)
      let gxTarget = targetLookRef.current.x;
      let gyTarget = targetLookRef.current.y;
      if (isReading) {
        const lineP = (t * 0.88) % 1;
        gxTarget = lineP < 0.82 ? -0.85 + (lineP / 0.82) * 1.65 : 0.8 - ((lineP - 0.82) / 0.18) * 1.65;
        gyTarget = 0.72 + (Math.floor(t * 0.88) % 2) * 0.14;
      } else if (isPlayBall) {
        const bxNorm = Math.sin(t * 3.1);
        const byNorm = -Math.abs(Math.sin(t * 3.1));
        gxTarget = -0.72 + bxNorm * 0.28;
        gyTarget = 0.72 + byNorm * 0.35;
      } else if (isThinking) {
        gxTarget = 0.65;
        gyTarget = -0.68;
      } else if (flipFacing === 'left') {
        gxTarget = -0.75;
      } else if (flipFacing === 'right') {
        gxTarget = 0.75;
      }

      const gx = springStep(lookXSpringRef.current, clamp(gxTarget, -1, 1), 220, 21, dt);
      const gy = springStep(lookYSpringRef.current, clamp(gyTarget, -1, 1), 220, 21, dt);

      // Subtle living saccades in Idle so eyes never feel robotic
      const saccadeX = Math.sin(t * 1.1) * 1.2;
      const saccadeY = Math.cos(t * 0.83) * 0.8;
      const irisDx = gx * 19.0 + saccadeX;
      const irisDy = gy * 14.0 + saccadeY;
      if (irisLMoveRef.current) {
        irisLMoveRef.current.setAttribute('transform', `translate(${(irisDx * 0.92).toFixed(2)} ${(irisDy * 0.92).toFixed(2)})`);
      }
      if (irisRMoveRef.current) {
        irisRMoveRef.current.setAttribute('transform', `translate(${irisDx.toFixed(2)} ${irisDy.toFixed(2)})`);
      }

      // 3. Natural Eyelid Curtain Blinks + Half-Lid Moods
      let blinkClose = 0;
      if (!showHappySquintEyes && !strictExam) {
        if (t >= nextBlinkAt) {
          blinkTimer = 0.13;
          doubleBlinkQueued = !doubleBlinkQueued && Math.random() < 0.25;
          nextBlinkAt = doubleBlinkQueued ? t + 0.2 : t + 2.3 + Math.random() * 2.8;
        }
        if (blinkTimer > 0) {
          blinkTimer = Math.max(0, blinkTimer - dt);
          blinkClose = Math.sin((blinkTimer / 0.13) * Math.PI);
        }
      }
      const baseClose = isReading ? 0.22 : isThinking ? 0.16 : isEncouraging ? 0.14 : 0;
      const lidClose = Math.max(baseClose, blinkClose);
      // Eyelid rests cleanly above eye top and slides down smoothly over full sclera
      const lidYOffsetL = -92 + lidClose * 94;
      const lidYOffsetR = -98 + lidClose * 100;
      if (lidLRef.current) {
        lidLRef.current.setAttribute('transform', `translate(0 ${lidYOffsetL.toFixed(1)}) rotate(${eyes.left.rot} ${eyes.left.cx} ${eyes.left.cy})`);
      }
      if (lidRRef.current) {
        lidRRef.current.setAttribute('transform', `translate(0 ${lidYOffsetR.toFixed(1)}) rotate(${eyes.right.rot} ${eyes.right.cx} ${eyes.right.cy})`);
      }

      // 4. Body Breathing, Anticipation Crouch & Spring Bounce
      let targetHop = Math.sin(t * 2.4) * 5.0;
      let targetSquash = 1.0 + Math.sin(t * 2.4) * 0.012;
      let rootTilt = Math.sin(t * 1.4) * 0.9;

      if (isCelebrating) {
        const w = Math.sin(t * 5.6);
        const absW = Math.abs(w);
        const anticipate = absW < 0.18 ? (0.18 - absW) * 85 : 0;
        targetHop = -absW * 54 + anticipate;
        targetSquash = absW < 0.2 ? 1.085 : 1.0 - absW * 0.065;
        rootTilt = w * 4.2;
      } else if (isWaving) {
        targetHop = -Math.abs(Math.sin(t * 4.1)) * 22;
        targetSquash = 1.0 - Math.abs(Math.sin(t * 4.1)) * 0.032;
        rootTilt = Math.sin(t * 4.1) * 2.5;
      } else if (isPlayBall) {
        const b = Math.abs(Math.sin(t * 3.1));
        targetHop = -b * 28;
        targetSquash = b < 0.18 ? 1.055 : 1.0 - b * 0.035;
        rootTilt = Math.sin(t * 3.1) * 3.0;
      } else if (isListening) {
        targetHop = -Math.abs(Math.sin(t * 4.8)) * 12;
        rootTilt = Math.sin(t * 2.4) * 2.5;
      }

      const curHop = springStep(hopSpringRef.current, targetHop, 250, 16, dt);
      const curSx = clamp(springStep(squashSpringRef.current, targetSquash, 290, 18, dt), 0.88, 1.14);
      const curSy = 1 / curSx;
      const [rx, ry] = pivots.root;
      if (rootBoneRef.current) {
        rootBoneRef.current.setAttribute(
          'transform',
          `translate(${rx} ${(ry + curHop).toFixed(2)}) rotate(${rootTilt.toFixed(2)}) scale(${curSx.toFixed(4)} ${curSy.toFixed(4)}) translate(${-rx} ${-ry})`
        );
      }

      if (shadowRef.current) {
        const lift = clamp(-curHop / 70, -0.15, 1.0);
        shadowRef.current.setAttribute('rx', (195 - lift * 52).toFixed(1));
        shadowRef.current.setAttribute('opacity', clamp(0.24 - lift * 0.11, 0.08, 0.3).toFixed(2));
      }

      // 5. Independent Head Tilt & Nod (tucked behind emerald collar cleanly!)
      let targetHeadRot = gx * 7.5 + Math.sin(t * 1.6) * 2.4;
      let headNodY = gy * 5.0;
      if (isThinking) {
        targetHeadRot = -11 + Math.sin(t * 1.5) * 1.8;
        headNodY = -4;
      } else if (isCelebrating) {
        targetHeadRot = Math.sin(t * 5.6) * 8.5 + gx * 4;
        headNodY = -Math.abs(Math.sin(t * 5.6)) * 6;
      } else if (isReading) {
        targetHeadRot = 6.5 + gx * 3.5;
        headNodY = 8 + Math.sin(t * 2.1) * 2.5;
      } else if (isListening) {
        targetHeadRot = Math.sin(t * 2.4) * 9.5;
        headNodY = Math.abs(Math.sin(t * 4.8)) * 5;
      } else if (isEncouraging) {
        targetHeadRot = 6.5 + Math.sin(t * 2.0) * 1.8;
      }

      const curHeadRot = springStep(headRotSpringRef.current, targetHeadRot, 175, 13, dt);
      const [hx, hy] = pivots.head;
      if (headBoneRef.current) {
        headBoneRef.current.setAttribute(
          'transform',
          `translate(0 ${headNodY.toFixed(2)}) rotate(${curHeadRot.toFixed(2)} ${hx} ${hy})`
        );
      }

      // 6. Independent Ears Follow-Through & Perk (clamped cleanly +-8deg so ear root never peeks out)
      const targetEar = clamp(
        (isCelebrating || isWaving ? -6.5 : isEncouraging ? 6.5 : 0) + clamp(-curHop * 0.12, -4, 4) + Math.sin(t * 2.9) * 3.0,
        -8.5,
        8.5
      );
      const curEar = clamp(springStep(earSpringRef.current, targetEar, 185, 11.5, dt), -9, 9);
      const [elx, ely] = pivots.ear_left;
      const [erx, ery] = pivots.ear_right;
      if (earLBoneRef.current) earLBoneRef.current.setAttribute('transform', `rotate(${curEar.toFixed(2)} ${elx} ${ely})`);
      if (earRBoneRef.current) earRBoneRef.current.setAttribute('transform', `rotate(${(-curEar).toFixed(2)} ${erx} ${ery})`);

      // 7. Continuous Expressive Tail Wag (+-16deg max) + Bandana Ribbon Flutter
      const tailTarget = clamp(
        Math.sin(t * (isCelebrating || isWaving || isPlayBall ? 11.0 : 3.2)) * (isCelebrating || isWaving ? 16 : 9),
        -16,
        16
      );
      const curTail = springStep(tailSpringRef.current, tailTarget, 220, 12, dt);
      const [tx, ty] = pivots.tail;
      const [sxP, syP] = pivots.scarf_ribbon;
      if (tailBoneRef.current) tailBoneRef.current.setAttribute('transform', `rotate(${curTail.toFixed(2)} ${tx} ${ty})`);
      if (scarfBoneRef.current) {
        const scarfDeg = curTail * 0.42 - curHop * 0.14 + Math.sin(t * 4.2) * 3.2;
        scarfBoneRef.current.setAttribute('transform', `rotate(${scarfDeg.toFixed(2)} ${sxP} ${syP})`);
      }

      // 8. Independent Front Paw Articulation (Wave / Dance / PlayBall / Think / Rest)
      let pawTargetDeg = Math.sin(t * 2.2) * 2.4;
      if (isWaving) {
        pawTargetDeg = 32 + Math.sin(t * 10.2) * 14;
      } else if (isCelebrating) {
        pawTargetDeg = 26 + Math.sin(t * 5.6) * 20;
      } else if (isPlayBall) {
        pawTargetDeg = 24 + Math.sin(t * 3.1) * 16;
      } else if (isThinking) {
        pawTargetDeg = 36 + Math.sin(t * 1.8) * 3.5;
      }
      const curPaw = springStep(pawSpringRef.current, pawTargetDeg, 210, 13, dt);
      const [px, py] = pivots.paw_front;
      if (pawBoneRef.current) pawBoneRef.current.setAttribute('transform', `rotate(${curPaw.toFixed(2)} ${px} ${py})`);

      // 9. Continuous 60 FPS Painted Mouth Rig + Smooth Opacity Blend Into Closed Smile
      let mouthSy = 0.72 + Math.sin(t * 2.4) * 0.08;
      let mouthSx = 0.96;
      if (isSpeaking) {
        const syllable = Math.sin(t * 19.0) * 0.36 + Math.sin(t * 31.0) * 0.24 + 0.62;
        mouthSy = clamp(syllable, 0.12, 1.18);
        mouthSx = 0.85 + Math.cos(t * 15.0) * 0.16;
      } else if (isCelebrating || isWaving) {
        mouthSy = 1.06 + Math.sin(t * 6.0) * 0.07;
        mouthSx = 1.05;
      } else if (isThinking) {
        mouthSy = 0.28;
        mouthSx = 0.48;
      } else if (isEncouraging || isReading) {
        mouthSy = 0.12;
        mouthSx = 0.78;
      }
      const mouthOpacity = mouthSy < 0.35 ? clamp((mouthSy - 0.15) / 0.2, 0, 1) : 1;
      const [mx, my] = pivots.mouth;
      if (mouthBoneRef.current) {
        mouthBoneRef.current.setAttribute(
          'transform',
          `translate(${mx} ${my}) scale(${mouthSx.toFixed(3)} ${mouthSy.toFixed(3)}) translate(${-mx} ${-my})`
        );
        mouthBoneRef.current.setAttribute('opacity', mouthOpacity.toFixed(2));
      }

      // 10. Animated Props (Floating Reading Storybook / Bouncing Striped Ball)
      if (bookBoneRef.current && isReading) {
        const bBob = Math.sin(t * 2.4) * 6;
        const bTilt = Math.sin(t * 1.8) * 2.0;
        bookBoneRef.current.setAttribute('transform', `translate(245 ${(690 + bBob).toFixed(1)}) rotate(${bTilt.toFixed(2)} 145 75)`);
      }
      if (ballBoneRef.current && isPlayBall) {
        const bx = 250 + Math.sin(t * 3.1) * 48;
        const by = 855 - Math.abs(Math.sin(t * 3.1)) * 115;
        const bRot = (t * 210) % 360;
        ballBoneRef.current.setAttribute('transform', `translate(${bx.toFixed(1)} ${by.toFixed(1)}) rotate(${bRot.toFixed(1)})`);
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
    isThinking,
    isEncouraging,
    isSpeaking,
    showHappySquintEyes,
    strictExam,
    flipFacing,
  ]);

  const handleTap = () => {
    if (!interactive || strictExam) return;
    squashSpringRef.current.value = 1.13;
    squashSpringRef.current.velocity = -1.9;
    hopSpringRef.current.velocity = -290;
    pawSpringRef.current.velocity = 260;
    tailSpringRef.current.velocity = 340;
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

  const { parts, eyes } = ZOLA_RIG_MANIFEST;

  return (
    <div
      ref={wrapRef}
      data-zola-cartoon="duolingo-living-vector"
      data-zola-rig="live2d-painted-bones"
      data-zola-action={action}
      data-zola-expression={expression}
      role="img"
      aria-label={`Linh vật ${nickname}`}
      onClick={handleTap}
      className={`relative inline-flex items-center justify-center select-none ${compact ? '' : 'w-full'} ${interactive && !strictExam ? 'cursor-pointer' : ''} ${className}`}
      style={size ? { width: size, height: size } : { maxWidth: 330, aspectRatio: '1 / 1' }}
    >
      {isSleeping ? (
        <div ref={sleepWrapRef} className="relative flex h-full w-full items-center justify-center will-change-transform" style={{ transformOrigin: '50% 88%' }}>
          <img
            src="/assets/zola/duo/zola_duo_sleep.webp"
            alt={`Linh vật ${nickname} đang ngủ`}
            draggable={false}
            className="pointer-events-none h-full w-full object-contain drop-shadow-[0_10px_18px_rgba(6,78,59,0.24)]"
          />
          <div
            ref={zzzRef}
            aria-hidden="true"
            className="pointer-events-none absolute top-[20%] right-[16%] z-20 flex items-end gap-0.5 font-black text-sky-600 drop-shadow-[0_1.5px_0_#ffffff]"
          >
            <span className="text-lg leading-none">Z</span>
            <span className="mb-1.5 text-sm leading-none">z</span>
            <span className="mb-3 text-[11px] leading-none">z</span>
          </div>
        </div>
      ) : (
        <svg
          ref={svgRef}
          viewBox="0 0 1024 1024"
          className="h-full w-full overflow-visible drop-shadow-[0_8px_16px_rgba(6,78,59,0.18)]"
        >
          <defs>
            {/* Clipped Real Eye Apertures matching artist's exact eye contour */}
            <clipPath id={`${uid}-clip-eye-l`}>
              <ellipse
                cx={eyes.left.cx}
                cy={eyes.left.cy}
                rx={eyes.left.rx}
                ry={eyes.left.ry}
                transform={`rotate(${eyes.left.rot} ${eyes.left.cx} ${eyes.left.cy})`}
              />
            </clipPath>
            <clipPath id={`${uid}-clip-eye-r`}>
              <ellipse
                cx={eyes.right.cx}
                cy={eyes.right.cy}
                rx={eyes.right.rx}
                ry={eyes.right.ry}
                transform={`rotate(${eyes.right.rot} ${eyes.right.cx} ${eyes.right.cy})`}
              />
            </clipPath>
            {/* Painterly Warm Gradient Eyelids matching ZOLA's soft brow-to-lid fur tone */}
            <linearGradient id={`${uid}-lid-grad`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#C88B5D" />
              <stop offset="68%" stopColor="#E6BC99" />
              <stop offset="100%" stopColor="#BC7D50" />
            </linearGradient>
          </defs>

          {/* Dynamic Contact Ground Shadow */}
          <ellipse ref={shadowRef} cx="500" cy="952" rx="195" ry="26" fill="#064E3B" opacity="0.24" />

          {/* ================= MULTI-BONE ARTICULATED PUPPET ROOT ================= */}
          <g ref={rootBoneRef}>
            {/* 1. Fluffy Wagging Tail (Behind Rump) */}
            <g ref={tailBoneRef}>
              <image
                href="/assets/zola/rig/rig_tail.webp"
                x={parts.tail.x}
                y={parts.tail.y}
                width={parts.tail.w}
                height={parts.tail.h}
                style={{ pointerEvents: 'none' }}
              />
            </g>

            {/* 2. Emerald Scarf Ribbon Flutter (Behind Collar Knot) */}
            <g ref={scarfBoneRef}>
              <image
                href="/assets/zola/rig/rig_scarf_ribbon.webp"
                x={parts.scarf_ribbon.x}
                y={parts.scarf_ribbon.y}
                width={parts.scarf_ribbon.w}
                height={parts.scarf_ribbon.h}
                style={{ pointerEvents: 'none' }}
              />
            </g>

            {/* 3. Plump Chibi Torso + Bandana + Gold Leaf Pin */}
            <image
              href="/assets/zola/rig/rig_torso.webp"
              x={parts.torso.x}
              y={parts.torso.y}
              width={parts.torso.w}
              height={parts.torso.h}
              style={{ pointerEvents: 'none' }}
            />

            {/* 4. Independent Front Left Paw (Shoulder Joint Articulation) */}
            <g ref={pawBoneRef}>
              <image
                href="/assets/zola/rig/rig_paw_front.webp"
                x={parts.paw_front.x}
                y={parts.paw_front.y}
                width={parts.paw_front.w}
                height={parts.paw_front.h}
                style={{ pointerEvents: 'none' }}
              />
            </g>

            {/* 5. Articulated Head Hierarchy (Tucked behind Bandana Rim) */}
            <g ref={headBoneRef}>
              {/* Left & Right Ears Rotating Behind Head Fur */}
              <g ref={earLBoneRef}>
                <image
                  href="/assets/zola/rig/rig_ear_left.webp"
                  x={parts.ear_left.x}
                  y={parts.ear_left.y}
                  width={parts.ear_left.w}
                  height={parts.ear_left.h}
                  style={{ pointerEvents: 'none' }}
                />
              </g>
              <g ref={earRBoneRef}>
                <image
                  href="/assets/zola/rig/rig_ear_right.webp"
                  x={parts.ear_right.x}
                  y={parts.ear_right.y}
                  width={parts.ear_right.w}
                  height={parts.ear_right.h}
                  style={{ pointerEvents: 'none' }}
                />
              </g>

              {/* Master Painted Head (with cleaned glowing sclera sockets & smile chin) */}
              <image
                href="/assets/zola/rig/rig_head.webp"
                x={parts.head.x}
                y={parts.head.y}
                width={parts.head.w}
                height={parts.head.h}
                style={{ pointerEvents: 'none' }}
              />

              {/* Live Painted Mouth Overlay (Scaled Smoothly Around Upper Lip) */}
              <g ref={mouthBoneRef}>
                <image
                  href="/assets/zola/rig/rig_mouth_open.webp"
                  x={parts.mouth_open.x}
                  y={parts.mouth_open.y}
                  width={parts.mouth_open.w}
                  height={parts.mouth_open.h}
                  style={{ pointerEvents: 'none' }}
                />
              </g>

              {/* Left & Right Live Glossy Eye Tracking + Painterly Curved Eyelids */}
              {showHappySquintEyes ? (
                <g>
                  <ellipse
                    cx={eyes.left.cx}
                    cy={eyes.left.cy}
                    rx={eyes.left.rx + 4}
                    ry={eyes.left.ry + 4}
                    transform={`rotate(${eyes.left.rot} ${eyes.left.cx} ${eyes.left.cy})`}
                    fill="#E3B690"
                  />
                  <ellipse
                    cx={eyes.right.cx}
                    cy={eyes.right.cy}
                    rx={eyes.right.rx + 4}
                    ry={eyes.right.ry + 4}
                    transform={`rotate(${eyes.right.rot} ${eyes.right.cx} ${eyes.right.cy})`}
                    fill="#D6A278"
                  />
                  <path d="M306 392 Q336 348 366 390" fill="none" stroke="#2D160D" strokeWidth="10.5" strokeLinecap="round" />
                  <path d="M482 404 Q520 356 558 400" fill="none" stroke="#2D160D" strokeWidth="11.5" strokeLinecap="round" />
                </g>
              ) : (
                <g>
                  {/* Left Clipped Eye Socket */}
                  <g clipPath={`url(#${uid}-clip-eye-l)`}>
                    <g ref={irisLMoveRef}>
                      <image
                        href="/assets/zola/rig/rig_iris_left.webp"
                        x={parts.iris_left.x}
                        y={parts.iris_left.y}
                        width={parts.iris_left.w}
                        height={parts.iris_left.h}
                        style={{ pointerEvents: 'none' }}
                      />
                      {isStarMood && (
                        <path
                          d="M335 362 L341 376 L355 377 L344 386 L347 400 L335 392 L323 400 L326 386 L315 377 L329 376 Z"
                          fill="#FEF08A"
                        />
                      )}
                    </g>
                    <g ref={lidLRef} transform={`translate(0 -92) rotate(${eyes.left.rot} ${eyes.left.cx} ${eyes.left.cy})`}>
                      <path
                        d={`M${eyes.left.cx - 58} ${eyes.left.cy - 54} H${eyes.left.cx + 58} V${eyes.left.cy + 34} Q${eyes.left.cx} ${eyes.left.cy + 49} ${eyes.left.cx - 58} ${eyes.left.cy + 34} Z`}
                        fill={`url(#${uid}-lid-grad)`}
                      />
                      <path
                        d={`M${eyes.left.cx - 52} ${eyes.left.cy + 34} Q${eyes.left.cx} ${eyes.left.cy + 48} ${eyes.left.cx + 52} ${eyes.left.cy + 34}`}
                        fill="none"
                        stroke="#2B150C"
                        strokeWidth="8.5"
                        strokeLinecap="round"
                      />
                    </g>
                  </g>

                  {/* Right Clipped Eye Socket */}
                  <g clipPath={`url(#${uid}-clip-eye-r)`}>
                    <g ref={irisRMoveRef}>
                      <image
                        href="/assets/zola/rig/rig_iris_right.webp"
                        x={parts.iris_right.x}
                        y={parts.iris_right.y}
                        width={parts.iris_right.w}
                        height={parts.iris_right.h}
                        style={{ pointerEvents: 'none' }}
                      />
                      {isStarMood && (
                        <path
                          d="M518 370 L525 386 L542 388 L529 399 L533 415 L518 406 L503 415 L507 399 L494 388 L511 386 Z"
                          fill="#FEF08A"
                        />
                      )}
                    </g>
                    <g ref={lidRRef} transform={`translate(0 -98) rotate(${eyes.right.rot} ${eyes.right.cx} ${eyes.right.cy})`}>
                      <path
                        d={`M${eyes.right.cx - 64} ${eyes.right.cy - 58} H${eyes.right.cx + 64} V${eyes.right.cy + 36} Q${eyes.right.cx} ${eyes.right.cy + 52} ${eyes.right.cx - 64} ${eyes.right.cy + 36} Z`}
                        fill={`url(#${uid}-lid-grad)`}
                      />
                      <path
                        d={`M${eyes.right.cx - 58} ${eyes.right.cy + 36} Q${eyes.right.cx} ${eyes.right.cy + 52} ${eyes.right.cx + 58} ${eyes.right.cy + 36}`}
                        fill="none"
                        stroke="#2B150C"
                        strokeWidth="9"
                        strokeLinecap="round"
                      />
                    </g>
                  </g>
                </g>
              )}

              {/* Optional Head-Mounted Painted Headphones */}
              {isListening && (
                <image
                  href="/assets/zola/rig/rig_headphones.webp"
                  x={198}
                  y={162}
                  width={540}
                  height={335}
                  style={{ pointerEvents: 'none' }}
                />
              )}
            </g>

            {/* 6. Animated Foreground Props (Clean Illustrated Storybook Positioned Below Bandana) */}
            {isReading && (
              <g ref={bookBoneRef} transform="translate(245 690)">
                {/* Soft teal-blue hardcover & spine */}
                <path d="M6 26 L142 52 L284 26 L284 142 L142 174 L6 142 Z" fill="#0F766E" stroke="#134E4A" strokeWidth="5" strokeLinejoin="round" />
                <path d="M12 20 L142 44 L142 162 L12 134 Z" fill="#FEF3C7" stroke="#0F766E" strokeWidth="4" strokeLinejoin="round" />
                <path d="M278 20 L142 44 L142 162 L278 134 Z" fill="#FFFBEB" stroke="#0F766E" strokeWidth="4" strokeLinejoin="round" />
                <path d="M135 44 Q142 50 149 44 L149 162 Q142 168 135 162 Z" fill="#D1D5DB" opacity="0.55" />
                {/* Printed story lines on left page */}
                <line x1="34" y1="54" x2="118" y2="70" stroke="#F59E0B" strokeWidth="6" strokeLinecap="round" />
                <line x1="34" y1="78" x2="112" y2="93" stroke="#94A3B8" strokeWidth="5" strokeLinecap="round" />
                <line x1="34" y1="100" x2="116" y2="116" stroke="#94A3B8" strokeWidth="5" strokeLinecap="round" />
                {/* Illustrated green hill & sun emblem on right page */}
                <rect x="164" y="64" width="92" height="58" rx="10" fill="#D1FAE5" />
                <circle cx="232" cy="82" r="10" fill="#FBBF24" />
                <path d="M164 112 Q196 86 226 106 Q242 96 256 108 V122 H164 Z" fill="#10B981" />
              </g>
            )}

            {isPlayBall && (
              <g ref={ballBoneRef} transform="translate(680 780)">
                <image
                  href="/assets/zola/rig/rig_ball.webp"
                  x={-88}
                  y={-88}
                  width={176}
                  height={176}
                  style={{ pointerEvents: 'none' }}
                />
              </g>
            )}
          </g>
        </svg>
      )}

      {/* Ambient Mood Emblems */}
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
