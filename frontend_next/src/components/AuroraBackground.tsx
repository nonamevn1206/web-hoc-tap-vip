import React, { useEffect, useRef, useState } from 'react';
import { usePrefersReducedMotion } from '../lib/motion';

interface AuroraBackgroundProps {
  className?: string;
}

const BUBBLES = [
  {
    id: 'b1',
    size: 'h-32 w-32',
    pos: 'left-[7%] top-[14%]',
    light: 'from-[#E1DCFC]/60 via-[#C8E5FE]/40 to-transparent',
    dark: 'dark:from-[#38BDF8]/16 dark:via-[#8B5CF6]/12 dark:to-transparent',
    delay: '0s',
  },
  {
    id: 'b2',
    size: 'h-24 w-24',
    pos: 'right-[10%] top-[18%]',
    light: 'from-[#CCEFE2]/60 via-[#C8E5FE]/35 to-transparent',
    dark: 'dark:from-[#38BDF8]/18 dark:via-[#0EA5E9]/10 dark:to-transparent',
    delay: '-3.2s',
  },
  {
    id: 'b3',
    size: 'h-28 w-28',
    pos: 'left-[18%] bottom-[16%]',
    light: 'from-[#F6DFEC]/55 via-[#E1DCFC]/35 to-transparent',
    dark: 'dark:from-[#8B5CF6]/16 dark:via-[#38BDF8]/10 dark:to-transparent',
    delay: '-6.5s',
  },
  {
    id: 'b4',
    size: 'h-20 w-20',
    pos: 'right-[16%] bottom-[22%]',
    light: 'from-[#C8E5FE]/60 via-[#CCEFE2]/35 to-transparent',
    dark: 'dark:from-[#38BDF8]/15 dark:via-[#8B5CF6]/12 dark:to-transparent',
    delay: '-2.1s',
  },
];

const OCEAN_PARTICLES = [
  { id: 'p1', pos: 'left-[14%] top-[34%]', size: 'h-2 w-2', delay: '0s' },
  { id: 'p2', pos: 'left-[28%] top-[62%]', size: 'h-1.5 w-1.5', delay: '-2.4s' },
  { id: 'p3', pos: 'left-[48%] top-[24%]', size: 'h-2 w-2', delay: '-4.8s' },
  { id: 'p4', pos: 'right-[28%] top-[44%]', size: 'h-1.5 w-1.5', delay: '-1.5s' },
  { id: 'p5', pos: 'right-[14%] top-[68%]', size: 'h-2 w-2', delay: '-5.7s' },
  { id: 'p6', pos: 'left-[64%] bottom-[18%]', size: 'h-1.5 w-1.5', delay: '-3.9s' },
];

/**
 * GPU-accelerated Unified Deep-Ocean & Pearl Aurora backdrop + subtle ocean particles.
 * Automatically pauses when offscreen (IntersectionObserver), tab hidden (visibilitychange),
 * when Reduced Motion is active, or when Strict Exam Mode ([data-strict-exam="true"]) is enabled.
 */
