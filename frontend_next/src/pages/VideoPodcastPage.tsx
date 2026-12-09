import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  BookOpen,
  Bookmark,
  BookmarkPlus,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  EyeOff,
  FileAudio,
  FileText,
  Headphones,
  Info,
  Keyboard,
  Languages,
  Loader2,
  Maximize2,
  Mic,
  Minimize2,
  PanelRight,
  Pause,
  PenLine,
  Play,
  PlayCircle,
  Plus,
  Repeat,
  RotateCcw,
  Search,
  Sparkles,
  Square,
  Volume2,
  X,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { resumeSharedAudioContext, zopaAudio } from '../lib/audio';
import {
  createSeekGuardState,
  findActiveLyricIndex,
  publishMediaTelemetry,
  resolveClockWithSeekHold,
  toLegacyPlaybackState,
  unifiedPlaybackCoordinator,
  type MediaPlaybackState,
  type TimedLineBase,
} from '../lib/mediaController';
import { usePrefersReducedMotion } from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';
import { LiquidSegmentedControl } from '../components/LiquidGlassControls';

export interface VideoPodcastPageProps {
  mode: 'video' | 'podcast';
}

interface VideoItem {
  id: number;
  video_id: string;
  title: string;
  channel_name?: string;
  thumbnail_url?: string;
  tags?: string;
  cefr?: string;
  duration_sec?: number;
  sentence_count?: number;
  best_dictation_score?: number;
  best_shadowing_score?: number;
}

interface VideoSegment {
  idx: number;
  start_sec: number;
  duration_sec: number;
  text: string;
  vi?: string;
  text_vi?: string;
  cefr?: string;
}

interface VideoDetail extends VideoItem {
  sentences: VideoSegment[];
  notice_vi?: string;
  transcript_unavailable?: boolean;
  last_sentence_idx?: number;
}

interface ShadowSessionTake {
  id: string;
  sentenceIdx: number;
  sentenceText: string;
  durationSec: number;
  blobUrl: string;
  transcript: string;
  score: number | null;
  timestamp: string;
}

interface LookupWordInfo {
  word: string;
  ipa?: string;
  ipa_uk?: string;
  ipa_us?: string;
  pos?: string;
  meaning_vi?: string;
  meaning_en?: string;
  definition_en?: string;
  in_srs?: number;
}

interface PodcastItem {
  id: number;
  slug: string;
  title: string;
  topic_vi?: string;
  cefr?: string;
  duration_sec?: number;
  host_a?: string;
  host_b?: string;
}

interface PodcastTurn {
  speaker?: string;
  accent?: 'UK' | 'US';
  text: string;
  vi?: string;
  audio_url?: string;
  start_sec?: number;
  end_sec?: number;
}

interface PodcastDetail extends PodcastItem {
  transcript: PodcastTurn[];
  vocab_highlights?: Array<string | { word?: string }>;
  youtube_id?: string;
  media_verified?: boolean;
}

interface YtPlayerLike {
  getCurrentTime?: () => number;
  getPlayerState?: () => number;
  seekTo?: (sec: number, allowSeekAhead?: boolean) => void;
  playVideo?: () => void;
  pauseVideo?: () => void;
  stopVideo?: () => void;
  setPlaybackRate?: (rate: number) => void;
  destroy?: () => void;
}

type VideoLearningMode = 'watch' | 'fill' | 'dictation' | 'shadowing';
type VideoRightTab = VideoLearningMode | 'transcript' | 'vocab';
type SubtitleMode = 'en' | 'vi' | 'bilingual' | 'hidden';

function resolveVideoModeFromLocation(): VideoLearningMode | null {
  if (typeof window === 'undefined') return null;
  const rawHash = (window.location.hash || '').replace(/^#\/?/, '').toLowerCase();
  const [base, qs] = rawHash.split('?');
  const modeParam = new URLSearchParams(qs || '').get('mode')?.toLowerCase() || '';
  const candidate = modeParam || base;
  if (candidate === 'dictation' || candidate === 'shadowing' || candidate === 'fill' || candidate === 'watch') {
    return candidate;
  }
  return null;
}

const SUBTITLE_ORDER: SubtitleMode[] = ['en', 'vi', 'bilingual', 'hidden'];
const SUBTITLE_LABELS: Record<SubtitleMode, string> = {
  en: 'EN',
  vi: 'VI',
  bilingual: 'Song ngữ',
  hidden: 'Ẩn',
};
const SPEED_OPTIONS = [0.5, 0.75, 1.0, 1.25, 1.5];

const STOPWORDS = new Set([
  'the', 'and', 'for', 'that', 'this', 'with', 'you', 'your', 'are', 'was', 'were',
  'have', 'has', 'had', 'from', 'they', 'them', 'their', 'there', 'here', 'what',
  'when', 'where', 'which', 'who', 'will', 'would', 'could', 'should', 'about',
  'into', 'just', 'like', 'more', 'some', 'than', 'then', 'very', 'also', 'been',
  'being', 'over', 'such', 'only', 'make', 'made', 'know', 'take', 'well', 'most',
]);

function formatDuration(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function normalizeWord(w: string): string {
  return String(w || '').toLowerCase().replace(/[^a-z0-9']/g, '');
}

function computeLcsDiff(
  expectedText: string,
  userInput: string
): {
  pct: number;
  matchedCount: number;
  totalCount: number;
  tokens: Array<{ word: string; ok: boolean }>;
} {
  const expTokens = String(expectedText || '').trim().split(/\s+/).filter(Boolean);
  const usrTokens = String(userInput || '').trim().split(/\s+/).filter(Boolean);
  const n = expTokens.length;
  const m = usrTokens.length;
  const dp: number[][] = Array.from({ length: n + 1 }, () => Array<number>(m + 1).fill(0));

  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      if (normalizeWord(expTokens[i - 1]) === normalizeWord(usrTokens[j - 1])) {
        dp[i][j] = dp[i - 1][j - 1] + 1;
      } else {
        dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
      }
    }
  }

  const matchedExp = new Set<number>();
  let i = n;
  let j = m;
  while (i > 0 && j > 0) {
    if (normalizeWord(expTokens[i - 1]) === normalizeWord(usrTokens[j - 1])) {
      matchedExp.add(i - 1);
      i--;
      j--;
    } else if (dp[i - 1][j] >= dp[i][j - 1]) {
      i--;
    } else {
      j--;
    }
  }

  const tokens = expTokens.map((w, idx) => ({ word: w, ok: matchedExp.has(idx) }));
  const pct = n > 0 ? Math.round((matchedExp.size / n) * 100) : 0;
  return { pct, matchedCount: matchedExp.size, totalCount: n, tokens };
}

function isEditableTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el) return false;
  const tag = el.tagName?.toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (el.isContentEditable || el.closest('[contenteditable="true"]')) return true;
  return false;
}

function classifyApproxCefr(word: string): 'A1-A2' | 'B1-B2' | 'C1-C2' {
  const len = word.length;
  if (len <= 5) return 'A1-A2';
  if (len <= 8) return 'B1-B2';
  return 'C1-C2';
}

export const VideoPodcastPage: React.FC<VideoPodcastPageProps> = ({ mode }) => {
  if (mode === 'podcast') {
    return <PodcastStudio />;
  }
  return <VideoStudio />;
};

/* ==========================================================================
   VIDEO STUDIO (eJOY Dark Studio Ergonomics + Full Legacy Parity)
   ========================================================================== */
