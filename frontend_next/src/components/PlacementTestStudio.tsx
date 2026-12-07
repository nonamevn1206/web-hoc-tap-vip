import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardCheck,
  Clock,
  Headphones,
  History,
  Loader2,
  Mic,
  PenTool,
  RotateCcw,
  Save,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PlacementRecord, PlacementSkillEstimate } from '../types';
import { LiquidGlassCard, LiquidSegmentedControl, MagneticGlassButton } from './LiquidGlassControls';
const ZopaMascot3D = React.lazy(() => import('./ZopaMascot3D'));

interface AdaptiveQuestion {
  id: string;
  cefr?: string;
  skill?: string;
  skill_vi?: string;
  prompt: string;
  passage?: string;
  script?: string;
  accent?: string;
  emoji?: string;
  spoken_text?: string;
  options: string[];
}

interface AdaptiveStartResponse {
  ok?: boolean;
  session_id?: string;
  pathway?: string;
  total_questions?: number;
  target_length?: number;
  current_index?: number;
  question?: AdaptiveQuestion | null;
  next_question?: AdaptiveQuestion | null;
  items?: AdaptiveQuestion[];
  questions?: AdaptiveQuestion[];
}

interface AdaptiveAnswerResponse {
  ok?: boolean;
  done?: boolean;
  completed?: boolean;
  ready_to_finish?: boolean;
  answered_count?: number;
  current_index?: number;
  total_questions?: number;
  target_length?: number;
  progress?: { answered?: number; total?: number };
  next_question?: AdaptiveQuestion | null;
  question?: AdaptiveQuestion | null;
}

interface Full4SkillQuestion {
  id: string;
  prompt: string;
  options: string[];
}

interface Full4SkillListeningPart {
  id: string;
  title: string;
  cefr: string;
  accent: string;
  script: string;
  questions: Full4SkillQuestion[];
}

interface Full4SkillReadingPassage {
  id: string;
  title: string;
  cefr: string;
  passage: string;
  questions: Full4SkillQuestion[];
}

interface Full4SkillWritingTask {
  id: string;
  title: string;
  cefr: string;
  min_words: number;
  prompt: string;
  tips_vi: string;
}

interface Full4SkillSpeakingPrompt {
  id: string;
  title: string;
  cefr: string;
  prompt: string;
  guide_vi: string;
}

interface Full4SkillPaper {
  id: string;
  title: string;
  subtitle_vi: string;
  duration_mins: number;
  total_objective_questions: number;
  listening_parts: Full4SkillListeningPart[];
  reading_passages: Full4SkillReadingPassage[];
  writing_tasks: Full4SkillWritingTask[];
  speaking_prompts: Full4SkillSpeakingPrompt[];
}

interface Full4DraftPayload {
  listening_answers?: Record<string, number>;
  reading_answers?: Record<string, number>;
  writing_task1?: string;
  writing_task2?: string;
  speaking_responses?: Record<string, string>;
  active_tab?: FullSkillTab;
  updated_at?: string;
  cleared?: boolean;
}

interface PreschoolItem {
  id: string;
  emoji: string;
  spoken_text: string;
  script?: string;
  prompt: string;
  options: string[];
}

export interface PlacementTestStudioProps {
  onCompleted?: () => void;
  onOpenPlan?: () => void;
}

type PlacementPathway = 'quick' | 'full4' | 'personalized';
type FullSkillTab = 'listening' | 'reading' | 'writing' | 'speaking';

interface PersonalizedTrackOption {
  id: string;
  label: string;
  age_group: string;
  goal: string;
  target_exam: string;
  desc: string;
  isPreschool?: boolean;
}

const PERSONALIZED_TRACKS: PersonalizedTrackOption[] = [
  {
    id: 'preschool',
    label: 'Mầm non (Làm quen, không cấp CEFR)',
    age_group: 'preschool',
    goal: 'preschool_readiness',
    target_exam: '',
    desc: 'Hoạt động hình ảnh emoji + âm thanh chậm 0.65x, không bấm giờ, không cấp chứng chỉ CEFR.',
    isPreschool: true,
  },
  {
    id: 'primary',
    label: 'Tiểu học',
    age_group: 'primary',
    goal: 'school',
    target_exam: '',
    desc: 'Từ vựng, mẫu câu cơ bản và nghe hiểu trực quan (Pre-A1 → A2).',
  },
  {
    id: 'secondary',
    label: 'THCS',
    age_group: 'secondary',
    goal: 'school',
    target_exam: '',
    desc: 'Ngữ pháp, đọc hiểu và giao tiếp nền tảng khối lớp 6–9 (A1 → B1).',
  },
  {
    id: 'highschool',
    label: 'THPT',
    age_group: 'secondary',
    goal: 'thpt',
    target_exam: 'THPTQG',
    desc: 'Cấu trúc câu, đọc hiểu và từ vựng học thuật định hướng THPT (A2 → B2).',
  },
  {
    id: 'university',
    label: 'Đại học',
    age_group: 'adult',
    goal: 'university',
    target_exam: '',
    desc: 'Tiếng Anh học thuật và giao tiếp môi trường đại học (A2 → B2).',
  },
  {
    id: 'general',
    label: 'Tổng quát',
    age_group: 'adult',
    goal: 'general',
    target_exam: '',
    desc: 'Đánh giá cân bằng tiếng Anh giao tiếp & nền tảng hằng ngày.',
  },
  {
    id: 'ielts',
    label: 'IELTS',
    age_group: 'adult',
    goal: 'ielts',
    target_exam: 'IELTS',
    desc: 'Đọc hiểu học thuật, từ vựng paraphrase và nghe chuẩn IELTS.',
  },
  {
    id: 'toeic',
    label: 'TOEIC',
    age_group: 'adult',
    goal: 'toeic',
    target_exam: 'TOEIC',
    desc: 'Ngữ cảnh công sở, văn phòng, nghe thông báo & ngữ pháp thương mại.',
  },
  {
    id: 'aptis',
    label: 'Aptis',
    age_group: 'adult',
    goal: 'aptis',
    target_exam: 'APTIS',
    desc: 'Core Grammar & Vocabulary, collocation và đọc hiểu theo khung Aptis ESOL.',
  },
  {
    id: 'cambridge',
    label: 'Cambridge',
    age_group: 'secondary',
    goal: 'cambridge',
    target_exam: 'CAMBRIDGE',
    desc: 'Phù hợp định hướng A2 Key (KET), B1 Preliminary (PET), B2 First (FCE).',
  },
  {
    id: 'esp',
    label: 'Tiếng Anh chuyên ngành',
    age_group: 'adult',
    goal: 'esp',
    target_exam: '',
    desc: 'Thuật ngữ Công nghệ, Kinh doanh, Y khoa & viết chuyên ngành.',
  },
];

const BUILTIN_PRESCHOOL_ITEMS: PreschoolItem[] = [
  {
    id: 'pre_item_1',
    emoji: '🍎',
    spoken_text: 'Red apple',
    prompt: 'Bé nghe âm thanh chậm và chạm vào thẻ Quả táo đỏ (Apple) nhé!',
    options: ['🍎 Apple', '🍌 Banana', '🚗 Car'],
  },
  {
    id: 'pre_item_2',
    emoji: '🐶',
    spoken_text: 'Happy dog',
    prompt: 'Nghe chú Cá heo Zopa đọc thật chậm và chọn bạn Cún con (Dog) nhé!',
    options: ['🐱 Cat', '🐶 Dog', '🐟 Fish'],
  },
  {
    id: 'pre_item_3',
    emoji: '🌞',
    spoken_text: 'Yellow sun',
    prompt: 'Ông Mặt trời tỏa nắng vàng ở đâu nhỉ? Bé chọn hình Sun nhé!',
    options: ['🌙 Moon', '⭐ Star', '🌞 Sun'],
  },
  {
    id: 'pre_item_4',
    emoji: '🚗',
    spoken_text: 'Blue car',
    prompt: 'Bíp bíp! Nghe từ chậm và tìm chiếc Xe ô tô (Car) nào!',
    options: ['🚗 Car', '🚲 Bike', '✈️ Plane'],
  },
  {
    id: 'pre_item_5',
    emoji: '📚',
    spoken_text: 'Open book',
    prompt: 'Chạm vào Quyển sách (Book) để mở trang truyện cùng Zopa nhé!',
    options: ['✏️ Pencil', '📚 Book', '🎒 Bag'],
  },
  {
    id: 'pre_item_6',
    emoji: '🌈',
    spoken_text: 'Rainbow colors',
    prompt: 'Cuối cùng, bé tìm chiếc Cầu vồng rực rỡ (Rainbow) nhé!',
    options: ['☁️ Cloud', '🌧️ Rain', '🌈 Rainbow'],
  },
];

const SIX_SKILLS: Array<{ key: string; label: string; short: string }> = [
  { key: 'vocabulary', label: 'Từ vựng (Vocabulary)', short: 'Vocabulary' },
  { key: 'grammar', label: 'Ngữ pháp (Grammar)', short: 'Grammar' },
  { key: 'reading', label: 'Đọc hiểu (Reading)', short: 'Reading' },
  { key: 'listening', label: 'Nghe hiểu (Listening)', short: 'Listening' },
  { key: 'writing', label: 'Viết (Writing)', short: 'Writing' },
  { key: 'speaking', label: 'Nói (Speaking)', short: 'Speaking' },
];

