import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Flag,
  Headphones,
  Loader2,
  Pause,
  Play,
  RotateCcw,
  Save,
  Send,
  ShieldCheck,
  Volume2,
  X,
  XCircle,
  ZoomIn,
} from 'lucide-react';
import { zopaAudio } from '../lib/audio';
import { unifiedPlaybackCoordinator, type MediaPlaybackState } from '../lib/mediaController';
import { usePrefersReducedMotion } from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';
import { ExamQuestionNavigatorSheet } from './ExamQuestionNavigatorSheet';
import { resolveExamTierBadge, sanitizeExamText } from './ReadingWritingRoom';
import { apiGet, apiPost } from '../lib/api';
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
import type { AudioRecording, ExamDetail, ExamQuestion } from '../types';

interface ListeningRoomProps {
  exam: ExamDetail;
  onExit: () => void;
  onSubmitted?: () => void;
}

interface GradedItemResult {
  id: string;
  user_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation_vi?: string;
}

interface SubmitResponse {
  ok: boolean;
  score_raw: number | null;
  max_score: number | null;
  score_converted?: number | null;
  assessment_status?: string;
  item_results?: GradedItemResult[];
}

function classifyToeicPart(q: ExamQuestion, exam: ExamDetail): number {
  if (String(exam.exam_type || '').toUpperCase() !== 'TOEIC') return 0;
  const sk = String(exam.skill || '').toLowerCase();
  if (!sk.includes('listening') && sk !== 'mixed_full') return 0;
  const titleLow = String(exam.title || '').toLowerCase();
  const pLow = String(q.prompt || q.question || '').toLowerCase();
  const qPart = Number(q.part || 0);
  const opts = q.options || q.choices || [];
  if (
    qPart === 3 ||
    qPart === 4 ||
    pLow.includes('part 3') ||
    pLow.includes('part 4') ||
    /\btrack\s+\d/i.test(pLow) ||
    /part\s*3\s*[&,-]\s*4/i.test(titleLow)
  ) {
    return qPart === 4 || pLow.includes('part 4') ? 4 : 3;
  }
  if (
    qPart === 2 ||
    pLow.includes('part 2') ||
    pLow.includes('q-response') ||
    pLow.includes('question-response') ||
    (opts.length === 3 && qPart !== 3 && qPart !== 4)
  ) {
    return 2;
  }
  if (qPart === 1 || pLow.includes('part 1')) return 1;
  return 0;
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

function formatSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function normalizeRecordings(exam: ExamDetail): AudioRecording[] {
  const content = exam.content || {};
  const rawTranscript =
    content.transcript ||
    (content as { audio_script?: unknown; segments?: unknown }).audio_script ||
    (content as { segments?: unknown }).segments ||
    [];

  const transcriptTexts: string[] = Array.isArray(rawTranscript)
    ? rawTranscript.map((seg) =>
        typeof seg === 'string'
          ? sanitizeExamText(seg)
          : sanitizeExamText((seg as Record<string, unknown>)?.text || '')
      )
    : typeof rawTranscript === 'string' && rawTranscript.trim()
      ? [sanitizeExamText(rawTranscript)]
      : [];

  if (Array.isArray(content.recordings) && content.recordings.length > 0) {
    return content.recordings.map((r, idx) => {
      const ownText = sanitizeExamText(r.text || (r as { transcript?: string }).transcript || '');
      const fallbackText = transcriptTexts[idx] || transcriptTexts.join(' ');
      return {
        id: r.id ?? `rec-${idx + 1}`,
        task: r.task ?? r.part ?? idx + 1,
        part: r.part ?? r.task ?? idx + 1,
        number: r.number ?? idx + 1,
        title: sanitizeExamText(r.title || `Đoạn ${idx + 1}`),
        url: String(r.url || content.audio_url || ''),
        speaker: sanitizeExamText(r.speaker || `Speaker ${(idx % 2) + 1}`),
        text: ownText || fallbackText,
      };
    });
  }

  if (Array.isArray(rawTranscript) && rawTranscript.length > 0) {
    return rawTranscript.map((seg, idx) => {
      if (typeof seg === 'string') {
        return {
          id: `seg-${idx + 1}`,
          task: idx + 1,
          part: idx + 1,
          number: idx + 1,
          title: `Đoạn ${idx + 1}`,
          url: String(content.audio_url || ''),
          speaker: `Speaker ${(idx % 2) + 1}`,
          text: sanitizeExamText(seg),
        };
      }
      const s = seg as Record<string, unknown>;
      return {
        id: String(s.id ?? `seg-${idx + 1}`),
        task: (s.task ?? s.part ?? idx + 1) as string | number,
        part: (s.part ?? s.task ?? idx + 1) as string | number,
        number: (s.number ?? idx + 1) as string | number,
        title: sanitizeExamText(s.title || s.speaker || `Đoạn ${idx + 1}`),
        url: String(s.audio_url || s.url || content.audio_url || ''),
        speaker: sanitizeExamText(s.speaker || `Speaker ${(idx % 2) + 1}`),
        text: sanitizeExamText(s.text || ''),
      };
    });
  }

  if (typeof rawTranscript === 'string' && rawTranscript.trim()) {
    return [
      {
        id: 'transcript-main',
        task: 1,
        part: 1,
        number: 1,
        title: sanitizeExamText(exam.title) || 'Đoạn hội thoại chính',
        url: String(content.audio_url || ''),
        speaker: 'Audio Phòng Thi',
        text: sanitizeExamText(rawTranscript),
      },
    ];
  }

  if (typeof content.audio_url === 'string' && content.audio_url.trim()) {
    return [
      {
        id: 'main-audio',
        task: 1,
        part: 1,
        number: 1,
        title: sanitizeExamText(exam.title),
        url: content.audio_url.trim(),
        speaker: 'Audio Phòng Thi',
        text: '',
      },
    ];
  }

  const qTracks = (exam.questions || [])
    .map((q, idx) => {
      const qAudio = String(q.audio_url || '').trim();
      const qText = sanitizeExamText(q.transcript || q.question || q.prompt || '');
      if (!qAudio && !qText) return null;
      return {
        id: String(q.id || `q-rec-${idx + 1}`),
        task: q.task ?? q.part ?? idx + 1,
        part: q.part ?? q.task ?? idx + 1,
        number: idx + 1,
        title: `Câu ${idx + 1}`,
        url: qAudio,
        speaker: `Câu ${idx + 1}`,
        text: qText,
      } as AudioRecording;
    })
    .filter((item): item is AudioRecording => item !== null);

  return qTracks;
}

const PLAYBACK_SPEEDS = [0.75, 0.9, 1.0, 1.15, 1.25] as const;
const METER_BAR_WEIGHTS = [0.42, 0.78, 0.56, 0.94, 0.68, 0.88, 0.48, 0.96, 0.64, 0.82, 0.52, 0.74, 0.6, 0.4];

function cleanPromptText(raw: string): string {
  return sanitizeExamText(raw)
    .replace(/^\s*(?:Q(?:uestion)?\s*)?\d+\s*[.):\-]\s*/i, '')
    .trim();
}

