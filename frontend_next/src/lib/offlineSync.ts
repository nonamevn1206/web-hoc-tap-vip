import { apiGet, apiPost } from './api';

export type ConnectionStatus = 'online' | 'slow' | 'offline' | 'backend_unavailable';

export interface ConnectivitySnapshot {
  status: ConnectionStatus;
  latencyMs: number | null;
  checkedAt: string;
  detail: string;
}

export interface PendingSyncOperation {
  idempotency_key: string;
  entity_type: string;
  entity_id: string;
  op_type: 'upsert' | 'delete' | 'increment';
  client_updated_at: string;
  client_version: number;
  payload: Record<string, unknown>;
  retry_count: number;
  created_at: string;
}

export interface SyncBatchItemResult {
  idempotency_key: string;
  entity_type: string;
  entity_id: string;
  status: 'applied' | 'duplicate_ignored' | 'server_newer_preserved' | 'rejected';
  preserved_both?: boolean;
  server_version?: number | null;
  server_updated_at?: string | null;
}

export interface SyncBatchResponse {
  ok: boolean;
  user_id: string;
  server_time: string;
  processed: number;
  applied_count: number;
  duplicate_ignored_count: number;
  conflict_preserved_count: number;
  results: SyncBatchItemResult[];
}

export interface OfflinePackSummary {
  pack_id: string;
  domain?: string;
  title: string;
  title_vi?: string;
  description?: string;
  category?: string;
  cefr?: string;
  cefr_level?: string;
  item_count?: number;
  size_bytes: number;
  sha256: string;
  version?: string;
  includes_media?: boolean;
  youtube_embeds_online_only?: boolean;
  online_only_notice_vi?: string;
  online_only_note?: string;
  updated_at?: string;
}

export interface DownloadedOfflinePackRecord {
  pack_id: string;
  title: string;
  size_bytes: number;
  sha256: string;
  verified_sha256: boolean;
  downloaded_at: string;
  version: string;
  storage_category: 'USER_OFFLINE_DOWNLOADS';
  item_count: number;
}

const OFFLINE_CACHE_NAME = 'zopa-offline-packs-v1';
const PENDING_SYNC_PREFIX = 'zopa_pending_sync_';
const OFFLINE_DOWNLOADS_INDEX_PREFIX = 'zopa_offline_downloads_';
const OFFLINE_PACK_DATA_PREFIX = 'zopa_offline_pack_';

type SyncListener = (snapshot: {
  connectivity: ConnectivitySnapshot;
  pendingCount: number;
  lastFlushResult: SyncBatchResponse | null;
  syncing: boolean;
}) => void;

const listeners = new Set<SyncListener>();
let latestConnectivity: ConnectivitySnapshot = {
  status: typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'online',
  latencyMs: null,
  checkedAt: new Date().toISOString(),
  detail: 'Chưa kiểm tra máy chủ',
};
let latestFlushResult: SyncBatchResponse | null = null;
let isFlushing = false;
let backoffAttempt = 0;
let retryTimer: number | null = null;

function sanitizeUserId(raw?: string | null): string {
  const cleaned = String(raw || '')
    .trim()
    .replace(/[^A-Za-z0-9_.-]/g, '');
  return cleaned || 'guest';
}

export function resolveSyncUserId(explicitUserId?: string | null): string {
  if (explicitUserId && explicitUserId.trim()) {
    return sanitizeUserId(explicitUserId);
  }
  try {
    const rawUser = window.localStorage.getItem('omni_auth_user');
    if (rawUser) {
      const parsed = JSON.parse(rawUser) as { id?: string; username?: string };
      if (parsed?.id) return sanitizeUserId(parsed.id);
      if (parsed?.username) return sanitizeUserId(parsed.username);
    }
  } catch {
    // ignore
  }
  return 'guest';
}

export function getPendingSyncStorageKey(userId?: string | null): string {
  return `${PENDING_SYNC_PREFIX}${resolveSyncUserId(userId)}`;
}

export function getOfflineDownloadsIndexKey(userId?: string | null): string {
  return `${OFFLINE_DOWNLOADS_INDEX_PREFIX}${resolveSyncUserId(userId)}`;
}

