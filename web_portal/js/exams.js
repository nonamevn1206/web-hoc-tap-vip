/* ==========================================================================
   Zopalish — IELTS / TOEIC / Aptis CBT Split-Screen Simulator
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, formatDuration, toast, confetti, renderLucide } = window.OmniUI;

  let currentExamType = ''; // '' = Level 1 System Cards | 'IELTS' | 'TOEIC' | 'APTIS' | 'SCHOOL'
  let activeVolumeFilter = 'all';
  let activePartFilter = 'all';
  let examCefr = window.OmniState?.globalCefr || '';
  let examCefrOverridden = false;
  let examSearch = '';
  let allLoadedExams = [];
  let selectedMergeIds = new Set();
  let shuffleMode = false;
  let ieltsMode = 'practice'; // 'practice' | 'inspera'
  let questionLimit = 0; // 0 = Full | 10 | 20 | 50
  let activeExam = null;

  function shuffleArray(arr) {
    const out = arr.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = out[i];
      out[i] = out[j];
      out[j] = tmp;
    }
    return out;
  }

  function applyShuffleAndLimit(examObj) {
    if (!examObj) return examObj;
    const rName = String(examObj.content?.renderer || '');
    if (rName.startsWith('aptis_') || ['ielts_writing_pair', 'toeic_speaking_11', 'toeic_writing_8', 'toeic_writing_fields', 'recorded_productive_practice', 'master_audio_drill', 'cambridge_a2_rw', 'cambridge_listening', 'cambridge_yle', 'cambridge_b1', 'cambridge_speaking_sim'].includes(rName)) return examObj;
    let qs = parseJsonSafe(examObj.questions || examObj.questions_json, []);
    if (!Array.isArray(qs) || !qs.length) return examObj;
    const isObjective = !String(examObj.skill || '').toLowerCase().match(/writing|speaking/);
    if (shuffleMode && isObjective) {
      qs = shuffleArray(qs).map((q) => {
        const qc = { ...q };
        if (Array.isArray(qc.options) && qc.options.length > 1 && qc.item_type !== 'reorder' && qc.item_type !== 'vocab_match') {
          const origAns = qc.answer;
          const idxAns = typeof qc.answer_index === 'number' ? qc.options[qc.answer_index] : null;
          qc.options = shuffleArray(qc.options);
          if (idxAns && !origAns) qc.answer = idxAns;
          if (qc.answer !== undefined) {
            const newIdx = qc.options.findIndex((o) => String(o) === String(qc.answer));
            if (newIdx >= 0) qc.answer_index = newIdx;
          }
        }
        return qc;
      });
    }
    if (questionLimit > 0 && isObjective && qs.length > questionLimit) {
      qs = qs.slice(0, questionLimit);
      examObj.is_subset = true;
    }
    examObj.questions = qs;
    return examObj;
  }

  function openPhotoZoom(url, caption = '') {
    if (!url) return;
    let ov = document.getElementById('cbt-photo-zoom');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'cbt-photo-zoom';
      ov.className = 'fixed inset-0 z-[95] hidden items-center justify-center bg-black/80 backdrop-blur-sm p-4';
      document.body.appendChild(ov);
    }
    ov.innerHTML = `
      <div class="max-w-3xl w-full bg-slate-950 rounded-2xl p-3 border border-white/15 space-y-2 text-center relative">
        <button id="cbt-zoom-close" class="absolute top-3 right-3 px-3 py-1 rounded-full bg-white text-carbon text-xs font-bold">✕ Đóng</button>
        <img src="${escapeHtml(url)}" alt="${escapeHtml(caption)}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="max-h-[78vh] w-auto mx-auto rounded-xl object-contain" />
        ${caption ? `<div class="text-xs font-mono text-white/75">${escapeHtml(caption)}</div>` : ''}
      </div>
    `;
    ov.classList.remove('hidden');
    ov.classList.add('flex');
    ov.onclick = (e) => {
      if (e.target === ov || e.target.id === 'cbt-zoom-close') {
        ov.classList.add('hidden');
        ov.classList.remove('flex');
      }
    };
  }
  let timerInterval = null;
  let remainingSec = 0;
  let elapsedSec = 0;
  let speakingSession;
  let activeEndTimestampMs = 0;
  let activeStartedAtMs = 0;
  let activeAttemptId = '';
  let autosaveDebounceTimer = null;
  let autoSubmitting = false;
  let highContrastCbt = false;
  let prevSkinBeforeCbt = null;
  let lastAiEval = null;

  window.addEventListener('zopalish:user-changed', () => {
    try {
      clearExamSession();
      cleanupExamTimers();
      exitExamLockdown();
      activeExam = null;
      activeAttemptId = '';
      selectedMergeIds.clear();
      loadedFilterScope = null;
    } catch (_) {}
  });

  function getExamSessionKey() {
    return window.OmniVault?.scopedKey?.('zopalish_exam_sess_v1') || 'zopalish_active_exam_session_v1';
  }

  function loadExamSession() {
    try {
      const raw = localStorage.getItem(getExamSessionKey());
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (!obj || typeof obj !== 'object' || !obj.exam || !Number.isFinite(Number(obj.endTimestampMs))) return null;
      return obj;
    } catch (_) {
      return null;
    }
  }

  function saveExamSession(patch = {}) {
    try {
      const cur = loadExamSession() || {};
      const next = { ...cur, ...patch, updatedAtMs: Date.now() };
      localStorage.setItem(getExamSessionKey(), JSON.stringify(next));
      return next;
    } catch (_) {
      return null;
    }
  }

  function clearExamSession() {
    try { localStorage.removeItem(getExamSessionKey()); } catch (_) {}
    if (autosaveDebounceTimer) {
      clearTimeout(autosaveDebounceTimer);
      autosaveDebounceTimer = null;
    }
    activeEndTimestampMs = 0;
    activeStartedAtMs = 0;
    activeAttemptId = '';
    autoSubmitting = false;
  }

  function hasActiveLockedSession() {
    return Boolean(loadExamSession());
  }

  function enterExamLockdown() {
    window.isExamLocked = true;
    document.body.classList.add('exam-lockdown-active');
    document.getElementById('word-popup')?.classList.add('hidden');
    const sp = document.getElementById('spotlight-modal');
    if (sp) { sp.classList.add('hidden'); sp.classList.remove('flex'); }
    const pl = document.getElementById('placement-modal');
    if (pl) { pl.classList.add('hidden'); pl.classList.remove('flex'); }
    window.OmniImmersion?.stopPodcastPlayback?.();
    window.OmniMusic?.stopPlayback?.();
    window.OmniMascot?.setMusicBeat?.(false);
  }

  function exitExamLockdown() {
    window.isExamLocked = false;
    document.body.classList.remove('exam-lockdown-active');
    if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
  }

  // Listening scrubber state
  let audioSegments = [];
  let currentAudioIdx = 0;
  let isPlayingAudio = false;
  let audioRate = '0%';
  let toeicListeningMode = 'strict'; // 'strict' | 'practice'
  let toeicStrictPlayedOnce = false;

  // Speaking mic state
  let spkRecognition = null;
  let spkIsRec = false;
  let spkPrepInterval = null;

  let libraryRequest = 0;
  let filterPage = 1;
  let loadedFilterScope;
  function filterKey() { return getExamSessionKey() + ':library-filters'; }
  function extraFilters() {
    try { return JSON.parse(localStorage.getItem(filterKey()) || '{}') || {}; }
    catch (_) { return {}; }
  }

  async function fetchFilteredExams(paged) {
    const params = new URLSearchParams();
    const filters = extraFilters();
    const effType = currentExamType || filters.exam_type || '';
    if (effType) params.set('exam_type', effType);
    if (examCefr || filters.unclassified) params.set('cefr', filters.unclassified ? 'UNCLASSIFIED' : examCefr);
    if (filters.exam_variant) params.set('exam_variant', filters.exam_variant);
    if (filters.skill) params.set('skill', filters.skill);
    if (filters.media === 'audio') params.set('has_audio', 'true');
    if (filters.media === 'image') params.set('has_image', 'true');
    if (filters.status) params.set('status', filters.status);
    if (filters.max_minutes) params.set('max_minutes', filters.max_minutes);
    if (filters.sort) params.set('sort', filters.sort);
    if (examSearch) params.set('q', examSearch);
    if (paged) { params.set('page', filterPage); params.set('page_size', 12); }
    const qs = params.toString();
    const res = await window.OmniAPI.get(`/api/exams${qs ? `?${qs}` : ''}`);
    const list = Array.isArray(res) ? res : (res.exams || res.items || []);
    return {list, total:res.total ?? list.length};
  }

  const aptisSkill = {grammar_vocab: 'Ngữ pháp và Từ vựng', reading: 'Đọc', reading_writing: 'Đọc & Viết', writing: 'Viết', listening: 'Nghe', speaking: 'Nói'};
  function skillLabel(exam) {
    return aptisSkill[String(exam.skill || '').toLowerCase()] || exam.skill || '';
  }

  async function renderExamsLobbyStage() {
    const stage = document.getElementById('ex-lobby-stage');
    if (!stage) return;
    stage.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang lọc danh sách đề thi...</div>`;

    try {
      const revision = ++libraryRequest;
      const filters = extraFilters();
      const paged = !!(filters.exam_type || filters.exam_variant || filters.skill || filters.media || filters.status || filters.max_minutes || filters.unclassified || (filters.sort && filters.sort !== 'id') || examCefr || examSearch);
      const {list,total} = await fetchFilteredExams(paged);
      if (revision !== libraryRequest || !stage.isConnected) return;
      allLoadedExams = list;
      window.OmniState.examsList = list;
      const totalEl = document.querySelector('#ex-glass-filter .glass-cefr-total');
      if (totalEl) totalEl.textContent = `${total} bài luyện`;

      if (paged) {
        const pages = Math.max(1, Math.ceil(total / 12));
        if (filterPage > pages) { filterPage = pages; return renderExamsLobbyStage(); }
        stage.innerHTML = `<div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-lg font-bold text-theme-primary">Kết quả lọc (${total} bài)</h2>
          <button type="button" class="pill-tab" data-empty-reset>Xóa bộ lọc</button>
        </div>
        <div class="aptis-library-grid">${list.map(ex =>
          `<button type="button" class="ex-start-btn glass-card p-4 text-left space-y-1" data-id="${Number(ex.id)}">
            <div class="text-[11px] font-mono text-indigo-600">${escapeHtml(ex.exam_type)}${ex.exam_variant ? ' · ' + escapeHtml(ex.exam_variant) : ''}</div>
            <strong class="block text-theme-primary">${escapeHtml(ex.title)}</strong>
            <div class="text-xs text-theme-muted">${escapeHtml(skillLabel(ex))} · ${Number(ex.duration_mins)} phút · ${escapeHtml(ex.cefr || 'Chưa phân loại CEFR')}</div>
          </button>`).join('') ||
          '<div class="glass-card p-6 text-center space-y-3"><p class="text-sm text-theme-muted">Không có bài luyện phù hợp với tổ hợp bộ lọc đã chọn.</p><button type="button" class="pill-tab" data-empty-reset>Đặt lại toàn bộ bộ lọc</button></div>'}</div>
          <nav aria-label="Trang kết quả" class="flex items-center gap-3 pt-2"><button class="pill-tab" data-page="-1" ${filterPage === 1 ? 'disabled' : ''}>Trước</button>
          <span class="text-xs font-mono">${filterPage}/${pages}</span> <button class="pill-tab" data-page="1" ${filterPage === pages ? 'disabled' : ''}>Tiếp</button></nav>`;
        stage.querySelectorAll('[data-page]').forEach(btn => btn.onclick = () => { filterPage += Number(btn.dataset.page); renderExamsLobbyStage(); });
        stage.querySelectorAll('.ex-start-btn').forEach(btn => btn.onclick = () => openExamSimulator(Number(btn.dataset.id)));
        stage.querySelectorAll('[data-empty-reset]').forEach(btn => btn.onclick = () => document.querySelector('[data-reset-filters]')?.click());
        return;
      }
      if (currentExamType === 'APTIS') {
        stage.innerHTML = `<button type="button" class="pill-tab" data-library>← Thư viện đề thi</button>
          <h2 class="text-xl font-bold">Aptis ESOL General</h2>
          <p>Bài luyện độc lập do Zopalish biên soạn theo cấu trúc Aptis.</p>
          <div class="aptis-library-grid">${allLoadedExams.map(ex => `
            <section class="aptis-library-entry"><button class="ex-start-btn glass-card glass-card-interactive p-5 text-left space-y-2" data-id="${Number(ex.id)}">
            <strong>${escapeHtml(skillLabel(ex))} · ${escapeHtml(ex.part)}</strong>
            <div>${escapeHtml(ex.title)}</div><small>${Number(ex.duration_mins)} phút · ${Number(ex.question_count)} câu trả lời</small>
            </button>${ex.renderer !== 'aptis_audio_drill' ? `<label><input type="checkbox" class="ex-merge-chk" data-id="${Number(ex.id)}"> Chọn để luyện liên tiếp</label>` : ''}</section>`).join('') || '<p>Không có bài phù hợp bộ lọc.</p>'}</div>
          <button class="pill-tab" id="ex-preset-merged" disabled>Luyện các hợp phần đã chọn</button>`;
        const renderers = ['aptis_core_groups','aptis_listening_component','aptis_reading_parts','aptis_recorded_speaking','aptis_writing_fields'];
        const ids = renderers.map(renderer => allLoadedExams.find(ex => ex.renderer === renderer)?.id);
        const savedMock = latestMock();
        if (ids.every(Number.isInteger) || savedMock) {
          const mockButton = document.createElement('button');
          mockButton.id = 'aptis-full-mock'; mockButton.className = 'pill-tab';
          const pending = savedMock && savedMock.results.length < savedMock.ids.length;
          mockButton.textContent = pending ? 'Tiếp tục bài luyện năm hợp phần' : 'Bắt đầu bài luyện năm hợp phần';
          mockButton.disabled = !pending && !ids.every(Number.isInteger);
          mockButton.onclick = () => {
            const mock = pending ? savedMock : {id:crypto.randomUUID(), ids, results:[]};
            const remaining = mock.ids.slice(mock.results.length);
            openMergedExamSimulator(remaining, remaining.length === 5, mock);
          };
          stage.querySelector('.aptis-library-grid').before(mockButton);
          if (savedMock) mockButton.after(mockReport(savedMock));
        }
        const merge = stage.querySelector('#ex-preset-merged');
        stage.querySelectorAll('.ex-merge-chk').forEach(input => {
          input.checked = selectedMergeIds.has(Number(input.dataset.id));
          input.onchange = () => {
            if (input.checked) selectedMergeIds.add(Number(input.dataset.id));
            else selectedMergeIds.delete(Number(input.dataset.id));
            merge.disabled = !selectedMergeIds.size;
          };
        });
        merge.disabled = !selectedMergeIds.size;
        merge.onclick = () => openMergedExamSimulator([...selectedMergeIds]);
        stage.querySelector('[data-library]').onclick = () => renderExamsLobby('ALL');
        stage.querySelectorAll('.ex-start-btn').forEach(btn => btn.onclick = () => openExamSimulator(Number(btn.dataset.id)));
        return;
      }
      const SYSTEMS = [
        {
          id: 'IELTS',
          officialSample: 'https://ielts.org/take-a-test/preparation-resources/sample-test-questions',
          title: 'IELTS',
          badge: 'Band 5.0–9.0',
          desc: 'Listening Sec 1–4 • Academic Reading Passage 1–3 • Writing Task 1–2 • Speaking',
          icon: 'award',
          accent: 'text-blue-600 bg-blue-50 border-blue-200',
        },
        {
          id: 'TOEIC',
          officialSample: 'https://www.ets.org/toeic/test-takers/prepare.html',
          title: 'TOEIC · Listening, Reading, Speaking & Writing',
          badge: 'L&R · S&W',
          desc: 'Photos, Q-Response, Conversations, Talks, Incomplete Sentences, Text Completion & Reading',
          icon: 'briefcase',
          accent: 'text-emerald-600 bg-emerald-50 border-emerald-200',
        },
        {
          id: 'APTIS',
          officialSample: 'https://www.britishcouncil.org/exam/english/aptis/prepare-general',
          title: 'Aptis ESOL',
          badge: 'General · A1–C1',
          desc: 'British Council Core Grammar & Vocab • Reading • Listening • Writing • Speaking',
          icon: 'layers',
          accent: 'text-violet-600 bg-violet-50 border-violet-200',
        },
        {
          id: 'CAMBRIDGE',
          officialSample: 'https://www.cambridgeenglish.org/exams-and-tests/key/',
          title: 'Cambridge English',
          badge: 'YLE · A2 Key · B1 PET',
          desc: 'Pre-A1 Starters, A1 Movers, A2 Flyers, A2 Key R&W / Listening / Speaking & B1 Preliminary',
          icon: 'graduation-cap',
          accent: 'text-rose-600 bg-rose-50 border-rose-200',
        },
        {
          id: 'SCHOOL',
          title: 'Đề kiểm tra & Đề cương',
          badge: 'THPTQG / HSG',
          desc: 'Đề thi thử THPT Quốc Gia, Chuyên Anh & Đề cương Ngữ âm – Ngữ pháp – Đọc hiểu',
          icon: 'book-open',
          accent: 'text-amber-600 bg-amber-50 border-amber-200',
        },
      ];

      const renderExamCard = (ex) => {
        const sk = String(ex.skill || '').toLowerCase();
        const isChecked = selectedMergeIds.has(Number(ex.id));
        const badgeCls = sk === 'reading'
          ? 'text-emerald-700 bg-emerald-50 border-emerald-200'
          : sk === 'listening'
            ? 'text-sky-700 bg-sky-50 border-sky-200'
            : sk === 'writing'
              ? 'text-indigo-700 bg-indigo-50 border-indigo-200'
              : 'text-amber-700 bg-amber-50 border-amber-200';
        const tierMap = {
          full_exam: ['Full Exam', 'text-emerald-700 bg-emerald-50 border-emerald-200'],
          skill_component: ['Skill Component', 'text-indigo-700 bg-indigo-50 border-indigo-200'],
          part_drill: ['Part Drill', 'text-slate-700 bg-slate-100 border-slate-200'],
        };
        const [tierText, tierCls] = tierMap[String(ex.completeness_tier || 'part_drill').toLowerCase()] || tierMap.part_drill;
        const ap = String(ex.audio_provenance || '');
        const hasNeural = ap === 'synthesized_speech_neural_edge';
        const hasSapi = ap === 'synthesized_speech_sapi';
        const hasCc0 = Boolean(ex.has_cc0_photo);
        return `
          <div class="glass-card glass-card-interactive p-5 flex flex-col justify-between gap-4 ${isChecked ? 'ring-2 ring-indigo-500/45' : ''}">
            <div class="space-y-2">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="flex items-center gap-1.5 flex-wrap">
                  ${ex.cefr ? `<span class="badge-cefr ${cefrClass(ex.cefr)}">${escapeHtml(ex.cefr)}</span>` : ''}
                  <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badgeCls}">${escapeHtml(ex.part || ex.skill)}</span>
                  <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold border ${tierCls}">${tierText}</span>
                  ${hasNeural ? '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold neural-speech-pill">Neural UK/US</span>' : ''}
                  ${hasSapi ? '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold sapi-speech-pill">SAPI Speech</span>' : ''}
                  ${hasCc0 ? '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold cc0-photo-pill">CC0 Photo</span>' : ''}
                </div>
                <div class="flex items-center gap-2">
                  <span class="font-mono text-[11px] text-theme-muted">${ex.duration_mins || 20}p · ${ex.question_count || 0} câu</span>
                  ${currentExamType ? `
                    <label class="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg surface-subtle border border-[var(--border-glass)] cursor-pointer text-[11px] font-semibold text-theme-primary" title="Tick để gộp nhiều Part">
                      <input type="checkbox" class="ex-merge-chk accent-indigo-600" data-id="${ex.id}" ${isChecked ? 'checked' : ''} />
                      <span>Gộp</span>
                    </label>
                  ` : ''}
                </div>
              </div>
              ${ex.volume ? `<div class="font-mono text-[11px] text-blue-600 font-medium">${escapeHtml(ex.volume)}</div>` : ''}
              <h3 class="text-base font-bold text-theme-primary leading-snug">${escapeHtml(ex.title)}</h3>
              <p class="text-xs text-theme-muted leading-relaxed">${escapeHtml(ex.subtitle_vi || '')}</p>
            </div>

            <div class="pt-3 border-t border-[var(--border-glass)] flex items-center justify-between gap-2">
              <div class="text-[11px] font-mono text-theme-muted truncate max-w-[155px]" title="${escapeHtml(ex.source_provenance || '')}">
                ${ex.best_score != null ? `Kỷ lục: <strong class="text-emerald-600">${ex.best_score}</strong>` : escapeHtml(ex.source_provenance || 'Đề luyện tập')}
              </div>
              <button class="ex-start-btn btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap" data-id="${ex.id}">
                ${currentExamType ? 'Làm lẻ Part →' : 'Vào thi →'}
              </button>
            </div>
          </div>
        `;
      };

      // LEVEL 1: SYSTEM SELECTOR CARDS
      if (!currentExamType) {
        stage.innerHTML = `
          <div class="glass-card p-6 space-y-5">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted mb-1">Cấp 1 / Chọn Hệ Thống Khảo Thí</div>
                <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Phòng Thi Chuyên Sâu (Drill-Down 3 Cấp)</h1>
                <p class="text-xs sm:text-sm text-theme-muted mt-1">Chọn hệ thống thi → Lọc theo trình độ CEFR, Bộ đề &amp; Kỹ năng → Vào phòng thi CBT chia đôi màn hình.</p>
              </div>
              <button id="ex-quick-drill-btn" class="px-3.5 py-2 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold hover:bg-rose-100 whitespace-nowrap">
                🎯 Luyện Bẫy T/F/NG &amp; Paraphrase
              </button>
            </div>

            <div class="p-4 sm:p-5 rounded-2xl bg-gradient-to-r from-indigo-600/10 via-blue-500/10 to-cyan-500/10 border border-indigo-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div class="space-y-1">
                <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-indigo-600 text-white text-[10.5px] font-bold uppercase">
                  🎯 Đánh giá trình độ chuẩn 4 kỹ năng (A1 → C2)
                </div>
                <h2 class="text-base sm:text-lg font-bold text-theme-primary">Bài Test Trình Độ Đầy Đủ 4 Kỹ Năng (Nghe • Đọc • Viết • Nói — 40 phút)</h2>
                <p class="text-xs text-theme-muted">12 câu Nghe audio bản ngữ • 18 câu Đọc hiểu học thuật • 2 bài Viết • 3 câu Nói ghi âm. Phòng thi độc lập giữ nguyên giờ khi tải lại trang.</p>
              </div>
              <button id="ex-start-4skill-btn" type="button" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm font-bold whitespace-nowrap shrink-0">
                Vào phòng thi Test 4 Kỹ Năng →
              </button>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${SYSTEMS.map((sys) => {
                const items = allLoadedExams.filter((e) => String(e.exam_type).toUpperCase() === sys.id);
                const qSum = items.reduce((a, b) => a + Number(b.question_count || 0), 0);
                return `
                  <button data-sys="${sys.id}" class="ex-lvl1-card text-left p-6 rounded-[24px] glass-card glass-card-interactive hairline-border flex flex-col justify-between gap-4">
                    <div class="space-y-2.5">
                      <div class="flex items-center justify-between gap-2">
                        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold border ${sys.accent}">${escapeHtml(sys.badge)}</span>
                        <span class="font-mono text-xs text-theme-muted">${items.length} bộ đề · ${qSum.toLocaleString('vi-VN')} câu</span>
                      </div>
                      <h3 class="text-lg font-bold text-theme-primary">${escapeHtml(sys.title)}</h3>
                      <p class="text-xs text-theme-muted leading-relaxed">${escapeHtml(sys.desc)}</p>
                    </div>
                    <div class="flex items-center justify-between pt-3 border-t border-[var(--border-glass)] text-xs font-semibold text-blue-600">
                      <span>Mở danh sách Bộ đề &amp; Kỹ năng</span>
                      <span>→</span>
                    </div>
                  </button>
                `;
              }).join('')}
            </div>
          </div>

          ${(examCefr || examSearch) ? `
            <div class="space-y-3">
              <div class="flex items-center justify-between">
                <h2 class="text-base font-bold text-theme-primary">Đề thi phù hợp bộ lọc (${allLoadedExams.length})</h2>
              </div>
              <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                ${allLoadedExams.slice(0, 18).map(renderExamCard).join('') || '<div class="col-span-full glass-card p-6 text-center text-sm text-theme-muted">Không có đề thi phù hợp trình độ/từ khóa này.</div>'}
              </div>
            </div>
          ` : ''}
        `;

        stage.querySelectorAll('.ex-lvl1-card').forEach((btn) => {
          btn.addEventListener('click', () => {
            window.OmniSFX?.play('click');
            renderExamsLobby(btn.dataset.sys);
          });
        });
        stage.querySelectorAll('.ex-start-btn').forEach((btn) => {
          btn.addEventListener('click', () => {
            window.OmniSFX?.play('click');
            openExamSimulator(Number(btn.dataset.id));
          });
        });
        document.getElementById('ex-quick-drill-btn')?.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          window.OmniAnalytics?.openWeakTopicDrill?.('T/F/NG Logic');
        });
        document.getElementById('ex-start-4skill-btn')?.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          openPlacement4SkillExam();
        });
        renderLucide();
        return;
      }

      // LEVEL 2: PROGRESSIVE 2-STEP FLOW (STEP 1: TEST VOLUMES -> STEP 2: PARTS INSIDE CHOSEN VOLUME)
      const sysMeta = SYSTEMS.find((s) => s.id === currentExamType) || SYSTEMS[0];
      const sysExams = allLoadedExams.filter((e) => String(e.exam_type).toUpperCase() === currentExamType);
      const distinctVolumes = Array.from(new Set(sysExams.map((e) => e.volume || `${sysMeta.title} Practice`).filter(Boolean)));
      const showVolumeGridFirst = activeVolumeFilter === 'all' && !examSearch && distinctVolumes.length >= 1;

      if (showVolumeGridFirst) {
        const groupedVols = distinctVolumes.map((vol) => {
          const items = sysExams.filter((e) => (e.volume || `${sysMeta.title} Practice`) === vol);
          const skills = Array.from(new Set(items.map((e) => e.skill || e.part).filter(Boolean)));
          const totQ = items.reduce((a, b) => a + Number(b.question_count || 0), 0);
          return { vol, items, skills, totQ };
        });

        stage.innerHTML = `
          <div class="glass-card p-6 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex items-center gap-2 text-xs font-mono">
                <button id="ex-back-lvl1" class="px-3 py-1.5 rounded-full surface-subtle font-bold text-theme-primary hover:border-carbon">
                  ← Tất cả Hệ thống
                </button>
                <span class="text-theme-muted">/</span>
                <span class="px-2.5 py-1 rounded-full bg-carbon text-white font-semibold">${escapeHtml(sysMeta.title)}</span>
              </div>
              <button id="ex-quick-drill-btn" class="px-3 py-1.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold hover:bg-rose-100 whitespace-nowrap">
                🎯 Luyện Bẫy &amp; Điểm yếu
              </button>
            </div>
            <div>
              <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted">Bước 1 / Chọn Bộ Đề (${distinctVolumes.length} bộ đề chuẩn)</div>
              <h2 class="text-xl font-bold text-theme-primary mt-0.5">${escapeHtml(sysMeta.title)} — Chọn Bộ đề trước khi vào Part</h2>
              ${sysMeta.officialSample ? `<a href="${sysMeta.officialSample}" target="_blank" rel="noopener" class="text-sm text-indigo-600 underline">Đề mẫu chính thức ↗</a>` : ''}
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            ${groupedVols.map((g) => `
              <div class="glass-card glass-card-interactive p-5 flex flex-col justify-between gap-4 border border-[var(--border-glass)]">
                <div class="space-y-2">
                  <div class="flex items-center justify-between gap-2">
                    <span class="px-2.5 py-0.5 rounded-full bg-indigo-500/12 text-indigo-600 font-mono text-[11px] font-bold">${g.items.length} Phần thi</span>
                    <span class="font-mono text-xs text-theme-muted">${g.totQ} câu hỏi</span>
                  </div>
                  <h3 class="text-base font-extrabold text-theme-primary leading-snug">${escapeHtml(g.vol)}</h3>
                  <div class="flex flex-wrap gap-1">
                    ${g.skills.slice(0, 4).map((sk) => `<span class="px-2 py-0.5 rounded-md surface-subtle text-[10px] font-mono text-theme-secondary">${escapeHtml(sk)}</span>`).join('')}
                  </div>
                </div>
                <div class="flex items-center gap-2 pt-2 border-t border-[var(--border-glass)]">
                  <button type="button" class="ex-open-vol-btn btn-primary-gradient flex-1 py-2 text-xs font-bold" data-vol="${escapeHtml(g.vol)}">
                    Mở bộ đề &amp; chọn Part →
                  </button>
                  <button type="button" class="ex-fast-vol-full px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary hover:border-carbon" data-vol="${escapeHtml(g.vol)}">
                    Luyện cả bộ
                  </button>
                </div>
              </div>
            `).join('') || '<div class="col-span-full glass-card p-8 text-center text-sm text-theme-muted">Chưa có bộ đề nào.</div>'}
          </div>
        `;

        document.getElementById('ex-back-lvl1')?.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          currentExamType = '';
          renderExamsLobby();
        });
        if (currentExamType === 'IELTS') {
          const writing = sysExams.filter(ex => ex.renderer === 'ielts_writing_pair');
          const section = document.createElement('section');
          section.className = 'ielts-writing-library';
          section.innerHTML = `<h2 class="text-xl font-bold text-theme-primary">IELTS Writing</h2><p class="text-xs text-theme-muted mb-2">Đề luyện độc lập · 2 Tasks · 60 phút · Luyện riêng từng Task</p>${['academic','general-training'].map(variant => {
            const forms = writing.filter(ex => (ex.variant || ex.exam_variant) === variant || (!(ex.variant || ex.exam_variant) && ex.title.includes(variant === 'academic' ? 'Academic' : 'General Training')));
            return forms.length ? `<h3>${variant === 'academic' ? 'Academic' : 'General Training'} <small>(${forms.length} bài)</small></h3><div class="aptis-library-grid">${forms.map(ex=>
              `<button type="button" class="glass-card ielts-writing-card" data-writing-variant="${Number(ex.id)}"><strong>${escapeHtml(ex.title)}</strong><span>2 Tasks · 60 phút</span><span>Mở bài luyện →</span></button>`).join('')}</div>` : '';
          }).join('')}`;
          stage.prepend(section);
          section.querySelectorAll('[data-writing-variant]').forEach(button => button.onclick = () => openExamSimulator(Number(button.dataset.writingVariant)));
        }
        if (currentExamType === 'TOEIC') {
          const sw = sysExams.filter(ex => ['toeic_speaking_11', 'toeic_writing_8', 'toeic_writing_fields', 'recorded_productive_practice'].includes(ex.renderer));
          if (sw.length) {
            const section = document.createElement('section');
            section.innerHTML = `<h2 class="text-base font-bold text-theme-primary mb-2">TOEIC Speaking &amp; Writing (11 Speaking · 8 Writing)</h2><div class="aptis-library-grid">${sw.map(ex=>
              `<button class="glass-card p-4 text-left space-y-1" data-toeic-sw="${ex.id}"><div class="text-[11px] font-mono text-emerald-600">${escapeHtml(ex.part || ex.skill)}</div><strong>${escapeHtml(ex.title)}</strong><div class="text-xs text-theme-muted">${Number(ex.official_q_count || ex.question_count)} nhiệm vụ · ${Number(ex.duration_mins)} phút</div></button>`).join('')}</div>`;
            stage.prepend(section);
            section.querySelectorAll('[data-toeic-sw]').forEach(button => button.onclick = () => openExamSimulator(Number(button.dataset.toeicSw)));
          }
        }
        stage.querySelectorAll('.ex-open-vol-btn').forEach((btn) => {
          btn.addEventListener('click', () => {
            window.OmniSFX?.play('click');
            activeVolumeFilter = btn.dataset.vol || 'all';
            activePartFilter = 'all';
            selectedMergeIds.clear();
            renderExamsLobbyStage();
          });
        });
        stage.querySelectorAll('.ex-fast-vol-full').forEach((btn) => {
          btn.addEventListener('click', () => {
            window.OmniSFX?.play('click');
            const v = btn.dataset.vol;
            const ids = sysExams.filter((e) => (e.volume || `${sysMeta.title} Practice`) === v).map((e) => Number(e.id));
            if (ids.length) openMergedExamSimulator(ids);
          });
        });
        document.getElementById('ex-quick-drill-btn')?.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          window.OmniAnalytics?.openWeakTopicDrill?.('T/F/NG Logic');
        });
        renderLucide();
        return;
      }

      // STEP 2: PARTS INSIDE CHOSEN VOLUME
      const volScopedExams = activeVolumeFilter === 'all'
        ? sysExams
        : sysExams.filter((e) => (e.volume || `${sysMeta.title} Practice`) === activeVolumeFilter);
      const parts = ['all', ...Array.from(new Set(volScopedExams.map((e) => e.part || e.skill).filter(Boolean)))];

      const filtered = volScopedExams.filter((e) => {
        const partVal = e.part || e.skill || '';
        return activePartFilter === 'all' || partVal === activePartFilter;
      });

      stage.innerHTML = `
        <div class="glass-card p-6 space-y-4">
          <!-- Breadcrumb -->
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex flex-wrap items-center gap-2 text-xs font-mono">
              <button id="ex-back-lvl1" class="px-3 py-1.5 rounded-full surface-subtle font-bold text-theme-primary hover:border-carbon">
                ← Tất cả Hệ thống
              </button>
              <button id="ex-back-vol" class="px-3 py-1.5 rounded-full bg-indigo-500/12 text-indigo-600 border border-indigo-500/30 font-bold hover:bg-indigo-500/20">
                ← Chọn Bộ đề khác
              </button>
              <span class="px-2.5 py-1 rounded-full bg-carbon text-white font-semibold">${escapeHtml(activeVolumeFilter === 'all' ? sysMeta.title : activeVolumeFilter)}</span>
            </div>
            <button id="ex-quick-drill-btn" class="px-3 py-1.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold hover:bg-rose-100 whitespace-nowrap">
              🎯 Luyện Bẫy &amp; Điểm yếu
            </button>
          </div>

          <div>
            <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted">Bước 2 / Chọn Phần thi (Part) trong Bộ đề này</div>
            <h2 class="text-xl font-bold text-theme-primary mt-0.5">${escapeHtml(activeVolumeFilter === 'all' ? sysMeta.title : activeVolumeFilter)} (${filtered.length} phần thi)</h2>
            ${sysMeta.officialSample ? `<a href="${sysMeta.officialSample}" target="_blank" rel="noopener" class="text-sm text-indigo-600 underline">Đề mẫu chính thức ↗</a>` : ''}
          </div>

          <!-- Specific Skill / Part Filter Row (scoped strictly to chosen Volume) -->
          <div class="space-y-1.5">
            <div class="text-[11px] font-mono uppercase text-theme-muted">Phần thi trong bộ đề:</div>
            <div class="flex flex-wrap gap-1.5">
              ${parts.map((pt) => `
                <button class="ex-part-pill pill-tab ${activePartFilter === pt ? 'active' : ''}" data-part="${escapeHtml(pt)}">${pt === 'all' ? 'Tất cả phần thi' : escapeHtml(pt)}</button>
              `).join('')}
            </div>
          </div>

          <!-- Multi-Part Selector / Full Exam Bar -->
          <div class="pt-3 border-t border-[var(--border-glass)] flex flex-wrap items-center justify-between gap-2.5">
            <div class="flex flex-wrap items-center gap-2">
              <button id="ex-preset-single" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-semibold text-theme-primary hover:border-carbon">
                1. Làm lẻ 1 Part
              </button>
              <button id="ex-preset-merged" class="px-4 py-1.5 rounded-full bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45" ${selectedMergeIds.size ? '' : 'disabled'}>
                2. Gộp nhiều Part (<span id="ex-merge-stats">${selectedMergeIds.size} phần</span>) →
              </button>
              <button id="ex-preset-full" class="px-4 py-1.5 rounded-full bg-carbon text-white text-xs font-semibold hover:bg-black/85">
                3. Luyện cả bộ
              </button>
              ${currentExamType === 'IELTS' ? `
                <div class="inline-flex items-center p-0.5 rounded-full surface-subtle hairline-border text-xs font-semibold">
                  <button type="button" class="ex-ielts-mode-btn px-3 py-1 rounded-full ${ieltsMode === 'practice' ? 'bg-indigo-600 text-white' : 'text-theme-muted'}" data-mode="practice">🎯 IELTS Practice</button>
                  <button type="button" class="ex-ielts-mode-btn px-3 py-1 rounded-full ${ieltsMode === 'inspera' ? 'bg-slate-900 text-white' : 'text-theme-muted'}" data-mode="inspera">🖥️ Mô phỏng CBT</button>
                </div>
              ` : ''}
              <label class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full surface-subtle hairline-border text-xs font-semibold text-theme-primary cursor-pointer" title="Đảo ngẫu nhiên thứ tự câu hỏi & đáp án">
                <input id="ex-shuffle-chk" type="checkbox" ${shuffleMode ? 'checked' : ''} class="accent-indigo-600" />
                <span>🔀 Xáo trộn đề</span>
              </label>
              <select id="ex-limit-sel" class="studio-input px-2.5 py-1.5 text-xs font-mono" title="Chọn số câu muốn luyện">
                <option value="0" ${questionLimit === 0 ? 'selected' : ''}>Full đề</option>
                <option value="10" ${questionLimit === 10 ? 'selected' : ''}>10 câu</option>
                <option value="20" ${questionLimit === 20 ? 'selected' : ''}>20 câu</option>
                <option value="50" ${questionLimit === 50 ? 'selected' : ''}>50 câu</option>
              </select>
            </div>
            <div id="ex-merge-summary" class="font-mono text-[11px] text-theme-muted">
              Tick ô [✓] trên từng Part để tự ghép đề hoặc chọn Luyện cả bộ
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          ${filtered.map(renderExamCard).join('') || '<div class="col-span-full glass-card p-8 text-center text-sm text-theme-muted">Không có đề phù hợp bộ lọc này.</div>'}
        </div>
      `;

      const updateMergeBar = () => {
        const picked = sysExams.filter((e) => selectedMergeIds.has(Number(e.id)));
        const totQ = picked.reduce((a, b) => a + Number(b.question_count || 0), 0);
        const totM = picked.reduce((a, b) => a + Number(b.duration_mins || 15), 0);
        const btn = document.getElementById('ex-preset-merged');
        const stats = document.getElementById('ex-merge-stats');
        const sum = document.getElementById('ex-merge-summary');
        if (btn) btn.disabled = picked.length === 0;
        if (stats) stats.textContent = picked.length ? `${picked.length} phần · ${totQ} câu · ${totM}p` : '0 phần';
        if (sum) {
          sum.textContent = picked.length
            ? `Đã chọn ${picked.length} phần (${totQ} câu hỏi · ${totM} phút) — Bấm nút Gộp để vào phòng thi`
            : 'Tick ô [✓] trên từng Part để tự ghép đề hoặc chọn Luyện cả bộ';
        }
      };
      updateMergeBar();

      stage.querySelectorAll('.ex-merge-chk').forEach((chk) => {
        chk.addEventListener('change', () => {
          const eid = Number(chk.dataset.id);
          if (chk.checked) selectedMergeIds.add(eid);
          else selectedMergeIds.delete(eid);
          chk.closest('.glass-card')?.classList.toggle('ring-2', chk.checked);
          chk.closest('.glass-card')?.classList.toggle('ring-indigo-500/45', chk.checked);
          updateMergeBar();
        });
      });

      document.getElementById('ex-shuffle-chk')?.addEventListener('change', (e) => {
        shuffleMode = Boolean(e.target.checked);
      });
      stage.querySelectorAll('.ex-ielts-mode-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          ieltsMode = btn.dataset.mode === 'inspera' ? 'inspera' : 'practice';
          renderExamsLobbyStage();
        });
      });
      document.getElementById('ex-limit-sel')?.addEventListener('change', (e) => {
        questionLimit = Number(e.target.value) || 0;
      });

      document.getElementById('ex-preset-single')?.addEventListener('click', () => {
        selectedMergeIds.clear();
        stage.querySelectorAll('.ex-merge-chk').forEach((c) => {
          c.checked = false;
          c.closest('.glass-card')?.classList.remove('ring-2', 'ring-indigo-500/45');
        });
        updateMergeBar();
        toast('Đã chuyển sang Làm lẻ 1 Part — bấm "Làm lẻ Part →" trên bất kỳ thẻ nào!', 'info');
      });

      document.getElementById('ex-preset-merged')?.addEventListener('click', () => {
        if (!selectedMergeIds.size) return;
        window.OmniSFX?.play('click');
        openMergedExamSimulator(Array.from(selectedMergeIds), false);
      });

      document.getElementById('ex-preset-full')?.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        const fullIds = volScopedExams.map((e) => Number(e.id));
        if (!fullIds.length) return toast('Không tìm thấy bộ đề Full chuẩn giờ cho hệ thống này.', 'warning');
        openMergedExamSimulator(fullIds);
      });

      document.getElementById('ex-back-lvl1')?.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        currentExamType = '';
        renderExamsLobby();
      });
      document.getElementById('ex-back-vol')?.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        activeVolumeFilter = 'all';
        activePartFilter = 'all';
        selectedMergeIds.clear();
        renderExamsLobbyStage();
      });

      stage.querySelectorAll('.ex-part-pill').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          activePartFilter = btn.dataset.part;
          renderExamsLobbyStage();
        });
      });

      stage.querySelectorAll('.ex-start-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          openExamSimulator(Number(btn.dataset.id));
        });
      });

      document.getElementById('ex-quick-drill-btn')?.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        window.OmniAnalytics?.openWeakTopicDrill?.('T/F/NG Logic');
      });

      renderLucide();
    } catch (err) {
      stage.innerHTML = `<div class="glass-card p-6 text-rose-500 text-sm">Lỗi tải danh sách đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function renderExamsLobby(examType = null) {
    if (hasActiveLockedSession()) {
      await resumeLockedSession();
      return;
    }
    if (examType !== null) {
      const up = String(examType).toUpperCase();
      currentExamType = up === 'ALL' ? '' : up;
      activeVolumeFilter = 'all';
      activePartFilter = 'all';
      selectedMergeIds.clear();
    }
    if (loadedFilterScope !== filterKey()) {
      loadedFilterScope = filterKey();
      const persisted = extraFilters();
      examCefrOverridden = Object.hasOwn(persisted, 'cefr') || !!persisted.unclassified;
      examCefr = persisted.cefr || '';
      examSearch = persisted.search || '';
    }
    if (!examCefrOverridden) {
      examCefr = window.OmniState?.globalCefr || '';
    }
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    container.innerHTML = `
      ${window.OmniUI.renderGlassCefrFilterBar({
        id: 'ex-glass-filter',
        activeCefr: examCefr,
        searchValue: examSearch,
        searchPlaceholder: 'Tìm đề IELTS, TOEIC, Aptis, THPTQG...',
        totalLabel: 'Đang tải...',
      })}
      <fieldset class="exam-library-filters"><legend>Lọc bài luyện</legend>
        <label>Hệ thống <select data-filter="exam_type"><option value="">Tất cả</option><option value="APTIS">Aptis ESOL</option><option value="IELTS">IELTS</option><option value="TOEIC">TOEIC</option><option value="CAMBRIDGE">Cambridge English</option><option value="SCHOOL">THPTQG / K12</option></select></label>
        <label>Biến thể <select data-filter="exam_variant"><option value="">Tất cả</option><option value="academic">IELTS Academic</option><option value="general-training">IELTS General Training</option><option value="a2-key">Cambridge A2 Key</option><option value="a2-key-for-schools">Cambridge A2 Key for Schools</option></select></label>
        <label>Kỹ năng <select data-filter="skill"><option value="">Tất cả</option><option value="grammar_vocab">Ngữ pháp và từ vựng</option><option value="listening">Nghe</option><option value="reading">Đọc</option><option value="reading_writing">Đọc &amp; Viết</option><option value="writing">Viết</option><option value="speaking">Nói</option></select></label>
        <label>Tư liệu <select data-filter="media"><option value="">Tất cả</option><option value="audio">Có Audio</option><option value="image">Có Ảnh / Biểu đồ</option></select></label>
        <label>Trạng thái <select data-filter="status"><option value="">Tất cả</option><option value="unattempted">Chưa làm</option><option value="attempted">Đã làm</option></select></label>
        <label>Thời lượng <select data-filter="max_minutes"><option value="">Tất cả</option><option value="15">Tối đa 15 phút</option><option value="30">Tối đa 30 phút</option><option value="60">Tối đa 60 phút</option></select></label>
        <label>Sắp xếp <select data-filter="sort"><option value="id">Mặc định</option><option value="duration">Thời lượng</option><option value="title">Tên bài</option></select></label>
        <label><input type="checkbox" data-filter="unclassified"> Chưa có phân loại CEFR</label>
        <button class="pill-tab" data-reset-filters>Xóa bộ lọc</button>
      </fieldset>
      <div id="ex-lobby-stage" class="space-y-6"></div>
    `;

    filterPage = 1;
    const storedFilters = extraFilters();
    container.querySelectorAll('[data-filter]').forEach(input => {
      const key = input.dataset.filter;
      if (input.type === 'checkbox') input.checked = !!storedFilters[key];
      else if (storedFilters[key]) input.value = storedFilters[key];
      input.onchange = () => {
        filterPage = 1;
        const values = extraFilters();
        values[key] = input.type === 'checkbox' ? input.checked : input.value;
        localStorage.setItem(filterKey(), JSON.stringify(values));
        if (key === 'unclassified' && input.checked) {
          examCefr = ''; examCefrOverridden = true; renderExamsLobby(); return;
        }
        renderExamsLobbyStage();
      };
    });
    container.querySelector('[data-reset-filters]').onclick = () => {
      localStorage.removeItem(filterKey());
      examCefr = ''; examCefrOverridden = true; examSearch = '';
      renderExamsLobby();
    };
    window.OmniUI.bindGlassCefrFilterBar(container, {
      onCefrChange: (lvl) => {
        const filters = extraFilters(); delete filters.unclassified; filters.cefr = lvl;
        localStorage.setItem(filterKey(), JSON.stringify(filters));
        container.querySelector('[data-filter=unclassified]').checked = false;
        filterPage = 1;
        examCefr = lvl;
        examCefrOverridden = true;
        renderExamsLobbyStage();
      },
      onSearchChange: (q) => {
        filterPage = 1;
        examSearch = q;
        localStorage.setItem(filterKey(), JSON.stringify({...extraFilters(),search:q}));
        renderExamsLobbyStage();
      },
    });

    await renderExamsLobbyStage();
    const pending = readPendingComponents();
    if (pending.length) {
      const button = document.createElement('button');
      button.className = 'btn-primary-gradient px-5 py-2';
      button.textContent = 'Tiếp tục hợp phần đã chọn →';
      button.onclick = () => openMergedExamSimulator(pending);
      container.prepend(button);
    }
  }

  function latestMock() {
    const key = getExamSessionKey() + ':mock:';
    try { return JSON.parse(localStorage.getItem(key + localStorage.getItem(key + 'latest'))); }
    catch (_) { return null; }
  }

  function saveMock(mock) {
    const key = getExamSessionKey() + ':mock:';
    localStorage.setItem(key + mock.id, JSON.stringify(mock));
    localStorage.setItem(key + 'latest', mock.id);
  }

  function mockReport(mock) {
    const box = document.createElement('section');
    box.className = 'glass-card'; box.dataset.mockReport = mock.id;
    const title = document.createElement('h3');
    title.textContent = 'Bài luyện Aptis · ' + mock.results.length + '/5 hợp phần đã nộp';
    box.append(title);
    for (const result of mock.results) {
      const row = document.createElement('p');
      const detail = result.status === 'raw' ? result.raw + '/' + result.max + ' điểm thô'
        : result.status === 'unanswered' ? 'Chưa có câu trả lời' : 'Chờ chấm';
      row.textContent = result.label + ' · ' + detail;
      box.append(row);
    }
    return box;
  }

  function readPendingComponents() {
    try {
      const ids = JSON.parse(localStorage.getItem(getExamSessionKey() + ':next') || '[]');
      return Array.isArray(ids) ? ids.filter(Number.isInteger) : [];
    } catch (_) { return []; }
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    const filters = extraFilters(); delete filters.cefr; delete filters.unclassified;
    localStorage.setItem(filterKey(), JSON.stringify(filters));
    examCefr = e?.detail?.cefr || '';
    examCefrOverridden = false;
    if (window.OmniState?.activeView === 'exams') {
      renderExamsLobby();
    }
  });

  async function openExamSimulator(examId) {
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    lastAiEval = null;
    container.innerHTML = `<div class="luxury-card p-6 text-sm text-theme-muted">Đang nạp quy chế phòng thi &amp; cấu trúc đề chuẩn...</div>`;

    try {
      const res = await window.OmniAPI.get(`/api/exams/${examId}`);
      renderPreExamBriefing(applyShuffleAndLimit(res.exam || res));
    } catch (err) {
      container.innerHTML = `<div class="luxury-card p-6 text-rose-500 text-sm">Lỗi mở đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function openMergedExamSimulator(examIds, isFullMock = false, mock = null) {
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    lastAiEval = null;
    container.innerHTML = `<div class="luxury-card p-6 text-sm text-theme-muted">Đang ghép các phần thi &amp; nạp quy chế hội đồng...</div>`;

    try {
      const res = await window.OmniAPI.post('/api/exams/merged', { exam_ids: examIds, is_full_mock: isFullMock });
      if (mock) {
        (res.exam || res).mockId = mock.id;
        saveMock(mock);
      }
      renderPreExamBriefing(applyShuffleAndLimit(res.exam || res));
    } catch (err) {
      container.innerHTML = `<div class="luxury-card p-6 text-rose-500 text-sm">Lỗi ghép đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderPreExamBriefing(exam) {
    const container = document.getElementById('view-exams');
    if (!container || !exam) return;
    const questions = parseJsonSafe(exam.questions || exam.questions_json, []);
    const et = String(exam.exam_type || 'IELTS').toUpperCase();
    const u = window.OmniVault?.getAuthUser?.();
    const candidateName = u?.display_name || u?.username || 'Thí sinh Tự do';

    const COUNCIL_INFO = {
      IELTS: {
        council: 'Luyện thi IELTS trên Zopalish',
        rules: [
          'Không rời khỏi màn hình thi hay mở tab tra cứu từ điển ngoài hệ thống trong giờ làm bài.',
          'Với Reading: hỗ trợ bôi đen hoặc chuột phải để Tô vàng (Highlight) & Ghi chú nhanh.',
          'Với Listening: Audio chuẩn phát theo đúng trình tự; kiểm tra kỹ chính tả trước khi nộp.',
          'Trợ lý AI LUMIX tự động chuyển sang Chế độ Giám thị Nghiêm ngặt — tuyệt đối không nhắc bài.',
        ],
      },
      TOEIC: {
        council: 'Luyện thi TOEIC trên Zopalish',
        rules: [
          'Quy chế IIG bắt buộc: Part 1 (Mô tả tranh) & Part 2 (Hỏi-Đáp) ẩn toàn bộ câu chữ trên màn hình.',
          'Mỗi đoạn audio Part 3 & Part 4 phản ánh chuẩn tốc độ thi thật (100 câu Nghe / 100 câu Đọc).',
          'Không chụp ảnh màn hình hoặc sử dụng tài liệu ngoài; hệ thống sẽ tự khóa đáp án khi hết giờ.',
        ],
      },
      APTIS: {
        council: 'Bài luyện Aptis ESOL General của Zopalish',
        rules: [
          'Cấu trúc 5 hợp phần: Grammar & Vocabulary, Reading, Listening, Writing, Speaking.',
          'Sử dụng bảng điều hướng câu hỏi (Question Palette) bên dưới để gắn cờ xem lại câu chưa chắc chắn.',
          'Kết quả luyện tập hiển thị số câu đúng hoặc trạng thái chờ chấm.',
        ],
      },
      CAMBRIDGE: {
        council: 'Luyện thi Cambridge English (Revised 2020+ Format)',
        rules: [
          'Reading & Writing A2 Key gồm đầy đủ 7 phần: Parts 1–5 trắc nghiệm & điền từ, Parts 6–7 viết tin nhắn và truyện tranh.',
          'Phần Speaking là mô phỏng cá nhân (kỳ thi thật có thêm thí sinh cặp và giám khảo).',
          'Điểm số khách quan hiển thị theo số câu đúng; không tự suy diễn chứng chỉ chính thức.',
        ],
      },
      SCHOOL: {
        council: 'Zopalish · Luyện tập tiếng Anh phổ thông',
        rules: [
          'Thời gian và dạng câu hỏi phụ thuộc bài luyện đã chọn. Không mặc định đây là cấu trúc đề thi chính thức.',
          'Thí sinh làm bài độc lập; sau khi nộp sẽ có giải thích chi tiết từng câu bằng tiếng Việt.',
        ],
      },
    };
    const productive = ['toeic_writing_fields', 'recorded_productive_practice'].includes(exam.content?.renderer);
    const isWritingPair = exam.content?.renderer === 'ielts_writing_pair';
    const info = (productive || exam.content?.practice_only) ? {
      council: 'Zopalish · Luyện tập độc lập',
      rules: [
        'Đề tự biên soạn theo nhóm nhiệm vụ của kỳ thi, không phải đề chính thức.',
        'Bài nói ghi âm được lưu trên thiết bị; bài khách quan chỉ có điểm thô. Không quy đổi điểm thi chính thức.',
        'Đồng hồ luyện tập và thời gian từng câu không thay thế quy trình thi thật.',
      ],
    } : isWritingPair ? {
      council: 'Zopalish · Bài luyện viết độc lập',
      rules: [
        'Làm hai bài trong 60 phút. Bạn có thể chuyển giữa hai bài.',
        'Task 1: ít nhất 150 từ. Task 2: ít nhất 250 từ. Task 2 có trọng số gấp đôi trong bài thi IELTS.',
        'Bản nháp được lưu trên trình duyệt. Khi nộp, kết quả hiển thị chờ chấm.',
        'Có thể chọn luyện riêng một Task không giới hạn thời gian. Đây là đề tự biên soạn, không phải đề thi chính thức.',
      ],
    } : COUNCIL_INFO[et] || COUNCIL_INFO.IELTS;
    const selectableParts = productive ? [...new Set(questions.map(q => String(q.number)))] : isWritingPair ? ['1', '2'] : exam.content?.renderer === 'aptis_core_groups' ? ['Grammar', 'Vocabulary'] :
      ['aptis_writing_fields', 'aptis_reading_parts', 'aptis_listening_component', 'aptis_recorded_speaking'].includes(exam.content?.renderer) ? ['1', '2', '3', '4'] : [];
    const needsAudio = /listening|speaking|mixed/i.test(exam.skill);

    container.innerHTML = `
      <div class="max-w-3xl mx-auto space-y-5">
        <div class="luxury-card p-6 sm:p-8 space-y-6">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5">
              <span class="px-3 py-1 rounded-full bg-carbon text-white text-xs font-bold tracking-wide">${escapeHtml(et)}</span>
              <span class="text-xs font-mono text-indigo-600 font-semibold">${escapeHtml(skillLabel(exam))} • ${exam.duration_mins || 20} phút</span>
            </div>
            <button id="brief-back-btn" class="px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-muted hover:text-theme-primary">← Quay lại chọn đề</button>
          </div>

          <div class="space-y-1">
            <div class="text-xs font-bold uppercase tracking-wider text-indigo-600">${escapeHtml(info.council)}</div>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">${escapeHtml(exam.title)}</h1>
            <p class="text-xs text-theme-muted">Thí sinh: <strong class="text-theme-primary">${escapeHtml(candidateName)}</strong> • Số lượng: <strong>${(exam.content?.renderer === 'aptis_reading_parts' ? 29 : questions.length) || 'Bài tự luận/nói'}</strong></p>
          </div>

          ${(et === 'APTIS' || isWritingPair || productive) && !exam.mockId && !exam.remaining_components?.length ? `
            <label>Chế độ làm bài
              <select id="brief-mode" class="studio-input">
                <option value="timed">${productive ? 'Luyện có giới hạn thời gian' : 'Thi thử · giới hạn thời gian'}</option>
                <option value="practice">Luyện tập · không giới hạn thời gian</option>
              </select>
            </label>` : ''}
          ${selectableParts.length && !exam.mockId && !exam.remaining_components?.length ? `
            <label class="block text-sm font-semibold">Phạm vi luyện tập
              <select id="brief-part" disabled class="studio-input p-2">
                <option value="">Toàn bộ hợp phần</option>
                ${selectableParts.map(p => `<option value="${p}">${/^\d+$/.test(p) ? (isWritingPair ? 'Task ' : 'Part ') : ''}${p}</option>`).join('')}
              </select>
              <small>Chọn chế độ luyện tập để làm riêng từng phần.</small>
            </label>` : ''}
          <!-- Step 1: Council Rules -->
          <div class="p-4 sm:p-5 rounded-2xl bg-[var(--bg-subtle)] hairline-border space-y-2.5">
            <div class="text-xs font-bold uppercase tracking-wider text-theme-primary flex items-center gap-1.5">
              <span class="w-5 h-5 rounded-full bg-carbon text-white inline-flex items-center justify-center text-[10px]">1</span>
              <span>Xác Nhận Thông Tin &amp; Quy Chế Phòng Thi</span>
            </div>
            <ul class="space-y-1.5 text-xs sm:text-sm text-theme-secondary list-disc pl-5 leading-relaxed">
              ${info.rules.map((r) => `<li>${escapeHtml(r)}</li>`).join('')}
            </ul>
          </div>

          <!-- Step 2: Headset & Mic Check -->
          <div class="p-4 sm:p-5 rounded-2xl border border-cyan-500/30 bg-cyan-500/[0.05] space-y-3">
            <div class="text-xs font-bold uppercase tracking-wider text-cyan-700 flex items-center gap-1.5">
              <span class="w-5 h-5 rounded-full bg-cyan-600 text-white inline-flex items-center justify-center text-[10px]">2</span>
              <span>${needsAudio ? 'Kiểm tra âm thanh' : 'Bắt đầu tính giờ'}</span>
            </div>
            <div class="${needsAudio ? 'flex flex-wrap items-center gap-2.5' : 'hidden'}">
              <button type="button" id="brief-sound-test-btn" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-semibold flex items-center gap-2 hover:opacity-90">
                <span>🔊 Phát âm thanh thử</span>
              </button>
              <button type="button" id="brief-mic-test-btn" class="px-4 py-2 rounded-full surface-subtle text-xs font-semibold text-theme-primary">
                🎤 Kiểm tra Micro
              </button>
              <span id="brief-media-status" class="text-xs text-theme-muted font-mono">Nhấn phát âm thanh để kiểm tra tai nghe.</span>
            </div>

            <div class="space-y-2 pt-2 border-t border-cyan-500/20">
              <label class="${needsAudio ? 'flex' : 'hidden'} items-center gap-2.5 text-xs sm:text-sm font-medium text-theme-primary cursor-pointer">
                <input id="brief-chk-audio" type="checkbox" class="w-4 h-4 accent-indigo-600 cursor-pointer" />
                <span>Tôi nghe rõ âm thanh tai nghe</span>
              </label>
              <label class="flex items-center gap-2.5 text-xs sm:text-sm font-medium text-theme-primary cursor-pointer">
                <input id="brief-chk-rules" type="checkbox" class="w-4 h-4 accent-indigo-600 cursor-pointer" />
                <span>Tôi đã đọc kỹ quy chế &amp; Bắt đầu làm bài</span>
              </label>
            </div>
          </div>

          <div class="flex items-center justify-end gap-3 pt-2">
            <button id="brief-start-exam-btn" type="button" disabled class="btn-primary-gradient px-6 py-3 text-sm opacity-45 cursor-not-allowed transition">
              Bắt đầu làm bài thi (Chế độ Toàn màn hình) →
            </button>
          </div>
        </div>
      </div>
    `;

    const chkA = document.getElementById('brief-chk-audio');
    const chkR = document.getElementById('brief-chk-rules');
    const startBtn = document.getElementById('brief-start-exam-btn');
    const syncStartReady = () => {
      const ok = Boolean((!needsAudio || chkA?.checked) && chkR?.checked);
      if (startBtn) {
        startBtn.disabled = !ok;
        startBtn.classList.toggle('opacity-45', !ok);
        startBtn.classList.toggle('cursor-not-allowed', !ok);
      }
    };
    chkA?.addEventListener('change', syncStartReady);
    chkR?.addEventListener('change', syncStartReady);

    document.getElementById('brief-back-btn')?.addEventListener('click', () => renderExamsLobby(currentExamType));

    document.getElementById('brief-sound-test-btn')?.addEventListener('click', () => {
      const st = document.getElementById('brief-media-status');
      if (st) st.textContent = 'Đang phát mẫu giọng Anh chuẩn...';
      window.OmniTTS?.playNeuralTts?.(
        'Welcome to your Zopalish practice session. Can you hear this sound check clearly?',
        'UK',
        '+0%',
        () => { if (st) st.textContent = '✓ Âm thanh ổn định! Hãy tích xác nhận bên dưới.'; },
        'Sound Check'
      );
    });

    bindMicrophoneCheck('brief-mic-test-btn');
    const mode = document.getElementById('brief-mode');
    const scope = document.getElementById('brief-part');
    if (mode && scope) mode.onchange = () => {
      scope.disabled = mode.value !== 'practice';
      if (scope.disabled) scope.value = '';
    };

    startBtn?.addEventListener('click', () => {
      if ((needsAudio && !chkA?.checked) || !chkR?.checked) return;
      try {
        document.documentElement.requestFullscreen?.().catch(() => {});
      } catch (_) {}
      exam.untimed = mode?.value === 'practice';
      const part = scope?.value;
      if (part) {
        exam.questions = exam.questions.filter(q => String(q.number ?? q.part) === part);
        exam.is_subset = true;
      }
      if (readPendingComponents()[0] === exam.id) localStorage.removeItem(getExamSessionKey() + ':next');
      renderExamSimulatorShell(exam);
    });

    renderLucide();
  }

  function collectExamAnswers(exam) {
    const answers = {};
    (exam.questions || []).forEach((q, idx) => {
      const id = String(q.id || `q${idx + 1}`);
      const name = `[name="cbt-q-${CSS.escape(id)}"]`;
      const field = document.querySelector(`input${name}:checked, input[type=text]${name}, select${name}, textarea${name}, input.cbt-ans-reorder[data-qid="${CSS.escape(id)}"]`);
      if (field) answers[id] = field.value;
    });
    return answers;
  }

  function bindExamAnswerAutoSave(exam) {
    const collectAndSave = () => {
      if (!window.isExamLocked) return;
      const answers = collectExamAnswers(exam);
      const wrVal = document.getElementById('wr-essay-input')?.value || '';
      const spkVal = document.getElementById('spk-transcript-input')?.value || '';
      saveExamSession({ answers, writing_notes: wrVal, speaking_notes: spkVal });
      if (activeAttemptId && window.OmniAPI?.put) {
        if (autosaveDebounceTimer) clearTimeout(autosaveDebounceTimer);
        const attIdSnapshot = activeAttemptId;
        autosaveDebounceTimer = setTimeout(() => {
          window.OmniAPI.put(`/api/exams/attempts/${encodeURIComponent(attIdSnapshot)}/autosave`, {
            answers,
            flagged: Array.from(document.querySelectorAll('.cbt-flag-btn[aria-pressed="true"]')).map((el) => String(el.dataset.qid || '')).filter(Boolean),
            notes: wrVal || spkVal || '',
            remaining_sec: remainingSec || 0,
          }).catch(() => {});
        }, 700);
      }
    };
    const shell = document.getElementById('cbt-shell');
    shell?.addEventListener('change', collectAndSave);
    shell?.addEventListener('input', collectAndSave);
  }

  function restoreSavedExamAnswers(exam, session) {
    if (!session) return;
    const saved = session.answers || {};
    (exam.questions || []).forEach((q, idx) => {
      const qid = String(q.id || `q${idx + 1}`);
      const val = saved[qid];
      if (val === undefined || val === '') return;
      const writingField = document.querySelector(`textarea[name="cbt-q-${CSS.escape(qid)}"]`);
      if (writingField) {
        writingField.value = val;
        writingField.dispatchEvent(new Event('input', { bubbles: true }));
      }
      const radios = document.querySelectorAll(`input[name="cbt-q-${CSS.escape(qid)}"]`);
      radios.forEach((r) => {
        if (String(r.value) === String(val)) r.checked = true;
      });
      const textIn = document.querySelector(`input[type="text"][name="cbt-q-${CSS.escape(qid)}"]`);
      if (textIn) textIn.value = String(val);
      const selIn = document.querySelector(`select[name="cbt-q-${CSS.escape(qid)}"]`);
      if (selIn) selIn.value = String(val);
      const reIn = document.querySelector(`input.cbt-ans-reorder[data-qid="${CSS.escape(qid)}"]`);
      if (reIn) {
        const list = document.querySelector(`.cbt-reorder-list[data-qid="${CSS.escape(qid)}"]`);
        const nodes = Array.from(list?.children || []);
        const order = String(val).split('|').map(text => {
          const index = nodes.findIndex(node => node.dataset.val === text);
          return index >= 0 ? nodes.splice(index, 1)[0] : null;
        });
        if (list && !nodes.length && order.every(Boolean)) {
          list.append(...order);
          reIn.value = String(val);
          reIn.dataset.touched = '1';
        }
      }
    });
    const wrIn = document.getElementById('wr-essay-input');
    if (wrIn && session.writing_notes) {
      wrIn.value = session.writing_notes;
      wrIn.dispatchEvent(new Event('input', { bubbles: true }));
    }
    const spkIn = document.getElementById('spk-transcript-input');
    if (spkIn && session.speaking_notes) spkIn.value = session.speaking_notes;
  }

  function showConfirmEndExam(onConfirm, submit = false) {
    const existing = document.getElementById('cbt-confirm-overlay');
    if (existing) existing.remove();
    const ov = document.createElement('div');
    ov.id = 'cbt-confirm-overlay';
    ov.className = 'fixed inset-0 z-[150] flex items-center justify-center p-4 modal-backdrop';
    ov.innerHTML = `
      <div class="auth-modal-card w-full max-w-sm p-6 rounded-3xl space-y-4 text-center">
        <div class="w-11 h-11 mx-auto rounded-full bg-rose-500/15 text-rose-600 flex items-center justify-center font-bold text-lg">⚠️</div>
        <h3 class="text-base font-bold text-theme-primary">${submit ? 'Nộp bài luyện tập?' : 'Kết thúc bài thi ngay bây giờ?'}</h3>
        <p class="text-xs text-theme-muted leading-relaxed">${submit ? 'Các câu trả lời hiện tại sẽ được lưu vào lịch sử làm bài.' : 'Nếu thoát mà chưa nộp, bản nháp này sẽ bị hủy.'}</p>
        <div class="flex items-center justify-center gap-2.5 pt-1">
          <button id="cbt-cfm-cancel" type="button" class="px-4 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-primary">Tiếp tục làm bài</button>
          <button id="cbt-cfm-ok" type="button" class="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold hover:bg-rose-700">${submit ? 'Nộp bài' : 'Thoát và hủy bản nháp'}</button>
        </div>
      </div>
    `;
    document.body.appendChild(ov);
    document.getElementById('cbt-cfm-cancel')?.addEventListener('click', () => ov.remove());
    document.getElementById('cbt-cfm-ok')?.addEventListener('click', () => {
      ov.remove();
      onConfirm();
    });
  }

  function renderExamSimulatorShell(exam, resumeSession = null) {
    const container = document.getElementById('view-exams');
    if (!container || !exam) return;

    activeExam = exam;
    toeicListeningMode = resumeSession?.toeicListeningMode === 'practice' ? 'practice' : 'strict';
    toeicStrictPlayedOnce = false;
    if (!currentExamType && exam.exam_type && String(exam.exam_type).toUpperCase() !== 'PLACEMENT') {
      currentExamType = String(exam.exam_type).toUpperCase();
    }
    const durationMins = Number(exam.duration_mins) || 20;
    if (resumeSession && Number.isFinite(Number(resumeSession.endTimestampMs))) {
      activeEndTimestampMs = Number(resumeSession.endTimestampMs);
      activeStartedAtMs = Number(resumeSession.startedAtMs) || Date.now();
    } else {
      activeStartedAtMs = Date.now();
      activeEndTimestampMs = exam.untimed ? 0 : activeStartedAtMs + durationMins * 60 * 1000;
    }
    remainingSec = Math.max(0, Math.ceil((activeEndTimestampMs - Date.now()) / 1000));
    elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));

    const skill = String(exam.skill || 'reading').toLowerCase();
    const content = parseJsonSafe(exam.content || exam.content_json, {});
    const questions = parseJsonSafe(exam.questions || exam.questions_json, []);
    activeExam.questions = questions;

    enterExamLockdown();
    if (resumeSession?.attempt_id) {
      activeAttemptId = String(resumeSession.attempt_id);
    } else if (!activeAttemptId) {
      activeAttemptId = '';
      window.OmniAPI?.post?.('/api/exams/attempts/start', {
        exam_id: Number(exam.id || 0),
        merged_exam_ids: Array.isArray(exam.merged_exam_ids) ? exam.merged_exam_ids : [],
        remaining_sec: remainingSec || (durationMins * 60),
      }).then((res) => {
        if (res?.attempt_id && activeExam === exam) {
          activeAttemptId = String(res.attempt_id);
          saveExamSession({ attempt_id: activeAttemptId });
        }
      }).catch(() => {});
    }
    saveExamSession({
      kind: 'standard',
      exam,
      attempt_id: activeAttemptId,
      startedAtMs: activeStartedAtMs,
      endTimestampMs: activeEndTimestampMs,
      answers: resumeSession?.answers || {},
      writing_notes: resumeSession?.writing_notes || '',
      speaking_notes: resumeSession?.speaking_notes || '',
    });

    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const isInspera = String(exam.exam_type || '').toUpperCase() === 'IELTS' && ieltsMode === 'inspera';
    const isToeicListening = String(exam.exam_type || '').toUpperCase() === 'TOEIC' && skill.includes('listening');

    container.innerHTML = `
      <div id="cbt-shell" class="space-y-3 ${highContrastCbt ? 'bg-white text-slate-900 p-4 rounded-2xl' : ''}">
        <div class="${isAptis ? 'aptis-bc-header rounded-2xl border' : 'glass-card'} ${isToeicListening ? 'p-2.5 sm:px-4' : 'p-3.5 sm:px-5'} flex flex-wrap items-center justify-between gap-2.5">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="px-2.5 py-1 rounded-full ${isAptis ? 'bg-white/15 text-white border border-white/25' : 'bg-rose-500/12 border border-rose-500/30 text-rose-700'} text-[11px] font-bold whitespace-nowrap shrink-0">
              ${isAptis ? 'Zopalish · Aptis General' : (isInspera ? '🖥️ Mô phỏng CBT' : '🔒 Phòng thi độc lập')}
            </span>
            <div class="min-w-0">
              <div class="text-xs font-mono ${isAptis ? 'text-purple-200' : 'text-indigo-400'} uppercase">${escapeHtml(exam.exam_type)} • ${escapeHtml(skillLabel(exam))}</div>
              <h2 class="text-sm sm:text-base font-extrabold ${isAptis ? 'text-white' : 'text-theme-primary'} truncate">${escapeHtml(exam.title)}</h2>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2 w-full sm:w-auto min-w-0">
            ${isAptis ? `
              <button id="aptis-av-check-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-xs font-bold text-white">
                🎤 Kiểm tra Mic &amp; Loa
              </button>
            ` : ''}
            <button id="cbt-reload-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl ${isAptis ? 'bg-white/10 text-white border border-white/20' : 'surface-subtle text-theme-secondary hover:text-theme-primary'} text-xs font-semibold" title="Tải lại ứng dụng — đồng hồ vẫn đếm tiếp không reset">
              ↻ Tải lại app
            </button>
            <button id="cbt-contrast-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl ${isAptis ? 'bg-white/10 text-white border border-white/20' : 'surface-subtle text-theme-secondary hover:text-theme-primary'} text-xs font-semibold" title="Chế độ phòng thi IDP/BC tương phản cao">
              Tương phản
            </button>
            <div class="px-2.5 sm:px-3 py-1.5 rounded-xl ${isAptis ? 'bg-white text-[#2E0E59]' : 'bg-amber-500/15 border border-amber-500/35 text-amber-600'} font-mono text-sm font-extrabold flex items-center gap-1.5">
              <i data-lucide="clock" class="w-4 h-4"></i>
              <span id="cbt-timer">${formatDuration(remainingSec)}</span>
            </div>
            <button id="cbt-end-early-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl ${isAptis ? 'bg-rose-500 text-white' : 'bg-rose-500/12 border border-rose-500/30 text-rose-700 hover:bg-rose-500/20'} text-xs font-bold">
              ${isAptis ? '→ Thoát' : 'Kết thúc'}
            </button>
            <button id="cbt-submit-btn" type="button" class="btn-primary-gradient px-3.5 sm:px-4 py-2 text-xs sm:text-sm font-bold whitespace-nowrap">
              Nộp bài thi
            </button>
          </div>
        </div>

        ${isToeicListening ? '<div id="toeic-listening-sticky-bar" class="sticky top-1 z-30"></div>' : ''}

        <div class="cbt-split-pane cbt-resizable" id="cbt-split-container">
          <div class="glass-card p-5 space-y-4 max-h-[70vh] overflow-y-auto" id="cbt-left-pane"></div>
          <div id="cbt-split-resizer" role="separator" tabindex="0" aria-label="Độ rộng khung bên trái" aria-orientation="vertical" aria-valuemin="28" aria-valuemax="72" aria-valuenow="50" class="cbt-split-resizer" title="Kéo ngang ↔ để điều chỉnh độ rộng">
            <div class="cbt-split-resizer-bar"></div>
          </div>
          <div class="glass-card p-5 space-y-4 max-h-[70vh] overflow-y-auto" id="cbt-right-pane"></div>
        </div>

        <div id="cbt-bottom-palette"></div>
        <div id="cbt-result-area" class="hidden"></div>
      </div>
    `;

    // Draggable split-bar handler (↔)
    const splitBox = document.getElementById('cbt-split-container');
    const resizer = document.getElementById('cbt-split-resizer');
    const lPane = document.getElementById('cbt-left-pane');
    if (splitBox && resizer && lPane) {
      const resize = width => {
        const pct = Math.min(72, Math.max(28, width));
        lPane.style.width = `${pct}%`;
        resizer.setAttribute('aria-valuenow', String(Math.round(pct)));
      };
      resize(resumeSession?.leftWidth ?? (isToeicListening ? 34 : 50));
      resizer.onpointerdown = ev => resizer.setPointerCapture(ev.pointerId);
      resizer.onpointermove = ev => {
        if (!resizer.hasPointerCapture(ev.pointerId)) return;
        const rect = splitBox.getBoundingClientRect();
        if (rect.width) resize(100 * (ev.clientX - rect.left) / rect.width);
      };
      resizer.onlostpointercapture = () => {
        if (window.isExamLocked) saveExamSession({ leftWidth: Number(resizer.getAttribute('aria-valuenow')) });
      };
      resizer.onkeydown = ev => {
        if (!['ArrowLeft', 'ArrowRight'].includes(ev.key)) return;
        ev.preventDefault();
        resize(Number(resizer.getAttribute('aria-valuenow')) + (ev.key === 'ArrowLeft' ? -5 : 5));
        if (window.isExamLocked) saveExamSession({ leftWidth: Number(resizer.getAttribute('aria-valuenow')) });
      };
    }

    bindMicrophoneCheck('aptis-av-check-btn');


    document.getElementById('cbt-reload-btn')?.addEventListener('click', () => {
      window.location.reload();
    });
    document.getElementById('cbt-end-early-btn')?.addEventListener('click', () => {
      showConfirmEndExam(() => {
        if (activeAttemptId && window.OmniAPI?.post) {
          window.OmniAPI.post(`/api/exams/attempts/${encodeURIComponent(activeAttemptId)}/finish`, {}).catch(() => {});
        }
        clearExamSession();
        cleanupExamTimers();
        exitExamLockdown();
        renderExamsLobby(currentExamType);
      });
    });
    document.getElementById('cbt-contrast-btn')?.addEventListener('click', () => {
      highContrastCbt = !highContrastCbt;
      if (window.OmniSkin) {
        if (highContrastCbt) {
          prevSkinBeforeCbt = window.OmniSkin.getSkin();
          window.OmniSkin.applySkin('exam-contrast');
        } else {
          window.OmniSkin.applySkin(prevSkinBeforeCbt || 'editorial-light');
        }
      }
      toast(highContrastCbt ? 'Đã bật giao diện Phòng thi IDP/BC tương phản cao' : 'Đã quay lại giao diện trước đó', 'info');
    });

    const leftPane = document.getElementById('cbt-left-pane');
    const rightPane = document.getElementById('cbt-right-pane');

    if (content.renderer === 'ielts_writing_pair') {
      renderIeltsWritingPair(leftPane, rightPane, questions, resumeSession);
    } else if (content.renderer === 'toeic_writing_fields') {
      renderToeicWriting(leftPane, rightPane, questions, resumeSession);
    } else if (content.renderer === 'toeic_writing_8') {
      renderToeicWriting8(leftPane, rightPane, questions, resumeSession);
    } else if (content.renderer === 'cambridge_a2_rw') {
      renderCambridgeA2RW(leftPane, rightPane, questions, content, resumeSession);
    } else if (content.renderer === 'cambridge_listening') {
      renderCambridgeListening(leftPane, rightPane, exam, content, questions, resumeSession);
    } else if (['cambridge_yle', 'cambridge_b1'].includes(content.renderer)) {
      renderMixedFullWorkspace(leftPane, rightPane, exam, content, questions);
    } else if (['aptis_recorded_speaking', 'toeic_speaking_11', 'cambridge_speaking_sim', 'recorded_productive_practice'].includes(content.renderer)) {
      speakingSession = window.AptisSpeaking.mount({left:leftPane, right:rightPane, exam,
        scope:getExamSessionKey(), elapsedStart:activeStartedAtMs,
        onComplete:() => submitCurrentExam(exam)});
    } else if (content.renderer === 'aptis_listening_component') {
      renderListeningComponent(leftPane, rightPane, content, questions, resumeSession);
    } else if (['aptis_audio_drill', 'master_audio_drill'].includes(content.renderer)) {
      renderRecordedListening(leftPane, rightPane, content, questions, resumeSession);
    } else if (content.renderer === 'aptis_reading_parts') {
      renderAptisReading(leftPane, rightPane, questions, content, resumeSession);
    } else if (content.renderer === 'aptis_core_groups') {
      renderCorePractice(leftPane, rightPane, questions, resumeSession);
    } else if (content.renderer === 'aptis_writing_fields') {
      renderAptisWritingFields(leftPane, rightPane, questions, content, resumeSession);
    } else if (skill === 'mixed_full') {
      renderMixedFullWorkspace(leftPane, rightPane, exam, content, questions);
    } else if (skill.includes('writing')) {
      renderWritingWorkspace(leftPane, rightPane, exam, content);
    } else if (skill.includes('speaking')) {
      renderSpeakingWorkspace(leftPane, rightPane, exam, content);
    } else if (skill.includes('listening')) {
      renderListeningWorkspace(leftPane, rightPane, exam, content, questions);
    } else {
      renderReadingWorkspace(leftPane, rightPane, exam, content, questions);
    }

    restoreSavedExamAnswers(exam, resumeSession);
    document.getElementById('cbt-shell')?.dispatchEvent(new Event('answers-restored'));
    bindExamAnswerAutoSave(exam);

    startCountdownTimer(() => submitCurrentExam(exam));
    document.getElementById('cbt-submit-btn')?.addEventListener('click', () => {
      showConfirmEndExam(() => submitCurrentExam(exam), true);
    });
    renderLucide();
  }

  function renderMixedFullWorkspace(leftPane, rightPane, exam, content, questions) {
    const hasListen = Boolean((content.transcript || content.segments || []).length);
    const hasRead = Boolean((content.paragraphs || []).length || content.passage);
    const dummyRight = document.createElement('div');

    if (hasListen && hasRead) {
      let activeMixSkill = 'listen';
      leftPane.innerHTML = `
        <div class="flex flex-wrap items-center gap-2 pb-3 border-b border-[var(--border-glass)]">
          <button type="button" class="mix-sk-btn pill-tab active text-xs" data-ms="listen">🎧 Audio Listening</button>
          <button type="button" class="mix-sk-btn pill-tab text-xs" data-ms="read">📖 Passage Reading</button>
        </div>
        <div id="mix-listen-pane" class="pt-3"></div>
        <div id="mix-read-pane" class="pt-3 hidden"></div>
      `;
      const lHost = document.getElementById('mix-listen-pane');
      const rHost = document.getElementById('mix-read-pane');
      renderListeningWorkspace(lHost, dummyRight, exam, content, []);
      renderReadingWorkspace(rHost, dummyRight, exam, content, []);
      leftPane.querySelectorAll('.mix-sk-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          activeMixSkill = btn.dataset.ms;
          leftPane.querySelectorAll('.mix-sk-btn').forEach((b) => b.classList.toggle('active', b === btn));
          lHost.classList.toggle('hidden', activeMixSkill !== 'listen');
          rHost.classList.toggle('hidden', activeMixSkill !== 'read');
        });
      });
    } else if (hasListen) {
      renderListeningWorkspace(leftPane, dummyRight, exam, content, []);
    } else if (hasRead) {
      renderReadingWorkspace(leftPane, dummyRight, exam, content, []);
    } else {
      leftPane.innerHTML = `<div class="p-4 text-sm text-theme-secondary">Bài thi tổng hợp ${escapeHtml(exam.exam_type)} (${questions.length} câu). Chọn đáp án ở khung bên phải.</div>`;
    }
    renderObjectiveQuestions(rightPane, questions);
  }

  function startCountdownTimer(onTimeout = null) {
    if (timerInterval) clearInterval(timerInterval);
    const tick = () => {
      if (activeExam?.untimed && activeEndTimestampMs === 0) {
        elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));
        const display = document.getElementById('cbt-timer');
        if (display) display.textContent = 'Luyện tập · ' + formatDuration(elapsedSec);
        return;
      }
      if (activeEndTimestampMs > 0) {
        remainingSec = Math.max(0, Math.ceil((activeEndTimestampMs - Date.now()) / 1000));
        elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));
      } else if (remainingSec > 0) {
        elapsedSec++;
        remainingSec--;
      }
      const el = document.getElementById('cbt-timer');
      if (el) el.textContent = formatDuration(remainingSec);
      const toeicTimerEl = document.getElementById('toeic-lst-timer');
      if (toeicTimerEl) toeicTimerEl.textContent = formatDuration(remainingSec);
      if (activeEndTimestampMs > 0 && remainingSec <= 0 && !autoSubmitting && typeof onTimeout === 'function') {
        autoSubmitting = true;
        clearInterval(timerInterval);
        timerInterval = null;
        toast('Hết giờ làm bài! Hệ thống đang tự động nộp bài...', 'warning');
        onTimeout();
      }
    };
    timerInterval = setInterval(tick, 1000);
    tick();
  }

  /* ---------------- Reading / Grammar / TOEIC Parts 5-7 Split Screen ---------------- */
  function renderReadingWorkspace(leftPane, rightPane, exam, content, questions) {
    const passageText = content.passage || content.text || content.article || '';
    const paragraphs = content.paragraphs || (passageText ? passageText.split(/\n\n+/) : []);

    leftPane.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-glass)]">
        <span class="text-xs font-bold uppercase tracking-wider text-emerald-400">Tài liệu Đọc &amp; Highlight</span>
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <button type="button" id="cbt-clear-highlights" class="pill-tab">Xóa tô màu</button>
          <button type="button" id="cbt-hl-main-btn" class="px-2.5 py-1 rounded-full bg-amber-400/20 border border-amber-500/40 text-amber-700 text-[11px] font-bold hover:bg-amber-400/30">🖍️ Highlight nội dung</button>
          <button class="hl-btn w-6 h-6 rounded-full bg-yellow-300 border border-yellow-500" data-cls="hl-yellow" title="Tô vàng"></button>
          <button class="hl-btn w-6 h-6 rounded-full bg-emerald-300 border border-emerald-500" data-cls="hl-green" title="Tô xanh"></button>
          <button class="hl-btn w-6 h-6 rounded-full bg-rose-300 border border-rose-500" data-cls="hl-pink" title="Tô hồng"></button>
        </div>
      </div>
      ${paragraphs.length > 1 ? `
        <div class="flex flex-wrap items-center gap-1 text-[11px] font-mono">
          <span class="text-theme-muted mr-1">Passage:</span>
          ${paragraphs.map((p, idx) => {
            const evidId = typeof p === 'object' && p.id ? p.id : `p${idx + 1}`;
            const lbl = typeof p === 'object' && p.label ? p.label : `Đoạn ${idx + 1}`;
            return `<button type="button" class="cbt-jump-para px-2 py-0.5 rounded-md surface-subtle hover:border-indigo-500 text-theme-primary" data-target="evid-${escapeHtml(evidId)}">${escapeHtml(lbl)}</button>`;
          }).join('')}
        </div>
      ` : ''}
      ${content.title ? `<h3 class="text-lg font-extrabold text-theme-primary">${escapeHtml(content.title)}</h3>` : ''}
      ${content.visual_html ? `<div class="rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-white p-2">${content.visual_html}</div>` : ''}
      <div id="reading-passage-body" class="space-y-4 text-sm sm:text-[15px] leading-7 text-theme-secondary select-text">
        ${paragraphs.map((p, idx) => {
          const text = typeof p === 'string' ? p : (p.text || '');
          const label = typeof p === 'object' && p.label ? `<strong class="text-indigo-400 mr-1.5">[${escapeHtml(p.label)}]</strong>` : '';
          const evidId = typeof p === 'object' && p.id ? p.id : `p${idx + 1}`;
          return `<p id="evid-${escapeHtml(evidId)}" class="transition-all duration-300 rounded-lg p-1">${label}${wrapClickableWords(text)}</p>`;
        }).join('') || `<p class="text-theme-muted italic">Bài thi ${escapeHtml(exam.exam_type)} (${escapeHtml(exam.skill)}) — Trả lời trực tiếp các câu hỏi ở khung bên phải. Bấm vào bất kỳ từ nào để tra từ điển 261k+.</p>`}
      </div>
    `;

    leftPane.querySelectorAll('.hl-btn').forEach((btn) => {
      btn.addEventListener('click', () => applyPassageHighlight(btn.dataset.cls));
    });
    document.getElementById('cbt-hl-main-btn')?.addEventListener('click', () => applyPassageHighlight('hl-yellow'));
    leftPane.querySelectorAll('.cbt-jump-para').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById(btn.dataset.target)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });

    // Right-click Yellow Highlight & Quick Note context menu
    const passageBody = document.getElementById('reading-passage-body');
    const highlights = loadExamSession()?.highlights || [];
    for (const entry of highlights) paintPassageRange(passageBody, entry);
    leftPane.querySelectorAll('.hl-btn, #cbt-hl-main-btn').forEach(btn => {
      btn.addEventListener('mousedown', ev => ev.preventDefault());
    });
    document.getElementById('cbt-clear-highlights')?.addEventListener('click', () => {
      passageBody.querySelectorAll('mark').forEach(mark => mark.replaceWith(...mark.childNodes));
      passageBody.normalize();
      if (window.isExamLocked) saveExamSession({ highlights: [] });
    });
    passageBody?.addEventListener('contextmenu', (e) => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed) return;
      e.preventDefault();
      document.getElementById('cbt-ctx-menu')?.remove();
      const menu = document.createElement('div');
      menu.id = 'cbt-ctx-menu';
      menu.className = 'fixed z-[85] p-1.5 rounded-2xl bg-[var(--bg-elevated-solid)] hairline-border shadow-xl flex flex-col gap-1 text-xs';
      menu.style.left = `${Math.min(window.innerWidth - 170, e.clientX)}px`;
      menu.style.top = `${Math.min(window.innerHeight - 120, e.clientY)}px`;
      menu.innerHTML = `
        <button type="button" data-act="hl-yellow" class="px-3 py-1.5 rounded-xl hover:bg-amber-500/20 text-left font-semibold text-theme-primary">🟡 Tô vàng Highlight</button>
        <button type="button" data-act="hl-note" class="px-3 py-1.5 rounded-xl hover:bg-indigo-500/15 text-left font-semibold text-theme-primary">📝 Lưu vào Sổ tay</button>
      `;
      document.body.appendChild(menu);
      menu.querySelector('[data-act="hl-yellow"]')?.addEventListener('click', () => {
        applyPassageHighlight('hl-yellow');
        menu.remove();
      });
      menu.onmousedown = event => event.preventDefault();
      menu.querySelector('[data-act="hl-note"]')?.addEventListener('click', async () => {
        const picked = sel.toString().trim().slice(0, 180);
        if (picked) {
          try {
            await window.OmniAPI.post('/api/notes', { word_or_title: picked.slice(0, 48), content: picked, tags: 'reading-note' });
            toast('Đã lưu đoạn ghi chú vào Sổ tay!', 'success');
          } catch (err) { toast(err.message, 'error'); }
        }
        menu.remove();
      });
      setTimeout(() => {
        const dismiss = () => { menu.remove(); document.removeEventListener('click', dismiss); };
        document.addEventListener('click', dismiss);
      }, 10);
    });

    renderObjectiveQuestions(rightPane, questions);
  }

  function applyPassageHighlight(cls) {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.rangeCount) {
      toast('Hãy bôi đen một đoạn chữ trong bài đọc trước khi bấm màu!', 'info');
      return;
    }
    const range = sel.getRangeAt(0);
    const passageBody = document.getElementById('reading-passage-body');
    if (!passageBody || !passageBody.contains(range.commonAncestorContainer)) return;
    const prefix = document.createRange();
    prefix.selectNodeContents(passageBody);
    prefix.setEnd(range.startContainer, range.startOffset);
    const start = prefix.toString().length;
    const entry = { start, end: start + range.toString().length, cls };
    if (paintPassageRange(passageBody, entry) && window.isExamLocked) {
      saveExamSession({ highlights: [...(loadExamSession()?.highlights || []), entry] });
    }
    sel.removeAllRanges();
  }

  function paintPassageRange(root, { start, end, cls }) {
    if (!root || !['hl-yellow', 'hl-green', 'hl-pink'].includes(cls) || start < 0 || end <= start) return false;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const spans = [];
    let offset = 0;
    for (let node = walker.nextNode(); node && offset < end; node = walker.nextNode()) {
      const next = offset + node.length;
      if (next > start && offset < end && node.length) {
        spans.push([node, Math.max(0, start - offset), Math.min(node.length, end - offset)]);
      }
      offset = next;
    }
    for (const [node, from, to] of spans) {
      const text = node.splitText(from);
      text.splitText(to - from);
      const mark = document.createElement('mark');
      mark.className = cls;
      text.replaceWith(mark);
      mark.append(text);
    }
    return spans.length > 0;
  }

  /* ---------------- Listening Neural TTS Scrubber + Questions ---------------- */
  function classifyToeicListeningPart(q, exam) {
    if (!exam || String(exam.exam_type || '').toUpperCase() !== 'TOEIC') return 0;
    const sk = String(exam.skill || '').toLowerCase();
    if (!sk.includes('listening') && sk !== 'mixed_full') return 0;
    const titleLow = String(exam.title || '').toLowerCase();
    const pLow = String(q.prompt || q.question || '').toLowerCase();
    const qPart = Number(q.part || 0);
    const opts = q.options || q.choices || [];
    if (pLow.includes('part 3') || pLow.includes('part 4') || /\btrack\s+\d/i.test(pLow) || /part\s*3\s*[&,-]\s*4/i.test(titleLow)) {
      return qPart === 4 || pLow.includes('part 4') ? 4 : 3;
    }
    if (
      qPart === 2 ||
      pLow.includes('part 2') ||
      pLow.includes('q-response') ||
      pLow.includes('question-response') ||
      (opts.length === 3 && qPart !== 3 && qPart !== 4)
    ) {
      return 2;
    }
    if (qPart === 1 || pLow.includes('part 1')) return 1;
    return 0;
  }

  function buildToeicPartHeader(partNum) {
    if (partNum === 1) {
      return `
        <div class="toeic-part-header px-3.5 py-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/25 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-[11px] font-mono font-extrabold uppercase tracking-wider text-indigo-600">Part 1 · Photographs (Mô tả tranh)</div>
            <div class="text-xs text-theme-secondary">Xem ảnh và nghe 4 câu mô tả (A–D) để chọn đáp án khớp nhất với bức ảnh.</div>
          </div>
          <span class="px-2.5 py-0.5 rounded-full bg-indigo-600 text-white text-[10px] font-mono font-bold shrink-0">4 lựa chọn A–D</span>
        </div>
      `;
    }
    if (partNum === 2) {
      return `
        <div class="toeic-part-header px-3.5 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/25 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-[11px] font-mono font-extrabold uppercase tracking-wider text-emerald-700">Part 2 · Question–Response (Hỏi – Đáp)</div>
            <div class="text-xs text-theme-secondary">Nghe câu hỏi hoặc lời nói ngắn và chọn 1 trong 3 hồi đáp (A–C) phù hợp nhất.</div>
          </div>
          <span class="px-2.5 py-0.5 rounded-full bg-emerald-600 text-white text-[10px] font-mono font-bold shrink-0">3 lựa chọn A–C</span>
        </div>
      `;
    }
    return `
      <div class="toeic-part-header px-3.5 py-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 flex flex-wrap items-center justify-between gap-2">
        <div>
          <div class="text-[11px] font-mono font-extrabold uppercase tracking-wider text-amber-700">Part ${partNum} · ${partNum === 3 ? 'Conversations (Hội thoại)' : 'Short Talks (Bài nói ngắn)'}</div>
          <div class="text-xs text-theme-secondary">Nghe đoạn ${partNum === 3 ? 'hội thoại' : 'bài nói'} và chọn đáp án đúng cho từng câu hỏi.</div>
        </div>
      </div>
    `;
  }

  function formatCleanOptLabelHtml(letter, fullText, showText) {
    const badge = `<span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-indigo-500/12 text-indigo-600 font-mono text-xs font-extrabold shrink-0">(${letter})</span>`;
    if (!showText) return badge;
    const clean = String(fullText || '').trim();
    if (!clean || clean.toUpperCase() === letter) return badge;
    return `${badge}<span class="text-xs sm:text-sm text-theme-primary leading-snug">${wrapClickableWords(clean)}</span>`;
  }

  function revealCardListeningDetails(card, q, showExplanation = false) {
    if (!card) return;
    card.querySelectorAll('.cbt-opt-label').forEach((sp) => {
      const letter = sp.dataset.letter || '';
      const full = sp.dataset.full || '';
      if (letter) {
        sp.innerHTML = formatCleanOptLabelHtml(letter, full, true);
      } else if (full) {
        sp.innerHTML = wrapClickableWords(full);
      }
    });
    const hidQ = card.querySelector('[data-hidden-q]');
    if (hidQ && hidQ.dataset.hiddenQ) {
      hidQ.innerHTML = `${hidQ.dataset.qnum ? `${escapeHtml(hidQ.dataset.qnum)}. ` : ''}${wrapClickableWords(hidQ.dataset.hiddenQ)}`;
      hidQ.removeAttribute('data-hidden-q');
    }
    const capEl = card.querySelector('.cbt-scene-cap[data-scene-label]');
    if (capEl && capEl.dataset.sceneLabel) {
      capEl.textContent = `📷 ${capEl.dataset.sceneLabel}`;
      const img = card.querySelector('.cbt-zoom-img');
      if (img) {
        img.dataset.cap = capEl.dataset.sceneLabel;
        img.alt = capEl.dataset.sceneLabel;
      }
    }
    if (showExplanation && q) {
      const fb = card.querySelector('.cbt-q-feedback');
      const checked = card.querySelector('input.cbt-ans-radio:checked');
      if (fb && checked) {
        const userAns = String(checked.value || '').trim();
        const expected = String(q.answer ?? '').trim();
        const opts = q.options || q.choices || [];
        const idxCorrect = typeof q.answer_index === 'number' ? String(opts[q.answer_index] ?? '').trim() : '';
        const correctVal = expected || idxCorrect;
        const isCorrect = correctVal ? userAns.toLowerCase() === correctVal.toLowerCase() : false;
        fb.classList.remove('hidden', 'bg-emerald-500/15', 'text-emerald-400', 'bg-rose-500/15', 'text-rose-400');
        fb.classList.add(isCorrect ? 'bg-emerald-500/15' : 'bg-rose-500/15', isCorrect ? 'text-emerald-600' : 'text-rose-600');
        fb.innerHTML = `
          <div><strong>${isCorrect ? '✓ Chính xác!' : `✗ Đáp án đúng: ${escapeHtml(correctVal || 'Xem giải thích')}`}</strong></div>
          ${q.explanation_vi ? `<div class="mt-1 text-theme-secondary">${escapeHtml(q.explanation_vi)}</div>` : ''}
        `;
      }
    }
  }

  function renderListeningWorkspace(leftPane, rightPane, exam, content, questions) {
    const transcript = content.transcript || content.audio_script || content.segments || [];
    if (Array.isArray(transcript)) {
      audioSegments = transcript.map((seg, idx) => (typeof seg === 'string' ? { speaker: `Speaker ${(idx % 2) + 1}`, text: seg } : seg));
    } else if (typeof transcript === 'string') {
      audioSegments = transcript.split(/\n+/).filter(Boolean).map((line, i) => ({ speaker: `Line ${i + 1}`, text: line }));
    } else {
      audioSegments = [];
    }
    currentAudioIdx = 0;
    isPlayingAudio = false;
    const isToeic = String(exam.exam_type || '').toUpperCase() === 'TOEIC';
    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const isInspera = String(exam.exam_type || '').toUpperCase() === 'IELTS' && ieltsMode === 'inspera';
    let aptisPlaysUsed = 0;

    const renderToeicShellAndLeft = () => {
      const isStrict = toeicListeningMode === 'strict';
      const stickyHost = document.getElementById('toeic-listening-sticky-bar');
      const totalQ = (activeExam?.questions || questions || []).length;
      const barHtml = `
        <div class="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-elevated-solid)]/95 backdrop-blur-md px-3.5 py-2 shadow-sm space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <span class="px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-600 font-mono text-[10px] font-extrabold uppercase shrink-0">TOEIC Listening</span>
              <span class="text-xs font-bold text-theme-primary truncate max-w-[180px] sm:max-w-[260px]" title="${escapeHtml(exam.title)}">${escapeHtml(exam.title)}</span>
              <span id="toeic-lst-progress" class="font-mono text-[11px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/12 text-indigo-600 shrink-0">0/${totalQ} câu</span>
              <span id="toeic-lst-timer" class="font-mono text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-600 shrink-0">${formatDuration(remainingSec)}</span>
            </div>

            <div class="flex flex-wrap items-center gap-1.5">
              <button type="button" id="lst-prev-btn" class="${isStrict ? 'hidden' : 'inline-flex'} items-center px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold text-theme-primary hover:border-indigo-500" title="Tua lùi đoạn trước">←</button>
              <button type="button" id="lst-play-btn" class="btn-primary-gradient px-3 py-1.5 text-xs flex items-center gap-1.5 whitespace-nowrap">
                <i data-lucide="play" class="w-3.5 h-3.5"></i>
                <span>${isStrict ? (toeicStrictPlayedOnce ? 'Đã phát (1/1)' : 'Phát Audio (1 lượt)') : 'Phát Audio'}</span>
              </button>
              <button type="button" id="lst-next-btn" class="${isStrict ? 'hidden' : 'inline-flex'} items-center px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold text-theme-primary hover:border-indigo-500" title="Tua tới đoạn sau">→</button>
              <input id="lst-scrubber" type="range" min="0" max="${Math.max(0, audioSegments.length - 1)}" value="${currentAudioIdx}" class="${isStrict ? 'hidden' : 'inline-block'} w-20 sm:w-28 accent-cyan-400 cursor-pointer" title="Thanh tua đoạn audio" />
              <span class="text-[11px] font-mono text-theme-muted px-1">Đoạn <span id="lst-cur-idx">${currentAudioIdx + 1}</span>/${audioSegments.length || 1}</span>
              <select id="lst-rate-select" class="${isStrict ? 'hidden' : 'inline-block'} studio-input px-2 py-1 text-[11px] font-mono" aria-label="Tốc độ phát">
                <option value="-20%" ${audioRate === '-20%' ? 'selected' : ''}>0.8x</option>
                <option value="0%" ${audioRate === '0%' ? 'selected' : ''}>1.0x</option>
                <option value="+15%" ${audioRate === '+15%' ? 'selected' : ''}>1.15x</option>
              </select>
              <button type="button" id="lst-toggle-script" class="${isStrict ? 'hidden' : 'inline-flex'} px-2.5 py-1 rounded-lg surface-subtle text-[11px] font-bold text-indigo-600 hover:border-indigo-500">Transcript</button>
              <div class="inline-flex items-center p-0.5 rounded-xl surface-subtle border border-[var(--border-glass)] text-[11px] font-bold shrink-0" role="group" aria-label="Chế độ Listening">
                <button type="button" id="toeic-mode-strict-btn" class="px-2.5 py-1 rounded-lg transition ${isStrict ? 'bg-carbon text-white shadow-sm' : 'text-theme-muted hover:text-theme-primary'}">Chế độ Thi thật (Strict)</button>
                <button type="button" id="toeic-mode-practice-btn" class="px-2.5 py-1 rounded-lg transition ${!isStrict ? 'bg-indigo-600 text-white shadow-sm' : 'text-theme-muted hover:text-theme-primary'}">Chế độ Luyện tập (Practice)</button>
              </div>
            </div>
          </div>
          <div id="lst-status-text" class="text-[11px] font-mono text-theme-muted truncate">
            ${isStrict ? 'Quy chế Thi thật (IIG): Phát 1 lượt liên tục, ẩn transcript, ẩn mô tả ảnh và ẩn lời thoại lựa chọn.' : 'Chế độ Luyện tập: Tự do tua lại, chỉnh tốc độ, xem Transcript và nhận giải thích ngay sau khi chọn.'}
          </div>
        </div>
      `;

      if (stickyHost) {
        stickyHost.innerHTML = barHtml;
      }

      leftPane.innerHTML = `
        <div class="space-y-3">
          ${!stickyHost ? barHtml : ''}
          <div class="p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-2">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-bold uppercase tracking-wider ${isStrict ? 'text-rose-600' : 'text-indigo-600'}">
                ${isStrict ? '🔒 Phòng nghe chuẩn IIG (Strict)' : '🎧 Trợ lý Luyện nghe (Practice)'}
              </span>
              <span class="text-[10px] font-mono text-theme-muted">${audioSegments.length || 1} đoạn audio</span>
            </div>
            <p class="text-xs text-theme-secondary leading-relaxed">
              <strong>Nghe phát âm để chọn đáp án A/B/C/D.</strong>
              ${isStrict
                ? ' Hệ thống ẩn lời thoại, mô tả ảnh (scene caption) và khóa tua lại để mô phỏng đúng bài thi TOEIC thật.'
                : ' Chọn từng đoạn bên dưới hoặc bấm vào câu trả lời để xem ngay transcript & giải thích.'}
            </p>
            ${!isStrict && audioSegments.length > 1 ? `
              <div class="flex flex-wrap items-center gap-1 pt-1.5 border-t border-[var(--border-glass)]">
                <span class="text-[10px] font-mono text-theme-muted mr-1">Chuyển đoạn:</span>
                ${audioSegments.map((_, si) => `<button type="button" class="lst-rec-jump px-2 py-0.5 rounded-md surface-subtle text-[10px] font-mono font-bold hover:border-cyan-500" data-idx="${si}">#${si + 1}</button>`).join('')}
              </div>
            ` : ''}
          </div>

          <div id="lst-transcript-box" class="hidden space-y-2 text-sm leading-relaxed">
            ${audioSegments.map((seg, i) => `
              <div id="lst-seg-${i}" class="p-3 rounded-xl surface-subtle border border-transparent transition">
                <div class="text-[11px] font-bold text-cyan-500 mb-0.5">${escapeHtml(seg.speaker || `Speaker ${i + 1}`)}</div>
                <div class="text-theme-secondary">${wrapClickableWords(seg.text || '')}</div>
              </div>
            `).join('')}
          </div>
          ${content.visual_html ? `<div class="rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-white p-2">${content.visual_html}</div>` : ''}
          ${content.chart_spec || content.chart ? renderSvgChartFromSpec(content.chart_spec || content.chart) : ''}
        </div>
      `;
    };

    if (isToeic) {
      renderToeicShellAndLeft();
    } else {
      leftPane.innerHTML = `
        <div class="space-y-4">
          <div class="relative p-4 rounded-2xl surface-subtle border border-cyan-500/30 space-y-4 overflow-hidden">
            ${isInspera ? `
              <div id="inspera-headset-overlay" class="absolute inset-0 z-20 bg-[#111827]/95 text-white flex flex-col items-center justify-center p-6 text-center space-y-3">
                <div class="w-12 h-12 rounded-full bg-indigo-500/20 border border-indigo-400/40 flex items-center justify-center text-2xl">🎧</div>
                <div class="text-sm font-bold">Official IELTS Inspera CBT Audio Check</div>
                <p class="text-xs text-slate-300">If you can hear the audio clearly, to continue, click Play.</p>
                <button type="button" id="inspera-play-start-btn" class="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-extrabold shadow-lg">▶ Play</button>
              </div>
            ` : ''}
            <div class="flex items-center justify-between gap-2">
              <div>
                <div class="text-xs font-bold uppercase text-cyan-400">${isAptis ? 'Aptis ESOL Listening (Play tối đa 2 lượt)' : 'Trình phát Neural Audio Phòng Thi'}</div>
                <div class="text-xs text-theme-muted mt-0.5" id="lst-status-text">Sẵn sàng phát đoạn 1/${audioSegments.length || 1} ${isAptis ? '• Lượt phát: 0/2' : ''}</div>
              </div>
              <select id="lst-rate-select" class="studio-input px-2.5 py-1 text-xs font-mono">
                <option value="-20%">0.8x</option>
                <option value="0%" selected>1.0x</option>
                <option value="+15%">1.15x</option>
              </select>
            </div>

            <div class="space-y-1.5">
              <input id="lst-scrubber" type="range" min="0" max="${Math.max(0, audioSegments.length - 1)}" value="0" class="w-full accent-cyan-400 cursor-pointer" />
              <div class="flex justify-between font-mono text-[11px] text-theme-muted">
                <span>Đoạn <span id="lst-cur-idx">1</span>/${audioSegments.length || 1}</span>
                <span>${isAptis ? '<span id="aptis-play-counter">Play (2 lượt): 0/2</span>' : 'Neural TTS UK/US'}</span>
              </div>
            </div>

            <div class="flex items-center justify-center gap-3">
              <button id="lst-prev-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">← Tua lùi</button>
              <button id="lst-play-btn" class="btn-primary-gradient px-6 py-2.5 text-xs sm:text-sm flex items-center gap-2">
                <i data-lucide="play" class="w-4 h-4"></i>
                <span>${isAptis ? 'Play (2 lượt)' : 'Phát Audio'}</span>
              </button>
              <button id="lst-next-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">Tua tới →</button>
            </div>

            ${audioSegments.length > 1 ? `
              <div class="flex flex-wrap items-center gap-1 pt-1 border-t border-[var(--border-glass)]">
                <span class="text-[10px] font-mono text-theme-muted mr-1">Recording:</span>
                ${audioSegments.map((_, si) => `<button type="button" class="lst-rec-jump px-2 py-0.5 rounded-md surface-subtle text-[10px] font-mono font-bold hover:border-cyan-500" data-idx="${si}">#${si + 1}</button>`).join('')}
              </div>
            ` : ''}
          </div>

          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-theme-secondary">Bản chép Audio (Transcript)</span>
            <button id="lst-toggle-script" class="text-xs font-bold text-indigo-400 hover:underline">Hiện / Ẩn Transcript</button>
          </div>
          <div id="lst-transcript-box" class="hidden space-y-2.5 text-sm leading-relaxed">
            ${audioSegments.map((seg, i) => `
              <div id="lst-seg-${i}" class="p-3 rounded-xl surface-subtle border border-transparent transition">
                <div class="text-[11px] font-bold text-cyan-400 mb-0.5">${escapeHtml(seg.speaker || `Speaker ${i + 1}`)}</div>
                <div class="text-theme-secondary">${wrapClickableWords(seg.text || '')}</div>
              </div>
            `).join('')}
          </div>
          ${content.visual_html ? `<div class="rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-white p-2">${content.visual_html}</div>` : ''}
          ${content.chart_spec || content.chart ? renderSvgChartFromSpec(content.chart_spec || content.chart) : ''}
        </div>
      `;
    }

    const playAt = (idx) => {
      if (!audioSegments.length) return;
      currentAudioIdx = Math.max(0, Math.min(audioSegments.length - 1, idx));
      const scrub = document.getElementById('lst-scrubber');
      const curLabel = document.getElementById('lst-cur-idx');
      const statusEl = document.getElementById('lst-status-text');
      if (scrub) scrub.value = String(currentAudioIdx);
      if (curLabel) curLabel.textContent = String(currentAudioIdx + 1);
      if (statusEl) statusEl.textContent = `Đang phát đoạn ${currentAudioIdx + 1}/${audioSegments.length}...`;

      document.querySelectorAll('[id^="lst-seg-"]').forEach((el, i) => {
        el.classList.toggle('border-cyan-400', i === currentAudioIdx);
      });

      const seg = audioSegments[currentAudioIdx];
      const accent = seg.accent || (currentAudioIdx % 2 === 0 ? 'UK' : 'US');
      const rateToUse = isToeic && toeicListeningMode === 'strict' ? '0%' : audioRate;
      window.OmniTTS.playNeuralTts(seg.text || '', accent, rateToUse, () => {
        if (isPlayingAudio && currentAudioIdx < audioSegments.length - 1) {
          playAt(currentAudioIdx + 1);
        } else {
          if (isToeic && toeicListeningMode === 'strict' && currentAudioIdx >= audioSegments.length - 1) {
            toeicStrictPlayedOnce = true;
          }
          isPlayingAudio = false;
          const btn = document.getElementById('lst-play-btn');
          if (btn) {
            const lbl = isToeic && toeicListeningMode === 'strict' && toeicStrictPlayedOnce ? 'Đã phát (1/1)' : 'Phát Audio';
            btn.innerHTML = `<i data-lucide="play" class="w-4 h-4"></i><span>${lbl}</span>`;
          }
          renderLucide();
        }
      });
    };

    const bindAudioControls = () => {
      document.getElementById('lst-play-btn')?.addEventListener('click', () => {
        if (isPlayingAudio) {
          isPlayingAudio = false;
          window.OmniTTS.stop();
          const btn = document.getElementById('lst-play-btn');
          if (btn) btn.innerHTML = '<i data-lucide="play" class="w-4 h-4"></i><span>Tiếp tục</span>';
        } else {
          if (isToeic && toeicListeningMode === 'strict' && toeicStrictPlayedOnce) {
            toast('Chế độ Thi thật (Strict) chỉ phát Audio 1 lượt theo quy chế IIG. Chuyển sang Practice để nghe lại.', 'warning');
            return;
          }
          if (isAptis) {
            if (aptisPlaysUsed >= 2) {
              toast('Theo quy chế Aptis ESOL, mỗi file nghe chỉ được phát tối đa 2 lượt!', 'warning');
              return;
            }
            aptisPlaysUsed++;
            const pcEl = document.getElementById('aptis-play-counter');
            if (pcEl) pcEl.textContent = `Play (2 lượt): ${aptisPlaysUsed}/2`;
          }
          isPlayingAudio = true;
          const btn = document.getElementById('lst-play-btn');
          if (btn) btn.innerHTML = '<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>';
          playAt(currentAudioIdx);
        }
        renderLucide();
      });
      document.getElementById('inspera-play-start-btn')?.addEventListener('click', () => {
        document.getElementById('inspera-headset-overlay')?.remove();
        document.getElementById('lst-play-btn')?.click();
      });
      document.querySelectorAll('.lst-rec-jump').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (isToeic && toeicListeningMode === 'strict') return;
          isPlayingAudio = true;
          const playBtn = document.getElementById('lst-play-btn');
          if (playBtn) playBtn.innerHTML = '<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>';
          playAt(Number(btn.dataset.idx || 0));
          renderLucide();
        });
      });
      document.getElementById('lst-prev-btn')?.addEventListener('click', () => {
        if (isToeic && toeicListeningMode === 'strict') return;
        playAt(currentAudioIdx - 1);
      });
      document.getElementById('lst-next-btn')?.addEventListener('click', () => {
        if (isToeic && toeicListeningMode === 'strict') return;
        playAt(currentAudioIdx + 1);
      });
      document.getElementById('lst-scrubber')?.addEventListener('input', (e) => {
        if (isToeic && toeicListeningMode === 'strict') return;
        playAt(Number(e.target.value));
      });
      document.getElementById('lst-rate-select')?.addEventListener('change', (e) => {
        audioRate = e.target.value || '0%';
      });
      document.getElementById('lst-toggle-script')?.addEventListener('click', () => {
        if (isToeic && toeicListeningMode === 'strict') {
          toast('Chế độ Thi thật (Strict) không mở Transcript.', 'info');
          return;
        }
        document.getElementById('lst-transcript-box')?.classList.toggle('hidden');
      });

      const switchToeicMode = (nextMode) => {
        if (toeicListeningMode === nextMode) return;
        const savedAnswers = activeExam ? collectExamAnswers(activeExam) : {};
        toeicListeningMode = nextMode;
        if (nextMode === 'strict') {
          isPlayingAudio = false;
          window.OmniTTS.stop();
          audioRate = '0%';
        }
        if (window.isExamLocked) saveExamSession({ toeicListeningMode, answers: savedAnswers });
        renderToeicShellAndLeft();
        bindAudioControls();
        renderObjectiveQuestions(rightPane, activeExam?.questions || questions);
        if (activeExam) {
          restoreSavedExamAnswers(activeExam, { answers: savedAnswers });
          document.getElementById('cbt-shell')?.dispatchEvent(new Event('answers-restored'));
        }
        renderLucide();
        toast(
          nextMode === 'strict'
            ? 'Đã chuyển sang Chế độ Thi thật (Strict — quy chế IIG).'
            : 'Đã chuyển sang Chế độ Luyện tập (Practice — hỗ trợ tua, tốc độ & giải thích).',
          'info'
        );
      };

      document.getElementById('toeic-mode-strict-btn')?.addEventListener('click', () => switchToeicMode('strict'));
      document.getElementById('toeic-mode-practice-btn')?.addEventListener('click', () => switchToeicMode('practice'));
    };

    bindAudioControls();
    renderObjectiveQuestions(rightPane, questions);
  }

  function renderObjectiveQuestions(rightPane, questions) {
    const fastHtml = (txt) => (questions.length > 50 ? escapeHtml(txt) : wrapClickableWords(txt));
    const isToeic = String(activeExam?.exam_type || '').toUpperCase() === 'TOEIC';
    const isToeicListening = isToeic && String(activeExam?.skill || '').toLowerCase().includes('listening');
    const isStrictToeic = isToeicListening && toeicListeningMode === 'strict';
    const isPracticeToeic = isToeicListening && toeicListeningMode === 'practice';
    const flaggedSet = new Set(loadExamSession()?.reviewFlags || []);
    let lastToeicPart = 0;

    rightPane.innerHTML = `
      <div class="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-indigo-400 pb-2 border-b border-[var(--border-glass)]">
        <span>Bảng Câu Hỏi (${questions.length} câu)</span>
        <span class="text-[11px] font-mono text-theme-muted">Bấm số câu bên dưới để nhảy nhanh</span>
      </div>
      ${isToeicListening ? `
        <div id="toeic-listening-note" class="px-3.5 py-2.5 rounded-xl bg-cyan-500/10 border border-cyan-500/25 text-xs text-theme-secondary flex flex-wrap items-center justify-between gap-2">
          <span>🎧 <strong class="text-theme-primary">Nghe phát âm để chọn đáp án A/B/C/D</strong> ${isStrictToeic ? '— Chế độ Thi thật (Strict): ẩn lời thoại, mô tả tranh và thanh tua lại.' : '— Chế độ Luyện tập (Practice): chọn đáp án để xem ngay câu chữ &amp; giải thích.'}</span>
        </div>
      ` : ''}
      <div class="space-y-4 pb-4" id="cbt-questions-list">
        ${questions.map((q, idx) => {
          const qid = q.id || `q${idx + 1}`;
          const opts = q.options || q.choices || [];
          const toeicPart = isToeicListening ? classifyToeicListeningPart(q, activeExam) : 0;
          let partHeaderHtml = '';
          if (isToeicListening && toeicPart && toeicPart !== lastToeicPart) {
            lastToeicPart = toeicPart;
            partHeaderHtml = buildToeicPartHeader(toeicPart);
          }

          const pLow = String(q.prompt || q.question || '').toLowerCase();
          const isToeicP12 = isToeic && (toeicPart === 1 || toeicPart === 2 || q.part === 1 || q.part === 2 || pLow.includes('part 1') || pLow.includes('part 2'));
          const hideOpt = Boolean(q.hide_text_until_answered || isToeicP12);
          const rawQText = String(q.question || q.prompt || '').replace(/^\s*(?:Q(?:uestion)?\s*)?\d+\s*[\.\)\:\-]\s*/i, '').trim();
          const isInlineGap = !opts.length && (q.item_type === 'gap_fill' || /_{3,}/.test(rawQText));
          const isAptisDropdown = ['definition_matching', 'synonym_matching', 'context_choice', 'collocation_matching', 'vocab_match', 'inline_dropdown', 'opinion_match', 'heading_match', 'speaker_match'].includes(q.item_type) || (opts.length >= 2 && opts.length <= 4 && /\b(man|woman|both|person\s*\d|speaker\s*[a-d])\b/i.test(opts.join(' ')));
          const hideWrittenPrompt = isToeicListening && (toeicPart === 1 || toeicPart === 2) && (isStrictToeic || hideOpt);
          const neutralPromptLabel = toeicPart === 1
            ? `Câu ${idx + 1} · Part 1 (Mô tả tranh)`
            : toeicPart === 2
            ? `Câu ${idx + 1} · Part 2 (Hỏi – Đáp)`
            : `Câu ${idx + 1}`;
          const qHeadingHtml = isInlineGap
            ? `${idx + 1}. ${escapeHtml(rawQText).replace(/_{3,}/g, `<input type="text" name="cbt-q-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}" placeholder="(${idx + 1})..." class="studio-input cbt-ans-text inline-block w-36 px-2.5 py-1 mx-1 text-xs sm:text-sm font-mono border-indigo-400/60" />`)}`
            : hideWrittenPrompt
            ? `<span data-hidden-q="${escapeHtml(rawQText)}" data-qnum="${idx + 1}">${escapeHtml(neutralPromptLabel)}</span>`
            : `${idx + 1}. ${fastHtml(rawQText)}`;

          const allowPhoto = Boolean(q.image_url) && toeicPart !== 2;
          const allowPhotoGallery = Array.isArray(q.image_urls) && q.image_urls.length > 0 && toeicPart !== 2;
          const hideSceneCap = isToeicListening && toeicPart === 1 && (isStrictToeic || hideOpt);
          const practiceAudioText = q.audio_prompt || (isPracticeToeic && (toeicPart === 1 || toeicPart === 2) ? rawQText : '');
          const useGridCards = hideOpt && opts.length >= 3 && opts.length <= 4;

          return `
            ${partHeaderHtml}
            <div class="p-4 rounded-xl surface-subtle space-y-2.5 cbt-q-card" id="cbt-card-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}">
              <div class="flex items-start justify-between gap-2">
                <div class="text-sm font-bold text-theme-primary leading-relaxed">${qHeadingHtml}</div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <button type="button" class="cbt-flag-btn px-2 py-0.5 rounded-md surface-subtle text-[10px] font-bold text-theme-muted hover:text-amber-600" data-qid="${escapeHtml(qid)}" title="Đánh dấu xem lại">⚑</button>
                  ${(!isStrictToeic && practiceAudioText) ? `<button type="button" class="cbt-play-q-btn px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-600 font-mono text-[10px] font-bold" data-audio="${escapeHtml(practiceAudioText)}">🔊 Nghe</button>` : ''}
                  ${activeExam?.exam_type !== "APTIS" && q.topic_tag ? `<span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-400 font-mono text-[10px]">${escapeHtml(q.topic_tag)}</span>` : ''}
                </div>
              </div>
              ${q.chart_spec || q.chart ? renderSvgChartFromSpec(q.chart_spec || q.chart) : ''}
              ${allowPhoto ? `
                <div class="rounded-xl overflow-hidden border border-[var(--border-glass)] bg-slate-950/5 p-2 space-y-1">
                  <img src="${escapeHtml(q.image_url)}" alt="${hideSceneCap ? `TOEIC Part 1 Photograph ${idx + 1}` : escapeHtml(q.scene_label || 'Exam Scene Photograph')}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="cbt-zoom-img w-full max-h-60 object-cover rounded-lg cursor-zoom-in" data-zoom="${escapeHtml(q.image_url)}" data-cap="${hideSceneCap ? '' : escapeHtml(q.scene_label || '')}" />
                  <div class="text-[10px] font-mono text-theme-muted flex justify-between">
                    <span class="cbt-scene-cap" ${hideSceneCap && q.scene_label ? `data-scene-label="${escapeHtml(q.scene_label)}"` : ''}>${hideSceneCap ? `📷 Ảnh câu ${idx + 1}` : `📷 ${escapeHtml(q.scene_label || 'Real Photo Prompt')}`}</span>
                    <span>Bấm ảnh để phóng to</span>
                  </div>
                </div>
              ` : ''}
              ${allowPhotoGallery ? `
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  ${q.image_urls.map((u, ui) => `
                    <div class="rounded-xl overflow-hidden border border-[var(--border-glass)] bg-slate-950/5 p-1.5">
                      <img src="${escapeHtml(u)}" alt="Photo ${ui + 1}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="cbt-zoom-img w-full h-36 object-cover rounded-lg cursor-zoom-in" data-zoom="${escapeHtml(u)}" data-cap="Photo ${ui + 1}" />
                    </div>
                  `).join('')}
                </div>
              ` : ''}
              ${q.item_type === 'reorder' ? `
                <div class="space-y-2 p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]">
                  ${q.anchor_sentence ? `<div class="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs font-semibold text-emerald-700">${escapeHtml(q.anchor_sentence)}</div>` : ''}
                  <div class="text-[11px] font-mono text-indigo-500 font-semibold">📌 Kéo câu vào đây hoặc bấm ↑ / ↓ để sắp xếp đúng thứ tự :</div>
                  <div class="cbt-reorder-list space-y-1.5" data-qid="${escapeHtml(qid)}">
                    ${(q.jumbled_sentences || []).map((sent, si) => `
                      <div class="cbt-reorder-item flex items-center justify-between gap-2 p-2.5 rounded-lg surface-subtle border border-[var(--border-glass)] text-xs text-theme-primary cursor-grab" draggable="true" data-val="${escapeHtml(sent)}">
                        <span class="flex-1"><strong class="font-mono text-indigo-600 mr-1">#${si + 1}</strong> ${escapeHtml(sent)}</span>
                        <div class="flex items-center gap-1 shrink-0">
                          <button type="button" class="cbt-move-up px-2 py-0.5 rounded surface-subtle font-bold hover:border-carbon">↑</button>
                          <button type="button" class="cbt-move-dn px-2 py-0.5 rounded surface-subtle font-bold hover:border-carbon">↓</button>
                        </div>
                      </div>
                    `).join('')}
                  </div>
                  <input type="hidden" name="cbt-q-${escapeHtml(qid)}" class="cbt-ans-reorder" data-qid="${escapeHtml(qid)}" value="" />
                </div>
              ` : (isAptisDropdown && opts.length) ? `
                <div class="space-y-2">
                  ${q.paragraph_text ? `<div class="p-2.5 rounded-lg bg-[var(--bg-elevated-solid)] text-xs text-theme-secondary leading-relaxed">${wrapClickableWords(q.paragraph_text)}</div>` : ''}
                  <select name="cbt-q-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}" class="studio-input cbt-ans-select w-full px-3 py-2 text-xs sm:text-sm font-medium">
                    <option value="">Chọn đáp án</option>
                    ${opts.map((opt) => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}
                  </select>
                </div>
              ` : opts.length ? `
                <div class="${useGridCards ? `grid grid-cols-2 ${opts.length === 3 ? 'sm:grid-cols-3' : 'sm:grid-cols-4'} gap-2` : 'space-y-1.5'}">
                  ${opts.map((opt, oi) => {
                    const letter = String.fromCharCode(65 + oi);
                    return `
                      <label class="cbt-opt-card flex items-center gap-2.5 p-2.5 rounded-xl border border-[var(--border-glass)] bg-[var(--bg-elevated-solid)]/60 hover:border-indigo-500/60 hover:bg-indigo-500/[0.04] cursor-pointer transition text-xs sm:text-sm text-theme-secondary">
                        <input type="radio" name="cbt-q-${escapeHtml(qid)}" value="${escapeHtml(opt)}" class="accent-indigo-600 cbt-ans-radio ${hideOpt ? 'cbt-hidden-opt' : ''} shrink-0" data-qid="${escapeHtml(qid)}" />
                        <span class="cbt-opt-label flex items-center gap-2 font-medium" ${hideOpt ? `data-letter="${letter}"` : ''} data-full="${escapeHtml(opt)}">${hideOpt ? formatCleanOptLabelHtml(letter, opt, false) : fastHtml(opt)}</span>
                      </label>
                    `;
                  }).join('')}
                </div>
              ` : isInlineGap ? '' : `
                <input type="text" name="cbt-q-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}" placeholder="Nhập đáp án (${idx + 1})..." class="studio-input cbt-ans-text w-full px-3 py-2 text-sm" />
              `}
              <div class="cbt-q-feedback hidden text-xs p-2.5 rounded-lg"></div>
            </div>
          `;
        }).join('')}
      </div>
    `;

    const bottomDock = document.getElementById('cbt-bottom-palette');
    if (bottomDock) {
      bottomDock.innerHTML = questions.length ? `
        <div id="cbt-palette-bar" class="p-3 rounded-2xl bg-[var(--bg-elevated-solid)]/95 backdrop-blur-md border border-[var(--border-strong)] shadow-lg space-y-1.5">
          <div class="flex items-center justify-between text-[11px] font-mono text-theme-muted">
            <span>${activeExam?.content?.renderer === "aptis_reading_parts" ? "Chọn mục đọc" : `Bảng câu hỏi (${questions.length} câu)`} — Bấm số để nhảy nhanh</span>
            <span><span class="text-emerald-600 font-bold">● Đã làm</span> • <span class="text-amber-600 font-bold">⚑ Xem lại</span></span>
          </div>
          <div class="flex flex-wrap gap-1 max-h-24 overflow-y-auto">
            ${questions.map((q, idx) => {
              const qid = q.id || `q${idx + 1}`;
              return `<button type="button" class="cbt-pal-pill w-7 h-7 rounded-lg text-[11px] font-mono font-bold surface-subtle hover:border-indigo-500 transition" data-qid="${escapeHtml(qid)}">${idx + 1}</button>`;
            }).join('')}
          </div>
        </div>
      ` : '';
    }

    const qById = new Map(questions.map((q, idx) => [String(q.id || `q${idx + 1}`), q]));
    const palScope = document.getElementById('cbt-shell') || rightPane;
    const refreshPalette = () => {
      let answeredTotal = 0;
      palScope.querySelectorAll('.cbt-pal-pill').forEach((pill) => {
        const qid = pill.dataset.qid;
        const radioChecked = Boolean(rightPane.querySelector(`input[type="radio"][name="cbt-q-${qid}"]:checked`));
        const textEl = rightPane.querySelector(`input[type="text"][name="cbt-q-${qid}"]`);
        const selEl = rightPane.querySelector(`select[name="cbt-q-${qid}"]`);
        const reEl = rightPane.querySelector(`input.cbt-ans-reorder[data-qid="${qid}"]`);
        const textFilled = Boolean((textEl && textEl.value.trim()) || (selEl && selEl.value.trim()) || (reEl && reEl.dataset.touched === '1'));
        const answered = radioChecked || textFilled;
        if (answered) answeredTotal++;
        const flagged = flaggedSet.has(qid);
        pill.classList.toggle('!bg-emerald-600', answered && !flagged);
        pill.classList.toggle('!text-white', answered || flagged);
        pill.classList.toggle('!bg-amber-500', flagged);
      });
      const progEl = document.getElementById('toeic-lst-progress');
      if (progEl) progEl.textContent = `${answeredTotal}/${questions.length} câu`;
    };

    rightPane.querySelectorAll('.cbt-play-q-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniTTS.playNeuralTts(btn.dataset.audio || '', 'US', isStrictToeic ? '0%' : audioRate, null, 'TOEIC Audio');
      });
    });

    rightPane.querySelectorAll('.cbt-ans-radio').forEach((radio) => {
      radio.addEventListener('change', () => {
        refreshPalette();
        if (isPracticeToeic) {
          const card = radio.closest('.cbt-q-card');
          const q = qById.get(String(radio.dataset.qid || ''));
          revealCardListeningDetails(card, q, true);
        }
      });
    });
    rightPane.querySelectorAll('.cbt-ans-select').forEach((sel) => {
      sel.addEventListener('change', refreshPalette);
    });
    rightPane.querySelectorAll('.cbt-ans-text').forEach((inp) => {
      inp.addEventListener('input', refreshPalette);
    });
    rightPane.querySelectorAll('.cbt-zoom-img').forEach((img) => {
      img.addEventListener('click', () => openPhotoZoom(img.dataset.zoom, img.dataset.cap));
    });
    rightPane.querySelectorAll('.cbt-reorder-list').forEach((listEl) => {
      const qid = listEl.dataset.qid;
      const syncReorderVal = () => {
        const vals = Array.from(listEl.querySelectorAll('.cbt-reorder-item')).map((el) => el.dataset.val || '');
        const hid = rightPane.querySelector(`input.cbt-ans-reorder[data-qid="${qid}"]`);
        if (hid) {
          hid.value = vals.join('|');
          hid.dataset.touched = '1';
          hid.dispatchEvent(new Event('input', { bubbles: true }));
        }
        refreshPalette();
      };
      listEl.addEventListener('click', (e) => {
        const up = e.target.closest('.cbt-move-up');
        const dn = e.target.closest('.cbt-move-dn');
        const item = e.target.closest('.cbt-reorder-item');
        if (!item) return;
        if (up && item.previousElementSibling) {
          listEl.insertBefore(item, item.previousElementSibling);
          syncReorderVal();
        } else if (dn && item.nextElementSibling) {
          listEl.insertBefore(item.nextElementSibling, item);
          syncReorderVal();
        }
      });
      let dragSrc = null;
      listEl.querySelectorAll('.cbt-reorder-item').forEach((it) => {
        it.addEventListener('dragstart', () => { dragSrc = it; });
        it.addEventListener('dragover', (ev) => ev.preventDefault());
        it.addEventListener('drop', (ev) => {
          ev.preventDefault();
          if (dragSrc && dragSrc !== it) {
            listEl.insertBefore(dragSrc, it);
            syncReorderVal();
          }
        });
      });
    });
    rightPane.querySelectorAll('.cbt-flag-btn').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(flaggedSet.has(btn.dataset.qid)));
      btn.classList.toggle('!text-amber-600', flaggedSet.has(btn.dataset.qid));
      btn.addEventListener('click', () => {
        const qid = btn.dataset.qid;
        if (flaggedSet.has(qid)) flaggedSet.delete(qid);
        else flaggedSet.add(qid);
        if (window.isExamLocked) saveExamSession({ reviewFlags: [...flaggedSet] });
        btn.setAttribute('aria-pressed', String(flaggedSet.has(qid)));
        btn.classList.toggle('!bg-amber-500/20', flaggedSet.has(qid));
        btn.classList.toggle('!text-amber-600', flaggedSet.has(qid));
        refreshPalette();
      });
    });
    palScope.addEventListener('answers-restored', () => {
      refreshPalette();
      if (isPracticeToeic) {
        rightPane.querySelectorAll('input.cbt-ans-radio:checked').forEach((radio) => {
          const card = radio.closest('.cbt-q-card');
          const q = qById.get(String(radio.dataset.qid || ''));
          revealCardListeningDetails(card, q, true);
        });
      }
    });
    refreshPalette();
    palScope.querySelectorAll('.cbt-pal-pill').forEach((pill) => {
      pill.addEventListener('click', () => {
        document.getElementById(`cbt-card-${pill.dataset.qid}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });
  }

  /* ---------------- Writing Workspace (SVG Charts + 4-Tab TA/CC/LR/GR Rubric + Red-Pen AI Clinic) ---------------- */
  function bindMicrophoneCheck(buttonId) {
    const button = document.getElementById(buttonId);
    if (!button) return;
    let busy = false;
    button.onclick = async () => {
      if (busy) return;
      busy = button.disabled = true;
      let stream, context, timer;
      const label = button.textContent;
      const preview = document.createElement('audio');
      preview.controls = true;
      button.parentElement.querySelector('audio[data-mic-check]')?.remove();
      try {
        window.OmniTTS.stop();
        stream = await navigator.mediaDevices.getUserMedia({audio:true});
        if (!button.isConnected) return;
        context = new AudioContext();
        await context.resume();
        const analyser = context.createAnalyser();
        context.createMediaStreamSource(stream).connect(analyser);
        const waveform = new Float32Array(analyser.fftSize);
        const recorder = new MediaRecorder(stream);
        const chunks = [];
        let signal = false;
        const sample = await new Promise((resolve, reject) => {
          recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
          recorder.onerror = () => reject(new Error('Không thể ghi âm.'));
          recorder.onstop = () => resolve(new Blob(chunks, {type:recorder.mimeType}));
          recorder.start();
          const until = performance.now() + 3000;
          timer = setInterval(() => {
            analyser.getFloatTimeDomainData(waveform);
            const peak = waveform.reduce((n, v) => Math.max(n, Math.abs(v)), 0);
            signal ||= peak > 0.003;
            button.textContent = `Hãy nói · mức micro ${Math.round(100 * peak)}%`;
            if (!button.isConnected || performance.now() >= until) {
              clearInterval(timer);
              if (recorder.state !== 'inactive') recorder.stop();
            }
          }, 80);
        });
        if (!button.isConnected) return;
        if (!sample.size || !signal) throw new Error('Chưa nhận được tín hiệu. Hãy kiểm tra micro và thử lại.');
        const url = URL.createObjectURL(sample);
        preview.dataset.micCheck = '1';
        preview.setAttribute('aria-label', 'Nghe lại mẫu micro');
        preview.src = url;
        button.after(preview);
        const observer = new MutationObserver(() => {
          if (preview.isConnected) return;
          preview.pause();
          URL.revokeObjectURL(url);
          observer.disconnect();
        });
        observer.observe(document.body, {childList:true, subtree:true});
        toast('Đã thu mẫu. Nhấn phát để nghe lại.', 'success');
      } catch (err) {
        toast(err.name === 'NotAllowedError' ? 'Trình duyệt chưa cấp quyền micro.' : err.message, 'warning');
      } finally {
        clearInterval(timer);
        stream?.getTracks().forEach(track => track.stop());
        context?.close().catch(() => {});
        busy = button.disabled = false;
        button.textContent = label;
      }
    };
  }

  function renderListeningComponent(left, right, content, questions, session) {
    renderObjectiveQuestions(right, questions);
    const cards = [...right.querySelectorAll('.cbt-q-card')];
    const tasks = [...new Set(questions.map(q => q.task))];
    const plays = {...session?.recordingPlays};
    const show = task => {
      window.OmniTTS.stop();
      const idx = tasks.indexOf(task);
      const clips = content.recordings.filter(c => c.task === task);
      cards.forEach((card, i) => { card.hidden = questions[i].task !== task; });
      left.innerHTML = `<h3>Part ${clips[0].number} · Task ${task}</h3>
        <p>Giọng tổng hợp · Tối đa ${content.max_plays} lượt cho mỗi bản ghi.</p>
        <div class="flex flex-wrap gap-2">${clips.map((c,i) =>
          `<button data-clip="${i}" class="pill-tab"></button>`).join('')}</div>
        <p role="status"></p><button data-prev class="pill-tab">← Trước</button>
        <button data-next class="pill-tab">Tiếp →</button>`;
      const buttons = [...left.querySelectorAll('[data-clip]')];
      const refresh = () => buttons.forEach((btn,i) => {
        const n = plays[clips[i].id] || 0;
        btn.disabled = n >= content.max_plays || !window.isExamLocked;
        btn.textContent = `Phát ${clips.length > 1 ? '· Speaker '+(i+1) : ''} (${n}/${content.max_plays})`;
      });
      refresh();
      buttons.forEach((btn,i) => btn.onclick = () => {
        if (btn.disabled || !window.isExamLocked) return;
        buttons.forEach(b => { b.disabled = true; });
        const clip = clips[i];
        const audio = window.OmniTTS.playUrl(clip.url, '', 'en', 1, refresh, 'Aptis Listening');
        audio.addEventListener('playing', () => {
          if (!btn.isConnected || !window.isExamLocked) return;
          plays[clip.id] = (plays[clip.id] || 0) + 1;
          saveExamSession({recordingPlays: plays});
          left.querySelector('[role=status]').textContent = `Đang phát · ${plays[clip.id]}/${content.max_plays}`;
        }, {once:true});
        audio.addEventListener('playback-failed', () => {
          if (btn.isConnected) left.querySelector('[role=status]').textContent = 'Lỗi âm thanh. Hãy thử lại.';
          refresh();
        }, {once:true});
      });
      const prev = left.querySelector('[data-prev]'), next = left.querySelector('[data-next]');
      prev.disabled = idx === 0;
      next.disabled = idx === tasks.length - 1;
      prev.onclick = () => show(tasks[idx-1]);
      next.onclick = () => show(tasks[idx+1]);
      if (window.isExamLocked) saveExamSession({listeningTask: task});
      else clips.forEach(c => {
        const transcript = document.createElement('p');
        transcript.textContent = c.transcript;
        left.append(transcript);
      });
    };
    document.querySelectorAll('.cbt-pal-pill').forEach((p,i) => p.onclick = () => show(questions[i].task));
    show(tasks.includes(session?.listeningTask) ? session.listeningTask : tasks[0]);
  }

  function renderRecordedListening(left, right, content, questions, session) {
    renderObjectiveQuestions(right, questions);
    const id = content.recording_id;
    let plays = session?.recordingPlays?.[id] || 0;
    left.innerHTML = `<p>Bản ghi giọng tổng hợp · Part 1</p>
      <button id="aptis-listen" class="pill-tab">Phát bản ghi</button>
      <p role="status" id="aptis-listen-status"></p>`;
    const button = left.querySelector('button');
    const status = left.querySelector('[role=status]');
    const update = () => {
      status.textContent = `${plays}/${content.max_plays} lượt phát`;
      button.disabled = plays >= content.max_plays;
    };
    update();
    button.onclick = () => {
      if (button.disabled || !window.isExamLocked) return;
      button.disabled = true;
      const player = window.OmniTTS.playUrl(content.audio_url, '', 'en', 1, update, 'Aptis Listening');
      player.addEventListener('playing', () => {
        plays++;
        saveExamSession({ recordingPlays: { [id]: plays } });
        status.textContent = `Đang phát · ${plays}/${content.max_plays}`;
      }, { once: true });
      player.addEventListener('playback-failed', () => {
        update();
        status.textContent += ' · Lỗi âm thanh';
      }, { once: true });
    };
  }

  function renderAptisReading(left, right, questions, content, session) {
    renderObjectiveQuestions(right, questions);
    const screens = [...new Set(questions.map(q => q.screen))];
    const cards = [...right.querySelectorAll('.cbt-q-card')];
    const pills = [...document.querySelectorAll('.cbt-pal-pill')];
    right.firstElementChild.querySelector('span').textContent = 'Reading · 29 câu trả lời trong hợp phần đầy đủ';
    const note = document.createElement('article');
    note.className = 'aptis-note';
    cards[0].before(note);
    questions.forEach((q, i) => {
      if (q.number !== 1) return;
      const [before, after] = q.question.split('___');
      const select = cards[i].querySelector('select');
      select.setAttribute('aria-label', q.question);
      const flag = cards[i].querySelector('.cbt-flag-btn');
      cards[i].replaceChildren(before, select, after, flag, ' ');
      note.append(cards[i]);
    });
    left.innerHTML = `<nav aria-label="Reading parts" class="flex flex-wrap gap-2">${screens.map(s =>
      `<button class="pill-tab" data-screen="${s}">Part ${s}</button>`).join('')}</nav>
      <article class="space-y-3 leading-relaxed"></article>
      <button class="pill-tab" data-prev>← Trước</button> <button class="pill-tab" data-next>Tiếp →</button>`;
    let current;
    const show = screen => {
      current = screens.indexOf(screen);
      note.hidden = screen !== '1';
      cards.forEach((card, i) => { card.hidden = questions[i].screen !== screen; });
      left.querySelector('article').innerHTML = screen === '3'
        ? Object.entries(content.people).map(([name, opinion]) => `<p><strong>${escapeHtml(name)}</strong> · ${escapeHtml(opinion)}</p>`).join('')
        : screen === '4' ? content.paragraphs.map((p,i) => `<p><strong>${i || 'Introduction'}</strong> · ${escapeHtml(p)}</p>`).join('')
        : screen === '1' ? 'A note from the library coordinator to the volunteers. Complete the five gaps.' : 'Keep the first sentence fixed. Move the other five sentences into order.';
      left.querySelector('[data-prev]').disabled = current === 0;
      left.querySelector('[data-next]').disabled = current === screens.length - 1;
      left.querySelectorAll('[data-screen]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.screen === screen)));
      left.scrollTop = right.scrollTop = 0;
      if (window.isExamLocked) saveExamSession({ readingScreen: screen });
    };
    left.querySelectorAll('[data-screen]').forEach(button => button.onclick = () => show(button.dataset.screen));
    left.querySelector('[data-prev]').onclick = () => show(screens[current - 1]);
    left.querySelector('[data-next]').onclick = () => show(screens[current + 1]);
    pills.forEach((pill, i) => pill.onclick = () => {
      show(questions[i].screen);
      cards[i].scrollIntoView({block:'nearest'});
    });
    show(screens.includes(session?.readingScreen) ? session.readingScreen : screens[0]);
  }

  function renderCorePractice(left, right, questions, session) {
    const screens = [...new Set(questions.map(q => q.screen))];
    left.innerHTML = `<h3 class="text-lg font-bold">Grammar &amp; Vocabulary</h3>
      <p>${questions.length} câu trả lời · ${screens.length} màn hình</p>
      <p id="core-instruction"></p>
      <div class="flex flex-wrap gap-2">
        <button id="core-prev" class="pill-tab">← Trước</button>
        <button id="core-next" class="pill-tab">Tiếp →</button>
      </div>`;
    renderObjectiveQuestions(right, questions);
    const cards = [...right.querySelectorAll('.cbt-q-card')];
    const pills = [...document.querySelectorAll('.cbt-pal-pill')];
    const prev = left.querySelector('#core-prev');
    const next = left.querySelector('#core-next');
    let current;
    function show(screen, focusIndex) {
      current = screens.indexOf(screen);
      questions.forEach((q, idx) => {
        cards[idx].hidden = q.screen !== screen;
        pills[idx]?.setAttribute('aria-current', q.screen === screen ? 'step' : 'false');
      });
      const first = questions.findIndex(q => q.screen === screen);
      const q = questions[first];
      left.querySelector('#core-instruction').textContent =
        `${q.part} · ${current + 1}/${screens.length}. ${q.instruction || 'Chọn đáp án hoàn thành câu.'}`;
      prev.disabled = current === 0;
      next.disabled = current === screens.length - 1;
      if (focusIndex !== undefined) cards[focusIndex ?? first].querySelector('select, input[type=radio]')?.focus();
      if (window.isExamLocked) saveExamSession({ coreScreen: screen });
    }
    prev.onclick = () => show(screens[current - 1], null);
    next.onclick = () => show(screens[current + 1], null);
    pills.forEach((pill, idx) => pill.addEventListener('click', () => show(questions[idx].screen, idx)));
    show(screens.includes(session?.coreScreen) ? session.coreScreen : screens[0]);
  }

  function renderAptisWritingFields(left, right, questions, content, session) {
    const parts = [...new Set(questions.map(q => q.number))];
    const flags = new Set(session?.writingFlags || []);
    left.innerHTML = `
      <h3 class="text-lg font-bold">Bối cảnh bài viết</h3>
      <p class="leading-relaxed">${escapeHtml(content.prompt)}</p>
      <nav aria-label="Các phần viết" class="flex flex-wrap gap-2">
        ${parts.map(p => `<button class="pill-tab" data-part="${p}">Part ${p}</button>`).join('')}
      </nav>`;
    right.innerHTML = parts.map(part => `
      <section data-writing-part="${part}" class="space-y-4">
        <h3 tabindex="-1" class="font-bold">Writing · Part ${part}</h3>
        ${questions.filter(q => q.number === part).map(q => {
          const id = escapeHtml(q.id);
          const [min, max] = q.word_range;
          return `<div class="space-y-2">
            <label class="block" for="response-${id}">${escapeHtml(q.question)}</label>
            <textarea id="response-${id}" name="cbt-q-${id}" rows="${min === 1 ? 2 : 5}"
              aria-describedby="count-${id}" class="studio-input w-full p-3"></textarea>
            <div class="flex flex-wrap justify-between gap-2 text-xs">
              <span id="count-${id}">0 từ · mục tiêu ${min}–${max}</span>
              <label><input type="checkbox" data-flag="${id}" ${flags.has(q.id) ? 'checked' : ''}> Xem lại</label>
            </div></div>`;
        }).join('')}
      </section>`).join('') + `
        <div class="flex justify-between gap-3">
          <button id="writing-prev" class="pill-tab">← Phần trước</button>
          <button id="writing-next" class="pill-tab">Phần tiếp →</button>
        </div>`;
    let current;
    const show = (part, focus = true) => {
      current = part;
      for (const section of right.querySelectorAll('[data-writing-part]')) {
        section.hidden = Number(section.dataset.writingPart) !== part;
        if (focus && !section.hidden) section.querySelector('h3').focus();
      }
      left.querySelectorAll('[data-part]').forEach(btn => {
        btn.setAttribute('aria-pressed', String(Number(btn.dataset.part) === part));
        btn.classList.toggle('active', Number(btn.dataset.part) === part);
      });
      right.querySelector('#writing-prev').disabled = part === parts[0];
      right.querySelector('#writing-next').disabled = part === parts.at(-1);
      if (window.isExamLocked) saveExamSession({ writingPart: part });
    };
    left.querySelectorAll('[data-part]').forEach(btn => btn.onclick = () => show(Number(btn.dataset.part)));
    right.querySelector('#writing-prev').onclick = () => show(parts[parts.indexOf(current) - 1]);
    right.querySelector('#writing-next').onclick = () => show(parts[parts.indexOf(current) + 1]);
    for (const q of questions) {
      const [min, max] = q.word_range;
      const field = document.getElementById(`response-${q.id}`);
      field.addEventListener('input', () => {
        const words = (field.value.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
        const guidance = words > max ? ' · vượt mục tiêu' : (words && words < min ? ' · dưới mục tiêu' : '');
        document.getElementById(`count-${q.id}`).textContent = `${words} từ · mục tiêu ${min}–${max}${guidance}`;
      });
    }
    right.addEventListener('change', event => {
      const id = event.target.dataset.flag;
      if (!id || !window.isExamLocked) return;
      if (event.target.checked) flags.add(id);
      else flags.delete(id);
      saveExamSession({ writingFlags: [...flags] });
    });
    show(parts.includes(session?.writingPart) ? session.writingPart : parts[0], false);
  }

  function renderToeicWriting(left, right, questions, saved) {
    const esc = escapeHtml;
    const flags = new Set(saved?.toeicWritingFlags || []);
    let index = Math.max(0, questions.findIndex(q => q.id === saved?.toeicWritingId));
    left.innerHTML = '<nav class="ielts-task-nav" aria-label="Question navigation"></nav><article class="ielts-task-prompt"></article>';
    right.innerHTML = questions.map(q => `<section class="ielts-response" data-response-id="${esc(q.id)}"><label for="essay-${esc(q.id)}">Question ${Number(q.display_number)}</label><textarea id="essay-${esc(q.id)}" class="studio-input ielts-essay" name="cbt-q-${esc(q.id)}" spellcheck="false" autocomplete="off"></textarea><output aria-live="polite">0 words</output></section>`).join('') + '<nav class="ielts-writing-actions"><button type="button" class="pill-tab" id="tw-prev">← Previous</button><button type="button" class="pill-tab" id="tw-flag">Đánh dấu</button><button type="button" class="pill-tab" id="tw-next">Next →</button></nav>';
    const nav = left.querySelector('nav');
    const fields = [...right.querySelectorAll('[data-response-id]')];
    function show(i) {
      if (i < 0 || i >= questions.length) return;
      index = i;
      const q = questions[i];
      left.querySelector('article').innerHTML = `<h3>Question ${Number(q.display_number)} · ${['', 'Picture sentence', 'Email response', 'Opinion essay'][q.number] || ''}</h3><p style="white-space:pre-wrap">${esc(q.question)}</p>${(q.photos || []).map(p => `<figure><img class="master-practice-photo" src="${esc(p.url)}" alt="Practice photograph"><figcaption>${esc(p.credit)} · ${esc(p.license)}</figcaption></figure>`).join('')}${q.keywords ? '<p><strong>Required words: ' + q.keywords.map(esc).join(' / ') + '</strong></p>' : ''}${q.target_words ? '<p>Suggested target: ' + Number(q.target_words) + ' words.</p>' : ''}`;
      fields.forEach((field, j) => { field.hidden = j !== i; });
      right.querySelector('#tw-prev').disabled = i === 0;
      right.querySelector('#tw-next').disabled = i === questions.length - 1;
      right.querySelector('#tw-flag').setAttribute('aria-pressed', String(flags.has(q.id)));
      [...nav.children].forEach((b, j) => { b.classList.toggle('active', j === i); b.textContent = questions[j].display_number + (flags.has(questions[j].id) ? ' ⚑' : ''); });
      if (window.isExamLocked) saveExamSession({ toeicWritingId: q.id, toeicWritingFlags: [...flags] });
    }
    questions.forEach((q, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'pill-tab';
      b.onclick = () => show(i);
      nav.append(b);
      const f = fields[i];
      f.querySelector('textarea').addEventListener('input', () => { f.querySelector('output').textContent = (f.querySelector('textarea').value.trim().match(/\S+/g) || []).length + ' words'; });
    });
    right.querySelector('#tw-prev').onclick = () => show(index - 1);
    right.querySelector('#tw-next').onclick = () => show(index + 1);
    right.querySelector('#tw-flag').onclick = () => { const q = questions[index]; flags.has(q.id) ? flags.delete(q.id) : flags.add(q.id); show(index); };
    show(index);
    left.closest('#cbt-split-container')?.classList.add('ielts-writing-room');
  }

  function renderIeltsWritingPair(left, right, questions, saved) {
    if (!questions.length) { left.textContent = 'Bài luyện chưa có nội dung.'; return; }
    const flags = new Set(saved?.ieltsWritingFlags || []);
    const countWords = value => (String(value).trim().match(/\S+/g) || []).length;
    left.innerHTML = '<nav class="ielts-task-nav" aria-label="Writing tasks"></nav><article class="ielts-task-prompt"></article>';
    right.innerHTML = questions.map(q => `<section data-ielts-task="${Number(q.number)}" class="ielts-response">
      <label for="essay-${escapeHtml(q.id)}"><strong>Task ${Number(q.number)}</strong> · At least ${Number(q.min_words)} words</label>
      <textarea id="essay-${escapeHtml(q.id)}" class="studio-input ielts-essay" name="cbt-q-${escapeHtml(q.id)}" aria-describedby="words-${escapeHtml(q.id)} target-${escapeHtml(q.id)}" spellcheck="false" autocorrect="off" autocapitalize="off" autocomplete="off"></textarea>
      <div class="ielts-word-row"><output id="words-${escapeHtml(q.id)}">0 words</output><span id="target-${escapeHtml(q.id)}">Minimum ${Number(q.min_words)} words</span></div></section>`).join('') +
      '<nav class="ielts-writing-actions" aria-label="Task navigation"><button type="button" id="ielts-task-prev" class="pill-tab">← Previous</button><button type="button" id="ielts-task-flag" class="pill-tab" aria-pressed="false">Đánh dấu</button><button type="button" id="ielts-task-next" class="pill-tab">Next →</button></nav>';
    const nav = left.querySelector('nav');
    const prev = right.querySelector('#ielts-task-prev'), next = right.querySelector('#ielts-task-next'), flag = right.querySelector('#ielts-task-flag');
    let active = 0;
    function renderTableHtml(tbl) {
      if (!tbl || !Array.isArray(tbl.rows)) return '';
      const hdrs = (tbl.headers || []).map(h => `<th class="p-2 border border-[var(--border-glass)] text-left bg-[var(--bg-subtle)]">${escapeHtml(h)}</th>`).join('');
      const body = tbl.rows.map(r => `<tr>${r.map(c => `<td class="p-2 border border-[var(--border-glass)]">${escapeHtml(c)}</td>`).join('')}</tr>`).join('');
      return `<div class="overflow-x-auto my-2">${tbl.caption ? `<div class="text-xs font-bold mb-1">${escapeHtml(tbl.caption)}</div>` : ''}<table class="w-full text-xs border-collapse border border-[var(--border-glass)]"><thead><tr>${hdrs}</tr></thead><tbody>${body}</tbody></table></div>`;
    }
    function refresh() {
      nav.querySelectorAll('button').forEach((button, i) => {
        const q = questions[i], n = countWords(right.querySelector('#essay-' + CSS.escape(q.id)).value);
        button.textContent = `Task ${q.number}${flags.has(q.id) ? ' ⚑' : ''} · ${n} từ`;
        button.setAttribute('aria-pressed', String(i === active));
      });
      flag.setAttribute('aria-pressed', String(flags.has(questions[active].id)));
      flag.textContent = flags.has(questions[active].id) ? 'Bỏ đánh dấu' : 'Đánh dấu';
    }
    function show(number) {
      active = questions.findIndex(item => Number(item.number) === Number(number));
      if (active < 0) active = 0;
      const q = questions[active], steps = q.steps?.map(escapeHtml);
      const figure = q.figure_url ? `<figure class="ielts-writing-figure"><img src="${escapeHtml(q.figure_url)}" alt="${escapeHtml(q.figure_alt || 'Task 1 figure')}"><figcaption>Original practice figure · illustrative data</figcaption></figure>` : steps?.length === 6 ? `<figure class="writing-process"><figcaption>Appliance donation and repair</figcaption>
        <div class="process-node">${steps[0]}</div><div aria-hidden="true" class="process-arrow">↓</div><div class="process-node">${steps[1]}</div><div aria-hidden="true" class="process-arrow">↓</div><div class="process-node process-decision">Is repair feasible?</div>
        <div class="writing-branches"><section><strong>Yes · Repair feasible</strong><p>${steps[2]}</p><div aria-hidden="true">↓</div><p>${steps[3]}</p><div aria-hidden="true">↓</div><p>${steps[4]}</p></section>
        <section><strong>No · Repair infeasible</strong><p>${steps[5]}</p></section></div></figure>` : '';
      const chartHtml = q.chart_spec ? renderSvgChartFromSpec(q.chart_spec) : '';
      const tableHtml = q.table ? renderTableHtml(q.table) : '';
      const regBadge = q.register ? `<span class="inline-block px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-indigo-500/15 text-indigo-600 font-bold mb-1">Register: ${escapeHtml(q.register)}</span>` : '';
      left.querySelector('article').innerHTML = `${regBadge}<h3>Writing Task ${Number(q.number)}</h3><p>${escapeHtml(q.question)}</p>
        ${q.bullets ? '<ul>'+q.bullets.map(b=>'<li>'+escapeHtml(b)+'</li>').join('')+'</ul><p>Write at least 150 words. You do not need to write any addresses.</p>' : ''}${chartHtml}${tableHtml}${figure}
        <small>Suggested time · ${Number(q.guidance_minutes)} minutes · At least ${Number(q.min_words)} words</small>`;
      right.querySelectorAll('[data-ielts-task]').forEach(el => { el.hidden = Number(el.dataset.ieltsTask) !== Number(q.number); });
      prev.disabled = active === 0;
      next.disabled = active === questions.length - 1;
      refresh();
      if (window.isExamLocked) saveExamSession({ ieltsWritingTask: q.number });
    }
    questions.forEach(q => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'pill-tab';
      button.value = q.number;
      button.onclick = () => show(q.number);
      nav.append(button);
      const field = right.querySelector('#essay-' + CSS.escape(q.id));
      const update = () => {
        const count = countWords(field.value);
        right.querySelector('#words-' + CSS.escape(q.id)).textContent = count + ' words';
        right.querySelector('#target-' + CSS.escape(q.id)).textContent = count >= q.min_words ? 'Đạt số từ tối thiểu' : `Còn thiếu ${q.min_words - count} từ`;
        refresh();
      };
      field.addEventListener('input', update);
    });
    prev.onclick = () => show(questions[active - 1]?.number);
    next.onclick = () => show(questions[active + 1]?.number);
    flag.onclick = () => { const id = questions[active].id; flags.has(id) ? flags.delete(id) : flags.add(id); refresh(); if (window.isExamLocked) saveExamSession({ ieltsWritingFlags: [...flags] }); };
    show(saved?.ieltsWritingTask || questions[0].number);
    left.closest('#cbt-split-container')?.classList.add('ielts-writing-room');
  }

  function renderToeicWriting8(left, right, questions, saved) {
    left.innerHTML = '<nav aria-label="TOEIC Writing tasks" class="flex flex-wrap gap-1.5 pb-3 border-b border-[var(--border-glass)]"></nav><article class="pt-3 space-y-3"></article>';
    right.innerHTML = questions.map(q => `<section data-toeic-wr="${q.number}" class="space-y-2">
      <div class="flex items-center justify-between gap-2">
        <label for="toeic-wr-${q.id}" class="text-sm font-bold text-theme-primary">Question ${q.number} · ${escapeHtml(q.task_type || '')}</label>
        <output id="words-${q.id}" class="font-mono text-xs px-2.5 py-0.5 rounded-full surface-subtle">0 words (min ${q.min_words || 5})</output>
      </div>
      <textarea id="toeic-wr-${q.id}" rows="${q.number <= 5 ? 4 : 12}" class="studio-input w-full p-3 text-sm leading-relaxed" name="cbt-q-${q.id}" placeholder="Nhập câu trả lời Question ${q.number} tại đây..."></textarea>
    </section>`).join('');
    const nav = left.querySelector('nav');
    function show(num) {
      const q = questions.find(item => item.number === num) || questions[0];
      const photosHtml = (q.photos || []).map((p, idx) => `
        <figure class="space-y-1">
          <img src="${escapeHtml(p.url)}" alt="TOEIC Writing Photo ${q.number}-${idx + 1}" class="max-h-56 w-auto rounded-xl border border-[var(--border-glass)] object-contain" />
          <figcaption class="text-[11px] font-mono text-theme-muted">${escapeHtml(p.credit || '')} · ${escapeHtml(p.license || '')}</figcaption>
        </figure>
      `).join('');
      const kwHtml = (q.keywords || []).length
        ? `<div class="flex flex-wrap items-center gap-2 p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/25"><span class="text-xs font-bold text-indigo-600">Từ bắt buộc:</span>${q.keywords.map(k => `<span class="px-2.5 py-0.5 rounded-full bg-white dark:bg-slate-900 font-mono text-xs font-bold border border-indigo-500/30">${escapeHtml(k)}</span>`).join('')}</div>`
        : '';
      const emailHtml = q.email_body
        ? `<div class="p-3.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-1.5 text-xs"><div class="font-mono text-theme-muted">From: ${escapeHtml(q.email_from || '')}</div><div class="font-bold text-theme-primary">Subject: ${escapeHtml(q.email_subject || '')}</div><p class="whitespace-pre-line text-sm text-theme-secondary pt-1">${escapeHtml(q.email_body)}</p></div>`
        : '';
      left.querySelector('article').innerHTML = `
        <div class="text-xs font-mono uppercase text-emerald-600">Question ${q.number} / ${questions.length} · ${escapeHtml(q.task_type || '')}</div>
        <p class="text-sm text-theme-primary leading-relaxed font-medium">${escapeHtml(q.question)}</p>
        ${kwHtml}${photosHtml}${emailHtml}
        <div class="text-xs font-mono text-theme-muted">Gợi ý: ${q.guidance_minutes || 2} phút · Tối thiểu ${q.min_words || 5} từ</div>
      `;
      right.querySelectorAll('[data-toeic-wr]').forEach(el => { el.hidden = Number(el.dataset.toeicWr) !== q.number; });
      nav.querySelectorAll('button').forEach(btn => btn.classList.toggle('active', Number(btn.dataset.num) === q.number));
      saveExamSession({ toeicWritingQ: q.number });
    }
    questions.forEach(q => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'pill-tab text-xs';
      btn.dataset.num = q.number;
      btn.textContent = `Q${q.number}`;
      btn.onclick = () => show(q.number);
      nav.append(btn);
      const field = right.querySelector('#toeic-wr-' + q.id);
      field.oninput = () => {
        const wc = (field.value.trim().match(/\S+/g) || []).length;
        right.querySelector('#words-' + q.id).textContent = `${wc} words (min ${q.min_words || 5})`;
      };
    });
    show(saved?.toeicWritingQ || 1);
  }

  function renderCambridgeListening(left, right, exam, content, questions, saved) {
    const parts = [1, 2, 3, 4, 5];
    const partNames = content.part_titles || {
      1: 'Part 1 · 5 Short Conversations',
      2: 'Part 2 · Gap Fill Notes',
      3: 'Part 3 · Longer Informal Dialogue',
      4: 'Part 4 · 5 Short Monologues',
      5: 'Part 5 · Matching Discussion',
    };
    const transcript = Array.isArray(content.transcript) ? content.transcript : [];
    left.innerHTML = `
      <nav aria-label="Cambridge Listening parts" class="flex flex-wrap gap-1.5 pb-3 border-b border-[var(--border-glass)]"></nav>
      <div id="cam-lst-player" class="pt-3 space-y-3"></div>
    `;
    right.innerHTML = questions.map((q, idx) => {
      const pNum = Number(q.part || 1);
      const qid = escapeHtml(q.id || `q${idx + 1}`);
      const opts = (q.options || []).map((opt, oi) => `
        <label class="flex items-start gap-2.5 p-2 rounded-xl border border-[var(--border-glass)] hover:border-indigo-500/50 cursor-pointer text-xs sm:text-sm">
          <input type="radio" name="cbt-q-${qid}" value="${escapeHtml(opt)}" class="mt-0.5 accent-indigo-600" />
          <span><strong>${'ABC'[oi] || oi + 1}.</strong> ${escapeHtml(opt)}</span>
        </label>
      `).join('');
      return `
        <div class="cbt-q-card glass-card p-3.5 space-y-2" data-cam-lst-part="${pNum}" data-qid="${qid}">
          <div class="text-sm font-semibold text-theme-primary">${idx + 1}. ${escapeHtml(q.question)}</div>
          <div class="space-y-1.5">${opts}</div>
          <div class="cbt-q-feedback hidden p-2.5 rounded-xl text-xs"></div>
        </div>
      `;
    }).join('');

    const nav = left.querySelector('nav');
    const player = left.querySelector('#cam-lst-player');
    function showPart(pNum) {
      const seg = transcript.find((t) => Number(t.part) === pNum) || transcript[pNum - 1] || {};
      const audioSrc = seg.audio_url || content.audio_url || '';
      player.innerHTML = `
        <div class="p-4 rounded-2xl surface-subtle border border-sky-500/30 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h3 class="text-sm font-bold text-theme-primary">${escapeHtml(partNames[String(pNum)] || partNames[pNum] || `Part ${pNum}`)}</h3>
            <span class="px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-700 text-[10px] font-bold">25Q · Part ${pNum}/5</span>
          </div>
          ${audioSrc ? `<audio controls preload="none" src="${escapeHtml(audioSrc)}" class="w-full h-9"></audio>` : ''}
          <div class="flex flex-wrap items-center gap-2">
            <button type="button" id="cam-lst-tts" class="btn-primary-gradient px-4 py-1.5 text-xs font-bold">🔊 Nghe thoại Part ${pNum} (TTS)</button>
            <button type="button" id="cam-lst-script-btn" class="pill-tab text-xs">Hiện / Ẩn Transcript</button>
          </div>
          <div id="cam-lst-script-box" class="hidden p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs leading-relaxed text-theme-secondary">
            ${escapeHtml(seg.text || `Cambridge Part ${pNum} audio script.`)}
          </div>
        </div>
      `;
      player.querySelector('#cam-lst-tts')?.addEventListener('click', () => {
        window.OmniTTS?.playNeuralTts?.(seg.text || '', pNum % 2 === 1 ? 'UK' : 'US', '0%');
      });
      player.querySelector('#cam-lst-script-btn')?.addEventListener('click', () => {
        player.querySelector('#cam-lst-script-box')?.classList.toggle('hidden');
      });
      right.querySelectorAll('[data-cam-lst-part]').forEach((el) => {
        el.hidden = Number(el.dataset.camLstPart) !== pNum;
      });
      nav.querySelectorAll('button').forEach((b) => b.classList.toggle('active', Number(b.dataset.part) === pNum));
      if (window.isExamLocked) saveExamSession({ cambridgeLstPart: pNum });
    }
    parts.forEach((pNum) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'pill-tab text-xs';
      btn.dataset.part = pNum;
      btn.textContent = `Part ${pNum}`;
      btn.onclick = () => showPart(pNum);
      nav.append(btn);
    });
    showPart(saved?.cambridgeLstPart || 1);
  }

  function renderCambridgeA2RW(left, right, questions, content, saved) {
    const parts = [1, 2, 3, 4, 5, 6, 7];
    const partNames = {
      1: 'Part 1 · Notices',
      2: 'Part 2 · Matching',
      3: 'Part 3 · Reading',
      4: 'Part 4 · MCQ Cloze',
      5: 'Part 5 · Open Cloze',
      6: 'Part 6 · Short Message',
      7: 'Part 7 · Picture Story',
    };
    left.innerHTML = '<nav aria-label="Cambridge A2 Key parts" class="flex flex-wrap gap-1.5 pb-3 border-b border-[var(--border-glass)]"></nav><article id="cam-left-body" class="pt-3 space-y-3 text-sm leading-relaxed"></article>';
    right.innerHTML = questions.map((q, idx) => {
      const pNum = Number(q.part || 1);
      if (q.item_type === 'open_cloze') {
        return `<div class="cbt-q-card glass-card p-3.5 space-y-2" data-cam-part="${pNum}" data-qid="${escapeHtml(q.id)}">
          <label for="cam-in-${escapeHtml(q.id)}" class="block text-sm font-semibold text-theme-primary">${idx + 1}. ${escapeHtml(q.question)}</label>
          <input id="cam-in-${escapeHtml(q.id)}" type="text" name="cbt-q-${escapeHtml(q.id)}" class="studio-input w-full px-3 py-2 text-sm font-mono" placeholder="Điền 1 từ duy nhất..." autocomplete="off" />
          <div class="cbt-q-feedback hidden p-2.5 rounded-xl text-xs"></div>
        </div>`;
      }
      if (q.item_type === 'writing_prompt') {
        return `<div class="cbt-q-card glass-card p-4 space-y-2" data-cam-part="${pNum}" data-qid="${escapeHtml(q.id)}">
          <div class="flex items-center justify-between gap-2">
            <label for="cam-wr-${escapeHtml(q.id)}" class="text-sm font-bold text-theme-primary">Part ${pNum} · Viết tối thiểu ${q.min_words || 25} từ</label>
            <output id="words-${escapeHtml(q.id)}" class="font-mono text-xs px-2.5 py-0.5 rounded-full surface-subtle">0 / ${q.min_words || 25} words</output>
          </div>
          <textarea id="cam-wr-${escapeHtml(q.id)}" rows="9" name="cbt-q-${escapeHtml(q.id)}" class="studio-input w-full p-3 text-sm leading-relaxed" placeholder="Viết bài làm Part ${pNum} tại đây..."></textarea>
        </div>`;
      }
      const opts = (q.options || []).map((opt, oi) => `
        <label class="flex items-start gap-2.5 p-2 rounded-xl border border-[var(--border-glass)] hover:border-indigo-500/50 cursor-pointer text-xs sm:text-sm">
          <input type="radio" name="cbt-q-${escapeHtml(q.id)}" value="${escapeHtml(opt)}" class="mt-0.5 accent-indigo-600" />
          <span><strong>${'ABC'[oi] || oi + 1}.</strong> ${escapeHtml(opt)}</span>
        </label>
      `).join('');
      return `<div class="cbt-q-card glass-card p-3.5 space-y-2" data-cam-part="${pNum}" data-qid="${escapeHtml(q.id)}">
        <div class="text-sm font-semibold text-theme-primary">${idx + 1}. ${escapeHtml(q.question)}</div>
        <div class="space-y-1.5">${opts}</div>
        <div class="cbt-q-feedback hidden p-2.5 rounded-xl text-xs"></div>
      </div>`;
    }).join('');

    right.querySelectorAll('textarea[name^="cbt-q-"]').forEach(ta => {
      const qid = ta.name.slice(6);
      const qObj = questions.find(x => x.id === qid);
      ta.addEventListener('input', () => {
        const wc = (ta.value.trim().match(/\S+/g) || []).length;
        const out = right.querySelector('#words-' + qid);
        if (out) out.textContent = `${wc} / ${qObj?.min_words || 25} words`;
      });
    });

    const nav = left.querySelector('nav');
    const body = left.querySelector('#cam-left-body');
    function showPart(pNum) {
      const pQuestions = questions.filter(q => Number(q.part) === pNum);
      let stim = `<h3 class="text-base font-bold text-theme-primary">${partNames[pNum] || 'Part ' + pNum}</h3>`;
      if (pNum === 1) stim += '<p class="text-theme-muted">Đọc từng biển báo hoặc tin nhắn ở khung bên phải và chọn ý đúng nhất (A, B hoặc C).</p>';
      if (pNum === 2) stim += `<div class="p-3.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] whitespace-pre-line">${escapeHtml(content.part2_stimulus || '')}</div>`;
      if (pNum === 3) stim += `<div class="p-3.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] whitespace-pre-line">${escapeHtml(content.part3_passage || '')}</div>`;
      if (pNum === 4) stim += `<div class="p-3.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] whitespace-pre-line">${escapeHtml(content.part4_passage || '')}</div>`;
      if (pNum === 5) stim += `<div class="p-3.5 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] whitespace-pre-line">${escapeHtml(content.part5_passage || '')}</div><p class="text-xs text-theme-muted">Ghi đúng MỘT từ vào mỗi ô trống.</p>`;
      if (pNum === 6 || pNum === 7) {
        const wq = pQuestions[0] || {};
        stim += `<p class="font-medium text-theme-primary">${escapeHtml(wq.question || '')}</p>`;
        if (wq.storyboard_svg) stim += `<div class="pt-2">${wq.storyboard_svg}</div>`;
      }
      body.innerHTML = stim;
      right.querySelectorAll('[data-cam-part]').forEach(el => { el.hidden = Number(el.dataset.camPart) !== pNum; });
      nav.querySelectorAll('button').forEach(b => b.classList.toggle('active', Number(b.dataset.part) === pNum));
      saveExamSession({ cambridgePart: pNum });
    }
    parts.forEach(pNum => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'pill-tab text-xs';
      btn.dataset.part = pNum;
      btn.textContent = `P${pNum}`;
      btn.onclick = () => showPart(pNum);
      nav.append(btn);
    });
    showPart(saved?.cambridgePart || 1);
  }

  function renderWritingWorkspace(leftPane, rightPane, exam, content) {
    const prompt = content.prompt || content.question || exam.subtitle_vi || '';
    const taskType = String(content.task_type || (exam.title.toLowerCase().includes('task 1') ? 'task1' : 'task2'));
    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const minWords = isAptis ? null : (taskType === 'task1' ? 150 : 250);
    const chartSpec = content.chart_spec || content.chart || null;

    leftPane.innerHTML = `
      <div class="space-y-4">
        <div class="text-xs font-bold uppercase tracking-wider text-indigo-400">Đề bài ${escapeHtml(exam.exam_type)} Writing (${taskType.toUpperCase()})</div>
        <div class="p-4 rounded-xl surface-subtle text-sm sm:text-base font-semibold text-theme-primary leading-relaxed">
          ${wrapClickableWords(prompt)}
        </div>
        ${content.visual_html ? `<div class="rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-white p-2">${content.visual_html}</div>` : ''}
        ${renderSvgChartFromSpec(chartSpec)}
        ${(exam.questions || []).length ? `
          <div class="space-y-2.5">
            <div class="text-xs font-bold uppercase tracking-wider text-indigo-500">Các phần thi Writing (${(exam.questions || []).length} tasks)</div>
            ${(exam.questions || []).map((wq, wqi) => `
              <div class="p-3 rounded-xl surface-subtle border border-[var(--border-glass)] space-y-1 text-xs">
                <div class="font-bold text-theme-primary">${escapeHtml(wq.part || `Part ${wqi + 1}`)} ${wq.word_limit ? `<span class="font-mono text-indigo-500">(${escapeHtml(wq.word_limit)})</span>` : ''}</div>
                <div class="text-theme-secondary leading-relaxed">${wrapClickableWords(wq.question || '')}</div>
              </div>
            `).join('')}
          </div>
        ` : ''}
        ${content.outline_vi ? `
          <div class="p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 space-y-1.5 text-xs">
            <div class="font-bold text-emerald-400">Dàn ý chiến lược Band 7.5+</div>
            <div class="text-theme-secondary whitespace-pre-line leading-relaxed">${escapeHtml(content.outline_vi)}</div>
          </div>
        ` : ''}
      </div>
    `;

    const rubricInfo = {
      TA: 'Task Achievement / Response: Trả lời đủ tất cả yêu cầu đề, có Overview rõ (Task 1) hoặc lập trường nhất quán (Task 2).',
      CC: 'Coherence & Cohesion: Chia đoạn logic, câu chủ đề rõ ràng, dùng từ nối tự nhiên (However, In contrast, Consequently).',
      LR: 'Lexical Resource: Paraphrase đề bài khéo léo, dùng collocations học thuật chính xác, tránh lặp từ.',
      GR: 'Grammatical Range & Accuracy: Kết hợp câu đơn, câu phức, mệnh đề quan hệ, đảo ngữ ít lỗi ngữ pháp.',
    };

    rightPane.innerHTML = `
      <div class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-bold uppercase tracking-wider text-theme-secondary">Trình soạn thảo Bài luận</span>
          <span class="font-mono text-xs font-bold px-2.5 py-1 rounded-full surface-subtle">
            Số từ: <strong id="wr-word-count" class="text-amber-400">0</strong> ${minWords ? `/ ${minWords}+` : 'từ'}
          </span>
        </div>

        ${isAptis ? '' : `
          <div class="p-3 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-2">
            <div class="flex items-center gap-1.5 text-xs font-mono">
              <span class="text-theme-muted mr-1">4-Tab Rubric:</span>
              <button type="button" class="wr-rubric-tab px-2.5 py-1 rounded-full bg-indigo-600 text-white font-bold" data-crit="TA">TA</button>
              <button type="button" class="wr-rubric-tab px-2.5 py-1 rounded-full surface-subtle text-theme-muted font-bold" data-crit="CC">CC</button>
              <button type="button" class="wr-rubric-tab px-2.5 py-1 rounded-full surface-subtle text-theme-muted font-bold" data-crit="LR">LR</button>
              <button type="button" class="wr-rubric-tab px-2.5 py-1 rounded-full surface-subtle text-theme-muted font-bold" data-crit="GR">GR</button>
            </div>
            <div id="wr-rubric-desc" class="text-xs text-theme-secondary">${escapeHtml(rubricInfo.TA)}</div>
          </div>
        `}

        <textarea id="wr-essay-input" rows="11" placeholder="Viết bài luận tiếng Anh học thuật của bạn tại đây..." class="studio-input w-full p-4 text-sm leading-relaxed resize-y"></textarea>

        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-[11px] text-theme-muted">Chấm ngay bằng AI Router / Offline 0ms NLP Examiner</span>
          <button id="wr-ai-eval-btn" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm flex items-center gap-2">
            <i data-lucide="sparkles" class="w-4 h-4"></i>
            <span>Chấm điểm AI & Red-Pen Clinic</span>
          </button>
        </div>

        <div id="wr-ai-report" class="hidden space-y-4 pt-3 border-t border-[var(--border-glass)]"></div>
      </div>
    `;

    rightPane.querySelectorAll('.wr-rubric-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        const c = btn.dataset.crit || 'TA';
        rightPane.querySelectorAll('.wr-rubric-tab').forEach((b) => {
          const act = b === btn;
          b.className = `wr-rubric-tab px-2.5 py-1 rounded-full font-bold ${act ? 'bg-indigo-600 text-white' : 'surface-subtle text-theme-muted'}`;
        });
        const desc = document.getElementById('wr-rubric-desc');
        if (desc) desc.textContent = rubricInfo[c] || rubricInfo.TA;
      });
    });

    const textarea = document.getElementById('wr-essay-input');
    textarea?.addEventListener('input', () => {
      lastAiEval = null;
      const wc = (textarea.value.trim().match(/[A-Za-z0-9'-]+/g) || []).length;
      const wcEl = document.getElementById('wr-word-count');
      if (wcEl) {
        wcEl.textContent = String(wc);
        wcEl.className = wc >= minWords ? 'text-emerald-400' : 'text-amber-400';
      }
    });

    document.getElementById('wr-ai-eval-btn')?.addEventListener('click', async () => {
      const text = textarea?.value?.trim() || '';
      if (text.length < 15) {
        toast('Hãy viết ít nhất vài câu để AI Examiner phân tích chi tiết!', 'warning');
        return;
      }
      const btn = document.getElementById('wr-ai-eval-btn');
      btn.disabled = true;
      btn.textContent = 'Đang chấm bài...';
      try {
        const res = await window.OmniAPI.post('/api/ai/evaluate', {
          mode: 'writing',
          text,
          task_type: taskType,
          prompt,
        });
        if (text !== textarea.value.trim()) return;
        lastAiEval = res;
        renderWritingAiReport(text, res);
        window.OmniSFX.play('success');
      } catch (err) {
        toast(`Lỗi chấm bài AI: ${err.message}`, 'error');
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i data-lucide="sparkles" class="w-4 h-4"></i><span>Chấm điểm AI & Red-Pen Clinic</span>';
        renderLucide();
      }
    });
  }

  function renderWritingAiReport(originalText, res) {
    const box = document.getElementById('wr-ai-report');
    if (!box) return;
    box.classList.remove('hidden');

    const redPenHtml = buildRedPenHighlightedHtml(originalText, res.inline_errors || []);
    const upgrades = res.upgrades || [];

    box.innerHTML = `
      <div class="p-4 rounded-2xl surface-subtle border border-indigo-500/35 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-xs font-mono text-cyan-400">${escapeHtml(res.engine || 'AI Examiner')}</div>
            <div class="text-lg font-extrabold text-theme-primary">Band Ước Lượng: <span class="text-emerald-400 font-mono text-2xl">${res.band_overall}</span></div>
          </div>
          <div class="grid grid-cols-4 gap-2 text-center font-mono text-xs">
            <div class="p-2 rounded-lg bg-[var(--bg-elevated-solid)]"><div class="text-[10px] text-theme-muted">TA/TR</div><strong>${res.band_ta_tr}</strong></div>
            <div class="p-2 rounded-lg bg-[var(--bg-elevated-solid)]"><div class="text-[10px] text-theme-muted">CC</div><strong>${res.band_cc}</strong></div>
            <div class="p-2 rounded-lg bg-[var(--bg-elevated-solid)]"><div class="text-[10px] text-theme-muted">LR</div><strong>${res.band_lr}</strong></div>
            <div class="p-2 rounded-lg bg-[var(--bg-elevated-solid)]"><div class="text-[10px] text-theme-muted">GRA</div><strong>${res.band_gra}</strong></div>
          </div>
        </div>
        <p class="text-xs sm:text-sm text-theme-secondary">${escapeHtml(res.examiner_summary_vi || '')}</p>
      </div>

      <div class="p-4 rounded-2xl border border-rose-500/30 bg-rose-500/5 space-y-2.5">
        <div class="text-xs font-bold text-rose-400 uppercase tracking-wider">Chẩn đoán Bút Đỏ (Red-Pen Clinic)</div>
        <div class="text-xs sm:text-sm leading-relaxed text-theme-primary whitespace-pre-wrap">${redPenHtml}</div>
        ${(res.inline_errors || []).length ? `
          <div class="space-y-1.5 pt-2 border-t border-rose-500/20">
            ${res.inline_errors.map((e) => `
              <div class="text-xs text-theme-secondary">
                <span class="font-mono text-rose-400 line-through">${escapeHtml(e.matched)}</span> →
                <span class="font-mono text-emerald-400 font-bold">${escapeHtml(e.replacement)}</span>:
                ${escapeHtml(e.explanation_vi)}
              </div>
            `).join('')}
          </div>
        ` : '<div class="text-xs text-emerald-400">Không phát hiện lỗi sáo rỗng hay lỗi ngữ pháp cơ bản!</div>'}
      </div>

      <div class="p-4 rounded-2xl surface-subtle space-y-2.5">
        <div class="text-xs font-bold text-emerald-400 uppercase tracking-wider">Bảng Nâng Cấp Câu Tự Nhiên Band 7.5–8.5+</div>
        <div class="space-y-2">
          ${upgrades.map((u) => `
            <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] space-y-1 text-xs">
              <div class="text-rose-400/90"><strong>Gốc:</strong> ${escapeHtml(u.original)}</div>
              <div class="text-emerald-400 font-semibold"><strong>Nâng cấp:</strong> ${wrapClickableWords(u.upgraded)}</div>
              <div class="text-theme-muted">${escapeHtml(u.reason_vi)}</div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function buildRedPenHighlightedHtml(text, errors) {
    if (!errors || !errors.length) return escapeHtml(text);
    let out = '';
    let cursor = 0;
    errors.forEach((err) => {
      const s = Math.max(cursor, Number(err.start || 0));
      const e = Math.max(s, Number(err.end || s));
      out += escapeHtml(text.slice(cursor, s));
      out += `<span class="red-pen-error" title="${escapeHtml(err.explanation_vi || '')}">${escapeHtml(text.slice(s, e))}</span>`;
      cursor = e;
    });
    out += escapeHtml(text.slice(cursor));
    return out;
  }

  function renderSvgChartFromSpec(spec) {
    if (!spec) return '';
    if (typeof spec === 'string' && spec.trim().startsWith('<svg')) return `<div class="p-3 rounded-2xl bg-white/95 text-slate-900 overflow-x-auto">${spec}</div>`;
    if (typeof spec !== 'object') return '';

    const labels = spec.labels || spec.categories || ['2015', '2018', '2021', '2024'];
    const chartType = String(spec.kind || spec.type || 'bar').toLowerCase();
    if (chartType === 'map' && Array.isArray(spec.nodes)) {
      const nodesHtml = spec.nodes.map((n) => `
        <g>
          <line x1="50" y1="82" x2="${Number(n.x || 50)}" y2="${Number(n.y || 50)}" stroke="rgba(148,163,184,0.35)" stroke-dasharray="2 2" stroke-width="0.7" />
          <circle cx="${Number(n.x || 50)}" cy="${Number(n.y || 50)}" r="4.2" fill="${escapeHtml(n.color || '#4F46E5')}" />
          <text x="${Number(n.x || 50)}" y="${Math.max(8, Number(n.y || 50) - 6)}" text-anchor="middle" font-size="4.4" fill="#F8FAFC" font-weight="600">${escapeHtml(n.label || '')}</text>
        </g>
      `).join('');
      return `
        <div class="p-4 rounded-2xl bg-slate-900/95 border border-[var(--border-glass)] space-y-2">
          <div class="text-xs font-bold text-slate-200 flex items-center justify-between">
            <span>🗺️ ${escapeHtml(spec.title || 'IELTS Facility Map')}</span>
            <span class="font-mono text-[10px] text-sky-400">N ↑ · E → · S ↓ · W ←</span>
          </div>
          <svg viewBox="0 0 100 100" class="w-full max-h-60 rounded-xl bg-slate-950/60">
            <rect x="6" y="6" width="88" height="88" rx="6" fill="none" stroke="rgba(148,163,184,0.28)" stroke-width="0.8" />
            ${nodesHtml}
          </svg>
        </div>
      `;
    }

    const rawSeries = spec.series || spec.datasets || [{ name: 'Value', data: spec.values || [25, 42, 58, 74] }];
    const series = rawSeries.map((s) => ({ ...s, data: s.data || s.values || [] }));
    const palette = ['#6366F1', '#10B981', '#06B6D4', '#F59E0B'];
    const w = 480;
    const h = 220;
    const padL = 42;
    const padB = 30;
    const padT = 22;
    const padR = 16;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    const allVals = series.flatMap((s) => s.data || []);
    const maxVal = Math.max(10, ...allVals) * 1.15;

    let shapes = '';
    if (chartType === 'line') {
      series.forEach((s, si) => {
        const pts = (s.data || []).map((val, i) => {
          const x = padL + (labels.length > 1 ? (i / (labels.length - 1)) * plotW : plotW / 2);
          const y = padT + plotH - (val / maxVal) * plotH;
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        });
        shapes += `<polyline fill="none" stroke="${palette[si % palette.length]}" stroke-width="3" points="${pts.join(' ')}" />`;
        pts.forEach((pt, idx) => {
          const [cx, cy] = pt.split(',');
          shapes += `<circle cx="${cx}" cy="${cy}" r="4.5" fill="${palette[si % palette.length]}" />`;
          shapes += `<text x="${cx}" y="${Number(cy) - 8}" text-anchor="middle" font-size="10" fill="#CBD5E1">${s.data[idx]}</text>`;
        });
      });
    } else {
      const groupW = plotW / Math.max(1, labels.length);
      const barW = Math.min(26, (groupW * 0.72) / Math.max(1, series.length));
      labels.forEach((_, li) => {
        series.forEach((s, si) => {
          const val = Number((s.data || [])[li] || 0);
          const bh = (val / maxVal) * plotH;
          const x = padL + li * groupW + (groupW - barW * series.length) / 2 + si * barW;
          const y = padT + plotH - bh;
          shapes += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${bh.toFixed(1)}" rx="4" fill="${palette[si % palette.length]}" />`;
          shapes += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 4).toFixed(1)}" text-anchor="middle" font-size="9" fill="#CBD5E1">${val}</text>`;
        });
      });
    }

    const xLabels = labels.map((lb, i) => {
      const x = chartType === 'line'
        ? padL + (labels.length > 1 ? (i / (labels.length - 1)) * plotW : plotW / 2)
        : padL + (i + 0.5) * (plotW / Math.max(1, labels.length));
      return `<text x="${x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#94A3B8">${escapeHtml(lb)}</text>`;
    }).join('');

    return `
      <div class="p-4 rounded-2xl bg-slate-900/90 border border-[var(--border-glass)] space-y-2">
        ${spec.title ? `<div class="text-xs font-bold text-slate-200">${escapeHtml(spec.title)}</div>` : ''}
        <svg viewBox="0 0 ${w} ${h}" class="w-full h-auto">
          <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="rgba(148,163,184,0.35)" />
          <line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="rgba(148,163,184,0.35)" />
          ${shapes}
          ${xLabels}
        </svg>
        <div class="flex flex-wrap gap-3 text-[11px] text-slate-300">
          ${series.map((s, idx) => `<span class="flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-sm" style="background:${palette[idx % palette.length]}"></span>${escapeHtml(s.name || `Series ${idx + 1}`)}</span>`).join('')}
        </div>
      </div>
    `;
  }

  /* ---------------- Speaking Workspace ---------------- */
  function renderSpeakingWorkspace(leftPane, rightPane, exam, content) {
    const prompt = content.prompt || content.cue_card || exam.subtitle_vi || '';
    const part = content.part || 'Part 2';
    const spkQs = parseJsonSafe(exam.questions || exam.questions_json, []);

    leftPane.innerHTML = `
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold uppercase tracking-wider text-amber-400">${escapeHtml(exam.exam_type)} Speaking • ${escapeHtml(part)}</span>
          <div class="flex items-center gap-2">
            <div class="relative w-10 h-10 flex items-center justify-center" title="Vòng đếm ngược Speaking">
              <svg class="w-10 h-10 -rotate-90" viewBox="0 0 36 36">
                <circle cx="18" cy="18" r="15" fill="none" stroke="rgba(148,163,184,0.25)" stroke-width="3"></circle>
                <circle id="spk-ring-circle" cx="18" cy="18" r="15" fill="none" stroke="#0EA5E9" stroke-width="3" stroke-dasharray="94.25" stroke-dashoffset="0" stroke-linecap="round"></circle>
              </svg>
              <span id="spk-ring-sec" class="absolute font-mono text-[10px] font-extrabold text-cyan-500">60s</span>
            </div>
            <button id="spk-prep-btn" class="px-3 py-1 rounded-lg surface-subtle text-xs font-mono font-bold text-cyan-400">
              ⏱ Chuẩn bị 60s
            </button>
          </div>
        </div>
        <div class="p-4 rounded-xl surface-subtle text-sm font-semibold text-theme-primary leading-relaxed whitespace-pre-line">
          ${wrapClickableWords(prompt)}
        </div>

        ${spkQs.length ? `
          <div class="space-y-3">
            ${spkQs.map((sq) => `
              <div class="p-3.5 rounded-xl surface-subtle border border-[var(--border-glass)] space-y-2">
                <div class="flex items-center justify-between gap-2 text-xs">
                  <span class="font-bold text-indigo-600">${escapeHtml(sq.part || 'Task')}</span>
                  ${sq.speak_sec ? `<span class="font-mono text-[11px] text-theme-muted">${sq.prep_sec ? `Prep ${sq.prep_sec}s · ` : ''}Speak ${sq.speak_sec}s</span>` : ''}
                </div>
                <div class="text-xs sm:text-sm text-theme-primary leading-relaxed">${wrapClickableWords(sq.question || '')}</div>
                ${sq.image_url ? `
                  <img src="${escapeHtml(sq.image_url)}" alt="${escapeHtml(sq.scene_label || 'Speaking Part 2 Photo')}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="cbt-zoom-img w-full max-h-52 object-cover rounded-xl cursor-zoom-in border border-[var(--border-glass)]" data-zoom="${escapeHtml(sq.image_url)}" data-cap="${escapeHtml(sq.scene_label || '')}" />
                ` : ''}
                ${Array.isArray(sq.image_urls) && sq.image_urls.length ? `
                  <div class="grid grid-cols-2 gap-2">
                    ${sq.image_urls.map((u, ui) => `
                      <img src="${escapeHtml(u)}" alt="Compare Photo ${ui + 1}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="cbt-zoom-img w-full h-36 object-cover rounded-xl cursor-zoom-in border border-[var(--border-glass)]" data-zoom="${escapeHtml(u)}" data-cap="Picture ${ui === 0 ? 'A' : 'B'}" />
                    `).join('')}
                  </div>
                ` : ''}
              </div>
            `).join('')}
          </div>
        ` : ''}

        <div class="space-y-2">
          <div class="text-xs font-bold text-theme-secondary">Sổ tay 4 góc từ khóa (1 phút chuẩn bị):</div>
          <div class="grid grid-cols-2 gap-2">
            <input type="text" placeholder="1. Who / What..." class="studio-input px-3 py-2 text-xs" />
            <input type="text" placeholder="2. Where / When..." class="studio-input px-3 py-2 text-xs" />
            <input type="text" placeholder="3. Why / Details..." class="studio-input px-3 py-2 text-xs" />
            <input type="text" placeholder="4. Feeling / Idiom..." class="studio-input px-3 py-2 text-xs" />
          </div>
        </div>
      </div>
    `;
    leftPane.querySelectorAll('.cbt-zoom-img').forEach((img) => {
      img.addEventListener('click', () => openPhotoZoom(img.dataset.zoom, img.dataset.cap));
    });

    rightPane.innerHTML = `
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold uppercase tracking-wider text-emerald-400">Thu âm & Phân tích Lưu loát</span>
          <div id="spk-live-metrics" class="font-mono text-xs text-theme-muted">0 từ • 0 filler</div>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button id="spk-rec-btn" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm flex items-center gap-2">
            <i data-lucide="mic" class="w-4 h-4"></i>
            <span>Bắt đầu nói (Micro)</span>
          </button>
          <button id="spk-ai-eval-btn" class="px-4 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs sm:text-sm font-bold text-theme-primary">
            Góp ý bản chép lời bằng AI
          </button>
        </div>
        <div class="space-y-1">
          <div class="flex items-center justify-between text-[11px] font-mono text-theme-muted">
            <span>Tín hiệu Micro</span>
            <span id="spk-vu-status">Sẵn sàng</span>
          </div>
          <div class="w-full h-2 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-glass)] overflow-hidden">
            <div id="spk-vu-fill" class="h-full w-0 bg-emerald-500 transition-all duration-75"></div>
          </div>
        </div>

        <textarea id="spk-transcript-input" rows="8" placeholder="Nội dung bạn nói sẽ tự động hiện ở đây (hoặc gõ/chỉnh sửa trực tiếp)..." class="studio-input w-full p-3.5 text-sm leading-relaxed"></textarea>

        <div id="spk-ai-report" class="hidden space-y-3 pt-2 border-t border-[var(--border-glass)]"></div>
      </div>
    `;

    document.getElementById('spk-prep-btn')?.addEventListener('click', (e) => {
      let s = 60;
      clearInterval(spkPrepInterval);
      const ringCircle = document.getElementById('spk-ring-circle');
      const ringSec = document.getElementById('spk-ring-sec');
      spkPrepInterval = setInterval(() => {
        s--;
        e.target.textContent = s > 0 ? `⏱ Còn ${s}s` : '✓ Hết giờ chuẩn bị!';
        if (ringSec) ringSec.textContent = `${Math.max(0, s)}s`;
        if (ringCircle) ringCircle.setAttribute('stroke-dashoffset', String((94.25 * (1 - Math.max(0, s) / 60)).toFixed(2)));
        if (s <= 0) clearInterval(spkPrepInterval);
      }, 1000);
    });

    const trInput = document.getElementById('spk-transcript-input');
    const updateMetrics = () => {
      const txt = trInput?.value || '';
      const words = txt.trim().match(/[A-Za-z']+/g) || [];
      const fillers = (txt.toLowerCase().match(/\b(um|uh|er|like|you know)\b/g) || []).length;
      const mEl = document.getElementById('spk-live-metrics');
      if (mEl) mEl.textContent = `${words.length} từ • ${fillers} filler`;
    };
    trInput?.addEventListener('input', updateMetrics);

    document.getElementById('spk-rec-btn')?.addEventListener('click', () => {
      const btn = document.getElementById('spk-rec-btn');
      if (spkIsRec) {
        try { spkRecognition?.stop(); } catch (_) {}
        spkIsRec = false;
        btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Bắt đầu nói (Micro)</span>';
        renderLucide();
        return;
      }
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        toast('Trình duyệt không hỗ trợ SpeechRecognition — hãy gõ nội dung vào ô bên dưới để chấm điểm.', 'warning');
        return;
      }
      spkRecognition = new SR();
      spkRecognition.lang = 'en-US';
      spkRecognition.continuous = true;
      spkRecognition.interimResults = true;
      spkRecognition.onresult = (ev) => {
        let full = '';
        for (let i = 0; i < ev.results.length; i++) full += ev.results[i][0].transcript + ' ';
        if (trInput) trInput.value = full.trim();
        updateMetrics();
      };
      spkRecognition.start();
      spkIsRec = true;
      btn.innerHTML = '<i data-lucide="square" class="w-4 h-4"></i><span>Dừng nói</span>';
      renderLucide();
    });

    document.getElementById('spk-ai-eval-btn')?.addEventListener('click', async () => {
      const text = trInput?.value?.trim() || '';
      if (!text) {
        toast('Hãy nói hoặc nhập câu trả lời Speaking trước khi chấm!', 'warning');
        return;
      }
      try {
        const res = await window.OmniAPI.post('/api/ai/evaluate', {
          mode: 'speaking',
          text,
          part,
          prompt,
          duration_sec: Math.max(20, elapsedSec),
          model_answer: content.model_answer || '',
        });
        lastAiEval = res;
        const rep = document.getElementById('spk-ai-report');
        if (rep) {
          rep.classList.remove('hidden');
          rep.innerHTML = `
            <div class="p-4 rounded-2xl surface-subtle border border-emerald-500/35 space-y-2.5">
              <div class="flex items-center justify-between">
                <span class="text-sm font-extrabold text-theme-primary">Góp ý bản chép lời · Ước tính bằng AI</span>
                <span class="font-mono text-xs text-cyan-400">${res.filler_count} từ đệm</span>
              </div>
              <p class="text-xs text-theme-secondary">${escapeHtml(res.examiner_summary_vi || '')}</p>
              <ul class="list-disc pl-4 text-xs text-theme-muted space-y-1">
                ${(res.tips_vi || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('')}
              </ul>
              <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] text-xs">
                <div class="font-bold text-emerald-400 mb-1">Gợi ý diễn đạt</div>
                <div class="text-theme-primary">${wrapClickableWords(res.upgraded_transcript || '')}</div>
              </div>
            </div>
          `;
        }
        window.OmniSFX.play('success');
      } catch (err) {
        toast(`Lỗi chấm Speaking: ${err.message}`, 'error');
      }
    });
  }

  /* ---------------- Submit Exam & Score Conversion ---------------- */
  async function submitCurrentExam(exam) {
    const submit = document.getElementById('cbt-submit-btn');
    if (!submit || submit.disabled || !window.isExamLocked) return;
    submit.disabled = true;
    document.getElementById('cbt-confirm-overlay')?.remove();
    const answers = collectExamAnswers(exam);
    const subsetIds = (exam.questions || []).map((q, idx) => String(q.id || `q${idx + 1}`));
    const essayNotes = document.getElementById('wr-essay-input')?.value || document.getElementById('spk-transcript-input')?.value || '';

    try {
      if (speakingSession) Object.assign(answers, await speakingSession.stop());
      const res = await window.OmniAPI.post(`/api/exams/${exam.id}/submit`, {
        answers,
        duration_sec: elapsedSec,
        ai_score: lastAiEval?.band_overall ?? null,
        notes: essayNotes,
        merged_exam_ids: exam.merged_exam_ids || [],
        subset_ids: exam.is_subset ? subsetIds : [],
        attempt_id: activeAttemptId || '',
      });

      const mock = exam.mockId ? latestMock() : null;
      if (mock?.id === exam.mockId && mock && mock.ids[mock.results.length] === exam.id) {
        mock.results.push({id:exam.id, label:skillLabel(exam), status:res.assessment_status,
          raw:res.score_raw, max:res.max_score});
        saveMock(mock);
      }
      if (!exam.mockId && exam.remaining_components?.length) {
        localStorage.setItem(getExamSessionKey() + ':next', JSON.stringify(exam.remaining_components));
      }
      clearExamSession();
      cleanupExamTimers();
      exitExamLockdown();
      window.OmniSFX.play('levelup');
      confetti();

      // Reveal any hidden Part 1/2 option transcripts, scene labels, and written prompts upon submission
      document.querySelectorAll('.cbt-q-card').forEach((card) => revealCardListeningDetails(card, null, false));
      document.getElementById('lst-toggle-script')?.classList.remove('hidden');
      document.getElementById('lst-transcript-box')?.classList.remove('hidden');

      (res.item_results || []).forEach((item) => {
        const card = document.querySelector(`.cbt-q-card[data-qid="${CSS.escape(item.id)}"]`);
        const fb = card?.querySelector('.cbt-q-feedback');
        if (fb) {
          fb.classList.remove('hidden');
          fb.classList.add(item.is_correct ? 'bg-emerald-500/15' : 'bg-rose-500/15', item.is_correct ? 'text-emerald-400' : 'text-rose-400');
          fb.innerHTML = `
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span><strong>${item.is_correct ? '✓ Chính xác!' : `✗ Đáp án đúng: ${escapeHtml(item.correct_answer)}`}</strong></span>
              ${item.evidence_id ? `<button type="button" class="locate-evid-btn underline text-cyan-400 font-bold" data-evid="evid-${escapeHtml(item.evidence_id)}">Định vị bằng chứng →</button>` : ''}
            </div>
            ${item.explanation_vi ? `<div class="mt-1 text-theme-secondary">${escapeHtml(item.explanation_vi)}</div>` : ''}
          `;
        }
      });

      document.querySelectorAll('.locate-evid-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const target = document.getElementById(btn.dataset.evid);
          if (target) {
            target.scrollIntoView({ behavior: 'smooth', block: 'center' });
            target.classList.add('bg-emerald-500/20', 'ring-2', 'ring-emerald-400');
            setTimeout(() => target.classList.remove('ring-2', 'ring-emerald-400'), 2200);
          }
        });
      });

      const scoreText = res.assessment_status === 'raw'
        ? `Đúng ${res.score_raw}/${res.max_score} câu`
        : res.assessment_status === 'raw_partial_ungraded'
        ? `Đúng ${res.score_raw}/${res.max_score} câu khách quan · Phần Viết đã lưu, chờ chấm`
        : res.assessment_status === 'ai_estimate' ? `Band ước tính bằng AI: ${res.score_converted}`
        : res.assessment_status === 'unanswered' ? 'Chưa có câu trả lời' : 'Đã nộp · Chưa chấm điểm';
      const resultLabel = exam.exam_type === 'SCHOOL' && res.score_converted != null
        ? `${scoreText} · ${res.score_converted}/10` : scoreText;
      window.OmniVault?.saveProgressLocal?.('exam', String(exam.id), 1, res.score_converted ?? res.score_raw ?? 0,
        { exam_type: exam.exam_type, skill: exam.skill, assessment_status: res.assessment_status });
      const resultArea = document.getElementById('cbt-result-area');
      if (resultArea) {
        resultArea.classList.remove('hidden');
        resultArea.innerHTML = `
          <div class="glass-card p-5 border border-emerald-500/40 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="text-xs font-bold uppercase text-emerald-400">Đã lưu kết quả vào Hồ sơ Phân tích</div>
              <div class="text-xl font-extrabold text-theme-primary mt-1">
                ${escapeHtml(resultLabel)}
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              ${exam.remaining_components?.length ? '<button id="cbt-next-component" class="btn-primary-gradient px-4 py-2">Hợp phần tiếp theo →</button>' : ''}
              <button id="cbt-done-lobby-btn" type="button" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">← Về Sảnh Phòng Thi</button>
              <button onclick="window.OmniApp.navigateTo('analytics')" class="btn-primary-gradient px-4 py-2 text-xs">Xem biểu đồ & Điểm yếu →</button>
            </div>
          </div>
        `;
        if (exam.content?.renderer === 'master_audio_drill') {
          const transcript = document.createElement('details');
          const summary = document.createElement('summary');
          summary.textContent = 'Transcript · giọng tổng hợp';
          const text = document.createElement('p');
          text.textContent = exam.content.transcript;
          transcript.append(summary, text);
          resultArea.append(transcript);
        }
        if (exam.content?.renderer === 'toeic_writing_fields' || exam.content?.renderer === 'toeic_writing_8') {
          document.querySelectorAll('.ielts-response textarea').forEach(field => { field.readOnly = true; });
          document.getElementById('tw-flag')?.setAttribute('disabled', '');
        }
        if (exam.content?.renderer === 'ielts_writing_pair') {
          document.querySelectorAll('.ielts-response textarea').forEach(field => { field.readOnly = true; });
          document.getElementById('ielts-task-flag')?.setAttribute('disabled', '');
          const review = document.createElement('section');
          review.className = 'glass-card p-4';
          review.innerHTML = '<h3>Tự rà soát theo tiêu chí IELTS Writing</h3><p>Đây là checklist tự đánh giá, không phải điểm chấm.</p><ul>' +
            (exam.questions || []).map(q => {
              const n = (String(answers[q.id] || '').trim().match(/\S+/g) || []).length;
              return `<li>Task ${Number(q.number)}: ${n}/${Number(q.min_words)} từ tối thiểu</li>`;
            }).join('') +
            '<li>Task achievement / response · Bài 1 có trình bày đủ thông tin được yêu cầu? Bài 2 có quan điểm và dẫn chứng?</li>' +
            '<li>Coherence and cohesion · Mỗi đoạn có một ý chính và liên kết rõ với đoạn tiếp theo?</li>' +
            '<li>Lexical resource · Từ ngữ có phù hợp ngữ cảnh và dùng chính xác?</li>' +
            '<li>Grammatical range and accuracy · Những câu phức có rõ nghĩa và đúng ngữ pháp?</li></ul>';
          resultArea.append(review);
        }
        if (mock) resultArea.append(mockReport(mock));
        document.getElementById('cbt-next-component')?.addEventListener('click', () => openMergedExamSimulator(exam.remaining_components, false, mock));
        document.getElementById('cbt-done-lobby-btn')?.addEventListener('click', () => renderExamsLobby(currentExamType));
      }

      toast(resultLabel, 'success');
    } catch (err) {
      submit.disabled = false;
      autoSubmitting = false;
      toast(`Lỗi nộp bài thi: ${err.message}`, 'error');
    }
  }

  /* ========================================================================
     COMPREHENSIVE 4-SKILL PLACEMENT TEST (A1 -> C2, LOCKED & RELOAD-SAFE)
     ======================================================================== */
  async function openPlacement4SkillExam() {
    if (hasActiveLockedSession()) {
      await window.OmniRouter?.go?.('exams');
      return;
    }
    if (window.OmniState?.activeView !== 'exams') {
      await window.OmniRouter?.go?.('exams');
    }
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    container.innerHTML = `<div class="luxury-card p-6 text-sm text-theme-muted">Đang tải bộ đề Test Trình Độ Đầy Đủ 4 Kỹ Năng (Nghe • Đọc • Viết • Nói)...</div>`;

    try {
      const paper = await window.OmniAPI.get('/api/placement/full-4skills');
      renderPlacement4SkillBriefing(paper);
    } catch (err) {
      container.innerHTML = `<div class="luxury-card p-6 text-rose-500 text-sm">Không thể tải đề Test 4 Kỹ năng: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderPlacement4SkillBriefing(paper) {
    const container = document.getElementById('view-exams');
    if (!container || !paper) return;
    container.innerHTML = `
      <div class="max-w-3xl mx-auto">
        <div class="luxury-card p-6 sm:p-8 space-y-5">
          <div class="flex items-center justify-between gap-3">
            <button id="pl4-brief-back" type="button" class="px-3.5 py-1.5 rounded-full surface-subtle text-xs font-bold text-theme-primary">← Quay lại Phòng thi</button>
            <span class="px-3 py-1 rounded-full bg-indigo-500/12 text-indigo-700 border border-indigo-500/25 text-xs font-bold">40 phút • 4 Kỹ năng A1→C2</span>
          </div>
          <div class="space-y-1.5">
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">${escapeHtml(paper.title)}</h1>
            <p class="text-xs sm:text-sm text-theme-muted">${escapeHtml(paper.subtitle_vi)}</p>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div class="p-3 rounded-2xl surface-subtle"><div class="font-bold text-cyan-700">1. Listening</div><div class="text-theme-muted mt-0.5">4 đoạn • 12 câu A1→C2</div></div>
            <div class="p-3 rounded-2xl surface-subtle"><div class="font-bold text-emerald-700">2. Reading</div><div class="text-theme-muted mt-0.5">3 bài đọc • 18 câu A1→C2</div></div>
            <div class="p-3 rounded-2xl surface-subtle"><div class="font-bold text-indigo-700">3. Writing</div><div class="text-theme-muted mt-0.5">Task 1 (60t) &amp; Task 2 (150t)</div></div>
            <div class="p-3 rounded-2xl surface-subtle"><div class="font-bold text-rose-700">4. Speaking</div><div class="text-theme-muted mt-0.5">3 câu nói ghi âm trực tiếp</div></div>
          </div>
          <div class="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-xs text-theme-secondary space-y-1.5 leading-relaxed">
            <div class="font-bold text-amber-800">🔒 Quy chế Phòng thi Độc lập:</div>
            <p>• Khi bấm <strong>Bắt đầu làm bài</strong>, toàn bộ thanh điều hướng &amp; module học tập khác sẽ bị khóa lại.</p>
            <p>• Bạn chỉ có thể làm hết 4 kỹ năng, bấm <strong>Kết thúc</strong> hoặc <strong>Tải lại app</strong> (đồng hồ 40:00 vẫn giữ nguyên thời gian đang đếm, không reset lại từ đầu).</p>
          </div>
          <div class="flex justify-end">
            <button id="pl4-start-btn" type="button" class="btn-primary-gradient px-6 py-3 text-sm font-bold">
              Bắt đầu Test 4 Kỹ Năng (Khóa phòng thi) →
            </button>
          </div>
        </div>
      </div>
    `;
    document.getElementById('pl4-brief-back')?.addEventListener('click', () => renderExamsLobby(currentExamType));
    document.getElementById('pl4-start-btn')?.addEventListener('click', () => {
      renderPlacement4SkillShell(paper, null);
    });
    renderLucide();
  }

  function renderPlacement4SkillShell(paper, resumeSession = null) {
    const container = document.getElementById('view-exams');
    if (!container || !paper) return;

    const durationMins = Number(paper.duration_mins) || 40;
    if (resumeSession && Number.isFinite(Number(resumeSession.endTimestampMs))) {
      activeEndTimestampMs = Number(resumeSession.endTimestampMs);
      activeStartedAtMs = Number(resumeSession.startedAtMs) || Date.now();
    } else {
      activeStartedAtMs = Date.now();
      activeEndTimestampMs = activeStartedAtMs + durationMins * 60 * 1000;
    }
    remainingSec = Math.max(0, Math.ceil((activeEndTimestampMs - Date.now()) / 1000));
    elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));

    const state = {
      activeTab: resumeSession?.activeTab || 'listening',
      listening_answers: { ...(resumeSession?.listening_answers || {}) },
      reading_answers: { ...(resumeSession?.reading_answers || {}) },
      writing_task1: resumeSession?.writing_task1 || '',
      writing_task2: resumeSession?.writing_task2 || '',
      speaking_responses: { ...(resumeSession?.speaking_responses || {}) },
    };

    const persistState = () => {
      saveExamSession({
        kind: 'placement_4skill',
        exam: paper,
        startedAtMs: activeStartedAtMs,
        endTimestampMs: activeEndTimestampMs,
        ...state,
      });
    };

    enterExamLockdown();
    persistState();

    const tabs = [
      { id: 'listening', label: '1. Listening (12)' },
      { id: 'reading', label: '2. Reading (18)' },
      { id: 'writing', label: '3. Writing (2 Task)' },
      { id: 'speaking', label: '4. Speaking (3 Câu)' },
    ];

    container.innerHTML = `
      <div id="cbt-shell" class="max-w-6xl mx-auto space-y-4">
        <div class="glass-card p-3.5 sm:px-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="px-2.5 py-1 rounded-full bg-rose-500/12 border border-rose-500/30 text-rose-700 text-[11px] font-bold whitespace-nowrap shrink-0">
              🔒 Phòng thi 4 Kỹ năng Độc lập
            </span>
            <h2 class="text-sm sm:text-base font-extrabold text-theme-primary truncate">${escapeHtml(paper.title)}</h2>
          </div>
          <div class="flex flex-wrap items-center gap-2 w-full sm:w-auto min-w-0">
            <button id="pl4-reload-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary" title="Tải lại app — giữ nguyên đồng hồ">
              ↻ Tải lại app
            </button>
            <div class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-amber-500/15 border border-amber-500/35 text-amber-600 font-mono text-sm font-extrabold flex items-center gap-1.5">
              <i data-lucide="clock" class="w-4 h-4"></i>
              <span id="cbt-timer">${formatDuration(remainingSec)}</span>
            </div>
            <button id="pl4-end-early-btn" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-rose-500/12 border border-rose-500/30 text-rose-700 text-xs font-bold hover:bg-rose-500/20">
              Kết thúc
            </button>
            <button id="pl4-submit-btn" type="button" class="btn-primary-gradient px-3.5 sm:px-4 py-2 text-xs sm:text-sm font-bold whitespace-nowrap">
              Nộp bài &amp; Chấm 4 Kỹ Năng
            </button>
          </div>
        </div>

        <div id="pl4-tabs-bar" class="liquid-pill-group grid grid-cols-2 sm:grid-cols-4 w-full">
          ${tabs.map((t) => `<button type="button" class="liquid-pill-btn pl4-tab-btn text-center ${state.activeTab === t.id ? 'is-active' : ''}" data-pl4-tab="${t.id}">${t.label}</button>`).join('')}
        </div>

        <div id="pl4-stage" class="space-y-4"></div>
        <div id="cbt-result-area" class="hidden"></div>
      </div>
    `;

    const renderTabContent = () => {
      const stage = document.getElementById('pl4-stage');
      if (!stage) return;
      if (state.activeTab === 'listening') {
        stage.innerHTML = (paper.listening_parts || []).map((part, pIdx) => `
          <div class="glass-card p-5 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-glass)]">
              <div>
                <span class="badge-cefr ${cefrClass(part.cefr.split('-')[0])}">${escapeHtml(part.cefr)}</span>
                <h3 class="text-sm sm:text-base font-bold text-theme-primary mt-1">${escapeHtml(part.title)}</h3>
              </div>
              <button type="button" class="pl4-play-audio px-4 py-2 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90 flex items-center gap-1.5" data-pidx="${pIdx}">
                ▶ Nghe Audio (${escapeHtml(part.accent || 'UK')})
              </button>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
              ${(part.questions || []).map((q, qi) => `
                <div class="p-3.5 rounded-2xl surface-subtle space-y-2.5">
                  <div class="text-xs font-bold text-theme-primary">${pIdx * 3 + qi + 1}. ${escapeHtml(q.prompt)}</div>
                  <div class="space-y-1.5">
                    ${(q.options || []).map((opt, oi) => `
                      <label class="flex items-start gap-2 p-2 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] cursor-pointer text-xs text-theme-primary hover:border-indigo-400">
                        <input type="radio" name="pl4_l_${escapeHtml(q.id)}" value="${oi}" class="pl4-l-radio mt-0.5 accent-indigo-600" data-qid="${escapeHtml(q.id)}" ${String(state.listening_answers[q.id]) === String(oi) ? 'checked' : ''} />
                        <span>${escapeHtml(opt)}</span>
                      </label>
                    `).join('')}
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `).join('');

        stage.querySelectorAll('.pl4-play-audio').forEach((btn) => {
          btn.addEventListener('click', () => {
            const p = paper.listening_parts[Number(btn.dataset.pidx)];
            if (!p) return;
            window.OmniTTS?.playNeuralTts?.(p.script, p.accent || 'UK', '0%', null, p.title);
          });
        });
        stage.querySelectorAll('.pl4-l-radio').forEach((r) => {
          r.addEventListener('change', () => {
            state.listening_answers[r.dataset.qid] = Number(r.value);
            persistState();
          });
        });
      } else if (state.activeTab === 'reading') {
        stage.innerHTML = (paper.reading_passages || []).map((rp, rIdx) => `
          <div class="glass-card p-5 space-y-4">
            <div class="flex items-center justify-between gap-2 pb-2 border-b border-[var(--border-glass)]">
              <h3 class="text-sm sm:text-base font-bold text-theme-primary">${escapeHtml(rp.title)}</h3>
              <span class="badge-cefr ${cefrClass(rp.cefr.split('-')[0])}">${escapeHtml(rp.cefr)}</span>
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div class="lg:col-span-5 p-4 rounded-2xl surface-subtle text-xs sm:text-sm leading-relaxed text-theme-secondary">
                ${escapeHtml(rp.passage)}
              </div>
              <div class="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3">
                ${(rp.questions || []).map((q, qi) => `
                  <div class="p-3 rounded-2xl surface-subtle space-y-2">
                    <div class="text-xs font-bold text-theme-primary">${rIdx * 6 + qi + 1}. ${escapeHtml(q.prompt)}</div>
                    <div class="space-y-1">
                      ${(q.options || []).map((opt, oi) => `
                        <label class="flex items-start gap-2 p-1.5 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] cursor-pointer text-[11.5px] text-theme-primary">
                          <input type="radio" name="pl4_r_${escapeHtml(q.id)}" value="${oi}" class="pl4-r-radio mt-0.5 accent-indigo-600" data-qid="${escapeHtml(q.id)}" ${String(state.reading_answers[q.id]) === String(oi) ? 'checked' : ''} />
                          <span>${escapeHtml(opt)}</span>
                        </label>
                      `).join('')}
                    </div>
                  </div>
                `).join('')}
              </div>
            </div>
          </div>
        `).join('');

        stage.querySelectorAll('.pl4-r-radio').forEach((r) => {
          r.addEventListener('change', () => {
            state.reading_answers[r.dataset.qid] = Number(r.value);
            persistState();
          });
        });
      } else if (state.activeTab === 'writing') {
        const wc1 = (state.writing_task1 || '').trim().split(/\s+/).filter(Boolean).length;
        const wc2 = (state.writing_task2 || '').trim().split(/\s+/).filter(Boolean).length;
        stage.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div class="glass-card p-5 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-bold text-theme-primary">${escapeHtml(paper.writing_tasks[0].title)}</span>
                <span id="pl4-wc1" class="font-mono text-xs text-indigo-600 font-bold">${wc1} từ</span>
              </div>
              <p class="text-xs text-theme-secondary leading-relaxed p-3 rounded-xl surface-subtle">${escapeHtml(paper.writing_tasks[0].prompt)}</p>
              <p class="text-[11px] text-theme-muted">${escapeHtml(paper.writing_tasks[0].tips_vi)}</p>
              <textarea id="pl4-w1-input" rows="8" placeholder="Viết email tiếng Anh của bạn tại đây..." class="studio-input w-full p-3.5 text-sm leading-relaxed">${escapeHtml(state.writing_task1)}</textarea>
            </div>
            <div class="glass-card p-5 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-bold text-theme-primary">${escapeHtml(paper.writing_tasks[1].title)}</span>
                <span id="pl4-wc2" class="font-mono text-xs text-indigo-600 font-bold">${wc2} từ</span>
              </div>
              <p class="text-xs text-theme-secondary leading-relaxed p-3 rounded-xl surface-subtle">${escapeHtml(paper.writing_tasks[1].prompt)}</p>
              <p class="text-[11px] text-theme-muted">${escapeHtml(paper.writing_tasks[1].tips_vi)}</p>
              <textarea id="pl4-w2-input" rows="8" placeholder="Viết bài luận tiếng Anh của bạn tại đây..." class="studio-input w-full p-3.5 text-sm leading-relaxed">${escapeHtml(state.writing_task2)}</textarea>
            </div>
          </div>
        `;
        const w1 = document.getElementById('pl4-w1-input');
        const w2 = document.getElementById('pl4-w2-input');
        w1?.addEventListener('input', () => {
          state.writing_task1 = w1.value;
          const cnt = w1.value.trim().split(/\s+/).filter(Boolean).length;
          const el = document.getElementById('pl4-wc1');
          if (el) el.textContent = `${cnt} từ`;
          persistState();
        });
        w2?.addEventListener('input', () => {
          state.writing_task2 = w2.value;
          const cnt = w2.value.trim().split(/\s+/).filter(Boolean).length;
          const el = document.getElementById('pl4-wc2');
          if (el) el.textContent = `${cnt} từ`;
          persistState();
        });
      } else {
        stage.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
            ${(paper.speaking_prompts || []).map((sp) => `
              <div class="glass-card p-5 space-y-3">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-theme-primary">${escapeHtml(sp.title)}</span>
                  <span class="badge-cefr ${cefrClass(sp.cefr.split('-')[0])}">${escapeHtml(sp.cefr)}</span>
                </div>
                <p class="text-xs sm:text-sm font-semibold text-theme-primary p-3 rounded-xl surface-subtle">${escapeHtml(sp.prompt)}</p>
                <p class="text-[11px] text-theme-muted">${escapeHtml(sp.guide_vi)}</p>
                <div class="flex items-center gap-2">
                  <button type="button" class="pl4-spk-mic px-3.5 py-1.5 rounded-full bg-rose-600 text-white text-xs font-bold hover:bg-rose-700" data-sid="${escapeHtml(sp.id)}">🎤 Bắt đầu nói</button>
                  <button type="button" class="pl4-spk-hear px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-primary" data-prompt="${escapeHtml(sp.prompt)}">🔊 Nghe câu hỏi</button>
                </div>
                <textarea id="pl4-s-${escapeHtml(sp.id)}" rows="5" placeholder="Nhấn Bắt đầu nói để nhận giọng nói, hoặc gõ câu trả lời tiếng Anh..." class="pl4-s-text studio-input w-full p-3 text-xs leading-relaxed" data-sid="${escapeHtml(sp.id)}">${escapeHtml(state.speaking_responses[sp.id] || '')}</textarea>
              </div>
            `).join('')}
          </div>
        `;
        stage.querySelectorAll('.pl4-spk-hear').forEach((b) => {
          b.addEventListener('click', () => window.OmniTTS?.playNeuralTts?.(b.dataset.prompt || '', 'UK', '0%', null, 'Speaking Prompt'));
        });
        stage.querySelectorAll('.pl4-s-text').forEach((ta) => {
          ta.addEventListener('input', () => {
            state.speaking_responses[ta.dataset.sid] = ta.value;
            persistState();
          });
        });
        stage.querySelectorAll('.pl4-spk-mic').forEach((btn) => {
          btn.addEventListener('click', () => {
            const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
            if (!SR) {
              toast('Trình duyệt không hỗ trợ Web Speech mic — bạn có thể gõ trực tiếp vào ô bên dưới.', 'warning');
              return;
            }
            if (spkIsRec) {
              try { spkRecognition?.stop(); } catch (_) {}
              spkIsRec = false;
              btn.textContent = '🎤 Bắt đầu nói';
              return;
            }
            const sid = btn.dataset.sid;
            const ta = document.getElementById(`pl4-s-${sid}`);
            spkRecognition = new SR();
            spkRecognition.lang = 'en-US';
            spkRecognition.continuous = true;
            spkRecognition.interimResults = true;
            const baseVal = ta ? ta.value.trim() : '';
            spkRecognition.onresult = (ev) => {
              let full = '';
              for (let i = 0; i < ev.results.length; i++) full += ev.results[i][0].transcript + ' ';
              const merged = (baseVal ? baseVal + ' ' : '') + full.trim();
              if (ta) ta.value = merged;
              state.speaking_responses[sid] = merged;
              persistState();
            };
            spkRecognition.onend = () => {
              spkIsRec = false;
              btn.textContent = '🎤 Bắt đầu nói';
            };
            spkRecognition.start();
            spkIsRec = true;
            btn.textContent = '⏹ Dừng ghi âm';
          });
        });
      }
    };

    const submitPlacement4Skills = async () => {
      const btn = document.getElementById('pl4-submit-btn');
      if (btn) { btn.disabled = true; btn.textContent = 'Đang chấm điểm 4 kỹ năng...'; }
      try {
        const res = await window.OmniAPI.post('/api/placement/full-4skills/submit', {
          listening_answers: state.listening_answers,
          reading_answers: state.reading_answers,
          writing_task1: state.writing_task1,
          writing_task2: state.writing_task2,
          speaking_responses: state.speaking_responses,
          elapsed_sec: Math.max(15, elapsedSec),
        });
        clearExamSession();
        cleanupExamTimers();
        exitExamLockdown();
        window.OmniSFX?.play('levelup');
        confetti();
        if (res.profile) window.OmniUI?.updateTopbarProfile?.(res.profile);

        const sk = res.skills || {};
        const resultArea = document.getElementById('cbt-result-area');
        if (resultArea) {
          resultArea.classList.remove('hidden');
          resultArea.innerHTML = `
            <div class="luxury-card p-6 border border-emerald-500/40 space-y-5">
              <div class="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div class="text-xs font-bold uppercase text-emerald-600">Kết quả Đánh giá Trình độ 4 Kỹ năng</div>
                  <div class="text-2xl font-extrabold text-theme-primary mt-1">
                    Trình độ CEFR: <span class="text-indigo-600 font-mono">${escapeHtml(res.overall_cefr)}</span>
                    • IELTS ~<span class="font-mono text-emerald-600">${res.overall_band}</span>
                    • TOEIC ~<span class="font-mono text-blue-600">${res.toeic_estimate}</span>
                  </div>
                </div>
                <div class="flex flex-wrap gap-2">
                  <button id="pl4-apply-cefr-btn" type="button" class="btn-primary-gradient px-4 py-2 text-xs font-bold">Áp dụng lọc ${escapeHtml(res.overall_cefr)} toàn app</button>
                  <button id="pl4-back-lobby-btn" type="button" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">← Về Sảnh Phòng Thi</button>
                </div>
              </div>
              <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div class="p-3.5 rounded-2xl surface-subtle"><div class="font-bold text-cyan-700">Listening</div><div class="text-lg font-mono font-extrabold text-theme-primary">${sk.listening?.band || 0} (${sk.listening?.cefr})</div><div class="text-theme-muted">${sk.listening?.score || 0}/${sk.listening?.total || 12} câu đúng</div></div>
                <div class="p-3.5 rounded-2xl surface-subtle"><div class="font-bold text-emerald-700">Reading</div><div class="text-lg font-mono font-extrabold text-theme-primary">${sk.reading?.band || 0} (${sk.reading?.cefr})</div><div class="text-theme-muted">${sk.reading?.score || 0}/${sk.reading?.total || 18} câu đúng</div></div>
                <div class="p-3.5 rounded-2xl surface-subtle"><div class="font-bold text-indigo-700">Writing</div><div class="text-lg font-mono font-extrabold text-theme-primary">${sk.writing?.band || 0} (${sk.writing?.cefr})</div><div class="text-theme-muted">${sk.writing?.word_count || 0} từ</div></div>
                <div class="p-3.5 rounded-2xl surface-subtle"><div class="font-bold text-rose-700">Speaking</div><div class="text-lg font-mono font-extrabold text-theme-primary">${sk.speaking?.band || 0} (${sk.speaking?.cefr})</div><div class="text-theme-muted">${sk.speaking?.word_count || 0} từ</div></div>
              </div>
              <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed p-3.5 rounded-2xl bg-indigo-500/[0.06] border border-indigo-500/20">${escapeHtml(res.recommendation_vi || '')}</p>
            </div>
          `;
          document.getElementById('pl4-apply-cefr-btn')?.addEventListener('click', () => {
            window.OmniUI?.setGlobalCefr?.(res.overall_cefr);
          });
          document.getElementById('pl4-back-lobby-btn')?.addEventListener('click', () => renderExamsLobby(currentExamType));
          resultArea.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
        toast(`Hoàn thành Test 4 Kỹ năng: Trình độ ${res.overall_cefr}!`, 'success');
      } catch (err) {
        autoSubmitting = false;
        if (btn) { btn.disabled = false; btn.textContent = 'Nộp bài & Chấm 4 Kỹ Năng'; }
        toast(`Lỗi chấm bài 4 kỹ năng: ${err.message}`, 'error');
      }
    };

    renderTabContent();
    window.OmniUI?.mountLiquidPills?.(document.getElementById('pl4-tabs-bar'));
    startCountdownTimer(submitPlacement4Skills);

    document.querySelectorAll('.pl4-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.activeTab = btn.dataset.pl4Tab;
        persistState();
        document.querySelectorAll('.pl4-tab-btn').forEach((b) => b.classList.toggle('is-active', b === btn));
        window.OmniUI?.mountLiquidPills?.(document.getElementById('pl4-tabs-bar'));
        renderTabContent();
      });
    });

    document.getElementById('pl4-reload-btn')?.addEventListener('click', () => window.location.reload());
    document.getElementById('pl4-end-early-btn')?.addEventListener('click', () => {
      showConfirmEndExam(() => {
        clearExamSession();
        cleanupExamTimers();
        exitExamLockdown();
        renderExamsLobby(currentExamType);
      });
    });
    document.getElementById('pl4-submit-btn')?.addEventListener('click', submitPlacement4Skills);
    renderLucide();
  }

  async function resumeLockedSession() {
    const sess = loadExamSession();
    if (!sess) {
      exitExamLockdown();
      await renderExamsLobby(currentExamType);
      return;
    }
    if (sess.kind === 'placement_4skill') {
      renderPlacement4SkillShell(sess.exam, sess);
    } else {
      renderExamSimulatorShell(sess.exam, sess);
    }
  }

  function cleanupExamTimers() {
    speakingSession?.dispose();
    speakingSession = null;
    if (!hasActiveLockedSession()) {
      window.isExamLocked = false;
    }
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
    if (spkPrepInterval) { clearInterval(spkPrepInterval); spkPrepInterval = null; }
    isPlayingAudio = false;
    window.OmniTTS?.stop();
    if (spkIsRec) {
      try { spkRecognition?.stop(); } catch (_) {}
      spkIsRec = false;
    }
  }

  function parseJsonSafe(raw, fallback) {
    if (raw && typeof raw === 'object') return raw;
    if (typeof raw === 'string') {
      try { return JSON.parse(raw); } catch (_) { return fallback; }
    }
    return fallback;
  }

  window.OmniExams = {
    renderExamsLobby,
    openExamSimulator,
    openPlacement4SkillExam,
    hasActiveLockedSession,
    resumeLockedSession,
    cleanupExamTimers,
  };
})();
