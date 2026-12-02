/* ==========================================================================
   OmniEnglish AI — YouTube Studio (1,500–2,500+ Videos, LCS Dictation & Shadowing)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, formatDuration, toast, confetti, renderLucide } = window.OmniUI;

  const YT_TAGS = [
    { label: 'Tất cả', val: '' },
    { label: '#movie', val: '#movie' },
    { label: '#daily', val: '#daily' },
    { label: '#ielts', val: '#ielts' },
    { label: '#toeic', val: '#toeic' },
    { label: '#aptis', val: '#aptis' },
    { label: '#ted', val: '#ted' },
    { label: '#bbc', val: '#bbc' },
    { label: '#voa', val: '#voa' },
    { label: '#songs', val: '#songs' },
    { label: '#ipa', val: '#ipa' },
    { label: '#science', val: '#science' },
    { label: '#tech', val: '#tech' },
  ];

  let activeTag = '';
  let activeCefr = window.OmniState?.globalCefr || '';
  let cefrOverridden = false;
  let activeAccent = '';
  let searchQuery = '';
  let currentPage = 1;
  let totalVideos = 0;
  let totalPages = 1;

  let currentLesson = null;
  let studioRevision = 0;
  let gridRevision = 0;
  let currentMode = null; // 'dictation' | 'fill' | 'shadowing' | 'transcript'
  let currentSentenceIdx = 0;
  let sentenceScores = {};
  let ytPlayer = null;
  let autoLoop = false;
  let globalShortcutBound = false;
  let segmentTimer = null;
  let playbackRate = 1.0;

  // Audio / Mic state for Shadowing
  let mediaStream = null;
  let mediaRecorder = null;
  let recordedChunks = [];
  let recordedBlobUrl = null;
  let analyser = null;
  let waveAnimId = null;
  let karaokeRafId = null;
  let wordTimingSlots = [];
  let lastShadowSpoken = '';
  let speechRec = null;
  let isRecording = false;
  let revealedMaskWords = 0;

  async function loadYouTubeGrid() {
    const gridStage = document.getElementById('yt-grid-stage');
    if (!gridStage) return;
    const revision = ++gridRevision;
    gridStage.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang lọc video theo trình độ ${escapeHtml(activeCefr || 'Tất cả')}...</div>`;

    try {
      const params = new URLSearchParams({
        cefr: activeCefr,
        accent: activeAccent,
        tag: activeTag,
        q: searchQuery,
        page: String(currentPage),
        limit: '24',
      });
      const res = await window.OmniAPI.get(`/api/youtube/videos?${params.toString()}`);
      if (revision !== gridRevision || !gridStage.isConnected) return;

      const lessons = Array.isArray(res) ? res : (res.items || res.videos || res.lessons || []);
      totalVideos = Number(res.total || lessons.length || 0);
      if (!activeTag && !activeCefr && !activeAccent && !searchQuery && totalVideos > 0) {
        window.OmniState.ytTotalCatalog = totalVideos;
      }
      const badgeTotal = window.OmniState.ytTotalCatalog || totalVideos;
      totalPages = Math.max(1, Number(res.total_pages || Math.ceil(totalVideos / 24) || 1));
      window.OmniState.ytLessons = lessons;

      const badgeEl = document.getElementById('yt-catalog-badge-text');
      if (badgeEl && badgeTotal > 0) {
        badgeEl.textContent = `YouTube AI Studio — ${badgeTotal.toLocaleString('vi-VN')}+ Video • Không quảng cáo với YouTube Premium Cookie`;
      }
      const totalLabelEl = document.querySelector('#yt-glass-filter .glass-cefr-total');
      if (totalLabelEl) {
        totalLabelEl.textContent = `Trang ${currentPage}/${totalPages} • ${totalVideos.toLocaleString('vi-VN')} video`;
      }

      gridStage.innerHTML = `
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          ${lessons.map((lesson) => {
            const vid = lesson.video_id || lesson.id;
            const thumb = lesson.thumbnail_url || `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`;
            return `
              <div class="glass-card glass-card-interactive overflow-hidden flex flex-col cursor-pointer" onclick="window.OmniYouTube.openModeSelector('${escapeHtml(String(vid))}')">
                <div class="relative aspect-video bg-slate-900 overflow-hidden">
                  <img src="${escapeHtml(thumb)}" referrerpolicy="no-referrer" onerror="if(!this.dataset.mqTried){this.dataset.mqTried='1';this.src='https://i.ytimg.com/vi/${escapeHtml(String(vid))}/mqdefault.jpg';}else{window.OmniUI?.svgImgFallback?.(this, this.alt);}" alt="${escapeHtml(lesson.title)}" class="w-full h-full object-cover" loading="lazy" />
                  <div class="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent"></div>
                  <div class="absolute top-2.5 left-2.5 flex items-center gap-1.5 flex-wrap">
                    <span class="badge-cefr ${cefrClass(lesson.cefr)}">${escapeHtml(lesson.cefr || 'B1')}</span>
                    ${lesson.accent ? `<span class="px-2 py-0.5 rounded-full bg-indigo-600/85 text-white text-[10px] font-mono font-bold backdrop-blur-sm">${escapeHtml(lesson.accent)}</span>` : ''}
                    <span class="px-2 py-0.5 rounded-full bg-black/65 text-white text-[10px] font-semibold backdrop-blur-sm truncate max-w-[120px]">${escapeHtml(lesson.tags || lesson.category || 'YouTube')}</span>
                  </div>
                  <div class="absolute bottom-2.5 left-2.5 right-2.5 flex items-center justify-between text-[11px] text-white/90 font-mono">
                    <span>${lesson.sentence_count ? `${lesson.sentence_count} câu` : 'Live Transcript'}</span>
                    <span>${formatDuration(lesson.duration_sec || 0)}</span>
                  </div>
                </div>
                <div class="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div>
                    <h3 class="text-sm font-bold text-theme-primary line-clamp-2 leading-snug">${escapeHtml(lesson.title)}</h3>
                    <div class="text-xs text-theme-muted mt-1 truncate">${escapeHtml(lesson.channel_name || lesson.channel || 'YouTube Channel')}</div>
                  </div>
                  <div class="flex items-center justify-between pt-2 border-t border-[var(--border-glass)] text-[11px] font-mono">
                    <span class="text-indigo-400">Chính tả: <strong>${lesson.best_dictation_score || 0}%</strong></span>
                    <span class="text-emerald-400">Shadowing: <strong>${lesson.best_shadowing_score || 0}%</strong></span>
                  </div>
                </div>
              </div>
            `;
          }).join('') || '<div class="col-span-full glass-card p-8 text-center text-sm text-theme-muted">Không tìm thấy video phù hợp. Hãy thử trình độ, giọng hoặc từ khóa khác.</div>'}
        </div>

        ${totalPages > 1 ? `
          <div class="flex items-center justify-center gap-2 pt-4">
            <button id="yt-page-prev" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary ${currentPage <= 1 ? 'opacity-40 pointer-events-none' : 'hover:border-[var(--border-accent)]'}">← Trang trước</button>
            <span class="px-3 py-2 rounded-xl surface-subtle font-mono text-xs text-theme-secondary">Trang ${currentPage} / ${totalPages}</span>
            <button id="yt-page-next" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary ${currentPage >= totalPages ? 'opacity-40 pointer-events-none' : 'hover:border-[var(--border-accent)]'}">Trang sau →</button>
          </div>
        ` : ''}
      `;

      document.getElementById('yt-page-prev')?.addEventListener('click', () => {
        if (currentPage > 1) { currentPage--; loadYouTubeGrid(); }
      });
      document.getElementById('yt-page-next')?.addEventListener('click', () => {
        if (currentPage < totalPages) { currentPage++; loadYouTubeGrid(); }
      });
      renderLucide();
    } catch (err) {
      if (revision !== gridRevision || !gridStage.isConnected) return;
      gridStage.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải danh sách YouTube: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function renderYouTubeStudio() {
    leaveStudio();
    const container = document.getElementById('view-youtube');
    if (!container) return;
    if (!cefrOverridden) {
      activeCefr = window.OmniState?.globalCefr || '';
    }

    const badgeTotal = window.OmniState.ytTotalCatalog || totalVideos || 1500;
    const extraControlsHtml = `
      <select id="yt-accent-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo giọng">
        <option value="" ${activeAccent === '' ? 'selected' : ''}>Mọi giọng</option>
        <option value="UK" ${activeAccent === 'UK' ? 'selected' : ''}>🇬🇧 UK</option>
        <option value="US" ${activeAccent === 'US' ? 'selected' : ''}>🇺🇸 US</option>
        <option value="AUS" ${activeAccent === 'AUS' ? 'selected' : ''}>🇦🇺 AUS</option>
      </select>
      <select id="yt-tag-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo chủ đề">
        ${YT_TAGS.map((t) => `<option value="${escapeHtml(t.val)}" ${activeTag === t.val ? 'selected' : ''}>${t.val === '' ? 'Mọi chủ đề' : escapeHtml(t.label)}</option>`).join('')}
      </select>
    `;

    container.innerHTML = `
      <div class="glass-card p-6 space-y-4">
        <div class="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div>
            <div class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-rose-500/15 text-rose-400 border border-rose-500/30 mb-2 whitespace-nowrap">
              <i data-lucide="play-circle" class="w-3.5 h-3.5"></i>
              <span id="yt-catalog-badge-text">YouTube AI Studio — ${badgeTotal.toLocaleString('vi-VN')}+ Video • Không quảng cáo với YouTube Premium Cookie</span>
            </div>
            <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Luyện Nghe Chính Tả (LCS) & AI Shadowing</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-1">Lọc theo trình độ CEFR, giọng Anh/Mỹ/Úc, chủ đề hoặc dán link Video / Playlist / Channel để nhập hàng loạt.</p>
          </div>

          <form id="yt-import-form" class="flex flex-col sm:flex-row gap-2 w-full xl:w-[500px]">
            <input id="yt-import-input" type="text" required placeholder="Dán link Video, Playlist hoặc @Channel YouTube..." class="studio-input flex-1 px-3.5 py-2.5 text-xs sm:text-sm" />
            <button id="yt-import-btn" type="submit" class="btn-primary-gradient px-4 py-2.5 text-xs sm:text-sm whitespace-nowrap flex items-center justify-center gap-1.5">
              <i data-lucide="download" class="w-4 h-4"></i>
              <span>Nhập Video / Playlist</span>
            </button>
          </form>
        </div>
      </div>

      ${window.OmniUI.renderGlassCefrFilterBar({
        id: 'yt-glass-filter',
        activeCefr,
        extraControlsHtml,
        searchValue: searchQuery,
        searchPlaceholder: 'Tìm tiêu đề, kênh (BBC, TED, VOA)...',
        totalLabel: 'Đang tải...',
      })}

      <div id="yt-grid-stage" class="space-y-4"></div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(container, {
      onCefrChange: (lvl) => {
        activeCefr = lvl;
        cefrOverridden = true;
        currentPage = 1;
        loadYouTubeGrid();
      },
      onSearchChange: (q) => {
        searchQuery = q;
        currentPage = 1;
        loadYouTubeGrid();
      },
    });

    document.getElementById('yt-accent-select')?.addEventListener('change', (e) => {
      activeAccent = e.target.value || '';
      currentPage = 1;
      loadYouTubeGrid();
    });

    document.getElementById('yt-tag-select')?.addEventListener('change', (e) => {
      activeTag = e.target.value || '';
      currentPage = 1;
      loadYouTubeGrid();
    });

    const form = document.getElementById('yt-import-form');
    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const raw = document.getElementById('yt-import-input')?.value?.trim();
        const btn = document.getElementById('yt-import-btn');
        if (!raw) return;
        btn.disabled = true;
        btn.innerHTML = '<span>Đang nhập & trích phụ đề...</span>';
        try {
          let created;
          try {
            created = await window.OmniAPI.post('/api/youtube/import', { url: raw, tag: activeTag || '#daily' });
          } catch (_) {
            created = await window.OmniAPI.post('/api/youtube/create', { url: raw });
          }
          window.OmniSFX.play('success');
          const cnt = created.imported_count || created.count || 1;
          toast(`Đã nhập thành công ${cnt} video từ YouTube!`, 'success');
          currentPage = 1;
          document.getElementById('yt-import-input').value = '';
          await loadYouTubeGrid();
          const firstVid = created.video_id || created.id || created.lesson?.video_id || created.items?.[0]?.video_id;
          if (firstVid && cnt === 1) openModeSelector(firstVid);
        } catch (err) {
          window.OmniSFX.thud();
          toast(`Lỗi nhập YouTube: ${err.message}`, 'error');
        } finally {
          btn.disabled = false;
          btn.innerHTML = '<i data-lucide="download" class="w-4 h-4"></i><span>Nhập Video / Playlist</span>';
          renderLucide();
        }
      });
    }

    await loadYouTubeGrid();
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    activeCefr = e?.detail?.cefr || '';
    cefrOverridden = false;
    currentPage = 1;
    if (window.OmniState?.activeView === 'youtube') {
      renderYouTubeStudio();
    }
  });

  async function openModeSelector(videoOrLessonId) {
    const container = document.getElementById('view-youtube');
    if (!container) return;

    leaveStudio();
    const revision = studioRevision;
    lastShadowSpoken = '';
    container.innerHTML = `<div class="glass-card p-8 text-center text-sm text-theme-muted">Đang mở Không Gian Luyện Video Toàn Màn Hình...</div>`;
    container.scrollIntoView({ behavior: 'smooth', block: 'start' });

    try {
      let res;
      try {
        res = await window.OmniAPI.get(`/api/youtube/lesson/${encodeURIComponent(videoOrLessonId)}`);
      } catch (_) {
        res = await window.OmniAPI.get(`/api/youtube/lessons/${encodeURIComponent(videoOrLessonId)}`);
      }
      if (revision !== studioRevision) return;
      const data = res.lesson || res.video || res;
      const rawSegs = res.segments || data.segments || data.sentences || data.sentences_json || [];
      const sentences = typeof rawSegs === 'string' ? JSON.parse(rawSegs || '[]') : rawSegs;

      currentLesson = { ...data, sentences };
      currentSentenceIdx = Math.min(Math.max(0, Number(data.last_sentence_idx || 0)), Math.max(0, sentences.length - 1));
      sentenceScores = {};
      revealedMaskWords = 0;

      // Launch directly into dedicated full-page 2-column Studio (Dictation / Shadowing tabs right at top)
      launchPlayerMode(currentMode || 'dictation');
    } catch (err) {
      if (revision !== studioRevision) return;
      container.innerHTML = `
        <div class="glass-card p-6 space-y-3">
          <button onclick="window.OmniYouTube.closeModal()" class="px-3.5 py-1.5 rounded-full surface-subtle text-xs font-bold text-theme-primary">← Quay lại danh sách video</button>
          <div class="text-rose-500 text-sm">Lỗi mở bài học YouTube: ${escapeHtml(err.message)}</div>
        </div>
      `;
    }
  }

  function launchPlayerMode(mode) {
    currentMode = mode || 'dictation';
    revealedMaskWords = 0;
    const container = document.getElementById('view-youtube');
    if (!container || !currentLesson) return;

    const sentences = currentLesson.sentences || [];
    const vid = currentLesson.video_id || currentLesson.id;
    if (!sentences.length && !currentLesson._autoSubTried && vid) {
      currentLesson._autoSubTried = true;
      const revision = studioRevision;
      container.innerHTML = `
        <div class="glass-card p-6 sm:p-8 text-center space-y-2">
          <div class="text-sm font-bold text-theme-primary">⚡ AI đang tự động nghe &amp; tạo phụ đề bài tập cho video này...</div>
          <div class="text-xs text-theme-muted">Đang trích xuất phụ đề &amp; đồng bộ từng câu Karaoke / Dictation / Shadowing (khoảng 3–5 giây).</div>
        </div>`;
      window.OmniAPI.post(`/api/youtube/auto-sub/${encodeURIComponent(vid)}`, {}).then((autoRes) => {
        if (revision !== studioRevision || !currentLesson) return;
        const gen = autoRes?.sentences || autoRes?.segments || [];
        if (gen.length) {
          currentLesson.sentences = gen;
          currentLesson.segments = gen;
          currentSentenceIdx = 0;
        }
        launchPlayerMode(currentMode);
      }).catch(() => {
        if (revision === studioRevision && currentLesson) launchPlayerMode(currentMode);
      });
      return;
    }
    if (!sentences.length) {
      container.innerHTML = `
        <div class="glass-card p-5 sm:p-7 space-y-4">
          <div class="flex items-center justify-between gap-3">
            <div class="flex items-center gap-3 min-w-0">
              <button onclick="window.OmniYouTube.closeModal()" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary shrink-0">← Quay lại danh sách video</button>
              <div class="min-w-0">
                <h3 class="text-base sm:text-lg font-bold text-theme-primary truncate">${escapeHtml(currentLesson.title || vid)}</h3>
                <p class="text-xs text-theme-muted mt-0.5">${escapeHtml(currentLesson.notice_vi || 'Video này chưa có phụ đề sẵn. Bạn có thể xem trực tiếp hoặc dán phụ đề tiếng Anh để luyện ngay.')}</p>
              </div>
            </div>
          </div>
          <div class="aspect-video w-full max-w-4xl mx-auto rounded-2xl overflow-hidden bg-black border border-[var(--border-glass)]">
            <iframe class="w-full h-full" src="https://www.youtube.com/embed/${encodeURIComponent(vid)}?rel=0" title="YouTube Player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
          </div>
          <div class="p-4 rounded-2xl surface-subtle space-y-2.5 max-w-4xl mx-auto">
            <label class="block text-xs font-bold text-theme-primary">Dán nhanh phụ đề hoặc đoạn văn tiếng Anh để kích hoạt Karaoke, Dictation & Shadowing:</label>
            <textarea id="yt-manual-sub-input" rows="4" placeholder="Dán từng câu tiếng Anh (mỗi dòng 1 câu)..." class="studio-input w-full p-3 text-xs sm:text-sm"></textarea>
            <div class="flex justify-end">
              <button id="yt-apply-manual-sub" class="btn-primary-gradient px-4 py-2 text-xs">Tạo bài tập từ văn bản này →</button>
            </div>
          </div>
        </div>
      `;
      document.getElementById('yt-apply-manual-sub')?.addEventListener('click', () => {
        const raw = document.getElementById('yt-manual-sub-input')?.value?.trim() || '';
        const lines = raw.split(/[\n.!?]+/).map((s) => s.trim()).filter((s) => s.length >= 4);
        if (!lines.length) return toast('Hãy dán ít nhất 1 câu tiếng Anh!', 'warning');
        currentLesson.sentences = lines.map((text, idx) => ({ idx, start_sec: idx * 4, duration_sec: 4, text, cefr: 'B1' }));
        currentSentenceIdx = 0;
        launchPlayerMode(currentMode);
      });
      renderLucide();
      return;
    }

    container.innerHTML = `
      <div class="glass-card p-4 sm:p-6 space-y-5">
        <!-- Studio Header -->
        <div class="flex flex-wrap items-center justify-between gap-3 pb-3.5 border-b border-[var(--border-glass)]">
          <div class="flex items-center gap-2.5 min-w-0 flex-wrap">
            <button onclick="window.OmniYouTube.closeModal()" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon transition">
              ← Quay lại danh sách video
            </button>
            <span class="badge-cefr ${cefrClass(currentLesson.cefr)}">${escapeHtml(currentLesson.cefr || 'B1')}</span>
            <h2 class="text-sm sm:text-base font-extrabold text-theme-primary truncate max-w-xs sm:max-w-lg">${escapeHtml(currentLesson.title || vid)}</h2>
          </div>

          <div class="flex items-center gap-2 flex-wrap">
            <div class="liquid-pill-group gap-1 text-xs">
              <button data-ytmode="dictation" class="yt-mode-tab liquid-pill-btn px-3 py-1 rounded-full font-bold ${currentMode === 'dictation' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">Dictation</button>
              <button data-ytmode="fill" class="yt-mode-tab liquid-pill-btn px-3 py-1 rounded-full font-bold ${currentMode === 'fill' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">Điền từ</button>
              <button data-ytmode="shadowing" class="yt-mode-tab liquid-pill-btn px-3 py-1 rounded-full font-bold ${currentMode === 'shadowing' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">Shadowing</button>
              <button data-ytmode="transcript" class="yt-mode-tab liquid-pill-btn px-3 py-1 rounded-full font-bold ${currentMode === 'transcript' ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}">BẢN CHÉP</button>
            </div>
            <label class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full surface-subtle text-xs font-semibold text-theme-primary cursor-pointer">
              <input id="yt-autoloop-chk" type="checkbox" ${autoLoop ? 'checked' : ''} class="accent-indigo-600" />
              <span>Lặp câu</span>
            </label>
            <select id="yt-speed-select" class="studio-input px-2.5 py-1 text-xs font-mono">
              <option value="0.75">0.75x</option>
              <option value="0.85">0.85x</option>
              <option value="1" selected>1.0x</option>
              <option value="1.15">1.15x</option>
            </select>
            <button onclick="window.OmniYouTube.finishLesson()" class="btn-primary-gradient px-3.5 py-1.5 text-xs">Lưu &amp; Tổng kết</button>
          </div>
        </div>

        <!-- Dedicated 2-Column Full-Page Studio -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div class="lg:col-span-6 space-y-3.5">
            <div class="aspect-video rounded-2xl overflow-hidden bg-black border border-[var(--border-strong)] shadow-lg relative">
              <div id="yt-iframe-host" class="w-full h-full"></div>
            </div>

            <!-- Interactive Sentence Timeline Scrubber -->
            <div class="space-y-1.5 px-1">
              <div class="flex items-center justify-between text-[11px] font-mono text-theme-muted">
                <span>Tiến trình câu đang phát</span>
                <span id="yt-scrubber-time">00:00 / 00:00</span>
              </div>
              <div id="yt-timeline-track" class="w-full h-2.5 rounded-full bg-[var(--bg-subtle)] hairline-border overflow-hidden cursor-pointer relative">
                <div id="yt-timeline-fill" class="h-full w-0 bg-gradient-to-r from-indigo-500 to-emerald-500 rounded-full transition-[width] duration-75"></div>
              </div>
            </div>

            <div class="flex items-center justify-between gap-2">
              <button id="yt-prev-btn" class="px-3.5 py-2 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">← Câu trước</button>
              <button id="yt-replay-btn" class="btn-primary-gradient px-4 py-2 text-xs flex items-center gap-1.5">
                <i data-lucide="rotate-ccw" class="w-3.5 h-3.5"></i>
                <span>Phát câu này (Tab)</span>
              </button>
              <button id="yt-next-btn" class="px-3.5 py-2 rounded-full surface-subtle hairline-border text-xs font-bold text-theme-primary hover:border-carbon">Câu tiếp →</button>
            </div>

            <div class="surface-subtle rounded-2xl p-3.5 space-y-2 border border-[var(--border-glass)]">
              <div class="flex items-center justify-between text-xs">
                <span class="font-bold text-theme-secondary">Câu (<span id="yt-idx-label">1/${sentences.length}</span>)</span>
                <span class="font-mono text-emerald-600">Điểm TB: <strong id="yt-avg-score">0%</strong></span>
              </div>
              <div id="yt-sentence-pills" class="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto"></div>
            </div>
          </div>

          <div class="lg:col-span-6 space-y-4" id="yt-exercise-pane"></div>
        </div>
      </div>
    `;

    initYouTubeIframe(vid);
    bindPlayerControls();
    renderSentenceNavigator();
    renderActiveExercise();
    startKaraokeWordLoop();
    renderLucide();
  }

  let ytEmbedTried = new Set();

  function initYouTubeIframe(videoId, resetTried = true) {
    const host = document.getElementById('yt-iframe-host');
    if (!host) return;
    if (resetTried) ytEmbedTried = new Set([videoId]);

    const onYtErr = async (e) => {
      const code = Number(e?.data);
      if (![2, 5, 100, 101, 150].includes(code) || ytEmbedTried.size > 3) return;
      try {
        const q = `${currentLesson?.title || videoId} english`;
        const res = await window.OmniAPI.get(
          `/api/youtube/embed-fallback?q=${encodeURIComponent(q)}&exclude=${encodeURIComponent(Array.from(ytEmbedTried).join(','))}`
        );
        if (res.primary_id && !ytEmbedTried.has(res.primary_id)) {
          ytEmbedTried.add(res.primary_id);
          toast('Video gốc chặn nhúng — tự động chuyển sang bản phát tương thích!', 'info');
          initYouTubeIframe(res.primary_id, false);
        }
      } catch (_) {}
    };

    const createWithStandardEmbed = () => {
      const originParam = window.location.origin && window.location.origin.startsWith('http')
        ? `&origin=${encodeURIComponent(window.location.origin)}`
        : '';
      host.innerHTML = `<iframe id="yt-player-frame" class="w-full h-full" src="https://www.youtube.com/embed/${encodeURIComponent(videoId)}?enablejsapi=1&rel=0&playsinline=1${originParam}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
      if (window.YT && typeof window.YT.Player === 'function') {
        try {
          ytPlayer = new window.YT.Player('yt-player-frame', {
            events: { onReady: () => playCurrentSegment(), onError: onYtErr },
          });
        } catch (_) {}
      }
    };

    if (window.YT && typeof window.YT.Player === 'function') {
      createWithStandardEmbed();
    } else {
      createWithStandardEmbed();
      const prevReady = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        if (typeof prevReady === 'function') prevReady();
        if (currentLesson && document.getElementById('yt-player-frame')) {
          try {
            ytPlayer = new window.YT.Player('yt-player-frame', {
              events: { onReady: () => playCurrentSegment(), onError: onYtErr },
            });
          } catch (_) {}
        }
      };
    }
  }

  function playSegment(index) {
    const sentences = currentLesson?.sentences || [];
    if (!sentences.length) return;
    currentSentenceIdx = Math.max(0, Math.min(sentences.length - 1, Number(index) || 0));
    revealedMaskWords = 0;
    renderSentenceNavigator();
    renderActiveExercise();
    playCurrentSegment();
  }

  function playCurrentSegment() {
    const s = currentLesson?.sentences?.[currentSentenceIdx];
    if (!s) return;
    const rawStart = Number(s.start_sec ?? s.start ?? 0);
    const start = Math.max(0, rawStart - 0.15);
    const dur = Math.max(1.2, Number(s.duration_sec ?? s.duration ?? (s.end_sec ? s.end_sec - rawStart : 4)));
    const end = rawStart + dur + 0.2;

    if (segmentTimer) {
      clearInterval(segmentTimer);
      segmentTimer = null;
    }

    if (ytPlayer && typeof ytPlayer.seekTo === 'function') {
      try {
        if (typeof ytPlayer.setPlaybackRate === 'function') {
          ytPlayer.setPlaybackRate(playbackRate);
        }
        ytPlayer.seekTo(start, true);
        ytPlayer.playVideo();

        segmentTimer = setInterval(() => {
          if (!ytPlayer || typeof ytPlayer.getCurrentTime !== 'function') return;
          const now = ytPlayer.getCurrentTime();
          if (now >= end) {
            if (autoLoop) {
              ytPlayer.seekTo(start, true);
              ytPlayer.playVideo();
            } else {
              ytPlayer.pauseVideo();
              clearInterval(segmentTimer);
              segmentTimer = null;
            }
          }
        }, 50);
      } catch (_) {}
    } else {
      window.OmniTTS.playNeuralTts(s.text, 'US', playbackRate < 0.9 ? '-20%' : '0%');
    }
  }

  function bindPlayerControls() {
    window.OmniUI.mountLiquidPills?.(document.getElementById('view-youtube'));
    document.querySelectorAll('.yt-mode-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        currentMode = btn.dataset.ytmode;
        document.querySelectorAll('.yt-mode-tab').forEach((b) => {
          const act = b.dataset.ytmode === currentMode;
          b.className = `yt-mode-tab liquid-pill-btn px-3 py-1 rounded-full font-bold ${act ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}`;
        });
        window.OmniUI.mountLiquidPills?.(document.getElementById('view-youtube'));
        renderActiveExercise();
      });
    });

    document.getElementById('yt-autoloop-chk')?.addEventListener('change', (e) => {
      autoLoop = Boolean(e.target.checked);
    });
    document.getElementById('yt-prev-btn')?.addEventListener('click', () => {
      if (currentSentenceIdx > 0) playSegment(currentSentenceIdx - 1);
    });
    document.getElementById('yt-next-btn')?.addEventListener('click', () => {
      if (currentSentenceIdx < currentLesson.sentences.length - 1) playSegment(currentSentenceIdx + 1);
    });
    document.getElementById('yt-replay-btn')?.addEventListener('click', () => {
      window.OmniSFX.play('click');
      playCurrentSegment();
    });
    document.getElementById('yt-speed-select')?.addEventListener('change', (e) => {
      playbackRate = Number(e.target.value) || 1.0;
      if (ytPlayer && typeof ytPlayer.setPlaybackRate === 'function') {
        try { ytPlayer.setPlaybackRate(playbackRate); } catch (_) {}
      }
    });

    document.getElementById('yt-timeline-track')?.addEventListener('click', (e) => {
      const s = currentLesson?.sentences?.[currentSentenceIdx];
      if (!s || !ytPlayer || typeof ytPlayer.seekTo !== 'function') return;
      const rect = e.currentTarget.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / (rect.width || 1)));
      const rawStart = Number(s.start_sec ?? s.start ?? 0);
      const dur = Math.max(1.2, Number(s.duration_sec ?? s.duration ?? (s.end_sec ? s.end_sec - rawStart : 4)));
      try {
        ytPlayer.seekTo(rawStart + ratio * dur, true);
        ytPlayer.playVideo();
      } catch (_) {}
    });

    if (!globalShortcutBound) {
      globalShortcutBound = true;
      document.addEventListener('keydown', (e) => {
        const ws = document.getElementById('ws-youtube');
        if (!ws || ws.classList.contains('hidden') || !currentLesson) return;
        if (e.ctrlKey && e.code === 'Space') {
          e.preventDefault();
          playCurrentSegment();
        }
      });
    }
  }

  function buildWordTimingSlots(sentence) {
    if (!sentence || !sentence.text) {
      wordTimingSlots = [];
      return [];
    }
    const rawStart = Number(sentence.start_sec ?? sentence.start ?? 0);
    const dur = Math.max(1.2, Number(sentence.duration_sec ?? sentence.duration ?? (sentence.end_sec ? sentence.end_sec - rawStart : 4)));
    const tokens = String(sentence.text).trim().replace(/\s+([,.;!?])/g, '$1').split(/\s+/).filter(Boolean);
    const weights = tokens.map((tok) => {
      const alpha = tok.replace(/[^A-Za-z0-9]/g, '').length;
      const pause = /[,.;!?]$/.test(tok) ? 2.5 : 0;
      return Math.max(1.5, alpha + pause);
    });
    const totalW = weights.reduce((a, b) => a + b, 0) || 1;
    let cursor = rawStart;
    wordTimingSlots = tokens.map((tok, idx) => {
      const span = (weights[idx] / totalW) * dur;
      const slot = {
        idx,
        raw: tok,
        clean: tok.replace(/[^A-Za-z'-]/g, '').toLowerCase(),
        start: cursor,
        end: cursor + span,
      };
      cursor += span;
      return slot;
    });
    return wordTimingSlots;
  }

  function startKaraokeWordLoop() {
    if (karaokeRafId) cancelAnimationFrame(karaokeRafId);
    const step = () => {
      if (!currentLesson) {
        karaokeRafId = null;
        return;
      }
      const s = currentLesson.sentences?.[currentSentenceIdx];
      if (s) {
        const rawStart = Number(s.start_sec ?? s.start ?? 0);
        const dur = Math.max(1.2, Number(s.duration_sec ?? s.duration ?? (s.end_sec ? s.end_sec - rawStart : 4)));
        let now = rawStart;
        let playing = false;
        if (ytPlayer && typeof ytPlayer.getCurrentTime === 'function') {
          try {
            now = Number(ytPlayer.getCurrentTime() || rawStart);
            playing = typeof ytPlayer.getPlayerState === 'function' && ytPlayer.getPlayerState() === 1;
          } catch (_) {}
        }
        const rel = Math.max(0, Math.min(dur, now - rawStart));
        const pct = Math.min(100, Math.max(0, (rel / dur) * 100));
        const fill = document.getElementById('yt-timeline-fill');
        const timeEl = document.getElementById('yt-scrubber-time');
        if (fill) fill.style.width = `${pct.toFixed(1)}%`;
        if (timeEl) timeEl.textContent = `${formatDuration(rel)} / ${formatDuration(dur)}`;

        const kEls = document.querySelectorAll('#view-youtube .yt-karaoke-word');
        if (kEls.length && wordTimingSlots.length === kEls.length) {
          let activeIdx = -1;
          if (playing || (now >= rawStart - 0.1 && now <= rawStart + dur + 0.25)) {
            for (let i = 0; i < wordTimingSlots.length; i++) {
              if (now >= wordTimingSlots[i].start - 0.08 && now <= wordTimingSlots[i].end + 0.08) {
                activeIdx = i;
                break;
              }
            }
          }
          kEls.forEach((el, idx) => el.classList.toggle('is-active', idx === activeIdx));
        }
      }
      karaokeRafId = requestAnimationFrame(step);
    };
    karaokeRafId = requestAnimationFrame(step);
  }

  function renderSentenceNavigator() {
    const pills = document.getElementById('yt-sentence-pills');
    const idxLabel = document.getElementById('yt-idx-label');
    const avgLabel = document.getElementById('yt-avg-score');
    const sentences = currentLesson?.sentences || [];
    if (idxLabel) idxLabel.textContent = `${currentSentenceIdx + 1}/${sentences.length}`;

    const vals = Object.values(sentenceScores);
    const avg = vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0;
    if (avgLabel) avgLabel.textContent = `${avg}%`;

    if (!pills) return;
    pills.innerHTML = sentences.map((_, idx) => {
      const scored = sentenceScores[idx];
      let cls = 'surface-subtle text-theme-muted';
      if (idx === currentSentenceIdx) cls = 'bg-indigo-500 text-white border-indigo-400';
      else if (scored >= 80) cls = 'bg-emerald-500/20 text-emerald-500 border-emerald-500/40';
      else if (scored !== undefined) cls = 'bg-amber-500/20 text-amber-500 border-amber-500/40';
      return `<button class="yt-sent-pill w-7 h-7 rounded-lg font-mono text-[11px] font-bold border border-[var(--border-glass)] ${cls}" data-idx="${idx}">${idx + 1}</button>`;
    }).join('');

    pills.querySelectorAll('.yt-sent-pill').forEach((btn) => {
      btn.addEventListener('click', () => playSegment(Number(btn.dataset.idx)));
    });
  }

  function renderActiveExercise() {
    const pane = document.getElementById('yt-exercise-pane');
    const s = currentLesson?.sentences?.[currentSentenceIdx];
    if (!pane || !s) return;
    buildWordTimingSlots(s);

    if (currentMode === 'dictation') renderDictationPane(pane, s);
    else if (currentMode === 'fill') renderFillBlankPane(pane, s);
    else if (currentMode === 'transcript') renderTranscriptPane(pane);
    else renderShadowingPane(pane, s);
    if (currentMode !== 'shadowing') hydrateWordIpa(pane);
  }

  async function hydrateWordIpa(root) {
    const words = Array.from(root.querySelectorAll('.yt-karaoke-word[data-word]'));
    const pronunciations = await fetchBatchIpa(words.map((el) => el.dataset.word));
    for (const el of words) {
      const ipa = pronunciations[el.dataset.word];
      if (ipa) el.querySelector('.yt-karaoke-ipa').textContent = formatIpa(ipa);
    }
  }

  function formatIpa(ipa) {
    return ipa ? '/' + ipa.replace(/^[/\[]+|[/\]]+$/g, '') + '/' : '';
  }

  function renderFillBlankPane(pane, s) {
    const words = wordTimingSlots.map((slot) => slot.raw);
    const blanksIdx = new Set();
    words.forEach((w, i) => {
      if (w.replace(/[^A-Za-z]/g, '').length >= 4 && i % 3 === 1) blanksIdx.add(i);
    });
    if (!blanksIdx.size && words.length) blanksIdx.add(words.length - 1);

    const htmlLine = words.map((w, i) => {
      if (!blanksIdx.has(i)) return buildKaraokeTokensHtml([wordTimingSlots[i]]);
      const clean = w.replace(/[^A-Za-z0-9'-]/g, '');
      const trail = w.slice(clean.length);
      return `<span class="yt-karaoke-word"><span><input type="text" data-answer="${escapeHtml(clean)}" class="yt-fill-inp cloze-blank-input mx-1" placeholder="..." />${escapeHtml(trail)}</span><span class="yt-karaoke-ipa"></span></span>`;
    }).join(' ');

    pane.innerHTML = `
      <div class="glass-card p-5 space-y-4">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-indigo-500">Điền từ vào chỗ trống · Câu ${currentSentenceIdx + 1}</span>
          <button onclick="window.OmniYouTube.playSegment(${currentSentenceIdx})" class="px-3 py-1 rounded-lg surface-subtle text-xs font-semibold text-theme-primary">▶ Nghe lại đoạn này</button>
        </div>
        <div class="p-4 rounded-2xl surface-subtle text-sm sm:text-base leading-loose text-theme-primary">${htmlLine}</div>
        <div class="flex justify-end gap-2">
          <button id="yt-fill-check-btn" class="btn-primary-gradient px-5 py-2 text-xs">Chấm &amp; Qua câu tiếp (Enter)</button>
        </div>
        <div id="yt-fill-res" class="hidden text-xs font-bold"></div>
      </div>
    `;

    const checkFill = () => {
      const inputs = Array.from(pane.querySelectorAll('.yt-fill-inp'));
      let ok = 0;
      inputs.forEach((inp) => {
        const exp = normalizeWord(inp.dataset.answer);
        const got = normalizeWord(inp.value);
        const good = exp === got;
        inp.classList.toggle('correct', good);
        inp.classList.toggle('wrong', !good);
        if (good) {
          ok++;
          inp.closest('.yt-karaoke-word').dataset.word = inp.dataset.answer.toLowerCase();
        }
      });
      hydrateWordIpa(pane);
      const pct = inputs.length ? Math.round((ok / inputs.length) * 100) : 100;
      sentenceScores[currentSentenceIdx] = pct;
      window.OmniSFX?.play(pct >= 80 ? 'success' : 'thud');
      renderSentenceNavigator();
      const resEl = document.getElementById('yt-fill-res');
      if (resEl) {
        resEl.classList.remove('hidden');
        resEl.className = `text-xs font-bold ${pct >= 80 ? 'text-emerald-500' : 'text-amber-500'}`;
        resEl.textContent = `Đúng ${ok}/${inputs.length} từ (${pct}%). ${pct >= 80 && currentSentenceIdx < currentLesson.sentences.length - 1 ? 'Đang chuyển câu tiếp theo...' : ''}`;
      }
      if (pct >= 80 && currentSentenceIdx < currentLesson.sentences.length - 1) {
        setTimeout(() => playSegment(currentSentenceIdx + 1), 850);
      }
    };

    document.getElementById('yt-fill-check-btn')?.addEventListener('click', checkFill);
    pane.querySelectorAll('.yt-fill-inp').forEach((inp) => {
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'Tab') { e.preventDefault(); playCurrentSegment(); }
        else if (e.key === 'Enter') { e.preventDefault(); checkFill(); }
      });
    });
    pane.querySelector('.yt-fill-inp')?.focus();
  }

  function renderTranscriptPane(pane) {
    const sentences = currentLesson?.sentences || [];
    pane.innerHTML = `
      <div class="glass-card p-5 space-y-3">
        <div class="flex items-center justify-between">
          <h4 class="text-sm font-bold text-theme-primary">BẢN CHÉP ĐẦY ĐỦ (${sentences.length} câu — Bấm bất kỳ câu nào để nhảy tới phát ngay)</h4>
        </div>
        <div class="space-y-2 max-h-[420px] overflow-y-auto pr-1">
          ${sentences.map((seg, i) => {
            const st = Number(seg.start_sec ?? seg.start ?? 0);
            const active = i === currentSentenceIdx;
            return `
              <button data-tr-idx="${i}" class="yt-tr-row w-full text-left p-3 rounded-xl border transition-all flex items-start gap-3 ${active ? 'bg-indigo-500/10 border-indigo-500/40 text-theme-primary' : 'surface-subtle text-theme-secondary hover:border-[var(--border-accent)]'}">
                <span class="px-2 py-0.5 rounded bg-carbon text-white font-mono text-[10px] shrink-0 mt-0.5">#${i + 1} · ${st.toFixed(1)}s</span>
                <span class="text-xs sm:text-sm leading-relaxed">${active ? buildKaraokeTokensHtml(wordTimingSlots) : escapeHtml(seg.text || '')}</span>
              </button>
            `;
          }).join('')}
        </div>
      </div>
    `;
    pane.querySelectorAll('.yt-tr-row').forEach((btn) => {
      btn.addEventListener('click', () => {
        const idx = Number(btn.dataset.trIdx);
        playSegment(idx);
      });
    });
  }

  function renderDictationPane(pane, s) {
    const targetWords = wordTimingSlots.map((slot) => slot.raw);
    const startSec = Number(s.start ?? s.start_sec ?? 0);
    const durSec = Number(s.duration ?? (s.end_sec ? s.end_sec - startSec : 4));
    const maskedTokens = wordTimingSlots.map((slot, i) => i < revealedMaskWords ? slot : { ...slot, clean: '', raw: slot.raw.replace(/[A-Za-z0-9]/g, '_') });

    pane.innerHTML = `
      <div class="glass-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="badge-cefr ${cefrClass(s.cefr || currentLesson.cefr)}">${escapeHtml(s.cefr || currentLesson.cefr || 'B1')}</span>
            <span class="font-mono text-xs text-theme-muted">${formatDuration(startSec)} → ${formatDuration(startSec + durSec)}</span>
          </div>
          <div class="flex items-center gap-2">
            <button id="yt-hint-word-btn" class="px-2.5 py-1 rounded-lg surface-subtle text-xs font-semibold text-amber-400 hover:border-amber-400/50">
              Gợi ý 1 từ (${revealedMaskWords}/${targetWords.length})
            </button>
            <button id="yt-reveal-all-btn" class="px-2.5 py-1 rounded-lg surface-subtle text-xs font-semibold text-cyan-400 hover:border-cyan-400/50">
              Hiện đáp án
            </button>
          </div>
        </div>

        <div id="yt-dictation-words" class="p-3.5 rounded-xl surface-subtle font-mono text-xs sm:text-sm tracking-wide text-theme-secondary leading-relaxed">
          ${buildKaraokeTokensHtml(maskedTokens)}
        </div>

        <div class="space-y-2">
          <label class="block text-xs font-bold text-theme-secondary">Gõ lại chính xác câu bạn vừa nghe (Nhấn <kbd class="font-mono px-1 rounded surface-subtle">Tab</kbd> nghe lại):</label>
          <textarea id="yt-dictation-input" rows="3" placeholder="Nhập câu tiếng Anh tại đây..." class="studio-input w-full p-3.5 text-sm sm:text-base font-medium resize-none"></textarea>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2">
          <button id="yt-tts-fallback-btn" class="px-3 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary flex items-center gap-1.5">
            <i data-lucide="volume-2" class="w-4 h-4 text-indigo-400"></i>
            <span>🐢 Đọc chậm Neural TTS</span>
          </button>
          <button id="yt-check-dictation-btn" class="btn-primary-gradient px-5 py-2 text-xs sm:text-sm">
            Kiểm tra Chính tả (Enter)
          </button>
        </div>

        <div id="yt-dictation-result" class="hidden space-y-3 pt-2 border-t border-[var(--border-glass)]"></div>
      </div>
    `;

    const inputEl = document.getElementById('yt-dictation-input');
    inputEl?.focus();
    inputEl?.addEventListener('keydown', (e) => {
      if (e.key === 'Tab') {
        e.preventDefault();
        playCurrentSegment();
      } else if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        const sc = gradeDictationLcs(s.text);
        revealDictationWords();
        if (sc >= 80 && currentSentenceIdx < (currentLesson?.sentences?.length || 0) - 1) {
          setTimeout(() => playSegment(currentSentenceIdx + 1), 900);
        }
      }
    });

    document.getElementById('yt-hint-word-btn')?.addEventListener('click', () => {
      if (revealedMaskWords < targetWords.length) {
        revealedMaskWords++;
        const box = document.getElementById('yt-dictation-words');
        const slot = wordTimingSlots[revealedMaskWords - 1];
        box.children[revealedMaskWords - 1].outerHTML = buildKaraokeTokensHtml([slot]);
        hydrateWordIpa(box);
      }
    });
    document.getElementById('yt-reveal-all-btn')?.addEventListener('click', () => {
      revealedMaskWords = targetWords.length;
      const resBox = document.getElementById('yt-dictation-result');
      if (resBox) {
        resBox.classList.remove('hidden');
        resBox.innerHTML = `
          <div class="p-3.5 rounded-xl surface-subtle text-sm leading-relaxed">
            <div class="text-xs font-bold text-cyan-400 mb-1">Phụ đề gốc (bấm vào bất kỳ từ nào để tra âm tiết & lưu SRS):</div>
            <div class="text-theme-primary font-medium">${wrapClickableWords(s.text)}</div>
          </div>
        `;
      }
      revealDictationWords();
    });
    document.getElementById('yt-tts-fallback-btn')?.addEventListener('click', () => {
      window.OmniTTS.playNeuralTts(s.text, 'US', '-35%');
    });
    document.getElementById('yt-check-dictation-btn')?.addEventListener('click', () => {
      gradeDictationLcs(s.text);
      revealDictationWords();
    });

    renderLucide();
  }

  const ipaWordCache = new Map();
  async function fetchBatchIpa(words) {
    const cleanList = Array.from(new Set((words || []).map((w) => String(w || '').toLowerCase().replace(/[^a-z'-]/g, '')).filter(Boolean))).slice(0, 60);
    const missing = cleanList.filter((w) => !ipaWordCache.has(w));
    if (missing.length) {
      try {
        const res = await window.OmniAPI.post('/api/ipa/batch', { words: missing });
        const map = res?.ipa || {};
        missing.forEach((w) => ipaWordCache.set(w, map[w] || ''));
      } catch (_) {
        missing.forEach((w) => ipaWordCache.set(w, ''));
      }
    }
    const out = {};
    cleanList.forEach((w) => { out[w] = ipaWordCache.get(w) || ''; });
    return out;
  }

  function revealDictationWords() {
    const box = document.getElementById('yt-dictation-words');
    if (!box) return;
    revealedMaskWords = wordTimingSlots.length;
    box.innerHTML = buildKaraokeTokensHtml(wordTimingSlots);
    hydrateWordIpa(box);
  }

  function normalizeWord(w) {
    return String(w || '').toLowerCase().replace(/[^a-z0-9']/g, '');
  }

  /* LCS Word-Diff alignment for Dictation */
  function gradeDictationLcs(expectedText) {
    const userVal = document.getElementById('yt-dictation-input')?.value || '';
    const expTokens = String(expectedText).trim().split(/\s+/).filter(Boolean);
    const usrTokens = userVal.trim().split(/\s+/).filter(Boolean);

    const n = expTokens.length;
    const m = usrTokens.length;
    const dp = Array.from({ length: n + 1 }, () => Array(m + 1).fill(0));
    for (let i = 1; i <= n; i++) {
      for (let j = 1; j <= m; j++) {
        if (normalizeWord(expTokens[i - 1]) === normalizeWord(usrTokens[j - 1])) {
          dp[i][j] = dp[i - 1][j - 1] + 1;
        } else {
          dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
        }
      }
    }

    // Backtrack LCS matched indices in expTokens
    const matchedExp = new Set();
    let i = n;
    let j = m;
    while (i > 0 && j > 0) {
      if (normalizeWord(expTokens[i - 1]) === normalizeWord(usrTokens[j - 1])) {
        matchedExp.add(i - 1);
        i--;
        j--;
      } else if (dp[i - 1][j] >= dp[i][j - 1]) {
        i--;
      } else {
        j--;
      }
    }

    const matches = matchedExp.size;
    const diffHtml = expTokens.map((ew, idx) => {
      const ok = matchedExp.has(idx);
      return `<span class="inline-block px-1.5 py-0.5 m-0.5 rounded-md font-semibold ${ok ? 'bg-emerald-500/20 text-emerald-400' : 'bg-rose-500/20 text-rose-400'}">${wrapClickableWords(ew)}</span>`;
    }).join(' ');

    const score = n ? Math.round((matches / n) * 100) : 0;
    sentenceScores[currentSentenceIdx] = score;
    window.OmniSFX.play(score >= 80 ? 'success' : 'thud');
    renderSentenceNavigator();

    const resBox = document.getElementById('yt-dictation-result');
    if (resBox) {
      resBox.classList.remove('hidden');
      resBox.innerHTML = `
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold uppercase tracking-wider text-theme-muted">LCS Word-Diff • Câu ${currentSentenceIdx + 1}</span>
          <span class="font-mono text-sm font-extrabold ${score >= 80 ? 'text-emerald-400' : 'text-amber-400'}">${score}% chính xác (${matches}/${n} từ)</span>
        </div>
        <div class="p-3.5 rounded-xl surface-subtle text-sm leading-relaxed">
          ${diffHtml}
        </div>
        <div class="text-[11px] text-theme-muted">Mẹo: Bấm vào bất kỳ từ màu đỏ nào để tra âm tiết, nghe UK/US và thêm vào bộ thẻ SRS.</div>
      `;
    }
    return score;
  }

  /* ---------------- Mode B: AI Shadowing (Live Karaoke Stage, Zero Textarea) ---------------- */
  function buildKaraokeTokensHtml(slots, ipaMap = {}, clsMap = null) {
    return (slots || []).map((sl, idx) => {
      const ipa = ipaMap[sl.clean] || '';
      const cls = clsMap && clsMap[idx] ? clsMap[idx] : '';
      return `
        <span class="yt-karaoke-word ${cls}" data-idx="${idx}" data-word="${escapeHtml(sl.clean)}">
          <span class="text-base sm:text-lg font-bold leading-snug">${escapeHtml(sl.raw)}</span>
          <span class="yt-karaoke-ipa">${escapeHtml(formatIpa(ipa))}</span>
        </span>
      `;
    }).join(' ');
  }

  function renderShadowRingSvg(score) {
    const pct = Math.max(0, Math.min(100, Number(score) || 0));
    const r = 24;
    const c = 2 * Math.PI * r;
    const off = c - (pct / 100) * c;
    const stroke = pct >= 80 ? '#10B981' : pct >= 55 ? '#F59E0B' : '#6366F1';
    return `
      <div class="relative w-16 h-16 shrink-0 flex items-center justify-center">
        <svg class="w-16 h-16 -rotate-90" viewBox="0 0 60 60">
          <circle cx="30" cy="30" r="${r}" stroke="currentColor" stroke-opacity="0.12" stroke-width="5" fill="none"></circle>
          <circle id="yt-shadow-ring-arc" cx="30" cy="30" r="${r}" stroke="${stroke}" stroke-width="5" stroke-linecap="round" fill="none" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"></circle>
        </svg>
        <span id="yt-shadow-ring-val" class="absolute text-xs font-mono font-extrabold text-theme-primary">${pct}%</span>
      </div>
    `;
  }

  function renderShadowingPane(pane, s) {
    lastShadowSpoken = '';
    const slots = buildWordTimingSlots(s);
    const existingScore = sentenceScores[currentSentenceIdx] ?? 0;

    pane.innerHTML = `
      <div class="glass-card p-5 space-y-4">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            ${renderShadowRingSvg(existingScore)}
            <div>
              <div class="flex items-center gap-2">
                <span class="badge-cefr ${cefrClass(s.cefr || currentLesson.cefr)}">${escapeHtml(s.cefr || currentLesson.cefr || 'B1')}</span>
                <span class="text-xs font-bold text-emerald-600">Live Karaoke Stage · Word-Pop IPA</span>
              </div>
              <p class="text-[11px] text-theme-muted mt-0.5">Từ đang phát tự động phóng to + hiện /IPA/ bên dưới. Chạm vào từ bất kỳ để nghe chuẩn Oxford.</p>
            </div>
          </div>
          <button id="yt-shadow-native-btn" class="px-3.5 py-1.5 rounded-full surface-subtle hairline-border text-xs font-semibold text-indigo-600 hover:border-indigo-500 flex items-center gap-1.5 shrink-0">
            <i data-lucide="volume-2" class="w-3.5 h-3.5"></i> Nghe mẫu
          </button>
        </div>

        <div id="yt-karaoke-box" class="p-4 sm:p-5 rounded-2xl surface-subtle hairline-border leading-relaxed flex flex-wrap items-end gap-y-2">
          ${buildKaraokeTokensHtml(slots)}
        </div>

        <div class="rounded-2xl border border-[var(--border-glass)] bg-slate-950 p-3.5 space-y-2">
          <div class="flex items-center justify-between text-xs text-white/80">
            <span class="font-semibold flex items-center gap-2">
              <span id="yt-rec-dot" class="w-2.5 h-2.5 rounded-full bg-slate-400"></span>
              <span id="yt-rec-status">Nhấn "Bắt đầu nói" để chấm phát âm từng từ</span>
            </span>
            <span id="yt-live-heard-pill" class="font-mono text-[11px] text-emerald-300 truncate max-w-[200px]"></span>
          </div>
          <canvas id="yt-waveform-canvas" height="64" class="w-full h-[64px] rounded-xl bg-black/40"></canvas>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button id="yt-rec-toggle-btn" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm flex items-center gap-2">
            <i data-lucide="mic" class="w-4 h-4"></i>
            <span>Bắt đầu nhại giọng</span>
          </button>
          <button id="yt-eval-shadow-btn" class="px-4 py-2.5 rounded-full surface-subtle hairline-border hover:border-carbon text-xs font-bold text-theme-primary">
            Chấm điểm ngay
          </button>
        </div>

        <div id="yt-sidebyside-bar" class="hidden grid grid-cols-1 sm:grid-cols-2 gap-2.5 p-3 rounded-xl surface-subtle border border-emerald-500/30">
          <button id="yt-play-native-cmp" class="px-3.5 py-2 rounded-xl bg-indigo-500/15 border border-indigo-500/35 text-xs font-bold text-indigo-600 flex items-center justify-center gap-1.5">
            <i data-lucide="volume-2" class="w-4 h-4"></i> ▶ Nghe Giọng Bản Ngữ
          </button>
          <button id="yt-play-self-btn" class="px-3.5 py-2 rounded-xl bg-emerald-500/15 border border-emerald-500/35 text-xs font-bold text-emerald-600 flex items-center justify-center gap-1.5">
            <i data-lucide="play" class="w-4 h-4"></i> ▶ Nghe Giọng Của Bạn
          </button>
        </div>

        <div id="yt-shadow-result" class="hidden space-y-2 pt-2 border-t border-[var(--border-glass)]"></div>
      </div>
    `;

    const bindWordTap = () => {
      document.querySelectorAll('#yt-karaoke-box .yt-karaoke-word').forEach((el) => {
        el.addEventListener('click', () => {
          const w = el.dataset.word;
          if (w) window.OmniTTS?.playWordAccent?.(w, 'US', false);
        });
      });
    };
    bindWordTap();

    fetchBatchIpa(slots.map((sl) => sl.clean)).then((ipaMap) => {
      const box = document.getElementById('yt-karaoke-box');
      if (box && currentLesson?.sentences?.[currentSentenceIdx]?.text === s.text) {
        box.innerHTML = buildKaraokeTokensHtml(slots, ipaMap);
        bindWordTap();
      }
    });

    document.getElementById('yt-shadow-native-btn')?.addEventListener('click', () => playCurrentSegment());
    document.getElementById('yt-play-native-cmp')?.addEventListener('click', () => playCurrentSegment());
    document.getElementById('yt-rec-toggle-btn')?.addEventListener('click', toggleShadowRecording);
    document.getElementById('yt-eval-shadow-btn')?.addEventListener('click', () => evaluateShadowing(s.text));
    document.getElementById('yt-play-self-btn')?.addEventListener('click', () => {
      if (recordedBlobUrl) {
        new Audio(recordedBlobUrl).play().catch(() => {});
      }
    });

    renderLucide();
  }

  async function toggleShadowRecording() {
    const btn = document.getElementById('yt-rec-toggle-btn');
    const dot = document.getElementById('yt-rec-dot');
    const status = document.getElementById('yt-rec-status');
    const heardPill = document.getElementById('yt-live-heard-pill');

    if (isRecording) {
      stopRecordingResources();
      isRecording = false;
      if (btn) btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Bắt đầu nhại giọng</span>';
      if (dot) dot.className = 'w-2.5 h-2.5 rounded-full bg-emerald-400';
      if (status) status.textContent = 'Đã thu xong! Đang đối chiếu độ chính xác...';
      renderLucide();
      const targetText = currentLesson?.sentences?.[currentSentenceIdx]?.text || '';
      if (lastShadowSpoken.trim()) evaluateShadowing(targetText);
      return;
    }

    try {
      lastShadowSpoken = '';
      if (heardPill) heardPill.textContent = '';
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recordedChunks = [];
      mediaRecorder = new MediaRecorder(mediaStream);
      mediaRecorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) recordedChunks.push(ev.data);
      };
      mediaRecorder.onstop = () => {
        if (recordedChunks.length) {
          const blob = new Blob(recordedChunks, { type: 'audio/webm' });
          if (recordedBlobUrl) URL.revokeObjectURL(recordedBlobUrl);
          recordedBlobUrl = URL.createObjectURL(blob);
          const bar = document.getElementById('yt-sidebyside-bar');
          if (bar) {
            bar.classList.remove('hidden');
            bar.classList.add('grid');
          }
        }
      };
      mediaRecorder.start();

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const actx = new AudioCtx();
      const src = actx.createMediaStreamSource(mediaStream);
      analyser = actx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      drawWaveform();

      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SpeechRec) {
        speechRec = new SpeechRec();
        speechRec.lang = 'en-US';
        speechRec.interimResults = true;
        speechRec.continuous = true;
        speechRec.onresult = (event) => {
          let full = '';
          for (let i = 0; i < event.results.length; i++) {
            full += event.results[i][0].transcript + ' ';
          }
          lastShadowSpoken = full.trim();
          const pill = document.getElementById('yt-live-heard-pill');
          if (pill) pill.textContent = lastShadowSpoken ? `"${lastShadowSpoken}"` : '';
        };
        try { speechRec.start(); } catch (_) {}
      }

      isRecording = true;
      if (btn) btn.innerHTML = '<i data-lucide="square" class="w-4 h-4"></i><span>Dừng thu âm</span>';
      if (dot) dot.className = 'w-2.5 h-2.5 rounded-full bg-rose-500 animate-ping';
      if (status) status.textContent = 'Đang ghi âm & phân tích phát âm trực tiếp...';
      renderLucide();
    } catch (_) {
      toast('Không truy cập được Micro — hãy kiểm tra quyền Micro trên trình duyệt.', 'warning');
    }
  }

  function drawWaveform() {
    const canvas = document.getElementById('yt-waveform-canvas');
    if (!canvas || !analyser) return;
    const ctx = canvas.getContext('2d');
    const bufferLen = analyser.frequencyBinCount;
    const data = new Uint8Array(bufferLen);

    function frame() {
      if (!analyser) return;
      waveAnimId = requestAnimationFrame(frame);
      analyser.getByteTimeDomainData(data);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.lineWidth = 2.2;
      ctx.strokeStyle = '#10B981';
      ctx.beginPath();
      const sliceWidth = canvas.width / bufferLen;
      let x = 0;
      for (let i = 0; i < bufferLen; i++) {
        const v = data[i] / 128.0;
        const y = (v * canvas.height) / 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        x += sliceWidth;
      }
      ctx.lineTo(canvas.width, canvas.height / 2);
      ctx.stroke();
    }
    frame();
  }

  function levenshtein(a, b) {
    const dp = Array.from({ length: a.length + 1 }, () => Array(b.length + 1).fill(0));
    for (let i = 0; i <= a.length; i++) dp[i][0] = i;
    for (let j = 0; j <= b.length; j++) dp[0][j] = j;
    for (let i = 1; i <= a.length; i++) {
      for (let j = 1; j <= b.length; j++) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost);
      }
    }
    return dp[a.length][b.length];
  }

  function evaluateShadowing(expectedText) {
    const spoken = lastShadowSpoken || '';
    const slots = wordTimingSlots.length ? wordTimingSlots : buildWordTimingSlots({ text: expectedText });
    const spkWords = spoken.trim().split(/\s+/).map(normalizeWord).filter(Boolean);

    let totalPts = 0;
    const clsMap = {};
    slots.forEach((sl, idx) => {
      const target = normalizeWord(sl.raw);
      let bestSim = 0;
      spkWords.forEach((sw) => {
        if (!target || !sw) return;
        const dist = levenshtein(target, sw);
        const sim = 1 - dist / Math.max(target.length, sw.length);
        if (sim > bestSim) bestSim = sim;
      });
      if (bestSim >= 0.85) {
        clsMap[idx] = 'shadow-match';
        totalPts += 1;
      } else if (bestSim >= 0.55) {
        clsMap[idx] = 'shadow-close';
        totalPts += 0.6;
      } else {
        clsMap[idx] = 'shadow-miss';
      }
    });

    const score = slots.length ? Math.round((totalPts / slots.length) * 100) : 0;
    sentenceScores[currentSentenceIdx] = score;
    window.OmniSFX.play(score >= 75 ? 'success' : 'thud');
    renderSentenceNavigator();

    const ringVal = document.getElementById('yt-shadow-ring-val');
    const ringArc = document.getElementById('yt-shadow-ring-arc');
    if (ringVal) ringVal.textContent = `${score}%`;
    if (ringArc) {
      const c = 2 * Math.PI * 24;
      ringArc.setAttribute('stroke-dashoffset', (c - (score / 100) * c).toFixed(1));
      ringArc.setAttribute('stroke', score >= 80 ? '#10B981' : score >= 55 ? '#F59E0B' : '#F43F5E');
    }

    const karaokeBox = document.getElementById('yt-karaoke-box');
    const cachedMap = {};
    slots.forEach((sl) => { cachedMap[sl.clean] = ipaWordCache.get(sl.clean) || ''; });
    if (karaokeBox) {
      karaokeBox.innerHTML = buildKaraokeTokensHtml(slots, cachedMap, clsMap);
      karaokeBox.querySelectorAll('.yt-karaoke-word').forEach((el) => {
        el.addEventListener('click', () => {
          const w = el.dataset.word;
          if (w) window.OmniTTS?.playWordAccent?.(w, 'US', false);
        });
      });
    }

    const resBox = document.getElementById('yt-shadow-result');
    if (resBox) {
      resBox.classList.remove('hidden');
      resBox.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-bold text-theme-secondary">Độ khớp phát âm:</span>
          <span class="font-mono text-base font-extrabold ${score >= 75 ? 'text-emerald-600' : 'text-amber-600'}">${score}%</span>
        </div>
        <div class="flex flex-wrap gap-3 text-[11px] text-theme-muted">
          <span class="text-emerald-600">● Xanh ngọc: Chuẩn xác</span>
          <span class="text-amber-600">● Vàng: Gần đúng</span>
          <span class="text-rose-600">● Đỏ: Chạm từ để nghe lại Oxford</span>
        </div>
      `;
    }
  }

  async function finishLesson() {
    if (!currentLesson) return;
    const vals = Object.values(sentenceScores);
    const avg = vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 70;
    const vid = currentLesson.video_id || currentLesson.id;
    try {
      const payload = {
        mode: currentMode || 'dictation',
        score: avg,
        last_sentence_idx: currentSentenceIdx,
      };
      try {
        await window.OmniAPI.post(`/api/youtube/lesson/${encodeURIComponent(vid)}/score`, payload);
      } catch (_) {
        await window.OmniAPI.post(`/api/youtube/lessons/${currentLesson.id}/score`, payload);
      }
      window.OmniVault?.saveProgressLocal?.('video', String(vid), 1, avg, { mode: currentMode || 'dictation' });
      window.OmniSFX.play('levelup');
      if (avg >= 80) confetti();
      toast(`Đã lưu điểm ${currentMode === 'shadowing' ? 'AI Shadowing' : 'Dictation'}: ${avg}%!`, 'success');
      renderYouTubeStudio();
      renderYouTubeStudio();
    } catch (err) {
      toast(`Lỗi lưu điểm YouTube: ${err.message}`, 'error');
    }
  }

  async function importAndOpenUrl(rawUrl) {
    if (!rawUrl) return;
    toast('Đang nhập video YouTube từ chia sẻ...', 'info');
    try {
      const res = await window.OmniAPI.post('/api/youtube/import', { url: rawUrl, tag: '#daily' });
      const vid = res.video_id || res.lesson?.video_id || res.video?.video_id || res.items?.[0]?.video_id;
      window.OmniSFX?.play('success');
      if (vid) {
        toast('Đã nhập video YouTube thành công! Đang mở bài học...', 'success');
        await openModeSelector(String(vid));
      } else {
        toast(`Đã nhập ${res.imported_count || res.count || 1} video!`, 'success');
        await renderYouTubeStudio();
      }
    } catch (err) {
      toast(`Lỗi nhập video chia sẻ: ${err.message}`, 'error');
    }
  }

  function stopRecordingResources() {
    if (waveAnimId) { cancelAnimationFrame(waveAnimId); waveAnimId = null; }
    analyser = null;
    if (speechRec) { try { speechRec.stop(); } catch (_) {} speechRec = null; }
    if (mediaRecorder && mediaRecorder.state !== 'inactive') { try { mediaRecorder.stop(); } catch (_) {} }
    if (mediaStream) { mediaStream.getTracks().forEach((t) => t.stop()); mediaStream = null; }
  }

  function cleanupPlayer() {
    if (segmentTimer) { clearInterval(segmentTimer); segmentTimer = null; }
    if (karaokeRafId) { cancelAnimationFrame(karaokeRafId); karaokeRafId = null; }
    if (ytPlayer && typeof ytPlayer.destroy === 'function') { try { ytPlayer.destroy(); } catch (_) {} }
    ytPlayer = null;
    stopRecordingResources();
    isRecording = false;
  }

  function leaveStudio() {
    studioRevision++;
    gridRevision++;
    cleanupPlayer();
    currentLesson = null;
  }

  window.OmniYouTube = {
    renderYouTubeStudio,
    openModeSelector,
    importAndOpenUrl,
    playSegment,
    closeModal: renderYouTubeStudio,
    leaveStudio,
    finishLesson,
  };
})();
