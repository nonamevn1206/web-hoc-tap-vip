import React, { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import {
  Activity,
  ArrowLeft,
  AudioWaveform,
  Award,
  Baby,
  Bell,
  BookMarked,
  BookOpen,
  Bot,
  CalendarDays,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  Compass,
  EyeOff,
  FileText,
  Gamepad2,
  GraduationCap,
  Headphones,
  Home,
  LayoutGrid,
  LogIn,
  LogOut,
  Maximize2,
  Menu,
  Mic,
  Minimize2,
  Moon,
  Music,
  PanelLeftClose,
  PanelLeftOpen,
  PenTool,
  PlayCircle,
  Search,
  Settings,
  Shield,
  ShieldCheck,
  Sparkles,
  Sun,
  Swords,
  Target,
  Trophy,
  User,
  UserPlus,
  Users,
  Volume2,
  X,
} from 'lucide-react';
import { apiGet, getBackendStatus, type BackendConnectionStatus } from '../lib/api';
import { ReadingScrollBar, RouteTransitionWrapper, ZOPA_MOTION_TOKENS } from '../lib/motion';
import { prefetchRoute } from '../lib/routeLoaders';
import type { AuthState, DashboardData, NavRouteId, PreferredAccent, ThemeMode, UserProfile } from '../types';
import { AuroraBackground } from './AuroraBackground';
import type { AuthModalMode } from './AuthModal';
import { FocusTimerPill } from './FocusTimerPill';
import {
  GlassBottomSheet,
  GlassCommandPalette,
  GlassScrollEdge,
  GlassTabBar,
} from './glass';
import { NowPlayingBar } from './NowPlayingBar';
import { LegalComplianceModal, type LegalTabId } from './LegalComplianceModal';
import { ZopalishLogo } from './ZopalishLogo';

export type ShellRouteId =
  | NavRouteId
  | 'companion'
  | 'ai-tutor'
  | 'vocab'
  | 'grammar'
  | 'srs'
  | 'podcast'
  | 'exams';

export type AgeProfile = 'preschool' | 'primary' | 'secondary' | 'adult';
export type FontScale = 'small' | 'normal' | 'large';

export const AGE_PROFILE_STORAGE_KEY = 'zopa_next_age_profile';
export const REDUCED_MOTION_STORAGE_KEY = 'zopa_next_reduced_motion';
export const REDUCED_TRANSPARENCY_STORAGE_KEY = 'zopa_reduced_transparency_v1';
export const FONT_SCALE_STORAGE_KEY = 'zopa_next_font_scale';
export const SIDEBAR_COLLAPSED_STORAGE_KEY = 'zopa_sidebar_collapsed_v1';
export const DISTRACTION_FREE_STORAGE_KEY = 'zopa_distraction_free_v1';

const PREF_EVENT = 'zopa:preferences-changed';
const SUBNAV_EVENT = 'zopa:subnav';

export const AGE_PROFILE_META: Record<
  AgeProfile,
  { id: AgeProfile; label: string; shortLabel: string; ages: string; desc: string }
> = {
  preschool: {
    id: 'preschool',
    label: 'Mầm non (2–6 tuổi)',
    shortLabel: 'Mầm non',
    ages: '2–6 tuổi',
    desc: 'Nút chạm lớn, âm chậm 0.65x, không áp lực điểm số',
  },
  primary: {
    id: 'primary',
    label: 'Tiểu học (Lớp 1–5)',
    shortLabel: 'Tiểu học',
    ages: '6–10 tuổi',
    desc: 'Từng hoạt động tập trung, phonics & ghép hình minh họa',
  },
  secondary: {
    id: 'secondary',
    label: 'THCS & THPT (Lớp 6–12)',
    shortLabel: 'THCS–THPT',
    ages: '11–18 tuổi',
    desc: 'Giáo trình Global Success, ngữ pháp & bài tập chuẩn',
  },
  adult: {
    id: 'adult',
    label: 'Đại học & Luyện thi',
    shortLabel: 'Đại học & Luyện thi',
    ages: '18+ / Pro',
    desc: 'IELTS, TOEIC, Aptis, Writing Academy, ESP & SRS chuyên sâu',
  },
};

export function getStoredAgeProfile(): AgeProfile {
  try {
    const raw = localStorage.getItem(AGE_PROFILE_STORAGE_KEY);
    if (raw === 'preschool' || raw === 'primary' || raw === 'secondary' || raw === 'adult') {
      return raw;
    }
  } catch {
    // ignore storage errors
  }
  return 'adult';
}

export function setStoredAgeProfile(next: AgeProfile): void {
  try {
    localStorage.setItem(AGE_PROFILE_STORAGE_KEY, next);
  } catch {
    // ignore
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(PREF_EVENT, { detail: { ageProfile: next } }));
  }
}

export function getOsPrefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function getStoredReducedMotion(): boolean {
  try {
    const raw = localStorage.getItem(REDUCED_MOTION_STORAGE_KEY);
    if (raw === 'true') return true;
    if (raw === 'false') return false;
  } catch {
    // ignore
  }
  return false;
}

export function setStoredReducedMotion(next: boolean): void {
  try {
    localStorage.setItem(REDUCED_MOTION_STORAGE_KEY, next ? 'true' : 'false');
  } catch {
    // ignore
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(PREF_EVENT, { detail: { reducedMotion: next } }));
  }
}

export function getOsPrefersReducedTransparency(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-transparency: reduce)').matches;
}

export function getStoredReducedTransparency(): boolean {
  try {
    const raw = localStorage.getItem(REDUCED_TRANSPARENCY_STORAGE_KEY);
    if (raw === 'true') return true;
    if (raw === 'false') return false;
  } catch {
    // ignore
  }
  return false;
}

export function setStoredReducedTransparency(next: boolean): void {
  try {
    localStorage.setItem(REDUCED_TRANSPARENCY_STORAGE_KEY, next ? 'true' : 'false');
  } catch {
    // ignore
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(PREF_EVENT, { detail: { reducedTransparency: next } }));
  }
}

export function getStoredFontScale(): FontScale {
  try {
    const raw = localStorage.getItem(FONT_SCALE_STORAGE_KEY);
    if (raw === 'small' || raw === 'normal' || raw === 'large') return raw;
  } catch {
    // ignore
  }
  return 'normal';
}

export function setStoredFontScale(next: FontScale): void {
  try {
    localStorage.setItem(FONT_SCALE_STORAGE_KEY, next);
  } catch {
    // ignore
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(PREF_EVENT, { detail: { fontScale: next } }));
  }
}

function getStoredBooleanFlag(key: string, fallback = false): boolean {
  try {
    const raw = localStorage.getItem(key);
    if (raw === 'true') return true;
    if (raw === 'false') return false;
  } catch {
    // ignore
  }
  return fallback;
}

function setStoredBooleanFlag(key: string, value: boolean): void {
  try {
    localStorage.setItem(key, value ? 'true' : 'false');
  } catch {
    // ignore
  }
}

export function notifySubnav(detail: {
  id?: string;
  route?: string;
  hashQuery?: string;
  subTab?: string;
  hash?: string;
}): void {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(SUBNAV_EVENT, { detail }));
}

export interface LearnerPreferencesContextValue {
  ageProfile: AgeProfile;
  setAgeProfile: (next: AgeProfile) => void;
  reducedMotion: boolean;
  effectiveReducedMotion: boolean;
  osPrefersReduced: boolean;
  setReducedMotion: (next: boolean) => void;
  reducedTransparency: boolean;
  effectiveReducedTransparency: boolean;
  setReducedTransparency: (next: boolean) => void;
  fontScale: FontScale;
  setFontScale: (next: FontScale) => void;
  accent: PreferredAccent;
}

const LearnerPreferencesContext = createContext<LearnerPreferencesContextValue>({
  ageProfile: 'adult',
  setAgeProfile: setStoredAgeProfile,
  reducedMotion: false,
  effectiveReducedMotion: false,
  osPrefersReduced: false,
  setReducedMotion: setStoredReducedMotion,
  reducedTransparency: false,
  effectiveReducedTransparency: false,
  setReducedTransparency: setStoredReducedTransparency,
  fontScale: 'normal',
  setFontScale: setStoredFontScale,
  accent: 'UK',
});

export function useLearnerPreferences(): LearnerPreferencesContextValue {
  return useContext(LearnerPreferencesContext);
}

export function useAgeProfile(): [AgeProfile, (next: AgeProfile) => void] {
  const { ageProfile, setAgeProfile } = useContext(LearnerPreferencesContext);
  return [ageProfile, setAgeProfile];
}

export interface NavItemConfig {
  id: string;
  route: ShellRouteId;
  hashQuery?: string;
  label: string;
  shortLabel: string;
  desc?: string;
  icon: React.ComponentType<{ className?: string }>;
  accentClass: string;
  subTab?: string;
  anchorId?: string;
  keywords?: string[];
}

export interface NavGroupConfig {
  id: string;
  title: string;
  shortTitle: string;
  icon: React.ComponentType<{ className?: string }>;
  defaultItemId: string;
  adminOnly?: boolean;
  items: NavItemConfig[];
}

/**
 * 7 Clean V24 Learner Navigation Groups (plus Admin when isAdmin === true).
 */
