/**
 * ZopaGlass Optics Engine (V25.1 FINAL)
 *
 * Adapted from kucukkanat/liquid-glass (MIT License) optical math:
 * - Inigo Quilez canonical 2D rounded-box SDF (sdRoundedBox)
 * - Ken Perlin smootherstep inward bevel displacement PNG generator
 * - 3-channel RGB feDisplacementMap SVG filter producing real rim magnification & chromatic dispersion
 * - Quantized LRU cache + adaptive quality tier (ULTRA / HIGH / BALANCED / LOW / REDUCED_MOTION)
 */

export type GlassQualityTier = 'ULTRA' | 'HIGH' | 'BALANCED' | 'LOW' | 'REDUCED_MOTION';

export interface DisplacementSpec {
  width: number;
  height: number;
  radius: number;
  bevelDepth: number;
  dpr?: number;
}

export interface OpticalFilterSpec {
  id: string;
  mapUrl: string;
  width: number;
  height: number;
  scale: number;
  aberration: number;
  frost: number;
  tier: GlassQualityTier;
}

const DISPLACEMENT_CACHE = new Map<string, string>();
const MAX_CACHE_ENTRIES = 48;

let currentTierOverride: GlassQualityTier | null = null;
let overBudgetFrames = 0;

/** Canonical Inigo Quilez signed distance to a rounded box centered at origin (<0 inside). */
export function sdRoundedBox(px: number, py: number, halfW: number, halfH: number, r: number): number {
  const qx = Math.abs(px) - halfW + r;
  const qy = Math.abs(py) - halfH + r;
  const outside = Math.hypot(Math.max(qx, 0), Math.max(qy, 0));
  const inside = Math.min(Math.max(qx, qy), 0);
  return inside + outside - r;
}

/** Ken Perlin's smootherstep: 6t^5 - 15t^4 + 10t^3. */
function smootherstep(edge0: number, edge1: number, x: number): number {
  const denom = edge1 - edge0;
  if (Math.abs(denom) < 1e-6) return 0;
  const t = Math.min(1, Math.max(0, (x - edge0) / denom));
  return t * t * t * (t * (t * 6 - 15) + 10);
}

/** Compute pure RGBA displacement bytes (R=dx, G=dy, 128=neutral). */
export function computeDisplacementData(opts: DisplacementSpec): {
  data: Uint8ClampedArray<ArrayBuffer>;
  width: number;
  height: number;
} {
  const dpr = Math.min(1.5, Math.max(0.75, opts.dpr ?? 1));
  const W = Math.max(8, Math.round(opts.width * dpr));
  const H = Math.max(8, Math.round(opts.height * dpr));
  const halfW = W / 2;
  const halfH = H / 2;
  const r = Math.min(opts.radius * dpr, halfW, halfH);
  const bevel = Math.max(2, opts.bevelDepth * dpr);

  const data = new Uint8ClampedArray(new ArrayBuffer(W * H * 4));
  const eps = 1;

  for (let y = 0; y < H; y += 1) {
    const py = y - halfH + 0.5;
    for (let x = 0; x < W; x += 1) {
      const px = x - halfW + 0.5;
      const idx = (y * W + x) << 2;
      const d = sdRoundedBox(px, py, halfW, halfH, r);
      let nx = 0;
      let ny = 0;

      if (d <= 0 && d >= -bevel) {
        const mag = smootherstep(-bevel, 0, d);
        const gx = sdRoundedBox(px + eps, py, halfW, halfH, r) - sdRoundedBox(px - eps, py, halfW, halfH, r);
        const gy = sdRoundedBox(px, py + eps, halfW, halfH, r) - sdRoundedBox(px, py - eps, halfW, halfH, r);
        const len = Math.hypot(gx, gy) || 1;
        // Negate outward normal -> pulls interior content radially outward near rim like curved glass
        nx = -(gx / len) * mag;
        ny = -(gy / len) * mag;
      }

      data[idx] = Math.round(128 + nx * 127);
      data[idx + 1] = Math.round(128 + ny * 127);
      data[idx + 2] = 128;
      data[idx + 3] = 255;
    }
  }
  return { data, width: W, height: H };
}

