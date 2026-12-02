/* ==========================================================================
   OmniEnglish AI — 60+ A1–C2 Grammar Mastery Modules
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  let activeCefr = window.OmniState?.globalCefr || '';
  let cefrOverridden = false;
  let searchQuery = '';
  let selectedModuleId = null;

  async function loadGrammarModules() {
    const listPane = document.getElementById('grammar-list-pane');
    if (listPane) {
      listPane.innerHTML = `<div class="p-4 text-center text-xs text-theme-muted">Đang lọc chuyên đề...</div>`;
    }
    try {
      const params = new URLSearchParams();
      if (activeCefr) params.set('cefr', activeCefr);
      if (searchQuery) params.set('q', searchQuery);
      const qs = params.toString();
      const res = await window.OmniAPI.get(`/api/grammar${qs ? `?${qs}` : ''}`);
      const modules = Array.isArray(res) ? res : (res.modules || res.items || []);
      window.OmniState.grammarModules = modules;

      const completedCount = modules.filter((m) => Number(m.completed) === 1).length;
      const doneEl = document.getElementById('grammar-completed-label');
      if (doneEl) doneEl.textContent = `Hoàn thành: ${completedCount}/${modules.length}`;
      const totalEl = document.querySelector('#grammar-glass-filter .glass-cefr-total');
      if (totalEl) totalEl.textContent = `${modules.length} chuyên đề`;

      if (!modules.some((m) => m.id === selectedModuleId)) {
        selectedModuleId = modules[0]?.id || null;
      }

      renderModuleList(modules);
      renderModuleDetail(modules.find((m) => m.id === selectedModuleId) || modules[0] || null);
      renderLucide();
    } catch (err) {
      if (listPane) {
        listPane.innerHTML = `<div class="p-4 text-rose-400 text-xs">Lỗi tải Ngữ pháp: ${escapeHtml(err.message)}</div>`;
      }
    }
  }

  async function renderGrammarView() {
    const container = document.getElementById('view-grammar');
    if (!container) return;
    if (!cefrOverridden) {
      activeCefr = window.OmniState?.globalCefr || '';
    }

    container.innerHTML = `
      <div class="glass-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Ngữ Pháp Tinh Gọn A1–C2 (60+ Chuyên đề)</h1>
          <p class="text-xs sm:text-sm text-theme-muted mt-1">Hiểu bản chất trong 60 giây: Công thức trực quan, bẫy đề thi IELTS / TOEIC / Aptis và bài tập kiểm tra ngay.</p>
        </div>
        <div id="grammar-completed-label" class="text-xs font-mono font-bold text-emerald-500 whitespace-nowrap">Hoàn thành: 0/0</div>
      </div>

      ${window.OmniUI.renderGlassCefrFilterBar({
        id: 'grammar-glass-filter',
        activeCefr,
        searchValue: searchQuery,
        searchPlaceholder: 'Tìm chuyên đề ngữ pháp...',
        totalLabel: 'Đang tải...',
      })}

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div class="lg:col-span-4 glass-card p-3 space-y-1.5 max-h-[680px] overflow-y-auto" id="grammar-list-pane"></div>
        <div class="lg:col-span-8 space-y-5" id="grammar-detail-pane"></div>
      </div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(container, {
      onCefrChange: (lvl) => {
        activeCefr = lvl;
        cefrOverridden = true;
        loadGrammarModules();
      },
      onSearchChange: (q) => {
        searchQuery = q;
        loadGrammarModules();
      },
    });

    await loadGrammarModules();
  }

  function renderModuleList(modules) {
    const listPane = document.getElementById('grammar-list-pane');
    if (!listPane) return;

    const filtered = modules;

    listPane.innerHTML = filtered.map((m) => {
      const isActive = m.id === selectedModuleId;
      const done = Number(m.completed) === 1;
      return `
        <button class="gr-mod-btn w-full text-left p-3 rounded-xl border transition ${isActive ? 'border-indigo-500/50 bg-indigo-500/15' : 'border-transparent hover:bg-[var(--bg-hover)]'}" data-id="${m.id}">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="badge-cefr ${cefrClass(m.cefr)}">${escapeHtml(m.cefr)}</span>
              <span class="text-[11px] font-mono text-theme-muted">#${m.order_num || m.id}</span>
            </div>
            ${done ? `<span class="text-[11px] font-mono font-bold text-emerald-400">✓ ${m.best_score || 100}%</span>` : ''}
          </div>
          <div class="text-xs sm:text-sm font-bold text-theme-primary mt-1.5 leading-snug">${escapeHtml(m.title_vi)}</div>
          <div class="text-[11px] text-theme-muted truncate">${escapeHtml(m.title_en)}</div>
        </button>
      `;
    }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Không có chuyên đề phù hợp.</div>`;

    listPane.querySelectorAll('.gr-mod-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        selectedModuleId = Number(btn.dataset.id);
        const mod = modules.find((x) => x.id === selectedModuleId);
        renderModuleList(modules);
        renderModuleDetail(mod);
      });
    });
  }

  function renderModuleDetail(mod) {
    const pane = document.getElementById('grammar-detail-pane');
    if (!pane) return;
    if (!mod) {
      pane.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Chọn một chuyên đề bên trái để bắt đầu học.</div>`;
      return;
    }

    const examples = parseJsonSafe(mod.examples_json || mod.examples, []);
    const exercises = parseJsonSafe(mod.exercises_json || mod.exercises, []);

    pane.innerHTML = `
      <div class="glass-card p-6 space-y-5">
        <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <div class="flex items-center gap-2">
              <span class="badge-cefr ${cefrClass(mod.cefr)}">${escapeHtml(mod.cefr)}</span>
              <span class="text-xs font-mono text-theme-muted">${escapeHtml(mod.title_en)}</span>
            </div>
            <h2 class="text-xl font-extrabold text-theme-primary mt-1.5">${escapeHtml(mod.title_vi)}</h2>
            <p class="text-xs sm:text-sm text-theme-secondary mt-1">${escapeHtml(mod.summary_vi)}</p>
          </div>
          ${Number(mod.completed) === 1 ? `<span class="px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/35 text-xs font-bold">Đã hoàn thành (${mod.best_score || 100}%)</span>` : ''}
        </div>

        <div class="p-4 rounded-2xl bg-gradient-to-r from-indigo-500/15 via-violet-500/10 to-cyan-500/10 border border-indigo-500/30">
          <div class="text-[11px] font-bold uppercase tracking-wider text-indigo-400 mb-1">Công thức cốt lõi</div>
          <div class="font-mono text-sm sm:text-base font-bold text-theme-primary whitespace-pre-wrap">${escapeHtml(mod.formula)}</div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="p-4 rounded-xl surface-subtle space-y-1.5">
            <div class="text-xs font-bold text-emerald-400 flex items-center gap-1.5">
              <i data-lucide="lightbulb" class="w-4 h-4"></i> Bản chất & Cách dùng
            </div>
            <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed whitespace-pre-line">${escapeHtml(mod.explanation_vi)}</p>
          </div>
          <div class="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 space-y-1.5">
            <div class="text-xs font-bold text-amber-400 flex items-center gap-1.5">
              <i data-lucide="alert-triangle" class="w-4 h-4"></i> Bẫy thường gặp trong bài thi
            </div>
            <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed whitespace-pre-line">${escapeHtml(mod.traps_vi)}</p>
          </div>
        </div>

        <div class="space-y-2">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Ví dụ chuẩn học thuật (Bấm loa nghe Neural TTS • Bấm vào từ để tra nghĩa)</div>
          <div class="space-y-2">
            ${examples.map((ex) => {
              const en = typeof ex === 'string' ? ex : (ex.en || ex.sentence || '');
              const vi = typeof ex === 'string' ? '' : (ex.vi || ex.meaning_vi || '');
              return `
                <div class="p-3 rounded-xl surface-subtle flex items-start justify-between gap-3">
                  <div>
                    <div class="text-sm font-semibold text-theme-primary">${wrapClickableWords(en)}</div>
                    ${vi ? `<div class="text-xs text-theme-muted mt-0.5">${escapeHtml(vi)}</div>` : ''}
                  </div>
                  <button class="gr-speak-btn p-2 rounded-lg hover:bg-[var(--bg-hover)] text-indigo-400 shrink-0" data-text="${escapeHtml(en)}" title="Nghe ví dụ">
                    <i data-lucide="volume-2" class="w-4 h-4"></i>
                  </button>
                </div>
              `;
            }).join('')}
          </div>
        </div>

        <div class="pt-4 border-t border-[var(--border-glass)] space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-base font-extrabold text-theme-primary flex items-center gap-2">
              <i data-lucide="check-square" class="w-4 h-4 text-cyan-400"></i>
              <span>Kiểm tra nhanh (${exercises.length} câu)</span>
            </h3>
            <button id="gr-submit-quiz-btn" class="btn-primary-gradient px-4 py-2 text-xs">Nộp bài & Lưu điểm</button>
          </div>
          <div id="gr-quiz-list" class="space-y-3">
            ${exercises.map((q, qi) => {
              const opts = q.options || q.choices || [];
              return `
                <div class="p-4 rounded-xl surface-subtle space-y-2.5 gr-quiz-item" data-qi="${qi}">
                  <div class="text-sm font-bold text-theme-primary">${qi + 1}. ${wrapClickableWords(q.question || q.prompt || '')}</div>
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt, oi) => `
                      <label class="flex items-center gap-2 p-2.5 rounded-lg border border-[var(--border-glass)] hover:border-[var(--border-accent)] cursor-pointer text-xs sm:text-sm text-theme-secondary">
                        <input type="radio" name="gr-q-${qi}" value="${oi}" class="accent-indigo-500" />
                        <span>${escapeHtml(opt)}</span>
                      </label>
                    `).join('')}
                  </div>
                  <div class="gr-q-feedback hidden text-xs p-2.5 rounded-lg"></div>
                </div>
              `;
            }).join('')}
          </div>
        </div>
      </div>
    `;

    pane.querySelectorAll('.gr-speak-btn').forEach((btn) => {
      btn.addEventListener('click', () => window.OmniTTS.playNeuralTts(btn.dataset.text, 'US', '0%'));
    });

    document.getElementById('gr-submit-quiz-btn')?.addEventListener('click', async () => {
      if (!exercises.length) return;
      let correct = 0;
      exercises.forEach((q, qi) => {
        const checked = pane.querySelector(`input[name="gr-q-${qi}"]:checked`);
        const chosenIdx = checked ? Number(checked.value) : -1;
        const ans = q.answer ?? q.correct_index ?? 0;
        const isCorrect = typeof ans === 'number'
          ? chosenIdx === ans
          : ((q.options || q.choices || [])[chosenIdx] === String(ans));
        if (isCorrect) correct++;

        const fb = pane.querySelector(`.gr-quiz-item[data-qi="${qi}"] .gr-q-feedback`);
        if (fb) {
          fb.classList.remove('hidden', 'bg-emerald-500/15', 'text-emerald-400', 'bg-rose-500/15', 'text-rose-400');
          fb.classList.add(isCorrect ? 'bg-emerald-500/15' : 'bg-rose-500/15', isCorrect ? 'text-emerald-400' : 'text-rose-400');
          fb.innerHTML = `<strong>${isCorrect ? '✓ Chính xác!' : '✗ Chưa đúng.'}</strong> ${escapeHtml(q.explanation_vi || q.explanation || '')}`;
        }
      });

      const score = Math.round((correct / exercises.length) * 100);
      window.OmniSFX.play(score >= 67 ? 'success' : 'thud');
      if (score === 100) confetti();
      try {
        await window.OmniAPI.post(`/api/grammar/${mod.id}/complete`, { score });
        window.OmniVault?.saveProgressLocal?.('grammar', String(mod.id), 1, score);
        toast(`Đã chấm ${correct}/${exercises.length} câu (${score}%)!`, score >= 67 ? 'success' : 'warning');
        renderGrammarView();
      } catch (err) {
        toast(`Lỗi lưu điểm ngữ pháp: ${err.message}`, 'error');
      }
    });

    renderLucide();
  }

  function parseJsonSafe(raw, fallback) {
    if (Array.isArray(raw)) return raw;
    if (typeof raw === 'string') {
      try { return JSON.parse(raw); } catch (_) { return fallback; }
    }
    return fallback;
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    activeCefr = e?.detail?.cefr || '';
    cefrOverridden = false;
    const gEl = document.getElementById('view-grammar');
    if (gEl && !gEl.classList.contains('hidden')) {
      renderGrammarView();
    }
  });

  window.OmniGrammar = { renderGrammarView };
})();