function getOfflinePackDataKey(packId: string, userId?: string | null): string {
  const safePack = packId.replace(/[^A-Za-z0-9_.-]/g, '_');
  return `${OFFLINE_PACK_DATA_PREFIX}${resolveSyncUserId(userId)}_${safePack}`;
}

function notifyAndroidBridgeSyncCount(count: number): void {
  try {
    const bridge = (
      window as unknown as {
        OmniAndroidBridge?: { notifyPendingSyncCount?: (c: number) => void };
      }
    ).OmniAndroidBridge;
    bridge?.notifyPendingSyncCount?.(count);
  } catch {
    // ignore non-Android environments
  }
}

function emitState(userId?: string | null): void {
  const count = getPendingSyncCount(userId);
  notifyAndroidBridgeSyncCount(count);
  const snap = {
    connectivity: latestConnectivity,
    pendingCount: count,
    lastFlushResult: latestFlushResult,
    syncing: isFlushing,
  };
  listeners.forEach((fn) => {
    try {
      fn(snap);
    } catch {
      // ignore subscriber errors
    }
  });
}

export function subscribeOfflineSync(listener: SyncListener, userId?: string | null): () => void {
  listeners.add(listener);
  listener({
    connectivity: latestConnectivity,
    pendingCount: getPendingSyncCount(userId),
    lastFlushResult: latestFlushResult,
    syncing: isFlushing,
  });
  return () => {
    listeners.delete(listener);
  };
}

export function loadPendingSyncQueue(userId?: string | null): PendingSyncOperation[] {
  try {
    const raw = window.localStorage.getItem(getPendingSyncStorageKey(userId));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as PendingSyncOperation[]) : [];
  } catch {
    return [];
  }
}

function savePendingSyncQueue(ops: PendingSyncOperation[], userId?: string | null): void {
  try {
    window.localStorage.setItem(getPendingSyncStorageKey(userId), JSON.stringify(ops));
  } catch {
    // ignore quota errors
  }
  notifyAndroidBridgeSyncCount(ops.length);
}

export function getPendingSyncCount(userId?: string | null): number {
  return loadPendingSyncQueue(userId).length;
}

export function enqueueSyncOperation(
  input: {
    entity_type: string;
    entity_id: string;
    op_type?: 'upsert' | 'delete' | 'increment';
    payload: Record<string, unknown>;
    client_updated_at?: string;
    client_version?: number;
    idempotency_key?: string;
  },
  userId?: string | null
): PendingSyncOperation {
  const nowIso = new Date().toISOString();
  const op: PendingSyncOperation = {
    idempotency_key:
      input.idempotency_key ||
      `op_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`,
    entity_type: input.entity_type,
    entity_id: input.entity_id,
    op_type: input.op_type || 'upsert',
    client_updated_at: input.client_updated_at || nowIso,
    client_version: input.client_version ?? 1,
    payload: input.payload || {},
    retry_count: 0,
    created_at: nowIso,
  };
  const current = loadPendingSyncQueue(userId);
  const exists = current.some((item) => item.idempotency_key === op.idempotency_key);
  if (!exists) {
    current.push(op);
    savePendingSyncQueue(current, userId);
  }
  emitState(userId);
  return op;
}

export function computeBackoffMs(attempt: number, baseMs = 1200, maxMs = 60000): number {
  const exp = Math.min(maxMs, baseMs * Math.pow(2, Math.max(0, attempt)));
  const jitter = Math.floor(Math.random() * 500);
  return Math.min(maxMs, exp + jitter);
}

