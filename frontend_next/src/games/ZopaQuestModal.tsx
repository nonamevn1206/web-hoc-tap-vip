import React, { useEffect, useState } from 'react';
import { CheckCircle2, HelpCircle, Sparkles, Volume2, X, XCircle } from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import type { ZopaLearningMode } from './zopaGameInput';

export interface ZopaQuestChallengeData {
  challenge_id: string;
  challenge_token: string;
  trigger: string;
  cefr: string;
  skill: string;
  prompt_en: string;
  context_vi: string;
  options: string[];
  tts_word?: string;
  source_provenance: string;
  reward_xp: number;
}

interface ZopaQuestModalProps {
  open: boolean;
  gameId: string;
  sessionToken: string;
  trigger: string;
  learningMode: ZopaLearningMode;
  accent: PreferredAccent;
  playtimeSec: number;
  actionsCount: number;
  canvasActive: boolean;
  onCloseAndResume: () => void;
  onRewardGranted: (newXp: number, awarded: number, message: string) => void;
}

export const ZopaQuestModal: React.FC<ZopaQuestModalProps> = ({
  open,
  gameId,
  sessionToken,
  trigger,
  learningMode,
  accent,
  playtimeSec,
  actionsCount,
  canvasActive,
  onCloseAndResume,
  onRewardGranted,
}) => {
  const [loading, setLoading] = useState(false);
  const [challenge, setChallenge] = useState<ZopaQuestChallengeData | null>(null);
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const [result, setResult] = useState<{
    correct: boolean;
    explanation_vi: string;
    correct_index: number;
    xp_awarded: number;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadChallenge = async () => {
    setLoading(true);
    setErrorMsg('');
    setSelectedIdx(null);
    setResult(null);
    try {
      const res = await apiGet<{ ok?: boolean; challenge?: ZopaQuestChallengeData }>(
        `/api/v25/gamehub/quest-challenge?game_id=${encodeURIComponent(gameId)}&trigger=${encodeURIComponent(trigger)}&mode=${encodeURIComponent(learningMode)}`
      );
      if (res.challenge) {
        setChallenge(res.challenge);
      } else {
        setErrorMsg('Không tải được thử thách tiếng Anh.');
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Lỗi tải câu hỏi.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      void loadChallenge();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, gameId, trigger, learningMode]);

  if (!open) return null;

  const handleSelectOption = async (idx: number) => {
    if (!challenge || submitting || result) return;
    setSelectedIdx(idx);
    setSubmitting(true);
    setErrorMsg('');
    try {
      const res = await apiPost<{
        ok?: boolean;
        correct: boolean;
        correct_index: number;
        explanation_vi: string;
        xp?: number;
        xp_awarded?: number;
      }>('/api/v25/gamehub/quest-challenge/verify', {
        game_id: gameId,
        challenge_id: challenge.challenge_id,
        challenge_token: challenge.challenge_token,
        session_token: sessionToken,
        event_id: `zq_${gameId}_${challenge.challenge_id}_${Date.now()}`,
        selected_index: idx,
        playtime_sec: playtimeSec,
        actions_count: actionsCount,
        canvas_active: canvasActive,
      });
      setResult({
        correct: Boolean(res.correct),
        explanation_vi: res.explanation_vi || '',
        correct_index: Number(res.correct_index ?? 0),
        xp_awarded: Number(res.xp_awarded ?? 0),
      });
      zopaBus.emitEvent(res.correct ? 'answer_correct' : 'answer_incorrect', {
        source: 'zopa_quest',
        gameId,
      });
      if (res.correct && Number(res.xp_awarded || 0) > 0) {
        onRewardGranted(
          Number(res.xp || 0),
          Number(res.xp_awarded || 0),
          `Đúng thử thách ZopaQuest! (+${res.xp_awarded} XP)`
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể xác thực đáp án.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="ZopaQuest English Challenge"
      data-testid="zopaquest-modal"
      className="fixed inset-0 z-[90] flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm"
    >
      <div className="w-full max-w-lg rounded-3xl border border-amber-400/35 bg-[#121724] p-5 text-slate-100 shadow-2xl">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-extrabold text-amber-300">
              <Sparkles className="h-3.5 w-3.5" />
              ZopaQuest · {challenge?.cefr || 'B1'}
            </span>
            <span className="rounded-full bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              {trigger}
            </span>
          </div>
          <button
            type="button"
            onClick={onCloseAndResume}
            data-testid="zopaquest-close-btn"
            aria-label="Đóng & Tiếp tục game"
            className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {loading ? (
          <div className="py-10 text-center text-sm text-slate-300">Đang chuẩn bị thử thách tiếng Anh...</div>
        ) : challenge ? (
          <div className="space-y-4">
            <div>
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-sky-300">
                  {challenge.context_vi}
                </p>
                {challenge.tts_word && (
                  <button
                    type="button"
                    onClick={() => void zopaAudio.playWord(challenge.tts_word!, accent === 'UK' ? 'UK' : 'US')}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-lg border border-sky-500/40 bg-sky-500/15 px-2.5 py-1 text-xs font-bold text-sky-200 hover:bg-sky-500/25"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    <span>Nghe phát âm</span>
                  </button>
                )}
              </div>
              <h3 className="mt-1.5 text-lg font-extrabold leading-snug text-amber-100">
                {challenge.prompt_en}
              </h3>
            </div>

            <div className="grid gap-2">
              {challenge.options.map((opt, idx) => {
                const isChosen = selectedIdx === idx;
                const isCorrectOpt = result && result.correct_index === idx;
                const isWrongChosen = result && !result.correct && isChosen;
                return (
                  <button
                    key={opt}
                    type="button"
                    disabled={submitting || Boolean(result)}
                    onClick={() => void handleSelectOption(idx)}
                    data-testid={`zopaquest-opt-${idx}`}
                    className={`flex min-h-[48px] items-center justify-between rounded-2xl border px-3.5 py-2.5 text-left text-sm font-semibold transition ${
                      isCorrectOpt
                        ? 'border-emerald-400 bg-emerald-600/25 text-emerald-100'
                        : isWrongChosen
                          ? 'border-rose-400 bg-rose-600/25 text-rose-100'
                          : 'border-slate-700 bg-slate-900/80 text-slate-100 hover:border-amber-400/70'
                    }`}
                  >
                    <span>
                      <strong className="mr-2 font-mono text-amber-300">
                        {String.fromCharCode(65 + idx)}.
                      </strong>
                      {opt}
                    </span>
                    {isCorrectOpt && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />}
                    {isWrongChosen && <XCircle className="h-4 w-4 shrink-0 text-rose-400" />}
                  </button>
                );
              })}
            </div>

            {errorMsg && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-3 py-2 text-xs text-rose-200">
                {errorMsg}
              </div>
            )}

            {result && (
              <div
                className={`rounded-2xl border p-3 text-xs leading-relaxed ${
                  result.correct
                    ? 'border-emerald-500/40 bg-emerald-950/35 text-emerald-100'
                    : 'border-amber-500/40 bg-amber-950/35 text-amber-100'
                }`}
              >
                <p className="font-bold">
                  {result.correct
                    ? `Chính xác! +${result.xp_awarded} XP thực chiến.`
                    : 'Chưa đúng — ghi nhớ giải thích nhé:'}
                </p>
                <p className="mt-1 text-slate-200">{result.explanation_vi}</p>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                <HelpCircle className="h-3.5 w-3.5" />
                {challenge.source_provenance}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void loadChallenge()}
                  className="min-h-[42px] rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-bold text-slate-200 hover:bg-slate-800"
                >
                  Câu khác
                </button>
                <button
                  type="button"
                  onClick={onCloseAndResume}
                  data-testid="zopaquest-resume-btn"
                  className="min-h-[42px] rounded-xl bg-emerald-600 px-4 py-1.5 text-xs font-extrabold text-white hover:bg-emerald-500"
                >
                  {result ? 'Tiếp tục chơi' : 'Bỏ qua & Chơi tiếp'}
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-3 py-6 text-center text-xs text-rose-300">
            <p>{errorMsg || 'Chưa tải được thử thách.'}</p>
            <button
              type="button"
              onClick={onCloseAndResume}
              className="rounded-xl bg-slate-800 px-4 py-2 font-bold text-white"
            >
              Quay lại game
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
