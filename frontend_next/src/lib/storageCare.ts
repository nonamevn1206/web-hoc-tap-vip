/**
 * Zopalish Automatic Storage Care (Browser / Web Portal)
 *
 * Implements strict 9-category storage classification with PRESERVE-by-default
 * semantics for any unknown key, cache, or IndexedDB store.
 *
 * Only explicit allowlisted disposable namespaces may be pruned:
 *   - CacheStorage: zopa-cache-temp-v1, zopa-cache-images-v1, zopa-cache-audio-v1,
 *                   zopa-cache-media-v1, and obsolete zopalish-aurora-v* / zopalish-next-v*
 *   - localStorage/sessionStorage: expired zopa_tmp_* entries ONLY
 *
 * Coordinates multi-tab safety via BroadcastChannel('zopa-storage-care-lock').
 */

export type StorageCategoryId =
  | 'PERSISTENT_USER_DATA'
  | 'PENDING_SYNC_DATA'
  | 'USER_SAVED_MEDIA'
  | 'USER_OFFLINE_DOWNLOADS'
  | 'SHARED_EDUCATIONAL_RESOURCES'
  | 'REBUILDABLE_CACHE'
  | 'TEMPORARY_FILES'
  | 'OBSOLETE_BUILD_CACHE'
  | 'RECOVERY_BACKUPS';

export type StorageDisposition = 'PRESERVE' | 'DISPOSABLE';

export interface StorageCategoryMeta {
  id: StorageCategoryId;
  labelVi: string;
  descriptionVi: string;
  disposition: StorageDisposition;
  selectableForCleanup: boolean;
}