export const ListeningRoom: React.FC<ListeningRoomProps> = ({ exam: initialExam, onExit, onSubmitted }) => {
  const [liveExam, setLiveExam] = useState<ExamDetail | null>(null);
  const exam = liveExam && liveExam.id === initialExam.id ? liveExam : initialExam;
  const reducedMotion = usePrefersReducedMotion();
  const examType = String(exam.exam_type || '').toUpperCase();
  const isToeic = examType === 'TOEIC';
  const isAptis = examType === 'APTIS';
  const isCambridge = examType === 'CAMBRIDGE';
  const isIelts = examType === 'IELTS';
  const renderer = String(exam.content?.renderer || '');
  const hasVerifiedStructureAudit = String((exam.content as Record<string, unknown> | undefined)?.audit_status || '') === 'auto_audited_structure_passed';
  const cleanTitle = useMemo(() => sanitizeExamText(exam.title), [exam.title]);
  const tierBadge = useMemo(() => resolveExamTierBadge(exam.completeness_tier), [exam.completeness_tier]);
  const cambridgeLevel = isCambridge ? resolveCambridgeLevelLabel(exam) : '';

  const recordings = useMemo(() => normalizeRecordings(exam), [exam]);
  const questions = useMemo(() => exam.questions || [], [exam.questions]);
  const verifiedQuestionCount = exam.question_count ?? questions.length;
  const maxPlays = isAptis ? 2 : Number(exam.content?.max_plays || 99);

  const draftStorageKey = makeExamDraftKey('ls', exam.id);
  const legacyDraftKey = makeLegacyExamDraftKey('ls', exam.id);
  const defaultDurationSec = Math.max(60, (exam.duration_mins || 30) * 60);
  const initialDraft = useMemo(
    () => loadExamDraft(draftStorageKey, legacyDraftKey),
    [draftStorageKey, legacyDraftKey]
  );
  const attemptIdRef = useRef<string>(initialDraft?.attemptId || generateAttemptId());

  const [examMode, setExamMode] = useState<'strict' | 'practice'>('strict');
  const [ieltsSoundCheckOpen, setIeltsSoundCheckOpen] = useState<boolean>(false);
  const [activeRecIdx, setActiveRecIdx] = useState<number>(0);
  const [activePartFilter, setActivePartFilter] = useState<number | string>(
    () => initialDraft?.activePartKey ?? 'all'
  );
  const [activeQuestionIdx, setActiveQuestionIdx] = useState<number>(
    () => initialDraft?.activeQuestionIdx ?? 0
  );
  const [conflictDraft, setConflictDraft] = useState<ExamDraftPayload | null>(null);
  const [playsMap, setPlaysMap] = useState<Record<string, number>>({});
  const [strictPlayedOnce, setStrictPlayedOnce] = useState(false);
  const [playbackRate, setPlaybackRate] = useState<number>(1.0);
  const [mediaState, setMediaState] = useState<MediaPlaybackState>('IDLE');
  const [isPlaying, setIsPlaying] = useState(false);
  const [narrationSource, setNarrationSource] = useState<'audio' | 'tts' | 'speech_synthesis'>('audio');
  const [meterTick, setMeterTick] = useState(0);
  const [audioProgress, setAudioProgress] = useState({ cur: 0, dur: 0 });
  const [audioError, setAudioError] = useState<string | null>(null);
  const [showTranscript, setShowTranscript] = useState(false);

  const [answers, setAnswers] = useState<Record<string, string>>(() => initialDraft?.answers || {});
  const [flagged, setFlagged] = useState<Record<string, boolean>>(() => initialDraft?.flagged || {});
  const [lastSavedAt, setLastSavedAt] = useState<string>('');
  const [zoomPhoto, setZoomPhoto] = useState<{ url: string; caption: string } | null>(null);
  const [remainingSec, setRemainingSec] = useState<number>(() =>
    initialDraft?.remainingSec !== undefined ? initialDraft.remainingSec : defaultDurationSec
  );
  const [elapsedSec, setElapsedSec] = useState<number>(() => initialDraft?.elapsedSec ?? 0);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<SubmitResponse | null>(null);

  const isStrictMode = examMode === 'strict';
  const isPracticeMode = examMode === 'practice';
  const isStrictToeic = isToeic && isStrictMode;
  const isPracticeToeic = isToeic && isPracticeMode;
  const playingFlagRef = useRef(false);
  const audioElRef = useRef<HTMLAudioElement | null>(null);
  const loadedRecKeyRef = useRef<string | null>(null);
  const audioCleanupRef = useRef<(() => void) | null>(null);
  const speechTimerRef = useRef<number | null>(null);
  const cardRefs = useRef<Record<string, HTMLDivElement | null>>({});

  const clearSpeechFallback = useCallback(() => {
    if (speechTimerRef.current !== null) {
      window.clearTimeout(speechTimerRef.current);
      speechTimerRef.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
  }, []);

  const detachAudioListeners = useCallback(() => {
    if (audioCleanupRef.current) {
      audioCleanupRef.current();
      audioCleanupRef.current = null;
    }
  }, []);

  useEffect(() => {
    const unregCoord = unifiedPlaybackCoordinator.register('listening-room', () => {
      const el = audioElRef.current;
      if (el && !el.paused) {
        try {
          el.pause();
        } catch {
          // ignore
        }
      }
      clearSpeechFallback();
      playingFlagRef.current = false;
      setIsPlaying(false);
      setMediaState('PAUSED');
    });
    return () => {
      unregCoord();
      detachAudioListeners();
    };
  }, [clearSpeechFallback, detachAudioListeners]);

  useEffect(() => {
    if (!isPlaying || reducedMotion) return;
    const id = window.setInterval(() => {
      setMeterTick((t) => (t + 1) % 100);
    }, 180);
    return () => window.clearInterval(id);
  }, [isPlaying, reducedMotion]);

  useEffect(() => {
    const el = audioElRef.current;
    if (el && isPlaying) {
      el.playbackRate = isStrictMode ? 1.0 : playbackRate;
    }
  }, [playbackRate, isStrictMode, isPlaying]);

  // Strict Exam Isolation + Practice payload hydration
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

  const lsSnapshotRef = useRef({
    answers,
    flagged,
    activeQuestionIdx,
    activePartKey: String(activePartFilter),
    remainingSec,
    elapsedSec,
  });
  lsSnapshotRef.current = {
    answers,
    flagged,
    activeQuestionIdx,
    activePartKey: String(activePartFilter),
    remainingSec,
    elapsedSec,
  };

  const flushLsDraftNow = useCallback(
    (overrides?: Partial<typeof lsSnapshotRef.current>) => {
      if (result) return;
      const snap = { ...lsSnapshotRef.current, ...overrides };
      lsSnapshotRef.current = snap;
      const hhmm = saveExamDraftSync(draftStorageKey, {
        attemptId: attemptIdRef.current,
        ...snap,
      });
      setLastSavedAt(hhmm);
    },
    [draftStorageKey, result]
  );

  useEffect(() => {
    if (result) return;
    const handleUnload = () => flushLsDraftNow();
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
  }, [draftStorageKey, flushLsDraftNow, result]);

  useEffect(() => {
    if (result) return;
    const timer = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
      setRemainingSec((prev) => {
        const nextRem = prev > 0 ? prev - 1 : 0;
        if (nextRem % 5 === 0) {
          flushLsDraftNow({ remainingSec: nextRem, elapsedSec: lsSnapshotRef.current.elapsedSec + 1 });
        }
        return nextRem;
      });
    }, 1000);
    return () => {
      window.clearInterval(timer);
      flushLsDraftNow();
      detachAudioListeners();
      loadedRecKeyRef.current = null;
      clearSpeechFallback();
      zopaAudio.stopAll();
    };
  }, [exam.id, result, flushLsDraftNow, clearSpeechFallback, detachAudioListeners]);

  // Group parts for Cambridge / Aptis
  const partTabs = useMemo<Array<string | number>>(() => {
    if (isCambridge && renderer === 'cambridge_listening') {
      return [1, 2, 3, 4, 5];
    }
    if (isAptis) {
      const tasks = Array.from(
        new Set(
          questions
            .map((q) => q.task ?? q.part)
            .filter((v): v is string | number => v !== undefined && v !== '')
        )
      );
      return tasks.length > 1 ? tasks : [];
    }
    return [];
  }, [isCambridge, isAptis, renderer, questions]);

  useEffect(() => {
    if (partTabs.length > 0 && activePartFilter === 'all') {
      setActivePartFilter(partTabs[0]);
    }
  }, [partTabs, activePartFilter]);

  const currentRec = recordings[activeRecIdx] || null;
  const preloadedUrlsRef = useRef<Set<string>>(new Set());

  // V25.5 Selective Preload: warm ONLY the next track (Range 0..65535) so part switches have zero gap without bloating RAM
  useEffect(() => {
    const nextRec = recordings[activeRecIdx + 1];
    const nextUrl = String(nextRec?.url || '').trim();
    if (!nextUrl || preloadedUrlsRef.current.has(nextUrl)) return;
    preloadedUrlsRef.current.add(nextUrl);
    const ctrl = new AbortController();
    void fetch(nextUrl, {
      headers: { Range: 'bytes=0-65535' },
      signal: ctrl.signal,
    }).catch(() => {});
    return () => ctrl.abort();
  }, [activeRecIdx, recordings]);

  const bindAudioElementLifecycle = useCallback(
    (el: HTMLAudioElement | null, recKey: string) => {
      detachAudioListeners();
      audioElRef.current = el;
      loadedRecKeyRef.current = el ? recKey : null;
      if (!el) return;
      const onPlaying = () => {
        playingFlagRef.current = true;
        setIsPlaying(true);
        setMediaState('PLAYING');
      };
      const onPause = () => {
        playingFlagRef.current = false;
        setIsPlaying(false);
        setMediaState(el.ended ? 'ENDED' : 'PAUSED');
      };
      const onWaiting = () => setMediaState('BUFFERING');
      const onSeeking = () => setMediaState('SEEKING');
      const onSeeked = () => {
        setAudioProgress({
          cur: Number(el.currentTime || 0),
          dur: Number.isFinite(el.duration) ? el.duration : 0,
        });
        setMediaState(el.paused ? 'PAUSED' : 'PLAYING');
      };
      const onTimeUpdate = () => {
        setAudioProgress({
          cur: Number(el.currentTime || 0),
          dur: Number.isFinite(el.duration) ? el.duration : 0,
        });
      };
      const onRateChange = () => {
        if (Number.isFinite(el.playbackRate) && el.playbackRate > 0) {
          setPlaybackRate(el.playbackRate);
        }
      };
      const onError = () => setMediaState('ERROR');

      el.addEventListener('playing', onPlaying);
      el.addEventListener('pause', onPause);
      el.addEventListener('waiting', onWaiting);
      el.addEventListener('seeking', onSeeking);
      el.addEventListener('seeked', onSeeked);
      el.addEventListener('timeupdate', onTimeUpdate);
      el.addEventListener('ratechange', onRateChange);
      el.addEventListener('error', onError);
      audioCleanupRef.current = () => {
        el.removeEventListener('playing', onPlaying);
        el.removeEventListener('pause', onPause);
        el.removeEventListener('waiting', onWaiting);
        el.removeEventListener('seeking', onSeeking);
        el.removeEventListener('seeked', onSeeked);
        el.removeEventListener('timeupdate', onTimeUpdate);
        el.removeEventListener('ratechange', onRateChange);
        el.removeEventListener('error', onError);
      };
    },
    [detachAudioListeners]
  );

  const playRecordingAt = async (idx: number, chainNext = false) => {
    if (!recordings.length) {
      setAudioError('Bài thi này chưa có tệp âm thanh hoặc kịch bản hội thoại.');
      return;
    }
    const targetIdx = Math.max(0, Math.min(recordings.length - 1, idx));
    const rec = recordings[targetIdx];
    const recKey = String(rec.id || targetIdx);
    const used = playsMap[recKey] || 0;

    if (isStrictToeic && strictPlayedOnce) {
      setAudioError('Chế độ Thi thật (Strict) chỉ phát Audio 1 lượt theo quy chế IIG. Chuyển sang Practice để nghe lại.');
      return;
    }
    if (isAptis && used >= maxPlays) {
      setAudioError(`Theo quy chế Aptis ESOL, đoạn nghe này chỉ được phát tối đa ${maxPlays} lượt (${used}/${maxPlays}).`);
      return;
    }

    unifiedPlaybackCoordinator.acquire('listening-room');
    zopaAudio.stopAll();
    if (!isStrictMode) {
      zopaBus.emitEvent('exam_listening_start', { examId: exam.id, part: targetIdx + 1 });
    }
    setActiveRecIdx(targetIdx);
    setAudioError(null);
    setMediaState('LOADING');
    setIsPlaying(true);
    playingFlagRef.current = true;

    setPlaysMap((prev) => ({ ...prev, [recKey]: (prev[recKey] || 0) + 1 }));

    const handleEnded = () => {
      clearSpeechFallback();
      loadedRecKeyRef.current = null;
      if (!playingFlagRef.current) return;
      if (chainNext && targetIdx < recordings.length - 1) {
        void playRecordingAt(targetIdx + 1, true);
      } else {
        if (isStrictToeic && targetIdx >= recordings.length - 1) {
          setStrictPlayedOnce(true);
        }
        playingFlagRef.current = false;
        setIsPlaying(false);
        setMediaState('ENDED');
      }
    };

    const handleErr = (msg: string) => {
      clearSpeechFallback();
      loadedRecKeyRef.current = null;
      playingFlagRef.current = false;
      setIsPlaying(false);
      setMediaState('ERROR');
      setAudioError(msg || 'Không thể phát tệp audio từ máy chủ.');
    };

    const playSpeechSynthesisFallback = (text: string): boolean => {
      const cleanNarration = sanitizeExamText(text).trim();
      if (!cleanNarration) return false;
      clearSpeechFallback();
      zopaAudio.stopAll();
      loadedRecKeyRef.current = null;

      const rate = isStrictMode ? 1.0 : playbackRate;
      const wordCount = Math.max(4, cleanNarration.split(/\s+/).length);
      const estDuration = Math.max(3, Math.round(wordCount / (2.35 * rate)));
      setNarrationSource('speech_synthesis');
      setAudioProgress({ cur: 0, dur: estDuration });
      setMediaState('PLAYING');

      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        try {
          const utt = new SpeechSynthesisUtterance(cleanNarration.slice(0, 1400));
          utt.lang = isToeic ? 'en-US' : 'en-GB';
          utt.rate = rate;
          utt.onboundary = (ev) => {
            if (playingFlagRef.current && cleanNarration.length > 0) {
              const frac = Math.min(1, Math.max(0, (ev.charIndex || 0) / cleanNarration.length));
              setAudioProgress({ cur: Number((frac * estDuration).toFixed(1)), dur: estDuration });
            }
          };
          utt.onend = () => {
            if (playingFlagRef.current) {
              setAudioProgress({ cur: estDuration, dur: estDuration });
              handleEnded();
            }
          };
          utt.onerror = () => {
            if (playingFlagRef.current) handleEnded();
          };
          window.speechSynthesis.speak(utt);
          return true;
        } catch {
          // fall through to timed playback completion guard
        }
      }

      speechTimerRef.current = window.setTimeout(() => {
        if (playingFlagRef.current) handleEnded();
      }, estDuration * 1000);
      return true;
    };

    clearSpeechFallback();
    const effRate = isStrictMode ? 1.0 : playbackRate;
    const url = String(rec.url || '').trim();
    if (url) {
      setNarrationSource('audio');
      const el = await zopaAudio.playUrl(url, {
        rate: effRate,
        onTime: (cur, dur) => setAudioProgress({ cur, dur }),
        onEnd: handleEnded,
        onError: (msg) => {
          if (rec.text && rec.text.trim()) {
            setNarrationSource('tts');
            void zopaAudio
              .playUrl(
                `/api/audio/tts?text=${encodeURIComponent(rec.text.slice(0, 780))}&accent=${targetIdx % 2 === 0 ? 'UK' : 'US'}&rate=0%25`,
                {
                  rate: effRate,
                  onTime: (cur, dur) => setAudioProgress({ cur, dur }),
                  onEnd: handleEnded,
                  onError: () => {
                    if (!playSpeechSynthesisFallback(rec.text || '')) handleErr(msg);
                  },
                }
              )
              .then((fallbackEl) => {
                bindAudioElementLifecycle(fallbackEl, recKey);
              });
          } else {
            handleErr(msg);
          }
        },
      });
      bindAudioElementLifecycle(el, recKey);
    } else if (rec.text && rec.text.trim()) {
      setNarrationSource('tts');
      const deltaPct = Math.round((effRate - 1.0) * 100);
      const rateParam = `${deltaPct >= 0 ? '+' : ''}${Math.max(-45, Math.min(60, deltaPct))}%`;
      const ttsUrl = `/api/audio/tts?text=${encodeURIComponent(rec.text.slice(0, 780))}&accent=${targetIdx % 2 === 0 ? 'UK' : 'US'}&rate=${encodeURIComponent(rateParam)}`;
      const el = await zopaAudio.playUrl(ttsUrl, {
        rate: 1.0,
        onTime: (cur, dur) => setAudioProgress({ cur, dur }),
        onEnd: handleEnded,
        onError: (msg) => {
          if (!playSpeechSynthesisFallback(rec.text || '')) handleErr(msg);
        },
      });
      bindAudioElementLifecycle(el, recKey);
    } else {
      handleErr('Audio không khả dụng cho đoạn này.');
    }
  };

  const handleTogglePlay = () => {
    const rec = recordings[activeRecIdx];
    const recKey = String(rec?.id || activeRecIdx);
    const el = audioElRef.current;

    if (isPlaying) {
      playingFlagRef.current = false;
      setIsPlaying(false);
      setMediaState('PAUSED');
      if (el && loadedRecKeyRef.current === recKey) {
        try {
          el.pause();
          return;
        } catch {
          // fallback below
        }
      }
      clearSpeechFallback();
      zopaAudio.stopAll();
      return;
    }

    // Genuine Resume when the active HTMLMediaElement was paused mid-track (preserves currentTime!)
    if (el && loadedRecKeyRef.current === recKey && !el.ended && el.src) {
      unifiedPlaybackCoordinator.acquire('listening-room');
      el.playbackRate = isStrictMode ? 1.0 : playbackRate;
      void el
        .play()
        .then(() => {
          playingFlagRef.current = true;
          setIsPlaying(true);
          setMediaState('PLAYING');
        })
        .catch(() => {
          void playRecordingAt(activeRecIdx, isToeic || (!isAptis && recordings.length > 1));
        });
      return;
    }

    void playRecordingAt(activeRecIdx, isToeic || (!isAptis && recordings.length > 1));
  };

  const handleRestartSection = () => {
    const rec = recordings[activeRecIdx];
    const recKey = String(rec?.id || activeRecIdx);
    const used = playsMap[recKey] || 0;
    if ((isStrictToeic && strictPlayedOnce) || (isAptis && used >= maxPlays)) {
      setAudioError('Đã đạt giới hạn lượt phát ở chế độ Thi thật (Strict).');
      return;
    }
    const el = audioElRef.current;
    if (el && loadedRecKeyRef.current === recKey && Number.isFinite(el.duration) && el.src) {
      el.currentTime = 0;
      setAudioProgress((prev) => ({ ...prev, cur: 0 }));
      void el.play().catch(() => {});
      playingFlagRef.current = true;
      setIsPlaying(true);
      setMediaState('PLAYING');
      return;
    }
    playingFlagRef.current = false;
    loadedRecKeyRef.current = null;
    clearSpeechFallback();
    zopaAudio.stopAll();
    setAudioProgress((prev) => ({ ...prev, cur: 0 }));
    void playRecordingAt(activeRecIdx, false);
  };

  const handleSeek = (nextSec: number) => {
    if (isStrictMode || isAptis) return;
    const el = audioElRef.current;
    if (el && Number.isFinite(el.duration) && el.duration > 0) {
      el.currentTime = Math.max(0, Math.min(el.duration, nextSec));
      setAudioProgress((prev) => ({ ...prev, cur: el.currentTime }));
    }
  };

  const handleSelectOption = (q: ExamQuestion, qid: string, val: string) => {
    if (result) return;
    const nextAnswers = { ...lsSnapshotRef.current.answers, [qid]: val };
    setAnswers(nextAnswers);
    flushLsDraftNow({ answers: nextAnswers });
    if (isPracticeMode) {
      const opts = (q.options || q.choices || []).map((o) => sanitizeExamText(o));
      const expectedRaw = sanitizeExamText(q.answer ?? q.correct_answer ?? '').trim();
      const idxCorrect =
        typeof q.answer_index === 'number' && opts[q.answer_index] !== undefined
          ? String(opts[q.answer_index]).trim()
          : '';
      const expected = expectedRaw || idxCorrect;
      if (expected) {
        const ok = val.trim().toLowerCase() === expected.toLowerCase();
        zopaBus.emitEvent(ok ? 'answer_correct' : 'answer_incorrect', { examId: exam.id, qid });
      }
    }
  };

  const handlePartTabSelect = (partVal: number | string) => {
    setActivePartFilter(partVal);
    const matchIdx = recordings.findIndex(
      (r) => String(r.task) === String(partVal) || String(r.part) === String(partVal)
    );
    if (matchIdx >= 0 && matchIdx !== activeRecIdx) {
      setActiveRecIdx(matchIdx);
    }
    const firstQ = questions.findIndex((q) => String(q.task ?? q.part) === String(partVal));
    if (firstQ >= 0) {
      setActiveQuestionIdx(firstQ);
    }
  };

  const scrollToQuestion = useCallback(
    (qIdx: number) => {
      const q = questions[qIdx];
      if (!q) return;
      if (partTabs.length > 0 && q.task !== undefined) {
        setActivePartFilter(q.task ?? q.part ?? 'all');
      }
      setActiveQuestionIdx(qIdx);
      const qid = String(q.id || `q${qIdx + 1}`);
      window.setTimeout(() => {
        cardRefs.current[qid]?.scrollIntoView({ behavior: 'auto', block: 'center' });
      }, 20);
    },
    [partTabs.length, questions]
  );

  const handleSubmit = async () => {
    if (submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    zopaAudio.stopAll();
    playingFlagRef.current = false;
    setIsPlaying(false);
    try {
      const res = await apiPost<SubmitResponse>(`/api/exams/${exam.id}/submit`, {
        answers,
        duration_sec: elapsedSec,
        notes: '',
        merged_exam_ids: [],
        subset_ids: [],
        attempt_id: attemptIdRef.current,
      });
      setResult(res);
      setConflictDraft(null);
      clearExamDraft(draftStorageKey, legacyDraftKey);
      zopaBus.emitEvent('lesson_complete', {
        examId: exam.id,
        examType,
        skill: 'listening',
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

  const answeredCount = questions.filter((q, idx) => {
    const qid = String(q.id || `q${idx + 1}`);
    return Boolean((answers[qid] || '').trim());
  }).length;

  const resultMap = useMemo(() => {
    const map = new Map<string, GradedItemResult>();
    for (const item of result?.item_results || []) {
      map.set(String(item.id), item);
    }
    return map;
  }, [result]);

  const visibleQuestions = useMemo(() => {
    if (activePartFilter === 'all' || partTabs.length === 0) {
      return questions.map((q, idx) => ({ q, idx }));
    }
    return questions
      .map((q, idx) => ({ q, idx }))
      .filter(({ q }) => String(q.task ?? q.part) === String(activePartFilter));
  }, [questions, activePartFilter, partTabs.length]);

  let lastRenderedToeicPart = 0;

  return (
    <div className="space-y-4 pb-20">
      {/* Compact Sticky Listening Header Bar tailored by Exam System */}
      <div
        className={`sticky top-0 z-20 overflow-hidden rounded-2xl border shadow-sm ${
          isToeic
            ? 'border-[#1d3b6e] bg-[#0f2347] text-white'
            : 'border-slate-200/90 bg-white/95 text-slate-900 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/95 dark:text-slate-100'
        }`}
      >
        <div className="px-4 py-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  zopaAudio.stopAll();
                  zopaBus.setStrictExam(false);
                  onExit();
                }}
                className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1.5 text-xs font-bold ${
                  isToeic
                    ? 'border-white/25 bg-white/10 text-white hover:bg-white/20'
                    : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Thoát</span>
              </button>

              {isToeic ? (
                <>
                  <span className="rounded bg-white px-2 py-0.5 font-sans text-xs font-black tracking-tight text-[#0f2347]">
                    ETS · TOEIC
                  </span>
                  <span className="rounded-full border border-sky-300/30 bg-sky-400/15 px-2.5 py-0.5 text-[11px] font-bold text-sky-100">
                    Listening (Part 1–4)
                  </span>
                </>
              ) : isIelts ? (
                <span className="rounded bg-[#d11f35] px-2 py-0.5 font-sans text-xs font-black tracking-tight text-white">
                  IELTS Listening
                </span>
              ) : isAptis ? (
                <div className="flex items-center gap-2">
                  <div className="grid grid-cols-2 gap-0.5" aria-hidden="true">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1d2d5c] dark:bg-indigo-400" />
                  </div>
                  <span className="text-sm font-black tracking-tight text-[#e11d48]">Aptis Listening</span>
                </div>
              ) : (
                <span className="rounded-md bg-rose-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                  {isCambridge ? `${cambridgeLevel} Listening` : `${examType} Listening`}
                </span>
              )}

              <h1 className="max-w-[240px] truncate text-sm font-bold sm:max-w-md">{cleanTitle}</h1>
              <span className={`hidden rounded-full px-2 py-0.5 text-[10px] font-bold sm:inline-flex ${tierBadge.cls}`}>
                {tierBadge.label}
              </span>
              <span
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
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 font-mono text-xs font-bold ${
                  isToeic
                    ? 'bg-white/15 text-amber-200'
                    : 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                }`}
              >
                <Clock className="h-3.5 w-3.5" />
                {formatSec(remainingSec)}
              </span>

              <div
                className={`inline-flex rounded-xl border p-0.5 text-[11px] font-bold ${
                  isToeic
                    ? 'border-white/20 bg-white/10'
                    : 'border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-800'
                }`}
                role="group"
                aria-label="Chế độ Listening"
              >
                <button
                  type="button"
                  onClick={() => {
                    if (!isStrictMode) {
                      zopaAudio.stopAll();
                      setIsPlaying(false);
                      setShowTranscript(false);
                      setPlaybackRate(1.0);
                      setExamMode('strict');
                    }
                  }}
                  className={`rounded-lg px-2.5 py-1 transition ${
                    isStrictMode
                      ? isToeic
                        ? 'bg-white text-[#0f2347] shadow-sm'
                        : 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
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
                  className={`rounded-lg px-2.5 py-1 transition ${
                    isPracticeMode
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : isToeic
                        ? 'text-sky-100 hover:text-white'
                        : 'text-slate-600 hover:text-slate-900 dark:text-slate-300'
                  }`}
                >
                  Luyện tập (Practice)
                </button>
              </div>

              {isIelts && (
                <button
                  type="button"
                  onClick={() => setIeltsSoundCheckOpen(true)}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <Headphones className="h-3.5 w-3.5 text-indigo-500" />
                  <span>Kiểm tra tai nghe</span>
                </button>
              )}
            </div>
          </div>

          {/* Compact Audio Control Strip */}
          <div
            className={`mt-2 flex flex-wrap items-center justify-between gap-2 border-t pt-2 ${
              isToeic ? 'border-white/15' : 'border-slate-200/70 dark:border-slate-800'
            }`}
          >
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleTogglePlay}
                disabled={
                  !recordings.length ||
                  (isStrictToeic && strictPlayedOnce && !isPlaying) ||
                  (isAptis && (playsMap[String(currentRec?.id || activeRecIdx)] || 0) >= maxPlays && !isPlaying)
                }
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-3.5 py-1.5 text-xs font-bold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
              >
                {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                <span>
                  {isPlaying
                    ? 'Tạm dừng'
                    : isStrictToeic && strictPlayedOnce
                      ? 'Đã phát (1/1)'
                      : isAptis
                        ? (playsMap[String(currentRec?.id || activeRecIdx)] || 0) >= maxPlays
                          ? `Đã hết (${maxPlays}/${maxPlays})`
                          : `Phát Recording (${playsMap[String(currentRec?.id || activeRecIdx)] || 0}/${maxPlays})`
                        : 'Phát Audio'}
                </span>
              </button>

              {!isStrictMode && recordings.length > 1 && (
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => void playRecordingAt(activeRecIdx - 1, false)}
                    disabled={activeRecIdx === 0}
                    className={`rounded-lg border px-2 py-1 text-xs font-bold disabled:opacity-40 ${
                      isToeic
                        ? 'border-white/25 bg-white/10 text-white'
                        : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    ← Đoạn trước
                  </button>
                  <button
                    type="button"
                    onClick={() => void playRecordingAt(activeRecIdx + 1, false)}
                    disabled={activeRecIdx >= recordings.length - 1}
                    className={`rounded-lg border px-2 py-1 text-xs font-bold disabled:opacity-40 ${
                      isToeic
                        ? 'border-white/25 bg-white/10 text-white'
                        : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    Đoạn sau →
                  </button>
                </div>
              )}

              {!isStrictMode && !isAptis && audioProgress.dur > 0 && (
                <input
                  type="range"
                  min={0}
                  max={Math.max(1, audioProgress.dur)}
                  step={0.5}
                  value={Math.min(audioProgress.cur, audioProgress.dur)}
                  onChange={(e) => handleSeek(Number(e.target.value))}
                  aria-label="Tua âm thanh"
                  className="h-1.5 w-28 cursor-pointer accent-indigo-600 sm:w-40"
                />
              )}

              <span className={`font-mono text-[11px] ${isToeic ? 'text-sky-200' : 'text-slate-500 dark:text-slate-400'}`}>
                {recordings.length ? `Track ${activeRecIdx + 1}/${recordings.length}` : 'Không có track'}
                {audioProgress.dur > 0 ? ` · ${formatSec(audioProgress.cur)} / ${formatSec(audioProgress.dur)}` : ''}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {!isStrictMode && (
                <>
                  <select
                    value={String(playbackRate)}
                    onChange={(e) => setPlaybackRate(Number(e.target.value))}
                    aria-label="Tốc độ phát"
                    className={`rounded-lg border px-2 py-1 font-mono text-xs font-semibold ${
                      isToeic
                        ? 'border-white/25 bg-[#163161] text-white'
                        : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {PLAYBACK_SPEEDS.map((sp) => (
                      <option key={sp} value={String(sp)}>
                        {sp.toFixed(sp === 1 || sp === 0.9 ? 1 : 2)}x
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => setShowTranscript((prev) => !prev)}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-bold ${
                      isToeic
                        ? 'border-white/25 bg-white/10 text-white hover:bg-white/20'
                        : 'border-slate-200 bg-slate-50 text-indigo-600 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-indigo-400'
                    }`}
                  >
                    {showTranscript ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    <span>{showTranscript ? 'Ẩn Transcript' : 'Xem Transcript'}</span>
                  </button>
                </>
              )}

              {isAptis && (
                <span className="inline-flex items-center gap-1 rounded-full bg-violet-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-violet-700 dark:bg-violet-950/50 dark:text-violet-300">
                  <ShieldCheck className="h-3 w-3" />
                  Tối đa {maxPlays} lượt/đoạn
                </span>
              )}
            </div>
          </div>

          {audioError && (
            <div className="mt-2 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{audioError}</span>
            </div>
          )}
        </div>
        {isAptis && <div className="h-1 w-full bg-[#e11d48]" />}
      </div>

      {/* IELTS Audio Check Modal */}
      {ieltsSoundCheckOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-6 text-center text-white shadow-2xl">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-indigo-500/20 text-indigo-300">
              <Headphones className="h-7 w-7" />
            </div>
            <h3 className="text-base font-bold">IELTS Listening Audio Check</h3>
            <p className="text-xs text-slate-300">
              Nếu bạn nghe rõ âm thanh mẫu, hãy bấm nút bên dưới để tiếp tục bài thi Listening.
            </p>
            <div className="flex justify-center gap-2">
              <button
                type="button"
                onClick={() => void zopaAudio.playTts('This is an IELTS listening sound check. Adjust your volume now.', 'UK', 1.0)}
                className="rounded-xl border border-slate-600 bg-slate-800 px-4 py-2 text-xs font-bold text-white hover:bg-slate-700"
              >
                🔊 Nghe thử
              </button>
              <button
                type="button"
                onClick={() => setIeltsSoundCheckOpen(false)}
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-bold text-white hover:bg-indigo-500"
              >
                Tiếp tục làm bài
              </button>
            </div>
          </div>
        </div>
      )}

      {conflictDraft && !result && (
        <div className="mx-1 mt-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100">
          <span className="font-semibold">Phát hiện tab khác vừa cập nhật bản nháp Listening.</span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setConflictDraft(null);
                flushLsDraftNow();
              }}
              className="rounded-lg bg-amber-600 px-2.5 py-1 font-bold text-white"
            >
              Giữ bản hiện tại
            </button>
            <button
              type="button"
              onClick={() => {
                setAnswers(conflictDraft.answers || {});
                setFlagged(conflictDraft.flagged || {});
                setConflictDraft(null);
              }}
              className="rounded-lg border border-amber-400 bg-white px-2.5 py-1 font-bold text-amber-900"
            >
              Nạp từ tab kia
            </button>
          </div>
        </div>
      )}

      {/* Result Banner */}
      {result && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/90 p-4 dark:border-emerald-800 dark:bg-emerald-950/40">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-7 w-7 text-emerald-600 dark:text-emerald-400" />
              <div>
                <div className="text-base font-extrabold text-slate-900 dark:text-white">
                  Kết quả: {result.score_raw ?? 0}/{result.max_score ?? questions.length} câu đúng
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  +50 XP đã được ghi nhận vào hồ sơ học tập của bạn. Xem đáp án chi tiết bên dưới.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                setResult(null);
                setAnswers({});
                setFlagged({});
                setStrictPlayedOnce(false);
                setPlaysMap({});
                try {
                  localStorage.removeItem(draftStorageKey);
                } catch {
                  // ignore
                }
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-2 text-xs font-bold text-slate-800 shadow-sm hover:bg-slate-50 dark:bg-slate-800 dark:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Làm lại</span>
            </button>
          </div>
        </div>
      )}

      {submitError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {submitError}
        </div>
      )}

      {/* Main 2-Column Listening Workspace */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left: Rich Tactile Listening Stage & Control Deck (NEVER blank white) */}
        <div className="space-y-4 lg:col-span-4">
          {/* Active Part / Section & Exam Format Card */}
          <div className="surface-paper space-y-3 rounded-2xl p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs">
                  <Headphones className="h-4 w-4" />
                </span>
                <div>
                  <div className="text-xs font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                    {activePartFilter !== 'all'
                      ? `Listening · Part ${activePartFilter}`
                      : `Listening Stage · Track ${recordings.length ? activeRecIdx + 1 : 0}/${recordings.length || 1}`}
                  </div>
                  <div className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                    {verifiedQuestionCount} câu hỏi · {visibleQuestions.length} câu đang hiển thị
                  </div>
                </div>
              </div>
              <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${tierBadge.cls}`}>
                {tierBadge.label}
              </span>
            </div>

            {partTabs.length > 0 && (
              <div className="space-y-1.5 border-t border-slate-200/80 pt-2.5 dark:border-slate-800">
                <div className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                  Chọn phần nghe ({partTabs.length} phần)
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {partTabs.map((pt) => {
                    const active = String(activePartFilter) === String(pt);
                    return (
                      <button
                        key={String(pt)}
                        type="button"
                        onClick={() => handlePartTabSelect(pt)}
                        className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                          active
                            ? 'bg-indigo-600 text-white shadow-sm'
                            : 'border border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        Part {pt}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Audio Track Card with Animated Audio Level Meter & Full Control Deck */}
          <div className="surface-paper space-y-3.5 rounded-2xl p-4 shadow-xs">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                  Audio Control Deck
                </div>
                <h2 className="mt-0.5 truncate text-sm font-extrabold text-slate-900 dark:text-white">
                  {sanitizeExamText(currentRec?.title || cleanTitle)}
                </h2>
                <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                  {sanitizeExamText(currentRec?.speaker || 'Giọng đọc phòng thi')} ·{' '}
                  {narrationSource === 'speech_synthesis'
                    ? 'Giọng đọc dự phòng trình duyệt (TTS)'
                    : narrationSource === 'tts'
                      ? 'TTS Narration'
                      : currentRec?.url
                        ? 'Audio Phòng Thi'
                        : 'Narration Fallback'}
                  {mediaState === 'PAUSED' ? ' · Tạm dừng' : mediaState === 'BUFFERING' ? ' · Đang đệm' : ''}
                </p>
              </div>
              <span
                className={`shrink-0 rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                  isStrictMode
                    ? 'bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800'
                    : 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800'
                }`}
              >
                {isStrictToeic
                  ? strictPlayedOnce
                    ? 'Đã phát 1/1'
                    : 'Tối đa 1 lượt'
                  : isAptis
                    ? `${playsMap[String(currentRec?.id || activeRecIdx)] || 0}/${maxPlays} lượt`
                    : isStrictMode
                      ? 'Strict · 1.0x'
                      : 'Practice'}
              </span>
            </div>

            {/* Animated Audio Level Meter (respects reduced motion) */}
            <div
              className="flex h-14 items-end justify-between gap-1 rounded-xl border border-slate-200/80 bg-slate-900 px-3 py-2.5 dark:border-slate-700"
              aria-label="Thanh đo mức âm thanh"
            >
              {METER_BAR_WEIGHTS.map((w, bIdx) => {
                const wave = isPlaying
                  ? reducedMotion
                    ? w * 0.72
                    : Math.max(0.18, Math.min(1, w * (0.55 + 0.45 * Math.abs(Math.sin((meterTick + bIdx * 2) * 0.65)))))
                  : 0.16;
                return (
                  <span
                    key={bIdx}
                    className={`flex-1 rounded-full transition-all ${
                      reducedMotion ? 'duration-0' : 'duration-150'
                    } ${
                      isPlaying
                        ? 'bg-gradient-to-t from-indigo-500 via-cyan-400 to-emerald-300'
                        : 'bg-slate-700'
                    }`}
                    style={{ height: `${Math.round(wave * 100)}%` }}
                  />
                );
              })}
            </div>

            {/* Seek Bar & Time Readout */}
            <div className="space-y-1">
              {!isStrictMode && !isAptis ? (
                <input
                  type="range"
                  min={0}
                  max={Math.max(1, audioProgress.dur || 100)}
                  step={0.5}
                  value={Math.min(audioProgress.cur, Math.max(1, audioProgress.dur || 100))}
                  disabled={audioProgress.dur <= 0}
                  onChange={(e) => handleSeek(Number(e.target.value))}
                  aria-label="Thanh tua đoạn nghe"
                  className="h-1.5 w-full cursor-pointer accent-indigo-600 disabled:cursor-not-allowed disabled:opacity-50"
                />
              ) : (
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className="h-full rounded-full bg-indigo-600 transition-all duration-150"
                    style={{
                      width:
                        audioProgress.dur > 0
                          ? `${Math.min(100, Math.round((audioProgress.cur / audioProgress.dur) * 100))}%`
                          : '0%',
                    }}
                  />
                </div>
              )}
              <div className="flex items-center justify-between font-mono text-[11px] text-slate-500 dark:text-slate-400">
                <span>{formatSec(audioProgress.cur)}</span>
                <span>{audioProgress.dur > 0 ? formatSec(audioProgress.dur) : '--:--'}</span>
              </div>
            </div>

            {/* Play / Pause & Restart Section Controls */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleTogglePlay}
                disabled={
                  !recordings.length ||
                  (isStrictToeic && strictPlayedOnce && !isPlaying) ||
                  (isAptis && (playsMap[String(currentRec?.id || activeRecIdx)] || 0) >= maxPlays && !isPlaying)
                }
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-3.5 py-2 text-xs font-extrabold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
              >
                {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                <span>{isPlaying ? 'Tạm dừng' : 'Phát Audio'}</span>
              </button>

              <button
                type="button"
                onClick={handleRestartSection}
                disabled={
                  !recordings.length ||
                  (isStrictToeic && strictPlayedOnce) ||
                  (isAptis && (playsMap[String(currentRec?.id || activeRecIdx)] || 0) >= maxPlays)
                }
                className="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700 hover:border-indigo-300 disabled:opacity-45 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                title="Phát lại đoạn hiện tại từ đầu"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Phát lại phần này</span>
              </button>
            </div>

            {/* Playback Speed Strip (Practice: 0.75x..1.25x; Strict: locked 1.0x + replay limit) */}
            <div className="space-y-1.5 border-t border-slate-200/80 pt-2.5 dark:border-slate-800">
              <div className="flex items-center justify-between text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                <span>Tốc độ phát</span>
                {isStrictMode && (
                  <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400">
                    <ShieldCheck className="h-3 w-3" />
                    Khóa 1.0x (Strict)
                  </span>
                )}
              </div>
              {isStrictMode ? (
                <div className="flex items-center justify-between rounded-xl border border-amber-200/80 bg-amber-50/70 px-3 py-1.5 text-[11px] font-semibold text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/30 dark:text-amber-200">
                  <span>1.0x (Chuẩn phòng thi)</span>
                  <span className="font-mono">
                    {isAptis ? `Giới hạn ${maxPlays} lượt` : isToeic ? '1 lượt duy nhất' : 'Ẩn Transcript'}
                  </span>
                </div>
              ) : (
                <div className="grid grid-cols-5 gap-1">
                  {PLAYBACK_SPEEDS.map((sp) => {
                    const active = Math.abs(playbackRate - sp) < 0.01;
                    const label = `${sp === 1 ? '1.0' : sp === 0.9 ? '0.9' : sp}x`;
                    return (
                      <button
                        key={sp}
                        type="button"
                        onClick={() => setPlaybackRate(sp)}
                        className={`rounded-lg border py-1 font-mono text-[11px] font-bold transition ${
                          active
                            ? 'border-indigo-600 bg-indigo-600 text-white shadow-xs'
                            : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Expandable Transcript Toggle: Practice Mode ONLY (explicitly hidden in Strict Mode) */}
            {isPracticeMode && (
              <button
                type="button"
                onClick={() => setShowTranscript((prev) => !prev)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50/80 px-3 py-2 text-xs font-bold text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
              >
                {showTranscript ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                <span>{showTranscript ? 'Ẩn Transcript' : 'Xem Transcript'}</span>
              </button>
            )}
          </div>

          {/* Recordings Playlist */}
          <div className="surface-paper space-y-3 rounded-2xl p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-extrabold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Danh sách đoạn Audio ({recordings.length})
              </span>
              {currentRec?.url ? (
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                  Audio sẵn sàng
                </span>
              ) : (
                <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
                  Giọng đọc phòng thi
                </span>
              )}
            </div>

            {recordings.length === 0 ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-800/50 dark:bg-amber-950/40 dark:text-amber-200">
                Chưa có bản ghi âm trực tiếp cho phần này; bạn có thể đọc câu hỏi ở cột bên phải hoặc chuyển chế độ Luyện tập.
              </div>
            ) : (
              <div className="zopa-scrollbar max-h-64 space-y-1.5 overflow-y-auto pr-1">
                {recordings.map((rec, idx) => {
                  const recKey = String(rec.id || idx);
                  const plays = playsMap[recKey] || 0;
                  const isAct = idx === activeRecIdx;
                  const locked = isStrictToeic || (isAptis && plays >= maxPlays);
                  return (
                    <button
                      key={recKey}
                      type="button"
                      disabled={(isStrictToeic && idx !== activeRecIdx) || (isAptis && plays >= maxPlays)}
                      onClick={() => {
                        if (isAptis && partTabs.length > 0) {
                          const matchedPart = rec.task ?? rec.part;
                          if (matchedPart !== undefined && partTabs.some((t) => String(t) === String(matchedPart))) {
                            setActivePartFilter(matchedPart);
                          }
                        }
                        void playRecordingAt(idx, false);
                      }}
                      className={`flex w-full items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left text-xs transition ${
                        isAct
                          ? 'border-indigo-500 bg-indigo-50/80 font-bold text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200'
                          : 'border-slate-200/80 bg-slate-50/60 text-slate-700 hover:border-indigo-300 disabled:opacity-50 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-200'
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <Volume2 className={`h-3.5 w-3.5 shrink-0 ${isAct && isPlaying ? 'text-cyan-500' : 'text-slate-400'}`} />
                        <span className="truncate">
                          #{idx + 1} · {sanitizeExamText(rec.title || rec.speaker || `Part ${rec.part || idx + 1}`)}
                        </span>
                      </div>
                      {isAptis && (
                        <span className={`shrink-0 font-mono text-[10px] ${locked ? 'text-rose-500' : 'text-slate-500'}`}>
                          {plays}/{maxPlays}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Expandable Transcript Panel (Practice Mode ONLY — explicitly hidden in Strict Mode) */}
          {isPracticeMode && showTranscript && (
            <div className="surface-paper space-y-2.5 rounded-2xl p-4">
              <div className="text-xs font-extrabold uppercase tracking-wider text-cyan-600 dark:text-cyan-400">
                Bản chép Audio (Transcript)
              </div>
              <div className="zopa-scrollbar max-h-80 space-y-2 overflow-y-auto pr-1 text-xs leading-relaxed">
                {recordings.map((rec, idx) => (
                  <div
                    key={String(rec.id || idx)}
                    className={`rounded-xl border p-2.5 ${
                      idx === activeRecIdx
                        ? 'border-cyan-400 bg-cyan-50/50 dark:border-cyan-600 dark:bg-cyan-950/30'
                        : 'border-slate-200/80 bg-slate-50/50 dark:border-slate-800 dark:bg-slate-800/40'
                    }`}
                  >
                    <div className="mb-0.5 font-bold text-cyan-700 dark:text-cyan-300">
                      {sanitizeExamText(rec.speaker || `Đoạn ${idx + 1}`)}
                    </div>
                    <p className="text-slate-700 dark:text-slate-200">
                      {sanitizeExamText(rec.text || 'Chưa có lời thoại chi tiết cho đoạn audio này.')}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: Questions Panel (--surface-paper) */}
        <div className="space-y-3 lg:col-span-8">
          {isToeic && (
            <div className="flex items-center justify-between gap-2 rounded-2xl border border-cyan-200 bg-cyan-50/80 px-4 py-2.5 text-xs text-slate-700 dark:border-cyan-900/60 dark:bg-cyan-950/30 dark:text-slate-200">
              <span>
                🎧 <strong>Nghe phát âm để chọn đáp án A/B/C/D.</strong>{' '}
                {isStrictToeic
                  ? 'Chế độ Thi thật (Strict): ẩn lời thoại câu hỏi, ẩn chú thích ảnh và phát 1 lượt.'
                  : 'Chế độ Luyện tập (Practice): hỗ trợ tua đoạn, điều chỉnh tốc độ và xem giải thích sau khi chọn.'}
              </span>
            </div>
          )}

          {visibleQuestions.map(({ q, idx }) => {
            const qid = String(q.id || `q${idx + 1}`);
            const opts = (q.options || q.choices || []).map((o) => sanitizeExamText(o));
            const toeicPart = isToeic ? classifyToeicPart(q, exam) : 0;
            const showToeicHeader = isToeic && toeicPart > 0 && toeicPart !== lastRenderedToeicPart;
            if (showToeicHeader) lastRenderedToeicPart = toeicPart;

            const isPart2 = toeicPart === 2 || Number(q.part) === 2;
            const hideTextInStrict =
              isToeic &&
              (toeicPart === 1 || toeicPart === 2) &&
              (isStrictToeic || Boolean(q.hide_text_until_answered)) &&
              !(isPracticeToeic && Boolean(answers[qid])) &&
              !result;

            const allowPhoto = Boolean(q.image_url) && !isPart2 && toeicPart !== 3 && toeicPart !== 4;
            const rawQ = cleanPromptText(String(q.question || q.prompt || q.stem || ''));
            const graded = resultMap.get(qid);
            const selectedVal = answers[qid] || '';
            const isActiveQ = activeQuestionIdx === idx;

            const expectedRaw = sanitizeExamText(q.answer ?? q.correct_answer ?? '').trim();
            const idxCorrect =
              typeof q.answer_index === 'number' && opts[q.answer_index] !== undefined
                ? String(opts[q.answer_index]).trim()
                : '';
            const correctText = sanitizeExamText(graded?.correct_answer || '') || expectedRaw || idxCorrect;
            const showPracticeFeedback = (isPracticeMode && Boolean(selectedVal)) || Boolean(result);
            const isCorrectNow = graded
              ? graded.is_correct
              : Boolean(selectedVal && correctText && selectedVal.toLowerCase() === correctText.toLowerCase());

            return (
              <React.Fragment key={qid}>
                {showToeicHeader && (
                  <div
                    className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-2.5 ${
                      toeicPart === 1
                        ? 'border-indigo-200 bg-indigo-50/80 dark:border-indigo-900/60 dark:bg-indigo-950/30'
                        : toeicPart === 2
                          ? 'border-emerald-200 bg-emerald-50/80 dark:border-emerald-900/60 dark:bg-emerald-950/30'
                          : 'border-amber-200 bg-amber-50/80 dark:border-amber-900/60 dark:bg-amber-950/30'
                    }`}
                  >
                    <div>
                      <div className="font-mono text-[11px] font-extrabold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                        {toeicPart === 1
                          ? 'Part 1 · Photographs (Mô tả tranh)'
                          : toeicPart === 2
                            ? 'Part 2 · Question–Response (Hỏi – Đáp)'
                            : `Part ${toeicPart} · ${toeicPart === 3 ? 'Conversations' : 'Short Talks'}`}
                      </div>
                      <div className="text-xs text-slate-600 dark:text-slate-300">
                        {toeicPart === 1
                          ? 'Quan sát ảnh và nghe 4 mô tả (A–D) để chọn đáp án đúng nhất.'
                          : toeicPart === 2
                            ? 'Nghe câu hỏi/câu nói ngắn và chọn 1 trong 3 hồi đáp (A–C) phù hợp nhất.'
                            : 'Nghe hội thoại/bài nói và chọn đáp án đúng.'}
                      </div>
                    </div>
                    <span className="rounded-full bg-white px-2.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 shadow-sm dark:bg-slate-800 dark:text-slate-200">
                      {toeicPart === 2 ? '3 lựa chọn A–C' : '4 lựa chọn A–D'}
                    </span>
                  </div>
                )}

                <div
                  ref={(el) => {
                    cardRefs.current[qid] = el;
                  }}
                  onClick={() => setActiveQuestionIdx(idx)}
                  className={`surface-paper space-y-3 rounded-2xl p-4 transition-colors ${
                    isActiveQ ? 'ring-2 ring-indigo-500/40' : ''
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="text-sm font-bold leading-relaxed text-slate-900 dark:text-white">
                      {hideTextInStrict
                        ? `Câu ${idx + 1} · ${
                            toeicPart === 1 ? 'Part 1 (Mô tả tranh)' : toeicPart === 2 ? 'Part 2 (Hỏi – Đáp)' : 'Nghe và chọn đáp án'
                          }`
                        : `${idx + 1}. ${rawQ || `Câu hỏi ${idx + 1}`}`}
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {!isStrictMode && (q.audio_url || rawQ) && (
                        <button
                          type="button"
                          onClick={() => {
                            if (q.audio_url) void zopaAudio.playUrl(String(q.audio_url));
                            else void zopaAudio.playTts(rawQ, isToeic ? 'US' : 'UK', playbackRate);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg bg-cyan-50 px-2 py-1 font-mono text-[10px] font-bold text-cyan-700 hover:bg-cyan-100 dark:bg-cyan-950/60 dark:text-cyan-300"
                          title="Nghe câu hỏi này"
                        >
                          <Volume2 className="h-3 w-3" />
                          <span>Nghe</span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setFlagged((prev) => ({ ...prev, [qid]: !prev[qid] }));
                        }}
                        className={`rounded-lg border px-2 py-1 text-xs transition ${
                          flagged[qid]
                            ? 'border-amber-400 bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-300'
                            : 'border-slate-200 bg-slate-50 text-slate-400 hover:text-amber-600 dark:border-slate-700 dark:bg-slate-800'
                        }`}
                        title="Đánh dấu xem lại"
                      >
                        <Flag className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Part 1 Photograph (NEVER rendered on Part 2) */}
                  {allowPhoto && q.image_url && (
                    <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950/40">
                      <div className="relative">
                        <img
                          src={q.image_url}
                          alt={hideTextInStrict ? `TOEIC Part 1 Photo ${idx + 1}` : sanitizeExamText(q.scene_label) || 'Listening Photo'}
                          onClick={() =>
                            setZoomPhoto({
                              url: String(q.image_url),
                              caption: hideTextInStrict ? `Ảnh câu ${idx + 1}` : sanitizeExamText(q.scene_label) || `Ảnh câu ${idx + 1}`,
                            })
                          }
                          className="max-h-64 w-full cursor-zoom-in rounded-lg object-cover"
                        />
                        <button
                          type="button"
                          onClick={() =>
                            setZoomPhoto({
                              url: String(q.image_url),
                              caption: hideTextInStrict ? `Ảnh câu ${idx + 1}` : sanitizeExamText(q.scene_label) || `Ảnh câu ${idx + 1}`,
                            })
                          }
                          className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-lg bg-slate-900/75 px-2 py-1 text-[10px] font-semibold text-white backdrop-blur-sm"
                        >
                          <ZoomIn className="h-3 w-3" />
                          <span>Phóng to</span>
                        </button>
                      </div>
                      <div className="mt-1.5 flex items-center justify-between font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        <span>{hideTextInStrict ? `📷 Ảnh câu ${idx + 1}` : `📷 ${sanitizeExamText(q.scene_label) || 'Ảnh mô tả cảnh'}`}</span>
                      </div>
                    </div>
                  )}

                  {/* Options */}
                  {opts.length > 0 ? (
                    <div
                      className={
                        hideTextInStrict
                          ? `grid grid-cols-2 gap-2 ${opts.length === 3 ? 'sm:grid-cols-3' : 'sm:grid-cols-4'}`
                          : 'space-y-2'
                      }
                    >
                      {opts.map((opt, oi) => {
                        const letter = String.fromCharCode(65 + oi);
                        const isSelected = selectedVal === opt;
                        const isCorrectOpt = Boolean(
                          showPracticeFeedback && correctText && opt.trim().toLowerCase() === correctText.toLowerCase()
                        );
                        return (
                          <button
                            key={`${qid}-${oi}`}
                            type="button"
                            disabled={Boolean(result)}
                            onClick={() => handleSelectOption(q, qid, opt)}
                            className={`flex items-center gap-2.5 rounded-xl border p-2.5 text-left text-xs sm:text-sm transition ${
                              result && isCorrectOpt
                                ? 'border-emerald-500 bg-emerald-50 font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200'
                                : result && isSelected && !isCorrectOpt
                                  ? 'border-rose-500 bg-rose-50 text-rose-900 dark:bg-rose-950/40 dark:text-rose-200'
                                  : isSelected
                                    ? 'border-indigo-500 bg-indigo-50/90 font-semibold text-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-100'
                                    : 'border-slate-200 bg-slate-50/60 text-slate-700 hover:border-indigo-300 hover:bg-white dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-200 dark:hover:border-indigo-600'
                            }`}
                          >
                            <span
                              className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg font-mono text-xs font-extrabold ${
                                isSelected
                                  ? 'bg-indigo-600 text-white'
                                  : 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300'
                              }`}
                            >
                              ({letter})
                            </span>
                            {!hideTextInStrict && <span className="leading-snug">{opt}</span>}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <input
                      type="text"
                      value={selectedVal}
                      disabled={Boolean(result)}
                      onChange={(e) => handleSelectOption(q, qid, e.target.value)}
                      placeholder={`Nhập đáp án câu ${idx + 1}...`}
                      className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                    />
                  )}

                  {/* Feedback (Practice mode or Post-Submit ONLY — zero leaks in Strict Mode) */}
                  {showPracticeFeedback && (
                    <div
                      className={`rounded-xl border px-3 py-2 text-xs ${
                        isCorrectNow
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                          : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200'
                      }`}
                    >
                      <div className="flex items-center gap-1.5 font-bold">
                        {isCorrectNow ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                        <span>{isCorrectNow ? 'Chính xác!' : `Đáp án đúng: ${correctText || 'Xem giải thích'}`}</span>
                      </div>
                      {(graded?.explanation_vi || q.explanation_vi) && (
                        <p className="mt-1 text-slate-700 dark:text-slate-300">
                          {sanitizeExamText(graded?.explanation_vi || q.explanation_vi)}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* SINGLE COMPACT STICKY QUESTION NAVIGATOR */}
      <ExamQuestionNavigatorSheet
        questions={questions}
        activeQuestionIdx={activeQuestionIdx}
        answers={answers}
        flagged={flagged}
        resultMap={resultMap}
        submitted={Boolean(result)}
        submitting={submitting}
        lastSavedAt={lastSavedAt}
        onSelectQuestion={(idx) => scrollToQuestion(idx)}
        onSubmit={handleSubmit}
      />

      {/* Photo Zoom Lightbox */}
      {zoomPhoto && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-4 backdrop-blur-sm"
          onClick={() => setZoomPhoto(null)}
        >
          <div
            className="relative w-full max-w-3xl space-y-2 rounded-2xl border border-slate-700 bg-slate-900 p-3 text-center"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setZoomPhoto(null)}
              className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-bold text-slate-900 shadow"
            >
              <X className="h-3.5 w-3.5" />
              <span>Đóng</span>
            </button>
            <img src={zoomPhoto.url} alt={zoomPhoto.caption} className="mx-auto max-h-[78vh] rounded-xl object-contain" />
            <p className="font-mono text-xs text-slate-300">{zoomPhoto.caption}</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default ListeningRoom;
