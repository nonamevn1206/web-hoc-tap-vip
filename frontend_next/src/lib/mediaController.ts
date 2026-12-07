/**
 * Zopalish V24.9.1 Unified MediaController & Real-Clock Timeline Engine.
 *
 * Single source-of-truth playback state machine, binary-search cue resolver
 * (start_ms <= effMs < end_ms), real-clock adapters (YouTube IFrame,
 * HTMLMediaElement, WebAudio, TTS), single-active-engine audio focus lock,
 * honest sync badge classifier, and seek/drift telemetry.
 */

export type MediaAdapterKind = 'youtube' | 'vinyl' | 'html_media' | 'webaudio' | 'neural' | 'tts';
export type MediaTimingStatus = 'VERIFIED_SYNCED' | 'PARTIAL' | 'UNTIMED' | 'WRONG_RECORDING' | 'MISSING_TRANSCRIPT';

export type MediaPlaybackState =
  | 'IDLE'
  | 'LOADING'
  | 'READY'
  | 'PLAYING'
  | 'PAUSED'
  | 'BUFFERING'
  | 'SEEKING'
  | 'ENDED'
  | 'ERROR';

export type MediaSyncBadgeState =
  | 'CONNECTING'
  | 'NO_TRANSCRIPT'
  | 'RECORDING_MISMATCH'
  | 'UNALIGNED_TEXT'
  | 'SYNCED_LIVE'
  | 'PARTIAL_LIVE'
  | 'PAUSED_SYNCED'
  | 'ERROR';

export interface SeekTelemetryEntry {
  seq: number;
  adapter: MediaAdapterKind;
  targetMs: number;
  actualMs: number;
  errMs: number;
  expectedLineIdx: number;
  actualLineIdx: number;
  ts: number;
}

export interface MediaTelemetrySnapshot {
  trackId: number | string | null;
  mediaId?: number | string | null;
  trackSlug: string;
  videoId?: string;
  recordingVersion?: string;
  adapter: MediaAdapterKind;
  timingStatus: MediaTimingStatus;
  syncBadgeState?: MediaSyncBadgeState;
  coverageRatio: number;
  playbackState: 'idle' | 'loading' | 'ready' | 'playing' | 'paused' | 'buffering' | 'seeking' | 'ended' | 'error';
  stateMachine?: MediaPlaybackState;
  playbackRate?: number;
  currentTimeMs: number;
  durationMs: number;
  effectiveOffsetMs: number;
  activeLineIdx: number;
  activeSentenceIndex?: number;
  activeWordIndex?: number;
  sentenceStartMs?: number | null;
  sentenceEndMs?: number | null;
  lineCount: number;
  seekSeq: number;
  seekHistory: SeekTelemetryEntry[];
  p50ErrMs: number;
  p95ErrMs: number;
  maxErrMs: number;
}

declare global {
  interface Window {
    __ZOPA_MEDIA_TELEMETRY__?: MediaTelemetrySnapshot;
    __ZOPA_MEDIA_ACTIONS__?: {
      seekMs: (ms: number, autoPlay?: boolean) => void;
      togglePlayPause: () => void;
      stop: () => void;
      getState: () => MediaTelemetrySnapshot;
    };
  }
}

export interface TimedLineBase {
  start_ms: number;
  end_ms: number;
}

export interface TimedWordSlot {
  word: string;
  start_ms: number;
  end_ms: number;
}

interface SortedLineRef {
  idx: number;
  start_ms: number;
  end_ms: number;
}

function getSortedValidRefs(lines: ReadonlyArray<TimedLineBase>): SortedLineRef[] {
  const valid: SortedLineRef[] = [];
  let alreadySorted = true;
  let prevStart = -1;
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i];
    if (!ln || !Number.isFinite(ln.start_ms) || !Number.isFinite(ln.end_ms) || ln.end_ms <= ln.start_ms) {
      continue;
    }
    const startMs = Math.max(0, ln.start_ms);
    const endMs = Math.max(startMs + 1, ln.end_ms);
    if (startMs < prevStart) {
      alreadySorted = false;
    }
    prevStart = startMs;
    valid.push({ idx: i, start_ms: startMs, end_ms: endMs });
  }
  if (!alreadySorted) {
    valid.sort((a, b) => a.start_ms - b.start_ms || a.end_ms - b.end_ms || a.idx - b.idx);
  }
  return valid;
}

