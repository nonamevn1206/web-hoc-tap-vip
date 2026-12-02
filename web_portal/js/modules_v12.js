/* ==========================================================================
   OmniEnglish AI V14 — Dedicated Views:
   1. Mầm non & K12 (Global Success Lớp 1-12 + Đề THPTQG)
   2. Tài liệu & Đề cương (+ Ngữ pháp A1-C2 & 120 Bài 4 Kỹ năng)
   3. Gói thành viên & VietQR Checkout (Zero Beta/Trial Switches!)
   4. Quản trị Admin (Strict Role === 'admin' Guarded Console)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, toast, confetti, renderLucide } = window.OmniUI;

  let k12Stage = '';
  let k12Data = { lessons: [], school_exams: [] };
  let k12QuizStreak = 0;

  let guideCategory = '';
  let guideQuery = '';
  let guideSubMode = 'guides'; // 'guides' | 'grammar' | 'tracks'
  let guidesCache = [];

  /* ========================================================================
     1. MẦM NON & K12 (GLOBAL SUCCESS LỚP 1-12 + THPTQG)
     ======================================================================== */
  async function renderK12View(stageFilter = null) {
    if (stageFilter !== null && stageFilter !== undefined) k12Stage = String(stageFilter || '');
    const host = document.getElementById('ws-k12');
    if (!host) return;

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-7 space-y-5">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/12 text-amber-700 border border-amber-500/25 mb-2">
              <i data-lucide="graduation-cap" class="w-3.5 h-3.5"></i>
              <span>Chương trình Bộ GD&amp;ĐT • Global Success Lớp 1–12 &amp; Mầm non</span>
            </span>
            <h1 class="text-2xl sm:text-3xl font-bold tracking-tight text-theme-primary">Tiếng Anh Mầm Non &amp; Phổ Thông K12</h1>
            <p class="text-sm text-theme-muted mt-1">Từ Phonics vui nhộn cho bé 3–5 tuổi đến trọn bộ Global Success Lớp 1–12 và luyện đề THPT Quốc gia 9+.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            ${[
              { id: '', label: 'Tất cả cấp học' },
              { id: 'preschool', label: 'Mầm non (3–5t)' },
              { id: 'primary', label: 'Tiểu học (Lớp 1–5)' },
              { id: 'secondary', label: 'THCS (Lớp 6–9)' },
              { id: 'highschool', label: 'THPT & THPTQG' },
            ].map((s) => `
              <button class="k12-stage-btn px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${k12Stage === s.id ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary'}" data-stage="${s.id}">${s.label}</button>
            `).join('')}
          </div>
        </div>
      </div>

      <div id="k12-lessons-grid" class="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div class="omni-skeleton h-56"></div>
        <div class="omni-skeleton h-56"></div>
      </div>

      <div id="k12-school-exams-box" class="luxury-card p-6 space-y-4"></div>
    `;

    host.querySelectorAll('.k12-stage-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderK12View(btn.dataset.stage || ''));
    });

    try {
      const url = k12Stage ? `/api/k12/curriculum?stage=${encodeURIComponent(k12Stage)}` : '/api/k12/curriculum';
      k12Data = await window.OmniAPI.get(url);
    } catch (err) {
      toast(err.message || 'Không tải được dữ liệu K12.', 'error');
      k12Data = { lessons: [], school_exams: [] };
    }

    const grid = document.getElementById('k12-lessons-grid');
    if (grid) {
      const lessons = k12Data.lessons || [];
      grid.innerHTML = lessons.map((les, lIdx) => {
        const badgeColor = les.stage === 'preschool'
          ? 'bg-pink-500/12 text-pink-600 border-pink-500/25'
          : les.stage === 'primary'
            ? 'bg-emerald-500/12 text-emerald-700 border-emerald-500/25'
            : les.stage === 'secondary'
              ? 'bg-sky-500/12 text-sky-700 border-sky-500/25'
              : 'bg-indigo-500/12 text-indigo-700 border-indigo-500/25';

        const vocabHtml = (les.vocab || []).map((v) => `
          <button type="button" class="k12-word-btn group flex items-center justify-between gap-2 p-2.5 rounded-2xl surface-subtle hover:border-indigo-500/40 text-left transition" data-word="${escapeHtml(v.word)}" data-sent="${escapeHtml(v.sentence || v.word)}">
            <div class="flex items-center gap-2.5 min-w-0">
              <span class="text-xl shrink-0 mag-icon">${escapeHtml(v.emoji || '📘')}</span>
              <div class="min-w-0">
                <div class="text-sm font-bold text-theme-primary truncate">${escapeHtml(v.word)} <span class="text-[11px] font-mono font-normal text-theme-muted">${escapeHtml(v.ipa || '')}</span></div>
                <div class="text-[11px] text-theme-muted truncate">${escapeHtml(v.meaning_vi || '')}</div>
              </div>
            </div>
            <span class="text-xs px-2 py-1 rounded-full bg-[var(--bg-elevated-solid)] hairline-border text-indigo-600 shrink-0">▶ Nghe</span>
          </button>
        `).join('');

        const quizHtml = (les.quiz || []).map((q, qIdx) => `
          <div class="p-3 rounded-2xl bg-[var(--bg-subtle)] space-y-2" data-k12-quiz="${lIdx}-${qIdx}" data-ans="${q.ans}">
            <div class="text-xs font-semibold text-theme-primary">${escapeHtml(q.q)}</div>
            <div class="grid grid-cols-2 gap-1.5">
              ${(q.options || []).map((opt, oIdx) => `
                <button type="button" class="k12-opt-btn px-2.5 py-1.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs font-medium text-theme-primary hover:border-indigo-500 text-left transition" data-idx="${oIdx}">
                  ${escapeHtml(opt)}
                </button>
              `).join('')}
            </div>
          </div>
        `).join('');

        return `
          <article class="luxury-card p-5 space-y-4 flex flex-col justify-between">
            <div class="space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="px-2.5 py-1 rounded-full text-[11px] font-semibold border ${badgeColor}">${escapeHtml(les.grade_label)}</span>
                <span class="font-mono text-[11px] text-theme-muted">${escapeHtml(les.cefr || 'A1')}</span>
              </div>
              <div>
                <h3 class="text-base font-bold text-theme-primary">${escapeHtml(les.title_vi || les.title)}</h3>
                <p class="text-xs text-theme-muted font-mono mt-0.5">${escapeHtml(les.title)}</p>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">${vocabHtml}</div>
            </div>
            ${quizHtml ? `<div class="pt-3 border-t border-[var(--border-glass)] space-y-2.5">${quizHtml}</div>` : ''}
          </article>
        `;
      }).join('') || `<div class="col-span-full luxury-card p-6 text-sm text-theme-muted">Chưa có bài học cho cấp độ này.</div>`;

      grid.querySelectorAll('.k12-word-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniTTS?.playWordAccent?.(btn.dataset.word, 'US', false);
        });
      });

      grid.querySelectorAll('.k12-opt-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const box = btn.closest('[data-k12-quiz]');
          if (!box || box.dataset.done === '1') return;
          box.dataset.done = '1';
          const expected = Number(box.dataset.ans);
          const picked = Number(btn.dataset.idx);
          const opts = box.querySelectorAll('.k12-opt-btn');
          opts.forEach((o, i) => {
            if (i === expected) o.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
            else if (i === picked && picked !== expected) o.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
          });
          if (picked === expected) {
            k12QuizStreak += 1;
            window.OmniSFX?.play?.('success');
            if (k12QuizStreak > 0 && k12QuizStreak % 3 === 0) {
              window.OmniMascot?.celebrateCombo?.(k12QuizStreak);
            }
            window.OmniAPI.post('/api/study/log', { skill: 'k12', minutes_spent: 1, xp_earned: 10 }).catch(() => {});
          } else {
            k12QuizStreak = 0;
            window.OmniSFX?.play?.('error');
          }
        });
      });
    }

    const schoolBox = document.getElementById('k12-school-exams-box');
    if (schoolBox) {
      const exams = k12Data.school_exams || [];
      schoolBox.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-lg font-bold text-theme-primary">Kho Đề Thi Thử THPT Quốc Gia (${exams.length} Đề Chuẩn Bộ GD&amp;ĐT)</h2>
            <p class="text-xs text-theme-muted mt-0.5">Bấm vào bất kỳ đề nào để vào Phòng Thi Chống Gian Lận kèm chấm điểm và giải thích tiếng Việt.</p>
          </div>
          <button id="k12-open-school-exams" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-semibold hover:opacity-90 transition">Xem toàn bộ Đề THPTQG →</button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          ${exams.slice(0, 6).map((ex) => `
            <button type="button" class="k12-exam-jump p-4 rounded-2xl surface-subtle hover:border-indigo-500/50 text-left space-y-1 transition" data-id="${ex.id}">
              <div class="text-xs font-mono text-indigo-600">${escapeHtml(ex.difficulty_label || 'THPTQG')} • ${ex.duration_mins} phút</div>
              <div class="text-sm font-bold text-theme-primary line-clamp-1">${escapeHtml(ex.title)}</div>
              <div class="text-[11px] text-theme-muted line-clamp-1">${escapeHtml(ex.subtitle_vi || '50 câu trắc nghiệm chuẩn cấu trúc')}</div>
            </button>
          `).join('')}
        </div>
      `;
      document.getElementById('k12-open-school-exams')?.addEventListener('click', () => window.OmniRouter?.go('exams', 'SCHOOL'));
      schoolBox.querySelectorAll('.k12-exam-jump').forEach((btn) => {
        btn.addEventListener('click', () => window.OmniRouter?.go('exams', 'SCHOOL'));
      });
    }

    renderLucide();
  }

  /* ========================================================================
     2. TÀI LIỆU & ĐỀ CƯƠNG (+ NGỮ PHÁP A1-C2 & 120 BÀI 4 KỸ NĂNG)
     ======================================================================== */
  async function renderStudyGuidesView(subMode = null) {
    if (subMode && ['guides', 'grammar', 'tracks'].includes(subMode)) {
      guideSubMode = subMode;
    }
    const host = document.getElementById('ws-study-guides');
    if (!host) return;

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-7 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/12 text-indigo-700 border border-indigo-500/25 mb-2">
              <i data-lucide="file-text" class="w-3.5 h-3.5"></i>
              <span>Kho Đề Cương Tổng Hợp • IELTS • TOEIC • Aptis • THPTQG</span>
            </span>
            <h1 class="text-2xl sm:text-3xl font-bold tracking-tight text-theme-primary">Tài Liệu &amp; Đề Cương Chuyên Sâu</h1>
            <p class="text-sm text-theme-muted mt-1">Bí kíp giải bẫy phòng thi, 60 chuyên đề Ngữ pháp A1–C2 và Lộ trình 120 bài luyện 4 kỹ năng.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'guides' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="guides">Tài liệu &amp; Đề cương (24)</button>
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'grammar' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="grammar">Ngữ pháp A1–C2 (60)</button>
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'tracks' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="tracks">Lộ trình 120 Bài</button>
          </div>
        </div>
      </div>

      <div id="sg-guides-pane" class="${guideSubMode === 'guides' ? 'space-y-4' : 'hidden'}"></div>
      <section id="view-grammar" class="${guideSubMode === 'grammar' ? 'space-y-6' : 'hidden'}"></section>
      <section id="view-tracks" class="${guideSubMode === 'tracks' ? 'space-y-6' : 'hidden'}"></section>
    `;

    host.querySelectorAll('.sg-sub-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderStudyGuidesView(btn.dataset.mode));
    });

    if (guideSubMode === 'grammar') {
      await window.OmniGrammar?.renderGrammarView?.();
      renderLucide();
      return;
    }
    if (guideSubMode === 'tracks') {
      await window.OmniTracks?.renderTracksView?.();
      renderLucide();
      return;
    }

    const pane = document.getElementById('sg-guides-pane');
    if (!pane) return;

    const cats = ['', 'IELTS', 'TOEIC', 'Aptis', 'THPTQG', 'K12', 'IPA & Ngữ pháp'];
    pane.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap gap-1.5">
          ${cats.map((c) => `
            <button class="sg-cat-btn px-3 py-1.5 rounded-full text-xs font-semibold ${guideCategory === c ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary'}" data-cat="${escapeHtml(c)}">${c || 'Tất cả'}</button>
          `).join('')}
        </div>
        <input id="sg-search-input" type="search" value="${escapeHtml(guideQuery)}" placeholder="Tìm bí kíp (vd: True False, Đảo ngữ, Part 5)..." class="studio-input px-3.5 py-2 text-xs w-full sm:w-72" />
      </div>
      <div id="sg-cards-grid" class="grid grid-cols-1 lg:grid-cols-2 gap-5"></div>
    `;

    if (!guidesCache.length || guideCategory || guideQuery) {
      const qs = new URLSearchParams();
      if (guideCategory) qs.set('category', guideCategory);
      if (guideQuery) qs.set('q', guideQuery);
      try {
        const res = await window.OmniAPI.get(`/api/study-guides?${qs.toString()}`);
        guidesCache = res.guides || [];
      } catch (err) {
        guidesCache = [];
        toast(err.message, 'error');
      }
    }

    const grid = document.getElementById('sg-cards-grid');
    if (grid) {
      grid.innerHTML = guidesCache.map((g, idx) => `
        <article class="luxury-card p-5 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-500/12 text-indigo-700 border border-indigo-500/20">${escapeHtml(g.category)}</span>
            <span class="font-mono text-[11px] text-theme-muted">${escapeHtml(g.cefr || 'B1')}</span>
          </div>
          <h3 class="text-base font-bold text-theme-primary">${escapeHtml(g.title)}</h3>
          <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(g.summary_vi)}</p>
          <div class="space-y-2.5 pt-2 border-t border-[var(--border-glass)]">
            ${(g.sections || []).map((sec) => `
              <div class="p-3 rounded-2xl bg-[var(--bg-subtle)] space-y-1.5">
                <div class="text-xs font-bold text-theme-primary">${escapeHtml(sec.heading)}</div>
                <ul class="space-y-1 text-xs text-theme-secondary list-disc pl-4">
                  ${(sec.bullets || []).map((b) => `<li>${escapeHtml(b)}</li>`).join('')}
                </ul>
              </div>
            `).join('')}
          </div>
          <div class="flex justify-end pt-1">
            <button type="button" class="sg-copy-btn px-3 py-1 rounded-full surface-subtle text-[11px] font-semibold text-theme-primary hover:border-carbon" data-idx="${idx}">Sao chép đề cương</button>
          </div>
        </article>
      `).join('') || `<div class="col-span-full luxury-card p-6 text-sm text-theme-muted">Không tìm thấy tài liệu phù hợp.</div>`;

      grid.querySelectorAll('.sg-copy-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const item = guidesCache[Number(btn.dataset.idx)];
          if (!item) return;
          const plain = `${item.title}\n${item.summary_vi}\n` + (item.sections || []).map((s) => `\n${s.heading}\n- ${(s.bullets || []).join('\n- ')}`).join('\n');
          navigator.clipboard?.writeText(plain).then(() => toast('Đã sao chép đề cương vào bộ nhớ tạm!', 'success'));
        });
      });
    }

    pane.querySelectorAll('.sg-cat-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        guideCategory = btn.dataset.cat || '';
        renderStudyGuidesView('guides');
      });
    });

    let tId = null;
    document.getElementById('sg-search-input')?.addEventListener('input', (e) => {
      guideQuery = e.target.value;
      clearTimeout(tId);
      tId = setTimeout(() => renderStudyGuidesView('guides'), 240);
    });

    renderLucide();
  }

  /* ========================================================================
     3. GÓI THÀNH VIÊN & VIETQR CHECKOUT (ZERO BETA/TRIAL FLAGS!)
     ======================================================================== */
  async function renderPricingView() {
    const host = document.getElementById('ws-pricing');
    if (!host) return;

    let cfg = null;
    try {
      cfg = await window.OmniAPI.get('/api/public/commercial-config');
    } catch (_) {
      cfg = { plans: [] };
    }
    const plans = cfg.plans || [];
    const curUser = window.OmniVault?.getAuthUser?.();
    const curPlan = String(curUser?.plan || 'free').toLowerCase();

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-8 text-center space-y-3">
        <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/12 text-emerald-700 border border-emerald-500/25">
          <i data-lucide="crown" class="w-3.5 h-3.5"></i>
          <span>Gói Thành Viên OmniEnglish AI</span>
        </span>
        <h1 class="text-2xl sm:text-4xl font-bold tracking-tight text-theme-primary">Đầu Tư Một Lần — Bứt Phá Mọi Kỳ Thi</h1>
        <p class="text-sm text-theme-muted max-w-xl mx-auto">Đồng bộ tức thì qua tài khoản Cloud giữa máy tính và điện thoại. Thanh toán linh hoạt bằng VietQR hoặc thẻ quốc tế.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-5 items-stretch">
        ${plans.map((p) => {
          const isProMax = p.id === 'promax';
          const isPro = p.id === 'pro';
          const isCurrent = curPlan === p.id;
          return `
            <div class="luxury-card p-6 flex flex-col justify-between space-y-5 ${isProMax ? 'ring-2 ring-indigo-500/70 bg-gradient-to-b from-indigo-500/[0.04] to-transparent' : ''}">
              <div class="space-y-4">
                <div class="flex items-center justify-between">
                  <span class="text-sm font-bold text-theme-primary">${escapeHtml(p.name)}</span>
                  ${isProMax ? '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-indigo-600 text-white">PHỔ BIẾN NHẤT</span>' : ''}
                  ${isCurrent ? '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-700">GÓI HIỆN TẠI</span>' : ''}
                </div>
                <div>
                  <div class="text-3xl font-extrabold tracking-tight text-theme-primary">${p.price_vnd === 0 ? '0đ' : `${Number(p.price_vnd).toLocaleString('vi-VN')}đ`}</div>
                  <div class="text-xs text-theme-muted mt-0.5">${escapeHtml(p.period_vi)}</div>
                </div>
                <ul class="space-y-2.5 text-xs sm:text-sm text-theme-secondary pt-2 border-t border-[var(--border-glass)]">
                  ${(p.features || []).map((f) => `
                    <li class="flex items-start gap-2">
                      <i data-lucide="check-circle-2" class="w-4 h-4 text-emerald-500 shrink-0 mt-0.5"></i>
                      <span>${escapeHtml(f)}</span>
                    </li>
                  `).join('')}
                </ul>
              </div>
              <button type="button" class="pricing-select-btn w-full py-2.5 rounded-full text-xs font-bold transition ${isProMax ? 'btn-primary-gradient' : isPro ? 'bg-carbon text-white hover:opacity-90' : 'surface-subtle text-theme-primary'}" data-plan="${escapeHtml(p.id)}">
                ${p.price_vnd === 0 ? 'Đang sử dụng miễn phí' : 'Nâng cấp ngay'}
              </button>
            </div>
          `;
        }).join('')}
      </div>
    `;

    host.querySelectorAll('.pricing-select-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const plan = btn.dataset.plan;
        if (plan === 'free') {
          toast('Bạn đang học miễn phí với đầy đủ tính năng nền tảng!', 'success');
          return;
        }
        openCheckoutModal(plan);
      });
    });

    renderLucide();
  }

  async function openCheckoutModal(planId = 'pro') {
    const modal = document.getElementById('drill-modal');
    const box = document.getElementById('drill-modal-box');
    if (!modal || !box) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');

    let promoCode = '';
    async function loadOrder() {
      box.innerHTML = `<div class="omni-skeleton h-64"></div>`;
      try {
        const order = await window.OmniAPI.post('/api/checkout/request', { plan: planId, promo_code: promoCode });
        box.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center justify-between">
              <div>
                <h3 class="text-lg font-bold text-theme-primary">Thanh toán nâng cấp ${planId === 'promax' ? 'Omni ProMax' : 'Omni Pro'}</h3>
                <p class="text-xs text-theme-muted">Chuyển khoản VietQR tức thì 24/7 hoặc Thẻ quốc tế.</p>
              </div>
              <button id="chk-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-5 h-5"></i></button>
            </div>

            <div class="flex items-center gap-2">
              <input id="chk-promo-input" type="text" value="${escapeHtml(promoCode)}" placeholder="Mã ưu đãi (vd: OMNI2026)" class="studio-input flex-1 px-3 py-2 text-xs uppercase font-mono" />
              <button id="chk-apply-promo" class="px-3.5 py-2 rounded-xl bg-carbon text-white text-xs font-semibold">Áp dụng</button>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center p-4 rounded-2xl surface-subtle">
              <div class="flex flex-col items-center gap-2 bg-white p-3 rounded-2xl border border-slate-200">
                <img src="${escapeHtml(order.vietqr_url)}" alt="VietQR Payment" class="w-44 h-44 object-contain" />
                <span class="text-[11px] font-mono text-slate-500">Quét bằng App Ngân hàng bất kỳ</span>
              </div>
              <div class="space-y-2 text-xs">
                <div class="text-theme-muted">Số tiền cần thanh toán:</div>
                <div class="text-2xl font-extrabold text-emerald-600">${Number(order.final_price_vnd).toLocaleString('vi-VN')}đ ${order.discount_pct ? `<span class="text-xs font-semibold text-indigo-600">(-${order.discount_pct}%)</span>` : ''}</div>
                <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border space-y-1">
                  <div>Ngân hàng: <strong>${escapeHtml(order.bank_info?.bank_id || 'MB')} Bank</strong></div>
                  <div>Số TK: <strong class="font-mono">${escapeHtml(order.bank_info?.account_no || '0988886868')}</strong></div>
                  <div>Chủ TK: <strong>${escapeHtml(order.bank_info?.account_name || 'OMNIENGLISH AI STUDIO')}</strong></div>
                  <div>Nội dung CK: <strong class="font-mono text-indigo-600">${escapeHtml(order.ref_code)}</strong></div>
                </div>
                <button id="chk-copy-ref" class="w-full py-2 rounded-xl bg-indigo-600 text-white font-semibold">Sao chép nội dung chuyển khoản</button>
              </div>
            </div>
          </div>
        `;
        document.getElementById('chk-close-btn')?.addEventListener('click', () => { modal.classList.add('hidden'); modal.classList.remove('flex'); });
        document.getElementById('chk-apply-promo')?.addEventListener('click', () => {
          promoCode = document.getElementById('chk-promo-input')?.value?.trim() || '';
          loadOrder();
        });
        document.getElementById('chk-copy-ref')?.addEventListener('click', () => {
          navigator.clipboard?.writeText(order.ref_code).then(() => toast(`Đã sao chép mã ${order.ref_code}!`, 'success'));
        });
        renderLucide();
      } catch (err) {
        box.innerHTML = `<div class="p-4 text-sm text-rose-500">${escapeHtml(err.message)}</div>`;
      }
    }
    await loadOrder();
  }

  /* ========================================================================
     4. QUẢN TRỊ ADMIN (CHỈ HIỂN THỊ KHI ROLE === 'ADMIN')
     ======================================================================== */
  async function renderAdminView() {
    const host = document.getElementById('ws-admin');
    if (!host) return;
    if (!window.OmniRouter?.isAdminUser?.()) {
      host.innerHTML = '';
      window.OmniRouter?.go('dashboard');
      return;
    }

    host.innerHTML = `<div class="luxury-card p-6"><div class="omni-skeleton h-48"></div></div>`;
    try {
      const data = await window.OmniAPI.get('/api/admin/overview');
      const cfg = data.commercial_config || {};
      const trialOn = Boolean(cfg.free_trial_promax_enabled);
      const users = data.users || [];

      host.innerHTML = `
        <div class="luxury-card p-6 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-rose-500/12 text-rose-600 border border-rose-500/25 mb-2">
                <i data-lucide="shield-check" class="w-3.5 h-3.5"></i>
                <span>Khu Vực Quản Trị Bảo Mật (Admin Only)</span>
              </span>
              <h1 class="text-2xl font-bold text-theme-primary">Bảng Điều Khiển Hệ Thống OmniEnglish</h1>
              <p class="text-xs text-theme-muted mt-0.5">Kiểm soát tài khoản người dùng, quyền truy cập ProMax toàn cầu và sức khỏe Cloud Server.</p>
            </div>
            <button id="adm-refresh-btn" class="px-4 py-2 rounded-full surface-subtle text-xs font-semibold text-theme-primary">Làm mới dữ liệu</button>
          </div>

          <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div class="p-4 rounded-2xl surface-subtle">
              <div class="text-xs text-theme-muted">Tổng tài khoản</div>
              <div class="text-2xl font-extrabold text-theme-primary mt-1">${data.total_users}</div>
            </div>
            <div class="p-4 rounded-2xl surface-subtle">
              <div class="text-xs text-theme-muted">Cloud DB Backend</div>
              <div class="text-lg font-bold text-emerald-600 mt-1">${escapeHtml(data.cloud_status?.backend || 'cloud')}</div>
            </div>
            <div class="p-4 rounded-2xl surface-subtle">
              <div class="text-xs text-theme-muted">Server RAM RSS</div>
              <div class="text-2xl font-extrabold text-indigo-600 mt-1">${data.ram_rss_mb} MB</div>
            </div>
            <div class="p-4 rounded-2xl surface-subtle">
              <div class="text-xs text-theme-muted">Audio Cache RAM</div>
              <div class="text-2xl font-extrabold text-cyan-600 mt-1">${data.audio_cache?.mb_used || 0} MB</div>
            </div>
          </div>

          <!-- Global Trial Master Toggle (Strict Admin Control) -->
          <div class="p-5 rounded-2xl border border-indigo-500/30 bg-indigo-500/[0.05] flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="text-sm font-bold text-theme-primary">Mở khóa Dùng Thử ProMax Toàn Hệ Thống</div>
              <div class="text-xs text-theme-muted mt-0.5">Khi bật, mọi học viên được trải nghiệm đầy đủ tính năng AI &amp; Phòng thi mà không hiển thị nút công tắc thử nghiệm ra ngoài.</div>
            </div>
            <label class="inline-flex items-center gap-3 cursor-pointer">
              <input id="adm-trial-toggle" type="checkbox" class="w-5 h-5 accent-indigo-600 cursor-pointer" ${trialOn ? 'checked' : ''} />
              <span id="adm-trial-label" class="px-3 py-1 rounded-full text-xs font-bold ${trialOn ? 'bg-emerald-500/15 text-emerald-700' : 'bg-slate-500/15 text-slate-600'}">${trialOn ? 'ĐANG BẬT (FREE PROMAX)' : 'ĐANG TẮT (THEO GÓI)'}</span>
            </label>
          </div>
        </div>

        <div class="luxury-card p-6 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-base font-bold text-theme-primary">Quản lý Tài khoản &amp; Phân gói (${users.length})</h2>
            <input id="adm-user-search" type="search" placeholder="Tìm theo tên hoặc email..." class="studio-input px-3 py-1.5 text-xs w-64" />
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border-glass)] text-theme-muted">
                  <th class="py-2.5 pr-3">Tài khoản</th>
                  <th class="py-2.5 px-3">Email</th>
                  <th class="py-2.5 px-3">Vai trò</th>
                  <th class="py-2.5 px-3">Gói dịch vụ</th>
                  <th class="py-2.5 pl-3">XP / Streak</th>
                </tr>
              </thead>
              <tbody id="adm-users-tbody">
                ${users.map((u) => `
                  <tr class="adm-user-row border-b border-[var(--border-glass)]" data-q="${escapeHtml((u.username + ' ' + u.email + ' ' + u.display_name).toLowerCase())}">
                    <td class="py-2.5 pr-3 font-semibold text-theme-primary">${escapeHtml(u.display_name || u.username)} <span class="text-[10px] font-mono text-theme-muted">@${escapeHtml(u.username)}</span></td>
                    <td class="py-2.5 px-3 text-theme-muted">${escapeHtml(u.email || '—')}</td>
                    <td class="py-2.5 px-3">
                      <select class="adm-role-sel studio-input px-2 py-1 text-xs" data-uid="${escapeHtml(u.id)}">
                        <option value="student" ${u.role === 'student' ? 'selected' : ''}>Học viên</option>
                        <option value="teacher" ${u.role === 'teacher' ? 'selected' : ''}>Giáo viên</option>
                        <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option>
                      </select>
                    </td>
                    <td class="py-2.5 px-3">
                      <select class="adm-plan-sel studio-input px-2 py-1 text-xs" data-uid="${escapeHtml(u.id)}">
                        <option value="free" ${u.plan === 'free' ? 'selected' : ''}>Free</option>
                        <option value="pro" ${u.plan === 'pro' ? 'selected' : ''}>Pro</option>
                        <option value="promax" ${u.plan === 'promax' ? 'selected' : ''}>ProMax</option>
                      </select>
                    </td>
                    <td class="py-2.5 pl-3 font-mono">${u.xp || 0} XP • ${u.streak_days || 1}d</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;

      document.getElementById('adm-refresh-btn')?.addEventListener('click', renderAdminView);
      document.getElementById('adm-trial-toggle')?.addEventListener('change', async (e) => {
        const val = Boolean(e.target.checked);
        try {
          await window.OmniAPI.post('/api/admin/settings', { free_trial_promax_enabled: val });
          toast(val ? 'Đã bật Dùng thử ProMax toàn hệ thống!' : 'Đã chuyển sang chế độ tính phí theo gói.', 'success');
          renderAdminView();
        } catch (err) { toast(err.message, 'error'); }
      });

      document.getElementById('adm-user-search')?.addEventListener('input', (e) => {
        const q = e.target.value.trim().toLowerCase();
        host.querySelectorAll('.adm-user-row').forEach((tr) => {
          tr.classList.toggle('hidden', q && !(tr.dataset.q || '').includes(q));
        });
      });

      const updateUserRow = async (uid) => {
        const plan = host.querySelector(`.adm-plan-sel[data-uid="${uid}"]`)?.value;
        const role = host.querySelector(`.adm-role-sel[data-uid="${uid}"]`)?.value;
        try {
          await window.OmniAPI.post(`/api/admin/users/${encodeURIComponent(uid)}/plan`, { plan, role });
          toast(`Đã cập nhật tài khoản (${role} / ${plan})!`, 'success');
        } catch (err) { toast(err.message, 'error'); }
      };
      host.querySelectorAll('.adm-plan-sel, .adm-role-sel').forEach((sel) => {
        sel.addEventListener('change', () => updateUserRow(sel.dataset.uid));
      });
      renderLucide();
    } catch (err) {
      host.innerHTML = `<div class="luxury-card p-6 text-sm text-rose-500">Không thể tải Bảng Quản trị: ${escapeHtml(err.message)}</div>`;
    }
  }

  window.OmniModulesV12 = {
    renderK12View,
    renderStudyGuidesView,
    renderPricingView,
    renderAdminView,
    openCheckoutModal,
  };
})();
