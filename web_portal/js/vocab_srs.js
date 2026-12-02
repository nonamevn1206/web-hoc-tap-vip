/* ==========================================================================
   OmniEnglish AI V9.0 — Vocab SRS (Tinder Swipe + SM-2), 261k+ Browser,
   Camera OCR Scanner & Vocab Arena
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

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
  let ocrStream = null;

  async function fetchDecksSafe() {
    try {
      return await window.OmniAPI.get('/api/srs/decks');
    } catch (_) {
      return await window.OmniAPI.get('/api/decks');
    }
  }

  async function createDeckSafe(name, description) {
    try {
      return await window.OmniAPI.post('/api/srs/decks', { name, description });
    } catch (_) {
      return await window.OmniAPI.post('/api/decks', { name, description });
    }
  }

  async function renderVocabView() {
    const container = document.getElementById('view-vocab');
    if (!container) return;

    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Kho Từ Vựng 261,000+ & SM-2 SRS...</div>`;

    try {
      const [stats, decksRes] = await Promise.all([
        window.OmniAPI.get('/api/vocab/stats'),
        fetchDecksSafe().catch(() => ({ decks: [] })),
      ]);

      const decks = Array.isArray(decksRes) ? decksRes : (decksRes.decks || decksRes.items || []);
      window.OmniState.decks = decks;
      if (!selectedDeckId && decks.length) selectedDeckId = String(decks[0].id);

      const srs = stats.srs || stats;
      const learning = Number(srs.learning || 0);
      const reviewing = Number(srs.reviewing || 0);
      const mastered = Number(srs.mastered || 0);
      const totalVocab = Number(stats.total_vocab || stats.total_vocabulary || stats.total_words || 261470);
      const dueCount = Number(srs.due ?? srs.due_count ?? srs.due_today ?? 0);

      container.innerHTML = `
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div class="xl:col-span-7 glass-card p-6 flex flex-col justify-between gap-4">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 mb-2 whitespace-nowrap">
                  <i data-lucide="database" class="w-3.5 h-3.5"></i>
                  <span>${totalVocab.toLocaleString('vi-VN')}+ từ vựng • Vuốt Tinder • Camera OCR</span>
                </span>
                <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Từ Vựng SRS, Quét OCR & Đấu Trường</h1>
                <p class="text-xs sm:text-sm text-theme-muted mt-1">Vuốt phải (Biết rồi) hoặc vuốt trái (Ôn lại) như Tinder, quét ảnh sách vở qua Camera OCR. Hôm nay có <strong class="text-amber-400">${dueCount} thẻ</strong> đến hạn.</p>
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <button id="btn-open-ocr" class="px-3.5 py-2 rounded-xl bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 hover:bg-cyan-500/25 text-xs font-bold flex items-center gap-1.5 whitespace-nowrap">
                  <i data-lucide="camera" class="w-4 h-4"></i>
                  <span>Quét Camera OCR</span>
                </button>
                <button id="btn-new-deck-toggle" class="px-3.5 py-2 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary flex items-center gap-1.5 whitespace-nowrap">
                  <i data-lucide="folder-plus" class="w-4 h-4 text-indigo-400"></i>
                  <span>+ Bộ thẻ</span>
                </button>
              </div>
            </div>

            <form id="new-deck-form" class="hidden grid-cols-1 sm:grid-cols-3 gap-2 p-3 rounded-xl surface-subtle">
              <input id="new-deck-name" type="text" required placeholder="Tên bộ thẻ mới (vd: IELTS Task 2)" class="studio-input px-3 py-2 text-xs" />
              <input id="new-deck-desc" type="text" placeholder="Mô tả ngắn..." class="studio-input px-3 py-2 text-xs" />
              <button type="submit" class="btn-primary-gradient px-3 py-2 text-xs">Lưu bộ thẻ</button>
            </form>

            <div class="flex flex-wrap items-center gap-2 pt-1">
              <button class="vocab-tab-btn pill-tab ${activeTab === 'srs' ? 'active' : ''}" data-tab="srs">🧠 Vuốt thẻ SM-2 (${dueCount})</button>
              <button class="vocab-tab-btn pill-tab ${activeTab === 'browser' ? 'active' : ''}" data-tab="browser">📚 Kho 261k+ Từ vựng</button>
              <button class="vocab-tab-btn pill-tab ${activeTab === 'arena' ? 'active' : ''}" data-tab="arena">⚡ Đấu trường Solo</button>
              <button id="btn-goto-live-battle" class="pill-tab border-rose-500/30 text-rose-400" type="button">🔥 Đấu Live 1v1</button>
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
    const isDark = window.OmniSkin ? window.OmniSkin.isDark() : false;
    const tickColor = isDark ? '#94A3B8' : '#475569';

    srsChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: ['Đang học', 'Đang ôn', 'Đã thành thạo'],
        datasets: [{
          label: 'Số thẻ',
          data: [learning, reviewing, mastered],
          backgroundColor: ['rgba(245, 158, 11, 0.78)', 'rgba(79, 70, 229, 0.8)', 'rgba(16, 185, 129, 0.82)'],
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
          y: { beginAtZero: true, grid: { color: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(15,23,42,0.06)' }, ticks: { color: tickColor, precision: 0 } },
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

    document.getElementById('btn-goto-live-battle')?.addEventListener('click', () => {
      window.OmniSFX.play('click');
      window.OmniApp?.navigateTo?.('social', 'battle');
    });

    document.getElementById('btn-open-ocr')?.addEventListener('click', openOcrScannerModal);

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
        await createDeckSafe(name, description);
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

  /* ---------------- Tab 1: Tinder-Style Swipe + 3D Spring-Flip Flashcards ---------------- */
  async function renderSrsFlashcards() {
    const host = document.getElementById('vocab-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải thẻ đến hạn ôn...</div>`;

    try {
      const queryDeck = selectedDeckId ? `?deck_id=${encodeURIComponent(selectedDeckId)}` : '';
      const res = await window.OmniAPI.get(`/api/srs/due${queryDeck}`);
      dueCards = Array.isArray(res) ? res : (res.cards || res.items || []);
      window.OmniVault?.saveSrsSnapshot?.(dueCards);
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
          <span class="text-[11px] font-mono text-theme-muted">
            👈 Vuốt trái: Ôn lại • 👉 Vuốt phải: Biết rồi • <kbd class="px-1.5 py-0.5 rounded surface-subtle">Space</kbd> lật
          </span>
        </div>
      `;

      if (!dueCards.length) {
        host.innerHTML = `
          <div class="glass-card p-8 text-center space-y-4">
            ${deckBar}
            <div class="text-4xl">🎉</div>
            <h3 class="text-lg font-extrabold text-theme-primary">Tuyệt vời! Bạn đã hoàn thành hết thẻ đến hạn hôm nay.</h3>
            <p class="text-xs sm:text-sm text-theme-muted">Hãy chuyển sang tab <strong>Kho 261k+ Từ vựng</strong> hoặc dùng <strong>Camera OCR</strong> để thêm từ mới ngay.</p>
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
      <div class="glass-card p-5 sm:p-6 max-w-3xl mx-auto space-y-5 overflow-hidden">
        ${deckBarHtml || ''}

        <div class="flex items-center justify-between text-xs font-mono text-theme-muted">
          <span>Thẻ ${dueIndex + 1} / ${dueCards.length}</span>
          <span>Ease: ${Number(card.ease_factor || 2.5).toFixed(2)} • Interval: ${card.interval || 0} ngày</span>
        </div>

        <div class="flashcard-scene cursor-pointer relative" id="srs-card-scene">
          <div id="swipe-stamp-like" class="swipe-stamp swipe-stamp-like">BIẾT RỒI ✓</div>
          <div id="swipe-stamp-nope" class="swipe-stamp swipe-stamp-nope">ÔN LẠI ↻</div>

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
              <div class="text-xs text-theme-muted pt-2">Chạm để lật thẻ • Kéo trái/phải để chấm nhanh</div>
            </div>

            <!-- Back -->
            <div class="flashcard-face flashcard-back glass-card border border-emerald-500/35 text-center space-y-3">
              <div class="text-xl sm:text-2xl font-extrabold text-emerald-400">${escapeHtml(card.meaning_vi || card.meaning_en || card.definition_en || 'Xem định nghĩa')}</div>
              ${card.phonics_breakdown ? `<div class="text-xs font-mono text-indigo-400">${escapeHtml(card.phonics_breakdown)}</div>` : ''}
              <div class="text-xs sm:text-sm text-theme-secondary max-w-lg leading-relaxed">${escapeHtml(card.meaning_en || card.definition_en || '')}</div>
              ${(card.example || card.example_en) ? `<div class="p-3 rounded-xl surface-subtle text-xs italic text-theme-muted max-w-lg">"${escapeHtml(card.example || card.example_en)}"</div>` : ''}
            </div>
          </div>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <button class="srs-rate-btn p-3 rounded-xl border border-rose-500/35 bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 text-xs font-bold transition" data-q="1">
            <div>1 • Ôn lại</div>
            <div class="text-[10px] opacity-80 mt-0.5">Vuốt trái</div>
          </button>
          <button class="srs-rate-btn p-3 rounded-xl border border-amber-500/35 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 text-xs font-bold transition" data-q="3">
            <div>3 • Hơi khó</div>
            <div class="text-[10px] opacity-80 mt-0.5">Nhắc sớm</div>
          </button>
          <button class="srs-rate-btn p-3 rounded-xl border border-indigo-500/35 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 text-xs font-bold transition" data-q="4">
            <div>4 • Biết rồi</div>
            <div class="text-[10px] opacity-80 mt-0.5">Vuốt phải</div>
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

    // Tinder-style pointer/touch swipe + tap-to-flip
    const scene = document.getElementById('srs-card-scene');
    const inner = document.getElementById('srs-card-inner');
    const likeStamp = document.getElementById('swipe-stamp-like');
    const nopeStamp = document.getElementById('swipe-stamp-nope');

    if (scene && inner) {
      let startX = 0;
      let startY = 0;
      let dx = 0;
      let dragging = false;
      let moved = false;

      scene.addEventListener('pointerdown', (e) => {
        if (e.target.closest('button')) return;
        startX = e.clientX;
        startY = e.clientY;
        dx = 0;
        dragging = true;
        moved = false;
        inner.classList.add('is-dragging');
        try { scene.setPointerCapture(e.pointerId); } catch (_) {}
      });

      scene.addEventListener('pointermove', (e) => {
        if (!dragging) return;
        dx = e.clientX - startX;
        const dy = e.clientY - startY;
        if (Math.abs(dx) > 8 || Math.abs(dy) > 8) moved = true;
        if (Math.abs(dx) > 6) {
          const rot = Math.max(-16, Math.min(16, dx * 0.055));
          const flipDeg = isFlipped ? 180 : 0;
          inner.style.transform = `translate3d(${dx}px, 0, 0) rotate(${rot}deg) rotateY(${flipDeg}deg)`;
          if (likeStamp) likeStamp.style.opacity = dx > 25 ? String(Math.min(1, (dx - 25) / 85)) : '0';
          if (nopeStamp) nopeStamp.style.opacity = dx < -25 ? String(Math.min(1, (-dx - 25) / 85)) : '0';
        }
      });

      const endDrag = () => {
        if (!dragging) return;
        dragging = false;
        inner.classList.remove('is-dragging');
        if (likeStamp) likeStamp.style.opacity = '0';
        if (nopeStamp) nopeStamp.style.opacity = '0';

        if (Math.abs(dx) >= 90) {
          const isGood = dx > 0;
          window.OmniSFX?.vibrate?.(15);
          inner.style.transform = `translate3d(${isGood ? 420 : -420}px, -20px, 0) rotate(${isGood ? 18 : -18}deg)`;
          inner.style.opacity = '0';
          setTimeout(() => submitSrsReview(cardId, isGood ? 4 : 1, deckBarHtml), 160);
          return;
        }

        inner.style.transform = '';
        if (!moved) {
          flipFlashcard(card);
        }
      };

      scene.addEventListener('pointerup', endDrag);
      scene.addEventListener('pointercancel', endDrag);
    }

    host.querySelectorAll('.srs-rate-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.vibrate?.(12);
        submitSrsReview(cardId, Number(btn.dataset.q), deckBarHtml);
      });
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

  /* ---------------- Camera OCR Scanner Modal ---------------- */
  function stopOcrStream() {
    if (ocrStream) {
      ocrStream.getTracks().forEach((t) => t.stop());
      ocrStream = null;
    }
  }

  function openOcrScannerModal() {
    const modal = document.getElementById('ocr-modal');
    const box = document.getElementById('ocr-modal-box');
    if (!modal || !box) return;

    modal.classList.remove('hidden');
    modal.classList.add('flex');
    stopOcrStream();

    box.innerHTML = `
      <div class="space-y-4">
        <div class="flex items-center justify-between gap-2">
          <div>
            <span class="px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-400 text-[11px] font-bold">Camera OCR Vocabulary Extractor</span>
            <h3 class="text-lg font-extrabold text-theme-primary mt-1">Chụp Ảnh Sách / Tài Liệu -> Tách Từ Vựng</h3>
          </div>
          <button id="ocr-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-5 h-5"></i></button>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="p-3 rounded-2xl surface-subtle space-y-2.5">
            <div class="text-xs font-bold text-theme-primary flex items-center justify-between">
              <span>📷 Chụp từ Camera</span>
              <button id="ocr-start-cam-btn" type="button" class="text-indigo-400 hover:underline">Bật Camera</button>
            </div>
            <video id="ocr-video" autoplay playsinline muted class="w-full aspect-video rounded-xl bg-slate-900 object-cover"></video>
            <button id="ocr-snap-btn" type="button" class="btn-primary-gradient w-full py-2 text-xs">Chụp & Quét Từ vựng</button>
          </div>

          <div class="p-3 rounded-2xl surface-subtle space-y-2.5 flex flex-col justify-between">
            <div>
              <div class="text-xs font-bold text-theme-primary mb-1.5">🖼️ Hoặc chọn / chụp ảnh từ máy</div>
              <input id="ocr-file-input" type="file" accept="image/*" capture="environment" class="studio-input w-full p-2 text-xs" />
            </div>
            <div class="text-[11px] text-theme-muted leading-relaxed">
              Ảnh được xử lý trực tiếp trên RAM (<code class="font-mono">POST /api/ocr/scan</code>), tự động trích xuất từ tiếng Anh & đối chiếu kho 261k từ để lưu 1 chạm vào SRS.
            </div>
            <button id="ocr-upload-btn" type="button" class="w-full py-2 rounded-xl bg-emerald-500/15 text-emerald-400 border border-emerald-500/35 hover:bg-emerald-500/25 text-xs font-bold">
              Quét ảnh đã chọn
            </button>
          </div>
        </div>

        <div id="ocr-result-box" class="space-y-3"></div>
      </div>
    `;

    const close = () => {
      stopOcrStream();
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    };
    document.getElementById('ocr-close-btn')?.addEventListener('click', close);

    document.getElementById('ocr-start-cam-btn')?.addEventListener('click', async () => {
      try {
        const video = document.getElementById('ocr-video');
        ocrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
        if (video) video.srcObject = ocrStream;
      } catch (err) {
        toast(`Không mở được camera: ${err.message}`, 'warning');
      }
    });

    const loadTesseract = () => new Promise((resolve) => {
      if (window.Tesseract) return resolve(window.Tesseract);
      const s = document.createElement('script');
      s.src = 'https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js';
      s.onload = () => resolve(window.Tesseract || null);
      s.onerror = () => resolve(null);
      document.head.appendChild(s);
    });

    const uploadBlob = async (blob, filename = 'ocr_capture.jpg') => {
      const resBox = document.getElementById('ocr-result-box');
      if (resBox) resBox.innerHTML = `<div class="p-4 text-center text-xs text-theme-muted">Đang nhận diện chữ tiếng Anh từ ảnh (Client OCR + RAM)...</div>`;
      try {
        let clientExtracted = '';
        try {
          const Tess = await loadTesseract();
          if (Tess && typeof Tess.recognize === 'function') {
            const ret = await Tess.recognize(blob, 'eng');
            clientExtracted = (ret?.data?.text || '').trim();
          }
        } catch (_) {}

        const fd = new FormData();
        fd.append('file', blob, filename);
        if (clientExtracted) fd.append('extracted_text', clientExtracted);
        const data = await window.OmniAPI.upload('/api/ocr/scan', fd);
        const words = data.matched_vocab || data.words || data.matches || data.extracted_words || [];
        const rawText = data.extracted_text || data.text || data.raw_text || '';
        const noticeVi = data.notice_vi || '';

        if (resBox) {
          resBox.innerHTML = `
            <div class="p-4 rounded-2xl surface-subtle space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-bold text-emerald-500">Tìm thấy ${words.length} từ vựng</span>
                ${words.length ? `<button id="ocr-add-all-btn" class="btn-primary-gradient px-3 py-1 text-[11px]">+ Lưu tất cả vào SRS</button>` : ''}
              </div>
              ${noticeVi ? `<div class="text-[11px] text-theme-muted">${escapeHtml(noticeVi)}</div>` : ''}
              ${rawText ? `<div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs text-theme-secondary leading-relaxed">${wrapClickableWords(rawText)}</div>` : ''}
              <div class="flex flex-wrap gap-1.5">
                ${words.map((w) => {
                  const wordText = typeof w === 'string' ? w : (w.word || '');
                  const vi = typeof w === 'object' ? (w.meaning_vi || '') : '';
                  return `
                    <div class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs">
                      <span class="word-clickable font-bold text-theme-primary" data-word="${escapeHtml(wordText)}">${escapeHtml(wordText)}</span>
                      ${vi ? `<span class="text-[10px] text-emerald-400">${escapeHtml(vi)}</span>` : ''}
                      <button class="ocr-add-one text-indigo-400 font-bold hover:underline" data-word="${escapeHtml(wordText)}">+SRS</button>
                    </div>
                  `;
                }).join('') || '<span class="text-xs text-theme-muted">Không tách được từ nào từ ảnh này. Hãy thử ảnh rõ nét hơn.</span>'}
              </div>
            </div>
          `;

          resBox.querySelectorAll('.ocr-add-one').forEach((btn) => {
            btn.addEventListener('click', async () => {
              const deckId = Number(selectedDeckId || window.OmniState.decks?.[0]?.id || 1);
              try {
                await window.OmniAPI.post('/api/srs/add', { word: btn.dataset.word, deck_id: deckId });
                btn.textContent = '✓';
                btn.disabled = true;
                window.OmniSFX.play('success');
              } catch (err) {
                toast(err.message, 'warning');
              }
            });
          });

          document.getElementById('ocr-add-all-btn')?.addEventListener('click', async () => {
            const deckId = Number(selectedDeckId || window.OmniState.decks?.[0]?.id || 1);
            let added = 0;
            for (const w of words.slice(0, 20)) {
              const wt = typeof w === 'string' ? w : (w.word || '');
              if (!wt) continue;
              try {
                await window.OmniAPI.post('/api/srs/add', { word: wt, deck_id: deckId });
                added++;
              } catch (_) {}
            }
            window.OmniSFX.play('success');
            toast(`Đã thêm ${added} từ vào SRS!`, 'success');
          });
        }
      } catch (err) {
        if (resBox) resBox.innerHTML = `<div class="p-3 text-xs text-rose-400">Lỗi OCR: ${escapeHtml(err.message)}</div>`;
      }
    };

    document.getElementById('ocr-snap-btn')?.addEventListener('click', () => {
      const video = document.getElementById('ocr-video');
      if (!video || !video.videoWidth) {
        toast('Hãy bấm "Bật Camera" trước hoặc chọn ảnh từ máy.', 'warning');
        return;
      }
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext('2d').drawImage(video, 0, 0);
      canvas.toBlob((blob) => {
        if (blob) uploadBlob(blob, 'camera_snap.jpg');
      }, 'image/jpeg', 0.9);
    });

    document.getElementById('ocr-upload-btn')?.addEventListener('click', () => {
      const inp = document.getElementById('ocr-file-input');
      const file = inp?.files?.[0];
      if (!file) {
        toast('Hãy chọn 1 file ảnh trước!', 'warning');
        return;
      }
      uploadBlob(file, file.name);
    });

    renderLucide();
  }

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
              ${w.phonics_breakdown ? `<div class="text-[11px] font-mono text-indigo-400 mt-0.5 truncate">${escapeHtml(w.phonics_breakdown)}</div>` : ''}
              <div class="text-xs font-semibold text-emerald-400 mt-1.5">${escapeHtml(w.meaning_vi || w.meaning_en || w.definition_en || '')}</div>
              ${(w.meaning_en || w.definition_en) && w.meaning_vi ? `<div class="text-[11px] text-theme-muted mt-1 line-clamp-2">${escapeHtml(w.meaning_en || w.definition_en)}</div>` : ''}
            </div>

            <div class="flex items-center justify-between pt-2 border-t border-[var(--border-glass)] gap-1">
              <div class="flex items-center gap-1">
                <button class="vb-uk-btn px-2 py-0.5 rounded-md surface-subtle text-[11px] font-bold hover:border-indigo-400" data-word="${escapeHtml(w.word)}">🇬🇧</button>
                <button class="vb-us-btn px-2 py-0.5 rounded-md surface-subtle text-[11px] font-bold hover:border-indigo-400" data-word="${escapeHtml(w.word)}">🇺🇸</button>
                <button class="vb-slow-btn px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-400 text-[11px] font-bold" data-word="${escapeHtml(w.word)}">🐢</button>
              </div>
              <button class="vb-add-btn px-2.5 py-1 rounded-lg bg-indigo-500/15 text-indigo-400 border border-indigo-500/30 hover:bg-indigo-500/25 text-xs font-bold whitespace-nowrap" data-id="${w.id}" data-word="${escapeHtml(w.word)}">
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
          btn.classList.add('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-400');
          window.OmniSFX.play('combo', arenaCombo);
          arenaScore += 10 * arenaCombo;
          arenaCombo = Math.min(4, arenaCombo + 1);
          arenaCorrect++;
        } else {
          btn.classList.add('border-rose-500', 'bg-rose-500/20', 'text-rose-400');
          window.OmniSFX.play('error');
          arenaCombo = 1;
        }
        setTimeout(() => {
          arenaIndex++;
          drawArenaQuestion(host);
        }, 650);
      });
    });
  }

  window.OmniVocab = { renderVocabView, openOcrScannerModal };
})();
