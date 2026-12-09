import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Compass, Heart, Maximize2, MessageCircle, Minimize2, Sparkles, X } from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import {
  zopaBus,
  type ZopaAccessoryId,
  type ZopaBackendEventType,
  type ZopaBusEvent,
  type ZopaBusSnapshot,
  type ZopaExpressionState,
  type ZopaRoomThemeId,
} from '../lib/zopaBus';
import { ZopaLivingCharacter } from './ZopaLivingCharacter';
import { sharedZopaController } from '../lib/zopaAnimationController';
import { buildZopaPersonalityLine } from '../lib/zopaPersonality';
import { useLearnerPreferences } from './Layout';

const LazyZolaMascot = React.lazy(() => import('./ZolaMascot'));
const MASCOT_VARIANT_KEY = 'zopa_mascot_variant';

function resolveMascotVariant(): 'zopa' | 'zola' {
  if (typeof window === 'undefined') return 'zola';
  try {
    const searchParams = new URLSearchParams(window.location.search || '');
    const hashRaw = window.location.hash || '';
    const hashQueryIdx = hashRaw.indexOf('?');
    const hashParams =
      hashQueryIdx >= 0 ? new URLSearchParams(hashRaw.slice(hashQueryIdx + 1)) : null;
    const explicit = searchParams.get('mascot') || hashParams?.get('mascot') || '';
    if (explicit === 'zola' || explicit === 'zopa') {
      window.localStorage.setItem(MASCOT_VARIANT_KEY, explicit);
      return explicit;
    }
    return window.localStorage.getItem(MASCOT_VARIANT_KEY) === 'zopa' ? 'zopa' : 'zola';
  } catch {
    return 'zola';
  }
}

const TOP_SAFE = 76;
const BOTTOM_SAFE_MOBILE = 84;
const BOTTOM_SAFE_DESKTOP = 16;
const SIDE_MARGIN = 14;
const VIEWPORT_EDGE_PAD = 12;
const WIDGET_WIDTH = 136;
const WIDGET_HEIGHT = 132;
const PEEK_WIDTH = 92;
const PEEK_HEIGHT = 44;
const POS_STORAGE_KEY = 'zopa_companion_pos_v1';
const DOCKED_STORAGE_KEY = 'zopa_companion_docked_v2';

const BACKEND_EVENT_SET = new Set<string>([
  'answer_correct',
  'answer_incorrect',
  'lesson_complete',
  'pet',
  'bubble_pop',
  'story_read',
  'music_listen',
  'game_win',
  'ai_reply',
]);

interface CompanionStateSummary {
  nickname: string;
  xp: number;
  level: number;
  friendship_pts: number;
  equipped_accessory: ZopaAccessoryId | string;
  room_theme?: ZopaRoomThemeId;
}

interface FloatingBubbleItem {
  id: number;
  offsetX: number;
  offsetY: number;
  size: number;
}

interface FloatingHeartItem {
  id: number;
  offsetX: number;
}

function getBottomSafe(): number {
  if (typeof window === 'undefined') return BOTTOM_SAFE_DESKTOP;
  return window.innerWidth < 1024 ? BOTTOM_SAFE_MOBILE : BOTTOM_SAFE_DESKTOP;
}

function getSafeBounds(wWidth = WIDGET_WIDTH, wHeight = WIDGET_HEIGHT): {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
} {
  if (typeof window === 'undefined') {
    return { minX: SIDE_MARGIN, maxX: 800, minY: TOP_SAFE, maxY: 600 };
  }
  const bottomSafe = getBottomSafe();
  const hardMinX = VIEWPORT_EDGE_PAD;
  const hardMaxX = Math.max(hardMinX, window.innerWidth - wWidth - VIEWPORT_EDGE_PAD);
  const minX = Math.min(hardMaxX, Math.max(hardMinX, SIDE_MARGIN));
  const maxX = Math.max(minX, Math.min(hardMaxX, window.innerWidth - wWidth - SIDE_MARGIN));

  const hardMinY = VIEWPORT_EDGE_PAD;
  const hardMaxY = Math.max(hardMinY, window.innerHeight - wHeight - VIEWPORT_EDGE_PAD);
  const minY = Math.min(hardMaxY, Math.max(hardMinY, TOP_SAFE));
  const maxY = Math.max(minY, Math.min(hardMaxY, window.innerHeight - wHeight - bottomSafe));

  return { minX, maxX, minY, maxY };
}

function clampPosition(
  x: number,
  y: number,
  wWidth = WIDGET_WIDTH,
  wHeight = WIDGET_HEIGHT
): { x: number; y: number } {
  if (typeof window === 'undefined') return { x: 24, y: 120 };
  const { minX, maxX, minY, maxY } = getSafeBounds(wWidth, wHeight);
  return {
    x: Math.round(Math.min(maxX, Math.max(minX, x))),
    y: Math.round(Math.min(maxY, Math.max(minY, y))),
  };
}

function getDefaultPosition(wWidth = WIDGET_WIDTH, wHeight = WIDGET_HEIGHT): { x: number; y: number } {
  if (typeof window === 'undefined') return { x: 24, y: 120 };
  return clampPosition(
    window.innerWidth - wWidth - SIDE_MARGIN,
    window.innerHeight - wHeight - getBottomSafe(),
    wWidth,
    wHeight
  );
}

function loadSavedDocked(): boolean {
  if (typeof window === 'undefined') return true;
  try {
    return window.localStorage.getItem(DOCKED_STORAGE_KEY) !== 'false';
  } catch {
    return true;
  }
}

function loadSavedPosition(docked = false): { x: number; y: number } {
  const w = docked ? PEEK_WIDTH : WIDGET_WIDTH;
  const h = docked ? PEEK_HEIGHT : WIDGET_HEIGHT;
  if (typeof window === 'undefined') return { x: 24, y: 120 };
  if (docked) return getDefaultPosition(w, h);
  try {
    const raw = window.localStorage.getItem(POS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as { x?: number; y?: number };
      if (typeof parsed.x === 'number' && typeof parsed.y === 'number') {
        return clampPosition(parsed.x, parsed.y, w, h);
      }
    }
  } catch {
    // ignore storage errors
  }
  return getDefaultPosition(w, h);
}