export async function probeConnectivity(timeoutMs = 5000): Promise<ConnectivitySnapshot> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    latestConnectivity = {
      status: 'offline',
      latencyMs: null,
      checkedAt: new Date().toISOString(),
      detail: 'Trình duyệt báo ngoại tuyến (navigator.onLine = false)',
    };
    emitState();
    return latestConnectivity;
  }

  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer =
    controller !== null ? window.setTimeout(() => controller.abort(), timeoutMs) : null;
  const start = performance.now();

  try {
    const res = await fetch('/health', {
      method: 'GET',
      cache: 'no-store',
      signal: controller?.signal,
    });
    const latency = Math.round(performance.now() - start);
    if (!res.ok) {
      latestConnectivity = {
        status: 'backend_unavailable',
        latencyMs: latency,
        checkedAt: new Date().toISOString(),
        detail: `Máy chủ phản hồi HTTP ${res.status}`,
      };
    } else if (latency > 1200) {
      latestConnectivity = {
        status: 'slow',
        latencyMs: latency,
        checkedAt: new Date().toISOString(),
        detail: `Kết nối chậm (${latency} ms)`,
      };
    } else {
      latestConnectivity = {
        status: 'online',
        latencyMs: latency,
        checkedAt: new Date().toISOString(),
        detail: `Trực tuyến ổn định (${latency} ms)`,
      };
    }
  } catch {
    latestConnectivity = {
      status:
        typeof navigator !== 'undefined' && navigator.onLine === false
          ? 'offline'
          : 'backend_unavailable',
      latencyMs: null,
      checkedAt: new Date().toISOString(),
      detail: 'Không thể kết nối tới /health của máy chủ',
    };
  } finally {
    if (timer !== null) window.clearTimeout(timer);
  }

  emitState();
  return latestConnectivity;
}

export function getLatestConnectivity(): ConnectivitySnapshot {
  return latestConnectivity;
}

export async function flushSyncQueue(userId?: string | null): Promise<{
  flushed: boolean;
  response: SyncBatchResponse | null;
  remaining: number;
  error?: string;
}> {
  const queue = loadPendingSyncQueue(userId);
  if (queue.length === 0) {
    emitState(userId);
    return { flushed: true, response: null, remaining: 0 };
  }
  if (isFlushing) {
    return { flushed: false, response: null, remaining: queue.length, error: 'sync_in_progress' };
  }

  const conn = await probeConnectivity();
  if (conn.status === 'offline' || conn.status === 'backend_unavailable') {
    scheduleRetryFlush(userId);
    return { flushed: false, response: null, remaining: queue.length, error: conn.status };
  }

  isFlushing = true;
  emitState(userId);

  try {
    const batch = queue.slice(0, 50);
    const res = await apiPost<SyncBatchResponse>('/api/sync/batch', {
      operations: batch.map((op) => ({
        idempotency_key: op.idempotency_key,
        entity_type: op.entity_type,
        entity_id: op.entity_id,
        op_type: op.op_type,
        client_updated_at: op.client_updated_at,
        client_version: op.client_version,
        payload: op.payload,
      })),
    });

    const ackedKeys = new Set(
      (res.results || [])
        .filter((r) => r.status !== 'rejected')
        .map((r) => r.idempotency_key)
    );
    const remainingOps = loadPendingSyncQueue(userId).filter(
      (op) => !ackedKeys.has(op.idempotency_key)
    );
    savePendingSyncQueue(remainingOps, userId);

    latestFlushResult = res;
    backoffAttempt = 0;
    if (retryTimer !== null) {
      window.clearTimeout(retryTimer);
      retryTimer = null;
    }

    emitState(userId);
    if (remainingOps.length > 0) {
      void flushSyncQueue(userId);
    }
    return { flushed: true, response: res, remaining: remainingOps.length };
  } catch (err) {
    const updated = loadPendingSyncQueue(userId).map((op) => ({
      ...op,
      retry_count: (op.retry_count || 0) + 1,
    }));
    savePendingSyncQueue(updated, userId);
    backoffAttempt += 1;
    scheduleRetryFlush(userId);
    emitState(userId);
    return {
      flushed: false,
      response: null,
      remaining: updated.length,
      error: err instanceof Error ? err.message : 'sync_failed',
    };
  } finally {
    isFlushing = false;
    emitState(userId);
  }
}

function scheduleRetryFlush(userId?: string | null): void {
  if (typeof window === 'undefined') return;
  if (retryTimer !== null) {
    window.clearTimeout(retryTimer);
  }
  const delay = computeBackoffMs(backoffAttempt);
  retryTimer = window.setTimeout(() => {
    retryTimer = null;
    if (getPendingSyncCount(userId) > 0) {
      void flushSyncQueue(userId);
    }
  }, delay);
}

