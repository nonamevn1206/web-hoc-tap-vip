import React, { useEffect, useRef, useState } from 'react';
import { Pause, Play, RotateCcw, Timer } from 'lucide-react';

const PRESET_MINUTES = [15, 25, 45] as const;

function playGentleChime(): void {
  try {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(587.33, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.18);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.55);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.6);
    window.setTimeout(() => void ctx.close().catch(() => {}), 700);
  } catch {
    // Ignore audio context block
  }
}

function formatClock(totalSeconds: number): string {
  const m = Math.floor(Math.max(0, totalSeconds) / 60);
  const s = Math.max(0, totalSeconds) % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export const FocusTimerPill: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [minutes, setMinutes] = useState<number>(25);
  const [remainingSec, setRemainingSec] = useState<number>(25 * 60);
  const [running, setRunning] = useState(false);
  const boxRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          setRunning(false);
          playGentleChime();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [running]);

  useEffect(() => {
    if (!open) return;
    const onOutside = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    window.addEventListener('mousedown', onOutside);
    return () => window.removeEventListener('mousedown', onOutside);
  }, [open]);

  const selectPreset = (m: number) => {
    setRunning(false);
    setMinutes(m);
    setRemainingSec(m * 60);
  };

  return (
    <div ref={boxRef} className="relative hidden lg:block">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        title="Đồng hồ tập trung Pomodoro (Offline 100%)"
        aria-label="Đồng hồ tập trung Pomodoro"
        className={`inline-flex h-8 items-center gap-1.5 rounded-full border px-2.5 text-xs font-bold transition-colors zopa-btn-press ${
          running
            ? 'border-emerald-400 bg-emerald-500/15 text-emerald-700 dark:border-emerald-500/50 dark:text-emerald-300'
            : 'border-slate-200/80 bg-white/75 text-[#52607D] hover:border-indigo-300 hover:bg-white hover:text-[#202C49] dark:border-slate-700/70 dark:bg-slate-800/75 dark:text-slate-300 dark:hover:text-white'
        }`}
      >
        <Timer className={`h-3.5 w-3.5 ${running ? 'animate-pulse' : ''}`} />
        <span className="font-mono text-[11px]">{formatClock(remainingSec)}</span>
      </button>

      {open && (
        <div className="absolute right-0 top-10 z-50 w-60 rounded-2xl border border-slate-200 bg-white/95 p-3.5 shadow-xl backdrop-blur-md dark:border-slate-700 dark:bg-slate-900/95">
          <div className="flex items-center justify-between text-xs font-extrabold text-slate-800 dark:text-slate-100">
            <span>Đồng hồ Tập trung</span>
            <span className="font-mono text-indigo-600 dark:text-indigo-400">{minutes}p</span>
          </div>
          <div className="my-2.5 text-center font-mono text-2xl font-black tracking-wider text-slate-900 dark:text-white">
            {formatClock(remainingSec)}
          </div>
          <div className="mb-2.5 flex justify-center gap-1.5">
            {PRESET_MINUTES.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => selectPreset(m)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                  minutes === m
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {m}p
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                if (remainingSec === 0) setRemainingSec(minutes * 60);
                setRunning((v) => !v);
              }}
              className="flex flex-1 items-center justify-center gap-1 rounded-xl bg-emerald-600 py-1.5 text-xs font-bold text-white hover:bg-emerald-500"
            >
              {running ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              <span>{running ? 'Tạm dừng' : 'Bắt đầu'}</span>
            </button>
            <button
              type="button"
              onClick={() => selectPreset(minutes)}
              aria-label="Đặt lại đồng hồ"
              className="rounded-xl border border-slate-200 bg-slate-50 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
