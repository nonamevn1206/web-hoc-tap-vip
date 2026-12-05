import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useMotionValue, useSpring } from 'framer-motion';

/**
 * Zopalish Motion Tokens.
 * Durations: micro 120-220ms, navigation 180-320ms, reveal/celebration 350-650ms.
 */
export const ZOPA_MOTION_TOKENS = {
  duration: {
    micro: 0.16,
    nav: 0.24,
    reveal: 0.44,
    celebrate: 0.6,
  },
  ease: {
    outQuart: [0.22, 1, 0.36, 1] as const,
    inOut: [0.4, 0, 0.2, 1] as const,
  },
  spring: {
    tab: { type: 'spring' as const, stiffness: 460, damping: 36, mass: 0.8 },
    liquidPill: { type: 'spring' as const, stiffness: 420, damping: 32, mass: 0.85 },
    lift: { type: 'spring' as const, stiffness: 360, damping: 28 },
    magnetic: { type: 'spring' as const, stiffness: 380, damping: 26, mass: 0.6 },
  },
};

const PREF_EVENT = 'zopa:preferences-changed';

export function getEffectiveReducedMotion(): boolean {
  if (typeof window === 'undefined') return false;
  const hasClass = document.documentElement.classList.contains('zopa-reduced-motion');
  const osReduce =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  return hasClass || osReduce;
}

/**
 * Reactive hook tracking effective reduced motion (user explicit toggle OR OS media query).
 */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() => getEffectiveReducedMotion());

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const update = () => setReduced(getEffectiveReducedMotion());
    update();

    const mq =
      typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)')
        : null;
    if (mq) {
      if (typeof mq.addEventListener === 'function') {
        mq.addEventListener('change', update);
      } else if (typeof mq.addListener === 'function') {
        mq.addListener(update);
      }
    }

    window.addEventListener(PREF_EVENT, update);
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class', 'data-reduced-motion'],
    });

    return () => {
      if (mq) {
        if (typeof mq.removeEventListener === 'function') {
          mq.removeEventListener('change', update);
        } else if (typeof mq.removeListener === 'function') {
          mq.removeListener(update);
        }
      }
      window.removeEventListener(PREF_EVENT, update);
      observer.disconnect();
    };
  }, []);

  return reduced;
}

/* -------------------------------------------------------------------------- */
/* SplitRevealHeading (blur-to-sharp word stagger, static accessible label)   */
/* -------------------------------------------------------------------------- */

export interface SplitRevealHeadingProps {
  text: string;
  as?: 'h1' | 'h2' | 'h3' | 'h4';
  className?: string;
  delay?: number;
}

export const SplitRevealHeading: React.FC<SplitRevealHeadingProps> = ({
  text,
  as = 'h1',
  className = '',
  delay = 0,
}) => {
  const reduced = usePrefersReducedMotion();
  const words = text.trim().split(/\s+/).filter(Boolean);

  if (reduced || words.length === 0) {
    return React.createElement(as, { className }, text);
  }

  const wordNodes = words.map((word, idx) => {
    const stagger = Math.min(idx * 0.036, 0.28) + delay;
    return React.createElement(
      'span',
      {
        key: `${word}-${idx}`,
        'aria-hidden': 'true',
        className: 'inline-block overflow-hidden align-bottom',
      },
      React.createElement(
        motion.span,
        {
          className: 'inline-block',
          initial: { opacity: 0, y: 10, filter: 'blur(4px)' },
          animate: { opacity: 1, y: 0, filter: 'blur(0px)' },
          transition: {
            duration: 0.38,
            delay: stagger,
            ease: ZOPA_MOTION_TOKENS.ease.outQuart,
          },
        },
        idx < words.length - 1 ? `${word}\u00A0` : word
      )
    );
  });

  return React.createElement(as, { className, 'aria-label': text }, ...wordNodes);
};

/* -------------------------------------------------------------------------- */
/* WordStagger: Crisp word-by-word entrance for hero headings & subtitles     */
/* -------------------------------------------------------------------------- */

export interface WordStaggerProps {
  text: string;
  as?: 'h1' | 'h2' | 'h3' | 'h4' | 'p' | 'span';
  className?: string;
  delay?: number;
  staggerSec?: number;
}

export const WordStagger: React.FC<WordStaggerProps> = ({
  text,
  as = 'h2',
  className = '',
  delay = 0,
  staggerSec = 0.032,
}) => {
  const reduced = usePrefersReducedMotion();
  const words = text.trim().split(/\s+/).filter(Boolean);

  if (reduced || words.length === 0) {
    return React.createElement(as, { className }, text);
  }

  const nodes = words.map((word, idx) =>
    React.createElement(
      motion.span,
      {
        key: `${word}-${idx}`,
        'aria-hidden': 'true',
        className: 'inline-block',
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: {
          duration: 0.34,
          delay: delay + Math.min(idx * staggerSec, 0.32),
          ease: ZOPA_MOTION_TOKENS.ease.outQuart,
        },
      },
      idx < words.length - 1 ? `${word}\u00A0` : word
    )
  );

  return React.createElement(as, { className, 'aria-label': text }, ...nodes);
};

