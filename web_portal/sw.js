/* ==========================================================================
   Zopalish Legacy Portal SW — Immediate Cache Purge for V24.3
   Deletes all obsolete zopalish-aurora-v* / zopalish-next-v* / zopalish-root-v2
   caches and cached Dolphin.glb entries, then hands control to network.
   ========================================================================== */
const CACHE_NAME = 'zopalish-root-v24-6';
const ACTIVE_CACHES = new Set([CACHE_NAME]);
const PROTECTED_CACHE_PREFIXES = ['zopa-offline-', 'zopa-saved-media-', 'zopa-offline-ocr-'];

function isObsoleteShellCache(key) {
  if (!key || ACTIVE_CACHES.has(key)) return false;
  if (PROTECTED_CACHE_PREFIXES.some((p) => key.startsWith(p))) return false;
  return (
    key.startsWith('zopalish-aurora-v') ||
    key.startsWith('zopalish-next-v') ||
    key.startsWith('zopalish-root-v')
  );
}

async function purgeLegacyCachesAndDolphin() {
  const keys = await caches.keys();
  await Promise.all(
    keys.map(async (k) => {
      if (isObsoleteShellCache(k)) {
        return caches.delete(k);
      }
      try {
        const cache = await caches.open(k);
        const reqs = await cache.keys();
        await Promise.all(
          reqs
            .filter((r) => /dolphin\.glb/i.test(r.url))
            .map((r) => cache.delete(r))
        );
      } catch {
        // Ignore individual cache errors
      }
    })
  );
}

self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener('activate', (event) => {
  event.waitUntil(purgeLegacyCachesAndDolphin().then(() => self.clients.claim()));
});

self.addEventListener('message', (event) => {
  if (event?.data?.type === 'ZOPA_STORAGE_CARE_PRUNE') {
    event.waitUntil(purgeLegacyCachesAndDolphin());
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (/dolphin\.glb/i.test(url.pathname)) return;
  if (
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/ws/') ||
    url.pathname === '/feature-flags.js' ||
    url.pathname === '/health' ||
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
      .catch(() => caches.match(req).then((cached) => cached || caches.match('/')))
  );
});
