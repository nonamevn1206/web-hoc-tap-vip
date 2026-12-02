/* ==========================================================================
   Zopalish — Per-User Custom Background & Liquid Glass Studio
   100% Client-Side RAM Canvas Compression (max 1440px JPEG 0.82) -> IndexedDB
   Zero bytes uploaded to server. Strict per-user isolation via OmniVault.scopedKey.
   ========================================================================== */
(function () {
  'use strict';

  const BASE_KEY = 'zopalish_custom_bg_v1';
  const IDB_NAME = 'zopalish_custom_bg_db';
  const IDB_STORE = 'zopalish_custom_bg_media';
  const LAYER_ID = 'zopalish-custom-bg-layer';
  const STYLE_ID = 'zopalish-custom-bg-style';
  const MODAL_ID = 'zcb-studio-modal';

  const PRESETS = [
    { id: 'sakura-dawn', name: 'Sakura Dawn', c1: '#FFE4E6', c2: '#FBCFE8', c3: '#DDD6FE', angle: 135, aurora: true },
    { id: 'kyoto-mist', name: 'Kyoto Mist', c1: '#ECFDF5', c2: '#E0F2FE', c3: '#F5F3FF', angle: 145, aurora: true },
    { id: 'deep-nebula', name: 'Deep Nebula', c1: '#0F172A', c2: '#312E81', c3: '#581C87', angle: 135, aurora: true },
    { id: 'matcha-paper', name: 'Matcha Paper', c1: '#F7FEE7', c2: '#DCFCE7', c3: '#FEF3C7', angle: 125, aurora: false },
    { id: 'ocean-glass', name: 'Ocean Glass', c1: '#0C4A6E', c2: '#0284C7', c3: '#2DD4BF', angle: 150, aurora: true },
    { id: 'sunset-gold', name: 'Sunset Gold', c1: '#7C2D12', c2: '#EA580C', c3: '#F59E0B', angle: 130, aurora: true },
    { id: 'obsidian-neon', name: 'Obsidian Neon', c1: '#09090B', c2: '#1E1B4B', c3: '#06B6D4', angle: 140, aurora: true },
    { id: 'snow-silk', name: 'Snow Silk', c1: '#F8FAFC', c2: '#E2E8F0', c3: '#EFF6FF', angle: 160, aurora: false },
  ];

  const DEFAULT_CONFIG = {
    enabled: false,
    sourceType: 'gradient', // 'gradient' | 'image'
    hasImage: false,
    imageIsDark: false,
    presetId: 'kyoto-mist',
    color1: '#ECFDF5',
    color2: '#E0F2FE',
    color3: '#F5F3FF',
    angle: 145,
    auroraOrbs: true,
    blurPx: 4,
    overlayPct: 18,
    glassOpacityPct: 78,
    textMode: 'auto', // 'auto' | 'dark' | 'light'
  };

  let activeObjectUrl = null;
  let previewObjectUrl = null;
  let idbPromise = null;
  let lastScopedKey = null;
  let studioDraft = null;
  let studioPendingBlob = null; // undefined = unchanged, null = removed, Blob = new upload
  let studioActiveTab = 'image';

  function toast(msg, type = 'info') {
    window.OmniUI?.toast?.(msg, type);
  }

  function escapeHtml(str) {
    if (window.OmniUI?.escapeHtml) return window.OmniUI.escapeHtml(str);
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function getScopedBgKey() {
    return window.OmniVault?.scopedKey?.(BASE_KEY) || BASE_KEY;
  }

  function openMediaDb() {
    if (idbPromise) return idbPromise;
    idbPromise = new Promise((resolve, reject) => {
      if (!('indexedDB' in window)) {
        reject(new Error('IndexedDB không khả dụng trên trình duyệt này.'));
        return;
      }
      const req = indexedDB.open(IDB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(IDB_STORE)) {
          db.createObjectStore(IDB_STORE, { keyPath: 'id' });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error || new Error('Lỗi mở IndexedDB'));
    });
    return idbPromise;
  }

  async function idbGetMedia(key) {
    try {
      const db = await openMediaDb();
      return await new Promise((resolve) => {
        const tx = db.transaction(IDB_STORE, 'readonly');
        const req = tx.objectStore(IDB_STORE).get(key);
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => resolve(null);
      });
    } catch (_) {
      return null;
    }
  }

  async function idbPutMedia(key, blob, isDark = false) {
    const db = await openMediaDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, 'readwrite');
      tx.objectStore(IDB_STORE).put({ id: key, blob, isDark: Boolean(isDark), updatedAt: Date.now() });
      tx.oncomplete = () => resolve(true);
      tx.onerror = () => reject(tx.error || new Error('Không lưu được ảnh vào IndexedDB'));
    });
  }

  async function idbDeleteMedia(key) {
    try {
      const db = await openMediaDb();
      return await new Promise((resolve) => {
        const tx = db.transaction(IDB_STORE, 'readwrite');
        tx.objectStore(IDB_STORE).delete(key);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => resolve(false);
      });
    } catch (_) {
      return false;
    }
  }

  function loadSavedConfig() {
    const key = getScopedBgKey();
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return { ...DEFAULT_CONFIG };
      const parsed = JSON.parse(raw);
      return { ...DEFAULT_CONFIG, ...(parsed || {}) };
    } catch (_) {
      return { ...DEFAULT_CONFIG };
    }
  }

  function saveConfig(cfg) {
    const key = getScopedBgKey();
    localStorage.setItem(key, JSON.stringify(cfg));
  }

  function hexToRgb(hex) {
    const clean = String(hex || '').replace('#', '').trim();
    const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
    const num = parseInt(full, 16);
    if (Number.isNaN(num)) return { r: 240, g: 244, b: 255 };
    return { r: (num >> 16) & 255, g: (num >> 8) & 255, b: num & 255 };
  }

  function getRelativeLuminance(hex) {
    const { r, g, b } = hexToRgb(hex);
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  }

  function resolveUseLightText(cfg, hasBlob) {
    if (cfg.textMode === 'light') return true;
    if (cfg.textMode === 'dark') return false;
    if (cfg.sourceType === 'image' && hasBlob) {
      return Boolean(cfg.imageIsDark);
    }
    const avgLum = (getRelativeLuminance(cfg.color1) + getRelativeLuminance(cfg.color2) + getRelativeLuminance(cfg.color3)) / 3;
    return avgLum < 0.52;
  }

  async function compressImageInRam(file) {
    if (!file || !String(file.type || '').startsWith('image/')) {
      throw new Error('Vui lòng chọn tệp hình ảnh hợp lệ (JPG, PNG, WebP).');
    }
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error('Không đọc được tệp ảnh.'));
      reader.readAsDataURL(file);
    });

    const img = await new Promise((resolve, reject) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => reject(new Error('Ảnh bị lỗi hoặc không hỗ trợ.'));
      im.src = dataUrl;
    });

    const maxSide = 1440;
    let w = img.naturalWidth || img.width || 1280;
    let h = img.naturalHeight || img.height || 720;
    if (w > maxSide || h > maxSide) {
      const ratio = Math.min(maxSide / w, maxSide / h);
      w = Math.max(1, Math.round(w * ratio));
      h = Math.max(1, Math.round(h * ratio));
    }

    const canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, w, h);

    // Sample tiny 16x16 grid for smart Auto text contrast
    let isDarkImg = false;
    try {
      const tiny = document.createElement('canvas');
      tiny.width = 16;
      tiny.height = 16;
      const tctx = tiny.getContext('2d');
      tctx.drawImage(canvas, 0, 0, 16, 16);
      const px = tctx.getImageData(0, 0, 16, 16).data;
      let lumSum = 0;
      for (let i = 0; i < px.length; i += 4) {
        lumSum += (0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]) / 255;
      }
      isDarkImg = (lumSum / (px.length / 4)) < 0.48;
    } catch (_) {}

    const blob = await new Promise((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error('Nén ảnh thất bại.'))),
        'image/jpeg',
        0.82
      );
    });

    return { blob, isDark: isDarkImg, width: w, height: h };
  }

  function removeBgDom() {
    document.getElementById(LAYER_ID)?.remove();
    document.getElementById(STYLE_ID)?.remove();
    document.documentElement.classList.remove('zcb-active', 'zcb-text-light', 'zcb-text-dark');
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }
  }

  function ensureLayerElement() {
    let layer = document.getElementById(LAYER_ID);
    if (!layer) {
      layer = document.createElement('div');
      layer.id = LAYER_ID;
      layer.setAttribute('aria-hidden', 'true');
      layer.innerHTML = `
        <div class="zcb-media"></div>
        <div class="zcb-aurora">
          <div class="zcb-orb zcb-orb-1"></div>
          <div class="zcb-orb zcb-orb-2"></div>
          <div class="zcb-orb zcb-orb-3"></div>
        </div>
        <div class="zcb-overlay"></div>
      `;
      document.body.insertBefore(layer, document.body.firstChild);
    }
    return layer;
  }

  function renderBackgroundVisual(cfg, blobOverride = undefined) {
    if (!cfg || !cfg.enabled) {
      removeBgDom();
      return;
    }

    const layer = ensureLayerElement();
    const mediaEl = layer.querySelector('.zcb-media');
    const auroraEl = layer.querySelector('.zcb-aurora');
    const overlayEl = layer.querySelector('.zcb-overlay');

    const hasBlob = Boolean(blobOverride);
    const useImage = cfg.sourceType === 'image' && hasBlob;
    const useLightText = resolveUseLightText(cfg, hasBlob);

    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }

    const angle = Math.max(0, Math.min(360, Number(cfg.angle ?? 145)));
    const gradientCss = `linear-gradient(${angle}deg, ${cfg.color1}, ${cfg.color2} 52%, ${cfg.color3})`;

    if (useImage) {
      activeObjectUrl = URL.createObjectURL(blobOverride);
      mediaEl.style.backgroundImage = `url("${activeObjectUrl}")`;
      mediaEl.style.backgroundSize = 'cover';
      mediaEl.style.backgroundPosition = 'center';
    } else {
      mediaEl.style.backgroundImage = gradientCss;
      mediaEl.style.backgroundSize = '100% 100%';
    }

    const blurPx = Math.max(0, Math.min(24, Number(cfg.blurPx ?? 0)));
    mediaEl.style.filter = blurPx > 0 ? `blur(${blurPx}px)` : 'none';
    mediaEl.style.transform = blurPx > 0 ? 'scale(1.06)' : 'scale(1)';

    if (auroraEl) {
      auroraEl.style.display = cfg.auroraOrbs ? 'block' : 'none';
    }

    const overlayAlpha = Math.max(0, Math.min(75, Number(cfg.overlayPct ?? 15))) / 100;
    overlayEl.style.background = useLightText
      ? `rgba(6, 10, 20, ${overlayAlpha})`
      : `rgba(255, 255, 255, ${overlayAlpha})`;

    const glassAlpha = Math.max(0.60, Math.min(0.96, Number(cfg.glassOpacityPct ?? 78) / 100));
    const chromeAlpha = Math.min(0.96, glassAlpha + 0.06);
    const subtleAlpha = Math.max(0.42, glassAlpha - 0.16);
    const cardRgb = useLightText ? '15, 23, 42' : '255, 255, 255';
    const subtleRgb = useLightText ? '30, 41, 59' : '248, 250, 252';
    const borderCol = useLightText ? 'rgba(255, 255, 255, 0.16)' : 'rgba(15, 23, 42, 0.11)';
    const borderStrong = useLightText ? 'rgba(255, 255, 255, 0.24)' : 'rgba(15, 23, 42, 0.18)';

    let styleEl = document.getElementById(STYLE_ID);
    if (!styleEl) {
      styleEl = document.createElement('style');
      styleEl.id = STYLE_ID;
      document.head.appendChild(styleEl);
    }

    document.documentElement.classList.add('zcb-active');
    document.documentElement.classList.toggle('zcb-text-light', useLightText);
    document.documentElement.classList.toggle('zcb-text-dark', !useLightText);

    styleEl.textContent = `
      #${LAYER_ID} {
        position: fixed;
        inset: 0;
        z-index: 0;
        pointer-events: none;
        overflow: hidden;
      }
      #${LAYER_ID} .zcb-media {
        position: absolute;
        inset: -28px;
        background-repeat: no-repeat;
        transition: filter 0.22s ease, transform 0.22s ease;
      }
      #${LAYER_ID} .zcb-overlay {
        position: absolute;
        inset: 0;
        transition: background 0.22s ease;
      }
      #${LAYER_ID} .zcb-aurora {
        position: absolute;
        inset: 0;
        overflow: hidden;
      }
      #${LAYER_ID} .zcb-orb {
        position: absolute;
        border-radius: 9999px;
        filter: blur(85px);
        opacity: 0.42;
        animation: zcbOrbFloat 16s ease-in-out infinite alternate;
      }
      #${LAYER_ID} .zcb-orb-1 {
        width: 420px; height: 420px; top: -80px; left: -60px;
        background: radial-gradient(circle, ${cfg.color1}, transparent 70%);
      }
      #${LAYER_ID} .zcb-orb-2 {
        width: 460px; height: 460px; top: 18%; right: -90px;
        background: radial-gradient(circle, ${cfg.color2}, transparent 70%);
        animation-delay: -5s;
      }
      #${LAYER_ID} .zcb-orb-3 {
        width: 400px; height: 400px; bottom: -90px; left: 28%;
        background: radial-gradient(circle, ${cfg.color3}, transparent 70%);
        animation-delay: -10s;
      }
      @keyframes zcbOrbFloat {
        0% { transform: translate3d(0, 0, 0) scale(1); }
        100% { transform: translate3d(28px, -24px, 0) scale(1.1); }
      }
      html.zcb-active,
      html.zcb-active body {
        background: transparent !important;
        background-color: transparent !important;
        --text-primary: ${useLightText ? '#F8FAFC' : '#0F1115'};
        --text-secondary: ${useLightText ? '#CBD5E1' : '#374151'};
        --text-muted: ${useLightText ? '#94A3B8' : '#4B5563'};
        --bg-elevated-solid: ${useLightText ? '#111827' : '#FFFFFF'};
        --bg-subtle: rgba(${subtleRgb}, ${subtleAlpha});
        --bg-hover: ${useLightText ? 'rgba(255, 255, 255, 0.08)' : 'rgba(15, 23, 42, 0.06)'};
        --bg-input: ${useLightText ? 'rgba(15, 23, 42, 0.82)' : 'rgba(255, 255, 255, 0.88)'};
        --border-glass: ${borderCol};
        --border-strong: ${borderStrong};
      }
      html.zcb-active .aurora-bg {
        display: none !important;
      }
      html.zcb-active #app-shell {
        position: relative;
        z-index: 1;
        background: transparent !important;
      }
      html.zcb-active .glass-card,
      html.zcb-active .luxury-card,
      html.zcb-active #ws-overview #hero-section {
        background: rgba(${cardRgb}, ${glassAlpha}) !important;
        backdrop-filter: blur(22px) saturate(185%) !important;
        -webkit-backdrop-filter: blur(22px) saturate(185%) !important;
        border-color: ${borderCol} !important;
      }
      html.zcb-active .studio-sidebar,
      html.zcb-active .studio-topbar,
      html.zcb-active .mobile-bottom-nav {
        background: rgba(${cardRgb}, ${chromeAlpha}) !important;
        backdrop-filter: blur(24px) saturate(190%) !important;
        -webkit-backdrop-filter: blur(24px) saturate(190%) !important;
        border-color: ${borderCol} !important;
      }
      html.zcb-active .surface-subtle {
        background: rgba(${subtleRgb}, ${subtleAlpha}) !important;
        border-color: ${borderCol} !important;
      }
      html.zcb-active .modal-backdrop .glass-card,
      html.zcb-active #auth-modal-box,
      html.zcb-active #spotlight-modal > div,
      html.zcb-active #yt-modal-box,
      html.zcb-active #drill-modal-box,
      html.zcb-active #placement-modal-box,
      html.zcb-active #qr-modal-box,
      html.zcb-active #ocr-modal-box,
      html.zcb-active #mobile-sheet-box,
      html.zcb-active #skin-dropdown,
      html.zcb-active #word-popup,
      html.zcb-active #zcb-studio-box {
        background: ${useLightText ? 'rgba(15, 23, 42, 0.96)' : 'rgba(255, 255, 255, 0.96)'} !important;
        backdrop-filter: blur(24px) !important;
        -webkit-backdrop-filter: blur(24px) !important;
        border-color: ${borderStrong} !important;
      }
      ${useLightText ? `
      html.zcb-active.zcb-text-light .text-indigo-700,
      html.zcb-active.zcb-text-light .text-indigo-800 { color: #A5B4FC !important; }
      html.zcb-active.zcb-text-light .text-emerald-700 { color: #6EE7B7 !important; }
      html.zcb-active.zcb-text-light .text-amber-800,
      html.zcb-active.zcb-text-light .text-amber-700 { color: #FCD34D !important; }
      html.zcb-active.zcb-text-light .text-rose-700 { color: #FDA4AF !important; }
      ` : ''}
    `;
  }

  async function applySavedBg() {
    const scopedKey = getScopedBgKey();
    lastScopedKey = scopedKey;
    const cfg = loadSavedConfig();
    if (!cfg.enabled) {
      removeBgDom();
      return;
    }
    let blob = null;
    if (cfg.sourceType === 'image' && cfg.hasImage) {
      const rec = await idbGetMedia(scopedKey);
      if (rec?.blob) {
        blob = rec.blob;
        if (rec.isDark !== undefined) cfg.imageIsDark = Boolean(rec.isDark);
      } else {
        cfg.sourceType = 'gradient';
      }
    }
    renderBackgroundVisual(cfg, blob);
  }

  async function refreshForCurrentUser() {
    const currentKey = getScopedBgKey();
    if (currentKey !== lastScopedKey) {
      await applySavedBg();
    } else {
      await applySavedBg();
    }
  }

  async function resetBg(silent = false) {
    const scopedKey = getScopedBgKey();
    localStorage.removeItem(scopedKey);
    await idbDeleteMedia(scopedKey);
    removeBgDom();
    if (!silent) {
      toast('Đã khôi phục nền gốc của Zopalish.', 'info');
    }
  }

  function closeStudio(revert = true) {
    const modal = document.getElementById(MODAL_ID);
    if (modal) {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    }
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = null;
    }
    if (revert) {
      applySavedBg();
    }
    studioDraft = null;
    studioPendingBlob = undefined;
  }

  async function previewDraft() {
    if (!studioDraft) return;
    let blob = null;
    if (studioDraft.sourceType === 'image') {
      if (studioPendingBlob instanceof Blob) {
        blob = studioPendingBlob;
      } else if (studioPendingBlob === undefined && studioDraft.hasImage) {
        const rec = await idbGetMedia(getScopedBgKey());
        blob = rec?.blob || null;
      }
    }
    renderBackgroundVisual({ ...studioDraft, enabled: true }, blob);
  }

  async function openStudio() {
    studioDraft = loadSavedConfig();
    studioDraft.enabled = true;
    studioPendingBlob = undefined;
    studioActiveTab = studioDraft.sourceType === 'image' && studioDraft.hasImage ? 'image' : 'gradient';

    let existingBlob = null;
    if (studioDraft.hasImage) {
      const rec = await idbGetMedia(getScopedBgKey());
      if (rec?.blob) existingBlob = rec.blob;
    }

    let modal = document.getElementById(MODAL_ID);
    if (!modal) {
      modal = document.createElement('div');
      modal.id = MODAL_ID;
      modal.className = 'fixed inset-0 z-[115] hidden items-center justify-center p-3 sm:p-5 modal-backdrop overflow-y-auto';
      modal.innerHTML = `<div id="zcb-studio-box" class="glass-card w-full max-w-2xl max-h-[92dvh] overflow-y-auto border border-[var(--border-strong)] p-5 sm:p-6 my-auto space-y-5"></div>`;
      document.body.appendChild(modal);
      modal.addEventListener('click', (e) => {
        if (e.target === modal) closeStudio(true);
      });
    }

    const box = document.getElementById('zcb-studio-box');
    if (!box) return;

    const renderStudioBody = () => {
      const hasPreviewBlob =
        studioPendingBlob instanceof Blob ? studioPendingBlob : studioPendingBlob === null ? null : existingBlob;
      if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl);
        previewObjectUrl = null;
      }
      if (hasPreviewBlob) {
        previewObjectUrl = URL.createObjectURL(hasPreviewBlob);
      }

      const gradStyle = `linear-gradient(${studioDraft.angle}deg, ${studioDraft.color1}, ${studioDraft.color2} 52%, ${studioDraft.color3})`;

      box.innerHTML = `
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-indigo-500/12 text-indigo-600 text-[11px] font-bold mb-1">
              🎨 Custom Studio • Lưu riêng theo tài khoản
            </div>
            <h3 class="text-lg sm:text-xl font-extrabold text-theme-primary">Tự tạo nền &amp; Kính mờ Liquid Glass</h3>
            <p class="text-xs text-theme-muted mt-0.5">Ảnh được nén tối đa 1440px ngay trên trình duyệt (IndexedDB) — bảo mật 100%, không gửi lên máy chủ.</p>
          </div>
          <button type="button" id="zcb-close-btn" class="p-2 rounded-xl surface-subtle text-theme-muted hover:text-theme-primary shrink-0" aria-label="Đóng">✕</button>
        </div>

        <div class="flex items-center gap-2 p-1 rounded-full surface-subtle border border-[var(--border-glass)] w-fit max-w-full overflow-x-auto">
          <button type="button" data-zcbtab="image" class="zcb-tab-btn px-3.5 py-1.5 rounded-full text-xs font-bold whitespace-nowrap transition ${studioActiveTab === 'image' ? 'bg-carbon text-white' : 'text-theme-muted hover:text-theme-primary'}">🖼️ Ảnh nền riêng</button>
          <button type="button" data-zcbtab="gradient" class="zcb-tab-btn px-3.5 py-1.5 rounded-full text-xs font-bold whitespace-nowrap transition ${studioActiveTab === 'gradient' ? 'bg-carbon text-white' : 'text-theme-muted hover:text-theme-primary'}">🌈 Pha màu Gradient &amp; Aurora</button>
        </div>

        ${studioActiveTab === 'image' ? `
          <div class="space-y-3">
            <label id="zcb-dropzone" class="block p-5 rounded-2xl border-2 border-dashed border-[var(--border-strong)] hover:border-indigo-500 surface-subtle text-center cursor-pointer transition space-y-2">
              <input id="zcb-file-input" type="file" accept="image/*" class="hidden" />
              <div class="text-2xl">📸</div>
              <div class="text-xs sm:text-sm font-bold text-theme-primary">Chạm để chọn ảnh hoặc kéo thả ảnh vào đây</div>
              <div class="text-[11px] text-theme-muted">Hỗ trợ JPG, PNG, WebP • Tự động nén JPEG 0.82 ≤ 1440px trong RAM</div>
            </label>
            ${previewObjectUrl ? `
              <div class="relative rounded-2xl overflow-hidden border border-[var(--border-strong)] h-40">
                <img src="${previewObjectUrl}" alt="Xem trước ảnh nền" class="w-full h-full object-cover" />
                <div class="absolute inset-x-0 bottom-0 p-2.5 bg-black/55 backdrop-blur-sm flex items-center justify-between gap-2 text-white text-xs">
                  <span class="font-semibold truncate">✓ Ảnh nền đang được chọn</span>
                  <button type="button" id="zcb-remove-img" class="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-500 font-bold shrink-0">Xóa ảnh</button>
                </div>
              </div>
            ` : `
              <div class="p-3 rounded-xl surface-subtle text-xs text-theme-muted text-center">Chưa có ảnh nền riêng. Bạn có thể tải ảnh lên hoặc chuyển sang tab Pha màu Gradient.</div>
            `}
          </div>
        ` : `
          <div class="space-y-4">
            <div class="h-24 rounded-2xl border border-[var(--border-strong)] relative overflow-hidden" style="background: ${gradStyle}">
              <div class="absolute bottom-2 left-3 px-2.5 py-1 rounded-full bg-black/45 text-white text-[11px] font-mono backdrop-blur-md">
                ${studioDraft.angle}° • ${escapeHtml(studioDraft.color1)} → ${escapeHtml(studioDraft.color2)} → ${escapeHtml(studioDraft.color3)}
              </div>
            </div>
            <div class="grid grid-cols-3 gap-2.5">
              <label class="p-2.5 rounded-xl surface-subtle border border-[var(--border-glass)] flex items-center justify-between gap-2 text-xs font-semibold text-theme-primary min-w-0">
                <span class="truncate">Màu 1</span>
                <input type="color" id="zcb-c1" value="${escapeHtml(studioDraft.color1)}" class="w-8 h-7 rounded cursor-pointer bg-transparent border-0" />
              </label>
              <label class="p-2.5 rounded-xl surface-subtle border border-[var(--border-glass)] flex items-center justify-between gap-2 text-xs font-semibold text-theme-primary min-w-0">
                <span class="truncate">Màu 2</span>
                <input type="color" id="zcb-c2" value="${escapeHtml(studioDraft.color2)}" class="w-8 h-7 rounded cursor-pointer bg-transparent border-0" />
              </label>
              <label class="p-2.5 rounded-xl surface-subtle border border-[var(--border-glass)] flex items-center justify-between gap-2 text-xs font-semibold text-theme-primary min-w-0">
                <span class="truncate">Màu 3</span>
                <input type="color" id="zcb-c3" value="${escapeHtml(studioDraft.color3)}" class="w-8 h-7 rounded cursor-pointer bg-transparent border-0" />
              </label>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
              <label class="p-3 rounded-xl surface-subtle border border-[var(--border-glass)] space-y-1.5">
                <div class="flex justify-between text-xs font-semibold text-theme-primary">
                  <span>Góc xoay Gradient</span>
                  <span id="zcb-angle-val" class="font-mono text-indigo-500">${studioDraft.angle}°</span>
                </div>
                <input id="zcb-angle" type="range" min="0" max="360" value="${studioDraft.angle}" class="w-full accent-indigo-600" />
              </label>
              <label class="p-3 rounded-xl surface-subtle border border-[var(--border-glass)] flex items-center justify-between gap-2 cursor-pointer">
                <div>
                  <div class="text-xs font-bold text-theme-primary">Animated Aurora Orbs</div>
                  <div class="text-[11px] text-theme-muted">Quả cầu cực quang chuyển động mượt</div>
                </div>
                <input id="zcb-aurora" type="checkbox" ${studioDraft.auroraOrbs ? 'checked' : ''} class="w-4 h-4 accent-indigo-600" />
              </label>
            </div>
          </div>
        `}

        <div class="space-y-2">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">8 Bộ Preset Đẹp Mắt</div>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            ${PRESETS.map((p) => `
              <button type="button" data-preset="${p.id}" class="zcb-preset-btn p-2 rounded-xl border text-left transition ${studioDraft.presetId === p.id && studioDraft.sourceType === 'gradient' ? 'border-indigo-500 ring-2 ring-indigo-500/30' : 'border-[var(--border-glass)] hover:border-indigo-400'} surface-subtle min-w-0">
                <div class="h-8 rounded-lg mb-1.5 border border-black/10" style="background: linear-gradient(${p.angle}deg, ${p.c1}, ${p.c2}, ${p.c3})"></div>
                <div class="text-[11px] font-bold text-theme-primary truncate">${escapeHtml(p.name)}</div>
              </button>
            `).join('')}
          </div>
        </div>

        <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Thanh trượt Kính &amp; Độ mờ</div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label class="space-y-1">
              <div class="flex justify-between text-xs font-semibold text-theme-primary">
                <span>Độ nhòe nền (Blur)</span>
                <span id="zcb-blur-val" class="font-mono text-indigo-500">${studioDraft.blurPx}px</span>
              </div>
              <input id="zcb-blur" type="range" min="0" max="24" value="${studioDraft.blurPx}" class="w-full accent-indigo-600" />
            </label>
            <label class="space-y-1">
              <div class="flex justify-between text-xs font-semibold text-theme-primary">
                <span>Lớp phủ (Dim/Light)</span>
                <span id="zcb-overlay-val" class="font-mono text-indigo-500">${studioDraft.overlayPct}%</span>
              </div>
              <input id="zcb-overlay" type="range" min="0" max="75" value="${studioDraft.overlayPct}" class="w-full accent-indigo-600" />
            </label>
            <label class="space-y-1">
              <div class="flex justify-between text-xs font-semibold text-theme-primary">
                <span>Độ đặc thẻ kính</span>
                <span id="zcb-glass-val" class="font-mono text-indigo-500">${studioDraft.glassOpacityPct}%</span>
              </div>
              <input id="zcb-glass" type="range" min="60" max="96" value="${studioDraft.glassOpacityPct}" class="w-full accent-indigo-600" />
            </label>
          </div>
          <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span class="text-xs font-semibold text-theme-primary">Độ tương phản chữ:</span>
            <div class="flex items-center gap-1.5">
              ${[
                { id: 'auto', label: '✨ Auto' },
                { id: 'dark', label: '🖋️ Chữ tối' },
                { id: 'light', label: '💡 Chữ sáng' },
              ].map((tm) => `
                <button type="button" data-tmode="${tm.id}" class="zcb-tmode-btn px-3 py-1 rounded-full text-xs font-bold border transition ${studioDraft.textMode === tm.id ? 'bg-indigo-600 text-white border-indigo-600' : 'surface-subtle text-theme-secondary border-[var(--border-glass)]'}">${tm.label}</button>
              `).join('')}
            </div>
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border-glass)]">
          <button type="button" id="zcb-reset-btn" class="px-4 py-2.5 rounded-xl surface-subtle border border-[var(--border-glass)] hover:border-rose-500 text-xs font-bold text-rose-600">Khôi phục nền gốc</button>
          <div class="flex items-center gap-2">
            <button type="button" id="zcb-cancel-btn" class="px-4 py-2.5 rounded-xl surface-subtle text-xs font-bold text-theme-secondary">Đóng</button>
            <button type="button" id="zcb-apply-btn" class="px-5 py-2.5 rounded-xl bg-carbon text-white text-xs sm:text-sm font-bold shadow-lg hover:opacity-90 transition">Áp dụng ngay</button>
          </div>
        </div>
      `;

      box.querySelector('#zcb-close-btn')?.addEventListener('click', () => closeStudio(true));
      box.querySelector('#zcb-cancel-btn')?.addEventListener('click', () => closeStudio(true));

      box.querySelectorAll('.zcb-tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          studioActiveTab = btn.dataset.zcbtab;
          if (studioActiveTab === 'gradient') studioDraft.sourceType = 'gradient';
          else if (hasPreviewBlob) studioDraft.sourceType = 'image';
          renderStudioBody();
          previewDraft();
        });
      });

      const handleFile = async (file) => {
        if (!file) return;
        try {
          const { blob, isDark } = await compressImageInRam(file);
          studioPendingBlob = blob;
          studioDraft.sourceType = 'image';
          studioDraft.hasImage = true;
          studioDraft.imageIsDark = isDark;
          renderStudioBody();
          await previewDraft();
          toast('Đã nén ảnh nền mượt mà (≤1440px JPEG)!', 'success');
        } catch (err) {
          toast(err.message || 'Không xử lý được ảnh.', 'error');
        }
      };

      const fileInput = box.querySelector('#zcb-file-input');
      fileInput?.addEventListener('change', () => handleFile(fileInput.files?.[0]));

      const dz = box.querySelector('#zcb-dropzone');
      dz?.addEventListener('dragover', (e) => {
        e.preventDefault();
        dz.classList.add('border-indigo-500');
      });
      dz?.addEventListener('dragleave', () => dz.classList.remove('border-indigo-500'));
      dz?.addEventListener('drop', (e) => {
        e.preventDefault();
        dz.classList.remove('border-indigo-500');
        handleFile(e.dataTransfer?.files?.[0]);
      });

      box.querySelector('#zcb-remove-img')?.addEventListener('click', () => {
        studioPendingBlob = null;
        studioDraft.hasImage = false;
        studioDraft.sourceType = 'gradient';
        renderStudioBody();
        previewDraft();
      });

      const bindColor = (id, key) => {
        box.querySelector(id)?.addEventListener('input', (e) => {
          studioDraft[key] = e.target.value;
          studioDraft.sourceType = 'gradient';
          studioDraft.presetId = 'custom';
          previewDraft();
        });
      };
      bindColor('#zcb-c1', 'color1');
      bindColor('#zcb-c2', 'color2');
      bindColor('#zcb-c3', 'color3');

      box.querySelector('#zcb-angle')?.addEventListener('input', (e) => {
        studioDraft.angle = Number(e.target.value);
        studioDraft.sourceType = 'gradient';
        const vEl = box.querySelector('#zcb-angle-val');
        if (vEl) vEl.textContent = `${studioDraft.angle}°`;
        previewDraft();
      });

      box.querySelector('#zcb-aurora')?.addEventListener('change', (e) => {
        studioDraft.auroraOrbs = Boolean(e.target.checked);
        previewDraft();
      });

      box.querySelectorAll('.zcb-preset-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const p = PRESETS.find((x) => x.id === btn.dataset.preset);
          if (!p) return;
          studioDraft.sourceType = 'gradient';
          studioDraft.presetId = p.id;
          studioDraft.color1 = p.c1;
          studioDraft.color2 = p.c2;
          studioDraft.color3 = p.c3;
          studioDraft.angle = p.angle;
          studioDraft.auroraOrbs = p.aurora;
          studioActiveTab = 'gradient';
          renderStudioBody();
          previewDraft();
        });
      });

      box.querySelector('#zcb-blur')?.addEventListener('input', (e) => {
        studioDraft.blurPx = Number(e.target.value);
        const el = box.querySelector('#zcb-blur-val');
        if (el) el.textContent = `${studioDraft.blurPx}px`;
        previewDraft();
      });
      box.querySelector('#zcb-overlay')?.addEventListener('input', (e) => {
        studioDraft.overlayPct = Number(e.target.value);
        const el = box.querySelector('#zcb-overlay-val');
        if (el) el.textContent = `${studioDraft.overlayPct}%`;
        previewDraft();
      });
      box.querySelector('#zcb-glass')?.addEventListener('input', (e) => {
        studioDraft.glassOpacityPct = Number(e.target.value);
        const el = box.querySelector('#zcb-glass-val');
        if (el) el.textContent = `${studioDraft.glassOpacityPct}%`;
        previewDraft();
      });

      box.querySelectorAll('.zcb-tmode-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          studioDraft.textMode = btn.dataset.tmode;
          renderStudioBody();
          previewDraft();
        });
      });

      box.querySelector('#zcb-reset-btn')?.addEventListener('click', async () => {
        await resetBg(false);
        closeStudio(false);
      });

      box.querySelector('#zcb-apply-btn')?.addEventListener('click', async () => {
        const scopedKey = getScopedBgKey();
        try {
          if (studioPendingBlob instanceof Blob) {
            await idbPutMedia(scopedKey, studioPendingBlob, studioDraft.imageIsDark);
            studioDraft.hasImage = true;
          } else if (studioPendingBlob === null) {
            await idbDeleteMedia(scopedKey);
            studioDraft.hasImage = false;
            if (studioDraft.sourceType === 'image') studioDraft.sourceType = 'gradient';
          }
          studioDraft.enabled = true;
          saveConfig(studioDraft);
          await applySavedBg();
          window.OmniSFX?.play?.('success');
          toast('Đã lưu & áp dụng nền riêng cho tài khoản của bạn!', 'success');
          closeStudio(false);
        } catch (err) {
          toast(err.message || 'Không thể lưu giao diện nền.', 'error');
        }
      });
    };

    modal.classList.remove('hidden');
    modal.classList.add('flex');
    renderStudioBody();
    await previewDraft();
  }

  document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => { applySavedBg(); }, 40);
  });

  window.addEventListener('zopalish:cefr-change', () => {
    refreshForCurrentUser();
  });

  window.OmniCustomBg = {
    openStudio,
    applySavedBg,
    resetBg,
    refreshForCurrentUser,
  };
})();
