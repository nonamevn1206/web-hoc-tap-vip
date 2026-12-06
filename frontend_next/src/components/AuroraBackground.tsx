import React from 'react';

interface AuroraBackgroundProps {
  className?: string;
}

/**
 * Clean Busuu/Linear crisp neutral backdrop.
 * Zero heavy off-screen blur blobs or distracting background animations.
 */
export const AuroraBackground: React.FC<AuroraBackgroundProps> = ({ className = '' }) => {
  return (
    <div
      aria-hidden="true"
      data-aurora-paused="true"
      className={`pointer-events-none fixed inset-0 -z-10 bg-[var(--bg)] transition-colors duration-200 ${className}`.trim()}
    />
  );
};

export default AuroraBackground;
