import type React from 'react';

/** Lightweight WebAudio sound effect helper shared across learning studios. */
export function playGameSfx(
  enabled: boolean,
  kind: 'key' | 'hit' | 'combo' | 'miss' | 'victory',
  ctxRef: React.MutableRefObject<AudioContext | null>
): void {
  if (!enabled || typeof window === 'undefined') return;
  try {
    if (!ctxRef.current) {
      const Ctor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (Ctor) ctxRef.current = new Ctor();
    }
    const ctx = ctxRef.current;
    if (!ctx) return;
    if (ctx.state === 'suspended') {
      void ctx.resume().catch(() => {});
    }
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    const presets: Record<typeof kind, [number, number, number, OscillatorType, number]> = {
      key: [540, 640, 0.045, 'triangle', 0.04],
      hit: [523.25, 783.99, 0.14, 'sine', 0.08],
      combo: [659.25, 987.77, 0.18, 'triangle', 0.1],
      miss: [220, 140, 0.16, 'sawtooth', 0.07],
      victory: [523.25, 1046.5, 0.28, 'triangle', 0.11],
    };
    const [f0, f1, dur, wave, vol] = presets[kind];
    osc.type = wave;
    osc.frequency.setValueAtTime(f0, now);
    osc.frequency.exponentialRampToValueAtTime(Math.max(40, f1), now + dur);
    gain.gain.setValueAtTime(vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
    osc.start(now);
    osc.stop(now + dur + 0.02);
  } catch {
    // Ignore audio context errors
  }
}