export const STORAGE_CATEGORIES: Record<StorageCategoryId, StorageCategoryMeta> = {
  PERSISTENT_USER_DATA: {
    id: 'PERSISTENT_USER_DATA',
    labelVi: 'Dữ liệu học tập & tài khoản',
    descriptionVi:
      'Phiên đăng nhập, hồ sơ, bài thi, kết quả xếp lớp, thẻ SRS, ghi chú, tiến trình Zopa.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
  PENDING_SYNC_DATA: {
    id: 'PENDING_SYNC_DATA',
    labelVi: 'Dữ liệu chờ đồng bộ',
    descriptionVi: 'Hàng đợi đồng bộ ngoại tuyến (zopa_pending_sync_*) chưa đẩy lên máy chủ.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
  USER_SAVED_MEDIA: {
    id: 'USER_SAVED_MEDIA',
    labelVi: 'Media cá nhân đã lưu',
    descriptionVi: 'Bản ghi âm luyện nói, ảnh tải lên và tài nguyên người học tự đánh dấu lưu.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
  USER_OFFLINE_DOWNLOADS: {
    id: 'USER_OFFLINE_DOWNLOADS',
    labelVi: 'Gói tải ngoại tuyến của người học',
    descriptionVi: 'Bộ đề và bài học người học chủ động tải để dùng khi mất mạng.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
  SHARED_EDUCATIONAL_RESOURCES: {
    id: 'SHARED_EDUCATIONAL_RESOURCES',
    labelVi: 'Tài nguyên học thuật dùng chung',
    descriptionVi: 'Từ điển, bảng IPA, bộ âm thanh chuẩn và tài nguyên giáo trình cốt lõi.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
  REBUILDABLE_CACHE: {
    id: 'REBUILDABLE_CACHE',
    labelVi: 'Bộ nhớ đệm có thể tải lại',
    descriptionVi:
      'Cache ảnh/âm thanh/media dùng tạm trong zopa-cache-images-v1, zopa-cache-audio-v1, zopa-cache-media-v1.',
    disposition: 'DISPOSABLE',
    selectableForCleanup: true,
  },
  TEMPORARY_FILES: {
    id: 'TEMPORARY_FILES',
    labelVi: 'Tệp tạm hết hạn',
    descriptionVi:
      'Mục zopa_tmp_* quá hạn TTL (24 giờ) và zopa-cache-temp-v1 có thể tạo lại tức thì.',
    disposition: 'DISPOSABLE',
    selectableForCleanup: true,
  },
  OBSOLETE_BUILD_CACHE: {
    id: 'OBSOLETE_BUILD_CACHE',
    labelVi: 'Cache phiên bản cũ',
    descriptionVi: 'Service Worker cache zopalish-aurora-v* / zopalish-next-v* đã lỗi thời.',
    disposition: 'DISPOSABLE',
    selectableForCleanup: true,
  },
  RECOVERY_BACKUPS: {
    id: 'RECOVERY_BACKUPS',
    labelVi: 'Bản sao lưu khôi phục',
    descriptionVi: 'Bản chụp trạng thái khôi phục và dữ liệu bảo toàn chống mất bài thi.',
    disposition: 'PRESERVE',
    selectableForCleanup: false,
  },
};

export const DISPOSABLE_CATEGORIES: StorageCategoryId[] = [
  'REBUILDABLE_CACHE',
  'TEMPORARY_FILES',
  'OBSOLETE_BUILD_CACHE',
];

export const ACTIVE_SW_CACHES: readonly string[] = [
  'zopalish-root-v2',
  'zopalish-aurora-v61',
];

export const ALLOWLISTED_DISPOSABLE_CACHES: readonly string[] = [
  'zopa-cache-temp-v1',
  'zopa-cache-images-v1',
  'zopa-cache-audio-v1',
  'zopa-cache-media-v1',
];

export const STORAGE_CARE_APP_VERSION = '2026.12.05-v1';
const STORAGE_CARE_META_KEY = 'zopa_storage_care_meta_v1';
const STORAGE_CARE_POLICY_KEY = 'zopa_storage_care_policy_v1';
const LOCK_CHANNEL_NAME = 'zopa-storage-care-lock';

const PROTECTED_LOCALSTORAGE_EXACT = new Set<string>([
  'zopa_token',
  'zopa_user',
  'token',
  'access_token',
  'refresh_token',
  'zopa_zopa_settings',
  'zopa_companion_settings',
  'zopa_companion_state',
  'zopa_prefs',
  'zopa_theme',
  'zopa_accent',
  'zopa_font_scale',
  'zopa_reduced_motion',
  'zopa_age_profile',
  'zopa_placement_state',
  'zopa_exam_state',
  'zopa_srs_state',
  'zopa_notes_draft',
  STORAGE_CARE_META_KEY,
  STORAGE_CARE_POLICY_KEY,
]);

const PROTECTED_LOCALSTORAGE_PREFIXES: readonly string[] = [
  'zopa_pending_sync_',
  'zopa_auth_',
  'zopa_user_',
  'zopa_exam_',
  'zopa_placement_',
  'zopa_srs_',
  'zopa_notes_',
  'zopa_companion_',
  'zopa_saved_media_',
  'zopa_offline_',
  'zopa_recovery_',
  'omni_user_',
  'omni_exam_',
];

export interface StorageCarePolicy {
  autoEnabled: boolean;
  browserCapMb: number; // 150 - 300 MB adaptive cap
  tempTtlHours: number; // default 24h
  mediaLruDays: number; // 7 - 30d
  selectedCategories: StorageCategoryId[];
}

export const DEFAULT_STORAGE_CARE_POLICY: StorageCarePolicy = {
  autoEnabled: true,
  browserCapMb: 200,
  tempTtlHours: 24,
  mediaLruDays: 14,
  selectedCategories: ['TEMPORARY_FILES', 'OBSOLETE_BUILD_CACHE', 'REBUILDABLE_CACHE'],
};

export interface BrowserStorageEstimate {
  supported: boolean;
  usageBytes: number | null;
  quotaBytes: number | null;
  usageMb: number | null;
  quotaMb: number | null;
  labelVi: string;
}

export interface StorageScanCandidate {
  id: string;
  source: 'cache_storage' | 'local_storage' | 'session_storage';
  name: string;
  category: StorageCategoryId;
  disposition: StorageDisposition;
  estimatedBytes: number;
  reason: string;
}

export interface CategorySummary {
  category: StorageCategoryId;
  meta: StorageCategoryMeta;
  itemCount: number;
  estimatedBytes: number;
}

export interface StorageCareReport {
  analyzedAt: string;
  dryRun: boolean;
  trigger: 'manual' | 'startup_idle' | 'post_sync' | 'version_update' | 'pressure_threshold';
  lockAcquired: boolean;
  browserEstimate: BrowserStorageEstimate;
  categories: CategorySummary[];
  disposableCandidates: StorageScanCandidate[];
  preservedCount: number;
  deletedCount: number;
  reclaimedBytes: number;
  reclaimedMb: number;
  skippedReason?: string;
}

export interface StorageCareMetaState {
  lastCleanupAt: string | null;
  lastRecoveredBytes: number;
  totalRecoveredBytes: number;
  lastTrigger: string | null;
  lastAppVersion: string | null;
  runsCount: number;
}

const DEFAULT_META_STATE: StorageCareMetaState = {
  lastCleanupAt: null,
  lastRecoveredBytes: 0,
  totalRecoveredBytes: 0,
  lastTrigger: null,
  lastAppVersion: null,
  runsCount: 0,
};

const TAB_ID = `tab_${Math.random().toString(36).slice(2, 10)}_${Date.now()}`;

function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

export function loadStorageCarePolicy(): StorageCarePolicy {
  try {
    const raw = window.localStorage.getItem(STORAGE_CARE_POLICY_KEY);
    if (!raw) return { ...DEFAULT_STORAGE_CARE_POLICY };
    const parsed = JSON.parse(raw) as Partial<StorageCarePolicy>;
    const selected = Array.isArray(parsed.selectedCategories)
      ? parsed.selectedCategories.filter((c): c is StorageCategoryId =>
          DISPOSABLE_CATEGORIES.includes(c as StorageCategoryId)
        )
      : DEFAULT_STORAGE_CARE_POLICY.selectedCategories;
    return {
      autoEnabled: parsed.autoEnabled !== false,
      browserCapMb: clamp(Number(parsed.browserCapMb) || 200, 150, 300),
      tempTtlHours: clamp(Number(parsed.tempTtlHours) || 24, 1, 168),
      mediaLruDays: clamp(Number(parsed.mediaLruDays) || 14, 7, 30),
      selectedCategories: selected.length > 0 ? selected : [...DISPOSABLE_CATEGORIES],
    };
  } catch {
    return { ...DEFAULT_STORAGE_CARE_POLICY };
  }
}

export function saveStorageCarePolicy(patch: Partial<StorageCarePolicy>): StorageCarePolicy {
  const cur = loadStorageCarePolicy();
  const nextSelected = Array.isArray(patch.selectedCategories)
    ? patch.selectedCategories.filter((c) => DISPOSABLE_CATEGORIES.includes(c))
    : cur.selectedCategories;
  const next: StorageCarePolicy = {
    autoEnabled: typeof patch.autoEnabled === 'boolean' ? patch.autoEnabled : cur.autoEnabled,
    browserCapMb: clamp(Number(patch.browserCapMb ?? cur.browserCapMb) || 200, 150, 300),
    tempTtlHours: clamp(Number(patch.tempTtlHours ?? cur.tempTtlHours) || 24, 1, 168),
    mediaLruDays: clamp(Number(patch.mediaLruDays ?? cur.mediaLruDays) || 14, 7, 30),
    selectedCategories: nextSelected,
  };
  try {
    window.localStorage.setItem(STORAGE_CARE_POLICY_KEY, JSON.stringify(next));
  } catch {
    // ignore storage write error
  }
  return next;
}

export function loadStorageCareMeta(): StorageCareMetaState {
  try {
    const raw = window.localStorage.getItem(STORAGE_CARE_META_KEY);
    if (!raw) return { ...DEFAULT_META_STATE };
    const parsed = JSON.parse(raw) as Partial<StorageCareMetaState>;
    return {
      lastCleanupAt: typeof parsed.lastCleanupAt === 'string' ? parsed.lastCleanupAt : null,
      lastRecoveredBytes: Number(parsed.lastRecoveredBytes) || 0,
      totalRecoveredBytes: Number(parsed.totalRecoveredBytes) || 0,
      lastTrigger: typeof parsed.lastTrigger === 'string' ? parsed.lastTrigger : null,
      lastAppVersion: typeof parsed.lastAppVersion === 'string' ? parsed.lastAppVersion : null,
      runsCount: Number(parsed.runsCount) || 0,
    };
  } catch {
    return { ...DEFAULT_META_STATE };
  }
}

function saveStorageCareMeta(meta: StorageCareMetaState): void {
  try {
    window.localStorage.setItem(STORAGE_CARE_META_KEY, JSON.stringify(meta));
  } catch {
    // ignore
  }
}

/**
 * Classify a CacheStorage bucket name into one of the 9 categories.
 * Unknown caches ALWAYS default to PRESERVE.
 */
export function classifyCacheName(cacheName: string): {
  category: StorageCategoryId;
  disposition: StorageDisposition;
  reason: string;
} {
  const name = (cacheName || '').trim();
  if (ACTIVE_SW_CACHES.includes(name)) {
    return {
      category: 'SHARED_EDUCATIONAL_RESOURCES',
      disposition: 'PRESERVE',
      reason: 'Active Service Worker shell cache',
    };
  }
  if (name === 'zopa-cache-temp-v1') {
    return {
      category: 'TEMPORARY_FILES',
      disposition: 'DISPOSABLE',
      reason: 'Allowlisted temporary cache namespace',
    };
  }
  if (
    name === 'zopa-cache-images-v1' ||
    name === 'zopa-cache-audio-v1' ||
    name === 'zopa-cache-media-v1'
  ) {
    return {
      category: 'REBUILDABLE_CACHE',
      disposition: 'DISPOSABLE',
      reason: 'Allowlisted rebuildable media cache',
    };
  }
  if (
    (name.startsWith('zopalish-aurora-v') || name.startsWith('zopalish-next-v')) &&
    !ACTIVE_SW_CACHES.includes(name)
  ) {
    return {
      category: 'OBSOLETE_BUILD_CACHE',
      disposition: 'DISPOSABLE',
      reason: 'Obsolete Service Worker build cache',
    };
  }
  if (name.startsWith('zopa-offline-')) {
    return {
      category: 'USER_OFFLINE_DOWNLOADS',
      disposition: 'PRESERVE',
      reason: 'User offline downloads / OCR language packs (preserved)',
    };
  }
  if (name.startsWith('zopa-saved-media-')) {
    return {
      category: 'USER_SAVED_MEDIA',
      disposition: 'PRESERVE',
      reason: 'User saved media (preserved)',
    };
  }
  return {
    category: 'PERSISTENT_USER_DATA',
    disposition: 'PRESERVE',
    reason: 'Unknown cache name defaults to PRESERVE',
  };
}

/**
 * Classify a localStorage / sessionStorage key.
 * Only expired `zopa_tmp_*` entries are disposable; everything else defaults to PRESERVE.
 */
export function classifyWebStorageKey(
  key: string,
  rawValue: string | null,
  tempTtlHours: number,
  nowMs: number = Date.now()
): {
  category: StorageCategoryId;
  disposition: StorageDisposition;
  expired: boolean;
  reason: string;
} {
  const k = (key || '').trim();
  if (!k) {
    return {
      category: 'PERSISTENT_USER_DATA',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'Empty key preserved',
    };
  }
  if (k.startsWith('zopa_pending_sync_')) {
    return {
      category: 'PENDING_SYNC_DATA',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'Pending sync queue must never be deleted',
    };
  }
  if (k.startsWith('zopa_saved_media_')) {
    return {
      category: 'USER_SAVED_MEDIA',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'User saved media key',
    };
  }
  if (k.startsWith('zopa_offline_')) {
    return {
      category: 'USER_OFFLINE_DOWNLOADS',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'User offline downloads key',
    };
  }
  if (k.startsWith('zopa_recovery_')) {
    return {
      category: 'RECOVERY_BACKUPS',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'Recovery backup key',
    };
  }
  if (
    PROTECTED_LOCALSTORAGE_EXACT.has(k) ||
    PROTECTED_LOCALSTORAGE_PREFIXES.some((p) => k.startsWith(p))
  ) {
    return {
      category: 'PERSISTENT_USER_DATA',
      disposition: 'PRESERVE',
      expired: false,
      reason: 'Protected auth/exam/SRS/notes/Zopa key',
    };
  }
  if (k.startsWith('zopa_tmp_')) {
    const ttlMs = Math.max(1, tempTtlHours) * 3600 * 1000;
    let ts = 0;
    if (rawValue) {
      try {
        const parsed = JSON.parse(rawValue) as { expiresAt?: number; createdAt?: number; ts?: number };
        if (typeof parsed.expiresAt === 'number') {
          const isExpired = nowMs >= parsed.expiresAt;
          return {
            category: 'TEMPORARY_FILES',
            disposition: isExpired ? 'DISPOSABLE' : 'PRESERVE',
            expired: isExpired,
            reason: isExpired
              ? 'Expired zopa_tmp_* entry'
              : 'Active zopa_tmp_* entry within TTL',
          };
        }
        ts = Number(parsed.createdAt ?? parsed.ts ?? 0) || 0;
      } catch {
        ts = 0;
      }
    }
    // If no timestamp inside JSON, consider disposable only if no active session dependency
    // or wait for TTL if timestamp is present; entries without timestamp older than 24h are safe to clean on manual/TTL.
    const isExpired = ts === 0 ? true : nowMs - ts >= ttlMs;
    return {
      category: 'TEMPORARY_FILES',
      disposition: isExpired ? 'DISPOSABLE' : 'PRESERVE',
      expired: isExpired,
      reason: isExpired
        ? 'Expired temporary zopa_tmp_* entry'
        : 'Unexpired temporary zopa_tmp_* entry',
    };
  }

  return {
    category: 'PERSISTENT_USER_DATA',
    disposition: 'PRESERVE',
    expired: false,
    reason: 'Unknown key defaults strictly to PRESERVE',
  };
}

export async function getBrowserStorageEstimate(): Promise<BrowserStorageEstimate> {
  if (typeof navigator === 'undefined' || !navigator.storage?.estimate) {
    return {
      supported: false,
      usageBytes: null,
      quotaBytes: null,
      usageMb: null,
      quotaMb: null,
      labelVi: 'Trình duyệt không hỗ trợ ước tính dung lượng (ước tính từ trình duyệt không khả dụng)',
    };
  }
  try {
    const est = await navigator.storage.estimate();
    const usageBytes = typeof est.usage === 'number' ? est.usage : null;
    const quotaBytes = typeof est.quota === 'number' ? est.quota : null;
    return {
      supported: true,
      usageBytes,
      quotaBytes,
      usageMb: usageBytes !== null ? Number((usageBytes / (1024 * 1024)).toFixed(2)) : null,
      quotaMb: quotaBytes !== null ? Number((quotaBytes / (1024 * 1024)).toFixed(2)) : null,
      labelVi: 'Số liệu ước tính từ trình duyệt (navigator.storage.estimate)',
    };
  } catch {
    return {
      supported: false,
      usageBytes: null,
      quotaBytes: null,
      usageMb: null,
      quotaMb: null,
      labelVi: 'Không đọc được ước tính từ trình duyệt',
    };
  }
}

async function acquireTabBroadcastLock(timeoutMs = 180): Promise<{
  acquired: boolean;
  release: () => void;
}> {
  if (typeof BroadcastChannel === 'undefined') {
    return { acquired: true, release: () => {} };
  }
  const channel = new BroadcastChannel(LOCK_CHANNEL_NAME);
  let blockedByOtherTab = false;
  const onMessage = (ev: MessageEvent) => {
    const data = ev.data as { type?: string; tabId?: string } | null;
    if (!data || data.tabId === TAB_ID) return;
    if (data.type === 'LOCK_ACTIVE' || data.type === 'LOCK_DENY') {
      blockedByOtherTab = true;
    } else if (data.type === 'LOCK_PING') {
      // Another tab is checking; we aren't holding it yet unless acquired
    }
  };
  channel.addEventListener('message', onMessage);
  channel.postMessage({ type: 'LOCK_PING', tabId: TAB_ID, ts: Date.now() });

  await new Promise((r) => window.setTimeout(r, timeoutMs));

  if (blockedByOtherTab) {
    channel.removeEventListener('message', onMessage);
    channel.close();
    return { acquired: false, release: () => {} };
  }

  channel.postMessage({ type: 'LOCK_ACTIVE', tabId: TAB_ID, ts: Date.now() });
  return {
    acquired: true,
    release: () => {
      try {
        channel.postMessage({ type: 'LOCK_RELEASE', tabId: TAB_ID, ts: Date.now() });
        channel.removeEventListener('message', onMessage);
        channel.close();
      } catch {
        // ignore
      }
    },
  };
}

async function estimateCacheBytes(cacheName: string): Promise<number> {
  if (typeof caches === 'undefined') return 0;
  try {
    const cache = await caches.open(cacheName);
    const reqs = await cache.keys();
    let total = 0;
    const sample = reqs.slice(0, 60);
    for (const req of sample) {
      const resp = await cache.match(req);
      if (!resp) continue;
      const cl = Number(resp.headers.get('content-length') || 0);
      if (cl > 0) {
        total += cl;
      } else {
        total += 4096;
      }
    }
    if (reqs.length > sample.length && sample.length > 0) {
      total = Math.round((total / sample.length) * reqs.length);
    }
    return total;
  } catch {
    return 0;
  }
}

function estimateStringBytes(val: string | null): number {
  if (!val) return 0;
  return val.length * 2;
}

export async function analyzeAndCleanStorage(options?: {
  dryRun?: boolean;
  categories?: StorageCategoryId[];
  trigger?: StorageCareReport['trigger'];
}): Promise<StorageCareReport> {
  const dryRun = options?.dryRun !== false;
  const trigger = options?.trigger || 'manual';
  const policy = loadStorageCarePolicy();
  const allowedCats = new Set<StorageCategoryId>(
    (options?.categories && options.categories.length > 0
      ? options.categories
      : policy.selectedCategories
    ).filter((c) => DISPOSABLE_CATEGORIES.includes(c))
  );

  const browserEstimate = await getBrowserStorageEstimate();
  const counts: Record<StorageCategoryId, { count: number; bytes: number }> = {
    PERSISTENT_USER_DATA: { count: 0, bytes: 0 },
    PENDING_SYNC_DATA: { count: 0, bytes: 0 },
    USER_SAVED_MEDIA: { count: 0, bytes: 0 },
    USER_OFFLINE_DOWNLOADS: { count: 0, bytes: 0 },
    SHARED_EDUCATIONAL_RESOURCES: { count: 0, bytes: 0 },
    REBUILDABLE_CACHE: { count: 0, bytes: 0 },
    TEMPORARY_FILES: { count: 0, bytes: 0 },
    OBSOLETE_BUILD_CACHE: { count: 0, bytes: 0 },
    RECOVERY_BACKUPS: { count: 0, bytes: 0 },
  };

  const candidates: StorageScanCandidate[] = [];
  let preservedCount = 0;

  // 1. Scan localStorage safely
  if (typeof window !== 'undefined' && window.localStorage) {
    const keys: string[] = [];
    for (let i = 0; i < window.localStorage.length; i++) {
      const k = window.localStorage.key(i);
      if (k) keys.push(k);
    }
    for (const key of keys) {
      const val = window.localStorage.getItem(key);
      const cls = classifyWebStorageKey(key, val, policy.tempTtlHours);
      const sz = estimateStringBytes(key) + estimateStringBytes(val);
      counts[cls.category].count += 1;
      counts[cls.category].bytes += sz;
      if (cls.disposition === 'DISPOSABLE' && allowedCats.has(cls.category)) {
        candidates.push({
          id: `ls:${key}`,
          source: 'local_storage',
          name: key,
          category: cls.category,
          disposition: 'DISPOSABLE',
          estimatedBytes: sz,
          reason: cls.reason,
        });
      } else {
        preservedCount += 1;
      }
    }
  }

  // 2. Scan sessionStorage safely (only zopa_tmp_*)
  if (typeof window !== 'undefined' && window.sessionStorage) {
    const keys: string[] = [];
    for (let i = 0; i < window.sessionStorage.length; i++) {
      const k = window.sessionStorage.key(i);
      if (k) keys.push(k);
    }
    for (const key of keys) {
      const val = window.sessionStorage.getItem(key);
      const cls = classifyWebStorageKey(key, val, policy.tempTtlHours);
      const sz = estimateStringBytes(key) + estimateStringBytes(val);
      counts[cls.category].count += 1;
      counts[cls.category].bytes += sz;
      if (cls.disposition === 'DISPOSABLE' && allowedCats.has(cls.category)) {
        candidates.push({
          id: `ss:${key}`,
          source: 'session_storage',
          name: key,
          category: cls.category,
          disposition: 'DISPOSABLE',
          estimatedBytes: sz,
          reason: cls.reason,
        });
      } else {
        preservedCount += 1;
      }
    }
  }

  // 3. Scan CacheStorage safely
  if (typeof caches !== 'undefined') {
    try {
      const cacheNames = await caches.keys();
      for (const name of cacheNames) {
        const cls = classifyCacheName(name);
        const bytes = await estimateCacheBytes(name);
        counts[cls.category].count += 1;
        counts[cls.category].bytes += bytes;
        const isAllowlistedCache =
          ALLOWLISTED_DISPOSABLE_CACHES.includes(name) ||
          cls.category === 'OBSOLETE_BUILD_CACHE';
        if (
          cls.disposition === 'DISPOSABLE' &&
          isAllowlistedCache &&
          allowedCats.has(cls.category)
        ) {
          candidates.push({
            id: `cs:${name}`,
            source: 'cache_storage',
            name,
            category: cls.category,
            disposition: 'DISPOSABLE',
            estimatedBytes: bytes,
            reason: cls.reason,
          });
        } else {
          preservedCount += 1;
        }
      }
    } catch {
      // CacheStorage unavailable in private browsing or test env
    }
  }

  const categorySummaries: CategorySummary[] = (
    Object.keys(STORAGE_CATEGORIES) as StorageCategoryId[]
  ).map((cat) => ({
    category: cat,
    meta: STORAGE_CATEGORIES[cat],
    itemCount: counts[cat].count,
    estimatedBytes: counts[cat].bytes,
  }));

  if (dryRun) {
    const reclaimable = candidates.reduce((sum, c) => sum + c.estimatedBytes, 0);
    return {
      analyzedAt: new Date().toISOString(),
      dryRun: true,
      trigger,
      lockAcquired: true,
      browserEstimate,
      categories: categorySummaries,
      disposableCandidates: candidates,
      preservedCount,
      deletedCount: 0,
      reclaimedBytes: reclaimable,
      reclaimedMb: Number((reclaimable / (1024 * 1024)).toFixed(3)),
    };
  }

  // Execute safe cleanup with BroadcastChannel multi-tab lock
  const lock = await acquireTabBroadcastLock();
  if (!lock.acquired) {
    return {
      analyzedAt: new Date().toISOString(),
      dryRun: false,
      trigger,
      lockAcquired: false,
      browserEstimate,
      categories: categorySummaries,
      disposableCandidates: candidates,
      preservedCount,
      deletedCount: 0,
      reclaimedBytes: 0,
      reclaimedMb: 0,
      skippedReason: 'Một tab Zopalish khác đang sử dụng khóa dọn dẹp (BroadcastChannel lock).',
    };
  }

  let deletedCount = 0;
  let reclaimedBytes = 0;
  try {
    for (const item of candidates) {
      // Double-check strict safety guard before deletion
      if (item.disposition !== 'DISPOSABLE') continue;
      if (item.source === 'local_storage') {
        if (!item.name.startsWith('zopa_tmp_')) continue;
        window.localStorage.removeItem(item.name);
        deletedCount += 1;
        reclaimedBytes += item.estimatedBytes;
      } else if (item.source === 'session_storage') {
        if (!item.name.startsWith('zopa_tmp_')) continue;
        window.sessionStorage.removeItem(item.name);
        deletedCount += 1;
        reclaimedBytes += item.estimatedBytes;
      } else if (item.source === 'cache_storage' && typeof caches !== 'undefined') {
        const cls = classifyCacheName(item.name);
        if (cls.disposition !== 'DISPOSABLE') continue;
        if (ACTIVE_SW_CACHES.includes(item.name)) continue;
        const ok = await caches.delete(item.name);
        if (ok) {
          deletedCount += 1;
          reclaimedBytes += item.estimatedBytes;
        }
      }
    }

    const prevMeta = loadStorageCareMeta();
    saveStorageCareMeta({
      lastCleanupAt: new Date().toISOString(),
      lastRecoveredBytes: reclaimedBytes,
      totalRecoveredBytes: prevMeta.totalRecoveredBytes + reclaimedBytes,
      lastTrigger: trigger,
      lastAppVersion: STORAGE_CARE_APP_VERSION,
      runsCount: prevMeta.runsCount + 1,
    });
  } finally {
    lock.release();
  }

  return {
    analyzedAt: new Date().toISOString(),
    dryRun: false,
    trigger,
    lockAcquired: true,
    browserEstimate: await getBrowserStorageEstimate(),
    categories: categorySummaries,
    disposableCandidates: candidates,
    preservedCount,
    deletedCount,
    reclaimedBytes,
    reclaimedMb: Number((reclaimedBytes / (1024 * 1024)).toFixed(3)),
  };
}

let autoCareInitialized = false;

export function initAutomaticStorageCare(): () => void {
  if (typeof window === 'undefined' || autoCareInitialized) {
    return () => {};
  }
  autoCareInitialized = true;

  const runIfEnabled = async (
    trigger: StorageCareReport['trigger'],
    onlyIfPressureOrVersion = false
  ) => {
    const policy = loadStorageCarePolicy();
    if (!policy.autoEnabled) return;

    if (onlyIfPressureOrVersion) {
      const meta = loadStorageCareMeta();
      const versionChanged = meta.lastAppVersion !== STORAGE_CARE_APP_VERSION;
      const est = await getBrowserStorageEstimate();
      const overCap = est.usageMb !== null && est.usageMb >= policy.browserCapMb;
      if (!versionChanged && !overCap) {
        await analyzeAndCleanStorage({
          dryRun: false,
          categories: ['TEMPORARY_FILES', 'OBSOLETE_BUILD_CACHE'],
          trigger,
        });
        return;
      }
      await analyzeAndCleanStorage({
        dryRun: false,
        trigger: versionChanged ? 'version_update' : 'pressure_threshold',
      });
      return;
    }

    await analyzeAndCleanStorage({ dryRun: false, trigger });
  };

  // Startup idle trigger (requestIdleCallback or 4s timer)
  let idleTimer: number | null = null;
  const win = window as unknown as {
    requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number;
    cancelIdleCallback?: (id: number) => void;
  };
  let idleHandle: number | null = null;

  if (typeof win.requestIdleCallback === 'function') {
    idleHandle = win.requestIdleCallback(
      () => {
        void runIfEnabled('startup_idle', true);
      },
      { timeout: 4000 }
    );
  } else {
    idleTimer = window.setTimeout(() => {
      void runIfEnabled('startup_idle', true);
    }, 4000);
  }

  const onSyncCompleted = () => {
    void runIfEnabled('post_sync', false);
  };

  window.addEventListener('zopa:sync-completed', onSyncCompleted);
  window.addEventListener('zopa:companion-state-updated', onSyncCompleted);

  return () => {
    if (idleTimer !== null) window.clearTimeout(idleTimer);
    if (idleHandle !== null && typeof win.cancelIdleCallback === 'function') {
      win.cancelIdleCallback(idleHandle);
    }
    window.removeEventListener('zopa:sync-completed', onSyncCompleted);
    window.removeEventListener('zopa:companion-state-updated', onSyncCompleted);
    autoCareInitialized = false;
  };
}
