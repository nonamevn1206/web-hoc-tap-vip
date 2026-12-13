import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  Award,
  Bell,
  BookMarked,
  Check,
  Cloud,
  Download,
  Flame,
  Globe,
  HardDrive,
  Loader2,
  Lock,
  LogIn,
  LogOut,
  Moon,
  Plus,
  RefreshCw,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  Trash2,
  Trophy,
  Upload,
  UserPlus,
  Volume2,
  Waves,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { KeyRound } from 'lucide-react';
import { AuthPanel } from '../components/AuthModal';
import {
  AGE_PROFILE_META,
  useLearnerPreferences,
  type AgeProfile,
  type FontScale,
} from '../components/Layout';
import {
  apiDelete,
  apiGet,
  apiPost,
  apiPut,
  clearAuthSession,
} from '../lib/api';
import { usePrefersReducedMotion } from '../lib/motion';
import {
  loadStoredZopaSettings,
  zopaBus,
  type ZopaDisplaySettings,
  type ZopaIntensity,
  type ZopaSettingsPatch,
} from '../lib/zopaBus';
import { zopaAudio } from '../lib/audio';
import {
  analyzeAndCleanStorage,
  DISPOSABLE_CATEGORIES,
  initAutomaticStorageCare,
  loadStorageCareMeta,
  loadStorageCarePolicy,
  saveStorageCarePolicy,
  STORAGE_CATEGORIES,
  type StorageCareMetaState,
  type StorageCarePolicy,
  type StorageCareReport,
  type StorageCategoryId,
} from '../lib/storageCare';
import { GlassButton, GlassSwitch } from '../components/glass';
import {
  checkForOtaUpdate,
  getOtaSnapshot,
  subscribeOtaStatus,
  updateOtaPreferences,
  type ZopaUpdateStatusSnapshot,
} from '../lib/zopaUpdate';
import {
  downloadAndVerifyOfflinePack,
  fetchAvailableOfflinePacks,
  flushSyncQueue,
  getLatestConnectivity,
  getPendingSyncCount,
  listDownloadedOfflinePacks,
  probeConnectivity,
  removeDownloadedOfflinePack,
  startOfflineSyncController,
  subscribeOfflineSync,
  type ConnectionStatus,
  type ConnectivitySnapshot,
  type DownloadedOfflinePackRecord,
  type OfflinePackSummary,
  type SyncBatchResponse,
} from '../lib/offlineSync';
import type {
  AuthState,
  DashboardData,
  NoteItem,
  PreferredAccent,
  ThemeMode,
  UserProfile,
} from '../types';

const TAB_SPRING = { type: 'spring' as const, stiffness: 460, damping: 36, mass: 0.8 };

const LiquidTabPill: React.FC<{
  layoutId: string;
  reducedMotion: boolean;
  className: string;
}> = ({ layoutId, reducedMotion, className }) => {
  if (reducedMotion) {
    return <span aria-hidden="true" className={className} />;
  }
  return (
    <motion.span
      layoutId={layoutId}
      aria-hidden="true"
      className={className}
      transition={TAB_SPRING}
    />
  );
};

export type ProfileTab = 'notebook' | 'achievements' | 'settings';

interface ProfileSettingsPageProps {
  initialTab: ProfileTab;
  user: UserProfile | null;
  authState?: AuthState;
  googleOAuthEnabled?: boolean;
  theme: ThemeMode;
  onToggleTheme: () => void;
  accent: PreferredAccent;
  onToggleAccent: () => void;
  onAuthChanged: () => void;
  onLogout?: () => Promise<void> | void;
  onEnterGuest?: () => Promise<void> | void;
  onAuthSuccess?: (payload: {
    user: UserProfile;
    authState: AuthState;
    hasGuestProgress?: boolean;
    message?: string;
  }) => void;
}

