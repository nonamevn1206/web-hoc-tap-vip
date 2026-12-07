import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Search } from 'lucide-react';
import { ZOPA_MOTION_TOKENS, usePrefersReducedMotion } from '../../lib/motion';
import {
  buildZopaGlassFilterMarkup,
  buildZopaLensFilterMarkup,
  detectGlassQualityTier,
  generateDisplacementMapUrl,
  generateLensDisplacementMapUrl,
  type GlassQualityTier,
} from './zopaGlassOptics';

export interface GlassSurfaceProps extends React.HTMLAttributes<HTMLDivElement> {
  level?: 1 | 2 | 3;
  rounded?: string;
  radiusPx?: number;
  bevelDepth?: number;
  refractionScale?: number;
  aberration?: number;
  frost?: number;
  optical?: boolean;
}

export const GlassSurface: React.FC<GlassSurfaceProps> = ({
  level = 2,
  rounded = 'rounded-3xl',
  radiusPx = 24,
  bevelDepth = 16,
  refractionScale = 18,
  aberration = 2.4,
  frost = 1.2,
  optical = true,
  className = '',
  style,
  children,
  ...rest
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const reactId = useId().replace(/:/g, '');
  const [size, setSize] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
  const [tier, setTier] = useState<GlassQualityTier>(() => detectGlassQualityTier());

  useEffect(() => {
    setTier(detectGlassQualityTier());
  }, []);

  useEffect(() => {
    if (!optical) return;
    const el = hostRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    let raf = 0;
    const ro = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (!rect) return;
      const qw = Math.max(24, Math.round(rect.width / 8) * 8);
      const qh = Math.max(24, Math.round(rect.height / 8) * 8);
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        setSize((prev) => (prev.w === qw && prev.h === qh ? prev : { w: qw, h: qh }));
      });
    });
    ro.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, [optical]);

  const filterId = `zg-f-${reactId}-${size.w}x${size.h}-${radiusPx}`;
  const filterMarkup = useMemo(() => {
    if (!optical || size.w < 24 || size.h < 24 || tier === 'LOW' || tier === 'REDUCED_MOTION') {
      return '';
    }
    const mapUrl = generateDisplacementMapUrl({
      width: size.w,
      height: size.h,
      radius: radiusPx,
      bevelDepth,
    });
    return buildZopaGlassFilterMarkup({
      id: filterId,
      mapUrl,
      width: size.w,
      height: size.h,
      scale: level === 3 ? refractionScale + 4 : refractionScale,
      aberration,
      frost: level === 1 ? frost * 0.55 : frost * 0.72,
      tier,
    });
  }, [optical, size.w, size.h, radiusPx, bevelDepth, refractionScale, aberration, frost, level, tier, filterId]);

  const backdropCss = useMemo(() => {
    if (!optical || tier === 'LOW' || tier === 'REDUCED_MOTION') return undefined;
    if (filterMarkup) {
      return `url(#${filterId}) saturate(170%) brightness(1.03)`;
    }
    return undefined;
  }, [optical, tier, filterMarkup, filterId]);

  return (
    <div
      ref={hostRef}
      data-glass-primitive="surface"
      data-glass-level={level}
      data-glass-tier={tier}
      data-glass-optics={filterMarkup ? 'svg-sdf' : 'fresnel-fallback'}
      className={`zopa-liquid-surface ${rounded} ${className}`}
      style={{
        ...(backdropCss
          ? {
              backdropFilter: backdropCss,
              WebkitBackdropFilter: backdropCss,
            }
          : {}),
        ...style,
      }}
      {...rest}
    >
      {filterMarkup && (
        <svg
          width="0"
          height="0"
          aria-hidden="true"
          className="pointer-events-none absolute h-0 w-0 overflow-hidden"
          dangerouslySetInnerHTML={{ __html: filterMarkup }}
        />
      )}
      {children}
    </div>
  );
};

export interface GlassLensProps extends React.HTMLAttributes<HTMLDivElement> {
  lifted?: boolean;
  stretching?: number;
}

