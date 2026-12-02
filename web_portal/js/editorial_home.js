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

  function setCinemaAccent(acc) {
    cinemaAccent = acc === 'US' ? 'US' : 'UK';
    const uk = document.getElementById('cin-uk');
    const us = document.getElementById('cin-us');
    if (uk) uk.className = cinemaAccent === 'UK' ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all' : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
    if (us) us.className = cinemaAccent === 'US' ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all' : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
  }

  function resetCinemaBtn() {
    isCinemaSpeaking = false;
    if (cinemaSource) {
      try { cinemaSource.stop(); } catch (_) {}
      cinemaSource = null;
    }
    const icon = document.getElementById('cinema-play-icon');
    const text = document.getElementById('cinema-play-text');
    const dot = document.getElementById('cinema-dot');
    if (icon) icon.textContent = '▶';
    if (text) text.textContent = 'Nghe mẫu bản xứ Neural Voice (Band 9.0)';
    if (dot) dot.className = 'w-2 h-2 rounded-full bg-blue-500';
  }

  async function toggleCinemaSpeech() {
    if (isCinemaSpeaking) {
      window.OmniTTS?.stop?.();
      resetCinemaBtn();
      return;
    }
    isCinemaSpeaking = true;
    const icon = document.getElementById('cinema-play-icon');
    const text = document.getElementById('cinema-play-text');
    const dot = document.getElementById('cinema-dot');
    if (icon) icon.textContent = '■';
    if (text) text.textContent = `Đang phát giọng ${cinemaAccent}...`;
    if (dot) dot.className = 'w-2 h-2 rounded-full bg-emerald-400 animate-pulse';

    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        if (!cinemaAudioCtx) cinemaAudioCtx = new AC();
        if (cinemaAudioCtx.state === 'suspended') await cinemaAudioCtx.resume();
        if (!cinemaAnalyser) {
          cinemaAnalyser = cinemaAudioCtx.createAnalyser();
          cinemaAnalyser.fftSize = 128;
          cinemaFreqData = new Uint8Array(cinemaAnalyser.frequencyBinCount);
        }
        const url = `/api/audio/tts?text=${encodeURIComponent(CINEMA_SENTENCE)}&accent=${encodeURIComponent(cinemaAccent)}&rate=%2B8%25`;
        const resp = await fetch(url);
        if (!resp.ok) throw new Error('TTS HTTP ' + resp.status);
        const buf = await resp.arrayBuffer();
        if (!isCinemaSpeaking) return;
        const decoded = await cinemaAudioCtx.decodeAudioData(buf);
        const src = cinemaAudioCtx.createBufferSource();
        src.buffer = decoded;
        src.connect(cinemaAnalyser);
        cinemaAnalyser.connect(cinemaAudioCtx.destination);
        cinemaSource = src;
        src.onended = () => {
          if (cinemaSource === src) resetCinemaBtn();
        };
        src.start(0);
        return;
      }
    } catch (_) {}

    if (window.OmniTTS?.playNeuralTts) window.OmniTTS.playNeuralTts(CINEMA_SENTENCE, cinemaAccent, 1.0, resetCinemaBtn);
    else resetCinemaBtn();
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

  async function runUpgradeAnalysis() {
    const inp = document.getElementById('upgrade-input');
    const out = document.getElementById('upgrade-output');
    const badge = document.getElementById('upgrade-band-badge');
    const btn = document.getElementById('upgrade-submit-btn');
    const raw = (inp?.value || '').trim();
    if (!raw || !out) return;

    if (btn) { btn.disabled = true; btn.textContent = 'Đang chấm Groq...'; }
    window.OmniMascot?.setMood?.('thinking', '', 0);

    try {
      const res = await window.OmniAPI.post('/api/ai/check-errors', {
        text: raw,
        target_style: currentUpgradeStyle,
        prompt: 'General English & IELTS Error Clinic',
      });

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
      out.innerHTML = `<div class="text-xs text-rose-500">Lỗi phân tích Groq: ${escapeHtml(err.message)}</div>`;
      window.OmniMascot?.setMood?.('idle', '', 0);
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Chấm lỗi & Nâng cấp'; }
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
    { id: 0, text: 'Ôn 15 thẻ từ vựng học thuật C1', done: true },
    { id: 1, text: 'Luyện 5 cặp âm IPA + Video khẩu hình', done: false },
    { id: 2, text: 'Kiểm tra lỗi với Groq Red-Pen Clinic', done: false },
    { id: 3, text: 'Hoàn thành 1 bài thi IELTS / TOEIC 3 Cấp', done: false },
  ];

  function loadSavedChecklist() {
    try {
      const saved = JSON.parse(localStorage.getItem('omni_daily_goals_done') || '[]');
      if (Array.isArray(saved) && saved.length) DAILY_GOALS.forEach((g) => { g.done = saved.includes(g.id); });
    } catch (_) {}
  }

  function renderChecklist() {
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
        localStorage.setItem('omni_daily_goals_done', JSON.stringify(DAILY_GOALS.filter((x) => x.done).map((x) => x.id)));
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

  async function hydrateHubDashboard() {
    try {
      const dash = await window.OmniAPI.get('/api/analytics/dashboard');
      window.OmniState.dashboardData = dash;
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
        badge.textContent = `${Number(c.vocab || 261470).toLocaleString('vi-VN')} từ vựng • ${Number(c.storybooks || 56)} truyện Gutenberg • ${Number(c.total_exam_questions || 3972).toLocaleString('vi-VN')} câu thi →`;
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
    const shareUrl = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1' ? window.location.origin : 'https://zopalish.id.vn';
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

  function initEditorialHome() {
    if (initialized) return;
    initialized = true;
    initHeroParticles();
    initSpectralRibbon();
    initAntigravityRibbon();
    loadSavedChecklist();
    renderChecklist();
    hydrateHeroProof();
    hydrateHubDashboard();
    loadIpaConsole();
    runUpgradeAnalysis();
  }

  window.OmniEditorial = {
    initEditorialHome,
    hydrateHubDashboard,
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
