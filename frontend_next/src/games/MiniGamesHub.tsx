import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  Award,
  Briefcase,
  Building2,
  CheckCircle2,
  Coffee,
  Compass,
  Eraser,
  GraduationCap,
  Hammer,
  Headphones,
  MapPin,
  MessageSquare,
  Palette,
  Plane,
  Radio,
  School,
  ShoppingBag,
  Sparkles,
  Star,
  Volume2,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import { playGameSfx } from './WordOdysseyCanvas';

export type MiniGameId =
  | 'little_explorers'
  | 'spelling_kingdom'
  | 'english_life'
  | 'listening_adventure';

export interface LifeScenario {
  id: number | string;
  slug: string;
  title: string;
  setting: string;
  npc_name: string;
  cefr: string;
  art_asset: string;
  start_node: string;
  nodes: Record<
    string,
    {
      speaker: string;
      line_en: string;
      line_vi: string;
      choices: Array<{
        text_en: string;
        tone: string;
        score: number;
        feedback_vi: string;
        next: string;
      }>;
    }
  >;
}

export interface MiniGamesHubProps {
  initialMode: MiniGameId;
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  lifeScenarios: LifeScenario[];
  onBackToHub: () => void;
  onStatsUpdated?: () => void;
}

const EXPLORER_CARDS = [
  { letter: 'A', phoneme: '/æ/', word: 'Apple', ipa: '/ˈæp.əl/', vi: 'Quả táo đỏ', color: '#ef4444', svg: '/assets/v5-preschool/apple.svg', strokeHint: 'Nét 1: chéo xuống trái • Nét 2: chéo xuống phải • Nét 3: gạch ngang' },
  { letter: 'B', phoneme: '/b/', word: 'Ball', ipa: '/bɔːl/', vi: 'Quả bóng', color: '#3b82f6', svg: '/assets/v5-preschool/ball.svg', strokeHint: 'Nét 1: sổ thẳng từ trên xuống • Nét 2 & 3: hai vòng cung sang phải' },
  { letter: 'C', phoneme: '/k/', word: 'Cat', ipa: '/kæt/', vi: 'Chú mèo', color: '#f59e0b', svg: '/assets/v5-preschool/cat.svg', strokeHint: 'Một nét cong mở rộng từ trên xuống dưới sang phải' },
  { letter: 'D', phoneme: '/d/', word: 'Duck', ipa: '/dʌk/', vi: 'Chú vịt', color: '#10b981', svg: '/assets/v5-preschool/duck.svg', strokeHint: 'Nét 1: sổ thẳng • Nét 2: vòng cung lớn nối từ đỉnh xuống đáy' },
  { letter: 'F', phoneme: '/f/', word: 'Fish', ipa: '/fɪʃ/', vi: 'Chú cá', color: '#06b6d4', svg: '/assets/v5-preschool/fish.svg', strokeHint: 'Nét 1: sổ thẳng • Nét 2: gạch ngang trên • Nét 3: gạch ngang giữa' },
  { letter: 'S', phoneme: '/s/', word: 'Sun', ipa: '/sʌn/', vi: 'Mặt trời', color: '#f97316', svg: '/assets/v5-preschool/sun.svg', strokeHint: 'Một nét uốn lượn mềm mại từ phải qua trái rồi vòng xuống' },
];

export const MiniGamesHub: React.FC<MiniGamesHubProps> = ({
  initialMode,
  cefr,
  accent,
  sfxEnabled,
  reducedMotion,
  lifeScenarios,
  onBackToHub,
  onStatsUpdated,
}) => {
  const [mode, setMode] = useState<MiniGameId>(initialMode);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    zopaBus.setModuleContext('games');
    return () => zopaAudio.stopAll();
  }, []);

  const tabs: Array<{ id: MiniGameId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: 'little_explorers', label: 'Little Explorers', icon: Palette },
    { id: 'spelling_kingdom', label: 'Spelling Kingdom', icon: Hammer },
    { id: 'english_life', label: 'English Life', icon: MessageSquare },
    { id: 'listening_adventure', label: 'Listening Sonar', icon: Headphones },
  ];

  return (
    <div className="space-y-4">
      <div className="aurora-glass rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/80 hover:bg-white dark:bg-slate-800/80 dark:hover:bg-slate-700 text-xs font-bold border border-slate-200/70 dark:border-slate-700"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Game Hub
          </button>
          <div className="flex flex-wrap gap-1.5">
            {tabs.map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setMode(t.id)}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-bold transition ${
                    mode === t.id
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'bg-white/70 dark:bg-slate-800/80 text-slate-700 dark:text-slate-300 border border-slate-200/70 dark:border-slate-700'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>
        </div>
        <span className="text-xs font-mono font-bold text-slate-500">CEFR {cefr}</span>
      </div>

      {mode === 'little_explorers' && (
        <LittleExplorersPanel accent={accent} sfxEnabled={sfxEnabled} onStatsUpdated={onStatsUpdated} />
      )}
      {mode === 'spelling_kingdom' && (
        <SpellingKingdomPanel
          cefr={cefr}
          accent={accent}
          sfxEnabled={sfxEnabled}
          reducedMotion={reducedMotion}
          onStatsUpdated={onStatsUpdated}
        />
      )}
      {mode === 'english_life' && (
        <EnglishLifePanel
          cefr={cefr}
          accent={accent}
          sfxEnabled={sfxEnabled}
          reducedMotion={reducedMotion}
          scenarios={lifeScenarios}
          onStatsUpdated={onStatsUpdated}
        />
      )}
      {mode === 'listening_adventure' && (
        <ListeningSonarPanel
          cefr={cefr}
          accent={accent}
          sfxEnabled={sfxEnabled}
          reducedMotion={reducedMotion}
          onStatsUpdated={onStatsUpdated}
        />
      )}
    </div>
  );
};

