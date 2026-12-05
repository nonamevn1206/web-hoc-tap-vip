/* ==========================================================================
   OmniEnglish AI V9.0 — Immersion Suite
   1. 80+ Bilingual Storybooks (A1-C2)
   2. 100+ Dual-Voice Podcasts (TOM US & ANNA UK)
   3. 30+ Interactive Reels & Lyrical Music Gap-Fill
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, formatDuration, toast, confetti, renderLucide } = window.OmniUI;

  let activeTab = 'stories'; // 'stories' | 'podcasts' | 'reels'
  let storiesList = [];
  let activeStory = null;
  let storyChapterIdx = 0;
  let storyShowVi = true;
  let storyCefr = window.OmniState?.globalCefr || '';
  let storyCefrOverridden = false;
  let storyCategory = '';
  let storyQuery = '';
  let storyCatsCache = [];

  let podcastsList = [];
  let activePodcast = null;
  let podPlaying = false;
  let podLoopTurn = false;
  let podTurnIdx = 0;
  let podRate = '+0%';
  let podShowVi = true;
  let podCefr = window.OmniState?.globalCefr || '';
  let podCefrOverridden = false;
  let podTopic = '';
  let podQuery = '';
  let podTopicsCache = [];

  let reelsList = [];
  let activeReel = null;
  let reelKindFilter = '';

  let immersionHostId = 'immersion-subview';

  async function renderStoriesOnly() {
    const container = document.getElementById('view-stories');
    if (!container) return;
    stopPodcastPlayback();
    immersionHostId = 'stories-subview';
    container.innerHTML = `
      <div class="luxury-card p-6 space-y-2">
        <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-violet-500/12 text-violet-700 border border-violet-500/25">📖 Thư Viện Truyện Kinh Điển Gutenberg</span>
        <h1 class="text-2xl font-bold text-theme-primary">Truyện Song Ngữ Nguyên Bản (56+ Tác Phẩm)</h1>
        <p class="text-xs sm:text-sm text-theme-muted">Bấm vào bất kỳ từ nào để tra từ điển 261k+, nghe phát âm Anh/Mỹ và lưu vào thẻ nhớ SRS.</p>
      </div>
      <div id="stories-subview"></div>
    `;
    await renderStoriesTab();
    renderLucide();
  }

  async function renderPodcastsOnly() {
    const container = document.getElementById('view-podcasts');
    if (!container) return;
    stopPodcastPlayback();
    immersionHostId = 'podcasts-subview';
    container.innerHTML = `
      <div class="luxury-card p-6 space-y-2">
        <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-500/12 text-sky-700 border border-sky-500/25">🎙️ Podcast Bản Ngữ Thật (BBC 6 Min • VOA • TED • Luke's)</span>
        <h1 class="text-2xl font-bold text-theme-primary">Podcast Luyện Nghe Tiếng Anh Bản Ngữ (70+ Tập)</h1>
        <p class="text-xs sm:text-sm text-theme-muted">Phát audio RSS gốc trực tiếp hoặc nghe từng câu song ngữ với từ vựng IPA đắt giá.</p>
      </div>
      <div id="podcasts-subview"></div>
    `;
    await renderPodcastsTab();
    renderLucide();
  }

  async function renderImmersionView(subTab = null) {
    immersionHostId = 'immersion-subview';
    if (subTab && ['stories', 'podcasts', 'reels'].includes(subTab)) {
      activeTab = subTab;
    }
    const container = document.getElementById('view-immersion');
    if (!container) return;

    stopPodcastPlayback();
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Không gian Tắm Ngôn Ngữ (Truyện • Podcast • Reels & Nhạc)...</div>`;

    container.innerHTML = `
      <div class="glass-card p-6 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-violet-500/15 text-violet-400 border border-violet-500/30 mb-2 whitespace-nowrap">
              <i data-lucide="headphones" class="w-3.5 h-3.5"></i>
              <span>Tắm Ngôn Ngữ Tự Nhiên • Input Đọc & Nghe Thụ Động + Chủ Động</span>
            </span>
            <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Truyện Song Ngữ, Podcast Tom & Anna, Reels & Nhạc</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-1">Bấm vào bất kỳ từ nào trong truyện hay lời bài hát để tra từ điển 261k+ và lưu SRS tức thì.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button class="imm-tab-btn pill-tab ${activeTab === 'stories' ? 'active' : ''}" data-tab="stories">📖 Truyện song ngữ (80+)</button>
            <button class="imm-tab-btn pill-tab ${activeTab === 'podcasts' ? 'active' : ''}" data-tab="podcasts">🎙️ Podcast Tom & Anna (100+)</button>
            <button class="imm-tab-btn pill-tab ${activeTab === 'reels' ? 'active' : ''}" data-tab="reels">🎵 Reels & Nhạc (30+)</button>
          </div>
        </div>
      </div>

      <div id="immersion-subview"></div>
    `;

    container.querySelectorAll('.imm-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        stopPodcastPlayback();
        activeTab = btn.dataset.tab;
        container.querySelectorAll('.imm-tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        renderSubTab();
      });
    });

    await renderSubTab();
    renderLucide();
  }

  async function renderSubTab() {
    if (activeTab === 'stories') return renderStoriesTab();
    if (activeTab === 'podcasts') return renderPodcastsTab();
    return renderReelsTab();
  }

  /* ========================================================================
     1. BILINGUAL STORYBOOKS (80+)
     ======================================================================== */
  async function fetchAndDrawStories() {
    const listBox = document.getElementById('st-list-box');
    if (listBox) {
      listBox.innerHTML = `<div class="p-4 text-center text-xs text-theme-muted">Đang lọc truyện...</div>`;
    }
    try {
      const params = new URLSearchParams({ limit: '100' });
      if (storyCefr) params.set('cefr', storyCefr);
      if (storyCategory) params.set('category', storyCategory);
      if (storyQuery) params.set('q', storyQuery);
      const res = await window.OmniAPI.get(`/api/immersion/stories?${params.toString()}`);
      storiesList = Array.isArray(res) ? res : (res.stories || res.items || []);

      if (!storyCatsCache.length && storiesList.length) {
        storyCatsCache = Array.from(new Set(storiesList.map((s) => s.category).filter(Boolean))).sort();
        const catSel = document.getElementById('st-cat-select');
        if (catSel && storyCatsCache.length) {
          catSel.innerHTML = `<option value="">Tất cả thể loại</option>` + storyCatsCache.map((c) => `<option value="${escapeHtml(c)}" ${storyCategory === c ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('');
        }
      }

      const totalEl = document.querySelector('#st-glass-filter .glass-cefr-total');
      if (totalEl) totalEl.textContent = `${storiesList.length} tác phẩm`;

      if (storiesList.length && (!activeStory || !storiesList.some((s) => Number(s.id) === Number(activeStory.id)))) {
        await loadStoryDetail(storiesList[0].id);
      } else if (!storiesList.length) {
        activeStory = null;
      }

      if (listBox) {
        listBox.innerHTML = storiesList.map((s) => {
          const act = activeStory && Number(activeStory.id) === Number(s.id);
          return `
            <button class="st-item-btn w-full text-left p-3 rounded-xl border transition ${act ? 'border-indigo-500/50 bg-indigo-500/12' : 'border-transparent hover:bg-[var(--bg-hover)]'}" data-id="${s.id}">
              <div class="flex items-center justify-between gap-2">
                <span class="text-base">${escapeHtml(s.cover_emoji || '📖')}</span>
                <div class="flex items-center gap-1.5">
                  <span class="badge-cefr ${cefrClass(s.cefr)}">${escapeHtml(s.cefr || 'B1')}</span>
                  <span class="text-[10px] font-mono text-theme-muted">${s.word_count || 0} từ</span>
                </div>
              </div>
              <div class="text-xs sm:text-sm font-bold text-theme-primary mt-1 leading-snug">${escapeHtml(s.title)}</div>
              <div class="text-[11px] text-theme-muted truncate">${escapeHtml(s.title_vi || '')}</div>
            </button>
          `;
        }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Không có truyện phù hợp.</div>`;

        listBox.querySelectorAll('.st-item-btn').forEach((btn) => {
          btn.addEventListener('click', async () => {
            window.OmniSFX?.play('click');
            await loadStoryDetail(Number(btn.dataset.id));
            listBox.querySelectorAll('.st-item-btn').forEach((b) => {
              const isAct = Number(b.dataset.id) === Number(activeStory?.id);
              b.classList.toggle('border-indigo-500/50', isAct);
              b.classList.toggle('bg-indigo-500/12', isAct);
              b.classList.toggle('border-transparent', !isAct);
            });
            drawStoryReader();
          });
        });
      }
      drawStoryReader();
    } catch (err) {
      if (listBox) {
        listBox.innerHTML = `<div class="p-4 text-rose-400 text-xs">Lỗi tải truyện: ${escapeHtml(err.message)}</div>`;
      }
    }
  }

  async function renderStoriesTab() {
    const host = document.getElementById(immersionHostId) || document.getElementById('immersion-subview');
    if (!host) return;
    if (!storyCefrOverridden) {
      storyCefr = window.OmniState?.globalCefr || '';
    }

    const catOptions = storyCatsCache.length
      ? storyCatsCache
      : ['Classic Fiction', 'Adventure', 'Mystery', 'Science Fiction', 'Drama', 'Fables', 'History'];
    const extraControlsHtml = `
      <select id="st-cat-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo thể loại truyện">
        <option value="" ${!storyCategory ? 'selected' : ''}>Tất cả thể loại</option>
        ${catOptions.map((c) => `<option value="${escapeHtml(c)}" ${storyCategory === c ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('')}
      </select>
    `;

    host.innerHTML = `
      <div class="space-y-4">
        ${window.OmniUI.renderGlassCefrFilterBar({
          id: 'st-glass-filter',
          activeCefr: storyCefr,
          extraControlsHtml,
          searchValue: storyQuery,
          searchPlaceholder: 'Tìm tên truyện, tác giả, chủ đề...',
          totalLabel: 'Đang tải...',
        })}

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-4 glass-card p-4">
            <div id="st-list-box" class="space-y-2 max-h-[640px] overflow-y-auto pr-1"></div>
          </div>
          <div class="lg:col-span-8 glass-card p-5 sm:p-6 space-y-4" id="st-reader-pane"></div>
        </div>
      </div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(host, {
      onCefrChange: (lvl) => {
        storyCefr = lvl;
        storyCefrOverridden = true;
        activeStory = null;
        fetchAndDrawStories();
      },
      onSearchChange: (q) => {
        storyQuery = q;
        fetchAndDrawStories();
      },
    });

    document.getElementById('st-cat-select')?.addEventListener('change', (e) => {
      storyCategory = e.target.value || '';
      activeStory = null;
      fetchAndDrawStories();
    });

    await fetchAndDrawStories();
    renderLucide();
  }

  async function loadStoryDetail(id) {
    try {
      const res = await window.OmniAPI.get(`/api/immersion/stories/${id}`);
      activeStory = res.story || res;
      storyChapterIdx = 0;
    } catch (_) {
      activeStory = storiesList.find((x) => Number(x.id) === Number(id)) || null;
    }
  }

  function cleanGutenbergClient(raw) {
    const src = String(raw || '').trim();
    const cleaned = src
      .replace(/_First Edition_[\s\S]{0,280}?(?=Chapter|THE\s|Once\s|In\s|High\s|It\s|\n\n)/i, ' ')
      .replace(/_(?:Second|Third|Fourth)\s+Impression_[^\n.]*/gi, ' ')
      .replace(/\bPage\s+[A-Za-z0-9\s,'\-]{2,45}\s+\d+\b/gi, ' ')
      .replace(/Project Gutenberg(?:'s)?[^\n]{0,120}/gi, ' ')
      .replace(/\*\*\*\s*(?:START|END)\s+OF[^\n]*/gi, ' ')
      .replace(/[ \t]{2,}/g, ' ')
      .trim();
    return cleaned || src;
  }

  function renderStorySceneSvg(story, ch) {
    const cat = String(story?.category || 'Classic').toLowerCase();
    const palettes = {
      adventure: ['#0EA5E9', '#E0F2FE', '🧭'],
      mystery: ['#6366F1', '#EEF2FF', '🕯️'],
      'science fiction': ['#06B6D4', '#ECFEFF', '🛸'],
      fables: ['#10B981', '#ECFDF5', '🦊'],
    };
    const [fg, bg, icon] = palettes[cat] || ['#8B5CF6', '#F5F3FF', story?.cover_emoji || '📖'];
    const chLabel = `Chapter ${ch?.chapter || storyChapterIdx + 1}: ${String(ch?.title || story?.title || '').slice(0, 34)}`;
    return `
      <svg viewBox="0 0 640 120" xmlns="http://www.w3.org/2000/svg" class="w-full h-24 rounded-2xl border border-[var(--border-glass)]">
        <rect width="640" height="120" fill="${bg}" rx="12"/>
        <circle cx="56" cy="60" r="34" fill="${fg}" opacity="0.16"/>
        <circle cx="584" cy="30" r="48" fill="${fg}" opacity="0.10"/>
        <text x="56" y="70" text-anchor="middle" font-size="30">${icon}</text>
        <text x="110" y="52" font-size="15" font-weight="bold" fill="#0F172A" font-family="sans-serif">${escapeHtml(chLabel)}</text>
        <text x="110" y="76" font-size="11" fill="#475569" font-family="monospace">${escapeHtml(story?.cefr || 'B1')} • ${escapeHtml(story?.category || 'Bilingual Reader')} • Click any word to lookup</text>
      </svg>
    `;
  }

  function drawStoryReader() {
    const pane = document.getElementById('st-reader-pane');
    if (!pane) return;
    if (!activeStory) {
      pane.innerHTML = `<div class="p-8 text-center text-sm text-theme-muted">Chọn một cuốn truyện ở danh sách bên trái để bắt đầu đọc.</div>`;
      return;
    }

    const chapters = parseJsonSafe(activeStory.chapters || activeStory.chapters_json, []);
    const ch = chapters[storyChapterIdx] || chapters[0] || { chapter: 1, title: activeStory.title, en: activeStory.summary_vi || '', vi: '' };
    const cleanEn = cleanGutenbergClient(ch.en || '');
    const sentences = cleanEn.split(/(?<=[.!?])\s+/).filter(Boolean);
    const quizWord = (sentences[0] || 'chapter').split(/\s+/).find((w) => w.replace(/[^A-Za-z]/g, '').length >= 5) || 'story';
    const quizClean = quizWord.replace(/[^A-Za-z]/g, '');

    // Build genuine comprehension quiz (never synthetic unverified_* placeholders)
    let quizPrompt = 'Từ khóa trọng tâm xuất hiện trong câu mở đầu:';
    let quizOptions = [];
    let quizExplanation = `Chính xác! Bạn đã nhận diện đúng từ "${quizClean}". Bấm trực tiếp vào từ để xem IPA & lưu SRS.`;
    if (ch.quiz && Array.isArray(ch.quiz.options) && ch.quiz.options.length >= 2) {
      quizPrompt = ch.quiz.question_vi || quizPrompt;
      const ansIdx = Number(ch.quiz.answer_idx || 0);
      quizOptions = ch.quiz.options.map((opt, idx) => ({ text: String(opt), ok: idx === ansIdx }));
      quizExplanation = ch.quiz.explanation_vi || quizExplanation;
    } else {
      const fallbackWords = ['morning', 'garden', 'journey', 'library', 'lantern', 'stream']
        .filter((w) => w.toLowerCase() !== quizClean.toLowerCase())
        .slice(0, 2);
      quizOptions = [
        { text: quizClean, ok: true },
        { text: fallbackWords[0] || 'notebook', ok: false },
        { text: fallbackWords[1] || 'harbor', ok: false },
      ];
    }
    quizOptions.sort((a, b) => a.text.localeCompare(b.text));

    pane.innerHTML = `
      <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
        <div>
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-xl">${escapeHtml(activeStory.cover_emoji || '📖')}</span>
            <span class="badge-cefr ${cefrClass(activeStory.cefr)}">${escapeHtml(activeStory.cefr || 'B1')}</span>
            <span class="text-xs font-mono text-indigo-400">${escapeHtml(activeStory.category || 'Story')}</span>
          </div>
          <h2 class="font-serif-editorial text-xl sm:text-2xl font-bold text-theme-primary mt-1">${escapeHtml(activeStory.title)}</h2>
          <div class="text-xs text-theme-muted">${escapeHtml(activeStory.title_vi || '')}</div>
        </div>

        <div class="flex flex-wrap items-center gap-1.5">
          <button id="st-toggle-vi" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold ${storyShowVi ? 'text-emerald-400 border-emerald-500/35' : 'text-theme-muted'}">
            ${storyShowVi ? '🇻🇳 Song ngữ: BẬT' : '🇬🇧 Chỉ Tiếng Anh'}
          </button>
          <button id="st-tts-uk" class="btn-primary-gradient px-3 py-1.5 text-xs whitespace-nowrap">🇬🇧 Nghe đọc (Sync)</button>
          <button id="st-tts-us" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold whitespace-nowrap">🇺🇸 US</button>
          <button id="st-tts-stop" class="px-2.5 py-1.5 rounded-xl surface-subtle text-xs font-bold text-rose-400">⏹</button>
        </div>
      </div>

      ${chapters.length > 1 ? `
        <div class="flex flex-wrap items-center gap-1.5">
          ${chapters.map((c, idx) => `
            <button class="st-ch-btn pill-tab text-xs py-1 px-3 ${idx === storyChapterIdx ? 'active' : ''}" data-ci="${idx}">
              Chương ${c.chapter || idx + 1}
            </button>
          `).join('')}
        </div>
      ` : ''}

      <div class="space-y-4">
        ${ch.scene_svg ? `<img src="${escapeHtml(ch.scene_svg)}" alt="${escapeHtml(ch.title || activeStory.title)}" class="w-full h-44 sm:h-52 object-cover rounded-2xl border border-[var(--border-glass)] shadow-sm" />` : renderStorySceneSvg(activeStory, ch)}
        <h3 class="text-sm sm:text-base font-extrabold text-indigo-400">
          Chương ${ch.chapter || storyChapterIdx + 1}: ${escapeHtml(ch.title || '')}
        </h3>
        <div id="st-prose-box" class="p-4 sm:p-5 rounded-2xl surface-subtle font-serif-editorial text-base sm:text-lg leading-relaxed text-theme-primary select-text space-y-2">
          ${sentences.map((s, si) => `<span class="story-sent inline transition-colors duration-200 rounded px-0.5" data-si="${si}">${wrapClickableWords(s)} </span>`).join('')}
        </div>
        ${storyShowVi && ch.vi ? `
          <div class="p-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/5 text-xs sm:text-sm leading-relaxed text-theme-secondary space-y-2">
            <div class="text-[11px] font-bold uppercase tracking-wider text-emerald-400">Bản dịch Tiếng Việt tham khảo</div>
            ${String(ch.vi).split(/\n+/).map((para) => `<p>${escapeHtml(para)}</p>`).join('')}
          </div>
        ` : ''}
        <div class="p-3.5 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2 text-xs">
          <div class="font-bold text-theme-primary">✓ Kiểm tra đọc hiểu nhanh chương ${ch.chapter || storyChapterIdx + 1}</div>
          <div class="text-theme-secondary">${escapeHtml(quizPrompt)}</div>
          <div class="flex flex-wrap gap-1.5">
            ${quizOptions.map((opt) => `
              <button type="button" class="st-qcheck-btn pill-tab text-xs" data-ok="${opt.ok ? '1' : '0'}">${escapeHtml(opt.text)}</button>
            `).join('')}
          </div>
          <div id="st-qcheck-fb" class="hidden font-semibold"></div>
        </div>
      </div>

      <div class="flex items-center justify-between pt-3 border-t border-[var(--border-glass)]">
        <button id="st-prev-ch" class="px-3.5 py-2 rounded-xl surface-subtle text-xs font-bold" ${storyChapterIdx === 0 ? 'disabled' : ''}>← Chương trước</button>
        <button id="st-done-ch" class="btn-primary-gradient px-4 py-2 text-xs">✓ Đánh dấu đã đọc (+15 XP)</button>
        <button id="st-next-ch" class="px-3.5 py-2 rounded-xl surface-subtle text-xs font-bold" ${storyChapterIdx >= chapters.length - 1 ? 'disabled' : ''}>Chương sau →</button>
      </div>
    `;

    const speakStorySynced = (accent) => {
      let sIdx = 0;
      const playNextSent = () => {
        pane.querySelectorAll('.story-sent').forEach((el) => el.classList.remove('is-speaking', 'bg-indigo-500/15'));
        if (sIdx >= Math.min(sentences.length, 12)) return;
        const el = pane.querySelector(`.story-sent[data-si="${sIdx}"]`);
        if (el) el.classList.add('is-speaking', 'bg-indigo-500/15');
        window.OmniTTS.playNeuralTts(sentences[sIdx], accent, '0%', () => {
          sIdx++;
          playNextSent();
        }, activeStory.title);
      };
      playNextSent();
    };

    pane.querySelectorAll('.st-qcheck-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const fb = document.getElementById('st-qcheck-fb');
        if (!fb) return;
        const ok = btn.dataset.ok === '1';
        fb.classList.remove('hidden');
        fb.className = `font-semibold ${ok ? 'text-emerald-600' : 'text-rose-600'}`;
        fb.textContent = ok
          ? `✓ ${quizExplanation}`
          : `✗ Chưa đúng — hãy đọc lại câu mở đầu đoạn tiếng Anh & bản dịch Tiếng Việt ở trên.`;
      });
    });

    pane.querySelectorAll('.st-ch-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniTTS.stop();
        storyChapterIdx = Number(btn.dataset.ci);
        drawStoryReader();
      });
    });

    document.getElementById('st-toggle-vi')?.addEventListener('click', () => {
      storyShowVi = !storyShowVi;
      drawStoryReader();
    });
    document.getElementById('st-tts-uk')?.addEventListener('click', () => speakStorySynced('UK'));
    document.getElementById('st-tts-us')?.addEventListener('click', () => speakStorySynced('US'));
    document.getElementById('st-tts-stop')?.addEventListener('click', () => {
      window.OmniTTS.stop();
      pane.querySelectorAll('.story-sent').forEach((el) => el.classList.remove('is-speaking', 'bg-indigo-500/15'));
    });

    document.getElementById('st-prev-ch')?.addEventListener('click', () => {
      if (storyChapterIdx > 0) { window.OmniTTS.stop(); storyChapterIdx--; drawStoryReader(); }
    });
    document.getElementById('st-next-ch')?.addEventListener('click', () => {
      if (storyChapterIdx < chapters.length - 1) { window.OmniTTS.stop(); storyChapterIdx++; drawStoryReader(); }
    });
    document.getElementById('st-done-ch')?.addEventListener('click', () => {
      window.OmniVault?.saveProgressLocal?.('story', String(activeStory.id), 1, 100);
      window.OmniAPI.post('/api/study/log', { skill: 'story_reading', minutes_spent: 5, xp_earned: 15 }).catch(() => {});
      window.OmniSFX?.play('success');
      toast('Đã ghi nhận hoàn thành đọc truyện! +15 XP', 'success');
    });

    renderLucide();
  }

  /* ========================================================================
     2. PODCAST TOM (US) & ANNA (UK) DUAL-VOICE PLAYER (100+)
     ======================================================================== */
  async function fetchAndDrawPodcasts() {
    const box = document.getElementById('pod-list-box');
    if (box) {
      box.innerHTML = `<div class="p-4 text-center text-xs text-theme-muted">Đang lọc tập podcast...</div>`;
    }
    try {
      const params = new URLSearchParams({ limit: '120' });
      if (podCefr) params.set('cefr', podCefr);
      if (podTopic) params.set('topic', podTopic);
      if (podQuery) params.set('q', podQuery);
      const res = await window.OmniAPI.get(`/api/immersion/podcasts?${params.toString()}`);
      podcastsList = Array.isArray(res) ? res : (res.podcasts || res.items || []);

      if (!podTopicsCache.length && podcastsList.length) {
        podTopicsCache = Array.from(new Set(podcastsList.map((p) => p.topic || p.host_a).filter(Boolean))).sort();
        const topicSel = document.getElementById('pod-topic-select');
        if (topicSel && podTopicsCache.length) {
          topicSel.innerHTML = `<option value="">Tất cả nguồn / chủ đề</option>` + podTopicsCache.map((t) => `<option value="${escapeHtml(t)}" ${podTopic === t ? 'selected' : ''}>${escapeHtml(t)}</option>`).join('');
        }
      }

      const totalEl = document.querySelector('#pod-glass-filter .glass-cefr-total');
      if (totalEl) totalEl.textContent = `${podcastsList.length} tập`;

      if (podcastsList.length && (!activePodcast || !podcastsList.some((p) => Number(p.id) === Number(activePodcast.id)))) {
        await loadPodcastDetail(podcastsList[0].id);
      } else if (!podcastsList.length) {
        activePodcast = null;
      }

      if (box) {
        box.innerHTML = podcastsList.map((p) => {
          const act = activePodcast && Number(activePodcast.id) === Number(p.id);
          return `
            <button class="pod-item-btn w-full text-left p-3 rounded-xl border transition ${act ? 'border-indigo-500/50 bg-indigo-500/12' : 'border-transparent hover:bg-[var(--bg-hover)]'}" data-id="${p.id}">
              <div class="flex items-center justify-between gap-2">
                <span class="badge-cefr ${cefrClass(p.cefr)}">${escapeHtml(p.cefr || 'B1')}</span>
                <span class="text-[10px] font-mono text-theme-muted">${formatDuration(p.duration_sec || 180)}</span>
              </div>
              <div class="text-xs sm:text-sm font-bold text-theme-primary mt-1 leading-snug">${escapeHtml(p.title)}</div>
              <div class="text-[11px] text-theme-muted truncate">${escapeHtml(p.topic_vi || p.host_a || '')}</div>
            </button>
          `;
        }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Không có tập podcast phù hợp.</div>`;

        box.querySelectorAll('.pod-item-btn').forEach((btn) => {
          btn.addEventListener('click', async () => {
            stopPodcastPlayback();
            window.OmniSFX?.play('click');
            await loadPodcastDetail(Number(btn.dataset.id));
            box.querySelectorAll('.pod-item-btn').forEach((b) => {
              const isAct = Number(b.dataset.id) === Number(activePodcast?.id);
              b.classList.toggle('border-indigo-500/50', isAct);
              b.classList.toggle('bg-indigo-500/12', isAct);
              b.classList.toggle('border-transparent', !isAct);
            });
            drawPodcastPlayer();
          });
        });
      }
      drawPodcastPlayer();
    } catch (err) {
      if (box) {
        box.innerHTML = `<div class="p-4 text-rose-400 text-xs">Lỗi tải Podcast: ${escapeHtml(err.message)}</div>`;
      }
    }
  }

  async function renderPodcastsTab() {
    const host = document.getElementById(immersionHostId) || document.getElementById('immersion-subview');
    if (!host) return;
    if (!podCefrOverridden) {
      podCefr = window.OmniState?.globalCefr || '';
    }

    const topicOptions = podTopicsCache.length
      ? podTopicsCache
      : ['BBC 6 Minute English', 'VOA Learning English', 'TED Talks Daily', "Luke's ENGLISH Podcast", 'Culips ESL'];
    const extraControlsHtml = `
      <select id="pod-topic-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo chủ đề podcast">
        <option value="" ${!podTopic ? 'selected' : ''}>Tất cả nguồn / chủ đề</option>
        ${topicOptions.map((t) => `<option value="${escapeHtml(t)}" ${podTopic === t ? 'selected' : ''}>${escapeHtml(t)}</option>`).join('')}
      </select>
    `;

    host.innerHTML = `
      <div class="space-y-4">
        ${window.OmniUI.renderGlassCefrFilterBar({
          id: 'pod-glass-filter',
          activeCefr: podCefr,
          extraControlsHtml,
          searchValue: podQuery,
          searchPlaceholder: 'Tìm tập podcast, chủ đề...',
          totalLabel: 'Đang tải...',
        })}

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-4 glass-card p-4">
            <div id="pod-list-box" class="space-y-2 max-h-[640px] overflow-y-auto pr-1"></div>
          </div>
          <div class="lg:col-span-8 glass-card p-5 sm:p-6 space-y-4" id="pod-player-pane"></div>
        </div>
      </div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(host, {
      onCefrChange: (lvl) => {
        podCefr = lvl;
        podCefrOverridden = true;
        activePodcast = null;
        fetchAndDrawPodcasts();
      },
      onSearchChange: (q) => {
        podQuery = q;
        fetchAndDrawPodcasts();
      },
    });

    document.getElementById('pod-topic-select')?.addEventListener('change', (e) => {
      podTopic = e.target.value || '';
      activePodcast = null;
      fetchAndDrawPodcasts();
    });

    await fetchAndDrawPodcasts();
    renderLucide();
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    const next = e?.detail?.cefr || '';
    storyCefr = next;
    storyCefrOverridden = false;
    podCefr = next;
    podCefrOverridden = false;
    if (window.OmniState?.activeView === 'stories') {
      activeStory = null;
      renderStoriesTab();
    } else if (window.OmniState?.activeView === 'podcasts') {
      activePodcast = null;
      renderPodcastsTab();
    }
  });

  async function loadPodcastDetail(id) {
    try {
      const res = await window.OmniAPI.get(`/api/immersion/podcasts/${id}`);
      activePodcast = res.podcast || res;
      podTurnIdx = 0;
    } catch (_) {
      activePodcast = podcastsList.find((x) => Number(x.id) === Number(id)) || null;
    }
  }

  function stopPodcastPlayback() {
    podPlaying = false;
    window.OmniTTS?.stop();
  }

  function playPodcastTurn(turns, idx) {
    if (!podPlaying || idx >= turns.length) {
      podPlaying = false;
      updatePodcastActiveTurnUi();
      return;
    }
    podTurnIdx = idx;
    updatePodcastActiveTurnUi();

    const turn = turns[idx];
    const speaker = String(turn.speaker || 'Tom');
    const accent = turn.accent || (speaker.toLowerCase().includes('anna') ? 'UK' : 'US');

    // Preload next turn in Client RAM Audio cache
    if (idx + 1 < turns.length) {
      const nxt = turns[idx + 1];
      const nxtAcc = nxt.accent || (String(nxt.speaker || '').toLowerCase().includes('anna') ? 'UK' : 'US');
      window.OmniTTS.preload(`/api/audio/tts?text=${encodeURIComponent(nxt.text)}&accent=${nxtAcc}&rate=${encodeURIComponent(podRate)}`);
    }

    const audio = window.OmniTTS.playNeuralTts(
      turn.text,
      accent,
      podRate,
      () => {
        if (podPlaying) playPodcastTurn(turns, podLoopTurn ? idx : idx + 1);
      },
      `${activePodcast?.title || 'Podcast'} • ${speaker}`
    );
    audio?.addEventListener('playback-failed',()=>{podPlaying=false;updatePodcastActiveTurnUi();},{once:true});
    if(!audio){podPlaying=false;updatePodcastActiveTurnUi();}
  }

  function updatePodcastActiveTurnUi() {
    document.querySelectorAll('.pod-turn-card').forEach((el) => {
      const i = Number(el.dataset.ti);
      const act = i === podTurnIdx && podPlaying;
      el.classList.toggle('ring-2', act);
      el.classList.toggle('ring-indigo-500', act);
      el.classList.toggle('bg-indigo-500/10', act);
      if (act) {
        el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    });
    const playBtn = document.getElementById('pod-play-btn');
    if (playBtn) {
      playBtn.innerHTML = podPlaying
        ? '<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>'
        : '<i data-lucide="play" class="w-4 h-4"></i><span>Phát Hội thoại 2 Giọng</span>';
      renderLucide();
    }
  }

  function drawPodcastPlayer() {
    const pane = document.getElementById('pod-player-pane');
    if (!pane) return;
    if (!activePodcast) {
      pane.innerHTML = `<div class="p-8 text-center text-sm text-theme-muted">Chọn 1 tập podcast Tom & Anna để bắt đầu nghe.</div>`;
      return;
    }

    const turns = parseJsonSafe(activePodcast.transcript || activePodcast.transcript_json, []);
    const vocabs = parseJsonSafe(activePodcast.vocab_highlights || activePodcast.vocab_highlights_json, []);
    const rssAudioUrl = turns.find((t) => t && t.audio_url)?.audio_url || '';
    // No default video: only a matching, reviewed episode may supply an embed.
    const ytId = activePodcast.media_verified === true && /^[A-Za-z0-9_-]{11}$/.test(activePodcast.youtube_id || '') ? activePodcast.youtube_id : '';
    const estDur = Number(activePodcast.duration_sec || 0);

    pane.innerHTML = `
      <div class="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
        <div>
          <div class="flex items-center gap-2 flex-wrap">
            <span class="badge-cefr ${cefrClass(activePodcast.cefr)}">${escapeHtml(activePodcast.cefr || 'B1')}</span>
            <span class="text-xs font-mono text-sky-600">${escapeHtml(activePodcast.host_a || 'Podcast')} • ${escapeHtml(activePodcast.host_b || 'EN')}</span>
          </div>
          <h2 class="text-lg sm:text-xl font-extrabold text-theme-primary mt-1">${escapeHtml(activePodcast.title)}</h2>
          <div class="text-xs text-theme-muted">${escapeHtml(activePodcast.topic_vi || '')}</div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button id="pod-play-btn" class="btn-primary-gradient px-4 py-2 text-xs flex items-center gap-1.5 whitespace-nowrap">
            <i data-lucide="play" class="w-4 h-4"></i>
            <span>Đọc từng đoạn Neural</span>
          </button>
          <select id="pod-rate-sel" class="studio-input px-2.5 py-1.5 text-xs font-mono">
            <option value="-25%" ${podRate === '-25%' ? 'selected' : ''}>0.75x Chậm</option>
            <option value="+0%" ${podRate === '+0%' ? 'selected' : ''}>1.0x Chuẩn</option>
            <option value="+25%" ${podRate === '+25%' ? 'selected' : ''}>1.25x Nhanh</option>
          </select>
          <button id="pod-loop-btn" class="px-3 py-1.5 rounded-xl text-xs font-bold ${podLoopTurn ? 'bg-indigo-600 text-white' : 'surface-subtle'}">🔁 Lặp câu</button>
          <button id="pod-vi-toggle" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold">${podShowVi ? '🇻🇳 Dịch: BẬT' : 'Ẩn dịch'}</button>
        </div>
      </div>

      ${ytId ? `<div class="rounded-2xl overflow-hidden border border-[var(--border-glass)] bg-black aspect-video shadow-lg">
        <iframe id="pod-yt-iframe" class="w-full h-full" src="https://www.youtube.com/embed/${encodeURIComponent(ytId)}?rel=0" title="${escapeHtml(activePodcast.title)}" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
      </div>` : `<p class="text-xs text-theme-muted">Chưa có video khớp tập được xác minh.</p>`}

      ${rssAudioUrl ? `
        <div class="p-3.5 rounded-2xl surface-subtle space-y-1.5">
          <div class="text-[11px] font-semibold text-sky-700 flex items-center justify-between">
            <span>Audio liên kết từ nguồn (${escapeHtml(activePodcast.host_a || '')})</span>
            <span class="font-mono text-theme-muted">${formatDuration(estDur)}</span>
          </div>
          <audio id="pod-native-audio" controls preload="metadata" class="w-full h-9" src="${escapeHtml(rssAudioUrl)}"></audio>
        </div>
      ` : `
        <div class="p-3 rounded-2xl surface-subtle flex items-center justify-between gap-3 text-xs">
          <span class="font-semibold text-sky-700">🎙️ Đọc nội dung bằng giọng tổng hợp · Không phải audio gốc</span>
          <span id="pod-tts-progress" class="font-mono text-theme-muted">Đoạn ${podTurnIdx + 1}/${Math.max(1, turns.length)} • ${formatDuration(estDur)}</span>
        </div>
      `}

      ${vocabs.length ? `
        <div class="flex flex-wrap items-center gap-1.5">
          <span class="text-[11px] font-bold text-theme-muted mr-1">Từ đắt giá:</span>
          ${vocabs.map((v) => {
            const w = typeof v === 'string' ? v : (v.word || v.phrase || '');
            return `<span class="editorial-word word-clickable text-xs" data-word="${escapeHtml(w)}">${escapeHtml(w)}</span>`;
          }).join('')}
        </div>
      ` : ''}

      <div class="p-3.5 rounded-2xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-bold text-indigo-600">🎧 Shadowing &amp; Dictation Lab (Câu đang chọn #${podTurnIdx + 1})</span>
          <button type="button" id="pod-dictation-listen" class="pill-tab text-xs">▶ Nghe câu #${podTurnIdx + 1}</button>
        </div>
        <div class="flex flex-col sm:flex-row gap-2">
          <input id="pod-dictation-input" type="text" class="studio-input flex-1 px-3 py-2 text-xs" placeholder="Nghe và gõ lại nguyên văn câu tiếng Anh để kiểm tra chính tả..." />
          <button type="button" id="pod-dictation-check" class="btn-primary-gradient px-4 py-2 text-xs font-bold whitespace-nowrap">Chấm Dictation</button>
        </div>
        <div id="pod-dictation-fb" class="hidden text-xs p-2.5 rounded-xl surface-subtle"></div>
      </div>

      <div class="space-y-2.5 max-h-[520px] overflow-y-auto pr-1">
        ${turns.map((t, idx) => {
          const spk = String(t.speaker || activePodcast.host_a || 'Host');
          const acc = String(t.accent || activePodcast.host_b || 'US');
          return `
            <div class="pod-turn-card p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)] hover:border-[var(--border-accent)] transition cursor-pointer" data-ti="${idx}">
              <div class="flex items-center justify-between gap-2 mb-1">
                <span class="text-xs font-extrabold text-indigo-600">
                  ${acc === 'UK' ? '🇬🇧' : '🇺🇸'} ${escapeHtml(spk)}
                </span>
                <span class="text-[10px] font-mono text-theme-muted">Đoạn #${idx + 1} • Bấm để nghe từ đây</span>
              </div>
              <div class="text-sm font-medium text-theme-primary leading-relaxed">${wrapClickableWords(t.text || '')}</div>
              ${podShowVi && t.vi ? `<div class="text-xs text-theme-muted mt-1 italic">${escapeHtml(t.vi)}</div>` : ''}
            </div>
          `;
        }).join('')}
      </div>
    `;

    document.getElementById('pod-native-audio')?.addEventListener('play',()=>{stopPodcastPlayback();updatePodcastActiveTurnUi();});
    document.getElementById('pod-play-btn')?.addEventListener('click', () => {
      document.getElementById('pod-native-audio')?.pause();
      if (podPlaying) {
        stopPodcastPlayback();
        updatePodcastActiveTurnUi();
      } else {
        podPlaying = true;
        playPodcastTurn(turns, podTurnIdx);
      }
    });

    document.getElementById('pod-rate-sel')?.addEventListener('change', (e) => {
      podRate = e.target.value;
      const aud = document.getElementById('pod-native-audio');
      if (aud) aud.playbackRate = podRate === '-25%' ? 0.75 : podRate === '+25%' ? 1.25 : 1.0;
    });

    document.getElementById('pod-loop-btn')?.addEventListener('click', () => {
      podLoopTurn = !podLoopTurn;
      const b = document.getElementById('pod-loop-btn');
      if (b) {
        b.className = `px-3 py-1.5 rounded-xl text-xs font-bold ${podLoopTurn ? 'bg-indigo-600 text-white' : 'surface-subtle'}`;
      }
    });

    document.getElementById('pod-dictation-listen')?.addEventListener('click', () => {
      const t = turns[podTurnIdx] || turns[0];
      if (!t) return;
      const acc = t.accent || (String(t.speaker || '').toLowerCase().includes('anna') ? 'UK' : 'US');
      window.OmniTTS.playNeuralTts(t.text || '', acc, podRate);
    });

    document.getElementById('pod-dictation-check')?.addEventListener('click', () => {
      const t = turns[podTurnIdx] || turns[0];
      const inp = document.getElementById('pod-dictation-input')?.value || '';
      const fb = document.getElementById('pod-dictation-fb');
      if (!t || !fb) return;
      const targetWords = String(t.text || '').toLowerCase().replace(/[^a-z0-9'\s]/g, '').split(/\s+/).filter(Boolean);
      const userWords = inp.toLowerCase().replace(/[^a-z0-9'\s]/g, '').split(/\s+/).filter(Boolean);
      let hits = 0;
      const diffHtml = targetWords.map((tw, wi) => {
        const match = userWords[wi] === tw || userWords.includes(tw);
        if (match) hits++;
        return `<span class="${match ? 'text-emerald-600 font-bold' : 'text-rose-600 underline'}">${escapeHtml(tw)}</span>`;
      }).join(' ');
      const pct = Math.round((hits / Math.max(1, targetWords.length)) * 100);
      fb.classList.remove('hidden');
      fb.innerHTML = `<div class="font-bold mb-1">Chính xác ${pct}% (${hits}/${targetWords.length} từ):</div><div class="leading-relaxed">${diffHtml}</div>`;
    });

    document.getElementById('pod-vi-toggle')?.addEventListener('click', () => {
      podShowVi = !podShowVi;
      drawPodcastPlayer();
    });

    pane.querySelectorAll('.pod-turn-card').forEach((card) => {
      card.addEventListener('click', (e) => {
        if (e.target.closest('.word-clickable')) return;
        document.getElementById('pod-native-audio')?.pause();
        podPlaying = true;
        playPodcastTurn(turns, Number(card.dataset.ti));
      });
    });

    renderLucide();
  }

  /* ========================================================================
     3. REELS & LYRICAL MUSIC GAP-FILL (30+)
     ======================================================================== */
  async function renderReelsTab() {
    const host = document.getElementById('immersion-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Reels & Nhạc tiếng Anh tương tác...</div>`;

    try {
      const q = reelKindFilter ? `?kind=${encodeURIComponent(reelKindFilter)}` : '';
      const res = await window.OmniAPI.get(`/api/immersion/reels${q}`);
      reelsList = Array.isArray(res) ? res : (res.reels || res.items || []);
      if (!activeReel && reelsList.length) activeReel = reelsList[0];

      host.innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-4 glass-card p-4 space-y-3">
            <div class="flex items-center gap-1.5">
              <button class="rl-kind-btn pill-tab text-xs py-1 px-3 ${reelKindFilter === '' ? 'active' : ''}" data-kind="">Tất cả</button>
              <button class="rl-kind-btn pill-tab text-xs py-1 px-3 ${reelKindFilter === 'reel' ? 'active' : ''}" data-kind="reel">🎬 Reels</button>
              <button class="rl-kind-btn pill-tab text-xs py-1 px-3 ${reelKindFilter === 'song' ? 'active' : ''}" data-kind="song">🎵 Nhạc</button>
            </div>
            <div class="space-y-2 max-h-[580px] overflow-y-auto pr-1">
              ${reelsList.map((r) => {
                const act = activeReel && Number(activeReel.id) === Number(r.id);
                return `
                  <button class="rl-item-btn w-full text-left p-3 rounded-xl border transition ${act ? 'border-indigo-500/50 bg-indigo-500/12' : 'border-transparent hover:bg-[var(--bg-hover)]'}" data-id="${r.id}">
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-[11px] font-mono font-bold uppercase ${r.kind === 'song' ? 'text-rose-400' : 'text-cyan-400'}">${r.kind === 'song' ? '🎵 Song' : '🎬 Reel'}</span>
                      <span class="badge-cefr ${cefrClass(r.cefr)}">${escapeHtml(r.cefr || 'B1')}</span>
                    </div>
                    <div class="text-xs sm:text-sm font-bold text-theme-primary mt-1 leading-snug">${escapeHtml(r.title)}</div>
                  </button>
                `;
              }).join('')}
            </div>
          </div>

          <div class="lg:col-span-8 glass-card p-5 sm:p-6 space-y-4" id="rl-player-pane"></div>
        </div>
      `;

      host.querySelectorAll('.rl-kind-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          reelKindFilter = btn.dataset.kind;
          activeReel = null;
          renderReelsTab();
        });
      });

      host.querySelectorAll('.rl-item-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          activeReel = reelsList.find((x) => Number(x.id) === Number(btn.dataset.id)) || activeReel;
          renderReelsTab();
        });
      });

      drawReelWorkspace();
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Reels & Nhạc: ${escapeHtml(err.message)}</div>`;
    }
  }

  function drawReelWorkspace() {
    const pane = document.getElementById('rl-player-pane');
    if (!pane) return;
    if (!activeReel) {
      pane.innerHTML = `<div class="p-8 text-center text-sm text-theme-muted">Chọn 1 Reel hoặc Bài hát ở cột bên trái.</div>`;
      return;
    }

    const lines = parseJsonSafe(activeReel.lines || activeReel.lines_json, []);
    const ytId = activeReel.youtube_id || '';

    pane.innerHTML = `
      <div class="flex items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-extrabold text-theme-primary">${escapeHtml(activeReel.title)}</h2>
          ${activeReel.trap_note_vi ? `<p class="text-xs text-amber-400 mt-0.5">💡 ${escapeHtml(activeReel.trap_note_vi)}</p>` : ''}
        </div>
        <button id="rl-check-btn" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">Chấm điểm điền từ</button>
      </div>

      ${ytId ? `
        <div class="aspect-video w-full rounded-2xl overflow-hidden bg-slate-900 border border-[var(--border-glass)]">
          <iframe
            src="https://www.youtube.com/embed/${encodeURIComponent(ytId)}?enablejsapi=1&rel=0&playsinline=1"
            title="${escapeHtml(activeReel.title)}"
            class="w-full h-full"
            frameborder="0"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowfullscreen></iframe>
        </div>
      ` : ''}

      <div class="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
        ${lines.map((ln, idx) => {
          const text = String(ln.text || '');
          const blank = String(ln.blank_word || '').trim();
          let renderedLine = wrapClickableWords(text);
          if (blank && text.toLowerCase().includes(blank.toLowerCase())) {
            const re = new RegExp(`\\b${blank.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
            renderedLine = escapeHtml(text).replace(
              re,
              `<input type="text" class="cloze-blank-input rl-blank-input" data-ans="${escapeHtml(blank)}" placeholder="(${blank.length} ký tự)" />`
            );
          }
          return `
            <div class="p-3 rounded-xl surface-subtle space-y-1">
              <div class="flex items-center justify-between gap-2">
                <div class="text-sm font-medium text-theme-primary leading-relaxed">${renderedLine}</div>
                <button class="rl-say-line px-2 py-1 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-[11px] font-bold shrink-0" data-text="${escapeHtml(text)}">🔊</button>
              </div>
              ${ln.vi ? `<div class="text-xs text-theme-muted">${escapeHtml(ln.vi)}</div>` : ''}
            </div>
          `;
        }).join('')}
      </div>
    `;

    pane.querySelectorAll('.rl-say-line').forEach((btn) => {
      btn.addEventListener('click', () => window.OmniTTS.playNeuralTts(btn.dataset.text, 'US', '0%'));
    });

    document.getElementById('rl-check-btn')?.addEventListener('click', () => {
      const inputs = Array.from(pane.querySelectorAll('.rl-blank-input'));
      if (!inputs.length) {
        toast('Bài này không có ô điền từ!', 'info');
        return;
      }
      let ok = 0;
      inputs.forEach((inp) => {
        const expected = String(inp.dataset.ans || '').trim().toLowerCase();
        const got = inp.value.trim().toLowerCase();
        inp.classList.remove('correct', 'wrong');
        if (got === expected && expected) {
          ok++;
          inp.classList.add('correct');
        } else {
          inp.classList.add('wrong');
          if (!got) inp.value = inp.dataset.ans;
        }
      });
      const pct = Math.round((ok / inputs.length) * 100);
      window.OmniSFX?.play(pct >= 70 ? 'success' : 'error');
      if (pct === 100) confetti();
      window.OmniAPI.post('/api/study/log', { skill: 'music_reels', minutes_spent: 4, xp_earned: Math.max(10, Math.round(pct / 4)) }).catch(() => {});
      toast(`Bạn điền đúng ${ok}/${inputs.length} từ (${pct}%)!`, pct >= 70 ? 'success' : 'warning');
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

  window.OmniImmersion = { renderImmersionView, renderStoriesOnly, renderPodcastsOnly, stopPodcastPlayback };
})();
