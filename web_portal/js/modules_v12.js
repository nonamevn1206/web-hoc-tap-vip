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

  let k12Stage = 'preschool';
  let k12Grade = 0; // 0 = preschool | 1..12 = grade_num
  let k12Data = { lessons: [], school_exams: [] };
  let activeK12Lesson = null;
  let k12QuizStreak = 0;

  let guideCategory = '';
  let guideQuery = '';
  let guideSubMode = 'guides'; // 'guides' | 'grammar' | 'tracks'
  let guidesCache = [];

  const STAGE_GRADES = {
    preschool: [{ g: 0, label: 'Mầm non (12 Chủ đề)' }],
    primary: [1, 2, 3, 4, 5].map((g) => ({ g, label: `Lớp ${g}` })),
    secondary: [6, 7, 8, 9].map((g) => ({ g, label: `Lớp ${g}` })),
    highschool: [10, 11, 12].map((g) => ({ g, label: `Lớp ${g}` })),
  };

  /* ========================================================================
     1. MẦM NON & K12 (STAGE -> GRADE -> UNIT -> 4 SKILLS + PRESCHOOL GAMES)
     ======================================================================== */
  async function renderK12View(stageFilter = null) {
    if (stageFilter !== null && stageFilter !== undefined && ['preschool', 'primary', 'secondary', 'highschool'].includes(String(stageFilter))) {
      k12Stage = String(stageFilter);
      k12Grade = STAGE_GRADES[k12Stage][0].g;
      activeK12Lesson = null;
    }
    const host = document.getElementById('ws-k12');
    if (!host) return;

    if (activeK12Lesson) {
      renderK12LessonDetail(host, activeK12Lesson);
      return;
    }

    const gradeBtns = STAGE_GRADES[k12Stage] || [];
    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-7 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/12 text-amber-700 border border-amber-500/25 mb-2">
              <i data-lucide="graduation-cap" class="w-3.5 h-3.5"></i>
              <span>Zopalish K12 • Mầm Non 12 Chủ Đề &amp; Global Success Lớp 1–12</span>
            </span>
            <h1 class="text-2xl sm:text-3xl font-bold tracking-tight text-theme-primary">Tiếng Anh Mầm Non &amp; Phổ Thông K12</h1>
            <p class="text-sm text-theme-muted mt-1">Chọn Cấp học → Lớp → Unit để luyện trọn bộ 4 Kỹ năng, Trò chơi Mầm non &amp; 20 Đề THPTQG Format Mới 2025–2026.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            ${[
              { id: 'preschool', label: 'Mầm non (3–6t)' },
              { id: 'primary', label: 'Tiểu học (Lớp 1–5)' },
              { id: 'secondary', label: 'THCS (Lớp 6–9)' },
              { id: 'highschool', label: 'THPT & THPTQG' },
            ].map((s) => `
              <button class="k12-stage-btn px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${k12Stage === s.id ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary'}" data-stage="${s.id}">${s.label}</button>
            `).join('')}
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border-glass)]">
          <span class="text-[11px] font-mono uppercase text-theme-muted mr-1">Chọn lớp:</span>
          ${gradeBtns.map((gb) => `
            <button class="k12-grade-btn px-3.5 py-1.5 rounded-full text-xs font-bold transition ${k12Grade === gb.g ? 'bg-indigo-600 text-white' : 'surface-subtle hairline-border text-theme-secondary hover:text-theme-primary'}" data-grade="${gb.g}">${gb.label}</button>
          `).join('')}
        </div>
      </div>

      <div id="k12-lessons-grid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div class="omni-skeleton h-48"></div>
        <div class="omni-skeleton h-48"></div>
        <div class="omni-skeleton h-48"></div>
      </div>

      <div id="k12-school-exams-box" class="luxury-card p-6 space-y-4"></div>
    `;

    host.querySelectorAll('.k12-stage-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderK12View(btn.dataset.stage || 'preschool'));
    });
    host.querySelectorAll('.k12-grade-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        k12Grade = Number(btn.dataset.grade || 0);
        renderK12View();
      });
    });

    try {
      const url = `/api/k12/curriculum?stage=${encodeURIComponent(k12Stage)}&grade=${k12Grade}`;
      k12Data = await window.OmniAPI.get(url);
    } catch (err) {
      toast(err.message || 'Không tải được dữ liệu K12.', 'error');
      k12Data = { lessons: [], school_exams: [] };
    }

    const grid = document.getElementById('k12-lessons-grid');
    if (grid) {
      const lessons = k12Data.lessons || [];
      grid.innerHTML = lessons.map((les, lIdx) => {
        const isPre = les.stage === 'preschool';
        const previewVocab = (les.vocab || []).slice(0, 4);
        const badgeLabel = les.content?.badge || les.cefr || 'A1';
        return `
          <article class="luxury-card glass-card-interactive p-5 space-y-3.5 flex flex-col justify-between cursor-pointer k12-unit-card" data-idx="${lIdx}">
            <div class="space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${isPre ? 'bg-pink-500/12 text-pink-600 border-pink-500/25' : 'bg-indigo-500/12 text-indigo-700 border-indigo-500/25'}">${escapeHtml(les.grade_label)}</span>
                <span class="font-mono text-[11px] text-theme-muted">${escapeHtml(badgeLabel)}</span>
              </div>
              <div>
                <h3 class="text-base font-bold text-theme-primary leading-snug">${escapeHtml(les.title_vi || les.title)}</h3>
                <p class="text-xs text-theme-muted font-mono mt-0.5">${escapeHtml(les.title)}</p>
              </div>
              <div class="flex flex-wrap gap-1.5">
                ${previewVocab.map((v) => `
                  <span class="inline-flex items-center gap-1 px-2 py-1 rounded-xl surface-subtle text-xs font-semibold text-theme-primary">
                    <span>${escapeHtml(v.emoji || '📘')}</span>
                    <span>${escapeHtml(v.word)}</span>
                  </span>
                `).join('')}
              </div>
            </div>
            <div class="pt-3 border-t border-[var(--border-glass)] flex items-center justify-between text-xs font-semibold">
              <span class="text-theme-muted font-mono">${les.vocab_count || (les.vocab || []).length} từ • ${les.quiz_count || (les.quiz || []).length} bài tập</span>
              <span class="text-indigo-600">${isPre ? 'Chơi & Học →' : (les.stage === 'secondary' ? 'Mở 7 Phần SGK →' : 'Mở 4 Kỹ năng →')}</span>
            </div>
          </article>
        `;
      }).join('') || `<div class="col-span-full luxury-card p-6 text-sm text-theme-muted">Chưa có bài học cho cấp độ này.</div>`;

      grid.querySelectorAll('.k12-unit-card').forEach((card) => {
        card.addEventListener('click', async () => {
          const base = lessons[Number(card.dataset.idx)];
          if (!base) return;
          host.innerHTML = `<div class="luxury-card p-8 text-center text-sm text-theme-muted">Đang tải toàn bộ nội dung ${escapeHtml(base.title_vi || base.title)}...</div>`;
          try {
            const det = await window.OmniAPI.get(`/api/k12/lesson/${encodeURIComponent(base.slug)}`);
            activeK12Lesson = det.lesson || base;
          } catch (_) {
            activeK12Lesson = base;
          }
          renderK12LessonDetail(host, activeK12Lesson);
        });
      });
    }

    const schoolBox = document.getElementById('k12-school-exams-box');
    if (schoolBox) {
      const exams = k12Data.school_exams || [];
      schoolBox.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-lg font-bold text-theme-primary">Kho Đề Thi THPTQG 2025–2026 &amp; Vào Lớp 10 (${exams.length} Đề Chuẩn)</h2>
            <p class="text-xs text-theme-muted mt-0.5">Bấm vào bất kỳ đề 40 câu nào để mở Phòng Thi thật + Chấm điểm + Giải thích tiếng Việt.</p>
          </div>
          <button id="k12-open-school-exams" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-semibold hover:opacity-90 transition">Vào Phòng Thi THPTQG →</button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 max-h-[380px] overflow-y-auto pr-1">
          ${exams.map((ex) => `
            <button type="button" class="k12-exam-jump p-3.5 rounded-2xl surface-subtle hover:border-indigo-500/50 text-left space-y-1 transition" data-id="${ex.id}">
              <div class="text-[11px] font-mono text-indigo-600 font-bold">${escapeHtml(ex.difficulty_label || 'THPTQG')} • ${ex.duration_mins} phút</div>
              <div class="text-sm font-bold text-theme-primary line-clamp-1">${escapeHtml(ex.title)}</div>
              <div class="text-[11px] text-theme-muted line-clamp-1">${escapeHtml(ex.subtitle_vi || 'Đề chuẩn Bộ GD&ĐT')}</div>
            </button>
          `).join('')}
        </div>
      `;
      document.getElementById('k12-open-school-exams')?.addEventListener('click', () => window.OmniRouter?.go('exams', 'SCHOOL'));
      schoolBox.querySelectorAll('.k12-exam-jump').forEach((btn) => {
        btn.addEventListener('click', () => {
          const eid = Number(btn.dataset.id);
          window.OmniRouter?.go('exams', 'SCHOOL');
          setTimeout(() => window.OmniExams?.openExamSimulator?.(eid), 160);
        });
      });
    }

    renderLucide();
  }

  function renderK12LessonDetail(host, les) {
    const isPre = les.stage === 'preschool';
    const isSec = les.stage === 'secondary';
    const vocab = les.vocab || [];
    const grammarList = les.grammar || [];
    const quizzes = les.quiz || [];
    const readingObj = les.reading || {};
    const listeningObj = les.listening || {};
    const speakingObj = les.speaking || {};
    const sectionsMeta = les.sections || les.content || {};
    const secTabs = sectionsMeta.sections || [];
    let activeTab = isPre ? 'cards' : (isSec ? 'getting_started' : 'vocab');

    const renderVocabGrid = (items) => `
      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
        ${items.map((v) => `
          <button type="button" class="k12-card-speak p-3.5 rounded-2xl surface-subtle hairline-border hover:border-indigo-500 text-left space-y-1.5 transition" data-word="${escapeHtml(v.word)}">
            ${v.svg_html ? v.svg_html : `<div class="text-2xl">${escapeHtml(v.emoji || '📘')}</div>`}
            <div class="flex items-baseline justify-between gap-1">
              <span class="text-sm font-extrabold text-theme-primary">${escapeHtml(v.word)}</span>
              <span class="text-[10px] font-mono text-indigo-600">${escapeHtml(v.pos || '')}</span>
            </div>
            <div class="text-[11px] font-mono text-indigo-600">${escapeHtml(v.ipa || '')}</div>
            <div class="text-xs font-semibold text-theme-secondary">${escapeHtml(v.meaning_vi || v.vi || '')}</div>
            ${v.example_en ? `<div class="text-[11px] italic text-theme-muted line-clamp-2">"${escapeHtml(v.example_en)}"</div>` : ''}
          </button>
        `).join('')}
      </div>
    `;

    const renderGrammarCards = () => (grammarList.length ? grammarList : [{
      title_vi: 'Ngữ pháp trọng tâm Unit',
      formula: sectionsMeta.grammar_pattern || 'S + V + O',
      rules_vi: 'Áp dụng đúng cấu trúc câu trong bối cảnh SGK Global Success.',
      traps_vi: 'Kiểm tra chia thì động từ và số ít/nhiều của chủ ngữ.',
      examples: readingObj.text ? [readingObj.text] : [],
    }]).map((gr) => `
      <div class="p-5 rounded-2xl surface-subtle hairline-border space-y-3">
        <div class="text-sm sm:text-base font-extrabold text-indigo-700">${escapeHtml(gr.title_vi)}</div>
        <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-indigo-500/25 font-mono text-xs sm:text-sm font-bold text-theme-primary">
          📐 Công thức: ${escapeHtml(gr.formula)}
        </div>
        <div class="text-xs sm:text-sm text-theme-secondary leading-relaxed"><strong>Cách dùng:</strong> ${escapeHtml(gr.rules_vi)}</div>
        <div class="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-800">
          ⚠️ <strong>Bẫy hay gặp:</strong> ${escapeHtml(gr.traps_vi)}
        </div>
        <div class="space-y-1.5">
          <div class="text-xs font-bold text-theme-muted uppercase">Ví dụ chuẩn:</div>
          ${(gr.examples || []).map((ex) => `
            <div class="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs sm:text-sm">
              <span class="text-theme-primary font-medium">${escapeHtml(ex)}</span>
              <button type="button" class="k12-ex-speak px-2.5 py-1 rounded-full surface-subtle text-[11px] font-bold text-indigo-600 shrink-0" data-text="${escapeHtml(ex)}">🔊 Nghe</button>
            </div>
          `).join('')}
        </div>
      </div>
    `).join('');

    const renderInteractiveQuizList = (targetEl) => {
      targetEl.innerHTML = quizzes.map((q, qi) => {
        const qtype = q.q_type || 'mcq';
        const promptTxt = q.prompt || q.q || '';
        const opts = q.options || [];
        const expectedAns = q.answer !== undefined ? String(q.answer) : (opts[q.ans] ?? '');

        if (qtype === 'unscramble') {
          return `
            <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3" data-k12q="${qi}" data-qtype="unscramble" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(q.explanation_vi || q.explain_vi || '')}">
              <div class="text-sm font-bold text-theme-primary">${qi + 1}. ${escapeHtml(promptTxt)}</div>
              <div class="k12-unscr-out min-h-[42px] p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-dashed border-[var(--border-strong)] flex flex-wrap gap-1.5 text-xs font-bold text-indigo-700"></div>
              <div class="flex flex-wrap gap-1.5">
                ${opts.map((tok, ti) => `<button type="button" class="k12-unscr-chip px-3 py-1.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-xs font-semibold text-theme-primary" data-tok="${escapeHtml(tok)}" data-ti="${ti}">${escapeHtml(tok)}</button>`).join('')}
              </div>
              <div class="flex items-center gap-2">
                <button type="button" class="k12-unscr-clear px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold">Xóa ghép lại</button>
                <button type="button" class="k12-unscr-check px-4 py-1.5 rounded-full bg-carbon text-white text-xs font-bold">Kiểm tra câu</button>
              </div>
              <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
            </div>
          `;
        }

        if (qtype === 'fill') {
          return `
            <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-2.5" data-k12q="${qi}" data-qtype="fill" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(q.explanation_vi || q.explain_vi || '')}">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="text-sm font-bold text-theme-primary">${qi + 1}. ${escapeHtml(promptTxt)}</div>
                ${q.audio_word ? `<button type="button" class="k12-q-audio px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold" data-word="${escapeHtml(q.audio_word)}">🔊 Nghe từ</button>` : ''}
              </div>
              <div class="flex items-center gap-2">
                <input type="text" placeholder="Gõ từ tiếng Anh chính xác..." class="k12-fill-inp studio-input flex-1 px-3 py-2 text-xs sm:text-sm font-mono" />
                <button type="button" class="k12-fill-check px-4 py-2 rounded-xl bg-carbon text-white text-xs font-bold">Kiểm tra</button>
              </div>
              <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
            </div>
          `;
        }

        return `
          <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3" data-k12q="${qi}" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(q.explanation_vi || q.explain_vi || '')}">
            <div class="flex items-center justify-between gap-2 flex-wrap">
              <div class="text-sm font-bold text-theme-primary">${qi + 1}. ${escapeHtml(promptTxt)}</div>
              ${q.audio_word ? `<button type="button" class="k12-q-audio px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold" data-word="${escapeHtml(q.audio_word)}">🔊 Nghe từ mẫu</button>` : ''}
            </div>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
              ${opts.map((opt) => {
                const matchV = vocab.find((v) => v.word.toLowerCase() === String(opt).toLowerCase());
                return `
                  <button type="button" class="k12-q-opt p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-xs sm:text-sm font-semibold text-theme-primary text-center space-y-1 transition" data-val="${escapeHtml(opt)}">
                    ${isPre && matchV ? `<div class="text-2xl">${escapeHtml(matchV.emoji || '✨')}</div>` : ''}
                    <div>${escapeHtml(opt)}</div>
                  </button>
                `;
              }).join('')}
            </div>
            <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
          </div>
        `;
      }).join('') || `<div class="text-sm text-theme-muted">Bài học chưa có câu hỏi tương tác.</div>`;

      const markFeedback = (box, ok, exp) => {
        const fb = box.querySelector('.k12-q-fb');
        if (fb) {
          fb.classList.remove('hidden', 'bg-emerald-500/15', 'bg-rose-500/15', 'text-emerald-700', 'text-rose-700');
          fb.classList.add(ok ? 'bg-emerald-500/15' : 'bg-rose-500/15', ok ? 'text-emerald-700' : 'text-rose-700');
          fb.textContent = `${ok ? '✓ Chính xác!' : `✗ Đáp án đúng: ${exp}.`} ${box.dataset.explain || ''}`;
        }
        if (ok) {
          k12QuizStreak += 1;
          window.OmniSFX?.play?.('success');
          if (k12QuizStreak % 3 === 0) window.OmniMascot?.celebrateCombo?.(k12QuizStreak);
        } else {
          k12QuizStreak = 0;
          window.OmniSFX?.play?.('error');
        }
      };

      targetEl.querySelectorAll('.k12-q-audio').forEach((b) => {
        b.addEventListener('click', () => window.OmniTTS?.playWordAccent?.(b.dataset.word, 'US', false));
      });
      targetEl.querySelectorAll('.k12-q-opt').forEach((btn) => {
        btn.addEventListener('click', () => {
          const box = btn.closest('[data-k12q]');
          if (!box || box.dataset.done === '1') return;
          box.dataset.done = '1';
          const exp = box.dataset.exp;
          const ok = btn.dataset.val === exp;
          box.querySelectorAll('.k12-q-opt').forEach((o) => {
            if (o.dataset.val === exp) o.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
            else if (o === btn && !ok) o.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
          });
          markFeedback(box, ok, exp);
        });
      });
      targetEl.querySelectorAll('.k12-fill-check').forEach((btn) => {
        btn.addEventListener('click', () => {
          const box = btn.closest('[data-k12q]');
          const got = box.querySelector('.k12-fill-inp')?.value?.trim().toLowerCase() || '';
          const exp = String(box.dataset.exp || '').trim().toLowerCase();
          markFeedback(box, got === exp && exp !== '', box.dataset.exp);
        });
      });
      targetEl.querySelectorAll('[data-qtype="unscramble"]').forEach((box) => {
        const outEl = box.querySelector('.k12-unscr-out');
        let picked = [];
        const renderPicked = () => {
          outEl.innerHTML = picked.map((t) => `<span class="px-2.5 py-1 rounded-lg bg-indigo-500/15">${escapeHtml(t)}</span>`).join('');
        };
        box.querySelectorAll('.k12-unscr-chip').forEach((ch) => {
          ch.addEventListener('click', () => {
            ch.disabled = true;
            ch.classList.add('opacity-40');
            picked.push(ch.dataset.tok);
            renderPicked();
          });
        });
        box.querySelector('.k12-unscr-clear')?.addEventListener('click', () => {
          picked = [];
          box.querySelectorAll('.k12-unscr-chip').forEach((ch) => { ch.disabled = false; ch.classList.remove('opacity-40'); });
          renderPicked();
        });
        box.querySelector('.k12-unscr-check')?.addEventListener('click', () => {
          const got = picked.join(' ').trim().toLowerCase();
          const exp = String(box.dataset.exp || '').trim().toLowerCase();
          markFeedback(box, got === exp, box.dataset.exp);
        });
      });
    };

    const drawDetail = () => {
      const tabDefs = isPre
        ? [
            { id: 'cards', label: `🖼️ Thẻ Hình (${vocab.length})` },
            { id: 'picsound', label: `🔊 Nghe-Chọn (${quizzes.length})` },
            { id: 'memory', label: '🃏 Lật Thẻ' },
            { id: 'dragmatch', label: '🧩 Kéo Thả' },
          ]
        : isSec
          ? (secTabs.length ? secTabs : [
              { id: 'getting_started', label: '1. Getting Started' },
              { id: 'closer_look_1', label: '2. Closer Look 1' },
              { id: 'closer_look_2', label: '3. Closer Look 2' },
              { id: 'communication', label: '4. Communication' },
              { id: 'skills_1', label: '5. Skills 1' },
              { id: 'skills_2', label: '6. Skills 2' },
              { id: 'looking_back', label: '7. Looking Back & Test' },
            ])
          : [
              { id: 'vocab', label: `A. Từ vựng (${vocab.length})` },
              { id: 'grammar', label: 'B. Ngữ pháp' },
              { id: 'reading_listening', label: 'C. Nghe & Đọc' },
              { id: 'quiz', label: `D. Bài tập (${quizzes.length})` },
            ];

      host.innerHTML = `
        <div class="luxury-card p-5 sm:p-7 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5 flex-wrap">
              <button id="k12-back-units" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">← Quay lại danh sách</button>
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-500/12 text-indigo-700">${escapeHtml(les.grade_label)}</span>
              <h2 class="text-lg sm:text-xl font-bold text-theme-primary">${escapeHtml(les.title_vi || les.title)}</h2>
            </div>
            <div class="liquid-pill-group flex-wrap text-xs">
              ${tabDefs.map((tb) => `
                <button data-ktab="${escapeHtml(tb.id)}" class="k12-tab-btn liquid-pill-btn px-3 py-1.5 rounded-full font-bold ${activeTab === tb.id ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">${escapeHtml(tb.label)}</button>
              `).join('')}
            </div>
          </div>

          <div id="k12-detail-stage" class="space-y-4"></div>
        </div>
      `;

      window.OmniUI.mountLiquidPills?.(host);
      document.getElementById('k12-back-units')?.addEventListener('click', () => {
        activeK12Lesson = null;
        renderK12View();
      });
      host.querySelectorAll('.k12-tab-btn').forEach((b) => {
        b.addEventListener('click', () => {
          activeTab = b.dataset.ktab;
          drawDetail();
        });
      });

      const stage = document.getElementById('k12-detail-stage');
      if (!stage) return;

      const bindAudioBtns = () => {
        stage.querySelectorAll('.k12-card-speak').forEach((c) => {
          c.addEventListener('click', () => window.OmniTTS?.playWordAccent?.(c.dataset.word, 'US', false));
        });
        stage.querySelectorAll('.k12-ex-speak').forEach((c) => {
          c.addEventListener('click', () => window.OmniTTS?.playNeuralTts?.(c.dataset.text, 'US', '+0%'));
        });
      };

      if (activeTab === 'cards' || activeTab === 'vocab' || activeTab === 'closer_look_1') {
        const pronunTip = secTabs.find((x) => x.id === 'closer_look_1')?.pronunciation_tip;
        stage.innerHTML = (pronunTip ? `<div class="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25 text-xs font-semibold text-indigo-800">🎙️ Trọng âm & Phát âm: ${escapeHtml(pronunTip)}</div>` : '') + renderVocabGrid(vocab);
        bindAudioBtns();
      } else if (activeTab === 'grammar' || activeTab === 'closer_look_2') {
        stage.innerHTML = renderGrammarCards();
        bindAudioBtns();
      } else if (activeTab === 'getting_started' || activeTab === 'reading_listening' || activeTab === 'skills_1' || activeTab === 'skills_2' || activeTab === 'communication') {
        const dial = listeningObj.dialogue || [];
        const secData = secTabs.find((x) => x.id === activeTab) || {};
        stage.innerHTML = `
          ${secData.intro ? `<div class="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25 text-xs font-semibold text-indigo-800">${escapeHtml(secData.intro)}</div>` : ''}
          ${secData.culture_note ? `<div class="p-4 rounded-2xl surface-subtle hairline-border text-sm text-theme-primary">🌏 <strong>Văn hóa giao tiếp:</strong> ${escapeHtml(secData.culture_note)}</div>` : ''}
          ${dial.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold uppercase text-cyan-600">🎧 Hội thoại Audio SGK</span>
                <button id="k12-play-dialogue" class="px-3.5 py-1 rounded-full bg-carbon text-white text-xs font-semibold">🔊 Nghe toàn đoạn</button>
              </div>
              ${dial.map((d) => `<div class="text-xs sm:text-sm text-theme-primary"><strong class="text-indigo-600">${escapeHtml(d.speaker)}:</strong> ${escapeHtml(d.text)}</div>`).join('')}
            </div>
          ` : ''}
          ${readingObj.text ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold uppercase text-emerald-600">📖 ${escapeHtml(readingObj.title || 'Reading Comprehension')}</span>
                <button id="k12-read-aloud" class="px-3 py-1 rounded-full bg-carbon text-white text-xs font-semibold">🔊 Nghe đọc bản xứ</button>
              </div>
              <p class="text-sm leading-relaxed text-theme-primary whitespace-pre-line">${escapeHtml(readingObj.text)}</p>
            </div>
          ` : ''}
          ${speakingObj.prompt ? `
            <div class="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/25 space-y-1.5">
              <div class="text-xs font-bold uppercase text-amber-700">🎤 Luyện Nói &amp; Viết</div>
              <div class="text-xs sm:text-sm font-semibold text-theme-primary">${escapeHtml(secData.writing_prompt || speakingObj.prompt)}</div>
              ${speakingObj.sample_answer ? `<div class="text-xs text-theme-muted"><em>Gợi ý mẫu:</em> ${escapeHtml(speakingObj.sample_answer)}</div>` : ''}
            </div>
          ` : ''}
        `;
        document.getElementById('k12-read-aloud')?.addEventListener('click', () => window.OmniTTS?.playNeuralTts?.(readingObj.text, 'US', '+0%'));
        document.getElementById('k12-play-dialogue')?.addEventListener('click', () => {
          window.OmniTTS?.playNeuralTts?.(dial.map((d) => d.text).join(' '), 'US', '+0%');
        });
      } else if (activeTab === 'picsound' || activeTab === 'quiz' || activeTab === 'looking_back') {
        renderInteractiveQuizList(stage);
      } else if (activeTab === 'memory') {
        const subset = vocab.slice(0, 6);
        const deck = [];
        subset.forEach((v, idx) => {
          deck.push({ id: idx, kind: 'pic', label: v.emoji || '🌟', key: v.word });
          deck.push({ id: idx, kind: 'txt', label: v.word, key: v.word });
        });
        for (let i = deck.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [deck[i], deck[j]] = [deck[j], deck[i]];
        }
        let openCards = [];
        let matched = new Set();

        stage.innerHTML = `
          <div class="flex items-center justify-between text-xs">
            <span class="font-bold text-pink-600">Lật từng cặp Thẻ Hình ↔ Từ Tiếng Anh giống nhau!</span>
            <span id="mem-score" class="font-mono font-bold text-emerald-600">Đã ghép: 0/${subset.length}</span>
          </div>
          <div class="grid grid-cols-3 sm:grid-cols-4 gap-3">
            ${deck.map((c, ci) => `
              <button type="button" class="mem-card h-24 rounded-2xl surface-subtle hairline-border flex items-center justify-center text-center font-bold transition hover:border-indigo-500" data-ci="${ci}">
                <span class="text-2xl text-indigo-400">❓</span>
              </button>
            `).join('')}
          </div>
        `;
        stage.querySelectorAll('.mem-card').forEach((btn) => {
          btn.addEventListener('click', () => {
            const ci = Number(btn.dataset.ci);
            const card = deck[ci];
            if (matched.has(card.key) || openCards.some((x) => x.ci === ci) || openCards.length >= 2) return;
            btn.innerHTML = `<span class="${card.kind === 'pic' ? 'text-4xl' : 'text-sm font-extrabold text-theme-primary'}">${escapeHtml(card.label)}</span>`;
            btn.classList.add('bg-indigo-500/10', 'border-indigo-500');
            if (card.kind === 'txt') window.OmniTTS?.playWordAccent?.(card.key, 'US', false);
            openCards.push({ ci, card, btn });
            if (openCards.length === 2) {
              const [a, b] = openCards;
              if (a.card.key === b.card.key) {
                matched.add(a.card.key);
                a.btn.classList.add('!bg-emerald-500/20', '!border-emerald-500');
                b.btn.classList.add('!bg-emerald-500/20', '!border-emerald-500');
                openCards = [];
                window.OmniSFX?.play?.('success');
                const scEl = document.getElementById('mem-score');
                if (scEl) scEl.textContent = `Đã ghép: ${matched.size}/${subset.length}`;
                if (matched.size === subset.length) {
                  confetti();
                  toast('Bé hoàn thành xuất sắc trò chơi Lật Thẻ!', 'success');
                }
              } else {
                setTimeout(() => {
                  a.btn.innerHTML = '<span class="text-2xl text-indigo-400">❓</span>';
                  b.btn.innerHTML = '<span class="text-2xl text-indigo-400">❓</span>';
                  a.btn.classList.remove('bg-indigo-500/10', 'border-indigo-500');
                  b.btn.classList.remove('bg-indigo-500/10', 'border-indigo-500');
                  openCards = [];
                }, 650);
              }
            }
          });
        });
      } else if (activeTab === 'dragmatch') {
        const subset = vocab.slice(0, 6);
        const shuffledTargets = subset.slice().sort(() => Math.random() - 0.5);
        let pickedWord = null;
        let matchCnt = 0;

        stage.innerHTML = `
          <div class="text-xs font-bold text-indigo-600">Kéo từ tiếng Anh (hoặc chạm Từ → Hình) để ghép đúng nghĩa!</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div class="space-y-2">
              <div class="text-[11px] font-mono text-theme-muted uppercase">Từ tiếng Anh</div>
              ${subset.map((v) => `
                <div draggable="true" data-word="${escapeHtml(v.word)}" class="dm-src p-3 rounded-xl surface-subtle hairline-border font-bold text-sm text-theme-primary cursor-grab hover:border-indigo-500 flex justify-between">
                  <span>${escapeHtml(v.word)}</span>
                  <span class="text-xs font-mono text-indigo-500">${escapeHtml(v.ipa || '')}</span>
                </div>
              `).join('')}
            </div>
            <div class="space-y-2">
              <div class="text-[11px] font-mono text-theme-muted uppercase">Hình &amp; Nghĩa Tiếng Việt</div>
              ${shuffledTargets.map((v) => `
                <div data-target="${escapeHtml(v.word)}" class="dm-tgt p-3 rounded-xl bg-[var(--bg-elevated-solid)] border-2 border-dashed border-[var(--border-strong)] text-sm font-semibold text-theme-secondary flex items-center gap-2.5 cursor-pointer">
                  <span class="text-2xl">${escapeHtml(v.emoji || '✨')}</span>
                  <span>${escapeHtml(v.vi || v.meaning_vi || '')}</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
        const tryMatch = (srcWord, tgtEl) => {
          if (!srcWord || tgtEl.dataset.done === '1') return;
          if (srcWord === tgtEl.dataset.target) {
            tgtEl.dataset.done = '1';
            tgtEl.classList.add('!border-emerald-500', '!bg-emerald-500/15', '!text-emerald-700');
            tgtEl.innerHTML += `<span class="ml-auto font-mono text-xs font-bold text-emerald-700">✓ ${escapeHtml(srcWord)}</span>`;
            stage.querySelector(`.dm-src[data-word="${CSS.escape(srcWord)}"]`)?.classList.add('opacity-40');
            window.OmniTTS?.playWordAccent?.(srcWord, 'US', false);
            window.OmniSFX?.play?.('success');
            matchCnt++;
            if (matchCnt === subset.length) {
              confetti();
              toast('Hoàn hảo! Bé đã ghép đúng toàn bộ!', 'success');
            }
          } else {
            window.OmniSFX?.play?.('error');
            toast('Chưa khớp rồi, thử lại nhé!', 'warning');
          }
          pickedWord = null;
        };
        stage.querySelectorAll('.dm-src').forEach((el) => {
          el.addEventListener('dragstart', () => { pickedWord = el.dataset.word; });
          el.addEventListener('click', () => {
            stage.querySelectorAll('.dm-src').forEach((x) => x.classList.remove('ring-2', 'ring-indigo-500'));
            el.classList.add('ring-2', 'ring-indigo-500');
            pickedWord = el.dataset.word;
            window.OmniTTS?.playWordAccent?.(pickedWord, 'US', false);
          });
        });
        stage.querySelectorAll('.dm-tgt').forEach((el) => {
          el.addEventListener('dragover', (e) => e.preventDefault());
          el.addEventListener('drop', (e) => { e.preventDefault(); tryMatch(pickedWord, el); });
          el.addEventListener('click', () => { if (pickedWord) tryMatch(pickedWord, el); });
        });
      } else {
        stage.innerHTML = `<div class="text-sm text-theme-muted">Chọn mục trên thanh công cụ để học tập.</div>`;
      }

      renderLucide();
    };

    drawDetail();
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
          <span>Gói Thành Viên Zopalish</span>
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
                <h3 class="text-lg font-bold text-theme-primary">Thanh toán nâng cấp ${planId === 'promax' ? 'Zopalish ProMax' : 'Zopalish Pro'}</h3>
                <p class="text-xs text-theme-muted">Chuyển khoản trực tiếp qua Mã QR chính chủ do Admin cung cấp.</p>
              </div>
              <button id="chk-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-5 h-5"></i></button>
            </div>

            <div class="flex items-center gap-2">
              <input id="chk-promo-input" type="text" value="${escapeHtml(promoCode)}" placeholder="Mã ưu đãi (nếu có)" class="studio-input flex-1 px-3 py-2 text-xs uppercase font-mono" />
              <button id="chk-apply-promo" class="px-3.5 py-2 rounded-xl bg-carbon text-white text-xs font-semibold">Áp dụng</button>
            </div>

            ${order.qr_configured && order.payment_qr_image ? `
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center p-4 rounded-2xl surface-subtle">
                <div class="flex flex-col items-center gap-2 bg-white p-3 rounded-2xl border border-slate-200">
                  <img src="${escapeHtml(order.payment_qr_image)}" alt="Mã QR Ngân hàng Chính chủ" class="w-44 h-44 object-contain" />
                  <span class="text-[11px] font-mono text-slate-500">Quét bằng App Ngân hàng bất kỳ</span>
                </div>
                <div class="space-y-2 text-xs">
                  <div class="text-theme-muted">Số tiền gói ${planId === 'promax' ? 'ProMax' : 'Pro'}:</div>
                  <div class="text-2xl font-extrabold text-emerald-600">${Number(order.final_price_vnd).toLocaleString('vi-VN')}đ ${order.discount_pct ? `<span class="text-xs font-semibold text-indigo-600">(-${order.discount_pct}%)</span>` : ''}</div>
                  ${order.payment_bank_note ? `<div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border whitespace-pre-line text-theme-primary">${escapeHtml(order.payment_bank_note)}</div>` : ''}
                  <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border">
                    <div>Nội dung CK: <strong class="font-mono text-indigo-600">${escapeHtml(order.ref_code)}</strong></div>
                  </div>
                  <button id="chk-copy-ref" class="w-full py-2 rounded-xl bg-indigo-600 text-white font-semibold">Sao chép nội dung chuyển khoản</button>
                </div>
              </div>
            ` : `
              <div class="p-6 rounded-2xl border border-emerald-500/35 bg-emerald-500/10 text-center space-y-2">
                <div class="text-2xl">🎁</div>
                <div class="text-sm sm:text-base font-bold text-emerald-700">${escapeHtml(order.notice_vi || 'Chờ Admin cập nhật mã QR chính chủ — Đang mở khóa trải nghiệm miễn phí!')}</div>
                <p class="text-xs text-theme-muted">Toàn bộ tính năng học tập trên Zopalish hiện đang mở để bạn trải nghiệm thoải mái.</p>
              </div>
            `}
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
              <h1 class="text-2xl font-bold text-theme-primary">Bảng Điều Khiển Hệ Thống Zopalish</h1>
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

          <!-- Admin Official Bank QR Uploader (Persisted in Turso) -->
          <div class="p-5 rounded-2xl border border-emerald-500/30 bg-emerald-500/[0.04] space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div class="text-sm font-bold text-theme-primary">💳 Tải ảnh Mã QR Ngân hàng thật</div>
                <div class="text-xs text-theme-muted">Ảnh QR chính chủ sẽ hiển thị trong mục Nâng cấp gói; nếu xóa trống, hệ thống hiển thị trạng thái Mở khóa miễn phí.</div>
              </div>
              ${cfg.payment_qr_image ? `<button id="adm-qr-clear-btn" class="px-3 py-1 rounded-full bg-rose-500/15 text-rose-600 text-xs font-bold">Xóa mã QR</button>` : ''}
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
              <div class="space-y-2">
                <input id="adm-qr-file" type="file" accept="image/png,image/jpeg,image/webp" class="block w-full text-xs text-theme-muted file:mr-3 file:py-1.5 file:px-3 file:rounded-full file:border-0 file:bg-carbon file:text-white file:text-xs file:font-semibold" />
                <textarea id="adm-bank-note" rows="2" placeholder="Ghi chú chuyển khoản (VD: Tên ngân hàng / Chủ TK / SĐT Zalo hỗ trợ)..." class="studio-input w-full p-2.5 text-xs">${escapeHtml(cfg.payment_bank_note || '')}</textarea>
                <button id="adm-qr-save-btn" class="px-4 py-2 rounded-full bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700">Lưu Mã QR &amp; Thông tin lên Cloud</button>
              </div>
              <div class="flex items-center justify-center p-3 rounded-2xl bg-white border border-[var(--border-glass)] min-h-[120px]">
                ${cfg.payment_qr_image ? `<img id="adm-qr-preview" src="${escapeHtml(cfg.payment_qr_image)}" alt="QR Preview" class="w-32 h-32 object-contain" />` : `<span id="adm-qr-empty" class="text-xs text-slate-400">Chưa tải lên ảnh QR nào</span>`}
              </div>
            </div>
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
      let uploadedQrDataUrl = cfg.payment_qr_image || '';
      document.getElementById('adm-qr-file')?.addEventListener('change', (e) => {
        const f = e.target.files?.[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
          const img = new Image();
          img.onload = () => {
            const scale = Math.min(1, 380 / Math.max(img.width, img.height));
            const cv = document.createElement('canvas');
            cv.width = Math.round(img.width * scale);
            cv.height = Math.round(img.height * scale);
            cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
            uploadedQrDataUrl = cv.toDataURL('image/png');
            const prev = document.getElementById('adm-qr-preview');
            if (prev) prev.src = uploadedQrDataUrl;
            else {
              const em = document.getElementById('adm-qr-empty');
              if (em) em.outerHTML = `<img id="adm-qr-preview" src="${uploadedQrDataUrl}" alt="QR Preview" class="w-32 h-32 object-contain" />`;
            }
          };
          img.src = String(reader.result || '');
        };
        reader.readAsDataURL(f);
      });
      document.getElementById('adm-qr-save-btn')?.addEventListener('click', async () => {
        const note = document.getElementById('adm-bank-note')?.value?.trim() || '';
        try {
          await window.OmniAPI.post('/api/admin/settings', { payment_qr_image: uploadedQrDataUrl, payment_bank_note: note });
          toast('Đã lưu Mã QR Ngân hàng thật lên Turso Cloud!', 'success');
          renderAdminView();
        } catch (err) { toast(err.message, 'error'); }
      });
      document.getElementById('adm-qr-clear-btn')?.addEventListener('click', async () => {
        try {
          await window.OmniAPI.post('/api/admin/settings', { payment_qr_image: '', payment_bank_note: '' });
          toast('Đã xóa mã QR thanh toán — Mở khóa trải nghiệm miễn phí!', 'info');
          renderAdminView();
        } catch (err) { toast(err.message, 'error'); }
      });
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
