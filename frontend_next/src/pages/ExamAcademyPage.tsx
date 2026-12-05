import React, { useCallback, useEffect, useMemo, useState } from 'react';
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
  Volume2,
} from 'lucide-react';
import { apiGet } from '../lib/api';
import { usePrefersReducedMotion } from '../lib/motion';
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
  { key: 'full_exam' as const, label: 'Đề đầy đủ' },
  { key: 'skill_component' as const, label: 'Bài thi kỹ năng' },
  { key: 'mini_or_part' as const, label: 'Đề rút gọn / Luyện phần' },
];

type TierFilterKey = '' | 'full_exam' | 'skill_component' | 'mini_or_part';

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

export const ExamAcademyPage: React.FC<ExamAcademyPageProps> = ({ examType }) => {
  const reducedMotion = usePrefersReducedMotion();
  const meta = EXAM_META[examType];
  const BannerIcon = meta.icon;

  const [allMatchingExams, setAllMatchingExams] = useState<ExamSummary[]>([]);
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

  const loadExams = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        exam_type: examType,
        page: '1',
        page_size: '200',
      });
      if (skillFilter) params.set('skill', skillFilter);
      if (variantFilter) params.set('exam_variant', variantFilter);
      if (cefrFilter) params.set('cefr', cefrFilter);
      if (query.trim()) params.set('q', query.trim());

      const first = await apiGet<{ exams?: ExamSummary[]; items?: ExamSummary[]; total?: number }>(
        `/api/exams?${params.toString()}`
      );
      let list = [...(first.exams || first.items || [])];
      const serverTotal = Number(first.total ?? list.length);
      if (serverTotal > list.length) {
        const extraPages = Math.min(5, Math.ceil(serverTotal / 200));
        for (let p = 2; p <= extraPages; p++) {
          const nextParams = new URLSearchParams(params);
          nextParams.set('page', String(p));
          const nxt = await apiGet<{ exams?: ExamSummary[]; items?: ExamSummary[] }>(
            `/api/exams?${nextParams.toString()}`
          );
          list = list.concat(nxt.exams || nxt.items || []);
        }
      }
      if (examType === 'TOEIC' && toeicSuiteFilter !== '') {
        list = list.filter((ex) => resolveToeicSuite(ex) === toeicSuiteFilter);
      }
      setAllMatchingExams(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách đề thi.');
    } finally {
      setLoading(false);
    }
  }, [examType, skillFilter, toeicSuiteFilter, variantFilter, cefrFilter, query]);

  const tierCounts = useMemo(() => {
    const counts = { full_exam: 0, skill_component: 0, mini_test: 0, part_practice: 0 };
    for (const ex of allMatchingExams) {
      const t = normalizeExamTier(ex.completeness_tier);
      counts[t] += 1;
    }
    return counts;
  }, [allMatchingExams]);

  const filteredExams = useMemo(() => {
    if (!tierFilter) return allMatchingExams;
    return allMatchingExams.filter((ex) => {
      const t = normalizeExamTier(ex.completeness_tier);
      if (tierFilter === 'mini_or_part') {
        return t === 'mini_test' || t === 'part_practice';
      }
      return t === tierFilter;
    });
  }, [allMatchingExams, tierFilter]);

  const total = filteredExams.length;
  const exams = useMemo(() => filteredExams.slice((page - 1) * 24, page * 24), [filteredExams, page]);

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
    const timer = window.setTimeout(() => {
      void loadExams();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadExams]);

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

  const totalPages = useMemo(() => Math.max(1, Math.ceil(total / 24)), [total]);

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
    <div className="space-y-5">
      {/* Top Banner tailored per Examination System */}
      <div className={`relative overflow-hidden rounded-3xl bg-gradient-to-r ${meta.gradient} p-6 text-white shadow-lg sm:p-8`}>
        <div className="relative z-10 flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              {examType === 'APTIS' ? (
                <span className="inline-flex items-center gap-2 rounded-full bg-white/95 px-3 py-0.5 text-xs font-black text-[#1d2d5c]">
                  <span className="grid grid-cols-2 gap-0.5" aria-hidden="true">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c]" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c]" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c]" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c]" />
                  </span>
                  BRITISH COUNCIL · <span className="text-[#e11d48]">Aptis</span>
                </span>
              ) : examType === 'TOEIC' ? (
                <span className="rounded-full bg-white/95 px-3 py-0.5 font-sans text-xs font-black text-[#0f2347]">
                  ETS · TOEIC
                </span>
              ) : examType === 'IELTS' ? (
                <span className="rounded-full bg-[#d11f35] px-3 py-0.5 font-sans text-xs font-black text-white shadow-sm">
                  IELTS
                </span>
              ) : (
                <span className="rounded-full bg-white/95 px-3 py-0.5 font-sans text-xs font-extrabold text-rose-700">
                  Cambridge English
                </span>
              )}
              <span className="rounded-full bg-white/20 px-3 py-0.5 font-mono text-xs font-bold backdrop-blur-sm">
                {meta.badge}
              </span>
            </div>
            <h1 className="text-xl font-extrabold tracking-tight sm:text-3xl">{meta.title}</h1>
            <p className="max-w-2xl text-xs text-white/90 sm:text-sm">{meta.subtitle}</p>
            <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 backdrop-blur-sm">
                <BookOpen className="h-3.5 w-3.5" />
                {allMatchingExams.length} bộ đề đã xác thực
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1 backdrop-blur-sm">
                Kỹ năng chuẩn: {tierCounts.skill_component}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1 backdrop-blur-sm">
                Mini Test / Part: {tierCounts.mini_test + tierCounts.part_practice}
              </span>
            </div>
          </div>
          <div className="hidden rounded-2xl bg-white/10 p-4 backdrop-blur-sm md:block">
            <BannerIcon className="h-14 w-14 text-white/90" />
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="aurora-glass space-y-3 rounded-2xl p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div
            role="tablist"
            aria-label="Lọc kỹ năng bài thi"
            className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1.5 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55"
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
                  className={`relative rounded-xl px-3.5 py-1.5 text-xs font-bold transition-colors ${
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
              className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55"
            >
              {TIER_FILTER_OPTIONS.map((opt) => {
                const active = tierFilter === opt.key;
                const optCount =
                  opt.key === ''
                    ? allMatchingExams.length
                    : opt.key === 'full_exam'
                      ? tierCounts.full_exam
                      : opt.key === 'skill_component'
                        ? tierCounts.skill_component
                        : tierCounts.mini_test + tierCounts.part_practice;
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
                    <span
                      className={`relative z-10 rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                        active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {optCount}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/90 px-3.5 py-2 text-[11px] text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/70 dark:text-slate-300">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono">
              <span className="font-sans font-bold text-slate-900 dark:text-white">
                Minh bạch dữ liệu ({examType}):
              </span>
              <span>
                Đề mô phỏng đầy đủ: <strong>{tierCounts.full_exam}</strong>
              </span>
              <span>
                Bài thi kỹ năng chuẩn: <strong>{tierCounts.skill_component}</strong>
              </span>
              <span>
                Đề rút gọn (Mini Test): <strong>{tierCounts.mini_test}</strong>
              </span>
              <span>
                Luyện theo phần: <strong>{tierCounts.part_practice}</strong>
              </span>
            </div>
            {tierCounts.full_exam === 0 && (
              <span className="text-[11px] font-medium text-amber-700 dark:text-amber-300">
                Hiện có 0 đề Full Mock tổng hợp; mọi đề rút gọn được gắn nhãn trung thực theo số câu thực tế.
              </span>
            )}
          </div>
        </div>

        {/* IELTS Academic vs General Training Track Separation */}
        {examType === 'IELTS' && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-200/80 pt-3 dark:border-slate-800">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Hệ thi IELTS:
            </span>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55">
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
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55">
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
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55">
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
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55">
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

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Catalog Grid */}
      {loading ? (
        <div className="zopa-card flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
          <span>Đang tải danh sách đề thi {examType}...</span>
        </div>
      ) : exams.length === 0 ? (
        <div className="zopa-card py-14 text-center text-sm text-slate-500 dark:text-slate-400">
          Không có bài thi nào khớp bộ lọc hiện tại.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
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
            const cleanTitle = sanitizeExamText(ex.title);
            const verifiedQuestions = ex.question_count ?? 0;
            const rawPart = ex.part ? sanitizeExamText(ex.part) : '';
            const cleanPart =
              examType === 'APTIS' && skLow === 'grammar_vocab'
                ? 'Section 1 Grammar · Section 2 Vocabulary'
                : rawPart;

            return (
              <div
                key={ex.id}
                className="surface-paper zopa-card-interactive flex flex-col justify-between gap-4 rounded-2xl p-4 shadow-xs sm:flex-row sm:items-center"
              >
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {ieltsTrack && (
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-[11px] font-extrabold ${
                          ieltsTrack === 'general-training'
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                            : 'border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300'
                        }`}
                      >
                        {ieltsTrack === 'general-training' ? 'General Training' : 'Academic'}
                      </span>
                    )}
                    {toeicSuite && (
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-extrabold ${
                          toeicSuite === 'sw'
                            ? 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300'
                            : 'bg-[#0f2347] text-white'
                        }`}
                      >
                        {toeicSuite === 'sw' ? 'ETS S&W' : 'ETS L&R'}
                      </span>
                    )}
                    {camBadge && (
                      <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-[11px] font-extrabold text-rose-700 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-300">
                        {camBadge}
                      </span>
                    )}
                    <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                      <SkillIcon className="h-3 w-3" />
                      {formatSkillLabel(ex.skill)}
                    </span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${tierBadge.cls}`}>
                      {tierBadge.label}
                    </span>
                    {ex.cefr && (
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        {ex.cefr}
                      </span>
                    )}
                    {ex.has_audio && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-cyan-50 px-2 py-0.5 text-[10px] font-bold text-cyan-700 dark:bg-cyan-950/60 dark:text-cyan-300">
                        <Volume2 className="h-3 w-3" />
                        Audio
                      </span>
                    )}
                    {attemptCount > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" />
                        Đã làm {attemptCount}x
                      </span>
                    )}
                  </div>

                  <h2 className="line-clamp-1 text-sm font-extrabold text-slate-900 dark:text-white">{cleanTitle}</h2>
                  <div className="flex flex-wrap items-center gap-3 font-mono text-xs text-slate-500 dark:text-slate-400">
                    <span>{verifiedQuestions} câu hỏi</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {ex.duration_mins} phút
                    </span>
                    {cleanPart && <span className="truncate">{cleanPart}</span>}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={isOpening}
                  onClick={() => void handleOpenExam(ex.id)}
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-extrabold uppercase tracking-wide text-slate-800 shadow-sm transition hover:border-indigo-500 hover:bg-indigo-600 hover:text-white disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-white dark:hover:bg-indigo-600"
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
