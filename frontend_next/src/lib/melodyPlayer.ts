import { zopaAudio } from './audio';
import { zopaBus } from './zopaBus';

export type MelodyNote = [string, number];
export type MelodyChord = [string, number, number];
export type InstrumentPreset = 'music_box' | 'marimba' | 'piano_soft' | 'ukulele_bell';

export interface TimedLyricLine {
  text: string;
  vi?: string;
  startBeat: number;
  endBeat: number;
}

export interface MelodySong {
  slug: string;
  title_en: string;
  title_vi: string;
  bpm: number;
  musical_key?: string;
  instrument_preset?: InstrumentPreset | string;
  melody_notes: MelodyNote[];
  chords: MelodyChord[];
  lyrics_timed: TimedLyricLine[];
  total_beats?: number;
}

export interface MelodyPlaybackState {
  status: 'idle' | 'playing' | 'paused';
  songSlug: string;
  songTitle: string;
  currentBeat: number;
  totalBeats: number;
  progressPct: number;
  activeLineIndex: number;
  tempoScale: number;
  error: string | null;
}

type MelodyListener = (state: MelodyPlaybackState) => void;

const SEMITONE_OFFSETS: Record<string, number> = {
  C: 0,
  'C#': 1,
  Db: 1,
  D: 2,
  'D#': 3,
  Eb: 3,
  E: 4,
  F: 5,
  'F#': 6,
  Gb: 6,
  G: 7,
  'G#': 8,
  Ab: 8,
  A: 9,
  'A#': 10,
  Bb: 10,
  B: 11,
};

const CHORD_INTERVALS: Record<string, number[]> = {
  maj: [0, 4, 7],
  m: [0, 3, 7],
  '7': [0, 4, 7, 10],
  maj7: [0, 4, 7, 11],
  m7: [0, 3, 7, 10],
};

