/**
 * ZopaUpdate Client Engine (V25.2)
 *
 * Manages automatic background OTA manifest checking, smart incremental prefetching,
 * busy-flow protection (exams, active audio/games, OCR uploads, AI chat), startup
 * health confirmation + rollback bridge into native Android & Service Worker.
 */

export interface ZopaUpdatePreferences {
  autoUpdate: boolean;
  wifiOnlyLarge: boolean;
  channel: 'production' | 'staging';
}

export interface ZopaUpdateStatusSnapshot {
  nativeVersion: string;
  nativeVersionCode: number;
  webBundleVersion: string;
  productionVersion: string;
  lastSuccessfulUpdate: string;
  status: 'idle' | 'checking' | 'downloading' | 'staged' | 'up_to_date' | 'rollback' | 'offline' | 'native_required' | 'error';
  detailMessage: string;
  channel: 'production' | 'staging';
  autoUpdate: boolean;
  wifiOnlyLarge: boolean;
  pendingReloadVersion: string | null;
  lastCheckedAt: string;
  isBusy: boolean;
}

export interface OtaManifestResponse {
  bundle_version: string;
  build_id: string;
  bundle_seq: number;
  channel: 'production' | 'staging';
  published_at_utc: string;
  trusted_origin: string;
  min_native_version_code: number;
  recommended_native_version_code: number;
  native_apk_release_url: string;
  sha256_tree: string;
  total_core_bytes: number;
  file_count: number;
  signature: string;
  native_update_required: boolean;
  files?: Array<{ path: string; sha256: string; bytes: number; immutable: boolean }>;
}

const PREFS_KEY = 'zopa_ota_prefs_v1';
const STATE_KEY = 'zopa_ota_state_v1';
const BUNDLE_VERSION = 'ZOPALISH-V25.8.1-20261207';
const OTA_EVENT = 'zopa:ota-status';

const busyReasons = new Set<string>();
const listeners = new Set<(snap: ZopaUpdateStatusSnapshot) => void>();

let initialized = false;
let checkTimer: number | null = null;
let lastKnownGoodVersion = BUNDLE_VERSION;

function readPrefs(): ZopaUpdatePreferences {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (raw) {
      const p = JSON.parse(raw) as Partial<ZopaUpdatePreferences>;
      return {
        autoUpdate: p.autoUpdate !== false,
        wifiOnlyLarge: p.wifiOnlyLarge !== false,
        channel: p.channel === 'staging' ? 'staging' : 'production',
      };
    }
  } catch {
    // ignore storage errors
  }
  return { autoUpdate: true, wifiOnlyLarge: true, channel: 'production' };
}

