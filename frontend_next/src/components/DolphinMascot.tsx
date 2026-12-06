import React, { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type {
  DolphinHat,
  DolphinMascotController,
  DolphinMascotState,
  DolphinPose,
  DolphinQuality,
} from '../lib/dolphinMascotController';

export type { DolphinHat, DolphinMascotState, DolphinPose, DolphinQuality };

export interface DolphinMascotHandle {
  setPose: (pose: DolphinPose) => void;
  setHat: (hat: DolphinHat) => void;
  cycleHat: () => DolphinHat;
  toggleGlasses: (force?: boolean) => boolean;
  toggleBall: (force?: boolean) => boolean;
  setQuality: (q: DolphinQuality) => void;
  getState: () => DolphinMascotState;
}

export interface DolphinMascotProps {
  pose?: DolphinPose;
  hat?: DolphinHat;
  glasses?: boolean;
  ball?: boolean;
  quality?: DolphinQuality;
  reducedMotion?: boolean;
  showDemoControls?: boolean;
  registerGlobalBridge?: boolean;
  persistPrefs?: boolean;
  width?: number | string;
  height?: number | string;
  interactiveClick?: boolean;
  enable3d?: boolean;
  className?: string;
  onStateChange?: (state: DolphinMascotState) => void;
}

export const MASCOT_PREFS_STORAGE_KEY = 'zopa_mascot_prefs_v1';

interface StoredMascotPrefs {
  hat?: DolphinHat;
  glasses?: boolean;
  ball?: boolean;
  quality?: DolphinQuality;
}

export function loadStoredMascotPrefs(): StoredMascotPrefs {
  if (typeof window === 'undefined') return {};
  try {
    const raw = window.localStorage.getItem(MASCOT_PREFS_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredMascotPrefs) : {};
  } catch {
    return {};
  }
}

export function saveStoredMascotPrefs(next: StoredMascotPrefs): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(MASCOT_PREFS_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // ignore storage quota errors
  }
}

declare global {
  interface Window {
    DolphinMascot?: DolphinMascotHandle;
  }
}

const POSE_BUTTONS: Array<{ id: DolphinPose; label: string }> = [
  { id: 'wave', label: '👋 Vẫy chào' },
  { id: 'flip', label: '🐬 Nhào lộn' },
  { id: 'playBall', label: '🏐 Tâng bóng' },
  { id: 'thinking', label: '🤔 Suy nghĩ' },
  { id: 'sleep', label: '😴 Ngủ gật' },
  { id: 'idle', label: '✨ Bơi thư giãn' },
];

