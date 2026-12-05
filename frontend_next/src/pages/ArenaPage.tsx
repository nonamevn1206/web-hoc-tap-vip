import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  Crown,
  Loader2,
  LogIn,
  LogOut,
  Plus,
  RefreshCw,
  RotateCcw,
  Swords,
  Timer,
  Trophy,
  User,
  Users,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
  XCircle,
  Zap,
} from 'lucide-react';
import { apiGet, apiPost, getAuthToken } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';
import { playGameSfx } from '../games/WordOdysseyCanvas';

interface ArenaQuestion {
  index?: number;
  total?: number;
  id: string;
  word?: string;
  ipa?: string;
  cefr?: string;
  level?: string;
  prompt?: string;
  question?: string;
  options?: string[];
  choices?: string[];
  answer?: string;
  answer_index?: number;
  explanation_vi?: string;
}

interface RoomPlayer {
  player_id: string;
  display_name: string;
  score: number;
  correct_count: number;
  is_host: boolean;
  connected: boolean;
  answered_current?: boolean;
}

interface RoundReveal {
  index: number;
  word?: string;
  prompt?: string;
  answer: string;
  answer_index: number;
  explanation_vi?: string;
  player_results?: Record<
    string,
    { answer_index: number; correct: boolean; points: number; timed_out?: boolean }
  >;
  scoreboard?: RoomPlayer[];
}

interface ArenaRoomState {
  code: string;
  level: string;
  status: 'waiting' | 'active' | 'finished';
  host_id: string;
  is_host: boolean;
  you_player_id: string;
  player_count: number;
  max_players: number;
  is_live_human: boolean;
  players: RoomPlayer[];
  scoreboard: RoomPlayer[];
  current_index: number;
  total_questions: number;
  round_duration_sec: number;
  timer_remaining: number;
  current_question: ArenaQuestion | null;
  last_reveal: RoundReveal | null;
  winner: RoomPlayer | null;
}

interface OpenRoomSummary {
  code: string;
  level: string;
  host_name: string;
  player_count: number;
  max_players: number;
  total_questions: number;
  status: string;
  is_live_human: boolean;
  created_at: string;
}

const LEVELS = ['ALL', 'A1', 'A2', 'B1', 'B2', 'C1', 'IELTS', 'TOEIC'];
const ACTIVE_ROOM_KEY = 'zopa_arena_active_room';

function getPreferredAccent(): PreferredAccent {
  try {
    return localStorage.getItem('zopa_next_accent') === 'US' ? 'US' : 'UK';
  } catch {
    return 'UK';
  }
}

function buildArenaWsUrl(code: string, displayName: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host =
    window.location.port === '8090'
      ? `${window.location.hostname}:8089`
      : window.location.host;
  const params = new URLSearchParams();
  const tok = getAuthToken();
  if (tok) params.set('token', tok);
  if (displayName.trim()) params.set('name', displayName.trim());
  const qs = params.toString();
  return `${proto}//${host}/ws/arena/${encodeURIComponent(code)}${qs ? `?${qs}` : ''}`;
}