function computeClampedPopoverLayout(
  pos: { x: number; y: number },
  widgetW: number,
  widgetH: number,
  viewport: { width: number; height: number },
  desiredW: number,
  minPreferredAboveH: number
): {
  left: number;
  width: number;
  placeAbove: boolean;
  maxHeight: number;
} {
  const vw = Math.max(360, viewport.width);
  const vh = Math.max(320, viewport.height);
  const width = Math.min(desiredW, vw - VIEWPORT_EDGE_PAD * 2);
  const preferRight = pos.x + widgetW / 2 > vw / 2;
  const desiredGlobalX = preferRight ? pos.x + widgetW - width : pos.x;
  const clampedGlobalX = Math.max(
    VIEWPORT_EDGE_PAD,
    Math.min(vw - width - VIEWPORT_EDGE_PAD, desiredGlobalX)
  );
  const left = Math.round(clampedGlobalX - pos.x);

  const spaceAbove = pos.y - VIEWPORT_EDGE_PAD;
  const spaceBelow = vh - (pos.y + widgetH) - VIEWPORT_EDGE_PAD;
  const placeAbove =
    (pos.y > vh * 0.45 && spaceAbove >= minPreferredAboveH) || spaceAbove >= spaceBelow;
  const availSpace = placeAbove ? spaceAbove : spaceBelow;
  const maxHeight = Math.max(96, Math.floor(availSpace - 12));

  return { left, width, placeAbove, maxHeight };
}

function rectsOverlap(
  a: { left: number; top: number; right: number; bottom: number },
  b: { left: number; top: number; right: number; bottom: number }
): boolean {
  return !(a.right < b.left || a.left > b.right || a.bottom < b.top || a.top > b.bottom);
}

function playSoftTone(kind: 'chime' | 'pop' | 'heart', enabled: boolean): void {
  if (!enabled || typeof window === 'undefined') return;
  try {
    const Ctx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    const now = ctx.currentTime;
    if (kind === 'pop') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(920, now + 0.09);
      gain.gain.setValueAtTime(0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.11);
      osc.start(now);
      osc.stop(now + 0.12);
    } else if (kind === 'heart') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(587.33, now);
      osc.frequency.setValueAtTime(783.99, now + 0.08);
      gain.gain.setValueAtTime(0.045, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
      osc.start(now);
      osc.stop(now + 0.23);
    } else {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(659.25, now);
      osc.frequency.setValueAtTime(880, now + 0.07);
      gain.gain.setValueAtTime(0.045, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
      osc.start(now);
      osc.stop(now + 0.21);
    }
    osc.onended = () => {
      ctx.close().catch(() => {});
    };
  } catch {
    // Ignore autoplay / AudioContext restrictions
  }
}