/* -------------------------------------------------------------------------- */
/* MaskReveal: Upward clip-mask entrance for titles, chips, and hero elements */
/* -------------------------------------------------------------------------- */

export interface MaskRevealProps {
  children: React.ReactNode;
  className?: string;
  delay?: number;
}

export const MaskReveal: React.FC<MaskRevealProps> = ({
  children,
  className = '',
  delay = 0,
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return React.createElement('div', { className }, children);
  }

  return React.createElement(
    'div',
    { className: `overflow-hidden ${className}`.trim() },
    React.createElement(
      motion.div,
      {
        initial: { opacity: 0, y: '100%' },
        animate: { opacity: 1, y: '0%' },
        transition: {
          duration: 0.42,
          delay: Math.min(delay, 0.35),
          ease: ZOPA_MOTION_TOKENS.ease.outQuart,
        },
      },
      children
    )
  );
};

/* -------------------------------------------------------------------------- */
/* BlurToSharp: One-shot entrance blur-to-sharp (never continuous on body)    */
/* -------------------------------------------------------------------------- */

export interface BlurToSharpProps {
  children: React.ReactNode;
  className?: string;
  delay?: number;
}

export const BlurToSharp: React.FC<BlurToSharpProps> = ({
  children,
  className = '',
  delay = 0,
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return React.createElement('div', { className }, children);
  }

  return React.createElement(
    motion.div,
    {
      className,
      initial: { opacity: 0, filter: 'blur(6px)', scale: 0.985 },
      animate: { opacity: 1, filter: 'blur(0px)', scale: 1 },
      transition: {
        duration: 0.4,
        delay: Math.min(delay, 0.3),
        ease: ZOPA_MOTION_TOKENS.ease.outQuart,
      },
    },
    children
  );
};

/* -------------------------------------------------------------------------- */
/* HighlightSweep: Single subtle aurora highlight sweep for featured badges   */
/* -------------------------------------------------------------------------- */

export interface HighlightSweepProps {
  children: React.ReactNode;
  className?: string;
  active?: boolean;
}

export const HighlightSweep: React.FC<HighlightSweepProps> = ({
  children,
  className = '',
  active = true,
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced || !active) {
    return React.createElement('span', { className: `relative inline-flex ${className}`.trim() }, children);
  }

  return React.createElement(
    'span',
    { className: `relative inline-flex overflow-hidden ${className}`.trim() },
    children,
    React.createElement(motion.span, {
      'aria-hidden': 'true',
      className:
        'pointer-events-none absolute inset-y-0 -left-1/3 w-1/3 bg-gradient-to-r from-transparent via-white/55 to-transparent dark:via-white/20',
      initial: { x: '-120%' },
      animate: { x: '420%' },
      transition: { duration: 0.95, delay: 0.25, ease: ZOPA_MOTION_TOKENS.ease.outQuart },
    })
  );
};

/* -------------------------------------------------------------------------- */
/* TypingDemo: Short typewriter demo for showcase prompts (never inputs/body) */
/* -------------------------------------------------------------------------- */

export interface TypingDemoProps {
  text: string;
  speedMs?: number;
  className?: string;
  showCursor?: boolean;
}

export const TypingDemo: React.FC<TypingDemoProps> = ({
  text,
  speedMs = 26,
  className = '',
  showCursor = true,
}) => {
  const reduced = usePrefersReducedMotion();
  const [count, setCount] = useState<number>(() => (reduced ? text.length : 0));

  useEffect(() => {
    if (reduced) {
      setCount(text.length);
      return;
    }
    setCount(0);
    if (!text) return;

    const timer = window.setInterval(() => {
      setCount((prev) => {
        if (prev >= text.length) {
          window.clearInterval(timer);
          return prev;
        }
        return prev + 1;
      });
    }, Math.max(12, speedMs));

    return () => window.clearInterval(timer);
  }, [text, speedMs, reduced]);

  const visibleText = reduced ? text : text.slice(0, count);
  const done = visibleText.length >= text.length;

  return React.createElement(
    'span',
    { className, 'aria-label': text },
    visibleText,
    !reduced && showCursor && !done
      ? React.createElement('span', {
          'aria-hidden': 'true',
          className: 'ml-0.5 inline-block h-[1em] w-[2px] align-middle bg-indigo-500/80',
        })
      : null
  );
};

