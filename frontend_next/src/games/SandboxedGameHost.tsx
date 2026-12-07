import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  Award,
  CheckCircle2,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  Scale,
  ShieldCheck,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';

export type OssGameId =
  | 'neverwell_moor'
  | 'gothicvania_cemetery'
  | 'typeemup'
  | 'word_sokoban'
  | 'memory_safari'
  | 'typeblaster'
  | 'blob_knight';

export interface OssGameSpec {
  id: OssGameId;
  title: string;
  subtitle: string;
  iframeSrc: string;
  coverSrc: string;
  repoUrl: string;
  commitSha: string;
  author: string;
  licenseType: string;
  licenseYear: string;
  sameOriginAssets?: boolean;
  excludedAssets: string[];
  adaptedFeatures: string[];
  controlsHint: string;
}

export const OSS_GAME_SPECS: Record<OssGameId, OssGameSpec> = {
  neverwell_moor: {
    id: 'neverwell_moor',
    title: 'Neverwell Moor (Open-Source Pixel RPG)',
    subtitle: 'Liberated Pixel Cup Top-Down Action RPG • Village, Cave & Quests',
    iframeSrc: '/games/neverwell-moor/index.html',
    coverSrc: '/games/neverwell-moor/resources/img/logo.png',
    repoUrl: 'https://github.com/blipjoy/nm-prototype',
    commitSha: '99e23cd262d252d7a97b1a52e11c9207ca2bccaf',
    author: 'Jason Oster & LPC Contributors',
    licenseType: 'MIT + CC-BY-SA-3.0',
    licenseYear: '2012',
    sameOriginAssets: true,
    excludedAssets: ['None — full original Tiled .tmx maps, LPC sprites & OGG audio preserved under COPYING.txt + AUTHORS.txt'],
    adaptedFeatures: [
      'Game Action RPG nguyên bản (melonJS + Chipmunk physics): làng, sông cầu gỗ, rương kho báu, quái vật, hang động & NPC',
      'Nhiệm vụ tiếng Anh tích hợp theo bối cảnh (English Inside Gameplay), tra từ nhanh IPA/TTS & lưu SRS',
      'Đồng bộ XP, Relic và tiến độ nhiệm vụ về tài khoản Zopalish qua cầu nối origin-checked',
    ],
    controlsHint: 'Enter / Space bắt đầu • Mũi tên / WASD di chuyển • Z / X tương tác & tấn công',
  },
  gothicvania_cemetery: {
    id: 'gothicvania_cemetery',
    title: 'Gothicvania Cemetery (Pixel Action)',
    subtitle: 'Authentic Ansimuz 2D Pixel Action Platformer • 3 Stages & Combat',
    iframeSrc: '/games/gothicvania-cemetery/index.html',
    coverSrc: '/assets/pixel_games/hollow/biomes/cemetery/graveyard.png',
    repoUrl: 'https://github.com/humancto/legacy-games',
    commitSha: 'ff95c98fdbb262d24804dd6e647582d978e98d89d',
    author: 'humancto & Ansimuz',
    licenseType: 'MIT + CC0 Art',
    licenseYear: '2025',
    sameOriginAssets: true,
    excludedAssets: ['None — full original HTML5 Canvas action engine, parallax clouds, WebAudio SFX & Ansimuz sprites intact'],
    adaptedFeatures: [
      'Hành động đi cảnh pixel nguyên bản: chạy, nhảy, tấn công cận chiến, quái vật & 3 màn chơi',
      'Thử thách từ vựng & nhiệm vụ chiến đấu tiếng Anh CEFR A1–C2 đi kèm theo tiến trình',
      'Đồng bộ XP, thành tựu & tiến độ qua cầu nối ZopaGameHub an toàn (không lộ token)',
    ],
    controlsHint: 'Mũi tên trái/phải chạy • Space/Up nhảy • Z/J chém kiếm • Enter qua màn',
  },
  typeemup: {
    id: 'typeemup',
    title: 'TypeEmUp: Space Typing Shooter',
    subtitle: 'Lock-On Wave & Boss Typing Shooter • CEFR A1–C2',
    iframeSrc: './games/typeemup/index.html',
    coverSrc: './games/typeemup/cover.svg',
    repoUrl: 'https://github.com/RednibCoding/TypeEmUp',
    commitSha: 'fea8cd5cbb2dd8faafd53c1279d683ede9f64cab',
    author: 'Michael Binder',
    licenseType: 'MIT',
    licenseYear: '2025',
    excludedAssets: [
      'public/music.mp3 (2.44 MB unverified audio — stripped & replaced with ZopaSFX WebAudio)',
      'public/shoot.mp3 (FL Studio 2013 sample), public/explosion.wav, public/click.wav — stripped & replaced with procedural WebAudio SFX',
    ],
    adaptedFeatures: [
      'Khóa mục tiêu bằng khung xoay động thu hẹp theo từng ký tự & Boss đa HP mỗi 5 vòng',
      'Nạp trực tiếp từ vựng CEFR A1–C2 từ Zopalish kèm phiên âm IPA & nghĩa tiếng Việt',
      'Tính WPM, Accuracy, Time Multiplier (x1.25–x3), hỗ trợ Tab đổi mục tiêu & Esc tạm dừng',
    ],
    controlsHint: 'Gõ chữ cái để khóa & bắn • Tab đổi mục tiêu • Esc tạm dừng',
  },
  word_sokoban: {
    id: 'word_sokoban',
    title: 'Word Sokoban: Grammar Dungeon',
    subtitle: 'Push Word Crates onto Part-of-Speech Pedestals • 5 Rooms',
    iframeSrc: './games/word-sokoban/index.html',
    coverSrc: './games/word-sokoban/cover.svg',
    repoUrl: 'https://github.com/taniarascia/sokoban',
    commitSha: '23ee71c46566506d85445130c78dfae2b6347792',
    author: 'Tania Rascia',
    licenseType: 'MIT',
    licenseYear: '2021',
    excludedAssets: [
      'Zero external media or trackers; procedural WebAudio SFX & Canvas tileset only',
    ],
    adaptedFeatures: [
      'Đẩy thùng từ vựng tiếng Anh vào đúng bệ từ loại (NOUN, VERB, ADJ, ADV, PREP) qua 5 phòng hầm ngục',
      'Nạp từ vựng CEFR A1–C2 trực tiếp từ Zopalish kèm nghĩa tiếng Việt',
      'Hỗ trợ phím WASD/Mũi tên, D-pad chạm di động, Hoàn tác (Z) & Làm lại (R)',
    ],
    controlsHint: 'WASD / Mũi tên di chuyển • Z hoàn tác • R làm lại phòng • Esc tạm dừng',
  },
  memory_safari: {
    id: 'memory_safari',
    title: 'Little Explorers Memory Safari',
    subtitle: 'Child-Safe Phonics & Picture Flip-Card Adventure',
    iframeSrc: './games/memory-safari/index.html',
    coverSrc: './games/memory-safari/cover.svg',
    repoUrl: 'https://github.com/mmenavas/memory-game',
    commitSha: '7da33da0286588f5a4770a8f6ddab7ea20f28090',
    author: 'Maximo Mena',
    licenseType: 'MIT',
    licenseYear: '2017',
    excludedAssets: [
      'images/fruits/*.jpg & images/gear.png — stripped & replaced with verified /assets/v5-preschool/*.svg illustrations',
    ],
    adaptedFeatures: [
      'Lật thẻ ghép cặp minh họa an toàn cho trẻ nhỏ (không đồng hồ đếm ngược gây áp lực)',
      'Chế độ Hình & Hình (3–4 tuổi) và Hình & Từ Phonics (4–6+ tuổi)',
      'Tự động phát âm tiếng Anh chậm 0.72x qua hệ thống âm thanh Zopalish khi lật thẻ',
    ],
    controlsHint: 'Chạm hoặc bấm vào thẻ để lật và nghe phát âm tiếng Anh',
  },
  typeblaster: {
    id: 'typeblaster',
    title: 'TypeBlaster: English Vocab Edition',
    subtitle: 'Space Typing Arcade Shooter • MIT Open Source + Zopalish CEFR',
    iframeSrc: './games/typeblaster/index.html',
    coverSrc: './games/typeblaster/cover.svg',
    repoUrl: 'https://github.com/lijoraj-p-r/TypeBlaster',
    commitSha: 'aee1e70d818715000464ae47d8c47ec42b7c0a39',
    author: 'Lijoraj.p.r',
    licenseType: 'MIT',
    licenseYear: '2025',
    excludedAssets: [
      'assets/bgTheme.mp3 (25.7 MB unverified audio — replaced with procedural WebAudio synth)',
      'assets/ClickSound.wav & assets/explotionSound.wav (replaced with WebAudio synth)',
      'AboutDev.html & external verification/portfolio links',
    ],
    adaptedFeatures: [
      'Gõ từ tiếng Anh theo cấp độ CEFR A1–C2 trực tiếp từ kho từ vựng Zopalish',
      'Hiển thị nghĩa tiếng Việt, từ loại và phiên âm IPA cho tàu mục tiêu',
      'Đo WPM, độ chính xác, Wave, Combo & bàn phím chạm cho di động',
    ],
    controlsHint: 'Gõ chữ cái để bắn • Tab đổi mục tiêu • Esc tạm dừng',
  },
  blob_knight: {
    id: 'blob_knight',
    title: 'Blob Knight: English Quest RPG',
    subtitle: '10-Depth HTML5 Canvas Action RPG • MIT Open Source + Zopalish Quests',
    iframeSrc: './games/blob-knight/index.html',
    coverSrc: './games/blob-knight/cover.svg',
    repoUrl: 'https://github.com/zixygit/blob-knight',
    commitSha: 'afeb859970d8b339ae6134483b4e4877a076def3',
    author: 'zixygit',
    licenseType: 'MIT',
    licenseYear: '2026',
    excludedAssets: [
      'js/steam.js (Steamworks bridge disabled/omitted for pure web sandbox)',
      'src-tauri/ & Playwright test fixtures',
    ],
    adaptedFeatures: [
      'Giữ nguyên 10 tầng hầm ngục, Boss, vũ khí, kỹ năng Dash/Chain & Joystick cảm ứng',
      'Phong ấn Cổng tầng, Kho báu bí mật & Cuộn giấy Thương nhân tích hợp câu đố CEFR',
      'Giải đúng nhận thưởng Gold, HP, +ATK & giảm giá 25% tại Campfire Merchant',
    ],
    controlsHint: 'WASD di chuyển • Space đánh (giữ tụ lực) • R bắn xa • Shift lướt • P tạm dừng',
  },
};

