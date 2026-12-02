/* ==========================================================================
   OmniEnglish AI — Apple Editorial & Antigravity Interactive Controller
   Powers 60fps Orbital Hero, Spectral Arch Cinema, 12 Antigravity Orbs,
   Scroll-Linked Editorial Reveal, Real AI Upgrade, 44-Phoneme IPA Console,
   Sliding Workspace Hub Indicator, Cert PNG & QR Invite.
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, toast, confetti, renderLucide } = window.OmniUI;

  let initialized = false;
  let cinemaAccent = 'UK';
  let isCinemaSpeaking = false;
  let ribbonEnergy = 0.22;
  const CINEMA_SENTENCE = 'Sustainable urban planning significantly reduces carbon emissions while elevating daily quality of life.';

  /* ---------------------------------------------------------
     1. HERO GRAVITATIONAL PARTICLE FIELD (280 Micro-Dots)
     --------------------------------------------------------- */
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
      const count = 280;
      const palette = ['#3B82F6', '#6366F1', '#94A3B8', '#CBD5E1'];

      for (let i = 0; i < count; i++) {
        const ring = 90 + (i / count) * Math.max(w, h) * 0.62;
        const angle = i * 0.41 + (Math.random() - 0.5) * 0.25;
        const bx = cx + Math.cos(angle) * ring * 1.15;
        const by = cy + Math.sin(angle) * ring * 0.72;
        dots.push({
          bx,
          by,
          x: bx,
          y: by,
          vx: 0,
          vy: 0,
          angle,
          ring,
          speed: 0.00028 + (i % 5) * 0.00006,
          r: i % 3 === 0 ? 1.8 : 1.25,
          color: palette[i % palette.length],
          alpha: 0.28 + (i % 4) * 0.14,
        });
      }
    }

    function resize() {
      const rect = section.getBoundingClientRect();
      w = rect.width;
      h = rect.height;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildDots();
    }

    section.addEventListener('mousemove', (e) => {
      const rect = section.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
      mouse.active = true;
    });
    section.addEventListener('mouseleave', () => {
      mouse.active = false;
    });
    window.addEventListener('resize', resize);
    resize();

    function tick() {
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
      requestAnimationFrame(tick);
    }
    tick();
  }

  /* ---------------------------------------------------------
     2. CINEMA SHOWCASE: SPECTRAL ARCH + REAL NEURAL VOICE
     --------------------------------------------------------- */
  function setCinemaAccent(acc) {
    cinemaAccent = acc === 'US' ? 'US' : 'UK';
    const uk = document.getElementById('cin-uk');
    const us = document.getElementById('cin-us');
    if (uk) {
      uk.className = cinemaAccent === 'UK'
        ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all'
        : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
    }
    if (us) {
      us.className = cinemaAccent === 'US'
        ? 'px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all'
        : 'px-3 py-1 rounded-full text-[12px] font-medium text-white/65 hover:text-white transition-all';
    }
  }

  function resetCinemaBtn() {
    isCinemaSpeaking = false;
    const icon = document.getElementById('cinema-play-icon');
    const text = document.getElementById('cinema-play-text');
    const dot = document.getElementById('cinema-dot');
    if (icon) icon.textContent = '▶';
    if (text) text.textContent = 'Nghe mẫu bản xứ Neural Voice (Band 9.0)';
    if (dot) dot.className = 'w-2 h-2 rounded-full bg-blue-500';
  }

  function toggleCinemaSpeech() {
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

    if (window.OmniTTS?.playNeuralTts) {
      window.OmniTTS.playNeuralTts(CINEMA_SENTENCE, cinemaAccent, 0.95, resetCinemaBtn);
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
      const rect = canvas.parentElement?.getBoundingClientRect();
      if (!rect) return;
      w = rect.width;
      h = rect.height;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    window.addEventListener('resize', resize);
    resize();

    function draw() {
      ctx.clearRect(0, 0, w, h);
      const targetEnergy = isCinemaSpeaking ? 0.78 + Math.sin(t * 7) * 0.22 : 0.2;
      ribbonEnergy += (targetEnergy - ribbonEnergy) * 0.08;
      t += 0.018 + ribbonEnergy * 0.015;

      const baseY = h * 0.48;
      const layers = 14;

      for (let i = 0; i < layers; i++) {
        const ratio = i / (layers - 1);
        const grad = ctx.createLinearGradient(w * 0.12, 0, w * 0.88, 0);
        grad.addColorStop(0.0, 'rgba(37, 99, 235, 0)');
        grad.addColorStop(0.22, `rgba(59, 130, 246, ${0.42 - ratio * 0.22})`);
        grad.addColorStop(0.48, `rgba(56, 189, 248, ${0.52 - ratio * 0.2})`);
        grad.addColorStop(0.72, `rgba(245, 158, 11, ${0.46 - ratio * 0.2})`);
        grad.addColorStop(0.88, `rgba(244, 114, 182, ${0.32 - ratio * 0.18})`);
        grad.addColorStop(1.0, 'rgba(244, 114, 182, 0)');

        ctx.beginPath();
        const steps = 60;
        for (let s = 0; s <= steps; s++) {
          const xNorm = s / steps;
          const x = w * 0.08 + xNorm * (w * 0.84);
          const env = Math.sin(xNorm * Math.PI);
          const arch = -Math.pow(env, 1.35) * (72 + ribbonEnergy * 34);
          const wave =
            Math.sin(xNorm * 6.5 + t * 1.4 + i * 0.28) * (10 + ribbonEnergy * 24) * env +
            Math.cos(xNorm * 11 - t * 1.8 + i * 0.15) * (4 + ribbonEnergy * 10) * env;
          const y = baseY + arch + wave + (ratio - 0.5) * 28;
          if (s === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }

        ctx.strokeStyle = grad;
        ctx.lineWidth = 1.6 + (1 - ratio) * 1.2;
        ctx.stroke();
      }

      requestAnimationFrame(draw);
    }
    draw();
  }

  /* ---------------------------------------------------------
     3. FLOATING "ANTIGRAVITY" 12-ORB RIBBON
     --------------------------------------------------------- */
  const skillOrbs = [
    { label: 'Speaking Live', view: 'social', sub: 'live', svg: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/>' },
    { label: '44 Âm IPA', view: 'ipa', svg: '<path d="M4 12h2l2-5 4 10 2-5h6"/>' },
    { label: 'YouTube 2,950+', view: 'youtube', svg: '<path d="M3 14v-3a9 9 0 0 1 18 0v3"/><path d="M21 16a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3v5Z"/><path d="M3 16a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3v5Z"/>' },
    { label: 'Ngữ pháp A1–C2', view: 'grammar', svg: '<path d="M4 6h16M4 12h10M4 18h14"/>' },
    { label: 'AI Sửa câu', scroll: '#ai-upgrade-section', svg: '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>' },
    { label: 'Từ vựng 261k+', action: 'spotlight', svg: '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>' },
    { label: 'IELTS CBT', view: 'IELTS', svg: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>' },
    { label: 'TOEIC 7 Parts', view: 'TOEIC', svg: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>' },
    { label: 'Podcast & Truyện', view: 'immersion', svg: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>' },
    { label: '120 Bài 4 KN', view: 'tracks', svg: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h10M7 13h6"/>' },
    { label: 'SRS & OCR Camera', view: 'vocab', svg: '<rect x="4" y="6" width="16" height="12" rx="2"/><path d="M8 3h8"/>' },
    { label: 'Radar & LMS', view: 'analytics', svg: '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>' },
  ];

  function initAntigravityRibbon() {
    const strip = document.getElementById('antigravity-strip');
    if (!strip) return;

    strip.innerHTML = skillOrbs.map((item, idx) => `
      <div class="ag-orb-wrap relative flex flex-col items-center" data-idx="${idx}">
        <button data-orb-idx="${idx}" aria-label="${escapeHtml(item.label)}" class="w-[62px] h-[62px] rounded-full bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] hover:border-carbon orb-shadow flex items-center justify-center text-theme-primary transition-colors duration-200 cursor-pointer">
          <svg class="w-[22px] h-[22px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${item.svg}</svg>
        </button>
        <span class="ag-tooltip absolute -bottom-7 px-2.5 py-0.5 rounded-full bg-carbon text-white text-[11px] font-medium whitespace-nowrap">${escapeHtml(item.label)}</span>
      </div>
    `).join('');

    strip.querySelectorAll('[data-orb-idx]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = skillOrbs[Number(btn.dataset.orbIdx)];
        if (!item) return;
        window.OmniSFX?.play('click');
        if (item.action === 'spotlight') {
          document.getElementById('btn-open-spotlight')?.click();
        } else if (item.scroll) {
          document.querySelector(item.scroll)?.scrollIntoView({ behavior: 'smooth' });
        } else if (item.view) {
          window.OmniApp?.navigateTo?.(item.view, item.sub || null);
        }
      });
    });

    const wraps = Array.from(strip.querySelectorAll('.ag-orb-wrap'));
    let mx = -9999;
    let my = -9999;
    window.addEventListener('mousemove', (e) => {
      mx = e.clientX;
      my = e.clientY;
    });

    let phase = 0;
    function animateOrbs() {
      phase += 0.024;
      for (let i = 0; i < wraps.length; i++) {
        const el = wraps[i];
        const rect = el.getBoundingClientRect();
        const ox = rect.left + rect.width / 2;
        const oy = rect.top + rect.height / 2;
        const dist = Math.hypot(mx - ox, my - oy);

        const waveY = Math.sin(phase + i * 0.55) * 10;
        let lift = 0;
        let sc = 1;
        if (dist < 140) {
          const p = 1 - dist / 140;
          lift = -p * 14;
          sc = 1 + p * 0.14;
        }
        el.style.transform = `translate3d(0, ${(waveY + lift).toFixed(1)}px, 0) scale(${sc.toFixed(3)})`;
      }
      requestAnimationFrame(animateOrbs);
    }
    animateOrbs();
  }

  /* ---------------------------------------------------------
     4. SCROLL-LINKED EDITORIAL WORD REVEAL
     --------------------------------------------------------- */
  function initEditorialReveal() {
    const el = document.getElementById('editorial-statement');
    if (!el) return;
    const text = 'OmniEnglish AI là nền tảng rèn luyện tiếng Anh chuẩn bản xứ, kết hợp phản hồi ngữ âm chính xác, 261,470 từ vựng và lộ trình cá nhân hóa cho mọi mục tiêu.';
    const words = text.split(' ');
    el.innerHTML = words.map((w) => `<span class="editorial-word">${escapeHtml(w)}</span>`).join('');
    const spans = Array.from(el.querySelectorAll('.editorial-word'));

    function updateReveal() {
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight;
      const progress = Math.min(1, Math.max(0, (vh * 0.84 - rect.top) / (vh * 0.55)));
      const activeCount = Math.floor(progress * spans.length);
      spans.forEach((s, idx) => s.classList.toggle('active', idx < activeCount));
    }

    window.addEventListener('scroll', updateReveal, { passive: true });
    updateReveal();
  }

  /* ---------------------------------------------------------
     5. AI UPGRADE SECTION (REAL POST /api/ai/evaluate)
     --------------------------------------------------------- */
  let currentUpgradeStyle = 'academic';
  const UPGRADE_PRESETS = {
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

    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Đang phân tích...';
    }

    try {
      const styleLabel =
        currentUpgradeStyle === 'native'
          ? 'Natural Idiomatic Native English'
          : currentUpgradeStyle === 'executive'
            ? 'Executive C1 Business Communication'
            : 'IELTS Band 8.0 Academic';

      const res = await window.OmniAPI.post('/api/ai/evaluate', {
        mode: 'polish',
        text: raw,
        answer: raw,
        prompt: styleLabel,
        context: { target_style: currentUpgradeStyle },
      });

      const upgraded = res.upgraded_text || res.upgraded || raw;
      const before = res.band_before ?? 5.5;
      const after = res.band_after ?? 8.0;
      const upgrades = res.lexical_upgrades || res.upgrades || [];
      const feedbackVi = res.feedback_vi || res.examiner_summary_vi || '';

      if (badge) badge.textContent = `${before} → ${after}`;

      out.innerHTML = `
        <div class="text-[12px] font-mono flex flex-wrap items-center gap-2">
          <span class="px-2 py-0.5 rounded bg-red-50 text-red-700 line-through">${escapeHtml(raw.slice(0, 68))}${raw.length > 68 ? '...' : ''}</span>
          <span class="text-theme-muted">→</span>
          <span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">Band ${escapeHtml(String(after))}</span>
        </div>

        <div class="p-4 rounded-xl bg-[var(--bg-subtle)] hairline-border flex items-start justify-between gap-3">
          <p class="text-[14px] sm:text-[15px] font-medium text-theme-primary leading-relaxed">${wrapClickableWords(upgraded)}</p>
          <button id="ai-play-upgraded-btn" title="Nghe câu nâng cấp Neural TTS" class="shrink-0 w-8 h-8 rounded-full bg-[var(--bg-elevated-solid)] hairline-border flex items-center justify-center text-theme-primary hover:bg-carbon hover:text-white transition-colors">
            <svg class="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24"><polygon points="6 4 20 12 6 20 6 4"/></svg>
          </button>
        </div>

        ${feedbackVi ? `<div class="text-[12px] text-theme-secondary leading-relaxed">${escapeHtml(feedbackVi)}</div>` : ''}

        ${upgrades.length ? `
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-mono text-theme-muted mr-1">Nâng cấp từ vựng:</span>
            ${upgrades.slice(0, 5).map((u) => {
              const basic = u.basic || u.from || '';
              const adv = u.upgraded || u.to || '';
              const txt = basic && adv ? `${basic} → ${adv}` : (adv || u.note || '');
              return `<span class="px-2.5 py-0.5 rounded-full bg-[var(--bg-subtle)] hairline-border text-[11px] font-mono text-theme-primary">${escapeHtml(txt)}</span>`;
            }).join('')}
          </div>
        ` : ''}
      `;

      document.getElementById('ai-play-upgraded-btn')?.addEventListener('click', () => {
        window.OmniTTS?.playNeuralTts?.(upgraded, 'US', 0.96);
      });
    } catch (err) {
      out.innerHTML = `<div class="text-xs text-rose-500">Lỗi phân tích AI: ${escapeHtml(err.message)}</div>`;
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = 'Phân tích & Nâng cấp';
      }
    }
  }

  /* ---------------------------------------------------------
     6. IPA STUDIO CONSOLE (REAL 44 PHONEMES FROM /api/ipa/phonemes)
     --------------------------------------------------------- */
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
      b.className = active
        ? 'ipag-btn px-3 py-1 rounded-full text-[12px] font-medium bg-white text-carbon transition-all'
        : 'ipag-btn px-3 py-1 rounded-full text-[12px] font-medium text-white/60 hover:text-white transition-all';
    });
    const list = getGroupPhonemes(group);
    if (list.length) {
      selectIpaPhoneme(list[0], speak);
    } else {
      renderIpaTiles([]);
    }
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
      else {
        if (mp.a) pairWords.push(mp.a);
        if (mp.b) pairWords.push(mp.b);
      }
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
      pairsEl.innerHTML = uniq.map((w) => `
        <button data-pair-word="${escapeHtml(w)}" class="ipa-pair-btn px-3 py-1 rounded-full bg-white/[0.08] hover:bg-white/[0.16] text-[12px] font-mono text-white transition-colors">
          ${escapeHtml(w)} ▸
        </button>
      `).join('');

      pairsEl.querySelectorAll('.ipa-pair-btn').forEach((b) => {
        b.addEventListener('click', () => {
          window.OmniTTS?.playWordAccent?.(b.dataset.pairWord, 'UK', false);
        });
      });
    }

    if (doSpeak) {
      window.OmniTTS?.playWordAccent?.(sampleWord, 'UK', false);
    }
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
    if (customSvg && customSvg.includes('<svg')) {
      stage.innerHTML = `<div class="ipa-svg-wrap max-h-[120px] overflow-hidden">${customSvg}</div>`;
    } else {
      stage.innerHTML = `
        <svg viewBox="0 0 220 96" class="w-full h-auto">
          <path d="M 22 66 Q 82 12 184 28" fill="none" stroke="rgba(255,255,255,0.2)" stroke-width="2" stroke-linecap="round"/>
          <circle cx="22" cy="66" r="3.5" fill="rgba(255,255,255,0.4)"/>
          <path d="M 38 68 Q 84 24 166 64" fill="none" stroke="#38BDF8" stroke-width="3" stroke-linecap="round"/>
          <circle cx="84" cy="36" r="5" fill="#38BDF8" fill-opacity="0.25" stroke="#38BDF8" stroke-width="1.5"/>
        </svg>
      `;
    }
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
    const w = String(examples[0]?.word || examples[0] || 'hello');
    window.OmniTTS?.playWordAccent?.(w, 'UK', slow);
  }

  async function toggleIpaDeepDrawer() {
    const drawer = document.getElementById('ipa-deep-drawer');
    if (!drawer) return;
    const willShow = drawer.classList.contains('hidden');
    drawer.classList.toggle('hidden', !willShow);
    if (willShow) {
      await window.OmniIpaLab?.renderIpaLab?.();
      drawer.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  /* ---------------------------------------------------------
     7. WORKSPACE HUB CONTROLLER (SLIDING PILL + 6 TABS)
     --------------------------------------------------------- */
  let currentHubTab = 0;

  function repositionIndicator() {
    const btns = document.querySelectorAll('.hub-btn');
    const indicator = document.getElementById('ws-indicator');
    const activeBtn = btns[currentHubTab];
    if (activeBtn && indicator) {
      indicator.style.width = `${activeBtn.offsetWidth}px`;
      indicator.style.transform = `translateX(${activeBtn.offsetLeft - 4}px)`;
    }
  }

  async function switchHubTab(index) {
    currentHubTab = Number(index) || 0;
    document.querySelectorAll('.hub-panel').forEach((p, idx) => {
      p.classList.toggle('hidden', idx !== currentHubTab);
    });
    document.querySelectorAll('.hub-btn').forEach((b, idx) => {
      b.classList.toggle('text-theme-primary', idx === currentHubTab);
      b.classList.toggle('text-theme-muted', idx !== currentHubTab);
    });
    requestAnimationFrame(repositionIndicator);

    if (currentHubTab === 0) {
      await hydrateHubDashboard();
    } else if (currentHubTab === 1) {
      document.getElementById('view-grammar')?.classList.remove('hidden');
      await window.OmniGrammar?.renderGrammarView?.();
    } else if (currentHubTab === 2) {
      document.getElementById('view-exams')?.classList.remove('hidden');
      await window.OmniExams?.renderExamsLobby?.('ALL');
    } else if (currentHubTab === 3) {
      document.getElementById('view-vocab')?.classList.remove('hidden');
      await window.OmniVocab?.renderVocabView?.();
    } else if (currentHubTab === 4) {
      await switchMediaSubtab('youtube');
    } else if (currentHubTab === 5) {
      await switchProSubtab('tracks');
    }
    renderLucide();
  }

  async function switchMediaSubtab(kind) {
    const isYt = kind === 'youtube';
    const ytSec = document.getElementById('view-youtube');
    const imSec = document.getElementById('view-immersion');
    const bYt = document.getElementById('subtab-yt-btn');
    const bIm = document.getElementById('subtab-imm-btn');

    if (ytSec) ytSec.classList.toggle('hidden', !isYt);
    if (imSec) imSec.classList.toggle('hidden', isYt);
    if (bYt) {
      bYt.className = isYt
        ? 'px-4 py-2 rounded-full text-[13px] font-medium bg-carbon text-white transition-all'
        : 'px-4 py-2 rounded-full text-[13px] font-medium bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary transition-all';
    }
    if (bIm) {
      bIm.className = !isYt
        ? 'px-4 py-2 rounded-full text-[13px] font-medium bg-carbon text-white transition-all'
        : 'px-4 py-2 rounded-full text-[13px] font-medium bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary transition-all';
    }

    if (isYt) {
      window.OmniImmersion?.stopPodcastPlayback?.();
      await window.OmniYouTube?.renderYouTubeStudio?.();
    } else {
      await window.OmniImmersion?.renderImmersionView?.();
    }
  }

  async function switchProSubtab(kind, subArg = null) {
    const secs = {
      tracks: document.getElementById('view-tracks'),
      social: document.getElementById('view-social'),
      analytics: document.getElementById('view-analytics'),
    };
    const btns = {
      tracks: document.getElementById('subtab-tracks-btn'),
      social: document.getElementById('subtab-social-btn'),
      analytics: document.getElementById('subtab-analytics-btn'),
    };

    Object.entries(secs).forEach(([k, el]) => el && el.classList.toggle('hidden', k !== kind));
    Object.entries(btns).forEach(([k, el]) => {
      if (!el) return;
      el.className = k === kind
        ? 'px-4 py-2 rounded-full text-[13px] font-medium bg-carbon text-white transition-all'
        : 'px-4 py-2 rounded-full text-[13px] font-medium bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary transition-all';
    });

    if (kind !== 'social') window.OmniSocialLMS?.cleanupSocialSockets?.();
    if (kind === 'tracks') await window.OmniTracks?.renderTracksView?.();
    else if (kind === 'social') await window.OmniSocialLMS?.renderSocialView?.(subArg);
    else if (kind === 'analytics') await window.OmniAnalytics?.renderAnalyticsView?.();
  }

  /* ---------------- Tab 0 Real Data Hydration (Heatmap, Skills, Checklist) ---------------- */
  const DAILY_GOALS = [
    { id: 0, text: 'Ôn 15 thẻ từ vựng học thuật C1', done: true },
    { id: 1, text: 'Luyện 5 cặp âm IPA Minimal Pairs', done: false },
    { id: 2, text: 'Nâng cấp 2 câu IELTS Writing Task 2', done: false },
    { id: 3, text: 'Hoàn thành 1 bài thi thử IELTS / TOEIC', done: false },
  ];

  function loadSavedChecklist() {
    try {
      const saved = JSON.parse(localStorage.getItem('omni_daily_goals_done') || '[]');
      if (Array.isArray(saved) && saved.length) {
        DAILY_GOALS.forEach((g) => { g.done = saved.includes(g.id); });
      }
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
      <button data-goal-id="${item.id}" class="daily-goal-btn w-full text-left px-3.5 py-3 rounded-xl border transition-colors flex items-center gap-3 ${item.done ? 'bg-[var(--bg-subtle)] border-[var(--border-glass)]' : 'bg-[var(--bg-elevated-solid)] border-[var(--border-glass)] hover:border-carbon'}">
        <span class="w-[18px] h-[18px] rounded-[5px] flex items-center justify-center text-[11px] font-bold shrink-0 ${item.done ? 'bg-carbon text-white' : 'border border-black/25'}">${item.done ? '✓' : ''}</span>
        <span class="text-[13px] ${item.done ? 'line-through text-theme-muted' : 'text-theme-primary font-medium'}">${escapeHtml(item.text)}</span>
      </button>
    `).join('');

    box.querySelectorAll('.daily-goal-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = Number(btn.dataset.goalId);
        const item = DAILY_GOALS.find((x) => x.id === id);
        if (!item) return;
        item.done = !item.done;
        localStorage.setItem('omni_daily_goals_done', JSON.stringify(DAILY_GOALS.filter((x) => x.done).map((x) => x.id)));
        window.OmniSFX?.play(item.done ? 'success' : 'click');
        renderChecklist();
        if (item.done) {
          window.OmniAPI.post('/api/study/log', { skill: 'daily_goal', minutes_spent: 5, xp_earned: 15 }).catch(() => {});
        }
      });
    });
  }

  function renderRealHeatmap(heatmapArr = []) {
    const grid = document.getElementById('heatmap-grid');
    if (!grid) return;
    const tones = ['bg-[#F1F3F5]', 'bg-blue-200', 'bg-blue-400', 'bg-blue-600'];
    const map = {};
    if (Array.isArray(heatmapArr)) {
      heatmapArr.forEach((d) => {
        if (d.date) map[d.date] = Number(d.minutes || 0);
      });
    }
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
      const l = radar.listening ?? 6.5;
      const r = radar.reading ?? 6.5;
      const w = radar.writing ?? 6.5;
      const s = radar.speaking ?? 6.5;
      const setSkill = (k, barId, val) => {
        const el = document.getElementById(k);
        const bar = document.getElementById(barId);
        if (el) el.textContent = Number(val).toFixed(1);
        if (bar) bar.style.width = `${Math.min(100, Math.max(15, (Number(val) / 9) * 100))}%`;
      };
      setSkill('hub-skill-l', 'hub-bar-l', l);
      setSkill('hub-skill-r', 'hub-bar-r', r);
      setSkill('hub-skill-w', 'hub-bar-w', w);
      setSkill('hub-skill-s', 'hub-bar-s', s);

      const stEl = document.getElementById('hub-streak-label');
      if (stEl) stEl.textContent = `${p.streak_days || 1} ngày liên tiếp · Lv.${p.level || 1} (${p.xp || 0} XP)`;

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
        const v = Number(c.vocab || 261470).toLocaleString('vi-VN');
        const q = Number(c.total_exam_questions || 3928).toLocaleString('vi-VN');
        const cloud = proof.cloud_status?.backend === 'turso' ? 'Turso Cloud Live' : 'Cloud Ready';
        badge.textContent = `${v} từ vựng • ${q} câu thi thật • ${cloud} →`;
      }
    } catch (_) {}
  }

  /* ---------------- PNG Certificate & QR Invite Modal ---------------- */
  function downloadCertificate() {
    const p = window.OmniState.profile || {};
    const name = window.OmniVault?.getAuthUser?.()?.display_name || p.display_name || 'Học viên OmniEnglish AI';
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
    ctx.strokeStyle = '#E5E7EB';
    ctx.lineWidth = 2;
    ctx.strokeRect(52, 52, 1096, 656);

    ctx.fillStyle = '#0F1115';
    ctx.font = 'bold 24px monospace';
    ctx.fillText('OMNIENGLISH AI · CERTIFICATE OF MASTERY', 90, 125);
    ctx.fillStyle = '#5F6368';
    ctx.font = '24px sans-serif';
    ctx.fillText('Chứng nhận hoàn thành lộ trình & tích lũy năng lực Anh ngữ cho:', 90, 220);

    ctx.fillStyle = '#0F1115';
    ctx.font = 'bold 58px Georgia, serif';
    ctx.fillText(name, 90, 315);

    ctx.fillStyle = '#2563EB';
    ctx.font = 'bold 28px monospace';
    ctx.fillText(`CEFR: ${p.cefr_level || 'B1'}  •  LEVEL ${p.level || 1}  •  ${p.xp || 0} XP  •  STREAK ${p.streak_days || 1} NGÀY`, 90, 405);

    ctx.fillStyle = '#5F6368';
    ctx.font = '20px sans-serif';
    ctx.fillText(`Ngày cấp: ${new Date().toLocaleDateString('vi-VN')}  |  https://web-hoc-tap-vip.onrender.com`, 90, 640);

    const a = document.createElement('a');
    a.href = canvas.toDataURL('image/png');
    a.download = `OmniEnglish_Certificate_${Date.now()}.png`;
    a.click();
    window.OmniSFX?.play('levelup');
    confetti();
    toast('Đã tải Chứng chỉ PNG về máy!', 'success');
  }

  function openQrInviteModal() {
    const modal = document.getElementById('qr-modal');
    const box = document.getElementById('qr-modal-box');
    if (!modal || !box) return;
    const shareUrl = window.location.origin;
    const qrImg = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(shareUrl)}`;

    box.innerHTML = `
      <div class="space-y-4 text-center">
        <div class="flex items-center justify-between">
          <h3 class="text-base font-bold text-theme-primary">Quét QR học trên Điện thoại</h3>
          <button id="qr-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-4 h-4"></i></button>
        </div>
        <div class="p-4 rounded-2xl bg-white inline-block border border-[var(--border-glass)]">
          <img src="${qrImg}" alt="QR OmniEnglish" class="w-48 h-48 mx-auto rounded-lg" />
        </div>
        <div class="text-xs font-mono text-theme-muted break-all px-2">${escapeHtml(shareUrl)}</div>
        <div class="flex gap-2 justify-center">
          <button id="qr-copy-btn" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-medium">Copy link ngay</button>
        </div>
      </div>
    `;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    document.getElementById('qr-close-btn')?.addEventListener('click', () => {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    });
    document.getElementById('qr-copy-btn')?.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(shareUrl);
        toast('Đã sao chép đường dẫn!', 'success');
      } catch (_) {}
    });
    renderLucide();
  }

  function initEditorialHome() {
    if (initialized) return;
    initialized = true;

    initHeroParticles();
    initSpectralRibbon();
    initAntigravityRibbon();
    initEditorialReveal();
    loadSavedChecklist();
    renderChecklist();
    hydrateHeroProof();
    hydrateHubDashboard();
    loadIpaConsole();
    runUpgradeAnalysis();
    requestAnimationFrame(repositionIndicator);
    window.addEventListener('resize', repositionIndicator);
  }

  window.OmniEditorial = {
    initEditorialHome,
    setCinemaAccent,
    toggleCinemaSpeech,
    loadUpgradePreset,
    setUpgradeStyle,
    runUpgradeAnalysis,
    setIpaGroup,
    toggleIpaYoutubeVideo,
    playActiveIpa,
    toggleIpaDeepDrawer,
    switchHubTab,
    switchMediaSubtab,
    switchProSubtab,
    downloadCertificate,
    openQrInviteModal,
  };
})();
