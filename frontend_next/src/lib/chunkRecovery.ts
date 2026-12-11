const BUILD_CACHE_PREFIXES = ['zopalish-root-', 'zopalish-next-', 'zopalish-aurora-'];
const RECOVER_COOLDOWN_KEY = 'zopa_chunk_recover_ts';
const RECOVER_COOLDOWN_MS = 15_000;

let handlersInstalled = false;

export function isChunkLoadError(err: unknown): boolean {
  if (!err) return false;
  const msg =
    typeof err === 'string'
      ? err
      : err instanceof Error
        ? `${err.name}: ${err.message}`
        : String(err);
  const low = msg.toLowerCase();
  return (
    low.includes('failed to fetch dynamically imported module') ||
    low.includes('importing a module script failed') ||
    low.includes('error loading dynamically imported module') ||
    low.includes('loading chunk') ||
    low.includes('loading css chunk') ||
    low.includes('chunkloaderror') ||
    low.includes('unable to preload css') ||
    (low.includes('failed to fetch') && (low.includes('.js') || low.includes('.css') || low.includes('/app-assets/')))
  );
}

export async function clearBuildCaches(): Promise<void> {
  if (typeof window === 'undefined' || !('caches' in window)) return;
  try {
    const keys = await window.caches.keys();
    await Promise.all(
      keys
        .filter((k) => BUILD_CACHE_PREFIXES.some((prefix) => k.startsWith(prefix)))
        .map((k) => window.caches.delete(k))
    );
  } catch {
    // Ignore cache inspection errors (e.g. private browsing restrictions)
  }
}

async function nudgeServiceWorkerUpdate(): Promise<void> {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return;
  try {
    const regs = await navigator.serviceWorker.getRegistrations();
    await Promise.all(regs.map((r) => r.update().catch(() => {})));
  } catch {
    // Ignore SW update errors
  }
}

export async function recoverFromStaleChunk(_reason = 'chunk-error', force = false): Promise<boolean> {
  if (typeof window === 'undefined') return false;
  try {
    const lastTs = Number(window.sessionStorage.getItem(RECOVER_COOLDOWN_KEY) || '0');
    const now = Date.now();
    if (!force && lastTs > 0 && now - lastTs < RECOVER_COOLDOWN_MS) {
      return false;
    }
    window.sessionStorage.setItem(RECOVER_COOLDOWN_KEY, String(now));
  } catch {
    if (!force) return false;
  }

  await Promise.all([clearBuildCaches(), nudgeServiceWorkerUpdate()]);
  window.location.reload();
  return true;
}

function waitMs(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

export async function loadWithRetry<T>(loader: () => Promise<T>, retries = 2): Promise<T> {
  const backoffs = [350, 1100];
  let lastErr: unknown;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      return await loader();
    } catch (err) {
      lastErr = err;
      if (!isChunkLoadError(err) || attempt === retries) {
        break;
      }
      await waitMs(backoffs[attempt] ?? 1100);
    }
  }

  if (isChunkLoadError(lastErr)) {
    const triggeredReload = await recoverFromStaleChunk('lazy-import');
    if (triggeredReload) {
      return new Promise<T>(() => {});
    }
  }
  throw lastErr;
}

export function installGlobalChunkErrorHandlers(): void {
  if (typeof window === 'undefined' || handlersInstalled) return;
  handlersInstalled = true;

  // Do NOT call event.preventDefault() on vite:preloadError, otherwise Vite's
  // __vitePreload swallows the rejection and resolves `undefined`. Letting it
  // reject lets loadWithRetry retry transiently and lets AppErrorBoundary
  // identify the real ChunkLoadError when cooldown prevents auto-reload.
  window.addEventListener('vite:preloadError', () => {});

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.addEventListener('message', (event) => {
      if (event?.data?.type === 'ZOPA_CHUNK_404') {
        void recoverFromStaleChunk(`sw-chunk-404:${String(event.data.path || '')}`);
      }
    });
  }
}