interface JournalSummaryItem {
  id: number;
  prompt: string;
  user_answer: string;
  expected_answer: string;
  resolved: number | boolean;
  mode: string;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const AVATAR_PRESETS = [
  { id: 'owl', label: 'Cú Trí Tuệ', icon: '🦉' },
  { id: 'fox', label: 'Cáo Nhanh Nhẹn', icon: '🦊' },
  { id: 'astronaut', label: 'Phi Hành Gia', icon: '👩‍🚀' },
  { id: 'book', label: 'Học Giả', icon: '📚' },
  { id: 'star', label: 'Ngôi Sao', icon: '🌟' },
  { id: 'rocket', label: 'Tên Lửa', icon: '🚀' },
];

const GRADE_OPTIONS = [
  'Mầm non (2–6 tuổi)',
  'Tiểu học (Lớp 1–5)',
  'THCS (Lớp 6–9)',
  'THPT (Lớp 10–12)',
  'Đại học / IELTS / TOEIC',
  'Đi làm / Giao tiếp',
];

const DAILY_GOAL_OPTIONS = ['10', '15', '20', '30', '45', '60'];

export const ProfileSettingsPage: React.FC<ProfileSettingsPageProps> = ({
  initialTab,
  user,
  authState,
  googleOAuthEnabled = false,
  theme,
  onToggleTheme,
  accent,
  onToggleAccent,
  onAuthChanged,
  onLogout,
  onEnterGuest,
  onAuthSuccess,
}) => {
  const {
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
  } = useLearnerPreferences();
  const prefersReducedMotion = usePrefersReducedMotion();
  const motionReduced = effectiveReducedMotion || prefersReducedMotion;

  const [tab, setTab] = useState<ProfileTab>(initialTab);
  const [otaSnap, setOtaSnap] = useState<ZopaUpdateStatusSnapshot>(() => getOtaSnapshot());

  useEffect(() => {
    return subscribeOtaStatus((next) => setOtaSnap(next));
  }, []);

  // Account panel toggles
  const [accountActionMode, setAccountActionMode] = useState<'none' | 'switch' | 'change_password'>('none');
  const [accountStatusMsg, setAccountStatusMsg] = useState<string | null>(null);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const handleDeleteOwnAccount = async () => {
    if (deleteBusy) return;
    setDeleteBusy(true);
    try {
      const res = await apiDelete<{ message_vi?: string }>('/api/auth/me');
      clearAuthSession();
      try {
        for (const k of Object.keys(window.localStorage)) {
          if (k.startsWith('zopa_exam_draft_') || k.startsWith('omni_')) {
            window.localStorage.removeItem(k);
          }
        }
      } catch {
        // ignore storage errors
      }
      setDeleteConfirmOpen(false);
      setAccountActionMode('none');
      setAccountStatusMsg(res?.message_vi || 'Đã xóa vĩnh viễn tài khoản và toàn bộ dữ liệu.');
      onAuthChanged();
    } catch (err) {
      setAccountStatusMsg(
        err instanceof Error ? err.message : 'Không thể xóa tài khoản. Vui lòng thử lại.'
      );
    } finally {
      setDeleteBusy(false);
    }
  };

  // Notebook & Error Journal summary state
  const [notes, setNotes] = useState<NoteItem[]>([]);
  const [notesLoading, setNotesLoading] = useState(false);
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [noteTags, setNoteTags] = useState('vocab');
  const [journalItems, setJournalItems] = useState<JournalSummaryItem[]>([]);

  // Achievements / Dashboard stats
  const [dash, setDash] = useState<DashboardData | null>(null);

  // Strict Learner-Only Preferences (zero AI provider / API keys / storage / admin controls / PII)
  const [learnerAvatar, setLearnerAvatar] = useState('owl');
  const [learnerGrade, setLearnerGrade] = useState('Đại học / IELTS / TOEIC');
  const [dailyGoal, setDailyGoal] = useState('20');
  const [notificationsEnabled, setNotificationsEnabled] = useState(true);
  const [privacyMode, setPrivacyMode] = useState<'public_leaderboard' | 'private_study'>(
    'public_leaderboard'
  );
  const [uiLanguage, setUiLanguage] = useState<'vi' | 'en'>('vi');
  const [prefsBusy, setPrefsBusy] = useState(false);
  const [prefsSaved, setPrefsSaved] = useState(false);
  const [prefsError, setPrefsError] = useState<string | null>(null);
  const [zopaSettings, setZopaSettings] = useState<ZopaDisplaySettings>(() =>
    loadStoredZopaSettings()
  );
  const [zopaSaving, setZopaSaving] = useState(false);
  const [zopaSavedMsg, setZopaSavedMsg] = useState<string | null>(null);

  // Learner Automatic Storage Care (strictly local browser storage; zero admin server controls)
  const [storagePolicy, setStoragePolicy] = useState<StorageCarePolicy>(() =>
    loadStorageCarePolicy()
  );
  const [storageMeta, setStorageMeta] = useState<StorageCareMetaState>(() =>
    loadStorageCareMeta()
  );
  const [storageReport, setStorageReport] = useState<StorageCareReport | null>(null);
  const [storageBusy, setStorageBusy] = useState(false);
  const [storageShowPreview, setStorageShowPreview] = useState(false);
  const [storageMsg, setStorageMsg] = useState<string | null>(null);

  // Offline Sync Queue & Offline Packs state
  const [connectivity, setConnectivity] = useState<ConnectivitySnapshot>(() =>
    getLatestConnectivity()
  );
  const [pendingSyncCount, setPendingSyncCount] = useState<number>(() =>
    getPendingSyncCount(user?.id)
  );
  const [syncingNow, setSyncingNow] = useState(false);
  const [lastSyncResult, setLastSyncResult] = useState<SyncBatchResponse | null>(null);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [offlinePacks, setOfflinePacks] = useState<OfflinePackSummary[]>([]);
  const [offlinePacksLoading, setOfflinePacksLoading] = useState(false);
  const [offlinePacksUnavailable, setOfflinePacksUnavailable] = useState(false);
  const [downloadedPacks, setDownloadedPacks] = useState<DownloadedOfflinePackRecord[]>(() =>
    listDownloadedOfflinePacks(user?.id)
  );
  const [downloadingPackId, setDownloadingPackId] = useState<string | null>(null);
  const [offlinePackMsg, setOfflinePackMsg] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    return initAutomaticStorageCare();
  }, []);

  useEffect(() => {
    const unsub = subscribeOfflineSync((snap) => {
      setConnectivity(snap.connectivity);
      setPendingSyncCount(snap.pendingCount);
      setSyncingNow(snap.syncing);
      if (snap.lastFlushResult) {
        setLastSyncResult(snap.lastFlushResult);
      }
    }, user?.id);
    const stopController = startOfflineSyncController(user?.id);
    setDownloadedPacks(listDownloadedOfflinePacks(user?.id));
    return () => {
      unsub();
      stopController();
    };
  }, [user?.id]);

  useEffect(() => {
    return zopaBus.subscribe((snap) => {
      setZopaSettings(snap.settings);
    });
  }, []);

  useEffect(() => {
    if (tab === 'notebook') {
      setNotesLoading(true);
      Promise.all([
        apiGet<{ notes: NoteItem[] }>('/api/notes').catch(() => ({ notes: [] })),
        apiGet<{ entries?: JournalSummaryItem[] }>('/api/writing/error-journal').catch(() => ({
          entries: [],
        })),
      ])
        .then(([nRes, jRes]) => {
          setNotes(nRes.notes || []);
          setJournalItems(Array.isArray(jRes.entries) ? jRes.entries : []);
        })
        .finally(() => setNotesLoading(false));
    } else if (tab === 'achievements') {
      apiGet<DashboardData>('/api/dashboard')
        .then((res) => setDash(res))
        .catch(() => setDash(null));
    } else if (tab === 'settings') {
      apiGet<{ settings: Record<string, unknown> }>('/api/settings')
        .then((res) => {
          const s = res?.settings || {};
          if (typeof s.avatar === 'string' && s.avatar.trim()) {
            setLearnerAvatar(s.avatar);
          }
          if (typeof s.grade === 'string' && s.grade.trim()) {
            setLearnerGrade(s.grade);
          }
          if (typeof s.daily_goal === 'string' && s.daily_goal.trim()) {
            setDailyGoal(s.daily_goal);
          }
          if (typeof s.notifications === 'string') {
            setNotificationsEnabled(s.notifications !== 'false' && s.notifications !== '0');
          }
          if (s.privacy === 'private_study' || s.privacy === 'public_leaderboard') {
            setPrivacyMode(s.privacy);
          }
          if (s.language === 'en' || s.language === 'vi') {
            setUiLanguage(s.language);
          }
        })
        .catch(() => {});
      apiGet<{ settings?: Partial<ZopaDisplaySettings> }>('/api/companion/state')
        .then((res) => {
          if (res?.settings) {
            const merged = zopaBus.setSettings(res.settings);
            setZopaSettings(merged);
          }
        })
        .catch(() => {});
      void analyzeAndCleanStorage({ dryRun: true, trigger: 'manual' })
        .then((rep) => {
          setStorageReport(rep);
          setStorageMeta(loadStorageCareMeta());
        })
        .catch(() => {});
      void probeConnectivity();
      setOfflinePacksLoading(true);
      void fetchAvailableOfflinePacks()
        .then(({ packs, offlineFallback }) => {
          setOfflinePacks(packs);
          setOfflinePacksUnavailable(offlineFallback);
        })
        .finally(() => setOfflinePacksLoading(false));
      setDownloadedPacks(listDownloadedOfflinePacks(user?.id));
    }
  }, [tab, user?.id]);

  const handleLogout = async () => {
    setAccountActionMode('none');
    if (onLogout) {
      await onLogout();
    } else {
      try {
        await apiPost('/api/auth/logout', {});
      } catch {
        // ignore network errors during logout
      }
      clearAuthSession();
      onAuthChanged();
    }
    setAccountStatusMsg('Đã đăng xuất an toàn.');
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteTitle.trim()) return;
    try {
      const res = await apiPost<{ note: NoteItem }>('/api/notes', {
        word_or_title: noteTitle.trim(),
        content: noteContent.trim(),
        tags: noteTags.trim(),
      });
      if (res.note) {
        setNotes((prev) => [res.note, ...prev.filter((n) => n.id !== res.note.id)]);
      }
      setNoteTitle('');
      setNoteContent('');
    } catch {
      // ignore
    }
  };

  const handleDeleteNote = async (id: number) => {
    try {
      await apiDelete(`/api/notes/${id}`);
      setNotes((prev) => prev.filter((n) => n.id !== id));
    } catch {
      // ignore
    }
  };

  const handleSaveLearnerPreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    setPrefsBusy(true);
    setPrefsSaved(false);
    setPrefsError(null);
    try {
      // Strictly send ONLY non-PII learner preference keys
      await apiPost('/api/settings', {
        avatar: learnerAvatar,
        age_profile: ageProfile,
        grade: learnerGrade,
        accent,
        theme,
        font_scale: fontScale,
        reduced_motion: reducedMotion ? 'true' : 'false',
        daily_goal: dailyGoal,
        notifications: notificationsEnabled ? 'true' : 'false',
        privacy: privacyMode,
        language: uiLanguage,
      });
      setPrefsSaved(true);
    } catch (err) {
      setPrefsError(
        err instanceof Error ? err.message : 'Không thể lưu tùy chọn người học.'
      );
    } finally {
      setPrefsBusy(false);
    }
  };

  const handleUpdateZopaSetting = async (patch: ZopaSettingsPatch) => {
    const next = zopaBus.setSettings(patch);
    setZopaSettings(next);
    setZopaSaving(true);
    setZopaSavedMsg(null);
    try {
      await apiPut('/api/companion/customize', { settings: next });
      window.dispatchEvent(new CustomEvent('zopa:companion-state-updated'));
      setZopaSavedMsg('Đã lưu cài đặt Zopa.');
    } catch {
      setZopaSavedMsg('Đã lưu trên thiết bị.');
    } finally {
      setZopaSaving(false);
    }
  };

  const handleUpdateStoragePolicy = (patch: Partial<StorageCarePolicy>) => {
    const next = saveStorageCarePolicy(patch);
    setStoragePolicy(next);
  };

  const handleToggleStorageCategory = (cat: StorageCategoryId) => {
    if (!DISPOSABLE_CATEGORIES.includes(cat)) return;
    const exists = storagePolicy.selectedCategories.includes(cat);
    const next = exists
      ? storagePolicy.selectedCategories.filter((c) => c !== cat)
      : [...storagePolicy.selectedCategories, cat];
    handleUpdateStoragePolicy({ selectedCategories: next });
  };

  const handleAnalyzeStorage = async () => {
    setStorageBusy(true);
    setStorageMsg(null);
    try {
      const rep = await analyzeAndCleanStorage({
        dryRun: true,
        categories: storagePolicy.selectedCategories,
        trigger: 'manual',
      });
      setStorageReport(rep);
      setStorageMeta(loadStorageCareMeta());
      setStorageShowPreview(true);
      setStorageMsg(
        `Phân tích xong: ${rep.disposableCandidates.length} mục tạm/cache có thể dọn (${rep.reclaimedMb} MB), ${rep.preservedCount} mục dữ liệu học tập được bảo vệ.`
      );
    } catch {
      setStorageMsg('Không thể phân tích bộ nhớ trình duyệt.');
    } finally {
      setStorageBusy(false);
    }
  };

  const handleRunSafeStorageCleanup = async () => {
    setStorageBusy(true);
    setStorageMsg(null);
    try {
      const rep = await analyzeAndCleanStorage({
        dryRun: false,
        categories: storagePolicy.selectedCategories,
        trigger: 'manual',
      });
      setStorageReport(rep);
      setStorageMeta(loadStorageCareMeta());
      setStorageShowPreview(false);
      if (rep.skippedReason) {
        setStorageMsg(rep.skippedReason);
      } else {
        setStorageMsg(
          `Dọn dẹp an toàn hoàn tất: đã thu hồi ${rep.reclaimedMb} MB (${rep.deletedCount} mục cache/tạm), giữ nguyên 100% dữ liệu học tập.`
        );
      }
    } catch {
      setStorageMsg('Dọn dẹp bộ nhớ thất bại.');
    } finally {
      setStorageBusy(false);
    }
  };

  const handleSyncNow = async () => {
    setSyncMsg(null);
    const res = await flushSyncQueue(user?.id);
    if (res.flushed && res.response) {
      setSyncMsg(
        `Đồng bộ xong: ${res.response.applied_count} đã lưu, ${res.response.duplicate_ignored_count} trùng bỏ qua, ${res.response.conflict_preserved_count} xung đột bảo toàn bản mới hơn.`
      );
    } else if (res.flushed && res.remaining === 0) {
      setSyncMsg('Hàng đợi trống — mọi tiến trình đã đồng bộ lên máy chủ.');
    } else {
      setSyncMsg(`Chưa thể đồng bộ (${res.error || 'mạng không sẵn sàng'}). Đã xếp lịch tự thử lại.`);
    }
  };

  const handleDownloadOfflinePack = async (pack: OfflinePackSummary) => {
    setDownloadingPackId(pack.pack_id);
    setOfflinePackMsg(null);
    try {
      const rec = await downloadAndVerifyOfflinePack(pack, user?.id);
      setDownloadedPacks(listDownloadedOfflinePacks(user?.id));
      setOfflinePackMsg(
        `Đã tải & xác thực SHA-256 gói "${rec.title}" (${(rec.size_bytes / 1024).toFixed(1)} KB).`
      );
    } catch (err) {
      setOfflinePackMsg(
        err instanceof Error ? err.message : 'Tải gói học ngoại tuyến thất bại.'
      );
    } finally {
      setDownloadingPackId(null);
    }
  };

  const handleRemoveOfflinePack = async (packId: string) => {
    await removeDownloadedOfflinePack(packId, user?.id);
    setDownloadedPacks(listDownloadedOfflinePacks(user?.id));
    setOfflinePackMsg(`Đã gỡ gói ngoại tuyến ${packId} khỏi thiết bị.`);
  };

  const formatByteLabel = (bytes: number): string => {
    if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const getConnectionBadge = (status: ConnectionStatus): { label: string; cls: string } => {
    switch (status) {
      case 'online':
        return {
          label: 'Trực tuyến',
          cls: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300',
        };
      case 'slow':
        return {
          label: 'Mạng chậm',
          cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300',
        };
      case 'backend_unavailable':
        return {
          label: 'Máy chủ tạm ngưng',
          cls: 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300',
        };
      default:
        return {
          label: 'Ngoại tuyến',
          cls: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
        };
    }
  };

  const activeProfile = dash?.profile || user;
  const unresolvedJournalCount = journalItems.filter((j) => !j.resolved).length;
  const badges = [
    {
      title: 'Khởi đầu bền bỉ',
      desc: 'Đạt chuỗi học tối thiểu 1 ngày',
      unlocked: (activeProfile?.streak_days ?? 0) >= 1,
    },
    {
      title: 'Tân binh 100 XP',
      desc: 'Tích lũy từ 100 điểm kinh nghiệm XP',
      unlocked: (activeProfile?.xp ?? 0) >= 100,
    },
    {
      title: 'Kho thẻ SRS',
      desc: 'Sở hữu ít nhất 10 thẻ từ vựng',
      unlocked: (dash?.srs_summary?.total_cards ?? 0) >= 10,
    },
    {
      title: 'Chiến binh Khảo thí',
      desc: 'Hoàn thành ít nhất 1 đề thi thử',
      unlocked: (dash?.exam_attempts?.length ?? 0) >= 1,
    },
  ];

  const activeAvatarMeta =
    AVATAR_PRESETS.find((a) => a.id === learnerAvatar) || AVATAR_PRESETS[0];

  return (
    <div className="space-y-6">
      {/* Section Switcher */}
      <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
            Sổ tay · Thành tích · Cài đặt Người học
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Tùy chỉnh hồ sơ học tập, giao diện đọc, mục tiêu mỗi ngày và quyền riêng tư cá nhân.
          </p>
        </div>
        <div
          role="tablist"
          aria-label="Khu vực hồ sơ và cài đặt"
          className="inline-flex flex-wrap gap-1.5 rounded-2xl border border-white/60 bg-white/55 p-1.5 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55"
        >
          {(
            [
              { id: 'notebook', label: 'Sổ tay & Lỗi sai', icon: BookMarked },
              { id: 'achievements', label: 'Thành tích', icon: Trophy },
              { id: 'settings', label: 'Cài đặt & Tài khoản', icon: Settings },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setTab(item.id)}
                className={`relative inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                  active
                    ? 'text-white'
                    : 'text-slate-700 hover:text-indigo-700 dark:text-slate-200 dark:hover:text-white'
                }`}
              >
                {active && (
                  <LiquidTabPill
                    layoutId="settings-tab-liquid-pill"
                    reducedMotion={motionReduced}
                    className="pointer-events-none absolute inset-0 rounded-xl border border-white/40 bg-gradient-to-r from-indigo-600 to-sky-600 shadow-[inset_0_1px_0_rgba(255,255,255,0.4),0_6px_16px_rgba(79,70,229,0.28)]"
                  />
                )}
                <Icon className="relative z-10 h-3.5 w-3.5" />
                <span className="relative z-10">{item.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab 1: Sổ tay học tập & Tóm tắt Sổ lỗi */}
      {tab === 'notebook' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <form onSubmit={handleAddNote} className="zopa-card space-y-3 p-5 lg:col-span-4">
              <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                Thêm ghi chú mới
              </h2>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Từ vựng hoặc Tiêu đề
                </label>
                <input
                  type="text"
                  required
                  value={noteTitle}
                  onChange={(e) => setNoteTitle(e.target.value)}
                  placeholder="Ví dụ: mitigate"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Nghĩa, ví dụ hoặc mẹo nhớ
                </label>
                <textarea
                  rows={4}
                  value={noteContent}
                  onChange={(e) => setNoteContent(e.target.value)}
                  placeholder="Làm dịu, giảm nhẹ (e.g., mitigate the risk)"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Thẻ phân loại (tags)
                </label>
                <input
                  type="text"
                  value={noteTags}
                  onChange={(e) => setNoteTags(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <button
                type="submit"
                className={`inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
              >
                <Plus className="h-4 w-4" />
                <span>Lưu vào Sổ tay</span>
              </button>
            </form>

            <div className="zopa-card p-5 lg:col-span-8">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Ghi chú đã lưu ({notes.length})
                </h2>
                {notesLoading && <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />}
              </div>

              {notes.length === 0 ? (
                <p className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
                  Sổ tay đang trống. Tra từ bằng ⌘K hoặc thêm ghi chú mới ở bên trái!
                </p>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {notes.map((n) => (
                    <div
                      key={n.id}
                      className="flex items-start justify-between gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-800/50"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-extrabold text-slate-900 dark:text-white">
                            {n.word_or_title}
                          </span>
                          {n.tags && (
                            <span className="rounded bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-900/50 dark:text-indigo-300">
                              {n.tags}
                            </span>
                          )}
                        </div>
                        {n.content && (
                          <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                            {n.content}
                          </p>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        <button
                          type="button"
                          onClick={() => zopaAudio.playWord(n.word_or_title, accent)}
                          className={`rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-indigo-600 dark:hover:bg-slate-700 ${FOCUS_RING}`}
                          title="Phát âm"
                        >
                          <Volume2 className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteNote(n.id)}
                          className={`rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950 ${FOCUS_RING}`}
                          title="Xóa ghi chú"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Writing Error Journal Summary */}
          <div className="zopa-card space-y-3 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-5 w-5 text-rose-500" />
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Tóm tắt Sổ lỗi Writing ({unresolvedJournalCount} chưa sửa / {journalItems.length} tổng)
                </h2>
              </div>
              <a
                href="#writing"
                className="text-xs font-bold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Mở Writing Academy →
              </a>
            </div>
            {journalItems.length === 0 ? (
              <p className="text-xs text-slate-500">
                Chưa có lỗi Writing nào được ghi nhận cho tài khoản hiện tại.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                {journalItems.slice(0, 6).map((j) => (
                  <div
                    key={j.id}
                    className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 text-xs dark:border-slate-800 dark:bg-slate-800/40"
                  >
                    <div className="flex items-center justify-between font-mono text-[10px]">
                      <span className="font-bold text-indigo-600 dark:text-indigo-400">
                        {j.mode}
                      </span>
                      <span className={j.resolved ? 'text-emerald-600' : 'text-rose-600'}>
                        {j.resolved ? 'Đã sửa' : 'Cần ôn lại'}
                      </span>
                    </div>
                    <p className="mt-1 font-bold text-slate-800 dark:text-slate-100">{j.prompt}</p>
                    <p className="mt-0.5 text-emerald-700 dark:text-emerald-300">
                      Chuẩn: {j.expected_answer}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 2: Thành tích & Lịch sử học tập */}
      {tab === 'achievements' && (
        <div className="space-y-6">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="space-y-1">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                Trình độ tiếng Anh hiện tại
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-indigo-500/12 px-3 py-1 font-mono text-xs font-extrabold text-indigo-700 dark:bg-indigo-400/20 dark:text-indigo-200">
                  {activeProfile?.cefr_level ? `CEFR ${activeProfile.cefr_level}` : 'Chưa đánh giá trình độ'}
                </span>
                <span className="text-xs text-slate-600 dark:text-slate-300">
                  {activeProfile?.xp ?? 0} XP · Chuỗi {activeProfile?.streak_days ?? 0} ngày
                </span>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <a
                href="#roadmap?tab=placement"
                className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>{activeProfile?.cefr_level ? 'Kiểm tra lại trình độ' : 'Kiểm tra trình độ đầu vào'}</span>
              </a>
              <a
                href="#roadmap"
                className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
              >
                <Target className="h-3.5 w-3.5 text-teal-600" />
                <span>Lộ trình học cá nhân hóa</span>
              </a>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {badges.map((b) => (
              <div
                key={b.title}
                className={`zopa-card p-4 ${
                  b.unlocked
                    ? 'border-amber-300/80 bg-amber-50/40 dark:border-amber-800/60 dark:bg-amber-950/20'
                    : 'opacity-70'
                }`}
              >
                <div className="flex items-center justify-between">
                  <Award
                    className={`h-6 w-6 ${b.unlocked ? 'text-amber-500' : 'text-slate-400'}`}
                  />
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      b.unlocked
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/60 dark:text-emerald-300'
                        : 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                    }`}
                  >
                    {b.unlocked ? 'Đã mở khóa' : 'Chưa đạt'}
                  </span>
                </div>
                <h3 className="mt-3 text-sm font-extrabold text-slate-900 dark:text-white">
                  {b.title}
                </h3>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{b.desc}</p>
              </div>
            ))}
          </div>

          <div className="zopa-card p-5">
            <div className="flex items-center gap-2">
              <Flame className="h-5 w-5 text-amber-500" />
              <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                Lịch sử học tập &amp; luyện đề gần đây
              </h2>
            </div>
            {(dash?.exam_attempts || []).length === 0 ? (
              <p className="py-6 text-sm text-slate-500 dark:text-slate-400">
                Chưa có lượt nộp đề nào. Hãy thử làm một bài IELTS, TOEIC hoặc Aptis!
              </p>
            ) : (
              <div className="mt-3 space-y-2">
                {(dash?.exam_attempts || []).slice(0, 8).map((att, idx) => (
                  <div
                    key={att.id || idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/50"
                  >
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">
                        {att.exam_title || `Đề #${att.exam_id}`}
                      </span>
                      <span className="ml-2 rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                        {att.exam_type || 'EXAM'}
                      </span>
                    </div>
                    <div className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
                      {att.score_raw !== null && att.score_raw !== undefined
                        ? `${att.score_raw}/${att.max_score ?? '?'}`
                        : 'Đã ghi nhận'}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 3: Strict Learner-Only Preferences & Account */}
      {tab === 'settings' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Personal Profile, Display, Motion & Goals */}
            <form
              onSubmit={handleSaveLearnerPreferences}
              className="zopa-card space-y-5 p-5 sm:p-6 lg:col-span-7"
            >
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                    Tùy chọn Học tập &amp; Quyền riêng tư
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    Cài đặt hiển thị, âm thanh, mục tiêu ngày (không lưu SĐT, email hay thông tin cá nhân).
                  </p>
                </div>
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-xl dark:bg-indigo-950/60">
                  {activeAvatarMeta.icon}
                </span>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200/70 bg-indigo-50/60 px-3.5 py-2.5 text-xs dark:border-indigo-800/60 dark:bg-indigo-950/30">
                <div>
                  <span className="font-bold text-slate-700 dark:text-slate-200">Trình độ CEFR: </span>
                  <span className="font-mono font-extrabold text-indigo-700 dark:text-indigo-300">
                    {activeProfile?.cefr_level || 'Chưa đánh giá trình độ'}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href="#roadmap?tab=placement"
                    className={`rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                  >
                    {activeProfile?.cefr_level ? 'Kiểm tra lại trình độ' : 'Kiểm tra trình độ đầu vào'}
                  </a>
                  <a
                    href="#roadmap"
                    className={`rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                  >
                    Lộ trình học cá nhân hóa
                  </a>
                </div>
              </div>

              {/* Learning Level */}
              <div>
                <label
                  htmlFor="zopa-learner-grade"
                  className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200"
                >
                  Cấp học / Khối lớp
                </label>
                <select
                  id="zopa-learner-grade"
                  value={learnerGrade}
                  onChange={(e) => setLearnerGrade(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                >
                  {GRADE_OPTIONS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </div>

              {/* Avatar Picker */}
              <div className="space-y-1.5">
                <span className="block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Biểu tượng đại diện (Avatar)
                </span>
                <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
                  {AVATAR_PRESETS.map((av) => (
                    <button
                      key={av.id}
                      type="button"
                      onClick={() => setLearnerAvatar(av.id)}
                      className={`flex flex-col items-center gap-1 rounded-xl border px-2 py-2 text-[11px] font-bold transition-colors ${FOCUS_RING} ${
                        learnerAvatar === av.id
                          ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-200'
                          : 'border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      <span className="text-lg">{av.icon}</span>
                      <span className="truncate">{av.label}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Theme & Accent */}
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={onToggleTheme}
                  className={`inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                >
                  {theme === 'dark' ? (
                    <Sun className="h-4 w-4 text-amber-400" />
                  ) : (
                    <Moon className="h-4 w-4 text-indigo-500" />
                  )}
                  <span>Giao diện: {theme === 'dark' ? 'Tối (Dark)' : 'Sáng (Light)'}</span>
                </button>

                <button
                  type="button"
                  onClick={onToggleAccent}
                  className={`inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-4 w-4 text-indigo-500" />
                  <span>Giọng phát âm ưu tiên: {accent}</span>
                </button>
              </div>

              {/* Font Scale */}
              <div className="space-y-1.5">
                <span className="block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Cỡ chữ đọc &amp; giao diện (Font Scale)
                </span>
                <div className="grid grid-cols-3 gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 dark:border-slate-700/80 dark:bg-slate-800/75">
                  {(
                    [
                      { id: 'small', label: 'Nhỏ (15px)' },
                      { id: 'normal', label: 'Chuẩn (16px)' },
                      { id: 'large', label: 'Lớn (18px)' },
                    ] as Array<{ id: FontScale; label: string }>
                  ).map((fs) => {
                    const active = fontScale === fs.id;
                    return (
                      <button
                        key={fs.id}
                        type="button"
                        onClick={() => setFontScale(fs.id)}
                        className={`relative rounded-xl px-3 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                          active
                            ? 'text-indigo-700 dark:text-white'
                            : 'text-slate-700 dark:text-slate-300'
                        }`}
                      >
                        {active && (
                          <LiquidTabPill
                            layoutId="settings-font-liquid-pill"
                            reducedMotion={motionReduced}
                            className="pointer-events-none absolute inset-0 rounded-xl bg-white shadow-sm dark:bg-indigo-600"
                          />
                        )}
                        <span className="relative z-10">{fs.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Age Profile */}
              <div className="space-y-1.5">
                <label
                  htmlFor="zopa-settings-age-profile"
                  className="block text-xs font-bold text-slate-700 dark:text-slate-200"
                >
                  Hồ sơ độ tuổi mặc định
                </label>
                <select
                  id="zopa-settings-age-profile"
                  value={ageProfile}
                  onChange={(e) => setAgeProfile(e.target.value as AgeProfile)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs font-bold dark:border-slate-700 dark:bg-slate-800"
                >
                  {(Object.keys(AGE_PROFILE_META) as AgeProfile[]).map((k) => (
                    <option key={k} value={k}>
                      {AGE_PROFILE_META[k].label} — {AGE_PROFILE_META[k].desc}
                    </option>
                  ))}
                </select>
              </div>

              {/* Motion Mode */}
              <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-700 dark:bg-slate-800/40">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-indigo-500" />
                    <span className="text-xs font-extrabold text-slate-800 dark:text-slate-100">
                      Chế độ Chuyển động (Motion Mode)
                    </span>
                  </div>
                  <span className="rounded-full bg-slate-200 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                    OS prefers-reduced-motion: {osPrefersReduced ? 'reduce' : 'no-preference'} · Hiệu lực: {effectiveReducedMotion ? 'Reduced' : 'Normal'}
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <button
                    type="button"
                    onClick={() => setReducedMotion(false)}
                    className={`rounded-xl border px-3 py-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      !reducedMotion
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-200'
                        : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                    }`}
                  >
                    <div>Đầy đủ (Normal)</div>
                    <div className="mt-0.5 text-[11px] font-normal opacity-80">
                      Hiển thị hiệu ứng chuyển cảnh mượt mà và phản hồi tương tác.
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => setReducedMotion(true)}
                    className={`rounded-xl border px-3 py-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      reducedMotion
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-200'
                        : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                    }`}
                  >
                    <div>Giảm chuyển động (Reduced)</div>
                    <div className="mt-0.5 text-[11px] font-normal opacity-80">
                      Tắt hoạt ảnh chuyển cảnh, cuộn tức thì để đọc tập trung.
                    </div>
                  </button>
                </div>

                <p className="text-[11px] text-slate-500 dark:text-slate-400">
                  Mặc định hệ thống giữ chế độ <strong>Đầy đủ (Normal)</strong>. Tuy nhiên, nếu hệ
                  điều hành đang bật <code>prefers-reduced-motion: reduce</code>, ứng dụng sẽ tự
                  động ghi đè sang <strong>Giảm chuyển động (Reduced)</strong> để bảo vệ thị giác.
                </p>
              </div>

              {/* Reduced Transparency Setting (Liquid Glass Accessibility) */}
              <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-700 dark:bg-slate-800/40">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <ShieldCheck className="h-4 w-4 text-sky-500" />
                    <span className="text-xs font-extrabold text-slate-800 dark:text-slate-100">
                      Giảm độ trong suốt (Reduced Transparency)
                    </span>
                  </div>
                  <span className="rounded-full bg-slate-200 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                    {effectiveReducedTransparency ? 'Opaque High-Contrast' : 'Liquid Glass'}
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <button
                    type="button"
                    data-testid="reduced-transparency-off"
                    onClick={() => setReducedTransparency(false)}
                    className={`rounded-xl border px-3 py-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      !reducedTransparency
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-200'
                        : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                    }`}
                  >
                    <div>Liquid Glass (Mặc định)</div>
                    <div className="mt-0.5 text-[11px] font-normal opacity-80">
                      Hiệu ứng kính mờ phân tầng với độ tương phản WCAG AA.
                    </div>
                  </button>

                  <button
                    type="button"
                    data-testid="reduced-transparency-toggle"
                    onClick={() => setReducedTransparency(true)}
                    className={`rounded-xl border px-3 py-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      reducedTransparency
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-200'
                        : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                    }`}
                  >
                    <div>Bật Giảm độ trong suốt</div>
                    <div className="mt-0.5 text-[11px] font-normal opacity-80">
                      Chuyển bề mặt kính sang nền đặc tương phản cao, tắt blur GPU.
                    </div>
                  </button>
                </div>
              </div>

              {/* Daily Goal, Language, Privacy & Notifications */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div>
                  <label
                    htmlFor="zopa-daily-goal"
                    className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-200"
                  >
                    <Target className="h-3.5 w-3.5 text-emerald-500" />
                    <span>Mục tiêu ngày</span>
                  </label>
                  <select
                    id="zopa-daily-goal"
                    value={dailyGoal}
                    onChange={(e) => setDailyGoal(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    {DAILY_GOAL_OPTIONS.map((m) => (
                      <option key={m} value={m}>
                        {m} phút / ngày
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="zopa-ui-language"
                    className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-200"
                  >
                    <Globe className="h-3.5 w-3.5 text-sky-500" />
                    <span>Ngôn ngữ hướng dẫn</span>
                  </label>
                  <select
                    id="zopa-ui-language"
                    value={uiLanguage}
                    onChange={(e) => setUiLanguage(e.target.value as 'vi' | 'en')}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="vi">Tiếng Việt</option>
                    <option value="en">Song ngữ (EN / VI)</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="zopa-privacy-mode"
                    className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-200"
                  >
                    <Lock className="h-3.5 w-3.5 text-amber-500" />
                    <span>Quyền riêng tư</span>
                  </label>
                  <select
                    id="zopa-privacy-mode"
                    value={privacyMode}
                    onChange={(e) =>
                      setPrivacyMode(
                        e.target.value as 'public_leaderboard' | 'private_study'
                      )
                    }
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="public_leaderboard">Hiện tên trên bảng xếp hạng</option>
                    <option value="private_study">Học riêng tư (Ẩn bảng xếp hạng)</option>
                  </select>
                </div>
              </div>

              <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                <div className="flex items-center gap-2">
                  <Bell className="h-4 w-4 text-indigo-500" />
                  <div>
                    <div className="font-bold text-slate-800 dark:text-slate-100">
                      Nhắc nhở ôn tập SRS &amp; Chuỗi ngày học
                    </div>
                    <div className="text-slate-500 dark:text-slate-400">
                      Thông báo nhẹ khi có thẻ đến hạn ôn tập trong ngày.
                    </div>
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={notificationsEnabled}
                  onChange={(e) => setNotificationsEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
              </label>

              {prefsError && (
                <p className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                  {prefsError}
                </p>
              )}

              <button
                type="submit"
                disabled={prefsBusy}
                className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
              >
                {prefsBusy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : prefsSaved ? (
                  <Check className="h-3.5 w-3.5 text-emerald-300" />
                ) : null}
                <span>{prefsSaved ? 'Đã lưu tùy chọn người học' : 'Lưu tùy chọn cá nhân'}</span>
              </button>
            </form>

            {/* Account Box + Zopa Companion Settings */}
            <div className="space-y-6 lg:col-span-5">
              <div className="zopa-card p-5 sm:p-6">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-indigo-500" />
                  <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                    {user && !user.is_guest && authState !== 'SIGNED_OUT' && authState !== 'GUEST'
                      ? 'Tài khoản đã đồng bộ'
                      : authState === 'GUEST' || user?.is_guest
                        ? 'Khách — Chưa đăng nhập'
                        : 'Đăng nhập & Đồng bộ'}
                  </h2>
                </div>
                {user && !user.is_guest && authState !== 'SIGNED_OUT' && authState !== 'GUEST' && (
                  <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                    Đang đồng bộ
                  </span>
                )}
              </div>

              {accountStatusMsg && (
                <p className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/80 px-3 py-2 text-xs font-semibold text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200">
                  {accountStatusMsg}
                </p>
              )}

              {user && !user.is_guest && authState !== 'SIGNED_OUT' && authState !== 'GUEST' ? (
                <div className="mt-4 space-y-4">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 dark:border-emerald-900 dark:bg-emerald-950/30">
                    <p className="text-sm font-extrabold text-slate-900 dark:text-white">
                      Tài khoản học viên ẩn danh
                    </p>
                    <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                      {user.role === 'admin' ? 'Quản trị viên' : user.role === 'teacher' ? 'Giáo viên' : 'Học viên'} ·{' '}
                      <span className="font-bold uppercase">{user.plan || 'free'}</span> · Không lưu SĐT / Email / thông tin cá nhân
                    </p>
                    <p className="mt-2 font-mono text-xs text-emerald-700 dark:text-emerald-300">
                      {user.xp ?? 0} XP · Chuỗi {user.streak_days ?? 1} ngày ·{' '}
                      {user.cefr_level ? `CEFR ${user.cefr_level}` : 'Chưa đánh giá trình độ'}
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setAccountActionMode((m) => (m === 'change_password' ? 'none' : 'change_password'))
                      }
                      className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                    >
                      <KeyRound className="h-3.5 w-3.5 text-indigo-500" />
                      <span>Đổi mật khẩu</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setAccountActionMode((m) => (m === 'switch' ? 'none' : 'switch'))
                      }
                      className={`inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200 ${FOCUS_RING}`}
                    >
                      <LogIn className="h-3.5 w-3.5" />
                      <span>Chuyển tài khoản</span>
                    </button>
                    <button
                      type="button"
                      data-testid="profile-logout-btn"
                      onClick={() => void handleLogout()}
                      className={`inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300 ${FOCUS_RING}`}
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      <span>Đăng xuất</span>
                    </button>
                    {user.role !== 'admin' && (
                      <button
                        type="button"
                        data-testid="profile-delete-account-btn"
                        onClick={() => setDeleteConfirmOpen((v) => !v)}
                        className={`inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-white px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-50 dark:border-rose-800 dark:bg-slate-900 dark:text-rose-300 ${FOCUS_RING}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        <span>Xóa vĩnh viễn tài khoản &amp; dữ liệu</span>
                      </button>
                    )}
                  </div>

                  {/* Portable Zero-PII Backup & Restore */}
                  <div className="rounded-2xl border border-emerald-200/80 bg-emerald-50/60 p-3.5 text-xs dark:border-emerald-800/60 dark:bg-emerald-950/35">
                    <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <p className="font-extrabold text-emerald-900 dark:text-emerald-200">
                          Sao lưu &amp; Khôi phục tiến độ ẩn danh (Zero-PII)
                        </p>
                        <p className="mt-0.5 text-[11px] text-emerald-800/85 dark:text-emerald-300/85">
                          Xuất hoặc nạp lại thẻ SRS, ghi chú và chủ điểm ôn — tệp JSON không chứa SĐT, Email hay thông tin định danh cá nhân.
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              const data = await apiGet<Record<string, unknown>>('/api/user/export-anonymous-progress');
                              const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
                              const url = URL.createObjectURL(blob);
                              const a = document.createElement('a');
                              a.href = url;
                              a.download = 'zopalish-progress-anonymous.json';
                              a.click();
                              URL.revokeObjectURL(url);
                              setAccountStatusMsg('Đã tải xuống bản sao lưu tiến độ ẩn danh (Zero-PII).');
                            } catch (err) {
                              setAccountStatusMsg(err instanceof Error ? err.message : 'Không thể xuất sao lưu.');
                            }
                          }}
                          className={`inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-500 ${FOCUS_RING}`}
                        >
                          <Download className="h-3.5 w-3.5" />
                          <span>Xuất sao lưu (.json)</span>
                        </button>
                        <label
                          className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-emerald-300 bg-white px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-700 dark:bg-slate-900 dark:text-emerald-200 ${FOCUS_RING}`}
                        >
                          <Upload className="h-3.5 w-3.5" />
                          <span>Khôi phục từ file</span>
                          <input
                            type="file"
                            accept="application/json,.json"
                            className="hidden"
                            onChange={async (ev) => {
                              const f = ev.target.files?.[0];
                              ev.currentTarget.value = '';
                              if (!f) return;
                              try {
                                const parsed = JSON.parse(await f.text()) as Record<string, unknown>;
                                const res = await apiPost<{
                                  imported?: { srs_cards?: number; notes?: number; weak_topics?: number };
                                }>('/api/user/import-anonymous-progress', parsed);
                                const imp = res?.imported || {};
                                setAccountStatusMsg(
                                  `Đã khôi phục ẩn danh: ${imp.srs_cards || 0} thẻ SRS, ${imp.notes || 0} ghi chú, ${imp.weak_topics || 0} mục điểm yếu.`
                                );
                                onAuthChanged();
                              } catch (err) {
                                setAccountStatusMsg(err instanceof Error ? err.message : 'Tệp sao lưu không hợp lệ.');
                              }
                            }}
                          />
                        </label>
                      </div>
                    </div>
                  </div>

                  {deleteConfirmOpen && user.role !== 'admin' && (
                    <div className="rounded-xl border border-rose-300 bg-rose-50/90 p-3.5 text-xs dark:border-rose-800 dark:bg-rose-950/50">
                      <p className="font-bold text-rose-800 dark:text-rose-200">
                        Xác nhận xóa vĩnh viễn tài khoản, tiến độ SRS, ghi chú và lịch sử bài làm? Hành động này không thể hoàn tác.
                      </p>
                      <div className="mt-2.5 flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={deleteBusy}
                          onClick={() => void handleDeleteOwnAccount()}
                          className={`inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 font-bold text-white hover:bg-rose-700 disabled:opacity-60 ${FOCUS_RING}`}
                        >
                          {deleteBusy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                          <span>Tôi hiểu, xóa vĩnh viễn ngay</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteConfirmOpen(false)}
                          className={`rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                        >
                          Hủy
                        </button>
                      </div>
                    </div>
                  )}

                  {accountActionMode !== 'none' && (
                    <div className="rounded-2xl border border-slate-200/80 bg-white/75 p-4 dark:border-slate-700/80 dark:bg-slate-900/60">
                      <AuthPanel
                        compact
                        initialMode={accountActionMode === 'change_password' ? 'change_password' : 'login'}
                        googleOAuthEnabled={googleOAuthEnabled}
                        hasActiveUser
                        isGuest={false}
                        onAuthSuccess={(payload) => {
                          setAccountActionMode('none');
                          setAccountStatusMsg(payload.message || 'Cập nhật phiên đăng nhập thành công!');
                          if (onAuthSuccess) onAuthSuccess(payload);
                          else onAuthChanged();
                        }}
                        onContinueAsGuest={() => {
                          setAccountActionMode('none');
                          if (onEnterGuest) void onEnterGuest();
                          else onAuthChanged();
                        }}
                      />
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-4 space-y-4">
                  {(authState === 'GUEST' || user?.is_guest) && (
                    <div className="rounded-xl border border-amber-200/80 bg-amber-50/75 p-3.5 text-xs dark:border-amber-700/60 dark:bg-amber-950/40">
                      <p className="font-extrabold text-amber-900 dark:text-amber-200">
                        Bạn đang dùng chế độ Khách — Chưa đăng nhập
                      </p>
                      <p className="mt-1 text-amber-800/90 dark:text-amber-300/90">
                        Chế độ này không đồng bộ đa thiết bị. Đăng nhập hoặc tạo tài khoản bên dưới để lưu vĩnh viễn lộ trình, SRS và ghi chú.
                      </p>
                    </div>
                  )}

                  <AuthPanel
                    compact
                    initialMode="login"
                    googleOAuthEnabled={googleOAuthEnabled}
                    hasActiveUser={Boolean(user)}
                    isGuest={Boolean(authState === 'GUEST' || user?.is_guest)}
                    onAuthSuccess={(payload) => {
                      setAccountStatusMsg(payload.message || 'Đăng nhập thành công!');
                      if (onAuthSuccess) onAuthSuccess(payload);
                      else onAuthChanged();
                    }}
                    onContinueAsGuest={() => {
                      if (onEnterGuest) void onEnterGuest();
                      else onAuthChanged();
                    }}
                  />
                </div>
              )}
              </div>

              {/* Trợ lý Sao La ZOLA Settings */}
              <div className="zopa-card space-y-4 p-5 sm:p-6">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Waves className="h-5 w-5 text-emerald-500" />
                    <div>
                      <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                        Trợ lý Sao La ZOLA
                      </h2>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400">
                        Tùy chỉnh hiển thị, chuyển động, âm thanh và gợi ý của bạn đồng hành ZOLA.
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      window.location.hash = '#companion';
                    }}
                    className={`rounded-xl bg-teal-50 px-3 py-1.5 text-[11px] font-bold text-teal-700 hover:bg-teal-100 dark:bg-teal-950/60 dark:text-teal-300 ${FOCUS_RING}`}
                  >
                    Mở phòng Zopa
                  </button>
                </div>

                <div className="space-y-2.5">
                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        1. Hiển thị Zopa trên màn hình học
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Zopa luôn tự động ẩn khi bạn làm bài Thi thật (Strict Exam).
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="visible"
                      checked={zopaSettings.visible}
                      onChange={(e) =>
                        handleUpdateZopaSetting({
                          visible: e.target.checked,
                          enabled: e.target.checked,
                        })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>

                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        2. Âm thanh &amp; Giọng đọc cổ vũ Zopa
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Bật tiếng chạm bóng nước, chuông cổ vũ và giọng đọc nhẹ nhàng.
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="soundEnabled"
                      checked={zopaSettings.soundEnabled}
                      onChange={(e) =>
                        handleUpdateZopaSetting({ soundEnabled: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>

                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        3. Bóng nước tương tác nổi
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Hiện bóng nước quanh Zopa để chạm vỡ nhận XP; tắt sẽ ẩn ngay.
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="bubblesEnabled"
                      checked={zopaSettings.bubblesEnabled}
                      onChange={(e) =>
                        handleUpdateZopaSetting({ bubblesEnabled: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>

                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        4. Gợi ý học tập theo ngữ cảnh
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Hiển thị mẹo học theo từng phân hệ khi chạm vào Zopa.
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="suggestionsEnabled"
                      checked={zopaSettings.suggestionsEnabled}
                      onChange={(e) =>
                        handleUpdateZopaSetting({ suggestionsEnabled: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>

                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        5. Cho phép kéo thả vị trí Zopa
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Tắt để cố định Zopa tại chỗ và chỉ tương tác bằng cách nhấn.
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="draggingEnabled"
                      checked={zopaSettings.draggingEnabled}
                      onChange={(e) =>
                        handleUpdateZopaSetting({ draggingEnabled: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>

                  <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        6. Giảm chuyển động Zopa
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Giữ Zopa đứng yên dịu mắt khi đọc văn bản dài.
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      data-zopa-setting="reducedMotion"
                      checked={zopaSettings.reducedMotion}
                      onChange={(e) =>
                        handleUpdateZopaSetting({ reducedMotion: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                  </label>
                </div>

                <div className="space-y-1.5">
                  <span className="block text-xs font-bold text-slate-700 dark:text-slate-200">
                    7. Cường độ hoạt động Zopa
                  </span>
                  <div
                    className="grid grid-cols-3 gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 dark:border-slate-700/80 dark:bg-slate-800/75"
                    data-zopa-setting="intensity"
                  >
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
                      const isActive = opt.activeMatch.includes(zopaSettings.intensity);
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => handleUpdateZopaSetting({ intensity: opt.id })}
                          className={`relative rounded-xl px-3 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                            isActive
                              ? 'text-white'
                              : 'text-slate-700 dark:text-slate-300'
                          }`}
                        >
                          {isActive && (
                            <LiquidTabPill
                              layoutId="settings-zopa-intensity-liquid-pill"
                              reducedMotion={motionReduced}
                              className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                            />
                          )}
                          <span className="relative z-10">{opt.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {(zopaSaving || zopaSavedMsg) && (
                  <p className="text-[11px] font-semibold text-teal-600 dark:text-teal-300">
                    {zopaSaving ? 'Đang lưu cài đặt Zopa...' : zopaSavedMsg}
                  </p>
                )}
              </div>

              {/* Bộ nhớ và tối ưu tự động (Learner-safe browser storage care) */}
              <div
                className="zopa-card space-y-4 p-5 sm:p-6"
                data-section="learner-storage-care"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <HardDrive className="h-5 w-5 text-indigo-500" />
                    <div>
                      <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                        Bộ nhớ và tối ưu tự động
                      </h2>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400">
                        Bộ nhớ và dọn dẹp dữ liệu
                      </p>
                    </div>
                  </div>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                    {storagePolicy.autoEnabled ? 'Tự động: Bật' : 'Tự động: Tắt'}
                  </span>
                </div>

                {/* Live Policy + Browser Estimate */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-slate-50/75 p-3 text-xs dark:border-slate-700 dark:bg-slate-800/50">
                    <div className="font-bold text-slate-700 dark:text-slate-200">
                      Dung lượng ước tính từ trình duyệt
                    </div>
                    <div className="mt-1 font-mono text-sm font-extrabold text-indigo-600 dark:text-sky-400">
                      {storageReport?.browserEstimate.supported &&
                      storageReport.browserEstimate.usageMb !== null
                        ? `${storageReport.browserEstimate.usageMb} MB / ${storageReport.browserEstimate.quotaMb ?? '—'} MB`
                        : 'Không hỗ trợ đọc ước tính'}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                      {storageReport?.browserEstimate.labelVi ||
                        'Số liệu ước tính từ trình duyệt (navigator.storage.estimate)'}
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-slate-50/75 p-3 text-xs dark:border-slate-700 dark:bg-slate-800/50">
                    <div className="font-bold text-slate-700 dark:text-slate-200">
                      Lần dọn dẹp gần nhất
                    </div>
                    <div className="mt-1 font-mono text-sm font-extrabold text-emerald-600 dark:text-emerald-400">
                      {(storageMeta.lastRecoveredBytes / (1024 * 1024)).toFixed(3)} MB đã thu hồi
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                      {storageMeta.lastCleanupAt
                        ? `Lúc ${new Date(storageMeta.lastCleanupAt).toLocaleString('vi-VN')} · Tổng ${(storageMeta.totalRecoveredBytes / (1024 * 1024)).toFixed(2)} MB`
                        : 'Chưa chạy dọn dẹp thủ công · Chế độ tự động an toàn đang hoạt động'}
                    </div>
                  </div>
                </div>

                {/* Live Connection Status & Pending Sync Queue */}
                <div
                  className="rounded-xl border border-sky-200/80 bg-sky-50/60 p-3.5 text-xs space-y-2.5 dark:border-sky-900/70 dark:bg-sky-950/30"
                  data-section="learner-sync-queue"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {connectivity.status === 'offline' ||
                      connectivity.status === 'backend_unavailable' ? (
                        <WifiOff className="h-4 w-4 text-rose-500" />
                      ) : (
                        <Wifi className="h-4 w-4 text-emerald-500" />
                      )}
                      <span className="font-extrabold text-slate-800 dark:text-slate-100">
                        Trạng thái kết nối &amp; Hàng đợi đồng bộ
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold ${getConnectionBadge(connectivity.status).cls}`}
                    >
                      {getConnectionBadge(connectivity.status).label}
                      {connectivity.latencyMs !== null ? ` · ${connectivity.latencyMs}ms` : ''}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-[11px] text-slate-600 dark:text-slate-300">
                      Mục đang chờ đồng bộ:{' '}
                      <span className="font-mono font-extrabold text-indigo-600 dark:text-sky-400">
                        {pendingSyncCount}
                      </span>
                      {lastSyncResult && (
                        <span className="ml-2 text-[10px] text-slate-500 dark:text-slate-400">
                          (Gần nhất: +{lastSyncResult.applied_count}, xung đột bảo toàn{' '}
                          {lastSyncResult.conflict_preserved_count})
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void probeConnectivity()}
                        className={`inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 ${FOCUS_RING}`}
                      >
                        <RefreshCw className="h-3 w-3" />
                        <span>Kiểm tra</span>
                      </button>
                      <button
                        type="button"
                        disabled={syncingNow}
                        onClick={() => void handleSyncNow()}
                        className={`inline-flex items-center gap-1 rounded-lg bg-sky-600 px-3 py-1 text-[11px] font-bold text-white hover:bg-sky-700 disabled:opacity-60 ${FOCUS_RING}`}
                      >
                        {syncingNow ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Cloud className="h-3 w-3" />
                        )}
                        <span>Đồng bộ ngay</span>
                      </button>
                    </div>
                  </div>
                  {syncMsg && (
                    <p className="text-[11px] font-semibold text-sky-700 dark:text-sky-300">
                      {syncMsg}
                    </p>
                  )}
                </div>

                {/* Gói học ngoại tuyến (Offline Packs) */}
                <div
                  className="rounded-xl border border-indigo-200/80 bg-indigo-50/40 p-3.5 text-xs space-y-3 dark:border-indigo-900/70 dark:bg-indigo-950/25"
                  data-section="learner-offline-packs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Download className="h-4 w-4 text-indigo-600 dark:text-sky-400" />
                      <div>
                        <div className="font-extrabold text-slate-900 dark:text-white">
                          Gói học ngoại tuyến (Offline Packs)
                        </div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400">
                          Tự động kiểm tra mã băm SHA-256 &amp; bảo vệ trong{' '}
                          <code>USER_OFFLINE_DOWNLOADS</code>.
                        </div>
                      </div>
                    </div>
                    <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300">
                      Đã tải: {downloadedPacks.length} gói
                    </span>
                  </div>

                  <p className="rounded-lg border border-amber-200 bg-amber-50/80 px-2.5 py-1.5 text-[11px] text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
                    Lưu ý trung thực: Video YouTube nhúng và luồng phát trực tuyến chỉ hoạt động khi có Internet (không tải ngoại tuyến).
                  </p>

                  {offlinePacksLoading ? (
                    <div className="flex items-center gap-2 py-2 text-[11px] text-slate-500">
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                      <span>Đang tải danh sách gói học ngoại tuyến...</span>
                    </div>
                  ) : offlinePacksUnavailable ? (
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      Máy chủ đang ngoại tuyến — các gói bạn đã tải bên dưới vẫn sẵn sàng sử dụng cục bộ.
                    </p>
                  ) : offlinePacks.length === 0 ? (
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      Chưa có gói học ngoại tuyến nào được xuất bản trên máy chủ.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {offlinePacks.map((pack) => {
                        const saved = downloadedPacks.find((d) => d.pack_id === pack.pack_id);
                        const isBusy = downloadingPackId === pack.pack_id;
                        return (
                          <div
                            key={pack.pack_id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2.5 dark:border-slate-700 dark:bg-slate-900/80"
                          >
                            <div className="min-w-0 flex-1 space-y-0.5">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span className="font-bold text-slate-900 dark:text-white">
                                  {pack.title_vi || pack.title}
                                </span>
                                {(pack.cefr || pack.cefr_level) && (
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                    {pack.cefr || pack.cefr_level}
                                  </span>
                                )}
                                {saved?.verified_sha256 && (
                                  <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                                    SHA-256 ✓
                                  </span>
                                )}
                              </div>
                              <div className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                                Dung lượng: {formatByteLabel(pack.size_bytes)}
                                {pack.item_count ? ` · ${pack.item_count} mục` : ''}
                                {pack.sha256 ? ` · sha256:${pack.sha256.slice(0, 12)}…` : ''}
                              </div>
                              {(pack.online_only_notice_vi || pack.online_only_note) && (
                                <div className="text-[10px] text-amber-700 dark:text-amber-300">
                                  {pack.online_only_notice_vi || pack.online_only_note}
                                </div>
                              )}
                            </div>

                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleDownloadOfflinePack(pack)}
                                className={`inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
                              >
                                {isBusy ? (
                                  <Loader2 className="h-3 w-3 animate-spin" />
                                ) : (
                                  <Download className="h-3 w-3" />
                                )}
                                <span>{saved ? 'Tải lại' : 'Tải ngoại tuyến'}</span>
                              </button>
                              {saved && (
                                <button
                                  type="button"
                                  onClick={() => void handleRemoveOfflinePack(pack.pack_id)}
                                  className={`rounded-lg border border-rose-200 px-2 py-1.5 text-[11px] font-bold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-300 ${FOCUS_RING}`}
                                >
                                  Gỡ
                                </button>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {downloadedPacks.length > 0 && offlinePacksUnavailable && (
                    <div className="space-y-1.5 pt-1">
                      {downloadedPacks.map((rec) => (
                        <div
                          key={rec.pack_id}
                          className="flex items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-white px-2.5 py-1.5 text-[11px] dark:border-emerald-900 dark:bg-slate-900"
                        >
                          <span className="font-bold text-slate-800 dark:text-slate-100">
                            {rec.title} ({formatByteLabel(rec.size_bytes)}) · SHA-256 ✓
                          </span>
                          <button
                            type="button"
                            onClick={() => void handleRemoveOfflinePack(rec.pack_id)}
                            className="text-[10px] font-bold text-rose-600 dark:text-rose-400"
                          >
                            Gỡ
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {offlinePackMsg && (
                    <p className="text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">
                      {offlinePackMsg}
                    </p>
                  )}
                </div>

                {/* Auto-care policy controls */}
                <div className="space-y-2.5 rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-800/40">
                  <label className="flex cursor-pointer items-center justify-between gap-2">
                    <div>
                      <div className="font-bold text-slate-800 dark:text-slate-100">
                        Tự động tối ưu khi nhàn rỗi &amp; sau đồng bộ
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Ngưỡng thích ứng {storagePolicy.browserCapMb} MB · TTL tệp tạm {storagePolicy.tempTtlHours}h · LRU media {storagePolicy.mediaLruDays} ngày
                      </div>
                    </div>
                    <input
                      type="checkbox"
                      checked={storagePolicy.autoEnabled}
                      onChange={(e) =>
                        handleUpdateStoragePolicy({ autoEnabled: e.target.checked })
                      }
                      className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                  </label>

                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <label className="block">
                      <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300">
                        Ngưỡng cache (150–300 MB)
                      </span>
                      <select
                        value={storagePolicy.browserCapMb}
                        onChange={(e) =>
                          handleUpdateStoragePolicy({
                            browserCapMb: Number(e.target.value),
                          })
                        }
                        className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
                      >
                        <option value={150}>150 MB (Tiết kiệm)</option>
                        <option value={200}>200 MB (Cân bằng)</option>
                        <option value={250}>250 MB (Thoải mái)</option>
                        <option value={300}>300 MB (Tối đa)</option>
                      </select>
                    </label>
                    <label className="block">
                      <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300">
                        Hạn LRU Media (7–30 ngày)
                      </span>
                      <select
                        value={storagePolicy.mediaLruDays}
                        onChange={(e) =>
                          handleUpdateStoragePolicy({
                            mediaLruDays: Number(e.target.value),
                          })
                        }
                        className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
                      >
                        <option value={7}>7 ngày</option>
                        <option value={14}>14 ngày (Mặc định)</option>
                        <option value={21}>21 ngày</option>
                        <option value={30}>30 ngày</option>
                      </select>
                    </label>
                  </div>
                </div>

                {/* Selective Disposable Category Checkboxes */}
                <div className="space-y-2">
                  <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">
                    Chọn nhóm bộ nhớ đệm an toàn có thể dọn
                  </div>
                  <div className="space-y-1.5">
                    {DISPOSABLE_CATEGORIES.map((catId) => {
                      const meta = STORAGE_CATEGORIES[catId];
                      const summary = storageReport?.categories.find(
                        (c) => c.category === catId
                      );
                      const checked = storagePolicy.selectedCategories.includes(catId);
                      return (
                        <label
                          key={catId}
                          className="flex cursor-pointer items-start justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800/60"
                        >
                          <div className="flex items-start gap-2.5">
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => handleToggleStorageCategory(catId)}
                              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                            />
                            <div>
                              <div className="font-bold text-slate-800 dark:text-slate-100">
                                {meta.labelVi}
                              </div>
                              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                                {meta.descriptionVi}
                              </div>
                            </div>
                          </div>
                          <span className="shrink-0 font-mono text-[11px] font-bold text-slate-600 dark:text-slate-300">
                            {summary
                              ? `${summary.itemCount} mục · ${(summary.estimatedBytes / 1024).toFixed(1)} KB`
                              : '—'}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                </div>

                {/* Guaranteed Protected Data List */}
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
                  <div className="flex items-center gap-1.5 font-extrabold text-emerald-800 dark:text-emerald-300">
                    <ShieldCheck className="h-4 w-4" />
                    <span>Dữ liệu được bảo vệ tuyệt đối (Không bao giờ xóa)</span>
                  </div>
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-[11px] text-emerald-800/90 dark:text-emerald-200/90">
                    <li>Tài khoản, phiên đăng nhập, ghi chú cá nhân và thẻ từ vựng SRS</li>
                    <li>Kết quả xếp lớp CEFR, bài thi thử và bản nháp đang làm</li>
                    <li>Hàng đợi chờ đồng bộ ngoại tuyến (<code>zopa_pending_sync_*</code>)</li>
                    <li>Tiến trình linh vật ZOLA, gói tải ngoại tuyến và media bạn tự lưu</li>
                  </ul>
                </div>

                {/* Action buttons */}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={storageBusy}
                    onClick={() => void handleAnalyzeStorage()}
                    className={`inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-60 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200 ${FOCUS_RING}`}
                  >
                    {storageBusy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <RefreshCw className="h-3.5 w-3.5" />
                    )}
                    <span>Phân tích bộ nhớ</span>
                  </button>

                  <button
                    type="button"
                    disabled={storageBusy || storagePolicy.selectedCategories.length === 0}
                    onClick={() => void handleRunSafeStorageCleanup()}
                    className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Dọn dẹp an toàn</span>
                  </button>
                </div>

                {storageMsg && (
                  <p className="rounded-xl border border-indigo-200 bg-indigo-50/70 px-3 py-2 text-xs font-semibold text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
                    {storageMsg}
                  </p>
                )}

                {/* Dry-run preview panel */}
                {storageShowPreview && storageReport && (
                  <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-3.5 text-xs dark:border-slate-700 dark:bg-slate-900">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-extrabold text-slate-900 dark:text-white">
                        Xem trước kết quả phân tích (Dry-Run)
                      </span>
                      <button
                        type="button"
                        onClick={() => setStorageShowPreview(false)}
                        className="text-[11px] font-bold text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
                      >
                        Đóng
                      </button>
                    </div>
                    {storageReport.disposableCandidates.length === 0 ? (
                      <p className="text-[11px] text-slate-500 dark:text-slate-400">
                        Bộ nhớ đang rất sạch — chưa có cache hoặc tệp tạm hết hạn cần dọn.
                      </p>
                    ) : (
                      <div className="max-h-40 space-y-1 overflow-y-auto">
                        {storageReport.disposableCandidates.map((cand) => (
                          <div
                            key={cand.id}
                            className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 font-mono text-[11px] dark:bg-slate-800"
                          >
                            <span className="truncate">{cand.name}</span>
                            <span className="shrink-0 text-slate-500">
                              {(cand.estimatedBytes / 1024).toFixed(1)} KB
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="grid grid-cols-1 gap-1 pt-1 text-[11px] text-slate-600 dark:text-slate-300">
                      {storageReport.categories.map((cat) => (
                        <div key={cat.category} className="flex items-center justify-between">
                          <span>
                            {cat.meta.labelVi}{' '}
                            <span className="font-mono text-[10px] opacity-70">
                              ({cat.meta.disposition})
                            </span>
                          </span>
                          <span className="font-mono">
                            {cat.itemCount} mục · {(cat.estimatedBytes / 1024).toFixed(1)} KB
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* V25.2 ZopaUpdate Automatic Live OTA Section (Phiên bản ứng dụng) */}
                <div
                  data-testid="settings-ota-section"
                  className="mt-4 space-y-3 rounded-2xl border border-indigo-200/80 bg-indigo-50/50 p-4 dark:border-indigo-800/60 dark:bg-indigo-950/35"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h4 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        Phiên bản ứng dụng &amp; ZopaUpdate OTA
                      </h4>
                      <p className="text-[11px] text-slate-600 dark:text-slate-300">
                        Tự động tải giao diện Liquid Glass, bài học &amp; đề thi mới ở chế độ nền — không cần tải lại APK thủ công.
                      </p>
                    </div>
                    <GlassButton
                      variant="primary"
                      size="sm"
                      disabled={otaSnap.status === 'checking' || otaSnap.status === 'downloading'}
                      onClick={() => void checkForOtaUpdate(true)}
                      data-testid="ota-check-now-btn"
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${otaSnap.status === 'checking' ? 'animate-spin' : ''}`} />
                      <span>Kiểm tra cập nhật</span>
                    </GlassButton>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Native app version</span>
                      <span className="font-mono font-extrabold text-slate-900 dark:text-white">
                        {otaSnap.nativeVersion} (#{otaSnap.nativeVersionCode})
                      </span>
                    </div>
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Web bundle version</span>
                      <span className="block truncate font-mono font-extrabold text-indigo-700 dark:text-sky-300">
                        {otaSnap.webBundleVersion}
                      </span>
                    </div>
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Production version</span>
                      <span className="block truncate font-mono font-extrabold text-emerald-700 dark:text-emerald-300">
                        {otaSnap.productionVersion}
                      </span>
                    </div>
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Last successful update</span>
                      <span className="block truncate font-semibold text-slate-800 dark:text-slate-200">
                        {otaSnap.lastSuccessfulUpdate}
                      </span>
                    </div>
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Update status</span>
                      <span className="font-mono font-bold uppercase text-indigo-700 dark:text-sky-300">
                        {otaSnap.status}
                      </span>
                    </div>
                    <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/75">
                      <span className="block text-[10px] font-bold text-slate-500">Update channel</span>
                      <span className="font-mono font-bold text-slate-800 dark:text-slate-200">
                        {otaSnap.channel}
                      </span>
                    </div>
                  </div>

                  <p className="text-[11px] font-semibold text-slate-700 dark:text-slate-200">
                    {otaSnap.detailMessage}
                  </p>

                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <div className="flex items-center justify-between gap-2 rounded-xl bg-white/80 px-3 py-2 dark:bg-slate-900/75">
                      <div>
                        <span className="block text-xs font-bold text-slate-900 dark:text-white">Automatic update</span>
                        <span className="text-[10px] text-slate-500">Tự động cập nhật khi có bản mới</span>
                      </div>
                      <GlassSwitch
                        checked={otaSnap.autoUpdate}
                        ariaLabel="Bật cập nhật tự động"
                        onChange={(next) => updateOtaPreferences({ autoUpdate: next })}
                      />
                    </div>
                    <div className="flex items-center justify-between gap-2 rounded-xl bg-white/80 px-3 py-2 dark:bg-slate-900/75">
                      <div>
                        <span className="block text-xs font-bold text-slate-900 dark:text-white">Wi-Fi-only large updates</span>
                        <span className="text-[10px] text-slate-500">Chỉ tải gói lớn (&gt;5MB) qua Wi-Fi</span>
                      </div>
                      <GlassSwitch
                        checked={otaSnap.wifiOnlyLarge}
                        ariaLabel="Chỉ tải gói lớn qua Wi-Fi"
                        onChange={(next) => updateOtaPreferences({ wifiOnlyLarge: next })}
                      />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
