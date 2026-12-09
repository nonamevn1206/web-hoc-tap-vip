import React, { useEffect, useMemo, useState } from 'react';
import type { ZopaAccessoryId, ZopaExpressionState, ZopaRoomThemeId } from '../lib/zopaBus';
import { sharedZopaController } from '../lib/zopaAnimationController';
import { ZolaLivingVector } from './ZolaLivingVector';

export type ZopaMascotClipAction = 'Idle' | 'Wave' | 'Dance' | 'Jump' | 'PlayBall' | 'Read' | 'Sleep';
export type ZopaMascotCameraAngle = 'three_quarter' | 'front' | 'side' | 'back';

export interface ZopaMascot3DProps {
  action?: ZopaMascotClipAction;
  expression?: ZopaExpressionState | string;
  cameraAngle?: ZopaMascotCameraAngle;
  roomTheme?: ZopaRoomThemeId;
  accessory?: ZopaAccessoryId | string;
  reducedMotion?: boolean;
  compact?: boolean;
  height?: number;
  nickname?: string;
  className?: string;
  interactive?: boolean;
  onModelLoaded?: (states: string[]) => void;
  onInteract?: (kind?: string) => void;
}

interface ZoneStyle {
  label_vi: string;
  bgGradient: string;
  ringColor: string;
  particleColor: string;
}

const ZONE_STYLES: Record<ZopaRoomThemeId, ZoneStyle> = {
  aurora_lagoon: {
    label_vi: 'Rừng Cực Quang',
    bgGradient: 'linear-gradient(155deg, #062c22 0%, #0e4a3b 48%, #0f172a 100%)',
    ringColor: 'rgba(52, 211, 153, 0.45)',
    particleColor: '#6ee7b7',
  },
  study_room: {
    label_vi: 'Phòng học Học Giả',
    bgGradient: 'linear-gradient(155deg, #132a24 0%, #1e293b 55%, #0f172a 100%)',
    ringColor: 'rgba(16, 185, 129, 0.42)',
    particleColor: '#a7f3d0',
  },
  coral_library: {
    label_vi: 'Thư viện Trường Sơn',
    bgGradient: 'linear-gradient(155deg, #1e293b 0%, #14352d 52%, #451a03 100%)',
    ringColor: 'rgba(251, 191, 36, 0.42)',
    particleColor: '#fde68a',
  },
  play_reef: {
    label_vi: 'Trảng Cỏ Xanh',
    bgGradient: 'linear-gradient(155deg, #064e3b 0%, #047857 50%, #0f172a 100%)',
    ringColor: 'rgba(94, 234, 212, 0.48)',
    particleColor: '#99f6e4',
  },
  starlight_cove: {
    label_vi: 'Khu nghỉ ngơi Đêm Sao',
    bgGradient: 'linear-gradient(155deg, #090d1a 0%, #112a26 54%, #1e1b4b 100%)',
    ringColor: 'rgba(110, 231, 183, 0.42)',
    particleColor: '#bae6fd',
  },
};

const QUICK_CHEERS_VI = [
  'Hôm nay tụi mình học thêm từ mới nhé!',
  'Bạn làm tốt lắm! Cố gắng thêm chút nữa nào!',
  'Chạm vào mình bất cứ lúc nào để nạp năng lượng nha!',
  'Mỗi ngày 5 phút tiếng Anh cũng tạo nên kỳ tích!',
];

export const ZopaMascot3D: React.FC<ZopaMascot3DProps> = ({
  action = 'Idle',
  expression = 'idle',
  cameraAngle = 'three_quarter',
  roomTheme = 'aurora_lagoon',
  accessory = 'aurora_scarf',
  reducedMotion = false,
  compact = false,
  height = 360,
  nickname = 'ZOLA',
  className = '',
  interactive = true,
  onModelLoaded,
  onInteract,
}) => {
  const [tapCount, setTapCount] = useState(0);
  const [cheerMsg, setCheerMsg] = useState<string | null>(null);

  useEffect(() => {
    onModelLoaded?.(sharedZopaController.getAllStates().map((st) => st.key));
  }, [onModelLoaded]);

  const zoneCfg = ZONE_STYLES[roomTheme] || ZONE_STYLES.aurora_lagoon;
  const flipFacing = useMemo<'center' | 'left' | 'right'>(() => {
    if (cameraAngle === 'side') return 'right';
    if (cameraAngle === 'back') return 'left';
    return 'center';
  }, [cameraAngle]);

  const charSize = Math.max(180, Math.min(315, Math.round(height * (compact ? 0.72 : 0.78))));

  const handleCharacterInteract = () => {
    if (!interactive) return;
    const next = tapCount + 1;
    setTapCount(next);
    setCheerMsg(QUICK_CHEERS_VI[next % QUICK_CHEERS_VI.length]);
    window.setTimeout(() => {
      setCheerMsg((cur) => (cur === QUICK_CHEERS_VI[next % QUICK_CHEERS_VI.length] ? null : cur));
    }, 2200);
    onInteract?.('pet');
  };

  return (
    <div
      data-testid="zopa-3d-pet-room"
      data-zopa-mascot-canvas="zola_saola_cartoon_2d"
      data-zopa-zone={roomTheme}
      data-ball-bounces={tapCount}
      style={{ height: `${height}px`, background: zoneCfg.bgGradient }}
      className={`relative flex flex-col items-center justify-center overflow-hidden rounded-2xl border border-white/15 shadow-inner select-none ${className}`}
    >
      {/* Subtle scenic luminous atmosphere & glowing ring */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-70"
        style={{
          backgroundImage: `radial-gradient(circle at 18% 22%, ${zoneCfg.particleColor}24 0, transparent 22%), radial-gradient(circle at 82% 28%, ${zoneCfg.particleColor}20 0, transparent 26%), radial-gradient(circle at 50% 65%, ${zoneCfg.ringColor} 0, transparent 52%)`,
        }}
      />

      {/* Glowing ground halo */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-10 h-14 w-64 rounded-full blur-md"
        style={{
          background: zoneCfg.ringColor,
          opacity: 0.38,
        }}
      />

      {/* Quick Cartoon Speech Bubble (shown when interacted with) */}
      {cheerMsg && (
        <div
          data-testid="zola-cartoon-speech-bubble"
          className="pointer-events-none absolute top-3.5 left-1/2 z-20 -translate-x-1/2 rounded-2xl border border-emerald-200/80 bg-white/95 px-3.5 py-1.5 text-center text-xs font-extrabold text-emerald-900 shadow-lg backdrop-blur-xs"
        >
          {cheerMsg}
        </div>
      )}

      {/* Living Duolingo-Style Interactive Vector ZOLA */}
      <div className="relative z-10 flex items-center justify-center">
        <ZolaLivingVector
          action={action}
          expression={expression}
          accessory={accessory}
          flipFacing={flipFacing}
          compact={compact}
          size={charSize}
          reducedMotion={reducedMotion}
          interactive={interactive}
          nickname={nickname}
          onInteract={handleCharacterInteract}
        />
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 inline-flex items-center gap-1.5 rounded-full bg-slate-950/60 px-3 py-1 text-[11px] font-bold text-sky-100 backdrop-blur-xs">
        <span>Chạm để vuốt ve {nickname} · Đưa chuột hoặc đọc bài để xem mắt theo dõi · {zoneCfg.label_vi}</span>
      </div>
    </div>
  );
};

export default ZopaMascot3D;
