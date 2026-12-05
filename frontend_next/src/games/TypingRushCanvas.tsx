import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, Pause, Play, Rocket, Shield, Volume2 } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import { playGameSfx } from './WordOdysseyCanvas';

interface TypingSentence {
  sentence_en: string;
  meaning_vi: string;
  cefr?: string;
}

interface PooledParticle {
  active: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  maxLife: number;
  size: number;
  color: string;
}

interface HomingBeam {
  x: number;
  y: number;
  tx: number;
  ty: number;
  life: number;
}

export interface TypingRushCanvasProps {
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onBackToHub: () => void;
  onStatsUpdated?: () => void;
}

const FALLBACK_SENTENCES: TypingSentence[] = [
  { sentence_en: 'I drink warm milk every morning.', meaning_vi: 'Tôi uống sữa ấm mỗi sáng.', cefr: 'A1' },
  { sentence_en: 'She walks to school with her friend.', meaning_vi: 'Cô ấy đi bộ tới trường cùng bạn.', cefr: 'A1' },
  { sentence_en: 'Consistent practice builds lasting fluency.', meaning_vi: 'Luyện tập đều đặn xây dựng sự trôi chảy bền vững.', cefr: 'B2' },
];

const POOL_SIZE = 64;

function drawStarfighter(ctx: CanvasRenderingContext2D, x: number, y: number, ts: number, shields: number, practiceMode: boolean, reducedMotion: boolean) {
  ctx.save();
  ctx.translate(x, y);

  // Shield aura
  if (practiceMode || shields > 0) {
    ctx.strokeStyle = practiceMode ? 'rgba(52, 211, 153, 0.35)' : 'rgba(56, 189, 248, 0.35)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(4, 0, 42, -Math.PI * 0.45, Math.PI * 0.45);
    ctx.stroke();
  }

  // Twin thruster glow
  const flame = reducedMotion ? 14 : 12 + Math.sin(ts * 0.03) * 6;
  ctx.fillStyle = 'rgba(56, 189, 248, 0.85)';
  ctx.beginPath();
  ctx.moveTo(-26, -11);
  ctx.lineTo(-26 - flame, -7);
  ctx.lineTo(-26, -3);
  ctx.moveTo(-26, 3);
  ctx.lineTo(-26 - flame, 7);
  ctx.lineTo(-26, 11);
  ctx.fill();

  // Wings
  ctx.fillStyle = '#0369a1';
  ctx.strokeStyle = '#7dd3fc';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(14, 0);
  ctx.lineTo(-24, -26);
  ctx.lineTo(-14, -6);
  ctx.lineTo(-14, 6);
  ctx.lineTo(-24, 26);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Fuselage
  ctx.fillStyle = '#0ea5e9';
  ctx.beginPath();
  ctx.moveTo(32, 0);
  ctx.lineTo(-16, -12);
  ctx.lineTo(-24, 0);
  ctx.lineTo(-16, 12);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Cockpit glass
  ctx.fillStyle = '#e0f2fe';
  ctx.beginPath();
  ctx.ellipse(6, 0, 10, 4.5, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

function drawEnemyFighter(ctx: CanvasRenderingContext2D, x: number, y: number, ts: number, reducedMotion: boolean) {
  const hover = reducedMotion ? 0 : Math.sin(ts * 0.005) * 4;
  ctx.save();
  ctx.translate(x, y + hover);

  // Target Lock Brackets
  const br = 36;
  ctx.strokeStyle = 'rgba(251, 191, 36, 0.85)';
  ctx.lineWidth = 2;
  const corners = [
    [-br, -br, 1, 1],
    [br, -br, -1, 1],
    [-br, br, 1, -1],
    [br, br, -1, -1],
  ];
  for (const [cx, cy, sx, sy] of corners) {
    ctx.beginPath();
    ctx.moveTo(cx + sx * 10, cy);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx, cy + sy * 10);
    ctx.stroke();
  }

  // Interceptor Wings
  ctx.fillStyle = '#9f1239';
  ctx.strokeStyle = '#fda4af';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.moveTo(-26, 0);
  ctx.lineTo(18, -24);
  ctx.lineTo(10, -7);
  ctx.lineTo(24, 0);
  ctx.lineTo(10, 7);
  ctx.lineTo(18, 24);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Core reactor
  ctx.fillStyle = '#fb7185';
  ctx.beginPath();
  ctx.arc(-4, 0, 8, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#fef08a';
  ctx.beginPath();
  ctx.arc(-4, 0, 3.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
  return y + hover;
}

export const TypingRushCanvas: React.FC<TypingRushCanvasProps> = ({
  cefr,
  accent,
  sfxEnabled,
  reducedMotion,
  onBackToHub,
  onStatsUpdated,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const mobileInputRef = useRef<HTMLInputElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const mobileComposingRef = useRef(false);

  const [sentences, setSentences] = useState<TypingSentence[]>([]);
  const [loading, setLoading] = useState(true);
  const [practiceMode, setPracticeMode] = useState(false);
  const [paused, setPaused] = useState(false);
  const [fps, setFps] = useState(0);

  const [idx, setIdx] = useState(0);
  const [typed, setTyped] = useState('');
  const [shields, setShields] = useState(3);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [wpm, setWpm] = useState(0);
  const [accuracy, setAccuracy] = useState(100);
  const [finished, setFinished] = useState<'won' | 'lost' | null>(null);
  const [mobileDraft, setMobileDraft] = useState('');

  // Pre-allocated pooled particles (M-048)
  const particlePoolRef = useRef<PooledParticle[]>(
    Array.from({ length: POOL_SIZE }, () => ({
      active: false,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      life: 0,
      maxLife: 0.4,
      size: 3,
      color: '#38bdf8',
    }))
  );
  const beamsRef = useRef<HomingBeam[]>([]);

  const simRef = useRef({
    idx: 0,
    typed: '',
    shields: 3,
    score: 0,
    combo: 0,
    maxCombo: 0,
    totalChars: 0,
    correctChars: 0,
    mistakes: 0,
    enemyX: 660,
    enemyY: 125,
    finished: false,
    practiceMode: false,
    paused: false,
    startTs: Date.now(),
  });
  const sentencesRef = useRef<TypingSentence[]>([]);

  useEffect(() => {
    simRef.current.practiceMode = practiceMode;
  }, [practiceMode]);

  useEffect(() => {
    simRef.current.paused = paused;
  }, [paused]);

  const spawnPooledBurst = useCallback(
    (x: number, y: number, count: number, color: string) => {
      const pool = particlePoolRef.current;
      const limit = reducedMotion ? Math.min(4, count) : count;
      let spawned = 0;
      for (let i = 0; i < pool.length && spawned < limit; i += 1) {
        if (!pool[i].active) {
          const ang = Math.random() * Math.PI * 2;
          const spd = 60 + Math.random() * 190;
          pool[i].active = true;
          pool[i].x = x;
          pool[i].y = y;
          pool[i].vx = Math.cos(ang) * spd;
          pool[i].vy = Math.sin(ang) * spd;
          pool[i].maxLife = 0.35 + Math.random() * 0.25;
          pool[i].life = pool[i].maxLife;
          pool[i].size = 2.5 + Math.random() * 3;
          pool[i].color = color;
          spawned += 1;
        }
      }
    },
    [reducedMotion]
  );

  const focusCanvasDirect = useCallback(() => {
    const act = document.activeElement as HTMLElement | null;
    if (act && act !== canvasRef.current && typeof act.blur === 'function') {
      act.blur();
    }
    canvasRef.current?.focus({ preventScroll: true });
  }, []);

  const loadRound = useCallback(async () => {
    setLoading(true);
    let list: TypingSentence[] = [];
    try {
      const res = await apiGet<{ items?: TypingSentence[] }>(
        `/api/games/sentences?cefr=${encodeURIComponent(cefr)}&limit=15`
      );
      list = Array.isArray(res?.items) ? res.items : [];
    } catch {
      list = [];
    }
    if (!list.length) list = FALLBACK_SENTENCES;
    sentencesRef.current = list;
    setSentences(list);
    particlePoolRef.current.forEach((p) => {
      p.active = false;
    });
    beamsRef.current = [];
    simRef.current = {
      idx: 0,
      typed: '',
      shields: 3,
      score: 0,
      combo: 0,
      maxCombo: 0,
      totalChars: 0,
      correctChars: 0,
      mistakes: 0,
      enemyX: 660,
      enemyY: 125,
      finished: false,
      practiceMode,
      paused: false,
      startTs: Date.now(),
    };
    setIdx(0);
    setTyped('');
    setShields(3);
    setScore(0);
    setCombo(0);
    setMaxCombo(0);
    setWpm(0);
    setAccuracy(100);
    setFinished(null);
    setPaused(false);
    setLoading(false);
    window.setTimeout(focusCanvasDirect, 40);
  }, [cefr, focusCanvasDirect, practiceMode]);

  useEffect(() => {
    void loadRound();
    return () => zopaAudio.stopAll();
  }, [loadRound]);

  const syncHudFromSim = useCallback(() => {
    const s = simRef.current;
    const mins = Math.max(0.05, (Date.now() - s.startTs) / 60000);
    const nextWpm = Math.round(s.correctChars / 5 / mins);
    const nextAcc = s.totalChars
      ? Math.max(0, Math.round(((s.totalChars - s.mistakes) / s.totalChars) * 100))
      : 100;
    setIdx(s.idx);
    setTyped(s.typed);
    setShields(s.shields);
    setScore(s.score);
    setCombo(s.combo);
    setMaxCombo(s.maxCombo);
    setWpm(nextWpm);
    setAccuracy(nextAcc);
  }, []);

  const finishGame = useCallback(
    (won: boolean) => {
      const s = simRef.current;
      if (s.finished) return;
      s.finished = true;
      const mins = Math.max(0.05, (Date.now() - s.startTs) / 60000);
      const finalWpm = Math.round(s.correctChars / 5 / mins);
      const finalAcc = s.totalChars
        ? Math.max(0, Math.round(((s.totalChars - s.mistakes) / s.totalChars) * 100))
        : 100;
      setWpm(finalWpm);
      setAccuracy(finalAcc);
      setFinished(won ? 'won' : 'lost');
      playGameSfx(sfxEnabled, won ? 'victory' : 'miss', audioCtxRef);
      zopaBus.emitEvent(won ? 'game_win' : 'answer_incorrect', {
        gameId: 'typing_rush',
        score: Math.max(0, Math.round(s.score)),
        wpm: finalWpm,
      });

      void apiPut('/api/games/save/typing_rush', {
        state: { lastWpm: finalWpm, lastAcc: finalAcc, cefr },
        high_score: Math.max(0, Math.round(s.score)),
      }).catch(() => {});

      void apiPost('/api/games/complete', {
        mode: 'typing_rush',
        cefr,
        score: Math.max(0, Math.round(s.score)),
        correct: Math.max(0, s.idx),
        total: Math.max(1, sentencesRef.current.length),
        max_combo: s.maxCombo,
        duration_sec: Math.max(5, Math.round((Date.now() - s.startTs) / 1000)),
      })
        .then(() => onStatsUpdated?.())
        .catch(() => {});
    },
    [cefr, onStatsUpdated, sfxEnabled]
  );

  const processChar = useCallback(
    (ch: string) => {
      const s = simRef.current;
      if (s.finished || s.paused) return;
      const target = sentencesRef.current[s.idx]?.sentence_en || '';
      if (!target) return;

      s.totalChars += 1;
      const expected = target[s.typed.length];
      if (ch === expected) {
        s.typed += ch;
        s.correctChars += 1;
        s.combo += 1;
        s.maxCombo = Math.max(s.maxCombo, s.combo);
        s.score += 5 + Math.min(20, s.combo);
        beamsRef.current.push({ x: 118, y: 125, tx: s.enemyX - 24, ty: s.enemyY, life: 0.14 });
        spawnPooledBurst(s.enemyX - 18, s.enemyY, 6, '#38bdf8');
        playGameSfx(sfxEnabled, 'key', audioCtxRef);

        if (s.typed === target) {
          s.score += 50;
          spawnPooledBurst(s.enemyX, s.enemyY, 22, '#fbbf24');
          zopaBus.emitEvent('answer_correct', { gameId: 'typing_rush', combo: s.combo });
          void zopaAudio.playTts(target, accent, 1.0);
          playGameSfx(sfxEnabled, 'hit', audioCtxRef);
          s.idx += 1;
          s.typed = '';
          s.enemyX = 670;
          if (s.idx >= sentencesRef.current.length) {
            syncHudFromSim();
            finishGame(true);
            return;
          }
        }
      } else {
        s.mistakes += 1;
        s.combo = 0;
        playGameSfx(sfxEnabled, 'miss', audioCtxRef);
      }
      syncHudFromSim();
    },
    [accent, finishGame, sfxEnabled, spawnPooledBurst, syncHudFromSim]
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.isComposing || e.key === 'Process') return;
      if (e.key === 'Escape') {
        e.preventDefault();
        setPaused((p) => !p);
        return;
      }
      const activeEl = document.activeElement;
      if (activeEl === mobileInputRef.current) return;
      const tag = (activeEl?.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === 'Backspace') {
        e.preventDefault();
        const s = simRef.current;
        if (s.typed.length > 0 && !s.finished && !s.paused) {
          s.typed = s.typed.slice(0, -1);
          syncHudFromSim();
        }
        return;
      }
      if (e.key.length === 1) {
        e.preventDefault();
        processChar(e.key);
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [processChar, syncHudFromSim]);

  // Parallax Nebula + Starfighter + Pooled Particle Render Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || loading) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const farStars = Array.from({ length: 40 }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      s: 1.1,
      v: 20 + Math.random() * 20,
      a: 0.45,
    }));
    const nearStars = Array.from({ length: 28 }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      s: 2.2,
      v: 65 + Math.random() * 55,
      a: 0.85,
    }));

    const onBlur = () => setPaused(true);
    const onVis = () => {
      if (document.hidden) setPaused(true);
    };
    window.addEventListener('blur', onBlur);
    document.addEventListener('visibilitychange', onVis);

    let rafId = 0;
    let lastTs = performance.now();
    let fpsFrames = 0;
    let fpsAnchor = lastTs;

    const frame = (ts: number) => {
      const rawDt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;
      fpsFrames += 1;
      if (ts - fpsAnchor >= 500) {
        setFps(Math.round((fpsFrames * 1000) / (ts - fpsAnchor)));
        fpsFrames = 0;
        fpsAnchor = ts;
      }

      const s = simRef.current;
      const w = canvas.width;
      const h = canvas.height;

      if (!s.paused) {
        const dt = reducedMotion ? rawDt * 0.25 : rawDt;
        for (const layer of [farStars, nearStars]) {
          layer.forEach((st) => {
            st.x -= st.v * dt;
            if (st.x < 0) {
              st.x = w;
              st.y = Math.random() * h;
            }
          });
        }
        beamsRef.current = beamsRef.current.filter((b) => {
          b.life -= dt;
          return b.life > 0;
        });
        particlePoolRef.current.forEach((p) => {
          if (!p.active) return;
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.life -= dt;
          if (p.life <= 0) p.active = false;
        });

        if (!s.finished && !s.practiceMode) {
          s.enemyX -= 22 * dt;
          if (s.enemyX <= 145) {
            s.shields -= 1;
            s.enemyX = 670;
            spawnPooledBurst(118, h / 2, 16, '#fb7185');
            playGameSfx(sfxEnabled, 'miss', audioCtxRef);
            if (s.shields <= 0) {
              syncHudFromSim();
              finishGame(false);
            } else {
              syncHudFromSim();
            }
          }
        }
      }

      // Deep space gradient
      const sky = ctx.createLinearGradient(0, 0, w, h);
      sky.addColorStop(0, '#030712');
      sky.addColorStop(0.55, '#0f172a');
      sky.addColorStop(1, '#1e1b4b');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Nebula clouds
      const neb1 = ctx.createRadialGradient(w * 0.72, h * 0.32, 10, w * 0.72, h * 0.32, 175);
      neb1.addColorStop(0, 'rgba(99, 102, 241, 0.24)');
      neb1.addColorStop(1, 'rgba(99, 102, 241, 0)');
      ctx.fillStyle = neb1;
      ctx.fillRect(0, 0, w, h);

      const neb2 = ctx.createRadialGradient(w * 0.28, h * 0.72, 10, w * 0.28, h * 0.72, 145);
      neb2.addColorStop(0, 'rgba(14, 165, 233, 0.18)');
      neb2.addColorStop(1, 'rgba(14, 165, 233, 0)');
      ctx.fillStyle = neb2;
      ctx.fillRect(0, 0, w, h);

      // Distant ringed planet
      ctx.save();
      ctx.fillStyle = 'rgba(51, 65, 85, 0.55)';
      ctx.beginPath();
      ctx.arc(w * 0.82, 54, 24, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.35)';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.ellipse(w * 0.82, 54, 42, 9, -0.22, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();

      // Parallax stars
      for (const layer of [farStars, nearStars]) {
        layer.forEach((st) => {
          ctx.globalAlpha = st.a;
          ctx.fillStyle = '#e0f2fe';
          ctx.fillRect(st.x, st.y, st.s, st.s);
        });
      }
      ctx.globalAlpha = 1;

      // Player Starfighter
      drawStarfighter(ctx, 88, h / 2, ts, s.shields, s.practiceMode, reducedMotion);

      // Enemy Fighter + word banner
      if (!s.finished) {
        const ey = drawEnemyFighter(ctx, s.enemyX, h / 2, ts, reducedMotion);
        s.enemyY = ey;

        const curSentence = sentencesRef.current[s.idx]?.sentence_en || '';
        const rem = curSentence.slice(s.typed.length, s.typed.length + 18);
        const label = rem || 'CLEAR!';
        ctx.font = 'bold 13px monospace';
        const lw = ctx.measureText(label).width + 16;
        ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
        ctx.strokeStyle = 'rgba(251, 191, 36, 0.65)';
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.roundRect(s.enemyX - lw / 2, ey - 60, lw, 22, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = '#fef3c7';
        ctx.textAlign = 'center';
        ctx.fillText(label, s.enemyX, ey - 45);
      }

      // Homing Plasma Beams
      beamsRef.current.forEach((b) => {
        ctx.save();
        ctx.strokeStyle = '#38bdf8';
        ctx.lineWidth = 4;
        ctx.shadowBlur = 10;
        ctx.shadowColor = '#38bdf8';
        ctx.beginPath();
        ctx.moveTo(b.x, b.y);
        ctx.lineTo(b.tx, b.ty);
        ctx.stroke();
        ctx.restore();
      });

      // Pooled Particles (M-048)
      particlePoolRef.current.forEach((p) => {
        if (!p.active) return;
        ctx.globalAlpha = Math.max(0, p.life / p.maxLife);
        ctx.fillStyle = p.color;
        ctx.fillRect(p.x, p.y, p.size, p.size);
      });
      ctx.globalAlpha = 1;

      if (s.paused) {
        ctx.fillStyle = 'rgba(2,6,23,0.72)';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 22px system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG — BẤM ESC ĐỂ TIẾP TỤC', w / 2, h / 2);
      }

      rafId = window.requestAnimationFrame(frame);
    };

    rafId = window.requestAnimationFrame(frame);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('blur', onBlur);
      document.removeEventListener('visibilitychange', onVis);
    };
  }, [finishGame, loading, reducedMotion, sfxEnabled, spawnPooledBurst, syncHudFromSim]);

  const currentSentence = sentences[idx];
  const targetText = currentSentence?.sentence_en || '';

  return (
    <div className="space-y-4">
      <div className="zopa-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-xs font-bold"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Game Hub
          </button>
          <div>
            <div className="text-[11px] font-mono uppercase tracking-wider text-sky-600 dark:text-sky-400 font-bold">
              STARFIGHTER SENTENCE RUNNER • CEFR {cefr}
            </div>
            <h2 className="text-lg font-extrabold">Typing Rush Starfighter</h2>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {fps > 0 && (
            <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-mono text-[11px] font-bold">
              {fps} fps
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              setPracticeMode((p) => !p);
              focusCanvasDirect();
            }}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold ${
              practiceMode
                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                : 'bg-sky-500/15 text-sky-600 dark:text-sky-400'
            }`}
          >
            <Shield className="w-3.5 h-3.5" />
            {practiceMode ? 'Practice (Vô hạn khiên)' : 'Challenge (3 Khiên)'}
          </button>
          <button
            type="button"
            onClick={() => {
              setPaused((p) => !p);
              focusCanvasDirect();
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 text-xs font-bold"
          >
            {paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {paused ? 'Tiếp tục' : 'Tạm dừng'}
          </button>
        </div>
      </div>

      <div className="zopa-card p-4 sm:p-5 space-y-4">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
          <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[10px] font-mono text-slate-500">ĐIỂM</div>
            <div className="text-lg font-extrabold text-indigo-600 dark:text-indigo-400">{score}</div>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[10px] font-mono text-slate-500">TỐC ĐỘ</div>
            <div className="text-lg font-extrabold text-sky-600 dark:text-sky-400">{wpm} WPM</div>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[10px] font-mono text-slate-500">CHÍNH XÁC</div>
            <div className="text-lg font-extrabold text-emerald-600 dark:text-emerald-400">
              {accuracy}%
            </div>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[10px] font-mono text-slate-500">KHIÊN &amp; COMBO</div>
            <div className="text-lg font-extrabold text-amber-500 inline-flex items-center justify-center gap-1">
              {practiceMode ? (
                <span>∞</span>
              ) : (
                Array.from({ length: Math.max(0, shields) }).map((_, si) => (
                  <Shield key={si} className="w-4 h-4 text-sky-500 fill-sky-500/30" />
                ))
              )}
              <span className="ml-1">x{combo}</span>
            </div>
          </div>
        </div>

        <div className="rounded-2xl overflow-hidden bg-slate-950 border border-slate-800">
          <canvas
            ref={canvasRef}
            width={760}
            height={250}
            tabIndex={0}
            onClick={focusCanvasDirect}
            className="w-full h-auto block focus:outline-none focus:ring-2 focus:ring-sky-400 cursor-pointer"
          />
        </div>

        {finished ? (
          <div className="p-5 rounded-2xl bg-slate-50 dark:bg-slate-800/70 text-center space-y-3">
            <div className="text-2xl font-extrabold">
              {finished === 'won' ? '🚀 Hoàn thành nhiệm vụ Starfighter!' : '💥 Hết khiên bảo vệ!'}
            </div>
            <div className="text-sm font-semibold">
              Điểm: {score} • Tốc độ: {wpm} WPM • Chính xác: {accuracy}% • Combo max: x{maxCombo}
            </div>
            <div className="flex justify-center gap-2">
              <button
                type="button"
                onClick={() => void loadRound()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
              >
                <Rocket className="w-3.5 h-3.5" />
                Chơi lại ngay
              </button>
              <button
                type="button"
                onClick={onBackToHub}
                className="px-4 py-2 rounded-xl bg-slate-200 dark:bg-slate-700 text-xs font-bold"
              >
                Về Game Hub
              </button>
            </div>
          </div>
        ) : (
          <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-indigo-500/20 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
                Câu {Math.min(idx + 1, sentences.length)}/{sentences.length} (
                {currentSentence?.cefr || cefr})
              </span>
              <span className="font-semibold text-slate-700 dark:text-slate-200">
                🇻🇳 {currentSentence?.meaning_vi}
              </span>
              <button
                type="button"
                onClick={() => {
                  void zopaAudio.playTts(targetText, accent, 1.0);
                  focusCanvasDirect();
                }}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-bold"
              >
                <Volume2 className="w-3.5 h-3.5" />
                Nghe câu
              </button>
            </div>

            <div className="font-mono text-lg sm:text-xl tracking-wide leading-relaxed break-words select-none">
              <span className="text-emerald-600 dark:text-emerald-400 font-extrabold">
                {targetText.slice(0, typed.length)}
              </span>
              <span className="bg-sky-500 text-white px-0.5 rounded">
                {targetText.slice(typed.length, typed.length + 1) || ' '}
              </span>
              <span className="text-slate-400">{targetText.slice(typed.length + 1)}</span>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <input
                ref={mobileInputRef}
                type="text"
                value={mobileDraft}
                autoComplete="off"
                spellCheck={false}
                placeholder="Gõ trực tiếp bàn phím vật lý ngay (hoặc nhập trên điện thoại tại đây)..."
                onCompositionStart={() => {
                  mobileComposingRef.current = true;
                }}
                onCompositionEnd={(e) => {
                  mobileComposingRef.current = false;
                  const v = e.currentTarget.value;
                  if (v) {
                    for (const ch of v) processChar(ch);
                  }
                  setMobileDraft('');
                }}
                onChange={(e) => {
                  const v = e.target.value;
                  if (mobileComposingRef.current) {
                    setMobileDraft(v);
                    return;
                  }
                  if (v) {
                    for (const ch of v) processChar(ch);
                  }
                  setMobileDraft('');
                }}
                className="flex-1 min-w-[220px] rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-mono"
              />
              <span className="text-[11px] text-slate-500">
                Backspace để sửa • Esc để tạm dừng
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default TypingRushCanvas;
