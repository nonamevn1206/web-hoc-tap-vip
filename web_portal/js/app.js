/* ==========================================================================
   OmniEnglish AI V9.0 — App Shell, 10-View Router, Mobile 5-Tab Nav,
   VisualViewport Soft-Keyboard Guard, SW Registration & Spotlight Search
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, renderLucide, updateTopbarProfile } = window.OmniUI;

  const QUICK_JUMP_MODULES = [
    { title: 'AI Band 8.0+ Upgrade Studio', desc: 'Nâng cấp câu & đoạn văn lên chuẩn IELTS 8.0+', view: 'dashboard', kw: 'ai polish upgrade band 8 writing' },
    { title: '44 Âm IPA, Video Khẩu Hình & Spelling Bee', desc: 'Sơ đồ SVG + Video YouTube + Micro', view: 'ipa', kw: 'ipa phonics spelling video mouth' },
    { title: 'Từ Vựng 261k+, Vuốt Tinder SRS & Camera OCR', desc: 'Ôn thẻ thông minh + Quét ảnh sách', view: 'vocab', kw: 'vocab srs tinder ocr camera flashcard' },
    { title: 'YouTube AI Studio (1,500+ Video)', desc: 'Chép chính tả LCS & AI Shadowing 3–6 giây', view: 'youtube', kw: 'youtube video dictation shadowing' },
    { title: 'Truyện Song Ngữ (80+) & Podcast Tom & Anna (100+)', desc: 'Tắm ngôn ngữ đọc truyện, podcast 2 giọng, reels nhạc', view: 'immersion', kw: 'truyen story podcast tom anna reels nhac music' },
    { title: 'Ngữ Pháp A1–C2 (60+ Chuyên đề)', desc: 'Công thức, bẫy thi & quiz tức thì', view: 'grammar', kw: 'grammar ngu phap a1 b2 c1 c2' },
    { title: 'Lộ Trình 120 Bài 4 Kỹ Năng', desc: '40 Writing Cloze • 50 Speaking • 30 R&L', view: 'tracks', kw: 'tracks lo trinh 120 writing speaking cloze' },
    { title: 'Phòng Thi CBT (IELTS • TOEIC • Aptis • THPTQG)', desc: 'Split-screen, Highlight, Đếm giờ & Drill điểm yếu', view: 'exams', kw: 'exam thi ielts toeic aptis school thpt' },
    { title: 'Phòng Voice Live, Đấu 1v1, Cộng Đồng & LMS', desc: 'WebSocket Live, Sổ tay & Lớp học Giáo viên', view: 'social', kw: 'social live voice battle lms classroom notes' },
    { title: 'Phân Tích Radar 6 Kỹ Năng & Điểm Yếu', desc: 'Heatmap 90 ngày & Drill sửa lỗi', view: 'analytics', kw: 'analytics radar heatmap weak topics' },
  ];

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
      icon.classList.toggle('text-rose-400', muted);
      icon.classList.toggle('text-emerald-400', !muted);
    }
    renderLucide();
  }

  function updateMobileBottomNav(view) {
    let activeMob = 'home';
    if (view === 'dashboard') activeMob = 'home';
    else if (['ipa', 'vocab', 'grammar', 'tracks', 'immersion'].includes(view)) activeMob = 'learn';
    else if (view === 'youtube') activeMob = 'video';
    else if (view === 'exams') activeMob = 'exam';
    else if (['social', 'analytics'].includes(view)) activeMob = 'me';

    document.querySelectorAll('.mobile-tab-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.mobtab === activeMob);
    });
  }

  async function navigateTo(view, subArg = null) {
    let target = String(view || 'dashboard').toLowerCase();
    if (['ielts', 'toeic', 'aptis', 'school'].includes(target)) {
      subArg = target.toUpperCase();
      target = 'exams';
    }
    const valid = ['dashboard', 'ipa', 'vocab', 'youtube', 'immersion', 'grammar', 'tracks', 'exams', 'social', 'analytics'];
    if (!valid.includes(target)) target = 'dashboard';

    if (target !== 'immersion') window.OmniImmersion?.stopPodcastPlayback?.();
    if (target !== 'social') window.OmniSocialLMS?.cleanupSocialSockets?.();

    window.OmniState.activeView = target;
    localStorage.setItem('omni_active_view', target);

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.view === target);
    });
    updateMobileBottomNav(target);

    document.querySelectorAll('.view-section').forEach((sec) => {
      sec.classList.toggle('hidden', sec.id !== `view-${target}`);
    });

    document.getElementById('sidebar')?.classList.remove('mobile-open');
    document.getElementById('sidebar-backdrop')?.classList.add('hidden');
    closeMobileSheet();

    if (target === 'dashboard' && window.OmniDashboard) await window.OmniDashboard.renderDashboard();
    else if (target === 'ipa' && window.OmniIpaLab) await window.OmniIpaLab.renderIpaLab();
    else if (target === 'vocab' && window.OmniVocab) await window.OmniVocab.renderVocabView();
    else if (target === 'youtube' && window.OmniYouTube) await window.OmniYouTube.renderYouTubeStudio();
    else if (target === 'immersion' && window.OmniImmersion) await window.OmniImmersion.renderImmersionView(subArg);
    else if (target === 'grammar' && window.OmniGrammar) await window.OmniGrammar.renderGrammarView();
    else if (target === 'tracks' && window.OmniTracks) await window.OmniTracks.renderTracksView();
    else if (target === 'exams' && window.OmniExams) await window.OmniExams.renderExamsLobby(subArg || 'ALL');
    else if (target === 'social' && window.OmniSocialLMS) await window.OmniSocialLMS.renderSocialView(subArg);
    else if (target === 'analytics' && window.OmniAnalytics) await window.OmniAnalytics.renderAnalyticsView();
  }

  /* ---------------- Mobile Quick-Sheet ("Học" & "Tôi") ---------------- */
  function closeMobileSheet() {
    const m = document.getElementById('mobile-sheet-modal');
    if (m) {
      m.classList.add('hidden');
      m.classList.remove('flex');
    }
  }

  function openMobileSheet(kind) {
    const m = document.getElementById('mobile-sheet-modal');
    const box = document.getElementById('mobile-sheet-box');
    if (!m || !box) return;

    const learnItems = [
      { view: 'ipa', icon: 'audio-waveform', color: 'text-cyan-400', title: 'IPA 44 Âm & Video', sub: 'Khẩu hình + Spelling Bee' },
      { view: 'vocab', icon: 'layers', color: 'text-emerald-400', title: 'Từ vựng SRS & OCR', sub: 'Vuốt Tinder + Quét Camera' },
      { view: 'immersion', icon: 'headphones', color: 'text-violet-400', title: 'Truyện & Podcast', sub: '80+ Truyện, 100+ Tom & Anna' },
      { view: 'grammar', icon: 'book-open-check', color: 'text-amber-400', title: 'Ngữ pháp A1–C2', sub: '60+ chuyên đề + quiz' },
      { view: 'tracks', icon: 'graduation-cap', color: 'text-indigo-400', title: 'Lộ trình 120 Bài', sub: 'Writing Cloze & Speaking' },
    ];

    const meItems = [
      { action: 'auth', icon: 'user-circle', color: 'text-emerald-400', title: 'Tài khoản & Cloud Sync', sub: 'Đăng nhập / IndexedDB Vault' },
      { view: 'social', subArg: 'live', icon: 'users', color: 'text-cyan-400', title: 'Phòng Live & Đấu 1v1', sub: 'Voice Room & Vocab Battle' },
      { view: 'social', subArg: 'community', icon: 'book-open', color: 'text-amber-400', title: 'Cộng đồng & Sổ tay', sub: 'Chia sẻ mẹo & Ghi chú' },
      { view: 'social', subArg: 'lms', icon: 'school', color: 'text-indigo-400', title: 'Lớp học LMS Giáo viên', sub: 'Nộp bài & Thi chống gian lận' },
      { view: 'analytics', icon: 'line-chart', color: 'text-rose-400', title: 'Phân tích & Điểm yếu', sub: 'Radar 6 kỹ năng + Heatmap' },
    ];

    const items = kind === 'learn' ? learnItems : meItems;
    const title = kind === 'learn' ? 'Chọn Phân Hệ Học Tập' : 'Hồ Sơ, Cộng Đồng & LMS';

    box.innerHTML = `
      <div class="flex items-center justify-between">
        <h3 class="text-base font-extrabold text-theme-primary">${title}</h3>
        <button id="mob-sheet-close" class="p-1.5 rounded-lg surface-subtle text-theme-muted"><i data-lucide="x" class="w-4 h-4"></i></button>
      </div>
      <div class="grid grid-cols-1 gap-2">
        ${items.map((it, idx) => `
          <button class="mob-sheet-item w-full p-3 rounded-2xl surface-subtle hover:border-[var(--border-accent)] flex items-center gap-3 text-left" data-idx="${idx}">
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
        if (it.action === 'auth') {
          window.OmniVault?.openAuthModal?.();
        } else {
          navigateTo(it.view, it.subArg || null);
        }
      });
    });

    renderLucide();
  }

  /* ---------------- Decks Cache for Spotlight & Word Popup ---------------- */
  async function loadDecksDropdowns() {
    try {
      let res;
      try {
        res = await window.OmniAPI.get('/api/srs/decks');
      } catch (_) {
        res = await window.OmniAPI.get('/api/decks');
      }
      const decks = res.decks || res.items || (Array.isArray(res) ? res : []);
      window.OmniState.decks = decks;
      const html = decks.map((d) => `<option value="${d.id}">${escapeHtml(d.name)}</option>`).join('');
      const s1 = document.getElementById('spotlight-deck-select');
      const s2 = document.getElementById('wp-deck-select');
      if (s1 && html) s1.innerHTML = html;
      if (s2 && html) s2.innerHTML = html;
    } catch (_) {}
  }

  /* ---------------- Global ⌘K / Ctrl+K Spotlight Drawer ---------------- */
  function openSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    const input = document.getElementById('spotlight-input');
    if (!modal || !input) return;
    loadDecksDropdowns();
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    input.focus();
    input.select();
    runSpotlightSearch(input.value.trim());
  }

  function closeSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }

  async function runSpotlightSearch(q) {
    const box = document.getElementById('spotlight-results');
    const meta = document.getElementById('spotlight-meta');
    if (!box) return;

    const qLower = q.toLowerCase();
    const matchedModules = qLower
      ? QUICK_JUMP_MODULES.filter((m) => `${m.title} ${m.desc} ${m.kw}`.toLowerCase().includes(qLower)).slice(0, 3)
      : [];

    try {
      let tagParam = '';
      let qParam = q;
      const tagMatch = q.match(/#[a-z0-9_-]+/i);
      if (tagMatch) {
        tagParam = tagMatch[0];
        qParam = q.replace(tagMatch[0], '').trim();
      }
      const params = new URLSearchParams({ q: qParam, tag: tagParam, limit: '18' });
      const res = await window.OmniAPI.get(`/api/search?${params.toString()}`);
      spotlightItems = res.items || res.results || (Array.isArray(res) ? res : []);
      spotlightSelectedIdx = 0;

      if (meta) {
        meta.textContent = `${spotlightItems.length} từ vựng + ${matchedModules.length} lối tắt • ${res.elapsed_ms ?? '<5'}ms (FTS5)`;
      }

      if (!spotlightItems.length && !matchedModules.length) {
        box.innerHTML = `<div class="p-6 text-center text-xs text-theme-muted">Không tìm thấy kết quả. Hãy thử từ tiếng Anh, tên module hoặc tag <code class="font-mono text-indigo-400">#ielts</code>.</div>`;
        return;
      }

      renderSpotlightItems(matchedModules);
    } catch (err) {
      box.innerHTML = `<div class="p-4 text-xs text-rose-400">Lỗi tìm kiếm: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderSpotlightItems(matchedModules = []) {
    const box = document.getElementById('spotlight-results');
    if (!box) return;

    const moduleHtml = matchedModules.map((m) => `
      <button class="sp-mod-jump w-full text-left p-2.5 rounded-xl bg-indigo-500/8 hover:bg-indigo-500/15 border border-indigo-500/20 flex items-center justify-between gap-3 mb-1" data-view="${m.view}">
        <div>
          <div class="text-xs sm:text-sm font-extrabold text-indigo-400">↗ Mở nhanh: ${escapeHtml(m.title)}</div>
          <div class="text-[11px] text-theme-muted">${escapeHtml(m.desc)}</div>
        </div>
        <span class="text-[11px] font-mono text-indigo-400 shrink-0">Đi tới →</span>
      </button>
    `).join('');

    const wordsHtml = spotlightItems.map((item, idx) => `
      <div class="sp-row p-3 rounded-xl flex items-start justify-between gap-3 transition ${idx === spotlightSelectedIdx ? 'bg-indigo-500/12 border border-indigo-500/35' : 'hover:bg-[var(--bg-hover)]'}" data-idx="${idx}">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-sm sm:text-base font-extrabold text-theme-primary">${escapeHtml(item.word)}</span>
            ${item.syllables ? `<span class="text-xs font-mono text-cyan-400">${escapeHtml(item.syllables)}</span>` : ''}
            <span class="text-xs font-mono text-indigo-400">${escapeHtml(item.pos || '')}</span>
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B2')}</span>
            <span class="text-xs font-mono text-theme-muted">${escapeHtml(item.ipa_uk || item.ipa_us || '')}</span>
          </div>
          ${item.phonics_breakdown ? `<div class="text-[11px] font-mono text-indigo-400 mt-0.5">${escapeHtml(item.phonics_breakdown)}</div>` : ''}
          <div class="text-xs font-semibold text-emerald-400 mt-0.5">${escapeHtml(item.meaning_vi || item.meaning_en || item.definition_en || '')}</div>
          ${item.tags ? `<div class="text-[11px] font-mono text-theme-muted mt-0.5 truncate">${escapeHtml(item.tags)}</div>` : ''}
        </div>
        <div class="flex items-center gap-1 shrink-0">
          <button class="sp-uk-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold hover:border-indigo-400/50" data-idx="${idx}" title="Giọng Anh-Anh (UK)">🇬🇧</button>
          <button class="sp-us-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold hover:border-indigo-400/50" data-idx="${idx}" title="Giọng Anh-Mỹ (US)">🇺🇸</button>
          <button class="sp-slow-btn px-2 py-1 rounded-lg bg-cyan-500/15 text-cyan-400 text-[11px] font-bold hover:bg-cyan-500/25" data-idx="${idx}" title="Đọc chậm tách âm tiết">🐢</button>
          <button class="sp-add-btn px-2.5 py-1.5 rounded-lg bg-indigo-500/15 text-indigo-400 border border-indigo-500/35 hover:bg-indigo-500/25 text-xs font-bold whitespace-nowrap" data-idx="${idx}">
            ${item.in_srs ? '✓ Đã lưu' : '+ SRS'}
          </button>
        </div>
      </div>
    `).join('');

    box.innerHTML = moduleHtml + wordsHtml;

    box.querySelectorAll('.sp-mod-jump').forEach((btn) => {
      btn.addEventListener('click', () => {
        closeSpotlight();
        navigateTo(btn.dataset.view);
      });
    });

    box.querySelectorAll('.sp-uk-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'UK', false);
      });
    });

    box.querySelectorAll('.sp-us-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'US', false);
      });
    });

    box.querySelectorAll('.sp-slow-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'US', true);
      });
    });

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
          toast(`Đã lưu "${item.word}" vào bộ thẻ SRS`, 'success');
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    });

    renderLucide();
  }

  /* ---------------- Click-Any-Word Floating Dictionary Popup ---------------- */
  async function openWordPopup(word, anchorEl) {
    const popup = document.getElementById('word-popup');
    if (!popup || !word) return;

    const clean = word.replace(/[^A-Za-z'-]/g, '').trim();
    if (!clean || clean.length < 2) return;

    loadDecksDropdowns();
    popup.classList.remove('hidden');

    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(400, window.innerWidth - 24);
    const left = Math.min(window.innerWidth - popW - 12, Math.max(12, rect.left));
    let top = rect.bottom + 8;
    if (top + 330 > window.innerHeight) {
      top = Math.max(12, rect.top - 320);
    }
    popup.style.left = `${left}px`;
    popup.style.top = `${top}px`;

    document.getElementById('wp-word').textContent = clean;
    document.getElementById('wp-pos').textContent = '...';
    document.getElementById('wp-ipa').textContent = 'Đang tra cứu...';
    const sylEl = document.getElementById('wp-syllables');
    const phEl = document.getElementById('wp-phonics');
    if (sylEl) { sylEl.textContent = ''; sylEl.classList.add('hidden'); }
    if (phEl) { phEl.textContent = ''; phEl.classList.add('hidden'); }
    document.getElementById('wp-meaning-vi').textContent = '';
    document.getElementById('wp-def-en').textContent = '';
    document.getElementById('wp-example').textContent = '';
    document.getElementById('wp-synonyms').innerHTML = '';

    activeLookupWord = { word: clean };

    try {
      const data = await window.OmniAPI.get(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      activeLookupWord = data;
      document.getElementById('wp-word').textContent = data.word || clean;
      document.getElementById('wp-pos').textContent = data.pos || '';

      const cefrEl = document.getElementById('wp-cefr');
      if (cefrEl) {
        cefrEl.textContent = data.cefr || 'B2';
        cefrEl.className = `badge-cefr ${cefrClass(data.cefr)} whitespace-nowrap`;
      }

      if (sylEl && data.syllables) {
        sylEl.textContent = `Âm tiết: ${data.syllables}`;
        sylEl.classList.remove('hidden');
      }
      if (phEl && data.phonics_breakdown) {
        phEl.textContent = `Phonics: ${data.phonics_breakdown}`;
        phEl.classList.remove('hidden');
      }

      const ipaStr = [data.ipa_uk ? `UK ${data.ipa_uk}` : '', data.ipa_us ? `US ${data.ipa_us}` : ''].filter(Boolean).join(' • ');
      document.getElementById('wp-ipa').textContent = ipaStr || data.ipa_uk || data.ipa_us || '';
      document.getElementById('wp-meaning-vi').textContent = data.meaning_vi || 'Chưa có nghĩa tiếng Việt';
      document.getElementById('wp-def-en').textContent = data.meaning_en || data.definition_en || '';

      const exEl = document.getElementById('wp-example');
      const exText = data.example || data.example_en || '';
      if (exEl) {
        exEl.textContent = exText ? `"${exText}"` : '';
        exEl.classList.toggle('hidden', !exText);
      }
      const synsEl = document.getElementById('wp-synonyms');
      if (synsEl) {
        synsEl.innerHTML = (data.synonyms || []).slice(0, 5).map((s) => `<span class="px-2 py-0.5 rounded-full surface-subtle text-[10px] font-mono text-theme-secondary">${escapeHtml(s)}</span>`).join('');
      }
      renderLucide();
    } catch (err) {
      document.getElementById('wp-ipa').textContent = 'Không tìm thấy trong từ điển';
      document.getElementById('wp-def-en').textContent = err.message;
    }
  }

  function closeWordPopup() {
    document.getElementById('word-popup')?.classList.add('hidden');
  }

  /* ---------------- AI Router Settings Modal ---------------- */
  async function openAiModal() {
    const modal = document.getElementById('ai-modal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');

    try {
      const [settingsRes, proofRes] = await Promise.all([
        window.OmniAPI.get('/api/settings'),
        window.OmniAPI.get('/api/db/proof').catch(() => null),
      ]);
      const s = settingsRes.settings || {};
      const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = val || ''; };
      setVal('ai-provider', s.ai_provider || 'offline');
      setVal('ai-ollama-url', s.ollama_url || 'http://localhost:11434');
      setVal('ai-ollama-model', s.ollama_model || 'qwen2.5:3b');
      setVal('ai-cloud-url', s.openai_base_url || 'https://api.groq.com/openai/v1');
      setVal('ai-cloud-model', s.groq_model || s.openrouter_model || s.openai_model || 'llama-3.3-70b-versatile');
      setVal('ai-api-key', '');

      if (proofRes && proofRes.counts) {
        const c = proofRes.counts;
        const proofEl = document.getElementById('db-proof-content');
        if (proofEl) {
          const vocabCnt = c.vocab ?? c.vocabulary ?? 0;
          const videoCnt = c.videos ?? c.youtube_lessons ?? 0;
          const trackCnt = c.skill_tracks ?? 0;
          const ipaCnt = c.ipa_phonemes ?? 44;
          proofEl.innerHTML = `Vocab: <strong>${vocabCnt.toLocaleString('vi-VN')}</strong> • IPA: <strong>${ipaCnt}</strong> • Stories: <strong>${c.storybooks || 0}</strong> • Podcasts: <strong>${c.podcasts || 0}</strong> • Tracks: <strong>${trackCnt}</strong> • YouTube: <strong>${videoCnt}</strong> • Exam Qs: <strong>${c.total_exam_questions || c.exam_sets || 0}</strong>`;
        }
      }
      refreshOllamaModels();
    } catch (err) {
      toast(`Lỗi tải cấu hình AI: ${err.message}`, 'error');
    }
  }

  async function refreshOllamaModels() {
    const url = document.getElementById('ai-ollama-url')?.value?.trim() || 'http://localhost:11434';
    try {
      const res = await window.OmniAPI.get(`/api/ai/ollama-models?url=${encodeURIComponent(url)}`);
      const dl = document.getElementById('ollama-model-list');
      if (dl && Array.isArray(res.models)) {
        dl.innerHTML = res.models.map((m) => `<option value="${escapeHtml(m)}"></option>`).join('');
      }
      if (res.online && res.models?.length) {
        toast(`Đã kết nối Ollama (${res.models.length} models)`, 'success');
      }
    } catch (_) {}
  }

  async function saveAiSettings() {
    const provider = document.getElementById('ai-provider')?.value || 'offline';
    const cloudUrl = document.getElementById('ai-cloud-url')?.value?.trim() || '';
    const cloudModel = document.getElementById('ai-cloud-model')?.value?.trim() || '';
    const apiKey = document.getElementById('ai-api-key')?.value?.trim() || '';

    const payload = {
      ai_provider: provider,
      ollama_url: document.getElementById('ai-ollama-url')?.value?.trim() || 'http://localhost:11434',
      ollama_model: document.getElementById('ai-ollama-model')?.value?.trim() || 'qwen2.5:3b',
      openai_base_url: cloudUrl,
      openai_model: cloudModel,
    };

    if (provider === 'groq') {
      if (apiKey) payload.groq_api_key = apiKey;
      if (cloudModel) payload.groq_model = cloudModel;
    } else if (provider === 'openrouter') {
      if (apiKey) payload.openrouter_api_key = apiKey;
      if (cloudModel) payload.openrouter_model = cloudModel;
    } else if (provider === 'gemini') {
      if (apiKey) payload.gemini_api_key = apiKey;
      if (cloudModel) payload.gemini_model = cloudModel;
    } else if (provider === 'openai') {
      if (apiKey) payload.openai_api_key = apiKey;
    }

    try {
      await window.OmniAPI.post('/api/settings', payload);
      window.OmniSFX.play('success');
      toast('Đã lưu cấu hình AI Router!', 'success');
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    } catch (err) {
      toast(`Lỗi lưu cấu hình: ${err.message}`, 'error');
    }
  }

  /* ---------------- VisualViewport Soft-Keyboard Guard & PWA SW ---------------- */
  function setupVisualViewportGuard() {
    if (!window.visualViewport) return;
    const baseHeight = window.innerHeight;
    const checkKb = () => {
      const vvHeight = window.visualViewport.height;
      const kbOpen = vvHeight < baseHeight * 0.78;
      document.body.classList.toggle('keyboard-open', kbOpen);
    };
    window.visualViewport.addEventListener('resize', checkKb);
  }

  function registerServiceWorker() {
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }
  }

  /* ---------------- Boot & Global Listeners ---------------- */
  async function initApp() {
    window.OmniSkin?.applySkin?.(localStorage.getItem('omni_skin') || 'editorial-light', true);
    window.OmniSkin?.bindSkinDropdown?.();
    window.OmniVault?.initVault?.();
    window.OmniSocialLMS?.initPresenceSocket?.();
    setupVisualViewportGuard();
    registerServiceWorker();
    applySfxState();

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        navigateTo(btn.dataset.view);
      });
    });

    // Mobile 5-tab bar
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

    document.getElementById('mobile-sheet-modal')?.addEventListener('click', (e) => {
      if (e.target.id === 'mobile-sheet-modal') closeMobileSheet();
    });

    document.getElementById('btn-collapse-sidebar')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.toggle('collapsed');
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
    });

    document.getElementById('btn-open-auth')?.addEventListener('click', () => {
      window.OmniSFX?.play('click');
      window.OmniVault?.openAuthModal?.();
    });

    document.getElementById('btn-toggle-sfx')?.addEventListener('click', () => {
      if (window.OmniSFX && typeof window.OmniSFX.toggleMute === 'function') {
        window.OmniSFX.toggleMute();
      }
      applySfxState();
    });

    document.getElementById('btn-open-spotlight')?.addEventListener('click', openSpotlight);
    document.getElementById('spotlight-modal')?.addEventListener('click', (e) => {
      if (e.target.id === 'spotlight-modal') closeSpotlight();
    });
    document.getElementById('spotlight-input')?.addEventListener('input', (e) => {
      clearTimeout(spotlightTimer);
      spotlightTimer = setTimeout(() => runSpotlightSearch(e.target.value.trim()), 120);
    });
    document.getElementById('spotlight-input')?.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' && spotlightItems.length) {
        e.preventDefault();
        spotlightSelectedIdx = (spotlightSelectedIdx + 1) % spotlightItems.length;
        renderSpotlightItems();
      } else if (e.key === 'ArrowUp' && spotlightItems.length) {
        e.preventDefault();
        spotlightSelectedIdx = (spotlightSelectedIdx - 1 + spotlightItems.length) % spotlightItems.length;
        renderSpotlightItems();
      } else if (e.key === 'Enter' && spotlightItems[spotlightSelectedIdx]) {
        e.preventDefault();
        const item = spotlightItems[spotlightSelectedIdx];
        window.OmniTTS.playWordAccent(item.word, 'US', false);
      }
    });

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openSpotlight();
      } else if (e.key === 'Escape') {
        closeSpotlight();
        closeWordPopup();
        closeMobileSheet();
        window.OmniYouTube?.closeModal?.();
        ['drill-modal', 'auth-modal', 'placement-modal', 'qr-modal', 'ocr-modal'].forEach((mid) => {
          const m = document.getElementById(mid);
          if (m && !m.classList.contains('hidden')) {
            m.classList.add('hidden');
            m.classList.remove('flex');
          }
        });
      }
    });

    ['drill-modal', 'auth-modal', 'placement-modal', 'qr-modal', 'ocr-modal'].forEach((mid) => {
      document.getElementById(mid)?.addEventListener('click', (e) => {
        if (e.target.id === mid) {
          e.target.classList.add('hidden');
          e.target.classList.remove('flex');
        }
      });
    });

    document.addEventListener('click', (e) => {
      const target = e.target.closest('.word-clickable');
      if (target) {
        e.stopPropagation();
        window.OmniSFX.play('click');
        openWordPopup(target.dataset.word || target.textContent, target);
        return;
      }
      const popup = document.getElementById('word-popup');
      if (popup && !popup.classList.contains('hidden') && !popup.contains(e.target)) {
        closeWordPopup();
      }
    });

    document.getElementById('wp-close-btn')?.addEventListener('click', closeWordPopup);
    document.getElementById('wp-uk-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'UK', false);
    });
    document.getElementById('wp-us-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', false);
    });
    document.getElementById('wp-slow-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', true);
    });
    document.getElementById('wp-save-note-btn')?.addEventListener('click', async () => {
      if (!activeLookupWord?.word) return;
      const content = [activeLookupWord.ipa_uk, activeLookupWord.meaning_vi, activeLookupWord.example || activeLookupWord.example_en].filter(Boolean).join(' • ');
      try {
        const res = await window.OmniAPI.post('/api/notes', {
          word_or_title: activeLookupWord.word,
          content: content || 'Từ vựng đã lưu từ từ điển',
          tags: activeLookupWord.cefr || 'vocab',
        });
        window.OmniVault?.saveNoteLocal?.(res.note || { word_or_title: activeLookupWord.word, content });
        window.OmniSFX.play('success');
        toast(`Đã lưu "${activeLookupWord.word}" vào Sổ tay!`, 'success');
      } catch (err) {
        toast(`Lỗi lưu sổ tay: ${err.message}`, 'error');
      }
    });
    document.getElementById('wp-add-srs-btn')?.addEventListener('click', async () => {
      if (!activeLookupWord) return;
      const deckId = Number(document.getElementById('wp-deck-select')?.value || 1);
      try {
        await window.OmniAPI.post('/api/srs/add', {
          vocab_id: activeLookupWord.id || null,
          word: activeLookupWord.word,
          deck_id: deckId,
        });
        window.OmniSFX.play('success');
        toast(`Đã thêm "${activeLookupWord.word}" vào bộ thẻ SRS!`, 'success');
      } catch (err) {
        toast(`Lỗi thêm thẻ: ${err.message}`, 'error');
      }
    });

    document.getElementById('btn-open-ai-modal')?.addEventListener('click', openAiModal);
    document.getElementById('btn-close-ai-modal')?.addEventListener('click', () => {
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    });
    document.getElementById('btn-cancel-ai-modal')?.addEventListener('click', () => {
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    });
    document.getElementById('btn-refresh-ollama')?.addEventListener('click', refreshOllamaModels);
    document.getElementById('btn-save-ai-settings')?.addEventListener('click', saveAiSettings);

    window.OmniAPI.get('/api/analytics/dashboard')
      .then((dash) => updateTopbarProfile(dash.profile))
      .catch(() => {});

    // Check URL startup params (?import_yt=... from Android Share Intent, or ?view=...)
    const params = new URLSearchParams(window.location.search);
    const importYt = params.get('import_yt');
    const urlView = params.get('view');

    if (importYt) {
      await navigateTo('youtube');
      window.history.replaceState({}, '', window.location.pathname);
      window.OmniYouTube?.importAndOpenUrl?.(importYt);
    } else if (urlView) {
      await navigateTo(urlView);
    } else {
      await navigateTo(window.OmniState.activeView);
    }

    renderLucide();
  }

  window.OmniApp = { navigateTo };
  document.addEventListener('DOMContentLoaded', initApp);
})();