/* ---------------- 1. LITTLE EXPLORERS (TRACING + PHONICS MATCHING) ---------------- */
const LittleExplorersPanel: React.FC<{
  accent: PreferredAccent;
  sfxEnabled: boolean;
  onStatsUpdated?: () => void;
}> = ({ accent, sfxEnabled, onStatsUpdated }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const inkRef = useRef<HTMLCanvasElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const drawingRef = useRef(false);
  const lastPtRef = useRef<{ x: number; y: number } | null>(null);

  const [activity, setActivity] = useState<'trace' | 'match'>('trace');
  const [cardIdx, setCardIdx] = useState(0);
  const [strokes, setStrokes] = useState(0);
  const [stars, setStars] = useState(0);
  const [hintMsg, setHintMsg] = useState('');
  const [matchResult, setMatchResult] = useState<'idle' | 'ok' | 'try'>('idle');

  const card = EXPLORER_CARDS[cardIdx];

  const matchChoices = useMemo(() => {
    const others = EXPLORER_CARDS.filter((c) => c.letter !== card.letter);
    const picks = [card, others[cardIdx % others.length], others[(cardIdx + 2) % others.length]];
    return [...picks].sort((a, b) => a.word.localeCompare(b.word));
  }, [card, cardIdx]);

  const clearInk = useCallback(() => {
    const ink = inkRef.current;
    if (ink) {
      ink.getContext('2d')?.clearRect(0, 0, ink.width, ink.height);
    }
    setStrokes(0);
    setHintMsg('');
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    if (!inkRef.current) {
      inkRef.current = document.createElement('canvas');
      inkRef.current.width = canvas.width;
      inkRef.current.height = canvas.height;
    }
    clearInk();
  }, [cardIdx, clearInk]);

  useEffect(() => {
    if (activity !== 'trace') return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    const draw = () => {
      const w = canvas.width;
      const h = canvas.height;
      ctx.fillStyle = '#fffbeb';
      ctx.fillRect(0, 0, w, h);

      ctx.strokeStyle = '#fde68a';
      ctx.lineWidth = 2;
      ctx.setLineDash([8, 8]);
      for (const gy of [60, h / 2, h - 60]) {
        ctx.beginPath();
        ctx.moveTo(20, gy);
        ctx.lineTo(w - 20, gy);
        ctx.stroke();
      }
      ctx.setLineDash([]);

      ctx.fillStyle = 'rgba(148,163,184,0.28)';
      ctx.font = 'bold 190px "Plus Jakarta Sans", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(`${card.letter}${card.letter.toLowerCase()}`, w / 2, h / 2 + 8);

      ctx.fillStyle = card.color;
      ctx.beginPath();
      ctx.arc(w / 2 - 78, 72, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 10px sans-serif';
      ctx.fillText('1', w / 2 - 78, 73);

      if (inkRef.current) {
        ctx.drawImage(inkRef.current, 0, 0);
      }
      rafId = window.requestAnimationFrame(draw);
    };
    rafId = window.requestAnimationFrame(draw);
    return () => window.cancelAnimationFrame(rafId);
  }, [activity, card.color, card.letter]);

  const getPt = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    return {
      x: (e.clientX - rect.left) * (canvas.width / rect.width),
      y: (e.clientY - rect.top) * (canvas.height / rect.height),
    };
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 aurora-glass rounded-2xl p-3">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setActivity('trace')}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activity === 'trace'
                ? 'bg-amber-500 text-white shadow-sm'
                : 'bg-white/80 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Palette className="w-3.5 h-3.5" />
            Tập viết chữ cái
          </button>
          <button
            type="button"
            onClick={() => {
              setActivity('match');
              setMatchResult('idle');
              void zopaAudio.playWord(card.word, accent, 0.65);
            }}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activity === 'match'
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'bg-white/80 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Headphones className="w-3.5 h-3.5" />
            Nghe &amp; Ghép hình Phonics
          </button>
        </div>
        <div className="inline-flex items-center gap-1.5 text-xs font-bold text-amber-600 dark:text-amber-400 px-3">
          <Star className="w-4 h-4 fill-amber-400 text-amber-500" />
          Ngôi sao của bé: {stars} (Không tính giờ)
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-3">
          {activity === 'trace' ? (
            <>
              <div className="flex items-center justify-between">
                <div className="text-xs font-mono font-bold text-amber-600 uppercase">
                  Bảng Tập Viết Chữ Cái ({card.letter}{card.letter.toLowerCase()})
                </div>
                <span className="text-[11px] text-slate-500">{card.strokeHint}</span>
              </div>

              <div className="rounded-2xl overflow-hidden border-2 border-amber-300 bg-amber-50">
                <canvas
                  ref={canvasRef}
                  width={540}
                  height={300}
                  onPointerDown={(e) => {
                    drawingRef.current = true;
                    lastPtRef.current = getPt(e);
                    setStrokes((s) => s + 1);
                    setHintMsg('');
                  }}
                  onPointerMove={(e) => {
                    if (!drawingRef.current || !lastPtRef.current || !inkRef.current) return;
                    const pt = getPt(e);
                    const ictx = inkRef.current.getContext('2d');
                    if (ictx) {
                      ictx.strokeStyle = card.color;
                      ictx.lineWidth = 14;
                      ictx.lineCap = 'round';
                      ictx.beginPath();
                      ictx.moveTo(lastPtRef.current.x, lastPtRef.current.y);
                      ictx.lineTo(pt.x, pt.y);
                      ictx.stroke();
                    }
                    lastPtRef.current = pt;
                  }}
                  onPointerUp={() => {
                    drawingRef.current = false;
                    lastPtRef.current = null;
                  }}
                  onPointerLeave={() => {
                    drawingRef.current = false;
                    lastPtRef.current = null;
                  }}
                  className="w-full h-auto block touch-none cursor-crosshair"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={clearInk}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-bold min-h-[44px]"
                >
                  <Eraser className="w-4 h-4" />
                  Viết lại
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (strokes < 1) {
                      setHintMsg('Bé hãy tô nét lên chữ cái trước nhé!');
                      return;
                    }
                    const nextStars = stars + 25;
                    setStars(nextStars);
                    playGameSfx(sfxEnabled, 'victory', audioCtxRef);
                    zopaBus.emitEvent('answer_correct', { gameId: 'little_explorers', letter: card.letter });
                    void zopaAudio.playWord(card.word, accent, 0.75);
                    void apiPut('/api/games/save/little_explorers', {
                      state: { lastIdx: cardIdx, stars: nextStars },
                      high_score: nextStars,
                    })
                      .then(() => onStatsUpdated?.())
                      .catch(() => {});
                    setCardIdx((i) => (i + 1) % EXPLORER_CARDS.length);
                  }}
                  className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 text-white text-xs font-bold min-h-[44px]"
                >
                  <Sparkles className="w-4 h-4" />
                  Hoàn thành chữ này!
                </button>
              </div>
              {hintMsg && <p className="text-xs font-semibold text-amber-600">{hintMsg}</p>}
            </>
          ) : (
            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-extrabold">
                    Bé hãy nghe phát âm chậm và chọn bức tranh đúng nhé!
                  </div>
                  <div className="text-xs text-slate-500">
                    Âm vị: <span className="font-mono font-bold">{card.phoneme}</span> • Nghĩa: {card.vi}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(card.word, accent, 0.65)}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-emerald-600 text-white text-xs font-extrabold min-h-[44px]"
                >
                  <Volume2 className="w-4 h-4" />
                  Nghe chậm 0.65x
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {matchChoices.map((choice) => (
                  <button
                    key={choice.letter}
                    type="button"
                    onClick={() => {
                      if (choice.letter === card.letter) {
                        setMatchResult('ok');
                        const nextStars = stars + 20;
                        setStars(nextStars);
                        playGameSfx(sfxEnabled, 'victory', audioCtxRef);
                        zopaBus.emitEvent('answer_correct', { gameId: 'little_explorers', word: card.word });
                        void zopaAudio.playWord(card.word, accent, 0.75);
                        void apiPut('/api/games/save/little_explorers', {
                          state: { lastIdx: cardIdx, stars: nextStars },
                          high_score: nextStars,
                        }).catch(() => {});
                        window.setTimeout(() => {
                          setMatchResult('idle');
                          setCardIdx((i) => (i + 1) % EXPLORER_CARDS.length);
                        }, 900);
                      } else {
                        setMatchResult('try');
                        playGameSfx(sfxEnabled, 'key', audioCtxRef);
                        zopaBus.emitEvent('answer_incorrect', { gameId: 'little_explorers', word: choice.word });
                      }
                    }}
                    className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 border-2 border-slate-200 dark:border-slate-700 hover:border-emerald-500 flex flex-col items-center gap-2 transition min-h-[140px]"
                  >
                    <img
                      src={choice.svg}
                      alt={choice.word}
                      className="w-20 h-20 object-contain rounded-xl bg-white p-2 shadow-sm"
                    />
                    <span className="text-sm font-extrabold">{choice.word}</span>
                  </button>
                ))}
              </div>

              {matchResult === 'ok' && (
                <div className="p-3 rounded-xl bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 text-xs font-bold flex items-center justify-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" />
                  Tuyệt vời! Đó chính là {card.word} ({card.vi})!
                </div>
              )}
              {matchResult === 'try' && (
                <div className="p-3 rounded-xl bg-amber-500/15 text-amber-700 dark:text-amber-300 text-xs font-bold text-center">
                  Chưa đúng rồi, bé bấm nghe lại rồi chọn bức tranh {card.vi} nhé!
                </div>
              )}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {EXPLORER_CARDS.map((c, i) => (
              <button
                key={c.letter}
                type="button"
                onClick={() => {
                  setCardIdx(i);
                  setMatchResult('idle');
                }}
                className={`px-3.5 py-2 rounded-xl text-sm font-extrabold min-h-[44px] ${
                  i === cardIdx
                    ? 'bg-amber-500 text-white'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200'
                }`}
              >
                {c.letter}
              </button>
            ))}
          </div>

          <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 space-y-2.5 text-center">
            <img
              src={card.svg}
              alt={card.word}
              className="w-24 h-24 mx-auto object-contain rounded-xl bg-white p-2 shadow-sm"
            />
            <div className="text-4xl font-extrabold" style={{ color: card.color }}>
              {card.letter}
              {card.letter.toLowerCase()}
            </div>
            <div className="text-xs font-mono text-slate-500">
              Tên chữ: <strong>{card.letter}</strong> • Âm vị: <strong>{card.phoneme}</strong>
            </div>
            <div className="text-xl font-extrabold">{card.word}</div>
            <div className="text-xs font-mono text-indigo-600 dark:text-indigo-400">{card.ipa}</div>
            <div className="text-sm font-semibold text-emerald-600 dark:text-emerald-400">
              {card.vi}
            </div>
            <div className="flex justify-center gap-2 pt-1">
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(card.word, accent, 1.0)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-indigo-600 text-white text-xs font-bold min-h-[40px]"
              >
                <Volume2 className="w-3.5 h-3.5" />
                Nghe chuẩn
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(card.word, accent, 0.65)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 text-xs font-bold min-h-[40px]"
              >
                <Volume2 className="w-3.5 h-3.5" />
                Chậm 0.65x
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

/* ---------------- 2. SPELLING KINGDOM (CASTLE CLIMB + LETTER ANVIL FX) ---------------- */
interface SpellingItem {
  id: number | string;
  word?: string;
  answer?: string;
  ipa?: string;
  meaning_vi?: string;
  hint_sentence?: string;
  trap_note_vi?: string;
  cefr?: string;
  options?: string[];
}

const SpellingKingdomPanel: React.FC<{
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onStatsUpdated?: () => void;
}> = ({ cefr, accent, sfxEnabled, reducedMotion, onStatsUpdated }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const sparksRef = useRef<Array<{ x: number; y: number; vx: number; vy: number; life: number; color: string }>>([]);
  const hammerSwingRef = useRef(0);
  const forgeProgressRef = useRef(0);
  const climbVisualRef = useRef(0);

  const [items, setItems] = useState<SpellingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [idx, setIdx] = useState(0);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [typedGuess, setTypedGuess] = useState('');
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string; trap?: string } | null>(null);
  const startTsRef = useRef(Date.now());

  const loadRound = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet<{ items?: SpellingItem[] }>(
        `/api/games/round?mode=spelling_forge&cefr=${encodeURIComponent(cefr)}&count=10`
      );
      setItems(Array.isArray(res?.items) ? res.items : []);
      setIdx(0);
      setScore(0);
      setCombo(0);
      setMaxCombo(0);
      setCorrect(0);
      setTypedGuess('');
      setFeedback(null);
      forgeProgressRef.current = 0;
      climbVisualRef.current = 0;
      startTsRef.current = Date.now();
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [cefr]);

  useEffect(() => {
    void loadRound();
  }, [loadRound]);

  const current = items[idx];
  const targetWord = (current?.answer || current?.word || '').trim();
  const isFinished = !loading && items.length > 0 && idx >= items.length;

  useEffect(() => {
    if (items.length > 0) {
      forgeProgressRef.current = correct / items.length;
    }
  }, [correct, items.length]);

  // Shuffled clickable Letter Anvil tiles for tactile mobile/desktop spelling
  const anvilLetters = useMemo(() => {
    if (!targetWord) return [];
    const chars = targetWord.toLowerCase().replace(/[^a-z]/g, '').split('');
    const decoys = ['e', 'a', 'r', 's', 't', 'n'].filter((ch) => !chars.includes(ch)).slice(0, 2);
    const all = [...chars, ...decoys].map((ch, i) => ({ id: `${idx}_${i}_${ch}`, ch }));
    return all.sort((a, b) => a.ch.localeCompare(b.ch) + ((a.id.charCodeAt(0) % 3) - 1));
  }, [idx, targetWord]);

  // Animated Castle Climb + Letter Anvil Forge Canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const embers = Array.from({ length: 22 }, () => ({
      x: 55 + Math.random() * 105,
      y: 135 + Math.random() * 35,
      vy: 18 + Math.random() * 26,
      life: Math.random(),
    }));

    let rafId = 0;
    let lastTs = performance.now();
    const frame = (ts: number) => {
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;

      if (hammerSwingRef.current > 0) {
        hammerSwingRef.current = Math.max(0, hammerSwingRef.current - dt * 3.5);
      }
      climbVisualRef.current += (forgeProgressRef.current - climbVisualRef.current) * Math.min(1, dt * 5);

      sparksRef.current = sparksRef.current.filter((s) => {
        s.x += s.vx * dt;
        s.y += s.vy * dt;
        s.vy += 320 * dt;
        s.life -= dt;
        return s.life > 0;
      });
      embers.forEach((em) => {
        em.y -= em.vy * (reducedMotion ? dt * 0.25 : dt);
        em.life -= dt * 0.6;
        if (em.life <= 0 || em.y < 36) {
          em.x = 55 + Math.random() * 105;
          em.y = 158;
          em.life = 1;
        }
      });

      const w = canvas.width;
      const h = canvas.height;

      // Twilight castle sky
      const bg = ctx.createLinearGradient(0, 0, 0, h);
      bg.addColorStop(0, '#0f172a');
      bg.addColorStop(0.55, '#1e1b4b');
      bg.addColorStop(1, '#292524');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);

      // Stone wall floor
      ctx.fillStyle = '#1c1917';
      ctx.fillRect(0, h - 28, w, 28);

      // Left Glowing Hearth Furnace
      const hearthGlow = ctx.createRadialGradient(108, 145, 8, 108, 145, 110);
      hearthGlow.addColorStop(0, 'rgba(251, 146, 60, 0.72)');
      hearthGlow.addColorStop(0.6, 'rgba(234, 88, 12, 0.2)');
      hearthGlow.addColorStop(1, 'rgba(28, 25, 23, 0)');
      ctx.fillStyle = hearthGlow;
      ctx.fillRect(8, 30, 210, 140);

      ctx.fillStyle = '#44403c';
      ctx.beginPath();
      ctx.arc(108, h - 26, 52, Math.PI, 0);
      ctx.fill();
      ctx.fillStyle = '#f97316';
      ctx.beginPath();
      ctx.arc(108, h - 26, 34, Math.PI, 0);
      ctx.fill();

      embers.forEach((em) => {
        ctx.globalAlpha = Math.max(0, em.life * 0.75);
        ctx.fillStyle = '#fdba74';
        ctx.fillRect(em.x, em.y, 3, 3);
      });
      ctx.globalAlpha = 1;

      // Center Horned Blacksmith Anvil
      ctx.fillStyle = '#334155';
      ctx.fillRect(256, 140, 104, 22);
      ctx.fillStyle = '#475569';
      ctx.beginPath();
      ctx.moveTo(222, 108);
      ctx.lineTo(392, 108);
      ctx.lineTo(372, 124);
      ctx.lineTo(346, 124);
      ctx.lineTo(352, 142);
      ctx.lineTo(268, 142);
      ctx.lineTo(274, 124);
      ctx.lineTo(240, 124);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#94a3b8';
      ctx.fillRect(246, 104, 134, 6);

      // Animated Blacksmith Hammer
      ctx.save();
      const angle = -0.65 + Math.sin(hammerSwingRef.current * Math.PI) * 0.9;
      ctx.translate(364, 66);
      ctx.rotate(angle);
      ctx.fillStyle = '#92400e';
      ctx.fillRect(-58, -4, 58, 7);
      ctx.fillStyle = '#cbd5e1';
      ctx.fillRect(-68, -14, 22, 26);
      ctx.restore();

      // Right Animated Castle Climb Staircase & Tower
      const steps = 6;
      const baseX = 435;
      const stepW = 42;
      const baseY = h - 28;
      for (let s = 0; s < steps; s += 1) {
        const sx = baseX + s * stepW;
        const sh = 18 + s * 16;
        const reached = climbVisualRef.current >= (s + 1) / steps - 0.04;
        ctx.fillStyle = reached ? '#334155' : '#1e293b';
        ctx.strokeStyle = reached ? '#fbbf24' : '#475569';
        ctx.lineWidth = 1.5;
        ctx.fillRect(sx, baseY - sh, stepW - 2, sh);
        ctx.strokeRect(sx, baseY - sh, stepW - 2, sh);
        // Battlement crenels
        ctx.fillStyle = reached ? '#475569' : '#334155';
        ctx.fillRect(sx + 4, baseY - sh - 6, 12, 6);
        ctx.fillRect(sx + 22, baseY - sh - 6, 12, 6);
      }

      // Castle Crown Flag at Top Spire
      const topX = baseX + (steps - 1) * stepW + 20;
      const topY = baseY - (18 + (steps - 1) * 16) - 6;
      ctx.strokeStyle = '#e2e8f0';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(topX, topY);
      ctx.lineTo(topX, topY - 34);
      ctx.stroke();
      ctx.fillStyle = '#f59e0b';
      ctx.beginPath();
      ctx.moveTo(topX, topY - 34);
      ctx.lineTo(topX + 26, topY - 26);
      ctx.lineTo(topX, topY - 18);
      ctx.closePath();
      ctx.fill();

      // Climbing Vector Knight Character
      const progressClamped = Math.max(0, Math.min(1, climbVisualRef.current));
      const knightStepFloat = progressClamped * (steps - 1);
      const kx = baseX + 18 + knightStepFloat * stepW;
      const kh = 18 + knightStepFloat * 16;
      const ky = baseY - kh - 6;
      const bob = reducedMotion ? 0 : Math.sin(ts * 0.006) * 2;
      ctx.save();
      ctx.translate(kx, ky + bob);
      // Cape
      ctx.fillStyle = '#e11d48';
      ctx.beginPath();
      ctx.moveTo(-6, -18);
      ctx.lineTo(-14, -4);
      ctx.lineTo(-4, -4);
      ctx.closePath();
      ctx.fill();
      // Armor body
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.roundRect(-7, -20, 14, 16, 4);
      ctx.fill();
      // Helmet + visor
      ctx.fillStyle = '#e2e8f0';
      ctx.beginPath();
      ctx.arc(0, -26, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(-3, -27, 8, 3);
      ctx.restore();

      // Progress Banner top-right
      ctx.fillStyle = 'rgba(15, 23, 42, 0.8)';
      ctx.beginPath();
      ctx.roundRect(435, 14, 305, 32, 8);
      ctx.fill();
      ctx.fillStyle = '#fde68a';
      ctx.font = 'bold 11px ui-monospace, monospace';
      ctx.textAlign = 'left';
      ctx.fillText(`CASTLE CLIMB: ${Math.round(progressClamped * 100)}%`, 448, 34);

      // Forging Sparks
      sparksRef.current.forEach((s) => {
        ctx.globalAlpha = Math.max(0, s.life);
        ctx.fillStyle = s.color;
        ctx.fillRect(s.x, s.y, 4.5, 4.5);
      });
      ctx.globalAlpha = 1;

      rafId = window.requestAnimationFrame(frame);
    };
    rafId = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(rafId);
  }, [reducedMotion]);

  const submitGuess = (val: string) => {
    if (!current || !targetWord || feedback) return;
    const ok = val.trim().toLowerCase() === targetWord.toLowerCase();
    hammerSwingRef.current = 1;
    let nextScore = score;
    let nextCorrect = correct;
    let nextMaxCombo = maxCombo;
    if (ok) {
      const nextCombo = combo + 1;
      nextMaxCombo = Math.max(maxCombo, nextCombo);
      nextCorrect = correct + 1;
      nextScore = score + 35 + nextCombo * 10;
      setCombo(nextCombo);
      setMaxCombo(nextMaxCombo);
      setCorrect(nextCorrect);
      setScore(nextScore);
      const count = reducedMotion ? 6 : 24;
      for (let i = 0; i < count; i += 1) {
        sparksRef.current.push({
          x: 310,
          y: 102,
          vx: (Math.random() - 0.5) * 320,
          vy: -60 - Math.random() * 170,
          life: 0.75,
          color: i % 2 === 0 ? '#fbbf24' : '#fb923c',
        });
      }
      playGameSfx(sfxEnabled, 'combo', audioCtxRef);
      zopaBus.emitEvent('answer_correct', { gameId: 'spelling_kingdom', word: targetWord, combo: nextCombo });
      void zopaAudio.playWord(targetWord, accent, 1.0);
      setFeedback({ ok: true, text: `Chính xác: ${targetWord}`, trap: current.trap_note_vi });
    } else {
      setCombo(0);
      playGameSfx(sfxEnabled, 'miss', audioCtxRef);
      zopaBus.emitEvent('answer_incorrect', { gameId: 'spelling_kingdom', word: targetWord });
      setFeedback({ ok: false, text: `Chính tả đúng là: ${targetWord}`, trap: current.trap_note_vi });
    }

    window.setTimeout(() => {
      setFeedback(null);
      setTypedGuess('');
      const nextIdx = idx + 1;
      setIdx(nextIdx);
      if (nextIdx >= items.length) {
        playGameSfx(sfxEnabled, 'victory', audioCtxRef);
        zopaBus.emitEvent('game_win', { gameId: 'spelling_kingdom', score: nextScore });
        void apiPut('/api/games/save/spelling_kingdom', {
          state: { lastScore: nextScore },
          high_score: nextScore,
        }).catch(() => {});
        void apiPost('/api/games/complete', {
          mode: 'spelling_forge',
          cefr,
          score: nextScore,
          correct: nextCorrect,
          total: Math.max(1, items.length),
          max_combo: nextMaxCombo,
          duration_sec: Math.max(8, Math.round((Date.now() - startTsRef.current) / 1000)),
        })
          .then(() => onStatsUpdated?.())
          .catch(() => {});
      }
    }, 950);
  };

  return (
    <div className="surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
      <canvas ref={canvasRef} width={760} height={190} className="w-full h-auto block rounded-2xl bg-stone-900 border border-stone-800" />
      {loading ? (
        <div className="p-6 text-center text-sm text-slate-500">Đang tải Spelling Kingdom...</div>
      ) : !items.length ? (
        <div className="p-6 text-center text-sm text-rose-500">Không tải được dữ liệu chính tả.</div>
      ) : isFinished ? (
        <div className="text-center space-y-3 py-4">
          <div className="inline-flex items-center gap-2 text-2xl font-extrabold text-rose-600">
            <Award className="w-7 h-7" />
            Leo đỉnh Lâu Đài Chính Tả: {correct}/{items.length} từ!
          </div>
          <p className="text-sm font-semibold">
            Điểm: {score} • Combo max: x{maxCombo}
          </p>
          <button
            type="button"
            onClick={() => void loadRound()}
            className="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold"
          >
            Rèn lượt mới
          </button>
        </div>
      ) : current ? (
        <div className="space-y-4">
          <div className="flex justify-between text-xs font-mono font-bold">
            <span className="text-rose-600">
              BẬC {idx + 1}/{items.length} • {current.cefr || cefr}
            </span>
            <span className="text-emerald-600">
              Điểm: {score} • Combo x{combo}
            </span>
          </div>

          <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs font-mono text-indigo-600 dark:text-indigo-400">
                Phiên âm IPA: {current.ipa}
              </div>
              <div className="text-base font-extrabold mt-0.5">{current.meaning_vi}</div>
              {current.hint_sentence && (
                <div className="text-xs text-slate-500 mt-1">{current.hint_sentence}</div>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(targetWord, accent, 1.0)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
              >
                <Volume2 className="w-3.5 h-3.5" />
                Nghe ({accent})
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(targetWord, accent, 0.65)}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 text-xs font-bold"
              >
                <Volume2 className="w-3.5 h-3.5" />
                0.65x
              </button>
            </div>
          </div>

          {/* Clickable Letter Anvil Tiles */}
          <div className="p-3 rounded-2xl bg-amber-500/10 border border-amber-500/25 space-y-2">
            <div className="flex items-center justify-between text-[11px] font-bold text-amber-700 dark:text-amber-300">
              <span>Đe chữ cái (bấm ghép chữ hoặc gõ bàn phím):</span>
              <button
                type="button"
                onClick={() => setTypedGuess('')}
                className="px-2 py-0.5 rounded bg-white/70 dark:bg-slate-800 text-[10px]"
              >
                Xóa chữ
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {anvilLetters.map((tile) => (
                <button
                  key={tile.id}
                  type="button"
                  disabled={Boolean(feedback)}
                  onClick={() => {
                    hammerSwingRef.current = 0.55;
                    playGameSfx(sfxEnabled, 'key', audioCtxRef);
                    setTypedGuess((g) => g + tile.ch);
                  }}
                  className="w-9 h-9 rounded-lg bg-slate-900 text-amber-200 border border-amber-400/50 hover:bg-amber-600 hover:text-white font-mono text-sm font-extrabold uppercase shadow-sm transition"
                >
                  {tile.ch}
                </button>
              ))}
            </div>
          </div>

          {Array.isArray(current.options) && current.options.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {current.options.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  disabled={Boolean(feedback)}
                  onClick={() => submitGuess(opt)}
                  className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 hover:border-rose-500 font-mono text-base font-bold transition"
                >
                  {opt}
                </button>
              ))}
            </div>
          )}

          <div className="flex gap-2 items-center">
            <input
              type="text"
              value={typedGuess}
              onChange={(e) => setTypedGuess(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  submitGuess(typedGuess);
                }
              }}
              placeholder="Gõ chính tả từ tiếng Anh rồi bấm Enter..."
              className="flex-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-xs font-mono"
            />
            <button
              type="button"
              onClick={() => submitGuess(typedGuess)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold"
            >
              <Hammer className="w-3.5 h-3.5" />
              Rèn từ
            </button>
          </div>

          {feedback && (
            <div
              className={`p-3 rounded-xl text-xs space-y-1 ${
                feedback.ok
                  ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                  : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
              }`}
            >
              <div className="font-bold flex items-center gap-1.5">
                {feedback.ok ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                {feedback.text}
              </div>
              {feedback.trap && <div className="opacity-90">{feedback.trap}</div>}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
};

/* ---------------- 3. ENGLISH LIFE BRANCHING SIMULATOR ---------------- */
type VenueKey = 'ALL' | 'Café' | 'School' | 'University' | 'Shops' | 'Airport' | 'Hotel' | 'Workplace';

const VENUE_TABS: Array<{ key: VenueKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: 'ALL', label: 'Tất cả (7 bối cảnh)', icon: Compass },
  { key: 'Café', label: 'Café', icon: Coffee },
  { key: 'School', label: 'School', icon: School },
  { key: 'University', label: 'University', icon: GraduationCap },
  { key: 'Shops', label: 'Shops', icon: ShoppingBag },
  { key: 'Airport', label: 'Airport', icon: Plane },
  { key: 'Hotel', label: 'Hotel', icon: Building2 },
  { key: 'Workplace', label: 'Workplace', icon: Briefcase },
];

const VENUE_HOTSPOTS: Record<string, Array<{ label: string; x: number; y: number; phrase: string; vi: string }>> = {
  Café: [
    { label: 'Menu Board', x: 24, y: 26, phrase: 'Could I see your seasonal drink specials, please?', vi: 'Tôi có thể xem thực đơn đồ uống theo mùa được không?' },
    { label: 'Espresso Bar', x: 54, y: 52, phrase: 'Would you like oat milk or regular milk?', vi: 'Bạn muốn dùng sữa yến mạch hay sữa thường?' },
    { label: 'Pastry Counter', x: 80, y: 66, phrase: 'To have here or to take away?', vi: 'Dùng tại quán hay mang đi ạ?' },
  ],
  School: [
    { label: 'Library Desk', x: 26, y: 58, phrase: 'May I borrow this workbook for two weeks?', vi: 'Em có thể mượn sách bài tập này hai tuần không ạ?' },
    { label: 'Club Board', x: 52, y: 28, phrase: 'When does the Science Club meet?', vi: 'CLB Khoa học sinh hoạt lúc nào ạ?' },
    { label: 'Study Table', x: 78, y: 62, phrase: 'Could we review this experiment together?', vi: 'Chúng mình cùng xem lại thí nghiệm này nhé?' },
  ],
  University: [
    { label: 'Project Screen', x: 28, y: 30, phrase: 'Let us align on our research milestones first.', vi: 'Hãy thống nhất các mốc nghiên cứu trước nhé.' },
    { label: 'Seminar Desk', x: 55, y: 58, phrase: 'I see your point, though we might verify the data source.', vi: 'Mình hiểu ý bạn, nhưng ta nên kiểm chứng nguồn dữ liệu.' },
    { label: 'Whiteboard', x: 82, y: 36, phrase: 'Who would like to present the methodology slide?', vi: 'Ai sẽ trình bày phần phương pháp nghiên cứu?' },
  ],
  Shops: [
    { label: 'Display Shelf', x: 25, y: 42, phrase: 'Do you happen to have this in another color?', vi: 'Cửa hàng mình có mẫu này màu khác không ạ?' },
    { label: 'Price Tag', x: 55, y: 30, phrase: 'Is there a student discount available today?', vi: 'Hôm nay có ưu đãi cho sinh viên không ạ?' },
    { label: 'Checkout Counter', x: 80, y: 65, phrase: 'Can I pay by contactless card and keep the receipt?', vi: 'Tôi có thể thanh toán chạm và giữ hóa đơn không?' },
  ],
  Airport: [
    { label: 'Check-in Desk', x: 26, y: 58, phrase: 'Here are my passport and boarding confirmation.', vi: 'Đây là hộ chiếu và xác nhận vé của tôi.' },
    { label: 'Baggage Scale', x: 54, y: 68, phrase: 'Is my carry-on bag within the weight allowance?', vi: 'Hành lý xách tay của tôi có đúng mức cân cho phép không?' },
    { label: 'Departure Gate', x: 80, y: 28, phrase: 'Which gate does boarding start from?', vi: 'Chuyến bay sẽ lên máy bay ở cổng nào ạ?' },
  ],
  Hotel: [
    { label: 'Reception Bell', x: 28, y: 60, phrase: 'Hello, I have a reservation under my name.', vi: 'Xin chào, tôi có đặt phòng dưới tên của mình.' },
    { label: 'Concierge Map', x: 54, y: 34, phrase: 'Could you recommend a quiet café nearby?', vi: 'Bạn có thể gợi ý một quán cà phê yên tĩnh gần đây không?' },
    { label: 'Keycard Desk', x: 80, y: 56, phrase: 'What time is breakfast served tomorrow morning?', vi: 'Bữa sáng phục vụ lúc mấy giờ sáng mai ạ?' },
  ],
  Workplace: [
    { label: 'Sprint Board', x: 24, y: 34, phrase: 'We finished the core layout and are testing exports.', vi: 'Nhóm đã xong bố cục chính và đang kiểm thử xuất dữ liệu.' },
    { label: 'Team Table', x: 55, y: 62, phrase: 'If we prioritize summary metrics, Friday is realistic.', vi: 'Nếu ưu tiên chỉ số tổng hợp, thứ Sáu là khả thi.' },
    { label: 'Client Monitor', x: 82, y: 32, phrase: 'I will share the staging link before 3 PM.', vi: 'Tôi sẽ gửi link kiểm thử trước 15:00.' },
  ],
};

function detectScenarioVenue(sc: LifeScenario): Exclude<VenueKey, 'ALL'> {
  const hay = `${sc.slug} ${sc.setting} ${sc.title}`.toLowerCase();
  if (hay.includes('school') || hay.includes('library')) return 'School';
  if (hay.includes('university') || hay.includes('campus') || hay.includes('oxford')) return 'University';
  if (hay.includes('shop') || hay.includes('market') || hay.includes('bookstore')) return 'Shops';
  if (hay.includes('airport') || hay.includes('heathrow')) return 'Airport';
  if (hay.includes('hotel') || hay.includes('concierge')) return 'Hotel';
  if (hay.includes('workplace') || hay.includes('standup') || hay.includes('office')) return 'Workplace';
  return 'Café';
}

const AnimatedLifeNpcSvg: React.FC<{
  venue: Exclude<VenueKey, 'ALL'>;
  mood: 'friendly' | 'impressed' | 'puzzled';
  reducedMotion: boolean;
}> = ({ venue, mood, reducedMotion }) => {
  const palette: Record<Exclude<VenueKey, 'ALL'>, { shirt: string; accent: string; hair: string }> = {
    Café: { shirt: '#0f766e', accent: '#fde68a', hair: '#451a03' },
    School: { shirt: '#4f46e5', accent: '#bae6fd', hair: '#78350f' },
    University: { shirt: '#1d4ed8', accent: '#e0e7ff', hair: '#1e293b' },
    Shops: { shirt: '#d97706', accent: '#fef3c7', hair: '#713f12' },
    Airport: { shirt: '#0369a1', accent: '#38bdf8', hair: '#312e81' },
    Hotel: { shirt: '#334155', accent: '#fbbf24', hair: '#0f172a' },
    Workplace: { shirt: '#4338ca', accent: '#34d399', hair: '#3f2e21' },
  };
  const pal = palette[venue];
  const mouthPath =
    mood === 'impressed'
      ? 'M42 57 Q50 65 58 57'
      : mood === 'puzzled'
      ? 'M44 59 Q50 56 56 59'
      : 'M43 57 Q50 62 57 57';

  return (
    <svg viewBox="0 0 100 100" className="w-20 h-20 shrink-0 drop-shadow-md" aria-hidden="true">
      <circle cx="50" cy="50" r="46" fill="rgba(15, 23, 42, 0.72)" stroke={pal.accent} strokeWidth="2.5" />
      <g className={reducedMotion ? '' : 'animate-[bounce_3.6s_ease-in-out_infinite]'}>
        {/* Shoulders & Uniform */}
        <path d="M24 88 C26 70, 74 70, 76 88 Z" fill={pal.shirt} />
        <path d="M42 72 L50 82 L58 72 Z" fill={pal.accent} />
        {/* Head */}
        <circle cx="50" cy="46" r="19" fill="#fde68a" />
        {/* Hair */}
        <path d="M31 44 C32 25, 68 25, 69 44 C64 34, 36 34, 31 44 Z" fill={pal.hair} />
        {/* Eyes */}
        <circle cx="43" cy="46" r="2.6" fill="#0f172a" />
        <circle cx="57" cy="46" r="2.6" fill="#0f172a" />
        {/* Blush */}
        <circle cx="38" cy="52" r="3" fill="#fda4af" opacity="0.55" />
        <circle cx="62" cy="52" r="3" fill="#fda4af" opacity="0.55" />
        {/* Expression Mouth */}
        <path d={mouthPath} stroke="#0f172a" strokeWidth="2.6" fill="none" strokeLinecap="round" />
      </g>
    </svg>
  );
};

const EnglishLifePanel: React.FC<{
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  scenarios: LifeScenario[];
  onStatsUpdated?: () => void;
}> = ({ cefr, accent, sfxEnabled, reducedMotion, scenarios, onStatsUpdated }) => {
  const audioCtxRef = useRef<AudioContext | null>(null);
  const [venueFilter, setVenueFilter] = useState<VenueKey>('ALL');
  const [scIdx, setScIdx] = useState(0);
  const [nodeId, setNodeId] = useState(scenarios[0]?.start_node || 'END');
  const [score, setScore] = useState(0);
  const [mood, setMood] = useState<'friendly' | 'impressed' | 'puzzled'>('friendly');
  const [activeHotspotIdx, setActiveHotspotIdx] = useState(0);
  const [log, setLog] = useState<Array<{ npc: string; you: string; score: number; fb: string }>>([]);

  const filteredScenarios = useMemo(() => {
    if (venueFilter === 'ALL') return scenarios;
    const matched = scenarios.filter((s) => detectScenarioVenue(s) === venueFilter);
    return matched.length > 0 ? matched : scenarios;
  }, [scenarios, venueFilter]);

  useEffect(() => {
    if (filteredScenarios.length) {
      setScIdx(0);
      setNodeId(filteredScenarios[0].start_node);
      setMood('friendly');
      setScore(0);
      setLog([]);
      setActiveHotspotIdx(0);
    }
  }, [filteredScenarios]);

  if (!scenarios.length) {
    return (
      <div className="surface-paper rounded-2xl p-6 text-center text-sm text-slate-500">
        Chưa có kịch bản hội thoại English Life.
      </div>
    );
  }

  const sc = filteredScenarios[scIdx % filteredScenarios.length];
  const currentVenue = detectScenarioVenue(sc);
  const hotspots = VENUE_HOTSPOTS[currentVenue] || VENUE_HOTSPOTS.Café;
  const activeHotspot = hotspots[activeHotspotIdx % hotspots.length];
  const node = nodeId === 'END' ? null : sc.nodes?.[nodeId];
  const moodLabel =
    mood === 'impressed' ? 'Ấn tượng' : mood === 'puzzled' ? 'Cần tự nhiên hơn' : 'Thân thiện';
  const moodCls =
    mood === 'impressed'
      ? 'bg-emerald-500/20 text-emerald-200 border-emerald-400/40'
      : mood === 'puzzled'
      ? 'bg-amber-500/20 text-amber-200 border-amber-400/40'
      : 'bg-sky-500/20 text-sky-200 border-sky-400/40';

  return (
    <div className="surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
      {/* 7 Required Setting Filters */}
      <div className="flex flex-wrap gap-1.5 pb-2 border-b border-slate-200/70 dark:border-slate-800">
        {VENUE_TABS.map((vt) => {
          const VIcon = vt.icon;
          const active = venueFilter === vt.key;
          return (
            <button
              key={vt.key}
              type="button"
              onClick={() => setVenueFilter(vt.key)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold transition ${
                active
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              <VIcon className="w-3.5 h-3.5" />
              {vt.label}
            </button>
          );
        })}
      </div>

      {/* Scenario Selector Pills */}
      <div className="flex flex-wrap gap-2">
        {filteredScenarios.map((s, i) => (
          <button
            key={s.slug}
            type="button"
            onClick={() => {
              setScIdx(i);
              setNodeId(s.start_node);
              setScore(0);
              setMood('friendly');
              setLog([]);
              setActiveHotspotIdx(0);
            }}
            className={`px-3 py-1.5 rounded-full text-xs font-bold transition ${
              i === scIdx
                ? 'bg-cyan-600 text-white'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            {s.cefr} · {detectScenarioVenue(s)}: {s.title.split('—')[0].trim()}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Interactive Navigable Venue Room Backdrop + Animated SVG NPC */}
        <div className="lg:col-span-5 rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-900 text-white flex flex-col justify-between">
          <div>
            <div className="relative h-56 overflow-hidden">
              <img src={sc.art_asset} alt={sc.setting} className="w-full h-full object-cover" />
              <div className="absolute inset-0 bg-gradient-to-t from-slate-950/90 via-slate-950/20 to-slate-950/40" />

              {/* Interactive Navigable Room Hotspots */}
              {hotspots.map((hs, hi) => {
                const selected = hi === activeHotspotIdx;
                return (
                  <button
                    key={hs.label}
                    type="button"
                    onClick={() => {
                      setActiveHotspotIdx(hi);
                      void zopaAudio.playTts(hs.phrase, accent, 1.0);
                    }}
                    style={{ left: `${hs.x}%`, top: `${hs.y}%` }}
                    className={`absolute -translate-x-1/2 -translate-y-1/2 inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold border backdrop-blur-md transition ${
                      selected
                        ? 'bg-cyan-500 text-slate-950 border-white shadow-lg scale-105'
                        : 'bg-slate-950/75 text-cyan-200 border-cyan-400/50 hover:bg-cyan-600/80'
                    }`}
                    title="Bấm di chuyển tới vị trí này để nghe mẫu câu"
                  >
                    <MapPin className="w-3 h-3" />
                    {hs.label}
                  </button>
                );
              })}

              {/* Animated SVG NPC Avatar anchored bottom-left */}
              <div className="absolute bottom-2.5 left-3 right-3 flex items-end justify-between gap-2 pointer-events-none">
                <div className="flex items-end gap-2.5">
                  <AnimatedLifeNpcSvg venue={currentVenue} mood={mood} reducedMotion={reducedMotion} />
                  <div className="pb-1">
                    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border backdrop-blur-sm ${moodCls}`}>
                      {sc.npc_name}: {moodLabel}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Active Venue Hotspot Phrase Explorer */}
            <div className="p-3.5 bg-slate-950/90 border-b border-slate-800 space-y-1">
              <div className="flex items-center justify-between text-[10px] font-mono uppercase text-cyan-400">
                <span>Vị trí đang đứng: {activeHotspot.label}</span>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playTts(activeHotspot.phrase, accent, 1.0)}
                  className="inline-flex items-center gap-1 text-cyan-300 hover:underline font-bold"
                >
                  <Volume2 className="w-3 h-3" />
                  Nghe mẫu câu
                </button>
              </div>
              <div className="text-xs font-bold text-white">&ldquo;{activeHotspot.phrase}&rdquo;</div>
              <div className="text-[11px] text-slate-400">{activeHotspot.vi}</div>
            </div>

            <div className="p-4 space-y-1">
              <div className="text-[11px] font-mono text-cyan-300 uppercase">{sc.setting}</div>
              <div className="text-base font-extrabold">{sc.title}</div>
              <div className="text-xs text-slate-300">
                Lượt hội thoại: <strong>{log.length + (node ? 1 : 0)}</strong> • Điểm:{' '}
                <strong className="text-amber-300">{score}</strong>
              </div>
            </div>
          </div>

          {log.length > 0 && (
            <div className="px-4 pb-4 space-y-2 border-t border-slate-800 pt-3 max-h-44 overflow-y-auto text-xs">
              <div className="text-[10px] font-mono uppercase text-slate-400">Diễn biến hội thoại</div>
              {log.map((l, i) => (
                <div key={i} className="p-2 rounded-lg bg-slate-800/80 space-y-0.5">
                  <div className="text-slate-300">{l.npc}</div>
                  <div className="text-cyan-300 font-semibold">Bạn: {l.you}</div>
                  <div className="text-[11px] text-emerald-300">{l.fb}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-3">
          {node ? (
            <>
              <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 border border-cyan-500/25 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-mono font-bold text-cyan-600 dark:text-cyan-400">
                    <MessageSquare className="w-3.5 h-3.5" />
                    {node.speaker}
                  </span>
                  <button
                    type="button"
                    onClick={() => void zopaAudio.playTts(node.line_en, accent, 1.0)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 text-xs font-bold"
                  >
                    <Volume2 className="w-3.5 h-3.5" />
                    Nghe thoại ({accent})
                  </button>
                </div>
                <p className="text-base font-bold">{node.line_en}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">{node.line_vi}</p>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-bold text-slate-500">
                  Chọn cách phản hồi phù hợp nhất với ngữ cảnh:
                </div>
                {(node.choices || []).map((ch, ci) => (
                  <button
                    key={ci}
                    type="button"
                    onClick={() => {
                      const isNatural = ch.score >= 30;
                      const nextScore = score + Number(ch.score || 20);
                      const nextLog = [
                        ...log,
                        { npc: node.line_en, you: ch.text_en, score: ch.score, fb: ch.feedback_vi },
                      ];
                      setScore(nextScore);
                      setLog(nextLog);
                      setMood(isNatural ? 'impressed' : 'puzzled');
                      playGameSfx(sfxEnabled, isNatural ? 'hit' : 'miss', audioCtxRef);
                      zopaBus.emitEvent(isNatural ? 'answer_correct' : 'answer_incorrect', {
                        gameId: 'english_life',
                        venue: currentVenue,
                      });
                      void zopaAudio.playTts(ch.text_en, accent, 1.0);
                      const nextNode = ch.next || 'END';
                      setNodeId(nextNode);
                      if (nextNode === 'END') {
                        zopaBus.emitEvent('game_win', {
                          gameId: 'english_life',
                          venue: currentVenue,
                          score: nextScore,
                        });
                        void apiPut('/api/games/save/english_life', {
                          state: { lastScenario: sc.slug, score: nextScore },
                          high_score: nextScore,
                        }).catch(() => {});
                        void apiPost('/api/games/complete', {
                          mode: 'collocation_hunter',
                          cefr,
                          score: nextScore,
                          correct: Math.max(1, nextLog.length),
                          total: Math.max(1, nextLog.length),
                          max_combo: 1,
                          duration_sec: 40,
                        })
                          .then(() => onStatsUpdated?.())
                          .catch(() => {});
                      }
                    }}
                    className="w-full text-left p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 hover:border-cyan-500 transition space-y-1"
                  >
                    <div className="text-sm font-bold">{ch.text_en}</div>
                    <div className="text-[11px] font-mono text-cyan-600 dark:text-cyan-400">
                      Sắc thái: {ch.tone}
                    </div>
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="p-5 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 space-y-3">
              <div className="inline-flex items-center gap-2 text-xl font-extrabold text-emerald-700 dark:text-emerald-300">
                <Award className="w-6 h-6" />
                Hoàn thành tình huống {currentVenue}!
              </div>
              <div className="text-sm font-bold">Điểm giao tiếp tự nhiên: {score}</div>
              <button
                type="button"
                onClick={() => {
                  const nextI = (scIdx + 1) % filteredScenarios.length;
                  setScIdx(nextI);
                  setNodeId(filteredScenarios[nextI].start_node);
                  setScore(0);
                  setMood('friendly');
                  setLog([]);
                  setActiveHotspotIdx(0);
                }}
                className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
              >
                Chuyển tình huống tiếp theo →
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

/* ---------------- 4. LISTENING SONAR BATHYSPHERE GRID ---------------- */
interface ListeningItem {
  id: number | string;
  answer: string;
  ipa?: string;
  meaning_vi?: string;
  cefr?: string;
  options: string[];
}

const BATHYSPHERE_NODES = [
  { col: 0, row: 0 },
  { col: 1, row: 1 },
  { col: 2, row: 0 },
  { col: 3, row: 1 },
  { col: 4, row: 0 },
  { col: 4, row: 1 },
  { col: 3, row: 0 },
  { col: 2, row: 1 },
  { col: 1, row: 0 },
  { col: 0, row: 1 },
];

const ListeningSonarPanel: React.FC<{
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onStatsUpdated?: () => void;
}> = ({ cefr, accent, sfxEnabled, reducedMotion, onStatsUpdated }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const pulseRef = useRef(0);
  const pingBlipRef = useRef<{ angle: number; dist: number; life: number }>({ angle: 0.7, dist: 0.65, life: 0 });
  const subPosRef = useRef<{ x: number; y: number }>({ x: 300, y: 65 });
  const activeIdxRef = useRef(0);
  const solvedCountRef = useRef(0);

  const [items, setItems] = useState<ListeningItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [idx, setIdx] = useState(0);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const startTsRef = useRef(Date.now());

  useEffect(() => {
    activeIdxRef.current = idx;
    solvedCountRef.current = correct;
  }, [correct, idx]);

  const loadRound = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet<{ items?: ListeningItem[] }>(
        `/api/games/round?mode=listening_blitz&cefr=${encodeURIComponent(cefr)}&count=10`
      );
      setItems(Array.isArray(res?.items) ? res.items : []);
      setIdx(0);
      setScore(0);
      setCombo(0);
      setMaxCombo(0);
      setCorrect(0);
      setFeedback(null);
      startTsRef.current = Date.now();
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [cefr]);

  useEffect(() => {
    void loadRound();
  }, [loadRound]);

  const current = items[idx];

  const fireAudio = useCallback(
    (word: string, slow: boolean) => {
      pulseRef.current = 1;
      pingBlipRef.current = {
        angle: Math.random() * Math.PI * 2,
        dist: 0.35 + Math.random() * 0.5,
        life: 1.4,
      };
      void zopaAudio.playWord(word, accent, slow ? 0.65 : 1.0);
    },
    [accent]
  );

  useEffect(() => {
    if (current?.answer) {
      const t = window.setTimeout(() => fireAudio(current.answer, false), 180);
      return () => window.clearTimeout(t);
    }
    return undefined;
  }, [current, fireAudio]);

  // Navigable Sonar Bathysphere Trench Grid + Rotating Acoustic Radar
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    let lastTs = performance.now();
    const frame = (ts: number) => {
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;
      if (pulseRef.current > 0) pulseRef.current = Math.max(0, pulseRef.current - dt * 0.85);
      if (pingBlipRef.current.life > 0) pingBlipRef.current.life = Math.max(0, pingBlipRef.current.life - dt * 0.6);

      const w = canvas.width;
      const h = canvas.height;
      const seaGrad = ctx.createLinearGradient(0, 0, 0, h);
      seaGrad.addColorStop(0, '#020617');
      seaGrad.addColorStop(1, '#082f49');
      ctx.fillStyle = seaGrad;
      ctx.fillRect(0, 0, w, h);

      // Left Circular Radar Dish
      const cx = 96;
      const cy = h / 2;
      const maxR = 64;
      ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
      ctx.beginPath();
      ctx.arc(cx, cy, maxR, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = 'rgba(56, 189, 248, 0.28)';
      ctx.lineWidth = 1;
      for (const r of [20, 42, maxR]) {
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.moveTo(cx - maxR, cy);
      ctx.lineTo(cx + maxR, cy);
      ctx.moveTo(cx, cy - maxR);
      ctx.lineTo(cx, cy + maxR);
      ctx.stroke();

      const angle = reducedMotion ? 0.5 : (ts * 0.0022) % (Math.PI * 2);
      ctx.save();
      ctx.fillStyle = 'rgba(56, 189, 248, 0.16)';
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, maxR, angle - 0.55, angle);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(angle) * maxR, cy + Math.sin(angle) * maxR);
      ctx.stroke();
      ctx.restore();

      if (pulseRef.current > 0) {
        const ringR = (1 - pulseRef.current) * maxR;
        ctx.strokeStyle = `rgba(52, 211, 153, ${pulseRef.current})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Right Navigable Bathysphere Trench Grid (5x2 acoustic beacons)
      const gridX = 200;
      const gridY = 26;
      const gridW = w - gridX - 24;
      const gridH = h - 52;
      const cellW = gridW / 5;
      const cellH = gridH / 2;

      ctx.strokeStyle = 'rgba(56, 189, 248, 0.16)';
      ctx.lineWidth = 1;
      for (let c = 0; c <= 5; c += 1) {
        ctx.beginPath();
        ctx.moveTo(gridX + c * cellW, gridY);
        ctx.lineTo(gridX + c * cellW, gridY + gridH);
        ctx.stroke();
      }
      for (let r = 0; r <= 2; r += 1) {
        ctx.beginPath();
        ctx.moveTo(gridX, gridY + r * cellH);
        ctx.lineTo(gridX + gridW, gridY + r * cellH);
        ctx.stroke();
      }

      // Route path connecting beacons
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)';
      ctx.setLineDash([5, 5]);
      ctx.beginPath();
      BATHYSPHERE_NODES.forEach((n, ni) => {
        const nx = gridX + n.col * cellW + cellW / 2;
        const ny = gridY + n.row * cellH + cellH / 2;
        if (ni === 0) ctx.moveTo(nx, ny);
        else ctx.lineTo(nx, ny);
      });
      ctx.stroke();
      ctx.setLineDash([]);

      // Draw acoustic beacons
      const curIdx = Math.min(BATHYSPHERE_NODES.length - 1, activeIdxRef.current);
      BATHYSPHERE_NODES.forEach((n, ni) => {
        const nx = gridX + n.col * cellW + cellW / 2;
        const ny = gridY + n.row * cellH + cellH / 2;
        const cleared = ni < curIdx;
        const currentNode = ni === curIdx;

        ctx.fillStyle = cleared ? '#10b981' : currentNode ? '#38bdf8' : '#1e293b';
        ctx.strokeStyle = cleared ? '#a7f3d0' : currentNode ? '#e0f2fe' : '#475569';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(nx, ny, currentNode ? 11 : 8, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = '#f8fafc';
        ctx.font = 'bold 9px ui-monospace, monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(ni + 1), nx, ny);
      });

      // Smoothly move Bathysphere Submarine toward active node
      const targetNode = BATHYSPHERE_NODES[curIdx];
      const tx = gridX + targetNode.col * cellW + cellW / 2;
      const ty = gridY + targetNode.row * cellH + cellH / 2;
      subPosRef.current.x += (tx - subPosRef.current.x) * Math.min(1, dt * 6);
      subPosRef.current.y += (ty - subPosRef.current.y) * Math.min(1, dt * 6);

      const sx = subPosRef.current.x;
      const sy = subPosRef.current.y - 18 + (reducedMotion ? 0 : Math.sin(ts * 0.005) * 3);

      // Bathysphere Hull
      ctx.save();
      ctx.translate(sx, sy);
      // Sonar headlight cone
      if (pulseRef.current > 0.1) {
        ctx.fillStyle = `rgba(56, 189, 248, ${pulseRef.current * 0.35})`;
        ctx.beginPath();
        ctx.moveTo(14, 0);
        ctx.lineTo(48, -14);
        ctx.lineTo(48, 14);
        ctx.closePath();
        ctx.fill();
      }
      // Propeller
      ctx.fillStyle = '#94a3b8';
      ctx.fillRect(-19, -5, 4, 10);
      // Capsule
      ctx.fillStyle = '#fbbf24';
      ctx.strokeStyle = '#fef3c7';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(0, 0, 15, 10, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Viewport window
      ctx.fillStyle = '#0ea5e9';
      ctx.beginPath();
      ctx.arc(5, 0, 4.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      rafId = window.requestAnimationFrame(frame);
    };
    rafId = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(rafId);
  }, [reducedMotion]);

  const isFinished = !loading && items.length > 0 && idx >= items.length;

  return (
    <div className="surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
      <div className="relative">
        <canvas
          ref={canvasRef}
          width={760}
          height={196}
          onClick={() => {
            if (current?.answer) fireAudio(current.answer, false);
          }}
          className="w-full h-auto block rounded-2xl bg-slate-950 border border-slate-800 cursor-pointer"
          title="Bấm radar hoặc tàu lặn Bathysphere để phát lại tín hiệu âm thanh"
        />
        <span className="absolute bottom-2.5 right-3 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-slate-950/80 border border-cyan-500/40 text-[10px] font-mono text-cyan-300">
          <Radio className="w-3 h-3" />
          Bathysphere Trench Grid • Node {Math.min(idx + 1, Math.max(1, items.length))}/{Math.max(1, items.length)}
        </span>
      </div>

      {loading ? (
        <div className="p-6 text-center text-sm text-slate-500">Đang tải Listening Sonar...</div>
      ) : !items.length ? (
        <div className="p-6 text-center text-sm text-rose-500">Không tải được dữ liệu Listening Sonar.</div>
      ) : isFinished ? (
        <div className="text-center space-y-3 py-4">
          <div className="inline-flex items-center gap-2 text-2xl font-extrabold text-indigo-600 dark:text-indigo-400">
            <Award className="w-7 h-7" />
            Giải mã xong {correct}/{items.length} Tín Hiệu Hải Dương!
          </div>
          <p className="text-sm font-semibold">
            Điểm: {score} • Combo max: x{maxCombo}
          </p>
          <button
            type="button"
            onClick={() => void loadRound()}
            className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
          >
            Nghe lượt mới
          </button>
        </div>
      ) : current ? (
        <div className="space-y-4">
          <div className="flex justify-between text-xs font-mono font-bold">
            <span className="text-indigo-600 dark:text-indigo-400">
              TÍN HIỆU {idx + 1}/{items.length} • {current.cefr || cefr}
            </span>
            <span className="text-emerald-600">
              Điểm: {score} • Combo x{combo}
            </span>
          </div>

          <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-sm font-bold">Bấm nghe tín hiệu radar và chọn từ chính xác được phát:</div>
              <div className="text-xs text-slate-500">Nghĩa gợi ý: {current.meaning_vi}</div>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => fireAudio(current.answer, false)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold"
              >
                <Headphones className="w-3.5 h-3.5" />
                Nghe chuẩn ({accent})
              </button>
              <button
                type="button"
                onClick={() => fireAudio(current.answer, true)}
                className="inline-flex items-center gap-1 px-3.5 py-2 rounded-xl bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 text-xs font-bold"
              >
                <Volume2 className="w-3.5 h-3.5" />
                0.65x
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {(current.options || []).map((opt) => (
              <button
                key={opt}
                type="button"
                disabled={Boolean(feedback)}
                onClick={() => {
                  const ok = opt === current.answer;
                  let nextScore = score;
                  let nextCorrect = correct;
                  let nextMaxCombo = maxCombo;
                  if (ok) {
                    const nextCombo = combo + 1;
                    nextMaxCombo = Math.max(maxCombo, nextCombo);
                    nextCorrect = correct + 1;
                    nextScore = score + 35 + nextCombo * 10;
                    setCombo(nextCombo);
                    setMaxCombo(nextMaxCombo);
                    setCorrect(nextCorrect);
                    setScore(nextScore);
                    playGameSfx(sfxEnabled, 'combo', audioCtxRef);
                    zopaBus.emitEvent('answer_correct', { gameId: 'listening_adventure', word: current.answer });
                    setFeedback({ ok: true, text: `Chuẩn xác: ${current.answer} ${current.ipa || ''}` });
                  } else {
                    setCombo(0);
                    playGameSfx(sfxEnabled, 'miss', audioCtxRef);
                    zopaBus.emitEvent('answer_incorrect', { gameId: 'listening_adventure', word: current.answer });
                    setFeedback({ ok: false, text: `Đáp án đúng: ${current.answer} ${current.ipa || ''}` });
                  }

                  window.setTimeout(() => {
                    setFeedback(null);
                    const nextIdx = idx + 1;
                    setIdx(nextIdx);
                    if (nextIdx >= items.length) {
                      playGameSfx(sfxEnabled, 'victory', audioCtxRef);
                      zopaBus.emitEvent('game_win', { gameId: 'listening_adventure', score: nextScore });
                      void apiPut('/api/games/save/listening_adventure', {
                        state: { lastScore: nextScore },
                        high_score: nextScore,
                      }).catch(() => {});
                      void apiPost('/api/games/complete', {
                        mode: 'listening_blitz',
                        cefr,
                        score: nextScore,
                        correct: nextCorrect,
                        total: Math.max(1, items.length),
                        max_combo: nextMaxCombo,
                        duration_sec: Math.max(8, Math.round((Date.now() - startTsRef.current) / 1000)),
                      })
                        .then(() => onStatsUpdated?.())
                        .catch(() => {});
                    }
                  }, 800);
                }}
                className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 hover:border-indigo-500 font-bold text-base transition"
              >
                {opt}
              </button>
            ))}
          </div>

          {feedback && (
            <div
              className={`p-3 rounded-xl text-xs font-bold flex items-center gap-1.5 ${
                feedback.ok
                  ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                  : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
              }`}
            >
              {feedback.ok ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
              {feedback.text}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
};

export default MiniGamesHub;
