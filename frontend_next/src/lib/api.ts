const TOKEN_KEY = 'omni_jwt_token';
const LEGACY_REFRESH_KEY = 'omni_refresh_token';
const USER_KEY = 'omni_auth_user';
const REMEMBER_KEY = 'omni_auth_remember';
const LAST_ACTIVE_KEY = 'omni_last_active_at';
export const INACTIVITY_LIMIT_MS = 15 * 24 * 60 * 60 * 1000;
let inMemoryNativeRefreshToken = '';

const SAFE_CACHED_USER_FIELDS = [
  'id',
  'role',
  'plan',
  'cefr_level',
  'target_exam',
  'streak_days',
  'xp',
  'level',
  'is_guest',
  'auth_state',
] as const;

export function sanitizeCachedUser(raw: unknown): Record<string, unknown> | null {
  if (!raw || typeof raw !== 'object') return null;
  const src = raw as Record<string, unknown>;
  const out: Record<string, unknown> = {};
  for (const key of SAFE_CACHED_USER_FIELDS) {
    if (src[key] !== undefined) {
      out[key] = src[key];
    }
  }
  return Object.keys(out).length ? out : null;
}

// V26.3 Security Lock & Zero-PII Policy: scrub plaintext refresh_token, remember flag, and any personal identifiers from browser storage
try {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(LEGACY_REFRESH_KEY);
    sessionStorage.removeItem(LEGACY_REFRESH_KEY);
    localStorage.removeItem(REMEMBER_KEY);
    for (const st of [localStorage, sessionStorage]) {
      const rawU = st.getItem(USER_KEY);
      if (rawU) {
        try {
          const cleanU = sanitizeCachedUser(JSON.parse(rawU));
          if (cleanU) {
            st.setItem(USER_KEY, JSON.stringify(cleanU));
          } else {
            st.removeItem(USER_KEY);
          }
        } catch {
          st.removeItem(USER_KEY);
        }
      }
    }
  }
} catch {
  // ignore storage errors
}

export type BackendConnectionStatus = 'online' | 'waking' | 'offline';
const BACKEND_STATUS_EVENT = 'zopa:backend-status';
let currentBackendStatus: BackendConnectionStatus = 'online';

export function emitBackendStatus(next: BackendConnectionStatus): void {
  if (currentBackendStatus === next || typeof window === 'undefined') return;
  currentBackendStatus = next;
  window.dispatchEvent(new CustomEvent(BACKEND_STATUS_EVENT, { detail: { status: next } }));
}

export function getBackendStatus(): BackendConnectionStatus {
  return currentBackendStatus;
}

export function isSessionExpiredByInactivity(): boolean {
  try {
    if (typeof window === 'undefined') return false;
    const raw = localStorage.getItem(LAST_ACTIVE_KEY);
    if (!raw) return false;
    const ts = Number(raw);
    return Number.isFinite(ts) && ts > 0 && Date.now() - ts > INACTIVITY_LIMIT_MS;
  } catch {
    return false;
  }
}

export function touchSessionActivity(): void {
  try {
    if (typeof window === 'undefined') return;
    localStorage.setItem(LAST_ACTIVE_KEY, String(Date.now()));
  } catch {
    // ignore storage errors
  }
}

type AndroidAuthBridge = {
  saveAuthSession?: (json: string) => void;
  loadAuthSession?: () => string;
  clearAuthSession?: () => void;
};

function getAndroidBridge(): AndroidAuthBridge | null {
  if (typeof window === 'undefined') return null;
  return (window as unknown as { OmniAndroidBridge?: AndroidAuthBridge }).OmniAndroidBridge || null;
}

