/* ==========================================================================
   Zopalish Root Portal — Resilient Service Worker with Safe Storage Care
   Official single origin scope: https://zopalish.id.vn/ (root '/').
   Never stalls /api/*, /ws/*, /health, SSE, or user IndexedDB/localStorage.
   Prunes obsolete zopalish-root-v2 / zopalish-next-v* / zopalish-aurora-v*
   and any cached Dolphin.glb entries immediately on activate.
   ========================================================================== */
const CACHE_NAME = 'zopalish-root-v28-2-network-first-shell';
const SHELL_TIMEOUT_MS = 3500;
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

async function broadcastChunk404(path) {
  try {
    const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of clients) {
      client.postMessage({ type: 'ZOPA_CHUNK_404', path });
    }
  } catch {
    // ignore broadcast errors
  }
}

function isValidShellHtml(txt) {
  return (
    typeof txt === 'string' &&
    txt.includes('id="root"') &&
    !/Application loading|Your service is starting/i.test(txt)
  );
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (/dolphin\.glb/i.test(url.pathname)) return;
  if (
    url.pathname === '/sw.js' ||
    url.pathname === '/manifest.json' ||
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/ws/') ||
    url.pathname.startsWith('/health') ||
    req.headers.get('accept')?.includes('text/event-stream')
  ) {
    return;
  }

  // Network-First for root navigation shell (3.5s timeout -> offline/waking cache fallback)
  // Never hijack /games/* or /assets/* iframe navigations.
  if (
    (req.mode === 'navigate' && !url.pathname.startsWith('/games/') && !url.pathname.startsWith('/assets/')) ||
    url.pathname === '/'
  ) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const controller = typeof AbortController === 'function' ? new AbortController() : null;
        const timer = controller ? setTimeout(() => controller.abort(), SHELL_TIMEOUT_MS) : null;
        try {
          const freshReq = new Request(req, { cache: 'no-store' });
          const res = await fetch(freshReq, controller ? { signal: controller.signal } : undefined);
          if (timer) clearTimeout(timer);
          if (res && res.status === 200 && res.type === 'basic') {
            try {
              const txt = await res.clone().text();
              if (isValidShellHtml(txt)) {
                await cache.put(
                  '/',
                  new Response(txt, {
                    status: 200,
                    statusText: 'OK',
                    headers: { 'Content-Type': 'text/html; charset=utf-8' },
                  })
                );
                return new Response(txt, {
                  status: 200,
                  statusText: 'OK',
                  headers: { 'Content-Type': 'text/html; charset=utf-8' },
                });
              }
            } catch {
              // Fall through to cached shell if response validation fails
            }
          }
          const cachedShell = await cache.match('/');
          if (cachedShell && (!res || res.status >= 500 || res.status === 200)) {
            return cachedShell;
          }
          return res || cachedShell || Response.error();
        } catch {
          if (timer) clearTimeout(timer);
          const cachedShell = await cache.match('/');
          return cachedShell || Response.error();
        }
      })
    );
    return;
  }

  event.respondWith(
    fetch(req)
      .then(async (res) => {
        if (url.pathname.startsWith('/app-assets/') && res && res.status === 404 && /\.(?:js|css)$/i.test(url.pathname)) {
          try {
            const cache = await caches.open(CACHE_NAME);
            await cache.delete('/');
          } catch {
            // ignore
          }
          void broadcastChunk404(url.pathname);
          return res;
        }
        const ctype = (res?.headers?.get('content-type') || '').toLowerCase();
        if (
          res &&
          res.status === 200 &&
          res.type === 'basic' &&
          !ctype.includes('text/html') &&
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
