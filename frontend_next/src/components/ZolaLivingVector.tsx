import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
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

type EyeMode = 'open' | 'happy_arc' | 'sleep' | 'star' | 'think';
type MouthMode = 'gentle' | 'smile_open' | 'big_laugh' | 'talk' | 'curious_o';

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
  const svgRef = useRef<SVGSVGElement | null>(null);

  // Articulated Duolingo-style 2.5D rig refs (zero React re-renders per animation frame)
  const rigRootRef = useRef<SVGGElement | null>(null);
  const shadowRef = useRef<SVGEllipseElement | null>(null);
  const tailRef = useRef<SVGGElement | null>(null);
  const footLRef = useRef<SVGGElement | null>(null);
  const footRRef = useRef<SVGGElement | null>(null);
  const armLRef = useRef<SVGGElement | null>(null);
  const armRRef = useRef<SVGGElement | null>(null);
  const scarfTailRef = useRef<SVGGElement | null>(null);

  const headGroupRef = useRef<SVGGElement | null>(null);
  const backHeadRef = useRef<SVGGElement | null>(null);
  const facePlaneRef = useRef<SVGGElement | null>(null);
  const earLRef = useRef<SVGGElement | null>(null);
  const earRRef = useRef<SVGGElement | null>(null);
  const tuftRef = useRef<SVGPathElement | null>(null);

  const eyeLMoveRef = useRef<SVGGElement | null>(null);
  const eyeRMoveRef = useRef<SVGGElement | null>(null);
  const upperLidLRef = useRef<SVGRectElement | null>(null);
  const upperLidRRef = useRef<SVGRectElement | null>(null);
  const lowerLidLRef = useRef<SVGRectElement | null>(null);
  const lowerLidRRef = useRef<SVGRectElement | null>(null);
  const browLRef = useRef<SVGGElement | null>(null);
  const browRRef = useRef<SVGGElement | null>(null);

  const ballRef = useRef<SVGGElement | null>(null);
  const zzzGroupRef = useRef<SVGGElement | null>(null);
  const bookGroupRef = useRef<SVGGElement | null>(null);
  const bookPageRef = useRef<SVGPathElement | null>(null);

  const [petBurstCount, setPetBurstCount] = useState(0);
  const [petHearts, setPetHearts] = useState<BurstHeart[]>([]);
  const [talkPhase, setTalkPhase] = useState(0);
  const [isVisible, setIsVisible] = useState(true);

  const targetLookRef = useRef({ x: 0, y: 0 });
  const gazeXSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const gazeYSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const hopSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const squashSpringRef = useRef<SpringState>({ value: 1, velocity: 0 });
  const earLagSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const scarfLagSpringRef = useRef<SpringState>({ value: 0, velocity: 0 });
  const petMoodUntilRef = useRef(0);

  const exprLower = (expression || 'idle').toLowerCase();
  const isSleeping = !strictExam && (action === 'Sleep' || exprLower === 'sleeping' || exprLower === 'app_background');
  const isReading = !strictExam && (action === 'Read' || exprLower === 'reading' || scanReading);
  const isCelebrating =
    !strictExam &&
    (action === 'Dance' ||
      action === 'Jump' ||
      exprLower === 'celebrating' ||
      exprLower === 'leveling_up' ||
      exprLower === 'streak_earned' ||
      exprLower === 'lesson_complete');
  const isWaving = !strictExam && (action === 'Wave' || exprLower === 'greeting' || exprLower === 'onboarding');
  const isPlayBall = !strictExam && (action === 'PlayBall' || exprLower === 'playing');
  const isListening = !strictExam && (exprLower === 'listening' || accessory === 'aurora_headphones');
  const isThinking = !strictExam && (exprLower === 'thinking' || exprLower === 'curious');
  const isEncouraging = !strictExam && (exprLower === 'encouraging' || exprLower === 'wrong');
  const isSpeaking = !strictExam && (exprLower === 'speaking' || exprLower === 'speaking_started');
  const isHappy =
    !strictExam &&
    (isCelebrating ||
      isWaving ||
      exprLower === 'happy' ||
      exprLower === 'correct' ||
      exprLower === 'encouraging' ||
      exprLower === 'proud' ||
      petBurstCount > 0);

  const eyeMode: EyeMode = useMemo(() => {
    if (strictExam) return 'open';
    if (isSleeping) return 'sleep';
    if (exprLower === 'leveling_up' || exprLower === 'streak_earned') return 'star';
    if (isCelebrating || exprLower === 'correct' || petBurstCount > 0) return 'happy_arc';
    if (isThinking) return 'think';
    return 'open';
  }, [strictExam, isSleeping, exprLower, isCelebrating, petBurstCount, isThinking]);

  const mouthMode: MouthMode = useMemo(() => {
    if (strictExam || isSleeping) return 'gentle';
    if (isSpeaking) return 'talk';
    if (isCelebrating || exprLower === 'happy' || exprLower === 'correct' || petBurstCount > 0) return 'big_laugh';
    if (isThinking || exprLower === 'surprised') return 'curious_o';
    if (isWaving || isEncouraging || exprLower === 'proud' || isPlayBall) return 'smile_open';
    return 'gentle';
  }, [strictExam, isSleeping, isSpeaking, isCelebrating, exprLower, petBurstCount, isThinking, isWaving, isEncouraging, isPlayBall]);

  // 5-viseme speech cycling while talking
  useEffect(() => {
    if (!isSpeaking || reducedMotion || strictExam) return;
    const id = window.setInterval(() => {
      setTalkPhase((p) => (p + 1) % 5);
    }, 120);
    return () => window.clearInterval(id);
  }, [isSpeaking, reducedMotion, strictExam]);

  // Pause RAF when scrolled off-screen
  useEffect(() => {
    const el = svgRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      (entries) => setIsVisible(Boolean(entries[0]?.isIntersecting)),
      { threshold: 0.05 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  // Global cursor / touch eye & 2.5D head-turn tracking
  useEffect(() => {
    if (reducedMotion || strictExam || isSleeping) {
      targetLookRef.current = { x: 0, y: 0 };
      return;
    }
    const onMove = (e: PointerEvent) => {
      const svg = svgRef.current;
      if (!svg) return;
      const rect = svg.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.42;
      const dx = (e.clientX - cx) / Math.max(150, rect.width * 1.35);
      const dy = (e.clientY - cy) / Math.max(150, rect.height * 1.35);
      targetLookRef.current = {
        x: clamp(dx * 5.8, -5.8, 5.8),
        y: clamp(dy * 4.2, -4.2, 4.2),
      };
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [reducedMotion, strictExam, isSleeping]);

  // Duolingo-inspired damped spring + anticipation + follow-through RAF loop
  useEffect(() => {
    if (reducedMotion || !isVisible) {
      if (eyeLMoveRef.current) eyeLMoveRef.current.setAttribute('transform', 'translate(0 0)');
      if (eyeRMoveRef.current) eyeRMoveRef.current.setAttribute('transform', 'translate(0 0)');
      if (upperLidLRef.current) upperLidLRef.current.setAttribute('height', '0');
      if (upperLidRRef.current) upperLidRRef.current.setAttribute('height', '0');
      return;
    }

    let rafId = 0;
    let lastNow = performance.now();
    let t = 0;
    let nextBlinkAt = 2.2 + Math.random() * 2.1;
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

      // 1. Gaze target (pointer tracking / reading scan / ball track / thinking)
      let tx = targetLookRef.current.x;
      let ty = targetLookRef.current.y;
      if (isReading) {
        const lineP = (t * 0.85) % 1;
        tx = lineP < 0.82 ? -4.8 + (lineP / 0.82) * 9.6 : 4.8 - ((lineP - 0.82) / 0.18) * 9.6;
        ty = 3.2 + (Math.floor(t * 0.85) % 2) * 0.7;
      } else if (isPlayBall) {
        tx = Math.sin(t * 3.1) * 5.2 + 1.5;
        ty = 2.0 - Math.abs(Math.sin(t * 3.1)) * 4.2;
      } else if (isThinking) {
        tx = 3.6;
        ty = -3.2;
      } else if (flipFacing === 'left') {
        tx -= 3.0;
      } else if (flipFacing === 'right') {
        tx += 3.0;
      }

      const gx = springStep(gazeXSpringRef.current, clamp(tx, -6, 6), 190, 20, dt);
      const gy = springStep(gazeYSpringRef.current, clamp(ty, -4.5, 4.5), 190, 20, dt);

      if (eyeLMoveRef.current) eyeLMoveRef.current.setAttribute('transform', `translate(${gx.toFixed(2)} ${gy.toFixed(2)})`);
      if (eyeRMoveRef.current) eyeRMoveRef.current.setAttribute('transform', `translate(${gx.toFixed(2)} ${gy.toFixed(2)})`);

      // 2. Clipped Eyelids: snappy natural blinks + double-blinks + half-lid focus (no eyeball squashing!)
      let blinkClose = 0;
      if (eyeMode === 'open' || eyeMode === 'think' || eyeMode === 'star') {
        if (t >= nextBlinkAt) {
          blinkTimer = 0.135;
          doubleBlinkQueued = !doubleBlinkQueued && Math.random() < 0.24;
          nextBlinkAt = doubleBlinkQueued ? t + 0.22 : t + 2.4 + Math.random() * 2.8;
        }
        if (blinkTimer > 0) {
          blinkTimer = Math.max(0, blinkTimer - dt);
          blinkClose = Math.sin((blinkTimer / 0.135) * Math.PI);
        }
      }

      const focusLid = isReading ? 10 : isThinking ? 8 : isEncouraging ? 6 : 0;
      const upperH = Math.min(48, Math.max(focusLid, blinkClose * 48));
      const lowerH = isHappy && eyeMode === 'open' ? 7 : isEncouraging ? 5 : 0;

      if (upperLidLRef.current) upperLidLRef.current.setAttribute('height', upperH.toFixed(1));
      if (upperLidRRef.current) {
        const rightLid = isThinking ? Math.max(2, upperH - 5) : upperH;
        upperLidRRef.current.setAttribute('height', rightLid.toFixed(1));
      }
      if (lowerLidLRef.current) {
        lowerLidLRef.current.setAttribute('y', (144 - lowerH).toFixed(1));
        lowerLidLRef.current.setAttribute('height', lowerH.toFixed(1));
      }
      if (lowerLidRRef.current) {
        lowerLidRRef.current.setAttribute('y', (144 - lowerH).toFixed(1));
        lowerLidRRef.current.setAttribute('height', lowerH.toFixed(1));
      }

      // 3. Body bounce, anticipation crouch, squash-and-stretch with constant volume (sx * sy = 1)
      let targetHop = Math.sin(t * (isSleeping ? 1.4 : 2.5)) * (isSleeping ? 1.4 : 2.2);
      let targetSquash = 1.0 + Math.sin(t * (isSleeping ? 1.4 : 2.5)) * 0.012;
      let bodyTilt = Math.sin(t * 1.4) * 1.3;

      if (isCelebrating) {
        const wave = Math.sin(t * 5.8);
        const absWave = Math.abs(wave);
        // Classic Duo anticipation dip right before each leap
        const anticipate = absWave < 0.18 ? (0.18 - absWave) * 28 : 0;
        targetHop = -absWave * 21 + anticipate;
        targetSquash = absWave < 0.2 ? 1.09 : 1.0 - absWave * 0.075;
        bodyTilt = wave * 5.5;
      } else if (isPlayBall) {
        const bounce = Math.abs(Math.sin(t * 3.1));
        targetHop = -bounce * 9;
        targetSquash = bounce < 0.18 ? 1.05 : 1.0 - bounce * 0.03;
        bodyTilt = Math.sin(t * 3.1) * 3.5;
      } else if (isWaving) {
        targetHop = -Math.abs(Math.sin(t * 4.4)) * 7;
        targetSquash = 1.0 - Math.abs(Math.sin(t * 4.4)) * 0.04;
        bodyTilt = Math.sin(t * 4.4) * 3.2;
      } else if (isSleeping) {
        targetHop = 6 + Math.sin(t * 1.4) * 1.5;
        targetSquash = 1.035 + Math.sin(t * 1.4) * 0.016;
        bodyTilt = 1.5;
      }

      const curHop = springStep(hopSpringRef.current, targetHop, 260, 17, dt);
      const curSx = clamp(springStep(squashSpringRef.current, targetSquash, 290, 18, dt), 0.88, 1.14);
      const curSy = 1 / curSx;

      if (rigRootRef.current) {
        rigRootRef.current.setAttribute(
          'transform',
          `translate(160 ${(264 + curHop).toFixed(2)}) rotate(${bodyTilt.toFixed(2)}) scale(${curSx.toFixed(3)} ${curSy.toFixed(3)}) translate(-160 -264)`
        );
      }

      // Ground contact shadow responds dynamically to jump height
      if (shadowRef.current) {
        const liftFactor = clamp(-curHop / 26, -0.15, 1.0);
        const sRx = 56 - liftFactor * 16;
        const sOp = 0.24 - liftFactor * 0.11;
        shadowRef.current.setAttribute('rx', sRx.toFixed(1));
        shadowRef.current.setAttribute('opacity', clamp(sOp, 0.08, 0.3).toFixed(2));
      }

      // Detached Duo-style hopping feet (hang/dangle mid-air on jump/dance!)
      const footLift = Math.max(0, -curHop - 3) * 0.42;
      const footLRot = isCelebrating ? Math.sin(t * 5.8) * 14 : 0;
      const footRRot = isCelebrating ? -Math.sin(t * 5.8) * 14 : 0;
      if (footLRef.current) {
        footLRef.current.setAttribute('transform', `translate(0 ${(-footLift * 0.35).toFixed(1)}) rotate(${footLRot.toFixed(1)} 137 264)`);
      }
      if (footRRef.current) {
        footRRef.current.setAttribute('transform', `translate(0 ${(-footLift * 0.35).toFixed(1)}) rotate(${footRRot.toFixed(1)} 183 264)`);
      }

      // 4. 2.5D Fake-3D Head Rotation + Parallax (face shifts toward gaze, back crown shifts opposite)
      const facingBias = flipFacing === 'left' ? -1.4 : flipFacing === 'right' ? 1.4 : 0;
      const parallaxX = gx * 1.15 + facingBias * 5.5;
      const parallaxY = gy * 0.72;
      const headRot =
        facingBias * 3.5 +
        (isThinking
          ? -9 + Math.sin(t * 1.6) * 1.8
          : isEncouraging
            ? 5.5 + Math.sin(t * 2.1) * 1.5
            : isCelebrating
              ? Math.sin(t * 5.8) * 7.5
              : isWaving
                ? -4 + Math.sin(t * 4.4) * 5
                : isReading
                  ? 3 + Math.sin(t * 1.7) * 1.6
                  : Math.sin(t * 1.5) * 2.0);
      const headDrop = isSleeping ? 9 : isReading ? 4 : 0;

      if (headGroupRef.current) {
        headGroupRef.current.setAttribute(
          'transform',
          `translate(0 ${headDrop.toFixed(2)}) rotate(${headRot.toFixed(2)} 160 144)`
        );
      }
      if (facePlaneRef.current) {
        facePlaneRef.current.setAttribute(
          'transform',
          `translate(${parallaxX.toFixed(2)} ${parallaxY.toFixed(2)})`
        );
      }
      if (backHeadRef.current) {
        backHeadRef.current.setAttribute(
          'transform',
          `translate(${(-parallaxX * 0.55).toFixed(2)} ${(-parallaxY * 0.45).toFixed(2)})`
        );
      }

      // 5. Animated Pill Eyebrows (expressive Duolingo eyebrow acting!)
      const browTiltL = isThinking ? -11 : isEncouraging ? 10 : isCelebrating ? -8 : 0;
      const browTiltR = isThinking ? 3 : isEncouraging ? -10 : isCelebrating ? 8 : 0;
      const browYL = (isCelebrating ? -6 : isThinking ? -7 : isSleeping ? 4 : -Math.max(0, -gy) * 0.4) + (isSpeaking ? -Math.sin(t * 11) * 1.2 : 0);
      const browYR = (isCelebrating ? -6 : isThinking ? 1 : isSleeping ? 4 : -Math.max(0, -gy) * 0.4) + (isSpeaking ? -Math.sin(t * 11) * 1.2 : 0);
      if (browLRef.current) browLRef.current.setAttribute('transform', `translate(0 ${browYL.toFixed(2)}) rotate(${browTiltL} 129 94)`);
      if (browRRef.current) browRRef.current.setAttribute('transform', `translate(0 ${browYR.toFixed(2)}) rotate(${browTiltR} 191 94)`);

      // 6. Secondary Overlapping Action (ears, tuft, scarf tails, wagging tail lag behind primary motion!)
      const earTarget = isSleeping ? -15 : (isCelebrating ? 10 : 0) + -curHop * 0.55 + Math.sin(t * 3.1) * 3.6;
      const earLag = springStep(earLagSpringRef.current, earTarget, 175, 11, dt);
      if (earLRef.current) earLRef.current.setAttribute('transform', `rotate(${(-earLag).toFixed(2)} 104 98)`);
      if (earRRef.current) earRRef.current.setAttribute('transform', `rotate(${earLag.toFixed(2)} 216 98)`);

      if (tuftRef.current) {
        const tuftRot = clamp(-earLag * 0.45 + Math.sin(t * 2.5) * 3, -18, 18);
        tuftRef.current.setAttribute('transform', `rotate(${tuftRot.toFixed(2)} 160 64)`);
      }

      const scarfTarget = -curHop * 0.65 + Math.sin(t * (isCelebrating ? 9.5 : 3.4)) * (isCelebrating ? 13 : 4.5);
      const scarfLag = springStep(scarfLagSpringRef.current, scarfTarget, 150, 9.5, dt);
      if (scarfTailRef.current) scarfTailRef.current.setAttribute('transform', `rotate(${scarfLag.toFixed(2)} 198 186)`);

      const tailAng = Math.sin(t * (isCelebrating || petBurstCount > 0 ? 11.5 : isHappy ? 7.2 : 3.1)) * (isCelebrating ? 22 : 11);
      if (tailRef.current) tailRef.current.setAttribute('transform', `rotate(${tailAng.toFixed(2)} 214 228)`);

      // 7. Expressive Arms Choreography (Wave, Dance, Read-Hold, Think-Chin, Rest)
      let armLRot = Math.sin(t * 2.3) * 3.5;
      let armLTY = 0;
      let armRRot = -Math.sin(t * 2.3) * 3.5;
      let armRTY = 0;

      if (isReading) {
        armLRot = -36 + Math.sin(t * 2.2) * 3;
        armLTY = -4;
        armRRot = 36 - Math.sin(t * 2.2) * 3;
        armRTY = -4;
      } else if (isCelebrating) {
        armLRot = 132 + Math.sin(t * 9.5) * 18;
        armLTY = -12;
        armRRot = -132 - Math.cos(t * 9.5) * 18;
        armRTY = -12;
      } else if (isWaving || petBurstCount > 0) {
        armLRot = 136 + Math.sin(t * 10.5) * 20;
        armLTY = -10;
        armRRot = -16 + Math.sin(t * 4.4) * 6;
      } else if (isThinking) {
        armLRot = -52 + Math.sin(t * 1.8) * 4;
        armLTY = -10;
        armRRot = -6;
      } else if (isPlayBall) {
        armLRot = 26 + Math.sin(t * 3.1) * 14;
        armRRot = -38 + Math.cos(t * 3.1) * 18;
      } else if (isSleeping) {
        armLRot = -12;
        armRRot = 12;
      }

      if (armLRef.current) {
        armLRef.current.setAttribute('transform', `translate(0 ${armLTY.toFixed(1)}) rotate(${armLRot.toFixed(2)} 114 202)`);
      }
      if (armRRef.current) {
        armRRef.current.setAttribute('transform', `translate(0 ${armRTY.toFixed(1)}) rotate(${armRRot.toFixed(2)} 206 202)`);
      }

      // 8. Props motion
      if (ballRef.current && isPlayBall) {
        const bx = Math.sin(t * 3.1) * 34;
        const by = -Math.abs(Math.sin(t * 3.1)) * 36;
        ballRef.current.setAttribute('transform', `translate(${bx.toFixed(1)} ${by.toFixed(1)}) rotate(${(t * 170).toFixed(1)} 252 260)`);
      }

      if (zzzGroupRef.current && isSleeping) {
        const zp = (t * 0.52) % 1;
        zzzGroupRef.current.setAttribute('transform', `translate(${(zp * 12).toFixed(1)} ${(-zp * 18).toFixed(1)})`);
        zzzGroupRef.current.setAttribute('opacity', (1 - zp * 0.72).toFixed(2));
      }

      if (bookGroupRef.current && isReading) {
        const bob = Math.sin(t * 2.2) * 1.8;
        bookGroupRef.current.setAttribute('transform', `translate(160 ${(244 + bob).toFixed(2)})`);
      }
      if (bookPageRef.current && isReading) {
        const flipY = Math.sin(t * 2.4) * 2.5;
        bookPageRef.current.setAttribute('transform', `translate(0 ${flipY.toFixed(2)})`);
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
    isThinking,
    isEncouraging,
    isSpeaking,
    isHappy,
    strictExam,
    eyeMode,
    flipFacing,
    petBurstCount,
  ]);

  const handleTap = () => {
    if (!interactive || strictExam) return;
    // Instant Duolingo anticipation squash + joyful spring hop!
    squashSpringRef.current.value = 1.14;
    squashSpringRef.current.velocity = -1.8;
    hopSpringRef.current.velocity = -210;
    petMoodUntilRef.current = performance.now() + 1450;
    setPetBurstCount((c) => c + 1);
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setPetHearts((prev) => [
      ...prev.slice(-4),
      { id, dx: (Math.random() - 0.5) * 78, dy: -22 - Math.random() * 26 },
    ]);
    window.setTimeout(() => {
      setPetHearts((prev) => prev.filter((h) => h.id !== id));
    }, 950);
    onInteract?.();
  };

  const showBandana = accessory !== 'none';
  const showHeadphones = isListening || accessory === 'aurora_headphones';

  return (
    <div
      className={`relative inline-flex items-center justify-center select-none ${compact ? '' : 'w-full'} ${className}`}
      style={size ? { width: size, height: size } : undefined}
    >
      <svg
        ref={svgRef}
        data-zola-cartoon="duolingo-living-vector"
        data-zola-action={action}
        data-zola-expression={expression}
        role="img"
        aria-label={`Linh vật ${nickname}`}
        viewBox="0 0 320 320"
        onClick={handleTap}
        className={`h-full w-full ${interactive && !strictExam ? 'cursor-pointer' : ''}`}
      >
        <defs>
          {/* Clipped Eye Apertures so lids blink cleanly without squashing irises */}
          <clipPath id={`${uid}-clip-eye-l`}>
            <ellipse cx="131" cy="124" rx="20" ry="22" />
          </clipPath>
          <clipPath id={`${uid}-clip-eye-r`}>
            <ellipse cx="189" cy="124" rx="20" ry="22" />
          </clipPath>
        </defs>

        {/* Dynamic Ground Contact Shadow */}
        <ellipse
          ref={shadowRef}
          cx="160"
          cy="288"
          rx="56"
          ry="11"
          fill="#064E3B"
          opacity="0.22"
        />

        {/* ================= MAIN CHARACTER RIG (Lineless Flat-Vector Pill/Bean Style) ================= */}
        <g ref={rigRootRef}>
          {/* Cute Fluffy Wagging Saola Tail */}
          <g ref={tailRef}>
            <path
              d="M208 224 C224 214 242 216 244 228 C245 239 228 246 210 240 Z"
              fill="#D16E29"
            />
            <path
              d="M225 220 C235 219 242 223 242 229 C241 235 232 239 224 236 Z"
              fill="#FFF7EA"
            />
          </g>

          {/* Detached Bouncy Pill Feet (Duo Signature!) */}
          <g ref={footLRef}>
            <rect x="125" y="254" width="26" height="28" rx="13" fill="#D16E29" />
            <path d="M125 268 L151 268 L151 271 C151 278 145 282 138 282 C131 282 125 278 125 271 Z" fill="#4A332B" />
            <ellipse cx="134" cy="274" rx="3.5" ry="1.8" fill="#7D5D50" opacity="0.6" />
          </g>
          <g ref={footRRef}>
            <rect x="169" y="254" width="26" height="28" rx="13" fill="#E48138" />
            <path d="M169 268 L195 268 L195 271 C195 278 189 282 182 282 C175 282 169 278 169 271 Z" fill="#4A332B" />
            <ellipse cx="178" cy="274" rx="3.5" ry="1.8" fill="#7D5D50" opacity="0.6" />
          </g>

          {/* Plump Huggable Pear/Bean Torso (Pure Lineless Color Planes) */}
          <path
            d="M112 204 C107 240 126 264 160 264 C194 264 213 240 208 204 C204 178 186 168 160 168 C134 168 116 178 112 204 Z"
            fill="#EE8F43"
          />
          {/* Rich Warm Flank Shadow Plane */}
          <path
            d="M196 184 C205 202 209 224 202 246 C194 257 180 263 163 264 C186 259 197 235 194 198 Z"
            fill="#D16E29"
            opacity="0.7"
          />
          {/* Soft Cream Belly Pill */}
          <ellipse cx="160" cy="224" rx="31" ry="30" fill="#FFF7EA" />
          <ellipse cx="160" cy="233" rx="23" ry="18" fill="#FDE6CA" opacity="0.55" />

          {/* Crisp Rounded Fawn Spots on Hip */}
          <circle cx="195" cy="214" r="4.8" fill="#FFF7EA" />
          <circle cx="203" cy="226" r="3.5" fill="#FFF7EA" />
          <circle cx="192" cy="231" r="3.0" fill="#FFF7EA" />

          {/* Left Expressive Pill Arm */}
          <g ref={armLRef}>
            <rect x="96" y="190" width="26" height="44" rx="13" transform="rotate(14 109 212)" fill="#EE8F43" />
            <circle cx="105" cy="225" r="10.5" fill="#54392F" />
            <circle cx="102" cy="223" r="3" fill="#8C6A5B" opacity="0.55" />
          </g>

          {/* Right Expressive Pill Arm */}
          <g ref={armRRef}>
            <rect x="198" y="190" width="26" height="44" rx="13" transform="rotate(-14 211 212)" fill="#E48138" />
            <circle cx="215" cy="225" r="10.5" fill="#54392F" />
            <circle cx="212" cy="223" r="3" fill="#8C6A5B" opacity="0.55" />
          </g>

          {/* Optional Star Wand Accessory */}
          {accessory === 'star_wand' && (
            <g transform="translate(229 198) rotate(18)">
              <rect x="-2.5" y="0" width="5" height="36" rx="2.5" fill="#FDE68A" />
              <path
                d="M0 -14 L3.5 -4 L14 -3 L6 4 L8.5 14 L0 8.5 L-8.5 14 L-6 4 L-14 -3 L-3.5 -4 Z"
                fill="#FBBF24"
              />
              <circle cx="-2" cy="-3" r="2.2" fill="#FEF9C3" />
            </g>
          )}

          {/* Fluttering Bandana Tails & Emerald Scarf (Lineless Color Planes) */}
          {showBandana && (
            <g>
              <g ref={scarfTailRef}>
                <path
                  d="M192 178 C212 171 232 167 239 178 C229 186 210 189 195 185 Z"
                  fill="#10B981"
                />
                <path
                  d="M193 184 C211 186 227 194 231 204 C216 203 201 196 191 189 Z"
                  fill="#059669"
                />
              </g>
              {/* Main Scarf Collar */}
              <path
                d="M114 173 C136 189 184 189 206 173 C209 186 196 199 160 216 C124 199 111 186 114 173 Z"
                fill="#10B981"
              />
              {/* Scarf Highlight Fold */}
              <path
                d="M119 177 C139 190 181 190 201 177 C194 184 180 189 160 190 C140 189 126 184 119 177 Z"
                fill="#34D399"
                opacity="0.7"
              />
              {/* Mint Dashed Hem */}
              <path
                d="M123 185 C139 198 149 204 160 210 C171 204 181 198 197 185"
                fill="none"
                stroke="#A7F3D0"
                strokeWidth="2.4"
                strokeDasharray="5 4"
                strokeLinecap="round"
              />
              {/* Gold Leaf Badge or Pearl Shell */}
              {accessory === 'pearl_shell' ? (
                <g transform="translate(160 198)">
                  <circle r="10.5" fill="#FEF3C7" />
                  <circle r="7.5" fill="#FFFBEB" />
                  <circle cx="-2.2" cy="-2.2" r="2.6" fill="#FFFFFF" />
                </g>
              ) : (
                <g transform="translate(160 198) rotate(-12)">
                  <path d="M0 -11 C7 -5 8 5 0 11 C-8 5 -7 -5 0 -11 Z" fill="#FBBF24" />
                  <path d="M0 -11 C4 -5 5 5 0 11 C-2 5 -2 -5 0 -11 Z" fill="#FEF08A" opacity="0.65" />
                  <path d="M0 -6 L0 7" stroke="#FFFBEB" strokeWidth="1.4" strokeLinecap="round" />
                </g>
              )}
            </g>
          )}

          {/* ================= 2.5D PARALLAX HEAD GROUP ================= */}
          <g ref={headGroupRef}>
            {/* Back Head Layer (Horns + Cupped Pill Ears — counter-shifts for 2.5D head turn) */}
            <g ref={backHeadRef}>
              {/* Twin Curved Ringed Saola Horns (No black stroke, rounded tips) */}
              <g>
                <path
                  d="M137 74 C129 48 119 26 109 13 C106 9 114 7 118 13 C130 28 140 48 147 72 Z"
                  fill="#4A332B"
                />
                <path d="M132 58 Q138 56 143 58 M126 45 Q132 43 137 45 M120 33 Q125 31 130 33" stroke="#8C6A5B" strokeWidth="2.3" strokeLinecap="round" fill="none" />
                <path d="M183 74 C191 48 201 26 211 13 C214 9 206 7 202 13 C190 28 180 48 173 72 Z" fill="#4A332B" />
                <path d="M177 58 Q182 56 188 58 M183 45 Q188 43 194 45 M190 33 Q195 31 200 33" stroke="#8C6A5B" strokeWidth="2.3" strokeLinecap="round" fill="none" />
              </g>

              {/* Soft Pill-Shaped Cupped Ears */}
              <g ref={earLRef}>
                <path d="M104 96 C82 72 56 68 50 81 C45 94 64 118 96 115 Z" fill="#E48138" />
                <path d="M98 98 C83 80 65 78 61 86 C58 93 72 110 93 109 Z" fill="#FFCBB5" />
                <path d="M89 101 Q78 93 72 95" stroke="#FFF6EC" strokeWidth="2.8" strokeLinecap="round" fill="none" />
              </g>
              <g ref={earRRef}>
                <path d="M216 96 C238 72 264 68 270 81 C275 94 256 118 224 115 Z" fill="#E48138" />
                <path d="M222 98 C237 80 255 78 259 86 C262 93 248 110 227 109 Z" fill="#FFCBB5" />
                <path d="M231 101 Q242 93 248 95" stroke="#FFF6EC" strokeWidth="2.8" strokeLinecap="round" fill="none" />
              </g>

              {/* Fluffy Top Hair Tuft (Secondary Spring Follow-through) */}
              <path
                ref={tuftRef}
                d="M148 66 C152 50 162 49 164 61 C169 52 176 56 171 67 Z"
                fill="#F9B06B"
              />
            </g>

            {/* Optional Crown / Explorer Hat / Bow */}
            {accessory === 'explorer_hat' && (
              <g transform="translate(160 54)">
                <ellipse cx="0" cy="8" rx="46" ry="10" fill="#B45309" />
                <path d="M-26 6 C-24 -14 24 -14 26 6 Z" fill="#D97706" />
                <rect x="-25" y="-1" width="50" height="6" rx="3" fill="#10B981" />
              </g>
            )}
            {accessory === 'pearl_crown' && (
              <g transform="translate(160 54)">
                <path d="M-22 10 L-16 -6 L-6 3 L0 -12 L6 3 L16 -6 L22 10 Z" fill="#FBBF24" />
                <circle cx="0" cy="-12" r="3.4" fill="#FEF9C3" />
              </g>
            )}
            {(accessory === 'scholar_bow' || accessory === 'scholar_ribbon') && (
              <g transform="translate(198 67) rotate(18)">
                <path d="M0 0 C-15 -11 -19 9 0 4 C19 9 15 -11 0 0 Z" fill="#FB7185" />
                <circle r="4.5" fill="#F43F5E" />
              </g>
            )}

            {/* Huggable Squircle/Pill Head Base (58% visual prominence!) */}
            <path
              d="M160 62 C210 62 238 92 236 128 C234 166 204 185 160 185 C116 185 86 166 84 128 C82 92 110 62 160 62 Z"
              fill="#EE8F43"
            />
            {/* Flat Vector Cel Highlight on Forehead & Right Rim */}
            <path
              d="M114 78 C134 65 186 65 206 78 C190 73 130 73 114 78 Z"
              fill="#F9B06B"
              opacity="0.85"
            />
            {/* Warm Under-Chin Cheek Shadow Plane (No Muddy Grays) */}
            <path
              d="M90 144 C98 172 128 184 160 184 C192 184 222 172 230 144 C222 166 196 177 160 177 C124 177 98 166 90 144 Z"
              fill="#D16E29"
              opacity="0.6"
            />

            {/* ================= FACE PLANE (2.5D Shifts Toward Gaze!) ================= */}
            <g ref={facePlaneRef}>
              {/* Clean Duo-Style Cream Eye Mask & Muzzle */}
              <path
                d="M110 135 C106 108 122 93 144 103 C153 108 167 108 176 103 C198 93 214 108 210 135 C212 160 190 182 160 182 C130 182 108 160 110 135 Z"
                fill="#FFF7EA"
              />
              {/* Subtle Warm Caramel Forehead Nose-Bridge */}
              <path
                d="M152 111 C156 127 155 135 160 136 C165 135 164 127 168 111"
                fill="#D97834"
                opacity="0.82"
              />

              {/* Independent Floating Pill Eyebrows (Core Emotional Acting!) */}
              <g ref={browLRef}>
                <rect x="115" y="90" width="26" height="8" rx="4" fill="#FFF7EA" />
              </g>
              <g ref={browRRef}>
                <rect x="179" y="90" width="26" height="8" rx="4" fill="#FFF7EA" />
              </g>

              {/* Soft Coral Blush Pills + 3 Crisp Saola Cheek Speckles */}
              <ellipse cx="104" cy="146" rx="13.5" ry="7.8" fill="#FF8A8A" opacity={isHappy ? 0.92 : 0.72} />
              <ellipse cx="216" cy="146" rx="13.5" ry="7.8" fill="#FF8A8A" opacity={isHappy ? 0.92 : 0.72} />
              <circle cx="94" cy="144" r="2.7" fill="#FFF9F0" />
              <circle cx="102" cy="151" r="2.2" fill="#FFF9F0" />
              <circle cx="89" cy="151" r="2.0" fill="#FFF9F0" />
              <circle cx="226" cy="144" r="2.7" fill="#FFF9F0" />
              <circle cx="218" cy="151" r="2.2" fill="#FFF9F0" />
              <circle cx="231" cy="151" r="2.0" fill="#FFF9F0" />

              {/* ================= DUOLINGO EYES (CLIPPED LIDS + INWARD PUPILS) ================= */}
              {eyeMode === 'happy_arc' && (
                <g fill="none" stroke="#3A241E" strokeWidth="5.2" strokeLinecap="round">
                  <path d="M114 127 Q131 107 148 127" />
                  <path d="M172 127 Q189 107 206 127" />
                </g>
              )}

              {eyeMode === 'sleep' && (
                <g fill="none" stroke="#3A241E" strokeWidth="4.6" strokeLinecap="round">
                  <path d="M114 123 Q131 137 148 123" />
                  <path d="M172 123 Q189 137 206 123" />
                </g>
              )}

              {(eyeMode === 'open' || eyeMode === 'think' || eyeMode === 'star') && (
                <g>
                  {/* Left Eye (Clipped Aperture) */}
                  <g clipPath={`url(#${uid}-clip-eye-l)`}>
                    <ellipse cx="131" cy="124" rx="20" ry="22" fill="#FFFFFF" />
                    <g ref={eyeLMoveRef}>
                      {/* Biased slightly inward (+2px toward nose) per Duolingo anti-creepy rule */}
                      <circle cx="133" cy="124" r="14.5" fill="#B45309" />
                      <circle cx="133" cy="124" r="10.8" fill="#23140E" />
                      {eyeMode === 'star' ? (
                        <path
                          d="M133 114 L135.8 120.5 L142.5 121 L137.5 125.5 L139 132 L133 128.5 L127 132 L128.5 125.5 L123.5 121 L130.2 120.5 Z"
                          fill="#FEF08A"
                        />
                      ) : (
                        <>
                          <circle cx="127" cy="117.5" r="5.2" fill="#FFFFFF" />
                          <circle cx="138.5" cy="130" r="2.1" fill="#FFFFFF" opacity="0.92" />
                        </>
                      )}
                    </g>
                    {/* Clipped Upper & Lower Eyelids (Flat Amber/Cream, No Outline!) */}
                    <rect ref={upperLidLRef} x="109" y="100" width="44" height="0" fill="#EE8F43" />
                    <rect ref={lowerLidLRef} x="109" y="144" width="44" height="0" fill="#FFF7EA" />
                  </g>

                  {/* Right Eye (Clipped Aperture) */}
                  <g clipPath={`url(#${uid}-clip-eye-r)`}>
                    <ellipse cx="189" cy="124" rx="20" ry="22" fill="#FFFFFF" />
                    <g ref={eyeRMoveRef}>
                      {/* Biased slightly inward (-2px toward nose) per Duolingo anti-creepy rule */}
                      <circle cx="187" cy="124" r="14.5" fill="#B45309" />
                      <circle cx="187" cy="124" r="10.8" fill="#23140E" />
                      {eyeMode === 'star' ? (
                        <path
                          d="M187 114 L189.8 120.5 L196.5 121 L191.5 125.5 L193 132 L187 128.5 L181 132 L182.5 125.5 L177.5 121 L184.2 120.5 Z"
                          fill="#FEF08A"
                        />
                      ) : (
                        <>
                          <circle cx="181" cy="117.5" r="5.2" fill="#FFFFFF" />
                          <circle cx="192.5" cy="130" r="2.1" fill="#FFFFFF" opacity="0.92" />
                        </>
                      )}
                    </g>
                    <rect ref={upperLidRRef} x="167" y="100" width="44" height="0" fill="#EE8F43" />
                    <rect ref={lowerLidRRef} x="167" y="144" width="44" height="0" fill="#FFF7EA" />
                  </g>
                </g>
              )}

              {/* Optional Reading Glasses */}
              {accessory === 'reading_glasses' && (
                <g fill="rgba(255,255,255,0.16)" stroke="#334155" strokeWidth="3.2">
                  <circle cx="131" cy="124" r="23" />
                  <circle cx="189" cy="124" r="23" />
                  <path d="M154 123 Q160 119 166 123" fill="none" />
                </g>
              )}

              {/* Glossy Rounded Pill Nose */}
              <g transform="translate(160 145)">
                <path d="M-11 -3 C-11 -9 11 -9 11 -3 C11 4 4 8.5 0 8.5 C-4 8.5 -11 4 -11 -3 Z" fill="#3A241E" />
                <ellipse cx="-3.5" cy="-3.8" rx="3.4" ry="1.6" fill="#FFFFFF" opacity="0.7" />
              </g>

              {/* Muzzle Philtrum + Dynamic Lineless Mouth & 5-Viseme Speech Rig */}
              <line x1="160" y1="153.5" x2="160" y2="157.5" stroke="#5C3221" strokeWidth="2.4" strokeLinecap="round" />

              {mouthMode === 'gentle' && (
                <path
                  d="M148 159 Q154 164 160 158 Q166 164 172 159"
                  fill="none"
                  stroke="#5C3221"
                  strokeWidth="2.8"
                  strokeLinecap="round"
                />
              )}

              {mouthMode === 'curious_o' && (
                <ellipse cx="160" cy="164" rx="5.8" ry="6.8" fill="#881337" />
              )}

              {(mouthMode === 'smile_open' || mouthMode === 'big_laugh') && (
                <g>
                  <path
                    d={
                      mouthMode === 'big_laugh'
                        ? 'M141 157 Q160 160 179 157 C177 177 143 177 141 157 Z'
                        : 'M145 158 Q160 160 175 158 C173 173 147 173 145 158 Z'
                    }
                    fill="#881337"
                  />
                  <path
                    d="M150 168 C156 162 164 162 170 168 C165 174 155 174 150 168 Z"
                    fill="#FB7185"
                  />
                </g>
              )}

              {mouthMode === 'talk' && (
                <g>
                  {talkPhase === 0 && (
                    <g>
                      <path d="M146 158 Q160 161 174 158 C173 174 147 174 146 158 Z" fill="#881337" />
                      <path d="M152 168 C157 163 163 163 168 168 C164 172 156 172 152 168 Z" fill="#FB7185" />
                    </g>
                  )}
                  {talkPhase === 1 && <path d="M145 159 Q160 169 175 159 C174 166 146 166 145 159 Z" fill="#881337" />}
                  {talkPhase === 2 && <ellipse cx="160" cy="164" rx="6.2" ry="7.2" fill="#881337" />}
                  {talkPhase === 3 && (
                    <path d="M148 160 Q160 164 172 160" fill="none" stroke="#5C3221" strokeWidth="3.2" strokeLinecap="round" />
                  )}
                  {talkPhase === 4 && (
                    <path d="M148 159 Q154 164 160 158 Q166 164 172 159" fill="none" stroke="#5C3221" strokeWidth="2.8" strokeLinecap="round" />
                  )}
                </g>
              )}
            </g>

            {/* Optional Flat-Vector Aurora Headphones */}
            {showHeadphones && (
              <g>
                <path
                  d="M82 118 C80 50 240 50 238 118"
                  fill="none"
                  stroke="#059669"
                  strokeWidth="7.5"
                  strokeLinecap="round"
                />
                <rect x="71" y="106" width="18" height="34" rx="9" fill="#10B981" />
                <rect x="75" y="112" width="10" height="22" rx="5" fill="#A7F3D0" />
                <rect x="231" y="106" width="18" height="34" rx="9" fill="#10B981" />
                <rect x="235" y="112" width="10" height="22" rx="5" fill="#A7F3D0" />
              </g>
            )}
          </g>

          {/* Animated Foreground Props (Lineless Crisp Vector) */}
          {isReading && (
            <g ref={bookGroupRef} transform="translate(160 244)">
              <path d="M-42 -8 L-2 0 L-2 30 L-42 22 Z" fill="#FEF3C7" />
              <path ref={bookPageRef} d="M2 0 L42 -8 L42 22 L2 30 Z" fill="#FFFFFF" />
              <path d="M-44 20 L-2 29 L2 29 L44 20 L44 25 L0 34 L-44 25 Z" fill="#10B981" />
              <line x1="-34" y1="3" x2="-10" y2="8" stroke="#F59E0B" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="-34" y1="11" x2="-12" y2="16" stroke="#CBD5E1" strokeWidth="2.4" strokeLinecap="round" />
              <line x1="10" y1="7" x2="34" y2="2" stroke="#10B981" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="10" y1="15" x2="32" y2="10" stroke="#CBD5E1" strokeWidth="2.4" strokeLinecap="round" />
            </g>
          )}

          {isPlayBall && (
            <g ref={ballRef}>
              <circle cx="252" cy="260" r="19" fill="#10B981" />
              <path d="M236 254 Q252 264 268 254" fill="none" stroke="#A7F3D0" strokeWidth="3.5" strokeLinecap="round" />
              <circle cx="246" cy="252" r="4.2" fill="#ECFDF5" opacity="0.85" />
            </g>
          )}
        </g>

        {/* Upright Emblems Outside Head Tilt */}
        {isSleeping && (
          <g
            ref={zzzGroupRef}
            fill="#0284C7"
            stroke="#FFFFFF"
            strokeWidth="3.2"
            paintOrder="stroke"
            fontWeight="900"
            fontFamily="sans-serif"
          >
            <text x="234" y="88" fontSize="20">Z</text>
            <text x="252" y="68" fontSize="15">z</text>
            <text x="265" y="52" fontSize="11">z</text>
          </g>
        )}

        {isThinking && (
          <g transform="translate(248 64)">
            <circle cx="0" cy="0" r="14" fill="#FEF08A" />
            <circle cx="0" cy="0" r="9" fill="#FDE047" />
            <rect x="-4" y="13" width="8" height="6" rx="3" fill="#CBD5E1" />
            <path d="M0 -22 L0 -17 M-16 -12 L-12 -9 M16 -12 L12 -9" stroke="#FACC15" strokeWidth="2.8" strokeLinecap="round" />
          </g>
        )}

        {isListening && (
          <g fill="#34D399" fontWeight="900" fontSize="20">
            <text x="52" y="84">♪</text>
            <text x="250" y="86">♫</text>
          </g>
        )}

        {isCelebrating && (
          <g>
            <path d="M52 72 L56 80 L64 81 L58 87 L59 95 L52 91 L45 95 L46 87 L40 81 L48 80 Z" fill="#FBBF24" />
            <path d="M266 64 L269 70 L276 71 L271 76 L272 82 L266 79 L260 82 L261 76 L256 71 L263 70 Z" fill="#FB7185" />
            <circle cx="68" cy="146" r="5" fill="#34D399" />
            <circle cx="252" cy="152" r="5" fill="#38BDF8" />
          </g>
        )}
      </svg>

      {/* Instant Floating Heart Particles on Pet / Tap */}
      {petHearts.map((h) => (
        <span
          key={h.id}
          aria-hidden="true"
          className="pointer-events-none absolute top-4 left-1/2 -translate-x-1/2 text-base font-extrabold text-rose-500 animate-bounce"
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
