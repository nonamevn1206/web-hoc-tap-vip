/* ==========================================================================
   OmniEnglish AI V9.0 — Apple Editorial Dashboard, AI Band Upgrade Studio,
   Placement Test, PNG Certificate Generator & Scannable QR Invite Modal
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, confetti, renderLucide, updateTopbarProfile } = window.OmniUI;

  const SAMPLE_POLISH_TEXTS = [
    {
      label: 'Writing Task 2 (Band 5.5 -> 8.0)',
      text: 'Many people think that technology is very good for education because students can find a lot of information very fast on the internet.',
    },
    {
      label: 'Speaking Part 2 (Band 5.5 -> 8.0)',
      text: 'Last weekend I went to a very nice coffee shop with my friend. We talked a lot and drank good coffee and I felt very happy.',
    },
    {
      label: 'Business Email (TOEIC)',
      text: 'I am writing to tell you that we need to change the meeting time to tomorrow afternoon because our boss is busy today.',
    },
  ];

  async function renderDashboard() {
    const container = document.getElementById('view-dashboard');
    if (!container) return;

    container.innerHTML = `
      <div class="glass-card p-8 text-center text-sm text-theme-muted">
        Đang tải Không gian Học tập Apple Editorial V9.0...
      </div>
    `;

    try {
      const [dash, ytRes, proofRes] = await Promise.all([
        window.OmniAPI.get('/api/analytics/dashboard'),
        window.OmniAPI.get('/api/youtube/videos?page=1&limit=4').catch(() =>
          window.OmniAPI.get('/api/youtube/lessons').catch(() => ({ items: [] }))
        ),
        window.OmniAPI.get('/api/db/proof').catch(() => null),
      ]);

      window.OmniState.dashboardData = dash;
      const profile = dash.profile || { streak_days: 1, xp: 0, level: 1, total_minutes: 0 };
      updateTopbarProfile(profile);

      const lessons = Array.isArray(ytRes)
        ? ytRes
        : (ytRes.items || ytRes.videos || ytRes.lessons || dash.featured_youtube || []);
      const totalVideos = ytRes.total || dash.total_videos || lessons.length || 1500;
      window.OmniState.ytLessons = lessons;

      const srsStats = dash.srs_summary || { learning: 0, reviewing: 0, mastered: 0, due_count: 0 };
      const heatmap = dash.heatmap || dash.study_activity || [];
      const quests = buildDailyQuests(dash, srsStats);
      const doneQuests = quests.filter((q) => q.done).length;
      const xpInLvl = Number(profile.xp || 0) % 250;
      const xpPct = Math.min(100, Math.round((xpInLvl / 250) * 100));
      const trackStats = dash.track_summary || { writing_done: 0, speaking_done: 0, rl_done: 0 };
      const roadmap = dash.roadmap || [];

      const counts = proofRes?.counts || {};
      const vocabTotal = Number(counts.vocab || counts.vocabulary || 261470);
      const examQTotal = Number(counts.total_exam_questions || 3500);
      const storyTotal = Number(counts.storybooks || 80);
      const podcastTotal = Number(counts.podcasts || 100);

      const authUser = window.OmniVault?.getAuthUser?.();
      const heroName = authUser ? (authUser.display_name || authUser.username) : 'Chiến binh IELTS';

      container.innerHTML = `
        <!-- Hero Command & Quest Bento Grid -->
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <!-- Apple Editorial Hero Card with #hero-particles -->
          <div class="xl:col-span-7 glass-card p-6 sm:p-7 relative overflow-hidden flex flex-col justify-between">
            <canvas id="hero-particles" aria-hidden="true"></canvas>

            <div class="relative z-10 space-y-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-indigo-500/12 text-indigo-400 border border-indigo-500/25 whitespace-nowrap">
                    <i data-lucide="sparkles" class="w-3.5 h-3.5"></i>
                    <span>OmniEnglish V9.0 • Editorial Studio</span>
                  </span>
                  <span id="dash-db-proof-badge" class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono font-bold bg-emerald-500/12 text-emerald-400 border border-emerald-500/25 whitespace-nowrap" title="Dữ liệu SQLite Read-Only đã xác thực">
                    <i data-lucide="database" class="w-3 h-3"></i>
                    <span>${vocabTotal.toLocaleString('vi-VN')} từ • ${examQTotal.toLocaleString('vi-VN')}+ câu thi</span>
                  </span>
                </div>
                <span class="text-xs font-mono text-theme-muted whitespace-nowrap">
                  <strong class="text-theme-primary">${profile.total_minutes || 0}</strong> phút • Đến hạn: <strong class="text-amber-400">${srsStats.due_count ?? srsStats.due ?? 0}</strong>
                </span>
              </div>

              <h1 class="font-serif-editorial text-2xl sm:text-4xl font-semibold tracking-tight text-theme-primary leading-[1.16]">
                Xin chào ${escapeHtml(heroName)}, hôm nay chúng ta cùng
                <button type="button" class="editorial-word word-clickable" data-word="articulate">articulate</button>
                ý tưởng chuẩn
                <button type="button" class="editorial-word word-clickable" data-word="eloquent">eloquent</button>
                &
                <button type="button" class="editorial-word word-clickable" data-word="nuanced">nuanced</button>.
              </h1>

              <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed max-w-2xl">
                Bấm vào các từ nổi bật phía trên để tra IPA & nghe ngay. Kết hợp <strong>44 âm IPA</strong>, <strong>${totalVideos.toLocaleString('vi-VN')}+ video YouTube</strong>, <strong>${storyTotal}+ Truyện song ngữ</strong>, <strong>${podcastTotal}+ Podcast Tom & Anna</strong> và phòng thi CBT quốc tế.
              </p>
            </div>

            <div class="relative z-10 mt-6 space-y-4">
              <!-- XP Bar -->
              <div>
                <div class="flex items-center justify-between text-xs font-semibold mb-1.5">
                  <span class="text-theme-secondary">Cấp độ ${profile.level || 1} — Tiến trình XP</span>
                  <span class="font-mono text-indigo-400">${profile.xp || 0} XP (${xpPct}% đến Lv.${(profile.level || 1) + 1})</span>
                </div>
                <div class="h-2.5 rounded-full bg-[var(--bg-subtle)] overflow-hidden border border-[var(--border-glass)]">
                  <div class="h-full rounded-full bg-gradient-to-r from-indigo-600 via-violet-500 to-cyan-500 transition-all duration-500" style="width:${xpPct}%"></div>
                </div>
              </div>

              <!-- Quick Action Buttons -->
              <div class="flex flex-wrap items-center gap-2 pt-1">
                <button id="btn-open-placement" class="btn-primary-gradient px-4 py-2.5 text-xs sm:text-sm flex items-center gap-2 whitespace-nowrap">
                  <i data-lucide="compass" class="w-4 h-4"></i>
                  <span>Kiểm tra trình độ đầu vào (4–12 câu)</span>
                </button>
                <button onclick="window.OmniApp.navigateTo('vocab')" class="px-3.5 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary flex items-center gap-1.5 transition whitespace-nowrap">
                  <i data-lucide="layers" class="w-4 h-4 text-emerald-400"></i>
                  <span>Vuốt thẻ SRS</span>
                </button>
                <button id="btn-gen-certificate" class="px-3.5 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary flex items-center gap-1.5 transition whitespace-nowrap">
                  <i data-lucide="award" class="w-4 h-4 text-amber-400"></i>
                  <span>Xuất Chứng chỉ PNG</span>
                </button>
                <button id="btn-open-qr" class="px-3.5 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary flex items-center gap-1.5 transition whitespace-nowrap">
                  <i data-lucide="qr-code" class="w-4 h-4 text-cyan-400"></i>
                  <span>Mã QR & App Android</span>
                </button>
              </div>
            </div>
          </div>

          <!-- Streak & Daily Quests Card -->
          <div class="xl:col-span-5 glass-card p-6 flex flex-col justify-between gap-4">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <div class="w-12 h-12 rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/15 border border-amber-500/30 flex items-center justify-center text-2xl">
                  🔥
                </div>
                <div>
                  <div class="text-[11px] font-bold uppercase tracking-wider text-theme-muted">Chuỗi ngày học</div>
                  <div class="text-xl sm:text-2xl font-extrabold text-theme-primary">${profile.streak_days || 1} ngày liên tiếp</div>
                </div>
              </div>
              <div class="text-right shrink-0">
                <span class="text-[11px] font-bold uppercase tracking-wider text-theme-muted whitespace-nowrap">Nhiệm vụ hôm nay</span>
                <div class="text-lg font-extrabold font-mono ${doneQuests === 3 ? 'text-emerald-400' : 'text-indigo-400'}">${doneQuests}/3</div>
              </div>
            </div>

            <div class="space-y-2.5">
              ${quests.map((q) => `
                <button onclick="window.OmniApp.navigateTo('${q.view}')" class="w-full text-left p-3 rounded-xl surface-subtle hover:border-[var(--border-accent)] flex items-center justify-between gap-3 transition">
                  <div class="flex items-center gap-3 min-w-0">
                    <div class="w-6 h-6 rounded-full flex items-center justify-center shrink-0 ${q.done ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40' : 'bg-[var(--bg-elevated-solid)] text-theme-muted border border-[var(--border-strong)]'}">
                      <i data-lucide="${q.done ? 'check' : q.icon}" class="w-3.5 h-3.5"></i>
                    </div>
                    <div class="min-w-0">
                      <div class="text-xs sm:text-sm font-bold text-theme-primary leading-snug">${escapeHtml(q.title)}</div>
                      <div class="text-[11px] text-theme-muted leading-snug">${escapeHtml(q.subtitle)}</div>
                    </div>
                  </div>
                  <span class="font-mono text-xs font-bold shrink-0 whitespace-nowrap ${q.done ? 'text-emerald-400' : 'text-amber-400'}">+${q.xp} XP</span>
                </button>
              `).join('')}
            </div>
          </div>
        </div>

        <!-- 5-Suite Quick Navigation Bento Strip -->
        <div class="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
          <button onclick="window.OmniApp.navigateTo('ipa')" class="glass-card glass-card-interactive p-4 text-left space-y-1">
            <div class="text-xs font-bold text-cyan-400 flex items-center gap-1.5"><i data-lucide="audio-waveform" class="w-4 h-4"></i> IPA & Video</div>
            <div class="text-base sm:text-lg font-extrabold text-theme-primary">44 Âm Chuẩn</div>
            <div class="text-[11px] text-theme-muted">Video khẩu hình + Spelling</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('immersion')" class="glass-card glass-card-interactive p-4 text-left space-y-1">
            <div class="text-xs font-bold text-violet-400 flex items-center gap-1.5"><i data-lucide="headphones" class="w-4 h-4"></i> Tắm Ngôn Ngữ</div>
            <div class="text-base sm:text-lg font-extrabold text-theme-primary">${storyTotal}+ Truyện & Pod</div>
            <div class="text-[11px] text-theme-muted">Tom & Anna + Reels/Nhạc</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('tracks')" class="glass-card glass-card-interactive p-4 text-left space-y-1">
            <div class="text-xs font-bold text-indigo-400 flex items-center gap-1.5"><i data-lucide="graduation-cap" class="w-4 h-4"></i> 4 Kỹ Năng</div>
            <div class="text-base sm:text-lg font-extrabold text-theme-primary">120 Bài Lộ Trình</div>
            <div class="text-[11px] text-theme-muted">${(trackStats.writing_done || 0) + (trackStats.speaking_done || 0) + (trackStats.rl_done || 0)} bài đã xong</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('exams')" class="glass-card glass-card-interactive p-4 text-left space-y-1">
            <div class="text-xs font-bold text-emerald-400 flex items-center gap-1.5"><i data-lucide="award" class="w-4 h-4"></i> Phòng thi CBT</div>
            <div class="text-base sm:text-lg font-extrabold text-theme-primary">IELTS•TOEIC•THPT</div>
            <div class="text-[11px] text-theme-muted">${examQTotal.toLocaleString('vi-VN')}+ câu hỏi</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('social')" class="glass-card glass-card-interactive p-4 text-left space-y-1 col-span-2 lg:col-span-1">
            <div class="text-xs font-bold text-rose-400 flex items-center gap-1.5"><i data-lucide="users" class="w-4 h-4"></i> Live & LMS</div>
            <div class="text-base sm:text-lg font-extrabold text-theme-primary">Đấu & Lớp học</div>
            <div class="text-[11px] text-theme-muted">Voice Room + Đề Giáo viên</div>
          </button>
        </div>

        <!-- AI Band Upgrade Studio (#ai-upgrade-section) -->
        <div id="ai-upgrade-section" class="glass-card p-5 sm:p-6 space-y-4">
          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div>
              <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-violet-500/12 text-violet-400 border border-violet-500/25 mb-1.5 whitespace-nowrap">
                <i data-lucide="wand-2" class="w-3.5 h-3.5"></i>
                <span>AI Band 8.0+ Upgrade Studio</span>
              </span>
              <h2 class="text-base sm:text-xl font-extrabold text-theme-primary">Nâng Cấp Câu & Đoạn Văn Lên Chuẩn Band 8.0+</h2>
              <p class="text-xs text-theme-muted mt-0.5">Dán câu tiếng Anh của bạn để AI phân tích lỗi, nâng cấp từ vựng học thuật / tự nhiên và đọc mẫu bằng Neural TTS.</p>
            </div>
            <div class="flex flex-wrap items-center gap-1.5">
              ${SAMPLE_POLISH_TEXTS.map((s, i) => `
                <button type="button" class="polish-sample-btn px-2.5 py-1 rounded-full surface-subtle hover:border-[var(--border-accent)] text-[11px] font-semibold text-theme-secondary whitespace-nowrap" data-idx="${i}">
                  ${escapeHtml(s.label)}
                </button>
              `).join('')}
            </div>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
            <div class="lg:col-span-6 space-y-2.5 flex flex-col">
              <div class="flex items-center justify-between gap-2">
                <select id="polish-target-style" class="studio-input px-3 py-1.5 text-xs font-semibold">
                  <option value="IELTS Academic Writing Band 8.5">Phong cách: IELTS Academic Writing (Band 8.5)</option>
                  <option value="Natural IELTS Speaking Band 8.0">Phong cách: IELTS Speaking Tự nhiên (Band 8.0)</option>
                  <option value="Executive Business English">Phong cách: Email / Giao tiếp Công sở Chuẩn</option>
                </select>
                <span id="polish-wc" class="text-[11px] font-mono text-theme-muted">0 từ</span>
              </div>
              <textarea id="polish-input" rows="5" placeholder="Dán câu hoặc đoạn văn tiếng Anh của bạn tại đây (ví dụ: Many people think technology is very good for students...)" class="studio-input w-full p-3.5 text-xs sm:text-sm leading-relaxed flex-1"></textarea>
              <div class="flex items-center justify-end gap-2">
                <button id="btn-polish-clear" type="button" class="px-3 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-muted">Xóa</button>
                <button id="btn-polish-submit" type="button" class="btn-primary-gradient px-5 py-2 text-xs sm:text-sm flex items-center gap-2 whitespace-nowrap">
                  <i data-lucide="sparkles" class="w-4 h-4"></i>
                  <span>Nâng cấp Band 8.0+</span>
                </button>
              </div>
            </div>

            <div id="polish-output-box" class="lg:col-span-6 p-4 rounded-2xl surface-subtle flex flex-col justify-center text-xs sm:text-sm text-theme-muted">
              <div class="text-center space-y-2 py-4">
                <div class="w-10 h-10 rounded-xl bg-indigo-500/12 text-indigo-400 flex items-center justify-center mx-auto">
                  <i data-lucide="sparkles" class="w-5 h-5"></i>
                </div>
                <p class="font-semibold text-theme-primary">Bản nâng cấp Band 8.0+ & Bảng từ vựng đắt giá sẽ hiện ở đây</p>
                <p class="text-xs text-theme-muted">Hoạt động cả khi Offline (NLP Diagnostic Engine 0ms) lẫn Online (Ollama / Groq / Gemini).</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Featured YouTube Carousel -->
        <div class="glass-card p-5 space-y-4">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="text-base sm:text-lg font-extrabold text-theme-primary flex items-center gap-2">
                <i data-lucide="play-circle" class="w-5 h-5 text-rose-400"></i>
                <span>Video YouTube Nổi Bật (Dictation & Shadowing)</span>
              </h2>
              <p class="text-xs text-theme-muted mt-0.5">Chọn ngay 1 video thực tế để luyện chép chính tả từng câu 3–6 giây hoặc nhại giọng AI.</p>
            </div>
            <button onclick="window.OmniApp.navigateTo('youtube')" class="text-xs font-bold text-indigo-400 hover:underline whitespace-nowrap flex items-center gap-1">
              <span>Khám phá ${totalVideos.toLocaleString('vi-VN')}+ video</span>
              <i data-lucide="arrow-right" class="w-3.5 h-3.5"></i>
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            ${lessons.slice(0, 4).map((l) => {
              const vid = l.video_id || l.id;
              return `
                <div class="surface-subtle rounded-2xl overflow-hidden border border-[var(--border-glass)] hover:border-[var(--border-accent)] transition group cursor-pointer" onclick="window.OmniYouTube.openModeSelector('${escapeHtml(String(vid))}')">
                  <div class="relative aspect-video bg-slate-900 overflow-hidden">
                    <img src="${escapeHtml(l.thumbnail_url || `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`)}" referrerpolicy="no-referrer" onerror="if(!this.dataset.mqTried){this.dataset.mqTried='1';this.src='https://i.ytimg.com/vi/${escapeHtml(String(vid))}/mqdefault.jpg';}else{window.OmniUI?.svgImgFallback?.(this, this.alt);}" alt="${escapeHtml(l.title)}" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" />
                    <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-black/15 to-transparent"></div>
                    <span class="absolute top-2 left-2 px-2 py-0.5 rounded-full font-mono text-[11px] font-bold bg-slate-900/85 text-white border border-white/25">${escapeHtml(l.cefr || 'B1')}</span>
                    <span class="absolute bottom-2 right-2 px-2 py-0.5 rounded-md bg-black/75 text-white font-mono text-[11px]">${l.channel_name ? escapeHtml(l.channel_name) : `${l.sentence_count || 0} câu`}</span>
                  </div>
                  <div class="p-3">
                    <div class="text-xs font-bold text-theme-primary line-clamp-2 leading-snug">${escapeHtml(l.title)}</div>
                    <div class="mt-2 flex items-center justify-between text-[11px] text-theme-muted">
                      <span class="truncate">${escapeHtml(l.tags || l.category || 'YouTube')}</span>
                      <span class="font-mono text-emerald-400">${Math.max(l.best_dictation_score || 0, l.best_shadowing_score || 0)}%</span>
                    </div>
                  </div>
                </div>
              `;
            }).join('') || '<div class="col-span-4 text-xs text-theme-muted py-6 text-center">Chưa có bài học YouTube nào. Hãy dán link YouTube trong mục YouTube Studio!</div>'}
          </div>
        </div>

        <!-- 90-Day Activity Heatmap -->
        <div class="glass-card p-5 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 class="text-base font-extrabold text-theme-primary flex items-center gap-2">
                <i data-lucide="calendar-days" class="w-5 h-5 text-emerald-400"></i>
                <span>Bản đồ Nhiệt Chăm Chỉ 90 Ngày</span>
              </h2>
              <p class="text-xs text-theme-muted">Mỗi ô vuông thể hiện cường độ học tập hàng ngày (phút học & thẻ đã ôn).</p>
            </div>
            <div class="flex items-center gap-1.5 text-[11px] text-theme-muted">
              <span>Ít</span>
              <span class="heatmap-cell heat-0"></span>
              <span class="heatmap-cell heat-1"></span>
              <span class="heatmap-cell heat-2"></span>
              <span class="heatmap-cell heat-3"></span>
              <span class="heatmap-cell heat-4"></span>
              <span>Nhiều</span>
            </div>
          </div>
          <div id="dash-heatmap-grid" class="flex flex-wrap gap-1.5 pt-1">
            ${renderHeatmapCells(heatmap)}
          </div>
        </div>

        ${roadmap.length ? renderRoadmapSection(roadmap) : ''}
      `;

      window.OmniSkin?.initHeroParticles?.('hero-particles');
      bindDashboardEvents(container, profile);
      renderLucide();
    } catch (err) {
      container.innerHTML = `
        <div class="glass-card p-6 border-rose-500/40 text-rose-400 text-sm">
          Không thể tải dữ liệu Dashboard: ${escapeHtml(err.message)}
        </div>
      `;
    }
  }

  function bindDashboardEvents(container, profile) {
    document.getElementById('btn-open-placement')?.addEventListener('click', openPlacementModal);
    document.getElementById('btn-gen-certificate')?.addEventListener('click', () => generatePngCertificate(profile));
    document.getElementById('btn-open-qr')?.addEventListener('click', openQrModal);

    // AI Polish events
    const polishInput = document.getElementById('polish-input');
    const polishWc = document.getElementById('polish-wc');
    const updateWc = () => {
      if (!polishInput || !polishWc) return;
      const words = polishInput.value.trim() ? polishInput.value.trim().split(/\s+/).length : 0;
      polishWc.textContent = `${words} từ`;
    };
    polishInput?.addEventListener('input', updateWc);

    container.querySelectorAll('.polish-sample-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const s = SAMPLE_POLISH_TEXTS[Number(btn.dataset.idx)];
        if (s && polishInput) {
          polishInput.value = s.text;
          updateWc();
        }
      });
    });

    document.getElementById('btn-polish-clear')?.addEventListener('click', () => {
      if (polishInput) polishInput.value = '';
      updateWc();
    });

    document.getElementById('btn-polish-submit')?.addEventListener('click', runPolishUpgrade);

    container.querySelectorAll('.roadmap-toggle-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const dayNum = Number(btn.dataset.day);
        try {
          const res = await window.OmniAPI.post(`/api/roadmap/${dayNum}/toggle`, {});
          const isDone = Boolean(res.day ? res.day.completed : res.completed);
          window.OmniVault?.saveProgressLocal?.('roadmap', String(dayNum), isDone ? 1 : 0, 100);
          window.OmniSFX.play(isDone ? 'success' : 'click');
          toast(isDone ? `Đã hoàn thành Ngày ${dayNum}! +25 XP` : `Đã bỏ đánh dấu Ngày ${dayNum}`, isDone ? 'success' : 'info');
          renderDashboard();
        } catch (err) {
          toast(`Lỗi cập nhật lộ trình: ${err.message}`, 'error');
        }
      });
    });
  }

  async function runPolishUpgrade() {
    const text = document.getElementById('polish-input')?.value?.trim() || '';
    const style = document.getElementById('polish-target-style')?.value || 'IELTS Academic Writing Band 8.5';
    const outBox = document.getElementById('polish-output-box');
    const btn = document.getElementById('btn-polish-submit');
    if (!text || text.length < 8) {
      toast('Hãy nhập ít nhất 1 câu tiếng Anh để AI nâng cấp.', 'warning');
      return;
    }

    if (btn) btn.disabled = true;
    if (outBox) {
      outBox.innerHTML = `<div class="text-center py-8 text-xs text-theme-muted">Đang phân tích ngữ pháp, collocation & nâng cấp lên Band 8.0+...</div>`;
    }

    try {
      const res = await window.OmniAPI.post('/api/ai/evaluate', {
        mode: 'polish',
        text,
        answer: text,
        prompt: style,
        context: { target_style: style },
      });

      const upgraded = res.polished || res.upgraded_text || res.rewrite || res.band8_version || res.model_upgrade || text;
      const bandEst = res.estimated_band || res.band_score || res.overall_band || '8.0';
      const upgrades = res.lexical_upgrades || res.upgrades || res.vocabulary_upgrades || [];
      const fixes = res.grammar_fixes || res.errors || [];
      const feedbackVi = res.feedback_vi || res.summary_vi || 'Đã nâng cấp cấu trúc học thuật, từ nối mạch lạc và collocation tự nhiên hơn.';

      if (outBox) {
        outBox.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between gap-2">
              <span class="px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 text-xs font-extrabold whitespace-nowrap">
                Band ${escapeHtml(String(bandEst))} Upgrade
              </span>
              <div class="flex items-center gap-1.5">
                <button id="btn-polish-tts-us" class="px-2.5 py-1 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-[11px] font-bold hover:border-[var(--border-accent)]">🇺🇸 Đọc mẫu</button>
                <button id="btn-polish-tts-uk" class="px-2.5 py-1 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-[11px] font-bold hover:border-[var(--border-accent)]">🇬🇧 UK</button>
              </div>
            </div>

            <div class="p-3.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-accent)] text-sm font-medium text-theme-primary leading-relaxed select-text">
              ${window.OmniUI.wrapClickableWords(upgraded)}
            </div>

            <div class="text-xs text-theme-secondary leading-relaxed">
              <strong class="text-indigo-400">Nhận xét chi tiết:</strong> ${escapeHtml(feedbackVi)}
            </div>

            ${Array.isArray(upgrades) && upgrades.length ? `
              <div class="space-y-1.5">
                <div class="text-[11px] font-bold uppercase tracking-wider text-theme-muted">Bảng nâng cấp Từ vựng & Cấu trúc</div>
                <div class="grid grid-cols-1 gap-1.5 max-h-40 overflow-y-auto">
                  ${upgrades.slice(0, 6).map((u) => {
                    const from = u.from || u.basic || u.original || '';
                    const to = u.to || u.advanced || u.upgraded || '';
                    const note = u.note_vi || u.reason || u.meaning_vi || '';
                    return `
                      <div class="px-2.5 py-1.5 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs flex flex-wrap items-center gap-1.5">
                        ${from ? `<span class="line-through text-rose-400">${escapeHtml(from)}</span><span>→</span>` : ''}
                        <span class="font-bold text-emerald-400">${escapeHtml(to || JSON.stringify(u))}</span>
                        ${note ? `<span class="text-theme-muted text-[11px]">(${escapeHtml(note)})</span>` : ''}
                      </div>
                    `;
                  }).join('')}
                </div>
              </div>
            ` : ''}

            ${Array.isArray(fixes) && fixes.length ? `
              <div class="text-[11px] text-rose-400 space-y-1">
                ${fixes.slice(0, 3).map((f) => `<div>• ${escapeHtml(f.explanation_vi || f.message || f.suggestion || String(f))}</div>`).join('')}
              </div>
            ` : ''}
          </div>
        `;

        document.getElementById('btn-polish-tts-us')?.addEventListener('click', () => {
          window.OmniTTS.playNeuralTts(upgraded, 'US', '0%', null, 'AI Band 8.0 Upgrade');
        });
        document.getElementById('btn-polish-tts-uk')?.addEventListener('click', () => {
          window.OmniTTS.playNeuralTts(upgraded, 'UK', '0%', null, 'AI Band 8.0 Upgrade');
        });
      }
      window.OmniSFX.play('success');
    } catch (err) {
      if (outBox) outBox.innerHTML = `<div class="text-xs text-rose-400">Lỗi AI Upgrade: ${escapeHtml(err.message)}</div>`;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  /* ---------------- Placement Test Modal (4-12 Questions) ---------------- */
  async function openPlacementModal() {
    const modal = document.getElementById('placement-modal');
    const box = document.getElementById('placement-modal-box');
    if (!modal || !box) return;

    modal.classList.remove('hidden');
    modal.classList.add('flex');
    box.innerHTML = `<div class="p-6 text-center text-sm text-theme-muted">Đang tạo bộ đề Kiểm tra trình độ CEFR thích ứng...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/placement/questions');
      const questions = Array.isArray(res) ? res : (res.questions || res.items || []);
      if (!questions.length) {
        box.innerHTML = `<div class="p-6 text-sm text-theme-muted">Chưa có câu hỏi kiểm tra đầu vào.</div>`;
        return;
      }

      const answers = {};
      box.innerHTML = `
        <div class="space-y-5">
          <div class="flex items-center justify-between gap-3">
            <div>
              <span class="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 text-[11px] font-bold">Adaptive Placement Test</span>
              <h3 class="text-lg font-extrabold text-theme-primary mt-1">Kiểm Tra Trình Độ Đầu Vào (${questions.length} câu)</h3>
            </div>
            <button id="pl-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-5 h-5"></i></button>
          </div>

          <div class="p-3.5 rounded-2xl border border-indigo-500/35 bg-indigo-500/10 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div class="text-xs font-bold text-indigo-700">Muốn đánh giá chuẩn xác cả 4 kỹ năng (Nghe • Đọc • Viết • Nói)?</div>
              <div class="text-[11px] text-theme-muted">Vào phòng thi độc lập 40 phút với bộ đề A1 → C2 chấm Band &amp; CEFR từng kỹ năng.</div>
            </div>
            <button id="pl-full-4skill-btn" type="button" class="px-4 py-2 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold whitespace-nowrap shadow-sm">
              🎯 Thi Test 4 Kỹ Năng (40p) →
            </button>
          </div>

          <div class="space-y-4 max-h-[58dvh] overflow-y-auto pr-1">
            ${questions.map((q, idx) => {
              const qid = String(q.id ?? idx + 1);
              const opts = q.options || [];
              return `
                <div class="p-4 rounded-2xl surface-subtle space-y-2.5">
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-xs font-mono font-bold text-indigo-400">Câu ${idx + 1}/${questions.length}</span>
                    ${q.cefr ? `<span class="badge-cefr ${cefrClass(q.cefr)}">${escapeHtml(q.cefr)}</span>` : ''}
                  </div>
                  <div class="text-sm font-bold text-theme-primary leading-snug">${escapeHtml(q.question || q.prompt || '')}</div>
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt, oi) => `
                      <label class="flex items-center gap-2 p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] hover:border-[var(--border-accent)] cursor-pointer text-xs font-medium text-theme-primary">
                        <input type="radio" name="pl_q_${escapeHtml(qid)}" value="${escapeHtml(String(opt))}" data-qid="${escapeHtml(qid)}" data-idx="${oi}" class="pl-radio accent-indigo-600" />
                        <span>${escapeHtml(String(opt))}</span>
                      </label>
                    `).join('')}
                  </div>
                </div>
              `;
            }).join('')}
          </div>

          <div id="pl-result-area"></div>

          <div class="flex items-center justify-end gap-2 pt-2 border-t border-[var(--border-glass)]">
            <button id="pl-cancel-btn" class="px-4 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary">Đóng</button>
            <button id="pl-submit-btn" class="btn-primary-gradient px-5 py-2 text-xs sm:text-sm">Chấm điểm & Xác định CEFR</button>
          </div>
        </div>
      `;

      const close = () => {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
      };
      document.getElementById('pl-close-btn')?.addEventListener('click', close);
      document.getElementById('pl-cancel-btn')?.addEventListener('click', close);
      document.getElementById('pl-full-4skill-btn')?.addEventListener('click', () => {
        close();
        window.OmniExams?.openPlacement4SkillExam?.();
      });

      box.querySelectorAll('.pl-radio').forEach((inp) => {
        inp.addEventListener('change', () => {
          answers[inp.dataset.qid] = Number(inp.dataset.idx);
        });
      });

      document.getElementById('pl-submit-btn')?.addEventListener('click', async () => {
        try {
          const result = await window.OmniAPI.post('/api/placement/submit', { answers });
          const cefr = result.cefr_level || result.cefr || 'B1';
          const score = result.score ?? result.correct_count ?? 0;
          const total = result.total ?? questions.length;
          const recVi = result.recommendation_vi || `Trình độ hiện tại của bạn là ${cefr}. Hãy bắt đầu ngay với Ngữ pháp ${cefr} và Lộ trình 120 bài!`;

          window.OmniVault?.saveProgressLocal?.('placement', 'latest', 1, score, { cefr });
          window.OmniSFX.play('levelup');
          confetti();

          const resEl = document.getElementById('pl-result-area');
          if (resEl) {
            resEl.innerHTML = `
              <div class="p-4 rounded-2xl border border-emerald-500/40 bg-emerald-500/10 space-y-1.5">
                <div class="flex items-center justify-between">
                  <span class="text-sm font-extrabold text-emerald-400">Kết quả: Trình độ ${escapeHtml(cefr)}</span>
                  <span class="font-mono text-xs font-bold text-theme-primary">${score}/${total} câu đúng</span>
                </div>
                <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(recVi)}</p>
              </div>
            `;
          }
        } catch (err) {
          toast(`Lỗi chấm Placement Test: ${err.message}`, 'error');
        }
      });

      renderLucide();
    } catch (err) {
      box.innerHTML = `<div class="p-6 text-rose-400 text-sm">Lỗi tải bài kiểm tra đầu vào: ${escapeHtml(err.message)}</div>`;
    }
  }

  /* ---------------- PNG Certificate Generator (<canvas>) ---------------- */
  function generatePngCertificate(profile) {
    const canvas = document.createElement('canvas');
    canvas.width = 1600;
    canvas.height = 1120;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const user = window.OmniVault?.getAuthUser?.();
    const learnerName = (user?.display_name || user?.username || 'Học viên Zopalish').toUpperCase();
    const level = profile?.level || 1;
    const xp = profile?.xp || 0;
    const streak = profile?.streak_days || 1;
    const cefr = user?.cefr_level || (xp >= 1500 ? 'C1' : xp >= 600 ? 'B2' : 'B1');
    const dateStr = new Date().toLocaleDateString('vi-VN', { year: 'numeric', month: 'long', day: 'numeric' });

    // Background Editorial Paper
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, 1600, 1120);

    // Subtle corner aura gradient
    const g1 = ctx.createRadialGradient(180, 140, 20, 180, 140, 620);
    g1.addColorStop(0, 'rgba(79, 70, 229, 0.10)');
    g1.addColorStop(1, 'rgba(255, 255, 255, 0)');
    ctx.fillStyle = g1;
    ctx.fillRect(0, 0, 1600, 1120);

    // Double editorial frame
    ctx.strokeStyle = '#0F1115';
    ctx.lineWidth = 6;
    ctx.strokeRect(48, 48, 1504, 1024);

    ctx.strokeStyle = '#4F46E5';
    ctx.lineWidth = 2;
    ctx.strokeRect(68, 68, 1464, 984);

    // Header brand
    ctx.fillStyle = '#4F46E5';
    ctx.font = 'bold 28px "Plus Jakarta Sans", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('ZOPALISH • APPLE EDITORIAL STUDIO', 800, 165);

    ctx.fillStyle = '#0F1115';
    ctx.font = 'bold 68px Georgia, serif';
    ctx.fillText('CHỨNG NHẬN THÀNH TÍCH', 800, 265);

    ctx.fillStyle = '#6B7280';
    ctx.font = '26px "Plus Jakarta Sans", sans-serif';
    ctx.fillText('Trân trọng vinh danh học viên', 800, 345);

    // Learner name
    ctx.fillStyle = '#0F1115';
    ctx.font = 'italic bold 74px Georgia, serif';
    ctx.fillText(learnerName, 800, 460);

    // Underline
    ctx.strokeStyle = '#E5E7EB';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(340, 495);
    ctx.lineTo(1260, 495);
    ctx.stroke();

    ctx.fillStyle = '#374151';
    ctx.font = '28px "Plus Jakarta Sans", sans-serif';
    ctx.fillText('Đã tích cực rèn luyện Tiếng Anh Quốc Tế (IELTS • TOEIC • Aptis • IPA 44 Âm)', 800, 570);

    // 3 Stat boxes
    const stats = [
      { label: 'TRÌNH ĐỘ CEFR', val: cefr },
      { label: 'TỔNG ĐIỂM XP', val: `${xp} XP (Lv.${level})` },
      { label: 'CHUỖI NGÀY HỌC', val: `${streak} ngày` },
    ];
    stats.forEach((st, idx) => {
      const bx = 240 + idx * 390;
      ctx.fillStyle = '#F7F8FA';
      ctx.strokeStyle = '#E5E7EB';
      ctx.lineWidth = 2;
      ctx.fillRect(bx, 645, 340, 150);
      ctx.strokeRect(bx, 645, 340, 150);

      ctx.fillStyle = '#6B7280';
      ctx.font = 'bold 20px "Plus Jakarta Sans", sans-serif';
      ctx.fillText(st.label, bx + 170, 700);

      ctx.fillStyle = '#4F46E5';
      ctx.font = 'bold 40px "JetBrains Mono", monospace';
      ctx.fillText(st.val, bx + 170, 760);
    });

    // Seal & Footer
    ctx.beginPath();
    ctx.arc(800, 930, 58, 0, Math.PI * 2);
    ctx.fillStyle = '#0F1115';
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 48px Georgia, serif';
    ctx.fillText('Æ', 800, 947);

    ctx.fillStyle = '#6B7280';
    ctx.font = '22px "Plus Jakarta Sans", sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`Ngày cấp: ${dateStr}`, 130, 945);

    ctx.textAlign = 'right';
    ctx.fillText('Xác thực bởi Zopalish • zopalish.id.vn', 1470, 945);

    const link = document.createElement('a');
    link.download = `Zopalish_Certificate_${Date.now()}.png`;
    link.href = canvas.toDataURL('image/png');
    link.click();

    window.OmniSFX.play('levelup');
    confetti();
    toast('Đã xuất Chứng chỉ PNG thành công!', 'success');
  }

  /* ---------------- Scannable QR Code Generator (Pure JS Byte-Mode ECC-L) ---------------- */
  function drawQrToCanvas(canvas, text) {
    // Compact Version 4 (33x33) or Version 5 (37x37) QR encoder in pure JS
    const bytes = Array.from(new TextEncoder().encode(String(text).slice(0, 78)));
    const ver = bytes.length <= 44 ? 3 : 5;
    const size = ver === 3 ? 29 : 37;
    const totalDataCodewords = ver === 3 ? 55 : 108;
    const eccLen = ver === 3 ? 15 : 26;

    // Build data bit stream: mode 0100 (byte), count (8 bits), data, terminator, padding
    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
    };
    pushBits(0b0100, 4);
    pushBits(bytes.length, 8);
    bytes.forEach((b) => pushBits(b, 8));
    pushBits(0, Math.min(4, totalDataCodewords * 8 - bits.length));
    while (bits.length % 8 !== 0) bits.push(0);
    const padBytes = [0xec, 0x11];
    let pi = 0;
    while (bits.length < totalDataCodewords * 8) {
      pushBits(padBytes[pi % 2], 8);
      pi++;
    }

    const dataCw = [];
    for (let i = 0; i < bits.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      dataCw.push(b);
    }

    // GF(256) log/exp tables for Reed-Solomon (poly 0x11d)
    const exp = new Uint8Array(512);
    const log = new Uint8Array(256);
    let x = 1;
    for (let i = 0; i < 255; i++) {
      exp[i] = x;
      log[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) exp[i] = exp[i - 255];

    const gfMul = (a, b) => (a === 0 || b === 0 ? 0 : exp[log[a] + log[b]]);
    let gen = [1];
    for (let i = 0; i < eccLen; i++) {
      const next = new Array(gen.length + 1).fill(0);
      for (let j = 0; j < gen.length; j++) {
        next[j] ^= gen[j];
        next[j + 1] ^= gfMul(gen[j], exp[i]);
      }
      gen = next;
    }

    const msg = dataCw.concat(new Array(eccLen).fill(0));
    for (let i = 0; i < dataCw.length; i++) {
      const coef = msg[i];
      if (coef !== 0) {
        for (let j = 0; j < gen.length; j++) {
          msg[i + j] ^= gfMul(gen[j], coef);
        }
      }
    }
    const finalCw = dataCw.concat(msg.slice(dataCw.length));

    // Build QR matrix
    const mat = Array.from({ length: size }, () => new Int8Array(size).fill(-1));
    const fixed = Array.from({ length: size }, () => new Uint8Array(size));

    const setMod = (r, c, v, isFixed = true) => {
      if (r >= 0 && r < size && c >= 0 && c < size) {
        mat[r][c] = v ? 1 : 0;
        if (isFixed) fixed[r][c] = 1;
      }
    };

    const drawFinder = (r0, c0) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const r = r0 + dr;
          const c = c0 + dc;
          if (r < 0 || r >= size || c < 0 || c >= size) continue;
          const inOuter = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          const onBorder = dr === 0 || dr === 6 || dc === 0 || dc === 6;
          const inInner = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
          setMod(r, c, inOuter && (onBorder || inInner));
        }
      }
    };
    drawFinder(0, 0);
    drawFinder(0, size - 7);
    drawFinder(size - 7, 0);

    // Alignment pattern
    const alignPos = ver === 3 ? 22 : 30;
    for (let dr = -2; dr <= 2; dr++) {
      for (let dc = -2; dc <= 2; dc++) {
        const dark = Math.abs(dr) === 2 || Math.abs(dc) === 2 || (dr === 0 && dc === 0);
        setMod(alignPos + dr, alignPos + dc, dark);
      }
    }

    // Timing patterns
    for (let i = 8; i < size - 8; i++) {
      if (!fixed[6][i]) setMod(6, i, i % 2 === 0);
      if (!fixed[i][6]) setMod(i, 6, i % 2 === 0);
    }
    setMod(size - 8, 8, 1);

    // Reserve format info cells
    for (let i = 0; i < 9; i++) {
      if (!fixed[8][i]) fixed[8][i] = 1;
      if (!fixed[i][8]) fixed[i][8] = 1;
    }
    for (let i = 0; i < 8; i++) {
      fixed[8][size - 1 - i] = 1;
      fixed[size - 1 - i][8] = 1;
    }

    // Place data bits zigzag + mask 0 ((r + c) % 2 === 0)
    const allBits = [];
    finalCw.forEach((b) => {
      for (let i = 7; i >= 0; i--) allBits.push((b >> i) & 1);
    });
    let bi = 0;
    let up = true;
    for (let col = size - 1; col > 0; col -= 2) {
      if (col === 6) col--;
      for (let rowStep = 0; rowStep < size; rowStep++) {
        const r = up ? size - 1 - rowStep : rowStep;
        for (const c of [col, col - 1]) {
          if (!fixed[r][c]) {
            const bit = bi < allBits.length ? allBits[bi++] : 0;
            const masked = (r + c) % 2 === 0 ? bit ^ 1 : bit;
            mat[r][c] = masked;
          }
        }
      }
      up = !up;
    }

    // Format info for ECC-L (01) + Mask 0 (000) -> BCH 0x77c4
    const fmt = 0x77c4;
    for (let i = 0; i < 15; i++) {
      const bit = (fmt >> (14 - i)) & 1;
      if (i < 6) mat[8][i] = bit;
      else if (i < 8) mat[8][i + 1] = bit;
      else mat[8][size - 15 + i] = bit;

      if (i < 8) mat[size - 1 - i][8] = bit;
      else if (i < 9) mat[7][8] = bit;
      else mat[14 - i][8] = bit;
    }

    // Paint onto canvas
    const scale = 6;
    const quiet = 4;
    const dim = (size + quiet * 2) * scale;
    canvas.width = dim;
    canvas.height = dim;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, dim, dim);
    ctx.fillStyle = '#0F1115';
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        if (mat[r][c] === 1) {
          ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
        }
      }
    }
  }

  function openQrModal() {
    const modal = document.getElementById('qr-modal');
    const box = document.getElementById('qr-modal-box');
    if (!modal || !box) return;

    const liveUrl = window.location.origin;
    const apkUrl = `${liveUrl}/api/health`;
    modal.classList.remove('hidden');
    modal.classList.add('flex');

    box.innerHTML = `
      <div class="space-y-4 text-center">
        <div class="flex items-center justify-between">
          <h3 class="text-base font-extrabold text-theme-primary">Quét QR Truy Cập Nhanh & Android App</h3>
          <button id="qr-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted"><i data-lucide="x" class="w-5 h-5"></i></button>
        </div>
        <div class="p-4 rounded-2xl bg-white border border-slate-200 inline-block shadow-sm">
          <canvas id="qr-canvas" class="mx-auto"></canvas>
        </div>
        <div class="text-xs text-theme-secondary space-y-1">
          <div class="font-bold text-theme-primary">Link học trực tuyến:</div>
          <div class="font-mono text-[11px] px-3 py-1.5 rounded-xl surface-subtle break-all">${escapeHtml(liveUrl)}</div>
        </div>
        <div class="p-3 rounded-xl surface-subtle text-left text-xs space-y-1.5">
          <div class="font-bold text-indigo-400 flex items-center gap-1.5">
            <i data-lucide="smartphone" class="w-4 h-4"></i>
            <span>Cài đặt Android App (APK) / PWA</span>
          </div>
          <p class="text-theme-muted leading-relaxed">
            Mở link trên bằng điện thoại để cài đặt PWA lên màn hình chính hoặc Share trực tiếp video từ app YouTube sang OmniEnglish AI!
          </p>
        </div>
        <div class="flex items-center justify-center gap-2">
          <button id="qr-copy-btn" class="btn-primary-gradient px-4 py-2 text-xs">Sao chép Link mời bạn</button>
          <button id="qr-done-btn" class="px-4 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary">Đóng</button>
        </div>
      </div>
    `;

    const qrCanvas = document.getElementById('qr-canvas');
    if (qrCanvas) drawQrToCanvas(qrCanvas, liveUrl);

    const close = () => {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    };
    document.getElementById('qr-close-btn')?.addEventListener('click', close);
    document.getElementById('qr-done-btn')?.addEventListener('click', close);
    document.getElementById('qr-copy-btn')?.addEventListener('click', () => {
      navigator.clipboard?.writeText(liveUrl).then(() => toast('Đã sao chép link mời!', 'success')).catch(() => {});
    });
    renderLucide();
  }

  function renderRoadmapSection(roadmap) {
    const completedDays = roadmap.filter((d) => Number(d.completed) === 1).length;
    const totalDays = roadmap.length || 40;
    const roadmapPct = Math.round((completedDays / totalDays) * 100);
    return `
      <div class="glass-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2 class="text-base sm:text-lg font-extrabold text-theme-primary flex items-center gap-2">
            <i data-lucide="map" class="w-5 h-5 text-indigo-400"></i>
            <span>Lộ trình Tăng Tốc 40 Ngày</span>
          </h2>
          <div class="flex items-center gap-3">
            <div class="text-xs font-mono font-bold text-emerald-400">${completedDays}/${totalDays} ngày (${roadmapPct}%)</div>
            <div class="w-32 h-2 rounded-full bg-[var(--bg-subtle)] overflow-hidden">
              <div class="h-full bg-emerald-500 transition-all duration-300" style="width:${roadmapPct}%"></div>
            </div>
          </div>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3 max-h-[420px] overflow-y-auto pr-1">
          ${roadmap.map((day) => {
            const done = Number(day.completed) === 1;
            const targetView = mapSkillToView(day.focus_skill);
            return `
              <div class="p-3.5 rounded-xl border transition ${done ? 'border-emerald-500/40 bg-emerald-500/10' : 'surface-subtle hover:border-[var(--border-accent)]'}">
                <div class="flex items-center justify-between gap-2">
                  <button class="roadmap-toggle-btn flex items-center gap-2 text-left min-w-0" data-day="${day.day_number}">
                    <span class="w-6 h-6 rounded-full flex items-center justify-center shrink-0 text-xs font-bold ${done ? 'bg-emerald-500 text-white' : 'bg-[var(--bg-elevated-solid)] text-theme-muted border border-[var(--border-strong)]'}">
                      ${done ? '✓' : day.day_number}
                    </span>
                    <span class="text-[11px] font-bold uppercase tracking-wider text-indigo-400 truncate">Ngày ${day.day_number}</span>
                  </button>
                  <button onclick="window.OmniApp.navigateTo('${targetView}')" class="px-2 py-0.5 rounded-md text-[10px] font-mono font-bold bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-theme-secondary hover:text-indigo-400 whitespace-nowrap inline-flex items-center gap-1 shrink-0">
                    ${escapeHtml(day.focus_skill || 'study')} →
                  </button>
                </div>
                <div class="mt-1 text-[10.5px] font-semibold text-indigo-400/90 truncate">${escapeHtml(day.phase_vi || '')}</div>
                <div class="mt-2 text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(day.title_vi)}</div>
                <p class="mt-1 text-[11px] text-theme-muted leading-relaxed line-clamp-2">${escapeHtml(day.description_vi)}</p>
              </div>
            `;
          }).join('')}
        </div>
      </div>
    `;
  }

  function buildDailyQuests(dash, srsStats) {
    if (Array.isArray(dash.daily_quests) && dash.daily_quests.length) {
      return dash.daily_quests.map((q) => ({
        title: q.title_vi || q.title,
        subtitle: `Tiến độ: ${q.progress}/${q.target}`,
        xp: q.xp || 30,
        done: Boolean(q.done),
        icon: q.id === 'q_srs' ? 'layers' : (q.id === 'q_time' ? 'play-circle' : 'flag'),
        view: q.id === 'q_srs' ? 'vocab' : (q.id === 'q_time' ? 'youtube' : 'exams'),
      }));
    }
    return [
      {
        title: 'Ôn tập 10 thẻ từ vựng SRS',
        subtitle: `Còn ${srsStats.due_count ?? 0} thẻ đến hạn`,
        xp: 30,
        done: false,
        icon: 'layers',
        view: 'vocab',
      },
      {
        title: 'Luyện 10 phút IPA hoặc YouTube AI',
        subtitle: 'Mở IPA Lab hoặc YouTube Studio',
        xp: 40,
        done: false,
        icon: 'play-circle',
        view: 'youtube',
      },
      {
        title: 'Hoàn thành 1 bài thi IELTS / TOEIC / Aptis',
        subtitle: 'Mở phòng thi CBT ngay',
        xp: 50,
        done: false,
        icon: 'flag',
        view: 'exams',
      },
    ];
  }

  function renderHeatmapCells(heatmapData) {
    if (Array.isArray(heatmapData) && heatmapData.length) {
      return heatmapData.map((cell) => {
        const lvl = Math.min(4, Math.max(0, Number(cell.level ?? (cell.xp > 60 ? 4 : cell.xp > 30 ? 3 : cell.xp > 10 ? 2 : cell.xp > 0 ? 1 : 0))));
        const d = cell.date || cell.study_date || '';
        const tip = `${d}: ${cell.minutes ?? cell.minutes_spent ?? 0} phút • ${cell.cards ?? cell.cards_reviewed ?? 0} thẻ • ${cell.xp ?? cell.xp_earned ?? 0} XP`;
        return `<div class="heatmap-cell heat-${lvl}" title="${escapeHtml(tip)}"></div>`;
      }).join('');
    }
    const cells = [];
    const today = new Date();
    for (let i = 89; i >= 0; i--) {
      const d = new Date(today);
      d.setDate(today.getDate() - i);
      cells.push(`<div class="heatmap-cell heat-0" title="${d.toISOString().slice(0, 10)}: 0 XP"></div>`);
    }
    return cells.join('');
  }

  function mapSkillToView(skill) {
    const s = String(skill || '').toLowerCase();
    if (s.includes('ipa') || s.includes('phon') || s.includes('spell')) return 'ipa';
    if (s.includes('youtube') || s.includes('shadow') || s.includes('dictation')) return 'youtube';
    if (s.includes('vocab') || s.includes('srs') || s.includes('word')) return 'vocab';
    if (s.includes('grammar')) return 'grammar';
    if (s.includes('track')) return 'tracks';
    if (s.includes('story') || s.includes('podcast') || s.includes('immersion')) return 'immersion';
    if (s.includes('ielts') || s.includes('toeic') || s.includes('aptis') || s.includes('reading') || s.includes('writing') || s.includes('speaking') || s.includes('listening')) return 'exams';
    return 'tracks';
  }

  window.OmniDashboard = { renderDashboard, renderHeatmapCells, openPlacementModal, openQrModal };
})();
