import { zopaAudioViseme } from './zopaAudioViseme';

export type AudioChannel = 'primary' | 'ambient' | 'companion';

export type MediaKind =
  | 'pronunciation'
  | 'natural_sound'
  | 'music'
  | 'video'
  | 'story'
  | 'companion';

export type AudioPlaybackStatus =
  | 'idle'
  | 'loading'
  | 'playing'
  | 'paused'
  | 'ended'
  | 'error';

export type AudioPlaybackState = {
  playing: boolean;
  loading: boolean;
  status: AudioPlaybackStatus;
  currentUrl: string;
  mediaTitle: string;
  mediaKind: MediaKind | null;
  error: string | null;
  currentTime: number;
  duration: number;
  volume: number;
  playbackRate: number;
  sessionToken: number;
  ambientPlaying: boolean;
  ambientUrl: string;
  companionPlaying: boolean;
};

export interface PlayUrlOptions {
  rate?: number;
  volume?: number;
  startTime?: number;
  channel?: AudioChannel;
  loop?: boolean;
  preload?: 'none' | 'metadata' | 'auto';
  mediaTitle?: string;
  mediaKind?: MediaKind;
  onTime?: (cur: number, dur: number) => void;
  onEnd?: () => void;
  onError?: (err: string) => void;
}

let sharedGestureAudioCtx: AudioContext | null = null;

export function resumeSharedAudioContext(): void {
  if (typeof window === 'undefined') return;
  try {
    const Ctx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    if (!sharedGestureAudioCtx || sharedGestureAudioCtx.state === 'closed') {
      sharedGestureAudioCtx = new Ctx();
    }
    if (sharedGestureAudioCtx.state === 'suspended') {
      void sharedGestureAudioCtx.resume().catch(() => {});
    }
  } catch {
    // Ignore AudioContext unlock errors on restricted browsers
  }
}

type AudioListener = (state: AudioPlaybackState) => void;

function clamp(val: number, min: number, max: number): number {
  if (!Number.isFinite(val)) return min;
  return Math.min(max, Math.max(min, val));
}

function isSameOriginUrl(url: string): boolean {
  if (url.startsWith('/')) return true;
  if (typeof window === 'undefined') return false;
  try {
    const parsed = new URL(url, window.location.origin);
    return parsed.origin === window.location.origin;
  } catch {
    return false;
  }
}