function hydrateFromAndroidBridge(): void {
  try {
    if (typeof window === 'undefined') return;
    if (isSessionExpiredByInactivity()) {
      clearAuthSession();
      return;
    }
    if (localStorage.getItem(TOKEN_KEY)) return;
    const raw = getAndroidBridge()?.loadAuthSession?.();
    if (!raw) return;
    const parsed = JSON.parse(raw) as { token?: string; refreshToken?: string; user?: unknown; lastActiveAt?: number };
    if (parsed?.lastActiveAt && Date.now() - Number(parsed.lastActiveAt) > INACTIVITY_LIMIT_MS) {
      getAndroidBridge()?.clearAuthSession?.();
      localStorage.removeItem(LAST_ACTIVE_KEY);
      return;
    }
    const cleanUser = sanitizeCachedUser(parsed?.user);
    if (parsed?.token) sessionStorage.setItem(TOKEN_KEY, parsed.token);
    if (parsed?.refreshToken) inMemoryNativeRefreshToken = parsed.refreshToken;
    if (cleanUser) sessionStorage.setItem(USER_KEY, JSON.stringify(cleanUser));
    if (parsed?.token || parsed?.refreshToken) {
      touchSessionActivity();
    }
  } catch {
    // ignore invalid native payload
  }
}

hydrateFromAndroidBridge();

let sessionEpoch = 1;
const unauthorizedListeners = new Set<() => void>();
let inflightRefresh: Promise<boolean> | null = null;

export function getSessionEpoch(): number {
  return sessionEpoch;
}

export function bumpSessionEpoch(): number {
  sessionEpoch += 1;
  getResponseCache.clear();
  return sessionEpoch;
}

export function subscribeUnauthorized(cb: () => void): () => void {
  unauthorizedListeners.add(cb);
  return () => unauthorizedListeners.delete(cb);
}

