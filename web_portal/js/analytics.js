/* ==========================================================================
   OmniEnglish AI — Analytics, 90-Day Heatmap, Score Trends & Weak-Topic Drills
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, toast, confetti, renderLucide } = window.OmniUI;

  let ieltsChart = null;
  let toeicChart = null;
  let radarChart = null;

  const DEFAULT_TAGS = [
    { tag: 'T/F/NG Logic', label_vi: 'Bẫy True / False / Not Given', miss_count: 0, total_attempts: 0 },
    { tag: 'Paraphrase', label_vi: 'Nhận diện Paraphrase đồng nghĩa', miss_count: 0, total_attempts: 0 },
    { tag: 'Listening Distractors', label_vi: 'Bẫy tự sửa & Nhiễu thông tin Nghe', miss_count: 0, total_attempts: 0 },
    { tag: 'Tenses', label_vi: 'Thì động từ & Hòa hợp thì', miss_count: 0, total_attempts: 0 },
    { tag: 'Business Vocab', label_vi: 'Từ vựng Thương mại & Công sở TOEIC', miss_count: 0, total_attempts: 0 },
    { tag: 'Reading Inference', label_vi: 'Suy luận ngữ cảnh Đọc hiểu', miss_count: 0, total_attempts: 0 },
  ];

  async function renderAnalyticsView() {
    const container = document.getElementById('view-analytics');
    if (!container) return;

    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tổng hợp biểu đồ điểm số, heatmap 90 ngày & điểm yếu...</div>`;

    try {
      const dash = await window.OmniAPI.get('/api/analytics/dashboard');
      const attempts = dash.exam_attempts || [];
      const weakTopics = (dash.weak_topics && dash.weak_topics.length) ? dash.weak_topics : DEFAULT_TAGS;
      const profile = dash.profile || {};
      const srs = dash.srs_summary || {};
      const heatmap = dash.heatmap || dash.study_activity || [];

      const ieltsAttempts = attempts.filter((a) => a.exam_type === 'IELTS' && a.assessment_status === 'ai_estimate').slice().reverse();
      const toeicAttempts = attempts.filter((a) => a.exam_type === 'TOEIC' && a.max_score > 0 && a.score_raw != null).slice().reverse();

      container.innerHTML = `
        <div class="glass-card p-6 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Phân Tích Tiến Độ & Ôn Tập Điểm Yếu</h1>
              <p class="text-xs sm:text-sm text-theme-muted mt-1">Theo dõi bản đồ nhiệt 90 ngày, xu hướng điểm IELTS / TOEIC / Aptis và luyện lại đúng các bẫy hay sai.</p>
            </div>
            <div class="flex flex-wrap items-center gap-3 text-xs font-mono">
              <div class="px-3 py-2 rounded-xl surface-subtle">Tổng bài thi: <strong class="text-indigo-400">${attempts.length}</strong></div>
              <div class="px-3 py-2 rounded-xl surface-subtle">Thẻ thành thạo: <strong class="text-emerald-400">${srs.mastered || 0}</strong></div>
              <div class="px-3 py-2 rounded-xl surface-subtle">Thời gian học: <strong class="text-cyan-400">${profile.total_minutes || 0} phút</strong></div>
            </div>
          </div>
        </div>

        <!-- 90-Day Study Heatmap -->
        <div class="glass-card p-5 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 class="text-base font-extrabold text-theme-primary flex items-center gap-2">
                <i data-lucide="calendar-days" class="w-5 h-5 text-emerald-400"></i>
                <span>Bản đồ Nhiệt 90 Ngày Học Tập</span>
              </h2>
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
          <div class="flex flex-wrap gap-1.5 pt-1">
            ${window.OmniDashboard?.renderHeatmapCells ? window.OmniDashboard.renderHeatmapCells(heatmap) : ''}
          </div>
        </div>

        <!-- 6-Axis Skill Radar + Score Line Charts -->
        <div class="grid grid-cols-1 xl:grid-cols-3 gap-5">
          <div class="glass-card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h2 class="text-sm sm:text-base font-extrabold text-theme-primary">Radar 6 Trụ Cột Kỹ Năng</h2>
              <span class="text-[11px] font-mono text-indigo-400">0–100%</span>
            </div>
            <div class="h-64">
              <canvas id="analytics-radar-chart"></canvas>
            </div>
          </div>

          <div class="glass-card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h2 class="text-sm sm:text-base font-extrabold text-theme-primary">IELTS · Band viết ước tính</h2>
              <span class="text-[11px] font-mono text-theme-muted">0–9</span>
            </div>
            <div class="h-64">
              <canvas id="analytics-ielts-chart"></canvas>
            </div>
          </div>

          <div class="glass-card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h2 class="text-sm sm:text-base font-extrabold text-theme-primary">TOEIC · Tỷ lệ trả lời đúng</h2>
              <span class="text-[11px] font-mono text-theme-muted">% câu đúng</span>
            </div>
            <div class="h-64">
              <canvas id="analytics-toeic-chart"></canvas>
            </div>
          </div>
        </div>

        <!-- Weak Topics Interactive Pills -->
        <div class="glass-card p-6 space-y-4">
          <div>
            <h2 class="text-base sm:text-lg font-extrabold text-theme-primary flex items-center gap-2">
              <i data-lucide="target" class="w-5 h-5 text-rose-400"></i>
              <span>Điểm Yếu Tổng Hợp (Bấm vào từng thẻ để luyện Drill sửa lỗi ngay)</span>
            </h2>
            <p class="text-xs text-theme-muted mt-0.5">Hệ thống tự động ghi nhận lỗi sai từ các bài thi IELTS, TOEIC & Aptis.</p>
          </div>

          <div class="flex flex-wrap gap-2.5">
            ${weakTopics.map((wt) => {
              const rate = wt.total_attempts > 0 ? Math.round((wt.miss_count / wt.total_attempts) * 100) : 0;
              return `
                <button class="weak-pill-btn px-4 py-2.5 rounded-xl surface-subtle hover:border-rose-400/60 border border-[var(--border-glass)] text-left transition flex items-center gap-3" data-tag="${escapeHtml(wt.tag)}">
                  <div>
                    <div class="text-xs sm:text-sm font-bold text-theme-primary">${escapeHtml(wt.label_vi || wt.tag)}</div>
                    <div class="text-[11px] font-mono text-theme-muted">${escapeHtml(wt.tag)} • Sai ${wt.miss_count || 0}/${wt.total_attempts || 0} (${rate}%)</div>
                  </div>
                  <span class="px-2 py-0.5 rounded-md bg-rose-500/15 text-rose-400 text-[11px] font-bold whitespace-nowrap">Luyện ngay →</span>
                </button>
              `;
            }).join('')}
          </div>
        </div>

        <!-- Recent Exam History -->
        <div class="glass-card p-5 space-y-3">
          <h2 class="text-base font-extrabold text-theme-primary">Lịch sử Làm Bài Gần Đây</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs sm:text-sm">
              <thead>
                <tr class="border-b border-[var(--border-glass)] text-theme-muted text-xs uppercase">
                  <th class="py-2.5 px-3">Đề thi</th>
                  <th class="py-2.5 px-3">Loại</th>
                  <th class="py-2.5 px-3">Kỹ năng</th>
                  <th class="py-2.5 px-3">Kết quả luyện tập</th>
                  <th class="py-2.5 px-3">Thời gian</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--border-glass)]">
                ${attempts.map((a) => `
                  <tr>
                    <td class="py-2.5 px-3 font-semibold text-theme-primary">${escapeHtml(a.exam_title || `Exam #${a.exam_id}`)}</td>
                    <td class="py-2.5 px-3 font-mono text-xs">${escapeHtml(a.exam_type)}</td>
                    <td class="py-2.5 px-3 capitalize text-indigo-400 font-semibold">${escapeHtml(a.skill)}</td>
                    <td class="py-2.5 px-3 font-mono font-extrabold text-emerald-400">${a.assessment_status === 'ai_estimate' ? `Ước tính ${a.score_converted}` : a.score_raw != null && a.max_score > 0 ? `${a.score_raw}/${a.max_score}` : a.assessment_status === 'unanswered' ? 'Chưa trả lời' : 'Chưa có điểm xác minh'}</td>
                    <td class="py-2.5 px-3 font-mono text-xs text-theme-muted">${escapeHtml(a.created_at || '')}</td>
                  </tr>
                `).join('') || '<tr><td colspan="5" class="py-6 text-center text-xs text-theme-muted">Chưa có lượt thi nào. Hãy vào Phòng thi IELTS / TOEIC / Aptis để làm bài đầu tiên!</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;

      renderSkillRadarChart(dash, attempts, srs);
      renderScoreLineChart('analytics-ielts-chart', ieltsAttempts, true);
      renderScoreLineChart('analytics-toeic-chart', toeicAttempts, false);

      container.querySelectorAll('.weak-pill-btn').forEach((btn) => {
        btn.addEventListener('click', () => openWeakTopicDrill(btn.dataset.tag));
      });

      renderLucide();
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải trang Phân tích: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderSkillRadarChart(dash, attempts, srs) {
    const ctx = document.getElementById('analytics-radar-chart');
    if (!ctx || typeof Chart === 'undefined') return;
    if (radarChart) radarChart.destroy();

    const isDark = window.OmniSkin ? window.OmniSkin.isDark() : false;
    const tickColor = isDark ? '#CBD5E1' : '#334155';
    const gridColor = isDark ? 'rgba(255,255,255,0.1)' : 'rgba(15,23,42,0.1)';

    const radar = dash.skill_radar || {};
    const avgSkill = (sk) => {
      if (typeof radar[sk] === 'number') return Math.min(100, Math.max(0, radar[sk]));
      const hits = attempts.filter((a) => a.max_score > 0 && a.score_raw != null && String(a.skill || '').toLowerCase().includes(sk));
      if (!hits.length) return null;
      const avg = hits.reduce((acc, a) => acc + (Number(a.score_raw || 0) / Math.max(1, Number(a.max_score || 9))) * 100, 0) / hits.length;
      return Math.min(100, Math.max(0, Math.round(avg)));
    };
    const vocabScore = srs.total_cards ? Math.round(100 * srs.mastered / srs.total_cards) : null;
    const grammarScore = Number.isInteger(dash.track_summary?.grammar_done) && dash.counts?.grammar ? Math.round(100 * dash.track_summary.grammar_done / dash.counts.grammar) : null;

    radarChart = new Chart(ctx, {
      type: 'radar',
      data: {
        labels: ['Listening', 'Reading', 'Writing', 'Speaking', 'Vocab SRS', 'Grammar'],
        datasets: [{
          label: 'Năng lực hiện tại',
          data: [
            avgSkill('listening'),
            avgSkill('reading'),
            avgSkill('writing'),
            avgSkill('speaking'),
            vocabScore,
            grammarScore,
          ],
          backgroundColor: 'rgba(79, 70, 229, 0.22)',
          borderColor: '#4F46E5',
          pointBackgroundColor: '#0284C7',
          borderWidth: 2,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          r: {
            min: 0,
            max: 100,
            ticks: { display: false, stepSize: 25 },
            grid: { color: gridColor },
            angleLines: { color: gridColor },
            pointLabels: { color: tickColor, font: { size: 11, weight: '700' } },
          },
        },
      },
    });
  }

  function renderScoreLineChart(canvasId, attempts, isIelts) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === 'undefined') return;
    if (isIelts && ieltsChart) ieltsChart.destroy();
    if (!isIelts && toeicChart) toeicChart.destroy();

    const isDark = window.OmniSkin ? window.OmniSkin.isDark() : false;
    const tickColor = isDark ? '#94A3B8' : '#475569';
    const gridColor = isDark ? 'rgba(255,255,255,0.07)' : 'rgba(15,23,42,0.07)';

    const labels = attempts.map((a, i) => `${a.skill.slice(0, 1).toUpperCase()} #${i + 1}`);
    const value = a => isIelts ? a.score_converted : Math.round(100 * a.score_raw / a.max_score);

    const skills = isIelts ? ['listening', 'reading', 'writing', 'speaking'] : ['listening', 'reading'];
    const palette = {
      total: '#F59E0B',
      listening: '#06B6D4',
      reading: '#10B981',
      writing: '#6366F1',
      speaking: '#EC4899',
    };

    const datasets = [
      {
        label: isIelts ? 'Band ước tính' : '% câu đúng',
        data: attempts.map(value),
        borderColor: palette.total,
        backgroundColor: 'rgba(245, 158, 11, 0.15)',
        tension: 0.35,
        borderWidth: 2.5,
      },
      ...skills.map((sk) => ({
        label: sk.charAt(0).toUpperCase() + sk.slice(1),
        data: attempts.length
          ? attempts.map((a) => (String(a.skill).toLowerCase() === sk ? value(a) : null))
          : [],
        borderColor: palette[sk],
        spanGaps: true,
        tension: 0.35,
        borderWidth: 2,
      })),
    ];

    const chartObj = new Chart(ctx, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: tickColor, boxWidth: 12, font: { size: 11 } } },
        },
        scales: {
          x: { grid: { color: gridColor }, ticks: { color: tickColor } },
          y: {
            min: 0,
            max: isIelts ? 9 : 100,
            grid: { color: gridColor },
            ticks: { color: tickColor },
          },
        },
      },
    });

    if (isIelts) ieltsChart = chartObj;
    else toeicChart = chartObj;
  }

  async function openWeakTopicDrill(tag) {
    const modal = document.getElementById('drill-modal');
    const box = document.getElementById('drill-modal-box');
    if (!modal || !box) return;

    modal.classList.remove('hidden');
    modal.classList.add('flex');
    box.innerHTML = `<div class="p-6 text-center text-sm text-theme-muted">Đang tải bộ câu hỏi sửa lỗi: ${escapeHtml(tag)}...</div>`;

    try {
      const res = await window.OmniAPI.get(`/api/exams/drill/${encodeURIComponent(tag)}`);
      const questions = res.questions || [];

      box.innerHTML = `
        <div class="space-y-4">
          <div class="flex items-start justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
            <div>
              <span class="px-2.5 py-0.5 rounded-full bg-rose-500/15 text-rose-400 font-mono text-[11px] font-bold">${escapeHtml(res.tag || tag)}</span>
              <h3 class="text-lg font-extrabold text-theme-primary mt-1">Luyện Chuyên Sâu: ${escapeHtml(res.label_vi || res.tag || tag)}</h3>
            </div>
            <button id="drill-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted">
              <i data-lucide="x" class="w-5 h-5"></i>
            </button>
          </div>

          <div class="space-y-3 max-h-[55vh] overflow-y-auto pr-1">
            ${questions.map((q, idx) => `
              <div class="p-4 rounded-xl surface-subtle space-y-2 drill-q-item" data-qi="${idx}">
                <div class="text-[11px] font-mono text-indigo-400">${escapeHtml(q.exam_type || '')} • ${escapeHtml(q.exam_title || '')}</div>
                <div class="text-sm font-bold text-theme-primary">${idx + 1}. ${wrapClickableWords(q.question || q.prompt || '')}</div>
                ${(q.options || []).length ? `
                  <div class="space-y-1.5">
                    ${q.options.map((opt) => `
                      <label class="flex items-center gap-2 p-2 rounded-lg border border-[var(--border-glass)] cursor-pointer text-xs text-theme-secondary">
                        <input type="radio" name="drill-q-${idx}" value="${escapeHtml(opt)}" class="accent-indigo-500" />
                        <span>${escapeHtml(opt)}</span>
                      </label>
                    `).join('')}
                  </div>
                ` : `<input type="text" name="drill-q-${idx}" placeholder="Nhập đáp án..." class="studio-input w-full px-3 py-1.5 text-xs" />`}
                <div class="drill-fb hidden text-xs p-2 rounded-lg"></div>
              </div>
            `).join('') || '<div class="p-6 text-center text-xs text-theme-muted">Chưa có câu hỏi drill nào gắn tag này.</div>'}
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-[var(--border-glass)]">
            <button id="drill-check-btn" class="btn-primary-gradient px-5 py-2 text-xs">Kiểm tra & Lưu XP</button>
          </div>
        </div>
      `;

      document.getElementById('drill-close-btn')?.addEventListener('click', () => {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
      });

      document.getElementById('drill-check-btn')?.addEventListener('click', () => {
        if (!questions.length) return;
        let ok = 0;
        questions.forEach((q, idx) => {
          const r = box.querySelector(`input[name="drill-q-${idx}"]:checked`);
          const t = box.querySelector(`input[type="text"][name="drill-q-${idx}"]`);
          const val = (r ? r.value : (t ? t.value : '')).trim();
          const ans = String(q.answer || '').trim();
          const isOk = val.toLowerCase() === ans.toLowerCase() && ans !== '';
          if (isOk) ok++;
          const fb = box.querySelector(`.drill-q-item[data-qi="${idx}"] .drill-fb`);
          if (fb) {
            fb.classList.remove('hidden');
            fb.classList.add(isOk ? 'bg-emerald-500/15' : 'bg-rose-500/15', isOk ? 'text-emerald-400' : 'text-rose-400');
            fb.innerHTML = `<strong>${isOk ? '✓ Chính xác!' : `✗ Đáp án: ${escapeHtml(ans)}`}</strong> ${escapeHtml(q.explanation_vi || '')}`;
          }
        });
        window.OmniSFX.play(ok >= questions.length / 2 ? 'success' : 'thud');
        if (ok === questions.length) confetti();
        window.OmniAPI.post('/api/study/log', { skill: 'weak_drill', minutes_spent: 4, xp_earned: ok * 10 }).catch(() => {});
        toast(`Hoàn thành Drill: đúng ${ok}/${questions.length} câu!`, 'success');
      });

      renderLucide();
    } catch (err) {
      box.innerHTML = `
        <div class="p-6 space-y-4">
          <div class="flex items-center justify-between border-b border-[var(--border-glass)] pb-3">
            <h3 class="text-base font-bold text-rose-400">Không thể tải bộ câu hỏi Drill</h3>
            <button id="drill-close-err-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted" aria-label="Đóng">✕</button>
          </div>
          <div class="text-rose-400 text-sm">Lỗi tải Drill: ${escapeHtml(err.message)}</div>
          <div class="flex justify-end">
            <button id="drill-close-err-btn2" class="px-4 py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-primary">Đóng</button>
          </div>
        </div>`;
      const closeFn = () => {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
      };
      document.getElementById('drill-close-err-btn')?.addEventListener('click', closeFn);
      document.getElementById('drill-close-err-btn2')?.addEventListener('click', closeFn);
    }
  }

  window.OmniAnalytics = { renderAnalyticsView, openWeakTopicDrill };
})();
