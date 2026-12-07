import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ZOPA_POSE_ASSETS,
  type ZopaAnimationStateSpec,
  type ZopaKeyframePose,
  type ZopaPoseAssetKey,
} from '../lib/zopaAnimationController';
import { zopaAudioViseme, type VisemeFrame } from '../lib/zopaAudioViseme';
import type { ZopaAccessoryId } from '../lib/zopaBus';

export interface ZopaLivingCharacterProps {
  stateSpec: ZopaAnimationStateSpec;
  phase: ZopaKeyframePose;
  poseOverride?: ZopaPoseAssetKey;
  accessory?: ZopaAccessoryId | string;
  sizePx?: number;
  reducedMotion?: boolean;
  onTap?: () => void;
  className?: string;
}

/**
 * Concept-Locked Living Chibi Dolphin Renderer:
 * Combines high-resolution alpha-matted Pixar-3D concept poses with real-time cursor eye-tracking,
 * automatic soft blinking, WebAudio analyser-driven viseme mouth modulation, squash & stretch physics,
 * and secondary floating particles (confetti, hearts, bubbles, sparkles, lightbulb, zzz).
 */
export const ZopaLivingCharacter: React.FC<ZopaLivingCharacterProps> = ({
  stateSpec,
  phase,
  poseOverride,
  accessory = 'aurora_scarf',
  sizePx = 112,
  reducedMotion = false,
  onTap,
  className = '',
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [lookOffset, setLookOffset] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [blinking, setBlinking] = useState<boolean>(false);
  const [viseme, setViseme] = useState<VisemeFrame>({ active: false, openness: 0, viseme: 'closed' });

  // Subscribe to real audio viseme engine
  useEffect(() => {
    return zopaAudioViseme.subscribe(setViseme);
  }, []);

  // Natural autonomous soft eye-blink cadence (does not distort facial geometry)
  useEffect(() => {
    if (reducedMotion || stateSpec.faceMode === 'sleep_closed') return;
    let t1 = 0;
    let t2 = 0;
    const scheduleBlink = () => {
      const waitMs = 2600 + Math.round(Math.random() * 2200);
      t1 = window.setTimeout(() => {
        setBlinking(true);
        t2 = window.setTimeout(() => {
          setBlinking(false);
          scheduleBlink();
        }, 145);
      }, waitMs);
    };
    scheduleBlink();
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [reducedMotion, stateSpec.faceMode]);

  // Smooth pointer eye/head tracking without hijacking drags
  useEffect(() => {
    if (reducedMotion || stateSpec.eyeTrackingGain <= 0.05 || typeof window === 'undefined') {
      setLookOffset({ x: 0, y: 0 });
      return;
    }
    const onMove = (e: PointerEvent) => {
      const el = hostRef.current;
      if (!el) return;
      const r = el.getBoundingClientRect();
      const cx = r.left + r.width / 2;
      const cy = r.top + r.height / 2;
      const nx = Math.max(-1, Math.min(1, (e.clientX - cx) / Math.max(160, window.innerWidth * 0.42)));
      const ny = Math.max(-1, Math.min(1, (e.clientY - cy) / Math.max(160, window.innerHeight * 0.42)));
      setLookOffset({
        x: Number((nx * 4.5 * stateSpec.eyeTrackingGain).toFixed(2)),
        y: Number((ny * 3.0 * stateSpec.eyeTrackingGain).toFixed(2)),
      });
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [reducedMotion, stateSpec.eyeTrackingGain]);

  const effectivePoseKey: ZopaPoseAssetKey =
    poseOverride || (blinking && stateSpec.poseAsset === 'front' ? 'comforting' : stateSpec.poseAsset);
  const imgSrc = ZOPA_POSE_ASSETS[effectivePoseKey] || ZOPA_POSE_ASSETS.idle_wave;

  const bodyTransform = useMemo(() => {
    if (reducedMotion) return 'translate3d(0,0,0) scale(1,1)';
    const talkPulseY = stateSpec.visemeEnabled && viseme.active ? viseme.openness * 0.035 : 0;
    const talkLift = stateSpec.visemeEnabled && viseme.active ? -viseme.openness * 2.5 : 0;
    const tx = lookOffset.x * 0.55;
    const ty = phase.translateY + lookOffset.y * 0.45 + talkLift;
    const rot = phase.rotateDeg + lookOffset.x * 0.7;
    const sx = (phase.scaleX - talkPulseY * 0.4).toFixed(3);
    const sy = (phase.scaleY + talkPulseY).toFixed(3);
    return `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(${sx}, ${sy})`;
  }, [reducedMotion, stateSpec.visemeEnabled, viseme.active, viseme.openness, lookOffset, phase]);

  const particleBadge = useMemo(() => {
    switch (stateSpec.particles) {
      case 'confetti':
        return '✨ 🎉 ⭐';
      case 'hearts':
        return '💙 ✨';
      case 'music_notes':
        return '🎵 🎶';
      case 'lightbulb':
        return '💡';
      case 'zzz':
        return 'Zzz';
      case 'trophy_glow':
        return '🏆 ✨';
      case 'xp_orb':
        return '+XP ✨';
      case 'sparkles':
        return '✨';
      default:
        return '';
    }
  }, [stateSpec.particles]);

  const accessoryBadge = useMemo(() => {
    if (accessory === 'reading_glasses') return '👓';
    if (accessory === 'pearl_crown') return '👑';
    if (accessory === 'aurora_headphones') return '🎧';
    if (accessory === 'explorer_hat') return '🧭';
    if (accessory === 'star_wand') return '🪄';
    return '';
  }, [accessory]);

  return (
    <div
      ref={hostRef}
      data-testid="zopa-living-character"
      data-zopa-anim-state={stateSpec.key}
      data-zopa-anim-id={stateSpec.id}
      data-zopa-viseme={viseme.active ? viseme.viseme : 'closed'}
      onClick={onTap}
      style={{ width: `${sizePx}px`, height: `${sizePx}px` }}
      className={`relative flex select-none items-center justify-center ${className}`}
    >
      {/* Animated layered pose with anticipation, squash & stretch and secondary motion tilt */}
      <div
        style={{
          transform: bodyTransform,
          transition: reducedMotion
            ? 'none'
            : `transform ${Math.max(110, Math.min(420, Math.round(phase.durationMs * 0.55)))}ms cubic-bezier(0.22, 1.25, 0.36, 1)`,
          transformOrigin: '50% 82%',
        }}
        className="relative flex h-full w-full items-center justify-center"
      >
        <img
          src={imgSrc}
          alt={`Zopa (${stateSpec.label_vi})`}
          draggable={false}
          className="h-full w-full object-contain drop-shadow-[0_12px_20px_rgba(37,99,235,0.28)]"
        />

        {/* Real Audio-Driven Lip-Sync / Viseme Indicator near snout when Zopa speaks */}
        {stateSpec.visemeEnabled && viseme.active && (
          <div
            aria-hidden="true"
            style={{
              height: `${Math.max(4, Math.round(4 + viseme.openness * 9))}px`,
              width: `${Math.max(8, Math.round(viseme.viseme === 'oh' ? 9 : 13))}px`,
            }}
            className="pointer-events-none absolute top-[54%] left-[53%] -translate-x-1/2 -translate-y-1/2 rounded-full bg-rose-500/85 ring-2 ring-white/80 transition-all duration-75"
          />
        )}
      </div>

      {/* Contextual Particle / Accessory Accent (subtle, never obscures face) */}
      {particleBadge && !reducedMotion && (
        <span
          aria-hidden="true"
          style={{
            transform: `translate3d(${(lookOffset.x * 0.3).toFixed(1)}px, ${(phase.translateY * 0.35 - 2).toFixed(1)}px, 0) rotate(${(phase.secondarySwayDeg * 0.8).toFixed(1)}deg)`,
          }}
          className="pointer-events-none -top-1 right-0 absolute rounded-full bg-white/90 px-1.5 py-0.5 text-[11px] font-black text-amber-600 shadow-sm dark:bg-slate-900/90 dark:text-amber-300"
        >
          {particleBadge}
        </span>
      )}
      {accessoryBadge && (
        <span
          aria-hidden="true"
          className="pointer-events-none bottom-0 left-0 absolute rounded-full bg-white/90 px-1.5 py-0.5 text-xs shadow-sm dark:bg-slate-900/90"
        >
          {accessoryBadge}
        </span>
      )}
    </div>
  );
};
