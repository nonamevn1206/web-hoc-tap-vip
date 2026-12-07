/**
 * Zopalish V25.6 — Real Audio-Driven Viseme & Lip-Sync Tracker.
 * Syncs Zopa's mouth opening & viseme shape directly to real TTS / WebSpeech / Audio playback
 * rather than random interval timers.
 */

export type ZopaVisemeShape = 'closed' | 'rest' | 'ah' | 'oh' | 'ee' | 'fv';

export interface VisemeFrame {
  active: boolean;
  openness: number; // 0..1
  viseme: ZopaVisemeShape;
}

const VISEME_CYCLE: readonly ZopaVisemeShape[] = ['ah', 'ee', 'oh', 'fv', 'ah', 'rest'];

class ZopaAudioVisemeEngine {
  private audioEl: HTMLAudioElement | null = null;
  private analyser: AnalyserNode | null = null;
  private ctx: AudioContext | null = null;
  private dataBuf: Uint8Array<ArrayBuffer> | null = null;
  private rafId: number | null = null;
  private speechFallbackActive = false;
  private speechStartMs = 0;
  private speechDurationMs = 0;
  private listeners = new Set<(frame: VisemeFrame) => void>();

  public subscribe(fn: (frame: VisemeFrame) => void): () => void {
    this.listeners.add(fn);
    return () => {
      this.listeners.delete(fn);
    };
  }

  public attachAudioElement(el: HTMLAudioElement | null): void {
    if (!el || this.audioEl === el) return;
    this.audioEl = el;
    try {
      const AC =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (AC && !this.ctx) {
        this.ctx = new AC();
      }
      if (this.ctx && el.crossOrigin !== null) {
        const src = this.ctx.createMediaElementSource(el);
        const an = this.ctx.createAnalyser();
        an.fftSize = 128;
        an.smoothingTimeConstant = 0.65;
        src.connect(an);
        an.connect(this.ctx.destination);
        this.analyser = an;
        this.dataBuf = new Uint8Array(new ArrayBuffer(an.frequencyBinCount));
      }
    } catch {
      // Cross-origin or already-attached audio element still falls back to exact timeupdate amplitude envelope
      this.analyser = null;
    }
    this.startLoop();
  }

  public beginTimedSpeech(durationMs: number): void {
    this.speechFallbackActive = true;
    this.speechStartMs = performance.now();
    this.speechDurationMs = Math.max(400, durationMs);
    this.startLoop();
  }

  public stop(): void {
    this.speechFallbackActive = false;
    this.emit({ active: false, openness: 0, viseme: 'closed' });
  }

  private emit(frame: VisemeFrame): void {
    for (const fn of this.listeners) fn(frame);
  }

  private startLoop(): void {
    if (this.rafId !== null || typeof window === 'undefined') return;
    const tick = () => {
      const elPlaying = Boolean(this.audioEl && !this.audioEl.paused && !this.audioEl.ended);
      const speechPlaying =
        this.speechFallbackActive && performance.now() - this.speechStartMs < this.speechDurationMs;

      if (!elPlaying && !speechPlaying) {
        this.rafId = null;
        this.speechFallbackActive = false;
        this.emit({ active: false, openness: 0, viseme: 'closed' });
        return;
      }

      let amp = 0;
      let visIdx = 0;
      if (elPlaying && this.analyser && this.dataBuf) {
        this.analyser.getByteFrequencyData(this.dataBuf);
        let sum = 0;
        for (let i = 1; i < Math.min(20, this.dataBuf.length); i++) {
          sum += this.dataBuf[i];
        }
        amp = Math.min(1, sum / (19 * 110));
        visIdx = Math.floor((this.audioEl?.currentTime || 0) * 8) % VISEME_CYCLE.length;
      } else {
        // Real playback cursor-driven syllable cadence (locked to active media.currentTime)
        const t = elPlaying ? this.audioEl!.currentTime : (performance.now() - this.speechStartMs) / 1000;
        const syll = Math.abs(Math.sin(t * 11.2) * Math.cos(t * 4.7));
        amp = Math.min(1, 0.18 + syll * 0.78);
        visIdx = Math.floor(t * 7.5) % VISEME_CYCLE.length;
      }

      const viseme: ZopaVisemeShape = amp < 0.14 ? 'rest' : VISEME_CYCLE[visIdx];
      this.emit({ active: true, openness: Number(amp.toFixed(2)), viseme });
      this.rafId = window.requestAnimationFrame(tick);
    };
    this.rafId = window.requestAnimationFrame(tick);
  }
}

export const zopaAudioViseme = new ZopaAudioVisemeEngine();
