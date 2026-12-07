import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  Disc3,
  Eye,
  Film,
  GitMerge,
  Loader2,
  Maximize2,
  Mic,
  Minimize2,
  Music,
  Pause,
  PenLine,
  Play,
  Redo2,
  Repeat,
  RotateCcw,
  Save,
  Scissors,
  SkipBack,
  SkipForward,
  SlidersHorizontal,
  Sparkles,
  Square,
  Undo2,
  Volume2,
  VolumeX,
  X,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { resumeSharedAudioContext, zopaAudio } from '../lib/audio';
import {
  melodyPlayer,
  type MelodyPlaybackState,
  type MelodySong,
} from '../lib/melodyPlayer';
import { ZOPA_MOTION_TOKENS, usePrefersReducedMotion } from '../lib/motion';
import {
  computeTelemetryStats,
  computeTranscriptCoverageRatio,
  createSeekGuardState,
  findActiveLyricIndex,
  findActiveWordIndex,
  publishMediaTelemetry,
  resolveClockWithSeekHold,
  resolveMediaSyncBadge,
  toLegacyPlaybackState,
  unifiedPlaybackCoordinator,
  validateAbRange,
  type MediaPlaybackState,
  type MediaTimingStatus,
  type SeekTelemetryEntry,
} from '../lib/mediaController';
import { zopaBus } from '../lib/zopaBus';
import { LiquidAudioVisualizer } from './LiquidAudioVisualizer';

export interface WordTimingSlot {
  word: string;
  start_ms: number;
  end_ms: number;
}

export interface LyricLine {
  start_ms: number;
  end_ms: number;
  start: number;
  end: number;
  en: string;
  vi?: string;
  section?: string;
  key_phrase?: string;
  has_word_timing?: boolean;
  words_ms?: WordTimingSlot[];
}

export interface InstrumentalGap {
  start_ms: number;
  end_ms: number;
  duration_ms: number;
  kind?: string;
}

export interface RecordingIdentity {
  provider: string;
  provider_id: string;
  duration_sec: number;
  edition: string;
}

export interface MusicTrackSummary {
  id: number;
  slug: string;
  title: string;
  artist: string;
  genre: string;
  cefr: string;
  youtube_id: string;
  duration_sec: number;
  line_count?: number;
  preview_en?: string;
  timing_status?: MediaTimingStatus;
  coverage_ratio?: number;
  review_state?: string;
  timing_source?: string;
  license_type?: string;
  local_audio_url?: string;
}

export interface MusicTrackDetail extends MusicTrackSummary {
  lyrics: LyricLine[];
  global_offset_ms: number;
  sync_offset_sec?: number;
  timing_source: string;
  review_state: string;
  timing_status?: MediaTimingStatus;
  coverage_ratio?: number;
  license_type?: string;
  source_attribution?: string;
  recording_identity: RecordingIdentity;
  instrumental_gaps: InstrumentalGap[];
}

interface MusicMetaResponse {
  ok: boolean;
  artwork?: string;
  has_audio?: boolean;
  source?: string;
}

export interface CalibrationSnapshot {
  offsetMs: number;
  edition: string;
  reviewState: string;
  lines: LyricLine[];
}

export interface YtPlayerInstance {
  getCurrentTime?: () => number;
  getDuration?: () => number;
  getPlayerState?: () => number;
  seekTo?: (sec: number, allowSeekAhead?: boolean) => void;
  playVideo?: () => void;
  pauseVideo?: () => void;
  stopVideo?: () => void;
  setPlaybackRate?: (rate: number) => void;
  setVolume?: (vol: number) => void;
  destroy?: () => void;
}

