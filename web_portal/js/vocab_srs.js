/* ==========================================================================
   OmniEnglish AI — Vocab SRS (SM-2), 261k+ Browser & Vocab Arena
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  let activeTab = 'srs'; // 'srs' | 'browser' | 'arena'
  let srsChart = null;
  let dueCards = [];
  let dueIndex = 0;
  let isFlipped = false;
  let selectedDeckId = '';
  let browserFilterTag = '';
  let browserFilterCefr = '';
  let browserQuery = '';
  let arenaQuestions = [];
  let arenaIndex = 0;
  let arenaCombo = 1;
  let arenaScore = 0;
  let arenaCorrect = 0;

  async function renderVocabView() {
    const container = document.getElementById('view-vocab');
    if (!container) return;

    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Kho Từ Vựng 261,000+ & SM-2 SRS...</div>`;

    try {
      const [stats, decksRes] = await Promise.all([
        window.OmniAPI.get('/api/vocab/stats'),
        window.OmniAPI.get('/api/decks'),
      ]);

      const decks = Array.isArray(decksRes) ? decksRes : (decksRes.decks || decksRes.items || []);
      window.OmniState.decks = decks;
      if (!selectedDeckId && decks.length) selectedDeckId = String(decks[0].id);

      const srs = stats.srs || stats;
      const learning = Number(srs.learning || 0);
      const reviewing = Number(srs.reviewing || 0);
      const mastered = Number(srs.mastered || 0);
      const totalVocab = Number(stats.total_vocab || stats.total_vocabulary || stats.total_words || 261000);
      const dueCount = Number(srs.due ?? srs.due_today ?? 0);

      container.innerHTML = `
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div class="xl:col-span-7 glass-card p-6 flex flex-col justify-between gap-4">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 mb-2 whitespace-nowrap">
                  <i data-lucide="database" class="w-3.5 h-3.5"></i>
                  <span>${totalVocab.toLocaleString('vi-VN')}+ từ vựng • Âm tiết • Phonics</span>
                </span>
                <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Từ Vựng SRS & Đấu Trường Phản Xạ</h1>
                <p class="text-xs sm:text-sm text-theme-muted mt-1">Thuật toán SM-2 tự động phát âm UK/US khi lật thẻ. Hôm nay có <strong class="text-amber-400">${dueCount} thẻ</strong> đến hạn ôn tập.</p>
              </div>
              <button id="btn-new-deck-toggle" class="px-3.5 py-2 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary flex items-center gap-1.5">
                <i data-lucide="folder-plus" class="w-4 h-4 text-indigo-400"></i>
                <span>+ Tạo bộ thẻ</span>
              </button>
            </div>

            <form id="new-deck-form" class="hidden grid-cols-1 sm:grid-cols-3 gap-2 p-3 rounded-xl surface-subtle">
              <input id="new-deck-name" type="text" required placeholder="Tên bộ thẻ mới (vd: IELTS Task 2)" class="studio-input px-3 py-2 text-xs" />
              <input id="new-deck-desc" type="text" placeholder="Mô tả ngắn..." class="studio-input px-3 py-2 text-xs" />
              <button type="submit" class="btn-primary-gradient px-3 py-2 text-xs">Lưu bộ thẻ</button>
            </form>

            <div class="flex flex-wrap items-center gap-2 pt-1">
              <button class="vocab-tab-btn pill-tab ${activeTab === 'srs' ? 'active' : ''}" data-tab="srs">🧠 Ôn thẻ SM-2 (${dueCount})</button>
              <button class="vocab-tab-btn pill-tab ${activeTab === 'browser' ? 'active' : ''}" data-tab="browser">📚 Kho 261k+ Từ vựng</button>
              <button class="vocab-tab-btn pill-tab ${activeTab === 'arena' ? 'active' : ''}" data-tab="arena">⚡ Đấu trường Từ vựng</button>
            </div>
          </div>

          <div class="xl:col-span-5 glass-card p-5 flex flex-col justify-between">
            <div class="flex items-center justify-between mb-2">
              <h2 class="text-sm font-extrabold text-theme-primary">Tiến độ ghi nhớ SM-2</h2>
              <span class="font-mono text-xs text-theme-muted">Tổng: ${learning + reviewing + mastered} thẻ</span>
            </div>
            <div class="h-36">
              <canvas id="srs-bar-chart"></canvas>
            </div>
          </div>
        </div>

        <div id="vocab-subview"></div>
      `;

      renderSrsChart(learning, reviewing, mastered);
      bindVocabHeaderEvents();
      await renderSubTab();
      renderLucide();
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Vocab SRS: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderSrsChart(learning, reviewing, mastered) {
    const ctx = document.getElementById('srs-bar-chart');
    if (!ctx || typeof Chart === 'undefined') return;
    if (srsChart) srsChart.destroy();
    const isLight = document.documentElement.classList.contains('theme-daylight');
    const tickColor = isLight ? '#475569' : '#94A3B8';

    srsChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: ['Đang học', 'Đang ôn', 'Đã thành thạo'],
        datasets: [{
          label: 'Số thẻ',
          data: [learning, reviewing, mastered],
          backgroundColor: ['rgba(245, 158, 11, 0.75)', 'rgba(99, 102, 241, 0.78)', 'rgba(16, 185, 129, 0.8)'],
          borderRadius: 10,
          barThickness: 32,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: tickColor, font: { weight: '600', size: 11 } } },
          y: { beginAtZero: true, grid: { color: isLight ? 'rgba(15,23,42,0.06)' : 'rgba(255,255,255,0.06)' }, ticks: { color: tickColor, precision: 0 } },
        },
      },
    });
  }

  function bindVocabHeaderEvents() {
    document.querySelectorAll('.vocab-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        activeTab = btn.dataset.tab;
        document.querySelectorAll('.vocab-tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        renderSubTab();
      });
    });

    document.getElementById('btn-new-deck-toggle')?.addEventListener('click', () => {
      const form = document.getElementById('new-deck-form');
      if (form) {
        form.classList.toggle('hidden');
        form.classList.toggle('grid');
      }
    });

    document.getElementById('new-deck-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('new-deck-name')?.value?.trim();
      const description = document.getElementById('new-deck-desc')?.value?.trim() || '';
      if (!name) return;
      try {
        await window.OmniAPI.post('/api/decks', { name, description });
        window.OmniSFX.play('success');
        toast(`Đã tạo bộ thẻ "${name}"`, 'success');
        renderVocabView();
      } catch (err) {
        toast(`Lỗi tạo bộ thẻ: ${err.message}`, 'error');
      }
    });
  }

  async function renderSubTab() {
    if (activeTab === 'srs') return renderSrsFlashcards();
    if (activeTab === 'browser') return renderVocabBrowser();
    return renderVocabArena();
  }

  /* ---------------- Tab 1: 3D Spring-Flip SM-2 Flashcards ---------------- */
  async function renderSrsFlashcards() {
    const host = document.getElementById('vocab-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải thẻ đến hạn ôn...</div>`;

    try {
      const queryDeck = selectedDeckId ? `?deck_id=${encodeURIComponent(selectedDeckId)}` : '';
      const res = await window.OmniAPI.get(`/api/srs/due${queryDeck}`);
      dueCards = Array.isArray(res) ? res : (res.cards || res.items || []);
      dueIndex = 0;
      isFlipped = false;

      const decks = window.OmniState.decks || [];
      const deckBar = `
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold text-theme-secondary">Bộ thẻ:</span>
            <select id="srs-deck-filter" class="studio-input px-3 py-1.5 text-xs">
              <option value="">Tất cả bộ thẻ</option>
              ${decks.map((d) => `<option value="${d.id}" ${String(d.id) === String(selectedDeckId) ? 'selected' : ''}>${escapeHtml(d.name)}</option>`).join('')}
            </select>
          </div>
          <span class="text-xs font-mono text-theme-muted">Phím tắt: <kbd class="px-1.5 py-0.5 rounded surface-subtle">Space</kbd> lật thẻ • <kbd class="px-1.5 py-0.5 rounded surface-subtle">1 / 3 / 4 / 5</kbd></span>
        </div>
      `;

      if (!dueCards.length) {
        host.innerHTML = `
          <div class="glass-card p-8 text-center space-y-4">
            ${deckBar}
            <div class="text-4xl">🎉</div>
            <h3 class="text-lg font-extrabold text-theme-primary">Tuyệt vời! Bạn đã hoàn thành hết thẻ đến hạn hôm nay.</h3>
            <p class="text-xs sm:text-sm text-theme-muted">Hãy chuyển sang tab <strong>Kho 261k+ Từ vựng</strong> để thêm từ mới hoặc thử sức tại <strong>Đấu trường Từ vựng</strong>.</p>
          </div>
        `;
        bindDeckSelect();
        return;
      }

      drawActiveFlashcard(host, deckBar);
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải thẻ SM-2: ${escapeHtml(err.message)}</div>`;
    }
  }

  function bindDeckSelect() {
    document.getElementById('srs-deck-filter')?.addEventListener('change', (e) => {
      selectedDeckId = e.target.value;
      renderSrsFlashcards();
    });
  }

  function flipFlashcard(card) {
    isFlipped = !isFlipped;
    window.OmniSFX.play('flip');
    document.getElementById('srs-card-inner')?.classList.toggle('is-flipped', isFlipped);
    if (isFlipped && card?.word) {
      window.OmniTTS.playWordAccent(card.word, 'UK', false);
    }
  }

  function drawActiveFlashcard(host, deckBarHtml) {
    const card = dueCards[dueIndex];
    if (!card) {
      renderSrsFlashcards();
      return;
    }
    const cardId = card.card_id || card.id;

    host.innerHTML = `
      <div class="glass-card p-6 max-w-3xl mx-auto space-y-5">
        ${deckBarHtml || ''}

        <div class="flex items-center justify-between text-xs font-mono text-theme-muted">
          <span>Thẻ ${dueIndex + 1} / ${dueCards.length}</span>
          <span>Ease: ${Number(card.ease_factor || 2.5).toFixed(2)} • Interval: ${card.interval || 0} ngày</span>
        </div>

        <div class="flashcard-scene cursor-pointer" id="srs-card-scene">
          <div class="flashcard-inner ${isFlipped ? 'is-flipped' : ''}" id="srs-card-inner">
            <!-- Front -->
            <div class="flashcard-face glass-card border border-[var(--border-strong)] text-center space-y-3">
              <div class="flex items-center gap-2">
                <span class="badge-cefr ${cefrClass(card.cefr)}">${escapeHtml(card.cefr || 'B2')}</span>
                <span class="text-xs font-mono text-indigo-400">${escapeHtml(card.pos || '')}</span>
              </div>
              <div class="text-3xl sm:text-4xl font-extrabold text-theme-primary tracking-tight">${escapeHtml(card.word)}</div>
              ${card.syllables ? `<div class="text-xs font-mono font-bold text-cyan-400">${escapeHtml(card.syllables)}</div>` : ''}
              <div class="flex flex-wrap items-center justify-center gap-2 text-xs font-mono text-theme-muted">
                <span>${escapeHtml(card.ipa_uk || card.ipa_us || '')}</span>
                <button type="button" id="srs-uk-btn" class="px-2.5 py-1 rounded-full surface-subtle text-theme-primary hover:border-indigo-400/50 font-sans font-bold">🇬🇧 UK</button>
                <button type="button" id="srs-us-btn" class="px-2.5 py-1 rounded-full surface-subtle text-theme-primary hover:border-indigo-400/50 font-sans font-bold">🇺🇸 US</button>
                <button type="button" id="srs-slow-btn" class="px-2.5 py-1 rounded-full bg-cyan-500/15 text-cyan-400 font-sans font-bold">🐢 Chậm</button>
              </div>
              <div class="text-xs text-theme-muted pt-2">Bấm thẻ hoặc nhấn Space để xem nghĩa & tự động nghe UK/US</div>
            </div>

            <!-- Back -->
            <div class="flashcard-face flashcard-back glass-card border border-emerald-500/35 text-center space-y-3">
              <div class="text-xl sm:text-2xl font-extrabold text-emerald-400">${escapeHtml(card.meaning_vi || card.meaning_en || card.definition_en || 'Xem định nghĩa')}</div>
              ${card.phonics_breakdown ? `<div class="text-xs font-mono text-indigo-300">${escapeHtml(card.phonics_breakdown)}</div>` : ''}
              <div class="text-xs sm:text-sm text-theme-secondary max-w-lg leading-relaxed">${escapeHtml(card.meaning_en || card.definition_en || '')}</div>
              ${(card.example || card.example_en) ? `<div class="p-3 rounded-xl surface-subtle text-xs italic text-theme-muted max-w-lg">"${escapeHtml(card.example || card.example_en)}"</div>` : ''}
            </div>
          </div>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <button class="srs-rate-btn p-3 rounded-xl border border-rose-500/35 bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 text-xs font-bold transition" data-q="1">
            <div>1 • Quên</div>
            <div class="text-[10px] opacity-80 mt-0.5">Ôn lại ngay</div>
          </button>
          <button class="srs-rate-btn p-3 rounded-xl border border-amber-500/35 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 text-xs font-bold transition" data-q="3">
            <div>3 • Khó</div>
            <div class="text-[10px] opacity-80 mt-0.5">Nhắc sớm</div>
          </button>
          <button class="srs-rate-btn p-3 rounded-xl border border-indigo-500/35 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 text-xs font-bold transition" data-q="4">
            <div>4 • Nhớ tốt</div>
            <div class="text-[10px] opacity-80 mt-0.5">Chuẩn SM-2</div>
          </button>
          <button class="srs-rate-btn p-3 rounded-xl border border-emerald-500/35 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 text-xs font-bold transition" data-q="5">
            <div>5 • Quá dễ</div>
            <div class="text-[10px] opacity-80 mt-0.5">Giãn lịch xa</div>
          </button>
        </div>
      </div>
    `;

    bindDeckSelect();

    document.getElementById('srs-uk-btn')?.addEventListener('click', (e) => {
      e.stopPropagation();
      window.OmniTTS.playWordAccent(card.word, 'UK', false);
    });
    document.getElementById('srs-us-btn')?.addEventListener('click', (e) => {
      e.stopPropagation();
      window.OmniTTS.playWordAccent(card.word, 'US', false);
    });
    document.getElementById('srs-slow-btn')?.addEventListener('click', (e) => {
      e.stopPropagation();
      window.OmniTTS.playWordAccent(card.word, 'US', true);
    });

    document.getElementById('srs-card-scene')?.addEventListener('click', () => flipFlashcard(card));

    host.querySelectorAll('.srs-rate-btn').forEach((btn) => {
      btn.addEventListener('click', () => submitSrsReview(cardId, Number(btn.dataset.q), deckBarHtml));
    });

    renderLucide();
  }

  async function submitSrsReview(cardId, quality, deckBarHtml) {
    try {
      await window.OmniAPI.post('/api/srs/review', { card_id: cardId, quality });
      window.OmniSFX.play(quality >= 4 ? 'success' : 'click');
      dueIndex++;
      isFlipped = false;
      const host = document.getElementById('vocab-subview');
      if (dueIndex >= dueCards.length) {
        confetti();
        toast('Hoàn thành lượt ôn thẻ SM-2! +XP', 'success');
        renderVocabView();
      } else if (host) {
        drawActiveFlashcard(host, deckBarHtml);
      }
    } catch (err) {
      toast(`Lỗi lưu đánh giá SM-2: ${err.message}`, 'error');
    }
  }

  document.addEventListener('keydown', (e) => {
    if (window.OmniState.activeView !== 'vocab' || activeTab !== 'srs') return;
    const tag = (e.target?.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
    if (!dueCards.length || dueIndex >= dueCards.length) return;

    if (e.code === 'Space') {
      e.preventDefault();
      flipFlashcard(dueCards[dueIndex]);
    } else if (['1', '3', '4', '5'].includes(e.key)) {
      const card = dueCards[dueIndex];
      if (card) submitSrsReview(card.card_id || card.id, Number(e.key), '');
    }
  });

  /* ---------------- Tab 2: 261k+ Filterable Vocab Browser ---------------- */
  async function renderVocabBrowser() {
    const host = document.getElementById('vocab-subview');
    if (!host) return;

    const tags = [
      { label: 'Tất cả', val: '' },
      { label: '#ielts', val: '#ielts' },
      { label: '#toeic', val: '#toeic' },
      { label: '#oxford', val: '#oxford' },
      { label: '#idioms', val: '#idioms' },
    ];
    const cefrs = ['', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

    host.innerHTML = `
      <div class="glass-card p-5 space-y-4">
        <div class="flex flex-col md:flex-row gap-3">
          <div class="relative flex-1">
            <input id="vb-search-input" type="text" value="${escapeHtml(browserQuery)}" placeholder="Tìm kiếm trong 261,000+ từ (tiếng Anh, nghĩa Việt, âm tiết)..." class="studio-input w-full pl-10 pr-4 py-2.5 text-sm" />
            <i data-lucide="search" class="w-4 h-4 text-theme-muted absolute left-3.5 top-3"></i>
          </div>
          <select id="vb-deck-select" class="studio-input px-3 py-2 text-xs font-semibold">
            ${(window.OmniState.decks || []).map((d) => `<option value="${d.id}" ${String(d.id) === String(selectedDeckId) ? 'selected' : ''}>Lưu vào: ${escapeHtml(d.name)}</option>`).join('')}
          </select>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          ${tags.map((t) => `<button class="vb-tag-pill pill-tab ${browserFilterTag === t.val ? 'active' : ''}" data-tag="${escapeHtml(t.val)}">${escapeHtml(t.label)}</button>`).join('')}
          <span class="opacity-30">|</span>
          ${cefrs.map((c) => `<button class="vb-cefr-pill pill-tab ${browserFilterCefr === c ? 'active' : ''}" data-cefr="${escapeHtml(c)}">${c || 'Mọi CEFR'}</button>`).join('')}
        </div>

        <div id="vb-results-grid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3"></div>
      </div>
    `;

    const fetchResults = async () => {
      const grid = document.getElementById('vb-results-grid');
      if (!grid) return;
      grid.innerHTML = `<div class="col-span-full py-6 text-center text-xs text-theme-muted">Đang tìm kiếm FTS5...</div>`;
      try {
        const params = new URLSearchParams();
        if (browserQuery) params.set('q', browserQuery);
        if (browserFilterTag) params.set('tag', browserFilterTag);
        if (browserFilterCefr) params.set('cefr', browserFilterCefr);
        params.set('limit', '36');
        const res = await window.OmniAPI.get(`/api/search?${params.toString()}`);
        const items = Array.isArray(res) ? res : (res.results || res.items || []);

        if (!items.length) {
          grid.innerHTML = `<div class="col-span-full py-8 text-center text-xs text-theme-muted">Không tìm thấy từ phù hợp. Hãy thử từ khóa khác.</div>`;
          return;
        }

        grid.innerHTML = items.map((w) => `
          <div class="p-4 rounded-xl surface-subtle border border-[var(--border-glass)] hover:border-[var(--border-accent)] flex flex-col justify-between gap-2.5 transition">
            <div>
              <div class="flex items-start justify-between gap-2">
                <div>
                  <span class="text-base font-extrabold text-theme-primary">${escapeHtml(w.word)}</span>
                  <span class="text-xs font-mono text-indigo-400 ml-1">${escapeHtml(w.pos || '')}</span>
                </div>
                <span class="badge-cefr ${cefrClass(w.cefr)}">${escapeHtml(w.cefr || 'B2')}</span>
              </div>
              <div class="flex flex-wrap items-center gap-2 mt-0.5 text-xs font-mono">
                <span class="text-theme-muted">${escapeHtml(w.ipa_uk || w.ipa_us || '')}</span>
                ${w.syllables ? `<span class="text-cyan-400 font-bold">${escapeHtml(w.syllables)}</span>` : ''}
              </div>
              ${w.phonics_breakdown ? `<div class="text-[11px] font-mono text-indigo-300 mt-0.5 truncate">${escapeHtml(w.phonics_breakdown)}</div>` : ''}
              <div class="text-xs font-semibold text-emerald-400 mt-1.5">${escapeHtml(w.meaning_vi || w.meaning_en || w.definition_en || '')}</div>
              ${(w.meaning_en || w.definition_en) && w.meaning_vi ? `<div class="text-[11px] text-theme-muted mt-1 line-clamp-2">${escapeHtml(w.meaning_en || w.definition_en)}</div>` : ''}
            </div>

            <div class="flex items-center justify-between pt-2 border-t border-[var(--border-glass)] gap-1">
              <div class="flex items-center gap-1">
                <button class="vb-uk-btn px-2 py-0.5 rounded-md surface-subtle text-[11px] font-bold hover:border-indigo-400" data-word="${escapeHtml(w.word)}">🇬🇧</button>
                <button class="vb-us-btn px-2 py-0.5 rounded-md surface-subtle text-[11px] font-bold hover:border-indigo-400" data-word="${escapeHtml(w.word)}">🇺🇸</button>
                <button class="vb-slow-btn px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-400 text-[11px] font-bold" data-word="${escapeHtml(w.word)}">🐢</button>
              </div>
              <button class="vb-add-btn px-2.5 py-1 rounded-lg bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 hover:bg-indigo-500/30 text-xs font-bold whitespace-nowrap" data-id="${w.id}" data-word="${escapeHtml(w.word)}">
                + SRS
              </button>
            </div>
          </div>
        `).join('');

        grid.querySelectorAll('.vb-uk-btn').forEach((btn) => {
          btn.addEventListener('click', () => window.OmniTTS.playWordAccent(btn.dataset.word, 'UK', false));
        });
        grid.querySelectorAll('.vb-us-btn').forEach((btn) => {
          btn.addEventListener('click', () => window.OmniTTS.playWordAccent(btn.dataset.word, 'US', false));
        });
        grid.querySelectorAll('.vb-slow-btn').forEach((btn) => {
          btn.addEventListener('click', () => window.OmniTTS.playWordAccent(btn.dataset.word, 'US', true));
        });
        grid.querySelectorAll('.vb-add-btn').forEach((btn) => {
          btn.addEventListener('click', async () => {
            const deckId = Number(document.getElementById('vb-deck-select')?.value || selectedDeckId || 1);
            try {
              await window.OmniAPI.post('/api/srs/add', { vocab_id: Number(btn.dataset.id), word: btn.dataset.word, deck_id: deckId });
              window.OmniSFX.play('success');
              btn.textContent = '✓ Đã thêm';
              btn.disabled = true;
              toast(`Đã thêm "${btn.dataset.word}" vào bộ thẻ SRS`, 'success');
            } catch (err) {
              toast(err.message, 'warning');
            }
          });
        });

        renderLucide();
      } catch (err) {
        grid.innerHTML = `<div class="col-span-full text-rose-400 text-xs">Lỗi tìm kiếm: ${escapeHtml(err.message)}</div>`;
      }
    };

    let debounceTimer = null;
    document.getElementById('vb-search-input')?.addEventListener('input', (e) => {
      browserQuery = e.target.value.trim();
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(fetchResults, 180);
    });
    document.getElementById('vb-deck-select')?.addEventListener('change', (e) => {
      selectedDeckId = e.target.value;
    });
    host.querySelectorAll('.vb-tag-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        browserFilterTag = btn.dataset.tag;
        host.querySelectorAll('.vb-tag-pill').forEach((b) => b.classList.toggle('active', b === btn));
        fetchResults();
      });
    });
    host.querySelectorAll('.vb-cefr-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        browserFilterCefr = btn.dataset.cefr;
        host.querySelectorAll('.vb-cefr-pill').forEach((b) => b.classList.toggle('active', b === btn));
        fetchResults();
      });
    });

    fetchResults();
    renderLucide();
  }

  /* ---------------- Tab 3: Vocab Arena Quiz (x1–x4 Combo + Confetti) ---------------- */
  async function renderVocabArena() {
    const host = document.getElementById('vocab-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang chuẩn bị Đấu trường Từ vựng...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/vocab/arena');
      arenaQuestions = Array.isArray(res) ? res : (res.questions || res.items || []);
      arenaIndex = 0;
      arenaCombo = 1;
      arenaScore = 0;
      arenaCorrect = 0;

      if (!arenaQuestions.length) {
        host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Chưa đủ dữ liệu câu hỏi cho Đấu trường.</div>`;
        return;
      }
      drawArenaQuestion(host);
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Đấu trường: ${escapeHtml(err.message)}</div>`;
    }
  }

  function drawArenaQuestion(host) {
    if (arenaIndex >= arenaQuestions.length) {
      confetti();
      window.OmniSFX.play('levelup');
      window.OmniAPI.post('/api/study/log', { skill: 'vocab_arena', minutes_spent: 3, cards_reviewed: arenaQuestions.length, xp_earned: arenaScore }).catch(() => {});
      host.innerHTML = `
        <div class="glass-card p-8 max-w-xl mx-auto text-center space-y-4">
          <div class="text-4xl">🏆</div>
          <h3 class="text-2xl font-extrabold text-theme-primary">Tổng kết Đấu trường Từ vựng</h3>
          <div class="grid grid-cols-2 gap-3 max-w-xs mx-auto pt-2">
            <div class="p-3 rounded-xl surface-subtle">
              <div class="text-xs text-theme-muted">Độ chính xác</div>
              <div class="text-xl font-extrabold text-emerald-400 font-mono">${arenaCorrect}/${arenaQuestions.length}</div>
            </div>
            <div class="p-3 rounded-xl surface-subtle">
              <div class="text-xs text-theme-muted">Điểm Combo</div>
              <div class="text-xl font-extrabold text-amber-400 font-mono">+${arenaScore} XP</div>
            </div>
          </div>
          <button id="arena-restart-btn" class="btn-primary-gradient px-6 py-2.5 text-sm">Chơi lượt mới</button>
        </div>
      `;
      document.getElementById('arena-restart-btn')?.addEventListener('click', renderVocabArena);
      return;
    }

    const q = arenaQuestions[arenaIndex];
    const choices = q.options || q.choices || [];
    const correctVal = q.answer ?? q.correct_option ?? q.correct_index;

    host.innerHTML = `
      <div class="glass-card p-6 max-w-2xl mx-auto space-y-5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-mono text-theme-muted">Câu ${arenaIndex + 1} / ${arenaQuestions.length}</span>
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-400 font-mono text-xs font-extrabold">Combo x${arenaCombo}</span>
            <span class="px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-400 font-mono text-xs font-extrabold">${arenaScore} XP</span>
          </div>
        </div>

        <div class="p-6 rounded-2xl surface-subtle text-center space-y-2">
          <div class="text-xs uppercase font-bold tracking-wider text-theme-muted">Chọn nghĩa hoặc từ đồng nghĩa chính xác</div>
          <div class="text-2xl sm:text-3xl font-extrabold text-theme-primary">${escapeHtml(q.prompt || q.word || q.question)}</div>
          ${q.ipa ? `<div class="text-xs font-mono text-theme-muted">${escapeHtml(q.ipa)}</div>` : ''}
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" id="arena-options">
          ${choices.map((opt, idx) => `
            <button class="arena-opt-btn p-4 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-left text-sm font-semibold text-theme-primary transition" data-idx="${idx}" data-val="${escapeHtml(opt)}">
              <span class="font-mono text-xs text-indigo-400 mr-2">${String.fromCharCode(65 + idx)}.</span>
              <span>${escapeHtml(opt)}</span>
            </button>
          `).join('')}
        </div>
      </div>
    `;

    let locked = false;
    host.querySelectorAll('.arena-opt-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (locked) return;
        locked = true;
        const idx = Number(btn.dataset.idx);
        const val = btn.dataset.val;
        const isCorrect = (typeof correctVal === 'number') ? (idx === correctVal) : (val === String(correctVal));

        if (isCorrect) {
          btn.classList.add('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-300');
          window.OmniSFX.combo(arenaCombo);
          arenaScore += 10 * arenaCombo;
          arenaCombo = Math.min(4, arenaCombo + 1);
          arenaCorrect++;
        } else {
          btn.classList.add('border-rose-500', 'bg-rose-500/20', 'text-rose-300');
          window.OmniSFX.thud();
          arenaCombo = 1;
        }
        setTimeout(() => {
          arenaIndex++;
          drawArenaQuestion(host);
        }, 650);
      });
    });
  }

  window.OmniVocab = { renderVocabView };
})();
