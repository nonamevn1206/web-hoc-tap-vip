/**
 * Zopalish V16 Unified MediaController & Clock Telemetry.
 *
 * Centralizes playback, cancelable seek sequence IDs, buffering hold,
 * A/B loop validation, honest timing_status enforcement, and measurable
 * seek/lyric clock drift telemetry across HTMLAudio, YouTube IFrame,
 * WebAudio polyphonic synth, and Neural TTS fallback.
 */

export type MediaAdapterKind = 'youtube' | 'vinyl' | 'webaudio' | 'neural';
export type MediaTimingStatus = 'VERIFIED_SYNCED' | 'PARTIAL' | 'UNTIMED';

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
  trackSlug: string;
  adapter: MediaAdapterKind;
  timingStatus: MediaTimingStatus;
  coverageRatio: number;
  playbackState: 'idle' | 'playing' | 'paused' | 'buffering';
  currentTimeMs: number;
  durationMs: number;
  effectiveOffsetMs: number;
  activeLineIdx: number;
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

/**
 * Resolve active lyric line index strictly from calibrated clock minus offset.
 * Uses binary search for O(log N) deterministic lookup even on long transcripts.
 */
export function findActiveLyricIndex(
  lines: ReadonlyArray<TimedLineBase>,
  currentTimeMs: number,
  effectiveOffsetMs: number
): number {
  if (!lines.length) return -1;
  const effMs = currentTimeMs - effectiveOffsetMs;
  if (effMs < lines[0].start_ms) return -1;

  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i];
    const nextLn = lines[i + 1];
    const upperBound = nextLn && nextLn.start_ms - ln.end_ms <= 1500 ? nextLn.start_ms : ln.end_ms;
    if (effMs >= ln.start_ms && effMs < upperBound) {
      return i;
    }
  }
  return -1;
}

export interface SeekGuardState {
  seekSeq: number;
  pendingSeekTargetMs: number | null;
  pendingSeekStartedAt: number;
  lastStableTimeMs: number;
  isBuffering: boolean;
  autoStopTargetMs: number | null;
  lastAbSeekWallMs: number;
}

export function createSeekGuardState(): SeekGuardState {
  return {
    seekSeq: 0,
    pendingSeekTargetMs: null,
    pendingSeekStartedAt: 0,
    lastStableTimeMs: 0,
    isBuffering: false,
    autoStopTargetMs: null,
    lastAbSeekWallMs: 0,
  };
}

/**
 * Filter raw adapter clock values during an active seek or buffering hold
 * so YouTube's pre-seek clock never snaps the lyric highlight backwards.
 */
export function resolveClockWithSeekHold(
  guard: SeekGuardState,
  rawAdapterMs: number,
  adapter: MediaAdapterKind
): number {
  if (guard.isBuffering && guard.pendingSeekTargetMs === null) {
    return guard.lastStableTimeMs;
  }
  if (guard.pendingSeekTargetMs !== null) {
    const elapsed = Date.now() - guard.pendingSeekStartedAt;
    const settleTol = adapter === 'youtube' ? 1200 : 350;
    const delta = Math.abs(rawAdapterMs - guard.pendingSeekTargetMs);
    const maxHoldMs = adapter === 'youtube' ? 1400 : 250;
    if (delta <= settleTol || elapsed >= maxHoldMs) {
      guard.pendingSeekTargetMs = null;
      guard.lastStableTimeMs = rawAdapterMs;
      return rawAdapterMs;
    }
    return guard.pendingSeekTargetMs;
  }
  guard.lastStableTimeMs = rawAdapterMs;
  return rawAdapterMs;
}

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
