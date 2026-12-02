/* ==========================================================================
   OmniEnglish AI V11 — LUMIX ("Tiểu Tinh Linh Lượng Tử") Alien Mascot Bot
   100% Original Non-Animal Creature (Crystal-Droplet Quantum Sprite)
   Morphing Moods: idle | thinking | combo | gibberish
   Context-Aware Chat Drawer wired to POST /api/ai/mascot-chat (Groq)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, toast, renderLucide } = window.OmniUI;

  let currentMood = 'idle';
  let drawerOpen = false;
  let chatHistory = [];
  let moodTimer = null;

  const QUICK_CHIPS = [
    'LUMIX giải thích câu này giúp tui!',
    'Đố nhanh 3 từ ăn điểm!',
    'Sửa câu tiếng Anh này cho mượt',
    'Bật mí mẹo nhớ từ khó',
  ];

  function getScreenContext() {
    const activeView = window.OmniState?.activeView || 'dashboard';
    const rewriterInp = document.getElementById('upgrade-input')?.value?.trim() || '';
    const activeIpaSym = document.getElementById('ipa-active-sym')?.textContent?.trim() || '';
    const activeIpaWord = document.getElementById('ipa-active-word')?.textContent?.trim() || '';
    const mainText = (document.getElementById('app-stage')?.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 600);
    return {
      active_view: activeView,
      rewriter_text: rewriterInp,
      ipa_symbol: activeIpaSym,
      ipa_word: activeIpaWord,
      visible_snippet: mainText,
    };
  }

  function renderMascotDom() {
    if (document.getElementById('lumix-root')) return;

    const root = document.createElement('div');
    root.id = 'lumix-root';
    root.className = 'fixed bottom-20 md:bottom-6 right-4 md:right-6 z-[75] flex flex-col items-end gap-3 select-none';
    root.innerHTML = `
      <!-- Floating Bubble Speech -->
      <div id="lumix-bubble" class="hidden max-w-[260px] px-3.5 py-2.5 rounded-2xl bg-[var(--bg-elevated-solid)] hairline-border apple-shadow text-xs font-medium text-theme-primary leading-relaxed animate-bounce-in"></div>

      <!-- Context-Aware Chat Drawer -->
      <div id="lumix-drawer" class="hidden w-[calc(100vw-2rem)] sm:w-[370px] max-h-[72dvh] rounded-[24px] bg-[var(--bg-elevated-solid)] hairline-border shadow-[0_24px_70px_-15px_rgba(15,17,21,0.28)] overflow-hidden flex flex-col">
        <div class="px-4 py-3 border-b border-[var(--border-glass)] bg-[var(--bg-subtle)] flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="w-2.5 h-2.5 rounded-full bg-cyan-400 animate-pulse"></span>
            <div>
              <div class="text-xs font-bold text-theme-primary">LUMIX • Tiểu Tinh Linh Lượng Tử</div>
              <div class="text-[10px] font-mono text-theme-muted">Groq llama-3.3-70b · Đang đọc ngữ cảnh</div>
            </div>
          </div>
          <button id="lumix-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted" aria-label="Đóng LUMIX">✕</button>
        </div>

        <div id="lumix-messages" class="flex-1 overflow-y-auto p-3.5 space-y-2.5 min-h-[200px] max-h-[340px] text-xs leading-relaxed">
          <div class="p-3 rounded-2xl bg-[var(--bg-subtle)] text-theme-primary">
            Xin chào từ chiều không gian lượng tử! Tui là <strong>LUMIX</strong> ✨ Bấm chip bên dưới hoặc hỏi bất kỳ câu ngữ pháp / từ vựng nào trên màn hình nhé!
          </div>
        </div>

        <div class="px-3 py-2 border-t border-[var(--border-glass)] flex flex-wrap gap-1.5 bg-[var(--bg-subtle)]">
          ${QUICK_CHIPS.map((c, i) => `
            <button data-chip="${i}" class="lumix-chip px-2.5 py-1 rounded-full bg-[var(--bg-elevated-solid)] hairline-border hover:border-carbon text-[11px] font-medium text-theme-primary transition-colors">${escapeHtml(c)}</button>
          `).join('')}
        </div>

        <form id="lumix-form" class="p-2.5 border-t border-[var(--border-glass)] flex items-center gap-2 bg-[var(--bg-elevated-solid)]">
          <input id="lumix-input" type="text" placeholder="Hỏi LUMIX bất kỳ điều gì..." class="flex-1 px-3 py-2 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] text-xs text-theme-primary focus:outline-none focus:border-carbon" />
          <button type="submit" class="px-3.5 py-2 rounded-xl bg-carbon text-white text-xs font-semibold hover:bg-black/85 transition-colors">Gửi</button>
        </form>
      </div>

      <!-- Original Animated Non-Animal Quantum Crystal Creature SVG -->
      <button id="lumix-orb-btn" aria-label="Mở trợ lý LUMIX" class="lumix-sprite mood-idle relative w-16 h-16 rounded-full flex items-center justify-center cursor-pointer focus:outline-none group" title="LUMIX — Tiểu Tinh Linh Lượng Tử">
        <div class="lumix-aurora-glow"></div>
        <svg viewBox="0 0 120 120" class="w-16 h-16 overflow-visible relative z-10">
          <defs>
            <linearGradient id="lumixBodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.95"/>
              <stop offset="50%" stop-color="#6366F1" stop-opacity="0.92"/>
              <stop offset="100%" stop-color="#A855F7" stop-opacity="0.95"/>
            </linearGradient>
            <linearGradient id="lumixRingGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stop-color="#38BDF8"/>
              <stop offset="50%" stop-color="#F59E0B"/>
              <stop offset="100%" stop-color="#EC4899"/>
            </linearGradient>
          </defs>

          <!-- Star-Core Halo Antenna -->
          <line x1="60" y1="24" x2="60" y2="11" stroke="#6366F1" stroke-width="2" stroke-linecap="round"/>
          <polygon class="lumix-star-core" points="60,3 62.8,9 69,9.5 64.2,13.6 65.7,19.8 60,16.4 54.3,19.8 55.8,13.6 51,9.5 57.2,9" fill="#38BDF8" stroke="#FFFFFF" stroke-width="0.8"/>

          <!-- Twin Soundwave-Fin Ears -->
          <path class="lumix-fin-left" d="M 27 56 C 14 48, 12 66, 25 68 Z" fill="#38BDF8" fill-opacity="0.72"/>
          <path class="lumix-fin-right" d="M 93 56 C 106 48, 108 66, 95 68 Z" fill="#A855F7" fill-opacity="0.72"/>

          <!-- Dual Miniature Orbital Rings -->
          <ellipse class="lumix-orbit-1" cx="60" cy="76" rx="34" ry="9" fill="none" stroke="url(#lumixRingGrad)" stroke-width="2" stroke-dasharray="14 6"/>
          <ellipse class="lumix-orbit-2" cx="60" cy="76" rx="28" ry="7" fill="none" stroke="#38BDF8" stroke-opacity="0.65" stroke-width="1.4" transform="rotate(-14 60 76)"/>

          <!-- Translucent Bioluminescent Crystal-Droplet Body -->
          <path class="lumix-body" d="M 60 22 C 79 22, 92 42, 91 65 C 90 87, 77 98, 60 98 C 43 98, 30 87, 29 65 C 28 42, 41 22, 60 22 Z" fill="url(#lumixBodyGrad)" stroke="rgba(255,255,255,0.65)" stroke-width="1.6"/>
          <!-- Inner Crystal Specular Highlight -->
          <path d="M 44 36 C 49 30, 56 28, 61 30 C 52 34, 46 42, 44 54 Z" fill="rgba(255,255,255,0.45)"/>

          <!-- Constellation Eyes (Morphing via CSS classes) -->
          <g id="lumix-eyes-normal">
            <polygon points="48,54 50,58 54,58 51,61 52,65 48,62.5 44,65 45,61 42,58 46,58" fill="#FFFFFF"/>
            <polygon points="72,54 74,58 78,58 75,61 76,65 72,62.5 68,65 69,61 66,58 70,58" fill="#FFFFFF"/>
            <path d="M 54 72 Q 60 76 66 72" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round"/>
          </g>
          <g id="lumix-eyes-dizzy" class="hidden">
            <circle cx="48" cy="59" r="5" fill="none" stroke="#FDE047" stroke-width="2" stroke-dasharray="5 3"/>
            <circle cx="72" cy="59" r="5" fill="none" stroke="#FDE047" stroke-width="2" stroke-dasharray="5 3"/>
            <path d="M 52 74 Q 56 70 60 74 T 68 74" fill="none" stroke="#FDA4AF" stroke-width="2" stroke-linecap="round"/>
          </g>
        </svg>
      </button>
    `;
    document.body.appendChild(root);

    document.getElementById('lumix-orb-btn')?.addEventListener('click', toggleDrawer);
    document.getElementById('lumix-close-btn')?.addEventListener('click', () => setDrawerOpen(false));
    root.querySelectorAll('.lumix-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        const msg = QUICK_CHIPS[Number(btn.dataset.chip)];
        if (msg) sendChat(msg);
      });
    });
    document.getElementById('lumix-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const inp = document.getElementById('lumix-input');
      const txt = inp?.value?.trim();
      if (!txt) return;
      inp.value = '';
      sendChat(txt);
    });
  }

  function setDrawerOpen(open) {
    drawerOpen = Boolean(open);
    const drawer = document.getElementById('lumix-drawer');
    const bubble = document.getElementById('lumix-bubble');
    if (drawer) {
      drawer.classList.toggle('hidden', !drawerOpen);
      drawer.classList.toggle('flex', drawerOpen);
    }
    if (drawerOpen && bubble) bubble.classList.add('hidden');
  }

  function toggleDrawer() {
    window.OmniSFX?.play('click');
    setDrawerOpen(!drawerOpen);
  }

  function setMood(mood = 'idle', bubbleText = '', autoResetMs = 5500) {
    renderMascotDom();
    const m = ['idle', 'thinking', 'combo', 'gibberish'].includes(mood) ? mood : 'idle';
    currentMood = m;
    const btn = document.getElementById('lumix-orb-btn');
    const eyesNorm = document.getElementById('lumix-eyes-normal');
    const eyesDizzy = document.getElementById('lumix-eyes-dizzy');
    const bubble = document.getElementById('lumix-bubble');

    if (btn) {
      btn.classList.remove('mood-idle', 'mood-thinking', 'mood-combo', 'mood-gibberish');
      btn.classList.add(`mood-${m}`);
    }
    if (eyesNorm && eyesDizzy) {
      const dizzy = m === 'gibberish';
      eyesNorm.classList.toggle('hidden', dizzy);
      eyesDizzy.classList.toggle('hidden', !dizzy);
    }
    if (bubble) {
      if (bubbleText && !drawerOpen) {
        bubble.textContent = bubbleText;
        bubble.classList.remove('hidden');
      } else {
        bubble.classList.add('hidden');
      }
    }

    clearTimeout(moodTimer);
    if (m !== 'idle' && autoResetMs > 0) {
      moodTimer = setTimeout(() => setMood('idle', '', 0), autoResetMs);
    }
  }

  function appendChatMsg(role, html) {
    const box = document.getElementById('lumix-messages');
    if (!box) return;
    const div = document.createElement('div');
    div.className = role === 'user'
      ? 'p-2.5 rounded-2xl bg-carbon text-white ml-8 text-right'
      : 'p-3 rounded-2xl bg-[var(--bg-subtle)] text-theme-primary mr-4 space-y-1';
    div.innerHTML = html;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function sendChat(text) {
    renderMascotDom();
    if (!drawerOpen) setDrawerOpen(true);
    appendChatMsg('user', escapeHtml(text));
    setMood('thinking', '', 0);

    try {
      const res = await window.OmniAPI.post('/api/ai/mascot-chat', {
        message: text,
        context: getScreenContext(),
        history: chatHistory.slice(-6),
      });
      const reply = res.reply_vi || 'LUMIX đã nhận tín hiệu!';
      const tipVocab = res.tip_vocab ? `<div class="pt-1 font-mono text-[11px] text-blue-600">💎 ${escapeHtml(res.tip_vocab)}</div>` : '';
      appendChatMsg('assistant', `<div>${escapeHtml(reply).replace(/\n/g, '<br/>')}</div>${tipVocab}`);
      chatHistory.push({ role: 'user', content: text }, { role: 'assistant', content: reply });
      setMood(res.mood || 'combo', '', 4500);
    } catch (err) {
      appendChatMsg('assistant', `<span class="text-rose-500">Lỗi kết nối LUMIX: ${escapeHtml(err.message)}</span>`);
      setMood('idle', '', 0);
    }
  }

  window.OmniMascot = {
    init: renderMascotDom,
    setMood,
    toggleDrawer,
    sendChat,
  };
})();
