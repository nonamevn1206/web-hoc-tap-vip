/**
 * ZopaGlass Shared Gesture & Spring Physics Engine (V25.1)
 *
 * Provides pointer-capture dragging, EMA velocity tracking, momentum snap-points,
 * rubber-band overscroll resistance, and non-conflicting swipe detection.
 */
import { useRef } from 'react';

export interface VelocityTracker {
  push: (x: number, y: number, ts?: number) => void;
  reset: (x: number, y: number, ts?: number) => void;
  getVelocity: () => { vx: number; vy: number };
}

export function createVelocityTracker(): VelocityTracker {
  let lastX = 0;
  let lastY = 0;
  let lastT = 0;
  let vx = 0;
  let vy = 0;

  return {
    reset(x: number, y: number, ts = performance.now()) {
      lastX = x;
      lastY = y;
      lastT = ts;
      vx = 0;
      vy = 0;
    },
    push(x: number, y: number, ts = performance.now()) {
      const dt = ts - lastT;
      if (dt > 2) {
        const instX = (x - lastX) / dt;
        const instY = (y - lastY) / dt;
        vx = vx * 0.45 + instX * 0.55;
        vy = vy * 0.45 + instY * 0.55;
        lastX = x;
        lastY = y;
        lastT = ts;
      }
    },
    getVelocity() {
      return { vx, vy };
    },
  };
}

/** Rubber-band curve matching modern iOS overscroll damping: f(d) = (d * limit * c) / (limit + c * d). */
export function rubberBand(offset: number, limit = 140, coeff = 0.48): number {
  const sign = offset < 0 ? -1 : 1;
  const abs = Math.abs(offset);
  const damped = (abs * limit * coeff) / (limit + coeff * abs);
  return sign * Math.min(limit, damped);
}

/** Project target position from current position + velocity (px/ms) and pick closest discrete slot. */
export function resolveMomentumSnapIndex(
  currentPx: number,
  velocityPxPerMs: number,
  itemWidthPx: number,
  count: number
): number {
  if (count <= 1 || itemWidthPx <= 0) return 0;
  const projected = currentPx + velocityPxPerMs * 135;
  const rawIdx = Math.round(projected / itemWidthPx);
  return Math.max(0, Math.min(count - 1, rawIdx));
}

/** Optional gentle haptic feedback without throwing in restricted WebViews. */
export function triggerHaptic(durationMs = 8): void {
  try {
    if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
      navigator.vibrate(durationMs);
    }
  } catch {
    // ignore WebView permission restriction
  }
}

/** Guard: avoid hijacking Android edge Back gesture, game canvases, sliders, inputs, or active text selection. */
export function isGestureConflictTarget(target: EventTarget | null, clientX?: number): boolean {
  if (typeof clientX === 'number' && typeof window !== 'undefined') {
    if (clientX < 20 || clientX > window.innerWidth - 20) return true;
  }
  const el = target instanceof HTMLElement ? target : null;
  if (!el) return false;
  if (el.closest('canvas, iframe, input, textarea, select, [data-no-swipe="true"]')) {
    return true;
  }
  try {
    const sel = window.getSelection?.();
    if (sel && !sel.isCollapsed && String(sel).trim().length > 0) {
      return true;
    }
  } catch {
    // ignore
  }
  return false;
}

export interface SwipeNavOptions {
  onSwipeLeft?: () => void;
  onSwipeRight?: () => void;
  thresholdPx?: number;
  disabled?: boolean;
}

/** Clean non-blocking horizontal swipe hook for story chapters & flashcards. */
export function useSwipeNavigation({
  onSwipeLeft,
  onSwipeRight,
  thresholdPx = 56,
  disabled = false,
}: SwipeNavOptions) {
  const startRef = useRef<{ x: number; y: number; active: boolean }>({ x: 0, y: 0, active: false });

  return {
    onPointerDown(e: React.PointerEvent) {
      if (disabled || isGestureConflictTarget(e.target, e.clientX)) {
        startRef.current.active = false;
        return;
      }
      startRef.current = { x: e.clientX, y: e.clientY, active: true };
    },
    onPointerUp(e: React.PointerEvent) {
      if (!startRef.current.active || disabled) return;
      startRef.current.active = false;
      const dx = e.clientX - startRef.current.x;
      const dy = e.clientY - startRef.current.y;
      if (Math.abs(dx) >= thresholdPx && Math.abs(dx) > Math.abs(dy) * 1.6) {
        if (dx < 0) onSwipeLeft?.();
        else onSwipeRight?.();
      }
    },
    onPointerCancel() {
      startRef.current.active = false;
    },
  };
}
