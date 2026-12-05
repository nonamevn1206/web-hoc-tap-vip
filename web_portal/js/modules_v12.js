/* ==========================================================================
   OmniEnglish AI V14 — Dedicated Views:
   1. Mầm non & K12 (Global Success Lớp 1-12 + Đề THPTQG)
   2. Tài liệu & Đề cương (+ Ngữ pháp A1-C2 & 120 Bài 4 Kỹ năng)
   3. Gói thành viên & VietQR Checkout (Zero Beta/Trial Switches!)
   4. Quản trị Admin (Strict Role === 'admin' Guarded Console)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  let k12Stage = 'preschool';
  let k12Grade = 0; // 0 = preschool | 1..12 = grade_num
  let k12Data = { lessons: [], school_exams: [] };
  let activeK12Lesson = null;
  let k12QuizStreak = 0;
  let k12SemesterFilter = '';
  let k12SemestersCache = [];
  let activeK12Semester = null;

  let guideCefr = window.OmniState?.globalCefr || '';
  let guideCefrOverridden = false;
  let guideCategory = '';
  let guideQuery = '';
  let guideSubMode = 'guides'; // 'guides' | 'grammar' | 'tracks'
  let guidesCache = [];
  let activeStudyGuideDrill = null;

  const STAGE_GRADES = {
    preschool: [{ g: 0, label: 'Mầm non (20 Chủ đề)' }],
    primary: [1, 2, 3, 4, 5].map((g) => ({ g, label: `Lớp ${g}` })),
    secondary: [6, 7, 8, 9].map((g) => ({ g, label: `Lớp ${g}` })),
    highschool: [10, 11, 12].map((g) => ({ g, label: `Lớp ${g}` })),
  };

  const PRESCHOOL_ART_KEYWORDS = [
    ['apple', 'apple.svg'], ['fruit', 'apple.svg'], ['ball', 'ball.svg'], ['toy', 'ball.svg'],
    ['book', 'book.svg'], ['read', 'book.svg'], ['bike', 'bike.svg'], ['bicycle', 'bike.svg'],
    ['cat', 'cat.svg'], ['kitten', 'cat.svg'], ['dog', 'dog.svg'], ['puppy', 'dog.svg'],
    ['duck', 'duck.svg'], ['sun', 'sun.svg'], ['morning', 'sun.svg'], ['family', 'family.svg'],
    ['mom', 'family.svg'], ['dad', 'family.svg'], ['school', 'school.svg'], ['class', 'school.svg'],
    ['car', 'car.svg'], ['bus', 'car.svg'], ['fish', 'fish.svg'], ['flower', 'flower.svg'],
    ['house', 'house.svg'], ['home', 'house.svg'], ['tree', 'tree.svg'], ['garden', 'tree.svg'],
    ['rainbow', 'rainbow.svg'], ['color', 'rainbow.svg'], ['star', 'star.svg'],
    ['music', 'music.svg'], ['sing', 'music.svg'], ['bird', 'bird.svg'],
  ];

  function buildPreschoolSvgCard(v, idx) {
    const wordStr = String(v?.word || 'word');
    const low = `${wordStr} ${v?.meaning_vi || ''}`.toLowerCase();
    let artFile = '';
    for (const [kw, fname] of PRESCHOOL_ART_KEYWORDS) {
      if (low.includes(kw)) { artFile = fname; break; }
    }
    if (!artFile) {
      const cycle = ['sun.svg', 'book.svg', 'ball.svg', 'tree.svg', 'flower.svg', 'house.svg', 'star.svg', 'rainbow.svg'];
      artFile = cycle[(Number(idx) || 0) % cycle.length];
    }
    const safeWord = escapeHtml(wordStr.slice(0, 22));
    return `
      <div class="relative rounded-2xl overflow-hidden mb-2 border border-amber-300/40 bg-amber-50/40 shadow-sm">
        <img src="/assets/v5-preschool/${artFile}" alt="${safeWord}" class="w-full h-32 object-cover block" loading="lazy" />
        <div class="px-3 py-1.5 bg-slate-900/80 text-white text-center text-xs font-extrabold tracking-wide truncate">${safeWord}</div>
      </div>
    `;
  }

  /* ========================================================================
     1. MẦM NON & K12 (STAGE -> GRADE -> UNIT -> 4 SKILLS + PRESCHOOL GAMES)
     ======================================================================== */
  async function renderK12View(stageFilter = null) {
    if (stageFilter !== null && stageFilter !== undefined && ['preschool', 'primary', 'secondary', 'highschool'].includes(String(stageFilter))) {
      k12Stage = String(stageFilter);
      k12Grade = STAGE_GRADES[k12Stage][0].g;
      activeK12Lesson = null;
      activeK12Semester = null;
    }
    const host = document.getElementById('ws-k12');
    if (!host) return;

    if (activeK12Semester) {
      renderK12SemesterDetail(host, activeK12Semester);
      return;
    }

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
              <span>Zopalish K12 • Mầm Non 20 Chủ Đề &amp; Global Success Lớp 1–12</span>
            </span>
            <h1 class="text-2xl sm:text-3xl font-bold tracking-tight text-theme-primary">Tiếng Anh Mầm Non &amp; Phổ Thông K12</h1>
            <p class="text-sm text-theme-muted mt-1">Chọn Cấp học → Lớp → Unit để luyện trọn bộ 4 Kỹ năng, Trò chơi Mầm non, Đề cương Học kỳ (GK1/HK1/GK2/HK2) &amp; Đề THPTQG.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            ${[
              { id: 'preschool', label: 'Mầm non (20 Chủ đề)' },
              { id: 'primary', label: 'Tiểu học (Lớp 1–5)' },
              { id: 'secondary', label: 'THCS (Lớp 6–9)' },
              { id: 'highschool', label: 'THPT & THPTQG' },
            ].map((s) => `
              <button class="k12-stage-btn px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${k12Stage === s.id ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted hover:text-theme-primary'}" data-stage="${s.id}">${s.label}</button>
            `).join('')}
            <button type="button" id="k12-open-s1-rev" onclick="window.OmniUltra?.openK12RevisionOverlay?.()" class="px-3.5 py-1.5 rounded-full text-xs font-bold bg-indigo-600 text-white hover:bg-indigo-700 transition">📚 Ôn tập HK1 Lớp 2–5 &amp; Ma trận K12</button>
            <button type="button" id="k12-open-units-104" onclick="window.OmniUltra?.openK12UnitsStudio?.(2, 1)" class="px-3.5 py-1.5 rounded-full text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700 transition">🧭 Học 104 Units Mầm non → Lớp 12 (HK1 &amp; HK2)</button>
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

      ${k12Stage !== 'preschool' && k12Grade >= 1 ? `<div id="k12-semesters-box" class="luxury-card p-6 space-y-4"></div>` : ''}

      <div id="k12-school-exams-box" class="luxury-card p-6 space-y-4"></div>
    `;

    host.querySelectorAll('.k12-stage-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderK12View(btn.dataset.stage || 'preschool'));
    });
    host.querySelectorAll('.k12-grade-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        k12Grade = Number(btn.dataset.grade || 0);
        activeK12Semester = null;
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

    const semBox = document.getElementById('k12-semesters-box');
    if (semBox && k12Stage !== 'preschool' && k12Grade >= 1) {
      await loadK12SemestersBox(host, semBox);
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
    const studyDoc = les.study_doc || sectionsMeta.study_doc || (
      (sectionsMeta.chant_song || sectionsMeta.mini_story || sectionsMeta.chant || sectionsMeta.overview_vi || sectionsMeta.topic_overview_vi || sectionsMeta.key_patterns)
        ? sectionsMeta
        : {}
    );
    const secTabs = sectionsMeta.sections || [];
    let activeTab = isPre ? 'cards' : (isSec ? 'getting_started' : 'vocab');
    let activeQuizFilter = 'all';

    const formatErrorSpotPrompt = (raw) => {
      const safe = escapeHtml(raw);
      return safe.replace(/\(([A-D])\)\s*([^\(\n]+?)(?=\s*\([A-D]\)|[.?!]|$)/g, (_, letter, seg) => (
        `<span class="inline-flex items-baseline gap-1 px-1.5 py-0.5 mx-0.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20"><strong class="font-mono text-indigo-600">(${letter})</strong> <span class="underline decoration-indigo-400/70 underline-offset-2">${seg.trim()}</span></span>`
      ));
    };

    const renderVocabGrid = (items) => `
      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
        ${items.map((v, vIdx) => `
          <button type="button" class="k12-card-speak p-3.5 rounded-2xl surface-subtle hairline-border hover:border-indigo-500 text-left space-y-1.5 transition min-w-0" data-word="${escapeHtml(v.word)}">
            ${v.svg_html ? v.svg_html : (isPre ? buildPreschoolSvgCard(v, vIdx) : `<div class="text-2xl">${escapeHtml(v.emoji || '📘')}</div>`)}
            <div class="flex items-baseline justify-between gap-1">
              <span class="text-sm font-extrabold text-theme-primary break-words">${escapeHtml(v.word)}</span>
              <span class="text-[10px] font-mono text-indigo-600 shrink-0">${escapeHtml(v.pos || '')}</span>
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

    const QUIZ_FILTERS = [
      { id: 'all', label: 'Tất cả', match: () => true },
      { id: 'mcq', label: 'Trắc nghiệm', match: (t) => ['mcq', 'meaning_match', 'odd_one_out'].includes(t) },
      { id: 'fill_group', label: 'Điền từ / Word Form', match: (t) => ['fill', 'word_form', 'missing_letter'].includes(t) },
      { id: 'unscramble', label: 'Xếp câu', match: (t) => t === 'unscramble' },
      { id: 'error_spot', label: 'Tìm lỗi sai', match: (t) => t === 'error_spot' },
      { id: 'rewrite', label: 'Viết lại câu', match: (t) => t === 'rewrite' },
      { id: 'pronunciation_stress', label: 'Phát âm / Trọng âm', match: (t) => t === 'pronunciation_stress' },
      { id: 'reading_cloze', label: 'Đọc điền', match: (t) => t === 'reading_cloze' },
      { id: 'listen_pick', label: 'Nghe chọn', match: (t) => ['listen_pick', 'picture_sound'].includes(t) },
      { id: 'match_pairs', label: 'Ghép cặp', match: (t) => t === 'match_pairs' },
    ];

    const normalizeMatchPairs = (opts) => {
      if (!Array.isArray(opts)) return [];
      return opts.map((p, idx) => {
        if (p && typeof p === 'object' && !Array.isArray(p)) {
          return {
            id: String(idx),
            en: String(p.en ?? p.left ?? p.word ?? p.term ?? ''),
            vi: String(p.vi ?? p.right ?? p.meaning ?? p.def ?? ''),
          };
        }
        if (Array.isArray(p) && p.length >= 2) {
          return { id: String(idx), en: String(p[0]), vi: String(p[1]) };
        }
        const raw = String(p || '');
        const parts = raw.split(/\s*(?:::|=>|->|\|)\s*/);
        return { id: String(idx), en: parts[0] || raw, vi: parts[1] || raw };
      }).filter((x) => x.en && x.vi);
    };

    const renderInteractiveQuizList = (targetEl) => {
      const qTypeCounts = {};
      QUIZ_FILTERS.forEach((f) => {
        qTypeCounts[f.id] = quizzes.filter((q) => f.match(String(q.q_type || 'mcq').toLowerCase())).length;
      });
      const activeFilterObj = QUIZ_FILTERS.find((f) => f.id === activeQuizFilter) || QUIZ_FILTERS[0];
      const filteredQuizzes = quizzes
        .map((q, origIdx) => ({ q, origIdx }))
        .filter(({ q }) => activeFilterObj.match(String(q.q_type || 'mcq').toLowerCase()));

      const filterBarHtml = quizzes.length ? `
        <div class="flex flex-wrap gap-1.5 pb-2 border-b border-[var(--border-glass)]">
          ${QUIZ_FILTERS.filter((f) => f.id === 'all' || qTypeCounts[f.id] > 0).map((f) => `
            <button type="button" data-qfilter="${f.id}" class="k12-qfilter-btn px-3 py-1 rounded-full text-[11px] font-bold border transition ${activeQuizFilter === f.id ? 'bg-carbon text-white border-carbon' : 'surface-subtle text-theme-secondary border-[var(--border-glass)] hover:border-indigo-400'}">
              ${escapeHtml(f.label)} <span class="opacity-75 font-mono">(${qTypeCounts[f.id]})</span>
            </button>
          `).join('')}
        </div>
      ` : '';

      const cardsHtml = filteredQuizzes.map(({ q, origIdx }, dispIdx) => {
        const qtype = String(q.q_type || 'mcq').toLowerCase();
        const promptTxt = q.prompt || q.q || '';
        const opts = q.options || [];
        const expectedAns = q.answer !== undefined ? String(q.answer) : (opts[q.ans] ?? '');
        const explainTxt = q.explanation_vi || q.explain_vi || '';

        if (qtype === 'unscramble') {
          return `
            <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3" data-k12q="${origIdx}" data-qtype="unscramble" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(explainTxt)}">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="text-sm font-bold text-theme-primary">${dispIdx + 1}. ${escapeHtml(promptTxt)}</div>
                <span class="px-2 py-0.5 rounded-full bg-emerald-500/12 text-emerald-700 text-[10px] font-bold">Xếp câu</span>
              </div>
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

        if (['fill', 'word_form', 'missing_letter'].includes(qtype)) {
          const badgeLabel = qtype === 'word_form' ? 'Word Form' : (qtype === 'missing_letter' ? 'Điền chữ cái' : 'Điền từ');
          return `
            <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-2.5" data-k12q="${origIdx}" data-qtype="${escapeHtml(qtype)}" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(explainTxt)}">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="text-sm font-bold text-theme-primary">${dispIdx + 1}. ${escapeHtml(promptTxt)}</div>
                <div class="flex items-center gap-1.5">
                  <span class="px-2 py-0.5 rounded-full bg-sky-500/12 text-sky-700 text-[10px] font-bold">${badgeLabel}</span>
                  ${q.audio_word ? `<button type="button" class="k12-q-audio px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold" data-word="${escapeHtml(q.audio_word)}">🔊 Nghe từ</button>` : ''}
                </div>
              </div>
              ${q.hint_vi ? `<div class="text-[11px] text-theme-muted">💡 Gợi ý: ${escapeHtml(q.hint_vi)}</div>` : ''}
              <div class="flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
                <input type="text" placeholder="Gõ đáp án tiếng Anh chính xác..." class="k12-fill-inp studio-input flex-1 px-3 py-2 text-xs sm:text-sm font-mono min-w-0" />
                <button type="button" class="k12-fill-check px-4 py-2 rounded-xl bg-carbon text-white text-xs font-bold shrink-0">Kiểm tra</button>
              </div>
              <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
            </div>
          `;
        }

        if (qtype === 'match_pairs') {
          const pairs = normalizeMatchPairs(opts);
          const rightShuffled = pairs.slice().sort(() => Math.random() - 0.5);
          return `
            <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3" data-k12q="${origIdx}" data-qtype="match_pairs" data-total="${pairs.length}" data-explain="${escapeHtml(explainTxt)}">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="text-sm font-bold text-theme-primary">${dispIdx + 1}. ${escapeHtml(promptTxt || 'Ghép cặp từ tiếng Anh với nghĩa tiếng Việt tương ứng')}</div>
                <span class="k12-mp-status px-2.5 py-0.5 rounded-full bg-indigo-500/12 text-indigo-700 text-[11px] font-mono font-bold">0/${pairs.length} cặp</span>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div class="space-y-1.5">
                  ${pairs.map((p) => `
                    <button type="button" class="k12-mp-left w-full p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-left text-xs sm:text-sm font-bold text-theme-primary transition" data-pid="${escapeHtml(p.id)}" data-word="${escapeHtml(p.en)}">${escapeHtml(p.en)}</button>
                  `).join('')}
                </div>
                <div class="space-y-1.5">
                  ${rightShuffled.map((p) => `
                    <button type="button" class="k12-mp-right w-full p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-left text-xs sm:text-sm font-semibold text-theme-secondary transition" data-pid="${escapeHtml(p.id)}">${escapeHtml(p.vi)}</button>
                  `).join('')}
                </div>
              </div>
              <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
            </div>
          `;
        }

        const typeBadgeMap = {
          error_spot: 'Tìm lỗi sai',
          rewrite: 'Viết lại câu',
          pronunciation_stress: 'Phát âm / Trọng âm',
          reading_cloze: 'Đọc điền',
          listen_pick: 'Nghe chọn',
          picture_sound: 'Nghe & Chọn hình',
          meaning_match: 'Ghép nghĩa',
          odd_one_out: 'Khác loại',
        };
        const typeLabel = typeBadgeMap[qtype] || '';
        const renderedPrompt = qtype === 'picture_sound' && q.audio_word ? 'Nghe và chọn đáp án phù hợp.' : qtype === 'error_spot' ? formatErrorSpotPrompt(promptTxt) : escapeHtml(promptTxt);
        const gridCols = qtype === 'rewrite' || opts.some((o) => String(o).length > 34)
          ? 'grid-cols-1 sm:grid-cols-2'
          : 'grid-cols-2 sm:grid-cols-4';

        return `
          <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-3" data-k12q="${origIdx}" data-qtype="${escapeHtml(qtype)}" data-exp="${escapeHtml(expectedAns)}" data-explain="${escapeHtml(explainTxt)}">
            ${q.passage || q.context ? `<div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs text-theme-secondary leading-relaxed whitespace-pre-line">${escapeHtml(q.passage || q.context)}</div>` : ''}
            <div class="flex items-start justify-between gap-2 flex-wrap">
              <div class="text-sm font-bold text-theme-primary leading-relaxed flex-1 min-w-0">${dispIdx + 1}. ${renderedPrompt}</div>
              <div class="flex items-center gap-1.5 shrink-0">
                ${typeLabel ? `<span class="px-2 py-0.5 rounded-full bg-indigo-500/12 text-indigo-700 text-[10px] font-bold">${escapeHtml(typeLabel)}</span>` : ''}
                ${q.audio_word ? `<button type="button" class="k12-q-audio px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold" data-word="${escapeHtml(q.audio_word)}">🔊 Nghe</button>` : ''}
              </div>
            </div>
            <div class="grid ${gridCols} gap-2">
              ${opts.map((opt) => {
                const matchV = vocab.find((v) => v.word.toLowerCase() === String(opt).toLowerCase());
                return `
                  <button type="button" class="k12-q-opt p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-xs sm:text-sm font-semibold text-theme-primary text-center space-y-1 transition break-words" data-val="${escapeHtml(opt)}">
                    ${isPre && matchV ? `<div class="text-2xl">${escapeHtml(matchV.emoji || '✨')}</div>` : ''}
                    <div>${escapeHtml(opt)}</div>
                  </button>
                `;
              }).join('')}
            </div>
            <div class="k12-q-fb hidden text-xs p-2.5 rounded-xl"></div>
          </div>
        `;
      }).join('') || `<div class="text-sm text-theme-muted">Không có câu hỏi thuộc dạng này.</div>`;

      targetEl.innerHTML = filterBarHtml + `<div class="space-y-3">${cardsHtml}</div>`;

      targetEl.querySelectorAll('.k12-qfilter-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          activeQuizFilter = btn.dataset.qfilter || 'all';
          renderInteractiveQuizList(targetEl);
        });
      });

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

      const checkFillBox = (box) => {
        if (!box) return;
        const got = (box.querySelector('.k12-fill-inp')?.value || '').trim().toLowerCase();
        const rawExp = String(box.dataset.exp || '').trim();
        const accepted = rawExp.split(/\s*[\/|]\s*/).map((x) => x.trim().toLowerCase()).filter(Boolean);
        const ok = got !== '' && (got === rawExp.toLowerCase() || accepted.includes(got));
        markFeedback(box, ok, rawExp);
      };

      targetEl.querySelectorAll('.k12-fill-check').forEach((btn) => {
        btn.addEventListener('click', () => checkFillBox(btn.closest('[data-k12q]')));
      });
      targetEl.querySelectorAll('.k12-fill-inp').forEach((inp) => {
        inp.addEventListener('keydown', (e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            checkFillBox(inp.closest('[data-k12q]'));
          }
        });
      });

      targetEl.querySelectorAll('[data-qtype="unscramble"]').forEach((box) => {
        const outEl = box.querySelector('.k12-unscr-out');
        let picked = [];
        const renderPicked = () => {
          outEl.innerHTML = picked
            .map((p, pi) => `<button type="button" data-pi="${pi}" class="k12-unscr-picked px-2.5 py-1 rounded-lg bg-indigo-500/15 hover:bg-rose-500/15 transition">${escapeHtml(p.tok)}</button>`)
            .join('');
          outEl.querySelectorAll('.k12-unscr-picked').forEach((pb) => {
            pb.addEventListener('click', () => {
              const removed = picked.splice(Number(pb.dataset.pi), 1)[0];
              if (removed) {
                const chip = box.querySelector(`.k12-unscr-chip[data-ti="${removed.ti}"]`);
                if (chip) { chip.disabled = false; chip.classList.remove('opacity-40'); }
              }
              renderPicked();
            });
          });
        };
        box.querySelectorAll('.k12-unscr-chip').forEach((ch) => {
          ch.addEventListener('click', () => {
            ch.disabled = true;
            ch.classList.add('opacity-40');
            picked.push({ ti: ch.dataset.ti, tok: ch.dataset.tok });
            renderPicked();
          });
        });
        box.querySelector('.k12-unscr-clear')?.addEventListener('click', () => {
          picked = [];
          box.querySelectorAll('.k12-unscr-chip').forEach((ch) => { ch.disabled = false; ch.classList.remove('opacity-40'); });
          renderPicked();
        });
        box.querySelector('.k12-unscr-check')?.addEventListener('click', () => {
          const got = picked.map((p) => p.tok).join(' ').replace(/\s+([,.!?;:])/g, '$1').trim().toLowerCase();
          const exp = String(box.dataset.exp || '').replace(/\s+([,.!?;:])/g, '$1').trim().toLowerCase();
          markFeedback(box, got === exp, box.dataset.exp);
        });
      });

      targetEl.querySelectorAll('[data-qtype="match_pairs"]').forEach((box) => {
        const total = Number(box.dataset.total || 0);
        let selectedLeft = null;
        let matchedCount = 0;
        const statusEl = box.querySelector('.k12-mp-status');

        box.querySelectorAll('.k12-mp-left').forEach((lBtn) => {
          lBtn.addEventListener('click', () => {
            if (lBtn.disabled || box.dataset.done === '1') return;
            box.querySelectorAll('.k12-mp-left').forEach((x) => x.classList.remove('ring-2', 'ring-indigo-500'));
            lBtn.classList.add('ring-2', 'ring-indigo-500');
            selectedLeft = lBtn;
            if (lBtn.dataset.word) window.OmniTTS?.playWordAccent?.(lBtn.dataset.word, 'US', false);
          });
        });

        box.querySelectorAll('.k12-mp-right').forEach((rBtn) => {
          rBtn.addEventListener('click', () => {
            if (rBtn.disabled || !selectedLeft || box.dataset.done === '1') return;
            if (selectedLeft.dataset.pid === rBtn.dataset.pid) {
              selectedLeft.disabled = true;
              rBtn.disabled = true;
              selectedLeft.classList.remove('ring-2', 'ring-indigo-500');
              selectedLeft.classList.add('!bg-emerald-500/15', '!border-emerald-500', '!text-emerald-700');
              rBtn.classList.add('!bg-emerald-500/15', '!border-emerald-500', '!text-emerald-700');
              selectedLeft = null;
              matchedCount += 1;
              if (statusEl) statusEl.textContent = `${matchedCount}/${total} cặp`;
              window.OmniSFX?.play?.('success');
              if (matchedCount >= total && total > 0) {
                box.dataset.done = '1';
                markFeedback(box, true, 'Hoàn thành ghép tất cả các cặp!');
              }
            } else {
              const badL = selectedLeft;
              badL.classList.add('!bg-rose-500/20', '!border-rose-500');
              rBtn.classList.add('!bg-rose-500/20', '!border-rose-500');
              window.OmniSFX?.play?.('error');
              setTimeout(() => {
                badL.classList.remove('!bg-rose-500/20', '!border-rose-500', 'ring-2', 'ring-indigo-500');
                rBtn.classList.remove('!bg-rose-500/20', '!border-rose-500');
              }, 450);
              selectedLeft = null;
            }
          });
        });
      });
    };

    const renderPreschoolStoryTab = () => {
      const pf = studyDoc.phonics_focus;
      const fallbackVocab = vocab.slice(0, 4);
      const chant = (studyDoc.chant_song && (typeof studyDoc.chant_song === 'string' || studyDoc.chant_song.title || studyDoc.chant_song.lines?.length || studyDoc.chant_song.lyrics_en))
        ? studyDoc.chant_song
        : (studyDoc.chant ? { title: `Sing Along: ${les.title}`, lyrics_en: studyDoc.chant } : {
            title: `Sing Along: ${les.title}`,
            lines: (fallbackVocab.length ? fallbackVocab : [{ word: 'hello', meaning_vi: 'xin chào' }]).map((fv) => ({
              en: `Clap and sing "${fv.word}", learn with joy all day!`,
              vi: `Vỗ tay hát "${fv.word}" (${fv.meaning_vi || fv.word}), bé học thật vui!`,
            })),
          });
      const story = (studyDoc.mini_story && (typeof studyDoc.mini_story === 'string' || studyDoc.mini_story.title || studyDoc.mini_story.lines?.length || studyDoc.mini_story.sentences?.length))
        ? studyDoc.mini_story
        : {
            title: `Mini Story: ${les.title}`,
            lines: [
              { en: `Leo and Mia discover "${les.title}" in the sunny garden.`, vi: `Leo và Mia cùng khám phá chủ đề "${les.title_vi || les.title}" ngoài khu vườn nắng đẹp.` },
              ...(fallbackVocab.map((fv) => ({
                en: fv.example_en || `Look! It is ${fv.word}.`,
                vi: `Nhìn kìa! Đó là ${fv.meaning_vi || fv.word} (${fv.word}).`,
              }))),
            ],
          };
      const patterns = studyDoc.key_patterns || [];

      const renderBilingualLines = (obj, fallbackText) => {
        if (typeof obj === 'string') return `<p class="text-sm text-theme-primary whitespace-pre-line leading-relaxed">${escapeHtml(obj)}</p>`;
        const lines = obj.lines || obj.sentences || [];
        if (Array.isArray(lines) && lines.length) {
          return lines.map((ln) => {
            if (typeof ln === 'string') return `<div class="text-sm text-theme-primary">${escapeHtml(ln)}</div>`;
            return `
              <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border space-y-0.5">
                <div class="text-sm font-bold text-theme-primary">${escapeHtml(ln.en || ln.text || '')}</div>
                ${ln.vi ? `<div class="text-xs text-emerald-600 font-medium">${escapeHtml(ln.vi)}</div>` : ''}
              </div>
            `;
          }).join('');
        }
        const enTxt = obj.lyrics_en || obj.text_en || obj.text || fallbackText || '';
        const viTxt = obj.lyrics_vi || obj.text_vi || obj.vi || '';
        return `
          ${enTxt ? `<p class="text-sm font-semibold text-theme-primary whitespace-pre-line leading-relaxed">${escapeHtml(enTxt)}</p>` : ''}
          ${viTxt ? `<p class="text-xs text-emerald-600 whitespace-pre-line mt-2">${escapeHtml(viTxt)}</p>` : ''}
        `;
      };

      const extractSpeechText = (obj) => {
        if (!obj) return '';
        if (typeof obj === 'string') return obj;
        const lines = obj.lines || obj.sentences;
        if (Array.isArray(lines) && lines.length) {
          return lines.map((l) => (typeof l === 'string' ? l : (l.en || l.text || ''))).join('. ');
        }
        return obj.lyrics_en || obj.text_en || obj.text || '';
      };

      const chantSpeech = extractSpeechText(chant);
      const storySpeech = extractSpeechText(story);

      return `
        <div class="space-y-4">
          ${studyDoc.overview_vi ? `
            <div class="p-4 rounded-2xl bg-pink-500/10 border border-pink-500/25 text-xs sm:text-sm text-theme-primary leading-relaxed">
              🌈 <strong>Mục tiêu bài học cho bé:</strong> ${escapeHtml(studyDoc.overview_vi)}
            </div>
          ` : ''}

          ${pf ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-indigo-600">🔤 Góc Phonics &amp; Phát âm</span>
                ${(pf.sound || pf.focus_sound) ? `<button type="button" class="k12-ex-speak px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold" data-text="${escapeHtml((pf.words || []).join(', ') || pf.sound || pf.focus_sound)}">🔊 Nghe âm</button>` : ''}
              </div>
              ${typeof pf === 'string' ? `<div class="text-sm font-semibold text-theme-primary">${escapeHtml(pf)}</div>` : `
                <div class="text-sm font-extrabold text-theme-primary">${escapeHtml(pf.sound || pf.letters || pf.title || '')} ${pf.tip_vi ? `— <span class="font-normal text-theme-secondary">${escapeHtml(pf.tip_vi)}</span>` : ''}</div>
                ${Array.isArray(pf.words) ? `<div class="flex flex-wrap gap-1.5">${pf.words.map((w) => `<button type="button" class="k12-card-speak px-2.5 py-1 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs font-bold text-indigo-600" data-word="${escapeHtml(w)}">🔊 ${escapeHtml(w)}</button>`).join('')}</div>` : ''}
              `}
            </div>
          ` : ''}

          ${(chant && (typeof chant === 'string' || chant.title || chantSpeech)) ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-fuchsia-600">🎵 Bài hát / Chant: ${escapeHtml(chant.title || 'Sing Along!')}</span>
                ${chantSpeech ? `<button type="button" class="k12-ex-speak px-3 py-1 rounded-full bg-fuchsia-600 text-white text-xs font-bold" data-text="${escapeHtml(chantSpeech)}">🔊 Nghe bài hát</button>` : ''}
              </div>
              <div class="space-y-1.5">${renderBilingualLines(chant, '')}</div>
            </div>
          ` : ''}

          ${(story && (typeof story === 'string' || story.title || storySpeech)) ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-emerald-600">📖 Truyện ngắn song ngữ: ${escapeHtml(story.title || 'Mini Story')}</span>
                ${storySpeech ? `<button type="button" class="k12-ex-speak px-3 py-1 rounded-full bg-emerald-600 text-white text-xs font-bold" data-text="${escapeHtml(storySpeech)}">🔊 Nghe truyện</button>` : ''}
              </div>
              <div class="space-y-1.5">${renderBilingualLines(story, '')}</div>
            </div>
          ` : ''}

          ${Array.isArray(patterns) && patterns.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2">
              <div class="text-xs font-bold uppercase text-cyan-600">💬 Mẫu câu giao tiếp cho bé</div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                ${patterns.map((pt) => {
                  const en = typeof pt === 'string' ? pt : (pt.en || pt.pattern || '');
                  const vi = typeof pt === 'string' ? '' : (pt.vi || pt.meaning_vi || '');
                  return `
                    <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border flex items-center justify-between gap-2">
                      <div class="min-w-0">
                        <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(en)}</div>
                        ${vi ? `<div class="text-[11px] text-theme-muted">${escapeHtml(vi)}</div>` : ''}
                      </div>
                      ${en ? `<button type="button" class="k12-ex-speak px-2.5 py-1 rounded-full surface-subtle text-[11px] font-bold text-indigo-600 shrink-0" data-text="${escapeHtml(en)}">🔊</button>` : ''}
                    </div>
                  `;
                }).join('')}
              </div>
            </div>
          ` : ''}

          ${studyDoc.parent_tips_vi ? `
            <div class="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/25 text-xs sm:text-sm text-amber-800 leading-relaxed">
              👨‍👩‍👧 <strong>Gợi ý cho Ba Mẹ đồng hành:</strong> ${escapeHtml(studyDoc.parent_tips_vi)}
            </div>
          ` : ''}
        </div>
      `;
    };

    const renderTopicDossierTab = () => {
      const colls = studyDoc.key_collocations || [];
      const wf = studyDoc.word_family || [];
      const cdial = studyDoc.communication_dialogue || [];
      const wg = studyDoc.writing_guide || {};
      const tips = studyDoc.exam_tips_vi;
      const objectives = studyDoc.objectives || [];
      const worksheet = studyDoc.worksheet_items || [];
      const phonicsFocus = studyDoc.phonics_or_focus || '';
      const phonicsChant = studyDoc.phonics_chant || '';
      const cdialSpeech = cdial.map((d) => d.text || d.en || '').filter(Boolean).join('. ');

      return `
        <div class="space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2 p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25">
            <div class="text-xs sm:text-sm font-bold text-indigo-800">📚 Tài liệu Chủ đề &amp; Phiếu tự luyện (${escapeHtml(les.grade_label)})</div>
            <button type="button" onclick="window.print?.()" class="px-3 py-1 rounded-full bg-carbon text-white text-xs font-semibold hover:opacity-90">🖨️ In phiếu học tập</button>
          </div>

          ${(Array.isArray(objectives) && objectives.length) ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2">
              <div class="text-xs font-bold uppercase text-indigo-600">🎯 Mục tiêu cần đạt (${objectives.length})</div>
              <ul class="list-disc pl-5 text-xs sm:text-sm text-theme-primary space-y-1">
                ${objectives.map((o) => `<li>${escapeHtml(o)}</li>`).join('')}
              </ul>
              ${phonicsFocus ? `<div class="mt-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs font-bold text-amber-800">🔑 Trọng tâm: ${escapeHtml(phonicsFocus)}</div>` : ''}
              ${phonicsChant ? `
                <div class="mt-2 flex items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border">
                  <div class="text-xs sm:text-sm font-semibold text-theme-primary">🎵 ${escapeHtml(phonicsChant)}</div>
                  <button type="button" class="k12-ex-speak px-2.5 py-1 rounded-full bg-indigo-600 text-white text-[11px] font-bold shrink-0" data-text="${escapeHtml(phonicsChant)}">🔊 Nghe</button>
                </div>
              ` : ''}
            </div>
          ` : ''}

          ${studyDoc.topic_overview_vi ? `
            <div class="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 text-xs sm:text-sm text-theme-primary leading-relaxed">
              📘 <strong>Tổng quan chủ đề:</strong> ${escapeHtml(studyDoc.topic_overview_vi)}
            </div>
          ` : ''}

          ${Array.isArray(worksheet) && worksheet.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-bold uppercase text-sky-600">📝 Bảng Từ vựng &amp; Phát âm nhanh (${worksheet.length} mục)</span>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                ${worksheet.map((w) => `
                  <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border flex items-center justify-between gap-2">
                    <div class="min-w-0">
                      <div class="text-xs font-bold text-theme-primary truncate">${escapeHtml(w.item || '')}</div>
                      <div class="text-[11px] text-theme-muted truncate">${escapeHtml(w.task || '')}</div>
                    </div>
                    ${w.audio ? `<button type="button" class="k12-card-speak px-2.5 py-1 rounded-lg surface-subtle text-[11px] font-bold text-indigo-600 shrink-0" data-word="${escapeHtml(w.audio)}">🔊</button>` : ''}
                  </div>
                `).join('')}
              </div>
            </div>
          ` : ''}

          ${Array.isArray(colls) && colls.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="text-xs font-bold uppercase text-indigo-600">💎 Collocations &amp; Cụm từ ăn điểm (${colls.length})</div>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                ${colls.map((c) => {
                  const phrase = typeof c === 'string' ? c : (c.phrase || c.en || c.collocation || '');
                  const vi = typeof c === 'string' ? '' : (c.meaning_vi || c.vi || '');
                  const ex = typeof c === 'string' ? '' : (c.example || c.example_en || '');
                  return `
                    <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border flex items-start justify-between gap-2">
                      <div class="min-w-0 space-y-0.5">
                        <div class="text-xs sm:text-sm font-extrabold text-theme-primary">${escapeHtml(phrase)}</div>
                        ${vi ? `<div class="text-xs text-emerald-600 font-semibold">${escapeHtml(vi)}</div>` : ''}
                        ${ex ? `<div class="text-[11px] italic text-theme-muted">"${escapeHtml(ex)}"</div>` : ''}
                      </div>
                      <div class="flex items-center gap-1 shrink-0">
                        ${phrase ? `<button type="button" class="k12-ex-speak px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold text-indigo-600" data-text="${escapeHtml(phrase)}">🔊</button>` : ''}
                        ${phrase ? `<button type="button" class="k12-srs-quick px-2 py-1 rounded-lg bg-carbon text-white text-[11px] font-bold" data-word="${escapeHtml(phrase)}">+ SRS</button>` : ''}
                      </div>
                    </div>
                  `;
                }).join('')}
              </div>
            </div>
          ` : ''}

          ${Array.isArray(wf) && wf.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="text-xs font-bold uppercase text-cyan-600">🧬 Gia đình từ (Word Family)</div>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                ${wf.map((item) => {
                  if (typeof item === 'string') return `<div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs font-semibold">${escapeHtml(item)}</div>`;
                  const base = item.base || item.root || item.word || '';
                  const forms = item.forms || ['noun', 'verb', 'adj', 'adv'].filter((k) => item[k]).map((k) => `${k}: ${item[k]}`);
                  return `
                    <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border space-y-1">
                      <div class="text-xs sm:text-sm font-extrabold text-indigo-600">${escapeHtml(base)}</div>
                      <div class="text-xs text-theme-primary space-y-0.5">${(Array.isArray(forms) ? forms : [String(forms)]).map((f) => `<div>• ${escapeHtml(typeof f === 'string' ? f : JSON.stringify(f))}</div>`).join('')}</div>
                      ${item.meaning_vi ? `<div class="text-[11px] text-theme-muted">${escapeHtml(item.meaning_vi)}</div>` : ''}
                    </div>
                  `;
                }).join('')}
              </div>
            </div>
          ` : ''}

          ${Array.isArray(cdial) && cdial.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-emerald-600">🗣️ Hội thoại Giao tiếp Thực tế</span>
                ${cdialSpeech ? `<button type="button" class="k12-ex-speak px-3 py-1 rounded-full bg-carbon text-white text-xs font-bold" data-text="${escapeHtml(cdialSpeech)}">🔊 Nghe toàn đoạn</button>` : ''}
              </div>
              <div class="space-y-2">
                ${cdial.map((d) => {
                  const lineTxt = d.text || d.en || '';
                  return `
                    <div class="p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border flex items-start justify-between gap-2">
                      <div class="min-w-0 space-y-0.5">
                        <div class="text-xs sm:text-sm text-theme-primary">
                          <span class="inline-block px-2 py-0.5 mr-1 rounded-full bg-indigo-500/12 text-indigo-700 text-[11px] font-bold">${escapeHtml(d.speaker || 'Speaker')}</span>
                          <span>${escapeHtml(lineTxt)}</span>
                        </div>
                        ${d.vi || d.translation_vi ? `<div class="text-[11px] text-theme-muted pl-1">${escapeHtml(d.vi || d.translation_vi)}</div>` : ''}
                      </div>
                      ${lineTxt ? `<button type="button" class="k12-ex-speak px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold text-indigo-600 shrink-0" data-text="${escapeHtml(lineTxt)}">🔊</button>` : ''}
                    </div>
                  `;
                }).join('')}
              </div>
            </div>
          ` : ''}

          ${(wg && (wg.prompt || wg.model_paragraph || (wg.outline || []).length)) ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-violet-600">✍️ Hướng dẫn Viết đoạn văn / Essay</span>
                ${wg.model_paragraph ? `<button type="button" class="k12-ex-speak px-3 py-1 rounded-full bg-violet-600 text-white text-xs font-bold" data-text="${escapeHtml(wg.model_paragraph)}">🔊 Nghe bài mẫu</button>` : ''}
              </div>
              ${wg.prompt ? `<div class="text-xs sm:text-sm font-bold text-theme-primary">Đề bài: ${escapeHtml(wg.prompt)}</div>` : ''}
              ${Array.isArray(wg.outline) && wg.outline.length ? `
                <ul class="list-disc pl-5 text-xs text-theme-secondary space-y-1">
                  ${wg.outline.map((pt) => `<li>${escapeHtml(pt)}</li>`).join('')}
                </ul>
              ` : ''}
              ${Array.isArray(wg.band_phrases) && wg.band_phrases.length ? `
                <div class="flex flex-wrap gap-1.5">
                  ${wg.band_phrases.map((bp) => `<span class="px-2.5 py-1 rounded-full bg-violet-500/12 text-violet-700 text-[11px] font-semibold">${escapeHtml(bp)}</span>`).join('')}
                </div>
              ` : ''}
              ${wg.model_paragraph ? `<div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs sm:text-sm leading-relaxed text-theme-primary whitespace-pre-line">${escapeHtml(wg.model_paragraph)}</div>` : ''}
            </div>
          ` : ''}

          ${tips ? `
            <div class="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/25 text-xs sm:text-sm text-amber-800 space-y-1">
              <div class="font-extrabold">🎯 Bí kíp &amp; Bẫy đề thi thường gặp:</div>
              ${Array.isArray(tips) ? `<ul class="list-disc pl-5 space-y-0.5">${tips.map((t) => `<li>${escapeHtml(t)}</li>`).join('')}</ul>` : `<div>${escapeHtml(tips)}</div>`}
            </div>
          ` : ''}
        </div>
      `;
    };

    const drawDetail = () => {
      let tabDefs;
      if (isPre) {
        tabDefs = [
          { id: 'cards', label: `🖼️ Thẻ Hình (${vocab.length})` },
          { id: 'story', label: '📖 Truyện & Bài hát' },
          { id: 'picsound', label: `🔊 Nghe-Chọn (${quizzes.length})` },
          { id: 'memory', label: '🃏 Lật Thẻ' },
          { id: 'dragmatch', label: '🧩 Kéo Thả' },
        ];
      } else if (isSec) {
        const baseSec = secTabs.length ? secTabs.slice() : [
          { id: 'getting_started', label: '1. Getting Started' },
          { id: 'closer_look_1', label: '2. Closer Look 1' },
          { id: 'closer_look_2', label: '3. Closer Look 2' },
          { id: 'communication', label: '4. Communication' },
          { id: 'skills_1', label: '5. Skills 1' },
          { id: 'skills_2', label: '6. Skills 2' },
          { id: 'looking_back', label: '7. Looking Back & Test' },
        ];
        if (!baseSec.some((t) => t.id === 'dossier')) {
          baseSec.splice(1, 0, { id: 'dossier', label: '📖 Tài liệu Chủ đề' });
        }
        tabDefs = baseSec;
      } else {
        tabDefs = [
          { id: 'vocab', label: `A. Từ vựng (${vocab.length})` },
          { id: 'dossier', label: '📖 Tài liệu Chủ đề' },
          { id: 'grammar', label: 'B. Ngữ pháp' },
          { id: 'reading_listening', label: 'C. Nghe & Đọc' },
          { id: 'quiz', label: `D. Bài tập (${quizzes.length})` },
        ];
      }

      host.innerHTML = `
        <div class="luxury-card p-5 sm:p-7 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5 flex-wrap min-w-0">
              <button id="k12-back-units" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">← Quay lại danh sách</button>
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-500/12 text-indigo-700">${escapeHtml(les.grade_label)}</span>
              <h2 class="text-lg sm:text-xl font-bold text-theme-primary break-words">${escapeHtml(les.title_vi || les.title)}</h2>
            </div>
            <div class="liquid-pill-group flex-wrap text-xs max-w-full">
              ${tabDefs.map((tb) => `
                <button data-ktab="${escapeHtml(tb.id)}" class="k12-tab-btn liquid-pill-btn px-3 py-1.5 rounded-full font-bold ${activeTab === tb.id ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">${escapeHtml(tb.label)}</button>
              `).join('')}
            </div>
          </div>

          <div id="k12-detail-stage" class="space-y-4"></div>
          <nav class="k12-step-nav" aria-label="Chuyển nội dung bài học"><button type="button" class="pill-tab" id="k12-step-prev" ${activeTab===tabDefs[0].id?'disabled':''}>← Nội dung trước</button><span>${Math.max(1,tabDefs.findIndex(t=>t.id===activeTab)+1)}/${tabDefs.length}</span><button type="button" class="pill-tab" id="k12-step-next" ${activeTab===tabDefs.at(-1).id?'disabled':''}>Nội dung tiếp theo →</button></nav>
        </div>
      `;

      const switchTab=target=>{if(!target)return;window.OmniTTS?.stop();activeTab=target.id;drawDetail();host.querySelector('.k12-tab-btn.is-active')?.focus();};
      document.getElementById('k12-step-prev').onclick=()=>switchTab(tabDefs[tabDefs.findIndex(t=>t.id===activeTab)-1]);
      document.getElementById('k12-step-next').onclick=()=>switchTab(tabDefs[tabDefs.findIndex(t=>t.id===activeTab)+1]);
      window.OmniUI.mountLiquidPills?.(host);
      document.getElementById('k12-back-units')?.addEventListener('click', () => {
        window.OmniTTS?.stop();
        activeK12Lesson = null;
        renderK12View();
      });
      host.querySelectorAll('.k12-tab-btn').forEach((b) => {
        b.addEventListener('click', () => {
          switchTab(tabDefs.find(t=>t.id===b.dataset.ktab));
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
        stage.querySelectorAll('.k12-srs-quick').forEach((btn) => {
          btn.addEventListener('click', async () => {
            btn.disabled = true;
            try {
              await window.OmniAPI.post('/api/srs/add', { word: btn.dataset.word, deck_id: 1 });
              btn.textContent = '✓ Đã lưu';
              btn.classList.remove('bg-carbon');
              btn.classList.add('bg-emerald-600');
              window.OmniSFX?.play?.('success');
              toast(`Đã lưu "${btn.dataset.word}" vào SRS!`, 'success');
            } catch (err) {
              btn.disabled = false;
              toast(err.message || 'Không lưu được SRS.', 'error');
            }
          });
        });
      };

      if (activeTab === 'cards' || activeTab === 'vocab' || activeTab === 'closer_look_1') {
        const pronunTip = secTabs.find((x) => x.id === 'closer_look_1')?.pronunciation_tip;
        const phonicsObj = les.sections?.phonics;
        const phonicsBanner = (phonicsObj && (phonicsObj.letter || phonicsObj.sound)) ? `
          <div class="p-4 rounded-2xl bg-gradient-to-r from-indigo-500/12 via-sky-500/10 to-emerald-500/10 border border-indigo-500/25 flex flex-wrap items-center justify-between gap-3">
            <div class="space-y-1">
              <div class="text-[11px] font-mono font-bold uppercase text-indigo-600">🔤 PHONICS FOCUS · ${escapeHtml(phonicsObj.letter || '')} (${escapeHtml(phonicsObj.sound || '')})</div>
              <div class="text-sm font-bold text-theme-primary">${escapeHtml(phonicsObj.chant || '')}</div>
            </div>
            <div class="flex items-center gap-2">
              <button type="button" class="k12-ex-speak px-3.5 py-1.5 rounded-full bg-indigo-600 text-white text-xs font-bold" data-text="${escapeHtml(phonicsObj.chant || '')}">🔊 Nghe UK/US Chant</button>
            </div>
          </div>
        ` : '';
        stage.innerHTML = phonicsBanner + (pronunTip ? `<div class="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25 text-xs font-semibold text-indigo-800">🎙️ Trọng âm & Phát âm: ${escapeHtml(pronunTip)}</div>` : '') + renderVocabGrid(vocab);
        bindAudioBtns();
      } else if (activeTab === 'story') {
        stage.innerHTML = renderPreschoolStoryTab();
        bindAudioBtns();
      } else if (activeTab === 'dossier') {
        stage.innerHTML = renderTopicDossierTab();
        bindAudioBtns();
      } else if (activeTab === 'grammar' || activeTab === 'closer_look_2') {
        stage.innerHTML = renderGrammarCards();
        bindAudioBtns();
      } else if (activeTab === 'getting_started' || activeTab === 'reading_listening' || activeTab === 'skills_1' || activeTab === 'skills_2' || activeTab === 'communication') {
        const dial = listeningObj.dialogue || [];
        const secData = secTabs.find((x) => x.id === activeTab) || {};
        const compQa = Array.isArray(readingObj.comprehension_qa) ? readingObj.comprehension_qa : [];
        stage.innerHTML = `
          ${secData.intro ? `<div class="p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25 text-xs font-semibold text-indigo-800">${escapeHtml(secData.intro)}</div>` : ''}
          ${secData.culture_note ? `<div class="p-4 rounded-2xl surface-subtle hairline-border text-sm text-theme-primary">🌏 <strong>Văn hóa giao tiếp:</strong> ${escapeHtml(secData.culture_note)}</div>` : ''}
          ${dial.length ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-2.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-cyan-600">🎧 Hội thoại luyện tập · giọng tổng hợp</span>
                <button id="k12-play-dialogue" class="px-3.5 py-1 rounded-full bg-carbon text-white text-xs font-semibold">🔊 Nghe toàn đoạn</button>
              </div>
              ${dial.map((d) => `<div class="text-xs sm:text-sm text-theme-primary"><strong class="text-indigo-600">${escapeHtml(d.speaker)}:</strong> ${escapeHtml(d.text)}</div>`).join('')}
            </div>
          ` : ''}
          ${readingObj.text ? `
            <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-3">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <span class="text-xs font-bold uppercase text-emerald-600">📖 ${escapeHtml(readingObj.title || 'Reading Comprehension')}</span>
                <div class="flex items-center gap-2">
                  ${readingObj.vi_summary ? `<button type="button" id="k12-toggle-vi-sum" class="px-3 py-1 rounded-full surface-subtle hairline-border text-xs font-bold text-emerald-700">🇻🇳 Tóm tắt Tiếng Việt</button>` : ''}
                  <button id="k12-read-aloud" class="px-3 py-1 rounded-full bg-carbon text-white text-xs font-semibold">🔊 Nghe đọc · giọng tổng hợp</button>
                </div>
              </div>
              <p class="text-sm leading-relaxed text-theme-primary whitespace-pre-line">${escapeHtml(readingObj.text)}</p>
              ${readingObj.vi_summary ? `<div id="k12-vi-sum-box" class="hidden p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs sm:text-sm text-emerald-800 leading-relaxed">🇻🇳 <strong>Tóm tắt nội dung:</strong> ${escapeHtml(readingObj.vi_summary)}</div>` : ''}
              ${compQa.length ? `
                <div class="pt-3 border-t border-[var(--border-glass)] space-y-2.5">
                  <div class="text-xs font-bold uppercase text-indigo-600">✅ Kiểm tra Đọc hiểu (${compQa.length} câu)</div>
                  ${compQa.map((qa, qai) => {
                    const qPrompt = qa.q || qa.question || qa.prompt || '';
                    const qOpts = qa.options || [];
                    const qExp = qa.answer !== undefined ? String(qa.answer) : (qOpts[qa.ans] ?? '');
                    return `
                      <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border space-y-2" data-rqa="${qai}" data-exp="${escapeHtml(qExp)}" data-explain="${escapeHtml(qa.explanation_vi || qa.explain_vi || '')}">
                        <div class="text-xs sm:text-sm font-bold text-theme-primary">${qai + 1}. ${escapeHtml(qPrompt)}</div>
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                          ${qOpts.map((op) => `<button type="button" class="k12-rqa-opt p-2 rounded-lg surface-subtle hairline-border hover:border-indigo-500 text-left text-xs font-semibold text-theme-primary" data-val="${escapeHtml(op)}">${escapeHtml(op)}</button>`).join('')}
                        </div>
                        <div class="k12-rqa-fb hidden text-xs p-2 rounded-lg"></div>
                      </div>
                    `;
                  }).join('')}
                </div>
              ` : ''}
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
        document.getElementById('k12-toggle-vi-sum')?.addEventListener('click', () => {
          document.getElementById('k12-vi-sum-box')?.classList.toggle('hidden');
        });
        stage.querySelectorAll('.k12-rqa-opt').forEach((btn) => {
          btn.addEventListener('click', () => {
            const box = btn.closest('[data-rqa]');
            if (!box || box.dataset.done === '1') return;
            box.dataset.done = '1';
            const exp = box.dataset.exp;
            const ok = btn.dataset.val === exp;
            box.querySelectorAll('.k12-rqa-opt').forEach((o) => {
              if (o.dataset.val === exp) o.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
              else if (o === btn && !ok) o.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
            });
            const fb = box.querySelector('.k12-rqa-fb');
            if (fb) {
              fb.classList.remove('hidden');
              fb.classList.add(ok ? 'bg-emerald-500/15' : 'bg-rose-500/15', ok ? 'text-emerald-700' : 'text-rose-700');
              fb.textContent = `${ok ? '✓ Chính xác!' : `✗ Đáp án đúng: ${exp}.`} ${box.dataset.explain || ''}`;
            }
            window.OmniSFX?.play?.(ok ? 'success' : 'error');
          });
        });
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

  async function loadK12SemestersBox(host, semBox) {
    const sems = [
      { id: '', label: 'Tất cả học kỳ' },
      { id: 'GK1', label: 'Giữa HK1 (GK1)' },
      { id: 'HK1', label: 'Cuối HK1 (HK1)' },
      { id: 'GK2', label: 'Giữa HK2 (GK2)' },
      { id: 'HK2', label: 'Cuối HK2 (HK2)' },
    ];
    semBox.innerHTML = `
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-indigo-500/12 text-indigo-700 border border-indigo-500/25 mb-1">
            📋 Lớp ${k12Grade} • Đề cương &amp; Kiểm tra Học kỳ
          </div>
          <h2 class="text-lg font-bold text-theme-primary">Đề cương Ôn tập &amp; Kiểm tra Học kỳ (GK1 • HK1 • GK2 • HK2)</h2>
          <p class="text-xs text-theme-muted mt-0.5">Bảng tổng hợp Ngữ pháp trọng tâm, Word Forms chuẩn SGK và bộ đề 50 câu có chấm điểm + giải thích tiếng Việt.</p>
        </div>
        <div class="liquid-pill-group flex-wrap gap-0.5 text-xs" id="k12-sem-pills">
          ${sems.map((s) => `
            <button type="button" class="k12-sem-pill liquid-pill-btn px-3 py-1 rounded-full font-semibold ${k12SemesterFilter === s.id ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}" data-sem="${s.id}">${s.label}</button>
          `).join('')}
        </div>
      </div>
      <div id="k12-sem-grid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="omni-skeleton h-32"></div>
        <div class="omni-skeleton h-32"></div>
      </div>
    `;
    window.OmniUI.mountLiquidPills?.(semBox);
    setTimeout(() => window.OmniUI.mountLiquidPills?.(semBox), 70);

    const drawSemGrid = async () => {
      const grid = document.getElementById('k12-sem-grid');
      if (!grid) return;
      grid.innerHTML = `<div class="col-span-full py-4 text-xs text-theme-muted">Đang tải đề cương Lớp ${k12Grade}...</div>`;
      try {
        const params = new URLSearchParams({ grade: String(k12Grade) });
        if (k12SemesterFilter) params.set('semester', k12SemesterFilter);
        const res = await window.OmniAPI.get(`/api/k12/semesters?${params.toString()}`);
        k12SemestersCache = res.semesters || res.items || (Array.isArray(res) ? res : []);
      } catch (err) {
        k12SemestersCache = [];
        grid.innerHTML = `<div class="col-span-full text-xs text-rose-500">Chưa tải được đề cương học kỳ: ${escapeHtml(err.message)}</div>`;
        return;
      }

      grid.innerHTML = k12SemestersCache.map((sem, idx) => {
        const semCode = sem.semester_code || sem.semester || 'HK1';
        const semTitle = sem.title_vi || sem.title || `Đề cương ${semCode} Lớp ${k12Grade}`;
        return `
        <button type="button" class="k12-sem-card p-4 rounded-2xl surface-subtle hairline-border hover:border-indigo-500 text-left flex flex-col justify-between gap-2.5 transition" data-idx="${idx}">
          <div class="space-y-1.5">
            <div class="flex items-center justify-between gap-2">
              <span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-indigo-600 text-white">${escapeHtml(semCode)}</span>
              <span class="text-[11px] font-mono text-theme-muted">${Number(sem.question_count || sem.questions?.length || 50)} câu</span>
            </div>
            <div class="text-sm font-bold text-theme-primary leading-snug">${escapeHtml(semTitle)}</div>
            ${sem.summary_vi ? `<div class="text-[11px] text-theme-muted line-clamp-2">${escapeHtml(sem.summary_vi)}</div>` : ''}
          </div>
          <div class="text-xs font-semibold text-indigo-600 pt-2 border-t border-[var(--border-glass)]">Ôn tập &amp; Thi 50 câu →</div>
        </button>
      `;
      }).join('') || `<div class="col-span-full text-xs text-theme-muted">Chưa có đề cương cho học kỳ này.</div>`;

      grid.querySelectorAll('.k12-sem-card').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const item = k12SemestersCache[Number(btn.dataset.idx)];
          if (!item) return;
          host.innerHTML = `<div class="luxury-card p-8 text-center text-sm text-theme-muted">Đang tải đề cương &amp; bộ 50 câu ${escapeHtml(item.title || item.semester)}...</div>`;
          try {
            const det = await window.OmniAPI.get(`/api/k12/semesters/${encodeURIComponent(item.slug)}`);
            activeK12Semester = det.semester || det || item;
          } catch (_) {
            activeK12Semester = item;
          }
          renderK12SemesterDetail(host, activeK12Semester);
        });
      });
    };

    semBox.querySelectorAll('.k12-sem-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play?.('click');
        k12SemesterFilter = btn.dataset.sem || '';
        semBox.querySelectorAll('.k12-sem-pill').forEach((b) => {
          const act = b === btn;
          b.classList.toggle('is-active', act);
          b.classList.toggle('text-theme-muted', !act);
        });
        window.OmniUI.mountLiquidPills?.(semBox);
        drawSemGrid();
      });
    });

    await drawSemGrid();
  }

  function renderK12SemesterDetail(host, sem) {
    const grammarRows = Array.isArray(sem.grammar_table) ? sem.grammar_table : [];
    const wordForms = Array.isArray(sem.word_forms) ? sem.word_forms : [];
    const questions = Array.isArray(sem.questions) ? sem.questions : [];
    let activeSemTab = 'grammar';
    const userAnswers = {};
    let submitted = false;

    const drawSemView = () => {
      const answeredCount = Object.keys(userAnswers).length;
      let correctCount = 0;
      if (submitted) {
        questions.forEach((q, qi) => {
          const opts = q.options || [];
          const expected = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
          if (String(userAnswers[qi] ?? '').trim().toLowerCase() === expected.trim().toLowerCase()) {
            correctCount++;
          }
        });
      }
      const pct = questions.length ? Math.round((correctCount / questions.length) * 100) : 0;
      const band10 = questions.length ? ((correctCount / questions.length) * 10).toFixed(1) : '0.0';

      host.innerHTML = `
        <div class="luxury-card p-5 sm:p-7 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5 flex-wrap">
              <button id="k12-sem-back" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">← Quay lại Lớp ${k12Grade}</button>
              <span class="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-indigo-600 text-white">${escapeHtml(sem.semester_code || sem.semester || 'HK1')}</span>
              <h2 class="text-lg sm:text-xl font-bold text-theme-primary">${escapeHtml(sem.title_vi || sem.title || 'Đề cương Ôn tập Học kỳ')}</h2>
            </div>

            <div class="liquid-pill-group flex-wrap text-xs" id="k12-semdet-pills">
              <button type="button" data-stab="grammar" class="k12-semdet-tab liquid-pill-btn px-3 py-1.5 rounded-full font-bold ${activeSemTab === 'grammar' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">1. Bảng Ngữ pháp (${grammarRows.length})</button>
              <button type="button" data-stab="word_forms" class="k12-semdet-tab liquid-pill-btn px-3 py-1.5 rounded-full font-bold ${activeSemTab === 'word_forms' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">2. Word Forms (${wordForms.length})</button>
              <button type="button" data-stab="test" class="k12-semdet-tab liquid-pill-btn px-3 py-1.5 rounded-full font-bold ${activeSemTab === 'test' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">3. Kiểm tra ${questions.length} câu</button>
            </div>
          </div>

          <div id="k12-semdet-body" class="space-y-4"></div>
        </div>
      `;

      window.OmniUI.mountLiquidPills?.(host);
      setTimeout(() => window.OmniUI.mountLiquidPills?.(host), 60);

      document.getElementById('k12-sem-back')?.addEventListener('click', () => {
        activeK12Semester = null;
        renderK12View();
      });

      host.querySelectorAll('.k12-semdet-tab').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play?.('click');
          activeSemTab = btn.dataset.stab;
          drawSemView();
        });
      });

      const body = document.getElementById('k12-semdet-body');
      if (!body) return;

      if (activeSemTab === 'grammar') {
        body.innerHTML = grammarRows.length ? `
          <div class="overflow-x-auto rounded-2xl border border-[var(--border-glass)]">
            <table class="w-full text-left text-xs sm:text-sm">
              <thead class="bg-[var(--bg-subtle)] text-theme-muted font-mono text-[11px] uppercase">
                <tr>
                  <th class="p-3">Chuyên đề / Cấu trúc</th>
                  <th class="p-3">Công thức</th>
                  <th class="p-3">Cách dùng &amp; Bẫy</th>
                  <th class="p-3">Ví dụ</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--border-glass)]">
                ${grammarRows.map((row) => {
                  const title = row.topic || row.structure || row.title || row.name || '';
                  const formula = row.formula || row.pattern || '';
                  const usage = row.usage_vi || row.explanation_vi || row.rules_vi || row.usage || '';
                  const trap = row.trap_vi || row.traps_vi || row.note_vi || '';
                  const sig = row.signal_words || '';
                  const ex = Array.isArray(row.examples) ? row.examples.join(' • ') : (row.example_en || row.example || row.examples || '');
                  return `
                    <tr class="hover:bg-[var(--bg-hover)]/40">
                      <td class="p-3 font-bold text-theme-primary align-top">${escapeHtml(title)}</td>
                      <td class="p-3 font-mono text-xs text-indigo-600 align-top">
                        <div>${escapeHtml(formula)}</div>
                        ${sig ? `<div class="text-[11px] text-theme-muted mt-1">Dấu hiệu: ${escapeHtml(sig)}</div>` : ''}
                      </td>
                      <td class="p-3 text-theme-secondary align-top space-y-1">
                        <div>${escapeHtml(usage)}</div>
                        ${trap ? `<div class="text-[11px] text-amber-700 bg-amber-500/10 px-2 py-1 rounded-lg">⚠️ ${escapeHtml(trap)}</div>` : ''}
                      </td>
                      <td class="p-3 italic text-theme-muted align-top">${escapeHtml(ex)}</td>
                    </tr>
                  `;
                }).join('')}
              </tbody>
            </table>
          </div>
        ` : `<div class="p-6 text-center text-sm text-theme-muted">Chưa có dữ liệu bảng ngữ pháp cho học kỳ này.</div>`;
      } else if (activeSemTab === 'word_forms') {
        body.innerHTML = wordForms.length ? `
          <div class="overflow-x-auto rounded-2xl border border-[var(--border-glass)]">
            <table class="w-full text-left text-xs sm:text-sm">
              <thead class="bg-[var(--bg-subtle)] text-theme-muted font-mono text-[11px] uppercase">
                <tr>
                  <th class="p-3">Từ gốc / Nghĩa</th>
                  <th class="p-3">Noun (n)</th>
                  <th class="p-3">Verb (v)</th>
                  <th class="p-3">Adj (adj)</th>
                  <th class="p-3">Adv (adv)</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--border-glass)]">
                ${wordForms.map((wf) => `
                  <tr class="hover:bg-[var(--bg-hover)]/40">
                    <td class="p-3 align-top">
                      <button type="button" class="k12-wf-speak font-bold text-theme-primary hover:text-indigo-600" data-word="${escapeHtml(wf.base || wf.word || wf.noun || wf.verb || '')}">🔊 ${escapeHtml(wf.base || wf.word || '')}</button>
                      ${wf.ipa ? `<div class="text-[11px] font-mono text-indigo-500">${escapeHtml(wf.ipa)}</div>` : ''}
                      <div class="text-[11px] text-emerald-600 font-semibold">${escapeHtml(wf.meaning_vi || wf.vi || '')}</div>
                    </td>
                    <td class="p-3 font-mono text-xs text-theme-secondary align-top">${escapeHtml(wf.noun || wf.n || '—')}</td>
                    <td class="p-3 font-mono text-xs text-theme-secondary align-top">${escapeHtml(wf.verb || wf.v || '—')}</td>
                    <td class="p-3 font-mono text-xs text-theme-secondary align-top">${escapeHtml(wf.adj || wf.adjective || '—')}</td>
                    <td class="p-3 font-mono text-xs text-theme-secondary align-top">${escapeHtml(wf.adv || wf.adverb || '—')}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        ` : `<div class="p-6 text-center text-sm text-theme-muted">Chưa có bảng Word Forms cho học kỳ này.</div>`;

        body.querySelectorAll('.k12-wf-speak').forEach((btn) => {
          btn.addEventListener('click', () => window.OmniTTS?.playWordAccent?.(btn.dataset.word, 'US', false));
        });
      } else {
        body.innerHTML = `
          <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] flex flex-wrap items-center justify-between gap-3">
            <div class="text-xs sm:text-sm font-semibold text-theme-primary">
              Tiến độ: <span class="font-mono text-indigo-600">${answeredCount}/${questions.length} câu</span>
              ${submitted ? ` • Kết quả: <span class="font-mono text-emerald-600 font-extrabold">${correctCount}/${questions.length} (${band10} điểm · ${pct}%)</span>` : ''}
            </div>
            <div class="flex items-center gap-2">
              ${submitted ? `<button type="button" id="k12-sem-retry" class="px-4 py-2 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary">Làm lại 50 câu</button>` : ''}
              <button type="button" id="k12-sem-submit" class="px-5 py-2 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90">${submitted ? 'Đã chấm điểm' : 'Nộp bài & Chấm điểm →'}</button>
            </div>
          </div>

          <div class="space-y-3">
            ${questions.map((q, qi) => {
              const opts = q.options || [];
              const expected = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
              const picked = userAnswers[qi];
              const isRight = submitted && String(picked ?? '').trim().toLowerCase() === expected.trim().toLowerCase();
              return `
                <div class="p-4 rounded-2xl surface-subtle border ${submitted ? (isRight ? 'border-emerald-500/45 bg-emerald-500/5' : 'border-rose-500/45 bg-rose-500/5') : 'border-[var(--border-glass)]'} space-y-3">
                  <div class="flex items-start justify-between gap-2">
                    <div class="text-sm font-bold text-theme-primary">Câu ${qi + 1}. ${escapeHtml(q.prompt || q.q || q.question || '')}</div>
                    ${q.tag || q.skill ? `<span class="px-2 py-0.5 rounded-full surface-subtle font-mono text-[10px] text-theme-muted shrink-0">${escapeHtml(q.tag || q.skill)}</span>` : ''}
                  </div>
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt, oi) => {
                      const optStr = String(opt);
                      const isPicked = picked === optStr;
                      const isCorrectOpt = optStr.trim().toLowerCase() === expected.trim().toLowerCase();
                      let cls = 'bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-theme-primary';
                      if (submitted) {
                        if (isCorrectOpt) cls = 'bg-emerald-500/15 border border-emerald-500 text-emerald-700 font-bold';
                        else if (isPicked) cls = 'bg-rose-500/15 border border-rose-500 text-rose-700';
                      } else if (isPicked) {
                        cls = 'bg-indigo-600 text-white border border-indigo-600 font-bold';
                      }
                      return `
                        <button type="button" class="k12-sem-opt px-3.5 py-2.5 rounded-xl text-left text-xs sm:text-sm transition ${cls}" data-qi="${qi}" data-val="${escapeHtml(optStr)}" ${submitted ? 'disabled' : ''}>
                          <span class="font-mono font-bold mr-1.5">${String.fromCharCode(65 + oi)}.</span>${escapeHtml(optStr)}
                        </button>
                      `;
                    }).join('')}
                  </div>
                  ${submitted ? `
                    <div class="text-xs p-2.5 rounded-xl ${isRight ? 'bg-emerald-500/12 text-emerald-800' : 'bg-rose-500/12 text-rose-800'}">
                      <strong>${isRight ? '✓ Chính xác!' : `✗ Đáp án đúng: ${escapeHtml(expected)}.`}</strong> ${escapeHtml(q.explanation_vi || q.explain_vi || '')}
                    </div>
                  ` : ''}
                </div>
              `;
            }).join('') || `<div class="p-6 text-center text-sm text-theme-muted">Chưa có câu hỏi kiểm tra.</div>`}
          </div>
        `;

        body.querySelectorAll('.k12-sem-opt').forEach((btn) => {
          btn.addEventListener('click', () => {
            if (submitted) return;
            window.OmniSFX?.play?.('click');
            userAnswers[Number(btn.dataset.qi)] = btn.dataset.val;
            drawSemView();
          });
        });

        document.getElementById('k12-sem-submit')?.addEventListener('click', () => {
          if (submitted) return;
          submitted = true;
          drawSemView();
          let ok = 0;
          questions.forEach((q, qi) => {
            const opts = q.options || [];
            const expected = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
            if (String(userAnswers[qi] ?? '').trim().toLowerCase() === expected.trim().toLowerCase()) ok++;
          });
          const p = questions.length ? Math.round((ok / questions.length) * 100) : 0;
          window.OmniSFX?.play?.(p >= 70 ? 'success' : 'thud');
          if (p >= 85) confetti();
          toast(`Hoàn thành đề ${sem.semester_code || sem.semester || 'HK'}: ${ok}/${questions.length} câu (${p}%)!`, p >= 70 ? 'success' : 'warning');
          window.OmniAPI?.post?.('/api/study/log', { skill: 'k12_semester', minutes_spent: 10, xp_earned: ok * 2 }).catch(() => {});
        });

        document.getElementById('k12-sem-retry')?.addEventListener('click', () => {
          submitted = false;
          Object.keys(userAnswers).forEach((k) => delete userAnswers[k]);
          drawSemView();
        });
      }

      renderLucide();
    };

    drawSemView();
  }

  /* ========================================================================
     2. TÀI LIỆU & ĐỀ CƯƠNG (+ NGỮ PHÁP A1-C2 & 120 BÀI 4 KỸ NĂNG)
     ======================================================================== */
  function renderStudyGuideDrillView(pane, guide) {
    const questions = Array.isArray(guide.drill_questions) ? guide.drill_questions : [];
    const sections = Array.isArray(guide.sections) ? guide.sections : [];
    const userAns = {};
    let submitted = false;

    const drawDrill = () => {
      const answered = Object.keys(userAns).length;
      let correct = 0;
      if (submitted) {
        questions.forEach((q, qi) => {
          const opts = q.options || [];
          const exp = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
          if (String(userAns[qi] ?? '').trim().toLowerCase() === exp.trim().toLowerCase()) correct++;
        });
      }
      const pct = questions.length ? Math.round((correct / questions.length) * 100) : 0;

      pane.innerHTML = `
        <div class="luxury-card p-5 sm:p-7 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5 flex-wrap">
              <button type="button" id="sg-drill-back" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">← Quay lại Tài liệu</button>
              <span class="badge-cefr ${cefrClass(guide.cefr || 'B1')}">${escapeHtml(guide.cefr || 'B1')}</span>
              <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-500/12 text-indigo-700">${escapeHtml(guide.category || 'Chuyên đề')}</span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-xs font-mono text-theme-muted">Đã chọn: <strong class="text-theme-primary">${answered}/${questions.length}</strong></span>
              ${submitted ? `<span class="px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-700 font-mono text-xs font-bold">${correct}/${questions.length} (${pct}%)</span>` : ''}
            </div>
          </div>

          <div>
            <h2 class="text-xl font-bold text-theme-primary">${escapeHtml(guide.title)}</h2>
            <p class="text-xs sm:text-sm text-theme-secondary mt-1">${escapeHtml(guide.summary_vi || '')}</p>
          </div>

          ${sections.length ? `
            <details class="rounded-2xl surface-subtle border border-[var(--border-glass)] p-3.5">
              <summary class="text-xs font-bold text-indigo-600 cursor-pointer select-none">📖 Xem nhanh Tóm tắt Bí kíp trước khi làm ${questions.length} câu</summary>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
                ${sections.map((sec) => `
                  <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] space-y-1">
                    <div class="text-xs font-bold text-theme-primary">${escapeHtml(sec.heading)}</div>
                    <ul class="space-y-1 text-xs text-theme-secondary list-disc pl-4">
                      ${(sec.bullets || []).map((b) => `<li>${escapeHtml(b)}</li>`).join('')}
                    </ul>
                  </div>
                `).join('')}
              </div>
            </details>
          ` : ''}

          <div class="p-4 rounded-2xl surface-subtle border border-[var(--border-glass)] flex flex-wrap items-center justify-between gap-3">
            <div class="text-xs sm:text-sm font-semibold text-theme-primary">
              Bộ ${questions.length} câu luyện tập chuyên đề • Chấm điểm tự động &amp; Giải thích tiếng Việt
            </div>
            <div class="flex items-center gap-2">
              ${submitted ? `<button type="button" id="sg-drill-retry" class="px-4 py-2 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary">Làm lại</button>` : ''}
              <button type="button" id="sg-drill-submit" class="px-5 py-2 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90">${submitted ? 'Đã chấm điểm' : 'Nộp bài & Chấm điểm →'}</button>
            </div>
          </div>

          <div class="space-y-3">
            ${questions.map((q, qi) => {
              const opts = q.options || [];
              const exp = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
              const picked = userAns[qi];
              const isRight = submitted && String(picked ?? '').trim().toLowerCase() === exp.trim().toLowerCase();
              return `
                <div class="p-4 rounded-2xl surface-subtle border ${submitted ? (isRight ? 'border-emerald-500/45 bg-emerald-500/5' : 'border-rose-500/45 bg-rose-500/5') : 'border-[var(--border-glass)]'} space-y-2.5">
                  <div class="text-sm font-bold text-theme-primary">Câu ${qi + 1}. ${escapeHtml(q.prompt || q.q || q.question || '')}</div>
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt, oi) => {
                      const optStr = String(opt);
                      const isPicked = picked === optStr;
                      const isExp = optStr.trim().toLowerCase() === exp.trim().toLowerCase();
                      let cls = 'bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-theme-primary';
                      if (submitted) {
                        if (isExp) cls = 'bg-emerald-500/15 border border-emerald-500 text-emerald-700 font-bold';
                        else if (isPicked) cls = 'bg-rose-500/15 border border-rose-500 text-rose-700';
                      } else if (isPicked) {
                        cls = 'bg-indigo-600 text-white border border-indigo-600 font-bold';
                      }
                      return `
                        <button type="button" class="sg-drill-opt px-3.5 py-2 rounded-xl text-left text-xs sm:text-sm transition ${cls}" data-qi="${qi}" data-val="${escapeHtml(optStr)}" ${submitted ? 'disabled' : ''}>
                          <span class="font-mono font-bold mr-1.5">${String.fromCharCode(65 + oi)}.</span>${escapeHtml(optStr)}
                        </button>
                      `;
                    }).join('')}
                  </div>
                  ${submitted ? `
                    <div class="text-xs p-2.5 rounded-xl ${isRight ? 'bg-emerald-500/12 text-emerald-800' : 'bg-rose-500/12 text-rose-800'}">
                      <strong>${isRight ? '✓ Chính xác!' : `✗ Đáp án đúng: ${escapeHtml(exp)}.`}</strong> ${escapeHtml(q.explanation_vi || q.explain_vi || '')}
                    </div>
                  ` : ''}
                </div>
              `;
            }).join('') || `<div class="p-6 text-center text-sm text-theme-muted">Chưa có câu hỏi luyện tập cho tài liệu này.</div>`}
          </div>
        </div>
      `;

      document.getElementById('sg-drill-back')?.addEventListener('click', () => {
        activeStudyGuideDrill = null;
        renderStudyGuidesView('guides');
      });
      pane.querySelectorAll('.sg-drill-opt').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (submitted) return;
          window.OmniSFX?.play?.('click');
          userAns[Number(btn.dataset.qi)] = btn.dataset.val;
          drawDrill();
        });
      });
      document.getElementById('sg-drill-submit')?.addEventListener('click', () => {
        if (submitted) return;
        submitted = true;
        drawDrill();
        let ok = 0;
        questions.forEach((q, qi) => {
          const opts = q.options || [];
          const exp = q.answer !== undefined ? String(q.answer) : String(opts[q.ans] ?? '');
          if (String(userAns[qi] ?? '').trim().toLowerCase() === exp.trim().toLowerCase()) ok++;
        });
        const p = questions.length ? Math.round((ok / questions.length) * 100) : 0;
        window.OmniSFX?.play?.(p >= 70 ? 'success' : 'thud');
        if (p >= 85) confetti();
        toast(`Hoàn thành luyện ${guide.title}: ${ok}/${questions.length} câu (${p}%)!`, p >= 70 ? 'success' : 'warning');
        window.OmniAPI?.post?.('/api/study/log', { skill: 'study_guide_drill', minutes_spent: 8, xp_earned: ok * 3 }).catch(() => {});
      });
      document.getElementById('sg-drill-retry')?.addEventListener('click', () => {
        submitted = false;
        Object.keys(userAns).forEach((k) => delete userAns[k]);
        drawDrill();
      });
      renderLucide();
    };

    drawDrill();
  }

  async function fetchAndRenderStudyGuidesGrid() {
    const grid = document.getElementById('sg-cards-grid');
    if (!grid) return;
    grid.innerHTML = `<div class="col-span-full luxury-card p-6 text-center text-xs text-theme-muted">Đang lọc tài liệu...</div>`;

    const qs = new URLSearchParams();
    if (guideCefr) qs.set('cefr', guideCefr);
    if (guideCategory) qs.set('category', guideCategory);
    if (guideQuery) qs.set('q', guideQuery);

    try {
      const res = await window.OmniAPI.get(`/api/study-guides${qs.toString() ? `?${qs.toString()}` : ''}`);
      guidesCache = res.guides || res.items || (Array.isArray(res) ? res : []);
    } catch (err) {
      guidesCache = [];
      toast(err.message, 'error');
    }

    const totalEl = document.querySelector('#sg-glass-filter .glass-cefr-total');
    if (totalEl) totalEl.textContent = `${guidesCache.length} cẩm nang`;

    grid.innerHTML = guidesCache.map((g, idx) => {
      const drillCnt = Number(g.drill_count || g.drill_questions?.length || 30);
      return `
        <article class="luxury-card p-5 space-y-3 flex flex-col justify-between">
          <div class="space-y-3">
            <div class="flex items-center justify-between gap-2 flex-wrap">
              <div class="flex items-center gap-1.5 flex-wrap">
                <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-500/12 text-indigo-700 border border-indigo-500/20">${escapeHtml(g.category)}</span>
                <span class="badge-cefr ${cefrClass(g.cefr || 'B1')}">${escapeHtml(g.cefr || 'B1')}</span>
              </div>
              <span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-emerald-500/12 text-emerald-700 border border-emerald-500/25">${drillCnt} câu luyện tập</span>
            </div>
            <h3 class="text-base font-bold text-theme-primary">${escapeHtml(g.title)}</h3>
            <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(g.summary_vi)}</p>
            <div class="space-y-2.5 pt-2 border-t border-[var(--border-glass)]">
              ${(g.sections || []).slice(0, 2).map((sec) => `
                <div class="p-3 rounded-2xl bg-[var(--bg-subtle)] space-y-1.5">
                  <div class="text-xs font-bold text-theme-primary">${escapeHtml(sec.heading)}</div>
                  <ul class="space-y-1 text-xs text-theme-secondary list-disc pl-4">
                    ${(sec.bullets || []).slice(0, 3).map((b) => `<li>${escapeHtml(b)}</li>`).join('')}
                  </ul>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--border-glass)]">
            <button type="button" class="sg-copy-btn px-3 py-1.5 rounded-full surface-subtle text-[11px] font-semibold text-theme-primary hover:border-carbon" data-idx="${idx}">Sao chép đề cương</button>
            <button type="button" class="sg-drill-btn px-4 py-1.5 rounded-full bg-carbon text-white text-xs font-semibold hover:opacity-90 transition" data-id="${escapeHtml(String(g.id))}" data-idx="${idx}">Luyện ${drillCnt} câu chuyên đề →</button>
          </div>
        </article>
      `;
    }).join('') || `<div class="col-span-full luxury-card p-6 text-sm text-theme-muted">Không tìm thấy tài liệu phù hợp.</div>`;

    grid.querySelectorAll('.sg-copy-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = guidesCache[Number(btn.dataset.idx)];
        if (!item) return;
        const plain = `${item.title}\n${item.summary_vi}\n` + (item.sections || []).map((s) => `\n${s.heading}\n- ${(s.bullets || []).join('\n- ')}`).join('\n');
        navigator.clipboard?.writeText(plain).then(() => toast('Đã sao chép đề cương vào bộ nhớ tạm!', 'success'));
      });
    });

    grid.querySelectorAll('.sg-drill-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const gid = btn.dataset.id;
        const fallbackItem = guidesCache[Number(btn.dataset.idx)];
        const pane = document.getElementById('sg-guides-pane');
        if (!pane) return;
        pane.innerHTML = `<div class="luxury-card p-8 text-center text-sm text-theme-muted">Đang tải bộ ${fallbackItem?.drill_count || 30} câu luyện tập...</div>`;
        try {
          const det = await window.OmniAPI.get(`/api/study-guides/${encodeURIComponent(gid)}`);
          activeStudyGuideDrill = det.guide || det || fallbackItem;
        } catch (err) {
          toast(err.message || 'Không tải được chi tiết tài liệu.', 'error');
          activeStudyGuideDrill = fallbackItem;
        }
        renderStudyGuideDrillView(pane, activeStudyGuideDrill);
      });
    });

    renderLucide();
  }

  async function renderStudyGuidesView(subMode = null) {
    if (subMode && ['guides', 'grammar', 'tracks', 'resources'].includes(subMode)) {
      guideSubMode = subMode;
    }
    if (!guideCefrOverridden) {
      guideCefr = window.OmniState?.globalCefr || '';
    }
    const host = document.getElementById('ws-study-guides');
    if (!host) return;

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-7 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/12 text-indigo-700 border border-indigo-500/25 mb-2">
              <i data-lucide="file-text" class="w-3.5 h-3.5"></i>
              <span>Kho Đề Cương Tổng Hợp • Thư viện Nguồn OER &amp; Đề mẫu • Ngữ pháp A1–C2</span>
            </span>
            <h1 class="text-2xl sm:text-3xl font-bold tracking-tight text-theme-primary">Tài Liệu, Đề Cương &amp; Thư Viện Nguồn</h1>
            <p class="text-sm text-theme-muted mt-1">Bí kíp giải bẫy phòng thi, Khung đề cương 120 bài, Bài thực hành v0.4 có audio &amp; ảnh xác thực bản quyền, cùng Danh mục 65 nguồn mở/chính thức.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'guides' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="guides">Tài liệu &amp; Đề cương</button>
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'resources' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="resources">🌐 Thư viện Nguồn (v0.5)</button>
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'grammar' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="grammar">Ngữ pháp A1–C2 (60)</button>
            <button class="sg-sub-btn px-4 py-2 rounded-full text-xs font-semibold ${guideSubMode === 'tracks' ? 'bg-carbon text-white' : 'bg-[var(--bg-subtle)] hairline-border text-theme-muted'}" data-mode="tracks">Lộ trình 120 Bài</button>
          </div>
        </div>
      </div>

      <div id="sg-guides-pane" class="${guideSubMode === 'guides' ? 'space-y-4' : 'hidden'}"></div>
      <div id="sg-resources-pane" class="${guideSubMode === 'resources' ? 'space-y-5' : 'hidden'}"></div>
      <section id="view-grammar" class="${guideSubMode === 'grammar' ? 'space-y-6' : 'hidden'}"></section>
      <section id="view-tracks" class="${guideSubMode === 'tracks' ? 'space-y-6' : 'hidden'}"></section>
    `;

    host.querySelectorAll('.sg-sub-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeStudyGuideDrill = null;
        renderStudyGuidesView(btn.dataset.mode);
      });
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
    if (guideSubMode === 'resources') {
      await renderResourceLibraryPane(document.getElementById('sg-resources-pane'));
      renderLucide();
      return;
    }

    const pane = document.getElementById('sg-guides-pane');
    if (!pane) return;

    if (activeStudyGuideDrill) {
      renderStudyGuideDrillView(pane, activeStudyGuideDrill);
      return;
    }

    const cats = ['', 'IELTS', 'TOEIC', 'Aptis', 'THPTQG', 'K12', 'IPA & Ngữ pháp'];
    const extraControlsHtml = `
      <select id="sg-cat-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo danh mục tài liệu">
        ${cats.map((c) => `<option value="${escapeHtml(c)}" ${guideCategory === c ? 'selected' : ''}>${c ? escapeHtml(c) : 'Tất cả chuyên mục'}</option>`).join('')}
      </select>
    `;

    pane.innerHTML = `
      ${window.OmniUI.renderGlassCefrFilterBar({
        id: 'sg-glass-filter',
        activeCefr: guideCefr,
        extraControlsHtml,
        searchValue: guideQuery,
        searchPlaceholder: 'Tìm bí kíp (vd: True False, Đảo ngữ, Part 5)...',
        totalLabel: 'Đang tải...',
      })}
      <div id="sg-cards-grid" class="grid grid-cols-1 lg:grid-cols-2 gap-5"></div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(pane, {
      onCefrChange: (lvl) => {
        guideCefr = lvl;
        guideCefrOverridden = true;
        fetchAndRenderStudyGuidesGrid();
      },
      onSearchChange: (q) => {
        guideQuery = q;
        fetchAndRenderStudyGuidesGrid();
      },
    });

    document.getElementById('sg-cat-select')?.addEventListener('change', (e) => {
      guideCategory = e.target.value || '';
      fetchAndRenderStudyGuidesGrid();
    });

    await fetchAndRenderStudyGuidesGrid();
  }

  let resLibState = { grade: '', skill: '', exam: '', kind: '', access_mode: '', q: '', sectionTab: 'catalog' };

  async function renderResourceLibraryPane(pane) {
    if (!pane) return;
    const grades = [
      ['', 'Tất cả khối/tuổi'],
      ['PK3', 'Mầm non 3 tuổi (PK3)'],
      ['PK4', 'Mầm non 4 tuổi (PK4)'],
      ['PK5', 'Mầm non 5 tuổi (PK5)'],
      ...Array.from({ length: 12 }, (_, i) => [`G${String(i + 1).padStart(2, '0')}`, `Lớp ${i + 1}`]),
    ];
    const skills = ['', 'listening', 'speaking', 'reading', 'writing', 'vocabulary', 'grammar', 'phonics'];
    const exams = ['', 'ielts', 'toeic', 'aptis', 'cambridge', 'vn-thpt'];
    const kinds = ['', 'collection', 'reader', 'lesson', 'course', 'activities', 'exam', 'format', 'rubric', 'curriculum', 'curriculum_reference', 'directory', 'teacher', 'media_reference'];
    const rightsModes = [
      ['', 'Tất cả trạng thái bản quyền'],
      ['link_only', 'link_only (Chỉ dẫn liên kết gốc)'],
      ['reference_only', 'reference_only (Tham khảo chuẩn)'],
      ['candidate_open_item_review', 'candidate_open_item_review (Ứng viên OER cần duyệt)'],
    ];

    pane.innerHTML = `
      <div class="glass-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="font-bold text-theme-primary">🛡️ Chính sách Fail-Closed &amp; Độc lập Khung CEFR (Lớp học tách biệt hoàn toàn với trình độ CEFR)</div>
          <div id="rl-live-counts" class="font-mono text-theme-muted">Đang tải số liệu thực từ SQL...</div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5">
          <select id="rl-grade" class="studio-input px-3 py-2 text-xs" aria-label="Lọc theo tuổi mầm non hoặc lớp 1-12">
            ${grades.map(([v, lbl]) => `<option value="${v}" ${resLibState.grade === v ? 'selected' : ''}>${lbl}</option>`).join('')}
          </select>
          <select id="rl-skill" class="studio-input px-3 py-2 text-xs" aria-label="Lọc theo kỹ năng">
            <option value="">Tất cả kỹ năng</option>
            ${skills.filter(Boolean).map((s) => `<option value="${s}" ${resLibState.skill === s ? 'selected' : ''}>${s.toUpperCase()}</option>`).join('')}
          </select>
          <select id="rl-exam" class="studio-input px-3 py-2 text-xs" aria-label="Lọc theo kỳ thi">
            <option value="">Tất cả kỳ thi</option>
            ${exams.filter(Boolean).map((e) => `<option value="${e}" ${resLibState.exam === e ? 'selected' : ''}>${e.toUpperCase()}</option>`).join('')}
          </select>
          <select id="rl-kind" class="studio-input px-3 py-2 text-xs" aria-label="Lọc theo loại tài nguyên">
            <option value="">Tất cả loại tài nguyên</option>
            ${kinds.filter(Boolean).map((k) => `<option value="${k}" ${resLibState.kind === k ? 'selected' : ''}>${k}</option>`).join('')}
          </select>
          <select id="rl-access" class="studio-input px-3 py-2 text-xs" aria-label="Lọc theo trạng thái bản quyền">
            ${rightsModes.map(([v, lbl]) => `<option value="${v}" ${resLibState.access_mode === v ? 'selected' : ''}>${lbl}</option>`).join('')}
          </select>
          <input id="rl-search" type="search" value="${escapeHtml(resLibState.q)}" placeholder="Tìm nguồn, giấy phép, chủ đề..." class="studio-input px-3 py-2 text-xs" />
        </div>
        <div class="flex flex-wrap gap-2 pt-1">
          <button type="button" class="rl-sec-tab px-3.5 py-1.5 rounded-full text-xs font-bold ${resLibState.sectionTab === 'catalog' ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-muted'}" data-tab="catalog">🔗 Danh mục Nguồn &amp; Bản quyền</button>
          <button type="button" class="rl-sec-tab px-3.5 py-1.5 rounded-full text-xs font-bold ${resLibState.sectionTab === 'outlines' ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-muted'}" data-tab="outlines">📋 Khung 120 Đề cương (Outline)</button>
          <button type="button" class="rl-sec-tab px-3.5 py-1.5 rounded-full text-xs font-bold ${resLibState.sectionTab === 'practice' ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-muted'}" data-tab="practice">🎧 Bài học &amp; Bài tập Thực hành (v0.4)</button>
        </div>
      </div>
      <div id="rl-results-stage" class="space-y-4">
        <div class="glass-card p-6 text-sm text-theme-muted">Đang truy vấn Thư viện Nguồn v0.5...</div>
      </div>
    `;

    const loadLibrary = async () => {
      const stage = document.getElementById('rl-results-stage');
      if (!stage) return;
      const qs = new URLSearchParams();
      if (resLibState.grade) qs.set('grade', resLibState.grade);
      if (resLibState.skill) qs.set('skill', resLibState.skill);
      if (resLibState.exam) qs.set('exam', resLibState.exam);
      if (resLibState.kind) qs.set('kind', resLibState.kind);
      if (resLibState.access_mode) qs.set('access_mode', resLibState.access_mode);
      if (resLibState.q) qs.set('q', resLibState.q);

      try {
        const data = await window.OmniAPI.get(`/api/resources/library?${qs.toString()}`);
        const sum = data.summary || {};
        const cntEl = document.getElementById('rl-live-counts');
        if (cntEl) {
          cntEl.textContent = `Nguồn: ${sum.source_catalog || 0} • Khung bài: ${sum.curriculum_units_v05 || 0} • Bài v0.4: ${sum.v05_lessons || 0} • Bộ luyện: ${sum.v05_practice_groups || 0} (${sum.v05_practice_items || 0} câu) • Media thiếu: ${sum.missing_media ?? 0}`;
        }

        if (resLibState.sectionTab === 'catalog') {
          const items = data.catalog || [];
          stage.innerHTML = `
            <div class="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-800">
              ⚠️ Danh mục dưới đây là <strong>metadata tham chiếu &amp; liên kết ngoài</strong> (chưa tải nội dung bản quyền về máy chủ). Nhãn <code>collection</code> là bộ sưu tập nhiều đầu mục; <code>link_only</code>/<code>reference_only</code> chỉ mở tại trang chính thức.
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${items.map((it) => {
                const modeCls = it.access_mode === 'candidate_open_item_review'
                  ? 'bg-emerald-500/15 text-emerald-700 border-emerald-500/30'
                  : 'bg-amber-500/15 text-amber-800 border-amber-500/30';
                return `
                  <div class="glass-card p-4 space-y-2.5 flex flex-col justify-between">
                    <div class="space-y-1.5">
                      <div class="flex flex-wrap items-center justify-between gap-1.5">
                        <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold ${modeCls} border">${escapeHtml(it.access_mode)}</span>
                        <span class="px-2 py-0.5 rounded-md surface-subtle text-[10px] font-mono">${escapeHtml(it.kind)} • ${it.is_collection ? 'Bộ sưu tập' : 'Tài nguyên lẻ'} • Chưa tải nội dung</span>
                      </div>
                      <h3 class="text-sm font-extrabold text-theme-primary">${escapeHtml(it.title)}</h3>
                      <div class="text-[11px] text-theme-secondary">Bản quyền: <strong>${escapeHtml(it.license_hint || 'Chưa rõ')}</strong> • Lớp gợi ý: ${it.grade_min} → ${it.grade_max}</div>
                      ${it.notes ? `<div class="text-[11px] text-theme-muted">${escapeHtml(it.notes)}</div>` : ''}
                    </div>
                    <div class="pt-2 border-t border-[var(--border-glass)] flex items-center justify-between gap-2 text-xs">
                      <span class="font-mono text-[10px] text-theme-muted truncate">${escapeHtml(it.url)}</span>
                      <a href="${escapeHtml(it.url)}" target="_blank" rel="noopener noreferrer" class="px-3 py-1 rounded-full bg-indigo-600 text-white font-bold shrink-0 hover:bg-indigo-500">Mở nguồn gốc ↗</a>
                    </div>
                  </div>
                `;
              }).join('') || '<div class="col-span-full glass-card p-8 text-center text-sm text-theme-muted">Không có nguồn nào khớp bộ lọc hiện tại.</div>'}
            </div>
          `;
        } else if (resLibState.sectionTab === 'outlines') {
          const outs = data.outlines || [];
          stage.innerHTML = `
            <div class="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/25 text-xs text-indigo-800">
              📋 Đây là <strong>120 Khung đề cương gợi ý (outline_only_not_a_complete_lesson)</strong> — không thay thế bài học đầy đủ và không gắn cứng CEFR theo khối lớp.
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
              ${outs.map((o) => `
                <div class="glass-card p-4 space-y-1.5">
                  <div class="flex items-center justify-between gap-2 text-[10px] font-mono">
                    <span class="px-2 py-0.5 rounded-full bg-indigo-500/12 text-indigo-700 font-bold">${escapeHtml(o.grade_id)} · Bài ${o.sequence}</span>
                    <span class="px-2 py-0.5 rounded-md bg-slate-500/15 text-theme-muted">Outline Only</span>
                  </div>
                  <div class="text-sm font-bold text-theme-primary">${escapeHtml(o.topic)}</div>
                  <div class="text-xs text-indigo-600 font-mono">Trọng tâm: ${escapeHtml(o.language_focus || '')}</div>
                  <div class="text-[11px] text-theme-muted leading-snug">${escapeHtml(o.outcome || '')}</div>
                </div>
              `).join('') || '<div class="col-span-full glass-card p-6 text-center text-sm text-theme-muted">Không có khung đề cương khớp bộ lọc.</div>'}
            </div>
          `;
        } else {
          const lessons = data.lessons || [];
          const groups = data.practice_groups || [];
          stage.innerHTML = `
            <div class="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-800">
              🎧 Bài học &amp; Nhóm bài luyện v0.4 sử dụng <strong>Audio tổng hợp (Synthetic TTS — không phải băng thi chính thức)</strong> và ảnh CC0-1.0 đã kiểm tra SHA-256. Điểm AI chỉ mang tính ước lượng tham khảo.
            </div>
            <div class="space-y-4">
              <h3 class="text-base font-extrabold text-theme-primary">Bài học có Audio &amp; Ảnh xác thực (${lessons.length})</h3>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                ${lessons.map((l) => `
                  <div class="glass-card p-4 space-y-2.5">
                    <div class="flex items-center justify-between gap-2">
                      <span class="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 font-mono text-xs font-bold">${escapeHtml(l.level_id)}</span>
                      <span class="text-[10px] font-mono text-amber-700">Synthetic TTS (Chưa chuẩn hóa điểm)</span>
                    </div>
                    <div class="text-sm font-extrabold text-theme-primary">${escapeHtml(l.topic)}</div>
                    ${l.photo ? `
                      <div class="flex items-center gap-3 p-2 rounded-xl surface-subtle">
                        <img src="${escapeHtml(l.photo.local_url)}" alt="${escapeHtml(l.topic)}" class="w-20 h-14 rounded-lg object-cover shrink-0" />
                        <div class="text-[10px] text-theme-muted">Ảnh CC0-1.0 • Tác giả: ${escapeHtml(l.photo.credit || 'Verified')}</div>
                      </div>
                    ` : ''}
                    ${l.audio_url ? `<audio controls preload="none" class="w-full h-9" src="${escapeHtml(l.audio_url)}"></audio>` : ''}
                    <div class="flex flex-wrap gap-1.5">
                      ${(l.vocabulary || []).slice(0, 5).map((v) => `<span class="px-2 py-0.5 rounded-md surface-subtle text-[11px] font-semibold">${escapeHtml(v.word || '')} — ${escapeHtml(v.meaning_vi || '')}</span>`).join('')}
                    </div>
                  </div>
                `).join('') || '<div class="col-span-full glass-card p-4 text-xs text-theme-muted">Không có bài học v0.4 khớp bộ lọc.</div>'}
              </div>

              <h3 class="text-base font-extrabold text-theme-primary pt-2">Nhóm Bài tập Độc lập theo Kỹ năng (${groups.length})</h3>
              <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                ${groups.map((g) => `
                  <div class="glass-card p-4 space-y-2.5 flex flex-col justify-between">
                    <div class="space-y-1.5">
                      <div class="flex items-center justify-between text-[11px] font-mono">
                        <span class="px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-700 font-bold">${escapeHtml(String(g.exam).toUpperCase())} • ${escapeHtml(g.skill)}</span>
                        <span class="text-theme-muted">Part ${escapeHtml(g.part)} · ${g.item_count} câu</span>
                      </div>
                      <div class="text-xs font-bold text-theme-primary">Luyện lẻ có giải thích (Không phải đề thi chính thức)</div>
                      ${g.photo ? `<img src="${escapeHtml(g.photo.local_url)}" alt="Practice Photo" class="w-full h-28 object-cover rounded-xl" />` : ''}
                      ${g.audio_url ? `<audio controls preload="none" class="w-full h-9" src="${escapeHtml(g.audio_url)}"></audio>` : ''}
                    </div>
                    <button type="button" class="rl-open-pg btn-primary-gradient w-full py-2 text-xs font-bold" data-gid="${escapeHtml(g.id)}">Làm bài thực hành →</button>
                  </div>
                `).join('') || '<div class="col-span-full glass-card p-4 text-xs text-theme-muted">Không có nhóm luyện tập khớp bộ lọc.</div>'}
              </div>
              <div id="rl-pg-runner"></div>
            </div>
          `;

          stage.querySelectorAll('.rl-open-pg').forEach((btn) => {
            btn.addEventListener('click', async () => {
              const runner = document.getElementById('rl-pg-runner');
              if (!runner) return;
              const det = await window.OmniAPI.get(`/api/resources/practice/${encodeURIComponent(btn.dataset.gid)}`);
              const grp = det.group;
              runner.innerHTML = `
                <div class="glass-card p-5 border border-indigo-500/40 space-y-4">
                  <div class="flex items-center justify-between gap-2">
                    <div>
                      <span class="text-xs font-mono font-bold text-indigo-600">${escapeHtml(String(grp.exam).toUpperCase())} • ${escapeHtml(grp.skill)} • Part ${escapeHtml(grp.part)}</span>
                      <div class="text-xs text-amber-700">${escapeHtml(grp.audio_disclosure)}</div>
                    </div>
                    <button type="button" id="rl-pg-close" class="px-3 py-1 rounded-full surface-subtle text-xs font-bold">✕ Đóng</button>
                  </div>
                  ${grp.photo ? `<img src="${escapeHtml(grp.photo.local_url)}" alt="Practice Photo" class="max-h-56 rounded-xl object-cover" />` : ''}
                  ${grp.audio_url ? `<audio controls class="w-full h-9" src="${escapeHtml(grp.audio_url)}"></audio>` : ''}
                  ${grp.stimulus?.passage || grp.audio_text ? `<div class="p-3.5 rounded-xl surface-subtle text-xs sm:text-sm leading-relaxed whitespace-pre-line">${escapeHtml(grp.stimulus?.passage || grp.audio_text)}</div>` : ''}
                  <div class="space-y-3">
                    ${(grp.items || []).map((it, ii) => `
                      <div class="p-3 rounded-xl surface-subtle space-y-1.5" data-ans="${escapeHtml(String(it.answer || ''))}">
                        <div class="text-xs sm:text-sm font-bold text-theme-primary">${ii + 1}. ${escapeHtml(it.prompt)}</div>
                        ${(it.options || []).length ? `
                          <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                            ${it.options.map((o) => `<label class="flex items-center gap-2 text-xs p-2 rounded-lg border border-[var(--border-glass)]"><input type="radio" name="rl-q-${escapeHtml(it.id)}" value="${escapeHtml(o)}" /><span>${escapeHtml(o)}</span></label>`).join('')}
                          </div>
                        ` : `<input type="text" id="rl-inp-${escapeHtml(it.id)}" placeholder="Nhập đáp án..." class="studio-input w-full px-3 py-1.5 text-xs" />`}
                        <button type="button" class="rl-check-one px-3 py-1 rounded-lg bg-indigo-600 text-white text-[11px] font-bold" data-qid="${escapeHtml(it.id)}" data-ans="${escapeHtml(String(it.answer || ''))}" data-exp="${escapeHtml(it.explanation_vi || '')}">Kiểm tra đáp án</button>
                        <div id="rl-fb-${escapeHtml(it.id)}" class="hidden text-xs p-2 rounded-lg"></div>
                      </div>
                    `).join('')}
                  </div>
                </div>
              `;
              runner.scrollIntoView({ behavior: 'smooth', block: 'center' });
              document.getElementById('rl-pg-close')?.addEventListener('click', () => { runner.innerHTML = ''; });
              runner.querySelectorAll('.rl-check-one').forEach((chkBtn) => {
                chkBtn.addEventListener('click', () => {
                  const qid = chkBtn.dataset.qid;
                  const radio = runner.querySelector(`input[name="rl-q-${CSS.escape(qid)}"]:checked`);
                  const inp = document.getElementById(`rl-inp-${qid}`);
                  const userVal = (radio ? radio.value : (inp ? inp.value : '')).trim();
                  const ok = userVal.toLowerCase() === String(chkBtn.dataset.ans || '').trim().toLowerCase();
                  const fb = document.getElementById(`rl-fb-${qid}`);
                  if (fb) {
                    fb.classList.remove('hidden');
                    fb.className = `text-xs p-2 rounded-lg ${ok ? 'bg-emerald-500/15 text-emerald-700' : 'bg-rose-500/15 text-rose-700'}`;
                    fb.textContent = `${ok ? '✓ Chính xác!' : `✕ Đáp án đúng: ${chkBtn.dataset.ans}`} ${chkBtn.dataset.exp ? `— ${chkBtn.dataset.exp}` : ''}`;
                  }
                });
              });
            });
          });
        }
      } catch (err) {
        stage.innerHTML = `<div class="glass-card p-6 text-rose-500 text-sm">Lỗi tải Thư viện Nguồn: ${escapeHtml(err.message)}</div>`;
      }
    };

    ['rl-grade', 'rl-skill', 'rl-exam', 'rl-kind', 'rl-access'].forEach((id) => {
      document.getElementById(id)?.addEventListener('change', (e) => {
        const key = id.replace('rl-', '').replace('access', 'access_mode');
        resLibState[key] = e.target.value || '';
        loadLibrary();
      });
    });
    let rlDeb = null;
    document.getElementById('rl-search')?.addEventListener('input', (e) => {
      resLibState.q = e.target.value.trim();
      clearTimeout(rlDeb);
      rlDeb = setTimeout(loadLibrary, 220);
    });
    pane.querySelectorAll('.rl-sec-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        resLibState.sectionTab = btn.dataset.tab || 'catalog';
        pane.querySelectorAll('.rl-sec-tab').forEach((b) => {
          const act = b === btn;
          b.className = `rl-sec-tab px-3.5 py-1.5 rounded-full text-xs font-bold ${act ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-muted'}`;
        });
        loadLibrary();
      });
    });

    await loadLibrary();
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    guideCefr = e?.detail?.cefr || '';
    guideCefrOverridden = false;
    activeStudyGuideDrill = null;
    if (window.OmniState?.activeView === 'study-guides' && guideSubMode === 'guides') {
      renderStudyGuidesView('guides');
    }
  });

  /* ========================================================================
     3. GÓI THÀNH VIÊN & VIETQR CHECKOUT (ZERO BETA/TRIAL FLAGS!)
     ======================================================================== */
  async function renderPricingView() {
    if (!window.MONETIZATION_ENABLED) return;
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
      <div id="pricing-promo-widgets" class="min-w-0"></div>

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

    await window.ZopalishPromo?.renderPricingPromoWidgets?.(document.getElementById('pricing-promo-widgets'));
    renderLucide();
  }

  async function openCheckoutModal(planId = 'pro', initialPromo = '') {
    if (!window.MONETIZATION_ENABLED) return;
    const modal = document.getElementById('drill-modal');
    const box = document.getElementById('drill-modal-box');
    if (!modal || !box) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');

    let promoCode = String(initialPromo || '').trim().toUpperCase();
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
      const [data, oauthRes] = await Promise.all([
        window.OmniAPI.get('/api/admin/overview'),
        window.OmniAPI.get('/api/admin/oauth-config').catch(() => ({})),
      ]);
      const cfg = data.commercial_config || {};
      const trialOn = Boolean(cfg.free_trial_promax_enabled);
      const users = data.users || [];
      const currentAdminUid = window.OmniVault?.getActiveUserId?.() || '';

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
          <div data-commercial class="p-5 rounded-2xl border border-indigo-500/30 bg-indigo-500/[0.05] flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="text-sm font-bold text-theme-primary">Mở khóa Dùng Thử ProMax Toàn Hệ Thống</div>
              <div class="text-xs text-theme-muted mt-0.5">Khi bật, mọi học viên được trải nghiệm đầy đủ tính năng AI &amp; Phòng thi mà không hiển thị nút công tắc thử nghiệm ra ngoài.</div>
            </div>
            <label class="inline-flex items-center gap-3 cursor-pointer">
              <input id="adm-trial-toggle" type="checkbox" class="w-5 h-5 accent-indigo-600 cursor-pointer" ${trialOn ? 'checked' : ''} />
              <span id="adm-trial-label" class="px-3 py-1 rounded-full text-xs font-bold ${trialOn ? 'bg-emerald-500/15 text-emerald-700' : 'bg-slate-500/15 text-slate-600'}">${trialOn ? 'ĐANG BẬT (FREE PROMAX)' : 'ĐANG TẮT (THEO GÓI)'}</span>
            </label>
          </div>

          <div id="admin-promo-control" class="min-w-0"></div>

          <!-- Admin Official Bank QR Uploader (Persisted in Turso) -->
          <div data-commercial class="p-5 rounded-2xl border border-emerald-500/30 bg-emerald-500/[0.04] space-y-3">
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

          <!-- Admin Google & Facebook OAuth Configuration -->
          <div class="p-5 rounded-2xl border border-blue-500/30 bg-blue-500/[0.04] space-y-3">
            <div>
              <div class="text-sm font-bold text-theme-primary">🔐 Cấu hình Đăng nhập Google &amp; Facebook OAuth 2.0</div>
              <div class="text-xs text-theme-muted mt-0.5">Dán thông số từ Google Cloud Console &amp; Meta Developers để nút Tiếp tục với Google / Facebook chuyển hướng thẳng sang trang đăng nhập chính chủ.</div>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div class="p-3 rounded-xl surface-subtle space-y-2">
                <div class="font-bold text-theme-primary">Google OAuth 2.0</div>
                <div class="text-[10.5px] text-theme-muted">Callback URI: <code class="font-mono select-all">${escapeHtml(oauthRes.google_callback_url || `${window.location.origin}/api/auth/google/callback`)}</code></div>
                <input id="adm-oauth-gid" type="text" value="${escapeHtml(oauthRes.google_client_id || '')}" placeholder="GOOGLE_CLIENT_ID" class="studio-input w-full px-3 py-1.5 text-xs font-mono" />
                <input id="adm-oauth-gsec" type="password" placeholder="${oauthRes.google_secret_set ? 'Đã lưu Secret (nhập mới nếu muốn đổi)' : 'GOOGLE_CLIENT_SECRET'}" class="studio-input w-full px-3 py-1.5 text-xs font-mono" />
              </div>
              <div class="p-3 rounded-xl surface-subtle space-y-2">
                <div class="font-bold text-theme-primary">Facebook Login OAuth</div>
                <div class="text-[10.5px] text-theme-muted">Callback URI: <code class="font-mono select-all">${escapeHtml(oauthRes.facebook_callback_url || `${window.location.origin}/api/auth/facebook/callback`)}</code></div>
                <input id="adm-oauth-fid" type="text" value="${escapeHtml(oauthRes.facebook_app_id || '')}" placeholder="FACEBOOK_APP_ID" class="studio-input w-full px-3 py-1.5 text-xs font-mono" />
                <input id="adm-oauth-fsec" type="password" placeholder="${oauthRes.facebook_secret_set ? 'Đã lưu Secret (nhập mới nếu muốn đổi)' : 'FACEBOOK_APP_SECRET'}" class="studio-input w-full px-3 py-1.5 text-xs font-mono" />
              </div>
            </div>
            <button id="adm-oauth-save-btn" type="button" class="px-4 py-2 rounded-full bg-blue-600 text-white text-xs font-bold hover:bg-blue-700">Lưu cấu hình Google &amp; Facebook OAuth</button>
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
                  <th data-commercial class="py-2.5 px-3">Gói dịch vụ</th>
                  <th class="py-2.5 px-3">XP / Streak</th>
                  <th class="py-2.5 pl-3 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody id="adm-users-tbody">
                ${users.map((u) => {
                  const isProtected = u.id === 'u_admin_root' || u.role === 'admin' || u.id === currentAdminUid;
                  return `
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
                    <td data-commercial class="py-2.5 px-3">
                      <select class="adm-plan-sel studio-input px-2 py-1 text-xs" data-uid="${escapeHtml(u.id)}">
                        <option value="free" ${u.plan === 'free' ? 'selected' : ''}>Free</option>
                        <option value="pro" ${u.plan === 'pro' ? 'selected' : ''}>Pro</option>
                        <option value="promax" ${u.plan === 'promax' ? 'selected' : ''}>ProMax</option>
                      </select>
                    </td>
                    <td class="py-2.5 px-3 font-mono">${u.xp || 0} XP • ${u.streak_days || 1}d</td>
                    <td class="py-2.5 pl-3 text-right">
                      <button type="button" data-del-uid="${escapeHtml(u.id)}" ${isProtected ? 'disabled' : ''} class="adm-del-user-btn px-2.5 py-1 rounded-full text-[11px] font-bold whitespace-nowrap transition ${isProtected ? 'bg-rose-500/10 text-rose-400 opacity-40 cursor-not-allowed' : 'bg-rose-500/15 text-rose-600 hover:bg-rose-600 hover:text-white border border-rose-500/30'}">Xóa</button>
                    </td>
                  </tr>
                `;
                }).join('')}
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

      document.getElementById('adm-oauth-save-btn')?.addEventListener('click', async () => {
        const payload = {
          google_client_id: document.getElementById('adm-oauth-gid')?.value?.trim() || '',
          google_client_secret: document.getElementById('adm-oauth-gsec')?.value?.trim() || '',
          facebook_app_id: document.getElementById('adm-oauth-fid')?.value?.trim() || '',
          facebook_app_secret: document.getElementById('adm-oauth-fsec')?.value?.trim() || '',
        };
        try {
          await window.OmniAPI.post('/api/admin/oauth-config', payload);
          toast('Đã lưu cấu hình Google & Facebook OAuth lên Cloud!', 'success');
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
      host.querySelectorAll('.adm-del-user-btn').forEach((btn) => {
        if (btn.disabled) return;
        btn.addEventListener('click', async () => {
          const uid = btn.dataset.delUid;
          if (!uid) return;
          if (!window.confirm('Bạn có chắc chắn muốn xóa vĩnh viễn tài khoản này và toàn bộ dữ liệu học tập của họ không?')) return;
          btn.disabled = true;
          try {
            const res = await fetch(`/api/admin/users/${encodeURIComponent(uid)}`, {
              method: 'DELETE',
              headers: window.OmniVault?.getAuthHeaders?.() || {},
            });
            const respData = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(respData.detail || `HTTP ${res.status}`);
            toast('Đã xóa tài khoản khỏi hệ thống!', 'success');
            await renderAdminView();
          } catch (err) {
            toast(err.message || 'Không thể xóa tài khoản.', 'error');
            btn.disabled = false;
          }
        });
      });
      await window.ZopalishPromo?.renderAdminPromoControl?.(document.getElementById('admin-promo-control'), { users });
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