declare global {
  interface Window {
    YT?: {
      Player: new (
        el: string | HTMLElement,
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
      ) => YtPlayerInstance;
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

const STAGE_PALETTES: Array<{ a: string; b: string; c: string }> = [
  { a: '#6b1224', b: '#15254e', c: '#29102d' },
  { a: '#1e2959', b: '#4c1d4b', c: '#0f172a' },
  { a: '#133a42', b: '#2b1f4c', c: '#0d1b2a' },
  { a: '#52212b', b: '#1f2937', c: '#111827' },
  { a: '#243b55', b: '#141e30', c: '#302b63' },
];

export function pickTrackPalette(track: MusicTrackSummary | null): { a: string; b: string; c: string } {
  if (!track) return STAGE_PALETTES[0];
  const seed = Math.abs((track.id || 0) + (track.slug?.charCodeAt(0) || 0) + (track.genre?.charCodeAt(0) || 0));
  return STAGE_PALETTES[seed % STAGE_PALETTES.length];
}

export function formatMmSs(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

export function formatMsShort(ms: number): string {
  const safe = Math.max(0, Math.round(ms));
  const totalSec = Math.floor(safe / 1000);
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  const tenths = Math.floor((safe % 1000) / 100);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.${tenths}`;
}

export function normalizeRawLines(rawLines: Array<Partial<LyricLine>>, durationSec: number): LyricLine[] {
  const durMs = Math.max(1000, (durationSec || 240) * 1000);
  const out: LyricLine[] = [];
  for (let i = 0; i < rawLines.length; i++) {
    const ln = rawLines[i];
    const startMs =
      typeof ln.start_ms === 'number'
        ? Math.max(0, Math.round(ln.start_ms))
        : Math.max(0, Math.round(Number(ln.start || 0) * 1000));
    const nextLn = rawLines[i + 1];
    const nextStartMs = nextLn
      ? typeof nextLn.start_ms === 'number'
        ? Math.round(nextLn.start_ms)
        : Math.round(Number(nextLn.start || 0) * 1000)
      : durMs;
    const endMs =
      typeof ln.end_ms === 'number' && ln.end_ms > startMs
        ? Math.round(ln.end_ms)
        : Math.max(startMs + 500, Math.min(durMs, nextStartMs));
    out.push({
      start_ms: startMs,
      end_ms: endMs,
      start: Number((startMs / 1000).toFixed(3)),
      end: Number((endMs / 1000).toFixed(3)),
      en: String(ln.en || ''),
      vi: String(ln.vi || ''),
      section: ln.section,
      key_phrase: ln.key_phrase,
      has_word_timing: Boolean(ln.has_word_timing && ln.words_ms?.length),
      words_ms: ln.words_ms,
    });
  }
  return out;
}

function cloneSnapshot(s: CalibrationSnapshot): CalibrationSnapshot {
  return {
    offsetMs: s.offsetMs,
    edition: s.edition,
    reviewState: s.reviewState,
    lines: s.lines.map((ln) => ({
      ...ln,
      words_ms: ln.words_ms ? ln.words_ms.map((w) => ({ ...w })) : undefined,
    })),
  };
}

function extractGapWord(line: LyricLine): string {
  const phrase = String(line.key_phrase || '').trim();
  const tokens = phrase ? phrase.split(/\s+/).filter(Boolean) : [];
  let target = tokens.length ? tokens[tokens.length - 1].replace(/[^A-Za-z']/g, '') : '';
  if (!target || target.length < 3) {
    const words = String(line.en || '').match(/[A-Za-z]{4,}/g) || [];
    target = words[Math.floor(words.length / 2)] || 'love';
  }
  return target;
}

function normalizeLyricToken(w: string): string {
  return String(w || '').toLowerCase().replace(/[^a-z0-9']/g, '');
}

function scoreLyricLcs(
  expected: string,
  actual: string
): { pct: number; matched: number; total: number; tokens: Array<{ word: string; ok: boolean }> } {
  const exp = String(expected || '').trim().split(/\s+/).filter(Boolean);
  const act = String(actual || '').trim().split(/\s+/).filter(Boolean);
  const n = exp.length;
  const m = act.length;
  const dp: number[][] = Array.from({ length: n + 1 }, () => Array<number>(m + 1).fill(0));
  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      if (normalizeLyricToken(exp[i - 1]) === normalizeLyricToken(act[j - 1])) {
        dp[i][j] = dp[i - 1][j - 1] + 1;
      } else {
        dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
      }
    }
  }
  const matchedSet = new Set<number>();
  let i = n;
  let j = m;
  while (i > 0 && j > 0) {
    if (normalizeLyricToken(exp[i - 1]) === normalizeLyricToken(act[j - 1])) {
      matchedSet.add(i - 1);
      i--;
      j--;
    } else if (dp[i - 1][j] >= dp[i][j - 1]) {
      i--;
    } else {
      j--;
    }
  }
  const tokens = exp.map((word, idx) => ({ word, ok: matchedSet.has(idx) }));
  const pct = n > 0 ? Math.round((matchedSet.size / n) * 100) : 0;
  return { pct, matched: matchedSet.size, total: n, tokens };
}

export interface SharedMusicVideoStudioProps {
  activeTrack: MusicTrackDetail | null;
  variant?: 'adult' | 'preschool';
  melodySong?: MelodySong | null;
  allowVinylMode?: boolean;
  stopperId?: string;
  onTrackUpdated?: (merged: MusicTrackDetail) => void;
  onToast?: (msg: string) => void;
  onNextTrack?: () => void;
  onPrevTrack?: () => void;
  hasNextTrack?: boolean;
  hasPrevTrack?: boolean;
  shuffleEnabled?: boolean;
  onToggleShuffle?: () => void;
  repeatMode?: 'off' | 'one' | 'all';
  onToggleRepeatMode?: () => void;
}

export const SharedMusicVideoStudio: React.FC<SharedMusicVideoStudioProps> = ({
  activeTrack,
  variant = 'adult',
  melodySong = null,
  allowVinylMode = true,
  stopperId = 'music-studio',
  onTrackUpdated,
  onToast,
  onNextTrack,
  onPrevTrack,
  hasNextTrack = false,
  hasPrevTrack = false,
  shuffleEnabled = false,
  onToggleShuffle,
  repeatMode = 'off',
  onToggleRepeatMode,
}) => {
  const reducedMotion = usePrefersReducedMotion();
  const isPreschool = variant === 'preschool';

  const [modeTab, setModeTab] = useState<'karaoke' | 'gapfill' | 'dictation' | 'shadow' | 'singalong' | 'calibrate'>('karaoke');
  const [playerMode, setPlayerMode] = useState<'youtube' | 'vinyl' | 'neural' | 'webaudio'>(() =>
    activeTrack?.youtube_id ? 'youtube' : melodySong ? 'webaudio' : allowVinylMode ? 'vinyl' : 'neural'
  );
  const [immersiveOpen, setImmersiveOpen] = useState(false);
  const [ytBlockedIds, setYtBlockedIds] = useState<Record<string, boolean>>({});
  const [showTranslations, setShowTranslations] = useState(true);
  const [practiceAutoStop, setPracticeAutoStop] = useState(false);
  const [liveOffsetDeltaMs, setLiveOffsetDeltaMs] = useState(0);

  const [currentTimeMs, setCurrentTimeMs] = useState(0);
  const [durationMs, setDurationMs] = useState(240_000);
  const [mediaState, setMediaState] = useState<MediaPlaybackState>('IDLE');
  const [isPlaying, setIsPlaying] = useState(false);
  const [loopSentence, setLoopSentence] = useState(false);
  const [loopLineIdx, setLoopLineIdx] = useState<number | null>(null);
  const [playbackRate, setPlaybackRate] = useState(1.0);
  const [volume, setVolume] = useState(0.85);
  const [abRepeatA, setAbRepeatA] = useState<number | null>(null);
  const [abRepeatB, setAbRepeatB] = useState<number | null>(null);
  const [artworkUrl, setArtworkUrl] = useState('');
  const [localToast, setLocalToast] = useState<string | null>(null);
  const [melodyState, setMelodyState] = useState<MelodyPlaybackState>(() => melodyPlayer.getState());

  // Gap-fill state
  const [gapInputs, setGapInputs] = useState<Record<number, string>>({});
  const [gapChecked, setGapChecked] = useState(false);

  // Dictation state
  const [dictLineIdx, setDictLineIdx] = useState(0);
  const [dictInput, setDictInput] = useState('');
  const [dictRevealAnswer, setDictRevealAnswer] = useState(false);
  const [dictScores, setDictScores] = useState<Record<number, number>>({});
  const [dictDiff, setDictDiff] = useState<{
    pct: number;
    matched: number;
    total: number;
    tokens: Array<{ word: string; ok: boolean }>;
  } | null>(null);

  // Pronunciation Practice / Shadowing
  const [shadowIdx, setShadowIdx] = useState<number | null>(null);
  const [shadowSpoken, setShadowSpoken] = useState<Record<number, string>>({});
  const [pronAccent, setPronAccent] = useState<'UK' | 'US'>('US');
  const listenNotifiedKeyRef = useRef<string>('');
  const internalAudioGuardRef = useRef(false);

  // Calibration Editor
  const [draftOffsetMs, setDraftOffsetMs] = useState(0);
  const [draftEdition, setDraftEdition] = useState('official_audio_sync');
  const [draftReviewState, setDraftReviewState] = useState('user_calibrated');
  const [draftLines, setDraftLines] = useState<LyricLine[]>([]);
  const [savedBaseline, setSavedBaseline] = useState<CalibrationSnapshot | null>(null);
  const [auditionMode, setAuditionMode] = useState<'draft' | 'baseline'>('draft');
  const [undoStack, setUndoStack] = useState<CalibrationSnapshot[]>([]);
  const [redoStack, setRedoStack] = useState<CalibrationSnapshot[]>([]);
  const [prerollMs, setPrerollMs] = useState(150);
  const [postrollMs, setPostrollMs] = useState(150);
  const [savingTiming, setSavingTiming] = useState(false);

  // Refs for master clock & strict cancellation
  const ytSlotRef = useRef<HTMLDivElement | null>(null);
  const ytPlayerRef = useRef<YtPlayerInstance | null>(null);
  const vinylAudioRef = useRef<HTMLAudioElement | null>(null);
  const rafIdRef = useRef<number | null>(null);
  const autoStopTargetMsRef = useRef<number | null>(null);
  const playbackGenRef = useRef(0);
  const lastAbSeekRef = useRef(0);
  const seekGuardRef = useRef(createSeekGuardState());
  const seekHistoryRef = useRef<SeekTelemetryEntry[]>([]);
  const speechRecRef = useRef<{ stop: () => void } | null>(null);
  const activeLyricRef = useRef<HTMLButtonElement | null>(null);
  const immersiveActiveLyricRef = useRef<HTMLButtonElement | null>(null);
  const neuralLineRef = useRef<{ idx: number; baseMs: number }>({ idx: -1, baseMs: 0 });
  const [isBuffering, setIsBuffering] = useState(false);
  const melodySongRef = useRef(melodySong);
  melodySongRef.current = melodySong;
  const playbackRateRef = useRef(playbackRate);
  playbackRateRef.current = playbackRate;
  const volumeRef = useRef(volume);
  volumeRef.current = volume;
  const loopSentenceRef = useRef(loopSentence);
  loopSentenceRef.current = loopSentence;
  const loopLineIdxRef = useRef<number | null>(loopLineIdx);
  loopLineIdxRef.current = loopLineIdx;
  const lastReportedMsRef = useRef(-1);

  const showToast = useCallback(
    (msg: string) => {
      if (onToast) {
        onToast(msg);
      } else {
        setLocalToast(msg);
        window.setTimeout(() => setLocalToast((prev) => (prev === msg ? null : prev)), 3600);
      }
    },
    [onToast]
  );

  useEffect(() => {
    return melodyPlayer.subscribe(setMelodyState);
  }, []);

  const stopAllAudioAndTimers = useCallback((resetPosition = false) => {
    playbackGenRef.current += 1;
    autoStopTargetMsRef.current = null;
    if (rafIdRef.current !== null) {
      cancelAnimationFrame(rafIdRef.current);
      rafIdRef.current = null;
    }
    internalAudioGuardRef.current = true;
    try {
      melodyPlayer.stop();
      zopaAudio.stopAll();
    } finally {
      internalAudioGuardRef.current = false;
    }
    try {
      window.speechSynthesis?.cancel();
    } catch {
      // ignore
    }
    if (speechRecRef.current) {
      try {
        speechRecRef.current.stop();
      } catch {
        // ignore
      }
      speechRecRef.current = null;
      setShadowIdx(null);
    }
    if (vinylAudioRef.current) {
      try {
        vinylAudioRef.current.pause();
        if (resetPosition) {
          vinylAudioRef.current.currentTime = 0;
        }
      } catch {
        // ignore
      }
    }
    if (ytPlayerRef.current) {
      try {
        if (resetPosition) {
          ytPlayerRef.current.stopVideo?.();
        } else {
          ytPlayerRef.current.pauseVideo?.();
        }
      } catch {
        // ignore
      }
    }
    setIsPlaying(false);
    setMediaState(resetPosition ? 'IDLE' : 'PAUSED');
    unifiedPlaybackCoordinator.release(stopperId);
    if (resetPosition) {
      lastReportedMsRef.current = 0;
      setCurrentTimeMs(0);
    }
  }, [stopperId]);

  const teardownPlayers = useCallback(() => {
    stopAllAudioAndTimers(true);
    if (vinylAudioRef.current) {
      try {
        vinylAudioRef.current.removeAttribute('src');
        vinylAudioRef.current.load();
      } catch {
        // ignore
      }
      vinylAudioRef.current = null;
    }
    if (ytPlayerRef.current) {
      try {
        ytPlayerRef.current.destroy?.();
      } catch {
        // ignore
      }
      ytPlayerRef.current = null;
    }
  }, [stopAllAudioAndTimers]);

  const hydrateDraftFromTrack = useCallback((track: MusicTrackDetail) => {
    const baseline: CalibrationSnapshot = {
      offsetMs: Number(track.global_offset_ms || 0),
      edition: track.recording_identity?.edition || 'official_audio_sync',
      reviewState: track.review_state || 'auto_normalized_needs_review',
      lines: track.lyrics.map((ln) => ({
        ...ln,
        words_ms: ln.words_ms ? ln.words_ms.map((w) => ({ ...w })) : undefined,
      })),
    };
    setDraftOffsetMs(baseline.offsetMs);
    setDraftEdition(baseline.edition);
    setDraftReviewState(baseline.reviewState);
    setDraftLines(baseline.lines.map((ln) => ({ ...ln })));
    setSavedBaseline(cloneSnapshot(baseline));
    setAuditionMode('draft');
    setUndoStack([]);
    setRedoStack([]);
  }, []);

  const showToastRef = useRef(showToast);
  showToastRef.current = showToast;

  // Reset per-track exercises when activeTrack changes
  const activeTrackKey = activeTrack ? `${activeTrack.id}:${activeTrack.slug}:${activeTrack.youtube_id || ''}` : '';
  useEffect(() => {
    if (!activeTrack) return;
    setAbRepeatA(null);
    setAbRepeatB(null);
    setLoopSentence(false);
    setLoopLineIdx(null);
    setGapInputs({});
    setGapChecked(false);
    setLiveOffsetDeltaMs(0);
    setDictLineIdx(0);
    setDictInput('');
    setDictRevealAnswer(false);
    setDictScores({});
    setDictDiff(null);
    setShadowSpoken({});
    setDurationMs((activeTrack.duration_sec || 180) * 1000);
    lastReportedMsRef.current = 0;
    setCurrentTimeMs(0);
    setMediaState('IDLE');
    seekGuardRef.current = createSeekGuardState();
    seekHistoryRef.current = [];
    setIsBuffering(false);
    hydrateDraftFromTrack(activeTrack);
    if (melodySong && (!activeTrack.youtube_id || activeTrack.timing_source === 'beat_grid_webaudio_v16')) {
      melodyPlayer.primeSong(melodySong, 0);
      setPlayerMode('webaudio');
    } else if (activeTrack.local_audio_url && allowVinylMode) {
      setPlayerMode('vinyl');
    } else if (activeTrack.youtube_id && !ytBlockedIds[activeTrack.youtube_id]) {
      setPlayerMode('youtube');
    } else if (melodySong) {
      melodyPlayer.primeSong(melodySong, 0);
      setPlayerMode('webaudio');
    } else if (allowVinylMode) {
      setPlayerMode('vinyl');
    } else {
      setPlayerMode('neural');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTrackKey]);

  const currentSnapshot = useCallback(
    (): CalibrationSnapshot => ({
      offsetMs: draftOffsetMs,
      edition: draftEdition,
      reviewState: draftReviewState,
      lines: draftLines.map((ln) => ({
        ...ln,
        words_ms: ln.words_ms ? ln.words_ms.map((w) => ({ ...w })) : undefined,
      })),
    }),
    [draftEdition, draftLines, draftOffsetMs, draftReviewState]
  );

  const pushUndoSnapshot = useCallback(() => {
    const snap = cloneSnapshot(currentSnapshot());
    setUndoStack((prev) => [...prev.slice(-49), snap]);
    setRedoStack([]);
  }, [currentSnapshot]);

  const applySnapshot = useCallback((snap: CalibrationSnapshot) => {
    setDraftOffsetMs(snap.offsetMs);
    setDraftEdition(snap.edition);
    setDraftReviewState(snap.reviewState);
    setDraftLines(snap.lines.map((ln) => ({ ...ln })));
  }, []);

  const handleUndo = useCallback(() => {
    setUndoStack((prev) => {
      if (prev.length === 0) return prev;
      const last = prev[prev.length - 1];
      const cur = cloneSnapshot(currentSnapshot());
      setRedoStack((r) => [...r.slice(-49), cur]);
      applySnapshot(last);
      return prev.slice(0, -1);
    });
  }, [applySnapshot, currentSnapshot]);

  const handleRedo = useCallback(() => {
    setRedoStack((prev) => {
      if (prev.length === 0) return prev;
      const next = prev[prev.length - 1];
      const cur = cloneSnapshot(currentSnapshot());
      setUndoStack((u) => [...u.slice(-49), cur]);
      applySnapshot(next);
      return prev.slice(0, -1);
    });
  }, [applySnapshot, currentSnapshot]);

  // Register immediate stopper with global zopaAudio & UnifiedPlaybackCoordinator
  useEffect(() => {
    const yieldPlayback = () => {
      if (internalAudioGuardRef.current) return;
      autoStopTargetMsRef.current = null;
      if (vinylAudioRef.current) {
        try {
          vinylAudioRef.current.pause();
        } catch {
          // ignore
        }
      }
      if (ytPlayerRef.current) {
        try {
          ytPlayerRef.current.pauseVideo?.();
        } catch {
          // ignore
        }
      }
      melodyPlayer.pause();
      setIsPlaying(false);
      setMediaState((prev) => (prev === 'PLAYING' || prev === 'BUFFERING' ? 'PAUSED' : prev));
      zopaBus.setAudioPlaying(false);
    };
    const unregCoord = unifiedPlaybackCoordinator.register(stopperId, yieldPlayback);
    const unreg = zopaAudio.registerExternalStopper(stopperId, yieldPlayback);
    return () => {
      unreg();
      unregCoord();
      zopaBus.setAudioPlaying(false);
      teardownPlayers();
    };
  }, [stopperId, teardownPlayers]);

  // Keep Zopa strictly synced to playback state
  const effectivePlaying =
    playerMode === 'webaudio'
      ? melodyState.status === 'playing' && melodyState.songSlug === melodySong?.slug
      : isPlaying;

  const resolvedPlaybackState: MediaPlaybackState =
    playerMode === 'webaudio'
      ? melodyState.status === 'playing' && melodyState.songSlug === melodySong?.slug
        ? 'PLAYING'
        : melodyState.status === 'paused' && melodyState.songSlug === melodySong?.slug
          ? 'PAUSED'
          : 'READY'
      : mediaState;

  useEffect(() => {
    if (effectivePlaying) {
      unifiedPlaybackCoordinator.acquire(stopperId);
    }
    zopaBus.setAudioPlaying(effectivePlaying);
    if (effectivePlaying && activeTrack && listenNotifiedKeyRef.current !== activeTrackKey) {
      listenNotifiedKeyRef.current = activeTrackKey;
      zopaBus.emitEvent('music_listen', { trackId: activeTrack.id, title: activeTrack.title });
      void apiPost('/api/companion/event', {
        event_type: 'music_listen',
        meta: { track_id: activeTrack.id, title: activeTrack.title },
      }).catch(() => {});
    }
  }, [effectivePlaying, activeTrack, activeTrackKey, stopperId]);

  // Escape closes fullscreen immersive lyrics stage cleanly
  useEffect(() => {
    if (!immersiveOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setImmersiveOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [immersiveOpen]);

  // Mount YouTube or Vinyl player ONLY when track identity or playerMode changes (never on parent re-renders)
  const activeYoutubeId = activeTrack?.youtube_id || '';
  const activeLocalAudioUrl = activeTrack?.local_audio_url || '';
  const activeTrackTitle = activeTrack?.title || '';
  const activeTrackArtist = activeTrack?.artist || '';
  const isYtBlockedForTrack = Boolean(activeYoutubeId && ytBlockedIds[activeYoutubeId]);
  const activeTrackRef = useRef(activeTrack);
  activeTrackRef.current = activeTrack;

  useEffect(() => {
    if (!activeTrackKey) return;
    const ytId = activeYoutubeId;
    let cancelled = false;
    const myGen = ++playbackGenRef.current;

    if (vinylAudioRef.current) {
      try {
        vinylAudioRef.current.pause();
        vinylAudioRef.current.removeAttribute('src');
        vinylAudioRef.current.load();
      } catch {
        // ignore
      }
      vinylAudioRef.current = null;
    }
    if (ytPlayerRef.current) {
      try {
        ytPlayerRef.current.destroy?.();
      } catch {
        // ignore
      }
      ytPlayerRef.current = null;
    }
    setIsPlaying(false);
    setIsBuffering(false);
    setMediaState('LOADING');
    lastReportedMsRef.current = 0;
    setCurrentTimeMs(0);

    const setupVinyl = async () => {
      const localUrl = String(activeLocalAudioUrl || '').trim();
      const q = `yt_id=${encodeURIComponent(ytId)}&title=${encodeURIComponent(activeTrackTitle)}&artist=${encodeURIComponent(activeTrackArtist)}`;
      let art = ytId ? `https://i.ytimg.com/vi/${ytId}/hqdefault.jpg` : '/assets/brand/zopa-official-avatar.png';
      let hasAudio = Boolean(localUrl);
      if (!hasAudio) {
        try {
          const meta = await apiGet<MusicMetaResponse>(`/api/music/meta?${q}`);
          if (cancelled || myGen !== playbackGenRef.current) return;
          if (meta.artwork) art = meta.artwork;
          hasAudio = Boolean(meta.has_audio);
        } catch {
          // fallback below
        }
      }
      if (cancelled || myGen !== playbackGenRef.current) return;
      setArtworkUrl(art);

      if (!hasAudio) {
        setMediaState('READY');
        setPlayerMode(melodySongRef.current ? 'webaudio' : 'neural');
        return;
      }

      const audio = new Audio(localUrl || `/api/music/audio-stream?${q}`);
      audio.preload = 'metadata';
      audio.playbackRate = playbackRateRef.current;
      audio.volume = volumeRef.current;
      audio.onplay = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(true);
          setMediaState('PLAYING');
        }
      };
      audio.onwaiting = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = true;
          setIsBuffering(true);
          setMediaState('BUFFERING');
        }
      };
      audio.onplaying = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(true);
          setMediaState('PLAYING');
        }
      };
      audio.onpause = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(false);
          setMediaState('PAUSED');
        }
      };
      audio.onseeking = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = true;
          seekGuardRef.current.isSeeking = true;
          setIsBuffering(true);
          setMediaState('SEEKING');
        }
      };
      audio.onseeked = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = false;
          seekGuardRef.current.isSeeking = false;
          seekGuardRef.current.pendingSeekTargetMs = null;
          const settledMs = Math.round((audio.currentTime || 0) * 1000);
          seekGuardRef.current.lastStableTimeMs = settledMs;
          seekGuardRef.current.lastRawMs = settledMs;
          lastReportedMsRef.current = settledMs;
          setIsBuffering(false);
          setCurrentTimeMs(settledMs);
          setMediaState(audio.paused ? 'PAUSED' : 'PLAYING');
        }
      };
      audio.onratechange = () => {
        if (myGen === playbackGenRef.current && Number.isFinite(audio.playbackRate)) {
          setPlaybackRate(audio.playbackRate);
        }
      };
      audio.ontimeupdate = () => {
        if (myGen === playbackGenRef.current && seekGuardRef.current.pendingSeekTargetMs === null) {
          const ms = Math.round((audio.currentTime || 0) * 1000);
          if (Math.abs(ms - lastReportedMsRef.current) >= 25) {
            lastReportedMsRef.current = ms;
            setCurrentTimeMs(ms);
          }
        }
      };
      audio.onended = () => {
        if (myGen === playbackGenRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(false);
          setMediaState('ENDED');
          if (Number.isFinite(audio.duration) && audio.duration > 0) {
            const endMs = Math.round(audio.duration * 1000);
            lastReportedMsRef.current = endMs;
            setCurrentTimeMs(endMs);
          }
        }
      };
      audio.onloadedmetadata = () => {
        if (myGen === playbackGenRef.current && Number.isFinite(audio.duration) && audio.duration > 0) {
          setDurationMs(Math.round(audio.duration * 1000));
          setMediaState('READY');
        }
      };
      audio.onerror = () => {
        if (!cancelled && myGen === playbackGenRef.current) {
          setMediaState('ERROR');
          showToastRef.current('Luồng âm thanh cục bộ không khả dụng — chuyển sang Đọc mẫu Neural.');
          setPlayerMode('neural');
        }
      };
      vinylAudioRef.current = audio;
    };

    const setupYoutube = () => {
      setArtworkUrl(ytId ? `https://i.ytimg.com/vi/${ytId}/hqdefault.jpg` : '');
      if (!ytId || isYtBlockedForTrack) {
        setMediaState('READY');
        if (melodySongRef.current) setPlayerMode('webaudio');
        else if (allowVinylMode) setPlayerMode('vinyl');
        else setPlayerMode('neural');
        return;
      }
      const mount = () => {
        if (cancelled || myGen !== playbackGenRef.current || !ytSlotRef.current || !window.YT?.Player) return;
        ytSlotRef.current.innerHTML = '';
        const div = document.createElement('div');
        ytSlotRef.current.appendChild(div);
        const safeOrigin = typeof window !== 'undefined' ? window.location.origin : '';
        ytPlayerRef.current = new window.YT.Player(div, {
          videoId: ytId,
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
              try {
                ytPlayerRef.current?.setPlaybackRate?.(playbackRateRef.current);
                ytPlayerRef.current?.setVolume?.(Math.round(volumeRef.current * 100));
                const ytDur = ytPlayerRef.current?.getDuration?.();
                if (typeof ytDur === 'number' && Number.isFinite(ytDur) && ytDur > 0) {
                  setDurationMs(Math.round(ytDur * 1000));
                }
                setMediaState('READY');
              } catch {
                // ignore
              }
            },
            onStateChange: (ev) => {
              if (cancelled || myGen !== playbackGenRef.current) return;
              const st = Number(ev.data);
              if (st === 1) {
                seekGuardRef.current.isBuffering = false;
                setIsBuffering(false);
                const ytDur = ytPlayerRef.current?.getDuration?.();
                if (typeof ytDur === 'number' && Number.isFinite(ytDur) && ytDur > 0) {
                  setDurationMs(Math.round(ytDur * 1000));
                }
                setIsPlaying(true);
                setMediaState('PLAYING');
              } else if (st === 3) {
                seekGuardRef.current.isBuffering = true;
                setIsBuffering(true);
                setMediaState('BUFFERING');
              } else if (st === 2) {
                seekGuardRef.current.isBuffering = false;
                setIsBuffering(false);
                setIsPlaying(false);
                setMediaState('PAUSED');
                try {
                  const rawPausedMs = Math.round((ytPlayerRef.current?.getCurrentTime?.() || 0) * 1000);
                  seekGuardRef.current.lastRawMs = rawPausedMs;
                  seekGuardRef.current.lastStableTimeMs = rawPausedMs;
                  lastReportedMsRef.current = rawPausedMs;
                  setCurrentTimeMs(rawPausedMs);
                } catch {
                  // ignore
                }
              } else if (st === 0) {
                seekGuardRef.current.isBuffering = false;
                setIsBuffering(false);
                setIsPlaying(false);
                setMediaState('ENDED');
              } else {
                seekGuardRef.current.isBuffering = false;
                setIsBuffering(false);
                setIsPlaying(false);
                setMediaState('READY');
              }
            },
            onPlaybackRateChange: (ev) => {
              if (cancelled || myGen !== playbackGenRef.current) return;
              const nextRate = Number(ev.data);
              if (Number.isFinite(nextRate) && nextRate > 0) {
                setPlaybackRate(nextRate);
              }
            },
            onError: (ev) => {
              if (cancelled || myGen !== playbackGenRef.current) return;
              const code = Number(ev.data);
              setMediaState('ERROR');
              if ([100, 101, 150].includes(code)) {
                setYtBlockedIds((prev) => ({ ...prev, [ytId]: true }));
                if (melodySongRef.current) {
                  showToastRef.current('Video YouTube không cho phép nhúng (mã ' + code + ') — giữ chế độ Nhạc đệm WebAudio.');
                  setPlayerMode('webaudio');
                } else if (allowVinylMode) {
                  showToastRef.current('Video YouTube không cho phép nhúng (mã ' + code + ') — chuyển sang Đĩa Than.');
                  setPlayerMode('vinyl');
                } else {
                  setPlayerMode('neural');
                }
              } else {
                showToastRef.current(`Trình phát YouTube báo lỗi mã ${code} — thử phát lại hoặc chọn nguồn khác.`);
              }
            },
          },
        });
      };

      if (window.YT?.Player) {
        mount();
      } else {
        const prevCb = window.onYouTubeIframeAPIReady;
        window.onYouTubeIframeAPIReady = () => {
          prevCb?.();
          mount();
        };
        if (!document.getElementById('yt-iframe-api-script')) {
          const s = document.createElement('script');
          s.id = 'yt-iframe-api-script';
          s.src = 'https://www.youtube.com/iframe_api';
          document.head.appendChild(s);
        }
      }
    };

    if (playerMode === 'youtube') setupYoutube();
    else if (playerMode === 'vinyl' && allowVinylMode) void setupVinyl();
    else {
      setMediaState('READY');
      setArtworkUrl(ytId ? `https://i.ytimg.com/vi/${ytId}/hqdefault.jpg` : '');
    }

    return () => {
      cancelled = true;
    };
  }, [activeTrackKey, activeYoutubeId, activeLocalAudioUrl, activeTrackTitle, activeTrackArtist, playerMode, isYtBlockedForTrack, allowVinylMode]);

  // Apply playbackRate & volume
  useEffect(() => {
    if (vinylAudioRef.current) {
      vinylAudioRef.current.playbackRate = playbackRate;
      vinylAudioRef.current.volume = volume;
    }
    try {
      ytPlayerRef.current?.setPlaybackRate?.(playbackRate);
      ytPlayerRef.current?.setVolume?.(Math.round(volume * 100));
    } catch {
      // ignore
    }
    melodyPlayer.setVolume(volume);
  }, [playbackRate, volume]);

  // Read master clock strictly from active media player (with buffering/seek hold)
  const readMediaTimeMs = useCallback((): number => {
    let rawMs = 0;
    if (playerMode === 'vinyl' && vinylAudioRef.current) {
      rawMs = Math.round((vinylAudioRef.current.currentTime || 0) * 1000);
    } else if (playerMode === 'youtube' && ytPlayerRef.current?.getCurrentTime) {
      try {
        rawMs = Math.round((ytPlayerRef.current.getCurrentTime() || 0) * 1000);
      } catch {
        rawMs = 0;
      }
    } else if (playerMode === 'webaudio' && melodySong) {
      const st = melodyPlayer.getState();
      if (st.songSlug === melodySong.slug) {
        const beatDurSec = 60 / (melodySong.bpm || 108);
        rawMs = Math.round(st.currentBeat * beatDurSec * 1000);
      }
    } else if (playerMode === 'neural') {
      rawMs = neuralLineRef.current.baseMs;
    }
    return resolveClockWithSeekHold(seekGuardRef.current, rawMs, playerMode, effectivePlaying, playbackRate);
  }, [playerMode, melodySong, effectivePlaying, playbackRate]);

  const webaudioLyrics: LyricLine[] = useMemo(() => {
    if (!melodySong?.lyrics_timed?.length) return [];
    const beatDurSec = 60 / (melodySong.bpm || 108);
    return melodySong.lyrics_timed.map((ln) => {
      const startMs = Math.max(0, Math.round(Number(ln.startBeat || 0) * beatDurSec * 1000));
      const endMs = Math.max(startMs + 400, Math.round(Number(ln.endBeat || 0) * beatDurSec * 1000));
      return {
        start_ms: startMs,
        end_ms: endMs,
        start: Number((startMs / 1000).toFixed(3)),
        end: Number((endMs / 1000).toFixed(3)),
        en: String(ln.text || ''),
        vi: String(ln.vi || ''),
      };
    });
  }, [melodySong]);

  const effectiveTimingStatus: MediaTimingStatus = useMemo(() => {
    if (playerMode === 'webaudio' && webaudioLyrics.length > 0) return 'VERIFIED_SYNCED';
    if (!activeTrack) return 'MISSING_TRANSCRIPT';
    const rev = activeTrack.review_state || '';
    if (rev === 'wrong_recording_mismatch') return 'WRONG_RECORDING';
    const lines = activeTrack.lyrics || [];
    if (!lines.length) return 'MISSING_TRANSCRIPT';
    if (activeTrack.timing_status) return activeTrack.timing_status;
    const durMs = Math.max(1000, (activeTrack.duration_sec || 0) * 1000);
    const cov = computeTranscriptCoverageRatio(lines, durMs, activeTrack.coverage_ratio);
    if (
      (rev === 'verified_reference' || rev === 'verified_pd_original' || rev === 'user_calibrated' || rev === 'verified_youtube_captions') &&
      lines.length >= 4 &&
      cov >= 0.45
    ) {
      return 'VERIFIED_SYNCED';
    }
    return 'PARTIAL';
  }, [activeTrack, playerMode, webaudioLyrics.length]);

  const effectiveOffsetMs =
    modeTab === 'calibrate'
      ? auditionMode === 'baseline' && savedBaseline
        ? savedBaseline.offsetMs
        : draftOffsetMs
      : playerMode === 'webaudio'
        ? 0
        : (activeTrack?.global_offset_ms || 0) + liveOffsetDeltaMs;

  const activeLines =
    modeTab === 'calibrate'
      ? auditionMode === 'baseline' && savedBaseline
        ? savedBaseline.lines
        : draftLines
      : playerMode === 'webaudio' && webaudioLyrics.length > 0
        ? webaudioLyrics
        : activeTrack?.lyrics || [];

  const computedCoverageRatio = useMemo(
    () => computeTranscriptCoverageRatio(activeLines, durationMs, activeTrack?.coverage_ratio),
    [activeLines, durationMs, activeTrack?.coverage_ratio]
  );

  const syncBadge = useMemo(
    () =>
      resolveMediaSyncBadge({
        lineCount: activeLines.length,
        timingStatus: effectiveTimingStatus,
        reviewState: activeTrack?.review_state,
        playbackState: resolvedPlaybackState,
        coverageRatio: computedCoverageRatio,
      }),
    [activeLines.length, effectiveTimingStatus, activeTrack?.review_state, resolvedPlaybackState, computedCoverageRatio]
  );

  const isLearningDataReady =
    activeLines.length > 0 &&
    effectiveTimingStatus !== 'WRONG_RECORDING' &&
    effectiveTimingStatus !== 'MISSING_TRANSCRIPT';

  const seekMediaMs = useCallback(
    (targetMs: number, autoPlay = true, autoStopEndMs: number | null = null) => {
      resumeSharedAudioContext();
      const clampedMs = Math.max(0, Math.min(durationMs || 600_000, Math.round(targetMs)));
      const seq = ++seekGuardRef.current.seekSeq;
      seekGuardRef.current.pendingSeekTargetMs = clampedMs;
      seekGuardRef.current.pendingSeekStartedAt = Date.now();
      seekGuardRef.current.lastStableTimeMs = clampedMs;
      autoStopTargetMsRef.current = autoStopEndMs;
      setCurrentTimeMs(clampedMs);

      if (playerMode === 'vinyl' && vinylAudioRef.current) {
        vinylAudioRef.current.currentTime = clampedMs / 1000;
        if (autoPlay) {
          void vinylAudioRef.current.play().catch(() => {});
        }
      } else if (playerMode === 'youtube' && ytPlayerRef.current?.seekTo) {
        try {
          ytPlayerRef.current.seekTo(clampedMs / 1000, true);
          if (autoPlay) {
            ytPlayerRef.current.playVideo?.();
          }
        } catch {
          // ignore
        }
      } else if (playerMode === 'webaudio' && melodySong) {
        const beatDurSec = 60 / (melodySong.bpm || 108);
        const targetBeat = Math.max(0, clampedMs / 1000 / beatDurSec);
        melodyPlayer.seekBeat(targetBeat, melodySong);
        if (autoPlay) {
          void melodyPlayer.play(melodySong, {
            tempoScale: playbackRate,
            startBeat: targetBeat,
          });
        }
      } else if (playerMode === 'neural') {
        const lines = activeTrack?.lyrics || [];
        const activeOffset = modeTab === 'calibrate' ? draftOffsetMs : activeTrack?.global_offset_ms || 0;
        const effMs = clampedMs - activeOffset;
        const idx = lines.findIndex((ln) => effMs >= ln.start_ms && effMs <= ln.end_ms);
        const pickedIdx = idx >= 0 ? idx : Math.max(0, lines.findIndex((ln) => ln.start_ms >= effMs));
        neuralLineRef.current = { idx: pickedIdx, baseMs: clampedMs };
        if (autoPlay && lines[pickedIdx]) {
          internalAudioGuardRef.current = true;
          setIsPlaying(true);
          void zopaAudio
            .playTts(lines[pickedIdx].en, 'US', playbackRate, {
              mediaTitle: activeTrack?.title,
              mediaKind: 'music',
            })
            .finally(() => {
              internalAudioGuardRef.current = false;
              setIsPlaying(false);
            });
        }
      }

      // Measure settled clock vs target immediately on next microtask/frame for synchronous/webaudio/HTML adapters
      window.setTimeout(() => {
        if (seq !== seekGuardRef.current.seekSeq) return;
        const actualMs = readMediaTimeMs();
        const errMs = Math.abs(actualMs - clampedMs);
        const expectedLine = findActiveLyricIndex(activeLines, clampedMs, effectiveOffsetMs);
        const actualLine = findActiveLyricIndex(activeLines, actualMs, effectiveOffsetMs);
        seekHistoryRef.current = [
          ...seekHistoryRef.current.slice(-49),
          {
            seq,
            adapter: playerMode,
            targetMs: clampedMs,
            actualMs,
            errMs,
            expectedLineIdx: expectedLine,
            actualLineIdx: actualLine,
            ts: Date.now(),
          },
        ];
      }, playerMode === 'youtube' ? 180 : 35);
    },
    [activeLines, activeTrack, draftOffsetMs, durationMs, effectiveOffsetMs, melodySong, modeTab, playbackRate, playerMode, readMediaTimeMs]
  );

  const activeLinesRef = useRef(activeLines);
  activeLinesRef.current = activeLines;
  const effectiveOffsetMsRef = useRef(effectiveOffsetMs);
  effectiveOffsetMsRef.current = effectiveOffsetMs;
  const seekMediaMsRef = useRef(seekMediaMs);
  seekMediaMsRef.current = seekMediaMs;
  const readMediaTimeMsRef = useRef(readMediaTimeMs);
  readMediaTimeMsRef.current = readMediaTimeMs;
  const abRepeatARef = useRef(abRepeatA);
  abRepeatARef.current = abRepeatA;
  const abRepeatBRef = useRef(abRepeatB);
  abRepeatBRef.current = abRepeatB;
  const effectivePlayingRef = useRef(effectivePlaying);
  effectivePlayingRef.current = effectivePlaying;

  // Lightweight state check when YouTube is mounted & paused/ready so direct clicks inside iframe start playback tracking immediately
  useEffect(() => {
    if (!activeTrackKey || playerMode !== 'youtube') return;
    const poll = window.setInterval(() => {
      const yt = ytPlayerRef.current;
      if (!yt?.getPlayerState) return;
      try {
        const st = Number(yt.getPlayerState());
        if (st === 1 && !effectivePlayingRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(true);
          setMediaState('PLAYING');
        } else if (st === 2 && effectivePlayingRef.current) {
          seekGuardRef.current.isBuffering = false;
          setIsBuffering(false);
          setIsPlaying(false);
          setMediaState('PAUSED');
        } else if (st === 1 && yt.getCurrentTime) {
          const stableMs = readMediaTimeMsRef.current();
          if (Math.abs(stableMs - lastReportedMsRef.current) >= 40) {
            lastReportedMsRef.current = stableMs;
            setCurrentTimeMs(stableMs);
          }
        }
      } catch {
        // ignore
      }
    }, 250);
    return () => window.clearInterval(poll);
  }, [activeTrackKey, playerMode]);

  // requestAnimationFrame loop runs ONLY while actively playing, buffering, or settling a seek
  useEffect(() => {
    if (!activeTrackKey) return;
    if (!effectivePlaying && !isBuffering && seekGuardRef.current.pendingSeekTargetMs === null) {
      return;
    }

    const tick = () => {
      const nowMs = readMediaTimeMsRef.current();
      if (Math.abs(nowMs - lastReportedMsRef.current) >= 25 || seekGuardRef.current.pendingSeekTargetMs !== null) {
        lastReportedMsRef.current = nowMs;
        setCurrentTimeMs(nowMs);
      }

      const wallNow = Date.now();
      if (effectivePlayingRef.current && playerMode === 'youtube' && ytPlayerRef.current?.getPlayerState) {
        try {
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
        } catch {
          // ignore
        }
      }

      if (autoStopTargetMsRef.current !== null && effectivePlayingRef.current) {
        if (nowMs >= autoStopTargetMsRef.current) {
          autoStopTargetMsRef.current = null;
          if (playerMode === 'vinyl' && vinylAudioRef.current) {
            vinylAudioRef.current.pause();
          } else if (playerMode === 'youtube' && ytPlayerRef.current) {
            try {
              ytPlayerRef.current.pauseVideo?.();
            } catch {
              // ignore
            }
          } else if (playerMode === 'webaudio') {
            melodyPlayer.pause();
          }
          setIsPlaying(false);
          setMediaState('PAUSED');
        }
      } else if (loopSentenceRef.current && effectivePlayingRef.current) {
        const lines = activeLinesRef.current;
        const off = effectiveOffsetMsRef.current;
        const targetIdx =
          loopLineIdxRef.current !== null && lines[loopLineIdxRef.current]
            ? loopLineIdxRef.current
            : findActiveLyricIndex(lines, nowMs, off, 'PLAYING');
        const loopLn = targetIdx >= 0 ? lines[targetIdx] : null;
        if (loopLn && (nowMs >= loopLn.end_ms + off || nowMs < loopLn.start_ms + off - 350) && wallNow - lastAbSeekRef.current > 450) {
          lastAbSeekRef.current = wallNow;
          seekMediaMsRef.current(Math.max(0, loopLn.start_ms + off), true, null);
        }
      } else if (validateAbRange(abRepeatARef.current, abRepeatBRef.current) && abRepeatARef.current !== null && abRepeatBRef.current !== null && effectivePlayingRef.current) {
        if ((nowMs >= abRepeatBRef.current || nowMs < abRepeatARef.current - 400) && wallNow - lastAbSeekRef.current > 450) {
          lastAbSeekRef.current = wallNow;
          seekMediaMsRef.current(abRepeatARef.current, true, null);
        }
      }

      rafIdRef.current = requestAnimationFrame(tick);
    };

    rafIdRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafIdRef.current !== null) {
        cancelAnimationFrame(rafIdRef.current);
        rafIdRef.current = null;
      }
    };
  }, [activeTrackKey, effectivePlaying, isBuffering, playerMode]);

  const activeLineIdx = useMemo(
    () => findActiveLyricIndex(activeLines, currentTimeMs, effectiveOffsetMs, resolvedPlaybackState),
    [activeLines, currentTimeMs, effectiveOffsetMs, resolvedPlaybackState]
  );

  const activeWordIdx = useMemo(() => {
    if (activeLineIdx < 0 || !activeLines[activeLineIdx]) return -1;
    const ln = activeLines[activeLineIdx];
    return findActiveWordIndex(ln.words_ms, currentTimeMs, effectiveOffsetMs, Boolean(ln.has_word_timing));
  }, [activeLineIdx, activeLines, currentTimeMs, effectiveOffsetMs]);

  // Publish live telemetry & programmatic actions for QA benchmarking
  useEffect(() => {
    if (!activeTrack) return;
    const stats = computeTelemetryStats(seekHistoryRef.current);
    const activeLn = activeLineIdx >= 0 ? activeLines[activeLineIdx] : null;
    const snap = {
      trackId: activeTrack.id,
      mediaId: activeTrack.id,
      trackSlug: activeTrack.slug,
      videoId: activeTrack.youtube_id || '',
      recordingVersion: activeTrack.recording_identity?.edition || '',
      adapter: playerMode,
      timingStatus: effectiveTimingStatus,
      syncBadgeState: syncBadge.state,
      coverageRatio: computedCoverageRatio,
      playbackState: toLegacyPlaybackState(resolvedPlaybackState),
      stateMachine: resolvedPlaybackState,
      playbackRate,
      currentTimeMs,
      durationMs,
      effectiveOffsetMs,
      activeLineIdx,
      activeSentenceIndex: activeLineIdx,
      activeWordIndex: activeWordIdx,
      sentenceStartMs: activeLn ? activeLn.start_ms : null,
      sentenceEndMs: activeLn ? activeLn.end_ms : null,
      lineCount: activeLines.length,
      seekSeq: seekGuardRef.current.seekSeq,
      seekHistory: seekHistoryRef.current,
      ...stats,
    };
    publishMediaTelemetry(snap);
    window.__ZOPA_MEDIA_ACTIONS__ = {
      seekMs: (ms: number, autoPlay = false) => seekMediaMs(ms, autoPlay, null),
      togglePlayPause: () => handleTogglePlayPause(),
      stop: () => stopAllAudioAndTimers(true),
      getState: () => window.__ZOPA_MEDIA_TELEMETRY__ || snap,
    };
  });

  // Auto-scroll Apple Music lyrics gently to center active line
  useEffect(() => {
    const behavior: ScrollBehavior = reducedMotion ? 'auto' : 'smooth';
    if (immersiveOpen && activeLineIdx >= 0 && immersiveActiveLyricRef.current) {
      immersiveActiveLyricRef.current.scrollIntoView({ behavior, block: 'center' });
    } else if ((modeTab === 'karaoke' || modeTab === 'singalong') && activeLineIdx >= 0 && activeLyricRef.current) {
      activeLyricRef.current.scrollIntoView({ behavior, block: 'center' });
    }
  }, [activeLineIdx, modeTab, immersiveOpen, reducedMotion]);

  const handleTogglePlayPause = () => {
    resumeSharedAudioContext();
    autoStopTargetMsRef.current = null;
    if (playerMode === 'vinyl' && vinylAudioRef.current) {
      if (vinylAudioRef.current.paused) {
        void vinylAudioRef.current.play().catch(() => setPlayerMode('neural'));
      } else {
        vinylAudioRef.current.pause();
      }
    } else if (playerMode === 'youtube' && ytPlayerRef.current) {
      if (isPlaying) ytPlayerRef.current.pauseVideo?.();
      else ytPlayerRef.current.playVideo?.();
    } else if (playerMode === 'webaudio' && melodySong) {
      if (melodyState.status === 'playing' && melodyState.songSlug === melodySong.slug) {
        melodyPlayer.pause();
      } else if (melodyState.status === 'paused' && melodyState.songSlug === melodySong.slug) {
        melodyPlayer.resume();
      } else {
        void melodyPlayer.play(melodySong, { tempoScale: playbackRate });
      }
    } else if (playerMode === 'neural') {
      if (isPlaying) {
        stopAllAudioAndTimers(false);
      } else {
        const idx = Math.max(0, activeLineIdx);
        const ln = activeLines[idx];
        if (ln) {
          seekMediaMs(ln.start_ms + effectiveOffsetMs, true, null);
        }
      }
    }
  };

  const handleLineClick = (ln: LyricLine, idx?: number) => {
    const startTarget = Math.max(0, ln.start_ms + effectiveOffsetMs - (practiceAutoStop ? prerollMs : 0));
    const endTarget = practiceAutoStop ? ln.end_ms + effectiveOffsetMs + postrollMs : null;
    if (typeof idx === 'number') setLoopLineIdx(idx);
    seekMediaMs(startTarget, true, endTarget);
  };

  const handleStepLine = (delta: number) => {
    if (!activeLines.length) return;
    const base = activeLineIdx >= 0 ? activeLineIdx : delta > 0 ? -1 : 0;
    const targetIdx = Math.max(0, Math.min(activeLines.length - 1, base + delta));
    handleLineClick(activeLines[targetIdx], targetIdx);
  };

  const handleAuditionLine = (ln: LyricLine, offsetOverrideMs: number, autoStop: boolean) => {
    const startTarget = Math.max(0, ln.start_ms + offsetOverrideMs - (autoStop ? prerollMs : 0));
    const endTarget = autoStop ? ln.end_ms + offsetOverrideMs + postrollMs : null;
    seekMediaMs(startTarget, true, endTarget);
  };

  const handleSetA = () => {
    const t = readMediaTimeMs();
    setAbRepeatA(t);
    showToast(`Đã đặt điểm A tại ${formatMsShort(t)}`);
  };

  const handleSetB = () => {
    const t = readMediaTimeMs();
    if (abRepeatA !== null && t <= abRepeatA + 500) {
      showToast('Điểm B phải nằm sau điểm A ít nhất 0.5 giây.');
      return;
    }
    setAbRepeatB(t);
    showToast(`Đã đặt điểm B tại ${formatMsShort(t)} — bật lặp đoạn A–B!`);
  };

  const handleStartShadow = (idx: number, targetText: string) => {
    if (shadowIdx === idx) {
      try {
        speechRecRef.current?.stop();
      } catch {
        // ignore
      }
      setShadowIdx(null);
      return;
    }
    const SR =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
    if (!SR) {
      showToast('Trình duyệt chưa hỗ trợ SpeechRecognition — phát giọng mẫu để bạn nhại theo.');
      void zopaAudio.playTts(targetText, pronAccent, 0.85, {
        mediaTitle: targetText,
        mediaKind: 'pronunciation',
      });
      return;
    }
    const rec = new SR() as {
      lang: string;
      interimResults: boolean;
      onresult: (ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
      onend: () => void;
      start: () => void;
      stop: () => void;
    };
    rec.lang = 'en-US';
    rec.interimResults = true;
    rec.onresult = (ev) => {
      let full = '';
      for (let i = 0; i < ev.results.length; i++) full += ev.results[i][0].transcript + ' ';
      setShadowSpoken((prev) => ({ ...prev, [idx]: full.trim() }));
    };
    rec.onend = () => setShadowIdx(null);
    speechRecRef.current = rec;
    setShadowIdx(idx);
    rec.start();
  };

  // Calibration Editor helpers
  const adjustDraftOffset = (nextOffset: number) => {
    pushUndoSnapshot();
    setAuditionMode('draft');
    setDraftOffsetMs(nextOffset);
  };

  const updateDraftLine = (idx: number, patch: Partial<LyricLine>, recordUndo = true) => {
    if (recordUndo) pushUndoSnapshot();
    setAuditionMode('draft');
    setDraftLines((prev) => {
      const next = prev.map((l, i) => (i === idx ? { ...l, ...patch } : l));
      const cur = next[idx];
      if (cur) {
        cur.start_ms = Math.max(0, Math.round(cur.start_ms));
        cur.end_ms = Math.max(cur.start_ms + 300, Math.round(cur.end_ms));
        cur.start = Number((cur.start_ms / 1000).toFixed(3));
        cur.end = Number((cur.end_ms / 1000).toFixed(3));
      }
      return next;
    });
  };

  const handleSplitDraftLine = (idx: number) => {
    const ln = draftLines[idx];
    if (!ln) return;
    const words = ln.en.trim().split(/\s+/).filter(Boolean);
    if (words.length < 2 || ln.end_ms - ln.start_ms < 800) {
      showToast('Câu quá ngắn để tách đôi.');
      return;
    }
    pushUndoSnapshot();
    setAuditionMode('draft');
    const midWord = Math.ceil(words.length / 2);
    const midMs = Math.round((ln.start_ms + ln.end_ms) / 2);
    const first: LyricLine = {
      ...ln,
      end_ms: midMs,
      end: Number((midMs / 1000).toFixed(3)),
      en: words.slice(0, midWord).join(' '),
      has_word_timing: false,
      words_ms: undefined,
    };
    const second: LyricLine = {
      ...ln,
      start_ms: midMs,
      start: Number((midMs / 1000).toFixed(3)),
      en: words.slice(midWord).join(' '),
      vi: '',
      has_word_timing: false,
      words_ms: undefined,
    };
    setDraftLines((prev) => {
      const out = [...prev];
      out.splice(idx, 1, first, second);
      return out;
    });
  };

  const handleMergeNextLine = (idx: number) => {
    if (idx < 0 || idx >= draftLines.length - 1) return;
    pushUndoSnapshot();
    setAuditionMode('draft');
    setDraftLines((prev) => {
      if (idx < 0 || idx >= prev.length - 1) return prev;
      const a = prev[idx];
      const b = prev[idx + 1];
      const merged: LyricLine = {
        ...a,
        end_ms: Math.max(a.end_ms, b.end_ms),
        end: Number((Math.max(a.end_ms, b.end_ms) / 1000).toFixed(3)),
        en: `${a.en.trim()} ${b.en.trim()}`.trim(),
        vi: [a.vi, b.vi].filter(Boolean).join(' '),
        has_word_timing: false,
        words_ms: undefined,
      };
      const out = [...prev];
      out.splice(idx, 2, merged);
      return out;
    });
  };

  const handleSaveTiming = async () => {
    if (!activeTrack) return;
    if (activeTrack.id <= 0) {
      const localCalib: MusicTrackDetail = {
        ...activeTrack,
        global_offset_ms: Math.round(draftOffsetMs),
        review_state: draftReviewState === 'auto_normalized_needs_review' ? 'user_calibrated' : draftReviewState,
        timing_source: 'user_calibrated',
        recording_identity: {
          ...activeTrack.recording_identity,
          edition: draftEdition.trim() || activeTrack.recording_identity.edition,
        },
        lyrics: draftLines.map((ln) => ({ ...ln })),
      };
      try {
        localStorage.setItem(
          `zopa_song_calib_${activeTrack.slug}`,
          JSON.stringify({
            global_offset_ms: localCalib.global_offset_ms,
            review_state: localCalib.review_state,
            timing_source: localCalib.timing_source,
            lyrics: localCalib.lyrics,
          })
        );
      } catch {
        // ignore storage quota errors
      }
      hydrateDraftFromTrack(localCalib);
      onTrackUpdated?.(localCalib);
      showToast('Đã lưu hiệu chỉnh timing cho bài hát thiếu nhi!');
      return;
    }

    setSavingTiming(true);
    try {
      const payload = {
        global_offset_ms: Math.round(draftOffsetMs),
        edition: draftEdition.trim() || 'official_audio_sync',
        review_state: draftReviewState,
        timing_source: draftReviewState === 'verified_reference' ? 'manual_calibrated_v56' : 'user_calibrated',
        lines: draftLines.map((ln) => ({
          start_ms: Math.round(ln.start_ms),
          end_ms: Math.round(ln.end_ms),
          en: ln.en,
          vi: ln.vi || '',
          key_phrase: ln.key_phrase || null,
          has_word_timing: Boolean(ln.has_word_timing && ln.words_ms?.length),
          words_ms: ln.words_ms || null,
        })),
      };
      const updated = await apiPut<{
        track_id: number;
        global_offset_ms: number;
        review_state: string;
        timing_source: string;
        recording_identity: RecordingIdentity;
        instrumental_gaps: InstrumentalGap[];
        lines: LyricLine[];
      }>(`/api/immersion/music/${activeTrack.id}/timing`, payload);

      const merged: MusicTrackDetail = {
        ...activeTrack,
        global_offset_ms: updated.global_offset_ms,
        review_state: updated.review_state,
        timing_source: updated.timing_source,
        recording_identity: updated.recording_identity,
        instrumental_gaps: updated.instrumental_gaps || [],
        lyrics: updated.lines,
      };
      hydrateDraftFromTrack(merged);
      onTrackUpdated?.(merged);
      showToast('Đã lưu timing đồng bộ vào cơ sở dữ liệu!');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi kiểm tra hoặc lưu timing.');
    } finally {
      setSavingTiming(false);
    }
  };

  const statusBanner = useMemo(() => {
    if (!activeLines.length) {
      return { en: '♪ Chưa có lời thoại đồng bộ cho bản thu này', vi: 'Bạn vẫn có thể xem/nghe media bình thường.' };
    }
    if (effectiveTimingStatus === 'WRONG_RECORDING') {
      return {
        en: '⚠ Cảnh báo lệch bản thu',
        vi: 'Lời hiện tại không khớp với video/audio đang mở — chế độ luyện tập đã tạm khóa để tránh học sai.',
      };
    }
    const effMs = currentTimeMs - effectiveOffsetMs;
    const firstStart = activeLines[0].start_ms;
    if (effMs < firstStart && (firstStart >= 1500 || resolvedPlaybackState === 'IDLE' || resolvedPlaybackState === 'READY')) {
      const remainSec = Math.max(1, Math.ceil((firstStart - effMs) / 1000));
      return {
        en:
          resolvedPlaybackState === 'IDLE' || resolvedPlaybackState === 'READY'
            ? `♪ Sẵn sàng · Câu 1 bắt đầu tại ${formatMsShort(firstStart + effectiveOffsetMs)}`
            : `♪ Nhạc dạo / Intro · Vào lời sau ${remainSec}s`,
        vi: `Câu 1 (${formatMsShort(firstStart + effectiveOffsetMs)}): “${activeLines[0].en}”`,
      };
    }
    if (activeLineIdx === -1) {
      const gaps = activeTrack?.instrumental_gaps || [];
      const realGap = gaps.find((g) => effMs >= g.start_ms && effMs < g.end_ms);
      if (realGap) {
        const remainSec = Math.max(1, Math.ceil((realGap.end_ms - effMs) / 1000));
        const nextLn = activeLines.find((ln) => ln.start_ms >= effMs);
        return {
          en: `♪ Nhạc dạo / Nghỉ giữa đoạn · Tiếp tục sau ${remainSec}s`,
          vi: nextLn ? `Tiếp theo (${formatMsShort(nextLn.start_ms + effectiveOffsetMs)}): “${nextLn.en}”` : '',
        };
      }
      return null;
    }
    return null;
  }, [activeLineIdx, activeLines, activeTrack?.instrumental_gaps, currentTimeMs, effectiveOffsetMs, effectiveTimingStatus, resolvedPlaybackState]);

  if (!activeTrack) {
    return (
      <div className="zopa-card p-12 text-center text-sm text-slate-500">
        Chọn một bài hát phía trên để bắt đầu.
      </div>
    );
  }

  const ytBlocked = Boolean(activeTrack.youtube_id && ytBlockedIds[activeTrack.youtube_id]);
  const palette = pickTrackPalette(activeTrack);
  const remainingMs = Math.max(0, durationMs - currentTimeMs);

  const isCalibratedSync =
    activeTrack.timing_source === 'manual_calibrated_v56' ||
    activeTrack.timing_source === 'user_calibrated' ||
    activeTrack.timing_source === 'manual_calibrated' ||
    activeTrack.review_state === 'verified_reference' ||
    activeTrack.review_state === 'user_calibrated';

  const renderAppleLyricStage = (isFullscreen: boolean) => (
    <div
      data-lyrics-stage="true"
      className={isFullscreen ? 'space-y-6 px-2 sm:px-6 py-6' : 'space-y-5 px-3 py-5'}
    >
      {statusBanner && (
        <div className="rounded-2xl border border-white/15 bg-white/10 px-4 py-3 text-center backdrop-blur-md">
          <div className="text-sm font-extrabold text-white">{statusBanner.en}</div>
          {statusBanner.vi && <div className="mt-0.5 text-xs text-white/75">{statusBanner.vi}</div>}
        </div>
      )}

      {activeLines.map((ln, idx) => {
        const isAct = idx === activeLineIdx;
        const isPast = activeLineIdx >= 0 && idx < activeLineIdx;
        const hasValidTiming = Number.isFinite(ln.start_ms) && Number.isFinite(ln.end_ms) && ln.end_ms > ln.start_ms;
        const dist = activeLineIdx >= 0 ? Math.abs(idx - activeLineIdx) : idx === 0 ? 1 : 2;
        const focusClass = isAct
          ? reducedMotion
            ? 'opacity-100 bg-gradient-to-r from-sky-400/30 via-indigo-400/22 to-fuchsia-400/22 border border-sky-200/60 shadow-[0_10px_28px_rgba(56,189,248,0.22),inset_0_1px_0_rgba(255,255,255,0.42)] backdrop-blur-md'
            : 'opacity-100 scale-[1.012] origin-left bg-gradient-to-r from-sky-400/30 via-indigo-400/22 to-fuchsia-400/22 border border-sky-200/60 shadow-[0_10px_28px_rgba(56,189,248,0.22),inset_0_1px_0_rgba(255,255,255,0.42)] backdrop-blur-md'
          : isPast
            ? 'opacity-75 hover:opacity-100 hover:bg-white/10'
            : dist === 1
              ? 'opacity-90 hover:opacity-100 hover:bg-white/10'
              : 'opacity-75 hover:opacity-100 hover:bg-white/10';
        const hasWords = Boolean(ln.has_word_timing && ln.words_ms && ln.words_ms.length > 0);
        const transitionClass = reducedMotion ? '' : 'transition-all duration-300 ease-out';

        return (
          <button
            key={idx}
            ref={isAct ? (isFullscreen ? immersiveActiveLyricRef : activeLyricRef) : null}
            type="button"
            onClick={() => handleLineClick(ln, idx)}
            className={`group block w-full text-left focus-visible:outline-2 focus-visible:outline-white/80 rounded-2xl px-3 py-2 ${transitionClass} ${focusClass}`}
          >
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1.5">
                <p
                  className={`leading-snug tracking-tight transition-colors duration-300 ${
                    isAct
                      ? isFullscreen
                        ? 'text-2xl sm:text-4xl font-black text-sky-100 drop-shadow-[0_2px_10px_rgba(56,189,248,0.45)]'
                        : 'text-2xl sm:text-[26px] font-black text-sky-100 drop-shadow-[0_2px_10px_rgba(56,189,248,0.45)]'
                      : isFullscreen
                        ? 'text-xl sm:text-2xl font-bold text-white/95'
                        : 'text-lg sm:text-xl font-bold text-white/95'
                  }`}
                >
                  {hasWords && ln.words_ms
                    ? ln.words_ms.map((w, wi) => {
                        const wordActive = isAct && wi === activeWordIdx;
                        return (
                          <span
                            key={wi}
                            className={
                              wordActive
                                ? 'text-amber-200 underline decoration-2 underline-offset-4'
                                : ''
                            }
                          >
                            {w.word}{' '}
                          </span>
                        );
                      })
                    : ln.en.split(/(\s+)/).map((tok, ti) =>
                        /^\s+$/.test(tok) ? (
                          tok
                        ) : (
                          <span
                            key={ti}
                            onClick={(e) => {
                              e.stopPropagation();
                              const clean = tok.replace(/[^A-Za-z'-]/g, '');
                              if (clean) void zopaAudio.playWord(clean, 'US', isPreschool ? 0.78 : 1.0);
                            }}
                            className="rounded px-0.5 hover:bg-white/20"
                            title="Bấm để nghe phát âm từ này"
                          >
                            {tok}
                          </span>
                        )
                      )}
                </p>
                {showTranslations && ln.vi && (
                  <p className={`text-sm ${isAct ? 'font-medium text-sky-200' : 'text-white/65'}`}>
                    {ln.vi}
                  </p>
                )}
              </div>

              <div className="flex shrink-0 items-center gap-1.5 opacity-65 group-hover:opacity-100">
                <span
                  onClick={(e) => {
                    e.stopPropagation();
                    setLoopLineIdx(idx);
                    seekMediaMs(
                      Math.max(0, ln.start_ms + effectiveOffsetMs - (practiceAutoStop ? prerollMs : 0)),
                      true,
                      practiceAutoStop ? ln.end_ms + effectiveOffsetMs + postrollMs : null
                    );
                  }}
                  title="Nghe từ câu này"
                  className="hidden sm:inline-flex items-center gap-0.5 rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-bold text-white hover:bg-white/30"
                >
                  ▶ Câu
                </span>
                <span className="font-mono text-[11px] text-white/75">
                  {hasValidTiming ? formatMmSs((ln.start_ms + effectiveOffsetMs) / 1000) : '—'}
                </span>
                {ln.key_phrase && (
                  <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-white/15 px-2 py-0.5 font-mono text-[10px] font-bold text-white/90">
                    <Sparkles className="h-2.5 w-2.5" />
                    {ln.key_phrase}
                  </span>
                )}
              </div>
            </div>
          </button>
        );
      })}
    </div>
  );

  const renderAppleTransport = (compact = false) => (
    <div className="space-y-3" data-media-controls="true">
      <div className="space-y-1">
        <input
          type="range"
          min={0}
          max={Math.max(1000, durationMs)}
          step={100}
          value={Math.min(durationMs, currentTimeMs)}
          onChange={(e) => seekMediaMs(Number(e.target.value), effectivePlaying, null)}
          aria-label="Thanh tua bài hát"
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-white/25 accent-white"
        />
        <div className="flex items-center justify-between font-mono text-[11px] text-white/75">
          <span>{formatMmSs(currentTimeMs / 1000)}</span>
          <div className="flex items-center gap-1">
            {modeTab !== 'calibrate' && (
              <button
                type="button"
                onClick={() => setLiveOffsetDeltaMs((d) => d - 500)}
                className="rounded px-1.5 py-0.5 text-[10px] bg-white/10 hover:bg-white/25 text-white/85"
                title="Đẩy lời sớm hơn 0.5s"
              >
                -0.5s
              </button>
            )}
            <span className="text-white/70">
              {effectiveOffsetMs >= 0 ? `+${effectiveOffsetMs}` : effectiveOffsetMs}ms
            </span>
            {modeTab !== 'calibrate' && (
              <button
                type="button"
                onClick={() => setLiveOffsetDeltaMs((d) => d + 500)}
                className="rounded px-1.5 py-0.5 text-[10px] bg-white/10 hover:bg-white/25 text-white/85"
                title="Lùi lời trễ hơn 0.5s"
              >
                +0.5s
              </button>
            )}
          </div>
          <span>-{formatMmSs(remainingMs / 1000)}</span>
        </div>
      </div>

      <div className="flex items-center justify-center gap-4 pt-1">
        <button
          type="button"
          onClick={() => handleStepLine(-1)}
          className="rounded-full p-2 text-white/80 hover:bg-white/15 hover:text-white transition"
          title="Câu trước"
          aria-label="Câu trước"
        >
          <SkipBack className="h-5 w-5 fill-current" />
        </button>

        <button
          type="button"
          onClick={handleTogglePlayPause}
          className="flex h-12 w-12 items-center justify-center rounded-full bg-white text-slate-950 shadow-lg hover:scale-105 transition"
          title={effectivePlaying ? 'Tạm dừng' : 'Phát'}
          aria-label={effectivePlaying ? 'Tạm dừng' : 'Phát'}
        >
          {effectivePlaying ? (
            <Pause className="h-5 w-5 fill-current" />
          ) : (
            <Play className="h-5 w-5 fill-current ml-0.5" />
          )}
        </button>

        <button
          type="button"
          onClick={() => handleStepLine(1)}
          className="rounded-full p-2 text-white/80 hover:bg-white/15 hover:text-white transition"
          title="Câu tiếp theo"
          aria-label="Câu tiếp theo"
        >
          <SkipForward className="h-5 w-5 fill-current" />
        </button>

        <button
          type="button"
          onClick={() => stopAllAudioAndTimers(true)}
          className="inline-flex items-center gap-1 rounded-full border border-white/25 bg-rose-500/80 px-3 py-2 text-xs font-extrabold text-white hover:bg-rose-600 transition"
          title="Dừng hẳn & tắt mọi âm thanh"
          aria-label="Dừng hẳn"
        >
          <Square className="h-3.5 w-3.5 fill-current" />
          <span>Dừng</span>
        </button>
      </div>

      <div className="flex items-center gap-2.5 pt-1">
        <button
          type="button"
          onClick={() => setVolume((v) => (v > 0 ? 0 : 0.85))}
          className="text-white/75 hover:text-white"
          aria-label={volume === 0 ? 'Bật tiếng' : 'Tắt tiếng'}
        >
          {volume === 0 ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
        </button>
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={volume}
          onChange={(e) => setVolume(Number(e.target.value))}
          aria-label="Âm lượng"
          className="h-1 flex-1 cursor-pointer appearance-none rounded-full bg-white/25 accent-white"
        />
        {!compact && (
          <div className="flex items-center gap-1">
            {[0.75, 1, 1.25].map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => {
                  setPlaybackRate(r);
                  if (playerMode === 'webaudio' && melodySong && effectivePlaying) {
                    void melodyPlayer.play(melodySong, {
                      tempoScale: r,
                      startBeat: melodyState.currentBeat,
                      skipBusEvent: true,
                    });
                  }
                }}
                className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold transition ${
                  playbackRate === r
                    ? 'bg-white text-slate-950'
                    : 'bg-white/15 text-white/85 hover:bg-white/25'
                }`}
              >
                {r}x
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {localToast && (
        <div
          role="status"
          aria-live="polite"
          className="mb-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-bold text-indigo-800 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200"
        >
          {localToast}
        </div>
      )}

      <div
        data-music-stage="liquid-player"
        data-media-studio="true"
        className="media-studio-ambient relative overflow-hidden rounded-3xl border border-white/20 p-4 sm:p-6 shadow-2xl"
        style={{
          background: `radial-gradient(circle at 16% 18%, ${palette.a} 0%, transparent 56%), radial-gradient(circle at 84% 76%, ${palette.b} 0%, transparent 62%), radial-gradient(circle at 50% 50%, rgba(255,255,255,0.06) 0%, transparent 70%), ${palette.c}`,
        }}
      >
        {artworkUrl && (
          <img
            src={artworkUrl}
            alt=""
            aria-hidden="true"
            className={`pointer-events-none absolute inset-0 h-full w-full scale-125 object-cover opacity-30 blur-3xl transition-transform duration-1000 ${
              effectivePlaying && !reducedMotion ? 'animate-pulse scale-135' : ''
            }`}
          />
        )}
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full blur-3xl transition-opacity duration-700 ${
            effectivePlaying && !reducedMotion ? 'opacity-45 animate-pulse' : 'opacity-25'
          }`}
          style={{ background: palette.a }}
        />
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full blur-3xl transition-opacity duration-700 ${
            effectivePlaying && !reducedMotion ? 'opacity-45 animate-pulse' : 'opacity-25'
          }`}
          style={{ background: palette.b }}
        />
        <div className="pointer-events-none absolute inset-0 bg-slate-950/35" />

        <div className="relative z-10 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* LEFT (~40% / 5 cols): Liquid Glass Player Card + Grouped Transport Controls */}
          <div className="space-y-3.5 lg:col-span-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span
                data-sync-badge={syncBadge.state}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-bold backdrop-blur-md ${
                  syncBadge.state === 'SYNCED_LIVE' || syncBadge.state === 'PAUSED_SYNCED'
                    ? 'border-emerald-400/40 bg-emerald-400/20 text-emerald-100'
                    : syncBadge.state === 'PARTIAL_LIVE' || syncBadge.state === 'CONNECTING'
                      ? 'border-amber-400/40 bg-amber-400/20 text-amber-100'
                      : 'border-rose-400/40 bg-rose-400/20 text-rose-100'
                }`}
                title={`state: ${resolvedPlaybackState} · timing_status: ${effectiveTimingStatus} · timing_source: ${activeTrack.timing_source} · review_state: ${activeTrack.review_state}`}
              >
                <span>{syncBadge.label}</span>
              </span>

              <div className="flex items-center gap-1.5">
                {isPreschool ? (
                  <>
                    {activeTrack.youtube_id && (
                      <button
                        type="button"
                        onClick={() => {
                          if (ytBlocked) {
                            showToast('Video YouTube bị chặn nhúng — dùng Nhạc đệm WebAudio.');
                            return;
                          }
                          stopAllAudioAndTimers(true);
                          setPlayerMode('youtube');
                        }}
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md ${
                          playerMode === 'youtube'
                            ? 'border-rose-300 bg-rose-500 text-white'
                            : 'border-white/25 bg-white/10 text-white hover:bg-white/20'
                        }`}
                      >
                        <Film className="h-3.5 w-3.5" />
                        <span>Video Ca Nhạc</span>
                      </button>
                    )}
                    {melodySong && (
                      <button
                        type="button"
                        onClick={() => {
                          stopAllAudioAndTimers(true);
                          setPlayerMode('webaudio');
                        }}
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md ${
                          playerMode === 'webaudio'
                            ? 'border-teal-300 bg-teal-600 text-white'
                            : 'border-white/25 bg-white/10 text-white hover:bg-white/20'
                        }`}
                      >
                        <Music className="h-3.5 w-3.5" />
                        <span>Nhạc đệm WebAudio</span>
                      </button>
                    )}
                  </>
                ) : (
                  allowVinylMode && (
                    <button
                      type="button"
                      onClick={() => {
                        if (ytBlocked && playerMode !== 'youtube') {
                          showToast('Video YouTube bị chặn nhúng — đang dùng Đĩa Than.');
                          return;
                        }
                        stopAllAudioAndTimers(true);
                        setPlayerMode((prev) => (prev === 'youtube' ? 'vinyl' : 'youtube'));
                      }}
                      className="inline-flex items-center gap-1 rounded-full border border-white/25 bg-white/10 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-white/20 backdrop-blur-md"
                    >
                      {playerMode === 'youtube' ? <Disc3 className="h-3.5 w-3.5" /> : <Film className="h-3.5 w-3.5" />}
                      <span>{playerMode === 'youtube' ? 'Đĩa Than' : 'YouTube'}</span>
                    </button>
                  )
                )}

                <button
                  type="button"
                  onClick={() => setImmersiveOpen(true)}
                  className="inline-flex items-center gap-1 rounded-full border border-white/25 bg-white/10 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-white/20 backdrop-blur-md"
                  title="Mở sân khấu toàn màn hình"
                >
                  <Maximize2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Toàn màn hình</span>
                </button>
              </div>
            </div>

            {/* Liquid Glass Player Artwork / Video Card */}
            <div className="rounded-3xl border border-white/20 bg-white/10 p-3 shadow-2xl backdrop-blur-xl space-y-3.5">
              <div
                className={`relative w-full overflow-hidden rounded-2xl border border-white/15 bg-slate-950 shadow-inner ${
                  playerMode === 'youtube' ? 'aspect-video' : 'aspect-square'
                }`}
              >
                {playerMode === 'youtube' ? (
                  <div ref={ytSlotRef} className="h-full w-full" />
                ) : playerMode === 'webaudio' && melodySong ? (
                  <div className="relative flex h-full w-full flex-col items-center justify-center gap-3 p-6 text-center text-white">
                    <div className="inline-flex items-center gap-1.5 rounded-full border border-teal-300/35 bg-teal-500/20 px-3 py-1 text-[11px] font-extrabold text-teal-100">
                      <Music className="h-3.5 w-3.5" />
                      <span>Nhạc đệm tổng hợp WebAudio (Không phải giọng hát gốc)</span>
                    </div>
                    <div className="flex h-28 w-28 items-center justify-center rounded-3xl border border-white/25 bg-white/10 shadow-xl backdrop-blur-md">
                      <Music className={`h-14 w-14 text-amber-200 ${effectivePlaying ? 'animate-bounce' : ''}`} />
                    </div>
                    <div className="space-y-1">
                      <div className="text-base font-extrabold">{melodySong.title_en}</div>
                      <div className="font-mono text-xs text-white/75">
                        {melodySong.bpm} BPM · {melodySong.musical_key || 'C'} · {melodySong.instrument_preset || 'marimba'}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        const text = melodySong.lyrics_timed.map((l) => l.text).join(' ');
                        void zopaAudio.playTts(text, 'US', 0.72, {
                          mediaTitle: `${melodySong.title_en} (Đọc chậm)`,
                          mediaKind: 'music',
                        });
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/15 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/25"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      <span>Đọc lời chậm (0.72x)</span>
                    </button>
                  </div>
                ) : (
                  <div className="relative flex h-full w-full flex-col items-center justify-center p-6 text-white">
                    {artworkUrl && (
                      <img
                        src={artworkUrl}
                        alt={activeTrack.title}
                        className="absolute inset-0 h-full w-full scale-110 object-cover opacity-40 blur-md"
                      />
                    )}
                    {allowVinylMode && playerMode === 'vinyl' ? (
                      <div className="relative z-10 flex items-center justify-center">
                        <div
                          className={`absolute -inset-3 rounded-full bg-gradient-to-tr from-white/25 via-transparent to-sky-300/25 blur-md transition-opacity duration-500 ${
                            isPlaying && !reducedMotion ? 'opacity-90' : 'opacity-30'
                          }`}
                        />
                        <div
                          className={`relative flex h-48 w-48 items-center justify-center overflow-hidden rounded-full border-4 border-white/35 bg-slate-950 shadow-2xl ${
                            isPlaying && !reducedMotion ? 'animate-spin' : ''
                          }`}
                          style={{ animationDuration: '9s' }}
                        >
                          {artworkUrl && <img src={artworkUrl} alt={activeTrack.title} className="h-full w-full object-cover" />}
                          <div className="pointer-events-none absolute inset-3 rounded-full border border-white/15" />
                          <div className="pointer-events-none absolute inset-7 rounded-full border border-white/10" />
                          <div className="absolute h-9 w-9 rounded-full border-2 border-white/85 bg-slate-950 shadow-inner" />
                        </div>
                      </div>
                    ) : (
                      <div className="relative z-10 flex flex-col items-center gap-2 text-center">
                        <Sparkles className="h-12 w-12 text-amber-200" />
                        <div className="text-sm font-bold">{activeTrack.title}</div>
                      </div>
                    )}
                    <div className="relative z-10 mt-4 rounded-full border border-white/15 bg-black/50 px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-sky-200 backdrop-blur-md">
                      {playerMode === 'vinyl'
                        ? activeTrack.local_audio_url
                          ? 'Real Human Vocal · Master Clock'
                          : 'Liquid Vinyl Stream'
                        : 'Neural Sample Fallback'}
                    </div>
                  </div>
                )}
              </div>

              <div className="flex items-center justify-between gap-2 px-1">
                <div className="min-w-0">
                  <h2 className="truncate text-lg font-extrabold text-white">{activeTrack.title}</h2>
                  <p className="truncate text-xs text-white/75">
                    {activeTrack.artist} · {activeTrack.genre} · {activeTrack.cefr}
                  </p>
                </div>
                <span className="shrink-0 rounded-lg border border-white/15 bg-white/10 px-2 py-1 font-mono text-[10px] text-white/85">
                  {playerMode === 'youtube'
                    ? 'Video Giọng hát thật'
                    : playerMode === 'webaudio'
                      ? 'WebAudio Không lời'
                      : activeTrack.recording_identity?.edition || 'official_audio_sync'}
                </span>
              </div>

              {renderAppleTransport(false)}

              <LiquidAudioVisualizer
                adapter={playerMode}
                isPlaying={effectivePlaying}
                audioElement={vinylAudioRef.current}
                reducedMotion={reducedMotion}
              />

              <div className="flex flex-wrap items-center justify-between gap-1.5 border-t border-white/15 pt-3 text-xs">
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={handleSetA}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono font-bold transition ${
                      abRepeatA !== null
                        ? 'bg-white text-slate-950'
                        : 'border border-white/20 bg-white/10 text-white hover:bg-white/20'
                    }`}
                  >
                    <Repeat className="h-3 w-3" />
                    <span>A {abRepeatA !== null ? formatMmSs(abRepeatA / 1000) : ''}</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleSetB}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono font-bold transition ${
                      abRepeatB !== null
                        ? 'bg-sky-300 text-slate-950'
                        : 'border border-white/20 bg-white/10 text-white hover:bg-white/20'
                    }`}
                  >
                    <Repeat className="h-3 w-3" />
                    <span>B {abRepeatB !== null ? formatMmSs(abRepeatB / 1000) : ''}</span>
                  </button>
                  {(abRepeatA !== null || abRepeatB !== null) && (
                    <button
                      type="button"
                      onClick={() => {
                        setAbRepeatA(null);
                        setAbRepeatB(null);
                      }}
                      className="inline-flex items-center gap-1 rounded-lg bg-white/15 px-2 py-1 font-bold text-white/85 hover:bg-rose-500/70"
                    >
                      <X className="h-3 w-3" />
                      <span>Xóa</span>
                    </button>
                  )}
                </div>

                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-white/20 bg-white/10 px-2.5 py-1 text-[11px] font-bold text-white">
                  <input
                    type="checkbox"
                    checked={practiceAutoStop}
                    onChange={(e) => {
                      setPracticeAutoStop(e.target.checked);
                      if (!e.target.checked) autoStopTargetMsRef.current = null;
                    }}
                    className="accent-white"
                  />
                  <span>Auto-Stop câu</span>
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setLoopSentence((prev) => {
                      const next = !prev;
                      if (next && activeLineIdx >= 0) {
                        setLoopLineIdx(activeLineIdx);
                      } else if (!next) {
                        setLoopLineIdx(null);
                      }
                      return next;
                    });
                  }}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-bold transition ${
                    loopSentence
                      ? 'border-amber-300 bg-amber-400 text-slate-950'
                      : 'border-white/20 bg-white/10 text-white hover:bg-white/20'
                  }`}
                  title="Lặp lại đúng câu đang chọn"
                >
                  <Repeat className="h-3 w-3" />
                  <span>{loopSentence ? 'Đang lặp câu' : 'Lặp câu'}</span>
                </button>
                {(onPrevTrack || onNextTrack || onToggleShuffle || onToggleRepeatMode) && (
                  <div className="flex items-center gap-1">
                    {onPrevTrack && (
                      <button
                        type="button"
                        disabled={!hasPrevTrack}
                        onClick={onPrevTrack}
                        className="rounded-lg border border-white/20 bg-white/10 px-2 py-1 text-[11px] font-bold text-white disabled:opacity-40"
                        title="Bài trước"
                      >
                        ⏮ Bài trước
                      </button>
                    )}
                    {onNextTrack && (
                      <button
                        type="button"
                        disabled={!hasNextTrack}
                        onClick={onNextTrack}
                        className="rounded-lg border border-white/20 bg-white/10 px-2 py-1 text-[11px] font-bold text-white disabled:opacity-40"
                        title="Bài kế"
                      >
                        Bài kế ⏭
                      </button>
                    )}
                    {onToggleShuffle && (
                      <button
                        type="button"
                        onClick={onToggleShuffle}
                        className={`rounded-lg border px-2 py-1 text-[11px] font-bold ${
                          shuffleEnabled ? 'border-sky-300 bg-sky-400 text-slate-950' : 'border-white/20 bg-white/10 text-white'
                        }`}
                      >
                        🔀
                      </button>
                    )}
                    {onToggleRepeatMode && (
                      <button
                        type="button"
                        onClick={onToggleRepeatMode}
                        className={`rounded-lg border px-2 py-1 text-[11px] font-bold ${
                          repeatMode !== 'off' ? 'border-emerald-300 bg-emerald-400 text-slate-950' : 'border-white/20 bg-white/10 text-white'
                        }`}
                      >
                        🔁 {repeatMode}
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* RIGHT (~60% / 7 cols): Borderless Apple Music Lyrics + 6 Liquid Modes */}
          <div className="flex flex-col space-y-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/15 pb-3">
              <div className="flex flex-wrap gap-1 rounded-2xl border border-white/15 bg-black/25 p-1 backdrop-blur-xl">
                {[
                  { id: 'karaoke' as const, label: '🎤 Karaoke' },
                  { id: 'gapfill' as const, label: '✍️ Điền từ' },
                  { id: 'dictation' as const, label: '⌨️ Chép chính tả' },
                  { id: 'shadow' as const, label: '🎙️ Phát âm' },
                  { id: 'singalong' as const, label: '🎵 Hát theo' },
                  { id: 'calibrate' as const, label: '🎛️ Hiệu chỉnh' },
                ].map((t) => {
                  const selected = modeTab === t.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setModeTab(t.id)}
                      className={`relative rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                        selected ? 'text-slate-950' : 'text-white/80 hover:bg-white/10 hover:text-white'
                      }`}
                    >
                      {selected &&
                        (reducedMotion ? (
                          <span aria-hidden="true" className="absolute inset-0 rounded-xl bg-white shadow-sm" />
                        ) : (
                          <motion.span
                            layoutId={`music-mode-liquid-pill-${stopperId}`}
                            aria-hidden="true"
                            transition={ZOPA_MOTION_TOKENS.spring.tab}
                            className="absolute inset-0 rounded-xl bg-white shadow-sm"
                          />
                        ))}
                      <span className="relative z-10">{t.label}</span>
                    </button>
                  );
                })}
              </div>

              {(modeTab === 'karaoke' || modeTab === 'singalong') && (
                <button
                  type="button"
                  onClick={() => setShowTranslations((p) => !p)}
                  className="rounded-lg border border-white/20 bg-white/10 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-white/20"
                >
                  {showTranslations ? 'Ẩn dịch tiếng Việt' : 'Hiện dịch tiếng Việt'}
                </button>
              )}

              {modeTab === 'gapfill' && !isLearningDataReady && (
              <div className="rounded-2xl border border-amber-300/40 bg-amber-500/15 p-5 text-sm text-amber-100">
                <p className="font-bold">Chế độ Điền từ tạm tắt cho bản ghi này</p>
                <p className="mt-1 text-xs text-white/80">
                  {effectiveTimingStatus === 'WRONG_RECORDING'
                    ? 'Lời hiện tại không khớp với bản ghi video/audio. Hệ thống từ chối tạo bài tập từ dữ liệu sai bản thu.'
                    : 'Chưa có phụ đề/lời hát chuẩn cho video này. Bạn vẫn có thể xem video hoặc dùng tab Hiệu chỉnh để gắn phụ đề hợp lệ.'}
                </p>
              </div>
            )}

            {modeTab === 'gapfill' && isLearningDataReady && (
                <button
                  type="button"
                  onClick={() => setGapChecked(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-600"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Chấm điểm Điền từ</span>
                </button>
              )}
            </div>

            {modeTab === 'karaoke' && (
              <div className="zopa-scrollbar max-h-[560px] overflow-y-auto pr-1">
                {renderAppleLyricStage(false)}
              </div>
            )}

            {modeTab === 'singalong' && (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-300/35 bg-amber-400/15 px-4 py-3 text-xs text-white backdrop-blur-md">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="font-extrabold uppercase tracking-wider text-amber-200">
                      Hát theo nhịp (Sing-Along Stage)
                    </div>
                    <p className="text-sm font-bold text-white">
                      {activeLineIdx >= 0 && activeLines[activeLineIdx]
                        ? activeLines[activeLineIdx].en
                        : activeLines[0]?.en || 'Nhấn Play để hát theo từng câu nhạc'}
                    </p>
                    {showTranslations && activeLineIdx >= 0 && activeLines[activeLineIdx]?.vi && (
                      <p className="text-xs italic text-sky-200">{activeLines[activeLineIdx].vi}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      const target = activeLineIdx >= 0 ? activeLines[activeLineIdx] : activeLines[0];
                      if (target) handleStartShadow(Math.max(0, activeLineIdx), target.en);
                    }}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3.5 py-2 font-bold ${
                      shadowIdx !== null ? 'bg-rose-600 text-white' : 'bg-white text-slate-950'
                    }`}
                  >
                    <Mic className="h-3.5 w-3.5" />
                    <span>{shadowIdx !== null ? 'Dừng thu giọng' : 'Hát & So khớp'}</span>
                  </button>
                </div>
                <div className="zopa-scrollbar max-h-[470px] overflow-y-auto pr-1">
                  {renderAppleLyricStage(false)}
                </div>
              </div>
            )}

            {modeTab === 'gapfill' && !isLearningDataReady && (
              <div className="rounded-2xl border border-amber-300/40 bg-amber-500/15 p-5 text-sm text-amber-100">
                <p className="font-bold">Chế độ Điền từ tạm tắt cho bản ghi này</p>
                <p className="mt-1 text-xs text-white/80">
                  {effectiveTimingStatus === 'WRONG_RECORDING'
                    ? 'Lời hiện tại không khớp với bản ghi video/audio. Hệ thống từ chối tạo bài tập từ dữ liệu sai bản thu.'
                    : 'Chưa có phụ đề/lời hát chuẩn cho video này. Bạn vẫn có thể xem video hoặc dùng tab Hiệu chỉnh để gắn phụ đề hợp lệ.'}
                </p>
              </div>
            )}

            {modeTab === 'gapfill' && isLearningDataReady && (
              <div className="zopa-scrollbar max-h-[560px] space-y-2.5 overflow-y-auto pr-1">
                {activeLines.map((ln, idx) => {
                  const target = extractGapWord(ln);
                  const userVal = gapInputs[idx] || '';
                  const isOk = gapChecked && userVal.trim().toLowerCase() === target.toLowerCase();
                  const parts = ln.en.split(new RegExp(`\\b(${target})\\b`, 'i'));
                  return (
                    <div
                      key={idx}
                      className="rounded-2xl border border-white/15 bg-white/95 p-3.5 text-sm text-slate-900 shadow-sm dark:bg-slate-900/95 dark:text-white"
                    >
                      <div className="mb-1 flex items-center justify-between font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        <span>
                          Câu {idx + 1} · {formatMmSs((ln.start_ms + effectiveOffsetMs) / 1000)}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            seekMediaMs(
                              Math.max(0, ln.start_ms + effectiveOffsetMs - (practiceAutoStop ? prerollMs : 0)),
                              true,
                              practiceAutoStop ? ln.end_ms + effectiveOffsetMs + postrollMs : null
                            )
                          }
                          className="font-bold text-indigo-600 hover:underline dark:text-indigo-400"
                        >
                          ▶ Nghe câu này
                        </button>
                      </div>
                      <div className="leading-relaxed">
                        {parts.map((part, pi) =>
                          part.toLowerCase() === target.toLowerCase() ? (
                            <input
                              key={pi}
                              type="text"
                              value={userVal}
                              onChange={(e) => setGapInputs((prev) => ({ ...prev, [idx]: e.target.value }))}
                              placeholder={`(${target.length} ký tự)`}
                              className={`mx-1 inline-block w-28 rounded-lg border px-2 py-0.5 font-mono text-xs focus:outline-none ${
                                gapChecked
                                  ? isOk
                                    ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                                    : 'border-rose-500 bg-rose-50 text-rose-800'
                                  : 'border-indigo-300 bg-white dark:border-slate-600 dark:bg-slate-800'
                              }`}
                            />
                          ) : (
                            <span key={pi}>{part}</span>
                          )
                        )}
                      </div>
                      {gapChecked && !isOk && (
                        <div className="mt-1 text-xs font-bold text-emerald-600">Đáp án: {target}</div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {modeTab === 'dictation' && (
              <div className="space-y-3 rounded-2xl border border-white/15 bg-white/95 p-4 text-slate-900 dark:bg-slate-900/95 dark:text-white">
                {!isLearningDataReady ? (
                  <p className="py-8 text-center text-xs text-slate-500">
                    {effectiveTimingStatus === 'WRONG_RECORDING'
                      ? 'Bản ghi hiện tại đang lệch transcript — chế độ Chép chính tả đã khóa để tránh nghe sai lời.'
                      : 'Chưa có lời thoại chuẩn gắn mốc để mở bài Chép chính tả.'}
                  </p>
                ) : (
                  (() => {
                    const safeIdx = Math.min(dictLineIdx, activeLines.length - 1);
                    const ln = activeLines[safeIdx];
                    const words = ln.en.trim().split(/\s+/).filter(Boolean);
                    return (
                      <>
                        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                          <div className="flex items-center gap-2 text-xs font-extrabold">
                            <PenLine className="h-4 w-4 text-indigo-600" />
                            <span>
                              Câu {safeIdx + 1}/{activeLines.length} · {formatMmSs((ln.start_ms + effectiveOffsetMs) / 1000)}
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={safeIdx === 0}
                              onClick={() => {
                                setDictLineIdx((i) => Math.max(0, i - 1));
                                setDictInput('');
                                setDictDiff(null);
                                setDictRevealAnswer(false);
                              }}
                              className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-bold disabled:opacity-40 dark:border-slate-700"
                            >
                              ← Trước
                            </button>
                            <button
                              type="button"
                              disabled={safeIdx >= activeLines.length - 1}
                              onClick={() => {
                                setDictLineIdx((i) => Math.min(activeLines.length - 1, i + 1));
                                setDictInput('');
                                setDictDiff(null);
                                setDictRevealAnswer(false);
                              }}
                              className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-bold disabled:opacity-40 dark:border-slate-700"
                            >
                              Sau →
                            </button>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                seekMediaMs(
                                  Math.max(0, ln.start_ms + effectiveOffsetMs - prerollMs),
                                  true,
                                  ln.end_ms + effectiveOffsetMs + postrollMs
                                )
                              }
                              className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 font-bold text-white hover:bg-indigo-700"
                            >
                              <Play className="h-3.5 w-3.5" />
                              <span>Nghe đoạn nhạc</span>
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void zopaAudio.playTts(ln.en, 'US', 0.75, {
                                  mediaTitle: ln.en,
                                  mediaKind: 'pronunciation',
                                })
                              }
                              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                            >
                              <Volume2 className="h-3.5 w-3.5 text-indigo-500" />
                              <span>Đọc chậm 0.75x</span>
                            </button>
                          </div>

                          <button
                            type="button"
                            onClick={() => setDictRevealAnswer((v) => !v)}
                            className="inline-flex items-center gap-1 rounded-lg border border-cyan-300 bg-cyan-50 px-2.5 py-1 font-bold text-cyan-800 dark:border-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-300"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>{dictRevealAnswer ? 'Ẩn lời' : 'Hiện đáp án'}</span>
                          </button>
                        </div>

                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs dark:border-slate-700 dark:bg-slate-800/70">
                          {dictRevealAnswer
                            ? ln.en
                            : words.map((w) => w.replace(/[A-Za-z0-9]/g, '_')).join(' ')}
                        </div>

                        <textarea
                          rows={2}
                          value={dictInput}
                          onChange={(e) => setDictInput(e.target.value)}
                          placeholder="Nghe câu hát và gõ lại chính xác bằng tiếng Anh..."
                          className="w-full rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                        />

                        <div className="flex items-center justify-between">
                          <span className="font-mono text-xs text-slate-500">
                            Đã luyện: {Object.keys(dictScores).length}/{activeLines.length} câu
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              const res = scoreLyricLcs(ln.en, dictInput);
                              setDictDiff(res);
                              setDictScores((prev) => ({ ...prev, [safeIdx]: res.pct }));
                              if (res.pct >= 80) {
                                zopaBus.emitEvent('answer_correct', { source: 'music_dictation' });
                                void apiPost('/api/companion/event', {
                                  event_type: 'answer_correct',
                                  meta: { source: 'music_dictation', score: res.pct },
                                }).catch(() => {});
                              }
                            }}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>Chấm điểm Chép chính tả</span>
                          </button>
                        </div>

                        {dictDiff && (
                          <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                            <div className="flex items-center justify-between font-bold">
                              <span>Kết quả khớp từng từ:</span>
                              <span className={dictDiff.pct >= 80 ? 'text-emerald-600' : 'text-amber-600'}>
                                {dictDiff.pct}% ({dictDiff.matched}/{dictDiff.total})
                              </span>
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {dictDiff.tokens.map((tk, ti) => (
                                <span
                                  key={ti}
                                  className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-semibold ${
                                    tk.ok
                                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                                      : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                                  }`}
                                >
                                  {tk.ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                                  {tk.word}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </>
                    );
                  })()
                )}
              </div>
            )}

            {modeTab === 'shadow' && (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-white/15 bg-white/15 px-4 py-2.5 text-xs text-white backdrop-blur-md">
                  <span className="font-semibold">
                    Luyện phát âm từng câu hát — nghe giọng mẫu UK/US và đọc theo micro để chấm độ chuẩn.
                  </span>
                  <div className="inline-flex rounded-lg bg-black/30 p-0.5 font-mono text-[11px] font-bold">
                    {(['UK', 'US'] as const).map((acc) => (
                      <button
                        key={acc}
                        type="button"
                        onClick={() => setPronAccent(acc)}
                        className={`rounded-md px-2.5 py-0.5 ${
                          pronAccent === acc ? 'bg-white text-slate-950' : 'text-white/80'
                        }`}
                      >
                        {acc}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="zopa-scrollbar max-h-[510px] space-y-2.5 overflow-y-auto pr-1">
                  {activeLines.map((ln, idx) => {
                    const spoken = shadowSpoken[idx];
                    const pronEval = spoken ? scoreLyricLcs(ln.en, spoken) : null;
                    return (
                      <div
                        key={idx}
                        className="flex flex-col justify-between gap-2 rounded-2xl border border-white/15 bg-white/95 p-3.5 text-slate-900 sm:flex-row sm:items-center dark:bg-slate-900/95 dark:text-white"
                      >
                        <div className="space-y-1">
                          <p className="text-sm font-semibold">{ln.en}</p>
                          {spoken && pronEval && (
                            <p className="font-mono text-xs text-emerald-600 dark:text-emerald-400">
                              Bạn đã đọc ({pronEval.pct}%): “{spoken}”
                            </p>
                          )}
                        </div>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() =>
                              void zopaAudio.playTts(ln.en, pronAccent, 0.85, {
                                mediaTitle: ln.en,
                                mediaKind: 'pronunciation',
                              })
                            }
                            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            <Volume2 className="inline h-3.5 w-3.5 mr-1" />
                            Mẫu {pronAccent}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleStartShadow(idx, ln.en)}
                            className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold text-white ${
                              shadowIdx === idx ? 'bg-rose-600' : 'bg-indigo-600 hover:bg-indigo-700'
                            }`}
                          >
                            <Mic className="h-3.5 w-3.5" />
                            <span>{shadowIdx === idx ? 'Dừng' : 'Phát âm'}</span>
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {modeTab === 'calibrate' && (
              <div className="space-y-3 rounded-2xl border border-white/15 bg-white/95 p-4 text-slate-900 dark:bg-slate-900/95 dark:text-white">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                  <div className="flex items-center gap-2 text-xs font-extrabold text-indigo-700 dark:text-indigo-300">
                    <SlidersHorizontal className="h-4 w-4" />
                    <span>Calibration Editor (Undo/Redo &amp; Audition Before/After)</span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      onClick={handleUndo}
                      disabled={undoStack.length === 0}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-bold text-slate-700 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      <Undo2 className="h-3.5 w-3.5" />
                      <span>Undo ({undoStack.length})</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleRedo}
                      disabled={redoStack.length === 0}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-bold text-slate-700 hover:border-indigo-400 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      <Redo2 className="h-3.5 w-3.5" />
                      <span>Redo ({redoStack.length})</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleSaveTiming()}
                      disabled={savingTiming}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      {savingTiming ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                      <span>Lưu Timing</span>
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-indigo-50/80 px-3 py-2 text-xs dark:bg-indigo-950/40">
                  <span className="font-bold text-indigo-800 dark:text-indigo-200">
                    Nghe thử đối chiếu trước khi lưu:
                  </span>
                  <div className="inline-flex rounded-lg border border-indigo-200 bg-white p-0.5 dark:border-indigo-800 dark:bg-slate-900">
                    <button
                      type="button"
                      onClick={() => setAuditionMode('baseline')}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-bold transition ${
                        auditionMode === 'baseline'
                          ? 'bg-amber-500 text-white'
                          : 'text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      Before (Bản đã lưu)
                    </button>
                    <button
                      type="button"
                      onClick={() => setAuditionMode('draft')}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-bold transition ${
                        auditionMode === 'draft'
                          ? 'bg-indigo-600 text-white'
                          : 'text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      After (Bản đang chỉnh)
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-mono font-bold text-slate-700 dark:text-slate-200">
                    Offset: {draftOffsetMs >= 0 ? `+${draftOffsetMs}` : draftOffsetMs} ms
                  </span>
                  {[-500, -100, 100, 500].map((delta) => (
                    <button
                      key={delta}
                      type="button"
                      onClick={() => adjustDraftOffset(draftOffsetMs + delta)}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] font-bold hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800"
                    >
                      {delta > 0 ? `+${delta}ms` : `${delta}ms`}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => adjustDraftOffset(0)}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-bold text-slate-500 hover:text-rose-600 dark:border-slate-700 dark:bg-slate-800"
                  >
                    <RotateCcw className="inline h-3 w-3 mr-0.5" />
                    0ms
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs">
                  <label className="space-y-1">
                    <span className="block text-[10px] font-bold uppercase text-slate-500">Preroll (ms)</span>
                    <input
                      type="number"
                      min={0}
                      max={2000}
                      step={50}
                      value={prerollMs}
                      onChange={(e) => setPrerollMs(Math.max(0, Number(e.target.value) || 0))}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono dark:border-slate-700 dark:bg-slate-800"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="block text-[10px] font-bold uppercase text-slate-500">Postroll (ms)</span>
                    <input
                      type="number"
                      min={0}
                      max={2000}
                      step={50}
                      value={postrollMs}
                      onChange={(e) => setPostrollMs(Math.max(0, Number(e.target.value) || 0))}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono dark:border-slate-700 dark:bg-slate-800"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="block text-[10px] font-bold uppercase text-slate-500">Edition</span>
                    <input
                      type="text"
                      value={draftEdition}
                      onChange={(e) => setDraftEdition(e.target.value)}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono dark:border-slate-700 dark:bg-slate-800"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="block text-[10px] font-bold uppercase text-slate-500">Review State</span>
                    <select
                      value={draftReviewState}
                      onChange={(e) => setDraftReviewState(e.target.value)}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono dark:border-slate-700 dark:bg-slate-800"
                    >
                      <option value="user_calibrated">user_calibrated</option>
                      <option value="verified_reference">verified_reference</option>
                      <option value="auto_normalized_needs_review">auto_normalized_needs_review</option>
                    </select>
                  </label>
                </div>

                <div className="zopa-scrollbar max-h-[360px] space-y-2 overflow-y-auto pr-1">
                  {draftLines.map((ln, idx) => {
                    const baseLn = savedBaseline?.lines?.[idx];
                    return (
                      <div
                        key={idx}
                        className={`rounded-xl border p-3 text-xs space-y-2 ${
                          idx === activeLineIdx
                            ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                            : 'border-slate-200/80 bg-slate-50/60 dark:border-slate-800 dark:bg-slate-800/40'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-mono font-bold text-slate-500">#{idx + 1}</span>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <label className="inline-flex items-center gap-1 font-mono">
                              <span className="text-slate-400">Start:</span>
                              <input
                                type="number"
                                step={100}
                                value={ln.start_ms}
                                onChange={(e) => updateDraftLine(idx, { start_ms: Number(e.target.value) || 0 })}
                                className="w-20 rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono dark:border-slate-700 dark:bg-slate-900"
                              />
                            </label>
                            <label className="inline-flex items-center gap-1 font-mono">
                              <span className="text-slate-400">End:</span>
                              <input
                                type="number"
                                step={100}
                                value={ln.end_ms}
                                onChange={(e) => updateDraftLine(idx, { end_ms: Number(e.target.value) || 0 })}
                                className="w-20 rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono dark:border-slate-700 dark:bg-slate-900"
                              />
                            </label>
                            <button
                              type="button"
                              onClick={() =>
                                updateDraftLine(idx, { start_ms: Math.max(0, currentTimeMs - draftOffsetMs) })
                              }
                              className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[10px] font-bold hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900"
                            >
                              Set Start
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                updateDraftLine(idx, {
                                  end_ms: Math.max(ln.start_ms + 400, currentTimeMs - draftOffsetMs),
                                })
                              }
                              className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[10px] font-bold hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900"
                            >
                              Set End
                            </button>
                            {baseLn && savedBaseline && (
                              <button
                                type="button"
                                onClick={() => {
                                  setAuditionMode('baseline');
                                  handleAuditionLine(baseLn, savedBaseline.offsetMs, true);
                                }}
                                className="rounded border border-amber-300 bg-amber-50 px-2 py-0.5 font-bold text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                              >
                                Before
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => {
                                setAuditionMode('draft');
                                handleAuditionLine(ln, draftOffsetMs, true);
                              }}
                              className="rounded bg-indigo-600 px-2 py-0.5 font-bold text-white hover:bg-indigo-700"
                            >
                              ▶ After
                            </button>
                            <button
                              type="button"
                              onClick={() => handleSplitDraftLine(idx)}
                              className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:text-indigo-600 dark:border-slate-700 dark:bg-slate-900"
                              title="Tách đôi dòng (Split Line)"
                            >
                              <Scissors className="h-3 w-3" />
                            </button>
                            {idx < draftLines.length - 1 && (
                              <button
                                type="button"
                                onClick={() => handleMergeNextLine(idx)}
                                className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:text-indigo-600 dark:border-slate-700 dark:bg-slate-900"
                                title="Gộp với dòng kế tiếp (Merge Next)"
                              >
                                <GitMerge className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        </div>
                        <input
                          type="text"
                          value={ln.en}
                          onChange={(e) => updateDraftLine(idx, { en: e.target.value })}
                          className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
                        />
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Fullscreen Immersive Apple Music Stage Modal */}
      {immersiveOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Apple Music Lyrics — ${activeTrack.title}`}
          className="fixed inset-0 z-50 flex flex-col overflow-hidden text-white"
          style={{
            background: `radial-gradient(circle at 20% 28%, ${palette.a} 0%, transparent 55%), radial-gradient(circle at 80% 72%, ${palette.b} 0%, transparent 60%), ${palette.c}`,
          }}
        >
          {artworkUrl && (
            <img
              src={artworkUrl}
              alt=""
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 h-full w-full scale-125 object-cover opacity-25 blur-3xl"
            />
          )}
          <div className="pointer-events-none absolute inset-0 bg-black/35" />

          <div className="relative z-10 flex items-center justify-between px-5 py-4">
            <button
              type="button"
              onClick={() => setImmersiveOpen(false)}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-white/15 text-white hover:bg-white/25 backdrop-blur-md"
              aria-label="Thoát toàn màn hình (Esc)"
            >
              <X className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setShowTranslations((p) => !p)}
                className="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-bold text-white hover:bg-white/20 backdrop-blur-md"
              >
                {showTranslations ? 'Ẩn dịch tiếng Việt' : 'Hiện dịch tiếng Việt'}
              </button>
              <button
                type="button"
                onClick={() => setImmersiveOpen(false)}
                className="inline-flex items-center gap-1 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-bold text-white hover:bg-white/20 backdrop-blur-md"
              >
                <Minimize2 className="h-3.5 w-3.5" />
                <span>Thu gọn</span>
              </button>
            </div>
          </div>

          <div className="relative z-10 mx-auto grid w-full max-w-6xl flex-1 grid-cols-1 items-center gap-8 overflow-hidden px-6 pb-8 lg:grid-cols-12">
            <div className="mx-auto w-full max-w-sm space-y-5 lg:col-span-5">
              <div className="aspect-square w-full overflow-hidden rounded-2xl border border-white/15 bg-slate-950 shadow-2xl">
                {artworkUrl ? (
                  <img src={artworkUrl} alt={activeTrack.title} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full w-full items-center justify-center text-4xl">🎵</div>
                )}
              </div>
              <div>
                <h2 className="truncate text-xl font-extrabold text-white">{activeTrack.title}</h2>
                <p className="truncate text-sm text-white/75">
                  {activeTrack.artist} — {activeTrack.genre}
                </p>
              </div>
              {renderAppleTransport(true)}
            </div>

            <div className="zopa-scrollbar h-full max-h-[75vh] overflow-y-auto lg:col-span-7">
              {renderAppleLyricStage(true)}
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default SharedMusicVideoStudio;
