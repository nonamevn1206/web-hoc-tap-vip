import { apiGet, apiPost, getAuthToken, getCachedAuthUser, tryRefreshSession } from './api';

export type WritingStudioMode = 'template' | 'guided' | 'independent' | 'exam';

export interface WritingDraftRecord {
  key: string; // `${scope}:${ownerId}:${exam_id}:${attempt_id}`
  scope: 'guest' | 'user';
  owner_id: string;
  exam_id: string;
  attempt_id: string;
  template_id: string;
  mode: WritingStudioMode;
  revision: number;
  server_revision: number;
  paragraphs: Record<string, string>;
  notes_text: string;
  word_count: number;
  timer_deadline_ms: number;
  idempotency_key: string;
  updated_at: string;
  dirty: boolean;
}

export interface DraftSyncResult {
  status: 'saved_local' | 'synced' | 'queued_offline' | 'conflict' | 'error';
  serverDraft?: Partial<WritingDraftRecord>;
  draft: WritingDraftRecord;
  message?: string;
}

const IDB_NAME = 'zopa_writing_studio_idb_v1';
const IDB_VERSION = 1;
const STORE_DRAFTS = 'drafts';
const LS_FALLBACK_KEY = 'zopa_writing_drafts_fallback_v26_3';

export function resolveCurrentDraftOwner(): { scope: 'guest' | 'user'; ownerId: string } {
  const tok = getAuthToken();
  const user = getCachedAuthUser<{ id?: string; username?: string }>();
  if (tok && user?.id && !String(user.id).startsWith('g_')) {
    return { scope: 'user', ownerId: String(user.id) };
  }
  return { scope: 'guest', ownerId: 'anon' };
}

export function buildDraftKey(scope: 'guest' | 'user', ownerId: string, examId: string, attemptId = 'default'): string {
  return `${scope}:${ownerId}:${examId}:${attemptId}`;
}

