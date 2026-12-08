import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  BookOpenCheck,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardCopy,
  Clock,
  Columns2,
  Eye,
  FileText,
  GripVertical,
  HelpCircle,
  Loader2,
  Redo2,
  RotateCcw,
  Save,
  Send,
  ShieldAlert,
  Sparkles,
  Undo2,
  X,
} from 'lucide-react';
import { apiGet, apiPost, getAuthToken } from '../lib/api';
import {
  buildDraftKey,
  countUserWords,
  deleteDraftLocally,
  DraftSyncResult,
  fetchServerDraft,
  importGuestDraftsToServer,
  listGuestDrafts,
  loadDraftLocally,
  resolveCurrentDraftOwner,
  saveDraftLocally,
  syncDraftToServer,
  WritingDraftRecord,
  WritingStudioMode,
} from '../lib/writingDraftStore';

interface GuidedSlot {
  id: string;
  label_vi: string;
  hint_full: string;
  hint_partial: string;
  suggestions: string[];
  equivalents: string[];
}

interface GuidedSentence {
  id: string;
  sentence_role?: string;
  guidance_vi: string;
  explanations_vi?: string;
  pattern_en: string;
  slots: GuidedSlot[];
}

interface GuidedParagraph {
  id: string;
  paragraph_role?: string;
  name_vi: string;
  subtitle_vi?: string;
  scaffold_full?: string;
  scaffold_short?: string;
  alt_frames?: string[];
  example?: string;
  constraints?: string[];
  sentences: GuidedSentence[];
}

export interface GuidedTemplateSpec {
  id: string;
  template_id?: string;
  version?: string;
  exam_type?: string;
  task: 'task1' | 'task2';
  question_type?: string;
  essay_type: string;
  title_en: string;
  title_vi: string;
  sample_prompt: string;
  prompt_vi?: string;
  min_words?: number;
  recommended_minutes?: number;
  outline_vi?: string[];
  vocab_bank?: Array<{ term: string; ipa?: string; meaning_vi: string; usage?: string }>;
  disclaimer_vi: string;
  paragraphs: GuidedParagraph[];
}

interface EssayEvaluationResult {
  ok: boolean;
  template_id: string;
  mode: string;
  word_count: number;
  min_words: number;
  original_essay: string;
  rubric: {
    task_achievement: number;
    coherence_cohesion: number;
    lexical_resource: number;
    grammatical_range: number;
    overall_estimate: number;
  };
  evidence_items: Array<{
    criterion: string;
    kind: 'error' | 'style' | 'strength' | string;
    quote: string;
    explanation_vi: string;
    suggestion: string;
  }>;
  disclaimer_vi: string;
  feedback_vi: string;
}

interface DrillEvaluationResult {
  ok: boolean;
  word_count: number;
  slots_checked: Array<{
    slot_id: string;
    label_vi: string;
    user_value: string;
    passed: boolean;
    match_note: string;
    sample_suggestions: string[];
  }>;
  assembled_essay: string;
  rubric: {
    task_achievement: number;
    coherence_cohesion: number;
    lexical_resource: number;
    grammatical_range: number;
    overall_estimate: number;
  };
  error_log_items: Array<{
    slot_id: string;
    original: string;
    expected_hint: string;
    explanation_vi: string;
  }>;
  disclaimer_vi: string;
  feedback_vi: string;
}

interface PlanDay {
  day: number;
  phase: string;
  template_id: string;
  title_vi: string;
  level_code: string;
  srs_review_due: boolean;
  estimated_minutes: number;
}

export interface GuidedWritingStudioProps {
  initialExamId?: string;
  initialPrompt?: string;
  initialPromptVi?: string;
  initialTask?: 'task1' | 'task2';
  initialMode?: WritingStudioMode;
  initialDurationMins?: number;
  onSendToRedPen?: (prompt: string, essay: string) => void;
  onExitExamMode?: () => void;
}

const MODE_LABELS: Array<{ id: WritingStudioMode; label: string; short: string }> = [
  { id: 'template', label: 'Học theo mẫu', short: 'Mẫu câu' },
  { id: 'guided', label: 'Luyện có hướng dẫn', short: 'Gợi ý gọn' },
  { id: 'independent', label: 'Viết độc lập', short: 'Tự viết' },
  { id: 'exam', label: 'Thi thử', short: 'Thi thử' },
];

const ERROR_LOG_STORAGE_KEY = 'zopa_guided_error_log_v26_3';

