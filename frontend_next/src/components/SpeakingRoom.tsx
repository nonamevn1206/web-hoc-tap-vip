import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Mic,
  Pause,
  Play,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  Volume2,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { generateAttemptId } from '../lib/examDraftPersistence';
import { unifiedPlaybackCoordinator } from '../lib/mediaController';
import { zopaBus } from '../lib/zopaBus';
import { sanitizeExamText } from './ReadingWritingRoom';
import type { ExamDetail, ExamQuestion, SpeakingPhase } from '../types';

interface SpeakingRoomProps {
  exam: ExamDetail;
  onExit: () => void;
  onSubmitted?: () => void;
}

interface RecordedEntry {
  questionId: string;
  blobUrl: string;
  durationSec: number;
  transcript: string;
  aiReport?: {
    band_overall?: number;
    filler_count?: number;
    examiner_summary_vi?: string;
    tips_vi?: string[];
    upgraded_transcript?: string;
  };
}

const VU_BAR_COUNT = 20;

export const SpeakingRoom: React.FC<SpeakingRoomProps> = ({ exam: initialExam, onExit, onSubmitted }) => {
  const [liveExam, setLiveExam] = useState<ExamDetail | null>(null);
  const exam = liveExam && liveExam.id === initialExam.id ? liveExam : initialExam;
  const attemptIdRef = useRef<string>(generateAttemptId());
  const examType = String(exam.exam_type || '').toUpperCase();
  const isAptis = examType === 'APTIS';
  const isToeic = examType === 'TOEIC';
  const isCambridge = examType === 'CAMBRIDGE';
  const isIelts = examType === 'IELTS';

  const questions: ExamQuestion[] = useMemo(() => {
    if (Array.isArray(exam.questions) && exam.questions.length > 0) {
      return exam.questions;
    }
    const fallbackPrompt = String(
      exam.content?.prompt || (exam.content as { cue_card?: string })?.cue_card || exam.subtitle_vi || exam.title
    );
    return [
      {
        id: 'spk-1',
        number: 1,
        part: String(exam.content?.part || 'Part 2'),
        question: fallbackPrompt,
        prep_sec: isIelts ? 60 : 15,
        response_sec: isIelts ? 120 : 45,
      },
    ];
  }, [exam, isIelts]);

  const [speakingMode, setSpeakingMode] = useState<'strict' | 'practice'>('strict');
  const isStrictMode = speakingMode === 'strict';
  const cleanTitle = useMemo(() => sanitizeExamText(exam.title), [exam.title]);

  useEffect(() => {
    zopaBus.setStrictExam(isStrictMode);
    return () => {
      zopaBus.setStrictExam(false);
    };
  }, [isStrictMode]);

  const [phase, setPhase] = useState<SpeakingPhase>('READY');
  const [isPaused, setIsPaused] = useState<boolean>(false);
  const [qIdx, setQIdx] = useState<number>(0);
  const [prepLeft, setPrepLeft] = useState<number>(0);
  const [recordLeft, setRecordLeft] = useState<number>(0);
  const [vuLevels, setVuLevels] = useState<number[]>(() => Array(VU_BAR_COUNT).fill(0));
  const [micLevelPct, setMicLevelPct] = useState<number>(0);
  const [recordings, setRecordings] = useState<Record<string, RecordedEntry>>({});
  const [liveTranscript, setLiveTranscript] = useState<string>('');
  const [notesGrid, setNotesGrid] = useState<string[]>(['', '', '', '']);
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [isPlayingPrompt, setIsPlayingPrompt] = useState(false);
  const [aiEvaluating, setAiEvaluating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submittedOk, setSubmittedOk] = useState(false);

  useEffect(() => {
    if (submittedOk) return;
    if (speakingMode === 'practice' && (!liveExam || liveExam.exam_mode !== 'practice')) {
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
  }, [speakingMode, exam.id, liveExam, submittedOk]);

  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);
  const speechRecRef = useRef<unknown>(null);
  const recordStartMsRef = useRef<number>(0);
  const pausedRef = useRef<boolean>(false);
  const prepLeftRef = useRef<number>(0);
  const recordLeftRef = useRef<number>(0);
  const mountedRef = useRef<boolean>(true);
  const phaseRef = useRef<SpeakingPhase>('READY');
  const blobUrlsRef = useRef<string[]>([]);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    pausedRef.current = isPaused;
  }, [isPaused]);

  const currentQ = questions[qIdx] || questions[0];
  const currentQId = String(currentQ?.id || `spk-${qIdx + 1}`);
  const prepTotal = Number(
    currentQ?.prep_sec ?? (currentQ as { prep_seconds?: number })?.prep_seconds ?? (isIelts ? 60 : 15)
  );
  const recordTotal = Number(
    currentQ?.response_sec ??
      (currentQ as { response_seconds?: number })?.response_seconds ??
      (currentQ as { record_seconds?: number })?.record_seconds ??
      currentQ?.speak_sec ??
      45
  );

  const clearTimers = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
  }, []);

  const stopMediaHardware = useCallback(() => {
    clearTimers();
    setIsPaused(false);
    pausedRef.current = false;
    if (speechRecRef.current) {
      try {
        (speechRecRef.current as { stop: () => void }).stop();
      } catch {
        // ignore
      }
      speechRecRef.current = null;
    }
    if (recorderRef.current) {
      if (recorderRef.current.state !== 'inactive') {
        try {
          recorderRef.current.stop();
        } catch {
          // ignore
        }
      }
      recorderRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setVuLevels(Array(VU_BAR_COUNT).fill(0));
    setMicLevelPct(0);
  }, [clearTimers]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      stopMediaHardware();
      zopaAudio.stopAll();
      blobUrlsRef.current.forEach((u) => URL.revokeObjectURL(u));
      blobUrlsRef.current = [];
    };
  }, [stopMediaHardware]);

  const startVuMeter = (stream: MediaStream) => {
    try {
      const AC =
        window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AC) return;
      const ctx = new AC();
      audioCtxRef.current = ctx;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.65;
      ctx.createMediaStreamSource(stream).connect(analyser);

      const freqData = new Uint8Array(analyser.frequencyBinCount);
      const timeData = new Uint8Array(analyser.fftSize);

      const draw = () => {
        if (!mountedRef.current || phaseRef.current !== 'RECORDING') {
          setVuLevels(Array(VU_BAR_COUNT).fill(0));
          setMicLevelPct(0);
          return;
        }
        if (pausedRef.current) {
          setVuLevels(Array(VU_BAR_COUNT).fill(0));
          setMicLevelPct(0);
          rafRef.current = requestAnimationFrame(draw);
          return;
        }

        analyser.getByteTimeDomainData(timeData);
        let sumSq = 0;
        for (let i = 0; i < timeData.length; i++) {
          const norm = (timeData[i] - 128) / 128;
          sumSq += norm * norm;
        }
        const rms = Math.sqrt(sumSq / timeData.length);

        analyser.getByteFrequencyData(freqData);

        // Digital silence or near-zero noise floor must read exactly 0
        if (rms < 0.004) {
          setVuLevels(Array(VU_BAR_COUNT).fill(0));
          setMicLevelPct(0);
        } else {
          const bars: number[] = [];
          for (let i = 0; i < VU_BAR_COUNT; i++) {
            const val = freqData[i % freqData.length] || 0;
            const pct = val <= 2 ? 0 : Math.min(100, Math.round((val / 200) * 100));
            bars.push(pct);
          }
          setVuLevels(bars);
          setMicLevelPct(Math.min(100, Math.round(rms * 240)));
        }

        rafRef.current = requestAnimationFrame(draw);
      };
      draw();
    } catch {
      setVuLevels(Array(VU_BAR_COUNT).fill(0));
      setMicLevelPct(0);
    }
  };

  const beginRecordingPhase = useCallback(async () => {
    clearTimers();
    zopaAudio.stopAll();
    setErrorMessage('');
    setIsPaused(false);
    pausedRef.current = false;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setErrorMessage('Trình duyệt không hỗ trợ ghi âm MediaRecorder.');
      setPhase('ERROR');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mountedRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          chunksRef.current.push(ev.data);
        }
      };

      recorder.onerror = () => {
        stopMediaHardware();
        if (!mountedRef.current) return;
        setErrorMessage('Xảy ra lỗi phần cứng khi ghi âm từ micro.');
        setPhase('ERROR');
      };

      recorder.onstop = () => {
        const chunks = chunksRef.current.slice();
        const mime = recorder.mimeType || 'audio/webm';
        const dur = Math.max(1, Math.round((Date.now() - recordStartMsRef.current) / 1000));
        stopMediaHardware();
        if (!mountedRef.current) return;

        setPhase('PROCESSING');
        const blob = new Blob(chunks, { type: mime });
        if (!blob.size) {
          setErrorMessage('Không nhận được dữ liệu âm thanh từ micro. Vui lòng kiểm tra micro và thử lại.');
          setPhase('ERROR');
          return;
        }
        const blobUrl = URL.createObjectURL(blob);
        blobUrlsRef.current.push(blobUrl);

        setRecordings((prev) => ({
          ...prev,
          [currentQId]: {
            questionId: currentQId,
            blobUrl,
            durationSec: dur,
            transcript: liveTranscript.trim(),
          },
        }));
        setPhase('REVIEW');
      };

      // Optional live speech recognition for transcript capture
      const SR =
        (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
          .SpeechRecognition ||
        (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
      if (SR) {
        try {
          const rec = new SR() as {
            lang: string;
            continuous: boolean;
            interimResults: boolean;
            onresult: (ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
            start: () => void;
          };
          rec.lang = 'en-US';
          rec.continuous = true;
          rec.interimResults = true;
          rec.onresult = (ev) => {
            let txt = '';
            for (let i = 0; i < ev.results.length; i++) {
              txt += ev.results[i][0].transcript + ' ';
            }
            setLiveTranscript(txt.trim());
          };
          rec.start();
          speechRecRef.current = rec;
        } catch {
          // SpeechRecognition optional
        }
      }

      setPhase('RECORDING');
      phaseRef.current = 'RECORDING';
      recordStartMsRef.current = Date.now();
      recordLeftRef.current = recordTotal;
      setRecordLeft(recordTotal);
      recorder.start(250);
      startVuMeter(stream);

      timerRef.current = window.setInterval(() => {
        if (pausedRef.current) return;
        const nextLeft = Math.max(0, recordLeftRef.current - 1);
        recordLeftRef.current = nextLeft;
        setRecordLeft(nextLeft);
        if (nextLeft <= 0) {
          if (recorderRef.current && recorderRef.current.state === 'recording') {
            recorderRef.current.stop();
          }
        }
      }, 1000);
    } catch (err) {
      stopMediaHardware();
      const msg =
        err instanceof Error && err.name === 'NotAllowedError'
          ? 'Trình duyệt chưa cấp quyền truy cập micro. Hãy bật quyền micro trên thanh địa chỉ.'
          : err instanceof Error
            ? err.message
            : 'Không thể khởi động micro.';
      setErrorMessage(msg);
      setPhase('ERROR');
    }
  }, [clearTimers, currentQId, liveTranscript, recordTotal, stopMediaHardware]);

  const beginPreparingPhase = useCallback(() => {
    clearTimers();
    zopaAudio.stopAll();
    setErrorMessage('');
    setIsPaused(false);
    pausedRef.current = false;

    if (prepTotal <= 0) {
      void beginRecordingPhase();
      return;
    }

    setPhase('PREPARING');
    prepLeftRef.current = prepTotal;
    setPrepLeft(prepTotal);
    timerRef.current = window.setInterval(() => {
      if (pausedRef.current) return;
      const nextLeft = Math.max(0, prepLeftRef.current - 1);
      prepLeftRef.current = nextLeft;
      setPrepLeft(nextLeft);
      if (nextLeft <= 0) {
        clearTimers();
        void beginRecordingPhase();
      }
    }, 1000);
  }, [beginRecordingPhase, clearTimers, prepTotal]);

  const handleTogglePause = () => {
    if (isStrictMode) return;
    const nextPaused = !pausedRef.current;
    pausedRef.current = nextPaused;
    setIsPaused(nextPaused);
    if (recorderRef.current) {
      try {
        if (nextPaused && recorderRef.current.state === 'recording') {
          recorderRef.current.pause();
        } else if (!nextPaused && recorderRef.current.state === 'paused') {
          recorderRef.current.resume();
        }
      } catch {
        // Ignore browsers without MediaRecorder pause/resume
      }
    }
  };

  const handleStopRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop();
    } else {
      stopMediaHardware();
    }
  };

  const handlePlayPromptAudio = async () => {
    const partIdx = Number(currentQ?.part || currentQ?.task || qIdx + 1);
    const fallbackUrl = exam?.id ? `/api/exams/speaking-audio/${exam.id}?part=${partIdx}` : '';
    const audioUrl = String(currentQ?.audio || currentQ?.audio_url || fallbackUrl || '').trim();
    const promptTxt = sanitizeExamText(String(currentQ?.question || currentQ?.prompt || ''));
    unifiedPlaybackCoordinator.acquire('speaking-room');
    zopaAudio.stopAll();
    setIsPlayingPrompt(true);
    if (audioUrl) {
      await zopaAudio.playUrl(audioUrl, {
        onEnd: () => setIsPlayingPrompt(false),
        onError: () => {
          setIsPlayingPrompt(false);
          if (promptTxt) void zopaAudio.playTts(promptTxt, isToeic ? 'US' : 'UK', 1.0);
        },
      });
    } else if (promptTxt) {
      await zopaAudio.playTts(promptTxt, isToeic ? 'US' : 'UK', 1.0);
      setIsPlayingPrompt(false);
    } else {
      setIsPlayingPrompt(false);
    }
  };

  const handleAiFeedback = async () => {
    const entry = recordings[currentQId];
    const txt = (liveTranscript || entry?.transcript || '').trim();
    if (!txt) {
      setErrorMessage('Hãy nhập hoặc nói vài câu (Speech-to-Text) trước khi chấm AI.');
      return;
    }
    setAiEvaluating(true);
    setErrorMessage('');
    zopaBus.setAiState('thinking');
    try {
      const res = await apiPost<RecordedEntry['aiReport']>('/api/ai/evaluate', {
        mode: 'speaking',
        text: txt,
        part: String(currentQ?.part || 'Part 1'),
        prompt: sanitizeExamText(currentQ?.question || ''),
        duration_sec: entry?.durationSec || 30,
      });
      setRecordings((prev) => ({
        ...prev,
        [currentQId]: {
          ...(prev[currentQId] || { questionId: currentQId, blobUrl: '', durationSec: 30, transcript: txt }),
          transcript: txt,
          aiReport: res,
        },
      }));
      zopaBus.emitEvent('ai_reply', { examId: exam.id, qid: currentQId });
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Lỗi chấm AI Speaking.');
    } finally {
      setAiEvaluating(false);
      zopaBus.setAiState('idle');
    }
  };

  const handleJumpQuestion = (targetIdx: number) => {
    if (isStrictMode) return;
    if (targetIdx < 0 || targetIdx >= questions.length) return;
    stopMediaHardware();
    zopaAudio.stopAll();
    setQIdx(targetIdx);
    const targetId = String(questions[targetIdx]?.id || `spk-${targetIdx + 1}`);
    setLiveTranscript(recordings[targetId]?.transcript || '');
    setPhase(recordings[targetId] ? 'REVIEW' : 'READY');
  };

  const handleGoNextQuestion = () => {
    stopMediaHardware();
    zopaAudio.stopAll();
    if (qIdx < questions.length - 1) {
      const nextIdx = qIdx + 1;
      setQIdx(nextIdx);
      setLiveTranscript(recordings[String(questions[nextIdx]?.id || `spk-${nextIdx + 1}`)]?.transcript || '');
      setPhase('READY');
    } else {
      setPhase('COMPLETED');
    }
  };

  const handleSubmitAll = async () => {
    if (submitting || submittedOk) return;
    if (Object.keys(recordings).length === 0) {
      setErrorMessage('Bạn cần ghi âm ít nhất 1 câu trả lời trước khi nộp bài Speaking.');
      return;
    }
    setSubmitting(true);
    setErrorMessage('');
    try {
      const answersPayload: Record<string, string> = {};
      const notesArr: string[] = [];
      for (const [qid, rec] of Object.entries(recordings)) {
        answersPayload[qid] = rec.blobUrl ? `local-audio:${qid}:${rec.durationSec}s` : rec.transcript;
        if (rec.transcript) notesArr.push(`[${qid}] ${rec.transcript}`);
      }
      await apiPost(`/api/exams/${exam.id}/submit`, {
        answers: answersPayload,
        duration_sec: Object.values(recordings).reduce((sum, r) => sum + r.durationSec, 0),
        notes: notesArr.join('\n'),
        merged_exam_ids: [],
        subset_ids: [],
        attempt_id: attemptIdRef.current,
      });
      setSubmittedOk(true);
      zopaBus.emitEvent('lesson_complete', {
        examId: exam.id,
        examType,
        skill: 'speaking',
        recordedCount: Object.keys(recordings).length,
        totalQuestions: questions.length,
      });
      onSubmitted?.();
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không thể lưu kết quả Speaking.');
    } finally {
      setSubmitting(false);
    }
  };

  const activeEntry = recordings[currentQId];

  // Combine all scenario photos cleanly for side-by-side layout (Part 2 / Part 3)
  const scenarioPhotos = useMemo(() => {
    const list: Array<{ url: string; credit?: string; license?: string }> = [];
    const photos = (currentQ?.photos as Array<{ url: string; credit?: string; license?: string }> | undefined) || [];
    for (const p of photos) {
      if (p?.url) list.push(p);
    }
    if (Array.isArray(currentQ?.image_urls)) {
      for (const u of currentQ.image_urls as string[]) {
        if (u && !list.some((x) => x.url === u)) list.push({ url: u });
      }
    }
    if (currentQ?.image_url && !list.some((x) => x.url === String(currentQ.image_url))) {
      list.push({ url: String(currentQ.image_url) });
    }
    return list;
  }, [currentQ]);

  const ringSeconds = phase === 'PREPARING' ? prepLeft : phase === 'RECORDING' ? recordLeft : recordTotal;
  const ringTotal = phase === 'PREPARING' ? Math.max(1, prepTotal) : Math.max(1, recordTotal);
  const ringCircumference = 2 * Math.PI * 52;
  const ringOffset =
    phase === 'PREPARING' || phase === 'RECORDING'
      ? ringCircumference * (1 - ringSeconds / ringTotal)
      : 0;

  const primaryActionButton = () => {
    switch (phase) {
      case 'READY':
        return (
          <button
            type="button"
            onClick={beginPreparingPhase}
            className="inline-flex items-center gap-2 rounded-xl bg-[#e11d48] px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-[#be123c]"
          >
            <Mic className="h-4 w-4" />
            <span>{prepTotal > 0 ? `Bắt đầu chuẩn bị (${prepTotal}s)` : `Bắt đầu ghi âm (${recordTotal}s)`}</span>
          </button>
        );
      case 'PREPARING':
        return (
          <div className="flex flex-wrap items-center gap-2">
            {!isStrictMode && (
              <>
                <button
                  type="button"
                  onClick={() => void beginRecordingPhase()}
                  className="inline-flex items-center gap-2 rounded-xl bg-amber-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-amber-700"
                >
                  <Mic className="h-4 w-4" />
                  <span>Ghi âm ngay ({prepLeft}s)</span>
                </button>
                <button
                  type="button"
                  onClick={handleTogglePause}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                  <span>{isPaused ? 'Tiếp tục' : 'Tạm dừng'}</span>
                </button>
              </>
            )}
            {isStrictMode && (
              <span className="inline-flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-xs font-bold text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
                Đang chuẩn bị ({prepLeft}s) — Tự động chuyển sang ghi âm...
              </span>
            )}
          </div>
        );
      case 'RECORDING':
        return (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleStopRecording}
              className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-700"
            >
              <Square className="h-4 w-4 fill-current" />
              <span>Dừng &amp; Lưu bản ghi ({recordLeft}s)</span>
            </button>
            {!isStrictMode && (
              <button
                type="button"
                onClick={handleTogglePause}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                <span>{isPaused ? 'Tiếp tục' : 'Tạm dừng'}</span>
              </button>
            )}
          </div>
        );
      case 'PROCESSING':
        return (
          <button
            type="button"
            disabled
            className="inline-flex items-center gap-2 rounded-xl bg-slate-500 px-5 py-2.5 text-sm font-bold text-white opacity-80"
          >
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>Đang xử lý bản ghi...</span>
          </button>
        );
      case 'REVIEW':
        return (
          <button
            type="button"
            onClick={handleGoNextQuestion}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-emerald-700"
          >
            <span>{qIdx < questions.length - 1 ? 'Câu tiếp theo' : 'Hoàn thành bài thi'}</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        );
      case 'ERROR':
        return (
          <button
            type="button"
            onClick={() => {
              setErrorMessage('');
              setPhase('READY');
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-indigo-700"
          >
            <RotateCcw className="h-4 w-4" />
            <span>Thử lại</span>
          </button>
        );
      default:
        return null;
    }
  };

  return (
    <div className="space-y-4">
      {/* Crisp Distraction-Free Speaking Card tailored by Examination System */}
      <div className="surface-paper overflow-hidden rounded-2xl shadow-sm">
        {/* Top Header */}
        <div
          className={`flex flex-wrap items-center justify-between gap-3 px-5 py-3 ${
            isToeic ? 'bg-[#0f2347] text-white' : ''
          }`}
        >
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => {
                stopMediaHardware();
                zopaAudio.stopAll();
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

            {isAptis ? (
              <div className="flex items-center gap-2.5">
                <div className="grid grid-cols-2 gap-0.5" aria-hidden="true">
                  <span className="h-2 w-2 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                  <span className="h-2 w-2 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                  <span className="h-2 w-2 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                  <span className="h-2 w-2 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                </div>
                <span className="text-[10px] font-black uppercase leading-none tracking-tight text-[#1d2d5c] dark:text-slate-200">
                  BRITISH
                  <br />
                  COUNCIL
                </span>
                <span className="text-xl font-black tracking-tight text-[#e11d48]">Aptis</span>
              </div>
            ) : isToeic ? (
              <div className="flex items-center gap-2">
                <span className="rounded bg-white px-2 py-0.5 font-sans text-xs font-black tracking-tight text-[#0f2347]">
                  ETS · TOEIC
                </span>
                <span className="rounded-full border border-sky-300/30 bg-sky-400/15 px-2.5 py-0.5 text-[11px] font-bold text-sky-100">
                  Speaking &amp; Writing
                </span>
                <h1 className="max-w-md truncate text-sm font-bold text-white">{cleanTitle}</h1>
              </div>
            ) : isIelts ? (
              <div className="flex items-center gap-2">
                <span className="rounded bg-[#d11f35] px-2 py-0.5 font-sans text-xs font-black tracking-tight text-white">
                  IELTS
                </span>
                <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-extrabold text-blue-700 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300">
                  Speaking Interview
                </span>
                <h1 className="max-w-md truncate text-sm font-bold">{cleanTitle}</h1>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-rose-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                  {isCambridge ? 'Cambridge Speaking' : `${examType} Speaking`}
                </span>
                <h1 className="max-w-md truncate text-sm font-bold">{cleanTitle}</h1>
              </div>
            )}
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
              aria-label="Chế độ Speaking"
            >
              <button
                type="button"
                onClick={() => {
                  if (speakingMode !== 'strict') {
                    stopMediaHardware();
                    setSpeakingMode('strict');
                    if (phase !== 'COMPLETED') setPhase('READY');
                  }
                }}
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
                onClick={() => setSpeakingMode('practice')}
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

            <span
              className={`rounded-full border px-2.5 py-1 font-mono text-xs font-bold ${
                isToeic
                  ? 'border-white/20 bg-white/10 text-white'
                  : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              {qIdx + 1}/{questions.length}
            </span>
            <span
              className={`rounded-full px-2.5 py-1 font-mono text-[11px] font-extrabold uppercase ${
                phase === 'RECORDING'
                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : phase === 'PREPARING'
                    ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                    : phase === 'REVIEW' || phase === 'COMPLETED'
                      ? 'bg-sky-100 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300'
                      : phase === 'ERROR'
                        ? 'bg-rose-100 text-rose-700'
                        : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {phase}
            </span>
          </div>
        </div>

        {/* Distinct Board Accent Strip */}
        <div
          className={`h-1.5 w-full ${
            isAptis
              ? 'bg-[#e11d48]'
              : isToeic
                ? 'bg-[#0284c7]'
                : isIelts
                  ? 'bg-[#d11f35]'
                  : 'bg-rose-500'
          }`}
        />

        {phase === 'COMPLETED' ? (
          <div className="mx-auto max-w-3xl space-y-5 p-6">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-8 w-8 text-emerald-500" />
              <div>
                <h2 className="text-lg font-extrabold">
                  Hoàn tất bài thi Speaking ({Object.keys(recordings).length}/{questions.length} câu đã ghi)
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Nghe lại toàn bộ bản ghi âm bên dưới trước khi lưu kết quả vào hệ thống.
                </p>
              </div>
            </div>

            <div className="space-y-3">
              {questions.map((q, idx) => {
                const id = String(q.id || `spk-${idx + 1}`);
                const rec = recordings[id];
                return (
                  <div key={id} className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                    <div className="mb-2 flex items-center justify-between text-xs font-bold">
                      <span>
                        Câu {idx + 1} · {String(q.part || q.task_type || 'Task')}
                      </span>
                      <span className="font-mono text-slate-500">{rec ? `${rec.durationSec}s` : 'Chưa ghi'}</span>
                    </div>
                    <p className="mb-2 text-xs text-slate-600 dark:text-slate-400">{sanitizeExamText(q.question || '')}</p>
                    {rec?.blobUrl && <audio controls src={rec.blobUrl} className="h-9 w-full" />}
                  </div>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
              <button
                type="button"
                onClick={() => {
                  setQIdx(0);
                  setPhase('READY');
                  setSubmittedOk(false);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Luyện lại từ đầu</span>
              </button>
              <button
                type="button"
                disabled={submitting || submittedOk}
                onClick={handleSubmitAll}
                className="inline-flex items-center gap-2 rounded-xl bg-[#e11d48] px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-[#be123c] disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span>{submittedOk ? 'Đã lưu kết quả (+50 XP)' : 'Lưu kết quả bài thi'}</span>
              </button>
            </div>
          </div>
        ) : (
          <div className="p-5 sm:p-8">
            <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-12">
              {/* LEFT: Side-by-side Scenario Photos + Prompt Question */}
              <div className="space-y-5 lg:col-span-8">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#e11d48]">
                      {String(currentQ?.part || currentQ?.task_type || `Part ${qIdx + 1}`)}
                    </span>
                    <h2 className="text-sm font-bold text-slate-500 dark:text-slate-400">
                      {isAptis
                        ? `Chuẩn bị: ${prepTotal}s · Trả lời: ${recordTotal}s`
                        : isToeic
                          ? `TOEIC Speaking · Question ${currentQ?.display_number || currentQ?.number || qIdx + 1}`
                          : isCambridge
                            ? 'Cambridge Speaking Examiner Prompt'
                            : 'IELTS Speaking Cue Card'}
                    </h2>
                  </div>

                  <button
                    type="button"
                    onClick={() => void handlePlayPromptAudio()}
                    disabled={isPlayingPrompt}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 hover:border-slate-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <Volume2 className="h-3.5 w-3.5 text-[#e11d48]" />
                    <span>{isPlayingPrompt ? 'Đang đọc đề...' : 'Nghe câu hỏi'}</span>
                  </button>
                </div>

                {isAptis && (
                  <div className="flex flex-wrap gap-1.5" data-testid="aptis-speaking-part-strip">
                    {[
                      { num: 1, label: 'Part 1 · Personal' },
                      { num: 2, label: 'Part 2 · 1 Photo' },
                      { num: 3, label: 'Part 3 · 2 Photos' },
                      { num: 4, label: 'Part 4 · Abstract' },
                    ].map((pt) => {
                      const activePartStr = String(currentQ?.part || `Part ${qIdx + 1}`).toLowerCase();
                      const isPartActive = activePartStr.includes(String(pt.num)) || qIdx + 1 === pt.num;
                      return (
                        <button
                          key={pt.num}
                          type="button"
                          onClick={() => {
                            const targetIdx = questions.findIndex((qq) =>
                              String(qq?.part || '').toLowerCase().includes(String(pt.num))
                            );
                            const resolved = targetIdx >= 0 ? targetIdx : Math.min(questions.length - 1, pt.num - 1);
                            stopMediaHardware();
                            zopaAudio.stopAll();
                            setQIdx(resolved);
                            const targetId = String(questions[resolved]?.id || `spk-${resolved + 1}`);
                            setLiveTranscript(recordings[targetId]?.transcript || '');
                            setPhase(recordings[targetId] ? 'REVIEW' : 'READY');
                          }}
                          className={`rounded-md border px-2.5 py-1 text-[11px] font-bold transition ${
                            isPartActive
                              ? 'border-[#e11d48] bg-rose-50 text-[#be123c] dark:bg-rose-950/40 dark:text-rose-200'
                              : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                          }`}
                        >
                          {pt.label}
                        </button>
                      );
                    })}
                  </div>
                )}

                {/* Side-by-Side Scenario Photos (matching British Council Aptis Speaking screenshot) */}
                {scenarioPhotos.length > 0 && (
                  <div
                    className={`grid gap-3 ${
                      scenarioPhotos.length > 1 ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1 max-w-xl'
                    }`}
                  >
                    {scenarioPhotos.map((p, i) => (
                      <figure
                        key={i}
                        className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950"
                      >
                        <img
                          src={p.url}
                          alt={`Scenario visual ${i + 1}`}
                          onError={(e) => {
                            const img = e.currentTarget;
                            if (!img.dataset.fbDone) {
                              img.dataset.fbDone = '1';
                              img.src =
                                i % 2 === 1
                                  ? '/assets/v43-photos/greenhouse_plants.jpg'
                                  : '/assets/v43-photos/library_reading.jpg';
                            }
                          }}
                          className="h-56 w-full object-cover sm:h-64"
                        />
                        {(p.credit || p.license) && (
                          <figcaption className="px-2 py-1 font-mono text-[10px] text-slate-500">
                            {p.credit} {p.license ? `· ${p.license}` : ''}
                          </figcaption>
                        )}
                      </figure>
                    ))}
                  </div>
                )}

                {Boolean(currentQ?.simulation_note) && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
                    {sanitizeExamText(currentQ.simulation_note)}
                  </div>
                )}

                {/* Question Prompt directly underneath photos */}
                <p className="text-base font-semibold leading-relaxed text-slate-900 sm:text-lg dark:text-white">
                  {sanitizeExamText(currentQ?.question || currentQ?.prompt || '')}
                </p>

                {Boolean(currentQ?.passage) && (
                  <blockquote className="rounded-xl border border-slate-200 bg-slate-50 p-4 font-serif text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-200">
                    {sanitizeExamText(currentQ.passage)}
                  </blockquote>
                )}

                {Boolean(currentQ?.information) && (
                  <pre className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-200">
                    {sanitizeExamText(currentQ.information)}
                  </pre>
                )}

                {Boolean(currentQ?.schedule_html) && (
                  <div
                    className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-900 dark:border-slate-700"
                    dangerouslySetInnerHTML={{ __html: String(currentQ.schedule_html) }}
                  />
                )}

                {Boolean(exam.content?.visual_html) && (
                  <div
                    className="overflow-hidden rounded-xl border border-slate-200 bg-white p-2"
                    dangerouslySetInnerHTML={{ __html: String(exam.content.visual_html) }}
                  />
                )}

                {/* IELTS 4-corner cue card notes */}
                {isIelts && (
                  <div className="space-y-2 pt-1">
                    <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                      Sổ tay từ khóa chuẩn bị (4 góc Cue Card):
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {['1. Who / What...', '2. Where / When...', '3. Why / Details...', '4. Feeling / Idiom...'].map(
                        (ph, idx) => (
                          <input
                            key={ph}
                            type="text"
                            value={notesGrid[idx]}
                            onChange={(e) => {
                              const next = [...notesGrid];
                              next[idx] = e.target.value;
                              setNotesGrid(next);
                            }}
                            placeholder={ph}
                            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                          />
                        )
                      )}
                    </div>
                  </div>
                )}

                {/* Primary FSM Controls */}
                <div className="flex flex-wrap items-center gap-2.5 pt-2">
                  {primaryActionButton()}
                  {phase === 'REVIEW' && !isStrictMode && (
                    <button
                      type="button"
                      onClick={beginPreparingPhase}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      <span>Ghi lại</span>
                    </button>
                  )}
                </div>

                {errorMessage && (
                  <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{errorMessage}</span>
                  </div>
                )}

                {/* Playback in REVIEW state */}
                {phase === 'REVIEW' && activeEntry?.blobUrl && (
                  <div className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 dark:border-emerald-900/50 dark:bg-emerald-950/30">
                    <div className="flex items-center justify-between text-xs font-bold text-emerald-800 dark:text-emerald-200">
                      <span className="inline-flex items-center gap-1.5">
                        <Play className="h-3.5 w-3.5" />
                        Bản ghi của bạn ({activeEntry.durationSec}s)
                      </span>
                    </div>
                    <audio controls src={activeEntry.blobUrl} className="h-9 w-full" />
                  </div>
                )}
              </div>

              {/* RIGHT: Circular Microphone Countdown Ring + Real WebAudio AnalyserNode VU Meter */}
              <div className="flex flex-col items-center space-y-5 lg:col-span-4">
                {/* Circular Microphone Countdown Medallion (matching British Council Aptis) */}
                <div className="flex flex-col items-center space-y-2">
                  <div className="relative flex h-44 w-44 items-center justify-center rounded-full bg-slate-100 shadow-inner dark:bg-slate-800">
                    <svg className="h-40 w-40 -rotate-90" viewBox="0 0 120 120">
                      <circle
                        cx="60"
                        cy="60"
                        r="52"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="7"
                        className="text-slate-300 dark:text-slate-700"
                      />
                      <circle
                        cx="60"
                        cy="60"
                        r="52"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="7"
                        strokeDasharray={ringCircumference.toFixed(2)}
                        strokeDashoffset={ringOffset.toFixed(2)}
                        strokeLinecap="round"
                        className={
                          phase === 'RECORDING'
                            ? 'text-emerald-500'
                            : phase === 'PREPARING'
                              ? 'text-amber-500'
                              : phase === 'ERROR'
                                ? 'text-rose-500'
                                : 'text-slate-400'
                        }
                      />
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <Mic
                        className={`h-11 w-11 ${
                          phase === 'RECORDING'
                            ? 'text-slate-700 dark:text-slate-100'
                            : 'text-slate-500 dark:text-slate-300'
                        }`}
                      />
                      <span className="mt-1 font-mono text-2xl font-extrabold tabular-nums text-slate-800 dark:text-white">
                        {ringSeconds}
                      </span>
                    </div>
                  </div>
                  <div className="text-center text-xs font-bold text-slate-600 dark:text-slate-300">
                    {phase === 'READY' && 'Nhấn Bắt đầu để cấp quyền micro'}
                    {phase === 'PREPARING' && `Chuẩn bị · ${prepLeft}s`}
                    {phase === 'RECORDING' && (isPaused ? 'Đã tạm dừng ghi âm' : `Đang ghi âm · ${recordLeft}s`)}
                    {phase === 'PROCESSING' && 'Đang xử lý bản ghi...'}
                    {phase === 'REVIEW' && 'Đã lưu bản ghi'}
                    {phase === 'ERROR' && 'Lỗi thiết bị micro'}
                  </div>
                </div>

                {/* Real WebAudio AnalyserNode Mic Level Meter (silence reads 0%) */}
                <div className="w-full space-y-1.5 rounded-xl border border-slate-200 bg-slate-950 p-3.5 dark:border-slate-800">
                  <div className="flex items-center justify-between font-mono text-[11px] text-slate-400">
                    <span>Mức âm thanh Micro</span>
                    <span className={phase === 'RECORDING' && !isPaused ? 'text-emerald-400' : 'text-slate-500'}>
                      {micLevelPct}% · {phase === 'RECORDING' && !isPaused ? '● LIVE' : 'IDLE'}
                    </span>
                  </div>
                  <div className="flex h-10 items-end justify-between gap-1">
                    {vuLevels.map((lv, i) => (
                      <div
                        key={i}
                        style={{ height: `${lv}%` }}
                        className={`flex-1 rounded-sm ${
                          lv === 0
                            ? 'bg-slate-800'
                            : lv > 70
                              ? 'bg-amber-400'
                              : 'bg-emerald-400'
                        }`}
                      />
                    ))}
                  </div>
                </div>

                {/* Transcript & AI Feedback (Available in Practice Mode or after REVIEW/COMPLETED in Practice) */}
                {!isStrictMode && (
                  <div className="w-full space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
                    <label className="block text-xs font-bold text-slate-600 dark:text-slate-300">
                      Bản chép lời nói (Practice AI Feedback):
                    </label>
                    <textarea
                      rows={3}
                      value={liveTranscript}
                      onChange={(e) => setLiveTranscript(e.target.value)}
                      placeholder="Nội dung nói hoặc nhập để AI phân tích..."
                      className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                    />
                    <button
                      type="button"
                      onClick={() => void handleAiFeedback()}
                      disabled={aiEvaluating || !liveTranscript.trim()}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
                    >
                      {aiEvaluating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                      <span>Góp ý câu trả lời bằng AI</span>
                    </button>

                    {activeEntry?.aiReport && (
                      <div className="space-y-1.5 rounded-lg border border-emerald-200 bg-emerald-50/70 p-2.5 text-xs dark:border-emerald-900/50 dark:bg-emerald-950/30">
                        <div className="flex items-center justify-between font-bold text-emerald-800 dark:text-emerald-200">
                          <span>Nhận xét AI Examiner</span>
                          {activeEntry.aiReport.band_overall !== undefined && (
                            <span className="font-mono">Est. {activeEntry.aiReport.band_overall}</span>
                          )}
                        </div>
                        {activeEntry.aiReport.examiner_summary_vi && (
                          <p className="text-slate-700 dark:text-slate-200">{activeEntry.aiReport.examiner_summary_vi}</p>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Bottom Step Indicator Dots (matching British Council Aptis) */}
        {phase !== 'COMPLETED' && (
          <div className="border-t border-slate-200 bg-slate-50 px-5 py-3 text-center dark:border-slate-800 dark:bg-slate-950/60">
            <div className="mb-1.5 text-xs font-extrabold text-slate-800 dark:text-slate-200">
              {String(currentQ?.part || `Part ${qIdx + 1}`)}
            </div>
            <div className="flex items-center justify-center gap-2.5">
              {questions.map((q, idx) => {
                const id = String(q.id || `spk-${idx + 1}`);
                const isCurrent = idx === qIdx;
                const isDone = Boolean(recordings[id]);
                return (
                  <button
                    key={id}
                    type="button"
                    disabled={isStrictMode}
                    onClick={() => handleJumpQuestion(idx)}
                    aria-label={`Câu ${idx + 1}`}
                    className={`h-4 w-4 rounded-full border transition ${
                      isCurrent
                        ? 'border-sky-700 bg-sky-500 ring-2 ring-sky-200 dark:ring-sky-900'
                        : isDone
                          ? 'border-emerald-600 bg-emerald-500'
                          : 'border-slate-300 bg-slate-200 dark:border-slate-600 dark:bg-slate-700'
                    } ${isStrictMode ? 'cursor-default' : 'cursor-pointer hover:scale-110'}`}
                  />
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default SpeakingRoom;
