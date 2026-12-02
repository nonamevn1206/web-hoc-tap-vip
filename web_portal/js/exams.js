/* ==========================================================================
   OmniEnglish AI — IELTS / TOEIC / Aptis CBT Split-Screen Simulator
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, formatDuration, toast, confetti, renderLucide } = window.OmniUI;

  let currentExamType = ''; // '' = Level 1 System Cards | 'IELTS' | 'TOEIC' | 'APTIS' | 'SCHOOL'
  let activeVolumeFilter = 'all';
  let activePartFilter = 'all';
  let allLoadedExams = [];
  let selectedMergeIds = new Set();
  let activeExam = null;
  let timerInterval = null;
  let remainingSec = 0;
  let elapsedSec = 0;
  let highContrastCbt = false;
  let prevSkinBeforeCbt = null;
  let lastAiEval = null;

  // Listening scrubber state
  let audioSegments = [];
  let currentAudioIdx = 0;
  let isPlayingAudio = false;
  let audioRate = '0%';

  // Speaking mic state
  let spkRecognition = null;
  let spkIsRec = false;
  let spkPrepInterval = null;

  async function renderExamsLobby(examType = null) {
    if (examType !== null) {
      const up = String(examType).toUpperCase();
      currentExamType = up === 'ALL' ? '' : up;
      activeVolumeFilter = 'all';
      activePartFilter = 'all';
      selectedMergeIds.clear();
    }
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Phòng thi Chuyên sâu (3 Cấp)...</div>`;

    try {
      if (!allLoadedExams.length) {
        const res = await window.OmniAPI.get('/api/exams');
        allLoadedExams = Array.isArray(res) ? res : (res.exams || res.items || []);
        window.OmniState.examsList = allLoadedExams;
      }

      const SYSTEMS = [
        {
          id: 'IELTS',
          title: 'Cambridge IELTS',
          badge: 'Band 5.0–9.0',
          desc: 'Listening Sec 1–4 • Academic Reading Passage 1–3 • Writing Task 1–2 • Speaking',
          icon: 'award',
          accent: 'text-blue-600 bg-blue-50 border-blue-200',
        },
        {
          id: 'TOEIC',
          title: 'ETS TOEIC L&R',
          badge: 'Parts 1–7',
          desc: 'Photos, Q-Response, Conversations, Talks, Incomplete Sentences, Text Completion & Reading',
          icon: 'briefcase',
          accent: 'text-emerald-600 bg-emerald-50 border-emerald-200',
        },
        {
          id: 'APTIS',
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

      // LEVEL 1: SYSTEM SELECTOR CARDS
      if (!currentExamType) {
        container.innerHTML = `
          <div class="glass-card p-6 space-y-5">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted mb-1">Cấp 1 / Chọn Hệ Thống Khảo Thí</div>
                <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Phòng Thi Chuyên Sâu (Drill-Down 3 Cấp)</h1>
                <p class="text-xs sm:text-sm text-theme-muted mt-1">Chọn hệ thống thi → Lọc theo Bộ đề / Kỹ năng / Part cụ thể → Vào phòng thi CBT chia đôi màn hình.</p>
              </div>
              <button id="ex-quick-drill-btn" class="px-3.5 py-2 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold hover:bg-rose-100 whitespace-nowrap">
                🎯 Luyện Bẫy T/F/NG &amp; Paraphrase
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
        `;

        container.querySelectorAll('.ex-lvl1-card').forEach((btn) => {
          btn.addEventListener('click', () => {
            window.OmniSFX?.play('click');
            renderExamsLobby(btn.dataset.sys);
          });
        });
        document.getElementById('ex-quick-drill-btn')?.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          window.OmniAnalytics?.openWeakTopicDrill?.('T/F/NG Logic');
        });
        renderLucide();
        return;
      }

      // LEVEL 2: VOLUME & SPECIFIC PART / SKILL DRILL-DOWN
      const sysMeta = SYSTEMS.find((s) => s.id === currentExamType) || SYSTEMS[0];
      const sysExams = allLoadedExams.filter((e) => String(e.exam_type).toUpperCase() === currentExamType);
      const volumes = ['all', ...Array.from(new Set(sysExams.map((e) => e.volume).filter(Boolean)))];
      const parts = ['all', ...Array.from(new Set(sysExams.map((e) => e.part || e.skill).filter(Boolean)))];

      const filtered = sysExams.filter((e) => {
        const volOk = activeVolumeFilter === 'all' || e.volume === activeVolumeFilter;
        const partVal = e.part || e.skill || '';
        const partOk = activePartFilter === 'all' || partVal === activePartFilter;
        return volOk && partOk;
      });

      container.innerHTML = `
        <div class="glass-card p-6 space-y-4">
          <!-- Breadcrumb -->
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex items-center gap-2 text-xs font-mono">
              <button id="ex-back-lvl1" class="px-3 py-1.5 rounded-full surface-subtle font-bold text-theme-primary hover:border-carbon">
                ← Tất cả Hệ thống
              </button>
              <span class="text-theme-muted">/</span>
              <span class="px-2.5 py-1 rounded-full bg-carbon text-white font-semibold">${escapeHtml(sysMeta.title)}</span>
              ${activePartFilter !== 'all' ? `<span class="text-theme-muted">/</span><span class="text-blue-600 font-semibold">${escapeHtml(activePartFilter)}</span>` : ''}
            </div>
            <button id="ex-quick-drill-btn" class="px-3 py-1.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold hover:bg-rose-100 whitespace-nowrap">
              🎯 Luyện Bẫy &amp; Điểm yếu
            </button>
          </div>

          <div>
            <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted">Cấp 2 / Chọn Bộ đề (Volume) &amp; Phần thi (Skill / Part)</div>
            <h2 class="text-xl font-bold text-theme-primary mt-0.5">${escapeHtml(sysMeta.title)} (${filtered.length} đề phù hợp)</h2>
          </div>

          <!-- Volume Filter Row -->
          <div class="space-y-1.5">
            <div class="text-[11px] font-mono uppercase text-theme-muted">Theo Bộ đề / Quyển (Volume):</div>
            <div class="flex flex-wrap gap-1.5">
              ${volumes.map((v) => `
                <button class="ex-vol-pill pill-tab ${activeVolumeFilter === v ? 'active' : ''}" data-vol="${escapeHtml(v)}">${v === 'all' ? 'Tất cả bộ đề' : escapeHtml(v)}</button>
              `).join('')}
            </div>
          </div>

          <!-- Specific Skill / Part Filter Row -->
          <div class="space-y-1.5">
            <div class="text-[11px] font-mono uppercase text-theme-muted">Theo Kỹ năng / Part cụ thể:</div>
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
                3. Thi Full Đề Chuẩn Giờ ⚡
              </button>
            </div>
            <div id="ex-merge-summary" class="font-mono text-[11px] text-theme-muted">
              Tick ô [✓] trên từng Part để tự ghép đề hoặc bấm Thi Full Đề
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          ${filtered.map((ex) => {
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
                    <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badgeCls}">${escapeHtml(ex.part || ex.skill)}</span>
                    <div class="flex items-center gap-2">
                      <span class="font-mono text-[11px] text-theme-muted">${ex.duration_mins || 20}p · ${ex.question_count || 0} câu</span>
                      <label class="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg surface-subtle border border-[var(--border-glass)] cursor-pointer text-[11px] font-semibold text-theme-primary" title="Tick để gộp nhiều Part">
                        <input type="checkbox" class="ex-merge-chk accent-indigo-600" data-id="${ex.id}" ${isChecked ? 'checked' : ''} />
                        <span>Gộp</span>
                      </label>
                    </div>
                  </div>
                  ${ex.volume ? `<div class="font-mono text-[11px] text-blue-600 font-medium">${escapeHtml(ex.volume)}</div>` : ''}
                  <h3 class="text-base font-bold text-theme-primary leading-snug">${escapeHtml(ex.title)}</h3>
                  <p class="text-xs text-theme-muted leading-relaxed">${escapeHtml(ex.subtitle_vi || '')}</p>
                </div>

                <div class="pt-3 border-t border-[var(--border-glass)] flex items-center justify-between gap-2">
                  <div class="text-[11px] font-mono text-theme-muted truncate max-w-[155px]" title="${escapeHtml(ex.source_provenance || '')}">
                    ${ex.best_score != null ? `Kỷ lục: <strong class="text-emerald-600">${ex.best_score}</strong>` : escapeHtml(ex.source_provenance || 'Official Format')}
                  </div>
                  <button class="ex-start-btn btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap" data-id="${ex.id}">
                    Làm lẻ Part →
                  </button>
                </div>
              </div>
            `;
          }).join('') || '<div class="col-span-full glass-card p-8 text-center text-sm text-theme-muted">Không có đề phù hợp bộ lọc này.</div>'}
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
            : 'Tick ô [✓] trên từng Part để tự ghép đề hoặc bấm Thi Full Đề';
        }
      };
      updateMergeBar();

      container.querySelectorAll('.ex-merge-chk').forEach((chk) => {
        chk.addEventListener('change', () => {
          const eid = Number(chk.dataset.id);
          if (chk.checked) selectedMergeIds.add(eid);
          else selectedMergeIds.delete(eid);
          chk.closest('.glass-card')?.classList.toggle('ring-2', chk.checked);
          chk.closest('.glass-card')?.classList.toggle('ring-indigo-500/45', chk.checked);
          updateMergeBar();
        });
      });

      document.getElementById('ex-preset-single')?.addEventListener('click', () => {
        selectedMergeIds.clear();
        container.querySelectorAll('.ex-merge-chk').forEach((c) => {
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
        let fullIds = [];
        if (currentExamType === 'TOEIC') {
          fullIds = sysExams
            .filter((e) => String(e.slug || '').startsWith('ets-2025-part'))
            .map((e) => Number(e.id));
        } else if (currentExamType === 'IELTS') {
          const wantListen = String(activePartFilter || '').toLowerCase().includes('listen');
          const prefix = wantListen ? 'ielts-cam20-l' : 'ielts-cam20-r';
          fullIds = sysExams.filter((e) => String(e.slug || '').startsWith(prefix)).map((e) => Number(e.id));
        } else if (currentExamType === 'APTIS') {
          const gv = sysExams.find((e) => String(e.skill).toLowerCase().includes('grammar'));
          const rd = sysExams.find((e) => String(e.skill).toLowerCase() === 'reading');
          const ls = sysExams.find((e) => String(e.skill).toLowerCase() === 'listening');
          fullIds = [gv, rd, ls].filter(Boolean).map((e) => Number(e.id));
        }
        if (!fullIds.length) {
          fullIds = filtered.slice(0, 4).map((e) => Number(e.id));
        }
        if (!fullIds.length) return toast('Không tìm thấy bộ đề Full chuẩn giờ cho hệ thống này.', 'warning');
        openMergedExamSimulator(fullIds, true);
      });

      document.getElementById('ex-back-lvl1')?.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        currentExamType = '';
        renderExamsLobby();
      });

      container.querySelectorAll('.ex-vol-pill').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          activeVolumeFilter = btn.dataset.vol;
          renderExamsLobby();
        });
      });

      container.querySelectorAll('.ex-part-pill').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX?.play('click');
          activePartFilter = btn.dataset.part;
          renderExamsLobby();
        });
      });

      container.querySelectorAll('.ex-start-btn').forEach((btn) => {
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
      container.innerHTML = `<div class="glass-card p-6 text-rose-500 text-sm">Lỗi tải danh sách đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function openExamSimulator(examId) {
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    lastAiEval = null;
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang khởi tạo phòng thi CBT...</div>`;

    try {
      const res = await window.OmniAPI.get(`/api/exams/${examId}`);
      renderExamSimulatorShell(res.exam || res);
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi mở đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function openMergedExamSimulator(examIds, isFullMock = false) {
    const container = document.getElementById('view-exams');
    if (!container) return;

    cleanupExamTimers();
    lastAiEval = null;
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang ghép các phần thi chuẩn cấu trúc...</div>`;

    try {
      const res = await window.OmniAPI.post('/api/exams/merged', { exam_ids: examIds, is_full_mock: isFullMock });
      renderExamSimulatorShell(res.exam || res);
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi ghép đề thi: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderExamSimulatorShell(exam) {
    const container = document.getElementById('view-exams');
    if (!container || !exam) return;

    activeExam = exam;
    remainingSec = (Number(exam.duration_mins) || 20) * 60;
    elapsedSec = 0;

    const skill = String(exam.skill || 'reading').toLowerCase();
    const content = parseJsonSafe(exam.content || exam.content_json, {});
    const questions = parseJsonSafe(exam.questions || exam.questions_json, []);
    activeExam.questions = questions;

    container.innerHTML = `
      <div id="cbt-shell" class="space-y-4 ${highContrastCbt ? 'bg-white text-slate-900 p-4 rounded-2xl' : ''}">
        <div class="glass-card p-3.5 sm:px-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-3 min-w-0">
            <button id="cbt-back-btn" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold text-theme-secondary hover:text-theme-primary">← Thoát phòng thi</button>
            <div class="min-w-0">
              <div class="text-xs font-mono text-indigo-400 uppercase">${escapeHtml(exam.exam_type)} • ${escapeHtml(exam.skill)}</div>
              <h2 class="text-sm sm:text-base font-extrabold text-theme-primary truncate">${escapeHtml(exam.title)}</h2>
            </div>
          </div>

          <div class="flex items-center gap-2.5 shrink-0">
            <button id="cbt-contrast-btn" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary" title="Chế độ phòng thi IDP/BC tương phản cao">
              Chế độ Phòng thi
            </button>
            <div class="px-3 py-1.5 rounded-xl bg-amber-500/15 border border-amber-500/35 text-amber-400 font-mono text-sm font-extrabold flex items-center gap-1.5">
              <i data-lucide="clock" class="w-4 h-4"></i>
              <span id="cbt-timer">${formatDuration(remainingSec)}</span>
            </div>
            <button id="cbt-submit-btn" class="btn-primary-gradient px-4 py-2 text-xs sm:text-sm">
              Nộp bài thi
            </button>
          </div>
        </div>

        <div class="cbt-split-pane">
          <div class="glass-card p-5 space-y-4 max-h-[72vh] overflow-y-auto" id="cbt-left-pane"></div>
          <div class="glass-card p-5 space-y-4 max-h-[72vh] overflow-y-auto" id="cbt-right-pane"></div>
        </div>

        <div id="cbt-result-area" class="hidden"></div>
      </div>
    `;

    startCountdownTimer();

    document.getElementById('cbt-back-btn')?.addEventListener('click', () => {
      cleanupExamTimers();
      renderExamsLobby(currentExamType);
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

    document.getElementById('cbt-submit-btn')?.addEventListener('click', () => submitCurrentExam(exam));
    renderLucide();
  }

  function renderMixedFullWorkspace(leftPane, rightPane, exam, content, questions) {
    const listenHost = document.createElement('div');
    const readHost = document.createElement('div');
    readHost.className = 'pt-4 border-t border-[var(--border-glass)] space-y-3';
    leftPane.innerHTML = '';
    leftPane.appendChild(listenHost);
    leftPane.appendChild(readHost);

    const dummyRight = document.createElement('div');
    if ((content.transcript || []).length) {
      renderListeningWorkspace(listenHost, dummyRight, exam, content, []);
    }
    if ((content.paragraphs || []).length || content.passage) {
      renderReadingWorkspace(readHost, dummyRight, exam, content, []);
    }
    renderObjectiveQuestions(rightPane, questions);
  }

  function startCountdownTimer() {
    timerInterval = setInterval(() => {
      elapsedSec++;
      if (remainingSec > 0) remainingSec--;
      const el = document.getElementById('cbt-timer');
      if (el) el.textContent = formatDuration(remainingSec);
    }, 1000);
  }

  /* ---------------- Reading / Grammar / TOEIC Parts 5-7 Split Screen ---------------- */
  function renderReadingWorkspace(leftPane, rightPane, exam, content, questions) {
    const passageText = content.passage || content.text || content.article || '';
    const paragraphs = content.paragraphs || (passageText ? passageText.split(/\n\n+/) : []);

    leftPane.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-glass)]">
        <span class="text-xs font-bold uppercase tracking-wider text-emerald-400">Tài liệu Đọc & Highlight</span>
        <div class="flex items-center gap-1.5 text-xs">
          <span class="text-theme-muted">Bôi đen rồi chọn màu:</span>
          <button class="hl-btn w-6 h-6 rounded-full bg-yellow-300 border border-yellow-500" data-cls="hl-yellow" title="Tô vàng"></button>
          <button class="hl-btn w-6 h-6 rounded-full bg-emerald-300 border border-emerald-500" data-cls="hl-green" title="Tô xanh"></button>
          <button class="hl-btn w-6 h-6 rounded-full bg-rose-300 border border-rose-500" data-cls="hl-pink" title="Tô hồng"></button>
        </div>
      </div>
      ${content.title ? `<h3 class="text-lg font-extrabold text-theme-primary">${escapeHtml(content.title)}</h3>` : ''}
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

    leftPane.innerHTML = `
      <div class="space-y-4">
        <div class="p-4 rounded-2xl surface-subtle border border-cyan-500/30 space-y-4">
          <div class="flex items-center justify-between">
            <div>
              <div class="text-xs font-bold uppercase text-cyan-400">Trình phát Neural Audio Phòng Thi</div>
              <div class="text-xs text-theme-muted mt-0.5" id="lst-status-text">Sẵn sàng phát đoạn 1/${audioSegments.length || 1}</div>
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
              <span>Neural TTS UK/US</span>
            </div>
          </div>

          <div class="flex items-center justify-center gap-3">
            <button id="lst-prev-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">← Tua lùi</button>
            <button id="lst-play-btn" class="btn-primary-gradient px-6 py-2.5 text-xs sm:text-sm flex items-center gap-2">
              <i data-lucide="play" class="w-4 h-4"></i>
              <span>Phát Audio</span>
            </button>
            <button id="lst-next-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary">Tua tới →</button>
          </div>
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
        document.getElementById('lst-play-btn').innerHTML = '<i data-lucide="play" class="w-4 h-4"></i><span>Tiếp tục</span>';
      } else {
        isPlayingAudio = true;
        document.getElementById('lst-play-btn').innerHTML = '<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>';
        playAt(currentAudioIdx);
      }
      renderLucide();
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
    rightPane.innerHTML = `
      <div class="text-xs font-bold uppercase tracking-wider text-indigo-400 pb-2 border-b border-[var(--border-glass)]">
        Bảng Câu Hỏi (${questions.length} câu)
      </div>
      <div class="space-y-4" id="cbt-questions-list">
        ${questions.map((q, idx) => {
          const qid = q.id || `q${idx + 1}`;
          const opts = q.options || q.choices || [];
          const hideOpt = Boolean(q.hide_text_until_answered);
          return `
            <div class="p-4 rounded-xl surface-subtle space-y-2.5 cbt-q-card" data-qid="${escapeHtml(qid)}">
              <div class="flex items-start justify-between gap-2">
                <div class="text-sm font-bold text-theme-primary">${idx + 1}. ${fastHtml(q.question || q.prompt || '')}</div>
                <div class="flex items-center gap-1.5 shrink-0">
                  ${q.audio_prompt ? `<button type="button" class="cbt-play-q-btn px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-600 font-mono text-[10px] font-bold" data-audio="${escapeHtml(q.audio_prompt)}">🔊 Nghe</button>` : ''}
                  ${q.topic_tag ? `<span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-400 font-mono text-[10px]">${escapeHtml(q.topic_tag)}</span>` : ''}
                </div>
              </div>
              ${opts.length ? `
                <div class="space-y-1.5">
                  ${opts.map((opt, oi) => {
                    const letter = String.fromCharCode(65 + oi);
                    return `
                      <label class="flex items-center gap-2.5 p-2.5 rounded-lg border border-[var(--border-glass)] hover:border-[var(--border-accent)] cursor-pointer text-xs sm:text-sm text-theme-secondary">
                        <input type="radio" name="cbt-q-${escapeHtml(qid)}" value="${escapeHtml(opt)}" class="accent-indigo-500 ${hideOpt ? 'cbt-reveal-radio' : ''}" />
                        <span class="cbt-opt-label" data-full="${escapeHtml(opt)}">${hideOpt ? `(${letter}) [Nghe audio — chọn để hiện lời thoại]` : fastHtml(opt)}</span>
                      </label>
                    `;
                  }).join('')}
                </div>
              ` : `
                <input type="text" name="cbt-q-${escapeHtml(qid)}" placeholder="Nhập đáp án của bạn..." class="studio-input w-full px-3 py-2 text-sm" />
              `}
              <div class="cbt-q-feedback hidden text-xs p-2.5 rounded-lg"></div>
            </div>
          `;
        }).join('')}
      </div>
    `;

    rightPane.querySelectorAll('.cbt-play-q-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniTTS.playNeuralTts(btn.dataset.audio || '', 'US', '+0%', null, 'TOEIC Audio');
      });
    });

    rightPane.querySelectorAll('.cbt-reveal-radio').forEach((radio) => {
      radio.addEventListener('change', () => {
        const card = radio.closest('.cbt-q-card');
        card?.querySelectorAll('.cbt-opt-label').forEach((sp) => {
          sp.innerHTML = wrapClickableWords(sp.dataset.full || '');
        });
      });
    });
  }

  /* ---------------- Writing Workspace (SVG Charts + Red-Pen AI Clinic) ---------------- */
  function renderWritingWorkspace(leftPane, rightPane, exam, content) {
    const prompt = content.prompt || content.question || exam.subtitle_vi || '';
    const taskType = String(content.task_type || (exam.title.toLowerCase().includes('task 1') ? 'task1' : 'task2'));
    const minWords = taskType === 'task1' ? 150 : 250;

    leftPane.innerHTML = `
      <div class="space-y-4">
        <div class="text-xs font-bold uppercase tracking-wider text-indigo-400">Đề bài ${escapeHtml(exam.exam_type)} Writing (${taskType.toUpperCase()})</div>
        <div class="p-4 rounded-xl surface-subtle text-sm sm:text-base font-semibold text-theme-primary leading-relaxed">
          ${wrapClickableWords(prompt)}
        </div>
        ${renderSvgChartFromSpec(content.chart_spec || content.chart)}
        ${content.outline_vi ? `
          <div class="p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 space-y-1.5 text-xs">
            <div class="font-bold text-emerald-400">Dàn ý chiến lược Band 7.5+</div>
            <div class="text-theme-secondary whitespace-pre-line leading-relaxed">${escapeHtml(content.outline_vi)}</div>
          </div>
        ` : ''}
      </div>
    `;

    rightPane.innerHTML = `
      <div class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-bold uppercase tracking-wider text-theme-secondary">Trình soạn thảo Bài luận</span>
          <span class="font-mono text-xs font-bold px-2.5 py-1 rounded-full surface-subtle">
            Số từ: <strong id="wr-word-count" class="text-amber-400">0</strong> / ${minWords}+
          </span>
        </div>

        <textarea id="wr-essay-input" rows="12" placeholder="Viết bài luận tiếng Anh học thuật của bạn tại đây..." class="studio-input w-full p-4 text-sm leading-relaxed resize-y"></textarea>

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

    const textarea = document.getElementById('wr-essay-input');
    textarea?.addEventListener('input', () => {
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
    const series = spec.series || spec.datasets || [{ name: 'Value', data: spec.values || [25, 42, 58, 74] }];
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

    const chartType = String(spec.type || 'bar').toLowerCase();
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

    leftPane.innerHTML = `
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold uppercase tracking-wider text-amber-400">${escapeHtml(exam.exam_type)} Speaking • ${escapeHtml(part)}</span>
          <button id="spk-prep-btn" class="px-3 py-1 rounded-lg surface-subtle text-xs font-mono font-bold text-cyan-400">
            ⏱ Chuẩn bị 60s
          </button>
        </div>
        <div class="p-4 rounded-xl surface-subtle text-sm font-semibold text-theme-primary leading-relaxed whitespace-pre-line">
          ${wrapClickableWords(prompt)}
        </div>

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
      spkPrepInterval = setInterval(() => {
        s--;
        e.target.textContent = s > 0 ? `⏱ Còn ${s}s` : '✓ Hết giờ chuẩn bị!';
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
    (exam.questions || []).forEach((q, idx) => {
      const qid = String(q.id || `q${idx + 1}`);
      const radio = document.querySelector(`input[name="cbt-q-${CSS.escape(qid)}"]:checked`);
      const textIn = document.querySelector(`input[type="text"][name="cbt-q-${CSS.escape(qid)}"]`);
      answers[qid] = radio ? radio.value : (textIn ? textIn.value : '');
    });

    const essayNotes = document.getElementById('wr-essay-input')?.value || document.getElementById('spk-transcript-input')?.value || '';

    try {
      const res = await window.OmniAPI.post(`/api/exams/${exam.id}/submit`, {
        answers,
        duration_sec: Math.max(15, elapsedSec),
        ai_score: lastAiEval ? Number(lastAiEval.band_overall) : null,
        notes: essayNotes,
        merged_exam_ids: exam.merged_exam_ids || [],
      });

      cleanupExamTimers();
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
      if (exam.exam_type === 'APTIS') {
        const s = Number(res.score_converted || 0);
        const cefrBand = s >= 42 ? 'C' : (s >= 34 ? 'B2' : (s >= 24 ? 'B1' : (s >= 14 ? 'A2' : 'A1')));
        extraTag = ` (${cefrBand})`;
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
            <button onclick="window.OmniApp.navigateTo('analytics')" class="btn-primary-gradient px-4 py-2 text-xs">Xem biểu đồ & Điểm yếu →</button>
          </div>
        `;
      }

      toast(`Hoàn thành bài thi! Điểm quy đổi: ${res.score_converted}`, 'success');
    } catch (err) {
      toast(`Lỗi nộp bài thi: ${err.message}`, 'error');
    }
  }

  function cleanupExamTimers() {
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

  window.OmniExams = { renderExamsLobby };
})();