/** Generate cached PNG data URL encoding the SDF bevel normal displacement map. */
export function generateDisplacementMapUrl(opts: DisplacementSpec): string {
  if (typeof document === 'undefined') return '';
  const qw = Math.max(24, Math.round(opts.width / 8) * 8);
  const qh = Math.max(24, Math.round(opts.height / 8) * 8);
  const qr = Math.round(opts.radius / 2) * 2;
  const qb = Math.round(opts.bevelDepth / 2) * 2;
  const key = `${qw}x${qh}:${qr}:${qb}`;

  const cached = DISPLACEMENT_CACHE.get(key);
  if (cached) return cached;

  const { data, width, height } = computeDisplacementData({
    width: qw,
    height: qh,
    radius: qr,
    bevelDepth: qb,
    dpr: 1,
  });

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';
  const imgData = new ImageData(data, width, height);
  ctx.putImageData(imgData, 0, 0);
  const url = canvas.toDataURL('image/png');

  if (DISPLACEMENT_CACHE.size >= MAX_CACHE_ENTRIES) {
    const oldest = DISPLACEMENT_CACHE.keys().next().value;
    if (oldest) DISPLACEMENT_CACHE.delete(oldest);
  }
  DISPLACEMENT_CACHE.set(key, url);
  return url;
}

/**
 * Compute convex water-droplet / iOS 26 active lens displacement bytes:
 * combines center radial dome magnification with steep curved-bevel refraction at the perimeter.
 */
export function computeConvexLensDisplacementData(opts: DisplacementSpec): {
  data: Uint8ClampedArray<ArrayBuffer>;
  width: number;
  height: number;
} {
  const W = Math.max(16, Math.round(opts.width));
  const H = Math.max(16, Math.round(opts.height));
  const halfW = W / 2;
  const halfH = H / 2;
  const r = Math.min(opts.radius, halfW, halfH);
  const bevel = Math.max(4, Math.min(opts.bevelDepth, Math.min(halfW, halfH) * 0.65));

  const data = new Uint8ClampedArray(new ArrayBuffer(W * H * 4));
  const eps = 1;

  for (let y = 0; y < H; y += 1) {
    const py = y - halfH + 0.5;
    for (let x = 0; x < W; x += 1) {
      const px = x - halfW + 0.5;
      const idx = (y * W + x) << 2;
      const d = sdRoundedBox(px, py, halfW, halfH, r);
      let dx = 0;
      let dy = 0;

      if (d <= 0) {
        // Gentle radial inward pull -> magnifies content under the central dome
        dx = -(px / Math.max(1, halfW)) * 0.34;
        dy = -(py / Math.max(1, halfH)) * 0.34;

        // Steep Fresnel curvature refraction along rounded edge
        if (d >= -bevel) {
          const mag = smootherstep(-bevel, 0, d);
          const gx = sdRoundedBox(px + eps, py, halfW, halfH, r) - sdRoundedBox(px - eps, py, halfW, halfH, r);
          const gy = sdRoundedBox(px, py + eps, halfW, halfH, r) - sdRoundedBox(px, py - eps, halfW, halfH, r);
          const len = Math.hypot(gx, gy) || 1;
          dx = dx * (1 - mag * 0.6) - (gx / len) * mag * 0.95;
          dy = dy * (1 - mag * 0.6) - (gy / len) * mag * 0.95;
        }
      }

      data[idx] = Math.min(255, Math.max(0, Math.round(128 + dx * 127)));
      data[idx + 1] = Math.min(255, Math.max(0, Math.round(128 + dy * 127)));
      data[idx + 2] = 128;
      data[idx + 3] = 255;
    }
  }
  return { data, width: W, height: H };
}

