/* ==========================================================================
   OmniEnglish AI V9.0 — Resilient Static Shell Service Worker
   Never stalls /api/*, /ws/*, /health, or external streaming requests.
   Safe Automatic Storage Care: prunes ONLY obsolete zopalish-aurora-v* caches.
   ========================================================================== */
const CACHE_NAME = 'zopalish-aurora-v61';
const PROTECTED_CACHE_PREFIXES = ['zopa-offline-', 'zopa-saved-media-'];

const SHELL_ASSETS = [
  '/',
  '/assets/zopalish-logo.png?v=25',
  '/assets/zopalish-icon-192.png',
  '/assets/zopalish-icon-512.png',
  '/favicon.svg?v=25',
  '/favicon.svg',
  '/manifest.json',
  '/css/studio.css?v=32',
  '/css/v47_design_system.css?v=52',
  '/js/skin_engine.js?v=21',
  '/js/skin_engine.js',
  '/js/client_vault.js',
  '/js/custom_bg.js?v=21',
  '/js/custom_bg.js',
  '/js/sfx.js',
  '/js/api.js?v=35',
  '/js/api.js?v=23',
  '/js/api.js',
  '/js/editorial_home.js?v=35',
  '/js/editorial_home.js?v=34',
  '/js/editorial_home.js',
  '/js/dashboard.js?v=34',
  '/js/dashboard.js',
  '/js/ipa_lab.js',
  '/js/vocab_srs.js?v=34',
  '/js/vocab_srs.js',
  '/js/youtube.js?v=23',
  '/js/youtube.js',
  '/js/immersion.js?v=34',
  '/js/immersion.js',
  '/js/grammar.js',
  '/js/tracks.js',
  '/js/exams.js?v=52',
  '/js/exams.js',
  '/js/aptis_speaking.js',
  '/js/social_lms.js?v=32',
  '/js/social_lms.js',
  '/js/analytics.js',
  '/js/music_studio.js?v=52',
  '/js/music_studio.js',
  '/js/mascot_bot.js?v=24',
  '/js/mascot_bot.js',
  '/js/promo_lucky.js?v=20',
  '/js/promo_lucky.js',
  '/js/game_arcade.js?v=50',
  '/js/game_world.js?v=52',
  '/js/immersion.js?v=50',
  '/js/router.js?v=50',
  '/js/modules_v12.js?v=34',
  '/js/modules_v12.js',
  '/js/ultra_studios.js?v=34',
  '/js/ultra_studios.js',
  '/js/router.js?v=23',
  '/js/router.js?v=21',
  '/js/router.js',
  '/js/app.js',
];

function isObsoleteShellCache(key) {
  if (!key || key === CACHE_NAME) return false;
  if (PROTECTED_CACHE_PREFIXES.some((p) => key.startsWith(p))) return false;
  return key.startsWith('zopalish-aurora-v');
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(SHELL_ASSETS.map((url) => cache.add(url)))
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => isObsoleteShellCache(k))
          .map((k) => caches.delete(k))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event?.data?.type === 'ZOPA_STORAGE_CARE_PRUNE') {
    event.waitUntil(
      caches.keys().then((keys) =>
        Promise.all(keys.filter((k) => isObsoleteShellCache(k)).map((k) => caches.delete(k)))
      )
    );
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  // Bypass non-same-origin, Zopalish Next routes, API calls, WebSockets, SSE, and health checks
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/next')) return;
  if (
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/ws/') ||
    url.pathname === '/feature-flags.js' ||
    url.pathname === '/health' ||
    req.headers.get('accept')?.includes('text/event-stream')
  ) {
    return;
  }

  // Network-first with fast cache fallback for static shell assets
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200 && res.type === 'basic') {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req).then((cached) => cached || caches.match('/')))
  );
});