/* -------------------------------------------------------------------------- */
/* LiquidGlassCard: Pointer-aware reflection sheen + depth shadow transition  */
/* -------------------------------------------------------------------------- */

export interface LiquidGlassCardProps {
  children: React.ReactNode;
  className?: string;
  interactive?: boolean;
  sheen?: boolean;
  onClick?: () => void;
  id?: string;
  role?: string;
  'aria-label'?: string;
}

export const LiquidGlassCard: React.FC<LiquidGlassCardProps> = ({
  children,
  className = '',
  interactive = false,
  sheen,
  onClick,
  id,
  role,
  'aria-label': ariaLabel,
}) => {
  const reduced = usePrefersReducedMotion();
  const cardRef = useRef<HTMLDivElement | null>(null);
  const sheenRef = useRef<HTMLDivElement | null>(null);
  const enableSheen = !reduced && (sheen ?? interactive);

  const handleMouseMove = useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      if (!enableSheen || !cardRef.current || !sheenRef.current) return;
      const rect = cardRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      sheenRef.current.style.opacity = '1';
      sheenRef.current.style.background = `radial-gradient(280px circle at ${x}px ${y}px, rgba(56, 189, 248, 0.14), rgba(139, 92, 246, 0.07) 42%, transparent 72%)`;
    },
    [enableSheen]
  );

  const handleMouseLeave = useCallback(() => {
    if (sheenRef.current) {
      sheenRef.current.style.opacity = '0';
    }
  }, []);

  const baseClass = `liquid-glass-card rounded-2xl transition-[box-shadow,transform,border-color] duration-200 ${
    interactive && !reduced ? 'zopa-card-interactive' : ''
  } ${onClick ? 'cursor-pointer' : ''} ${className}`.trim();

  return React.createElement(
    'div',
    {
      ref: cardRef,
      id,
      role,
      'aria-label': ariaLabel,
      className: baseClass,
      onClick,
      onMouseMove: enableSheen ? handleMouseMove : undefined,
      onMouseLeave: enableSheen ? handleMouseLeave : undefined,
    },
    enableSheen
      ? React.createElement('div', {
          ref: sheenRef,
          'aria-hidden': 'true',
          className:
            'pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 transition-opacity duration-300',
        })
      : null,
    children
  );
};

/* -------------------------------------------------------------------------- */
/* LiquidSegmentedControl: Gliding translucent pill with width morphing       */
/* -------------------------------------------------------------------------- */

export interface LiquidSegmentedOption<T extends string = string> {
  value: T;
  label: React.ReactNode;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  disabled?: boolean;
  ariaLabel?: string;
  title?: string;
}

export interface LiquidSegmentedControlProps<T extends string = string> {
  options: ReadonlyArray<LiquidSegmentedOption<T>>;
  value: T;
  onChange: (value: T) => void;
  layoutId: string;
  ariaLabel?: string;
  size?: 'sm' | 'md' | 'lg';
  wrap?: boolean;
  className?: string;
  pillClassName?: string;
  buttonClassName?: string;
}