/** Generate cached PNG data URL encoding convex lens magnification + rim refraction. */
export function generateLensDisplacementMapUrl(opts: DisplacementSpec): string {
  if (typeof document === 'undefined') return '';
  const qw = Math.max(32, Math.round(opts.width / 4) * 4);
  const qh = Math.max(32, Math.round(opts.height / 4) * 4);
  const qr = Math.round(opts.radius / 2) * 2;
  const qb = Math.round(opts.bevelDepth / 2) * 2;
  const key = `lens:${qw}x${qh}:${qr}:${qb}`;

  const cached = DISPLACEMENT_CACHE.get(key);
  if (cached) return cached;

  const { data, width, height } = computeConvexLensDisplacementData({
    width: qw,
    height: qh,
    radius: qr,
    bevelDepth: qb,
    dpr: 1,
  });

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';
  ctx.putImageData(new ImageData(data, width, height), 0, 0);
  const url = canvas.toDataURL('image/png');

  if (DISPLACEMENT_CACHE.size >= MAX_CACHE_ENTRIES) {
    const oldest = DISPLACEMENT_CACHE.keys().next().value;
    if (oldest) DISPLACEMENT_CACHE.delete(oldest);
  }
  DISPLACEMENT_CACHE.set(key, url);
  return url;
}

/** Ultra-clear optical lens SVG filter with chromatic RGB dispersion and crisp magnification. */
export function buildZopaLensFilterMarkup(spec: OpticalFilterSpec): string {
  const { id, mapUrl, width, height, scale, aberration, frost, tier } = spec;
  if (!mapUrl || tier === 'LOW' || tier === 'REDUCED_MOTION') {
    return '';
  }

  const pad = Math.ceil(scale + aberration + 4);
  const px = ((pad / Math.max(1, width)) * 100).toFixed(3);
  const py = ((pad / Math.max(1, height)) * 100).toFixed(3);
  const fw = (100 + 2 * Number(px)).toFixed(3);
  const fh = (100 + 2 * Number(py)).toFixed(3);

  if (tier === 'BALANCED') {
    return `<filter id="${id}" color-interpolation-filters="sRGB" x="-${px}%" y="-${py}%" width="${fw}%" height="${fh}%">
  <feImage href="${mapUrl}" x="0" y="0" width="${width}" height="${height}" result="map" preserveAspectRatio="none"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${scale.toFixed(1)}" xChannelSelector="R" yChannelSelector="G" result="disp"/>
  <feGaussianBlur in="disp" stdDeviation="${Math.max(0.15, frost * 0.45).toFixed(2)}"/>
</filter>`;
  }

  const spread = tier === 'HIGH' ? aberration * 0.7 : aberration;
  const sR = (scale + spread).toFixed(1);
  const sG = scale.toFixed(1);
  const sB = Math.max(2, scale - spread).toFixed(1);

  return `<filter id="${id}" color-interpolation-filters="sRGB" x="-${px}%" y="-${py}%" width="${fw}%" height="${fh}%">
  <feImage href="${mapUrl}" x="0" y="0" width="${width}" height="${height}" result="map" preserveAspectRatio="none"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sR}" xChannelSelector="R" yChannelSelector="G" result="dispR"/>
  <feColorMatrix in="dispR" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="red"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sG}" xChannelSelector="R" yChannelSelector="G" result="dispG"/>
  <feColorMatrix in="dispG" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="green"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sB}" xChannelSelector="R" yChannelSelector="G" result="dispB"/>
  <feColorMatrix in="dispB" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="blue"/>
  <feBlend in="red" in2="green" mode="screen" result="rg"/>
  <feBlend in="rg" in2="blue" mode="screen" result="rgb"/>
  <feGaussianBlur in="rgb" stdDeviation="${Math.max(0.2, frost).toFixed(2)}"/>
</filter>`;
}

