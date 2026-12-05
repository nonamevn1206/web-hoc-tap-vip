import React, { useEffect, useRef, useState } from 'react';
import { melodyPlayer } from '../lib/melodyPlayer';
import type { MediaAdapterKind } from '../lib/mediaController';

interface AudioAnalyserHandle {
  ctx: AudioContext;
  analyser: AnalyserNode;
  buf: Uint8Array<ArrayBuffer>;
}

const ELEMENT_ANALYSERS = new WeakMap<HTMLAudioElement, AudioAnalyserHandle>();

function getOrCreateAudioAnalyser(audio: HTMLAudioElement): AudioAnalyserHandle | null {
  const existing = ELEMENT_ANALYSERS.get(audio);
  if (existing) {
    if (existing.ctx.state === 'suspended') {
      void existing.ctx.resume().catch(() => {});
    }
    return existing;
  }
  if (typeof window === 'undefined') return null;
  try {
    const srcAttr = audio.currentSrc || audio.src || '';
    if (srcAttr.startsWith('http') && !srcAttr.startsWith(window.location.origin)) {
      return null;
    }
    const Ctx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return null;
    const ctx = new Ctx();
    const srcNode = ctx.createMediaElementSource(audio);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 128;
    analyser.smoothingTimeConstant = 0.78;
    srcNode.connect(analyser);
    analyser.connect(ctx.destination);
    const handle: AudioAnalyserHandle = {
      ctx,
      analyser,
      buf: new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount)),
    };
    ELEMENT_ANALYSERS.set(audio, handle);
    return handle;
  } catch {
    return null;
  }
}

export interface LiquidAudioVisualizerProps {
  adapter: MediaAdapterKind;
  isPlaying: boolean;
  audioElement?: HTMLAudioElement | null;
  reducedMotion?: boolean;
}

const BAND_COUNT = 16;
const ZERO_BANDS = Array<number>(BAND_COUNT).fill(0);

/**
 * Liquid Glass Audio Visualizer driven strictly by real WebAudio AnalyserNode FFT bins.
 * Never fabricates fake frequency motion for cross-origin YouTube IFrame streams.
 */
export const LiquidAudioVisualizer: React.FC<LiquidAudioVisualizerProps> = ({
  adapter,
  isPlaying,
  audioElement = null,
  reducedMotion = false,
}) => {
  const [bands, setBands] = useState<number[]>(ZERO_BANDS);
  const [fftSupported, setFftSupported] = useState(adapter === 'webaudio');
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (adapter === 'youtube' || adapter === 'neural') {
      setFftSupported(false);
      setBands(ZERO_BANDS);
      return;
    }

    if (adapter === 'webaudio') {
      setFftSupported(true);
    } else if (adapter === 'vinyl' && audioElement) {
      const h = getOrCreateAudioAnalyser(audioElement);
      setFftSupported(Boolean(h));
      if (!h) {
        setBands(ZERO_BANDS);
        return;
      }
    } else {
      setFftSupported(false);
      setBands(ZERO_BANDS);
      return;
    }

    if (!isPlaying) {
      setBands(ZERO_BANDS);
      return;
    }

    let cancelled = false;
    const step = () => {
      if (cancelled) return;
      let next: number[] | null = null;
      if (adapter === 'webaudio') {
        next = melodyPlayer.getFrequencyBands(BAND_COUNT);
      } else if (adapter === 'vinyl' && audioElement) {
        const h = ELEMENT_ANALYSERS.get(audioElement);
        if (h) {
          h.analyser.getByteFrequencyData(h.buf);
          const useful = Math.max(BAND_COUNT, Math.floor(h.buf.length * 0.65));
          const span = useful / BAND_COUNT;
          next = [];
          for (let i = 0; i < BAND_COUNT; i++) {
            const s = Math.floor(i * span);
            const e = Math.max(s + 1, Math.min(h.buf.length, Math.floor((i + 1) * span)));
            let acc = 0;
            for (let j = s; j < e; j++) acc += h.buf[j];
            next.push(Math.min(1, acc / ((e - s) * 255)));
          }
        }
      }
      setBands(next || ZERO_BANDS);
      rafRef.current = window.requestAnimationFrame(step);
    };

    rafRef.current = window.requestAnimationFrame(step);
    return () => {
      cancelled = true;
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [adapter, isPlaying, audioElement]);

  if (!fftSupported) {
    return (
      <div
        data-liquid-visualizer="unsupported-cross-origin"
        className="flex items-center justify-between gap-2 rounded-xl border border-white/15 bg-white/5 px-3 py-1.5 text-[10px] font-medium text-white/75 backdrop-blur-md"
      >
        <span className="truncate">
          Audio Visualizer: YouTube / TTS không xuất luồng FFT cross-origin (chỉ chạy FFT thật cho WebAudio &amp; Audio nội bộ)
        </span>
      </div>
    );
  }

  return (
    <div
      data-liquid-visualizer="live-fft"
      aria-label="Bộ hiển thị phổ âm thanh WebAudio thời gian thực"
      className="flex h-11 items-end gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3 py-2 backdrop-blur-md shadow-inner"
    >
      {bands.map((v, idx) => {
        const energy = Math.max(0.08, Math.min(1, v));
        const heightPct = Math.round(energy * 100);
        return (
          <div
            key={idx}
            style={{
              height: `${heightPct}%`,
              opacity: 0.42 + energy * 0.58,
              boxShadow: energy > 0.35 ? `0 0 ${Math.round(energy * 14)}px rgba(56, 189, 248, 0.72)` : 'none',
            }}
            className={`flex-1 rounded-md border border-white/40 bg-gradient-to-t from-sky-400/70 via-cyan-300/80 to-white/95 ${
              reducedMotion ? '' : 'transition-[height,opacity] duration-75'
            }`}
          />
        );
      })}
    </div>
  );
};
export default LiquidAudioVisualizer;
