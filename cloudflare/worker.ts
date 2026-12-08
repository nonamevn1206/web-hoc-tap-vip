/// <reference types="@cloudflare/workers-types" />

export interface Env {
  ASSETS: Fetcher;
  RENDER_ORIGIN_URL: string;
  PUBLIC_CATALOG_TTL_SECONDS?: string;
}

const PUBLIC_EDGE_CACHE_ROUTES = [
  "/api/exams",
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
  "/api/v26/ai/",
  "/api/v26/writing/drafts",
  "/api/v26/writing/mastery",
  "/api/v26/writing/evaluate",
  "/api/v26/guard/",
  "/api/v26/knowledge/",
];

const STATIC_EXT_RE = /\.(?:js|css|json|png|jpg|jpeg|webp|avif|svg|ico|woff2?|mp3|wav|mp4|webm|glb|gltf|wasm|map|apk|txt|xml)$/i;

function isPublicCacheableGet(request: Request, pathname: string): boolean {
  if (request.method !== "GET") return false;
  if (request.headers.get("Authorization") || request.headers.get("Cookie")?.includes("zopa_auth=")) {
    return false;
  }
  if (NEVER_EDGE_CACHE_PREFIXES.some((p) => pathname.startsWith(p))) {
    return false;
  }
  return PUBLIC_EDGE_CACHE_ROUTES.some((p) => pathname === p);
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    const pathname = url.pathname;

    // 1. Dynamic Backend & API Routes
    if (pathname.startsWith("/api/") || pathname.startsWith("/health")) {
      const originBase = (env.RENDER_ORIGIN_URL || "https://web-hoc-tap-vip.onrender.com").replace(/\/+$/, "");
      const upstreamUrl = new URL(pathname + url.search, originBase);

      if (isPublicCacheableGet(request, pathname)) {
        const cache = caches.default;
        const cacheKey = new Request(upstreamUrl.toString(), { method: "GET" });
        const cached = await cache.match(cacheKey);
        if (cached) {
          const hit = new Response(cached.body, cached);
          hit.headers.set("X-Zopa-Edge", "CF-CACHE-HIT");
          return hit;
        }
        const originResp = await fetch(new Request(upstreamUrl.toString(), request));
        if (originResp.status === 200) {
          const ttl = Math.max(60, Number(env.PUBLIC_CATALOG_TTL_SECONDS || 300));
          const toCache = new Response(originResp.body, originResp);
          toCache.headers.set("Cache-Control", `public, max-age=60, s-maxage=${ttl}, stale-while-revalidate=600`);
          toCache.headers.set("X-Zopa-Edge", "CF-CACHE-MISS");
          ctx.waitUntil(cache.put(cacheKey, toCache.clone()));
          return toCache;
        }
        return originResp;
      }

      // Pass private/auth/write routes straight through with strict no-store guarantee
      const reqInit: RequestInit = {
        method: request.method,
        headers: request.headers,
        redirect: "manual",
      };
      if (request.method !== "GET" && request.method !== "HEAD") {
        reqInit.body = request.body;
      }
      const privResp = await fetch(upstreamUrl.toString(), reqInit);
      const out = new Response(privResp.body, privResp);
      if (!out.headers.has("Cache-Control")) {
        out.headers.set("Cache-Control", "private, no-store");
      }
      return out;
    }

    // 2. Immutable Hashed App Assets (/app-assets/*) -> Serve Directly from Edge Assets (even if Render sleeps!)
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
      const originBase = (env.RENDER_ORIGIN_URL || "https://web-hoc-tap-vip.onrender.com").replace(/\/+$/, "");
      return fetch(new URL(pathname + url.search, originBase).toString(), request);
    }

    // 4. UI Routes -> Immediate Edge index.html shell (Zero Render Cold Start!)
    const indexUrl = new URL("/index.html", url.origin);
    const indexResp = await env.ASSETS.fetch(new Request(indexUrl.toString(), request));
    const uiOut = new Response(indexResp.body, indexResp);
    uiOut.headers.set("Cache-Control", "public, max-age=60, must-revalidate");
    uiOut.headers.set("X-Zopa-Edge", "CF-STATIC-SHELL");
    return uiOut;
  },
};