/**
 * Resolve active lyric/subtitle line index strictly from calibrated playback clock
 * using O(log N) binary search:
 *   start_ms <= (currentTimeMs - effectiveOffsetMs) < end_ms
 *
 * Never highlights sentence 0 prematurely during IDLE at 00:00 or during intro/gaps.
 */
export function findActiveLyricIndex(
  lines: ReadonlyArray<TimedLineBase>,
  currentTimeMs: number,
  effectiveOffsetMs: number,
  playbackState?: MediaPlaybackState
): number {
  if (!lines.length || !Number.isFinite(currentTimeMs)) return -1;
  if (playbackState === 'IDLE' && currentTimeMs <= 0) {
    return -1;
  }

  const effMs = currentTimeMs - (Number.isFinite(effectiveOffsetMs) ? effectiveOffsetMs : 0);
  const refs = getSortedValidRefs(lines);
  if (!refs.length) return -1;

  if (effMs < refs[0].start_ms) {
    return -1;
  }

  // Binary search for the last cue whose start_ms <= effMs
  let lo = 0;
  let hi = refs.length - 1;
  let candidate = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >>> 1;
    if (refs[mid].start_ms <= effMs) {
      candidate = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  if (candidate < 0) return -1;

  // Check exact hit at candidate (or overlapping earlier cue in rare overlaps)
  const hit = refs[candidate];
  if (effMs >= hit.start_ms && effMs < hit.end_ms) {
    return hit.idx;
  }
  for (let back = candidate - 1; back >= 0 && back >= candidate - 3; back--) {
    const prev = refs[back];
    if (effMs >= prev.start_ms && effMs < prev.end_ms) {
      return prev.idx;
    }
  }
  return -1;
}

/**
 * Binary search active word slot ONLY when explicit verified word timings exist.
 * Never fabricates synthetic word timestamps.
 */
export function findActiveWordIndex(
  words: ReadonlyArray<TimedWordSlot> | undefined,
  currentTimeMs: number,
  effectiveOffsetMs: number,
  hasWordTiming = false
): number {
  if (!hasWordTiming || !words || !words.length || !Number.isFinite(currentTimeMs)) return -1;
  const effMs = currentTimeMs - (Number.isFinite(effectiveOffsetMs) ? effectiveOffsetMs : 0);
  let lo = 0;
  let hi = words.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >>> 1;
    const w = words[mid];
    if (!Number.isFinite(w.start_ms) || !Number.isFinite(w.end_ms) || w.end_ms <= w.start_ms) {
      return -1;
    }
    if (effMs < w.start_ms) {
      hi = mid - 1;
    } else if (effMs >= w.end_ms) {
      lo = mid + 1;
    } else {
      return mid;
    }
  }
  return -1;
}

export function computeTranscriptCoverageRatio(
  lines: ReadonlyArray<TimedLineBase>,
  durationMs: number,
  explicitRatio?: number
): number {
  if (typeof explicitRatio === 'number' && Number.isFinite(explicitRatio) && explicitRatio > 0) {
    return Math.max(0, Math.min(1, explicitRatio));
  }
  if (!lines.length || durationMs <= 0) return 0;
  const refs = getSortedValidRefs(lines);
  if (!refs.length) return 0;
  let coveredMs = 0;
  let curStart = refs[0].start_ms;
  let curEnd = refs[0].end_ms;
  for (let i = 1; i < refs.length; i++) {
    const r = refs[i];
    if (r.start_ms <= curEnd) {
      curEnd = Math.max(curEnd, r.end_ms);
    } else {
      coveredMs += Math.max(0, curEnd - curStart);
      curStart = r.start_ms;
      curEnd = r.end_ms;
    }
  }
  coveredMs += Math.max(0, curEnd - curStart);
  return Math.max(0, Math.min(1, coveredMs / Math.max(1000, durationMs)));
}

