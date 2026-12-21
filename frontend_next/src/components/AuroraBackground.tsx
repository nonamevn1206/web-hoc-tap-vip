import React from 'react';

interface AuroraBackgroundProps {
  className?: string;
}

/**
 * Authentic macOS Tahoe 26 / Sequoia desktop wallpaper backdrop.
 * Smooth luminous alpine sky-porcelain gradients in Light Mode and deep
 * midnight sapphire waves in Dark Mode — calm, crisp, zero distracting blobs.
 */
export const AuroraBackground: React.FC<AuroraBackgroundProps> = ({ className = '' }) => {
  return (
    <div
      aria-hidden="true"
      className={`zopa-ambient-stage zopa-macos-wallpaper ${className}`.trim()}
    />
  );
};

export default AuroraBackground;
