import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  BookOpen,
  CheckCircle2,
  Gamepad2,
  HelpCircle,
  Info,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  ShieldCheck,
  Sparkles,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { setOtaBusy } from '../lib/zopaUpdate';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import { resolveGameControlProfile, type ZopaLearningMode } from './zopaGameInput';
import { ZopaQuestModal } from './ZopaQuestModal';

export interface GameQuestVocab {
  word: string;
  ipa: string;
  vi: string;
}

export interface V25GameQuest {
  id: string;
  cefr: string;
  title_en: string;
  objective_en: string;
  objective_vi: string;
  clue_en?: string;
  min_play_sec: number;
  min_actions: number;
  vocab: GameQuestVocab[];
  reward_xp: number;
}

export interface V25GameCatalogItem {
  id: string;
  slug: string;
  title: string;
  subtitle: string;
  genre: string;
  category_tags: string[];
  age_group: string;
  kid_safe: boolean;
  cefr_levels: string[];
  iframe_src: string;
  cover_src: string;
  upstream_url: string;
  commit_sha: string;
  author: string;
  license: string;
  file_count: number;
  size_bytes: number;
  size_label: string;
  index_sha256: string;
  summary_vi: string;
  controls_hint: string;
  touch_profile: string;
  staging_status: string;
  quests: V25GameQuest[];
}

interface GamePlayerHostProps {
  game: V25GameCatalogItem;
  accent: PreferredAccent;
  initialMode?: ZopaLearningMode;
  onExit: () => void;
  onXpUpdated?: () => void;
}

interface ActiveOfferChoice {
  index: number;
  label: string;
}

