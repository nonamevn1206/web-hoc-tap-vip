import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Volume2, VolumeX } from 'lucide-react';
import { zopaBus, type ZopaBusSnapshot } from '../lib/zopaBus';
import { mapBusEventToZolaState, sharedZolaStateMachine, type ZolaStateId } from '../lib/zolaStateMachine';
import { zolaSoundEngine } from '../lib/zolaSoundEngine';
import { ZolaLivingVector } from './ZolaLivingVector';
import type { ZopaMascotClipAction } from './ZopaMascot3D';

export interface ZolaMascotProps {
  busSnap: ZopaBusSnapshot;
  nickname?: string;
  sizePx?: number;
  reducedMotion: boolean;
  onTap?: () => void;
}

const STATE_TO_CARTOON: Record<ZolaStateId, { action: ZopaMascotClipAction; expression: string }> = {
  reduced_motion: { action: 'Idle', expression: 'idle' },
  exam_mode: { action: 'Idle', expression: 'exam_mode' },
  speaking_started: { action: 'Idle', expression: 'speaking' },
  listening_started: { action: 'Idle', expression: 'listening' },
  lesson_complete: { action: 'Jump', expression: 'celebrating' },
  streak_earned: { action: 'Dance', expression: 'streak_earned' },
  correct: { action: 'Jump', expression: 'correct' },
  wrong: { action: 'Idle', expression: 'encouraging' },
  onboarding: { action: 'Wave', expression: 'greeting' },
  tap: { action: 'Wave', expression: 'happy' },
  app_background: { action: 'Sleep', expression: 'sleeping' },
  idle: { action: 'Idle', expression: 'idle' },
};

export const ZolaMascot: React.FC<ZolaMascotProps> = ({
  busSnap,
  nickname = 'ZOLA',
  sizePx = 104,
  reducedMotion,
  onTap,
}) => {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [osReducedMotion, setOsReducedMotion] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false
  );
  const [isBackground, setIsBackground] = useState(
    typeof document !== 'undefined' ? document.visibilityState === 'hidden' : false
  );
  const [sfxEnabled, setSfxEnabled] = useState(() => zolaSoundEngine.isEnabled());
  const [isReadingScroll, setIsReadingScroll] = useState(false);
  const prevStateRef = useRef<string>('idle');
  const scrollTimerRef = useRef<number | null>(null);

  const effectiveReduced = reducedMotion || osReducedMotion;

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setOsReducedMotion(mq.matches);
    setOsReducedMotion(mq.matches);
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);

  useEffect(() => {
    const handleVisibility = () => {
      const hidden = document.visibilityState === 'hidden';
      setIsBackground(hidden);
      if (hidden) zolaSoundEngine.stop();
    };
    document.addEventListener('visibilitychange', handleVisibility);
    return () => document.removeEventListener('visibilitychange', handleVisibility);
  }, []);

  // Reader-awareness: when user scrolls lessons/stories, ZOLA scans eyes calmly like reading alongside
  useEffect(() => {
    if (effectiveReduced || busSnap.strictExam) return;
    const onScroll = () => {
      setIsReadingScroll(true);
      if (scrollTimerRef.current !== null) {
        window.clearTimeout(scrollTimerRef.current);
      }
      scrollTimerRef.current = window.setTimeout(() => setIsReadingScroll(false), 1600);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (scrollTimerRef.current !== null) window.clearTimeout(scrollTimerRef.current);
    };
  }, [effectiveReduced, busSnap.strictExam]);

  const zolaState = useMemo(
    () => mapBusEventToZolaState(busSnap, effectiveReduced, isBackground),
    [busSnap, effectiveReduced, isBackground]
  );

  const presentation = useMemo(
    () => sharedZolaStateMachine.resolvePresentation(zolaState, effectiveReduced, isBackground || busSnap.strictExam),
    [zolaState, effectiveReduced, isBackground, busSnap.strictExam]
  );

  useEffect(() => {
    if (zolaState !== prevStateRef.current) {
      prevStateRef.current = zolaState;
      if (presentation.soundCue && sfxEnabled && !busSnap.strictExam) {
        zolaSoundEngine.playCue(presentation.soundCue);
      }
    }
  }, [zolaState, presentation.soundCue, sfxEnabled, busSnap.strictExam]);

  const handleSpriteTap = () => {
    zolaSoundEngine.unlock();
    if (!sharedZolaStateMachine.canAcceptTap()) return;
    if (sfxEnabled && !busSnap.strictExam) {
      zolaSoundEngine.playCue('tap');
    }
    onTap?.();
  };

  const handleToggleSfx = (e: React.MouseEvent) => {
    e.stopPropagation();
    const next = !sfxEnabled;
    if (next) {
      zopaBus.setSettings({ soundEnabled: true });
    }
    zolaSoundEngine.setEnabled(next);
    setSfxEnabled(next);
    if (next) {
      zolaSoundEngine.playCue('sonic_logo');
    }
  };

  const mapped = STATE_TO_CARTOON[presentation.state] || STATE_TO_CARTOON.idle;

  return (
    <div
      ref={rootRef}
      data-testid="zola-mascot"
      data-zola-state={presentation.state}
      data-zola-reduced-motion={effectiveReduced ? 'true' : 'false'}
      className="relative flex items-center justify-center select-none"
      style={{ width: sizePx, height: sizePx }}
    >
      <ZolaLivingVector
        action={mapped.action}
        expression={mapped.expression}
        accessory={busSnap.aiState === 'listening' ? 'aurora_headphones' : 'aurora_scarf'}
        compact
        size={sizePx}
        reducedMotion={effectiveReduced}
        strictExam={busSnap.strictExam}
        scanReading={isReadingScroll && presentation.state === 'idle'}
        nickname={nickname}
        onInteract={handleSpriteTap}
      />

      {!busSnap.strictExam && sizePx >= 80 && (
        <button
          type="button"
          data-zopa-action="zola-sfx-toggle"
          aria-label={sfxEnabled ? 'Tắt âm thanh ZOLA' : 'Bật âm thanh ZOLA'}
          title={sfxEnabled ? 'Tắt âm thanh ZOLA' : 'Bật âm thanh ZOLA'}
          onClick={handleToggleSfx}
          className="absolute -left-3 -top-3 z-30 flex h-11 w-11 items-center justify-center rounded-full bg-transparent text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-emerald-300"
        >
          <span className="flex h-6 w-6 items-center justify-center rounded-full border border-emerald-200/90 bg-white/95 shadow-xs transition-colors hover:bg-emerald-50 dark:border-emerald-800/80 dark:bg-slate-900/95">
            {sfxEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
          </span>
        </button>
      )}
    </div>
  );
};

export default ZolaMascot;