export function LiquidSegmentedControl<T extends string = string>({
  options,
  value,
  onChange,
  layoutId,
  ariaLabel,
  size = 'md',
  wrap = true,
  className = '',
  pillClassName = '',
  buttonClassName = '',
}: LiquidSegmentedControlProps<T>): React.ReactElement {
  const reduced = usePrefersReducedMotion();
  const btnRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const sizeClasses =
    size === 'sm'
      ? 'px-2.5 py-1 text-[11px]'
      : size === 'lg'
        ? 'px-3.5 py-2 text-xs sm:text-sm'
        : 'px-2.5 sm:px-3 py-1.5 text-xs';

  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    const enabledIndices = options
      .map((opt, i) => (opt.disabled ? -1 : i))
      .filter((i) => i >= 0);
    if (enabledIndices.length === 0) return;

    const currentPos = enabledIndices.indexOf(idx);
    let nextIdx: number | null = null;

    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      nextIdx = enabledIndices[(currentPos + 1) % enabledIndices.length];
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      nextIdx = enabledIndices[(currentPos - 1 + enabledIndices.length) % enabledIndices.length];
    } else if (e.key === 'Home') {
      nextIdx = enabledIndices[0];
    } else if (e.key === 'End') {
      nextIdx = enabledIndices[enabledIndices.length - 1];
    }

    if (nextIdx !== null) {
      e.preventDefault();
      const targetOpt = options[nextIdx];
      if (targetOpt && !targetOpt.disabled) {
        onChange(targetOpt.value);
        btnRefs.current[nextIdx]?.focus();
      }
    }
  };

  const containerClass = `liquid-glass-surface inline-flex max-w-full ${
    wrap ? 'flex-wrap' : 'flex-nowrap overflow-x-auto'
  } items-center gap-1 rounded-2xl p-1 ${className}`.trim();

  const pillClass = `liquid-glass-pill pointer-events-none absolute inset-0 rounded-xl border border-white/90 bg-white/95 shadow-[inset_0_1px_0_rgba(255,255,255,0.98),0_2px_10px_-2px_rgba(32,44,73,0.12)] dark:border-sky-300/30 dark:bg-gradient-to-b dark:from-[#38BDF8]/25 dark:to-[#8B5CF6]/20 dark:shadow-[inset_0_1px_0_rgba(186,230,253,0.34),0_4px_14px_-2px_rgba(2,8,23,0.55)] ${pillClassName}`.trim();

  return React.createElement(
    'div',
    {
      role: 'tablist',
      'aria-label': ariaLabel,
      className: containerClass,
    },
    ...options.map((opt, idx) => {
      const active = opt.value === value;
      const btnClass = `relative inline-flex items-center justify-center gap-1.5 rounded-xl font-bold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 focus-visible:ring-offset-1 disabled:cursor-not-allowed disabled:opacity-45 ${sizeClasses} ${
        active
          ? 'text-indigo-800 dark:text-white'
          : 'text-[#505F7D] hover:text-[#1A2642] dark:text-slate-300 dark:hover:text-white'
      } ${buttonClassName}`.trim();

      const pillNode = active
        ? reduced
          ? React.createElement('span', {
              'aria-hidden': 'true',
              'data-liquid-pill': layoutId,
              className: pillClass,
            })
          : React.createElement(motion.span, {
              layoutId,
              'aria-hidden': 'true',
              'data-liquid-pill': layoutId,
              className: pillClass,
              transition: ZOPA_MOTION_TOKENS.spring.liquidPill,
            } as React.ComponentProps<typeof motion.span> & { 'data-liquid-pill'?: string })
        : null;

      return React.createElement(
        'button',
        {
          key: opt.value,
          ref: (el: HTMLButtonElement | null) => {
            btnRefs.current[idx] = el;
          },
          type: 'button',
          role: 'tab',
          'aria-selected': active,
          'aria-label': opt.ariaLabel,
          title: opt.title,
          disabled: opt.disabled,
          tabIndex: active ? 0 : -1,
          onClick: () => {
            if (!opt.disabled) onChange(opt.value);
          },
          onKeyDown: (e: React.KeyboardEvent<HTMLButtonElement>) => handleKeyDown(e, idx),
          className: btnClass,
        },
        pillNode,
        React.createElement(
          'span',
          { className: 'relative z-10 inline-flex items-center gap-1.5' },
          opt.icon ?? null,
          opt.label,
          opt.badge ?? null
        )
      );
    })
  );
}

/* -------------------------------------------------------------------------- */
/* MagneticGlassButton: <=5px magnetic pull + pointer radial highlight        */
/* -------------------------------------------------------------------------- */

export interface MagneticGlassButtonProps
  extends Omit<
    React.ButtonHTMLAttributes<HTMLButtonElement>,
    'onAnimationStart' | 'onDragStart' | 'onDragEnd' | 'onDrag'
  > {
  children: React.ReactNode;
  variant?: 'glass' | 'primary' | 'ocean' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  maxOffsetPx?: number;
  className?: string;
}

