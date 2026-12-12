import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Award,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Clock,
  FileText,
  Headphones,
  Loader2,
  Mic,
  PenTool,
  Search,
  Shield,
  Sparkles,
  Volume2,
  Wand2,
} from 'lucide-react';
import { apiGet, apiPost, createAbortController } from '../lib/api';
import { usePrefersReducedMotion } from '../lib/motion';
import { loadStaticExamsCatalog } from '../lib/staticCatalog';
import { zopaBus } from '../lib/zopaBus';
import { ListeningRoom } from '../components/ListeningRoom';
import {
  normalizeExamTier,
  ReadingWritingRoom,
  resolveExamTierBadge,
  sanitizeExamText,
} from '../components/ReadingWritingRoom';
import { SpeakingRoom } from '../components/SpeakingRoom';
import type { ExamDetail, ExamSummary } from '../types';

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

export interface ExamAcademyPageProps {
  examType: 'IELTS' | 'TOEIC' | 'APTIS' | 'CAMBRIDGE';
}

const EXAM_META: Record<
  ExamAcademyPageProps['examType'],
  {
    title: string;
    subtitle: string;
    gradient: string;
    badge: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  IELTS: {
    title: 'Bộ đề Luyện thi IELTS Academic & General Training',
    subtitle:
      'Phòng thi mô phỏng chuẩn IDP: Split-pane có thanh kéo linh hoạt, bảng điều hướng Part 1–3, tách biệt rõ Academic & General Training.',
    gradient: 'from-blue-600 via-indigo-600 to-sky-600',
    badge: 'Band 4.0 – 9.0',
    icon: Award,
  },
  TOEIC: {
    title: 'ETS TOEIC · Listening & Reading / Speaking & Writing',
    subtitle:
      'Tách biệt chuẩn L&R (Part 1–7) và S&W: Part 1 ảnh thực tế không lặp trong đề, Part 2 không ảnh nhiễu, hỗ trợ Thi thật (Strict) & Luyện tập.',
    gradient: 'from-[#0f2347] via-[#163466] to-[#1e4a8a]',
    badge: 'ETS Format',
    icon: Briefcase,
  },
  APTIS: {
    title: 'British Council Aptis ESOL (A1–C)',
    subtitle:
      'Trọn bộ Core Grammar & Vocabulary (Section 1 Grammar · Section 2 Vocabulary 5 dạng bài) cùng 4 kỹ năng Listening, Reading, Speaking & Writing.',
    gradient: 'from-[#1d2d5c] via-indigo-800 to-[#be123c]',
    badge: 'Aptis ESOL',
    icon: Shield,
  },
  CAMBRIDGE: {
    title: 'Cambridge English (Starters • Movers • Flyers • A2 Key • B1 Preliminary)',
    subtitle:
      'Lộ trình Cambridge chuẩn quốc tế: Pre-A1 Starters, A1 Movers, A2 Flyers, A2 Key / A2 Key for Schools & B1 Preliminary.',
    gradient: 'from-rose-600 via-pink-600 to-amber-500',
    badge: 'Pre-A1 – B1',
    icon: Award,
  },
};

const SKILL_OPTIONS = [
  { key: '', label: 'Tất cả kỹ năng' },
  { key: 'listening', label: 'Listening' },
  { key: 'reading', label: 'Reading' },
  { key: 'reading_writing', label: 'Reading & Writing' },
  { key: 'writing', label: 'Writing' },
  { key: 'speaking', label: 'Speaking' },
  { key: 'grammar_vocab', label: 'Core Grammar & Vocab' },
  { key: 'mixed_full', label: 'Tổng hợp (Full)' },
];

const CAMBRIDGE_ROADMAP_STEPS = [
  { variant: '', label: 'Tất cả cấp độ', cefr: 'All' },
  { variant: 'pre-a1-starters', label: 'Pre-A1 Starters', cefr: 'Pre-A1' },
  { variant: 'a1-movers', label: 'A1 Movers', cefr: 'A1' },
  { variant: 'a2-flyers', label: 'A2 Flyers', cefr: 'A2' },
  { variant: 'a2-key', label: 'A2 Key', cefr: 'A2' },
  { variant: 'a2-key-schools', label: 'A2 Key for Schools', cefr: 'A2' },
  { variant: 'b1-preliminary', label: 'B1 Preliminary', cefr: 'B1' },
];

function resolveIeltsTrack(ex: ExamSummary): 'academic' | 'general-training' {
  const v = String(ex.exam_variant || ex.variant || '').toLowerCase();
  if (v === 'general-training' || v.includes('general')) return 'general-training';
  if (v === 'academic') return 'academic';
  const titleLow = `${ex.title || ''} ${ex.slug || ''}`.toLowerCase();
  if (titleLow.includes('general training') || titleLow.includes('general-training')) {
    return 'general-training';
  }
  return 'academic';
}

function resolveToeicSuite(ex: ExamSummary): 'sw' | 'lr' {
  const sk = String(ex.skill || '').toLowerCase();
  if (sk === 'speaking' || sk === 'writing') return 'sw';
  return 'lr';
}

