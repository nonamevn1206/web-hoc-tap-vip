import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Archive,
  Gamepad2,
  Heart,
  Loader2,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
  Swords,
  Users,
} from 'lucide-react';
import { apiGet } from '../lib/api';
import { GamePlayerHost, type V25GameCatalogItem } from '../games/GamePlayerHost';
import type { ZopaLearningMode } from '../games/zopaGameInput';
import type { PreferredAccent } from '../types';

export interface GameWorldPageProps {
  accent: PreferredAccent;
  reducedMotion?: boolean;
  onNavigate?: (page: string) => void;
}

interface LegacyHistoryItem {
  legacy_id: string;
  kind: string;
  best_score: number;
  completed: number;
  updated_at: string;
  playable: boolean;
  status: string;
}

const GENRE_FILTERS: Array<{ id: string; label: string }> = [
  { id: 'ALL', label: 'Tất cả (19 game)' },
  { id: 'FAVORITES', label: 'Đã lưu' },
  { id: 'KID_SAFE', label: 'An toàn (6+)' },
  { id: 'Word Puzzle', label: '5-Letter Vocab' },
  { id: 'Match-3 Puzzle', label: 'Match-3 Reef' },
  { id: 'Arcade Bubble', label: 'Bubble Words' },
  { id: 'Word-Gate Flyer', label: 'Word-Gate Flyer' },
  { id: 'Dino Runner', label: 'Dino Runner' },
  { id: 'Classic Block Puzzle', label: 'Block Puzzle' },
  { id: 'Retro Racing', label: 'Retro Racing' },
  { id: 'Tower Platformer', label: 'Tower Platformer' },
  { id: 'Action Roguelite', label: 'Action Roguelite' },
  { id: 'Action RPG', label: 'Action RPG' },
  { id: 'Interactive Story', label: 'Interactive Story' },
  { id: 'Card Battle', label: 'Card Battle' },
  { id: '3D Sci-Fi Racing', label: '3D Racing' },
  { id: '3D Cloud Defense', label: '3D Cloud TD' },
  { id: '3D Marble Maze', label: '3D Maze' },
  { id: 'City Tower Arcade', label: 'City Arcade' },
  { id: 'Neon Space Shooter', label: 'Space Shooter' },
  { id: 'Board Strategy', label: 'Chess AI' },
  { id: 'Tile Strategy', label: '2048 Logic' },
];

const FAV_KEY = 'zopa_v25_fav_games';
const LAST_PLAYED_KEY = 'zopa_v25_last_played_game';

