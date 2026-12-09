import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Volume2, VolumeX } from 'lucide-react';
import { zopaBus, type ZopaBusSnapshot } from '../lib/zopaBus';
import { mapBusEventToZolaState, sharedZolaStateMachine } from '../lib/zolaStateMachine';
import { zolaSoundEngine } from '../lib/zolaSoundEngine';

export interface ZolaMascotProps {
  busSnap: ZopaBusSnapshot;
  nickname?: string;
  sizePx?: number;
  reducedMotion: boolean;
  onTap?: () => void;
}

export const ZolaMascot: React.FC<ZolaMascotProps> = ({
  busSnap,
  nickname = 'ZOLA',
  sizePx = 104,
  reducedMotion,
  onTap,
}) => {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [isVisibleOnScreen, setIsVisibleOnScreen] = useState(true);
  const [osReducedMotion, setOsReducedMotion] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false
  );
  const [isBackground, setIsBackground] = useState(
    typeof document !== 'undefined' ? document.visibilityState === 'hidden' : false
  );
  const [sfxEnabled, setSfxEnabled] = useState(() => zolaSoundEngine.isEnabled());
  const prevStateRef = useRef<string>('idle');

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

  useEffect(() => {
    const el = rootRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) setIsVisibleOnScreen(entry.isIntersecting);
      },
      { threshold: 0.05 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const zolaState = useMemo(
    () => mapBusEventToZolaState(busSnap, effectiveReduced, isBackground),
    [busSnap, effectiveReduced, isBackground]
  );

  const paused = isBackground || !isVisibleOnScreen || busSnap.strictExam;
  const presentation = useMemo(
    () => sharedZolaStateMachine.resolvePresentation(zolaState, effectiveReduced, paused),
    [zolaState, effectiveReduced, paused]
  );

  useEffect(() => {
    if (zolaState !== prevStateRef.current) {
      prevStateRef.current = zolaState;
      if (presentation.soundCue && sfxEnabled) {
        zolaSoundEngine.playCue(presentation.soundCue);
      }
    }
  }, [zolaState, presentation.soundCue, sfxEnabled]);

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

  return (
    <div
      ref={rootRef}
      data-testid="zola-mascot"
      data-zola-state={presentation.state}
      data-zola-reduced-motion={effectiveReduced ? 'true' : 'false'}
      className="relative flex items-center justify-center select-none"
      style={{ width: sizePx, height: sizePx }}
      onClick={handleSpriteTap}
    >
      <img
        src={presentation.imageSrc}
        alt={`${nickname} — ${presentation.caption}`}
        width={sizePx}
        height={sizePx}
        loading="eager"
        decoding="async"
        draggable={false}
        onError={(e) => {
          const img = e.currentTarget;
          if (!img.dataset.fallbackUsed) {
            img.dataset.fallbackUsed = '1';
            img.src = '/assets/zola/zola_minimal_icon.svg';
          }
        }}
        className="h-full w-full rounded-xl object-contain drop-shadow-[0_6px_14px_rgba(32,129,98,0.22)]"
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
