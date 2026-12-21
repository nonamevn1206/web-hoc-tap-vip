import React from 'react';

interface AuroraBackgroundProps {
  className?: string;
}

/**
 * Authentic macOS Tahoe 26 / iOS 26 living studio skylight backdrop.
 * Uses pure GPU-composited radial-gradient orbs (ZERO runtime filter: blur)
 * so frosted Liquid Glass visibly breathes and refracts smoothly at 60/120 FPS.
 */
export const AuroraBackground: React.FC<AuroraBackgroundProps> = ({ className = '' }) => {
  return (
    <div
      aria-hidden="true"
      className={`zopa-ambient-stage zopa-macos-wallpaper ${className}`.trim()}
    >
      <span className="zopa-skylight-orb orb-sapphire" />
      <span className="zopa-skylight-orb orb-ice" />
      <span className="zopa-skylight-orb orb-pearl" />
    </div>
  );
};

export default AuroraBackground;