const MIT_LICENSE_TEMPLATE = (year: string, author: string) =>
  `MIT License\n\nCopyright (c) ${year} ${author}\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.`;

interface GameHubQuestVocab {
  word: string;
  ipa: string;
  vi: string;
}

interface GameHubQuest {
  id: string;
  cefr: string;
  title_en: string;
  objective_en: string;
  objective_vi: string;
  vocab: GameHubQuestVocab[];
  reward_xp: number;
}

interface GameHubCloudState {
  xp: number;
  completed_quests: string[];
  inventory: string[];
  srs_words: string[];
  quests: GameHubQuest[];
}

interface VocabRoundItem {
  word?: string;
  answer?: string;
  ipa?: string;
  pos?: string;
  cefr?: string;
  example?: string;
}

interface TelemetryState {
  score: number;
  bestScore: number;
  accuracy: number;
  wpmOrKills: number;
  stageOrDepth: number;
  wordsCompleted: number;
}

interface WordToast {
  word: string;
  vi: string;
  ipa: string;
  pos: string;
  correct?: boolean;
}

interface SandboxedGameHostProps {
  gameId: OssGameId;
  initialCefr?: string;
  initialMuted?: boolean;
  accent?: PreferredAccent;
  onBackToHub: () => void;
  onStatsUpdated: () => void;
}