const VideoStudio: React.FC = () => {
  const reducedMotion = usePrefersReducedMotion();

  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [cefr, setCefr] = useState('');
  const [accent, setAccent] = useState('');
  const [tag, setTag] = useState('');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [importUrl, setImportUrl] = useState('');
  const [importing, setImporting] = useState(false);
  const [importFeedback, setImportFeedback] = useState<string | null>(null);

  // Active lesson & player state
  const [activeLesson, setActiveLesson] = useState<VideoDetail | null>(null);
  const [learningMode, setLearningMode] = useState<VideoLearningMode>(
    () => resolveVideoModeFromLocation() || 'watch'
  );
  const [rightTab, setRightTab] = useState<VideoRightTab>(
    () => resolveVideoModeFromLocation() || 'watch'
  );
  const [subtitleMode, setSubtitleMode] = useState<SubtitleMode>('bilingual');
  const [focusedView, setFocusedView] = useState(false);
  const [transcriptDrawerOpen, setTranscriptDrawerOpen] = useState(false);
  const [dictShowViHint, setDictShowViHint] = useState(true);
  const [sentIdx, setSentIdx] = useState(0);
  const [mediaState, setMediaState] = useState<MediaPlaybackState>('IDLE');
  const [isPlaying, setIsPlaying] = useState(false);
  const [autoStopEnd, setAutoStopEnd] = useState(false);
  const [loopSentence, setLoopSentence] = useState(false);
  const [bookmarked, setBookmarked] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [abPointA, setAbPointA] = useState<number | null>(null);
  const [abPointB, setAbPointB] = useState<number | null>(null);
  const [ytTimeSec, setYtTimeSec] = useState(0);
  const [sentenceScores, setSentenceScores] = useState<Record<number, number>>({});
  const [manualSubInput, setManualSubInput] = useState('');
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  // Dictation state
  const [dictInput, setDictInput] = useState('');
  const [dictRevealedCount, setDictRevealedCount] = useState(0);
  const [dictAnswerShown, setDictAnswerShown] = useState(false);
  const [dictResult, setDictResult] = useState<{
    pct: number;
    matchedCount: number;
    totalCount: number;
    tokens: Array<{ word: string; ok: boolean }>;
  } | null>(null);

  // Fill in the blanks state
  const [fillInputs, setFillInputs] = useState<Record<number, string>>({});
  const [fillChecked, setFillChecked] = useState(false);
  const [fillHinted, setFillHinted] = useState<Record<number, boolean>>({});

  // Shadowing state (consent-gated)
  const [micConsentGranted, setMicConsentGranted] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recSeconds, setRecSeconds] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);
  const [rmsBars, setRmsBars] = useState<number[]>(() => Array<number>(20).fill(4));
  const [recordedBlobUrl, setRecordedBlobUrl] = useState<string | null>(null);
  const [shadowTranscript, setShadowTranscript] = useState('');
  const [shadowPlaybackRate, setShadowPlaybackRate] = useState(1.0);
  const [shadowHistory, setShadowHistory] = useState<ShadowSessionTake[]>([]);

  // Interactive word lookup popover (M-009)
  const [lookupWord, setLookupWord] = useState<LookupWordInfo | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [savingNote, setSavingNote] = useState(false);
  const [savingSrs, setSavingSrs] = useState(false);

  // Player & recorder refs
  const ytHostRef = useRef<HTMLDivElement | null>(null);
  const ytPlayerRef = useRef<YtPlayerLike | null>(null);
  const playbackGenRef = useRef(0);
  const seekGuardRef = useRef(createSeekGuardState());
  const rafIdRef = useRef<number | null>(null);
  const lastAbSeekRef = useRef(0);
  const activeTranscriptRef = useRef<HTMLDivElement | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const levelRafRef = useRef<number | null>(null);
  const recTimerRef = useRef<number | null>(null);
  const speechRecRef = useRef<{ stop: () => void } | null>(null);
  const recordedBlobUrlRef = useRef<string | null>(null);
  const shadowHistoryUrlsRef = useRef<string[]>([]);
  const shadowStopCtxRef = useRef<{ sentIdx: number; text: string; recSec: number; transcript: string }>({
    sentIdx: 0,
    text: '',
    recSec: 0,
    transcript: '',
  });
  const internalVideoAudioRef = useRef(false);
  const isPlayingRef = useRef(isPlaying);
  isPlayingRef.current = isPlaying;
  const mediaStateRef = useRef(mediaState);
  mediaStateRef.current = mediaState;
  const sentIdxRef = useRef(sentIdx);
  sentIdxRef.current = sentIdx;
  const speedRef = useRef(speed);
  speedRef.current = speed;
  const autoStopEndRef = useRef(autoStopEnd);
  autoStopEndRef.current = autoStopEnd;
  const loopSentenceRef = useRef(loopSentence);
  loopSentenceRef.current = loopSentence;
  const abPointARef = useRef(abPointA);
  abPointARef.current = abPointA;
  const abPointBRef = useRef(abPointB);
  abPointBRef.current = abPointB;
  const lastReportedSecRef = useRef(-1);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => setToastMsg((prev) => (prev === msg ? null : prev)), 3200);
  }, []);

  const stopRecordingResources = useCallback((discard = false) => {
    if (levelRafRef.current !== null) {
      cancelAnimationFrame(levelRafRef.current);
      levelRafRef.current = null;
    }
    if (recTimerRef.current !== null) {
      window.clearInterval(recTimerRef.current);
      recTimerRef.current = null;
    }
    analyserRef.current = null;
    setAudioLevel(0);
    setRmsBars(Array<number>(20).fill(4));
    if (speechRecRef.current) {
      try {
        speechRecRef.current.stop();
      } catch {
        // ignore
      }
      speechRecRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        if (discard) {
          mediaRecorderRef.current.ondataavailable = null;
          mediaRecorderRef.current.onstop = null;
        }
        mediaRecorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    mediaRecorderRef.current = null;
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      try {
        void audioCtxRef.current.close();
      } catch {
        // ignore
      }
      audioCtxRef.current = null;
    }
    setIsRecording(false);
  }, []);

  const stopAllPlayback = useCallback(() => {
    zopaAudio.stopAll();
    try {
      window.speechSynthesis?.cancel();
    } catch {
      // ignore
    }
    if (ytPlayerRef.current) {
      try {
        ytPlayerRef.current.pauseVideo?.();
      } catch {
        // ignore
      }
    }
    setIsPlaying(false);
  }, []);

  const cleanupVideoStudio = useCallback(() => {
    if (rafIdRef.current !== null) {
      cancelAnimationFrame(rafIdRef.current);
      rafIdRef.current = null;
    }
    stopAllPlayback();
    stopRecordingResources(true);
    if (ytPlayerRef.current) {
      try {
        ytPlayerRef.current.stopVideo?.();
        ytPlayerRef.current.destroy?.();
      } catch {
        // ignore
      }
      ytPlayerRef.current = null;
    }
    if (recordedBlobUrlRef.current) {
      URL.revokeObjectURL(recordedBlobUrlRef.current);
      recordedBlobUrlRef.current = null;
      setRecordedBlobUrl(null);
    }
    shadowHistoryUrlsRef.current.forEach((u) => {
      try {
        URL.revokeObjectURL(u);
      } catch {
        // ignore
      }
    });
    shadowHistoryUrlsRef.current = [];
    setShadowHistory([]);
  }, [stopAllPlayback, stopRecordingResources]);

  const loadVideos = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        page: String(page),
        limit: '24',
      });
      if (cefr) params.set('cefr', cefr);
      if (accent) params.set('accent', accent);
      if (tag) params.set('tag', tag);
      if (query.trim()) params.set('q', query.trim());

      const res = await apiGet<{ items?: VideoItem[]; total?: number; total_pages?: number }>(
        `/api/youtube/videos?${params.toString()}`
      );
      setVideos(res.items || []);
      setTotal(Number(res.total || 0));
      setTotalPages(Math.max(1, Number(res.total_pages || 1)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách video.');
    } finally {
      setLoading(false);
    }
  }, [page, cefr, accent, tag, query]);

  useEffect(() => {
    const t = window.setTimeout(() => void loadVideos(), 150);
    return () => window.clearTimeout(t);
  }, [loadVideos]);

  useEffect(() => {
    zopaBus.setModuleContext('video');
    const yieldPlayback = () => {
      if (internalVideoAudioRef.current) return;
      if (ytPlayerRef.current) {
        try {
          ytPlayerRef.current.pauseVideo?.();
        } catch {
          // ignore
        }
      }
      setIsPlaying(false);
      setMediaState((prev) => (prev === 'PLAYING' || prev === 'BUFFERING' ? 'PAUSED' : prev));
      zopaBus.setAudioPlaying(false);
    };
    const unregCoord = unifiedPlaybackCoordinator.register('video-studio', yieldPlayback);
    const unreg = zopaAudio.registerExternalStopper('video-studio', yieldPlayback);
    return () => {
      unreg();
      unregCoord();
      zopaBus.setAudioPlaying(false);
      cleanupVideoStudio();
    };
  }, [cleanupVideoStudio]);

  useEffect(() => {
    if (isPlaying) {
      unifiedPlaybackCoordinator.acquire('video-studio');
    } else if (mediaState === 'IDLE' || mediaState === 'ENDED') {
      unifiedPlaybackCoordinator.release('video-studio');
    }
    zopaBus.setAudioPlaying(isPlaying);
  }, [isPlaying, mediaState]);

  useEffect(() => {
    const syncMode = () => {
      const resolved = resolveVideoModeFromLocation();
      if (resolved) {
        setLearningMode(resolved);
        setRightTab(resolved);
      }
    };
    const onSubnav = (ev: Event) => {
      const det = (ev as CustomEvent<{ subTab?: string; hashQuery?: string }>).detail;
      const candidate = String(det?.subTab || '').toLowerCase();
      if (candidate === 'watch' || candidate === 'fill' || candidate === 'dictation' || candidate === 'shadowing') {
        setLearningMode(candidate);
        setRightTab(candidate);
        return;
      }
      if (det?.hashQuery?.includes('mode=dictation')) {
        setLearningMode('dictation');
        setRightTab('dictation');
      } else if (det?.hashQuery?.includes('mode=shadowing')) {
        setLearningMode('shadowing');
        setRightTab('shadowing');
      } else if (det?.hashQuery?.includes('mode=watch')) {
        setLearningMode('watch');
        setRightTab('watch');
      }
    };
    window.addEventListener('hashchange', syncMode);
    window.addEventListener('zopa:subnav', onSubnav);
    return () => {
      window.removeEventListener('hashchange', syncMode);
      window.removeEventListener('zopa:subnav', onSubnav);
    };
  }, []);

  const resetSentenceExerciseState = useCallback(() => {
    setDictInput('');
    setDictRevealedCount(0);
    setDictAnswerShown(false);
    setDictResult(null);
    setFillInputs({});
    setFillChecked(false);
    setFillHinted({});
    setShadowTranscript('');
  }, []);

  const openVideo = async (vid: string) => {
    cleanupVideoStudio();
    setError(null);
    setAbPointA(null);
    setAbPointB(null);
    setLoopSentence(false);
    setBookmarked(false);
    setSentenceScores({});
    setLookupWord(null);
    resetSentenceExerciseState();
    try {
      const res = await apiGet<{ lesson: VideoDetail; segments?: VideoSegment[] }>(
        `/api/youtube/lesson/${encodeURIComponent(vid)}`
      );
      const lesson = res.lesson;
      if (res.segments && !lesson.sentences?.length) {
        lesson.sentences = res.segments;
      }
      setActiveLesson(lesson);
      const initialIdx = Math.min(
        Math.max(0, Number(lesson.last_sentence_idx || 0)),
        Math.max(0, (lesson.sentences?.length || 1) - 1)
      );
      setSentIdx(initialIdx);
      window.scrollTo({ top: 0, behavior: reducedMotion ? 'auto' : 'smooth' });
    } catch {
      // Honest offline / transcript_unavailable fallback (zero unhandled errors)
      const fallbackItem = videos.find((v) => v.video_id === vid);
      setActiveLesson({
        id: fallbackItem?.id || 0,
        video_id: vid,
        title: fallbackItem?.title || `Video (${vid})`,
        channel_name: fallbackItem?.channel_name || 'YouTube',
        cefr: fallbackItem?.cefr || 'B1',
        duration_sec: fallbackItem?.duration_sec || 0,
        sentences: [],
        transcript_unavailable: true,
        notice_vi: 'Hiện chưa trích được phụ đề tự động cho video này. Bạn vẫn có thể xem video trực tiếp hoặc dán phụ đề tiếng Anh để luyện tập.',
      });
    }
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = importUrl.trim();
    if (!trimmed) {
      setError('Vui lòng dán link Video hoặc Playlist YouTube trước khi nhập.');
      return;
    }
    if (!/(youtube\.com|youtu\.be|^@[A-Za-z0-9_.-]+|^[A-Za-z0-9_-]{11}$)/i.test(trimmed)) {
      setError('Đường dẫn không đúng định dạng YouTube (youtube.com/watch?v=..., youtu.be/..., hoặc ID 11 ký tự).');
      return;
    }
    // Reject non-https protocols or private hosts client-side as defense-in-depth alongside server SSRF check
    if (/^(file|ftp|javascript|data):/i.test(trimmed) || /(127\.0\.0\.1|localhost|169\.254\.|10\.|192\.168\.)/i.test(trimmed)) {
      setError('Nguồn URL không hợp lệ — chỉ chấp nhận tên miền youtube.com / youtu.be.');
      return;
    }
    setImporting(true);
    setImportFeedback(null);
    setError(null);
    try {
      const res = await apiPost<{ imported_count?: number; video_id?: string; lesson?: VideoDetail }>(
        '/api/youtube/import',
        { url: trimmed, tag: tag || '#daily' }
      );
      setImportUrl('');
      setImportFeedback(`Đã nhập thành công ${res.imported_count || 1} video!`);
      await loadVideos();
      const vid = res.video_id || res.lesson?.video_id;
      if (vid) {
        await openVideo(vid);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Link YouTube không hợp lệ hoặc bị từ chối.');
    } finally {
      setImporting(false);
    }
  };

  // Mount YT.Player for activeLesson with generation-id stale-callback protection & official origin
  useEffect(() => {
    if (!activeLesson?.video_id) return;
    let cancelled = false;
    const myGen = ++playbackGenRef.current;
    seekGuardRef.current = createSeekGuardState();
    lastReportedSecRef.current = -1;
    setMediaState('LOADING');
    setIsPlaying(false);
    setYtTimeSec(0);
    const vid = activeLesson.video_id;

    if (ytPlayerRef.current) {
      try {
        ytPlayerRef.current.destroy?.();
      } catch {
        // ignore
      }
      ytPlayerRef.current = null;
    }

    type WinYT = {
      YT?: {
        Player: new (
          el: HTMLElement,
          opts: {
            videoId: string;
            host?: string;
            width?: string;
            height?: string;
            playerVars?: Record<string, unknown>;
            events?: {
              onReady?: () => void;
              onStateChange?: (ev: { data: number }) => void;
              onPlaybackRateChange?: (ev: { data: number }) => void;
              onError?: (ev: { data: number }) => void;
            };
          }
        ) => YtPlayerLike;
      };
      onYouTubeIframeAPIReady?: () => void;
    };
    const w = window as unknown as WinYT;

    const mount = () => {
      if (cancelled || !ytHostRef.current || !w.YT?.Player) return;
      ytHostRef.current.innerHTML = '';
      const div = document.createElement('div');
      ytHostRef.current.appendChild(div);
      const safeOrigin = typeof window !== 'undefined' ? window.location.origin : '';
      ytPlayerRef.current = new w.YT.Player(div, {
        videoId: vid,
        host: 'https://www.youtube.com',
        width: '100%',
        height: '100%',
        playerVars: {
          rel: 0,
          modestbranding: 1,
          playsinline: 1,
          enablejsapi: 1,
          ...(safeOrigin ? { origin: safeOrigin } : {}),
        },
        events: {
          onReady: () => {
            if (cancelled || myGen !== playbackGenRef.current) return;
            setMediaState('READY');
            try {
              ytPlayerRef.current?.setPlaybackRate?.(speedRef.current);
            } catch {
              // ignore
            }
          },
          onStateChange: (ev) => {
            if (cancelled || myGen !== playbackGenRef.current) return;
            const st = Number(ev.data);
            if (st === 1) {
              seekGuardRef.current.isBuffering = false;
              setIsPlaying(true);
              setMediaState('PLAYING');
            } else if (st === 3) {
              seekGuardRef.current.isBuffering = true;
              setMediaState('BUFFERING');
            } else if (st === 2) {
              seekGuardRef.current.isBuffering = false;
              setIsPlaying(false);
              setMediaState('PAUSED');
              try {
                const t = Number(ytPlayerRef.current?.getCurrentTime?.() || 0);
                seekGuardRef.current.lastRawMs = Math.round(t * 1000);
                seekGuardRef.current.lastStableTimeMs = Math.round(t * 1000);
                lastReportedSecRef.current = t;
                setYtTimeSec(t);
              } catch {
                // ignore
              }
            } else if (st === 0) {
              seekGuardRef.current.isBuffering = false;
              setIsPlaying(false);
              setMediaState('ENDED');
            } else {
              seekGuardRef.current.isBuffering = false;
              setIsPlaying(false);
              setMediaState('READY');
            }
          },
          onPlaybackRateChange: (ev) => {
            if (cancelled || myGen !== playbackGenRef.current) return;
            const r = Number(ev.data);
            if (Number.isFinite(r) && r > 0) setSpeed(r);
          },
          onError: (ev) => {
            if (cancelled || myGen !== playbackGenRef.current) return;
            seekGuardRef.current.isBuffering = false;
            setIsPlaying(false);
            setMediaState('ERROR');
            showToast(`Trình phát YouTube báo lỗi mã ${Number(ev.data)}.`);
          },
        },
      });
    };

    if (w.YT?.Player) {
      mount();
    } else {
      const prev = w.onYouTubeIframeAPIReady;
      w.onYouTubeIframeAPIReady = () => {
        prev?.();
        mount();
      };
      if (!document.getElementById('yt-iframe-api-script')) {
        const s = document.createElement('script');
        s.id = 'yt-iframe-api-script';
        s.src = 'https://www.youtube.com/iframe_api';
        document.head.appendChild(s);
      }
    }

    return () => {
      cancelled = true;
    };
  }, [activeLesson?.video_id]);

  // Apply speed to YT player
  useEffect(() => {
    try {
      ytPlayerRef.current?.setPlaybackRate?.(speed);
    } catch {
      // ignore
    }
  }, [speed]);

  const currentSeg = activeLesson?.sentences?.[sentIdx] || null;
  const translatedKeysRef = useRef<Set<string>>(new Set());
  const [translatingViActive, setTranslatingViActive] = useState(false);

  const requestMissingViWindow = useCallback(
    async (forceRetryCurrent = false) => {
      const vid = activeLesson?.video_id;
      const list = activeLesson?.sentences || [];
      if (!vid || list.length === 0) return;
      if (!forceRetryCurrent && subtitleMode !== 'vi' && subtitleMode !== 'bilingual') return;

      const startW = forceRetryCurrent ? sentIdx : Math.max(0, sentIdx - 2);
      const endW = forceRetryCurrent ? sentIdx + 1 : Math.min(list.length, sentIdx + 18);
      const batch: Array<{ idx: number; text: string }> = [];
      for (let i = startW; i < endW; i += 1) {
        const seg = list[i];
        if (!seg || (seg.vi || seg.text_vi || '').trim()) continue;
        const key = `${vid}:${seg.idx}`;
        if (!forceRetryCurrent && translatedKeysRef.current.has(key)) continue;
        translatedKeysRef.current.add(key);
        batch.push({ idx: seg.idx, text: seg.text });
      }
      if (batch.length === 0) return;

      setTranslatingViActive(true);
      try {
        const res = await apiPost<{
          ok?: boolean;
          translations?: Array<{ idx: number; vi?: string; source?: string }>;
        }>('/api/youtube/translate-segments', { video_id: vid, items: batch });
        const mapVi = new Map<number, string>();
        for (const t of res?.translations || []) {
          if (t?.vi && t.vi.trim()) mapVi.set(t.idx, t.vi.trim());
        }
        if (mapVi.size > 0) {
          setActiveLesson((prev) => {
            if (!prev || prev.video_id !== vid) return prev;
            const nextSents = (prev.sentences || []).map((s) => {
              const found = mapVi.get(s.idx);
              return found ? { ...s, vi: found, text_vi: found } : s;
            });
            return { ...prev, sentences: nextSents, segments: nextSents };
          });
        } else if (forceRetryCurrent) {
          batch.forEach((b) => translatedKeysRef.current.delete(`${vid}:${b.idx}`));
        }
      } catch {
        batch.forEach((b) => translatedKeysRef.current.delete(`${vid}:${b.idx}`));
      } finally {
        setTranslatingViActive(false);
      }
    },
    [activeLesson?.video_id, activeLesson?.sentences, sentIdx, subtitleMode]
  );

  useEffect(() => {
    void requestMissingViWindow(false);
  }, [requestMissingViWindow]);

  const playSentence = useCallback(
    (idx: number) => {
      const s = activeLesson?.sentences?.[idx];
      if (!s) return;
      resumeSharedAudioContext();
      const startSec = Math.max(0, Number(s.start_sec || 0) - 0.12);
      const startMs = Math.round(startSec * 1000);
      seekGuardRef.current.seekSeq += 1;
      seekGuardRef.current.pendingSeekTargetMs = startMs;
      seekGuardRef.current.pendingSeekStartedAt = Date.now();
      seekGuardRef.current.lastStableTimeMs = startMs;
      setYtTimeSec(startSec);
      zopaAudio.stopAll();
      if (ytPlayerRef.current?.seekTo) {
        try {
          ytPlayerRef.current.setPlaybackRate?.(speed);
          ytPlayerRef.current.seekTo(startSec, true);
          ytPlayerRef.current.playVideo?.();
          setIsPlaying(true);
          return;
        } catch {
          // fallback below
        }
      }
      void zopaAudio.playTts(s.text, accent === 'UK' ? 'UK' : 'US', speed);
    },
    [accent, activeLesson?.sentences, speed]
  );

  const selectSentence = useCallback(
    (idx: number, autoPlay = true) => {
      const len = activeLesson?.sentences?.length || 0;
      if (!len) return;
      const clamped = Math.max(0, Math.min(len - 1, idx));
      setSentIdx(clamped);
      resetSentenceExerciseState();
      if (autoPlay) playSentence(clamped);
    },
    [activeLesson?.sentences?.length, playSentence, resetSentenceExerciseState]
  );

  // Keep active Auto Transcript item scrolled into view
  useEffect(() => {
    if (activeTranscriptRef.current) {
      activeTranscriptRef.current.scrollIntoView({
        behavior: reducedMotion ? 'auto' : 'smooth',
        block: 'nearest',
      });
    }
  }, [sentIdx, reducedMotion]);

  const timedVideoLines: TimedLineBase[] = useMemo(() => {
    const list = activeLesson?.sentences || [];
    return list.map((seg, i) => {
      const sMs = Math.max(0, Math.round(Number(seg.start_sec || 0) * 1000));
      const rawEndMs = sMs + Math.max(900, Math.round(Number(seg.duration_sec || 4) * 1000));
      const next = list[i + 1];
      const nextStartMs = next ? Math.round(Number(next.start_sec || 0) * 1000) : rawEndMs;
      const eMs = nextStartMs > sMs ? Math.min(rawEndMs, nextStartMs) : rawEndMs;
      return { start_ms: sMs, end_ms: Math.max(sMs + 400, eMs) };
    });
  }, [activeLesson?.sentences]);
  const timedVideoLinesRef = useRef(timedVideoLines);
  timedVideoLinesRef.current = timedVideoLines;

  // Lightweight state check for direct YouTube iframe play/seek gestures when idle/paused
  useEffect(() => {
    if (!activeLesson?.video_id) return;
    const poll = window.setInterval(() => {
      const yt = ytPlayerRef.current;
      if (!yt?.getPlayerState) return;
      try {
        const st = Number(yt.getPlayerState());
        if (st === 1 && !isPlayingRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsPlaying(true);
          setMediaState('PLAYING');
        } else if (st === 2 && isPlayingRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsPlaying(false);
          setMediaState('PAUSED');
        }
      } catch {
        // ignore
      }
    }, 250);
    return () => window.clearInterval(poll);
  }, [activeLesson?.video_id]);

  // Real-clock rAF loop: runs ONLY when PLAYING / BUFFERING / SEEKING; zero dependency churn on sentIdx
  useEffect(() => {
    if (!activeLesson) return;
    if (!isPlaying && mediaState !== 'BUFFERING' && mediaState !== 'SEEKING' && seekGuardRef.current.pendingSeekTargetMs === null) {
      return;
    }

    const loop = () => {
      if (ytPlayerRef.current?.getCurrentTime) {
        try {
          if (isPlayingRef.current && ytPlayerRef.current.getPlayerState) {
            const ytState = Number(ytPlayerRef.current.getPlayerState());
            if (ytState === 2) {
              setIsPlaying(false);
              setMediaState('PAUSED');
              return;
            } else if (ytState === 0) {
              setIsPlaying(false);
              setMediaState('ENDED');
              return;
            }
          }
          const rawMs = Math.round(Number(ytPlayerRef.current.getCurrentTime() || 0) * 1000);
          const stableMs = resolveClockWithSeekHold(
            seekGuardRef.current,
            rawMs,
            'youtube',
            isPlayingRef.current,
            speedRef.current
          );
          const now = stableMs / 1000;
          if (Math.abs(now - lastReportedSecRef.current) >= 0.03) {
            lastReportedSecRef.current = now;
            setYtTimeSec(now);
          }
          const wallNow = Date.now();
          const seg = activeLesson?.sentences?.[sentIdxRef.current] || null;

          if (isPlayingRef.current && abPointARef.current !== null && abPointBRef.current !== null && abPointBRef.current > abPointARef.current + 0.4) {
            if ((now >= abPointBRef.current || now < abPointARef.current - 0.35) && wallNow - lastAbSeekRef.current > 450) {
              lastAbSeekRef.current = wallNow;
              const targetMs = Math.round(abPointARef.current * 1000);
              seekGuardRef.current.pendingSeekTargetMs = targetMs;
              seekGuardRef.current.pendingSeekStartedAt = Date.now();
              ytPlayerRef.current.seekTo?.(abPointARef.current, true);
            }
          } else if (isPlayingRef.current && loopSentenceRef.current && seg) {
            const startSec = Math.max(0, Number(seg.start_sec || 0) - 0.08);
            const endSec = Number(seg.start_sec || 0) + Math.max(1.2, Number(seg.duration_sec || 4)) + 0.15;
            if ((now >= endSec || now < startSec - 0.35) && wallNow - lastAbSeekRef.current > 450) {
              lastAbSeekRef.current = wallNow;
              const targetMs = Math.round(startSec * 1000);
              seekGuardRef.current.pendingSeekTargetMs = targetMs;
              seekGuardRef.current.pendingSeekStartedAt = Date.now();
              ytPlayerRef.current.seekTo?.(startSec, true);
            }
          } else if (isPlayingRef.current && autoStopEndRef.current && seg) {
            const endSec = Number(seg.start_sec || 0) + Math.max(1.2, Number(seg.duration_sec || 4)) + 0.15;
            if (now >= endSec) {
              ytPlayerRef.current.pauseVideo?.();
              setIsPlaying(false);
              setMediaState('PAUSED');
            }
          } else if (
            isPlayingRef.current &&
            !autoStopEndRef.current &&
            timedVideoLinesRef.current.length &&
            seekGuardRef.current.pendingSeekTargetMs === null
          ) {
            const matchIdx = findActiveLyricIndex(timedVideoLinesRef.current, stableMs, 0, mediaStateRef.current);
            if (matchIdx >= 0 && matchIdx !== sentIdxRef.current) {
              setSentIdx(matchIdx);
            }
          }
        } catch {
          // ignore
        }
      }
      rafIdRef.current = requestAnimationFrame(loop);
    };

    rafIdRef.current = requestAnimationFrame(loop);
    return () => {
      if (rafIdRef.current !== null) {
        cancelAnimationFrame(rafIdRef.current);
        rafIdRef.current = null;
      }
    };
  }, [activeLesson, isPlaying, mediaState]);

  // Publish live telemetry for VideoStudio playback QA
  useEffect(() => {
    if (!activeLesson) return;
    const nowMs = Math.round(ytTimeSec * 1000);
    const lines = timedVideoLines;
    const activeLn = lines[sentIdx] || null;
    publishMediaTelemetry({
      trackId: activeLesson.id || activeLesson.video_id,
      mediaId: activeLesson.id || activeLesson.video_id,
      trackSlug: activeLesson.video_id,
      videoId: activeLesson.video_id,
      recordingVersion: 'youtube_video_lesson',
      adapter: 'youtube',
      timingStatus: lines.length ? 'VERIFIED_SYNCED' : 'MISSING_TRANSCRIPT',
      coverageRatio: lines.length ? 1 : 0,
      playbackState: toLegacyPlaybackState(mediaState),
      stateMachine: mediaState,
      playbackRate: speed,
      currentTimeMs: nowMs,
      durationMs: Math.max(1000, Math.round((activeLesson.duration_sec || 0) * 1000)),
      effectiveOffsetMs: 0,
      activeLineIdx: lines.length && mediaState !== 'IDLE' ? sentIdx : -1,
      activeSentenceIndex: lines.length && mediaState !== 'IDLE' ? sentIdx : -1,
      activeWordIndex: -1,
      sentenceStartMs: activeLn ? activeLn.start_ms : null,
      sentenceEndMs: activeLn ? activeLn.end_ms : null,
      lineCount: lines.length,
      seekSeq: seekGuardRef.current.seekSeq,
      seekHistory: [],
      p50ErrMs: 0,
      p95ErrMs: 0,
      maxErrMs: 0,
    });
  }, [activeLesson, mediaState, sentIdx, speed, timedVideoLines, ytTimeSec]);

  const togglePlayPause = useCallback(() => {
    if (ytPlayerRef.current) {
      if (isPlaying) {
        ytPlayerRef.current.pauseVideo?.();
        setIsPlaying(false);
      } else {
        ytPlayerRef.current.playVideo?.();
        setIsPlaying(true);
      }
    } else if (currentSeg) {
      void zopaAudio.playTts(currentSeg.text, accent === 'UK' ? 'UK' : 'US', speed);
    }
  }, [accent, currentSeg, isPlaying, speed]);

  const handleSetA = useCallback(() => {
    const t = ytPlayerRef.current?.getCurrentTime ? Number(ytPlayerRef.current.getCurrentTime() || 0) : ytTimeSec;
    setAbPointA(t);
    showToast(`Đã đặt điểm lặp A tại ${formatDuration(t)}`);
  }, [showToast, ytTimeSec]);

  const handleSetB = useCallback(() => {
    const t = ytPlayerRef.current?.getCurrentTime ? Number(ytPlayerRef.current.getCurrentTime() || 0) : ytTimeSec;
    if (abPointA !== null && t <= abPointA + 0.4) {
      showToast('Điểm B phải sau điểm A ít nhất 0.4s.');
      return;
    }
    setAbPointB(t);
    showToast(`Đã đặt điểm lặp B tại ${formatDuration(t)}`);
  }, [abPointA, showToast, ytTimeSec]);

  // Global keyboard shortcuts (NEVER intercepts Tab, safely ignored inside inputs)
  useEffect(() => {
    if (!activeLesson) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && lookupWord) {
        setLookupWord(null);
        return;
      }
      if (e.key === 'Escape' && transcriptDrawerOpen) {
        setTranscriptDrawerOpen(false);
        return;
      }
      if (e.key === 'Tab') return;
      if (isEditableTarget(e.target) || isEditableTarget(document.activeElement)) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.code === 'Space') {
        e.preventDefault();
        togglePlayPause();
      } else if (e.key === 'r' || e.key === 'R') {
        e.preventDefault();
        playSentence(sentIdx);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        selectSentence(sentIdx - 1, true);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        selectSentence(sentIdx + 1, true);
      } else if (e.key === '[') {
        e.preventDefault();
        handleSetA();
      } else if (e.key === ']') {
        e.preventDefault();
        handleSetB();
      } else if (e.key === 's' || e.key === 'S') {
        e.preventDefault();
        setSubtitleMode((prev) => {
          const next = SUBTITLE_ORDER[(SUBTITLE_ORDER.indexOf(prev) + 1) % SUBTITLE_ORDER.length];
          showToast(`Phụ đề: ${SUBTITLE_LABELS[next]}`);
          return next;
        });
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeLesson, handleSetA, handleSetB, lookupWord, playSentence, selectSentence, sentIdx, showToast, togglePlayPause, transcriptDrawerOpen]);

  // Interactive word lookup popover via /api/dictionary/word/{word} with fallback
  const handleWordClick = async (rawTok: string) => {
    const clean = rawTok.replace(/[^A-Za-z'-]/g, '').replace(/^'+|'+$/g, '').trim();
    if (!clean) return;
    setLookupLoading(true);
    internalVideoAudioRef.current = true;
    void zopaAudio.playWord(clean, accent === 'UK' ? 'UK' : 'US').finally(() => {
      internalVideoAudioRef.current = false;
    });
    try {
      let info: LookupWordInfo;
      try {
        info = await apiGet<LookupWordInfo>(`/api/dictionary/word/${encodeURIComponent(clean.toLowerCase())}`);
      } catch {
        info = await apiGet<LookupWordInfo>(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      }
      setLookupWord({ ...info, word: info.word || clean });
    } catch {
      setLookupWord({ word: clean, meaning_vi: 'Đã phát âm từ vựng.' });
    } finally {
      setLookupLoading(false);
    }
  };

  const handleSaveToNotebook = async () => {
    if (!lookupWord) return;
    setSavingNote(true);
    try {
      const content = [
        lookupWord.ipa || lookupWord.ipa_uk ? `/${lookupWord.ipa || lookupWord.ipa_uk}/` : '',
        lookupWord.pos ? `(${lookupWord.pos})` : '',
        lookupWord.meaning_vi || lookupWord.meaning_en || lookupWord.definition_en || '',
        currentSeg ? `Ngữ cảnh: "${currentSeg.text}"` : '',
      ]
        .filter(Boolean)
        .join(' — ');
      await apiPost('/api/notes', {
        word_or_title: lookupWord.word,
        content,
        tags: 'video-vocab',
      });
      showToast(`Đã lưu "${lookupWord.word}" vào Sổ tay!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi lưu vào Sổ tay.');
    } finally {
      setSavingNote(false);
    }
  };

  const handleAddToSrs = async () => {
    if (!lookupWord) return;
    setSavingSrs(true);
    try {
      await apiPost('/api/srs/add', { word: lookupWord.word });
      setLookupWord((prev) => (prev ? { ...prev, in_srs: 1 } : null));
      showToast(`Đã thêm "${lookupWord.word}" vào bộ thẻ SRS!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi thêm vào SRS.');
    } finally {
      setSavingSrs(false);
    }
  };

  const renderClickableText = (text: string, customClass = '') =>
    text.split(/(\s+)/).map((tok, i) =>
      /^\s+$/.test(tok) ? (
        tok
      ) : (
        <button
          key={i}
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            void handleWordClick(tok);
          }}
          className={`inline rounded px-0.5 text-left transition hover:bg-sky-500/25 hover:text-sky-200 focus-visible:outline-2 focus-visible:outline-sky-400 ${customClass}`}
          title="Bấm để tra nghĩa, nghe UK/US & lưu SRS"
        >
          {tok}
        </button>
      )
    );

  // Dictation check (LCS word diff)
  const handleCheckDictation = async () => {
    if (!currentSeg || !activeLesson) return;
    const res = computeLcsDiff(currentSeg.text, dictInput);
    setDictResult(res);
    setDictAnswerShown(true);
    setSentenceScores((prev) => ({ ...prev, [sentIdx]: res.pct }));
    if (res.pct >= 80) {
      zopaBus.emitEvent('answer_correct', { source: 'video_dictation', score: res.pct });
      void apiPost('/api/companion/event', {
        event_type: 'answer_correct',
        meta: { source: 'video_dictation', score: res.pct },
      }).catch(() => {});
    }
    try {
      await apiPost(`/api/youtube/lesson/${encodeURIComponent(activeLesson.video_id)}/score`, {
        mode: 'dictation',
        score: res.pct,
        last_sentence_idx: sentIdx,
      });
    } catch {
      // ignore non-critical sync
    }
  };

  // Fill in the blanks structure for current sentence
  const fillTokens = useMemo(() => {
    if (!currentSeg) return [];
    const words = currentSeg.text.trim().split(/\s+/).filter(Boolean);
    const blankSet = new Set<number>();
    words.forEach((w, i) => {
      if (w.replace(/[^A-Za-z]/g, '').length >= 4 && i % 3 === 1) blankSet.add(i);
    });
    if (!blankSet.size && words.length > 0) blankSet.add(words.length - 1);
    return words.map((raw, idx) => {
      const clean = raw.replace(/[^A-Za-z0-9'-]/g, '');
      const trail = raw.slice(clean.length);
      return { idx, raw, clean, trail, isBlank: blankSet.has(idx) && clean.length > 0 };
    });
  }, [currentSeg]);

  const handleCheckFill = async () => {
    if (!activeLesson) return;
    const blanks = fillTokens.filter((t) => t.isBlank);
    let okCount = 0;
    blanks.forEach((b) => {
      if (normalizeWord(fillInputs[b.idx] || '') === normalizeWord(b.clean)) {
        okCount += 1;
      }
    });
    const pct = blanks.length ? Math.round((okCount / blanks.length) * 100) : 100;
    setFillChecked(true);
    setSentenceScores((prev) => ({ ...prev, [sentIdx]: pct }));
    try {
      await apiPost(`/api/youtube/lesson/${encodeURIComponent(activeLesson.video_id)}/score`, {
        mode: 'fill',
        score: pct,
        last_sentence_idx: sentIdx,
      });
    } catch {
      // ignore
    }
  };

  // Consent-gated Shadowing MediaRecorder (M-042)
  const startShadowRecording = async () => {
    if (!micConsentGranted) return;
    try {
      setShadowTranscript('');
      if (recordedBlobUrlRef.current) {
        URL.revokeObjectURL(recordedBlobUrlRef.current);
        recordedBlobUrlRef.current = null;
        setRecordedBlobUrl(null);
      }

      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      recordedChunksRef.current = [];

      const recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) recordedChunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        if (recordedChunksRef.current.length > 0) {
          const blob = new Blob(recordedChunksRef.current, { type: 'audio/webm' });
          const url = URL.createObjectURL(blob);
          recordedBlobUrlRef.current = url;
          setRecordedBlobUrl(url);
          shadowHistoryUrlsRef.current.push(url);
          const ctx = shadowStopCtxRef.current;
          setShadowHistory((prev) => [
            {
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
              sentenceIdx: ctx.sentIdx,
              sentenceText: ctx.text,
              durationSec: Math.max(1, ctx.recSec),
              blobUrl: url,
              transcript: ctx.transcript,
              score: null,
              timestamp: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
            },
            ...prev.slice(0, 9),
          ]);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();

      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const actx = new AudioCtx();
      audioCtxRef.current = actx;
      const src = actx.createMediaStreamSource(stream);
      const analyser = actx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      analyserRef.current = analyser;

      const buf = new Uint8Array(analyser.frequencyBinCount);
      const updateLevel = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteTimeDomainData(buf);
        let sumSq = 0;
        for (let i = 0; i < buf.length; i++) {
          const v = (buf[i] - 128) / 128;
          sumSq += v * v;
        }
        const rms = Math.sqrt(sumSq / buf.length);
        const pct = rms < 0.004 ? 0 : Math.min(100, Math.round(rms * 280));
        setAudioLevel(pct);
        setRmsBars((prev) => [...prev.slice(1), Math.max(4, pct)]);
        levelRafRef.current = requestAnimationFrame(updateLevel);
      };
      levelRafRef.current = requestAnimationFrame(updateLevel);

      setRecSeconds(0);
      recTimerRef.current = window.setInterval(() => setRecSeconds((s) => s + 1), 1000);

      const SR =
        (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
          .SpeechRecognition ||
        (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
      if (SR) {
        const rec = new SR() as {
          lang: string;
          interimResults: boolean;
          continuous: boolean;
          onresult: (ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
          start: () => void;
          stop: () => void;
        };
        rec.lang = 'en-US';
        rec.interimResults = true;
        rec.continuous = true;
        rec.onresult = (ev) => {
          let full = '';
          for (let i = 0; i < ev.results.length; i++) full += ev.results[i][0].transcript + ' ';
          setShadowTranscript(full.trim());
        };
        speechRecRef.current = rec;
        try {
          rec.start();
        } catch {
          // ignore
        }
      }

      setIsRecording(true);
    } catch {
      showToast('Không truy cập được Micro — hãy kiểm tra quyền Micro trên trình duyệt.');
      stopRecordingResources();
    }
  };

  const stopShadowRecording = () => {
    shadowStopCtxRef.current = {
      sentIdx,
      text: currentSeg?.text || '',
      recSec: recSeconds,
      transcript: shadowTranscript.trim(),
    };
    stopRecordingResources();
  };

  const handleExportVoice = () => {
    if (!recordedBlobUrl) {
      setLearningMode('shadowing');
      setRightTab('shadowing');
      showToast('Hãy ghi âm giọng nói của bạn ở tab Shadowing trước khi xuất file.');
      return;
    }
    const a = document.createElement('a');
    a.href = recordedBlobUrl;
    a.download = `zopalish-shadow-${activeLesson?.video_id || 'clip'}-s${sentIdx + 1}.webm`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    showToast('Đã xuất bản thu giọng nói của bạn (.webm)!');
  };

  const handleFinishLesson = async () => {
    if (!activeLesson) return;
    const vals = Object.values(sentenceScores);
    const avg = vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0;
    try {
      await apiPost(`/api/youtube/lesson/${encodeURIComponent(activeLesson.video_id)}/score`, {
        mode: learningMode,
        score: avg,
        last_sentence_idx: sentIdx,
      });
      showToast(vals.length ? `Đã lưu tổng kết (${avg}%)!` : 'Đã lưu tiến độ câu hiện tại!');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi lưu kết quả.');
    }
  };

  const avgScore = useMemo(() => {
    const vals = Object.values(sentenceScores);
    return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0;
  }, [sentenceScores]);

  // Unique vocabulary tokens extracted strictly from actual transcript sentences
  const videoVocabList = useMemo(() => {
    if (!activeLesson?.sentences?.length) return [];
    const seen = new Map<string, { word: string; count: number; band: 'A1-A2' | 'B1-B2' | 'C1-C2' }>();
    for (const seg of activeLesson.sentences) {
      const matches = seg.text.match(/[A-Za-z']{3,}/g) || [];
      for (const raw of matches) {
        const lower = raw.toLowerCase().replace(/^'+|'+$/g, '');
        if (!lower || lower.length < 3 || STOPWORDS.has(lower)) continue;
        const cur = seen.get(lower);
        if (cur) {
          cur.count += 1;
        } else {
          seen.set(lower, { word: lower, count: 1, band: classifyApproxCefr(lower) });
        }
      }
    }
    return Array.from(seen.values())
      .sort((a, b) => b.count - a.count || a.word.localeCompare(b.word))
      .slice(0, 48);
  }, [activeLesson?.sentences]);

  if (activeLesson) {
    const sentences = activeLesson.sentences || [];
    const currentVi = currentSeg?.vi || currentSeg?.text_vi || '';
    const progressPct = sentences.length > 0 ? Math.round(((sentIdx + 1) / sentences.length) * 100) : 0;
    const hideCurrentEnglish =
      (learningMode === 'dictation' && !dictAnswerShown) ||
      (learningMode === 'fill' && !fillChecked);

    const switchRightTab = (nextTab: VideoRightTab) => {
      if (isRecording && nextTab !== 'shadowing') {
        stopRecordingResources();
      }
      setRightTab(nextTab);
      if (
        nextTab === 'watch' ||
        nextTab === 'fill' ||
        nextTab === 'dictation' ||
        nextTab === 'shadowing'
      ) {
        setLearningMode(nextTab);
      }
    };

    const currentSentenceKeywords = (() => {
      if (!currentSeg?.text) return [];
      const seen = new Set<string>();
      const out: string[] = [];
      const matches = currentSeg.text.match(/[A-Za-z']{3,}/g) || [];
      for (const raw of matches) {
        const clean = raw.toLowerCase().replace(/^'+|'+$/g, '');
        if (!clean || clean.length < 3 || STOPWORDS.has(clean) || seen.has(clean)) continue;
        seen.add(clean);
        out.push(clean);
        if (out.length >= 10) break;
      }
      return out;
    })();

    const rightPanelOptions: Array<{
      value: VideoRightTab;
      label: string;
      icon: React.ReactNode;
      badge?: React.ReactNode;
    }> = [
      { value: 'watch', label: 'Nghe hiểu', icon: <Headphones className="h-3.5 w-3.5" /> },
      { value: 'fill', label: 'Điền khuyết', icon: <BookOpen className="h-3.5 w-3.5" /> },
      { value: 'dictation', label: 'Chép chính tả', icon: <PenLine className="h-3.5 w-3.5" /> },
      { value: 'shadowing', label: 'Shadowing', icon: <Mic className="h-3.5 w-3.5" /> },
      {
        value: 'transcript',
        label: 'Phụ đề đầy đủ',
        icon: <FileText className="h-3.5 w-3.5" />,
        badge: (
          <span className="rounded-full bg-slate-200/80 px-1.5 py-0.2 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
            {sentences.length}
          </span>
        ),
      },
      {
        value: 'vocab',
        label: 'Từ vựng & Ghi chú',
        icon: <BookmarkPlus className="h-3.5 w-3.5" />,
      },
    ];

    const renderTranscriptList = () => (
      <div className="zopa-scrollbar max-h-[480px] divide-y divide-slate-800/80 overflow-y-auto rounded-2xl bg-[#111622] text-slate-100">
        {sentences.map((s, idx) => {
          const isAct = idx === sentIdx;
          const sc = sentenceScores[idx];
          const segVi = s.vi || s.text_vi || '';
          const maskThisLine = isAct && hideCurrentEnglish;
          return (
            <div
              key={idx}
              ref={isAct ? activeTranscriptRef : null}
              onClick={() => selectSentence(idx, true)}
              className={`cursor-pointer px-3.5 py-2.5 text-xs transition ${
                isAct ? 'bg-slate-700/60' : 'hover:bg-slate-800/60'
              }`}
            >
              <div className="flex items-start gap-2.5">
                <span
                  className={`mt-0.5 inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                    isAct
                      ? 'bg-white text-slate-900'
                      : 'border border-slate-700 bg-slate-900 text-slate-300'
                  }`}
                >
                  {isAct && <Play className="h-2.5 w-2.5 fill-current" />}
                  {formatDuration(s.start_sec)}
                </span>

                <div className="min-w-0 flex-1 space-y-0.5">
                  {maskThisLine ? (
                    <p className="italic text-amber-300/90">
                      [Câu #{idx + 1} đang ẩn để bạn tự luyện — hoàn tất kiểm tra hoặc bấm Hiện đáp án để xem]
                    </p>
                  ) : subtitleMode !== 'hidden' ? (
                    <>
                      {(subtitleMode === 'en' || subtitleMode === 'bilingual') && (
                        <p className="leading-relaxed text-slate-100">
                          {renderClickableText(s.text)}
                        </p>
                      )}
                      {(subtitleMode === 'vi' || subtitleMode === 'bilingual') && segVi && (
                        <p className="italic text-slate-400">{segVi}</p>
                      )}
                    </>
                  ) : (
                    <p className="italic text-slate-500">Nhấn để nghe câu #{idx + 1}</p>
                  )}
                </div>

                {sc !== undefined && (
                  <span
                    className={`shrink-0 font-mono text-[11px] font-bold ${
                      sc >= 80 ? 'text-emerald-400' : 'text-amber-400'
                    }`}
                  >
                    {sc}%
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    );

    const renderDictionaryPopover = () =>
      (lookupWord || lookupLoading) && (
        <div
          role="dialog"
          aria-label="Tra từ nhanh"
          className="zopa-card space-y-2 border-indigo-300 bg-indigo-50/95 p-3.5 text-xs shadow-lg dark:border-indigo-700 dark:bg-indigo-950/90"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-extrabold text-indigo-950 dark:text-white">
                  {lookupWord?.word || 'Đang tra từ...'}
                </span>
                {(lookupWord?.ipa || lookupWord?.ipa_uk) && (
                  <span className="font-mono text-indigo-700 dark:text-indigo-300">
                    /{lookupWord.ipa || lookupWord.ipa_uk}/
                  </span>
                )}
                {lookupWord?.pos && (
                  <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-900 dark:text-slate-300">
                    {lookupWord.pos}
                  </span>
                )}
              </div>
              <p className="mt-1 text-slate-700 dark:text-slate-200">
                {lookupWord?.meaning_vi || lookupWord?.meaning_en || lookupWord?.definition_en || ''}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setLookupWord(null)}
              aria-label="Đóng tra từ (Esc)"
              className="rounded-lg p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {lookupWord && (
            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(lookupWord.word, 'UK')}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                🇬🇧 UK
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(lookupWord.word, 'US')}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                🇺🇸 US
              </button>
              <button
                type="button"
                disabled={savingNote}
                onClick={() => void handleSaveToNotebook()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <BookmarkPlus className="h-3.5 w-3.5" />
                <span>Lưu Sổ tay</span>
              </button>
              <button
                type="button"
                disabled={savingSrs}
                onClick={() => void handleAddToSrs()}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>{lookupWord.in_srs ? 'Đã trong SRS' : 'Thêm SRS'}</span>
              </button>
            </div>
          )}
        </div>
      );

    return (
      <div className="space-y-3">
        {/* Compact Studio Top Strip: Back, Sentence Progress, Focused View, Transcript Drawer, Save */}
        <div
          data-video-row="1"
          className="aurora-glass flex flex-wrap items-center justify-between gap-2 rounded-2xl px-3.5 py-2"
        >
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => {
                cleanupVideoStudio();
                setActiveLesson(null);
              }}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-slate-200/80 bg-white/85 px-2.5 py-1 text-xs font-bold text-slate-700 transition hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Danh sách</span>
            </button>

            {sentences.length > 0 && (
              <div className="flex items-center gap-2 rounded-xl border border-slate-200/70 bg-white/75 px-2.5 py-1 dark:border-slate-700/80 dark:bg-slate-900/80">
                <span className="font-mono text-[11px] font-bold text-indigo-600 dark:text-sky-300">
                  {sentIdx + 1} / {sentences.length}
                </span>
                <div
                  role="progressbar"
                  aria-label="Tiến độ bài học video"
                  aria-valuenow={progressPct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  className="h-1.5 w-16 sm:w-20 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800"
                >
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-500 transition-all duration-200"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {sentences.length > 0 && (
              <button
                type="button"
                onClick={() => setTranscriptDrawerOpen((v) => !v)}
                aria-expanded={transcriptDrawerOpen}
                className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
                  transcriptDrawerOpen
                    ? 'border-sky-400 bg-sky-50 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300'
                    : 'border-slate-200/80 bg-white/80 text-slate-700 hover:border-sky-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200'
                }`}
              >
                <PanelRight className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Ngăn phụ đề</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setFocusedView((v) => !v)}
              aria-pressed={focusedView}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
                focusedView
                  ? 'border-indigo-400 bg-indigo-600 text-white'
                  : 'border-slate-200/80 bg-white/80 text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200'
              }`}
            >
              {focusedView ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{focusedView ? 'Đủ bố cục' : 'Tập trung'}</span>
            </button>

            <button
              type="button"
              onClick={() => void handleFinishLesson()}
              className="rounded-xl bg-emerald-600 px-3 py-1 text-xs font-bold text-white shadow-xs transition hover:bg-emerald-500"
            >
              Lưu &amp; Tổng kết
            </button>
          </div>
        </div>

        {toastMsg && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-800 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200"
          >
            {toastMsg}
          </div>
        )}

        {/* Fallback when video has zero transcript: still uses clean 12-col split */}
        {sentences.length === 0 ? (
          <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
            <div data-video-pane="left-player" className="min-w-0 space-y-3 lg:col-span-7">
              <div className="overflow-hidden rounded-2xl border border-slate-800 bg-black shadow-xl">
                <div className="relative aspect-video w-full bg-black">
                  <div ref={ytHostRef} className="h-full w-full" />
                </div>
              </div>
              <div data-video-meta="header" className="zopa-card flex flex-wrap items-center justify-between gap-2 p-3.5">
                <div className="min-w-0 flex-1">
                  <h1 className="truncate text-sm font-extrabold text-slate-900 dark:text-white" title={activeLesson.title}>
                    {activeLesson.title}
                  </h1>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {activeLesson.channel_name || 'YouTube'} · {activeLesson.cefr || 'B1'}
                  </p>
                </div>
                <span className="rounded-md bg-sky-500/15 px-2 py-0.5 font-mono text-[11px] font-bold text-sky-700 dark:text-sky-300">
                  {activeLesson.cefr || 'B1'}
                </span>
              </div>
            </div>

            <div data-video-pane="right-learning" className="zopa-card min-w-0 space-y-3 p-4 lg:col-span-5">
              <p className="text-xs text-slate-600 dark:text-slate-300">
                {activeLesson.notice_vi ||
                  'Video này chưa có phụ đề tự động. Bạn có thể xem trực tiếp hoặc dán phụ đề tiếng Anh để tạo bài tập ngay.'}
              </p>
              <label className="block text-xs font-bold text-slate-800 dark:text-slate-200">
                Tải file phụ đề có timestamp (.srt, .vtt, .lrc, .json) hoặc dán phụ đề:
              </label>
              <input
                type="file"
                accept=".srt,.vtt,.lrc,.json,.txt"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file || !activeLesson) return;
                  try {
                    const raw = await file.text();
                    const res = await apiPost<{
                      ok: boolean;
                      transcript_status: string;
                      has_timestamps: boolean;
                      sentences: VideoSegment[];
                      notice_vi?: string;
                    }>('/api/zopaspeech/upload-subtitle', {
                      media_key: `yt:${activeLesson.video_id}`,
                      youtube_url: activeLesson.video_id,
                      title: activeLesson.title,
                      filename: file.name,
                      content: raw,
                    });
                    if (res.has_timestamps && res.sentences?.length) {
                      setActiveLesson((prev) => (prev ? { ...prev, sentences: res.sentences, has_transcript: 1, transcript_unavailable: false } : null));
                      setSentIdx(0);
                      showToast(`Đã nạp ${res.sentences.length} câu phụ đề đồng bộ từ ${file.name}.`);
                    } else {
                      showToast(res.notice_vi || 'File văn bản chưa có timestamp; cần .srt / .vtt / .lrc để đồng bộ.');
                    }
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : 'Không thể đọc file phụ đề.');
                  }
                }}
                className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-sky-500/15 file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-sky-700 hover:file:bg-sky-500/25 dark:text-slate-300 dark:file:text-sky-300"
              />
              <textarea
                rows={5}
                value={manualSubInput}
                onChange={(e) => setManualSubInput(e.target.value)}
                placeholder="Dán nội dung .srt / .vtt / .lrc có timestamp để đồng bộ chính xác..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-900 focus:border-sky-400 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!manualSubInput.trim() || !activeLesson) {
                    showToast('Hãy dán phụ đề .srt, .vtt, .lrc hoặc chọn file.');
                    return;
                  }
                  try {
                    const res = await apiPost<{
                      ok: boolean;
                      transcript_status: string;
                      has_timestamps: boolean;
                      sentences: VideoSegment[];
                      notice_vi?: string;
                    }>('/api/zopaspeech/upload-subtitle', {
                      media_key: `yt:${activeLesson.video_id}`,
                      youtube_url: activeLesson.video_id,
                      title: activeLesson.title,
                      filename: 'pasted.srt',
                      content: manualSubInput,
                    });
                    if (!res.has_timestamps) {
                      showToast(res.notice_vi || 'Văn bản chưa có timestamp (.srt/.vtt/.lrc) nên không tự gán thời gian giả.');
                      return;
                    }
                    setActiveLesson((prev) => (prev ? { ...prev, sentences: res.sentences, has_transcript: 1, transcript_unavailable: false } : null));
                    setSentIdx(0);
                    showToast(`Đã đồng bộ ${res.sentences.length} câu phụ đề.`);
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : 'Phụ đề không hợp lệ.');
                  }
                }}
                className="rounded-xl bg-sky-600 px-4 py-2 text-xs font-bold text-white hover:bg-sky-500"
              >
                Đồng bộ phụ đề thật
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* DESKTOP 12-COL SPLIT (~58% LEFT PLAYER / ~42% RIGHT LEARNING PRACTICE) */}
            <div
              data-media-studio="true"
              className="grid grid-cols-1 items-start gap-4 rounded-3xl bg-[#17253b] p-4 text-white lg:grid-cols-12"
            >
              {/* LEFT PANE (lg:col-span-7): 1) 16:9 Player -> 2) Playback Toolbar -> 3) Active Subtitle -> 4) Compact Meta */}
              <div data-video-pane="left-player" className="min-w-0 space-y-2.5 lg:col-span-7">
                {/* 1) YouTube 16:9 Player */}
                <div className="overflow-hidden rounded-2xl border border-slate-800/90 bg-black shadow-xl">
                  <div className="relative aspect-video w-full bg-black">
                    <div ref={ytHostRef} className="h-full w-full" />
                  </div>
                </div>

                {/* 2) Compact Playback Control Toolbar */}
                <div
                  data-video-toolbar="playback"
                  className="aurora-glass flex flex-wrap items-center justify-between gap-1.5 rounded-2xl px-2.5 py-2"
                >
                  <div className="flex flex-wrap items-center gap-1">
                    <button
                      type="button"
                      onClick={togglePlayPause}
                      className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-2.5 py-1.5 text-xs font-bold text-white dark:bg-white dark:text-slate-900"
                    >
                      {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                      <span>{isPlaying ? 'Tạm dừng' : 'Phát'}</span>
                    </button>
                    <button
                      type="button"
                      onClick={stopAllPlayback}
                      title="Dừng phát"
                      aria-label="Dừng phát"
                      className="inline-flex items-center gap-1 rounded-xl border border-rose-200 bg-rose-50 px-2 py-1.5 text-xs font-bold text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300"
                    >
                      <Square className="h-3 w-3 fill-current" />
                    </button>
                    <button
                      type="button"
                      disabled={sentIdx === 0}
                      onClick={() => selectSentence(sentIdx - 1, true)}
                      className="inline-flex items-center gap-0.5 rounded-xl border border-slate-200 bg-white/85 px-2 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      title="Câu trước (←)"
                    >
                      <ChevronLeft className="h-3.5 w-3.5" />
                      <span className="hidden sm:inline">Trước</span>
                    </button>
                    <button
                      type="button"
                      disabled={sentIdx >= sentences.length - 1}
                      onClick={() => selectSentence(sentIdx + 1, true)}
                      className="inline-flex items-center gap-0.5 rounded-xl border border-slate-200 bg-white/85 px-2 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      title="Câu sau (→)"
                    >
                      <span className="hidden sm:inline">Sau</span>
                      <ChevronRight className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => playSentence(sentIdx)}
                      className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700"
                      title="Phát lại câu (R)"
                    >
                      <RotateCcw className="h-3 w-3" />
                      <span>Phát lại</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const next = !loopSentence;
                        setLoopSentence(next);
                        showToast(next ? 'Đã bật Lặp câu hiện tại' : 'Đã tắt Lặp câu');
                      }}
                      aria-pressed={loopSentence}
                      className={`inline-flex items-center gap-1 rounded-xl px-2.5 py-1.5 text-xs font-bold transition ${
                        loopSentence
                          ? 'bg-sky-600 text-white shadow-xs'
                          : 'border border-slate-200 bg-white/85 text-slate-700 hover:border-sky-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                      title="Lặp câu hiện tại"
                    >
                      <Repeat className="h-3 w-3" />
                      <span>Lặp câu</span>
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center gap-1 text-xs">
                    <button
                      type="button"
                      onClick={handleSetA}
                      className={`inline-flex items-center gap-1 rounded-xl px-2 py-1.5 font-mono text-[11px] font-bold ${
                        abPointA !== null
                          ? 'bg-indigo-600 text-white'
                          : 'border border-slate-200 bg-white/85 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                      title="Đặt điểm A ([)"
                    >
                      <span>Đặt A{abPointA !== null ? ` ${formatDuration(abPointA)}` : ''}</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleSetB}
                      className={`inline-flex items-center gap-1 rounded-xl px-2 py-1.5 font-mono text-[11px] font-bold ${
                        abPointB !== null
                          ? 'bg-cyan-600 text-white'
                          : 'border border-slate-200 bg-white/85 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                      title="Đặt điểm B (])"
                    >
                      <span>Đặt B{abPointB !== null ? ` ${formatDuration(abPointB)}` : ''}</span>
                    </button>
                    {(abPointA !== null || abPointB !== null) && (
                      <button
                        type="button"
                        onClick={() => {
                          setAbPointA(null);
                          setAbPointB(null);
                        }}
                        className="rounded-xl bg-rose-50 px-2 py-1.5 text-[11px] font-bold text-rose-700 hover:bg-rose-100 dark:bg-rose-950/50 dark:text-rose-300"
                      >
                        Xóa A-B
                      </button>
                    )}

                    <label className="inline-flex cursor-pointer items-center gap-1 rounded-xl border border-slate-200 bg-white/85 px-2 py-1.5 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      <input
                        type="checkbox"
                        checked={autoStopEnd}
                        onChange={(e) => setAutoStopEnd(e.target.checked)}
                        className="accent-indigo-600"
                      />
                      <span>Tự dừng câu</span>
                    </label>

                    <select
                      value={String(speed)}
                      onChange={(e) => setSpeed(Number(e.target.value))}
                      className="rounded-xl border border-slate-200 bg-white/85 px-2 py-1.5 font-mono text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      aria-label="Tốc độ phát"
                    >
                      {SPEED_OPTIONS.map((sp) => (
                        <option key={sp} value={String(sp)}>
                          {sp}x
                        </option>
                      ))}
                    </select>

                    <div className="inline-flex items-center rounded-xl border border-slate-200 bg-white/85 p-0.5 dark:border-slate-700 dark:bg-slate-800">
                      {SUBTITLE_ORDER.map((sm) => (
                        <button
                          key={sm}
                          type="button"
                          onClick={() => setSubtitleMode(sm)}
                          className={`rounded-lg px-1.5 py-1 text-[10px] font-bold transition ${
                            subtitleMode === sm
                              ? 'bg-indigo-600 text-white'
                              : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                          }`}
                        >
                          {SUBTITLE_LABELS[sm]}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                {/* 3) Current Synchronized Active Subtitle + Optional Vietnamese Translation Card */}
                {currentSeg && (
                  <div
                    data-video-subtitle="active"
                    className="rounded-2xl border border-slate-800 bg-[#0b101a] px-3.5 py-3 text-slate-100 shadow-lg"
                  >
                    <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-bold text-sky-300">
                        Câu #{sentIdx + 1}/{sentences.length} · {formatDuration(currentSeg.start_sec)}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playTts(currentSeg.text, 'US', 0.8)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] font-bold text-slate-200 hover:border-sky-400"
                        >
                          <Volume2 className="h-3 w-3 text-indigo-400" />
                          <span>US 0.8x</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playTts(currentSeg.text, 'UK', 0.8)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] font-bold text-slate-200 hover:border-sky-400"
                        >
                          <Volume2 className="h-3 w-3 text-sky-400" />
                          <span>UK 0.8x</span>
                        </button>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        disabled={sentIdx === 0}
                        onClick={() => selectSentence(sentIdx - 1, true)}
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-30"
                        aria-label="Câu trước"
                      >
                        <ChevronLeft className="h-4 w-4" />
                      </button>

                      <div className="min-w-0 flex-1 space-y-1 text-center">
                        {hideCurrentEnglish ? (
                          <>
                            <p className="text-xs italic text-amber-300/95">
                              [Phụ đề tiếng Anh đang ẩn để bạn tự luyện — hoàn tất kiểm tra hoặc bấm Hiện đáp án]
                            </p>
                            {(subtitleMode === 'vi' || subtitleMode === 'bilingual') &&
                              currentVi &&
                              (learningMode !== 'dictation' || dictShowViHint) && (
                                <p className="text-xs italic text-slate-300">{currentVi}</p>
                              )}
                          </>
                        ) : subtitleMode === 'hidden' ? (
                          <div className="flex items-center justify-center gap-1.5 py-1 text-xs text-slate-400">
                            <EyeOff className="h-3.5 w-3.5" />
                            <span>Phụ đề đang ẩn — nhấn phím S hoặc chọn EN/VI ở thanh điều khiển.</span>
                          </div>
                        ) : (
                          <>
                            {(subtitleMode === 'en' || subtitleMode === 'bilingual') && (
                              <p className="text-sm font-semibold leading-snug text-amber-300 sm:text-base">
                                {renderClickableText(currentSeg.text, 'hover:text-white')}
                              </p>
                            )}
                            {(subtitleMode === 'vi' || subtitleMode === 'bilingual') && (
                              <div className="flex flex-wrap items-center gap-2 text-xs italic text-slate-300">
                                {currentVi ? (
                                  <p>{currentVi}</p>
                                ) : translatingViActive ? (
                                  <p className="text-sky-300">Đang dịch phụ đề tiếng Việt...</p>
                                ) : (
                                  <>
                                    <span>Chưa có bản dịch tiếng Việt cho câu này.</span>
                                    <button
                                      type="button"
                                      data-testid="retry-translate-seg-btn"
                                      onClick={() => void requestMissingViWindow(true)}
                                      className="rounded-md border border-amber-400/50 bg-amber-500/15 px-2 py-0.5 text-[11px] font-bold not-italic text-amber-300 hover:bg-amber-500/25"
                                    >
                                      Dịch câu này
                                    </button>
                                  </>
                                )}
                              </div>
                            )}
                          </>
                        )}
                      </div>

                      <button
                        type="button"
                        disabled={sentIdx >= sentences.length - 1}
                        onClick={() => selectSentence(sentIdx + 1, true)}
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-30"
                        aria-label="Câu sau"
                      >
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                )}

                {/* 4) Compact Video Metadata Header */}
                {!focusedView && (
                  <div
                    data-video-meta="header"
                    className="zopa-card flex flex-wrap items-center justify-between gap-2.5 px-3.5 py-2.5"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <h1
                          className="min-w-0 truncate text-sm font-extrabold text-slate-900 dark:text-white"
                          title={activeLesson.title}
                        >
                          {activeLesson.title}
                        </h1>
                        <span className="shrink-0 rounded-md bg-sky-500/15 px-2 py-0.5 font-mono text-[11px] font-bold text-sky-700 dark:text-sky-300">
                          {activeLesson.cefr || 'B1'}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-slate-500 dark:text-slate-400">
                        {activeLesson.channel_name || 'YouTube'} · {sentences.length} câu ·{' '}
                        {formatDuration(activeLesson.duration_sec || 0)} ·{' '}
                        {Object.keys(sentenceScores).length > 0
                          ? `Phiên này ${avgScore}%`
                          : activeLesson.best_dictation_score
                            ? `Tốt nhất ${activeLesson.best_dictation_score}%`
                            : 'Sẵn sàng luyện tập'}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setBookmarked((prev) => !prev);
                        void handleFinishLesson();
                      }}
                      aria-pressed={bookmarked}
                      className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                        bookmarked
                          ? 'border-amber-400 bg-amber-50 text-amber-700 dark:border-amber-500/50 dark:bg-amber-950/40 dark:text-amber-300'
                          : 'border-slate-200 bg-white/80 text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      <Bookmark className={`h-3.5 w-3.5 ${bookmarked ? 'fill-current' : ''}`} />
                      <span>{bookmarked ? 'Đã lưu' : 'Đánh dấu & Lưu'}</span>
                    </button>
                  </div>
                )}
              </div>

              {/* RIGHT PANE (lg:col-span-5): Animated LiquidSegmentedControl + Learning Practice Panel */}
              <div data-video-pane="right-learning" className="min-w-0 space-y-3 lg:col-span-5">
                <LiquidSegmentedControl
                  options={rightPanelOptions}
                  value={rightTab}
                  onChange={switchRightTab}
                  layoutId="video-right-panel-pill"
                  ariaLabel="Chuyển chế độ luyện tập và phụ đề video"
                  size="sm"
                  wrap={true}
                  className="w-full"
                />

                {renderDictionaryPopover()}

                {/* Practice Panel Card */}
                {currentSeg && rightTab !== 'transcript' && rightTab !== 'vocab' && (
                  <div className="zopa-card space-y-3.5 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/70 pb-2.5 dark:border-slate-800">
                      <span className="font-mono text-xs font-bold text-indigo-600 dark:text-sky-300">
                        {rightTab === 'watch' && 'Nghe hiểu & Từ khóa câu'}
                        {rightTab === 'fill' && 'Điền khuyết từ thiếu'}
                        {rightTab === 'dictation' && 'Chép chính tả (LCS Diff)'}
                        {rightTab === 'shadowing' && 'Luyện nói Shadowing'}
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                        Câu #{sentIdx + 1}/{sentences.length}
                      </span>
                    </div>

                    {/* Tab 1: Nghe hiểu (Listen & Comprehension Practice — default!) */}
                    {rightTab === 'watch' && (
                      <div className="space-y-3">
                        <div className="rounded-2xl border border-slate-200/80 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-900/60">
                          <div className="mb-1.5 flex items-center justify-between text-[11px]">
                            <span className="font-bold uppercase tracking-wider text-indigo-600 dark:text-sky-300">
                              Câu đang nghe · {formatDuration(currentSeg.start_sec)}
                            </span>
                            <button
                              type="button"
                              onClick={() => playSentence(sentIdx)}
                              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700"
                            >
                              <Play className="h-3 w-3" />
                              <span>Nghe đoạn này</span>
                            </button>
                          </div>
                          {subtitleMode === 'hidden' ? (
                            <p className="text-xs italic text-slate-500 dark:text-slate-400">
                              Đang ẩn phụ đề — bấm vào biểu tượng EN/VI ở thanh điều khiển để hiện lại.
                            </p>
                          ) : (
                            <>
                              {(subtitleMode === 'en' || subtitleMode === 'bilingual') && (
                                <p className="text-sm font-semibold leading-relaxed text-slate-900 dark:text-white">
                                  {renderClickableText(currentSeg.text)}
                                </p>
                              )}
                              {(subtitleMode === 'vi' || subtitleMode === 'bilingual') && currentVi && (
                                <p className="mt-1 text-xs italic text-slate-500 dark:text-slate-400">
                                  {currentVi}
                                </p>
                              )}
                            </>
                          )}
                        </div>

                        {currentSentenceKeywords.length > 0 && (
                          <div className="space-y-1.5">
                            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                              Từ nổi bật trong câu (bấm để tra &amp; lưu SRS)
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {currentSentenceKeywords.map((kw) => (
                                <button
                                  key={kw}
                                  type="button"
                                  onClick={() => void handleWordClick(kw)}
                                  className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:border-indigo-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-sky-400 dark:hover:text-sky-300"
                                >
                                  {kw}
                                </button>
                              ))}
                            </div>
                          </div>
                        )}

                        <div className="grid grid-cols-3 gap-2 pt-1">
                          <button
                            type="button"
                            onClick={() => switchRightTab('fill')}
                            className="rounded-xl border border-slate-200 bg-white/80 px-2.5 py-2 text-center text-xs font-bold text-slate-700 transition hover:border-indigo-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200"
                          >
                            Điền khuyết →
                          </button>
                          <button
                            type="button"
                            onClick={() => switchRightTab('dictation')}
                            className="rounded-xl border border-slate-200 bg-white/80 px-2.5 py-2 text-center text-xs font-bold text-slate-700 transition hover:border-indigo-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200"
                          >
                            Chính tả →
                          </button>
                          <button
                            type="button"
                            onClick={() => switchRightTab('shadowing')}
                            className="rounded-xl border border-slate-200 bg-white/80 px-2.5 py-2 text-center text-xs font-bold text-slate-700 transition hover:border-indigo-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200"
                          >
                            Shadowing →
                          </button>
                        </div>

                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-slate-200/70 pt-2.5 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
                          <span className="inline-flex items-center gap-1 font-bold text-slate-600 dark:text-slate-300">
                            <Keyboard className="h-3.5 w-3.5" />
                            Phím tắt:
                          </span>
                          <span><kbd className="rounded border border-slate-300 px-1 font-mono dark:border-slate-700">Space</kbd> Phát/Dừng</span>
                          <span><kbd className="rounded border border-slate-300 px-1 font-mono dark:border-slate-700">R</kbd> Nghe lại</span>
                          <span><kbd className="rounded border border-slate-300 px-1 font-mono dark:border-slate-700">←/→</kbd> Câu</span>
                          <span><kbd className="rounded border border-slate-300 px-1 font-mono dark:border-slate-700">S</kbd> Phụ đề</span>
                        </div>
                      </div>
                    )}

                    {/* Tab 2: Điền khuyết (ONLY gapped sentence + blanks, NEVER unmasked target above input) */}
                    {rightTab === 'fill' && (
                      <div className="space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <span className="font-bold text-indigo-600 dark:text-indigo-400">
                            Điền từ còn thiếu vào chỗ trống
                          </span>
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playTts(currentSeg.text, 'US', 0.85)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-bold dark:border-slate-700 dark:bg-slate-800"
                          >
                            <Volume2 className="h-3.5 w-3.5" />
                            <span>Nghe mẫu</span>
                          </button>
                        </div>

                        {(subtitleMode === 'vi' || subtitleMode === 'bilingual') && currentVi && (
                          <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2 text-xs italic text-slate-600 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-300">
                            Gợi ý nghĩa: {currentVi}
                          </div>
                        )}

                        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-sm leading-loose dark:border-slate-700 dark:bg-slate-800/50">
                          {fillTokens.map((tok) => {
                            if (!tok.isBlank) {
                              return (
                                <span key={tok.idx} className="mr-1.5">
                                  {renderClickableText(tok.raw)}
                                </span>
                              );
                            }
                            const val = fillInputs[tok.idx] || '';
                            const ok = fillChecked && normalizeWord(val) === normalizeWord(tok.clean);
                            return (
                              <span key={tok.idx} className="mr-1.5 inline-flex items-center gap-1">
                                <input
                                  type="text"
                                  value={val}
                                  onChange={(e) => setFillInputs((prev) => ({ ...prev, [tok.idx]: e.target.value }))}
                                  placeholder={fillHinted[tok.idx] ? `${tok.clean.slice(0, 2)}...` : '____'}
                                  aria-label={`Ô điền từ thứ ${tok.idx + 1}`}
                                  className={`w-24 rounded-lg border px-2 py-0.5 font-mono text-xs focus:outline-none ${
                                    fillChecked
                                      ? ok
                                        ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                                        : 'border-rose-500 bg-rose-50 text-rose-800'
                                      : 'border-indigo-300 bg-white dark:border-slate-600 dark:bg-slate-900'
                                  }`}
                                />
                                <button
                                  type="button"
                                  onClick={() => setFillHinted((prev) => ({ ...prev, [tok.idx]: true }))}
                                  className="text-[10px] font-bold text-amber-600 hover:underline"
                                  title="Gợi ý chữ cái đầu"
                                >
                                  ?
                                </button>
                                {fillChecked && !ok && (
                                  <span className="font-mono text-xs font-bold text-emerald-600">({tok.clean})</span>
                                )}
                                {tok.trail}
                              </span>
                            );
                          })}
                        </div>

                        <div className="flex justify-end">
                          <button
                            type="button"
                            onClick={() => void handleCheckFill()}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>Chấm điểm Điền từ</span>
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Tab 3: Chép chính tả (NEVER display unmasked English sentence above input) */}
                    {rightTab === 'dictation' && (
                      <div className="space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <button
                            type="button"
                            onClick={() => setDictShowViHint((v) => !v)}
                            className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            {dictShowViHint ? 'Ẩn gợi ý VI' : 'Hiện gợi ý VI'}
                          </button>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                const words = currentSeg.text.trim().split(/\s+/).filter(Boolean);
                                setDictRevealedCount((c) => Math.min(words.length, c + 1));
                              }}
                              className="rounded-lg border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-bold text-amber-700 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                            >
                              Gợi ý 1 từ ({dictRevealedCount}/{currentSeg.text.trim().split(/\s+/).filter(Boolean).length})
                            </button>
                            <button
                              type="button"
                              onClick={() => setDictAnswerShown((v) => !v)}
                              className="inline-flex items-center gap-1 rounded-lg border border-cyan-300 bg-cyan-50 px-2 py-1 text-[11px] font-bold text-cyan-700 dark:border-cyan-800 dark:bg-cyan-950/50 dark:text-cyan-300"
                            >
                              <Eye className="h-3 w-3" />
                              <span>{dictAnswerShown ? 'Ẩn đáp án' : 'Hiện đáp án'}</span>
                            </button>
                          </div>
                        </div>

                        {dictShowViHint && currentVi && (
                          <div className="rounded-xl border border-indigo-200/70 bg-indigo-50/70 px-3 py-2 text-xs italic text-indigo-900 dark:border-indigo-900/50 dark:bg-indigo-950/40 dark:text-indigo-200">
                            Gợi ý nghĩa: {currentVi}
                          </div>
                        )}

                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs leading-relaxed dark:border-slate-700 dark:bg-slate-800/60">
                          {currentSeg.text
                            .trim()
                            .split(/\s+/)
                            .filter(Boolean)
                            .map((w, idx) =>
                              dictAnswerShown || idx < dictRevealedCount ? (
                                <span key={idx} className="mr-1.5 inline-block font-bold text-indigo-700 dark:text-indigo-300">
                                  {renderClickableText(w)}
                                </span>
                              ) : (
                                <span key={idx} className="mr-1.5 inline-block text-slate-400">
                                  {w.replace(/[A-Za-z0-9]/g, '_')}
                                </span>
                              )
                            )}
                        </div>

                        <textarea
                          rows={3}
                          value={dictInput}
                          onChange={(e) => setDictInput(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && !e.shiftKey) {
                              e.preventDefault();
                              void handleCheckDictation();
                            }
                          }}
                          placeholder="Nghe và gõ lại câu tiếng Anh tại đây (Enter để chấm)..."
                          className="w-full rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                        />

                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => playSentence(sentIdx)}
                              className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700"
                            >
                              <RotateCcw className="h-3.5 w-3.5" />
                              <span>Nghe video</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => void zopaAudio.playTts(currentSeg.text, 'US', 0.7)}
                              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                            >
                              <Volume2 className="h-3.5 w-3.5 text-indigo-500" />
                              <span>Chậm 0.7x</span>
                            </button>
                          </div>
                          <button
                            type="button"
                            onClick={() => void handleCheckDictation()}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>Kiểm tra (LCS Diff)</span>
                          </button>
                        </div>

                        {dictResult && (
                          <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-800/50">
                            <div className="flex items-center justify-between">
                              <span className="font-bold uppercase tracking-wider text-slate-500">LCS Word-Diff</span>
                              <span
                                className={`font-mono text-sm font-extrabold ${
                                  dictResult.pct >= 80 ? 'text-emerald-600' : 'text-amber-600'
                                }`}
                              >
                                {dictResult.pct}% ({dictResult.matchedCount}/{dictResult.totalCount} từ)
                              </span>
                            </div>
                            <div className="flex flex-wrap gap-1.5 leading-relaxed">
                              {dictResult.tokens.map((t, i) => (
                                <span
                                  key={i}
                                  className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-semibold ${
                                    t.ok
                                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                                      : 'bg-rose-500/15 text-rose-700 underline decoration-rose-500 decoration-wavy underline-offset-4 dark:text-rose-300'
                                  }`}
                                >
                                  {t.ok ? (
                                    <CheckCircle2 className="h-3 w-3 shrink-0" aria-label="Đúng" />
                                  ) : (
                                    <XCircle className="h-3 w-3 shrink-0" aria-label="Thiếu hoặc sai" />
                                  )}
                                  {renderClickableText(t.word)}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {/* Tab 4: Shadowing (Original playback, Mic, Real RMS Waveform Meter, Self-Replay, Honest Status) */}
                    {rightTab === 'shadowing' && (
                      <div className="space-y-3">
                        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-700 dark:bg-slate-800/50">
                          <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                            <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                              Câu mẫu nhại giọng
                            </span>
                            <button
                              type="button"
                              onClick={() => playSentence(sentIdx)}
                              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700"
                            >
                              <Play className="h-3 w-3" />
                              <span>Giọng gốc video</span>
                            </button>
                          </div>
                          <p className="text-sm font-bold leading-relaxed text-slate-900 dark:text-white">
                            {renderClickableText(currentSeg.text)}
                          </p>
                          {currentVi && (
                            <p className="mt-1 text-xs italic text-slate-500 dark:text-slate-400">{currentVi}</p>
                          )}
                        </div>

                        {!micConsentGranted ? (
                          <div className="space-y-2 rounded-2xl border border-amber-200 bg-amber-50/80 p-3.5 dark:border-amber-800 dark:bg-amber-950/40">
                            <div className="text-xs font-extrabold text-amber-800 dark:text-amber-200">
                              Cấp quyền Micro để luyện Shadowing (MediaRecorder)
                            </div>
                            <p className="text-xs text-amber-700 dark:text-amber-300">
                              Trình duyệt chỉ bật Micro khi bạn nhấn nút đồng ý. Âm thanh lưu cục bộ để nghe đối chiếu trực tiếp với giọng bản ngữ.
                            </p>
                            <button
                              type="button"
                              onClick={() => setMicConsentGranted(true)}
                              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                            >
                              <Mic className="h-3.5 w-3.5" />
                              <span>Tôi đồng ý bật công cụ ghi âm</span>
                            </button>
                          </div>
                        ) : (
                          <div className="space-y-3 rounded-2xl border border-slate-800 bg-slate-950 p-3.5 text-white">
                            <div className="flex items-center justify-between text-xs">
                              <span className="inline-flex items-center gap-2 font-bold">
                                <span
                                  className={`h-2.5 w-2.5 rounded-full ${
                                    isRecording ? 'bg-rose-500 animate-ping' : 'bg-slate-400'
                                  }`}
                                />
                                {isRecording ? 'Đang thu âm trực tiếp (RMS live)...' : 'Sẵn sàng thu âm'}
                              </span>
                              <span className="font-mono text-emerald-300">{formatDuration(recSeconds)}</span>
                            </div>

                            {/* Real RMS Waveform Meter */}
                            <div className="space-y-2 rounded-xl border border-white/10 bg-slate-900/90 p-2.5">
                              <div className="flex h-10 items-end justify-between gap-1" aria-hidden="true">
                                {rmsBars.map((val, bi) => (
                                  <div
                                    key={bi}
                                    className="flex-1 rounded-full bg-gradient-to-t from-emerald-500 via-cyan-400 to-indigo-400 transition-[height] duration-75"
                                    style={{ height: `${isRecording ? Math.max(8, val) : 8}%` }}
                                  />
                                ))}
                              </div>
                              <div
                                role="progressbar"
                                aria-label="Mức âm lượng RMS micro"
                                aria-valuenow={audioLevel}
                                aria-valuemin={0}
                                aria-valuemax={100}
                                className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800"
                              >
                                <div
                                  className="h-full rounded-full bg-gradient-to-r from-emerald-400 via-cyan-400 to-indigo-400 transition-all duration-75"
                                  style={{ width: `${audioLevel}%` }}
                                />
                              </div>
                            </div>

                            {shadowTranscript && (
                              <div className="rounded-xl bg-white/5 px-3 py-2 font-mono text-xs text-emerald-300">
                                Nhận diện SpeechRecognition: “{shadowTranscript}”
                              </div>
                            )}

                            <div className="flex flex-wrap items-center gap-2">
                              {!isRecording ? (
                                <button
                                  type="button"
                                  onClick={() => void startShadowRecording()}
                                  className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-rose-500"
                                >
                                  <Mic className="h-3.5 w-3.5" />
                                  <span>Bắt đầu thu âm</span>
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={stopShadowRecording}
                                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-slate-600"
                                >
                                  <Square className="h-3.5 w-3.5 fill-current" />
                                  <span>Dừng &amp; Lưu bản thu</span>
                                </button>
                              )}
                            </div>

                            <div className="flex items-start gap-2 rounded-xl border border-amber-400/25 bg-amber-500/10 p-2 text-[11px] text-amber-200">
                              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                              <span>
                                Trạng thái trung thực: Bản thu lưu cục bộ để bạn tự nghe đối chiếu. Hệ thống không tạo điểm phần trăm phát âm giả lập.
                              </span>
                            </div>

                            {recordedBlobUrl && (
                              <div className="space-y-2.5 border-t border-white/10 pt-2.5">
                                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                                  <span className="font-bold text-slate-300">Tốc độ đối chiếu:</span>
                                  <div className="flex items-center gap-1">
                                    {[0.75, 1.0, 1.25].map((r) => (
                                      <button
                                        key={r}
                                        type="button"
                                        onClick={() => setShadowPlaybackRate(r)}
                                        className={`rounded-lg px-2 py-0.5 font-mono font-bold ${
                                          shadowPlaybackRate === r
                                            ? 'bg-sky-500 text-white'
                                            : 'bg-white/10 text-slate-300 hover:bg-white/20'
                                        }`}
                                      >
                                        {r}x
                                      </button>
                                    ))}
                                  </div>
                                </div>
                                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-3">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      if (currentSeg) {
                                        void zopaAudio.playTts(currentSeg.text, accent === 'UK' ? 'UK' : 'US', shadowPlaybackRate);
                                      }
                                    }}
                                    className="inline-flex items-center justify-center gap-1 rounded-xl border border-indigo-400/40 bg-indigo-500/20 px-2.5 py-2 text-[11px] font-bold text-indigo-200 hover:bg-indigo-500/30"
                                  >
                                    <Volume2 className="h-3.5 w-3.5" />
                                    <span>Bản ngữ ({shadowPlaybackRate}x)</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => void zopaAudio.playUrl(recordedBlobUrl, { rate: shadowPlaybackRate })}
                                    className="inline-flex items-center justify-center gap-1 rounded-xl border border-emerald-400/40 bg-emerald-500/20 px-2.5 py-2 text-[11px] font-bold text-emerald-200 hover:bg-emerald-500/30"
                                  >
                                    <Play className="h-3.5 w-3.5" />
                                    <span>Của bạn ({shadowPlaybackRate}x)</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={handleExportVoice}
                                    className="inline-flex items-center justify-center gap-1 rounded-xl border border-sky-400/40 bg-sky-500/20 px-2.5 py-2 text-[11px] font-bold text-sky-200 hover:bg-sky-500/30"
                                  >
                                    <FileAudio className="h-3.5 w-3.5" />
                                    <span>Tải bản thu</span>
                                  </button>
                                </div>
                              </div>
                            )}

                            {shadowHistory.length > 0 && (
                              <div className="space-y-1.5 border-t border-white/10 pt-2.5">
                                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Lịch sử thu âm phiên này ({shadowHistory.length})
                                </div>
                                <div className="zopa-scrollbar max-h-32 space-y-1.5 overflow-y-auto pr-1">
                                  {shadowHistory.map((item) => (
                                    <div
                                      key={item.id}
                                      className="flex items-center justify-between gap-2 rounded-xl bg-white/5 px-3 py-1.5 text-[11px]"
                                    >
                                      <div className="min-w-0">
                                        <div className="truncate font-semibold text-slate-200">
                                          Câu #{item.sentenceIdx + 1} · {item.durationSec}s · {item.timestamp}
                                        </div>
                                        {item.transcript && (
                                          <div className="truncate font-mono text-[10px] text-emerald-300">
                                            “{item.transcript}”
                                          </div>
                                        )}
                                      </div>
                                      <button
                                        type="button"
                                        onClick={() => void zopaAudio.playUrl(item.blobUrl, { rate: shadowPlaybackRate })}
                                        className="shrink-0 rounded-lg bg-emerald-500/25 px-2.5 py-1 font-bold text-emerald-200 hover:bg-emerald-500/40"
                                      >
                                        ▶ Nghe
                                      </button>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* Tab 5: Phụ đề đầy đủ */}
                {rightTab === 'transcript' && (
                  <div className="zopa-card overflow-hidden p-3 space-y-2.5">
                    <div className="flex items-center justify-between px-1">
                      <span className="text-xs font-extrabold text-slate-800 dark:text-white">
                        Phụ đề đầy đủ ({sentences.length} câu)
                      </span>
                      <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        Chạm câu để nhảy video
                      </span>
                    </div>
                    {renderTranscriptList()}
                  </div>
                )}

                {/* Tab 6: Từ vựng & Ghi chú */}
                {rightTab === 'vocab' && (
                  <div className="zopa-card space-y-3 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-extrabold text-slate-800 dark:text-white">
                        Từ vựng bài học ({videoVocabList.length})
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={handleExportVoice}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:border-sky-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        >
                          <FileAudio className="h-3 w-3" />
                          <span>Xuất giọng</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            resetSentenceExerciseState();
                            setSentenceScores({});
                            showToast('Đã đặt lại tiến độ luyện tập cho video này.');
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-600 hover:text-rose-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          <RotateCcw className="h-3 w-3" />
                          <span>Đặt lại</span>
                        </button>
                      </div>
                    </div>

                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Bấm vào bất kỳ từ nào để tra nghĩa, nghe UK/US, lưu Sổ tay hoặc thêm thẻ SRS:
                    </p>

                    <div className="zopa-scrollbar flex max-h-[380px] flex-wrap gap-1.5 overflow-y-auto pr-1">
                      {videoVocabList.map((item) => (
                        <button
                          key={item.word}
                          type="button"
                          onClick={() => void handleWordClick(item.word)}
                          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-800 hover:border-sky-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:text-sky-300"
                        >
                          <span>{item.word}</span>
                          <span
                            className={`rounded px-1 font-mono text-[9px] font-bold ${
                              item.band === 'A1-A2'
                                ? 'bg-sky-500/15 text-sky-700 dark:text-sky-300'
                                : item.band === 'B1-B2'
                                  ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                                  : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                            }`}
                          >
                            {item.band}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Optional Slide-Over Collapsible Transcript Drawer (OFF by default) */}
            {transcriptDrawerOpen && (
              <div className="fixed inset-0 z-50 flex justify-end">
                <div
                  className="fixed inset-0 bg-black/50 backdrop-blur-xs"
                  onClick={() => setTranscriptDrawerOpen(false)}
                  aria-hidden="true"
                />
                <aside
                  role="dialog"
                  aria-modal="true"
                  aria-label="Ngăn phụ đề trượt"
                  className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-slate-800 bg-[#141820] text-slate-200 shadow-2xl"
                >
                  <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-extrabold text-white">Phụ đề đồng bộ</span>
                      <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-sky-300">
                        {sentIdx + 1}/{sentences.length}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setTranscriptDrawerOpen(false)}
                      aria-label="Đóng ngăn phụ đề (Esc)"
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="flex-1 overflow-y-auto">{renderTranscriptList()}</div>
                </aside>
              </div>
            )}
          </>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="aurora-glass flex flex-col justify-between gap-4 rounded-3xl p-5 xl:flex-row xl:items-center">
        <div>
          <span className="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-rose-500/15 px-3 py-1 text-xs font-bold text-rose-600 dark:text-rose-300">
            <PlayCircle className="h-3.5 w-3.5" />
            Video Studio — {total.toLocaleString('vi-VN')}+ Video
          </span>
          <h1 className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
            Luyện Nghe Chính Tả, Điền Từ &amp; Shadowing
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Lọc theo CEFR, giọng Anh/Mỹ/Úc, chủ đề hoặc dán link Video YouTube để trích phụ đề học ngay.
          </p>
        </div>

        <form onSubmit={handleImport} className="flex w-full gap-2 xl:w-[460px]">
          <input
            type="text"
            value={importUrl}
            onChange={(e) => setImportUrl(e.target.value)}
            placeholder="Dán link Video / Playlist YouTube..."
            className="flex-1 rounded-xl border border-slate-200 bg-white/85 px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />
          <button
            type="submit"
            disabled={importing}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            <span>Nhập Video</span>
          </button>
        </form>
      </div>

      {/* Soft Aurora Glass Filters */}
      <div className="aurora-glass space-y-3 rounded-3xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {['', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => (
              <button
                key={lvl || 'all'}
                type="button"
                onClick={() => {
                  setCefr(lvl);
                  setPage(1);
                }}
                className={`rounded-full px-3 py-1 text-xs font-bold transition ${
                  cefr === lvl
                    ? 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
                    : 'aurora-glass-pill text-slate-600 hover:border-indigo-300 dark:text-slate-300'
                }`}
              >
                {lvl || 'Tất cả CEFR'}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: '', label: 'Mọi giọng' },
              { id: 'UK', label: '🇬🇧 UK' },
              { id: 'US', label: '🇺🇸 US' },
              { id: 'AUS', label: '🇦🇺 AUS' },
            ].map((acc) => (
              <button
                key={acc.id || 'all-acc'}
                type="button"
                onClick={() => {
                  setAccent(acc.id);
                  setPage(1);
                }}
                className={`rounded-full px-3 py-1 text-xs font-bold transition ${
                  accent === acc.id
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'aurora-glass-pill text-slate-600 hover:border-indigo-300 dark:text-slate-300'
                }`}
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                setTag('');
                setPage(1);
              }}
              className={`rounded-full px-2.5 py-1 text-[11px] font-bold transition ${
                tag === ''
                  ? 'bg-indigo-600 text-white'
                  : 'aurora-glass-pill text-slate-600 dark:text-slate-300'
              }`}
            >
              Mọi chủ đề
            </button>
            {['#daily', '#ielts', '#toeic', '#ted', '#bbc', '#voa', '#science', '#tech', '#movie'].map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => {
                  setTag(t);
                  setPage(1);
                }}
                className={`rounded-full px-2.5 py-1 text-[11px] font-bold transition ${
                  tag === t
                    ? 'bg-indigo-600 text-white'
                    : 'aurora-glass-pill text-slate-600 hover:border-indigo-300 dark:text-slate-300'
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          <div className="relative w-56">
            <Search className="pointer-events-none absolute left-3 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Tìm tiêu đề, kênh..."
              className="w-full rounded-xl border border-slate-200 bg-white/85 py-1.5 pl-8 pr-3 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
        </div>
      </div>

      {importFeedback && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
          {importFeedback}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="zopa-card flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
          <span>Đang tải thư viện video...</span>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {videos.map((v) => (
            <button
              key={v.id}
              type="button"
              onClick={() => void openVideo(v.video_id)}
              className="zopa-card zopa-card-interactive group overflow-hidden text-left hover:border-indigo-400"
            >
              <div className="relative aspect-video bg-slate-900">
                <img
                  src={v.thumbnail_url || `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg`}
                  alt={v.title}
                  loading="lazy"
                  className="h-full w-full object-cover"
                />
                <span className="absolute left-2 top-2 rounded-md bg-white/90 px-2 py-0.5 font-mono text-[10px] font-extrabold text-indigo-700">
                  {v.cefr || 'B1'}
                </span>
                <span className="absolute bottom-2 right-2 rounded-md bg-black/75 px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                  {formatDuration(v.duration_sec || 0)}
                </span>
              </div>
              <div className="space-y-1.5 p-3.5">
                <h3 className="line-clamp-2 text-sm font-bold text-slate-900 dark:text-white">{v.title}</h3>
                <p className="truncate text-xs text-slate-500 dark:text-slate-400">{v.channel_name || 'YouTube'}</p>
                <div className="flex items-center justify-between border-t border-slate-100 pt-2 font-mono text-[11px] dark:border-slate-800">
                  <span className="text-indigo-600 dark:text-indigo-400">{v.sentence_count || 0} câu</span>
                  <span className="text-emerald-600 dark:text-emerald-400">Chính tả {v.best_dictation_score || 0}%</span>
                </div>
              </div>
            </button>
          ))}
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800"
          >
            ← Trang trước
          </button>
          <span className="font-mono text-xs text-slate-500">
            Trang {page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800"
          >
            Trang sau →
          </button>
        </div>
      )}
    </div>
  );
};

/* ==========================================================================
   PODCAST STUDIO (/api/immersion/podcasts + HTML5 Audio Player, 83 episodes)
   ========================================================================== */
const PodcastStudio: React.FC = () => {
  const [podcasts, setPodcasts] = useState<PodcastItem[]>([]);
  const [activePod, setActivePod] = useState<PodcastDetail | null>(null);
  const [cefr, setCefr] = useState('');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showVi, setShowVi] = useState(true);
  const [turnIdx, setTurnIdx] = useState(0);
  const [isPlayingTurns, setIsPlayingTurns] = useState(false);
  const [nativePlaying, setNativePlaying] = useState(false);
  const [loopTurn, setLoopTurn] = useState(false);
  const [rate, setRate] = useState(1.0);
  const [audioErr, setAudioErr] = useState<string | null>(null);

  const playingRef = useRef(false);
  const loopRef = useRef(false);
  const podGenRef = useRef(0);
  const nativeAudioRef = useRef<HTMLAudioElement | null>(null);
  const activeTurnRef = useRef<HTMLDivElement | null>(null);
  const initialPodcastLoadedRef = useRef(false);

  useEffect(() => {
    loopRef.current = loopTurn;
  }, [loopTurn]);

  const loadPodcasts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: '100' });
      if (cefr) params.set('cefr', cefr);
      if (query.trim()) params.set('q', query.trim());
      const res = await apiGet<{ podcasts?: PodcastItem[] }>(`/api/immersion/podcasts?${params.toString()}`);
      const list = res.podcasts || [];
      setPodcasts(list);
      if (list.length > 0 && !initialPodcastLoadedRef.current) {
        initialPodcastLoadedRef.current = true;
        const detail = await apiGet<{ podcast: PodcastDetail }>(`/api/immersion/podcasts/${list[0].id}`);
        setActivePod(detail.podcast);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách Podcast.');
    } finally {
      setLoading(false);
    }
  }, [cefr, query]);

  useEffect(() => {
    const t = window.setTimeout(() => void loadPodcasts(), 150);
    return () => window.clearTimeout(t);
  }, [loadPodcasts]);

  useEffect(() => {
    zopaBus.setModuleContext('podcasts');
    const yieldPlayback = () => {
      podGenRef.current += 1;
      if (nativeAudioRef.current) {
        try {
          nativeAudioRef.current.pause();
        } catch {
          // ignore
        }
      }
      playingRef.current = false;
      setIsPlayingTurns(false);
      setNativePlaying(false);
      zopaBus.setAudioPlaying(false);
    };
    const unregCoord = unifiedPlaybackCoordinator.register('podcast-studio', yieldPlayback);
    const unreg = zopaAudio.registerExternalStopper('podcast-studio', yieldPlayback);
    return () => {
      unreg();
      unregCoord();
      podGenRef.current += 1;
      playingRef.current = false;
      if (nativeAudioRef.current) {
        try {
          nativeAudioRef.current.pause();
          nativeAudioRef.current.removeAttribute('src');
          nativeAudioRef.current.load();
        } catch {
          // ignore
        }
      }
      zopaBus.setAudioPlaying(false);
      zopaAudio.stopAll();
    };
  }, []);

  useEffect(() => {
    const active = isPlayingTurns || nativePlaying;
    if (active) unifiedPlaybackCoordinator.acquire('podcast-studio');
    else unifiedPlaybackCoordinator.release('podcast-studio');
    zopaBus.setAudioPlaying(active);
  }, [isPlayingTurns, nativePlaying]);

  useEffect(() => {
    if ((isPlayingTurns || nativePlaying) && activeTurnRef.current) {
      activeTurnRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, [turnIdx, isPlayingTurns, nativePlaying]);

  const selectPodcast = async (id: number) => {
    podGenRef.current += 1;
    playingRef.current = false;
    setIsPlayingTurns(false);
    setNativePlaying(false);
    if (nativeAudioRef.current) {
      try {
        nativeAudioRef.current.pause();
        nativeAudioRef.current.currentTime = 0;
      } catch {
        // ignore
      }
    }
    zopaAudio.stopAll();
    setAudioErr(null);
    try {
      const res = await apiGet<{ podcast: PodcastDetail }>(`/api/immersion/podcasts/${id}`);
      setActivePod(res.podcast);
      setTurnIdx(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải tập Podcast.');
    }
  };

  const rssAudioUrl = useMemo(() => {
    const turns = activePod?.transcript || [];
    return turns.find((t) => Boolean(t?.audio_url))?.audio_url || '';
  }, [activePod]);

  const turnTimeline = useMemo(() => {
    const turns = activePod?.transcript || [];
    if (!turns.length) return [];
    const hasExplicit = turns.every((t) => typeof t.start_sec === 'number' && Number.isFinite(t.start_sec));
    if (hasExplicit) {
      return turns.map((t, idx) => ({
        startRatio: Math.max(0, Number(t.start_sec || 0)),
        endRatio:
          typeof t.end_sec === 'number'
            ? Number(t.end_sec)
            : Number(turns[idx + 1]?.start_sec ?? Number(t.start_sec || 0) + 5),
        isSec: true,
      }));
    }
    const weights = turns.map((t) => Math.max(12, String(t.text || '').length));
    const total = weights.reduce((a, b) => a + b, 0) || 1;
    let acc = 0;
    return weights.map((w) => {
      const startRatio = acc / total;
      acc += w;
      return { startRatio, endRatio: acc / total, isSec: false };
    });
  }, [activePod?.transcript]);

  const syncPodcastTurnFromAudio = useCallback(
    (audioEl: HTMLAudioElement) => {
      if (!turnTimeline.length) return;
      const cur = audioEl.currentTime || 0;
      const dur = Number.isFinite(audioEl.duration) && audioEl.duration > 0 ? audioEl.duration : 0;
      const idx = turnTimeline.findIndex((seg, i) => {
        if (seg.isSec) {
          return cur >= seg.startRatio && (cur < seg.endRatio || i === turnTimeline.length - 1);
        }
        if (dur <= 0) return false;
        const ratio = cur / dur;
        return ratio >= seg.startRatio && (ratio < seg.endRatio || i === turnTimeline.length - 1);
      });
      if (idx >= 0) {
        setTurnIdx((prev) => (prev === idx ? prev : idx));
      }
    },
    [turnTimeline]
  );

  const playTurnsFrom = async (startIdx: number) => {
    const turns = activePod?.transcript || [];
    if (!turns.length) return;
    if (nativePlaying && nativeAudioRef.current && Number.isFinite(nativeAudioRef.current.duration) && nativeAudioRef.current.duration > 0) {
      const seg = turnTimeline[startIdx];
      if (seg) {
        nativeAudioRef.current.currentTime = seg.isSec
          ? seg.startRatio
          : seg.startRatio * nativeAudioRef.current.duration;
        setTurnIdx(startIdx);
        return;
      }
    }
    if (nativeAudioRef.current) {
      try {
        nativeAudioRef.current.pause();
      } catch {
        // ignore
      }
    }
    setNativePlaying(false);
    const myGen = ++podGenRef.current;
    playingRef.current = true;
    setIsPlayingTurns(true);

    const step = async (idx: number) => {
      if (myGen !== podGenRef.current || !playingRef.current || idx >= turns.length) {
        if (myGen === podGenRef.current) {
          playingRef.current = false;
          setIsPlayingTurns(false);
        }
        return;
      }
      setTurnIdx(idx);
      const t = turns[idx];
      const acc = t.accent || (String(t.speaker || '').toLowerCase().includes('anna') ? 'UK' : 'US');
      const deltaPct = Math.round((rate - 1.0) * 100);
      const rateParam = `${deltaPct >= 0 ? '+' : ''}${Math.max(-45, Math.min(60, deltaPct))}%`;
      const url = `/api/audio/tts?text=${encodeURIComponent(t.text.slice(0, 780))}&accent=${acc}&rate=${encodeURIComponent(rateParam)}`;
      await zopaAudio.playUrl(url, {
        rate: 1.0,
        mediaTitle: `${t.speaker || 'Podcast'} #${idx + 1}`,
        mediaKind: 'story',
        onEnd: () => {
          if (myGen === podGenRef.current && playingRef.current) {
            void step(loopRef.current ? idx : idx + 1);
          }
        },
        onError: () => {
          if (myGen === podGenRef.current) {
            playingRef.current = false;
            setIsPlayingTurns(false);
          }
        },
      });
    };

    await step(Math.max(0, startIdx));
  };

  return (
    <div className="space-y-5">
      <div className="aurora-glass flex flex-col justify-between gap-4 rounded-3xl p-5 lg:flex-row lg:items-center">
        <div>
          <span className="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-sky-500/15 px-3 py-1 text-xs font-bold text-sky-700 dark:text-sky-300">
            <Headphones className="h-3.5 w-3.5" />
            Podcast Bản Ngữ ({podcasts.length} tập · BBC 6 Min • VOA • TED • Tom &amp; Anna)
          </span>
          <h1 className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
            Podcast Luyện Nghe Tiếng Anh Song Ngữ
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Phát audio RSS gốc trực tiếp hoặc nghe đọc hội thoại 2 giọng Anh/Mỹ kèm từ vựng nổi bật.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={cefr}
            onChange={(e) => setCefr(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">Mọi CEFR</option>
            {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>

          <div className="relative w-60">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm tập podcast, chủ đề..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="zopa-card p-4 lg:col-span-4">
          {loading ? (
            <div className="flex items-center justify-center py-12 text-xs text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-500" />
              Đang tải tập podcast...
            </div>
          ) : (
            <div className="zopa-scrollbar max-h-[600px] space-y-2 overflow-y-auto pr-1">
              {podcasts.map((pod) => {
                const act = activePod?.id === pod.id;
                return (
                  <button
                    key={pod.id}
                    type="button"
                    onClick={() => void selectPodcast(pod.id)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      act
                        ? 'border-indigo-500 bg-indigo-50/80 dark:bg-indigo-950/50'
                        : 'border-slate-200/80 bg-slate-50/60 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="rounded bg-indigo-100 px-1.5 py-0.5 font-mono font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                        {pod.cefr || 'B1'}
                      </span>
                      <span className="font-mono text-slate-400">{formatDuration(pod.duration_sec || 180)}</span>
                    </div>
                    <div className="mt-1 line-clamp-2 text-sm font-bold text-slate-900 dark:text-white">{pod.title}</div>
                    <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                      {pod.topic_vi || pod.host_a || ''}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="zopa-card space-y-4 p-5 lg:col-span-8">
          {!activePod ? (
            <div className="py-16 text-center text-sm text-slate-500">Chọn một tập podcast bên trái để nghe.</div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/80 pb-4 dark:border-slate-800">
                <div>
                  <div className="flex items-center gap-2 text-xs font-mono text-sky-600 dark:text-sky-400">
                    <span className="rounded bg-sky-50 px-2 py-0.5 font-bold dark:bg-sky-950/60">
                      {activePod.cefr || 'B1'}
                    </span>
                    <span>
                      {activePod.host_a || 'Podcast'} · {activePod.host_b || 'EN'}
                    </span>
                  </div>
                  <h2 className="mt-1 text-lg font-extrabold text-slate-900 dark:text-white">{activePod.title}</h2>
                  {activePod.topic_vi && <p className="text-xs text-slate-500 dark:text-slate-400">{activePod.topic_vi}</p>}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      if (isPlayingTurns) {
                        playingRef.current = false;
                        setIsPlayingTurns(false);
                        zopaAudio.stopAll();
                      } else {
                        void playTurnsFrom(turnIdx);
                      }
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                  >
                    {isPlayingTurns ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                    <span>{isPlayingTurns ? 'Tạm dừng' : 'Đọc từng đoạn Neural'}</span>
                  </button>

                  <select
                    value={String(rate)}
                    onChange={(e) => {
                      const next = Number(e.target.value);
                      setRate(next);
                      if (nativeAudioRef.current) nativeAudioRef.current.playbackRate = next;
                    }}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-xs font-bold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="0.75">0.75x</option>
                    <option value="1">1.0x</option>
                    <option value="1.25">1.25x</option>
                  </select>

                  <button
                    type="button"
                    onClick={() => setLoopTurn((p) => !p)}
                    className={`inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-bold ${
                      loopTurn
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    <Repeat className="h-3.5 w-3.5" />
                    <span>Lặp câu</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowVi((p) => !p)}
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <Languages className="h-3.5 w-3.5" />
                    <span>{showVi ? 'Ẩn dịch' : 'Hiện dịch'}</span>
                  </button>
                </div>
              </div>

              {rssAudioUrl ? (
                <div className="space-y-2 rounded-2xl border border-slate-200/80 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-800/50">
                  <div className="flex items-center justify-between text-xs font-bold text-sky-700 dark:text-sky-300">
                    <span>Audio gốc từ nguồn ({activePod.host_a})</span>
                    <span className="font-mono text-slate-400">{formatDuration(activePod.duration_sec || 0)}</span>
                  </div>
                  <audio
                    key={activePod.id}
                    ref={nativeAudioRef}
                    controls
                    preload="metadata"
                    src={rssAudioUrl}
                    onLoadedMetadata={(e) => {
                      e.currentTarget.playbackRate = rate;
                    }}
                    onPlay={(e) => {
                      podGenRef.current += 1;
                      playingRef.current = false;
                      setIsPlayingTurns(false);
                      setNativePlaying(true);
                      e.currentTarget.playbackRate = rate;
                      zopaAudio.stopAll();
                    }}
                    onTimeUpdate={(e) => syncPodcastTurnFromAudio(e.currentTarget)}
                    onSeeked={(e) => syncPodcastTurnFromAudio(e.currentTarget)}
                    onPause={() => setNativePlaying(false)}
                    onEnded={() => setNativePlaying(false)}
                    onError={() => {
                      setNativePlaying(false);
                      setAudioErr('Luồng audio RSS ngoài không phản hồi — hãy dùng nút Đọc từng đoạn Neural ở trên.');
                    }}
                    className="h-9 w-full"
                  />
                  {audioErr && <p className="text-[11px] font-medium text-amber-600">{audioErr}</p>}
                </div>
              ) : (
                <div className="rounded-xl border border-sky-200 bg-sky-50/70 px-3.5 py-2 text-xs font-semibold text-sky-800 dark:border-sky-900 dark:bg-sky-950/40 dark:text-sky-200">
                  <Sparkles className="inline h-3.5 w-3.5 mr-1" />
                  Tập này dùng giọng đọc tổng hợp Neural Anh/Mỹ từng đoạn bên dưới.
                </div>
              )}

              <div className="zopa-scrollbar max-h-[460px] space-y-2.5 overflow-y-auto pr-1">
                {(activePod.transcript || []).map((t, idx) => {
                  const isAct = idx === turnIdx && (isPlayingTurns || nativePlaying);
                  return (
                    <div
                      key={idx}
                      ref={isAct ? activeTurnRef : null}
                      onClick={() => void playTurnsFrom(idx)}
                      className={`cursor-pointer rounded-2xl border p-3.5 transition ${
                        isAct
                          ? 'border-indigo-500 bg-indigo-50/90 ring-1 ring-indigo-400 dark:bg-indigo-950/50'
                          : 'border-slate-200/80 bg-slate-50/60 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-800/40'
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="font-extrabold text-indigo-600 dark:text-indigo-400">
                          {t.accent === 'UK' ? '🇬🇧' : '🇺🇸'} {t.speaker || activePod.host_a || 'Host'}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">Đoạn #{idx + 1} · Chạm để nghe</span>
                      </div>
                      <p className="text-sm font-medium leading-relaxed text-slate-900 dark:text-white">{t.text}</p>
                      {showVi && t.vi && <p className="mt-1 text-xs italic text-slate-500 dark:text-slate-400">{t.vi}</p>}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default VideoPodcastPage;