/** Build SVG `<filter>` markup matching tier optical fidelity (3-pass RGB dispersion on ULTRA/HIGH). */
export function buildZopaGlassFilterMarkup(spec: OpticalFilterSpec): string {
  const { id, mapUrl, width, height, scale, aberration, frost, tier } = spec;
  if (!mapUrl || tier === 'LOW' || tier === 'REDUCED_MOTION') {
    return '';
  }

  const pad = Math.ceil(scale + aberration + 4);
  const px = ((pad / Math.max(1, width)) * 100).toFixed(3);
  const py = ((pad / Math.max(1, height)) * 100).toFixed(3);
  const fw = (100 + 2 * Number(px)).toFixed(3);
  const fh = (100 + 2 * Number(py)).toFixed(3);

  if (tier === 'BALANCED') {
    return `<filter id="${id}" color-interpolation-filters="sRGB" x="-${px}%" y="-${py}%" width="${fw}%" height="${fh}%">
  <feImage href="${mapUrl}" x="0" y="0" width="${width}" height="${height}" result="map" preserveAspectRatio="none"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${scale.toFixed(1)}" xChannelSelector="R" yChannelSelector="G" result="disp"/>
  <feGaussianBlur in="disp" stdDeviation="${Math.max(0.5, frost * 0.65).toFixed(2)}"/>
</filter>`;
  }

  const spread = tier === 'HIGH' ? aberration * 0.65 : aberration;
  const sR = (scale + spread).toFixed(1);
  const sG = scale.toFixed(1);
  const sB = Math.max(1, scale - spread).toFixed(1);

  return `<filter id="${id}" color-interpolation-filters="sRGB" x="-${px}%" y="-${py}%" width="${fw}%" height="${fh}%">
  <feImage href="${mapUrl}" x="0" y="0" width="${width}" height="${height}" result="map" preserveAspectRatio="none"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sR}" xChannelSelector="R" yChannelSelector="G" result="dispR"/>
  <feColorMatrix in="dispR" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="red"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sG}" xChannelSelector="R" yChannelSelector="G" result="dispG"/>
  <feColorMatrix in="dispG" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="green"/>
  <feDisplacementMap in="SourceGraphic" in2="map" scale="${sB}" xChannelSelector="R" yChannelSelector="G" result="dispB"/>
  <feColorMatrix in="dispB" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="blue"/>
  <feBlend in="red" in2="green" mode="screen" result="rg"/>
  <feBlend in="rg" in2="blue" mode="screen" result="rgb"/>
  <feGaussianBlur in="rgb" stdDeviation="${Math.max(0.4, frost).toFixed(2)}"/>
</filter>`;
}

/** Detect Chromium / Android WebView SVG backdrop-filter capability and device tier (never defaults to LOW). */
export function detectGlassQualityTier(): GlassQualityTier {
  if (typeof window === 'undefined') return 'HIGH';
  if (
    document.documentElement.classList.contains('zopa-reduced-motion') ||
    window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
  ) {
    return 'REDUCED_MOTION';
  }
  if (document.documentElement.dataset.reducedTransparency === 'true') {
    return 'LOW';
  }
  if (currentTierOverride) {
    return currentTierOverride;
  }

  const ua = navigator.userAgent || '';
  const isChromium = /Chrome|Chromium|Android|Edg/i.test(ua);
  const supportsUrlBackdrop =
    typeof CSS !== 'undefined' &&
    typeof CSS.supports === 'function' &&
    (CSS.supports('backdrop-filter', 'url(#zopa)') || CSS.supports('-webkit-backdrop-filter', 'url(#zopa)'));

  if (!isChromium && !supportsUrlBackdrop) {
    return 'BALANCED';
  }

  const mem = Number((navigator as unknown as { deviceMemory?: number }).deviceMemory || 4);
  const cores = Number(navigator.hardwareConcurrency || 4);
  if (mem >= 4 && cores >= 4) {
    return 'ULTRA';
  }
  if (cores >= 2) {
    return 'HIGH';
  }
  return 'BALANCED';
}

/** Adaptive frame-time guard: gracefully steps down quality tier if sustained frames exceed 22ms. */
export function reportGlassFrameTimeMs(frameMs: number): GlassQualityTier {
  if (frameMs > 22) {
    overBudgetFrames += 1;
    if (overBudgetFrames >= 10) {
      overBudgetFrames = 0;
      const cur = detectGlassQualityTier();
      if (cur === 'ULTRA') currentTierOverride = 'HIGH';
      else if (cur === 'HIGH') currentTierOverride = 'BALANCED';
      else if (cur === 'BALANCED') currentTierOverride = 'LOW';
    }
  } else {
    overBudgetFrames = Math.max(0, overBudgetFrames - 1);
  }
  return detectGlassQualityTier();
}

export function getOpticsCacheSize(): number {
  return DISPLACEMENT_CACHE.size;
}