export const AuroraBackground: React.FC<AuroraBackgroundProps> = ({ className = '' }) => {
  const reducedMotion = usePrefersReducedMotion();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [strictExam, setStrictExam] = useState<boolean>(() => {
    if (typeof document === 'undefined') return false;
    return document.documentElement.dataset.strictExam === 'true';
  });
  const [inViewport, setInViewport] = useState<boolean>(true);
  const [tabVisible, setTabVisible] = useState<boolean>(() => {
    if (typeof document === 'undefined') return true;
    return !document.hidden;
  });

  useEffect(() => {
    if (typeof document === 'undefined') return;
    const syncStrict = () => {
      setStrictExam(document.documentElement.dataset.strictExam === 'true');
    };
    syncStrict();
    const observer = new MutationObserver(syncStrict);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-strict-exam'],
    });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (typeof document === 'undefined') return;
    const onVisibility = () => setTabVisible(!document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          setInViewport(entry.isIntersecting || entry.intersectionRatio > 0);
        }
      },
      { threshold: 0.01 }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const paused = reducedMotion || strictExam || !inViewport || !tabVisible;

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      data-aurora-paused={paused ? 'true' : 'false'}
      className={`pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-[#F4F7FD] transition-colors duration-300 dark:bg-gradient-to-b dark:from-[#061024] dark:via-[#081734] dark:to-[#0B1C3D] ${className}`.trim()}
    >
      {/* Static clean backdrop during Strict Exam Mode so questions remain distraction-free */}
      {strictExam ? (
        <div className="absolute inset-0 bg-[#F4F7FD] dark:bg-[#061024]" />
      ) : (
        <>
          {/* Ocean Aurora Mesh Layer 1: Pearl Lavender + Cyan Sky */}
          <div
            className={`absolute -left-[12%] -top-[18%] h-[64vh] w-[66vw] rounded-full bg-gradient-to-br from-[#E1DCFC]/85 via-[#C8E5FE]/70 to-transparent blur-3xl dark:from-[#38BDF8]/22 dark:via-[#0B1C3D]/75 dark:to-transparent ${
              paused ? 'aurora-paused' : 'aurora-animate-a'
            }`}
            style={{ transform: 'translate3d(0,0,0)' }}
          />

          {/* Ocean Aurora Mesh Layer 2: Mint + Cyan Glow */}
          <div
            className={`absolute -right-[10%] top-[6%] h-[60vh] w-[60vw] rounded-full bg-gradient-to-bl from-[#CCEFE2]/75 via-[#C8E5FE]/60 to-transparent blur-3xl dark:from-[#8B5CF6]/20 dark:via-[#38BDF8]/12 dark:to-transparent ${
              paused ? 'aurora-paused' : 'aurora-animate-b'
            }`}
            style={{ transform: 'translate3d(0,0,0)' }}
          />

          {/* Ocean Aurora Mesh Layer 3: Rose + Violet Deep Wash */}
          <div
            className={`absolute -bottom-[20%] left-[16%] h-[58vh] w-[68vw] rounded-full bg-gradient-to-tr from-[#F6DFEC]/70 via-[#E1DCFC]/55 to-transparent blur-3xl dark:from-[#8B5CF6]/18 dark:via-[#0B1C3D]/70 dark:to-transparent ${
              paused ? 'aurora-paused' : 'aurora-animate-a'
            }`}
            style={{ transform: 'translate3d(0,0,0)' }}
          />

          {/* Gentle translucent aurora bubbles */}
          {!reducedMotion &&
            BUBBLES.map((b) => (
              <div
                key={b.id}
                className={`absolute rounded-full border border-white/55 bg-gradient-to-br ${b.size} ${b.pos} ${b.light} ${b.dark} shadow-[inset_0_1px_1px_rgba(255,255,255,0.75)] dark:border-sky-300/15 ${
                  paused ? 'aurora-paused' : 'aurora-bubble'
                }`}
                style={{
                  animationDelay: b.delay,
                  transform: 'translate3d(0,0,0)',
                }}
              />
            ))}

          {/* Subtle floating ocean motes (pauses offscreen, tab hidden, reduced motion, strict exam) */}
          {!reducedMotion &&
            OCEAN_PARTICLES.map((p) => (
              <span
                key={p.id}
                className={`absolute rounded-full bg-sky-400/45 shadow-[0_0_12px_rgba(56,189,248,0.45)] dark:bg-[#38BDF8]/40 dark:shadow-[0_0_14px_rgba(56,189,248,0.55)] ${p.size} ${p.pos} ${
                  paused ? 'aurora-paused' : 'aurora-bubble'
                }`}
                style={{
                  animationDelay: p.delay,
                  transform: 'translate3d(0,0,0)',
                }}
              />
            ))}
        </>
      )}
    </div>
  );
};
