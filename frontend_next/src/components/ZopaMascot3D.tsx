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
  skyTop: string;
  skyBottom: string;
  hillBack: string;
  hillFront: string;
  accent: string;
  isNight?: boolean;
}

const ZONE_STYLES: Record<ZopaRoomThemeId, ZoneStyle> = {
  aurora_lagoon: {
    label_vi: 'Rừng Cực Quang',
    skyTop: '#D1FAE5',
    skyBottom: '#6EE7B7',
    hillBack: '#34D399',
    hillFront: '#10B981',
    accent: '#FEF08A',
  },
  study_room: {
    label_vi: 'Phòng học Học Giả',
    skyTop: '#FEF3C7',
    skyBottom: '#E0F2FE',
    hillBack: '#99F6E4',
    hillFront: '#2DD4BF',
    accent: '#FDE68A',
  },
  coral_library: {
    label_vi: 'Thư viện Trường Sơn',
    skyTop: '#FFEDD5',
    skyBottom: '#FEF9C3',
    hillBack: '#FDBA74',
    hillFront: '#F59E0B',
    accent: '#FDE68A',
  },
  play_reef: {
    label_vi: 'Trảng Cỏ Xanh',
    skyTop: '#BAE6FD',
    skyBottom: '#DCFCE7',
    hillBack: '#86EFAC',
    hillFront: '#22C55E',
    accent: '#FFFFFF',
  },
  starlight_cove: {
    label_vi: 'Khu nghỉ ngơi Đêm Sao',
    skyTop: '#1E1B4B',
    skyBottom: '#0F766E',
    hillBack: '#115E59',
    hillFront: '#064E3B',
    accent: '#FEF08A',
    isNight: true,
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

  const charSize = Math.max(185, Math.min(315, Math.round(height * (compact ? 0.72 : 0.8))));

  const handleCharacterInteract = () => {
    if (!interactive) return;
    const next = tapCount + 1;
    setTapCount(next);
    const msg = QUICK_CHEERS_VI[next % QUICK_CHEERS_VI.length];
    setCheerMsg(msg);
    window.setTimeout(() => {
      setCheerMsg((cur) => (cur === msg ? null : cur));
    }, 2200);
    onInteract?.('pet');
  };

  return (
    <div
      data-testid="zopa-3d-pet-room"
      data-zopa-mascot-canvas="zola_saola_cartoon_2d"
      data-zopa-zone={roomTheme}
      data-ball-bounces={tapCount}
      style={{
        height: `${height}px`,
        background: `linear-gradient(180deg, ${zoneCfg.skyTop} 0%, ${zoneCfg.skyBottom} 100%)`,
      }}
      className={`relative flex flex-col items-center justify-center overflow-hidden rounded-2xl border border-emerald-950/10 shadow-inner select-none ${className}`}
    >
      {/* Duolingo-Inspired Flat-Vector Illustrated Scene Backdrop */}
      <svg
        aria-hidden="true"
        viewBox="0 0 800 400"
        preserveAspectRatio="xMidYMid slice"
        className="pointer-events-none absolute inset-0 h-full w-full"
      >
        {/* Sky Decor: Sunbeams, Fluffy Pill Clouds, or Smiling Moon & Stars */}
        {zoneCfg.isNight ? (
          <g>
            <circle cx="670" cy="82" r="34" fill="#FEF08A" />
            <circle cx="684" cy="74" r="28" fill={zoneCfg.skyTop} />
            <circle cx="140" cy="70" r="4" fill="#FEF9C3" />
            <circle cx="215" cy="110" r="3" fill="#BAE6FD" />
            <circle cx="530" cy="64" r="4.5" fill="#FEF08A" />
            <circle cx="735" cy="138" r="3" fill="#FFFFFF" />
            <path d="M180 56 L183 63 L190 64 L185 69 L186 76 L180 72 L174 76 L175 69 L170 64 L177 63 Z" fill="#FDE047" />
          </g>
        ) : roomTheme === 'study_room' ? (
          <g opacity="0.65">
            <rect x="78" y="42" width="110" height="128" rx="22" fill="#FFFFFF" />
            <rect x="92" y="56" width="38" height="44" rx="10" fill="#BAE6FD" />
            <rect x="136" y="56" width="38" height="44" rx="10" fill="#BAE6FD" />
            <rect x="92" y="106" width="82" height="48" rx="10" fill="#E0F2FE" />
            <polygon points="188,42 360,310 190,310 78,170" fill="#FFFFFF" opacity="0.24" />
          </g>
        ) : roomTheme === 'coral_library' ? (
          <g opacity="0.5">
            <rect x="64" y="50" width="96" height="220" rx="18" fill="#FDBA74" />
            <rect x="80" y="72" width="64" height="14" rx="7" fill="#FFFFFF" />
            <rect x="80" y="114" width="64" height="14" rx="7" fill="#FFFFFF" />
            <rect x="80" y="156" width="64" height="14" rx="7" fill="#FFFFFF" />
            <rect x="640" y="50" width="96" height="220" rx="18" fill="#FDBA74" />
            <rect x="656" y="72" width="64" height="14" rx="7" fill="#FFFFFF" />
            <rect x="656" y="114" width="64" height="14" rx="7" fill="#FFFFFF" />
          </g>
        ) : (
          <g opacity="0.72">
            {/* Soft Duo-Style Aurora Wave & Pill Clouds */}
            <path
              d="M0 105 C170 40 310 155 490 85 C630 30 720 110 800 75 L800 0 L0 0 Z"
              fill={zoneCfg.accent}
              opacity="0.32"
            />
            <rect x="84" y="64" width="116" height="32" rx="16" fill="#FFFFFF" opacity="0.78" />
            <rect x="112" y="50" width="64" height="28" rx="14" fill="#FFFFFF" opacity="0.78" />
            <rect x="598" y="82" width="132" height="34" rx="17" fill="#FFFFFF" opacity="0.72" />
            <rect x="628" y="66" width="72" height="30" rx="15" fill="#FFFFFF" opacity="0.72" />
          </g>
        )}

        {/* Rolling Geometric Flat-Vector Hills */}
        <path
          d="M-40 315 C140 238 300 250 450 288 C580 322 690 245 840 280 L840 420 L-40 420 Z"
          fill={zoneCfg.hillBack}
        />
        <path
          d="M-40 335 C190 296 360 338 560 306 C680 287 760 310 840 328 L840 420 L-40 420 Z"
          fill={zoneCfg.hillFront}
        />

        {/* Subtle Stylized Ground Stage Pad */}
        <ellipse cx="400" cy="348" rx="150" ry="22" fill="#FFFFFF" opacity={zoneCfg.isNight ? 0.12 : 0.25} />
      </svg>

      {/* Quick Cartoon Speech Bubble (shown when interacted with) */}
      {cheerMsg && (
        <div
          data-testid="zola-cartoon-speech-bubble"
          className="pointer-events-none absolute top-3.5 left-1/2 z-20 -translate-x-1/2 rounded-2xl border border-emerald-300/90 bg-white/95 px-4 py-1.5 text-center text-xs font-extrabold text-emerald-900 shadow-lg backdrop-blur-xs"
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

      <div className="pointer-events-none absolute bottom-3 left-3 inline-flex items-center gap-1.5 rounded-full bg-slate-950/65 px-3 py-1 text-[11px] font-bold text-white backdrop-blur-xs">
        <span>Chạm để vuốt ve {nickname} · Đưa chuột hoặc đọc bài để xem mắt theo dõi · {zoneCfg.label_vi}</span>
      </div>
    </div>
  );
};

export default ZopaMascot3D;