function readStoredMeta(): { webBundleVersion?: string; lastSuccessfulUpdate?: string; productionVersion?: string } {
  try {
    const raw = localStorage.getItem(STATE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function getNativeBridgeInfo(): { appVersion: string; versionCode: number; bridge: Record<string, (...args: unknown[]) => unknown> | null } {
  if (typeof window === 'undefined') {
    return { appVersion: 'Web PWA', versionCode: 6, bridge: null };
  }
  const bridge = (window as unknown as { OmniAndroidBridge?: Record<string, (...args: unknown[]) => unknown> }).OmniAndroidBridge || null;
  if (bridge && typeof bridge.getPlatformInfo === 'function') {
    try {
      const info = JSON.parse(String(bridge.getPlatformInfo())) as { appVersion?: string; versionCode?: number };
      return {
        appVersion: info.appVersion || '2.4.0',
        versionCode: Number(info.versionCode || 6),
        bridge,
      };
    } catch {
      return { appVersion: '2.4.0', versionCode: 6, bridge };
    }
  }
  return { appVersion: 'Web PWA', versionCode: 6, bridge: null };
}

const storedMeta = typeof localStorage !== 'undefined' ? readStoredMeta() : {};
const initPrefs = typeof localStorage !== 'undefined' ? readPrefs() : { autoUpdate: true, wifiOnlyLarge: true, channel: 'production' as const };
const initNative = getNativeBridgeInfo();

let snapshot: ZopaUpdateStatusSnapshot = {
  nativeVersion: initNative.appVersion,
  nativeVersionCode: initNative.versionCode,
  webBundleVersion: storedMeta.webBundleVersion || BUNDLE_VERSION,
  productionVersion: storedMeta.productionVersion || BUNDLE_VERSION,
  lastSuccessfulUpdate: storedMeta.lastSuccessfulUpdate || 'Đang dùng bản mới nhất',
  status: 'up_to_date',
  detailMessage: 'Tự động cập nhật đang hoạt động.',
  channel: initPrefs.channel,
  autoUpdate: initPrefs.autoUpdate,
  wifiOnlyLarge: initPrefs.wifiOnlyLarge,
  pendingReloadVersion: null,
  lastCheckedAt: '',
  isBusy: false,
};

function emitSnapshot(patch: Partial<ZopaUpdateStatusSnapshot>) {
  snapshot = { ...snapshot, ...patch, isBusy: busyReasons.size > 0 };
  try {
    localStorage.setItem(
      STATE_KEY,
      JSON.stringify({
        webBundleVersion: snapshot.webBundleVersion,
        productionVersion: snapshot.productionVersion,
        lastSuccessfulUpdate: snapshot.lastSuccessfulUpdate,
      })
    );
  } catch {
    // ignore
  }
  listeners.forEach((cb) => cb(snapshot));
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(OTA_EVENT, { detail: snapshot }));
  }
}

export function getOtaSnapshot(): ZopaUpdateStatusSnapshot {
  return snapshot;
}

export function subscribeOtaStatus(cb: (snap: ZopaUpdateStatusSnapshot) => void): () => void {
  listeners.add(cb);
  cb(snapshot);
  return () => {
    listeners.delete(cb);
  };
}

export function setOtaBusy(reasonKey: string, busy: boolean): void {
  if (busy) busyReasons.add(reasonKey);
  else busyReasons.delete(reasonKey);
  emitSnapshot({});
}

export function updateOtaPreferences(patch: Partial<ZopaUpdatePreferences>): ZopaUpdateStatusSnapshot {
  const next: ZopaUpdatePreferences = {
    autoUpdate: patch.autoUpdate ?? snapshot.autoUpdate,
    wifiOnlyLarge: patch.wifiOnlyLarge ?? snapshot.wifiOnlyLarge,
    channel: patch.channel ?? snapshot.channel,
  };
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(next));
  } catch {
    // ignore
  }
  const { bridge } = getNativeBridgeInfo();
  if (bridge && typeof bridge.setOtaPreferences === 'function') {
    try {
      bridge.setOtaPreferences(next.autoUpdate, next.wifiOnlyLarge);
    } catch {
      // ignore
    }
  }
  emitSnapshot(next);
  return snapshot;
}

async function prefetchDeltaInSw(manifest: OtaManifestResponse): Promise<void> {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return;
  try {
    const reg = await navigator.serviceWorker.ready;
    reg.active?.postMessage({
      type: 'ZOPA_OTA_PREFETCH',
      bundleVersion: manifest.bundle_version,
      files: (manifest.files || []).slice(0, 60).map((f) => f.path),
    });
  } catch {
    // ignore SW restriction
  }
}

