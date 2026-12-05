/* ==========================================================================
   OmniEnglish AI V11 — Isolated Workspaces, Groq Red-Pen Clinic,
   44-Phoneme IPA Video Console, 60fps Hero & Cinema Audio
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, toast, confetti, renderLucide } = window.OmniUI;

  let initialized = false;
  let cinemaAccent = 'UK';
  let isCinemaSpeaking = false;
  let ribbonEnergy = 0.22;
  const CINEMA_SENTENCE = 'Sustainable urban planning significantly reduces carbon emissions while elevating daily quality of life.';

  /* ---------------- 1. Hero 60fps Orbital Particles ---------------- */
  function initHeroParticles() {
    const canvas = document.getElementById('hero-particles');
    const section = document.getElementById('hero-section');
    if (!canvas || !section || canvas.dataset.orbitalManaged === '1') return;
    canvas.dataset.orbitalManaged = '1';

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let w = 0;
    let h = 0;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const dots = [];
    const mouse = { x: -9999, y: -9999, active: false };

    function buildDots() {
      dots.length = 0;
      const cx = w * 0.66;
      const cy = h * 0.52;
      const count = 220;
      const palette = ['#3B82F6', '#6366F1', '#94A3B8', '#CBD5E1'];

      for (let i = 0; i < count; i++) {
        const ring = 70 + (i / count) * Math.max(w, h) * 0.58;
        const angle = i * 0.41 + (Math.random() - 0.5) * 0.25;
        const bx = cx + Math.cos(angle) * ring * 1.15;
        const by = cy + Math.sin(angle) * ring * 0.72;
        dots.push({
          bx, by, x: bx, y: by, vx: 0, vy: 0, angle, ring,
          speed: 0.00028 + (i % 5) * 0.00006,
          r: i % 3 === 0 ? 1.8 : 1.25,
          color: palette[i % palette.length],
          alpha: 0.28 + (i % 4) * 0.14,
        });
      }
    }

    function resize() {
      const rect = section.getBoundingClientRect();
      const nw = rect.width || section.clientWidth || 720;
      const nh = rect.height || section.clientHeight || 340;
      if (!nw || !nh) return;
      if (nw === w && nh === h) return;
      w = nw;
      h = nh;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildDots();
    }

    if (typeof ResizeObserver !== 'undefined') {
      new ResizeObserver(resize).observe(section);
    }
    section.addEventListener('mousemove', (e) => {
      const rect = section.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
      mouse.active = true;
    });
    section.addEventListener('mouseleave', () => { mouse.active = false; });
    window.addEventListener('resize', resize);
    resize();

    function tick() {
      if (!w || !h) resize();
      if (w && h) {
        ctx.clearRect(0, 0, w, h);
        const cx = w * 0.66;
        const cy = h * 0.52;
        for (let i = 0; i < dots.length; i++) {
          const d = dots[i];
          d.angle += d.speed;
          d.bx = cx + Math.cos(d.angle) * d.ring * 1.15;
          d.by = cy + Math.sin(d.angle) * d.ring * 0.72;
          d.vx += (d.bx - d.x) * 0.045;
          d.vy += (d.by - d.y) * 0.045;
          if (mouse.active) {
            const dx = d.x - mouse.x;
            const dy = d.y - mouse.y;
            const dist = Math.hypot(dx, dy);
            if (dist < 130 && dist > 1) {
              const force = (1 - dist / 130) * 1.6;
              d.vx += (dx / dist) * force;
              d.vy += (dy / dist) * force;
            }
          }
          d.vx *= 0.84;
          d.vy *= 0.84;
          d.x += d.vx;
          d.y += d.vy;
          ctx.beginPath();
          ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
          ctx.fillStyle = d.color;
          ctx.globalAlpha = d.alpha;
          ctx.fill();
        }
        ctx.globalAlpha = 1;
      }
      requestAnimationFrame(tick);
    }
    tick();
  }

  /* ---------------- 2. Cinema Showcase + WebAudio Analyser ---------------- */
  let cinemaAudioCtx = null;
  let cinemaAnalyser = null;
  let cinemaFreqData = null;
  let cinemaSource = null;
  let cinemaAbort = null;
  let cinemaToken = 0;

  function setCinemaBtnState(mode) {
    const icon = document.getElementById('cinema-play-icon');
    const text = document.getElementById('cinema-play-text');
    const dot = document.getElementById('cinema-dot');
    if (mode === 'loading') {
      if (icon) icon.textContent = '⏳';
      if (text) text.textContent = `Đang tải giọng ${cinemaAccent}...`;
      if (dot) dot.className = 'w-2 h-2 rounded-full bg-amber-400 animate-pulse';
    } else if (mode === 'playing') {
      if (icon) icon.textContent = '■';
      if (text) text.textContent = `Đang phát giọng ${cinemaAccent}...`;
      if (dot) dot.className = 'w-2 h-2 rounded-full bg-emerald-400 animate-pulse';
    } else {
      if (icon) icon.textContent = '▶';
      if (text) text.textContent = 'Nghe mẫu bản xứ Neural Voice (Band 9.0)';
      if (dot) dot.className = 'w-2 h-2 rounded-full bg-blue-500';
    }
  }

  function setCinemaAccent(acc) {
    const nextAcc = acc === 'US' ? 'US' : 'UK';
    if (nextAcc !== cinemaAccent && isCinemaSpeaking) {
      resetCinemaBtn();
    }
    cinemaAccent = nextAcc;
    const uk = document.getElementById('cin-uk');
    const us = document.getElementById('cin-us');
    if (uk) uk.className = cinemaAccent === 'UK' ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all' : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
    if (us) us.className = cinemaAccent === 'US' ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all' : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
  }

  function resetCinemaBtn() {
    cinemaToken += 1;
    isCinemaSpeaking = false;
    if (cinemaAbort) {
      try { cinemaAbort.abort(); } catch (_) {}
      cinemaAbort = null;
    }
    if (cinemaSource) {
      try { cinemaSource.stop(); } catch (_) {}
      try { cinemaSource.disconnect(); } catch (_) {}
      cinemaSource = null;
    }
    window.OmniTTS?.stop?.();
    setCinemaBtnState('idle');
  }

  async function toggleCinemaSpeech() {
    if (isCinemaSpeaking) {
      resetCinemaBtn();
      return;
    }
    window.ZopaMediaController?.stopAll?.('cinema');
    window.ZopaMediaController?.register?.('cinema', () => resetCinemaBtn());
    const myToken = ++cinemaToken;
    isCinemaSpeaking = true;
    setCinemaBtnState('loading');

    const controller = new AbortController();
    cinemaAbort = controller;
    const timeoutId = setTimeout(() => controller.abort(), 9000);

    try {
      const url = `/api/audio/tts?text=${encodeURIComponent(CINEMA_SENTENCE)}&accent=${encodeURIComponent(cinemaAccent)}&rate=${encodeURIComponent('+0%')}`;
      const resp = await fetch(url, { signal: controller.signal });
      if (!resp.ok) throw new Error('TTS HTTP ' + resp.status);
      const buf = await resp.arrayBuffer();
      clearTimeout(timeoutId);
      if (myToken !== cinemaToken || !isCinemaSpeaking) return;

      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        if (!cinemaAudioCtx) cinemaAudioCtx = new AC();
        if (cinemaAudioCtx.state === 'suspended') await cinemaAudioCtx.resume();
        if (!cinemaAnalyser) {
          cinemaAnalyser = cinemaAudioCtx.createAnalyser();
          cinemaAnalyser.fftSize = 128;
          cinemaFreqData = new Uint8Array(cinemaAnalyser.frequencyBinCount);
        }
        const decoded = await cinemaAudioCtx.decodeAudioData(buf.slice(0));
        if (myToken !== cinemaToken || !isCinemaSpeaking) return;
        const src = cinemaAudioCtx.createBufferSource();
        src.buffer = decoded;
        src.connect(cinemaAnalyser);
        cinemaAnalyser.connect(cinemaAudioCtx.destination);
        cinemaSource = src;
        setCinemaBtnState('playing');
        src.onended = () => {
          if (myToken === cinemaToken) resetCinemaBtn();
        };
        src.start(0);
        return;
      }
    } catch (_) {
      clearTimeout(timeoutId);
      if (myToken !== cinemaToken) return;
    }

    if (window.OmniTTS?.playNeuralTts) {
      window.OmniTTS.playNeuralTts(
        CINEMA_SENTENCE,
        cinemaAccent,
        '+0%',
        () => { if (myToken === cinemaToken) resetCinemaBtn(); },
        'Neural Voice Showcase',
        (st) => {
          if (myToken !== cinemaToken) return;
          if (st === 'loading') setCinemaBtnState('loading');
          else if (st === 'playing') setCinemaBtnState('playing');
          else if (st === 'ended' || st === 'stopped' || st === 'error') resetCinemaBtn();
        }
      );
    } else {
      resetCinemaBtn();
    }
  }

  function initSpectralRibbon() {
    const canvas = document.getElementById('spectral-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let w = 0;
    let h = 0;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let t = 0;

    function resize() {
      const host = canvas.parentElement;
      const rect = host?.getBoundingClientRect();
      const nw = (rect && rect.width > 20) ? rect.width : (host?.clientWidth || 720);
      const nh = (rect && rect.height > 20) ? rect.height : (host?.clientHeight || 260);
      if (nw === w && nh === h) return;
      w = nw;
      h = nh;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    if (typeof ResizeObserver !== 'undefined' && canvas.parentElement) {
      new ResizeObserver(resize).observe(canvas.parentElement);
    }
    window.addEventListener('resize', resize);
    resize();

    function draw() {
      if (!w || !h) resize();
      ctx.clearRect(0, 0, w, h);

      let audioBoost = 0;
      if (isCinemaSpeaking && cinemaAnalyser && cinemaFreqData) {
        cinemaAnalyser.getByteFrequencyData(cinemaFreqData);
        let sum = 0;
        for (let b = 0; b < 24; b++) sum += cinemaFreqData[b];
        audioBoost = Math.min(1.15, (sum / (24 * 255)) * 1.9);
      } else if (isCinemaSpeaking) {
        audioBoost = 0.65 + Math.sin(t * 7) * 0.25;
      }

      const targetEnergy = isCinemaSpeaking ? Math.max(0.45, audioBoost) : 0.26;
      ribbonEnergy += (targetEnergy - ribbonEnergy) * 0.1;
      t += 0.02 + ribbonEnergy * 0.018;
      const baseY = h * 0.48;

      // Ambient radial aurora glow inside obsidian card
      const glow = ctx.createRadialGradient(w * 0.5, baseY * 0.9, 10, w * 0.5, baseY, w * 0.52);
      glow.addColorStop(0, `rgba(79, 70, 229, ${0.14 + ribbonEnergy * 0.18})`);
      glow.addColorStop(0.55, `rgba(56, 189, 248, ${0.08 + ribbonEnergy * 0.1})`);
      glow.addColorStop(1, 'rgba(8, 9, 12, 0)');
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, w, h);

      // Subtle vertical spectrum harmonic bars at center
      const bars = 40;
      const barSpan = w * 0.64;
      const startX = (w - barSpan) * 0.5;
      for (let b = 0; b < bars; b++) {
        const binVal = (isCinemaSpeaking && cinemaFreqData)
          ? (cinemaFreqData[b % 32] / 255)
          : (0.16 + 0.12 * Math.sin(t * 2.2 + b * 0.45));
        const bh = Math.max(6, binVal * (isCinemaSpeaking ? 76 : 26) * Math.sin((b / (bars - 1)) * Math.PI));
        const bx = startX + (b / (bars - 1)) * barSpan;
        ctx.fillStyle = b % 2 === 0 ? `rgba(56, 189, 248, ${0.18 + binVal * 0.35})` : `rgba(129, 140, 248, ${0.18 + binVal * 0.35})`;
        ctx.fillRect(bx - 1.5, baseY - bh * 0.5, 3, bh);
      }

      // Multi-harmonic luminous aurora ribbons
      const layers = 14;
      for (let i = 0; i < layers; i++) {
        const ratio = i / (layers - 1);
        const grad = ctx.createLinearGradient(w * 0.08, 0, w * 0.92, 0);
        grad.addColorStop(0.0, 'rgba(37, 99, 235, 0)');
        grad.addColorStop(0.2, `rgba(59, 130, 246, ${0.52 - ratio * 0.24})`);
        grad.addColorStop(0.48, `rgba(56, 189, 248, ${0.65 - ratio * 0.24})`);
        grad.addColorStop(0.72, `rgba(245, 158, 11, ${0.52 - ratio * 0.22})`);
        grad.addColorStop(0.88, `rgba(244, 114, 182, ${0.38 - ratio * 0.18})`);
        grad.addColorStop(1.0, 'rgba(244, 114, 182, 0)');
        ctx.beginPath();
        const steps = 64;
        for (let s = 0; s <= steps; s++) {
          const xNorm = s / steps;
          const x = w * 0.06 + xNorm * (w * 0.88);
          const env = Math.sin(xNorm * Math.PI);
          const arch = -Math.pow(env, 1.3) * (46 + ribbonEnergy * 34);
          const wave = Math.sin(xNorm * 6.5 + t * 1.45 + i * 0.28) * (10 + ribbonEnergy * 24) * env;
          const y = baseY + arch + wave + (ratio - 0.5) * 24;
          if (s === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = grad;
        ctx.lineWidth = 1.6 + (1 - ratio) * 1.15;
        ctx.stroke();
      }
      requestAnimationFrame(draw);
    }
    draw();
  }

  /* ---------------- 3. 12 Magnetic Antigravity Dock Orbs ---------------- */
  const skillOrbs = [
    { label: 'Sửa câu AI', view: 'ai-clinic', svg: '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>' },
    { label: '44 Âm IPA', view: 'youtube', sub: 'ipa', svg: '<path d="M4 12h2l2-5 4 10 2-5h6"/>' },
    { label: 'Video Sync', view: 'youtube', svg: '<path d="M3 14v-3a9 9 0 0 1 18 0v3"/><path d="M21 16a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3v5Z"/><path d="M3 16a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3v5Z"/>' },
    { label: 'Nhạc US-UK', view: 'music', svg: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>' },
    { label: 'IELTS 3 Cấp', view: 'IELTS', svg: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>' },
    { label: 'TOEIC 7 Phần', view: 'TOEIC', svg: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>' },
    { label: 'Truyện hay', view: 'immersion', svg: '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>' },
    { label: 'Ngữ pháp A1–C2', view: 'grammar', svg: '<path d="M4 6h16M4 12h10M4 18h14"/>' },
    { label: 'Lộ trình 120 Bài', view: 'tracks', svg: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h10M7 13h6"/>' },
    { label: 'Kho 261k Từ', view: 'vocab', svg: '<rect x="4" y="6" width="16" height="12" rx="2"/><path d="M8 3h8"/>' },
    { label: 'Lớp học & Đấu', view: 'social', svg: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/>' },
    { label: 'Tra nhanh ⌘K', action: 'spotlight', svg: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>' },
  ];

  function initAntigravityRibbon() {
    const strip = document.getElementById('antigravity-strip');
    if (!strip) return;
    strip.innerHTML = skillOrbs.map((item, idx) => `
      <div class="ag-orb-wrap relative flex flex-col items-center" style="--orb-idx: ${idx}" data-idx="${idx}">
        <span class="ag-tooltip absolute -top-9 px-2.5 py-1 rounded-full bg-carbon text-white text-[11px] font-medium whitespace-nowrap shadow-md">${escapeHtml(item.label)}</span>
        <button data-orb-idx="${idx}" aria-label="${escapeHtml(item.label)}" class="ag-orb-btn w-[54px] h-[54px] rounded-full bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] orb-shadow flex items-center justify-center text-theme-primary cursor-pointer">
          <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${item.svg}</svg>
        </button>
      </div>
    `).join('');

    const orbBtns = Array.from(strip.querySelectorAll('.ag-orb-btn'));
    const resetDock = () => {
      orbBtns.forEach((b) => {
        b.style.transform = '';
        b.classList.remove('orb-hovered');
      });
    };

    strip.addEventListener('mousemove', (e) => {
      if (window.innerWidth < 768) return;
      let closestIdx = -1;
      let minDist = Infinity;
      orbBtns.forEach((b, idx) => {
        const rect = b.getBoundingClientRect();
        const cx = rect.left + rect.width / 2;
        const dist = Math.abs(e.clientX - cx);
        if (dist < minDist) {
          minDist = dist;
          closestIdx = idx;
        }
      });
      if (minDist > 110) {
        resetDock();
        return;
      }
      orbBtns.forEach((b, idx) => {
        const delta = Math.abs(idx - closestIdx);
        if (delta === 0) {
          b.style.transform = 'translateY(-8px) scale(1.28)';
          b.classList.add('orb-hovered');
        } else if (delta === 1) {
          b.style.transform = 'translateY(-3px) scale(1.12)';
          b.classList.remove('orb-hovered');
        } else if (delta === 2) {
          b.style.transform = 'translateY(-1px) scale(1.04)';
          b.classList.remove('orb-hovered');
        } else {
          b.style.transform = '';
          b.classList.remove('orb-hovered');
        }
      });
    });

    strip.addEventListener('mouseleave', resetDock);

    orbBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = skillOrbs[Number(btn.dataset.orbIdx)];
        if (!item) return;
        const rip = document.createElement('span');
        rip.className = 'ag-orb-ripple';
        btn.appendChild(rip);
        setTimeout(() => rip.remove(), 560);
        window.OmniSFX?.play('click');
        if (item.action === 'spotlight') document.getElementById('btn-open-spotlight')?.click();
        else if (item.view) window.OmniApp?.navigateTo?.(item.view, item.sub || null);
      });
    });
  }

  /* ---------------- 4. Groq Red-Pen Clinic (#ai-upgrade-section) ---------------- */
  let currentUpgradeStyle = 'academic';
  const UPGRADE_PRESETS = {
    grammar_err: 'Yesterday she go to school with her friend and forget her book.',
    writing: 'I think technology is very good for students to learn fast.',
    office: 'Sorry I am late for the meeting because of traffic jam.',
    speaking: 'In my free time I like to read books because it helps me relax.',
  };

  function loadUpgradePreset(key) {
    const inp = document.getElementById('upgrade-input');
    if (inp && UPGRADE_PRESETS[key]) {
      inp.value = UPGRADE_PRESETS[key];
      runUpgradeAnalysis();
    }
  }

  function setUpgradeStyle(style) {
    currentUpgradeStyle = style;
    document.querySelectorAll('.ustyle-btn').forEach((btn) => {
      const active = btn.dataset.ustyle === style;
      btn.className = active
        ? 'ustyle-btn px-3 py-1 rounded-full font-medium bg-white text-carbon shadow-sm transition-all'
        : 'ustyle-btn px-3 py-1 rounded-full font-medium text-theme-muted hover:text-theme-primary transition-all';
    });
    runUpgradeAnalysis();
  }

  let clinicReqSeq = 0;

  async function runUpgradeAnalysis() {
    const inp = document.getElementById('upgrade-input');
    const out = document.getElementById('upgrade-output');
    const badge = document.getElementById('upgrade-band-badge');
    const btn = document.getElementById('upgrade-submit-btn');
    const raw = (inp?.value || '').trim();
    if (!raw || !out) return;

    const mySeq = ++clinicReqSeq;
    if (btn) { btn.disabled = true; btn.textContent = 'Đang chấm nhanh...'; }
    if (badge) {
      badge.className = 'font-mono text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-600 animate-pulse';
      badge.textContent = 'Đang chấm...';
    }
    out.innerHTML = `
      <div class="p-4 rounded-2xl bg-[var(--bg-subtle)] hairline-border space-y-2.5 animate-pulse">
        <div class="flex items-center gap-2 text-xs font-semibold text-indigo-600">
          <span class="w-2 h-2 rounded-full bg-indigo-500 animate-ping"></span>
          <span>⚡ Groq AI đang soi lỗi ngữ pháp &amp; nâng cấp từ vựng tức thì...</span>
        </div>
        <div class="h-3.5 w-3/4 rounded-full bg-black/10"></div>
        <div class="h-3.5 w-1/2 rounded-full bg-black/10"></div>
      </div>
    `;
    window.OmniMascot?.setMood?.('thinking', '', 0);

    try {
      const res = await window.OmniAPI.post('/api/ai/check-errors', {
        text: raw,
        target_style: currentUpgradeStyle,
        prompt: 'General English & IELTS Error Clinic',
      });
      if (mySeq !== clinicReqSeq) return;

      if (res.is_valid === false) {
        if (badge) {
          badge.className = 'font-mono text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700';
          badge.textContent = 'Band 0.0';
        }
        window.OmniMascot?.setMood?.('gibberish', 'Ủa tiếng hành tinh nào đây bạn ơi? Gõ tiếng Anh thật đi nè!', 6000);
        out.innerHTML = `
          <div class="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800 space-y-1.5">
            <div class="font-bold text-xs uppercase tracking-wider">⛔ Bị từ chối bởi 261k Vocab Gatekeeper · Band 0.0</div>
            <div class="text-sm">${escapeHtml(res.feedback_vi || 'Nội dung không hợp lệ hoặc sai chính tả quá nhiều.')}</div>
          </div>
        `;
        return;
      }

      const bBefore = res.band_before ?? 5.0;
      const bAfter = res.band_after ?? 8.0;
      const upgraded = res.upgraded_text || res.upgraded || raw;
      const errs = res.inline_errors || [];
      const lexUp = res.lexical_upgrades || [];
      const fbVi = res.feedback_vi || '';

      if (badge) {
        badge.className = 'font-mono text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700';
        badge.textContent = `${bBefore} → ${bAfter}`;
      }
      window.OmniMascot?.setMood?.('combo', errs.length ? `LUMIX bắt được ${errs.length} lỗi cần sửa nè!` : 'Câu viết mượt ghê! +Combo ✨', 4500);

      out.innerHTML = `
        ${errs.length ? `
          <div class="space-y-2">
            <div class="text-[11px] font-mono uppercase tracking-wider text-rose-600 font-bold">Bắt lỗi Red-Pen (${errs.length} điểm):</div>
            <div class="space-y-2">
              ${errs.map((e) => `
                <div class="p-3 rounded-xl bg-[var(--bg-subtle)] hairline-border text-xs space-y-1">
                  <div class="flex flex-wrap items-center gap-2 font-mono">
                    <span class="px-2 py-0.5 rounded bg-red-50 text-red-600 line-through">${escapeHtml(e.wrong_span || e.original || '')}</span>
                    <span class="text-theme-muted">→</span>
                    <span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">${escapeHtml(e.fix || e.fixed || '')}</span>
                    ${e.category ? `<span class="text-[10px] text-theme-muted">[${escapeHtml(e.category)}]</span>` : ''}
                  </div>
                  ${e.explanation_vi ? `<div class="text-theme-secondary leading-relaxed">${escapeHtml(e.explanation_vi)}</div>` : ''}
                </div>
              `).join('')}
            </div>
          </div>
        ` : `<div class="text-xs font-semibold text-emerald-600">✓ Ngữ pháp chuẩn xác! Dưới đây là phiên bản nâng cấp Band ${bAfter}:</div>`}

        <div class="p-4 rounded-xl bg-[var(--bg-subtle)] hairline-border flex items-start justify-between gap-3">
          <p class="text-[14px] sm:text-[15px] font-medium text-theme-primary leading-relaxed">${wrapClickableWords(upgraded)}</p>
          <button id="ai-play-upgraded-btn" title="Nghe câu nâng cấp" class="shrink-0 w-8 h-8 rounded-full bg-[var(--bg-elevated-solid)] hairline-border flex items-center justify-center text-theme-primary hover:bg-carbon hover:text-white transition-colors">
            <svg class="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24"><polygon points="6 4 20 12 6 20 6 4"/></svg>
          </button>
        </div>

        ${fbVi ? `<div class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(fbVi)}</div>` : ''}

        ${lexUp.length ? `
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-mono text-theme-muted mr-1">Nâng cấp từ vựng:</span>
            ${lexUp.slice(0, 5).map((u) => `<span class="px-2.5 py-0.5 rounded-full bg-[var(--bg-subtle)] hairline-border text-[11px] font-mono text-theme-primary">${escapeHtml((u.from || u.basic || '') + ' → ' + (u.to || u.upgraded || ''))}</span>`).join('')}
          </div>
        ` : ''}
      `;

      document.getElementById('ai-play-upgraded-btn')?.addEventListener('click', () => {
        window.OmniTTS?.playNeuralTts?.(upgraded, 'US', 0.96);
      });
    } catch (err) {
      if (mySeq !== clinicReqSeq) return;
      out.innerHTML = `<div class="text-xs text-rose-500">Lỗi phân tích Groq: ${escapeHtml(err.message)}</div>`;
      window.OmniMascot?.setMood?.('idle', '', 0);
    } finally {
      if (mySeq === clinicReqSeq && btn) { btn.disabled = false; btn.textContent = 'Chấm lỗi & Nâng cấp'; }
    }
  }

  /* ---------------- 5. 44-Phoneme IPA Video Console ---------------- */
  let allPhonemes = [];
  let activeIpaGroup = 'mono';
  let activePhoneme = null;
  let showIpaVideo = false;

  async function loadIpaConsole() {
    try {
      const res = await window.OmniAPI.get('/api/ipa/phonemes');
      allPhonemes = Array.isArray(res) ? res : (res.phonemes || res.items || []);
    } catch (_) {
      allPhonemes = [];
    }
    setIpaGroup('mono', false);
  }

  function getGroupPhonemes(group) {
    return allPhonemes.filter((p) => {
      const t = String(p.type || '').toLowerCase();
      if (group === 'mono') return t.includes('monophthong') || t === 'vowel';
      if (group === 'diph') return t.includes('diphthong');
      return t.includes('consonant') || (!t.includes('monophthong') && !t.includes('diphthong'));
    });
  }

  function setIpaGroup(group, speak = false) {
    activeIpaGroup = group;
    showIpaVideo = false;
    document.querySelectorAll('.ipag-btn').forEach((b) => {
      const active = b.dataset.ipag === group;
      b.className = active ? 'ipag-btn px-3 py-1 rounded-full text-xs font-medium bg-white text-carbon' : 'ipag-btn px-3 py-1 rounded-full text-xs font-medium text-white/60';
    });
    const list = getGroupPhonemes(group);
    if (list.length) selectIpaPhoneme(list[0], speak);
  }

  function renderIpaTiles(list) {
    const box = document.getElementById('ipa-tiles');
    if (!box) return;
    box.innerHTML = list.map((p) => {
      const examples = Array.isArray(p.example_words) ? p.example_words : JSON.parse(p.example_words_json || '[]');
      const sample = (examples[0]?.word || examples[0] || p.symbol || '').toString().replace(/^\//, '').replace(/\/$/, '');
      const isSelected = activePhoneme && activePhoneme.symbol === p.symbol;
      return `
        <button data-sym="${escapeHtml(p.symbol)}" class="ipa-console-tile p-2.5 rounded-xl border text-center transition-all ${isSelected ? 'bg-white text-carbon border-white' : 'bg-white/[0.04] text-white border-white/[0.08] hover:border-white/30'}">
          <div class="font-mono text-[15px] font-semibold">${escapeHtml(p.symbol)}</div>
          <div class="text-[10px] mt-0.5 truncate ${isSelected ? 'text-slateInk' : 'text-white/55'}">${escapeHtml(sample)}</div>
        </button>
      `;
    }).join('');
    box.querySelectorAll('.ipa-console-tile').forEach((btn) => {
      btn.addEventListener('click', () => {
        const found = list.find((x) => x.symbol === btn.dataset.sym);
        if (found) selectIpaPhoneme(found, true);
      });
    });
  }

  function selectIpaPhoneme(p, doSpeak = false) {
    activePhoneme = p;
    showIpaVideo = false;
    renderIpaTiles(getGroupPhonemes(activeIpaGroup));

    const examples = Array.isArray(p.example_words) ? p.example_words : JSON.parse(p.example_words_json || '[]');
    const sampleWord = String(examples[0]?.word || examples[0] || 'sound');
    const pairs = Array.isArray(p.minimal_pairs) ? p.minimal_pairs : JSON.parse(p.minimal_pairs_json || '[]');
    const pairWords = [];
    pairs.slice(0, 3).forEach((mp) => {
      if (typeof mp === 'string') pairWords.push(mp);
      else { if (mp.a) pairWords.push(mp.a); if (mp.b) pairWords.push(mp.b); }
    });

    const symEl = document.getElementById('ipa-active-sym');
    const wordEl = document.getElementById('ipa-active-word');
    const tipEl = document.getElementById('ipa-tip');
    const vl = document.getElementById('ipa-voiced-label');
    const pairsEl = document.getElementById('ipa-minimal-pairs');
    const ytBtn = document.getElementById('ipa-toggle-yt-btn');

    if (symEl) symEl.textContent = p.symbol || '/iː/';
    if (wordEl) wordEl.textContent = `${sampleWord} · ${p.name_vi || ''}`;
    if (tipEl) tipEl.textContent = p.tongue_lip_guide_vi || '';
    if (vl) {
      const unvoiced = /vô thanh/i.test(p.name_vi || '') || ['p', 't', 'k', 'f', 'θ', 's', 'ʃ', 'tʃ', 'h'].some((s) => (p.symbol || '').includes(s));
      vl.textContent = unvoiced ? 'Unvoiced' : 'Voiced';
      vl.className = unvoiced ? 'text-white/50' : 'text-emerald-400';
    }
    renderIpaSvgStage();
    if (ytBtn) {
      ytBtn.classList.toggle('hidden', !p.youtube_video_id);
      ytBtn.textContent = p.youtube_video_id ? '▶ Xem Video Khẩu Hình YouTube' : '';
    }
    if (pairsEl) {
      const uniq = Array.from(new Set(pairWords)).slice(0, 6);
      pairsEl.innerHTML = uniq.map((w) => `<button data-pair-word="${escapeHtml(w)}" class="ipa-pair-btn px-3 py-1 rounded-full bg-white/[0.08] hover:bg-white/[0.16] text-xs font-mono text-white">${escapeHtml(w)} ▸</button>`).join('');
      pairsEl.querySelectorAll('.ipa-pair-btn').forEach((b) => {
        b.addEventListener('click', () => window.OmniTTS?.playWordAccent?.(b.dataset.pairWord, 'UK', false));
      });
    }
    if (doSpeak) window.OmniTTS?.playWordAccent?.(sampleWord, 'UK', false);
  }

  function renderIpaSvgStage() {
    const stage = document.getElementById('ipa-svg-or-video');
    if (!stage || !activePhoneme) return;
    if (showIpaVideo && activePhoneme.youtube_video_id) {
      stage.innerHTML = `
        <div class="aspect-video w-full rounded-xl overflow-hidden bg-black">
          <iframe class="w-full h-full" src="https://www.youtube.com/embed/${encodeURIComponent(activePhoneme.youtube_video_id)}?rel=0" title="IPA Pronunciation" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
        </div>
      `;
      return;
    }
    const customSvg = activePhoneme.mouth_diagram_svg || '';
    stage.innerHTML = customSvg && customSvg.includes('<svg')
      ? `<div class="ipa-svg-wrap max-h-[120px] overflow-hidden">${customSvg}</div>`
      : `<svg viewBox="0 0 220 96" class="w-full h-auto"><path d="M 22 66 Q 82 12 184 28" fill="none" stroke="rgba(255,255,255,0.2)" stroke-width="2"/><path d="M 38 68 Q 84 24 166 64" fill="none" stroke="#38BDF8" stroke-width="3"/></svg>`;
  }

  function toggleIpaYoutubeVideo() {
    if (!activePhoneme?.youtube_video_id) return;
    showIpaVideo = !showIpaVideo;
    const ytBtn = document.getElementById('ipa-toggle-yt-btn');
    if (ytBtn) ytBtn.textContent = showIpaVideo ? '← Quay lại Sơ đồ Lưỡi SVG' : '▶ Xem Video Khẩu Hình YouTube';
    renderIpaSvgStage();
  }

  function playActiveIpa(slow = false) {
    if (!activePhoneme) return;
    const examples = Array.isArray(activePhoneme.example_words) ? activePhoneme.example_words : JSON.parse(activePhoneme.example_words_json || '[]');
    window.OmniTTS?.playWordAccent?.(String(examples[0]?.word || examples[0] || 'hello'), 'UK', slow);
  }

  /* ---------------- 6. Isolated 14-Route Sub-Switchers ---------------- */
  async function switchMediaWorkspace(kind) {
    return window.OmniRouter?.go?.(kind === 'ipa' ? 'ipa' : 'youtube');
  }

  async function switchImmersionSubtab(kind, subArg = null) {
    if (kind === 'grammar' || kind === 'tracks') return window.OmniRouter?.go?.('study-guides', kind);
    return window.OmniRouter?.go?.(subArg === 'podcasts' ? 'podcasts' : 'stories');
  }

  async function switchSocialSubtab(kind, subArg = null) {
    if (kind === 'analytics') return window.OmniRouter?.go?.('classroom', 'analytics');
    return window.OmniRouter?.go?.(subArg === 'battle' ? 'battle' : 'classroom', subArg);
  }

  /* ---------------- 7. Overview Hydration, Cert & QR ---------------- */
  const DAILY_GOALS = [
    { id: 0, text: 'Ôn 15 thẻ từ vựng học thuật C1', done: false },
    { id: 1, text: 'Luyện 5 cặp âm IPA + Video khẩu hình', done: false },
    { id: 2, text: 'Kiểm tra lỗi với Groq Red-Pen Clinic', done: false },
    { id: 3, text: 'Hoàn thành 1 bài thi IELTS / TOEIC 3 Cấp', done: false },
  ];

  function getChecklistStorageKey() {
    return window.OmniVault?.scopedKey?.('omni_daily_goals_done') || 'omni_daily_goals_done';
  }

  function loadSavedChecklist() {
    try {
      const saved = JSON.parse(localStorage.getItem(getChecklistStorageKey()) || '[]');
      const arr = Array.isArray(saved) ? saved : [];
      DAILY_GOALS.forEach((g) => { g.done = arr.includes(g.id); });
    } catch (_) {
      DAILY_GOALS.forEach((g) => { g.done = false; });
    }
  }

  function renderChecklist() {
    loadSavedChecklist();
    const box = document.getElementById('daily-checklist');
    if (!box) return;
    const doneCount = DAILY_GOALS.filter((x) => x.done).length;
    const pct = Math.round((doneCount / DAILY_GOALS.length) * 100);
    const pctEl = document.getElementById('checklist-pct');
    const barEl = document.getElementById('checklist-bar');
    if (pctEl) pctEl.textContent = `${pct}%`;
    if (barEl) barEl.style.width = `${pct}%`;

    box.innerHTML = DAILY_GOALS.map((item) => `
      <button data-goal-id="${item.id}" class="daily-goal-btn w-full text-left px-3.5 py-2.5 rounded-xl border transition-colors flex items-center gap-3 ${item.done ? 'bg-[var(--bg-subtle)] border-[var(--border-glass)]' : 'bg-[var(--bg-elevated-solid)] border-[var(--border-glass)] hover:border-carbon'}">
        <span class="w-[18px] h-[18px] rounded-[5px] flex items-center justify-center text-[11px] font-bold shrink-0 ${item.done ? 'bg-carbon text-white' : 'border border-black/25'}">${item.done ? '✓' : ''}</span>
        <span class="text-[13px] ${item.done ? 'line-through text-theme-muted' : 'text-theme-primary font-medium'}">${escapeHtml(item.text)}</span>
      </button>
    `).join('');
    box.querySelectorAll('.daily-goal-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = DAILY_GOALS.find((x) => x.id === Number(btn.dataset.goalId));
        if (!item) return;
        item.done = !item.done;
        localStorage.setItem(getChecklistStorageKey(), JSON.stringify(DAILY_GOALS.filter((x) => x.done).map((x) => x.id)));
        window.OmniSFX?.play(item.done ? 'success' : 'click');
        renderChecklist();
        if (item.done) window.OmniAPI.post('/api/study/log', { skill: 'daily_goal', minutes_spent: 5, xp_earned: 15 }).catch(() => {});
      });
    });
  }

  function renderRealHeatmap(heatmapArr = []) {
    const grid = document.getElementById('heatmap-grid');
    if (!grid) return;
    const tones = ['bg-[#F1F3F5]', 'bg-blue-200', 'bg-blue-400', 'bg-blue-600'];
    const map = {};
    if (Array.isArray(heatmapArr)) heatmapArr.forEach((d) => { if (d.date) map[d.date] = Number(d.minutes || 0); });
    const cells = [];
    const today = new Date();
    for (let i = 89; i >= 0; i--) {
      const dt = new Date(today);
      dt.setDate(today.getDate() - i);
      const iso = dt.toISOString().slice(0, 10);
      const mins = map[iso] || 0;
      const lvl = mins >= 35 ? 3 : mins >= 15 ? 2 : mins > 0 ? 1 : 0;
      cells.push(`<div title="${iso} · ${mins} phút học" class="w-3.5 h-3.5 rounded-[3px] ${tones[lvl]} hover:scale-125 transition-transform cursor-pointer"></div>`);
    }
    grid.innerHTML = cells.join('');
  }

  function renderAiDiagnosticsPanel(diag) {
    const host = document.getElementById('ai-diagnostics-panel');
    if (!host) return;
    const attempts = Number(diag?.exam_attempts_analyzed || 0);
    const srsDue = Number(diag?.srs_due || 0);
    const skillSummary = diag?.skill_summary || {};
    const weakTopics = Array.isArray(diag?.weak_topics) ? diag.weak_topics : [];
    const recs = Array.isArray(diag?.recommendations) ? diag.recommendations : [];
    const skillEntries = Object.entries(skillSummary);

    host.innerHTML = `
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 mb-4">
        <div>
          <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-indigo-500/12 text-indigo-600 border border-indigo-500/25 mb-1">
            <span>⚡ AI Weak-Skill Diagnostics</span>
          </div>
          <h3 class="text-[17px] sm:text-lg font-bold text-theme-primary">Chẩn đoán điểm yếu &amp; Lộ trình hành động tiếp theo</h3>
          <p class="text-xs text-theme-muted">Tổng hợp từ ${attempts} bài thi gần nhất • ${srsDue} thẻ SRS đến hạn ôn tập</p>
        </div>
        <button id="ai-diag-refresh-btn" type="button" class="self-start lg:self-auto px-3.5 py-1.5 rounded-full bg-[var(--bg-subtle)] hairline-border text-xs font-semibold text-theme-primary hover:border-indigo-500 transition">
          ↻ Làm mới chẩn đoán
        </button>
      </div>
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-5 p-4 rounded-2xl surface-subtle space-y-3">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Độ chính xác theo kỹ năng</div>
          ${skillEntries.length ? skillEntries.slice(0, 4).map(([sk, info]) => `
            <div>
              <div class="flex justify-between text-xs mb-1">
                <span class="font-semibold text-theme-primary capitalize">${escapeHtml(sk)} (${info.attempts || 0} lượt)</span>
                <span class="font-mono font-bold ${Number(info.avg_accuracy_pct) >= 75 ? 'text-emerald-600' : 'text-amber-600'}">${Number(info.avg_accuracy_pct || 0).toFixed(1)}%</span>
              </div>
              <div class="h-1.5 rounded-full bg-[var(--bg-canvas)] overflow-hidden">
                <div class="h-full rounded-full ${Number(info.avg_accuracy_pct) >= 75 ? 'bg-emerald-500' : 'bg-amber-500'}" style="width:${Math.max(8, Math.min(100, Number(info.avg_accuracy_pct || 0)))}%"></div>
              </div>
            </div>
          `).join('') : '<div class="text-xs text-theme-muted">Chưa có bài thi đã nộp. Hoàn thành 1 đề để dựng biểu đồ kỹ năng thật.</div>'}
          ${weakTopics.length ? `
            <div class="pt-2 border-t border-[var(--border-glass)]">
              <div class="text-[11px] font-bold text-rose-600 mb-1">Chủ điểm cần củng cố:</div>
              <div class="flex flex-wrap gap-1.5">
                ${weakTopics.slice(0, 4).map((wt) => `<span class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-rose-500/10 text-rose-600 border border-rose-500/20">${escapeHtml(wt.label_vi || wt.tag)} (${wt.miss_count}/${wt.total_attempts})</span>`).join('')}
              </div>
            </div>
          ` : ''}
        </div>
        <div class="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3">
          ${recs.map((r) => `
            <button type="button" onclick="window.OmniRouter?.go('${escapeHtml(r.action || 'exams')}')" class="ai-diag-action text-left p-4 rounded-2xl surface-subtle hairline-border flex flex-col justify-between gap-2">
              <div class="space-y-1">
                <span class="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${r.priority === 'high' ? 'bg-rose-500/12 text-rose-600' : r.priority === 'medium' ? 'bg-amber-500/12 text-amber-600' : 'bg-indigo-500/12 text-indigo-600'}">${escapeHtml(r.priority || 'tip')}</span>
                <div class="text-sm font-bold text-theme-primary leading-snug">${escapeHtml(r.title_vi || '')}</div>
                <div class="text-xs text-theme-muted leading-relaxed">${escapeHtml(r.reason_vi || '')}</div>
              </div>
              <div class="text-xs font-bold text-indigo-600">Mở mô-đun luyện ngay →</div>
            </button>
          `).join('')}
        </div>
      </div>
    `;
    document.getElementById('ai-diag-refresh-btn')?.addEventListener('click', () => hydrateHubDashboard());
  }

  async function hydrateHubDashboard() {
    renderChecklist();
    renderCefrRoadmapHub();
    try {
      const [dash, diag] = await Promise.all([
        window.OmniAPI.get('/api/analytics/dashboard'),
        window.OmniAPI.get('/api/ai/diagnostics').catch(() => null),
      ]);
      window.OmniState.dashboardData = dash;
      if (diag) renderAiDiagnosticsPanel(diag);
      const p = dash.profile || {};
      const radar = dash.skill_radar || {};
      const setSkill = (k, barId, val) => {
        const el = document.getElementById(k);
        const bar = document.getElementById(barId);
        if (el) el.textContent = Number(val).toFixed(1);
        if (bar) bar.style.width = `${Math.min(100, Math.max(15, (Number(val) / 9) * 100))}%`;
      };
      setSkill('hub-skill-l', 'hub-bar-l', radar.listening ?? 6.5);
      setSkill('hub-skill-r', 'hub-bar-r', radar.reading ?? 6.5);
      setSkill('hub-skill-w', 'hub-bar-w', radar.writing ?? 6.5);
      setSkill('hub-skill-s', 'hub-bar-s', radar.speaking ?? 6.5);
      const stEl = document.getElementById('hub-streak-label');
      if (stEl) stEl.textContent = `${p.streak_days || 1} ngày · Lv.${p.level || 1} (${p.xp || 0} XP)`;
      renderRealHeatmap(dash.heatmap || []);
    } catch (_) {
      renderRealHeatmap([]);
    }
  }

  async function hydrateHeroProof() {
    try {
      const proof = await window.OmniAPI.get('/api/db/proof');
      const c = proof.counts || {};
      const badge = document.getElementById('hero-live-badge');
      if (badge) {
        const vocabCnt = Number(c.vocab || 261470).toLocaleString('vi-VN');
        const guideCnt = Number(c.study_guides || 60);
        const examCnt = Number(c.total_exam_questions || 10000);
        const guideTxt = guideCnt >= 60 ? `${guideCnt}+` : '60+';
        const examTxt = examCnt >= 10000 ? `${examCnt.toLocaleString('vi-VN')}+` : '10,000+';
        badge.textContent = `${vocabCnt} từ vựng • ${guideTxt} cẩm nang A1–C2 • ${examTxt} câu thi →`;
      }
    } catch (_) {}
  }

  function downloadCertificate() {
    const p = window.OmniState.profile || {};
    const name = window.OmniVault?.getAuthUser?.()?.display_name || p.display_name || 'Học viên Zopalish';
    const canvas = document.createElement('canvas');
    canvas.width = 1200;
    canvas.height = 760;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, 1200, 760);
    ctx.strokeStyle = '#0F1115';
    ctx.lineWidth = 6;
    ctx.strokeRect(36, 36, 1128, 688);
    ctx.fillStyle = '#0F1115';
    ctx.font = 'bold 24px monospace';
    ctx.fillText('ZOPALISH · CERTIFICATE OF MASTERY', 90, 125);
    ctx.fillStyle = '#5F6368';
    ctx.font = '24px sans-serif';
    ctx.fillText('Chứng nhận tích lũy năng lực Anh ngữ cho:', 90, 220);
    ctx.fillStyle = '#0F1115';
    ctx.font = 'bold 58px Georgia, serif';
    ctx.fillText(name, 90, 315);
    ctx.fillStyle = '#2563EB';
    ctx.font = 'bold 28px monospace';
    ctx.fillText(`CEFR: ${p.cefr_level || 'B1'} • LEVEL ${p.level || 1} • ${p.xp || 0} XP`, 90, 405);
    const a = document.createElement('a');
    a.href = canvas.toDataURL('image/png');
    a.download = `Zopalish_Certificate_${Date.now()}.png`;
    a.click();
    window.OmniSFX?.play('levelup');
    confetti();
  }

  function openQrInviteModal() {
    const modal = document.getElementById('qr-modal');
    const box = document.getElementById('qr-modal-box');
    if (!modal || !box) return;
    const shareUrl = 'https://zopalish.id.vn';
    const qrImg = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(shareUrl)}`;
    box.innerHTML = `
      <div class="space-y-4 text-center">
        <div class="flex items-center justify-between">
          <h3 class="text-base font-bold text-theme-primary">Quét QR học trên Điện thoại</h3>
          <button id="qr-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-4 h-4"></i></button>
        </div>
        <div class="p-4 rounded-2xl bg-white inline-block border border-[var(--border-glass)]"><img src="${qrImg}" alt="QR" class="w-48 h-48 mx-auto rounded-lg" /></div>
        <div class="text-xs font-mono text-theme-muted break-all px-2">${escapeHtml(shareUrl)}</div>
        <button id="qr-copy-btn" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-medium">Copy link</button>
      </div>
    `;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    document.getElementById('qr-close-btn')?.addEventListener('click', () => { modal.classList.add('hidden'); modal.classList.remove('flex'); });
    document.getElementById('qr-copy-btn')?.addEventListener('click', async () => { try { await navigator.clipboard.writeText(shareUrl); toast('Đã sao chép!', 'success'); } catch (_) {} });
    renderLucide();
  }

  const CEFR_ROADMAP_DATA = {
    A1: {
      pill: 'A1 Mất gốc',
      title: 'Nền Tảng Vỡ Lòng & Phản Xạ Sinh Tồn (A1)',
      accent: 'from-emerald-500/15 to-teal-500/10 border-emerald-500/30 text-emerald-700',
      targets: {
        ielts: 'IELTS 3.0 – 3.5',
        toeic: 'TOEIC 120 – 250',
        aptis: 'Aptis A1',
        k12: 'Mầm non – Lớp 1–4',
      },
      summary: 'Xây lại toàn bộ 44 âm IPA, 600–800 từ cốt lõi Oxford 3000 và 6 thì căn bản để nghe – đọc câu ngắn không bị khớp.',
      dailyMethod: [
        { slot: '15p IPA & Phát âm', desc: 'Luyện 2 âm/ngày ở Phòng 44 Âm IPA, bấm nghe Minimal Pairs tốc độ 0.6x.' },
        { slot: '15p Từ vựng SRS', desc: 'Nạp 15 từ/ngày từ bộ Oxford 3000 (lọc A1), nghe giọng UK/US & ôn thẻ SM-2.' },
        { slot: '15p Video Ngắn', desc: 'Xem 1 video #daily/#ipa tốc độ chậm, làm Fill-in-the-Blank để quen mặt chữ.' },
        { slot: '15p Ngữ pháp Cốt lõi', desc: 'Đọc 1 chuyên đề A1 (Thì hiện tại, Số ít/nhiều, Giới từ) & làm 30 câu luyện.' },
      ],
    },
    A2: {
      pill: 'A2 Sơ cấp',
      title: 'Giao Tiếp Cơ Bản & Xây Khung Câu Chuẩn (A2)',
      accent: 'from-teal-500/15 to-cyan-500/10 border-teal-500/30 text-teal-700',
      targets: {
        ielts: 'IELTS 3.5 – 4.0',
        toeic: 'TOEIC 255 – 400',
        aptis: 'Aptis A2',
        k12: 'Lớp 5 – Lớp 7',
      },
      summary: 'Mở rộng lên 1,500 từ thông dụng, nối câu mượt với liên từ đơn giản và bắt đầu nghe chính tả đoạn hội thoại đời sống.',
      dailyMethod: [
        { slot: '20p Chính tả YouTube', desc: 'Chép chính tả (LCS) 5–8 câu video A2 mỗi ngày, chú ý nối âm & đuôi -s/-ed.' },
        { slot: '15p Truyện & Nhạc', desc: 'Đọc 1 chương truyện Gutenberg A2 hoặc nghe 1 bài hát Acoustic song ngữ.' },
        { slot: '15p Cẩm nang A2', desc: 'Nắm chắc Quá khứ đơn, Tương lai, So sánh & Câu điều kiện loại 1 + làm quiz.' },
        { slot: '15p SRS & Luyện đề', desc: 'Ôn thẻ SRS đến hạn + làm 1 Part nhỏ TOEIC Part 1–2 hoặc đề HK1/HK2.' },
      ],
    },
    B1: {
      pill: 'B1 Trung cấp',
      title: 'Độc Lập Ngôn Ngữ & Bứt Phá Kỳ Thi (B1)',
      accent: 'from-sky-500/15 to-blue-500/10 border-sky-500/30 text-sky-700',
      targets: {
        ielts: 'IELTS 4.5 – 5.5',
        toeic: 'TOEIC 450 – 650',
        aptis: 'Aptis B1',
        k12: 'Lớp 8 – Lớp 10 / Vào 10',
      },
      summary: 'Làm chủ 3,000+ từ Oxford, Mệnh đề quan hệ, Câu bị động & xử lý trôi chảy các bẫy Reading/Listening phổ biến.',
      dailyMethod: [
        { slot: '20p Shadowing & Podcast', desc: 'Nghe 1 tập BBC 6 Minute / VOA (lọc B1) & nhại theo từng câu (Shadowing).' },
        { slot: '20p Đọc hiểu & Paraphrase', desc: 'Luyện 1 Passage Reading/TOEIC Part 5–6, lưu mọi từ đồng nghĩa vào SRS.' },
        { slot: '15p Cẩm nang Giải bẫy', desc: 'Học 1 chuyên đề trong Tài liệu B1 (T/F/NG, Bẫy thì, Word Forms) + 30 câu drill.' },
        { slot: '15p AI Red-Pen Clinic', desc: 'Viết 3–5 câu đoạn văn ngắn để Groq AI bắt lỗi ngữ pháp & nâng cấp từ vựng.' },
      ],
    },
    B2: {
      pill: 'B2 Trung cao',
      title: 'Tự Tin Học Thuật & Chinh Phục Band 6.5+ (B2)',
      accent: 'from-indigo-500/15 to-violet-500/10 border-indigo-500/30 text-indigo-700',
      targets: {
        ielts: 'IELTS 6.0 – 6.5',
        toeic: 'TOEIC 700 – 850',
        aptis: 'Aptis B2',
        k12: 'Lớp 11 – 12 / THPTQG 8.5+',
      },
      summary: 'Thành thạo Oxford 5000, Câu phức nhiều tầng, Đảo ngữ căn bản và tốc độ đọc – nghe học thuật ổn định.',
      dailyMethod: [
        { slot: '25p Luyện đề CBT', desc: 'Làm 1–2 Part IELTS Reading/Listening hoặc TOEIC Part 7 có bấm giờ chuẩn.' },
        { slot: '20p YouTube TED/BBC', desc: 'Chép chính tả video B2 (#ted/#ielts) không nhìn phụ đề, đối chiếu LCS từng từ.' },
        { slot: '15p Cẩm nang & Đảo ngữ', desc: 'Ôn câu trúc B2 (Đảo ngữ, Giả định, Rút gọn mệnh đề) + luyện 30 câu chuyên sâu.' },
        { slot: '15p Nâng cấp Band 7.5+', desc: 'Đưa bài viết vào AI Sửa Câu, thay thế từ vựng phổ thông bằng collocation học thuật.' },
      ],
    },
    C1: {
      pill: 'C1 Cao cấp',
      title: 'Tư Duy Phản Biện & Đỉnh Cao IELTS 7.5+ (C1)',
      accent: 'from-violet-500/15 to-fuchsia-500/10 border-violet-500/30 text-violet-700',
      targets: {
        ielts: 'IELTS 7.0 – 8.0',
        toeic: 'TOEIC 860 – 950',
        aptis: 'Aptis C1',
        k12: 'Chuyên Anh / HSG Quốc gia',
      },
      summary: 'Sử dụng nhuần nhuyễn Collocations, Hedging, Nominalization và nghe hiểu các bài giảng học thuật tốc độ bản xứ.',
      dailyMethod: [
        { slot: '30p Full Passage & Inference', desc: 'Giải quyết Matching Headings & Yes/No/Not Given tốc độ cao dưới 18 phút/passage.' },
        { slot: '20p Podcast Chuyên sâu', desc: 'Nghe podcast C1 & video khoa học (#science/#tech), chú ý sắc thái giọng điệu.' },
        { slot: '20p AI Writing Clinic', desc: 'Viết bài Task 2 hoàn chỉnh và tối ưu Lexical Resource + Coherence với Red-Pen AI.' },
        { slot: '15p Oxford 5000 & C1 Drills', desc: 'Nạp từ vựng C1/IELTS nâng cao vào SRS & giải bộ 30 câu Cẩm nang C1.' },
      ],
    },
    C2: {
      pill: 'C2 Thành thạo',
      title: 'Làm Chủ Như Bản Xứ & Band 8.5–9.0 (C2)',
      accent: 'from-amber-500/15 to-rose-500/10 border-amber-500/30 text-amber-700',
      targets: {
        ielts: 'IELTS 8.5 – 9.0',
        toeic: 'TOEIC 955 – 990',
        aptis: 'Aptis C2',
        k12: 'Đội tuyển Quốc tế / Học thuật',
      },
      summary: 'Tinh chỉnh sắc thái tu từ, thành ngữ tinh tế, văn phong cổ điển Gutenberg & phản xạ tranh biện tốc độ cao.',
      dailyMethod: [
        { slot: '30p Văn học & Nguyên bản', desc: 'Đọc truyện kinh điển C2 (Gutenberg) kết hợp tra cứu ngữ cảnh từ hiếm & ẩn dụ.' },
        { slot: '25p Shadowing Tốc độ cao', desc: 'Shadowing bài diễn thuyết C2 giữ nhịp nhấn, ngữ điệu & nối âm tự nhiên.' },
        { slot: '25p Thi Full Mock Chuẩn Giờ', desc: 'Thi Full 4 kỹ năng IELTS/TOEIC ghép nhiều Part, rà lại mọi câu sai ở Weak Topic.' },
        { slot: '15p Tinh chỉnh Phong cách', desc: 'Dùng AI Upgrade chế độ Academic/Native để trau chuốt câu văn đạt độ chính xác tuyệt đối.' },
      ],
    },
  };

  let roadmapSelectedLevel = window.OmniState?.globalCefr || 'B1';

  function renderCefrRoadmapHub() {
    const hub = document.getElementById('cefr-roadmap-hub');
    if (!hub) return;

    const levels = Object.keys(CEFR_ROADMAP_DATA);
    if (!CEFR_ROADMAP_DATA[roadmapSelectedLevel]) roadmapSelectedLevel = 'B1';
    const d = CEFR_ROADMAP_DATA[roadmapSelectedLevel];
    const activeGlobal = window.OmniState?.globalCefr || '';
    const isGlobalApplied = activeGlobal === roadmapSelectedLevel;
    const existingPills = hub.querySelector('#cefr-roadmap-pills');

    hub.innerHTML = `
      <section class="rounded-[26px] p-5 sm:p-7 backdrop-blur-2xl bg-[var(--bg-elevated-solid)]/80 hairline-border apple-shadow space-y-5">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div class="space-y-1">
            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full surface-subtle text-[11px] font-mono uppercase tracking-wider text-theme-muted">
              <span class="w-2 h-2 rounded-full bg-indigo-500"></span>
              <span>Lộ Trình &amp; Cẩm Nang Toàn Diện A1 → C2</span>
              ${activeGlobal ? `<span class="px-2 py-0.5 rounded-full bg-indigo-600 text-white font-bold">Đang lọc: ${escapeHtml(activeGlobal)}</span>` : ''}
            </div>
            <h2 class="text-xl sm:text-2xl font-bold tracking-tight text-theme-primary">Chọn Trình Độ Để Xem Lộ Trình &amp; Đồng Bộ Toàn Hệ Thống</h2>
          </div>

          <div class="liquid-pill-group cefr-pill-row gap-1" id="cefr-roadmap-pills">
            ${levels.map((lvl) => {
              const item = CEFR_ROADMAP_DATA[lvl];
              const act = roadmapSelectedLevel === lvl;
              return `<button type="button" data-roadmap-lvl="${lvl}" class="roadmap-pill-btn liquid-pill-btn px-3 py-1.5 rounded-full text-xs font-semibold ${act ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">${escapeHtml(item.pill)}</button>`;
            }).join('')}
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
          <!-- Left: Targets + Summary + CTAs -->
          <div class="lg:col-span-5 p-5 rounded-2xl bg-gradient-to-br ${d.accent} border space-y-4 flex flex-col justify-between">
            <div class="space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="px-2.5 py-1 rounded-full bg-carbon text-white font-mono text-xs font-bold">CEFR ${roadmapSelectedLevel}</span>
                <span class="text-[11px] font-mono opacity-80">Mục tiêu đầu ra chuẩn</span>
              </div>
              <h3 class="text-lg font-bold text-theme-primary leading-snug">${escapeHtml(d.title)}</h3>
              <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed">${escapeHtml(d.summary)}</p>

              <div class="grid grid-cols-2 gap-2 pt-1">
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)]/85 border border-[var(--border-glass)]">
                  <div class="text-[10px] font-mono uppercase text-theme-muted">IELTS</div>
                  <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(d.targets.ielts)}</div>
                </div>
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)]/85 border border-[var(--border-glass)]">
                  <div class="text-[10px] font-mono uppercase text-theme-muted">TOEIC</div>
                  <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(d.targets.toeic)}</div>
                </div>
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)]/85 border border-[var(--border-glass)]">
                  <div class="text-[10px] font-mono uppercase text-theme-muted">Aptis ESOL</div>
                  <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(d.targets.aptis)}</div>
                </div>
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)]/85 border border-[var(--border-glass)]">
                  <div class="text-[10px] font-mono uppercase text-theme-muted">Phổ thông K-12</div>
                  <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(d.targets.k12)}</div>
                </div>
              </div>
            </div>

            <div class="space-y-2.5 pt-2">
              <div class="flex flex-wrap items-center gap-2">
                <button type="button" id="roadmap-apply-cefr-btn" data-lvl="${roadmapSelectedLevel}" class="flex-1 px-4 py-2.5 rounded-full bg-carbon text-white text-xs sm:text-sm font-semibold hover:opacity-90 transition shadow-md whitespace-nowrap">
                  ${isGlobalApplied ? `✓ Đang học theo trình độ ${roadmapSelectedLevel}` : `Bắt đầu học theo trình độ ${roadmapSelectedLevel} →`}
                </button>
                ${activeGlobal ? `<button type="button" id="roadmap-reset-cefr-btn" class="px-3.5 py-2.5 rounded-full bg-[var(--bg-elevated-solid)] hairline-border text-xs font-semibold text-theme-primary hover:border-carbon">Hiện tất cả</button>` : ''}
              </div>
              <div class="grid grid-cols-3 gap-2">
                <button type="button" class="roadmap-qlink px-3 py-2 rounded-xl bg-[var(--bg-elevated-solid)]/90 hairline-border hover:border-indigo-500 text-xs font-semibold text-theme-primary text-center transition" data-go="study-guides">📚 Tài liệu</button>
                <button type="button" class="roadmap-qlink px-3 py-2 rounded-xl bg-[var(--bg-elevated-solid)]/90 hairline-border hover:border-indigo-500 text-xs font-semibold text-theme-primary text-center transition" data-go="youtube">🎬 Video</button>
                <button type="button" class="roadmap-qlink px-3 py-2 rounded-xl bg-[var(--bg-elevated-solid)]/90 hairline-border hover:border-indigo-500 text-xs font-semibold text-theme-primary text-center transition" data-go="exams">🏆 Phòng thi</button>
              </div>
            </div>
          </div>

          <!-- Right: Concrete Daily Study Method -->
          <div class="lg:col-span-7 p-5 rounded-2xl surface-subtle border border-[var(--border-glass)] flex flex-col justify-between gap-4">
            <div class="flex items-center justify-between gap-2">
              <div>
                <div class="text-[11px] font-mono uppercase tracking-wider text-indigo-600 font-bold">Phương pháp học cụ thể hàng ngày</div>
                <h4 class="text-base font-bold text-theme-primary mt-0.5">Kế hoạch 60–90 phút/ngày cho mức ${roadmapSelectedLevel}</h4>
              </div>
              <span class="px-2.5 py-1 rounded-full bg-indigo-500/12 text-indigo-700 font-mono text-[11px] font-bold">4 Bước Chuẩn</span>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              ${d.dailyMethod.map((step, i) => `
                <div class="p-3.5 rounded-2xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] space-y-1.5">
                  <div class="flex items-center gap-2">
                    <span class="w-6 h-6 rounded-full bg-carbon text-white font-mono text-[11px] font-bold flex items-center justify-center shrink-0">${i + 1}</span>
                    <span class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(step.slot)}</span>
                  </div>
                  <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(step.desc)}</p>
                </div>
              `).join('')}
            </div>

            <div class="pt-2 border-t border-[var(--border-glass)] flex flex-wrap items-center justify-between gap-2 text-xs text-theme-muted">
              <span>Mẹo: Bấm nút <strong class="text-theme-primary">"Bắt đầu học theo trình độ ${roadmapSelectedLevel}"</strong> để toàn bộ module tự động lọc đúng mức ${roadmapSelectedLevel}, hoặc làm bài test đủ 4 kỹ năng.</span>
              <button id="roadmap-4skill-test-btn" type="button" class="px-3.5 py-1.5 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold shadow-sm transition whitespace-nowrap">🎯 Test Trình Độ 4 Kỹ Năng (40p) →</button>
            </div>
          </div>
        </div>
      </section>
    `;

    if (existingPills) {
      const scrollLeft = existingPills.scrollLeft;
      hub.querySelector('#cefr-roadmap-pills').replaceWith(existingPills);
      existingPills.scrollLeft = scrollLeft;
    }
    window.OmniUI.mountLiquidPills?.(hub);
    setTimeout(() => window.OmniUI.mountLiquidPills?.(hub), 70);

    hub.querySelectorAll('.roadmap-pill-btn').forEach((btn) => {
      const selected = btn.dataset.roadmapLvl === roadmapSelectedLevel;
      btn.classList.toggle('is-active', selected);
      btn.classList.toggle('text-theme-muted', !selected);
      btn.setAttribute('aria-pressed', String(selected));
      btn.onclick = () => {
        window.OmniSFX?.play?.('click');
        roadmapSelectedLevel = btn.dataset.roadmapLvl || 'B1';
        renderCefrRoadmapHub();
      };
    });

    document.getElementById('roadmap-apply-cefr-btn')?.addEventListener('click', () => {
      window.OmniSFX?.play?.('success');
      window.OmniUI.setGlobalCefr?.(roadmapSelectedLevel);
      renderCefrRoadmapHub();
    });

    document.getElementById('roadmap-reset-cefr-btn')?.addEventListener('click', () => {
      window.OmniSFX?.play?.('click');
      window.OmniUI.setGlobalCefr?.('');
      renderCefrRoadmapHub();
    });

    document.getElementById('roadmap-4skill-test-btn')?.addEventListener('click', () => {
      window.OmniSFX?.play?.('click');
      window.OmniExams?.openPlacement4SkillExam?.();
    });

    hub.querySelectorAll('.roadmap-qlink').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play?.('click');
        const target = btn.dataset.go;
        if (target && window.OmniRouter?.go) {
          window.OmniRouter.go(target);
        } else if (target && window.OmniApp?.navigateTo) {
          window.OmniApp.navigateTo(target);
        }
      });
    });
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    const next = e?.detail?.cefr || '';
    roadmapSelectedLevel = (next && CEFR_ROADMAP_DATA[next]) ? next : 'B1';
    renderCefrRoadmapHub();
  });

  function initEditorialHome() {
    if (initialized) return;
    initialized = true;
    initHeroParticles();
    initSpectralRibbon();
    initAntigravityRibbon();
    loadSavedChecklist();
    renderChecklist();
    renderCefrRoadmapHub();
    hydrateHeroProof();
    hydrateHubDashboard();
    loadIpaConsole();
    runUpgradeAnalysis();
  }

  window.OmniEditorial = {
    initEditorialHome,
    hydrateHubDashboard,
    loadSavedChecklist,
    renderChecklist,
    renderCefrRoadmapHub,
    setCinemaAccent,
    toggleCinemaSpeech,
    loadUpgradePreset,
    setUpgradeStyle,
    runUpgradeAnalysis,
    loadIpaConsole,
    setIpaGroup,
    toggleIpaYoutubeVideo,
    playActiveIpa,
    switchMediaWorkspace,
    switchImmersionSubtab,
    switchSocialSubtab,
    downloadCertificate,
    openQrInviteModal,
  };
})();