export const GameWorldPage: React.FC<GameWorldPageProps> = ({ accent, onNavigate }) => {
  const [games, setGames] = useState<V25GameCatalogItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string>('');
  const [activeGameId, setActiveGameId] = useState<string>('');
  const [featuredIdx, setFeaturedIdx] = useState<number>(0);
  const [genreFilter, setGenreFilter] = useState<string>('KID_SAFE');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [learningMode, setLearningMode] = useState<ZopaLearningMode>('LEARNING');
  const [pendingAgeConfirmGame, setPendingAgeConfirmGame] = useState<V25GameCatalogItem | null>(null);

  const [favorites, setFavorites] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(FAV_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  });
  const [lastPlayedId, setLastPlayedId] = useState<string>(() => {
    try {
      return localStorage.getItem(LAST_PLAYED_KEY) || '';
    } catch {
      return '';
    }
  });

  const [legacyTotalXp, setLegacyTotalXp] = useState<number>(0);
  const [legacyItems, setLegacyItems] = useState<LegacyHistoryItem[]>([]);
  const [showLegacyPanel, setShowLegacyPanel] = useState<boolean>(false);

  const loadCatalogAndHistory = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const [cat, hist] = await Promise.all([
        apiGet<{ ok?: boolean; games?: V25GameCatalogItem[] }>('/api/v25/gamehub/catalog'),
        apiGet<{ total_legacy_xp?: number; items?: LegacyHistoryItem[] }>('/api/v25/gamehub/legacy-history').catch(
          () => ({ total_legacy_xp: 0, items: [] })
        ),
      ]);
      const list = Array.isArray(cat.games) ? cat.games : [];
      setGames(list);
      setLegacyTotalXp(Number(hist.total_legacy_xp || 0));
      setLegacyItems(Array.isArray(hist.items) ? hist.items : []);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Không tải được danh mục Game World.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCatalogAndHistory();
  }, [loadCatalogAndHistory]);

  const toggleFavorite = (gid: string) => {
    setFavorites((prev) => {
      const next = prev.includes(gid) ? prev.filter((x) => x !== gid) : [...prev, gid];
      try {
        localStorage.setItem(FAV_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const launchGame = (gid: string, bypassAgeGate = false) => {
    const target = games.find((g) => g.id === gid);
    if (target && !target.kid_safe && !bypassAgeGate) {
      setPendingAgeConfirmGame(target);
      return;
    }
    setPendingAgeConfirmGame(null);
    setLastPlayedId(gid);
    try {
      localStorage.setItem(LAST_PLAYED_KEY, gid);
    } catch {
      // ignore
    }
    setActiveGameId(gid);
  };

  const filteredGames = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return games.filter((g) => {
      if (genreFilter === 'FAVORITES' && !favorites.includes(g.id)) return false;
      else if (genreFilter === 'KID_SAFE' && !g.kid_safe) return false;
      else if (genreFilter !== 'ALL' && genreFilter !== 'FAVORITES' && genreFilter !== 'KID_SAFE') {
        if (g.genre !== genreFilter && !g.category_tags.includes(genreFilter)) return false;
      }
      if (!q) return true;
      return `${g.title} ${g.genre} ${g.subtitle} ${g.cefr_levels.join(' ')}`.toLowerCase().includes(q);
    });
  }, [favorites, games, genreFilter, searchQuery]);

  const activeGame = useMemo(
    () => games.find((g) => g.id === activeGameId) || null,
    [activeGameId, games]
  );

  const heroGame = filteredGames[featuredIdx % Math.max(1, filteredGames.length)] || games[0] || null;
  const continueGame = useMemo(
    () => games.find((g) => g.id === lastPlayedId) || null,
    [games, lastPlayedId]
  );

  if (activeGame) {
    return (
      <GamePlayerHost
        game={activeGame}
        accent={accent}
        initialMode={learningMode}
        onExit={() => {
          setActiveGameId('');
          void loadCatalogAndHistory();
        }}
        onXpUpdated={() => void loadCatalogAndHistory()}
      />
    );
  }

  return (
    <div className="space-y-5 pb-8" data-testid="v25-game-world-launcher">
      {pendingAgeConfirmGame && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Xác nhận độ tuổi 12+"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-2xl border border-amber-400/50 bg-white p-5 shadow-2xl dark:border-amber-700/60 dark:bg-slate-900">
            <h3 className="text-base font-black text-slate-900 dark:text-white">
              Xác nhận độ tuổi ({pendingAgeConfirmGame.age_group})
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
              Bài luyện tương tác <strong>{pendingAgeConfirmGame.title}</strong> thuộc nhóm <strong>12+ (Teen / Adult)</strong> với chủ đề hành động giả tưởng. Xác nhận bạn từ 12 tuổi trở lên hoặc đang học cùng phụ huynh.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setPendingAgeConfirmGame(null)}
                className="rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Quay lại mục 6+
              </button>
              <button
                type="button"
                onClick={() => launchGame(pendingAgeConfirmGame.id, true)}
                className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-emerald-500"
              >
                Tôi từ 12+ · Tiếp tục
              </button>
            </div>
          </div>
        </div>
      )}
      {/* P01 Editorial Featured Hero */}
      {loading ? (
        <div className="flex min-h-[240px] items-center justify-center gap-2 rounded-3xl border border-slate-800 bg-[#0d111a] text-sm text-slate-300">
          <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
          <span>Đang tải danh mục Game World V25.3 ({games.length || '...'} trò chơi)...</span>
        </div>
      ) : loadError ? (
        <div className="rounded-3xl border border-rose-500/40 bg-rose-950/40 p-6 text-sm text-rose-200">
          {loadError}
        </div>
      ) : heroGame ? (
        <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-[#0b101b] text-white shadow-xl">
          <div className="absolute inset-0">
            <img
              src={heroGame.cover_src}
              alt={heroGame.title}
              className="h-full w-full object-cover opacity-35"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#070a12] via-[#070a12]/90 to-[#070a12]/40" />
          </div>

          <div className="relative z-10 grid gap-5 p-4 sm:p-7 lg:grid-cols-12 lg:items-center">
            <div className="space-y-3.5 lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wider text-emerald-300">
                  <Sparkles className="h-3.5 w-3.5" />
                  Featured • {heroGame.genre}
                </span>
                <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-bold text-slate-200">
                  {heroGame.age_group}
                </span>
                <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 font-mono text-[11px] font-bold text-sky-300">
                  {heroGame.cefr_levels.join(' · ')}
                </span>
              </div>

              <div>
                <h1 className="text-xl font-black tracking-tight sm:text-3xl">{heroGame.title}</h1>
                <p className="mt-1 text-xs font-semibold text-slate-300 sm:text-sm">{heroGame.subtitle}</p>
              </div>

              <p className="max-w-2xl text-xs leading-relaxed text-slate-300">{heroGame.summary_vi}</p>

              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <button
                  type="button"
                  data-testid={`v25-play-${heroGame.id}`}
                  onClick={() => launchGame(heroGame.id)}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-2xl bg-emerald-500 px-5 py-2 text-sm font-black text-slate-950 shadow-lg shadow-emerald-500/25 transition hover:bg-emerald-400"
                >
                  <Play className="h-4 w-4 fill-current" />
                  <span>Chơi ngay toàn màn hình</span>
                </button>
                {continueGame && continueGame.id !== heroGame.id && (
                  <button
                    type="button"
                    onClick={() => launchGame(continueGame.id)}
                    className="inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl border border-white/20 bg-white/10 px-4 py-2 text-xs font-bold text-white hover:bg-white/15"
                  >
                    <Gamepad2 className="h-4 w-4 text-emerald-300" />
                    <span>Tiếp tục: {continueGame.title}</span>
                  </button>
                )}
              </div>

              <div className="text-[11px] text-slate-400">
                License: <span className="font-mono text-slate-300">{heroGame.license}</span> • {heroGame.size_label}
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="overflow-hidden rounded-2xl border border-white/15 bg-black/50 shadow-xl">
                <img
                  src={heroGame.cover_src}
                  alt={heroGame.title}
                  className="aspect-video w-full object-cover"
                />
              </div>
              {filteredGames.length > 1 && (
                <div className="mt-2.5 flex justify-center gap-1.5">
                  {filteredGames.slice(0, 12).map((g, i) => (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => setFeaturedIdx(i)}
                      className={`h-2 rounded-full transition-all ${
                        i === featuredIdx % filteredGames.length ? 'w-6 bg-emerald-400' : 'w-2 bg-slate-600'
                      }`}
                      aria-label={`Chọn ${g.title}`}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      ) : null}

      {/* Controls Row: Search + Mode Selector + Horizontal Swipeable 12-Genre Strip */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="relative min-w-[200px] flex-1 max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted)]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm game, thể loại, CEFR..."
              className="min-h-[44px] w-full rounded-2xl border border-[var(--line)] bg-[var(--surface)] pl-9 pr-3 text-xs font-semibold text-[var(--ink)] outline-none focus:border-emerald-500"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Chế độ học tiếng Anh"
              value={learningMode}
              onChange={(e) => setLearningMode(e.target.value as ZopaLearningMode)}
              className="min-h-[44px] rounded-2xl border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-bold text-[var(--ink)] outline-none"
            >
              <option value="LEARNING">Chế độ: Learning (Tích hợp)</option>
              <option value="CASUAL">Chế độ: Casual (Ít hỏi)</option>
              <option value="CHALLENGE">Chế độ: Challenge (Thử thách)</option>
              <option value="EXAM">Chế độ: Exam Practice</option>
            </select>

            <button
              type="button"
              onClick={() => setShowLegacyPanel((p) => !p)}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl border border-[var(--line)] bg-[var(--surface)] px-3 text-xs font-bold text-[var(--muted)] hover:text-[var(--ink)]"
            >
              <Archive className="h-3.5 w-3.5" />
              <span>XP cũ ({legacyTotalXp})</span>
            </button>
          </div>
        </div>

        {/* Single-Row Horizontally Swipeable Genre Strip */}
        <div
          data-testid="v25-genre-strip"
          className="zopa-scroll-x no-scrollbar gap-1.5 pb-1"
        >
          {GENRE_FILTERS.map((f) => {
            const active = genreFilter === f.id;
            return (
              <button
                key={f.id}
                type="button"
                onClick={() => {
                  setGenreFilter(f.id);
                  setFeaturedIdx(0);
                }}
                className={`min-h-[40px] rounded-2xl px-3.5 py-1.5 text-xs font-extrabold whitespace-nowrap transition ${
                  active
                    ? 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
                    : 'border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] hover:border-emerald-400'
                }`}
              >
                {f.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Full Verified Catalog Grid */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {filteredGames.map((g) => {
          const isFav = favorites.includes(g.id);
          return (
            <article
              key={g.id}
              data-testid={`v25-card-${g.id}`}
              className="zopa-card flex flex-col overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] transition hover:border-emerald-400/70"
            >
              <div className="relative aspect-video bg-slate-950">
                <img src={g.cover_src} alt={g.title} loading="lazy" className="h-full w-full object-cover" />
                <span className="absolute left-2.5 top-2.5 rounded-lg bg-black/75 px-2 py-0.5 text-[10px] font-extrabold text-emerald-300">
                  {g.genre}
                </span>
                <button
                  type="button"
                  onClick={() => toggleFavorite(g.id)}
                  aria-label={`Lưu ${g.title}`}
                  className="absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full bg-black/65 text-white hover:bg-black/85"
                >
                  <Heart className={`h-4 w-4 ${isFav ? 'fill-rose-500 text-rose-500' : 'text-slate-200'}`} />
                </button>
              </div>

              <div className="flex flex-1 flex-col justify-between gap-3 p-4">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="inline-flex items-center gap-1 font-bold text-indigo-600 dark:text-indigo-300">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      {g.age_group}
                    </span>
                    <span className="font-mono text-[10px] text-[var(--muted)]">
                      {g.cefr_levels.join('·')} • {g.size_label}
                    </span>
                  </div>
                  <h3 className="text-sm sm:text-base font-black text-[var(--ink)]">{g.title}</h3>
                  <p className="line-clamp-2 text-xs leading-relaxed text-[var(--muted)]">{g.summary_vi}</p>
                </div>

                <div className="space-y-2 border-t border-[var(--line)] pt-2.5">
                  <div className="truncate text-[10px] text-[var(--muted)]">
                    {g.author} • {g.license}
                  </div>
                  <button
                    type="button"
                    data-testid={`v25-launch-${g.id}`}
                    onClick={() => launchGame(g.id)}
                    className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white transition hover:bg-emerald-500"
                  >
                    <Gamepad2 className="h-4 w-4" />
                    <span>Chơi thật toàn màn hình</span>
                  </button>
                </div>
              </div>
            </article>
          );
        })}

        {/* Multiplayer Vocab Arena Room Card */}
        <article className="zopa-card flex flex-col justify-between gap-4 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/15 px-3 py-1 text-[11px] font-extrabold text-rose-600 dark:text-rose-300">
              <Users className="h-3.5 w-3.5" />
              Live Quiz Multiplayer
            </div>
            <h3 className="text-base font-black text-[var(--ink)]">1v1 Vocab Arena</h3>
            <p className="text-xs leading-relaxed text-[var(--muted)]">
              Đấu từ vựng 2 người chơi theo mã phòng WebSocket thời gian thực hoặc đối kháng AI Bot.
            </p>
          </div>
          <button
            type="button"
            onClick={() => (onNavigate ? onNavigate('arena') : (window.location.hash = '#arena'))}
            className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-extrabold text-white transition hover:bg-rose-500"
          >
            <Swords className="h-4 w-4" />
            <span>Mở phòng Arena</span>
          </button>
        </article>
      </section>

      {showLegacyPanel && (
        <section className="zopa-card rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4">
          <h3 className="text-sm font-black text-[var(--ink)]">
            Lịch sử XP game cũ được bảo toàn ({legacyTotalXp} XP)
          </h3>
          <p className="mt-1 text-xs text-[var(--muted)]">
            Các game cũ đã bị gỡ khỏi danh mục chơi theo chuẩn V25.0+. Điểm XP và tiến trình của người học vẫn được bảo toàn đọc-only tại đây.
          </p>
          {legacyItems.length > 0 && (
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {legacyItems.slice(0, 9).map((it) => (
                <div
                  key={`${it.kind}-${it.legacy_id}`}
                  className="rounded-xl border border-[var(--line)] bg-[var(--bg)] px-3 py-2 text-xs"
                >
                  <div className="font-bold text-[var(--ink)]">{it.legacy_id}</div>
                  <div className="text-[11px] text-[var(--muted)]">
                    {it.best_score} XP • {it.status}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};
