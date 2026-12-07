import React, { Suspense, useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Award,
  BookOpen,
  Bot,
  Check,
  Crown,
  Glasses,
  GraduationCap,
  Headphones,
  Heart,
  Lock,
  Music2,
  Pencil,
  RefreshCw,
  Settings,
  Shell,
  Shirt,
  Smile,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { useLearnerPreferences } from '../components/Layout';
import type {
  ZopaMascotCameraAngle,
  ZopaMascotClipAction,
  ZopaMascotModelId,
} from '../components/ZopaMascot3D';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { ZOPA_MOTION_TOKENS } from '../lib/motion';
import {
  DEFAULT_ZOPA_DISPLAY_SETTINGS,
  ZOPA_EXPRESSIONS,
  zopaBus,
  type ZopaAccessoryId,
  type ZopaBackendEventType,
  type ZopaDisplaySettings,
  type ZopaExpressionState,
  type ZopaIntensity,
  type ZopaRoomThemeId,
  type ZopaSettingsPatch,
} from '../lib/zopaBus';

const ZopaMascot3D = React.lazy(() => import('../components/ZopaMascot3D'));

interface CompanionAccessoryInfo {
  id: ZopaAccessoryId;
  name_vi: string;
  desc_vi: string;
  unlock_hint_vi: string;
  unlocked: boolean;
  equipped: boolean;
}

interface CompanionDailyActivity {
  id: string;
  label_vi: string;
  count: number;
  target: number;
  completed: boolean;
  lifetime_count: number;
}

interface CompanionRoomState {
  nickname: string;
  xp: number;
  level: number;
  xp_in_level: number;
  xp_for_next_level: number;
  friendship_pts: number;
  friendship_tier: {
    tier: number;
    key: string;
    name_vi: string;
    min_pts: number;
    next_tier_name_vi: string | null;
    next_tier_min_pts: number | null;
  };
  current_mood: ZopaExpressionState;
  equipped_accessory: ZopaAccessoryId | string;
  room_theme: ZopaRoomThemeId;
  unlocked_accessories: string[];
  accessories_catalog: CompanionAccessoryInfo[];
  unlocked_expressions: ZopaExpressionState[];
  daily_activities: CompanionDailyActivity[];
  settings: ZopaDisplaySettings;
}

const FALLBACK_ACCESSORIES_CATALOG: CompanionAccessoryInfo[] = [
  {
    id: 'aurora_scarf',
    name_vi: 'Khăn Aurora',
    desc_vi: 'Khăn choàng cực quang ấm áp (mặc định)',
    unlock_hint_vi: 'Mở khóa sẵn cho người bạn mới',
    unlocked: true,
    equipped: true,
  },
  {
    id: 'pearl_shell',
    name_vi: 'Huy Hiệu Ngọc Trai',
    desc_vi: 'Huy hiệu lấp lánh (mặc định)',
    unlock_hint_vi: 'Mở khóa sẵn cho người bạn mới',
    unlocked: true,
    equipped: false,
  },
  {
    id: 'reading_glasses',
    name_vi: 'Kính Đọc Sách',
    desc_vi: 'Gọng kính tròn dịu mắt khi đọc truyện & bài học',
    unlock_hint_vi: 'Cần 30 XP hoặc hoàn thành 1 bài đọc',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'aurora_headphones',
    name_vi: 'Tai Nghe Aurora',
    desc_vi: 'Tai nghe phát sáng theo nhịp nhạc tiếng Anh',
    unlock_hint_vi: 'Cần 50 XP hoặc nghe 1 bài hát / audio',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'explorer_hat',
    name_vi: 'Mũ Thám Hiểm',
    desc_vi: 'Mũ đồng hành chinh phục các cột mốc kiến thức',
    unlock_hint_vi: 'Cần Cấp 2 (100 XP) hoặc 10 hoạt động',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'diving_goggles',
    name_vi: 'Kính Phi Hành Gia',
    desc_vi: 'Kính bảo hộ giúp Zopa săn sao kiến thức',
    unlock_hint_vi: 'Cần 5 hoạt động tương tác hoặc 120 XP',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'scholar_ribbon',
    name_vi: 'Nơ Học Giả',
    desc_vi: 'Nơ ruy băng dành cho chuỗi câu trả lời chính xác',
    unlock_hint_vi: 'Cần 10 câu đúng hoặc 200 XP',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'star_wand',
    name_vi: 'Đũa Phép Ánh Sao',
    desc_vi: 'Đũa sao phát sáng cổ vũ khi luyện AI & Game',
    unlock_hint_vi: 'Cần 2 game thắng, 3 AI Tutor hoặc 300 XP',
    unlocked: false,
    equipped: false,
  },
  {
    id: 'pearl_crown',
    name_vi: 'Vương Miện Tri Kỷ',
    desc_vi: 'Vương miện tình bạn sâu sắc cùng Zopa',
    unlock_hint_vi: 'Cần Cấp 5 (400 XP) hoặc 250 điểm thân thiết',
    unlocked: false,
    equipped: false,
  },
];

const EXPRESSION_META: Record<
  ZopaExpressionState,
  { label: string; hint: string; glyph: string }
> = {
  idle: { label: 'Thư giãn', hint: 'Mở khóa sẵn', glyph: '😌' },
  swimming: { label: 'Di chuyển', hint: 'Mở khóa sẵn', glyph: '🚀' },
  greeting: { label: 'Chào hỏi', hint: 'Mở khóa sẵn', glyph: '👋' },
  floating: { label: 'Nhẹ nhàng', hint: 'Mở khóa sẵn', glyph: '✨' },
  blinking: { label: 'Chớp mắt', hint: 'Mở khóa sẵn', glyph: '👀' },
  looking_around: { label: 'Quan sát', hint: 'Mở khóa sẵn', glyph: '🧭' },
  following_cursor: { label: 'Tương tác', hint: 'Mở khóa sẵn', glyph: '🎯' },
  happy: { label: 'Vui vẻ', hint: 'Mở khóa sẵn', glyph: '😄' },
  curious: { label: 'Tò mò', hint: 'Mở khóa sẵn', glyph: '🧐' },
  playing: { label: 'Nô đùa', hint: 'Tương tác cùng Zopa 1 lần (10 XP)', glyph: '🎈' },
  waking_up: { label: 'Thức giấc', hint: 'Tương tác cùng Zopa 1 lần (10 XP)', glyph: '🌅' },
  sleeping: { label: 'Ngủ yên', hint: 'Tương tác cùng Zopa 1 lần (10 XP)', glyph: '💤' },
  reading: { label: 'Đọc sách', hint: 'Đọc 1 truyện, đúng 1 câu hoặc 15 XP', glyph: '📖' },
  thinking: { label: 'Suy nghĩ', hint: 'Đọc 1 truyện, đúng 1 câu hoặc 15 XP', glyph: '💭' },
  speaking: { label: 'Trò chuyện', hint: 'Hỏi AI Tutor, luyện câu hoặc 20 XP', glyph: '💬' },
  encouraging: { label: 'Cổ vũ', hint: 'Hỏi AI Tutor, luyện câu hoặc 20 XP', glyph: '💪' },
  confused: { label: 'Bối rối', hint: 'Luyện tập thử thách câu hoặc 20 XP', glyph: '❓' },
  listening: { label: 'Lắng nghe', hint: 'Nghe 1 bài hát/audio hoặc 30 XP', glyph: '🎧' },
  dancing: { label: 'Nhún nhảy', hint: 'Nghe 1 bài hát/audio hoặc 30 XP', glyph: '🎵' },
  excited: { label: 'Hào hứng', hint: 'Hoàn thành 1 bài/game hoặc 60 XP', glyph: '🤩' },
  celebrating: { label: 'Ăn mừng', hint: 'Hoàn thành 1 bài/game hoặc 60 XP', glyph: '🎉' },
  discovering: { label: 'Khám phá', hint: 'Hoàn thành 1 bài/game hoặc 60 XP', glyph: '🌟' },
  leveling_up: { label: 'Thăng cấp', hint: 'Đạt Cấp 2 (100 XP)', glyph: '👑' },
};

const STUDIO_THEMES: Array<{ id: ZopaRoomThemeId; label: string }> = [
  { id: 'aurora_lagoon', label: 'Studio Cực Quang' },
  { id: 'coral_library', label: 'Thư Viện Ấm Áp' },
  { id: 'starlight_cove', label: 'Studio Đêm Sao' },
];

const FRIENDSHIP_MILESTONES = [
  { tier: 1, name: 'Bạn Mới Quen', minPts: 0, note: 'Khởi đầu hành trình dịu êm cùng Zopa' },
  { tier: 2, name: 'Bạn Đồng Hành', minPts: 50, note: 'Cùng nhau duy trì thói quen học nhẹ nhàng' },
  { tier: 3, name: 'Bạn Thân Học Tập', minPts: 150, note: 'Zopa luôn hiểu nhịp học của riêng bạn' },
  { tier: 4, name: 'Tri Kỷ Aurora', minPts: 300, note: 'Đồng hành qua hàng trăm bài học và câu chuyện' },
  { tier: 5, name: 'Huyền Thoại Tri Thức', minPts: 600, note: 'Tình bạn rực sáng qua mọi cột mốc luyện tập' },
];

const DEFAULT_ROOM_STATE: CompanionRoomState = {
  nickname: 'Zopa',
  xp: 0,
  level: 1,
  xp_in_level: 0,
  xp_for_next_level: 100,
  friendship_pts: 0,
  friendship_tier: {
    tier: 1,
    key: 'new_friend',
    name_vi: 'Bạn Mới Quen',
    min_pts: 0,
    next_tier_name_vi: 'Bạn Đồng Hành',
    next_tier_min_pts: 50,
  },
  current_mood: 'floating',
  equipped_accessory: 'aurora_headphones',
  room_theme: 'aurora_lagoon',
  unlocked_accessories: ['aurora_scarf', 'pearl_shell'],
  accessories_catalog: FALLBACK_ACCESSORIES_CATALOG,
  unlocked_expressions: [
    'idle',
    'swimming',
    'greeting',
    'floating',
    'blinking',
    'looking_around',
    'following_cursor',
    'happy',
    'curious',
  ],
  daily_activities: [],
  settings: { ...DEFAULT_ZOPA_DISPLAY_SETTINGS },
};

const MASCOT_MODEL_STORAGE_KEY = 'zopa_mascot_model_v25_0';
const STAGING_MODELS: Array<{ id: ZopaMascotModelId; label: string; file: string; activeCls: string }> = [
  { id: 'aqua_chibi', label: 'Aqua Chibi', file: 'ZopaAquaChibi.gltf', activeCls: 'bg-sky-600 text-white shadow-xs' },
  { id: 'bubble_fish', label: 'Bubble Fish', file: 'ZopaBubbleFish.gltf', activeCls: 'bg-teal-600 text-white shadow-xs' },
  { id: 'chibi_dragon', label: 'Chibi Dragon', file: 'ZopaChibiDragon.gltf', activeCls: 'bg-indigo-600 text-white shadow-xs' },
  { id: 'chibi_cat', label: 'Chibi Cat', file: 'ZopaChibiCat.gltf', activeCls: 'bg-amber-600 text-white shadow-xs' },
];
const CAMERA_ANGLES: Array<{ id: ZopaMascotCameraAngle; label: string }> = [
  { id: 'three_quarter', label: 'Góc 3/4' },
  { id: 'front', label: 'Chính diện' },
  { id: 'side', label: 'Nghiêng' },
  { id: 'back', label: 'Phía sau' },
];

const AccessoryIconBadge: React.FC<{ id: ZopaAccessoryId | string }> = ({ id }) => {
  const iconCls = 'h-5 w-5 text-teal-700 dark:text-teal-300';
  const renderIcon = () => {
    switch (id) {
      case 'reading_glasses':
      case 'diving_goggles':
        return <Glasses className={iconCls} />;
      case 'aurora_headphones':
        return <Headphones className={iconCls} />;
      case 'pearl_crown':
        return <Crown className="h-5 w-5 text-amber-500" />;
      case 'star_wand':
        return <Wand2 className="h-5 w-5 text-violet-600 dark:text-violet-300" />;
      case 'explorer_hat':
      case 'scholar_ribbon':
        return <GraduationCap className={iconCls} />;
      case 'pearl_shell':
        return <Shell className={iconCls} />;
      case 'aurora_scarf':
        return <Shirt className={iconCls} />;
      default:
        return <Sparkles className={iconCls} />;
    }
  };
  return (
    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-teal-200/70 bg-gradient-to-br from-teal-50 via-sky-50 to-indigo-50 dark:border-teal-800/60 dark:from-slate-800 dark:via-slate-800 dark:to-indigo-950/70">
      {renderIcon()}
    </div>
  );
};

export const ZopaRoomPage: React.FC = () => {
  const { effectiveReducedMotion } = useLearnerPreferences();
  const [state, setState] = useState<CompanionRoomState>(DEFAULT_ROOM_STATE);
  const [previewMood, setPreviewMood] = useState<ZopaExpressionState>('floating');
  const [modelId, setModelId] = useState<ZopaMascotModelId>(() => {
    try {
      const saved = localStorage.getItem(MASCOT_MODEL_STORAGE_KEY) as ZopaMascotModelId | null;
      if (saved && ['aqua_chibi', 'bubble_fish', 'chibi_dragon', 'chibi_cat'].includes(saved)) return saved;
    } catch {
      // ignore storage errors
    }
    return 'aqua_chibi';
  });
  const [cameraAngle, setCameraAngle] = useState<ZopaMascotCameraAngle>('three_quarter');
  const [staging3dOpen, setStaging3dOpen] = useState(false);
  const [clipAction, setClipAction] = useState<ZopaMascotClipAction>('Idle');
  const [loadedClips, setLoadedClips] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [editingName, setEditingName] = useState(false);
  const [nicknameDraft, setNicknameDraft] = useState('Zopa');
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<
    'wardrobe' | 'expressions' | 'milestones' | 'settings'
  >('wardrobe');
  const [settingSaving, setSettingSaving] = useState(false);
  const [settingFeedback, setSettingFeedback] = useState<string | null>(null);

  const notifyFloatingSync = () => {
    window.dispatchEvent(new CustomEvent('zopa:companion-state-updated'));
  };

  const handleSelectModel = (nextModel: ZopaMascotModelId) => {
    setModelId(nextModel);
    try {
      localStorage.setItem(MASCOT_MODEL_STORAGE_KEY, nextModel);
    } catch {
      // ignore
    }
    const spec = STAGING_MODELS.find((m) => m.id === nextModel);
    setStatusNote(`Đang xem trước model CC0 ${spec?.label || nextModel} (Staging — OWNER_ACCEPTED=0).`);
  };

  const fetchState = useCallback(() => {
    setLoading(true);
    apiGet<CompanionRoomState>('/api/companion/state')
      .then((res) => {
        if (!res) return;
        const normalizedSettings = res.settings
          ? zopaBus.setSettings(res.settings)
          : zopaBus.getSettings();
        setState({
          ...res,
          accessories_catalog:
            res.accessories_catalog?.length > 0
              ? res.accessories_catalog
              : FALLBACK_ACCESSORIES_CATALOG,
          settings: normalizedSettings,
        });
        setNicknameDraft(res.nickname || 'Zopa');
        setPreviewMood(res.current_mood || 'floating');
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleUpdateZopaSetting = async (patch: ZopaSettingsPatch) => {
    const next = zopaBus.setSettings(patch);
    setState((prev) => ({ ...prev, settings: next }));
    setSettingSaving(true);
    setSettingFeedback(null);
    try {
      const res = await apiPut<CompanionRoomState>('/api/companion/customize', { settings: next });
      if (res?.settings) {
        const synced = zopaBus.setSettings(res.settings);
        setState({ ...res, settings: synced });
      }
      notifyFloatingSync();
      setSettingFeedback('Đã đồng bộ cài đặt Zopa.');
    } catch {
      setSettingFeedback('Đã lưu cài đặt trên thiết bị.');
    } finally {
      setSettingSaving(false);
    }
  };

  useEffect(() => {
    zopaBus.setModuleContext('companion');
    fetchState();
    return zopaBus.subscribe((snap) => {
      setState((prev) => ({ ...prev, settings: snap.settings }));
    });
  }, [fetchState]);

  const handleRoomEvent = async (
    eventType: ZopaBackendEventType,
    mood: ZopaExpressionState,
    action: ZopaMascotClipAction,
    message: string
  ) => {
    setPreviewMood(mood);
    setClipAction(action);
    setStatusNote(message);
    setBusy(true);
    try {
      const res = await apiPost<CompanionRoomState & { xp_gained?: number }>(
        '/api/companion/event',
        { event_type: eventType, meta: { source: 'companion_room' } }
      );
      if (res) {
        const syncedSettings = res.settings ? zopaBus.setSettings(res.settings) : null;
        setState((prev) => ({
          ...res,
          settings: syncedSettings ?? prev.settings,
        }));
        notifyFloatingSync();
      }
    } catch {
      // keep preview responsive offline
    } finally {
      setBusy(false);
    }
  };

  const handleSaveNickname = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = nicknameDraft.trim().slice(0, 32) || 'Zopa';
    setBusy(true);
    try {
      const res = await apiPut<CompanionRoomState>('/api/companion/customize', {
        nickname: clean,
      });
      if (res) {
        const syncedSettings = res.settings ? zopaBus.setSettings(res.settings) : null;
        setState((prev) => ({
          ...res,
          settings: syncedSettings ?? prev.settings,
        }));
        setNicknameDraft(res.nickname);
        setEditingName(false);
        setStatusNote(`Đã đổi tên bạn đồng hành thành "${res.nickname}"!`);
        setPreviewMood('happy');
        setClipAction('Wave');
        notifyFloatingSync();
      }
    } catch {
      setStatusNote('Không thể lưu tên lúc này.');
    } finally {
      setBusy(false);
    }
  };

  const handleSelectRoomTheme = async (themeId: ZopaRoomThemeId) => {
    setState((prev) => ({ ...prev, room_theme: themeId }));
    setPreviewMood('discovering');
    setBusy(true);
    try {
      const res = await apiPut<CompanionRoomState>('/api/companion/customize', {
        room_theme: themeId,
      });
      if (res) {
        const syncedSettings = res.settings ? zopaBus.setSettings(res.settings) : null;
        setState((prev) => ({
          ...res,
          settings: syncedSettings ?? prev.settings,
        }));
        setPreviewMood('discovering');
        setStatusNote('Đã thay đổi không gian Studio 3D của Zopa!');
        notifyFloatingSync();
      }
    } catch {
      setStatusNote('Đã chuyển cảnh phòng Zopa trên thiết bị.');
    } finally {
      setBusy(false);
    }
  };

  const handleEquipAccessory = async (accId: ZopaAccessoryId) => {
    setBusy(true);
    try {
      const res = await apiPut<CompanionRoomState>('/api/companion/customize', {
        equipped_accessory: accId,
      });
      if (res) {
        const syncedSettings = res.settings ? zopaBus.setSettings(res.settings) : null;
        setState((prev) => ({
          ...res,
          settings: syncedSettings ?? prev.settings,
        }));
        setPreviewMood('happy');
        setClipAction('Wave');
        setStatusNote(
          accId === 'none' ? 'Zopa đã cất phụ kiện gọn gàng.' : 'Zopa đã trang bị phụ kiện mới!'
        );
        notifyFloatingSync();
      }
    } catch (err) {
      setStatusNote(
        err instanceof Error ? err.message : 'Phụ kiện này cần thêm điểm học tập để mở khóa.'
      );
    } finally {
      setBusy(false);
    }
  };

  const reducedMotion = effectiveReducedMotion || state.settings.reducedMotion;
  const xpPct = Math.min(100, Math.round((state.xp_in_level / (state.xp_for_next_level || 100)) * 100));
  const expressionLabel =
    EXPRESSION_META[previewMood]?.label || String(previewMood);
  const accessoriesCatalog =
    state.accessories_catalog.length > 0
      ? state.accessories_catalog
      : FALLBACK_ACCESSORIES_CATALOG;

  return (
    <div className="space-y-4">
      {/* Compact Header Bar */}
      <div className="zopa-card flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
        <div className="min-w-0">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-extrabold text-teal-700 dark:bg-teal-950/60 dark:text-teal-300">
            <Bot className="h-3.5 w-3.5" />
            <span>Phòng Đồng Hành 3D · CC0 Mascot Studio</span>
          </div>
          <h1 className="mt-1 text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
            Phòng 3D của {state.nickname}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800/70">
            <span className="font-bold text-slate-500 dark:text-slate-400">Cấp độ: </span>
            <span className="font-mono font-extrabold text-teal-600 dark:text-teal-300">
              Lv.{state.level} · {state.xp} XP
            </span>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800/70">
            <span className="font-bold text-slate-500 dark:text-slate-400">Tình bạn: </span>
            <span className="font-extrabold text-rose-500 dark:text-rose-300">
              {state.friendship_pts} pts · {state.friendship_tier.name_vi}
            </span>
          </div>
          <button
            type="button"
            onClick={fetchState}
            disabled={loading}
            aria-label="Làm mới trạng thái phòng Zopa"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Đồng bộ</span>
          </button>
        </div>
      </div>

      {/* Split Workspace: Left 3D Mascot Studio + Right Companion Control Panel */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-12">
        {/* LEFT (~58% / lg:col-span-7): Clean 3D Studio Stage */}
        <div className="zopa-card flex flex-col gap-3.5 rounded-3xl p-4 sm:p-5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              {editingName ? (
                <form onSubmit={handleSaveNickname} className="flex items-center gap-1.5">
                  <input
                    type="text"
                    value={nicknameDraft}
                    onChange={(e) => setNicknameDraft(e.target.value)}
                    maxLength={32}
                    aria-label="Tên mới của Zopa"
                    className="w-32 rounded-lg border border-teal-400 bg-white px-2.5 py-1 text-xs font-bold text-slate-900 dark:bg-slate-900 dark:text-white"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-lg bg-teal-600 px-2.5 py-1 text-xs font-bold text-white hover:bg-teal-700"
                  >
                    Lưu
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingName(false)}
                    className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300"
                  >
                    Hủy
                  </button>
                </form>
              ) : (
                <button
                  type="button"
                  onClick={() => setEditingName(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <Pencil className="h-3 w-3" />
                  <span>Đổi tên: {state.nickname}</span>
                </button>
              )}
            </div>

            {/* Gate M0–M3: Staging 3D Toggle (default 2D Avatar until OWNER_ACCEPTED=1) */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setStaging3dOpen((prev) => !prev);
                  setStatusNote(
                    !staging3dOpen
                      ? 'Đang mở chế độ Xem trước 3D Staging (OWNER_ACCEPTED=0 — chờ chủ sở hữu duyệt).'
                      : 'Đã quay về linh vật 2D Zopa chính thức đã duyệt.'
                  );
                }}
                className={`rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                  staging3dOpen
                    ? 'border-indigo-500 bg-indigo-600 text-white'
                    : 'border-slate-200 bg-slate-100 text-slate-700 hover:bg-slate-200 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {staging3dOpen ? '← Quay về Avatar 2D chính thức' : 'Xem trước 3D (Staging — chờ duyệt)'}
              </button>

              {staging3dOpen && (
                <>
                  <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-slate-100 p-0.5 text-xs font-bold dark:border-slate-700 dark:bg-slate-800">
                    {STAGING_MODELS.map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => handleSelectModel(m.id)}
                        className={`rounded-lg px-2.5 py-1 transition ${
                          modelId === m.id
                            ? m.activeCls
                            : 'text-slate-700 hover:text-slate-950 dark:text-slate-300'
                        }`}
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>
                  <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-slate-100 p-0.5 text-[11px] font-bold dark:border-slate-700 dark:bg-slate-800">
                    {CAMERA_ANGLES.map((ang) => (
                      <button
                        key={ang.id}
                        type="button"
                        onClick={() => setCameraAngle(ang.id)}
                        className={`rounded-lg px-2 py-1 transition ${
                          cameraAngle === ang.id
                            ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                            : 'text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        {ang.label}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>

          {!staging3dOpen ? (
            <div
              data-testid="zopa-approved-2d-stage"
              onClick={() => {
                void handleRoomEvent(
                  'pet',
                  'happy',
                  'Wave',
                  `${state.nickname} rất vui khi được bạn đồng hành! (+2 XP)`
                );
              }}
              className={`relative flex h-[390px] cursor-pointer flex-col items-center justify-center overflow-hidden rounded-2xl p-6 text-center text-white select-none ${
                state.room_theme === 'coral_library'
                  ? 'bg-gradient-to-br from-[#1f2937] via-[#312e81]/60 to-[#78350f]/55'
                  : state.room_theme === 'starlight_cove'
                    ? 'bg-gradient-to-br from-[#0b1020] via-[#1e1b4b] to-[#311042]'
                    : 'bg-gradient-to-br from-[#082f49] via-[#164e63] to-[#1e1b4b]'
              }`}
            >
              <div className="pointer-events-none absolute -top-16 h-64 w-64 rounded-full bg-sky-400/20 blur-3xl" />
              <div className="pointer-events-none absolute bottom-6 h-12 w-56 rounded-full bg-cyan-300/20 blur-xl" />
              <span className="relative z-10 mb-3 inline-flex items-center gap-1.5 rounded-full border border-emerald-400/35 bg-emerald-500/15 px-3 py-1 text-[11px] font-bold text-emerald-200 backdrop-blur-xs">
                Avatar 2D Zopa chính thức · 3D đang chờ chủ sở hữu duyệt (OWNER_ACCEPTED=0)
              </span>
              <div
                className={`relative z-10 flex h-56 w-56 items-center justify-center transition-transform duration-500 ${
                  clipAction === 'Jump'
                    ? '-translate-y-4 scale-105'
                    : clipAction === 'Dance'
                      ? 'rotate-3 scale-105'
                      : clipAction === 'Wave'
                        ? '-rotate-3 scale-105'
                        : 'hover:scale-105'
                }`}
              >
                <img
                  src="/assets/brand/zopa-official-cutout.png"
                  alt={`Linh vật ${state.nickname}`}
                  className="h-52 w-52 object-contain drop-shadow-[0_18px_28px_rgba(56,189,248,0.45)]"
                />
              </div>
              <p className="relative z-10 mt-2 text-base font-black tracking-tight">{state.nickname} · {expressionLabel}</p>
              <p className="relative z-10 mt-0.5 text-xs text-sky-200/85">Chạm vào Zopa để vuốt ve (+2 XP)</p>
            </div>
          ) : (
            <Suspense
              fallback={
                <div className="flex h-[390px] items-center justify-center rounded-2xl bg-slate-900">
                  <img
                    src="/assets/brand/zopa-official-cutout.png"
                    alt={`Linh vật ${state.nickname}`}
                    className="h-44 w-44 object-contain drop-shadow-xl"
                  />
                </div>
              }
            >
              <ZopaMascot3D
                modelId={modelId}
                action={clipAction}
                expression={previewMood}
                cameraAngle={cameraAngle}
                roomTheme={state.room_theme}
                reducedMotion={reducedMotion}
                height={390}
                nickname={state.nickname}
                onModelLoaded={setLoadedClips}
                onInteract={() => {
                  void handleRoomEvent(
                    'pet',
                    'happy',
                    'Wave',
                    `${state.nickname} đang vẫy tay chào bạn! (+2 XP)`
                  );
                }}
              />
            </Suspense>
          )}

          {/* Real Animation Action Bar + Studio Backdrop */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400">
                Động tác:
              </span>
              {(['Idle', 'Wave', 'Dance', 'Jump'] as ZopaMascotClipAction[]).map((act) => (
                <button
                  key={act}
                  type="button"
                  onClick={() => {
                    setClipAction(act);
                    setStatusNote(`Đang phát động tác "${act}" (${modelId}).`);
                  }}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-bold transition ${
                    clipAction === act
                      ? 'border-teal-600 bg-teal-600 text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  {act}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1">
              {STUDIO_THEMES.map((th) => (
                <button
                  key={th.id}
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSelectRoomTheme(th.id)}
                  className={`rounded-lg border px-2.5 py-1 text-[11px] font-bold transition ${
                    state.room_theme === th.id
                      ? 'border-indigo-600 bg-indigo-600 text-white'
                      : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {th.label}
                </button>
              ))}
            </div>
          </div>

          {(statusNote || loadedClips.length > 0) && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300">
              <span>{statusNote || `Studio 3D sẵn sàng · Biểu cảm: ${expressionLabel}`}</span>
              {loadedClips.length > 0 && (
                <span className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                  {loadedClips.length} animations (CC0 1.0)
                </span>
              )}
            </div>
          )}
        </div>

        {/* RIGHT (~42% / lg:col-span-5): Companion Control Panel */}
        <div className="zopa-card flex flex-col gap-3.5 overflow-hidden rounded-3xl p-4 sm:p-5 lg:col-span-5 lg:h-[580px]">
          {/* Live Emotion + Lv/XP + Friendship Progress */}
          <div className="rounded-2xl border border-slate-200/80 bg-white/70 p-3.5 dark:border-slate-700/70 dark:bg-slate-900/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-teal-400/25 to-cyan-500/25 text-base">
                  {EXPRESSION_META[previewMood]?.glyph || '✨'}
                </span>
                <div>
                  <div className="text-xs font-extrabold text-slate-900 dark:text-white">
                    {state.nickname} · {expressionLabel}
                  </div>
                  <div className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                    {state.friendship_tier.name_vi} ({state.friendship_pts} điểm)
                  </div>
                </div>
              </div>
              <span className="rounded-full bg-teal-500/15 px-2.5 py-0.5 font-mono text-[11px] font-extrabold text-teal-700 dark:text-teal-300">
                Lv.{state.level}
              </span>
            </div>

            <div className="mt-2.5">
              <div className="flex items-center justify-between text-[11px] font-bold">
                <span className="text-slate-600 dark:text-slate-300">
                  Tiến trình lên Cấp {state.level + 1}
                </span>
                <span className="font-mono text-teal-600 dark:text-teal-300">
                  {state.xp_in_level}/{state.xp_for_next_level} XP
                </span>
              </div>
              <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                <div
                  style={{ width: `${xpPct}%` }}
                  className="h-full rounded-full bg-gradient-to-r from-teal-400 to-sky-500 transition-all duration-300"
                />
              </div>
            </div>
          </div>

          {/* 4 Quick Companion Action Buttons */}
          <div className="grid grid-cols-4 gap-1.5">
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                handleRoomEvent('pet', 'happy', 'Wave', `${state.nickname} rất thích được tương tác! (+2 XP)`)
              }
              className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-rose-200/80 bg-rose-50/70 px-2 py-2 text-[11px] font-bold text-rose-700 transition hover:bg-rose-100/80 dark:border-rose-900/60 dark:bg-rose-950/35 dark:text-rose-300"
            >
              <Heart className="h-3.5 w-3.5 fill-rose-400" />
              <span>Tương tác</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                handleRoomEvent('bubble_pop', 'playing', 'Jump', 'Vui đùa cùng Zopa! (+3 XP)')
              }
              className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-sky-200/80 bg-sky-50/70 px-2 py-2 text-[11px] font-bold text-sky-700 transition hover:bg-sky-100/80 dark:border-sky-900/60 dark:bg-sky-950/35 dark:text-sky-300"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Chơi vui</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                handleRoomEvent('story_read', 'reading', 'Idle', `${state.nickname} đang đọc sách cùng bạn! (+15 XP)`)
              }
              className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-amber-200/80 bg-amber-50/70 px-2 py-2 text-[11px] font-bold text-amber-700 transition hover:bg-amber-100/80 dark:border-amber-900/60 dark:bg-amber-950/35 dark:text-amber-300"
            >
              <BookOpen className="h-3.5 w-3.5" />
              <span>Đọc sách</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                handleRoomEvent('music_listen', 'dancing', 'Dance', `${state.nickname} đang nhún nhảy theo nhạc! (+8 XP)`)
              }
              className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-indigo-200/80 bg-indigo-50/70 px-2 py-2 text-[11px] font-bold text-indigo-700 transition hover:bg-indigo-100/80 dark:border-indigo-900/60 dark:bg-indigo-950/35 dark:text-indigo-300"
            >
              <Music2 className="h-3.5 w-3.5" />
              <span>Nghe nhạc</span>
            </button>
          </div>

          {/* Animated Tabs */}
          <div className="grid grid-cols-4 gap-1 rounded-full border border-slate-200 bg-slate-100 p-1 dark:border-slate-700 dark:bg-slate-900">
            {(
              [
                { id: 'wardrobe' as const, label: 'Phụ kiện', icon: <Shirt className="h-3 w-3" /> },
                { id: 'expressions' as const, label: '23 Biểu cảm', icon: <Smile className="h-3 w-3" /> },
                { id: 'milestones' as const, label: 'Nhiệm vụ', icon: <Award className="h-3 w-3" /> },
                { id: 'settings' as const, label: 'Cài đặt', icon: <Settings className="h-3 w-3" /> },
              ]
            ).map((tab) => {
              const isTab = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`relative inline-flex items-center justify-center gap-1 rounded-full px-2 py-1.5 text-[11px] font-bold transition-colors ${
                    isTab
                      ? 'text-white'
                      : 'text-slate-700 hover:text-slate-950 dark:text-slate-200 dark:hover:text-white'
                  }`}
                >
                  {isTab && (
                    <motion.span
                      layoutId="zopa-room-tab-pill"
                      transition={
                        reducedMotion
                          ? { duration: 0 }
                          : ZOPA_MOTION_TOKENS.spring.liquidPill
                      }
                      className="absolute inset-0 rounded-full bg-gradient-to-r from-teal-600 to-cyan-600 shadow-sm"
                    />
                  )}
                  <span className="relative z-10">{tab.icon}</span>
                  <span className="relative z-10 truncate">{tab.label}</span>
                </button>
              );
            })}
          </div>

          {/* Scrollable Tab Body */}
          <div className="min-h-0 flex-1 overflow-y-auto pr-1">
            {activeTab === 'wardrobe' && (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleEquipAccessory('none')}
                  className={`flex items-center gap-2.5 rounded-2xl border p-2.5 text-left transition-all ${
                    state.equipped_accessory === 'none'
                      ? 'border-teal-500 bg-teal-50/80 dark:border-teal-400 dark:bg-teal-950/45'
                      : 'border-slate-200 bg-white/80 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-900/55'
                  }`}
                >
                  <AccessoryIconBadge id="none" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1">
                      <span className="truncate text-xs font-extrabold text-slate-900 dark:text-white">
                        Mặc định không phụ kiện
                      </span>
                      {state.equipped_accessory === 'none' && (
                        <span className="shrink-0 rounded-full bg-teal-600 px-1.5 py-0.5 text-[9px] font-bold text-white">
                          Đang dùng
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                      Vẻ ngoài tự nhiên tối giản
                    </p>
                  </div>
                </button>

                {accessoriesCatalog.map((acc) => {
                  const isEquipped = state.equipped_accessory === acc.id;
                  return (
                    <button
                      key={acc.id}
                      type="button"
                      disabled={busy || !acc.unlocked}
                      onClick={() => handleEquipAccessory(acc.id)}
                      className={`flex items-center gap-2.5 rounded-2xl border p-2.5 text-left transition-all ${
                        isEquipped
                          ? 'border-teal-500 bg-teal-50/80 dark:border-teal-400 dark:bg-teal-950/45'
                          : acc.unlocked
                          ? 'border-slate-200 bg-white/85 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-900/60'
                          : 'cursor-not-allowed border-slate-200/70 bg-slate-100/75 opacity-80 dark:border-slate-800 dark:bg-slate-900/35'
                      }`}
                    >
                      <AccessoryIconBadge id={acc.id} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="flex items-center gap-1 truncate text-xs font-extrabold text-slate-900 dark:text-white">
                            {!acc.unlocked && <Lock className="h-3 w-3 shrink-0 text-slate-400" />}
                            <span className="truncate">{acc.name_vi}</span>
                          </span>
                          {isEquipped && (
                            <span className="shrink-0 rounded-full bg-teal-600 px-1.5 py-0.5 text-[9px] font-bold text-white">
                              Đang đeo
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 truncate text-[10px] text-slate-500 dark:text-slate-400">
                          {acc.desc_vi}
                        </p>
                        <p
                          className={`mt-0.5 text-[10px] font-bold ${
                            acc.unlocked
                              ? 'text-emerald-600 dark:text-emerald-300'
                              : 'text-amber-700 dark:text-amber-300'
                          }`}
                        >
                          {acc.unlocked ? 'Đã mở khóa · Bấm để đeo' : `Khóa · ${acc.unlock_hint_vi}`}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {activeTab === 'expressions' && (
              <div className="grid grid-cols-3 gap-2">
                {ZOPA_EXPRESSIONS.map((expr) => {
                  const unlocked = state.unlocked_expressions.includes(expr);
                  const active = previewMood === expr;
                  const meta = EXPRESSION_META[expr];
                  return (
                    <button
                      key={expr}
                      type="button"
                      onClick={() => {
                        setPreviewMood(expr);
                        setStatusNote(
                          unlocked
                            ? `Đang trình diễn biểu cảm 3D "${meta.label}" (${expr}).`
                            : `Xem trước "${meta.label}" · Điều kiện: ${meta.hint}`
                        );
                      }}
                      className={`flex flex-col items-center rounded-2xl border px-2 py-2.5 text-center transition-all ${
                        active
                          ? 'border-teal-500 bg-teal-50/85 shadow-sm dark:border-teal-400 dark:bg-teal-950/45'
                          : 'border-slate-200 bg-white/80 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-900/50'
                      }`}
                    >
                      <span className="text-lg leading-none">{meta.glyph}</span>
                      <div className="mt-1.5 flex items-center gap-1 text-[11px] font-extrabold text-slate-800 dark:text-slate-100">
                        {!unlocked && <Lock className="h-2.5 w-2.5 text-slate-400" />}
                        <span className="truncate">{meta.label}</span>
                      </div>
                      <div className="mt-0.5 truncate font-mono text-[9px] text-slate-400">
                        {expr}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {activeTab === 'milestones' && (
              <div className="space-y-3">
                <div>
                  <div className="mb-1.5 text-xs font-extrabold text-slate-800 dark:text-slate-100">
                    Nhiệm vụ dịu êm hôm nay
                  </div>
                  <div className="space-y-1.5">
                    {state.daily_activities.length > 0 ? (
                      state.daily_activities.map((act) => (
                        <div
                          key={act.id}
                          className="flex items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/55"
                        >
                          <div className="flex items-center gap-2">
                            <span
                              className={`flex h-4 w-4 items-center justify-center rounded-full ${
                                act.completed
                                  ? 'bg-emerald-500 text-white'
                                  : 'border border-slate-300 bg-slate-50 dark:border-slate-600 dark:bg-slate-800'
                              }`}
                            >
                              {act.completed && <Check className="h-2.5 w-2.5" />}
                            </span>
                            <span className="font-bold text-slate-800 dark:text-slate-100">
                              {act.label_vi}
                            </span>
                          </div>
                          <span className="font-mono text-[11px] font-extrabold text-teal-600 dark:text-teal-300">
                            {Math.min(act.count, act.target)}/{act.target}
                          </span>
                        </div>
                      ))
                    ) : (
                      <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-300">
                        Tương tác cùng Zopa, đọc sách hoặc nghe nhạc để tích lũy nhịp học hôm nay.
                      </div>
                    )}
                  </div>
                </div>

                <div>
                  <div className="mb-1.5 text-xs font-extrabold text-slate-800 dark:text-slate-100">
                    Cột mốc Tình bạn Aurora
                  </div>
                  <div className="space-y-1.5">
                    {FRIENDSHIP_MILESTONES.map((ms) => {
                      const reached = state.friendship_pts >= ms.minPts;
                      return (
                        <div
                          key={ms.tier}
                          className={`rounded-xl border px-3 py-2 text-xs ${
                            reached
                              ? 'border-teal-300 bg-teal-50/70 dark:border-teal-800 dark:bg-teal-950/35'
                              : 'border-slate-200 bg-slate-50/70 opacity-80 dark:border-slate-800 dark:bg-slate-900/40'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-extrabold text-slate-900 dark:text-white">
                              Cấp {ms.tier}: {ms.name}
                            </span>
                            <span
                              className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                                reached
                                  ? 'bg-emerald-500 text-white'
                                  : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                              }`}
                            >
                              {ms.minPts} pts
                            </span>
                          </div>
                          <p className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-300">
                            {ms.note}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'settings' && (
              <div className="space-y-2" data-testid="zopa-room-settings-card">
                {(settingSaving || settingFeedback) && (
                  <div className="rounded-xl bg-teal-50 px-3 py-1.5 text-[11px] font-bold text-teal-700 dark:bg-teal-950/60 dark:text-teal-300">
                    {settingSaving ? 'Đang đồng bộ...' : settingFeedback}
                  </div>
                )}

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">1. Hiển thị Zopa</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Hiện bạn đồng hành khi học (luôn ẩn khi Thi thật)
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="visible"
                    checked={state.settings.visible}
                    onChange={(e) =>
                      handleUpdateZopaSetting({
                        visible: e.target.checked,
                        enabled: e.target.checked,
                      })
                    }
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">2. Âm thanh &amp; Giọng đọc</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Âm thanh tương tác và giọng cổ vũ dịu êm
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="soundEnabled"
                    checked={state.settings.soundEnabled}
                    onChange={(e) => handleUpdateZopaSetting({ soundEnabled: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">3. Hiệu ứng tương tác</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Bong bóng cảm xúc nổi khi tương tác nhận XP
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="bubblesEnabled"
                    checked={state.settings.bubblesEnabled}
                    onChange={(e) => handleUpdateZopaSetting({ bubblesEnabled: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">4. Gợi ý học tập</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Mẹo ôn tập thông minh theo phân hệ đang mở
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="suggestionsEnabled"
                    checked={state.settings.suggestionsEnabled}
                    onChange={(e) =>
                      handleUpdateZopaSetting({ suggestionsEnabled: e.target.checked })
                    }
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">5. Cho phép kéo thả</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Tắt để cố định Zopa và chuyển trỏ thành nhấn
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="draggingEnabled"
                    checked={state.settings.draggingEnabled}
                    onChange={(e) => handleUpdateZopaSetting({ draggingEnabled: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900/60">
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">6. Giảm chuyển động</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400">
                      Giữ Zopa tĩnh dịu mắt khi đọc tài liệu dài
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    data-zopa-setting="reducedMotion"
                    checked={state.settings.reducedMotion}
                    onChange={(e) => handleUpdateZopaSetting({ reducedMotion: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <div className="rounded-xl border border-slate-200 bg-white/80 px-3 py-2 dark:border-slate-700 dark:bg-slate-900/60">
                  <div className="text-xs font-bold text-slate-800 dark:text-slate-100">
                    7. Cường độ hoạt động Zopa
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5" data-zopa-setting="intensity">
                    {(
                      [
                        { id: 'gentle', label: 'Nhẹ nhàng', activeMatch: ['gentle'] },
                        { id: 'normal', label: 'Cân bằng', activeMatch: ['normal', 'standard'] },
                        { id: 'playful', label: 'Sinh động', activeMatch: ['playful', 'lively'] },
                      ] as Array<{
                        id: ZopaIntensity;
                        label: string;
                        activeMatch: ZopaIntensity[];
                      }>
                    ).map((opt) => {
                      const isActive = opt.activeMatch.includes(state.settings.intensity);
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => handleUpdateZopaSetting({ intensity: opt.id })}
                          className={`rounded-lg border px-2.5 py-1 text-[11px] font-bold transition-colors ${
                            isActive
                              ? 'border-teal-600 bg-teal-600 text-white'
                              : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200'
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ZopaRoomPage;
