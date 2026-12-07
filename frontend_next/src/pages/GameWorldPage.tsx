import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Archive,
  Award,
  CheckCircle2,
  Compass,
  Gamepad2,
  Loader2,
  Play,
  Shield,
  ShieldCheck,
  Sparkles,
  Swords,
  Users,
} from 'lucide-react';
import { apiGet } from '../lib/api';
import { GamePlayerHost, type V25GameCatalogItem } from '../games/GamePlayerHost';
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

type GenreFilter = 'ALL' | 'ROGUELITE' | 'ACTION_RPG' | 'ADVENTURE' | 'KID_SAFE';

const GENRE_FILTERS: Array<{ id: GenreFilter; label: string }> = [
  { id: 'ALL', label: 'Tất cả game mới' },
  { id: 'ROGUELITE', label: 'Action Roguelite' },
  { id: 'ACTION_RPG', label: 'Action RPG' },
  { id: 'ADVENTURE', label: 'Adventure RPG' },
  { id: 'KID_SAFE', label: 'An toàn trẻ nhỏ (6+)' },
];

export const GameWorldPage: React.FC<GameWorldPageProps> = ({ accent, onNavigate }) => {
  const [games, setGames] = useState<V25GameCatalogItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string>('');
  const [activeGameId, setActiveGameId] = useState<string>('');
  const [featuredIdx, setFeaturedIdx] = useState<number>(0);
  const [genreFilter, setGenreFilter] = useState<GenreFilter>('ALL');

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

  const filteredGames = useMemo(() => {
    if (genreFilter === 'ALL') return games;
    if (genreFilter === 'KID_SAFE') return games.filter((g) => g.kid_safe);
    if (genreFilter === 'ADVENTURE') return games.filter((g) => g.category_tags.includes('ADVENTURE'));
    return games.filter((g) => g.category_tags.includes(genreFilter));
  }, [games, genreFilter]);

  const activeGame = useMemo(
    () => games.find((g) => g.id === activeGameId) || null,
    [activeGameId, games]
  );

  const heroGame = filteredGames[featuredIdx % Math.max(1, filteredGames.length)] || games[0] || null;

  if (activeGame) {
    return (
      <div className="space-y-4">
        <GamePlayerHost
          game={activeGame}
          accent={accent}
          onExit={() => {
            setActiveGameId('');
            void loadCatalogAndHistory();
          }}
          onXpUpdated={() => void loadCatalogAndHistory()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-8" data-testid="v25-game-world-launcher">
      {/* Steam Big Picture + Xbox Game Pass Dark Console Hero */}
      {loading ? (
        <div className="flex min-h-[260px] items-center justify-center gap-2 rounded-3xl border border-slate-800 bg-[#0d111a] text-sm text-slate-300">
          <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
          <span>Đang tải danh mục Game World V25.0...</span>
        </div>
      ) : loadError ? (
        <div className="rounded-3xl border border-rose-500/40 bg-rose-950/40 p-6 text-sm text-rose-200">
          {loadError}
        </div>
      ) : heroGame ? (
        <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-[#0b101b] text-white shadow-2xl">
          <div className="absolute inset-0">
            <img
              src={heroGame.cover_src}
              alt={heroGame.title}
              className="h-full w-full object-cover opacity-35 blur-[1px]"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#070a12] via-[#070a12]/88 to-[#070a12]/40" />
          </div>

          <div className="relative z-10 grid gap-6 p-5 sm:p-8 lg:grid-cols-12 lg:items-center">
            <div className="space-y-4 lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-emerald-300">
                  <Sparkles className="h-3.5 w-3.5" />
                  V25.0 Game Mới • Chờ duyệt (OWNER_ACCEPTED=0)
                </span>
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-bold text-slate-200">
                  {heroGame.age_group}
                </span>
                <span className="rounded-full bg-sky-500/20 px-2.5 py-1 font-mono text-[11px] font-bold text-sky-300">
                  {heroGame.cefr_levels.join(' · ')}
                </span>
              </div>

              <div>
                <h1 className="text-2xl font-black tracking-tight sm:text-3xl">{heroGame.title}</h1>
                <p className="mt-1 text-xs font-semibold text-slate-300 sm:text-sm">{heroGame.subtitle}</p>
              </div>

              <p className="max-w-2xl text-xs leading-relaxed text-slate-300 sm:text-sm">
                {heroGame.summary_vi}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  data-testid={`v25-play-${heroGame.id}`}
                  onClick={() => setActiveGameId(heroGame.id)}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-2xl bg-emerald-500 px-6 py-2.5 text-sm font-black text-slate-950 shadow-lg shadow-emerald-500/25 transition hover:bg-emerald-400"
                >
                  <Play className="h-4 w-4 fill-current" />
                  <span>Chơi ngay</span>
                </button>
                <div className="rounded-2xl border border-white/15 bg-white/5 px-3.5 py-2 text-[11px] text-slate-200">
                  <span className="font-bold text-emerald-300">Phím:</span> {heroGame.controls_hint}
                </div>
              </div>

              <div className="text-[11px] text-slate-400">
                Nguồn: <span className="font-mono text-slate-300">{heroGame.license}</span> • Dung lượng:{' '}
                <span className="font-mono text-slate-300">{heroGame.size_label}</span>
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
              {games.length > 1 && (
                <div className="mt-2.5 flex justify-center gap-2">
                  {filteredGames.map((g, i) => (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => setFeaturedIdx(i)}
                      className={`h-2 rounded-full transition-all ${
                        i === featuredIdx % filteredGames.length ? 'w-7 bg-emerald-400' : 'w-2 bg-slate-600'
                      }`}
                      aria-label={`Chọn ${g.title}`}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      ) : (
        <section className="rounded-3xl border border-amber-500/30 bg-amber-950/20 p-6 text-center text-sm text-amber-200">
          Game World đang thay mới toàn bộ.
        </section>
      )}

      {/* Filter Bar (Apple Arcade + Liquid Glass Chips) */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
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
                className={`min-h-[38px] rounded-2xl px-3.5 py-1.5 text-xs font-extrabold transition ${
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

        <button
          type="button"
          onClick={() => setShowLegacyPanel((p) => !p)}
          className="inline-flex min-h-[38px] items-center gap-1.5 rounded-2xl border border-[var(--line)] bg-[var(--surface)] px-3 py-1.5 text-xs font-bold text-[var(--muted)] hover:text-[var(--ink)]"
        >
          <Archive className="h-3.5 w-3.5" />
          <span>Lịch sử XP game cũ ({legacyTotalXp} XP)</span>
        </button>
      </div>

      {/* Full Library Grid */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {filteredGames.map((g) => (
          <article
            key={g.id}
            data-testid={`v25-card-${g.id}`}
            className="zopa-card flex flex-col overflow-hidden rounded-3xl border border-[var(--line)] bg-[var(--surface)] transition hover:border-emerald-400/70"
          >
            <div className="relative aspect-video bg-slate-950">
              <img src={g.cover_src} alt={g.title} className="h-full w-full object-cover" />
              <span className="absolute left-3 top-3 rounded-lg bg-black/75 px-2.5 py-1 text-[10px] font-extrabold text-emerald-300 backdrop-blur-xs">
                {g.genre}
              </span>
              <span className="absolute right-3 top-3 rounded-lg bg-black/75 px-2 py-1 font-mono text-[10px] font-bold text-slate-200 backdrop-blur-xs">
                {g.size_label}
              </span>
            </div>

            <div className="flex flex-1 flex-col justify-between gap-4 p-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 font-bold text-indigo-600 dark:text-indigo-300">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {g.age_group}
                  </span>
                  <span className="font-mono text-[11px] text-[var(--muted)]">
                    {g.quests?.length || 0} nhiệm vụ CEFR
                  </span>
                </div>
                <h3 className="text-base font-black text-[var(--ink)]">{g.title}</h3>
                <p className="text-xs leading-relaxed text-[var(--muted)]">{g.summary_vi}</p>
              </div>

              <div className="space-y-2 border-t border-[var(--line)] pt-3">
                <div className="truncate text-[11px] text-[var(--muted)]">
                  Tác giả: {g.author} • {g.license}
                </div>
                <button
                  type="button"
                  data-testid={`v25-launch-${g.id}`}
                  onClick={() => setActiveGameId(g.id)}
                  className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white transition hover:bg-emerald-500"
                >
                  <Gamepad2 className="h-4 w-4" />
                  <span>Chơi thật toàn màn hình</span>
                </button>
              </div>
            </div>
          </article>
        ))}

        {/* Multiplayer Vocab Arena Room Card */}
        <article className="zopa-card flex flex-col justify-between gap-4 rounded-3xl border border-[var(--line)] bg-[var(--surface)] p-5">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/15 px-3 py-1 text-[11px] font-extrabold text-rose-600 dark:text-rose-300">
              <Users className="h-3.5 w-3.5" />
              Live Quiz Multiplayer
            </div>
            <h3 className="text-base font-black text-[var(--ink)]">1v1 Vocab Arena</h3>
            <p className="text-xs leading-relaxed text-[var(--muted)]">
              Đấu từ vựng 2 người chơi theo mã phòng WebSocket thời gian thực hoặc luyện đối kháng với AI Bot (module đấu trường từ vựng riêng, không dùng game cũ).
            </p>
          </div>
          <button
            type="button"
            onClick={() => (onNavigate ? onNavigate('arena') : (window.location.hash = '#arena'))}
            className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-2xl bg-rose-600 px-4 py-2 text-xs font-extrabold text-white transition hover:bg-rose-500"
          >
            <Swords className="h-4 w-4" />
            <span>Mở phòng Arena</span>
          </button>
        </article>
      </section>

      {/* Read-Only Preserved Legacy XP Drawer (ZERO playable old games) */}
      {showLegacyPanel && (
        <section className="rounded-3xl border border-[var(--line)] bg-[var(--surface)] p-5 text-xs">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2 font-extrabold text-[var(--ink)]">
              <Award className="h-4 w-4 text-amber-500" />
              <span>Lịch sử XP game cũ được bảo toàn (Chỉ đọc · Đã ngừng phát hành từ V25.0)</span>
            </div>
            <span className="font-mono font-bold text-amber-600 dark:text-amber-300">
              Tổng lưu trữ: {legacyTotalXp} XP
            </span>
          </div>
          {legacyItems.length === 0 ? (
            <p className="text-[var(--muted)]">Chưa có dữ liệu điểm lịch sử từ phiên bản trước.</p>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {legacyItems.map((it) => (
                <div
                  key={`${it.kind}_${it.legacy_id}`}
                  className="flex items-center justify-between rounded-xl border border-[var(--line)] bg-[var(--bg)] px-3 py-2"
                >
                  <div>
                    <div className="font-mono font-bold text-[var(--ink)]">{it.legacy_id}</div>
                    <div className="text-[10px] text-[var(--muted)]">Đã ngừng hỗ trợ (410 Gone)</div>
                  </div>
                  <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">
                    {it.best_score} XP
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};

export default GameWorldPage;
