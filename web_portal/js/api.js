/* ==========================================================================
   OmniEnglish AI V9.0 — API Client, RAM Audio Preloader & MediaSession API
   ========================================================================== */
(function () {
  'use strict';

  const API_BASE = '';

  const OmniState = {
    skin: localStorage.getItem('omni_skin') || 'editorial-light',
    theme: localStorage.getItem('omni_theme') || 'daylight',
    sfxMuted: localStorage.getItem('omni_sfx_muted') === '1',
    activeView: localStorage.getItem('omni_active_view') || 'dashboard',
    profile: { streak_days: 1, xp: 0, level: 1, total_minutes: 0 },
    decks: [],
    dashboardData: null,
    ytLessons: [],
    grammarModules: [],
    examsList: [],
  };

  function buildAuthHeaders(extra = {}) {
    const vaultHeaders = window.OmniVault?.getAuthHeaders ? window.OmniVault.getAuthHeaders() : {};
    return { ...vaultHeaders, ...extra };
  }

  async function request(method, path, body = null, isFormData = false) {
    const headers = buildAuthHeaders(isFormData ? {} : { 'Content-Type': 'application/json' });
    const opts = { method, headers };
    if (body !== null) {
      opts.body = isFormData ? body : JSON.stringify(body);
    }
    const res = await fetch(`${API_BASE}${path}`, opts);
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        detail = errJson.detail || errJson.message || detail;
      } catch (_) {}
      throw new Error(detail);
    }
    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) return res.json();
    return res.text();
  }

  const OmniAPI = {
    get: (path) => request('GET', path),
    post: (path, body = {}) => request('POST', path, body),
    del: (path) => request('DELETE', path),
    upload: (path, formData) => request('POST', path, formData, true),
  };

  /* ---------------- Client RAM Audio Preloader & MediaSession ---------------- */
  const audioBlobCache = new Map(); // url -> objectUrl
  const MAX_AUDIO_CACHE = 48;
  let currentAudioEl = null;

  function cacheAudioBlob(url, blobUrl) {
    if (audioBlobCache.has(url)) {
      audioBlobCache.delete(url);
    }
    audioBlobCache.set(url, blobUrl);
    if (audioBlobCache.size > MAX_AUDIO_CACHE) {
      const oldestKey = audioBlobCache.keys().next().value;
      const oldUrl = audioBlobCache.get(oldestKey);
      audioBlobCache.delete(oldestKey);
      if (oldUrl && oldUrl.startsWith('blob:')) {
        try { URL.revokeObjectURL(oldUrl); } catch (_) {}
      }
    }
  }

  async function resolveCachedAudioUrl(url) {
    if (!url || !url.startsWith('/api/audio/')) return url;
    if (audioBlobCache.has(url)) {
      const hit = audioBlobCache.get(url);
      // refresh LRU position
      audioBlobCache.delete(url);
      audioBlobCache.set(url, hit);
      return hit;
    }
    const res = await fetch(url, { headers: buildAuthHeaders() });
    if (!res.ok) throw new Error(`Audio HTTP ${res.status}`);
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    cacheAudioBlob(url, objUrl);
    return objUrl;
  }

  function updateMediaSession(title, artist = 'OmniEnglish AI Neural Voice') {
    try {
      if (!('mediaSession' in navigator)) return;
      navigator.mediaSession.metadata = new MediaMetadata({
        title: String(title || 'OmniEnglish Audio').slice(0, 80),
        artist,
        album: 'OmniEnglish AI V9.0',
      });
      navigator.mediaSession.setActionHandler('play', () => {
        currentAudioEl?.play?.().catch(() => {});
        navigator.mediaSession.playbackState = 'playing';
      });
      navigator.mediaSession.setActionHandler('pause', () => {
        currentAudioEl?.pause?.();
        navigator.mediaSession.playbackState = 'paused';
      });
      navigator.mediaSession.setActionHandler('stop', () => {
        OmniTTS.stop();
        navigator.mediaSession.playbackState = 'none';
      });
    } catch (_) {}
  }

  const OmniTTS = {
    stop() {
      if (currentAudioEl) {
        try {
          currentAudioEl.pause();
          currentAudioEl.currentTime = 0;
        } catch (_) {}
        currentAudioEl = null;
      }
      if ('speechSynthesis' in window) {
        try { window.speechSynthesis.cancel(); } catch (_) {}
      }
      try {
        if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'none';
      } catch (_) {}
    },

    speak(text, accent = 'en-US', rate = 0.96, onEnd = null) {
      if (!text || !('speechSynthesis' in window)) {
        if (onEnd) setTimeout(onEnd, 400);
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(String(text));
        const acc = String(accent || '').toUpperCase();
        const normAccent = acc === 'UK' || acc === 'EN-GB' ? 'en-GB' : (acc === 'AU' || acc === 'EN-AU' ? 'en-AU' : 'en-US');
        utter.lang = normAccent;
        utter.rate = rate;
        const voices = window.speechSynthesis.getVoices() || [];
        const preferred = voices.find((v) => v.lang.toLowerCase().startsWith(normAccent.toLowerCase()))
          || voices.find((v) => v.lang.toLowerCase().startsWith('en'));
        if (preferred) utter.voice = preferred;
        if (onEnd) utter.onend = onEnd;
        utter.onerror = () => { if (onEnd) onEnd(); };
        window.speechSynthesis.speak(utter);
      } catch (_) {
        if (onEnd) setTimeout(onEnd, 400);
      }
    },

    async preload(url) {
      try {
        await resolveCachedAudioUrl(url);
      } catch (_) {}
    },

    playUrl(url, fallbackText = '', accent = 'en-US', rate = 0.96, onEnd = null, label = '') {
      this.stop();
      updateMediaSession(label || fallbackText || 'OmniEnglish Audio', `Giọng ${accent}`);
      if (url) {
        const audio = new Audio();
        currentAudioEl = audio;
        let endedFired = false;
        const fireEnd = () => {
          if (endedFired) return;
          endedFired = true;
          if (onEnd) onEnd();
        };
        audio.addEventListener('ended', fireEnd, { once: true });

        resolveCachedAudioUrl(url)
          .then((srcUrl) => {
            if (currentAudioEl !== audio) return;
            audio.src = srcUrl;
            try {
              if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'playing';
            } catch (_) {}
            return audio.play();
          })
          .catch(() => {
            if (currentAudioEl !== audio) return;
            if (fallbackText) this.speak(fallbackText, accent, rate, fireEnd);
            else fireEnd();
          });
        return audio;
      }
      if (fallbackText) this.speak(fallbackText, accent, rate, onEnd);
      else if (onEnd) setTimeout(onEnd, 500);
      return null;
    },

    playAudio(audioUrl, fallbackText = '', accent = 'en-US') {
      return this.playUrl(audioUrl, fallbackText, accent, 0.96);
    },

    playWordAccent(word, accent = 'US', slow = false) {
      if (!word) return null;
      const clean = String(word).trim();
      const accRaw = String(accent || 'US').toUpperCase();
      const acc = accRaw === 'UK' ? 'UK' : (accRaw === 'AU' ? 'AU' : 'US');
      if (slow) {
        const ttsUrl = `/api/audio/tts?text=${encodeURIComponent(clean)}&accent=${acc}&rate=-35%`;
        return this.playUrl(ttsUrl, clean, acc === 'UK' ? 'en-GB' : 'en-US', 0.65, null, clean);
      }
      const wordUrl = `/api/audio/word/${encodeURIComponent(clean)}?accent=${acc}`;
      return this.playUrl(wordUrl, clean, acc === 'UK' ? 'en-GB' : 'en-US', 0.96, null, clean);
    },

    playNeuralTts(text, accent = 'US', rateParam = '0%', onEnd = null, label = '') {
      if (!text) return null;
      const accRaw = String(accent || 'US').toUpperCase();
      const acc = accRaw === 'UK' ? 'UK' : (accRaw === 'AU' ? 'AU' : 'US');
      const url = `/api/audio/tts?text=${encodeURIComponent(String(text))}&accent=${acc}&rate=${encodeURIComponent(rateParam)}`;
      const fallbackRate = String(rateParam).includes('-') ? 0.65 : 0.96;
      const speechAcc = acc === 'UK' ? 'en-GB' : (acc === 'AU' ? 'en-AU' : 'en-US');
      return this.playUrl(url, String(text), speechAcc, fallbackRate, onEnd, label || text);
    },
  };

  /* ---------------- UI Utilities ---------------- */
  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function wrapClickableWords(text) {
    if (!text) return '';
    const raw = String(text);
    const parts = raw.split(/([A-Za-z\u00C0-\u024F\u1E00-\u1EFF][A-Za-z\u00C0-\u024F\u1E00-\u1EFF'-]*)/g);
    return parts.map((part) => {
      if (!part) return '';
      if (/^[A-Za-z][A-Za-z'-]{1,}$/.test(part)) {
        const clean = escapeHtml(part);
        return `<span class="word-clickable" data-word="${clean}">${clean}</span>`;
      }
      return escapeHtml(part);
    }).join('');
  }

  function cefrClass(cefr) {
    const level = String(cefr || 'B1').toUpperCase();
    if (level.startsWith('A1')) return 'cefr-A1';
    if (level.startsWith('A2')) return 'cefr-A2';
    if (level.startsWith('B1')) return 'cefr-B1';
    if (level.startsWith('B2')) return 'cefr-B2';
    if (level.startsWith('C1')) return 'cefr-C1';
    if (level.startsWith('C2')) return 'cefr-C2';
    return 'cefr-B1';
  }

  function formatDuration(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
  }

  function toast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const darkColors = {
      success: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
      error: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
      warning: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
      info: 'border-indigo-500/40 bg-indigo-500/15 text-indigo-300',
    };
    const lightColors = {
      success: 'border-emerald-300 bg-emerald-50 text-emerald-800',
      error: 'border-rose-300 bg-rose-50 text-rose-800',
      warning: 'border-amber-300 bg-amber-50 text-amber-800',
      info: 'border-indigo-300 bg-indigo-50 text-indigo-800',
    };
    const isDark = window.OmniSkin ? window.OmniSkin.isDark() : false;
    const cls = (isDark ? darkColors : lightColors)[type] || (isDark ? darkColors.info : lightColors.info);
    const el = document.createElement('div');
    el.className = `pointer-events-auto px-4 py-3 rounded-xl border backdrop-blur-xl shadow-xl text-xs sm:text-sm font-semibold flex items-center gap-2 transition-all duration-300 ${cls}`;
    el.innerHTML = `<span>${escapeHtml(message)}</span>`;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(8px)';
      setTimeout(() => el.remove(), 260);
    }, 3200);
  }

  function confetti() {
    const canvas = document.getElementById('confetti-canvas');
    if (!canvas) return;
    canvas.classList.remove('hidden');
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    const ctx = canvas.getContext('2d');
    const palette = ['#4F46E5', '#059669', '#0284C7', '#D97706', '#E11D48', '#7C3AED'];
    const particles = Array.from({ length: 85 }, () => ({
      x: Math.random() * canvas.width,
      y: -20 - Math.random() * 140,
      vx: (Math.random() - 0.5) * 6,
      vy: 3 + Math.random() * 5,
      size: 6 + Math.random() * 6,
      rot: Math.random() * Math.PI * 2,
      vrot: (Math.random() - 0.5) * 0.2,
      color: palette[Math.floor(Math.random() * palette.length)],
    }));

    let frame = 0;
    function tick() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      particles.forEach((p) => {
        p.x += p.vx;
        p.y += p.vy;
        p.vy += 0.08;
        p.rot += p.vrot;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.65);
        ctx.restore();
      });
      frame++;
      if (frame < 110) {
        requestAnimationFrame(tick);
      } else {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        canvas.classList.add('hidden');
      }
    }
    requestAnimationFrame(tick);
  }

  function renderLucide() {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons();
    }
  }

  function updateTopbarProfile(profile) {
    if (!profile) return;
    OmniState.profile = { ...OmniState.profile, ...profile };
    const streakEl = document.getElementById('topbar-streak');
    const xpEl = document.getElementById('topbar-xp');
    const lvlEl = document.getElementById('topbar-level');
    if (streakEl) streakEl.textContent = OmniState.profile.streak_days ?? 1;
    if (xpEl) xpEl.textContent = `${OmniState.profile.xp ?? 0} XP`;
    if (lvlEl) lvlEl.textContent = `Lv.${OmniState.profile.level ?? 1}`;
    window.OmniVault?.saveProfileSnapshot?.(OmniState.profile);
  }

  window.OmniState = OmniState;
  window.OmniAPI = OmniAPI;
  window.OmniTTS = OmniTTS;
  window.OmniUI = {
    escapeHtml,
    wrapClickableWords,
    cefrClass,
    formatDuration,
    toast,
    confetti,
    renderLucide,
    updateTopbarProfile,
  };
})();
