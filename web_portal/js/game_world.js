/**
 * Zopalish V5.0 — AAA-Inspired Educational Game World
 * Shared 60fps requestAnimationFrame Canvas Engine, WebAudio SFX,
 * IME-safe Keyboard Controller, Per-User Server Save/Resume, & 7 Flagship Modes.
 */
(() => {
  'use strict';

  const esc = (s) => (window.OmniUI?.escapeHtml ? window.OmniUI.escapeHtml(s) : String(s || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'));
  const notify = (msg, type = 'info') => {
    if (window.OmniUI?.toast) window.OmniUI.toast(msg, type);
  };

  let activeMode = 'hub';
  let activeCefr = 'ALL';
  let worldData = { quests: [], life_scenarios: [], sentences_count: 0 };
  let worldStats = {};
  let sfxEnabled = true;
  let reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Shared runtime controller for clean pause/destroy on route exit
  let runtime = {
    rafId: null,
    paused: false,
    keyHandler: null,
    blurHandler: null,
    visHandler: null,
    audioCtx: null,
    fps: 60,
    onPauseChange: null,
    extraCleanups: [],
  };

  function getAudioCtx() {
    if (!sfxEnabled) return null;
    if (!runtime.audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) runtime.audioCtx = new Ctx();
    }
    if (runtime.audioCtx && runtime.audioCtx.state === 'suspended') {
      runtime.audioCtx.resume().catch(() => {});
    }
    return runtime.audioCtx;
  }

  function playSfx(kind = 'hit') {
    if (!sfxEnabled) return;
    if (window.OmniSFX?.play && (kind === 'click' || kind === 'levelup')) {
      try { window.OmniSFX.play(kind === 'levelup' ? 'correct' : 'click'); } catch (_) {}
    }
    try {
      const ctx = getAudioCtx();
      if (!ctx) return;
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);
      const presets = {
        key: [540, 620, 0.045, 'triangle', 0.04],
        hit: [523.25, 783.99, 0.14, 'sine', 0.09],
        combo: [659.25, 987.77, 0.18, 'triangle', 0.11],
        miss: [220, 140, 0.16, 'sawtooth', 0.07],
        victory: [523.25, 1046.5, 0.28, 'triangle', 0.12],
      };
      const [f0, f1, dur, wave, vol] = presets[kind] || presets.hit;
      osc.type = wave;
      osc.frequency.setValueAtTime(f0, now);
      osc.frequency.exponentialRampToValueAtTime(Math.max(40, f1), now + dur);
      gain.gain.setValueAtTime(vol, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    } catch (_) {}
  }

  function cleanupRuntime(opts = {}) {
    const keepKeyboard = Boolean(opts && opts.keepKeyboard === true);
    if (runtime.rafId) {
      cancelAnimationFrame(runtime.rafId);
      runtime.rafId = null;
    }
    if (!keepKeyboard && runtime.keyHandler) {
      window.removeEventListener('keydown', runtime.keyHandler);
      runtime.keyHandler = null;
    }
    if (runtime.blurHandler) {
      window.removeEventListener('blur', runtime.blurHandler);
      runtime.blurHandler = null;
    }
    if (runtime.visHandler) {
      document.removeEventListener('visibilitychange', runtime.visHandler);
      runtime.visHandler = null;
    }
    runtime.paused = false;
    runtime.onPauseChange = null;
    if (!keepKeyboard && Array.isArray(runtime.extraCleanups)) {
      while (runtime.extraCleanups.length) {
        const fn = runtime.extraCleanups.pop();
        try { if (typeof fn === 'function') fn(); } catch (_) {}
      }
    }
    if (!keepKeyboard) {
      window.ZopaMediaController?.stopAll?.();
    }
  }

  function startCanvasLoop(canvas, stepFn, drawFn, { fpsEl = null, onPauseChange = null } = {}) {
    if (!canvas) return;
    cleanupRuntime({ keepKeyboard: true });
    runtime.paused = false;
    runtime.onPauseChange = onPauseChange;
    const ctx = canvas.getContext('2d');
    let lastTs = performance.now();
    let fpsFrames = 0;
    let fpsAnchor = lastTs;

    runtime.blurHandler = () => {
      if (!runtime.paused) {
        runtime.paused = true;
        runtime.onPauseChange?.(true);
      }
    };
    runtime.visHandler = () => {
      if (document.hidden && !runtime.paused) {
        runtime.paused = true;
        runtime.onPauseChange?.(true);
      }
    };
    window.addEventListener('blur', runtime.blurHandler);
    document.addEventListener('visibilitychange', runtime.visHandler);

    const frame = (ts) => {
      if (!document.body.contains(canvas)) {
        cleanupRuntime();
        return;
      }
      const rawDt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;
      fpsFrames += 1;
      if (ts - fpsAnchor >= 500) {
        runtime.fps = Math.round((fpsFrames * 1000) / (ts - fpsAnchor));
        fpsFrames = 0;
        fpsAnchor = ts;
        if (fpsEl) fpsEl.textContent = `${runtime.fps} FPS`;
      }
      if (!runtime.paused) {
        stepFn(reducedMotion ? rawDt * 0.25 : rawDt, ts);
      }
      drawFn(ctx, canvas.width, canvas.height, runtime.paused, ts);
      runtime.rafId = requestAnimationFrame(frame);
    };
    runtime.rafId = requestAnimationFrame(frame);
  }

  function togglePause() {
    runtime.paused = !runtime.paused;
    runtime.onPauseChange?.(runtime.paused);
    return runtime.paused;
  }

  function bindKeyboard(handler) {
    if (runtime.keyHandler) window.removeEventListener('keydown', runtime.keyHandler);
    runtime.keyHandler = (e) => {
      if (e.isComposing || e.key === 'Process') return;
      if (e.key === 'Escape') {
        e.preventDefault();
        togglePause();
        return;
      }
      const tag = (document.activeElement?.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (runtime.paused) return;
      handler(e);
    };
    window.addEventListener('keydown', runtime.keyHandler);
  }

  async function loadSave(gameId) {
    try {
      const r = await window.OmniAPI.get(`/api/games/save/${encodeURIComponent(gameId)}`);
      return r || { found: false, state: {}, high_score: 0 };
    } catch (_) {
      return { found: false, state: {}, high_score: 0 };
    }
  }

  async function saveProgress(gameId, state, highScore = 0) {
    try {
      return await window.OmniAPI.put(`/api/games/save/${encodeURIComponent(gameId)}`, {
        state: state || {},
        high_score: Math.max(0, Math.round(highScore || 0)),
      });
    } catch (_) {
      return null;
    }
  }

  async function reportRoundComplete(mode, score, correct, total, maxCombo, durationSec) {
    try {
      const res = await window.OmniAPI.post('/api/games/complete', {
        mode,
        cefr: activeCefr,
        score: Math.max(0, Math.round(score)),
        correct: Math.max(0, Math.round(correct)),
        total: Math.max(1, Math.round(total)),
        max_combo: Math.max(0, Math.round(maxCombo)),
        duration_sec: Math.max(1, Math.round(durationSec || 20)),
      });
      if (res?.profile && window.OmniRouter?.setUserProfile) {
        window.OmniRouter.setUserProfile(res.profile);
      }
      return res;
    } catch (_) {
      return null;
    }
  }

  function speak(text, slow = false) {
    if (!text) return;
    if (window.OmniTTS?.playWordAccent) {
      window.OmniTTS.playWordAccent(text, { speed: slow ? 0.65 : 1.0 });
    } else if (window.OmniTTS?.speak) {
      window.OmniTTS.speak(text, slow ? 0.65 : 1.0);
    }
  }

  // -------------------------------------------------------------------------
  // HUB CATALOG & RENDERER
  // -------------------------------------------------------------------------
  const MODES_META = [
    {
      id: 'odyssey',
      title: 'Word Odyssey RPG',
      badge: 'FLAGSHIP 2D RPG',
      desc: 'Khám phá 4 vùng đất A1–C1 bằng phím WASD/Mũi tên, trò chuyện NPC & đánh Boss giữ kho báu.',
      accent: 'from-emerald-500 to-teal-600',
      art: '/assets/v5-game-art/hero_scholar.svg',
      cefr: 'A1–C1',
    },
    {
      id: 'typing_rush',
      title: 'Typing Rush Starfighter',
      badge: '60FPS KEYBOARD RUNNER',
      desc: 'Gõ trực tiếp bàn phím vật lý để bắn hạ thiên thạch & hoàn thiện câu tiếng Anh tính WPM chuẩn.',
      accent: 'from-sky-500 to-indigo-600',
      art: '/assets/v5-game-art/star_ship.svg',
      cefr: 'A1–C1',
    },
    {
      id: 'sentence_builder',
      title: 'Sentence Architect',
      badge: 'SKY BRIDGE BUILDER',
      desc: 'Ghép câu 100% tiếng Anh sạch bằng gõ phím, kéo-thả hoặc chạm thẻ — dựng cầu qua vực.',
      accent: 'from-violet-500 to-fuchsia-600',
      art: '/assets/v5-game-art/bg_clockwork_citadel.svg',
      cefr: 'A1–C1',
    },
    {
      id: 'little_explorers',
      title: 'Little Explorers Lab',
      badge: 'MẦM NON & TIỂU HỌC',
      desc: 'Tập viết chữ cái trên Canvas, ghép âm Phonics & nghe phát âm chậm cho bé khởi đầu.',
      accent: 'from-amber-400 to-orange-500',
      art: '/assets/v5-game-art/bg_willow_village.svg',
      cefr: 'Pre-A1',
    },
    {
      id: 'spelling_kingdom',
      title: 'Spelling Kingdom Forge',
      badge: 'RUNE ANVIL SPELLING',
      desc: 'Luyện chính tả theo nghĩa Việt & IPA, rèn thanh gươm chính tả theo chuỗi combo.',
      accent: 'from-rose-500 to-pink-600',
      art: '/assets/v5-game-art/boss_chrono_golem.svg',
      cefr: 'A2–C1',
    },
    {
      id: 'english_life',
      title: 'English Life Simulator',
      badge: 'NHẬP VAI PHÂN NHÁNH',
      desc: 'Hội thoại phân nhánh tại Café London, Sân bay Heathrow, Khách sạn & Seminar đại học.',
      accent: 'from-cyan-500 to-blue-600',
      art: '/assets/v5-game-art/bg_azure_harbor.svg',
      cefr: 'A1–B2',
    },
    {
      id: 'listening_adventure',
      title: 'Listening Sonar Quest',
      badge: 'AUDIO BOSS DECODER',
      desc: 'Giải mã tín hiệu radar âm thanh Neural TTS UK/US tốc độ chuẩn & chậm 0.7x.',
      accent: 'from-indigo-500 to-purple-700',
      art: '/assets/v5-game-art/boss_echo_owl.svg',
      cefr: 'A1–C1',
    },
  ];

  async function renderGameWorld(subMode = null) {
    const root = document.getElementById('view-games') || document.getElementById('ws-games');
    if (!root) return;
    cleanupRuntime();

    if (subMode && MODES_META.some((m) => m.id === subMode)) {
      activeMode = subMode;
    }

    root.innerHTML = `<div class="luxury-card p-8 text-center text-sm text-theme-muted">⏳ Đang tải Zopalish Game World V5.0...</div>`;
    try {
      const [wd, st] = await Promise.all([
        window.OmniAPI.get('/api/games/world-data').catch(() => ({ quests: [], life_scenarios: [], sentences_count: 0 })),
        window.OmniAPI.get('/api/games/stats').catch(() => ({ stats: {} })),
      ]);
      worldData = wd || worldData;
      worldStats = st?.stats || {};
    } catch (_) {}

    if (activeMode === 'hub') {
      renderHub(root);
    } else {
      await launchMode(root, activeMode);
    }
  }

  function renderHub(root) {
    cleanupRuntime();
    activeMode = 'hub';
    const cefrs = ['ALL', 'A1', 'A2', 'B1', 'B2', 'C1'];
    const totalPlays = Object.values(worldStats).reduce((acc, s) => acc + Number(s.plays || 0), 0);
    const bestOverall = Object.values(worldStats).reduce((acc, s) => Math.max(acc, Number(s.best_score || 0)), 0);

    root.innerHTML = `
      <div class="space-y-6">
        <div class="rounded-[28px] bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-8 border border-white/10 shadow-2xl space-y-5">
          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div class="space-y-2 max-w-2xl">
              <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-[11px] font-mono uppercase tracking-wider text-cyan-300">
                <span>🎮 Zopalish Game World V5.0</span>
                <span>•</span>
                <span>60fps Canvas Engine</span>
              </div>
              <h1 class="text-2xl sm:text-3xl font-extrabold tracking-tight">Thế Giới Trò Chơi Học Tập Thực Chiến</h1>
              <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
                7 phân hệ game giáo dục tương tác thời gian thực với đồ họa vector nguyên bản, hiệu ứng WebAudio, lưu tiến trình riêng theo từng tài khoản và ${worldData.sentences_count || 124} mẫu câu tiếng Anh sạch 100%.
              </p>
            </div>
            <div class="grid grid-cols-3 gap-2.5 shrink-0">
              <div class="p-3 rounded-2xl bg-white/10 border border-white/10 text-center">
                <div class="text-[10px] font-mono text-slate-300 uppercase">Vùng đất</div>
                <div class="text-xl font-extrabold text-emerald-300">${(worldData.quests || []).length || 4}</div>
              </div>
              <div class="p-3 rounded-2xl bg-white/10 border border-white/10 text-center">
                <div class="text-[10px] font-mono text-slate-300 uppercase">Lượt chơi</div>
                <div class="text-xl font-extrabold text-sky-300">${totalPlays}</div>
              </div>
              <div class="p-3 rounded-2xl bg-white/10 border border-white/10 text-center">
                <div class="text-[10px] font-mono text-slate-300 uppercase">Kỷ lục</div>
                <div class="text-xl font-extrabold text-amber-300">${bestOverall}</div>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-white/10">
            <div class="flex flex-wrap items-center gap-1.5">
              <span class="text-xs font-mono text-slate-300 mr-1">Cấp độ CEFR:</span>
              ${cefrs.map((c) => `
                <button type="button" data-gw-cefr="${c}" class="gw-cefr-btn px-3 py-1 rounded-full text-xs font-bold transition ${activeCefr === c ? 'bg-white text-slate-900' : 'bg-white/10 text-slate-200 hover:bg-white/20'}">${c}</button>
              `).join('')}
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" id="gw-sfx-toggle" class="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20 text-xs font-semibold">
                ${sfxEnabled ? '🔊 Âm thanh SFX: BẬT' : '🔇 Âm thanh SFX: TẮT'}
              </button>
              <button type="button" id="gw-motion-toggle" class="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20 text-xs font-semibold">
                ${reducedMotion ? '✨ Reduced Motion: BẬT' : '⚡ Full 60fps FX'}
              </button>
              <button type="button" onclick="window.OmniRouter?.go('battle','games')" class="px-3 py-1.5 rounded-full bg-indigo-500/30 border border-indigo-400/40 text-xs font-semibold hover:bg-indigo-500/45">
                ⚔️ Đấu trường 1v1 &amp; Classic Arcade →
              </button>
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          ${MODES_META.map((m) => {
            const st = worldStats[m.id] || {};
            return `
              <article class="luxury-card p-5 flex flex-col justify-between gap-4 hover:border-indigo-400/60 transition group">
                <div class="space-y-3">
                  <div class="relative h-32 rounded-2xl overflow-hidden bg-gradient-to-br ${m.accent} flex items-center justify-between px-4">
                    <div class="space-y-1 text-white z-10">
                      <span class="inline-block px-2 py-0.5 rounded-full bg-black/25 text-[10px] font-mono uppercase tracking-wider">${m.badge}</span>
                      <div class="text-lg font-extrabold leading-tight">${m.title}</div>
                      <div class="text-[11px] font-mono text-white/85">Level: ${m.cefr}</div>
                    </div>
                    <img src="${m.art}" alt="${esc(m.title)}" class="w-20 h-20 object-contain drop-shadow-xl group-hover:scale-110 transition-transform duration-300" />
                  </div>
                  <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed">${m.desc}</p>
                </div>
                <div class="flex items-center justify-between gap-2 pt-2 border-t border-[var(--border-glass)]">
                  <div class="text-[11px] font-mono text-theme-muted">
                    Best: <strong class="text-theme-primary">${st.best_score || 0}</strong> • Plays: ${st.plays || 0}
                  </div>
                  <button type="button" data-gw-launch="${m.id}" class="gw-launch-btn btn-primary-gradient px-4 py-2 text-xs font-bold">
                    ▶ Chơi ngay
                  </button>
                </div>
              </article>
            `;
          }).join('')}
        </div>
      </div>
    `;

    root.querySelectorAll('.gw-cefr-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        playSfx('key');
        activeCefr = btn.dataset.gwCefr || 'ALL';
        renderHub(root);
      });
    });
    root.getElementById?.('gw-sfx-toggle')?.addEventListener?.('click', () => {});
    document.getElementById('gw-sfx-toggle')?.addEventListener('click', () => {
      sfxEnabled = !sfxEnabled;
      renderHub(root);
    });
    document.getElementById('gw-motion-toggle')?.addEventListener('click', () => {
      reducedMotion = !reducedMotion;
      renderHub(root);
    });
    root.querySelectorAll('.gw-launch-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        btn.blur();
        playSfx('hit');
        launchMode(root, btn.dataset.gwLaunch);
      });
    });
  }

  function buildStageHeader(modeMeta, extraHtml = '') {
    return `
      <div class="luxury-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-3">
          <button type="button" id="gw-back-hub" class="px-3 py-1.5 rounded-full surface-subtle text-xs font-bold text-theme-primary hover:bg-[var(--bg-hover)]">
            ← Game Hub
          </button>
          <div>
            <div class="text-[11px] font-mono uppercase tracking-wider text-indigo-500">${modeMeta.badge} • CEFR ${activeCefr}</div>
            <h2 class="text-lg sm:text-xl font-extrabold text-theme-primary">${modeMeta.title}</h2>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span id="gw-fps-badge" class="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-600 font-mono text-[11px] font-bold">60 FPS</span>
          <button type="button" id="gw-pause-btn" class="px-3 py-1.5 rounded-full surface-subtle text-xs font-bold text-theme-primary">⏸ Tạm dừng (Esc)</button>
          ${extraHtml}
        </div>
      </div>
    `;
  }

  function wireHeaderControls(root, onAfterBack = null) {
    document.getElementById('gw-back-hub')?.addEventListener('click', () => {
      playSfx('key');
      if (onAfterBack) onAfterBack();
      renderHub(root);
    });
    const pauseBtn = document.getElementById('gw-pause-btn');
    pauseBtn?.addEventListener('click', () => {
      const p = togglePause();
      pauseBtn.textContent = p ? '▶ Tiếp tục (Esc)' : '⏸ Tạm dừng (Esc)';
    });
  }

  async function launchMode(root, modeId) {
    cleanupRuntime();
    activeMode = modeId;
    const meta = MODES_META.find((m) => m.id === modeId) || MODES_META[0];
    if (modeId === 'odyssey') return runWordOdyssey(root, meta);
    if (modeId === 'typing_rush') return runTypingRush(root, meta);
    if (modeId === 'sentence_builder') return runSentenceArchitect(root, meta);
    if (modeId === 'little_explorers') return runLittleExplorers(root, meta);
    if (modeId === 'spelling_kingdom') return runSpellingKingdom(root, meta);
    if (modeId === 'english_life') return runEnglishLife(root, meta);
    if (modeId === 'listening_adventure') return runListeningAdventure(root, meta);
    return renderHub(root);
  }

  // -------------------------------------------------------------------------
  // MODE 1: WORD ODYSSEY RPG (Animated Tilemap Exploration + Boss Combat)
  // -------------------------------------------------------------------------
  async function runWordOdyssey(root, meta) {
    const quests = (worldData.quests && worldData.quests.length) ? worldData.quests : [];
    if (!quests.length) {
      root.innerHTML = `<div class="luxury-card p-6 text-center space-y-3"><div>Chưa có dữ liệu Word Odyssey.</div><button id="gw-err-back" class="btn-primary-gradient px-4 py-2 text-xs">Quay lại</button></div>`;
      document.getElementById('gw-err-back')?.addEventListener('click', () => renderHub(root));
      return;
    }

    const saved = await loadSave('odyssey');
    let state = {
      regionIdx: Number(saved.state?.regionIdx || 0) % quests.length,
      xp: Number(saved.state?.xp || 0),
      inventory: Array.isArray(saved.state?.inventory) ? saved.state.inventory : [],
      cleared: Array.isArray(saved.state?.cleared) ? saved.state.cleared : [],
      highScore: Number(saved.high_score || 0),
    };

    let q = quests[state.regionIdx];
    let hero = { x: 96, y: 175, vx: 0, vy: 0, hp: 100 };
    let boss = { x: 640, y: 155, hp: q.boss_hp || 100, maxHp: q.boss_hp || 100, shake: 0 };
    let particles = [];
    let slashFx = 0;
    let battleOpen = false;
    let challengeIdx = 0;
    let score = 0;
    let combo = 0;
    let maxCombo = 0;
    let correct = 0;
    const tStart = Date.now();
    const keysDown = new Set();

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta)}
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div class="lg:col-span-8 luxury-card p-4 space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
              <div class="flex items-center gap-2 flex-wrap">
                ${quests.map((item, idx) => `
                  <button type="button" data-od-reg="${idx}" class="od-reg-btn px-3 py-1 rounded-full font-bold ${idx === state.regionIdx ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-secondary'}">
                    ${state.cleared.includes(item.slug) ? '🏆' : '🗺️'} ${item.cefr}: ${item.title.split('—')[0].trim()}
                  </button>
                `).join('')}
              </div>
              <div class="font-mono font-bold text-indigo-600">RPG XP: <span id="od-xp">${state.xp}</span></div>
            </div>

            <div class="relative rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-slate-950">
              <canvas id="od-canvas" width="760" height="330" class="w-full h-auto block cursor-pointer"></canvas>
            </div>

            <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-theme-muted">
              <span>🎮 Điều khiển: <strong>WASD / Phím mũi tên</strong> hoặc <strong>Click trực tiếp trên bản đồ</strong> để tới gần Boss &amp; mở trận chiến.</span>
              <button type="button" id="od-engage-btn" class="btn-primary-gradient px-4 py-1.5 text-xs font-bold">⚔️ Thách đấu ${esc(q.boss_name)}</button>
            </div>
          </div>

          <div class="lg:col-span-4 luxury-card p-4 space-y-4">
            <div class="flex items-center gap-3">
              <img src="${q.boss_asset}" alt="${esc(q.boss_name)}" class="w-14 h-14 rounded-xl bg-slate-900 p-1.5 object-contain shrink-0" />
              <div>
                <div class="text-[11px] font-mono text-emerald-600 font-bold">NPC DẪN ĐƯỜNG: ${esc(q.npc_name)}</div>
                <div class="text-sm font-bold text-theme-primary">${esc(q.title)}</div>
              </div>
            </div>
            <div class="p-3 rounded-xl surface-subtle text-xs space-y-1.5">
              <p class="font-medium text-theme-primary italic">"${esc(q.npc_intro)}"</p>
              <p class="text-theme-muted">${esc(q.npc_intro_vi)}</p>
              <button type="button" id="od-npc-say" class="px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 font-bold text-[11px]">🔊 Nghe NPC nói</button>
            </div>

            <div id="od-battle-box" class="space-y-3 border-t border-[var(--border-glass)] pt-3">
              <div class="text-xs text-theme-muted">Di chuyển hiệp sĩ sang phải tới cổng Boss hoặc bấm <strong>Thách đấu Boss</strong> để bắt đầu lượt đánh!</div>
            </div>

            <div class="border-t border-[var(--border-glass)] pt-3">
              <div class="text-[11px] font-mono uppercase text-theme-muted mb-1.5">🎒 Kho báu đã mở (${state.inventory.length}/4)</div>
              <div id="od-inv" class="flex flex-wrap gap-1.5">
                ${state.inventory.length ? state.inventory.map((it) => `<span class="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 text-[11px] font-bold">✨ ${esc(it)}</span>`).join('') : '<span class="text-xs text-theme-muted">Chưa có vật phẩm nào</span>'}
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    wireHeaderControls(root);
    document.getElementById('od-npc-say')?.addEventListener('click', () => speak(q.npc_intro));

    root.querySelectorAll('.od-reg-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        playSfx('key');
        state.regionIdx = Number(btn.dataset.odReg || 0);
        saveProgress('odyssey', state, state.highScore);
        runWordOdyssey(root, meta);
      });
    });

    const canvas = document.getElementById('od-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');
    const bgImg = new Image(); bgImg.src = q.bg_asset;
    const heroImg = new Image(); heroImg.src = '/assets/v5-game-art/hero_scholar.svg';
    const bossImg = new Image(); bossImg.src = q.boss_asset;

    let clickTarget = null;
    canvas?.addEventListener('click', (ev) => {
      const rect = canvas.getBoundingClientRect();
      const scaleX = canvas.width / rect.width;
      const scaleY = canvas.height / rect.height;
      clickTarget = {
        x: Math.max(40, Math.min(canvas.width - 40, (ev.clientX - rect.left) * scaleX)),
        y: Math.max(90, Math.min(canvas.height - 40, (ev.clientY - rect.top) * scaleY)),
      };
    });

    const onKeyDown = (e) => {
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
        e.preventDefault();
        clickTarget = null;
        keysDown.add(k);
      }
      if (k === ' ' && !battleOpen) {
        e.preventDefault();
        openBossChallenge();
      }
    };
    const onKeyUp = (e) => keysDown.delete(e.key.toLowerCase());
    window.addEventListener('keyup', onKeyUp);
    bindKeyboard(onKeyDown);

    function spawnBurst(x, y, color) {
      for (let i = 0; i < (reducedMotion ? 4 : 14); i += 1) {
        const ang = (Math.PI * 2 * i) / 14;
        const spd = 40 + Math.random() * 110;
        particles.push({ x, y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd, life: 0.65, color });
      }
    }

    function openBossChallenge() {
      battleOpen = true;
      const box = document.getElementById('od-battle-box');
      if (!box) return;
      const list = q.challenges || [];
      if (challengeIdx >= list.length || boss.hp <= 0) {
        const gained = score + 100;
        state.xp += gained;
        state.highScore = Math.max(state.highScore, score + 100);
        if (!state.cleared.includes(q.slug)) state.cleared.push(q.slug);
        if (!state.inventory.includes(q.reward_item)) state.inventory.push(q.reward_item);
        saveProgress('odyssey', state, state.highScore);
        reportRoundComplete('odyssey', state.highScore, correct, Math.max(1, list.length), maxCombo, (Date.now() - tStart) / 1000);
        playSfx('victory');
        window.OmniUI?.confetti?.();
        box.innerHTML = `
          <div class="p-3.5 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 space-y-2">
            <div class="font-extrabold text-emerald-700">🏆 Chiến thắng ${esc(q.boss_name)}!</div>
            <div class="text-xs text-theme-primary">Nhận báu vật: <strong>${esc(q.reward_item)}</strong> (+${gained} RPG XP)</div>
            <div class="flex gap-2">
              <button type="button" id="od-next-region" class="btn-primary-gradient px-3.5 py-1.5 text-xs">Vùng kế tiếp →</button>
              <button type="button" id="od-replay-region" class="px-3.5 py-1.5 rounded-full surface-subtle text-xs font-bold">Chơi lại</button>
            </div>
          </div>
        `;
        document.getElementById('od-xp').textContent = String(state.xp);
        document.getElementById('od-next-region')?.addEventListener('click', () => {
          state.regionIdx = (state.regionIdx + 1) % quests.length;
          saveProgress('odyssey', state, state.highScore);
          runWordOdyssey(root, meta);
        });
        document.getElementById('od-replay-region')?.addEventListener('click', () => runWordOdyssey(root, meta));
        return;
      }

      const ch = list[challengeIdx];
      if (ch.type === 'sentence') {
        const rawToks = (ch.sentence_en.match(/[A-Za-z0-9'’-]+|[.,!?;:]/g) || []);
        const shuffled = [...rawToks].sort(() => Math.random() - 0.5);
        let built = [];
        box.innerHTML = `
          <div class="space-y-2.5">
            <div class="flex justify-between text-[11px] font-mono text-indigo-600 font-bold">
              <span>ĐÒN ĐÁNH ${challengeIdx + 1}/${list.length} • SẮP XẾP CÂU</span>
              <span>Combo x${combo}</span>
            </div>
            <div class="p-2.5 rounded-xl bg-amber-500/10 text-xs text-theme-primary font-semibold">🇻🇳 ${esc(ch.meaning_vi)}</div>
            <div id="od-sent-slots" class="min-h-[42px] p-2 rounded-xl border border-dashed border-indigo-400 flex flex-wrap gap-1.5 bg-[var(--bg-subtle)]"></div>
            <div id="od-sent-bank" class="flex flex-wrap gap-1.5">
              ${shuffled.map((tok, i) => `<button type="button" data-tok-idx="${i}" class="od-tok-btn px-2.5 py-1 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/30 text-xs font-bold text-theme-primary">${esc(tok)}</button>`).join('')}
            </div>
            <div class="flex gap-2">
              <button type="button" id="od-sent-clear" class="px-3 py-1.5 rounded-lg surface-subtle text-xs">Xóa</button>
              <button type="button" id="od-sent-check" class="btn-primary-gradient px-3.5 py-1.5 text-xs font-bold flex-1">⚔️ Tung chiêu!</button>
            </div>
            <div id="od-fb" class="text-xs font-semibold"></div>
          </div>
        `;
        const renderSlots = () => {
          const sl = document.getElementById('od-sent-slots');
          if (sl) sl.innerHTML = built.map((b) => `<span class="px-2 py-0.5 rounded bg-indigo-600 text-white text-xs font-bold">${esc(b.tok)}</span>`).join('');
        };
        box.querySelectorAll('.od-tok-btn').forEach((b) => {
          b.addEventListener('click', () => {
            if (b.disabled) return;
            playSfx('key');
            b.disabled = true;
            b.classList.add('opacity-40');
            built.push({ idx: b.dataset.tokIdx, tok: shuffled[Number(b.dataset.tokIdx)] });
            renderSlots();
          });
        });
        document.getElementById('od-sent-clear')?.addEventListener('click', () => {
          built = [];
          box.querySelectorAll('.od-tok-btn').forEach((b) => { b.disabled = false; b.classList.remove('opacity-40'); });
          renderSlots();
        });
        document.getElementById('od-sent-check')?.addEventListener('click', () => {
          const ok = built.map((x) => x.tok).join(' ') === rawToks.join(' ');
          handleAnswerResult(ok, ch.sentence_en, ch.hint_vi);
        });
      } else {
        const opts = [...(ch.options || [])].sort(() => Math.random() - 0.5);
        box.innerHTML = `
          <div class="space-y-2.5">
            <div class="flex justify-between text-[11px] font-mono text-indigo-600 font-bold">
              <span>ĐÒN ĐÁNH ${challengeIdx + 1}/${list.length} • ${(ch.type || 'quiz').toUpperCase()}</span>
              <span>Combo x${combo}</span>
            </div>
            ${ch.type === 'listening' ? `
              <div class="p-3 rounded-xl bg-indigo-500/10 flex items-center justify-between gap-2">
                <span class="text-xs font-bold text-theme-primary">🎧 Bấm nghe từ khóa (${esc(ch.ipa || '')}):</span>
                <button type="button" id="od-listen-play" class="btn-primary-gradient px-3 py-1 text-xs">🔊 Phát âm</button>
              </div>
            ` : `<div class="p-3 rounded-xl surface-subtle text-sm font-bold text-theme-primary">${esc(ch.prompt)}</div>`}
            <div class="grid grid-cols-1 gap-1.5">
              ${opts.map((opt) => `<button type="button" data-ans="${esc(opt)}" class="od-opt-btn text-left px-3 py-2 rounded-xl surface-subtle hover:border-indigo-500 border border-transparent text-xs font-semibold text-theme-primary transition">${esc(opt)}</button>`).join('')}
            </div>
            <div id="od-fb" class="text-xs font-semibold"></div>
          </div>
        `;
        if (ch.type === 'listening') {
          document.getElementById('od-listen-play')?.addEventListener('click', () => speak(ch.word));
          setTimeout(() => speak(ch.word), 250);
        }
        box.querySelectorAll('.od-opt-btn').forEach((btn) => {
          btn.addEventListener('click', () => {
            handleAnswerResult(btn.dataset.ans === ch.answer, ch.answer, ch.hint_vi);
          });
        });
      }
    }

    function handleAnswerResult(ok, correctText, hintVi) {
      const fb = document.getElementById('od-fb');
      if (ok) {
        combo += 1;
        maxCombo = Math.max(maxCombo, combo);
        correct += 1;
        const dmg = Math.ceil((q.boss_hp || 100) / Math.max(1, (q.challenges || []).length));
        boss.hp = Math.max(0, boss.hp - dmg);
        boss.shake = 0.35;
        slashFx = 0.35;
        score += 30 + combo * 10;
        spawnBurst(boss.x, boss.y, '#34D399');
        playSfx(combo >= 2 ? 'combo' : 'hit');
        speak(correctText);
        if (fb) fb.innerHTML = `<span class="text-emerald-600">✅ Chính xác! Gây ${dmg} sát thương (${esc(hintVi || '')})</span>`;
      } else {
        combo = 0;
        hero.hp = Math.max(15, hero.hp - 15);
        spawnBurst(hero.x, hero.y, '#F87171');
        playSfx('miss');
        if (fb) fb.innerHTML = `<span class="text-rose-600">❌ Đáp án đúng: <strong>${esc(correctText)}</strong> — ${esc(hintVi || '')}</span>`;
      }
      challengeIdx += 1;
      setTimeout(() => {
        if (document.getElementById('od-battle-box')) openBossChallenge();
      }, 950);
    }

    document.getElementById('od-engage-btn')?.addEventListener('click', openBossChallenge);

    startCanvasLoop(canvas, (dt) => {
      const spd = 210;
      let dx = 0, dy = 0;
      if (keysDown.has('a') || keysDown.has('arrowleft')) dx -= 1;
      if (keysDown.has('d') || keysDown.has('arrowright')) dx += 1;
      if (keysDown.has('w') || keysDown.has('arrowup')) dy -= 1;
      if (keysDown.has('s') || keysDown.has('arrowdown')) dy += 1;
      if (dx || dy) {
        const len = Math.hypot(dx, dy);
        hero.x = Math.max(36, Math.min(canvas.width - 42, hero.x + (dx / len) * spd * dt));
        hero.y = Math.max(90, Math.min(canvas.height - 42, hero.y + (dy / len) * spd * dt));
      } else if (clickTarget) {
        const tx = clickTarget.x - hero.x;
        const ty = clickTarget.y - hero.y;
        const d = Math.hypot(tx, ty);
        if (d > 6) {
          hero.x += (tx / d) * spd * dt;
          hero.y += (ty / d) * spd * dt;
        } else {
          clickTarget = null;
        }
      }

      if (!battleOpen && Math.hypot(hero.x - boss.x, hero.y - boss.y) < 110) {
        openBossChallenge();
      }
      if (boss.shake > 0) boss.shake = Math.max(0, boss.shake - dt);
      if (slashFx > 0) slashFx = Math.max(0, slashFx - dt);
      particles = particles.filter((p) => {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.life -= dt;
        return p.life > 0;
      });
    }, (ctx, w, h, paused, ts) => {
      ctx.clearRect(0, 0, w, h);
      if (bgImg.complete) ctx.drawImage(bgImg, 0, 0, w, h);
      else {
        ctx.fillStyle = '#0F172A'; ctx.fillRect(0, 0, w, h);
      }

      // Ground path glow
      ctx.strokeStyle = 'rgba(255,255,255,0.28)';
      ctx.lineWidth = 4;
      ctx.setLineDash([10, 10]);
      ctx.beginPath();
      ctx.moveTo(70, 220);
      ctx.quadraticCurveTo(360, 165, 640, 195);
      ctx.stroke();
      ctx.setLineDash([]);

      // Boss
      const bob = Math.sin(ts / 340) * 6;
      const sx = boss.shake > 0 ? (Math.random() - 0.5) * 14 : 0;
      if (bossImg.complete) ctx.drawImage(bossImg, boss.x - 58 + sx, boss.y - 58 + bob, 116, 116);
      // Boss HP Bar
      ctx.fillStyle = 'rgba(15,23,42,0.82)';
      ctx.fillRect(boss.x - 56, boss.y - 76, 112, 12);
      ctx.fillStyle = '#EF4444';
      ctx.fillRect(boss.x - 54, boss.y - 74, 108 * Math.max(0, boss.hp / (boss.maxHp || 100)), 8);

      // Hero
      const hBob = Math.cos(ts / 280) * 3;
      if (heroImg.complete) ctx.drawImage(heroImg, hero.x - 42, hero.y - 42 + hBob, 84, 84);
      ctx.fillStyle = 'rgba(15,23,42,0.82)';
      ctx.fillRect(hero.x - 40, hero.y - 58, 80, 10);
      ctx.fillStyle = '#10B981';
      ctx.fillRect(hero.x - 38, hero.y - 56, 76 * (hero.hp / 100), 6);

      // Energy Slash beam
      if (slashFx > 0) {
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 6 * (slashFx / 0.35);
        ctx.beginPath();
        ctx.moveTo(hero.x + 25, hero.y);
        ctx.lineTo(boss.x, boss.y);
        ctx.stroke();
      }

      // Particles
      particles.forEach((p) => {
        ctx.globalAlpha = Math.max(0, p.life);
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.globalAlpha = 1;

      if (paused) {
        ctx.fillStyle = 'rgba(15,23,42,0.68)';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = '#FFFFFF';
        ctx.font = 'bold 26px system-ui';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG — BẤM ESC ĐỂ TIẾP TỤC', w / 2, h / 2);
      }
    }, { fpsEl });

    runtime.extraCleanups.push(() => window.removeEventListener('keyup', onKeyUp));
  }

  // -------------------------------------------------------------------------
  // MODE 2: TYPING RUSH STARFIGHTER (Direct Keyboard Input + Real WPM)
  // -------------------------------------------------------------------------
  async function runTypingRush(root, meta) {
    let sentences = [];
    try {
      const r = await window.OmniAPI.get(`/api/games/sentences?cefr=${encodeURIComponent(activeCefr)}&limit=18`);
      sentences = r?.items || [];
    } catch (_) {}
    if (!sentences.length) {
      sentences = [
        { sentence_en: 'I drink warm milk every morning.', meaning_vi: 'Tôi uống sữa ấm mỗi sáng.', cefr: 'A1' },
        { sentence_en: 'She walks to school with her friend.', meaning_vi: 'Cô ấy đi bộ tới trường cùng bạn.', cefr: 'A1' },
      ];
    }

    let practiceMode = false;
    let idx = 0;
    let typed = '';
    let shields = 3;
    let score = 0;
    let combo = 0;
    let maxCombo = 0;
    let totalChars = 0;
    let correctChars = 0;
    let mistakes = 0;
    let cometX = 690;
    let laserFx = 0;
    let finished = false;
    const tStart = Date.now();
    const stars = Array.from({ length: 48 }, () => ({
      x: Math.random() * 760,
      y: Math.random() * 260,
      s: 0.6 + Math.random() * 2,
      v: 25 + Math.random() * 70,
    }));

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta, `<button type="button" id="tr-mode-btn" class="px-3 py-1.5 rounded-full bg-sky-500/15 text-sky-600 text-xs font-bold">Chế độ: Challenge (3 Khiên)</button>`)}
        <div class="luxury-card p-4 sm:p-5 space-y-4">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
            <div class="p-2.5 rounded-xl surface-subtle"><div class="text-[10px] font-mono text-theme-muted">ĐIỂM</div><div id="tr-score" class="text-lg font-extrabold text-indigo-600">0</div></div>
            <div class="p-2.5 rounded-xl surface-subtle"><div class="text-[10px] font-mono text-theme-muted">TỐC ĐỘ</div><div id="tr-wpm" class="text-lg font-extrabold text-sky-600">0 WPM</div></div>
            <div class="p-2.5 rounded-xl surface-subtle"><div class="text-[10px] font-mono text-theme-muted">CHÍNH XÁC</div><div id="tr-acc" class="text-lg font-extrabold text-emerald-600">100%</div></div>
            <div class="p-2.5 rounded-xl surface-subtle"><div class="text-[10px] font-mono text-theme-muted">KHIÊN &amp; COMBO</div><div id="tr-shields" class="text-lg font-extrabold text-amber-500">🛡️🛡️🛡️ x0</div></div>
          </div>

          <div class="rounded-2xl overflow-hidden bg-slate-950 border border-white/10">
            <canvas id="tr-canvas" width="760" height="230" tabindex="0" class="w-full h-auto block focus:outline-none focus:ring-2 focus:ring-sky-400/70 rounded-2xl cursor-pointer"></canvas>
          </div>

          <div id="tr-prompt-card" class="p-4 rounded-2xl surface-subtle space-y-2 border border-indigo-500/20">
            <div class="flex items-center justify-between gap-2 text-xs">
              <span id="tr-progress" class="font-mono font-bold text-indigo-600">Câu 1/${sentences.length}</span>
              <span id="tr-meaning" class="text-theme-secondary font-semibold"></span>
              <button type="button" id="tr-say-btn" class="px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-600 font-bold">🔊 Nghe câu</button>
            </div>
            <div id="tr-target-display" class="font-mono text-lg sm:text-xl tracking-wide leading-relaxed break-words select-none"></div>
            <div class="flex flex-wrap items-center gap-2 pt-1">
              <input id="tr-mobile-input" type="text" autocomplete="off" spellcheck="false" placeholder="Hoặc gõ trực tiếp trên bàn phím vật lý ngay bây giờ..." class="studio-input flex-1 text-xs font-mono" />
              <span class="text-[11px] text-theme-muted">Backspace để sửa • Esc để tạm dừng</span>
            </div>
          </div>
        </div>
      </div>
    `;

    wireHeaderControls(root);
    const canvas = document.getElementById('tr-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');
    const shipImg = new Image(); shipImg.src = '/assets/v5-game-art/star_ship.svg';

    const focusTypingCanvas = () => {
      const act = document.activeElement;
      if (act && act !== canvas && typeof act.blur === 'function') {
        act.blur();
      }
      canvas?.focus?.({ preventScroll: true });
    };
    focusTypingCanvas();
    canvas?.addEventListener('click', focusTypingCanvas);

    document.getElementById('gw-pause-btn')?.addEventListener('click', () => {
      focusTypingCanvas();
    });
    document.getElementById('tr-mode-btn')?.addEventListener('click', (e) => {
      practiceMode = !practiceMode;
      e.target.textContent = practiceMode ? 'Chế độ: Practice (Không mất khiên)' : 'Chế độ: Challenge (3 Khiên)';
      focusTypingCanvas();
    });
    document.getElementById('tr-say-btn')?.addEventListener('click', () => {
      speak(sentences[idx]?.sentence_en);
      focusTypingCanvas();
    });

    const updateHud = () => {
      const target = sentences[idx]?.sentence_en || '';
      const disp = document.getElementById('tr-target-display');
      const mEl = document.getElementById('tr-meaning');
      const pEl = document.getElementById('tr-progress');
      if (pEl) pEl.textContent = `Câu ${Math.min(idx + 1, sentences.length)}/${sentences.length} (${sentences[idx]?.cefr || activeCefr})`;
      if (mEl) mEl.textContent = `🇻🇳 ${sentences[idx]?.meaning_vi || ''}`;
      if (disp) {
        const done = esc(target.slice(0, typed.length));
        const nextCh = esc(target.slice(typed.length, typed.length + 1));
        const rest = esc(target.slice(typed.length + 1));
        disp.innerHTML = `<span class="text-emerald-600 font-extrabold">${done}</span><span class="bg-sky-500 text-white px-0.5 rounded">${nextCh || ' '}</span><span class="text-theme-muted">${rest}</span>`;
      }
      const mins = Math.max(0.05, (Date.now() - tStart) / 60000);
      const wpm = Math.round((correctChars / 5) / mins);
      const acc = totalChars ? Math.max(0, Math.round(((totalChars - mistakes) / totalChars) * 100)) : 100;
      const scEl = document.getElementById('tr-score'); if (scEl) scEl.textContent = String(score);
      const wEl = document.getElementById('tr-wpm'); if (wEl) wEl.textContent = `${wpm} WPM`;
      const aEl = document.getElementById('tr-acc'); if (aEl) aEl.textContent = `${acc}%`;
      const shEl = document.getElementById('tr-shields');
      if (shEl) shEl.textContent = `${practiceMode ? '∞' : '🛡️'.repeat(Math.max(0, shields))} x${combo}`;
    };

    const finishGame = (won) => {
      if (finished) return;
      finished = true;
      const mins = Math.max(0.05, (Date.now() - tStart) / 60000);
      const wpm = Math.round((correctChars / 5) / mins);
      const acc = totalChars ? Math.max(0, Math.round(((totalChars - mistakes) / totalChars) * 100)) : 100;
      saveProgress('typing_rush', { lastWpm: wpm, lastAcc: acc }, score);
      reportRoundComplete('typing_rush', score, idx, sentences.length, maxCombo, (Date.now() - tStart) / 1000);
      playSfx(won ? 'victory' : 'miss');
      const card = document.getElementById('tr-prompt-card');
      if (card) {
        card.innerHTML = `
          <div class="text-center space-y-3 py-2">
            <div class="text-2xl">${won ? '🚀 Hoàn thành nhiệm vụ!' : '💥 Hết khiên bảo vệ!'}</div>
            <div class="text-sm font-bold text-theme-primary">Điểm: ${score} • Tốc độ: ${wpm} WPM • Chính xác: ${acc}%</div>
            <div class="flex justify-center gap-2">
              <button type="button" id="tr-again" class="btn-primary-gradient px-4 py-2 text-xs">Chơi lại ngay</button>
              <button type="button" id="tr-hub" class="px-4 py-2 rounded-full surface-subtle text-xs font-bold">Về Game Hub</button>
            </div>
          </div>
        `;
        document.getElementById('tr-again')?.addEventListener('click', () => runTypingRush(root, meta));
        document.getElementById('tr-hub')?.addEventListener('click', () => renderHub(root));
      }
    };

    const processChar = (ch) => {
      if (finished) return;
      const target = sentences[idx]?.sentence_en || '';
      if (!target) return;
      totalChars += 1;
      const expected = target[typed.length];
      if (ch === expected) {
        typed += ch;
        correctChars += 1;
        combo += 1;
        maxCombo = Math.max(maxCombo, combo);
        score += 5 + Math.min(20, combo);
        laserFx = 0.14;
        playSfx('key');
        if (typed === target) {
          score += 50;
          speak(target);
          playSfx('hit');
          idx += 1;
          typed = '';
          cometX = 700;
          if (idx >= sentences.length) {
            finishGame(true);
            return;
          }
        }
      } else {
        mistakes += 1;
        combo = 0;
        playSfx('miss');
      }
      updateHud();
    };

    const mobInp = document.getElementById('tr-mobile-input');
    mobInp?.addEventListener('input', () => {
      const v = mobInp.value;
      if (v) {
        for (const ch of v) processChar(ch);
        mobInp.value = '';
      }
    });

    bindKeyboard((e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === 'Backspace') {
        e.preventDefault();
        if (typed.length > 0) {
          typed = typed.slice(0, -1);
          updateHud();
        }
        return;
      }
      if (e.key.length === 1) {
        e.preventDefault();
        processChar(e.key);
      }
    });

    updateHud();

    startCanvasLoop(canvas, (dt) => {
      stars.forEach((st) => {
        st.x -= st.v * dt;
        if (st.x < 0) { st.x = canvas.width; st.y = Math.random() * canvas.height; }
      });
      if (laserFx > 0) laserFx = Math.max(0, laserFx - dt);
      if (!finished && !practiceMode) {
        cometX -= 22 * dt;
        if (cometX <= 120) {
          shields -= 1;
          cometX = 700;
          playSfx('miss');
          if (shields <= 0) finishGame(false);
          else updateHud();
        }
      }
    }, (ctx, w, h, paused) => {
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#020617');
      g.addColorStop(1, '#1E1B4B');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);

      ctx.fillStyle = '#E0F2FE';
      stars.forEach((st) => ctx.fillRect(st.x, st.y, st.s, st.s));

      // Ship on left
      if (shipImg.complete) {
        ctx.save();
        ctx.translate(82, h / 2);
        ctx.rotate(Math.PI / 2);
        ctx.drawImage(shipImg, -36, -36, 72, 72);
        ctx.restore();
      }

      // Incoming meteor word target on right
      if (!finished) {
        ctx.fillStyle = '#F59E0B';
        ctx.beginPath();
        ctx.arc(cometX, h / 2, 30, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#FEF3C7';
        ctx.font = 'bold 13px monospace';
        ctx.textAlign = 'center';
        const rem = (sentences[idx]?.sentence_en || '').slice(typed.length, typed.length + 14);
        ctx.fillText(rem || 'CLEAR!', cometX, h / 2 - 42);
      }

      if (laserFx > 0) {
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.moveTo(118, h / 2);
        ctx.lineTo(cometX - 24, h / 2);
        ctx.stroke();
      }

      if (paused) {
        ctx.fillStyle = 'rgba(2,6,23,0.72)';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = '#FFFFFF';
        ctx.font = 'bold 24px system-ui';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG — BẤM ESC ĐỂ TIẾP TỤC', w / 2, h / 2);
      }
    }, { fpsEl });
  }

  // -------------------------------------------------------------------------
  // MODE 3: SENTENCE ARCHITECT (Pure English Tokens + Keyboard / DnD / Click)
  // -------------------------------------------------------------------------
  async function runSentenceArchitect(root, meta) {
    let roundItems = [];
    try {
      const r = await window.OmniAPI.get(`/api/games/round?mode=sentence_builder&cefr=${encodeURIComponent(activeCefr)}&count=10`);
      roundItems = r?.items || [];
    } catch (_) {}

    if (!roundItems.length) {
      root.innerHTML = `<div class="luxury-card p-6 text-center">Không tải được dữ liệu Sentence Architect.</div>`;
      return;
    }

    let idx = 0;
    let placed = [];
    let pool = [];
    let score = 0;
    let combo = 0;
    let maxCombo = 0;
    let correct = 0;
    let bridgeProgress = 0;
    let heroCross = 0;
    let checkedState = null;
    const tStart = Date.now();

    const loadCurrentItem = () => {
      const item = roundItems[idx];
      placed = [];
      pool = (item.tokens || []).map((t, i) => ({ id: `${idx}_${i}`, text: t, used: false }));
      checkedState = null;
      bridgeProgress = 0;
      heroCross = 0;
    };
    loadCurrentItem();

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta)}
        <div class="luxury-card p-4 sm:p-5 space-y-4">
          <div class="rounded-2xl overflow-hidden bg-slate-900 border border-[var(--border-glass)]">
            <canvas id="sa-canvas" width="760" height="175" class="w-full h-auto block"></canvas>
          </div>
          <div id="sa-body" class="space-y-4"></div>
        </div>
      </div>
    `;

    wireHeaderControls(root);
    const canvas = document.getElementById('sa-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');
    const heroImg = new Image(); heroImg.src = '/assets/v5-game-art/hero_scholar.svg';

    const renderBody = () => {
      const body = document.getElementById('sa-body');
      if (!body) return;
      if (idx >= roundItems.length) {
        saveProgress('sentence_builder', { lastScore: score, lastCefr: activeCefr }, score);
        reportRoundComplete('sentence_builder', score, correct, roundItems.length, maxCombo, (Date.now() - tStart) / 1000);
        playSfx('victory');
        window.OmniUI?.confetti?.();
        body.innerHTML = `
          <div class="p-6 text-center space-y-3">
            <div class="text-2xl font-extrabold text-emerald-600">🏗️ Hoàn thành ${roundItems.length} Cây Cầu Ngữ Pháp!</div>
            <div class="text-sm text-theme-primary">Điểm: <strong>${score}</strong> • Đúng: ${correct}/${roundItems.length} • Combo max: x${maxCombo}</div>
            <div class="flex justify-center gap-2">
              <button type="button" id="sa-replay" class="btn-primary-gradient px-4 py-2 text-xs">Chơi lượt mới</button>
              <button type="button" id="sa-hub" class="px-4 py-2 rounded-full surface-subtle text-xs font-bold">Về Game Hub</button>
            </div>
          </div>
        `;
        document.getElementById('sa-replay')?.addEventListener('click', () => runSentenceArchitect(root, meta));
        document.getElementById('sa-hub')?.addEventListener('click', () => renderHub(root));
        return;
      }

      const item = roundItems[idx];
      body.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span class="font-mono font-bold text-indigo-600">CÂU ${idx + 1}/${roundItems.length} • ${esc(item.cefr)} • ${esc(item.topic)}</span>
          <span class="font-mono font-bold text-emerald-600">Điểm: ${score} • Combo x${combo}</span>
        </div>

        <div class="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-xs font-mono text-indigo-600 uppercase font-bold">Nghĩa tiếng Việt mục tiêu:</div>
            <div class="text-sm sm:text-base font-bold text-theme-primary">${esc(item.meaning_vi)}</div>
          </div>
          <button type="button" id="sa-say-btn" class="px-3 py-1.5 rounded-full bg-indigo-600 text-white text-xs font-bold">🔊 Nghe câu mẫu</button>
        </div>

        <div id="sa-dropzone" class="min-h-[58px] p-3 rounded-2xl border-2 border-dashed border-indigo-400/70 bg-[var(--bg-subtle)] flex flex-wrap gap-2 items-center">
          ${placed.length ? placed.map((p, i) => `
            <button type="button" draggable="true" data-placed-idx="${i}" class="sa-placed-tok px-3 py-1.5 rounded-xl bg-indigo-600 text-white font-bold text-sm shadow hover:bg-indigo-700 cursor-grab">${esc(p.text)}</button>
          `).join('') : '<span class="text-xs text-theme-muted">Bấm thẻ bên dưới, kéo-thả, hoặc gõ từ trên bàn phím để xây cầu câu tiếng Anh...</span>'}
        </div>

        <div class="flex flex-wrap gap-2" id="sa-bank">
          ${pool.map((p, i) => `
            <button type="button" data-pool-idx="${i}" ${p.used ? 'disabled' : ''} class="sa-pool-tok px-3 py-1.5 rounded-xl border border-[var(--border-glass)] font-bold text-sm transition ${p.used ? 'opacity-25 cursor-not-allowed bg-slate-200 dark:bg-slate-800' : 'bg-[var(--bg-elevated)] hover:border-indigo-500 hover:-translate-y-0.5 text-theme-primary shadow-sm'}">${esc(p.text)}</button>
          `).join('')}
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border-glass)]">
          <div class="flex items-center gap-2 flex-1 min-w-[220px]">
            <input id="sa-key-input" type="text" autocomplete="off" spellcheck="false" placeholder="Hoặc gõ từ / cả câu rồi bấm Enter..." class="studio-input flex-1 text-xs font-mono" />
            <button type="button" id="sa-undo-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold">⌫ Hoàn tác</button>
          </div>
          <div class="flex items-center gap-2">
            ${checkedState ? `<button type="button" id="sa-next-btn" class="btn-primary-gradient px-5 py-2 text-xs font-bold">Câu tiếp theo →</button>`
              : `<button type="button" id="sa-check-btn" class="btn-primary-gradient px-5 py-2 text-xs font-bold">✓ Kiểm tra &amp; Qua cầu (Enter)</button>`}
          </div>
        </div>

        ${checkedState ? `
          <div class="p-3.5 rounded-2xl ${checkedState.ok ? 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-700' : 'bg-rose-500/15 border border-rose-500/30 text-rose-700'} text-xs space-y-1">
            <div class="font-bold text-sm">${checkedState.ok ? '✅ Chính xác! Cầu ngữ pháp đã nối thông!' : `❌ Chưa khớp. Đáp án chuẩn: ${esc(item.sentence_en)}`}</div>
            <div>💡 ${esc(item.grammar_note_vi)}</div>
          </div>
        ` : ''}
      `;

      document.getElementById('sa-say-btn')?.addEventListener('click', () => speak(item.sentence_en));
      body.querySelectorAll('.sa-pool-tok').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (checkedState) return;
          const p = pool[Number(btn.dataset.poolIdx)];
          if (!p || p.used) return;
          p.used = true;
          placed.push(p);
          bridgeProgress = placed.length / Math.max(1, pool.length);
          playSfx('key');
          renderBody();
        });
      });

      let dragIdx = -1;
      body.querySelectorAll('.sa-placed-tok').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (checkedState) return;
          const i = Number(btn.dataset.placedIdx);
          const removed = placed.splice(i, 1)[0];
          if (removed) removed.used = false;
          bridgeProgress = placed.length / Math.max(1, pool.length);
          playSfx('key');
          renderBody();
        });
        btn.addEventListener('dragstart', () => { dragIdx = Number(btn.dataset.placedIdx); });
        btn.addEventListener('dragover', (ev) => ev.preventDefault());
        btn.addEventListener('drop', (ev) => {
          ev.preventDefault();
          const dropIdx = Number(btn.dataset.placedIdx);
          if (dragIdx >= 0 && dropIdx >= 0 && dragIdx !== dropIdx) {
            const [moved] = placed.splice(dragIdx, 1);
            placed.splice(dropIdx, 0, moved);
            renderBody();
          }
        });
      });

      document.getElementById('sa-undo-btn')?.addEventListener('click', () => {
        if (checkedState || !placed.length) return;
        const last = placed.pop();
        if (last) last.used = false;
        bridgeProgress = placed.length / Math.max(1, pool.length);
        renderBody();
      });

      const verifySentence = (typedOverride = '') => {
        if (checkedState) return;
        const targetStr = (item.answer_tokens || []).join(' ').trim();
        const userStr = typedOverride
          ? (typedOverride.match(/[A-Za-z0-9'’-]+|[.,!?;:]/g) || []).join(' ')
          : placed.map((x) => x.text).join(' ').trim();
        const norm = (s) => s.toLowerCase().replace(/\s+([.,!?;:])/g, '$1').trim();
        const ok = norm(userStr) === norm(targetStr);
        checkedState = { ok };
        if (ok) {
          combo += 1;
          maxCombo = Math.max(maxCombo, combo);
          correct += 1;
          score += 40 + combo * 10;
          bridgeProgress = 1;
          heroCross = 1;
          playSfx('hit');
          speak(item.sentence_en);
        } else {
          combo = 0;
          playSfx('miss');
        }
        renderBody();
      };

      document.getElementById('sa-check-btn')?.addEventListener('click', () => {
        const ki = document.getElementById('sa-key-input');
        verifySentence(ki?.value?.trim() || '');
      });
      document.getElementById('sa-next-btn')?.addEventListener('click', () => {
        idx += 1;
        if (idx < roundItems.length) loadCurrentItem();
        renderBody();
      });

      const ki = document.getElementById('sa-key-input');
      ki?.addEventListener('keydown', (e) => {
        if (e.isComposing) return;
        if (e.key === 'Enter') {
          e.preventDefault();
          if (checkedState) {
            idx += 1;
            if (idx < roundItems.length) loadCurrentItem();
            renderBody();
          } else {
            verifySentence(ki.value.trim());
          }
        }
      });
    };

    bindKeyboard((e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        if (checkedState) {
          document.getElementById('sa-next-btn')?.click();
        } else {
          document.getElementById('sa-check-btn')?.click();
        }
      } else if (e.key === 'Backspace') {
        e.preventDefault();
        document.getElementById('sa-undo-btn')?.click();
      }
    });

    renderBody();

    let heroAnimX = 65;
    startCanvasLoop(canvas, (dt) => {
      const targetX = heroCross ? 670 : 65 + bridgeProgress * 460;
      heroAnimX += (targetX - heroAnimX) * Math.min(1, dt * 6);
    }, (ctx, w, h, paused) => {
      const sky = ctx.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, '#0F172A');
      sky.addColorStop(1, '#312E81');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Left & Right cliffs
      ctx.fillStyle = '#059669';
      ctx.fillRect(0, 118, 120, 60);
      ctx.fillRect(w - 120, 118, 120, 60);

      // Animated Bridge Planks
      const totalSpan = w - 240;
      const builtWidth = totalSpan * Math.min(1, bridgeProgress);
      ctx.fillStyle = '#F59E0B';
      ctx.fillRect(120, 122, builtWidth, 14);

      if (heroImg.complete) ctx.drawImage(heroImg, heroAnimX - 28, 66, 56, 56);

      if (paused) {
        ctx.fillStyle = 'rgba(15,23,42,0.7)';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = '#FFFFFF';
        ctx.font = 'bold 22px system-ui';
        ctx.textAlign = 'center';
        ctx.fillText('TẠM DỪNG', w / 2, h / 2);
      }
    }, { fpsEl });
  }

  // -------------------------------------------------------------------------
  // MODE 4: LITTLE EXPLORERS LAB (Preschool Canvas Tracing + Phonics)
  // -------------------------------------------------------------------------
  async function runLittleExplorers(root, meta) {
    const cards = [
      { letter: 'A', word: 'Apple', ipa: '/ˈæp.əl/', vi: 'Quả táo đỏ', color: '#EF4444' },
      { letter: 'B', word: 'Ball', ipa: '/bɔːl/', vi: 'Quả bóng', color: '#3B82F6' },
      { letter: 'C', word: 'Cat', ipa: '/kæt/', vi: 'Chú mèo', color: '#F59E0B' },
      { letter: 'D', word: 'Duck', ipa: '/dʌk/', vi: 'Chú vịt', color: '#10B981' },
      { letter: 'E', word: 'Elephant', ipa: '/ˈel.ɪ.fənt/', vi: 'Chú voi', color: '#8B5CF6' },
      { letter: 'S', word: 'Sun', ipa: '/sʌn/', vi: 'Mặt trời', color: '#F97316' },
    ];
    let idx = 0;
    let strokes = 0;
    let score = 0;

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta)}
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div class="lg:col-span-7 luxury-card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <div class="text-xs font-mono font-bold text-amber-600 uppercase">Bảng Tập Viết Chữ Cái Canvas Cho Bé</div>
              <div class="text-xs font-bold text-emerald-600">⭐ Ngôi sao: <span id="le-stars">0</span></div>
            </div>
            <div class="relative rounded-2xl overflow-hidden border-2 border-amber-300 bg-amber-50">
              <canvas id="le-canvas" width="540" height="300" class="w-full h-auto block touch-none cursor-crosshair"></canvas>
            </div>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <button type="button" id="le-clear" class="px-3.5 py-2 rounded-xl surface-subtle text-xs font-bold">🧽 Viết lại</button>
              <button type="button" id="le-finish-letter" class="btn-primary-gradient px-4 py-2 text-xs font-bold">🌟 Hoàn thành chữ này!</button>
            </div>
          </div>
          <div class="lg:col-span-5 luxury-card p-5 space-y-4">
            <div class="flex flex-wrap gap-1.5">
              ${cards.map((c, i) => `
                <button type="button" data-le-idx="${i}" class="le-pick-btn px-3 py-1.5 rounded-xl text-sm font-extrabold ${i === idx ? 'bg-amber-500 text-white' : 'surface-subtle text-theme-primary'}">${c.letter}</button>
              `).join('')}
            </div>
            <div id="le-card-box" class="p-4 rounded-2xl surface-subtle space-y-2 text-center"></div>
          </div>
        </div>
      </div>
    `;

    wireHeaderControls(root);
    const canvas = document.getElementById('le-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');
    const inkCanvas = document.createElement('canvas');
    inkCanvas.width = canvas.width;
    inkCanvas.height = canvas.height;
    const inkCtx = inkCanvas.getContext('2d');
    let drawing = false;
    let lastPt = null;

    const renderLetterInfo = () => {
      const c = cards[idx];
      const box = document.getElementById('le-card-box');
      if (box) {
        box.innerHTML = `
          <div class="text-5xl font-extrabold" style="color:${c.color}">${c.letter}${c.letter.toLowerCase()}</div>
          <div class="text-xl font-extrabold text-theme-primary">${c.word}</div>
          <div class="text-xs font-mono text-indigo-600">${c.ipa}</div>
          <div class="text-sm font-semibold text-emerald-600">${c.vi}</div>
          <div class="flex justify-center gap-2 pt-2">
            <button type="button" id="le-say-normal" class="btn-primary-gradient px-3.5 py-1.5 text-xs">🔊 Nghe chuẩn</button>
            <button type="button" id="le-say-slow" class="px-3.5 py-1.5 rounded-full bg-cyan-500/15 text-cyan-700 text-xs font-bold">🐢 Nghe chậm</button>
          </div>
        `;
        document.getElementById('le-say-normal')?.addEventListener('click', () => speak(`${c.letter}. ${c.word}`));
        document.getElementById('le-say-slow')?.addEventListener('click', () => speak(c.word, true));
      }
      inkCtx.clearRect(0, 0, inkCanvas.width, inkCanvas.height);
      strokes = 0;
    };

    const getPos = (ev) => {
      const r = canvas.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * (canvas.width / r.width), y: (ev.clientY - r.top) * (canvas.height / r.height) };
    };
    canvas.addEventListener('pointerdown', (ev) => {
      drawing = true;
      lastPt = getPos(ev);
      strokes += 1;
    });
    canvas.addEventListener('pointermove', (ev) => {
      if (!drawing || !lastPt) return;
      const pt = getPos(ev);
      inkCtx.strokeStyle = cards[idx].color;
      inkCtx.lineWidth = 14;
      inkCtx.lineCap = 'round';
      inkCtx.beginPath();
      inkCtx.moveTo(lastPt.x, lastPt.y);
      inkCtx.lineTo(pt.x, pt.y);
      inkCtx.stroke();
      lastPt = pt;
    });
    const onPointerUp = () => { drawing = false; lastPt = null; };
    window.addEventListener('pointerup', onPointerUp);

    document.getElementById('le-clear')?.addEventListener('click', () => {
      inkCtx.clearRect(0, 0, inkCanvas.width, inkCanvas.height);
      strokes = 0;
    });
    document.getElementById('le-finish-letter')?.addEventListener('click', () => {
      if (strokes < 1) {
        notify('Bé hãy tô nét lên chữ cái trước nhé!', 'info');
        return;
      }
      score += 25;
      document.getElementById('le-stars').textContent = String(score);
      playSfx('victory');
      speak(`${cards[idx].letter}! ${cards[idx].word}`);
      saveProgress('little_explorers', { lastIdx: idx, stars: score }, score);
      idx = (idx + 1) % cards.length;
      root.querySelectorAll('.le-pick-btn').forEach((b, i) => {
        b.className = `le-pick-btn px-3 py-1.5 rounded-xl text-sm font-extrabold ${i === idx ? 'bg-amber-500 text-white' : 'surface-subtle text-theme-primary'}`;
      });
      renderLetterInfo();
    });
    root.querySelectorAll('.le-pick-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        idx = Number(btn.dataset.leIdx || 0);
        root.querySelectorAll('.le-pick-btn').forEach((b, i) => {
          b.className = `le-pick-btn px-3 py-1.5 rounded-xl text-sm font-extrabold ${i === idx ? 'bg-amber-500 text-white' : 'surface-subtle text-theme-primary'}`;
        });
        renderLetterInfo();
      });
    });

    renderLetterInfo();
    startCanvasLoop(canvas, () => {}, (ctx, w, h) => {
      ctx.fillStyle = '#FFFBEB';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#FDE68A';
      ctx.lineWidth = 2;
      ctx.setLineDash([8, 8]);
      ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(148,163,184,0.34)';
      ctx.font = 'bold 210px system-ui';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(cards[idx].letter, w / 2, h / 2 + 10);
      ctx.drawImage(inkCanvas, 0, 0);
    }, { fpsEl });
    runtime.extraCleanups.push(() => window.removeEventListener('pointerup', onPointerUp));
  }

  // -------------------------------------------------------------------------
  // MODE 5: SPELLING KINGDOM FORGE (IPA + Meaning -> Letter Anvil)
  // -------------------------------------------------------------------------
  async function runSpellingKingdom(root, meta) {
    let items = [];
    try {
      const r = await window.OmniAPI.get(`/api/games/round?mode=spelling_forge&cefr=${encodeURIComponent(activeCefr)}&count=10`);
      items = r?.items || [];
    } catch (_) {}
    if (!items.length) {
      root.innerHTML = `<div class="luxury-card p-6 text-center">Không tải được dữ liệu Spelling Kingdom.</div>`;
      return;
    }

    let idx = 0;
    let score = 0;
    let combo = 0;
    let maxCombo = 0;
    let correct = 0;
    let sparks = [];
    const tStart = Date.now();

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta)}
        <div class="luxury-card p-5 space-y-4">
          <canvas id="sk-canvas" width="760" height="140" class="w-full h-auto block rounded-2xl bg-slate-950"></canvas>
          <div id="sk-body" class="space-y-4"></div>
        </div>
      </div>
    `;

    wireHeaderControls(root);
    const canvas = document.getElementById('sk-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');

    const renderQ = () => {
      const box = document.getElementById('sk-body');
      if (!box) return;
      if (idx >= items.length) {
        saveProgress('spelling_kingdom', { lastScore: score }, score);
        reportRoundComplete('spelling_forge', score, correct, items.length, maxCombo, (Date.now() - tStart) / 1000);
        playSfx('victory');
        box.innerHTML = `
          <div class="text-center space-y-3 py-4">
            <div class="text-2xl font-extrabold text-rose-600">⚒️ Rèn xong ${correct}/${items.length} Thanh Gươm Chính Tả!</div>
            <div class="text-sm font-bold">Điểm: ${score} • Combo max: x${maxCombo}</div>
            <button type="button" id="sk-again" class="btn-primary-gradient px-4 py-2 text-xs">Rèn lượt mới</button>
          </div>
        `;
        document.getElementById('sk-again')?.addEventListener('click', () => runSpellingKingdom(root, meta));
        return;
      }
      const cur = items[idx];
      const opts = cur.options || [];
      box.innerHTML = `
        <div class="flex justify-between text-xs font-mono font-bold">
          <span class="text-rose-600">TỪ ${idx + 1}/${items.length} • ${esc(cur.cefr)}</span>
          <span class="text-emerald-600">Điểm: ${score} • Combo x${combo}</span>
        </div>
        <div class="p-4 rounded-2xl surface-subtle flex flex-wrap items-center justify-between gap-3">
          <div>
            <div class="text-xs font-mono text-indigo-600">Phát âm chuẩn: ${esc(cur.ipa)}</div>
            <div class="text-base font-extrabold text-theme-primary mt-0.5">🇻🇳 ${esc(cur.meaning_vi)}</div>
          </div>
          <button type="button" id="sk-say" class="btn-primary-gradient px-3.5 py-1.5 text-xs">🔊 Nghe từ</button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          ${opts.map((opt) => `<button type="button" data-ans="${esc(opt)}" class="sk-opt-btn p-3.5 rounded-xl surface-subtle border border-[var(--border-glass)] hover:border-rose-500 font-mono text-base font-bold text-theme-primary transition">${esc(opt)}</button>`).join('')}
        </div>
        <div class="flex gap-2 items-center">
          <input id="sk-type-inp" type="text" autocomplete="off" spellcheck="false" placeholder="Hoặc gõ chính tả trực tiếp rồi bấm Enter..." class="studio-input flex-1 text-xs font-mono" />
          <button type="button" id="sk-type-submit" class="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold">Rèn từ</button>
        </div>
        <div id="sk-fb" class="text-xs font-bold"></div>
      `;

      document.getElementById('sk-say')?.addEventListener('click', () => speak(cur.answer));
      const submitGuess = (val) => {
        const ok = val.trim().toLowerCase() === String(cur.answer || '').trim().toLowerCase();
        const fb = document.getElementById('sk-fb');
        if (ok) {
          combo += 1; maxCombo = Math.max(maxCombo, combo); correct += 1;
          score += 35 + combo * 10;
          for (let i = 0; i < 16; i += 1) {
            sparks.push({ x: 380, y: 75, vx: (Math.random() - 0.5) * 260, vy: -40 - Math.random() * 140, life: 0.7 });
          }
          playSfx('combo');
          speak(cur.answer);
          if (fb) fb.innerHTML = `<span class="text-emerald-600">✅ Chính xác: <strong>${esc(cur.answer)}</strong></span>`;
        } else {
          combo = 0;
          playSfx('miss');
          if (fb) fb.innerHTML = `<span class="text-rose-600">❌ Sai rồi! Chính tả đúng là: <strong>${esc(cur.answer)}</strong></span>`;
        }
        idx += 1;
        setTimeout(renderQ, 900);
      };

      box.querySelectorAll('.sk-opt-btn').forEach((b) => b.addEventListener('click', () => submitGuess(b.dataset.ans || '')));
      const inp = document.getElementById('sk-type-inp');
      document.getElementById('sk-type-submit')?.addEventListener('click', () => submitGuess(inp?.value || ''));
      inp?.addEventListener('keydown', (e) => {
        if (!e.isComposing && e.key === 'Enter') {
          e.preventDefault();
          submitGuess(inp.value);
        }
      });
    };

    renderQ();
    startCanvasLoop(canvas, (dt) => {
      sparks = sparks.filter((s) => {
        s.x += s.vx * dt; s.y += s.vy * dt; s.vy += 260 * dt; s.life -= dt;
        return s.life > 0;
      });
    }, (ctx, w, h) => {
      ctx.fillStyle = '#0F172A'; ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#475569'; ctx.fillRect(300, 82, 160, 28);
      ctx.fillStyle = '#94A3B8'; ctx.fillRect(330, 110, 100, 22);
      ctx.fillStyle = '#F59E0B';
      sparks.forEach((s) => { ctx.globalAlpha = s.life; ctx.fillRect(s.x, s.y, 6, 6); });
      ctx.globalAlpha = 1;
    }, { fpsEl });
  }

  // -------------------------------------------------------------------------
  // MODE 6: ENGLISH LIFE SIMULATOR (Branching Conversations + TTS)
  // -------------------------------------------------------------------------
  async function runEnglishLife(root, meta) {
    const scenarios = (worldData.life_scenarios && worldData.life_scenarios.length) ? worldData.life_scenarios : [];
    if (!scenarios.length) {
      root.innerHTML = `<div class="luxury-card p-6 text-center">Chưa có kịch bản English Life.</div>`;
      return;
    }
    let scIdx = 0;
    let nodeId = scenarios[0].start_node;
    let score = 0;
    let log = [];

    const renderSc = () => {
      const sc = scenarios[scIdx];
      const node = nodeId === 'END' ? null : sc.nodes?.[nodeId];
      root.innerHTML = `
        <div class="space-y-4">
          ${buildStageHeader(meta)}
          <div class="luxury-card p-5 space-y-4">
            <div class="flex flex-wrap gap-2">
              ${scenarios.map((s, i) => `
                <button type="button" data-el-sc="${i}" class="el-sc-btn px-3 py-1.5 rounded-full text-xs font-bold ${i === scIdx ? 'bg-cyan-600 text-white' : 'surface-subtle text-theme-secondary'}">
                  ${esc(s.cefr)}: ${esc(s.title.split('—')[0].trim())}
                </button>
              `).join('')}
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div class="lg:col-span-5 rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-slate-900 text-white">
                <img src="${sc.art_asset}" alt="${esc(sc.setting)}" class="w-full h-40 object-cover" />
                <div class="p-4 space-y-1">
                  <div class="text-[11px] font-mono text-cyan-300 uppercase">${esc(sc.setting)}</div>
                  <div class="text-base font-extrabold">${esc(sc.title)}</div>
                  <div class="text-xs text-slate-300">Nhân vật đối thoại: <strong>${esc(sc.npc_name)}</strong> • Điểm giao tiếp: <strong class="text-amber-300">${score}</strong></div>
                </div>
              </div>
              <div class="lg:col-span-7 space-y-3">
                ${node ? `
                  <div class="p-4 rounded-2xl surface-subtle space-y-2 border border-cyan-500/25">
                    <div class="flex items-center justify-between">
                      <span class="text-xs font-mono font-bold text-cyan-600">🗣️ ${esc(node.speaker)}</span>
                      <button type="button" id="el-npc-say" class="px-2.5 py-1 rounded-full bg-cyan-500/15 text-cyan-700 text-xs font-bold">🔊 Nghe thoại</button>
                    </div>
                    <p class="text-base font-bold text-theme-primary">${esc(node.line_en)}</p>
                    <p class="text-xs text-theme-muted">${esc(node.line_vi)}</p>
                  </div>
                  <div class="space-y-2">
                    <div class="text-xs font-bold text-theme-secondary">Chọn cách phản hồi phù hợp nhất:</div>
                    ${(node.choices || []).map((c, idx) => `
                      <button type="button" data-el-ch="${idx}" class="el-ch-btn w-full text-left p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)] hover:border-cyan-500 transition space-y-1">
                        <div class="text-sm font-bold text-theme-primary">${esc(c.text_en)}</div>
                        <div class="text-[11px] font-mono text-cyan-600">Sắc thái: ${esc(c.tone)}</div>
                      </button>
                    `).join('')}
                  </div>
                ` : `
                  <div class="p-5 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 space-y-3">
                    <div class="text-xl font-extrabold text-emerald-700">🎉 Hoàn thành tình huống!</div>
                    <div class="text-sm font-bold">Điểm giao tiếp tự nhiên: ${score}</div>
                    <button type="button" id="el-next-sc" class="btn-primary-gradient px-4 py-2 text-xs">Chuyển tình huống tiếp theo →</button>
                  </div>
                `}
                ${log.length ? `
                  <div class="p-3 rounded-xl bg-[var(--bg-subtle)] space-y-1.5 max-h-40 overflow-y-auto text-xs">
                    ${log.slice(-3).map((l) => `<div><strong>${l.score >= 30 ? '✅' : '💡'}</strong> ${esc(l.fb)}</div>`).join('')}
                  </div>
                ` : ''}
              </div>
            </div>
          </div>
        </div>
      `;

      wireHeaderControls(root);
      document.getElementById('gw-fps-badge').textContent = 'LIVE NPC';
      document.getElementById('el-npc-say')?.addEventListener('click', () => speak(node?.line_en));
      root.querySelectorAll('.el-sc-btn').forEach((b) => {
        b.addEventListener('click', () => {
          scIdx = Number(b.dataset.elSc || 0);
          nodeId = scenarios[scIdx].start_node;
          score = 0; log = [];
          renderSc();
        });
      });
      root.querySelectorAll('.el-ch-btn').forEach((b) => {
        b.addEventListener('click', () => {
          const ch = node.choices[Number(b.dataset.elCh)];
          if (!ch) return;
          score += Number(ch.score || 20);
          log.push({ score: ch.score, fb: ch.feedback_vi });
          playSfx(ch.score >= 30 ? 'hit' : 'miss');
          speak(ch.text_en);
          nodeId = ch.next || 'END';
          if (nodeId === 'END') {
            saveProgress('english_life', { lastScenario: sc.slug, score }, score);
            reportRoundComplete('english_life', score, Math.max(1, log.length), Math.max(1, log.length), 1, 45);
          }
          renderSc();
        });
      });
      document.getElementById('el-next-sc')?.addEventListener('click', () => {
        scIdx = (scIdx + 1) % scenarios.length;
        nodeId = scenarios[scIdx].start_node;
        score = 0; log = [];
        renderSc();
      });
    };
    renderSc();
  }

  // -------------------------------------------------------------------------
  // MODE 7: LISTENING SONAR QUEST (Audio Mission Decoder + Radar Canvas)
  // -------------------------------------------------------------------------
  async function runListeningAdventure(root, meta) {
    let items = [];
    try {
      const r = await window.OmniAPI.get(`/api/games/round?mode=listening_blitz&cefr=${encodeURIComponent(activeCefr)}&count=10`);
      items = r?.items || [];
    } catch (_) {}
    if (!items.length) {
      root.innerHTML = `<div class="luxury-card p-6 text-center">Không tải được dữ liệu Listening Sonar.</div>`;
      return;
    }
    let idx = 0;
    let score = 0;
    let combo = 0;
    let maxCombo = 0;
    let correct = 0;
    let wavePulse = 0;
    const tStart = Date.now();

    root.innerHTML = `
      <div class="space-y-4">
        ${buildStageHeader(meta)}
        <div class="luxury-card p-5 space-y-4">
          <canvas id="ls-canvas" width="760" height="140" class="w-full h-auto block rounded-2xl bg-slate-950"></canvas>
          <div id="ls-body" class="space-y-4"></div>
        </div>
      </div>
    `;
    wireHeaderControls(root);
    const canvas = document.getElementById('ls-canvas');
    const fpsEl = document.getElementById('gw-fps-badge');

    const renderLs = () => {
      const box = document.getElementById('ls-body');
      if (!box) return;
      if (idx >= items.length) {
        saveProgress('listening_adventure', { lastScore: score }, score);
        reportRoundComplete('listening_blitz', score, correct, items.length, maxCombo, (Date.now() - tStart) / 1000);
        playSfx('victory');
        box.innerHTML = `
          <div class="text-center space-y-3 py-4">
            <div class="text-2xl font-extrabold text-indigo-600">🎧 Giải mã xong ${correct}/${items.length} Tín Hiệu Audio!</div>
            <div class="text-sm font-bold">Điểm: ${score} • Combo max: x${maxCombo}</div>
            <button type="button" id="ls-again" class="btn-primary-gradient px-4 py-2 text-xs">Nghe lượt mới</button>
          </div>
        `;
        document.getElementById('ls-again')?.addEventListener('click', () => runListeningAdventure(root, meta));
        return;
      }
      const cur = items[idx];
      box.innerHTML = `
        <div class="flex justify-between text-xs font-mono font-bold">
          <span class="text-indigo-600">TÍN HIỆU ${idx + 1}/${items.length} • ${esc(cur.cefr)}</span>
          <span class="text-emerald-600">Điểm: ${score} • Combo x${combo}</span>
        </div>
        <div class="p-4 rounded-2xl surface-subtle flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-sm font-bold text-theme-primary">Bấm nút nghe và chọn từ chính xác được phát:</div>
            <div class="text-xs text-theme-muted">Nghĩa gợi ý: ${esc(cur.meaning_vi)}</div>
          </div>
          <div class="flex gap-2">
            <button type="button" id="ls-play-1x" class="btn-primary-gradient px-4 py-2 text-xs">🔊 Nghe chuẩn</button>
            <button type="button" id="ls-play-slow" class="px-3.5 py-2 rounded-full bg-cyan-500/15 text-cyan-700 text-xs font-bold">🐢 0.65x</button>
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          ${(cur.options || []).map((o) => `<button type="button" data-ans="${esc(o)}" class="ls-opt-btn p-3.5 rounded-xl surface-subtle border border-[var(--border-glass)] hover:border-indigo-500 font-bold text-base text-theme-primary transition">${esc(o)}</button>`).join('')}
        </div>
        <div id="ls-fb" class="text-xs font-bold"></div>
      `;
      const fireAudio = (slow) => {
        wavePulse = 1;
        speak(cur.answer, slow);
      };
      document.getElementById('ls-play-1x')?.addEventListener('click', () => fireAudio(false));
      document.getElementById('ls-play-slow')?.addEventListener('click', () => fireAudio(true));
      setTimeout(() => fireAudio(false), 200);

      box.querySelectorAll('.ls-opt-btn').forEach((b) => {
        b.addEventListener('click', () => {
          const ok = (b.dataset.ans || '') === (cur.answer || '');
          const fb = document.getElementById('ls-fb');
          if (ok) {
            combo += 1; maxCombo = Math.max(maxCombo, combo); correct += 1;
            score += 35 + combo * 10;
            playSfx('combo');
            if (fb) fb.innerHTML = `<span class="text-emerald-600">✅ Chuẩn xác! Từ: <strong>${esc(cur.answer)}</strong> ${esc(cur.ipa)}</span>`;
          } else {
            combo = 0;
            playSfx('miss');
            if (fb) fb.innerHTML = `<span class="text-rose-600">❌ Đáp án đúng: <strong>${esc(cur.answer)}</strong> ${esc(cur.ipa)}</span>`;
          }
          idx += 1;
          setTimeout(renderLs, 850);
        });
      });
    };

    renderLs();
    startCanvasLoop(canvas, (dt) => {
      if (wavePulse > 0) wavePulse = Math.max(0, wavePulse - dt * 1.1);
    }, (ctx, w, h, paused, ts) => {
      ctx.fillStyle = '#020617'; ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#6366F1';
      ctx.lineWidth = 3;
      ctx.beginPath();
      const amp = 10 + wavePulse * 38;
      for (let x = 0; x <= w; x += 12) {
        const y = h / 2 + Math.sin(x * 0.03 + ts * 0.008) * amp * Math.sin((x / w) * Math.PI);
        if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }, { fpsEl });
  }

  window.OmniGameWorld = {
    renderGameWorld,
    destroy: () => cleanupRuntime(),
  };
})();
