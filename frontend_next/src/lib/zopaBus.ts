export const ZOPA_EXPRESSIONS = [
  'idle',
  'swimming',
  'greeting',
  'floating',
  'blinking',
  'looking_around',
  'following_cursor',
  'happy',
  'excited',
  'curious',
  'thinking',
  'confused',
  'sleeping',
  'waking_up',
  'reading',
  'listening',
  'speaking',
  'celebrating',
  'encouraging',
  'dancing',
  'playing',
  'discovering',
  'leveling_up',
] as const;

export type ZopaExpressionState = (typeof ZOPA_EXPRESSIONS)[number];

export type ZopaAccessoryId =
  | 'none'
  | 'aurora_scarf'
  | 'pearl_shell'
  | 'aurora_headphones'
  | 'reading_glasses'
  | 'explorer_hat'
  | 'pearl_crown'
  | 'diving_goggles'
  | 'scholar_ribbon'
  | 'star_wand';

export type ZopaRoomThemeId =
  | 'aurora_lagoon'
  | 'study_room'
  | 'coral_library'
  | 'play_reef'
  | 'starlight_cove';

export type ZopaIntensity = 'gentle' | 'normal' | 'playful' | 'standard' | 'lively';

export type ZopaAiState = 'listening' | 'thinking' | 'speaking' | 'idle';

export type ZopaBackendEventType =
  | 'answer_correct'
  | 'answer_incorrect'
  | 'lesson_complete'
  | 'pet'
  | 'bubble_pop'
  | 'story_read'
  | 'music_listen'
  | 'game_win'
  | 'ai_reply';

export interface ZopaDisplaySettings {
  visible: boolean;
  enabled?: boolean;
  reducedMotion: boolean;
  soundEnabled: boolean;
  bubblesEnabled: boolean;
  suggestionsEnabled: boolean;
  draggingEnabled: boolean;
  intensity: ZopaIntensity;
}

export interface ZopaSettingsPatch extends Partial<ZopaDisplaySettings> {
  enabled?: boolean;
  reduced_motion?: boolean;
  sound_enabled?: boolean;
  bubbles_enabled?: boolean;
  suggestions_enabled?: boolean;
  dragging_enabled?: boolean;
}

export interface ZopaBusEvent {
  id: number;
  type: string;
  detail?: Record<string, unknown>;
  timestamp: number;
}

export interface ZopaBusSnapshot {
  moduleContext: string;
  strictExam: boolean;
  audioPlaying: boolean;
  aiState: ZopaAiState;
  settings: ZopaDisplaySettings;
  lastEvent: ZopaBusEvent | null;
}

export const ZOPA_SETTINGS_STORAGE_KEY = 'zopa_companion_settings_v1';

export const DEFAULT_ZOPA_DISPLAY_SETTINGS: ZopaDisplaySettings = {
  visible: true,
  enabled: true,
  reducedMotion: false,
  soundEnabled: true,
  bubblesEnabled: true,
  suggestionsEnabled: true,
  draggingEnabled: true,
  intensity: 'normal',
};

const VALID_INTENSITIES = new Set<ZopaIntensity>([
  'gentle',
  'normal',
  'playful',
  'standard',
  'lively',
]);

function normalizeIntensity(raw: unknown, fallback: ZopaIntensity): ZopaIntensity {
  if (typeof raw === 'string') {
    const clean = raw.trim().toLowerCase() as ZopaIntensity;
    if (VALID_INTENSITIES.has(clean)) return clean;
  }
  return fallback;
}

function pickBool(
  obj: Record<string, unknown>,
  primaryKey: string,
  aliasKey: string,
  fallback: boolean
): boolean {
  if (typeof obj[primaryKey] === 'boolean') return obj[primaryKey] as boolean;
  if (typeof obj[aliasKey] === 'boolean') return obj[aliasKey] as boolean;
  return fallback;
}

export function loadStoredZopaSettings(): ZopaDisplaySettings {
  if (typeof window === 'undefined') return { ...DEFAULT_ZOPA_DISPLAY_SETTINGS };
  try {
    const raw = window.localStorage.getItem(ZOPA_SETTINGS_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_ZOPA_DISPLAY_SETTINGS };
    const parsed = JSON.parse(raw) as Record<string, unknown>;
    const visible = pickBool(parsed, 'visible', 'enabled', true);
    return {
      visible,
      enabled: visible,
      reducedMotion: pickBool(parsed, 'reducedMotion', 'reduced_motion', false),
      soundEnabled: pickBool(parsed, 'soundEnabled', 'sound_enabled', true),
      bubblesEnabled: pickBool(parsed, 'bubblesEnabled', 'bubbles_enabled', true),
      suggestionsEnabled: pickBool(parsed, 'suggestionsEnabled', 'suggestions_enabled', true),
      draggingEnabled: pickBool(parsed, 'draggingEnabled', 'dragging_enabled', true),
      intensity: normalizeIntensity(parsed.intensity, 'normal'),
    };
  } catch {
    return { ...DEFAULT_ZOPA_DISPLAY_SETTINGS };
  }
}

export function saveStoredZopaSettings(settings: ZopaDisplaySettings): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(ZOPA_SETTINGS_STORAGE_KEY, JSON.stringify(settings));
  } catch {
    // Ignore storage quota or private browsing errors
  }
}

