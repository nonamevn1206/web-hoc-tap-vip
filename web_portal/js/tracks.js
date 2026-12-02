/* ==========================================================================
   OmniEnglish AI — 120-Lesson 4-Skill Mastery Tracks
   (40 Writing Cloze Memorization, 50 Speaking Frameworks + AI, 30 R&L Drills)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  let activeSkill = 'writing'; // 'writing' | 'speaking' | 'reading_listening'
  let allTracks = [];
  let selectedTrackId = null;
  let clozeLevel = 30; // 0 | 30 | 70 | 100

  // Speaking recorder state
  let trkRec = null;
  let trkIsRec = false;

  async function renderTracksView() {
    const container = document.getElementById('view-tracks');
    if (!container) return;

    stopSpeakingRec();
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Lộ trình 120 Bài Thực Chiến 4 Kỹ Năng...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/tracks');
      allTracks = Array.isArray(res) ? res : (res.tracks || res.items || []);

      const wrCount = allTracks.filter((t) => normSkill(t.skill) === 'writing').length;
      const spCount = allTracks.filter((t) => normSkill(t.skill) === 'speaking').length;
      const rlCount = allTracks.filter((t) => ['reading', 'listening'].includes(normSkill(t.skill))).length;
      const doneCount = allTracks.filter((t) => Number(t.completed) === 1).length;

      container.innerHTML = `
        <div class="glass-card p-6 space-y-4">
          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div>
              <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-violet-500/15 text-violet-400 border border-violet-500/30 mb-2 whitespace-nowrap">
                <i data-lucide="graduation-cap" class="w-3.5 h-3.5"></i>
                <span>Hệ thống Lộ trình 120 Bài Chuyên Sâu</span>
              </span>
              <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Lộ Trình 4 Kỹ Năng (Writing • Speaking • R&L)</h1>
              <p class="text-xs sm:text-sm text-theme-muted mt-1">Học thuộc khung Writing Band 8.0 bằng Cloze 30%/70%, luyện Speaking với câu đệm tự nhiên và bài nghe đọc chuẩn Neural TTS.</p>
            </div>
            <div class="px-4 py-2.5 rounded-xl surface-subtle font-mono text-xs font-bold text-emerald-400 whitespace-nowrap">
              Hoàn thành: ${doneCount}/${allTracks.length || 120} bài
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <button class="trk-tab-btn pill-tab ${activeSkill === 'writing' ? 'active' : ''}" data-skill="writing">✍️ 40 Bài Writing (${wrCount})</button>
            <button class="trk-tab-btn pill-tab ${activeSkill === 'speaking' ? 'active' : ''}" data-skill="speaking">🎙️ 50 Bài Speaking (${spCount})</button>
            <button class="trk-tab-btn pill-tab ${activeSkill === 'reading_listening' ? 'active' : ''}" data-skill="reading_listening">🎧 30 Bài Reading & Listening (${rlCount})</button>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-4 glass-card p-3 space-y-1.5 max-h-[700px] overflow-y-auto" id="tracks-list-pane"></div>
          <div class="lg:col-span-8 space-y-5" id="tracks-detail-pane"></div>
        </div>
      `;

      container.querySelectorAll('.trk-tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX.play('click');
          stopSpeakingRec();
          activeSkill = btn.dataset.skill;
          selectedTrackId = null;
          container.querySelectorAll('.trk-tab-btn').forEach((b) => {
            b.classList.toggle('active', b.dataset.skill === activeSkill);
          });
          renderTrackListAndDetail();
        });
      });

      renderTrackListAndDetail();
      renderLucide();
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Lộ trình 120 bài: ${escapeHtml(err.message)}</div>`;
    }
  }

  function normSkill(sk) {
    return String(sk || '').toLowerCase().trim();
  }

  function getFilteredTracks() {
    return allTracks.filter((t) => {
      const sk = normSkill(t.skill);
      if (activeSkill === 'writing') return sk === 'writing';
      if (activeSkill === 'speaking') return sk === 'speaking';
      return sk === 'reading' || sk === 'listening' || sk === 'reading_listening';
    });
  }

  function renderTrackListAndDetail() {
    const listPane = document.getElementById('tracks-list-pane');
    if (!listPane) return;

    const list = getFilteredTracks();
    if (!selectedTrackId && list.length) selectedTrackId = list[0].id;
    const activeItem = list.find((t) => t.id === selectedTrackId) || list[0];

    listPane.innerHTML = list.map((t) => {
      const isAct = activeItem && t.id === activeItem.id;
      const done = Number(t.completed) === 1;
      const sk = normSkill(t.skill);
      return `
        <button class="trk-item-btn w-full text-left p-3 rounded-xl border transition ${isAct ? 'border-indigo-500/50 bg-indigo-500/15' : 'border-transparent hover:bg-[var(--bg-hover)]'}" data-id="${t.id}">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5">
              <span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-400 font-mono text-[10px] font-bold uppercase">${escapeHtml(sk)} #${t.unit_number || t.id}</span>
              ${t.cefr ? `<span class="badge-cefr ${cefrClass(t.cefr)}">${escapeHtml(t.cefr)}</span>` : ''}
            </div>
            ${done ? `<span class="text-[11px] font-mono font-bold text-emerald-400">✓ ${t.best_score || 100}%</span>` : ''}
          </div>
          <div class="text-xs sm:text-sm font-bold text-theme-primary mt-1.5 leading-snug">${escapeHtml(t.title_vi || t.title)}</div>
          ${t.subtitle_vi || t.focus_vi ? `<div class="text-[11px] text-theme-muted truncate mt-0.5">${escapeHtml(t.subtitle_vi || t.focus_vi)}</div>` : ''}
        </button>
      `;
    }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Chưa có bài học trong nhóm này.</div>`;

    listPane.querySelectorAll('.trk-item-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        stopSpeakingRec();
        selectedTrackId = Number(btn.dataset.id);
        renderTrackListAndDetail();
      });
    });

    const detailPane = document.getElementById('tracks-detail-pane');
    if (detailPane) {
      if (!activeItem) {
        detailPane.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Chọn một bài học bên trái để bắt đầu.</div>`;
      } else if (normSkill(activeItem.skill) === 'writing') {
        renderWritingTrackDetail(detailPane, activeItem);
      } else if (normSkill(activeItem.skill) === 'speaking') {
        renderSpeakingTrackDetail(detailPane, activeItem);
      } else {
        renderReadingListeningDetail(detailPane, activeItem);
      }
    }
    renderLucide();
  }

  /* ---------------- 40 WRITING: Template Cloze Memorization ---------------- */
  function renderWritingTrackDetail(pane, track) {
    const cloze = parseJsonSafe(track.cloze_template_json || track.cloze_template, {});
    const modelText = cloze.model_essay || cloze.full_text || track.model_answer || track.content_en || '';
    const promptEn = cloze.prompt || track.prompt_en || track.subtitle_vi || '';
    const structureVi = cloze.structure_vi || track.strategy_vi || track.guide_vi || '';

    const tokens = modelText ? modelText.split(/\s+/) : [];
    const ratio = clozeLevel === 0 ? 0 : (clozeLevel === 30 ? 0.3 : (clozeLevel === 70 ? 0.7 : 1.0));
    const blankIndices = pickClozeIndices(tokens, ratio, cloze.keywords || []);

    pane.innerHTML = `
      <div class="glass-card p-6 space-y-5">
        <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <span class="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 font-mono text-[11px] font-bold">Writing Unit #${track.unit_number || track.id}</span>
            <h2 class="text-xl font-extrabold text-theme-primary mt-1.5">${escapeHtml(track.title_vi || track.title)}</h2>
            ${promptEn ? `<p class="text-xs sm:text-sm text-theme-secondary mt-1">${wrapClickableWords(promptEn)}</p>` : ''}
          </div>
          <button id="trk-wr-listen" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold text-indigo-400 flex items-center gap-1.5 shrink-0">
            <i data-lucide="volume-2" class="w-4 h-4"></i> Nghe bài mẫu
          </button>
        </div>

        ${structureVi ? `
          <div class="p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-xs sm:text-sm text-theme-secondary leading-relaxed">
            <div class="font-bold text-emerald-400 mb-1">Chiến lược & Khung sườn Band 8.0</div>
            <div class="whitespace-pre-line">${escapeHtml(structureVi)}</div>
          </div>
        ` : ''}

        <!-- 4-Stage Memorization Switcher -->
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap gap-1.5">
            ${[
              { lvl: 0, label: 'Cấp 1: Đọc mẫu (0%)' },
              { lvl: 30, label: 'Cấp 2: Điền 30%' },
              { lvl: 70, label: 'Cấp 3: Điền 70%' },
              { lvl: 100, label: 'Cấp 4: Tự nhớ 100%' },
            ].map((st) => `
              <button class="wr-cloze-lvl pill-tab ${clozeLevel === st.lvl ? 'active' : ''}" data-lvl="${st.lvl}">${st.label}</button>
            `).join('')}
          </div>
          <button id="wr-cloze-check" class="btn-primary-gradient px-4 py-2 text-xs">Chấm Cloze & Hoàn thành</button>
        </div>

        <!-- Interactive Cloze Passage -->
        <div id="wr-cloze-body" class="p-5 rounded-2xl surface-subtle text-sm sm:text-[15px] leading-8 text-theme-primary">
          ${tokens.map((tok, i) => {
            const clean = tok.replace(/[^A-Za-z'-]/g, '');
            const suffix = tok.slice(clean.length);
            if (!blankIndices.has(i) || clean.length < 3) {
              return `<span>${wrapClickableWords(tok)}</span>`;
            }
            return `<span class="inline-flex items-center"><input type="text" class="cloze-blank-input" data-ans="${escapeHtml(clean)}" placeholder="${escapeHtml(clean[0] + '·'.repeat(Math.min(5, clean.length - 1)))}" />${escapeHtml(suffix)}</span>`;
          }).join(' ')}
        </div>

        <div id="wr-cloze-feedback" class="hidden p-4 rounded-xl text-xs sm:text-sm"></div>
      </div>
    `;

    document.getElementById('trk-wr-listen')?.addEventListener('click', () => {
      window.OmniTTS.playNeuralTts(modelText, 'UK', '0%');
    });

    pane.querySelectorAll('.wr-cloze-lvl').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        clozeLevel = Number(btn.dataset.lvl);
        renderWritingTrackDetail(pane, track);
      });
    });

    document.getElementById('wr-cloze-check')?.addEventListener('click', async () => {
      const inputs = pane.querySelectorAll('.cloze-blank-input');
      let score = 100;
      if (inputs.length > 0) {
        let ok = 0;
        inputs.forEach((inp) => {
          const expected = (inp.dataset.ans || '').trim().toLowerCase();
          const got = inp.value.trim().toLowerCase();
          inp.classList.remove('correct', 'wrong');
          if (got === expected) {
            ok++;
            inp.classList.add('correct');
          } else {
            inp.classList.add('wrong');
          }
        });
        score = Math.round((ok / inputs.length) * 100);
      }

      const fb = document.getElementById('wr-cloze-feedback');
      if (fb) {
        fb.classList.remove('hidden');
        fb.className = `p-4 rounded-xl text-xs sm:text-sm ${score >= 70 ? 'bg-emerald-500/15 border border-emerald-500/35 text-emerald-400' : 'bg-amber-500/15 border border-amber-500/35 text-amber-400'}`;
        fb.innerHTML = `<strong>Kết quả Cloze: ${score}%</strong>. ${score >= 70 ? 'Xuất sắc! Bạn đã nắm chắc cấu trúc học thuật này.' : 'Hãy thử bấm lại hoặc chuyển sang Cấp 2 (30%) để ghi nhớ kỹ hơn.'}`;
      }

      window.OmniSFX.play(score >= 70 ? 'success' : 'thud');
      if (score >= 90) confetti();

      try {
        await window.OmniAPI.post(`/api/tracks/${track.id}/complete`, { score });
        track.completed = 1;
        track.best_score = Math.max(Number(track.best_score || 0), score);
        toast(`Đã lưu tiến độ Writing Unit #${track.unit_number || track.id} (${score}%)`, 'success');
      } catch (err) {
        toast(`Lỗi lưu tiến độ: ${err.message}`, 'error');
      }
    });
  }

  function pickClozeIndices(tokens, ratio, keywords) {
    const set = new Set();
    if (ratio <= 0 || !tokens.length) return set;
    const kwSet = new Set((keywords || []).map((k) => String(k).toLowerCase()));
    tokens.forEach((tok, idx) => {
      const clean = tok.replace(/[^A-Za-z'-]/g, '').toLowerCase();
      if (clean.length < 3) return;
      if (ratio >= 0.99) {
        set.add(idx);
      } else if (kwSet.has(clean)) {
        set.add(idx);
      } else if (ratio >= 0.65 && idx % 2 === 1) {
        set.add(idx);
      } else if (ratio >= 0.25 && idx % 4 === 2) {
        set.add(idx);
      }
    });
    if (set.size === 0 && ratio > 0) {
      const step = ratio >= 0.65 ? 2 : 3;
      tokens.forEach((tok, idx) => {
        if (idx % step === 1 && tok.replace(/[^A-Za-z]/g, '').length >= 3) set.add(idx);
      });
    }
    return set;
  }

  /* ---------------- 50 SPEAKING: Frameworks + Fillers + Mic + AI ---------------- */
  function renderSpeakingTrackDetail(pane, track) {
    const frameworks = parseJsonSafe(track.frameworks_json || track.frameworks, []);
    const fillers = parseJsonSafe(track.fillers_json || track.fillers, []);
    const promptText = track.prompt_en || track.title_en || track.subtitle_vi || '';
    const modelText = track.model_answer || track.sample_answer || '';

    pane.innerHTML = `
      <div class="glass-card p-6 space-y-5">
        <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <span class="px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-400 font-mono text-[11px] font-bold">Speaking Unit #${track.unit_number || track.id}</span>
            <h2 class="text-xl font-extrabold text-theme-primary mt-1.5">${escapeHtml(track.title_vi || track.title)}</h2>
            ${promptText ? `<p class="text-sm font-semibold text-indigo-300 mt-1">${wrapClickableWords(promptText)}</p>` : ''}
          </div>
          ${modelText ? `
            <button id="trk-sp-listen" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold text-indigo-400 flex items-center gap-1.5 shrink-0">
              <i data-lucide="volume-2" class="w-4 h-4"></i> Nghe câu mẫu
            </button>
          ` : ''}
        </div>

        <!-- Speaking Frameworks -->
        ${frameworks.length ? `
          <div class="space-y-2">
            <div class="text-xs font-extrabold uppercase tracking-wider text-emerald-400">Khung trả lời 4 bước (Speaking Framework)</div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              ${frameworks.map((fw, idx) => {
                const label = typeof fw === 'string' ? `Bước ${idx + 1}` : (fw.step || fw.label || `Bước ${idx + 1}`);
                const text = typeof fw === 'string' ? fw : (fw.text || fw.tip || fw.guide_vi || fw.template || '');
                return `
                  <div class="p-3 rounded-xl surface-subtle space-y-1 text-xs">
                    <div class="font-bold text-cyan-400">${escapeHtml(label)}</div>
                    <div class="text-theme-secondary leading-relaxed">${wrapClickableWords(text)}</div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        ` : ''}

        <!-- Natural Buy-Time Fillers -->
        ${fillers.length ? `
          <div class="space-y-2">
            <div class="text-xs font-extrabold uppercase tracking-wider text-amber-400">Cụm câu đệm tự nhiên (Buy-Time Fillers — Bấm để nghe)</div>
            <div class="flex flex-wrap gap-2">
              ${fillers.map((fl) => {
                const txt = typeof fl === 'string' ? fl : (fl.phrase || fl.text || '');
                return `<button class="trk-filler-btn px-3 py-1.5 rounded-full surface-subtle hover:border-[var(--border-accent)] text-xs font-semibold text-theme-primary" data-text="${escapeHtml(txt)}">🔊 "${escapeHtml(txt)}"</button>`;
              }).join('')}
            </div>
          </div>
        ` : ''}

        ${modelText ? `
          <div class="p-4 rounded-xl surface-subtle text-xs sm:text-sm space-y-1">
            <div class="text-xs font-bold text-emerald-400">Bài nói mẫu Band 8.0 (Bấm vào từ để tra nghĩa):</div>
            <div class="text-theme-secondary leading-relaxed">${wrapClickableWords(modelText)}</div>
          </div>
        ` : ''}

        <!-- Live Mic + AI Evaluation -->
        <div class="pt-3 border-t border-[var(--border-glass)] space-y-3">
          <div class="flex flex-wrap items-center gap-2">
            <button id="trk-sp-rec-btn" class="btn-primary-gradient px-4 py-2 text-xs flex items-center gap-1.5">
              <i data-lucide="mic" class="w-4 h-4"></i>
              <span>Bắt đầu nói (Micro)</span>
            </button>
            <button id="trk-sp-eval-btn" class="px-4 py-2 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary">
              Chấm điểm AI & Hoàn thành
            </button>
          </div>

          <textarea id="trk-sp-transcript" rows="4" placeholder="Nội dung bạn nói sẽ tự động hiện tại đây (hoặc gõ câu trả lời tiếng Anh của bạn)..." class="studio-input w-full p-3 text-sm"></textarea>
          <div id="trk-sp-report" class="hidden p-4 rounded-xl surface-subtle space-y-2 text-xs"></div>
        </div>
      </div>
    `;

    document.getElementById('trk-sp-listen')?.addEventListener('click', () => {
      window.OmniTTS.playNeuralTts(modelText, 'UK', '0%');
    });
    pane.querySelectorAll('.trk-filler-btn').forEach((btn) => {
      btn.addEventListener('click', () => window.OmniTTS.playNeuralTts(btn.dataset.text, 'US', '0%'));
    });

    const inputEl = document.getElementById('trk-sp-transcript');
    document.getElementById('trk-sp-rec-btn')?.addEventListener('click', () => {
      const btn = document.getElementById('trk-sp-rec-btn');
      if (trkIsRec) {
        stopSpeakingRec();
        if (btn) btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Bắt đầu nói (Micro)</span>';
        renderLucide();
        return;
      }
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        toast('Trình duyệt không hỗ trợ SpeechRecognition — hãy gõ câu trả lời vào ô bên dưới.', 'warning');
        return;
      }
      trkRec = new SR();
      trkRec.lang = 'en-US';
      trkRec.continuous = true;
      trkRec.interimResults = true;
      trkRec.onresult = (ev) => {
        let full = '';
        for (let i = 0; i < ev.results.length; i++) full += ev.results[i][0].transcript + ' ';
        if (inputEl) inputEl.value = full.trim();
      };
      trkRec.start();
      trkIsRec = true;
      if (btn) btn.innerHTML = '<i data-lucide="square" class="w-4 h-4"></i><span>Dừng thu âm</span>';
      renderLucide();
    });

    document.getElementById('trk-sp-eval-btn')?.addEventListener('click', async () => {
      const text = inputEl?.value?.trim() || '';
      if (text.length < 8) {
        toast('Hãy nói hoặc gõ ít nhất 1 câu trả lời trước khi chấm!', 'warning');
        return;
      }
      try {
        const res = await window.OmniAPI.post('/api/ai/evaluate', {
          mode: 'speaking',
          text,
          prompt: promptText,
          model_answer: modelText,
        });
        const pct = Math.min(100, Math.round((Number(res.band_overall || 6.5) / 9) * 100));
        await window.OmniAPI.post(`/api/tracks/${track.id}/complete`, { score: pct }).catch(() => {});
        track.completed = 1;
        track.best_score = Math.max(Number(track.best_score || 0), pct);

        const rep = document.getElementById('trk-sp-report');
        if (rep) {
          rep.classList.remove('hidden');
          rep.innerHTML = `
            <div class="flex items-center justify-between">
              <strong class="text-sm text-emerald-400">Band Ước Lượng: ${res.band_overall}</strong>
              <span class="font-mono text-cyan-400">${res.wpm || 120} WPM • ${res.filler_count || 0} fillers</span>
            </div>
            <p class="text-theme-secondary">${escapeHtml(res.examiner_summary_vi || '')}</p>
            ${res.upgraded_transcript ? `<div class="p-2.5 rounded-lg bg-[var(--bg-elevated-solid)] text-theme-primary"><strong>Bản nâng cấp Band 8.0:</strong> ${wrapClickableWords(res.upgraded_transcript)}</div>` : ''}
          `;
        }
        window.OmniSFX.play('success');
        toast(`Đã chấm Speaking & hoàn thành Unit #${track.unit_number || track.id}!`, 'success');
      } catch (err) {
        toast(`Lỗi chấm Speaking: ${err.message}`, 'error');
      }
    });
  }

  /* ---------------- 30 READING & LISTENING: Guided Drills + Neural Audio ---------------- */
  function renderReadingListeningDetail(pane, track) {
    const ex = parseJsonSafe(track.exercise_json || track.exercise, {});
    const passage = ex.passage || ex.transcript || track.content_en || track.model_answer || '';
    const questions = Array.isArray(ex.questions) ? ex.questions : (Array.isArray(ex) ? ex : []);
    const isListening = normSkill(track.skill) === 'listening';

    pane.innerHTML = `
      <div class="glass-card p-6 space-y-5">
        <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <span class="px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-400 font-mono text-[11px] font-bold uppercase">${escapeHtml(track.skill)} #${track.unit_number || track.id}</span>
            <h2 class="text-xl font-extrabold text-theme-primary mt-1.5">${escapeHtml(track.title_vi || track.title)}</h2>
            ${track.strategy_vi ? `<p class="text-xs sm:text-sm text-theme-secondary mt-1">${escapeHtml(track.strategy_vi)}</p>` : ''}
          </div>
          ${passage ? `
            <div class="flex items-center gap-1.5">
              <button id="trk-rl-play" class="btn-primary-gradient px-3.5 py-2 text-xs flex items-center gap-1.5">
                <i data-lucide="play" class="w-3.5 h-3.5"></i> ${isListening ? 'Nghe Audio Bài Thi' : 'Đọc đoạn văn (TTS)'}
              </button>
              <button id="trk-rl-slow" class="px-3 py-2 rounded-xl surface-subtle text-xs font-bold text-cyan-400">🐢 0.8x</button>
            </div>
          ` : ''}
        </div>

        ${passage ? `
          <div class="p-4 rounded-2xl surface-subtle text-sm leading-7 text-theme-secondary ${isListening ? '' : ''}">
            ${isListening ? `
              <div class="flex items-center justify-between mb-2">
                <span class="text-xs font-bold text-cyan-400">Transcript (Ẩn khi luyện nghe hoặc bấm để kiểm tra)</span>
                <button id="trk-rl-toggle-script" class="text-xs font-bold text-indigo-400 hover:underline">Hiện / Ẩn Transcript</button>
              </div>
              <div id="trk-rl-script-text" class="hidden">${wrapClickableWords(passage)}</div>
            ` : wrapClickableWords(passage)}
          </div>
        ` : ''}

        <div class="space-y-3" id="trk-rl-questions">
          ${questions.map((q, idx) => {
            const opts = q.options || q.choices || [];
            return `
              <div class="p-4 rounded-xl surface-subtle space-y-2 trk-rl-q" data-qi="${idx}">
                <div class="text-sm font-bold text-theme-primary">${idx + 1}. ${wrapClickableWords(q.question || q.prompt || '')}</div>
                ${opts.length ? `
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt) => `
                      <label class="flex items-center gap-2 p-2.5 rounded-lg border border-[var(--border-glass)] hover:border-[var(--border-accent)] cursor-pointer text-xs sm:text-sm text-theme-secondary">
                        <input type="radio" name="trk-q-${idx}" value="${escapeHtml(opt)}" class="accent-indigo-500" />
                        <span>${escapeHtml(opt)}</span>
                      </label>
                    `).join('')}
                  </div>
                ` : `<input type="text" name="trk-q-${idx}" placeholder="Nhập đáp án..." class="studio-input w-full px-3 py-2 text-xs" />`}
                <div class="trk-rl-fb hidden text-xs p-2.5 rounded-lg"></div>
              </div>
            `;
          }).join('') || '<div class="text-xs text-theme-muted">Bấm nút Hoàn thành để ghi nhận tiến độ bài học này.</div>'}
        </div>

        <div class="flex justify-end pt-2">
          <button id="trk-rl-submit" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm">Chấm bài & Lưu hoàn thành</button>
        </div>
      </div>
    `;

    document.getElementById('trk-rl-play')?.addEventListener('click', () => {
      window.OmniTTS.playNeuralTts(passage, isListening ? 'UK' : 'US', '0%');
    });
    document.getElementById('trk-rl-slow')?.addEventListener('click', () => {
      window.OmniTTS.playNeuralTts(passage, isListening ? 'UK' : 'US', '-20%');
    });
    document.getElementById('trk-rl-toggle-script')?.addEventListener('click', () => {
      document.getElementById('trk-rl-script-text')?.classList.toggle('hidden');
    });

    document.getElementById('trk-rl-submit')?.addEventListener('click', async () => {
      let score = 100;
      if (questions.length) {
        let ok = 0;
        questions.forEach((q, idx) => {
          const r = pane.querySelector(`input[name="trk-q-${idx}"]:checked`);
          const t = pane.querySelector(`input[type="text"][name="trk-q-${idx}"]`);
          const val = (r ? r.value : (t ? t.value : '')).trim();
          const ans = typeof q.answer === 'number' ? String((q.options || [])[q.answer] || '') : String(q.answer || '');
          const isOk = val.toLowerCase() === ans.toLowerCase() && ans !== '';
          if (isOk) ok++;
          const fb = pane.querySelector(`.trk-rl-q[data-qi="${idx}"] .trk-rl-fb`);
          if (fb) {
            fb.classList.remove('hidden');
            fb.className = `trk-rl-fb text-xs p-2.5 rounded-lg ${isOk ? 'bg-emerald-500/15 text-emerald-400' : 'bg-rose-500/15 text-rose-400'}`;
            fb.innerHTML = `<strong>${isOk ? '✓ Chính xác!' : `✗ Đáp án: ${escapeHtml(ans)}`}</strong> ${escapeHtml(q.explanation_vi || '')}`;
          }
        });
        score = Math.round((ok / questions.length) * 100);
      }

      window.OmniSFX.play(score >= 67 ? 'success' : 'thud');
      if (score === 100) confetti();
      try {
        await window.OmniAPI.post(`/api/tracks/${track.id}/complete`, { score });
        window.OmniVault?.saveProgressLocal?.('track', String(track.id), 1, score, { skill: track.skill });
        track.completed = 1;
        track.best_score = Math.max(Number(track.best_score || 0), score);
        toast(`Đã hoàn thành bài học (${score}%)!`, 'success');
      } catch (err) {
        toast(`Lỗi lưu điểm: ${err.message}`, 'error');
      }
    });
  }

  function stopSpeakingRec() {
    if (trkRec) {
      try { trkRec.stop(); } catch (_) {}
      trkRec = null;
    }
    trkIsRec = false;
  }

  function parseJsonSafe(raw, fallback) {
    if (raw && typeof raw === 'object') return raw;
    if (typeof raw === 'string') {
      try { return JSON.parse(raw); } catch (_) { return fallback; }
    }
    return fallback;
  }

  window.OmniTracks = { renderTracksView };
})();
