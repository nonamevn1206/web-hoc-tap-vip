/* ==========================================================================
   OmniEnglish AI — API Client, 3-Accent Neural Audio/TTS & UI Helpers
   ========================================================================== */
(function () {
  'use strict';

  const API_BASE = '';

  const OmniState = {
    theme: localStorage.getItem('omni_theme') || 'aurora',
    sfxMuted: localStorage.getItem('omni_sfx_muted') === '1',
    activeView: localStorage.getItem('omni_active_view') || 'dashboard',
    profile: { streak_days: 1, xp: 0, level: 1, total_minutes: 0 },
    decks: [],
    dashboardData: null,
    ytLessons: [],
    grammarModules: [],
    examsList: [],
  };

  async function request(method, path, body = null) {
    const opts = {
      method,
      headers: { 'Content-Type': 'application/json' },
    };
    if (body !== null) {
      opts.body = JSON.stringify(body);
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
    return res.json();
  }

  const OmniAPI = {
    get: (path) => request('GET', path),
    post: (path, body = {}) => request('POST', path, body),
  };

  /* ---------------- 3-Accent Neural Audio & Speech Synthesis ---------------- */
  let currentAudioEl = null;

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
    },

    speak(text, accent = 'en-US', rate = 0.96) {
      if (!text || !('speechSynthesis' in window)) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(String(text));
        const normAccent = accent === 'UK' || accent === 'en-GB' ? 'en-GB' : 'en-US';
        utter.lang = normAccent;
        utter.rate = rate;
        const voices = window.speechSynthesis.getVoices() || [];
        const preferred = voices.find((v) => v.lang.toLowerCase().startsWith(normAccent.toLowerCase()))
          || voices.find((v) => v.lang.toLowerCase().startsWith('en'));
        if (preferred) utter.voice = preferred;
        window.speechSynthesis.speak(utter);
      } catch (_) {}
    },

    playUrl(url, fallbackText = '', accent = 'en-US', rate = 0.96, onEnd = null) {
      this.stop();
      if (url) {
        try {
          const audio = new Audio(url);
          currentAudioEl = audio;
          if (onEnd) {
            audio.addEventListener('ended', onEnd, { once: true });
          }
          audio.play().catch(() => {
            if (fallbackText) this.speak(fallbackText, accent, rate);
            if (onEnd) setTimeout(onEnd, 700);
          });
          return audio;
        } catch (_) {}
      }
      if (fallbackText) this.speak(fallbackText, accent, rate);
      if (onEnd) setTimeout(onEnd, 700);
      return null;
    },

    playAudio(audioUrl, fallbackText = '', accent = 'en-US') {
      return this.playUrl(audioUrl, fallbackText, accent, 0.96);
    },

    playWordAccent(word, accent = 'US', slow = false) {
      if (!word) return null;
      const clean = String(word).trim();
      const acc = String(accent || 'US').toUpperCase() === 'UK' ? 'UK' : 'US';
      if (slow) {
        const ttsUrl = `/api/audio/tts?text=${encodeURIComponent(clean)}&accent=${acc}&rate=-35%`;
        return this.playUrl(ttsUrl, clean, acc === 'UK' ? 'en-GB' : 'en-US', 0.65);
      }
      const wordUrl = `/api/audio/word/${encodeURIComponent(clean)}?accent=${acc}`;
      return this.playUrl(wordUrl, clean, acc === 'UK' ? 'en-GB' : 'en-US', 0.96);
    },

    playNeuralTts(text, accent = 'US', rateParam = '0%', onEnd = null) {
      if (!text) return null;
      const acc = String(accent || 'US').toUpperCase() === 'UK' ? 'UK' : 'US';
      const url = `/api/audio/tts?text=${encodeURIComponent(String(text))}&accent=${acc}&rate=${encodeURIComponent(rateParam)}`;
      const fallbackRate = String(rateParam).includes('-') ? 0.65 : 0.96;
      return this.playUrl(url, String(text), acc === 'UK' ? 'en-GB' : 'en-US', fallbackRate, onEnd);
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
    const colors = {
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
    const isLight = document.documentElement.classList.contains('theme-daylight');
    const cls = (isLight ? lightColors : colors)[type] || (isLight ? lightColors.info : colors.info);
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
    const palette = ['#6366F1', '#10B981', '#06B6D4', '#F59E0B', '#F43F5E', '#8B5CF6'];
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
  }

  window.OmniState = OmniState;
  window.OmniAPI = OmniAPI;
  if (!window.OmniSFX) {
    window.OmniSFX = { play: () => {}, isMuted: () => true, setMuted: () => true, toggleMute: () => true };
  }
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
