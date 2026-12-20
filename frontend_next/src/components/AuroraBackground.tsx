import React from 'react';

interface AuroraBackgroundProps {
  className?: string;
}

/**
 * macOS Tahoe 26 soft studio skylight backdrop.
 * Lightweight two-orb radial ambient stage so crystal Liquid Glass surfaces
 * refract genuine subtle color depth in both Light and Dark modes.
 */
export const AuroraBackground: React.FC<AuroraBackgroundProps> = ({ className = '' }) => {
  return (
    <div
      aria-hidden="true"
      className={`zopa-ambient-stage ${className}`.trim()}
    >
      <span className="zopa-liquid-orb orb-sky" />
      <span className="zopa-liquid-orb orb-mint" />
    </div>
  );
};

export default AuroraBackground;
