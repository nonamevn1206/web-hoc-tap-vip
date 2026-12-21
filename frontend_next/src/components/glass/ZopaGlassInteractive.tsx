import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, ListMusic, Pause, Play, SkipBack, SkipForward, Volume2, X } from 'lucide-react';
import { usePrefersReducedMotion } from '../../lib/motion';
import {
  createVelocityTracker,
  resolveMomentumSnapIndex,
  rubberBand,
  triggerHaptic,
} from './zopaGestures';
import { GlassLens, GlassSurface } from './ZopaGlassOpticsPrimitives';

export interface GlassTabBarItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  onSelect: () => void;
}

export interface GlassTabBarProps {
  items: GlassTabBarItem[];
  activeId: string;
  compact?: boolean;
  rightSlot?: React.ReactNode;
  className?: string;
}

/**
 * Interactive Liquid Glass Tab Bar (iOS 26 Photos / Album style).
 * Uses CSS Grid equal columns + ResizeObserver offset measurement so GlassLens
 * centers identically (<= 1px) over the active tab, while tracking pointer drags
 * smoothly via GPU translate3d and snapping via spring velocity on release.
 */
export const GlassTabBar: React.FC<GlassTabBarProps> = ({
  items,
  activeId,
  compact = false,
  rightSlot,
  className = '',
}) => {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const lensWrapperRef = useRef<HTMLDivElement | null>(null);
  const lensMirrorRef = useRef<HTMLDivElement | null>(null);
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const trackerRef = useRef(createVelocityTracker());
  const activeIdx = Math.max(0, items.findIndex((it) => it.id === activeId));
  const count = Math.max(1, items.length);

  const [dragging, setDragging] = useState(false);
  const [lifted, setLifted] = useState(false);
  const [velocityX, setVelocityX] = useState(0);
  const [lensBox, setLensBox] = useState<{ left: number; width: number; trackWidth: number }>({
    left: 0,
    width: 72,
    trackWidth: 360,
  });
  const suppressClickRef = useRef(false);
  const rafMoveRef = useRef<number>(0);
  const itemsRef = useRef(items);
  itemsRef.current = items;
  const activeIdxRef = useRef(activeIdx);
  activeIdxRef.current = activeIdx;
  const startPtrRef = useRef<{
    x: number;
    y: number;
    startLeft: number;
    active: boolean;
    moved: boolean;
    latestLeft: number | null;
    latestVx: number;
  }>({
    x: 0,
    y: 0,
    startLeft: 0,
    active: false,
    moved: false,
    latestLeft: null,
    latestVx: 0,
  });

  const measureSlotGeometry = useCallback(() => {
    const track = trackRef.current;
    const btn = buttonRefs.current[activeIdx];
    if (!track) return { left: 0, width: 72, trackWidth: 320, slotWidth: 64 };
    const trackWidth = track.clientWidth || track.getBoundingClientRect().width || 320;
    const slotWidth = trackWidth / count;
    if (btn) {
      return {
        left: btn.offsetLeft,
        width: btn.offsetWidth || slotWidth,
        trackWidth,
        slotWidth,
      };
    }
    return {
      left: activeIdx * slotWidth,
      width: slotWidth,
      trackWidth,
      slotWidth,
    };
  }, [activeIdx, count]);
  const measureRef = useRef(measureSlotGeometry);
  measureRef.current = measureSlotGeometry;

  const applyDomLensX = useCallback((leftPx: number, instant: boolean) => {
    const wrap = lensWrapperRef.current;
    const mir = lensMirrorRef.current;
    const trans = instant
      ? 'none'
      : 'transform 320ms cubic-bezier(0.22, 1.18, 0.36, 1), width 260ms cubic-bezier(0.22, 1, 0.36, 1)';
    if (wrap) {
      wrap.style.transition = trans;
      wrap.style.transform = `translate3d(${leftPx.toFixed(2)}px, 0, 0)`;
    }
    if (mir) {
      mir.style.transition = trans;
      mir.style.transform = `translate3d(${(-leftPx).toFixed(2)}px, 0, 0)`;
    }
  }, []);

  useLayoutEffect(() => {
    const update = () => {
      const g = measureSlotGeometry();
      setLensBox((prev) =>
        Math.abs(prev.left - g.left) < 0.5 &&
        Math.abs(prev.width - g.width) < 0.5 &&
        Math.abs(prev.trackWidth - g.trackWidth) < 0.5
          ? prev
          : { left: g.left, width: g.width, trackWidth: g.trackWidth }
      );
      if (!startPtrRef.current.active) {
        applyDomLensX(g.left, false);
      }
    };
    update();
    void document.fonts?.ready?.then?.(update);
    const track = trackRef.current;
    if (!track || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(update);
    ro.observe(track);
    return () => ro.disconnect();
  }, [measureSlotGeometry, applyDomLensX]);

  // Reset transient drag coordinates cleanly if tab changes programmatically or window blurs
  useEffect(() => {
    cancelAnimationFrame(rafMoveRef.current);
    setDragging(false);
    setLifted(false);
    setVelocityX(0);
    startPtrRef.current.active = false;
    startPtrRef.current.moved = false;
    startPtrRef.current.latestLeft = null;
    startPtrRef.current.latestVx = 0;
    const g = measureRef.current();
    applyDomLensX(g.left, false);
  }, [activeId, applyDomLensX]);

  const commitRelease = useCallback(
    (clientX: number, cancelled: boolean) => {
      if (!startPtrRef.current.active) return;
      cancelAnimationFrame(rafMoveRef.current);
      const wasMoved = startPtrRef.current.moved;
      const latestLeft = startPtrRef.current.latestLeft;
      const latestVx = startPtrRef.current.latestVx;
      startPtrRef.current.active = false;
      startPtrRef.current.moved = false;
      startPtrRef.current.latestLeft = null;
      startPtrRef.current.latestVx = 0;
      setLifted(false);

      if (cancelled) {
        setDragging(false);
        setVelocityX(0);
        applyDomLensX(measureRef.current().left, false);
        return;
      }

      const { trackWidth, slotWidth } = measureRef.current();
      const trackLeft = trackRef.current?.getBoundingClientRect().left ?? 0;
      const curIdx = activeIdxRef.current;
      let targetIdx = curIdx;
      if (wasMoved && latestLeft !== null) {
        targetIdx = resolveMomentumSnapIndex(latestLeft, latestVx * 0.25, slotWidth, count);
        suppressClickRef.current = true;
        window.setTimeout(() => {
          suppressClickRef.current = false;
        }, 80);
      } else {
        const relX = Math.max(0, Math.min(trackWidth - 1, clientX - trackLeft));
        targetIdx = Math.max(0, Math.min(count - 1, Math.floor(relX / Math.max(1, slotWidth))));
        suppressClickRef.current = true;
        window.setTimeout(() => {
          suppressClickRef.current = false;
        }, 80);
      }

      setDragging(false);
      setVelocityX(0);
      triggerHaptic(6);
      const targetBtn = buttonRefs.current[targetIdx];
      applyDomLensX(targetBtn ? targetBtn.offsetLeft : targetIdx * slotWidth, false);
      itemsRef.current[targetIdx]?.onSelect();
    },
    [count, applyDomLensX]
  );

  useEffect(() => {
    const onWinMove = (e: PointerEvent) => {
      if (!startPtrRef.current.active) return;
      const dx = e.clientX - startPtrRef.current.x;
      const dy = e.clientY - startPtrRef.current.y;
      if (!startPtrRef.current.moved && Math.abs(dx) > 5 && Math.abs(dx) >= Math.abs(dy) * 0.65) {
        startPtrRef.current.moved = true;
        setDragging(true);
        triggerHaptic(8);
      }
      if (!startPtrRef.current.moved) return;
      trackerRef.current.push(e.clientX, e.clientY);
      const { trackWidth, width } = measureRef.current();
      const raw = e.clientX - (trackRef.current?.getBoundingClientRect().left ?? 0) - width / 2;
      const maxLeft = Math.max(0, trackWidth - width);
      const clamped =
        raw < 0 ? rubberBand(raw, 18, 0.32) : raw > maxLeft ? maxLeft + rubberBand(raw - maxLeft, 18, 0.32) : raw;
      const vx = trackerRef.current.getVelocity().vx;
      startPtrRef.current.latestLeft = clamped;
      startPtrRef.current.latestVx = vx;
      cancelAnimationFrame(rafMoveRef.current);
      rafMoveRef.current = requestAnimationFrame(() => {
        applyDomLensX(clamped, true);
      });
    };
    const onWinUp = (e: PointerEvent) => {
      if (startPtrRef.current.active) {
        commitRelease(e.clientX, false);
      }
    };
    const onWinCancel = (e: PointerEvent) => {
      if (startPtrRef.current.active) {
        commitRelease(e.clientX, true);
      }
    };
    const onBlur = () => {
      if (startPtrRef.current.active) {
        commitRelease(startPtrRef.current.x, true);
      }
    };
    window.addEventListener('pointermove', onWinMove, { passive: true });
    window.addEventListener('pointerup', onWinUp);
    window.addEventListener('pointercancel', onWinCancel);
    window.addEventListener('blur', onBlur);
    return () => {
      cancelAnimationFrame(rafMoveRef.current);
      window.removeEventListener('pointermove', onWinMove);
      window.removeEventListener('pointerup', onWinUp);
      window.removeEventListener('pointercancel', onWinCancel);
      window.removeEventListener('blur', onBlur);
    };
  }, [commitRelease, applyDomLensX]);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    const g = measureSlotGeometry();
    trackerRef.current.reset(e.clientX, e.clientY);
    startPtrRef.current = {
      x: e.clientX,
      y: e.clientY,
      startLeft: g.left,
      active: true,
      moved: false,
      latestLeft: g.left,
      latestVx: 0,
    };
    setLifted(true);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      items[(activeIdx + 1) % count]?.onSelect();
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      items[(activeIdx - 1 + count) % count]?.onSelect();
    }
  };

  const activeLeft = lensBox.left;
  const activeWidth = lensBox.width;
  const trackWidthPx = lensBox.trackWidth;

  return (
    <div
      data-glass-primitive="tab-bar"
      data-testid="zopaglass-tab-bar"
      className={`pointer-events-auto flex items-center gap-2 ${className}`}
    >
      <GlassSurface
        level={3}
        rounded="rounded-full"
        radiusPx={32}
        bevelDepth={14}
        refractionScale={dragging || lifted ? 22 : 13}
        aberration={dragging ? 2.2 : 1.0}
        className={`zopa-ios-tabbar min-w-0 flex-1 px-[5px] transition-all duration-200 ${
          compact ? 'py-[3px]' : 'py-[4px]'
        }`}
      >
        <div
          ref={trackRef}
          role="tablist"
          aria-label="Thanh điều hướng nhanh di động"
          tabIndex={0}
          onKeyDown={handleKeyDown}
          onPointerDown={handlePointerDown}
          data-no-swipe="true"
          data-dragging={dragging ? 'true' : 'false'}
          style={{ gridTemplateColumns: `repeat(${count}, minmax(0, 1fr))` }}
          className="relative grid touch-none select-none items-center"
        >
          {/* Base crisp iOS 26 tab track */}
          {items.map((tab, idx) => {
            const Icon = tab.icon;
            const active = tab.id === activeId;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  buttonRefs.current[idx] = el;
                }}
                role="tab"
                type="button"
                aria-selected={active}
                data-tab-id={tab.id}
                onClick={() => {
                  if (!suppressClickRef.current && !dragging) tab.onSelect();
                }}
                className={`relative z-[1] flex min-h-[50px] min-w-0 flex-col items-center justify-center gap-[3px] rounded-full px-0.5 py-[6px] text-[10px] font-semibold leading-none tracking-[-0.01em] transition-opacity duration-150 ${
                  active && !dragging
                    ? 'opacity-0'
                    : 'text-[#1c263a]/75 opacity-90 dark:text-slate-300/85'
                }`}
              >
                <Icon className="h-[19px] w-[19px] shrink-0 stroke-[1.85]" />
                {!compact && <span className="whitespace-nowrap">{tab.label}</span>}
              </button>
            );
          })}

          {/* iOS 26 Liquid Glass Active Lens Capsule */}
          <div
            ref={lensWrapperRef}
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-[1px] left-0 z-[5] overflow-hidden rounded-full"
            style={{
              width: `${activeWidth}px`,
              transform: `translate3d(${activeLeft}px, 0, 0)`,
              transition:
                'transform 320ms cubic-bezier(0.22, 1.18, 0.36, 1), width 260ms cubic-bezier(0.22, 1, 0.36, 1)',
            }}
          >
            <GlassLens
              lifted={lifted || dragging}
              stretching={velocityX}
              className="zopa-ios-tab-lens absolute inset-0 h-full w-full"
            />
            <div
              ref={lensMirrorRef}
              className="absolute inset-y-0 left-0 z-[6] grid items-center"
              style={{
                width: `${trackWidthPx}px`,
                gridTemplateColumns: `repeat(${count}, minmax(0, 1fr))`,
                transform: `translate3d(${-activeLeft}px, 0, 0)`,
                transition: 'transform 320ms cubic-bezier(0.22, 1.18, 0.36, 1)',
              }}
            >
              {items.map((tab) => {
                const Icon = tab.icon;
                return (
                  <div
                    key={`lens-${tab.id}`}
                    className="flex min-h-[48px] min-w-0 flex-col items-center justify-center gap-[3px] px-0.5 py-[5px] text-[10px] font-bold leading-none tracking-[-0.01em] text-[var(--fl-accent,#1463e8)] dark:text-white"
                    style={{
                      transform: lifted || dragging ? 'scale(1.07)' : 'scale(1)',
                      transition: 'transform 160ms cubic-bezier(0.22, 1, 0.36, 1)',
                    }}
                  >
                    <Icon className="h-[19px] w-[19px] shrink-0 stroke-[2.2]" />
                    {!compact && <span className="whitespace-nowrap">{tab.label}</span>}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </GlassSurface>
      {rightSlot}
    </div>
  );
};

export interface SegmentedOption<T extends string = string> {
  id: T;
  label: string;
  badge?: string | number;
}

export interface GlassSegmentedControlProps<T extends string = string> {
  options: SegmentedOption<T>[];
  value: T;
  onChange: (next: T) => void;
  className?: string;
}

export function GlassSegmentedControl<T extends string = string>({
  options,
  value,
  onChange,
  className = '',
}: GlassSegmentedControlProps<T>): React.ReactElement {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const activeIdx = Math.max(0, options.findIndex((o) => o.id === value));
  const [dragLeftPx, setDragLeftPx] = useState<number | null>(null);
  const draggingRef = useRef(false);
  const count = Math.max(1, options.length);

  return (
    <div
      ref={trackRef}
      role="tablist"
      data-glass-primitive="segmented-control"
      data-no-swipe="true"
      onPointerDown={(e) => {
        if (!trackRef.current) return;
        const r = trackRef.current.getBoundingClientRect();
        const slotW = r.width / count;
        draggingRef.current = true;
        setDragLeftPx(Math.max(0, Math.min(r.width - slotW, e.clientX - r.left - slotW / 2)));
        try {
          e.currentTarget.setPointerCapture(e.pointerId);
        } catch {
          // ignore
        }
      }}
      onPointerMove={(e) => {
        if (!draggingRef.current || !trackRef.current) return;
        const r = trackRef.current.getBoundingClientRect();
        const slotW = r.width / count;
        setDragLeftPx(Math.max(0, Math.min(r.width - slotW, e.clientX - r.left - slotW / 2)));
      }}
      onPointerUp={(e) => {
        if (!draggingRef.current || !trackRef.current) return;
        draggingRef.current = false;
        const r = trackRef.current.getBoundingClientRect();
        const slotW = r.width / count;
        const idx = Math.max(0, Math.min(count - 1, Math.floor((e.clientX - r.left) / Math.max(1, slotW))));
        setDragLeftPx(null);
        onChange(options[idx].id);
      }}
      onPointerCancel={() => {
        draggingRef.current = false;
        setDragLeftPx(null);
      }}
      className={`zopa-liquid-surface relative inline-flex w-full touch-none select-none items-center rounded-full p-1 ${className}`}
    >
      <div
        className="pointer-events-none absolute inset-y-1 z-0"
        style={{
          left: dragLeftPx !== null ? `${dragLeftPx + 4}px` : `calc(${(activeIdx * 100) / count}% + 4px)`,
          width: `calc(${100 / count}% - 8px)`,
          transition: dragLeftPx !== null ? 'none' : 'left 240ms cubic-bezier(0.22, 1, 0.36, 1)',
        }}
      >
        <GlassLens lifted={dragLeftPx !== null} className="h-full w-full" />
      </div>
      {options.map((opt) => {
        const active = opt.id === value;
        return (
          <button
            key={opt.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(opt.id)}
            className={`relative z-10 flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-extrabold transition-colors ${
              active ? 'text-[var(--blue)] dark:text-sky-200' : 'text-[var(--muted)]'
            }`}
          >
            <span className="truncate">{opt.label}</span>
            {opt.badge !== undefined && (
              <span className="rounded-full bg-indigo-500/15 px-1.5 py-0.5 font-mono text-[10px]">
                {opt.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export interface GlassSliderProps {
  value: number;
  min?: number;
  max?: number;
  step?: number;
  onChange: (next: number) => void;
  ariaLabel?: string;
  className?: string;
}

export const GlassSlider: React.FC<GlassSliderProps> = ({
  value,
  min = 0,
  max = 100,
  step = 0.1,
  onChange,
  ariaLabel = 'Thanh trượt',
  className = '',
}) => {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const span = Math.max(1e-6, max - min);
  const pct = Math.max(0, Math.min(100, ((value - min) / span) * 100));

  const updateFromClientX = (clientX: number) => {
    const r = trackRef.current?.getBoundingClientRect();
    if (!r || r.width <= 0) return;
    const ratio = Math.max(0, Math.min(1, (clientX - r.left) / r.width));
    const raw = min + ratio * span;
    const snapped = Math.round(raw / step) * step;
    onChange(Math.max(min, Math.min(max, Number(snapped.toFixed(3)))));
  };

  return (
    <div
      ref={trackRef}
      role="slider"
      tabIndex={0}
      aria-label={ariaLabel}
      aria-valuemin={min}
      aria-valuemax={max}
      aria-valuenow={Number(value.toFixed(2))}
      data-glass-primitive="slider"
      data-no-swipe="true"
      onPointerDown={(e) => {
        setDragging(true);
        updateFromClientX(e.clientX);
        try {
          e.currentTarget.setPointerCapture(e.pointerId);
        } catch {
          // ignore
        }
      }}
      onPointerMove={(e) => {
        if (dragging) updateFromClientX(e.clientX);
      }}
      onPointerUp={(e) => {
        if (dragging) {
          updateFromClientX(e.clientX);
          setDragging(false);
        }
      }}
      onPointerCancel={() => setDragging(false)}
      onKeyDown={(e) => {
        const delta = Math.max(step, span / 20);
        if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
          e.preventDefault();
          onChange(Math.min(max, value + delta));
        } else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
          e.preventDefault();
          onChange(Math.max(min, value - delta));
        }
      }}
      className={`relative flex h-8 w-full touch-none select-none items-center cursor-pointer ${className}`}
    >
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-500/25">
        <div
          className="h-full rounded-full bg-gradient-to-r from-sky-400 to-indigo-500"
          style={{ width: `${pct}%` }}
        />
      </div>
      <div
        className={`pointer-events-none absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full transition-all duration-150 ${
          dragging ? 'h-6 w-9 scale-110' : 'h-4 w-5'
        }`}
        style={{ left: `${pct}%` }}
      >
        <GlassLens lifted={dragging} className="h-full w-full" />
      </div>
    </div>
  );
};

export interface GlassSwitchProps {
  checked: boolean;
  onChange: (next: boolean) => void;
  ariaLabel: string;
  disabled?: boolean;
}

export const GlassSwitch: React.FC<GlassSwitchProps> = ({
  checked,
  onChange,
  ariaLabel,
  disabled = false,
}) => (
  <button
    type="button"
    role="switch"
    aria-checked={checked}
    aria-label={ariaLabel}
    disabled={disabled}
    data-glass-primitive="switch"
    onClick={() => {
      triggerHaptic(6);
      onChange(!checked);
    }}
    className={`zopa-focus-ring relative inline-flex h-8 w-14 shrink-0 items-center rounded-full border p-1 transition-colors disabled:opacity-50 ${
      checked
        ? 'border-emerald-400/70 bg-emerald-500/85'
        : 'border-slate-300/80 bg-slate-300/60 dark:border-slate-600 dark:bg-slate-700/70'
    }`}
  >
    <span
      className="h-6 w-7 rounded-full transition-transform duration-200"
      style={{ transform: checked ? 'translateX(20px)' : 'translateX(0px)' }}
    >
      <GlassLens className="h-full w-full" />
    </span>
  </button>
);

export interface GlassBottomSheetProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxHeightClass?: string;
}

export const GlassBottomSheet: React.FC<GlassBottomSheetProps> = ({
  open,
  title,
  onClose,
  children,
  maxHeightClass = 'max-h-[85dvh]',
}) => {
  const reduced = usePrefersReducedMotion();
  const [dragY, setDragY] = useState(0);
  const startYRef = useRef(0);
  const trackerRef = useRef(createVelocityTracker());
  const draggingRef = useRef(false);

  useEffect(() => {
    if (!open) {
      setDragY(0);
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      data-glass-primitive="bottom-sheet"
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 backdrop-blur-sm sm:items-center sm:p-4"
      onClick={onClose}
    >
      <GlassSurface
        level={3}
        rounded="rounded-t-3xl sm:rounded-3xl"
        radiusPx={24}
        bevelDepth={16}
        onClick={(e) => e.stopPropagation()}
        style={{
          transform: dragY ? `translateY(${dragY}px)` : undefined,
          transition: draggingRef.current || reduced ? 'none' : 'transform 220ms cubic-bezier(0.22, 1, 0.36, 1)',
        }}
        className={`relative z-10 flex w-full max-w-xl flex-col overflow-hidden bg-white/90 p-4 pb-[max(1rem,env(safe-area-inset-bottom))] dark:bg-slate-900/92 ${maxHeightClass}`}
      >
        {/* Drag Handle */}
        <div
          data-no-swipe="true"
          onPointerDown={(e) => {
            draggingRef.current = true;
            startYRef.current = e.clientY;
            trackerRef.current.reset(e.clientX, e.clientY);
            try {
              e.currentTarget.setPointerCapture(e.pointerId);
            } catch {
              // ignore
            }
          }}
          onPointerMove={(e) => {
            if (!draggingRef.current) return;
            trackerRef.current.push(e.clientX, e.clientY);
            const dy = e.clientY - startYRef.current;
            setDragY(dy < 0 ? rubberBand(dy, 28, 0.3) : dy);
          }}
          onPointerUp={() => {
            if (!draggingRef.current) return;
            draggingRef.current = false;
            const { vy } = trackerRef.current.getVelocity();
            if (dragY > 110 || vy > 0.65) {
              setDragY(0);
              onClose();
            } else {
              setDragY(0);
            }
          }}
          onPointerCancel={() => {
            draggingRef.current = false;
            setDragY(0);
          }}
          className="mb-2 flex touch-none cursor-grab flex-col items-center gap-2 pt-0.5 active:cursor-grabbing"
        >
          <span className="h-1.5 w-11 rounded-full bg-slate-400/60" />
          <div className="flex w-full items-center justify-between border-b border-slate-300/35 pb-2.5 dark:border-slate-700/50">
            <h3 className="text-sm font-extrabold text-[var(--ink)]">{title}</h3>
            <button
              type="button"
              onClick={onClose}
              aria-label="Đóng bảng"
              className="zopa-focus-ring flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full hover:bg-slate-500/15"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
        <div className="zopa-scrollbar flex-1 overflow-y-auto pr-0.5">{children}</div>
      </GlassSurface>
    </div>
  );
};

export interface GlassContextMenuItem {
  id: string;
  label: string;
  icon?: React.ReactNode;
  onSelect: () => void;
  danger?: boolean;
}

export const GlassContextMenu: React.FC<{
  open: boolean;
  onClose: () => void;
  items: GlassContextMenuItem[];
  className?: string;
}> = ({ open, onClose, items, className = '' }) => {
  if (!open) return null;
  return (
    <GlassSurface
      level={3}
      rounded="rounded-2xl"
      radiusPx={18}
      data-glass-primitive="context-menu"
      role="menu"
      className={`min-w-[200px] p-1.5 ${className}`}
    >
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="menuitem"
          onClick={() => {
            item.onSelect();
            onClose();
          }}
          className={`flex min-h-[44px] w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-bold transition hover:bg-slate-500/10 ${
            item.danger ? 'text-rose-600 dark:text-rose-400' : 'text-[var(--ink)]'
          }`}
        >
          {item.icon}
          <span>{item.label}</span>
        </button>
      ))}
    </GlassSurface>
  );
};

export const GlassPopover: React.FC<{
  open: boolean;
  onClose?: () => void;
  className?: string;
  children: React.ReactNode;
}> = ({ open, className = '', children }) => {
  if (!open) return null;
  return (
    <GlassSurface
      level={3}
      rounded="rounded-2xl"
      radiusPx={18}
      data-glass-primitive="popover"
      className={`p-3 ${className}`}
    >
      {children}
    </GlassSurface>
  );
};

export interface GlassMiniPlayerProps {
  title: string;
  subtitle: string;
  artworkUrl?: string;
  badgeText?: string;
  isPlaying: boolean;
  isLoading?: boolean;
  currentTime: number;
  duration: number;
  volume: number;
  lyrics?: string[];
  onTogglePlay: () => void;
  onSeek: (nextSec: number) => void;
  onVolumeChange: (nextVol: number) => void;
  onStop: () => void;
}

/**
 * Apple Music iOS 26 style Floating Liquid Glass Mini-Player + Drag-Up Full Player Sheet.
 */
export const GlassMiniPlayer: React.FC<GlassMiniPlayerProps> = ({
  title,
  subtitle,
  artworkUrl,
  badgeText,
  isPlaying,
  isLoading = false,
  currentTime,
  duration,
  volume,
  lyrics = [],
  onTogglePlay,
  onSeek,
  onVolumeChange,
  onStop,
}) => {
  const [expanded, setExpanded] = useState(false);
  const [queueOpen, setQueueOpen] = useState(false);
  const startYRef = useRef(0);

  const fmt = (sec: number) => {
    const s = Math.max(0, Math.floor(Number.isFinite(sec) ? sec : 0));
    return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  };

  return (
    <>
      <div
        data-glass-primitive="mini-player"
        data-testid="zopaglass-mini-player"
        className="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom))] left-2 right-2 z-40 sm:left-auto sm:right-5 sm:w-[372px] lg:bottom-5"
      >
        <GlassSurface
          level={3}
          rounded="rounded-full"
          radiusPx={28}
          bevelDepth={14}
          refractionScale={20}
          onPointerDown={(e) => {
            startYRef.current = e.clientY;
          }}
          onPointerUp={(e) => {
            if (startYRef.current - e.clientY > 40) {
              setExpanded(true);
            }
          }}
          className="flex items-center gap-2.5 px-3 py-1.5"
        >
          <button
            type="button"
            onClick={() => setExpanded(true)}
            aria-label="Mở trình phát đầy đủ"
            className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
          >
            <div className="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 text-xs font-extrabold text-white shadow">
              {artworkUrl ? (
                <img src={artworkUrl} alt="" className="h-full w-full object-cover" />
              ) : (
                <span>♪</span>
              )}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-extrabold text-[var(--ink)]">{title}</p>
              <p className="truncate text-[10px] font-semibold text-[var(--muted)]">
                {badgeText ? `${badgeText} · ` : ''}
                {subtitle}
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={onTogglePlay}
            aria-label={isPlaying ? 'Tạm dừng' : 'Phát tiếp'}
            className="zopa-focus-ring flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white shadow dark:bg-sky-500 dark:text-slate-950"
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="ml-0.5 h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={() => setExpanded(true)}
            aria-label="Phóng to trình phát"
            className="zopa-focus-ring flex h-11 w-10 shrink-0 items-center justify-center rounded-full text-[var(--ink)] hover:bg-slate-500/10"
          >
            <ChevronUp className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={onStop}
            aria-label="Đóng trình phát"
            className="zopa-focus-ring flex h-11 w-10 shrink-0 items-center justify-center rounded-full text-[var(--muted)] hover:text-rose-500"
          >
            <X className="h-4 w-4" />
          </button>
        </GlassSurface>
      </div>

      {expanded && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Trình phát nhạc Liquid Glass"
          data-testid="zopaglass-full-player"
          onPointerDown={(e) => {
            startYRef.current = e.clientY;
          }}
          onPointerUp={(e) => {
            if (e.clientY - startYRef.current > 80) {
              setExpanded(false);
            }
          }}
          className="fixed inset-0 z-50 flex flex-col justify-between bg-gradient-to-b from-slate-950 via-indigo-950/95 to-slate-950 p-5 pb-[max(1.5rem,env(safe-area-inset-bottom))] text-white"
        >
          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setExpanded(false)}
              aria-label="Thu gọn trình phát"
              className="flex min-h-[48px] min-w-[48px] items-center justify-center rounded-full bg-white/10"
            >
              <ChevronDown className="h-5 w-5" />
            </button>
            <span className="h-1.5 w-12 rounded-full bg-white/30" />
            <button
              type="button"
              onClick={() => setQueueOpen((q) => !q)}
              aria-label="Danh sách phát"
              className="flex min-h-[48px] min-w-[48px] items-center justify-center rounded-full bg-white/10"
            >
              <ListMusic className="h-5 w-5" />
            </button>
          </div>

          <div className="mx-auto my-4 flex w-full max-w-md flex-1 flex-col items-center justify-center gap-5 overflow-hidden">
            <div className="aspect-square w-56 max-w-full overflow-hidden rounded-3xl border border-white/20 bg-gradient-to-br from-indigo-500/40 to-cyan-500/30 shadow-2xl sm:w-72">
              {artworkUrl ? (
                <img src={artworkUrl} alt={title} className="h-full w-full object-cover" />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-5xl font-black text-white/80">♪</div>
              )}
            </div>
            <div className="w-full text-center">
              <h3 className="truncate text-lg font-black">{title}</h3>
              <p className="truncate text-xs text-slate-300">{subtitle}</p>
            </div>
            {(queueOpen || lyrics.length > 0) && (
              <GlassSurface level={2} rounded="rounded-2xl" className="max-h-32 w-full overflow-y-auto p-3 text-center text-xs text-white">
                {lyrics.length > 0 ? (
                  lyrics.map((ln, idx) => (
                    <p key={idx} className="py-0.5 leading-relaxed text-white/90">
                      {ln}
                    </p>
                  ))
                ) : (
                  <p className="text-slate-300">Đang phát: {title}</p>
                )}
              </GlassSurface>
            )}
          </div>

          <div className="mx-auto w-full max-w-md space-y-4">
            <div>
              <GlassSlider
                value={currentTime}
                min={0}
                max={Math.max(1, duration)}
                step={0.1}
                ariaLabel="Tua thời gian phát"
                onChange={onSeek}
              />
              <div className="flex justify-between font-mono text-[11px] text-slate-300">
                <span>{fmt(currentTime)}</span>
                <span>{fmt(duration)}</span>
              </div>
            </div>

            <div className="flex items-center justify-center gap-6">
              <button
                type="button"
                onClick={() => onSeek(Math.max(0, currentTime - 10))}
                aria-label="Lùi 10 giây"
                className="flex h-12 w-12 items-center justify-center rounded-full bg-white/10"
              >
                <SkipBack className="h-5 w-5" />
              </button>
              <button
                type="button"
                disabled={isLoading}
                onClick={onTogglePlay}
                aria-label={isPlaying ? 'Tạm dừng' : 'Phát'}
                className="flex h-16 w-16 items-center justify-center rounded-full bg-white text-slate-950 shadow-xl"
              >
                {isPlaying ? <Pause className="h-7 w-7" /> : <Play className="ml-0.5 h-7 w-7" />}
              </button>
              <button
                type="button"
                onClick={() => onSeek(Math.min(duration, currentTime + 10))}
                aria-label="Tiến 10 giây"
                className="flex h-12 w-12 items-center justify-center rounded-full bg-white/10"
              >
                <SkipForward className="h-5 w-5" />
              </button>
            </div>

            <div className="flex items-center gap-3">
              <Volume2 className="h-4 w-4 shrink-0 text-slate-300" />
              <GlassSlider
                value={volume}
                min={0}
                max={1}
                step={0.02}
                ariaLabel="Âm lượng"
                onChange={onVolumeChange}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
};