export const GamePlayerHost: React.FC<GamePlayerHostProps> = ({
  game,
  accent,
  initialMode = 'LEARNING',
  onExit,
  onXpUpdated,
}) => {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const profile = useMemo(() => resolveGameControlProfile(game.id), [game.id]);

  const [sessionToken, setSessionToken] = useState<string>('');
  const [xp, setXp] = useState<number>(0);
  const [completedQuests, setCompletedQuests] = useState<string[]>([]);
  const [srsWords, setSrsWords] = useState<string[]>([]);
  const [playtimeSec, setPlaytimeSec] = useState<number>(0);
  const [actionsCount, setActionsCount] = useState<number>(0);
  const [canvasActive, setCanvasActive] = useState<boolean>(false);
  const [iframeBooted, setIframeBooted] = useState<boolean>(false);

  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [fitMode, setFitMode] = useState<'fit' | 'fill'>('fit');
  const [paused, setPaused] = useState<boolean>(false);
  const [muted, setMuted] = useState<boolean>(false);
  const [learningMode, setLearningMode] = useState<ZopaLearningMode>(initialMode);
  const [showEnglishDrawer, setShowEnglishDrawer] = useState<boolean>(false);
  const [showControlsGuide, setShowControlsGuide] = useState<boolean>(false);
  const [showTouchPad, setShowTouchPad] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return window.innerWidth < 1024 && (profile.has_dpad || profile.touch_actions.length > 0 || profile.has_numeric_choices);
  });

  const [offerChoices, setOfferChoices] = useState<ActiveOfferChoice[]>([]);
  const [questModalOpen, setQuestModalOpen] = useState<boolean>(false);
  const [questTrigger, setQuestTrigger] = useState<string>('gameplay_milestone');
  const [statusNotice, setStatusNotice] = useState<string>('');
  const [busyQuestId, setBusyQuestId] = useState<string>('');
  const autoQuestCooldownRef = useRef<number>(0);

  const sameOrigin = typeof window !== 'undefined' ? window.location.origin : '';

  // Dedicated Immersive Focus Mode: hides main nav, mascot, header, bottom bar & pauses OTA reload
  useEffect(() => {
    setIframeBooted(false);
    const maxBootWait = window.setTimeout(() => setIframeBooted(true), 2200);
    zopaBus.setStrictExam(true);
    setOtaBusy('game_player', true);
    return () => {
      window.clearTimeout(maxBootWait);
      zopaBus.setStrictExam(false);
      setOtaBusy('game_player', false);
    };
  }, [game.id]);

  // Load verified server session token & persisted user state
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [sess, st] = await Promise.all([
          apiPost<{ session_token?: string }>('/api/v25/gamehub/session', { game_id: game.id }),
          apiGet<{
            xp?: number;
            completed_quests?: string[];
            srs_words?: string[];
          }>(`/api/v25/gamehub/state?game_id=${encodeURIComponent(game.id)}`),
        ]);
        if (!active) return;
        setSessionToken(String(sess.session_token || ''));
        setXp(Number(st.xp || 0));
        setCompletedQuests(Array.isArray(st.completed_quests) ? st.completed_quests : []);
        setSrsWords(Array.isArray(st.srs_words) ? st.srs_words : []);
      } catch (err) {
        if (active) {
          setStatusNotice(err instanceof Error ? err.message : 'Không thể khởi tạo phiên game.');
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [game.id]);

  // Listen ONLY to same-origin zopa_v25_game_bridge heartbeats & real gameplay triggers
  useEffect(() => {
    const onMessage = (ev: MessageEvent) => {
      if (sameOrigin && ev.origin !== sameOrigin) return;
      if (!ev.data || typeof ev.data !== 'object') return;
      const msg = ev.data as Record<string, unknown>;
      if (msg.source !== 'zopa_v25_game_bridge' || msg.gameId !== game.id) return;

      if (msg.type === 'zopa_v25_state') {
        const rawChoices = Array.isArray(msg.choices) ? (msg.choices as ActiveOfferChoice[]) : [];
        setOfferChoices(msg.state === 'levelup_choice' ? rawChoices : []);
        if (msg.state === 'levelup_choice' && learningMode !== 'CASUAL') {
          const now = Date.now();
          if (now - autoQuestCooldownRef.current > 45_000) {
            autoQuestCooldownRef.current = now;
            setQuestTrigger('upgrade_choice');
            setPaused(true);
            iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_pause', paused: true }, sameOrigin || '*');
            setQuestModalOpen(true);
          }
        }
        return;
      }

      if (msg.type === 'zopa_v25_quest_trigger') {
        if (learningMode !== 'CASUAL') {
          setQuestTrigger(String(msg.trigger || 'gameplay_milestone'));
          setPaused(true);
          iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_pause', paused: true }, sameOrigin || '*');
          setQuestModalOpen(true);
        }
        return;
      }

      if (msg.type === 'zopa_v25_ready') {
        setCanvasActive(true);
        setIframeBooted(true);
        return;
      }

      setPlaytimeSec(Number(msg.playtimeSec || 0));
      setActionsCount(Number(msg.actionsCount || 0));
      const isCanvas = Boolean(msg.canvasActive);
      setCanvasActive(isCanvas);
      if (isCanvas) setIframeBooted(true);
    };
    window.addEventListener('message', onMessage);
    return () => {
      window.removeEventListener('message', onMessage);
    };
  }, [game.id, learningMode, sameOrigin]);

  // Sync fullscreen & Esc handling cleanly
  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !document.fullscreenElement && !questModalOpen) {
        onExit();
      }
    };
    document.addEventListener('fullscreenchange', onFsChange);
    window.addEventListener('keydown', onEsc);
    return () => {
      document.removeEventListener('fullscreenchange', onFsChange);
      window.removeEventListener('keydown', onEsc);
    };
  }, [onExit, questModalOpen]);

  // Release iframe focus / mute cleanly on exit
  useEffect(() => {
    return () => {
      try {
        iframeRef.current?.contentWindow?.postMessage(
          { type: 'zopa_v25_mute', muted: true },
          sameOrigin || '*'
        );
        iframeRef.current?.contentWindow?.postMessage(
          { type: 'zopa_v25_pause', paused: true },
          sameOrigin || '*'
        );
      } catch {
        // ignore unmount postMessage errors
      }
    };
  }, [sameOrigin]);

  const sendVirtualKey = useCallback(
    (kind: 'down' | 'up', key: string, code: string, keyCode: number) => {
      const win = iframeRef.current?.contentWindow;
      if (!win) return;
      try {
        iframeRef.current?.focus();
        win.postMessage({ type: 'zopa_v25_input', kind, key, code, keyCode }, sameOrigin || '*');
      } catch {
        // ignore
      }
    },
    [sameOrigin]
  );

  const sendOfferChoice = useCallback(
    (idx: number) => {
      const win = iframeRef.current?.contentWindow;
      if (!win) return;
      try {
        iframeRef.current?.focus();
        win.postMessage({ type: 'zopa_v25_choice', index: idx }, sameOrigin || '*');
      } catch {
        // ignore
      }
    },
    [sameOrigin]
  );

  const toggleFullscreen = async () => {
    const el = stageRef.current;
    if (!el) return;
    try {
      if (!document.fullscreenElement) {
        await el.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      // Responsive dedicated 100dvh viewport fallback already active
    }
  };

  const toggleFitMode = () => {
    const next = fitMode === 'fit' ? 'fill' : 'fit';
    setFitMode(next);
    iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_fit_mode', mode: next }, sameOrigin || '*');
  };

  const togglePause = () => {
    const next = !paused;
    setPaused(next);
    iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_pause', paused: next }, sameOrigin || '*');
  };

  const toggleMute = () => {
    const next = !muted;
    setMuted(next);
    iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_mute', muted: next }, sameOrigin || '*');
  };

  const openQuestChallenge = (triggerName: string) => {
    setQuestTrigger(triggerName);
    setPaused(true);
    iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_pause', paused: true }, sameOrigin || '*');
    setQuestModalOpen(true);
  };

  const closeQuestAndResume = () => {
    setQuestModalOpen(false);
    setPaused(false);
    iframeRef.current?.contentWindow?.postMessage({ type: 'zopa_v25_pause', paused: false }, sameOrigin || '*');
    iframeRef.current?.focus();
  };

  const handleSaveVocabWord = async (word: string) => {
    void zopaAudio.playWord(word, accent === 'UK' ? 'UK' : 'US');
    if (!sessionToken || srsWords.includes(word.toLowerCase())) return;
    try {
      const res = await apiPost<{ srs_words?: string[] }>('/api/v25/gamehub/event', {
        game_id: game.id,
        event_type: 'vocab_srs',
        event_id: `srs_${game.id}_${word.toLowerCase()}`,
        session_token: sessionToken,
        vocab_word: word,
        playtime_sec: playtimeSec,
        actions_count: actionsCount,
        canvas_active: canvasActive,
      });
      if (Array.isArray(res.srs_words)) setSrsWords(res.srs_words);
      setStatusNotice(`Đã lưu "${word}" vào sổ từ vựng SRS.`);
    } catch {
      // Non-fatal
    }
  };

  const handleClaimQuest = async (quest: V25GameQuest) => {
    if (!sessionToken || completedQuests.includes(quest.id)) return;
    setBusyQuestId(quest.id);
    setStatusNotice('');
    try {
      const res = await apiPost<{
        xp?: number;
        xp_awarded?: number;
        completed_quests?: string[];
      }>('/api/v25/gamehub/event', {
        game_id: game.id,
        event_type: 'quest_complete',
        event_id: `${game.id}_${quest.id}_${Math.floor(Date.now() / 1000)}`,
        session_token: sessionToken,
        quest_id: quest.id,
        cefr: quest.cefr,
        playtime_sec: playtimeSec,
        actions_count: actionsCount,
        canvas_active: canvasActive,
      });
      setXp(Number(res.xp ?? xp));
      if (Array.isArray(res.completed_quests)) setCompletedQuests(res.completed_quests);
      setStatusNotice(`Hoàn thành nhiệm vụ "${quest.title_en}" (+${res.xp_awarded || 0} XP).`);
      onXpUpdated?.();
    } catch (err) {
      setStatusNotice(err instanceof Error ? err.message : 'Chưa đủ thao tác thực tế trong game.');
    } finally {
      setBusyQuestId('');
    }
  };

  const showNumericBar = offerChoices.length > 0 || profile.has_numeric_choices;

  return (
    <div
      ref={stageRef}
      data-testid="v25-game-player-host"
      className="fixed inset-0 z-[70] flex h-[100dvh] w-screen flex-col overflow-hidden bg-[#05070c] text-slate-100"
    >
      {/* Compact Dedicated Top Bar (pt safe-area for Android notch/status bar) */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/90 bg-[#0b101b]/95 px-2.5 py-2 pt-[max(0.5rem,env(safe-area-inset-top))] sm:px-4">
        <div className="flex min-w-0 items-center gap-2">
          <button
            type="button"
            onClick={onExit}
            data-testid="v25-exit-game-btn"
            className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-bold text-slate-100 hover:bg-slate-800"
          >
            <X className="h-3.5 w-3.5" />
            <span>Thoát</span>
          </button>
          <div className="min-w-0">
            <h2 className="truncate text-xs sm:text-sm font-extrabold text-white">{game.title}</h2>
            <div className="flex flex-wrap items-center gap-1.5 text-[10px] sm:text-[11px] text-slate-400">
              <span>{profile.genre}</span>
              <span>•</span>
              <span className="font-mono text-emerald-400" data-testid="v25-live-telemetry">
                {Math.round(playtimeSec)}s · {actionsCount} thao tác
              </span>
              <span>•</span>
              <span className="font-bold text-amber-300">{xp} XP</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1">
          <select
            aria-label="Chế độ học tiếng Anh trong game"
            value={learningMode}
            onChange={(e) => setLearningMode(e.target.value as ZopaLearningMode)}
            className="min-h-[38px] rounded-xl border border-slate-700 bg-slate-900 px-2 text-[11px] font-bold text-amber-200 outline-none"
          >
            <option value="CASUAL">Casual</option>
            <option value="LEARNING">Learning</option>
            <option value="CHALLENGE">Challenge</option>
            <option value="EXAM">Exam Practice</option>
          </select>

          <button
            type="button"
            onClick={() => openQuestChallenge('manual_checkpoint')}
            data-testid="v25-trigger-quest-btn"
            className="inline-flex min-h-[38px] items-center gap-1 rounded-xl border border-amber-500/45 bg-amber-500/15 px-2.5 py-1 text-[11px] font-extrabold text-amber-200 hover:bg-amber-500/25"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Thử thách</span>
          </button>

          <button
            type="button"
            onClick={() => setShowControlsGuide((p) => !p)}
            className="inline-flex min-h-[38px] items-center gap-1 rounded-xl border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-bold text-slate-200 hover:bg-slate-800"
            title="Hướng dẫn phím & cảm ứng"
          >
            <HelpCircle className="h-3.5 w-3.5 text-sky-400" />
            <span className="hidden md:inline">Hướng dẫn</span>
          </button>

          <button
            type="button"
            onClick={() => setShowTouchPad((p) => !p)}
            className={`inline-flex min-h-[38px] items-center gap-1 rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
              showTouchPad
                ? 'border-indigo-500 bg-indigo-600/30 text-indigo-200'
                : 'border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800'
            }`}
          >
            <Gamepad2 className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Cảm ứng</span>
          </button>

          <button
            type="button"
            onClick={() => setShowEnglishDrawer((p) => !p)}
            data-testid="v25-toggle-english-drawer"
            className={`inline-flex min-h-[38px] items-center gap-1 rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
              showEnglishDrawer
                ? 'border-emerald-500 bg-emerald-600/25 text-emerald-200'
                : 'border-slate-700 bg-slate-900 text-emerald-300 hover:bg-slate-800'
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            <span>
              ({completedQuests.length}/{game.quests.length})
            </span>
          </button>

          <button
            type="button"
            onClick={toggleFitMode}
            className="hidden sm:inline-flex min-h-[38px] items-center rounded-xl border border-slate-700 bg-slate-900 px-2 text-[11px] font-bold text-slate-200 hover:bg-slate-800"
            title="Chuyển Fit / Fill"
          >
            {fitMode === 'fit' ? 'Fit' : 'Fill'}
          </button>

          <button
            type="button"
            onClick={togglePause}
            aria-label={paused ? 'Tiếp tục' : 'Tạm dừng'}
            className="inline-flex min-h-[38px] items-center justify-center rounded-xl border border-slate-700 bg-slate-900 px-2.5 text-slate-200 hover:bg-slate-800"
          >
            {paused ? <Play className="h-3.5 w-3.5 text-emerald-400" /> : <Pause className="h-3.5 w-3.5" />}
          </button>

          <button
            type="button"
            onClick={toggleMute}
            aria-label={muted ? 'Bật tiếng' : 'Tắt tiếng'}
            className="inline-flex min-h-[38px] items-center justify-center rounded-xl border border-slate-700 bg-slate-900 px-2.5 text-slate-200 hover:bg-slate-800"
          >
            {muted ? <VolumeX className="h-3.5 w-3.5 text-rose-400" /> : <Volume2 className="h-3.5 w-3.5 text-sky-400" />}
          </button>

          <button
            type="button"
            onClick={() => void toggleFullscreen()}
            aria-label="Toàn màn hình"
            className="inline-flex min-h-[38px] items-center justify-center rounded-xl border border-slate-700 bg-slate-900 px-2.5 text-slate-200 hover:bg-slate-800"
          >
            {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Controls & Tutorial Drawer */}
      {showControlsGuide && (
        <div className="border-b border-slate-800 bg-slate-900/95 px-4 py-2.5 text-xs text-slate-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold">
              <Info className="h-4 w-4 shrink-0 text-sky-400" />
              <span>{profile.tutorial_summary_vi}</span>
            </div>
            <span className="font-mono text-[10px] text-slate-400">
              {game.license} • {game.commit_sha.slice(0, 7)}
            </span>
          </div>
          <ol className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 pl-4 text-[11px] text-slate-400 list-decimal">
            {profile.tutorial_steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </div>
      )}

      {/* Main Maximized Viewport + Non-Blocking Drawer */}
      <div className="relative flex min-h-0 flex-1 flex-col lg:flex-row">
        <div
          className="relative flex min-h-0 flex-1 flex-col bg-black"
          onClick={() => {
            try {
              iframeRef.current?.focus();
            } catch {
              // ignore
            }
          }}
        >
          <iframe
            ref={iframeRef}
            src={game.iframe_src}
            title={game.title}
            sandbox="allow-scripts allow-same-origin allow-pointer-lock"
            allow="autoplay; fullscreen"
            onLoad={() => window.setTimeout(() => setIframeBooted(true), 120)}
            className="block min-h-0 w-full flex-1 border-0"
          />
          {!iframeBooted && (
            <div
              data-testid="v25-game-boot-veil"
              className="pointer-events-none absolute inset-0 z-10 flex flex-col items-center justify-center gap-3 bg-[#091529]/92 text-white backdrop-blur-md transition-opacity duration-300"
            >
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-sky-500 to-blue-600 text-white shadow-lg ring-1 ring-white/25">
                <Gamepad2 className="h-7 w-7" />
              </div>
              <div className="text-sm font-black tracking-tight text-sky-100">{game.title}</div>
              <div className="h-1.5 w-36 overflow-hidden rounded-full bg-white/15">
                <div className="h-full w-2/3 animate-pulse rounded-full bg-gradient-to-r from-sky-400 to-amber-300" />
              </div>
            </div>
          )}

          {/* Dynamic 1 / 2 / 3 Upgrade Choices + Profile Touch Controls Bar (never cropped off-screen) */}
          {(showTouchPad || showNumericBar) && (
            <div
              data-testid="v25-touch-controls-bar"
              className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 bg-[#0b101b]/95 px-3 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] select-none"
            >
              {showTouchPad && profile.has_dpad ? (
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    aria-label="Left"
                    onPointerDown={() => sendVirtualKey('down', 'ArrowLeft', 'ArrowLeft', 37)}
                    onPointerUp={() => sendVirtualKey('up', 'ArrowLeft', 'ArrowLeft', 37)}
                    onPointerCancel={() => sendVirtualKey('up', 'ArrowLeft', 'ArrowLeft', 37)}
                    className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-800 text-white active:bg-slate-600"
                  >
                    <ArrowLeft className="h-5 w-5" />
                  </button>
                  <div className="flex flex-col gap-1">
                    <button
                      type="button"
                      aria-label="Up"
                      onPointerDown={() => sendVirtualKey('down', 'ArrowUp', 'ArrowUp', 38)}
                      onPointerUp={() => sendVirtualKey('up', 'ArrowUp', 'ArrowUp', 38)}
                      onPointerCancel={() => sendVirtualKey('up', 'ArrowUp', 'ArrowUp', 38)}
                      className="flex h-9 w-11 items-center justify-center rounded-xl bg-slate-800 text-white active:bg-slate-600"
                    >
                      <ArrowUp className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      aria-label="Down"
                      onPointerDown={() => sendVirtualKey('down', 'ArrowDown', 'ArrowDown', 40)}
                      onPointerUp={() => sendVirtualKey('up', 'ArrowDown', 'ArrowDown', 40)}
                      onPointerCancel={() => sendVirtualKey('up', 'ArrowDown', 'ArrowDown', 40)}
                      className="flex h-9 w-11 items-center justify-center rounded-xl bg-slate-800 text-white active:bg-slate-600"
                    >
                      <ArrowDown className="h-4 w-4" />
                    </button>
                  </div>
                  <button
                    type="button"
                    aria-label="Right"
                    onPointerDown={() => sendVirtualKey('down', 'ArrowRight', 'ArrowRight', 39)}
                    onPointerUp={() => sendVirtualKey('up', 'ArrowRight', 'ArrowRight', 39)}
                    onPointerCancel={() => sendVirtualKey('up', 'ArrowRight', 'ArrowRight', 39)}
                    className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-800 text-white active:bg-slate-600"
                  >
                    <ArrowRight className="h-5 w-5" />
                  </button>
                </div>
              ) : (
                <div className="text-[11px] font-semibold text-slate-300">{profile.tutorial_summary_vi}</div>
              )}

              <div className="flex flex-wrap items-center justify-end gap-1.5">
                {showNumericBar &&
                  [0, 1, 2].map((idx) => {
                    const offer = offerChoices.find((o) => o.index === idx);
                    return (
                      <button
                        key={`choice-${idx}`}
                        type="button"
                        data-testid={`v25-choice-btn-${idx}`}
                        onClick={() => sendOfferChoice(idx)}
                        className={`min-h-[44px] rounded-xl border px-3 py-1.5 text-xs font-extrabold transition active:scale-95 ${
                          offer
                            ? 'border-amber-400 bg-amber-500 text-slate-950 shadow-lg'
                            : 'border-amber-500/40 bg-amber-950/50 text-amber-200 hover:bg-amber-900/60'
                        }`}
                      >
                        {offer ? `${idx + 1}: ${offer.label.slice(0, 16)}` : `Chọn ${idx + 1}`}
                      </button>
                    );
                  })}

                {showTouchPad &&
                  profile.touch_actions.map((btn) => (
                    <button
                      key={btn.id}
                      type="button"
                      onPointerDown={() => sendVirtualKey('down', btn.key, btn.code, btn.keyCode)}
                      onPointerUp={() => sendVirtualKey('up', btn.key, btn.code, btn.keyCode)}
                      onPointerCancel={() => sendVirtualKey('up', btn.key, btn.code, btn.keyCode)}
                      className={`min-h-[44px] rounded-xl px-3 py-1.5 text-xs font-extrabold text-white shadow active:scale-95 ${btn.accentCls}`}
                    >
                      {btn.label}
                    </button>
                  ))}
              </div>
            </div>
          )}
        </div>

        {/* Non-blocking Optional English Integration Drawer */}
        {showEnglishDrawer && (
          <aside className="flex max-h-[42dvh] w-full shrink-0 flex-col gap-3 overflow-y-auto border-t border-slate-800 bg-[#0d121d] p-4 lg:max-h-none lg:w-80 lg:border-l lg:border-t-0">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-emerald-400">
                <Sparkles className="h-3.5 w-3.5" />
                <span>English Inside Gameplay</span>
              </div>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                <ShieldCheck className="h-3 w-3" />
                {xp} XP
              </span>
            </div>

            {statusNotice && (
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] font-medium text-amber-200">
                {statusNotice}
              </div>
            )}

            <div className="space-y-3">
              {game.quests.map((q) => {
                const done = completedQuests.includes(q.id);
                const ready =
                  playtimeSec >= q.min_play_sec && actionsCount >= q.min_actions && canvasActive;
                return (
                  <div
                    key={q.id}
                    className={`space-y-2 rounded-2xl border p-3 ${
                      done
                        ? 'border-emerald-500/40 bg-emerald-950/30'
                        : 'border-slate-800 bg-slate-900/80'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-300">
                        {q.cefr} · +{q.reward_xp} XP
                      </span>
                      {done && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Đã nhận
                        </span>
                      )}
                    </div>
                    <h3 className="text-xs font-extrabold text-white">{q.title_en}</h3>
                    <p className="text-[11px] leading-relaxed text-slate-300">{q.objective_en}</p>
                    <p className="text-[11px] italic text-slate-400">{q.objective_vi}</p>

                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {q.vocab.map((v) => {
                        const saved = srsWords.includes(v.word.toLowerCase());
                        return (
                          <button
                            key={v.word}
                            type="button"
                            onClick={() => void handleSaveVocabWord(v.word)}
                            className={`rounded-lg border px-2 py-1 text-left text-[10px] transition ${
                              saved
                                ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-200'
                                : 'border-slate-700 bg-slate-800/80 text-slate-200 hover:border-sky-400'
                            }`}
                            title={`Nhấn để nghe & lưu "${v.word}" (${v.vi})`}
                          >
                            <span className="font-bold">{v.word}</span>{' '}
                            <span className="font-mono text-slate-400">{v.ipa}</span>
                            <div className="text-[9px] text-slate-400">{v.vi}</div>
                          </button>
                        );
                      })}
                    </div>

                    {!done && (
                      <button
                        type="button"
                        disabled={!ready || busyQuestId === q.id}
                        onClick={() => void handleClaimQuest(q)}
                        className="mt-1 flex w-full items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-[11px] font-extrabold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
                      >
                        {ready
                          ? `Xác nhận hoàn thành (+${q.reward_xp} XP)`
                          : `Chơi tối thiểu ${q.min_play_sec}s & ${q.min_actions} thao tác (${Math.round(playtimeSec)}s / ${actionsCount})`}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </aside>
        )}
      </div>

      {/* ZopaQuest Real Gameplay-Triggered English Challenge Modal */}
      <ZopaQuestModal
        open={questModalOpen}
        gameId={game.id}
        sessionToken={sessionToken}
        trigger={questTrigger}
        learningMode={learningMode}
        accent={accent}
        playtimeSec={playtimeSec}
        actionsCount={actionsCount}
        canvasActive={canvasActive}
        onCloseAndResume={closeQuestAndResume}
        onRewardGranted={(newXp, _awarded, msg) => {
          setXp(newXp);
          setStatusNotice(msg);
          onXpUpdated?.();
        }}
      />
    </div>
  );
};
