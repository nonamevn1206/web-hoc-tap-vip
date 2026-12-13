/// <reference types="@cloudflare/workers-types" />

export interface Env {
  ASSETS: Fetcher;
  BACKEND_ORIGIN_URL?: string;
  RENDER_ORIGIN_URL?: string;
  PUBLIC_CATALOG_TTL_SECONDS?: string;
}

const PUBLIC_EDGE_CACHE_ROUTES = [
  "/api/exams",
  "/api/immersion/stories",
  "/api/immersion/podcasts",
  "/api/ipa/phonemes",
  "/api/v17/cefr/matrix",
  "/api/music/tracks",
  "/api/study-guides",
  "/api/v26/writing/templates",
  "/api/v26/writing/plan-40d",
  "/api/v26/skills/registry",
  "/api/v25/ota/manifest",
  "/api/v25/gamehub/catalog",
];

const NEVER_EDGE_CACHE_PREFIXES = [
  "/api/auth/",
  "/api/ocr/",
  "/api/ai/",
  "/api/exams/discover",
  "/api/exams/generate-standard",
  "/api/v26/ai/",
  "/api/v26/writing/drafts",
  "/api/v26/writing/mastery",
  "/api/v26/writing/evaluate",
  "/api/v26/guard/",
  "/api/v26/knowledge/",
];

const STATIC_EXT_RE = /\.(?:js|css|json|png|jpg|jpeg|webp|avif|svg|ico|woff2?|mp3|wav|mp4|webm|glb|gltf|wasm|map|apk|txt|xml)$/i;

function resolveOriginBase(env: Env): string {
  return (env.BACKEND_ORIGIN_URL || env.RENDER_ORIGIN_URL || "https://web-hoc-tap-vip.onrender.com").replace(/\/+$/, "");
}

function buildUpstreamHeaders(request: Request, url: URL): Headers {
  const hdrs = new Headers(request.headers);
  hdrs.delete("host");
  hdrs.set("X-Forwarded-Host", url.host);
  hdrs.set("X-Forwarded-Proto", "https");
  return hdrs;
}

function wakingBackendResponse(status = 503): Response {
  return new Response(
    JSON.stringify({
      ok: false,
      waking: true,
      detail: "Máy chủ API đang khởi động lại, giao diện tĩnh vẫn hoạt động 24/24. Vui lòng thử lại sau vài giây.",
    }),
    {
      status,
      headers: {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "Retry-After": "5",
        "X-Zopa-Edge": "CF-ORIGIN-WAKING",
      },
    }
  );
}

