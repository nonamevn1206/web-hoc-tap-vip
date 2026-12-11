import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowLeft,
  ArrowLeftRight,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Check,
  CheckCircle2,
  Clock,
  Flag,
  Highlighter,
  Loader2,
  Printer,
  RotateCcw,
  Save,
  Send,
  Sparkles,
  Volume2,
  X,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import { ExamQuestionNavigatorSheet } from './ExamQuestionNavigatorSheet';
import { GlassSegmentedControl } from './glass';
import type { WritingStudioMode } from '../lib/writingDraftStore';
import {
  clearExamDraft,
  generateAttemptId,
  getTabInstanceId,
  loadExamDraft,
  makeExamDraftKey,
  makeLegacyExamDraftKey,
  saveExamDraftSync,
  type ExamDraftPayload,
} from '../lib/examDraftPersistence';
import { unifiedPlaybackCoordinator } from '../lib/mediaController';
import type { ExamDetail, ExamQuestion } from '../types';

const LazyGuidedWritingStudio = React.lazy(() => import('./GuidedWritingStudio'));

const LEARNER_BRACKET_PREFIX_RE =
  /\[(?:Aptis|IELTS|TOEIC|Cambridge|Grammar|Vocab|Vocabulary|Reading|Academic\s+Reading|Writing|Speaking|Listening|Part\s*\d+|Pre-A\d|A\d\s+(?:Key|Movers|Flyers)|B\d\s+Preliminary|Tuyển\s+sinh)[^\]]*\]\s*/gi;
const LEARNER_SCR_MARKER_RE = /(?:\(\s*)?\b(?:Scr|Screen)\s*\d+(?:\.\d+)?\b(?:\s*\))?[:\s-]*/gi;
const OFFICIAL_BRAND_RE = /\bOfficial\s+(TOEIC|IELTS|Cambridge|Aptis)\b/gi;
const APTIS_OFFICIAL_RE = /\bAptis\s+ESOL\s+Official\b/gi;