export function getAuthToken(): string {
  hydrateFromAndroidBridge();
  try {
    return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function getRefreshToken(): string {
  hydrateFromAndroidBridge();
  return inMemoryNativeRefreshToken;
}

export function getCachedAuthUser<T = unknown>(): T | null {
  hydrateFromAndroidBridge();
  try {
    const raw = sessionStorage.getItem(USER_KEY) || localStorage.getItem(USER_KEY);
    if (!raw) return null;
    const clean = sanitizeCachedUser(JSON.parse(raw));
    return (clean as T) ?? null;
  } catch {
    return null;
  }
}

export function setAuthSession(token: string, user?: unknown, _remember = false, refreshToken?: string): void {
  try {
    const existingRefresh = refreshToken ?? inMemoryNativeRefreshToken;
    if (refreshToken !== undefined) {
      inMemoryNativeRefreshToken = getAndroidBridge() ? (refreshToken || '') : '';
    }
    const cleanUser = sanitizeCachedUser(user ?? getCachedAuthUser());
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    sessionStorage.removeItem(USER_KEY);
    localStorage.removeItem(LEGACY_REFRESH_KEY);
    sessionStorage.removeItem(LEGACY_REFRESH_KEY);
    localStorage.removeItem(REMEMBER_KEY);
    if (token) {
      // Never persist login identifiers or auth tokens in localStorage; keep ephemeral in sessionStorage
      sessionStorage.setItem(TOKEN_KEY, token);
      if (cleanUser) {
        sessionStorage.setItem(USER_KEY, JSON.stringify(cleanUser));
      }
      touchSessionActivity();
      getAndroidBridge()?.saveAuthSession?.(
        JSON.stringify({
          token,
          refreshToken: existingRefresh || '',
          user: cleanUser,
          lastActiveAt: Date.now(),
        })
      );
    } else if (cleanUser) {
      sessionStorage.setItem(USER_KEY, JSON.stringify(cleanUser));
    }
  } catch {
    // Ignore storage quota / private mode failures
  }
  bumpSessionEpoch();
}

export function clearAuthSession(): void {
  inMemoryNativeRefreshToken = '';
  try {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_REFRESH_KEY);
    sessionStorage.removeItem(LEGACY_REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
    sessionStorage.removeItem(USER_KEY);
    localStorage.removeItem(REMEMBER_KEY);
    localStorage.removeItem(LAST_ACTIVE_KEY);
    getAndroidBridge()?.clearAuthSession?.();
  } catch {
    // ignore
  }
  bumpSessionEpoch();
}

export async function tryRefreshSession(): Promise<boolean> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    const refTok = getRefreshToken();
    try {
      const resp = await fetch('/api/auth/refresh', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(refTok ? { refresh_token: refTok } : {}),
      });
      if (resp.ok) {
        const data = (await resp.json()) as {
          ok?: boolean;
          token?: string;
          refresh_token?: string;
          user?: unknown;
        };
        if (data?.token) {
          const remember = localStorage.getItem(REMEMBER_KEY) !== '0';
          setAuthSession(data.token, data.user, remember, data.refresh_token || refTok);
          return true;
        }
      }
      if (resp.status === 401 || resp.status === 403) {
        clearAuthSession();
        unauthorizedListeners.forEach((cb) => {
          try {
            cb();
          } catch {
            // ignore listener failure
          }
        });
      }
      return false;
    } catch {
      return false;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

function buildHeaders(hasBody: boolean, extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  if (hasBody && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const token = getAuthToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  return headers;
}

async function parseErrorMessage(res: Response): Promise<string> {
  const fallback = `HTTP ${res.status} ${res.statusText || ''}`.trim();
  try {
    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) {
      const data = await res.json();
      if (typeof data?.detail === 'string' && data.detail) return data.detail;
      if (typeof data?.message === 'string' && data.message) return data.message;
      if (typeof data?.error === 'string' && data.error) return data.error;
    } else {
      const txt = await res.text();
      if (txt && txt.length < 300) return txt;
    }
  } catch {
    // fallback below
  }
  return fallback;
}

export interface ApiRequestOptions {
  signal?: AbortSignal;
  dedupe?: boolean;
  /** Short-lived GET cache TTL in ms (0 disables cache). */
  ttlMs?: number;
}

interface CachedGetEntry {
  expiresAt: number;
  value: unknown;
}

const DEFAULT_GET_CACHE_TTL_MS = 15000;
const MAX_GET_CACHE_ENTRIES = 100;
const NO_AUTO_CACHE_RE = /\/(jobs|attempts|health|auth|classroom|admin|progress|notifications)\b/i;
const PERSISTENT_SWR_PREFIX = 'zopa_swr_v1:';
const PERSISTENT_SWR_RE = /^\/api\/(exams(?:\/\d+)?|stories|immersion\/stories(?:\/\d+)?|immersion\/podcasts|ipa\/phonemes|music\/tracks|study-guides|dictionary\/word\/[^/?]+|v5\/preschool\/catalog|v25\/gamehub\/catalog|v17\/cefr\/matrix|v24\/videos)(\?|$)/i;
const PERSISTENT_SWR_MAX_BYTES = 1_200_000;
const PERSISTENT_SWR_TTL_MS = 24 * 60 * 60 * 1000;

function readPersistentSwr<T>(path: string): T | null {
  try {
    if (typeof window === 'undefined' || !PERSISTENT_SWR_RE.test(path)) return null;
    const raw = localStorage.getItem(PERSISTENT_SWR_PREFIX + path);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { savedAt: number; data: T };
    if (!parsed || Date.now() - Number(parsed.savedAt || 0) > PERSISTENT_SWR_TTL_MS) {
      localStorage.removeItem(PERSISTENT_SWR_PREFIX + path);
      return null;
    }
    return parsed.data;
  } catch {
    return null;
  }
}

function writePersistentSwr(path: string, data: unknown): void {
  try {
    if (typeof window === 'undefined' || !PERSISTENT_SWR_RE.test(path)) return;
    const encoded = JSON.stringify({ savedAt: Date.now(), data });
    if (encoded.length > 350_000) return;
    let totalBytes = encoded.length;
    const entries: Array<{ k: string; savedAt: number; len: number }> = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const k = localStorage.key(i);
      if (k && k.startsWith(PERSISTENT_SWR_PREFIX) && k !== PERSISTENT_SWR_PREFIX + path) {
        const val = localStorage.getItem(k) || '';
        totalBytes += val.length;
        let savedAt = 0;
        try {
          savedAt = Number((JSON.parse(val) as { savedAt?: number }).savedAt || 0);
        } catch {
          savedAt = 0;
        }
        entries.push({ k, savedAt, len: val.length });
      }
    }
    if (totalBytes > PERSISTENT_SWR_MAX_BYTES) {
      entries.sort((a, b) => a.savedAt - b.savedAt);
      for (const e of entries) {
        localStorage.removeItem(e.k);
        totalBytes -= e.len;
        if (totalBytes <= PERSISTENT_SWR_MAX_BYTES) break;
      }
    }
    localStorage.setItem(PERSISTENT_SWR_PREFIX + path, encoded);
  } catch {
    // ignore storage quota overflow
  }
}

const inflightGets = new Map<string, Promise<unknown>>();
const getResponseCache = new Map<string, CachedGetEntry>();
const routeAbortControllers = new Set<AbortController>();
let routeCancellationListenerAttached = false;

function ensureRouteCancellationListener(): void {
  if (routeCancellationListenerAttached || typeof window === 'undefined') return;
  routeCancellationListenerAttached = true;
  window.addEventListener('hashchange', () => {
    abortAllRouteRequests();
  });
}

export function abortAllRouteRequests(): void {
  routeAbortControllers.forEach((ctrl) => {
    try {
      if (!ctrl.signal.aborted) {
        ctrl.abort(new DOMException('Route changed', 'AbortError'));
      }
    } catch {
      // ignore abort error
    }
  });
  routeAbortControllers.clear();
}

export function createAbortController(cancelOnRouteChange = true): AbortController {
  const ctrl = new AbortController();
  if (cancelOnRouteChange) {
    ensureRouteCancellationListener();
    routeAbortControllers.add(ctrl);
    ctrl.signal.addEventListener(
      'abort',
      () => {
        routeAbortControllers.delete(ctrl);
      },
      { once: true }
    );
  }
  return ctrl;
}

export function invalidateApiCache(pathPrefix?: string): void {
  if (!pathPrefix) {
    getResponseCache.clear();
    return;
  }
  for (const key of getResponseCache.keys()) {
    const colonIdx = key.indexOf(':');
    const cachedPath = colonIdx >= 0 ? key.slice(colonIdx + 1) : key;
    if (cachedPath.startsWith(pathPrefix)) {
      getResponseCache.delete(key);
    }
  }
}

function writeGetCache(key: string, value: unknown, ttlMs: number): void {
  if (ttlMs <= 0) return;
  if (getResponseCache.size >= MAX_GET_CACHE_ENTRIES) {
    const oldestKey = getResponseCache.keys().next().value;
    if (oldestKey !== undefined) {
      getResponseCache.delete(oldestKey);
    }
  }
  getResponseCache.set(key, { expiresAt: Date.now() + ttlMs, value });
}

function raceWithSignal<T>(promise: Promise<T>, signal?: AbortSignal): Promise<T> {
  if (!signal) return promise;
  if (signal.aborted) {
    return Promise.reject(new DOMException('Aborted', 'AbortError'));
  }
  return new Promise<T>((resolve, reject) => {
    const onAbort = () => {
      reject(new DOMException('Aborted', 'AbortError'));
    };
    signal.addEventListener('abort', onAbort, { once: true });
    promise.then(
      (val) => {
        signal.removeEventListener('abort', onAbort);
        resolve(val);
      },
      (err) => {
        signal.removeEventListener('abort', onAbort);
        reject(err);
      }
    );
  });
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  opts?: ApiRequestOptions
): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const hasJsonBody = body !== undefined && !isFormData;

  const init: RequestInit = {
    method,
    credentials: 'include',
    headers: buildHeaders(hasJsonBody),
    signal: opts?.signal,
  };

  if (body !== undefined) {
    init.body = isFormData ? (body as FormData) : JSON.stringify(body);
  }

  let res: Response;
  const upperMethod = method.toUpperCase();
  const maxAttempts = upperMethod === 'GET' ? 3 : 1;
  let lastErr: unknown = null;
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    try {
      res = await fetch(path, init);
      if (upperMethod === 'GET' && (res.status === 502 || res.status === 503 || res.status === 504) && attempt < maxAttempts - 1) {
        emitBackendStatus('waking');
        await new Promise((resolve) => setTimeout(resolve, 450 * (attempt + 1)));
        continue;
      }
      if (res.ok) {
        emitBackendStatus('online');
      }
      lastErr = null;
      break;
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw err;
      }
      lastErr = err;
      if (attempt < maxAttempts - 1 && !opts?.signal?.aborted) {
        emitBackendStatus('waking');
        await new Promise((resolve) => setTimeout(resolve, 450 * (attempt + 1)));
        continue;
      }
    }
  }
  if (lastErr !== null) {
    emitBackendStatus(typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'waking');
    const msg = lastErr instanceof Error ? lastErr.message : 'Network request failed';
    throw new Error(`Không thể kết nối máy chủ (${msg}).`);
  }
  res = res!;

  if (
    res.status === 401 &&
    !path.startsWith('/api/auth/login') &&
    !path.startsWith('/api/auth/refresh') &&
    !path.startsWith('/api/auth/change-password') &&
    (getAuthToken() || getRefreshToken())
  ) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      res = await fetch(path, {
        ...init,
        headers: buildHeaders(hasJsonBody),
      });
    } else if (res.status === 401) {
      // Only wipe local state if server explicitly rejected both access + refresh
      const msg = await parseErrorMessage(res);
      throw new Error(msg);
    }
  }

  if (!res.ok) {
    const msg = await parseErrorMessage(res);
    throw new Error(msg);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export function apiGet<T>(path: string, opts?: ApiRequestOptions): Promise<T> {
  if (opts?.signal?.aborted) {
    return Promise.reject(new DOMException('Aborted', 'AbortError'));
  }

  const key = `${sessionEpoch}:${path}`;
  const effectiveTtl =
    typeof opts?.ttlMs === 'number'
      ? Math.max(0, opts.ttlMs)
      : NO_AUTO_CACHE_RE.test(path)
        ? 0
        : DEFAULT_GET_CACHE_TTL_MS;

  if (effectiveTtl > 0) {
    const cached = getResponseCache.get(key);
    if (cached && cached.expiresAt > Date.now()) {
      return Promise.resolve(cached.value as T);
    }
    if (cached) {
      getResponseCache.delete(key);
    }
    const swrHit = readPersistentSwr<T>(path);
    if (swrHit !== null && !inflightGets.has(key)) {
      // Serve cached curriculum/document catalog instantly & silently revalidate in background
      const bgRefresh = request<T>('GET', path, undefined, { dedupe: false })
        .then((fresh) => {
          writeGetCache(key, fresh, effectiveTtl);
          writePersistentSwr(path, fresh);
          return fresh;
        })
        .catch(() => swrHit)
        .finally(() => {
          if (inflightGets.get(key) === bgRefresh) inflightGets.delete(key);
        });
      inflightGets.set(key, bgRefresh);
      writeGetCache(key, swrHit, effectiveTtl);
      return Promise.resolve(swrHit);
    }
  }

  const shouldDedupe = opts?.dedupe !== false;
  if (!shouldDedupe) {
    return request<T>('GET', path, undefined, opts).then((val) => {
      writeGetCache(key, val, effectiveTtl);
      writePersistentSwr(path, val);
      return val;
    });
  }

  const existing = inflightGets.get(key) as Promise<T> | undefined;
  if (existing) {
    return raceWithSignal(existing, opts?.signal);
  }

  // Do not attach caller's personal AbortSignal to the shared fetch so one unmount won't cancel another caller's GET.
  const sharedPromise = request<T>('GET', path, undefined, { dedupe: false })
    .then((val) => {
      writeGetCache(key, val, effectiveTtl);
      writePersistentSwr(path, val);
      return val;
    })
    .finally(() => {
      if (inflightGets.get(key) === sharedPromise) {
        inflightGets.delete(key);
      }
    });
  inflightGets.set(key, sharedPromise);
  return raceWithSignal(sharedPromise, opts?.signal);
}

export function apiPost<T>(path: string, body?: unknown, opts?: ApiRequestOptions): Promise<T> {
  invalidateApiCache();
  return request<T>('POST', path, body ?? {}, opts);
}

export function apiPut<T>(path: string, body?: unknown, opts?: ApiRequestOptions): Promise<T> {
  invalidateApiCache();
  return request<T>('PUT', path, body ?? {}, opts);
}

export function apiDelete<T>(path: string, opts?: ApiRequestOptions): Promise<T> {
  invalidateApiCache();
  return request<T>('DELETE', path, undefined, opts);
}
