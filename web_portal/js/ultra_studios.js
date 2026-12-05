/* ==========================================================================
   Zopalish ULTRA Studios:
   1. Writing Academy (Foundation -> Level 5) & Sentence Transformation (B1+/B2)
   2. Knowledge English & ESP (12 Domains + Telecom/Engineering/Science)
   3. Grades 2-5 Semester 1 Revision & Preschool-K12 Coverage Matrix
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, toast, renderLucide } = window.OmniUI;

  let activeWaTab = 'academy'; // 'academy' | 'transformations' | 'grammar'
  let waCache = null;
  let activeWaLessonIdx = 0;
  let waLastResults = {};
  let waRetryWrongOnly = false;
  let waMemorizeMode = false;

  let stCache = null;
  let stCategory = '';
  let stDifficulty = '';
  let stSearch = '';
  let stPage = 1;
  let stMistakesOnly = false;
  let stLastResults = {};
  let stRetryWrongOnly = false;

  let grCache = null;
  let grCefr = '';
  let activeGrLessonIdx = 0;
  let grLastResults = {};

  let knCache = null;
  let activeKnIdx = 0;
  let knShowVi = true;

  let k12RevCache = null;
  let activeK12Grade = 2;
  let activeStageOrder = 0;

  /* ---------------- 1. WRITING ACADEMY & SENTENCE TRANSFORMATION ---------------- */
  async function renderWritingAcademyView(subArg = null) {
    if (['transformations', 'academy', 'grammar'].includes(subArg)) {
      activeWaTab = subArg;
    }
    const host = document.getElementById('ws-writing-academy');
    if (!host) return;

    host.innerHTML = `
      <div class="luxury-card p-6 space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/12 text-indigo-600 border border-indigo-500/25 mb-1.5">
              Writing Academy · Transformations · Pre-A1–C2 Grammar
            </span>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Lộ trình Viết học thuật, Biến đổi câu &amp; Ngữ pháp Pre-A1–C2</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-0.5">30 bài Writing Academy, 14 chuyên đề viết lại câu B1+/B2 (1,000+ câu) và hệ thống ngữ pháp 7 bậc CEFR.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button type="button" id="wa-tab-academy" class="pill-tab ${activeWaTab === 'academy' ? 'active' : ''}">✍️ Writing Academy (30 bài)</button>
            <button type="button" id="wa-tab-trans" class="pill-tab ${activeWaTab === 'transformations' ? 'active' : ''}">🔁 Viết lại câu (2,000 câu)</button>
            <button type="button" id="wa-tab-grammar" class="pill-tab ${activeWaTab === 'grammar' ? 'active' : ''}">🎓 Ngữ pháp Pre-A1–C2</button>
          </div>
        </div>
        <div id="wa-studio-body" class="space-y-5">
          <div class="p-6 text-sm text-theme-muted">Đang tải dữ liệu học liệu...</div>
        </div>
      </div>
    `;

    document.getElementById('wa-tab-academy')?.addEventListener('click', () => {
      activeWaTab = 'academy';
      renderWritingAcademyView('academy');
    });
    document.getElementById('wa-tab-trans')?.addEventListener('click', () => {
      activeWaTab = 'transformations';
      renderWritingAcademyView('transformations');
    });
    document.getElementById('wa-tab-grammar')?.addEventListener('click', () => {
      activeWaTab = 'grammar';
      renderWritingAcademyView('grammar');
    });

    if (activeWaTab === 'academy') {
      await mountWritingAcademyBody();
    } else if (activeWaTab === 'grammar') {
      await mountUltraGrammarBody();
    } else {
      await mountTransformationsBody();
    }
    renderLucide();
  }

  async function mountWritingAcademyBody() {
    const body = document.getElementById('wa-studio-body');
    if (!body) return;
    try {
      waCache = await window.OmniAPI.get('/api/ultra/writing-academy');
    } catch (err) {
      body.innerHTML = `<div class="p-4 text-rose-500 text-sm">Lỗi tải Writing Academy: ${escapeHtml(err.message)}</div>`;
      return;
    }

    const lessons = waCache.lessons || [];
    const progress = waCache.progress || {};
    if (!lessons.length) {
      body.innerHTML = `<div class="p-4 text-sm text-theme-muted">Chưa có bài học Writing Academy.</div>`;
      return;
    }
    if (activeWaLessonIdx >= lessons.length) activeWaLessonIdx = 0;
    const lesson = lessons[activeWaLessonIdx];
    const exList = waRetryWrongOnly
      ? lesson.exercises.filter((ex) => waLastResults[ex.id] && !waLastResults[ex.id].is_correct)
      : lesson.exercises;

    body.innerHTML = `
      <div class="flex items-center gap-1.5 overflow-x-auto pb-2 studio-scroll-rail" role="tablist" aria-label="Writing Academy Levels">
        ${lessons.map((l, idx) => {
          const p = progress[l.id];
          const doneBadge = p && Number(p.best_score) >= 100 ? ' ✓' : '';
          const shortCode = String(l.level_code || '').replace('FOUNDATION', 'L0').replace('LEVEL_', 'L').replace('_U', '·B');
          return `<button type="button" class="wa-lvl-btn pill-tab text-xs whitespace-nowrap shrink-0 ${idx === activeWaLessonIdx ? 'active' : ''}" data-idx="${idx}">${escapeHtml(shortCode)}${doneBadge}</button>`;
        }).join('')}
      </div>

      <div class="p-4 sm:p-5 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-xs font-mono uppercase text-indigo-600 font-bold">${escapeHtml(lesson.level_code)} · ${escapeHtml(lesson.title)}</div>
            <h2 class="text-lg font-bold text-theme-primary">${escapeHtml(lesson.title_vi)}</h2>
          </div>
          <button type="button" id="wa-memorize-toggle" class="px-3 py-1.5 rounded-full text-xs font-semibold ${waMemorizeMode ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-primary'}">
            ${waMemorizeMode ? '🧠 Đang bật Ghi nhớ mẫu câu' : '🧠 Chế độ Ghi nhớ mẫu câu'}
          </button>
        </div>
        <ul class="list-disc pl-5 text-xs sm:text-sm text-theme-secondary space-y-1">
          ${(lesson.objectives || []).map((o) => `<li>${escapeHtml(o)}</li>`).join('')}
        </ul>
        <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs sm:text-sm text-theme-primary leading-relaxed">
          <strong>Lý thuyết trọng tâm:</strong> ${escapeHtml(lesson.theory_vi)}
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          ${(lesson.patterns || []).map((pat, pi) => `
            <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] space-y-1.5">
              <div class="text-xs font-mono font-bold text-indigo-600">${escapeHtml(pat.pattern)}</div>
              <div class="text-xs sm:text-sm text-theme-primary ${waMemorizeMode ? 'blur-[3px] hover:blur-none transition cursor-pointer select-none' : ''}" title="${waMemorizeMode ? 'Di chuột để hiện ví dụ' : ''}">
                ${escapeHtml(pat.example)}
              </div>
              <div class="text-[11px] text-theme-muted">${escapeHtml(pat.note_vi)}</div>
            </div>
          `).join('')}
        </div>
        <p class="text-[11px] text-theme-muted italic">${escapeHtml(lesson.template_disclaimer_vi)}</p>
      </div>

      <div id="wa-exercises-list" class="space-y-4">
        ${exList.map((ex, i) => {
          const res = waLastResults[ex.id];
          const val = res?.user_answer || '';
          return `
            <div class="glass-card p-4 space-y-2.5" data-wa-card="${escapeHtml(ex.id)}">
              <details class="p-2.5 rounded-xl bg-indigo-500/[0.06] border border-indigo-500/20 text-xs">
                <summary class="font-bold text-indigo-600 cursor-pointer">📖 Xem lý thuyết &amp; gợi ý cho câu ${i + 1}</summary>
                <div class="mt-2 space-y-1 text-theme-secondary">
                  <p><strong>Lý thuyết:</strong> ${escapeHtml(ex.theory_vi)}</p>
                  <p><strong>Gợi ý:</strong> ${escapeHtml(ex.hint_vi)}</p>
                </div>
              </details>
              <label for="wa-in-${escapeHtml(ex.id)}" class="block text-sm font-semibold text-theme-primary">
                ${ex.order_index}. ${escapeHtml(ex.prompt)}
              </label>
              <input id="wa-in-${escapeHtml(ex.id)}" data-wa-ex="${escapeHtml(ex.id)}" type="text" value="${escapeHtml(val)}"
                class="studio-input w-full px-3.5 py-2.5 text-sm" placeholder="Nhập câu trả lời của bạn..." autocomplete="off" />
              ${res ? `
                <div class="p-2.5 rounded-xl text-xs ${res.is_correct ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300' : 'bg-rose-500/12 text-rose-700 dark:text-rose-300'}">
                  <div><strong>${res.is_correct ? '✓ Chính xác!' : `✗ Chưa đúng — Đáp án mẫu: ${escapeHtml(res.sample_answer)}`}</strong></div>
                  <div class="mt-1 opacity-90">${escapeHtml(res.explanation_vi)}</div>
                </div>
              ` : ''}
            </div>
          `;
        }).join('') || '<div class="p-4 text-sm text-emerald-600 font-semibold">Bạn đã trả lời đúng tất cả các câu trong bài này!</div>'}
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border-glass)]">
        <div class="flex flex-wrap gap-2">
          <button type="button" id="wa-submit-all" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm font-bold">Chấm toàn bộ bài</button>
          <button type="button" id="wa-retry-wrong" class="pill-tab text-xs" ${Object.values(waLastResults).some((r) => !r.is_correct) ? '' : 'disabled'}>Làm lại câu sai</button>
          <button type="button" id="wa-reset-lesson" class="pill-tab text-xs">Làm lại từ đầu</button>
        </div>
        <button type="button" id="wa-next-lesson" class="pill-tab text-xs font-bold" ${activeWaLessonIdx < lessons.length - 1 ? '' : 'disabled'}>Bài tiếp theo →</button>
      </div>
    `;

    body.querySelectorAll('.wa-lvl-btn').forEach((b) => b.addEventListener('click', () => {
      activeWaLessonIdx = Number(b.dataset.idx);
      waLastResults = {};
      waRetryWrongOnly = false;
      mountWritingAcademyBody();
    }));
    document.getElementById('wa-memorize-toggle')?.addEventListener('click', () => {
      waMemorizeMode = !waMemorizeMode;
      mountWritingAcademyBody();
    });
    document.getElementById('wa-submit-all')?.addEventListener('click', async () => {
      const answers = {};
      body.querySelectorAll('input[data-wa-ex]').forEach((inp) => { answers[inp.dataset.waEx] = inp.value; });
      const res = await window.OmniAPI.post('/api/ultra/writing-academy/grade', { lesson_id: lesson.id, answers });
      (res.results || []).forEach((r) => { waLastResults[r.id] = r; });
      waRetryWrongOnly = false;
      toast(`Writing Academy: Đúng ${res.correct}/${res.total} câu (${res.score_pct}%)`, res.correct === res.total ? 'success' : 'info');
      mountWritingAcademyBody();
    });
    document.getElementById('wa-retry-wrong')?.addEventListener('click', () => {
      waRetryWrongOnly = true;
      mountWritingAcademyBody();
    });
    document.getElementById('wa-reset-lesson')?.addEventListener('click', () => {
      waLastResults = {};
      waRetryWrongOnly = false;
      mountWritingAcademyBody();
    });
    document.getElementById('wa-next-lesson')?.addEventListener('click', () => {
      if (activeWaLessonIdx < lessons.length - 1) {
        activeWaLessonIdx += 1;
        waLastResults = {};
        waRetryWrongOnly = false;
        mountWritingAcademyBody();
      }
    });
  }

  async function mountTransformationsBody() {
    const body = document.getElementById('wa-studio-body');
    if (!body) return;
    const params = new URLSearchParams();
    if (stCategory) params.set('category', stCategory);
    if (stDifficulty) params.set('difficulty', stDifficulty);
    if (stSearch.trim()) params.set('q', stSearch.trim());
    try {
      stCache = await window.OmniAPI.get(`/api/ultra/transformations?${params.toString()}`);
    } catch (err) {
      body.innerHTML = `<div class="p-4 text-rose-500 text-sm">Lỗi tải Sentence Transformation: ${escapeHtml(err.message)}</div>`;
      return;
    }

    const cats = stCache.categories || [];
    const mistakeSet = new Set(stCache.mistake_ids || []);
    let allItems = stCache.items || [];
    if (stMistakesOnly) {
      allItems = allItems.filter((it) => mistakeSet.has(it.id));
    }
    if (stRetryWrongOnly) {
      allItems = allItems.filter((it) => stLastResults[it.id] && !stLastResults[it.id].is_correct);
    }
    const pageSize = 20;
    const totalPages = Math.max(1, Math.ceil(allItems.length / pageSize));
    if (stPage > totalPages) stPage = 1;
    const items = allItems.slice((stPage - 1) * pageSize, stPage * pageSize);

    body.innerHTML = `
      <div class="space-y-3">
        <div class="flex flex-wrap items-center gap-1.5">
          <button type="button" class="st-cat-btn pill-tab text-xs ${!stCategory ? 'active' : ''}" data-cat="">Tất cả 14 chuyên đề</button>
          ${cats.map((c) => `
            <button type="button" class="st-cat-btn pill-tab text-xs ${stCategory === c.category ? 'active' : ''}" data-cat="${escapeHtml(c.category)}">
              ${escapeHtml(c.category)} (${c.count})
            </button>
          `).join('')}
        </div>
        <div class="flex flex-wrap items-center gap-2.5">
          <input id="st-search-input" type="search" value="${escapeHtml(stSearch)}" placeholder="Tìm câu, từ khóa..." class="studio-input px-3 py-1.5 text-xs w-48" />
          <select id="st-diff-select" class="studio-input px-3 py-1.5 text-xs">
            <option value="" ${!stDifficulty ? 'selected' : ''}>Mọi độ khó (B1+ &amp; B2)</option>
            <option value="B1+" ${stDifficulty === 'B1+' ? 'selected' : ''}>B1+</option>
            <option value="B2" ${stDifficulty === 'B2' ? 'selected' : ''}>B2</option>
          </select>
          <label class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold cursor-pointer">
            <input type="checkbox" id="st-mistake-toggle" ${stMistakesOnly ? 'checked' : ''} class="accent-rose-600" />
            <span>📒 Sổ tay lỗi sai (${mistakeSet.size})</span>
          </label>
          <span class="text-xs font-mono text-theme-muted">Tổng ${allItems.length} câu · Trang ${stPage}/${totalPages}</span>
        </div>
      </div>

      <div class="space-y-4">
        ${items.map((it, idx) => {
          const res = stLastResults[it.id];
          const val = res?.user_answer || '';
          return `
            <div class="glass-card p-4 space-y-2.5" data-st-card="${escapeHtml(it.id)}">
              <details class="p-2.5 rounded-xl bg-indigo-500/[0.06] border border-indigo-500/20 text-xs">
                <summary class="font-bold text-indigo-600 cursor-pointer">📖 Lý thuyết &amp; Gợi ý ngữ pháp (${escapeHtml(it.category_vi)} · ${escapeHtml(it.difficulty)})</summary>
                <div class="mt-2 space-y-1 text-theme-secondary">
                  <p><strong>Công thức:</strong> ${escapeHtml(it.theory_vi)}</p>
                  <p><strong>Gợi ý:</strong> ${escapeHtml(it.hint_vi)}</p>
                </div>
              </details>
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="text-xs font-mono text-indigo-600 font-bold">${escapeHtml(it.category)} · ${escapeHtml(it.difficulty)}</span>
                ${it.keyword ? `<span class="px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-700 font-mono text-xs font-bold">Từ khóa: ${escapeHtml(it.keyword)}</span>` : ''}
              </div>
              <div class="text-sm font-medium text-theme-primary">${idx + 1}. ${escapeHtml(it.prompt)}</div>
              ${it.starter ? `<div class="text-xs font-mono text-theme-muted">Gợi ý mở đầu: <strong>${escapeHtml(it.starter)}</strong></div>` : ''}
              <input data-st-ex="${escapeHtml(it.id)}" type="text" value="${escapeHtml(val)}"
                class="studio-input w-full px-3.5 py-2.5 text-sm" placeholder="Viết lại câu hoàn chỉnh..." autocomplete="off" />
              ${res ? `
                <div class="p-2.5 rounded-xl text-xs ${res.is_correct ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300' : 'bg-rose-500/12 text-rose-700 dark:text-rose-300'}">
                  <div><strong>${res.is_correct ? '✓ Chính xác (hệ thống nhận diện các cách viết tương đương)!' : `✗ Cần sửa — Mẫu chuẩn: ${escapeHtml(res.sample_answer)}`}</strong></div>
                  <div class="mt-1 opacity-90">${escapeHtml(res.explanation_vi)}</div>
                </div>
              ` : ''}
            </div>
          `;
        }).join('') || '<div class="p-4 text-sm text-theme-muted">Không có câu phù hợp bộ lọc hiện tại.</div>'}
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border-glass)]">
        <div class="flex flex-wrap items-center gap-2">
          <button type="button" id="st-submit-all" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm font-bold">Chấm điểm &amp; Lưu lỗi sai</button>
          <button type="button" id="st-retry-wrong" class="pill-tab text-xs" ${Object.values(stLastResults).some((r) => !r.is_correct) ? '' : 'disabled'}>Làm lại câu sai</button>
          <button type="button" id="st-reset-all" class="pill-tab text-xs">Xóa kết quả tạm</button>
        </div>
        <div class="flex items-center gap-2">
          <button type="button" id="st-prev-page" class="pill-tab text-xs" ${stPage <= 1 ? 'disabled' : ''}>← Trang trước</button>
          <span class="text-xs font-mono">${stPage}/${totalPages}</span>
          <button type="button" id="st-next-page" class="pill-tab text-xs" ${stPage >= totalPages ? 'disabled' : ''}>Trang sau →</button>
        </div>
      </div>
    `;

    body.querySelectorAll('.st-cat-btn').forEach((btn) => btn.addEventListener('click', () => {
      stCategory = btn.dataset.cat || '';
      stPage = 1;
      stRetryWrongOnly = false;
      mountTransformationsBody();
    }));
    document.getElementById('st-search-input')?.addEventListener('change', (e) => {
      stSearch = e.target.value || '';
      stPage = 1;
      mountTransformationsBody();
    });
    document.getElementById('st-prev-page')?.addEventListener('click', () => {
      if (stPage > 1) { stPage--; mountTransformationsBody(); }
    });
    document.getElementById('st-next-page')?.addEventListener('click', () => {
      if (stPage < totalPages) { stPage++; mountTransformationsBody(); }
    });
    document.getElementById('st-diff-select')?.addEventListener('change', (e) => {
      stDifficulty = e.target.value;
      stPage = 1;
      stRetryWrongOnly = false;
      mountTransformationsBody();
    });
    document.getElementById('st-mistake-toggle')?.addEventListener('change', (e) => {
      stMistakesOnly = e.target.checked;
      stRetryWrongOnly = false;
      mountTransformationsBody();
    });
    document.getElementById('st-submit-all')?.addEventListener('click', async () => {
      const answers = {};
      body.querySelectorAll('input[data-st-ex]').forEach((inp) => {
        if (inp.value.trim()) answers[inp.dataset.stEx] = inp.value;
      });
      if (!Object.keys(answers).length) return toast('Hãy nhập ít nhất 1 câu trả lời trước khi chấm.', 'warning');
      const res = await window.OmniAPI.post('/api/ultra/transformations/grade', { answers });
      (res.results || []).forEach((r) => { stLastResults[r.id] = r; });
      stRetryWrongOnly = false;
      toast(`Sentence Transformation: Đúng ${res.correct}/${res.total} câu`, res.correct === res.total ? 'success' : 'info');
      mountTransformationsBody();
    });
    document.getElementById('st-retry-wrong')?.addEventListener('click', () => {
      stRetryWrongOnly = true;
      mountTransformationsBody();
    });
    document.getElementById('st-reset-all')?.addEventListener('click', () => {
      stLastResults = {};
      stRetryWrongOnly = false;
      mountTransformationsBody();
    });
  }

  async function mountUltraGrammarBody() {
    const body = document.getElementById('wa-studio-body');
    if (!body) return;
    const params = new URLSearchParams();
    if (grCefr) params.set('cefr', grCefr);
    try {
      grCache = await window.OmniAPI.get(`/api/ultra/grammar?${params.toString()}`);
    } catch (err) {
      body.innerHTML = `<div class="p-4 text-rose-500 text-sm">Lỗi tải Ngữ pháp Pre-A1–C2: ${escapeHtml(err.message)}</div>`;
      return;
    }
    const bands = grCache.cefr_bands || [];
    const lessons = grCache.lessons || [];
    if (activeGrLessonIdx >= lessons.length) activeGrLessonIdx = 0;
    const lesson = lessons[activeGrLessonIdx];
    if (!lesson) {
      body.innerHTML = `<div class="p-4 text-sm text-theme-muted">Không có bài học phù hợp.</div>`;
      return;
    }
    body.innerHTML = `
      <div class="flex flex-wrap items-center gap-1.5">
        <button type="button" class="gr-band-btn pill-tab text-xs ${!grCefr ? 'active' : ''}" data-cefr="">Tất cả (${grCache.total_lessons} bài · ${grCache.total_drills} câu)</button>
        ${bands.map((b) => `<button type="button" class="gr-band-btn pill-tab text-xs ${grCefr === b.cefr ? 'active' : ''}" data-cefr="${escapeHtml(b.cefr)}">${escapeHtml(b.cefr)} (${b.count})</button>`).join('')}
      </div>
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-4 space-y-1.5 max-h-[540px] overflow-y-auto pr-1">
          ${lessons.map((l, i) => `
            <button type="button" class="gr-ls-btn w-full text-left p-2.5 rounded-xl border text-xs ${i === activeGrLessonIdx ? 'bg-indigo-600 text-white border-indigo-600 font-bold' : 'surface-subtle border-[var(--border-glass)]'}" data-idx="${i}">
              <span class="font-mono opacity-80">[${escapeHtml(l.cefr)}]</span> ${escapeHtml(l.title)}
            </button>
          `).join('')}
        </div>
        <div class="lg:col-span-8 space-y-4">
          <div class="p-4 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2">
            <div class="text-xs font-mono text-indigo-600 font-bold">${escapeHtml(lesson.cefr)} · ${escapeHtml(lesson.title_vi)}</div>
            <h2 class="text-base font-bold text-theme-primary">${escapeHtml(lesson.title)}</h2>
            <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] font-mono text-xs text-indigo-700">${escapeHtml(lesson.formula)}</div>
            <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(lesson.theory_vi)}</p>
            <div class="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-800 dark:text-amber-300"><strong>Bẫy cần tránh:</strong> ${escapeHtml(lesson.pitfall_vi)}</div>
          </div>
          <div class="space-y-3">
            ${(lesson.drills || []).map((d, qi) => {
              const fb = grLastResults[d.id];
              return `
                <div class="glass-card p-3.5 space-y-2">
                  <div class="text-xs sm:text-sm font-semibold text-theme-primary">${qi + 1}. ${escapeHtml(d.prompt)}</div>
                  <div class="grid grid-cols-2 gap-1.5">
                    ${(d.options || []).map((o) => `
                      <label class="flex items-center gap-1.5 text-xs p-2 rounded-lg surface-subtle cursor-pointer">
                        <input type="radio" name="gr-q-${escapeHtml(d.id)}" value="${escapeHtml(o)}" class="accent-indigo-600" ${fb?.user_answer === o ? 'checked' : ''} />
                        <span>${escapeHtml(o)}</span>
                      </label>
                    `).join('')}
                  </div>
                  ${fb ? `<div class="p-2 rounded-lg text-xs ${fb.is_correct ? 'bg-emerald-500/12 text-emerald-700' : 'bg-rose-500/12 text-rose-700'}">${fb.is_correct ? '✓ Chính xác! ' : `✗ Đáp án: ${escapeHtml(fb.sample_answer)}. `}${escapeHtml(fb.explanation_vi)}</div>` : ''}
                </div>
              `;
            }).join('')}
          </div>
          <button type="button" id="gr-grade-btn" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm font-bold">Chấm bài Ngữ pháp ${escapeHtml(lesson.cefr)}</button>
        </div>
      </div>
    `;
    body.querySelectorAll('.gr-band-btn').forEach((b) => b.addEventListener('click', () => {
      grCefr = b.dataset.cefr || '';
      activeGrLessonIdx = 0;
      mountUltraGrammarBody();
    }));
    body.querySelectorAll('.gr-ls-btn').forEach((b) => b.addEventListener('click', () => {
      activeGrLessonIdx = Number(b.dataset.idx);
      mountUltraGrammarBody();
    }));
    document.getElementById('gr-grade-btn')?.addEventListener('click', async () => {
      const answers = {};
      (lesson.drills || []).forEach((d) => {
        const val = body.querySelector(`input[name="gr-q-${CSS.escape(d.id)}"]:checked`)?.value || '';
        if (val) answers[d.id] = val;
      });
      const res = await window.OmniAPI.post('/api/ultra/grammar/grade', { lesson_id: lesson.id, answers });
      (res.results || []).forEach((r) => { grLastResults[r.id] = r; });
      toast(`Ngữ pháp ${lesson.cefr}: Đúng ${res.correct}/${res.total} câu`, res.correct === res.total ? 'success' : 'info');
      mountUltraGrammarBody();
    });
  }

  /* ---------------- 2. KNOWLEDGE ENGLISH & ESP (12 PATHWAYS) ---------------- */
  async function renderKnowledgeView() {
    const host = document.getElementById('ws-knowledge');
    if (!host) return;
    if (!knCache) {
      host.innerHTML = `<div class="luxury-card p-6 text-sm text-theme-muted">Đang tải 12 lộ trình Knowledge English &amp; ESP...</div>`;
      try {
        knCache = await window.OmniAPI.get('/api/ultra/knowledge');
      } catch (err) {
        host.innerHTML = `<div class="luxury-card p-6 text-rose-500 text-sm">Lỗi tải Knowledge English: ${escapeHtml(err.message)}</div>`;
        return;
      }
    }
    const topics = knCache.topics || [];
    if (!topics.length) return;
    if (activeKnIdx >= topics.length) activeKnIdx = 0;
    const t = topics[activeKnIdx];

    host.innerHTML = `
      <div class="luxury-card p-6 space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/12 text-emerald-700 border border-emerald-500/25 mb-1.5">
              Knowledge English &amp; ESP Pathways (12 Lĩnh vực)
            </span>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Tiếng Anh Chuyên Ngành &amp; Tri Thức Tổng Hợp</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-0.5">Khoa học, Công nghệ, Viễn thông, Kinh tế, Y sinh, Tâm lý, Nghệ thuật, Triết học &amp; Môi trường.</p>
          </div>
          <button type="button" id="kn-toggle-vi" class="pill-tab text-xs">${knShowVi ? 'Ẩn tóm tắt tiếng Việt' : 'Hiện tóm tắt tiếng Việt'}</button>
        </div>

        <div class="flex flex-wrap gap-1.5">
          ${topics.map((item, idx) => `
            <button type="button" class="kn-topic-btn pill-tab text-xs ${idx === activeKnIdx ? 'active' : ''}" data-idx="${idx}">
              ${escapeHtml(item.domain)}
            </button>
          `).join('')}
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-7 space-y-4">
            <div class="p-5 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="badge-cefr cefr-${escapeHtml(t.cefr.replace('+', ''))}">${escapeHtml(t.cefr)}</span>
                <div class="flex flex-wrap gap-1">
                  ${(t.esp_tags || []).map((tag) => `<span class="px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-600 text-[10px] font-mono">${escapeHtml(tag)}</span>`).join('')}
                </div>
              </div>
              <h2 class="text-lg font-bold text-theme-primary">${escapeHtml(t.title)}</h2>
              <div class="text-xs font-semibold text-indigo-600">${escapeHtml(t.title_vi)}</div>
              <p class="text-sm leading-relaxed text-theme-primary">${escapeHtml(t.passage_en)}</p>
              ${knShowVi ? `<div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs text-theme-secondary"><strong>Tóm tắt tiếng Việt:</strong> ${escapeHtml(t.summary_vi)}</div>` : ''}
              <div class="pt-1">${t.diagram_svg}</div>
            </div>

            <div class="p-4 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2.5">
              <h3 class="text-sm font-bold text-theme-primary">Thảo luận &amp; Luyện viết chuyên ngành</h3>
              <ul class="list-disc pl-5 text-xs text-theme-secondary space-y-1">
                ${(t.discussion || []).map((d) => `<li>${escapeHtml(d)}</li>`).join('')}
              </ul>
              <p class="text-xs font-semibold text-theme-primary pt-1">Đề bài viết: ${escapeHtml(t.writing_prompt)}</p>
              <textarea id="kn-write-box" rows="4" class="studio-input w-full p-2.5 text-xs" placeholder="Viết đoạn trả lời của bạn tại đây..."></textarea>
            </div>
          </div>

          <div class="lg:col-span-5 space-y-4">
            <div class="glass-card p-4 space-y-2.5">
              <h3 class="text-sm font-bold text-theme-primary">Thuật ngữ chuyên ngành</h3>
              ${(t.vocab || []).map((v) => `
                <div class="p-2.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-1">
                  <div class="flex items-center justify-between gap-2">
                    <div>
                      <strong class="text-sm text-theme-primary">${escapeHtml(v.word)}</strong>
                      <span class="text-xs font-mono text-theme-muted ml-1">${escapeHtml(v.ipa || '')}</span>
                      <span class="text-[11px] font-mono text-indigo-600 ml-1">(${escapeHtml(v.pos || '')})</span>
                    </div>
                    <button type="button" class="kn-tts-btn px-2 py-0.5 rounded-full surface-subtle text-[11px] font-bold" data-word="${escapeHtml(v.word)}">🔊 Nghe</button>
                  </div>
                  <div class="text-xs font-semibold text-emerald-600">${escapeHtml(v.meaning_vi)}</div>
                  <div class="text-[11px] text-theme-muted italic">${escapeHtml(v.example)}</div>
                </div>
              `).join('')}
            </div>

            <div class="glass-card p-4 space-y-3" id="kn-quiz-box">
              <h3 class="text-sm font-bold text-theme-primary">Kiểm tra đọc hiểu</h3>
              ${(t.quiz || []).map((q, qi) => `
                <div class="space-y-1.5" data-kn-q="${escapeHtml(q.id)}">
                  <div class="text-xs font-semibold text-theme-primary">${qi + 1}. ${escapeHtml(q.q)}</div>
                  ${(q.options || []).map((opt) => `
                    <label class="flex items-start gap-2 text-xs p-1.5 rounded-lg hover:bg-[var(--bg-subtle)] cursor-pointer">
                      <input type="radio" name="kn-q-${escapeHtml(q.id)}" value="${escapeHtml(opt)}" class="mt-0.5 accent-indigo-600" />
                      <span>${escapeHtml(opt)}</span>
                    </label>
                  `).join('')}
                  <div class="kn-q-fb hidden text-[11px] p-2 rounded-lg"></div>
                </div>
              `).join('')}
              <button type="button" id="kn-grade-quiz" class="btn-primary-gradient px-4 py-2 text-xs font-bold w-full">Kiểm tra đáp án</button>
            </div>
          </div>
        </div>
      </div>
    `;

    host.querySelectorAll('.kn-topic-btn').forEach((btn) => btn.addEventListener('click', () => {
      activeKnIdx = Number(btn.dataset.idx);
      renderKnowledgeView();
    }));
    document.getElementById('kn-toggle-vi')?.addEventListener('click', () => {
      knShowVi = !knShowVi;
      renderKnowledgeView();
    });
    host.querySelectorAll('.kn-tts-btn').forEach((btn) => btn.addEventListener('click', () => {
      window.OmniTTS?.playNeuralTts?.(btn.dataset.word, 'UK');
    }));
    document.getElementById('kn-grade-quiz')?.addEventListener('click', () => {
      let ok = 0;
      const qs = t.quiz || [];
      qs.forEach((q) => {
        const sel = host.querySelector(`input[name="kn-q-${CSS.escape(q.id)}"]:checked`)?.value || '';
        const right = sel === q.answer;
        if (right) ok++;
        const fb = host.querySelector(`[data-kn-q="${CSS.escape(q.id)}"] .kn-q-fb`);
        if (fb) {
          fb.classList.remove('hidden');
          fb.className = `kn-q-fb text-[11px] p-2 rounded-lg ${right ? 'bg-emerald-500/12 text-emerald-700' : 'bg-rose-500/12 text-rose-700'}`;
          fb.textContent = (right ? '✓ Chính xác! ' : `✗ Đáp án đúng: ${q.answer}. `) + (q.exp_vi || '');
        }
      });
      toast(`Knowledge English: Đúng ${ok}/${qs.length} câu`, ok === qs.length ? 'success' : 'info');
    });
    renderLucide();
  }

  /* ---------------- 3. K12 GRADES 2-5 SEMESTER 1 & COVERAGE MATRIX ---------------- */
  async function openK12RevisionOverlay(grade = null) {
    if (grade) activeK12Grade = Number(grade);
    const host = document.getElementById('ws-k12');
    if (!host) return;
    if (!k12RevCache) {
      k12RevCache = await window.OmniAPI.get('/api/ultra/k12-revision');
    }
    const packs = k12RevCache.packs || [];
    const matrix = k12RevCache.coverage_matrix || [];
    const pack = packs.find((p) => Number(p.grade) === activeK12Grade) || packs[0];
    if (!pack) return;

    host.innerHTML = `
      <div class="luxury-card p-6 space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <button type="button" id="k12-rev-back" class="pill-tab text-xs mb-2">← Quay lại K12 &amp; Mầm non</button>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Ôn tập Học kỳ 1 (Lớp 2–5) &amp; Ma trận Phổ thông K12</h1>
            <p class="text-xs text-theme-muted mt-0.5">${escapeHtml(pack.attribution)}</p>
          </div>
          <div class="flex flex-wrap gap-1.5">
            ${[2, 3, 4, 5].map((g) => `<button type="button" class="k12-rev-g-btn pill-tab text-xs ${activeK12Grade === g ? 'active' : ''}" data-grade="${g}">Lớp ${g} · HK1</button>`).join('')}
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-6 space-y-4">
            <div class="p-4 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2.5">
              <h2 class="text-base font-bold text-theme-primary">${escapeHtml(pack.title)}</h2>
              ${(pack.units || []).map((u) => `
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs">
                  <strong>${escapeHtml(u.unit)} · ${escapeHtml(u.title)}</strong>
                  <div class="text-theme-muted mt-0.5">${escapeHtml(u.focus)}</div>
                </div>
              `).join('')}
            </div>

            <div class="p-4 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2">
              <h3 class="text-sm font-bold text-theme-primary">Từ vựng &amp; Ngữ pháp trọng tâm HK1</h3>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                ${(pack.vocab || []).map((v) => `
                  <div class="p-2 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs">
                    <strong>${escapeHtml(v.word)}</strong> <span class="font-mono text-theme-muted">${escapeHtml(v.ipa)}</span>
                    <div class="text-emerald-600 font-semibold">${escapeHtml(v.meaning_vi)}</div>
                  </div>
                `).join('')}
              </div>
              <ul class="list-disc pl-5 text-xs text-theme-secondary space-y-1 pt-1">
                ${(pack.grammar || []).map((g) => `<li><strong>${escapeHtml(g.point)}:</strong> ${escapeHtml(g.rule_vi)}</li>`).join('')}
              </ul>
            </div>
          </div>

          <div class="lg:col-span-6 space-y-4" id="k12-rev-quiz-pane">
            ${[{ key: 'midterm', label: 'Kiểm tra Giữa kỳ 1 (Midterm)', list: pack.midterm_quiz }, { key: 'final', label: 'Kiểm tra Cuối kỳ 1 (Final)', list: pack.final_quiz }].map((sec) => `
              <div class="glass-card p-4 space-y-2.5">
                <h3 class="text-sm font-bold text-theme-primary">${sec.label}</h3>
                ${(sec.list || []).map((q, qi) => `
                  <div class="space-y-1" data-k12q="${escapeHtml(q.id)}">
                    <div class="text-xs font-semibold text-theme-primary">${qi + 1}. ${escapeHtml(q.q)}</div>
                    <div class="grid grid-cols-2 gap-1.5">
                      ${(q.options || []).map((o) => `
                        <label class="flex items-center gap-1.5 text-xs p-1.5 rounded-lg bg-[var(--bg-subtle)] cursor-pointer">
                          <input type="radio" name="k12q-${escapeHtml(q.id)}" value="${escapeHtml(o)}" class="accent-indigo-600" />
                          <span>${escapeHtml(o)}</span>
                        </label>
                      `).join('')}
                    </div>
                    <div class="k12q-fb hidden text-[11px] p-1.5 rounded-lg"></div>
                  </div>
                `).join('')}
              </div>
            `).join('')}
            <button type="button" id="k12-rev-grade-btn" class="btn-primary-gradient px-5 py-2.5 text-xs font-bold w-full">Chấm bài Giữa kỳ &amp; Cuối kỳ 1</button>
          </div>
        </div>

        <div class="space-y-3 pt-2 border-t border-[var(--border-glass)]">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h3 class="text-sm font-bold text-theme-primary">Gói Tương tác 13 Cấp Mầm non → Lớp 12 (Phonics · Stories · Units)</h3>
            <div class="flex flex-wrap gap-1">
              ${(k12RevCache.stage_packs || []).map((sp) => `
                <button type="button" class="k12-stage-pill pill-tab text-[11px] ${Number(sp.stage_order) === activeStageOrder ? 'active' : ''}" data-stage="${Number(sp.stage_order)}">${escapeHtml(sp.grade_label)}</button>
              `).join('')}
            </div>
          </div>
          ${(() => {
            const st = (k12RevCache.stage_packs || []).find((s) => Number(s.stage_order) === activeStageOrder) || (k12RevCache.stage_packs || [])[0];
            if (!st) return '';
            return `
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)]">
                <div class="space-y-2">
                  <div class="text-xs font-bold text-indigo-600">${escapeHtml(st.grade_label)} · ${escapeHtml(st.curriculum)}</div>
                  ${(st.phonics_songs || []).map((p) => `
                    <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs space-y-0.5">
                      <div class="font-bold text-theme-primary">${escapeHtml(p.letter)} ${escapeHtml(p.sound)}</div>
                      <div>${escapeHtml(p.chant)}</div>
                      <div class="text-emerald-600 font-semibold">${escapeHtml(p.action)}</div>
                    </div>
                  `).join('')}
                </div>
                <div class="space-y-2">
                  ${(st.stories || []).map((story) => `
                    <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs space-y-1">
                      <div class="font-bold text-rose-600">📖 ${escapeHtml(story.title)}</div>
                      ${(story.lines || []).map((ln) => `<div><strong>${escapeHtml(ln.en)}</strong> — <span class="text-theme-muted">${escapeHtml(ln.vi)}</span></div>`).join('')}
                    </div>
                  `).join('')}
                  <div class="flex flex-wrap gap-1.5 pt-1">
                    ${(st.vocab || []).map((v) => `<span class="px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-700 text-[11px] font-semibold">${escapeHtml(v.word)}: ${escapeHtml(v.meaning_vi)}</span>`).join('')}
                  </div>
                </div>
              </div>
            `;
          })()}
        </div>

        <div class="space-y-2 pt-2 border-t border-[var(--border-glass)]">
          <h3 class="text-sm font-bold text-theme-primary">Ma trận Bao phủ Chương trình Mầm non → Lớp 12</h3>
          <div class="overflow-x-auto">
            <table class="w-full text-xs border-collapse border border-[var(--border-glass)]">
              <thead>
                <tr class="bg-[var(--bg-subtle)]">
                  <th class="p-2 border border-[var(--border-glass)] text-left">Cấp / Lớp</th>
                  <th class="p-2 border border-[var(--border-glass)] text-left">Chương trình</th>
                  <th class="p-2 border border-[var(--border-glass)] text-left">Học kỳ</th>
                  <th class="p-2 border border-[var(--border-glass)] text-left">Units / Bài</th>
                  <th class="p-2 border border-[var(--border-glass)] text-left">Kỹ năng</th>
                  <th class="p-2 border border-[var(--border-glass)] text-left">Đánh giá</th>
                </tr>
              </thead>
              <tbody>
                ${matrix.map((m) => `
                  <tr>
                    <td class="p-2 border border-[var(--border-glass)] font-bold">${escapeHtml(m.grade_label)}</td>
                    <td class="p-2 border border-[var(--border-glass)]">${escapeHtml(m.curriculum)}</td>
                    <td class="p-2 border border-[var(--border-glass)]">${escapeHtml(m.semester)}</td>
                    <td class="p-2 border border-[var(--border-glass)] font-mono">${m.unit_count}U / ${m.lesson_count}L</td>
                    <td class="p-2 border border-[var(--border-glass)]">${escapeHtml((m.skills || []).join(', '))}</td>
                    <td class="p-2 border border-[var(--border-glass)]">${escapeHtml(m.assessment_status)}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById('k12-rev-back')?.addEventListener('click', () => window.OmniModulesV12?.renderK12View?.());
    host.querySelectorAll('.k12-rev-g-btn').forEach((b) => b.addEventListener('click', () => openK12RevisionOverlay(Number(b.dataset.grade))));
    host.querySelectorAll('.k12-stage-pill').forEach((b) => b.addEventListener('click', () => {
      activeStageOrder = Number(b.dataset.stage);
      openK12RevisionOverlay();
    }));
    document.getElementById('k12-rev-grade-btn')?.addEventListener('click', () => {
      const allQs = [...(pack.midterm_quiz || []), ...(pack.final_quiz || [])];
      let ok = 0;
      allQs.forEach((q) => {
        const val = host.querySelector(`input[name="k12q-${CSS.escape(q.id)}"]:checked`)?.value || '';
        const right = val === q.answer;
        if (right) ok++;
        const fb = host.querySelector(`[data-k12q="${CSS.escape(q.id)}"] .k12q-fb`);
        if (fb) {
          fb.classList.remove('hidden');
          fb.className = `k12q-fb text-[11px] p-1.5 rounded-lg ${right ? 'bg-emerald-500/12 text-emerald-700' : 'bg-rose-500/12 text-rose-700'}`;
          fb.textContent = (right ? '✓ Đúng! ' : `✗ Đáp án: ${q.answer}. `) + (q.exp_vi || '');
        }
      });
      toast(`Lớp ${pack.grade} HK1: Đúng ${ok}/${allQs.length} câu`, ok === allQs.length ? 'success' : 'info');
    });
    renderLucide();
  }

  /* ---------------- 4. FULL 104-UNIT INTERACTIVE PRESCHOOL-K12 STUDIO (SEM 1 & 2) ---------------- */
  let k12UnitsCache = null;
  let k12UnitGrade = 2;
  let k12UnitSem = 1;
  let activeK12UnitId = null;

  async function openK12UnitsStudio(gradeOrder = null, semester = null) {
    if (gradeOrder !== null && gradeOrder !== undefined) k12UnitGrade = Number(gradeOrder);
    if (semester === 1 || semester === 2) k12UnitSem = Number(semester);
    if (window.OmniRouter?.go) {
      window.OmniRouter.go('k12');
    }
    const host = document.getElementById('ws-k12');
    if (!host) return;
    host.innerHTML = `<div class="luxury-card p-6 text-xs text-theme-muted">Đang tải 104 Units Chương trình Mầm non → Lớp 12 (HK1 &amp; HK2)...</div>`;

    if (!k12UnitsCache) {
      k12UnitsCache = await window.OmniAPI.get('/api/ultra/k12-units');
    }
    const allUnits = k12UnitsCache.units || [];
    const grades = k12UnitsCache.grades || [];
    const prog = k12UnitsCache.progress || {};
    const filtered = allUnits.filter((u) => Number(u.grade_order) === k12UnitGrade && Number(u.semester) === k12UnitSem);
    const activeUnit = filtered.find((u) => u.id === activeK12UnitId) || filtered[0] || allUnits[0];
    if (activeUnit) activeK12UnitId = activeUnit.id;

    const listening = activeUnit?.skills?.listening || {};
    const grammar = activeUnit?.grammar || {};
    const pron = activeUnit?.pronunciation || {};

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-6 space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div class="flex flex-wrap items-center gap-2 mb-1.5">
              <button type="button" id="k12-units-back" class="pill-tab text-xs">← Tổng quan K12</button>
              <button type="button" id="k12-units-s1matrix" class="pill-tab text-xs">📊 Ma trận &amp; HK1 Lớp 2–5</button>
            </div>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Chương trình Mầm non → Lớp 12 (104 Units · HK1 &amp; HK2)</h1>
            <p class="text-xs text-theme-muted mt-0.5">${escapeHtml(activeUnit?.attribution || 'Đủ 8 Units/lớp với Từ vựng IPA, Ngữ pháp, Phát âm, 4 Kỹ năng & Bài chấm XP.')}</p>
          </div>
          <div class="inline-flex p-1 rounded-full bg-[var(--bg-subtle)] hairline-border text-xs">
            <button type="button" class="k12-sem-btn px-3.5 py-1.5 rounded-full font-bold ${k12UnitSem === 1 ? 'bg-carbon text-white' : 'text-theme-muted'}" data-sem="1">Học kỳ 1 (HK1)</button>
            <button type="button" class="k12-sem-btn px-3.5 py-1.5 rounded-full font-bold ${k12UnitSem === 2 ? 'bg-carbon text-white' : 'text-theme-muted'}" data-sem="2">Học kỳ 2 (HK2)</button>
          </div>
        </div>

        <div class="flex flex-wrap gap-1.5 pb-2 border-b border-[var(--border-glass)]">
          ${grades.map((g) => `
            <button type="button" class="k12-ugrade-btn px-3 py-1 rounded-full text-xs font-bold transition ${Number(g.grade_order) === k12UnitGrade ? 'bg-indigo-600 text-white' : 'surface-subtle hairline-border text-theme-secondary'}" data-grade="${Number(g.grade_order)}">
              ${escapeHtml(g.grade_label)} (${escapeHtml(g.cefr)})
            </button>
          `).join('')}
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          ${filtered.map((u) => {
            const st = prog[u.id];
            const isSel = activeUnit && u.id === activeUnit.id;
            return `
              <button type="button" class="k12-unit-pick k12-unit-card p-3.5 text-left space-y-1.5 ${isSel ? 'ring-2 ring-indigo-600' : ''}" data-uid="${escapeHtml(u.id)}">
                <div class="flex items-center justify-between gap-2 text-[11px] font-mono">
                  <span class="font-bold text-indigo-600">Unit ${u.unit_number} · HK${u.semester}</span>
                  ${st?.completed ? `<span class="text-emerald-600 font-bold">✓ ${st.best_score}%</span>` : `<span class="text-theme-muted">${escapeHtml(u.cefr)}</span>`}
                </div>
                <div class="text-xs sm:text-sm font-bold text-theme-primary leading-snug">${escapeHtml(u.title)}</div>
                <div class="text-[11px] text-theme-muted truncate">${escapeHtml(u.title_vi)}</div>
              </button>
            `;
          }).join('')}
        </div>

        ${activeUnit ? `
          <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 pt-2 border-t border-[var(--border-glass)]">
            <div class="lg:col-span-7 space-y-4">
              <div>${activeUnit.illustration_svg || ''}</div>
              <div class="p-4 rounded-2xl surface-subtle space-y-2">
                <div class="flex items-center justify-between gap-2">
                  <h2 class="text-base font-bold text-theme-primary">${escapeHtml(activeUnit.title)}</h2>
                  <span class="badge-cefr cefr-${escapeHtml((activeUnit.cefr || 'A1').replace('+',''))}">${escapeHtml(activeUnit.cefr)}</span>
                </div>
                <p class="text-xs text-theme-muted">${escapeHtml(activeUnit.curriculum)} · ${escapeHtml(activeUnit.attribution)}</p>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                  ${(activeUnit.vocab || []).map((v) => `
                    <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs flex items-start justify-between gap-2">
                      <div class="min-w-0">
                        <div><strong>${escapeHtml(v.word)}</strong> <span class="font-mono text-theme-muted">${escapeHtml(v.ipa || '')}</span></div>
                        <div class="text-emerald-600 font-semibold">${escapeHtml(v.meaning_vi)}</div>
                        <div class="text-[11px] text-theme-muted mt-0.5">${escapeHtml(v.example || '')}</div>
                      </div>
                      <button type="button" class="k12-tts-btn px-2 py-1 rounded-lg surface-subtle text-[11px] shrink-0" data-word="${escapeHtml(v.word)}">🔊</button>
                    </div>
                  `).join('')}
                </div>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div class="p-4 rounded-2xl surface-subtle text-xs space-y-1">
                  <div class="font-bold text-indigo-600">📘 Ngữ pháp trọng tâm</div>
                  <div class="font-semibold text-theme-primary">${escapeHtml(grammar.pattern || '')}</div>
                  <div class="text-theme-muted">${escapeHtml(grammar.rule_vi || '')}</div>
                </div>
                <div class="p-4 rounded-2xl surface-subtle text-xs space-y-1">
                  <div class="font-bold text-cyan-600">🗣️ Phát âm (IPA Focus)</div>
                  <div class="font-semibold text-theme-primary">${escapeHtml(pron.focus || '')}</div>
                  <div class="text-theme-muted">${escapeHtml(pron.tip_vi || '')}</div>
                </div>
              </div>

              <div class="p-4 rounded-2xl surface-subtle text-xs space-y-2.5">
                <div class="font-bold text-theme-primary">🎧 4 Kỹ năng Thực hành (Listening • Reading • Speaking • Writing)</div>
                ${listening.audio_url ? `<audio controls preload="none" src="${escapeHtml(listening.audio_url)}" class="w-full h-9"></audio>` : ''}
                ${listening.script ? `<details><summary class="cursor-pointer font-semibold text-indigo-600">Xem Transcript bài nghe (${escapeHtml(listening.voice || 'Neural')})</summary><p class="mt-1 text-theme-secondary leading-relaxed">${escapeHtml(listening.script)}</p></details>` : ''}
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] whitespace-pre-line leading-relaxed text-theme-secondary">${escapeHtml(activeUnit.skills?.reading || '')}</div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]"><strong>🎤 Speaking:</strong> ${escapeHtml(activeUnit.skills?.speaking || '')}</div>
                  <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]"><strong>✍️ Writing:</strong> ${escapeHtml(activeUnit.skills?.writing || '')}</div>
                </div>
              </div>
            </div>

            <div class="lg:col-span-5 space-y-3">
              <div class="glass-card p-4 space-y-3" id="k12-unit-quiz-box">
                <h3 class="text-sm font-bold text-theme-primary">✅ Kiểm tra Unit ${activeUnit.unit_number} (${activeUnit.quiz?.length || 0} câu)</h3>
                ${(activeUnit.quiz || []).map((q, qi) => `
                  <div class="space-y-1.5" data-k12uq="${escapeHtml(q.id)}">
                    <div class="text-xs font-semibold text-theme-primary">${qi + 1}. ${escapeHtml(q.question)}</div>
                    <div class="space-y-1">
                      ${(q.options || []).map((o) => `
                        <label class="flex items-center gap-2 text-xs p-2 rounded-xl bg-[var(--bg-subtle)] cursor-pointer hover:border-indigo-400">
                          <input type="radio" name="k12uq-${escapeHtml(q.id)}" value="${escapeHtml(o)}" class="accent-indigo-600" />
                          <span>${escapeHtml(o)}</span>
                        </label>
                      `).join('')}
                    </div>
                    <div class="k12uq-fb hidden text-[11px] p-2 rounded-lg"></div>
                  </div>
                `).join('')}
                <button type="button" id="k12-unit-submit-btn" class="btn-primary-gradient px-5 py-2.5 text-xs font-bold w-full">Nộp bài &amp; Lưu XP tiến độ</button>
              </div>
            </div>
          </div>
        ` : ''}
      </div>
    `;

    document.getElementById('k12-units-back')?.addEventListener('click', () => window.OmniModulesV12?.renderK12View?.());
    document.getElementById('k12-units-s1matrix')?.addEventListener('click', () => openK12RevisionOverlay());
    host.querySelectorAll('.k12-sem-btn').forEach((b) => b.addEventListener('click', () => openK12UnitsStudio(k12UnitGrade, Number(b.dataset.sem))));
    host.querySelectorAll('.k12-ugrade-btn').forEach((b) => b.addEventListener('click', () => openK12UnitsStudio(Number(b.dataset.grade), k12UnitSem)));
    host.querySelectorAll('.k12-unit-pick').forEach((b) => b.addEventListener('click', () => {
      activeK12UnitId = b.dataset.uid;
      openK12UnitsStudio(k12UnitGrade, k12UnitSem);
    }));
    host.querySelectorAll('.k12-tts-btn').forEach((b) => b.addEventListener('click', () => window.OmniTTS?.playWordAccent?.(b.dataset.word, 'UK', false)));
    document.getElementById('k12-unit-submit-btn')?.addEventListener('click', async () => {
      if (!activeUnit) return;
      const answers = {};
      (activeUnit.quiz || []).forEach((q) => {
        const picked = host.querySelector(`input[name="k12uq-${CSS.escape(q.id)}"]:checked`)?.value || '';
        answers[q.id] = picked;
      });
      const res = await window.OmniAPI.post('/api/ultra/k12-units/grade', { lesson_id: activeUnit.id, answers });
      (res.results || []).forEach((r) => {
        const fb = host.querySelector(`[data-k12uq="${CSS.escape(r.id)}"] .k12uq-fb`);
        if (fb) {
          fb.classList.remove('hidden');
          fb.className = `k12uq-fb text-[11px] p-2 rounded-lg ${r.is_correct ? 'bg-emerald-500/12 text-emerald-700' : 'bg-rose-500/12 text-rose-700'}`;
          fb.textContent = (r.is_correct ? '✓ Chính xác! ' : `✗ Đáp án: ${r.answer}. `) + (r.explanation_vi || '');
        }
      });
      k12UnitsCache = null;
      toast(`${activeUnit.title}: Đúng ${res.correct}/${res.total} (+${res.xp_gained || 0} XP)`, res.correct === res.total ? 'success' : 'info');
    });
    renderLucide();
  }

  window.OmniUltra = {
    renderWritingAcademyView,
    renderKnowledgeView,
    openK12RevisionOverlay,
    openK12UnitsStudio,
  };
})();