/** Client-side safety normalizer stripping internal authoring prefixes and screen tags. */
export function sanitizeExamText(raw: unknown): string {
  if (raw === null || raw === undefined) return '';
  const str = String(raw);
  if (!str.trim()) return str;
  const cleaned = str
    .replace(LEARNER_BRACKET_PREFIX_RE, '')
    .replace(LEARNER_SCR_MARKER_RE, ' ')
    .replace(OFFICIAL_BRAND_RE, '$1 Practice')
    .replace(APTIS_OFFICIAL_RE, 'Aptis ESOL Practice')
    .split('\n')
    .map((line) =>
      line
        .replace(/[ \t]{2,}/g, ' ')
        .replace(/\s+([.,!?;:])(?=\s|$|[)"'\]])/g, '$1')
        .trim()
    )
    .join('\n')
    .trim();
  return cleaned.replace(/^(\d+\.)\s+/, '$1 ');
}

export type ExamTierKey = 'full_exam' | 'skill_component' | 'mini_test' | 'part_practice';

export function normalizeExamTier(tier?: string): ExamTierKey {
  const t = String(tier || '').trim().toLowerCase();
  if (t === 'full_exam') return 'full_exam';
  if (t === 'skill_component' || t === 'component') return 'skill_component';
  if (t === 'mini_test') return 'mini_test';
  return 'part_practice';
}

export function resolveExamTierBadge(tier?: string): { key: ExamTierKey; label: string; cls: string } {
  const key = normalizeExamTier(tier);
  if (key === 'full_exam') {
    return {
      key,
      label: 'Đề mô phỏng đầy đủ',
      cls: 'bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    };
  }
  if (key === 'skill_component') {
    return {
      key,
      label: 'Bài thi kỹ năng chuẩn',
      cls: 'bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800',
    };
  }
  if (key === 'mini_test') {
    return {
      key,
      label: 'Đề rút gọn (Mini Test)',
      cls: 'bg-violet-50 text-violet-700 border border-violet-200 dark:bg-violet-950/60 dark:text-violet-300 dark:border-violet-800',
    };
  }
  return {
    key,
    label: 'Luyện theo phần',
    cls: 'bg-slate-100 text-slate-700 border border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
  };
}

interface ReadingWritingRoomProps {
  exam: ExamDetail;
  onExit: () => void;
  onSubmitted?: () => void;
}

type ErrorFeedbackItem =
  | string
  | {
      issue?: string;
      message_vi?: string;
      message?: string;
      explanation_vi?: string;
      matched?: string;
      replacement?: string;
    };

function safeDisplayText(val: unknown): string {
  if (val === null || val === undefined) return '';
  if (typeof val === 'string' || typeof val === 'number' || typeof val === 'boolean') {
    return String(val);
  }
  if (typeof val === 'object') {
    const obj = val as Record<string, unknown>;
    if (typeof obj.message_vi === 'string') return obj.message_vi;
    if (typeof obj.explanation_vi === 'string') return obj.explanation_vi;
    if (typeof obj.message === 'string') return obj.message;
    try {
      return JSON.stringify(val);
    } catch {
      return '';
    }
  }
  return '';
}

function formatErrorFeedbackItem(ef: ErrorFeedbackItem): string {
  if (typeof ef === 'string') return ef;
  if (!ef || typeof ef !== 'object') return safeDisplayText(ef);
  if (ef.matched && ef.replacement) {
    const desc = ef.explanation_vi || ef.message_vi || ef.message || '';
    return desc ? `${ef.matched} → ${ef.replacement}: ${desc}` : `${ef.matched} → ${ef.replacement}`;
  }
  const issueLabel = ef.issue && ef.issue !== 'none' ? ef.issue.replace(/_/g, ' ') : '';
  const msg = ef.message_vi || ef.message || ef.explanation_vi || '';
  return [issueLabel, msg].filter(Boolean).join(': ') || safeDisplayText(ef);
}

interface GradedItem {
  id: string;
  user_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation_vi?: string;
  evidence_id?: string;
  part?: string;
  word_count?: number;
  min_words?: number;
  band?: number;
  points?: number;
  possible?: number;
  rubric?: Record<string, number>;
  error_feedback?: ErrorFeedbackItem[];
  feedback_vi?: string;
}

interface RubricTaskFeedback {
  id?: string | number;
  part?: string;
  word_count?: number;
  min_words?: number;
  band?: number;
  points?: number;
  possible?: number;
  rubric?: Record<string, number>;
  error_feedback?: ErrorFeedbackItem[];
}

interface SubmitResponse {
  ok: boolean;
  score_raw: number | null;
  max_score: number | null;
  score_converted?: number | null;
  assessment_status?: string;
  item_results?: GradedItem[];
  rubric_feedback?: {
    overall_band?: number | null;
    cefr_estimate?: string;
    summary_vi?: string;
    tasks?: RubricTaskFeedback[];
  } | null;
}

interface AiEvalResponse {
  engine?: string;
  band_overall?: number;
  band_ta_tr?: number;
  band_cc?: number;
  band_lr?: number;
  band_gra?: number;
  examiner_summary_vi?: string;
  inline_errors?: Array<{ matched: string; replacement: string; explanation_vi: string }>;
  upgrades?: Array<{ original: string; upgraded: string; reason_vi: string }>;
}

interface ChartSpec {
  kind?: string;
  type?: string;
  title?: string;
  unit?: string;
  labels?: string[];
  categories?: string[];
  values?: number[];
  bars?: number[];
  line?: number[];
  bar_label?: string;
  line_label?: string;
  before_label?: string;
  after_label?: string;
  before_zones?: Array<{ name?: string; tone?: string }>;
  after_zones?: Array<{ name?: string; tone?: string }>;
  headers?: string[];
  rows?: Array<Array<string | number>>;
  series?: Array<{ name?: string; color?: string; data?: number[]; values?: number[] }>;
  datasets?: Array<{ name?: string; color?: string; data?: number[]; values?: number[] }>;
  nodes?: Array<{ x?: number; y?: number; label?: string; color?: string }>;
}

/** Parse JSON or Python-style single-quoted dict strings safely without eval. */
function parsePythonOrJsonSpec(raw: string): ChartSpec | null {
  const trimmed = raw.trim();
  if (!trimmed.startsWith('{') && !trimmed.startsWith('[')) return null;
  try {
    return JSON.parse(trimmed) as ChartSpec;
  } catch {
    // Convert Python-style single-quoted literals to JSON safely
    let out = '';
    let inSingle = false;
    let inDouble = false;
    let escaped = false;
    for (let i = 0; i < trimmed.length; i++) {
      const ch = trimmed[i];
      if (escaped) {
        if (inSingle && ch === "'") {
          out += "'";
        } else {
          out += '\\' + ch;
        }
        escaped = false;
        continue;
      }
      if (ch === '\\') {
        escaped = true;
        continue;
      }
      if (ch === "'" && !inDouble) {
        inSingle = !inSingle;
        out += '"';
        continue;
      }
      if (ch === '"' && !inSingle) {
        inDouble = !inDouble;
        out += '"';
        continue;
      }
      if (ch === '"' && inSingle) {
        out += '\\"';
        continue;
      }
      if (!inSingle && !inDouble) {
        if (trimmed.startsWith('True', i) && !/[A-Za-z0-9_]/.test(trimmed[i + 4] || '')) {
          out += 'true';
          i += 3;
          continue;
        }
        if (trimmed.startsWith('False', i) && !/[A-Za-z0-9_]/.test(trimmed[i + 5] || '')) {
          out += 'false';
          i += 4;
          continue;
        }
        if (trimmed.startsWith('None', i) && !/[A-Za-z0-9_]/.test(trimmed[i + 4] || '')) {
          out += 'null';
          i += 3;
          continue;
        }
      }
      out += ch;
    }
    try {
      return JSON.parse(out) as ChartSpec;
    } catch {
      return null;
    }
  }
}

function parseListLikeString(raw: unknown): string[] {
  if (Array.isArray(raw)) return raw.map((x) => String(x)).filter(Boolean);
  if (typeof raw !== 'string') return [];
  const trimmed = raw.trim();
  if (!trimmed) return [];
  if (trimmed.startsWith('[')) {
    const parsed = parsePythonOrJsonSpec(trimmed);
    if (Array.isArray(parsed)) return (parsed as unknown[]).map((x) => String(x)).filter(Boolean);
  }
  return trimmed
    .split(/\n|•/)
    .map((s) => s.trim())
    .filter(Boolean);
}

interface VocabLookupInfo {
  word: string;
  ipa?: string;
  ipa_uk?: string;
  ipa_us?: string;
  meaning_vi?: string;
  definition_en?: string;
}

function formatTimer(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function countWords(text: string): number {
  const matches = String(text || '').trim().match(/\S+/g);
  return matches ? matches.length : 0;
}

function resolveIeltsTrack(exam: ExamDetail): 'academic' | 'general-training' {
  const content = (exam.content || {}) as Record<string, unknown>;
  const v = String(exam.exam_variant || exam.variant || content.exam_variant || content.variant || '').toLowerCase();
  if (v === 'general-training' || v.includes('general')) return 'general-training';
  if (v === 'academic') return 'academic';
  const titleLow = `${exam.title || ''} ${exam.slug || ''}`.toLowerCase();
  if (titleLow.includes('general training') || titleLow.includes('general-training')) {
    return 'general-training';
  }
  return 'academic';
}

function resolveCambridgeLevelLabel(exam: ExamDetail): string {
  const content = (exam.content || {}) as Record<string, unknown>;
  const v = String(exam.exam_variant || exam.variant || content.exam_variant || content.variant || '').toLowerCase();
  if (v === 'pre-a1-starters') return 'Pre-A1 Starters';
  if (v === 'a1-movers') return 'A1 Movers';
  if (v === 'a2-flyers') return 'A2 Flyers';
  if (v === 'a2-key-schools' || v === 'a2-key-for-schools') return 'A2 Key for Schools';
  if (v === 'a2-key') return 'A2 Key';
  if (v === 'b1-preliminary') return 'B1 Preliminary';
  const t = String(exam.title || '').toLowerCase();
  if (t.includes('starters')) return 'Pre-A1 Starters';
  if (t.includes('movers')) return 'A1 Movers';
  if (t.includes('flyers')) return 'A2 Flyers';
  if (t.includes('for schools')) return 'A2 Key for Schools';
  if (t.includes('a2 key') || t.includes('ket')) return 'A2 Key';
  if (t.includes('b1') || t.includes('pet')) return 'B1 Preliminary';
  return 'Cambridge English';
}

const CAMBRIDGE_PART_LABELS: Record<string, string> = {
  '1': 'Part 1 · Short Messages',
  '2': 'Part 2 · Text Matching',
  '3': 'Part 3 · Reading MCQ',
  '4': 'Part 4 · Cloze MCQ',
  '5': 'Part 5 · Open Cloze',
  '6': 'Part 6 · Write an Email',
  '7': 'Part 7 · Picture Story',
};

const APTIS_VOCAB_SUBGROUPS = [
  { key: 'synonyms', label: 'Synonyms', title: 'Task 1 · Synonyms', desc: 'Chọn từ đồng nghĩa sát nghĩa nhất.' },
  { key: 'definitions', label: 'Definitions', title: 'Task 2 · Definitions', desc: 'Ghép từ phù hợp với định nghĩa.' },
  {
    key: 'sentence-completion',
    label: 'Sentence Completion',
    title: 'Task 3 · Sentence Completion',
    desc: 'Hoàn thành câu với từ vựng phù hợp ngữ cảnh.',
  },
  { key: 'collocations', label: 'Collocations', title: 'Task 4 · Collocations', desc: 'Chọn cụm kết hợp từ tự nhiên.' },
  { key: 'word-pairs', label: 'Word Pairs', title: 'Task 5 · Word Pairs', desc: 'Nhận diện cặp từ có liên hệ ngữ nghĩa.' },
] as const;

function resolveAptisVocabTaskIndex(q: ExamQuestion, posInVocab: number): number {
  const hint = `${String(q.task || '')} ${String(q.task_label || '')}`.toLowerCase();
  if (hint.includes('synonym')) return 0;
  if (hint.includes('definition')) return 1;
  if (hint.includes('sentence') || hint.includes('completion')) return 2;
  if (hint.includes('collocation')) return 3;
  if (hint.includes('pair') || hint.includes('contextual')) return 4;
  return Math.min(4, Math.floor(Math.max(0, posInVocab) / 5));
}

const SvgChartView: React.FC<{ spec: unknown }> = ({ spec }) => {
  if (!spec) return null;
  if (typeof spec === 'string' && spec.trim().startsWith('<svg')) {
    return (
      <div
        className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-3 text-slate-900"
        dangerouslySetInnerHTML={{ __html: spec }}
      />
    );
  }
  const parsedSpec = typeof spec === 'string' ? parsePythonOrJsonSpec(spec) : spec;
  if (!parsedSpec || typeof parsedSpec !== 'object') return null;

  const s = parsedSpec as ChartSpec;
  const chartType = String(s.kind || s.type || 'bar').toLowerCase();
  const palette = ['#4F46E5', '#059669', '#0284C7', '#D97706'];

  // Map Comparison (Before vs Today zones)
  if (chartType === 'map' && (Array.isArray(s.before_zones) || Array.isArray(s.after_zones))) {
    const toneCls = (tone?: string) => {
      switch (String(tone || '').toLowerCase()) {
        case 'indigo':
          return 'border-indigo-400/50 bg-indigo-500/20 text-indigo-100';
        case 'sky':
          return 'border-sky-400/50 bg-sky-500/20 text-sky-100';
        case 'emerald':
        case 'green':
          return 'border-emerald-400/50 bg-emerald-500/20 text-emerald-100';
        case 'teal':
          return 'border-teal-400/50 bg-teal-500/20 text-teal-100';
        case 'amber':
          return 'border-amber-400/50 bg-amber-500/20 text-amber-100';
        case 'purple':
          return 'border-purple-400/50 bg-purple-500/20 text-purple-100';
        default:
          return 'border-slate-500/50 bg-slate-700/40 text-slate-100';
      }
    };
    return (
      <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-900 p-4 text-slate-100">
        <div className="flex items-center justify-between text-xs font-bold">
          <span>{s.title || 'Site Plan Comparison'}</span>
          <span className="font-mono text-[10px] text-sky-400">N ↑ · E → · S ↓ · W ←</span>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="space-y-2 rounded-lg border border-slate-700 bg-slate-950/60 p-3">
            <div className="font-mono text-[11px] font-extrabold uppercase tracking-wider text-amber-300">
              {s.before_label || 'Before'}
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {(s.before_zones || []).map((z, i) => (
                <div key={i} className={`rounded-md border p-2 text-[11px] font-semibold ${toneCls(z.tone)}`}>
                  {z.name}
                </div>
              ))}
            </div>
          </div>
          <div className="space-y-2 rounded-lg border border-slate-700 bg-slate-950/60 p-3">
            <div className="font-mono text-[11px] font-extrabold uppercase tracking-wider text-emerald-300">
              {s.after_label || 'After'}
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {(s.after_zones || []).map((z, i) => (
                <div key={i} className={`rounded-md border p-2 text-[11px] font-semibold ${toneCls(z.tone)}`}>
                  {z.name}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (chartType === 'map' && Array.isArray(s.nodes)) {
    return (
      <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100">
        <div className="flex items-center justify-between text-xs font-bold">
          <span>{s.title || 'Facility Map'}</span>
          <span className="font-mono text-[10px] text-sky-600 dark:text-sky-400">N ↑ · E → · S ↓ · W ←</span>
        </div>
        <svg viewBox="0 0 100 100" className="max-h-60 w-full rounded-lg bg-slate-900">
          <rect x="6" y="6" width="88" height="88" rx="6" fill="none" stroke="rgba(148,163,184,0.3)" strokeWidth="0.8" />
          {s.nodes.map((n, idx) => (
            <g key={idx}>
              <line
                x1="50"
                y1="82"
                x2={Number(n.x || 50)}
                y2={Number(n.y || 50)}
                stroke="rgba(148,163,184,0.35)"
                strokeDasharray="2 2"
                strokeWidth="0.7"
              />
              <circle cx={Number(n.x || 50)} cy={Number(n.y || 50)} r="4.2" fill={n.color || '#4F46E5'} />
              <text
                x={Number(n.x || 50)}
                y={Math.max(8, Number(n.y || 50) - 6)}
                textAnchor="middle"
                fontSize="4.4"
                fill="#F8FAFC"
                fontWeight="600"
              >
                {n.label || ''}
              </text>
            </g>
          ))}
        </svg>
      </div>
    );
  }

  // Mixed Dual-Axis Bar + Line Chart
  if (chartType === 'mixed' && Array.isArray(s.bars) && Array.isArray(s.line)) {
    const labels = s.labels || s.categories || s.bars.map((_, i) => `#${i + 1}`);
    const maxBar = Math.max(1, ...s.bars) * 1.2;
    const maxLine = Math.max(1, ...s.line) * 1.15;
    const w = 480;
    const h = 215;
    const padL = 40;
    const padR = 44;
    const padT = 22;
    const padB = 28;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const groupW = plotW / Math.max(1, labels.length);
    const barW = Math.min(34, groupW * 0.48);
    const linePts = s.line.map((val, i) => {
      const x = padL + (i + 0.5) * groupW;
      const y = padT + plotH - (val / maxLine) * plotH;
      return { x, y, val };
    });

    return (
      <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-900 p-4 text-slate-100">
        {s.title && <div className="text-xs font-bold">{s.title}</div>}
        <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full">
          <line x1={padL} y1={padT} x2={padL} y2={padT + plotH} stroke="rgba(148,163,184,0.35)" />
          <line x1={w - padR} y1={padT} x2={w - padR} y2={padT + plotH} stroke="rgba(148,163,184,0.35)" />
          <line x1={padL} y1={padT + plotH} x2={w - padR} y2={padT + plotH} stroke="rgba(148,163,184,0.35)" />
          {s.bars.map((val, li) => {
            const bh = (val / maxBar) * plotH;
            const x = padL + li * groupW + (groupW - barW) / 2;
            const y = padT + plotH - bh;
            return (
              <g key={li}>
                <rect x={x} y={y} width={barW} height={bh} rx="4" fill="#38bdf8" opacity="0.85" />
                <text x={x + barW / 2} y={y - 5} textAnchor="middle" fontSize="9.5" fill="#bae6fd">
                  {val}
                </text>
              </g>
            );
          })}
          <polyline
            fill="none"
            stroke="#f59e0b"
            strokeWidth="2.8"
            points={linePts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')}
          />
          {linePts.map((p, idx) => (
            <g key={idx}>
              <circle cx={p.x} cy={p.y} r="4.2" fill="#f59e0b" />
              <text x={p.x} y={p.y - 8} textAnchor="middle" fontSize="9.5" fill="#fde68a" fontWeight="700">
                {p.val}
              </text>
            </g>
          ))}
          {labels.map((lb, i) => (
            <text
              key={i}
              x={padL + (i + 0.5) * groupW}
              y={h - 8}
              textAnchor="middle"
              fontSize="10"
              fill="#94A3B8"
            >
              {lb}
            </text>
          ))}
        </svg>
        <div className="flex flex-wrap gap-4 text-[11px] text-slate-300">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#38bdf8]" />
            <span>{s.bar_label || 'Bar'}</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#f59e0b]" />
            <span>{s.line_label || 'Line'}</span>
          </span>
        </div>
      </div>
    );
  }

  const labels = s.labels || s.categories || ['2015', '2018', '2021', '2024'];
  const rawSeries = s.series || s.datasets || [{ name: 'Value', data: s.values || [25, 42, 58, 74] }];
  const series = rawSeries.map((sr, idx) => ({
    name: sr.name || `Series ${idx + 1}`,
    color: sr.color || palette[idx % palette.length],
    data: sr.data || sr.values || [],
  }));
  const allVals = series.flatMap((sr) => sr.data);
  const maxVal = Math.max(10, ...allVals) * 1.15;
  const w = 480;
  const h = 210;
  const padL = 40;
  const padB = 28;
  const padT = 20;
  const padR = 16;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  return (
    <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-900 p-4 text-slate-100">
      {s.title && (
        <div className="flex items-center justify-between text-xs font-bold">
          <span>{s.title}</span>
          {s.unit && <span className="font-mono text-[10px] text-slate-400">Unit: {s.unit}</span>}
        </div>
      )}
      <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full">
        <line x1={padL} y1={padT} x2={padL} y2={padT + plotH} stroke="rgba(148,163,184,0.35)" />
        <line x1={padL} y1={padT + plotH} x2={w - padR} y2={padT + plotH} stroke="rgba(148,163,184,0.35)" />
        {chartType === 'line'
          ? series.map((sr, si) => {
              const pts = sr.data.map((val, i) => {
                const x = padL + (labels.length > 1 ? (i / (labels.length - 1)) * plotW : plotW / 2);
                const y = padT + plotH - (val / maxVal) * plotH;
                return { x, y, val };
              });
              return (
                <g key={si}>
                  <polyline
                    fill="none"
                    stroke={sr.color}
                    strokeWidth="3"
                    points={pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')}
                  />
                  {pts.map((p, idx) => (
                    <g key={idx}>
                      <circle cx={p.x} cy={p.y} r="4" fill={sr.color} />
                      <text x={p.x} y={p.y - 7} textAnchor="middle" fontSize="9.5" fill="#CBD5E1">
                        {p.val}
                      </text>
                    </g>
                  ))}
                </g>
              );
            })
          : labels.map((_, li) => {
              const groupW = plotW / Math.max(1, labels.length);
              const barW = Math.min(26, (groupW * 0.72) / Math.max(1, series.length));
              return series.map((sr, si) => {
                const val = Number(sr.data[li] || 0);
                const bh = (val / maxVal) * plotH;
                const x = padL + li * groupW + (groupW - barW * series.length) / 2 + si * barW;
                const y = padT + plotH - bh;
                return (
                  <g key={`${li}-${si}`}>
                    <rect x={x} y={y} width={Math.max(4, barW - 2)} height={bh} rx="3" fill={sr.color} />
                    <text x={x + barW / 2} y={y - 4} textAnchor="middle" fontSize="9" fill="#CBD5E1">
                      {val}
                    </text>
                  </g>
                );
              });
            })}
        {labels.map((lb, i) => {
          const x =
            chartType === 'line'
              ? padL + (labels.length > 1 ? (i / (labels.length - 1)) * plotW : plotW / 2)
              : padL + (i + 0.5) * (plotW / Math.max(1, labels.length));
          return (
            <text key={i} x={x} y={h - 8} textAnchor="middle" fontSize="10" fill="#94A3B8">
              {lb}
            </text>
          );
        })}
      </svg>
      <div className="flex flex-wrap gap-3 text-[11px] text-slate-300">
        {series.map((sr, idx) => (
          <span key={idx} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: sr.color }} />
            <span>{sr.name}</span>
          </span>
        ))}
      </div>
    </div>
  );
};

export const ReadingWritingRoom: React.FC<ReadingWritingRoomProps> = ({ exam: initialExam, onExit, onSubmitted }) => {
  const [liveExam, setLiveExam] = useState<ExamDetail | null>(null);
  const exam = liveExam && liveExam.id === initialExam.id ? liveExam : initialExam;
  const examType = String(exam.exam_type || '').toUpperCase();
  const isIelts = examType === 'IELTS';
  const isToeic = examType === 'TOEIC';
  const isAptis = examType === 'APTIS';
  const isCambridge = examType === 'CAMBRIDGE';
  const [guidedStudioMode, setGuidedStudioMode] = useState<WritingStudioMode | null>(null);
  const ieltsTrack = isIelts ? resolveIeltsTrack(exam) : null;
  const cambridgeLevel = isCambridge ? resolveCambridgeLevelLabel(exam) : '';
  const skill = String(exam.skill || '').toLowerCase();
  const content = (exam.content || {}) as Record<string, unknown>;
  const renderer = String(content.renderer || '').toLowerCase();
  const hasVerifiedStructureAudit = String(content.audit_status || '') === 'auto_audited_structure_passed';

  const isAptisGrammarVocab = useMemo(() => {
    if (!isAptis) return false;
    return (
      skill === 'grammar_vocab' ||
      renderer === 'aptis_core_groups' ||
      String(exam.slug || '').toLowerCase().includes('gv') ||
      (skill.includes('grammar') && skill.includes('vocab'))
    );
  }, [isAptis, skill, renderer, exam.slug]);

  const isWritingMode =
    (skill.includes('writing') &&
      !skill.includes('reading') &&
      renderer !== 'cambridge_a2_rw' &&
      renderer !== 'cambridge_b1') ||
    renderer === 'ielts_writing_pair' ||
    renderer === 'ielts_writing_single' ||
    renderer === 'aptis_writing_fields' ||
    renderer === 'toeic_writing_8' ||
    renderer === 'toeic_writing_fields';

  const questions = useMemo<ExamQuestion[]>(() => {
    const raw = Array.isArray(exam.questions) ? exam.questions : [];
    if (raw.length > 0) return raw;
    if (isWritingMode) {
      const rawTaskType = String(content.task_type || '').toLowerCase();
      const hasChart = Boolean(content.chart_spec || content.chart || content.visual_html);
      const isTask1 = rawTaskType.includes('1') || (!rawTaskType.includes('2') && hasChart);
      const inferredMinWords = isAptis ? 50 : isTask1 ? 150 : 250;
      const promptText = sanitizeExamText(
        content.prompt_en || content.prompt || exam.subtitle_vi || exam.title || ''
      );
      return [
        {
          id: isTask1 ? 'task1' : 'task2',
          number: isTask1 ? 1 : 2,
          part: isAptis ? 'Writing Task' : isTask1 ? 'Task 1' : 'Task 2',
          item_type: 'writing_prompt',
          task_type: rawTaskType || (isTask1 ? 'task1' : 'task2'),
          question: promptText,
          prompt_vi: sanitizeExamText(content.prompt_vi || ''),
          min_words: inferredMinWords,
          chart_spec: content.chart_spec || content.chart,
          guidance_minutes: exam.duration_mins || (isTask1 ? 20 : 40),
        } as ExamQuestion,
      ];
    }
    return [];
  }, [exam.questions, exam.subtitle_vi, exam.title, exam.duration_mins, isWritingMode, isAptis, content]);

  const cleanExamTitle = useMemo(() => sanitizeExamText(exam.title), [exam.title]);
  const tierBadge = useMemo(() => resolveExamTierBadge(exam.completeness_tier), [exam.completeness_tier]);
  const verifiedQuestionCount = Math.max(questions.length, Number(exam.question_count || 0));

  const hasMcqOrReorder = useMemo(
    () =>
      questions.some(
        (q) =>
          (Array.isArray(q.options) && q.options.length > 0) ||
          (Array.isArray(q.choices) && q.choices.length > 0) ||
          q.item_type === 'reorder'
      ),
    [questions]
  );

  const isPureWriting =
    (isWritingMode && !hasMcqOrReorder) ||
    renderer === 'ielts_writing_pair' ||
    renderer === 'ielts_writing_single' ||
    renderer === 'aptis_writing_fields' ||
    renderer === 'toeic_writing_8' ||
    renderer === 'toeic_writing_fields';

  // Group questions scientifically: Aptis G&V strictly uses 2 Official Sections (never Part 1..Part 30)
  const partGroups = useMemo(() => {
    if (isAptisGrammarVocab) {
      const sec1: number[] = [];
      const sec2: number[] = [];
      questions.forEach((q, idx) => {
        if (questions.length === 50) {
          if (idx < 25) sec1.push(idx);
          else sec2.push(idx);
        } else {
          const grpRaw = `${String(q.group || '')} ${String(q.part || '')}`.toLowerCase();
          const isVocab = grpRaw.includes('vocab') || (!grpRaw && idx >= Math.ceil(questions.length / 2));
          if (isVocab) sec2.push(idx);
          else sec1.push(idx);
        }
      });
      const out: Array<{ key: string; label: string; indices: number[] }> = [];
      if (sec1.length > 0) {
        out.push({
          key: 'sec1-grammar',
          label: `Section 1 · Grammar (${sec1.length} câu)`,
          indices: sec1,
        });
      }
      if (sec2.length > 0) {
        out.push({
          key: 'sec2-vocab',
          label: `Section 2 · Vocabulary (${sec2.length} câu)`,
          indices: sec2,
        });
      }
      return out.length > 0 ? out : [{ key: 'sec1-grammar', label: 'Section 1 · Grammar', indices: [] }];
    }

    const groups: Array<{ key: string; label: string; indices: number[] }> = [];
    const byKey = new Map<string, number[]>();
    questions.forEach((q, idx) => {
      const rawPart = q.part !== undefined && q.part !== null ? sanitizeExamText(q.part) : '';
      const key = rawPart.trim() || '1';
      if (!byKey.has(key)) byKey.set(key, []);
      byKey.get(key)!.push(idx);
    });
    for (const [k, indices] of byKey.entries()) {
      const label = /^(?:part|task|section)\b/i.test(k) ? k : `Part ${k}`;
      groups.push({ key: k, label, indices });
    }
    return groups;
  }, [isAptisGrammarVocab, questions]);

  const draftStorageKey = makeExamDraftKey('rw', exam.id);
  const legacyDraftKey = makeLegacyExamDraftKey('rw', exam.id);
  const defaultDurationSec = Math.max(60, (exam.duration_mins || 45) * 60);
  const initialDraft = useMemo(
    () => loadExamDraft(draftStorageKey, legacyDraftKey),
    [draftStorageKey, legacyDraftKey]
  );

  const attemptIdRef = useRef<string>(initialDraft?.attemptId || generateAttemptId());
  const [examMode, setExamMode] = useState<'strict' | 'practice'>('strict');
  const isStrictMode = examMode === 'strict';

  const [activePartKey, setActivePartKey] = useState<string>(() => {
    const savedPart = initialDraft?.activePartKey;
    if (savedPart && partGroups.some((g) => g.key === savedPart)) return savedPart;
    return partGroups[0]?.key || '1';
  });
  const [activeQuestionIdx, setActiveQuestionIdx] = useState<number>(() => {
    const savedIdx = initialDraft?.activeQuestionIdx;
    if (typeof savedIdx === 'number' && savedIdx >= 0 && savedIdx < Math.max(1, questions.length)) {
      return savedIdx;
    }
    return 0;
  });
  const [restoredDraftNotice, setRestoredDraftNotice] = useState<boolean>(() =>
    Boolean(
      initialDraft?.answers && Object.values(initialDraft.answers).some((v) => String(v || '').trim().length > 0)
    )
  );
  const [conflictDraft, setConflictDraft] = useState<ExamDraftPayload | null>(null);
  const [showModelGuide, setShowModelGuide] = useState<boolean>(false);
  const [answers, setAnswers] = useState<Record<string, string>>(() => initialDraft?.answers || {});
  const [reorderState, setReorderState] = useState<Record<string, string[]>>(() => {
    const init: Record<string, string[]> = {};
    questions.forEach((q, idx) => {
      const qid = String(q.id || `q${idx + 1}`);
      if (q.item_type === 'reorder' && Array.isArray(q.jumbled_sentences)) {
        const savedOrder = initialDraft?.reorderState?.[qid];
        init[qid] =
          Array.isArray(savedOrder) && savedOrder.length === q.jumbled_sentences.length
            ? savedOrder
            : (q.jumbled_sentences as string[]).map((s) => sanitizeExamText(s));
      }
    });
    return init;
  });
  const [flagged, setFlagged] = useState<Record<string, boolean>>(() => initialDraft?.flagged || {});
  const [lastSavedAt, setLastSavedAt] = useState<string>('');
  const [mobilePaneTab, setMobilePaneTab] = useState<'passage' | 'questions'>('passage');
  const passagePaneRef = useRef<HTMLElement | null>(null);
  const questionsPaneRef = useRef<HTMLElement | null>(null);
  const passageScrollPosRef = useRef<number>(0);
  const questionsScrollPosRef = useRef<number>(0);
  const mixedAudioRef = useRef<HTMLAudioElement | null>(null);
  const [activeRubric, setActiveRubric] = useState<'TA' | 'CC' | 'LR' | 'GR'>('TA');
  const [highlightedWords, setHighlightedWords] = useState<Record<string, string>>({});
  const [highlightColor, setHighlightColor] = useState<'amber' | 'emerald' | 'rose'>('amber');
  const [lookupWord, setLookupWord] = useState<VocabLookupInfo | null>(null);
  const [remainingSec, setRemainingSec] = useState<number>(() =>
    initialDraft?.remainingSec !== undefined ? initialDraft.remainingSec : defaultDurationSec
  );
  const [elapsedSec, setElapsedSec] = useState<number>(() => initialDraft?.elapsedSec ?? 0);
  const [aiEvalMap, setAiEvalMap] = useState<Record<string, AiEvalResponse>>({});
  const [aiBusyId, setAiBusyId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<SubmitResponse | null>(null);
  const [activeEvidenceId, setActiveEvidenceId] = useState<string>('');

  const [splitPct, setSplitPct] = useState<number>(50);
  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );
  const [isDraggingSplit, setIsDraggingSplit] = useState(false);
  const splitContainerRef = useRef<HTMLDivElement | null>(null);
  const cardRefs = useRef<Record<string, HTMLDivElement | null>>({});

  // Enforce Strict Exam Isolation via zopaBus + fetch mode-scoped exam payload when toggling
  useEffect(() => {
    zopaBus.setStrictExam(isStrictMode);
    return () => {
      zopaBus.setStrictExam(false);
    };
  }, [isStrictMode]);

  useEffect(() => {
    if (result) return;
    if (examMode === 'practice' && (!liveExam || liveExam.exam_mode !== 'practice')) {
      let cancelled = false;
      void apiGet<{ exam: ExamDetail }>(`/api/exams/${exam.id}?mode=practice`)
        .then((res) => {
          if (!cancelled && res?.exam) setLiveExam(res.exam);
        })
        .catch(() => {
          // keep current view if offline
        });
      return () => {
        cancelled = true;
      };
    }
  }, [examMode, exam.id, liveExam, result]);

  const draftSnapshotRef = useRef({
    answers,
    flagged,
    reorderState,
    activeQuestionIdx,
    activePartKey,
    remainingSec,
    elapsedSec,
  });
  draftSnapshotRef.current = {
    answers,
    flagged,
    reorderState,
    activeQuestionIdx,
    activePartKey,
    remainingSec,
    elapsedSec,
  };

  const flushDraftNow = useCallback(
    (overrides?: Partial<typeof draftSnapshotRef.current>) => {
      if (result) return;
      const snap = { ...draftSnapshotRef.current, ...overrides };
      draftSnapshotRef.current = snap;
      const hhmm = saveExamDraftSync(draftStorageKey, {
        attemptId: attemptIdRef.current,
        ...snap,
      });
      setLastSavedAt(hhmm);
    },
    [draftStorageKey, result]
  );

  // Sync draft + timer before unload/pagehide/unmount and detect cross-tab conflicts
  useEffect(() => {
    if (result) return;
    const handleUnload = () => flushDraftNow();
    const handleStorage = (ev: StorageEvent) => {
      if (ev.key !== draftStorageKey || !ev.newValue) return;
      try {
        const incoming = JSON.parse(ev.newValue) as ExamDraftPayload;
        if (incoming?.tabId && incoming.tabId !== getTabInstanceId()) {
          setConflictDraft(incoming);
        }
      } catch {
        // ignore
      }
    };
    window.addEventListener('beforeunload', handleUnload);
    window.addEventListener('pagehide', handleUnload);
    window.addEventListener('storage', handleStorage);
    return () => {
      window.removeEventListener('beforeunload', handleUnload);
      window.removeEventListener('pagehide', handleUnload);
      window.removeEventListener('storage', handleStorage);
    };
  }, [draftStorageKey, flushDraftNow, result]);

  useEffect(() => {
    const unregCoord = unifiedPlaybackCoordinator.register('rw-mixed-audio', () => {
      const a = mixedAudioRef.current;
      if (a && !a.paused) {
        try {
          a.pause();
        } catch {
          // ignore
        }
      }
    });
    return () => unregCoord();
  }, []);

  useEffect(() => {
    const onResize = () => setIsDesktop(window.innerWidth >= 1024);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  useEffect(() => {
    window.dispatchEvent(
      new CustomEvent('zopa:ota-busy', { detail: { key: 'exam_rw', busy: !result } })
    );
    return () => {
      window.dispatchEvent(
        new CustomEvent('zopa:ota-busy', { detail: { key: 'exam_rw', busy: false } })
      );
    };
  }, [result]);

  useEffect(() => {
    if (!isDraggingSplit) return;
    const onMove = (ev: PointerEvent) => {
      const box = splitContainerRef.current?.getBoundingClientRect();
      if (!box || box.width <= 0) return;
      const pct = ((ev.clientX - box.left) / box.width) * 100;
      setSplitPct(Math.max(28, Math.min(72, pct)));
    };
    const onUp = () => setIsDraggingSplit(false);
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, [isDraggingSplit]);

  useEffect(() => {
    if (result) return;
    const t = window.setInterval(() => {
      setElapsedSec((p) => p + 1);
      setRemainingSec((p) => {
        const nextRem = p > 0 ? p - 1 : 0;
        if (nextRem % 5 === 0) {
          flushDraftNow({ remainingSec: nextRem, elapsedSec: draftSnapshotRef.current.elapsedSec + 1 });
        }
        return nextRem;
      });
    }, 1000);
    return () => {
      window.clearInterval(t);
      flushDraftNow();
      zopaAudio.stopAll();
    };
  }, [exam.id, result, flushDraftNow]);

  // Clear floating study aids whenever entering Strict mode
  useEffect(() => {
    if (isStrictMode) {
      setLookupWord(null);
    }
  }, [isStrictMode]);

  // Normalize reading paragraphs
  const paragraphs = useMemo(() => {
    if (Array.isArray(content.paragraphs)) {
      return (content.paragraphs as Array<string | { id?: string; label?: string; text?: string }>)
        .map((p, idx) =>
          typeof p === 'string'
            ? {
                id: `p${idx + 1}`,
                label:
                  renderer === 'aptis_reading_parts'
                    ? idx === 0
                      ? 'Introduction'
                      : `Paragraph ${idx}`
                    : `Đoạn ${idx + 1}`,
                text: sanitizeExamText(p),
              }
            : {
                id: String(p.id || `p${idx + 1}`),
                label: sanitizeExamText(p.label || `Đoạn ${idx + 1}`),
                text: sanitizeExamText(p.text || ''),
              }
        )
        .filter((p) => p.text.trim().length > 0);
    }
    const single = sanitizeExamText(content.passage || content.text || content.article || '').trim();
    if (single) {
      return single
        .split(/\n{2,}/)
        .map((txt, idx) => ({
          id: `p${idx + 1}`,
          label: `Đoạn ${idx + 1}`,
          text: txt.trim(),
        }))
        .filter((p) => p.text.length > 0);
    }
    if (Array.isArray(content.passages)) {
      return (content.passages as Array<{ id?: string; title?: string; text?: string; paragraphs?: string[] }>)
        .map((ps, idx) => ({
          id: String(ps.id || `p${idx + 1}`),
          label: sanitizeExamText(ps.title || `Passage ${idx + 1}`),
          text: sanitizeExamText(ps.paragraphs ? ps.paragraphs.join('\n\n') : String(ps.text || '')),
        }))
        .filter((p) => p.text.trim().length > 0);
    }
    return [];
  }, [content, renderer]);

  const activePartIndex = useMemo(
    () => Math.max(0, partGroups.findIndex((g) => g.key === activePartKey)),
    [partGroups, activePartKey]
  );

  const displayedParagraphs = useMemo(() => {
    if (partGroups.length > 1 && paragraphs.length === partGroups.length) {
      const target = paragraphs[activePartIndex];
      return target ? [target] : paragraphs;
    }
    return paragraphs;
  }, [paragraphs, partGroups.length, activePartIndex]);

  const activeGroup = useMemo(
    () => partGroups.find((g) => g.key === activePartKey) || partGroups[0],
    [partGroups, activePartKey]
  );

  const visibleIndices = useMemo(() => {
    if (!activeGroup || partGroups.length <= 1) {
      return questions.map((_, i) => i);
    }
    return activeGroup.indices;
  }, [activeGroup, partGroups.length, questions]);

  const activeWritingQuestion = useMemo(() => {
    const safeIdx =
      activeQuestionIdx >= 0 && activeQuestionIdx < questions.length
        ? activeQuestionIdx
        : (visibleIndices[0] ?? 0);
    return questions[safeIdx];
  }, [activeQuestionIdx, visibleIndices, questions]);

  const cambridgePart7Storyboard = useMemo(() => {
    if (!isCambridge || activePartKey !== '7') return null;
    const found = visibleIndices
      .map((i) => questions[i])
      .find((q) => Boolean(q?.storyboard_svg));
    return found?.storyboard_svg ? String(found.storyboard_svg) : null;
  }, [isCambridge, activePartKey, visibleIndices, questions]);

  // Determine honestly whether an authentic reading passage / writing stimulus exists
  const hasCambridgeStimulus =
    renderer === 'cambridge_a2_rw' &&
    ((activePartKey === '1' && Boolean(content.part1_stimulus)) ||
      (activePartKey === '2' && Boolean(content.part2_stimulus)) ||
      (activePartKey === '3' && Boolean(content.part3_passage)) ||
      (activePartKey === '4' && Boolean(content.part4_passage)) ||
      (activePartKey === '5' && Boolean(content.part5_passage)) ||
      Boolean(cambridgePart7Storyboard));

  const hasAptisPeopleStimulus =
    renderer === 'aptis_reading_parts' && activePartKey === '3' && Boolean(content.people);

  const hasPassage =
    isWritingMode ||
    isPureWriting ||
    Boolean(content.visual_html) ||
    Boolean(content.chart_spec) ||
    Boolean(content.chart) ||
    hasCambridgeStimulus ||
    hasAptisPeopleStimulus ||
    displayedParagraphs.length > 0;

  const handleWordClick = async (rawToken: string) => {
    if (isStrictMode) return;
    const clean = rawToken.replace(/[^A-Za-z'-]/g, '');
    if (!clean || clean.length < 2) return;
    void zopaAudio.playWord(clean, 'UK');
    try {
      const info = await apiGet<VocabLookupInfo>(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      setLookupWord({ ...info, word: info.word || clean });
    } catch {
      setLookupWord({ word: clean, meaning_vi: 'Nhấn nghe phát âm từ điển.' });
    }
  };

  const renderClickableText = (text: string, paraKey: string) => {
    if (isStrictMode) {
      return <span>{text}</span>;
    }
    const tokens = String(text || '').split(/(\s+)/);
    return tokens.map((tok, idx) => {
      if (/^\s+$/.test(tok)) return tok;
      const key = `${paraKey}-${idx}`;
      const hl = highlightedWords[key];
      const hlClass =
        hl === 'amber'
          ? 'bg-amber-200/80 dark:bg-amber-500/30 rounded px-0.5'
          : hl === 'emerald'
            ? 'bg-emerald-200/80 dark:bg-emerald-500/30 rounded px-0.5'
            : hl === 'rose'
              ? 'bg-rose-200/80 dark:bg-rose-500/30 rounded px-0.5'
              : 'hover:bg-indigo-100/70 dark:hover:bg-indigo-900/40 rounded px-0.5';
      return (
        <span
          key={key}
          onClick={(e) => {
            if (e.altKey || e.shiftKey) {
              setHighlightedWords((prev) => {
                const next = { ...prev };
                if (next[key]) delete next[key];
                else next[key] = highlightColor;
                return next;
              });
            } else {
              void handleWordClick(tok);
            }
          }}
          className={`cursor-pointer ${hlClass}`}
          title="Bấm để tra từ · Shift+Click để tô sáng"
        >
          {tok}
        </span>
      );
    });
  };

  const handleReorderMove = (qid: string, idx: number, dir: -1 | 1) => {
    if (result) return;
    setReorderState((prev) => {
      const list = [...(prev[qid] || [])];
      const nextIdx = idx + dir;
      if (nextIdx < 0 || nextIdx >= list.length) return prev;
      [list[idx], list[nextIdx]] = [list[nextIdx], list[idx]];
      const nextAnswers = { ...draftSnapshotRef.current.answers, [qid]: list.join('|') };
      const nextReorder = { ...prev, [qid]: list };
      setAnswers(nextAnswers);
      flushDraftNow({ answers: nextAnswers, reorderState: nextReorder });
      return nextReorder;
    });
  };

  const handleAiEvaluateWriting = async (q: ExamQuestion, qid: string) => {
    if (isStrictMode && !result) return;
    const essay = (answers[qid] || '').trim();
    if (essay.length < 15) {
      setSubmitError('Hãy viết ít nhất vài câu tiếng Anh trước khi chấm AI Red-Pen!');
      return;
    }
    setAiBusyId(qid);
    setSubmitError(null);
    zopaBus.setAiState('thinking');
    try {
      const res = await apiPost<AiEvalResponse>('/api/ai/evaluate', {
        mode: 'writing',
        text: essay,
        task_type: String(q.task_type || (Number(q.number) === 1 ? 'task1' : 'task2')),
        prompt: sanitizeExamText(q.question || content.prompt_en || content.prompt || ''),
      });
      if (typeof res.band_overall === 'number' && res.band_overall > 0) {
        setAiEvalMap((prev) => ({ ...prev, [qid]: res }));
      } else {
        setSubmitError(
          res.examiner_summary_vi ||
            'Hệ thống AI trực tuyến đang bận; hãy bấm "Nộp bài" để chấm theo Rubric chuẩn.'
        );
      }
      zopaBus.emitEvent('ai_reply', { examId: exam.id, qid });
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Lỗi chấm bài AI.');
    } finally {
      setAiBusyId(null);
      zopaBus.setAiState('idle');
    }
  };

  const handleSubmit = async () => {
    if (submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      let currentAiMap = { ...aiEvalMap };
      if (isWritingMode && Object.keys(currentAiMap).length === 0) {
        const firstEssayEntry = questions.find((q, idx) => {
          const qid = String(q.id || `q${idx + 1}`);
          const opts = q.options || q.choices || [];
          return opts.length === 0 && (answers[qid] || '').trim().length >= 25;
        });
        if (firstEssayEntry) {
          const qIdx = questions.indexOf(firstEssayEntry);
          const qid = String(firstEssayEntry.id || `q${qIdx + 1}`);
          try {
            const evalRes = await apiPost<AiEvalResponse>('/api/ai/evaluate', {
              mode: 'writing',
              text: (answers[qid] || '').trim(),
              task_type: String(
                firstEssayEntry.task_type ||
                  content.task_type ||
                  (Number(firstEssayEntry.number) === 1 ? 'task1' : 'task2')
              ),
              prompt: sanitizeExamText(
                firstEssayEntry.question || content.prompt_en || content.prompt || ''
              ),
            });
            if (typeof evalRes.band_overall === 'number' && evalRes.band_overall > 0) {
              currentAiMap = { ...currentAiMap, [qid]: evalRes };
              setAiEvalMap(currentAiMap);
            }
          } catch {
            // Keep submit non-blocking if AI evaluator is unavailable
          }
        }
      }

      const validAiBand = Object.values(currentAiMap).find(
        (e) => typeof e.band_overall === 'number' && e.band_overall > 0
      )?.band_overall;
      const firstAiBand = typeof validAiBand === 'number' && validAiBand > 0 ? validAiBand : null;
      const combinedNotes = Object.values(answers).join('\n\n').trim();
      const res = await apiPost<SubmitResponse>(`/api/exams/${exam.id}/submit`, {
        answers,
        duration_sec: elapsedSec,
        ai_score: firstAiBand,
        notes: isWritingMode ? combinedNotes : '',
        merged_exam_ids: [],
        subset_ids: [],
        attempt_id: attemptIdRef.current,
      });
      setResult(res);
      setRestoredDraftNotice(false);
      setConflictDraft(null);
      clearExamDraft(draftStorageKey, legacyDraftKey);
      zopaBus.emitEvent('lesson_complete', {
        examId: exam.id,
        examType,
        skill,
        score: res.score_raw,
        max: res.max_score,
      });
      onSubmitted?.();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Lỗi nộp bài thi.');
    } finally {
      setSubmitting(false);
    }
  };

  const switchMobilePaneTab = useCallback(
    (next: 'passage' | 'questions') => {
      if (next === mobilePaneTab) return;
      if (mobilePaneTab === 'passage' && passagePaneRef.current) {
        passageScrollPosRef.current = passagePaneRef.current.scrollTop;
      } else if (mobilePaneTab === 'questions' && questionsPaneRef.current) {
        questionsScrollPosRef.current = questionsPaneRef.current.scrollTop;
      }
      setMobilePaneTab(next);
      window.requestAnimationFrame(() => {
        if (next === 'passage' && passagePaneRef.current) {
          passagePaneRef.current.scrollTop = passageScrollPosRef.current;
        } else if (next === 'questions' && questionsPaneRef.current) {
          questionsPaneRef.current.scrollTop = questionsScrollPosRef.current;
        }
      });
    },
    [mobilePaneTab]
  );

  const scrollToQuestion = useCallback(
    (qIdx: number, partKey?: string) => {
      const targetPart = partKey || partGroups.find((g) => g.indices.includes(qIdx))?.key;
      if (targetPart) setActivePartKey(targetPart);
      setActiveQuestionIdx(qIdx);
      flushDraftNow({ activeQuestionIdx: qIdx, activePartKey: targetPart || activePartKey });
      if (typeof window !== 'undefined' && window.innerWidth < 1024) {
        setMobilePaneTab('questions');
      }
      const q = questions[qIdx];
      const qid = String(q?.id || `q${qIdx + 1}`);
      window.setTimeout(() => {
        cardRefs.current[qid]?.scrollIntoView({ behavior: 'auto', block: 'center' });
      }, 30);
    },
    [partGroups, questions, flushDraftNow, activePartKey]
  );

  const handleSelectPart = (partKey: string) => {
    setActivePartKey(partKey);
    const grp = partGroups.find((g) => g.key === partKey);
    const nextIdx = grp && grp.indices.length > 0 ? grp.indices[0] : activeQuestionIdx;
    if (grp && grp.indices.length > 0) {
      setActiveQuestionIdx(nextIdx);
    }
    flushDraftNow({ activePartKey: partKey, activeQuestionIdx: nextIdx });
  };

  const answeredCount = questions.filter((q, idx) => {
    const qid = String(q.id || `q${idx + 1}`);
    return Boolean((answers[qid] || '').trim());
  }).length;

  const resultMap = useMemo(() => {
    const map = new Map<string, GradedItem>();
    for (const item of result?.item_results || []) {
      map.set(String(item.id), item);
    }
    return map;
  }, [result]);

  const rubricText: Record<'TA' | 'CC' | 'LR' | 'GR', string> = {
    TA: 'Task Achievement / Response: Trả lời đủ tất cả ý của đề, có Overview rõ (Task 1) hoặc quan điểm xuyên suốt (Task 2).',
    CC: 'Coherence & Cohesion: Chia đoạn mạch lạc, câu chủ đề rõ, sử dụng từ nối tự nhiên (However, Furthermore, Consequently).',
    LR: 'Lexical Resource: Paraphrase khéo léo, dùng collocations học thuật chính xác, tránh lặp từ.',
    GR: 'Grammatical Range & Accuracy: Kết hợp câu phức, mệnh đề quan hệ, câu điều kiện, ít lỗi ngữ pháp.',
  };

  const partStartNum = (visibleIndices[0] ?? 0) + 1;
  const partEndNum = (visibleIndices[visibleIndices.length - 1] ?? 0) + 1;

  // Distinct header styling per exam system (ETS TOEIC navy, IDP IELTS white/red, British Council Aptis coral, Cambridge clean)
  const headerClass = isToeic
    ? 'border-b border-[#1d3b6e] bg-[#0f2347] text-white'
    : 'border-b border-slate-200 bg-white text-slate-900 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100';

  let lastAptisVocabTaskIdx = -1;

  return (
    <div className="flex h-[100dvh] flex-col bg-[#F5F7FC] text-slate-900 lg:min-h-screen lg:h-auto dark:bg-[#0F172A] dark:text-slate-100">
      {/* Top Distraction-Free Exam Header tailored per Examination Board */}
      <header className={`sticky top-0 z-30 flex items-center justify-between gap-2 px-3 py-2 sm:px-4 ${headerClass}`}>
        <div className="flex min-w-0 flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => {
              zopaBus.setStrictExam(false);
              onExit();
            }}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold ${
              isToeic
                ? 'border-white/25 bg-white/10 text-white hover:bg-white/20'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
            }`}
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Thoát</span>
          </button>

          {isIelts ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-[#d11f35] px-2 py-0.5 font-sans text-xs font-black tracking-tight text-white">
                IELTS
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-extrabold ${
                  ieltsTrack === 'general-training'
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                    : 'border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300'
                }`}
              >
                {ieltsTrack === 'general-training' ? 'General Training' : 'Academic'}
              </span>
              <div className="hidden text-xs text-slate-600 sm:block dark:text-slate-300">
                <span className="font-semibold text-slate-900 dark:text-white">IDP Split-Pane</span>
                <span className="mx-1.5 text-slate-300">·</span>
                <span className="font-mono">{formatTimer(remainingSec)} remaining</span>
              </div>
            </div>
          ) : isToeic ? (
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <span className="rounded bg-white px-2 py-0.5 font-sans text-xs font-black tracking-tight text-[#0f2347]">
                ETS · TOEIC
              </span>
              <span className="rounded-full border border-sky-300/30 bg-sky-400/15 px-2.5 py-0.5 text-[11px] font-bold text-sky-100">
                {isPureWriting ? 'Speaking & Writing' : 'Listening & Reading'}
              </span>
              <h1 className="max-w-xs truncate text-sm font-bold text-white sm:max-w-md">{cleanExamTitle}</h1>
            </div>
          ) : isAptis ? (
            <div className="flex min-w-0 flex-wrap items-center gap-2.5">
              <div className="grid grid-cols-2 gap-0.5" aria-hidden="true">
                <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
              </div>
              <span className="text-[10px] font-black uppercase leading-none tracking-tight text-[#1d2d5c] dark:text-slate-200">
                BRITISH COUNCIL
              </span>
              <span className="text-base font-black tracking-tight text-[#e11d48]">Aptis</span>
              <span className="hidden truncate text-xs font-semibold text-slate-600 sm:inline dark:text-slate-300">
                · {isAptisGrammarVocab ? 'Core Grammar & Vocabulary' : cleanExamTitle}
              </span>
            </div>
          ) : (
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <span className="rounded-md bg-rose-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                {isCambridge ? cambridgeLevel : examType}
              </span>
              <h1 className="max-w-xs truncate text-sm font-bold text-slate-900 sm:max-w-md dark:text-white">
                {cleanExamTitle}
              </h1>
            </div>
          )}
          <span className={`hidden rounded-full px-2.5 py-0.5 text-[10px] font-bold sm:inline-flex ${tierBadge.cls}`}>
            {tierBadge.label}
          </span>
          <span
            data-testid="exam-verified-badge"
            className={`hidden rounded-full px-2 py-0.5 font-mono text-[10px] font-bold md:inline-flex ${
              isToeic
                ? 'bg-white/15 text-sky-100'
                : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
            }`}
          >
            {verifiedQuestionCount} câu{hasVerifiedStructureAudit ? ' · Đã kiểm tra cấu trúc' : ''}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Strict vs Practice Mode Toggle */}
          <div
            className={`inline-flex rounded-lg border p-0.5 text-[11px] font-bold ${
              isToeic
                ? 'border-white/20 bg-white/10'
                : 'border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-800'
            }`}
            role="group"
            aria-label="Chế độ phòng thi"
          >
            <button
              type="button"
              onClick={() => setExamMode('strict')}
              className={`rounded-md px-2.5 py-1 ${
                isStrictMode
                  ? isToeic
                    ? 'bg-white text-[#0f2347]'
                    : 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                  : isToeic
                    ? 'text-sky-100 hover:text-white'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300'
              }`}
            >
              Thi thật (Strict)
            </button>
            <button
              type="button"
              onClick={() => setExamMode('practice')}
              className={`rounded-md px-2.5 py-1 ${
                !isStrictMode
                  ? 'bg-indigo-600 text-white'
                  : isToeic
                    ? 'text-sky-100 hover:text-white'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300'
              }`}
            >
              Luyện tập (Practice)
            </button>
          </div>

          {!isPureWriting && !isStrictMode && hasPassage && (
            <div className="hidden items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-slate-700 sm:flex dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
              <Highlighter className="h-3.5 w-3.5 text-amber-500" />
              {(['amber', 'emerald', 'rose'] as const).map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setHighlightColor(c)}
                  className={`h-3.5 w-3.5 rounded-full border ${
                    c === 'amber' ? 'bg-amber-300' : c === 'emerald' ? 'bg-emerald-300' : 'bg-rose-300'
                  } ${highlightColor === c ? 'ring-2 ring-indigo-500' : 'opacity-70'}`}
                  title="Chọn màu Shift+Click tô sáng"
                />
              ))}
              {Object.keys(highlightedWords).length > 0 && (
                <button
                  type="button"
                  onClick={() => setHighlightedWords({})}
                  className="ml-1 text-[10px] font-bold text-slate-500 hover:text-rose-600"
                >
                  Xóa
                </button>
              )}
            </div>
          )}

          <span
            className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 font-mono text-xs font-bold ${
              isToeic
                ? 'border-white/20 bg-white/10 text-white'
                : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
            }`}
          >
            <Clock className="h-3.5 w-3.5 opacity-80" />
            {formatTimer(remainingSec)}
          </span>
        </div>
      </header>

      {isAptis && <div className="h-1 w-full bg-[#e11d48]" />}

      {/* Compact Context Strip */}
      <div className="hidden border-b border-slate-200 bg-[#f6f5f0] px-4 py-2 lg:block dark:border-slate-800 dark:bg-slate-900/90">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-extrabold text-slate-900 sm:text-sm dark:text-white">
              {activeGroup?.label || 'Part 1'}
              {isCambridge && CAMBRIDGE_PART_LABELS[activePartKey]
                ? ` — ${CAMBRIDGE_PART_LABELS[activePartKey].split('·')[1]?.trim()}`
                : ''}
            </span>
            <span className="hidden text-xs text-slate-500 sm:inline dark:text-slate-400">·</span>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              {isPureWriting
                ? 'Đọc kỹ yêu cầu đề bài bên trái và soạn bài viết hoàn chỉnh ở khung bên phải.'
                : isAptisGrammarVocab
                  ? activePartKey === 'sec1-grammar'
                    ? 'Hoàn thành 25 câu Ngữ pháp (Grammar).'
                    : 'Hoàn thành 25 câu Từ vựng theo 5 dạng bài chính thức.'
                  : hasPassage && questions.length > 0
                    ? `Đọc đoạn văn và trả lời câu hỏi ${partStartNum}–${partEndNum}.`
                    : `Hoàn thành các câu hỏi ${partStartNum}–${partEndNum}.`}
            </p>
          </div>
          {isAptisGrammarVocab && activePartKey === 'sec2-vocab' && (
            <div className="flex flex-wrap items-center gap-1">
              {APTIS_VOCAB_SUBGROUPS.map((sg, sIdx) => {
                const targetQIdx = visibleIndices[sIdx * 5];
                return (
                  <button
                    key={sg.key}
                    type="button"
                    disabled={targetQIdx === undefined}
                    onClick={() => targetQIdx !== undefined && scrollToQuestion(targetQIdx, 'sec2-vocab')}
                    className="rounded-full border border-rose-200 bg-white px-2.5 py-0.5 text-[10px] font-bold text-rose-700 hover:bg-rose-50 disabled:opacity-40 dark:border-rose-800 dark:bg-slate-800 dark:text-rose-300"
                  >
                    {sg.label}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* V26.3 Guided Writing Studio Mode Bar for IELTS Writing exams */}
      {isIelts && isWritingMode && (
        <div
          data-testid="ielts-writing-studio-bar"
          className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-200/80 bg-teal-50/70 px-3.5 py-2 text-xs dark:border-teal-800/70 dark:bg-teal-950/30"
        >
          <div className="flex items-center gap-2 font-bold text-teal-900 dark:text-teal-200">
            <Sparkles className="h-4 w-4 text-teal-600" />
            <span>Zopa Writing Studio (Chia đoạn & Khung cấu trúc tại chỗ):</span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ['template', 'Học theo mẫu'],
                ['guided', 'Luyện có hướng dẫn'],
                ['independent', 'Viết độc lập'],
                ['exam', 'Thi thử (Studio)'],
              ] as Array<[WritingStudioMode, string]>
            ).map(([mId, mLabel]) => (
              <button
                key={mId}
                type="button"
                onClick={() => setGuidedStudioMode(guidedStudioMode === mId ? null : mId)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                  guidedStudioMode === mId
                    ? 'bg-teal-600 text-white shadow-xs'
                    : 'border border-teal-200 bg-white text-teal-800 hover:bg-teal-100/70 dark:border-teal-800 dark:bg-slate-900 dark:text-teal-200'
                }`}
              >
                {mLabel}
              </button>
            ))}
            {guidedStudioMode && (
              <button
                type="button"
                onClick={() => setGuidedStudioMode(null)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                Về form thi chuẩn
              </button>
            )}
          </div>
        </div>
      )}

      {isIelts && isWritingMode && guidedStudioMode && (
        <div className="mx-4 mt-3">
          <React.Suspense
            fallback={
              <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" />
                Đang mở Writing Studio...
              </div>
            }
          >
            <LazyGuidedWritingStudio
              initialExamId={String(exam.id)}
              initialPrompt={sanitizeExamText(
                String(content.prompt_en || content.prompt || questions[0]?.question || exam.subtitle_vi || exam.title || '')
              )}
              initialPromptVi={sanitizeExamText(String(content.prompt_vi || ''))}
              initialTask={
                String(content.task_type || questions[0]?.task_type || '').toLowerCase().includes('1')
                  ? 'task1'
                  : 'task2'
              }
              initialMode={guidedStudioMode}
              initialDurationMins={exam.duration_mins || undefined}
              onExitExamMode={() => setGuidedStudioMode(null)}
            />
          </React.Suspense>
        </div>
      )}

      {/* Practice-only Word Dictionary Banner (strictly suppressed in Strict mode) */}
      {!isStrictMode && lookupWord && (
        <div className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs dark:border-indigo-800 dark:bg-indigo-950/60">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-extrabold text-indigo-900 dark:text-white">{lookupWord.word}</span>
            {(lookupWord.ipa || lookupWord.ipa_uk) && (
              <span className="font-mono text-indigo-700 dark:text-indigo-300">/{lookupWord.ipa || lookupWord.ipa_uk}/</span>
            )}
            <span className="text-slate-700 dark:text-slate-200">{lookupWord.meaning_vi || lookupWord.definition_en}</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void zopaAudio.playWord(lookupWord.word, 'UK')}
              className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-bold text-indigo-700 shadow-sm dark:bg-slate-800 dark:text-indigo-300"
            >
              <Volume2 className="h-3.5 w-3.5" />
              <span>Nghe</span>
            </button>
            <button type="button" onClick={() => setLookupWord(null)} className="text-slate-500 hover:text-slate-800">
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {conflictDraft && !result && (
        <div
          data-testid="exam-draft-conflict-banner"
          className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100"
        >
          <span className="font-semibold">
            Phát hiện tab khác vừa cập nhật bản nháp cho đề này. Chọn giữ bài đang gõ hoặc nạp bản từ tab kia:
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setConflictDraft(null);
                flushDraftNow();
              }}
              className="rounded-lg bg-amber-600 px-2.5 py-1 font-bold text-white hover:bg-amber-700"
            >
              Giữ bản đang gõ
            </button>
            <button
              type="button"
              onClick={() => {
                setAnswers(conflictDraft.answers || {});
                setFlagged(conflictDraft.flagged || {});
                if (typeof conflictDraft.remainingSec === 'number') setRemainingSec(conflictDraft.remainingSec);
                setConflictDraft(null);
              }}
              className="rounded-lg border border-amber-400 bg-white px-2.5 py-1 font-bold text-amber-900 hover:bg-amber-100 dark:bg-slate-900 dark:text-amber-100"
            >
              Nạp từ tab kia
            </button>
          </div>
        </div>
      )}

      {restoredDraftNotice && !result && (
        <div className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50 px-4 py-2 text-xs text-sky-800 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-200">
          <span className="font-semibold">
            Đã khôi phục bản nháp bài làm tự động từ lần truy cập trước.
          </span>
          <button
            type="button"
            onClick={() => setRestoredDraftNotice(false)}
            className="text-[11px] font-bold underline hover:no-underline"
          >
            Ẩn thông báo
          </button>
        </div>
      )}

      {submitError && (
        <div className="mx-4 mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {submitError}
        </div>
      )}

      {result && (() => {
        const isWritingResult =
          isWritingMode ||
          isPureWriting ||
          result.assessment_status === 'rubric_graded' ||
          Boolean(result.rubric_feedback);
        const rf = result.rubric_feedback;
        const overallBand = rf?.overall_band ?? result.score_converted ?? result.score_raw;
        return (
          <div className="mx-4 mt-3 space-y-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 dark:border-emerald-800 dark:bg-emerald-950/40">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <CheckCircle2 className="h-6 w-6 shrink-0 text-emerald-600 dark:text-emerald-400" />
                <div>
                  <div className="text-sm font-extrabold text-slate-900 dark:text-white">
                    {isWritingResult
                      ? safeDisplayText(rf?.summary_vi) ||
                        (overallBand !== null && overallBand !== undefined
                          ? `Band ${safeDisplayText(overallBand)} / ${safeDisplayText(result.max_score ?? 9)}${rf?.cefr_estimate ? ` · CEFR ${safeDisplayText(rf.cefr_estimate)}` : ''}`
                          : 'Đã nộp bài thi Writing (+50 XP)')
                      : result.score_raw !== null
                        ? `Kết quả: ${safeDisplayText(result.score_raw)}/${safeDisplayText(result.max_score ?? questions.length)} câu đúng`
                        : 'Đã nộp bài thi Writing / Tự luận (+50 XP)'}
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    {isWritingResult
                      ? isToeic
                        ? 'Xem nhận xét Rubric ước lượng theo từng phần ETS TOEIC Writing bên dưới (không phải điểm chính thức ETS).'
                        : 'Xem nhận xét Rubric TA / CC / LR / GR và gợi ý sửa lỗi tiếng Việt & tiếng Anh bên dưới.'
                      : 'Xem giải thích chi tiết từng câu bên dưới.'}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-bold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-700 dark:bg-slate-800 dark:text-emerald-200"
                >
                  <Printer className="h-3.5 w-3.5" />
                  <span>In / Lưu PDF</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setResult(null);
                    setAnswers({});
                    setFlagged({});
                    try {
                      localStorage.removeItem(draftStorageKey);
                    } catch {
                      // ignore
                    }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Làm lại</span>
                </button>
              </div>
            </div>

            {isWritingResult && rf?.tasks && rf.tasks.length > 0 && (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {rf.tasks.map((t, ti) => (
                  <div
                    key={String(t.id ?? ti)}
                    className="space-y-1.5 rounded-lg border border-emerald-200/80 bg-white/90 p-3 text-xs dark:border-emerald-800/70 dark:bg-slate-900/70"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                      <span className="text-slate-900 dark:text-white">
                        {safeDisplayText(t.part) || `Task ${ti + 1}`} · {t.word_count ?? 0}
                        {t.min_words ? `/${t.min_words}+` : ''} từ
                      </span>
                      {isToeic && t.possible ? (
                        <span className="rounded-full bg-emerald-600 px-2 py-0.5 font-mono text-[11px] font-extrabold text-white">
                          {safeDisplayText(t.points ?? 0)}/{safeDisplayText(t.possible)}
                        </span>
                      ) : t.band !== undefined && t.band !== null ? (
                        <span className="rounded-full bg-emerald-600 px-2 py-0.5 font-mono text-[11px] font-extrabold text-white">
                          Band {safeDisplayText(t.band)}
                        </span>
                      ) : null}
                    </div>
                    {t.rubric && typeof t.rubric === 'object' && (
                      <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                        {Object.entries(t.rubric).map(([k, v]) => (
                          <span
                            key={k}
                            className="rounded bg-slate-100 px-1.5 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            {k}: {safeDisplayText(v)}
                          </span>
                        ))}
                      </div>
                    )}
                    {Array.isArray(t.error_feedback) && t.error_feedback.length > 0 && (
                      <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-slate-700 dark:text-slate-300">
                        {t.error_feedback.map((ef, ei) => {
                          const text = formatErrorFeedbackItem(ef);
                          return text ? <li key={ei}>{text}</li> : null;
                        })}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })()}

      {/* Mobile Reading / Questions Tab Switcher (< 1024px when passage exists) */}
      {hasPassage && (
        <div
          data-testid="mobile-exam-pane-tabs"
          className="border-b border-slate-200 bg-[#f6f5f0] px-3 py-1.5 lg:hidden dark:border-slate-800 dark:bg-slate-900/90"
        >
          <GlassSegmentedControl
            value={mobilePaneTab}
            onChange={switchMobilePaneTab}
            options={[
              { id: 'passage', label: isPureWriting ? 'Đề bài' : 'Bài đọc' },
              {
                id: 'questions',
                label: isPureWriting ? 'Bài viết' : 'Câu hỏi',
                badge: `${answeredCount}/${questions.length}`,
              },
            ]}
          />
        </div>
      )}

      {/* Main Workspace: Split-Pane on Desktop, Tab-Switched Viewport on Mobile */}
      <div ref={splitContainerRef} className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {hasPassage && (
          <>
            {/* LEFT PANE: Reading Passage / Prompt / Visual Stimulus */}
            <section
              ref={passagePaneRef}
              data-testid="exam-passage-pane"
              style={isDesktop ? { width: `${splitPct}%` } : undefined}
              className={`${
                !isDesktop && mobilePaneTab !== 'passage' ? 'hidden' : 'block'
              } surface-paper zopa-scrollbar min-h-0 flex-1 space-y-4 overflow-y-auto border-b border-t-0 border-l-0 border-slate-200 p-4 pb-6 lg:max-h-[calc(100vh-11.5rem)] lg:flex-none lg:shrink-0 lg:border-b-0 lg:p-6 dark:border-slate-800`}
            >
              <div className="flex items-center justify-between border-b border-slate-200/80 pb-2 dark:border-slate-800">
                <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                  <BookOpen className="h-4 w-4" />
                  <span>
                    {examType} · {isPureWriting ? 'Đề bài Writing' : activeGroup?.label || skill.toUpperCase()}
                  </span>
                </div>
                {!isStrictMode && !isPureWriting && (
                  <span className="text-[11px] text-slate-400">Bấm từ để tra · Shift+Click tô sáng</span>
                )}
              </div>

              {/* Mixed Full Listening Audio Bar (TOEIC/IELTS/Cambridge mixed_full) */}
              {!isPureWriting && (() => {
                const activePartRecs = Array.isArray(content.recordings)
                  ? (content.recordings as Array<{ id?: string; part?: string | number; title?: string; url?: string }>)
                  : [];
                const activeQ = questions[activeQuestionIdx];
                const firstPartQWithAudio = visibleIndices.map((i) => questions[i]).find((q) => Boolean(q?.audio_url));
                const recMatch = activePartRecs.find((rc) => String(rc.part || '') === String(activePartKey));
                const audioSrc = String(
                  activeQ?.audio_url ||
                    firstPartQWithAudio?.audio_url ||
                    recMatch?.url ||
                    content.audio_url ||
                    ''
                ).trim();
                if (!audioSrc) return null;
                return (
                  <div
                    data-testid="mixed-full-audio-bar"
                    className="space-y-1.5 rounded-xl border border-indigo-200/80 bg-indigo-50/70 p-3 dark:border-indigo-900/60 dark:bg-indigo-950/35"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs font-bold text-indigo-800 dark:text-indigo-200">
                      <span className="inline-flex items-center gap-1.5">
                        <Volume2 className="h-4 w-4" />
                        <span>{recMatch?.title ? sanitizeExamText(recMatch.title) : `Audio · ${activeGroup?.label || 'Listening'}`}</span>
                      </span>
                      {isStrictMode && (
                        <span className="rounded bg-white/80 px-2 py-0.5 font-mono text-[10px] text-slate-600 dark:bg-slate-900 dark:text-slate-300">
                          Strict · Ẩn Transcript
                        </span>
                      )}
                    </div>
                    <audio
                      ref={mixedAudioRef}
                      key={`${exam.id}-${activePartKey}-${audioSrc}`}
                      controls
                      preload="none"
                      src={audioSrc}
                      onPlay={() => unifiedPlaybackCoordinator.acquire('rw-mixed-audio')}
                      className="h-9 w-full"
                    />
                  </div>
                );
              })()}

              {Boolean(content.title) && (
                <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                  {sanitizeExamText(content.title)}
                </h2>
              )}

              {/* Non-writing visual stimulus (single matched chart/visual) */}
              {!isWritingMode &&
                (Boolean(content.chart_spec) || Boolean(content.chart) ? (
                  <SvgChartView spec={content.chart_spec || content.chart} />
                ) : (
                  Boolean(content.visual_html) && (
                    <div
                      className="overflow-hidden rounded-xl border border-slate-200 bg-white p-2 text-slate-900"
                      dangerouslySetInnerHTML={{ __html: String(content.visual_html) }}
                    />
                  )
                ))}

              {/* Cambridge A2/B1 specific passages & Part 7 Storyboard */}
              {renderer === 'cambridge_a2_rw' && (
                <div className="space-y-3 text-sm leading-relaxed text-slate-800 dark:text-slate-200">
                  {activePartKey === '1' && Boolean(content.part1_stimulus) && (
                    <div className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-900">
                      {sanitizeExamText(content.part1_stimulus)}
                    </div>
                  )}
                  {activePartKey === '2' && Boolean(content.part2_stimulus) && (
                    <div className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-900">
                      {sanitizeExamText(content.part2_stimulus)}
                    </div>
                  )}
                  {activePartKey === '3' && Boolean(content.part3_passage) && (
                    <div className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 leading-7 dark:border-slate-800 dark:bg-slate-900">
                      {renderClickableText(sanitizeExamText(content.part3_passage), 'cam-p3')}
                    </div>
                  )}
                  {activePartKey === '4' && Boolean(content.part4_passage) && (
                    <div className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 leading-7 dark:border-slate-800 dark:bg-slate-900">
                      {renderClickableText(sanitizeExamText(content.part4_passage), 'cam-p4')}
                    </div>
                  )}
                  {activePartKey === '5' && Boolean(content.part5_passage) && (
                    <div className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 leading-7 dark:border-slate-800 dark:bg-slate-900">
                      {sanitizeExamText(content.part5_passage)}
                    </div>
                  )}
                  {cambridgePart7Storyboard && (
                    <div className="space-y-2">
                      <div className="text-xs font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400">
                        Part 7 · Picture Storyboard (3 Khung tranh)
                      </div>
                      <div
                        className="overflow-hidden rounded-xl border border-slate-200 bg-white p-2"
                        dangerouslySetInnerHTML={{ __html: cambridgePart7Storyboard }}
                      />
                    </div>
                  )}
                </div>
              )}

              {/* Aptis Reading Part 3 */}
              {hasAptisPeopleStimulus && (
                <div className="space-y-3">
                  {Object.entries(content.people as Record<string, string>).map(([name, opinion]) => (
                    <div
                      key={name}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-sm dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="mb-1 font-bold text-indigo-700 dark:text-indigo-300">{name}</div>
                      <p className="leading-relaxed text-slate-700 dark:text-slate-200">
                        {renderClickableText(sanitizeExamText(opinion), `aptis-p-${name}`)}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              {/* Writing Task Stimulus (SINGLE matched visual per task + bilingual prompt + outline/model guide) */}
              {isWritingMode && (
                <div className="space-y-3 text-sm leading-relaxed text-slate-800 dark:text-slate-200">
                  {(() => {
                    const qPrompt = sanitizeExamText(activeWritingQuestion?.question || '');
                    const topPrompt = sanitizeExamText(content.prompt_en || content.prompt || '');
                    const showTopPrompt = Boolean(topPrompt) && (!qPrompt || !isPureWriting || topPrompt !== qPrompt);
                    const promptVi = sanitizeExamText(
                      (activeWritingQuestion?.prompt_vi as string | undefined) || content.prompt_vi || ''
                    );
                    const taskTypeLow = String(
                      activeWritingQuestion?.task_type || content.task_type || ''
                    ).toLowerCase();
                    const hasTaskVisual = (() => {
                      if (activeWritingQuestion?.chart_svg) {
                        return (
                          <div
                            className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-2 text-slate-900"
                            dangerouslySetInnerHTML={{ __html: String(activeWritingQuestion.chart_svg) }}
                          />
                        );
                      }
                      if (activeWritingQuestion?.chart_spec) {
                        return <SvgChartView spec={activeWritingQuestion.chart_spec} />;
                      }
                      if (activeWritingQuestion?.figure_url) {
                        return (
                          <img
                            src={String(activeWritingQuestion.figure_url)}
                            alt={String(activeWritingQuestion.figure_alt || 'Writing Task figure')}
                            className="w-full rounded-xl border border-slate-200 object-contain"
                          />
                        );
                      }
                      if (Array.isArray(activeWritingQuestion?.photos) && activeWritingQuestion.photos.length > 0) {
                        return (
                          <div className="space-y-2 rounded-xl border border-slate-200/80 bg-slate-100/80 p-2 dark:border-slate-800 dark:bg-slate-900">
                            {(activeWritingQuestion.photos as Array<{ url: string; credit?: string }>).map((p, i) => (
                              <img
                                key={`${String(activeWritingQuestion?.id || activeQuestionIdx)}-${i}-${p.url}`}
                                src={p.url}
                                alt={`Writing Task ${Number(activeWritingQuestion?.number || activeQuestionIdx + 1)} prompt visual ${i + 1}`}
                                className="max-h-80 w-full rounded-lg bg-slate-100/80 object-contain dark:bg-slate-900"
                              />
                            ))}
                          </div>
                        );
                      }
                      if (content.chart_spec || content.chart) {
                        return <SvgChartView spec={content.chart_spec || content.chart} />;
                      }
                      if (content.visual_html && taskTypeLow !== 'task2') {
                        return (
                          <div
                            className="overflow-hidden rounded-xl border border-slate-200 bg-white p-2 text-slate-900"
                            dangerouslySetInnerHTML={{ __html: String(content.visual_html) }}
                          />
                        );
                      }
                      return null;
                    })();

                    const outlineLines = parseListLikeString(content.outline_vi || content.tips_vi);
                    const vocabList = parseListLikeString(content.vocab);
                    const modelEssay = sanitizeExamText(content.model_essay || content.model_answer || '');
                    const canShowGuide = !isStrictMode || Boolean(result);

                    return (
                      <>
                        {isPureWriting && activeWritingQuestion && (
                          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200/80 bg-sky-50/70 px-3 py-2 text-xs dark:border-sky-900/60 dark:bg-sky-950/35">
                            <span data-testid="writing-active-header" className="font-extrabold text-sky-900 dark:text-sky-100">
                              Câu {activeQuestionIdx + 1}/{questions.length}
                              {activeWritingQuestion.part ? ` · ${sanitizeExamText(activeWritingQuestion.part)}` : ''}
                            </span>
                            {isToeic ? (
                              <span className="rounded-md bg-white px-2 py-0.5 font-mono text-[11px] font-bold text-sky-700 dark:bg-slate-800 dark:text-sky-300">
                                {activeQuestionIdx < 5
                                  ? 'Q1–5: 8 phút chung'
                                  : activeQuestionIdx <= 6
                                    ? 'Email: 10 phút/câu'
                                    : 'Opinion Essay: 30 phút'}
                              </span>
                            ) : Number(activeWritingQuestion.guidance_minutes || 0) > 0 ? (
                              <span className="rounded-md bg-white px-2 py-0.5 font-mono text-[11px] font-bold text-sky-700 dark:bg-slate-800 dark:text-sky-300">
                                Thời gian gợi ý: {Number(activeWritingQuestion.guidance_minutes)} phút
                              </span>
                            ) : null}
                          </div>
                        )}

                        {Boolean((activeWritingQuestion as Record<string, unknown> | undefined)?.directions) && (
                          <div className="rounded-xl border border-slate-200/80 bg-white px-3 py-2 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-300">
                            <span className="font-bold text-slate-800 dark:text-slate-100">Directions: </span>
                            {sanitizeExamText(String((activeWritingQuestion as Record<string, unknown>).directions || ''))}
                          </div>
                        )}

                        {showTopPrompt && (
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-sm font-medium dark:border-slate-800 dark:bg-slate-900">
                            {topPrompt}
                          </div>
                        )}

                        {isPureWriting && qPrompt && (
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 font-medium dark:border-slate-800 dark:bg-slate-900">
                            {qPrompt}
                          </div>
                        )}

                        {canShowGuide && promptVi && (
                          <div className="rounded-xl border border-sky-200/80 bg-sky-50/70 p-3 text-xs text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/30 dark:text-sky-200">
                            <span className="font-bold">Dịch đề (VI): </span>
                            {promptVi}
                          </div>
                        )}

                        {hasTaskVisual}

                        {Array.isArray(activeWritingQuestion?.bullets) && (
                          <ul className="list-disc space-y-1 pl-5 text-xs">
                            {(activeWritingQuestion.bullets as string[]).map((b, i) => (
                              <li key={i}>{sanitizeExamText(b)}</li>
                            ))}
                          </ul>
                        )}

                        {Array.isArray(activeWritingQuestion?.keywords) && activeWritingQuestion.keywords.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-slate-100 p-2.5 text-xs dark:bg-slate-900">
                            <span className="font-bold text-slate-700 dark:text-slate-300">Từ bắt buộc:</span>
                            {(activeWritingQuestion.keywords as string[]).map((kw) => (
                              <span
                                key={kw}
                                data-testid="toeic-keyword-chip"
                                className="rounded-full border border-sky-200 bg-white px-2.5 py-0.5 font-mono font-bold text-slate-800 dark:border-sky-800 dark:bg-slate-800 dark:text-slate-100"
                              >
                                {kw}
                              </span>
                            ))}
                          </div>
                        )}

                        {Boolean(activeWritingQuestion?.email_body) && (() => {
                          const qw = activeWritingQuestion as Record<string, unknown>;
                          const respTasks = Array.isArray(qw.response_tasks) ? (qw.response_tasks as string[]) : [];
                          return (
                            <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900">
                              <div className="space-y-0.5 border-b border-slate-200 pb-2 dark:border-slate-800">
                                <div className="font-mono text-slate-600 dark:text-slate-400">From: {String(qw.email_from || '')}</div>
                                {Boolean(qw.email_to) && (
                                  <div className="font-mono text-slate-600 dark:text-slate-400">To: {String(qw.email_to || '')}</div>
                                )}
                                <div className="font-bold text-slate-900 dark:text-white">Subject: {String(qw.email_subject || '')}</div>
                                {Boolean(qw.email_sent) && (
                                  <div className="font-mono text-[11px] text-slate-500">Sent: {String(qw.email_sent || '')}</div>
                                )}
                              </div>
                              <p className="whitespace-pre-line pt-1 leading-relaxed text-slate-800 dark:text-slate-200">
                                {sanitizeExamText(activeWritingQuestion?.email_body)}
                              </p>
                              {respTasks.length > 0 && (
                                <div className="mt-2 rounded-lg border border-amber-200/80 bg-amber-50/70 p-2.5 text-slate-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-100">
                                  <div className="font-bold">Yêu cầu phản hồi:</div>
                                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                                    {respTasks.map((rt, ri) => (
                                      <li key={ri}>{sanitizeExamText(rt)}</li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          );
                        })()}

                        {canShowGuide && isPureWriting && Boolean(activeWritingQuestion?.explanation_vi) && (
                          <div className="rounded-xl border border-indigo-200/80 bg-indigo-50/50 p-3 text-xs text-indigo-900 dark:border-indigo-900/60 dark:bg-indigo-950/20 dark:text-indigo-200">
                            <span className="font-bold">Gợi ý Practice: </span>
                            {sanitizeExamText(activeWritingQuestion?.explanation_vi)}
                          </div>
                        )}

                        {canShowGuide && (outlineLines.length > 0 || vocabList.length > 0 || Boolean(modelEssay)) && (
                          <div className="rounded-xl border border-indigo-200/80 bg-indigo-50/50 p-3 dark:border-indigo-900/60 dark:bg-indigo-950/20">
                            <button
                              type="button"
                              onClick={() => setShowModelGuide((p) => !p)}
                              className="flex w-full items-center justify-between text-xs font-extrabold text-indigo-800 dark:text-indigo-200"
                            >
                              <span>Dàn ý gợi ý, Từ vựng &amp; Bài mẫu tham khảo</span>
                              <span>{showModelGuide ? 'Thu gọn ▲' : 'Mở xem ▼'}</span>
                            </button>
                            {showModelGuide && (
                              <div className="mt-2.5 space-y-2.5 border-t border-indigo-200/70 pt-2.5 text-xs dark:border-indigo-800">
                                {outlineLines.length > 0 && (
                                  <div>
                                    <div className="mb-1 font-bold text-slate-800 dark:text-slate-100">Dàn ý &amp; Chiến lược:</div>
                                    <ul className="list-disc space-y-1 pl-4 text-slate-700 dark:text-slate-300">
                                      {outlineLines.map((line, li) => (
                                        <li key={li}>{line}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                                {vocabList.length > 0 && (
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span className="font-bold text-slate-800 dark:text-slate-100">Từ vựng gợi ý:</span>
                                    {vocabList.map((v) => (
                                      <span
                                        key={v}
                                        className="rounded-full border border-indigo-200 bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-700 dark:border-indigo-800 dark:bg-slate-900 dark:text-indigo-300"
                                      >
                                        {v}
                                      </span>
                                    ))}
                                  </div>
                                )}
                                {modelEssay && (
                                  <div>
                                    <div className="mb-1 font-bold text-slate-800 dark:text-slate-100">Bài mẫu tham khảo:</div>
                                    <p className="whitespace-pre-line rounded-lg border border-slate-200 bg-white p-3 leading-relaxed text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
                                      {modelEssay}
                                    </p>
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </>
                    );
                  })()}
                </div>
              )}

              {/* Reading Paragraphs (hidden on TOEIC mixed_full Listening Parts 1–4 so unrelated Part 7 texts don't clutter Listening) */}
              {!isWritingMode &&
                renderer !== 'cambridge_a2_rw' &&
                !hasAptisPeopleStimulus &&
                displayedParagraphs.length > 0 &&
                (isToeic &&
                skill === 'mixed_full' &&
                /\b(?:part\s*[1-4]|listening)\b/i.test(`${activePartKey} ${activeGroup?.label || ''}`) ? (
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/90 p-3.5 text-xs leading-relaxed text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                    Nghe kỹ đoạn ghi âm ở thanh Audio phía trên và chọn đáp án đúng tương ứng bên khung câu hỏi.
                  </div>
                ) : (
                  <div className="space-y-4 text-[15px] leading-7 text-slate-800 dark:text-slate-200">
                    {displayedParagraphs.map((p) => (
                      <div
                        key={p.id}
                        id={`evid-${p.id}`}
                        className={`rounded-lg p-1.5 ${
                          activeEvidenceId && activeEvidenceId === p.id
                            ? 'bg-amber-100/70 ring-2 ring-amber-400 dark:bg-amber-950/40'
                            : ''
                        }`}
                      >
                        {p.label && (
                          <div className="mb-1 text-xs font-extrabold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                            {p.label}
                          </div>
                        )}
                        <p className="whitespace-pre-line">{renderClickableText(p.text, p.id)}</p>
                      </div>
                    ))}
                  </div>
                ))}
            </section>

            {/* INTERACTIVE DRAGGABLE HORIZONTAL RESIZE HANDLE */}
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Kéo để thay đổi kích thước khung đề bài và câu hỏi"
              aria-valuemin={28}
              aria-valuemax={72}
              aria-valuenow={Math.round(splitPct)}
              tabIndex={0}
              onPointerDown={(e) => {
                e.preventDefault();
                setIsDraggingSplit(true);
              }}
              onKeyDown={(e) => {
                if (e.key === 'ArrowLeft') {
                  e.preventDefault();
                  setSplitPct((p) => Math.max(28, p - 3));
                } else if (e.key === 'ArrowRight') {
                  e.preventDefault();
                  setSplitPct((p) => Math.min(72, p + 3));
                }
              }}
              className={`relative hidden w-2.5 shrink-0 cursor-col-resize select-none items-center justify-center border-x border-slate-200 bg-slate-100 hover:bg-indigo-100 lg:flex dark:border-slate-800 dark:bg-slate-900 dark:hover:bg-indigo-950/60 ${
                isDraggingSplit ? 'bg-indigo-200 dark:bg-indigo-900' : ''
              }`}
              title="Kéo trái/phải để thay đổi tỷ lệ 2 khung"
            >
              <span className="z-10 flex h-8 w-7 items-center justify-center rounded border border-slate-400 bg-white text-slate-700 shadow-sm dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200">
                <ArrowLeftRight className="h-3.5 w-3.5" />
              </span>
            </div>
          </>
        )}

        {/* QUESTION SHEET: Centered --surface-paper when !hasPassage, Right Split-Pane / Questions Tab otherwise */}
        <section
          ref={questionsPaneRef}
          data-testid="exam-questions-pane"
          className={`${
            hasPassage && !isDesktop && mobilePaneTab !== 'questions' ? 'hidden' : 'block'
          } zopa-scrollbar min-h-0 flex-1 overflow-y-auto p-4 pb-6 sm:p-6 ${
            hasPassage
              ? 'surface-paper border-0 lg:max-h-[calc(100vh-11.5rem)]'
              : 'mx-auto w-full max-w-4xl py-5'
          }`}
        >
          <div className={hasPassage ? 'space-y-3.5' : 'surface-paper space-y-4 rounded-2xl p-5 shadow-sm sm:p-7'}>
            {!hasPassage && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                <div>
                  <div className="font-mono text-[11px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                    {isAptisGrammarVocab ? 'Aptis ESOL · Core Grammar & Vocabulary' : `${examType} · Phiếu trả lời`}
                  </div>
                  <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                    {activeGroup?.label || cleanExamTitle}
                  </h2>
                </div>
                <span className="rounded-full bg-slate-100 px-3 py-1 font-mono text-xs font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  {answeredCount}/{questions.length} đã trả lời
                </span>
              </div>
            )}

            {isPureWriting && (!isStrictMode || Boolean(result)) && (
              <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center gap-1.5 font-mono text-xs">
                  <span className="text-slate-500">Rubric:</span>
                  {(['TA', 'CC', 'LR', 'GR'] as const).map((k) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setActiveRubric(k)}
                      className={`rounded-full px-2.5 py-0.5 font-bold ${
                        activeRubric === k
                          ? 'bg-indigo-600 text-white'
                          : 'bg-white text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      {k}
                    </button>
                  ))}
                </div>
                <p className="text-[11px] text-slate-600 dark:text-slate-300">{rubricText[activeRubric]}</p>
              </div>
            )}

            {isPureWriting && questions.length > 1 && (
              <div
                data-testid="writing-task-tabs"
                className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-900"
              >
                {questions.map((wq, wIdx) => {
                  const wQid = String(wq.id || `q${wIdx + 1}`);
                  const isAct = wIdx === activeQuestionIdx;
                  const hasAns = Boolean((answers[wQid] || '').trim());
                  const isFlg = Boolean(flagged[wQid]);
                  return (
                    <button
                      key={wQid}
                      type="button"
                      onClick={() => scrollToQuestion(wIdx)}
                      className={`inline-flex min-h-[34px] items-center gap-1 rounded-lg px-2.5 py-1 font-mono text-xs font-bold transition ${
                        isAct
                          ? 'bg-sky-600 text-white shadow-sm'
                          : hasAns
                            ? 'border border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300'
                            : 'border border-slate-200 bg-white text-slate-700 hover:border-sky-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      <span>Câu {wIdx + 1}</span>
                      {isFlg && <span className="text-amber-400">⚑</span>}
                    </button>
                  );
                })}
              </div>
            )}

            {(isPureWriting && questions.length > 1
              ? [Math.min(Math.max(0, activeQuestionIdx), questions.length - 1)]
              : visibleIndices
            ).map((idx, posInGroup) => {
              const q = questions[idx];
              if (!q) return null;
              const qid = String(q.id || `q${idx + 1}`);
              const opts = (q.options || q.choices || []).map((o) => sanitizeExamText(o));
              const val = answers[qid] || '';
              const graded = resultMap.get(qid);
              const itemType = String(q.item_type || '');
              const isWritingField =
                itemType === 'writing_prompt' ||
                itemType === 'short_form' ||
                (isWritingMode && opts.length === 0 && itemType !== 'mcq');
              const inferredTaskLow = String(q.task_type || content.task_type || q.part || '').toLowerCase();
              const defaultIeltsMin =
                isIelts && isWritingField ? (inferredTaskLow.includes('1') || Number(q.number) === 1 ? 150 : 250) : 0;
              const rawMinWords = q.min_words;
              const minWords =
                rawMinWords !== undefined && rawMinWords !== null
                  ? Number(rawMinWords)
                  : Array.isArray(q.word_range) && q.word_range.length > 0
                    ? Number(q.word_range[0] || 0)
                    : isToeic
                      ? 0
                      : defaultIeltsMin;
              const recommendedWords = Number((q as { recommended_words?: number }).recommended_words || 0);
              const aiRep = aiEvalMap[qid];
              const isActiveQ = activeQuestionIdx === idx;
              const cleanPrompt = sanitizeExamText(q.question || q.prompt || q.stem || '');
              const isTfng =
                opts.length > 0 &&
                opts.length <= 4 &&
                opts.every((o) => o.length <= 20) &&
                (cleanPrompt.includes('TRUE') ||
                  ['TRUE', 'FALSE', 'NOT GIVEN', 'YES', 'NO'].includes(String(opts[0]).toUpperCase()));

              // Aptis Section 2 Vocabulary subgroup banner
              let vocabSubgroupBanner: (typeof APTIS_VOCAB_SUBGROUPS)[number] | null = null;
              if (isAptisGrammarVocab && activePartKey === 'sec2-vocab') {
                const tIdx = resolveAptisVocabTaskIndex(q, posInGroup);
                if (tIdx !== lastAptisVocabTaskIdx) {
                  lastAptisVocabTaskIdx = tIdx;
                  vocabSubgroupBanner = APTIS_VOCAB_SUBGROUPS[tIdx] || null;
                }
              }

              return (
                <React.Fragment key={qid}>
                  {vocabSubgroupBanner && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50/70 px-4 py-2.5 dark:border-rose-900/60 dark:bg-rose-950/30">
                      <div>
                        <div className="font-mono text-[11px] font-extrabold uppercase tracking-wider text-[#e11d48]">
                          {vocabSubgroupBanner.title}
                        </div>
                        <div className="text-xs text-slate-600 dark:text-slate-300">{vocabSubgroupBanner.desc}</div>
                      </div>
                      <span className="rounded-full bg-white px-2.5 py-0.5 font-mono text-[10px] font-bold text-rose-700 shadow-xs dark:bg-slate-900 dark:text-rose-300">
                        {vocabSubgroupBanner.label}
                      </span>
                    </div>
                  )}

                  <div
                    ref={(el) => {
                      cardRefs.current[qid] = el;
                    }}
                    onClick={() => setActiveQuestionIdx(idx)}
                    className={`space-y-3 rounded-xl border p-4 transition-colors ${
                      isActiveQ
                        ? 'border-sky-500/80 bg-white ring-1 ring-sky-500/30 dark:border-sky-500 dark:bg-slate-900'
                        : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/60'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5">
                        <span
                          className={`inline-flex h-6 min-w-[1.6rem] shrink-0 items-center justify-center rounded border px-1.5 font-mono text-xs font-extrabold ${
                            isActiveQ
                              ? 'border-sky-600 bg-sky-50 text-sky-700 dark:border-sky-400 dark:bg-sky-950 dark:text-sky-300'
                              : 'border-slate-300 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                          }`}
                        >
                          {idx + 1}
                        </span>
                        {(!isPureWriting || !isWritingField) && cleanPrompt && (
                          <p className="text-sm font-medium leading-relaxed text-slate-900 dark:text-white">
                            {cleanPrompt}
                          </p>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        {(!isStrictMode || Boolean(result)) && Boolean(q.evidence_id) && (
                          <button
                            type="button"
                            onClick={() => {
                              const evId = String(q.evidence_id);
                              setActiveEvidenceId(evId);
                              document.getElementById(`evid-${evId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                            }}
                            className="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700 hover:bg-amber-100 dark:bg-amber-950/60 dark:text-amber-300"
                          >
                            Dẫn chứng
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setFlagged((prev) => {
                              const nextFlagged = { ...prev, [qid]: !prev[qid] };
                              flushDraftNow({ flagged: nextFlagged });
                              return nextFlagged;
                            });
                          }}
                          className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                            flagged[qid]
                              ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                              : 'text-slate-400 hover:text-amber-600'
                          }`}
                          title="Đánh dấu xem lại"
                        >
                          <Flag className="h-3 w-3" />
                          <span className="hidden sm:inline">Review</span>
                        </button>
                      </div>
                    </div>

                    {Boolean(q.storyboard_svg) && !cambridgePart7Storyboard && (
                      <div
                        className="overflow-hidden rounded-xl border border-slate-200 bg-white p-2"
                        dangerouslySetInnerHTML={{ __html: String(q.storyboard_svg) }}
                      />
                    )}

                    {/* Mixed-full Part 1 / question photograph (never shown on TOEIC Part 2) */}
                    {!isWritingField &&
                      Boolean(q.image_url) &&
                      !(isToeic && (String(q.part || '') === '2' || (opts.length === 3 && String(q.part || '') !== '1'))) && (
                        <div className="rounded-xl border border-slate-200 bg-slate-100/70 p-2 dark:border-slate-800 dark:bg-slate-900">
                          <img
                            src={String(q.image_url)}
                            alt={`Question ${idx + 1} reference`}
                            className="max-h-72 w-full rounded-lg object-contain"
                          />
                        </div>
                      )}

                    {/* Reorder Question (Aptis Reading Part 2) */}
                    {itemType === 'reorder' ? (
                      <div className="space-y-2">
                        {Boolean(q.anchor_sentence) && (
                          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs font-semibold text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
                            {sanitizeExamText(q.anchor_sentence)}
                          </div>
                        )}
                        {(reorderState[qid] || []).map((sent, si) => (
                          <div
                            key={si}
                            className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/50"
                          >
                            <span className="flex-1 text-slate-800 dark:text-slate-100">
                              <strong className="mr-1 font-mono text-indigo-600 dark:text-indigo-400">#{si + 1}</strong>
                              {sent}
                            </span>
                            <div className="flex shrink-0 items-center gap-1">
                              <button
                                type="button"
                                disabled={si === 0 || Boolean(result)}
                                onClick={() => handleReorderMove(qid, si, -1)}
                                className="rounded border border-slate-200 bg-white p-1 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900"
                              >
                                <ArrowUp className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                disabled={si === (reorderState[qid]?.length || 0) - 1 || Boolean(result)}
                                onClick={() => handleReorderMove(qid, si, 1)}
                                className="rounded border border-slate-200 bg-white p-1 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900"
                              >
                                <ArrowDown className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : isWritingField ? (
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between font-mono text-xs">
                          <span className="font-bold text-slate-600 dark:text-slate-300">Bài viết của bạn</span>
                          <span
                            className={
                              minWords > 0
                                ? countWords(val) >= minWords
                                  ? 'font-bold text-emerald-600'
                                  : 'text-amber-600'
                                : 'font-bold text-slate-600 dark:text-slate-300'
                            }
                          >
                            Words: {countWords(val)}{' '}
                            {minWords > 0
                              ? `(min ${minWords})`
                              : recommendedWords > 0
                                ? `(khuyến nghị ~${recommendedWords})`
                                : ''}
                          </span>
                        </div>
                        <textarea
                          key={qid}
                          rows={minWords > 0 && minWords <= 30 ? 4 : recommendedWords >= 200 ? 12 : isToeic && idx + 1 <= 5 ? 4 : 11}
                          value={val}
                          disabled={Boolean(result)}
                          onChange={(e) => {
                            const nextVal = e.target.value;
                            const nextAnswers = { ...draftSnapshotRef.current.answers, [qid]: nextVal };
                            setAnswers(nextAnswers);
                            flushDraftNow({ answers: nextAnswers });
                          }}
                          placeholder="Nhập bài viết tiếng Anh tại đây..."
                          className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm leading-relaxed text-slate-900 focus:border-sky-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                        />
                        {(!isStrictMode || Boolean(result)) && (
                          <button
                            type="button"
                            onClick={() => void handleAiEvaluateWriting(q, qid)}
                            disabled={aiBusyId === qid || val.trim().length < 15}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                          >
                            {aiBusyId === qid ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                            <span>Chấm điểm AI &amp; Red-Pen Clinic</span>
                          </button>
                        )}

                        {aiRep && (!isStrictMode || Boolean(result)) && (
                          <div className="space-y-2 rounded-lg border border-indigo-200 bg-indigo-50/70 p-3 text-xs dark:border-indigo-900 dark:bg-indigo-950/30">
                            <div className="flex flex-wrap items-center justify-between gap-2 font-bold text-indigo-800 dark:text-indigo-200">
                              <span>{safeDisplayText(aiRep.engine) || 'AI Examiner'}</span>
                              <span className="font-mono text-sm text-emerald-600 dark:text-emerald-400">
                                Band {aiRep.band_overall != null ? safeDisplayText(aiRep.band_overall) : '—'}
                              </span>
                            </div>
                            {(aiRep.band_ta_tr !== undefined ||
                              aiRep.band_cc !== undefined ||
                              aiRep.band_lr !== undefined ||
                              aiRep.band_gra !== undefined) && (
                              <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                                {aiRep.band_ta_tr !== undefined && (
                                  <span className="rounded bg-white px-2 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                    TA/TR: {safeDisplayText(aiRep.band_ta_tr)}
                                  </span>
                                )}
                                {aiRep.band_cc !== undefined && (
                                  <span className="rounded bg-white px-2 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                    CC: {safeDisplayText(aiRep.band_cc)}
                                  </span>
                                )}
                                {aiRep.band_lr !== undefined && (
                                  <span className="rounded bg-white px-2 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                    LR: {safeDisplayText(aiRep.band_lr)}
                                  </span>
                                )}
                                {aiRep.band_gra !== undefined && (
                                  <span className="rounded bg-white px-2 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                    GRA: {safeDisplayText(aiRep.band_gra)}
                                  </span>
                                )}
                              </div>
                            )}
                            {Boolean(aiRep.examiner_summary_vi) && (
                              <p className="text-slate-700 dark:text-slate-200">{safeDisplayText(aiRep.examiner_summary_vi)}</p>
                            )}
                            {Array.isArray(aiRep.inline_errors) && aiRep.inline_errors.length > 0 && (
                              <div className="space-y-1 border-t border-indigo-200/70 pt-2 dark:border-indigo-800">
                                <div className="font-bold text-rose-700 dark:text-rose-300">Phát hiện lỗi &amp; Sửa trực tiếp:</div>
                                {aiRep.inline_errors.map((err, ei) => (
                                  <div key={ei} className="text-slate-700 dark:text-slate-300">
                                    <span className="line-through text-rose-500">{safeDisplayText(err.matched)}</span> →{' '}
                                    <span className="font-bold text-emerald-600">{safeDisplayText(err.replacement)}</span>:{' '}
                                    {safeDisplayText(err.explanation_vi)}
                                  </div>
                                ))}
                              </div>
                            )}
                            {Array.isArray(aiRep.upgrades) && aiRep.upgrades.length > 0 && (
                              <div className="space-y-1 border-t border-indigo-200/70 pt-2 dark:border-indigo-800">
                                <div className="font-bold text-indigo-700 dark:text-indigo-300">Nâng cấp diễn đạt (Band 7.5+):</div>
                                {aiRep.upgrades.map((up, ui) => (
                                  <div key={ui} className="text-slate-700 dark:text-slate-300">
                                    <span className="text-slate-500">{safeDisplayText(up.original)}</span> →{' '}
                                    <span className="font-bold text-indigo-700 dark:text-indigo-300">{safeDisplayText(up.upgraded)}</span> (
                                    {safeDisplayText(up.reason_vi)})
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    ) : isTfng ? (
                      <div className="space-y-2 pl-1">
                        {opts.map((opt) => {
                          const active = val === opt;
                          return (
                            <label
                              key={opt}
                              className={`flex cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                                active
                                  ? 'bg-sky-50 text-sky-900 dark:bg-sky-950/50 dark:text-sky-100'
                                  : 'text-slate-700 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-slate-800/50'
                              }`}
                            >
                              <input
                                type="radio"
                                name={`q-${qid}`}
                                value={opt}
                                checked={active}
                                disabled={Boolean(result)}
                                onChange={() => {
                                  const nextAnswers = { ...draftSnapshotRef.current.answers, [qid]: opt };
                                  setAnswers(nextAnswers);
                                  flushDraftNow({ answers: nextAnswers });
                                }}
                                className="h-4 w-4 accent-sky-600"
                              />
                              <span>{opt}</span>
                            </label>
                          );
                        })}
                      </div>
                    ) : opts.length > 0 ? (
                      <div className="space-y-1.5">
                        {opts.map((opt, oi) => {
                          const active = val === opt;
                          const isCorrectOpt = Boolean(graded && sanitizeExamText(graded.correct_answer) === opt);
                          return (
                            <button
                              key={oi}
                              type="button"
                              disabled={Boolean(result)}
                              onClick={() => {
                                const nextAnswers = { ...draftSnapshotRef.current.answers, [qid]: opt };
                                setAnswers(nextAnswers);
                                flushDraftNow({ answers: nextAnswers });
                              }}
                              className={`flex w-full items-start gap-2.5 rounded-lg border p-2.5 text-left text-xs sm:text-sm ${
                                graded && isCorrectOpt
                                  ? 'border-emerald-500 bg-emerald-50 font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200'
                                  : graded && active && !graded.is_correct
                                    ? 'border-rose-500 bg-rose-50 text-rose-900 dark:bg-rose-950/40 dark:text-rose-200'
                                    : active
                                      ? 'border-sky-500 bg-sky-50 font-semibold text-sky-900 dark:bg-sky-950/50 dark:text-sky-100'
                                      : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200'
                              }`}
                            >
                              <span className="font-mono text-xs font-extrabold text-slate-500 dark:text-slate-400">
                                {String.fromCharCode(65 + oi)}.
                              </span>
                              <span>{opt}</span>
                            </button>
                          );
                        })}
                      </div>
                    ) : (
                      <input
                        type="text"
                        value={val}
                        disabled={Boolean(result)}
                        onChange={(e) => {
                          const nextAnswers = { ...draftSnapshotRef.current.answers, [qid]: e.target.value };
                          setAnswers(nextAnswers);
                          flushDraftNow({ answers: nextAnswers });
                        }}
                        placeholder={itemType === 'open_cloze' ? 'Điền 1 từ duy nhất...' : `Nhập đáp án (${idx + 1})...`}
                        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm text-slate-900 focus:border-sky-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    )}

                    {/* Post-Submit Explanations ONLY (zero answers/hints leaked in Strict Mode before submit) */}
                    {graded && (
                      isWritingField || graded.rubric || graded.band !== undefined ? (
                        <div className="space-y-1.5 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2.5 text-xs text-slate-800 dark:border-emerald-800 dark:bg-emerald-950/35 dark:text-slate-200">
                          <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                            <span className="inline-flex items-center gap-1.5 text-emerald-700 dark:text-emerald-300">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              {isToeic && graded.possible
                                ? `Đánh giá Rubric (Ước lượng) · ${safeDisplayText(graded.points)}/${safeDisplayText(graded.possible)}`
                                : graded.band !== undefined && graded.band !== null
                                  ? `Đánh giá Rubric · Band ${safeDisplayText(graded.band)}`
                                  : 'Đã chấm bài Writing'}
                            </span>
                            {graded.word_count !== undefined && (
                              <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300">
                                {graded.word_count}{graded.min_words ? `/${graded.min_words}+` : ''} từ
                              </span>
                            )}
                          </div>
                          {graded.rubric && typeof graded.rubric === 'object' && (
                            <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                              {Object.entries(graded.rubric).map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded bg-white px-1.5 py-0.5 font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200"
                                >
                                  {k}: {safeDisplayText(v)}
                                </span>
                              ))}
                            </div>
                          )}
                          {(graded.feedback_vi || graded.explanation_vi) && (
                            <p className="text-slate-700 dark:text-slate-300">
                              {sanitizeExamText(safeDisplayText(graded.feedback_vi || graded.explanation_vi))}
                            </p>
                          )}
                          {Array.isArray(graded.error_feedback) && graded.error_feedback.length > 0 && (
                            <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-slate-700 dark:text-slate-300">
                              {graded.error_feedback.map((ef, ei) => {
                                const text = formatErrorFeedbackItem(ef);
                                return text ? <li key={ei}>{text}</li> : null;
                              })}
                            </ul>
                          )}
                        </div>
                      ) : (
                        <div
                          className={`rounded-lg border px-3 py-2 text-xs ${
                            graded.is_correct
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                              : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200'
                          }`}
                        >
                          <div className="flex items-center gap-1.5 font-bold">
                            {graded.is_correct ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                            <span>
                              {graded.is_correct
                                ? 'Chính xác!'
                                : `Đáp án đúng: ${sanitizeExamText(graded.correct_answer) || 'Xem giải thích'}`}
                            </span>
                          </div>
                          {graded.explanation_vi && (
                            <p className="mt-1 text-slate-700 dark:text-slate-300">
                              {sanitizeExamText(graded.explanation_vi)}
                            </p>
                          )}
                        </div>
                      )
                    )}
                  </div>
                </React.Fragment>
              );
            })}
          </div>
        </section>
      </div>

      <ExamQuestionNavigatorSheet
        questions={questions}
        activeQuestionIdx={activeQuestionIdx}
        partGroups={partGroups}
        activePartKey={activePartKey}
        answers={answers}
        flagged={flagged}
        resultMap={resultMap}
        submitted={Boolean(result)}
        submitting={submitting}
        lastSavedAt={lastSavedAt}
        onSelectPart={handleSelectPart}
        onSelectQuestion={scrollToQuestion}
        onSubmit={handleSubmit}
      />
    </div>
  );
};

export default ReadingWritingRoom;
