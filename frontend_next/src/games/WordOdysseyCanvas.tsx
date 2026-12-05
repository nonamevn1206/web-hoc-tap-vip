import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Heart,
  Pause,
  Play,
  Shield,
  Sparkles,
  Swords,
  Trophy,
  Volume2,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';

export interface OdysseyChallenge {
  type?: 'mcq' | 'listening' | 'sentence' | string;
  prompt?: string;
  word?: string;
  ipa?: string;
  sentence_en?: string;
  meaning_vi?: string;
  options?: string[];
  answer?: string;
  hint_vi?: string;
}

export interface OdysseyQuest {
  id?: number | string;
  slug: string;
  cefr: string;
  title: string;
  npc_name: string;
  npc_intro: string;
  npc_intro_vi: string;
  boss_name: string;
  boss_hp?: number;
  boss_asset: string;
  bg_asset: string;
  reward_item: string;
  challenges: OdysseyChallenge[];
}

export interface WordOdysseyCanvasProps {
  quests: OdysseyQuest[];
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onBackToHub: () => void;
  onStatsUpdated?: () => void;
}

interface SaveState {
  regionIdx: number;
  xp: number;
  inventory: string[];
  cleared: string[];
  highScore: number;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  maxLife: number;
  size: number;
  color: string;
}

type Direction = 'down' | 'up' | 'left' | 'right';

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

/* ---- 24x16 Tilemap World (48px tiles => 1152x768 world) ---- */
const TILE = 48;
const MAP_COLS = 24;
const MAP_ROWS = 16;
const WORLD_W = MAP_COLS * TILE;
const WORLD_H = MAP_ROWS * TILE;

// Tile IDs:
// 0 = grass/ground, 1 = stone path, 2 = water (blocked), 3 = wooden bridge (walkable),
// 4 = tree/pillar (blocked), 5 = guild shrine plaza, 6 = treasure spot, 7 = boss altar plaza
const BASE_MAP: number[][] = [
  [4,4,4,4,4,4,4,4,4,4,2,2,2,4,4,4,4,4,4,4,4,4,4,4],
  [4,0,0,0,0,4,0,0,0,0,2,2,2,0,0,0,4,0,0,0,0,0,0,4],
  [4,0,5,5,0,0,0,0,6,0,2,2,2,0,0,0,0,0,0,4,0,0,0,4],
  [4,0,5,5,1,1,1,1,1,0,2,2,2,0,0,4,0,0,7,7,7,0,0,4],
  [4,0,0,0,1,0,0,0,1,0,2,2,2,0,0,0,0,7,7,7,7,7,0,4],
  [4,4,0,0,1,0,4,0,1,1,3,3,3,1,1,1,1,7,7,7,7,7,0,4],
  [4,0,0,0,1,0,0,0,0,0,2,2,2,0,0,0,1,7,7,7,7,7,0,4],
  [4,0,1,1,1,0,0,4,0,0,2,2,2,0,0,0,1,0,7,7,7,0,0,4],
  [4,0,1,0,0,0,0,0,0,0,2,2,2,0,4,0,1,0,0,0,0,0,0,4],
  [4,0,1,0,0,4,0,0,0,0,2,2,2,0,0,0,1,1,1,0,0,4,0,4],
  [4,0,1,1,1,1,1,1,1,1,3,3,3,1,1,0,0,0,1,0,6,0,0,4],
  [4,0,0,0,0,0,0,0,0,0,2,2,2,0,1,0,4,0,1,1,1,0,0,4],
  [4,4,0,0,4,0,0,0,0,0,2,2,2,0,1,0,0,0,0,0,0,0,0,4],
  [4,0,0,0,0,0,0,0,0,0,2,2,2,0,0,0,0,0,4,0,0,0,0,4],
  [4,0,0,0,0,0,4,0,0,0,2,2,2,0,0,0,0,0,0,0,0,0,0,4],
  [4,4,4,4,4,4,4,4,4,4,2,2,2,4,4,4,4,4,4,4,4,4,4,4],
];

interface BiomePalette {
  grassA: string;
  grassB: string;
  path: string;
  pathEdge: string;
  waterA: string;
  waterB: string;
  treeTop: string;
  treeLight: string;
  plaza: string;
  altarGlow: string;
}

const BIOME_PALETTES: BiomePalette[] = [
  {
    grassA: '#2d5a3c',
    grassB: '#356947',
    path: '#b89f74',
    pathEdge: '#8b734b',
    waterA: '#1d4ed8',
    waterB: '#38bdf8',
    treeTop: '#14532d',
    treeLight: '#22c55e',
    plaza: '#64748b',
    altarGlow: '#34d399',
  },
  {
    grassA: '#29524a',
    grassB: '#33665c',
    path: '#cbd5e1',
    pathEdge: '#94a3b8',
    waterA: '#0369a1',
    waterB: '#22d3ee',
    treeTop: '#0f4c5c',
    treeLight: '#2dd4bf',
    plaza: '#475569',
    altarGlow: '#38bdf8',
  },
  {
    grassA: '#3f3b52',
    grassB: '#4a4561',
    path: '#a8a29e',
    pathEdge: '#78716c',
    waterA: '#4338ca',
    waterB: '#818cf8',
    treeTop: '#312e81',
    treeLight: '#a78bfa',
    plaza: '#57534e',
    altarGlow: '#fbbf24',
  },
  {
    grassA: '#1e293b',
    grassB: '#273549',
    path: '#94a3b8',
    pathEdge: '#64748b',
    waterA: '#1e1b4b',
    waterB: '#6366f1',
    treeTop: '#1e3a8a',
    treeLight: '#60a5fa',
    plaza: '#334155',
    altarGlow: '#f472b6',
  },
];

function isTileBlocked(tx: number, ty: number): boolean {
  if (tx < 0 || ty < 0 || tx >= MAP_COLS || ty >= MAP_ROWS) return true;
  const t = BASE_MAP[ty][tx];
  return t === 2 || t === 4;
}

function collidesAt(cx: number, cy: number, halfW = 14, halfH = 12): boolean {
  const pts = [
    [cx - halfW, cy - halfH],
    [cx + halfW, cy - halfH],
    [cx - halfW, cy + halfH],
    [cx + halfW, cy + halfH],
  ];
  return pts.some(([px, py]) => isTileBlocked(Math.floor(px / TILE), Math.floor(py / TILE)));
}