function readInitialRoute(): string {
  if (typeof window === 'undefined') return 'home';
  const raw = (window.location.hash || '').replace(/^#\/?/, '').trim().toLowerCase();
  return (raw.split('?')[0] || 'home').trim();
}

type ZopaBusListener = (snapshot: ZopaBusSnapshot, event?: ZopaBusEvent) => void;

class ZopaEventBus {
  private listeners = new Set<ZopaBusListener>();
  private eventSeq = 0;
  private snapshot: ZopaBusSnapshot = {
    moduleContext: readInitialRoute(),
    strictExam: false,
    audioPlaying: false,
    aiState: 'idle',
    settings: loadStoredZopaSettings(),
    lastEvent: null,
  };

  constructor() {
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.strictExam = this.snapshot.strictExam ? 'true' : 'false';
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('hashchange', () => {
        const nextRoute = readInitialRoute();
        if (nextRoute !== this.snapshot.moduleContext) {
          this.setModuleContext(nextRoute);
        }
      });
    }
  }

  private notify(event?: ZopaBusEvent): void {
    const snap: ZopaBusSnapshot = {
      ...this.snapshot,
      settings: { ...this.snapshot.settings },
    };
    this.listeners.forEach((fn) => {
      try {
        fn(snap, event);
      } catch {
        // Isolate subscriber errors
      }
    });
  }

  public getState(): ZopaBusSnapshot {
    return {
      ...this.snapshot,
      settings: { ...this.snapshot.settings },
    };
  }

  public getSettings(): ZopaDisplaySettings {
    return { ...this.snapshot.settings };
  }

  public setSettings(partial: ZopaSettingsPatch): ZopaDisplaySettings {
    const rawObj = partial as Record<string, unknown>;
    const cur = this.snapshot.settings;
    const visible = pickBool(rawObj, 'visible', 'enabled', cur.visible);
    const next: ZopaDisplaySettings = {
      visible,
      enabled: visible,
      reducedMotion: pickBool(rawObj, 'reducedMotion', 'reduced_motion', cur.reducedMotion),
      soundEnabled: pickBool(rawObj, 'soundEnabled', 'sound_enabled', cur.soundEnabled),
      bubblesEnabled: pickBool(rawObj, 'bubblesEnabled', 'bubbles_enabled', cur.bubblesEnabled),
      suggestionsEnabled: pickBool(
        rawObj,
        'suggestionsEnabled',
        'suggestions_enabled',
        cur.suggestionsEnabled
      ),
      draggingEnabled: pickBool(
        rawObj,
        'draggingEnabled',
        'dragging_enabled',
        cur.draggingEnabled
      ),
      intensity: normalizeIntensity(partial.intensity, cur.intensity),
    };
    this.snapshot = { ...this.snapshot, settings: next };
    saveStoredZopaSettings(next);
    this.notify();
    return { ...next };
  }

  public subscribe(listener: ZopaBusListener): () => void {
    this.listeners.add(listener);
    try {
      listener(this.getState());
    } catch {
      // Ignore initial subscriber exception
    }
    return () => {
      this.listeners.delete(listener);
    };
  }

  public emitEvent(type: string, detail?: Record<string, unknown>): void {
    const cleanType = String(type || '').trim();
    if (!cleanType) return;
    const event: ZopaBusEvent = {
      id: ++this.eventSeq,
      type: cleanType,
      detail,
      timestamp: Date.now(),
    };
    this.snapshot = { ...this.snapshot, lastEvent: event };
    this.notify(event);
  }

  public setModuleContext(route: string): void {
    const next = String(route || 'home').replace(/^#\/?/, '').trim().toLowerCase() || 'home';
    if (this.snapshot.moduleContext === next) return;
    this.snapshot = { ...this.snapshot, moduleContext: next };
    this.notify();
  }

  public setStrictExam(active: boolean): void {
    const next = Boolean(active);
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.strictExam = next ? 'true' : 'false';
    }
    if (this.snapshot.strictExam === next) return;
    this.snapshot = { ...this.snapshot, strictExam: next };
    this.notify();
  }

  public isStrictExam(): boolean {
    return this.snapshot.strictExam;
  }

  public setAudioPlaying(active: boolean): void {
    const next = Boolean(active);
    if (this.snapshot.audioPlaying === next) return;
    this.snapshot = { ...this.snapshot, audioPlaying: next };
    this.notify();
  }

  public setAiState(state: ZopaAiState): void {
    const next: ZopaAiState =
      state === 'listening' || state === 'thinking' || state === 'speaking' ? state : 'idle';
    if (this.snapshot.aiState === next) return;
    this.snapshot = { ...this.snapshot, aiState: next };
    this.notify();
  }
}

export const zopaBus = new ZopaEventBus();

export const emitEvent = (type: string, detail?: Record<string, unknown>): void =>
  zopaBus.emitEvent(type, detail);
export const setModuleContext = (route: string): void => zopaBus.setModuleContext(route);
export const setStrictExam = (active: boolean): void => zopaBus.setStrictExam(active);
export const setAudioPlaying = (active: boolean): void => zopaBus.setAudioPlaying(active);
export const setAiState = (state: ZopaAiState): void => zopaBus.setAiState(state);
export const subscribe = (listener: ZopaBusListener): (() => void) => zopaBus.subscribe(listener);
