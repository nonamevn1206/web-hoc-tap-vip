import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Heart, Sparkles } from 'lucide-react';
import type { ZopaAccessoryId, ZopaExpressionState, ZopaRoomThemeId } from '../lib/zopaBus';
import { ZOPA_40_ANIMATION_STATES } from '../lib/zopaAnimationController';
import type { ZopaMascotCameraAngle, ZopaMascotClipAction } from './ZopaMascot3D';

export interface ZolaRoomStageProps {
  action?: ZopaMascotClipAction;
  expression?: ZopaExpressionState | string;
  cameraAngle?: ZopaMascotCameraAngle;
  onCameraAngleChange?: (angle: ZopaMascotCameraAngle) => void;
  roomTheme?: ZopaRoomThemeId;
  accessory?: ZopaAccessoryId | string;
  reducedMotion?: boolean;
  height?: number;
  nickname?: string;
  className?: string;
  interactive?: boolean;
  onModelLoaded?: (states: string[]) => void;
  onInteract?: (kind?: string) => void;
}

const ANGLE_ORDER: ZopaMascotCameraAngle[] = ['front', 'three_quarter', 'side', 'back'];

const THEME_STYLES: Record<
  ZopaRoomThemeId,
  { label: string; bg: string; glow: string; ring: string }
> = {
  aurora_lagoon: {
    label: 'Rừng Cực Quang',
    bg: 'radial-gradient(circle at 50% 25%, #165e4c 0%, #0d3233 52%, #071923 100%)',
    glow: 'bg-emerald-400/20',
    ring: 'border-emerald-400/35',
  },
  study_room: {
    label: 'Thư Phòng Trường Sơn',
    bg: 'radial-gradient(circle at 50% 25%, #244b3d 0%, #152b29 55%, #0c171b 100%)',
    glow: 'bg-amber-300/20',
    ring: 'border-amber-300/35',
  },
  coral_library: {
    label: 'Thư Viện Ấm Áp',
    bg: 'radial-gradient(circle at 50% 25%, #2b4a5e 0%, #17273b 55%, #0e1624 100%)',
    glow: 'bg-teal-300/20',
    ring: 'border-teal-300/35',
  },
  play_reef: {
    label: 'Trảng Cỏ Xanh',
    bg: 'radial-gradient(circle at 50% 25%, #1b6548 0%, #0f3a34 55%, #081e1f 100%)',
    glow: 'bg-lime-300/20',
    ring: 'border-lime-300/35',
  },
  starlight_cove: {
    label: 'Khu Nghỉ Ngơi Đêm Sao',
    bg: 'radial-gradient(circle at 50% 25%, #28365c 0%, #141c38 55%, #090e20 100%)',
    glow: 'bg-indigo-400/25',
    ring: 'border-indigo-300/35',
  },
};

const ACCESSORY_BADGE: Record<string, string> = {
  aurora_scarf: 'Khăn Choàng Rừng Xanh',
  pearl_shell: 'Huy Hiệu Lá Vàng',
  aurora_headphones: 'Tai Nghe Studio',
  reading_glasses: 'Kính Học Giả',
  explorer_hat: 'Mũ Thám Hiểm',
  pearl_crown: 'Vương Miện Ngọc',
  diving_goggles: 'Kính Bảo Hộ',
  scholar_ribbon: 'Nơ Học Giả',
  star_wand: 'Đũa Ngôi Sao',
};