function deriveMediaTitleFromUrl(url: string): string {
  try {
    const parsed = new URL(url, typeof window !== 'undefined' ? window.location.origin : 'http://localhost');
    const wordMatch = parsed.pathname.match(/\/api\/audio\/word\/([^/?#]+)/i);
    if (wordMatch?.[1]) {
      const accent = parsed.searchParams.get('accent') || '';
      const slow = parsed.searchParams.get('slow') === '1' ? ' · Chậm' : '';
      return `${decodeURIComponent(wordMatch[1])}${accent ? ` (${accent}${slow})` : ''}`;
    }
    const textParam = parsed.searchParams.get('text');
    if (textParam) {
      const clean = textParam.trim();
      return clean.length > 48 ? `${clean.slice(0, 48)}…` : clean;
    }
    const seg = parsed.pathname.split('/').filter(Boolean).pop() || '';
    if (seg) {
      return decodeURIComponent(seg.replace(/\.[a-z0-9]{2,5}$/i, '').replace(/[_-]+/g, ' '));
    }
  } catch {
    // ignore URL parse error
  }
  return 'Âm thanh học tập';
}

function deriveMediaKindFromUrl(url: string): MediaKind {
  const lower = url.toLowerCase();
  if (lower.includes('/api/audio/word/') || lower.includes('/api/audio/tts')) return 'pronunciation';
  if (lower.includes('/api/music/') || lower.includes('melody')) return 'music';
  if (lower.includes('story')) return 'story';
  if (lower.includes('companion')) return 'companion';
  if (lower.includes('video')) return 'video';
  return 'natural_sound';
}

class ZopaAudioEngine {
  private primaryAudio: HTMLAudioElement | null = null;
  private ambientAudio: HTMLAudioElement | null = null;
  private companionAudio: HTMLAudioElement | null = null;

  private sessionToken = 0;
  private ambientToken = 0;
  private companionToken = 0;
  private stopping = false;

  private lastPrimaryUrl = '';
  private lastPrimaryOpts: PlayUrlOptions = {};

  private listeners = new Set<AudioListener>();
  private externalStoppers = new Map<string, () => void>();
  private activeTimers = new Set<number>();
  private trackedObjectUrls = new Set<string>();
  private trackedAudioNodes = new Set<AudioNode>();
  private routeListenerAttached = false;

  private state: AudioPlaybackState = {
    playing: false,
    loading: false,
    status: 'idle',
    currentUrl: '',
    mediaTitle: '',
    mediaKind: null,
    error: null,
    currentTime: 0,
    duration: 0,
    volume: 1.0,
    playbackRate: 1.0,
    sessionToken: 0,
    ambientPlaying: false,
    ambientUrl: '',
    companionPlaying: false,
  };

  constructor() {
    this.attachRouteCleanup();
    this.registerExternalStopper('speechSynthesis', () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // Ignore speechSynthesis cancel errors
        }
      }
    });
  }

  private attachRouteCleanup(): void {
    if (this.routeListenerAttached || typeof window === 'undefined') return;
    this.routeListenerAttached = true;
    window.addEventListener('hashchange', () => {
      this.stopAllOnRouteChange();
    });
    window.addEventListener('pagehide', () => {
      this.stopAllOnRouteChange();
      this.disposeAudioContext();
    });
  }

  private emit(partial: Partial<AudioPlaybackState>): void {
    this.state = { ...this.state, ...partial };
    const snapshot = { ...this.state };
    this.listeners.forEach((fn) => {
      try {
        fn(snapshot);
      } catch {
        // Isolate subscriber exceptions
      }
    });
  }

  public getState(): AudioPlaybackState {
    return { ...this.state };
  }

  public getSessionToken(): number {
    return this.sessionToken;
  }

  public subscribe(fn: AudioListener): () => void {
    this.listeners.add(fn);
    try {
      fn({ ...this.state });
    } catch {
      // Ignore initial subscriber error
    }
    return () => {
      this.listeners.delete(fn);
    };
  }

  public registerExternalStopper(id: string, fn: () => void): () => void {
    const key = String(id || '').trim();
    if (!key || typeof fn !== 'function') {
      return () => {};
    }
    this.externalStoppers.set(key, fn);
    return () => {
      this.unregisterExternalStopper(key);
    };
  }

  public unregisterExternalStopper(id: string): void {
    const key = String(id || '').trim();
    if (key) {
      this.externalStoppers.delete(key);
    }
  }

  private teardownElement(el: HTMLAudioElement | null): void {
    if (!el) return;
    try {
      const prevSrc = el.getAttribute('src') || el.src || '';
      el.pause();
      el.onplaying = null;
      el.onpause = null;
      el.onwaiting = null;
      el.onstalled = null;
      el.onloadedmetadata = null;
      el.ontimeupdate = null;
      el.onended = null;
      el.onerror = null;
      el.removeAttribute('src');
      el.load();
      if (prevSrc.startsWith('blob:') && this.trackedObjectUrls.has(prevSrc) && prevSrc !== this.lastPrimaryUrl) {
        this.revokeObjectUrl(prevSrc);
      }
    } catch {
      // Ignore audio element teardown errors
    }
  }

  public registerObjectUrl(blob: Blob): string {
    if (typeof URL === 'undefined') return '';
    const url = URL.createObjectURL(blob);
    this.trackedObjectUrls.add(url);
    return url;
  }

  public revokeObjectUrl(url: string): void {
    if (!url || !url.startsWith('blob:') || typeof URL === 'undefined') return;
    try {
      URL.revokeObjectURL(url);
    } catch {
      // ignore revoke errors
    }
    this.trackedObjectUrls.delete(url);
  }

  public revokeAllObjectUrls(): void {
    Array.from(this.trackedObjectUrls).forEach((u) => this.revokeObjectUrl(u));
    this.trackedObjectUrls.clear();
  }

  public registerAudioNode(node: AudioNode): AudioNode {
    this.trackedAudioNodes.add(node);
    return node;
  }

  public cleanupAudioNodes(): void {
    this.trackedAudioNodes.forEach((node) => {
      try {
        node.disconnect();
      } catch {
        // ignore disconnect errors
      }
    });
    this.trackedAudioNodes.clear();
  }

  public disposeAudioContext(): void {
    this.cleanupAudioNodes();
    if (sharedGestureAudioCtx && sharedGestureAudioCtx.state !== 'closed') {
      void sharedGestureAudioCtx.close().catch(() => {});
    }
    sharedGestureAudioCtx = null;
  }

  public registerTimer(timerId: number): number {
    this.activeTimers.add(timerId);
    return timerId;
  }

  public clearRegisteredTimers(): void {
    if (typeof window !== 'undefined') {
      this.activeTimers.forEach((id) => {
        try {
          window.clearTimeout(id);
          window.clearInterval(id);
        } catch {
          // ignore timer cleanup errors
        }
      });
    }
    this.activeTimers.clear();
  }

  public stopPrimary(): void {
    if (this.stopping) return;
    this.stopping = true;
    try {
      this.sessionToken += 1;
      this.clearRegisteredTimers();
      this.teardownElement(this.primaryAudio);
      this.primaryAudio = null;

      if (typeof document !== 'undefined') {
        document.querySelectorAll('video').forEach((v) => {
          try {
            v.pause();
            v.currentTime = 0;
          } catch {
            // Ignore video pause errors
          }
        });
        document.querySelectorAll('audio').forEach((a) => {
          if (a !== this.ambientAudio && a !== this.companionAudio) {
            try {
              a.pause();
              a.currentTime = 0;
            } catch {
              // Ignore orphan audio pause errors
            }
          }
        });
      }

      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // Ignore speechSynthesis cancel errors
        }
      }

      this.externalStoppers.forEach((fn) => {
        try {
          fn();
        } catch {
          // Ignore external stopper errors
        }
      });

      this.emit({
        playing: false,
        loading: false,
        status: 'idle',
        currentUrl: '',
        mediaTitle: '',
        mediaKind: null,
        error: null,
        currentTime: 0,
        duration: 0,
        sessionToken: this.sessionToken,
      });
    } finally {
      this.stopping = false;
    }
  }

  public stopAmbient(): void {
    this.ambientToken += 1;
    this.teardownElement(this.ambientAudio);
    this.ambientAudio = null;
    if (this.state.ambientPlaying || this.state.ambientUrl) {
      this.emit({ ambientPlaying: false, ambientUrl: '' });
    }
  }

  public stopCompanion(): void {
    this.companionToken += 1;
    this.teardownElement(this.companionAudio);
    this.companionAudio = null;
    if (this.state.companionPlaying) {
      this.emit({ companionPlaying: false });
    }
  }

  public stopAll(): void {
    this.stopPrimary();
    zopaAudioViseme.stop();
  }

  public stopAllOnRouteChange(): void {
    this.stopPrimary();
    this.stopAmbient();
    this.stopCompanion();
    this.cleanupAudioNodes();
    this.revokeAllObjectUrls();
  }

  public setVolume(volume: number): void {
    const nextVol = clamp(volume, 0, 1);
    if (this.primaryAudio) {
      this.primaryAudio.volume = nextVol;
    }
    this.emit({ volume: nextVol });
  }

  public setPlaybackRate(rate: number): void {
    const nextRate = clamp(rate, 0.5, 2.0);
    if (this.primaryAudio) {
      this.primaryAudio.playbackRate = nextRate;
    }
    this.emit({ playbackRate: nextRate });
  }

  public seek(seconds: number): void {
    const audio = this.primaryAudio;
    if (!audio) return;
    const dur = Number.isFinite(audio.duration) ? audio.duration : this.state.duration;
    const clamped = clamp(seconds, 0, dur > 0 ? dur : Math.max(0, seconds));
    try {
      audio.currentTime = clamped;
      this.emit({ currentTime: clamped });
    } catch {
      // Ignore seek errors before metadata is loaded
    }
  }

  public pause(): void {
    if (!this.primaryAudio) return;
    try {
      this.primaryAudio.pause();
      zopaAudioViseme.stop();
    } catch {
      // Ignore pause errors
    }
  }

  public async resume(): Promise<void> {
    if (!this.primaryAudio) {
      if (this.lastPrimaryUrl) {
        await this.playUrl(this.lastPrimaryUrl, this.lastPrimaryOpts);
      }
      return;
    }
    const myToken = this.sessionToken;
    try {
      await this.primaryAudio.play();
    } catch (err) {
      if (myToken !== this.sessionToken) return;
      const msg = err instanceof Error ? err.message : 'Không thể tiếp tục phát âm thanh.';
      this.emit({ playing: false, loading: false, status: 'error', error: msg });
    }
  }

  public async replay(): Promise<HTMLAudioElement | null> {
    if (!this.lastPrimaryUrl) return null;
    if (this.primaryAudio && this.state.currentUrl === this.lastPrimaryUrl) {
      this.seek(0);
      await this.resume();
      return this.primaryAudio;
    }
    return this.playUrl(this.lastPrimaryUrl, this.lastPrimaryOpts);
  }

  public async retry(): Promise<HTMLAudioElement | null> {
    if (!this.lastPrimaryUrl) return null;
    return this.playUrl(this.lastPrimaryUrl, this.lastPrimaryOpts);
  }

  public async playAmbient(url: string, opts: Omit<PlayUrlOptions, 'channel'> = {}): Promise<HTMLAudioElement | null> {
    return this.playUrl(url, { ...opts, channel: 'ambient', loop: opts.loop ?? true });
  }

  public async playCompanion(url: string, opts: Omit<PlayUrlOptions, 'channel'> = {}): Promise<HTMLAudioElement | null> {
    return this.playUrl(url, { ...opts, channel: 'companion' });
  }

  public async playUrl(url: string, opts: PlayUrlOptions = {}): Promise<HTMLAudioElement | null> {
    const channel: AudioChannel = opts.channel || 'primary';
    const cleanUrl = String(url || '').trim();
    if (!cleanUrl) {
      const msg = 'Không có đường dẫn âm thanh hợp lệ.';
      if (channel === 'primary') {
        this.emit({ playing: false, loading: false, status: 'error', currentUrl: '', error: msg });
      }
      opts.onError?.(msg);
      return null;
    }

    if (channel === 'ambient') {
      return this.playChannelElement('ambient', cleanUrl, opts);
    }
    if (channel === 'companion') {
      return this.playChannelElement('companion', cleanUrl, opts);
    }

    this.stopPrimary();
    const myToken = this.sessionToken;
    const resolvedTitle = opts.mediaTitle?.trim() || deriveMediaTitleFromUrl(cleanUrl);
    const resolvedKind: MediaKind = opts.mediaKind || deriveMediaKindFromUrl(cleanUrl);
    this.lastPrimaryUrl = cleanUrl;
    this.lastPrimaryOpts = { ...opts, mediaTitle: resolvedTitle, mediaKind: resolvedKind };

    const targetRate =
      typeof opts.rate === 'number' && Number.isFinite(opts.rate)
        ? clamp(opts.rate, 0.5, 2.0)
        : this.state.playbackRate;
    const targetVol =
      typeof opts.volume === 'number' && Number.isFinite(opts.volume)
        ? clamp(opts.volume, 0, 1)
        : this.state.volume;

    resumeSharedAudioContext();
    const audio = new Audio();
    audio.preload = opts.preload ?? 'metadata';
    if (isSameOriginUrl(cleanUrl)) {
      audio.crossOrigin = 'anonymous';
    }
    audio.volume = targetVol;
    audio.playbackRate = targetRate;
    audio.loop = Boolean(opts.loop);
    audio.src = cleanUrl;

    this.primaryAudio = audio;
    zopaAudioViseme.attachAudioElement(audio);
    this.emit({
      playing: false,
      loading: true,
      status: 'loading',
      currentUrl: cleanUrl,
      mediaTitle: resolvedTitle,
      mediaKind: resolvedKind,
      error: null,
      currentTime: 0,
      duration: 0,
      volume: targetVol,
      playbackRate: targetRate,
      sessionToken: myToken,
    });

    audio.onloadedmetadata = () => {
      if (myToken !== this.sessionToken) return;
      const dur = Number.isFinite(audio.duration) ? audio.duration : 0;
      if (typeof opts.startTime === 'number' && opts.startTime > 0 && dur > 0) {
        try {
          audio.currentTime = clamp(opts.startTime, 0, dur);
        } catch {
          // Ignore startTime seek failures
        }
      }
      this.emit({ duration: dur });
    };

    audio.onplaying = () => {
      if (myToken !== this.sessionToken) return;
      const dur = Number.isFinite(audio.duration) ? audio.duration : this.state.duration;
      this.emit({
        playing: true,
        loading: false,
        status: 'playing',
        currentUrl: cleanUrl,
        error: null,
        duration: dur,
      });
    };

    audio.onwaiting = () => {
      if (myToken !== this.sessionToken) return;
      this.emit({ playing: false, loading: true, status: 'loading' });
    };

    audio.onstalled = () => {
      if (myToken !== this.sessionToken) return;
      this.emit({ playing: false, loading: true, status: 'loading' });
    };

    audio.onpause = () => {
      if (myToken !== this.sessionToken || this.stopping) return;
      if (audio.ended) return;
      this.emit({ playing: false, loading: false, status: 'paused' });
    };

    audio.ontimeupdate = () => {
      if (myToken !== this.sessionToken) return;
      const cur = Number.isFinite(audio.currentTime) ? audio.currentTime : 0;
      const dur = Number.isFinite(audio.duration) ? audio.duration : 0;
      this.emit({ currentTime: cur, duration: dur });
      opts.onTime?.(cur, dur);
    };

    audio.onended = () => {
      if (myToken !== this.sessionToken) return;
      const dur = Number.isFinite(audio.duration) ? audio.duration : this.state.duration;
      this.primaryAudio = null;
      this.emit({
        playing: false,
        loading: false,
        status: 'ended',
        currentUrl: '',
        error: null,
        currentTime: dur,
        duration: dur,
      });
      opts.onEnd?.();
    };

    audio.onerror = () => {
      if (myToken !== this.sessionToken) return;
      const msg = 'Không thể tải hoặc phát tệp âm thanh.';
      this.primaryAudio = null;
      this.emit({
        playing: false,
        loading: false,
        status: 'error',
        currentUrl: '',
        error: msg,
        currentTime: 0,
      });
      opts.onError?.(msg);
    };

    try {
      await audio.play();
      if (myToken !== this.sessionToken) {
        this.teardownElement(audio);
        return null;
      }
      return audio;
    } catch (err) {
      if (myToken !== this.sessionToken) {
        this.teardownElement(audio);
        return null;
      }
      const msg = err instanceof Error ? err.message : 'Trình duyệt chặn tự động phát âm thanh.';
      this.primaryAudio = null;
      this.emit({
        playing: false,
        loading: false,
        status: 'error',
        currentUrl: '',
        error: msg,
      });
      opts.onError?.(msg);
      return null;
    }
  }

  private async playChannelElement(
    channel: 'ambient' | 'companion',
    cleanUrl: string,
    opts: PlayUrlOptions
  ): Promise<HTMLAudioElement | null> {
    if (channel === 'ambient') {
      this.stopAmbient();
    } else {
      this.stopCompanion();
    }
    resumeSharedAudioContext();
    const token = channel === 'ambient' ? this.ambientToken : this.companionToken;
    const audio = new Audio();
    audio.preload = opts.preload ?? 'metadata';
    if (isSameOriginUrl(cleanUrl)) {
      audio.crossOrigin = 'anonymous';
    }
    audio.volume = clamp(
      typeof opts.volume === 'number' ? opts.volume : channel === 'ambient' ? 0.32 : 0.85,
      0,
      1
    );
    if (typeof opts.rate === 'number' && Number.isFinite(opts.rate)) {
      audio.playbackRate = clamp(opts.rate, 0.5, 2.0);
    }
    audio.loop = Boolean(opts.loop);
    audio.src = cleanUrl;

    if (channel === 'ambient') {
      this.ambientAudio = audio;
    } else {
      this.companionAudio = audio;
    }

    const isStillValid = () =>
      channel === 'ambient' ? token === this.ambientToken : token === this.companionToken;

    audio.onplaying = () => {
      if (!isStillValid()) return;
      if (channel === 'ambient') {
        this.emit({ ambientPlaying: true, ambientUrl: cleanUrl });
      } else {
        this.emit({ companionPlaying: true });
      }
    };

    audio.onpause = () => {
      if (!isStillValid() || audio.ended) return;
      if (channel === 'ambient') {
        this.emit({ ambientPlaying: false });
      } else {
        this.emit({ companionPlaying: false });
      }
    };

    audio.onended = () => {
      if (!isStillValid()) return;
      if (channel === 'ambient') {
        this.ambientAudio = null;
        this.emit({ ambientPlaying: false, ambientUrl: '' });
      } else {
        this.companionAudio = null;
        this.emit({ companionPlaying: false });
      }
      opts.onEnd?.();
    };

    audio.onerror = () => {
      if (!isStillValid()) return;
      if (channel === 'ambient') {
        this.ambientAudio = null;
        this.emit({ ambientPlaying: false, ambientUrl: '' });
      } else {
        this.companionAudio = null;
        this.emit({ companionPlaying: false });
      }
      opts.onError?.('Không thể phát âm thanh kênh phụ.');
    };

    try {
      await audio.play();
      if (!isStillValid()) {
        this.teardownElement(audio);
        return null;
      }
      return audio;
    } catch (err) {
      if (!isStillValid()) {
        this.teardownElement(audio);
        return null;
      }
      const msg = err instanceof Error ? err.message : 'Không thể phát âm thanh kênh phụ.';
      if (channel === 'ambient') {
        this.ambientAudio = null;
        this.emit({ ambientPlaying: false, ambientUrl: '' });
      } else {
        this.companionAudio = null;
        this.emit({ companionPlaying: false });
      }
      opts.onError?.(msg);
      return null;
    }
  }

  public async playWord(word: string, accent: 'UK' | 'US' = 'UK', rate = 1.0): Promise<void> {
    const clean = String(word || '').trim();
    if (!clean) return;
    const slowFlag = rate < 0.85 ? '&slow=1' : '';
    const url = `/api/audio/word/${encodeURIComponent(clean)}?accent=${encodeURIComponent(accent)}${slowFlag}`;
    await this.playUrl(url, {
      rate,
      mediaTitle: `${clean} (${accent}${rate < 0.85 ? ' · Chậm' : ''})`,
      mediaKind: 'pronunciation',
    });
  }

  public async playTts(
    text: string,
    accent: 'UK' | 'US' = 'US',
    speed = 1.0,
    opts?: { mediaTitle?: string; mediaKind?: MediaKind }
  ): Promise<void> {
    const clean = String(text || '').trim().slice(0, 780);
    if (!clean) return;
    const deltaPct = Math.round((speed - 1.0) * 100);
    const rateParam = `${deltaPct >= 0 ? '+' : ''}${Math.max(-45, Math.min(60, deltaPct))}%`;
    const url = `/api/audio/tts?text=${encodeURIComponent(clean)}&accent=${encodeURIComponent(accent)}&rate=${encodeURIComponent(rateParam)}`;
    await this.playUrl(url, {
      rate: 1.0,
      mediaTitle: opts?.mediaTitle || `${clean.slice(0, 48)}${clean.length > 48 ? '…' : ''}`,
      mediaKind: opts?.mediaKind || 'pronunciation',
    });
  }
}

export const zopaAudio = new ZopaAudioEngine();

export function subscribeAudioState(fn: AudioListener): () => void {
  return zopaAudio.subscribe(fn);
}

export function stopAllOnRouteChange(): void {
  zopaAudio.stopAllOnRouteChange();
}

export function registerExternalStopper(id: string, fn: () => void): () => void {
  return zopaAudio.registerExternalStopper(id, fn);
}

export function unregisterExternalStopper(id: string): void {
  zopaAudio.unregisterExternalStopper(id);
}