const CEFR_LEVELS = ['ALL', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

function cancelAllHostTts(): void {
  zopaAudio.stopAll();
  try {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  } catch {
    // ignore speechSynthesis errors
  }
}

export const SandboxedGameHost: React.FC<SandboxedGameHostProps> = ({
  gameId,
  initialCefr = 'ALL',
  initialMuted = false,
  accent = 'UK',
  onBackToHub,
  onStatsUpdated,
}) => {
  const spec = OSS_GAME_SPECS[gameId];
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const hostBoxRef = useRef<HTMLDivElement | null>(null);
  const lastCompleteSigRef = useRef<string>('');

  const [cefr, setCefr] = useState<string>(initialCefr);
  const [paused, setPaused] = useState<boolean>(false);
  const [muted, setMuted] = useState<boolean>(initialMuted);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [iframeKey, setIframeKey] = useState<number>(1);
  const [showLicense, setShowLicense] = useState<boolean>(false);
  const [ready, setReady] = useState<boolean>(false);
  const [saveBadge, setSaveBadge] = useState<string>('');
  const [lastWord, setLastWord] = useState<WordToast | null>(null);
  const [showQuestVi, setShowQuestVi] = useState<boolean>(false);
  const [gameHubState, setGameHubState] = useState<GameHubCloudState | null>(null);
  const isRealNativeGame = gameId === 'neverwell_moor' || gameId === 'gothicvania_cemetery';
  const [telemetry, setTelemetry] = useState<TelemetryState>({
    score: 0,
    bestScore: 0,
    accuracy: 100,
    wpmOrKills: 0,
    stageOrDepth: 1,
    wordsCompleted: 0,
  });

  const postToSandbox = useCallback((msg: Record<string, unknown>) => {
    const win = iframeRef.current?.contentWindow;
    if (!win) return;
    win.postMessage(msg, spec.sameOriginAssets ? window.location.origin : '*');
  }, [spec.sameOriginAssets]);

  const loadGameHubState = useCallback(async () => {
    if (!isRealNativeGame) return;
    try {
      const res = await apiGet<{ ok: boolean } & GameHubCloudState>(
        `/api/v24/gamehub/state?game_id=${encodeURIComponent(gameId)}`
      );
      if (res?.ok) {
        setGameHubState({
          xp: Number(res.xp || 0),
          completed_quests: Array.isArray(res.completed_quests) ? res.completed_quests : [],
          inventory: Array.isArray(res.inventory) ? res.inventory : ['Traveler Map'],
          srs_words: Array.isArray(res.srs_words) ? res.srs_words : [],
          quests: Array.isArray(res.quests) ? res.quests : [],
        });
        setTelemetry((prev) => ({ ...prev, bestScore: Math.max(prev.bestScore, Number(res.xp || 0)) }));
      }
    } catch {
      // non-fatal
    }
  }, [gameId, isRealNativeGame]);

  useEffect(() => {
    void loadGameHubState();
  }, [loadGameHubState]);

  const recordGameHubEvent = useCallback(
    async (payload: {
      event_type: string;
      xp_delta?: number;
      quest_id?: string;
      vocab_word?: string;
      save_snapshot?: Record<string, unknown>;
    }) => {
      try {
        const res = await apiPost<{ ok: boolean } & GameHubCloudState>('/api/v24/gamehub/event', {
          game_id: gameId,
          cefr,
          ...payload,
        });
        if (res?.ok) {
          setGameHubState((prev) => ({
            xp: Number(res.xp || 0),
            completed_quests: res.completed_quests || [],
            inventory: res.inventory || ['Traveler Map'],
            srs_words: res.srs_words || [],
            quests: prev?.quests || [],
          }));
          setSaveBadge('Đã lưu Cloud Bridge');
          onStatsUpdated();
        }
      } catch {
        // non-fatal
      }
    },
    [cefr, gameId, onStatsUpdated]
  );

  const fetchPackAndInit = useCallback(
    async (targetCefr: string) => {
      try {
        const [r1, r2, saveRes] = await Promise.all([
          apiGet<{ items?: VocabRoundItem[] }>(
            `/api/games/round?mode=vocab_blitz&cefr=${encodeURIComponent(targetCefr)}&count=20`
          ),
          apiGet<{ items?: VocabRoundItem[] }>(
            `/api/games/round?mode=vocab_blitz&cefr=${encodeURIComponent(targetCefr)}&count=20`
          ),
          apiGet<{ high_score?: number }>(`/api/games/save/${encodeURIComponent(gameId)}`),
        ]);

        const seen = new Set<string>();
        const words: Array<{
          word: string;
          vi: string;
          ipa: string;
          pos: string;
          cefr: string;
          example: string;
        }> = [];
        for (const item of [...(r1?.items || []), ...(r2?.items || [])]) {
          const w = String(item.word || '').trim();
          const vi = String(item.answer || '').trim();
          if (!w || !vi || seen.has(w.toLowerCase())) continue;
          seen.add(w.toLowerCase());
          words.push({
            word: w,
            vi,
            ipa: String(item.ipa || '').trim(),
            pos: String(item.pos || '').trim(),
            cefr: String(item.cefr || targetCefr || 'B1').trim(),
            example: String(item.example || '').trim(),
          });
        }

        const savedBest = Number(saveRes?.high_score || 0);
        setTelemetry((prev) => ({
          ...prev,
          bestScore: Math.max(prev.bestScore, savedBest),
        }));

        postToSandbox({
          type: 'ZOPA_INIT_PACK',
          cefr: targetCefr,
          words,
          highScore: savedBest,
          muted,
        });
      } catch {
        postToSandbox({
          type: 'ZOPA_INIT_PACK',
          cefr: targetCefr,
          muted,
        });
      }
    },
    [gameId, muted, postToSandbox]
  );

  // Stop any Zopalish TTS immediately when mounting or unmuting the sandboxed game
  useEffect(() => {
    if (!muted) {
      cancelAllHostTts();
    }
    return () => {
      cancelAllHostTts();
    };
  }, [muted]);

  // Listen strictly to messages originating from our sandboxed iframeRef
  useEffect(() => {
    const onMessage = async (event: MessageEvent) => {
      if (!iframeRef.current || event.source !== iframeRef.current.contentWindow) {
        return;
      }
      const data = event.data;
      if (!data || typeof data !== 'object' || typeof data.type !== 'string') {
        return;
      }
      if (data.source === 'zopa-gamehub' && data.gameId === gameId) {
        if (event.origin !== window.location.origin) {
          return;
        }
        if (data.type === 'ZOPA_GAME_READY') {
          setReady(true);
          void recordGameHubEvent({ event_type: 'ready', save_snapshot: { last_ready: new Date().toISOString() } });
        } else if (data.type === 'ZOPA_GAME_HEARTBEAT') {
          const acts = Number(data.actionCount || 0);
          setTelemetry((prev) => ({
            ...prev,
            wordsCompleted: acts,
            score: Math.max(prev.score, acts * 5),
            bestScore: Math.max(prev.bestScore, acts * 5),
          }));
          void recordGameHubEvent({
            event_type: 'heartbeat',
            xp_delta: 5,
            save_snapshot: { actions: acts, elapsed_sec: Number(data.elapsedSec || 0) },
          });
        }
        return;
      }
      if (
        data.source !== 'zopalish-game' ||
        data.gameId !== gameId
      ) {
        return;
      }

      const payload =
        data.payload && typeof data.payload === 'object'
          ? (data.payload as Record<string, unknown>)
          : {};

      if (data.type === 'ZOPA_GAME_READY') {
        setReady(true);
        void fetchPackAndInit(cefr);
        return;
      }

      if (data.type === 'ZOPA_PLAY_WORD') {
        const word = String(payload.word || '').trim().slice(0, 60);
        const rate = Number(payload.rate || 1.0);
        if (word && !muted) {
          void zopaAudio.playWord(word, accent, Number.isFinite(rate) ? rate : 1.0);
        }
        return;
      }

      if (data.type === 'ZOPA_EVENT_WORD') {
        const word = String(payload.word || '').trim().slice(0, 60);
        if (word) {
          const isOk = typeof payload.correct === 'boolean' ? payload.correct : true;
          setLastWord({
            word,
            vi: String(payload.vi || '').trim().slice(0, 120),
            ipa: String(payload.ipa || '').trim().slice(0, 60),
            pos: String(payload.pos || '').trim().slice(0, 20),
            correct: isOk,
          });
          zopaBus.emitEvent(isOk ? 'answer_correct' : 'answer_incorrect', {
            gameId,
            word,
          });
        }
        return;
      }

      if (data.type === 'ZOPA_EVENT_RUN') {
        const score = Math.max(0, Math.floor(Number(payload.score || 0)));
        const bestScore = Math.max(score, Math.floor(Number(payload.bestScore || 0)));
        const accuracy = Math.max(0, Math.min(100, Math.round(Number(payload.accuracy ?? 100))));
        const stageOrDepth = Math.max(
          1,
          Math.floor(Number(payload.wave || payload.depth || 1))
        );
        const wpmOrKills = Math.max(
          0,
          Math.floor(Number(gameId === 'blob_knight' ? payload.kills || 0 : payload.wpm || 0))
        );
        const wordsCompleted = Math.max(0, Math.floor(Number(payload.wordsCompleted || 0)));
        const maxCombo = Math.max(0, Math.floor(Number(payload.maxCombo || 0)));
        const durationSec = Math.max(0, Math.floor(Number(payload.durationSec || 0)));
        const reason = String(payload.reason || 'progress');

        setTelemetry((prev) => ({
          score,
          bestScore: Math.max(prev.bestScore, bestScore),
          accuracy,
          wpmOrKills,
          stageOrDepth,
          wordsCompleted,
        }));

        try {
          await apiPut(`/api/games/save/${encodeURIComponent(gameId)}`, {
            high_score: bestScore,
            state: {
              cefr,
              last_score: score,
              accuracy,
              stage_or_depth: stageOrDepth,
              words_completed: wordsCompleted,
              wpm_or_kills: wpmOrKills,
              defeated_bosses: Array.isArray(payload.defeatedBosses)
                ? payload.defeatedBosses.slice(0, 20)
                : [],
              updated_at: new Date().toISOString(),
            },
          });
          setSaveBadge('Đã lưu server');
          onStatsUpdated();
        } catch {
          setSaveBadge('Lưu tạm cục bộ');
        }

        const shouldComplete =
          reason === 'gameover' ||
          reason === 'victory' ||
          reason === 'boss_slain' ||
          reason === 'depth_clear';
        const sig = `${reason}:${score}:${stageOrDepth}:${wordsCompleted}`;
        if (shouldComplete && (score > 0 || wordsCompleted > 0) && sig !== lastCompleteSigRef.current) {
          lastCompleteSigRef.current = sig;
          const totalClamped = Math.max(1, Math.min(50, Math.max(wordsCompleted, 5)));
          const correctClamped = Math.max(
            0,
            Math.min(totalClamped, Math.round((accuracy / 100) * totalClamped))
          );
          try {
            await apiPost('/api/games/complete', {
              mode: gameId,
              cefr,
              score,
              correct: correctClamped,
              total: totalClamped,
              max_combo: maxCombo,
              duration_sec: durationSec,
            });
            if (reason === 'victory' || reason === 'boss_slain' || reason === 'depth_clear') {
              zopaBus.emitEvent('game_win', { gameId, score, stageOrDepth });
            }
            onStatsUpdated();
          } catch {
            // non-fatal
          }
        }
      }
    };

    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [accent, cefr, fetchPackAndInit, gameId, muted, onStatsUpdated, recordGameHubEvent]);

  // Track fullscreen changes
  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const handleCefrChange = (nextCefr: string) => {
    setCefr(nextCefr);
    void fetchPackAndInit(nextCefr);
  };

  const handleTogglePause = () => {
    const next = !paused;
    setPaused(next);
    postToSandbox({ type: next ? 'ZOPA_PAUSE' : 'ZOPA_RESUME' });
  };

  const handleToggleMute = () => {
    const next = !muted;
    setMuted(next);
    if (!next) {
      cancelAllHostTts();
    }
    postToSandbox({ type: 'ZOPA_MUTE', muted: next });
  };

  const handleRestart = () => {
    setPaused(false);
    setReady(false);
    setSaveBadge('');
    lastCompleteSigRef.current = '';
    setIframeKey((k) => k + 1);
  };

  const handleToggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement && hostBoxRef.current) {
        await hostBoxRef.current.requestFullscreen();
      } else if (document.fullscreenElement) {
        await document.exitFullscreen();
      }
    } catch {
      // fullscreen blocked by browser policy
    }
  };

  const handleExit = () => {
    cancelAllHostTts();
    onBackToHub();
  };

  return (
    <div ref={hostBoxRef} className="space-y-3 bg-slate-950/95 p-3 sm:p-4 rounded-2xl border border-slate-800 text-slate-100">
      {/* Unified Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-800">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            onClick={handleExit}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold text-slate-100 transition shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Về Game Hub
          </button>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-sm sm:text-base font-extrabold truncate">{spec.title}</h2>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-[10px] font-bold text-emerald-300 shrink-0">
                <ShieldCheck className="w-3 h-3" />
                Sandboxed Iframe
              </span>
            </div>
            <p className="text-[11px] text-slate-400 truncate">{spec.controlsHint}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {/* CEFR Selector */}
          <div className="flex items-center gap-1 bg-slate-900 border border-slate-700 rounded-xl p-1">
            {CEFR_LEVELS.map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => handleCefrChange(lvl)}
                className={`px-2 py-1 rounded-lg text-[11px] font-bold transition ${
                  cefr === lvl
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800'
                }`}
              >
                {lvl === 'ALL' ? 'A1–C2' : lvl}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={handleTogglePause}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold transition"
            title={paused ? 'Tiếp tục' : 'Tạm dừng'}
          >
            {paused ? <Play className="w-3.5 h-3.5 text-emerald-400" /> : <Pause className="w-3.5 h-3.5 text-sky-400" />}
            {paused ? 'Tiếp tục' : 'Tạm dừng'}
          </button>

          <button
            type="button"
            onClick={handleRestart}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold transition"
            title="Chơi lại"
          >
            <RotateCcw className="w-3.5 h-3.5 text-amber-400" />
            Chơi lại
          </button>

          <button
            type="button"
            onClick={handleToggleMute}
            className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-bold border transition ${
              muted
                ? 'bg-slate-900 border-slate-700 text-slate-400'
                : 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
            }`}
            title="Bật/Tắt âm thanh & Tắt TTS nền"
          >
            {muted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
            {muted ? 'Tắt tiếng' : 'Audio Focus'}
          </button>

          <button
            type="button"
            onClick={() => void handleToggleFullscreen()}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold transition"
            title="Toàn màn hình"
          >
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>

          <button
            type="button"
            onClick={() => setShowLicense(true)}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/40 text-xs font-bold text-indigo-200 transition"
          >
            <Scale className="w-3.5 h-3.5" />
            License &amp; Attribution
          </button>
        </div>
      </div>

      {/* Live Telemetry & Vocab Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono">
            Điểm: <strong className="text-sky-400">{telemetry.score}</strong>
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono">
            Kỷ lục: <strong className="text-amber-300">{telemetry.bestScore}</strong>
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono">
            {gameId === 'blob_knight'
              ? 'Depth'
              : gameId === 'word_sokoban'
              ? 'Room'
              : gameId === 'memory_safari'
              ? 'Stage'
              : 'Wave'}:{' '}
            <strong className="text-purple-300">{telemetry.stageOrDepth}</strong>
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono">
            {gameId === 'blob_knight'
              ? 'Kills'
              : gameId === 'word_sokoban'
              ? 'Crates'
              : gameId === 'memory_safari'
              ? 'Pairs'
              : 'WPM'}:{' '}
            <strong className="text-emerald-300">{telemetry.wpmOrKills || telemetry.wordsCompleted}</strong>
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono">
            Chính xác: <strong>{telemetry.accuracy}%</strong>
          </span>
        </div>

        <div className="flex items-center gap-2">
          {lastWord && (
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border ${
                lastWord.correct === false
                  ? 'bg-amber-500/10 border-amber-500/30 text-amber-200'
                  : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
              }`}
            >
              <Award className="w-3.5 h-3.5" />
              <strong>{lastWord.word}</strong>
              {lastWord.ipa && <span className="font-mono opacity-80">{lastWord.ipa}</span>}
              {lastWord.vi && <span>— {lastWord.vi}</span>}
            </span>
          )}
          {saveBadge && (
            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {saveBadge}
            </span>
          )}
          {!ready && (
            <span className="text-[11px] text-slate-400">Đang khởi tạo sandbox...</span>
          )}
        </div>
      </div>

      {/* Sandboxed Iframe + Optional English Inside Gameplay Companion */}
      <div className={isRealNativeGame && gameHubState ? 'grid grid-cols-1 xl:grid-cols-12 gap-3' : ''}>
        <div className={`relative w-full overflow-hidden rounded-xl border border-slate-800 bg-black ${isRealNativeGame && gameHubState ? 'xl:col-span-8' : ''}`}>
          <iframe
            key={`${gameId}-${iframeKey}`}
            ref={iframeRef}
            src={spec.iframeSrc}
            title={spec.title}
            sandbox={spec.sameOriginAssets ? 'allow-scripts allow-same-origin' : 'allow-scripts'}
            allow="fullscreen"
            className="w-full block border-0"
            style={{ height: isFullscreen ? 'calc(100vh - 140px)' : 'min(72vh, 620px)', minHeight: '440px' }}
          />
        </div>

        {isRealNativeGame && gameHubState && (
          <aside className="xl:col-span-4 rounded-xl border border-slate-800 bg-slate-900/90 p-3.5 space-y-3 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                    English Inside Gameplay · {cefr === 'ALL' ? 'A1–C2' : cefr}
                  </div>
                  <div className="text-xs text-slate-300 font-mono">
                    XP: <strong className="text-amber-300">{gameHubState.xp}</strong> · Relics: {gameHubState.completed_quests.length}/{gameHubState.quests.length}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setShowQuestVi((v) => !v)}
                  className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-[11px] font-semibold text-sky-300"
                >
                  {showQuestVi ? 'Ẩn dịch VI' : 'Dịch VI'}
                </button>
              </div>

              <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
                {gameHubState.quests.map((q) => {
                  const done = gameHubState.completed_quests.includes(q.id);
                  return (
                    <div
                      key={q.id}
                      className={`p-2.5 rounded-xl border space-y-2 ${
                        done ? 'border-emerald-500/40 bg-emerald-950/25' : 'border-slate-800 bg-slate-950/80'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-extrabold text-white">{q.title_en}</span>
                        <span className="px-1.5 py-0.5 rounded bg-indigo-500/20 text-[10px] font-mono text-indigo-300">
                          {q.cefr} · +{q.reward_xp} XP
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-300 leading-relaxed">{q.objective_en}</p>
                      {showQuestVi && (
                        <p className="text-[11px] text-sky-300/90 italic">{q.objective_vi}</p>
                      )}
                      <div className="flex flex-wrap gap-1.5">
                        {q.vocab.map((v) => {
                          const saved = gameHubState.srs_words.includes(v.word);
                          return (
                            <button
                              key={v.word}
                              type="button"
                              onClick={() => {
                                if (!muted) {
                                  void zopaAudio.playWord(v.word, accent, 0.95);
                                }
                                if (!saved) {
                                  void recordGameHubEvent({ event_type: 'vocab_srs', vocab_word: v.word, xp_delta: 5 });
                                }
                              }}
                              className={`px-2 py-1 rounded-lg text-[10px] border transition text-left ${
                                saved
                                  ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-200'
                                  : 'bg-slate-800/90 border-slate-700 text-slate-200 hover:border-sky-400'
                              }`}
                              title="Nghe phát âm & lưu thẻ SRS"
                            >
                              <strong>{v.word}</strong> <span className="font-mono text-slate-400">{v.ipa}</span>
                              {showQuestVi && <span className="text-sky-300"> · {v.vi}</span>}
                            </button>
                          );
                        })}
                      </div>
                      <button
                        type="button"
                        disabled={done}
                        onClick={() => void recordGameHubEvent({ event_type: 'quest_complete', quest_id: q.id, xp_delta: q.reward_xp })}
                        className={`w-full py-1.5 rounded-lg text-[11px] font-bold transition ${
                          done
                            ? 'bg-emerald-600/25 text-emerald-300 cursor-default'
                            : 'bg-indigo-600 hover:bg-indigo-500 text-white'
                        }`}
                      >
                        {done ? '✓ Đã hoàn thành nhiệm vụ' : `Hoàn thành mục tiêu (+${q.reward_xp} XP)`}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="pt-2 border-t border-slate-800 flex flex-wrap gap-1.5 items-center justify-between text-[11px] text-slate-400">
              <span>Túi đồ: {gameHubState.inventory.slice(0, 4).join(', ')}</span>
              <button
                type="button"
                onClick={() => postToSandbox({ type: 'ZOPA_HOST_CONTROL', action: 'pressKey', key: 'Enter', code: 'Enter' })}
                className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold"
              >
                Gửi Enter vào Game
              </button>
            </div>
          </aside>
        )}
      </div>

      {/* License & Attribution Modal */}
      {showLicense && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="License and Attribution"
        >
          <div className="w-full max-w-2xl rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-4 text-slate-100 max-h-[88vh] overflow-y-auto shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-extrabold flex items-center gap-2">
                  <Scale className="w-5 h-5 text-indigo-400" />
                  License &amp; Attribution — {spec.title}
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Sandboxed via <code className="text-emerald-300">sandbox=&quot;allow-scripts&quot;</code> (opaque origin, zero cookies/localStorage access)
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowLicense(false)}
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                <div className="text-slate-400 font-semibold">Upstream Repository</div>
                <a
                  href={spec.repoUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sky-400 hover:underline break-all font-mono"
                >
                  {spec.repoUrl}
                </a>
              </div>
              <div className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                <div className="text-slate-400 font-semibold">Audited Commit SHA &amp; License</div>
                <div className="font-mono text-emerald-300 break-all">{spec.commitSha}</div>
                <div className="text-slate-300 font-semibold">{spec.licenseType} License ({spec.licenseYear} {spec.author})</div>
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="text-xs font-bold text-amber-300">Excluded Unverified / Non-Web Assets</div>
              <ul className="list-disc pl-5 text-xs text-slate-300 space-y-1">
                {spec.excludedAssets.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="space-y-1.5">
              <div className="text-xs font-bold text-indigo-300">MIT License Text</div>
              <pre className="p-3 rounded-xl bg-slate-950 border border-slate-800 text-[11px] text-slate-300 whitespace-pre-wrap font-mono leading-relaxed">
                {MIT_LICENSE_TEMPLATE(spec.licenseYear, spec.author)}
              </pre>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setShowLicense(false)}
                className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white"
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SandboxedGameHost;