export function resolveMediaSyncBadge(opts: {
  lineCount: number;
  timingStatus: MediaTimingStatus;
  reviewState?: string;
  playbackState: MediaPlaybackState;
  coverageRatio: number;
}): { state: MediaSyncBadgeState; label: string } {
  const { lineCount, timingStatus, reviewState, playbackState, coverageRatio } = opts;
  if (playbackState === 'ERROR') {
    return { state: 'ERROR', label: 'Lỗi trình phát media' };
  }
  if (timingStatus === 'WRONG_RECORDING' || reviewState === 'wrong_recording_mismatch') {
    return { state: 'RECORDING_MISMATCH', label: 'Lệch bản thu — chưa khớp video' };
  }
  if (lineCount === 0 || timingStatus === 'MISSING_TRANSCRIPT') {
    return { state: 'NO_TRANSCRIPT', label: 'Chưa có lời thoại' };
  }
  if (timingStatus === 'UNTIMED') {
    return { state: 'UNALIGNED_TEXT', label: 'Chỉ có văn bản (chưa gắn mốc)' };
  }
  if (playbackState === 'LOADING') {
    return { state: 'CONNECTING', label: 'Đang kết nối trình phát...' };
  }
  const pct = Math.max(1, Math.min(100, Math.round(coverageRatio * 100)));
  if (timingStatus === 'VERIFIED_SYNCED') {
    if (playbackState === 'PAUSED') {
      return { state: 'PAUSED_SYNCED', label: `✓ Đã đồng bộ · Tạm dừng (${pct}%)` };
    }
    return { state: 'SYNCED_LIVE', label: `✓ Đồng bộ chuẩn (${pct}%)` };
  }
  return { state: 'PARTIAL_LIVE', label: `◎ Đồng bộ một phần (${pct}%)` };
}

export function toLegacyPlaybackState(
  sm: MediaPlaybackState
): MediaTelemetrySnapshot['playbackState'] {
  switch (sm) {
    case 'LOADING':
      return 'loading';
    case 'READY':
      return 'ready';
    case 'PLAYING':
      return 'playing';
    case 'PAUSED':
      return 'paused';
    case 'BUFFERING':
      return 'buffering';
    case 'SEEKING':
      return 'seeking';
    case 'ENDED':
      return 'ended';
    case 'ERROR':
      return 'error';
    default:
      return 'idle';
  }
}

export interface SeekGuardState {
  seekSeq: number;
  pendingSeekTargetMs: number | null;
  pendingSeekStartedAt: number;
  lastStableTimeMs: number;
  lastRawMs: number;
  lastRawWallMs: number;
  isBuffering: boolean;
  isSeeking: boolean;
  autoStopTargetMs: number | null;
  lastAbSeekWallMs: number;
}

export function createSeekGuardState(): SeekGuardState {
  const now = typeof performance !== 'undefined' ? performance.now() : Date.now();
  return {
    seekSeq: 0,
    pendingSeekTargetMs: null,
    pendingSeekStartedAt: 0,
    lastStableTimeMs: 0,
    lastRawMs: 0,
    lastRawWallMs: now,
    isBuffering: false,
    isSeeking: false,
    autoStopTargetMs: null,
    lastAbSeekWallMs: 0,
  };
}

/**
 * Filter raw adapter clock values during an active seek or buffering/paused hold.
 * Strictly freezes on PAUSED/BUFFERING/IDLE; allows bounded <=250ms sub-frame
 * interpolation ONLY while actively PLAYING and continuously corrects against
 * the real player clock.
 */
