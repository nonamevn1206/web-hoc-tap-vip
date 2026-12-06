import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  Clock,
  Heart,
  History,
  Layers,
  Loader2,
  Sliders,
  Sparkles,
  Target,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { PlacementTestStudio } from '../components/PlacementTestStudio';
import {
  AnimatedSkillRing,
  AnimatedTabUnderline,
  BoundedConfetti,
  CountUpNumber,
  HoverLift,
  LiquidGlassCard,
  LiquidSegmentedControl,
  MagneticGlassButton,
  ScrollRevealBlock,
  SplitRevealHeading,
} from '../lib/motion';
import type { PersonalizedRoadmapConfig, PlacementRecord, RoadmapDay, UserProfile } from '../types';

interface RoadmapPageProps {
  onNavigate?: (route: any, hashQuery?: string) => void;
  onProfileRefresh?: () => void;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const CEFR_OPTIONS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const;
const GOAL_OPTIONS = [
  { value: 'IELTS', label: 'IELTS Academic / GT' },
  { value: 'TOEIC', label: 'TOEIC L&R / S&W' },
  { value: 'APTIS', label: 'Aptis ESOL' },
  { value: 'CAMBRIDGE', label: 'Cambridge A2 Key / B1' },
  { value: 'THPTQG', label: 'THPT Quốc gia & K12' },
  { value: 'COMMUNICATION', label: 'Giao tiếp & Phát âm' },
] as const;

const SKILL_OPTIONS = [
  { value: 'listening', label: 'Nghe hiểu (Listening)' },
  { value: 'reading', label: 'Đọc hiểu (Reading)' },
  { value: 'writing', label: 'Viết câu & Học thuật' },
  { value: 'speaking', label: 'Nói & Phát âm IPA' },
  { value: 'grammar', label: 'Ngữ pháp cốt lõi' },
  { value: 'vocabulary', label: 'Từ vựng SRS' },
] as const;

const AGE_GROUP_OPTIONS = [
  { value: 'adult', label: 'Đại học / Người đi làm' },
  { value: 'secondary', label: 'THCS & THPT' },
  { value: 'primary', label: 'Tiểu học' },
  { value: 'preschool', label: 'Mầm non (làm quen)' },
] as const;

const PLAN_TEMPLATES = [
  { id: '30', days: 30, label: '30 ngày nền tảng' },
  { id: '40', days: 40, label: '40 ngày tăng tốc' },
  { id: '90', days: 90, label: '90 ngày bứt phá' },
  { id: '180', days: 180, label: '180 ngày dài hạn' },
  { id: 'custom', days: 0, label: 'Tùy chỉnh' },
] as const;

const MINUTE_OPTIONS = [15, 30, 45, 60] as const;

function parseTabFromHash(): 'plan' | 'placement' {
  if (typeof window === 'undefined') return 'plan';
  const raw = (window.location.hash || '').toLowerCase();
  if (raw.startsWith('#placement') || raw.includes('tab=placement')) {
    return 'placement';
  }
  return 'plan';
}

function mapSkillToRoute(day: RoadmapDay): { route: string; hashQuery?: string } | null {
  if (day.target_route) {
    return { route: day.target_route, hashQuery: day.target_query || undefined };
  }
  const s = (day.focus_skill || '').toLowerCase();
  if (!s) return null;
  if (s.includes('vocab') || s.includes('từ vựng')) return { route: 'vocab_grammar', hashQuery: 'tab=srs' };
  if (s.includes('grammar') || s.includes('ngữ pháp')) return { route: 'vocab_grammar', hashQuery: 'tab=grammar' };
  if (s.includes('ipa') || s.includes('pronun') || s.includes('phát âm')) return { route: 'pronunciation' };
  if (s.includes('writ') || s.includes('viết')) return { route: 'writing' };
  if (s.includes('listen') || s.includes('video') || s.includes('nghe')) return { route: 'video' };
  if (s.includes('read') || s.includes('story') || s.includes('đọc')) return { route: 'stories' };
  if (s.includes('ielts')) return { route: 'ielts' };
  if (s.includes('toeic')) return { route: 'toeic' };
  if (s.includes('aptis')) return { route: 'aptis' };
  if (s.includes('cambridge')) return { route: 'cambridge' };
  if (s.includes('speak') || s.includes('nói')) return { route: 'ai_tutor' };
  return null;
}

export const RoadmapPage: React.FC<RoadmapPageProps> = ({ onNavigate, onProfileRefresh }) => {
  const [activeTab, setActiveTab] = useState<'plan' | 'placement'>(() => parseTabFromHash());
  const [days, setDays] = useState<RoadmapDay[]>([]);
  const [completedCount, setCompletedCount] = useState(0);
  const [planConfig, setPlanConfig] = useState<PersonalizedRoadmapConfig | null>(null);
  const [latestPlacement, setLatestPlacement] = useState<PlacementRecord | null>(null);
  const [placementHistory, setPlacementHistory] = useState<PlacementRecord[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [companionName, setCompanionName] = useState('Zopa');
  const [loading, setLoading] = useState(true);
  const [savingPlan, setSavingPlan] = useState(false);
  const [planNotice, setPlanNotice] = useState<string | null>(null);
  const [togglingDay, setTogglingDay] = useState<number | null>(null);
  const [celebratingDay, setCelebratingDay] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [segmentFilter, setSegmentFilter] = useState<number>(0);
  const [cefrMatrix, setCefrMatrix] = useState<{
    bands: Array<{
      cefr: string;
      label: string;
      vocab: number;
      grammar: number;
      pronunciation: number;
      listening: number;
      speaking: number;
      reading: number;
      writing: number;
      flashcards: number;
      games: number;
      assessments: number;
      program_tracks?: string[];
    }>;
    certifications?: Record<string, { practice_sets?: number; official_sets?: number; label?: string }>;
    user_mastery?: Record<string, number>;
  } | null>(null);
  const [adaptivePath, setAdaptivePath] = useState<{
    current_cefr?: string;
    target_next_cefr?: string;
    prerequisites_cleared?: boolean;
    weak_topics?: Array<{ tag?: string; label_vi?: string; miss_count?: number }>;
    srs_count?: number;
    recommended_steps?: Array<{ title: string; reason: string; route: string }>;
  } | null>(null);
  const [selectedMatrixCefr, setSelectedMatrixCefr] = useState<string>('B1');
  const [brilliantAnswer, setBrilliantAnswer] = useState<Record<string, 'a' | 'b' | null>>({});

  // Form controls synchronized to planConfig
  const [draftCefr, setDraftCefr] = useState<string>('A2');
  const [draftGoal, setDraftGoal] = useState<string>('IELTS');
  const [draftMinutes, setDraftMinutes] = useState<number>(30);
  const [draftWeakest, setDraftWeakest] = useState<string>('listening');
  const [draftAgeGroup, setDraftAgeGroup] = useState<string>('adult');
  const [planTemplate, setPlanTemplate] = useState<string>('30');
  const [customPlanDays, setCustomPlanDays] = useState<number>(60);

  const syncFromResponse = useCallback(
    (res: {
      roadmap?: RoadmapDay[];
      completed?: number;
      personalized_config?: PersonalizedRoadmapConfig | null;
      latest_placement?: PlacementRecord | null;
    }) => {
      const nextDays = res.roadmap || [];
      setDays(nextDays);
      setCompletedCount(res.completed || 0);
      if (res.personalized_config) {
        setPlanConfig(res.personalized_config);
        if (res.personalized_config.cefr_level) {
          setDraftCefr(res.personalized_config.cefr_level);
        }
        setDraftGoal(res.personalized_config.target_exam || 'IELTS');
        setDraftMinutes(res.personalized_config.daily_minutes || 30);
        setDraftWeakest(res.personalized_config.weakest_skill || 'listening');
        if (res.personalized_config.age_group) {
          setDraftAgeGroup(res.personalized_config.age_group);
        }
        const pDays = res.personalized_config.plan_days || nextDays.length || 30;
        if ([30, 40, 90, 180].includes(pDays)) {
          setPlanTemplate(String(pDays));
        } else {
          setPlanTemplate('custom');
          setCustomPlanDays(pDays);
        }
      }
      if (res.latest_placement !== undefined) {
        setLatestPlacement(res.latest_placement || null);
      }
    },
    []
  );

  const loadRoadmap = useCallback(() => {
    setLoading(true);
    Promise.all([
      apiGet<{
        roadmap: RoadmapDay[];
        count: number;
        completed: number;
        personalized_config?: PersonalizedRoadmapConfig | null;
        latest_placement?: PlacementRecord | null;
      }>('/api/roadmap/personalized'),
      apiGet<{ user?: UserProfile }>('/api/auth/me').catch(() => ({ user: undefined })),
      apiGet<{ history?: PlacementRecord[]; items?: PlacementRecord[] }>('/api/placement/history').catch(() => ({
        history: [],
      })),
      apiGet<{
        ok?: boolean;
        bands?: Array<{
          cefr: string;
          label: string;
          vocab: number;
          grammar: number;
          pronunciation: number;
          listening: number;
          speaking: number;
          reading: number;
          writing: number;
          flashcards: number;
          games: number;
          assessments: number;
          program_tracks?: string[];
        }>;
        certifications?: Record<string, { practice_sets?: number; official_sets?: number; label?: string }>;
        user_mastery?: Record<string, number>;
      } | null>('/api/v17/cefr/matrix').catch(() => null),
      apiGet<{
        ok?: boolean;
        current_cefr?: string;
        target_next_cefr?: string;
        prerequisites_cleared?: boolean;
        weak_topics?: Array<{ tag?: string; label_vi?: string; miss_count?: number }>;
        srs_count?: number;
        recommended_steps?: Array<{ title: string; reason: string; route: string }>;
      } | null>('/api/v17/cefr/adaptive-path').catch(() => null),
    ])
      .then(([res, meRes, histRes, matrixRes, adaptiveRes]) => {
        syncFromResponse(res);
        if (meRes?.user) setProfile(meRes.user);
        const hList = histRes?.history || (histRes as { items?: PlacementRecord[] })?.items || [];
        setPlacementHistory(Array.isArray(hList) ? hList : []);
        if (matrixRes?.bands) {
          setCefrMatrix({
            bands: matrixRes.bands,
            certifications: matrixRes.certifications,
            user_mastery: matrixRes.user_mastery,
          });
        }
        if (adaptiveRes) {
          setAdaptivePath(adaptiveRes);
          if (adaptiveRes.current_cefr) {
            setSelectedMatrixCefr(adaptiveRes.current_cefr);
          }
        }
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Không thể tải lộ trình.');
      })
      .finally(() => setLoading(false));
  }, [syncFromResponse]);

  useEffect(() => {
    loadRoadmap();
    apiGet<{ companion?: { nickname?: string }; nickname?: string }>('/api/companion/state')
      .then((res) => {
        const nick = res?.companion?.nickname || res?.nickname;
        if (nick) setCompanionName(nick);
      })
      .catch(() => {});

    const onSubnav = () => setActiveTab(parseTabFromHash());
    window.addEventListener('zopa:subnav', onSubnav);
    window.addEventListener('hashchange', onSubnav);
    return () => {
      window.removeEventListener('zopa:subnav', onSubnav);
      window.removeEventListener('hashchange', onSubnav);
    };
  }, [loadRoadmap]);

  const effectivePlanDays = useMemo(() => {
    if (planTemplate === 'custom') {
      return Math.min(180, Math.max(14, Number(customPlanDays) || 30));
    }
    return Number(planTemplate) || 30;
  }, [planTemplate, customPlanDays]);

  const handleSavePersonalizedPlan = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (savingPlan) return;
    setSavingPlan(true);
    setPlanNotice(null);
    setError(null);
    try {
      const res = await apiPost<{
        roadmap: RoadmapDay[];
        completed: number;
        personalized_config?: PersonalizedRoadmapConfig | null;
        latest_placement?: PlacementRecord | null;
      }>('/api/roadmap/personalized', {
        cefr_level: draftCefr,
        target_exam: draftGoal,
        daily_minutes: draftMinutes,
        weakest_skill: draftWeakest,
        age_group: draftAgeGroup,
        plan_days: effectivePlanDays,
      });
      syncFromResponse(res);
      setSegmentFilter(0);
      setPlanNotice(
        `Đã tái cấu trúc lộ trình ${effectivePlanDays} ngày cho mục tiêu ${draftGoal} (${draftCefr}, ${draftMinutes} phút/ngày).`
      );
      onProfileRefresh?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể cập nhật lộ trình cá nhân.');
    } finally {
      setSavingPlan(false);
    }
  };

  const handleToggle = async (dayNumber: number) => {
    if (togglingDay !== null) return;
    setTogglingDay(dayNumber);
    try {
      const res = await apiPost<{ day: RoadmapDay }>(`/api/roadmap/${dayNumber}/toggle`, {});
      const isNowDone = res?.day?.completed === 1;
      setDays((prev) => {
        const next = prev.map((d) =>
          d.day_number === dayNumber ? { ...d, ...res.day } : d
        );
        setCompletedCount(next.filter((d) => d.completed === 1).length);
        return next;
      });
      if (isNowDone) {
        setCelebratingDay(dayNumber);
      }
      onProfileRefresh?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể cập nhật tiến độ.');
    } finally {
      setTogglingDay(null);
    }
  };

  const totalPlanDays = days.length || planConfig?.plan_days || 30;
  const usePhaseGrouping = totalPlanDays > 42;

  const filterSegments = useMemo(() => {
    if (usePhaseGrouping) {
      const phaseCount = Math.ceil(totalPlanDays / 30);
      const list = [{ id: 0, label: `Tất cả ${totalPlanDays} ngày` }];
      for (let p = 1; p <= phaseCount; p += 1) {
        const start = (p - 1) * 30 + 1;
        const end = Math.min(totalPlanDays, p * 30);
        list.push({ id: p, label: `Chặng ${p} (${start}–${end})` });
      }
      return list;
    }
    const weekCount = Math.max(1, Math.ceil(totalPlanDays / 7));
    const list = [{ id: 0, label: `Tất cả ${totalPlanDays} ngày` }];
    for (let w = 1; w <= weekCount; w += 1) {
      list.push({ id: w, label: `Tuần ${w}` });
    }
    return list;
  }, [totalPlanDays, usePhaseGrouping]);

  const filtered = useMemo(
    () =>
      days.filter((d) => {
        if (segmentFilter === 0) return true;
        if (usePhaseGrouping) {
          const phase = Math.ceil(d.day_number / 30);
          return phase === segmentFilter;
        }
        const wk = d.week || Math.ceil(d.day_number / 7);
        return wk === segmentFilter;
      }),
    [days, segmentFilter, usePhaseGrouping]
  );

  const progressPct = days.length > 0 ? Math.round((completedCount / days.length) * 100) : 0;
  const isUnassessed =
    !latestPlacement && !profile?.cefr_level && planConfig?.is_assessed !== true;
  const learningSignals = planConfig?.learning_signals;
  const dueSrs = learningSignals?.srs_due_count ?? 0;
  const masteredSrs = learningSignals?.srs_mastered_count ?? 0;
  const unresolvedWritingErrors = learningSignals?.writing_errors_unresolved ?? 0;
  const hasRealSignals = Boolean(
    learningSignals &&
      (dueSrs > 0 ||
        masteredSrs > 0 ||
        unresolvedWritingErrors > 0 ||
        (learningSignals.weak_topics && learningSignals.weak_topics.length > 0))
  );

  return (
    <div className="space-y-6">
      <LiquidGlassCard className="relative overflow-hidden p-5 sm:p-7">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-gradient-to-br from-[#CDEDE0]/65 via-[#C9E3FA]/50 to-[#DFDAFA]/45 blur-2xl dark:from-teal-500/15 dark:via-sky-500/10 dark:to-indigo-500/15"
        />

        <div className="relative flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
          <div className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-sky-700 ring-1 ring-sky-200/80 dark:bg-sky-950/60 dark:text-sky-300 dark:ring-sky-700/60">
                <CalendarDays className="h-3.5 w-3.5" />
                <span>Lộ trình học cá nhân hóa ({totalPlanDays} ngày)</span>
              </span>
              {onNavigate && (
                <button
                  type="button"
                  onClick={() => onNavigate('companion')}
                  className={`inline-flex items-center gap-1.5 rounded-full bg-teal-500/12 px-3 py-1 text-xs font-bold text-teal-800 transition-colors hover:bg-teal-500/20 dark:bg-teal-400/15 dark:text-teal-200 ${FOCUS_RING}`}
                >
                  <Heart className="h-3 w-3" />
                  <span>{companionName} đang cổ vũ bạn</span>
                </button>
              )}
            </div>

            <SplitRevealHeading
              as="h1"
              text="Kế hoạch chinh phục tiếng Anh theo nhịp riêng"
              className="text-xl font-extrabold text-[#202C49] sm:text-2xl dark:text-white"
            />
            <p className="max-w-2xl text-sm text-[#52607D] dark:text-slate-300">
              Tự động thiết kế lộ trình 30–180 ngày dựa trên kết quả Đánh giá năng lực, mục tiêu cá nhân và các tín hiệu ôn tập SRS/Lỗi sai thực tế của bạn.
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-4 rounded-2xl border border-white/80 bg-white/75 px-4 py-3 shadow-sm dark:border-slate-700/70 dark:bg-slate-800/70">
            <AnimatedSkillRing
              percent={progressPct}
              size={60}
              strokeWidth={6}
              colorClass="text-indigo-600 dark:text-indigo-400"
              label="Tiến độ lộ trình cá nhân"
            >
              <span className="font-mono text-xs font-extrabold text-[#202C49] dark:text-white">
                {progressPct}%
              </span>
            </AnimatedSkillRing>
            <div>
              <p className="text-xs font-bold text-[#52607D] dark:text-slate-300">
                Tiến độ thực tế
              </p>
              <p className="font-mono text-base font-extrabold text-indigo-700 dark:text-indigo-300">
                <CountUpNumber value={completedCount} /> / {totalPlanDays} ngày
              </p>
            </div>
          </div>
        </div>

        {/* Mode Switcher: Personalized Plan vs Placement Diagnostic */}
        <div className="relative mt-5 flex flex-wrap items-center justify-between gap-3">
          <LiquidSegmentedControl<'plan' | 'placement'>
            ariaLabel="Chọn chế độ Lộ trình hoặc Kiểm tra trình độ"
            layoutId="roadmap-studio-tab"
            value={activeTab}
            onChange={(next) => setActiveTab(next)}
            options={[
              { value: 'plan', label: 'Lộ trình học cá nhân hóa' },
              { value: 'placement', label: 'Kiểm tra trình độ đầu vào' },
            ]}
          />

          {isUnassessed ? (
            <button
              type="button"
              onClick={() => setActiveTab('placement')}
              data-testid="roadmap-unassessed-badge"
              className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-3 py-1 text-xs font-bold text-amber-800 hover:bg-amber-500/25 dark:bg-amber-400/20 dark:text-amber-200"
            >
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>Chưa đánh giá trình độ · Kiểm tra ngay</span>
            </button>
          ) : latestPlacement ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-200">
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>
                {latestPlacement.mode === 'preschool_readiness'
                  ? latestPlacement.readiness_badge || 'Làm quen Mầm non'
                  : `Đầu vào gần nhất: ${latestPlacement.display_cefr || latestPlacement.cefr_level}`}
                {latestPlacement.overall_band ? ` (Band ${latestPlacement.overall_band})` : ''} · Ưu tiên:{' '}
                {latestPlacement.weakest_skill_vi || latestPlacement.weakest_skill}
              </span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/12 px-3 py-1 text-xs font-bold text-indigo-800 dark:bg-indigo-400/20 dark:text-indigo-200">
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>Trình độ hồ sơ: {profile?.cefr_level}</span>
            </span>
          )}
        </div>
      </LiquidGlassCard>

      {activeTab === 'placement' ? (
        <PlacementTestStudio
          onCompleted={() => {
            loadRoadmap();
            onProfileRefresh?.();
          }}
          onOpenPlan={() => {
            loadRoadmap();
            setActiveTab('plan');
          }}
        />
      ) : (
        <>
          {/* Honest notice when user has not done any placement yet */}
          {isUnassessed && (
            <LiquidGlassCard className="flex flex-wrap items-center justify-between gap-3 border-amber-300/70 bg-amber-50/60 p-4 dark:border-amber-700/50 dark:bg-amber-950/25">
              <div className="space-y-0.5 text-xs">
                <p className="font-extrabold text-amber-900 dark:text-amber-200">
                  Trạng thái: Chưa đánh giá trình độ
                </p>
                <p className="text-amber-800/90 dark:text-amber-300/90">
                  Bạn chưa làm bài kiểm tra đầu vào. Hãy làm bài đánh giá 5–10 phút để lộ trình tự căn chỉnh chuẩn xác, hoặc tự chọn trình độ khởi đầu bên dưới.
                </p>
              </div>
              <MagneticGlassButton
                variant="ocean"
                size="sm"
                onClick={() => setActiveTab('placement')}
                data-testid="roadmap-start-placement-cta"
              >
                <ClipboardCheck className="h-3.5 w-3.5" />
                <span>Kiểm tra trình độ đầu vào</span>
              </MagneticGlassButton>
            </LiquidGlassCard>
          )}

          {/* Personalized Plan Customizer Bar */}
          <LiquidGlassCard className="p-5" data-testid="personalized-roadmap-customizer">
            <form onSubmit={handleSavePersonalizedPlan} className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Sliders className="h-4 w-4 text-indigo-600 dark:text-indigo-300" />
                  <h2 className="text-sm font-extrabold text-[#1A2642] dark:text-white">
                    Tùy chỉnh lộ trình học cá nhân hóa
                  </h2>
                  {!isUnassessed && planConfig?.goal_label_vi && (
                    <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-bold text-sky-800 dark:text-sky-200">
                      <Target className="mr-1 inline h-3 w-3" />
                      {planConfig.goal_label_vi} · {planConfig.cefr_level} → {planConfig.next_cefr_target}
                    </span>
                  )}
                </div>
                <MagneticGlassButton
                  type="submit"
                  variant="ocean"
                  size="sm"
                  disabled={savingPlan}
                  data-testid="save-personalized-plan-btn"
                >
                  {savingPlan ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                  <span>Cập nhật lộ trình ({effectivePlanDays} ngày)</span>
                </MagneticGlassButton>
              </div>

              {/* Selectable Plan Templates */}
              <div className="space-y-1.5">
                <span className="block text-xs font-bold text-[#505F7D] dark:text-slate-300">
                  Mẫu thời lượng lộ trình
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {PLAN_TEMPLATES.map((tpl) => {
                    const active = planTemplate === tpl.id;
                    return (
                      <button
                        key={tpl.id}
                        type="button"
                        onClick={() => setPlanTemplate(tpl.id)}
                        className={`rounded-xl border px-3 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                          active
                            ? 'border-indigo-600 bg-indigo-600 text-white shadow-sm'
                            : 'border-slate-200 bg-white/90 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {tpl.label}
                      </button>
                    );
                  })}
                  {planTemplate === 'custom' && (
                    <div className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-white px-2.5 py-1 text-xs dark:border-indigo-700 dark:bg-slate-800">
                      <input
                        type="number"
                        min={14}
                        max={180}
                        value={customPlanDays}
                        onChange={(e) => setCustomPlanDays(Number(e.target.value))}
                        aria-label="Số ngày lộ trình tùy chỉnh"
                        className="w-16 bg-transparent font-mono font-bold text-slate-900 focus:outline-none dark:text-white"
                      />
                      <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                        ngày (14–180)
                      </span>
                    </div>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <label className="space-y-1 text-xs">
                  <span className="font-bold text-[#505F7D] dark:text-slate-300">Trình độ CEFR</span>
                  <select
                    value={draftCefr}
                    onChange={(e) => setDraftCefr(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    {CEFR_OPTIONS.map((c) => (
                      <option key={c} value={c}>
                        Trình độ {c}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-bold text-[#505F7D] dark:text-slate-300">Mục tiêu chính</span>
                  <select
                    value={draftGoal}
                    onChange={(e) => setDraftGoal(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    {GOAL_OPTIONS.map((g) => (
                      <option key={g.value} value={g.value}>
                        {g.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-bold text-[#505F7D] dark:text-slate-300">Kỹ năng ưu tiên</span>
                  <select
                    value={draftWeakest}
                    onChange={(e) => setDraftWeakest(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    {SKILL_OPTIONS.map((s) => (
                      <option key={s.value} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-bold text-[#505F7D] dark:text-slate-300">Nhóm độ tuổi</span>
                  <select
                    value={draftAgeGroup}
                    onChange={(e) => setDraftAgeGroup(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    {AGE_GROUP_OPTIONS.map((a) => (
                      <option key={a.value} value={a.value}>
                        {a.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-bold text-[#505F7D] dark:text-slate-300">Thời gian mỗi ngày</span>
                  <select
                    value={draftMinutes}
                    onChange={(e) => setDraftMinutes(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    {MINUTE_OPTIONS.map((m) => (
                      <option key={m} value={m}>
                        {m} phút / ngày
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {/* Real Learning-Signal Badges */}
              {hasRealSignals && (
                <div className="flex flex-wrap items-center gap-2 border-t border-slate-200/70 pt-3 text-[11px] dark:border-slate-700/70">
                  <span className="font-bold text-slate-600 dark:text-slate-300">
                    Tín hiệu học tập thực tế:
                  </span>
                  {dueSrs > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 font-bold text-amber-800 dark:text-amber-200">
                      <Layers className="h-3 w-3" />
                      {dueSrs} thẻ SRS đến hạn
                    </span>
                  )}
                  {masteredSrs > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-bold text-emerald-800 dark:text-emerald-200">
                      <CheckCircle2 className="h-3 w-3" />
                      {masteredSrs} thẻ đã thành thạo
                    </span>
                  )}
                  {unresolvedWritingErrors > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 font-bold text-rose-800 dark:text-rose-200">
                      <BookOpen className="h-3 w-3" />
                      {unresolvedWritingErrors} lỗi Writing chưa sửa
                    </span>
                  )}
                  {(learningSignals?.weak_topics || []).slice(0, 3).map((wt, idx) => {
                    const topicLabel = wt.label_vi || wt.topic || wt.tag || '';
                    if (!topicLabel) return null;
                    return (
                      <span
                        key={wt.tag || wt.topic || idx}
                        className="rounded-full bg-indigo-500/12 px-2.5 py-0.5 font-bold text-indigo-700 dark:text-indigo-200"
                      >
                        Chủ đề yếu: {topicLabel}
                      </span>
                    );
                  })}
                </div>
              )}

              {planNotice && (
                <div className="rounded-xl bg-teal-50/90 px-3.5 py-2 text-xs font-bold text-teal-800 dark:bg-teal-950/60 dark:text-teal-200">
                  {planNotice}
                </div>
              )}
            </form>
          </LiquidGlassCard>

          {/* CEFR Pre-A1..C2 Complete Mastery Matrix & Adaptive Next-Steps */}
          {cefrMatrix && cefrMatrix.bands.length > 0 && (() => {
            const activeBand =
              cefrMatrix.bands.find((b) => b.cefr === selectedMatrixCefr) || cefrMatrix.bands[0];
            const masteryPct = cefrMatrix.user_mastery?.[activeBand.cefr] ?? 0;
            const dimensions = [
              { label: 'Từ vựng', val: activeBand.vocab },
              { label: 'Ngữ pháp', val: activeBand.grammar },
              { label: 'Phát âm', val: activeBand.pronunciation },
              { label: 'Nghe hiểu', val: activeBand.listening },
              { label: 'Nói', val: activeBand.speaking },
              { label: 'Đọc hiểu', val: activeBand.reading },
              { label: 'Viết', val: activeBand.writing },
              { label: 'Flashcards', val: activeBand.flashcards },
              { label: 'Trò chơi', val: activeBand.games },
              { label: 'Kiểm tra', val: activeBand.assessments },
              { label: 'Mastery', val: `${masteryPct}%` },
            ];
            return (
              <LiquidGlassCard className="space-y-4 p-5" data-testid="cefr-matrix-v17">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="space-y-0.5">
                    <h2 className="text-sm font-extrabold text-[#1A2642] dark:text-white">
                      Ma trận năng lực CEFR Pre-A1 → C2 (11 chiều học liệu thực tế)
                    </h2>
                    {adaptivePath?.current_cefr && (
                      <p className="text-xs text-slate-600 dark:text-slate-300">
                        Lộ trình thích ứng: <strong className="text-indigo-700 dark:text-sky-300">{adaptivePath.current_cefr}</strong>{' '}
                        → <strong className="text-emerald-700 dark:text-emerald-300">{adaptivePath.target_next_cefr || 'Next'}</strong>
                        {' · '}SRS hiện có: <span className="font-mono font-bold">{adaptivePath.srs_count ?? 0}</span>
                        {adaptivePath.prerequisites_cleared ? ' · Đủ điều kiện thăng cấp' : ' · Cần củng cố nền tảng'}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {cefrMatrix.bands.map((band) => {
                      const active = band.cefr === activeBand.cefr;
                      return (
                        <button
                          key={band.cefr}
                          type="button"
                          onClick={() => setSelectedMatrixCefr(band.cefr)}
                          className={`min-h-[44px] rounded-full px-3.5 py-1.5 text-xs font-extrabold transition ${FOCUS_RING} ${
                            active
                              ? 'bg-[#1761e6] text-white shadow-sm'
                              : 'border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--blue)]'
                          }`}
                        >
                          {band.cefr}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="rounded-2xl border border-white/60 bg-white/60 p-3.5 dark:border-slate-700/60 dark:bg-slate-900/50">
                  <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-extrabold text-indigo-800 dark:text-sky-300">
                      {activeBand.cefr} — {activeBand.label}
                    </span>
                    {activeBand.program_tracks && activeBand.program_tracks.length > 0 && (
                      <div className="flex flex-wrap gap-1">
                        {activeBand.program_tracks.map((tr) => (
                          <span
                            key={tr}
                            className="rounded-full bg-indigo-500/12 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:text-sky-200"
                          >
                            {tr}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
                    {dimensions.map((d) => (
                      <div
                        key={d.label}
                        className="rounded-xl border border-slate-200/70 bg-white/80 px-2.5 py-2 dark:border-slate-700 dark:bg-slate-800/80"
                      >
                        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                          {d.label}
                        </div>
                        <div className="mt-0.5 font-mono text-sm font-black text-slate-900 dark:text-white">
                          {d.val}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Brilliant-style Interactive Check for Selected CEFR Band */}
                {(() => {
                  const CEFR_DRILLS: Record<string, { q: string; a: string; b: string; ok: 'a' | 'b'; hint: string }> = {
                    'Pre-A1': { q: 'Chọn câu chào tự nhiên:', a: 'Hello! My name is Linh.', b: 'Hello! Name is I Linh.', ok: 'a', hint: 'Dùng "My name is..." để giới thiệu tên.' },
                    A1: { q: 'Chọn câu đúng ngữ pháp:', a: 'She goes to school at 7 a.m.', b: 'She go to school at 7 a.m.', ok: 'a', hint: 'Chủ ngữ ngôi thứ ba số ít (She) thêm -es/-s ở hiện tại đơn.' },
                    A2: { q: 'Chọn câu tự nhiên nhất:', a: 'I usually go to school by bus.', b: 'I go usually to school by bus.', ok: 'a', hint: 'Trạng từ tần suất (usually) đứng trước động từ thường.' },
                    B1: { q: 'Chọn cấu trúc câu điều kiện đúng:', a: 'If it rains tomorrow, we will stay home.', b: 'If it will rain tomorrow, we stay home.', ok: 'a', hint: 'Câu điều kiện loại 1: mệnh đề If dùng thì hiện tại đơn.' },
                    B2: { q: 'Chọn cách diễn đạt học thuật chính xác:', a: 'Despite the heavy rain, the event proceeded smoothly.', b: 'Despite of the heavy rain, the event proceeded smoothly.', ok: 'a', hint: 'Sau "Despite" không dùng giới từ "of".' },
                    C1: { q: 'Chọn câu đảo ngữ trang trọng chuẩn xác:', a: 'Not only did she finish early, but she also helped others.', b: 'Not only she finished early, but she also helped others.', ok: 'a', hint: 'Đảo ngữ với "Not only" đầu câu đưa trợ động từ "did" lên trước chủ ngữ.' },
                    C2: { q: 'Chọn diễn đạt tự nhiên nhất:', a: 'Seldom have I encountered such thorough analysis.', b: 'Seldom I have encountered such thorough analysis.', ok: 'a', hint: 'Trạng từ phủ định "Seldom" đầu câu yêu cầu đảo ngữ.' },
                  };
                  const drill = CEFR_DRILLS[activeBand.cefr] || CEFR_DRILLS.B1;
                  const picked = brilliantAnswer[activeBand.cefr] || null;
                  return (
                    <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3.5">
                      <p className="text-[11px] font-extrabold uppercase tracking-wider text-[var(--blue)]">
                        Bài tập tương tác nhanh · {activeBand.cefr}
                      </p>
                      <p className="mt-1 text-xs font-bold text-[var(--ink)]">{drill.q}</p>
                      <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {(['a', 'b'] as const).map((opt) => {
                          const isPicked = picked === opt;
                          const isCorrect = drill.ok === opt;
                          return (
                            <button
                              key={opt}
                              type="button"
                              onClick={() => setBrilliantAnswer((prev) => ({ ...prev, [activeBand.cefr]: opt }))}
                              className={`min-h-[44px] rounded-xl border px-3 py-2 text-left text-xs font-semibold transition ${FOCUS_RING} ${
                                isPicked
                                  ? isCorrect
                                    ? 'border-[#24855c] bg-emerald-50 text-[#24855c] dark:bg-emerald-950/40 dark:text-emerald-300'
                                    : 'border-rose-400 bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300'
                                  : 'border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--blue)]'
                              }`}
                            >
                              {opt === 'a' ? drill.a : drill.b}
                            </button>
                          );
                        })}
                      </div>
                      {picked && (
                        <p className="mt-2 text-xs font-medium text-[var(--muted)]">
                          {picked === drill.ok ? `Chính xác — ${drill.hint}` : `Chưa đúng — ${drill.hint}`}
                        </p>
                      )}
                    </div>
                  );
                })()}

                {cefrMatrix.certifications && Object.keys(cefrMatrix.certifications).length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="font-bold text-slate-600 dark:text-slate-300">Ngân hàng chứng chỉ:</span>
                    {Object.entries(cefrMatrix.certifications).map(([k, info]) => (
                      <span
                        key={k}
                        className="rounded-full border border-slate-200/80 bg-white/75 px-2.5 py-1 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800/75 dark:text-slate-200"
                      >
                        {info.label || k}: {info.practice_sets ?? 0} đề luyện · {info.official_sets ?? 0} bộ chính thức
                      </span>
                    ))}
                  </div>
                )}

                {adaptivePath?.recommended_steps && adaptivePath.recommended_steps.length > 0 && (
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {adaptivePath.recommended_steps.map((step, sIdx) => (
                      <button
                        key={`${step.route}-${sIdx}`}
                        type="button"
                        onClick={() => {
                          if (onNavigate) {
                            onNavigate(step.route.replace(/^#/, ''));
                          } else {
                            window.location.hash = step.route.startsWith('#') ? step.route : `#${step.route}`;
                          }
                        }}
                        className={`flex items-center justify-between gap-2 rounded-xl border border-indigo-200/70 bg-white/75 p-2.5 text-left text-xs transition hover:border-indigo-400 dark:border-indigo-800/60 dark:bg-slate-800/70 ${FOCUS_RING}`}
                      >
                        <div className="min-w-0">
                          <div className="truncate font-extrabold text-slate-900 dark:text-white">{step.title}</div>
                          <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">{step.reason}</div>
                        </div>
                        <ArrowRight className="h-3.5 w-3.5 shrink-0 text-indigo-600 dark:text-sky-300" />
                      </button>
                    ))}
                  </div>
                )}
              </LiquidGlassCard>
            );
          })()}

          {/* Assessment History Preview */}
          {placementHistory.length > 0 && (
            <LiquidGlassCard className="p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-indigo-600 dark:text-indigo-300" />
                  <h3 className="text-xs font-extrabold uppercase tracking-wide text-slate-700 dark:text-slate-200">
                    Lịch sử đánh giá trình độ gần đây
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveTab('placement')}
                  className="text-xs font-bold text-indigo-600 hover:underline dark:text-indigo-300"
                >
                  Kiểm tra lại trình độ →
                </button>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-2.5 md:grid-cols-3">
                {placementHistory.slice(0, 3).map((item, idx) => (
                  <div
                    key={item.id || `${item.completed_at || 'h'}-${idx}`}
                    className="surface-paper rounded-xl px-3.5 py-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-extrabold text-slate-900 dark:text-white">
                        {item.mode === 'preschool_readiness'
                          ? item.readiness_badge || 'Làm quen Mầm non'
                          : `CEFR ${item.display_cefr || item.cefr_level || item.overall_cefr}`}
                      </span>
                      <span className="rounded bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                        {item.mode}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                      {item.weakest_skill_vi || item.weakest_skill || 'Tổng hợp'} · {item.completed_at || 'Vừa xong'}
                    </p>
                  </div>
                ))}
              </div>
            </LiquidGlassCard>
          )}

          {/* Week / Phase filter tabs */}
          <div
            role="tablist"
            aria-label="Lọc theo tuần hoặc chặng"
            className="relative inline-flex flex-wrap gap-1.5 rounded-2xl border border-white/80 bg-white/65 p-1 dark:border-slate-700/80 dark:bg-slate-800/60"
          >
            {filterSegments.map((seg) => {
              const active = segmentFilter === seg.id;
              return (
                <button
                  key={seg.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setSegmentFilter(seg.id)}
                  className={`relative rounded-xl px-3.5 py-1.5 text-xs font-bold transition-colors zopa-btn-press ${FOCUS_RING} ${
                    active
                      ? 'text-indigo-800 dark:text-white'
                      : 'text-[#52607D] hover:text-[#202C49] dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {active && <AnimatedTabUnderline layoutId="roadmap-week-tab" />}
                  <span className="relative z-10">{seg.label}</span>
                </button>
              );
            })}
          </div>

          {loading && (
            <div className="flex items-center gap-2 text-sm text-[#52607D] dark:text-slate-300">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang tải lộ trình học cá nhân hóa...</span>
            </div>
          )}

          {error && (
            <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((day, idx) => {
              const isDone = day.completed === 1;
              const isBusy = togglingDay === day.day_number;
              const practiceTarget = mapSkillToRoute(day);

              let tasks: string[] = [];
              if (day.tasks_json) {
                try {
                  const parsed = JSON.parse(day.tasks_json);
                  if (Array.isArray(parsed)) {
                    tasks = parsed
                      .map((t) => (typeof t === 'string' ? t : String(t?.title || t?.label || '')))
                      .filter(Boolean);
                  }
                } catch {
                  tasks = [];
                }
              }

              return (
                <ScrollRevealBlock key={day.day_number} delay={Math.min(idx * 0.02, 0.16)}>
                  <HoverLift
                    className={`aurora-glass relative flex h-full flex-col justify-between rounded-2xl p-4 sm:p-5 ${
                      isDone
                        ? 'border-emerald-300/80 bg-emerald-50/45 dark:border-emerald-700/70 dark:bg-emerald-950/25'
                        : ''
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-2.5 py-0.5 font-mono text-xs font-bold text-[#202C49] ring-1 ring-slate-200/70 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-700">
                          Ngày {day.day_number}
                          {day.estimated_minutes ? (
                            <span className="inline-flex items-center gap-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                              <Clock className="h-2.5 w-2.5" />
                              {day.estimated_minutes}p
                            </span>
                          ) : null}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {day.priority_badge && (
                            <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:text-amber-300">
                              {day.priority_badge}
                            </span>
                          )}
                          {day.cefr && (
                            <span className="rounded-full bg-indigo-500/12 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-400/20 dark:text-indigo-200">
                              {day.cefr}
                            </span>
                          )}
                        </div>
                      </div>

                      <h3 className="mt-2.5 text-base font-extrabold text-[#202C49] dark:text-white">
                        {day.title_vi}
                      </h3>
                      {day.subtitle_vi && (
                        <p className="mt-1 text-xs text-[#52607D] dark:text-slate-300">
                          {day.subtitle_vi}
                        </p>
                      )}

                      {tasks.length > 0 && (
                        <ul className="mt-3 space-y-1.5 border-t border-slate-200/60 pt-2.5 text-xs text-[#52607D] dark:border-slate-700/70 dark:text-slate-300">
                          {tasks.slice(0, 4).map((t, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <Sparkles className="mt-0.5 h-3 w-3 shrink-0 text-indigo-500" />
                              <span>{t}</span>
                            </li>
                          ))}
                        </ul>
                      )}

                      {day.zopa_tip_vi && (
                        <p className="mt-2.5 rounded-xl bg-teal-50/75 px-3 py-1.5 text-[11px] font-medium text-teal-800 dark:bg-teal-950/40 dark:text-teal-200">
                          {companionName}: “{day.zopa_tip_vi}”
                        </p>
                      )}
                    </div>

                    <div className="relative mt-4 space-y-2">
                      <BoundedConfetti
                        active={celebratingDay === day.day_number}
                        label={`Đã hoàn thành Ngày ${day.day_number}`}
                        className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center"
                        onComplete={() => {
                          setCelebratingDay((prev) => (prev === day.day_number ? null : prev));
                        }}
                      />
                      {onNavigate && practiceTarget && (
                        <button
                          type="button"
                          onClick={() => onNavigate(practiceTarget.route, practiceTarget.hashQuery)}
                          className={`inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-white/80 bg-white/80 px-3 py-1.5 text-xs font-bold text-[#202C49] transition-colors hover:border-indigo-300 hover:bg-white dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 zopa-btn-press ${FOCUS_RING}`}
                        >
                          <span>Vào bài học ngay</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleToggle(day.day_number)}
                        disabled={isBusy}
                        className={`inline-flex w-full items-center justify-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-colors zopa-btn-press ${FOCUS_RING} ${
                          isDone
                            ? 'border border-emerald-300 bg-emerald-100 text-emerald-800 hover:bg-emerald-200 dark:border-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-200'
                            : 'bg-indigo-600 text-white hover:bg-indigo-700'
                        }`}
                      >
                        {isBusy ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : isDone ? (
                          <CheckCircle2 className="h-4 w-4" />
                        ) : (
                          <Circle className="h-4 w-4" />
                        )}
                        <span>{isDone ? 'Đã hoàn thành (+25 XP)' : 'Đánh dấu hoàn thành'}</span>
                      </button>
                    </div>
                  </HoverLift>
                </ScrollRevealBlock>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
};
