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
  let activeEndTimestampMs = 0;
  let activeStartedAtMs = 0;
  let autoSubmitting = false;
  let highContrastCbt = false;
  let prevSkinBeforeCbt = null;
  let lastAiEval = null;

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
    activeEndTimestampMs = 0;
    activeStartedAtMs = 0;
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

  // Speaking mic state
  let spkRecognition = null;
  let spkIsRec = false;
  let spkPrepInterval = null;

  async function fetchFilteredExams() {
    const params = new URLSearchParams();
    if (currentExamType) params.set('exam_type', currentExamType);
    if (examCefr) params.set('cefr', examCefr);
    if (examSearch) params.set('q', examSearch);
    const qs = params.toString();
    const res = await window.OmniAPI.get(`/api/exams${qs ? `?${qs}` : ''}`);
    const list = Array.isArray(res) ? res : (res.exams || res.items || []);
    allLoadedExams = list;
    window.OmniState.examsList = list;
    return list;
  }

  async function renderExamsLobbyStage() {
    const stage = document.getElementById('ex-lobby-stage');
    if (!stage) return;
    stage.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang lọc danh sách đề thi...</div>`;

    try {
      await fetchFilteredExams();
      const totalEl = document.querySelector('#ex-glass-filter .glass-cefr-total');
      if (totalEl) totalEl.textContent = `${allLoadedExams.length} đề thi`;

      const SYSTEMS = [
        {
          id: 'IELTS',
          officialSample: 'https://ielts.org/take-a-test/preparation-resources/sample-test-questions',
          title: 'Cambridge IELTS',
          badge: 'Band 5.0–9.0',
          desc: 'Listening Sec 1–4 • Academic Reading Passage 1–3 • Writing Task 1–2 • Speaking',
          icon: 'award',
          accent: 'text-blue-600 bg-blue-50 border-blue-200',
        },
        {
          id: 'TOEIC',
          officialSample: 'https://www.ets.org/toeic/test-takers/prepare.html',
          title: 'ETS TOEIC L&R',
          badge: 'Parts 1–7',
          desc: 'Photos, Q-Response, Conversations, Talks, Incomplete Sentences, Text Completion & Reading',
          icon: 'briefcase',
          accent: 'text-emerald-600 bg-emerald-50 border-emerald-200',
        },
        {
          id: 'APTIS',
          officialSample: 'https://www.britishcouncil.org/exam/english/aptis/prepare-general',
          title: 'Aptis ESOL',
          badge: 'A1–C2 CEFR',
          desc: 'British Council Core Grammar & Vocab • Reading • Listening • Writing • Speaking',
          icon: 'layers',
          accent: 'text-violet-600 bg-violet-50 border-violet-200',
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
        return `
          <div class="glass-card glass-card-interactive p-5 flex flex-col justify-between gap-4 ${isChecked ? 'ring-2 ring-indigo-500/45' : ''}">
            <div class="space-y-2">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="badge-cefr ${cefrClass(ex.cefr || 'B1')}">${escapeHtml(ex.cefr || 'B1')}</span>
                  <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badgeCls}">${escapeHtml(ex.part || ex.skill)}</span>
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
      const distinctVolumes = Array.from(new Set(sysExams.map((e) => e.volume || `${sysMeta.title} Official Set`).filter(Boolean)));
      const showVolumeGridFirst = activeVolumeFilter === 'all' && !examSearch && distinctVolumes.length >= 1;

      if (showVolumeGridFirst) {
        const groupedVols = distinctVolumes.map((vol) => {
          const items = sysExams.filter((e) => (e.volume || `${sysMeta.title} Official Set`) === vol);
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
                    Thi Full ⚡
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
            const ids = sysExams.filter((e) => (e.volume || `${sysMeta.title} Official Set`) === v).map((e) => Number(e.id));
            if (ids.length) openMergedExamSimulator(ids, true);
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
        : sysExams.filter((e) => (e.volume || `${sysMeta.title} Official Set`) === activeVolumeFilter);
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
                3. Thi Full Bộ Đề Này ⚡
              </button>
              ${currentExamType === 'IELTS' ? `
                <div class="inline-flex items-center p-0.5 rounded-full surface-subtle hairline-border text-xs font-semibold">
                  <button type="button" class="ex-ielts-mode-btn px-3 py-1 rounded-full ${ieltsMode === 'practice' ? 'bg-indigo-600 text-white' : 'text-theme-muted'}" data-mode="practice">🎯 IELTS Practice</button>
                  <button type="button" class="ex-ielts-mode-btn px-3 py-1 rounded-full ${ieltsMode === 'inspera' ? 'bg-slate-900 text-white' : 'text-theme-muted'}" data-mode="inspera">🖥️ Official Inspera CBT</button>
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
              Tick ô [✓] trên từng Part để tự ghép đề hoặc bấm Thi Full Bộ Đề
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
            : 'Tick ô [✓] trên từng Part để tự ghép đề hoặc bấm Thi Full Bộ Đề';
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
        openMergedExamSimulator(fullIds, true);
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
      <div id="ex-lobby-stage" class="space-y-6"></div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(container, {
      onCefrChange: (lvl) => {
        examCefr = lvl;
        examCefrOverridden = true;
        renderExamsLobbyStage();
      },
      onSearchChange: (q) => {
        examSearch = q;
        renderExamsLobbyStage();
      },
    });

    await renderExamsLobbyStage();
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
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

  async function openMergedExamSimulator(examIds, isFullMock = false) {
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    lastAiEval = null;
    container.innerHTML = `<div class="luxury-card p-6 text-sm text-theme-muted">Đang ghép các phần thi &amp; nạp quy chế hội đồng...</div>`;

    try {
      const res = await window.OmniAPI.post('/api/exams/merged', { exam_ids: examIds, is_full_mock: isFullMock });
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
        council: 'Hội đồng Thi IDP / British Council (Inspera Computer-Delivered IELTS)',
        rules: [
          'Không rời khỏi màn hình thi hay mở tab tra cứu từ điển ngoài hệ thống trong giờ làm bài.',
          'Với Reading: hỗ trợ bôi đen hoặc chuột phải để Tô vàng (Highlight) & Ghi chú nhanh.',
          'Với Listening: Audio chuẩn phát theo đúng trình tự; kiểm tra kỹ chính tả trước khi nộp.',
          'Trợ lý AI LUMIX tự động chuyển sang Chế độ Giám thị Nghiêm ngặt — tuyệt đối không nhắc bài.',
        ],
      },
      TOEIC: {
        council: 'Hội đồng Thi IIG Việt Nam (Computer-Delivered TOEIC Listening & Reading)',
        rules: [
          'Quy chế IIG bắt buộc: Part 1 (Mô tả tranh) & Part 2 (Hỏi-Đáp) ẩn toàn bộ câu chữ trên màn hình.',
          'Mỗi đoạn audio Part 3 & Part 4 phản ánh chuẩn tốc độ thi thật (100 câu Nghe / 100 câu Đọc).',
          'Không chụp ảnh màn hình hoặc sử dụng tài liệu ngoài; hệ thống sẽ tự khóa đáp án khi hết giờ.',
        ],
      },
      APTIS: {
        council: 'Hội đồng Khảo thí British Council (Aptis ESOL Computer Test)',
        rules: [
          'Cấu trúc 5 hợp phần: Grammar & Vocabulary, Reading, Listening, Writing, Speaking.',
          'Sử dụng bảng điều hướng câu hỏi (Question Palette) bên dưới để gắn cờ xem lại câu chưa chắc chắn.',
          'Hệ thống tự động ghi nhận kết quả và đối chiếu khung CEFR A1–C.',
        ],
      },
      SCHOOL: {
        council: 'Hội đồng Coi thi Kỳ thi Tốt nghiệp THPT Quốc gia (Chuẩn Bộ GD&ĐT)',
        rules: [
          'Thời gian làm bài chuẩn 50 phút — 50 câu trắc nghiệm tổng hợp Phát âm, Trọng âm, Ngữ pháp & Đọc hiểu.',
          'Thí sinh làm bài độc lập; sau khi nộp sẽ có giải thích chi tiết từng câu bằng tiếng Việt.',
        ],
      },
    };
    const info = COUNCIL_INFO[et] || COUNCIL_INFO.IELTS;

    container.innerHTML = `
      <div class="max-w-3xl mx-auto space-y-5">
        <div class="luxury-card p-6 sm:p-8 space-y-6">
          <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
            <div class="flex items-center gap-2.5">
              <span class="px-3 py-1 rounded-full bg-carbon text-white text-xs font-bold tracking-wide">${escapeHtml(et)}</span>
              <span class="text-xs font-mono text-indigo-600 font-semibold">${escapeHtml(exam.skill || '')} • ${exam.duration_mins || 20} phút</span>
            </div>
            <button id="brief-back-btn" class="px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-muted hover:text-theme-primary">← Quay lại chọn đề</button>
          </div>

          <div class="space-y-1">
            <div class="text-xs font-bold uppercase tracking-wider text-indigo-600">${escapeHtml(info.council)}</div>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">${escapeHtml(exam.title)}</h1>
            <p class="text-xs text-theme-muted">Thí sinh: <strong class="text-theme-primary">${escapeHtml(candidateName)}</strong> • Số lượng: <strong>${questions.length || 'Bài tự luận/nói'}</strong></p>
          </div>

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
              <span>Kiểm Tra Tai Nghe &amp; Micro (Bắt Buộc Trước Khi Tính Giờ)</span>
            </div>
            <div class="flex flex-wrap items-center gap-2.5">
              <button type="button" id="brief-sound-test-btn" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-semibold flex items-center gap-2 hover:opacity-90">
                <span>🔊 Phát âm thanh thử</span>
              </button>
              <button type="button" id="brief-mic-test-btn" class="px-4 py-2 rounded-full surface-subtle text-xs font-semibold text-theme-primary">
                🎤 Kiểm tra Micro
              </button>
              <span id="brief-media-status" class="text-xs text-theme-muted font-mono">Nhấn phát âm thanh để kiểm tra tai nghe.</span>
            </div>

            <div class="space-y-2 pt-2 border-t border-cyan-500/20">
              <label class="flex items-center gap-2.5 text-xs sm:text-sm font-medium text-theme-primary cursor-pointer">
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
      const ok = Boolean(chkA?.checked && chkR?.checked);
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
        'Welcome to the official computer delivered test. Can you hear this sound check clearly?',
        'UK',
        '+0%',
        () => { if (st) st.textContent = '✓ Âm thanh ổn định! Hãy tích xác nhận bên dưới.'; },
        'Sound Check'
      );
    });

    document.getElementById('brief-mic-test-btn')?.addEventListener('click', async () => {
      const st = document.getElementById('brief-media-status');
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((t) => t.stop());
        if (st) st.textContent = '✓ Micro hoạt động tốt!';
      } catch (_) {
        if (st) st.textContent = 'Không thể mở Micro (chỉ bắt buộc với phần thi Speaking).';
      }
    });

    startBtn?.addEventListener('click', () => {
      if (!chkA?.checked || !chkR?.checked) return;
      try {
        document.documentElement.requestFullscreen?.().catch(() => {});
      } catch (_) {}
      exam.is_full_mock = true;
      renderExamSimulatorShell(exam);
    });

    renderLucide();
  }

  function bindExamAnswerAutoSave(exam) {
    const collectAndSave = () => {
      const answers = {};
      (exam.questions || []).forEach((q, idx) => {
        const qid = String(q.id || `q${idx + 1}`);
        const radio = document.querySelector(`input[name="cbt-q-${CSS.escape(qid)}"]:checked`);
        const textIn = document.querySelector(`input[type="text"][name="cbt-q-${CSS.escape(qid)}"]`);
        const selIn = document.querySelector(`select[name="cbt-q-${CSS.escape(qid)}"]`);
        const reIn = document.querySelector(`input.cbt-ans-reorder[data-qid="${CSS.escape(qid)}"]`);
        const val = radio ? radio.value : (selIn ? selIn.value : (reIn ? reIn.value : (textIn ? textIn.value : '')));
        if (val !== '') answers[qid] = val;
      });
      const wrVal = document.getElementById('wr-essay-input')?.value || '';
      const spkVal = document.getElementById('spk-transcript-input')?.value || '';
      saveExamSession({ answers, writing_notes: wrVal, speaking_notes: spkVal });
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
      const radios = document.querySelectorAll(`input[name="cbt-q-${CSS.escape(qid)}"]`);
      radios.forEach((r) => {
        if (String(r.value) === String(val)) r.checked = true;
      });
      const textIn = document.querySelector(`input[type="text"][name="cbt-q-${CSS.escape(qid)}"]`);
      if (textIn) textIn.value = String(val);
      const selIn = document.querySelector(`select[name="cbt-q-${CSS.escape(qid)}"]`);
      if (selIn) selIn.value = String(val);
      const reIn = document.querySelector(`input.cbt-ans-reorder[data-qid="${CSS.escape(qid)}"]`);
      if (reIn) reIn.value = String(val);
    });
    const wrIn = document.getElementById('wr-essay-input');
    if (wrIn && session.writing_notes) {
      wrIn.value = session.writing_notes;
      wrIn.dispatchEvent(new Event('input', { bubbles: true }));
    }
    const spkIn = document.getElementById('spk-transcript-input');
    if (spkIn && session.speaking_notes) spkIn.value = session.speaking_notes;
  }

  function showConfirmEndExam(onConfirm) {
    const existing = document.getElementById('cbt-confirm-overlay');
    if (existing) existing.remove();
    const ov = document.createElement('div');
    ov.id = 'cbt-confirm-overlay';
    ov.className = 'fixed inset-0 z-[150] flex items-center justify-center p-4 modal-backdrop';
    ov.innerHTML = `
      <div class="auth-modal-card w-full max-w-sm p-6 rounded-3xl space-y-4 text-center">
        <div class="w-11 h-11 mx-auto rounded-full bg-rose-500/15 text-rose-600 flex items-center justify-center font-bold text-lg">⚠️</div>
        <h3 class="text-base font-bold text-theme-primary">Kết thúc bài thi ngay bây giờ?</h3>
        <p class="text-xs text-theme-muted leading-relaxed">Nếu kết thúc sớm mà chưa nộp, tiến trình bài thi đang làm sẽ bị hủy và thoát khỏi chế độ phòng thi.</p>
        <div class="flex items-center justify-center gap-2.5 pt-1">
          <button id="cbt-cfm-cancel" type="button" class="px-4 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-primary">Tiếp tục làm bài</button>
          <button id="cbt-cfm-ok" type="button" class="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold hover:bg-rose-700">Kết thúc phòng thi</button>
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
    const durationMins = Number(exam.duration_mins) || 20;
    if (resumeSession && Number.isFinite(Number(resumeSession.endTimestampMs))) {
      activeEndTimestampMs = Number(resumeSession.endTimestampMs);
      activeStartedAtMs = Number(resumeSession.startedAtMs) || Date.now();
    } else {
      activeStartedAtMs = Date.now();
      activeEndTimestampMs = activeStartedAtMs + durationMins * 60 * 1000;
    }
    remainingSec = Math.max(0, Math.ceil((activeEndTimestampMs - Date.now()) / 1000));
    elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));

    const skill = String(exam.skill || 'reading').toLowerCase();
    const content = parseJsonSafe(exam.content || exam.content_json, {});
    const questions = parseJsonSafe(exam.questions || exam.questions_json, []);
    activeExam.questions = questions;

    enterExamLockdown();
    saveExamSession({
      kind: 'standard',
      exam,
      startedAtMs: activeStartedAtMs,
      endTimestampMs: activeEndTimestampMs,
      answers: resumeSession?.answers || {},
      writing_notes: resumeSession?.writing_notes || '',
      speaking_notes: resumeSession?.speaking_notes || '',
    });

    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const isInspera = String(exam.exam_type || '').toUpperCase() === 'IELTS' && ieltsMode === 'inspera';

    container.innerHTML = `
      <div id="cbt-shell" class="space-y-4 ${highContrastCbt ? 'bg-white text-slate-900 p-4 rounded-2xl' : ''}">
        <div class="${isAptis ? 'aptis-bc-header rounded-2xl border' : 'glass-card'} p-3.5 sm:px-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="px-2.5 py-1 rounded-full ${isAptis ? 'bg-white/15 text-white border border-white/25' : 'bg-rose-500/12 border border-rose-500/30 text-rose-700'} text-[11px] font-bold whitespace-nowrap shrink-0">
              ${isAptis ? 'British Council • Aptis ESOL' : (isInspera ? '🖥️ Official Inspera CBT' : '🔒 Phòng thi độc lập')}
            </span>
            <div class="min-w-0">
              <div class="text-xs font-mono ${isAptis ? 'text-purple-200' : 'text-indigo-400'} uppercase">${escapeHtml(exam.exam_type)} • ${escapeHtml(exam.skill)}</div>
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

        <div class="cbt-split-pane cbt-resizable" id="cbt-split-container">
          <div class="glass-card p-5 space-y-4 max-h-[70vh] overflow-y-auto" id="cbt-left-pane"></div>
          <div id="cbt-split-resizer" class="cbt-split-resizer" title="Kéo ngang ↔ để điều chỉnh độ rộng">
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
      let dragging = false;
      resizer.addEventListener('pointerdown', (ev) => {
        dragging = true;
        resizer.setPointerCapture?.(ev.pointerId);
      });
      window.addEventListener('pointermove', (ev) => {
        if (!dragging || !splitBox.isConnected) return;
        const rect = splitBox.getBoundingClientRect();
        if (rect.width <= 0) return;
        const pct = Math.min(72, Math.max(28, ((ev.clientX - rect.left) / rect.width) * 100));
        lPane.style.width = `${pct.toFixed(1)}%`;
      });
      window.addEventListener('pointerup', () => { dragging = false; });
    }

    document.getElementById('aptis-av-check-btn')?.addEventListener('click', async () => {
      window.OmniTTS?.playNeuralTts?.('Audio check successful. Please speak into your microphone.', 'UK', '+0%');
      let micOk = false;
      if (navigator.mediaDevices?.getUserMedia) {
        try {
          const st = await navigator.mediaDevices.getUserMedia({ audio: true });
          st.getTracks().forEach((t) => t.stop());
          micOk = true;
        } catch (_) {}
      }
      toast(micOk ? 'Loa & Microphone Aptis ESOL hoạt động tốt!' : 'Đã phát âm thanh kiểm tra Loa (Micro chưa cấp quyền).', micOk ? 'success' : 'info');
    });

    startCountdownTimer(() => submitCurrentExam(exam));

    document.getElementById('cbt-reload-btn')?.addEventListener('click', () => {
      window.location.reload();
    });
    document.getElementById('cbt-end-early-btn')?.addEventListener('click', () => {
      showConfirmEndExam(() => {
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

    if (skill === 'mixed_full') {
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
    bindExamAnswerAutoSave(exam);

    document.getElementById('cbt-submit-btn')?.addEventListener('click', () => submitCurrentExam(exam));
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
      if (activeEndTimestampMs > 0) {
        remainingSec = Math.max(0, Math.ceil((activeEndTimestampMs - Date.now()) / 1000));
        elapsedSec = Math.max(0, Math.floor((Date.now() - activeStartedAtMs) / 1000));
      } else if (remainingSec > 0) {
        elapsedSec++;
        remainingSec--;
      }
      const el = document.getElementById('cbt-timer');
      if (el) el.textContent = formatDuration(remainingSec);
      if (activeEndTimestampMs > 0 && remainingSec <= 0 && !autoSubmitting && typeof onTimeout === 'function') {
        autoSubmitting = true;
        clearInterval(timerInterval);
        timerInterval = null;
        toast('Hết giờ làm bài! Hệ thống đang tự động nộp bài...', 'warning');
        onTimeout();
      }
    };
    tick();
    timerInterval = setInterval(tick, 1000);
  }

  /* ---------------- Reading / Grammar / TOEIC Parts 5-7 Split Screen ---------------- */
  function renderReadingWorkspace(leftPane, rightPane, exam, content, questions) {
    const passageText = content.passage || content.text || content.article || '';
    const paragraphs = content.paragraphs || (passageText ? passageText.split(/\n\n+/) : []);

    leftPane.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-glass)]">
        <span class="text-xs font-bold uppercase tracking-wider text-emerald-400">Tài liệu Đọc &amp; Highlight</span>
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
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
      menu.querySelector('[data-act="hl-note"]')?.addEventListener('click', () => {
        const picked = sel.toString().trim().slice(0, 180);
        if (picked) {
          window.OmniAPI?.post?.('/api/notes', { word_or_title: picked.slice(0, 48), content: picked, tags: 'reading-note' }).catch(() => {});
          toast('Đã lưu đoạn ghi chú vào Sổ tay!', 'success');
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
    try {
      const mark = document.createElement('mark');
      mark.className = cls;
      mark.appendChild(range.extractContents());
      range.insertNode(mark);
      sel.removeAllRanges();
    } catch (_) {
      toast('Vui lòng bôi đen trong cùng một đoạn văn.', 'warning');
    }
  }

  /* ---------------- Listening Neural TTS Scrubber + Questions ---------------- */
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
    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const isInspera = String(exam.exam_type || '').toUpperCase() === 'IELTS' && ieltsMode === 'inspera';
    let aptisPlaysUsed = 0;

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
      const accent = currentAudioIdx % 2 === 0 ? 'UK' : 'US';
      window.OmniTTS.playNeuralTts(seg.text || '', accent, audioRate, () => {
        if (isPlayingAudio && currentAudioIdx < audioSegments.length - 1) {
          playAt(currentAudioIdx + 1);
        } else {
          isPlayingAudio = false;
          const btn = document.getElementById('lst-play-btn');
          if (btn) btn.innerHTML = '<i data-lucide="play" class="w-4 h-4"></i><span>Phát Audio</span>';
          renderLucide();
        }
      });
    };

    document.getElementById('lst-play-btn')?.addEventListener('click', () => {
      if (isPlayingAudio) {
        isPlayingAudio = false;
        window.OmniTTS.stop();
        document.getElementById('lst-play-btn').innerHTML = `<i data-lucide="play" class="w-4 h-4"></i><span>${isAptis ? 'Tiếp tục' : 'Tiếp tục'}</span>`;
      } else {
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
        document.getElementById('lst-play-btn').innerHTML = '<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>';
        playAt(currentAudioIdx);
      }
      renderLucide();
    });
    document.getElementById('inspera-play-start-btn')?.addEventListener('click', () => {
      document.getElementById('inspera-headset-overlay')?.remove();
      document.getElementById('lst-play-btn')?.click();
    });
    leftPane.querySelectorAll('.lst-rec-jump').forEach((btn) => {
      btn.addEventListener('click', () => {
        isPlayingAudio = true;
        playAt(Number(btn.dataset.idx || 0));
      });
    });
    document.getElementById('lst-prev-btn')?.addEventListener('click', () => playAt(currentAudioIdx - 1));
    document.getElementById('lst-next-btn')?.addEventListener('click', () => playAt(currentAudioIdx + 1));
    document.getElementById('lst-scrubber')?.addEventListener('input', (e) => playAt(Number(e.target.value)));
    document.getElementById('lst-rate-select')?.addEventListener('change', (e) => { audioRate = e.target.value || '0%'; });
    document.getElementById('lst-toggle-script')?.addEventListener('click', () => {
      document.getElementById('lst-transcript-box')?.classList.toggle('hidden');
    });

    renderObjectiveQuestions(rightPane, questions);
  }

  function renderObjectiveQuestions(rightPane, questions) {
    const fastHtml = (txt) => (questions.length > 50 ? escapeHtml(txt) : wrapClickableWords(txt));
    const isToeic = String(activeExam?.exam_type || '').toUpperCase() === 'TOEIC';
    const flaggedSet = new Set();

    rightPane.innerHTML = `
      <div class="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-indigo-400 pb-2 border-b border-[var(--border-glass)]">
        <span>Bảng Câu Hỏi (${questions.length} câu)</span>
        <span class="text-[11px] font-mono text-theme-muted">Bấm số câu bên dưới để nhảy nhanh</span>
      </div>
      <div class="space-y-4 pb-4" id="cbt-questions-list">
        ${questions.map((q, idx) => {
          const qid = q.id || `q${idx + 1}`;
          const opts = q.options || q.choices || [];
          const pLow = String(q.prompt || q.question || '').toLowerCase();
          const isToeicP12 = isToeic && (q.part === 1 || q.part === 2 || pLow.includes('part 1') || pLow.includes('part 2'));
          const hideOpt = Boolean(q.hide_text_until_answered || isToeicP12);
          const rawQText = String(q.question || q.prompt || '').replace(/^\s*(?:Q(?:uestion)?\s*)?\d+\s*[\.\)\:\-]\s*/i, '').trim();
          const isInlineGap = !opts.length && (q.item_type === 'gap_fill' || /_{3,}/.test(rawQText));
          const isAptisDropdown = ['vocab_match', 'inline_dropdown', 'opinion_match', 'heading_match', 'speaker_match'].includes(q.item_type) || (opts.length >= 2 && opts.length <= 4 && /\b(man|woman|both|person\s*\d|speaker\s*[a-d])\b/i.test(opts.join(' ')));
          const qHeadingHtml = isInlineGap
            ? `${idx + 1}. ${escapeHtml(rawQText).replace(/_{3,}/g, `<input type="text" name="cbt-q-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}" placeholder="(${idx + 1})..." class="studio-input cbt-ans-text inline-block w-36 px-2.5 py-1 mx-1 text-xs sm:text-sm font-mono border-indigo-400/60" />`)}`
            : `${idx + 1}. ${fastHtml(rawQText)}`;
          return `
            <div class="p-4 rounded-xl surface-subtle space-y-2.5 cbt-q-card" id="cbt-card-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}">
              <div class="flex items-start justify-between gap-2">
                <div class="text-sm font-bold text-theme-primary leading-relaxed">${qHeadingHtml}</div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <button type="button" class="cbt-flag-btn px-2 py-0.5 rounded-md surface-subtle text-[10px] font-bold text-theme-muted hover:text-amber-600" data-qid="${escapeHtml(qid)}" title="Đánh dấu xem lại">⚑</button>
                  ${q.audio_prompt ? `<button type="button" class="cbt-play-q-btn px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-600 font-mono text-[10px] font-bold" data-audio="${escapeHtml(q.audio_prompt)}">🔊 Nghe</button>` : ''}
                  ${q.topic_tag ? `<span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-400 font-mono text-[10px]">${escapeHtml(q.topic_tag)}</span>` : ''}
                </div>
              </div>
              ${q.chart_spec || q.chart ? renderSvgChartFromSpec(q.chart_spec || q.chart) : ''}
              ${q.image_url ? `
                <div class="rounded-xl overflow-hidden border border-[var(--border-glass)] bg-slate-950/5 p-2 space-y-1">
                  <img src="${escapeHtml(q.image_url)}" alt="${escapeHtml(q.scene_label || 'Exam Scene Photograph')}" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="cbt-zoom-img w-full max-h-56 object-cover rounded-lg cursor-zoom-in" data-zoom="${escapeHtml(q.image_url)}" data-cap="${escapeHtml(q.scene_label || '')}" />
                  <div class="text-[10px] font-mono text-theme-muted flex justify-between"><span>📷 ${escapeHtml(q.scene_label || 'Real Photo Prompt')}</span><span>Bấm ảnh để phóng to</span></div>
                </div>
              ` : ''}
              ${Array.isArray(q.image_urls) && q.image_urls.length ? `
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
                  <div class="text-[11px] font-mono text-indigo-500 font-semibold">📌 Kéo câu vào đây hoặc bấm ↑ / ↓ để sắp xếp đúng thứ tự (Aptis Part 2–3):</div>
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
                  <input type="hidden" name="cbt-q-${escapeHtml(qid)}" class="cbt-ans-reorder" data-qid="${escapeHtml(qid)}" value="${escapeHtml((q.jumbled_sentences || []).join('|'))}" />
                </div>
              ` : (isAptisDropdown && opts.length) ? `
                <div class="space-y-2">
                  ${q.paragraph_text ? `<div class="p-2.5 rounded-lg bg-[var(--bg-elevated-solid)] text-xs text-theme-secondary leading-relaxed">${wrapClickableWords(q.paragraph_text)}</div>` : ''}
                  <select name="cbt-q-${escapeHtml(qid)}" data-qid="${escapeHtml(qid)}" class="studio-input cbt-ans-select w-full px-3 py-2 text-xs sm:text-sm font-medium">
                    <option value="">-- Chọn đáp án phù hợp (Man/Woman/Both · Person · Headings) --</option>
                    ${opts.map((opt) => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`).join('')}
                  </select>
                </div>
              ` : opts.length ? `
                <div class="space-y-1.5">
                  ${opts.map((opt, oi) => {
                    const letter = String.fromCharCode(65 + oi);
                    return `
                      <label class="flex items-center gap-2.5 p-2.5 rounded-lg border border-[var(--border-glass)] hover:border-[var(--border-accent)] cursor-pointer text-xs sm:text-sm text-theme-secondary">
                        <input type="radio" name="cbt-q-${escapeHtml(qid)}" value="${escapeHtml(opt)}" class="accent-indigo-500 cbt-ans-radio ${hideOpt ? 'cbt-hidden-opt' : ''}" data-qid="${escapeHtml(qid)}" />
                        <span class="cbt-opt-label" data-full="${escapeHtml(opt)}">${hideOpt ? `(${letter}) [Ẩn chữ theo quy chế IIG — Nghe Audio để chọn]` : fastHtml(opt)}</span>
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
            <span>Bảng câu hỏi (${questions.length} câu) — Bấm số câu để nhảy nhanh</span>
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

    const palScope = document.getElementById('cbt-shell') || rightPane;
    const refreshPalette = () => {
      palScope.querySelectorAll('.cbt-pal-pill').forEach((pill) => {
        const qid = pill.dataset.qid;
        const radioChecked = Boolean(rightPane.querySelector(`input[type="radio"][name="cbt-q-${qid}"]:checked`));
        const textEl = rightPane.querySelector(`input[type="text"][name="cbt-q-${qid}"]`);
        const selEl = rightPane.querySelector(`select[name="cbt-q-${qid}"]`);
        const reEl = rightPane.querySelector(`input.cbt-ans-reorder[data-qid="${qid}"]`);
        const textFilled = Boolean((textEl && textEl.value.trim()) || (selEl && selEl.value.trim()) || (reEl && reEl.dataset.touched === '1'));
        const answered = radioChecked || textFilled;
        const flagged = flaggedSet.has(qid);
        pill.classList.toggle('!bg-emerald-600', answered && !flagged);
        pill.classList.toggle('!text-white', answered || flagged);
        pill.classList.toggle('!bg-amber-500', flagged);
      });
    };

    rightPane.querySelectorAll('.cbt-play-q-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniTTS.playNeuralTts(btn.dataset.audio || '', 'US', '+0%', null, 'TOEIC Audio');
      });
    });

    rightPane.querySelectorAll('.cbt-ans-radio').forEach((radio) => {
      radio.addEventListener('change', refreshPalette);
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
      btn.addEventListener('click', () => {
        const qid = btn.dataset.qid;
        if (flaggedSet.has(qid)) flaggedSet.delete(qid);
        else flaggedSet.add(qid);
        btn.classList.toggle('!bg-amber-500/20', flaggedSet.has(qid));
        btn.classList.toggle('!text-amber-600', flaggedSet.has(qid));
        refreshPalette();
      });
    });
    palScope.querySelectorAll('.cbt-pal-pill').forEach((pill) => {
      pill.addEventListener('click', () => {
        document.getElementById(`cbt-card-${pill.dataset.qid}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });
  }

  /* ---------------- Writing Workspace (SVG Charts + 4-Tab TA/CC/LR/GR Rubric + Red-Pen AI Clinic) ---------------- */
  function renderWritingWorkspace(leftPane, rightPane, exam, content) {
    const prompt = content.prompt || content.question || exam.subtitle_vi || '';
    const taskType = String(content.task_type || (exam.title.toLowerCase().includes('task 1') ? 'task1' : 'task2'));
    const isAptis = String(exam.exam_type || '').toUpperCase() === 'APTIS';
    const minWords = isAptis ? 50 : (taskType === 'task1' ? 150 : 250);
    const chartSpec = content.chart_spec || content.chart || (taskType === 'task1' && !content.visual_html ? {
      kind: 'bar',
      title: 'Biểu đồ tham khảo IELTS Writing Task 1 (%)',
      labels: ['2015', '2018', '2021', '2024'],
      series: [
        { name: 'Category A', data: [28, 41, 56, 72] },
        { name: 'Category B', data: [64, 52, 44, 31] },
      ],
    } : null);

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
            Số từ: <strong id="wr-word-count" class="text-amber-400">0</strong> / ${minWords}+
          </span>
        </div>

        ${isAptis ? `
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px] font-mono">
            <div class="p-2 rounded-xl surface-subtle border border-[var(--border-glass)]">Part 1: <strong id="aptis-wc-1" class="text-indigo-500">0/10</strong></div>
            <div class="p-2 rounded-xl surface-subtle border border-[var(--border-glass)]">Part 2: <strong id="aptis-wc-2" class="text-indigo-500">0/30</strong></div>
            <div class="p-2 rounded-xl surface-subtle border border-[var(--border-glass)]">Part 3: <strong id="aptis-wc-3" class="text-indigo-500">0/40</strong></div>
            <div class="p-2 rounded-xl surface-subtle border border-[var(--border-glass)]">Part 4: <strong id="aptis-wc-4" class="text-indigo-500">0/75</strong></div>
          </div>
        ` : `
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
      const wc = (textarea.value.trim().match(/[A-Za-z0-9'-]+/g) || []).length;
      const wcEl = document.getElementById('wr-word-count');
      if (wcEl) {
        wcEl.textContent = String(wc);
        wcEl.className = wc >= minWords ? 'text-emerald-400' : 'text-amber-400';
      }
      if (isAptis) {
        const limits = [10, 30, 40, 75];
        limits.forEach((lim, li) => {
          const el = document.getElementById(`aptis-wc-${li + 1}`);
          if (el) el.textContent = `${Math.min(lim, wc)}/${lim}`;
        });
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
            Chấm điểm AI Speaking
          </button>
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
                <span class="text-sm font-extrabold text-theme-primary">Speaking Band: <strong class="text-emerald-400 font-mono text-xl">${res.band_overall}</strong></span>
                <span class="font-mono text-xs text-cyan-400">${res.wpm} WPM • ${res.filler_count} fillers • ${res.pronunciation_match_pct}% match</span>
              </div>
              <p class="text-xs text-theme-secondary">${escapeHtml(res.examiner_summary_vi || '')}</p>
              <ul class="list-disc pl-4 text-xs text-theme-muted space-y-1">
                ${(res.tips_vi || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('')}
              </ul>
              <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] text-xs">
                <div class="font-bold text-emerald-400 mb-1">Phiên bản nâng cấp tự nhiên Band 8.0:</div>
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
    const answers = {};
    const subsetIds = [];
    (exam.questions || []).forEach((q, idx) => {
      const qid = String(q.id || `q${idx + 1}`);
      subsetIds.push(qid);
      const radio = document.querySelector(`input[name="cbt-q-${CSS.escape(qid)}"]:checked`);
      const textIn = document.querySelector(`input[type="text"][name="cbt-q-${CSS.escape(qid)}"]`);
      const selIn = document.querySelector(`select[name="cbt-q-${CSS.escape(qid)}"]`);
      const reIn = document.querySelector(`input.cbt-ans-reorder[data-qid="${CSS.escape(qid)}"]`);
      answers[qid] = radio ? radio.value : (selIn ? selIn.value : (reIn ? reIn.value : (textIn ? textIn.value : '')));
    });

    const essayNotes = document.getElementById('wr-essay-input')?.value || document.getElementById('spk-transcript-input')?.value || '';

    try {
      const res = await window.OmniAPI.post(`/api/exams/${exam.id}/submit`, {
        answers,
        duration_sec: Math.max(15, elapsedSec),
        ai_score: lastAiEval ? Number(lastAiEval.band_overall) : null,
        notes: essayNotes,
        merged_exam_ids: exam.merged_exam_ids || [],
        subset_ids: exam.is_subset ? subsetIds : [],
      });

      clearExamSession();
      cleanupExamTimers();
      exitExamLockdown();
      window.OmniSFX.play('levelup');
      confetti();

      // Reveal any hidden Part 1/2 option transcripts upon submission
      document.querySelectorAll('.cbt-opt-label').forEach((sp) => {
        if (sp.dataset.full) sp.innerHTML = wrapClickableWords(sp.dataset.full);
      });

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

      let extraTag = '';
      let aptisChartHtml = '';
      if (exam.exam_type === 'APTIS') {
        const s = Number(res.score_converted || 0);
        const cefrBand = s >= 42 ? 'C1' : (s >= 34 ? 'B2' : (s >= 24 ? 'B1' : (s >= 14 ? 'A2' : (s >= 6 ? 'A1' : 'A0'))));
        extraTag = ` (${cefrBand})`;
        const bands = ['A0', 'A1', 'A2', 'B1', 'B2', 'C1'];
        const activeIdx = bands.indexOf(cefrBand);
        aptisChartHtml = `
          <div class="w-full pt-3 border-t border-[var(--border-glass)] space-y-2">
            <div class="text-xs font-bold uppercase tracking-wider text-purple-600">Phiếu kết quả Full Test Aptis ESOL — Biểu đồ A0 → C1</div>
            <svg viewBox="0 0 420 120" class="w-full max-w-md h-auto bg-slate-950/90 rounded-xl p-2">
              ${bands.map((b, bi) => {
                const bh = 22 + bi * 13;
                const x = 18 + bi * 65;
                const y = 96 - bh;
                const hit = bi === activeIdx;
                return `<rect x="${x}" y="${y}" width="44" height="${bh}" rx="6" fill="${hit ? '#A855F7' : 'rgba(148,163,184,0.32)'}" />
                        <text x="${x + 22}" y="112" text-anchor="middle" font-size="11" font-weight="bold" fill="${hit ? '#FDE047' : '#CBD5E1'}">${b}</text>`;
              }).join('')}
            </svg>
          </div>
        `;
      } else if (exam.exam_type === 'TOEIC' && Number(res.max_score || 0) >= 101) {
        extraTag = '/990';
      }
      const unitLabel = exam.exam_type === 'IELTS' ? 'Band' : (exam.exam_type === 'APTIS' ? `điểm Aptis${extraTag}` : (exam.exam_type === 'SCHOOL' ? 'điểm THPT' : `điểm TOEIC${extraTag}`));
      window.OmniVault?.saveProgressLocal?.('exam', String(exam.id), 1, res.score_converted, { exam_type: exam.exam_type, skill: exam.skill });
      const resultArea = document.getElementById('cbt-result-area');
      if (resultArea) {
        resultArea.classList.remove('hidden');
        resultArea.innerHTML = `
          <div class="glass-card p-5 border border-emerald-500/40 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div class="text-xs font-bold uppercase text-emerald-400">Đã lưu kết quả vào Hồ sơ Phân tích</div>
              <div class="text-xl font-extrabold text-theme-primary mt-1">
                Điểm quy đổi: <span class="font-mono text-2xl text-emerald-400">${res.score_converted}</span>
                ${unitLabel}
                <span class="text-sm text-theme-muted font-normal ml-2">(Đúng ${res.score_raw}/${res.max_score})</span>
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              <button id="cbt-done-lobby-btn" type="button" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">← Về Sảnh Phòng Thi</button>
              <button onclick="window.OmniApp.navigateTo('analytics')" class="btn-primary-gradient px-4 py-2 text-xs">Xem biểu đồ & Điểm yếu →</button>
            </div>
            ${aptisChartHtml}
          </div>
        `;
        document.getElementById('cbt-done-lobby-btn')?.addEventListener('click', () => renderExamsLobby(currentExamType));
      }

      toast(`Hoàn thành bài thi! Điểm quy đổi: ${res.score_converted}`, 'success');
    } catch (err) {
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
