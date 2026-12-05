/* ==========================================================================
   Zopalish — Real-Data Playable English Game Arcade
   5 Modes powered by /api/games/catalog, /api/games/round, /api/games/complete, /api/games/stats
   1. Vocab Blitz  2. IPA & Spelling Forge  3. Sentence Architect
   4. Echo Listening Boss  5. Collocation & Idiom Hunter
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  const MODES_FALLBACK = [
    {
      id: 'vocab_blitz',
      title: 'Vocab Blitz',
      subtitle: 'Ghép Nghĩa Siêu Tốc • Đếm ngược 12s & Combo x5',
      icon: '⚡',
      accent: 'from-amber-500/20 to-rose-500/10 border-amber-500/30',
      xp_rate: '+10–250 XP',
    },
    {
      id: 'ipa_forge',
      title: 'IPA & Spelling Forge',
      subtitle: 'Đoán Từ Chuẩn IPA • Ghép chữ cái & Gợi ý âm vị',
      icon: '🔤',
      accent: 'from-indigo-500/20 to-cyan-500/10 border-indigo-500/30',
      xp_rate: '+12–250 XP',
    },
    {
      id: 'sentence_architect',
      title: 'Sentence Architect',
      subtitle: 'Xếp Câu Hoàn Chỉnh • Ngữ pháp & Phát âm cả câu',
      icon: '🧱',
      accent: 'from-emerald-500/20 to-teal-500/10 border-emerald-500/30',
      xp_rate: '+15–250 XP',
    },
    {
      id: 'echo_listening',
      title: 'Echo Listening Boss',
      subtitle: 'Nghe Âm Bắt Từ • Bẫy chính tả & Chế độ Gõ chữ',
      icon: '🎧',
      accent: 'from-violet-500/20 to-fuchsia-500/10 border-violet-500/30',
      xp_rate: '+12–250 XP',
    },
    {
      id: 'collocation_hunter',
      title: 'Collocation & Idiom Hunter',
      subtitle: 'Săn Cụm Từ Học Thuật • Ngữ cảnh & Ví dụ thực tế',
      icon: '🎯',
      accent: 'from-sky-500/20 to-blue-500/10 border-sky-500/30',
      xp_rate: '+14–250 XP',
    },
    {
      id: 'spelling_forge',
      title: 'Spelling Forge',
      subtitle: 'Ghép Chữ Chính Xác • Nghĩa Việt xác minh & IPA',
      icon: '⚒️',
      accent: 'from-orange-500/20 to-amber-500/10 border-orange-500/30',
      xp_rate: '+12–250 XP',
    },
    {
      id: 'sentence_builder',
      title: 'Sentence Builder',
      subtitle: 'Lắp Ghép Câu Giao Tiếp • Từ vựng & Trật tự câu',
      icon: '🧱',
      accent: 'from-teal-500/20 to-emerald-500/10 border-teal-500/30',
      xp_rate: '+12–250 XP',
    },
    {
      id: 'listening_blitz',
      title: 'Listening Blitz',
      subtitle: 'Phản Xạ Nghe Nhanh • Phân biệt bẫy chính tả',
      icon: '🔊',
      accent: 'from-purple-500/20 to-indigo-500/10 border-purple-500/30',
      xp_rate: '+12–250 XP',
    },
  ];

  const QWERTY_ROWS = [
    ['Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P'],
    ['A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L'],
    ['Z', 'X', 'C', 'V', 'B', 'N', 'M'],
  ];

  let selectedCefr = 'ALL';
  let selectedCount = 10;
  let catalogCache = null;
  let statsCache = {};

  let activeTimers = [];
  let activeKeyHandler = null;
  let session = null;

  function addTimer(id, isInterval = false) {
    activeTimers.push({ id, isInterval });
    return id;
  }

  function clearAllTimers() {
    activeTimers.forEach((t) => {
      if (t.isInterval) clearInterval(t.id);
      else clearTimeout(t.id);
    });
    activeTimers = [];
  }

  function detachKeyHandler() {
    if (activeKeyHandler) {
      document.removeEventListener('keydown', activeKeyHandler);
      activeKeyHandler = null;
    }
  }

  function cleanup() {
    clearAllTimers();
    detachKeyHandler();
    window.OmniTTS?.stop?.();
    session = null;
  }

  function getHost() {
    return document.getElementById('battle-games-mount') || document.getElementById('ws-games');
  }

  function comboMultiplier(combo) {
    if (combo >= 8) return 5;
    if (combo >= 6) return 4;
    if (combo >= 4) return 3;
    if (combo >= 2) return 2;
    return 1;
  }

  function speakWord(word, slow = false) {
    if (!word) return;
    if (slow) {
      window.OmniTTS?.playNeuralTts?.(word, 'US', '-25%');
    } else {
      window.OmniTTS?.playWordAccent?.(word, 'US', false);
    }
  }

  function speakSentence(text, slow = false) {
    if (!text) return;
    window.OmniTTS?.playNeuralTts?.(text, 'US', slow ? '-25%' : '+0%');
  }

  async function renderGamesHub() {
    cleanup();
    const host = getHost();
    if (!host) return;

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-8 space-y-5">
        <div class="omni-skeleton h-24"></div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div class="omni-skeleton h-40"></div>
          <div class="omni-skeleton h-40"></div>
          <div class="omni-skeleton h-40"></div>
        </div>
      </div>
    `;

    const [catRes, statRes] = await Promise.allSettled([
      window.OmniAPI.get('/api/games/catalog'),
      window.OmniAPI.get('/api/games/stats'),
    ]);

    catalogCache = catRes.status === 'fulfilled' ? catRes.value : {};
    statsCache = statRes.status === 'fulfilled' ? (statRes.value?.stats || {}) : {};

    const poolStats = catalogCache?.stats || {};
    const modes = Array.isArray(catalogCache?.modes) && catalogCache.modes.length
      ? catalogCache.modes
      : MODES_FALLBACK;

    const totalPool =
      Number(poolStats.vocab_pool || 0) +
      Number(poolStats.k12_vocab_pool || 0) +
      Number(poolStats.sentences_pool || 0) +
      Number(poolStats.collocations_pool || 0) +
      Number(poolStats.spelling_pool || 0);

    const cefrList = ['ALL', 'PRE-A1', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

    const prof = window.OmniState?.dashboardData?.profile || window.OmniState?.profile || {};
    const curXp = Number(prof.xp || 0);
    const curLvl = Number(prof.level || 1);
    const questGoal = 250;
    const questInLvl = curXp % questGoal;
    const questPct = Math.min(100, Math.round((questInLvl / questGoal) * 100));

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-7 space-y-5">
        <div class="ga-quest-strip px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div class="text-xs font-semibold text-theme-primary">
            🏆 Quest Milestone <span class="font-mono font-bold text-indigo-600">Lv.${curLvl}</span> · ${curXp} XP tổng (${questInLvl}/${questGoal} XP lên cấp kế tiếp)
          </div>
          <div class="w-full sm:w-52 h-2 rounded-full bg-[var(--bg-canvas)] overflow-hidden">
            <div class="h-full rounded-full bg-gradient-to-r from-indigo-600 to-cyan-500 transition-all" style="width:${questPct}%"></div>
          </div>
        </div>
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div class="min-w-0 space-y-1.5">
            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-fuchsia-500/12 border border-fuchsia-500/25 text-fuchsia-600 text-[11px] font-bold">
              <span>🎮 ZOPALISH GAME ARCADE</span>
              <span class="font-mono">• ${totalPool ? totalPool.toLocaleString('vi-VN') : '260,000+'} dữ liệu thật</span>
            </div>
            <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary tracking-tight">Trò Chơi Học Tập Thực Chiến</h1>
            <p class="text-xs sm:text-sm text-theme-secondary">100% câu hỏi sinh từ kho Từ vựng 261K, Bẫy chính tả, Ngữ pháp &amp; Collocations thật trong DB. Chơi xong lưu ngay từ sai vào SRS!</p>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 shrink-0">
            <div class="p-2.5 rounded-2xl surface-subtle hairline-border text-center min-w-0">
              <div class="text-sm font-mono font-extrabold text-indigo-600">${Number(poolStats.vocab_pool || 0).toLocaleString('vi-VN')}</div>
              <div class="text-[10px] text-theme-muted truncate">Từ vựng IPA</div>
            </div>
            <div class="p-2.5 rounded-2xl surface-subtle hairline-border text-center min-w-0">
              <div class="text-sm font-mono font-extrabold text-emerald-600">${Number(poolStats.sentences_pool || 0).toLocaleString('vi-VN')}</div>
              <div class="text-[10px] text-theme-muted truncate">Câu mẫu</div>
            </div>
            <div class="p-2.5 rounded-2xl surface-subtle hairline-border text-center min-w-0">
              <div class="text-sm font-mono font-extrabold text-sky-600">${Number(poolStats.collocations_pool || 0).toLocaleString('vi-VN')}</div>
              <div class="text-[10px] text-theme-muted truncate">Cụm từ &amp; Idiom</div>
            </div>
            <div class="p-2.5 rounded-2xl surface-subtle hairline-border text-center min-w-0">
              <div class="text-sm font-mono font-extrabold text-violet-600">${Number(poolStats.spelling_pool || 0).toLocaleString('vi-VN')}</div>
              <div class="text-[10px] text-theme-muted truncate">Bẫy nghe-viết</div>
            </div>
          </div>
        </div>

        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-[var(--border-glass)]">
          <div class="flex items-center gap-2 flex-wrap min-w-0">
            <span class="text-xs font-bold text-theme-muted">Trình độ CEFR:</span>
            <div class="liquid-pill-group cefr-pill-row text-xs">
              ${cefrList.map((lvl) => `
                <button type="button" data-gcefr="${lvl}" class="ga-cefr-btn liquid-pill-btn px-2.5 py-1 rounded-full font-bold ${selectedCefr === lvl ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">${lvl === 'ALL' ? 'Tất cả' : lvl}</button>
              `).join('')}
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <span class="text-xs font-bold text-theme-muted">Số câu / ván:</span>
            <div class="liquid-pill-group text-xs">
              ${[10, 15].map((cnt) => `
                <button type="button" data-gcnt="${cnt}" class="ga-cnt-btn liquid-pill-btn px-3 py-1 rounded-full font-bold ${selectedCount === cnt ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">${cnt} câu</button>
              `).join('')}
            </div>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        ${modes.map((m) => {
          const fb = MODES_FALLBACK.find((x) => x.id === m.id) || MODES_FALLBACK[0];
          const st = statsCache[m.id] || {};
          const best = Number(st.best_score || 0);
          const plays = Number(st.plays || 0);
          const maxCombo = Number(st.max_combo || 0);
          return `
            <article class="luxury-card glass-card-interactive p-5 flex flex-col justify-between gap-4 border bg-gradient-to-br ${fb.accent} min-w-0">
              <div class="space-y-2.5 min-w-0">
                <div class="flex items-start justify-between gap-2">
                  <div class="w-11 h-11 rounded-2xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] flex items-center justify-center text-2xl shadow-sm shrink-0">${escapeHtml(m.icon || fb.icon)}</div>
                  <div class="flex items-center gap-1.5 flex-wrap justify-end">
                    <span class="px-2.5 py-0.5 rounded-full bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-[11px] font-mono font-bold text-amber-600">🏆 Kỷ lục: ${best}</span>
                  </div>
                </div>
                <div class="min-w-0">
                  <h2 class="text-base sm:text-lg font-extrabold text-theme-primary">${escapeHtml(m.title_vi || m.title || fb.title)}</h2>
                  <p class="text-xs text-theme-secondary mt-0.5 leading-relaxed">${escapeHtml(m.subtitle_vi || m.subtitle || fb.subtitle)}</p>
                </div>
              </div>
              <div class="pt-3 border-t border-[var(--border-glass)] flex items-center justify-between gap-2">
                <div class="text-[11px] font-mono text-theme-muted truncate">
                  ${plays > 0 ? `${plays} ván • Max x${comboMultiplier(maxCombo)}` : escapeHtml(m.xp_rate || fb.xp_rate)}
                </div>
                <button type="button" data-launch="${escapeHtml(m.id)}" class="ga-play-btn px-4 py-2 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90 transition shrink-0">Chơi ngay →</button>
              </div>
            </article>
          `;
        }).join('')}
      </div>
    `;

    window.OmniUI.mountLiquidPills?.(host);

    host.querySelectorAll('.ga-cefr-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        selectedCefr = btn.dataset.gcefr;
        window.OmniSFX?.play?.('click');
        renderGamesHub();
      });
    });

    host.querySelectorAll('.ga-cnt-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        selectedCount = Number(btn.dataset.gcnt) || 10;
        window.OmniSFX?.play?.('click');
        renderGamesHub();
      });
    });

    host.querySelectorAll('.ga-play-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play?.('click');
        startGame(btn.dataset.launch);
      });
    });

    renderLucide();
  }

  async function startGame(mode) {
    cleanup();
    const host = getHost();
    if (!host) return;

    const meta = MODES_FALLBACK.find((m) => m.id === mode) || MODES_FALLBACK[0];
    host.innerHTML = `
      <div class="luxury-card p-8 text-center space-y-3">
        <div class="text-3xl">${meta.icon}</div>
        <div class="text-base font-extrabold text-theme-primary">Đang bốc dữ liệu thật cho ${escapeHtml(meta.title)}...</div>
        <div class="text-xs text-theme-muted font-mono">CEFR: ${selectedCefr} • ${selectedCount} câu</div>
      </div>
    `;

    try {
      const qs = new URLSearchParams({
        mode,
        cefr: selectedCefr,
        count: String(selectedCount),
      });
      const res = await window.OmniAPI.get(`/api/games/round?${qs.toString()}`);
      const items = res.items || [];
      if (!items.length) {
        toast('Chưa có đủ dữ liệu cho bộ lọc này. Vui lòng thử trình độ Tất cả.', 'warning');
        renderGamesHub();
        return;
      }

      session = {
        mode,
        meta,
        cefr: selectedCefr,
        items,
        idx: 0,
        score: 0,
        correct: 0,
        combo: 0,
        maxCombo: 0,
        hearts: 3,
        startedAt: Date.now(),
        mistakes: [],
        echoTypingMode: false,
      };
      renderQuestion();
    } catch (err) {
      toast(`Không tải được ván chơi: ${err.message}`, 'error');
      renderGamesHub();
    }
  }

  function recordMistake(item, yourAnswer) {
    if (!session) return;
    const srsWord =
      item.word ||
      item.answer ||
      item.audio_word ||
      item.phrase_en ||
      (Array.isArray(item.answer_tokens) ? item.answer_tokens[0] : '') ||
      '';
    session.mistakes.push({
      id: item.id || null,
      word: srsWord,
      ipa: item.ipa || item.ipa_us || '',
      meaning_vi: item.meaning_vi || item.answer || '',
      correct: item.answer || item.sentence_en || item.word || '',
      yourAnswer: yourAnswer || '(Hết giờ / Bỏ qua)',
      example: item.example || item.example_en || item.sentence_en || '',
    });
  }

  function renderTopHud() {
    if (!session) return '';
    const pct = Math.round(((session.idx) / session.items.length) * 100);
    const mult = comboMultiplier(session.combo);
    const heartsHtml =
      session.mode === 'vocab_blitz'
        ? `<span class="px-2.5 py-1 rounded-full bg-rose-500/12 border border-rose-500/25 text-xs font-bold whitespace-nowrap">${'❤️'.repeat(Math.max(0, session.hearts))}${'🖤'.repeat(Math.max(0, 3 - session.hearts))}</span>`
        : '';

    return `
      <div class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2 min-w-0">
            <button type="button" id="ga-exit-btn" class="px-3 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon shrink-0">← Thoát</button>
            <span class="text-sm font-extrabold text-theme-primary truncate">${session.meta.icon} ${escapeHtml(session.meta.title)}</span>
            <span class="badge-cefr ${cefrClass(session.cefr === 'ALL' ? 'B1' : session.cefr)} shrink-0">${escapeHtml(session.cefr)}</span>
          </div>
          <div class="flex items-center gap-2 flex-wrap">
            ${heartsHtml}
            <span class="px-2.5 py-1 rounded-full bg-amber-500/15 border border-amber-500/30 text-xs font-mono font-bold text-amber-600 whitespace-nowrap">🔥 Combo x${mult} (${session.combo})</span>
            <span class="px-2.5 py-1 rounded-full bg-indigo-500/15 border border-indigo-500/30 text-xs font-mono font-bold text-indigo-600 whitespace-nowrap">⭐ ${session.score}</span>
            <span class="px-2.5 py-1 rounded-full surface-subtle text-xs font-mono font-bold text-theme-muted whitespace-nowrap">${session.idx + 1}/${session.items.length}</span>
          </div>
        </div>
        <div class="h-1.5 w-full rounded-full bg-[var(--bg-subtle)] overflow-hidden">
          <div class="h-full bg-gradient-to-r from-indigo-500 to-fuchsia-500 transition-all duration-300" style="width:${pct}%"></div>
        </div>
      </div>
    `;
  }

  function advanceNext(delayMs = 950) {
    clearAllTimers();
    detachKeyHandler();
    addTimer(
      setTimeout(() => {
        if (!session) return;
        if (session.mode === 'vocab_blitz' && session.hearts <= 0) {
          finishRound();
          return;
        }
        session.idx += 1;
        if (session.idx >= session.items.length) {
          finishRound();
        } else {
          renderQuestion();
        }
      }, delayMs)
    );
  }

  function renderQuestion() {
    clearAllTimers();
    detachKeyHandler();
    const host = getHost();
    if (!host || !session) return;
    const item = session.items[session.idx];
    if (!item) {
      finishRound();
      return;
    }

    if (session.mode === 'vocab_blitz') renderVocabBlitz(host, item);
    else if (session.mode === 'ipa_forge' || session.mode === 'spelling_forge') renderIpaForge(host, item);
    else if (session.mode === 'sentence_architect' || session.mode === 'sentence_builder') renderSentenceArchitect(host, item);
    else if (session.mode === 'echo_listening' || session.mode === 'listening_blitz') renderEchoListening(host, item);
    else if (session.mode === 'collocation_hunter') renderCollocationHunter(host, item);
    else renderVocabBlitz(host, item);
  }

  function bindExitBtn(host) {
    host.querySelector('#ga-exit-btn')?.addEventListener('click', () => {
      window.OmniSFX?.play?.('click');
      renderGamesHub();
    });
  }

  /* ---------------- MODE 1: VOCAB BLITZ ---------------- */
  function renderVocabBlitz(host, item) {
    const opts = Array.isArray(item.options) ? item.options : [];
    let answered = false;
    let timeLeftMs = 12000;
    const totalMs = 12000;

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-7 space-y-5 max-w-3xl mx-auto">
        ${renderTopHud()}
        <div class="space-y-1">
          <div class="flex justify-between text-[11px] font-mono text-theme-muted">
            <span>⏱️ Thời gian trả lời</span>
            <span id="ga-timer-sec" class="font-bold text-rose-500">12.0s</span>
          </div>
          <div class="h-2.5 w-full rounded-full bg-[var(--bg-subtle)] overflow-hidden">
            <div id="ga-timer-bar" class="h-full bg-gradient-to-r from-emerald-500 via-amber-500 to-rose-500 transition-all duration-100" style="width:100%"></div>
          </div>
        </div>

        <div class="p-5 sm:p-6 rounded-2xl surface-subtle hairline-border text-center space-y-2.5">
          <div class="flex items-center justify-center gap-2 flex-wrap">
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B1')}</span>
            ${item.pos ? `<span class="px-2.5 py-0.5 rounded-full bg-indigo-500/12 text-indigo-600 text-xs font-mono font-bold">${escapeHtml(item.pos)}</span>` : ''}
          </div>
          <div class="text-2xl sm:text-4xl font-extrabold text-theme-primary tracking-tight break-words">${escapeHtml(item.word)}</div>
          <div class="flex items-center justify-center gap-2 flex-wrap">
            <span class="text-sm font-mono text-indigo-600">${escapeHtml(item.ipa || '')}</span>
            <button type="button" id="ga-vb-speak" class="px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold hover:opacity-90">🔊 Nghe</button>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          ${opts.map((opt) => `
            <button type="button" data-val="${escapeHtml(opt)}" class="ga-vb-opt p-3.5 rounded-2xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 text-left text-xs sm:text-sm font-bold text-theme-primary transition break-words min-w-0">
              ${escapeHtml(opt)}
            </button>
          `).join('')}
        </div>
        <div id="ga-vb-fb" class="hidden p-3 rounded-xl text-xs sm:text-sm font-semibold"></div>
      </div>
    `;

    bindExitBtn(host);
    host.querySelector('#ga-vb-speak')?.addEventListener('click', () => speakWord(item.word));

    const finishPick = (chosenVal, btnEl = null) => {
      if (answered) return;
      answered = true;
      clearAllTimers();
      const ok = chosenVal !== null && String(chosenVal).trim() === String(item.answer || '').trim();
      const fb = host.querySelector('#ga-vb-fb');

      host.querySelectorAll('.ga-vb-opt').forEach((b) => {
        b.disabled = true;
        if (b.dataset.val === item.answer) {
          b.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
        } else if (b === btnEl && !ok) {
          b.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
        }
      });

      if (ok) {
        session.combo += 1;
        session.maxCombo = Math.max(session.maxCombo, session.combo);
        session.correct += 1;
        const speedBonus = Math.ceil((timeLeftMs / 1000) * 2);
        const pts = (20 + speedBonus) * comboMultiplier(session.combo);
        session.score += pts;
        window.OmniSFX?.play?.('success');
        if (fb) {
          fb.className = 'p-3 rounded-xl text-xs sm:text-sm font-semibold bg-emerald-500/15 text-emerald-700';
          fb.textContent = `✓ Chuẩn xác! +${pts} điểm${item.example ? ` • "${item.example}"` : ''}`;
        }
      } else {
        session.combo = 0;
        session.hearts -= 1;
        recordMistake(item, chosenVal || 'Hết giờ');
        window.OmniSFX?.play?.('error');
        if (fb) {
          fb.className = 'p-3 rounded-xl text-xs sm:text-sm font-semibold bg-rose-500/15 text-rose-700';
          fb.textContent = `${chosenVal === null ? '⏰ Hết giờ!' : '✗ Chưa đúng!'} Đáp án: ${item.answer}`;
        }
      }
      advanceNext(1050);
    };

    host.querySelectorAll('.ga-vb-opt').forEach((btn) => {
      btn.addEventListener('click', () => finishPick(btn.dataset.val, btn));
    });

    const barEl = host.querySelector('#ga-timer-bar');
    const secEl = host.querySelector('#ga-timer-sec');
    addTimer(
      setInterval(() => {
        if (answered || !session) return;
        timeLeftMs -= 100;
        const pct = Math.max(0, (timeLeftMs / totalMs) * 100);
        if (barEl) barEl.style.width = `${pct}%`;
        if (secEl) secEl.textContent = `${Math.max(0, timeLeftMs / 1000).toFixed(1)}s`;
        if (timeLeftMs <= 0) {
          finishPick(null, null);
        }
      }, 100),
      true
    );
  }

  /* ---------------- MODE 2: IPA & SPELLING FORGE ---------------- */
  function renderIpaForge(host, item) {
    const rawWord = String(item.word || '').trim();
    const targetChars = rawWord.split('');
    const editableIndices = targetChars
      .map((ch, i) => (/^[A-Za-z]$/.test(ch) ? i : -1))
      .filter((i) => i >= 0);

    const userChars = targetChars.map((ch) => (/^[A-Za-z]$/.test(ch) ? '' : ch));
    let hintUsedCount = 0;
    let done = false;

    const getFirstEmptyEditable = () => editableIndices.find((i) => !userChars[i]);
    const getLastFilledEditable = () => {
      for (let k = editableIndices.length - 1; k >= 0; k--) {
        if (userChars[editableIndices[k]]) return editableIndices[k];
      }
      return -1;
    };

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-7 space-y-5 max-w-3xl mx-auto">
        ${renderTopHud()}
        <div class="p-4 sm:p-5 rounded-2xl surface-subtle hairline-border text-center space-y-2.5">
          <div class="flex items-center justify-center gap-2 flex-wrap">
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B1')}</span>
            <span class="text-sm sm:text-base font-mono font-extrabold text-indigo-600">${escapeHtml(item.ipa || '')}</span>
            <button type="button" id="ga-if-speak" class="px-3 py-1 rounded-full bg-indigo-600 text-white text-xs font-bold">🔊 Nghe phát âm</button>
          </div>
          <div class="text-sm sm:text-base font-bold text-theme-primary">${escapeHtml(item.meaning_vi || '')}</div>
          ${item.hint_sentence ? `<div class="text-xs italic text-theme-muted">"${escapeHtml(item.hint_sentence)}"</div>` : ''}
          ${item.trap_note_vi ? `<div class="text-[11px] text-amber-600 font-semibold">💡 ${escapeHtml(item.trap_note_vi)}</div>` : ''}
        </div>

        <div id="ga-if-boxes" class="flex flex-wrap items-center justify-center gap-1.5 sm:gap-2 py-2"></div>

        <div class="flex flex-wrap items-center justify-center gap-2">
          <button type="button" id="ga-if-hint" class="px-3.5 py-2 rounded-xl bg-amber-500/15 border border-amber-500/30 text-amber-700 text-xs font-bold">💡 Gợi ý 1 chữ</button>
          <button type="button" id="ga-if-back" class="px-3.5 py-2 rounded-xl surface-subtle hairline-border text-xs font-bold text-theme-primary">⌫ Xóa</button>
          <button type="button" id="ga-if-clear" class="px-3.5 py-2 rounded-xl surface-subtle hairline-border text-xs font-bold text-theme-muted">Làm lại</button>
          <button type="button" id="ga-if-check" class="px-5 py-2 rounded-xl bg-carbon text-white text-xs font-bold shadow">Kiểm tra</button>
        </div>

        <div id="ga-if-kb" class="space-y-1.5 select-none">
          ${QWERTY_ROWS.map((row) => `
            <div class="flex justify-center gap-1 sm:gap-1.5">
              ${row.map((ch) => `
                <button type="button" data-k="${ch}" class="ga-kb-key min-w-[28px] sm:min-w-[38px] h-9 sm:h-10 px-1.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-indigo-500 font-mono text-xs sm:text-sm font-extrabold text-theme-primary active:scale-95 transition">${ch}</button>
              `).join('')}
            </div>
          `).join('')}
        </div>

        <div id="ga-if-fb" class="hidden p-3 rounded-xl text-xs sm:text-sm font-semibold"></div>
      </div>
    `;

    bindExitBtn(host);
    host.querySelector('#ga-if-speak')?.addEventListener('click', () => speakWord(rawWord));
    setTimeout(() => speakWord(rawWord), 120);

    const boxesEl = host.querySelector('#ga-if-boxes');
    const drawBoxes = () => {
      if (!boxesEl) return;
      const nextIdx = getFirstEmptyEditable();
      boxesEl.innerHTML = targetChars
        .map((ch, idx) => {
          if (!/^[A-Za-z]$/.test(ch)) {
            return `<span class="w-4 text-center font-mono font-bold text-theme-muted">${escapeHtml(ch)}</span>`;
          }
          const val = userChars[idx];
          const isCur = idx === nextIdx && !done;
          return `
            <span class="w-8 h-10 sm:w-10 sm:h-12 rounded-xl border-2 flex items-center justify-center font-mono text-base sm:text-lg font-extrabold uppercase transition ${
              val
                ? 'bg-indigo-500/12 border-indigo-500 text-theme-primary'
                : isCur
                  ? 'bg-[var(--bg-elevated-solid)] border-fuchsia-500 ring-2 ring-fuchsia-500/25 text-theme-muted'
                  : 'bg-[var(--bg-elevated-solid)] border-[var(--border-strong)] text-theme-muted'
            }">${escapeHtml(val || '')}</span>
          `;
        })
        .join('');
    };

    const submitWord = () => {
      if (done) return;
      const attempt = userChars.join('').trim();
      if (attempt.length < rawWord.length || getFirstEmptyEditable() !== undefined) {
        toast('Hãy điền đủ tất cả các chữ cái trước khi kiểm tra!', 'warning');
        return;
      }
      done = true;
      detachKeyHandler();
      const ok = attempt.toLowerCase() === rawWord.toLowerCase();
      const fb = host.querySelector('#ga-if-fb');
      if (ok) {
        session.combo += 1;
        session.maxCombo = Math.max(session.maxCombo, session.combo);
        session.correct += 1;
        const pts = Math.max(10, (30 - hintUsedCount * 6) * comboMultiplier(session.combo));
        session.score += pts;
        window.OmniSFX?.play?.('success');
        if (fb) {
          fb.className = 'p-3 rounded-xl text-xs sm:text-sm font-semibold bg-emerald-500/15 text-emerald-700';
          fb.textContent = `✓ Tuyệt vời! "${rawWord}" (${item.ipa || ''}) • +${pts} điểm`;
        }
      } else {
        session.combo = 0;
        recordMistake(item, attempt);
        window.OmniSFX?.play?.('error');
        if (fb) {
          fb.className = 'p-3 rounded-xl text-xs sm:text-sm font-semibold bg-rose-500/15 text-rose-700';
          fb.textContent = `✗ Đáp án chuẩn: ${rawWord} (Bạn gõ: ${attempt})`;
        }
      }
      speakWord(rawWord);
      advanceNext(1300);
    };

    const typeLetter = (letter) => {
      if (done) return;
      const idx = getFirstEmptyEditable();
      if (idx === undefined) return;
      userChars[idx] = letter.toLowerCase();
      drawBoxes();
    };

    const backspace = () => {
      if (done) return;
      const idx = getLastFilledEditable();
      if (idx >= 0) {
        userChars[idx] = '';
        drawBoxes();
      }
    };

    host.querySelectorAll('.ga-kb-key').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play?.('click');
        typeLetter(btn.dataset.k);
      });
    });
    host.querySelector('#ga-if-back')?.addEventListener('click', backspace);
    host.querySelector('#ga-if-clear')?.addEventListener('click', () => {
      if (done) return;
      editableIndices.forEach((i) => { userChars[i] = ''; });
      drawBoxes();
    });
    host.querySelector('#ga-if-hint')?.addEventListener('click', () => {
      if (done) return;
      const idx = getFirstEmptyEditable();
      if (idx === undefined) return;
      hintUsedCount += 1;
      userChars[idx] = targetChars[idx];
      window.OmniSFX?.play?.('click');
      drawBoxes();
    });
    host.querySelector('#ga-if-check')?.addEventListener('click', submitWord);

    activeKeyHandler = (e) => {
      if (!session || session.mode !== 'ipa_forge' || done) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const tag = (e.target?.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea') return;
      if (/^[a-zA-Z]$/.test(e.key)) {
        e.preventDefault();
        typeLetter(e.key);
      } else if (e.key === 'Backspace') {
        e.preventDefault();
        backspace();
      } else if (e.key === 'Enter') {
        e.preventDefault();
        submitWord();
      }
    };
    document.addEventListener('keydown', activeKeyHandler);
    drawBoxes();
  }

  /* ---------------- MODE 3: SENTENCE ARCHITECT ---------------- */
  function renderSentenceArchitect(host, item) {
    const tokens = Array.isArray(item.tokens) ? item.tokens : [];
    const expectedSentence = String(
      item.sentence_en || (Array.isArray(item.answer_tokens) ? item.answer_tokens.join(' ') : '')
    ).trim();
    const placed = []; // array of { idx, tok }
    let done = false;

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-7 space-y-5 max-w-3xl mx-auto">
        ${renderTopHud()}
        <div class="p-4 rounded-2xl surface-subtle hairline-border space-y-1.5">
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <span class="text-xs font-bold uppercase text-emerald-600">🧱 Dịch &amp; Xếp thành câu tiếng Anh hoàn chỉnh</span>
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B1')}</span>
          </div>
          <div class="text-sm sm:text-base font-bold text-theme-primary">${escapeHtml(item.meaning_vi || 'Sắp xếp các mảnh từ bên dưới đúng thứ tự ngữ pháp:')}</div>
          ${item.topic ? `<div class="text-[11px] font-mono text-theme-muted">Chủ đề: ${escapeHtml(item.topic)}</div>` : ''}
        </div>

        <div class="space-y-2">
          <div class="text-xs font-bold text-theme-muted">Vùng ghép câu (chạm vào từ đã xếp để gỡ ra):</div>
          <div id="ga-sa-zone" class="min-h-[64px] p-3 rounded-2xl bg-[var(--bg-elevated-solid)] border-2 border-dashed border-[var(--border-strong)] flex flex-wrap gap-2 items-center"></div>
        </div>

        <div class="space-y-2">
          <div class="text-xs font-bold text-theme-muted">Kho mảnh từ:</div>
          <div id="ga-sa-bank" class="flex flex-wrap gap-2"></div>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button type="button" id="ga-sa-clear" class="px-4 py-2 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-secondary">Xóa xếp lại</button>
          <button type="button" id="ga-sa-check" class="px-5 py-2 rounded-full bg-carbon text-white text-xs font-bold">Kiểm tra câu</button>
        </div>

        <div id="ga-sa-fb" class="hidden p-4 rounded-2xl text-xs sm:text-sm space-y-1.5"></div>
      </div>
    `;

    bindExitBtn(host);
    const zoneEl = host.querySelector('#ga-sa-zone');
    const bankEl = host.querySelector('#ga-sa-bank');

    const drawTokens = () => {
      const usedSet = new Set(placed.map((p) => p.idx));
      if (zoneEl) {
        zoneEl.innerHTML = placed.length
          ? placed
              .map(
                (p, pi) => `
              <button type="button" data-pi="${pi}" class="ga-sa-placed px-3 py-1.5 rounded-xl bg-indigo-600 text-white text-xs sm:text-sm font-bold shadow-sm hover:opacity-90 transition">${escapeHtml(p.tok)}</button>
            `
              )
              .join('')
          : `<span class="text-xs text-theme-muted italic">Chạm các từ bên dưới để ghép câu...</span>`;
      }
      if (bankEl) {
        bankEl.innerHTML = tokens
          .map((tok, ti) => {
            const used = usedSet.has(ti);
            return `
              <button type="button" data-ti="${ti}" ${used ? 'disabled' : ''} class="ga-sa-tile px-3 py-1.5 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs sm:text-sm font-bold text-theme-primary transition ${used ? 'opacity-30 cursor-not-allowed' : 'hover:border-indigo-500'}">${escapeHtml(tok)}</button>
            `;
          })
          .join('');
      }

      zoneEl?.querySelectorAll('.ga-sa-placed').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (done) return;
          placed.splice(Number(btn.dataset.pi), 1);
          window.OmniSFX?.play?.('click');
          drawTokens();
        });
      });
      bankEl?.querySelectorAll('.ga-sa-tile').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (done) return;
          const ti = Number(btn.dataset.ti);
          placed.push({ idx: ti, tok: tokens[ti] });
          window.OmniSFX?.play?.('click');
          drawTokens();
        });
      });
    };

    const normalizeSentence = (s) =>
      String(s || '')
        .replace(/\s+([,.!?;:])/g, '$1')
        .replace(/\s+/g, ' ')
        .trim()
        .toLowerCase();

    host.querySelector('#ga-sa-clear')?.addEventListener('click', () => {
      if (done) return;
      placed.length = 0;
      drawTokens();
    });

    host.querySelector('#ga-sa-check')?.addEventListener('click', () => {
      if (done) return;
      if (!placed.length) {
        toast('Hãy chọn các từ để ghép câu trước nhé!', 'warning');
        return;
      }
      done = true;
      const attemptRaw = placed.map((p) => p.tok).join(' ');
      const ok = normalizeSentence(attemptRaw) === normalizeSentence(expectedSentence);
      const fb = host.querySelector('#ga-sa-fb');

      if (ok) {
        session.combo += 1;
        session.maxCombo = Math.max(session.maxCombo, session.combo);
        session.correct += 1;
        const pts = 32 * comboMultiplier(session.combo);
        session.score += pts;
        window.OmniSFX?.play?.('success');
      } else {
        session.combo = 0;
        recordMistake(item, attemptRaw);
        window.OmniSFX?.play?.('error');
      }

      if (fb) {
        fb.className = `p-4 rounded-2xl text-xs sm:text-sm space-y-1.5 ${ok ? 'bg-emerald-500/15 text-emerald-700' : 'bg-rose-500/15 text-rose-700'}`;
        fb.innerHTML = `
          <div class="font-extrabold">${ok ? '✓ Chính xác hoàn hảo!' : '✗ Chưa đúng thứ tự!'}</div>
          <div class="font-bold text-theme-primary">Câu chuẩn: ${escapeHtml(expectedSentence)}</div>
          ${item.grammar_note_vi ? `<div class="text-xs opacity-90">📘 <strong>Ngữ pháp:</strong> ${escapeHtml(item.grammar_note_vi)}</div>` : ''}
        `;
      }
      speakSentence(expectedSentence);
      advanceNext(1800);
    });

    drawTokens();
  }

  /* ---------------- MODE 4: ECHO LISTENING BOSS ---------------- */
  function renderEchoListening(host, item) {
    const audioTarget = item.audio_word || item.answer || '';
    const opts = Array.isArray(item.options) ? item.options : [];
    let done = false;

    const drawEcho = () => {
      host.innerHTML = `
        <div class="luxury-card p-5 sm:p-7 space-y-5 max-w-3xl mx-auto">
          ${renderTopHud()}
          <div class="p-5 rounded-2xl surface-subtle hairline-border text-center space-y-3">
            <div class="flex items-center justify-center gap-2 flex-wrap">
              <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B1')}</span>
              <span class="text-xs font-bold uppercase text-violet-600">🎧 Lắng nghe kỹ &amp; bắt đúng chính tả</span>
            </div>
            <div class="flex items-center justify-center gap-2.5 flex-wrap">
              <button type="button" id="ga-el-norm" class="px-4 py-2.5 rounded-full bg-indigo-600 text-white text-xs sm:text-sm font-bold shadow hover:opacity-90">🔊 Nghe chuẩn (1.0x)</button>
              <button type="button" id="ga-el-slow" class="px-4 py-2.5 rounded-full bg-cyan-500/15 border border-cyan-500/35 text-cyan-600 text-xs sm:text-sm font-bold">🐢 Nghe chậm (0.75x)</button>
            </div>
            <div class="flex items-center justify-center gap-2 pt-1">
              <label class="inline-flex items-center gap-2 text-xs font-bold text-theme-secondary cursor-pointer">
                <input type="checkbox" id="ga-el-type-toggle" ${session.echoTypingMode ? 'checked' : ''} class="w-4 h-4 accent-violet-600" />
                <span>⌨️ Chế độ Gõ Chữ (Thử thách cao)</span>
              </label>
            </div>
          </div>

          ${session.echoTypingMode ? `
            <div class="flex flex-col sm:flex-row gap-2">
              <input type="text" id="ga-el-input" autocomplete="off" placeholder="Gõ chính xác từ bạn vừa nghe..." class="studio-input flex-1 px-4 py-3 text-sm font-mono font-bold" />
              <button type="button" id="ga-el-submit" class="px-5 py-3 rounded-xl bg-carbon text-white text-xs sm:text-sm font-bold shrink-0">Kiểm tra</button>
            </div>
          ` : `
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              ${opts.map((opt) => `
                <button type="button" data-val="${escapeHtml(opt)}" class="ga-el-opt p-3.5 rounded-2xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-violet-500 text-center text-sm sm:text-base font-mono font-extrabold text-theme-primary transition">
                  ${escapeHtml(opt)}
                </button>
              `).join('')}
            </div>
          `}

          <div id="ga-el-fb" class="hidden p-3.5 rounded-xl text-xs sm:text-sm space-y-1"></div>
        </div>
      `;

      bindExitBtn(host);
      host.querySelector('#ga-el-norm')?.addEventListener('click', () => speakWord(audioTarget, false));
      host.querySelector('#ga-el-slow')?.addEventListener('click', () => speakWord(audioTarget, true));
      host.querySelector('#ga-el-type-toggle')?.addEventListener('change', (e) => {
        if (done) return;
        session.echoTypingMode = Boolean(e.target.checked);
        drawEcho();
      });

      const verifyAnswer = (val, btnEl = null) => {
        if (done) return;
        const cleanVal = String(val || '').trim();
        if (!cleanVal) {
          toast('Hãy nhập hoặc chọn một đáp án!', 'warning');
          return;
        }
        done = true;
        const ok = cleanVal.toLowerCase() === String(item.answer || '').trim().toLowerCase();
        host.querySelectorAll('.ga-el-opt').forEach((b) => {
          b.disabled = true;
          if (b.dataset.val.toLowerCase() === String(item.answer || '').toLowerCase()) {
            b.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
          } else if (b === btnEl && !ok) {
            b.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
          }
        });

        if (ok) {
          session.combo += 1;
          session.maxCombo = Math.max(session.maxCombo, session.combo);
          session.correct += 1;
          const pts = (session.echoTypingMode ? 35 : 25) * comboMultiplier(session.combo);
          session.score += pts;
          window.OmniSFX?.play?.('success');
        } else {
          session.combo = 0;
          recordMistake(item, cleanVal);
          window.OmniSFX?.play?.('error');
        }

        const fb = host.querySelector('#ga-el-fb');
        if (fb) {
          fb.className = `p-3.5 rounded-xl text-xs sm:text-sm space-y-1 ${ok ? 'bg-emerald-500/15 text-emerald-700' : 'bg-rose-500/15 text-rose-700'}`;
          fb.innerHTML = `
            <div class="font-extrabold">${ok ? '✓ Bắt âm chuẩn!' : `✗ Đáp án đúng: ${escapeHtml(item.answer)}`}</div>
            <div class="text-xs">${escapeHtml(item.ipa || '')} • ${escapeHtml(item.meaning_vi || '')}</div>
            ${item.trap_note_vi ? `<div class="text-xs opacity-90">⚠️ ${escapeHtml(item.trap_note_vi)}</div>` : ''}
          `;
        }
        advanceNext(1350);
      };

      host.querySelectorAll('.ga-el-opt').forEach((btn) => {
        btn.addEventListener('click', () => verifyAnswer(btn.dataset.val, btn));
      });
      const inp = host.querySelector('#ga-el-input');
      host.querySelector('#ga-el-submit')?.addEventListener('click', () => verifyAnswer(inp?.value));
      inp?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          verifyAnswer(inp.value);
        }
      });
      if (session.echoTypingMode) inp?.focus();
    };

    drawEcho();
    setTimeout(() => speakWord(audioTarget, false), 140);
  }

  /* ---------------- MODE 5: COLLOCATION & IDIOM HUNTER ---------------- */
  function renderCollocationHunter(host, item) {
    const opts = Array.isArray(item.options) ? item.options : [];
    const promptHtml = escapeHtml(item.prompt_blank || item.phrase_en || '').replace(
      /_{2,}|\[BLANK\]/gi,
      '<span class="inline-block px-3 py-0.5 mx-1 rounded-lg bg-indigo-500/15 border border-indigo-500/40 font-mono text-indigo-600">______</span>'
    );
    let done = false;

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-7 space-y-5 max-w-3xl mx-auto">
        ${renderTopHud()}
        <div class="p-5 rounded-2xl surface-subtle hairline-border space-y-2.5">
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <span class="px-2.5 py-0.5 rounded-full bg-sky-500/12 border border-sky-500/25 text-sky-600 text-[11px] font-bold">${escapeHtml(item.category || 'Academic Collocation')}</span>
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B2')}</span>
          </div>
          <div class="text-base sm:text-lg font-bold text-theme-primary leading-relaxed">${promptHtml}</div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          ${opts.map((opt) => `
            <button type="button" data-val="${escapeHtml(opt)}" class="ga-ch-opt p-3.5 rounded-2xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-sky-500 text-left text-xs sm:text-sm font-bold text-theme-primary transition break-words">
              ${escapeHtml(opt)}
            </button>
          `).join('')}
        </div>

        <div id="ga-ch-fb" class="hidden p-4 rounded-2xl text-xs sm:text-sm space-y-1.5"></div>
      </div>
    `;

    bindExitBtn(host);

    host.querySelectorAll('.ga-ch-opt').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (done) return;
        done = true;
        const ok = btn.dataset.val.trim().toLowerCase() === String(item.answer || '').trim().toLowerCase();
        host.querySelectorAll('.ga-ch-opt').forEach((b) => {
          b.disabled = true;
          if (b.dataset.val.trim().toLowerCase() === String(item.answer || '').trim().toLowerCase()) {
            b.classList.add('!bg-emerald-500/20', '!border-emerald-500', '!text-emerald-700');
          } else if (b === btn && !ok) {
            b.classList.add('!bg-rose-500/20', '!border-rose-500', '!text-rose-700');
          }
        });

        if (ok) {
          session.combo += 1;
          session.maxCombo = Math.max(session.maxCombo, session.combo);
          session.correct += 1;
          const pts = 28 * comboMultiplier(session.combo);
          session.score += pts;
          window.OmniSFX?.play?.('success');
        } else {
          session.combo = 0;
          recordMistake(item, btn.dataset.val);
          window.OmniSFX?.play?.('error');
        }

        const fb = host.querySelector('#ga-ch-fb');
        if (fb) {
          fb.className = `p-4 rounded-2xl text-xs sm:text-sm space-y-1.5 ${ok ? 'bg-emerald-500/15 text-emerald-700' : 'bg-rose-500/15 text-rose-700'}`;
          fb.innerHTML = `
            <div class="font-extrabold">${ok ? '✓ Cụm từ chuẩn xác!' : `✗ Đáp án đúng: ${escapeHtml(item.answer)}`}</div>
            <div><strong>Cụm hoàn chỉnh:</strong> ${escapeHtml(item.phrase_en || item.answer)} — ${escapeHtml(item.meaning_vi || '')}</div>
            ${item.example_en ? `
              <div class="flex items-center justify-between gap-2 pt-1">
                <span class="italic">"${escapeHtml(item.example_en)}"</span>
                <button type="button" id="ga-ch-ex-speak" class="px-2.5 py-1 rounded-full bg-indigo-600 text-white text-[11px] font-bold shrink-0">🔊 Nghe</button>
              </div>
            ` : ''}
          `;
          fb.querySelector('#ga-ch-ex-speak')?.addEventListener('click', () => speakSentence(item.example_en));
        }
        if (item.example_en) speakSentence(item.example_en);
        advanceNext(1600);
      });
    });
  }

  /* ---------------- END-OF-ROUND SUMMARY ---------------- */
  async function finishRound() {
    clearAllTimers();
    detachKeyHandler();
    const host = getHost();
    if (!host || !session) return;

    const snap = session;
    session = null;
    const total = snap.items.length || 1;
    const acc = Math.round((snap.correct / total) * 100);
    const durationSec = Math.max(1, Math.round((Date.now() - snap.startedAt) / 1000));

    let completeRes = null;
    try {
      completeRes = await window.OmniAPI.post('/api/games/complete', {
        mode: snap.mode,
        cefr: snap.cefr,
        score: snap.score,
        correct: snap.correct,
        total,
        max_combo: snap.maxCombo,
        duration_sec: durationSec,
      });
      if (completeRes?.profile) {
        window.OmniUI?.updateTopbarProfile?.(completeRes.profile);
      }
    } catch (_) {}

    if (acc >= 60) {
      confetti();
      window.OmniSFX?.play?.('success');
    }

    const xpEarned = completeRes?.xp_earned ?? Math.max(10, snap.correct * 10 + snap.maxCombo * 4);
    const isNewRecord = Boolean(completeRes?.is_new_record);

    host.innerHTML = `
      <div class="luxury-card p-6 sm:p-8 max-w-3xl mx-auto space-y-6">
        <div class="text-center space-y-2">
          <div class="text-4xl">${acc >= 80 ? '🏆' : acc >= 50 ? '🎯' : '💪'}</div>
          ${isNewRecord ? `<span class="inline-flex px-3 py-1 rounded-full bg-amber-500/20 border border-amber-500/40 text-amber-600 text-xs font-extrabold">🔥 KỶ LỤC CÁ NHÂN MỚI!</span>` : ''}
          <h2 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Hoàn Thành ${escapeHtml(snap.meta.title)}</h2>
          <p class="text-xs sm:text-sm text-theme-muted">Thời gian: ${durationSec} giây • Trình độ: ${escapeHtml(snap.cefr)}</p>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div class="p-3.5 rounded-2xl surface-subtle hairline-border text-center">
            <div class="text-xl font-mono font-extrabold text-indigo-600">${snap.score}</div>
            <div class="text-[11px] text-theme-muted">Tổng điểm</div>
          </div>
          <div class="p-3.5 rounded-2xl surface-subtle hairline-border text-center">
            <div class="text-xl font-mono font-extrabold text-emerald-600">${acc}%</div>
            <div class="text-[11px] text-theme-muted">Chính xác (${snap.correct}/${total})</div>
          </div>
          <div class="p-3.5 rounded-2xl surface-subtle hairline-border text-center">
            <div class="text-xl font-mono font-extrabold text-amber-600">x${comboMultiplier(snap.maxCombo)}</div>
            <div class="text-[11px] text-theme-muted">Max Combo (${snap.maxCombo})</div>
          </div>
          <div class="p-3.5 rounded-2xl surface-subtle hairline-border text-center">
            <div class="text-xl font-mono font-extrabold text-fuchsia-600">+${xpEarned} XP</div>
            <div class="text-[11px] text-theme-muted">Kinh nghiệm nhận</div>
          </div>
        </div>

        ${snap.mistakes.length ? `
          <div class="space-y-2.5">
            <div class="text-xs font-bold uppercase tracking-wider text-rose-600">Danh sách câu sai (${snap.mistakes.length}) — Lưu vào SRS để không bao giờ quên!</div>
            <div class="space-y-2 max-h-[320px] overflow-y-auto pr-1">
              ${snap.mistakes.map((m, mi) => `
                <div class="p-3.5 rounded-2xl surface-subtle border border-rose-500/20 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                  <div class="min-w-0 space-y-0.5">
                    <div class="flex items-center gap-2 flex-wrap">
                      <span class="text-sm font-extrabold text-theme-primary">${escapeHtml(m.correct || m.word)}</span>
                      ${m.ipa ? `<span class="text-xs font-mono text-indigo-500">${escapeHtml(m.ipa)}</span>` : ''}
                    </div>
                    <div class="text-xs text-emerald-600 font-semibold">${escapeHtml(m.meaning_vi)}</div>
                    <div class="text-[11px] text-rose-500">Bạn chọn/gõ: ${escapeHtml(m.yourAnswer)}</div>
                  </div>
                  <button type="button" data-mi="${mi}" class="ga-save-srs px-3 py-1.5 rounded-xl bg-carbon text-white text-xs font-bold shrink-0 whitespace-nowrap">➕ Lưu vào SRS</button>
                </div>
              `).join('')}
            </div>
          </div>
        ` : `
          <div class="p-4 rounded-2xl bg-emerald-500/12 border border-emerald-500/25 text-center text-xs sm:text-sm font-bold text-emerald-700">
            ✨ Không sai câu nào! Đỉnh cao phản xạ tiếng Anh!
          </div>
        `}

        <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
          <button type="button" id="ga-replay-btn" class="px-5 py-2.5 rounded-full bg-carbon text-white text-xs sm:text-sm font-bold hover:opacity-90 transition">🔄 Chơi lại ngay</button>
          <button type="button" id="ga-hub-btn" class="px-5 py-2.5 rounded-full surface-subtle hairline-border text-xs sm:text-sm font-bold text-theme-primary">🏠 Quay về Arcade</button>
        </div>
      </div>
    `;

    host.querySelectorAll('.ga-save-srs').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const m = snap.mistakes[Number(btn.dataset.mi)];
        if (!m) return;
        btn.disabled = true;
        try {
          await window.OmniAPI.post('/api/srs/add', {
            vocab_id: m.id || null,
            word: m.word || m.correct,
            deck_id: 1,
          });
          btn.textContent = '✓ Đã lưu SRS';
          btn.classList.remove('bg-carbon');
          btn.classList.add('bg-emerald-600');
          window.OmniSFX?.play?.('success');
          toast(`Đã lưu "${m.word || m.correct}" vào thẻ ôn tập SRS!`, 'success');
        } catch (err) {
          btn.disabled = false;
          toast(err.message || 'Không lưu được vào SRS.', 'error');
        }
      });
    });

    host.querySelector('#ga-replay-btn')?.addEventListener('click', () => startGame(snap.mode));
    host.querySelector('#ga-hub-btn')?.addEventListener('click', renderGamesHub);
    renderLucide();
  }

  window.OmniGames = {
    renderGamesHub,
    cleanup,
  };
})();
