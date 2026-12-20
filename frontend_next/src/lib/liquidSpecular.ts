/**
 * Lightweight macOS Tahoe 26 / iOS 26 Liquid Glass specular glint tracker.
 * Uses a single rAF-throttled pointermove listener (zero React re-renders).
 */
export function installLiquidSpecular(): () => void {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return () => {};
  }
  const hasReducedClass = document.documentElement.classList.contains('zopa-reduced-motion');
  const reduced =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const coarse =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(pointer: coarse)').matches;
  if (hasReducedClass || reduced || coarse) {
    return () => {};
  }

  let rafId = 0;
  let lastEl: HTMLElement | null = null;
  let pendingX = 0;
  let pendingY = 0;
  let pendingTarget: HTMLElement | null = null;

  const flush = () => {
    rafId = 0;
    const el = pendingTarget;
    if (lastEl && lastEl !== el) {
      lastEl.classList.remove('is-liquid-hover');
    }
    if (!el) {
      lastEl = null;
      return;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      const px = Math.max(0, Math.min(100, ((pendingX - rect.left) / rect.width) * 100));
      const py = Math.max(0, Math.min(100, ((pendingY - rect.top) / rect.height) * 100));
      el.style.setProperty('--lx', `${px.toFixed(1)}%`);
      el.style.setProperty('--ly', `${py.toFixed(1)}%`);
    }
    if (lastEl !== el) {
      el.classList.add('is-liquid-hover');
      lastEl = el;
    }
  };

  const onPointerMove = (e: PointerEvent) => {
    if (document.documentElement.getAttribute('data-strict-exam') === 'true') {
      return;
    }
    const raw = e.target;
    pendingTarget = raw instanceof Element ? raw.closest<HTMLElement>('[data-liquid]') : null;
    pendingX = e.clientX;
    pendingY = e.clientY;
    if (!rafId) {
      rafId = window.requestAnimationFrame(flush);
    }
  };

  const onPointerLeave = () => {
    if (lastEl) {
      lastEl.classList.remove('is-liquid-hover');
      lastEl = null;
    }
  };

  document.addEventListener('pointermove', onPointerMove, { passive: true });
  document.addEventListener('pointerleave', onPointerLeave, { passive: true });

  return () => {
    document.removeEventListener('pointermove', onPointerMove);
    document.removeEventListener('pointerleave', onPointerLeave);
    if (rafId) window.cancelAnimationFrame(rafId);
    if (lastEl) lastEl.classList.remove('is-liquid-hover');
  };
}
