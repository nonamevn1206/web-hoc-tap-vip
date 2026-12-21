import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Award,
  Baby,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronDown,
  Compass,
  Gamepad2,
  GraduationCap,
  Headphones,
  Layers,
  LogIn,
  PenTool,
  Play,
  Sparkles,
  UserCheck,
  UserPlus,
  Volume2,
} from 'lucide-react';
import type { AuthModalMode } from '../components/AuthModal';
import {
  AGE_PROFILE_META,
  useAgeProfile,
  useLearnerPreferences,
  type AgeProfile,
} from '../components/Layout';
import {
  LiquidSegmentedControl,
  MagneticGlassButton,
} from '../components/LiquidGlassControls';
import { apiGet } from '../lib/api';
import {
  AccordionContent,
  AnimatedSkillRing,
  CountUpNumber,
  LiquidGlassCard,
  MaskReveal,
  ScrollRevealBlock,
  SplitRevealHeading,
  WordStagger,
} from '../lib/motion';
import type { AuthState, DashboardData, UserProfile } from '../types';

interface HomePageProps {
  onNavigate: (route: any, hashQuery?: string) => void;
  user: UserProfile | null;
  authState?: AuthState;
  onOpenAuth?: (mode?: AuthModalMode) => void;
  onEnterGuest?: () => void;
}

interface TimelineChapter {
  id: string;
  stepNumber: number;
  title: string;
  subtitle: string;
  route: string;
  hashQuery?: string;
  ctaLabel: string;
  progressLabel: string;
  progressPct: number;
  icon: React.ComponentType<{ className?: string }>;
  circleClass: string;
  lessons: Array<{ title: string; meta: string; route: string; hashQuery?: string }>;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const CEFR_ORDER = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const;

function getGentleGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return 'Chào buổi sáng nhẹ nhàng';
  if (hour < 18) return 'Chúc bạn buổi chiều thư thái';
  return 'Buổi tối bình yên nhé';
}

function getSafeLearnerName(profile?: UserProfile | null): string {
  const raw = (profile?.display_name || '').trim();
  if (!raw) return 'bạn';
  if (/^(user_)?g_[a-z0-9_-]+$/i.test(raw) || /^guest_[a-z0-9_-]+$/i.test(raw)) {
    return 'bạn';
  }
  return raw;
}

function resolveExamRoute(targetExam?: string): 'ielts' | 'toeic' | 'aptis' | 'cambridge' {
  const upper = (targetExam || 'IELTS').toUpperCase();
  if (upper.includes('TOEIC')) return 'toeic';
  if (upper.includes('APTIS')) return 'aptis';
  if (upper.includes('CAMBRIDGE') || upper.includes('KET') || upper.includes('PET')) {
    return 'cambridge';
  }
  return 'ielts';
}

function buildSevenDayPills(heatmap?: DashboardData['heatmap']) {
  const byDate = new Map<string, { minutes: number; xp: number; level: number }>();
  for (const row of heatmap || []) {
    if (row?.date) {
      byDate.set(row.date.slice(0, 10), {
        minutes: Number(row.minutes) || 0,
        xp: Number(row.xp) || 0,
        level: Number(row.level) || 0,
      });
    }
  }

  const weekdayLabels = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
  const pills: Array<{ key: string; label: string; minutes: number; active: boolean; isToday: boolean }> = [];
  const today = new Date();

  for (let offset = 6; offset >= 0; offset -= 1) {
    const d = new Date(today);
    d.setDate(today.getDate() - offset);
    const iso = d.toISOString().slice(0, 10);
    const entry = byDate.get(iso);
    const mins = entry?.minutes ?? 0;
    pills.push({
      key: iso,
      label: weekdayLabels[d.getDay()],
      minutes: mins,
      active: mins > 0 || (entry?.xp ?? 0) > 0,
      isToday: offset === 0,
    });
  }
  return pills;
}

