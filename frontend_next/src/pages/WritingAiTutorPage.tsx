import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  BookOpenCheck,
  Check,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  HelpCircle,
  Lightbulb,
  Loader2,
  MessageSquare,
  Mic,
  PenTool,
  RefreshCw,
  Repeat,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  XCircle,
} from 'lucide-react';
import { useLearnerPreferences } from '../components/Layout';
import { GlassCard, GlassChip, GlassSurface } from '../components/glass';
import { apiDelete, apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import { GuidedWritingStudio } from '../components/GuidedWritingStudio';

type TutorTab = 'academy' | 'guided' | 'transformations' | 'journal' | 'knowledge' | 'redpen';

interface WritingExercise {
  id: string;
  order_index: number;
  exercise_type?: string;
  prompt: string;
  theory_vi: string;
  hint_vi: string;
  accepted_answers?: string[];
  explanation_vi?: string;
}

interface WritingLesson {
  id: string;
  level_order?: number;
  level_code: string;
  title: string;
  title_vi: string;
  objectives: string[];
  theory_vi: string;
  patterns: Array<{ pattern: string; example: string; note_vi: string }>;
  template_disclaimer_vi: string;
  exercises: WritingExercise[];
}

interface TransformationItem {
  id: string;
  category: string;
  category_vi: string;
  difficulty: string;
  prompt: string;
  keyword?: string;
  accepted_answers?: string[];
  explanation_vi?: string;
}

interface KnowledgeTopic {
  id: string;
  domain: string;
  cefr: string;
  title: string;
  title_vi: string;
  passage_en: string;
  summary_vi: string;
  esp_tags: string[];
  discussion: string[];
  writing_prompt: string;
  vocab: Array<{ word: string; ipa?: string; pos?: string; meaning_vi: string; example: string }>;
  quiz: Array<{ id: string; q: string; options: string[]; answer: string }>;
}

interface BatchGradeResultItem {
  item_id: string;
  id?: string;
  passed: boolean;
  is_correct: boolean;
  equivalent_matched?: boolean;
  matched_variant?: string;
  expected?: string;
  sample_answer?: string;
  accepted_variants?: string[];
  diff_hint?: string;
  explanation_vi?: string;
}

interface ErrorJournalEntry {
  id: number;
  lesson_id: string;
  item_id: string;
  mode: string;
  prompt: string;
  user_answer: string;
  expected_answer: string;
  accepted_variants: string[];
  resolved: number | boolean;
  attempts: number;
  updated_at: string;
}

interface RedPenResponse {
  engine?: string;
  error?: string;
  corrected_text?: string;
  upgraded_text?: string;
  band_before?: number;
  band_after?: number;
  inline_errors?: Array<{
    wrong_span?: string;
    fix?: string;
    category?: string;
    explanation_vi?: string;
  }>;
  errors?: Array<{
    original?: string;
    correction?: string;
    reason_vi?: string;
    type?: string;
  }>;
  lexical_upgrades?: Array<{ from?: string; to?: string; reason_vi?: string }>;
  rewrites?: { academic?: string; native?: string; executive?: string };
  feedback_vi?: string;
  overall_feedback_vi?: string;
  summary_vi?: string;
}

interface ConversationTurn {
  id: string;
  role: 'user' | 'tutor';
  text: string;
  correction?: {
    corrected?: string;
    issues: Array<{ wrong: string; fix: string; reason: string }>;
    source: 'cloud' | 'local_rubric';
  };
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const CONTRACTIONS: Array<[RegExp, string]> = [
  [/\bi'm\b/g, 'i am'],
  [/\byou're\b/g, 'you are'],
  [/\bwe're\b/g, 'we are'],
  [/\bthey're\b/g, 'they are'],
  [/\bhe's\b/g, 'he is'],
  [/\bshe's\b/g, 'she is'],
  [/\bit's\b/g, 'it is'],
  [/\bdon't\b/g, 'do not'],
  [/\bdoesn't\b/g, 'does not'],
  [/\bdidn't\b/g, 'did not'],
  [/\bcan't\b/g, 'cannot'],
  [/\bwon't\b/g, 'will not'],
  [/\bisn't\b/g, 'is not'],
  [/\baren't\b/g, 'are not'],
  [/\bwasn't\b/g, 'was not'],
  [/\bweren't\b/g, 'were not'],
  [/\bhaven't\b/g, 'have not'],
  [/\bhasn't\b/g, 'has not'],
  [/\bhadn't\b/g, 'had not'],
  [/\bwouldn't\b/g, 'would not'],
  [/\bshouldn't\b/g, 'should not'],
  [/\bcouldn't\b/g, 'could not'],
  [/\bi've\b/g, 'i have'],
  [/\bi'll\b/g, 'i will'],
  [/\bi'd\b/g, 'i would'],
];

const UK_US_PAIRS: Array<[RegExp, string]> = [
  [/\bcolour\b/g, 'color'],
  [/\bfavourite\b/g, 'favorite'],
  [/\bflavour\b/g, 'flavor'],
  [/\bbehaviour\b/g, 'behavior'],
  [/\bcentre\b/g, 'center'],
  [/\btheatre\b/g, 'theater'],
  [/\banalyse\b/g, 'analyze'],
  [/\borganise\b/g, 'organize'],
  [/\brealise\b/g, 'realize'],
  [/\btravelling\b/g, 'traveling'],
  [/\bprogramme\b/g, 'program'],
  [/\bpractice\b/g, 'practise'],
  [/\bcatalogue\b/g, 'catalog'],
  [/\bneighbour\b/g, 'neighbor'],
];

function normalizeClientSentence(raw: string): string {
  let s = raw
    .trim()
    .toLowerCase()
    .replace(/[’‘`]/g, "'")
    .replace(/[.!?]+$/g, '')
    .replace(/\s+/g, ' ');
  for (const [re, rep] of CONTRACTIONS) s = s.replace(re, rep);
  for (const [re, rep] of UK_US_PAIRS) s = s.replace(re, rep);
  return s.replace(/[^\w\s']/g, '').replace(/\s+/g, ' ').trim();
}

function getLessonTier(levelCode: string): string {
  const up = (levelCode || '').toUpperCase();
  if (up.includes('FOUNDATION') || up.startsWith('L0')) return 'Foundation';
  if (up.includes('LEVEL 1') || up.includes('LEVEL_1') || up.startsWith('L1')) return 'Level 1';
  if (up.includes('LEVEL 2') || up.includes('LEVEL_2') || up.startsWith('L2')) return 'Level 2';
  if (up.includes('LEVEL 3') || up.includes('LEVEL_3') || up.startsWith('L3')) return 'Level 3';
  if (up.includes('LEVEL 4') || up.includes('LEVEL_4') || up.startsWith('L4')) return 'Level 4';
  if (up.includes('LEVEL 5') || up.includes('LEVEL_5') || up.startsWith('L5')) return 'Level 5';
  return 'Foundation';
}

function localRubricCheck(text: string): {
  corrected: string;
  issues: Array<{ wrong: string; fix: string; reason: string }>;
  feedbackVi: string;
} {
  let corrected = text.trim();
  const issues: Array<{ wrong: string; fix: string; reason: string }> = [];

  const rules: Array<[RegExp, string, string]> = [
    [/\bpeoples\b/gi, 'people', '"people" đã là danh từ số nhiều, không thêm -s khi nói chung.'],
    [/\bi is\b/gi, 'I am', 'Đại từ "I" luôn đi với động từ "am".'],
    [/\bmany\s+information\b/gi, 'much information', '"information" không đếm được, dùng "much" thay vì "many".'],
    [/\bevery\s+students\b/gi, 'every student', 'Sau "every" dùng danh từ số ít.'],
    [/\benglish are\b/gi, 'English is', 'Ngôn ngữ/môn học chia động từ số ít ("is").'],
    [/\blearning english are\b/gi, 'learning English is', 'Danh động từ làm chủ ngữ chia động từ số ít ("is").'],
    [/\bdisscuss\b/gi, 'discuss', 'Lỗi chính tả: "discuss" chỉ có một chữ "s" ở giữa.'],
    [/\brecieve\b/gi, 'receive', 'Lỗi chính tả: "i before e except after c" -> "receive".'],
    [/\bteh\b/gi, 'the', 'Lỗi gõ nhầm từ "the".'],
  ];

  for (const [pattern, fix, reason] of rules) {
    const match = corrected.match(pattern);
    if (match) {
      issues.push({ wrong: match[0], fix, reason });
      corrected = corrected.replace(pattern, fix);
    }
  }

  if (corrected && /^[a-z]/.test(corrected)) {
    corrected = corrected[0].toUpperCase() + corrected.slice(1);
    issues.push({
      wrong: text.trim().slice(0, 12),
      fix: corrected.slice(0, 12),
      reason: 'Chữ cái đầu câu tiếng Anh cần viết hoa.',
    });
  }
  if (corrected && !/[.!?]$/.test(corrected)) {
    corrected = `${corrected}.`;
  }

  const wordCount = corrected ? corrected.split(/\s+/).length : 0;
  const feedbackVi =
    issues.length > 0
      ? `Bộ kiểm tra quy tắc nội bộ (Rule-Based Offline — không dùng LLM) phát hiện ${issues.length} lỗi phổ biến (${wordCount} từ). Bật GROQ_API_KEY để chấm bằng AI LLM.`
      : `Câu rõ ràng theo bộ kiểm tra quy tắc nội bộ (Rule-Based Offline, ${wordCount} từ). Bật GROQ_API_KEY để nhận phân tích ngữ nghĩa từ AI LLM.`;

  return { corrected, issues, feedbackVi };
}

function renderAccessibleAnnotatedText(
  text: string,
  errors: Array<{ wrong_span?: string; fix?: string; explanation_vi?: string }>
): React.ReactNode {
  if (!text || !errors.length) return text;
  const spans = errors.filter((e) => e.wrong_span && e.wrong_span.trim().length > 0);
  if (!spans.length) return text;

  const parts: React.ReactNode[] = [];
  let cursor = 0;
  let keyCounter = 0;

  while (cursor < text.length) {
    let earliestIdx = -1;
    let matchedErr: (typeof spans)[0] | null = null;
    for (const err of spans) {
      const needle = (err.wrong_span || '').trim();
      if (!needle) continue;
      const foundIdx = text.toLowerCase().indexOf(needle.toLowerCase(), cursor);
      if (foundIdx !== -1 && (earliestIdx === -1 || foundIdx < earliestIdx)) {
        earliestIdx = foundIdx;
        matchedErr = err;
      }
    }
    if (earliestIdx === -1 || !matchedErr) {
      parts.push(text.slice(cursor));
      break;
    }
    if (earliestIdx > cursor) {
      parts.push(text.slice(cursor, earliestIdx));
    }
    const rawSlice = text.slice(earliestIdx, earliestIdx + (matchedErr.wrong_span || '').trim().length);
    parts.push(
      <span
        key={`err_${keyCounter++}`}
        className="mx-0.5 inline-flex items-center gap-1 rounded-md border border-rose-300 bg-rose-50 px-1.5 py-0.5 text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
        title={matchedErr.explanation_vi || 'Lỗi cần chỉnh sửa'}
      >
        <XCircle className="h-3 w-3 shrink-0 text-rose-600 dark:text-rose-400" aria-hidden="true" />
        <del className="underline decoration-rose-500 decoration-wavy underline-offset-2">{rawSlice}</del>
        {matchedErr.fix && (
          <ins className="ml-1 inline-flex items-center gap-0.5 font-bold text-emerald-700 no-underline underline decoration-emerald-500 decoration-2 underline-offset-2 dark:text-emerald-300">
            <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
            {matchedErr.fix}
          </ins>
        )}
      </span>
    );
    cursor = earliestIdx + rawSlice.length;
  }
  return parts;
}

function resolveWritingLocationState(): { tab: TutorTab | null; espFocus: boolean } {
  if (typeof window === 'undefined') return { tab: null, espFocus: false };
  const rawHash = (window.location.hash || '').replace(/^#\/?/, '');
  const [hashBase, hashQs] = rawHash.split('?');
  const params = new URLSearchParams(hashQs || window.location.search || '');
  const tabParam = (params.get('tab') || '').toLowerCase().trim();
  const baseLow = (hashBase || '').toLowerCase().trim();

  if (tabParam === 'esp' || baseLow === 'esp') return { tab: 'knowledge', espFocus: true };
  if (tabParam === 'knowledge' || baseLow === 'knowledge') return { tab: 'knowledge', espFocus: false };
  if (tabParam === 'transform' || tabParam === 'transformations' || baseLow === 'transformations') {
    return { tab: 'transformations', espFocus: false };
  }
  if (tabParam === 'journal' || baseLow === 'error_journal') return { tab: 'journal', espFocus: false };
  if (tabParam === 'academy' || baseLow === 'writing-academy') return { tab: 'academy', espFocus: false };
  if (tabParam === 'guided' || tabParam === 'template' || baseLow === 'guided') {
    return { tab: 'guided', espFocus: false };
  }
  if (tabParam === 'redpen' || tabParam === 'ai_tutor' || baseLow === 'ai_tutor' || baseLow === 'ai-clinic') {
    return { tab: 'redpen', espFocus: false };
  }
  return { tab: null, espFocus: false };
}

function getInitialTab(): TutorTab {
  return resolveWritingLocationState().tab || 'academy';
}

const TIER_FILTERS = ['All', 'Foundation', 'Level 1', 'Level 2', 'Level 3', 'Level 4', 'Level 5'];

export const WritingAiTutorPage: React.FC = () => {
  const { accent } = useLearnerPreferences();
  const [tab, setTab] = useState<TutorTab>(getInitialTab);
  const [espFocus, setEspFocus] = useState<boolean>(() => resolveWritingLocationState().espFocus);

  // Writing Academy (36 lessons, 300 exercises)
  const [waLessons, setWaLessons] = useState<WritingLesson[]>([]);
  const [waLoading, setWaLoading] = useState(true);
  const [waError, setWaError] = useState<string | null>(null);
  const [waProgress, setWaProgress] = useState<Record<string, { best_score: number }>>({});
  const [waTierFilter, setWaTierFilter] = useState<string>('All');
  const [waLessonId, setWaLessonId] = useState<string>('');
  const [waMemorize, setWaMemorize] = useState(false);
  const [waAnswers, setWaAnswers] = useState<Record<string, string>>({});
  const [waResults, setWaResults] = useState<Record<string, BatchGradeResultItem>>({});
  const [waHintsOpen, setWaHintsOpen] = useState<Record<string, boolean>>({});
  const [waNotice, setWaNotice] = useState('');
  const [waGrading, setWaGrading] = useState(false);
  const waInputRefs = useRef<Record<string, HTMLInputElement | null>>({});

  // Sentence Transformations (1,188 unique items from updated DB)
  const [tfCats, setTfCats] = useState<Array<{ category: string; category_vi: string; count: number }>>([]);
  const [tfItems, setTfItems] = useState<TransformationItem[]>([]);
  const [tfLoading, setTfLoading] = useState(false);
  const [tfError, setTfError] = useState<string | null>(null);
  const [tfTotal, setTfTotal] = useState<number>(1188);
  const [tfCat, setTfCat] = useState('');
  const [tfDiff, setTfDiff] = useState('');
  const [tfSearch, setTfSearch] = useState('');
  const [tfPage, setTfPage] = useState(1);
  const [tfAnswers, setTfAnswers] = useState<Record<string, string>>({});
  const [tfResults, setTfResults] = useState<Record<string, BatchGradeResultItem>>({});
  const [tfHintsOpen, setTfHintsOpen] = useState<Record<string, boolean>>({});
  const [tfNotice, setTfNotice] = useState('');
  const [tfGrading, setTfGrading] = useState(false);
  const tfInputRefs = useRef<Record<string, HTMLInputElement | null>>({});
  const TF_PAGE_SIZE = 15;

  // Persistent User Error Journal
  const [journalEntries, setJournalEntries] = useState<ErrorJournalEntry[]>([]);
  const [journalLoading, setJournalLoading] = useState(false);
  const [journalError, setJournalError] = useState<string | null>(null);
  const [journalFilter, setJournalFilter] = useState<'unresolved' | 'all'>('unresolved');

  // Knowledge & ESP (12 tracks)
  const [knTopics, setKnTopics] = useState<KnowledgeTopic[]>([]);
  const [knLoading, setKnLoading] = useState(false);
  const [knError, setKnError] = useState<string | null>(null);
  const [knIdx, setKnIdx] = useState(0);
  const [knShowVi, setKnShowVi] = useState(true);
  const [knQuizAns, setKnQuizAns] = useState<Record<string, string>>({});
  const [knQuizChecked, setKnQuizChecked] = useState(false);
  const [knMastered, setKnMastered] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem('zopa_kn_mastered') || '{}');
    } catch {
      return {};
    }
  });

  // AI Tutor (Busuu Conversations + Red-Pen)
  const [groqConfigured, setGroqConfigured] = useState<boolean | null>(null);
  const [tutorSubMode, setTutorSubMode] = useState<'conversation' | 'essay'>('conversation');
  const [scenario, setScenario] = useState('IELTS Speaking & Everyday Conversation');
  const [convTurns, setConvTurns] = useState<ConversationTurn[]>([
    {
      id: 'init-1',
      role: 'tutor',
      text: 'Hi! Let us practice English together. Tell me about a project or daily habit you are working on this week.',
    },
  ]);
  const [convInput, setConvInput] = useState('');
  const [convBusy, setConvBusy] = useState(false);
  const [voiceListening, setVoiceListening] = useState(false);
  const voiceRecRef = useRef<{ stop: () => void } | null>(null);

  const [redText, setRedText] = useState(
    'Nowadays, many peoples think that learning English are very important for their future career.'
  );
  const [redStyle, setRedStyle] = useState('academic');
  const [redPrompt, setRedPrompt] = useState('');
  const [redLoading, setRedLoading] = useState(false);
  const [redResult, setRedResult] = useState<RedPenResponse | null>(null);
  const [redLocalFallback, setRedLocalFallback] = useState(false);

  // V16 Hybrid RAG Tutor & Learner Personalization Profile
  const [ragQuestion, setRagQuestion] = useState('Phân biệt got và gotten trong tiếng Anh Anh và Mỹ, kèm quy tắc Present Perfect?');
  const [ragCefr, setRagCefr] = useState('B1');
  const [ragBusy, setRagBusy] = useState(false);
  const [ragAnswer, setRagAnswer] = useState<{
    engine_mode: string;
    provider: string;
    grounded: boolean;
    answer_vi: string;
    answer_en?: string;
    us_uk_note?: string;
    latency_ms?: number;
    tools_used?: string[];
    tool_outputs?: Record<string, unknown>;
    recommended_actions?: Array<{ label: string; route: string }>;
    citations?: Array<{
      chunk_id: string;
      title: string;
      source_table: string;
      cefr: string;
      snippet: string;
      score: number;
    }>;
  } | null>(null);
  const [learnerProfile, setLearnerProfile] = useState<{
    target_cefr: string;
    study_goal: string;
    weak_topics: string[];
    srs_cards_count?: number;
    unresolved_mistakes_count?: number;
  } | null>(null);
  const [goalDraft, setGoalDraft] = useState('');
  const [profileBusy, setProfileBusy] = useState(false);

  const loadLearnerProfile = useCallback(async () => {
    try {
      const res = await apiGet<{
        profile?: { target_cefr?: string; study_goal?: string; weak_topics?: string[] };
        srs_cards_count?: number;
        unresolved_mistakes_count?: number;
      }>('/api/ai/learner-profile');
      if (res?.profile) {
        const loaded = {
          target_cefr: res.profile.target_cefr || 'B1',
          study_goal: res.profile.study_goal || '',
          weak_topics: res.profile.weak_topics || [],
          srs_cards_count: res.srs_cards_count ?? 0,
          unresolved_mistakes_count: res.unresolved_mistakes_count ?? 0,
        };
        setLearnerProfile(loaded);
        setGoalDraft(loaded.study_goal);
      }
    } catch {
      // Guest / signed-out users do not have a personalized stored profile
      setLearnerProfile(null);
    }
  }, []);

  useEffect(() => {
    if (tab === 'redpen') {
      void loadLearnerProfile();
    }
  }, [tab, loadLearnerProfile]);

  const askHybridRagTutor = async () => {
    if (!ragQuestion.trim() || ragBusy) return;
    setRagBusy(true);
    zopaBus.setAiState('thinking');
    try {
      const res = await apiPost<NonNullable<typeof ragAnswer>>('/api/ai/tutor', {
        question: ragQuestion.trim(),
        cefr: ragCefr,
      });
      setRagAnswer(res);
      zopaBus.emitEvent('ai_reply', { source: 'hybrid_rag_tutor' });
    } catch (err) {
      setRagAnswer({
        engine_mode: 'client_error',
        provider: 'client',
        grounded: false,
        answer_vi: err instanceof Error ? err.message : 'Lỗi truy vấn Hybrid RAG AI Tutor.',
        citations: [],
      });
    } finally {
      setRagBusy(false);
      zopaBus.setAiState('idle');
    }
  };

  const handleSaveLearnerGoal = async () => {
    setProfileBusy(true);
    try {
      await apiPut('/api/ai/learner-profile', {
        target_cefr: ragCefr,
        study_goal: goalDraft,
      });
      await loadLearnerProfile();
    } finally {
      setProfileBusy(false);
    }
  };

  const handleResetLearnerProfile = async () => {
    setProfileBusy(true);
    try {
      await apiDelete('/api/ai/learner-profile');
      setGoalDraft('');
      await loadLearnerProfile();
    } finally {
      setProfileBusy(false);
    }
  };

  const stopVoiceInput = useCallback(() => {
    if (voiceRecRef.current) {
      try {
        voiceRecRef.current.stop();
      } catch {
        // ignore
      }
      voiceRecRef.current = null;
    }
    setVoiceListening(false);
    zopaBus.setAiState('idle');
  }, []);

  const playTutorVoice = useCallback(
    async (text: string) => {
      const clean = String(text || '').trim().slice(0, 780);
      if (!clean) return;
      const url = `/api/audio/tts?text=${encodeURIComponent(clean)}&accent=${encodeURIComponent(accent)}&rate=0%25`;
      zopaBus.setAiState('speaking');
      const el = await zopaAudio.playUrl(url, {
        rate: 1.0,
        onEnd: () => zopaBus.setAiState('idle'),
        onError: () => zopaBus.setAiState('idle'),
      });
      if (!el) zopaBus.setAiState('idle');
    },
    [accent]
  );

  useEffect(() => {
    const syncHash = () => {
      const resolved = resolveWritingLocationState();
      if (resolved.tab) {
        setTab(resolved.tab);
        setEspFocus(resolved.espFocus);
      }
    };
    const onSubnav = (ev: Event) => {
      const det = (ev as CustomEvent<{ subTab?: string; hashQuery?: string }>).detail;
      const hq = String(det?.hashQuery || '').toLowerCase();
      const st = String(det?.subTab || '').toLowerCase();
      if (hq.includes('tab=esp') || st === 'esp') {
        setTab('knowledge');
        setEspFocus(true);
      } else if (hq.includes('tab=knowledge') || st === 'knowledge') {
        setTab('knowledge');
        setEspFocus(false);
      } else if (hq.includes('tab=transform') || st === 'transformations') {
        setTab('transformations');
        setEspFocus(false);
      } else if (hq.includes('tab=journal') || st === 'journal') {
        setTab('journal');
        setEspFocus(false);
      } else if (st === 'academy') {
        setTab('academy');
        setEspFocus(false);
      }
    };
    window.addEventListener('hashchange', syncHash);
    window.addEventListener('zopa:subnav', onSubnav);
    return () => {
      window.removeEventListener('hashchange', syncHash);
      window.removeEventListener('zopa:subnav', onSubnav);
      stopVoiceInput();
      zopaBus.setAiState('idle');
      zopaAudio.stopAll();
    };
  }, [stopVoiceInput]);

  const loadJournal = useCallback(async () => {
    setJournalLoading(true);
    setJournalError(null);
    try {
      const res = await apiGet<{ entries?: ErrorJournalEntry[] }>('/api/writing/error-journal');
      setJournalEntries(Array.isArray(res?.entries) ? res.entries : []);
    } catch (err) {
      setJournalError(err instanceof Error ? err.message : 'Không thể tải sổ lỗi viết câu.');
    } finally {
      setJournalLoading(false);
    }
  }, []);

  const loadWritingAcademy = useCallback(async () => {
    setWaLoading(true);
    setWaError(null);
    try {
      const res = await apiGet<{
        lessons?: WritingLesson[];
        progress?: Record<string, { best_score: number }>;
      }>('/api/ultra/writing-academy');
      const list = Array.isArray(res?.lessons) ? res.lessons : [];
      setWaLessons(list);
      setWaProgress(res?.progress || {});
      setWaLessonId((prev) => prev || list[0]?.id || '');
      if (list.length === 0) {
        setWaError('Không tìm thấy dữ liệu bài học Writing Academy.');
      }
    } catch (err) {
      setWaLessons([]);
      setWaError(err instanceof Error ? err.message : 'Không thể kết nối tải Writing Academy.');
    } finally {
      setWaLoading(false);
    }
  }, []);

  const loadTransformations = useCallback(async () => {
    setTfLoading(true);
    setTfError(null);
    try {
      const params = new URLSearchParams();
      if (tfCat) params.set('category', tfCat);
      if (tfDiff) params.set('difficulty', tfDiff);
      if (tfSearch.trim()) params.set('q', tfSearch.trim());
      const qs = params.toString();
      const res = await apiGet<{
        categories?: Array<{ category: string; category_vi: string; count: number }>;
        items?: TransformationItem[];
        total?: number;
      }>(`/api/ultra/transformations${qs ? `?${qs}` : ''}`);
      setTfCats(Array.isArray(res?.categories) ? res.categories : []);
      const allItems = Array.isArray(res?.items) ? res.items : [];
      setTfItems(allItems);
      setTfTotal(res?.total ?? allItems.length);
      setTfPage(1);
    } catch (err) {
      setTfItems([]);
      setTfError(err instanceof Error ? err.message : 'Không thể tải kho câu biến đổi cấu trúc.');
    } finally {
      setTfLoading(false);
    }
  }, [tfCat, tfDiff, tfSearch]);

  const loadKnowledge = useCallback(async () => {
    setKnLoading(true);
    setKnError(null);
    try {
      const res = await apiGet<{ topics?: KnowledgeTopic[] }>('/api/ultra/knowledge');
      const list = Array.isArray(res?.topics) ? res.topics : [];
      setKnTopics(list);
      if (list.length === 0) {
        setKnError('Chưa tải được danh sách chuyên đề Knowledge & ESP.');
      }
    } catch (err) {
      setKnTopics([]);
      setKnError(err instanceof Error ? err.message : 'Không thể tải dữ liệu Knowledge & ESP.');
    } finally {
      setKnLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadJournal();
    apiGet<{ settings?: Record<string, unknown> }>('/api/settings')
      .then((res) => {
        const s = res?.settings || {};
        const hasKey = Boolean(s.groq_api_key_configured);
        setGroqConfigured(hasKey);
      })
      .catch(() => setGroqConfigured(false));
  }, [loadJournal]);

  useEffect(() => {
    if (tab === 'academy' && !waLessons.length) void loadWritingAcademy();
    if (tab === 'transformations') void loadTransformations();
    if (tab === 'journal') void loadJournal();
    if (tab === 'knowledge' && !knTopics.length) void loadKnowledge();
  }, [
    knTopics.length,
    loadJournal,
    loadKnowledge,
    loadTransformations,
    loadWritingAcademy,
    tab,
    waLessons.length,
  ]);

  const filteredWaLessons = useMemo(() => {
    if (waTierFilter === 'All') return waLessons;
    return waLessons.filter((l) => getLessonTier(l.level_code) === waTierFilter);
  }, [waLessons, waTierFilter]);

  const activeWa = useMemo(
    () => waLessons.find((l) => l.id === waLessonId) || filteredWaLessons[0] || waLessons[0],
    [filteredWaLessons, waLessonId, waLessons]
  );

  const totalWaExercises = useMemo(
    () => waLessons.reduce((sum, l) => sum + (l.exercises?.length || 0), 0),
    [waLessons]
  );

  const clientGradeFallback = (
    items: Array<{
      item_id: string;
      prompt: string;
      user_answer: string;
      expected: string;
      equivalents: string[];
      explanation_vi?: string;
    }>
  ): { total: number; correct: number; score_pct: number; wrong_ids: string[]; results: BatchGradeResultItem[] } => {
    const results: BatchGradeResultItem[] = items.map((it) => {
      const userNorm = normalizeClientSentence(it.user_answer);
      const variants = it.equivalents.length ? it.equivalents : it.expected ? [it.expected] : [];
      const exactRaw = variants.some(
        (v) => v.trim().toLowerCase() === it.user_answer.trim().toLowerCase()
      );
      const normMatched = variants.find((v) => normalizeClientSentence(v) === userNorm);
      const passed = Boolean(userNorm) && Boolean(normMatched);
      const equivalentMatched = passed && !exactRaw;
      return {
        item_id: it.item_id,
        id: it.item_id,
        passed,
        is_correct: passed,
        equivalent_matched: equivalentMatched,
        matched_variant: normMatched || variants[0] || '',
        expected: it.expected || variants[0] || '',
        sample_answer: it.expected || variants[0] || '',
        accepted_variants: variants,
        explanation_vi: it.explanation_vi || '',
      };
    });
    const correct = results.filter((r) => r.passed).length;
    const total = results.length;
    const wrong_ids = results.filter((r) => !r.passed).map((r) => r.item_id);
    return {
      total,
      correct,
      score_pct: total > 0 ? Math.round((correct / total) * 1000) / 10 : 0,
      wrong_ids,
      results,
    };
  };

  // Batch Grade Writing Academy
  const handleBatchGradeWa = async () => {
    if (!activeWa) return;
    setWaGrading(true);
    const items = activeWa.exercises.map((ex) => ({
      item_id: ex.id,
      prompt: ex.prompt,
      user_answer: waAnswers[ex.id] || '',
      expected: ex.accepted_answers?.[0] || '',
      equivalents: ex.accepted_answers || [],
      explanation_vi: ex.explanation_vi,
    }));

    try {
      let res: {
        total: number;
        correct: number;
        score_pct: number;
        wrong_ids?: string[];
        results: BatchGradeResultItem[];
      };
      try {
        res = await apiPost('/api/writing/batch-grade', {
          lesson_id: activeWa.id,
          mode: 'writing_academy',
          items,
        });
      } catch {
        res = clientGradeFallback(items);
      }

      const map: Record<string, BatchGradeResultItem> = {};
      (res.results || []).forEach((r) => {
        const key = r.item_id || r.id || '';
        if (key) {
          map[key] = {
            ...r,
            item_id: key,
            passed: Boolean(r.passed ?? r.is_correct),
            is_correct: Boolean(r.is_correct ?? r.passed),
          };
        }
      });
      setWaResults(map);
      setWaNotice(`Kết quả: Đúng ${res.correct}/${res.total} câu (${res.score_pct}%)`);
      if (res.score_pct >= 100) {
        setWaProgress((p) => ({ ...p, [activeWa.id]: { best_score: 100 } }));
      }
      void loadJournal();
    } finally {
      setWaGrading(false);
    }
  };

  // Retry Incorrect Only (Writing Academy) — keep correct locked & green, clear ONLY wrong & focus first wrong
  const handleRetryWrongWa = () => {
    if (!activeWa) return;
    const wrongIds = activeWa.exercises
      .filter((ex) => waResults[ex.id] && !waResults[ex.id].is_correct)
      .map((ex) => ex.id);
    if (!wrongIds.length) return;

    setWaAnswers((prev) => {
      const next = { ...prev };
      wrongIds.forEach((id) => {
        next[id] = '';
      });
      return next;
    });
    setWaResults((prev) => {
      const next = { ...prev };
      wrongIds.forEach((id) => {
        delete next[id];
      });
      return next;
    });
    setWaNotice(`Đã giữ lại các câu đúng và xóa ${wrongIds.length} câu sai để bạn làm lại.`);
    setTimeout(() => {
      waInputRefs.current[wrongIds[0]]?.focus();
    }, 20);
  };

  // Paginated transformations slice
  const tfPageCount = Math.max(1, Math.ceil(tfItems.length / TF_PAGE_SIZE));
  const pagedTfItems = useMemo(() => {
    const start = (tfPage - 1) * TF_PAGE_SIZE;
    return tfItems.slice(start, start + TF_PAGE_SIZE);
  }, [tfItems, tfPage]);

  const handleBatchGradeTf = async () => {
    if (!pagedTfItems.length) return;
    setTfGrading(true);
    const items = pagedTfItems.map((it) => ({
      item_id: it.id,
      prompt: it.prompt,
      user_answer: tfAnswers[it.id] || '',
      expected: it.accepted_answers?.[0] || '',
      equivalents: it.accepted_answers || [],
      explanation_vi: it.explanation_vi,
    }));

    try {
      let res: {
        total: number;
        correct: number;
        score_pct: number;
        results: BatchGradeResultItem[];
      };
      try {
        res = await apiPost('/api/writing/batch-grade', {
          lesson_id: `tf_${tfCat || 'all'}_p${tfPage}`,
          mode: 'transformations',
          items,
        });
      } catch {
        res = clientGradeFallback(items);
      }
      const map: Record<string, BatchGradeResultItem> = { ...tfResults };
      (res.results || []).forEach((r) => {
        const key = r.item_id || r.id || '';
        if (key) {
          map[key] = {
            ...r,
            item_id: key,
            passed: Boolean(r.passed ?? r.is_correct),
            is_correct: Boolean(r.is_correct ?? r.passed),
          };
        }
      });
      setTfResults(map);
      setTfNotice(`Trang ${tfPage}: Đúng ${res.correct}/${res.total} câu (${res.score_pct}%)`);
      void loadJournal();
    } finally {
      setTfGrading(false);
    }
  };

  const handleRetryWrongTf = () => {
    const wrongIds = pagedTfItems
      .filter((it) => tfResults[it.id] && !tfResults[it.id].is_correct)
      .map((it) => it.id);
    if (!wrongIds.length) return;

    setTfAnswers((prev) => {
      const next = { ...prev };
      wrongIds.forEach((id) => {
        next[id] = '';
      });
      return next;
    });
    setTfResults((prev) => {
      const next = { ...prev };
      wrongIds.forEach((id) => {
        delete next[id];
      });
      return next;
    });
    setTfNotice(`Đã giữ lại câu đúng và xóa ${wrongIds.length} câu sai ở trang hiện tại.`);
    setTimeout(() => {
      tfInputRefs.current[wrongIds[0]]?.focus();
    }, 20);
  };

  // AI Tutor Conversation turn
  const handleToggleVoiceInput = () => {
    if (voiceListening) {
      stopVoiceInput();
      return;
    }
    const SR =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
    if (!SR) return;
    try {
      const rec = new SR() as {
        lang: string;
        continuous: boolean;
        interimResults: boolean;
        onresult: (ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
        onend: () => void;
        onerror: () => void;
        start: () => void;
        stop: () => void;
      };
      rec.lang = 'en-US';
      rec.continuous = false;
      rec.interimResults = true;
      rec.onresult = (ev) => {
        let txt = '';
        for (let i = 0; i < ev.results.length; i++) {
          txt += ev.results[i][0].transcript + ' ';
        }
        setConvInput(txt.trim());
      };
      rec.onend = () => {
        setVoiceListening(false);
        voiceRecRef.current = null;
        zopaBus.setAiState('idle');
      };
      rec.onerror = () => {
        setVoiceListening(false);
        voiceRecRef.current = null;
        zopaBus.setAiState('idle');
      };
      voiceRecRef.current = rec;
      setVoiceListening(true);
      zopaBus.setAiState('listening');
      rec.start();
    } catch {
      setVoiceListening(false);
      zopaBus.setAiState('idle');
    }
  };

  const handleSendConversation = async (e: React.FormEvent) => {
    e.preventDefault();
    const msg = convInput.trim();
    if (!msg || convBusy) return;
    stopVoiceInput();
    setConvInput('');
    const userTurnId = `u-${Date.now()}`;
    setConvTurns((prev) => [...prev, { id: userTurnId, role: 'user', text: msg }]);
    setConvBusy(true);
    zopaBus.setAiState('thinking');

    try {
      const [chatRes, errRes] = await Promise.all([
        apiPost<{ ok?: boolean; engine?: string; reply_vi?: string }>('/api/ai/mascot-chat', {
          message: msg,
          context: { view: 'ai_tutor_conversation', scenario },
          history: convTurns.slice(-6).map((t) => ({ role: t.role, content: t.text })),
        }).catch(() => null),
        apiPost<RedPenResponse>('/api/ai/check-errors', {
          text: msg,
          target_style: 'native',
          prompt: scenario,
        }).catch(() => null),
      ]);

      const cloudFailed =
        !chatRes ||
        chatRes.ok === false ||
        !errRes ||
        Boolean(errRes.error);

      if (cloudFailed) {
        setGroqConfigured(false);
      }

      const local = localRubricCheck(msg);
      const correction =
        errRes && !errRes.error
          ? {
              corrected: errRes.corrected_text || errRes.upgraded_text || msg,
              issues: (errRes.inline_errors || []).map((ie) => ({
                wrong: ie.wrong_span || '',
                fix: ie.fix || '',
                reason: ie.explanation_vi || '',
              })),
              source: 'cloud' as const,
            }
          : {
              corrected: local.corrected,
              issues: local.issues,
              source: 'local_rubric' as const,
            };

      const tutorReply =
        chatRes && chatRes.ok !== false && chatRes.reply_vi
          ? chatRes.reply_vi
          : `Cảm ơn bạn đã chia sẻ! ${local.feedbackVi} Hãy thử nói thêm một câu chi tiết hơn về "${scenario}".`;

      setConvTurns((prev) =>
        prev
          .map((t) => (t.id === userTurnId ? { ...t, correction } : t))
          .concat({
            id: `t-${Date.now()}`,
            role: 'tutor',
            text: tutorReply,
          })
      );
      zopaBus.emitEvent('ai_reply', { source: correction.source });
    } finally {
      setConvBusy(false);
      zopaBus.setAiState('idle');
    }
  };

  // AI Red-Pen paragraph check
  const runRedPen = async () => {
    if (!redText.trim()) return;
    setRedLoading(true);
    setRedLocalFallback(false);
    zopaBus.setAiState('thinking');
    try {
      const res = await apiPost<RedPenResponse>('/api/ai/check-errors', {
        text: redText.trim(),
        target_style: redStyle,
        prompt: redPrompt.trim(),
      });
      if (res?.error) {
        setGroqConfigured(false);
        setRedLocalFallback(true);
        const local = localRubricCheck(redText);
        setRedResult({
          engine: 'Rule-Based Evaluator (Offline · Không dùng LLM)',
          corrected_text: local.corrected,
          overall_feedback_vi: local.feedbackVi,
          inline_errors: local.issues.map((i) => ({
            wrong_span: i.wrong,
            fix: i.fix,
            category: 'Rule Check',
            explanation_vi: i.reason,
          })),
        });
      } else {
        setRedResult({
          ...res,
          corrected_text: res.corrected_text || res.upgraded_text,
        });
        zopaBus.emitEvent('ai_reply', { source: 'redpen' });
      }
    } catch {
      setGroqConfigured(false);
      setRedLocalFallback(true);
      const local = localRubricCheck(redText);
      setRedResult({
        engine: 'Rule-Based Evaluator (Offline · Không dùng LLM)',
        corrected_text: local.corrected,
        overall_feedback_vi: local.feedbackVi,
        inline_errors: local.issues.map((i) => ({
          wrong_span: i.wrong,
          fix: i.fix,
          category: 'Rule Check',
          explanation_vi: i.reason,
        })),
      });
    } finally {
      setRedLoading(false);
      zopaBus.setAiState('idle');
    }
  };

  const unresolvedCount = useMemo(
    () => journalEntries.filter((e) => !e.resolved).length,
    [journalEntries]
  );

  const visibleJournal = useMemo(() => {
    if (journalFilter === 'all') return journalEntries;
    return journalEntries.filter((e) => !e.resolved);
  }, [journalEntries, journalFilter]);

  const activeKn = knTopics[knIdx];
  const waWrongCount = activeWa
    ? activeWa.exercises.filter((ex) => waResults[ex.id] && !waResults[ex.id].is_correct).length
    : 0;
  const tfWrongCount = pagedTfItems.filter(
    (it) => tfResults[it.id] && !tfResults[it.id].is_correct
  ).length;

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="zopa-card space-y-4 p-6">
        <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
          <div>
            <span className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-indigo-500/12 px-3 py-1 text-xs font-bold text-indigo-600 dark:text-indigo-300">
              Writing Academy · Sentence Transformations · Error Journal · AI Tutor · ESP
            </span>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              Học Viện Viết &amp; Trợ Lý Hội Thoại
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              {waLessons.length || 36} bài Writing Academy ({totalWaExercises || 300} câu),{' '}
              {tfTotal.toLocaleString('vi-VN')} câu biến đổi cấu trúc, sổ lỗi cá nhân, 12 chuyên đề
              ESP và AI Tutor.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start">
            <a
              href="#roadmap?tab=placement"
              data-testid="ai-tutor-placement-link"
              className={`inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-extrabold text-indigo-700 transition-colors hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200 dark:hover:bg-indigo-950 ${FOCUS_RING}`}
            >
              <ClipboardCheck className="h-4 w-4" />
              <span>Đánh giá năng lực tiếng Anh</span>
            </a>

            <button
              type="button"
              onClick={() => setTab('journal')}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                unresolvedCount > 0
                  ? 'border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300'
                  : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              <AlertCircle className="h-4 w-4" />
              <span>Sổ lỗi cá nhân ({unresolvedCount} chưa sửa)</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
          {(
            [
              { id: 'academy', label: `Writing Academy (${waLessons.length || 36})`, icon: PenTool },
              { id: 'guided', label: 'Zopa Writing Studio (17)', icon: BookOpenCheck },
              { id: 'transformations', label: `Viết lại câu (${tfTotal.toLocaleString('vi-VN')})`, icon: Repeat },
              { id: 'journal', label: `Sổ lỗi (${unresolvedCount})`, icon: BookOpen },
              { id: 'knowledge', label: `Knowledge & ESP (${knTopics.length || 12})`, icon: Compass },
              { id: 'redpen', label: 'AI Tutor & Red-Pen', icon: Sparkles },
            ] as const
          ).map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                  tab === t.id
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>
      </section>

      {/* TAB 1: WRITING ACADEMY (36 lessons, 300 exercises, stable inputs, batch grade, retry wrong, hints) */}
      {tab === 'academy' && (
        <section className="zopa-card space-y-5 p-5">
          {/* Tier Filter (Foundation -> Level 5) */}
          <div className="flex flex-wrap items-center gap-1.5">
            {TIER_FILTERS.map((tier) => (
              <button
                key={tier}
                type="button"
                onClick={() => {
                  setWaTierFilter(tier);
                  const firstMatch =
                    tier === 'All'
                      ? waLessons[0]
                      : waLessons.find((l) => getLessonTier(l.level_code) === tier);
                  if (firstMatch) {
                    setWaLessonId(firstMatch.id);
                    setWaResults({});
                    setWaNotice('');
                  }
                }}
                className={`rounded-full px-3 py-1 text-xs font-bold transition-colors ${FOCUS_RING} ${
                  waTierFilter === tier
                    ? 'bg-slate-900 text-white dark:bg-indigo-600'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {tier === 'All' ? `Tất cả (${waLessons.length})` : tier}
              </button>
            ))}
          </div>

          {/* Lesson Pills */}
          <div className="zopa-scrollbar flex items-center gap-1.5 overflow-x-auto pb-2">
            {filteredWaLessons.map((l) => {
              const done = Number(waProgress[l.id]?.best_score || 0) >= 100;
              const isSelected = activeWa?.id === l.id;
              return (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => {
                    setWaLessonId(l.id);
                    setWaResults({});
                    setWaNotice('');
                  }}
                  className={`shrink-0 whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                    isSelected
                      ? 'bg-indigo-600 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {l.level_code}
                  {done ? ' ✓' : ''}
                </button>
              );
            })}
          </div>

          {waLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
              <span>Đang tải 36 bài Writing Academy...</span>
            </div>
          ) : waError ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              <span className="flex items-center gap-2 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {waError}
              </span>
              <button
                type="button"
                onClick={() => void loadWritingAcademy()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Thử lại
              </button>
            </div>
          ) : activeWa ? (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              {/* LEFT / MAIN: Focused Document & Exercise Pane */}
              <div className="space-y-5 lg:col-span-8">
                {/* Template Learning Card (Formula, Model Answer, Vietnamese Usage Tip) */}
                <div className="space-y-3 rounded-2xl border border-indigo-200/80 bg-slate-50 p-4 sm:p-5 dark:border-indigo-900/50 dark:bg-slate-800/70">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                        {activeWa.level_code} · {activeWa.title}
                      </div>
                      <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                        {activeWa.title_vi}
                      </h2>
                    </div>
                    <button
                      type="button"
                      onClick={() => setWaMemorize((m) => !m)}
                      className={`rounded-full px-3.5 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                        waMemorize
                          ? 'bg-indigo-600 text-white'
                          : 'border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                      }`}
                    >
                      {waMemorize ? 'Đang che câu mẫu' : 'Che câu mẫu để tự nhớ'}
                    </button>
                  </div>

                  <div className="rounded-xl bg-white p-3.5 text-xs leading-relaxed sm:text-sm dark:bg-slate-900">
                    <strong className="text-indigo-600 dark:text-indigo-400">
                      Mẹo sử dụng tiếng Việt:
                    </strong>{' '}
                    {activeWa.theory_vi}
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {activeWa.patterns.map((pat, pi) => (
                      <div
                        key={`${activeWa.id}_pat_${pi}`}
                        className="space-y-1.5 rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-700 dark:bg-slate-900"
                      >
                        <div className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                          Công thức: {pat.pattern}
                        </div>
                        <div className="flex items-center justify-between gap-2">
                          <span
                            className={`text-xs font-semibold ${
                              waMemorize ? 'blur-sm transition hover:blur-none' : ''
                            }`}
                          >
                            Câu mẫu: {pat.example}
                          </span>
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playTts(pat.example, accent, 1.0)}
                            aria-label="Nghe câu mẫu"
                            className={`shrink-0 rounded-lg bg-slate-100 p-1.5 text-indigo-600 dark:bg-slate-800 ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <div className="text-[11px] text-slate-500">{pat.note_vi}</div>
                      </div>
                    ))}
                  </div>

                  {activeWa.template_disclaimer_vi && (
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      {activeWa.template_disclaimer_vi}
                    </p>
                  )}
                </div>

                {/* Individual stable inputs keyed strictly by ex.id */}
                <div className="space-y-3">
                  {activeWa.exercises.map((ex) => {
                    const res = waResults[ex.id];
                    const isLockedGreen = Boolean(res?.is_correct);
                    const hintOpen = Boolean(waHintsOpen[ex.id]);
                    const userVal = waAnswers[ex.id] || '';
                    return (
                      <div
                        key={ex.id}
                        className={`space-y-2.5 rounded-2xl border p-4 ${
                          res
                            ? res.is_correct
                              ? 'border-emerald-300 bg-emerald-50/40 dark:border-emerald-800 dark:bg-emerald-950/20'
                              : 'border-rose-300 bg-rose-50/40 dark:border-rose-800 dark:bg-rose-950/20'
                            : 'border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/50'
                        }`}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="text-sm font-semibold text-slate-900 dark:text-white">
                            {ex.order_index}. {ex.prompt}
                          </div>
                          <button
                            type="button"
                            onClick={() =>
                              setWaHintsOpen((prev) => ({ ...prev, [ex.id]: !prev[ex.id] }))
                            }
                            aria-expanded={hintOpen}
                            className={`inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold text-indigo-600 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-900 dark:text-indigo-400 ${FOCUS_RING}`}
                          >
                            <Lightbulb className="h-3.5 w-3.5" />
                            <span>{hintOpen ? 'Ẩn gợi ý' : 'Gợi ý'}</span>
                          </button>
                        </div>

                        {hintOpen && (
                          <div className="rounded-xl bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                            <div>
                              <strong>Gợi ý:</strong> {ex.hint_vi}
                            </div>
                            {ex.theory_vi && <div className="mt-1 opacity-85">{ex.theory_vi}</div>}
                          </div>
                        )}

                        <input
                          ref={(el) => {
                            waInputRefs.current[ex.id] = el;
                          }}
                          type="text"
                          readOnly={isLockedGreen}
                          value={userVal}
                          onChange={(e) => {
                            const val = e.target.value;
                            setWaAnswers((prev) => ({ ...prev, [ex.id]: val }));
                          }}
                          placeholder="Nhập câu tiếng Anh hoàn chỉnh..."
                          className={`w-full rounded-xl border px-3.5 py-2.5 text-sm ${FOCUS_RING} ${
                            isLockedGreen
                              ? 'border-emerald-400 bg-emerald-50 font-semibold text-emerald-900 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-100'
                              : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                          }`}
                        />

                        {res && (
                          <div
                            className={`space-y-1.5 rounded-xl p-3 text-xs ${
                              res.is_correct
                                ? 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-200'
                                : 'bg-rose-500/15 text-rose-800 dark:text-rose-200'
                            }`}
                          >
                            {res.is_correct ? (
                              <div className="flex flex-wrap items-center gap-2 font-bold">
                                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                                <span>Chính xác (đã khóa câu đúng)</span>
                                {res.equivalent_matched && (
                                  <span className="rounded-full bg-teal-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                    Đáp án tương đương được chấp nhận ({res.matched_variant})
                                  </span>
                                )}
                              </div>
                            ) : (
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-1.5 font-bold">
                                  <XCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                                  <span>So sánh đối chiếu:</span>
                                  {userVal.trim() && (
                                    <del className="rounded bg-rose-500/15 px-1.5 py-0.5 font-mono underline decoration-rose-500 decoration-wavy">
                                      {userVal}
                                    </del>
                                  )}
                                  <span aria-hidden="true">→</span>
                                  <ins className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono font-extrabold text-emerald-800 no-underline underline decoration-emerald-500 decoration-2 dark:text-emerald-200">
                                    <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
                                    {res.expected || res.sample_answer}
                                  </ins>
                                </div>
                              </div>
                            )}
                            {res.explanation_vi && <div>{res.explanation_vi}</div>}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {waNotice && (
                  <div className="rounded-xl bg-indigo-500/10 p-3.5 text-xs font-bold text-indigo-700 dark:text-indigo-300">
                    {waNotice}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={waGrading}
                      onClick={() => void handleBatchGradeWa()}
                      className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white hover:bg-indigo-700 disabled:opacity-50 ${FOCUS_RING}`}
                    >
                      {waGrading ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Check className="h-4 w-4" />
                      )}
                      <span>Nộp tất cả (Chấm đồng loạt)</span>
                    </button>

                    {waWrongCount > 0 && (
                      <button
                        type="button"
                        onClick={handleRetryWrongWa}
                        className={`inline-flex items-center gap-1.5 rounded-xl border border-amber-400 bg-amber-50 px-4 py-2.5 text-xs font-extrabold text-amber-800 hover:bg-amber-100 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-200 ${FOCUS_RING}`}
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        <span>Làm lại {waWrongCount} câu sai</span>
                      </button>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      const idx = filteredWaLessons.findIndex((l) => l.id === activeWa.id);
                      if (idx >= 0 && idx + 1 < filteredWaLessons.length) {
                        setWaLessonId(filteredWaLessons[idx + 1].id);
                        setWaResults({});
                        setWaNotice('');
                      }
                    }}
                    className={`rounded-xl bg-slate-100 px-4 py-2.5 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
                  >
                    Bài tiếp theo →
                  </button>
                </div>
              </div>

              {/* RIGHT SIDEBAR: Write & Improve / Grammarly Assistant (Progress, Hints, Error Journal) */}
              <aside className="space-y-4 lg:col-span-4">
                <div className="sticky top-4 space-y-4">
                  {/* Lesson & Curriculum Progress */}
                  {(() => {
                    const exTotal = activeWa.exercises.length;
                    const answeredCount = activeWa.exercises.filter(
                      (ex) => (waAnswers[ex.id] || '').trim().length > 0
                    ).length;
                    const correctCount = activeWa.exercises.filter(
                      (ex) => waResults[ex.id]?.is_correct
                    ).length;
                    const pctDone = exTotal > 0 ? Math.round((correctCount / exTotal) * 100) : 0;
                    const completedLessonsCount = Object.values(waProgress).filter(
                      (p) => Number(p?.best_score || 0) >= 100
                    ).length;

                    return (
                      <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/90 p-4 dark:border-slate-800 dark:bg-slate-800/50">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                            Tiến độ bài học
                          </span>
                          <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                            {pctDone}%
                          </span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                          <div
                            className="h-full rounded-full bg-emerald-500 transition-all"
                            style={{ width: `${pctDone}%` }}
                          />
                        </div>
                        <div className="grid grid-cols-3 gap-2 text-center text-[11px]">
                          <div className="rounded-xl bg-white p-2 dark:bg-slate-900">
                            <div className="font-mono font-extrabold text-slate-900 dark:text-white">
                              {answeredCount}/{exTotal}
                            </div>
                            <div className="text-slate-500">Đã điền</div>
                          </div>
                          <div className="rounded-xl bg-white p-2 dark:bg-slate-900">
                            <div className="font-mono font-extrabold text-emerald-600">
                              {correctCount}
                            </div>
                            <div className="text-slate-500">Đúng</div>
                          </div>
                          <div className="rounded-xl bg-white p-2 dark:bg-slate-900">
                            <div className="font-mono font-extrabold text-indigo-600">
                              {completedLessonsCount}/{waLessons.length || 36}
                            </div>
                            <div className="text-slate-500">Bài đạt 100%</div>
                          </div>
                        </div>
                      </div>
                    );
                  })()}

                  {/* Quick Suggestions & Formula Reference */}
                  <div className="space-y-2.5 rounded-2xl border border-indigo-200/80 bg-white p-4 dark:border-indigo-900/50 dark:bg-slate-900">
                    <div className="flex items-center gap-1.5 text-xs font-extrabold text-indigo-700 dark:text-indigo-300">
                      <Lightbulb className="h-4 w-4" />
                      <span>Gợi ý cấu trúc &amp; Mục tiêu</span>
                    </div>
                    {activeWa.objectives && activeWa.objectives.length > 0 && (
                      <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
                        {activeWa.objectives.slice(0, 3).map((obj, oi) => (
                          <li key={oi} className="flex items-start gap-1.5">
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                            <span>{obj}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                    <div className="space-y-1.5 border-t border-slate-100 pt-2 dark:border-slate-800">
                      {activeWa.patterns.slice(0, 2).map((p, pi) => (
                        <div
                          key={pi}
                          className="rounded-xl bg-slate-50 p-2.5 text-[11px] dark:bg-slate-800/60"
                        >
                          <div className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
                            {p.pattern}
                          </div>
                          <div className="mt-0.5 text-slate-500">{p.note_vi}</div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Error Journal Quick-Peek */}
                  <div className="space-y-2.5 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1.5 text-xs font-extrabold text-rose-700 dark:text-rose-300">
                        <AlertCircle className="h-4 w-4" />
                        Sổ lỗi cá nhân ({unresolvedCount})
                      </span>
                      <button
                        type="button"
                        onClick={() => setTab('journal')}
                        className={`text-[11px] font-bold text-indigo-600 hover:underline dark:text-indigo-400 ${FOCUS_RING}`}
                      >
                        Mở sổ lỗi →
                      </button>
                    </div>
                    {journalEntries.filter((e) => !e.resolved).length === 0 ? (
                      <p className="text-xs text-slate-500">
                        Chưa có lỗi tồn đọng. Các câu viết sai sẽ tự động lưu tại đây.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {journalEntries
                          .filter((e) => !e.resolved)
                          .slice(0, 3)
                          .map((e) => (
                            <div
                              key={e.id}
                              className="rounded-xl bg-rose-50/60 p-2.5 text-[11px] dark:bg-rose-950/30"
                            >
                              <div className="line-clamp-1 font-semibold text-slate-800 dark:text-slate-100">
                                {e.prompt}
                              </div>
                              <div className="mt-0.5 font-mono text-emerald-700 dark:text-emerald-300">
                                → {e.expected_answer}
                              </div>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>
                </div>
              </aside>
            </div>
          ) : (
            <div className="rounded-2xl bg-slate-50 p-6 text-center text-sm text-slate-500 dark:bg-slate-800/40">
              Không có bài học phù hợp bộ lọc hiện tại.
            </div>
          )}
        </section>
      )}

      {/* TAB 2: SENTENCE TRANSFORMATIONS (1,064 items with filters, pagination, batch grade, retry wrong) */}
      {tab === 'transformations' && (
        <section className="zopa-card space-y-4 p-5">
          {/* Search & Difficulty Filters */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <input
              type="text"
              value={tfSearch}
              onChange={(e) => setTfSearch(e.target.value)}
              placeholder="Tìm theo từ khóa, mẫu ngữ pháp hoặc câu gốc..."
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs md:col-span-6 dark:border-slate-700 dark:bg-slate-900"
            />
            <select
              value={tfCat}
              onChange={(e) => setTfCat(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold md:col-span-4 dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Tất cả chuyên đề ({tfTotal.toLocaleString('vi-VN')} câu)</option>
              {tfCats.map((c, idx) => (
                <option key={`${c.category}_${idx}`} value={c.category}>
                  {c.category_vi} ({c.count})
                </option>
              ))}
            </select>
            <select
              value={tfDiff}
              onChange={(e) => setTfDiff(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold md:col-span-2 dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Mọi trình độ</option>
              <option value="B1">B1</option>
              <option value="B2">B2</option>
              <option value="C1">C1</option>
            </select>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-mono text-slate-500">
              Hiển thị {pagedTfItems.length} / {tfItems.length} câu khớp · Trang {tfPage}/{tfPageCount}
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={tfGrading || pagedTfItems.length === 0}
                onClick={() => void handleBatchGradeTf()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white disabled:opacity-50 ${FOCUS_RING}`}
              >
                {tfGrading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                <span>Chấm trang này</span>
              </button>
              {tfWrongCount > 0 && (
                <button
                  type="button"
                  onClick={handleRetryWrongTf}
                  className={`inline-flex items-center gap-1.5 rounded-xl border border-amber-400 bg-amber-50 px-3.5 py-2 text-xs font-extrabold text-amber-800 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-200 ${FOCUS_RING}`}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Làm lại {tfWrongCount} câu sai</span>
                </button>
              )}
            </div>
          </div>

          {tfNotice && (
            <div className="rounded-xl bg-indigo-500/10 p-3 text-xs font-bold text-indigo-700 dark:text-indigo-300">
              {tfNotice}
            </div>
          )}

          {tfLoading ? (
            <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
              <span>Đang tải kho {tfTotal.toLocaleString('vi-VN')} câu biến đổi cấu trúc...</span>
            </div>
          ) : tfError ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              <span className="flex items-center gap-2 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {tfError}
              </span>
              <button
                type="button"
                onClick={() => void loadTransformations()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Thử lại
              </button>
            </div>
          ) : null}

          <div className="space-y-3">
            {pagedTfItems.map((item, idx) => {
              const res = tfResults[item.id];
              const isLockedGreen = Boolean(res?.is_correct);
              const hintOpen = Boolean(tfHintsOpen[item.id]);
              return (
                <div
                  key={item.id}
                  className={`space-y-2 rounded-2xl border p-4 ${
                    res
                      ? res.is_correct
                        ? 'border-emerald-300 bg-emerald-50/40 dark:border-emerald-800 dark:bg-emerald-950/20'
                        : 'border-rose-300 bg-rose-50/40 dark:border-rose-800 dark:bg-rose-950/20'
                      : 'border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/50'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-bold text-indigo-600 dark:text-indigo-400">
                      #{(tfPage - 1) * TF_PAGE_SIZE + idx + 1} · {item.category_vi} ({item.difficulty})
                    </span>
                    <div className="flex items-center gap-2">
                      {item.keyword && (
                        <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono font-bold text-amber-700 dark:text-amber-300">
                          Từ khóa: {item.keyword}
                        </span>
                      )}
                      {item.explanation_vi && (
                        <button
                          type="button"
                          onClick={() =>
                            setTfHintsOpen((p) => ({ ...p, [item.id]: !p[item.id] }))
                          }
                          className={`inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 font-bold text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 ${FOCUS_RING}`}
                        >
                          <HelpCircle className="h-3 w-3" />
                          Gợi ý
                        </button>
                      )}
                    </div>
                  </div>
                  {hintOpen && item.explanation_vi && (
                    <div className="rounded-xl bg-amber-50 p-2.5 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                      {item.explanation_vi}
                    </div>
                  )}
                  <div className="text-sm font-semibold">{item.prompt}</div>
                  <input
                    ref={(el) => {
                      tfInputRefs.current[item.id] = el;
                    }}
                    type="text"
                    readOnly={isLockedGreen}
                    value={tfAnswers[item.id] || ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      setTfAnswers((prev) => ({ ...prev, [item.id]: val }));
                    }}
                    placeholder="Viết lại câu giữ nguyên nghĩa..."
                    className={`w-full rounded-xl border px-3.5 py-2 text-sm ${FOCUS_RING} ${
                      isLockedGreen
                        ? 'border-emerald-400 bg-emerald-50 font-semibold text-emerald-900 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-100'
                        : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                    }`}
                  />
                  {res && (
                    <div
                      className={`space-y-1 rounded-xl p-2.5 text-xs ${
                        res.is_correct
                          ? 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-200'
                          : 'bg-rose-500/15 text-rose-800 dark:text-rose-200'
                      }`}
                    >
                      <div className="flex flex-wrap items-center gap-2 font-bold">
                        <span>
                          {res.is_correct
                            ? '✓ Chính xác!'
                            : `✗ Đáp án mẫu: ${res.expected || res.sample_answer}`}
                        </span>
                        {res.equivalent_matched && (
                          <span className="rounded-full bg-teal-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                            Chấp nhận tương đương ({res.matched_variant})
                          </span>
                        )}
                      </div>
                      {res.explanation_vi && <div>{res.explanation_vi}</div>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              disabled={tfPage <= 1}
              onClick={() => setTfPage((p) => Math.max(1, p - 1))}
              className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold disabled:opacity-40 dark:bg-slate-800 ${FOCUS_RING}`}
            >
              ← Trang trước
            </button>
            <span className="font-mono text-xs text-slate-500">
              Trang {tfPage} / {tfPageCount}
            </span>
            <button
              type="button"
              disabled={tfPage >= tfPageCount}
              onClick={() => setTfPage((p) => Math.min(tfPageCount, p + 1))}
              className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold disabled:opacity-40 dark:bg-slate-800 ${FOCUS_RING}`}
            >
              Trang sau →
            </button>
          </div>
        </section>
      )}

      {/* TAB 3: PERSISTENT USER ERROR JOURNAL */}
      {tab === 'journal' && (
        <section className="zopa-card space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                Sổ Lỗi Viết Câu Cá Nhân
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Tự động lưu các câu bạn làm sai từ Writing Academy &amp; Viết lại câu (tách biệt theo
                từng tài khoản).
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setJournalFilter('unresolved')}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  journalFilter === 'unresolved'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                Chưa sửa ({unresolvedCount})
              </button>
              <button
                type="button"
                onClick={() => setJournalFilter('all')}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  journalFilter === 'all'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                Tất cả ({journalEntries.length})
              </button>
            </div>
          </div>

          {journalLoading ? (
            <div className="flex items-center justify-center gap-2 py-8 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang tải sổ lỗi...</span>
            </div>
          ) : journalError ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              <span className="flex items-center gap-2 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {journalError}
              </span>
              <button
                type="button"
                onClick={() => void loadJournal()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Thử lại
              </button>
            </div>
          ) : visibleJournal.length === 0 ? (
            <div className="rounded-2xl bg-slate-50 p-8 text-center text-sm text-slate-500 dark:bg-slate-800/40">
              {journalFilter === 'unresolved'
                ? 'Chưa có lỗi tồn đọng. Khi bạn nộp bài có câu sai, hệ thống sẽ ghi vào đây để ôn lại.'
                : 'Sổ lỗi đang trống.'}
            </div>
          ) : (
            <div className="space-y-3">
              {visibleJournal.map((entry) => (
                <div
                  key={entry.id}
                  className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 sm:flex-row sm:items-center dark:border-slate-800 dark:bg-slate-800/40"
                >
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                      <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-bold text-indigo-700 dark:text-indigo-300">
                        {entry.mode}
                      </span>
                      <span className="text-slate-500">
                        {entry.item_id} · {entry.attempts} lần
                      </span>
                      {entry.resolved ? (
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-bold text-emerald-700 dark:text-emerald-300">
                          Đã sửa
                        </span>
                      ) : null}
                    </div>
                    <p className="text-sm font-bold text-slate-900 dark:text-white">
                      {entry.prompt}
                    </p>
                    <p className="text-xs text-rose-600 dark:text-rose-400">
                      Câu bạn nhập: <span className="font-mono">{entry.user_answer || '(trống)'}</span>
                    </p>
                    <p className="text-xs text-emerald-700 dark:text-emerald-300">
                      Đáp án chuẩn: <span className="font-mono font-bold">{entry.expected_answer}</span>
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    {!entry.resolved && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiPost(`/api/writing/error-journal/${entry.id}/resolve`, {}).catch(
                            () => {}
                          );
                          void loadJournal();
                        }}
                        className={`inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700 ${FOCUS_RING}`}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Đã hiểu</span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={async () => {
                        await apiDelete(`/api/writing/error-journal/${entry.id}`).catch(() => {});
                        void loadJournal();
                      }}
                      aria-label="Xóa mục lỗi"
                      className={`rounded-xl border border-slate-200 bg-white p-2 text-slate-500 hover:border-rose-300 hover:text-rose-600 dark:border-slate-700 dark:bg-slate-900 ${FOCUS_RING}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* TAB 4: KNOWLEDGE & ESP (Khan Academy structured topic/unit mastery view) */}
      {tab === 'knowledge' && (
        <section className="zopa-card space-y-5 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setEspFocus(false)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  !espFocus
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                Knowledge English ({knTopics.length || 12} chủ đề)
              </button>
              <button
                type="button"
                onClick={() => setEspFocus(true)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  espFocus
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                Specialized English (ESP · Thuật ngữ &amp; Đề viết)
              </button>
            </div>
            <button
              type="button"
              onClick={() => setKnShowVi((v) => !v)}
              className={`rounded-full bg-slate-100 px-3 py-1.5 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
            >
              {knShowVi ? 'Ẩn tóm tắt Việt' : 'Hiện tóm tắt Việt'}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {knTopics.map((t, i) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => {
                    setKnIdx(i);
                    setKnQuizAns({});
                    setKnQuizChecked(false);
                  }}
                  className={`inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                    i === knIdx
                      ? 'bg-emerald-600 text-white'
                      : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {knMastered[t.id] && <CheckCircle2 className="h-3 w-3" />}
                  <span>{t.domain}</span>
                </button>
              ))}
            </div>
          </div>

          {knLoading ? (
            <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
              <span>Đang tải 12 chuyên đề Knowledge &amp; ESP...</span>
            </div>
          ) : knError ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              <span className="flex items-center gap-2 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {knError}
              </span>
              <button
                type="button"
                onClick={() => void loadKnowledge()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Thử lại
              </button>
            </div>
          ) : null}

          {activeKn && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-7">
                <div className="space-y-3 rounded-2xl bg-slate-50 p-5 dark:bg-slate-800/70">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                        {activeKn.cefr}
                      </span>
                      {activeKn.esp_tags.slice(0, 3).map((tag) => (
                        <span
                          key={tag}
                          className="rounded-full bg-indigo-500/10 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:text-indigo-300"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => void zopaAudio.playTts(activeKn.passage_en, accent, 1.0)}
                      className={`inline-flex items-center gap-1 rounded-full bg-indigo-600 px-3 py-1 text-xs font-bold text-white ${FOCUS_RING}`}
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      Nghe bài đọc
                    </button>
                  </div>
                  <h2 className="text-lg font-extrabold">{activeKn.title}</h2>
                  <div className="text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                    {activeKn.title_vi}
                  </div>
                  <p className="font-serif text-sm leading-relaxed">{activeKn.passage_en}</p>
                  {knShowVi && (
                    <div className="rounded-xl bg-white p-3 text-xs dark:bg-slate-900">
                      <strong>Tóm tắt tiếng Việt:</strong> {activeKn.summary_vi}
                    </div>
                  )}
                </div>

                {activeKn.writing_prompt && (
                  <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/50 p-4 text-xs space-y-1 dark:border-indigo-900/50 dark:bg-indigo-950/20">
                    <div className="font-extrabold text-indigo-700 dark:text-indigo-300">
                      Đề viết ứng dụng ESP:
                    </div>
                    <p>{activeKn.writing_prompt}</p>
                  </div>
                )}
              </div>

              <div className="space-y-4 lg:col-span-5">
                <div className="space-y-2.5 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/70">
                  <h3 className="text-sm font-extrabold">Thuật ngữ chuyên ngành</h3>
                  {activeKn.vocab.map((v, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between gap-2 rounded-xl bg-white p-2.5 text-xs dark:bg-slate-900"
                    >
                      <div>
                        <strong>{v.word}</strong>{' '}
                        <span className="font-mono text-slate-500">{v.ipa}</span>
                        <div className="font-semibold text-emerald-600 dark:text-emerald-300">
                          {v.meaning_vi}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => void zopaAudio.playWord(v.word, accent, 1.0)}
                        className={`rounded-lg bg-slate-100 px-2.5 py-1.5 font-bold dark:bg-slate-800 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>

                <div className="space-y-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/70">
                  <h3 className="flex items-center gap-1.5 text-sm font-extrabold">
                    <BookOpenCheck className="h-4 w-4 text-emerald-500" />
                    Kiểm tra đọc hiểu ({activeKn.quiz.length} câu)
                  </h3>
                  {activeKn.quiz.map((q, qi) => (
                    <div key={q.id} className="space-y-1.5 text-xs">
                      <div className="font-semibold">
                        {qi + 1}. {q.q}
                      </div>
                      {q.options.map((opt) => (
                        <label
                          key={opt}
                          className="flex cursor-pointer items-center gap-2 rounded-lg p-1.5 hover:bg-white dark:hover:bg-slate-900"
                        >
                          <input
                            type="radio"
                            name={`kn_${q.id}`}
                            checked={knQuizAns[q.id] === opt}
                            onChange={() =>
                              setKnQuizAns((prev) => ({ ...prev, [q.id]: opt }))
                            }
                          />
                          <span>{opt}</span>
                        </label>
                      ))}
                      {knQuizChecked && (
                        <div
                          className={`text-[11px] font-bold ${
                            knQuizAns[q.id] === q.answer
                              ? 'text-emerald-600'
                              : 'text-rose-600'
                          }`}
                        >
                          {knQuizAns[q.id] === q.answer
                            ? '✓ Chính xác'
                            : `✗ Đáp án: ${q.answer}`}
                        </div>
                      )}
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => {
                      setKnQuizChecked(true);
                      const allOk = activeKn.quiz.every((q) => knQuizAns[q.id] === q.answer);
                      if (allOk) {
                        const next = { ...knMastered, [activeKn.id]: true };
                        setKnMastered(next);
                        try {
                          localStorage.setItem('zopa_kn_mastered', JSON.stringify(next));
                        } catch {
                          // ignore
                        }
                      }
                    }}
                    className={`w-full rounded-xl bg-indigo-600 py-2 text-xs font-bold text-white ${FOCUS_RING}`}
                  >
                    Kiểm tra đáp án
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* TAB 1B: INTERACTIVE GUIDED WRITING TEMPLATE STUDIO (IELTS Task 1 & 2) */}
      {tab === 'guided' && (
        <GuidedWritingStudio
          onSendToRedPen={(promptText, essayText) => {
            setRedPrompt(promptText);
            setRedText(essayText);
            setTab('redpen');
          }}
        />
      )}

      {/* TAB 5: AI TUTOR (Busuu Conversations + Red-Pen with honest local-rubric badge) */}
      {tab === 'redpen' && (
        <section className="zopa-card space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                  AI Tutor &amp; Hội thoại từng lượt
                </h2>
                {groqConfigured === false || redLocalFallback ? (
                  <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[11px] font-extrabold text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
                    Đánh giá theo quy tắc nội bộ (Rule-Based Offline — không phải LLM)
                  </span>
                ) : groqConfigured === true ? (
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-extrabold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                    Groq AI Active
                  </span>
                ) : null}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Luyện hội thoại song phương có sửa lỗi ngay từng lượt hoặc dán bài viết để kiểm tra lỗi.
              </p>
            </div>

            <div className="flex rounded-xl border border-slate-200 bg-slate-100 p-1 dark:border-slate-700 dark:bg-slate-800">
              <button
                type="button"
                onClick={() => setTutorSubMode('conversation')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  tutorSubMode === 'conversation'
                    ? 'bg-white text-indigo-700 shadow-sm dark:bg-slate-900 dark:text-indigo-300'
                    : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                Hội thoại từng lượt
              </button>
              <button
                type="button"
                onClick={() => setTutorSubMode('essay')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                  tutorSubMode === 'essay'
                    ? 'bg-white text-indigo-700 shadow-sm dark:bg-slate-900 dark:text-indigo-300'
                    : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                <PenTool className="h-3.5 w-3.5" />
                Sửa bài Red-Pen
              </button>
            </div>
          </div>

          {tutorSubMode === 'conversation' ? (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-1.5">
                {[
                  'IELTS Speaking & Everyday Conversation',
                  'Job Interview & Engineering',
                  'Ordering Coffee & Travel',
                ].map((sc) => (
                  <button
                    key={sc}
                    type="button"
                    onClick={() => setScenario(sc)}
                    className={`rounded-full px-3 py-1 text-xs font-bold ${FOCUS_RING} ${
                      scenario === sc
                        ? 'bg-indigo-600 text-white'
                        : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                    }`}
                  >
                    {sc}
                  </button>
                ))}
              </div>

              <div className="max-h-[420px] space-y-3 overflow-y-auto rounded-2xl border border-slate-200 bg-slate-50/70 p-4 zopa-scrollbar dark:border-slate-800 dark:bg-slate-800/40">
                {convTurns.map((turn) => (
                  <div
                    key={turn.id}
                    className={`flex flex-col ${
                      turn.role === 'user' ? 'items-end' : 'items-start'
                    }`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                        turn.role === 'user'
                          ? 'bg-indigo-600 text-white'
                          : 'border border-slate-200 bg-white text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span>{turn.text}</span>
                        {turn.role === 'tutor' && (
                          <button
                            type="button"
                            onClick={() => void playTutorVoice(turn.text)}
                            aria-label="Nghe phản hồi"
                            className={`shrink-0 rounded-lg bg-slate-100 p-1 text-indigo-600 dark:bg-slate-800 ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>

                    {turn.correction && (
                      <div className="mt-1.5 max-w-[85%] rounded-xl border border-amber-200 bg-amber-50/90 p-3 text-xs text-slate-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-slate-100">
                        <div className="flex items-center justify-between gap-2 font-bold">
                          <span className="text-amber-800 dark:text-amber-300">
                            Gợi ý chỉnh câu ({turn.correction.source === 'cloud' ? 'Groq AI' : 'Quy tắc nội bộ Rule-Based — không dùng LLM'}):
                          </span>
                        </div>
                        {turn.correction.corrected && (
                          <div className="mt-1 font-semibold text-emerald-700 dark:text-emerald-300">
                            → {turn.correction.corrected}
                          </div>
                        )}
                        {turn.correction.issues.map((iss, idx) => (
                          <div key={idx} className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                            <span className="line-through text-rose-500">{iss.wrong}</span> →{' '}
                            <strong>{iss.fix}</strong>: {iss.reason}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <form onSubmit={handleSendConversation} className="flex gap-2">
                <button
                  type="button"
                  onClick={handleToggleVoiceInput}
                  aria-label={voiceListening ? 'Dừng thu giọng nói' : 'Nói bằng micro'}
                  title={voiceListening ? 'Đang nghe... bấm để dừng' : 'Nói tiếng Anh bằng micro'}
                  className={`inline-flex shrink-0 items-center justify-center rounded-xl border px-3 py-2.5 text-xs font-bold transition ${FOCUS_RING} ${
                    voiceListening
                      ? 'border-rose-500 bg-rose-600 text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200'
                  }`}
                >
                  {voiceListening ? <Square className="h-4 w-4 fill-current" /> : <Mic className="h-4 w-4" />}
                </button>
                <input
                  type="text"
                  value={convInput}
                  onChange={(e) => setConvInput(e.target.value)}
                  placeholder="Nhập hoặc nói câu trả lời tiếng Anh để kiểm tra..."
                  className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="submit"
                  disabled={convBusy || !convInput.trim()}
                  className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white disabled:opacity-50 ${FOCUS_RING}`}
                >
                  {convBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  <span>Gửi</span>
                </button>
              </form>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              {/* Left: Focused Document Editor + Accessible Inline Error Diff View */}
              <div className="space-y-4 lg:col-span-7">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <input
                    type="text"
                    value={redPrompt}
                    onChange={(e) => setRedPrompt(e.target.value)}
                    placeholder="Đề bài (tùy chọn), ví dụ: Discuss advantages of learning English..."
                    className="min-w-[240px] flex-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                  />
                  <select
                    value={redStyle}
                    onChange={(e) => setRedStyle(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
                  >
                    <option value="academic">Academic / IELTS</option>
                    <option value="business">Business / TOEIC</option>
                    <option value="casual">Giao tiếp tự nhiên</option>
                  </select>
                </div>

                <textarea
                  rows={7}
                  value={redText}
                  onChange={(e) => setRedText(e.target.value)}
                  placeholder="Nhập đoạn văn tiếng Anh bạn muốn kiểm tra..."
                  className="w-full rounded-2xl border border-slate-200 bg-white p-4 text-sm leading-relaxed dark:border-slate-700 dark:bg-slate-900"
                />

                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-500">
                    {redText.trim() ? `${redText.trim().split(/\s+/).length} từ` : '0 từ'}
                  </span>
                  <button
                    type="button"
                    disabled={redLoading || !redText.trim()}
                    onClick={() => void runRedPen()}
                    className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white disabled:opacity-50 ${FOCUS_RING}`}
                  >
                    {redLoading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Sparkles className="h-4 w-4" />
                    )}
                    <span>Chấm &amp; Sửa lỗi</span>
                  </button>
                </div>

                {redResult && (redResult.inline_errors || []).length > 0 && (
                  <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-800/40">
                    <div className="flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                      <AlertCircle className="h-3.5 w-3.5 text-rose-500" />
                      <span>Văn bản đánh dấu lỗi trực tiếp (Inline Diff)</span>
                    </div>
                    <div className="rounded-xl bg-white p-4 text-sm leading-loose text-slate-800 dark:bg-slate-900 dark:text-slate-100">
                      {renderAccessibleAnnotatedText(redText, redResult.inline_errors || [])}
                    </div>
                  </div>
                )}
              </div>

              {/* Right: Grammarly-style Suggestion & Feedback Sidebar */}
              <aside className="space-y-4 lg:col-span-5">
                {redResult ? (
                  <div className="space-y-4 rounded-2xl border border-indigo-500/20 bg-slate-50 p-4 dark:bg-slate-800/70">
                    {(redResult.overall_feedback_vi || redResult.feedback_vi || redResult.summary_vi) && (
                      <div className="rounded-xl bg-indigo-500/10 p-3 text-xs leading-relaxed">
                        <strong>Nhận xét:</strong>{' '}
                        {redResult.overall_feedback_vi || redResult.feedback_vi || redResult.summary_vi}
                      </div>
                    )}

                    {(redResult.inline_errors || []).length > 0 ? (
                      <div className="space-y-2">
                        <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-rose-600 dark:text-rose-400">
                          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Gợi ý chỉnh sửa ({redResult.inline_errors!.length})</span>
                        </div>
                        {redResult.inline_errors!.map((err, i) => (
                          <div
                            key={i}
                            className="space-y-1.5 rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-700 dark:bg-slate-900"
                          >
                            <div className="flex flex-wrap items-center gap-1.5">
                              <XCircle className="h-3.5 w-3.5 shrink-0 text-rose-500" aria-hidden="true" />
                              <del className="text-rose-600 underline decoration-rose-400 decoration-wavy dark:text-rose-400">
                                {err.wrong_span}
                              </del>
                              <span aria-hidden="true">→</span>
                              <ins className="inline-flex items-center gap-1 font-bold text-emerald-700 no-underline underline decoration-emerald-500 decoration-2 dark:text-emerald-300">
                                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                                {err.fix}
                              </ins>
                            </div>
                            {err.explanation_vi && (
                              <div className="text-slate-600 dark:text-slate-300">
                                {err.explanation_vi}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 rounded-xl bg-emerald-500/10 p-3 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="h-4 w-4 shrink-0" />
                        <span>Không phát hiện lỗi ngữ pháp/chính tả theo bộ quy tắc hiện tại.</span>
                      </div>
                    )}

                    {redResult.corrected_text && (
                      <div className="space-y-2 border-t border-slate-200 pt-3 dark:border-slate-700">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold uppercase text-emerald-600 dark:text-emerald-400">
                            Bản đề xuất ({redResult.engine || 'Rubric'})
                          </span>
                          <button
                            type="button"
                            onClick={() => void playTutorVoice(redResult.corrected_text || '')}
                            className={`inline-flex items-center gap-1 rounded-full bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-3 w-3" />
                            Nghe bản chuẩn
                          </button>
                        </div>
                        <div className="rounded-xl bg-white p-3 text-xs font-medium leading-relaxed dark:bg-slate-900">
                          {redResult.corrected_text}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="space-y-2 rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 p-5 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-800/30 dark:text-slate-400">
                    <div className="font-bold text-slate-700 dark:text-slate-200">
                      Trợ lý Gợi ý Chỉnh bài (Write &amp; Improve)
                    </div>
                    <p>
                      Nhập đoạn văn ở khung bên trái rồi bấm <strong>Chấm &amp; Sửa lỗi</strong> để
                      xem đánh dấu lỗi trực tiếp (gạch ngang + gạch chân + biểu tượng) và đề xuất
                      chỉnh sửa từng điểm.
                    </p>
                  </div>
                )}
              </aside>
            </div>
          )}

          {/* Hybrid RAG AI Tutor + Citations + Learner Profile Personalization */}
          <GlassSurface level={2} className="mt-6 space-y-4 p-5" data-testid="hybrid-rag-tutor-panel">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--glass-border-subtle)] pb-3">
              <div>
                <h3 className="text-sm font-extrabold text-[var(--glass-text-primary)]">
                  Gia sư AI Hybrid RAG · Trích dẫn giáo trình thực tế (SQLite FTS5)
                </h3>
                <p className="text-xs text-[var(--glass-text-secondary)]">
                  Tìm kiếm BM25 trên cơ sở tri thức Zopalish, chống prompt-injection, hỗ trợ biến thể Anh-Anh/Anh-Mỹ &amp; bảo mật PII.
                </p>
              </div>
              <div className="flex items-center gap-2">
                {(['A2', 'B1', 'B2', 'C1'] as const).map((lvl) => (
                  <GlassChip key={lvl} selected={ragCefr === lvl} onClick={() => setRagCefr(lvl)}>
                    {lvl}
                  </GlassChip>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-8">
                <div className="flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    data-testid="rag-tutor-input"
                    value={ragQuestion}
                    onChange={(e) => setRagQuestion(e.target.value)}
                    placeholder="Hỏi ngữ pháp, biến thể US/UK, IELTS/TOEIC, IPA hoặc đoạn OCR..."
                    className="flex-1 rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-xs font-medium text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  />
                  <button
                    type="button"
                    data-testid="rag-tutor-submit"
                    disabled={ragBusy || !ragQuestion.trim()}
                    onClick={() => void askHybridRagTutor()}
                    className={`inline-flex items-center justify-center gap-1.5 rounded-xl bg-sky-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-sky-700 disabled:opacity-55 ${FOCUS_RING}`}
                  >
                    {ragBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                    <span>Hỏi Hybrid RAG</span>
                  </button>
                </div>
                <p className="text-[11px] font-medium text-amber-700 dark:text-amber-300">
                  Không nhập CCCD, SĐT, email hoặc thông tin cá nhân vào câu hỏi gửi AI.
                </p>

                {ragAnswer && (
                  <GlassCard level={1} className="space-y-3 p-4" data-testid="rag-tutor-answer">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono font-bold ${
                          ragAnswer.grounded
                            ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                            : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                        }`}
                      >
                        {ragAnswer.grounded ? '✓ Grounded Citation' : '◎ Guard / Refusal'} · {ragAnswer.engine_mode}
                      </span>
                      <span className="font-mono text-[10px] text-[var(--glass-text-secondary)]">
                        {ragAnswer.provider} {ragAnswer.latency_ms ? `· ${ragAnswer.latency_ms}ms` : ''}
                      </span>
                    </div>

                    <p className="whitespace-pre-line text-xs leading-relaxed text-[var(--glass-text-primary)]">
                      {ragAnswer.answer_vi}
                    </p>
                    {ragAnswer.us_uk_note && (
                      <div className="rounded-xl border border-sky-300/40 bg-sky-500/10 px-3 py-2 text-[11px] text-sky-900 dark:text-sky-200">
                        {ragAnswer.us_uk_note}
                      </div>
                    )}

                    {(ragAnswer.tools_used || []).length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5" data-testid="rag-tools-used">
                        <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                          Công cụ AI đã chạy:
                        </span>
                        {ragAnswer.tools_used!.map((t) => (
                          <span
                            key={t}
                            className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:text-sky-300"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}

                    {(ragAnswer.recommended_actions || []).length > 0 && (
                      <div className="flex flex-wrap gap-1.5" data-testid="rag-recommended-actions">
                        {ragAnswer.recommended_actions!.map((act, i) => (
                          <button
                            key={`${act.route}-${i}`}
                            type="button"
                            onClick={() => {
                              window.location.hash = act.route.startsWith('#') ? act.route : `#${act.route}`;
                            }}
                            className={`rounded-xl border border-indigo-300/60 bg-white/75 px-3 py-1 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-700/60 dark:bg-slate-800 dark:text-sky-300 ${FOCUS_RING}`}
                          >
                            {act.label} →
                          </button>
                        ))}
                      </div>
                    )}

                    {(ragAnswer.citations || []).length > 0 && (
                      <div className="space-y-1.5 border-t border-[var(--glass-border-subtle)] pt-2.5" data-testid="rag-citations-list">
                        <div className="text-[11px] font-extrabold uppercase tracking-wider text-[var(--glass-text-secondary)]">
                          Nguồn trích dẫn ({ragAnswer.citations!.length})
                        </div>
                        {ragAnswer.citations!.map((c) => (
                          <div key={c.chunk_id} className="rounded-xl border border-[var(--glass-border-subtle)] bg-white/60 p-2.5 text-[11px] dark:bg-slate-900/60">
                            <div className="flex flex-wrap items-center justify-between gap-1 font-bold">
                              <span className="text-indigo-700 dark:text-sky-300">
                                [{c.chunk_id}] {c.title}
                              </span>
                              <span className="font-mono text-[10px] text-slate-500">
                                {c.source_table} · {c.cefr} · score {c.score}
                              </span>
                            </div>
                            <p className="mt-1 text-[var(--glass-text-secondary)]">{c.snippet}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </GlassCard>
                )}
              </div>

              {/* Learner AI Personalization Profile (View / Reset) */}
              <GlassCard level={1} className="space-y-2.5 p-4 lg:col-span-4" data-testid="ai-learner-profile-card">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold text-[var(--glass-text-primary)]">
                    Hồ sơ cá nhân hóa AI
                  </span>
                  {learnerProfile && (
                    <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:text-sky-300">
                      {learnerProfile.target_cefr}
                    </span>
                  )}
                </div>
                {learnerProfile ? (
                  <>
                    <div className="flex items-center justify-between text-[11px] text-[var(--glass-text-secondary)]">
                      <span>Thẻ SRS: {learnerProfile.srs_cards_count ?? 0}</span>
                      <span>Lỗi chưa xong: {learnerProfile.unresolved_mistakes_count ?? 0}</span>
                    </div>
                    <input
                      type="text"
                      value={goalDraft}
                      onChange={(e) => setGoalDraft(e.target.value)}
                      placeholder="Mục tiêu học (vd: IELTS 7.0 Writing)"
                      className="w-full rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={profileBusy}
                        onClick={() => void handleSaveLearnerGoal()}
                        className="flex-1 rounded-xl bg-indigo-600 px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700"
                      >
                        Lưu mục tiêu
                      </button>
                      <button
                        type="button"
                        data-testid="reset-ai-profile-btn"
                        disabled={profileBusy}
                        onClick={() => void handleResetLearnerProfile()}
                        className="inline-flex items-center gap-1 rounded-xl border border-rose-300 px-2.5 py-1.5 text-[11px] font-bold text-rose-600 hover:bg-rose-50 dark:border-rose-800 dark:text-rose-300"
                      >
                        <Trash2 className="h-3 w-3" />
                        <span>Đặt lại</span>
                      </button>
                    </div>
                  </>
                ) : (
                  <p className="text-[11px] text-[var(--glass-text-secondary)]">
                    Đăng nhập để lưu và quản lý mục tiêu, chủ điểm yếu và nhật ký lỗi AI tách biệt theo tài khoản.
                  </p>
                )}
              </GlassCard>
            </div>
          </GlassSurface>
        </section>
      )}
    </div>
  );
};

export default WritingAiTutorPage;
