import React, { useMemo, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, LayoutGrid, Loader2, Save, Send } from 'lucide-react';
import type { ExamQuestion } from '../types';
import { GlassBottomSheet, GlassButton } from './glass';

export interface ExamPartGroup {
  key: string;
  label: string;
  indices: number[];
}

export interface ExamQuestionNavigatorSheetProps {
  questions: ExamQuestion[];
  activeQuestionIdx: number;
  partGroups?: ExamPartGroup[];
  activePartKey?: string;
  answers: Record<string, string>;
  flagged: Record<string, boolean>;
  resultMap: Map<string, { is_correct: boolean }>;
  submitted: boolean;
  submitting: boolean;
  lastSavedAt?: string;
  onSelectPart?: (partKey: string) => void;
  onSelectQuestion: (qIdx: number, partKey?: string) => void;
  onSubmit: () => void;
}

export const ExamQuestionNavigatorSheet: React.FC<ExamQuestionNavigatorSheetProps> = ({
  questions,
  activeQuestionIdx,
  partGroups,
  activePartKey,
  answers,
  flagged,
  resultMap,
  submitted,
  submitting,
  lastSavedAt,
  onSelectPart,
  onSelectQuestion,
  onSubmit,
}) => {
  const [sheetOpen, setSheetOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const groups: ExamPartGroup[] = useMemo(() => {
    if (partGroups && partGroups.length > 0) return partGroups;
    return [{ key: 'all', label: 'Tất cả câu hỏi', indices: questions.map((_, idx) => idx) }];
  }, [partGroups, questions]);

  const currentGroupKey = activePartKey || groups[0]?.key || 'all';
  const [sheetPartKey, setSheetPartKey] = useState<string>(currentGroupKey);

  const answeredCount = useMemo(
    () =>
      questions.filter((q, idx) => Boolean((answers[String(q?.id || `q${idx + 1}`)] || '').trim())).length,
    [questions, answers]
  );

  const openNavigatorSheet = () => {
    setSheetPartKey(currentGroupKey);
    setSheetOpen(true);
  };

  const renderQButton = (qIdx: number, grpKey?: string, mobileTile = false) => {
    const q = questions[qIdx];
    const qid = String(q?.id || `q${qIdx + 1}`);
    const isAns = Boolean((answers[qid] || '').trim());
    const isFlg = Boolean(flagged[qid]);
    const isCurrent = activeQuestionIdx === qIdx;
    const gr = resultMap.get(qid);

    let cls =
      'border-slate-200 bg-white text-slate-700 hover:border-sky-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300';
    if (gr) {
      cls = gr.is_correct
        ? 'border-emerald-600 bg-emerald-600 text-white'
        : 'border-rose-600 bg-rose-600 text-white';
    } else if (isFlg) {
      cls = 'border-amber-500 bg-amber-500 text-white';
    } else if (isAns) {
      cls = 'border-emerald-600 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200';
    }
    if (isCurrent) {
      cls += ' ring-2 ring-sky-600 border-sky-600 font-extrabold';
    }

    return (
      <button
        key={qid}
        type="button"
        onClick={() => {
          onSelectQuestion(qIdx, grpKey && grpKey !== 'all' ? grpKey : undefined);
          setSheetOpen(false);
        }}
        className={`relative rounded-lg border font-mono text-xs font-bold transition ${
          mobileTile ? 'min-h-[44px] w-full' : 'h-7 min-w-[1.75rem] px-1.5'
        } ${cls}`}
        title={`Câu ${qIdx + 1}${isFlg ? ' (Xem lại)' : isAns ? ' (Đã trả lời)' : ' (Chưa làm)'}`}
      >
        {qIdx + 1}
        {isAns && !gr && !isFlg && (
          <span className="absolute bottom-1 left-2 right-2 h-0.5 rounded-full bg-emerald-600" />
        )}
      </button>
    );
  };

  const activeSheetGroup = groups.find((g) => g.key === sheetPartKey) || groups[0];

  return (
    <>
      {/* MOBILE COMPACT BAR (< 1024px): Never fills screen with 40/200 grid */}
      <footer
        data-testid="mobile-exam-footer"
        className="sticky bottom-0 z-30 border-t border-slate-200 bg-white/95 px-2.5 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] shadow-lg lg:hidden dark:border-slate-800 dark:bg-slate-900/95"
      >
        <div className="mx-auto flex items-center justify-between gap-2">
          <button
            type="button"
            data-testid="mobile-qnav-open-btn"
            onClick={openNavigatorSheet}
            className="zopa-focus-ring inline-flex min-h-[48px] min-w-0 flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-slate-50 px-3 text-xs font-extrabold text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          >
            <LayoutGrid className="h-4 w-4 shrink-0 text-indigo-600 dark:text-sky-400" />
            <span className="truncate">
              Câu {activeQuestionIdx + 1}/{questions.length} · {answeredCount} làm
            </span>
          </button>

          {questions.length > 1 && (
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                disabled={activeQuestionIdx <= 0}
                onClick={() => onSelectQuestion(Math.max(0, activeQuestionIdx - 1))}
                aria-label="Câu trước"
                className="flex h-12 w-12 items-center justify-center rounded-xl border border-slate-300 bg-slate-100 text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                disabled={activeQuestionIdx >= questions.length - 1}
                onClick={() => onSelectQuestion(Math.min(questions.length - 1, activeQuestionIdx + 1))}
                aria-label="Câu tiếp theo"
                className="flex h-12 w-12 items-center justify-center rounded-xl border border-slate-300 bg-slate-100 text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}

          <button
            type="button"
            data-testid="mobile-exam-submit-btn"
            onClick={() => (submitted ? undefined : setConfirmOpen(true))}
            disabled={submitting || submitted}
            aria-label="Nộp bài thi"
            className="inline-flex min-h-[48px] shrink-0 items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 text-xs font-extrabold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : submitted ? (
              <Check className="h-4 w-4" />
            ) : (
              <Send className="h-4 w-4" />
            )}
            <span>{submitted ? 'Đã nộp' : 'Nộp bài'}</span>
          </button>
        </div>
      </footer>

      {/* DESKTOP COMPACT STICKY QUESTION NAVIGATOR (>= 1024px) */}
      <footer className="sticky bottom-0 z-30 hidden border-t border-slate-200 bg-white px-4 py-2 lg:block dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-1 flex-wrap items-center gap-x-4 gap-y-2 overflow-x-auto">
            {groups.map((grp) => {
              const isAct = grp.key === currentGroupKey || groups.length === 1;
              const grpAnswered = grp.indices.filter((qIdx) => {
                const qid = String(questions[qIdx]?.id || `q${qIdx + 1}`);
                return Boolean((answers[qid] || '').trim());
              }).length;

              if (!isAct && groups.length > 1) {
                return (
                  <button
                    key={grp.key}
                    type="button"
                    onClick={() => onSelectPart?.(grp.key)}
                    className="inline-flex items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <span className="font-extrabold">{grp.label}</span>
                    <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      {grpAnswered}/{grp.indices.length}
                    </span>
                  </button>
                );
              }

              return (
                <div key={grp.key} className="flex flex-wrap items-center gap-1.5">
                  {groups.length > 1 && (
                    <span className="mr-1 text-xs font-extrabold text-slate-900 dark:text-white">{grp.label}</span>
                  )}
                  {grp.indices.map((qIdx) => renderQButton(qIdx, grp.key, false))}
                </div>
              );
            })}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {lastSavedAt && !submitted && (
              <span className="hidden items-center gap-1 font-mono text-[11px] text-emerald-600 xl:inline-flex dark:text-emerald-400">
                <Save className="h-3 w-3" />
                Lưu {lastSavedAt}
              </span>
            )}

            {questions.length > 1 && (
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={activeQuestionIdx <= 0}
                  onClick={() => onSelectQuestion(Math.max(0, activeQuestionIdx - 1))}
                  aria-label="Câu trước"
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-300 bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={activeQuestionIdx >= questions.length - 1}
                  onClick={() => onSelectQuestion(Math.min(questions.length - 1, activeQuestionIdx + 1))}
                  aria-label="Câu tiếp theo"
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-300 bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
              {answeredCount}/{questions.length}
            </span>

            <button
              type="button"
              onClick={onSubmit}
              disabled={submitting || submitted}
              aria-label="Nộp bài thi"
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-slate-900 px-3.5 text-xs font-extrabold text-white hover:bg-indigo-600 disabled:opacity-50 dark:bg-indigo-600 dark:hover:bg-indigo-500"
            >
              {submitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : submitted ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <Send className="h-3.5 w-3.5" />
              )}
              <span>{submitted ? 'Đã nộp' : 'Nộp bài'}</span>
            </button>
          </div>
        </div>
      </footer>

      {/* Mobile Question Navigator Bottom Sheet */}
      <GlassBottomSheet
        open={sheetOpen}
        title={`Bảng câu hỏi (${answeredCount}/${questions.length} đã trả lời)`}
        onClose={() => setSheetOpen(false)}
      >
        <div className="space-y-3" data-testid="mobile-qnav-sheet-content">
          {groups.length > 1 && (
            <div className="zopa-scroll-x no-scrollbar gap-2 pb-1">
              {groups.map((grp) => {
                const isSel = grp.key === sheetPartKey;
                const grpAns = grp.indices.filter((qIdx) =>
                  Boolean((answers[String(questions[qIdx]?.id || `q${qIdx + 1}`)] || '').trim())
                ).length;
                return (
                  <button
                    key={grp.key}
                    type="button"
                    onClick={() => {
                      setSheetPartKey(grp.key);
                      onSelectPart?.(grp.key);
                    }}
                    className={`min-h-[40px] rounded-full border px-3.5 text-xs font-extrabold whitespace-nowrap ${
                      isSel
                        ? 'border-indigo-500 bg-indigo-600 text-white'
                        : 'border-slate-300 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {grp.label} ({grpAns}/{grp.indices.length})
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
            <span className="inline-flex items-center gap-1">
              <span className="h-3 w-3 rounded border-2 border-sky-600" /> Hiện tại
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-3 w-3 rounded border border-emerald-600 bg-emerald-100" /> Đã làm
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-3 w-3 rounded border border-amber-500 bg-amber-500" /> Xem lại
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-3 w-3 rounded border border-slate-300 bg-white" /> Chưa làm
            </span>
          </div>

          <div className="grid grid-cols-5 gap-2 sm:grid-cols-8">
            {(activeSheetGroup?.indices || []).map((qIdx) => renderQButton(qIdx, activeSheetGroup?.key, true))}
          </div>
        </div>
      </GlassBottomSheet>

      {/* Mobile Submit Confirmation Sheet */}
      <GlassBottomSheet open={confirmOpen} title="Xác nhận nộp bài" onClose={() => setConfirmOpen(false)}>
        <div className="space-y-4 py-1 text-sm">
          <p className="text-[var(--ink)]">
            Bạn đã trả lời <strong>{answeredCount}/{questions.length}</strong> câu hỏi.{' '}
            {questions.length - answeredCount > 0
              ? `Vẫn còn ${questions.length - answeredCount} câu chưa điền đáp án.`
              : 'Bạn đã hoàn thành tất cả câu hỏi.'}
          </p>
          <div className="flex items-center gap-2.5">
            <GlassButton
              variant="secondary"
              size="lg"
              className="flex-1"
              onClick={() => setConfirmOpen(false)}
            >
              Kiểm tra lại
            </GlassButton>
            <GlassButton
              variant="primary"
              size="lg"
              className="flex-1"
              onClick={() => {
                setConfirmOpen(false);
                onSubmit();
              }}
            >
              Xác nhận nộp
            </GlassButton>
          </div>
        </div>
      </GlassBottomSheet>
    </>
  );
};