export function noteToFrequency(noteName: string): number | null {
  const clean = String(noteName || '').trim();
  if (!clean || clean.toUpperCase() === 'R' || clean.toUpperCase() === 'REST') {
    return null;
  }
  const match = clean.match(/^([A-Ga-g])([#b]?)(-?\d)$/);
  if (!match) return null;
  const letter = match[1].toUpperCase();
  const accidental = match[2] || '';
  const octave = parseInt(match[3], 10);
  const semitone = SEMITONE_OFFSETS[`${letter}${accidental}`];
  if (semitone === undefined) return null;
  const midi = (octave + 1) * 12 + semitone;
  return 440 * Math.pow(2, (midi - 69) / 12);
}

export function chordToFrequencies(chordName: string, baseOctave = 3): number[] {
  const clean = String(chordName || '').trim();
  const match = clean.match(/^([A-Ga-g])([#b]?)(maj7|m7|7|m)?$/);
  if (!match) return [];
  const rootKey = `${match[1].toUpperCase()}${match[2] || ''}`;
  const quality = match[3] || 'maj';
  const rootSemi = SEMITONE_OFFSETS[rootKey];
  if (rootSemi === undefined) return [];
  const intervals = CHORD_INTERVALS[quality] || CHORD_INTERVALS.maj;
  const rootMidi = (baseOctave + 1) * 12 + rootSemi;
  return intervals.map((iv) => 440 * Math.pow(2, (rootMidi + iv - 69) / 12));
}

interface ScheduledNote {
  freq: number | null;
  startBeat: number;
  durationBeats: number;
}

interface ScheduledChord {
  freqs: number[];
  startBeat: number;
  durationBeats: number;
}

class PolyphonicMelodyPlayer {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private analyser: AnalyserNode | null = null;
  private freqBuffer: Uint8Array<ArrayBuffer> | null = null;
  private listeners = new Set<MelodyListener>();

  private activeSong: MelodySong | null = null;
  private noteEvents: ScheduledNote[] = [];
  private chordEvents: ScheduledChord[] = [];
  private nextNoteIdx = 0;
  private nextChordIdx = 0;
  private totalBeats = 0;
  private bpm = 108;
  private tempoScale = 1.0;
  private preset: InstrumentPreset = 'marimba';

  private startedAtCtxTime = 0;
  private pausedAtBeat = 0;
  private schedulerTimer: number | null = null;
  private rafId: number | null = null;
  private externalUnregister: (() => void) | null = null;
  private activeNodes = new Set<OscillatorNode>();
  private activeGainNodes = new Set<GainNode>();
  private playGen = 0;
  private volume = 0.72;

  private state: MelodyPlaybackState = {
    status: 'idle',
    songSlug: '',
    songTitle: '',
    currentBeat: 0,
    totalBeats: 0,
    progressPct: 0,
    activeLineIndex: -1,
    tempoScale: 1.0,
    error: null,
  };

  constructor() {
    this.externalUnregister = zopaAudio.registerExternalStopper('melody', () => {
      this.stop();
    });
  }

  private ensureMasterGain(ctx: AudioContext): GainNode {
    if (!this.analyser) {
      this.analyser = ctx.createAnalyser();
      this.analyser.fftSize = 512;
      this.analyser.minDecibels = -95;
      this.analyser.maxDecibels = -22;
      this.analyser.smoothingTimeConstant = 0.72;
      this.freqBuffer = new Uint8Array(new ArrayBuffer(this.analyser.frequencyBinCount));
      this.analyser.connect(ctx.destination);
    }
    if (!this.masterGain) {
      this.masterGain = ctx.createGain();
      this.masterGain.gain.value = this.volume;
      this.masterGain.connect(this.analyser);
    }
    return this.masterGain;
  }

  private ensureContext(): AudioContext | null {
    if (typeof window === 'undefined') return null;
    if (!this.ctx) {
      const Ctx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctx) return null;
      this.ctx = new Ctx();
    }
    this.ensureMasterGain(this.ctx);
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  public setVolume(nextVol: number): void {
    const clamped = Math.max(0, Math.min(1, Number.isFinite(nextVol) ? nextVol : 0.72));
    this.volume = clamped;
    if (this.masterGain && this.ctx) {
      try {
        this.masterGain.gain.setValueAtTime(clamped, this.ctx.currentTime);
      } catch {
        this.masterGain.gain.value = clamped;
      }
    }
  }

  public getVolume(): number {
    return this.volume;
  }

  /**
   * Read real WebAudio FFT frequency energy across `count` bands [0..1].
   * Returns null when idle or analyser is unavailable (never fabricates fake data).
   */
  public getFrequencyBands(count = 16): number[] | null {
    if (!this.analyser || !this.freqBuffer || this.state.status !== 'playing') {
      return null;
    }
    this.analyser.getByteFrequencyData(this.freqBuffer);
    const binLen = Math.max(1, this.freqBuffer.length);
    const usefulBins = Math.min(binLen, Math.max(count * 2, 48));
    const step = usefulBins / count;
    const out: number[] = [];
    for (let i = 0; i < count; i++) {
      const start = Math.floor(i * step);
      const end = Math.max(start + 1, Math.min(binLen, Math.floor((i + 1) * step)));
      let sum = 0;
      for (let j = start; j < end; j++) {
        sum += this.freqBuffer[j];
      }
      out.push(Math.min(1, sum / ((end - start) * 255)));
    }
    return out;
  }

  private emit(partial: Partial<MelodyPlaybackState>): void {
    this.state = { ...this.state, ...partial };
    const snap = { ...this.state };
    this.listeners.forEach((fn) => {
      try {
        fn(snap);
      } catch {
        // isolate subscriber exceptions
      }
    });
  }

  public getState(): MelodyPlaybackState {
    return { ...this.state };
  }

  public subscribe(fn: MelodyListener): () => void {
    this.listeners.add(fn);
    try {
      fn({ ...this.state });
    } catch {
      // ignore initial listener exception
    }
    return () => {
      this.listeners.delete(fn);
    };
  }

  private computeActiveLine(beat: number): number {
    const lines = this.activeSong?.lyrics_timed || [];
    for (let i = 0; i < lines.length; i++) {
      if (beat >= lines[i].startBeat && beat < lines[i].endBeat) {
        return i;
      }
    }
    if (lines.length > 0 && beat >= lines[lines.length - 1].startBeat) {
      return lines.length - 1;
    }
    return -1;
  }

  private getBeatDurationSec(): number {
    const effBpm = Math.max(48, Math.min(180, this.bpm * this.tempoScale));
    return 60 / effBpm;
  }

  private clearTimersAndNodes(): void {
    if (this.schedulerTimer !== null) {
      window.clearInterval(this.schedulerTimer);
      this.schedulerTimer = null;
    }
    if (this.rafId !== null) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.masterGain && this.ctx) {
      try {
        this.masterGain.gain.cancelScheduledValues(this.ctx.currentTime);
        this.masterGain.gain.setValueAtTime(0, this.ctx.currentTime);
        this.masterGain.disconnect();
      } catch {
        // ignore masterGain teardown
      }
      this.masterGain = null;
    }
    this.activeGainNodes.forEach((g) => {
      try {
        if (this.ctx) {
          g.gain.cancelScheduledValues(this.ctx.currentTime);
          g.gain.setValueAtTime(0, this.ctx.currentTime);
        }
        g.disconnect();
      } catch {
        // ignore gain node teardown
      }
    });
    this.activeGainNodes.clear();
    this.activeNodes.forEach((osc) => {
      try {
        osc.stop();
        osc.disconnect();
      } catch {
        // ignore stopped oscillator
      }
    });
    this.activeNodes.clear();
  }

  private stopInternal(): void {
    this.playGen += 1;
    this.clearTimersAndNodes();
    this.pausedAtBeat = 0;
    zopaBus.setAudioPlaying(false);
    if (this.state.status !== 'idle' || this.state.currentBeat !== 0) {
      this.emit({
        status: 'idle',
        currentBeat: 0,
        progressPct: 0,
        activeLineIndex: -1,
      });
    }
  }

  public stop(): void {
    this.stopInternal();
  }

  public pause(): void {
    if (this.state.status !== 'playing' || !this.ctx) return;
    const beatDur = this.getBeatDurationSec();
    const curBeat = Math.max(0, (this.ctx.currentTime - this.startedAtCtxTime) / beatDur);
    this.pausedAtBeat = Math.min(this.totalBeats, curBeat);
    this.clearTimersAndNodes();
    zopaBus.setAudioPlaying(false);
    this.emit({
      status: 'paused',
      currentBeat: this.pausedAtBeat,
      progressPct: this.totalBeats > 0 ? Math.round((this.pausedAtBeat / this.totalBeats) * 100) : 0,
      activeLineIndex: this.computeActiveLine(this.pausedAtBeat),
    });
  }

  public resume(): void {
    if (this.state.status !== 'paused' || !this.activeSong) return;
    void this.play(this.activeSong, {
      tempoScale: this.tempoScale,
      startBeat: this.pausedAtBeat,
      skipBusEvent: true,
    });
  }

  public primeSong(song: MelodySong, beat = 0): void {
    if (!song) return;
    if (this.activeSong?.slug !== song.slug) {
      this.activeSong = song;
      this.bpm = Number(song.bpm) > 0 ? Number(song.bpm) : 108;
      const cursorTotal = (song.melody_notes || []).reduce((acc, [, d]) => acc + Math.max(0.125, Number(d) || 1), 0);
      this.totalBeats = Math.max(cursorTotal, Number(song.total_beats) || cursorTotal);
      this.pausedAtBeat = Math.max(0, Math.min(this.totalBeats, beat));
      this.emit({
        status: 'paused',
        songSlug: song.slug,
        songTitle: song.title_vi || song.title_en,
        currentBeat: this.pausedAtBeat,
        totalBeats: this.totalBeats,
        progressPct: this.totalBeats > 0 ? Math.round((this.pausedAtBeat / this.totalBeats) * 100) : 0,
        activeLineIndex: this.computeActiveLine(this.pausedAtBeat),
        error: null,
      });
    }
  }

  public seekBeat(beat: number, songFallback?: MelodySong | null): void {
    if (!this.activeSong && songFallback) {
      this.primeSong(songFallback, beat);
    }
    if (!this.activeSong) return;
    const clamped = Math.max(0, Math.min(this.totalBeats, beat));
    if (this.state.status === 'playing') {
      void this.play(this.activeSong, {
        tempoScale: this.tempoScale,
        startBeat: clamped,
        skipBusEvent: true,
      });
    } else {
      this.pausedAtBeat = clamped;
      this.emit({
        status: 'paused',
        currentBeat: clamped,
        progressPct: this.totalBeats > 0 ? Math.round((clamped / this.totalBeats) * 100) : 0,
        activeLineIndex: this.computeActiveLine(clamped),
      });
    }
  }

  private scheduleTone(
    ctx: AudioContext,
    freq: number,
    when: number,
    durSec: number,
    role: 'melody' | 'chord'
  ): void {
    if (!this.masterGain || durSec <= 0.02) return;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    filter.type = 'lowpass';
    if (role === 'chord') {
      osc.type = 'triangle';
      filter.frequency.setValueAtTime(1100, when);
      const peak = 0.065;
      const attack = Math.min(0.06, durSec * 0.25);
      const release = Math.min(0.18, durSec * 0.45);
      gain.gain.setValueAtTime(0.0001, when);
      gain.gain.linearRampToValueAtTime(peak, when + attack);
      gain.gain.setValueAtTime(peak * 0.72, Math.max(when + attack, when + durSec - release));
      gain.gain.exponentialRampToValueAtTime(0.0001, when + durSec);
    } else {
      const p = this.preset;
      if (p === 'music_box') {
        osc.type = 'sine';
        filter.frequency.setValueAtTime(3400, when);
      } else if (p === 'piano_soft') {
        osc.type = 'triangle';
        filter.frequency.setValueAtTime(2200, when);
      } else if (p === 'ukulele_bell') {
        osc.type = 'triangle';
        filter.frequency.setValueAtTime(2600, when);
      } else {
        osc.type = 'sine';
        filter.frequency.setValueAtTime(2000, when);
      }

      const peak = p === 'music_box' ? 0.22 : 0.28;
      const attack = 0.015;
      const release = Math.min(0.14, durSec * 0.35);
      gain.gain.setValueAtTime(0.0001, when);
      gain.gain.linearRampToValueAtTime(peak, when + attack);
      gain.gain.exponentialRampToValueAtTime(peak * 0.55, when + Math.min(0.18, durSec * 0.55));
      gain.gain.exponentialRampToValueAtTime(0.0001, when + durSec);

      // Gentle harmonic shimmer overtone on melody notes
      if (p === 'music_box' || p === 'ukulele_bell') {
        const over = ctx.createOscillator();
        const overGain = ctx.createGain();
        over.type = 'sine';
        over.frequency.setValueAtTime(freq * 2, when);
        overGain.gain.setValueAtTime(0.0001, when);
        overGain.gain.linearRampToValueAtTime(0.055, when + 0.012);
        overGain.gain.exponentialRampToValueAtTime(0.0001, when + Math.min(0.28, durSec));
        over.connect(overGain);
        overGain.connect(this.masterGain);
        over.start(when);
        over.stop(when + Math.min(0.32, durSec + 0.02));
        this.activeNodes.add(over);
        this.activeGainNodes.add(overGain);
        over.onended = () => {
          this.activeNodes.delete(over);
          this.activeGainNodes.delete(overGain);
        };
      }
    }

    osc.frequency.setValueAtTime(freq, when);
    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.masterGain);

    osc.start(when);
    osc.stop(when + durSec + 0.03);
    this.activeNodes.add(osc);
    this.activeGainNodes.add(gain);
    osc.onended = () => {
      this.activeNodes.delete(osc);
      this.activeGainNodes.delete(gain);
    };
  }

  public async play(
    song: MelodySong,
    opts: { tempoScale?: number; startBeat?: number; skipBusEvent?: boolean } = {}
  ): Promise<void> {
    if (!song || !Array.isArray(song.melody_notes) || song.melody_notes.length === 0) {
      this.emit({ error: 'Bài hát chưa có dữ liệu nốt nhạc hợp lệ.' });
      return;
    }

    // Coordinate with global audio engine so TTS/MP3 never overlap WebAudio melody
    zopaAudio.stopAll();
    const myGen = ++this.playGen;

    const ctx = this.ensureContext();
    if (!ctx) {
      this.emit({ error: 'Trình duyệt không hỗ trợ WebAudio API.' });
      return;
    }
    if (myGen !== this.playGen) return;

    this.clearTimersAndNodes();
    this.ensureMasterGain(ctx);

    this.activeSong = song;
    this.bpm = Number(song.bpm) > 0 ? Number(song.bpm) : 108;
    this.tempoScale =
      typeof opts.tempoScale === 'number' && Number.isFinite(opts.tempoScale)
        ? Math.max(0.6, Math.min(1.4, opts.tempoScale))
        : 1.0;

    const rawPreset = String(song.instrument_preset || 'marimba');
    this.preset =
      rawPreset === 'music_box' ||
      rawPreset === 'piano_soft' ||
      rawPreset === 'ukulele_bell'
        ? rawPreset
        : 'marimba';

    // Compile note timeline
    const compiledNotes: ScheduledNote[] = [];
    let cursor = 0;
    for (const [noteName, beats] of song.melody_notes) {
      const dur = Math.max(0.125, Number(beats) || 1);
      compiledNotes.push({
        freq: noteToFrequency(noteName),
        startBeat: cursor,
        durationBeats: dur,
      });
      cursor += dur;
    }
    this.noteEvents = compiledNotes;
    this.totalBeats = Math.max(cursor, Number(song.total_beats) || cursor);

    // Compile chord timeline
    this.chordEvents = (song.chords || []).map(([chName, stBeat, durBeats]) => ({
      freqs: chordToFrequencies(chName, 3),
      startBeat: Number(stBeat) || 0,
      durationBeats: Math.max(0.5, Number(durBeats) || 2),
    }));

    const startBeat = Math.max(0, Math.min(this.totalBeats, opts.startBeat ?? 0));
    const beatDur = this.getBeatDurationSec();
    this.startedAtCtxTime = ctx.currentTime + 0.04 - startBeat * beatDur;

    this.nextNoteIdx = this.noteEvents.findIndex((n) => n.startBeat + n.durationBeats > startBeat);
    if (this.nextNoteIdx < 0) this.nextNoteIdx = this.noteEvents.length;

    this.nextChordIdx = this.chordEvents.findIndex((c) => c.startBeat + c.durationBeats > startBeat);
    if (this.nextChordIdx < 0) this.nextChordIdx = this.chordEvents.length;

    zopaBus.setAudioPlaying(true);
    if (!opts.skipBusEvent) {
      zopaBus.emitEvent('music_listen', { songId: song.slug, title: song.title_en });
    }

    this.emit({
      status: 'playing',
      songSlug: song.slug,
      songTitle: song.title_vi || song.title_en,
      currentBeat: startBeat,
      totalBeats: this.totalBeats,
      progressPct: this.totalBeats > 0 ? Math.round((startBeat / this.totalBeats) * 100) : 0,
      activeLineIndex: this.computeActiveLine(startBeat),
      tempoScale: this.tempoScale,
      error: null,
    });

    const lookaheadSec = 0.18;

    const pump = () => {
      if (myGen !== this.playGen || !this.ctx || this.state.status !== 'playing') return;
      const now = this.ctx.currentTime;
      const bDur = this.getBeatDurationSec();

      while (this.nextNoteIdx < this.noteEvents.length) {
        const ev = this.noteEvents[this.nextNoteIdx];
        const when = this.startedAtCtxTime + ev.startBeat * bDur;
        if (when > now + lookaheadSec) break;
        if (ev.freq !== null && when >= now - 0.08) {
          this.scheduleTone(
            this.ctx,
            ev.freq,
            Math.max(now, when),
            Math.max(0.08, ev.durationBeats * bDur * 0.92),
            'melody'
          );
        }
        this.nextNoteIdx += 1;
      }

      while (this.nextChordIdx < this.chordEvents.length) {
        const ch = this.chordEvents[this.nextChordIdx];
        const when = this.startedAtCtxTime + ch.startBeat * bDur;
        if (when > now + lookaheadSec) break;
        if (when >= now - 0.08) {
          const playAt = Math.max(now, when);
          const chDur = Math.max(0.2, ch.durationBeats * bDur * 0.95);
          for (const f of ch.freqs) {
            this.scheduleTone(this.ctx, f, playAt, chDur, 'chord');
          }
        }
        this.nextChordIdx += 1;
      }
    };

    pump();
    this.schedulerTimer = window.setInterval(pump, 35);

    const tickFrame = () => {
      if (myGen !== this.playGen || !this.ctx || this.state.status !== 'playing') return;
      const bDur = this.getBeatDurationSec();
      const curBeat = Math.max(0, (this.ctx.currentTime - this.startedAtCtxTime) / bDur);
      if (curBeat >= this.totalBeats + 0.25) {
        this.stopInternal();
        return;
      }
      const clampedBeat = Math.min(this.totalBeats, curBeat);
      this.emit({
        currentBeat: clampedBeat,
        progressPct: this.totalBeats > 0 ? Math.min(100, Math.round((clampedBeat / this.totalBeats) * 100)) : 0,
        activeLineIndex: this.computeActiveLine(clampedBeat),
      });
      this.rafId = window.requestAnimationFrame(tickFrame);
    };
    this.rafId = window.requestAnimationFrame(tickFrame);
  }

  public playSingleNote(noteName: string, durationSec = 0.45): void {
    const freq = noteToFrequency(noteName);
    if (!freq) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    this.preset = 'marimba';
    this.scheduleTone(ctx, freq, ctx.currentTime + 0.005, durationSec, 'melody');
  }

  public dispose(): void {
    this.stopInternal();
    if (this.externalUnregister) {
      this.externalUnregister();
      this.externalUnregister = null;
    }
  }
}

export const melodyPlayer = new PolyphonicMelodyPlayer();
