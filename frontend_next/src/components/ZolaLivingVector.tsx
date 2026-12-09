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

type EyeMode = 'open' | 'happy_arc' | 'sleep' | 'star' | 'think';
type MouthMode = 'gentle' | 'smile_open' | 'big_laugh' | 'talk' | 'curious_o';

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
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
  const headGroupRef = useRef<SVGGElement | null>(null);
  const bodyGroupRef = useRef<SVGGElement | null>(null);
  const earLRef = useRef<SVGGElement | null>(null);
  const earRRef = useRef<SVGGElement | null>(null);
  const tailRef = useRef<SVGGElement | null>(null);
  const waveArmRef = useRef<SVGGElement | null>(null);
  const scarfTailRef = useRef<SVGGElement | null>(null);
  const ballRef = useRef<SVGGElement | null>(null);
  const eyeLMoveRef = useRef<SVGGElement | null>(null);
  const eyeRMoveRef = useRef<SVGGElement | null>(null);
  const blinkWrapRef = useRef<SVGGElement | null>(null);
  const zzzGroupRef = useRef<SVGGElement | null>(null);
  const bookPageRef = useRef<SVGPathElement | null>(null);

  const [petBurstCount, setPetBurstCount] = useState(0);
  const [petHearts, setPetHearts] = useState<BurstHeart[]>([]);
  const [talkPhase, setTalkPhase] = useState(0);
  const [isVisible, setIsVisible] = useState(true);

  const targetLookRef = useRef({ x: 0, y: 0 });
  const curLookRef = useRef({ x: 0, y: 0 });
  const squashImpulseRef = useRef(0);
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
    if (strictExam) return 'gentle';
    if (isSleeping) return 'gentle';
    if (isSpeaking) return 'talk';
    if (isCelebrating || exprLower === 'happy' || exprLower === 'correct' || petBurstCount > 0) return 'big_laugh';
    if (isThinking || exprLower === 'surprised') return 'curious_o';
    if (isWaving || exprLower === 'encouraging' || exprLower === 'proud' || isPlayBall) return 'smile_open';
    return 'gentle';
  }, [strictExam, isSleeping, isSpeaking, isCelebrating, exprLower, petBurstCount, isThinking, isWaving, isPlayBall]);

  // Cycle viseme frames cleanly while AI/ZOLA speaks
  useEffect(() => {
    if (!isSpeaking || reducedMotion || strictExam) return;
    const id = window.setInterval(() => {
      setTalkPhase((p) => (p + 1) % 3);
    }, 155);
    return () => window.clearInterval(id);
  }, [isSpeaking, reducedMotion, strictExam]);

  // Intersection visibility so off-screen mascots pause RAF work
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

  // Global cursor / touch eye-tracking (subtle & natural like Duolingo web companion)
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
      const dx = (e.clientX - cx) / Math.max(160, rect.width * 1.4);
      const dy = (e.clientY - cy) / Math.max(160, rect.height * 1.4);
      targetLookRef.current = {
        x: clamp(dx * 5.2, -5.2, 5.2),
        y: clamp(dy * 4.2, -4.0, 4.0),
      };
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [reducedMotion, strictExam, isSleeping]);

  // Real-time Duolingo spring physics & animation loop (zero React re-renders per frame!)
  useEffect(() => {
    if (reducedMotion || !isVisible) {
      if (eyeLMoveRef.current) eyeLMoveRef.current.setAttribute('transform', 'translate(0 0)');
      if (eyeRMoveRef.current) eyeRMoveRef.current.setAttribute('transform', 'translate(0 0)');
      return;
    }

    let rafId = 0;
    let lastNow = performance.now();
    let t = 0;
    let nextBlinkAt = 2.6 + Math.random() * 1.8;
    let blinkRemaining = 0;

    const frame = (now: number) => {
      rafId = requestAnimationFrame(frame);
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        lastNow = now;
        return;
      }
      const dt = Math.min(0.05, Math.max(0.001, (now - lastNow) / 1000));
      lastNow = now;
      t += dt;

      // Clear temporary pet state cleanly after 1.3s
      if (petMoodUntilRef.current > 0 && now > petMoodUntilRef.current) {
        petMoodUntilRef.current = 0;
        setPetBurstCount(0);
      }

      if (squashImpulseRef.current > 0) {
        squashImpulseRef.current = Math.max(0, squashImpulseRef.current - dt * 2.3);
      }
      const tapPop = squashImpulseRef.current > 0 ? Math.sin(squashImpulseRef.current * Math.PI) : 0;

      // 1. Eye gaze target calculation (reading scan, ball chase, thinking upward, or pointer tracking)
      let tx = targetLookRef.current.x;
      let ty = targetLookRef.current.y;
      if (isReading) {
        const lineProgress = (t * 0.85) % 1;
        tx = lineProgress < 0.85 ? -4.2 + (lineProgress / 0.85) * 8.4 : 4.2 - ((lineProgress - 0.85) / 0.15) * 8.4;
        ty = 2.8 + (Math.floor(t * 0.85) % 2) * 0.8;
      } else if (isPlayBall) {
        tx = Math.sin(t * 2.8) * 4.5 + 1.5;
        ty = 1.6 - Math.abs(Math.sin(t * 2.8)) * 3.2;
      } else if (isThinking) {
        tx = 3.2;
        ty = -2.8;
      } else if (flipFacing === 'left') {
        tx -= 2.2;
      } else if (flipFacing === 'right') {
        tx += 2.2;
      }

      const kLook = Math.min(1, dt * 12);
      curLookRef.current.x += (clamp(tx, -5.4, 5.4) - curLookRef.current.x) * kLook;
      curLookRef.current.y += (clamp(ty, -4.2, 4.2) - curLookRef.current.y) * kLook;
      const lookAttr = `translate(${curLookRef.current.x.toFixed(2)} ${curLookRef.current.y.toFixed(2)})`;
      if (eyeLMoveRef.current) eyeLMoveRef.current.setAttribute('transform', lookAttr);
      if (eyeRMoveRef.current) eyeRMoveRef.current.setAttribute('transform', lookAttr);

      // 2. Natural blinking every 2.8 - 4.8s
      if (eyeMode === 'open' && !strictExam) {
        if (t >= nextBlinkAt) {
          blinkRemaining = 0.145;
          nextBlinkAt = t + 2.6 + Math.random() * 2.4;
        }
        let scaleY = 1.0;
        if (blinkRemaining > 0) {
          blinkRemaining = Math.max(0, blinkRemaining - dt);
          const p = 1.0 - Math.abs((blinkRemaining / 0.145) * 2.0 - 1.0);
          scaleY = Math.max(0.08, 1.0 - p * 0.92);
        }
        if (blinkWrapRef.current) {
          blinkWrapRef.current.setAttribute(
            'transform',
            `translate(160 120) scale(1 ${scaleY.toFixed(3)}) translate(-160 -120)`
          );
        }
      } else if (blinkWrapRef.current) {
        blinkWrapRef.current.setAttribute('transform', '');
      }

      // 3. Body squash-and-stretch + bounce + breath
      let bodyTy = Math.sin(t * (isSleeping ? 1.4 : 2.3)) * (isSleeping ? 2.2 : 1.6);
      let bodySx = 1.0 + Math.sin(t * 2.3) * 0.008;
      let bodySy = 1.0 - Math.sin(t * 2.3) * 0.008;
      let bodyRot = 0;

      if (isCelebrating) {
        const jumpWave = Math.abs(Math.sin(t * 5.6));
        const anticipate = jumpWave < 0.16 ? 1.0 - jumpWave * 0.5 : 0;
        bodyTy = -jumpWave * 16 + anticipate * 4;
        bodySx = 1.0 + (jumpWave < 0.2 ? 0.07 : -0.04 * jumpWave);
        bodySy = 1.0 / bodySx;
        bodyRot = Math.sin(t * 5.6) * 4.5;
      } else if (tapPop > 0) {
        bodyTy -= tapPop * 14;
        bodySx = 1.0 - tapPop * 0.06;
        bodySy = 1.0 + tapPop * 0.07;
      } else if (isSleeping) {
        bodyTy += 7;
        bodySx = 1.03 + Math.sin(t * 1.4) * 0.015;
        bodySy = 0.96 - Math.sin(t * 1.4) * 0.015;
      }

      if (bodyGroupRef.current) {
        bodyGroupRef.current.setAttribute(
          'transform',
          `translate(160 ${(240 + bodyTy).toFixed(2)}) rotate(${bodyRot.toFixed(2)}) scale(${bodySx.toFixed(3)} ${bodySy.toFixed(3)}) translate(-160 -240)`
        );
      }

      // 4. Head tilt, nod & facing angle
      const faceYawTilt = flipFacing === 'left' ? -5 : flipFacing === 'right' ? 5 : 0;
      const headRot =
        faceYawTilt +
        (isThinking
          ? -8 + Math.sin(t * 1.5) * 1.8
          : isWaving
            ? Math.sin(t * 4.2) * 5.5
            : isCelebrating
              ? Math.sin(t * 5.6) * 6.5
              : isReading
                ? Math.sin(t * 1.7) * 2.2
                : Math.sin(t * 1.4) * 2.0);
      const headTy = (isSleeping ? 8 : isReading ? 3 : 0) + (isCelebrating ? Math.sin(t * 5.6) * -3 : 0);
      if (headGroupRef.current) {
        headGroupRef.current.setAttribute(
          'transform',
          `translate(0 ${headTy.toFixed(2)}) rotate(${headRot.toFixed(2)} 160 156)`
        );
      }

      // 5. Independent Ear twitch + Tail wag + Scarf flutter + Waving Hoof
      const earWaveL = isSleeping ? -14 : (isCelebrating || isWaving ? 8 : 0) + Math.sin(t * 3.1) * 4.2 + tapPop * 12;
      const earWaveR = isSleeping ? 14 : (isCelebrating || isWaving ? -8 : 0) - Math.sin(t * 3.1 + 0.6) * 4.2 - tapPop * 12;
      if (earLRef.current) earLRef.current.setAttribute('transform', `rotate(${earWaveL.toFixed(2)} 105 90)`);
      if (earRRef.current) earRRef.current.setAttribute('transform', `rotate(${earWaveR.toFixed(2)} 215 90)`);

      const tailAng = Math.sin(t * (isCelebrating ? 10.5 : isHappy ? 6.5 : 2.8)) * (isCelebrating ? 18 : 10);
      if (tailRef.current) tailRef.current.setAttribute('transform', `rotate(${tailAng.toFixed(2)} 226 218)`);

      const scarfWave = Math.sin(t * (isCelebrating ? 8.5 : 3.2)) * (isCelebrating ? 11 : 4.5);
      if (scarfTailRef.current) scarfTailRef.current.setAttribute('transform', `rotate(${scarfWave.toFixed(2)} 204 185)`);

      if (waveArmRef.current) {
        const waveDeg = isWaving || tapPop > 0.2 ? -32 + Math.sin(t * 9.5) * 18 : isCelebrating ? -22 + Math.sin(t * 7.5) * 14 : 0;
        const liftY = isWaving || isCelebrating || tapPop > 0.2 ? -8 : 0;
        waveArmRef.current.setAttribute('transform', `translate(0 ${liftY}) rotate(${waveDeg.toFixed(2)} 132 232)`);
      }

      if (ballRef.current && isPlayBall) {
        const bx = Math.sin(t * 2.8) * 28;
        const by = -Math.abs(Math.sin(t * 2.8)) * 32;
        ballRef.current.setAttribute('transform', `translate(${bx.toFixed(1)} ${by.toFixed(1)}) rotate(${(t * 140).toFixed(1)} 256 266)`);
      }

      if (zzzGroupRef.current && isSleeping) {
        const zp = (t * 0.55) % 1;
        zzzGroupRef.current.setAttribute(
          'transform',
          `translate(${(zp * 10).toFixed(1)} ${(-zp * 16).toFixed(1)})`
        );
        zzzGroupRef.current.setAttribute('opacity', (1 - zp * 0.7).toFixed(2));
      }

      if (bookPageRef.current && isReading) {
        const flipW = Math.sin(t * 2.2) * 3.5;
        bookPageRef.current.setAttribute('transform', `translate(0 ${(flipW * 0.35).toFixed(2)})`);
      }
    };

    rafId = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(rafId);
  }, [reducedMotion, isVisible, isSleeping, isReading, isCelebrating, isWaving, isPlayBall, isThinking, isHappy, strictExam, eyeMode, flipFacing]);

  const handleTap = () => {
    if (!interactive || strictExam) return;
    squashImpulseRef.current = 1.0;
    petMoodUntilRef.current = performance.now() + 1350;
    setPetBurstCount((c) => c + 1);
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setPetHearts((prev) => [
      ...prev.slice(-4),
      { id, dx: (Math.random() - 0.5) * 76, dy: -22 - Math.random() * 26 },
    ]);
    window.setTimeout(() => {
      setPetHearts((prev) => prev.filter((h) => h.id !== id));
    }, 1050);
    onInteract?.();
  };

  const flipScaleX = flipFacing === 'left' ? -1 : 1;
  const pxSize = size ?? (compact ? 94 : 290);
  const showBandana = accessory !== 'none';

  return (
    <div
      data-zola-cartoon="duolingo-living-vector"
      data-zola-eye-mode={eyeMode}
      data-zola-mouth-mode={mouthMode}
      data-zola-action={action}
      onClick={handleTap}
      role={interactive ? 'button' : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-label={interactive ? `Tương tác với ${nickname}` : nickname}
      onKeyDown={(e) => {
        if (interactive && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          handleTap();
        }
      }}
      className={`relative inline-flex items-center justify-center select-none ${
        interactive && !strictExam ? 'cursor-pointer' : ''
      } ${className}`.trim()}
      style={{ width: pxSize, height: pxSize }}
    >
      <svg
        ref={svgRef}
        viewBox="0 0 320 320"
        width={pxSize}
        height={pxSize}
        className="overflow-visible drop-shadow-[0_10px_20px_rgba(15,23,42,0.22)]"
        aria-hidden={!interactive}
      >
        <defs>
          <radialGradient id={`${uid}-fur`} cx="45%" cy="35%" r="68%">
            <stop offset="0%" stopColor="#E18648" />
            <stop offset="55%" stopColor="#B85C28" />
            <stop offset="100%" stopColor="#863B16" />
          </radialGradient>
          <linearGradient id={`${uid}-fur-body`} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#CA6D33" />
            <stop offset="100%" stopColor="#8E421B" />
          </linearGradient>
          <radialGradient id={`${uid}-cream`} cx="50%" cy="45%" r="62%">
            <stop offset="0%" stopColor="#FFF7EE" />
            <stop offset="100%" stopColor="#F2DAC1" />
          </radialGradient>
          <linearGradient id={`${uid}-horn`} x1="0%" y1="100%" x2="0%" y2="0%">
            <stop offset="0%" stopColor="#261B17" />
            <stop offset="65%" stopColor="#45342C" />
            <stop offset="100%" stopColor="#614B40" />
          </linearGradient>
          <radialGradient id={`${uid}-iris`} cx="48%" cy="48%" r="54%">
            <stop offset="0%" stopColor="#2B150A" />
            <stop offset="48%" stopColor="#7C3B14" />
            <stop offset="82%" stopColor="#C46E22" />
            <stop offset="100%" stopColor="#261208" />
          </radialGradient>
          <linearGradient id={`${uid}-bandana`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#28A46A" />
            <stop offset="55%" stopColor="#198251" />
            <stop offset="100%" stopColor="#0E5936" />
          </linearGradient>
          <linearGradient id={`${uid}-gold`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FDE68A" />
            <stop offset="45%" stopColor="#F59E0B" />
            <stop offset="100%" stopColor="#B45309" />
          </linearGradient>
          <radialGradient id={`${uid}-shadow`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(6, 28, 22, 0.36)" />
            <stop offset="100%" stopColor="rgba(6, 28, 22, 0)" />
          </radialGradient>
        </defs>

        {/* Ground Contact Shadow */}
        <ellipse cx="160" cy="288" rx="64" ry="12" fill={`url(#${uid}-shadow)`} />

        {/* Root Character Transform (allows clean left/right glance flip without inverting text props) */}
        <g transform={flipScaleX < 0 ? 'translate(320 0) scale(-1 1)' : undefined}>
          <g ref={bodyGroupRef}>
            {/* Fluffy Cream-Tipped Tail */}
            <g ref={tailRef}>
              <path
                d="M214 218 C236 206 248 188 238 178 C229 170 214 185 207 204 Z"
                fill={`url(#${uid}-fur-body)`}
                stroke="#6E2F10"
                strokeWidth="1.5"
              />
              <path
                d="M235 182 C244 176 247 186 240 194 C234 198 228 190 235 182 Z"
                fill="#FFF5EA"
              />
            </g>

            {/* Back Legs */}
            <g>
              <path d="M180 226 C183 252 184 268 181 278 C178 282 167 282 165 277 C163 267 166 248 164 228 Z" fill="#8C401A" />
              <path d="M166 270 L181 270 C183 277 180 282 173 282 C167 282 164 277 166 270 Z" fill="#3B2922" />
              <path d="M204 222 C209 248 212 266 210 277 C207 281 196 281 194 276 C192 265 194 246 190 226 Z" fill="#9E4A1E" />
              <path d="M194 269 L210 269 C212 276 209 281 202 281 C196 281 193 276 194 269 Z" fill="#3B2922" />
            </g>

            {/* Plump Rounded Chibi Torso */}
            <path
              d="M114 198 C108 226 122 252 166 250 C206 248 224 226 216 196 C209 175 186 168 160 168 C134 168 119 178 114 198 Z"
              fill={`url(#${uid}-fur-body)`}
              stroke="#6E2F10"
              strokeWidth="1.5"
            />

            {/* Soft Cream Belly & Chest Ruff */}
            <path
              d="M130 184 C126 214 138 242 158 244 C174 245 182 224 180 186 Z"
              fill={`url(#${uid}-cream)`}
            />

            {/* Fawn Flank White Spots */}
            <ellipse cx="192" cy="204" rx="5.5" ry="4.2" fill="#FFF4E6" opacity="0.92" />
            <ellipse cx="204" cy="214" rx="4.2" ry="3.4" fill="#FFF4E6" opacity="0.9" />
            <ellipse cx="187" cy="218" rx="3.8" ry="3.1" fill="#FFF4E6" opacity="0.88" />
            <ellipse cx="199" cy="197" rx="3.0" ry="2.5" fill="#FFF4E6" opacity="0.85" />

            {/* Front Right Leg */}
            <path d="M168 226 C172 254 173 270 170 281 C167 285 156 285 154 280 C152 269 154 248 152 228 Z" fill="#AE5626" />
            <path d="M154 273 L171 273 C172 280 169 285 162 285 C156 285 153 280 154 273 Z" fill="#3B2922" />

            {/* Front Left Waving Leg */}
            <g ref={waveArmRef}>
              <path d="M134 224 C132 252 130 270 132 281 C135 285 146 285 148 280 C150 269 148 248 148 226 Z" fill="#BE602C" stroke="#7A3412" strokeWidth="1.1" />
              <path d="M131 273 L148 273 C149 280 146 285 139 285 C133 285 130 280 131 273 Z" fill="#3B2922" />
            </g>

            {/* Fluttering Emerald Scarf Ribbon Tails */}
            {showBandana && (
              <g ref={scarfTailRef}>
                <path
                  d="M196 178 C214 174 232 169 238 179 C228 186 212 188 198 184 Z"
                  fill="#198251"
                  stroke="#0C4A2D"
                  strokeWidth="1.2"
                />
                <path
                  d="M196 184 C212 187 228 194 231 203 C218 202 204 195 194 189 Z"
                  fill="#156E44"
                  stroke="#0C4A2D"
                  strokeWidth="1.2"
                />
              </g>
            )}

            {/* Draped Forest-Emerald Bandana & Gold Leaf Pin */}
            {showBandana && (
              <g>
                <path
                  d="M112 174 C132 192 188 192 206 174 C208 186 196 198 158 219 C124 199 110 187 112 174 Z"
                  fill={`url(#${uid}-bandana)`}
                  stroke="#0D4F30"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
                {/* Stitched Mint Hem */}
                <path
                  d="M119 183 C135 198 146 205 158 212 C172 205 184 196 199 183"
                  fill="none"
                  stroke="#A8EACB"
                  strokeWidth="1.8"
                  strokeDasharray="4 3"
                  strokeLinecap="round"
                />
                {/* Pearl Shell or Gold Leaf Badge */}
                {accessory === 'pearl_shell' ? (
                  <g transform="translate(158 197)">
                    <circle r="10.5" fill="#FFFBEB" stroke="#38BDF8" strokeWidth="1.8" />
                    <circle cx="-2" cy="-2" r="3" fill="#FFFFFF" opacity="0.85" />
                  </g>
                ) : (
                  <g transform="translate(158 197) rotate(-14)">
                    <path
                      d="M0 -11 C7 -5 8 5 0 11 C-8 5 -7 -5 0 -11 Z"
                      fill={`url(#${uid}-gold)`}
                      stroke="#92400E"
                      strokeWidth="1.1"
                    />
                    <path d="M0 -7 L0 8 M0 0 L4 -3 M0 2 L-4 -1" stroke="#FFFBEB" strokeWidth="1.1" strokeLinecap="round" />
                  </g>
                )}
              </g>
            )}

            {/* ================= HEAD GROUP ================= */}
            <g ref={headGroupRef}>
              {/* Twin Curved Ringed Saola Horns */}
              <g>
                {/* Left Horn */}
                <path
                  d="M138 72 C131 48 122 25 113 13 C111 10 117 9 120 14 C131 27 141 47 148 70 Z"
                  fill={`url(#${uid}-horn)`}
                  stroke="#1C120E"
                  strokeWidth="1.2"
                />
                <path d="M134 57 Q139 55 144 57 M129 45 Q134 43 139 45 M124 34 Q129 32 133 34" stroke="#7A6154" strokeWidth="1.6" strokeLinecap="round" fill="none" />
                {/* Right Horn */}
                <path
                  d="M182 72 C189 48 198 25 207 13 C209 10 203 9 200 14 C189 27 179 47 172 70 Z"
                  fill={`url(#${uid}-horn)`}
                  stroke="#1C120E"
                  strokeWidth="1.2"
                />
                <path d="M176 57 Q181 55 186 57 M181 45 Q186 43 191 45 M187 34 Q191 32 196 34" stroke="#7A6154" strokeWidth="1.6" strokeLinecap="round" fill="none" />
              </g>

              {/* Cupped Leaf Ears */}
              <g ref={earLRef}>
                <path
                  d="M108 92 C86 72 64 68 58 78 C54 88 70 112 96 112 Z"
                  fill="#B45929"
                  stroke="#6E2F10"
                  strokeWidth="1.5"
                />
                <path
                  d="M102 95 C87 80 71 78 67 84 C65 90 77 106 95 107 Z"
                  fill="#F7C7AE"
                />
                <path d="M92 98 Q82 91 77 92" stroke="#FFF4EB" strokeWidth="2.2" strokeLinecap="round" fill="none" />
              </g>
              <g ref={earRRef}>
                <path
                  d="M212 92 C234 72 256 68 262 78 C266 88 250 112 224 112 Z"
                  fill="#B45929"
                  stroke="#6E2F10"
                  strokeWidth="1.5"
                />
                <path
                  d="M218 95 C233 80 249 78 253 84 C255 90 243 106 225 107 Z"
                  fill="#F7C7AE"
                />
                <path d="M228 98 Q238 91 243 92" stroke="#FFF4EB" strokeWidth="2.2" strokeLinecap="round" fill="none" />
              </g>

              {/* Optional Accessories Behind/On Crown */}
              {accessory === 'explorer_hat' && (
                <g transform="translate(160 56)">
                  <ellipse cx="0" cy="8" rx="46" ry="10" fill="#B45309" stroke="#78350F" strokeWidth="1.5" />
                  <path d="M-26 6 C-24 -14 24 -14 26 6 Z" fill="#D97706" stroke="#78350F" strokeWidth="1.5" />
                  <rect x="-25" y="0" width="50" height="5" rx="2" fill="#10B981" />
                </g>
              )}
              {accessory === 'pearl_crown' && (
                <g transform="translate(160 56)">
                  <path d="M-22 10 L-16 -6 L-6 3 L0 -11 L6 3 L16 -6 L22 10 Z" fill={`url(#${uid}-gold)`} stroke="#92400E" strokeWidth="1.3" />
                  <circle cx="0" cy="-11" r="3" fill="#ECFEFF" />
                </g>
              )}
              {accessory === 'scholar_bow' && (
                <g transform="translate(198 68) rotate(18)">
                  <path d="M0 0 C-14 -10 -18 8 0 4 C18 8 14 -10 0 0 Z" fill="#F43F5E" stroke="#9F1239" strokeWidth="1.3" />
                  <circle r="4" fill="#FB7185" />
                </g>
              )}

              {/* Rounded Plush Chibi Head Outline */}
              <path
                d="M160 64 C205 64 232 94 232 128 C232 162 204 184 160 184 C116 184 88 162 88 128 C88 94 115 64 160 64 Z"
                fill={`url(#${uid}-fur)`}
                stroke="#6E2F10"
                strokeWidth="1.6"
              />
              {/* Forehead Fur Hair Tuft */}
              <path
                d="M150 67 C154 55 162 54 164 64 C168 57 173 59 170 67"
                fill="#DE8448"
                stroke="#8A3E18"
                strokeWidth="1.3"
                strokeLinecap="round"
                strokeLinejoin="round"
              />

              {/* Warm Cream Facial Mask around Eyes, Muzzle & Chin */}
              <path
                d="M114 134 C110 112 122 96 142 106 C152 111 168 111 178 106 C198 96 210 112 206 134 C208 158 188 181 160 181 C132 181 112 158 114 134 Z"
                fill={`url(#${uid}-cream)`}
              />
              {/* Warm Chestnut Eye-Mask Shading & Espresso Nose Bridge */}
              <path
                d="M150 112 C154 128 153 136 160 137 C167 136 166 128 170 112"
                fill="#7D4325"
                opacity="0.72"
              />

              {/* Arched White Eyebrow Tufts */}
              <g transform={eyeMode === 'think' ? 'translate(0 -3) rotate(-6 128 95)' : undefined}>
                <path
                  d="M112 96 C120 88 134 89 142 96 C135 98 121 98 112 96 Z"
                  fill="#FFF9F0"
                />
              </g>
              <g transform={eyeMode === 'think' ? 'translate(0 1)' : undefined}>
                <path
                  d="M208 96 C200 88 186 89 178 96 C185 98 199 98 208 96 Z"
                  fill="#FFF9F0"
                />
              </g>

              {/* Rosy Coral Cheeks + 3 Crisp White Cheek Speckles Each */}
              <ellipse
                cx="106"
                cy="144"
                rx="13"
                ry="8.5"
                fill="#F47E78"
                opacity={isHappy ? 0.88 : 0.62}
              />
              <ellipse
                cx="214"
                cy="144"
                rx="13"
                ry="8.5"
                fill="#F47E78"
                opacity={isHappy ? 0.88 : 0.62}
              />
              <circle cx="96" cy="142" r="2.6" fill="#FFF9F2" />
              <circle cx="104" cy="149" r="2.2" fill="#FFF9F2" />
              <circle cx="92" cy="149" r="2.0" fill="#FFF9F2" />
              <circle cx="224" cy="142" r="2.6" fill="#FFF9F2" />
              <circle cx="216" cy="149" r="2.2" fill="#FFF9F2" />
              <circle cx="228" cy="149" r="2.0" fill="#FFF9F2" />

              {/* ================= EXPRESSIVE PIXAR EYES ================= */}
              {eyeMode === 'happy_arc' && (
                <g fill="none" stroke="#2B1A14" strokeWidth="4.4" strokeLinecap="round">
                  <path d="M113 125 Q128 109 143 125" />
                  <path d="M177 125 Q192 109 207 125" />
                </g>
              )}

              {eyeMode === 'sleep' && (
                <g fill="none" stroke="#2B1A14" strokeWidth="4" strokeLinecap="round">
                  <path d="M112 122 Q128 134 143 122" />
                  <path d="M177 122 Q192 134 208 122" />
                </g>
              )}

              {(eyeMode === 'open' || eyeMode === 'think' || eyeMode === 'star') && (
                <g ref={blinkWrapRef}>
                  {/* Left Eye */}
                  <g>
                    <ellipse cx="128" cy="122" rx="18" ry="19.5" fill="#FFFCF8" stroke="#3D2216" strokeWidth="1.6" />
                    <g ref={eyeLMoveRef}>
                      <circle cx="129" cy="122" r="13.8" fill={`url(#${uid}-iris)`} />
                      <circle cx="129" cy="122" r="8.2" fill="#160D09" />
                      {eyeMode === 'star' ? (
                        <path
                          d="M129 113 L131.5 119 L137.5 119.5 L133 123.5 L134.5 129.5 L129 126 L123.5 129.5 L125 123.5 L120.5 119.5 L126.5 119 Z"
                          fill="#FEF08A"
                        />
                      ) : (
                        <>
                          <ellipse cx="123.5" cy="116" rx="4.2" ry="4.6" fill="#FFFFFF" />
                          <circle cx="134.5" cy="128" r="2.0" fill="#FFFFFF" opacity="0.92" />
                        </>
                      )}
                    </g>
                    {/* Glossy Upper Eyeliner Lash */}
                    <path
                      d="M109 118 C113 103 136 101 146 113"
                      fill="none"
                      stroke="#23140E"
                      strokeWidth="3.6"
                      strokeLinecap="round"
                    />
                  </g>

                  {/* Right Eye */}
                  <g>
                    <ellipse cx="192" cy="122" rx="18" ry="19.5" fill="#FFFCF8" stroke="#3D2216" strokeWidth="1.6" />
                    <g ref={eyeRMoveRef}>
                      <circle cx="191" cy="122" r="13.8" fill={`url(#${uid}-iris)`} />
                      <circle cx="191" cy="122" r="8.2" fill="#160D09" />
                      {eyeMode === 'star' ? (
                        <path
                          d="M191 113 L193.5 119 L199.5 119.5 L195 123.5 L196.5 129.5 L191 126 L185.5 129.5 L187 123.5 L182.5 119.5 L188.5 119 Z"
                          fill="#FEF08A"
                        />
                      ) : (
                        <>
                          <ellipse cx="185.5" cy="116" rx="4.2" ry="4.6" fill="#FFFFFF" />
                          <circle cx="196.5" cy="128" r="2.0" fill="#FFFFFF" opacity="0.92" />
                        </>
                      )}
                    </g>
                    <path
                      d="M174 113 C184 101 207 103 211 118"
                      fill="none"
                      stroke="#23140E"
                      strokeWidth="3.6"
                      strokeLinecap="round"
                    />
                  </g>
                </g>
              )}

              {/* Optional Reading Glasses */}
              {accessory === 'reading_glasses' && (
                <g fill="rgba(255,255,255,0.14)" stroke="#475569" strokeWidth="2.4">
                  <circle cx="128" cy="122" r="22" />
                  <circle cx="192" cy="122" r="22" />
                  <path d="M150 122 Q160 118 170 122" fill="none" />
                </g>
              )}

              {/* Optional Aurora Music Headphones */}
              {isListening && (
                <g>
                  <path
                    d="M84 118 C82 54 238 54 236 118"
                    fill="none"
                    stroke="#0F766E"
                    strokeWidth="6.5"
                    strokeLinecap="round"
                  />
                  <rect x="74" y="106" width="16" height="32" rx="8" fill="#14B8A6" stroke="#0F766E" strokeWidth="2" />
                  <rect x="230" y="106" width="16" height="32" rx="8" fill="#14B8A6" stroke="#0F766E" strokeWidth="2" />
                </g>
              )}

              {/* Glossy Wet Heart Nose */}
              <g transform="translate(160 144)">
                <path
                  d="M-11 -3 C-11 -9 11 -9 11 -3 C11 3 4 8 0 8 C-4 8 -11 3 -11 -3 Z"
                  fill="#2C1B16"
                />
                <ellipse cx="-3.5" cy="-3.5" rx="3.2" ry="1.6" fill="#FFFFFF" opacity="0.65" />
              </g>

              {/* Muzzle Nose-to-Mouth Philtrum & Expressive Smile Visemes */}
              <line x1="160" y1="152" x2="160" y2="157" stroke="#4D291C" strokeWidth="2.2" strokeLinecap="round" />

              {mouthMode === 'gentle' && (
                <path
                  d="M148 158 Q154 163 160 157 Q166 163 172 158"
                  fill="none"
                  stroke="#4D291C"
                  strokeWidth="2.4"
                  strokeLinecap="round"
                />
              )}

              {mouthMode === 'curious_o' && (
                <ellipse cx="160" cy="164" rx="5.5" ry="6.2" fill="#7F1D3A" stroke="#4D291C" strokeWidth="1.8" />
              )}

              {(mouthMode === 'smile_open' || mouthMode === 'big_laugh') && (
                <g>
                  <path
                    d={
                      mouthMode === 'big_laugh'
                        ? 'M143 156 Q160 159 177 156 C176 176 144 176 143 156 Z'
                        : 'M146 157 Q160 160 174 157 C173 172 147 172 146 157 Z'
                    }
                    fill="#7F1D3A"
                    stroke="#4D291C"
                    strokeWidth="2.0"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M151 167 C156 162 164 162 169 167 C165 173 155 173 151 167 Z"
                    fill="#FB7185"
                  />
                </g>
              )}

              {mouthMode === 'talk' && (
                <g>
                  {talkPhase === 0 && (
                    <path
                      d="M148 157 Q160 160 172 157 C171 171 149 171 148 157 Z"
                      fill="#7F1D3A"
                      stroke="#4D291C"
                      strokeWidth="2"
                    />
                  )}
                  {talkPhase === 1 && (
                    <ellipse cx="160" cy="163" rx="6.5" ry="7.2" fill="#7F1D3A" stroke="#4D291C" strokeWidth="2" />
                  )}
                  {talkPhase === 2 && (
                    <path
                      d="M150 158 Q160 165 170 158"
                      fill="none"
                      stroke="#4D291C"
                      strokeWidth="2.4"
                      strokeLinecap="round"
                    />
                  )}
                </g>
              )}
            </g>
          </g>

          {/* Animated Props Layer (Rendered in Front of Standing Paws cleanly) */}
          {isReading && (
            <g transform="translate(160 246)">
              <path
                d="M-42 -8 L-2 0 L-2 30 L-42 22 Z"
                fill="#FEF9C3"
                stroke="#0F766E"
                strokeWidth="2.2"
                strokeLinejoin="round"
              />
              <path
                ref={bookPageRef}
                d="M2 0 L42 -8 L42 22 L2 30 Z"
                fill="#FFFFFF"
                stroke="#0F766E"
                strokeWidth="2.2"
                strokeLinejoin="round"
              />
              <line x1="-34" y1="2" x2="-10" y2="7" stroke="#94A3B8" strokeWidth="2" strokeLinecap="round" />
              <line x1="-34" y1="10" x2="-12" y2="15" stroke="#94A3B8" strokeWidth="2" strokeLinecap="round" />
              <line x1="10" y1="6" x2="34" y2="1" stroke="#0EA5E9" strokeWidth="2" strokeLinecap="round" />
              <line x1="10" y1="14" x2="32" y2="9" stroke="#94A3B8" strokeWidth="2" strokeLinecap="round" />
            </g>
          )}

          {isPlayBall && (
            <g ref={ballRef}>
              <circle cx="256" cy="266" r="18" fill="#10B981" stroke="#065F46" strokeWidth="2" />
              <path d="M241 258 Q256 266 271 258" fill="none" stroke="#A7F3D0" strokeWidth="3" strokeLinecap="round" />
              <circle cx="250" cy="259" r="3.5" fill="#FFFFFF" opacity="0.7" />
            </g>
          )}
        </g>

        {/* Upright Unflipped Mood Emblems */}
        {isSleeping && (
          <g ref={zzzGroupRef} fill="#BAE6FD" fontWeight="800" fontFamily="sans-serif">
            <text x="234" y="88" fontSize="18">Z</text>
            <text x="250" y="68" fontSize="14">z</text>
            <text x="262" y="52" fontSize="11">z</text>
          </g>
        )}

        {isThinking && (
          <g transform="translate(248 64)">
            <circle cx="0" cy="0" r="14" fill="#FEF08A" stroke="#F59E0B" strokeWidth="2" />
            <path d="M-4 14 L4 14 L3 19 L-3 19 Z" fill="#94A3B8" />
            <path d="M0 -22 L0 -17 M-16 -12 L-12 -9 M16 -12 L12 -9" stroke="#FACC15" strokeWidth="2.5" strokeLinecap="round" />
          </g>
        )}

        {isListening && (
          <g fill="#34D399" fontWeight="900" fontSize="18">
            <text x="58" y="84">♪</text>
            <text x="250" y="86">♫</text>
          </g>
        )}

        {isCelebrating && (
          <g>
            <path d="M52 72 L56 80 L64 81 L58 87 L59 95 L52 91 L45 95 L46 87 L40 81 L48 80 Z" fill="#FACC15" />
            <path d="M266 64 L269 70 L276 71 L271 76 L272 82 L266 79 L260 82 L261 76 L256 71 L263 70 Z" fill="#F472B6" />
            <circle cx="72" cy="144" r="4" fill="#34D399" />
            <circle cx="248" cy="152" r="4" fill="#38BDF8" />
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
