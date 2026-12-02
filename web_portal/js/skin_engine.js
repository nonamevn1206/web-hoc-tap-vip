/* ==========================================================================
   OmniEnglish AI V9.0 — 4-Skin Apple Editorial Engine & Hero Particle Field
   Skins: editorial-light (Default) | dark-aurora | warm-paper | exam-contrast
   ========================================================================== */
(function () {
  'use strict';

  const SKINS = {
    'editorial-light': {
      id: 'editorial-light',
      shortLabel: 'Editorial',
      label: 'Apple Editorial Light',
      themeColor: '#FFFFFF',
      isDark: false,
    },
    'dark-aurora': {
      id: 'dark-aurora',
      shortLabel: 'Aurora',
      label: 'Deep Obsidian Aurora',
      themeColor: '#070B14',
      isDark: true,
    },
    'warm-paper': {
      id: 'warm-paper',
      shortLabel: 'Warm Paper',
      label: 'Kindle Warm Paper',
      themeColor: '#FBF7EE',
      isDark: false,
    },
    'exam-contrast': {
      id: 'exam-contrast',
      shortLabel: 'IDP/BC CBT',
      label: 'IDP/BC High-Contrast',
      themeColor: '#FFFFFF',
      isDark: false,
    },
  };

  let currentSkin = localStorage.getItem('omni_skin') || 'editorial-light';
  if (!SKINS[currentSkin]) currentSkin = 'editorial-light';

  let particleRaf = null;

  function applySkin(skinId, silent = false) {
    const target = SKINS[skinId] ? skinId : 'editorial-light';
    currentSkin = target;
    localStorage.setItem('omni_skin', target);
    const meta = SKINS[target];
    localStorage.setItem('omni_theme', meta.isDark ? 'aurora' : 'daylight');

    const root = document.documentElement;
    root.classList.remove(
      'skin-editorial-light',
      'skin-dark-aurora',
      'skin-warm-paper',
      'skin-exam-contrast',
      'dark',
      'theme-daylight'
    );
    root.classList.add(`skin-${target}`);
    if (meta.isDark) {
      root.classList.add('dark');
    } else {
      root.classList.add('theme-daylight');
    }

    const metaTheme = document.getElementById('meta-theme-color');
    if (metaTheme) metaTheme.setAttribute('content', meta.themeColor);

    const lbl = document.getElementById('skin-current-label');
    if (lbl) lbl.textContent = meta.shortLabel;

    document.querySelectorAll('.skin-opt-btn').forEach((btn) => {
      const act = btn.dataset.skin === target;
      btn.classList.toggle('bg-indigo-500/15', act);
      btn.classList.toggle('text-indigo-400', act);
      btn.classList.toggle('font-extrabold', act);
    });

    if (window.OmniState) {
      window.OmniState.skin = target;
      window.OmniState.theme = meta.isDark ? 'aurora' : 'daylight';
    }

    if (!silent) {
      window.dispatchEvent(new CustomEvent('omni:skin-changed', { detail: meta }));
    }
    window.OmniCustomBg?.applySavedBg?.();
  }

  function isDark() {
    return Boolean(SKINS[currentSkin]?.isDark);
  }

  function getSkin() {
    return currentSkin;
  }

  function bindSkinDropdown() {
    const btn = document.getElementById('btn-skin-menu');
    const dd = document.getElementById('skin-dropdown');
    if (!btn || !dd) return;

    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      dd.classList.toggle('hidden');
    });

    dd.querySelectorAll('.skin-opt-btn').forEach((opt) => {
      opt.addEventListener('click', (e) => {
        e.stopPropagation();
        window.OmniSFX?.play('click');
        applySkin(opt.dataset.skin);
        dd.classList.add('hidden');
        // Refresh chart-heavy views on skin switch
        const av = window.OmniState?.activeView;
        if (av === 'vocab' && window.OmniVocab) window.OmniVocab.renderVocabView();
        if (av === 'analytics' && window.OmniAnalytics) window.OmniAnalytics.renderAnalyticsView();
      });
    });

    document.getElementById('btn-skin-custom-studio')?.addEventListener('click', (e) => {
      e.stopPropagation();
      dd.classList.add('hidden');
      window.OmniSFX?.play?.('click');
      window.OmniCustomBg?.openStudio?.();
    });

    document.getElementById('btn-custom-bg-studio')?.addEventListener('click', (e) => {
      e.stopPropagation();
      dd.classList.add('hidden');
      window.OmniSFX?.play?.('click');
      window.OmniCustomBg?.openStudio?.();
    });

    document.addEventListener('click', (e) => {
      if (!dd.classList.contains('hidden') && !dd.contains(e.target) && e.target !== btn) {
        dd.classList.add('hidden');
      }
    });
  }

  function initHeroParticles(canvasId = 'hero-particles') {
    if (particleRaf) {
      cancelAnimationFrame(particleRaf);
      particleRaf = null;
    }
    const canvas = document.getElementById(canvasId);
    if (!canvas || canvas.dataset.orbitalManaged === '1') return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const resize = () => {
      const rect = canvas.parentElement?.getBoundingClientRect();
      if (!rect) return;
      canvas.width = Math.max(240, Math.floor(rect.width));
      canvas.height = Math.max(160, Math.floor(rect.height));
    };
    resize();

    const nodes = Array.from({ length: 22 }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      r: 1.5 + Math.random() * 2.5,
      vx: (Math.random() - 0.5) * 0.35,
      vy: (Math.random() - 0.5) * 0.35,
      hue: Math.random() > 0.5 ? '79, 70, 229' : '2, 132, 199',
    }));

    function draw() {
      if (!document.body.contains(canvas)) {
        particleRaf = null;
        return;
      }
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const dark = isDark();

      for (let i = 0; i < nodes.length; i++) {
        const p = nodes[i];
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
        if (p.y < 0 || p.y > canvas.height) p.vy *= -1;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.hue}, ${dark ? 0.45 : 0.24})`;
        ctx.fill();

        for (let j = i + 1; j < nodes.length; j++) {
          const q = nodes[j];
          const dx = p.x - q.x;
          const dy = p.y - q.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 110) {
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            ctx.strokeStyle = `rgba(${p.hue}, ${(1 - dist / 110) * (dark ? 0.16 : 0.08)})`;
            ctx.lineWidth = 1;
            ctx.stroke();
          }
        }
      }
      particleRaf = requestAnimationFrame(draw);
    }

    draw();
  }

  window.OmniSkin = {
    SKINS,
    applySkin,
    getSkin,
    isDark,
    bindSkinDropdown,
    initHeroParticles,
  };
})();
