import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, CheckCircle2, GripVertical, Pause, Play, RotateCcw, Volume2 } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import { playGameSfx } from './WordOdysseyCanvas';

interface SentenceBuilderItem {
  id: number | string;
  sentence_en: string;
  meaning_vi: string;
  tokens: string[];
  answer_tokens: string[];
  grammar_note_vi: string;
  topic: string;
  cefr: string;
}

interface PoolToken {
  id: string;
  text: string;
  used: boolean;
}

interface DustParticle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  color: string;
}

export interface SentenceArchitectGameProps {
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onBackToHub: () => void;
  onStatsUpdated?: () => void;
}

function normalizeEquivalentSentence(raw: string): string {
  let s = raw
    .toLowerCase()
    .replace(/[’']/g, "'")
    .replace(/\s+([.,!?;:])/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
  const contractions: Array<[RegExp, string]> = [
    [/\bi'm\b/g, 'i am'],
    [/\byou're\b/g, 'you are'],
    [/\bwe're\b/g, 'we are'],
    [/\bthey're\b/g, 'they are'],
    [/\bhe's\b/g, 'he is'],
    [/\bshe's\b/g, 'she is'],
    [/\bit's\b/g, 'it is'],
    [/\bdon't\b/g, 'do not'],
    [/\bdoesn't\b/g, 'does not'],
    [/\bdidn't\b/g, 'did not'],
    [/\bcan't\b/g, 'cannot'],
    [/\bwon't\b/g, 'will not'],
    [/\bisn't\b/g, 'is not'],
    [/\baren't\b/g, 'are not'],
    [/\bwasn't\b/g, 'was not'],
    [/\bweren't\b/g, 'were not'],
    [/\bhaven't\b/g, 'have not'],
    [/\bhasn't\b/g, 'has not'],
    [/\bi've\b/g, 'i have'],
    [/\bi'll\b/g, 'i will'],
    [/\blet's\b/g, 'let us'],
  ];
  for (const [re, rep] of contractions) {
    s = s.replace(re, rep);
  }
  return s.replace(/[.!?]+$/g, '').trim();
}

function drawExplorerCharacter(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  walking: boolean,
  phase: number,
  celebrating: boolean
) {
  const step = walking ? Math.sin(phase * 14) : 0;
  const bob = walking ? Math.abs(step) * -3.5 : celebrating ? Math.abs(Math.sin(phase * 6)) * -6 : Math.sin(phase * 2.5) * 1.2;

  ctx.save();
  ctx.translate(x, y);

  // Shadow
  ctx.fillStyle = 'rgba(2, 6, 23, 0.45)';
  ctx.beginPath();
  ctx.ellipse(0, 2, 12, 4, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.translate(0, bob);

  // Legs
  ctx.fillStyle = '#1e293b';
  ctx.fillRect(-6, -10 + step * 3, 4.5, 10);
  ctx.fillRect(1.5, -10 - step * 3, 4.5, 10);

  // Backpack
  ctx.fillStyle = '#b45309';
  ctx.beginPath();
  ctx.roundRect(-13, -27, 7, 15, 3);
  ctx.fill();

  // Jacket
  ctx.fillStyle = '#0ea5e9';
  ctx.beginPath();
  ctx.roundRect(-8, -28, 16, 19, 5);
  ctx.fill();

  // Scarf
  ctx.fillStyle = '#f59e0b';
  ctx.fillRect(-7, -28, 14, 4);

  // Head
  ctx.fillStyle = '#fde68a';
  ctx.beginPath();
  ctx.arc(0, -35, 8.5, 0, Math.PI * 2);
  ctx.fill();

  // Explorer cap
  ctx.fillStyle = '#4f46e5';
  ctx.beginPath();
  ctx.arc(0, -38, 9, Math.PI, 0);
  ctx.fill();
  ctx.fillRect(0, -38, 12, 3);

  // Eye
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(3, -36, 2.5, 3);

  // Lantern in hand
  ctx.strokeStyle = '#cbd5e1';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(8, -18);
  ctx.lineTo(13, -18);
  ctx.stroke();
  ctx.fillStyle = '#fbbf24';
  ctx.beginPath();
  ctx.arc(13, -14, 3.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

export const SentenceArchitectGame: React.FC<SentenceArchitectGameProps> = ({
  cefr,
  accent,
  sfxEnabled,
  reducedMotion,
  onBackToHub,
  onStatsUpdated,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [items, setItems] = useState<SentenceBuilderItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [idx, setIdx] = useState(0);
  const [pool, setPool] = useState<PoolToken[]>([]);
  const [placed, setPlaced] = useState<PoolToken[]>([]);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [typedInput, setTypedInput] = useState('');
  const [checked, setChecked] = useState<{ ok: boolean } | null>(null);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [paused, setPaused] = useState(false);
  const [fps, setFps] = useState(0);

  // M-052 level geometry state refs
  const totalSegmentsRef = useRef(5);
  const lockedSegmentsRef = useRef(0);
  const segmentDropsRef = useRef<number[]>([]); // 0 = hovering above, 1 = locked in chasm bridge
  const heroCrossTargetRef = useRef(0);
  const particlesRef = useRef<DustParticle[]>([]);
  const pausedRef = useRef(false);
  const startTsRef = useRef(Date.now());

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  const spawnBridgeDust = useCallback(
    (x: number, y: number, color: string) => {
      const count = reducedMotion ? 3 : 10;
      for (let i = 0; i < count; i += 1) {
        particlesRef.current.push({
          x,
          y,
          vx: (Math.random() - 0.5) * 90,
          vy: -25 - Math.random() * 65,
          life: 0.55,
          color,
        });
      }
    },
    [reducedMotion]
  );

  const initItem = useCallback((item: SentenceBuilderItem | undefined, index: number) => {
    if (!item) return;
    const toks = item.tokens || [];
    setPool(toks.map((t, i) => ({ id: `${index}_${i}`, text: t, used: false })));
    setPlaced([]);
    setDragIdx(null);
    setTypedInput('');
    setChecked(null);
    const segCount = Math.max(3, item.answer_tokens?.length || toks.length || 5);
    totalSegmentsRef.current = segCount;
    lockedSegmentsRef.current = 0;
    segmentDropsRef.current = Array.from({ length: segCount }, () => 0);
    heroCrossTargetRef.current = 0;
    particlesRef.current = [];
  }, []);

  const loadRound = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet<{ items?: SentenceBuilderItem[] }>(
        `/api/games/round?mode=sentence_builder&cefr=${encodeURIComponent(cefr)}&count=10`
      );
      const list = Array.isArray(res?.items) ? res.items : [];
      setItems(list);
      setIdx(0);
      setScore(0);
      setCombo(0);
      setMaxCombo(0);
      setCorrect(0);
      startTsRef.current = Date.now();
      initItem(list[0], 0);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [cefr, initItem]);

  useEffect(() => {
    void loadRound();
    return () => zopaAudio.stopAll();
  }, [loadRound]);

  const currentItem = items[idx];
  const isFinished = !loading && items.length > 0 && idx >= items.length;

  const updateLockedSegments = useCallback(
    (count: number) => {
      const prev = lockedSegmentsRef.current;
      lockedSegmentsRef.current = count;
      if (count > prev) {
        const segW = 490 / Math.max(1, totalSegmentsRef.current);
        const cx = 135 + (count - 0.5) * segW;
        spawnBridgeDust(cx, 162, '#fbbf24');
      }
    },
    [spawnBridgeDust]
  );

  const pickToken = useCallback(
    (tokId: string) => {
      if (checked) return;
      setPool((prevPool) => {
        const target = prevPool.find((p) => p.id === tokId && !p.used);
        if (!target) return prevPool;
        playGameSfx(sfxEnabled, 'key', audioCtxRef);
        setPlaced((prevPlaced) => {
          const next = [...prevPlaced, target];
          updateLockedSegments(next.length);
          return next;
        });
        return prevPool.map((p) => (p.id === tokId ? { ...p, used: true } : p));
      });
    },
    [checked, sfxEnabled, updateLockedSegments]
  );

  const removePlacedAt = useCallback(
    (placedIdx: number) => {
      if (checked) return;
      setPlaced((prevPlaced) => {
        const removed = prevPlaced[placedIdx];
        const next = prevPlaced.filter((_, i) => i !== placedIdx);
        if (removed) {
          setPool((prevPool) => prevPool.map((p) => (p.id === removed.id ? { ...p, used: false } : p)));
        }
        updateLockedSegments(next.length);
        playGameSfx(sfxEnabled, 'key', audioCtxRef);
        return next;
      });
    },
    [checked, sfxEnabled, updateLockedSegments]
  );

  const reorderPlaced = useCallback(
    (fromIdx: number, toIdx: number) => {
      if (checked || fromIdx === toIdx) return;
      setPlaced((prev) => {
        if (fromIdx < 0 || toIdx < 0 || fromIdx >= prev.length || toIdx >= prev.length) return prev;
        const copy = [...prev];
        const [moved] = copy.splice(fromIdx, 1);
        copy.splice(toIdx, 0, moved);
        playGameSfx(sfxEnabled, 'key', audioCtxRef);
        return copy;
      });
    },
    [checked, sfxEnabled]
  );

  const undoLast = useCallback(() => {
    if (checked || !placed.length) return;
    removePlacedAt(placed.length - 1);
  }, [checked, placed.length, removePlacedAt]);

  const verifySentence = useCallback(
    (overrideText = '') => {
      if (!currentItem || checked) return;
      const targetStr = (currentItem.answer_tokens || []).join(' ').trim();
      const userStr = overrideText.trim()
        ? (overrideText.match(/[A-Za-z0-9'’-]+|[.,!?;:]/g) || []).join(' ')
        : placed.map((p) => p.text).join(' ').trim();

      const ok =
        Boolean(userStr) &&
        normalizeEquivalentSentence(userStr) === normalizeEquivalentSentence(targetStr);

      setChecked({ ok });
      if (ok) {
        const nextCombo = combo + 1;
        setCombo(nextCombo);
        setMaxCombo((m) => Math.max(m, nextCombo));
        setCorrect((c) => c + 1);
        setScore((sc) => sc + 40 + nextCombo * 10);
        lockedSegmentsRef.current = totalSegmentsRef.current;
        heroCrossTargetRef.current = 1;
        spawnBridgeDust(665, 148, '#34d399');
        playGameSfx(sfxEnabled, 'hit', audioCtxRef);
        zopaBus.emitEvent('answer_correct', { gameId: 'sentence_builder', combo: nextCombo });
        void zopaAudio.playTts(currentItem.sentence_en, accent, 1.0);
      } else {
        setCombo(0);
        playGameSfx(sfxEnabled, 'miss', audioCtxRef);
        zopaBus.emitEvent('answer_incorrect', { gameId: 'sentence_builder' });
      }
    },
    [accent, checked, combo, currentItem, placed, sfxEnabled, spawnBridgeDust]
  );

  const goNext = useCallback(() => {
    const nextIdx = idx + 1;
    setIdx(nextIdx);
    if (nextIdx < items.length) {
      initItem(items[nextIdx], nextIdx);
    } else {
      playGameSfx(sfxEnabled, 'victory', audioCtxRef);
      zopaBus.emitEvent('game_win', { gameId: 'sentence_builder', score, correct });
      void apiPut('/api/games/save/sentence_builder', {
        state: { lastScore: score, lastCefr: cefr },
        high_score: score,
      }).catch(() => {});
      void apiPost('/api/games/complete', {
        mode: 'sentence_builder',
        cefr,
        score,
        correct,
        total: Math.max(1, items.length),
        max_combo: maxCombo,
        duration_sec: Math.max(10, Math.round((Date.now() - startTsRef.current) / 1000)),
      })
        .then(() => onStatsUpdated?.())
        .catch(() => {});
    }
  }, [cefr, correct, idx, initItem, items, maxCombo, onStatsUpdated, score, sfxEnabled]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.isComposing || e.key === 'Process') return;
      if (e.key === 'Escape') {
        e.preventDefault();
        setPaused((p) => !p);
        return;
      }
      if (document.activeElement === inputRef.current) return;
      const tag = (document.activeElement?.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (isFinished || !currentItem || pausedRef.current) return;

      if (e.key === 'Enter') {
        e.preventDefault();
        if (checked) goNext();
        else verifySentence('');
      } else if (e.key === 'Backspace') {
        e.preventDefault();
        undoLast();
      } else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const ch = e.key.toLowerCase();
        if (/^[a-z0-9.,!?;:']$/.test(ch)) {
          const matched = pool.find((p) => !p.used && p.text.toLowerCase().startsWith(ch));
          if (matched && ch !== ' ') {
            e.preventDefault();
            pickToken(matched.id);
          }
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [checked, currentItem, goNext, isFinished, pickToken, pool, undoLast, verifySentence]);

  // M-052 Sky Chasm + Floating Stone Bridge Geometry Canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let heroAnimX = 88;
    let heroPhase = 0;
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

      const segCount = Math.max(1, totalSegmentsRef.current);
      const locked = lockedSegmentsRef.current;

      if (!pausedRef.current) {
        const dt = reducedMotion ? rawDt * 0.3 : rawDt;
        heroPhase += dt;
        const speed = reducedMotion ? 14 : 7.5;
        for (let i = 0; i < segCount; i += 1) {
          const targetDrop = i < locked ? 1 : 0;
          const cur = segmentDropsRef.current[i] ?? 0;
          segmentDropsRef.current[i] = cur + (targetDrop - cur) * Math.min(1, rawDt * speed);
        }
        const targetHeroX = heroCrossTargetRef.current === 1 ? 668 : 88;
        heroAnimX += (targetHeroX - heroAnimX) * Math.min(1, rawDt * (reducedMotion ? 8 : 3.2));

        particlesRef.current = particlesRef.current.filter((p) => {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.vy += 190 * dt;
          p.life -= dt;
          return p.life > 0;
        });
      }

      const w = canvas.width;
      const h = canvas.height;

      // Sky gradient
      const sky = ctx.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, '#0b132b');
      sky.addColorStop(0.55, '#1e293b');
      sky.addColorStop(1, '#312e81');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Stars
      ctx.fillStyle = 'rgba(224, 242, 254, 0.5)';
      for (let i = 0; i < 24; i += 1) {
        const sx = ((i * 97 + 23) % w);
        const sy = ((i * 53 + 11) % (h * 0.55));
        ctx.fillRect(sx, sy, 2, 2);
      }

      // Distant mountain silhouettes
      ctx.fillStyle = '#172554';
      ctx.beginPath();
      ctx.moveTo(0, h);
      ctx.lineTo(0, 125);
      ctx.lineTo(130, 68);
      ctx.lineTo(275, 130);
      ctx.lineTo(430, 58);
      ctx.lineTo(600, 128);
      ctx.lineTo(w, 80);
      ctx.lineTo(w, h);
      ctx.closePath();
      ctx.fill();

      // Chasm mist below
      const mist = ctx.createLinearGradient(0, h - 68, 0, h);
      mist.addColorStop(0, 'rgba(56, 189, 248, 0)');
      mist.addColorStop(1, 'rgba(56, 189, 248, 0.25)');
      ctx.fillStyle = mist;
      ctx.fillRect(130, h - 68, w - 260, 68);

      // Left & Right Cliff Ledges
      const deckY = 160;
      const drawCliff = (x: number, width: number, isRight: boolean) => {
        ctx.fillStyle = '#334155';
        ctx.fillRect(x, deckY, width, h - deckY);
        ctx.fillStyle = '#475569';
        ctx.fillRect(x, deckY, width, 16);
        ctx.fillStyle = '#10b981';
        ctx.fillRect(x, deckY - 6, width, 8);
        // Cliff stone pillar anchor
        const anchorX = isRight ? x + 6 : x + width - 22;
        ctx.fillStyle = '#64748b';
        ctx.fillRect(anchorX, deckY - 24, 16, 22);
        ctx.fillStyle = '#fbbf24';
        ctx.beginPath();
        ctx.arc(anchorX + 8, deckY - 24, 5, 0, Math.PI * 2);
        ctx.fill();
      };
      drawCliff(0, 135, false);
      drawCliff(w - 135, 135, true);

      // Glowing Ancient Portal on Right Cliff
      const portalActive = heroCrossTargetRef.current === 1;
      const px = w - 72;
      const py = deckY - 38;
      ctx.save();
      ctx.strokeStyle = portalActive ? '#34d399' : '#6366f1';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.ellipse(px, py, 20, 32, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = portalActive ? 'rgba(52, 211, 153, 0.35)' : 'rgba(99, 102, 241, 0.16)';
      ctx.fill();
      ctx.restore();

      // Floating Stone & Timber Bridge Segments (M-052)
      const bridgeStart = 135;
      const bridgeSpan = w - 270;
      const segW = bridgeSpan / segCount;

      for (let i = 0; i < segCount; i += 1) {
        const drop = segmentDropsRef.current[i] ?? 0;
        const hoverWave = reducedMotion ? 0 : Math.sin(ts * 0.0035 + i * 0.9) * 5;
        const segX = bridgeStart + i * segW + 2;
        const segY = deckY - (1 - drop) * (62 + hoverWave);
        const wBlock = segW - 4;
        const isLocked = drop > 0.88;

        // Suspension rope when locked
        if (drop > 0.4) {
          ctx.strokeStyle = isLocked ? 'rgba(251, 191, 36, 0.7)' : 'rgba(148, 163, 184, 0.35)';
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.moveTo(segX + wBlock / 2, segY);
          ctx.lineTo(segX + wBlock / 2, deckY - 22);
          ctx.stroke();
        }

        // Stone & timber plank body
        ctx.fillStyle = isLocked ? '#b45309' : 'rgba(71, 85, 105, 0.78)';
        ctx.strokeStyle = isLocked ? '#fbbf24' : 'rgba(148, 163, 184, 0.5)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.roundRect(segX, segY, wBlock, 16, 4);
        ctx.fill();
        ctx.stroke();

        // Top stone highlight
        ctx.fillStyle = isLocked ? '#f59e0b' : 'rgba(148, 163, 184, 0.35)';
        ctx.fillRect(segX + 3, segY + 2, wBlock - 6, 4);
      }

      // Explorer Character on cliff / walking across bridge
      const walking = Math.abs((heroCrossTargetRef.current === 1 ? 668 : 88) - heroAnimX) > 3;
      const celebrating = heroCrossTargetRef.current === 1 && !walking;
      drawExplorerCharacter(ctx, heroAnimX, deckY - 4, walking, heroPhase, celebrating);

      // Dust & Spark Particles
      particlesRef.current.forEach((p) => {
        ctx.globalAlpha = Math.max(0, p.life / 0.55);
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 3.5, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.globalAlpha = 1;

      if (pausedRef.current) {
        ctx.fillStyle = 'rgba(15,23,42,0.72)';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 20px system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG — BẤM ESC ĐỂ TIẾP TỤC', w / 2, h / 2);
      }

      rafId = window.requestAnimationFrame(frame);
    };

    rafId = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(rafId);
  }, [reducedMotion]);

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
            <div className="text-[11px] font-mono uppercase tracking-wider text-violet-600 dark:text-violet-400 font-bold">
              SKY BRIDGE ARCHITECT • CEFR {cefr}
            </div>
            <h2 className="text-lg font-extrabold">Sentence Architect</h2>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {fps > 0 && (
            <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-mono text-[11px] font-bold">
              {fps} fps
            </span>
          )}
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 text-xs font-bold"
          >
            {paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {paused ? 'Tiếp tục' : 'Tạm dừng'}
          </button>
        </div>
      </div>

      <div className="zopa-card p-4 sm:p-5 space-y-4">
        <div className="rounded-2xl overflow-hidden bg-slate-950 border border-slate-800">
          <canvas ref={canvasRef} width={760} height={225} className="w-full h-auto block" />
        </div>

        {loading ? (
          <div className="p-6 text-center text-sm text-slate-500">
            Đang tải bộ câu tiếng Anh chuẩn...
          </div>
        ) : !items.length ? (
          <div className="p-6 text-center space-y-3">
            <p className="text-sm text-rose-500">Không tải được dữ liệu Sentence Architect.</p>
            <button
              type="button"
              onClick={() => void loadRound()}
              className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
            >
              Thử lại
            </button>
          </div>
        ) : isFinished ? (
          <div className="p-6 text-center space-y-3">
            <div className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">
              🏗️ Hoàn thành {items.length} Cây Cầu Ngữ Pháp!
            </div>
            <p className="text-sm">
              Điểm: <strong>{score}</strong> • Đúng: {correct}/{items.length} • Combo max: x
              {maxCombo}
            </p>
            <div className="flex justify-center gap-2">
              <button
                type="button"
                onClick={() => void loadRound()}
                className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
              >
                Chơi lượt mới
              </button>
              <button
                type="button"
                onClick={onBackToHub}
                className="px-4 py-2 rounded-xl bg-slate-200 dark:bg-slate-800 text-xs font-bold"
              >
                Về Game Hub
              </button>
            </div>
          </div>
        ) : currentItem ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
                CÂU {idx + 1}/{items.length} • {currentItem.cefr} • {currentItem.topic}
              </span>
              <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">
                Điểm: {score} • Combo x{combo}
              </span>
            </div>

            <div className="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-[11px] font-mono text-indigo-600 dark:text-indigo-400 uppercase font-bold">
                  Nghĩa tiếng Việt mục tiêu
                </div>
                <div className="text-sm sm:text-base font-bold">{currentItem.meaning_vi}</div>
              </div>
              <button
                type="button"
                onClick={() => void zopaAudio.playTts(currentItem.sentence_en, accent, 1.0)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-indigo-600 text-white text-xs font-bold"
              >
                <Volume2 className="w-3.5 h-3.5" />
                Nghe câu mẫu
              </button>
            </div>

            {/* M-032 Drag-and-drop reorderable placed tokens */}
            <div className="min-h-[60px] p-3 rounded-2xl border-2 border-dashed border-indigo-400/70 bg-slate-50 dark:bg-slate-800/60 flex flex-wrap gap-2 items-center">
              {placed.length ? (
                placed.map((p, i) => (
                  <button
                    key={p.id}
                    type="button"
                    draggable={!checked}
                    onDragStart={() => setDragIdx(i)}
                    onDragOver={(e) => {
                      e.preventDefault();
                    }}
                    onDrop={() => {
                      if (dragIdx !== null) {
                        reorderPlaced(dragIdx, i);
                        setDragIdx(null);
                      }
                    }}
                    onDragEnd={() => setDragIdx(null)}
                    onClick={() => removePlacedAt(i)}
                    title="Kéo thả để đổi vị trí hoặc bấm để bỏ xuống"
                    className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-600 text-white font-bold text-sm shadow hover:bg-indigo-700 cursor-grab active:cursor-grabbing transition ${
                      dragIdx === i ? 'opacity-50 scale-95' : ''
                    }`}
                  >
                    <GripVertical className="w-3 h-3 opacity-70" />
                    {p.text}
                  </button>
                ))
              ) : (
                <span className="text-xs text-slate-400">
                  Bấm hoặc kéo thả thẻ từ bên dưới vào đây (mỗi thẻ đặt xuống sẽ thả 1 nhịp cầu đá)...
                </span>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              {pool.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  disabled={p.used || Boolean(checked)}
                  onClick={() => pickToken(p.id)}
                  className={`px-3 py-1.5 rounded-xl border font-bold text-sm transition ${
                    p.used
                      ? 'opacity-25 cursor-not-allowed bg-slate-200 dark:bg-slate-800 border-slate-300 dark:border-slate-700'
                      : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 hover:border-indigo-500 hover:-translate-y-0.5 shadow-sm'
                  }`}
                >
                  {p.text}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2 flex-1 min-w-[220px]">
                <input
                  ref={inputRef}
                  type="text"
                  value={typedInput}
                  onChange={(e) => setTypedInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      if (checked) goNext();
                      else verifySentence(typedInput);
                    }
                  }}
                  placeholder="Hoặc gõ cả câu rồi bấm Enter (hỗ trợ dạng viết tắt tương đương)..."
                  className="flex-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-mono"
                />
                <button
                  type="button"
                  onClick={undoLast}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-bold"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Hoàn tác
                </button>
              </div>
              {checked ? (
                <button
                  type="button"
                  onClick={goNext}
                  className="px-5 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
                >
                  Câu tiếp theo →
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => verifySentence(typedInput)}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 text-white text-xs font-bold"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Kiểm tra &amp; Qua cầu (Enter)
                </button>
              )}
            </div>

            {checked && (
              <div
                className={`p-3.5 rounded-2xl text-xs space-y-1 border ${
                  checked.ok
                    ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-700 dark:text-emerald-300'
                    : 'bg-rose-500/15 border-rose-500/30 text-rose-700 dark:text-rose-300'
                }`}
              >
                <div className="font-bold text-sm">
                  {checked.ok
                    ? '✅ Chính xác! Nhịp cầu đã nối thông & nhân vật đang bước qua cổng!'
                    : `❌ Chưa khớp. Đáp án chuẩn: ${currentItem.sentence_en}`}
                </div>
                {currentItem.grammar_note_vi && <div>💡 {currentItem.grammar_note_vi}</div>}
              </div>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
};

export default SentenceArchitectGame;