function resolveCambridgeBadge(ex: ExamSummary): string {
  const v = String(ex.exam_variant || ex.variant || '').toLowerCase();
  if (v === 'pre-a1-starters') return 'Pre-A1 Starters';
  if (v === 'a1-movers') return 'A1 Movers';
  if (v === 'a2-flyers') return 'A2 Flyers';
  if (v === 'a2-key-schools' || v === 'a2-key-for-schools') return 'A2 Key for Schools';
  if (v === 'a2-key') return 'A2 Key';
  if (v === 'b1-preliminary') return 'B1 Preliminary';
  const t = String(ex.title || '').toLowerCase();
  if (t.includes('starters')) return 'Pre-A1 Starters';
  if (t.includes('movers')) return 'A1 Movers';
  if (t.includes('flyers')) return 'A2 Flyers';
  if (t.includes('for schools')) return 'A2 Key for Schools';
  if (t.includes('a2 key') || t.includes('ket')) return 'A2 Key';
  if (t.includes('b1') || t.includes('pet')) return 'B1 Preliminary';
  return 'Cambridge English';
}

const TIER_FILTER_OPTIONS = [
  { key: '' as const, label: 'Tất cả' },
  { key: 'full_exam' as const, label: 'Đề hoàn chỉnh (Full Mock)' },
  { key: 'skill_component' as const, label: 'Bài thi kỹ năng (Section)' },
  { key: 'mini_or_part' as const, label: 'Luyện từng phần / Mini Test' },
];

type TierFilterKey = '' | 'full_exam' | 'skill_component' | 'mini_or_part';

function resolveExamTaxonomyLabel(ex: ExamSummary): { label: string; cls: string } {
  const raw = String(
    (ex as Record<string, unknown>).taxonomy ||
      (ex as Record<string, unknown>).exam_format ||
      ''
  ).toLowerCase();
  const tier = normalizeExamTier(ex.completeness_tier);
  if (raw === 'official_sample' || (ex as Record<string, unknown>).is_official_sample) {
    return {
      label: 'Đề mẫu chính thức',
      cls: 'border-emerald-300 bg-emerald-50 text-[#24855c] dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300',
    };
  }
  if (raw === 'full_mock' || tier === 'full_exam') {
    return {
      label: 'Đề hoàn chỉnh (Full Mock)',
      cls: 'border-[#d5e3fc] bg-[#edf4ff] text-[#1761e6] dark:border-[#30425d] dark:bg-[#203a61] dark:text-[#a9c8ff]',
    };
  }
  if (raw === 'original_mock') {
    return {
      label: 'Đề tự biên soạn (Original)',
      cls: 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200',
    };
  }
  return {
    label: tier === 'skill_component' ? 'Bài thi kỹ năng' : 'Luyện theo phần',
    cls: 'border-[var(--line)] bg-[var(--bg)] text-[var(--muted)]',
  };
}