function isPublicCacheableGet(request: Request, pathname: string): boolean {
  if (request.method !== "GET") return false;
  if (request.headers.get("Authorization") || request.headers.get("Cookie")?.includes("zopa_auth=")) {
    return false;
  }
  if (NEVER_EDGE_CACHE_PREFIXES.some((p) => pathname.startsWith(p))) {
    return false;
  }
  if (/^\/api\/(?:exams|immersion\/stories)\/\d+$/.test(pathname)) {
    return true;
  }
  if (/^\/api\/dictionary\/word\/[^/]+$/.test(pathname)) {
    return true;
  }
  return PUBLIC_EDGE_CACHE_ROUTES.some((p) => pathname === p);
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    const pathname = url.pathname;
    const isWsUpgrade = request.headers.get("Upgrade")?.toLowerCase() === "websocket";

    // 1. Dynamic Backend, Health & WebSocket Routes (works with Oracle/VPS Tunnel, Docker or Render)
    if (pathname.startsWith("/api/") || pathname.startsWith("/health") || pathname.startsWith("/ws") || isWsUpgrade) {
      const originBase = resolveOriginBase(env);
      const upstreamUrl = new URL(pathname + url.search, originBase);
      const upstreamHeaders = buildUpstreamHeaders(request, url);

      if (isWsUpgrade) {
        return fetch(upstreamUrl.toString(), {
          method: request.method,
          headers: upstreamHeaders,
        });
      }

      if (isPublicCacheableGet(request, pathname)) {
        const cache = caches.default;
        const cacheKey = new Request(upstreamUrl.toString(), { method: "GET" });
        const cached = await cache.match(cacheKey);
        if (cached) {
          const hit = new Response(cached.body, cached);
          hit.headers.set("X-Zopa-Edge", "CF-CACHE-HIT");
          return hit;
        }
        try {
          const originResp = await fetch(upstreamUrl.toString(), {
            method: "GET",
            headers: upstreamHeaders,
          });
          if (originResp.status === 200) {
            const ttl = Math.max(60, Number(env.PUBLIC_CATALOG_TTL_SECONDS || 300));
            const toCache = new Response(originResp.body, originResp);
            toCache.headers.set("Cache-Control", `public, max-age=60, s-maxage=${ttl}, stale-while-revalidate=600`);
            toCache.headers.set("X-Zopa-Edge", "CF-CACHE-MISS");
            ctx.waitUntil(cache.put(cacheKey, toCache.clone()));
            return toCache;
          }
          if (originResp.status === 502 || originResp.status === 503 || originResp.status === 504) {
            return wakingBackendResponse(503);
          }
          return originResp;
        } catch {
          return wakingBackendResponse(503);
        }
      }

      // Pass private/auth/write routes straight through with strict no-store guarantee
      const reqInit: RequestInit = {
        method: request.method,
        headers: upstreamHeaders,
        redirect: "manual",
      };
      if (request.method !== "GET" && request.method !== "HEAD") {
        reqInit.body = request.body;
      }
      try {
        const privResp = await fetch(upstreamUrl.toString(), reqInit);
        if (privResp.status === 502 || privResp.status === 503 || privResp.status === 504) {
          return wakingBackendResponse(503);
        }
        const out = new Response(privResp.body, privResp);
        if (!out.headers.has("Cache-Control")) {
          out.headers.set("Cache-Control", "private, no-store");
        }
        return out;
      } catch {
        return wakingBackendResponse(503);
      }
    }

    // 2. Immutable Hashed App Assets (/app-assets/*) -> Serve Directly from Edge Assets (always 24/24!)
    if (pathname.startsWith("/app-assets/")) {
      const assetResp = await env.ASSETS.fetch(request);
      if (assetResp.status === 404) {
        return new Response("Asset Not Found", { status: 404, headers: { "Content-Type": "text/plain" } });
      }
      const out = new Response(assetResp.body, assetResp);
      out.headers.set("Cache-Control", "public, max-age=31536000, immutable");
      out.headers.set("X-Zopa-Edge", "CF-ASSETS-IMMUTABLE");
      return out;
    }

    // 2b. Service Worker & Web Manifest -> Never edge-cache so browsers get newest chunk maps immediately
    if (pathname === "/sw.js" || pathname === "/manifest.json") {
      const swResp = await env.ASSETS.fetch(request);
      if (swResp.status === 200) {
        const swOut = new Response(swResp.body, swResp);
        swOut.headers.set("Cache-Control", "no-cache, no-store, must-revalidate");
        swOut.headers.set("X-Zopa-Edge", "CF-NO-STORE-SW");
        return swOut;
      }
    }

    // 3. Static Asset Files (never return index.html for missing .js/.mp3/.glb/.json files)
    if (STATIC_EXT_RE.test(pathname)) {
      const staticResp = await env.ASSETS.fetch(request);
      if (staticResp.status === 200) {
        const out = new Response(staticResp.body, staticResp);
        if (!out.headers.has("Cache-Control")) {
          out.headers.set("Cache-Control", "public, max-age=3600");
        }
        return out;
      }
      // Fallback to origin for media hosted outside frontend_next/dist (e.g. /assets/v05/ or backend /audio/)
      const originBase = resolveOriginBase(env);
      return fetch(new URL(pathname + url.search, originBase).toString(), {
        method: request.method,
        headers: buildUpstreamHeaders(request, url),
      });
    }

    // 4. UI Routes -> Immediate Edge index.html shell (Zero Render Cold Start, never stale HTML!)
    const indexUrl = new URL("/index.html", url.origin);
    const indexResp = await env.ASSETS.fetch(new Request(indexUrl.toString(), request));
    const uiOut = new Response(indexResp.body, indexResp);
    uiOut.headers.set("Cache-Control", "no-cache, no-store, must-revalidate");
    uiOut.headers.set("X-Zopa-Edge", "CF-STATIC-SHELL");
    return uiOut;
  },
};