export function countUserWords(paragraphs: Record<string, string>): number {
  const text = Object.values(paragraphs || {}).join(' ');
  const matches = text.match(/[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*/g);
  return matches ? matches.length : 0;
}

function openDraftDb(): Promise<IDBDatabase | null> {
  if (typeof window === 'undefined' || !('indexedDB' in window)) {
    return Promise.resolve(null);
  }
  return new Promise((resolve) => {
    try {
      const req = window.indexedDB.open(IDB_NAME, IDB_VERSION);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE_DRAFTS)) {
          db.createObjectStore(STORE_DRAFTS, { keyPath: 'key' });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

function readLsMap(): Record<string, WritingDraftRecord> {
  try {
    const raw = localStorage.getItem(LS_FALLBACK_KEY);
    return raw ? (JSON.parse(raw) as Record<string, WritingDraftRecord>) : {};
  } catch {
    return {};
  }
}

function writeLsMap(map: Record<string, WritingDraftRecord>): void {
  try {
    localStorage.setItem(LS_FALLBACK_KEY, JSON.stringify(map));
  } catch {
    // ignore storage quota failure
  }
}

export async function saveDraftLocally(record: WritingDraftRecord): Promise<void> {
  const db = await openDraftDb();
  if (db) {
    await new Promise<void>((resolve) => {
      try {
        const tx = db.transaction(STORE_DRAFTS, 'readwrite');
        tx.objectStore(STORE_DRAFTS).put(record);
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      } catch {
        resolve();
      }
    });
    db.close();
  }
  // Mirror lightweight copy in localStorage so fast sync reads remain resilient even if IDB lags on unload
  const ls = readLsMap();
  ls[record.key] = record;
  writeLsMap(ls);
}

export async function loadDraftLocally(
  examId: string,
  attemptId = 'default'
): Promise<WritingDraftRecord | null> {
  const { scope, ownerId } = resolveCurrentDraftOwner();
  const key = buildDraftKey(scope, ownerId, examId, attemptId);
  const db = await openDraftDb();
  let idbHit: WritingDraftRecord | null = null;
  if (db) {
    idbHit = await new Promise<WritingDraftRecord | null>((resolve) => {
      try {
        const tx = db.transaction(STORE_DRAFTS, 'readonly');
        const req = tx.objectStore(STORE_DRAFTS).get(key);
        req.onsuccess = () => resolve((req.result as WritingDraftRecord) || null);
        req.onerror = () => resolve(null);
      } catch {
        resolve(null);
      }
    });
    db.close();
  }
  const lsHit = readLsMap()[key] || null;
  if (!idbHit) return lsHit;
  if (!lsHit) return idbHit;
  return (lsHit.revision || 0) > (idbHit.revision || 0) ? lsHit : idbHit;
}

export async function deleteDraftLocally(key: string): Promise<void> {
  const db = await openDraftDb();
  if (db) {
    await new Promise<void>((resolve) => {
      try {
        const tx = db.transaction(STORE_DRAFTS, 'readwrite');
        tx.objectStore(STORE_DRAFTS).delete(key);
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      } catch {
        resolve();
      }
    });
    db.close();
  }
  const ls = readLsMap();
  delete ls[key];
  writeLsMap(ls);
}

export async function listGuestDrafts(): Promise<WritingDraftRecord[]> {
  const seen = new Map<string, WritingDraftRecord>();
  const ls = readLsMap();
  Object.values(ls).forEach((d) => {
    if (d && d.scope === 'guest' && d.word_count > 0) seen.set(d.key, d);
  });
  const db = await openDraftDb();
  if (db) {
    const all = await new Promise<WritingDraftRecord[]>((resolve) => {
      try {
        const tx = db.transaction(STORE_DRAFTS, 'readonly');
        const req = tx.objectStore(STORE_DRAFTS).getAll();
        req.onsuccess = () => resolve(Array.isArray(req.result) ? req.result : []);
        req.onerror = () => resolve([]);
      } catch {
        resolve([]);
      }
    });
    db.close();
    all.forEach((d) => {
      if (d && d.scope === 'guest' && d.word_count > 0) {
        const prev = seen.get(d.key);
        if (!prev || d.revision > prev.revision) seen.set(d.key, d);
      }
    });
  }
  return Array.from(seen.values());
}

export async function syncDraftToServer(
  record: WritingDraftRecord,
  forceOverwrite = false
): Promise<DraftSyncResult> {
  await saveDraftLocally(record);
  const token = getAuthToken();
  if (record.scope !== 'user' || !token) {
    return { status: 'saved_local', draft: record };
  }
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { status: 'queued_offline', draft: record };
  }
  const bodyStr = JSON.stringify({
    exam_id: record.exam_id,
    attempt_id: record.attempt_id,
    template_id: record.template_id,
    mode: record.mode,
    expected_revision: record.server_revision || 0,
    force_overwrite: forceOverwrite,
    paragraphs: record.paragraphs,
    notes_text: record.notes_text,
    word_count: record.word_count,
    timer_deadline_ms: record.timer_deadline_ms,
    idempotency_key: record.idempotency_key,
  });
  const sendPut = (tok: string) =>
    fetch('/api/v26/writing/drafts', {
      method: 'PUT',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
      },
      body: bodyStr,
    });
  try {
    let rawResp = await sendPut(token);
    if (rawResp.status === 401) {
      const refreshed = await tryRefreshSession();
      if (refreshed) rawResp = await sendPut(getAuthToken());
    }
    if (rawResp.status !== 200 && rawResp.status !== 409) {
      return { status: 'queued_offline', draft: record, message: `HTTP ${rawResp.status}` };
    }
    const res = (await rawResp.json()) as {
      ok?: boolean;
      conflict?: boolean;
      detail?: string;
      server_draft?: Partial<WritingDraftRecord>;
      draft?: Partial<WritingDraftRecord>;
    };

    if (res?.conflict && res.server_draft) {
      return {
        status: 'conflict',
        draft: record,
        serverDraft: res.server_draft,
        message: res.detail || 'Xung đột phiên bản nháp từ thiết bị/tab khác.',
      };
    }

    if (res?.ok && res.draft) {
      const updated: WritingDraftRecord = {
        ...record,
        server_revision: Number(res.draft.revision || record.server_revision + 1),
        revision: Number(res.draft.revision || record.revision),
        dirty: false,
        updated_at: String(res.draft.updated_at || new Date().toISOString()),
      };
      await saveDraftLocally(updated);
      return { status: 'synced', draft: updated };
    }
    return { status: 'queued_offline', draft: record };
  } catch (err) {
    return {
      status: 'queued_offline',
      draft: record,
      message: err instanceof Error ? err.message : 'Sync deferred',
    };
  }
}

export async function fetchServerDraft(
  examId: string,
  attemptId = 'default'
): Promise<Partial<WritingDraftRecord> | null> {
  if (!getAuthToken()) return null;
  try {
    const res = await apiGet<{ ok?: boolean; draft?: Partial<WritingDraftRecord> | null }>(
      `/api/v26/writing/drafts?exam_id=${encodeURIComponent(examId)}&attempt_id=${encodeURIComponent(attemptId)}`,
      { ttlMs: 0 }
    );
    return res?.draft || null;
  } catch {
    return null;
  }
}

export async function importGuestDraftsToServer(): Promise<number> {
  if (!getAuthToken()) return 0;
  const guests = await listGuestDrafts();
  if (guests.length === 0) return 0;
  const res = await apiPost<{ ok?: boolean; imported?: number }>('/api/v26/writing/drafts/import-guest', {
    drafts: guests.map((g) => ({
      exam_id: g.exam_id,
      attempt_id: g.attempt_id,
      template_id: g.template_id,
      mode: g.mode,
      paragraphs: g.paragraphs,
      notes_text: g.notes_text,
      word_count: g.word_count,
      timer_deadline_ms: g.timer_deadline_ms,
      updated_at: g.updated_at,
    })),
  });
  for (const g of guests) {
    await deleteDraftLocally(g.key);
  }
  return Number(res?.imported || 0);
}