export const NAV_GROUPS: NavGroupConfig[] = [
  {
    id: 'home',
    title: 'Trang chủ',
    shortTitle: 'Trang chủ',
    icon: Home,
    defaultItemId: 'home-continue',
    items: [
      {
        id: 'home-continue',
        route: 'home',
        label: 'Trang chủ & Tổng quan',
        shortLabel: 'Trang chủ',
        desc: 'Tiến độ cá nhân, mục tiêu hôm nay & tiếp tục học',
        icon: Home,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['trang chu', 'tiep tuc', 'dashboard', 'home'],
      },
    ],
  },
  {
    id: 'learning',
    title: 'Học tập',
    shortTitle: 'Học tập',
    icon: Compass,
    defaultItemId: 'me-roadmap',
    items: [
      {
        id: 'me-roadmap',
        route: 'roadmap',
        label: 'Lộ trình học tập',
        shortLabel: 'Lộ trình',
        desc: 'Đánh giá đầu vào, lộ trình 30 ngày & các cấp độ Pre-A1–C2',
        icon: CalendarDays,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['lo trinh', 'roadmap', 'placement', 'cefr', '30 ngay'],
      },
      {
        id: 'track-preschool',
        route: 'preschool',
        label: 'Mầm non',
        shortLabel: 'Mầm non',
        desc: 'Âm vị chậm dễ nghe, bài hát thiếu nhi & thế giới động vật',
        icon: Baby,
        accentClass: 'text-teal-600 dark:text-teal-400',
        keywords: ['mam non', 'preschool', 'phonics', 'dong vat'],
      },
      {
        id: 'track-k12',
        route: 'k12',
        label: 'Phổ thông (Lớp 1–12)',
        shortLabel: 'Lớp 1–12',
        desc: 'Bài học & từ vựng theo từng đơn vị lớp 1–12',
        icon: GraduationCap,
        accentClass: 'text-sky-600 dark:text-sky-400',
        keywords: ['tieu hoc', 'thcs', 'thpt', 'k12', 'global success'],
      },
      {
        id: 'prac-vocab',
        route: 'vocab_grammar',
        hashQuery: 'tab=dict',
        subTab: 'dict',
        label: 'Từ vựng & Ôn tập',
        shortLabel: 'Từ vựng',
        desc: 'Từ điển Anh–Việt, từ vựng theo cấp độ & thẻ ôn tập thông minh',
        icon: BookOpen,
        accentClass: 'text-[#24855c] dark:text-emerald-400',
        keywords: ['tu dien', 'tu vung', 'srs', 'flashcard', 'vocab'],
      },
      {
        id: 'prac-grammar',
        route: 'vocab_grammar',
        hashQuery: 'tab=grammar',
        subTab: 'grammar',
        label: 'Ngữ pháp & Cấu trúc',
        shortLabel: 'Ngữ pháp',
        desc: 'Chuyên đề cấu trúc A1–C2 & bài luyện tập tương tác',
        icon: FileText,
        accentClass: 'text-sky-600 dark:text-sky-400',
        keywords: ['ngu phap', 'grammar'],
      },
      {
        id: 'prac-ipa',
        route: 'pronunciation',
        label: 'Phát âm & Shadowing',
        shortLabel: 'Phát âm',
        desc: '44 âm IPA chuẩn Anh–Mỹ & luyện nhại giọng theo mẫu',
        icon: AudioWaveform,
        accentClass: 'text-cyan-600 dark:text-cyan-400',
        keywords: ['phat am', 'ipa', 'pronunciation', 'shadowing'],
      },
      {
        id: 'prac-dictation',
        route: 'video',
        hashQuery: 'mode=dictation',
        subTab: 'dictation',
        label: 'Nghe & Chép chính tả',
        shortLabel: 'Luyện nghe',
        desc: 'Nghe hiểu & chép chính tả tương tác từng câu',
        icon: Headphones,
        accentClass: 'text-amber-600 dark:text-amber-400',
        keywords: ['listening', 'chep chinh ta', 'dictation', 'nghe'],
      },
      {
        id: 'prac-writing',
        route: 'writing',
        hashQuery: 'tab=academy',
        subTab: 'academy',
        label: 'Viết & Chuyên ngành',
        shortLabel: 'Luyện viết',
        desc: 'Luyện viết học thuật, viết lại câu & tiếng Anh chuyên ngành',
        icon: PenTool,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['hoc vien viet', 'writing', 'esp', 'chuyen nganh'],
      },
    ],
  },
  {
    id: 'library',
    title: 'Thư viện',
    shortTitle: 'Thư viện',
    icon: BookMarked,
    defaultItemId: 'lib-stories',
    items: [
      {
        id: 'lib-stories',
        route: 'stories',
        label: 'Truyện song ngữ',
        shortLabel: 'Truyện đọc',
        desc: 'Đọc truyện nhiều chương song ngữ, tra từ & lưu ghi chú',
        icon: BookOpen,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['truyen song ngu', 'stories', 'sach', 'reader'],
      },
      {
        id: 'lib-music',
        route: 'music',
        label: 'Music & Karaoke',
        shortLabel: 'Nhạc & Lời',
        desc: 'Nghe nhạc đồng bộ lời song ngữ từng nhịp',
        icon: Music,
        accentClass: 'text-rose-600 dark:text-rose-400',
        keywords: ['nhac', 'karaoke', 'music', 'bai hat'],
      },
      {
        id: 'lib-video',
        route: 'video',
        hashQuery: 'mode=watch',
        subTab: 'watch',
        label: 'Video & Podcast',
        shortLabel: 'Video & Podcast',
        desc: 'Video song ngữ, Podcast & nhập liên kết học tập',
        icon: PlayCircle,
        accentClass: 'text-sky-600 dark:text-sky-400',
        keywords: ['video', 'podcast', 'youtube', 'import'],
      },
      {
        id: 'lib-ocr',
        route: 'vocab_grammar',
        hashQuery: 'tab=ocr',
        subTab: 'ocr',
        label: 'Quét tài liệu',
        shortLabel: 'Quét tài liệu',
        desc: 'Tải ảnh hoặc tài liệu để trích xuất từ vựng & tóm tắt',
        icon: Search,
        accentClass: 'text-[#24855c] dark:text-emerald-400',
        keywords: ['ocr', 'quet tai lieu', 'scan', 'pdf', 'anh'],
      },
    ],
  },
  {
    id: 'exams',
    title: 'Luyện thi',
    shortTitle: 'Luyện thi',
    icon: Award,
    defaultItemId: 'exam-ielts',
    items: [
      {
        id: 'exam-ielts',
        route: 'ielts',
        label: 'IELTS',
        shortLabel: 'IELTS',
        desc: 'Đề luyện tập Academic & General Training trên máy',
        icon: Award,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['ielts', 'academic', 'general'],
      },
      {
        id: 'exam-toeic',
        route: 'toeic',
        label: 'TOEIC',
        shortLabel: 'TOEIC',
        desc: 'Listening, Reading, Speaking & Writing theo chuẩn ETS',
        icon: Award,
        accentClass: 'text-[#24855c] dark:text-emerald-400',
        keywords: ['toeic', 'ets'],
      },
      {
        id: 'exam-aptis',
        route: 'aptis',
        label: 'Aptis ESOL',
        shortLabel: 'Aptis ESOL',
        desc: 'Ngữ pháp, từ vựng cốt lõi & 4 kỹ năng',
        icon: Shield,
        accentClass: 'text-indigo-600 dark:text-indigo-400',
        keywords: ['aptis', 'esol'],
      },
      {
        id: 'exam-cambridge',
        route: 'cambridge',
        label: 'Cambridge',
        shortLabel: 'Cambridge',
        desc: 'Starters, Movers, Flyers, A2 Key & B1 Preliminary',
        icon: Award,
        accentClass: 'text-rose-600 dark:text-rose-400',
        keywords: ['cambridge', 'ket', 'pet'],
      },
    ],
  },
  {
    id: 'classroom',
    title: 'Lớp học',
    shortTitle: 'Lớp học',
    icon: Users,
    defaultItemId: 'cls-hub',
    items: [
      {
        id: 'cls-hub',
        route: 'classroom',
        label: 'Không gian lớp học',
        shortLabel: 'Lớp học',
        desc: 'Quản lý lớp, tài liệu, sinh đề, điểm danh QR & sổ điểm',
        icon: GraduationCap,
        accentClass: 'text-[#1761e6] dark:text-[#477ef2]',
        keywords: ['classroom', 'lop hoc', 'giao vien', 'qr', 'diem danh', 'kiem tra mieng', 'sinh de'],
      },
    ],
  },
  {
    id: 'games',
    title: 'Trò chơi',
    shortTitle: 'Trò chơi',
    icon: Gamepad2,
    defaultItemId: 'game-world',
    items: [
      {
        id: 'game-world',
        route: 'games',
        label: 'Thế giới trò chơi',
        shortLabel: 'Trò chơi',
        desc: 'Phiêu lưu giải đố & nhập vai luyện tiếng Anh',
        icon: Gamepad2,
        accentClass: 'text-[#24855c] dark:text-emerald-400',
        keywords: ['game', 'tro choi', 'roguelite', 'rpg'],
      },
      {
        id: 'game-arena',
        route: 'arena',
        label: 'Đấu trường từ vựng',
        shortLabel: 'Đấu trường',
        desc: 'Thi đấu phản xạ từ vựng trực tuyến',
        icon: Swords,
        accentClass: 'text-rose-600 dark:text-rose-400',
        keywords: ['arena', 'dau truong', 'battle'],
      },
    ],
  },
  {
    id: 'zopa-ai',
    title: 'Trợ lý AI',
    shortTitle: 'Trợ lý AI',
    icon: Bot,
    defaultItemId: 'me-ai-tutor',
    items: [
      {
        id: 'me-ai-tutor',
        route: 'ai_tutor',
        subTab: 'redpen',
        label: 'Gia sư AI',
        shortLabel: 'Gia sư AI',
        desc: 'Hỏi đáp tiếng Anh, sửa bài viết & gợi ý kế hoạch ôn tập',
        icon: Bot,
        accentClass: 'text-[#007AFF] dark:text-[#0A84FF]',
        keywords: ['gia su ai', 'ai tutor', 'redpen', 'zopa ai', 'tro ly ai'],
      },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItemConfig[] = NAV_GROUPS.flatMap((g) => g.items);

export const ADMIN_NAV_ITEM: NavItemConfig = {
  id: 'admin',
  route: 'admin',
  label: 'Quản trị hệ thống',
  shortLabel: 'Quản trị',
  desc: 'Bảng điều khiển hệ thống dành riêng cho quản trị viên',
  icon: ShieldCheck,
  accentClass: 'text-rose-600 dark:text-rose-400',
  keywords: ['quan tri', 'admin', 'he thong'],
};

function isRawGuestName(name?: string | null): boolean {
  const s = (name || '').trim();
  if (!s) return true;
  return /^(user_)?g_[a-z0-9_-]+$/i.test(s) || /^guest_[a-z0-9_-]+$/i.test(s);
}

function normalizeRouteKey(route: string): string {
  const r = (route || 'home').toLowerCase();
  if (r === 'vocab' || r === 'grammar' || r === 'srs') return 'vocab_grammar';
  if (r === 'podcast') return 'podcasts';
  if (r === 'exams') return 'ielts';
  if (r === 'ai-tutor') return 'ai_tutor';
  if (r === 'profile') return 'settings';
  return r;
}

function resolveNavItemId(route: string, hashString: string, currentActiveId: string): string {
  const norm = normalizeRouteKey(route);
  if (norm === 'admin') return 'admin';
  if (norm === 'ielts') return 'exam-ielts';
  if (norm === 'toeic') return 'exam-toeic';
  if (norm === 'aptis') return 'exam-aptis';
  if (norm === 'cambridge') return 'exam-cambridge';
  if (norm === 'ai_tutor') return 'me-ai-tutor';
  if (norm === 'companion') return 'home-continue';
  if (norm === 'preschool') return 'track-preschool';
  if (norm === 'k12') return 'track-k12';
  if (norm === 'roadmap') return 'me-roadmap';
  if (norm === 'pronunciation') return 'prac-ipa';
  if (norm === 'stories') return 'lib-stories';
  if (norm === 'music') return 'lib-music';
  if (norm === 'podcasts') return 'lib-podcast';
  if (norm === 'games') return 'game-world';
  if (norm === 'arena') return 'game-arena';
  if (norm === 'notebook') return 'me-notebook';
  if (norm === 'achievements') return 'me-achievements';
  if (norm === 'settings') return 'me-settings';
  if (norm === 'classroom') return 'cls-hub';
  if (norm === 'home') return 'home-continue';

  const rawHash = (hashString || '').replace(/^#\/?/, '').toLowerCase();
  const [hashBase, hashQs] = rawHash.split('?');
  const params = new URLSearchParams(hashQs || '');
  const tabParam = (params.get('tab') || '').toLowerCase();
  const modeParam = (params.get('mode') || '').toLowerCase();

  if (norm === 'vocab_grammar') {
    if (tabParam === 'ocr') return 'lib-ocr';
    if (tabParam === 'grammar' || hashBase === 'grammar') return 'prac-grammar';
    if (tabParam === 'dict' || tabParam === 'srs' || hashBase === 'srs') return 'prac-vocab';
    if (['prac-vocab', 'prac-grammar', 'lib-ocr'].includes(currentActiveId)) {
      return currentActiveId;
    }
    return 'prac-vocab';
  }

  if (norm === 'writing') {
    if (tabParam === 'academy' || tabParam === 'esp' || hashBase === 'esp' || hashBase === 'writing' || hashBase === 'writing-academy') {
      return 'prac-writing';
    }
    return 'prac-writing';
  }

  if (norm === 'video') {
    if (modeParam === 'dictation' || hashBase === 'dictation') return 'prac-dictation';
    if (modeParam === 'watch' || modeParam === 'shadowing' || hashBase === 'shadowing') return 'lib-video';
    if (['prac-dictation', 'lib-video'].includes(currentActiveId)) {
      return currentActiveId;
    }
    return 'lib-video';
  }

  const fallback = ALL_NAV_ITEMS.find((i) => normalizeRouteKey(i.route) === norm);
  return fallback?.id || 'home-continue';
}

function findGroupForItem(itemId: string, route: string): NavGroupConfig {
  const byId = NAV_GROUPS.find((g) => g.items.some((it) => it.id === itemId));
  if (byId) return byId;
  const norm = normalizeRouteKey(route);
  const byRoute = NAV_GROUPS.find((g) => g.items.some((it) => normalizeRouteKey(it.route) === norm));
  return byRoute || NAV_GROUPS[0];
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

interface NotificationEntry {
  id: string;
  title: string;
  desc: string;
  badge: string;
  itemId: string;
  anchorId?: string;
  tone: 'indigo' | 'emerald' | 'amber' | 'teal';
}

interface LayoutProps {
  activeRoute: ShellRouteId;
  onNavigate: (route: any, hashQuery?: string) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  accent: PreferredAccent;
  onToggleAccent: () => void;
  onOpenSearch: () => void;
  user: UserProfile | null;
  authState?: AuthState;
  onOpenAuth?: (mode?: AuthModalMode) => void;
  onLogout?: () => void;
  onEnterGuest?: () => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({
  activeRoute,
  onNavigate,
  theme,
  onToggleTheme,
  accent,
  onToggleAccent,
  onOpenSearch,
  user,
  authState,
  onOpenAuth,
  onLogout,
  onEnterGuest,
  children,
}) => {
  const [sidebarCollapsed, setSidebarCollapsedState] = useState<boolean>(() =>
    getStoredBooleanFlag(SIDEBAR_COLLAPSED_STORAGE_KEY, false)
  );
  const [distractionFree, setDistractionFreeState] = useState<boolean>(() =>
    getStoredBooleanFlag(DISTRACTION_FREE_STORAGE_KEY, false)
  );
  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>(() => {
    const initialId = resolveNavItemId(
      activeRoute,
      typeof window !== 'undefined' ? window.location.hash : '',
      ''
    );
    const activeGrp = findGroupForItem(initialId, activeRoute);
    return {
      [activeGrp.id]: true,
    };
  });
  const [sidebarQuery, setSidebarQuery] = useState('');
  const [recentIds, setRecentIds] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem('zopa_nav_recents_v1');
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch {
      return [];
    }
  });
  const [compactFlyoutGroupId, setCompactFlyoutGroupId] = useState<string | null>(null);
  const [ageMenuOpen, setAgeMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [notifSeen, setNotifSeen] = useState(false);
  const [dashSummary, setDashSummary] = useState<DashboardData | null>(null);
  const [mobileSheetOpen, setMobileSheetOpen] = useState(false);
  const [scrollCompact, setScrollCompact] = useState(false);
  const [backendStatus, setBackendStatus] = useState<BackendConnectionStatus>(() =>
    getBackendStatus()
  );

  const [ageProfile, setAgeProfileState] = useState<AgeProfile>(() => getStoredAgeProfile());
  const [reducedMotion, setReducedMotionState] = useState<boolean>(() => getStoredReducedMotion());
  const [osPrefersReduced, setOsPrefersReduced] = useState<boolean>(() =>
    getOsPrefersReducedMotion()
  );
  const [reducedTransparency, setReducedTransparencyState] = useState<boolean>(() =>
    getStoredReducedTransparency()
  );
  const [osPrefersReducedTransparency, setOsPrefersReducedTransparency] = useState<boolean>(() =>
    getOsPrefersReducedTransparency()
  );
  const [cmdPaletteOpen, setCmdPaletteOpen] = useState(false);
  const [legalModalTab, setLegalModalTab] = useState<LegalTabId | null>(null);
  const [fontScale, setFontScaleState] = useState<FontScale>(() => getStoredFontScale());
  const [fetchedUser, setFetchedUser] = useState<UserProfile | null>(null);
  const [activeNavId, setActiveNavId] = useState<string>(() =>
    resolveNavItemId(activeRoute, typeof window !== 'undefined' ? window.location.hash : '', '')
  );
  const [historyStack, setHistoryStack] = useState<
    Array<{ route: ShellRouteId; hashQuery?: string; label: string }>
  >([]);
  const [strictExam, setStrictExam] = useState<boolean>(() => {
    if (typeof document === 'undefined') return false;
    return document.documentElement.dataset.strictExam === 'true';
  });

  const flyoutTimerRef = useRef<number | null>(null);
  const sidebarRef = useRef<HTMLElement | null>(null);
  const ageDropdownRef = useRef<HTMLDivElement | null>(null);
  const notifDropdownRef = useRef<HTMLDivElement | null>(null);
  const accountDropdownRef = useRef<HTMLDivElement | null>(null);
  const mobileCloseBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    let lastY = typeof window !== 'undefined' ? window.scrollY : 0;
    const onScroll = () => {
      const y = window.scrollY;
      const dy = y - lastY;
      if (y < 36 || dy < -8) {
        setScrollCompact(false);
      } else if (y > 96 && dy > 10) {
        setScrollCompact(true);
      }
      lastY = y;
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onStatus = (ev: Event) => {
      const detail = (ev as CustomEvent<{ status?: BackendConnectionStatus }>).detail;
      if (detail?.status) {
        setBackendStatus(detail.status);
      }
    };
    window.addEventListener('zopa:backend-status', onStatus);
    return () => window.removeEventListener('zopa:backend-status', onStatus);
  }, []);

  useEffect(() => {
    let alive = true;
    apiGet<{ auth_state?: AuthState; user?: UserProfile | null; is_guest?: boolean }>('/api/auth/me')
      .then((res) => {
        if (!alive) return;
        if (res?.auth_state === 'SIGNED_OUT' || !res?.user) {
          setFetchedUser(null);
          return;
        }
        setFetchedUser({
          ...res.user,
          is_guest: res?.auth_state === 'GUEST' || Boolean(res.is_guest),
          auth_state: res?.auth_state,
        });
      })
      .catch(() => {
        // Keep existing state when offline
      });

    apiGet<DashboardData>('/api/dashboard')
      .then((res) => {
        if (!alive || !res) return;
        setDashSummary(res);
      })
      .catch(() => {
        // Optional notification summary
      });

    return () => {
      alive = false;
    };
  }, [user?.id, user?.role, authState]);

  const refreshNotifications = useCallback(() => {
    apiGet<DashboardData>('/api/dashboard')
      .then((res) => {
        if (res) setDashSummary(res);
      })
      .catch(() => {
        // ignore offline errors
      });
  }, []);

  const currentUser = authState === 'SIGNED_OUT' ? null : (user ?? fetchedUser);
  const effectiveAuthState: AuthState =
    authState ||
    (!currentUser
      ? 'SIGNED_OUT'
      : currentUser.is_guest
        ? 'GUEST'
        : currentUser.role === 'admin'
          ? 'ADMIN'
          : 'AUTHENTICATED_USER');
  const isAdmin = effectiveAuthState === 'ADMIN';

  useEffect(() => {
    try {
      if (localStorage.getItem(REDUCED_MOTION_STORAGE_KEY) === null) {
        localStorage.setItem(REDUCED_MOTION_STORAGE_KEY, 'false');
      }
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setOsPrefersReduced(mq.matches);
    onChange();
    if (typeof mq.addEventListener === 'function') {
      mq.addEventListener('change', onChange);
      return () => mq.removeEventListener('change', onChange);
    }
    mq.addListener(onChange);
    return () => mq.removeListener(onChange);
  }, []);

  useEffect(() => {
    if (typeof document === 'undefined') return;
    const syncStrict = () => setStrictExam(document.documentElement.dataset.strictExam === 'true');
    syncStrict();
    const obs = new MutationObserver(syncStrict);
    obs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-strict-exam'],
    });
    return () => obs.disconnect();
  }, []);

  const effectiveReducedMotion = reducedMotion || osPrefersReduced;
  const effectiveReducedTransparency = reducedTransparency || osPrefersReducedTransparency;

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(prefers-reduced-transparency: reduce)');
    const onChange = () => setOsPrefersReducedTransparency(mq.matches);
    onChange();
    if (typeof mq.addEventListener === 'function') {
      mq.addEventListener('change', onChange);
      return () => mq.removeEventListener('change', onChange);
    }
    return undefined;
  }, []);

  const setSidebarCollapsed = useCallback((next: boolean) => {
    setSidebarCollapsedState(next);
    setStoredBooleanFlag(SIDEBAR_COLLAPSED_STORAGE_KEY, next);
    setCompactFlyoutGroupId(null);
  }, []);

  const setDistractionFree = useCallback((next: boolean) => {
    setDistractionFreeState(next);
    setStoredBooleanFlag(DISTRACTION_FREE_STORAGE_KEY, next);
    setCompactFlyoutGroupId(null);
  }, []);

  const setAgeProfile = useCallback((next: AgeProfile) => {
    setAgeProfileState(next);
    setStoredAgeProfile(next);
  }, []);

  const setReducedMotion = useCallback((next: boolean) => {
    setReducedMotionState(next);
    setStoredReducedMotion(next);
  }, []);

  const setReducedTransparency = useCallback((next: boolean) => {
    setReducedTransparencyState(next);
    setStoredReducedTransparency(next);
  }, []);

  const setFontScale = useCallback((next: FontScale) => {
    setFontScaleState(next);
    setStoredFontScale(next);
  }, []);

  useEffect(() => {
    const onPrefEvent = (ev: Event) => {
      const detail = (ev as CustomEvent).detail || {};
      if (detail.ageProfile) setAgeProfileState(detail.ageProfile);
      if (typeof detail.reducedMotion === 'boolean') setReducedMotionState(detail.reducedMotion);
      if (typeof detail.reducedTransparency === 'boolean') setReducedTransparencyState(detail.reducedTransparency);
      if (detail.fontScale) setFontScaleState(detail.fontScale);
    };
    window.addEventListener(PREF_EVENT, onPrefEvent);
    return () => window.removeEventListener(PREF_EVENT, onPrefEvent);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('zopa-reduced-motion', effectiveReducedMotion);
    document.documentElement.dataset.reducedMotion = effectiveReducedMotion ? 'true' : 'false';
    document.documentElement.dataset.motionMode = effectiveReducedMotion ? 'reduced' : 'full';
    document.documentElement.dataset.osReducedMotion = osPrefersReduced ? 'true' : 'false';
  }, [effectiveReducedMotion, osPrefersReduced]);

  useEffect(() => {
    document.documentElement.dataset.reducedTransparency = effectiveReducedTransparency ? 'true' : 'false';
  }, [effectiveReducedTransparency]);

  useEffect(() => {
    const px = fontScale === 'small' ? '15px' : fontScale === 'large' ? '18px' : '16px';
    document.documentElement.style.fontSize = px;
    document.documentElement.dataset.fontScale = fontScale;
  }, [fontScale]);

  useEffect(() => {
    document.documentElement.dataset.ageProfile = ageProfile;
  }, [ageProfile]);

  useEffect(() => {
    document.documentElement.dataset.distractionFree = distractionFree ? 'true' : 'false';
  }, [distractionFree]);

  // Sync activeNavId & auto-expand active accordion group on route/hash change
  useEffect(() => {
    const syncFromHash = () => {
      const hash = typeof window !== 'undefined' ? window.location.hash : '';
      setActiveNavId((prev) => {
        const nextId = resolveNavItemId(activeRoute, hash, prev);
        const grp = findGroupForItem(nextId, activeRoute);
        setExpandedGroups((ex) => (ex[grp.id] ? ex : { ...ex, [grp.id]: true }));
        return nextId;
      });
    };
    syncFromHash();
    window.addEventListener('hashchange', syncFromHash);
    return () => window.removeEventListener('hashchange', syncFromHash);
  }, [activeRoute]);

  // Keyboard shortcut Ctrl+\ / Cmd+\ for Distraction-Free toggle + Escape/outside-click handlers
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k' && !strictExam) {
        const target = e.target as HTMLElement | null;
        const tag = target?.tagName?.toUpperCase();
        if (tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT' && !target?.isContentEditable) {
          e.preventDefault();
          setCmdPaletteOpen((p) => !p);
        }
        return;
      }

      if ((e.metaKey || e.ctrlKey) && e.key === '\\' && !strictExam) {
        const target = e.target as HTMLElement | null;
        const tag = target?.tagName?.toUpperCase();
        if (tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT' && !target?.isContentEditable) {
          e.preventDefault();
          setDistractionFree(!distractionFree);
        }
        return;
      }

      if (e.key === 'Escape') {
        setCompactFlyoutGroupId(null);
        setAgeMenuOpen(false);
        setNotifOpen(false);
        setAccountMenuOpen(false);
        setMobileSheetOpen(false);
      }
    };

    const onPointerDown = (e: MouseEvent) => {
      const target = e.target as Node | null;
      if (sidebarRef.current && target && !sidebarRef.current.contains(target)) {
        setCompactFlyoutGroupId(null);
      }
      if (ageDropdownRef.current && target && !ageDropdownRef.current.contains(target)) {
        setAgeMenuOpen(false);
      }
      if (notifDropdownRef.current && target && !notifDropdownRef.current.contains(target)) {
        setNotifOpen(false);
      }
      if (accountDropdownRef.current && target && !accountDropdownRef.current.contains(target)) {
        setAccountMenuOpen(false);
      }
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('mousedown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('mousedown', onPointerDown);
    };
  }, [distractionFree, setDistractionFree, strictExam]);

  useEffect(() => {
    if (mobileSheetOpen) {
      const t = window.setTimeout(() => mobileCloseBtnRef.current?.focus(), 30);
      return () => window.clearTimeout(t);
    }
  }, [mobileSheetOpen]);

  const activeItem: NavItemConfig = useMemo(() => {
    if (normalizeRouteKey(activeRoute) === 'admin') return ADMIN_NAV_ITEM;
    const byId = ALL_NAV_ITEMS.find((i) => i.id === activeNavId);
    if (byId && normalizeRouteKey(byId.route) === normalizeRouteKey(activeRoute)) {
      return byId;
    }
    const resolvedId = resolveNavItemId(
      activeRoute,
      typeof window !== 'undefined' ? window.location.hash : '',
      activeNavId
    );
    return (
      ALL_NAV_ITEMS.find((i) => i.id === resolvedId) ||
      ALL_NAV_ITEMS.find((i) => normalizeRouteKey(i.route) === normalizeRouteKey(activeRoute)) ||
      ALL_NAV_ITEMS[0]
    );
  }, [activeNavId, activeRoute]);

  const activeGroup = useMemo(
    () => findGroupForItem(activeItem.id, activeRoute),
    [activeItem.id, activeRoute]
  );

  const handleSelectItem = useCallback(
    (item: NavItemConfig, pushHistory = true) => {
      if (item.id === 'admin' && !isAdmin) return;

      if (pushHistory && (item.route !== activeRoute || item.id !== activeItem.id)) {
        setHistoryStack((prev) => [
          ...prev.slice(-9),
          { route: activeRoute, label: activeItem.shortLabel },
        ]);
      }

      setActiveNavId(item.id);
      setRecentIds((prev) => {
        const next = [item.id, ...prev.filter((x) => x !== item.id)].slice(0, 4);
        try {
          localStorage.setItem('zopa_nav_recents_v1', JSON.stringify(next));
        } catch {
          // ignore
        }
        return next;
      });
      const grp = findGroupForItem(item.id, item.route);
      setExpandedGroups((prev) => ({ ...prev, [grp.id]: true }));
      setCompactFlyoutGroupId(null);
      setNotifOpen(false);
      setMobileSheetOpen(false);

      onNavigate(item.route, item.hashQuery);

      notifySubnav({
        id: item.id,
        route: item.route,
        hashQuery: item.hashQuery,
        subTab: item.subTab,
      });

      if (item.anchorId && typeof window !== 'undefined') {
        window.setTimeout(() => {
          const el = document.getElementById(item.anchorId!);
          if (el) {
            el.scrollIntoView({
              behavior: effectiveReducedMotion ? 'auto' : 'smooth',
              block: 'start',
            });
          }
        }, 90);
      }
    },
    [activeItem.id, activeItem.shortLabel, activeRoute, effectiveReducedMotion, isAdmin, onNavigate]
  );

  const handleBack = useCallback(() => {
    if (historyStack.length > 0) {
      const prevEntry = historyStack[historyStack.length - 1];
      setHistoryStack((prev) => prev.slice(0, -1));
      onNavigate(prevEntry.route, prevEntry.hashQuery);
      return;
    }
    if (normalizeRouteKey(activeRoute) !== 'home') {
      onNavigate('home');
    }
  }, [activeRoute, historyStack, onNavigate]);

  const toggleGroupAccordion = useCallback((groupId: string) => {
    setExpandedGroups((prev) => ({ ...prev, [groupId]: !prev[groupId] }));
  }, []);

  const cancelFlyoutClose = () => {
    if (flyoutTimerRef.current !== null) {
      window.clearTimeout(flyoutTimerRef.current);
      flyoutTimerRef.current = null;
    }
  };

  const scheduleFlyoutClose = () => {
    cancelFlyoutClose();
    flyoutTimerRef.current = window.setTimeout(() => {
      setCompactFlyoutGroupId(null);
    }, 150);
  };

  const notifications = useMemo<NotificationEntry[]>(() => {
    const items: NotificationEntry[] = [];
    const srsDue = dashSummary?.srs_summary?.due_count ?? 0;
    const quests = dashSummary?.daily_quests ?? [];
    const questsDone = dashSummary?.quests_completed ?? quests.filter((q) => q.done).length;
    const questsLeft = Math.max(0, quests.length - questsDone);
    const streakDays = dashSummary?.profile?.streak_days ?? currentUser?.streak_days ?? 0;
    const xp = dashSummary?.profile?.xp ?? currentUser?.xp ?? 0;
    const resumeDay = dashSummary?.quick_resume?.roadmap_day;

    if (srsDue > 0) {
      items.push({
        id: 'notif-srs',
        title: `${srsDue} thẻ SRS đang chờ ôn tập`,
        desc: 'Ôn nhanh vài phút để giữ trí nhớ dài hạn SM-2.',
        badge: 'SRS',
        itemId: 'prac-srs',
        tone: 'emerald',
      });
    } else {
      items.push({
        id: 'notif-srs-clear',
        title: 'Thẻ SRS hôm nay đã gọn gàng',
        desc: 'Bạn có thể thêm từ mới từ Từ điển hoặc Truyện song ngữ.',
        badge: 'SRS',
        itemId: 'prac-srs',
        tone: 'emerald',
      });
    }

    if (quests.length > 0 && questsLeft > 0) {
      items.push({
        id: 'notif-quests',
        title: `Còn ${questsLeft}/${quests.length} mục tiêu nhẹ hôm nay`,
        desc: 'Hoàn thành từng bước ngắn để nhận thêm XP.',
        badge: 'Hôm nay',
        itemId: 'home-continue',
        anchorId: 'zopa-daily-goals',
        tone: 'indigo',
      });
    }

    if (resumeDay) {
      items.push({
        id: 'notif-roadmap',
        title: `Lộ trình Ngày ${resumeDay.day_number}: ${resumeDay.title_vi}`,
        desc: `Trọng tâm ${resumeDay.focus_skill || 'tổng hợp'} (${resumeDay.cefr || 'CEFR'}).`,
        badge: 'Lộ trình',
        itemId: 'me-roadmap',
        tone: 'teal',
      });
    }

    items.push({
      id: 'notif-streak',
      title: streakDays > 0 ? `Chuỗi học ${streakDays} ngày · ${xp} XP` : `Khởi động chuỗi học · ${xp} XP`,
      desc: 'Duy trì nhịp học nhẹ nhàng mỗi ngày cùng Zopalish.',
      badge: 'Nhịp độ',
      itemId: 'me-achievements',
      tone: 'amber',
    });

    return items;
  }, [currentUser?.streak_days, currentUser?.xp, dashSummary]);

  const activeNotifCount = useMemo(() => {
    if (notifSeen) return 0;
    const srsDue = dashSummary?.srs_summary?.due_count ?? 0;
    const quests = dashSummary?.daily_quests ?? [];
    const questsDone = dashSummary?.quests_completed ?? quests.filter((q) => q.done).length;
    const remaining = Math.max(0, quests.length - questsDone);
    return (srsDue > 0 ? 1 : 0) + (remaining > 0 ? 1 : 0);
  }, [dashSummary?.daily_quests, dashSummary?.quests_completed, dashSummary?.srs_summary?.due_count, notifSeen]);

  const isOnHome = normalizeRouteKey(activeRoute) === 'home';
  const showDesktopSidebar = !strictExam && !distractionFree;

  // Authentic AIN Korea-style monochrome tonal Sapphire Floating Dock tiles (desktop lg+)
  const macosDockApps = useMemo(
    () => [
      { id: 'dock-home', navId: 'home-continue', label: 'Trang chủ', icon: Home, tone: 'is-sapphire', activeMatch: isOnHome },
      { id: 'dock-roadmap', navId: 'me-roadmap', label: 'Lộ trình', icon: CalendarDays, tone: 'is-sky', activeMatch: activeItem.id === 'me-roadmap' },
      { id: 'dock-vocab', navId: 'prac-vocab', label: 'Từ vựng', icon: BookOpen, tone: 'is-pearl', activeMatch: activeItem.id === 'prac-vocab' || activeItem.id === 'prac-grammar' },
      { id: 'dock-stories', navId: 'lib-stories', label: 'Truyện đọc', icon: BookMarked, tone: 'is-cobalt', activeMatch: activeItem.id === 'lib-stories' },
      { id: 'dock-music', navId: 'lib-music', label: 'Âm nhạc', icon: Music, tone: 'is-mist', activeMatch: activeItem.id === 'lib-music' },
      { id: 'dock-video', navId: 'lib-video', label: 'Video & Podcast', icon: PlayCircle, tone: 'is-sapphire', activeMatch: activeItem.id === 'lib-video' || activeItem.id === 'prac-dictation' },
      { id: 'dock-exams', navId: 'exam-ielts', label: 'Luyện thi', icon: Award, tone: 'is-cobalt', activeMatch: activeGroup.id === 'exams' },
      { id: 'dock-games', navId: 'game-world', label: 'Trò chơi', icon: Gamepad2, tone: 'is-sky', activeMatch: activeGroup.id === 'games' },
      { id: 'dock-ai', navId: 'me-ai-tutor', label: 'Trợ lý AI', icon: Bot, tone: 'is-sapphire', activeMatch: activeItem.id === 'me-ai-tutor' },
    ],
    [activeGroup.id, activeItem.id, isOnHome]
  );

  // Authentic macOS Tahoe Dock Cosine-Wave Magnification + App-Launch Bounce (zero React re-renders)
  const dockRef = useRef<HTMLDivElement | null>(null);
  const dockItemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const dockBounceTimers = useRef<Record<number, number>>({});

  useEffect(() => {
    const dock = dockRef.current;
    if (!dock || strictExam || effectiveReducedMotion || typeof window === 'undefined') return;
    const coarse =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(pointer: coarse)').matches;
    if (coarse) return;

    const MAG_RADIUS = 128;
    let rafId = 0;
    let pointerX = 0;
    let hovering = false;

    const applyMagnify = () => {
      rafId = 0;
      const items = dockItemRefs.current;
      for (let i = 0; i < items.length; i += 1) {
        const btn = items[i];
        if (!btn) continue;
        if (!hovering) {
          btn.style.transform = '';
          btn.style.zIndex = '';
          continue;
        }
        const rect = btn.getBoundingClientRect();
        const centerX = rect.left + rect.width / 2;
        const d = Math.abs(pointerX - centerX);
        if (d < MAG_RADIUS) {
          const factor = Math.cos((d / MAG_RADIUS) * (Math.PI / 2));
          const scale = 1 + 0.42 * factor;
          const lift = (scale - 1) * -26;
          btn.style.transform = `translate3d(0, ${lift.toFixed(1)}px, 0) scale(${scale.toFixed(3)})`;
          btn.style.zIndex = String(Math.round(10 * factor));
        } else {
          btn.style.transform = '';
          btn.style.zIndex = '';
        }
      }
    };

    const onMove = (e: PointerEvent) => {
      pointerX = e.clientX;
      hovering = true;
      if (!rafId) rafId = window.requestAnimationFrame(applyMagnify);
    };

    const onLeave = () => {
      hovering = false;
      if (!rafId) rafId = window.requestAnimationFrame(applyMagnify);
    };

    dock.addEventListener('pointermove', onMove, { passive: true });
    dock.addEventListener('pointerleave', onLeave, { passive: true });
    return () => {
      dock.removeEventListener('pointermove', onMove);
      dock.removeEventListener('pointerleave', onLeave);
      if (rafId) window.cancelAnimationFrame(rafId);
      Object.values(dockBounceTimers.current).forEach((id) => window.clearTimeout(id));
      dockItemRefs.current.forEach((btn) => {
        if (btn) {
          btn.style.transform = '';
          btn.style.zIndex = '';
        }
      });
    };
  }, [strictExam, effectiveReducedMotion, distractionFree]);

  const triggerDockBounce = useCallback(
    (idx: number) => {
      if (effectiveReducedMotion) return;
      const btn = dockItemRefs.current[idx];
      if (!btn) return;
      btn.classList.remove('is-bouncing');
      void btn.offsetWidth;
      btn.classList.add('is-bouncing');
      const prev = dockBounceTimers.current[idx];
      if (prev) window.clearTimeout(prev);
      dockBounceTimers.current[idx] = window.setTimeout(() => {
        btn.classList.remove('is-bouncing');
      }, 500);
    },
    [effectiveReducedMotion]
  );

  // macOS Tahoe gliding glass segmented control for window toolbar (xl+)
  const tahoeHubs = useMemo(
    () =>
      (['home', 'learning', 'library', 'exams', 'games'] as const)
        .map((gid) => {
          const g = NAV_GROUPS.find((ng) => ng.id === gid);
          if (!g || !g.items[0]) return null;
          return { id: gid, label: g.shortTitle || g.title, item: g.items[0] };
        })
        .filter(
          (
            x
          ): x is {
            id: 'home' | 'learning' | 'library' | 'exams' | 'games';
            label: string;
            item: (typeof NAV_GROUPS)[number]['items'][number];
          } => x !== null
        ),
    []
  );
  const activeHubId =
    activeGroup.id === 'home' ||
    activeGroup.id === 'learning' ||
    activeGroup.id === 'library' ||
    activeGroup.id === 'exams' ||
    activeGroup.id === 'games'
      ? activeGroup.id
      : null;
  const tahoeNavRef = useRef<HTMLDivElement | null>(null);
  const tahoeBtnRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [tahoeActiveLens, setTahoeActiveLens] = useState<{ x: number; w: number; ready: boolean }>({
    x: 0,
    w: 0,
    ready: false,
  });
  const [tahoeHoverLens, setTahoeHoverLens] = useState<{ x: number; w: number; visible: boolean }>({
    x: 0,
    w: 0,
    visible: false,
  });

  const measureTahoeActive = useCallback(() => {
    if (!activeHubId) {
      setTahoeActiveLens((prev) => (prev.ready ? { ...prev, ready: false } : prev));
      return;
    }
    const btn = tahoeBtnRefs.current[activeHubId];
    if (!btn) return;
    setTahoeActiveLens({ x: btn.offsetLeft, w: btn.offsetWidth, ready: true });
  }, [activeHubId]);

  useLayoutEffect(() => {
    measureTahoeActive();
  }, [measureTahoeActive, showDesktopSidebar, sidebarCollapsed]);

  useEffect(() => {
    const onResize = () => measureTahoeActive();
    window.addEventListener('resize', onResize);
    const ro =
      tahoeNavRef.current && typeof ResizeObserver !== 'undefined'
        ? new ResizeObserver(() => measureTahoeActive())
        : null;
    if (ro && tahoeNavRef.current) ro.observe(tahoeNavRef.current);
    return () => {
      window.removeEventListener('resize', onResize);
      ro?.disconnect();
    };
  }, [measureTahoeActive]);
  const displayUserName =
    effectiveAuthState !== 'SIGNED_OUT' &&
    effectiveAuthState !== 'GUEST' &&
    currentUser &&
    !currentUser.is_guest &&
    !isRawGuestName(currentUser.display_name || currentUser.username)
      ? currentUser.display_name || currentUser.username
      : effectiveAuthState === 'GUEST'
        ? 'Khách — Chưa đăng nhập'
        : 'Hồ sơ';

  const motionTitle = effectiveReducedMotion
    ? osPrefersReduced && !reducedMotion
      ? 'Đang giảm chuyển động theo cài đặt hệ điều hành'
      : 'Đang giảm chuyển động — bấm để bật đầy đủ'
    : 'Chuyển động đầy đủ đang bật — bấm để giảm chuyển động';

  return (
    <LearnerPreferencesContext.Provider
      value={{
        ageProfile,
        setAgeProfile,
        reducedMotion,
        effectiveReducedMotion,
        osPrefersReduced,
        setReducedMotion,
        reducedTransparency,
        effectiveReducedTransparency,
        setReducedTransparency,
        fontScale,
        setFontScale,
        accent,
      }}
    >
      <MotionConfig reducedMotion={effectiveReducedMotion ? 'always' : 'user'}>
        <div className="relative flex min-h-screen w-full flex-col overflow-x-clip text-[var(--fl-ink)]">
          <AuroraBackground />

          {/* Clean Single Floating Pill Header (iOS 26 mobile / AIN Korea desktop) */}
          {!strictExam && (
            <>
              <GlassScrollEdge edge="top" heightClass="h-[72px]" className="lg:hidden" />
              <GlassScrollEdge edge="bottom" heightClass="h-[104px]" className="lg:hidden" />
              <ReadingScrollBar />
              <header className="sticky top-0 z-40 bg-transparent pb-1.5 pt-[max(8px,env(safe-area-inset-top))] transition-all duration-200 lg:pb-2 lg:pt-[max(10px,env(safe-area-inset-top))]">
                <div className="mx-auto max-w-[1440px] px-3 sm:px-5 lg:px-6">
                  <div
                    data-liquid=""
                    className={`tahoe-header-pill liquid-glass ${scrollCompact ? 'is-compact' : ''}`}
                  >
                    {/* Left: Mobile drawer OR Desktop Sidebar toggle + Brand */}
                    <div className="flex min-w-0 flex-1 items-center gap-1.5 sm:gap-2 overflow-hidden xl:flex-none">
                      <button
                        type="button"
                        onClick={() => {
                          if (distractionFree) {
                            setDistractionFree(false);
                          } else {
                            setSidebarCollapsed(!sidebarCollapsed);
                          }
                        }}
                        title={
                          distractionFree
                            ? 'Hiện thanh điều hướng'
                            : sidebarCollapsed
                              ? 'Mở rộng thanh điều hướng'
                              : 'Thu gọn thanh điều hướng'
                        }
                        aria-label="Chuyển đổi thanh điều hướng bên trái"
                        className={`tahoe-orb-btn hidden h-8 w-8 shrink-0 items-center justify-center rounded-full lg:inline-flex zopa-btn-press ${FOCUS_RING}`}
                      >
                        {distractionFree || sidebarCollapsed ? (
                          <PanelLeftOpen className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                        ) : (
                          <PanelLeftClose className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={() => setMobileSheetOpen(true)}
                        aria-label="Mở danh mục học tập"
                        className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-[var(--fl-ink)] transition-colors hover:bg-[var(--fl-accent-soft)] lg:hidden zopa-btn-press ${FOCUS_RING}`}
                      >
                        <Menu className="h-[19px] w-[19px] text-[var(--fl-accent)]" />
                      </button>

                      <button
                        type="button"
                        onClick={() => handleSelectItem(NAV_GROUPS[0].items[0], false)}
                        className={`flex shrink-0 items-center gap-1.5 rounded-full pr-1 text-left sm:gap-2 ${
                          isOnHome ? 'inline-flex' : 'hidden lg:inline-flex'
                        } ${FOCUS_RING}`}
                        title="Zopalish — Trang chủ"
                      >
                        <ZopalishLogo variant="icon" size={24} />
                        <span className="text-[15px] font-bold tracking-[-0.03em] text-[var(--fl-ink)]">
                          Zopalish
                        </span>
                        <span className="tahoe-brand-kicker hidden xl:inline">english studio</span>
                      </button>

                      {(!isOnHome || historyStack.length > 0) && (
                        <button
                          type="button"
                          onClick={handleBack}
                          aria-label="Quay lại"
                          className={`tahoe-orb-btn hidden h-8 shrink-0 items-center justify-center gap-1 rounded-full px-2.5 text-xs font-semibold sm:inline-flex zopa-btn-press ${FOCUS_RING}`}
                        >
                          <ArrowLeft className="h-3.5 w-3.5 shrink-0" />
                        </button>
                      )}

                      {!isOnHome && (
                        <span
                          aria-current="page"
                          className="max-w-[180px] truncate text-[14.5px] font-bold tracking-[-0.02em] text-[var(--fl-ink)] sm:max-w-[220px] lg:hidden"
                        >
                          {activeRoute === 'admin' ? 'Quản trị hệ thống' : activeItem.label}
                        </span>
                      )}
                    </div>

                    {/* Center (xl+): AIN Korea Gliding Crystal Segmented Nav */}
                    <div
                      ref={tahoeNavRef}
                      role="navigation"
                      aria-label="Điều hướng chính nhanh"
                      onMouseLeave={() => setTahoeHoverLens((h) => ({ ...h, visible: false }))}
                      className="tahoe-segmented hidden shrink-0 xl:flex"
                    >
                      <span
                        aria-hidden="true"
                        className={`tahoe-nav-hover-lens ${tahoeHoverLens.visible ? 'is-visible' : ''}`}
                        style={{
                          transform: `translate3d(${tahoeHoverLens.x}px, 0, 0)`,
                          width: `${tahoeHoverLens.w}px`,
                        }}
                      />
                      {tahoeActiveLens.ready && (
                        <span
                          aria-hidden="true"
                          className="tahoe-nav-lens"
                          style={{
                            transform: `translate3d(${tahoeActiveLens.x}px, 0, 0)`,
                            width: `${tahoeActiveLens.w}px`,
                          }}
                        />
                      )}
                      {tahoeHubs.map((hub) => {
                        const isCurrent = activeHubId === hub.id;
                        return (
                          <button
                            key={hub.id}
                            ref={(el) => {
                              tahoeBtnRefs.current[hub.id] = el;
                            }}
                            type="button"
                            onMouseEnter={(e) => {
                              prefetchRoute(hub.item.route);
                              const t = e.currentTarget;
                              setTahoeHoverLens({ x: t.offsetLeft, w: t.offsetWidth, visible: true });
                            }}
                            onTouchStart={() => prefetchRoute(hub.item.route)}
                            onClick={() => handleSelectItem(hub.item)}
                            aria-current={isCurrent ? 'page' : undefined}
                            className={`tahoe-nav-link ${isCurrent ? 'is-active' : ''}`}
                          >
                            <span>{hub.label}</span>
                          </button>
                        );
                      })}
                    </div>

                    {/* Right: Status, Search, Timer, Notif, Accent, Theme, Auth Pill */}
                    <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
                      {backendStatus !== 'online' && (
                        <div
                          role="status"
                          aria-live="polite"
                          data-backend-status={backendStatus}
                          className="inline-flex h-7 max-w-[110px] items-center gap-1.5 rounded-full border border-amber-300/80 bg-amber-50/90 px-2 text-[10px] font-bold text-amber-800 dark:border-amber-500/40 dark:bg-amber-950/75 dark:text-amber-200 sm:max-w-none"
                        >
                          <span
                            aria-hidden="true"
                            className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                              backendStatus === 'offline' ? 'bg-slate-400' : 'animate-pulse bg-amber-500'
                            }`}
                          />
                          <span className="truncate">
                            {backendStatus === 'offline' ? 'Offline' : 'Đang kết nối'}
                          </span>
                        </div>
                      )}

                      <button
                        type="button"
                        onClick={onOpenSearch}
                        className={`inline-flex h-9 w-9 items-center justify-center rounded-full text-[var(--fl-ink)] transition-colors hover:bg-[var(--fl-accent-soft)] lg:tahoe-orb-btn lg:h-8 lg:w-8 zopa-btn-press ${FOCUS_RING}`}
                        aria-label="Mở bảng lệnh & tìm kiếm nhanh"
                        title="Tìm kiếm & lệnh nhanh (Ctrl+K)"
                      >
                        <Search className="h-[17px] w-[17px] lg:h-3.5 lg:w-3.5" />
                      </button>

                      <FocusTimerPill />

                      <button
                        type="button"
                        onClick={onToggleAccent}
                        title="Đổi giọng phát âm ưu tiên (UK / US)"
                        aria-label={`Giọng phát âm ${accent}`}
                        className={`tahoe-orb-btn hidden h-8 items-center justify-center gap-1 rounded-full px-2.5 font-mono text-[11px] font-bold sm:inline-flex zopa-btn-press ${FOCUS_RING}`}
                      >
                        <Volume2 className="hidden h-3 w-3 text-[var(--fl-accent)] md:inline" />
                        <span>{accent}</span>
                      </button>

                      <button
                        type="button"
                        onClick={onToggleTheme}
                        title={theme === 'dark' ? 'Chuyển giao diện Sáng' : 'Chuyển giao diện Tối'}
                        aria-label="Đổi giao diện Sáng / Tối"
                        className={`tahoe-orb-btn hidden h-8 w-8 items-center justify-center rounded-full sm:inline-flex zopa-btn-press ${FOCUS_RING}`}
                      >
                        {theme === 'dark' ? <Sun className="h-3.5 w-3.5 text-amber-300" /> : <Moon className="h-3.5 w-3.5" />}
                      </button>

                      <div ref={notifDropdownRef} className="relative hidden sm:block">
                        <button
                          type="button"
                          onClick={() => {
                            const next = !notifOpen;
                            setNotifOpen(next);
                            if (next) refreshNotifications();
                          }}
                          aria-expanded={notifOpen}
                          aria-label="Thông báo & nhắc học tập"
                          title="Nhắc học tập & SRS"
                          className={`tahoe-orb-btn relative inline-flex h-8 w-8 items-center justify-center rounded-full zopa-btn-press ${FOCUS_RING}`}
                        >
                          <Bell className="h-3.5 w-3.5" />
                          {activeNotifCount > 0 && (
                            <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[var(--fl-accent)] px-1 font-mono text-[9px] font-bold text-white shadow-sm">
                              {activeNotifCount}
                            </span>
                          )}
                        </button>

                        {notifOpen && (
                          <div
                            role="dialog"
                            aria-label="Thông báo học tập"
                            className="aurora-glass-popover fixed right-3 top-16 z-50 w-[min(92vw,340px)] rounded-2xl p-3 sm:absolute sm:right-0 sm:top-full sm:mt-2"
                          >
                            <div className="mb-2 flex items-center justify-between border-b border-[var(--fl-line)] pb-2">
                              <span className="text-xs font-bold text-[var(--fl-ink)]">
                                Nhắc nhở học tập
                              </span>
                              <button
                                type="button"
                                onClick={() => setNotifSeen(true)}
                                className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[11px] font-semibold text-[var(--fl-accent)] hover:bg-[var(--fl-accent-soft)] ${FOCUS_RING}`}
                              >
                                <CheckCheck className="h-3.5 w-3.5" />
                                <span>Đã xem</span>
                              </button>
                            </div>
                            <div className="space-y-1.5">
                              {notifications.map((n) => {
                                const targetItem =
                                  ALL_NAV_ITEMS.find((it) => it.id === n.itemId) || ALL_NAV_ITEMS[0];
                                return (
                                  <button
                                    key={n.id}
                                    type="button"
                                    onClick={() => {
                                      setNotifSeen(true);
                                      handleSelectItem({
                                        ...targetItem,
                                        anchorId: n.anchorId ?? targetItem.anchorId,
                                      });
                                    }}
                                    className={`flex w-full flex-col gap-1 rounded-xl border border-transparent bg-white/70 p-2.5 text-left transition-colors hover:border-blue-200 hover:bg-white dark:bg-white/[0.06] dark:hover:bg-white/[0.1] ${FOCUS_RING}`}
                                  >
                                    <div className="flex items-center justify-between gap-2">
                                      <span className="truncate text-xs font-bold text-[var(--fl-ink)]">
                                        {n.title}
                                      </span>
                                      <span className="shrink-0 rounded-full bg-[var(--fl-accent-soft)] px-2 py-0.5 text-[10px] font-bold text-[var(--fl-accent)]">
                                        {n.badge}
                                      </span>
                                    </div>
                                    <p className="text-[11px] leading-snug text-[var(--fl-muted)]">
                                      {n.desc}
                                    </p>
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                        )}
                      </div>

                      {/* Account & Auth Menu */}
                      <div ref={accountDropdownRef} className="relative flex items-center gap-1.5">
                        {effectiveAuthState === 'SIGNED_OUT' ? (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                onOpenAuth
                                  ? onOpenAuth('login')
                                  : handleSelectItem(
                                      ALL_NAV_ITEMS.find((i) => i.id === 'me-settings') || ALL_NAV_ITEMS[0]
                                    )
                              }
                              data-testid="header-login-btn"
                              aria-label="Đăng nhập"
                              className={`tahoe-cta-pill inline-flex h-[34px] min-w-[34px] items-center justify-center gap-1.5 rounded-full px-3 text-[11.5px] font-semibold lg:h-[36px] lg:px-3.5 lg:text-xs zopa-btn-press ${FOCUS_RING}`}
                            >
                              <LogIn className="h-3.5 w-3.5" />
                              <span className="hidden min-[360px]:inline">Đăng nhập</span>
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                onOpenAuth
                                  ? onOpenAuth('register')
                                  : handleSelectItem(
                                      ALL_NAV_ITEMS.find((i) => i.id === 'me-settings') || ALL_NAV_ITEMS[0]
                                    )
                              }
                              data-testid="header-register-btn"
                              className={`tahoe-orb-btn hidden h-[34px] items-center gap-1 rounded-full px-2.5 text-xs font-semibold 2xl:inline-flex zopa-btn-press ${FOCUS_RING}`}
                            >
                              <UserPlus className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                              <span>Đăng ký</span>
                            </button>
                          </>
                        ) : effectiveAuthState === 'GUEST' ? (
                          <div className="relative">
                            <button
                              type="button"
                              onClick={() => setAccountMenuOpen((o) => !o)}
                              data-testid="header-account-btn"
                              aria-label="Tài khoản Khách"
                              aria-expanded={accountMenuOpen}
                              className={`zopa-outline-pill inline-flex h-9 min-w-[38px] items-center justify-center gap-1.5 rounded-full px-2.5 text-xs font-semibold lg:h-[34px] zopa-btn-press ${FOCUS_RING}`}
                            >
                              <User className="h-3.5 w-3.5 shrink-0 text-[var(--fl-accent)]" />
                              <span className="hidden max-w-[120px] truncate sm:inline">Khách</span>
                              <ChevronDown className="hidden h-3 w-3 opacity-75 sm:inline" />
                            </button>

                            {accountMenuOpen && (
                              <div
                                role="menu"
                                className="aurora-glass-popover fixed right-3 top-16 z-50 w-[260px] rounded-2xl p-2.5 sm:absolute sm:right-0 sm:top-full sm:mt-2"
                              >
                                <div className="mb-2 rounded-xl bg-[var(--fl-accent-soft)] px-3 py-2 text-[11px]">
                                  <p className="font-bold text-[var(--fl-ink)]">Khách — Chưa đăng nhập</p>
                                  <p className="mt-0.5 text-[var(--fl-muted)]">
                                    Tiến độ hiện lưu cục bộ. Đăng nhập hoặc đăng ký để đồng bộ vĩnh viễn.
                                  </p>
                                </div>
                                <div className="space-y-1">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setAccountMenuOpen(false);
                                      if (onOpenAuth) onOpenAuth('login');
                                      else handleSelectItem(ALL_NAV_ITEMS.find((i) => i.id === 'me-settings') || ALL_NAV_ITEMS[0]);
                                    }}
                                    className="tahoe-cta-pill flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-bold text-white"
                                  >
                                    <LogIn className="h-3.5 w-3.5" />
                                    <span>Đăng nhập &amp; Lưu tiến độ</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setAccountMenuOpen(false);
                                      if (onOpenAuth) onOpenAuth('register');
                                    }}
                                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[var(--fl-ink)] hover:bg-[var(--fl-accent-soft)]"
                                  >
                                    <UserPlus className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                                    <span>Tạo tài khoản mới</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setAccountMenuOpen(false);
                                      onLogout?.();
                                    }}
                                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
                                  >
                                    <LogOut className="h-3.5 w-3.5" />
                                    <span>Thoát chế độ Khách</span>
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>
                        ) : (
                          <div className="relative">
                            <button
                              type="button"
                              onClick={() => setAccountMenuOpen((o) => !o)}
                              data-testid="header-account-btn"
                              aria-label="Hồ sơ & Tài khoản"
                              aria-expanded={accountMenuOpen}
                              className={`tahoe-orb-btn inline-flex h-9 min-w-[38px] items-center justify-center gap-1.5 rounded-full p-1 text-xs font-semibold sm:pr-2.5 lg:h-[34px] zopa-btn-press ${FOCUS_RING}`}
                            >
                              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--fl-accent)] text-[11px] font-bold text-white">
                                {displayUserName.slice(0, 1).toUpperCase()}
                              </span>
                              <span className="hidden max-w-[92px] truncate sm:inline">{displayUserName}</span>
                              <ChevronDown className="hidden h-3 w-3 opacity-70 sm:inline" />
                            </button>

                            {accountMenuOpen && (
                              <div
                                role="menu"
                                className="aurora-glass-popover fixed right-3 top-16 z-50 w-[240px] rounded-2xl p-2.5 sm:absolute sm:right-0 sm:top-full sm:mt-2"
                              >
                                <div className="mb-2 border-b border-[var(--fl-line)] pb-2">
                                  <p className="truncate text-xs font-bold text-[var(--fl-ink)]">{displayUserName}</p>
                                  <p className="truncate text-[11px] text-[var(--fl-muted)]">
                                    @{currentUser?.username} · {effectiveAuthState === 'ADMIN' ? 'Quản trị viên' : 'Đã đăng nhập'}
                                  </p>
                                </div>
                                <div className="space-y-1">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setAccountMenuOpen(false);
                                      handleSelectItem(ALL_NAV_ITEMS.find((i) => i.id === 'me-settings') || ALL_NAV_ITEMS[0]);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[var(--fl-ink)] hover:bg-[var(--fl-accent-soft)]"
                                  >
                                    <Settings className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                                    <span>Hồ sơ &amp; Cài đặt</span>
                                  </button>
                                  {onOpenAuth && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setAccountMenuOpen(false);
                                        onOpenAuth('login');
                                      }}
                                      className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[var(--fl-ink)] hover:bg-[var(--fl-accent-soft)]"
                                    >
                                      <LogIn className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                                      <span>Chuyển tài khoản</span>
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    data-testid="header-logout-btn"
                                    onClick={() => {
                                      setAccountMenuOpen(false);
                                      onLogout?.();
                                    }}
                                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-bold text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
                                  >
                                    <LogOut className="h-3.5 w-3.5" />
                                    <span>Đăng xuất</span>
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </header>
            </>
          )}

          {/* Open Floating Grid Shell (EXACT AIN Korea aesthetic — zero outer window box border!) */}
          <div className="mx-auto flex w-full max-w-[1440px] flex-1 items-start gap-5 px-3.5 pt-1 sm:px-5 lg:px-6 lg:pt-3">
          {/* Floating Frosted Porcelain Left Rail Card (matches AIN Korea filter-rail!) */}
          {showDesktopSidebar && (
            <aside
              ref={sidebarRef}
              aria-label="Thanh điều hướng học tập"
              data-sidebar-collapsed={sidebarCollapsed ? 'true' : 'false'}
              className={`zopa-porcelain-rail sticky top-[72px] z-30 hidden max-h-[calc(100vh-146px)] shrink-0 flex-col overflow-hidden lg:flex ${
                effectiveReducedMotion ? '' : 'transition-[width] duration-200 ease-out'
              } ${sidebarCollapsed ? 'w-[68px]' : 'w-[244px]'}`}
            >
              {/* Recessed Pill Search Field (no traffic lights, no cluttered logo dup!) */}
              {!sidebarCollapsed && (
                <div className="px-3.5 pt-3.5 pb-2">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3 top-[10px] h-3.5 w-3.5 text-[var(--fl-soft)]" />
                    <input
                      type="text"
                      value={sidebarQuery}
                      onChange={(e) => setSidebarQuery(e.target.value)}
                      placeholder="Tìm mục học... (phím /)"
                      aria-label="Tìm chức năng sidebar"
                      className="zopa-rail-search h-[36px] w-full rounded-[10px] pl-8 pr-3 text-[12.5px] font-medium placeholder:text-[var(--fl-soft)]"
                    />
                  </div>
                </div>
              )}

              {/* Sidebar Navigation Groups (7 Clean V24 Groups + Admin if isAdmin) */}
              <nav
                aria-label="7 nhóm học tập chính"
                data-sidebar-groups={NAV_GROUPS.length}
                className={`zopa-scrollbar flex-1 space-y-1.5 py-3 ${
                  sidebarCollapsed ? 'overflow-visible px-2' : 'overflow-y-auto px-2.5'
                }`}
              >
                {NAV_GROUPS.filter((group) => {
                  const sq = sidebarQuery.trim().toLowerCase();
                  if (!sq) return true;
                  return (
                    group.title.toLowerCase().includes(sq) ||
                    group.items.some(
                      (it) =>
                        it.label.toLowerCase().includes(sq) ||
                        it.shortLabel.toLowerCase().includes(sq) ||
                        (it.keywords || []).some((k) => k.includes(sq))
                    )
                  );
                }).map((group) => {
                  const GroupIcon = group.icon;
                  const isActiveGroup = activeRoute !== 'admin' && activeGroup.id === group.id;
                  const isExpanded = Boolean(expandedGroups[group.id]);
                  const isFlyoutOpen = compactFlyoutGroupId === group.id;
                  const singleItem = group.items.length === 1 ? group.items[0] : null;

                  if (sidebarCollapsed) {
                    return (
                      <div
                        key={group.id}
                        className="relative flex justify-center"
                        onMouseEnter={() => {
                          cancelFlyoutClose();
                          setCompactFlyoutGroupId(group.id);
                        }}
                        onMouseLeave={scheduleFlyoutClose}
                      >
                        <button
                          type="button"
                          data-sidebar-group={group.id}
                          aria-label={group.title}
                          aria-expanded={singleItem ? undefined : isFlyoutOpen}
                          title={group.title}
                          onClick={() => {
                            if (singleItem) {
                              handleSelectItem(singleItem);
                            } else {
                              setCompactFlyoutGroupId((prev) =>
                                prev === group.id ? null : group.id
                              );
                            }
                          }}
                          className={`relative flex h-11 w-11 items-center justify-center rounded-2xl border transition-colors zopa-btn-press ${FOCUS_RING} ${
                            isActiveGroup
                              ? 'border-transparent text-white'
                              : 'border-transparent text-[var(--fl-muted)] hover:bg-[var(--fl-accent-soft)] hover:text-[var(--fl-accent)]'
                          }`}
                        >
                          {isActiveGroup &&
                            (effectiveReducedMotion ? (
                              <span
                                aria-hidden="true"
                                data-liquid-pill="sidebar-active-liquid-pill"
                                className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                              />
                            ) : (
                              <motion.span
                                layoutId="sidebar-active-liquid-pill"
                                aria-hidden="true"
                                data-liquid-pill="sidebar-active-liquid-pill"
                                transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                                className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                              />
                            ))}
                          <span className="relative z-10 flex items-center justify-center">
                            <GroupIcon className="h-4.5 w-4.5" />
                          </span>
                        </button>

                        {/* Compact Mode Hover / Click Flyout */}
                        {isFlyoutOpen && (
                          <div
                            onMouseEnter={cancelFlyoutClose}
                            onMouseLeave={scheduleFlyoutClose}
                            role="menu"
                            aria-label={group.title}
                            className="aurora-glass-popover absolute left-full top-0 z-50 ml-2.5 w-64 rounded-2xl p-2"
                          >
                            <div className="mb-1.5 flex items-center justify-between border-b border-slate-200/70 px-2 py-1.5 dark:border-slate-700/70">
                              <span className="text-xs font-extrabold text-[#202C49] dark:text-white">
                                {group.title}
                              </span>
                              <span className="text-[10px] font-semibold text-[#52607D] dark:text-slate-400">
                                {group.items.length} mục
                              </span>
                            </div>
                            <div className="space-y-1">
                              {group.items.map((item) => {
                                const ItemIcon = item.icon;
                                const isCurrent = activeItem.id === item.id;
                                return (
                                  <button
                                    key={item.id}
                                    type="button"
                                    role="menuitem"
                                    data-nav-id={item.id}
                                    onClick={() => handleSelectItem(item)}
                                    className={`flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition-colors ${FOCUS_RING} ${
                                      isCurrent
                                        ? 'bg-indigo-500/12 text-indigo-800 dark:bg-indigo-500/25 dark:text-white'
                                        : 'text-[#202C49] hover:bg-white/80 dark:text-slate-200 dark:hover:bg-slate-800/80'
                                    }`}
                                  >
                                    <ItemIcon className={`h-4 w-4 shrink-0 ${item.accentClass}`} />
                                    <div className="min-w-0 flex-1">
                                      <p className="truncate text-xs font-bold">{item.label}</p>
                                      {item.desc && (
                                        <p className="truncate text-[10px] text-[#52607D] dark:text-slate-400">
                                          {item.desc}
                                        </p>
                                      )}
                                    </div>
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  }

                  // Expanded Mode (256px) Collapsible Accordion Groups
                  if (singleItem) {
                    const isCurrent = activeRoute !== 'admin' && activeItem.id === singleItem.id;
                    return (
                      <button
                        key={group.id}
                        type="button"
                        data-sidebar-group={group.id}
                        data-nav-id={singleItem.id}
                        onClick={() => handleSelectItem(singleItem)}
                        className={`relative flex w-full items-center gap-2.5 rounded-2xl border px-3 py-2.5 text-left text-xs font-extrabold transition-colors zopa-btn-press ${FOCUS_RING} ${
                          isCurrent
                            ? 'border-transparent text-white'
                            : 'border-transparent text-[var(--fl-muted)] hover:bg-[var(--fl-accent-soft)] hover:text-[var(--fl-accent)]'
                        }`}
                      >
                        {isCurrent &&
                          (effectiveReducedMotion ? (
                            <span
                              aria-hidden="true"
                              data-liquid-pill="sidebar-active-liquid-pill"
                              className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                            />
                          ) : (
                            <motion.span
                              layoutId="sidebar-active-liquid-pill"
                              aria-hidden="true"
                              data-liquid-pill="sidebar-active-liquid-pill"
                              transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                              className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                            />
                          ))}
                        <GroupIcon
                          className={`relative z-10 h-4 w-4 shrink-0 ${
                            isCurrent ? 'text-white' : 'text-[var(--fl-soft)]'
                          }`}
                        />
                        <span className="relative z-10 truncate">{group.title}</span>
                      </button>
                    );
                  }

                  return (
                    <div key={group.id} className="space-y-1">
                      <button
                        type="button"
                        data-sidebar-group={group.id}
                        aria-expanded={isExpanded}
                        onClick={() => toggleGroupAccordion(group.id)}
                        className={`relative flex w-full items-center justify-between gap-2 rounded-2xl px-3 py-2 text-left text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                          isActiveGroup
                            ? (isExpanded ? 'bg-[var(--fl-accent-soft)] text-[var(--fl-accent)]' : 'text-white')
                            : 'text-[var(--fl-muted)] hover:bg-[var(--fl-accent-soft)] hover:text-[var(--fl-accent)]'
                        }`}
                      >
                        {isActiveGroup &&
                          !isExpanded &&
                          (effectiveReducedMotion ? (
                            <span
                              aria-hidden="true"
                              data-liquid-pill="sidebar-active-liquid-pill"
                              className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                            />
                          ) : (
                            <motion.span
                              layoutId="sidebar-active-liquid-pill"
                              aria-hidden="true"
                              data-liquid-pill="sidebar-active-liquid-pill"
                              transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                              className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                            />
                          ))}
                        <span className="relative z-10 flex min-w-0 items-center gap-2.5">
                          <GroupIcon className="h-4 w-4 shrink-0 opacity-85" />
                          <span className="truncate">{group.title}</span>
                        </span>
                        <ChevronDown
                          className={`relative z-10 h-3.5 w-3.5 shrink-0 opacity-65 transition-transform duration-150 ${
                            isExpanded ? 'rotate-180' : ''
                          }`}
                        />
                      </button>

                      {isExpanded && (
                        <div className="ml-2 space-y-0.5 pl-1.5">
                          {group.items.map((item) => {
                            const ItemIcon = item.icon;
                            const isCurrent = activeRoute !== 'admin' && activeItem.id === item.id;
                            return (
                              <button
                                key={item.id}
                                type="button"
                                data-nav-id={item.id}
                                onMouseEnter={() => prefetchRoute(item.route)}
                                onTouchStart={() => prefetchRoute(item.route)}
                                onClick={() => handleSelectItem(item)}
                                title={item.desc || item.label}
                                className={`relative flex min-h-[44px] w-full items-center gap-2 rounded-xl px-2.5 py-2 text-left text-xs font-semibold transition-colors zopa-btn-press ${FOCUS_RING} ${
                                  isCurrent
                                    ? 'font-semibold text-white'
                                    : 'text-[var(--fl-muted)] hover:bg-[var(--fl-accent-soft)] hover:text-[var(--fl-accent)]'
                                }`}
                              >
                                {isCurrent &&
                                  (effectiveReducedMotion ? (
                                    <span
                                      aria-hidden="true"
                                      data-liquid-pill="sidebar-active-liquid-pill"
                                      className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                                    />
                                  ) : (
                                    <motion.span
                                      layoutId="sidebar-active-liquid-pill"
                                      aria-hidden="true"
                                      data-liquid-pill="sidebar-active-liquid-pill"
                                      transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                                      className="zopa-rail-active-pill pointer-events-none absolute inset-0 rounded-[12px]"
                                    />
                                  ))}
                                <ItemIcon className={`relative z-10 h-3.5 w-3.5 shrink-0 ${isCurrent ? 'text-white' : 'text-[var(--fl-soft)]'}`} />
                                <span className="relative z-10 truncate">{item.label}</span>
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })}

                {/* Admin Group rendered ONLY when isAdmin === true */}
                {isAdmin && (
                  <div className="pt-2">
                    <button
                      type="button"
                      data-nav-id="admin"
                      onClick={() => handleSelectItem(ADMIN_NAV_ITEM)}
                      title={ADMIN_NAV_ITEM.label}
                      className={`relative flex w-full items-center rounded-2xl border text-xs font-extrabold transition-colors zopa-btn-press ${FOCUS_RING} ${
                        sidebarCollapsed ? 'h-11 justify-center px-0' : 'gap-2.5 px-3 py-2.5'
                      } ${
                        activeRoute === 'admin'
                          ? 'border-rose-400 text-white shadow-sm'
                          : 'border-rose-300/70 bg-rose-50/80 text-rose-700 hover:bg-rose-100 dark:border-rose-500/40 dark:bg-rose-950/60 dark:text-rose-200'
                      }`}
                    >
                      {activeRoute === 'admin' &&
                        (effectiveReducedMotion ? (
                          <span
                            aria-hidden="true"
                            data-liquid-pill="sidebar-active-liquid-pill"
                            className="pointer-events-none absolute inset-0 rounded-2xl bg-rose-500 shadow-sm"
                          />
                        ) : (
                          <motion.span
                            layoutId="sidebar-active-liquid-pill"
                            aria-hidden="true"
                            data-liquid-pill="sidebar-active-liquid-pill"
                            transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                            className="pointer-events-none absolute inset-0 rounded-2xl bg-rose-500 shadow-sm"
                          />
                        ))}
                      <ShieldCheck className="relative z-10 h-4 w-4 shrink-0" />
                      {!sidebarCollapsed && <span className="relative z-10 truncate">{ADMIN_NAV_ITEM.label}</span>}
                    </button>
                  </div>
                )}
              </nav>

              {/* Sidebar Footer: Expand button in compact mode or quick age indicator in expanded mode */}
              <div className="shrink-0 border-t border-[var(--fl-line)] p-2.5">
                {sidebarCollapsed ? (
                  <button
                    type="button"
                    onClick={() => setSidebarCollapsed(false)}
                    title="Mở rộng thanh bên"
                    aria-label="Mở rộng thanh bên"
                    className={`mx-auto flex h-10 w-10 items-center justify-center rounded-xl text-[#52607D] transition-colors hover:bg-white/80 hover:text-[#202C49] dark:text-slate-300 dark:hover:bg-slate-800/80 dark:hover:text-white ${FOCUS_RING}`}
                  >
                    <PanelLeftOpen className="h-4 w-4" />
                  </button>
                ) : (
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-[var(--fl-accent-soft)] px-2.5 py-2 text-[11px]">
                    <span className="truncate font-bold text-[#202C49] dark:text-slate-200">
                      {AGE_PROFILE_META[ageProfile].shortLabel}
                    </span>
                    <button
                      type="button"
                      onClick={() => setDistractionFree(true)}
                      title="Bật chế độ tập trung (Ctrl+\)"
                      className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-1.5 py-0.5 font-semibold text-indigo-700 hover:bg-indigo-50 dark:text-indigo-300 dark:hover:bg-indigo-950/60 ${FOCUS_RING}`}
                    >
                      <EyeOff className="h-3 w-3" />
                      <span>Tập trung</span>
                    </button>
                  </div>
                )}
              </div>
            </aside>
          )}

          {/* Main Content Shell */}
          <div className="flex min-w-0 flex-1 flex-col">
            {/* Main Viewport */}
            <main className="w-full min-w-0 flex-1 pb-[calc(94px+env(safe-area-inset-bottom))] pt-0 lg:pb-28">
              <RouteTransitionWrapper routeKey={activeRoute}>{children}</RouteTransitionWrapper>
              {!strictExam && !distractionFree && (
                <footer className="mt-10 pb-2">
                  <div className="tahoe-footer-glass liquid-glass p-4 sm:px-5 sm:py-4">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex items-center gap-2.5 text-[12px] text-[var(--fl-muted)]">
                        <ZopalishLogo variant="icon" size={24} />
                        <span>
                          <strong className="font-semibold text-[var(--fl-ink)]">Zopalish</strong> · Nền tảng tự học tiếng Anh miễn phí, phi thương mại · Không thu thập SĐT, Email hay CCCD.
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setLegalModalTab('privacy')}
                          className="tahoe-footer-pill"
                        >
                          Bảo mật &amp; Dữ liệu
                        </button>
                        <button
                          type="button"
                          onClick={() => setLegalModalTab('terms')}
                          className="tahoe-footer-pill"
                        >
                          Điều khoản &amp; Thương hiệu
                        </button>
                        <button
                          type="button"
                          onClick={() => setLegalModalTab('children')}
                          className="tahoe-footer-pill"
                        >
                          An toàn trẻ em
                        </button>
                        <button
                          type="button"
                          onClick={() => setLegalModalTab('copyright')}
                          className="tahoe-footer-pill"
                        >
                          Bản quyền &amp; Gỡ bỏ
                        </button>
                      </div>
                    </div>
                  </div>
                </footer>
              )}
            </main>
          </div>
          </div>

          {/* AIN Korea Monochrome Tonal Sapphire Floating Dock (Desktop lg+) */}
          {!strictExam && !distractionFree && (
            <nav
              aria-label="Thanh Dock nhanh"
              className="macos-dock-shell hidden lg:block"
            >
              <div ref={dockRef} className="macos-dock">
                {macosDockApps.map((app, idx) => {
                  const Icon = app.icon;
                  const target = ALL_NAV_ITEMS.find((i) => i.id === app.navId);
                  if (!target) return null;
                  return (
                    <button
                      key={app.id}
                      ref={(el) => {
                        dockItemRefs.current[idx] = el;
                      }}
                      type="button"
                      onMouseEnter={() => prefetchRoute(target.route)}
                      onClick={() => {
                        triggerDockBounce(idx);
                        handleSelectItem(target);
                      }}
                      aria-label={app.label}
                      aria-current={app.activeMatch ? 'page' : undefined}
                      className={`macos-dock-item ${app.activeMatch ? 'is-active' : ''}`}
                    >
                      <span className="macos-dock-tooltip">{app.label}</span>
                      <span className={`macos-dock-squircle ${app.tone}`}>
                        <Icon className="h-[19px] w-[19px]" />
                      </span>
                      <span className="macos-dock-dot" aria-hidden="true" />
                    </button>
                  );
                })}
                <span className="macos-dock-divider" aria-hidden="true" />
                <button
                  ref={(el) => {
                    dockItemRefs.current[macosDockApps.length] = el;
                  }}
                  type="button"
                  onClick={() => {
                    triggerDockBounce(macosDockApps.length);
                    onOpenSearch();
                  }}
                  aria-label="Tìm kiếm nhanh"
                  className="macos-dock-item"
                >
                  <span className="macos-dock-tooltip">Tìm nhanh ⌘K</span>
                  <span className="macos-dock-squircle is-glass">
                    <Search className="h-[18px] w-[18px]" />
                  </span>
                  <span className="macos-dock-dot" aria-hidden="true" />
                </button>
                <button
                  ref={(el) => {
                    dockItemRefs.current[macosDockApps.length + 1] = el;
                  }}
                  type="button"
                  onClick={() => {
                    triggerDockBounce(macosDockApps.length + 1);
                    onNavigate('settings');
                  }}
                  aria-label="Cài đặt"
                  aria-current={normalizeRouteKey(activeRoute) === 'settings' ? 'page' : undefined}
                  className={`macos-dock-item ${normalizeRouteKey(activeRoute) === 'settings' ? 'is-active' : ''}`}
                >
                  <span className="macos-dock-tooltip">Cài đặt</span>
                  <span className="macos-dock-squircle is-pearl">
                    <Settings className="h-[18px] w-[18px]" />
                  </span>
                  <span className="macos-dock-dot" aria-hidden="true" />
                </button>
              </div>
            </nav>
          )}

          <LegalComplianceModal
            open={legalModalTab !== null}
            initialTab={legalModalTab ?? 'privacy'}
            onClose={() => setLegalModalTab(null)}
          />

          <NowPlayingBar strictExam={strictExam} />

          {/* Compact Restore Pill in Distraction-Free Mode (Desktop lg+) */}
          {distractionFree && !strictExam && (
            <button
              type="button"
              onClick={() => setDistractionFree(false)}
              className={`aurora-glass-pill fixed bottom-5 left-5 z-40 hidden items-center gap-2 px-3.5 py-2 text-xs font-extrabold text-[#202C49] transition-colors hover:border-indigo-300 dark:text-white lg:inline-flex zopa-btn-press ${FOCUS_RING}`}
              title="Khôi phục thanh điều hướng bên trái (Ctrl+\)"
            >
              <PanelLeftOpen className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              <span>Hiện thanh bên</span>
              <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
                Ctrl+\
              </kbd>
            </button>
          )}

          {/* Mobile Floating Liquid Glass Tab Bar (<1024px, exact 5 tabs: Trang chủ — Học tập — Thư viện — Luyện thi — Cá nhân) */}
          {!strictExam && (
            <nav
              aria-label="Thanh điều hướng nhanh di động"
              className={`pointer-events-none fixed inset-x-4 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 mx-auto max-w-[392px] transition-transform duration-200 lg:hidden ${
                scrollCompact && activeRoute === 'stories' ? 'translate-y-1 opacity-95' : 'translate-y-0 opacity-100'
              }`}
            >
              {(() => {
                const mobileActiveId = isOnHome
                  ? 'mob-home'
                  : activeGroup.id === 'learning' || activeGroup.id === 'games'
                    ? 'mob-learning'
                    : activeGroup.id === 'library'
                      ? 'mob-library'
                      : activeGroup.id === 'exams'
                        ? 'mob-exams'
                        : 'mob-profile';
                const mobileTabs = [
                  {
                    id: 'mob-home',
                    label: 'Trang chủ',
                    icon: Home,
                    onSelect: () => handleSelectItem(NAV_GROUPS[0].items[0]),
                  },
                  {
                    id: 'mob-learning',
                    label: 'Học tập',
                    icon: Compass,
                    onSelect: () => handleSelectItem(NAV_GROUPS[1].items[0]),
                  },
                  {
                    id: 'mob-library',
                    label: 'Thư viện',
                    icon: BookMarked,
                    onSelect: () => handleSelectItem(NAV_GROUPS[2].items[0]),
                  },
                  {
                    id: 'mob-exams',
                    label: 'Luyện thi',
                    icon: Award,
                    onSelect: () => handleSelectItem(NAV_GROUPS[3].items[0]),
                  },
                  {
                    id: 'mob-profile',
                    label: 'Cá nhân',
                    icon: User,
                    onSelect: () => {
                      const settingsItem = ALL_NAV_ITEMS.find((i) => i.route === 'settings');
                      if (settingsItem) handleSelectItem(settingsItem);
                      else onNavigate('settings');
                    },
                  },
                ];
                return (
                  <GlassTabBar
                    items={mobileTabs}
                    activeId={mobileActiveId}
                    compact={scrollCompact && activeRoute === 'stories'}
                  />
                );
              })()}
            </nav>
          )}

          {/* Mobile Full 7-Group Draggable Liquid Glass Sheet Drawer */}
          {!strictExam && (
            <GlassBottomSheet
              open={mobileSheetOpen}
              title="Danh mục học tập"
              onClose={() => setMobileSheetOpen(false)}
              maxHeightClass="max-h-[86dvh]"
            >
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setMobileSheetOpen(false);
                      onOpenSearch();
                    }}
                    className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200/80 bg-white/85 px-3 py-1.5 text-xs font-bold text-[#202C49] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                  >
                    <Search className="h-3.5 w-3.5 text-indigo-500" />
                    <span>Tìm nhanh</span>
                  </button>
                  <button
                    type="button"
                    onClick={onToggleAccent}
                    className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200/80 bg-white/85 px-3 py-1.5 text-xs font-bold text-[#202C49] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-3.5 w-3.5 text-[var(--blue)]" />
                    <span>Giọng: {accent}</span>
                  </button>
                  <button
                    type="button"
                    onClick={onToggleTheme}
                    className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200/80 bg-white/85 px-3 py-1.5 text-xs font-bold text-[#202C49] dark:border-slate-700 dark:bg-slate-800 dark:text-amber-300 ${FOCUS_RING}`}
                  >
                    {theme === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
                    <span>{theme === 'dark' ? 'Nền tối' : 'Nền sáng'}</span>
                  </button>
                </div>

                <div>
                  <label
                    htmlFor="zopa-mobile-age-select"
                    className="mb-1 block text-[10px] font-extrabold uppercase tracking-wider text-[#52607D] dark:text-slate-400"
                  >
                    Hồ sơ độ tuổi
                  </label>
                  <select
                    id="zopa-mobile-age-select"
                    value={ageProfile}
                    onChange={(e) => setAgeProfile(e.target.value as AgeProfile)}
                    className={`min-h-[44px] w-full rounded-xl border border-slate-200/80 bg-white/90 px-3 py-2 text-xs font-bold text-[#202C49] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                  >
                    {(Object.keys(AGE_PROFILE_META) as AgeProfile[]).map((k) => (
                      <option key={k} value={k}>
                        {AGE_PROFILE_META[k].label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-4">
                  {NAV_GROUPS.map((group) => (
                    <div key={group.id} className="space-y-1.5">
                      <p className="px-1 text-[11px] font-extrabold uppercase tracking-wider text-[#52607D] dark:text-slate-400">
                        {group.title}
                      </p>
                      <div className="grid grid-cols-2 gap-1.5">
                        {group.items.map((item) => {
                          const Icon = item.icon;
                          const isCurrent = activeItem.id === item.id;
                          return (
                            <button
                              key={item.id}
                              type="button"
                              onMouseEnter={() => prefetchRoute(item.route)}
                              onTouchStart={() => prefetchRoute(item.route)}
                              onClick={() => handleSelectItem(item)}
                              className={`flex min-h-[44px] items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                                isCurrent
                                  ? 'border-[#1761e6] bg-[var(--soft)] text-[var(--blue)]'
                                  : 'border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--bg)]'
                              }`}
                            >
                              <Icon className={`h-4 w-4 shrink-0 ${item.accentClass}`} />
                              <span className="truncate">{item.shortLabel}</span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}

                  {isAdmin && (
                    <button
                      type="button"
                      onClick={() => handleSelectItem(ADMIN_NAV_ITEM)}
                      className={`flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3 py-2.5 text-xs font-extrabold text-rose-700 dark:border-rose-500/40 dark:bg-rose-950/60 dark:text-rose-200 ${FOCUS_RING}`}
                    >
                      <ShieldCheck className="h-4 w-4" />
                      <span>{ADMIN_NAV_ITEM.label}</span>
                    </button>
                  )}
                </div>
              </div>
            </GlassBottomSheet>
          )}
          <GlassCommandPalette
            open={cmdPaletteOpen}
            onClose={() => setCmdPaletteOpen(false)}
            items={ALL_NAV_ITEMS.map((it) => ({
              id: it.id,
              label: it.label,
              subtitle: it.desc || it.shortLabel,
              onSelect: () => handleSelectItem(it),
            }))}
          />
        </div>
      </MotionConfig>
    </LearnerPreferencesContext.Provider>
  );
};