function formatSkillLabel(skill?: string): string {
  const s = String(skill || '').toLowerCase();
  if (s === 'grammar_vocab') return 'Core Grammar & Vocab';
  if (s === 'reading_writing') return 'Reading & Writing';
  if (s === 'mixed_full') return 'Tổng hợp nhiều kỹ năng';
  if (!s) return 'Skill';
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function isListeningExam(ex: { skill?: string; content?: { renderer?: string } }): boolean {
  const r = String(ex.content?.renderer || '').toLowerCase();
  const s = String(ex.skill || '').toLowerCase();
  return (
    r === 'aptis_listening_component' ||
    r === 'aptis_audio_drill' ||
    r === 'master_audio_drill' ||
    r === 'cambridge_listening' ||
    s === 'listening'
  );
}

function isSpeakingExam(ex: { skill?: string; content?: { renderer?: string } }): boolean {
  const r = String(ex.content?.renderer || '').toLowerCase();
  const s = String(ex.skill || '').toLowerCase();
  return (
    r === 'aptis_recorded_speaking' ||
    r === 'toeic_speaking_11' ||
    r === 'cambridge_speaking_sim' ||
    r === 'recorded_productive_practice' ||
    s === 'speaking'
  );
}

const PAGE_SIZE = 24;

export const ExamAcademyPage: React.FC<ExamAcademyPageProps> = ({ examType }) => {
  const reducedMotion = usePrefersReducedMotion();
  const meta = EXAM_META[examType];
  const BannerIcon = meta.icon;

  const [examsPageItems, setExamsPageItems] = useState<ExamSummary[]>([]);
  const [serverTotal, setServerTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [skillFilter, setSkillFilter] = useState('');
  const [tierFilter, setTierFilter] = useState<TierFilterKey>('');
  const [toeicSuiteFilter, setToeicSuiteFilter] = useState<'' | 'lr' | 'sw'>('');
  const [variantFilter, setVariantFilter] = useState('');
  const [cefrFilter, setCefrFilter] = useState('');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);

  const [openingId, setOpeningId] = useState<number | null>(null);
  const [activeExam, setActiveExam] = useState<ExamDetail | null>(null);
  const [discoverBusy, setDiscoverBusy] = useState(false);
  const [discoverList, setDiscoverList] = useState<
    Array<ExamSummary & { match_score?: number; reasons_vi?: string[] }>
  >([]);
  const [genOpen, setGenOpen] = useState(false);
  const [genSkill, setGenSkill] = useState<string>(() => (examType === 'TOEIC' ? 'writing' : 'reading'));
  const [genCefr, setGenCefr] = useState<string>('B1');
  const [genTopic, setGenTopic] = useState<string>('');
  const [genBusy, setGenBusy] = useState(false);

  const handleDiscoverStandardExams = async () => {
    if (discoverBusy) return;
    setDiscoverBusy(true);
    setError(null);
    try {
      const p = new URLSearchParams({ exam_type: examType, limit: '4' });
      if (skillFilter) p.set('skill', skillFilter);
      if (cefrFilter) p.set('cefr', cefrFilter);
      if (query.trim()) p.set('q', query.trim());
      const res = await apiGet<{ recommended?: Array<ExamSummary & { match_score?: number; reasons_vi?: string[] }> }>(
        `/api/exams/discover?${p.toString()}`
      );
      setDiscoverList(res.recommended || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tìm đề chuẩn lúc này.');
    } finally {
      setDiscoverBusy(false);
    }
  };

  const handleGenerateStandardExam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (genBusy) return;
    setGenBusy(true);
    setError(null);
    try {
      const res = await apiPost<{ ok?: boolean; exam?: ExamDetail }>('/api/exams/generate-standard', {
        exam_type: examType,
        skill: genSkill,
        cefr: genCefr,
        topic: genTopic.trim(),
        question_count: examType === 'TOEIC' && genSkill === 'writing' ? 8 : 5,
      });
      if (res?.exam?.id) {
        setGenOpen(false);
        await handleOpenExam(res.exam.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tự sinh đề chuẩn.');
    } finally {
      setGenBusy(false);
    }
  };

  const prefetchedIdsRef = useRef<Set<number>>(new Set());

  const prefetchExam = useCallback((examId: number) => {
    if (!examId || examId < 0 || prefetchedIdsRef.current.has(examId)) return;
    prefetchedIdsRef.current.add(examId);
    void apiGet<{ exam: ExamDetail }>(`/api/exams/${examId}?mode=strict`, { ttlMs: 120_000 }).catch(() => {});
  }, []);

  const filterStaticExams = useCallback(
    (catalog: ExamSummary[]): ExamSummary[] => {
      const qLow = query.trim().toLowerCase();
      return catalog.filter((ex) => {
        if (String(ex.exam_type || '').toUpperCase() !== examType) return false;
        if (skillFilter && String(ex.skill || '').toLowerCase() !== skillFilter.toLowerCase()) return false;
        if (variantFilter) {
          const vLow = variantFilter.toLowerCase();
          if (examType === 'IELTS' && (vLow === 'academic' || vLow === 'general-training')) {
            if (resolveIeltsTrack(ex) !== vLow) return false;
          } else if (String(ex.exam_variant || ex.variant || '').toLowerCase() !== vLow) {
            return false;
          }
        }
        if (cefrFilter) {
          const exCefr = String(ex.cefr || '').trim().toUpperCase();
          if (cefrFilter === 'UNCLASSIFIED') {
            if (exCefr !== '') return false;
          } else if (exCefr !== cefrFilter.toUpperCase()) {
            return false;
          }
        }
        if (examType === 'TOEIC' && toeicSuiteFilter !== '' && resolveToeicSuite(ex) !== toeicSuiteFilter) {
          return false;
        }
        if (tierFilter) {
          const normTier = normalizeExamTier(ex.completeness_tier);
          if (tierFilter === 'mini_or_part') {
            if (normTier !== 'mini_test' && normTier !== 'part_practice') return false;
          } else if (normTier !== tierFilter) {
            return false;
          }
        }
        if (qLow) {
          const blob = `${ex.title || ''} ${ex.subtitle_vi || ''} ${ex.part || ''} ${ex.slug || ''}`.toLowerCase();
          if (!blob.includes(qLow)) return false;
        }
        return true;
      });
    },
    [examType, skillFilter, tierFilter, toeicSuiteFilter, variantFilter, cefrFilter, query]
  );

  const loadExams = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    let liveResolved = false;
    let staticHydrated = false;

    void loadStaticExamsCatalog().then((catalog) => {
      if (signal?.aborted || liveResolved || !catalog.length) return;
      const filtered = filterStaticExams(catalog);
      staticHydrated = true;
      setServerTotal(filtered.length);
      setExamsPageItems(filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE));
      setLoading(false);
    });

    try {
      const needsClientCompositeFilter =
        tierFilter === 'mini_or_part' || (examType === 'TOEIC' && toeicSuiteFilter !== '');
      const params = new URLSearchParams({
        exam_type: examType,
        page: needsClientCompositeFilter ? '1' : String(page),
        page_size: needsClientCompositeFilter ? '120' : String(PAGE_SIZE),
      });
      if (skillFilter) params.set('skill', skillFilter);
      if (variantFilter) params.set('exam_variant', variantFilter);
      if (cefrFilter) params.set('cefr', cefrFilter);
      if (tierFilter === 'full_exam' || tierFilter === 'skill_component') {
        params.set('completeness_tier', tierFilter);
      }
      if (query.trim()) params.set('q', query.trim());

      const res = await apiGet<{ exams?: ExamSummary[]; items?: ExamSummary[]; total?: number }>(
        `/api/exams?${params.toString()}`,
        { signal }
      );
      if (signal?.aborted) return;
      liveResolved = true;

      let list = [...(res.exams || res.items || [])];
      if (examType === 'TOEIC' && toeicSuiteFilter !== '') {
        list = list.filter((ex) => resolveToeicSuite(ex) === toeicSuiteFilter);
      }
      if (tierFilter === 'mini_or_part') {
        list = list.filter((ex) => {
          const t = normalizeExamTier(ex.completeness_tier);
          return t === 'mini_test' || t === 'part_practice';
        });
      }

      if (needsClientCompositeFilter) {
        setServerTotal(list.length);
        setExamsPageItems(list.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE));
      } else {
        setServerTotal(Number(res.total ?? list.length));
        setExamsPageItems(list);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (!staticHydrated) {
        setError(err instanceof Error ? err.message : 'Không thể tải danh sách đề thi.');
      }
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [examType, page, skillFilter, tierFilter, toeicSuiteFilter, variantFilter, cefrFilter, query, filterStaticExams]);

  const tierCounts = useMemo(() => {
    const counts = { full_exam: 0, skill_component: 0, mini_test: 0, part_practice: 0 };
    for (const ex of examsPageItems) {
      const t = normalizeExamTier(ex.completeness_tier);
      counts[t] += 1;
    }
    return counts;
  }, [examsPageItems]);

  const total = serverTotal;
  const exams = examsPageItems;

  useEffect(() => {
    setActiveExam(null);
    zopaBus.setStrictExam(false);
    setPage(1);
    setSkillFilter('');
    setTierFilter('');
    setToeicSuiteFilter('');
    setVariantFilter('');
    setCefrFilter('');
    setQuery('');
  }, [examType]);

  useEffect(() => {
    const ctrl = createAbortController(true);
    if (!query.trim()) {
      void loadExams(ctrl.signal);
      return () => {
        ctrl.abort();
      };
    }
    const timer = window.setTimeout(() => {
      void loadExams(ctrl.signal);
    }, 120);
    return () => {
      window.clearTimeout(timer);
      ctrl.abort();
    };
  }, [loadExams, query]);

  const handleOpenExam = async (examId: number) => {
    setOpeningId(examId);
    setError(null);
    try {
      const res = await apiGet<{ exam: ExamDetail }>(`/api/exams/${examId}`);
      setActiveExam(res.exam);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể mở đề thi.');
    } finally {
      setOpeningId(null);
    }
  };

  const handleExitRoom = () => {
    zopaBus.setStrictExam(false);
    setActiveExam(null);
  };

  const totalPages = useMemo(() => Math.max(1, Math.ceil(total / PAGE_SIZE)), [total]);

  if (activeExam) {
    if (isListeningExam(activeExam)) {
      return (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-[#F5F7FC] dark:bg-[#0F172A]">
          <div className="mx-auto max-w-7xl px-3 py-4 sm:px-6">
            <ListeningRoom
              exam={activeExam}
              onExit={handleExitRoom}
              onSubmitted={() => void loadExams()}
            />
          </div>
        </div>
      );
    }
    if (isSpeakingExam(activeExam)) {
      return (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-[#F5F7FC] dark:bg-[#0F172A]">
          <div className="mx-auto max-w-6xl px-3 py-4 sm:px-6">
            <SpeakingRoom
              exam={activeExam}
              onExit={handleExitRoom}
              onSubmitted={() => void loadExams()}
            />
          </div>
        </div>
      );
    }
    return (
      <div className="fixed inset-0 z-50 overflow-y-auto bg-[#F5F7FC] dark:bg-[#0F172A]">
        <ReadingWritingRoom
          exam={activeExam}
          onExit={handleExitRoom}
          onSubmitted={() => void loadExams()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Clean Linear/Busuu Exam Header */}
      <div className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[var(--soft)] px-3 py-0.5 text-xs font-extrabold text-[var(--blue)]">
                {examType === 'APTIS'
                  ? 'British Council · Aptis'
                  : examType === 'TOEIC'
                    ? 'ETS · TOEIC'
                    : examType === 'IELTS'
                      ? 'IELTS'
                      : 'Cambridge English'}
              </span>
              <span className="rounded-full border border-[var(--line)] bg-[var(--bg)] px-2.5 py-0.5 font-mono text-xs font-bold text-[var(--muted)]">
                {meta.badge}
              </span>
            </div>
            <h1 className="text-xl font-extrabold tracking-tight text-[var(--ink)] sm:text-2xl">
              {meta.title}
            </h1>
            <p className="max-w-2xl text-xs text-[var(--muted)] sm:text-sm">{meta.subtitle}</p>
            <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-xs text-[var(--ink)]">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--bg)] px-2.5 py-1">
                <BookOpen className="h-3.5 w-3.5 text-[var(--blue)]" />
                {total} bộ đề khả dụng
              </span>
              <span className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] bg-[var(--bg)] px-2.5 py-1">
                Trang {page}/{totalPages}
              </span>
              <span className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] bg-[var(--bg)] px-2.5 py-1">
                Hiển thị: {exams.length} đề
              </span>
            </div>
          </div>
          <div className="hidden rounded-xl border border-[var(--line)] bg-[var(--soft)] p-3.5 md:block">
            <BannerIcon className="h-10 w-10 text-[var(--blue)]" />
          </div>
        </div>
      </div>

      {/* Linear Clean Toolbar & Filters */}
      <div className="space-y-3 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative min-w-0 flex-1">
            <div
              role="tablist"
              aria-label="Lọc kỹ năng bài thi"
              className="zopa-scroll-x no-scrollbar items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1.5 pr-8"
            >
            {SKILL_OPTIONS.map((sk) => {
              if (sk.key === 'grammar_vocab' && examType !== 'APTIS') return null;
              if (sk.key === 'reading_writing' && examType !== 'CAMBRIDGE') return null;
              if (sk.key === 'mixed_full' && examType === 'APTIS') return null;
              const active = skillFilter === sk.key;
              return (
                <button
                  key={sk.key || 'all'}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => {
                    setSkillFilter(sk.key);
                    setPage(1);
                  }}
                  className={`relative min-h-[40px] rounded-xl px-3.5 py-1.5 text-xs font-bold whitespace-nowrap transition-colors ${
                    active
                      ? 'text-white dark:text-slate-900'
                      : 'text-slate-700 hover:text-indigo-700 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {active && (
                    <LiquidTabPill
                      layoutId="exam-skill-liquid-pill"
                      reducedMotion={reducedMotion}
                      className="pointer-events-none absolute inset-0 rounded-xl bg-slate-900 shadow-sm dark:bg-white"
                    />
                  )}
                  <span className="relative z-10">{sk.label}</span>
                </button>
              );
            })}
            </div>
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-1 right-1 w-7 rounded-r-xl bg-gradient-to-l from-[var(--bg)] via-[var(--bg)]/70 to-transparent lg:hidden"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={cefrFilter}
              onChange={(e) => {
                setCefrFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Lọc CEFR"
              className="rounded-xl border border-slate-200 bg-white/85 px-3 py-2 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <option value="">Mọi trình độ</option>
              {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => (
                <option key={lvl} value={lvl}>
                  {lvl}
                </option>
              ))}
            </select>

            <div className="relative flex-1 sm:w-64">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
                placeholder="Tìm tên đề thi, chủ đề..."
                className="w-full rounded-xl border border-slate-200 bg-white/85 py-2 pl-9 pr-3 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
          </div>
        </div>

        {/* Completeness Tier Filter Pills & Honest Transparency Summary Bar */}
        <div className="space-y-2.5 border-t border-slate-200/80 pt-3 dark:border-slate-800">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Cấp độ đề thi:
            </span>
            <div
              role="tablist"
              aria-label="Lọc cấp độ hoàn chỉnh của đề thi"
              className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1"
            >
              {TIER_FILTER_OPTIONS.map((opt) => {
                const active = tierFilter === opt.key;
                const optCount =
                  opt.key === ''
                    ? total
                    : opt.key === 'full_exam'
                      ? tierCounts.full_exam
                      : opt.key === 'skill_component'
                        ? tierCounts.skill_component
                        : tierCounts.mini_test + tierCounts.part_practice;
                const showOptCount = opt.key === '' || tierFilter === opt.key;
                return (
                  <button
                    key={opt.key || 'all-tiers'}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => {
                      setTierFilter(opt.key);
                      setPage(1);
                    }}
                    className={`relative inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-indigo-700 dark:text-slate-200 dark:hover:text-white'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="exam-tier-liquid-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl border border-white/40 bg-gradient-to-r from-indigo-600 to-sky-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{opt.label}</span>
                    {showOptCount && (
                      <span
                        className={`relative z-10 rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                          active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                        }`}
                      >
                        {optCount}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/90 px-3.5 py-2 text-[11px] text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/70 dark:text-slate-300">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono">
              <span className="font-sans font-bold text-slate-900 dark:text-white">
                Trang {page}/{totalPages} ({exams.length}/{total} đề):
              </span>
              <span>
                Full Mock: <strong>{tierCounts.full_exam}</strong>
              </span>
              <span>
                Kỹ năng chuẩn: <strong>{tierCounts.skill_component}</strong>
              </span>
              <span>
                Mini Test: <strong>{tierCounts.mini_test}</strong>
              </span>
              <span>
                Luyện phần: <strong>{tierCounts.part_practice}</strong>
              </span>
            </div>
            <span className="text-[11px] font-medium text-slate-600 dark:text-slate-400">
              Hiển thị theo trang 24 đề · Nhãn minh bạch theo số câu thực tế.
            </span>
          </div>
        </div>

        {/* IELTS Academic vs General Training Track Separation */}
        {examType === 'IELTS' && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-200/80 pt-3 dark:border-slate-800">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Hệ thi IELTS:
            </span>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1">
              {[
                { key: '', label: 'Tất cả (Academic & General)' },
                { key: 'academic', label: 'Academic (Học thuật)' },
                { key: 'general-training', label: 'General Training (Tổng quát)' },
              ].map((trk) => {
                const active = variantFilter === trk.key;
                return (
                  <button
                    key={trk.key || 'all-tracks'}
                    type="button"
                    onClick={() => {
                      setVariantFilter(trk.key);
                      setPage(1);
                    }}
                    className={`relative rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                      active
                        ? 'text-white'
                        : 'text-slate-600 hover:text-indigo-700 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="exam-ielts-track-liquid-pill"
                        reducedMotion={reducedMotion}
                        className={`pointer-events-none absolute inset-0 rounded-xl shadow-sm ${
                          trk.key === 'general-training' ? 'bg-emerald-600' : 'bg-indigo-600'
                        }`}
                      />
                    )}
                    <span className="relative z-10">{trk.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* ETS TOEIC L&R (Part 1-7) vs Speaking & Writing (S&W) Separation */}
        {examType === 'TOEIC' && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-200/80 pt-3 dark:border-slate-800">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Phân hệ ETS TOEIC:
            </span>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1">
              {[
                { key: '' as const, label: 'Tất cả (L&R + S&W)' },
                { key: 'lr' as const, label: 'Listening & Reading (Part 1–7)' },
                { key: 'sw' as const, label: 'Speaking & Writing (S&W)' },
              ].map((suite) => {
                const active = toeicSuiteFilter === suite.key;
                return (
                  <button
                    key={suite.key || 'all-toeic'}
                    type="button"
                    onClick={() => {
                      setToeicSuiteFilter(suite.key);
                      setSkillFilter('');
                      setPage(1);
                    }}
                    className={`relative rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                      active
                        ? 'text-white'
                        : 'text-slate-600 hover:text-sky-700 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="exam-toeic-suite-liquid-pill"
                        reducedMotion={reducedMotion}
                        className={`pointer-events-none absolute inset-0 rounded-xl shadow-sm ${
                          suite.key === 'sw' ? 'bg-sky-700' : 'bg-[#0f2347]'
                        }`}
                      />
                    )}
                    <span className="relative z-10">{suite.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* British Council Aptis Core G&V + 4 Skills Quick Strip */}
        {examType === 'APTIS' && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-200/80 pt-3 dark:border-slate-800">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Cấu trúc Aptis ESOL:
            </span>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1">
              {[
                { key: 'grammar_vocab', label: 'Core · Grammar & Vocabulary (50 câu)' },
                { key: 'listening', label: 'Listening (Tối đa 2 lượt)' },
                { key: 'reading', label: 'Reading (4 Parts)' },
                { key: 'speaking', label: 'Speaking (4 Parts)' },
                { key: 'writing', label: 'Writing (4 Parts)' },
              ].map((item) => {
                const active = skillFilter === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => {
                      setSkillFilter(active ? '' : item.key);
                      setPage(1);
                    }}
                    className={`relative rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-rose-700 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="exam-aptis-strip-liquid-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-[#e11d48] shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Cambridge Young Learners -> A2 Key -> B1 Preliminary Roadmap */}
        {examType === 'CAMBRIDGE' && (
          <div className="space-y-2 border-t border-slate-200/80 pt-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Lộ trình Cambridge English:
              </span>
              <span className="text-[11px] text-slate-500 dark:text-slate-400">
                Pre-A1 Starters → A1 Movers → A2 Flyers → A2 Key / A2 Key for Schools → B1 Preliminary
              </span>
            </div>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-1">
              {CAMBRIDGE_ROADMAP_STEPS.map((st) => {
                const active = variantFilter === st.variant;
                return (
                  <button
                    key={st.variant || 'all-cam'}
                    type="button"
                    onClick={() => {
                      setVariantFilter(st.variant);
                      setPage(1);
                    }}
                    className={`relative inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-rose-700 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="exam-cambridge-step-liquid-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-rose-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{st.label}</span>
                    {st.cefr !== 'All' && (
                      <span
                        className={`relative z-10 rounded-md px-1.5 py-0.5 font-mono text-[10px] ${
                          active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300'
                        }`}
                      >
                        {st.cefr}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* Smart Standard Exam Discovery & Quality-Gated Generator */}
      <div className="rounded-2xl border border-indigo-200/80 bg-gradient-to-r from-indigo-50/75 via-white to-sky-50/75 p-4 dark:border-indigo-900/60 dark:from-indigo-950/35 dark:via-slate-900/80 dark:to-sky-950/30">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-extrabold text-indigo-700 dark:text-indigo-300">
              <Sparkles className="h-4 w-4" />
              <span>Tự tìm đề chuẩn &amp; Sinh đề mô phỏng qua kiểm định ({examType})</span>
            </div>
            <p className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-300">
              Tự động lọc bỏ đề lỗi/cách ly, ưu tiên đề khớp điểm yếu &amp; cấu trúc chính thức — hoặc tự biên soạn bộ đề mới 100% qua cổng kiểm định.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="discover-standard-exams-btn"
              disabled={discoverBusy}
              onClick={() => void handleDiscoverStandardExams()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-white px-3.5 py-2 text-xs font-bold text-indigo-700 shadow-sm hover:bg-indigo-50 disabled:opacity-60 dark:border-indigo-700 dark:bg-slate-800 dark:text-indigo-200"
            >
              {discoverBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
              <span>Gợi ý đề chuẩn cho tôi</span>
            </button>
            <button
              type="button"
              data-testid="toggle-generate-standard-exam-btn"
              onClick={() => setGenOpen((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white shadow-sm hover:bg-indigo-700"
            >
              <Wand2 className="h-3.5 w-3.5" />
              <span>Tự sinh đề chuẩn mới</span>
            </button>
          </div>
        </div>

        {genOpen && (
          <form onSubmit={handleGenerateStandardExam} className="mt-3 grid grid-cols-1 gap-2 border-t border-indigo-200/70 pt-3 sm:grid-cols-4 dark:border-indigo-800/60">
            <select
              value={genSkill}
              onChange={(e) => setGenSkill(e.target.value)}
              aria-label="Kỹ năng đề sinh"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
            >
              {examType === 'TOEIC' ? (
                <>
                  <option value="writing">Writing (ETS 8 Tasks)</option>
                  <option value="reading">Reading (Part 5 MCQ)</option>
                </>
              ) : examType === 'IELTS' ? (
                <option value="reading">Academic Reading (TFNG + MCQ)</option>
              ) : examType === 'APTIS' ? (
                <option value="grammar_vocab">Core Grammar &amp; Vocabulary</option>
              ) : (
                <option value="reading_writing">Reading &amp; Writing</option>
              )}
            </select>
            <select
              value={genCefr}
              onChange={(e) => setGenCefr(e.target.value)}
              aria-label="Trình độ CEFR"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
            >
              {['A1', 'A2', 'B1', 'B2', 'C1'].map((lv) => (
                <option key={lv} value={lv}>
                  Trình độ {lv}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={genTopic}
              onChange={(e) => setGenTopic(e.target.value)}
              placeholder="Chủ đề (tùy chọn, VD: Logistics)"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
            <button
              type="submit"
              disabled={genBusy}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              {genBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
              <span>Tạo &amp; Vào thi ngay</span>
            </button>
          </form>
        )}

        {discoverList.length > 0 && (
          <div className="mt-3 grid grid-cols-1 gap-2.5 border-t border-indigo-200/70 pt-3 sm:grid-cols-2 lg:grid-cols-4 dark:border-indigo-800/60">
            {discoverList.map((rec) => (
              <div
                key={`rec-${rec.id}`}
                className="flex flex-col justify-between rounded-xl border border-slate-200/80 bg-white/90 p-3 dark:border-slate-700 dark:bg-slate-900/80"
              >
                <div>
                  <div className="flex items-center justify-between gap-1 text-[10px] font-bold text-emerald-700 dark:text-emerald-300">
                    <span>{rec.reasons_vi?.[0] || 'Đạt chuẩn cấu trúc'}</span>
                    <span>{rec.question_count} câu</span>
                  </div>
                  <div className="mt-1 line-clamp-2 text-xs font-extrabold text-slate-900 dark:text-white">
                    {sanitizeExamText(rec.title)}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void handleOpenExam(rec.id)}
                  className="mt-2.5 inline-flex w-full items-center justify-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-600 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                >
                  <span>Làm đề này</span>
                  <ArrowRight className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Linear Clean Table */}
      {loading ? (
        <div className="zopa-card flex items-center justify-center gap-2 py-16 text-sm text-[var(--muted)]">
          <Loader2 className="h-5 w-5 animate-spin text-[var(--blue)]" />
          <span>Đang tải danh sách đề thi {examType}...</span>
        </div>
      ) : exams.length === 0 ? (
        <div className="zopa-card py-14 text-center text-sm text-[var(--muted)]">
          Không có bài thi nào khớp bộ lọc hiện tại.
        </div>
      ) : (
        <>
          {/* Mobile Exam Cards (< md) — zero horizontal table scrolling */}
          <div className="space-y-3 md:hidden">
            {exams.map((ex) => {
              const skLow = String(ex.skill || '').toLowerCase();
              const isOpening = openingId === ex.id;
              const cleanTitle = sanitizeExamText(ex.title);
              const tierBadge = resolveExamTierBadge(ex.completeness_tier);
              const verifiedQuestions =
                ex.question_count && ex.question_count > 0
                  ? ex.question_count
                  : skLow.includes('writing') || skLow.includes('speaking')
                    ? 1
                    : 0;
              return (
                <div
                  key={`mob-${ex.id}`}
                  onMouseEnter={() => prefetchExam(ex.id)}
                  onTouchStart={() => prefetchExam(ex.id)}
                  className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-bold text-sm leading-snug text-[var(--ink)]">{cleanTitle}</div>
                      {ex.part && (
                        <div className="mt-0.5 text-[11px] text-[var(--muted)]">{sanitizeExamText(ex.part)}</div>
                      )}
                    </div>
                    {ex.cefr && (
                      <span className="shrink-0 rounded bg-[var(--bg)] px-2 py-0.5 font-mono text-[11px] font-bold text-[var(--ink)]">
                        {ex.cefr}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="rounded-md border border-[var(--line)] bg-[var(--bg)] px-2 py-0.5 font-semibold text-[var(--ink)]">
                      {formatSkillLabel(ex.skill)}
                    </span>
                    <span className={`rounded-md px-2 py-0.5 font-semibold ${tierBadge.cls}`}>
                      {tierBadge.label}
                    </span>
                    <span className="font-mono text-[var(--muted)]">
                      {verifiedQuestions} câu · {ex.duration_mins}p
                    </span>
                  </div>
                  <button
                    type="button"
                    disabled={isOpening}
                    onClick={() => void handleOpenExam(ex.id)}
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-xl bg-[var(--blue)] px-4 py-2 text-xs font-bold text-white transition hover:brightness-110 disabled:opacity-60"
                  >
                    {isOpening ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        <span>Đang mở</span>
                      </>
                    ) : (
                      <>
                        <span>Vào làm bài</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </>
                    )}
                  </button>
                </div>
              );
            })}
          </div>

          {/* Desktop Linear Clean Table (>= md) */}
          <div className="hidden overflow-x-auto rounded-2xl border border-[var(--line)] bg-[var(--surface)] md:block">
          <table className="w-full min-w-[680px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--line)] bg-[var(--bg)] text-[11px] font-bold uppercase tracking-wider text-[var(--muted)]">
                <th className="px-4 py-3">Đề luyện</th>
                <th className="px-4 py-3">Thành phần &amp; Phân loại</th>
                <th className="px-4 py-3">Thông số</th>
                <th className="px-4 py-3 text-right">Hành động</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {exams.map((ex) => {
                const skLow = String(ex.skill || '').toLowerCase();
                const SkillIcon = skLow.includes('listening')
                  ? Headphones
                  : skLow.includes('speaking')
                    ? Mic
                    : skLow.includes('writing')
                      ? PenTool
                      : FileText;
                const isOpening = openingId === ex.id;
                const attemptCount = Number((ex as { attempt_count?: number }).attempt_count || 0);
                const ieltsTrack = examType === 'IELTS' ? resolveIeltsTrack(ex) : null;
                const toeicSuite = examType === 'TOEIC' ? resolveToeicSuite(ex) : null;
                const camBadge = examType === 'CAMBRIDGE' ? resolveCambridgeBadge(ex) : null;
                const tierBadge = resolveExamTierBadge(ex.completeness_tier);
                const taxonomyBadge = resolveExamTaxonomyLabel(ex);
                const cleanTitle = sanitizeExamText(ex.title);
                const verifiedQuestions =
                  ex.question_count && ex.question_count > 0
                    ? ex.question_count
                    : skLow.includes('writing') || skLow.includes('speaking')
                      ? 1
                      : 0;
                const rawPart = ex.part ? sanitizeExamText(ex.part) : '';
                const cleanPart =
                  examType === 'APTIS' && skLow === 'grammar_vocab'
                    ? 'Section 1 Grammar · Section 2 Vocabulary'
                    : rawPart;

                return (
                  <tr
                    key={ex.id}
                    onMouseEnter={() => prefetchExam(ex.id)}
                    onTouchStart={() => prefetchExam(ex.id)}
                    className="transition-colors hover:bg-[var(--bg)]/60"
                  >
                    <td className="px-4 py-3.5 align-middle">
                      <div className="font-bold text-sm text-[var(--ink)]">{cleanTitle}</div>
                      {cleanPart && (
                        <div className="mt-0.5 text-[11px] text-[var(--muted)]">{cleanPart}</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 align-middle">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {ieltsTrack && (
                          <span className="rounded-md border border-[var(--line)] bg-[var(--soft)] px-2 py-0.5 text-[11px] font-bold text-[var(--blue)]">
                            {ieltsTrack === 'general-training' ? 'General Training' : 'Academic'}
                          </span>
                        )}
                        {toeicSuite && (
                          <span className="rounded-md bg-[#12233f] px-2 py-0.5 text-[11px] font-bold text-white">
                            {toeicSuite === 'sw' ? 'ETS S&W' : 'ETS L&R'}
                          </span>
                        )}
                        {camBadge && (
                          <span className="rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-bold text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300">
                            {camBadge}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--bg)] px-2 py-0.5 text-[11px] font-semibold text-[var(--ink)]">
                          <SkillIcon className="h-3 w-3 text-[var(--blue)]" />
                          {formatSkillLabel(ex.skill)}
                        </span>
                        <span className={`rounded-md border px-2 py-0.5 text-[10px] font-bold ${taxonomyBadge.cls}`}>
                          {taxonomyBadge.label}
                        </span>
                        <span className={`rounded-md px-2 py-0.5 text-[10px] font-semibold ${tierBadge.cls}`}>
                          {tierBadge.label}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 align-middle font-mono text-[11px] text-[var(--muted)]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span>{verifiedQuestions} câu</span>
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {ex.duration_mins}p
                        </span>
                        {ex.cefr && (
                          <span className="rounded bg-[var(--bg)] px-1.5 py-0.5 font-bold text-[var(--ink)]">
                            {ex.cefr}
                          </span>
                        )}
                        {ex.has_audio && (
                          <span className="inline-flex items-center gap-0.5 text-[var(--blue)]">
                            <Volume2 className="h-3 w-3" />
                            Audio
                          </span>
                        )}
                        {attemptCount > 0 && (
                          <span className="inline-flex items-center gap-0.5 text-[var(--green)]">
                            <CheckCircle2 className="h-3 w-3" />
                            {attemptCount}x
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right align-middle">
                      <button
                        type="button"
                        disabled={isOpening}
                        onClick={() => void handleOpenExam(ex.id)}
                        className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl bg-[var(--blue)] px-4 py-2 text-xs font-bold text-white transition hover:brightness-110 disabled:opacity-60"
                      >
                        {isOpening ? (
                          <>
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            <span>Đang mở</span>
                          </>
                        ) : (
                          <>
                            <span>Vào làm bài</span>
                            <ArrowRight className="h-3.5 w-3.5" />
                          </>
                        )}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        </>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            ← Trang trước
          </button>
          <span className="font-mono text-xs font-semibold text-slate-500">
            Trang {page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            Trang sau →
          </button>
        </div>
      )}
    </div>
  );
};

export default ExamAcademyPage;