function drawHeroSprite(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  dir: Direction,
  walkPhase: number,
  moving: boolean
) {
  const step = moving ? Math.sin(walkPhase * 12) : 0;
  const bob = moving ? Math.abs(step) * -3 : Math.sin(walkPhase * 2) * 1.2;

  ctx.save();
  ctx.translate(x, y);

  // Ground shadow
  ctx.fillStyle = 'rgba(0,0,0,0.38)';
  ctx.beginPath();
  ctx.ellipse(0, 15, 13, 6, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.translate(0, bob);

  // Boots / legs
  ctx.fillStyle = '#334155';
  const leftLegY = 8 + step * 3;
  const rightLegY = 8 - step * 3;
  ctx.fillRect(-7, leftLegY, 5, 7);
  ctx.fillRect(2, rightLegY, 5, 7);

  // Cloak / Cape
  ctx.fillStyle = '#0f766e';
  ctx.beginPath();
  ctx.roundRect(-12, -8, 24, 20, 6);
  ctx.fill();

  // Tunic
  ctx.fillStyle = '#10b981';
  ctx.beginPath();
  ctx.roundRect(-10, -7, 20, 17, 5);
  ctx.fill();

  // Belt & gold buckle
  ctx.fillStyle = '#78350f';
  ctx.fillRect(-10, 3, 20, 3);
  ctx.fillStyle = '#fbbf24';
  ctx.fillRect(-2, 2.5, 4, 4);

  // Head
  ctx.fillStyle = '#fde68a';
  ctx.beginPath();
  ctx.arc(0, -14, 10, 0, Math.PI * 2);
  ctx.fill();

  // Scholar Hat / Hair
  ctx.fillStyle = '#1e293b';
  ctx.beginPath();
  ctx.arc(0, -17, 10.5, Math.PI, 0);
  ctx.fill();
  ctx.fillStyle = '#38bdf8';
  ctx.fillRect(-11, -18, 22, 3);

  // Directional Eyes
  ctx.fillStyle = '#0f172a';
  if (dir === 'down') {
    ctx.fillRect(-4, -14, 2.5, 3);
    ctx.fillRect(2, -14, 2.5, 3);
  } else if (dir === 'left') {
    ctx.fillRect(-7, -14, 2.5, 3);
  } else if (dir === 'right') {
    ctx.fillRect(4.5, -14, 2.5, 3);
  }

  // Sword / Wand held
  ctx.strokeStyle = '#e2e8f0';
  ctx.lineWidth = 2.5;
  const wx = dir === 'left' ? -13 : 13;
  ctx.beginPath();
  ctx.moveTo(wx, 2);
  ctx.lineTo(wx + (dir === 'left' ? -5 : 5), -10);
  ctx.stroke();
  ctx.fillStyle = '#fbbf24';
  ctx.beginPath();
  ctx.arc(wx + (dir === 'left' ? -5 : 5), -10, 2.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

function drawNpcSprite(ctx: CanvasRenderingContext2D, x: number, y: number, ts: number, label: string) {
  const bob = Math.sin(ts * 0.003) * 1.5;
  ctx.save();
  ctx.translate(x, y);
  ctx.fillStyle = 'rgba(0,0,0,0.35)';
  ctx.beginPath();
  ctx.ellipse(0, 15, 12, 5, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.translate(0, bob);
  // Robe
  ctx.fillStyle = '#6366f1';
  ctx.beginPath();
  ctx.roundRect(-10, -7, 20, 22, 6);
  ctx.fill();
  // Scarf
  ctx.fillStyle = '#f59e0b';
  ctx.fillRect(-9, -7, 18, 4);
  // Head
  ctx.fillStyle = '#fed7aa';
  ctx.beginPath();
  ctx.arc(0, -14, 9.5, 0, Math.PI * 2);
  ctx.fill();
  // Wizard hood
  ctx.fillStyle = '#4338ca';
  ctx.beginPath();
  ctx.moveTo(-11, -15);
  ctx.lineTo(0, -28);
  ctx.lineTo(11, -15);
  ctx.closePath();
  ctx.fill();

  // Name tag
  ctx.font = 'bold 10px sans-serif';
  ctx.textAlign = 'center';
  const tw = ctx.measureText(label).width + 10;
  ctx.fillStyle = 'rgba(15, 23, 42, 0.85)';
  ctx.beginPath();
  ctx.roundRect(-tw / 2, -44, tw, 15, 4);
  ctx.fill();
  ctx.fillStyle = '#fde68a';
  ctx.fillText(label, 0, -33);
  ctx.restore();
}

export const WordOdysseyCanvas: React.FC<WordOdysseyCanvasProps> = ({
  quests,
  cefr,
  accent,
  sfxEnabled,
  reducedMotion,
  onBackToHub,
  onStatsUpdated,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const [fps, setFps] = useState(0);
  const [paused, setPaused] = useState(false);
  const [loadingSave, setLoadingSave] = useState(true);
  const [saveState, setSaveState] = useState<SaveState>({
    regionIdx: 0,
    xp: 0,
    inventory: [],
    cleared: [],
    highScore: 0,
  });

  const [battleOpen, setBattleOpen] = useState(false);
  const [challengeIdx, setChallengeIdx] = useState(0);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [bossHp, setBossHp] = useState(100);
  const [heroHp, setHeroHp] = useState(100);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [regionCleared, setRegionCleared] = useState(false);
  const [mapNotice, setMapNotice] = useState<string>('');
  const [nearbyInteract, setNearbyInteract] = useState<'npc' | 'chest' | 'boss' | null>(null);
  const [chestOpened, setChestOpened] = useState(false);
  const [hintRevealed, setHintRevealed] = useState(false);
  const [builtTokens, setBuiltTokens] = useState<Array<{ idx: number; tok: string }>>([]);

  // Simulation refs for rAF loop
  const pausedRef = useRef(false);
  const battleOpenRef = useRef(false);
  const chestOpenedRef = useRef(false);
  const heroRef = useRef({
    x: 4.5 * TILE,
    y: 5.5 * TILE,
    hp: 100,
    dir: 'right' as Direction,
    walkPhase: 0,
    moving: false,
  });
  const npcPos = { x: 2.8 * TILE, y: 2.8 * TILE };
  const chestPos = { x: 8.5 * TILE, y: 2.5 * TILE };
  const bossRef = useRef({ x: 19 * TILE, y: 5.5 * TILE, hp: 100, maxHp: 100, shake: 0 });
  const cameraRef = useRef({ x: 0, y: 0 });
  const slashFxRef = useRef(0);
  const particlesRef = useRef<Particle[]>([]);
  const keysDownRef = useRef<Set<string>>(new Set());
  const dpadDirRef = useRef<{ dx: number; dy: number }>({ dx: 0, dy: 0 });
  const clickTargetRef = useRef<{ x: number; y: number } | null>(null);
  const startTimeRef = useRef<number>(Date.now());

  const activeQuest = useMemo(() => {
    if (!quests.length) return null;
    return quests[saveState.regionIdx % quests.length] || quests[0];
  }, [quests, saveState.regionIdx]);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    battleOpenRef.current = battleOpen;
  }, [battleOpen]);

  useEffect(() => {
    chestOpenedRef.current = chestOpened;
  }, [chestOpened]);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const res = await apiGet<{ found?: boolean; state?: Partial<SaveState>; high_score?: number }>(
          '/api/games/save/odyssey'
        );
        if (!alive) return;
        if (res?.found && res.state) {
          setSaveState({
            regionIdx: Number(res.state.regionIdx || 0) % Math.max(1, quests.length),
            xp: Number(res.state.xp || 0),
            inventory: Array.isArray(res.state.inventory) ? res.state.inventory : [],
            cleared: Array.isArray(res.state.cleared) ? res.state.cleared : [],
            highScore: Number(res.high_score || res.state.highScore || 0),
          });
        }
      } catch {
        // Fresh save
      } finally {
        if (alive) setLoadingSave(false);
      }
    })();
    return () => {
      alive = false;
      zopaAudio.stopAll();
    };
  }, [quests.length]);

  const persistSave = useCallback(async (next: SaveState) => {
    try {
      await apiPut('/api/games/save/odyssey', {
        state: next,
        high_score: Math.max(0, Math.round(next.highScore)),
      });
    } catch {
      // non-fatal
    }
  }, []);

  const resetRegionState = useCallback((quest: OdysseyQuest | null) => {
    const mhp = quest?.boss_hp || 100;
    heroRef.current = { x: 4.5 * TILE, y: 5.5 * TILE, hp: 100, dir: 'right', walkPhase: 0, moving: false };
    bossRef.current = { x: 19 * TILE, y: 5.5 * TILE, hp: mhp, maxHp: mhp, shake: 0 };
    cameraRef.current = { x: 0, y: 60 };
    slashFxRef.current = 0;
    particlesRef.current = [];
    clickTargetRef.current = null;
    startTimeRef.current = Date.now();
    setBossHp(mhp);
    setHeroHp(100);
    setBattleOpen(false);
    setChallengeIdx(0);
    setScore(0);
    setCombo(0);
    setMaxCombo(0);
    setCorrect(0);
    setFeedback(null);
    setRegionCleared(false);
    setChestOpened(false);
    setHintRevealed(false);
    setMapNotice('');
    setBuiltTokens([]);
  }, []);

  useEffect(() => {
    resetRegionState(activeQuest);
  }, [activeQuest, resetRegionState]);

  const activeChallenge = useMemo(() => {
    if (!activeQuest) return null;
    return activeQuest.challenges?.[challengeIdx] || null;
  }, [activeQuest, challengeIdx]);

  const shuffledSentenceTokens = useMemo(() => {
    if (!activeChallenge || activeChallenge.type !== 'sentence' || !activeChallenge.sentence_en) {
      return [];
    }
    const raw = activeChallenge.sentence_en.match(/[A-Za-z0-9'’-]+|[.,!?;:]/g) || [];
    const copy = raw.map((tok, i) => ({ tok, origIdx: i }));
    for (let i = copy.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }, [activeChallenge]);

  const shuffledOptions = useMemo(() => {
    if (!activeChallenge || activeChallenge.type === 'sentence') return [];
    const opts = [...(activeChallenge.options || [])];
    for (let i = opts.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [opts[i], opts[j]] = [opts[j], opts[i]];
    }
    return opts;
  }, [activeChallenge]);

  useEffect(() => {
    setBuiltTokens([]);
    setHintRevealed(false);
    if (battleOpen && activeChallenge?.type === 'listening' && activeChallenge.word) {
      const t = window.setTimeout(() => {
        void zopaAudio.playWord(activeChallenge.word || '', accent, 1.0);
      }, 220);
      return () => window.clearTimeout(t);
    }
    return undefined;
  }, [battleOpen, activeChallenge, accent]);

  const spawnBurst = useCallback(
    (x: number, y: number, color: string) => {
      const count = reducedMotion ? 4 : 18;
      for (let i = 0; i < count; i += 1) {
        const ang = (Math.PI * 2 * i) / count;
        const spd = 45 + Math.random() * 130;
        particlesRef.current.push({
          x,
          y,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd,
          life: 0.65,
          maxLife: 0.65,
          size: 4,
          color,
        });
      }
    },
    [reducedMotion]
  );

  const handleInteract = useCallback(() => {
    if (!activeQuest) return;
    const h = heroRef.current;
    const dBoss = Math.hypot(h.x - bossRef.current.x, h.y - bossRef.current.y);
    const dNpc = Math.hypot(h.x - npcPos.x, h.y - npcPos.y);
    const dChest = Math.hypot(h.x - chestPos.x, h.y - chestPos.y);

    if (dBoss < 110) {
      setBattleOpen(true);
      return;
    }
    if (dChest < 76 && !chestOpenedRef.current) {
      setChestOpened(true);
      const healed = Math.min(100, heroRef.current.hp + 25);
      heroRef.current.hp = healed;
      setHeroHp(healed);
      setScore((s) => s + 35);
      spawnBurst(chestPos.x, chestPos.y, '#fbbf24');
      playGameSfx(sfxEnabled, 'combo', audioCtxRef);
      setMapNotice('📦 Mở rương báu: +35 điểm & hồi +25 HP!');
      return;
    }
    if (dNpc < 82) {
      heroRef.current.hp = 100;
      setHeroHp(100);
      playGameSfx(sfxEnabled, 'hit', audioCtxRef);
      void zopaAudio.playTts(activeQuest.npc_intro, accent, 1.0);
      setMapNotice(`🧙 ${activeQuest.npc_name}: Đã hồi đầy 100% HP! Hãy đi qua cầu gỗ về phía Đông để đấu ${activeQuest.boss_name}.`);
    }
  }, [accent, activeQuest, chestPos.x, chestPos.y, npcPos.x, npcPos.y, sfxEnabled, spawnBurst]);

  // Multi-layer Tilemap + Damped Camera + Collision Canvas Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !activeQuest) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const bossImg = new Image();
    bossImg.src = activeQuest.boss_asset;
    const palette = BIOME_PALETTES[saveState.regionIdx % BIOME_PALETTES.length];

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.isComposing || e.key === 'Process') return;
      if (e.key === 'Escape') {
        e.preventDefault();
        setPaused((p) => !p);
        return;
      }
      const tag = (document.activeElement?.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (pausedRef.current) return;

      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
        e.preventDefault();
        clickTargetRef.current = null;
        keysDownRef.current.add(k);
      } else if ((k === ' ' || k === 'e') && !battleOpenRef.current) {
        e.preventDefault();
        handleInteract();
      }
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      keysDownRef.current.delete(e.key.toLowerCase());
    };

    const handleBlur = () => setPaused(true);
    const handleVisibility = () => {
      if (document.hidden) setPaused(true);
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    window.addEventListener('blur', handleBlur);
    document.addEventListener('visibilitychange', handleVisibility);

    let rafId = 0;
    let lastTs = performance.now();
    let fpsFrames = 0;
    let fpsAnchor = lastTs;
    let lastNearby: 'npc' | 'chest' | 'boss' | null = null;

    const frame = (ts: number) => {
      const rawDt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;
      fpsFrames += 1;
      if (ts - fpsAnchor >= 500) {
        setFps(Math.round((fpsFrames * 1000) / (ts - fpsAnchor)));
        fpsFrames = 0;
        fpsAnchor = ts;
      }

      const viewW = canvas.width;
      const viewH = canvas.height;

      if (!pausedRef.current) {
        const dt = reducedMotion ? rawDt * 0.35 : rawDt;
        const hero = heroRef.current;
        const boss = bossRef.current;
        const keys = keysDownRef.current;
        const spd = 210;

        let dx = dpadDirRef.current.dx;
        let dy = dpadDirRef.current.dy;
        if (keys.has('a') || keys.has('arrowleft')) dx -= 1;
        if (keys.has('d') || keys.has('arrowright')) dx += 1;
        if (keys.has('w') || keys.has('arrowup')) dy -= 1;
        if (keys.has('s') || keys.has('arrowdown')) dy += 1;

        hero.moving = false;
        if (dx !== 0 || dy !== 0) {
          const len = Math.hypot(dx, dy);
          const vx = (dx / len) * spd * dt;
          const vy = (dy / len) * spd * dt;
          if (Math.abs(dx) >= Math.abs(dy)) {
            hero.dir = dx < 0 ? 'left' : 'right';
          } else {
            hero.dir = dy < 0 ? 'up' : 'down';
          }
          if (!collidesAt(hero.x + vx, hero.y)) hero.x += vx;
          if (!collidesAt(hero.x, hero.y + vy)) hero.y += vy;
          hero.moving = true;
          hero.walkPhase += dt;
        } else if (clickTargetRef.current) {
          const tx = clickTargetRef.current.x - hero.x;
          const ty = clickTargetRef.current.y - hero.y;
          const dist = Math.hypot(tx, ty);
          if (dist > 6) {
            const vx = (tx / dist) * spd * dt;
            const vy = (ty / dist) * spd * dt;
            if (Math.abs(tx) >= Math.abs(ty)) hero.dir = tx < 0 ? 'left' : 'right';
            else hero.dir = ty < 0 ? 'up' : 'down';
            let moved = false;
            if (!collidesAt(hero.x + vx, hero.y)) {
              hero.x += vx;
              moved = true;
            }
            if (!collidesAt(hero.x, hero.y + vy)) {
              hero.y += vy;
              moved = true;
            }
            if (moved) {
              hero.moving = true;
              hero.walkPhase += dt;
            } else {
              clickTargetRef.current = null;
            }
          } else {
            clickTargetRef.current = null;
          }
        } else {
          hero.walkPhase += dt;
        }

        // Damped Camera Follow (M-047)
        const targetCamX = Math.max(0, Math.min(WORLD_W - viewW, hero.x - viewW / 2));
        const targetCamY = Math.max(0, Math.min(WORLD_H - viewH, hero.y - viewH / 2));
        const damp = reducedMotion ? 1 : 1 - Math.exp(-8 * rawDt);
        cameraRef.current.x += (targetCamX - cameraRef.current.x) * damp;
        cameraRef.current.y += (targetCamY - cameraRef.current.y) * damp;

        // Proximity checks
        const dBoss = Math.hypot(hero.x - boss.x, hero.y - boss.y);
        const dNpc = Math.hypot(hero.x - npcPos.x, hero.y - npcPos.y);
        const dChest = Math.hypot(hero.x - chestPos.x, hero.y - chestPos.y);
        const nextNear: 'npc' | 'chest' | 'boss' | null =
          dBoss < 105 ? 'boss' : dChest < 72 && !chestOpenedRef.current ? 'chest' : dNpc < 78 ? 'npc' : null;
        if (nextNear !== lastNearby) {
          lastNearby = nextNear;
          setNearbyInteract(nextNear);
        }
        if (!battleOpenRef.current && dBoss < 82) {
          setBattleOpen(true);
        }

        if (boss.shake > 0) boss.shake = Math.max(0, boss.shake - dt);
        if (slashFxRef.current > 0) slashFxRef.current = Math.max(0, slashFxRef.current - dt);
        particlesRef.current = particlesRef.current.filter((p) => {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.life -= dt;
          return p.life > 0;
        });
      }

      // ---- Render Multi-Layer Tilemap World ----
      ctx.clearRect(0, 0, viewW, viewH);
      ctx.save();
      const camX = Math.round(cameraRef.current.x);
      const camY = Math.round(cameraRef.current.y);
      ctx.translate(-camX, -camY);

      const startCol = Math.max(0, Math.floor(camX / TILE));
      const endCol = Math.min(MAP_COLS - 1, Math.ceil((camX + viewW) / TILE));
      const startRow = Math.max(0, Math.floor(camY / TILE));
      const endRow = Math.min(MAP_ROWS - 1, Math.ceil((camY + viewH) / TILE));

      for (let r = startRow; r <= endRow; r += 1) {
        for (let c = startCol; c <= endCol; c += 1) {
          const tile = BASE_MAP[r][c];
          const px = c * TILE;
          const py = r * TILE;

          // Base ground
          ctx.fillStyle = (r + c) % 2 === 0 ? palette.grassA : palette.grassB;
          ctx.fillRect(px, py, TILE, TILE);

          if (tile === 1) {
            ctx.fillStyle = palette.pathEdge;
            ctx.fillRect(px + 2, py + 2, TILE - 4, TILE - 4);
            ctx.fillStyle = palette.path;
            ctx.fillRect(px + 5, py + 5, TILE - 10, TILE - 10);
          } else if (tile === 2) {
            ctx.fillStyle = palette.waterA;
            ctx.fillRect(px, py, TILE, TILE);
            const waveShift = reducedMotion ? 0 : Math.sin(ts * 0.004 + r * 0.9 + c * 0.5) * 4;
            ctx.strokeStyle = palette.waterB;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(px + 6, py + 16 + waveShift);
            ctx.quadraticCurveTo(px + TILE / 2, py + 12 + waveShift, px + TILE - 6, py + 16 + waveShift);
            ctx.stroke();
          } else if (tile === 3) {
            // Water underneath + wooden plank bridge
            ctx.fillStyle = palette.waterA;
            ctx.fillRect(px, py, TILE, TILE);
            ctx.fillStyle = '#78350f';
            ctx.fillRect(px, py + 4, TILE, TILE - 8);
            ctx.fillStyle = '#b45309';
            for (let b = 0; b < 4; b += 1) {
              ctx.fillRect(px + b * 12 + 1, py + 7, 10, TILE - 14);
            }
            ctx.fillStyle = '#d97706';
            ctx.fillRect(px, py + 4, TILE, 3);
            ctx.fillRect(px, py + TILE - 7, TILE, 3);
          } else if (tile === 4) {
            // Tree / stone pillar obstacle
            ctx.fillStyle = 'rgba(0,0,0,0.28)';
            ctx.beginPath();
            ctx.ellipse(px + TILE / 2, py + TILE - 8, 16, 7, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = '#78350f';
            ctx.fillRect(px + 19, py + 24, 10, 16);
            const sway = reducedMotion ? 0 : Math.sin(ts * 0.002 + c) * 1.5;
            ctx.fillStyle = palette.treeTop;
            ctx.beginPath();
            ctx.arc(px + TILE / 2 + sway, py + 20, 17, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = palette.treeLight;
            ctx.beginPath();
            ctx.arc(px + TILE / 2 - 4 + sway, py + 16, 9, 0, Math.PI * 2);
            ctx.fill();
          } else if (tile === 5 || tile === 7) {
            ctx.fillStyle = palette.plaza;
            ctx.fillRect(px + 1, py + 1, TILE - 2, TILE - 2);
            ctx.strokeStyle = tile === 7 ? palette.altarGlow : 'rgba(255,255,255,0.16)';
            ctx.lineWidth = 1;
            ctx.strokeRect(px + 4, py + 4, TILE - 8, TILE - 8);
          }
        }
      }

      // Boss Altar Magic Circle
      ctx.save();
      ctx.strokeStyle = palette.altarGlow;
      ctx.globalAlpha = 0.45 + (reducedMotion ? 0 : Math.sin(ts * 0.004) * 0.2);
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(bossRef.current.x, bossRef.current.y, 58, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();

      // Treasure Chest
      ctx.save();
      ctx.translate(chestPos.x, chestPos.y);
      ctx.fillStyle = chestOpenedRef.current ? '#64748b' : '#b45309';
      ctx.beginPath();
      ctx.roundRect(-14, -10, 28, 20, 4);
      ctx.fill();
      ctx.fillStyle = chestOpenedRef.current ? '#94a3b8' : '#fbbf24';
      ctx.fillRect(-14, -2, 28, 4);
      ctx.fillRect(-3, -4, 6, 8);
      ctx.restore();

      // NPC Guide at Shrine
      drawNpcSprite(ctx, npcPos.x, npcPos.y, ts, activeQuest.npc_name.split(' ')[0]);

      // Click target ring
      if (clickTargetRef.current) {
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.85)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(clickTargetRef.current.x, clickTargetRef.current.y, 12, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Depth-sorted entities (Hero & Boss by Y)
      const hero = heroRef.current;
      const boss = bossRef.current;
      const drawBoss = () => {
        const bob = reducedMotion ? 0 : Math.sin(ts / 340) * 5;
        const shakeX = boss.shake > 0 ? (Math.random() - 0.5) * 12 : 0;
        if (bossImg.complete && bossImg.naturalWidth > 0) {
          ctx.drawImage(bossImg, boss.x - 46 + shakeX, boss.y - 46 + bob, 92, 92);
        } else {
          ctx.fillStyle = '#e11d48';
          ctx.beginPath();
          ctx.arc(boss.x + shakeX, boss.y + bob, 32, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.fillStyle = 'rgba(15,23,42,0.85)';
        ctx.fillRect(boss.x - 44, boss.y - 60, 88, 9);
        ctx.fillStyle = '#ef4444';
        ctx.fillRect(boss.x - 42, boss.y - 58, 84 * Math.max(0, boss.hp / Math.max(1, boss.maxHp)), 5);
      };

      if (hero.y < boss.y) {
        drawHeroSprite(ctx, hero.x, hero.y, hero.dir, hero.walkPhase, hero.moving);
        drawBoss();
      } else {
        drawBoss();
        drawHeroSprite(ctx, hero.x, hero.y, hero.dir, hero.walkPhase, hero.moving);
      }

      // Slash FX
      if (slashFxRef.current > 0) {
        ctx.strokeStyle = '#38bdf8';
        ctx.lineWidth = 5 * (slashFxRef.current / 0.35);
        ctx.beginPath();
        ctx.moveTo(hero.x, hero.y - 6);
        ctx.lineTo(boss.x, boss.y);
        ctx.stroke();
      }

      // Particles
      particlesRef.current.forEach((p) => {
        ctx.globalAlpha = Math.max(0, p.life / p.maxLife);
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.globalAlpha = 1;

      ctx.restore(); // end camera transform

      // Minimap overlay top-right
      const mmW = 120;
      const mmH = 80;
      const mmX = viewW - mmW - 10;
      const mmY = 10;
      ctx.fillStyle = 'rgba(15, 23, 42, 0.78)';
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.45)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(mmX, mmY, mmW, mmH, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#38bdf8';
      ctx.fillRect(mmX + (npcPos.x / WORLD_W) * mmW - 2, mmY + (npcPos.y / WORLD_H) * mmH - 2, 4, 4);
      ctx.fillStyle = '#ef4444';
      ctx.fillRect(mmX + (boss.x / WORLD_W) * mmW - 3, mmY + (boss.y / WORLD_H) * mmH - 3, 6, 6);
      ctx.fillStyle = '#34d399';
      ctx.beginPath();
      ctx.arc(mmX + (hero.x / WORLD_W) * mmW, mmY + (hero.y / WORLD_H) * mmH, 3.5, 0, Math.PI * 2);
      ctx.fill();

      if (pausedRef.current) {
        ctx.fillStyle = 'rgba(15,23,42,0.74)';
        ctx.fillRect(0, 0, viewW, viewH);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 22px system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG — BẤM ESC ĐỂ TIẾP TỤC', viewW / 2, viewH / 2);
      }

      rafId = window.requestAnimationFrame(frame);
    };

    rafId = window.requestAnimationFrame(frame);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
      window.removeEventListener('blur', handleBlur);
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [activeQuest, chestPos.x, chestPos.y, handleInteract, npcPos.x, npcPos.y, reducedMotion, saveState.regionIdx]);

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const worldX = (e.clientX - rect.left) * scaleX + cameraRef.current.x;
    const worldY = (e.clientY - rect.top) * scaleY + cameraRef.current.y;
    clickTargetRef.current = {
      x: Math.max(TILE, Math.min(WORLD_W - TILE, worldX)),
      y: Math.max(TILE, Math.min(WORLD_H - TILE, worldY)),
    };
  };

  const handleUseCharm = (item: string) => {
    if (heroHp < 100) {
      const nextHp = Math.min(100, heroHp + 25);
      heroRef.current.hp = nextHp;
      setHeroHp(nextHp);
      playGameSfx(sfxEnabled, 'combo', audioCtxRef);
      setMapNotice(`✨ Dùng ${item}: hồi +25 HP!`);
    } else if (battleOpen && !hintRevealed) {
      setHintRevealed(true);
      playGameSfx(sfxEnabled, 'hit', audioCtxRef);
    }
  };

  const handleAnswerResult = useCallback(
    (isCorrect: boolean, correctText: string, hintVi?: string) => {
      if (!activeQuest) return;
      const list = activeQuest.challenges || [];
      let nextScore = score;
      let nextCorrect = correct;
      let nextMaxCombo = maxCombo;
      let nextBossHp = bossRef.current.hp;

      if (isCorrect) {
        const nextCombo = combo + 1;
        nextMaxCombo = Math.max(maxCombo, nextCombo);
        nextCorrect = correct + 1;
        const dmg = Math.ceil((activeQuest.boss_hp || 100) / Math.max(1, list.length));
        nextBossHp = Math.max(0, bossRef.current.hp - dmg);
        bossRef.current.hp = nextBossHp;
        bossRef.current.shake = 0.35;
        slashFxRef.current = 0.35;
        nextScore = score + 30 + nextCombo * 10;
        setCombo(nextCombo);
        setMaxCombo(nextMaxCombo);
        setCorrect(nextCorrect);
        setBossHp(nextBossHp);
        setScore(nextScore);
        spawnBurst(bossRef.current.x, bossRef.current.y, '#34d399');
        playGameSfx(sfxEnabled, nextCombo >= 2 ? 'combo' : 'hit', audioCtxRef);
        zopaBus.emitEvent('answer_correct', { gameId: 'odyssey', combo: nextCombo });
        void zopaAudio.playTts(correctText, accent, 1.0);
        setFeedback({
          ok: true,
          text: `Chính xác! Gây ${dmg} sát thương${hintVi ? ` — ${hintVi}` : ''}`,
        });
      } else {
        setCombo(0);
        const nextHeroHp = Math.max(10, heroRef.current.hp - 15);
        heroRef.current.hp = nextHeroHp;
        setHeroHp(nextHeroHp);
        spawnBurst(heroRef.current.x, heroRef.current.y, '#f87171');
        playGameSfx(sfxEnabled, 'miss', audioCtxRef);
        zopaBus.emitEvent('answer_incorrect', { gameId: 'odyssey' });
        setFeedback({
          ok: false,
          text: `Đáp án đúng: ${correctText}${hintVi ? ` — ${hintVi}` : ''}`,
        });
      }

      const nextIdx = challengeIdx + 1;
      window.setTimeout(() => {
        setFeedback(null);
        if (nextIdx >= list.length || nextBossHp <= 0) {
          const gained = nextScore + 100;
          const nextSave: SaveState = {
            regionIdx: saveState.regionIdx,
            xp: saveState.xp + gained,
            highScore: Math.max(saveState.highScore, gained),
            cleared: saveState.cleared.includes(activeQuest.slug)
              ? saveState.cleared
              : [...saveState.cleared, activeQuest.slug],
            inventory: saveState.inventory.includes(activeQuest.reward_item)
              ? saveState.inventory
              : [...saveState.inventory, activeQuest.reward_item],
          };
          setSaveState(nextSave);
          setRegionCleared(true);
          playGameSfx(sfxEnabled, 'victory', audioCtxRef);
          zopaBus.emitEvent('game_win', { gameId: 'odyssey', slug: activeQuest.slug, score: gained });
          void persistSave(nextSave);
          void apiPost('/api/games/complete', {
            mode: 'vocab_blitz',
            cefr,
            score: nextSave.highScore,
            correct: nextCorrect,
            total: Math.max(1, list.length),
            max_combo: nextMaxCombo,
            duration_sec: Math.max(10, Math.round((Date.now() - startTimeRef.current) / 1000)),
          })
            .then(() => onStatsUpdated?.())
            .catch(() => {});
        } else {
          setChallengeIdx(nextIdx);
        }
      }, 900);
    },
    [
      accent,
      activeQuest,
      cefr,
      challengeIdx,
      combo,
      correct,
      maxCombo,
      onStatsUpdated,
      persistSave,
      saveState,
      score,
      sfxEnabled,
      spawnBurst,
    ]
  );

  if (!activeQuest) {
    return (
      <div className="zopa-card p-8 text-center space-y-3">
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Chưa tải được dữ liệu vùng đất Word Odyssey.
        </p>
        <button
          type="button"
          onClick={onBackToHub}
          className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
        >
          ← Quay lại Game Hub
        </button>
      </div>
    );
  }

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
            <div className="text-[11px] font-mono uppercase tracking-wider text-emerald-600 dark:text-emerald-400 font-bold">
              TILEMAP 2D RPG • CEFR {cefr}
            </div>
            <h2 className="text-lg font-extrabold">Word Odyssey RPG</h2>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {fps > 0 && (
            <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-mono text-[11px] font-bold">
              {fps} fps (đo thực tế)
            </span>
          )}
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 text-xs font-bold"
          >
            {paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {paused ? 'Tiếp tục (Esc)' : 'Tạm dừng (Esc)'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 zopa-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              {quests.map((item, idx) => {
                const isActive = idx === saveState.regionIdx % quests.length;
                const isDone = saveState.cleared.includes(item.slug);
                return (
                  <button
                    key={item.slug}
                    type="button"
                    onClick={() => {
                      playGameSfx(sfxEnabled, 'key', audioCtxRef);
                      const next = { ...saveState, regionIdx: idx };
                      setSaveState(next);
                      void persistSave(next);
                    }}
                    className={`px-3 py-1 rounded-full font-bold transition ${
                      isActive
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                    }`}
                  >
                    {isDone ? '🏆' : '🗺️'} {item.cefr}: {item.title.split('—')[0].trim()}
                  </button>
                );
              })}
            </div>
            <div className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
              {loadingSave ? 'Đang đồng bộ...' : `RPG XP: ${saveState.xp}`}
            </div>
          </div>

          <div className="relative rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-950">
            <canvas
              ref={canvasRef}
              width={760}
              height={380}
              onClick={handleCanvasClick}
              className="w-full h-auto block cursor-pointer"
            />
            <div className="absolute top-3 left-3 flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-900/85 text-white text-[11px] font-mono">
                <Heart className="w-3 h-3 text-emerald-400" />
                HP: {heroHp}%
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-rose-950/85 text-rose-200 text-[11px] font-mono">
                {activeQuest.boss_name}: {bossHp}/{activeQuest.boss_hp || 100}
              </span>
            </div>

            {nearbyInteract && !battleOpen && (
              <button
                type="button"
                onClick={handleInteract}
                className="absolute bottom-3 left-1/2 -translate-x-1/2 px-4 py-1.5 rounded-full bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-extrabold shadow-lg"
              >
                {nearbyInteract === 'boss'
                  ? `⚔️ Nhấn E / Space thách đấu ${activeQuest.boss_name}`
                  : nearbyInteract === 'chest'
                  ? '📦 Nhấn E / Space mở rương báu (+HP & Điểm)'
                  : `💬 Nhấn E / Space nói chuyện với ${activeQuest.npc_name}`}
              </button>
            )}
          </div>

          {mapNotice && (
            <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-500/30 text-xs font-semibold text-amber-700 dark:text-amber-300">
              {mapNotice}
            </div>
          )}

          {/* Controls + Touch D-pad */}
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
            <div className="flex items-center gap-3">
              <div className="grid grid-cols-3 gap-1 w-24 select-none">
                <span />
                <button
                  type="button"
                  aria-label="Đi lên"
                  onPointerDown={() => { dpadDirRef.current = { dx: 0, dy: -1 }; }}
                  onPointerUp={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  onPointerLeave={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 flex justify-center"
                >
                  <ArrowUp className="w-3.5 h-3.5" />
                </button>
                <span />
                <button
                  type="button"
                  aria-label="Sang trái"
                  onPointerDown={() => { dpadDirRef.current = { dx: -1, dy: 0 }; }}
                  onPointerUp={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  onPointerLeave={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 flex justify-center"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  aria-label="Đi xuống"
                  onPointerDown={() => { dpadDirRef.current = { dx: 0, dy: 1 }; }}
                  onPointerUp={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  onPointerLeave={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 flex justify-center"
                >
                  <ArrowDown className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  aria-label="Sang phải"
                  onPointerDown={() => { dpadDirRef.current = { dx: 1, dy: 0 }; }}
                  onPointerUp={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  onPointerLeave={() => { dpadDirRef.current = { dx: 0, dy: 0 }; }}
                  className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 flex justify-center"
                >
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
              <span>
                <strong>WASD / Mũi tên</strong> hoặc <strong>Click bản đồ</strong> qua cầu gỗ (tránh sông &amp; cây).{' '}
                <strong>E / Space</strong> để tương tác.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setBattleOpen(true)}
              className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-gradient-to-r from-indigo-600 to-violet-600 text-white font-bold text-xs shadow-sm hover:opacity-95"
            >
              <Swords className="w-3.5 h-3.5" />
              Thách đấu {activeQuest.boss_name}
            </button>
          </div>
        </div>

        <div className="lg:col-span-4 zopa-card p-4 space-y-4">
          <div className="flex items-center gap-3">
            <img
              src={activeQuest.boss_asset}
              alt={activeQuest.boss_name}
              className="w-14 h-14 rounded-xl bg-slate-900 p-1.5 object-contain shrink-0"
            />
            <div className="min-w-0">
              <div className="text-[11px] font-mono text-emerald-600 dark:text-emerald-400 font-bold truncate">
                NPC: {activeQuest.npc_name}
              </div>
              <div className="text-sm font-bold truncate">{activeQuest.title}</div>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-xs space-y-1.5">
            <p className="font-medium italic">&ldquo;{activeQuest.npc_intro}&rdquo;</p>
            <p className="text-slate-500 dark:text-slate-400">{activeQuest.npc_intro_vi}</p>
            <button
              type="button"
              onClick={() => void zopaAudio.playTts(activeQuest.npc_intro, accent, 1.0)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-bold text-[11px]"
            >
              <Volume2 className="w-3 h-3" />
              Nghe NPC nói ({accent})
            </button>
          </div>

          <div className="border-t border-slate-200 dark:border-slate-800 pt-3 space-y-3">
            {regionCleared ? (
              <div className="p-4 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 space-y-2.5">
                <div className="flex items-center gap-1.5 font-extrabold text-emerald-700 dark:text-emerald-300">
                  <Trophy className="w-4 h-4" />
                  Chiến thắng {activeQuest.boss_name}!
                </div>
                <p className="text-xs">
                  Nhận báu vật: <strong>{activeQuest.reward_item}</strong> (+{score + 100} RPG XP)
                </p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      const next = {
                        ...saveState,
                        regionIdx: (saveState.regionIdx + 1) % quests.length,
                      };
                      setSaveState(next);
                      void persistSave(next);
                    }}
                    className="px-3.5 py-1.5 rounded-xl bg-indigo-600 text-white text-xs font-bold"
                  >
                    Vùng kế tiếp →
                  </button>
                  <button
                    type="button"
                    onClick={() => resetRegionState(activeQuest)}
                    className="px-3.5 py-1.5 rounded-xl bg-slate-200 dark:bg-slate-800 text-xs font-bold"
                  >
                    Chơi lại
                  </button>
                </div>
              </div>
            ) : !battleOpen ? (
              <div className="text-xs text-slate-500 dark:text-slate-400 space-y-2">
                <p>
                  Khám phá bản đồ, ghé thăm <strong>{activeQuest.npc_name}</strong> hoặc rương báu, sau đó qua cầu gỗ
                  tiến tới vòng tròn phép thuật phía Đông để đấu <strong>{activeQuest.boss_name}</strong>!
                </p>
              </div>
            ) : activeChallenge ? (
              <div className="space-y-3">
                <div className="flex justify-between text-[11px] font-mono text-indigo-600 dark:text-indigo-400 font-bold">
                  <span>
                    ĐÒN ĐÁNH {challengeIdx + 1}/{activeQuest.challenges.length} •{' '}
                    {(activeChallenge.type || 'quiz').toUpperCase()}
                  </span>
                  <span>Combo x{combo}</span>
                </div>

                {hintRevealed && activeChallenge.hint_vi && (
                  <div className="p-2 rounded-xl bg-amber-500/15 text-xs text-amber-700 dark:text-amber-300 font-semibold">
                    💡 Gợi ý báu vật: {activeChallenge.hint_vi}
                  </div>
                )}

                {activeChallenge.type === 'sentence' ? (
                  <div className="space-y-2.5">
                    <div className="p-2.5 rounded-xl bg-amber-500/10 text-xs font-semibold">
                      🇻🇳 {activeChallenge.meaning_vi}
                    </div>
                    <div className="min-h-[44px] p-2 rounded-xl border border-dashed border-indigo-400 flex flex-wrap gap-1.5 bg-slate-50 dark:bg-slate-800/50">
                      {builtTokens.map((b, i) => (
                        <button
                          key={`${b.idx}_${i}`}
                          type="button"
                          onClick={() =>
                            setBuiltTokens((prev) => prev.filter((_, pi) => pi !== i))
                          }
                          className="px-2 py-0.5 rounded bg-indigo-600 text-white text-xs font-bold"
                        >
                          {b.tok}
                        </button>
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {shuffledSentenceTokens.map((item) => {
                        const used = builtTokens.some((b) => b.idx === item.origIdx);
                        return (
                          <button
                            key={item.origIdx}
                            type="button"
                            disabled={used || Boolean(feedback)}
                            onClick={() => {
                              playGameSfx(sfxEnabled, 'key', audioCtxRef);
                              setBuiltTokens((prev) => [
                                ...prev,
                                { idx: item.origIdx, tok: item.tok },
                              ]);
                            }}
                            className={`px-2.5 py-1 rounded-lg text-xs font-bold transition ${
                              used
                                ? 'opacity-35 bg-slate-200 dark:bg-slate-800'
                                : 'bg-indigo-500/15 hover:bg-indigo-500/30 text-indigo-700 dark:text-indigo-300'
                            }`}
                          >
                            {item.tok}
                          </button>
                        );
                      })}
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => setBuiltTokens([])}
                        className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-semibold"
                      >
                        Xóa
                      </button>
                      <button
                        type="button"
                        disabled={Boolean(feedback)}
                        onClick={() => {
                          const rawToks =
                            activeChallenge.sentence_en?.match(/[A-Za-z0-9'’-]+|[.,!?;:]/g) || [];
                          const ok =
                            builtTokens.map((x) => x.tok).join(' ') === rawToks.join(' ');
                          handleAnswerResult(
                            ok,
                            activeChallenge.sentence_en || '',
                            activeChallenge.hint_vi
                          );
                        }}
                        className="flex-1 px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-bold"
                      >
                        ⚔️ Tung chiêu!
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {activeChallenge.type === 'listening' ? (
                      <div className="p-3 rounded-xl bg-indigo-500/10 flex items-center justify-between gap-2">
                        <span className="text-xs font-bold">
                          Nghe từ khóa {activeChallenge.ipa || ''}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            void zopaAudio.playWord(activeChallenge.word || '', accent, 1.0)
                          }
                          className="px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold"
                        >
                          🔊 Phát âm
                        </button>
                      </div>
                    ) : (
                      <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-sm font-bold">
                        {activeChallenge.prompt}
                      </div>
                    )}
                    <div className="grid grid-cols-1 gap-1.5">
                      {shuffledOptions.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          disabled={Boolean(feedback)}
                          onClick={() =>
                            handleAnswerResult(
                              opt === activeChallenge.answer,
                              activeChallenge.answer || '',
                              activeChallenge.hint_vi
                            )
                          }
                          className="text-left px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 hover:border-indigo-500 border border-slate-200 dark:border-slate-700 text-xs font-semibold transition"
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {feedback && (
                  <div
                    className={`p-2.5 rounded-xl text-xs font-semibold ${
                      feedback.ok
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                        : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                    }`}
                  >
                    {feedback.ok ? '✅ ' : '❌ '}
                    {feedback.text}
                  </div>
                )}
              </div>
            ) : null}
          </div>

          <div className="border-t border-slate-200 dark:border-slate-800 pt-3">
            <div className="flex items-center gap-1.5 text-[11px] font-mono uppercase text-slate-500 mb-1.5">
              <Shield className="w-3.5 h-3.5 text-amber-500" />
              Kho báu ({saveState.inventory.length}/4) — bấm để hồi HP/gợi ý
            </div>
            <div className="flex flex-wrap gap-1.5">
              {saveState.inventory.length ? (
                saveState.inventory.map((it) => (
                  <button
                    key={it}
                    type="button"
                    onClick={() => handleUseCharm(it)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/15 hover:bg-amber-500/25 text-amber-700 dark:text-amber-300 text-[11px] font-bold transition"
                  >
                    <Sparkles className="w-3 h-3" />
                    {it}
                  </button>
                ))
              ) : (
                <span className="text-xs text-slate-400">Chưa có vật phẩm nào</span>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default WordOdysseyCanvas;
