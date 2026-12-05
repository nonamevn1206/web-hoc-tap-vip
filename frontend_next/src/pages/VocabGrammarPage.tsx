import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  BookMarked,
  BookOpen,
  Camera,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  FolderPlus,
  History,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  RotateCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
  Volume2,
  X,
  Zap,
} from 'lucide-react';
import { useLearnerPreferences } from '../components/Layout';
import { apiDelete, apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { usePrefersReducedMotion } from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';
import type { NoteItem } from '../types';

type SubTab = 'dict' | 'srs' | 'ocr' | 'grammar' | 'history';
type StudyMode = 'flashcards' | 'learn' | 'quick_test';
type DictReviewFilter = 'all' | 'needs_review' | 'verified';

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

interface LookupHistoryEntry {
  word: string;
  ipa?: string;
  meaning_vi?: string;
  viewedAt: number;
}

const LOOKUP_HISTORY_KEY = 'zopa_vocab_lookup_history_v1';

function resolveVocabTabFromLocation(): SubTab | null {
  if (typeof window === 'undefined') return null;
  const rawHash = (window.location.hash || '').replace(/^#\/?/, '');
  const [hashBase, hashQs] = rawHash.split('?');
  const params = new URLSearchParams(hashQs || window.location.search || '');
  const tabParam = (params.get('tab') || '').toLowerCase().trim();
  if (tabParam === 'ocr') return 'ocr';
  if (tabParam === 'srs') return 'srs';
  if (tabParam === 'grammar') return 'grammar';
  if (tabParam === 'history') return 'history';
  if (tabParam === 'dict' || tabParam === 'dictionary') return 'dict';
  const baseLow = (hashBase || '').toLowerCase().trim();
  if (baseLow === 'srs') return 'srs';
  if (baseLow === 'grammar') return 'grammar';
  return null;
}

interface DictionarySense {
  vocab_id?: number;
  pos: string;
  cefr?: string;
  ipa_uk?: string;
  ipa_us?: string;
  meaning_vi?: string;
  meaning_en?: string;
  example?: string;
  collocations?: string[];
  synonyms?: string[];
  antonyms?: string[];
  verification_tier?: string;
  review_badge?: string;
}

interface WordFormRef {
  word: string;
  relation: string;
}

interface VocabEntry {
  id?: number;
  word: string;
  word_lower?: string;
  pos?: string;
  primary_pos?: string;
  pos_list?: string[];
  cefr?: string;
  ipa_uk?: string;
  ipa_us?: string;
  syllables?: string;
  phonics_breakdown?: string;
  meaning_vi?: string;
  meaning_en?: string;
  definition_en?: string;
  example?: string;
  example_en?: string;
  examples?: string[];
  collocations?: string[];
  synonyms?: string[];
  antonyms?: string[];
  word_forms?: WordFormRef[];
  senses?: DictionarySense[];
  sense_count?: number;
  tags?: string;
  verification_tier?: string;
  review_badge?: string;
  in_srs?: number;
}

interface SrsDeck {
  id: number;
  name: string;
  description?: string;
  card_count?: number;
  due_count?: number;
}

interface SrsCard extends VocabEntry {
  id: number;
  deck_id: number;
  status: string;
  interval: number;
  repetitions: number;
  next_review_date: string;
}

interface GrammarModule {
  id: number;
  order_num?: number;
  cefr: string;
  title_vi: string;
  title_en: string;
  summary_vi: string;
  formula: string;
  explanation_vi: string;
  traps_vi: string;
  examples?: Array<string | { en?: string; sentence?: string; vi?: string; meaning_vi?: string }>;
  exercises?: Array<{
    q?: string;
    prompt?: string;
    options?: string[];
    answer?: string;
    ans?: number;
    explanation_vi?: string;
  }>;
  completed?: number;
  best_score?: number;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

function tierBadge(tier?: string, explicitBadge?: string): { label: string; cls: string } {
  // Never show a "Curated" badge on unreviewed records
  if (tier === 'human_curated') {
    return {
      label: 'Đã duyệt thủ công',
      cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
    };
  }
  if (tier === 'open_dict_auto' || tier === 'morphological_lemma_auto') {
    return {
      label: 'Tự động xác thực',
      cls: 'bg-sky-500/15 text-sky-700 dark:text-sky-300',
    };
  }
  if (
    explicitBadge &&
    explicitBadge !== 'Curated' &&
    !/curated/i.test(explicitBadge) &&
    explicitBadge === 'Tự động xác thực'
  ) {
    return {
      label: 'Tự động xác thực',
      cls: 'bg-sky-500/15 text-sky-700 dark:text-sky-300',
    };
  }
  return {
    label: 'Chưa kiểm duyệt',
    cls: 'bg-amber-500/15 text-amber-800 dark:text-amber-300',
  };
}

export const VocabGrammarPage: React.FC = () => {
  const { accent, reducedMotion } = useLearnerPreferences();
  const prefersReducedMotion = usePrefersReducedMotion();
  const effectiveReducedMotion = reducedMotion || prefersReducedMotion;
  const [tab, setTab] = useState<SubTab>(() => resolveVocabTabFromLocation() || 'dict');

  // Stats
  const [vocabTotal, setVocabTotal] = useState(261000);
  const [srsStats, setSrsStats] = useState({
    learning: 0,
    reviewing: 0,
    mastered: 0,
    total: 0,
    due: 0,
  });

  // Dictionary state
  const [dictQuery, setDictQuery] = useState('');
  const [dictCefr, setDictCefr] = useState('');
  const [dictPos, setDictPos] = useState('');
  const [dictTag, setDictTag] = useState('');
  const [dictReviewFilter, setDictReviewFilter] = useState<DictReviewFilter>('all');
  const [dictPage, setDictPage] = useState(1);
  const [dictTotal, setDictTotal] = useState(0);
  const [dictItems, setDictItems] = useState<VocabEntry[]>([]);
  const [dictLoading, setDictLoading] = useState(false);
  const [dictError, setDictError] = useState<string | null>(null);
  const [addedWords, setAddedWords] = useState<Record<string, boolean>>({});
  const [notedWords, setNotedWords] = useState<Record<string, boolean>>({});

  // Word Detail Drawer/Modal state
  const [detailWord, setDetailWord] = useState<VocabEntry | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailPosTab, setDetailPosTab] = useState<string>('__all__');
  const [noteFeedback, setNoteFeedback] = useState<string | null>(null);
  const [customNoteText, setCustomNoteText] = useState('');
  const DICT_PAGE_SIZE = 36;

  // Learning History state (Recent lookups, Notes, SRS Cards, Completed Grammar)
  const [lookupHistory, setLookupHistory] = useState<LookupHistoryEntry[]>(() => {
    try {
      const raw = localStorage.getItem(LOOKUP_HISTORY_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  });
  const [notesList, setNotesList] = useState<NoteItem[]>([]);
  const [srsAllCards, setSrsAllCards] = useState<SrsCard[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  // SRS & Quizlet Study Modes state
  const [decks, setDecks] = useState<SrsDeck[]>([]);
  const [selectedDeckId, setSelectedDeckId] = useState<number>(0);
  const [newDeckName, setNewDeckName] = useState('');
  const [dueCards, setDueCards] = useState<SrsCard[]>([]);
  const [studyMode, setStudyMode] = useState<StudyMode>('flashcards');
  const [cardIdx, setCardIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [includeAllSrs, setIncludeAllSrs] = useState(false);

  // Learn mode state
  const [learnInput, setLearnInput] = useState('');
  const [learnFeedback, setLearnFeedback] = useState<'idle' | 'correct' | 'wrong'>('idle');

  // Quick Test mode state
  const [testAnswers, setTestAnswers] = useState<Record<number, string>>({});
  const [testSubmitted, setTestSubmitted] = useState(false);

  // OCR state
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [camActive, setCamActive] = useState(false);
  const [ocrText, setOcrText] = useState('');
  const [ocrMatches, setOcrMatches] = useState<VocabEntry[]>([]);
  const [ocrNotice, setOcrNotice] = useState('');
  const [ocrLoading, setOcrLoading] = useState(false);

  // Grammar state
  const [grammarCefr, setGrammarCefr] = useState('');
  const [grammarQ, setGrammarQ] = useState('');
  const [grammarModules, setGrammarModules] = useState<GrammarModule[]>([]);
  const [selectedModId, setSelectedModId] = useState<number>(0);
  const [grammarAnswers, setGrammarAnswers] = useState<Record<number, string>>({});
  const [grammarResult, setGrammarResult] = useState<string>('');

  const loadStatsAndDecks = useCallback(async () => {
    try {
      const [st, dk] = await Promise.all([
        apiGet<{
          total_vocabulary?: number;
          srs?: { learning: number; reviewing: number; mastered: number; total: number; due: number };
        }>('/api/vocab/stats'),
        apiGet<{ decks?: SrsDeck[] }>('/api/srs/decks'),
      ]);
      if (st?.total_vocabulary) setVocabTotal(st.total_vocabulary);
      if (st?.srs) setSrsStats(st.srs);
      const deckList = Array.isArray(dk?.decks) ? dk.decks : [];
      setDecks(deckList);
      if (deckList[0] && !selectedDeckId) {
        setSelectedDeckId(deckList[0].id);
      }
    } catch {
      // ignore
    }
  }, [selectedDeckId]);

  useEffect(() => {
    const syncSubTab = () => {
      const resolved = resolveVocabTabFromLocation();
      if (resolved) setTab(resolved);
    };
    const onSubnav = (ev: Event) => {
      const det = (ev as CustomEvent<{ subTab?: string; hashQuery?: string }>).detail;
      const st = String(det?.subTab || '').toLowerCase();
      if (st === 'ocr' || st === 'srs' || st === 'grammar' || st === 'dict' || st === 'history') {
        setTab(st as SubTab);
        return;
      }
      if (det?.hashQuery?.includes('tab=ocr')) setTab('ocr');
      else if (det?.hashQuery?.includes('tab=srs')) setTab('srs');
      else if (det?.hashQuery?.includes('tab=grammar')) setTab('grammar');
      else if (det?.hashQuery?.includes('tab=history')) setTab('history');
    };
    window.addEventListener('hashchange', syncSubTab);
    window.addEventListener('zopa:subnav', onSubnav);
    return () => {
      window.removeEventListener('hashchange', syncSubTab);
      window.removeEventListener('zopa:subnav', onSubnav);
    };
  }, []);

  useEffect(() => {
    void loadStatsAndDecks();
    return () => {
      zopaAudio.stopAll();
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, [loadStatsAndDecks]);

  // Dictionary search (wired to grouped /api/dictionary/search with fallback to /api/search)
  const runDictSearch = useCallback(
    async (pageOverride?: number) => {
      const targetPage = pageOverride ?? dictPage;
      setDictLoading(true);
      setDictError(null);
      try {
        const params = new URLSearchParams({
          limit: String(DICT_PAGE_SIZE),
          page: String(targetPage),
          offset: String((targetPage - 1) * DICT_PAGE_SIZE),
        });
        if (dictQuery.trim()) params.set('q', dictQuery.trim());
        if (dictCefr) params.set('cefr', dictCefr);
        if (dictPos) params.set('pos', dictPos);
        if (dictTag) params.set('tag', dictTag);
        if (dictReviewFilter === 'verified') params.set('tier', 'human_curated');

        try {
          const res = await apiGet<{ items?: VocabEntry[]; total?: number }>(
            `/api/dictionary/search?${params.toString()}`
          );
          const list = Array.isArray(res?.items) ? res.items : [];
          setDictItems(list);
          setDictTotal(typeof res?.total === 'number' ? res.total : list.length);
        } catch {
          const fallbackParams = new URLSearchParams({
            limit: String(DICT_PAGE_SIZE),
            offset: String((targetPage - 1) * DICT_PAGE_SIZE),
          });
          if (dictQuery.trim()) fallbackParams.set('q', dictQuery.trim());
          if (dictCefr) fallbackParams.set('cefr', dictCefr);
          if (dictTag) fallbackParams.set('tag', dictTag);
          const res = await apiGet<{ items?: VocabEntry[]; count?: number }>(
            `/api/search?${fallbackParams.toString()}`
          );
          const list = Array.isArray(res?.items) ? res.items : [];
          setDictItems(list);
          setDictTotal(typeof res?.count === 'number' ? res.count : list.length);
        }
      } catch (err) {
        setDictItems([]);
        setDictError(err instanceof Error ? err.message : 'Không thể tải dữ liệu từ điển.');
      } finally {
        setDictLoading(false);
      }
    },
    [dictCefr, dictPage, dictPos, dictQuery, dictReviewFilter, dictTag]
  );

  const visibleDictItems = useMemo(() => {
    if (dictReviewFilter === 'needs_review') {
      return dictItems.filter((item) => {
        const inSrs = Boolean(item.in_srs) || addedWords[item.word.toLowerCase()];
        const isVerified =
          item.verification_tier === 'human_curated' ||
          item.verification_tier === 'open_dict_auto' ||
          item.verification_tier === 'morphological_lemma_auto';
        return inSrs || !isVerified;
      });
    }
    if (dictReviewFilter === 'verified') {
      return dictItems.filter(
        (item) =>
          item.verification_tier === 'human_curated' ||
          item.verification_tier === 'open_dict_auto' ||
          item.verification_tier === 'morphological_lemma_auto'
      );
    }
    return dictItems;
  }, [dictItems, dictReviewFilter, addedWords]);

  useEffect(() => {
    if (tab === 'dict') void runDictSearch();
  }, [tab, runDictSearch]);

  const recordLookupHistory = useCallback((entry: VocabEntry) => {
    const w = String(entry.word || '').trim();
    if (!w) return;
    setLookupHistory((prev) => {
      const next: LookupHistoryEntry[] = [
        {
          word: w,
          ipa: entry.ipa_uk || entry.ipa_us || '',
          meaning_vi: entry.meaning_vi || '',
          viewedAt: Date.now(),
        },
        ...prev.filter((item) => item.word.toLowerCase() !== w.toLowerCase()),
      ].slice(0, 40);
      try {
        localStorage.setItem(LOOKUP_HISTORY_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const openWordDetail = useCallback(
    async (seed: VocabEntry | string) => {
      const wordText = typeof seed === 'string' ? seed : seed.word;
      const clean = wordText.trim();
      if (!clean) return;
      setNoteFeedback(null);
      setDetailError(null);
      setDetailPosTab('__all__');
      setCustomNoteText('');
      if (typeof seed !== 'string') {
        setDetailWord(seed);
      } else {
        setDetailWord({ word: clean });
      }
      setDetailLoading(true);
      try {
        const data = await apiGet<VocabEntry>(`/api/dictionary/word/${encodeURIComponent(clean)}`);
        setDetailWord(data);
        recordLookupHistory(data);
        if (data.senses && data.senses.length > 0) {
          setDetailPosTab(data.senses[0].pos || '__all__');
        }
      } catch {
        try {
          const fb = await apiGet<VocabEntry>(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
          setDetailWord((prev) => {
            const merged = { ...(prev || {}), ...fb };
            recordLookupHistory(merged);
            return merged;
          });
        } catch (err) {
          setDetailError(err instanceof Error ? err.message : 'Không thể tải chi tiết từ vựng.');
        }
      } finally {
        setDetailLoading(false);
      }
    },
    [recordLookupHistory]
  );

  useEffect(() => {
    if (!detailWord) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDetailWord(null);
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [detailWord]);

  // SRS Due Loader
  const loadDueCards = useCallback(async () => {
    try {
      const params = new URLSearchParams({ limit: '40' });
      if (selectedDeckId) params.set('deck_id', String(selectedDeckId));
      if (includeAllSrs) params.set('include_all', 'true');
      const res = await apiGet<{ cards?: SrsCard[] }>(`/api/srs/due?${params.toString()}`);
      setDueCards(Array.isArray(res?.cards) ? res.cards : []);
      setCardIdx(0);
      setFlipped(false);
      setLearnInput('');
      setLearnFeedback('idle');
      setTestAnswers({});
      setTestSubmitted(false);
    } catch {
      setDueCards([]);
    }
  }, [includeAllSrs, selectedDeckId]);

  useEffect(() => {
    if (tab === 'srs') void loadDueCards();
  }, [tab, loadDueCards]);

  // Keyboard navigation for Quizlet Flashcards (Space = flip, Left/Right = prev/next)
  useEffect(() => {
    if (tab !== 'srs' || studyMode !== 'flashcards' || dueCards.length === 0) return;
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (e.code === 'Space') {
        e.preventDefault();
        setFlipped((f) => !f);
      } else if (e.key === 'ArrowRight') {
        setCardIdx((i) => Math.min(dueCards.length - 1, i + 1));
        setFlipped(false);
      } else if (e.key === 'ArrowLeft') {
        setCardIdx((i) => Math.max(0, i - 1));
        setFlipped(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [dueCards.length, studyMode, tab]);

  // Grammar Loader
  const loadGrammar = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (grammarCefr) params.set('cefr', grammarCefr);
      if (grammarQ.trim()) params.set('q', grammarQ.trim());
      const qs = params.toString();
      const res = await apiGet<{ modules?: GrammarModule[] }>(
        `/api/grammar${qs ? `?${qs}` : ''}`
      );
      const list = Array.isArray(res?.modules) ? res.modules : [];
      setGrammarModules(list);
      if (list.length && !list.some((m) => m.id === selectedModId)) {
        setSelectedModId(list[0].id);
        setGrammarAnswers({});
        setGrammarResult('');
      }
    } catch {
      setGrammarModules([]);
    }
  }, [grammarCefr, grammarQ, selectedModId]);

  const loadLearningHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const [notesRes, cardsRes, gramRes] = await Promise.all([
        apiGet<{ notes?: NoteItem[] }>('/api/notes').catch(() => ({ notes: [] })),
        apiGet<{ cards?: SrsCard[] }>('/api/srs/cards?limit=60').catch(() => ({ cards: [] })),
        apiGet<{ modules?: GrammarModule[] }>('/api/grammar').catch(() => ({ modules: [] })),
      ]);
      setNotesList(Array.isArray(notesRes?.notes) ? notesRes.notes : []);
      setSrsAllCards(Array.isArray(cardsRes?.cards) ? cardsRes.cards : []);
      if (Array.isArray(gramRes?.modules) && gramRes.modules.length > 0) {
        setGrammarModules(gramRes.modules);
      }
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (tab === 'grammar') void loadGrammar();
    if (tab === 'history') void loadLearningHistory();
  }, [tab, loadGrammar, loadLearningHistory]);

  const addWordToSrs = async (word: string, vocabId?: number) => {
    try {
      await apiPost('/api/srs/add', {
        word,
        vocab_id: vocabId || undefined,
        deck_id: selectedDeckId || decks[0]?.id || undefined,
      });
      setAddedWords((prev) => ({ ...prev, [word.toLowerCase()]: true }));
      setDetailWord((prev) =>
        prev && prev.word.toLowerCase() === word.toLowerCase() ? { ...prev, in_srs: 1 } : prev
      );
      zopaBus.emitEvent('discovering', { word });
      void loadStatsAndDecks();
    } catch {
      // ignore
    }
  };

  const saveWordToNotebook = async (entry: VocabEntry, noteOverride?: string) => {
    const senses = entry.senses || [];
    const summaryLines =
      senses.length > 0
        ? senses.map(
            (s) =>
              `[${s.pos}] ${s.ipa_uk || s.ipa_us || ''} — ${s.meaning_vi || s.meaning_en || ''}${
                s.example ? ` (VD: ${s.example})` : ''
              }`
          )
        : [`${entry.ipa_uk || entry.ipa_us || ''} — ${entry.meaning_vi || entry.definition_en || ''}`];
    const finalContent = noteOverride?.trim()
      ? `${noteOverride.trim()}\n\n${summaryLines.join('\n')}`
      : summaryLines.join('\n');
    try {
      await apiPost('/api/notes', {
        word_or_title: entry.word,
        content: finalContent,
        tags: [entry.cefr, entry.pos].filter(Boolean).join(','),
      });
      setNotedWords((prev) => ({ ...prev, [entry.word.toLowerCase()]: true }));
      setNoteFeedback(`Đã lưu "${entry.word}" vào Sổ tay cá nhân.`);
      if (noteOverride?.trim()) setCustomNoteText('');
    } catch (err) {
      setNoteFeedback(err instanceof Error ? err.message : 'Không thể lưu vào Sổ tay.');
    }
  };

  const scanImageOrText = async (file?: Blob, filename = 'scan.jpg', extractedText = '') => {
    setOcrLoading(true);
    setOcrNotice('');
    try {
      const fd = new FormData();
      if (file) fd.append('file', file, filename);
      if (extractedText.trim()) fd.append('extracted_text', extractedText.trim());
      const res = await apiPost<{
        matched_vocab?: VocabEntry[];
        extracted_text?: string;
        notice_vi?: string;
      }>('/api/ocr/scan', fd);
      setOcrMatches(Array.isArray(res?.matched_vocab) ? res.matched_vocab : []);
      if (res?.extracted_text) setOcrText(res.extracted_text);
      setOcrNotice(
        res?.notice_vi || `Tìm thấy ${(res?.matched_vocab || []).length} từ vựng khớp DB.`
      );
    } catch (err) {
      setOcrNotice(err instanceof Error ? err.message : 'Lỗi quét OCR.');
    } finally {
      setOcrLoading(false);
    }
  };

  const activeCard = dueCards[cardIdx];
  const activeGrammar = grammarModules.find((m) => m.id === selectedModId) || grammarModules[0];

  // Build Quick Test MCQ questions from real SRS deck cards (fallback pool from dictItems if <4)
  const quickTestQuestions = useMemo(() => {
    const pool: VocabEntry[] = [...dueCards];
    dictItems.forEach((d) => {
      if (!pool.some((p) => p.word.toLowerCase() === d.word.toLowerCase())) {
        pool.push(d);
      }
    });
    if (dueCards.length === 0 || pool.length < 2) return [];
    return dueCards.slice(0, 10).map((card, idx) => {
      const correct = card.meaning_vi || card.definition_en || card.word;
      const distractors: string[] = [];
      for (let offset = 1; offset < pool.length && distractors.length < 3; offset++) {
        const cand = pool[(idx + offset) % pool.length];
        const label = cand.meaning_vi || cand.definition_en || cand.word;
        if (label && label !== correct && !distractors.includes(label)) {
          distractors.push(label);
        }
      }
      const options = [correct, ...distractors];
      const shift = idx % options.length;
      const rotated = [...options.slice(shift), ...options.slice(0, shift)];
      return { card, correct, options: rotated };
    });
  }, [dictItems, dueCards]);

  const handleLearnSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCard) return;
    const ok =
      learnInput.trim().toLowerCase() === activeCard.word.trim().toLowerCase();
    setLearnFeedback(ok ? 'correct' : 'wrong');
    await apiPost('/api/srs/review', {
      card_id: activeCard.id,
      quality: ok ? 4 : 1,
    }).catch(() => {});
  };

  return (
    <div className="space-y-6">
      {/* Header & Stats under Soft Aurora Glass */}
      <section className="aurora-glass space-y-4 rounded-2xl p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              Từ Điển {vocabTotal.toLocaleString('vi-VN')}+, Flashcards SRS, OCR &amp; 60 Ngữ Pháp CEFR
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Tra cứu thông minh nhóm theo mục từ, nhãn kiểm chứng trung thực (Đã duyệt thủ công / Tự động
              xác thực / Chưa kiểm duyệt), thẻ 3D SRS, quét ảnh OCR, 60 chuyên đề Ngữ pháp và Lịch sử học tập.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 font-mono text-xs">
            <span className="zopa-pill">Thẻ SRS: {srsStats.total}</span>
            <span className="zopa-pill text-amber-600 dark:text-amber-300">
              Đến hạn: {srsStats.due}
            </span>
            <span className="zopa-pill text-emerald-600 dark:text-emerald-300">
              Thành thạo: {srsStats.mastered}
            </span>
          </div>
        </div>

        <div className="border-t border-slate-200/80 pt-3 dark:border-slate-800">
          <div
            role="tablist"
            aria-label="Chế độ học Từ vựng và Ngữ pháp"
            className="inline-flex flex-wrap gap-1.5 rounded-2xl border border-white/60 bg-white/55 p-1.5 backdrop-blur-md dark:border-slate-700/60 dark:bg-slate-900/55"
          >
            {(
              [
                { id: 'dict', label: 'Từ điển 261k+', icon: Search },
                { id: 'srs', label: `Ôn tập SRS (${srsStats.due})`, icon: Layers },
                { id: 'ocr', label: 'Quét từ OCR', icon: Camera },
                { id: 'grammar', label: 'Ngữ pháp CEFR (60 bài)', icon: BookOpen },
                { id: 'history', label: 'Lịch sử học tập', icon: History },
              ] as const
            ).map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setTab(t.id)}
                  className={`relative inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                    active
                      ? 'text-white'
                      : 'text-slate-700 hover:text-indigo-700 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {active && (
                    <LiquidTabPill
                      layoutId="vocab-mode-liquid-pill"
                      reducedMotion={effectiveReducedMotion}
                      className="pointer-events-none absolute inset-0 rounded-xl border border-white/40 bg-gradient-to-r from-indigo-600 to-sky-600 shadow-[inset_0_1px_0_rgba(255,255,255,0.4),0_6px_16px_rgba(79,70,229,0.28)]"
                    />
                  )}
                  <Icon className="relative z-10 h-3.5 w-3.5" />
                  <span className="relative z-10">{t.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* TAB 1: DICTIONARY 261K+ (Grouped Headwords + Clickable Cards -> Word Detail Drawer) */}
      {tab === 'dict' && (
        <section className="space-y-4">
          <div className="zopa-card flex flex-wrap items-center gap-3 p-4">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={dictQuery}
                onChange={(e) => {
                  setDictQuery(e.target.value);
                  setDictPage(1);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    setDictPage(1);
                    void runDictSearch(1);
                  }
                }}
                placeholder="Tìm từ tiếng Anh hoặc nghĩa tiếng Việt..."
                className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            <select
              value={dictPos}
              onChange={(e) => {
                setDictPos(e.target.value);
                setDictPage(1);
              }}
              aria-label="Lọc từ loại"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Mọi từ loại</option>
              <option value="noun">Danh từ (noun)</option>
              <option value="verb">Động từ (verb)</option>
              <option value="adjective">Tính từ (adjective)</option>
              <option value="adverb">Trạng từ (adverb)</option>
              <option value="determiner">Hạn định từ (determiner)</option>
              <option value="preposition">Giới từ (preposition)</option>
              <option value="conjunction">Liên từ (conjunction)</option>
              <option value="pronoun">Đại từ (pronoun)</option>
            </select>
            <select
              value={dictCefr}
              onChange={(e) => {
                setDictCefr(e.target.value);
                setDictPage(1);
              }}
              aria-label="Lọc CEFR"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Mọi CEFR</option>
              {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <select
              value={dictTag}
              onChange={(e) => {
                setDictTag(e.target.value);
                setDictPage(1);
              }}
              aria-label="Lọc nguồn từ vựng"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Mọi nguồn</option>
              <option value="oxford">Oxford 3000/5000</option>
              <option value="ielts">IELTS</option>
              <option value="toeic">TOEIC</option>
              <option value="aptis">Aptis</option>
              <option value="k12">K12</option>
            </select>
            <button
              type="button"
              onClick={() => {
                setDictPage(1);
                void runDictSearch(1);
              }}
              className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
            >
              Tìm kiếm
            </button>

            <div className="flex w-full flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 pt-3 dark:border-slate-800">
              <div
                role="tablist"
                aria-label="Lọc trạng thái kiểm chứng và ôn tập"
                className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-800/75"
              >
                {(
                  [
                    { id: 'all', label: 'Tất cả' },
                    { id: 'needs_review', label: 'Cần ôn' },
                    { id: 'verified', label: 'Đã duyệt' },
                  ] as const
                ).map((f) => {
                  const active = dictReviewFilter === f.id;
                  return (
                    <button
                      key={f.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => {
                        setDictReviewFilter(f.id);
                        setDictPage(1);
                      }}
                      className={`relative rounded-xl px-3.5 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                        active
                          ? 'text-white'
                          : 'text-slate-700 hover:text-indigo-700 dark:text-slate-300 dark:hover:text-white'
                      }`}
                    >
                      {active && (
                        <LiquidTabPill
                          layoutId="vocab-filter-liquid-pill"
                          reducedMotion={effectiveReducedMotion}
                          className="pointer-events-none absolute inset-0 rounded-xl border border-white/40 bg-gradient-to-r from-indigo-600 to-violet-600 shadow-sm"
                        />
                      )}
                      <span className="relative z-10">{f.label}</span>
                    </button>
                  );
                })}
              </div>
              <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                {dictReviewFilter === 'verified'
                  ? 'Đang lọc các mục từ đã duyệt thủ công'
                  : dictReviewFilter === 'needs_review'
                  ? 'Đang lọc từ trong SRS hoặc mục từ chưa kiểm duyệt'
                  : 'Hiển thị toàn bộ mục từ đã nhóm theo từ loại'}
              </span>
            </div>
          </div>

          {dictError ? (
            <div className="zopa-card flex flex-wrap items-center justify-between gap-3 border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              <span className="flex items-center gap-2 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {dictError}
              </span>
              <button
                type="button"
                onClick={() => void runDictSearch()}
                className={`inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Thử lại
              </button>
            </div>
          ) : dictLoading ? (
            <div className="zopa-card flex items-center justify-center gap-2 p-8 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang tra cứu kho từ vựng đã nhóm nghĩa...</span>
            </div>
          ) : visibleDictItems.length === 0 ? (
            <div className="zopa-card p-8 text-center text-sm text-slate-500">
              Không tìm thấy mục từ phù hợp. Hãy thử từ khóa hoặc bộ lọc khác.
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between px-1 text-xs text-slate-500 dark:text-slate-400">
                <span>
                  Hiển thị <strong>{visibleDictItems.length}</strong> /{' '}
                  <strong>{dictTotal.toLocaleString('vi-VN')}</strong> mục từ (nhấn vào thẻ từ để xem
                  đầy đủ nghĩa theo từ loại, ví dụ &amp; collocations)
                </span>
                <span className="font-mono">Trang {dictPage}</span>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {visibleDictItems.map((item, idx) => {
                  const badge = tierBadge(item.verification_tier, item.review_badge);
                  const inSrs = Boolean(item.in_srs) || addedWords[item.word.toLowerCase()];
                  const posLabel =
                    item.pos_list && item.pos_list.length > 0
                      ? item.pos_list.join(', ')
                      : item.pos || '';
                  return (
                    <div
                      key={`${item.word_lower || item.word}_${idx}`}
                      className={`zopa-card flex flex-col justify-between gap-3 p-4 transition-all hover:border-indigo-400 hover:shadow-md dark:hover:border-indigo-500 ${
                        reducedMotion ? '' : 'hover:-translate-y-0.5'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => void openWordDetail(item)}
                        className={`group flex-1 space-y-2 rounded-xl text-left ${FOCUS_RING}`}
                        aria-label={`Xem chi tiết từ ${item.word}`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-lg font-extrabold text-slate-900 group-hover:text-indigo-600 dark:text-white dark:group-hover:text-indigo-300">
                                {item.word}
                              </span>
                              {item.sense_count && item.sense_count > 1 && (
                                <span className="rounded-md bg-indigo-500/10 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:text-indigo-300">
                                  {item.sense_count} nghĩa
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 font-mono text-xs text-indigo-600 dark:text-indigo-400">
                              {item.ipa_uk || item.ipa_us || ''}{' '}
                              {posLabel ? `· ${posLabel}` : ''}
                            </div>
                          </div>
                          <div className="flex shrink-0 flex-col items-end gap-1">
                            {item.cefr && (
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-bold dark:bg-slate-800">
                                {item.cefr}
                              </span>
                            )}
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${badge.cls}`}
                            >
                              {badge.label}
                            </span>
                          </div>
                        </div>
                        <div className="line-clamp-2 text-sm font-semibold text-emerald-700 dark:text-emerald-300">
                          {item.meaning_vi || 'Chưa có nghĩa tiếng Việt'}
                        </div>
                        {(item.meaning_en || item.definition_en) && (
                          <div className="line-clamp-2 text-xs text-slate-500 dark:text-slate-400">
                            {item.meaning_en || item.definition_en}
                          </div>
                        )}
                      </button>

                      <div className="flex items-center justify-between gap-2 border-t border-slate-200 pt-2.5 dark:border-slate-800">
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playWord(item.word, accent, 1.0)}
                            className={`inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-bold hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-3.5 w-3.5 text-indigo-500" />
                            {accent}
                          </button>
                          <button
                            type="button"
                            onClick={() => void openWordDetail(item)}
                            className={`rounded-lg px-2 py-1 text-xs font-bold text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-950/50 ${FOCUS_RING}`}
                          >
                            Chi tiết →
                          </button>
                        </div>
                        <button
                          type="button"
                          disabled={inSrs}
                          onClick={() => void addWordToSrs(item.word, item.id)}
                          className={`inline-flex items-center gap-1 rounded-lg px-3 py-1 text-xs font-bold ${FOCUS_RING} ${
                            inSrs
                              ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300'
                              : 'bg-indigo-600 text-white hover:bg-indigo-700'
                          }`}
                        >
                          {inSrs ? (
                            <CheckCircle2 className="h-3.5 w-3.5" />
                          ) : (
                            <Plus className="h-3.5 w-3.5" />
                          )}
                          {inSrs ? 'Đã lưu SRS' : '+ SRS'}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Pagination */}
              {dictTotal > DICT_PAGE_SIZE && (
                <div className="flex items-center justify-between pt-2">
                  <button
                    type="button"
                    disabled={dictPage <= 1}
                    onClick={() => setDictPage((p) => Math.max(1, p - 1))}
                    className={`inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900 ${FOCUS_RING}`}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Trang trước
                  </button>
                  <span className="font-mono text-xs text-slate-500">
                    Trang {dictPage} / {Math.max(1, Math.ceil(dictTotal / DICT_PAGE_SIZE))}
                  </span>
                  <button
                    type="button"
                    disabled={dictPage * DICT_PAGE_SIZE >= dictTotal}
                    onClick={() => setDictPage((p) => p + 1)}
                    className={`inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900 ${FOCUS_RING}`}
                  >
                    Trang sau
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {/* TAB 2: QUIZLET-INSPIRED FLASHCARDS + LEARN + QUICK TEST + SM-2 SRS */}
      {tab === 'srs' && (
        <section className="space-y-4">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={selectedDeckId}
                onChange={(e) => setSelectedDeckId(Number(e.target.value))}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
              >
                <option value={0}>Tất cả bộ thẻ</option>
                {decks.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.due_count || 0}/{d.card_count || 0})
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => setIncludeAllSrs((v) => !v)}
                className={`rounded-xl px-3 py-2 text-xs font-bold ${FOCUS_RING} ${
                  includeAllSrs
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {includeAllSrs ? 'Đang ôn tất cả thẻ' : 'Chỉ thẻ đến hạn'}
              </button>
            </div>

            {/* Quizlet Mode Selector */}
            <div className="inline-flex rounded-2xl border border-white/60 bg-slate-100/85 p-1 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-800/80">
              {(
                [
                  { id: 'flashcards', label: 'Flashcards', icon: RotateCw },
                  { id: 'learn', label: 'Learn', icon: Zap },
                  { id: 'quick_test', label: 'Quick Test', icon: ClipboardCheck },
                ] as const
              ).map((m) => {
                const Icon = m.icon;
                const active = studyMode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      setStudyMode(m.id);
                      setLearnFeedback('idle');
                      setTestSubmitted(false);
                    }}
                    className={`relative inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-indigo-700 dark:text-white'
                        : 'text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="vocab-srs-mode-liquid-pill"
                        reducedMotion={effectiveReducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-white shadow-sm dark:bg-indigo-600"
                      />
                    )}
                    <Icon className="relative z-10 h-3.5 w-3.5" />
                    <span className="relative z-10">{m.label}</span>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2">
              <input
                type="text"
                value={newDeckName}
                onChange={(e) => setNewDeckName(e.target.value)}
                placeholder="Tên bộ thẻ mới..."
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!newDeckName.trim()) return;
                  try {
                    await apiPost('/api/srs/decks', {
                      name: newDeckName.trim(),
                      description: 'Bộ thẻ tự tạo',
                    });
                    setNewDeckName('');
                    void loadStatsAndDecks();
                  } catch {
                    // ignore duplicate
                  }
                }}
                className={`inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white dark:bg-indigo-600 ${FOCUS_RING}`}
              >
                <FolderPlus className="h-3.5 w-3.5" />
                Tạo bộ thẻ
              </button>
            </div>
          </div>

          {dueCards.length === 0 ? (
            <div className="zopa-card space-y-3 p-8 text-center">
              <div className="text-lg font-extrabold">Không còn thẻ SRS đến hạn</div>
              <p className="text-xs text-slate-500">
                Thêm từ từ Từ điển 261k+ hoặc chuyển "Chỉ thẻ đến hạn" sang "Đang ôn tất cả thẻ".
              </p>
            </div>
          ) : studyMode === 'flashcards' && activeCard ? (
            <div className="zopa-card mx-auto max-w-2xl space-y-5 p-6 text-center">
              <div className="flex items-center justify-between font-mono text-xs text-slate-500">
                <span>
                  Thẻ {cardIdx + 1}/{dueCards.length} · {activeCard.status}
                </span>
                <span>Interval: {activeCard.interval} ngày · Space để lật</span>
              </div>

              {/* Quizlet 3D-flip Flashcard (M-033, respecting reduced-motion) */}
              <div style={{ perspective: reducedMotion ? undefined : '1000px' }}>
                <button
                  type="button"
                  onClick={() => setFlipped((f) => !f)}
                  aria-pressed={flipped}
                  style={
                    reducedMotion
                      ? undefined
                      : {
                          transformStyle: 'preserve-3d',
                          transition: 'transform 0.45s cubic-bezier(0.22, 1, 0.36, 1)',
                          transform: flipped ? 'rotateY(180deg)' : 'rotateY(0deg)',
                        }
                  }
                  className={`relative min-h-[240px] w-full rounded-2xl border border-slate-200 bg-slate-50 text-center hover:border-indigo-500 dark:border-slate-700 dark:bg-slate-800/70 ${FOCUS_RING}`}
                >
                  {reducedMotion ? (
                    <div className="flex min-h-[240px] flex-col items-center justify-center gap-3 p-6">
                      {!flipped ? (
                        <>
                          <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                            {activeCard.word}
                          </div>
                          <div className="font-mono text-sm text-indigo-600 dark:text-indigo-400">
                            {activeCard.ipa_uk || activeCard.ipa_us}
                          </div>
                          <div className="mt-2 inline-flex items-center gap-1 text-xs text-slate-400">
                            <RotateCw className="h-3.5 w-3.5" />
                            Bấm vào thẻ (hoặc Space) để lật xem nghĩa
                          </div>
                        </>
                      ) : (
                        <>
                          <div className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-300">
                            {activeCard.meaning_vi || 'Chưa có nghĩa Việt'}
                          </div>
                          {activeCard.definition_en && (
                            <div className="text-sm text-slate-600 dark:text-slate-300">
                              {activeCard.definition_en}
                            </div>
                          )}
                          {activeCard.example_en && (
                            <div className="text-xs italic text-slate-500">"{activeCard.example_en}"</div>
                          )}
                        </>
                      )}
                    </div>
                  ) : (
                    <>
                      <div
                        style={{ backfaceVisibility: 'hidden' }}
                        className="flex min-h-[240px] w-full flex-col items-center justify-center gap-3 p-6"
                      >
                        <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                          {activeCard.word}
                        </div>
                        <div className="font-mono text-sm text-indigo-600 dark:text-indigo-400">
                          {activeCard.ipa_uk || activeCard.ipa_us}
                        </div>
                        <div className="mt-2 inline-flex items-center gap-1 text-xs text-slate-400">
                          <RotateCw className="h-3.5 w-3.5" />
                          Bấm vào thẻ (hoặc Space) để lật xem nghĩa
                        </div>
                      </div>
                      <div
                        style={{
                          backfaceVisibility: 'hidden',
                          transform: 'rotateY(180deg)',
                        }}
                        className="absolute inset-0 flex min-h-[240px] w-full flex-col items-center justify-center gap-3 rounded-2xl bg-white p-6 dark:bg-slate-900"
                      >
                        <div className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-300">
                          {activeCard.meaning_vi || 'Chưa có nghĩa Việt'}
                        </div>
                        {activeCard.definition_en && (
                          <div className="text-sm text-slate-600 dark:text-slate-300">
                            {activeCard.definition_en}
                          </div>
                        )}
                        {activeCard.example_en && (
                          <div className="text-xs italic text-slate-500">"{activeCard.example_en}"</div>
                        )}
                      </div>
                    </>
                  )}
                </button>
              </div>

              <div className="flex items-center justify-center gap-3">
                <button
                  type="button"
                  disabled={cardIdx === 0}
                  onClick={() => {
                    setCardIdx((i) => Math.max(0, i - 1));
                    setFlipped(false);
                  }}
                  className={`rounded-xl bg-slate-100 px-3 py-2 text-xs font-bold disabled:opacity-40 dark:bg-slate-800 ${FOCUS_RING}`}
                >
                  ← Trước
                </button>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(activeCard.word, accent, 1.0)}
                  className={`inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 px-4 py-2 text-xs font-bold text-indigo-600 dark:text-indigo-300 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-4 w-4" />
                  Nghe phát âm ({accent})
                </button>
                <button
                  type="button"
                  disabled={cardIdx >= dueCards.length - 1}
                  onClick={() => {
                    setCardIdx((i) => Math.min(dueCards.length - 1, i + 1));
                    setFlipped(false);
                  }}
                  className={`rounded-xl bg-slate-100 px-3 py-2 text-xs font-bold disabled:opacity-40 dark:bg-slate-800 ${FOCUS_RING}`}
                >
                  Sau →
                </button>
              </div>

              <div className="grid grid-cols-4 gap-2 pt-2">
                {[
                  { q: 1, label: 'Quên (1d)', cls: 'bg-rose-500/15 text-rose-700 dark:text-rose-300' },
                  { q: 3, label: 'Khó', cls: 'bg-amber-500/15 text-amber-700 dark:text-amber-300' },
                  { q: 4, label: 'Nhớ tốt', cls: 'bg-sky-500/15 text-sky-700 dark:text-sky-300' },
                  { q: 5, label: 'Rất dễ', cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300' },
                ].map((btn) => (
                  <button
                    key={btn.q}
                    type="button"
                    onClick={async () => {
                      await apiPost('/api/srs/review', {
                        card_id: activeCard.id,
                        quality: btn.q,
                      }).catch(() => {});
                      if (cardIdx + 1 < dueCards.length) {
                        setCardIdx((i) => i + 1);
                        setFlipped(false);
                      } else {
                        void loadDueCards();
                        void loadStatsAndDecks();
                      }
                    }}
                    className={`rounded-xl py-2.5 text-xs font-extrabold ${btn.cls} ${FOCUS_RING}`}
                  >
                    {btn.label}
                  </button>
                ))}
              </div>
            </div>
          ) : studyMode === 'learn' && activeCard ? (
            <div className="zopa-card mx-auto max-w-2xl space-y-5 p-6">
              <div className="flex items-center justify-between font-mono text-xs text-slate-500">
                <span>
                  Chế độ Learn · Thẻ {cardIdx + 1}/{dueCards.length}
                </span>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(activeCard.word, accent, 0.85)}
                  className={`inline-flex items-center gap-1 rounded-full bg-indigo-50 px-3 py-1 font-bold text-indigo-600 dark:bg-indigo-950 dark:text-indigo-300 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-3.5 w-3.5" />
                  Nghe gợi ý
                </button>
              </div>

              <div className="rounded-2xl bg-slate-50 p-5 dark:bg-slate-800/60">
                <div className="text-xs font-bold uppercase text-slate-400">
                  Nhập từ tiếng Anh tương ứng với nghĩa:
                </div>
                <div className="mt-2 text-xl font-extrabold text-emerald-700 dark:text-emerald-300">
                  {activeCard.meaning_vi || activeCard.definition_en || activeCard.word}
                </div>
                {activeCard.definition_en && activeCard.meaning_vi && (
                  <div className="mt-1 text-xs text-slate-500">{activeCard.definition_en}</div>
                )}
              </div>

              <form onSubmit={handleLearnSubmit} className="flex gap-2">
                <input
                  type="text"
                  value={learnInput}
                  onChange={(e) => setLearnInput(e.target.value)}
                  placeholder="Gõ từ tiếng Anh chính xác..."
                  className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="submit"
                  className={`rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                >
                  Kiểm tra
                </button>
              </form>

              {learnFeedback !== 'idle' && (
                <div
                  className={`flex flex-wrap items-center justify-between gap-2 rounded-xl p-3 text-xs font-bold ${
                    learnFeedback === 'correct'
                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                      : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                  }`}
                >
                  <span>
                    {learnFeedback === 'correct'
                      ? `✓ Chính xác! "${activeCard.word}" ${activeCard.ipa_uk || ''}`
                      : `✗ Đáp án đúng là "${activeCard.word}"`}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setLearnInput('');
                      setLearnFeedback('idle');
                      setCardIdx((i) => (i + 1 < dueCards.length ? i + 1 : 0));
                    }}
                    className={`rounded-lg bg-slate-900 px-3 py-1.5 text-white dark:bg-indigo-600 ${FOCUS_RING}`}
                  >
                    Thẻ tiếp theo →
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="zopa-card mx-auto max-w-3xl space-y-4 p-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-extrabold">Quick Test (Kiểm tra nhanh từ bộ thẻ)</h2>
                  <p className="text-xs text-slate-500">
                    {quickTestQuestions.length} câu hỏi trắc nghiệm tạo trực tiếp từ thẻ SRS của bạn.
                  </p>
                </div>
                {quickTestQuestions.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setTestSubmitted(true)}
                    className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white ${FOCUS_RING}`}
                  >
                    Nộp bài Test
                  </button>
                )}
              </div>

              {testSubmitted && quickTestQuestions.length > 0 && (
                <div className="rounded-xl bg-indigo-500/10 p-3 text-xs font-extrabold text-indigo-700 dark:text-indigo-300">
                  Kết quả:{' '}
                  {
                    quickTestQuestions.filter((q, idx) => testAnswers[idx] === q.correct).length
                  }{' '}
                  / {quickTestQuestions.length} câu đúng
                </div>
              )}

              {quickTestQuestions.length === 0 ? (
                <p className="text-sm text-slate-500">
                  Cần ít nhất 2 từ trong bộ thẻ hoặc kết quả tra từ để tạo đề Quick Test.
                </p>
              ) : (
                <div className="space-y-3">
                  {quickTestQuestions.map((q, qi) => (
                    <div
                      key={`${q.card.id}_${qi}`}
                      className="space-y-2 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/60"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-extrabold">
                          {qi + 1}. Nghĩa của từ "{q.card.word}" là gì?
                        </span>
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playWord(q.card.word, accent, 1.0)}
                          className={`rounded-lg bg-white p-1.5 text-indigo-600 dark:bg-slate-900 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {q.options.map((opt) => {
                          const picked = testAnswers[qi] === opt;
                          const isRight = opt === q.correct;
                          return (
                            <button
                              key={opt}
                              type="button"
                              onClick={() =>
                                setTestAnswers((prev) => ({ ...prev, [qi]: opt }))
                              }
                              className={`rounded-xl border p-2.5 text-left text-xs font-semibold ${FOCUS_RING} ${
                                testSubmitted
                                  ? isRight
                                    ? 'border-emerald-500 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                                    : picked
                                    ? 'border-rose-500 bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:text-rose-200'
                                    : 'border-slate-200 dark:border-slate-700'
                                  : picked
                                  ? 'border-indigo-600 bg-indigo-500/10'
                                  : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                              }`}
                            >
                              {opt}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* TAB 3: OCR SCANNER */}
      {tab === 'ocr' && (
        <section className="zopa-card space-y-4 p-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/70">
              <div className="flex items-center justify-between text-xs font-bold">
                <span>Chụp từ Camera</span>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const s = await navigator.mediaDevices.getUserMedia({
                        video: { facingMode: 'environment' },
                      });
                      streamRef.current = s;
                      if (videoRef.current) videoRef.current.srcObject = s;
                      setCamActive(true);
                    } catch (err) {
                      setOcrNotice(err instanceof Error ? err.message : 'Không mở được camera');
                    }
                  }}
                  className={`text-indigo-600 hover:underline dark:text-indigo-400 ${FOCUS_RING}`}
                >
                  {camActive ? 'Camera đang bật' : 'Bật Camera'}
                </button>
              </div>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="aspect-video w-full rounded-xl bg-slate-900 object-cover"
              />
              <button
                type="button"
                disabled={!camActive || ocrLoading}
                onClick={() => {
                  const v = videoRef.current;
                  if (!v || !v.videoWidth) return;
                  const c = document.createElement('canvas');
                  c.width = v.videoWidth;
                  c.height = v.videoHeight;
                  c.getContext('2d')?.drawImage(v, 0, 0);
                  c.toBlob(
                    (blob) => {
                      if (blob) void scanImageOrText(blob, 'camera_snap.jpg');
                    },
                    'image/jpeg',
                    0.9
                  );
                }}
                className={`w-full rounded-xl bg-indigo-600 py-2 text-xs font-bold text-white disabled:opacity-50 ${FOCUS_RING}`}
              >
                Chụp &amp; Quét OCR
              </button>
            </div>

            <div className="flex flex-col justify-between space-y-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/70">
              <div className="space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-bold">
                  <Upload className="h-3.5 w-3.5" />
                  Tải ảnh trang sách hoặc dán đoạn văn tiếng Anh
                </div>
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void scanImageOrText(f, f.name);
                  }}
                  className="w-full text-xs"
                />
                <textarea
                  rows={4}
                  value={ocrText}
                  onChange={(e) => setOcrText(e.target.value)}
                  placeholder="Hoặc dán văn bản tiếng Anh cần tách từ vựng..."
                  className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <button
                type="button"
                disabled={ocrLoading || !ocrText.trim()}
                onClick={() => void scanImageOrText(undefined, 'text_extract.txt', ocrText)}
                className={`w-full rounded-xl bg-emerald-600 py-2 text-xs font-bold text-white disabled:opacity-50 ${FOCUS_RING}`}
              >
                <Sparkles className="mr-1 inline h-3.5 w-3.5" />
                {ocrLoading ? 'Đang tách từ...' : 'Tách từ & Đối chiếu 261k+ từ'}
              </button>
            </div>
          </div>

          {ocrNotice && (
            <div className="rounded-xl bg-indigo-500/10 p-3 text-xs font-semibold text-indigo-700 dark:text-indigo-300">
              {ocrNotice}
            </div>
          )}

          {ocrMatches.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {ocrMatches.map((m, i) => (
                <div
                  key={`${m.word}_${i}`}
                  className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1.5 text-xs dark:bg-slate-800"
                >
                  <button
                    type="button"
                    onClick={() => void openWordDetail(m)}
                    className={`font-bold hover:text-indigo-600 ${FOCUS_RING}`}
                  >
                    {m.word}
                  </button>
                  <button
                    type="button"
                    onClick={() => void zopaAudio.playWord(m.word, accent, 1.0)}
                    aria-label={`Nghe ${m.word}`}
                    className={`rounded p-0.5 text-slate-500 hover:text-indigo-600 ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-3 w-3" />
                  </button>
                  {m.meaning_vi && (
                    <span className="text-emerald-600 dark:text-emerald-300">{m.meaning_vi}</span>
                  )}
                  <button
                    type="button"
                    onClick={() => void addWordToSrs(m.word)}
                    className="font-bold text-indigo-600 dark:text-indigo-400"
                  >
                    {addedWords[m.word.toLowerCase()] ? '✓' : '+SRS'}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* TAB 4: 60 GRAMMAR LESSONS */}
      {tab === 'grammar' && (
        <section className="space-y-4">
          <div className="zopa-card flex flex-wrap items-center gap-3 p-4">
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-white/60 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-800/75">
              {['', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => {
                const active = grammarCefr === lvl;
                return (
                  <button
                    key={lvl || 'all'}
                    type="button"
                    onClick={() => setGrammarCefr(lvl)}
                    className={`relative rounded-xl px-3 py-1 text-xs font-bold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'text-slate-600 hover:text-indigo-700 dark:text-slate-300'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="vocab-grammar-cefr-liquid-pill"
                        reducedMotion={effectiveReducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-indigo-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{lvl || 'Tất cả'}</span>
                  </button>
                );
              })}
            </div>
            <input
              type="text"
              value={grammarQ}
              onChange={(e) => setGrammarQ(e.target.value)}
              placeholder="Tìm chuyên đề ngữ pháp..."
              className="min-w-[200px] flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="zopa-scrollbar max-h-[640px] space-y-1.5 overflow-y-auto zopa-card p-3 lg:col-span-4">
              {grammarModules.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => {
                    setSelectedModId(m.id);
                    setGrammarAnswers({});
                    setGrammarResult('');
                  }}
                  className={`w-full rounded-xl border p-3 text-left transition-colors ${FOCUS_RING} ${
                    activeGrammar?.id === m.id
                      ? 'border-indigo-500 bg-indigo-500/10'
                      : 'border-transparent hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <span className="font-bold text-indigo-600 dark:text-indigo-400">
                      {m.cefr} #{m.order_num || m.id}
                    </span>
                    {Number(m.completed) === 1 && (
                      <span className="font-bold text-emerald-600">✓ {m.best_score || 100}%</span>
                    )}
                  </div>
                  <div className="mt-1 text-xs font-bold sm:text-sm">{m.title_vi}</div>
                  <div className="truncate text-[11px] text-slate-500">{m.title_en}</div>
                </button>
              ))}
            </div>

            <div className="zopa-card space-y-5 p-6 lg:col-span-8">
              {activeGrammar ? (
                <>
                  <div className="border-b border-slate-200 pb-4 dark:border-slate-800">
                    <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                      {activeGrammar.cefr} · {activeGrammar.title_en}
                    </span>
                    <h2 className="mt-1 text-xl font-extrabold">{activeGrammar.title_vi}</h2>
                    <p className="mt-1 text-xs text-slate-600 sm:text-sm dark:text-slate-300">
                      {activeGrammar.summary_vi}
                    </p>
                  </div>

                  <div className="whitespace-pre-wrap rounded-2xl border border-indigo-500/25 bg-indigo-500/10 p-4 font-mono text-sm font-bold">
                    Công thức: {activeGrammar.formula}
                  </div>

                  <div className="grid grid-cols-1 gap-4 text-xs sm:text-sm md:grid-cols-2">
                    <div className="space-y-1 rounded-xl bg-slate-50 p-4 dark:bg-slate-800/70">
                      <div className="font-bold text-emerald-600">Bản chất &amp; Cách dùng</div>
                      <p className="whitespace-pre-line">{activeGrammar.explanation_vi}</p>
                    </div>
                    <div className="space-y-1 rounded-xl border border-amber-500/25 bg-amber-500/10 p-4">
                      <div className="font-bold text-amber-600">Bẫy thường gặp</div>
                      <p className="whitespace-pre-line">{activeGrammar.traps_vi}</p>
                    </div>
                  </div>

                  {(activeGrammar.examples || []).length > 0 && (
                    <div className="space-y-2">
                      <div className="text-xs font-bold uppercase text-slate-500">Ví dụ chuẩn</div>
                      {(activeGrammar.examples || []).map((ex, i) => {
                        const en = typeof ex === 'string' ? ex : ex.en || ex.sentence || '';
                        const vi = typeof ex === 'string' ? '' : ex.vi || ex.meaning_vi || '';
                        return (
                          <div
                            key={i}
                            className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/70"
                          >
                            <div>
                              <div className="font-semibold">{en}</div>
                              {vi && <div className="mt-0.5 text-slate-500">{vi}</div>}
                            </div>
                            <button
                              type="button"
                              onClick={() => void zopaAudio.playTts(en, accent, 1.0)}
                              className={`shrink-0 rounded-lg bg-indigo-500/10 p-2 text-indigo-600 ${FOCUS_RING}`}
                            >
                              <Volume2 className="h-4 w-4" />
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {(activeGrammar.exercises || []).length > 0 && (
                    <div className="space-y-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                      <div className="flex items-center justify-between">
                        <h3 className="text-sm font-extrabold">
                          Kiểm tra nhanh ({activeGrammar.exercises?.length} câu)
                        </h3>
                        <button
                          type="button"
                          onClick={async () => {
                            const exs = activeGrammar.exercises || [];
                            let ok = 0;
                            exs.forEach((ex, i) => {
                              const opts = ex.options || [];
                              const ans = ex.answer ?? opts[ex.ans ?? 0] ?? '';
                              if (grammarAnswers[i] === ans) ok += 1;
                            });
                            const pct = Math.round((ok / Math.max(1, exs.length)) * 100);
                            setGrammarResult(`Đúng ${ok}/${exs.length} câu (${pct}%)`);
                            await apiPost(`/api/grammar/${activeGrammar.id}/complete`, {
                              score: pct,
                              minutes_spent: 5,
                            }).catch(() => {});
                            void loadGrammar();
                          }}
                          className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white ${FOCUS_RING}`}
                        >
                          Nộp bài &amp; Lưu điểm
                        </button>
                      </div>
                      {grammarResult && (
                        <div className="rounded-xl bg-emerald-500/15 p-3 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                          ✓ {grammarResult}
                        </div>
                      )}
                      {(activeGrammar.exercises || []).map((ex, qi) => (
                        <div
                          key={qi}
                          className="space-y-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/70"
                        >
                          <div className="font-bold">
                            {qi + 1}. {ex.q || ex.prompt}
                          </div>
                          <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                            {(ex.options || []).map((opt) => (
                              <button
                                key={opt}
                                type="button"
                                onClick={() =>
                                  setGrammarAnswers((prev) => ({ ...prev, [qi]: opt }))
                                }
                                className={`rounded-lg border p-2 text-left ${FOCUS_RING} ${
                                  grammarAnswers[qi] === opt
                                    ? 'border-indigo-600 bg-indigo-500/10 font-bold'
                                    : 'border-slate-200 dark:border-slate-700'
                                }`}
                              >
                                {opt}
                              </button>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-sm text-slate-500">Chọn chuyên đề ngữ pháp bên trái.</div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* TAB 5: LEARNING HISTORY (Recent Lookups, Personal Notes, SRS Progress, Completed Grammar) */}
      {tab === 'history' && (
        <section className="space-y-5">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Recently Looked-up Words */}
            <div className="aurora-glass space-y-3 rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                  Từ đã tra gần đây ({lookupHistory.length})
                </h2>
                {lookupHistory.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setLookupHistory([]);
                      try {
                        localStorage.removeItem(LOOKUP_HISTORY_KEY);
                      } catch {
                        // ignore
                      }
                    }}
                    className="text-xs font-bold text-slate-400 hover:text-rose-600"
                  >
                    Xóa lịch sử
                  </button>
                )}
              </div>
              {lookupHistory.length === 0 ? (
                <p className="text-xs text-slate-500">
                  Chưa có từ nào trong lịch sử tra cứu. Bấm vào bất kỳ thẻ từ nào trong Từ điển để xem chi tiết.
                </p>
              ) : (
                <div className="zopa-scrollbar max-h-72 space-y-2 overflow-y-auto pr-1">
                  {lookupHistory.map((item) => (
                    <div
                      key={item.word}
                      className="surface-paper flex items-center justify-between gap-2 rounded-xl p-3 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => void openWordDetail(item.word)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-extrabold text-slate-900 hover:text-indigo-600 dark:text-white">
                            {item.word}
                          </span>
                          {item.ipa && <span className="font-mono text-indigo-600 dark:text-indigo-400">{item.ipa}</span>}
                        </div>
                        {item.meaning_vi && (
                          <div className="truncate text-emerald-700 dark:text-emerald-300">{item.meaning_vi}</div>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => void zopaAudio.playWord(item.word, accent, 1.0)}
                        className={`rounded-lg bg-slate-100 p-1.5 text-indigo-600 dark:bg-slate-800 ${FOCUS_RING}`}
                        aria-label={`Nghe ${item.word}`}
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Personal Notes */}
            <div className="aurora-glass space-y-3 rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                  Ghi chú cá nhân ({notesList.length})
                </h2>
                <button
                  type="button"
                  onClick={() => void loadLearningHistory()}
                  className="text-xs font-bold text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  Làm mới
                </button>
              </div>
              {historyLoading ? (
                <div className="flex items-center gap-2 py-6 text-xs text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
                  <span>Đang tải lịch sử...</span>
                </div>
              ) : notesList.length === 0 ? (
                <p className="text-xs text-slate-500">
                  Chưa có ghi chú cá nhân. Mở chi tiết một từ vựng để lưu ghi chú vào Sổ tay.
                </p>
              ) : (
                <div className="zopa-scrollbar max-h-72 space-y-2 overflow-y-auto pr-1">
                  {notesList.map((n) => (
                    <div key={n.id} className="surface-paper flex items-start justify-between gap-2 rounded-xl p-3 text-xs">
                      <button
                        type="button"
                        onClick={() => void openWordDetail(n.word_or_title)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <div className="font-extrabold text-slate-900 hover:text-indigo-600 dark:text-white">
                          {n.word_or_title}
                        </div>
                        <div className="mt-0.5 line-clamp-2 whitespace-pre-line text-slate-600 dark:text-slate-300">
                          {n.content}
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await apiDelete(`/api/notes/${n.id}`).catch(() => {});
                          void loadLearningHistory();
                        }}
                        className="rounded-lg p-1.5 text-slate-400 hover:text-rose-600"
                        aria-label="Xóa ghi chú"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* SRS Cards History */}
            <div className="aurora-glass space-y-3 rounded-2xl p-5">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-cyan-600 dark:text-cyan-400">
                Tiến trình thẻ SRS ({srsAllCards.length})
              </h2>
              {srsAllCards.length === 0 ? (
                <p className="text-xs text-slate-500">Chưa có thẻ SRS nào được thêm.</p>
              ) : (
                <div className="zopa-scrollbar max-h-64 space-y-1.5 overflow-y-auto pr-1">
                  {srsAllCards.slice(0, 30).map((c) => (
                    <div key={c.id} className="surface-paper flex items-center justify-between gap-2 rounded-xl px-3 py-2 text-xs">
                      <button
                        type="button"
                        onClick={() => void openWordDetail(c.word)}
                        className="font-bold text-slate-900 hover:text-indigo-600 dark:text-white"
                      >
                        {c.word}
                      </button>
                      <div className="flex items-center gap-2 font-mono text-[10px]">
                        <span className="rounded bg-indigo-50 px-2 py-0.5 font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                          {c.status}
                        </span>
                        <span className="text-slate-500">{c.interval}d · {c.repetitions}x</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Completed Grammar CEFR Modules */}
            <div className="aurora-glass space-y-3 rounded-2xl p-5">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-violet-600 dark:text-violet-400">
                Chuyên đề Ngữ pháp đã hoàn thành
              </h2>
              {grammarModules.filter((m) => Number(m.completed) === 1).length === 0 ? (
                <p className="text-xs text-slate-500">
                  Chưa có bài Ngữ pháp nào hoàn thành. Hãy vào tab Ngữ pháp CEFR và nộp bài kiểm tra nhanh.
                </p>
              ) : (
                <div className="zopa-scrollbar max-h-64 space-y-1.5 overflow-y-auto pr-1">
                  {grammarModules
                    .filter((m) => Number(m.completed) === 1)
                    .map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => {
                          setSelectedModId(m.id);
                          setTab('grammar');
                        }}
                        className="surface-paper flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs hover:border-indigo-400"
                      >
                        <span className="font-bold text-slate-900 dark:text-white">
                          [{m.cefr}] {m.title_vi}
                        </span>
                        <span className="font-mono font-bold text-emerald-600">✓ {m.best_score || 100}%</span>
                      </button>
                    ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* WORD DETAIL MODAL / DRAWER (--surface-paper high-contrast paper drawer) */}
      {detailWord && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-end bg-slate-950/60 backdrop-blur-xs"
          onClick={() => setDetailWord(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="word-detail-title"
            onClick={(e) => e.stopPropagation()}
            className="surface-paper zopa-scrollbar flex h-full w-full max-w-2xl flex-col overflow-y-auto border-l border-slate-200 p-6 shadow-2xl dark:border-slate-800"
          >
            {/* Header */}
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2
                    id="word-detail-title"
                    className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl dark:text-white"
                  >
                    {detailWord.word}
                  </h2>
                  {detailWord.cefr && (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-mono text-xs font-bold dark:bg-slate-800">
                      {detailWord.cefr}
                    </span>
                  )}
                  {(() => {
                    const b = tierBadge(detailWord.verification_tier, detailWord.review_badge);
                    return (
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${b.cls}`}>
                        {b.label}
                      </span>
                    );
                  })()}
                </div>

                <div className="flex flex-wrap items-center gap-3 font-mono text-xs text-slate-600 dark:text-slate-300">
                  {detailWord.ipa_uk && <span>UK: {detailWord.ipa_uk}</span>}
                  {detailWord.ipa_us && <span>US: {detailWord.ipa_us}</span>}
                  {detailWord.syllables && (
                    <span className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
                      Âm tiết: {detailWord.syllables}
                    </span>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={() => setDetailWord(null)}
                aria-label="Đóng chi tiết từ"
                className={`rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:border-slate-700 dark:hover:bg-slate-800 dark:hover:text-white ${FOCUS_RING}`}
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Audio + Action Buttons */}
            <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 py-3 dark:border-slate-800">
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(detailWord.word, 'UK', 1.0)}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
              >
                <Volume2 className="h-3.5 w-3.5" />
                Nghe UK
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(detailWord.word, 'US', 1.0)}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-cyan-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-cyan-700 ${FOCUS_RING}`}
              >
                <Volume2 className="h-3.5 w-3.5" />
                Nghe US
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(detailWord.word, accent, 0.65)}
                className={`rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
              >
                Chậm 0.65x
              </button>

              <div className="ml-auto flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => void saveWordToNotebook(detailWord)}
                  className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                >
                  <BookMarked className="h-3.5 w-3.5 text-indigo-500" />
                  {notedWords[detailWord.word.toLowerCase()] ? 'Đã lưu Sổ tay' : 'Lưu Sổ tay'}
                </button>
                {(() => {
                  const inSrs =
                    Boolean(detailWord.in_srs) || addedWords[detailWord.word.toLowerCase()];
                  return (
                    <button
                      type="button"
                      disabled={inSrs}
                      onClick={() => void addWordToSrs(detailWord.word, detailWord.id)}
                      className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold ${FOCUS_RING} ${
                        inSrs
                          ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                          : 'bg-emerald-600 text-white hover:bg-emerald-700'
                      }`}
                    >
                      {inSrs ? (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      ) : (
                        <Plus className="h-3.5 w-3.5" />
                      )}
                      {inSrs ? 'Đã lưu SRS' : '+ Thêm vào SRS'}
                    </button>
                  );
                })()}
              </div>
            </div>

            {noteFeedback && (
              <div className="mt-3 rounded-xl bg-emerald-500/15 px-3 py-2 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                ✓ {noteFeedback}
              </div>
            )}

            {detailError && (
              <div className="mt-3 flex items-center justify-between rounded-xl bg-rose-500/10 px-3 py-2 text-xs font-semibold text-rose-700 dark:text-rose-300">
                <span>{detailError}</span>
                <button
                  type="button"
                  onClick={() => void openWordDetail(detailWord.word)}
                  className="font-bold underline"
                >
                  Thử lại
                </button>
              </div>
            )}

            {/* Body */}
            <div className="mt-4 flex-1 space-y-5">
              {detailLoading && (
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                  <span>Đang tải đầy đủ các nhóm nghĩa &amp; cụm từ...</span>
                </div>
              )}

              {/* Grouped POS Tabs */}
              {(() => {
                const senses: DictionarySense[] =
                  detailWord.senses && detailWord.senses.length > 0
                    ? detailWord.senses
                    : [
                        {
                          pos: detailWord.pos || 'word',
                          cefr: detailWord.cefr,
                          ipa_uk: detailWord.ipa_uk,
                          ipa_us: detailWord.ipa_us,
                          meaning_vi: detailWord.meaning_vi,
                          meaning_en: detailWord.meaning_en || detailWord.definition_en,
                          example: detailWord.example || detailWord.example_en,
                          collocations: detailWord.collocations,
                          verification_tier: detailWord.verification_tier,
                          review_badge: detailWord.review_badge,
                        },
                      ];
                const visibleSenses =
                  detailPosTab === '__all__'
                    ? senses
                    : senses.filter((s) => s.pos === detailPosTab);

                return (
                  <div className="space-y-3">
                    <div className="inline-flex flex-wrap gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 dark:border-slate-700/80 dark:bg-slate-800/75">
                      {senses.length > 1 && (
                        <button
                          type="button"
                          onClick={() => setDetailPosTab('__all__')}
                          className={`relative rounded-xl px-3 py-1 text-xs font-bold transition-colors ${FOCUS_RING} ${
                            detailPosTab === '__all__'
                              ? 'text-white'
                              : 'text-slate-700 dark:text-slate-300'
                          }`}
                        >
                          {detailPosTab === '__all__' && (
                            <LiquidTabPill
                              layoutId="vocab-detail-pos-liquid-pill"
                              reducedMotion={effectiveReducedMotion}
                              className="pointer-events-none absolute inset-0 rounded-xl bg-slate-900 shadow-sm dark:bg-indigo-600"
                            />
                          )}
                          <span className="relative z-10">Tất cả ({senses.length})</span>
                        </button>
                      )}
                      {senses.map((s, idx) => {
                        const active = detailPosTab === s.pos;
                        return (
                          <button
                            key={`${s.pos}_${idx}`}
                            type="button"
                            onClick={() => setDetailPosTab(s.pos)}
                            className={`relative rounded-xl px-3 py-1 text-xs font-bold transition-colors ${FOCUS_RING} ${
                              active ? 'text-white' : 'text-slate-700 dark:text-slate-300'
                            }`}
                          >
                            {active && (
                              <LiquidTabPill
                                layoutId="vocab-detail-pos-liquid-pill"
                                reducedMotion={effectiveReducedMotion}
                                className="pointer-events-none absolute inset-0 rounded-xl bg-indigo-600 shadow-sm"
                              />
                            )}
                            <span className="relative z-10">{s.pos}</span>
                          </button>
                        );
                      })}
                    </div>

                    <div className="space-y-3">
                      {visibleSenses.map((s, idx) => {
                        const sb = tierBadge(s.verification_tier, s.review_badge);
                        return (
                          <div
                            key={`${s.pos}_card_${idx}`}
                            className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-800/40"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2">
                                <span className="rounded-lg bg-indigo-600 px-2 py-0.5 text-[11px] font-extrabold uppercase text-white">
                                  {s.pos}
                                </span>
                                {(s.ipa_uk || s.ipa_us) && (
                                  <span className="font-mono text-xs text-indigo-600 dark:text-indigo-400">
                                    {s.ipa_uk || s.ipa_us}
                                  </span>
                                )}
                                {s.cefr && (
                                  <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-bold dark:bg-slate-900">
                                    {s.cefr}
                                  </span>
                                )}
                              </div>
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${sb.cls}`}
                              >
                                {sb.label}
                              </span>
                            </div>

                            <div className="text-base font-bold text-emerald-700 dark:text-emerald-300">
                              {s.meaning_vi || 'Chưa có nghĩa tiếng Việt'}
                            </div>

                            {s.meaning_en && (
                              <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                                {s.meaning_en}
                              </p>
                            )}

                            {s.example && (
                              <div className="flex items-center justify-between gap-2 rounded-xl bg-white p-2.5 text-xs dark:bg-slate-900">
                                <span className="italic text-slate-700 dark:text-slate-200">
                                  "{s.example}"
                                </span>
                                <button
                                  type="button"
                                  onClick={() => void zopaAudio.playTts(s.example || '', accent, 1.0)}
                                  aria-label="Nghe câu ví dụ"
                                  className={`shrink-0 rounded-lg bg-indigo-50 p-1.5 text-indigo-600 dark:bg-indigo-950/60 ${FOCUS_RING}`}
                                >
                                  <Volume2 className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })()}

              {/* Collocations */}
              {detailWord.collocations && detailWord.collocations.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                    Cụm từ kết hợp (Collocations)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {detailWord.collocations.map((col, ci) => (
                      <span
                        key={ci}
                        className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      >
                        {col}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Word Forms / Lemma Family */}
              {detailWord.word_forms && detailWord.word_forms.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                    Biến thể &amp; Từ liên quan (Word Forms)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {detailWord.word_forms.map((wf, wi) => (
                      <button
                        key={`${wf.word}_${wi}`}
                        type="button"
                        onClick={() => void openWordDetail(wf.word)}
                        className={`inline-flex items-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-300 ${FOCUS_RING}`}
                      >
                        <span>{wf.word}</span>
                        <span className="text-[10px] font-normal opacity-75">
                          ({wf.relation === 'base_lemma' ? 'gốc' : 'biến thể'})
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Synonyms & Antonyms */}
              {(() => {
                const synSet = new Set<string>(detailWord.synonyms || []);
                const antSet = new Set<string>(detailWord.antonyms || []);
                for (const s of detailWord.senses || []) {
                  for (const x of s.synonyms || []) synSet.add(x);
                  for (const x of s.antonyms || []) antSet.add(x);
                }
                const synonyms = Array.from(synSet).filter(Boolean);
                const antonyms = Array.from(antSet).filter(Boolean);
                return (
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5 rounded-2xl border border-slate-200 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
                      <div className="text-xs font-extrabold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                        Từ đồng nghĩa (Synonyms)
                      </div>
                      {synonyms.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {synonyms.map((syn) => (
                            <button
                              key={syn}
                              type="button"
                              onClick={() => void openWordDetail(syn)}
                              className="rounded-lg border border-emerald-200 bg-white px-2.5 py-1 text-xs font-bold text-emerald-700 hover:bg-emerald-50 dark:border-emerald-800 dark:bg-slate-900 dark:text-emerald-300"
                            >
                              {syn}
                            </button>
                          ))}
                        </div>
                      ) : (
                        <p className="text-[11px] text-slate-500">Chưa có từ đồng nghĩa trong hồ sơ mục từ này.</p>
                      )}
                    </div>

                    <div className="space-y-1.5 rounded-2xl border border-slate-200 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
                      <div className="text-xs font-extrabold uppercase tracking-wider text-rose-700 dark:text-rose-300">
                        Từ trái nghĩa (Antonyms)
                      </div>
                      {antonyms.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {antonyms.map((ant) => (
                            <button
                              key={ant}
                              type="button"
                              onClick={() => void openWordDetail(ant)}
                              className="rounded-lg border border-rose-200 bg-white px-2.5 py-1 text-xs font-bold text-rose-700 hover:bg-rose-50 dark:border-rose-800 dark:bg-slate-900 dark:text-rose-300"
                            >
                              {ant}
                            </button>
                          ))}
                        </div>
                      ) : (
                        <p className="text-[11px] text-slate-500">Chưa có từ trái nghĩa trong hồ sơ mục từ này.</p>
                      )}
                    </div>
                  </div>
                );
              })()}

              {/* Personal Note Editor */}
              <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-800/40">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                    Ghi chú cá nhân (Personal Note)
                  </span>
                  <button
                    type="button"
                    onClick={() => setTab('history')}
                    className="text-[11px] font-bold text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    Xem lịch sử →
                  </button>
                </div>
                <textarea
                  rows={2}
                  value={customNoteText}
                  onChange={(e) => setCustomNoteText(e.target.value)}
                  placeholder={`Viết mẹo nhớ hoặc ví dụ riêng cho "${detailWord.word}"...`}
                  className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <button
                  type="button"
                  onClick={() => void saveWordToNotebook(detailWord, customNoteText)}
                  className={`inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-600 dark:bg-indigo-600 ${FOCUS_RING}`}
                >
                  <BookMarked className="h-3.5 w-3.5" />
                  <span>Lưu ghi chú cá nhân</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default VocabGrammarPage;
