import React from 'react';

export type ZopalishLogoVariant = 'primary' | 'icon' | 'wordmark' | 'monochrome';
export type ZopalishLogoTheme = 'auto' | 'light' | 'dark';

export interface ZopalishLogoProps {
  variant?: ZopalishLogoVariant;
  theme?: ZopalishLogoTheme;
  size?: number;
  subtitle?: string;
  className?: string;
}

const TOP_CREST_FIN_PATH =
  'M15.2 18.6 C15.2 16.8 16.7 15.4 18.5 15.4 H28.0 C33.0 15.4 37.8 13.5 41.3 10.6 C43.0 9.2 45.5 10.4 45.2 12.6 C44.9 15.0 45.6 16.8 46.8 18.4 C47.7 19.6 46.8 21.8 45.2 21.8 H18.5 C16.7 21.8 15.2 20.4 15.2 18.6 Z';

const LOWER_Z_BODY_PATH =
  'M35.4 24.4 H44.9 C46.3 24.4 47.1 26.0 46.1 27.1 L30.7 42.6 H45.6 C47.5 42.6 49.0 44.1 49.0 46.0 C49.0 47.9 47.5 49.4 45.6 49.4 H19.4 C17.5 49.4 16.5 47.2 17.7 45.8 L34.0 25.1 C34.4 24.7 34.9 24.4 35.4 24.4 Z';

const WAVE_SUBTLE_PATH =
  'M17.2 54.0 C25.2 51.6 38.8 51.6 46.8 54.0 C47.6 54.2 47.2 55.4 46.4 55.2 C38.6 53.2 25.4 53.2 17.6 55.2 C16.8 55.4 16.4 54.2 17.2 54.0 Z';

/**
 * Zopalish brand mark & wordmark component.
 * Geometric ocean-crest Z ribbon paired with a stylized Zopa dorsal-fin arc,
 * designed to stay crisp down to 24x24px without cluttered gradients.
 */
export const ZopalishLogo: React.FC<ZopalishLogoProps> = ({
  variant = 'primary',
  theme = 'auto',
  size = 32,
  subtitle,
  className = '',
}) => {
  const isMono = variant === 'monochrome';

  const wordmarkPrimaryColor = isMono
    ? 'text-current'
    : theme === 'light'
      ? 'text-[#0F2749]'
      : theme === 'dark'
        ? 'text-white'
        : 'text-[#0F2749] dark:text-white';

  const wordmarkAccentColor = isMono
    ? 'text-current opacity-85'
    : theme === 'light'
      ? 'text-[#0284C7]'
      : theme === 'dark'
        ? 'text-[#38BDF8]'
        : 'text-[#0284C7] dark:text-[#38BDF8]';

  const subtitleColor = isMono
    ? 'text-current opacity-70'
    : theme === 'light'
      ? 'text-[#505F7D]'
      : theme === 'dark'
        ? 'text-sky-300/80'
        : 'text-[#505F7D] dark:text-sky-300/80';

  const badgeFillClass = isMono
    ? 'fill-transparent stroke-current'
    : theme === 'light'
      ? 'fill-[#0F2749] stroke-[#1E4984]'
      : theme === 'dark'
        ? 'fill-[#0B1D3A] stroke-[#2563EB]/60'
        : 'fill-[#0F2749] stroke-[#1E4984] dark:fill-[#0B1D3A] dark:stroke-[#38BDF8]/40';

  const crestFillClass = isMono ? 'fill-current' : 'fill-[#38BDF8]';
  const bodyFillClass = isMono ? 'fill-current' : 'fill-white';

  const renderMark = (px: number) => (
    <svg
      width={px}
      height={px}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden={variant === 'icon' ? undefined : true}
      role={variant === 'icon' ? 'img' : undefined}
      aria-label={variant === 'icon' ? 'Zopalish' : undefined}
      className="shrink-0"
    >
      {!isMono && (
        <defs>
          <linearGradient id="zopalish-sq-grad" x1="4" y1="2" x2="60" y2="62" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#3B82F6" />
            <stop offset="55%" stopColor="#1761E6" />
            <stop offset="100%" stopColor="#0F47B8" />
          </linearGradient>
        </defs>
      )}
      <rect
        x="2"
        y="2"
        width="60"
        height="60"
        rx="16"
        strokeWidth={isMono ? 2.5 : 1}
        fill={isMono ? 'transparent' : 'url(#zopalish-sq-grad)'}
        stroke={isMono ? 'currentColor' : 'rgba(255,255,255,0.28)'}
        className={isMono ? badgeFillClass : undefined}
      />
      <path d={TOP_CREST_FIN_PATH} fill={isMono ? 'currentColor' : '#BAE6FD'} />
      <path d={LOWER_Z_BODY_PATH} fill={isMono ? 'currentColor' : '#FFFFFF'} />
      <path d={WAVE_SUBTLE_PATH} fill={isMono ? 'currentColor' : '#BAE6FD'} opacity={0.78} />
    </svg>
  );

  if (variant === 'icon') {
    return (
      <span className={`inline-flex items-center justify-center ${className}`.trim()}>
        {renderMark(size)}
      </span>
    );
  }

  const wordmarkSizeClass =
    size >= 40 ? 'text-lg' : size <= 24 ? 'text-xs' : 'text-[15px]';

  if (variant === 'wordmark') {
    return (
      <span className={`inline-flex flex-col leading-none ${className}`.trim()}>
        <span className={`${wordmarkSizeClass} font-extrabold tracking-[-0.03em] ${wordmarkPrimaryColor}`}>
          Zop<span className={wordmarkAccentColor}>alish</span>
        </span>
        {subtitle && (
          <span className={`mt-0.5 truncate text-[10px] font-semibold ${subtitleColor}`}>
            {subtitle}
          </span>
        )}
      </span>
    );
  }

  return (
    <span className={`inline-flex min-w-0 items-center gap-2.5 ${className}`.trim()}>
      {renderMark(size)}
      <span className="min-w-0 leading-none">
        <span
          className={`block truncate ${wordmarkSizeClass} font-extrabold tracking-[-0.03em] ${wordmarkPrimaryColor}`}
        >
          Zop<span className={wordmarkAccentColor}>alish</span>
        </span>
        {subtitle && (
          <span className={`mt-0.5 block truncate text-[10px] font-semibold ${subtitleColor}`}>
            {subtitle}
          </span>
        )}
      </span>
    </span>
  );
};

export default ZopalishLogo;