export const MagneticGlassButton: React.FC<MagneticGlassButtonProps> = ({
  children,
  variant = 'glass',
  size = 'md',
  maxOffsetPx = 4,
  className = '',
  disabled = false,
  type = 'button',
  onMouseMove,
  onMouseLeave,
  ...rest
}) => {
  const reduced = usePrefersReducedMotion();
  const btnRef = useRef<HTMLButtonElement | null>(null);
  const glowRef = useRef<HTMLSpanElement | null>(null);
  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const springX = useSpring(rawX, ZOPA_MOTION_TOKENS.spring.magnetic);
  const springY = useSpring(rawY, ZOPA_MOTION_TOKENS.spring.magnetic);

  const clampedMax = Math.min(5, Math.max(0, maxOffsetPx));
  const interactiveEnabled = !reduced && !disabled && clampedMax > 0;

  useEffect(() => {
    if (!interactiveEnabled) {
      rawX.set(0);
      rawY.set(0);
    }
  }, [interactiveEnabled, rawX, rawY]);

  const handleMouseMove = (e: React.MouseEvent<HTMLButtonElement>) => {
    onMouseMove?.(e);
    if (!interactiveEnabled || !btnRef.current) return;
    const rect = btnRef.current.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const relX = (e.clientX - rect.left) / rect.width - 0.5;
    const relY = (e.clientY - rect.top) / rect.height - 0.5;
    const nextX = Math.max(-clampedMax, Math.min(clampedMax, relX * clampedMax * 2));
    const nextY = Math.max(-clampedMax, Math.min(clampedMax, relY * clampedMax * 2));
    rawX.set(nextX);
    rawY.set(nextY);

    if (glowRef.current) {
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      glowRef.current.style.opacity = '1';
      glowRef.current.style.background =
        variant === 'primary' || variant === 'ocean'
          ? `radial-gradient(110px circle at ${px}px ${py}px, rgba(255, 255, 255, 0.28), transparent 72%)`
          : `radial-gradient(110px circle at ${px}px ${py}px, rgba(56, 189, 248, 0.22), rgba(139, 92, 246, 0.12) 45%, transparent 72%)`;
    }
  };

  const handleMouseLeave = (e: React.MouseEvent<HTMLButtonElement>) => {
    onMouseLeave?.(e);
    rawX.set(0);
    rawY.set(0);
    if (glowRef.current) {
      glowRef.current.style.opacity = '0';
    }
  };

  const sizeClass =
    size === 'sm'
      ? 'px-3 py-1.5 text-xs'
      : size === 'lg'
        ? 'px-5 py-3 text-sm sm:text-base'
        : 'px-4 py-2.5 text-xs sm:text-sm';

  const variantClass =
    variant === 'primary'
      ? 'border border-indigo-400/60 bg-indigo-600 text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.35),0_6px_18px_-4px_rgba(79,70,229,0.45)] hover:bg-indigo-700 dark:border-sky-400/40 dark:bg-gradient-to-r dark:from-sky-500 dark:to-indigo-600 dark:hover:from-sky-400 dark:hover:to-indigo-500'
      : variant === 'ocean'
        ? 'border border-sky-300/70 bg-gradient-to-r from-sky-500 to-indigo-600 text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.4),0_8px_22px_-4px_rgba(56,189,248,0.4)] hover:brightness-105'
        : variant === 'ghost'
          ? 'border border-transparent bg-transparent text-[#1A2642] hover:bg-white/60 dark:text-slate-200 dark:hover:bg-white/10'
          : 'liquid-glass-pill text-[#1A2642] hover:border-sky-300/80 dark:text-white dark:hover:border-sky-400/50';

  const sharedClass = `relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full font-extrabold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${sizeClass} ${variantClass} ${className}`.trim();

  if (reduced) {
    return React.createElement(
      'button',
      {
        ref: btnRef,
        type,
        disabled,
        className: sharedClass,
        ...rest,
      },
      children
    );
  }

  return React.createElement(
    motion.button,
    {
      ref: btnRef,
      type,
      disabled,
      className: sharedClass,
      style: { x: springX, y: springY },
      whileTap: disabled ? undefined : { scale: 0.97 },
      transition: ZOPA_MOTION_TOKENS.spring.magnetic,
      onMouseMove: handleMouseMove,
      onMouseLeave: handleMouseLeave,
      ...(rest as Record<string, unknown>),
    },
    React.createElement('span', {
      ref: glowRef,
      'aria-hidden': 'true',
      className:
        'pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 transition-opacity duration-200',
    }),
    React.createElement(
      'span',
      { className: 'relative z-10 inline-flex items-center justify-center gap-2' },
      children
    )
  );
};

/* -------------------------------------------------------------------------- */
/* AnimatedSkillRing: Smooth circular SVG mastery / goal ring                 */
/* -------------------------------------------------------------------------- */

export interface AnimatedSkillRingProps {
  percent: number;
  size?: number;
  strokeWidth?: number;
  colorClass?: string;
  trackClass?: string;
  label?: string;
  children?: React.ReactNode;
  className?: string;
}

export const AnimatedSkillRing: React.FC<AnimatedSkillRingProps> = ({
  percent,
  size = 64,
  strokeWidth = 6,
  colorClass = 'text-indigo-500 dark:text-indigo-400',
  trackClass = 'text-slate-200/80 dark:text-slate-700/60',
  label,
  children,
  className = '',
}) => {
  const reduced = usePrefersReducedMotion();
  const clamped = Math.max(0, Math.min(100, Number.isFinite(percent) ? percent : 0));
  const radius = Math.max(4, (size - strokeWidth) / 2);
  const circumference = 2 * Math.PI * radius;
  const targetOffset = circumference - (clamped / 100) * circumference;

  return React.createElement(
    'div',
    {
      role: 'progressbar',
      'aria-label': label || 'Tiến độ kỹ năng',
      'aria-valuemin': 0,
      'aria-valuemax': 100,
      'aria-valuenow': Math.round(clamped),
      className: `relative inline-flex items-center justify-center ${className}`.trim(),
      style: { width: size, height: size },
    },
    React.createElement(
      'svg',
      {
        width: size,
        height: size,
        viewBox: `0 0 ${size} ${size}`,
        className: '-rotate-90',
        'aria-hidden': 'true',
      },
      React.createElement('circle', {
        cx: size / 2,
        cy: size / 2,
        r: radius,
        fill: 'none',
        stroke: 'currentColor',
        strokeWidth,
        className: trackClass,
      }),
      reduced
        ? React.createElement('circle', {
            cx: size / 2,
            cy: size / 2,
            r: radius,
            fill: 'none',
            stroke: 'currentColor',
            strokeWidth,
            strokeLinecap: 'round',
            strokeDasharray: circumference,
            strokeDashoffset: targetOffset,
            className: colorClass,
          })
        : React.createElement(motion.circle, {
            cx: size / 2,
            cy: size / 2,
            r: radius,
            fill: 'none',
            stroke: 'currentColor',
            strokeWidth,
            strokeLinecap: 'round',
            strokeDasharray: circumference,
            initial: { strokeDashoffset: circumference },
            animate: { strokeDashoffset: targetOffset },
            transition: { duration: 0.65, ease: ZOPA_MOTION_TOKENS.ease.outQuart },
            className: colorClass,
          })
    ),
    children
      ? React.createElement(
          'div',
          { className: 'absolute inset-0 flex items-center justify-center' },
          children
        )
      : null
  );
};

