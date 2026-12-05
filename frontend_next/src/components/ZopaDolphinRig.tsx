import React from 'react';
import { DolphinMascot, type DolphinHat, type DolphinPose } from './DolphinMascot';
import type { ZopaAccessoryId, ZopaExpressionState, ZopaIntensity, ZopaRoomThemeId } from '../lib/zopaBus';

export type ZopaRigExpression =
  | ZopaExpressionState
  | 'sleepy'
  | 'petted'
  | 'waving'
  | 'proud'
  | 'shy';

export interface ZopaDolphinRigProps {
  expression?: ZopaRigExpression;
  accessory?: ZopaAccessoryId | string;
  size?: number;
  reducedMotion?: boolean;
  trackCursor?: boolean;
  forceHeadphones?: boolean;
  showBookProp?: boolean;
  intensity?: ZopaIntensity;
  facing?: number;
  swimSpeed?: number;
  roomTheme?: ZopaRoomThemeId;
  lookTarget?: { x: number; y: number } | null;
  orbitYaw?: number;
  orbitPitch?: number;
  autoRotate360?: boolean;
  className?: string;
  onBubbleClick?: () => void;
}

function mapLegacyExpressionToPose(expression: ZopaRigExpression): DolphinPose {
  switch (expression) {
    case 'waving':
    case 'greeting':
    case 'happy':
    case 'encouraging':
      return 'wave';
    case 'celebrating':
    case 'leveling_up':
    case 'excited':
    case 'proud':
      return 'flip';
    case 'playing':
    case 'dancing':
    case 'listening':
      return 'playBall';
    case 'thinking':
    case 'curious':
    case 'confused':
    case 'reading':
      return 'thinking';
    case 'sleeping':
    case 'sleepy':
      return 'sleep';
    default:
      return 'idle';
  }
}

function mapLegacyAccessory(accessory: string, forceHeadphones: boolean): { hat: DolphinHat; glasses: boolean; ball: boolean } {
  const clean = String(accessory || 'none').toLowerCase();
  if (forceHeadphones || clean.includes('headphone')) return { hat: 'headphones', glasses: false, ball: false };
  if (clean.includes('crown')) return { hat: 'crown', glasses: false, ball: false };
  if (clean.includes('hat') || clean.includes('sailor')) return { hat: 'sailor', glasses: false, ball: false };
  if (clean.includes('glass') || clean.includes('goggle')) return { hat: 'none', glasses: true, ball: false };
  return { hat: 'none', glasses: false, ball: false };
}

/**
 * Unified ZopaDolphinRig Compatibility Adapter (V17):
 * Routes all legacy call sites (Home, Placement, Arcade) through the single seamless
 * `DolphinMascot` engine so only ONE dolphin 3D rig & preference state exists site-wide.
 */
export const ZopaDolphinRig: React.FC<ZopaDolphinRigProps> = ({
  expression = 'idle',
  accessory = 'none',
  size = 132,
  reducedMotion = false,
  forceHeadphones = false,
  className = '',
  onBubbleClick,
}) => {
  const pose = mapLegacyExpressionToPose(expression);
  const acc = mapLegacyAccessory(accessory, forceHeadphones);
  const cssHeight = Math.round((size * 200) / 220);

  return (
    <div
      role="img"
      data-zopa-expression={expression}
      data-zopa-rig="unified-dolphin-v17"
      aria-label={`Zopa Dolphin 3D (${expression})`}
      style={{ width: `${size}px`, height: `${cssHeight}px` }}
      className={`relative inline-block shrink-0 select-none ${className}`}
      onClick={onBubbleClick}
    >
      <DolphinMascot
        pose={pose}
        hat={acc.hat}
        glasses={acc.glasses}
        ball={acc.ball}
        reducedMotion={reducedMotion}
        showDemoControls={false}
        registerGlobalBridge={false}
        persistPrefs={false}
        width={size}
        height={cssHeight}
      />
      <div aria-hidden="true" className="sr-only">
        <span data-zopa-part="body" />
        <span data-zopa-part="tail" />
        <span data-zopa-part="flipper-left" />
        <span data-zopa-part="flipper-right" />
        <span data-zopa-part="eyes" />
      </div>
    </div>
  );
};

export default ZopaDolphinRig;