export const ArenaPage: React.FC = () => {
  const audioCtxRef = useRef<AudioContext | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const lastRevealIdxRef = useRef<number>(-1);

  const [tab, setTab] = useState<'multiplayer' | 'bot'>('multiplayer');
  const [sfxEnabled, setSfxEnabled] = useState(true);
  const accent = getPreferredAccent();

  /* ---- Tab 1: Real 2-Player Multiplayer State ---- */
  const [mpLevel, setMpLevel] = useState('ALL');
  const [displayName, setDisplayName] = useState('');
  const [joinCodeInput, setJoinCodeInput] = useState('');
  const [openRooms, setOpenRooms] = useState<OpenRoomSummary[]>([]);
  const [loadingRooms, setLoadingRooms] = useState(false);
  const [mpError, setMpError] = useState('');
  const [mpBusy, setMpBusy] = useState(false);
  const [copiedCode, setCopiedCode] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [reconnectCode, setReconnectCode] = useState('');
  const [matchmakingActive, setMatchmakingActive] = useState(false);

  const [room, setRoom] = useState<ArenaRoomState | null>(null);
  const [mpTimer, setMpTimer] = useState<number>(15);
  const [lockedForIdx, setLockedForIdx] = useState<number | null>(null);
  const [selectedOptIdx, setSelectedOptIdx] = useState<number | null>(null);
  const [lastReveal, setLastReveal] = useState<RoundReveal | null>(null);

  /* ---- Tab 2: AI Practice Bot State ---- */
  const [botLevel, setBotLevel] = useState('ALL');
  const [botQuestions, setBotQuestions] = useState<ArenaQuestion[]>([]);
  const [botLoading, setBotLoading] = useState(false);
  const [botStarted, setBotStarted] = useState(false);
  const [botFinished, setBotFinished] = useState(false);
  const [botRoundIdx, setBotRoundIdx] = useState(0);
  const [botTimer, setBotTimer] = useState(15);
  const [myScore, setMyScore] = useState(0);
  const [botScore, setBotScore] = useState(0);
  const [botFeedback, setBotFeedback] = useState<{ ok: boolean; answer: string } | null>(null);

  const closeWs = useCallback(() => {
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    }
    setWsConnected(false);
  }, []);

  useEffect(() => {
    zopaBus.setModuleContext('arena');
    return () => {
      closeWs();
      zopaAudio.stopAll();
    };
  }, [closeWs]);

  const fetchOpenRooms = useCallback(async () => {
    setLoadingRooms(true);
    try {
      const res = await apiGet<{ ok?: boolean; rooms?: OpenRoomSummary[] }>('/api/arena/rooms');
      setOpenRooms(Array.isArray(res?.rooms) ? res.rooms : []);
    } catch {
      setOpenRooms([]);
    } finally {
      setLoadingRooms(false);
    }
  }, []);

  useEffect(() => {
    if (tab === 'multiplayer' && !room) {
      void fetchOpenRooms();
    }
  }, [fetchOpenRooms, room, tab]);

  const applyRoomSnapshot = useCallback((incoming: Partial<ArenaRoomState>) => {
    setRoom((prev) => {
      const merged: ArenaRoomState = {
        code: incoming.code || prev?.code || '',
        level: incoming.level || prev?.level || 'ALL',
        status: incoming.status || prev?.status || 'waiting',
        host_id: incoming.host_id || prev?.host_id || '',
        you_player_id: incoming.you_player_id || prev?.you_player_id || '',
        is_host:
          typeof incoming.is_host === 'boolean'
            ? incoming.is_host
            : Boolean(
                (incoming.you_player_id || prev?.you_player_id) &&
                  (incoming.host_id || prev?.host_id) &&
                  (incoming.you_player_id || prev?.you_player_id) ===
                    (incoming.host_id || prev?.host_id)
              ),
        player_count:
          typeof incoming.player_count === 'number'
            ? incoming.player_count
            : (incoming.players || prev?.players || []).length,
        max_players: incoming.max_players || prev?.max_players || 2,
        is_live_human: true,
        players: incoming.players || prev?.players || [],
        scoreboard: incoming.scoreboard || incoming.players || prev?.scoreboard || [],
        current_index:
          typeof incoming.current_index === 'number'
            ? incoming.current_index
            : prev?.current_index ?? 0,
        total_questions: incoming.total_questions || prev?.total_questions || 10,
        round_duration_sec: incoming.round_duration_sec || prev?.round_duration_sec || 15,
        timer_remaining:
          typeof incoming.timer_remaining === 'number'
            ? incoming.timer_remaining
            : prev?.timer_remaining ?? 15,
        current_question:
          incoming.current_question !== undefined
            ? incoming.current_question
            : prev?.current_question ?? null,
        last_reveal:
          incoming.last_reveal !== undefined ? incoming.last_reveal : prev?.last_reveal ?? null,
        winner: incoming.winner !== undefined ? incoming.winner : prev?.winner ?? null,
      };
      return merged;
    });

    if (typeof incoming.timer_remaining === 'number') {
      setMpTimer(Math.ceil(incoming.timer_remaining));
    }
    if (incoming.last_reveal && incoming.last_reveal.index !== lastRevealIdxRef.current) {
      lastRevealIdxRef.current = incoming.last_reveal.index;
      setLastReveal(incoming.last_reveal);
    }
  }, []);

  const connectRoomWs = useCallback(
    (code: string) => {
      closeWs();
      try {
        const ws = new WebSocket(buildArenaWsUrl(code, displayName));
        wsRef.current = ws;

        ws.onopen = () => {
          setWsConnected(true);
        };
        ws.onclose = () => {
          setWsConnected(false);
        };
        ws.onerror = () => {
          setWsConnected(false);
        };
        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data);
            if (!msg || typeof msg !== 'object') return;
            if (msg.type === 'room_state') {
              applyRoomSnapshot(msg);
            } else if (msg.type === 'player_joined') {
              applyRoomSnapshot({
                players: msg.players,
                scoreboard: msg.players,
                player_count: msg.player_count,
              });
            } else if (msg.type === 'match_started') {
              setLastReveal(null);
              lastRevealIdxRef.current = -1;
              setLockedForIdx(null);
              setSelectedOptIdx(null);
              applyRoomSnapshot({
                status: 'active',
                total_questions: msg.total_questions,
                scoreboard: msg.scoreboard,
                players: msg.scoreboard,
                timer_remaining: msg.seconds || 15,
              });
            } else if (msg.type === 'question') {
              setLockedForIdx(null);
              setSelectedOptIdx(null);
              setMpTimer(Number(msg.seconds || 15));
              applyRoomSnapshot({
                status: 'active',
                current_index: msg.index,
                total_questions: msg.total,
                current_question: msg.question,
                scoreboard: msg.scoreboard,
                players: msg.scoreboard,
                timer_remaining: msg.seconds || 15,
              });
            } else if (msg.type === 'answer_locked') {
              setRoom((prev) =>
                prev
                  ? {
                      ...prev,
                      players: prev.players.map((p) =>
                        p.player_id === msg.player_id ? { ...p, answered_current: true } : p
                      ),
                    }
                  : prev
              );
            } else if (msg.type === 'reveal') {
              lastRevealIdxRef.current = msg.index;
              setLastReveal(msg as RoundReveal);
              const myPid = room?.you_player_id;
              if (myPid && msg.player_results?.[myPid]) {
                const ok = Boolean(msg.player_results[myPid].correct);
                playGameSfx(sfxEnabled, ok ? 'combo' : 'miss', audioCtxRef);
                zopaBus.emitEvent(ok ? 'answer_correct' : 'answer_incorrect', {
                  gameId: 'arena',
                  roundIndex: msg.index,
                });
              }
              applyRoomSnapshot({
                scoreboard: msg.scoreboard,
                players: msg.scoreboard,
                last_reveal: msg as RoundReveal,
              });
            } else if (msg.type === 'match_end') {
              playGameSfx(sfxEnabled, 'victory', audioCtxRef);
              zopaBus.emitEvent('game_win', { gameId: 'arena', code });
              applyRoomSnapshot({
                status: 'finished',
                scoreboard: msg.scoreboard,
                players: msg.scoreboard,
                winner: msg.winner || null,
                current_question: null,
              });
            } else if (msg.type === 'error' && msg.detail) {
              setMpError(String(msg.detail));
            }
          } catch {
            // ignore malformed ws message
          }
        };
      } catch {
        setWsConnected(false);
      }
    },
    [applyRoomSnapshot, closeWs, displayName, room?.you_player_id, sfxEnabled]
  );

  // Resilient HTTP Rejoin & Sync Polling (ensures state stays live even if WS is blocked by dev proxy)
  useEffect(() => {
    if (!room?.code) return;
    const code = room.code;
    const poll = window.setInterval(async () => {
      try {
        const res = await apiGet<{ ok?: boolean; room?: ArenaRoomState }>(
          `/api/arena/rooms/${encodeURIComponent(code)}`
        );
        if (res?.room) {
          applyRoomSnapshot(res.room);
          if (
            res.room.status === 'active' &&
            lockedForIdx !== null &&
            res.room.current_index !== lockedForIdx
          ) {
            setLockedForIdx(null);
            setSelectedOptIdx(null);
          }
        }
      } catch {
        // room expired or network transient
      }
    }, wsConnected ? 3500 : 1200);
    return () => window.clearInterval(poll);
  }, [applyRoomSnapshot, lockedForIdx, room?.code, wsConnected]);

  // Countdown visual tick synced to server timer_remaining
  useEffect(() => {
    if (!room || room.status !== 'active') return;
    const id = window.setInterval(() => {
      setMpTimer((t) => (t > 0 ? t - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [room]);

  // Auto-rejoin saved room on mount/refresh & keep reconnect banner ready
  useEffect(() => {
    let savedCode = '';
    try {
      savedCode = sessionStorage.getItem(ACTIVE_ROOM_KEY) || '';
    } catch {
      savedCode = '';
    }
    if (!savedCode) return;
    setReconnectCode(savedCode);
    void apiGet<{ ok?: boolean; room?: ArenaRoomState }>(
      `/api/arena/rooms/${encodeURIComponent(savedCode)}`
    )
      .then((res) => {
        if (res?.room && res.room.status !== 'finished') {
          setRoom(res.room);
          setReconnectCode('');
          setMpTimer(Math.ceil(res.room.timer_remaining || 15));
          connectRoomWs(res.room.code);
        } else {
          setReconnectCode('');
          sessionStorage.removeItem(ACTIVE_ROOM_KEY);
        }
      })
      .catch(() => {
        // Keep reconnect banner visible if transient fetch failed
      });
  }, [connectRoomWs]);

  const handleQuickMatchmaking = async () => {
    setMpError('');
    setMpBusy(true);
    setMatchmakingActive(true);
    try {
      const listRes = await apiGet<{ ok?: boolean; rooms?: OpenRoomSummary[] }>('/api/arena/rooms');
      const waiting = (Array.isArray(listRes?.rooms) ? listRes.rooms : []).filter(
        (r) => r.status === 'waiting' && r.player_count < r.max_players
      );
      const preferred =
        waiting.find((r) => mpLevel === 'ALL' || r.level === mpLevel) || waiting[0];
      if (preferred) {
        const joinRes = await apiPost<{ ok?: boolean; room: ArenaRoomState }>(
          `/api/arena/rooms/${encodeURIComponent(preferred.code)}/join`,
          { display_name: displayName.trim() }
        );
        if (joinRes?.room) {
          setRoom(joinRes.room);
          setLastReveal(joinRes.room.last_reveal || null);
          setMpTimer(Math.ceil(joinRes.room.timer_remaining || 15));
          setMatchmakingActive(false);
          try {
            sessionStorage.setItem(ACTIVE_ROOM_KEY, joinRes.room.code);
          } catch {
            // ignore
          }
          connectRoomWs(joinRes.room.code);
          return;
        }
      }
      const createRes = await apiPost<{ ok?: boolean; room: ArenaRoomState }>(
        '/api/arena/rooms',
        { level: mpLevel, display_name: displayName.trim(), question_count: 10 }
      );
      if (createRes?.room) {
        setRoom(createRes.room);
        setLastReveal(null);
        lastRevealIdxRef.current = -1;
        setLockedForIdx(null);
        setSelectedOptIdx(null);
        try {
          sessionStorage.setItem(ACTIVE_ROOM_KEY, createRes.room.code);
        } catch {
          // ignore
        }
        connectRoomWs(createRes.room.code);
      }
    } catch (err) {
      setMatchmakingActive(false);
      setMpError(err instanceof Error ? err.message : 'Không thể ghép trận nhanh lúc này.');
    } finally {
      setMpBusy(false);
    }
  };

  const handleCreateRoom = async () => {
    setMpError('');
    setMpBusy(true);
    try {
      const res = await apiPost<{ ok?: boolean; code: string; room: ArenaRoomState }>(
        '/api/arena/rooms',
        { level: mpLevel, display_name: displayName.trim(), question_count: 10 }
      );
      if (res?.room) {
        setRoom(res.room);
        setLastReveal(null);
        lastRevealIdxRef.current = -1;
        setLockedForIdx(null);
        setSelectedOptIdx(null);
        try {
          sessionStorage.setItem(ACTIVE_ROOM_KEY, res.room.code);
        } catch {
          // ignore
        }
        connectRoomWs(res.room.code);
      }
    } catch (err) {
      setMpError(err instanceof Error ? err.message : 'Không thể tạo phòng.');
    } finally {
      setMpBusy(false);
    }
  };

  const handleJoinRoom = async (targetCode: string) => {
    const clean = targetCode.trim().toUpperCase();
    if (!clean) {
      setMpError('Vui lòng nhập mã phòng 6 ký tự.');
      return;
    }
    setMpError('');
    setMpBusy(true);
    try {
      const res = await apiPost<{ ok?: boolean; code: string; room: ArenaRoomState }>(
        `/api/arena/rooms/${encodeURIComponent(clean)}/join`,
        { display_name: displayName.trim() }
      );
      if (res?.room) {
        setRoom(res.room);
        setLastReveal(res.room.last_reveal || null);
        setMpTimer(Math.ceil(res.room.timer_remaining || 15));
        try {
          sessionStorage.setItem(ACTIVE_ROOM_KEY, res.room.code);
        } catch {
          // ignore
        }
        connectRoomWs(res.room.code);
      }
    } catch (err) {
      setMpError(err instanceof Error ? err.message : 'Không thể tham gia phòng.');
    } finally {
      setMpBusy(false);
    }
  };

  const handleRejoinByCode = async (targetCode: string) => {
    const clean = targetCode.trim().toUpperCase();
    if (!clean) return;
    setMpError('');
    setMpBusy(true);
    try {
      const res = await apiGet<{ ok?: boolean; room: ArenaRoomState }>(
        `/api/arena/rooms/${encodeURIComponent(clean)}`
      );
      if (res?.room) {
        setRoom(res.room);
        setLastReveal(res.room.last_reveal || null);
        setMpTimer(Math.ceil(res.room.timer_remaining || 15));
        try {
          sessionStorage.setItem(ACTIVE_ROOM_KEY, res.room.code);
        } catch {
          // ignore
        }
        connectRoomWs(res.room.code);
      }
    } catch (err) {
      setMpError(err instanceof Error ? err.message : 'Không tìm thấy phòng để kết nối lại.');
    } finally {
      setMpBusy(false);
    }
  };

  const handleStartMatch = async () => {
    if (!room) return;
    setMpError('');
    setMpBusy(true);
    try {
      const res = await apiPost<{ ok?: boolean; room: ArenaRoomState }>(
        `/api/arena/rooms/${encodeURIComponent(room.code)}/start`,
        { allow_solo: false }
      );
      if (res?.room) {
        applyRoomSnapshot(res.room);
      }
    } catch (err) {
      setMpError(err instanceof Error ? err.message : 'Chưa thể bắt đầu trận đấu.');
    } finally {
      setMpBusy(false);
    }
  };

  const handleSubmitMpAnswer = async (ansIndex: number) => {
    if (!room || room.status !== 'active' || !room.current_question) return;
    const qIdx = room.current_index;
    if (lockedForIdx === qIdx) return;

    setLockedForIdx(qIdx);
    setSelectedOptIdx(ansIndex);
    setMpError('');
    try {
      const res = await apiPost<{
        ok?: boolean;
        round_completed?: boolean;
        reveal?: RoundReveal | null;
        room?: ArenaRoomState;
      }>(`/api/arena/rooms/${encodeURIComponent(room.code)}/answer`, {
        question_index: qIdx,
        answer_index: ansIndex,
      });
      if (res?.reveal) {
        lastRevealIdxRef.current = res.reveal.index;
        setLastReveal(res.reveal);
        const mine = res.reveal.player_results?.[room.you_player_id];
        if (mine) {
          playGameSfx(sfxEnabled, mine.correct ? 'combo' : 'miss', audioCtxRef);
          zopaBus.emitEvent(mine.correct ? 'answer_correct' : 'answer_incorrect', {
            gameId: 'arena',
            roundIndex: res.reveal.index,
          });
        }
      }
      if (res?.room) {
        applyRoomSnapshot(res.room);
        if (res.round_completed && res.room.status === 'active') {
          setLockedForIdx(null);
          setSelectedOptIdx(null);
        }
        if (res.room.status === 'finished') {
          playGameSfx(sfxEnabled, 'victory', audioCtxRef);
          zopaBus.emitEvent('game_win', { gameId: 'arena', code: res.room.code });
        }
      }
    } catch (err) {
      setMpError(err instanceof Error ? err.message : 'Không gửi được đáp án.');
    }
  };

  const handleLeaveRoom = () => {
    closeWs();
    setRoom(null);
    setMatchmakingActive(false);
    setReconnectCode('');
    setLastReveal(null);
    setLockedForIdx(null);
    setSelectedOptIdx(null);
    setMpError('');
    try {
      sessionStorage.removeItem(ACTIVE_ROOM_KEY);
    } catch {
      // ignore
    }
    void fetchOpenRooms();
  };

  const handleCopyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(true);
      window.setTimeout(() => setCopiedCode(false), 1800);
    } catch {
      // fallback ignored
    }
  };

  /* ---- Tab 2: AI Bot Logic ---- */
  const startBotBattle = useCallback(async () => {
    setBotLoading(true);
    setBotFinished(false);
    setBotFeedback(null);
    try {
      const qs = new URLSearchParams({ count: '10' });
      if (botLevel !== 'ALL') qs.set('level', botLevel);
      const res = await apiGet<{ questions?: ArenaQuestion[] }>(`/api/vocab/arena?${qs.toString()}`);
      const list = Array.isArray(res?.questions) ? res.questions : [];
      setBotQuestions(list);
      setBotRoundIdx(0);
      setBotTimer(15);
      setMyScore(0);
      setBotScore(0);
      setBotStarted(list.length > 0);
    } catch {
      setBotQuestions([]);
      setBotStarted(false);
    } finally {
      setBotLoading(false);
    }
  }, [botLevel]);

  const currentBotQ = botQuestions[botRoundIdx];

  const advanceBotRound = useCallback(
    (chosenOpt: string | null) => {
      if (!currentBotQ || botFeedback) return;
      const opts = currentBotQ.options || currentBotQ.choices || [];
      const correctAns =
        currentBotQ.answer ??
        (typeof currentBotQ.answer_index === 'number' ? opts[currentBotQ.answer_index] : '');

      const isOk = chosenOpt !== null && String(chosenOpt) === String(correctAns);
      if (isOk) {
        setMyScore((s) => s + 15 + Math.max(0, botTimer));
        playGameSfx(sfxEnabled, 'combo', audioCtxRef);
        zopaBus.emitEvent('answer_correct', { gameId: 'arena_bot', roundIndex: botRoundIdx });
      } else {
        playGameSfx(sfxEnabled, 'miss', audioCtxRef);
        zopaBus.emitEvent('answer_incorrect', { gameId: 'arena_bot', roundIndex: botRoundIdx });
      }

      const botAcc = botLevel === 'C1' || botLevel === 'IELTS' ? 0.72 : 0.62;
      if (Math.random() < botAcc) {
        setBotScore((s) => s + 14 + Math.floor(Math.random() * 8));
      }

      setBotFeedback({ ok: isOk, answer: String(correctAns) });

      window.setTimeout(() => {
        setBotFeedback(null);
        if (botRoundIdx + 1 >= botQuestions.length) {
          setBotFinished(true);
          setBotStarted(false);
          playGameSfx(sfxEnabled, 'victory', audioCtxRef);
          zopaBus.emitEvent('game_win', { gameId: 'arena_bot', score: myScore });
        } else {
          setBotRoundIdx((i) => i + 1);
          setBotTimer(15);
        }
      }, 650);
    },
    [botFeedback, botLevel, botQuestions.length, botRoundIdx, botTimer, currentBotQ, myScore, sfxEnabled]
  );

  useEffect(() => {
    if (tab !== 'bot' || !botStarted || botFinished || botFeedback) return;
    const id = window.setInterval(() => {
      setBotTimer((t) => {
        if (t <= 1) {
          window.clearInterval(id);
          advanceBotRound(null);
          return 0;
        }
        return t - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [advanceBotRound, botFeedback, botFinished, botStarted, tab]);

  const botTotalScore = Math.max(1, myScore + botScore);
  const botMyPct =
    myScore + botScore === 0
      ? 50
      : Math.min(90, Math.max(10, Math.round((myScore / botTotalScore) * 100)));

  const mpPlayers = room?.scoreboard?.length ? room.scoreboard : room?.players || [];
  const p1 = mpPlayers.find((p) => p.player_id === room?.you_player_id) || mpPlayers[0];
  const p2 = mpPlayers.find((p) => p.player_id !== p1?.player_id) || mpPlayers[1];
  const mpSum = Math.max(1, (p1?.score || 0) + (p2?.score || 0));
  const mpP1Pct =
    (p1?.score || 0) + (p2?.score || 0) === 0
      ? 50
      : Math.min(90, Math.max(10, Math.round(((p1?.score || 0) / mpSum) * 100)));

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <section className="aurora-glass rounded-2xl overflow-hidden">
        <div className="grid grid-cols-1 lg:grid-cols-12 items-center">
          <div className="lg:col-span-7 p-6 space-y-3">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-rose-500/15 text-rose-600 dark:text-rose-300 text-xs font-bold">
              <Swords className="w-3.5 h-3.5" />
              Đấu Trường Từ Vựng 1v1
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Đấu Trường 2 Người Chơi &amp; Luyện Tập AI Bot
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Ghép trận nhanh hoặc tạo phòng mã 6 ký tự để thách đấu bạn bè theo thời gian thực, hoặc chọn chế độ luyện tập riêng với{' '}
              <strong className="inline-flex items-center gap-1">
                <Bot className="w-3.5 h-3.5 inline" /> AI Practice Bot (Mô phỏng)
              </strong>.
            </p>
          </div>
          <div className="lg:col-span-5 h-44 lg:h-48 overflow-hidden">
            <img
              src="/assets/v53-art/game_arena.jpg"
              alt="Vocabulary Arena 1v1"
              className="w-full h-full object-cover"
            />
          </div>
        </div>
      </section>

      {/* Mode Switcher Tabs + SFX */}
      <section className="aurora-glass rounded-2xl p-3 sm:p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTab('multiplayer')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              tab === 'multiplayer'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-white/80 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Users className="w-4 h-4" />
            Đấu trường 2 người chơi (Real-Time)
          </button>
          <button
            type="button"
            onClick={() => setTab('bot')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              tab === 'bot'
                ? 'bg-rose-600 text-white shadow-sm'
                : 'bg-white/80 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Bot className="w-4 h-4" />
            Luyện tập 1v1 với AI Practice Bot (Mô phỏng)
          </button>
        </div>

        <button
          type="button"
          onClick={() => setSfxEnabled((s) => !s)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/80 dark:bg-slate-800 text-xs font-bold"
        >
          {sfxEnabled ? <Volume2 className="w-3.5 h-3.5 text-emerald-500" /> : <VolumeX className="w-3.5 h-3.5 text-slate-400" />}
          {sfxEnabled ? 'SFX: BẬT' : 'SFX: TẮT'}
        </button>
      </section>

      {/* ==================== TAB 1: REAL 2-PLAYER MULTIPLAYER ==================== */}
      {tab === 'multiplayer' && (
        <div className="space-y-5">
          {/* Reconnect Banner */}
          {((!room && reconnectCode) || (room && !wsConnected && room.status !== 'finished')) && (
            <div className="p-3.5 rounded-2xl bg-amber-500/15 border border-amber-500/35 text-amber-800 dark:text-amber-200 text-xs font-bold flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-2">
                <WifiOff className="w-4 h-4" />
                {room
                  ? `Kết nối trực tiếp đang đồng bộ qua HTTP Sync cho phòng ${room.code}.`
                  : `Phát hiện phòng đấu dở ${reconnectCode}. Bạn có muốn kết nối lại?`}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const target = room?.code || reconnectCode;
                    if (target) void handleRejoinByCode(target);
                  }}
                  className="px-3 py-1 rounded-lg bg-amber-600 text-white text-xs font-extrabold"
                >
                  Kết nối lại ngay
                </button>
                {!room && (
                  <button
                    type="button"
                    onClick={() => {
                      setReconnectCode('');
                      try { sessionStorage.removeItem(ACTIVE_ROOM_KEY); } catch {}
                    }}
                    className="px-2.5 py-1 rounded-lg bg-white/70 dark:bg-slate-800 text-xs"
                  >
                    Bỏ qua
                  </button>
                )}
              </div>
            </div>
          )}

          {mpError && (
            <div className="p-3.5 rounded-2xl bg-rose-500/15 border border-rose-500/30 text-rose-700 dark:text-rose-300 text-xs font-bold flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              {mpError}
            </div>
          )}

          {!room ? (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* Create / Quick Match / Join Room Panel */}
              <section className="lg:col-span-6 surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
                <h2 className="text-base font-extrabold flex items-center gap-2">
                  <Plus className="w-4 h-4 text-indigo-500" />
                  Ghép trận nhanh, Tạo phòng hoặc Nhập mã phòng
                </h2>

                <div className="space-y-2">
                  <label className="text-xs font-bold text-slate-500 block">
                    Tên hiển thị của bạn trong phòng
                  </label>
                  <input
                    type="text"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder="VD: Minh Anh (để trống dùng tên tài khoản)"
                    maxLength={40}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-xs"
                  />
                </div>

                <div className="space-y-2">
                  <span className="text-xs font-bold text-slate-500 block">Cấp độ câu hỏi</span>
                  <div className="flex flex-wrap gap-1.5">
                    {LEVELS.map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => setMpLevel(lvl)}
                        className={`px-3 py-1 rounded-full text-xs font-bold transition ${
                          mpLevel === lvl
                            ? 'bg-indigo-600 text-white'
                            : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        {lvl === 'ALL' ? 'Tổng hợp' : lvl}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    disabled={mpBusy}
                    onClick={() => void handleQuickMatchmaking()}
                    className="inline-flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 hover:opacity-95 text-white text-xs font-extrabold shadow-sm transition disabled:opacity-60"
                  >
                    <Zap className="w-3.5 h-3.5" />
                    {mpBusy ? 'Đang ghép trận...' : 'Tìm trận nhanh (Quick Match)'}
                  </button>
                  <button
                    type="button"
                    disabled={mpBusy}
                    onClick={() => void handleCreateRoom()}
                    className="inline-flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-extrabold shadow-sm transition disabled:opacity-60"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    {mpBusy ? 'Đang tạo phòng...' : 'Tạo phòng 2 người (10 câu)'}
                  </button>
                </div>

                <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                  <label className="text-xs font-bold text-slate-500 block">
                    Tham gia hoặc Kết nối lại bằng mã phòng 6 ký tự
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      value={joinCodeInput}
                      onChange={(e) => setJoinCodeInput(e.target.value.toUpperCase())}
                      placeholder="VD: K7M4XP"
                      maxLength={8}
                      className="flex-1 min-w-[140px] rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-xs font-mono uppercase tracking-widest"
                    />
                    <button
                      type="button"
                      disabled={mpBusy}
                      onClick={() => void handleJoinRoom(joinCodeInput)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-extrabold"
                    >
                      <LogIn className="w-3.5 h-3.5" />
                      Vào phòng
                    </button>
                    <button
                      type="button"
                      disabled={mpBusy || !joinCodeInput.trim()}
                      onClick={() => void handleRejoinByCode(joinCodeInput)}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-bold"
                    >
                      Rejoin
                    </button>
                  </div>
                </div>
              </section>

              {/* Open Rooms List */}
              <section className="lg:col-span-6 surface-paper rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-extrabold flex items-center gap-2">
                    <Users className="w-4 h-4 text-emerald-500" />
                    Phòng đang chờ người chơi thật ({openRooms.length})
                  </h2>
                  <button
                    type="button"
                    onClick={() => void fetchOpenRooms()}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-bold"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${loadingRooms ? 'animate-spin' : ''}`} />
                    Làm mới
                  </button>
                </div>

                {openRooms.length === 0 ? (
                  <div className="p-6 rounded-2xl bg-slate-50 dark:bg-slate-800/50 text-center text-xs text-slate-500 space-y-1">
                    <p className="font-bold">Hiện chưa có phòng công khai nào đang chờ.</p>
                    <p>Hãy bấm &ldquo;Tạo phòng 2 người chơi&rdquo; rồi gửi mã 6 ký tự cho bạn bè!</p>
                  </div>
                ) : (
                  <div className="space-y-2.5 max-h-72 overflow-y-auto">
                    {openRooms.map((r) => (
                      <div
                        key={r.code}
                        className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-3"
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono font-extrabold text-sm text-indigo-600 dark:text-indigo-400">
                              {r.code}
                            </span>
                            <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 text-[10px] font-bold">
                              NGƯỜI THẬT {r.player_count}/{r.max_players}
                            </span>
                            <span className="text-[11px] font-mono text-slate-500">{r.level}</span>
                          </div>
                          <div className="text-xs text-slate-500 mt-0.5">
                            Chủ phòng: <strong>{r.host_name}</strong> · {r.total_questions} câu
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => void handleJoinRoom(r.code)}
                          className="px-3.5 py-1.5 rounded-xl bg-indigo-600 text-white text-xs font-bold shrink-0"
                        >
                          Tham gia
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          ) : (
            /* ---- ACTIVE MULTIPLAYER ROOM (LOBBY / LIVE MATCH / PODIUM) ---- */
            <section className="zopa-card p-5 space-y-5">
              {/* Room Header Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="text-xs font-bold text-slate-500">MÃ PHÒNG:</span>
                  <span className="px-3 py-1 rounded-xl bg-indigo-600/15 border border-indigo-500/30 font-mono text-base font-black tracking-widest text-indigo-600 dark:text-indigo-300">
                    {room.code}
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleCopyCode(room.code)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-bold"
                  >
                    {copiedCode ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-emerald-500" />
                        Đã chép
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        Sao chép
                      </>
                    )}
                  </button>
                  <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-[11px] font-mono">
                    {room.level} · {room.players.length}/{room.max_players} người
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold ${
                      wsConnected
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                        : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                    }`}
                  >
                    {wsConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
                    {wsConnected ? 'WS Live' : 'HTTP Sync'}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={handleLeaveRoom}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-rose-500/15 hover:text-rose-500 text-xs font-bold transition"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Rời phòng
                </button>
              </div>

              {/* LOBBY VIEW */}
              {room.status === 'waiting' && (
                <div className="space-y-4">
                  {matchmakingActive && room.players.length < 2 && (
                    <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-700 dark:text-emerald-300 text-xs font-bold flex items-center gap-2">
                      <Loader2 className="w-4 h-4 animate-spin shrink-0" />
                      Hàng đợi Ghép Trận Nhanh đang mở: Phòng {room.code} sẵn sàng đón người chơi thật thứ 2 (không dùng bot giả lập người chơi).
                    </div>
                  )}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {[0, 1].map((slot) => {
                      const pl = room.players[slot];
                      return (
                        <div
                          key={slot}
                          className={`p-4 rounded-2xl border ${
                            pl
                              ? 'bg-slate-50 dark:bg-slate-800/70 border-indigo-500/30'
                              : 'bg-slate-50/40 dark:bg-slate-900/40 border-dashed border-slate-300 dark:border-slate-700'
                          }`}
                        >
                          {pl ? (
                            <div className="flex items-center justify-between gap-2">
                              <div className="flex items-center gap-2.5">
                                <div className="w-9 h-9 rounded-full bg-indigo-600 text-white flex items-center justify-center font-extrabold text-sm">
                                  {pl.display_name.slice(0, 1).toUpperCase()}
                                </div>
                                <div>
                                  <div className="text-sm font-extrabold flex items-center gap-1.5">
                                    {pl.display_name}
                                    {pl.player_id === room.you_player_id && (
                                      <span className="px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-600 dark:text-sky-300 text-[10px]">
                                        BẠN
                                      </span>
                                    )}
                                  </div>
                                  <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
                                    {pl.is_host ? (
                                      <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 font-bold">
                                        <Crown className="w-3 h-3" /> Chủ phòng
                                      </span>
                                    ) : (
                                      <span>Đối thủ</span>
                                    )}
                                    <span>·</span>
                                    <span className={pl.connected ? 'text-emerald-500' : 'text-slate-400'}>
                                      {pl.connected ? '● Trực tuyến' : '○ Đã vào phòng'}
                                    </span>
                                  </div>
                                </div>
                              </div>
                            </div>
                          ) : (
                            <div className="text-center py-2 text-xs text-slate-400">
                              Đang chờ người chơi thứ 2 nhập mã <strong>{room.code}</strong>...
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                    <p className="text-xs text-slate-500">
                      {room.players.length < 2
                        ? 'Chia sẻ mã phòng 6 ký tự cho người chơi thứ 2 để bắt đầu.'
                        : room.is_host
                        ? 'Đã đủ 2/2 người chơi! Chủ phòng có thể bắt đầu ngay.'
                        : 'Đã đủ 2/2 người chơi! Đang chờ chủ phòng bấm Bắt đầu...'}
                    </p>
                    {room.is_host && (
                      <button
                        type="button"
                        disabled={room.players.length < 2 || mpBusy}
                        onClick={() => void handleStartMatch()}
                        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-extrabold shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        <Swords className="w-4 h-4" />
                        Bắt đầu trận đấu ({room.players.length}/2)
                      </button>
                    )}
                  </div>
                </div>
              )}

              {/* LIVE MATCH & PODIUM SCOREBOARD */}
              {(room.status === 'active' || room.status === 'finished') && (
                <div className="space-y-5">
                  <div className="p-4 rounded-2xl bg-gradient-to-r from-indigo-500/10 via-transparent to-rose-500/10 border border-slate-200 dark:border-slate-800 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between text-xs font-bold gap-2">
                      <span className="inline-flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400">
                        <User className="w-3.5 h-3.5" />
                        {p1?.display_name || 'Người chơi 1'} •{' '}
                        <span className="font-mono">{p1?.score || 0} pts</span>
                        {room.status === 'active' && p1?.answered_current && (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-600 text-[10px]">
                            ✓ Đã trả lời
                          </span>
                        )}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full bg-slate-900 text-white font-mono text-[10px]">
                        LIVE 1v1
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-rose-600 dark:text-rose-400">
                        {room.status === 'active' && p2?.answered_current && (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-600 text-[10px]">
                            ✓ Đã trả lời
                          </span>
                        )}
                        <span className="font-mono">{p2?.score || 0} pts</span> •{' '}
                        {p2?.display_name || 'Đối thủ'}
                        <User className="w-3.5 h-3.5" />
                      </span>
                    </div>
                    <div className="h-3.5 w-full rounded-full bg-rose-500/35 overflow-hidden flex">
                      <div
                        className="h-full bg-gradient-to-r from-indigo-600 to-sky-500 transition-all duration-300"
                        style={{ width: `${mpP1Pct}%` }}
                      />
                    </div>
                  </div>

                  {/* Last Round Reveal Banner */}
                  {lastReveal && (
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 text-xs flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-bold text-indigo-600 dark:text-indigo-400">
                          Kết quả câu #{lastReveal.index + 1}:
                        </span>{' '}
                        Đáp án đúng: <strong>{lastReveal.answer}</strong>
                        {lastReveal.explanation_vi && (
                          <span className="text-slate-500 ml-2">— {lastReveal.explanation_vi}</span>
                        )}
                      </div>
                      {room.you_player_id && lastReveal.player_results?.[room.you_player_id] && (
                        <span
                          className={`font-bold ${
                            lastReveal.player_results[room.you_player_id].correct
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-rose-600 dark:text-rose-400'
                          }`}
                        >
                          {lastReveal.player_results[room.you_player_id].correct
                            ? `+${lastReveal.player_results[room.you_player_id].points} pts`
                            : '0 pts'}
                        </span>
                      )}
                    </div>
                  )}

                  {room.status === 'finished' ? (
                    <div className="text-center py-6 space-y-4">
                      <Trophy className="w-12 h-12 mx-auto text-amber-500" />
                      <h2 className="text-2xl font-extrabold">
                        {p1 && p2 && p1.score === p2.score
                          ? '🤝 Hai người chơi hòa điểm!'
                          : `🏆 ${room.winner?.display_name || mpPlayers[0]?.display_name} giành chiến thắng!`}
                      </h2>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl mx-auto">
                        {mpPlayers.map((pl, rank) => (
                          <div
                            key={pl.player_id}
                            className={`p-4 rounded-2xl border ${
                              rank === 0
                                ? 'bg-amber-500/10 border-amber-500/35'
                                : 'bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700'
                            }`}
                          >
                            <div className="text-xs font-mono text-slate-500">HẠNG #{rank + 1}</div>
                            <div className="text-base font-extrabold mt-0.5">{pl.display_name}</div>
                            <div className="text-sm font-mono font-bold text-indigo-600 dark:text-indigo-400 mt-1">
                              {pl.score} điểm · {pl.correct_count}/{room.total_questions} đúng
                            </div>
                          </div>
                        ))}
                      </div>
                      <button
                        type="button"
                        onClick={handleLeaveRoom}
                        className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-xs font-extrabold"
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        Quay lại sảnh đấu trường
                      </button>
                    </div>
                  ) : room.current_question ? (
                    <div className="space-y-4">
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span className="font-bold text-indigo-600 dark:text-indigo-400">
                          Vòng {room.current_index + 1}/{room.total_questions} •{' '}
                          {room.current_question.cefr || room.current_question.level || room.level}
                        </span>
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-300 font-extrabold">
                          <Timer className="w-3.5 h-3.5" />
                          {mpTimer}s
                        </span>
                      </div>

                      <div className="text-center space-y-2 py-2">
                        <div className="text-2xl sm:text-3xl font-extrabold">
                          {room.current_question.prompt || room.current_question.word}
                        </div>
                        {room.current_question.word && (
                          <div className="flex items-center justify-center gap-2">
                            {room.current_question.ipa && (
                              <span className="text-xs font-mono text-slate-500">
                                {room.current_question.ipa}
                              </span>
                            )}
                            <button
                              type="button"
                              onClick={() =>
                                void zopaAudio.playWord(room.current_question?.word || '', accent, 1.0)
                              }
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 text-xs font-bold"
                            >
                              <Volume2 className="w-3.5 h-3.5" />
                              Nghe từ
                            </button>
                          </div>
                        )}
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {(room.current_question.options || []).map((opt, idx) => {
                          const isLocked = lockedForIdx === room.current_index;
                          const isChosen = isLocked && selectedOptIdx === idx;
                          return (
                            <button
                              key={`${opt}_${idx}`}
                              type="button"
                              disabled={isLocked}
                              onClick={() => void handleSubmitMpAnswer(idx)}
                              className={`p-4 rounded-2xl border text-left text-sm font-semibold transition ${
                                isChosen
                                  ? 'bg-indigo-600 text-white border-indigo-500'
                                  : 'bg-slate-50 dark:bg-slate-800/70 border-slate-200 dark:border-slate-700 hover:border-indigo-500'
                              } ${isLocked && !isChosen ? 'opacity-60 cursor-not-allowed' : ''}`}
                            >
                              <span className="font-mono mr-2 opacity-80">
                                {String.fromCharCode(65 + idx)}.
                              </span>
                              {opt}
                            </button>
                          );
                        })}
                      </div>

                      {lockedForIdx === room.current_index && (
                        <div className="p-3 rounded-xl bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 text-xs font-bold flex items-center justify-center gap-2">
                          <Timer className="w-3.5 h-3.5" />
                          Đã khóa đáp án của bạn — đang chờ đối thủ trả lời hoặc hết giờ...
                        </div>
                      )}
                    </div>
                  ) : null}
                </div>
              )}
            </section>
          )}
        </div>
      )}

      {/* ==================== TAB 2: AI PRACTICE BOT (SIMULATED) ==================== */}
      {tab === 'bot' && (
        <div className="space-y-5">
          <section className="zopa-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-bold text-slate-500 mr-1">Chủ đề / Cấp độ:</span>
              {LEVELS.map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  disabled={botStarted}
                  onClick={() => setBotLevel(lvl)}
                  className={`px-3 py-1 rounded-full text-xs font-bold transition ${
                    botLevel === lvl
                      ? 'bg-rose-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                  } ${botStarted ? 'opacity-60 cursor-not-allowed' : ''}`}
                >
                  {lvl === 'ALL' ? 'Tổng hợp' : lvl}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => void startBotBattle()}
              disabled={botLoading}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-extrabold shadow-sm"
            >
              <Bot className="w-3.5 h-3.5" />
              {botLoading
                ? 'Đang tạo trận...'
                : botStarted
                ? 'Tạo trận Bot mới'
                : 'Bắt đầu đấu với AI Practice Bot'}
            </button>
          </section>

          {(botStarted || botFinished) && (
            <section className="zopa-card p-5 space-y-5">
              <div className="p-4 rounded-2xl bg-gradient-to-r from-indigo-500/10 via-transparent to-rose-500/10 border border-slate-200 dark:border-slate-800 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between text-xs font-bold gap-2">
                  <span className="inline-flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400">
                    <User className="w-3.5 h-3.5" />
                    Bạn • <span className="font-mono">{myScore} pts</span>
                  </span>
                  <span className="px-2.5 py-0.5 rounded-full bg-slate-900 text-white font-mono text-[10px]">
                    BOT PRACTICE
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-rose-600 dark:text-rose-400">
                    <span className="font-mono">{botScore} pts</span> • AI Practice Bot (Mô phỏng)
                    <Bot className="w-3.5 h-3.5" />
                  </span>
                </div>
                <div className="h-3.5 w-full rounded-full bg-rose-500/35 overflow-hidden flex">
                  <div
                    className="h-full bg-gradient-to-r from-indigo-600 to-sky-500 transition-all duration-300"
                    style={{ width: `${botMyPct}%` }}
                  />
                </div>
              </div>

              {botFinished ? (
                <div className="text-center py-6 space-y-4">
                  <Trophy className="w-12 h-12 mx-auto text-amber-500" />
                  <h2 className="text-2xl font-extrabold">
                    {myScore >= botScore
                      ? 'Bạn đã chiến thắng AI Practice Bot!'
                      : 'AI Practice Bot tạm dẫn trước!'}
                  </h2>
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    Tỉ số chung cuộc: <strong>Bạn {myScore} pts</strong> —{' '}
                    <strong>AI Practice Bot (Mô phỏng) {botScore} pts</strong>
                  </p>
                  <button
                    type="button"
                    onClick={() => void startBotBattle()}
                    className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-rose-600 text-white text-xs font-extrabold"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Đấu trận mới
                  </button>
                </div>
              ) : currentBotQ ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="font-bold text-indigo-600 dark:text-indigo-400">
                      Vòng {botRoundIdx + 1}/{botQuestions.length} •{' '}
                      {currentBotQ.cefr || currentBotQ.level || botLevel}
                    </span>
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-300 font-extrabold">
                      <Timer className="w-3.5 h-3.5" />
                      {botTimer}s
                    </span>
                  </div>

                  <div className="text-center space-y-2 py-2">
                    <div className="text-2xl sm:text-3xl font-extrabold">
                      {currentBotQ.prompt || currentBotQ.word || currentBotQ.question}
                    </div>
                    {currentBotQ.word && (
                      <div className="flex items-center justify-center gap-2">
                        {currentBotQ.ipa && (
                          <span className="text-xs font-mono text-slate-500">{currentBotQ.ipa}</span>
                        )}
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playWord(currentBotQ.word || '', accent, 1.0)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 text-xs font-bold"
                        >
                          <Volume2 className="w-3.5 h-3.5" />
                          Nghe từ
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {(currentBotQ.options || currentBotQ.choices || []).map((opt, idx) => (
                      <button
                        key={`${opt}_${idx}`}
                        type="button"
                        disabled={Boolean(botFeedback)}
                        onClick={() => advanceBotRound(opt)}
                        className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 hover:border-indigo-500 text-left text-sm font-semibold transition"
                      >
                        <span className="font-mono text-indigo-600 dark:text-indigo-400 mr-2">
                          {String.fromCharCode(65 + idx)}.
                        </span>
                        {opt}
                      </button>
                    ))}
                  </div>

                  {botFeedback && (
                    <div
                      className={`p-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 ${
                        botFeedback.ok
                          ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                          : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                      }`}
                    >
                      {botFeedback.ok ? (
                        <CheckCircle2 className="w-4 h-4" />
                      ) : (
                        <XCircle className="w-4 h-4" />
                      )}
                      {botFeedback.ok
                        ? 'Chuẩn xác! +Điểm kéo dây!'
                        : `Đáp án đúng: ${botFeedback.answer}`}
                    </div>
                  )}
                </div>
              ) : null}
            </section>
          )}
        </div>
      )}
    </div>
  );
};

export default ArenaPage;
