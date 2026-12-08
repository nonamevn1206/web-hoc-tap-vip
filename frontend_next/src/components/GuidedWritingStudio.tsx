import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCopy,
  Eye,
  EyeOff,
  Loader2,
  RotateCcw,
  Save,
  Send,
  Sparkles,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';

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
  guidance_vi: string;
  pattern_en: string;
  slots: GuidedSlot[];
}

interface GuidedParagraph {
  id: string;
  name_vi: string;
  sentences: GuidedSentence[];
}

export interface GuidedTemplateSpec {
  id: string;
  task: 'task1' | 'task2';
  essay_type: string;
  title_en: string;
  title_vi: string;
  sample_prompt: string;
  disclaimer_vi: string;
  paragraphs: GuidedParagraph[];
}

interface SlotCheckResult {
  slot_id: string;
  label_vi: string;
  user_value: string;
  passed: boolean;
  match_note: string;
  sample_suggestions: string[];
}

interface GrammarHighlight {
  start: number;
  end: number;
  original: string;
  category: string;
  suggestion: string;
  explanation_vi: string;
}

interface GuidedEvaluationResult {
  ok: boolean;
  template_id: string;
  task: 'task1' | 'task2';
  essay_type: string;
  hint_level: number;
  word_count: number;
  unique_words: number;
  slots_checked: SlotCheckResult[];
  assembled_paragraphs: string[];
  assembled_essay: string;
  grammar_highlights: GrammarHighlight[];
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

const DRAFT_STORAGE_KEY = 'zopa_guided_writing_drafts_v26';
const ERROR_LOG_STORAGE_KEY = 'zopa_guided_error_log_v26';

export interface GuidedWritingStudioProps {
  onSendToRedPen?: (prompt: string, essay: string) => void;
}

export const GuidedWritingStudio: React.FC<GuidedWritingStudioProps> = ({ onSendToRedPen }) => {
  const [templates, setTemplates] = useState<GuidedTemplateSpec[]>([]);
  const [taskFilter, setTaskFilter] = useState<'all' | 'task1' | 'task2'>('all');
  const [selectedId, setSelectedId] = useState<string>('t1_line');
  const [hintLevel, setHintLevel] = useState<1 | 2 | 3>(1);
  const [memorizeMode, setMemorizeMode] = useState<boolean>(false);
  const [retryMistakesOnly, setRetryMistakesOnly] = useState<boolean>(false);
  const [slotValuesByTpl, setSlotValuesByTpl] = useState<Record<string, Record<string, string>>>(() => {
    try {
      const raw = localStorage.getItem(DRAFT_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as Record<string, Record<string, string>>) : {};
    } catch {
      return {};
    }
  });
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
  const [lastSavedAt, setLastSavedAt] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [evalError, setEvalError] = useState<string>('');
  const [result, setResult] = useState<GuidedEvaluationResult | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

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
      .catch(() => {
        // Offline cached empty fallback handled gracefully
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [selectedId]);

  const visibleTemplates = useMemo(() => {
    if (taskFilter === 'all') return templates;
    return templates.filter((t) => t.task === taskFilter);
  }, [taskFilter, templates]);

  const activeTemplate = useMemo(
    () => templates.find((t) => t.id === selectedId) || visibleTemplates[0] || templates[0] || null,
    [selectedId, templates, visibleTemplates]
  );

  const currentSlots = useMemo(
    () => (activeTemplate ? slotValuesByTpl[activeTemplate.id] || {} : {}),
    [activeTemplate, slotValuesByTpl]
  );

  const updateSlotValue = useCallback(
    (slotId: string, val: string) => {
      if (!activeTemplate) return;
      setSlotValuesByTpl((prev) => {
        const next = {
          ...prev,
          [activeTemplate.id]: {
            ...(prev[activeTemplate.id] || {}),
            [slotId]: val,
          },
        };
        try {
          localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(next));
          setLastSavedAt(new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }));
        } catch {
          // ignore storage quota
        }
        return next;
      });
    },
    [activeTemplate]
  );

  const failedSlotIds = useMemo(() => {
    if (!result) return new Set<string>();
    return new Set(result.slots_checked.filter((s) => !s.passed).map((s) => s.slot_id));
  }, [result]);

  const assembledPreview = useMemo(() => {
    if (!activeTemplate) return '';
    return activeTemplate.paragraphs
      .map((p) =>
        p.sentences
          .map((sent) => {
            let line = sent.pattern_en;
            for (const sl of sent.slots) {
              const v = (currentSlots[sl.id] || '').trim();
              line = line.replace(`[[${sl.id}]]`, v || `[${sl.label_vi}]`);
            }
            return line;
          })
          .join(' ')
      )
      .join('\n\n');
  }, [activeTemplate, currentSlots]);

  const runEvaluate = async () => {
    if (!activeTemplate) return;
    setEvaluating(true);
    setEvalError('');
    try {
      const res = await apiPost<GuidedEvaluationResult>('/api/v26/writing/evaluate', {
        template_id: activeTemplate.id,
        slot_values: currentSlots,
        hint_level: hintLevel,
      });
      setResult(res);
      if (Array.isArray(res.error_log_items) && res.error_log_items.length > 0) {
        setErrorLog((prev) => {
          const added = res.error_log_items.map((it, idx) => ({
            id: `${Date.now()}-${idx}-${it.slot_id}`,
            templateId: activeTemplate.id,
            slotId: it.slot_id,
            original: it.original,
            hint: it.expected_hint,
            note: it.explanation_vi,
          }));
          const merged = [...added, ...prev].slice(0, 30);
          try {
            localStorage.setItem(ERROR_LOG_STORAGE_KEY, JSON.stringify(merged));
          } catch {
            // ignore
          }
          return merged;
        });
      }
    } catch (err) {
      setEvalError(err instanceof Error ? err.message : 'Không chấm được bài lúc này.');
    } finally {
      setEvaluating(false);
    }
  };

  if (loading && templates.length === 0) {
    return (
      <div className="zopa-card flex min-h-[220px] items-center justify-center gap-2 p-6 text-sm font-bold text-[var(--muted)]">
        <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
        <span>Đang tải 12 khung Guided Writing Template IELTS...</span>
      </div>
    );
  }

  return (
    <section data-testid="v26-guided-writing-studio" className="space-y-4">
      {/* Header & Template Filter */}
      <div className="zopa-card space-y-3 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base sm:text-lg font-black text-[var(--ink)]">
              <BookOpenCheck className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
              <span>Zopa Guided Writing Studio — 12 Dạng IELTS Task 1 &amp; 2</span>
            </h2>
            <p className="mt-0.5 text-xs text-[var(--muted)]">
              Luyện từng câu theo đoạn văn, giảm dần gợi ý 3 cấp độ, chấp nhận diễn đạt tương đương và tự ghép bài hoàn chỉnh.
            </p>
          </div>
          {lastSavedAt && (
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300/70 bg-emerald-50/90 px-2.5 py-1 text-[11px] font-bold text-emerald-700 dark:border-emerald-700/50 dark:bg-emerald-950/60 dark:text-emerald-300">
              <Save className="h-3 w-3" />
              <span>Đã tự lưu {lastSavedAt}</span>
            </span>
          )}
        </div>

        {/* Task Switcher + Template Strip */}
        <div className="flex flex-wrap items-center gap-2">
          {(['all', 'task1', 'task2'] as const).map((tf) => (
            <button
              key={tf}
              type="button"
              onClick={() => setTaskFilter(tf)}
              className={`min-h-[38px] rounded-full px-3.5 text-xs font-extrabold transition ${
                taskFilter === tf
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'border border-[var(--line)] bg-[var(--surface)] text-[var(--muted)]'
              }`}
            >
              {tf === 'all' ? 'Tất cả (12 dạng)' : tf === 'task1' ? 'Task 1 (7 dạng biểu đồ)' : 'Task 2 (5 dạng nghị luận)'}
            </button>
          ))}
        </div>

        <div className="zopa-scroll-x no-scrollbar gap-1.5 pb-1">
          {visibleTemplates.map((t) => {
            const active = activeTemplate?.id === t.id;
            return (
              <button
                key={t.id}
                type="button"
                data-testid={`guided-tpl-${t.id}`}
                onClick={() => {
                  setSelectedId(t.id);
                  setResult(null);
                  setRetryMistakesOnly(false);
                }}
                className={`shrink-0 rounded-xl border px-3 py-2 text-xs font-bold transition ${
                  active
                    ? 'border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-200'
                    : 'border-[var(--line)] bg-[var(--surface)] text-[var(--muted)]'
                }`}
              >
                {t.title_vi}
              </button>
            );
          })}
        </div>

        {/* Controls: 3-Level Progressive Hint Fading + Memorize Mode + Retry Errors */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-extrabold text-[var(--muted)]">Giảm dần gợi ý:</span>
            {([1, 2, 3] as const).map((lvl) => (
              <button
                key={lvl}
                type="button"
                data-testid={`guided-hint-lvl-${lvl}`}
                onClick={() => setHintLevel(lvl)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                  hintLevel === lvl
                    ? 'bg-sky-600 text-white'
                    : 'border border-[var(--line)] bg-[var(--bg)] text-[var(--muted)]'
                }`}
              >
                {lvl === 1 ? 'Cấp 1: Đầy đủ' : lvl === 2 ? 'Cấp 2: Rút gọn' : 'Cấp 3: Tự nhớ'}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setMemorizeMode((m) => !m)}
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] bg-[var(--bg)] px-2.5 py-1 text-[11px] font-bold text-[var(--ink)]"
            >
              {memorizeMode ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              <span>{memorizeMode ? 'Hiện lại mẫu câu' : 'Học thuộc khung'}</span>
            </button>

            {failedSlotIds.size > 0 && (
              <button
                type="button"
                onClick={() => setRetryMistakesOnly((r) => !r)}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                  retryMistakesOnly ? 'bg-amber-600 text-white' : 'border border-amber-400 text-amber-700 dark:text-amber-300'
                }`}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>{retryMistakesOnly ? 'Hiện tất cả ô' : `Luyện lại lỗi (${failedSlotIds.size})`}</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Main 2-column Interactive Studio */}
      {activeTemplate && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left 7 cols: Paragraph-by-Paragraph Interactive Editor */}
          <div className="space-y-3 lg:col-span-7">
            <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/70 p-3.5 text-xs dark:border-indigo-800/50 dark:bg-indigo-950/35">
              <div className="font-extrabold text-indigo-800 dark:text-indigo-200">Đề mẫu luyện tập ({activeTemplate.essay_type}):</div>
              <p className="mt-1 font-medium leading-relaxed text-[var(--ink)]">{activeTemplate.sample_prompt}</p>
            </div>

            {activeTemplate.paragraphs.map((para) => {
              const slotsInPara = para.sentences.flatMap((s) => s.slots);
              if (retryMistakesOnly && !slotsInPara.some((sl) => failedSlotIds.has(sl.id))) {
                return null;
              }
              return (
                <div key={para.id} className="zopa-card space-y-3 p-4">
                  <h3 className="text-xs sm:text-sm font-black text-indigo-700 dark:text-indigo-300">{para.name_vi}</h3>
                  {para.sentences.map((sent) => (
                    <div key={sent.id} className="space-y-2.5 rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                      <p className="text-xs font-semibold text-[var(--muted)]">{sent.guidance_vi}</p>
                      {!memorizeMode && (
                        <p className="rounded-lg bg-[var(--surface)] px-2.5 py-2 font-mono text-[11px] leading-relaxed text-[var(--ink)]">
                          {sent.pattern_en}
                        </p>
                      )}
                      <div className="space-y-2.5">
                        {sent.slots.map((sl) => {
                          if (retryMistakesOnly && !failedSlotIds.has(sl.id)) return null;
                          const val = currentSlots[sl.id] || '';
                          const check = result?.slots_checked.find((c) => c.slot_id === sl.id);
                          return (
                            <div key={sl.id} className="space-y-1.5">
                              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                                <label htmlFor={`slot-${sl.id}`} className="font-extrabold text-[var(--ink)]">
                                  {sl.label_vi}
                                </label>
                                {hintLevel === 1 && <span className="text-[var(--muted)]">{sl.hint_full}</span>}
                                {hintLevel === 2 && <span className="font-mono text-sky-600 dark:text-sky-400">{sl.hint_partial}</span>}
                                {hintLevel === 3 && <span className="text-amber-600 dark:text-amber-400">Chế độ tự nhớ (không gợi ý)</span>}
                              </div>

                              <input
                                id={`slot-${sl.id}`}
                                data-testid={`guided-slot-${sl.id}`}
                                type="text"
                                value={val}
                                onChange={(e) => updateSlotValue(sl.id, e.target.value)}
                                placeholder={hintLevel === 3 ? 'Tự nhập cụm từ tiếng Anh...' : `Gợi ý: ${sl.suggestions[0] || ''}`}
                                className="min-h-[40px] w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink)] outline-none focus:border-indigo-500"
                              />

                              {hintLevel === 1 && (
                                <div className="flex flex-wrap gap-1.5">
                                  {sl.suggestions.map((sg) => (
                                    <button
                                      key={sg}
                                      type="button"
                                      onClick={() => updateSlotValue(sl.id, sg)}
                                      className="rounded-full border border-indigo-300/70 bg-indigo-50/70 px-2.5 py-0.5 text-[10px] font-bold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-700/60 dark:bg-indigo-950/60 dark:text-indigo-200"
                                    >
                                      + {sg}
                                    </button>
                                  ))}
                                </div>
                              )}

                              {check && (
                                <div
                                  className={`flex items-center gap-1.5 text-[11px] font-bold ${
                                    check.passed ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                                  }`}
                                >
                                  {check.passed ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> : <AlertTriangle className="h-3.5 w-3.5 shrink-0" />}
                                  <span>
                                    {check.passed
                                      ? `Đạt — chấp nhận diễn đạt tương đương (${check.match_note})`
                                      : `Cần chỉnh lại hoặc chọn cụm chuẩn: ${check.sample_suggestions.join(' / ')}`}
                                  </span>
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              );
            })}

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                data-testid="guided-evaluate-btn"
                onClick={() => void runEvaluate()}
                disabled={evaluating}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-60"
              >
                {evaluating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                <span>Chấm 4 tiêu chí IELTS &amp; Highlight lỗi</span>
              </button>
            </div>
            {evalError && <p className="text-xs font-bold text-rose-600">{evalError}</p>}
          </div>

          {/* Right 5 cols: Assembled Essay + 4 IELTS Rubric Bars + Error Journal */}
          <div className="space-y-3 lg:col-span-5">
            <div className="zopa-card space-y-3 p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs sm:text-sm font-black text-[var(--ink)]">Bài hoàn chỉnh tự ghép</h3>
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard?.writeText(result?.assembled_essay || assembledPreview).catch(() => {});
                    setCopied(true);
                    setTimeout(() => setCopied(false), 1600);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--line)] px-2.5 py-1 text-[11px] font-bold text-[var(--ink)]"
                >
                  <ClipboardCopy className="h-3 w-3" />
                  <span>{copied ? 'Đã chép' : 'Sao chép'}</span>
                </button>
              </div>
              <pre className="max-h-[260px] overflow-y-auto whitespace-pre-wrap rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3 font-sans text-xs leading-relaxed text-[var(--ink)]">
                {result?.assembled_essay || assembledPreview}
              </pre>
              {onSendToRedPen && (
                <button
                  type="button"
                  onClick={() => onSendToRedPen(activeTemplate.sample_prompt, result?.assembled_essay || assembledPreview)}
                  className="inline-flex w-full min-h-[40px] items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-extrabold text-white hover:bg-emerald-500"
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>Chuyển sang AI Tutor &amp; Red-Pen sửa sâu</span>
                </button>
              )}
            </div>

            {result && (
              <div data-testid="guided-rubric-card" className="zopa-card space-y-2.5 p-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs sm:text-sm font-black text-[var(--ink)]">Chẩn đoán 4 tiêu chí IELTS</h3>
                  <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-xs font-black text-white">
                    Est. {result.rubric.overall_estimate.toFixed(1)}
                  </span>
                </div>
                {(
                  [
                    ['Task Achievement / Response', result.rubric.task_achievement],
                    ['Coherence & Cohesion', result.rubric.coherence_cohesion],
                    ['Lexical Resource', result.rubric.lexical_resource],
                    ['Grammatical Range & Accuracy', result.rubric.grammatical_range],
                  ] as const
                ).map(([label, score]) => (
                  <div key={label} className="space-y-1 text-[11px]">
                    <div className="flex justify-between font-bold text-[var(--ink)]">
                      <span>{label}</span>
                      <span>{score.toFixed(1)} / 9.0</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div className="h-full rounded-full bg-indigo-500" style={{ width: `${Math.min(100, (score / 9) * 100)}%` }} />
                    </div>
                  </div>
                ))}
                <p className="text-[11px] font-semibold text-[var(--muted)]">{result.feedback_vi}</p>
                <p className="rounded-lg bg-amber-50/80 p-2 text-[10px] font-semibold text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
                  {result.disclaimer_vi}
                </p>
                {result.grammar_highlights.length > 0 && (
                  <div className="space-y-1 border-t border-[var(--line)] pt-2">
                    <div className="text-[11px] font-extrabold text-rose-600">Highlight lỗi ngữ pháp / từ vựng:</div>
                    {result.grammar_highlights.map((gh, idx) => (
                      <div key={idx} className="rounded-lg bg-rose-50/80 px-2.5 py-1.5 text-[11px] text-rose-900 dark:bg-rose-950/40 dark:text-rose-200">
                        <span className="font-bold line-through">{gh.original}</span> →{' '}
                        <span className="font-bold text-emerald-700 dark:text-emerald-300">{gh.suggestion}</span> — {gh.explanation_vi}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {errorLog.length > 0 && (
              <div className="zopa-card space-y-2 p-4">
                <h3 className="text-xs font-black text-[var(--ink)]">Nhật ký lỗi Guided Studio ({errorLog.length})</h3>
                <div className="max-h-[160px] space-y-1.5 overflow-y-auto">
                  {errorLog.slice(0, 6).map((item) => (
                    <div key={item.id} className="rounded-lg border border-[var(--line)] bg-[var(--bg)] p-2 text-[11px]">
                      <div className="font-bold text-[var(--ink)]">{item.original} → {item.hint}</div>
                      <div className="text-[10px] text-[var(--muted)]">{item.note}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
};