export async function checkForOtaUpdate(manual = false): Promise<ZopaUpdateStatusSnapshot> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    emitSnapshot({
      status: 'offline',
      detailMessage: 'Đang ngoại tuyến — tiếp tục chạy gói học liệu đã lưu.',
    });
    return snapshot;
  }

  if (!manual && !snapshot.autoUpdate) {
    return snapshot;
  }

  const nat = getNativeBridgeInfo();
  emitSnapshot({
    status: 'checking',
    nativeVersion: nat.appVersion,
    nativeVersionCode: nat.versionCode,
    detailMessage: 'Đang kiểm tra bản cập nhật...',
  });

  try {
    if (nat.bridge && typeof nat.bridge.checkForOtaUpdate === 'function') {
      try {
        nat.bridge.checkForOtaUpdate();
      } catch {
        // continue HTTP check
      }
    }

    const res = await fetch(
      `/api/v25/ota/manifest?channel=${encodeURIComponent(snapshot.channel)}&native_version_code=${nat.versionCode}`,
      { cache: 'no-store' }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const manifest = (await res.json()) as OtaManifestResponse;
    const checkedTs = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });

    if (manifest.native_update_required) {
      emitSnapshot({
        status: 'native_required',
        productionVersion: manifest.bundle_version,
        lastCheckedAt: checkedTs,
        detailMessage: `Cần cập nhật vỏ Android v${manifest.recommended_native_version_code}+ để dùng đầy đủ tính năng.`,
      });
      return snapshot;
    }

    if (manifest.bundle_version !== snapshot.webBundleVersion || manual) {
      const conn = (navigator as unknown as { connection?: { saveData?: boolean; type?: string } }).connection;
      const isCellular = conn?.type === 'cellular';
      if (!manual && snapshot.wifiOnlyLarge && isCellular && manifest.total_core_bytes > 5 * 1024 * 1024) {
        emitSnapshot({
          status: 'idle',
          productionVersion: manifest.bundle_version,
          lastCheckedAt: checkedTs,
          detailMessage: 'Đang chờ Wi-Fi để tải gói cập nhật lớn.',
        });
        return snapshot;
      }

      emitSnapshot({
        status: 'downloading',
        productionVersion: manifest.bundle_version,
        lastCheckedAt: checkedTs,
        detailMessage: `Đang tải nền bản ${manifest.bundle_version}...`,
      });
      await prefetchDeltaInSw(manifest);

      const nowStr = new Date().toLocaleString('vi-VN');
      lastKnownGoodVersion = snapshot.webBundleVersion;
      const updatedDifferent = manifest.bundle_version !== snapshot.webBundleVersion;
      emitSnapshot({
        status: updatedDifferent ? 'staged' : 'up_to_date',
        webBundleVersion: manifest.bundle_version,
        productionVersion: manifest.bundle_version,
        lastSuccessfulUpdate: updatedDifferent ? nowStr : snapshot.lastSuccessfulUpdate,
        pendingReloadVersion: updatedDifferent && busyReasons.size > 0 ? manifest.bundle_version : null,
        lastCheckedAt: checkedTs,
        detailMessage: updatedDifferent
          ? busyReasons.size > 0
            ? `Đã tải xong ${manifest.bundle_version}. Sẽ áp dụng ngay sau khi hoàn tất phiên học hiện tại.`
            : `Đã cập nhật tự động lên ${manifest.bundle_version}.`
          : `Đang dùng phiên bản mới nhất (${manifest.bundle_version}).`,
      });
      return snapshot;
    }

    emitSnapshot({
      status: 'up_to_date',
      productionVersion: manifest.bundle_version,
      lastCheckedAt: checkedTs,
      detailMessage: `Đang dùng phiên bản mới nhất (${manifest.bundle_version}).`,
    });
    return snapshot;
  } catch (err) {
    emitSnapshot({
      status: 'error',
      detailMessage: `Chưa thể kiểm tra máy chủ (${err instanceof Error ? err.message : 'network'}). Giữ nguyên gói ổn định ${lastKnownGoodVersion}.`,
    });
    return snapshot;
  }
}

export function initZopaUpdate(): () => void {
  if (typeof window === 'undefined' || initialized) return () => {};
  initialized = true;

  // Startup health signal for native rollback watchdog
  const healthTimer = window.setTimeout(() => {
    const nat = getNativeBridgeInfo();
    if (nat.bridge && typeof nat.bridge.notifyOtaHealthy === 'function') {
      try {
        nat.bridge.notifyOtaHealthy(snapshot.webBundleVersion);
      } catch {
        // ignore
      }
    }
  }, 1500);

  const onBusyEvent = (ev: Event) => {
    const detail = (ev as CustomEvent<{ key?: string; busy?: boolean }>).detail;
    if (detail?.key) {
      setOtaBusy(detail.key, Boolean(detail.busy));
    }
  };
  const onVisible = () => {
    if (document.visibilityState === 'visible') {
      void checkForOtaUpdate(false);
    }
  };
  const onOnline = () => {
    void checkForOtaUpdate(false);
  };

  window.addEventListener('zopa:ota-busy', onBusyEvent);
  document.addEventListener('visibilitychange', onVisible);
  window.addEventListener('online', onOnline);

  // Periodic background check every 30 minutes (no aggressive battery-draining polling)
  checkTimer = window.setInterval(() => {
    void checkForOtaUpdate(false);
  }, 30 * 60 * 1000);

  // Delayed startup check so initial boot frames stay fast
  const bootCheckTimer = window.setTimeout(() => {
    void checkForOtaUpdate(false);
  }, 4500);

  return () => {
    initialized = false;
    window.clearTimeout(healthTimer);
    window.clearTimeout(bootCheckTimer);
    if (checkTimer !== null) window.clearInterval(checkTimer);
    window.removeEventListener('zopa:ota-busy', onBusyEvent);
    document.removeEventListener('visibilitychange', onVisible);
    window.removeEventListener('online', onOnline);
  };
}