function speakPreschoolEncouragement(enabled: boolean): void {
  if (!enabled || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  if (zopaAudio.getState().playing) return;
  try {
    const lines = [
      'Great job! Keep exploring!',
      'You are doing awesome!',
      'Let us learn together!',
    ];
    const line = lines[Math.floor(Math.random() * lines.length)];
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(line);
    utter.lang = 'en-US';
    utter.rate = 0.88;
    utter.pitch = 1.15;
    utter.volume = 0.65;
    window.speechSynthesis.speak(utter);
  } catch {
    // Ignore speech synthesis errors
  }
}

function getContextSuggestion(route: string): {
  mood: ZopaExpressionState;
  tip: string;
  actionLabel: string;
  targetHash: string;
} {
  if (route.includes('preschool')) {
    return {
      mood: 'playing',
      tip: 'Cùng chạm vào hình ảnh và nghe phát âm chậm thật vui nhé!',
      actionLabel: 'Phòng Zopa',
      targetHash: '#companion',
    };
  }
  if (route.includes('music')) {
    return {
      mood: 'listening',
      tip: 'Bật một bài hát tiếng Anh để Zopa đeo tai nghe nhảy cùng bạn!',
      actionLabel: 'Phòng Zopa',
      targetHash: '#companion',
    };
  }
  if (route.includes('stories') || route.includes('vocab')) {
    return {
      mood: 'reading',
      tip: 'Đọc từng đoạn ngắn và chạm từ mới để lưu vào sổ tay nhé!',
      actionLabel: 'Phòng Zopa',
      targetHash: '#companion',
    };
  }
  if (route.includes('ai_tutor') || route.includes('writing')) {
    return {
      mood: 'encouraging',
      tip: 'Viết từng ý rõ ràng, Zopa và Gia sư AI luôn sẵn sàng góp ý.',
      actionLabel: 'Phòng Zopa',
      targetHash: '#companion',
    };
  }
  if (route.includes('games') || route.includes('arena')) {
    return {
      mood: 'excited',
      tip: 'Chơi mà học! Mỗi ván thắng giúp Zopa thêm điểm thân thiết.',
      actionLabel: 'Phòng Zopa',
      targetHash: '#companion',
    };
  }
  return {
    mood: 'greeting',
    tip: 'Chào bạn! Hôm nay mình cùng ôn một chút tiếng Anh thật nhẹ nhàng nhé.',
    actionLabel: 'Mở phòng Zopa',
    targetHash: '#companion',
  };
}

export const ZopaCompanion: React.FC = () => {
  const { effectiveReducedMotion } = useLearnerPreferences();
  const [mascotVariant, setMascotVariant] = useState<'zopa' | 'zola'>(() =>
    resolveMascotVariant()
  );

  useEffect(() => {
    const syncVariant = () => setMascotVariant(resolveMascotVariant());
    window.addEventListener('hashchange', syncVariant);
    window.addEventListener('popstate', syncVariant);
    return () => {
      window.removeEventListener('hashchange', syncVariant);
      window.removeEventListener('popstate', syncVariant);
    };
  }, []);

  const handleToggleMascotVariant = useCallback(() => {
    setMascotVariant((prev) => {
      const next = prev === 'zola' ? 'zopa' : 'zola';
      try {
        window.localStorage.setItem(MASCOT_VARIANT_KEY, next);
      } catch {
        // ignore
      }
      return next;
    });
  }, []);
  const [busSnap, setBusSnap] = useState<ZopaBusSnapshot>(() => zopaBus.getState());
  const [profile, setProfile] = useState<CompanionStateSummary>({
    nickname: 'ZOLA',
    xp: 0,
    level: 1,
    friendship_pts: 0,
    equipped_accessory: 'none',
    room_theme: 'coral_library',
  });
  const [dockedPeek, setDockedPeek] = useState<boolean>(() => {
    try {
      if (resolveMascotVariant() === 'zola' && !window.localStorage.getItem(DOCKED_STORAGE_KEY)) {
        return false;
      }
    } catch {
      // ignore
    }
    return loadSavedDocked();
  });
  const [viewport, setViewport] = useState<{ width: number; height: number }>(() =>
    typeof window !== 'undefined'
      ? { width: window.innerWidth, height: window.innerHeight }
      : { width: 1280, height: 800 }
  );
  const [pos, setPos] = useState<{ x: number; y: number }>(() =>
    loadSavedPosition(loadSavedDocked())
  );
  const [facing, setFacing] = useState<number>(() => {
    if (typeof window === 'undefined') return -1;
    const initPos = loadSavedPosition(loadSavedDocked());
    return initPos.x > window.innerWidth * 0.5 ? -1 : 1;
  });
  const [swimSpeed, setSwimSpeed] = useState<number>(1);
  const [transientMood, setTransientMood] = useState<ZopaExpressionState | null>(null);
  const [speechText, setSpeechText] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState(false);
  const [animSpec, setAnimSpec] = useState(() => sharedZopaController.getState());
  const [animPhase, setAnimPhase] = useState(() => sharedZopaController.getState().phases[0]);
  const [bubbles, setBubbles] = useState<FloatingBubbleItem[]>([]);
  const [hearts, setHearts] = useState<FloatingHeartItem[]>([]);
  const [isDragging, setIsDragging] = useState(false);

  const activeWidgetW = dockedPeek ? PEEK_WIDTH : WIDGET_WIDTH;
  const activeWidgetH = dockedPeek ? PEEK_HEIGHT : WIDGET_HEIGHT;

  const moodTimerRef = useRef<number | null>(null);
  const speechTimerRef = useRef<number | null>(null);
  const speedDecayTimerRef = useRef<number | null>(null);
  const lastPetPostRef = useRef<number>(0);
  const lastVelRef = useRef<{ x: number; t: number }>({ x: 0, t: 0 });
  const dragStateRef = useRef<{
    active: boolean;
    moved: boolean;
    startX: number;
    startY: number;
    originX: number;
    originY: number;
  }>({
    active: false,
    moved: false,
    startX: 0,
    startY: 0,
    originX: 0,
    originY: 0,
  });

  const refreshProfile = useCallback(() => {
    apiGet<CompanionStateSummary & { settings?: Partial<ZopaBusSnapshot['settings']> }>(
      '/api/companion/state'
    )
      .then((res) => {
        if (!res) return;
        setProfile({
          nickname: res.nickname || 'Zopa',
          xp: Number(res.xp || 0),
          level: Number(res.level || 1),
          friendship_pts: Number(res.friendship_pts || 0),
          equipped_accessory: res.equipped_accessory || 'none',
          room_theme: res.room_theme || 'coral_library',
        });
        if (res.settings) {
          zopaBus.setSettings(res.settings);
        }
      })
      .catch(() => {
        // Offline / unauthenticated fallback keeps local defaults
      });
  }, []);

  useEffect(() => {
    refreshProfile();
    const onExternalUpdate = () => refreshProfile();
    window.addEventListener('zopa:companion-state-updated', onExternalUpdate);
    return () => {
      window.removeEventListener('zopa:companion-state-updated', onExternalUpdate);
      if (moodTimerRef.current) window.clearTimeout(moodTimerRef.current);
      if (speechTimerRef.current) window.clearTimeout(speechTimerRef.current);
      if (speedDecayTimerRef.current) window.clearTimeout(speedDecayTimerRef.current);
    };
  }, [refreshProfile]);

  const showSpeech = useCallback((text: string, durationMs = 3400) => {
    setSpeechText(text);
    if (speechTimerRef.current) window.clearTimeout(speechTimerRef.current);
    speechTimerRef.current = window.setTimeout(() => {
      setSpeechText(null);
    }, durationMs);
  }, []);

  const triggerTransientMood = useCallback((mood: ZopaExpressionState, durationMs = 2400) => {
    setTransientMood(mood);
    if (moodTimerRef.current) window.clearTimeout(moodTimerRef.current);
    moodTimerRef.current = window.setTimeout(() => {
      setTransientMood(null);
    }, durationMs);
  }, []);

  const recordBackendEvent = useCallback(
    (eventType: ZopaBackendEventType, detail?: Record<string, unknown>) => {
      const scoreDelta =
        typeof detail?.score_delta === 'number' ? Math.max(0, Math.min(50, detail.score_delta)) : 0;
      apiPost<CompanionStateSummary>('/api/companion/event', {
        event_type: eventType,
        score_delta: scoreDelta,
        meta: detail || {},
      })
        .then((res) => {
          if (!res) return;
          setProfile({
            nickname: res.nickname || 'Zopa',
            xp: Number(res.xp || 0),
            level: Number(res.level || 1),
            friendship_pts: Number(res.friendship_pts || 0),
            equipped_accessory: res.equipped_accessory || 'none',
            room_theme: res.room_theme || 'coral_library',
          });
        })
        .catch(() => {});
    },
    []
  );

  // Subscribe to zopaBus events
  const lastProcessedEventIdRef = useRef<number>(0);
  useEffect(() => {
    return zopaBus.subscribe((snap, ev?: ZopaBusEvent) => {
      setBusSnap(snap);
      if (snap.strictExam) {
        setPanelOpen(false);
        return;
      }
      if (!ev || ev.id === lastProcessedEventIdRef.current) return;
      lastProcessedEventIdRef.current = ev.id;

      const evType = ev.type;
      if (evType === 'answer_correct') {
        triggerTransientMood('celebrating', 2600);
        showSpeech('Tuyệt vời! Chính xác rồi!');
        playSoftTone('chime', snap.settings.soundEnabled);
      } else if (evType === 'answer_incorrect') {
        triggerTransientMood('encouraging', 2600);
        showSpeech('Không sao đâu, thử lại từng bước nhé!');
      } else if (evType === 'lesson_complete') {
        triggerTransientMood('leveling_up', 3200);
        showSpeech('Hoàn thành xuất sắc! Zopa tự hào về bạn!');
        playSoftTone('chime', snap.settings.soundEnabled);
      } else if (evType === 'story_read') {
        triggerTransientMood('reading', 2800);
        showSpeech('Câu chuyện hay quá, thêm từ vựng mới nhé!');
      } else if (evType === 'music_listen') {
        triggerTransientMood('dancing', 2600);
      } else if (evType === 'game_win') {
        triggerTransientMood('excited', 2800);
        showSpeech('Chiến thắng ngọt ngào!');
        playSoftTone('chime', snap.settings.soundEnabled);
      } else if (evType === 'ai_reply') {
        triggerTransientMood('speaking', 2200);
      }

      if (BACKEND_EVENT_SET.has(evType) && !ev.detail?.skipBackend) {
        recordBackendEvent(evType as ZopaBackendEventType, ev.detail);
      }
    });
  }, [recordBackendEvent, showSpeech, triggerTransientMood]);

  // Keep position clamped >= 12px on all 4 sides and auto-avoid inputs, lyrics, media controls & strict exams
  const ensureSafeSpot = useCallback(() => {
    if (typeof window === 'undefined') return;
    setViewport({ width: window.innerWidth, height: window.innerHeight });

    const wW = dockedPeek ? PEEK_WIDTH : WIDGET_WIDTH;
    const wH = dockedPeek ? PEEK_HEIGHT : WIDGET_HEIGHT;

    setPos((prev) => {
      const base = dockedPeek ? getDefaultPosition(wW, wH) : prev;
      const clamped = clampPosition(base.x, base.y, wW, wH);
      const makeBox = (p: { x: number; y: number }) => ({
        left: p.x,
        top: p.y,
        right: p.x + wW,
        bottom: p.y + wH,
      });

      const blockerRects: Array<{ left: number; top: number; right: number; bottom: number }> = [];
      const active = document.activeElement;
      if (
        active &&
        (active.tagName === 'INPUT' ||
          active.tagName === 'TEXTAREA' ||
          active.tagName === 'SELECT' ||
          (active as HTMLElement).isContentEditable)
      ) {
        const r = active.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
          blockerRects.push({ left: r.left - 10, top: r.top - 10, right: r.right + 10, bottom: r.bottom + 10 });
        }
      }

      document
        .querySelectorAll(
          '[data-exam-panel], .exam-panel, [data-now-playing-bar], [data-lyrics-stage], [data-media-controls], main button, main a[href]'
        )
        .forEach((el) => {
          const r = el.getBoundingClientRect();
          if (
            r.width > 0 &&
            r.height > 0 &&
            r.bottom > 0 &&
            r.top < window.innerHeight &&
            r.right > 0 &&
            r.left < window.innerWidth
          ) {
            blockerRects.push({
              left: r.left - 8,
              top: r.top - 8,
              right: r.right + 8,
              bottom: r.bottom + 8,
            });
          }
        });

      const curBox = makeBox(clamped);
      const hasOverlap = blockerRects.some((br) => rectsOverlap(curBox, br));

      if (hasOverlap) {
        const bottomSafe = getBottomSafe();
        const candidates = [
          clampPosition(window.innerWidth - wW - SIDE_MARGIN, window.innerHeight - wH - bottomSafe, wW, wH),
          clampPosition(SIDE_MARGIN, window.innerHeight - wH - bottomSafe, wW, wH),
          clampPosition(window.innerWidth - wW - SIDE_MARGIN, clamped.y, wW, wH),
          clampPosition(SIDE_MARGIN, clamped.y, wW, wH),
          clampPosition(window.innerWidth - wW - SIDE_MARGIN, TOP_SAFE, wW, wH),
          clampPosition(SIDE_MARGIN, TOP_SAFE, wW, wH),
          clampPosition(window.innerWidth - wW - SIDE_MARGIN, window.innerHeight - wH - bottomSafe - 56, wW, wH),
          clampPosition(SIDE_MARGIN, window.innerHeight - wH - bottomSafe - 56, wW, wH),
        ];

        for (const cand of candidates) {
          const cBox = makeBox(cand);
          if (!blockerRects.some((br) => rectsOverlap(cBox, br))) {
            return cand;
          }
        }
      }

      if (clamped.x !== prev.x && Math.abs(clamped.x - prev.x) > 4) {
        setFacing(clamped.x > prev.x ? 1 : -1);
        setSwimSpeed(1.45);
        if (speedDecayTimerRef.current) window.clearTimeout(speedDecayTimerRef.current);
        speedDecayTimerRef.current = window.setTimeout(() => setSwimSpeed(1), 450);
      }
      return clamped;
    });
  }, [dockedPeek]);

  useEffect(() => {
    ensureSafeSpot();
    window.addEventListener('resize', ensureSafeSpot);
    window.addEventListener('focusin', ensureSafeSpot);
    const driftTickId = window.setInterval(() => {
      if (!dragStateRef.current.active) {
        ensureSafeSpot();
      }
    }, 8000);
    return () => {
      window.removeEventListener('resize', ensureSafeSpot);
      window.removeEventListener('focusin', ensureSafeSpot);
      window.clearInterval(driftTickId);
    };
  }, [ensureSafeSpot, busSnap.moduleContext]);

  // Cancel any in-progress drag immediately if dragging is disabled
  useEffect(() => {
    if (!busSnap.settings.draggingEnabled && dragStateRef.current.active) {
      dragStateRef.current.active = false;
      setIsDragging(false);
    }
  }, [busSnap.settings.draggingEnabled]);

  // Periodic gentle interactive bubbles when bubblesEnabled && intensity !== 'gentle'
  useEffect(() => {
    if (
      busSnap.strictExam ||
      !busSnap.settings.visible ||
      !busSnap.settings.bubblesEnabled ||
      dockedPeek ||
      busSnap.moduleContext === 'companion' ||
      busSnap.settings.intensity === 'gentle'
    ) {
      setBubbles([]);
      return;
    }

    const isPlayful =
      busSnap.settings.intensity === 'lively' || busSnap.settings.intensity === 'playful';
    const intervalMs = isPlayful ? 5200 : 8800;
    const minX = 6;
    const maxX = Math.max(minX, WIDGET_WIDTH - 28);
    const minY = 0;
    const maxY = Math.max(minY, WIDGET_HEIGHT - 32);

    const id = window.setInterval(() => {
      setBubbles((prev) => {
        if (prev.length >= 2) return prev;
        const offsetX = Math.round(minX + Math.random() * (maxX - minX));
        const offsetY = Math.round(minY + Math.random() * (maxY - minY));
        return [
          ...prev,
          {
            id: Date.now() + Math.floor(Math.random() * 1000),
            offsetX: Math.min(maxX, Math.max(minX, offsetX)),
            offsetY: Math.min(maxY, Math.max(minY, offsetY)),
            size: Math.random() > 0.5 ? 22 : 17,
          },
        ];
      });
    }, intervalMs);

    return () => window.clearInterval(id);
  }, [
    busSnap.strictExam,
    busSnap.settings.visible,
    busSnap.settings.bubblesEnabled,
    busSnap.settings.intensity,
    busSnap.moduleContext,
    dockedPeek,
  ]);

  const spawnHearts = useCallback(() => {
    const next: FloatingHeartItem[] = [
      { id: Date.now() + 1, offsetX: -14 },
      { id: Date.now() + 2, offsetX: 18 },
    ];
    setHearts((prev) => [...prev.slice(-4), ...next]);
    window.setTimeout(() => {
      setHearts((prev) => prev.filter((h) => !next.some((n) => n.id === h.id)));
    }, 1100);
  }, []);

  const handleHoverPet = useCallback(() => {
    if (dragStateRef.current.active) return;
    triggerTransientMood('happy', 1900);
    spawnHearts();
    const now = Date.now();
    if (now - lastPetPostRef.current > 4500) {
      lastPetPostRef.current = now;
      playSoftTone('heart', busSnap.settings.soundEnabled);
      recordBackendEvent('pet');
    }
  }, [busSnap.settings.soundEnabled, recordBackendEvent, spawnHearts, triggerTransientMood]);

  const handleTapZopa = useCallback(() => {
    const route = busSnap.moduleContext;
    if (route.includes('preschool')) {
      triggerTransientMood('playing', 2400);
      showSpeech('Yay! Cùng khám phá thế giới tiếng Anh nào!');
      speakPreschoolEncouragement(busSnap.settings.soundEnabled);
    } else {
      const cycle: ZopaExpressionState[] = ['greeting', 'happy', 'curious', 'excited', 'encouraging'];
      const next = cycle[Math.floor(Math.random() * cycle.length)];
      triggerTransientMood(next, 2200);
      const ctx = getContextSuggestion(route);
      showSpeech(ctx.tip, 3600);
      playSoftTone('chime', busSnap.settings.soundEnabled);
    }
    setPanelOpen((prev) => !prev);
  }, [busSnap.moduleContext, busSnap.settings.soundEnabled, showSpeech, triggerTransientMood]);

  const handlePopBubble = useCallback(
    (bubbleId: number) => {
      setBubbles((prev) => prev.filter((b) => b.id !== bubbleId));
      triggerTransientMood('playing', 1800);
      playSoftTone('pop', busSnap.settings.soundEnabled);
      showSpeech('Bụp! +3 XP cùng Zopa!', 2200);
      recordBackendEvent('bubble_pop');
    },
    [busSnap.settings.soundEnabled, recordBackendEvent, showSpeech, triggerTransientMood]
  );

  // Pointer Drag Handlers (respects draggingEnabled & dockedPeek)
  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    const target = e.target as HTMLElement;
    if (target.closest('button[data-zopa-action]')) return;

    dragStateRef.current = {
      active: true,
      moved: false,
      startX: e.clientX,
      startY: e.clientY,
      originX: pos.x,
      originY: pos.y,
    };
    lastVelRef.current = { x: pos.x, t: performance.now() };
    if (busSnap.settings.draggingEnabled && !dockedPeek) {
      setIsDragging(true);
    }
  };

  useEffect(() => {
    const onPointerMove = (e: PointerEvent) => {
      if (!dragStateRef.current.active) return;
      if (!busSnap.settings.draggingEnabled || dockedPeek) return;
      const dx = e.clientX - dragStateRef.current.startX;
      const dy = e.clientY - dragStateRef.current.startY;
      if (Math.hypot(dx, dy) > 6) {
        dragStateRef.current.moved = true;
      }
      if (dragStateRef.current.moved) {
        const next = clampPosition(
          dragStateRef.current.originX + dx,
          dragStateRef.current.originY + dy,
          WIDGET_WIDTH,
          WIDGET_HEIGHT
        );
        const nowMs = performance.now();
        const deltaX = next.x - lastVelRef.current.x;
        const dtMs = Math.max(8, nowMs - lastVelRef.current.t);
        if (Math.abs(deltaX) > 1.2) {
          setFacing(deltaX > 0 ? 1 : -1);
          const velPerFrame = (Math.abs(deltaX) / dtMs) * 16;
          setSwimSpeed(Number(Math.min(2.4, Math.max(1.1, 1 + velPerFrame * 0.08)).toFixed(2)));
          if (speedDecayTimerRef.current) window.clearTimeout(speedDecayTimerRef.current);
          speedDecayTimerRef.current = window.setTimeout(() => setSwimSpeed(1), 260);
        }
        lastVelRef.current = { x: next.x, t: nowMs };
        setPos(next);
      }
    };

    const onPointerUp = () => {
      if (!dragStateRef.current.active) return;
      const wasMoved =
        dragStateRef.current.moved && busSnap.settings.draggingEnabled && !dockedPeek;
      dragStateRef.current.active = false;
      setIsDragging(false);
      if (wasMoved) {
        setSwimSpeed(1);
        setPos((current) => {
          const clamped = clampPosition(current.x, current.y, WIDGET_WIDTH, WIDGET_HEIGHT);
          try {
            window.localStorage.setItem(POS_STORAGE_KEY, JSON.stringify(clamped));
          } catch {
            // ignore
          }
          return clamped;
        });
      } else {
        handleTapZopa();
      }
    };

    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, [handleTapZopa, busSnap.settings.draggingEnabled, dockedPeek]);

  const handleToggleDock = useCallback(() => {
    setDockedPeek((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(DOCKED_STORAGE_KEY, next ? 'true' : 'false');
      } catch {
        // ignore
      }
      if (next) {
        setPos(getDefaultPosition(PEEK_WIDTH, PEEK_HEIGHT));
        setPanelOpen(false);
      } else {
        setPos(loadSavedPosition(false));
      }
      return next;
    });
  }, []);

  const route = busSnap.moduleContext;
  // Subscribe ZopaAnimationController 40-state FSM & link real zopaBus events
  useEffect(() => {
    return sharedZopaController.subscribe((st, ph) => {
      setAnimSpec(st);
      setAnimPhase(ph);
    });
  }, []);

  useEffect(() => {
    sharedZopaController.setReducedMotion(effectiveReducedMotion || busSnap.settings.reducedMotion);
  }, [effectiveReducedMotion, busSnap.settings.reducedMotion]);

  useEffect(() => {
    if (busSnap.strictExam) {
      sharedZopaController.transitionTo('learn_wait_answer');
      return;
    }
    if (busSnap.aiState === 'thinking') {
      sharedZopaController.transitionTo('AI_THINKING');
    } else if (busSnap.aiState === 'speaking') {
      sharedZopaController.transitionTo('AI_SPEAKING');
    } else if (busSnap.aiState === 'listening') {
      sharedZopaController.transitionTo('SPEAKING_START');
    } else if (busSnap.audioPlaying) {
      sharedZopaController.transitionTo('LISTENING_START');
    } else if (busSnap.lastEvent) {
      sharedZopaController.transitionTo(busSnap.lastEvent.type, busSnap.lastEvent.detail);
    }
  }, [busSnap.strictExam, busSnap.aiState, busSnap.audioPlaying, busSnap.lastEvent]);

  const contextSuggestion = useMemo(
    () => ({
      ...getContextSuggestion(route),
      tip: buildZopaPersonalityLine({
        route,
        level: profile.level,
        strictExam: busSnap.strictExam,
      }),
    }),
    [route, profile.level, busSnap.strictExam]
  );

  const speechLayout = useMemo(
    () =>
      computeClampedPopoverLayout(
        pos,
        activeWidgetW,
        activeWidgetH,
        viewport,
        224,
        88
      ),
    [pos, activeWidgetW, activeWidgetH, viewport]
  );

  const panelLayout = useMemo(
    () =>
      computeClampedPopoverLayout(
        pos,
        activeWidgetW,
        activeWidgetH,
        viewport,
        256,
        180
      ),
    [pos, activeWidgetW, activeWidgetH, viewport]
  );

  // Keep mobile clean by default (floating widget renders on desktop >=1024px or when explicit ?mascot=zola query is active)
  const isExplicitZolaPreview =
    typeof window !== 'undefined' &&
    (window.location.search.includes('mascot=zola') || window.location.hash.includes('mascot=zola'));
  const isMobileZolaPreview = mascotVariant === 'zola' && isExplicitZolaPreview && viewport.width < 1024;
  if (
    busSnap.strictExam ||
    !busSnap.settings.visible ||
    busSnap.moduleContext === 'companion' ||
    (viewport.width < 1024 && !isMobileZolaPreview)
  ) {
    return null;
  }

  const isMusicRoute = route.includes('music');
  const isReadingRoute = route.includes('stories') || route.includes('vocab');
  const isAiRoute = route.includes('ai_tutor') || route.includes('writing');
  const isPreschoolRoute = route.includes('preschool');

  // Derive active expression cleanly from real system states
  let activeExpression: ZopaExpressionState = 'floating';
  if (isAiRoute && busSnap.aiState !== 'idle') {
    activeExpression = busSnap.aiState;
  } else if (transientMood) {
    activeExpression = transientMood;
  } else if (isMusicRoute) {
    activeExpression = busSnap.audioPlaying ? 'dancing' : 'listening';
  } else if (isReadingRoute) {
    activeExpression = 'reading';
  } else if (isPreschoolRoute) {
    activeExpression = 'playing';
  } else if (busSnap.settings.intensity === 'gentle') {
    activeExpression = 'idle';
  }

  const reducedMotion = effectiveReducedMotion || busSnap.settings.reducedMotion;
  const renderW = isMobileZolaPreview ? 72 : activeWidgetW;
  const renderH = isMobileZolaPreview ? 72 : activeWidgetH;
  const clampedWidgetPos = isMobileZolaPreview
    ? {
        x: Math.max(8, viewport.width - renderW - 12),
        y: Math.max(TOP_SAFE, viewport.height - renderH - 84),
      }
    : clampPosition(pos.x, pos.y, activeWidgetW, activeWidgetH);

  return (
    <div
      data-testid="zopa-companion-widget"
      data-zopa-rig-mode={mascotVariant === 'zola' ? 'zola-2d-preview' : 'official-2d-avatar'}
      data-mascot-variant={mascotVariant}
      data-zopa-docked={dockedPeek ? 'true' : 'false'}
      data-zopa-bubbles-enabled={busSnap.settings.bubblesEnabled ? 'true' : 'false'}
      data-zopa-dragging-enabled={busSnap.settings.draggingEnabled ? 'true' : 'false'}
      style={{
        position: 'fixed',
        left: `${clampedWidgetPos.x}px`,
        top: `${clampedWidgetPos.y}px`,
        width: `${renderW}px`,
        height: `${renderH}px`,
        zIndex: 45,
        touchAction: busSnap.settings.draggingEnabled && !dockedPeek ? 'none' : 'auto',
      }}
      className="select-none"
    >
      {/* Interactive Floating Bubbles (strictly inside widget bounds) */}
      <AnimatePresence>
        {busSnap.settings.bubblesEnabled &&
          !dockedPeek &&
          bubbles.map((b) => {
            const safeX = Math.min(WIDGET_WIDTH - 28, Math.max(6, b.offsetX));
            const safeY = Math.min(WIDGET_HEIGHT - 32, Math.max(0, b.offsetY));
            return (
              <motion.button
                key={b.id}
                type="button"
                data-zopa-action="bubble"
                aria-label="Chạm vỡ bóng nước"
                onClick={(e) => {
                  e.stopPropagation();
                  handlePopBubble(b.id);
                }}
                initial={reducedMotion ? { opacity: 0.9 } : { scale: 0.4, opacity: 0, y: 8 }}
                animate={
                  reducedMotion
                    ? { opacity: 0.9, transition: { duration: 0.1 } }
                    : {
                        scale: 1,
                        opacity: 0.92,
                        y: [0, -5, 0],
                        transition: {
                          duration: 0.22,
                          y: { duration: 2.4, repeat: Infinity, ease: 'easeInOut' },
                        },
                      }
                }
                exit={{ scale: 1.35, opacity: 0, transition: { duration: 0.16 } }}
                style={{
                  left: `${safeX}px`,
                  top: `${safeY}px`,
                  width: `${b.size}px`,
                  height: `${b.size}px`,
                }}
                className="absolute z-20 flex items-center justify-center rounded-full border border-sky-300/80 bg-cyan-200/45 shadow-sm backdrop-blur-sm hover:scale-110 focus:outline-none dark:border-cyan-400/70 dark:bg-cyan-500/25"
              >
                <span className="h-1.5 w-1.5 -translate-x-0.5 -translate-y-0.5 rounded-full bg-white/90" />
              </motion.button>
            );
          })}
      </AnimatePresence>

      {/* Hover / Pet Heart Particles */}
      <AnimatePresence>
        {!dockedPeek &&
          hearts.map((h) => (
            <motion.div
              key={h.id}
              initial={{ opacity: 0.95, y: 0, scale: 0.7 }}
              animate={{ opacity: 0, y: -26, scale: 1.1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.95 }}
              style={{ left: `${Math.min(WIDGET_WIDTH - 24, Math.max(8, 58 + h.offsetX))}px`, top: '16px' }}
              className="pointer-events-none absolute z-20 text-rose-500"
            >
              <Heart className="h-4 w-4 fill-rose-400 text-rose-500" />
            </motion.div>
          ))}
      </AnimatePresence>

      {/* Speech Bubble (clamped strictly inside viewport) */}
      <AnimatePresence>
        {speechText && !panelOpen && (
          <motion.div
            data-testid="zopa-speech-bubble"
            initial={reducedMotion ? { opacity: 1 } : { opacity: 0, y: 6, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 4 }}
            style={{
              left: `${speechLayout.left}px`,
              width: `${speechLayout.width}px`,
              maxHeight: `${speechLayout.maxHeight}px`,
              ...(speechLayout.placeAbove
                ? { bottom: '100%', marginBottom: '8px' }
                : { top: '100%', marginTop: '8px' }),
            }}
            className="pointer-events-none absolute overflow-hidden rounded-2xl border border-cyan-200/90 bg-white/95 px-3 py-2 text-xs font-medium text-slate-700 shadow-lg backdrop-blur-md dark:border-cyan-800/70 dark:bg-slate-900/95 dark:text-slate-100"
          >
            <span className="font-bold text-teal-600 dark:text-teal-300">
              {profile.nickname}:{' '}
            </span>
            {speechText}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Quick Contextual Study Suggestions & Companion Room Link (clamped strictly inside viewport) */}
      <AnimatePresence>
        {panelOpen && (
          <motion.div
            data-testid="zopa-quick-panel"
            initial={reducedMotion ? { opacity: 1 } : { opacity: 0, y: 8, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.95 }}
            style={{
              left: `${panelLayout.left}px`,
              width: `${panelLayout.width}px`,
              maxHeight: `${panelLayout.maxHeight}px`,
              ...(panelLayout.placeAbove
                ? { bottom: '100%', marginBottom: '10px' }
                : { top: '100%', marginTop: '10px' }),
            }}
            className="absolute overflow-y-auto rounded-2xl border border-cyan-200/90 bg-white/95 p-3.5 shadow-xl backdrop-blur-md dark:border-slate-700 dark:bg-slate-900/95"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <Sparkles className="h-4 w-4 text-teal-500" />
                <span className="text-xs font-extrabold text-slate-900 dark:text-white">
                  {profile.nickname} · Lv.{profile.level}
                </span>
              </div>
              <button
                type="button"
                data-zopa-action="close"
                aria-label="Đóng bảng Zopa"
                onClick={() => setPanelOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="mt-1.5 flex items-center gap-2 text-[11px] font-semibold text-slate-500 dark:text-slate-400">
              <span>{profile.xp} XP</span>
              <span>·</span>
              <span>{profile.friendship_pts} Thân thiết</span>
            </div>

            {busSnap.settings.suggestionsEnabled && (
              <div className="mt-2.5 rounded-xl bg-teal-50/80 p-2.5 text-xs leading-relaxed text-slate-700 dark:bg-teal-950/40 dark:text-slate-200">
                <div className="mb-1 flex items-center gap-1 text-[11px] font-bold text-teal-700 dark:text-teal-300">
                  <MessageCircle className="h-3 w-3" />
                  <span>Gợi ý học tập</span>
                </div>
                {contextSuggestion.tip}
              </div>
            )}

            <div className="mt-3 flex items-center gap-2">
              <button
                type="button"
                data-zopa-action="open-room"
                onClick={() => {
                  setPanelOpen(false);
                  window.location.hash = '#companion';
                }}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-teal-500 to-sky-500 px-3 py-2 text-xs font-bold text-white shadow-sm hover:from-teal-600 hover:to-sky-600"
              >
                <Compass className="h-3.5 w-3.5" />
                <span>Mở phòng Zopa</span>
              </button>
              <button
                type="button"
                data-zopa-action="pet"
                onClick={() => {
                  handleHoverPet();
                  showSpeech('Zopa thích được vuốt ve lắm!', 2400);
                }}
                aria-label="Vuốt ve Zopa"
                className="inline-flex items-center justify-center rounded-xl border border-rose-200 bg-rose-50 px-2.5 py-2 text-rose-600 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
              >
                <Heart className="h-3.5 w-3.5" />
              </button>
            </div>

            {/* Edge-Docking / Compact Peek Toggle */}
            <button
              type="button"
              data-zopa-action="toggle-dock"
              onClick={handleToggleDock}
              className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              {dockedPeek ? (
                <>
                  <Maximize2 className="h-3.5 w-3.5 text-teal-500" />
                  <span>Mở rộng {mascotVariant === 'zola' ? 'ZOLA' : 'Zopa'}</span>
                </>
              ) : (
                <>
                  <Minimize2 className="h-3.5 w-3.5 text-teal-500" />
                  <span>Thu gọn góc (Compact Peek)</span>
                </>
              )}
            </button>

            {/* Discreet Mascot Preview Switch (Default Zopa vs Feature-Flagged ZOLA Preview) */}
            <button
              type="button"
              data-zopa-action="toggle-mascot-variant"
              onClick={handleToggleMascotVariant}
              className="mt-1.5 flex w-full items-center justify-center gap-1.5 rounded-xl border border-emerald-200/80 bg-emerald-50/70 px-3 py-1.5 text-[11px] font-bold text-emerald-800 hover:bg-emerald-100 dark:border-emerald-800/70 dark:bg-emerald-950/40 dark:text-emerald-200 dark:hover:bg-emerald-900/50"
            >
              <span>
                Mascot: {mascotVariant === 'zola' ? 'ZOLA Preview → Đổi về Zopa' : 'Zopa → Xem thử ZOLA'}
              </span>
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Draggable / Clickable Rig Container */}
      {dockedPeek && !isMobileZolaPreview ? (
        <div
          role="button"
          tabIndex={0}
          aria-label={`Thu gọn trợ lý ${mascotVariant === 'zola' ? 'ZOLA' : profile.nickname}. Nhấn để mở bảng nhanh hoặc mở rộng.`}
          onPointerDown={handlePointerDown}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              handleTapZopa();
            }
          }}
          className="flex h-full w-full cursor-pointer items-center justify-center gap-1.5 rounded-full border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 shadow-md transition-transform hover:scale-[1.02] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1761e6]"
        >
          <img
            src={
              mascotVariant === 'zola'
                ? '/assets/zola/zola_master_256.webp'
                : '/assets/brand/zopa-official-avatar.png'
            }
            alt={mascotVariant === 'zola' ? 'ZOLA' : profile.nickname}
            className="h-7 w-7 shrink-0 rounded-full object-cover"
          />
          <span className="truncate text-[11px] font-extrabold text-[#1761e6] dark:text-[#477ef2]">
            {mascotVariant === 'zola' ? 'ZOLA' : profile.nickname}
          </span>
        </div>
      ) : (
        <div
          role="button"
          tabIndex={0}
          aria-label={`Trợ lý ${mascotVariant === 'zola' ? 'ZOLA' : profile.nickname}. ${
            busSnap.settings.draggingEnabled && !isMobileZolaPreview
              ? 'Nhấn để tương tác hoặc kéo để di chuyển.'
              : 'Nhấn để tương tác.'
          }`}
          onPointerDown={handlePointerDown}
          onMouseEnter={handleHoverPet}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              handleTapZopa();
            }
          }}
          className={`group relative flex h-full w-full items-center justify-center rounded-2xl border border-[#e1e7ef] bg-white shadow-md transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1761e6] dark:border-[#30425d] dark:bg-[#17263b] ${
            isMobileZolaPreview ? 'p-1' : 'p-2'
          } ${
            busSnap.settings.draggingEnabled && !isMobileZolaPreview
              ? isDragging
                ? 'cursor-grabbing scale-[1.03]'
                : 'cursor-grab hover:shadow-lg'
              : 'cursor-pointer hover:shadow-lg'
          }`}
        >
          {mascotVariant === 'zola' ? (
            <React.Suspense
              fallback={
                <img
                  src="/assets/zola/zola_minimal_icon.svg"
                  alt="ZOLA"
                  className="h-16 w-16 object-contain"
                />
              }
            >
              <LazyZolaMascot
                busSnap={busSnap}
                nickname="ZOLA"
                sizePx={isMobileZolaPreview ? 56 : 104}
                reducedMotion={reducedMotion}
              />
            </React.Suspense>
          ) : (
            <ZopaLivingCharacter
              stateSpec={animSpec}
              phase={animPhase}
              accessory={profile.equipped_accessory}
              sizePx={104}
              reducedMotion={reducedMotion}
            />
          )}

          {/* Quick minimize button (top-right corner on hover/focus) */}
          {!isMobileZolaPreview && (
            <button
              type="button"
              data-zopa-action="minimize"
              aria-label="Thu gọn Zopa"
              title="Thu gọn góc"
              onClick={(e) => {
                e.stopPropagation();
                handleToggleDock();
              }}
              className="absolute right-1 top-1 z-30 flex h-6 w-6 items-center justify-center rounded-full border border-slate-200/80 bg-white/90 text-slate-600 opacity-0 shadow-xs transition-opacity group-hover:opacity-100 focus-visible:opacity-100 dark:border-slate-700 dark:bg-slate-900/90 dark:text-slate-300"
            >
              <Minimize2 className="h-3 w-3" />
            </button>
          )}

          {/* Subtle nickname pill */}
          <span
            className={`pointer-events-none absolute rounded-full border px-2 py-0.5 font-extrabold shadow-sm backdrop-blur-sm ${
              isMobileZolaPreview ? '-bottom-1 text-[9px]' : 'bottom-1 text-[10px]'
            } ${
              mascotVariant === 'zola'
                ? 'border-emerald-200/80 bg-white/90 text-emerald-700 dark:border-emerald-800/70 dark:bg-slate-900/90 dark:text-emerald-300'
                : 'border-teal-200/80 bg-white/90 text-teal-700 dark:border-teal-800/70 dark:bg-slate-900/90 dark:text-teal-300'
            }`}
          >
            {mascotVariant === 'zola' ? 'ZOLA' : profile.nickname}
          </span>
        </div>
      )}
    </div>
  );
};

export default ZopaCompanion;