export function startOfflineSyncController(userId?: string | null): () => void {
  if (typeof window === 'undefined') return () => {};

  const onOnline = () => {
    backoffAttempt = 0;
    void probeConnectivity().then((snap) => {
      if (snap.status === 'online' || snap.status === 'slow') {
        void flushSyncQueue(userId);
      }
    });
  };
  const onOffline = () => {
    latestConnectivity = {
      status: 'offline',
      latencyMs: null,
      checkedAt: new Date().toISOString(),
      detail: 'Thiết bị mất kết nối mạng',
    };
    emitState(userId);
  };

  window.addEventListener('online', onOnline);
  window.addEventListener('offline', onOffline);

  void probeConnectivity().then((snap) => {
    if ((snap.status === 'online' || snap.status === 'slow') && getPendingSyncCount(userId) > 0) {
      void flushSyncQueue(userId);
    }
  });

  const intervalId = window.setInterval(() => {
    void probeConnectivity().then((snap) => {
      if ((snap.status === 'online' || snap.status === 'slow') && getPendingSyncCount(userId) > 0) {
        void flushSyncQueue(userId);
      }
    });
  }, 45000);

  return () => {
    window.removeEventListener('online', onOnline);
    window.removeEventListener('offline', onOffline);
    window.clearInterval(intervalId);
    if (retryTimer !== null) {
      window.clearTimeout(retryTimer);
      retryTimer = null;
    }
  };
}

export async function computeSha256Hex(textOrBytes: string | Uint8Array): Promise<string> {
  const bytes =
    typeof textOrBytes === 'string' ? new TextEncoder().encode(textOrBytes) : textOrBytes;

  if (typeof crypto !== 'undefined' && crypto.subtle) {
    const bufferCopy = new Uint8Array(bytes.byteLength);
    bufferCopy.set(bytes);
    const digest = await crypto.subtle.digest('SHA-256', bufferCopy.buffer);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  }

  throw new Error('WebCrypto SHA-256 unavailable in this environment');
}

export function listDownloadedOfflinePacks(userId?: string | null): DownloadedOfflinePackRecord[] {
  try {
    const raw = window.localStorage.getItem(getOfflineDownloadsIndexKey(userId));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as DownloadedOfflinePackRecord[]) : [];
  } catch {
    return [];
  }
}

function saveDownloadedOfflinePacksIndex(
  records: DownloadedOfflinePackRecord[],
  userId?: string | null
): void {
  try {
    window.localStorage.setItem(getOfflineDownloadsIndexKey(userId), JSON.stringify(records));
  } catch {
    // ignore
  }
}

export async function fetchAvailableOfflinePacks(): Promise<{
  packs: OfflinePackSummary[];
  offlineFallback: boolean;
}> {
  try {
    const res = await apiGet<{ packs?: OfflinePackSummary[] } | OfflinePackSummary[]>(
      '/api/offline/packs'
    );
    const packs = Array.isArray(res) ? res : Array.isArray(res?.packs) ? res.packs : [];
    return { packs, offlineFallback: false };
  } catch {
    return { packs: [], offlineFallback: true };
  }
}

function canonicalPythonJsonDumps(val: unknown): string {
  if (val === null || typeof val !== 'object') {
    return JSON.stringify(val);
  }
  if (Array.isArray(val)) {
    return `[${val.map((item) => canonicalPythonJsonDumps(item)).join(', ')}]`;
  }
  const obj = val as Record<string, unknown>;
  const keys = Object.keys(obj).sort();
  return `{${keys
    .filter((k) => obj[k] !== undefined)
    .map((k) => `${JSON.stringify(k)}: ${canonicalPythonJsonDumps(obj[k])}`)
    .join(', ')}}`;
}