export const DolphinMascot = forwardRef<DolphinMascotHandle, DolphinMascotProps>(
  (
    {
      pose = 'idle',
      hat,
      glasses,
      ball,
      quality,
      reducedMotion = false,
      showDemoControls = false,
      registerGlobalBridge = true,
      persistPrefs = true,
      width = '100%',
      height = 240,
      interactiveClick = true,
      enable3d = false,
      className = '',
      onStateChange,
    },
    ref
  ) => {
    const stored = persistPrefs ? loadStoredMascotPrefs() : {};
    const wrapRef = useRef<HTMLDivElement | null>(null);
    const ctrlRef = useRef<DolphinMascotController | null>(null);
    const [webglUnavailable, setWebglUnavailable] = useState(false);
    const [active3d, setActive3d] = useState(Boolean(enable3d));

    const [viewState, setViewState] = useState<DolphinMascotState>({
      pose,
      hat: hat ?? stored.hat ?? 'none',
      glasses: typeof glasses === 'boolean' ? glasses : Boolean(stored.glasses),
      ball: typeof ball === 'boolean' ? ball : Boolean(stored.ball),
      quality: quality ?? stored.quality ?? 'high',
      reducedMotion,
      webglActive: Boolean(enable3d),
    });

    const handleStateSync = useCallback(
      (next: DolphinMascotState) => {
        setViewState(next);
        if (persistPrefs) {
          saveStoredMascotPrefs({
            hat: next.hat,
            glasses: next.glasses,
            ball: next.ball,
            quality: next.quality,
          });
        }
        onStateChange?.(next);
      },
      [onStateChange, persistPrefs]
    );

    useEffect(() => {
      setActive3d(Boolean(enable3d));
    }, [enable3d]);

    useEffect(() => {
      if (!active3d) {
        ctrlRef.current?.dispose();
        ctrlRef.current = null;
        return;
      }
      const container = wrapRef.current;
      if (!container) return;
      let cancelled = false;

      void import('../lib/dolphinMascotController')
        .then(({ mountDolphinMascotController }) =>
          mountDolphinMascotController({
            container,
            initialPose: pose,
            initialHat: hat ?? stored.hat ?? 'none',
            initialGlasses: typeof glasses === 'boolean' ? glasses : Boolean(stored.glasses),
            initialBall: typeof ball === 'boolean' ? ball : Boolean(stored.ball),
            quality: quality ?? stored.quality ?? 'high',
            reducedMotion,
            interactiveClick,
            onStateChange: handleStateSync,
            onWebGLUnavailable: () => setWebglUnavailable(true),
          })
        )
        .then((ctrl) => {
          if (cancelled) {
            ctrl.dispose();
            return;
          }
          ctrlRef.current = ctrl;
        })
        .catch(() => {
          if (!cancelled) setWebglUnavailable(true);
        });

      return () => {
        cancelled = true;
        ctrlRef.current?.dispose();
        ctrlRef.current = null;
      };
      // Mount 3D rig only when explicitly enabled
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [active3d]);

    useEffect(() => {
      ctrlRef.current?.setPose(pose);
    }, [pose]);

    useEffect(() => {
      if (hat !== undefined) ctrlRef.current?.setHat(hat);
    }, [hat]);

    useEffect(() => {
      if (typeof glasses === 'boolean') ctrlRef.current?.toggleGlasses(glasses);
    }, [glasses]);

    useEffect(() => {
      if (typeof ball === 'boolean') ctrlRef.current?.toggleBall(ball);
    }, [ball]);

    useEffect(() => {
      if (quality) ctrlRef.current?.setQuality(quality);
    }, [quality]);

    useEffect(() => {
      ctrlRef.current?.setReducedMotion(reducedMotion);
    }, [reducedMotion]);

    const api = React.useMemo<DolphinMascotHandle>(
      () => ({
        setPose: (p) => ctrlRef.current?.setPose(p),
        setHat: (h) => ctrlRef.current?.setHat(h),
        cycleHat: () => ctrlRef.current?.cycleHat() ?? 'none',
        toggleGlasses: (f) => ctrlRef.current?.toggleGlasses(f) ?? false,
        toggleBall: (f) => ctrlRef.current?.toggleBall(f) ?? false,
        setQuality: (q) => ctrlRef.current?.setQuality(q),
        getState: () => ctrlRef.current?.getState() ?? viewState,
      }),
      [viewState]
    );

    useImperativeHandle(ref, () => api, [api]);

    useEffect(() => {
      if (!registerGlobalBridge || typeof window === 'undefined') return;
      window.DolphinMascot = api;
      return () => {
        if (window.DolphinMascot === api) {
          delete window.DolphinMascot;
        }
      };
    }, [api, registerGlobalBridge]);

    return (
      <div className={`flex flex-col items-center ${className}`} data-testid="dolphin-mascot-widget">
        <div
          ref={wrapRef}
          style={{ width, height }}
          className="relative flex items-center justify-center overflow-hidden"
          title="Trợ lý Zopa"
        >
          {(!active3d || webglUnavailable) && (
            <div
              data-testid="dolphin-mascot-fallback"
              className="flex h-full w-full flex-col items-center justify-center rounded-2xl bg-[#edf4ff] p-2 text-center dark:bg-[#17263b]"
            >
              <img
                src="/assets/brand/zopa-official-avatar.png"
                alt="Zopa linh vật chính thức"
                className="h-full max-h-[84%] w-auto object-contain drop-shadow-sm"
                loading="lazy"
              />
            </div>
          )}
        </div>

        {showDemoControls && (
          <div
            data-testid="dolphin-demo-controls"
            className="mt-2 flex flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-[#e1e7ef] bg-white p-2.5 dark:border-[#30425d] dark:bg-[#17263b]"
          >
            <button
              type="button"
              onClick={() => setActive3d((v) => !v)}
              className={`rounded-full px-3 py-1 text-[11px] font-bold transition ${
                active3d
                  ? 'bg-[#1761e6] text-white'
                  : 'bg-[#edf4ff] text-[#1761e6] hover:bg-blue-100 dark:bg-[#203a61] dark:text-blue-200'
              }`}
            >
              {active3d ? 'Dùng ảnh 2D chính thức' : 'Xem thử 3D (WebGL)'}
            </button>
            {POSE_BUTTONS.map((btn) => (
              <button
                key={btn.id}
                type="button"
                data-mascot-pose={btn.id}
                onClick={() => api.setPose(btn.id)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-bold transition ${
                  viewState.pose === btn.id
                    ? 'bg-sky-500 text-white shadow-sm'
                    : 'bg-sky-500/10 text-sky-900 hover:bg-sky-500/20 dark:text-sky-100'
                }`}
              >
                {btn.label}
              </button>
            ))}
            <button
              type="button"
              data-mascot-action="cycleHat"
              onClick={() => api.cycleHat()}
              className="rounded-full bg-amber-500/15 px-2.5 py-1 text-[11px] font-bold text-amber-800 hover:bg-amber-500/25 dark:text-amber-200"
            >
              👑 Mũ: {viewState.hat}
            </button>
            <button
              type="button"
              data-mascot-action="toggleGlasses"
              onClick={() => api.toggleGlasses()}
              className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                viewState.glasses ? 'bg-pink-500 text-white' : 'bg-pink-500/15 text-pink-800 dark:text-pink-200'
              }`}
            >
              ⭐ Kính sao
            </button>
            <button
              type="button"
              data-mascot-action="toggleBall"
              onClick={() => api.toggleBall()}
              className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                viewState.ball ? 'bg-emerald-500 text-white' : 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-200'
              }`}
            >
              🎈 Bóng biển
            </button>
            <button
              type="button"
              data-mascot-action="toggleQuality"
              onClick={() => api.setQuality(viewState.quality === 'high' ? 'low' : 'high')}
              className="rounded-full bg-slate-500/15 px-2.5 py-1 font-mono text-[10px] font-bold text-[var(--glass-text-secondary)]"
            >
              Q:{viewState.quality}
            </button>
          </div>
        )}
      </div>
    );
  }
);

DolphinMascot.displayName = 'DolphinMascot';
export default DolphinMascot;