const FULL4_DRAFT_STORAGE_KEY = 'zopa_placement_full4_draft';

function countEnglishWords(txt: string): number {
  const m = (txt || '').match(/[A-Za-z']+/g);
  return m ? m.length : 0;
}

function cefrToScore(cefr?: string, band?: number | null, accuracy?: number | null): number {
  if (typeof band === 'number' && band > 0) {
    return Math.min(100, Math.max(15, Math.round((band / 9) * 100)));
  }
  if (typeof accuracy === 'number' && accuracy >= 0 && accuracy <= 1) {
    return Math.min(100, Math.max(15, Math.round(accuracy * 100)));
  }
  const map: Record<string, number> = {
    'PRE-A1': 18,
    A1: 30,
    A2: 46,
    B1: 64,
    B2: 78,
    C1: 90,
    C2: 98,
  };
  const key = (cefr || '').trim().toUpperCase();
  return map[key] ?? 0;
}

function skillLabelVi(key?: string): string {
  const k = (key || '').toLowerCase();
  if (k === 'vocabulary' || k === 'vocab') return 'Từ vựng';
  if (k === 'grammar') return 'Ngữ pháp';
  if (k === 'reading') return 'Đọc hiểu';
  if (k === 'listening') return 'Nghe hiểu';
  if (k === 'writing') return 'Viết';
  if (k === 'speaking') return 'Nói';
  return key || 'Tổng hợp';
}

function confidenceBadgeMeta(confidence?: string, confidenceVi?: string): {
  label: string;
  cls: string;
} {
  const c = (confidence || '').toLowerCase();
  if (c === 'high') {
    return {
      label: confidenceVi || 'Độ tin cậy: Cao (Đủ dữ liệu 4–6 kỹ năng)',
      cls: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-200',
    };
  }
  if (c === 'medium') {
    return {
      label: confidenceVi || 'Độ tin cậy: Trung bình (Ước lượng thích ứng)',
      cls: 'bg-sky-500/15 text-sky-800 dark:text-sky-200',
    };
  }
  return {
    label: confidenceVi || 'Độ tin cậy: Sơ bộ (Cần làm thêm bài 4 kỹ năng để chắc chắn hơn)',
    cls: 'bg-amber-500/15 text-amber-800 dark:text-amber-200',
  };
}

/** Clean inline SVG 6-skill radar chart with explicit unassessed labels */
const SixSkillRadarChart: React.FC<{
  skills?: Record<string, PlacementSkillEstimate>;
}> = ({ skills }) => {
  const cx = 130;
  const cy = 120;
  const maxR = 82;
  const levels = [0.25, 0.5, 0.75, 1];

  const getSkillData = (key: string) => {
    const entry = skills?.[key];
    const isUnassessed =
      !entry ||
      entry.status === 'unassessed' ||
      (!entry.cefr && entry.band === undefined && entry.score === undefined && entry.accuracy === undefined);
    const val = isUnassessed ? 0 : cefrToScore(entry?.cefr ?? undefined, entry?.band ?? null, entry?.accuracy ?? null);
    return { entry, isUnassessed, val };
  };

  const angleFor = (idx: number) => (Math.PI * 2 * idx) / 6 - Math.PI / 2;

  const polygonPoints = SIX_SKILLS.map((s, idx) => {
    const { val, isUnassessed } = getSkillData(s.key);
    const r = isUnassessed ? 0 : (val / 100) * maxR;
    const a = angleFor(idx);
    return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
  }).join(' ');

  return (
    <div className="grid grid-cols-1 items-center gap-4 lg:grid-cols-12">
      <div className="flex justify-center lg:col-span-5">
        <svg
          viewBox="0 0 260 245"
          className="h-56 w-60 max-w-full overflow-visible"
          role="img"
          aria-label="Biểu đồ năng lực 6 kỹ năng tiếng Anh"
        >
          {levels.map((lv) => {
            const pts = SIX_SKILLS.map((_, i) => {
              const r = maxR * lv;
              const a = angleFor(i);
              return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
            }).join(' ');
            return (
              <polygon
                key={lv}
                points={pts}
                fill="none"
                stroke="currentColor"
                strokeOpacity={0.16}
                strokeWidth={1}
                className="text-slate-500 dark:text-slate-400"
              />
            );
          })}

          {SIX_SKILLS.map((s, idx) => {
            const a = angleFor(idx);
            const x2 = cx + maxR * Math.cos(a);
            const y2 = cy + maxR * Math.sin(a);
            const lx = cx + (maxR + 18) * Math.cos(a);
            const ly = cy + (maxR + 14) * Math.sin(a);
            const { isUnassessed } = getSkillData(s.key);
            return (
              <g key={s.key}>
                <line
                  x1={cx}
                  y1={cy}
                  x2={x2}
                  y2={y2}
                  stroke="currentColor"
                  strokeOpacity={0.18}
                  strokeWidth={1}
                  className="text-slate-500 dark:text-slate-400"
                />
                <text
                  x={lx}
                  y={ly}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  className={`text-[9px] font-bold ${
                    isUnassessed
                      ? 'fill-slate-400 dark:fill-slate-500'
                      : 'fill-slate-700 dark:fill-slate-200'
                  }`}
                >
                  {s.short}
                </text>
              </g>
            );
          })}

          <polygon
            points={polygonPoints}
            fill="rgba(79, 70, 229, 0.22)"
            stroke="rgb(79, 70, 229)"
            strokeWidth={2}
            strokeLinejoin="round"
          />

          {SIX_SKILLS.map((s, idx) => {
            const { val, isUnassessed } = getSkillData(s.key);
            if (isUnassessed) return null;
            const r = (val / 100) * maxR;
            const a = angleFor(idx);
            return (
              <circle
                key={s.key}
                cx={cx + r * Math.cos(a)}
                cy={cy + r * Math.sin(a)}
                r={3.5}
                fill="rgb(13, 148, 136)"
                stroke="#ffffff"
                strokeWidth={1.5}
              />
            );
          })}
        </svg>
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:col-span-7">
        {SIX_SKILLS.map((s) => {
          const { entry, isUnassessed, val } = getSkillData(s.key);
          return (
            <div
              key={s.key}
              className="surface-paper rounded-xl p-3 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-slate-800 dark:text-slate-100">{s.label}</span>
                {isUnassessed ? (
                  <span className="rounded-full bg-slate-200/80 px-2 py-0.5 text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                    Chưa đánh giá
                  </span>
                ) : (
                  <span className="rounded-full bg-indigo-500/12 px-2 py-0.5 font-mono text-[10px] font-extrabold text-indigo-700 dark:bg-indigo-400/20 dark:text-indigo-200">
                    {entry?.cefr ? entry.cefr : ''}
                    {entry?.band !== undefined && entry?.band !== null ? ` · Band ${entry.band}` : ''}
                  </span>
                )}
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                <div
                  className={`h-full rounded-full transition-[width] duration-300 ${
                    isUnassessed ? 'bg-slate-300 dark:bg-slate-700' : 'bg-indigo-600 dark:bg-indigo-400'
                  }`}
                  style={{ width: `${isUnassessed ? 0 : Math.max(10, val)}%` }}
                />
              </div>
              <p className="mt-1.5 text-[11px] text-slate-600 dark:text-slate-300">
                {isUnassessed
                  ? 'Chưa được đo trong chế độ này — chọn Đánh giá toàn diện để kiểm tra.'
                  : entry?.score !== undefined && entry?.total !== undefined
                    ? `Đúng ${entry.score}/${entry.total} câu`
                    : entry?.feedback_vi || 'Đã ghi nhận dữ liệu đánh giá.'}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const PlacementTestStudio: React.FC<PlacementTestStudioProps> = ({
  onCompleted,
  onOpenPlan,
}) => {
  const [pathway, setPathway] = useState<PlacementPathway>('quick');
  const [selectedTrackId, setSelectedTrackId] = useState<string>('general');

  // Shared Diagnostic Report & History
  const [activeReport, setActiveReport] = useState<PlacementRecord | null>(null);
  const [historyList, setHistoryList] = useState<PlacementRecord[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Adaptive Engine State (Quick + Personalized non-preschool)
  const [adaptiveSessionId, setAdaptiveSessionId] = useState<string | null>(null);
  const [adaptiveQuestion, setAdaptiveQuestion] = useState<AdaptiveQuestion | null>(null);
  const [adaptiveIndex, setAdaptiveIndex] = useState(0);
  const [adaptiveTotal, setAdaptiveTotal] = useState(10);
  const [adaptiveSelectedOpt, setAdaptiveSelectedOpt] = useState<number | null>(null);
  const [adaptiveDoneReady, setAdaptiveDoneReady] = useState(false);
  const [adaptiveLoading, setAdaptiveLoading] = useState(false);
  const [adaptiveSubmitting, setAdaptiveSubmitting] = useState(false);
  const [adaptivePlayingAudio, setAdaptivePlayingAudio] = useState(false);

  // Preschool Readiness State
  const [preschoolItems, setPreschoolItems] = useState<PreschoolItem[]>(BUILTIN_PRESCHOOL_ITEMS);
  const [preschoolStarted, setPreschoolStarted] = useState(false);
  const [preschoolAnswers, setPreschoolAnswers] = useState<Record<string, number>>({});
  const [preschoolSubmitting, setPreschoolSubmitting] = useState(false);
  const [preschoolPlayingId, setPreschoolPlayingId] = useState<string | null>(null);

  // Comprehensive 4-skill state + Autosave/Resume + Mic Check
  const [fullPaper, setFullPaper] = useState<Full4SkillPaper | null>(null);
  const [fullLoading, setFullLoading] = useState(false);
  const [fullTab, setFullTab] = useState<FullSkillTab>('listening');
  const [listeningAns, setListeningAns] = useState<Record<string, number>>({});
  const [readingAns, setReadingAns] = useState<Record<string, number>>({});
  const [writing1, setWriting1] = useState('');
  const [writing2, setWriting2] = useState('');
  const [speakingMap, setSpeakingMap] = useState<Record<string, string>>({});
  const [fullSubmitting, setFullSubmitting] = useState(false);
  const [showFullConfirm, setShowFullConfirm] = useState(false);
  const [playingPartId, setPlayingPartId] = useState<string | null>(null);
  const [showScriptIds, setShowScriptIds] = useState<Record<string, boolean>>({});
  const [recordingPromptId, setRecordingPromptId] = useState<string | null>(null);
  const [micCheckState, setMicCheckState] = useState<'idle' | 'checking' | 'ready' | 'unavailable'>('idle');
  const [micCheckMsg, setMicCheckMsg] = useState<string | null>(null);
  const [draftRestoredNotice, setDraftRestoredNotice] = useState(false);
  const [draftSavedAt, setDraftSavedAt] = useState<string | null>(null);

  const startedAtRef = useRef<number>(Date.now());
  const recognitionRef = useRef<{ stop?: () => void } | null>(null);
  const draftHydratedRef = useRef(false);

  const selectedTrack = useMemo(
    () => PERSONALIZED_TRACKS.find((t) => t.id === selectedTrackId) || PERSONALIZED_TRACKS[5],
    [selectedTrackId]
  );

  const loadHistory = useCallback(() => {
    setHistoryLoading(true);
    apiGet<{ history?: PlacementRecord[]; items?: PlacementRecord[] }>('/api/placement/history')
      .then((res) => {
        const list = res?.history || res?.items || [];
        setHistoryList(Array.isArray(list) ? list : []);
      })
      .catch(() => {
        // Optional history endpoint
      })
      .finally(() => setHistoryLoading(false));
  }, []);

  useEffect(() => {
    loadHistory();
    apiGet<{ placement?: PlacementRecord | null }>('/api/placement/latest')
      .then((res) => {
        if (res?.placement) {
          setActiveReport(res.placement);
        }
      })
      .catch(() => {});

    const unsubAudio = zopaAudio.subscribe((st) => {
      if (!st.playing) {
        setPlayingPartId(null);
        setAdaptivePlayingAudio(false);
        setPreschoolPlayingId(null);
      }
    });
    return () => {
      unsubAudio();
      zopaAudio.stopAll();
      try {
        recognitionRef.current?.stop?.();
      } catch {
        // ignore
      }
    };
  }, [loadHistory]);

  const isActivelyTesting =
    !activeReport &&
    ((Boolean(adaptiveSessionId) && (pathway === 'quick' || pathway === 'personalized')) ||
      preschoolStarted ||
      (pathway === 'full4' && Boolean(fullPaper)));

  // Minimize distracting floating animations and prevent overlay occlusion while testing
  useEffect(() => {
    zopaBus.setStrictExam(isActivelyTesting);
    return () => {
      zopaBus.setStrictExam(false);
    };
  }, [isActivelyTesting]);

  // Load Full 4-skill paper + hydrate Autosave Draft when entering full4
  useEffect(() => {
    if (pathway !== 'full4') return;
    if (!fullPaper) {
      setFullLoading(true);
      startedAtRef.current = Date.now();
      apiGet<Full4SkillPaper>('/api/placement/full-4skills')
        .then((res) => {
          setFullPaper(res);
          setError(null);
        })
        .catch((err) => {
          setError(err instanceof Error ? err.message : 'Không thể tải đề kiểm tra toàn diện.');
        })
        .finally(() => setFullLoading(false));
    }

    if (!draftHydratedRef.current) {
      draftHydratedRef.current = true;
      let localDraft: Full4DraftPayload | null = null;
      try {
        const raw = localStorage.getItem(FULL4_DRAFT_STORAGE_KEY);
        if (raw) localDraft = JSON.parse(raw) as Full4DraftPayload;
      } catch {
        localDraft = null;
      }

      apiGet<{ draft?: Full4DraftPayload | null }>('/api/placement/draft')
        .then((res) => {
          const d = res?.draft && !res.draft.cleared ? res.draft : localDraft;
          if (!d || d.cleared) return;
          const hasData =
            Object.keys(d.listening_answers || {}).length > 0 ||
            Object.keys(d.reading_answers || {}).length > 0 ||
            Boolean((d.writing_task1 || '').trim()) ||
            Boolean((d.writing_task2 || '').trim()) ||
            Object.keys(d.speaking_responses || {}).length > 0;
          if (hasData) {
            if (d.listening_answers) setListeningAns(d.listening_answers);
            if (d.reading_answers) setReadingAns(d.reading_answers);
            if (typeof d.writing_task1 === 'string') setWriting1(d.writing_task1);
            if (typeof d.writing_task2 === 'string') setWriting2(d.writing_task2);
            if (d.speaking_responses) setSpeakingMap(d.speaking_responses);
            if (d.active_tab) setFullTab(d.active_tab);
            setDraftRestoredNotice(true);
          }
        })
        .catch(() => {
          if (localDraft && !localDraft.cleared) {
            if (localDraft.listening_answers) setListeningAns(localDraft.listening_answers);
            if (localDraft.reading_answers) setReadingAns(localDraft.reading_answers);
            if (typeof localDraft.writing_task1 === 'string') setWriting1(localDraft.writing_task1);
            if (typeof localDraft.writing_task2 === 'string') setWriting2(localDraft.writing_task2);
            if (localDraft.speaking_responses) setSpeakingMap(localDraft.speaking_responses);
            setDraftRestoredNotice(true);
          }
        });
    }
  }, [pathway, fullPaper]);

  // Autosave Full 4-skill draft to localStorage + backend
  useEffect(() => {
    if (pathway !== 'full4' || !fullPaper) return;
    const hasData =
      Object.keys(listeningAns).length > 0 ||
      Object.keys(readingAns).length > 0 ||
      writing1.trim().length > 0 ||
      writing2.trim().length > 0 ||
      Object.keys(speakingMap).length > 0;
    if (!hasData) return;

    const payload: Full4DraftPayload = {
      listening_answers: listeningAns,
      reading_answers: readingAns,
      writing_task1: writing1,
      writing_task2: writing2,
      speaking_responses: speakingMap,
      active_tab: fullTab,
      updated_at: new Date().toISOString(),
    };

    try {
      localStorage.setItem(FULL4_DRAFT_STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // ignore storage quota
    }

    const timer = window.setTimeout(() => {
      apiPost('/api/placement/draft', payload)
        .then(() => {
          const now = new Date();
          setDraftSavedAt(
            `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
          );
        })
        .catch(() => {
          // localStorage backup still preserved
        });
    }, 1200);

    return () => window.clearTimeout(timer);
  }, [pathway, fullPaper, listeningAns, readingAns, writing1, writing2, speakingMap, fullTab]);

  const clearFullDraft = () => {
    setListeningAns({});
    setReadingAns({});
    setWriting1('');
    setWriting2('');
    setSpeakingMap({});
    setShowFullConfirm(false);
    setDraftRestoredNotice(false);
    setDraftSavedAt(null);
    try {
      localStorage.removeItem(FULL4_DRAFT_STORAGE_KEY);
    } catch {
      // ignore
    }
    apiPost('/api/placement/draft', { cleared: true }).catch(() => {});
  };

  // Start Adaptive Session (for quick OR personalized non-preschool)
  const handleStartAdaptive = async (opts: {
    pathwayName: string;
    ageGroup: string;
    goal: string;
    targetExam: string;
  }) => {
    zopaAudio.stopAll();
    setError(null);
    setAdaptiveLoading(true);
    setAdaptiveDoneReady(false);
    setAdaptiveSelectedOpt(null);
    setActiveReport(null);
    try {
      const res = await apiPost<AdaptiveStartResponse>('/api/placement/adaptive/start', {
        pathway: opts.pathwayName,
        age_group: opts.ageGroup,
        goal: opts.goal,
        target_exam: opts.targetExam,
      });
      const firstQ = res.question || res.next_question || (res.questions && res.questions[0]) || null;
      setAdaptiveSessionId(res.session_id || 'adaptive-session');
      setAdaptiveQuestion(firstQ);
      setAdaptiveIndex(res.current_index ?? 1);
      setAdaptiveTotal(res.total_questions || res.target_length || 10);
      if (!firstQ) {
        setError('Không nhận được câu hỏi khởi đầu từ hệ thống thích ứng.');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể khởi tạo bài đánh giá thích ứng.');
    } finally {
      setAdaptiveLoading(false);
    }
  };

  const handleConfirmAdaptiveAnswer = async () => {
    if (!adaptiveSessionId || !adaptiveQuestion || adaptiveSelectedOpt === null || adaptiveSubmitting) {
      return;
    }
    zopaAudio.stopAll();
    setAdaptiveSubmitting(true);
    setError(null);
    try {
      const res = await apiPost<AdaptiveAnswerResponse>('/api/placement/adaptive/answer', {
        session_id: adaptiveSessionId,
        question_id: adaptiveQuestion.id,
        answer_index: adaptiveSelectedOpt,
      });
      const nextQ = res.next_question || res.question || null;
      const isFinished = Boolean(res.completed || res.ready_to_finish || res.done || !nextQ);
      setAdaptiveSelectedOpt(null);
      if (isFinished) {
        setAdaptiveDoneReady(true);
        setAdaptiveQuestion(null);
      } else {
        setAdaptiveQuestion(nextQ);
        const answeredCount = res.progress?.answered ?? res.answered_count;
        setAdaptiveIndex((prev) =>
          res.current_index ?? (answeredCount !== undefined ? answeredCount + 1 : prev + 1)
        );
        const nextTotal = res.progress?.total ?? res.total_questions ?? res.target_length;
        if (nextTotal) {
          setAdaptiveTotal(nextTotal);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể ghi nhận câu trả lời.');
    } finally {
      setAdaptiveSubmitting(false);
    }
  };

  const handleFinishAdaptive = async () => {
    if (!adaptiveSessionId || adaptiveSubmitting) return;
    setAdaptiveSubmitting(true);
    setError(null);
    try {
      const report = await apiPost<PlacementRecord>('/api/placement/adaptive/finish', {
        session_id: adaptiveSessionId,
      });
      setActiveReport({
        ...report,
        cefr_level: report.cefr_level || report.overall_cefr || 'A2',
      });
      setAdaptiveSessionId(null);
      setAdaptiveQuestion(null);
      setAdaptiveDoneReady(false);
      loadHistory();
      onCompleted?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể hoàn tất chấm điểm.');
    } finally {
      setAdaptiveSubmitting(false);
    }
  };

  const handleStartPreschool = async () => {
    zopaAudio.stopAll();
    setError(null);
    setActiveReport(null);
    setPreschoolAnswers({});
    setPreschoolStarted(true);
    try {
      const res = await apiPost<AdaptiveStartResponse>('/api/placement/adaptive/start', {
        pathway: 'preschool_readiness',
        age_group: 'preschool',
        goal: 'preschool_readiness',
        target_exam: '',
      });
      const list = (res.items || res.questions || []) as Array<Partial<PreschoolItem>>;
      if (list.length > 0) {
        setPreschoolItems(
          list.map((item, idx) => ({
            id: String(item.id || `pre_${idx + 1}`),
            emoji: item.emoji || BUILTIN_PRESCHOOL_ITEMS[idx % BUILTIN_PRESCHOOL_ITEMS.length].emoji,
            spoken_text: item.spoken_text || item.script || item.prompt || 'Hello',
            prompt: item.prompt || 'Nghe chậm 0.65x và chạm vào hình phù hợp:',
            options: Array.isArray(item.options) && item.options.length > 0
              ? item.options
              : BUILTIN_PRESCHOOL_ITEMS[idx % BUILTIN_PRESCHOOL_ITEMS.length].options,
          }))
        );
      } else {
        setPreschoolItems(BUILTIN_PRESCHOOL_ITEMS);
      }
    } catch {
      setPreschoolItems(BUILTIN_PRESCHOOL_ITEMS);
    }
  };

  const handleSubmitPreschool = async () => {
    if (preschoolSubmitting) return;
    zopaAudio.stopAll();
    setPreschoolSubmitting(true);
    setError(null);
    try {
      const report = await apiPost<PlacementRecord>('/api/placement/preschool/submit', {
        answers: preschoolAnswers,
      });
      setActiveReport({
        ...report,
        mode: 'preschool_readiness',
        certified_cefr: false,
        cefr_level: report.cefr_level || '',
      });
      setPreschoolStarted(false);
      loadHistory();
      onCompleted?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể gửi hoạt động làm quen Mầm non.');
    } finally {
      setPreschoolSubmitting(false);
    }
  };

  const handlePlayListeningPart = async (part: Full4SkillListeningPart) => {
    if (playingPartId === part.id) {
      zopaAudio.stopAll();
      setPlayingPartId(null);
      return;
    }
    setPlayingPartId(part.id);
    const accent = part.accent?.toUpperCase().includes('UK') ? 'UK' : 'US';
    await zopaAudio.playTts(part.script, accent, 0.96);
  };

  const handleCheckMic = async () => {
    setMicCheckState('checking');
    setMicCheckMsg(null);
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setMicCheckState('unavailable');
        setMicCheckMsg('Trình duyệt không hỗ trợ truy cập Micro — bạn vẫn có thể nhập văn bản Speaking bên dưới.');
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
      setMicCheckState('ready');
      setMicCheckMsg('Micro đã sẵn sàng! Bạn có thể bấm Ghi âm hoặc nhập trực tiếp nếu muốn chỉnh sửa.');
    } catch {
      setMicCheckState('unavailable');
      setMicCheckMsg('Chưa cấp quyền Micro hoặc thiết bị không có Micro — hãy dùng ô nhập văn bản Speaking bên dưới.');
    }
  };

  const handleToggleSpeechRec = (promptId: string) => {
    if (recordingPromptId === promptId) {
      try {
        recognitionRef.current?.stop?.();
      } catch {
        // ignore
      }
      setRecordingPromptId(null);
      return;
    }
    const SpeechRecCtor =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
    if (!SpeechRecCtor) {
      setError('Trình duyệt hiện tại không hỗ trợ nhận diện giọng nói trực tiếp — hãy nhập câu trả lời bằng văn bản bên dưới.');
      return;
    }
    try {
      const rec = new SpeechRecCtor() as {
        lang: string;
        interimResults: boolean;
        continuous: boolean;
        onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onerror: (() => void) | null;
        onend: (() => void) | null;
        start: () => void;
        stop: () => void;
      };
      rec.lang = 'en-US';
      rec.interimResults = true;
      rec.continuous = true;
      rec.onresult = (e) => {
        const chunks: string[] = [];
        for (let i = 0; i < e.results.length; i += 1) {
          chunks.push(e.results[i][0]?.transcript || '');
        }
        setSpeakingMap((prev) => ({ ...prev, [promptId]: chunks.join(' ').trim() }));
      };
      rec.onerror = () => setRecordingPromptId(null);
      rec.onend = () => setRecordingPromptId(null);
      recognitionRef.current = rec;
      setRecordingPromptId(promptId);
      rec.start();
    } catch {
      setRecordingPromptId(null);
      setError('Không thể khởi tạo micro. Bạn có thể gõ câu trả lời Speaking vào ô bên dưới.');
    }
  };

  const handleSubmitFull4Skill = async () => {
    if (fullSubmitting) return;
    zopaAudio.stopAll();
    setFullSubmitting(true);
    setError(null);
    const elapsedSec = Math.max(30, Math.round((Date.now() - startedAtRef.current) / 1000));
    try {
      const res = await apiPost<PlacementRecord>('/api/placement/full-4skills/submit', {
        listening_answers: listeningAns,
        reading_answers: readingAns,
        writing_task1: writing1,
        writing_task2: writing2,
        speaking_responses: speakingMap,
        elapsed_sec: elapsedSec,
      });
      setActiveReport({
        ...res,
        cefr_level: res.overall_cefr || res.cefr_level || 'B1',
      });
      clearFullDraft();
      loadHistory();
      onCompleted?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể chấm bài toàn diện.');
    } finally {
      setFullSubmitting(false);
      setShowFullConfirm(false);
    }
  };

  const resetForRetake = () => {
    zopaAudio.stopAll();
    setActiveReport(null);
    setAdaptiveSessionId(null);
    setAdaptiveQuestion(null);
    setAdaptiveDoneReady(false);
    setAdaptiveSelectedOpt(null);
    setPreschoolStarted(false);
    setPreschoolAnswers({});
    setShowFullConfirm(false);
    setError(null);
  };

  const totalListeningQs = useMemo(
    () => (fullPaper?.listening_parts || []).reduce((acc, p) => acc + p.questions.length, 0),
    [fullPaper]
  );
  const totalReadingQs = useMemo(
    () => (fullPaper?.reading_passages || []).reduce((acc, r) => acc + r.questions.length, 0),
    [fullPaper]
  );
  const speakingAnsweredCount = useMemo(
    () => (fullPaper?.speaking_prompts || []).filter((sp) => (speakingMap[sp.id] || '').trim().length > 0).length,
    [fullPaper, speakingMap]
  );
  const writingAnsweredCount = (writing1.trim().length > 0 ? 1 : 0) + (writing2.trim().length > 0 ? 1 : 0);

  const isAdaptiveRunning = Boolean(adaptiveSessionId && (adaptiveQuestion || adaptiveDoneReady));
  const confMeta = confidenceBadgeMeta(activeReport?.confidence, activeReport?.confidence_vi);

  return (
    <div className="space-y-5" data-testid="placement-test-studio">
      {/* Studio Header & 3-Pathway Switcher */}
      <LiquidGlassCard className="p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div className="space-y-1.5">
            <span className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1 text-xs font-bold text-indigo-700 dark:text-sky-300">
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>Đánh giá năng lực tiếng Anh · Minh bạch & Thích ứng</span>
            </span>
            <h2 className="text-xl font-extrabold text-[#1A2642] dark:text-white">
              Kiểm tra trình độ đầu vào & Phân tích 6 kỹ năng
            </h2>
            <p className="max-w-2xl text-xs leading-relaxed text-[#505F7D] dark:text-slate-300">
              Chọn lộ trình đánh giá phù hợp nhất: kiểm tra nhanh thích ứng, đánh giá toàn diện 4–6 kỹ năng có lưu nháp tự động, hoặc bài đo cá nhân hóa theo độ tuổi & mục tiêu.
            </p>
          </div>

          <LiquidSegmentedControl<PlacementPathway>
            ariaLabel="Chọn phương thức kiểm tra trình độ"
            layoutId="placement-pathway-pill"
            value={pathway}
            onChange={(next) => {
              zopaAudio.stopAll();
              setPathway(next);
              setError(null);
            }}
            options={[
              { value: 'quick', label: 'Nhanh thích ứng (5–10p)' },
              { value: 'full4', label: 'Toàn diện (30–45p)' },
              { value: 'personalized', label: 'Theo độ tuổi & mục tiêu' },
            ]}
          />
        </div>
      </LiquidGlassCard>

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* DIAGNOSTIC REPORT UI */}
      {activeReport && !isAdaptiveRunning && !preschoolStarted && (
        <LiquidGlassCard
          data-testid="placement-diagnostic-report"
          className="space-y-5 border-indigo-200/80 bg-gradient-to-br from-indigo-50/70 via-white/85 to-teal-50/65 p-5 sm:p-6 dark:border-indigo-700/50 dark:from-slate-900/85 dark:to-teal-950/35"
        >
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div className="flex items-center gap-4">
              <div className="flex h-[84px] w-[94px] shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-gradient-to-br from-teal-500/20 to-indigo-500/20 ring-1 ring-white/70">
                <React.Suspense
                  fallback={
                    <img
                      src="/assets/brand/zopa-official-avatar.png"
                      alt="Linh vật Zopa"
                      className="h-16 w-16 object-contain"
                    />
                  }
                >
                  <ZopaMascot3D
                    modelId="robot"
                    action="Wave"
                    expression="celebrating"
                    compact
                    className="h-full w-full"
                  />
                </React.Suspense>
              </div>
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  {activeReport.mode === 'preschool_readiness' ? (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-600 px-3 py-0.5 text-xs font-extrabold text-white">
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>{activeReport.readiness_badge || 'Làm quen mầm non — không phải chứng chỉ CEFR'}</span>
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3 py-0.5 font-mono text-xs font-extrabold text-white">
                      <Award className="h-3.5 w-3.5" />
                      <span>
                        Ước lượng CEFR: {activeReport.display_cefr || activeReport.cefr_level || activeReport.overall_cefr}
                        {activeReport.overall_band ? ` · IELTS ~${activeReport.overall_band}` : ''}
                      </span>
                    </span>
                  )}

                  {activeReport.toeic_estimate ? (
                    <span className="rounded-full bg-sky-500/15 px-3 py-0.5 font-mono text-xs font-bold text-sky-800 dark:text-sky-200">
                      TOEIC ~{activeReport.toeic_estimate}
                    </span>
                  ) : null}

                  <span className={`rounded-full px-3 py-0.5 text-[11px] font-bold ${confMeta.cls}`}>
                    {confMeta.label}
                  </span>
                </div>

                <h3 className="text-base font-extrabold text-[#1A2642] dark:text-white">
                  {activeReport.mode === 'preschool_readiness'
                    ? 'Hoàn thành hoạt động làm quen cùng Zopa (Làm quen mầm non — không phải chứng chỉ CEFR)'
                    : `Báo cáo chẩn đoán năng lực (${activeReport.display_cefr || activeReport.cefr_level || activeReport.overall_cefr})`}
                </h3>
                {activeReport.recommendation_vi && (
                  <p className="text-xs leading-relaxed text-[#505F7D] dark:text-slate-300">
                    {activeReport.recommendation_vi}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={resetForRetake}
                data-testid="placement-retake-btn"
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Kiểm tra lại trình độ</span>
              </button>
              {onOpenPlan && (
                <MagneticGlassButton
                  variant="ocean"
                  size="sm"
                  onClick={onOpenPlan}
                  data-testid="placement-open-plan-btn"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Lộ trình học cá nhân hóa</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </MagneticGlassButton>
              )}
            </div>
          </div>

          {/* 6-Skill Inline SVG Radar & Breakdown */}
          {activeReport.mode !== 'preschool_readiness' && (
            <div className="rounded-2xl border border-white/70 bg-white/60 p-4 dark:border-slate-700/70 dark:bg-slate-900/45">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-extrabold uppercase tracking-wide text-slate-700 dark:text-slate-200">
                  Biểu đồ 6 kỹ năng (Từ vựng · Ngữ pháp · Đọc · Nghe · Viết · Nói)
                </h4>
                {activeReport.evidence_summary_vi && (
                  <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                    {activeReport.evidence_summary_vi}
                  </span>
                )}
              </div>
              <SixSkillRadarChart skills={activeReport.skills} />
            </div>
          )}

          {/* Strengths / Weaknesses / Common Errors */}
          {(activeReport.strengths?.length ||
            activeReport.weaknesses?.length ||
            activeReport.common_errors?.length) ? (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              <div className="surface-paper rounded-xl p-3.5 text-xs">
                <p className="font-extrabold text-emerald-700 dark:text-emerald-300">Điểm mạnh nổi bật</p>
                <ul className="mt-2 space-y-1 text-slate-700 dark:text-slate-300">
                  {(activeReport.strengths || ['Hoàn thành tốt các câu hỏi nền tảng']).map((item, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="surface-paper rounded-xl p-3.5 text-xs">
                <p className="font-extrabold text-amber-700 dark:text-amber-300">Điểm cần ưu tiên cải thiện</p>
                <ul className="mt-2 space-y-1 text-slate-700 dark:text-slate-300">
                  {(activeReport.weaknesses || [`Củng cố ${skillLabelVi(activeReport.weakest_skill)}`]).map((item, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="surface-paper rounded-xl p-3.5 text-xs">
                <p className="font-extrabold text-rose-700 dark:text-rose-300">Lỗi thường gặp ghi nhận</p>
                <ul className="mt-2 space-y-1 text-slate-700 dark:text-slate-300">
                  {(activeReport.common_errors?.length
                    ? activeReport.common_errors
                    : ['Chưa ghi nhận nhóm lỗi lặp lại đáng kể']).map((item, i) => {
                    const label =
                      typeof item === 'string'
                        ? item
                        : `${item.label_vi || item.tag || 'Lỗi cần lưu ý'}${item.count ? ` (${item.count} lần)` : ''}`;
                    return (
                      <li key={i} className="flex items-start gap-1.5">
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500" />
                        <span>{label}</span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </div>
          ) : null}

          {/* Honest Assessment Limitations Notice */}
          <div className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 bg-white/75 px-3.5 py-2.5 text-[11px] leading-relaxed text-slate-600 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-indigo-500" />
            <div>
              <strong className="text-slate-800 dark:text-slate-100">Giới hạn đánh giá: </strong>
              {activeReport.limitations_vi ||
                (activeReport.mode === 'preschool_readiness'
                  ? 'Làm quen mầm non — không phải chứng chỉ CEFR. Kết quả chỉ nhằm gợi ý hoạt động vui học phù hợp độ tuổi.'
                  : 'Đây là ước lượng chẩn đoán nội bộ để thiết kế lộ trình học tập, không phải chứng chỉ CEFR/IELTS/TOEIC chính thức. Các kỹ năng chưa làm bài được đánh dấu rõ là "Chưa đánh giá".')}
            </div>
          </div>
        </LiquidGlassCard>
      )}

      {/* PATHWAY 1: QUICK ADAPTIVE (5–10 mins) */}
      {pathway === 'quick' && (
        <div className="space-y-4">
          {!isAdaptiveRunning ? (
            <div className="surface-paper rounded-2xl p-6 space-y-4">
              <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
                <div className="space-y-1.5">
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300">
                    5–10 phút · Thuật toán thích ứng A1 → B2
                  </span>
                  <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">
                    Đánh giá nhanh thích ứng (Từ vựng · Ngữ pháp · Đọc · Nghe)
                  </h3>
                  <p className="max-w-2xl text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    Độ khó câu hỏi tự động tăng hoặc giảm theo từng câu trả lời của bạn. Hệ thống giữ bí mật đáp án trong lúc làm bài và chỉ tổng hợp báo cáo sau khi bạn xác nhận nộp bài.
                  </p>
                </div>
                <MagneticGlassButton
                  variant="ocean"
                  size="md"
                  disabled={adaptiveLoading}
                  onClick={() =>
                    handleStartAdaptive({
                      pathwayName: 'quick',
                      ageGroup: 'adult',
                      goal: 'general',
                      targetExam: '',
                    })
                  }
                  data-testid="placement-start-quick-adaptive-btn"
                >
                  {adaptiveLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  <span>Bắt đầu kiểm tra nhanh</span>
                </MagneticGlassButton>
              </div>
            </div>
          ) : (
            <AdaptiveStepRunner
              question={adaptiveQuestion}
              index={adaptiveIndex}
              total={adaptiveTotal}
              selectedOpt={adaptiveSelectedOpt}
              doneReady={adaptiveDoneReady}
              submitting={adaptiveSubmitting}
              playingAudio={adaptivePlayingAudio}
              onSelectOpt={setAdaptiveSelectedOpt}
              onPlayAudio={async (script, accent) => {
                if (adaptivePlayingAudio) {
                  zopaAudio.stopAll();
                  setAdaptivePlayingAudio(false);
                  return;
                }
                setAdaptivePlayingAudio(true);
                await zopaAudio.playTts(script, accent?.toUpperCase().includes('UK') ? 'UK' : 'US', 0.95);
              }}
              onConfirmAnswer={handleConfirmAdaptiveAnswer}
              onFinish={handleFinishAdaptive}
              onCancel={resetForRetake}
            />
          )}
        </div>
      )}

      {/* PATHWAY 2: COMPREHENSIVE 4-SKILL / 6-SKILL (30–45 mins) */}
      {pathway === 'full4' && (
        <div className="space-y-4">
          {fullLoading || !fullPaper ? (
            <div className="aurora-glass flex items-center gap-2 rounded-2xl p-6 text-sm text-[#505F7D] dark:text-slate-300">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang tải đề đánh giá toàn diện 4–6 kỹ năng...</span>
            </div>
          ) : (
            <>
              {draftRestoredNotice && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-teal-300/80 bg-teal-50/80 px-4 py-2.5 text-xs font-semibold text-teal-900 dark:border-teal-700/60 dark:bg-teal-950/40 dark:text-teal-200">
                  <span className="inline-flex items-center gap-1.5">
                    <Save className="h-3.5 w-3.5" />
                    Đã tự động khôi phục tiến độ bài làm trước đó của bạn.
                  </span>
                  <button
                    type="button"
                    onClick={clearFullDraft}
                    className="inline-flex items-center gap-1 rounded-lg border border-teal-400/60 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-teal-800 hover:bg-white dark:bg-slate-800 dark:text-teal-200"
                  >
                    <Trash2 className="h-3 w-3" />
                    <span>Xóa bản nháp làm lại</span>
                  </button>
                </div>
              )}

              {/* 4-Skill Tab Selector */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <LiquidSegmentedControl<FullSkillTab>
                  ariaLabel="Chọn phần thi toàn diện"
                  layoutId="placement-4skill-tab"
                  value={fullTab}
                  onChange={(t) => {
                    zopaAudio.stopAll();
                    setFullTab(t);
                  }}
                  options={[
                    { value: 'listening', label: `1. Nghe (${Object.keys(listeningAns).length}/${totalListeningQs})` },
                    { value: 'reading', label: `2. Đọc (${Object.keys(readingAns).length}/${totalReadingQs})` },
                    { value: 'writing', label: `3. Viết (${writingAnsweredCount}/2)` },
                    { value: 'speaking', label: `4. Nói (${speakingAnsweredCount}/${fullPaper.speaking_prompts.length})` },
                  ]}
                />
                <div className="flex flex-wrap items-center gap-2">
                  {draftSavedAt && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/12 px-2.5 py-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                      <Save className="h-3 w-3" />
                      <span>Đã lưu nháp {draftSavedAt}</span>
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white/75 px-3 py-1 text-[11px] font-bold text-slate-600 dark:bg-slate-800/75 dark:text-slate-300">
                    <Clock className="h-3.5 w-3.5 text-indigo-500" />
                    <span>Gợi ý ~{fullPaper.duration_mins} phút</span>
                  </span>
                </div>
              </div>

              {/* Tab 1: Listening */}
              {fullTab === 'listening' && (
                <div className="space-y-4">
                  {fullPaper.listening_parts.map((part) => {
                    const isPlaying = playingPartId === part.id;
                    const showScript = Boolean(showScriptIds[part.id]);
                    return (
                      <div key={part.id} className="surface-paper space-y-4 rounded-2xl p-5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <span className="rounded-full bg-sky-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-sky-800 dark:bg-sky-950/70 dark:text-sky-300">
                              {part.cefr} · Giọng {part.accent}
                            </span>
                            <h3 className="mt-1 text-base font-extrabold text-slate-900 dark:text-white">
                              {part.title}
                            </h3>
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => handlePlayListeningPart(part)}
                              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                            >
                              {isPlaying ? <Square className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
                              <span>{isPlaying ? 'Dừng audio' : 'Phát audio đề thi'}</span>
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setShowScriptIds((prev) => ({ ...prev, [part.id]: !prev[part.id] }))
                              }
                              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                            >
                              <Headphones className="h-3.5 w-3.5" />
                              <span>{showScript ? 'Ẩn lời thoại' : 'Lời thoại hỗ trợ'}</span>
                            </button>
                          </div>
                        </div>

                        {showScript && (
                          <div className="rounded-xl bg-slate-100 p-3 text-xs leading-relaxed text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                            {part.script}
                          </div>
                        )}

                        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                          {part.questions.map((q, qi) => (
                            <div key={q.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
                              <p className="text-xs font-bold text-slate-900 dark:text-slate-100">
                                {qi + 1}. {q.prompt}
                              </p>
                              <div className="mt-2 space-y-1.5">
                                {q.options.map((opt, oi) => (
                                  <button
                                    key={oi}
                                    type="button"
                                    onClick={() =>
                                      setListeningAns((prev) => ({ ...prev, [q.id]: oi }))
                                    }
                                    className={`w-full rounded-lg border px-2.5 py-1.5 text-left text-[11px] font-semibold ${
                                      listeningAns[q.id] === oi
                                        ? 'border-indigo-500 bg-indigo-50 text-indigo-900 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-100'
                                        : 'border-slate-200 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:text-slate-200'
                                    }`}
                                  >
                                    {String.fromCharCode(65 + oi)}. {opt}
                                  </button>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Tab 2: Reading */}
              {fullTab === 'reading' && (
                <div className="space-y-4">
                  {fullPaper.reading_passages.map((rp) => (
                    <div key={rp.id} className="surface-paper grid grid-cols-1 gap-5 rounded-2xl p-5 lg:grid-cols-12">
                      <div className="space-y-2 lg:col-span-6">
                        <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300">
                          {rp.cefr}
                        </span>
                        <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                          <BookOpen className="mr-1.5 inline h-4 w-4 text-emerald-600" />
                          {rp.title}
                        </h3>
                        <p className="whitespace-pre-line text-xs leading-6 text-slate-700 dark:text-slate-300">
                          {rp.passage}
                        </p>
                      </div>
                      <div className="space-y-3 lg:col-span-6">
                        {rp.questions.map((q, qi) => (
                          <div key={q.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
                            <p className="text-xs font-bold text-slate-900 dark:text-slate-100">
                              {qi + 1}. {q.prompt}
                            </p>
                            <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                              {q.options.map((opt, oi) => (
                                <button
                                  key={oi}
                                  type="button"
                                  onClick={() =>
                                    setReadingAns((prev) => ({ ...prev, [q.id]: oi }))
                                  }
                                  className={`rounded-lg border px-2.5 py-1.5 text-left text-[11px] font-semibold ${
                                    readingAns[q.id] === oi
                                      ? 'border-indigo-500 bg-indigo-50 text-indigo-900 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-100'
                                      : 'border-slate-200 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:text-slate-200'
                                  }`}
                                >
                                  {String.fromCharCode(65 + oi)}. {opt}
                                </button>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Tab 3: Writing */}
              {fullTab === 'writing' && (
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  {fullPaper.writing_tasks.map((wt, idx) => {
                    const val = idx === 0 ? writing1 : writing2;
                    const wc = countEnglishWords(val);
                    return (
                      <div key={wt.id} className="surface-paper space-y-3 rounded-2xl p-5">
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                            <PenTool className="mr-1.5 inline h-4 w-4 text-indigo-600" />
                            {wt.title}
                          </h3>
                          <span
                            className={`font-mono text-xs font-bold ${
                              wc >= wt.min_words
                                ? 'text-emerald-700 dark:text-emerald-300'
                                : 'text-teal-700 dark:text-teal-300'
                            }`}
                          >
                            {wc} / {wt.min_words} từ
                          </span>
                        </div>
                        <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-200">
                          {wt.prompt}
                        </p>
                        <p className="rounded-xl bg-amber-50 px-3 py-2 text-[11px] text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
                          {wt.tips_vi}
                        </p>
                        <textarea
                          rows={7}
                          value={val}
                          onChange={(e) => (idx === 0 ? setWriting1(e.target.value) : setWriting2(e.target.value))}
                          placeholder="Nhập bài viết tiếng Anh của bạn tại đây..."
                          className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs leading-relaxed text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                        />
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Tab 4: Speaking with explicit Micro Check & Typed Fallback */}
              {fullTab === 'speaking' && (
                <div className="space-y-4">
                  <div className="surface-paper flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4">
                    <div className="space-y-0.5 text-xs">
                      <p className="font-extrabold text-slate-900 dark:text-white">
                        Chuẩn bị thiết bị thu âm & Ghi âm trực tiếp
                      </p>
                      <p className="text-slate-600 dark:text-slate-300">
                        {micCheckMsg || 'Nhấn kiểm tra Micro trước khi nói, hoặc nhập câu trả lời bằng văn bản nếu bạn đang ở nơi ồn ào.'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={handleCheckMic}
                      data-testid="placement-mic-check-btn"
                      className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition-colors ${
                        micCheckState === 'ready'
                          ? 'bg-emerald-600 text-white'
                          : micCheckState === 'unavailable'
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-200'
                            : 'bg-indigo-600 text-white hover:bg-indigo-700'
                      }`}
                    >
                      <Mic className="h-3.5 w-3.5" />
                      <span>
                        {micCheckState === 'checking'
                          ? 'Đang kiểm tra Micro...'
                          : micCheckState === 'ready'
                            ? 'Micro sẵn sàng'
                            : 'Kiểm tra Micro & Chuẩn bị'}
                      </span>
                    </button>
                  </div>

                  {fullPaper.speaking_prompts.map((sp) => {
                    const txt = speakingMap[sp.id] || '';
                    const isRec = recordingPromptId === sp.id;
                    return (
                      <div key={sp.id} className="surface-paper space-y-3 rounded-2xl p-5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <span className="rounded-full bg-rose-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-rose-700 dark:bg-rose-950/70 dark:text-rose-300">
                              {sp.cefr}
                            </span>
                            <h3 className="mt-1 text-sm font-extrabold text-slate-900 dark:text-white">
                              {sp.title}
                            </h3>
                          </div>
                          <button
                            type="button"
                            onClick={() => handleToggleSpeechRec(sp.id)}
                            className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
                              isRec
                                ? 'bg-rose-600 text-white'
                                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                            }`}
                          >
                            <Mic className="h-3.5 w-3.5" />
                            <span>{isRec ? 'Đang ghi âm (Nhấn dừng)' : 'Ghi âm bằng giọng nói'}</span>
                          </button>
                        </div>
                        <p className="text-xs font-semibold text-slate-800 dark:text-slate-100">{sp.prompt}</p>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">{sp.guide_vi}</p>
                        <textarea
                          rows={3}
                          value={txt}
                          onChange={(e) => setSpeakingMap((prev) => ({ ...prev, [sp.id]: e.target.value }))}
                          placeholder="Bản ghi lời nói hoặc câu trả lời Speaking (tiếng Anh)..."
                          className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs leading-relaxed text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                        />
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Explicit Submission Confirmation before Grading */}
              {!showFullConfirm ? (
                <div className="liquid-glass-surface flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4">
                  <span className="text-xs text-[#505F7D] dark:text-slate-300">
                    Tiến độ hiện tại: Nghe {Object.keys(listeningAns).length}/{totalListeningQs} · Đọc{' '}
                    {Object.keys(readingAns).length}/{totalReadingQs} · Viết {writingAnsweredCount}/2 · Nói{' '}
                    {speakingAnsweredCount}/{fullPaper.speaking_prompts.length}
                  </span>
                  <MagneticGlassButton
                    variant="ocean"
                    size="md"
                    onClick={() => setShowFullConfirm(true)}
                    data-testid="placement-submit-full4-btn"
                  >
                    <Award className="h-4 w-4" />
                    <span>Kiểm tra lại & Nộp bài toàn diện</span>
                  </MagneticGlassButton>
                </div>
              ) : (
                <div
                  data-testid="placement-full4-confirm-box"
                  className="surface-paper space-y-3 rounded-2xl border-2 border-indigo-400/70 p-5"
                >
                  <h4 className="text-sm font-extrabold text-slate-900 dark:text-white">
                    Xác nhận nộp bài đánh giá toàn diện?
                  </h4>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Sau khi nộp bài, hệ thống sẽ chấm điểm các phần bạn đã làm (Nghe {Object.keys(listeningAns).length}/{totalListeningQs}, Đọc {Object.keys(readingAns).length}/{totalReadingQs}, Viết {writingAnsweredCount}/2, Nói {speakingAnsweredCount}/{fullPaper.speaking_prompts.length}) và cập nhật hồ sơ CEFR cùng lộ trình cá nhân hóa.
                  </p>
                  <div className="flex flex-wrap items-center gap-2">
                    <MagneticGlassButton
                      variant="ocean"
                      size="md"
                      disabled={fullSubmitting}
                      onClick={handleSubmitFull4Skill}
                      data-testid="placement-confirm-submit-full4-btn"
                    >
                      {fullSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                      <span>Xác nhận nộp bài chính thức</span>
                    </MagneticGlassButton>
                    <button
                      type="button"
                      disabled={fullSubmitting}
                      onClick={() => setShowFullConfirm(false)}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      Quay lại làm tiếp
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* PATHWAY 3: PERSONALIZED BY AGE & GOAL */}
      {pathway === 'personalized' && (
        <div className="space-y-4">
          {!isAdaptiveRunning && !preschoolStarted && (
            <div className="surface-paper space-y-4 rounded-2xl p-5 sm:p-6">
              <div className="space-y-1">
                <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Chọn độ tuổi hoặc mục tiêu học tập của bạn
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  Bài đánh giá sẽ điều chỉnh ngữ cảnh câu hỏi phù hợp đúng đối tượng. Riêng mục Mầm non là hoạt động làm quen trực quan, không cấp chứng chỉ CEFR.
                </p>
              </div>

              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {PERSONALIZED_TRACKS.map((track) => {
                  const active = selectedTrackId === track.id;
                  return (
                    <button
                      key={track.id}
                      type="button"
                      onClick={() => setSelectedTrackId(track.id)}
                      className={`rounded-xl border p-3.5 text-left transition-colors ${
                        active
                          ? 'border-indigo-600 bg-indigo-50/90 text-indigo-950 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-white'
                          : 'border-slate-200 bg-white text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-extrabold">{track.label}</span>
                        {track.isPreschool && (
                          <span className="rounded-full bg-teal-500/15 px-2 py-0.5 text-[10px] font-bold text-teal-700 dark:text-teal-300">
                            0.65x · Không CEFR
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-[11px] leading-relaxed opacity-85">{track.desc}</p>
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200/70 pt-4 dark:border-slate-700/70">
                <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Đang chọn: <strong className="text-slate-900 dark:text-white">{selectedTrack.label}</strong>
                </span>
                {selectedTrack.isPreschool ? (
                  <MagneticGlassButton
                    variant="ocean"
                    size="md"
                    onClick={handleStartPreschool}
                    data-testid="placement-start-preschool-btn"
                  >
                    <Sparkles className="h-4 w-4" />
                    <span>Bắt đầu hoạt động làm quen Mầm non</span>
                  </MagneticGlassButton>
                ) : (
                  <MagneticGlassButton
                    variant="ocean"
                    size="md"
                    disabled={adaptiveLoading}
                    onClick={() =>
                      handleStartAdaptive({
                        pathwayName: 'personalized',
                        ageGroup: selectedTrack.age_group,
                        goal: selectedTrack.goal,
                        targetExam: selectedTrack.target_exam,
                      })
                    }
                    data-testid="placement-start-personalized-btn"
                  >
                    {adaptiveLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                    <span>Bắt đầu đánh giá {selectedTrack.label}</span>
                  </MagneticGlassButton>
                )}
              </div>
            </div>
          )}

          {/* Preschool Playful Visual Emoji + Slow 0.65x Readiness Activity */}
          {preschoolStarted && (
            <div className="surface-paper space-y-5 rounded-2xl p-5 sm:p-6" data-testid="placement-preschool-activity">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-500/15 px-3 py-1 text-xs font-extrabold text-teal-800 dark:text-teal-200">
                    Làm quen mầm non — không phải chứng chỉ CEFR
                  </span>
                  <h3 className="mt-2 text-lg font-extrabold text-slate-900 dark:text-white">
                    Chơi cùng Zopa: Nghe chậm 0.65x & Chọn hình đúng
                  </h3>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Không giới hạn thời gian — bé có thể bấm nghe lại bao nhiêu lần tùy thích!
                  </p>
                </div>
                <button
                  type="button"
                  onClick={resetForRetake}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                >
                  Đổi đối tượng
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {preschoolItems.map((item, idx) => {
                  const picked = preschoolAnswers[item.id];
                  const isPlaying = preschoolPlayingId === item.id;
                  return (
                    <div key={item.id} className="rounded-2xl border border-slate-200 bg-white/90 p-4 dark:border-slate-700 dark:bg-slate-900/60">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-3xl" aria-hidden="true">{item.emoji}</span>
                        <button
                          type="button"
                          onClick={async () => {
                            if (isPlaying) {
                              zopaAudio.stopAll();
                              setPreschoolPlayingId(null);
                              return;
                            }
                            setPreschoolPlayingId(item.id);
                            await zopaAudio.playTts(item.spoken_text, 'US', 0.65);
                          }}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-teal-700"
                        >
                          {isPlaying ? <Square className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
                          <span>{isPlaying ? 'Đang đọc 0.65x...' : `Nghe chậm câu ${idx + 1} (0.65x)`}</span>
                        </button>
                      </div>
                      <p className="mt-3 text-sm font-bold text-slate-900 dark:text-white">{item.prompt}</p>
                      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
                        {item.options.map((opt, oi) => (
                          <button
                            key={oi}
                            type="button"
                            onClick={() => setPreschoolAnswers((prev) => ({ ...prev, [item.id]: oi }))}
                            className={`min-h-[48px] rounded-xl border px-3 py-2 text-sm font-bold transition-colors ${
                              picked === oi
                                ? 'border-teal-600 bg-teal-50 text-teal-900 dark:border-teal-400 dark:bg-teal-950/60 dark:text-teal-100'
                                : 'border-slate-200 bg-slate-50 text-slate-800 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100'
                            }`}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200/70 pt-4 dark:border-slate-700/70">
                <span className="text-xs font-bold text-slate-600 dark:text-slate-300">
                  Bé đã chọn {Object.keys(preschoolAnswers).length} / {preschoolItems.length} hình
                </span>
                <MagneticGlassButton
                  variant="ocean"
                  size="md"
                  disabled={preschoolSubmitting || Object.keys(preschoolAnswers).length === 0}
                  onClick={handleSubmitPreschool}
                  data-testid="placement-submit-preschool-btn"
                >
                  {preschoolSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                  <span>Hoàn thành hoạt động làm quen</span>
                </MagneticGlassButton>
              </div>
            </div>
          )}

          {/* Personalized Adaptive Runner (Non-preschool) */}
          {isAdaptiveRunning && !preschoolStarted && (
            <AdaptiveStepRunner
              question={adaptiveQuestion}
              index={adaptiveIndex}
              total={adaptiveTotal}
              selectedOpt={adaptiveSelectedOpt}
              doneReady={adaptiveDoneReady}
              submitting={adaptiveSubmitting}
              playingAudio={adaptivePlayingAudio}
              onSelectOpt={setAdaptiveSelectedOpt}
              onPlayAudio={async (script, accent) => {
                if (adaptivePlayingAudio) {
                  zopaAudio.stopAll();
                  setAdaptivePlayingAudio(false);
                  return;
                }
                setAdaptivePlayingAudio(true);
                await zopaAudio.playTts(script, accent?.toUpperCase().includes('UK') ? 'UK' : 'US', 0.95);
              }}
              onConfirmAnswer={handleConfirmAdaptiveAnswer}
              onFinish={handleFinishAdaptive}
              onCancel={resetForRetake}
            />
          )}
        </div>
      )}

      {/* COLLAPSIBLE ASSESSMENT HISTORY */}
      <LiquidGlassCard className="p-4 sm:p-5">
        <button
          type="button"
          onClick={() => {
            setHistoryOpen((v) => !v);
            if (!historyOpen && historyList.length === 0) loadHistory();
          }}
          aria-expanded={historyOpen}
          className="flex w-full items-center justify-between gap-2 text-left"
        >
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-indigo-600 dark:text-indigo-300" />
            <span className="text-sm font-extrabold text-[#1A2642] dark:text-white">
              Lịch sử đánh giá trình độ ({historyList.length})
            </span>
          </div>
          {historyOpen ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {historyOpen && (
          <div className="mt-4 space-y-2.5 border-t border-slate-200/70 pt-3 dark:border-slate-700/70">
            {historyLoading ? (
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>Đang tải lịch sử đánh giá...</span>
              </div>
            ) : historyList.length === 0 ? (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Chưa có lịch sử đánh giá nào được lưu cho tài khoản này.
              </p>
            ) : (
              historyList.map((item, idx) => (
                <div
                  key={item.id || `${item.completed_at || 'h'}-${idx}`}
                  className="surface-paper flex flex-wrap items-center justify-between gap-2 rounded-xl px-3.5 py-2.5 text-xs"
                >
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-extrabold text-slate-900 dark:text-white">
                        {item.mode === 'preschool_readiness'
                          ? item.readiness_badge || 'Làm quen Mầm non (Không cấp CEFR)'
                          : `CEFR ${item.display_cefr || item.cefr_level || item.overall_cefr}`}
                      </span>
                      <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                        {item.mode}
                      </span>
                      {item.weakest_skill && (
                        <span className="text-[11px] text-slate-500 dark:text-slate-400">
                          Ưu tiên: {item.weakest_skill_vi || skillLabelVi(item.weakest_skill)}
                        </span>
                      )}
                    </div>
                    {item.completed_at && (
                      <p className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                        {item.completed_at}
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveReport(item)}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50 dark:border-slate-700 dark:bg-slate-800 dark:text-indigo-300"
                  >
                    Xem báo cáo
                  </button>
                </div>
              ))
            )}
          </div>
        )}
      </LiquidGlassCard>
    </div>
  );
};

const AdaptiveStepRunner: React.FC<{
  question: AdaptiveQuestion | null;
  index: number;
  total: number;
  selectedOpt: number | null;
  doneReady: boolean;
  submitting: boolean;
  playingAudio: boolean;
  onSelectOpt: (idx: number) => void;
  onPlayAudio: (script: string, accent?: string) => void;
  onConfirmAnswer: () => void;
  onFinish: () => void;
  onCancel: () => void;
}> = ({
  question,
  index,
  total,
  selectedOpt,
  doneReady,
  submitting,
  playingAudio,
  onSelectOpt,
  onPlayAudio,
  onConfirmAnswer,
  onFinish,
  onCancel,
}) => {
  const pct = Math.min(100, Math.round(((doneReady ? total : Math.max(0, index - 1)) / Math.max(1, total)) * 100));

  return (
    <div className="surface-paper space-y-5 rounded-2xl p-5 sm:p-6" data-testid="placement-adaptive-runner">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-mono font-extrabold text-indigo-700 dark:text-indigo-300">
            {doneReady ? `Hoàn thành ${total}/${total} câu` : `Câu ${index} / ${total}`}
          </span>
          <div className="flex items-center gap-2">
            {question?.skill && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300">
                {question.skill_vi || skillLabelVi(question.skill)}
              </span>
            )}
            <button
              type="button"
              onClick={onCancel}
              className="text-[11px] font-bold text-slate-500 hover:text-rose-600 dark:text-slate-400"
            >
              Thoát bài
            </button>
          </div>
        </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
          <div
            className="h-full rounded-full bg-indigo-600 transition-[width] duration-300 dark:bg-indigo-400"
            style={{ width: `${Math.max(5, pct)}%` }}
          />
        </div>
      </div>

      {doneReady ? (
        <div className="space-y-4 rounded-2xl border border-indigo-300/70 bg-indigo-50/60 p-5 dark:border-indigo-700/60 dark:bg-indigo-950/35">
          <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
            Bạn đã hoàn thành các câu hỏi thích ứng!
          </h3>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Nhấn nút bên dưới để xác nhận nộp bài, chấm điểm 6 kỹ năng và tự động cập nhật lộ trình học tập cá nhân hóa.
          </p>
          <MagneticGlassButton
            variant="ocean"
            size="md"
            disabled={submitting}
            onClick={onFinish}
            data-testid="placement-adaptive-finish-btn"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
            <span>Xác nhận nộp bài & Xem kết quả</span>
          </MagneticGlassButton>
        </div>
      ) : question ? (
        <div className="space-y-4">
          {question.script && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50/75 p-3.5 dark:border-sky-800 dark:bg-sky-950/40">
              <div className="flex items-center gap-2 text-xs font-bold text-sky-900 dark:text-sky-200">
                <Headphones className="h-4 w-4" />
                <span>Câu hỏi Nghe hiểu — nhấn phát để nghe đoạn hội thoại</span>
              </div>
              <button
                type="button"
                onClick={() => onPlayAudio(question.script!, question.accent)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
              >
                {playingAudio ? <Square className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
                <span>{playingAudio ? 'Dừng audio' : 'Phát audio'}</span>
              </button>
            </div>
          )}

          {question.passage && (
            <div className="rounded-xl bg-slate-100/90 p-3.5 text-xs leading-6 text-slate-700 dark:bg-slate-800/80 dark:text-slate-200">
              {question.passage}
            </div>
          )}

          <p className="text-sm font-extrabold leading-relaxed text-slate-900 dark:text-white">
            {question.prompt}
          </p>

          <div className="space-y-2">
            {question.options.map((opt, oi) => {
              const picked = selectedOpt === oi;
              return (
                <button
                  key={oi}
                  type="button"
                  onClick={() => onSelectOpt(oi)}
                  className={`flex w-full items-center justify-between rounded-xl border px-4 py-2.5 text-left text-xs font-semibold transition-colors ${
                    picked
                      ? 'border-indigo-500 bg-indigo-50 text-indigo-950 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200'
                  }`}
                >
                  <span>
                    {String.fromCharCode(65 + oi)}. {opt}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
            <MagneticGlassButton
              variant="ocean"
              size="md"
              disabled={selectedOpt === null || submitting}
              onClick={onConfirmAnswer}
              data-testid="placement-adaptive-next-btn"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
              <span>Xác nhận & Tiếp tục</span>
            </MagneticGlassButton>
          </div>
        </div>
      ) : null}
    </div>
  );
};

export default PlacementTestStudio;
