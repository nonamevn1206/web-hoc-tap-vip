/* ==========================================================================
   Zopalish Root Portal — Resilient Service Worker with Safe Storage Care
   Official single origin scope: https://zopalish.id.vn/ (root '/').
   Never stalls /api/*, /ws/*, /health, SSE, or user IndexedDB/localStorage.
   Prunes obsolete zopalish-root-v2 / zopalish-next-v* / zopalish-aurora-v*
   and any cached Dolphin.glb entries immediately on activate.
   ========================================================================== */
const CACHE_NAME = 'zopalish-root-v27-7-zola-cel-v27-5-restore';
const ACTIVE_CACHES = new Set([CACHE_NAME]);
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

async function purgeLegacyCachesAndDolphin() {
  const keys = await caches.keys();
  await Promise.all(
    keys.map(async (k) => {
      if (isObsoleteBuildCache(k)) {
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
        // Ignore individual cache inspection errors
      }
    })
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
  event.waitUntil(purgeLegacyCachesAndDolphin().then(() => self.clients.claim()));
});

self.addEventListener('message', (event) => {
  if (event?.data?.type === 'ZOPA_STORAGE_CARE_PRUNE') {
    event.waitUntil(purgeLegacyCachesAndDolphin());
  } else if (event?.data?.type === 'ZOPA_OTA_PREFETCH' && Array.isArray(event.data.files)) {
    const files = event.data.files.filter((u) => typeof u === 'string' && u.startsWith('/')).slice(0, 80);
    event.waitUntil(
      caches.open(CACHE_NAME).then((cache) => Promise.allSettled(files.map((u) => cache.add(u))))
    );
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
    url.pathname.startsWith('/health') ||
    req.headers.get('accept')?.includes('text/event-stream')
  ) {
    return;
  }

  // Stale-While-Revalidate for root navigation shell ONLY (never hijack /games/* or /assets/* iframe navigations)
  if ((req.mode === 'navigate' && !url.pathname.startsWith('/games/') && !url.pathname.startsWith('/assets/')) || url.pathname === '/') {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const cachedShell = await cache.match('/');
        const networkPromise = fetch(req)
          .then(async (res) => {
            if (res && res.status === 200 && res.type === 'basic') {
              try {
                const txt = await res.clone().text();
                if (txt.includes('id="root"') && !/Application loading|Your service is starting/i.test(txt)) {
                  await cache.put('/', new Response(txt, {
                    status: 200,
                    statusText: 'OK',
                    headers: { 'Content-Type': 'text/html; charset=utf-8' },
                  }));
                }
              } catch {
                // ignore validation errors
              }
            }
            return res;
          })
          .catch(() => null);

        if (cachedShell) {
          void networkPromise;
          return cachedShell;
        }
        const netRes = await networkPromise;
        return netRes || Response.error();
      })
    );
    return;
  }

  event.respondWith(
    fetch(req)
      .then((res) => {
        if (
          res &&
          res.status === 200 &&
          res.type === 'basic' &&
          url.pathname.startsWith('/app-assets/')
        ) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
