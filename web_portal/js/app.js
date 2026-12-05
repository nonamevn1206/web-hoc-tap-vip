/* ==========================================================================
   OmniEnglish AI V11 — Permanent Left Sidebar Router (7 Deep Workspaces),
   Mobile 5-Tab Bottom Nav, Spotlight ⌘K & Click-Any-Word Dictionary
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, renderLucide, updateTopbarProfile } = window.OmniUI;

  const QUICK_JUMP_MODULES = [
    { title: 'Mầm non & K12 (Global Success 1–12)', desc: 'Phonics trẻ em, Tiếng Anh Lớp 1–12 & Đề THPTQG', view: 'k12', kw: 'mam non k12 lop 1 12 global success thpt' },
    { title: 'AI Sửa Câu & Bắt Lỗi Red-Pen (Groq)', desc: 'Bắt lỗi & nâng cấp Band 8.0+', view: 'ai-clinic', kw: 'ai polish upgrade red pen groq' },
    { title: 'Luyện Video YouTube (2,950+)', desc: 'Dictation, Điền từ, Shadowing đồng bộ từng giây + IPA', view: 'youtube', kw: 'youtube video dictation shadowing' },
    { title: 'Phát âm 44 Âm IPA & Khẩu Hình', desc: '44 âm chuẩn bản xứ + Minimal Pairs + Video', view: 'ipa', kw: 'ipa phonics pronunciation' },
    { title: 'Nghe Nhạc US-UK & Karaoke Song Ngữ', desc: '82 bài hát nổi tiếng + Lyrics đồng bộ + Điền từ', view: 'music', kw: 'music song nhac us uk karaoke lyrics' },
    { title: 'Phòng Thi Chuyên Sâu 3 Cấp', desc: 'Cambridge IELTS • ETS TOEIC • Aptis • THPTQG', view: 'exams', kw: 'exam thi ielts toeic aptis school' },
    { title: 'Tài liệu, Đề cương & 60 Chuyên đề Ngữ pháp', desc: 'Bí kíp phòng thi + Ngữ pháp A1–C2 + Lộ trình 120 bài', view: 'study-guides', kw: 'tai lieu de cuong grammar tracks' },
    { title: 'Truyện Gutenberg Song Ngữ (56+)', desc: 'Truyện kinh điển bản gốc + tra từ 1 chạm', view: 'stories', kw: 'truyen gutenberg story' },
    { title: 'Podcast Bản Ngữ RSS Thật (70+)', desc: 'BBC 6 Minute English, VOA, TED, Luke English', view: 'podcasts', kw: 'podcast bbc voa ted' },
    { title: 'Kho Từ Vựng 261k+, Ôn Thẻ & Quét Ảnh', desc: 'Quét ảnh sách + Ôn thẻ thông minh', view: 'vocab', kw: 'vocab srs tinder ocr flashcard' },
    { title: 'Đấu Trường 1v1 Esports', desc: 'Thách đấu tốc độ cùng bạn bè & bảng Tug-of-War', view: 'battle', kw: 'battle 1v1 arena' },
    { title: 'Lớp Học Trực Tuyến & Điểm Danh', desc: 'Mã QR tham gia lớp, chấm bài .docx/.pdf & Sổ tay', view: 'classroom', kw: 'classroom social lms analytics' },
    { title: 'Gói Thành Viên Zopalish', desc: 'Free Starter • Zopalish Pro • ProMax VietQR', view: 'pricing', kw: 'pricing plan pro promax vietqr' },
  ].filter(item => window.MONETIZATION_ENABLED || item.view !== "pricing");

  let spotlightTimer = null;
  let spotlightItems = [];
  let spotlightSelectedIdx = 0;
  let activeLookupWord = null;

  function applySfxState() {
    const muted = window.OmniSFX ? window.OmniSFX.isMuted() : window.OmniState.sfxMuted;
    window.OmniState.sfxMuted = muted;
    const icon = document.getElementById('sfx-icon');
    if (icon) {
      icon.setAttribute('data-lucide', muted ? 'volume-x' : 'volume-2');
      icon.classList.toggle('text-rose-500', muted);
      icon.classList.toggle('text-emerald-500', !muted);
    }
    renderLucide();
  }

  function updateMobileBottomNav(wsId) {
    let activeMob = 'home';
    if (wsId === 'overview' || wsId === 'ai-clinic') activeMob = 'home';
    else if (wsId === 'immersion' || wsId === 'vocab') activeMob = 'learn';
    else if (wsId === 'media-ipa' || wsId === 'music') activeMob = 'video';
    else if (wsId === 'exams') activeMob = 'exam';
    else if (wsId === 'social') activeMob = 'me';

    document.querySelectorAll('.mobile-tab-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.mobtab === activeMob);
    });
  }

  function syncSidebarActivePill() {
    window.OmniRouter?.syncSidebarActivePill?.();
  }

  async function navigateTo(view, subArg = null) {
    if (window.OmniRouter?.go) {
      return window.OmniRouter.go(view, subArg);
    }
  }

  function closeMobileSheet() {
    const m = document.getElementById('mobile-sheet-modal');
    if (m) { m.classList.add('hidden'); m.classList.remove('flex'); }
  }

  function openMobileSheet(kind) {
    const m = document.getElementById('mobile-sheet-modal');
    const box = document.getElementById('mobile-sheet-box');
    if (!m || !box) return;

    const learnItems = [
      { view: 'k12', icon: 'graduation-cap', color: 'text-amber-500', title: 'Mầm non & K12 (Global Success)', sub: 'Phonics + Lớp 1–12 + THPTQG' },
      { view: 'music', icon: 'music', color: 'text-fuchsia-500', title: 'Nghe Nhạc US-UK (82 bài)', sub: 'Karaoke song ngữ + Điền từ' },
      { view: 'ai-clinic', icon: 'wand-2', color: 'text-indigo-500', title: 'AI Sửa Câu & Bắt Lỗi', sub: 'Groq Red-Pen + Nâng Band' },
      { view: 'ipa', icon: 'audio-waveform', color: 'text-cyan-500', title: '44 Âm IPA & Video Khẩu Hình', sub: 'Tương tác + Minimal Pairs' },
      { view: 'study-guides', icon: 'file-text', color: 'text-indigo-600', title: 'Tài liệu, Ngữ pháp & 120 Bài', sub: 'Đề cương IELTS/TOEIC/THPTQG' },
      { view: 'stories', icon: 'book-open', color: 'text-violet-500', title: 'Truyện song ngữ Gutenberg', sub: '56 Truyện + Tra từ 1 chạm' },
      { view: 'podcasts', icon: 'mic', color: 'text-sky-500', title: 'Podcast Bản Ngữ RSS', sub: 'BBC 6 Min, VOA, TED, Luke' },
      { view: 'vocab', icon: 'layers', color: 'text-emerald-500', title: 'Kho từ vựng 261k & Quét ảnh', sub: 'Ôn thẻ thông minh + Quét Camera' },
    ];

    const meItems = [
      { action: 'auth', icon: 'user-circle', color: 'text-emerald-500', title: 'Tài khoản & Đồng bộ Cloud', sub: 'Đăng nhập Email / Google' },
      { view: 'battle', icon: 'swords', color: 'text-rose-500', title: 'Đấu 1v1 Esports', sub: 'Thách đấu tốc độ & Tug-of-War' },
      { view: 'classroom', icon: 'school', color: 'text-indigo-500', title: 'Lớp học & Biểu đồ kỹ năng', sub: 'Mã QR + Nộp bài chống gian lận' },
      { view: 'pricing', icon: 'crown', color: 'text-amber-500', title: 'Gói thành viên', sub: 'Free • Pro • ProMax VietQR' },
    ];

    const items = kind === 'learn' ? learnItems : meItems.filter(item => window.MONETIZATION_ENABLED || item.view !== 'pricing');
    const title = kind === 'learn' ? 'Chọn Phân Hệ Học Tập' : 'Hồ Sơ, Cộng Đồng & Lớp Học';

    box.innerHTML = `
      <div class="flex items-center justify-between">
        <h3 class="text-base font-extrabold text-theme-primary">${title}</h3>
        <button id="mob-sheet-close" class="p-1.5 rounded-lg surface-subtle text-theme-muted"><i data-lucide="x" class="w-4 h-4"></i></button>
      </div>
      <div class="grid grid-cols-1 gap-2">
        ${items.map((it, idx) => `
          <button class="mob-sheet-item w-full p-3 rounded-2xl surface-subtle hover:border-carbon flex items-center gap-3 text-left" data-idx="${idx}">
            <div class="w-9 h-9 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] flex items-center justify-center shrink-0">
              <i data-lucide="${it.icon}" class="w-4 h-4 ${it.color}"></i>
            </div>
            <div class="min-w-0">
              <div class="text-sm font-bold text-theme-primary">${escapeHtml(it.title)}</div>
              <div class="text-[11px] text-theme-muted">${escapeHtml(it.sub)}</div>
            </div>
          </button>
        `).join('')}
      </div>
    `;

    m.classList.remove('hidden');
    m.classList.add('flex');
    document.getElementById('mob-sheet-close')?.addEventListener('click', closeMobileSheet);
    box.querySelectorAll('.mob-sheet-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        const it = items[Number(btn.dataset.idx)];
        closeMobileSheet();
        window.OmniSFX?.play('click');
        if (it.action === 'auth') window.OmniVault?.openAuthModal?.();
        else navigateTo(it.view, it.subArg || null);
      });
    });
    renderLucide();
  }

  async function loadDecksDropdowns() {
    let decks = [];
    try {
      const res = await window.OmniAPI.get('/api/srs/decks');
      decks = res.decks || res || [];
    } catch (_) {
      try { const res = await window.OmniAPI.get('/api/decks'); decks = res.decks || res || []; } catch (__) {}
    }
    window.OmniState.decks = decks;
    ['spotlight-deck-select', 'wp-deck-select'].forEach((id) => {
      const sel = document.getElementById(id);
      if (sel) sel.innerHTML = decks.map((d) => `<option value="${d.id}">${escapeHtml(d.name)}</option>`).join('') || '<option value="1">Bộ thẻ của tôi</option>';
    });
  }

  async function openSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    const inp = document.getElementById('spotlight-input');
    if (!modal || !inp) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    await loadDecksDropdowns();
    inp.focus();
    inp.select();
    runSpotlightSearch(inp.value);
  }

  function closeSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    if (modal) { modal.classList.add('hidden'); modal.classList.remove('flex'); }
  }

  async function runSpotlightSearch(q) {
    const box = document.getElementById('spotlight-results');
    const meta = document.getElementById('spotlight-meta');
    if (!box) return;
    const query = (q || '').trim().toLowerCase();
    const matchedModules = !query
      ? QUICK_JUMP_MODULES.slice(0, 4)
      : QUICK_JUMP_MODULES.filter((m) => m.title.toLowerCase().includes(query) || m.desc.toLowerCase().includes(query) || m.kw.includes(query)).slice(0, 4);

    if (!query) {
      spotlightItems = [];
      renderSpotlightItems(matchedModules);
      if (meta) meta.textContent = 'Nhập từ tiếng Anh để tra cứu nhanh trên 261,470+ mục từ';
      return;
    }

    try {
      const res = await window.OmniAPI.get(`/api/search?q=${encodeURIComponent(query)}&limit=15`);
      spotlightItems = Array.isArray(res) ? res : (res.results || res.items || []);
      spotlightSelectedIdx = 0;
      if (meta) meta.textContent = spotlightItems.length ? `Tìm thấy ${spotlightItems.length} từ cho "${query}"` : `Không tìm thấy "${query}"`;
      renderSpotlightItems(matchedModules);
    } catch (err) {
      box.innerHTML = `<div class="p-4 text-xs text-rose-500">Lỗi tìm kiếm: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderSpotlightItems(matchedModules = []) {
    const box = document.getElementById('spotlight-results');
    if (!box) return;
    const moduleHtml = matchedModules.map((m) => `
      <button class="sp-mod-jump w-full text-left p-2.5 rounded-xl bg-blue-500/5 hover:bg-blue-500/12 border border-blue-500/15 flex items-center justify-between gap-3 mb-1" data-view="${m.view}">
        <div>
          <div class="text-xs sm:text-sm font-bold text-blue-600">↗ Mở nhanh: ${escapeHtml(m.title)}</div>
          <div class="text-[11px] text-theme-muted">${escapeHtml(m.desc)}</div>
        </div>
        <span class="text-[11px] font-mono text-blue-600 shrink-0">Đi tới →</span>
      </button>
    `).join('');

    const wordsHtml = spotlightItems.map((item, idx) => `
      <div class="sp-row p-3 rounded-xl flex items-start justify-between gap-3 ${idx === spotlightSelectedIdx ? 'bg-blue-500/10 border border-blue-500/30' : 'hover:bg-[var(--bg-hover)]'}" data-idx="${idx}">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-sm sm:text-base font-bold text-theme-primary">${escapeHtml(item.word)}</span>
            ${item.syllables ? `<span class="text-xs font-mono text-cyan-600">${escapeHtml(item.syllables)}</span>` : ''}
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B2')}</span>
            <span class="text-xs font-mono text-theme-muted">${escapeHtml(item.ipa_uk || item.ipa_us || '')}</span>
          </div>
          <div class="text-xs font-semibold text-emerald-600 mt-0.5">${escapeHtml(item.meaning_vi || item.meaning_en || item.definition_en || '')}</div>
        </div>
        <div class="flex items-center gap-1 shrink-0">
          <button class="sp-uk-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold" data-idx="${idx}">🇬🇧</button>
          <button class="sp-us-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold" data-idx="${idx}">🇺🇸</button>
          <button class="sp-add-btn px-2.5 py-1.5 rounded-lg bg-carbon text-white text-xs font-medium whitespace-nowrap" data-idx="${idx}">${item.in_srs ? '✓ Đã lưu' : '+ SRS'}</button>
        </div>
      </div>
    `).join('');

    box.innerHTML = moduleHtml + wordsHtml;
    box.querySelectorAll('.sp-mod-jump').forEach((btn) => btn.addEventListener('click', () => { closeSpotlight(); navigateTo(btn.dataset.view); }));
    box.querySelectorAll('.sp-uk-btn').forEach((btn) => btn.addEventListener('click', (e) => { e.stopPropagation(); const it = spotlightItems[Number(btn.dataset.idx)]; if (it) window.OmniTTS.playWordAccent(it.word, 'UK', false); }));
    box.querySelectorAll('.sp-us-btn').forEach((btn) => btn.addEventListener('click', (e) => { e.stopPropagation(); const it = spotlightItems[Number(btn.dataset.idx)]; if (it) window.OmniTTS.playWordAccent(it.word, 'US', false); }));
    box.querySelectorAll('.sp-add-btn').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        const deckId = Number(document.getElementById('spotlight-deck-select')?.value || 1);
        if (!item) return;
        try {
          await window.OmniAPI.post('/api/srs/add', { vocab_id: item.id, word: item.word, deck_id: deckId });
          window.OmniSFX.play('success');
          btn.textContent = '✓ Đã lưu';
          toast(`Đã lưu "${item.word}" vào SRS`, 'success');
        } catch (err) { toast(err.message, 'error'); }
      });
    });
    renderLucide();
  }

  async function openWordPopup(word, anchorEl) {
    const popup = document.getElementById('word-popup');
    if (!popup || !word) return;
    const clean = word.replace(/[^A-Za-z'-]/g, '').trim();
    if (!clean || clean.length < 2) return;
    loadDecksDropdowns();
    popup.classList.remove('hidden');
    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(400, window.innerWidth - 24);
    popup.style.left = `${Math.min(window.innerWidth - popW - 12, Math.max(12, rect.left))}px`;
    popup.style.top = `${rect.bottom + 338 > window.innerHeight ? Math.max(12, rect.top - 320) : rect.bottom + 8}px`;

    document.getElementById('wp-word').textContent = clean;
    document.getElementById('wp-ipa').textContent = 'Đang tra cứu...';
    activeLookupWord = { word: clean };

    try {
      const data = await window.OmniAPI.get(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      activeLookupWord = data;
      document.getElementById('wp-word').textContent = data.word || clean;
      document.getElementById('wp-pos').textContent = data.pos || '';
      const cefrEl = document.getElementById('wp-cefr');
      if (cefrEl) { cefrEl.textContent = data.cefr || 'B2'; cefrEl.className = `badge-cefr ${cefrClass(data.cefr)} whitespace-nowrap`; }
      const sylEl = document.getElementById('wp-syllables');
      if (sylEl) { sylEl.textContent = data.syllables ? `Âm tiết: ${data.syllables}` : ''; sylEl.classList.toggle('hidden', !data.syllables); }
      document.getElementById('wp-ipa').textContent = [data.ipa_uk ? `UK ${data.ipa_uk}` : '', data.ipa_us ? `US ${data.ipa_us}` : ''].filter(Boolean).join(' • ');
      document.getElementById('wp-meaning-vi').textContent = data.meaning_vi || '';
      document.getElementById('wp-def-en').textContent = data.meaning_en || data.definition_en || '';
      const exEl = document.getElementById('wp-example');
      const exText = data.example || data.example_en || '';
      if (exEl) { exEl.textContent = exText ? `"${exText}"` : ''; exEl.classList.toggle('hidden', !exText); }
      renderLucide();
    } catch (err) {
      document.getElementById('wp-ipa').textContent = 'Không tìm thấy trong từ điển';
    }
  }

  function closeWordPopup() {
    document.getElementById('word-popup')?.classList.add('hidden');
  }

  function setupVisualViewportGuard() {
    if (!window.visualViewport) return;
    const nav = document.getElementById('mobile-bottom-nav');
    window.visualViewport.addEventListener('resize', () => {
      if (!nav) return;
      nav.style.display = (window.innerHeight - window.visualViewport.height > 140) ? 'none' : '';
    });
  }

  function registerServiceWorker() {
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
  }

  async function initApp() {
    if (window.OmniSkin) {
      window.OmniSkin.applySkin(localStorage.getItem('omni_skin') || 'editorial-light');
      window.OmniSkin.bindSkinDropdown();
    }
    if (window.OmniVault) {
      await window.OmniVault.initVault();
      window.OmniVault.pollCloudStatus();
      window.OmniRouter?.syncAdminNavVisibility?.();
    }

    window.OmniSocialLMS?.initPresenceSocket?.();
    applySfxState();
    setupVisualViewportGuard();
    registerServiceWorker();

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        navigateTo(btn.dataset.view);
      });
    });

    document.getElementById('btn-collapse-sidebar')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.toggle('collapsed');
      setTimeout(syncSidebarActivePill, 40);
    });
    document.getElementById('btn-mobile-menu')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.add('mobile-open');
      document.getElementById('sidebar-backdrop')?.classList.remove('hidden');
    });
    const closeMobileDrawer = () => {
      document.getElementById('sidebar')?.classList.remove('mobile-open');
      document.getElementById('sidebar-backdrop')?.classList.add('hidden');
    };
    document.getElementById('sidebar-backdrop')?.addEventListener('click', closeMobileDrawer);
    window.addEventListener('resize', () => {
      if (window.innerWidth >= 1024) closeMobileDrawer();
      syncSidebarActivePill();
    });

    document.querySelectorAll('.mobile-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        const tab = btn.dataset.mobtab;
        if (tab === 'home') navigateTo('dashboard');
        else if (tab === 'learn') openMobileSheet('learn');
        else if (tab === 'video') navigateTo('youtube');
        else if (tab === 'exam') navigateTo('exams');
        else if (tab === 'me') openMobileSheet('me');
      });
    });
    document.getElementById('mobile-sheet-modal')?.addEventListener('click', (e) => { if (e.target.id === 'mobile-sheet-modal') closeMobileSheet(); });
    document.getElementById('btn-open-auth')?.addEventListener('click', () => { window.OmniSFX?.play('click'); window.OmniVault?.openAuthModal?.(); });
    document.getElementById('btn-toggle-sfx')?.addEventListener('click', () => { window.OmniSFX?.toggleMute?.(); applySfxState(); });
    document.getElementById('btn-open-spotlight')?.addEventListener('click', openSpotlight);
    document.getElementById('spotlight-modal')?.addEventListener('click', (e) => { if (e.target.id === 'spotlight-modal') closeSpotlight(); });

    const spInput = document.getElementById('spotlight-input');
    spInput?.addEventListener('input', () => { clearTimeout(spotlightTimer); spotlightTimer = setTimeout(() => runSpotlightSearch(spInput.value), 160); });
    spInput?.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' && spotlightItems.length) { e.preventDefault(); spotlightSelectedIdx = (spotlightSelectedIdx + 1) % spotlightItems.length; renderSpotlightItems(); }
      else if (e.key === 'ArrowUp' && spotlightItems.length) { e.preventDefault(); spotlightSelectedIdx = (spotlightSelectedIdx - 1 + spotlightItems.length) % spotlightItems.length; renderSpotlightItems(); }
      else if (e.key === 'Enter' && spotlightItems[spotlightSelectedIdx]) { e.preventDefault(); window.OmniTTS.playWordAccent(spotlightItems[spotlightSelectedIdx].word, 'US', false); }
    });

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (!window.isExamLocked) openSpotlight();
      }
      else if (e.key === 'Escape') {
        closeSpotlight(); closeWordPopup(); closeMobileSheet();
        ['drill-modal', 'auth-modal', 'placement-modal', 'qr-modal', 'ocr-modal'].forEach((mid) => {
          const m = document.getElementById(mid);
          if (m && !m.classList.contains('hidden')) { m.classList.add('hidden'); m.classList.remove('flex'); }
        });
      }
    });

    ['drill-modal', 'auth-modal', 'placement-modal', 'qr-modal', 'ocr-modal'].forEach((mid) => {
      document.getElementById(mid)?.addEventListener('click', (e) => {
        if (e.target.id === mid) { e.target.classList.add('hidden'); e.target.classList.remove('flex'); }
      });
    });

    document.addEventListener('click', (e) => {
      if (window.isExamLocked) return;
      const target = e.target.closest('.word-clickable');
      if (target) { e.stopPropagation(); window.OmniSFX.play('click'); openWordPopup(target.dataset.word || target.textContent, target); return; }
      const popup = document.getElementById('word-popup');
      if (popup && !popup.classList.contains('hidden') && !popup.contains(e.target)) closeWordPopup();
    });

    document.getElementById('wp-close-btn')?.addEventListener('click', closeWordPopup);
    document.getElementById('wp-uk-btn')?.addEventListener('click', () => activeLookupWord?.word && window.OmniTTS.playWordAccent(activeLookupWord.word, 'UK', false));
    document.getElementById('wp-us-btn')?.addEventListener('click', () => activeLookupWord?.word && window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', false));
    document.getElementById('wp-slow-btn')?.addEventListener('click', () => activeLookupWord?.word && window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', true));

    // V4.7 Collapsible sidebar groups + persisted state
    try {
      const collapsedMap = JSON.parse(localStorage.getItem('v47_nav_collapsed') || '{}');
      document.querySelectorAll('.v47-nav-group').forEach((grp) => {
        const gKey = grp.dataset.group;
        if (collapsedMap[gKey]) grp.classList.add('is-collapsed');
        grp.querySelector('[data-toggle-group]')?.addEventListener('click', () => {
          const nextCollapsed = !grp.classList.contains('is-collapsed');
          grp.classList.toggle('is-collapsed', nextCollapsed);
          try {
            const cur = JSON.parse(localStorage.getItem('v47_nav_collapsed') || '{}');
            cur[gKey] = nextCollapsed;
            localStorage.setItem('v47_nav_collapsed', JSON.stringify(cur));
          } catch (_) {}
        });
      });
    } catch (_) {}

    // V4.7 Topbar Global UK/US Accent Toggle
    const accBtn = document.getElementById('topbar-accent-btn');
    const accLbl = document.getElementById('topbar-accent-label');
    const applyPrefAccent = (acc) => {
      const norm = acc === 'US' ? 'US' : 'UK';
      if (window.OmniState) window.OmniState.preferredAccent = norm;
      try { localStorage.setItem('zopa_pref_accent', norm); } catch (_) {}
      if (accLbl) accLbl.textContent = norm;
      window.OmniEditorial?.setCinemaAccent?.(norm);
    };
    applyPrefAccent(localStorage.getItem('zopa_pref_accent') || 'UK');
    accBtn?.addEventListener('click', () => {
      const cur = localStorage.getItem('zopa_pref_accent') || 'UK';
      const next = cur === 'UK' ? 'US' : 'UK';
      applyPrefAccent(next);
      window.OmniSFX?.play?.('click');
      toast(`Đã chuyển giọng mặc định sang ${next === 'UK' ? '🇬🇧 Anh-Anh (UK)' : '🇺🇸 Anh-Mỹ (US)'}`, 'info');
    });
    document.getElementById('wp-save-note-btn')?.addEventListener('click', async () => {
      if (!activeLookupWord?.word) return;
      const content = [activeLookupWord.ipa_uk, activeLookupWord.meaning_vi, activeLookupWord.example || activeLookupWord.example_en].filter(Boolean).join(' • ');
      try {
        const res = await window.OmniAPI.post('/api/notes', { word_or_title: activeLookupWord.word, content: content || 'Từ vựng đã lưu', tags: activeLookupWord.cefr || 'vocab' });
        window.OmniVault?.saveNoteLocal?.(res.note || { word_or_title: activeLookupWord.word, content });
        window.OmniSFX.play('success');
        toast(`Đã lưu "${activeLookupWord.word}" vào Sổ tay!`, 'success');
      } catch (err) { toast(err.message, 'error'); }
    });
    document.getElementById('wp-add-srs-btn')?.addEventListener('click', async () => {
      if (!activeLookupWord) return;
      try {
        await window.OmniAPI.post('/api/srs/add', { vocab_id: activeLookupWord.id || null, word: activeLookupWord.word, deck_id: Number(document.getElementById('wp-deck-select')?.value || 1) });
        window.OmniSFX.play('success');
        toast(`Đã thêm "${activeLookupWord.word}" vào SRS!`, 'success');
      } catch (err) { toast(err.message, 'error'); }
    });

    window.OmniAPI.get('/api/analytics/dashboard').then((dash) => updateTopbarProfile(dash.profile)).catch(() => {});
    window.OmniEditorial?.initEditorialHome?.();
    window.OmniMascot?.init?.();

    const params = new URLSearchParams(window.location.search);
    const importYt = params.get('import_yt');
    const joinClass = params.get('join_class');
    const urlView = params.get('view');
    if (window.OmniExams?.hasActiveLockedSession?.()) {
      await navigateTo('exams');
    } else if (joinClass) {
      window.history.replaceState({}, '', window.location.pathname);
      try {
        await window.OmniAPI.post('/api/lms/classrooms/join', { code: joinClass });
        toast(`Đã tham gia lớp học ${joinClass}!`, 'success');
      } catch (_) {}
      await navigateTo('social', 'lms');
    } else if (importYt) {
      await navigateTo('youtube');
      window.history.replaceState({}, '', window.location.pathname);
      window.OmniYouTube?.importAndOpenUrl?.(importYt);
    } else if (urlView) {
      await navigateTo(urlView);
    } else {
      await navigateTo(localStorage.getItem('omni_active_view') || 'dashboard');
    }
    setTimeout(syncSidebarActivePill, 60);
    renderLucide();
  }

  window.OmniApp = { navigateTo };
  document.addEventListener('DOMContentLoaded', initApp);
})();