export const HomePage: React.FC<HomePageProps> = ({
  onNavigate,
  user,
  authState,
  onOpenAuth,
  onEnterGuest,
}) => {
  const [ageProfile, setAgeProfile] = useAgeProfile();
  const { effectiveReducedMotion } = useLearnerPreferences();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openChapterId, setOpenChapterId] = useState<string>('ch-1');
  const [quickQuizPick, setQuickQuizPick] = useState<'yes' | 'no' | null>(null);
  const [onboardingSkipped, setOnboardingSkipped] = useState<boolean>(() => {
    try {
      return localStorage.getItem('zopa_placement_onboarding_skipped') === '1';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    let alive = true;
    setLoading(true);
    apiGet<DashboardData>('/api/dashboard')
      .then((res) => {
        if (!alive) return;
        setData(res);
        setError(null);
      })
      .catch((err) => {
        if (!alive) return;
        setError(err instanceof Error ? err.message : 'Không thể tải tiến độ học tập.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });

    return () => {
      alive = false;
    };
  }, [user?.id]);

  const profile = data?.profile ?? user;
  const srs = data?.srs_summary ?? {
    due_count: 0,
    learning: 0,
    reviewing: 0,
    mastered: 0,
    total_cards: 0,
  };
  const tracks = data?.track_summary ?? {
    grammar_done: 0,
    writing_done: 0,
    speaking_done: 0,
    rl_done: 0,
  };
  const counts = data?.counts ?? {};
  const roadmapDone = data?.roadmap_completed ?? 0;
  const srsMasteryPct =
    srs.total_cards > 0 ? Math.round((srs.mastered / srs.total_cards) * 100) : 0;

  const activityPills = useMemo(() => buildSevenDayPills(data?.heatmap), [data?.heatmap]);
  const weeklyMinutes = useMemo(
    () => activityPills.reduce((sum, p) => sum + p.minutes, 0),
    [activityPills]
  );

  const rawCefr = (profile?.cefr_level || '').trim().toUpperCase();
  const hasCefr = Boolean(rawCefr);
  const currentCefr = hasCefr ? rawCefr : 'Chưa đánh giá trình độ';
  const cefrIdx = hasCefr
    ? Math.max(
        0,
        CEFR_ORDER.findIndex((lvl) => rawCefr.startsWith(lvl))
      )
    : -1;
  const showPlacementOnboarding =
    !loading &&
    !user?.cefr_level &&
    !data?.profile?.cefr_level &&
    !onboardingSkipped;

  const dailyQuests = useMemo(
    () =>
      data?.daily_quests ?? [
        {
          id: 'q1',
          title_vi: 'Ôn nhẹ 10 thẻ từ vựng SRS',
          progress: 0,
          target: 10,
          done: false,
          xp: 30,
        },
        {
          id: 'q2',
          title_vi: 'Dành 15 phút nghe Video hoặc luyện phát âm',
          progress: 0,
          target: 15,
          done: false,
          xp: 40,
        },
        {
          id: 'q3',
          title_vi: 'Thực hành 1 bài viết câu hoặc luyện thi',
          progress: 0,
          target: 1,
          done: false,
          xp: 50,
        },
      ],
    [data?.daily_quests]
  );

  const questsCompleted =
    data?.quests_completed ?? dailyQuests.filter((q) => q.done).length;
  const dailyGoalPct =
    dailyQuests.length > 0 ? Math.round((questsCompleted / dailyQuests.length) * 100) : 0;

  const nextLesson = useMemo(() => {
    if (ageProfile === 'preschool') {
      return {
        badge: 'Mầm non (2–6 tuổi) · Khám phá không áp lực',
        title: 'Chữ cái, Âm vị & Tô nét',
        subtitle:
          'Nghe chậm 0.65x phân biệt tên chữ cái và âm vị, ghép hình minh họa trực quan.',
        route: 'preschool',
        cta: 'Tiếp tục bài học',
        secondaryRoute: 'stories',
        secondaryQuery: 'cat=illustrated',
        secondaryLabel: 'Nghe truyện tranh',
      };
    }
    if (ageProfile === 'primary') {
      return {
        badge: 'Tiểu học (Lớp 1–5) · Khám phá trực quan',
        title: 'Phonics & Từ vựng minh họa Tiểu học',
        subtitle:
          'Mỗi màn hình một hoạt động rõ ràng: phát âm, thẻ hình, sắp xếp câu và bài tập ngắn.',
        route: 'k12',
        hashQuery: 'stage=primary',
        cta: 'Tiếp tục bài học',
        secondaryRoute: 'games',
        secondaryLabel: 'Ôn tập qua trò chơi',
      };
    }
    if (ageProfile === 'secondary') {
      return {
        badge: 'THCS & THPT (Lớp 6–12) · Global Success',
        title: 'Giáo trình Global Success Lớp 6–12',
        subtitle:
          'Hoàn thành từng Unit theo thứ tự: Mục tiêu -> Từ vựng -> Ngữ pháp -> Đọc/Nghe -> Kiểm tra.',
        route: 'k12',
        hashQuery: 'stage=secondary',
        cta: 'Tiếp tục bài học',
        secondaryRoute: 'writing',
        secondaryLabel: 'Luyện viết & Viết lại câu',
      };
    }

    const targetExamRoute = resolveExamRoute(profile?.target_exam);
    const targetExamLabel = (profile?.target_exam || 'IELTS').toUpperCase();
    const resumeDay = data?.quick_resume?.roadmap_day;
    if (resumeDay) {
      return {
        badge: `Đại học & Luyện thi · Ngày ${resumeDay.day_number}`,
        title: resumeDay.title_vi || 'Bài học tiếp theo trong lộ trình',
        subtitle:
          resumeDay.subtitle_vi ||
          `Trọng tâm ${resumeDay.focus_skill || 'tổng hợp'} (${resumeDay.cefr || (hasCefr ? currentCefr : 'Chưa đánh giá trình độ')}).`,
        route: 'roadmap',
        cta: 'Tiếp tục bài học',
        secondaryRoute: targetExamRoute,
        secondaryLabel: `Phòng thi ${targetExamLabel}`,
      };
    }

    if (data?.quick_resume?.youtube) {
      return {
        badge: `Video song ngữ · ${data.quick_resume.youtube.cefr || currentCefr}`,
        title: data.quick_resume.youtube.title,
        subtitle: 'Tiếp tục luyện nghe, chép chính tả và shadowing từ video bạn đang xem.',
        route: 'video',
        cta: 'Xem tiếp Video',
        secondaryRoute: targetExamRoute,
        secondaryLabel: `Phòng thi ${targetExamLabel}`,
      };
    }

    return {
      badge: hasCefr
        ? `Đại học & Luyện thi · Trình độ ${currentCefr}`
        : 'Đại học & Luyện thi · Chưa đánh giá trình độ',
      title: 'Viết học thuật, ESP & Phòng thi chuẩn quốc tế',
      subtitle: 'Học có hệ thống từ Ngữ pháp, Tiếng Anh chuyên ngành đến Đề thi thực chiến.',
      route: 'writing',
      hashQuery: 'tab=esp',
      cta: 'Vào ĐH & Chuyên ngành',
      secondaryRoute: 'vocab_grammar',
      secondaryQuery: 'tab=srs',
      secondaryLabel: `Ôn ${srs.due_count} thẻ SRS`,
    };
  }, [
    ageProfile,
    currentCefr,
    hasCefr,
    data?.quick_resume?.roadmap_day,
    data?.quick_resume?.youtube,
    profile?.target_exam,
    srs.due_count,
  ]);

  const recommendations = useMemo(() => {
    const items: Array<{
      id: string;
      tag: string;
      title: string;
      desc: string;
      route: string;
      hashQuery?: string;
      icon: React.ComponentType<{ className?: string }>;
      tintClass: string;
    }> = [];

    if (srs.due_count > 0) {
      items.push({
        id: 'rec-srs',
        tag: 'Ôn tập nhẹ',
        title: `${srs.due_count} thẻ SRS đang chờ bạn`,
        desc: 'Chỉ mất vài phút để củng cố trí nhớ dài hạn theo nhịp tự nhiên.',
        route: 'vocab_grammar',
        hashQuery: 'tab=srs',
        icon: Sparkles,
        tintClass: 'text-emerald-600 dark:text-emerald-400',
      });
    }

    if (data?.weak_topics && data.weak_topics.length > 0) {
      const topWeak = data.weak_topics[0];
      items.push({
        id: 'rec-weak',
        tag: 'Cần củng cố',
        title: `Ôn lại chuyên đề ${topWeak.topic || (topWeak as { label_vi?: string; tag?: string }).label_vi || (topWeak as { tag?: string }).tag || 'Ngữ pháp trọng tâm'}`,
        desc: 'Thực hành từng câu ngắn kèm giải thích tiếng Việt rõ ràng.',
        route: 'vocab_grammar',
        hashQuery: 'tab=grammar',
        icon: Compass,
        tintClass: 'text-amber-600 dark:text-amber-400',
      });
    }

    items.push({
      id: 'rec-ai',
      tag: 'Gia sư AI',
      title: 'Hội thoại & sửa bài theo ngữ cảnh',
      desc: 'Luyện phản xạ tự nhiên hoặc nhận gợi ý sửa câu văn học thuật.',
      route: 'ai_tutor',
      icon: PenTool,
      tintClass: 'text-violet-600 dark:text-violet-400',
    });

    const targetExam = (profile?.target_exam || 'IELTS').toUpperCase();
    const targetExamRoute = resolveExamRoute(targetExam);
    items.push({
      id: 'rec-exam',
      tag: 'Khảo thí',
      title: `Đề thực chiến ${targetExam}`,
      desc: 'Chọn chế độ luyện tập thoải mái hoặc mô phỏng phòng thi chuẩn.',
      route: targetExamRoute,
      icon: Award,
      tintClass: 'text-sky-600 dark:text-sky-400',
    });

    if (data?.featured_youtube && data.featured_youtube.length > 0) {
      const vid = data.featured_youtube[0];
      items.push({
        id: 'rec-video',
        tag: 'Video gợi ý',
        title: vid.title,
        desc: `${vid.channel_name || 'Video song ngữ'} · Trình độ ${vid.cefr || 'B1'}`,
        route: 'video',
        icon: Headphones,
        tintClass: 'text-rose-600 dark:text-rose-400',
      });
    }

    // Pad with real high-value modules so the 4-column bento grid is never sparse or empty
    const fallbacks = [
      {
        id: 'rec-ipa',
        tag: 'Phát âm',
        title: 'Phòng thực hành 44 âm IPA',
        desc: 'Mô phỏng khẩu hình trực quan, cặp âm tối thiểu và ghi âm đối chiếu.',
        route: 'pronunciation',
        icon: Volume2,
        tintClass: 'text-cyan-600 dark:text-cyan-400',
      },
      {
        id: 'rec-esp',
        tag: 'Đại học & ESP',
        title: 'Tiếng Anh chuyên ngành & Viết',
        desc: 'Bài viết theo cấp độ và thuật ngữ Công nghệ, Kinh doanh, Học thuật.',
        route: 'writing',
        hashQuery: 'tab=esp',
        icon: GraduationCap,
        tintClass: 'text-blue-600 dark:text-blue-400',
      },
      {
        id: 'rec-stories',
        tag: 'Thư viện',
        title: 'Đọc truyện song ngữ minh họa',
        desc: 'Nhấp vào từ để tra nghĩa tức thì và nghe giọng đọc UK/US.',
        route: 'stories',
        icon: BookOpen,
        tintClass: 'text-teal-600 dark:text-teal-400',
      },
    ];

    for (const fb of fallbacks) {
      if (items.length >= 4) break;
      if (!items.some((it) => it.id === fb.id)) {
        items.push(fb);
      }
    }

    return items.slice(0, 4);
  }, [data?.featured_youtube, data?.weak_topics, profile?.target_exam, srs.due_count]);

  const timelineChapters: TimelineChapter[] = useMemo(() => {
    const roadmapPct = Math.min(100, Math.round((roadmapDone / 30) * 100));
    const grammarPct = Math.min(100, Math.round((tracks.grammar_done / 60) * 100));
    const examCount = (data?.exam_attempts || []).length;

    if (ageProfile === 'preschool') {
      return [
        {
          id: 'ch-1',
          stepNumber: 1,
          title: 'Bảng chữ cái & Âm vị (/a/ – /z/)',
          subtitle: 'Phân biệt tên chữ cái và âm vị với giọng đọc chậm 0.65x',
          route: 'preschool',
          ctaLabel: 'Mở bài học',
          progressLabel: 'Sẵn sàng học',
          progressPct: 100,
          icon: Baby,
          circleClass:
            'bg-teal-100 text-teal-700 ring-teal-200 dark:bg-teal-950/80 dark:text-teal-300 dark:ring-teal-800',
          lessons: [
            { title: 'Nghe tên chữ cái vs Âm vị', meta: 'Audio chậm 0.65x', route: 'preschool' },
            { title: 'Ghép hình minh họa', meta: 'Không giới hạn thời gian', route: 'preschool' },
            { title: 'Tập tô nét chữ cái', meta: 'Nút chạm lớn thân thiện', route: 'preschool' },
          ],
        },
        {
          id: 'ch-2',
          stepNumber: 2,
          title: 'Truyện tranh & Nhịp điệu thiếu nhi',
          subtitle: 'Nghe kể chuyện song ngữ nhẹ nhàng theo từng câu',
          route: 'stories',
          hashQuery: 'cat=illustrated',
          ctaLabel: 'Đọc truyện',
          progressLabel: `${counts.storybooks ?? 0} truyện`,
          progressPct: counts.storybooks ? 100 : 0,
          icon: BookOpen,
          circleClass:
            'bg-amber-100 text-amber-700 ring-amber-200 dark:bg-amber-950/80 dark:text-amber-300 dark:ring-amber-800',
          lessons: [
            {
              title: 'Truyện tranh minh họa',
              meta: 'Bản dịch tiếng Việt đầy đủ',
              route: 'stories',
              hashQuery: 'cat=illustrated',
            },
            { title: 'Trò chơi thiếu nhi nhẹ nhàng', meta: 'Học qua tương tác', route: 'games' },
          ],
        },
      ];
    }

    if (ageProfile === 'primary') {
      return [
        {
          id: 'ch-1',
          stepNumber: 1,
          title: 'Tiếng Anh Tiểu học (Lớp 1–5)',
          subtitle: 'Phonics, từ vựng minh họa và mẫu câu giao tiếp cơ bản',
          route: 'k12',
          hashQuery: 'stage=primary',
          ctaLabel: 'Học Unit',
          progressLabel: 'Lớp 1–5',
          progressPct: 100,
          icon: GraduationCap,
          circleClass:
            'bg-indigo-100 text-indigo-700 ring-indigo-200 dark:bg-indigo-950/80 dark:text-indigo-300 dark:ring-indigo-800',
          lessons: [
            { title: 'Bước 1: Nghe chữ cái & Phonics', meta: 'Chuẩn phát âm UK/US', route: 'preschool', hashQuery: 'tab=phonics' },
            { title: 'Bước 2: Từ vựng chủ đề', meta: 'Có phiên âm & hình ảnh', route: 'k12', hashQuery: 'stage=primary' },
            { title: 'Bước 3: Ghép từ & Trắc nghiệm ngắn', meta: 'Phản hồi tức thì', route: 'k12', hashQuery: 'stage=primary' },
          ],
        },
        {
          id: 'ch-2',
          stepNumber: 2,
          title: 'Phát âm IPA & Từ vựng SRS',
          subtitle: 'Luyện nghe, nhắc lại và ghi nhớ từ mới bằng Flashcard',
          route: 'pronunciation',
          ctaLabel: 'Luyện phát âm',
          progressLabel: `${srs.mastered}/${srs.total_cards} thẻ`,
          progressPct: srsMasteryPct,
          icon: Volume2,
          circleClass:
            'bg-cyan-100 text-cyan-700 ring-cyan-200 dark:bg-cyan-950/80 dark:text-cyan-300 dark:ring-cyan-800',
          lessons: [
            { title: 'Phòng thực hành phát âm IPA', meta: 'Ghi âm & nghe lại giọng mình', route: 'pronunciation' },
            { title: 'Ôn tập SRS', meta: `${srs.due_count} thẻ đến hạn`, route: 'srs' },
          ],
        },
        {
          id: 'ch-3',
          stepNumber: 3,
          title: 'Truyện song ngữ & Trò chơi học tập',
          subtitle: 'Thực hành phản xạ từ vựng qua câu chuyện và trò chơi',
          route: 'games',
          ctaLabel: 'Mở trò chơi',
          progressLabel: 'Sẵn sàng',
          progressPct: 100,
          icon: Gamepad2,
          circleClass:
            'bg-emerald-100 text-emerald-700 ring-emerald-200 dark:bg-emerald-950/80 dark:text-emerald-300 dark:ring-emerald-800',
          lessons: [
            { title: 'Thư viện truyện tranh', meta: 'Nhấp vào từ để tra nghĩa', route: 'stories', hashQuery: 'cat=illustrated' },
            { title: 'Thế giới trò chơi', meta: 'Phiêu lưu & Gõ phím', route: 'games' },
          ],
        },
      ];
    }

    if (ageProfile === 'secondary') {
      return [
        {
          id: 'ch-1',
          stepNumber: 1,
          title: 'Giáo trình THCS & THPT (Lớp 6–12)',
          subtitle: 'Mục tiêu Unit -> Từ vựng -> Ngữ pháp -> Đọc/Nghe -> Kiểm tra',
          route: 'k12',
          hashQuery: 'stage=secondary',
          ctaLabel: 'Vào Học viện',
          progressLabel: 'Lớp 6–12',
          progressPct: 100,
          icon: GraduationCap,
          circleClass:
            'bg-indigo-100 text-indigo-700 ring-indigo-200 dark:bg-indigo-950/80 dark:text-indigo-300 dark:ring-indigo-800',
          lessons: [
            { title: 'THCS (Lớp 6–9) & Đề cương học kỳ', meta: 'Trọng tâm ngữ pháp & bài đọc', route: 'k12', hashQuery: 'stage=secondary' },
            { title: 'THPT & Ôn thi THPT (Lớp 10–12)', meta: 'Bài đọc & kiểm tra Unit', route: 'k12', hashQuery: 'stage=highschool' },
          ],
        },
        {
          id: 'ch-2',
          stepNumber: 2,
          title: 'Ngữ pháp & Viết học thuật',
          subtitle: 'Luyện viết từng câu theo mẫu, viết lại câu và sổ lỗi sai',
          route: 'writing',
          ctaLabel: 'Luyện viết',
          progressLabel: `${tracks.grammar_done}/60 bài`,
          progressPct: grammarPct,
          icon: PenTool,
          circleClass:
            'bg-emerald-100 text-emerald-700 ring-emerald-200 dark:bg-emerald-950/80 dark:text-emerald-300 dark:ring-emerald-800',
          lessons: [
            { title: 'Chuyên đề Ngữ pháp A1–C2', meta: `${tracks.grammar_done} bài đã xong`, route: 'grammar' },
            { title: 'Viết học thuật & Sổ lỗi sai', meta: 'Chấm đồng loạt & lưu lỗi tự động', route: 'writing' },
            { title: 'Viết lại câu', meta: 'Luyện thi vào 10 & THPT', route: 'writing', hashQuery: 'tab=transform' },
          ],
        },
        {
          id: 'ch-3',
          stepNumber: 3,
          title: 'Luyện thi & Phát âm IPA',
          subtitle: 'Làm quen Cambridge, IELTS và luyện phát âm thực tế',
          route: 'cambridge',
          ctaLabel: 'Mở phòng thi',
          progressLabel: `${examCount} lượt thi`,
          progressPct: examCount > 0 ? Math.min(100, examCount * 20) : 0,
          icon: Award,
          circleClass:
            'bg-amber-100 text-amber-700 ring-amber-200 dark:bg-amber-950/80 dark:text-amber-300 dark:ring-amber-800',
          lessons: [
            { title: 'Cambridge English & IELTS', meta: 'Chế độ luyện tập và thi thử tách biệt', route: 'cambridge' },
            { title: 'Phòng luyện Phát âm & IPA', meta: 'Ghi âm & tự đối chiếu', route: 'pronunciation' },
          ],
        },
      ];
    }

    return [
      {
        id: 'ch-1',
        stepNumber: 1,
        title: 'Lộ trình 30 ngày & Từ vựng cốt lõi',
        subtitle: 'Hoàn thành bài học ngày và ôn thẻ SM-2 theo lịch nhắc nhẹ nhàng',
        route: 'roadmap',
        ctaLabel: 'Mở Lộ trình',
        progressLabel: `${roadmapDone}/30 ngày`,
        progressPct: roadmapPct,
        icon: Layers,
        circleClass:
          'bg-indigo-100 text-indigo-700 ring-indigo-200 dark:bg-indigo-950/80 dark:text-indigo-300 dark:ring-indigo-800',
        lessons: [
          {
            title: data?.quick_resume?.roadmap_day
              ? `Ngày ${data.quick_resume.roadmap_day.day_number}: ${data.quick_resume.roadmap_day.title_vi}`
              : 'Lộ trình 30 ngày từng bước',
            meta: `${roadmapDone}/30 ngày hoàn thành`,
            route: 'roadmap',
          },
          {
            title: 'Từ điển & Ôn tập SRS',
            meta: `${srs.due_count} thẻ đến hạn · ${srs.mastered} thành thạo`,
            route: 'vocab_grammar',
            hashQuery: 'tab=srs',
          },
        ],
      },
      {
        id: 'ch-2',
        stepNumber: 2,
        title: 'Đại học, Tiếng Anh chuyên ngành (ESP) & Viết học thuật',
        subtitle: 'Luyện viết từng câu theo mẫu, biến đổi cấu trúc & Gia sư AI',
        route: 'writing',
        hashQuery: 'tab=esp',
        ctaLabel: 'Vào ĐH & Viết',
        progressLabel: `${tracks.writing_done} bài viết · ${tracks.grammar_done}/60 NP`,
        progressPct: Math.min(100, Math.round(((tracks.grammar_done + tracks.writing_done) / 96) * 100)),
        icon: PenTool,
        circleClass:
          'bg-emerald-100 text-emerald-700 ring-emerald-200 dark:bg-emerald-950/80 dark:text-emerald-300 dark:ring-emerald-800',
        lessons: [
          { title: 'Tiếng Anh chuyên ngành (ESP) & Tri thức', meta: 'Công nghệ, Kinh doanh & Học thuật', route: 'writing', hashQuery: 'tab=esp' },
          { title: 'Viết học thuật (Nền tảng – Bậc 5)', meta: 'Chấm đồng loạt & Sổ lỗi sai', route: 'writing', hashQuery: 'tab=academy' },
          { title: 'Viết lại câu (Biến đổi cấu trúc)', meta: 'Nhận diện nhiều đáp án đúng', route: 'writing', hashQuery: 'tab=transform' },
          { title: 'Gia sư AI Red-Pen', meta: 'Hội thoại & phản hồi chi tiết', route: 'ai_tutor' },
        ],
      },
      {
        id: 'ch-3',
        stepNumber: 3,
        title: 'Trung tâm Khảo thí Chuẩn quốc tế',
        subtitle: 'IELTS (Academic/GT), TOEIC (L&R / S&W), Aptis ESOL & Cambridge English',
        route: 'ielts',
        ctaLabel: 'Vào Phòng thi',
        progressLabel: `${counts.exams ?? 0} đề · ${examCount} lượt thi`,
        progressPct: examCount > 0 ? Math.min(100, examCount * 15) : 0,
        icon: Award,
        circleClass:
          'bg-sky-100 text-sky-700 ring-sky-200 dark:bg-sky-950/80 dark:text-sky-300 dark:ring-sky-800',
        lessons: [
          { title: 'IELTS (Academic & General)', meta: 'Chia đôi Đọc/Viết & Speaking', route: 'ielts' },
          { title: 'TOEIC L&R + S&W', meta: 'Chế độ thi nghiêm ngặt & luyện tập tách biệt', route: 'toeic' },
          { title: 'Aptis ESOL & Cambridge English', meta: 'Core G&V 2 phần + 4 kỹ năng chuẩn', route: 'aptis' },
        ],
      },
      {
        id: 'ch-4',
        stepNumber: 4,
        title: 'Thư viện Đa phương tiện & Phát âm',
        subtitle: 'Âm nhạc, Video Nghe chép & Shadowing, Thư viện truyện & Phát âm IPA',
        route: 'video',
        ctaLabel: 'Mở Thư viện',
        progressLabel: `${counts.videos ?? 0} video · ${(counts.storybooks ?? 0) + (counts.podcasts ?? 0)} đọc/nghe`,
        progressPct: counts.videos ? 100 : 0,
        icon: Headphones,
        circleClass:
          'bg-violet-100 text-violet-700 ring-violet-200 dark:bg-violet-950/80 dark:text-violet-300 dark:ring-violet-800',
        lessons: [
          { title: 'Video, Nghe chép chính tả & Shadowing', meta: 'Phím tắt tiện lợi & phụ đề song ngữ', route: 'video' },
          { title: 'Âm nhạc đồng bộ lời bài hát', meta: 'Khớp từng dòng theo thời gian thực', route: 'music' },
          { title: 'Phòng luyện Phát âm IPA', meta: 'Ghi âm & tự nghe so sánh', route: 'pronunciation' },
        ],
      },
    ];
  }, [
    ageProfile,
    counts.exams,
    counts.podcasts,
    counts.storybooks,
    counts.videos,
    data?.exam_attempts,
    data?.quick_resume?.roadmap_day,
    roadmapDone,
    srs.due_count,
    srs.mastered,
    srs.total_cards,
    srsMasteryPct,
    tracks.grammar_done,
    tracks.writing_done,
  ]);

  const densityPad = ageProfile === 'preschool' ? 'p-5 sm:p-6' : 'p-4 sm:p-5';
  const ageTrackOptions = useMemo(
    () =>
      (Object.keys(AGE_PROFILE_META) as AgeProfile[]).map((key) => ({
        value: key,
        label:
          key === 'adult' ? (
            <>
              <span className="sm:hidden">ĐH &amp; Thi</span>
              <span className="hidden sm:inline">{AGE_PROFILE_META[key].shortLabel}</span>
            </>
          ) : (
            AGE_PROFILE_META[key].shortLabel
          ),
        title: AGE_PROFILE_META[key].label,
      })),
    []
  );

  return (
    <div className="space-y-3 sm:space-y-6">
      {(authState === 'SIGNED_OUT' || authState === 'GUEST') && (
        <div
          data-testid="home-auth-banner"
          className="liquid-glass-card flex items-center justify-between gap-2 !rounded-[20px] px-3 py-2 sm:!rounded-[22px] sm:flex-wrap sm:gap-2.5 sm:px-5 sm:py-3"
        >
          <div className="flex min-w-0 items-center gap-2 text-xs sm:text-sm">
            <span className="hidden h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--fl-accent-soft)] text-[var(--fl-accent)] sm:inline-flex sm:h-8 sm:w-8">
              <UserCheck className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
            </span>
            {authState === 'SIGNED_OUT' ? (
              <div className="min-w-0">
                <p className="truncate font-bold text-[var(--fl-ink)]">
                  <span className="sm:hidden">Chưa đăng nhập</span>
                  <span className="hidden sm:inline">Chào mừng đến Zopalish · Chưa đăng nhập</span>
                </p>
                <p className="hidden text-[11px] text-[var(--fl-muted)] sm:block">
                  Đăng nhập để đồng bộ lộ trình, SRS và ghi chú cá nhân, hoặc trải nghiệm thử ngay không cần tài khoản.
                </p>
              </div>
            ) : (
              <div className="min-w-0">
                <p className="truncate font-bold text-amber-800 dark:text-amber-200">
                  <span className="sm:hidden">Chế độ Khách</span>
                  <span className="hidden sm:inline">Khách — Chưa đăng nhập</span>
                </p>
                <p className="hidden text-[11px] text-[var(--fl-muted)] sm:block">
                  Tiến độ học thử đang lưu tạm trên trình duyệt này. Đăng nhập hoặc tạo tài khoản để đồng bộ lâu dài.
                </p>
              </div>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {onOpenAuth && (
              <>
                <button
                  type="button"
                  onClick={() => onOpenAuth('login')}
                  className="tahoe-cta-pill inline-flex min-h-[34px] items-center gap-1 rounded-full px-2.5 py-1.5 text-[11.5px] font-semibold whitespace-nowrap sm:min-h-[38px] sm:gap-1.5 sm:px-4 sm:text-xs"
                >
                  <LogIn className="h-3.5 w-3.5" />
                  <span>Đăng nhập</span>
                </button>
                <button
                  type="button"
                  onClick={() => onOpenAuth('register')}
                  className="zopa-outline-pill hidden min-h-[38px] items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold sm:inline-flex"
                >
                  <UserPlus className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                  <span>Đăng ký</span>
                </button>
              </>
            )}
            {authState === 'SIGNED_OUT' && onEnterGuest && (
              <button
                type="button"
                onClick={onEnterGuest}
                className="zopa-outline-pill inline-flex min-h-[34px] items-center gap-1 rounded-full px-2.5 py-1.5 text-[11.5px] font-semibold whitespace-nowrap text-[var(--fl-accent)] sm:min-h-[38px] sm:px-3.5 sm:text-xs"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>Học thử</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* Bento Row 1: Compact Welcome Hero (7 cols) + CEFR & Activity Widget (5 cols) */}
      <div className="grid grid-cols-1 gap-3 sm:gap-4 lg:grid-cols-12">
        <LiquidGlassCard dataTilt="hero" sheen className="relative flex flex-col justify-between gap-3.5 overflow-hidden !rounded-[24px] p-4 sm:gap-5 sm:p-6 lg:col-span-7">
          <div className="min-w-0 space-y-2 sm:space-y-2.5">
            <div className="inline-flex max-w-full flex-nowrap items-center gap-x-1.5 overflow-x-auto no-scrollbar rounded-full border border-[var(--fl-line)] bg-white/70 px-2.5 py-1 text-[11px] whitespace-nowrap text-[var(--fl-muted)] sm:gap-x-2 sm:px-3 sm:text-[11.5px] dark:bg-white/[0.06]">
              <span className="tahoe-live-dot" aria-hidden="true" />
              <span className="font-semibold text-[var(--fl-accent)]">
                <span className="sm:hidden">Hôm nay</span>
                <span className="hidden sm:inline">{getGentleGreeting()}</span>
              </span>
              <span className="hidden opacity-40 sm:inline" aria-hidden="true">·</span>
              <span className="hidden font-mono font-semibold text-[var(--fl-ink)] sm:inline">{currentCefr}</span>
              <span className="opacity-40" aria-hidden="true">·</span>
              <span className="inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-300">
                <Calendar className="h-3 w-3" />
                <CountUpNumber value={profile?.streak_days ?? 0} suffix=" ngày" />
              </span>
              <span className="font-mono font-semibold text-[var(--fl-ink)]">
                · <CountUpNumber value={profile?.xp ?? 0} suffix=" XP" />
              </span>
            </div>

            <WordStagger
              as="h1"
              text={`Không gian học tập của ${getSafeLearnerName(profile)}`}
              className="tahoe-hero-title text-[24px] leading-[1.16] font-bold tracking-[-0.032em] [text-wrap:balance] sm:text-[32px] sm:leading-[1.14]"
            />
            <p className="max-w-xl text-[13px] leading-[1.45] text-[var(--fl-muted)] sm:text-[14px] sm:leading-relaxed">
              Học đều đặn theo nhịp độ thoải mái của riêng bạn — không áp lực điểm số hay đồng hồ đếm ngược.
            </p>
          </div>

          <div className="space-y-2.5 sm:space-y-3">
            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center sm:gap-2.5">
              <MagneticGlassButton
                variant="primary"
                size="md"
                onClick={() => onNavigate('roadmap')}
                data-testid="home-continue-learning-btn"
                className="min-h-[42px] whitespace-nowrap !px-3 !text-[12.5px] sm:!px-4 sm:!text-sm"
              >
                <Play className="h-3.5 w-3.5 shrink-0" />
                <span className="sm:hidden">Tiếp tục học</span>
                <span className="hidden sm:inline">Tiếp tục học ngay</span>
                <ArrowRight className="hidden h-3.5 w-3.5 sm:inline" />
              </MagneticGlassButton>
              <MagneticGlassButton
                variant="glass"
                size="md"
                onClick={() => onNavigate('roadmap', 'tab=placement')}
                className="min-h-[42px] whitespace-nowrap !px-3 !text-[12.5px] sm:!px-4 sm:!text-sm"
              >
                <Compass className="h-3.5 w-3.5 shrink-0 text-[var(--fl-accent)]" />
                <span className="sm:hidden">{hasCefr ? 'Đánh giá lại' : 'Đầu vào'}</span>
                <span className="hidden sm:inline">{hasCefr ? 'Đánh giá lại' : 'Kiểm tra đầu vào'}</span>
              </MagneticGlassButton>
            </div>

            <div className="space-y-1.5 pt-0.5 sm:pt-1">
              <LiquidSegmentedControl<AgeProfile>
                options={ageTrackOptions}
                value={ageProfile}
                onChange={setAgeProfile}
                layoutId="home-age-tab-pill"
                ariaLabel="Chọn hồ sơ độ tuổi"
                size="sm"
                wrap={false}
                className="w-full sm:w-auto"
                buttonClassName="flex-1 sm:flex-none"
              />
              <p className="text-[11px] leading-snug text-[var(--fl-soft)]">
                {AGE_PROFILE_META[ageProfile].desc}
              </p>
            </div>
          </div>
        </LiquidGlassCard>

        {/* Right Widget: CEFR Scale + 7-Day Activity */}
        <ScrollRevealBlock delay={0.05} className="lg:col-span-5">
          <LiquidGlassCard
            id="zopa-personal-progress"
            dataTilt="soft"
            sheen
            className="flex h-full flex-col justify-center gap-4 !rounded-[24px] p-4 sm:gap-6 sm:p-6"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-[13.5px] font-bold tracking-[-0.01em] text-[var(--fl-ink)]">
                  Khung năng lực CEFR
                </h2>
                <span className="rounded-full bg-[var(--fl-accent-soft)] px-2.5 py-0.5 font-mono text-[11px] font-bold text-[var(--fl-accent)]">
                  {hasCefr ? `Hiện tại: ${currentCefr}` : 'Chưa đánh giá'}
                </span>
              </div>
              <div className="mt-3.5 grid grid-cols-6 gap-1.5" aria-label="Thanh cấp độ CEFR">
                {CEFR_ORDER.map((lvl, idx) => {
                  const reached = cefrIdx >= 0 && idx <= cefrIdx;
                  const isCurrent = cefrIdx >= 0 && idx === cefrIdx;
                  return (
                    <div key={lvl} className="space-y-1 text-center">
                      <div
                        className={`h-2 rounded-full transition-colors ${
                          isCurrent
                            ? 'bg-[var(--fl-accent)]'
                            : reached
                              ? 'bg-emerald-500/80 dark:bg-emerald-400/75'
                              : 'bg-slate-200/80 dark:bg-white/[0.08]'
                        }`}
                      />
                      <span
                        className={`block font-mono text-[10px] font-bold ${
                          isCurrent
                            ? 'text-[var(--fl-accent)]'
                            : 'text-[var(--fl-muted)]'
                        }`}
                      >
                        {lvl}
                      </span>
                    </div>
                  );
                })}
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onNavigate('roadmap', 'tab=placement')}
                  className={`inline-flex items-center gap-1 text-xs font-semibold text-[var(--fl-accent)] hover:underline ${FOCUS_RING}`}
                >
                  <span>{hasCefr ? 'Kiểm tra lại trình độ' : 'Kiểm tra trình độ đầu vào'}</span>
                  <ArrowRight className="h-3 w-3" />
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate('roadmap')}
                  className={`text-xs font-semibold text-[var(--fl-muted)] hover:text-[var(--fl-ink)] hover:underline ${FOCUS_RING}`}
                >
                  Lộ trình →
                </button>
              </div>
            </div>

            <div className="border-t border-[var(--fl-line)] pt-3.5">
              <div className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--fl-ink)]">
                  <Calendar className="h-3.5 w-3.5 text-[var(--fl-accent)]" />
                  Nhịp học 7 ngày qua
                </span>
                <span className="font-mono text-[11px] font-semibold text-[var(--fl-muted)]">
                  <CountUpNumber value={weeklyMinutes} suffix=" phút" />
                </span>
              </div>
              <div className="mt-2.5 grid grid-cols-7 gap-1 sm:gap-1.5">
                {activityPills.map((pill) => (
                  <div
                    key={pill.key}
                    title={`${pill.key}: ${pill.minutes} phút`}
                    className={`flex flex-col items-center rounded-[13px] border px-0.5 py-1.5 text-center transition-colors sm:rounded-xl sm:px-1 sm:py-2 ${
                      pill.active
                        ? 'border-emerald-300/70 bg-emerald-50/80 text-emerald-800 dark:border-emerald-700/60 dark:bg-emerald-950/45 dark:text-emerald-200'
                        : pill.isToday
                          ? 'border-blue-300/80 bg-[var(--fl-accent-soft)] text-[var(--fl-accent)]'
                          : 'border-[var(--fl-line)] bg-white/55 text-[var(--fl-muted)] dark:bg-white/[0.04]'
                    }`}
                  >
                    <span className="text-[10px] font-bold">{pill.label}</span>
                    <span className="mt-0.5 font-mono text-[10px]">
                      {pill.minutes > 0 ? `${pill.minutes}p` : '0p'}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </LiquidGlassCard>
        </ScrollRevealBlock>
      </div>

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50/90 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Row 2: Resume Feature Card (7 cols) + macOS Control Center 2x2 Launchpad (5 cols) */}
      {loading && !data ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12" aria-label="Đang tải bảng điều khiển">
          <div className="aurora-glass min-h-[200px] rounded-[18px] p-6 lg:col-span-7 space-y-3">
            <div className="zopa-skeleton h-5 w-44" />
            <div className="zopa-skeleton h-8 w-3/4" />
            <div className="zopa-skeleton h-4 w-full" />
            <div className="zopa-skeleton mt-4 h-10 w-44 rounded-full" />
          </div>
          <div className="aurora-glass min-h-[200px] rounded-[18px] p-6 lg:col-span-5 space-y-3">
            <div className="zopa-skeleton h-5 w-32" />
            <div className="grid grid-cols-2 gap-2.5">
              <div className="zopa-skeleton h-16 rounded-xl" />
              <div className="zopa-skeleton h-16 rounded-xl" />
              <div className="zopa-skeleton h-16 rounded-xl" />
              <div className="zopa-skeleton h-16 rounded-xl" />
            </div>
          </div>
        </div>
      ) : (
      <div className="grid grid-cols-1 gap-3 sm:gap-4 lg:grid-cols-12">
        {/* Continue Learning (App Store Today tint glass card) */}
        <ScrollRevealBlock className="lg:col-span-7">
          <div
            id="zopa-continue-learning"
            data-liquid=""
            data-tilt="soft"
            className="macos-feature-tint liquid-glass relative flex h-full flex-col justify-between overflow-hidden rounded-[24px] p-4 sm:rounded-[22px] sm:p-6"
          >
            <span aria-hidden="true" className="zopa-sheen-bar" />
            <div className="relative space-y-2.5">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/70 bg-white/80 px-3 py-1 text-[11px] font-bold text-[var(--fl-accent)] dark:border-white/15 dark:bg-white/10">
                <Sparkles className="h-3.5 w-3.5" />
                {nextLesson.badge}
              </span>
              <MaskReveal>
                <h2 className="text-xl font-bold tracking-[-0.02em] text-[var(--fl-ink)] sm:text-2xl">
                  {nextLesson.title}
                </h2>
              </MaskReveal>
              <p className="max-w-xl text-sm leading-relaxed text-[var(--fl-muted)]">
                {nextLesson.subtitle}
              </p>
            </div>

            <div className="relative mt-5 flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => onNavigate(nextLesson.route, nextLesson.hashQuery)}
                className={`tahoe-cta-pill inline-flex min-h-[40px] items-center gap-2 rounded-full px-5 py-2 text-xs font-semibold text-white zopa-btn-press ${FOCUS_RING}`}
              >
                <Play className="h-3.5 w-3.5 fill-current" />
                <span>{nextLesson.cta}</span>
              </button>
              <button
                type="button"
                onClick={() =>
                  onNavigate(
                    nextLesson.secondaryRoute,
                    'secondaryQuery' in nextLesson ? nextLesson.secondaryQuery : undefined
                  )
                }
                className={`tahoe-orb-btn inline-flex min-h-[40px] items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold zopa-btn-press ${FOCUS_RING}`}
              >
                <span>{nextLesson.secondaryLabel}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </ScrollRevealBlock>

        {/* Control Center 2x2 Quick Launchpad */}
        <LiquidGlassCard dataTilt="soft" className="flex flex-col justify-between !rounded-[24px] p-4 sm:p-5 lg:col-span-5">
          <div className="mb-2.5 flex items-center justify-between sm:mb-3">
            <h2 className="text-[13.5px] font-bold tracking-[-0.01em] text-[var(--fl-ink)]">
              Khám phá nhanh
            </h2>
            <span className="text-[11px] font-medium text-[var(--fl-muted)]">Phân hệ chính</span>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:gap-2.5">
            {[
              { label: 'Đọc truyện', sub: 'Song ngữ & tra từ', route: 'stories' as const, icon: BookOpen, tone: 'is-sapphire' },
              { label: 'Nghe & xem', sub: 'Nhạc & Video', route: 'music' as const, icon: Headphones, tone: 'is-sky' },
              { label: 'Luyện đề', sub: 'IELTS · TOEIC · Aptis', route: 'ielts' as const, icon: Award, tone: 'is-cobalt' },
              { label: 'Trò chơi', sub: 'Phiêu lưu từ vựng', route: 'games' as const, icon: Gamepad2, tone: 'is-pearl' },
            ].map((tile) => {
              const TileIcon = tile.icon;
              return (
                <button
                  key={tile.label}
                  type="button"
                  data-liquid=""
                  onClick={() => onNavigate(tile.route)}
                  className={`group zopa-press-spring flex items-center gap-2.5 rounded-[16px] border border-[var(--fl-line)] bg-white/75 p-2.5 text-left transition hover:-translate-y-0.5 hover:border-blue-400/35 hover:bg-white hover:shadow-sm sm:gap-3 sm:p-3 dark:bg-white/[0.05] dark:hover:bg-white/[0.1] ${FOCUS_RING}`}
                >
                  <span className={`macos-dock-squircle ${tile.tone} !h-9 !w-9 shrink-0 !rounded-[10px]`}>
                    <TileIcon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <span className="block truncate text-xs font-bold text-[var(--fl-ink)]">{tile.label}</span>
                    <span className="block truncate text-[10.5px] text-[var(--fl-muted)]">{tile.sub}</span>
                  </div>
                </button>
              );
            })}
          </div>
        </LiquidGlassCard>
      </div>
      )}

      {showPlacementOnboarding && (
        <LiquidGlassCard
          data-testid="home-placement-onboarding-banner"
          className="flex flex-col justify-between gap-4 border-indigo-300/70 bg-gradient-to-r from-indigo-50/85 via-white/85 to-teal-50/75 p-4 sm:flex-row sm:items-center sm:p-5 dark:border-indigo-700/50 dark:from-indigo-950/45 dark:via-slate-900/70 dark:to-teal-950/35"
        >
          <div className="space-y-1">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/12 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-400/20 dark:text-indigo-200">
              <Sparkles className="h-3 w-3" />
              <span>Gợi ý khởi đầu nhẹ nhàng</span>
            </span>
            <h2 className="text-sm font-extrabold text-[var(--fl-ink)] sm:text-base">
              Bạn chưa đánh giá trình độ tiếng Anh — kiểm tra nhanh 5 phút để tạo lộ trình riêng nhé!
            </h2>
            <p className="text-xs text-[#505F7D] dark:text-slate-300">
              Không bắt buộc và không giới hạn thời gian — bạn có thể làm ngay hoặc bỏ qua để tự do khám phá.
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <MagneticGlassButton
              variant="ocean"
              size="sm"
              onClick={() => onNavigate('roadmap', 'tab=placement')}
              data-testid="home-onboarding-start-btn"
            >
              <span>Bắt đầu kiểm tra</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </MagneticGlassButton>
            <button
              type="button"
              onClick={() => {
                try {
                  localStorage.setItem('zopa_placement_onboarding_skipped', '1');
                } catch {
                  // ignore
                }
                setOnboardingSkipped(true);
              }}
              data-testid="home-onboarding-skip-btn"
              className={`rounded-xl border border-slate-200 bg-white/85 px-3.5 py-2 text-xs font-bold text-slate-600 hover:bg-white dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-300 ${FOCUS_RING}`}
            >
              Bỏ qua lúc này
            </button>
          </div>
        </LiquidGlassCard>
      )}

      {/* Row 3: Quick Daily Micro-Lesson (compact full-width macOS card) */}
      <LiquidGlassCard dataReveal className="p-4 sm:p-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--fl-accent)]">
              Luyện nhanh mỗi ngày
            </p>
            <h3 className="text-sm font-bold text-[var(--fl-ink)]">
              Chọn câu tự nhiên nhất trong giao tiếp:
            </h3>
            {quickQuizPick && (
              <p className="text-xs font-medium text-[var(--fl-muted)]">
                {quickQuizPick === 'yes'
                  ? 'Chính xác — trạng từ tần suất (usually) đứng trước động từ thường.'
                  : 'Thử lại — trong tiếng Anh, trạng từ tần suất đứng trước động từ thường (go).'}
              </p>
            )}
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:w-[52%] lg:shrink-0">
            <button
              type="button"
              onClick={() => setQuickQuizPick('yes')}
              className={`min-h-[42px] rounded-xl border px-3.5 py-2 text-left text-xs font-semibold transition ${FOCUS_RING} ${
                quickQuizPick === 'yes'
                  ? 'border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300'
                  : 'border-[var(--fl-line-strong)] bg-white/70 text-[var(--fl-ink)] hover:border-[var(--fl-accent)] dark:bg-white/[0.05]'
              }`}
            >
              I usually go to school by bus.
            </button>
            <button
              type="button"
              onClick={() => setQuickQuizPick('no')}
              className={`min-h-[42px] rounded-xl border px-3.5 py-2 text-left text-xs font-semibold transition ${FOCUS_RING} ${
                quickQuizPick === 'no'
                  ? 'border-rose-400 bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300'
                  : 'border-[var(--fl-line-strong)] bg-white/70 text-[var(--fl-ink)] hover:border-[var(--fl-accent)] dark:bg-white/[0.05]'
              }`}
            >
              I go usually to school by bus.
            </button>
          </div>
        </div>
      </LiquidGlassCard>

      {/* Recommendations Row (Gợi ý học tập) */}
      <section id="zopa-recommendations" className="space-y-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-base font-extrabold text-[#202C49] dark:text-white">
            Gợi ý học tập dành cho bạn
          </h2>
          <span className="text-xs font-medium text-[#52607D] dark:text-slate-400">
            Dựa trên tiến độ thực tế của bạn
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
          {recommendations.map((rec, idx) => {
            const Icon = rec.icon;
            return (
              <ScrollRevealBlock key={rec.id} delay={Math.min(idx * 0.04, 0.16)}>
                <LiquidGlassCard
                  interactive
                  sheen
                  dataTilt="soft"
                  onClick={() => onNavigate(rec.route, rec.hashQuery)}
                  className="flex h-full flex-col justify-between p-4"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-[10px] font-extrabold text-[#202C49] ring-1 ring-slate-200/70 dark:bg-slate-800/80 dark:text-slate-200 dark:ring-slate-700">
                        {rec.tag}
                      </span>
                      <Icon className={`h-4 w-4 ${rec.tintClass}`} />
                    </div>
                    <h3 className="mt-2.5 text-sm font-extrabold text-[#202C49] dark:text-white">
                      {rec.title}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-[#52607D] dark:text-slate-300">
                      {rec.desc}
                    </p>
                  </div>
                  <div className="mt-3 inline-flex items-center gap-1 text-xs font-bold text-indigo-600 dark:text-indigo-300">
                    <span>Mở ngay</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </div>
                </LiquidGlassCard>
              </ScrollRevealBlock>
            );
          })}
        </div>
      </section>

      {/* Main Split: Expandable Study Path (8 cols) | Mastery & Gentle Daily Goals (4 cols) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="space-y-3 lg:col-span-8" aria-label="Tiến trình khóa học">
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <h2 className="text-base font-extrabold text-[#202C49] dark:text-white">
              Chuỗi bài học theo thứ tự
            </h2>
            <span className="text-xs font-medium text-[#52607D] dark:text-slate-400">
              Bấm vào từng chặng để mở bài học chi tiết
            </span>
          </div>

          <div className="space-y-3">
            {timelineChapters.map((ch, idx) => {
              const Icon = ch.icon;
              const isOpen = openChapterId === ch.id;
              const panelId = `home-chapter-panel-${ch.id}`;
              return (
                <ScrollRevealBlock key={ch.id} delay={Math.min(idx * 0.04, 0.2)}>
                  <LiquidGlassCard interactive className="overflow-hidden">
                    <div
                      className={`flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between ${densityPad}`}
                    >
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-controls={panelId}
                        onClick={() => setOpenChapterId(isOpen ? '' : ch.id)}
                        className={`flex min-w-0 flex-1 items-center gap-3.5 rounded-xl text-left ${FOCUS_RING}`}
                      >
                        <div
                          className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-full ring-2 ${ch.circleClass}`}
                        >
                          <Icon className="h-5 w-5" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[11px] font-bold uppercase text-indigo-600 dark:text-indigo-400">
                              Chặng {ch.stepNumber}
                            </span>
                            <ChevronDown
                              className={`h-4 w-4 text-slate-400 transition-transform duration-200 ${
                                isOpen ? 'rotate-180' : ''
                              }`}
                            />
                          </div>
                          <h3 className="text-base font-extrabold text-[#202C49] dark:text-white">
                            {ch.title}
                          </h3>
                          <p className="mt-0.5 text-xs text-[#52607D] dark:text-slate-400">
                            {ch.subtitle}
                          </p>
                        </div>
                      </button>

                      <div className="flex shrink-0 items-center justify-between gap-3 sm:justify-end">
                        <div className="w-36 space-y-1.5">
                          <div className="flex items-center justify-between gap-2 font-mono text-[11px] text-[#52607D] dark:text-slate-400">
                            <span className="truncate">{ch.progressLabel}</span>
                            <span className="font-bold text-[#202C49] dark:text-slate-200">
                              {ch.progressPct}%
                            </span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                            <div
                              className="h-full rounded-full bg-emerald-500 transition-[width] duration-300 dark:bg-emerald-400"
                              style={{ width: `${Math.max(4, ch.progressPct)}%` }}
                            />
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => onNavigate(ch.route, ch.hashQuery)}
                          className={`inline-flex items-center gap-1 rounded-full bg-[#202C49] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-indigo-600 dark:bg-indigo-600 dark:hover:bg-indigo-500 zopa-btn-press ${FOCUS_RING}`}
                        >
                          <span>{ch.ctaLabel}</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <AccordionContent open={isOpen} id={panelId}>
                      <div className="border-t border-slate-200/60 bg-white/50 px-4 py-3.5 sm:px-5 dark:border-slate-800 dark:bg-slate-900/45">
                        <div className="space-y-2">
                          {ch.lessons.map((les, lesIdx) => (
                            <button
                              key={les.title}
                              type="button"
                              onClick={() => onNavigate(les.route, les.hashQuery)}
                              className={`surface-paper flex w-full items-center justify-between gap-3 rounded-xl px-3.5 py-2.5 text-left transition-all hover:border-indigo-400 dark:hover:border-indigo-500 zopa-btn-press ${FOCUS_RING}`}
                            >
                              <div className="flex min-w-0 items-center gap-3">
                                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-50 font-mono text-[11px] font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                                  {lesIdx + 1}
                                </span>
                                <div className="min-w-0">
                                  <p className="truncate text-sm font-bold text-[#202C49] dark:text-slate-100">
                                    {les.title}
                                  </p>
                                  <p className="truncate text-xs text-[#52607D] dark:text-slate-400">
                                    {les.meta}
                                  </p>
                                </div>
                              </div>
                              <ArrowRight className="h-4 w-4 shrink-0 text-slate-400" />
                            </button>
                          ))}
                        </div>
                      </div>
                    </AccordionContent>
                  </LiquidGlassCard>
                </ScrollRevealBlock>
              );
            })}
          </div>
        </section>

        {/* Right Column: Real Mastery + Gentle Daily Goals */}
        <aside className="space-y-5 lg:col-span-4">
          <ScrollRevealBlock delay={0.05}>
            <LiquidGlassCard className="space-y-4 p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-[#202C49] dark:text-white">
                  Mức độ làm chủ thực tế
                </h2>
                <button
                  type="button"
                  onClick={() => onNavigate('vocab_grammar', 'tab=srs')}
                  className={`text-xs font-bold text-indigo-600 hover:underline dark:text-indigo-300 ${FOCUS_RING}`}
                >
                  Ôn SRS →
                </button>
              </div>

              <div className="space-y-3 text-xs">
                {[
                  {
                    label: 'Thẻ từ vựng đã thành thạo',
                    val: `${srs.mastered} / ${srs.total_cards}`,
                    pct: srsMasteryPct,
                    bar: 'bg-emerald-500',
                  },
                  {
                    label: 'Lộ trình 30 ngày',
                    val: `${roadmapDone} / 30`,
                    pct: Math.round((roadmapDone / 30) * 100),
                    bar: 'bg-indigo-600 dark:bg-indigo-400',
                  },
                  {
                    label: 'Chuyên đề Ngữ pháp',
                    val: `${tracks.grammar_done} / 60`,
                    pct: Math.min(100, Math.round((tracks.grammar_done / 60) * 100)),
                    bar: 'bg-sky-500',
                  },
                ].map((row) => (
                  <div key={row.label} className="space-y-1.5">
                    <div className="flex items-center justify-between font-semibold">
                      <span className="text-[#52607D] dark:text-slate-300">{row.label}</span>
                      <span className="font-mono font-bold text-[#202C49] dark:text-white">
                        {row.val}
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-[width] duration-300 ${row.bar}`}
                        style={{ width: `${Math.min(100, row.pct)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-3 gap-2 border-t border-slate-200/70 pt-3 text-center dark:border-slate-800">
                <div className="rounded-xl bg-white/75 p-2.5 dark:bg-slate-800/60">
                  <p className="font-mono text-base font-extrabold text-amber-600 dark:text-amber-400">
                    <CountUpNumber value={srs.due_count} />
                  </p>
                  <p className="text-[11px] text-[#52607D] dark:text-slate-400">Đến hạn</p>
                </div>
                <div className="rounded-xl bg-white/75 p-2.5 dark:bg-slate-800/60">
                  <p className="font-mono text-base font-extrabold text-sky-600 dark:text-sky-400">
                    <CountUpNumber value={srs.learning} />
                  </p>
                  <p className="text-[11px] text-[#52607D] dark:text-slate-400">Đang học</p>
                </div>
                <div className="rounded-xl bg-white/75 p-2.5 dark:bg-slate-800/60">
                  <p className="font-mono text-base font-extrabold text-emerald-600 dark:text-emerald-400">
                    <CountUpNumber value={srs.reviewing} />
                  </p>
                  <p className="text-[11px] text-[#52607D] dark:text-slate-400">Đang ôn</p>
                </div>
              </div>
            </LiquidGlassCard>
          </ScrollRevealBlock>

          {/* Gentle Daily Goals (Finch style) */}
          <ScrollRevealBlock delay={0.1}>
            <LiquidGlassCard id="zopa-daily-goals" className="space-y-3.5 p-5">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-extrabold text-[#202C49] dark:text-white">
                    Mục tiêu hôm nay
                  </h2>
                  <p className="text-[11px] text-[#52607D] dark:text-slate-400">
                    Nhẹ nhàng hoàn thành theo sức mình
                  </p>
                </div>
                <AnimatedSkillRing
                  percent={dailyGoalPct}
                  size={48}
                  strokeWidth={5}
                  colorClass="text-emerald-500 dark:text-emerald-400"
                  label="Mục tiêu hôm nay"
                >
                  <span className="font-mono text-[10px] font-extrabold text-[#202C49] dark:text-white">
                    {questsCompleted}/{dailyQuests.length}
                  </span>
                </AnimatedSkillRing>
              </div>

              <div className="space-y-2.5">
                {dailyQuests.map((q) => {
                  const pct = Math.min(100, Math.round((q.progress / Math.max(1, q.target)) * 100));
                  return (
                    <div
                      key={q.id}
                      className="surface-paper rounded-xl p-3"
                    >
                      <div className="flex items-center justify-between gap-2 text-xs font-semibold">
                        <span className="flex items-center gap-2 text-[#202C49] dark:text-slate-100">
                          <CheckCircle2
                            className={`h-4 w-4 shrink-0 ${
                              q.done ? 'text-emerald-500' : 'text-slate-300 dark:text-slate-600'
                            }`}
                          />
                          {q.title_vi}
                        </span>
                        <span className="shrink-0 font-mono text-[11px] font-bold text-indigo-600 dark:text-indigo-400">
                          +{q.xp} XP
                        </span>
                      </div>
                      <div className="mt-2 flex items-center gap-2.5">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                          <div
                            className={`h-full rounded-full transition-[width] duration-300 ${
                              q.done ? 'bg-emerald-500' : 'bg-indigo-500'
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-[#52607D] dark:text-slate-400">
                          {q.progress}/{q.target}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </LiquidGlassCard>
          </ScrollRevealBlock>
        </aside>
      </div>
    </div>
  );
};