/* -------------------------------------------------------------------------- */
/* Flashcard3D: Flip card honoring reduced motion                             */
/* -------------------------------------------------------------------------- */

export interface Flashcard3DProps {
  flipped: boolean;
  front: React.ReactNode;
  back: React.ReactNode;
  onFlip?: () => void;
  className?: string;
}

export const Flashcard3D: React.FC<Flashcard3DProps> = ({
  flipped,
  front,
  back,
  onFlip,
  className = '',
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return React.createElement(
      'div',
      {
        role: onFlip ? 'button' : undefined,
        tabIndex: onFlip ? 0 : undefined,
        onClick: onFlip,
        onKeyDown: onFlip
          ? (e: React.KeyboardEvent) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onFlip();
              }
            }
          : undefined,
        className: `aurora-glass rounded-2xl ${onFlip ? 'cursor-pointer' : ''} ${className}`.trim(),
      },
      flipped ? back : front
    );
  }

  return React.createElement(
    'div',
    {
      role: onFlip ? 'button' : undefined,
      tabIndex: onFlip ? 0 : undefined,
      onClick: onFlip,
      onKeyDown: onFlip
        ? (e: React.KeyboardEvent) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              onFlip();
            }
          }
        : undefined,
      className: `zopa-perspective relative ${onFlip ? 'cursor-pointer' : ''} ${className}`.trim(),
    },
    React.createElement(
      motion.div,
      {
        className: 'zopa-preserve-3d relative h-full w-full',
        animate: { rotateY: flipped ? 180 : 0 },
        transition: { duration: 0.45, ease: ZOPA_MOTION_TOKENS.ease.outQuart },
      },
      React.createElement(
        'div',
        { className: 'zopa-backface-hidden aurora-glass h-full w-full rounded-2xl' },
        front
      ),
      React.createElement(
        'div',
        {
          className: 'zopa-backface-hidden aurora-glass absolute inset-0 h-full w-full rounded-2xl',
          style: { transform: 'rotateY(180deg)' },
        },
        back
      )
    )
  );
};

/* -------------------------------------------------------------------------- */
/* GentleShake: Subtle horizontal error/mismatch nudge (respects reduced)     */
/* -------------------------------------------------------------------------- */

export interface GentleShakeProps {
  trigger: number | boolean;
  children: React.ReactNode;
  className?: string;
}

export const GentleShake: React.FC<GentleShakeProps> = ({
  trigger,
  children,
  className = '',
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced || !trigger) {
    return React.createElement('div', { className }, children);
  }

  return React.createElement(
    motion.div,
    {
      key: String(trigger),
      className,
      initial: { x: 0 },
      animate: { x: [0, -6, 6, -4, 4, 0] },
      transition: { duration: 0.34, ease: ZOPA_MOTION_TOKENS.ease.inOut },
    },
    children
  );
};

/* -------------------------------------------------------------------------- */
/* AnimatedTabUnderline (Framer Motion shared layoutId)                       */
/* -------------------------------------------------------------------------- */

export interface AnimatedTabUnderlineProps {
  layoutId?: string;
  className?: string;
}

export const AnimatedTabUnderline: React.FC<AnimatedTabUnderlineProps> = ({
  layoutId = 'zopa-tab-indicator',
  className = 'absolute inset-0 rounded-xl bg-white shadow-sm dark:bg-slate-900',
}) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return React.createElement('span', {
      'aria-hidden': 'true',
      className,
    });
  }

  return React.createElement(motion.span, {
    layoutId,
    'aria-hidden': 'true',
    className,
    transition: ZOPA_MOTION_TOKENS.spring.tab,
  });
};

