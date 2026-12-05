/* ==========================================================================
   OmniEnglish AI V9.0 — API Client, RAM Audio Preloader & MediaSession API
   ========================================================================== */
(function () {
  'use strict';

  const API_BASE = '';

  const VALID_CEFR = ['PRE-A1', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
  function normalizeCefr(lvl) {
    const v = String(lvl || '').trim().toUpperCase();
    return VALID_CEFR.includes(v) ? v : '';
  }
  function getClientUid() {
    let cid = '';
    try {
      cid = localStorage.getItem('zopa_client_uid') || '';
      if (!cid || !/^zopa_[A-Za-z0-9]{8,24}$/.test(cid)) {
        const rand = (window.crypto && crypto.randomUUID)
          ? crypto.randomUUID().replace(/-/g, '').slice(0, 12)
          : (Math.random().toString(36).slice(2) + Date.now().toString(36)).slice(0, 12);
        cid = `zopa_${rand}`;
        localStorage.setItem('zopa_client_uid', cid);
      }
    } catch (_) {
      cid = 'zopa_ephemeral';
    }
    return cid;
  }

  function getScopedCefrKey() {
    const u = window.OmniVault?.getAuthUser?.();
    if (u && u.id) return `zopalish_cefr:${String(u.id)}`;
    return `zopalish_cefr:${getClientUid()}`;
  }

  const OmniState = {
    skin: localStorage.getItem('omni_skin') || 'editorial-light',
    theme: localStorage.getItem('omni_theme') || 'daylight',
    sfxMuted: localStorage.getItem('omni_sfx_muted') === '1',
    activeView: localStorage.getItem('omni_active_view') || 'dashboard',
    globalCefr: normalizeCefr(localStorage.getItem(getScopedCefrKey()) || ''),
    profile: { streak_days: 1, xp: 0, level: 1, total_minutes: 0 },
    decks: [],
    dashboardData: null,
    ytLessons: [],
    grammarModules: [],
    examsList: [],
  };

  function buildAuthHeaders(extra = {}) {
    const vaultHeaders = window.OmniVault?.getAuthHeaders ? window.OmniVault.getAuthHeaders() : {};
    return {
      'X-Zopa-Client-Uid': getClientUid(),
      ...vaultHeaders,
      ...extra,
    };
  }

  async function request(method, path, body = null, isFormData = false) {
    const headers = buildAuthHeaders(isFormData ? {} : { 'Content-Type': 'application/json' });
    const opts = { method, headers, credentials: 'same-origin' };
    if (body !== null) {
      opts.body = isFormData ? body : JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(`${API_BASE}${path}`, opts);
    } catch (firstErr) {
      await new Promise((r) => setTimeout(r, 700));
      try {
        res = await fetch(`${API_BASE}${path}`, opts);
      } catch (_) {
        throw new Error('Không thể kết nối máy chủ (server đang khởi động lại hoặc mất mạng). Vui lòng thử lại sau vài giây.');
      }
    }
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
    put: (path, body = {}) => request('PUT', path, body),
    del: (path) => request('DELETE', path),
    upload: (path, formData) => request('POST', path, formData, true),
    getClientUid,
  };

  /* ---------------- Unified Media Coordinator + OmniTTS State Machine ---------------- */
  const audioBlobCache = new Map(); // url -> objectUrl
  const MAX_AUDIO_CACHE = 48;
  let currentAudioEl = null;
  let currentAudioUrl = '';
  let pendingAudio = null;
  let ttsToken = 0;
  let ttsState = 'idle'; // idle | loading | playing | paused | stopped | error
  let ttsStateListener = null;

  const ZopaMediaController = (() => {
    const handlers = new Map();
    return {
      register(id, stopFn) {
        if (id && typeof stopFn === 'function') handlers.set(id, stopFn);
      },
      unregister(id) {
        handlers.delete(id);
      },
      stopAll(exceptId = '') {
        handlers.forEach((stopFn, id) => {
          if (id !== exceptId) {
            try { stopFn(); } catch (_) {}
          }
        });
        if (exceptId !== 'tts') {
          try { OmniTTS.stop(false); } catch (_) {}
        }
        try {
          if (typeof window.speechSynthesis !== 'undefined') {
            window.speechSynthesis.cancel();
          }
        } catch (_) {}
      },
    };
  })();

  function normalizeTtsRate(rateParam) {
    if (rateParam === null || rateParam === undefined || rateParam === '' || rateParam === '0%') return '+0%';
    if (typeof rateParam === 'number' || /^\d+(?:\.\d+)?$/.test(String(rateParam).trim())) {
      const f = Number(rateParam);
      if (Number.isFinite(f) && f >= 0.25 && f <= 2.5) {
        const pct = Math.max(-60, Math.min(60, Math.round((f - 1.0) * 100)));
        return pct === 0 ? '+0%' : (pct > 0 ? `+${pct}%` : `${pct}%`);
      }
      return '+0%';
    }
    const raw = String(rateParam).trim();
    return /^[+-]?\d{1,2}%$/.test(raw) ? (raw.startsWith('+') || raw.startsWith('-') ? raw : `+${raw}`) : '+0%';
  }

  function normalizeAccentCode(accent) {
    const raw = String(accent || 'US').trim().toUpperCase();
    if (raw === 'VI' || raw === 'VI-VN' || raw === 'VN') return 'VI';
    if (raw === 'UK' || raw === 'GB' || raw === 'EN-GB') return 'UK';
    if (raw === 'AU' || raw === 'EN-AU') return 'AU';
    return 'US';
  }

  function setTtsState(next, listener = ttsStateListener) {
    ttsState = next;
    try { listener?.(next); } catch (_) {}
  }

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

  async function resolveCachedAudioUrl(url, signal) {
    if (!url || !url.startsWith('/api/audio/')) return url;
    if (audioBlobCache.has(url)) {
      const hit = audioBlobCache.get(url);
      audioBlobCache.delete(url);
      audioBlobCache.set(url, hit);
      return hit;
    }
    const attemptFetch = async (timeoutMs) => {
      const controller = new AbortController();
      const relay = () => controller.abort();
      signal?.addEventListener('abort', relay, { once: true });
      if (signal?.aborted) controller.abort();
      const deadline = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetch(url, { headers: buildAuthHeaders(), signal: controller.signal });
        if (!res.ok) throw new Error(`Audio HTTP ${res.status}`);
        const blob = await res.blob();
        if (!blob || blob.size < 256) throw new Error('Empty audio');
        return blob;
      } finally {
        clearTimeout(deadline);
        signal?.removeEventListener('abort', relay);
      }
    };

    let blob;
    try {
      blob = await attemptFetch(9000);
    } catch (firstErr) {
      if (signal?.aborted) throw firstErr;
      blob = await attemptFetch(9000);
    }
    const objUrl = URL.createObjectURL(blob);
    cacheAudioBlob(url, objUrl);
    return objUrl;
  }

  function speakBrowserFallback(text, accent, rateNum = 0.96, onEnd = null, onStateChange = null) {
    if (typeof window === 'undefined' || !('speechSynthesis' in window) || !text) return false;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(String(text));
      const normAcc = normalizeAccentCode(accent);
      const bcp = normAcc === 'UK' ? 'en-GB' : (normAcc === 'AU' ? 'en-AU' : (normAcc === 'VI' ? 'vi-VN' : 'en-US'));
      utter.lang = bcp;
      utter.rate = Math.max(0.6, Math.min(1.4, Number(rateNum) || 0.96));
      const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
      const exactVoice = voices.find((v) => String(v.lang || '').toLowerCase() === bcp.toLowerCase())
        || voices.find((v) => String(v.lang || '').toLowerCase().startsWith(bcp.slice(0, 2).toLowerCase()));
      if (exactVoice) utter.voice = exactVoice;
      utter.onstart = () => setTtsState('playing', onStateChange);
      utter.onend = () => {
        setTtsState('ended', onStateChange);
        onEnd?.();
      };
      utter.onerror = () => {
        setTtsState('error', onStateChange);
        onEnd?.();
      };
      setTtsState('loading', onStateChange);
      window.speechSynthesis.speak(utter);
      return true;
    } catch (_) {
      return false;
    }
  }

  function updateMediaSession(title, artist = 'Zopalish Voice') {
    try {
      if (!('mediaSession' in navigator)) return;
      navigator.mediaSession.metadata = new MediaMetadata({
        title: String(title || 'Zopalish Audio').slice(0, 80),
        artist,
        album: 'Zopalish Studio',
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
    getState() {
      return ttsState;
    },

    stop(notifyCoordinator = true) {
      ttsToken += 1;
      const listener = ttsStateListener;
      ttsStateListener = null;
      pendingAudio?.abort();
      pendingAudio = null;
      currentAudioUrl = '';
      if (currentAudioEl) {
        try {
          currentAudioEl.pause();
          currentAudioEl.removeAttribute('src');
          currentAudioEl.load?.();
        } catch (_) {}
        currentAudioEl = null;
      }
      try {
        if (typeof window.speechSynthesis !== 'undefined') {
          window.speechSynthesis.cancel();
        }
      } catch (_) {}
      try {
        if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'none';
      } catch (_) {}
      setTtsState('stopped', listener);
      if (notifyCoordinator) {
        ZopaMediaController.unregister('tts');
      }
    },

    speak(text, accent = 'US', rate = 0.96, onEnd = null, onStateChange = null) {
      if (!text) {
        if (onEnd) setTimeout(onEnd, 300);
        return null;
      }
      const normAcc = normalizeAccentCode(accent);
      const rateParam = typeof rate === 'number' && rate < 0.8 ? '-35%' : normalizeTtsRate(rate);
      return this.playNeuralTts(String(text), normAcc, rateParam, onEnd, String(text), onStateChange);
    },

    async preload(url) {
      try {
        await resolveCachedAudioUrl(url);
      } catch (_) {}
    },

    playUrl(url, fallbackText = '', accent = 'US', rate = '+0%', onEnd = null, label = '', onStateChange = null) {
      if (url && url === currentAudioUrl && !onEnd && (ttsState === 'loading' || ttsState === 'playing')) {
        this.stop();
        return null;
      }
      ZopaMediaController.stopAll('tts');
      this.stop(false);
      ZopaMediaController.register('tts', () => this.stop(false));
      const myToken = ++ttsToken;
      ttsStateListener = onStateChange;

      updateMediaSession(label || fallbackText || 'Zopalish Audio', `Giọng ${normalizeAccentCode(accent)}`);
      if (url) {
        const audio = new Audio();
        currentAudioEl = audio;
        currentAudioUrl = url;
        const request = new AbortController();
        pendingAudio = request;
        setTtsState('loading', onStateChange);

        const handleFailure = () => {
          if (myToken !== ttsToken || currentAudioEl !== audio) return;
          if (fallbackText && speakBrowserFallback(fallbackText, accent, typeof rate === 'number' ? rate : 0.96, onEnd, onStateChange)) {
            return;
          }
          setTtsState('error', onStateChange);
          this.stop(false);
          toast('Không phát được âm thanh. Bấm để thử lại.', 'error');
          audio.dispatchEvent(new Event('playback-failed'));
          onEnd?.();
        };

        audio.addEventListener('playing', () => {
          if (myToken !== ttsToken || currentAudioEl !== audio) return;
          setTtsState('playing', onStateChange);
        }, { once: true });

        audio.addEventListener('error', handleFailure, { once: true });
        audio.addEventListener('ended', () => {
          if (myToken !== ttsToken || currentAudioEl !== audio) return;
          setTtsState('ended', onStateChange);
          this.stop(false);
          onEnd?.();
        }, { once: true });

        resolveCachedAudioUrl(url, request.signal)
          .then((srcUrl) => {
            if (myToken !== ttsToken || currentAudioEl !== audio || request.signal.aborted) return;
            audio.src = srcUrl;
            try {
              if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'playing';
            } catch (_) {}
            return audio.play();
          })
          .catch((err) => {
            if (myToken !== ttsToken || request.signal.aborted) return;
            handleFailure(err);
          });
        return audio;
      }
      if (fallbackText) return this.speak(fallbackText, accent, rate, onEnd, onStateChange);
      if (onEnd) toast('Thiếu bản ghi âm.', 'warning');
      return null;
    },

    playAudio(audioUrl, fallbackText = '', accent = 'en-US') {
      return this.playUrl(audioUrl, fallbackText, accent, '+0%');
    },

    playWordAccent(word, accent = 'US', slow = false, onStateChange = null) {
      if (!word) return null;
      const clean = String(word).trim();
      const acc = normalizeAccentCode(accent);
      if (slow) {
        const ttsUrl = `/api/audio/tts?text=${encodeURIComponent(clean)}&accent=${acc}&rate=${encodeURIComponent('-35%')}`;
        return this.playUrl(ttsUrl, clean, acc, '-35%', null, clean, onStateChange);
      }
      const wordUrl = `/api/audio/word/${encodeURIComponent(clean)}?accent=${acc}`;
      return this.playUrl(wordUrl, clean, acc, '+0%', null, clean, onStateChange);
    },

    playNeuralTts(text, accent = 'US', rateParam = '+0%', onEnd = null, label = '', onStateChange = null) {
      if (!text) return null;
      const acc = normalizeAccentCode(accent);
      const cleanRate = normalizeTtsRate(rateParam);
      const url = `/api/audio/tts?text=${encodeURIComponent(String(text))}&accent=${acc}&rate=${encodeURIComponent(cleanRate)}`;
      return this.playUrl(url, String(text), acc, cleanRate, onEnd, label || text, onStateChange);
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

  function mountLiquidPills(rootEl) {
    const scope = typeof rootEl === 'string' ? document.querySelector(rootEl) : (rootEl || document);
    if (!scope) return;
    scope.querySelectorAll('.liquid-pill-group').forEach((grp) => {
      let ind = grp.querySelector('.liquid-pill-indicator');
      if (!ind) {
        ind = document.createElement('span');
        ind.className = 'liquid-pill-indicator';
        grp.prepend(ind);
      }
      const btns = Array.from(grp.querySelectorAll('.liquid-pill-btn'));
      const move = () => {
        const activeBtn = btns.find((b) => b.classList.contains('is-active')) || btns[0];
        if (!activeBtn) {
          ind.style.width = '0px';
          return;
        }
        const br = activeBtn.getBoundingClientRect();
        if (br.width > 0) {
          ind.style.width = `${br.width}px`;
          ind.style.height = `${br.height}px`;
          ind.style.transform = `translate3d(${activeBtn.offsetLeft}px, ${activeBtn.offsetTop}px, 0)`;
        }
        btns.forEach((b) => {
          b.style.color = b === activeBtn ? '#FFFFFF' : '';
        });
      };
      requestAnimationFrame(move);
    });
  }

  function setGlobalCefr(lvl) {
    const cefr = normalizeCefr(lvl);
    OmniState.globalCefr = cefr;
    try {
      localStorage.setItem(getScopedCefrKey(), cefr);
    } catch (_) {}
    window.dispatchEvent(new CustomEvent('zopalish:cefr-change', { detail: { cefr } }));
    toast(
      cefr
        ? `Đã kích hoạt lộ trình trình độ ${cefr} trên toàn hệ thống!`
        : 'Đã chuyển bộ lọc toàn hệ thống về Tất cả trình độ (A1–C2).',
      'success'
    );
    return cefr;
  }

  function renderGlassCefrFilterBar(opts = {}) {
    const {
      id = 'glass-cefr-bar',
      activeCefr = '',
      extraControlsHtml = '',
      searchValue = '',
      searchPlaceholder = 'Tìm kiếm...',
      totalLabel = '',
    } = opts;
    const norm = normalizeCefr(activeCefr);
    const levels = ['', ...VALID_CEFR];

    return `
      <div id="${escapeHtml(id)}" data-glass-cefr-bar="1" class="sticky top-2 z-20 rounded-2xl px-3.5 py-2.5 sm:px-4 sm:py-3 backdrop-blur-2xl bg-[var(--bg-elevated-solid)]/85 border border-[var(--border-glass)] shadow-[0_12px_36px_-14px_rgba(15,17,21,0.16)] flex flex-col xl:flex-row xl:items-center justify-between gap-2.5">
        <div class="flex flex-wrap items-center gap-2 min-w-0">
          <div class="liquid-pill-group cefr-pill-row gap-0.5">
            ${levels.map((lvl) => {
              const isAct = norm === lvl;
              return `<button type="button" class="liquid-pill-btn glass-cefr-pill px-2.5 sm:px-3 py-1 rounded-full text-xs font-semibold ${isAct ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}" data-cefr="${lvl}">${lvl || 'Tất cả'}</button>`;
            }).join('')}
          </div>
          ${totalLabel ? `<span class="glass-cefr-total px-2.5 py-1 rounded-full surface-subtle font-mono text-[11px] text-theme-muted whitespace-nowrap">${escapeHtml(totalLabel)}</span>` : ''}
        </div>
        <div class="flex flex-wrap sm:flex-nowrap items-center gap-2">
          ${extraControlsHtml || ''}
          ${searchPlaceholder !== false ? `
            <div class="relative flex-1 sm:w-60 min-w-[170px]">
              <input type="search" data-cefr-search="1" value="${escapeHtml(searchValue || '')}" placeholder="${escapeHtml(searchPlaceholder)}" class="studio-input w-full pl-9 pr-3 py-1.5 text-xs rounded-full" />
              <i data-lucide="search" class="w-3.5 h-3.5 text-theme-muted absolute left-3 top-2 pointer-events-none"></i>
            </div>
          ` : ''}
        </div>
      </div>
    `;
  }

  function bindGlassCefrFilterBar(rootEl, handlers = {}) {
    const scope = typeof rootEl === 'string' ? document.querySelector(rootEl) : (rootEl || document);
    if (!scope) return;
    const { onCefrChange, onSearchChange } = handlers;

    scope.querySelectorAll('[data-glass-cefr-bar="1"]').forEach((bar) => {
      const pills = Array.from(bar.querySelectorAll('.glass-cefr-pill'));
      pills.forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play?.('click');
          const next = normalizeCefr(btn.dataset.cefr || '');
          pills.forEach((p) => {
            const act = p === btn;
            p.classList.toggle('is-active', act);
            p.classList.toggle('text-theme-muted', !act);
            p.classList.toggle('hover:text-theme-primary', !act);
          });
          mountLiquidPills(bar);
          if (typeof onCefrChange === 'function') onCefrChange(next);
        });
      });

      const searchEl = bar.querySelector('[data-cefr-search="1"]');
      if (searchEl && typeof onSearchChange === 'function') {
        let debId = null;
        searchEl.addEventListener('input', (e) => {
          const val = e.target.value.trim();
          clearTimeout(debId);
          debId = setTimeout(() => onSearchChange(val), 240);
        });
      }

      mountLiquidPills(bar);
      setTimeout(() => mountLiquidPills(bar), 80);
    });
  }

  function svgImgFallback(el, label = 'Zopalish Visual') {
    if (!el || el.dataset.svgFallbackApplied) return;
    el.dataset.svgFallbackApplied = '1';
    const txt = String(label || 'Zopalish Visual').replace(/[<>&"']/g, '').slice(0, 36) || 'Zopalish Visual';
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#1E3A8A"/><stop offset="100%" stop-color="#0EA5E9"/></linearGradient></defs><rect width="640" height="360" rx="20" fill="url(#g)"/><circle cx="520" cy="80" r="44" fill="rgba(255,255,255,0.16)"/><path d="M40 280 Q180 185 320 245 T600 225 L600 360 L40 360 Z" fill="rgba(15,23,42,0.22)"/><text x="48" y="185" font-family="system-ui,sans-serif" font-size="26" font-weight="800" fill="#FFFFFF">${txt}</text><text x="48" y="218" font-family="system-ui,sans-serif" font-size="14" fill="rgba(255,255,255,0.86)">Zopalish Visual Illustration</text></svg>`;
    el.onerror = null;
    el.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
    el.style.display = '';
  }

  window.OmniState = OmniState;
  window.OmniAPI = OmniAPI;
  window.OmniTTS = OmniTTS;
  window.ZopaMediaController = ZopaMediaController;
  window.OmniUI = {
    escapeHtml,
    wrapClickableWords,
    cefrClass,
    formatDuration,
    toast,
    confetti,
    renderLucide,
    updateTopbarProfile,
    mountLiquidPills,
    setGlobalCefr,
    renderGlassCefrFilterBar,
    bindGlassCefrFilterBar,
    svgImgFallback,
  };
})();