function renderScaffoldTokens(text: string): React.ReactNode {
  const parts = String(text || '').split(/(\[[^\]]+\])/g);
  return parts.map((part, idx) =>
    part.startsWith('[') && part.endsWith(']') ? (
      <span
        key={idx}
        className="mx-0.5 inline rounded border-b border-dashed border-slate-400/70 bg-slate-100/70 px-1 text-slate-600 dark:border-slate-500 dark:bg-slate-800/70 dark:text-slate-300"
      >
        {part}
      </span>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

function formatCountdown(msRemaining: number): string {
  const sec = Math.max(0, Math.floor(msRemaining / 1000));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export const GuidedWritingStudio: React.FC<GuidedWritingStudioProps> = ({
  initialExamId,
  initialPrompt,
  initialPromptVi,
  initialTask,
  initialMode,
  initialDurationMins,
  onSendToRedPen,
  onExitExamMode,
}) => {
  const [templates, setTemplates] = useState<GuidedTemplateSpec[]>([]);
  const [examFilter, setExamFilter] = useState<'all' | 'task1_ac' | 'task1_gt' | 'task2'>('all');
  const [selectedId, setSelectedId] = useState<string>(initialTask === 'task1' ? 't1_line' : 't2_discussion');
  const [mode, setMode] = useState<WritingStudioMode>(initialMode || 'template');
  const [workspaceTab, setWorkspaceTab] = useState<'studio' | 'memorize' | 'plan40'>('studio');
  const [leftTab, setLeftTab] = useState<'prompt' | 'outline' | 'vocab' | 'notes'>('prompt');
  const [showViTrans, setShowViTrans] = useState<boolean>(false);
  const [splitPct, setSplitPct] = useState<number>(43);
  const [mobileSheetOpen, setMobileSheetOpen] = useState<boolean>(false);

  const [paragraphs, setParagraphs] = useState<Record<string, string>>({});
  const [notesText, setNotesText] = useState<string>('');
  const [activeParaId, setActiveParaId] = useState<string>('p_intro');
  const [collapsedParas, setCollapsedParas] = useState<Record<string, boolean>>({});
  const [frameIndexByPara, setFrameIndexByPara] = useState<Record<string, number>>({});
  const [undoStack, setUndoStack] = useState<Array<Record<string, string>>>([]);
  const [redoStack, setRedoStack] = useState<Array<Record<string, string>>>([]);
  const [isComposing, setIsComposing] = useState<boolean>(false);

  // Deadline timer persisted per attempt/exam
  const [deadlineMs, setDeadlineMs] = useState<number>(0);
  const [remainingMs, setRemainingMs] = useState<number>(40 * 60 * 1000);

  // Draft sync state
  const [revision, setRevision] = useState<number>(1);
  const [serverRevision, setServerRevision] = useState<number>(0);
  const [saveState, setSaveState] = useState<'idle' | 'saving' | 'saved' | 'offline' | 'conflict'>('idle');
  const [conflictDraft, setConflictDraft] = useState<Partial<WritingDraftRecord> | null>(null);
  const [guestDraftCount, setGuestDraftCount] = useState<number>(0);

  // Modals & evaluation
  const [loading, setLoading] = useState<boolean>(true);
  const [previewOpen, setPreviewOpen] = useState<boolean>(false);
  const [resetConfirmOpen, setResetConfirmOpen] = useState<boolean>(false);
  const [submitConfirmOpen, setSubmitConfirmOpen] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string>('');
  const [essayResult, setEssayResult] = useState<EssayEvaluationResult | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  // L1-L7 Sentence Mastery Drill state
  const [drillHintLevel, setDrillHintLevel] = useState<1 | 2 | 3>(1);
  const [drillValues, setDrillValues] = useState<Record<string, string>>({});
  const [drillShownHints, setDrillShownHints] = useState<Record<string, boolean>>({});
  const [retryMistakesOnly, setRetryMistakesOnly] = useState<boolean>(false);
  const [drillResult, setDrillResult] = useState<DrillEvaluationResult | null>(null);
  const [drillSubmitting, setDrillSubmitting] = useState<boolean>(false);
  const [plan40Days, setPlan40Days] = useState<PlanDay[]>([]);
  const [errorLog, setErrorLog] = useState<
    Array<{ id: string; templateId: string; slotId: string; original: string; hint: string; note: string }>
  >(() => {
    try {
      const raw = localStorage.getItem(ERROR_LOG_STORAGE_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  });

  const splitContainerRef = useRef<HTMLDivElement | null>(null);
  const isDraggingRef = useRef<boolean>(false);
  const hydratedRef = useRef<boolean>(false);

  // Load 17 templates & 40-day plan
  useEffect(() => {
    let alive = true;
    apiGet<{ ok?: boolean; templates?: GuidedTemplateSpec[] }>('/api/v26/writing/templates')
      .then((res) => {
        if (!alive) return;
        const list = Array.isArray(res?.templates) ? res.templates : [];
        setTemplates(list);
        if (list.length > 0 && !list.some((t) => t.id === selectedId)) {
          setSelectedId(list[0].id);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [selectedId]);

  useEffect(() => {
    if (workspaceTab !== 'plan40' || plan40Days.length > 0) return;
    apiGet<{ ok?: boolean; days?: PlanDay[] }>('/api/v26/writing/plan-40d?cefr=B1')
      .then((res) => {
        if (Array.isArray(res?.days)) setPlan40Days(res.days);
      })
      .catch(() => {});
  }, [workspaceTab, plan40Days.length]);

  const visibleTemplates = useMemo(() => {
    if (examFilter === 'task1_ac') return templates.filter((t) => t.task === 'task1' && t.exam_type !== 'IELTS_GT');
    if (examFilter === 'task1_gt') return templates.filter((t) => t.exam_type === 'IELTS_GT');
    if (examFilter === 'task2') return templates.filter((t) => t.task === 'task2');
    return templates;
  }, [templates, examFilter]);

  const activeTemplate = useMemo(
    () => templates.find((t) => t.id === selectedId) || templates[0] || null,
    [templates, selectedId]
  );

  const effectiveExamId = initialExamId ? `exam_${initialExamId}` : `studio_${selectedId}`;
  const activePromptText = initialPrompt || activeTemplate?.sample_prompt || '';
  const activePromptVi = initialPromptVi || activeTemplate?.prompt_vi || '';
  const minWords = activeTemplate?.min_words || (activeTemplate?.task === 'task1' ? 150 : 250);
  const recommendedMins = initialDurationMins || activeTemplate?.recommended_minutes || (activeTemplate?.task === 'task1' ? 20 : 40);

  // Enforce strict Exam Mode rules: hide hints, translation, outline, vocab
  const isExamMode = mode === 'exam';
  useEffect(() => {
    if (isExamMode && leftTab !== 'prompt' && leftTab !== 'notes') {
      setLeftTab('prompt');
    }
    if (isExamMode && workspaceTab !== 'studio') {
      setWorkspaceTab('studio');
    }
  }, [isExamMode, leftTab, workspaceTab]);

  // Reset activeParaId safely if template changes and current activeParaId doesn't exist
  useEffect(() => {
    if (!activeTemplate?.paragraphs?.length) return;
    if (!activeTemplate.paragraphs.some((p) => p.id === activeParaId)) {
      setActiveParaId(activeTemplate.paragraphs[0].id);
    }
  }, [activeTemplate, activeParaId]);

  // Check guest drafts awaiting import when logged in
  useEffect(() => {
    if (!getAuthToken()) {
      setGuestDraftCount(0);
      return;
    }
    listGuestDrafts()
      .then((g) => setGuestDraftCount(g.length))
      .catch(() => setGuestDraftCount(0));
  }, []);

  // Hydrate persistent draft from IndexedDB (+ server if authenticated)
  useEffect(() => {
    if (!activeTemplate) return;
    let alive = true;
    hydratedRef.current = false;
    (async () => {
      const localDraft = await loadDraftLocally(effectiveExamId, 'default');
      if (!alive) return;
      if (localDraft) {
        setParagraphs(localDraft.paragraphs || {});
        setNotesText(localDraft.notes_text || '');
        setRevision(localDraft.revision || 1);
        setServerRevision(localDraft.server_revision || 0);
        const dl = localDraft.timer_deadline_ms || Date.now() + recommendedMins * 60 * 1000;
        setDeadlineMs(dl);
        setRemainingMs(Math.max(0, dl - Date.now()));
        setSaveState(localDraft.dirty ? 'offline' : 'saved');
      } else {
        setParagraphs({});
        setNotesText('');
        setRevision(1);
        setServerRevision(0);
        const dl = Date.now() + recommendedMins * 60 * 1000;
        setDeadlineMs(dl);
        setRemainingMs(recommendedMins * 60 * 1000);
        setSaveState('idle');
      }
      hydratedRef.current = true;

      const srv = await fetchServerDraft(effectiveExamId, 'default');
      if (!alive || !srv) return;
      const srvRev = Number(srv.revision || 0);
      const localRev = Number(localDraft?.server_revision || 0);
      if (srvRev > localRev && !(localDraft?.dirty && countUserWords(localDraft.paragraphs) > countUserWords(srv.paragraphs || {}))) {
        setParagraphs(srv.paragraphs || {});
        setNotesText(srv.notes_text || '');
        setRevision(srvRev);
        setServerRevision(srvRev);
        if (srv.timer_deadline_ms) {
          setDeadlineMs(srv.timer_deadline_ms);
          setRemainingMs(Math.max(0, srv.timer_deadline_ms - Date.now()));
        }
        setSaveState('saved');
      }
    })();
    return () => {
      alive = false;
    };
  }, [effectiveExamId, activeTemplate?.id]);

  // Deadline-based timer interval (survives background/reconnect accurately)
  useEffect(() => {
    if (!deadlineMs) return;
    const tick = () => setRemainingMs(Math.max(0, deadlineMs - Date.now()));
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [deadlineMs]);

  const userWordCount = useMemo(() => countUserWords(paragraphs), [paragraphs]);

  const buildCurrentDraftRecord = useCallback(
    (revOverride?: number): WritingDraftRecord => {
      const { scope, ownerId } = resolveCurrentDraftOwner();
      const rev = revOverride ?? revision;
      return {
        key: buildDraftKey(scope, ownerId, effectiveExamId, 'default'),
        scope,
        owner_id: ownerId,
        exam_id: effectiveExamId,
        attempt_id: 'default',
        template_id: selectedId,
        mode,
        revision: rev,
        server_revision: serverRevision,
        paragraphs,
        notes_text: notesText,
        word_count: userWordCount,
        timer_deadline_ms: deadlineMs,
        idempotency_key: `${effectiveExamId}_${rev}_${Date.now()}`,
        updated_at: new Date().toISOString(),
        dirty: true,
      };
    },
    [revision, effectiveExamId, selectedId, mode, serverRevision, paragraphs, notesText, userWordCount, deadlineMs]
  );

  const performSave = useCallback(
    async (forceOverwrite = false) => {
      if (!hydratedRef.current) return;
      setSaveState('saving');
      const rec = buildCurrentDraftRecord();
      const res: DraftSyncResult = await syncDraftToServer(rec, forceOverwrite);
      if (res.status === 'synced') {
        setServerRevision(res.draft.server_revision);
        setRevision(res.draft.revision);
        setConflictDraft(null);
        setSaveState('saved');
      } else if (res.status === 'conflict' && res.serverDraft) {
        setConflictDraft(res.serverDraft);
        setSaveState('conflict');
      } else if (res.status === 'saved_local') {
        setSaveState('saved');
      } else {
        setSaveState('offline');
      }
    },
    [buildCurrentDraftRecord]
  );

  // Debounced autosave + pagehide flush (only when non-empty or already modified)
  useEffect(() => {
    if (!hydratedRef.current || isComposing) return;
    if (userWordCount === 0 && !notesText.trim()) return;
    const t = window.setTimeout(() => {
      performSave(false);
    }, 650);
    return () => window.clearTimeout(t);
  }, [paragraphs, notesText, mode, selectedId, userWordCount, isComposing, performSave]);

  useEffect(() => {
    const flush = () => {
      if (!hydratedRef.current) return;
      if (userWordCount > 0 || notesText.trim()) {
        saveDraftLocally(buildCurrentDraftRecord()).catch(() => {});
      }
    };
    window.addEventListener('pagehide', flush);
    window.addEventListener('beforeunload', flush);
    return () => {
      window.removeEventListener('pagehide', flush);
      window.removeEventListener('beforeunload', flush);
    };
  }, [buildCurrentDraftRecord, userWordCount, notesText]);

  // Desktop draggable splitter handlers (does NOT unmount editor or lose focus)
  const onSplitterPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    isDraggingRef.current = true;
    const onMove = (ev: PointerEvent) => {
      if (!isDraggingRef.current || !splitContainerRef.current) return;
      const rect = splitContainerRef.current.getBoundingClientRect();
      if (rect.width <= 0) return;
      const next = ((ev.clientX - rect.left) / rect.width) * 100;
      setSplitPct(Math.max(30, Math.min(64, Math.round(next * 10) / 10)));
    };
    const onUp = () => {
      isDraggingRef.current = false;
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  };

  const handleParagraphChange = (paraId: string, nextValue: string) => {
    setUndoStack((prev) => [...prev.slice(-24), paragraphs]);
    setRedoStack([]);
    setParagraphs((prev) => ({ ...prev, [paraId]: nextValue }));
    setRevision((r) => r + 1);
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const previous = undoStack[undoStack.length - 1];
    setRedoStack((r) => [...r, paragraphs]);
    setUndoStack((u) => u.slice(0, -1));
    setParagraphs(previous);
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setUndoStack((u) => [...u, paragraphs]);
    setRedoStack((r) => r.slice(0, -1));
    setParagraphs(next);
  };

  const assembledUserEssay = useMemo(() => {
    if (!activeTemplate) return '';
    return activeTemplate.paragraphs
      .map((p) => String(paragraphs[p.id] || '').trim())
      .filter(Boolean)
      .join('\n\n');
  }, [activeTemplate, paragraphs]);

  const handleCopyUserEssay = async () => {
    if (!assembledUserEssay) return;
    try {
      await navigator.clipboard.writeText(assembledUserEssay);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {}
  };

  const handleConfirmReset = async () => {
    const { scope, ownerId } = resolveCurrentDraftOwner();
    await deleteDraftLocally(buildDraftKey(scope, ownerId, effectiveExamId, 'default'));
    setUndoStack([]);
    setRedoStack([]);
    setParagraphs({});
    setNotesText('');
    setEssayResult(null);
    const dl = Date.now() + recommendedMins * 60 * 1000;
    setDeadlineMs(dl);
    setRemainingMs(recommendedMins * 60 * 1000);
    setResetConfirmOpen(false);
    setSaveState('idle');
  };

  const handleSubmitEssay = async () => {
    if (!activeTemplate || submitting) return;
    setSubmitConfirmOpen(false);
    setSubmitting(true);
    setSubmitError('');
    try {
      await performSave(false);
      const res = await apiPost<EssayEvaluationResult>('/api/v26/writing/evaluate-essay', {
        template_id: activeTemplate.id,
        paragraphs,
        mode,
        custom_prompt: activePromptText,
      });
      setEssayResult(res);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Không thể chấm bài lúc này.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleEvaluateDrill = async () => {
    if (!activeTemplate || drillSubmitting) return;
    setDrillSubmitting(true);
    try {
      const res = await apiPost<DrillEvaluationResult>('/api/v26/writing/evaluate', {
        template_id: activeTemplate.id,
        slot_values: drillValues,
        hint_level: drillHintLevel,
      });
      setDrillResult(res);
      if (Array.isArray(res.error_log_items) && res.error_log_items.length > 0) {
        const nextEntries = res.error_log_items.map((item) => ({
          id: `${activeTemplate.id}_${item.slot_id}_${Date.now()}`,
          templateId: activeTemplate.id,
          slotId: item.slot_id,
          original: item.original,
          hint: item.expected_hint,
          note: item.explanation_vi,
        }));
        const merged = [...nextEntries, ...errorLog].slice(0, 30);
        setErrorLog(merged);
        try {
          localStorage.setItem(ERROR_LOG_STORAGE_KEY, JSON.stringify(merged));
        } catch {}
      }
      if (getAuthToken()) {
        apiPost('/api/v26/writing/mastery/record', {
          template_id: activeTemplate.id,
          current_level: drillHintLevel === 3 ? 4 : drillHintLevel + 1,
          score: res.rubric?.overall_estimate || 0,
          time_spent_sec: 120,
          error_log: res.error_log_items || [],
        }).catch(() => {});
      }
    } catch {} finally {
      setDrillSubmitting(false);
    }
  };

  const handleImportGuest = async () => {
    const cnt = await importGuestDraftsToServer();
    setGuestDraftCount(0);
    if (cnt > 0) {
      const srv = await fetchServerDraft(effectiveExamId, 'default');
      if (srv?.paragraphs) setParagraphs(srv.paragraphs);
    }
  };

  const timerPct = Math.min(100, Math.max(0, (remainingMs / Math.max(1, recommendedMins * 60 * 1000)) * 100));

  if (loading && templates.length === 0) {
    return (
      <div className="flex items-center justify-center rounded-2xl border border-slate-200/70 bg-white/85 p-10 text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-900/85 dark:text-slate-300">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-teal-600" />
        Đang tải Zopa Writing Studio (17 dạng bài & 7 cấp độ)...
      </div>
    );
  }

  return (
    <div
      data-testid="guided-writing-studio"
      className="overflow-hidden rounded-2xl border border-slate-200/80 bg-[#f6f6f3] text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
    >
      {/* Top Slim Video-Fidelity Liquid Toolbar */}
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 bg-white/85 px-3 py-2 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85">
        <div className="flex w-full min-w-0 items-center gap-2.5 lg:w-auto lg:flex-1">
          <span
            className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide ${
              isExamMode
                ? 'bg-rose-600 text-white'
                : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300'
            }`}
          >
            {activeTemplate?.task === 'task1' ? 'TASK 1' : 'TASK 2'} · {isExamMode ? 'EXAM MODE' : 'PRACTICE'}
          </span>
          <p className="truncate text-xs font-bold text-slate-800 dark:text-slate-100" title={activePromptText}>
            {activePromptText}
          </p>
        </div>

        {/* 4-Mode Switcher */}
        <div className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-200/90 bg-slate-100/80 p-0.5 dark:border-slate-700 dark:bg-slate-800/80">
          {MODE_LABELS.map((m) => (
            <button
              key={m.id}
              type="button"
              data-testid={`studio-mode-${m.id}`}
              onClick={() => setMode(m.id)}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                mode === m.id
                  ? m.id === 'exam'
                    ? 'bg-rose-600 text-white shadow-sm'
                    : 'bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-white'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <span className="hidden sm:inline">{m.label}</span>
              <span className="sm:hidden">{m.short}</span>
            </button>
          ))}
        </div>

        {/* Timer + Word Count + Save Status + Submit */}
        <div className="flex items-center gap-2">
          <div
            data-testid="writing-timer-box"
            className="relative flex items-center gap-1.5 overflow-hidden rounded-xl border border-slate-200 bg-white px-2.5 py-1 font-mono text-xs font-extrabold dark:border-slate-700 dark:bg-slate-900"
          >
            <Clock className="h-3.5 w-3.5 text-rose-500" />
            <span>{formatCountdown(remainingMs)}</span>
            <span
              className="absolute bottom-0 left-0 h-0.5 bg-rose-500 transition-all"
              style={{ width: `${timerPct}%` }}
            />
          </div>

          <span
            data-testid="studio-word-count"
            className={`rounded-xl border px-2.5 py-1 font-mono text-xs font-extrabold ${
              userWordCount >= minWords
                ? 'border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                : 'border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
            }`}
          >
            {userWordCount}/{minWords} từ
          </span>

          <span
            data-testid="studio-save-status"
            className="hidden items-center gap-1 rounded-lg bg-slate-100 px-2 py-1 text-[11px] font-semibold text-slate-600 sm:inline-flex dark:bg-slate-800 dark:text-slate-300"
          >
            <Save className="h-3 w-3" />
            {saveState === 'saving'
              ? 'Đang lưu...'
              : saveState === 'conflict'
                ? 'Xung đột'
                : saveState === 'offline'
                  ? 'Lưu cục bộ'
                  : saveState === 'saved'
                    ? `Đã lưu · r${revision}`
                    : 'Sẵn sàng'}
          </span>

          <button
            type="button"
            data-testid="studio-submit-btn"
            onClick={() => setSubmitConfirmOpen(true)}
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-extrabold text-white shadow-sm hover:bg-teal-500 disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
            Nộp bài viết
          </button>

          {onExitExamMode && (
            <button
              type="button"
              onClick={onExitExamMode}
              className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-bold text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
            >
              Đóng Studio
            </button>
          )}
        </div>
      </header>

      {/* Banners: Guest Draft Import & Server Sync Conflict */}
      {guestDraftCount > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/50 dark:text-teal-200">
          <span>Phát hiện {guestDraftCount} bản nháp khách chưa đồng bộ vào tài khoản hiện tại.</span>
          <button
            type="button"
            onClick={handleImportGuest}
            className="rounded-lg bg-teal-600 px-2.5 py-1 font-bold text-white hover:bg-teal-500"
          >
            Nhập bản nháp vào tài khoản
          </button>
        </div>
      )}

      {saveState === 'conflict' && conflictDraft && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
          <span className="font-semibold">
            Xung đột nháp đa thiết bị (Server đang ở revision #{conflictDraft.revision}). Không tự ý ghi đè dữ liệu!
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => performSave(true)}
              className="rounded-lg bg-amber-600 px-2.5 py-1 font-bold text-white"
            >
              Giữ bản trên máy này
            </button>
            <button
              type="button"
              onClick={() => {
                setParagraphs(conflictDraft.paragraphs || {});
                setServerRevision(Number(conflictDraft.revision || 0));
                setRevision(Number(conflictDraft.revision || 1));
                setSaveState('saved');
                setConflictDraft(null);
              }}
              className="rounded-lg border border-amber-400 bg-white px-2.5 py-1 font-bold text-amber-900"
            >
              Tải bản trên máy chủ
            </button>
          </div>
        </div>
      )}

      {/* Mobile Floating Prompt Sheet Trigger (<1024px) */}
      <div className="flex items-center justify-between border-b border-slate-200 bg-white/80 px-3 py-2 lg:hidden dark:border-slate-800 dark:bg-slate-900/80">
        <button
          type="button"
          data-testid="mobile-prompt-sheet-btn"
          onClick={() => setMobileSheetOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 shadow-sm dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
        >
          <FileText className="h-3.5 w-3.5 text-teal-600" />
          Xem Đề bài {!isExamMode ? '· Dàn ý · Từ vựng' : ''}
        </button>
        <span className="text-[11px] font-semibold text-slate-500">
          {activeTemplate?.essay_type}
        </span>
      </div>

      {/* Mobile Drawer Bottom Sheet */}
      {mobileSheetOpen && (
        <div className="fixed inset-0 z-50 flex items-end bg-slate-950/50 backdrop-blur-xs lg:hidden">
          <div className="max-h-[82vh] w-full overflow-y-auto rounded-t-3xl border-t border-slate-200 bg-white p-4 shadow-2xl dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-sm font-extrabold">Đề bài & Tài nguyên</span>
              <button
                type="button"
                onClick={() => setMobileSheetOpen(false)}
                className="rounded-full bg-slate-100 p-1.5 dark:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="rounded-xl bg-slate-50 p-3 text-sm leading-relaxed text-slate-900 dark:bg-slate-800 dark:text-slate-100">
              {activePromptText}
            </p>
            {!isExamMode && activePromptVi && (
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{activePromptVi}</p>
            )}
            {!isExamMode && activeTemplate?.outline_vi && (
              <div className="mt-3">
                <p className="text-xs font-bold uppercase text-teal-700 dark:text-teal-300">Gợi ý dàn ý</p>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-slate-700 dark:text-slate-300">
                  {activeTemplate.outline_vi.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Main Split Pane (Desktop Draggable Left + Right) */}
      <div ref={splitContainerRef} className="flex flex-col lg:min-h-[620px] lg:flex-row">
        {/* LEFT PANE: Đề bài / Dàn ý / Từ vựng / Ghi chú */}
        <aside
          data-testid="studio-left-pane"
          style={{ width: typeof window !== 'undefined' && window.innerWidth >= 1024 ? `${splitPct}%` : undefined }}
          className="hidden border-b border-slate-200/80 bg-white p-4 lg:flex lg:flex-col lg:border-b-0 lg:border-r dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="mb-3 flex items-center gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800/80">
            <button
              type="button"
              onClick={() => setLeftTab('prompt')}
              className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                leftTab === 'prompt' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Đề bài
            </button>
            {!isExamMode && (
              <>
                <button
                  type="button"
                  onClick={() => setLeftTab('outline')}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                    leftTab === 'outline' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-600 dark:text-slate-400'
                  }`}
                >
                  Dàn ý{' '}
                  <span className="ml-0.5 rounded-full bg-rose-600 px-1.5 text-[10px] text-white">
                    {activeTemplate?.outline_vi?.length || 0}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => setLeftTab('vocab')}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                    leftTab === 'vocab' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-600 dark:text-slate-400'
                  }`}
                >
                  Từ vựng
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setLeftTab('notes')}
              className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                leftTab === 'notes' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Ghi chú
            </button>
          </div>

          {leftTab === 'prompt' && (
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-bold uppercase text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {activeTemplate?.task === 'task1' ? 'TASK 1' : 'TASK 2'} · {recommendedMins} PHÚT · {minWords} TỪ
              </div>
              <p className="text-[15px] font-semibold leading-relaxed text-slate-900 dark:text-slate-50">
                {activePromptText}
              </p>

              {!isExamMode && activePromptVi && (
                <div className="pt-1">
                  <button
                    type="button"
                    onClick={() => setShowViTrans((v) => !v)}
                    className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wide text-slate-500 hover:text-slate-900 dark:hover:text-white"
                  >
                    {showViTrans ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                    Bản dịch tiếng Việt
                  </button>
                  {showViTrans && (
                    <p className="mt-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
                      {activePromptVi}
                    </p>
                  )}
                </div>
              )}

              {isExamMode && (
                <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-3 text-xs text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200">
                  <ShieldAlert className="mr-1.5 inline h-3.5 w-3.5" />
                  Chế độ Thi thử đang khóa gợi ý, dịch đề, dàn ý và khung mẫu. Điểm số chỉ chấm sau khi nộp bài.
                </div>
              )}
            </div>
          )}

          {leftTab === 'outline' && !isExamMode && (
            <ul className="space-y-2 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
              {(activeTemplate?.outline_vi || []).map((line, i) => (
                <li key={i} className="rounded-xl border border-slate-200/80 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-800/60">
                  <span className="mr-1.5 font-extrabold text-teal-600">#{i + 1}</span>
                  {line}
                </li>
              ))}
            </ul>
          )}

          {leftTab === 'vocab' && !isExamMode && (
            <div className="space-y-2">
              {(activeTemplate?.vocab_bank || []).map((v, i) => (
                <div key={i} className="rounded-xl border border-slate-200/80 bg-slate-50 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/60">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="font-bold text-slate-900 dark:text-white">{v.term}</span>
                    {v.ipa && <span className="font-mono text-[11px] text-slate-500">{v.ipa}</span>}
                  </div>
                  <p className="mt-0.5 text-slate-700 dark:text-slate-300">{v.meaning_vi}</p>
                  {v.usage && <p className="mt-1 italic text-teal-700 dark:text-teal-300">vd: “{v.usage}”</p>}
                </div>
              ))}
            </div>
          )}

          {leftTab === 'notes' && (
            <div className="flex flex-1 flex-col gap-2">
              <p className="text-[11px] font-semibold text-slate-500">
                Ô nháp dàn ý riêng (không cộng vào số từ bài viết). Tự động lưu cùng bản nháp.
              </p>
              <textarea
                data-testid="studio-scratchpad-notes"
                value={notesText}
                onChange={(e) => setNotesText(e.target.value)}
                placeholder="Ghi ý nhanh, từ khóa, luận điểm trước khi viết..."
                className="min-h-[260px] flex-1 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed outline-none focus:border-teal-500 dark:border-slate-700 dark:bg-slate-800/60"
              />
            </div>
          )}
        </aside>

        {/* Draggable Desktop Vertical Splitter */}
        <div
          role="separator"
          data-testid="studio-splitter"
          onPointerDown={onSplitterPointerDown}
          title="Kéo để thay đổi tỷ lệ đề bài / khung viết"
          className="hidden w-2 cursor-col-resize items-center justify-center bg-slate-200/70 transition hover:bg-teal-400/50 lg:flex dark:bg-slate-800 dark:hover:bg-teal-500/40"
        >
          <GripVertical className="h-4 w-4 text-slate-400" />
        </div>

        {/* RIGHT PANE: Paragraph-Block Studio Editor + L1-L7 Drill + 40-Day Roadmap */}
        <section data-testid="studio-right-pane" className="flex-1 bg-white p-3 sm:p-4 dark:bg-slate-950">
          {/* Sub-toolbar: Template Selector (17 Types) + View Toggle + Undo/Redo + Preview + Reset */}
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-2.5 dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-1.5">
              {!isExamMode && (
                <>
                  <select
                    aria-label="Lọc dạng bài"
                    value={examFilter}
                    onChange={(e) => setExamFilter(e.target.value as 'all' | 'task1_ac' | 'task1_gt' | 'task2')}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-bold dark:border-slate-700 dark:bg-slate-900"
                  >
                    <option value="all">Tất cả (17 dạng)</option>
                    <option value="task1_ac">Academic Task 1 (7)</option>
                    <option value="task1_gt">General Training Task 1 (3)</option>
                    <option value="task2">IELTS Task 2 (7)</option>
                  </select>
                  <select
                    data-testid="studio-template-select"
                    aria-label="Chọn template dạng bài"
                    value={selectedId}
                    onChange={(e) => setSelectedId(e.target.value)}
                    className="max-w-[230px] rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  >
                    {visibleTemplates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title_vi}
                      </option>
                    ))}
                  </select>
                </>
              )}

              {!isExamMode && (
                <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-0.5 dark:bg-slate-800">
                  <button
                    type="button"
                    onClick={() => setWorkspaceTab('studio')}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      workspaceTab === 'studio' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-500'
                    }`}
                  >
                    <Columns2 className="mr-1 inline h-3 w-3" />
                    Viết từng đoạn
                  </button>
                  <button
                    type="button"
                    data-testid="tab-memorize-l1-l7"
                    onClick={() => setWorkspaceTab('memorize')}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      workspaceTab === 'memorize' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-500'
                    }`}
                  >
                    <BookOpenCheck className="mr-1 inline h-3 w-3" />
                    Ghi nhớ L1–L7
                  </button>
                  <button
                    type="button"
                    data-testid="tab-plan-40d"
                    onClick={() => setWorkspaceTab('plan40')}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      workspaceTab === 'plan40' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-white' : 'text-slate-500'
                    }`}
                  >
                    <CalendarDays className="mr-1 inline h-3 w-3" />
                    40 ngày
                  </button>
                </div>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleUndo}
                disabled={undoStack.length === 0}
                title="Hoàn tác (Undo)"
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-35 dark:border-slate-700 dark:text-slate-300"
              >
                <Undo2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={handleRedo}
                disabled={redoStack.length === 0}
                title="Làm lại (Redo)"
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-35 dark:border-slate-700 dark:text-slate-300"
              >
                <Redo2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                data-testid="studio-preview-btn"
                onClick={() => setPreviewOpen(true)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
              >
                <Eye className="h-3 w-3" />
                Bài hoàn chỉnh
              </button>
              <button
                type="button"
                onClick={handleCopyUserEssay}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
              >
                <ClipboardCopy className="h-3 w-3" />
                {copied ? 'Đã chép' : 'Copy'}
              </button>
              <button
                type="button"
                onClick={() => setResetConfirmOpen(true)}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2 py-1 text-[11px] font-bold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-400"
              >
                <RotateCcw className="h-3 w-3" />
                Đặt lại
              </button>
            </div>
          </div>

          {/* MODE A: PARAGRAPH-BLOCK GUIDED STUDIO (VIDEO FIDELITY) */}
          {workspaceTab === 'studio' && activeTemplate && (
            <div className="space-y-3">
              {/* Mobile swipeable horizontal paragraph selector */}
              <div className="flex gap-1.5 overflow-x-auto pb-1 lg:hidden">
                {activeTemplate.paragraphs.map((p) => {
                  const pWords = countUserWords({ [p.id]: paragraphs[p.id] || '' });
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => setActiveParaId(p.id)}
                      className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-bold ${
                        activeParaId === p.id
                          ? 'bg-slate-900 text-white dark:bg-teal-600'
                          : 'border border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      {p.name_vi} ({pWords})
                    </button>
                  );
                })}
              </div>

              {activeTemplate.paragraphs.map((para) => {
                const isActive = activeParaId === para.id;
                const isCollapsed = Boolean(collapsedParas[para.id]);
                const paraVal = paragraphs[para.id] || '';
                const paraWords = countUserWords({ [para.id]: paraVal });
                const frameIdx = frameIndexByPara[para.id] || 0;
                const altList = para.alt_frames || [];
                const activeScaffold =
                  mode === 'template'
                    ? frameIdx > 0 && altList[frameIdx - 1]
                      ? altList[frameIdx - 1]
                      : para.scaffold_full || ''
                    : mode === 'guided'
                      ? para.scaffold_short || para.scaffold_full || ''
                      : '';

                return (
                  <div
                    key={para.id}
                    data-testid={`para-block-${para.id}`}
                    onClick={() => {
                      if (!isActive) setActiveParaId(para.id);
                    }}
                    className={`rounded-xl border transition ${
                      isActive
                        ? 'border-slate-300 bg-white shadow-sm ring-1 ring-rose-500/20 dark:border-slate-700 dark:bg-slate-900'
                        : 'cursor-pointer border-slate-200/70 bg-slate-50/70 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 px-3 py-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="shrink-0 whitespace-nowrap text-[11px] font-extrabold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                          {para.name_vi}
                        </span>
                        {para.subtitle_vi && !isExamMode && (
                          <span className="hidden truncate text-[11px] text-slate-400 sm:inline">{para.subtitle_vi}</span>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5">
                        {!isExamMode && mode === 'template' && isActive && altList.length > 0 && (
                          <div className="flex items-center gap-1 text-[10px]">
                            <span className="text-slate-400">Khung:</span>
                            {[0, 1, 2, 3].slice(0, Math.min(4, altList.length + 1)).map((idx) => (
                              <button
                                key={idx}
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setFrameIndexByPara((prev) => ({ ...prev, [para.id]: idx }));
                                }}
                                className={`rounded px-1.5 py-0.5 font-bold ${
                                  frameIdx === idx ? 'bg-teal-600 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                                }`}
                              >
                                {idx === 0 ? 'Chuẩn' : `#${idx}`}
                              </button>
                            ))}
                          </div>
                        )}
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {paraWords}w
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setCollapsedParas((prev) => ({ ...prev, [para.id]: !isCollapsed }));
                          }}
                          className="rounded p-0.5 text-slate-400 hover:text-slate-700 dark:hover:text-white"
                          title={isCollapsed ? 'Mở đoạn' : 'Thu gọn đoạn'}
                        >
                          {isCollapsed ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronUp className="h-3.5 w-3.5" />}
                        </button>
                      </div>
                    </div>

                    {!isCollapsed && (
                      <div className="px-3 pb-3">
                        {/* In-place video-style muted scaffold directly above editable input (hidden in independent & exam mode) */}
                        {activeScaffold && !isExamMode && (
                          <div
                            data-testid={`para-scaffold-${para.id}`}
                            className="mb-2 select-none text-[13px] leading-relaxed text-slate-400 dark:text-slate-400"
                          >
                            {renderScaffoldTokens(activeScaffold)}
                          </div>
                        )}

                        {isActive ? (
                          <div className="border-l-2 border-rose-500 pl-2.5">
                            <textarea
                              data-testid={`para-textarea-${para.id}`}
                              value={paraVal}
                              onFocus={() => setActiveParaId(para.id)}
                              onCompositionStart={() => setIsComposing(true)}
                              onCompositionEnd={() => setIsComposing(false)}
                              onChange={(e) => handleParagraphChange(para.id, e.target.value)}
                              rows={para.paragraph_role?.includes('body') ? 5 : 3}
                              placeholder={
                                isExamMode
                                  ? `Nhập nội dung ${para.name_vi.toLowerCase()} tại đây...`
                                  : `Gõ câu văn của bạn vào đây dựa trên khung phía trên (chữ bạn gõ được tách riêng hoàn toàn khỏi mẫu)...`
                              }
                              className="w-full resize-y bg-transparent text-[14px] leading-relaxed text-slate-900 placeholder:text-slate-300 focus:outline-none dark:text-slate-50 dark:placeholder:text-slate-600"
                            />
                          </div>
                        ) : (
                          paraVal && (
                            <p className="border-l-2 border-slate-300 pl-2.5 text-[13px] leading-relaxed text-slate-700 dark:border-slate-700 dark:text-slate-200">
                              {paraVal}
                            </p>
                          )
                        )}
                      </div>
                    )}
                  </div>
                );
              })}

              <p className="text-[11px] text-slate-500">
                <Sparkles className="mr-1 inline h-3 w-3 text-teal-600" />
                {activeTemplate.disclaimer_vi}
              </p>
            </div>
          )}

          {/* MODE B: L1-L7 SENTENCE MASTERY DRILL */}
          {workspaceTab === 'memorize' && activeTemplate && !isExamMode && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center gap-1.5">
                  <span className="font-bold">Độ mờ gợi ý (L1→L7):</span>
                  {([1, 2, 3] as const).map((lvl) => (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => setDrillHintLevel(lvl)}
                      className={`rounded-lg px-2 py-1 font-bold ${
                        drillHintLevel === lvl ? 'bg-teal-600 text-white' : 'bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      {lvl === 1 ? 'Cấp 1 (Đủ)' : lvl === 2 ? 'Cấp 2 (Rút gọn)' : 'Cấp 3 (Tự nhớ)'}
                    </button>
                  ))}
                </div>
                <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200">
                  <input
                    type="checkbox"
                    checked={retryMistakesOnly}
                    onChange={(e) => setRetryMistakesOnly(e.target.checked)}
                  />
                  Chỉ ôn câu/ô chưa đạt ({drillResult ? drillResult.slots_checked.filter((s) => !s.passed).length : 0})
                </label>
              </div>

              {activeTemplate.paragraphs.map((p) => (
                <div key={p.id} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <div className="text-xs font-extrabold uppercase text-teal-700 dark:text-teal-300">{p.name_vi}</div>
                  {p.sentences.map((s) => (
                    <div key={s.id} className="space-y-2 text-xs">
                      <p className="font-semibold text-slate-600 dark:text-slate-300">{s.guidance_vi}</p>
                      <p className="rounded-lg bg-slate-50 p-2 font-mono text-[11px] dark:bg-slate-900">{s.pattern_en}</p>
                      {s.slots.map((sl) => {
                        const checked = drillResult?.slots_checked.find((x) => x.slot_id === sl.id);
                        if (retryMistakesOnly && checked?.passed) return null;
                        return (
                          <div key={sl.id} className="space-y-1">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-slate-700 dark:text-slate-200">{sl.label_vi}</span>
                              <button
                                type="button"
                                onClick={() => setDrillShownHints((prev) => ({ ...prev, [sl.id]: !prev[sl.id] }))}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-600"
                              >
                                <HelpCircle className="h-3 w-3" />
                                Gợi ý tại chỗ
                              </button>
                            </div>
                            <input
                              type="text"
                              value={drillValues[sl.id] || ''}
                              onChange={(e) => setDrillValues((prev) => ({ ...prev, [sl.id]: e.target.value }))}
                              placeholder={
                                drillHintLevel === 1 ? sl.hint_full : drillHintLevel === 2 ? sl.hint_partial : 'Nhập từ trí nhớ...'
                              }
                              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-teal-500 dark:border-slate-700 dark:bg-slate-900"
                            />
                            {drillShownHints[sl.id] && (
                              <p className="text-[11px] text-slate-500">
                                Gợi ý tương đương hợp lệ: {sl.suggestions.join(' / ')}
                              </p>
                            )}
                            {checked && (
                              <p className={`text-[11px] font-semibold ${checked.passed ? 'text-emerald-600' : 'text-rose-600'}`}>
                                {checked.passed ? '✓ Chấp nhận diễn đạt tương đương' : `✗ Cần chỉnh lại (${checked.sample_suggestions.join(' / ')})`}
                              </p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              ))}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleEvaluateDrill}
                  disabled={drillSubmitting}
                  className="rounded-xl bg-teal-600 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-teal-500"
                >
                  {drillSubmitting ? 'Đang chấm...' : 'Chấm cả bộ luyện nhớ'}
                </button>
                {drillResult && (
                  <span className="text-xs font-bold text-emerald-700 dark:text-emerald-300">
                    Band ước lượng bài ghép: {drillResult.rubric.overall_estimate}
                  </span>
                )}
              </div>
            </div>
          )}

          {/* MODE C: 40-DAY STRUCTURED PLAN */}
          {workspaceTab === 'plan40' && !isExamMode && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold">Kế hoạch chinh phục 17 dạng Writing trong 40 ngày (kèm lịch ôn SRS)</span>
              </div>
              <div className="grid max-h-[420px] grid-cols-1 gap-2 overflow-y-auto sm:grid-cols-2">
                {plan40Days.map((d) => (
                  <button
                    key={d.day}
                    type="button"
                    onClick={() => {
                      setSelectedId(d.template_id);
                      setWorkspaceTab('studio');
                    }}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-left text-xs hover:border-teal-500 dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div>
                      <div className="font-extrabold text-slate-900 dark:text-white">
                        Ngày {d.day} · {d.level_code} {d.srs_review_due ? '· SRS' : ''}
                      </div>
                      <div className="text-[11px] text-slate-600 dark:text-slate-300">{d.title_vi}</div>
                    </div>
                    <span className="font-mono text-[11px] text-teal-600">{d.estimated_minutes}p</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Evaluation Result & Rubric Evidence Panel */}
          {submitError && (
            <div className="mt-3 rounded-xl border border-rose-300 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
              {submitError}
            </div>
          )}

          {essayResult && (
            <div
              data-testid="studio-rubric-result"
              className="mt-4 space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-4 text-xs dark:border-emerald-800 dark:bg-emerald-950/30"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-extrabold text-emerald-800 dark:text-emerald-200">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>{essayResult.feedback_vi}</span>
                </div>
                <span className="rounded-full bg-emerald-600 px-3 py-0.5 font-mono text-xs font-extrabold text-white">
                  Band {essayResult.rubric.overall_estimate}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[
                  ['Task Achievement/Resp', essayResult.rubric.task_achievement],
                  ['Coherence & Cohesion', essayResult.rubric.coherence_cohesion],
                  ['Lexical Resource', essayResult.rubric.lexical_resource],
                  ['Grammar & Accuracy', essayResult.rubric.grammatical_range],
                ].map(([label, score]) => (
                  <div key={String(label)} className="rounded-xl bg-white p-2 text-center shadow-2xs dark:bg-slate-900">
                    <div className="text-[10px] font-semibold text-slate-500">{label}</div>
                    <div className="mt-0.5 font-mono text-sm font-extrabold text-slate-900 dark:text-white">{score}</div>
                  </div>
                ))}
              </div>

              {essayResult.evidence_items?.length > 0 && (
                <div className="space-y-1.5">
                  <p className="font-bold text-slate-800 dark:text-slate-100">Dẫn chứng trích từ bài viết & đề xuất sửa:</p>
                  {essayResult.evidence_items.map((ev, i) => (
                    <div
                      key={i}
                      className={`rounded-xl border p-2.5 ${
                        ev.kind === 'error'
                          ? 'border-rose-200 bg-white dark:border-rose-900 dark:bg-slate-900'
                          : ev.kind === 'style'
                            ? 'border-amber-200 bg-white dark:border-amber-900 dark:bg-slate-900'
                            : 'border-emerald-200 bg-white dark:border-emerald-900 dark:bg-slate-900'
                      }`}
                    >
                      <div className="flex flex-wrap items-center gap-2 font-bold">
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] dark:bg-slate-800">
                          {ev.criterion}
                        </span>
                        <span className="text-[11px] uppercase">
                          {ev.kind === 'error' ? 'Lỗi thực tế' : ev.kind === 'style' ? 'Gợi ý phong cách' : 'Điểm đạt'}
                        </span>
                        <span className="italic text-slate-500">“{ev.quote}”</span>
                      </div>
                      <p className="mt-1 text-slate-700 dark:text-slate-300">{ev.explanation_vi}</p>
                      <p className="mt-0.5 font-semibold text-teal-700 dark:text-teal-300">Đề xuất: {ev.suggestion}</p>
                    </div>
                  ))}
                </div>
              )}

              {onSendToRedPen && assembledUserEssay && (
                <button
                  type="button"
                  onClick={() => onSendToRedPen(activePromptText, assembledUserEssay)}
                  className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white dark:bg-teal-600"
                >
                  Mở trong AI Tutor Chấm Bút Đỏ
                </button>
              )}
            </div>
          )}
        </section>
      </div>

      {/* Preview Assembled Essay Modal */}
      {previewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-extrabold">Bài viết hoàn chỉnh của bạn ({userWordCount} từ)</h3>
              <button type="button" onClick={() => setPreviewOpen(false)} className="rounded-full p-1 hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed dark:border-slate-800 dark:bg-slate-950">
              {assembledUserEssay || 'Bạn chưa nhập nội dung đoạn nào.'}
            </div>
          </div>
        </div>
      )}

      {/* Confirm Submit Modal (Double-submit Guard) */}
      {submitConfirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-extrabold">Xác nhận nộp bài Writing?</h3>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
              Số từ hiện tại: <strong>{userWordCount}</strong>/{minWords} từ. Bản viết gốc của bạn sẽ được giữ nguyên cùng bảng chấm 4 tiêu chí IELTS.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSubmitConfirmOpen(false)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold"
              >
                Viết tiếp
              </button>
              <button
                type="button"
                data-testid="confirm-submit-essay-btn"
                onClick={handleSubmitEssay}
                className="rounded-xl bg-teal-600 px-3.5 py-1.5 text-xs font-extrabold text-white"
              >
                Xác nhận nộp & Chấm điểm
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirm Reset Modal (No silent deletion) */}
      {resetConfirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border border-rose-200 bg-white p-5 shadow-2xl dark:border-rose-900 dark:bg-slate-900">
            <div className="flex items-center gap-2 text-rose-600">
              <AlertTriangle className="h-4 w-4" />
              <h3 className="text-sm font-extrabold">Xác nhận xóa bản nháp bài hiện tại?</h3>
            </div>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
              Thao tác này chỉ xóa bản nháp của đề đang mở trên máy để bạn bắt đầu lại từ đầu. Dữ liệu tài khoản khác được bảo toàn.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setResetConfirmOpen(false)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleConfirmReset}
                className="rounded-xl bg-rose-600 px-3.5 py-1.5 text-xs font-extrabold text-white"
              >
                Xóa bản nháp này
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
export default GuidedWritingStudio;