/* -------------------------------------------------------------------------- */
/* ScrollRevealBlock (IntersectionObserver once, readable fallback)           */
/* -------------------------------------------------------------------------- */

export interface ScrollRevealBlockProps {
  children: React.ReactNode;
  className?: string;
  delay?: number;
}

export const ScrollRevealBlock: React.FC<ScrollRevealBlockProps> = ({
  children,
  className = '',
  delay = 0,
}) => {
  const reduced = usePrefersReducedMotion();
  const ref = useRef<HTMLDivElement | null>(null);
  const [visible, setVisible] = useState<boolean>(() => reduced);

  useEffect(() => {
    if (reduced) {
      setVisible(true);
      return;
    }
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined') {
      setVisible(true);
      return;
    }

    let settled = false;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting || entry.intersectionRatio > 0) {
            settled = true;
            setVisible(true);
            observer.disconnect();
            break;
          }
        }
      },
      { threshold: 0.05, rootMargin: '40px 0px' }
    );

    observer.observe(el);
    const fallback = window.setTimeout(() => {
      if (!settled) setVisible(true);
    }, 450);

    return () => {
      observer.disconnect();
      window.clearTimeout(fallback);
    };
  }, [reduced]);

  if (reduced) {
    return React.createElement('div', { ref, className }, children);
  }

  return React.createElement(
    motion.div,
    {
      ref,
      className,
      initial: { opacity: 0, y: 12 },
      animate: visible ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 },
      transition: {
        duration: ZOPA_MOTION_TOKENS.duration.nav,
        delay: Math.min(delay, 0.28),
        ease: ZOPA_MOTION_TOKENS.ease.outQuart,
      },
    },
    children
  );
};

/* -------------------------------------------------------------------------- */
/* HoverLift (translateY(-3px) + layered shadow on hover/focus)               */
/* -------------------------------------------------------------------------- */

export interface HoverLiftProps {
  children: React.ReactNode;
  className?: string;
  disabled?: boolean;
}

export const HoverLift: React.FC<HoverLiftProps> = ({
  children,
  className = '',
  disabled = false,
}) => {
  const reduced = usePrefersReducedMotion();
  const interactiveClass =
    reduced || disabled ? className : `zopa-card-interactive ${className}`.trim();

  return React.createElement('div', { className: interactiveClass }, children);
};

/* -------------------------------------------------------------------------- */
/* ReadingScrollBar (Actual scroll fraction, resize-safe)                     */
/* -------------------------------------------------------------------------- */

export interface ReadingScrollBarProps {
  targetRef?: React.RefObject<HTMLElement | null>;
  className?: string;
}

export const ReadingScrollBar: React.FC<ReadingScrollBarProps> = ({
  targetRef,
  className = '',
}) => {
  const [fraction, setFraction] = useState(0);

  useEffect(() => {
    const compute = () => {
      const el = targetRef?.current;
      if (el) {
        const max = Math.max(0, el.scrollHeight - el.clientHeight);
        setFraction(max > 0 ? Math.min(1, Math.max(0, el.scrollTop / max)) : 0);
      } else {
        const doc = document.documentElement;
        const max = Math.max(0, doc.scrollHeight - window.innerHeight);
        setFraction(max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0);
      }
    };

    compute();
    const scrollTarget: EventTarget = targetRef?.current || window;
    scrollTarget.addEventListener('scroll', compute, { passive: true });
    window.addEventListener('resize', compute, { passive: true });

    return () => {
      scrollTarget.removeEventListener('scroll', compute);
      window.removeEventListener('resize', compute);
    };
  }, [targetRef]);

  const pct = Math.round(fraction * 100);

  return React.createElement(
    'div',
    {
      role: 'progressbar',
      'aria-label': 'Tiến trình cuộn trang',
      'aria-valuemin': 0,
      'aria-valuemax': 100,
      'aria-valuenow': pct,
      className: `pointer-events-none h-[3px] w-full overflow-hidden bg-transparent ${className}`.trim(),
    },
    React.createElement('div', {
      className:
        'h-full bg-gradient-to-r from-indigo-500 via-sky-400 to-emerald-400 transition-[width] duration-75',
      style: { width: `${fraction * 100}%` },
    })
  );
};

/* -------------------------------------------------------------------------- */
/* CountUpNumber (Real measured values only, zero fabricated counts)          */
/* -------------------------------------------------------------------------- */

export interface CountUpNumberProps {
  value: number;
  durationMs?: number;
  suffix?: string;
  prefix?: string;
  className?: string;
}