export const ZolaRoomStage: React.FC<ZolaRoomStageProps> = ({
  action = 'Idle',
  expression = 'idle',
  cameraAngle = 'three_quarter',
  onCameraAngleChange,
  roomTheme = 'starlight_cove',
  accessory = 'aurora_scarf',
  reducedMotion = false,
  height = 390,
  nickname = 'ZOLA',
  className = '',
  interactive = true,
  onModelLoaded,
  onInteract,
}) => {
  const [hearts, setHearts] = useState<number[]>([]);
  const dragStartRef = useRef<number | null>(null);
  const movedRef = useRef(false);

  useEffect(() => {
    onModelLoaded?.(ZOPA_40_ANIMATION_STATES.map((s) => s.key));
  }, [onModelLoaded]);

  const theme = THEME_STYLES[roomTheme] || THEME_STYLES.starlight_cove;

  const { spriteSrc, isBustClip } = useMemo(() => {
    // Turnaround camera views take priority when user inspects angles other than default 3/4
    if (cameraAngle === 'front') return { spriteSrc: '/assets/zola/turnaround/front.webp', isBustClip: false };
    if (cameraAngle === 'side') return { spriteSrc: '/assets/zola/turnaround/side.webp', isBustClip: false };
    if (cameraAngle === 'back') return { spriteSrc: '/assets/zola/turnaround/back.webp', isBustClip: false };

    // Full-body action poses on the studio stage floor
    if (action === 'Wave') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_welcome.webp', isBustClip: false };
    }
    if (action === 'Dance' || action === 'Jump') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_celebration.webp', isBustClip: false };
    }
    if (action === 'PlayBall') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_exploration.webp', isBustClip: false };
    }
    if (action === 'Read') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_reading.webp', isBustClip: false };
    }
    if (action === 'Sleep' || expression === 'sleeping') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_resting.webp', isBustClip: false };
    }

    // Expression-driven staging
    const exp = String(expression || '').toLowerCase();
    if (exp === 'celebrating' || exp === 'leveling_up' || exp === 'dancing') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_celebration.webp', isBustClip: false };
    }
    if (exp === 'listening') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_listening.webp', isBustClip: false };
    }
    if (exp === 'speaking') {
      return {
        spriteSrc: reducedMotion ? '/assets/zola/expressions/zola_expr_speaking.webp' : '/assets/zola/clips/zola_clip_speak.webp',
        isBustClip: true,
      };
    }
    if (exp === 'thinking' || exp === 'confused') {
      return {
        spriteSrc: reducedMotion ? '/assets/zola/expressions/zola_expr_thinking.webp' : '/assets/zola/clips/zola_clip_think.webp',
        isBustClip: true,
      };
    }
    if (exp === 'curious' || exp === 'discovering') {
      return {
        spriteSrc: reducedMotion ? '/assets/zola/expressions/zola_expr_curious.webp' : '/assets/zola/clips/zola_clip_curious.webp',
        isBustClip: true,
      };
    }
    if (exp === 'encouraging') {
      return {
        spriteSrc: reducedMotion ? '/assets/zola/expressions/zola_expr_encouraging.webp' : '/assets/zola/clips/zola_clip_encourage.webp',
        isBustClip: true,
      };
    }
    if (exp === 'excited' || exp === 'happy') {
      return { spriteSrc: '/assets/zola/expressions/zola_expr_excited.webp', isBustClip: true };
    }
    if (exp === 'reading') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_reading.webp', isBustClip: false };
    }
    if (exp === 'greeting') {
      return { spriteSrc: '/assets/zola/poses/zola_pose_welcome.webp', isBustClip: false };
    }

    return { spriteSrc: '/assets/zola/zola_master_512.webp', isBustClip: false };
  }, [action, cameraAngle, expression, reducedMotion]);

  const handleStageTap = () => {
    if (!interactive) return;
    const id = Date.now() + Math.floor(Math.random() * 100);
    setHearts((prev) => [...prev.slice(-4), id]);
    window.setTimeout(() => {
      setHearts((prev) => prev.filter((h) => h !== id));
    }, 900);
    onInteract?.('pet');
  };

  return (
    <div
      data-testid="zola-room-stage"
      data-camera-angle={cameraAngle}
      data-action={action}
      role={interactive ? 'button' : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-label={`Sân khấu linh vật Sao La ${nickname}`}
      onPointerDown={(e) => {
        dragStartRef.current = e.clientX;
        movedRef.current = false;
      }}
      onPointerMove={(e) => {
        if (dragStartRef.current === null || !onCameraAngleChange) return;
        const dx = e.clientX - dragStartRef.current;
        if (Math.abs(dx) > 48) {
          movedRef.current = true;
          dragStartRef.current = e.clientX;
          const idx = ANGLE_ORDER.indexOf(cameraAngle);
          const nextIdx = (idx + (dx > 0 ? 1 : ANGLE_ORDER.length - 1)) % ANGLE_ORDER.length;
          onCameraAngleChange(ANGLE_ORDER[nextIdx]);
        }
      }}
      onPointerUp={() => {
        if (dragStartRef.current !== null && !movedRef.current) {
          handleStageTap();
        }
        dragStartRef.current = null;
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handleStageTap();
        }
      }}
      style={{ height: `${height}px`, background: theme.bg }}
      className={`relative flex w-full cursor-pointer select-none flex-col items-center justify-center overflow-hidden rounded-2xl border border-slate-700/60 shadow-inner ${className}`}
    >
      {/* Ambient aura & floor stage ring */}
      <div className={`pointer-events-none absolute h-56 w-56 rounded-full blur-3xl ${theme.glow}`} />
      <div
        className={`pointer-events-none absolute bottom-12 h-14 w-56 rounded-[100%] border ${theme.ring} bg-white/5`}
      />

      {/* Equipped accessory & angle pill */}
      <div className="pointer-events-none absolute left-3 top-3 flex items-center gap-1.5 rounded-full border border-white/15 bg-black/35 px-3 py-1 text-[11px] font-bold text-emerald-100 backdrop-blur-sm">
        <Sparkles className="h-3 w-3 text-amber-300" />
        <span>
          {nickname} · {ACCESSORY_BADGE[String(accessory)] || 'Học giả Sao La'}
        </span>
      </div>

      {/* Main ZOLA Saola character render */}
      <img
        src={spriteSrc}
        alt={`Linh vật Sao La ${nickname}`}
        draggable={false}
        style={
          isBustClip
            ? {
                WebkitMaskImage: 'linear-gradient(to bottom, black 80%, transparent 100%)',
                maskImage: 'linear-gradient(to bottom, black 80%, transparent 100%)',
              }
            : undefined
        }
        onError={(e) => {
          const img = e.currentTarget;
          if (!img.dataset.fallbackUsed) {
            img.dataset.fallbackUsed = '1';
            img.src = '/assets/zola/zola_minimal_icon.svg';
          }
        }}
        className="relative z-10 h-[288px] w-[288px] object-contain drop-shadow-[0_18px_28px_rgba(0,0,0,0.45)] transition-transform duration-200 hover:scale-[1.03]"
      />

      {/* Floating hearts on pet/tap */}
      {hearts.map((hid, idx) => (
        <div
          key={hid}
          style={{ left: `calc(50% + ${(idx % 2 === 0 ? -1 : 1) * 28}px)` }}
          className="pointer-events-none absolute top-16 z-20 animate-bounce text-rose-400"
        >
          <Heart className="h-5 w-5 fill-rose-400" />
        </div>
      ))}

      {/* Studio interaction hint */}
      <div className="pointer-events-none absolute bottom-3 z-20 rounded-full border border-white/15 bg-black/55 px-3.5 py-1 text-[11px] font-semibold text-white backdrop-blur-sm">
        Chạm để chơi cùng {nickname} · Kéo ngang hoặc chọn góc để xoay {theme.label}
      </div>
    </div>
  );
};

export default ZolaRoomStage;
