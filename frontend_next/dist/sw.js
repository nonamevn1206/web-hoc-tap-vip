/* ==========================================================================
   Zopalish Root Portal — Resilient Service Worker with Safe Storage Care
   Official single origin scope: https://zopalish.id.vn/ (root '/').
   Never stalls /api/*, /ws/*, /health, SSE, or user IndexedDB/localStorage.
   Prunes ONLY obsolete zopalish-next-v* / zopalish-aurora-v* shell caches.
   ========================================================================== */
const CACHE_NAME = 'zopalish-root-v2';
const ACTIVE_CACHES = new Set(['zopalish-root-v2']);
const PROTECTED_PREFIXES = ['zopa-offline-', 'zopa-saved-media-', 'zopa-offline-ocr-'];

function isObsoleteBuildCache(key) {
  if (!key || ACTIVE_CACHES.has(key)) return false;
  if (PROTECTED_PREFIXES.some((p) => key.startsWith(p))) return false;
  return (
    key.startsWith('zopalish-root-v') ||
    key.startsWith('zopalish-next-v') ||
    key.startsWith('zopalish-aurora-v')
  );
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => Promise.allSettled(['/', '/manifest.json'].map((u) => cache.add(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => isObsoleteBuildCache(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event?.data?.type === 'ZOPA_STORAGE_CARE_PRUNE') {
    event.waitUntil(
      caches
        .keys()
        .then((keys) => Promise.all(keys.filter((k) => isObsoleteBuildCache(k)).map((k) => caches.delete(k))))
    );
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/ws/') ||
    url.pathname.startsWith('/health') ||
    req.headers.get('accept')?.includes('text/event-stream')
  ) {
    return;
  }

  event.respondWith(
    fetch(req)
      .then((res) => {
        if (
          res &&
          res.status === 200 &&
          res.type === 'basic' &&
          (url.pathname === '/' || url.pathname.startsWith('/app-assets/'))
        ) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
