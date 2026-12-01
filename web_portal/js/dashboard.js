/* ==========================================================================
   OmniEnglish AI — Home Dashboard, Daily Quests, Heatmap & Skill Tracks
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, renderLucide, updateTopbarProfile } = window.OmniUI;

  async function renderDashboard() {
    const container = document.getElementById('view-dashboard');
    if (!container) return;

    container.innerHTML = `
      <div class="glass-card p-8 text-center text-sm text-theme-muted">
        Đang tải bảng điều khiển & lộ trình học tập...
      </div>
    `;

    try {
      const [dash, ytRes] = await Promise.all([
        window.OmniAPI.get('/api/analytics/dashboard'),
        window.OmniAPI.get('/api/youtube/videos?page=1&limit=4').catch(() =>
          window.OmniAPI.get('/api/youtube/lessons').catch(() => ({ items: [] }))
        ),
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

      container.innerHTML = `
        <!-- Hero Command & Quest Bento Grid -->
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <!-- Command Card -->
          <div class="xl:col-span-7 glass-card p-6 relative overflow-hidden flex flex-col justify-between">
            <div class="absolute -right-12 -top-12 w-56 h-56 rounded-full bg-indigo-500/15 blur-3xl pointer-events-none"></div>
            <div>
              <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-indigo-500/15 text-indigo-400 border border-indigo-500/30 whitespace-nowrap">
                  <i data-lucide="sparkles" class="w-3.5 h-3.5"></i>
                  Trung tâm Luyện Thi & Thực Chiến v3
                </span>
                <span class="text-xs font-mono text-theme-muted">
                  Đã học <strong class="text-theme-primary">${profile.total_minutes || 0}</strong> phút • Thẻ đến hạn: <strong class="text-amber-400">${srsStats.due_count ?? srsStats.due ?? 0}</strong>
                </span>
              </div>

              <h1 class="text-2xl sm:text-3xl font-extrabold tracking-tight text-theme-primary leading-tight">
                Chào chiến binh! Sẵn sàng bứt phá Band 7.5+ hôm nay chưa?
              </h1>
              <p class="text-sm text-theme-secondary mt-2 leading-relaxed max-w-2xl">
                Luyện <strong class="text-cyan-400">44 âm IPA & Spelling Bee</strong>, chép chính tả từ <strong class="text-rose-400">${totalVideos.toLocaleString('vi-VN')}+ video YouTube</strong>, học <strong class="text-violet-400">120 bài 4 kỹ năng</strong> và thi thử <strong class="text-emerald-400">IELTS / TOEIC / Aptis</strong>.
              </p>
            </div>

            <div class="mt-6 space-y-4">
              <!-- XP Bar -->
              <div>
                <div class="flex items-center justify-between text-xs font-semibold mb-1.5">
                  <span class="text-theme-secondary">Cấp độ ${profile.level || 1} — Tiến trình XP</span>
                  <span class="font-mono text-indigo-400">${profile.xp || 0} XP (${xpPct}% đến Lv.${(profile.level || 1) + 1})</span>
                </div>
                <div class="h-2.5 rounded-full bg-[var(--bg-subtle)] overflow-hidden border border-[var(--border-glass)]">
                  <div class="h-full rounded-full bg-gradient-to-r from-indigo-500 via-violet-500 to-cyan-400 transition-all duration-500" style="width:${xpPct}%"></div>
                </div>
              </div>

              <!-- Quick Resume CTA Row -->
              <div class="flex flex-wrap items-center gap-2.5 pt-1">
                <button onclick="window.OmniApp.navigateTo('ipa')" class="btn-primary-gradient px-4 py-2.5 text-xs sm:text-sm flex items-center gap-2">
                  <i data-lucide="audio-waveform" class="w-4 h-4"></i>
                  <span>Luyện 44 Âm IPA & Spelling</span>
                </button>
                <button onclick="window.OmniApp.navigateTo('youtube')" class="px-4 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs sm:text-sm font-semibold text-theme-primary flex items-center gap-2 transition">
                  <i data-lucide="play-circle" class="w-4 h-4 text-rose-400"></i>
                  <span>YouTube Studio</span>
                </button>
                <button onclick="window.OmniApp.navigateTo('tracks')" class="px-4 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs sm:text-sm font-semibold text-theme-primary flex items-center gap-2 transition">
                  <i data-lucide="graduation-cap" class="w-4 h-4 text-violet-400"></i>
                  <span>120 Bài 4 Kỹ năng</span>
                </button>
                <button onclick="window.OmniApp.navigateTo('vocab')" class="px-4 py-2.5 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs sm:text-sm font-semibold text-theme-primary flex items-center gap-2 transition">
                  <i data-lucide="layers" class="w-4 h-4 text-emerald-400"></i>
                  <span>Ôn thẻ SRS</span>
                </button>
              </div>
            </div>
          </div>

          <!-- Streak & Daily Quests Card -->
          <div class="xl:col-span-5 glass-card p-6 flex flex-col justify-between gap-4">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <div class="w-12 h-12 rounded-2xl bg-gradient-to-br from-amber-500/25 to-orange-500/20 border border-amber-500/35 flex items-center justify-center text-2xl">
                  🔥
                </div>
                <div>
                  <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Chuỗi ngày học</div>
                  <div class="text-2xl font-extrabold text-theme-primary">${profile.streak_days || 1} ngày liên tiếp</div>
                </div>
              </div>
              <div class="text-right shrink-0">
                <span class="text-xs font-bold uppercase tracking-wider text-theme-muted whitespace-nowrap">Nhiệm vụ hôm nay</span>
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

        <!-- 4-Pillar Quick Progress Strip -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <button onclick="window.OmniApp.navigateTo('ipa')" class="glass-card glass-card-interactive p-4 text-left space-y-1.5">
            <div class="text-xs font-bold text-cyan-400 flex items-center gap-1.5"><i data-lucide="audio-waveform" class="w-4 h-4"></i> IPA & Phonics</div>
            <div class="text-lg font-extrabold text-theme-primary">44 Âm Chuẩn</div>
            <div class="text-[11px] text-theme-muted">Sơ đồ khẩu hình + Spelling Bee</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('tracks')" class="glass-card glass-card-interactive p-4 text-left space-y-1.5">
            <div class="text-xs font-bold text-violet-400 flex items-center gap-1.5"><i data-lucide="graduation-cap" class="w-4 h-4"></i> 4 Kỹ Năng</div>
            <div class="text-lg font-extrabold text-theme-primary">120 Bài Lộ Trình</div>
            <div class="text-[11px] text-theme-muted">40 Writing • 50 Speaking • 30 R&L (${(trackStats.writing_done || 0) + (trackStats.speaking_done || 0) + (trackStats.rl_done || 0)} xong)</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('grammar')" class="glass-card glass-card-interactive p-4 text-left space-y-1.5">
            <div class="text-xs font-bold text-amber-400 flex items-center gap-1.5"><i data-lucide="book-open-check" class="w-4 h-4"></i> Ngữ pháp A1–C2</div>
            <div class="text-lg font-extrabold text-theme-primary">60+ Chuyên Đề</div>
            <div class="text-[11px] text-theme-muted">Công thức, bẫy thi & quiz ngay</div>
          </button>
          <button onclick="window.OmniApp.navigateTo('exams')" class="glass-card glass-card-interactive p-4 text-left space-y-1.5">
            <div class="text-xs font-bold text-emerald-400 flex items-center gap-1.5"><i data-lucide="award" class="w-4 h-4"></i> Phòng thi CBT</div>
            <div class="text-lg font-extrabold text-theme-primary">IELTS • TOEIC • Aptis</div>
            <div class="text-[11px] text-theme-muted">500+ câu hỏi thực chiến & AI Clinic</div>
          </button>
        </div>

        <!-- Featured YouTube Carousel -->
        <div class="glass-card p-5 space-y-4">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="text-base sm:text-lg font-extrabold text-theme-primary flex items-center gap-2">
                <i data-lucide="play-circle" class="w-5 h-5 text-rose-400"></i>
                <span>Video YouTube Nổi Bật (Dictation & Shadowing)</span>
              </h2>
              <p class="text-xs text-theme-muted mt-0.5">Chọn ngay 1 video thực tế để luyện chép chính tả hoặc nhại giọng AI.</p>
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
                    <img src="${escapeHtml(l.thumbnail_url || `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`)}" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src='https://i.ytimg.com/vi/${escapeHtml(String(vid))}/mqdefault.jpg'" alt="${escapeHtml(l.title)}" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" />
                    <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-black/15 to-transparent"></div>
                    <span class="absolute top-2 left-2 px-2 py-0.5 rounded-full font-mono text-[11px] font-bold bg-slate-900/85 text-white border border-white/25 backdrop-blur-sm">${escapeHtml(l.cefr || 'B1')}</span>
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

      container.querySelectorAll('.roadmap-toggle-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const dayNum = Number(btn.dataset.day);
          try {
            const res = await window.OmniAPI.post(`/api/roadmap/${dayNum}/toggle`, {});
            const isDone = Boolean(res.day ? res.day.completed : res.completed);
            window.OmniSFX.play(isDone ? 'success' : 'click');
            toast(isDone ? `Đã hoàn thành Ngày ${dayNum}! +25 XP` : `Đã bỏ đánh dấu Ngày ${dayNum}`, isDone ? 'success' : 'info');
            renderDashboard();
          } catch (err) {
            toast(`Lỗi cập nhật lộ trình: ${err.message}`, 'error');
          }
        });
      });

      renderLucide();
    } catch (err) {
      container.innerHTML = `
        <div class="glass-card p-6 border-rose-500/40 text-rose-400 text-sm">
          Không thể tải dữ liệu Dashboard: ${escapeHtml(err.message)}
        </div>
      `;
    }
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
    if (s.includes('ielts') || s.includes('toeic') || s.includes('aptis') || s.includes('reading') || s.includes('writing') || s.includes('speaking') || s.includes('listening')) return 'exams';
    return 'tracks';
  }

  window.OmniDashboard = { renderDashboard, renderHeatmapCells };
})();