export function resolveClockWithSeekHold(
  guard: SeekGuardState,
  rawAdapterMs: number,
  adapter: MediaAdapterKind,
  isPlaying = false,
  playbackRate = 1
): number {
  const wallNow = typeof performance !== 'undefined' ? performance.now() : Date.now();
  if ((guard.isBuffering || !isPlaying) && guard.pendingSeekTargetMs === null) {
    // Allow explicit external seek or player clock update when paused (e.g. YouTube scrub bar while paused)
    if (Math.abs(rawAdapterMs - guard.lastRawMs) > 120 && !guard.isBuffering) {
      guard.lastRawMs = rawAdapterMs;
      guard.lastRawWallMs = wallNow;
      guard.lastStableTimeMs = rawAdapterMs;
      return rawAdapterMs;
    }
    guard.lastRawWallMs = wallNow;
    return guard.lastStableTimeMs;
  }

  if (guard.pendingSeekTargetMs !== null) {
    const elapsed = Date.now() - guard.pendingSeekStartedAt;
    const settleTol = adapter === 'youtube' ? 950 : 300;
    const delta = Math.abs(rawAdapterMs - guard.pendingSeekTargetMs);
    const maxHoldMs = adapter === 'youtube' ? 1400 : 250;
    if (delta <= settleTol || elapsed >= maxHoldMs) {
      guard.pendingSeekTargetMs = null;
      guard.isSeeking = false;
      guard.lastRawMs = rawAdapterMs;
      guard.lastRawWallMs = wallNow;
      guard.lastStableTimeMs = rawAdapterMs;
      return rawAdapterMs;
    }
    guard.isSeeking = true;
    return guard.pendingSeekTargetMs;
  }

  if (Math.abs(rawAdapterMs - guard.lastRawMs) > 25 || !isPlaying) {
    guard.lastRawMs = rawAdapterMs;
    guard.lastRawWallMs = wallNow;
    guard.lastStableTimeMs = rawAdapterMs;
    return rawAdapterMs;
  }

  if (adapter === 'youtube' && isPlaying) {
    const elapsedSinceRawMs = Math.max(0, (wallNow - guard.lastRawWallMs) * Math.max(0.25, playbackRate));
    // Sub-frame <=250ms smoothing during normal ticks, switching to monotonic stall recovery if WebView freezes >900ms
    const dtMs =
      elapsedSinceRawMs > 900
        ? Math.min(600_000, elapsedSinceRawMs)
        : Math.min(250, elapsedSinceRawMs);
    const interpolated = Math.max(rawAdapterMs, Math.round(rawAdapterMs + dtMs));
    guard.lastStableTimeMs = interpolated;
    return interpolated;
  }

  guard.lastStableTimeMs = rawAdapterMs;
  return rawAdapterMs;
}

/**
 * Shared singleton audio focus coordinator ensuring only ONE media controller
 * owns active playback at any time.
 */
class UnifiedPlaybackCoordinator {
  private activeOwnerId: string | null = null;
  private stoppers = new Map<string, () => void>();

  register(ownerId: string, onYield: () => void): () => void {
    this.stoppers.set(ownerId, onYield);
    return () => {
      this.stoppers.delete(ownerId);
      if (this.activeOwnerId === ownerId) {
        this.activeOwnerId = null;
      }
    };
  }

  acquire(ownerId: string): void {
    if (this.activeOwnerId && this.activeOwnerId !== ownerId) {
      const prevStopper = this.stoppers.get(this.activeOwnerId);
      try {
        prevStopper?.();
      } catch {
        // ignore stopper failure
      }
    }
    this.activeOwnerId = ownerId;
  }

  release(ownerId: string): void {
    if (this.activeOwnerId === ownerId) {
      this.activeOwnerId = null;
    }
  }

  getActiveOwner(): string | null {
    return this.activeOwnerId;
  }
}

export const unifiedPlaybackCoordinator = new UnifiedPlaybackCoordinator();

export function validateAbRange(a: number | null, b: number | null): boolean {
  return a !== null && b !== null && Number.isFinite(a) && Number.isFinite(b) && b > a + 500;
}

function percentile(sorted: number[], p: number): number {
  if (!sorted.length) return 0;
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.ceil((p / 100) * sorted.length) - 1));
  return sorted[idx];
}

export function computeTelemetryStats(history: SeekTelemetryEntry[]): {
  p50ErrMs: number;
  p95ErrMs: number;
  maxErrMs: number;
} {
  if (!history.length) return { p50ErrMs: 0, p95ErrMs: 0, maxErrMs: 0 };
  const errs = history.map((h) => h.errMs).sort((a, b) => a - b);
  return {
    p50ErrMs: percentile(errs, 50),
    p95ErrMs: percentile(errs, 95),
    maxErrMs: errs[errs.length - 1] || 0,
  };
}

export function publishMediaTelemetry(snapshot: MediaTelemetrySnapshot): void {
  if (typeof window === 'undefined') return;
  window.__ZOPA_MEDIA_TELEMETRY__ = snapshot;
}