export async function downloadAndVerifyOfflinePack(
  pack: OfflinePackSummary,
  userId?: string | null
): Promise<DownloadedOfflinePackRecord> {
  const res = await fetch(`/api/offline/packs/${encodeURIComponent(pack.pack_id)}`, {
    method: 'GET',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Không thể tải gói ngoại tuyến (HTTP ${res.status}).`);
  }

  const rawText = await res.text();
  const rawBytes = new TextEncoder().encode(rawText);
  const actualSha256 = await computeSha256Hex(rawBytes);

  let expectedSha = (pack.sha256 || '').trim().toLowerCase();
  let packObject: Record<string, unknown> | null = null;
  try {
    const parsed = JSON.parse(rawText) as Record<string, unknown>;
    packObject =
      parsed && typeof parsed.pack === 'object' && parsed.pack !== null
        ? (parsed.pack as Record<string, unknown>)
        : parsed;
    if (!expectedSha && packObject && typeof packObject.sha256 === 'string') {
      expectedSha = packObject.sha256.trim().toLowerCase();
    }
  } catch {
    packObject = null;
  }

  let verifiedHash = actualSha256;
  if (expectedSha && actualSha256 !== expectedSha) {
    let matched = false;
    if (packObject) {
      // Match offline_pack_engine.py canonical SHA-256 over core payload fields
      const coreCopy: Record<string, unknown> = { ...packObject };
      delete coreCopy.sha256;
      delete coreCopy.size_bytes;
      delete coreCopy.offline_ready;
      const canonicalCoreSha = await computeSha256Hex(canonicalPythonJsonDumps(coreCopy));
      if (canonicalCoreSha === expectedSha) {
        matched = true;
        verifiedHash = canonicalCoreSha;
      } else if (packObject.items !== undefined) {
        const innerSha = await computeSha256Hex(JSON.stringify(packObject.items));
        if (innerSha === expectedSha) {
          matched = true;
          verifiedHash = innerSha;
        }
      }
    }
    if (!matched) {
      throw new Error(
        `Kiểm tra toàn vẹn SHA-256 thất bại cho gói ${pack.pack_id} (khác mã băm).`
      );
    }
  }

  // Save in protected USER_OFFLINE_DOWNLOADS localStorage key + dedicated CacheStorage namespace
  const dataKey = getOfflinePackDataKey(pack.pack_id, userId);
  try {
    window.localStorage.setItem(dataKey, rawText);
  } catch {
    // Fallback purely to CacheStorage if localStorage quota is tight
  }

  if (typeof window !== 'undefined' && 'caches' in window) {
    try {
      const cache = await window.caches.open(OFFLINE_CACHE_NAME);
      await cache.put(
        `/offline-packs/${encodeURIComponent(resolveSyncUserId(userId))}/${encodeURIComponent(pack.pack_id)}.json`,
        new Response(rawText, {
          headers: {
            'Content-Type': 'application/json',
            'X-Zopa-Storage-Category': 'USER_OFFLINE_DOWNLOADS',
            'X-Zopa-Sha256': verifiedHash,
          },
        })
      );
    } catch {
      // CacheStorage optional
    }
  }

  const record: DownloadedOfflinePackRecord = {
    pack_id: pack.pack_id,
    title: pack.title_vi || pack.title,
    size_bytes: rawBytes.byteLength || pack.size_bytes,
    sha256: expectedSha || verifiedHash,
    verified_sha256: true,
    downloaded_at: new Date().toISOString(),
    version: pack.version || '2.1.0',
    storage_category: 'USER_OFFLINE_DOWNLOADS',
    item_count:
      pack.item_count ??
      (Array.isArray(packObject?.items) ? packObject.items.length : 0),
  };

  const existing = listDownloadedOfflinePacks(userId).filter((r) => r.pack_id !== pack.pack_id);
  existing.unshift(record);
  saveDownloadedOfflinePacksIndex(existing, userId);
  return record;
}

export async function removeDownloadedOfflinePack(
  packId: string,
  userId?: string | null
): Promise<void> {
  const next = listDownloadedOfflinePacks(userId).filter((r) => r.pack_id !== packId);
  saveDownloadedOfflinePacksIndex(next, userId);
  try {
    window.localStorage.removeItem(getOfflinePackDataKey(packId, userId));
  } catch {
    // ignore
  }
  if (typeof window !== 'undefined' && 'caches' in window) {
    try {
      const cache = await window.caches.open(OFFLINE_CACHE_NAME);
      await cache.delete(
        `/offline-packs/${encodeURIComponent(resolveSyncUserId(userId))}/${encodeURIComponent(packId)}.json`
      );
    } catch {
      // ignore
    }
  }
}