export const GlassLens: React.FC<GlassLensProps> = ({
  lifted = false,
  stretching = 0,
  className = '',
  style,
  children,
  ...rest
}) => {
  const lensRef = useRef<HTMLDivElement | null>(null);
  const reactId = useId().replace(/:/g, '');
  const [size, setSize] = useState<{ w: number; h: number }>({ w: 72, h: 48 });
  const [tier, setTier] = useState<GlassQualityTier>(() => detectGlassQualityTier());

  useEffect(() => {
    setTier(detectGlassQualityTier());
  }, []);

  useEffect(() => {
    const el = lensRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (!rect) return;
      const qw = Math.max(32, Math.round(rect.width / 4) * 4);
      const qh = Math.max(32, Math.round(rect.height / 4) * 4);
      setSize((prev) => (prev.w === qw && prev.h === qh ? prev : { w: qw, h: qh }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const lensFilterId = `zg-lens-${reactId}-${size.w}x${size.h}`;
  const lensFilterMarkup = useMemo(() => {
    if (tier === 'LOW' || tier === 'REDUCED_MOTION') return '';
    const mapUrl = generateLensDisplacementMapUrl({
      width: size.w,
      height: size.h,
      radius: Math.round(size.h / 2),
      bevelDepth: 16,
    });
    return buildZopaLensFilterMarkup({
      id: lensFilterId,
      mapUrl,
      width: size.w,
      height: size.h,
      scale: lifted ? 34 : 26,
      aberration: lifted ? 5.0 : 3.8,
      frost: 0.25,
      tier,
    });
  }, [lensFilterId, size.w, size.h, lifted, tier]);

  const stretchRatio = Math.min(0.14, Math.abs(stretching) * 0.1);
  const scaleX = (1 + stretchRatio + (lifted ? 0.055 : 0)).toFixed(3);
  const scaleY = (1 - stretchRatio * 0.28 + (lifted ? 0.085 : 0)).toFixed(3);
  const backdropCss = lensFilterMarkup
    ? `url(#${lensFilterId}) blur(1.2px) saturate(195%) brightness(1.05) contrast(1.06)`
    : 'blur(4px) saturate(185%) brightness(1.04)';

  return (
    <div
      ref={lensRef}
      aria-hidden="true"
      data-glass-primitive="lens"
      data-lens-lifted={lifted ? 'true' : 'false'}
      data-lens-optics={lensFilterMarkup ? 'svg-convex-sdf' : 'css-fallback'}
      className={`zopa-liquid-lens pointer-events-none rounded-full ${className}`}
      style={{
        transform: `scale(${scaleX}, ${scaleY})`,
        transition: lifted
          ? 'transform 110ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 140ms ease'
          : 'transform 260ms cubic-bezier(0.22, 1.18, 0.36, 1)',
        ...(backdropCss
          ? {
              backdropFilter: backdropCss,
              WebkitBackdropFilter: backdropCss,
            }
          : {}),
        ...style,
      }}
      {...rest}
    >
      {lensFilterMarkup && (
        <svg
          width="0"
          height="0"
          aria-hidden="true"
          className="pointer-events-none absolute h-0 w-0 overflow-hidden"
          dangerouslySetInnerHTML={{ __html: lensFilterMarkup }}
        />
      )}
      {children}
    </div>
  );
};

export interface GlassScrollEdgeProps {
  edge: 'top' | 'bottom';
  heightClass?: string;
  className?: string;
}

export const GlassScrollEdge: React.FC<GlassScrollEdgeProps> = ({
  edge,
  heightClass = edge === 'top' ? 'h-14' : 'h-20',
  className = '',
}) => (
  <div
    aria-hidden="true"
    data-glass-primitive="scroll-edge"
    className={`pointer-events-none fixed inset-x-0 z-30 ${edge === 'top' ? 'top-0 zopa-scroll-edge-top' : 'bottom-0 zopa-scroll-edge-bottom'} ${heightClass} ${className}`}
  />
);

export interface GlassNavigationProps extends React.HTMLAttributes<HTMLElement> {
  compact?: boolean;
}

export const GlassNavigation: React.FC<GlassNavigationProps> = ({
  compact = false,
  className = '',
  children,
  ...rest
}) => (
  <div
    data-glass-primitive="navigation"
    data-compact={compact ? 'true' : 'false'}
    className={`zopa-liquid-surface rounded-2xl transition-all duration-200 ${
      compact ? 'py-1.5 shadow-lg' : 'py-2'
    } ${className}`}
    {...rest}
  >
    {children}
  </div>
);

export const GlassToolbar: React.FC<GlassSurfaceProps> = ({
  className = '',
  rounded = 'rounded-2xl',
  children,
  ...rest
}) => (
  <GlassSurface
    level={2}
    rounded={rounded}
    radiusPx={18}
    bevelDepth={12}
    refractionScale={14}
    className={`flex items-center gap-2 px-3 py-2 ${className}`}
    data-glass-primitive="toolbar"
    {...rest}
  >
    {children}
  </GlassSurface>
);

export interface GlassSearchProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  label?: string;
  compactCircle?: boolean;
}

export const GlassSearch: React.FC<GlassSearchProps> = ({
  label = 'Tìm kiếm',
  compactCircle = true,
  className = '',
  ...rest
}) => (
  <button
    type="button"
    data-glass-primitive="search"
    aria-label={label}
    className={`zopa-liquid-surface zopa-focus-ring zopa-btn-press inline-flex items-center justify-center gap-2 rounded-full text-xs font-bold ${
      compactCircle ? 'h-12 w-12 shrink-0' : 'min-h-[44px] px-3.5 py-2'
    } ${className}`}
    {...rest}
  >
    <Search className="h-4 w-4 text-[var(--ink)]" />
    {!compactCircle && <span>{label}</span>}
  </button>
);

export interface GlassButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
}

export const GlassButton: React.FC<GlassButtonProps> = ({
  variant = 'secondary',
  size = 'md',
  className = '',
  children,
  type = 'button',
  ...rest
}) => {
  const sizeCls =
    size === 'sm'
      ? 'min-h-[40px] px-3 py-1.5 text-xs'
      : size === 'lg'
        ? 'min-h-[48px] px-5 py-3 text-sm'
        : 'min-h-[44px] px-4 py-2 text-xs';
  const varCls =
    variant === 'primary'
      ? 'bg-indigo-600 text-white hover:bg-indigo-700 border border-indigo-400/70 shadow-sm dark:bg-sky-500 dark:text-slate-950 dark:border-sky-300 dark:hover:bg-sky-400'
      : variant === 'danger'
        ? 'bg-rose-600 text-white hover:bg-rose-700 border border-rose-400/70 shadow-sm'
        : variant === 'ghost'
          ? 'bg-transparent border border-transparent hover:bg-slate-500/10 text-[var(--ink)]'
          : 'zopa-liquid-surface hover:border-indigo-400/60 text-[var(--ink)]';
  return (
    <button
      type={type}
      data-glass-primitive="button"
      className={`zopa-focus-ring zopa-btn-press inline-flex items-center justify-center gap-1.5 rounded-2xl font-bold disabled:cursor-not-allowed disabled:opacity-55 ${sizeCls} ${varCls} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
};

export const GlassTransition: React.FC<{
  transitionKey: string;
  children: React.ReactNode;
  className?: string;
}> = ({ transitionKey, children, className = '' }) => {
  const reduced = usePrefersReducedMotion();
  if (reduced) {
    return (
      <div key={transitionKey} data-glass-primitive="transition" className={className}>
        {children}
      </div>
    );
  }
  return (
    <motion.div
      key={transitionKey}
      data-glass-primitive="transition"
      initial={{ opacity: 0, y: 8, scale: 0.99 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
      className={className}
    >
      {children}
    </motion.div>
  );
};