export const CountUpNumber: React.FC<CountUpNumberProps> = ({
  value,
  durationMs = 380,
  suffix = '',
  prefix = '',
  className = '',
}) => {
  const safeTarget = Number.isFinite(value) ? Math.max(0, Math.round(value)) : 0;
  const reduced = usePrefersReducedMotion();
  const [display, setDisplay] = useState<number>(safeTarget);
  const prevRef = useRef<number>(safeTarget);

  useEffect(() => {
    if (reduced || durationMs <= 0) {
      setDisplay(safeTarget);
      prevRef.current = safeTarget;
      return;
    }

    const from = prevRef.current;
    if (from === safeTarget) {
      setDisplay(safeTarget);
      return;
    }

    let rafId = 0;
    const start = performance.now();

    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      const current = Math.round(from + (safeTarget - from) * eased);
      setDisplay(current);
      if (t < 1) {
        rafId = requestAnimationFrame(tick);
      } else {
        prevRef.current = safeTarget;
      }
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [safeTarget, durationMs, reduced]);

  return React.createElement(
    'span',
    {
      className,
      'aria-label': `${prefix}${safeTarget.toLocaleString('vi-VN')}${suffix}`,
    },
    `${prefix}${display.toLocaleString('vi-VN')}${suffix}`
  );
};

/* -------------------------------------------------------------------------- */
/* BoundedConfetti (Brief bounded burst on earned completion only)            */
/* -------------------------------------------------------------------------- */

export interface BoundedConfettiProps {
  active: boolean;
  label?: string;
  className?: string;
  onComplete?: () => void;
}

const CONFETTI_COLORS = ['#4f46e5', '#0ea5e9', '#10b981', '#f59e0b', '#ec4899'];

export const BoundedConfetti: React.FC<BoundedConfettiProps> = ({
  active,
  label = 'Hoàn thành mục tiêu!',
  className = '',
  onComplete,
}) => {
  const reduced = usePrefersReducedMotion();
  const [bursting, setBursting] = useState(false);

  useEffect(() => {
    if (!active) return;
    setBursting(true);
    const timer = window.setTimeout(() => {
      setBursting(false);
      onComplete?.();
    }, 650);
    return () => window.clearTimeout(timer);
  }, [active, onComplete]);

  if (!bursting) return null;

  const particles = reduced
    ? []
    : Array.from({ length: 12 }, (_, idx) => {
        const angle = (idx / 12) * Math.PI * 2;
        const radius = 34 + (idx % 3) * 14;
        const dx = Math.cos(angle) * radius;
        const dy = Math.sin(angle) * radius - 10;
        const color = CONFETTI_COLORS[idx % CONFETTI_COLORS.length];

        return React.createElement(motion.span, {
          key: idx,
          'aria-hidden': 'true',
          className: 'pointer-events-none absolute left-1/2 top-1/2 h-2 w-2 rounded-sm',
          style: { backgroundColor: color },
          initial: { x: 0, y: 0, scale: 0.7, opacity: 1, rotate: 0 },
          animate: {
            x: dx,
            y: dy,
            scale: 1,
            opacity: 0,
            rotate: idx % 2 === 0 ? 135 : -135,
          },
          transition: {
            duration: 0.58,
            ease: ZOPA_MOTION_TOKENS.ease.outQuart,
          },
        });
      });

  return React.createElement(
    'div',
    {
      role: 'status',
      'aria-live': 'polite',
      className: `pointer-events-none relative inline-flex items-center justify-center ${className}`.trim(),
    },
    React.createElement('span', { className: 'sr-only' }, label),
    ...particles
  );
};

/* -------------------------------------------------------------------------- */
/* RouteTransitionWrapper & AccordionContent                                  */
/* -------------------------------------------------------------------------- */

export const RouteTransitionWrapper: React.FC<{
  routeKey: string;
  children: React.ReactNode;
  className?: string;
}> = ({ routeKey, children, className = '' }) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return React.createElement('div', { className }, children);
  }

  return React.createElement(
    motion.div,
    {
      key: routeKey,
      className,
      initial: { opacity: 0.94, y: 4 },
      animate: { opacity: 1, y: 0 },
      transition: {
        duration: 0.16,
        ease: ZOPA_MOTION_TOKENS.ease.outQuart,
      },
    },
    children
  );
};

export const AccordionContent: React.FC<{
  open: boolean;
  id?: string;
  children: React.ReactNode;
}> = ({ open, id, children }) => {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    if (!open) return null;
    return React.createElement('div', { id }, children);
  }

  return React.createElement(
    AnimatePresence,
    { initial: false },
    open
      ? React.createElement(
          motion.div,
          {
            id,
            key: 'accordion-body',
            initial: { opacity: 0, height: 0 },
            animate: { opacity: 1, height: 'auto' },
            exit: { opacity: 0, height: 0 },
            transition: {
              duration: 0.24,
              ease: ZOPA_MOTION_TOKENS.ease.outQuart,
            },
            style: { overflow: 'hidden' },
          },
          children
        )
      : null
  );
};
