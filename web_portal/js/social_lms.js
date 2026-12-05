/* ==========================================================================
   OmniEnglish AI V9.0 — Live WebSocket Rooms, 1v1 Vocab Battle,
   Community Feed, Personal Notes & Teacher LMS Anti-Cheat Suite
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, formatDuration, toast, confetti, renderLucide } = window.OmniUI;

  let activeTab = 'live'; // 'live' | 'battle' | 'community' | 'lms'
  let presenceWs = null;
  let presenceRetries = 0;

  let voiceWs = null;
  let activeVoiceRoom = null;
  let voiceMessages = [];
  let voiceSr = null;
  let voiceTalking = false;

  let battleWs = null;
  let activeBattleRoom = `ZOPA-${Math.floor(100000 + Math.random() * 899999)}`;
  let battleMode = 'solo'; // 'solo' | 'live1v1' | 'games'
  let battleLevel = ''; // '' | A1..C2 | IELTS | TOEIC | K12
  let battleState = { players: [], question: null, round: 0, total: 15, timer: 15, finished: false };
  let battleTimerInt = null;
  let soloTickInt = null;
  let botAutoJoinTimer = null;
  let botLiveTimer = null;

  let activeClassroom = null;
  let activeAssessment = null;
  let antiCheatTabSwitches = 0;
  let antiCheatBound = false;
  let lmsTimerInt = null;

  function wsUrl(path) {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const uid = encodeURIComponent(window.OmniVault?.getActiveUserId?.() || 'guest');
    const u = window.OmniVault?.getAuthUser?.();
    const name = encodeURIComponent(u?.display_name || u?.username || 'Khách');
    const sep = path.includes('?') ? '&' : '?';
    return `${proto}//${window.location.host}${path}${sep}user_id=${uid}&name=${name}`;
  }

  /* ========================================================================
     GLOBAL PRESENCE WEBSOCKET (#ws-indicator)
     ======================================================================== */
  function initPresenceSocket() {
    if (presenceWs && (presenceWs.readyState === WebSocket.OPEN || presenceWs.readyState === WebSocket.CONNECTING)) {
      return;
    }
    try {
      presenceWs = new WebSocket(wsUrl('/ws/presence'));
      presenceWs.onopen = () => {
        presenceRetries = 0;
        document.getElementById('ws-dot')?.classList.add('online');
      };
      presenceWs.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          const count = data.online_count ?? data.count ?? data.users?.length ?? 1;
          const lbl = document.getElementById('ws-online-text');
          if (lbl) lbl.textContent = `${count} online`;
          document.getElementById('ws-dot')?.classList.add('online');
        } catch (_) {}
      };
      presenceWs.onclose = () => {
        document.getElementById('ws-dot')?.classList.remove('online');
        const delay = Math.min(30000, 3000 * Math.pow(1.6, presenceRetries++));
        setTimeout(initPresenceSocket, delay);
      };
      presenceWs.onerror = () => {
        try { presenceWs.close(); } catch (_) {}
      };
    } catch (_) {}
  }

  function clearBattleTimers() {
    if (battleTimerInt) { clearInterval(battleTimerInt); battleTimerInt = null; }
    if (soloTickInt) { clearInterval(soloTickInt); soloTickInt = null; }
    if (botAutoJoinTimer) { clearInterval(botAutoJoinTimer); botAutoJoinTimer = null; }
    if (botLiveTimer) { clearTimeout(botLiveTimer); botLiveTimer = null; }
  }

  function cleanupSocialSockets() {
    window.isExamLocked = false;
    if (voiceWs) { try { voiceWs.close(); } catch (_) {} voiceWs = null; }
    if (battleWs) { try { battleWs.close(); } catch (_) {} battleWs = null; }
    if (voiceSr) { try { voiceSr.stop(); } catch (_) {} voiceSr = null; }
    clearBattleTimers();
    if (lmsTimerInt) { clearInterval(lmsTimerInt); lmsTimerInt = null; }
    removeAntiCheatListeners();
    voiceTalking = false;
  }

  let socialHostId = 'social-subview';

  async function switchClassTab(tab = 'classroom') {
    const isCls = tab !== 'analytics';
    document.getElementById('view-social')?.classList.toggle('hidden', !isCls);
    document.getElementById('view-analytics')?.classList.toggle('hidden', isCls);
    const bCls = document.getElementById('tab-soc-rooms');
    const bRad = document.getElementById('tab-soc-radar');
    if (bCls) bCls.className = isCls ? 'px-4 py-2 rounded-full text-xs sm:text-sm font-medium bg-carbon text-white' : 'px-4 py-2 rounded-full text-xs sm:text-sm font-medium bg-[var(--bg-subtle)] hairline-border text-theme-muted';
    if (bRad) bRad.className = !isCls ? 'px-4 py-2 rounded-full text-xs sm:text-sm font-medium bg-carbon text-white' : 'px-4 py-2 rounded-full text-xs sm:text-sm font-medium bg-[var(--bg-subtle)] hairline-border text-theme-muted';
    if (!isCls) await window.OmniAnalytics?.renderAnalyticsView?.();
  }

  async function renderBattleOnly(subArg = null) {
    const container = document.getElementById('view-battle');
    if (!container) return;
    cleanupSocialSockets();
    window.OmniGames?.cleanup?.();
    socialHostId = 'battle-only-subview';
    if (subArg && ['solo', 'live1v1', 'games'].includes(String(subArg))) {
      battleMode = String(subArg);
    }
    const levels = [
      { id: '', label: 'Tất cả (20k+)' },
      { id: 'A1', label: 'A1' },
      { id: 'A2', label: 'A2' },
      { id: 'B1', label: 'B1' },
      { id: 'B2', label: 'B2' },
      { id: 'C1', label: 'C1' },
      { id: 'C2', label: 'C2' },
      { id: 'IELTS', label: 'IELTS' },
      { id: 'TOEIC', label: 'TOEIC' },
      { id: 'K12', label: 'K12' },
    ];
    container.innerHTML = `
      <div class="luxury-card p-5 sm:p-6 space-y-4">
        <div class="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-500/12 text-rose-600 border border-rose-500/25">⚔️ Đấu Trường Tốc Độ &amp; Arcade</span>
            <h1 class="text-2xl font-bold text-theme-primary mt-1.5">Trò Chơi Học Tập &amp; Đấu 1v1</h1>
            <p class="text-xs sm:text-sm text-theme-muted">Luyện phản xạ Solo 15s/câu với combo &amp; trợ giúp, đấu Live 1v1 theo mã PIN (AI Bot tự vào sau 3 giây), hoặc chơi 5 Mini-Game Arcade.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button class="bt-mode-btn pill-tab ${battleMode === 'solo' ? 'active' : ''}" data-mode="solo">⚡ Đấu Solo 15s/câu</button>
            <button class="bt-mode-btn pill-tab ${battleMode === 'live1v1' ? 'active' : ''}" data-mode="live1v1">🔥 Đấu Live 1v1</button>
            <button class="bt-mode-btn pill-tab ${battleMode === 'games' ? 'active' : ''}" data-mode="games">🎮 Mini-Game Arcade</button>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-1.5 pt-1 border-t border-[var(--border-glass)]">
          <span class="text-[11px] font-bold text-theme-muted uppercase tracking-wider mr-1">Cấp độ:</span>
          <div class="liquid-pill-group cefr-pill-row gap-1">
            ${levels.map((lv) => `
              <button type="button" class="bt-lvl-btn liquid-pill-btn px-2.5 py-1 rounded-full text-xs font-semibold ${battleLevel === lv.id ? 'is-active' : 'text-theme-muted hover:text-theme-primary'}" data-lvl="${lv.id}">${lv.label}</button>
            `).join('')}
          </div>
        </div>
      </div>
      <div id="battle-only-subview"></div>
    `;

    container.querySelectorAll('.bt-mode-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        clearBattleTimers();
        window.OmniGames?.cleanup?.();
        battleMode = btn.dataset.mode || 'solo';
        container.querySelectorAll('.bt-mode-btn').forEach((b) => b.classList.toggle('active', b === btn));
        renderBattleTab();
      });
    });

    container.querySelectorAll('.bt-lvl-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        battleLevel = btn.dataset.lvl || '';
        container.querySelectorAll('.bt-lvl-btn').forEach((b) => {
          const act = b === btn;
          b.classList.toggle('is-active', act);
          b.classList.toggle('text-theme-muted', !act);
        });
        window.OmniUI?.mountLiquidPills?.(container);
        if (battleMode !== 'games') renderBattleTab();
      });
    });

    window.OmniUI?.mountLiquidPills?.(container);
    await renderBattleTab();
    renderLucide();
  }

  async function renderClassroomOnly(subArg = null) {
    if (subArg === 'analytics') {
      await switchClassTab('analytics');
      return;
    }
    await switchClassTab('classroom');
    const container = document.getElementById('view-social');
    if (!container) return;
    cleanupSocialSockets();
    socialHostId = 'social-subview';
    activeTab = (subArg && ['live', 'community', 'lms'].includes(subArg)) ? subArg : 'lms';
    container.innerHTML = `
      <div class="luxury-card p-6 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/12 text-amber-700 border border-amber-500/25 mb-2">
              <i data-lucide="school" class="w-3.5 h-3.5"></i>
              <span>Không Gian Lớp Học • Điểm Danh Online • Mã QR</span>
            </span>
            <h1 class="text-xl sm:text-2xl font-bold text-theme-primary">Lớp Học Trực Tuyến, Phòng Live &amp; Sổ Tay</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-1">Tạo lớp bằng mã QR, giao bài tập .docx/.pdf chấm AI tự động và theo dõi tiến độ 360°.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button class="soc-tab-btn pill-tab ${activeTab === 'lms' ? 'active' : ''}" data-tab="lms">Lớp học</button>
            <button class="soc-tab-btn pill-tab ${activeTab === 'live' ? 'active' : ''}" data-tab="live">Phòng Live Voice</button>
            <button class="soc-tab-btn pill-tab ${activeTab === 'community' ? 'active' : ''}" data-tab="community">Cộng đồng &amp; Sổ tay</button>
          </div>
        </div>
      </div>
      <div id="social-subview"></div>
    `;
    container.querySelectorAll('.soc-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX?.play('click');
        cleanupSocialSockets();
        activeTab = btn.dataset.tab;
        container.querySelectorAll('.soc-tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        renderSubTab();
      });
    });
    await renderSubTab();
    renderLucide();
  }

  async function renderSocialView(subTab = null) {
    socialHostId = 'social-subview';
    if (subTab === 'battle') return renderBattleOnly();
    return renderClassroomOnly(subTab);
  }

  async function renderSubTab() {
    if (activeTab === 'live') return renderVoiceRoomsTab();
    if (activeTab === 'battle') return renderBattleTab();
    if (activeTab === 'community') return renderCommunityNotesTab();
    return renderLmsTab();
  }

  /* ========================================================================
     1. VOICE ROOMS (/api/social/rooms + WS /ws/voice/{room_id})
     ======================================================================== */
  async function renderVoiceRoomsTab() {
    const host = document.getElementById('social-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải danh sách phòng luyện nói trực tuyến...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/social/rooms');
      const rooms = Array.isArray(res) ? res : (res.rooms || res.items || []);

      host.innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-5 glass-card p-5 space-y-4">
            <h2 class="text-base font-extrabold text-theme-primary">Phòng Luyện Nói Đang Mở (${rooms.length})</h2>
            <form id="vr-create-form" class="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <input id="vr-name" type="text" required placeholder="Tên phòng (vd: IELTS Speaking 7.0)" class="studio-input px-3 py-2 text-xs sm:col-span-2" />
              <button type="submit" class="btn-primary-gradient px-3 py-2 text-xs whitespace-nowrap">+ Mở phòng</button>
            </form>
            <div class="space-y-2 max-h-[460px] overflow-y-auto pr-1">
              ${rooms.map((r) => {
                const rid = r.id || r.room_id || r.slug;
                const act = activeVoiceRoom && String(activeVoiceRoom.id || activeVoiceRoom.room_id) === String(rid);
                return `
                  <div class="p-3.5 rounded-xl surface-subtle border ${act ? 'border-indigo-500/50 bg-indigo-500/10' : 'border-[var(--border-glass)]'} flex items-center justify-between gap-3">
                    <div class="min-w-0">
                      <div class="text-sm font-bold text-theme-primary truncate">${escapeHtml(r.name || r.title || `Room #${rid}`)}</div>
                      <div class="text-[11px] text-theme-muted truncate">${escapeHtml(r.topic || r.cefr || 'Free Talk')} • ${r.active_count ?? r.members ?? 1} người</div>
                    </div>
                    <button class="vr-join-btn btn-primary-gradient px-3 py-1.5 text-xs shrink-0 whitespace-nowrap" data-rid="${escapeHtml(String(rid))}" data-name="${escapeHtml(r.name || r.title || '')}">
                      Vào phòng
                    </button>
                  </div>
                `;
              }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Chưa có phòng nào. Hãy tạo phòng đầu tiên!</div>`}
            </div>
          </div>

          <div class="lg:col-span-7 glass-card p-5 flex flex-col justify-between min-h-[420px]" id="vr-room-panel">
            <div class="text-center my-auto space-y-2 text-sm text-theme-muted py-12">
              <div class="text-3xl">🎙️</div>
              <p class="font-bold text-theme-primary">Chọn một phòng bên trái để kết nối WebSocket Voice & Chat</p>
              <p class="text-xs">Hỗ trợ Push-to-Talk chuyển giọng nói thành văn bản và đồng bộ tin nhắn thời gian thực.</p>
            </div>
          </div>
        </div>
      `;

      document.getElementById('vr-create-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const name = document.getElementById('vr-name')?.value?.trim();
        if (!name) return;
        try {
          const created = await window.OmniAPI.post('/api/social/rooms', { name, topic: 'Speaking Practice' });
          window.OmniSFX?.play('success');
          toast(`Đã tạo phòng "${name}"!`, 'success');
          await renderVoiceRoomsTab();
          const rid = created.id || created.room_id || created.room?.id;
          if (rid) joinVoiceRoom(rid, name);
        } catch (err) {
          toast(`Lỗi tạo phòng: ${err.message}`, 'error');
        }
      });

      host.querySelectorAll('.vr-join-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          joinVoiceRoom(btn.dataset.rid, btn.dataset.name);
        });
      });
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Voice Rooms: ${escapeHtml(err.message)}</div>`;
    }
  }

  function joinVoiceRoom(roomId, roomName) {
    if (voiceWs) { try { voiceWs.close(); } catch (_) {} }
    activeVoiceRoom = { id: roomId, name: roomName || `Room ${roomId}` };
    voiceMessages = [];

    const panel = document.getElementById('vr-room-panel');
    if (!panel) return;

    panel.innerHTML = `
      <div class="space-y-4 flex-1 flex flex-col">
        <div class="flex items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
          <div>
            <div class="text-xs font-mono text-emerald-400 flex items-center gap-2 flex-wrap">
              <span class="ws-dot online"></span>
              <span>Đang kết nối WS /ws/voice/${escapeHtml(String(roomId))}</span>
              <span id="vr-participants" class="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-500 font-semibold">1 người đang trong phòng</span>
            </div>
            <h3 class="text-base font-extrabold text-theme-primary mt-0.5">${escapeHtml(activeVoiceRoom.name)}</h3>
          </div>
          <button id="vr-ptt-btn" class="px-4 py-2 rounded-xl bg-indigo-500/15 text-indigo-400 border border-indigo-500/35 hover:bg-indigo-500/25 text-xs font-bold flex items-center gap-1.5 whitespace-nowrap">
            <i data-lucide="mic" class="w-4 h-4"></i>
            <span>Nhấn để Nói (PTT)</span>
          </button>
        </div>

        <div id="vr-chat-log" class="flex-1 min-h-[240px] max-h-[340px] overflow-y-auto space-y-2 p-3 rounded-2xl surface-subtle"></div>

        <form id="vr-chat-form" class="flex gap-2">
          <input id="vr-chat-input" type="text" placeholder="Nhập câu tiếng Anh hoặc ghi chú gửi phòng..." class="studio-input flex-1 px-3.5 py-2 text-xs sm:text-sm" />
          <button type="submit" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">Gửi</button>
        </form>
      </div>
    `;

    const appendMsg = (msg) => {
      voiceMessages.push(msg);
      const log = document.getElementById('vr-chat-log');
      if (!log) return;
      const div = document.createElement('div');
      div.className = 'p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs space-y-0.5';
      const sender = msg.sender || msg.user || msg.name || 'Thành viên';
      const text = msg.text || msg.message || msg.content || '';
      div.innerHTML = `
        <div class="flex items-center justify-between">
          <strong class="text-indigo-400">${escapeHtml(sender)}</strong>
          ${msg.speaking ? `<span class="text-[10px] text-emerald-400 font-mono">🎙️ Speaking</span>` : ''}
        </div>
        <div class="text-theme-primary">${wrapClickableWords(text)}</div>
      `;
      log.appendChild(div);
      log.scrollTop = log.scrollHeight;
    };

    try {
      voiceWs = new WebSocket(wsUrl(`/ws/voice/${encodeURIComponent(roomId)}`));
      voiceWs.onopen = () => {
        appendMsg({ sender: 'Hệ thống', text: `Bạn đã tham gia phòng ${activeVoiceRoom.name}.` });
      };
      voiceWs.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.type === 'room_state' && Array.isArray(data.participants)) {
            const pEl = document.getElementById('vr-participants');
            if (pEl) {
              pEl.textContent = `${data.participants.length} người đang trong phòng`;
            }
          }
          if (data.text || data.message || data.transcript) {
            appendMsg({
              sender: data.name || data.username || data.user_id || 'Bạn học',
              text: data.text || data.message || data.transcript,
              speaking: data.type === 'ptt' || data.speaking,
            });
          }
        } catch (_) {}
      };
    } catch (_) {}

    document.getElementById('vr-chat-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const inp = document.getElementById('vr-chat-input');
      const txt = inp?.value?.trim();
      if (!txt) return;
      if (voiceWs && voiceWs.readyState === WebSocket.OPEN) {
        voiceWs.send(JSON.stringify({ type: 'chat', text: txt }));
      } else {
        appendMsg({ sender: 'Bạn', text: txt });
      }
      inp.value = '';
    });

    document.getElementById('vr-ptt-btn')?.addEventListener('click', () => {
      const btn = document.getElementById('vr-ptt-btn');
      if (voiceTalking) {
        try { voiceSr?.stop(); } catch (_) {}
        voiceTalking = false;
        if (btn) btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Nhấn để Nói (PTT)</span>';
        renderLucide();
        return;
      }
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        toast('Trình duyệt không hỗ trợ SpeechRecognition — hãy nhắn tin vào khung chat bên dưới.', 'warning');
        return;
      }
      voiceSr = new SR();
      voiceSr.lang = 'en-US';
      voiceSr.interimResults = false;
      voiceSr.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript || '';
        if (transcript) {
          if (voiceWs && voiceWs.readyState === WebSocket.OPEN) {
            voiceWs.send(JSON.stringify({ type: 'chat', text: `🎙️ ${transcript}` }));
          } else {
            appendMsg({ sender: 'Bạn (Mic)', text: transcript, speaking: true });
          }
        }
      };
      voiceSr.onend = () => {
        voiceTalking = false;
        if (btn) btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Nhấn để Nói (PTT)</span>';
        renderLucide();
      };
      voiceSr.start();
      voiceTalking = true;
      if (btn) btn.innerHTML = '<i data-lucide="square" class="w-4 h-4 text-rose-400"></i><span class="text-rose-400">Đang nói... Dừng</span>';
      renderLucide();
    });

    renderLucide();
  }

  /* ========================================================================
     2. 1v1 / GROUP VOCAB BATTLE (WS /ws/battle/{room_id})
     ======================================================================== */
  async function renderBattleTab() {
    const host = document.getElementById(socialHostId) || document.getElementById('battle-only-subview') || document.getElementById('social-subview');
    if (!host) return;
    clearBattleTimers();
    if (battleWs) { try { battleWs.close(); } catch (_) {} battleWs = null; }

    if (battleMode === 'games') {
      host.innerHTML = `<div id="battle-games-mount" class="space-y-4"></div>`;
      await window.OmniGames?.renderGamesHub?.();
      return;
    }

    if (battleMode === 'solo') {
      return renderSoloSprintArena(host);
    }

    host.innerHTML = `
      <div class="luxury-card p-5 sm:p-6 max-w-5xl mx-auto space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <h2 class="text-lg sm:text-xl font-extrabold text-theme-primary">🔥 Đấu Live 1v1 Tức Thì (${escapeHtml(battleLevel || 'Tất cả')})</h2>
            <p class="text-xs text-theme-muted mt-0.5">Chia sẻ mã PIN cho bạn bè — nếu chưa có người vào sau <strong class="text-amber-500">3 giây</strong>, Adaptive AI Bot tự động ghép cặp ngay!</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-3 py-1.5 rounded-xl surface-subtle font-mono text-xs font-extrabold text-indigo-500 border border-indigo-500/30">PIN: <span id="bt-pin-code">${escapeHtml(activeBattleRoom)}</span></span>
            <button id="bt-copy-pin-btn" type="button" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold hover:border-[var(--border-accent)]">📋 Copy PIN</button>
            <input id="bt-room-input" type="text" value="${escapeHtml(activeBattleRoom)}" placeholder="Nhập mã PIN..." class="studio-input px-3 py-1.5 text-xs font-mono w-32" />
            <button id="bt-connect-btn" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">Vào / Tạo phòng</button>
          </div>
        </div>

        <div id="bt-arena-stage" class="space-y-4"></div>
      </div>
    `;

    document.getElementById('bt-copy-pin-btn')?.addEventListener('click', () => {
      const code = activeBattleRoom;
      navigator.clipboard?.writeText?.(code).catch(() => {});
      toast(`Đã sao chép mã PIN: ${code}`, 'success');
    });
    document.getElementById('bt-connect-btn')?.addEventListener('click', () => {
      activeBattleRoom = (document.getElementById('bt-room-input')?.value?.trim() || activeBattleRoom).toUpperCase();
      const lbl = document.getElementById('bt-pin-code');
      if (lbl) lbl.textContent = activeBattleRoom;
      connectBattleRoom(activeBattleRoom);
    });

    connectBattleRoom(activeBattleRoom);
  }

  async function renderSoloSprintArena(host) {
    host.innerHTML = `<div class="glass-card p-8 text-center text-sm text-theme-muted">⚡ Đang bốc 15 câu hỏi ${escapeHtml(battleLevel || 'hỗn hợp')}...</div>`;
    let qs = [];
    try {
      const params = new URLSearchParams({ count: '15' });
      if (battleLevel) params.set('level', battleLevel);
      const res = await window.OmniAPI.get(`/api/vocab/arena?${params.toString()}`);
      qs = Array.isArray(res) ? res : (res.questions || []);
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-500 text-sm">Lỗi tải câu hỏi Đấu trường: ${escapeHtml(err.message)}</div>`;
      return;
    }
    if (!qs.length) {
      host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Chưa có câu hỏi cho cấp độ này.</div>`;
      return;
    }

    let idx = 0;
    let score = 0;
    let combo = 0;
    let bestCombo = 0;
    let correctCount = 0;
    let timeLeft = 15;
    let life5050 = 2;
    let lifeExtraTime = 2;
    let lifeSkip = 2;

    const drawSolo = () => {
      clearBattleTimers();
      if (idx >= qs.length) {
        confetti?.();
        window.OmniSFX?.play('levelup');
        window.OmniAPI.post('/api/study/log', {
          skill: 'vocab_arena',
          minutes_spent: 3,
          cards_reviewed: qs.length,
          xp_earned: score,
        }).catch(() => {});
        host.innerHTML = `
          <div class="glass-card p-7 max-w-xl mx-auto text-center space-y-5">
            <div class="text-5xl">🏆</div>
            <h2 class="text-2xl font-extrabold text-theme-primary">Tổng Kết Đấu Solo (${escapeHtml(battleLevel || 'Tất cả')})</h2>
            <div class="grid grid-cols-3 gap-3">
              <div class="p-3 rounded-2xl surface-subtle">
                <div class="text-[11px] text-theme-muted">Chính xác</div>
                <div class="text-xl font-extrabold text-emerald-500 font-mono">${correctCount}/${qs.length}</div>
              </div>
              <div class="p-3 rounded-2xl surface-subtle">
                <div class="text-[11px] text-theme-muted">Combo cao nhất</div>
                <div class="text-xl font-extrabold text-amber-500 font-mono">x${Math.min(5, Math.max(1, bestCombo))}</div>
              </div>
              <div class="p-3 rounded-2xl surface-subtle">
                <div class="text-[11px] text-theme-muted">Tổng điểm</div>
                <div class="text-xl font-extrabold text-indigo-500 font-mono">+${score} XP</div>
              </div>
            </div>
            <button id="solo-replay-btn" class="btn-primary-gradient px-6 py-2.5 text-sm">Chơi lượt 15 câu mới</button>
          </div>
        `;
        document.getElementById('solo-replay-btn')?.addEventListener('click', () => renderSoloSprintArena(host));
        return;
      }

      const q = qs[idx];
      const opts = q.options || [];
      const ans = String(q.answer ?? opts[q.answer_index] ?? '');
      const mult = Math.min(5, 1 + Math.floor(combo / 2));
      timeLeft = 15;
      let locked = false;

      host.innerHTML = `
        <div class="glass-card p-5 sm:p-7 max-w-3xl mx-auto space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-500 font-mono text-xs font-extrabold">Câu ${idx + 1}/${qs.length}</span>
              <span class="badge-cefr cefr-${escapeHtml(q.cefr || 'B1')}">${escapeHtml(q.level || q.cefr || 'B1')}</span>
            </div>
            <div class="flex items-center gap-2">
              <span class="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 font-mono text-xs font-extrabold">Combo x${mult} 🔥</span>
              <span class="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-600 font-mono text-xs font-extrabold">${score} XP</span>
              <span id="solo-timer-badge" class="px-3 py-1 rounded-full bg-rose-500/15 text-rose-600 font-mono text-xs font-extrabold">${timeLeft}s</span>
            </div>
          </div>

          <div class="h-2 w-full rounded-full bg-[var(--bg-subtle)] overflow-hidden">
            <div id="solo-timer-bar" class="h-full bg-gradient-to-r from-emerald-500 via-amber-500 to-rose-500 transition-all duration-300" style="width:100%"></div>
          </div>

          <div class="p-5 sm:p-6 rounded-2xl surface-subtle text-center space-y-2">
            <div class="text-lg sm:text-2xl font-extrabold text-theme-primary whitespace-pre-line">${escapeHtml(q.prompt || q.word)}</div>
            <div class="flex items-center justify-center gap-2 text-xs font-mono text-theme-muted">
              ${q.ipa ? `<span>${escapeHtml(q.ipa)}</span>` : ''}
              ${q.word ? `<button type="button" id="solo-speak-btn" class="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-500 font-bold hover:bg-indigo-500/25">🔊 Nghe phát âm</button>` : ''}
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-center gap-2">
            <button type="button" id="life-5050" ${life5050 <= 0 ? 'disabled' : ''} class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold border border-[var(--border-glass)] disabled:opacity-40">🎯 50/50 (${life5050})</button>
            <button type="button" id="life-time" ${lifeExtraTime <= 0 ? 'disabled' : ''} class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold border border-[var(--border-glass)] disabled:opacity-40">⏱ +10s (${lifeExtraTime})</button>
            <button type="button" id="life-skip" ${lifeSkip <= 0 ? 'disabled' : ''} class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold border border-[var(--border-glass)] disabled:opacity-40">⏭ Đổi câu (${lifeSkip})</button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" id="solo-options">
            ${opts.map((opt, oi) => `
              <button type="button" class="solo-opt-btn p-4 rounded-xl surface-subtle border border-[var(--border-glass)] hover:border-[var(--border-accent)] text-left text-sm font-semibold text-theme-primary transition" data-idx="${oi}" data-val="${escapeHtml(String(opt))}">
                <span class="font-mono text-xs text-indigo-500 mr-2">${String.fromCharCode(65 + oi)}.</span>
                <span>${escapeHtml(String(opt))}</span>
              </button>
            `).join('')}
          </div>
          <div id="solo-explain" class="hidden p-3.5 rounded-xl text-xs font-medium"></div>
        </div>
      `;

      document.getElementById('solo-speak-btn')?.addEventListener('click', () => {
        window.OmniTTS?.playWordAccent?.(q.word, 'US', false);
      });

      const finishQuestion = (isCorrect, pickedBtn = null, timedOut = false) => {
        if (locked) return;
        locked = true;
        clearBattleTimers();
        host.querySelectorAll('.solo-opt-btn').forEach((b) => {
          if (b.dataset.val === ans) {
            b.classList.add('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-600');
          } else if (b === pickedBtn && !isCorrect) {
            b.classList.add('border-rose-500', 'bg-rose-500/20', 'text-rose-600');
          }
        });
        if (isCorrect) {
          combo++;
          bestCombo = Math.max(bestCombo, combo);
          const pts = 15 * Math.min(5, 1 + Math.floor((combo - 1) / 2)) + Math.max(0, timeLeft);
          score += pts;
          correctCount++;
          window.OmniSFX?.play('combo', Math.min(4, combo));
        } else {
          combo = 0;
          window.OmniSFX?.play('error');
        }
        const expEl = document.getElementById('solo-explain');
        if (expEl) {
          expEl.classList.remove('hidden');
          expEl.classList.add(isCorrect ? 'bg-emerald-500/12' : 'bg-rose-500/12', isCorrect ? 'text-emerald-700' : 'text-rose-700');
          expEl.textContent = `${timedOut ? '⏰ Hết giờ! ' : (isCorrect ? '✓ Chính xác! ' : '✕ Chưa đúng! ')}${q.explanation_vi || `Đáp án: ${ans}`}`;
        }
        setTimeout(() => { idx++; drawSolo(); }, 900);
      };

      soloTickInt = setInterval(() => {
        timeLeft--;
        const badge = document.getElementById('solo-timer-badge');
        const bar = document.getElementById('solo-timer-bar');
        if (badge) badge.textContent = `${Math.max(0, timeLeft)}s`;
        if (bar) bar.style.width = `${Math.max(0, Math.min(100, Math.round((timeLeft / 15) * 100)))}%`;
        if (timeLeft <= 0) {
          finishQuestion(false, null, true);
        }
      }, 1000);

      document.getElementById('life-5050')?.addEventListener('click', (e) => {
        if (locked || life5050 <= 0) return;
        life5050--;
        e.currentTarget.disabled = true;
        e.currentTarget.textContent = `🎯 50/50 (${life5050})`;
        const wrongs = Array.from(host.querySelectorAll('.solo-opt-btn')).filter((b) => b.dataset.val !== ans);
        wrongs.slice(0, 2).forEach((b) => { b.disabled = true; b.classList.add('opacity-25', 'pointer-events-none'); });
      });

      document.getElementById('life-time')?.addEventListener('click', (e) => {
        if (locked || lifeExtraTime <= 0) return;
        lifeExtraTime--;
        timeLeft += 10;
        e.currentTarget.disabled = true;
        e.currentTarget.textContent = `⏱ +10s (${lifeExtraTime})`;
        const badge = document.getElementById('solo-timer-badge');
        if (badge) badge.textContent = `${timeLeft}s`;
      });

      document.getElementById('life-skip')?.addEventListener('click', () => {
        if (locked || lifeSkip <= 0) return;
        lifeSkip--;
        clearBattleTimers();
        idx++;
        drawSolo();
      });

      host.querySelectorAll('.solo-opt-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          finishQuestion(btn.dataset.val === ans, btn, false);
        });
      });
    };

    drawSolo();
  }

  function connectBattleRoom(roomId) {
    clearBattleTimers();
    if (battleWs) { try { battleWs.close(); } catch (_) {} }

    battleState = { players: [], question: null, round: 0, total: 10, timer: 15, finished: false };
    const stage = document.getElementById('bt-arena-stage');
    if (stage) stage.innerHTML = `<div class="p-6 text-center text-xs text-theme-muted">Đang mở phòng PIN <b>${escapeHtml(roomId)}</b> — tự động ghép Adaptive AI Bot sau 3 giây nếu chưa có người vào...</div>`;

    let countdownSecs = 3;
    let startedMatch = false;

    const triggerBotAutoJoin = () => {
      if (startedMatch) return;
      if ((battleState.players || []).length >= 2 || battleState.question) return;
      startedMatch = true;
      clearBattleTimers();
      startOfflineBattleFallback();
    };

    botAutoJoinTimer = setInterval(() => {
      if (startedMatch || battleState.question || (battleState.players || []).length >= 2) {
        clearInterval(botAutoJoinTimer);
        botAutoJoinTimer = null;
        return;
      }
      countdownSecs--;
      const waitEl = document.getElementById('bt-bot-countdown');
      if (waitEl) waitEl.textContent = `${Math.max(0, countdownSecs)}s`;
      if (countdownSecs <= 0) {
        triggerBotAutoJoin();
      }
    }, 1000);

    try {
      battleWs = new WebSocket(wsUrl(`/ws/battle/${encodeURIComponent(roomId)}`));
      battleWs.onopen = () => {
        drawBattleStage(null, countdownSecs);
      };
      battleWs.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.players || msg.leaderboard || msg.scoreboard || msg.scores) {
            battleState.players = msg.players || msg.leaderboard || msg.scoreboard || Object.entries(msg.scores || {}).map(([name, score]) => ({ name, score }));
            if (battleState.players.length >= 2 && botAutoJoinTimer) {
              clearInterval(botAutoJoinTimer);
              botAutoJoinTimer = null;
            }
          }
          if (msg.type === 'question' && msg.question) {
            startedMatch = true;
            if (botAutoJoinTimer) { clearInterval(botAutoJoinTimer); botAutoJoinTimer = null; }
            battleState.question = msg.question;
            battleState.index = Number(msg.index ?? 0);
            battleState.round = Number(msg.index ?? 0) + 1;
            battleState.total = msg.total || 8;
            battleState.timer = msg.seconds || msg.timer || 15;
            battleState.finished = false;
            battleState.answeredRound = false;
            startBattleRoundTimer();
          } else if (msg.type === 'tick') {
            battleState.timer = Number(msg.remaining ?? battleState.timer);
            const el = document.getElementById('bt-timer-val');
            if (el) el.textContent = `${battleState.timer}s`;
            return;
          } else if (msg.type === 'reveal') {
            toast(`Đáp án đúng: ${msg.answer || ''}`, 'info');
          } else if (msg.type === 'answer_ack') {
            if (msg.user_id === window.OmniVault?.getActiveUserId?.()) {
              window.OmniSFX?.play(msg.correct ? 'combo' : 'error', 2);
            }
          } else if (msg.type === 'battle_end' || msg.type === 'finish' || msg.finished) {
            battleState.finished = true;
            clearBattleTimers();
            confetti?.();
            window.OmniSFX?.play('levelup');
          }
          drawBattleStage(null, countdownSecs);
        } catch (_) {}
      };
      battleWs.onerror = () => {
        triggerBotAutoJoin();
      };
    } catch (_) {
      triggerBotAutoJoin();
    }
  }

  function startBattleRoundTimer() {
    if (battleTimerInt) clearInterval(battleTimerInt);
    battleTimerInt = setInterval(() => {
      if (battleState.timer > 0) {
        battleState.timer--;
        const el = document.getElementById('bt-timer-val');
        if (el) el.textContent = `${battleState.timer}s`;
      } else {
        clearInterval(battleTimerInt);
      }
    }, 1000);
  }

  async function startOfflineBattleFallback() {
    clearBattleTimers();
    try {
      const params = new URLSearchParams({ count: '10' });
      if (battleLevel) params.set('level', battleLevel);
      const res = await window.OmniAPI.get(`/api/vocab/arena?${params.toString()}`);
      const qs = Array.isArray(res) ? res : (res.questions || res.items || []);
      let idx = 0;
      let myScore = 0;
      let botScore = 0;
      const totalQ = Math.min(10, qs.length);

      const renderSoloRound = () => {
        clearBattleTimers();
        if (idx >= totalQ || !document.getElementById('bt-arena-stage')) {
          battleState.finished = true;
          battleState.players = [
            { name: 'Bạn (Người thật)', score: myScore, is_bot: false },
            { name: '🤖 AI Practice Bot (Mô phỏng)', score: botScore, is_bot: true },
          ];
          drawBattleStage();
          return;
        }
        battleState.question = qs[idx];
        battleState.round = idx + 1;
        battleState.total = totalQ;
        battleState.timer = 15;
        battleState.players = [
          { name: 'Bạn (Người thật)', score: myScore, is_bot: false },
          { name: '🤖 AI Practice Bot (Mô phỏng)', score: botScore, is_bot: true },
        ];
        startBattleRoundTimer();
        let roundAnswered = false;
        drawBattleStage((chosenOpt) => {
          if (roundAnswered) return;
          roundAnswered = true;
          clearBattleTimers();
          const q = qs[idx];
          const corr = q.answer ?? q.correct_option ?? (q.options || [])[q.correct_index];
          if (String(chosenOpt) === String(corr)) {
            myScore += 15 + Math.max(0, battleState.timer);
            window.OmniSFX?.play('combo', 2);
          } else {
            window.OmniSFX?.play('error');
          }
          const botAcc = battleLevel === 'C1' || battleLevel === 'C2' ? 0.72 : 0.62;
          if (Math.random() < botAcc) botScore += 14 + Math.floor(Math.random() * 8);
          idx++;
          botLiveTimer = setTimeout(renderSoloRound, 480);
        });
      };
      renderSoloRound();
    } catch (_) {}
  }

  function drawBattleStage(localAnswerHandler = null, botCountdown = 3) {
    const stage = document.getElementById('bt-arena-stage');
    if (!stage) return;

    const playersList = (battleState.players || []).slice().sort((a, b) => Number(b.score || 0) - Number(a.score || 0));
    const p1 = playersList[0] || { name: 'Bạn', score: 0, is_bot: false };
    const p2 = playersList[1] || { name: 'Adaptive AI Bot', score: 0, is_bot: true };
    const formatBadge = (pl) => {
      const isBot = pl.is_bot === true || /bot/i.test(String(pl.name || ''));
      return isBot
        ? `<span class="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 text-[10px] font-mono font-bold">[AI BOT]</span>`
        : `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-700 text-[10px] font-mono font-bold">[LIVE]</span>`;
    };
    const p1s = Number(p1.score || 0);
    const p2s = Number(p2.score || 0);
    const totScore = Math.max(1, p1s + p2s);
    const p1Pct = p1s + p2s === 0 ? 50 : Math.min(90, Math.max(10, Math.round((p1s / totScore) * 100)));

    const tugOfWarHtml = `
      <div class="p-4 rounded-2xl bg-gradient-to-r from-indigo-500/[0.08] via-transparent to-rose-500/[0.08] border border-[var(--border-glass)] space-y-2">
        <div class="flex items-center justify-between text-xs font-bold gap-2">
          <span class="text-indigo-600 flex items-center gap-1">${formatBadge(p1)} ${escapeHtml(p1.name || 'Player 1')} • <span class="font-mono">${p1s} pts</span></span>
          <span class="px-2 py-0.5 rounded-full bg-carbon text-white font-mono text-[10px]">VS</span>
          <span class="text-rose-600 flex items-center gap-1"><span class="font-mono">${p2s} pts</span> • ${escapeHtml(p2.name || 'Challenger')} ${formatBadge(p2)}</span>
        </div>
        <div class="h-3 w-full rounded-full bg-rose-500/35 overflow-hidden flex">
          <div class="h-full bg-gradient-to-r from-indigo-600 to-sky-500 transition-all duration-300" style="width:${p1Pct}%"></div>
        </div>
      </div>
    `;

    const playersHtml = playersList
      .map((p, i) => `
        <div class="px-3 py-2 rounded-xl surface-subtle flex items-center justify-between gap-2 text-xs">
          <span class="font-bold text-theme-primary">${i === 0 ? '🥇' : i === 1 ? '🥈' : '🎯'} ${escapeHtml(p.name || p.username || 'Player')}</span>
          <span class="font-mono font-extrabold text-indigo-500">${p.score || 0} pts</span>
        </div>
      `).join('');

    if (battleState.finished) {
      stage.innerHTML = `
        <div class="p-6 rounded-2xl surface-subtle text-center space-y-4">
          ${tugOfWarHtml}
          <div class="text-4xl">🏆</div>
          <h3 class="text-xl font-extrabold text-theme-primary">Kết Thúc Trận Đấu!</h3>
          <div class="max-w-sm mx-auto space-y-2">${playersHtml}</div>
          <button id="bt-restart-btn" class="btn-primary-gradient px-5 py-2 text-xs">Đấu trận mới</button>
        </div>
      `;
      window.OmniMascot?.highFive?.('Hoàn thành trận Đấu 1v1!');
      document.getElementById('bt-restart-btn')?.addEventListener('click', () => {
        if (battleWs && battleWs.readyState === WebSocket.OPEN) {
          battleWs.send(JSON.stringify({ type: 'start' }));
        } else {
          launchBattleWithCountdown();
        }
      });
      return;
    }

    const q = battleState.question;
    if (!q) {
      stage.innerHTML = `
        <div class="grid grid-cols-1 md:grid-cols-12 gap-4">
          <div class="md:col-span-4 space-y-2">
            <div class="text-xs font-bold uppercase text-theme-muted">Người chơi trong phòng</div>
            ${playersHtml || '<div class="text-xs text-theme-muted">Bạn đang ở trong phòng chờ.</div>'}
          </div>
          <div class="md:col-span-8 p-6 rounded-2xl surface-subtle text-center space-y-3">
            <div class="text-3xl">⚔️</div>
            <div class="text-sm font-bold text-theme-primary">Đang chờ đối thủ — Adaptive AI Bot tự ghép sau <span id="bt-bot-countdown" class="font-mono text-amber-500">${Math.max(0, botCountdown)}s</span>!</div>
            <div class="flex flex-wrap justify-center gap-2">
              <button id="bt-start-ws-btn" class="btn-primary-gradient px-5 py-2.5 text-xs">Bắt đầu Trận Đấu Live</button>
              <button id="bt-start-bot-btn" class="px-4 py-2.5 rounded-xl surface-subtle text-xs font-bold text-theme-primary">Đấu ngay với AI Bot</button>
            </div>
          </div>
        </div>
      `;
      document.getElementById('bt-start-ws-btn')?.addEventListener('click', () => {
        if (battleWs && battleWs.readyState === WebSocket.OPEN) {
          battleWs.send(JSON.stringify({ type: 'start' }));
        } else {
          launchBattleWithCountdown();
        }
      });
      document.getElementById('bt-start-bot-btn')?.addEventListener('click', launchBattleWithCountdown);
      return;
    }

    const opts = q.options || q.choices || [];
    stage.innerHTML = `
      ${tugOfWarHtml}
      <div class="grid grid-cols-1 md:grid-cols-12 gap-4">
        <div class="md:col-span-4 space-y-2">
          <div class="text-xs font-bold uppercase text-theme-muted">Bảng xếp hạng Live</div>
          ${playersHtml}
        </div>
        <div class="md:col-span-8 p-5 rounded-2xl surface-subtle space-y-4">
          <div class="flex items-center justify-between text-xs font-mono">
            <span class="text-indigo-400 font-bold">Vòng ${battleState.round}/${battleState.total}</span>
            <span id="bt-timer-val" class="px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-400 font-extrabold">${battleState.timer}s</span>
          </div>
          <div class="text-xl sm:text-2xl font-extrabold text-theme-primary text-center py-2">${escapeHtml(q.prompt || q.word || q.question || '')}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            ${opts.map((opt, idx) => `
              <button class="bt-opt-btn p-3.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] hover:border-[var(--border-accent)] text-left text-xs sm:text-sm font-semibold text-theme-primary transition" data-idx="${idx}" data-val="${escapeHtml(String(opt))}">
                <span class="font-mono text-indigo-400 mr-1.5">${String.fromCharCode(65 + idx)}.</span>
                <span>${escapeHtml(String(opt))}</span>
              </button>
            `).join('')}
          </div>
        </div>
      </div>
    `;

    stage.querySelectorAll('.bt-opt-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const val = btn.dataset.val;
        const ansIdx = Number(btn.dataset.idx);
        if (localAnswerHandler) {
          localAnswerHandler(val);
        } else if (battleWs && battleWs.readyState === WebSocket.OPEN) {
          if (battleState.answeredRound) return;
          battleState.answeredRound = true;
          btn.classList.add('border-indigo-500', 'bg-indigo-500/15');
          battleWs.send(JSON.stringify({
            type: 'answer',
            index: battleState.index ?? (battleState.round - 1),
            answer_index: ansIdx,
            answer: val,
          }));
          window.OmniSFX?.play('click');
        }
      });
    });
  }

  /* ========================================================================
     3. COMMUNITY POSTS & PERSONAL NOTES
     ======================================================================== */
  async function renderCommunityNotesTab() {
    const host = document.getElementById('social-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Bảng tin Cộng đồng & Sổ tay cá nhân...</div>`;

    try {
      const [postsRes, notesRes] = await Promise.all([
        window.OmniAPI.get('/api/community/posts').catch(() => ({ posts: [] })),
        window.OmniAPI.get('/api/notes').catch(() => ({ notes: [] })),
      ]);

      const posts = Array.isArray(postsRes) ? postsRes : (postsRes.posts || postsRes.items || []);
      const notes = Array.isArray(notesRes) ? notesRes : (notesRes.notes || notesRes.items || []);

      host.innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <!-- Community Feed -->
          <div class="lg:col-span-7 glass-card p-5 space-y-4">
            <h2 class="text-base font-extrabold text-theme-primary">💬 Cộng Đồng Chia Sẻ Kinh Nghiệm Thi</h2>
            <form id="comm-post-form" class="p-3.5 rounded-2xl surface-subtle space-y-2.5">
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <input id="comm-title" type="text" required placeholder="Tiêu đề bài viết..." class="studio-input px-3 py-2 text-xs sm:col-span-2" />
                <select id="comm-tag" class="studio-input px-2.5 py-2 text-xs">
                  <option value="IELTS">IELTS</option>
                  <option value="TOEIC">TOEIC</option>
                  <option value="Speaking">Speaking</option>
                  <option value="Vocab">Vocab</option>
                </select>
              </div>
              <textarea id="comm-body" rows="2" required placeholder="Chia sẻ mẹo học, cấu trúc hay hoặc câu hỏi..." class="studio-input w-full px-3 py-2 text-xs"></textarea>
              <div class="flex justify-end">
                <button type="submit" class="btn-primary-gradient px-4 py-1.5 text-xs">Đăng bài</button>
              </div>
            </form>

            <div class="space-y-3 max-h-[500px] overflow-y-auto pr-1">
              ${posts.map((p) => `
                <div class="p-4 rounded-2xl surface-subtle space-y-2">
                  <div class="flex items-center justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <span class="px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 text-[10px] font-bold">${escapeHtml(p.tag || 'IELTS')}</span>
                      <span class="text-xs font-bold text-theme-primary">${escapeHtml(p.author_name || 'Học viên')}</span>
                    </div>
                    <span class="text-[10px] font-mono text-theme-muted">${escapeHtml(String(p.created_at || '').slice(0, 16))}</span>
                  </div>
                  <h3 class="text-sm font-extrabold text-theme-primary">${escapeHtml(p.title || '')}</h3>
                  <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed">${wrapClickableWords(p.body || '')}</p>
                  <div class="flex justify-end">
                    <button class="comm-like-btn px-3 py-1 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/25 text-xs font-bold hover:bg-rose-500/20" data-id="${p.id}">
                      ❤️ ${p.likes || 0}
                    </button>
                  </div>
                </div>
              `).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Chưa có bài viết nào. Hãy mở màn chia sẻ đầu tiên!</div>`}
            </div>
          </div>

          <!-- Personal Notes (Synced to IndexedDB + Cloud) -->
          <div class="lg:col-span-5 glass-card p-5 space-y-4">
            <h2 class="text-base font-extrabold text-theme-primary">📝 Sổ Tay Cá Nhân (${notes.length})</h2>
            <form id="note-add-form" class="p-3.5 rounded-2xl surface-subtle space-y-2">
              <input id="note-title" type="text" required placeholder="Từ vựng / Cấu trúc cần nhớ..." class="studio-input w-full px-3 py-2 text-xs" />
              <textarea id="note-content" rows="2" required placeholder="Nghĩa, ví dụ hoặc bẫy hay nhầm..." class="studio-input w-full px-3 py-2 text-xs"></textarea>
              <button type="submit" class="btn-primary-gradient w-full py-2 text-xs">+ Lưu vào Sổ tay Cloud</button>
            </form>

            <div class="space-y-2.5 max-h-[500px] overflow-y-auto pr-1">
              ${notes.map((n) => `
                <div class="p-3.5 rounded-xl surface-subtle space-y-1">
                  <div class="flex items-center justify-between gap-2">
                    <strong class="text-xs sm:text-sm text-indigo-400 word-clickable" data-word="${escapeHtml(n.word_or_title || '')}">${escapeHtml(n.word_or_title || '')}</strong>
                    <button class="note-del-btn text-xs text-rose-400 hover:underline" data-id="${n.id}">Xóa</button>
                  </div>
                  <p class="text-xs text-theme-secondary leading-relaxed">${escapeHtml(n.content || '')}</p>
                </div>
              `).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Sổ tay trống. Bạn có thể bấm "📝 Sổ tay" ngay trong popup tra từ điển!</div>`}
            </div>
          </div>
        </div>
      `;

      document.getElementById('comm-post-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
          await window.OmniAPI.post('/api/community/posts', {
            title: document.getElementById('comm-title').value.trim(),
            body: document.getElementById('comm-body').value.trim(),
            tag: document.getElementById('comm-tag').value,
          });
          window.OmniSFX?.play('success');
          toast('Đã đăng bài viết!', 'success');
          renderCommunityNotesTab();
        } catch (err) {
          toast(err.message, 'error');
        }
      });

      host.querySelectorAll('.comm-like-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
          try {
            await window.OmniAPI.post(`/api/community/posts/${btn.dataset.id}/like`, {});
            renderCommunityNotesTab();
          } catch (_) {}
        });
      });

      document.getElementById('note-add-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const word_or_title = document.getElementById('note-title').value.trim();
        const content = document.getElementById('note-content').value.trim();
        try {
          const res = await window.OmniAPI.post('/api/notes', { word_or_title, content, tags: 'note' });
          window.OmniVault?.saveNoteLocal?.(res.note || { word_or_title, content });
          window.OmniSFX?.play('success');
          toast('Đã lưu ghi chú!', 'success');
          renderCommunityNotesTab();
        } catch (err) {
          toast(err.message, 'error');
        }
      });

      host.querySelectorAll('.note-del-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
          try {
            await window.OmniAPI.del(`/api/notes/${btn.dataset.id}`);
            renderCommunityNotesTab();
          } catch (err) {
            toast(err.message, 'error');
          }
        });
      });

      renderLucide();
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Cộng đồng: ${escapeHtml(err.message)}</div>`;
    }
  }

  /* ========================================================================
     4. TEACHER LMS CLASSROOMS, UPLOAD (.docx/.csv/.txt) & ANTI-CHEAT RUNNER
     ======================================================================== */
  async function renderLmsTab() {
    const host = document.getElementById('social-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Hệ thống Lớp học LMS...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/lms/classrooms');
      const classrooms = Array.isArray(res) ? res : (res.classrooms || res.items || []);

      if (activeAssessment) {
        renderAntiCheatRunner(host);
        return;
      }

      host.innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div class="lg:col-span-4 glass-card p-5 space-y-4">
            <h2 class="text-base font-extrabold text-theme-primary">🏫 Lớp Học Của Tôi (${classrooms.length})</h2>

            <form id="lms-create-form" class="p-3 rounded-xl surface-subtle space-y-2">
              <div class="text-xs font-bold text-indigo-400">Giáo viên: Tạo lớp học mới</div>
              <input id="lms-class-name" type="text" required placeholder="Tên lớp (vd: Lớp IELTS 7.0 K12)" class="studio-input w-full px-3 py-1.5 text-xs" />
              <button type="submit" class="btn-primary-gradient w-full py-1.5 text-xs">+ Tạo lớp & Lấy mã mời</button>
            </form>

            <form id="lms-join-form" class="p-3 rounded-xl surface-subtle space-y-2">
              <div class="text-xs font-bold text-emerald-400">Học viên: Tham gia bằng mã lớp</div>
              <div class="flex gap-2">
                <input id="lms-join-code" type="text" required placeholder="Nhập mã lớp (vd: OMNI-1234)" class="studio-input flex-1 px-3 py-1.5 text-xs font-mono uppercase" />
                <button type="submit" class="px-3 py-1.5 rounded-xl bg-emerald-500/15 text-emerald-400 border border-emerald-500/35 text-xs font-bold whitespace-nowrap">Tham gia</button>
              </div>
            </form>

            <div class="space-y-2 max-h-[340px] overflow-y-auto pr-1">
              ${classrooms.map((c) => {
                const act = activeClassroom && Number(activeClassroom.id) === Number(c.id);
                return `
                  <button class="lms-cls-btn w-full text-left p-3 rounded-xl border transition ${act ? 'border-indigo-500/50 bg-indigo-500/12' : 'surface-subtle hover:border-[var(--border-accent)]'}" data-id="${c.id}">
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-sm font-bold text-theme-primary truncate">${escapeHtml(c.name)}</span>
                      <span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-400 font-mono text-[10px] font-bold">${escapeHtml(c.code || '')}</span>
                    </div>
                  </button>
                `;
              }).join('') || `<div class="text-xs text-theme-muted text-center py-4">Chưa tham gia lớp học nào.</div>`}
            </div>
          </div>

          <div class="lg:col-span-8 glass-card p-5 space-y-4" id="lms-detail-pane">
            <div class="text-center py-12 text-sm text-theme-muted">Chọn 1 lớp học bên trái hoặc tạo lớp mới để giao đề <code>.docx / .csv / .txt</code> và xem Bảng điểm.</div>
          </div>
        </div>
      `;

      document.getElementById('lms-create-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const name = document.getElementById('lms-class-name')?.value?.trim();
        if (!name) return;
        try {
          const data = await window.OmniAPI.post('/api/lms/classrooms', { name });
          activeClassroom = data.classroom || data;
          window.OmniSFX?.play('success');
          toast(`Đã tạo lớp! Mã mời: ${activeClassroom.code || ''}`, 'success');
          await renderLmsTab();
          if (activeClassroom?.id) loadClassroomDetail(activeClassroom.id);
        } catch (err) {
          toast(err.message, 'error');
        }
      });

      document.getElementById('lms-join-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const code = document.getElementById('lms-join-code')?.value?.trim();
        if (!code) return;
        try {
          const data = await window.OmniAPI.post('/api/lms/classrooms/join', { code });
          activeClassroom = data.classroom || data;
          window.OmniSFX?.play('success');
          toast('Đã tham gia lớp học!', 'success');
          await renderLmsTab();
          if (activeClassroom?.id) loadClassroomDetail(activeClassroom.id);
        } catch (err) {
          toast(err.message, 'error');
        }
      });

      host.querySelectorAll('.lms-cls-btn').forEach((btn) => {
        btn.addEventListener('click', () => loadClassroomDetail(Number(btn.dataset.id)));
      });

      if (activeClassroom?.id) loadClassroomDetail(activeClassroom.id);
      else if (classrooms.length) loadClassroomDetail(classrooms[0].id);

      renderLucide();
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Lớp học LMS: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function loadClassroomDetail(classId) {
    const pane = document.getElementById('lms-detail-pane');
    if (!pane) return;
    pane.innerHTML = `<div class="p-6 text-xs text-theme-muted">Đang tải chi tiết lớp học...</div>`;

    try {
      const res = await window.OmniAPI.get(`/api/lms/classrooms/${classId}`);
      const cls = res.classroom || res;
      activeClassroom = cls;
      const members = res.members || cls.members || [];
      const assessments = res.assessments || cls.assessments || [];
      const onlineCnt = Number(res.online_count ?? members.filter((m) => m.is_online).length);
      const onlineSummary = members
        .filter((m) => m.is_online)
        .slice(0, 3)
        .map((m) => `${m.display_name || m.username || 'Học viên'}: ${m.current_activity}`)
        .join(' • ');

      pane.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
          <div>
            <div class="flex flex-wrap items-center gap-2 text-xs font-mono">
              <span class="text-indigo-500">Mã lớp: <strong>${escapeHtml(cls.code || '')}</strong> • ${members.length} thành viên</span>
              <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 font-semibold">
                🟢 ${onlineCnt} học sinh đang online${onlineSummary ? ` (${escapeHtml(onlineSummary)})` : ''}
              </span>
            </div>
            <h3 class="text-lg font-extrabold text-theme-primary mt-1">${escapeHtml(cls.name)}</h3>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button id="lms-qr-btn" class="px-3.5 py-2 rounded-xl surface-subtle hairline-border hover:border-carbon text-xs font-bold text-theme-primary whitespace-nowrap">
              📱 Mã QR vào lớp
            </button>
            <button id="lms-csv-btn" class="px-3.5 py-2 rounded-xl bg-emerald-500/15 text-emerald-600 border border-emerald-500/35 text-xs font-bold hover:bg-emerald-500/25 whitespace-nowrap">
              ⬇ Tải Bảng Điểm (.CSV)
            </button>
          </div>
        </div>

        <!-- Smart Upload + Preview Assessment (.docx/.pdf/.csv/.txt) -->
        <form id="lms-upload-form" class="p-4 rounded-2xl surface-subtle space-y-2.5">
          <div class="text-xs font-extrabold text-theme-primary">📤 Giáo viên nạp đề thi thông minh (.docx, .pdf, .csv, .txt)</div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input id="lms-ass-title" type="text" required placeholder="Tên bài kiểm tra (vd: Đề 15 phút Unit 4)" class="studio-input px-3 py-2 text-xs sm:col-span-2" />
            <input id="lms-ass-mins" type="number" min="5" max="120" value="15" class="studio-input px-3 py-2 text-xs font-mono" title="Thời gian làm bài (phút)" />
          </div>
          <div class="flex flex-col sm:flex-row gap-2 items-stretch sm:items-center">
            <input id="lms-ass-file" type="file" accept=".docx,.pdf,.csv,.txt" required class="studio-input flex-1 p-1.5 text-xs" />
            <button type="submit" id="lms-parse-btn" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">🔍 Phân tích &amp; Xem trước đề</button>
          </div>
          <div id="lms-preview-editor" class="hidden pt-3 border-t border-[var(--border-glass)] space-y-2.5"></div>
        </form>

        <!-- Assessments List -->
        <div class="space-y-2.5">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Bài kiểm tra trong lớp (${assessments.length})</div>
          ${assessments.map((a) => `
            <div class="p-3.5 rounded-xl surface-subtle flex flex-wrap items-center justify-between gap-3">
              <div>
                <div class="text-sm font-bold text-theme-primary">${escapeHtml(a.title)}</div>
                <div class="text-[11px] font-mono text-theme-muted">${a.time_limit_mins || 15} phút • Chống gian lận rời tab + Giám thị LUMIX</div>
              </div>
              <button class="lms-take-btn btn-primary-gradient px-4 py-1.5 text-xs whitespace-nowrap" data-aid="${a.id}">Làm bài thi →</button>
            </div>
          `).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Chưa có bài kiểm tra nào trong lớp này.</div>`}
        </div>

        <!-- 360-Degree Student Progress Table -->
        <div class="space-y-2.5 pt-2 border-t border-[var(--border-glass)]">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Bảng Theo Dõi Tiến Độ Học Tập 360° (${members.length} thành viên)</div>
          <div class="overflow-x-auto rounded-2xl border border-[var(--border-glass)]">
            <table class="w-full text-left text-xs border-collapse">
              <thead class="bg-[var(--bg-subtle)] text-[11px] uppercase font-mono text-theme-muted">
                <tr>
                  <th class="px-3 py-2.5">Học viên</th>
                  <th class="px-3 py-2.5">Trạng thái</th>
                  <th class="px-3 py-2.5">Phút / Chuỗi</th>
                  <th class="px-3 py-2.5">Từ SRS</th>
                  <th class="px-3 py-2.5">Video TB</th>
                  <th class="px-3 py-2.5">Thi IELTS/TOEIC</th>
                  <th class="px-3 py-2.5">Rời tab</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--border-glass)]">
                ${members.map((m) => `
                  <tr class="hover:bg-[var(--bg-hover)]">
                    <td class="px-3 py-2.5 font-semibold text-theme-primary whitespace-nowrap">
                      ${escapeHtml(m.display_name || m.username || `HV #${m.user_id}`)}
                      <span class="text-[10px] font-mono text-theme-muted ml-1">${escapeHtml(m.cefr_level || 'B1')}</span>
                    </td>
                    <td class="px-3 py-2.5 whitespace-nowrap">
                      ${m.is_online
                        ? `<span class="text-emerald-600 font-semibold">🟢 ${escapeHtml(m.current_activity || 'Đang học')}</span>`
                        : `<span class="text-theme-muted">⚪ Ngoại tuyến</span>`}
                    </td>
                    <td class="px-3 py-2.5 font-mono">${m.study_minutes || 0}p · 🔥${m.streak_days || 1}</td>
                    <td class="px-3 py-2.5 font-mono">${m.srs_count || 0} từ</td>
                    <td class="px-3 py-2.5 font-mono">${m.video_avg_score || 0}%</td>
                    <td class="px-3 py-2.5 font-mono">${m.exam_count || 0} bài${m.best_exam_score != null ? ` · THPT ${m.best_exam_score}/10` : ''}</td>
                    <td class="px-3 py-2.5 font-mono ${m.tab_switches_total > 0 ? 'text-rose-500 font-bold' : 'text-theme-muted'}">${m.tab_switches_total || 0}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;

      document.getElementById('lms-qr-btn')?.addEventListener('click', () => {
        const modal = document.getElementById('qr-modal');
        const box = document.getElementById('qr-modal-box');
        if (!modal || !box) return;
        const baseOrigin = 'https://zopalish.id.vn';
      const joinUrl = `${baseOrigin}/?join_class=${encodeURIComponent(cls.code || '')}`;
        const qrImg = `https://api.qrserver.com/v1/create-qr-code/?format=svg&size=240x240&data=${encodeURIComponent(joinUrl)}`;
        box.innerHTML = `
          <div class="space-y-4 text-center">
            <div class="flex items-center justify-between">
              <h3 class="text-base font-extrabold text-theme-primary">Mã QR Vào Lớp Học</h3>
              <button id="qr-close-btn" class="p-1.5 rounded-lg surface-subtle text-theme-muted"><i data-lucide="x" class="w-4 h-4"></i></button>
            </div>
            <div class="text-xs text-theme-muted">${escapeHtml(cls.name)} • Quét QR bằng camera điện thoại để vào thẳng lớp</div>
            <div class="mx-auto w-56 h-56 p-3 rounded-2xl bg-white border border-black/10 flex items-center justify-center shadow-sm">
              <img src="${qrImg}" alt="QR ${escapeHtml(cls.code)}" class="w-full h-full object-contain" />
            </div>
            <div class="font-mono text-lg font-extrabold tracking-widest text-indigo-600">${escapeHtml(cls.code || '')}</div>
            <div class="flex gap-2">
              <input type="text" readonly value="${escapeHtml(joinUrl)}" class="studio-input flex-1 px-3 py-2 text-xs font-mono" />
              <button id="qr-copy-btn" class="px-4 py-2 rounded-xl bg-carbon text-white text-xs font-semibold whitespace-nowrap">Sao chép</button>
            </div>
          </div>
        `;
        modal.classList.remove('hidden');
        modal.classList.add('flex');
        document.getElementById('qr-close-btn')?.addEventListener('click', () => {
          modal.classList.add('hidden');
          modal.classList.remove('flex');
        });
        document.getElementById('qr-copy-btn')?.addEventListener('click', () => {
          navigator.clipboard?.writeText(joinUrl).catch(() => {});
          toast('Đã sao chép đường dẫn tham gia lớp!', 'success');
        });
        renderLucide();
      });

      document.getElementById('lms-csv-btn')?.addEventListener('click', async () => {
        try {
          const csvText = await window.OmniAPI.get(`/api/lms/classrooms/${classId}/gradebook.csv`);
          const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
          const url = URL.createObjectURL(blob);
          const link = document.createElement('a');
          link.href = url;
          link.download = `gradebook_${cls.code || classId}.csv`;
          link.click();
          URL.revokeObjectURL(url);
          toast('Đã tải Bảng điểm CSV!', 'success');
        } catch (err) {
          toast(`Lỗi tải CSV: ${err.message}`, 'error');
        }
      });

      let parsedQuestionsDraft = [];
      const renderPreviewEditor = () => {
        const prev = document.getElementById('lms-preview-editor');
        if (!prev) return;
        prev.classList.remove('hidden');
        prev.innerHTML = `
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-emerald-600">✓ Đã trích xuất ${parsedQuestionsDraft.length} câu hỏi (Chỉnh sửa trước khi xuất bản)</span>
            <button type="button" id="lms-publish-btn" class="px-4 py-1.5 rounded-full bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700">🚀 Xuất bản lên lớp</button>
          </div>
          <div class="space-y-2 max-h-64 overflow-y-auto pr-1">
            ${parsedQuestionsDraft.map((q, qi) => `
              <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] space-y-1.5 text-xs">
                <div class="flex items-center justify-between gap-2">
                  <span class="font-mono font-bold text-indigo-500">Câu ${qi + 1}</span>
                  <button type="button" class="lms-del-q text-rose-500 font-bold" data-qi="${qi}">Xóa</button>
                </div>
                <input type="text" class="lms-edit-prompt studio-input w-full px-2.5 py-1.5 text-xs" data-qi="${qi}" value="${escapeHtml(q.prompt || q.question || '')}" />
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  <input type="text" class="lms-edit-opts studio-input px-2.5 py-1 text-[11px]" data-qi="${qi}" value="${escapeHtml((q.options || []).join(' | '))}" placeholder="Đáp án phân tách bằng |" />
                  <input type="text" class="lms-edit-ans studio-input px-2.5 py-1 text-[11px] font-semibold" data-qi="${qi}" value="${escapeHtml(q.answer || '')}" placeholder="Đáp án đúng" />
                </div>
              </div>
            `).join('')}
          </div>
        `;
        prev.querySelectorAll('.lms-del-q').forEach((b) => b.addEventListener('click', () => {
          parsedQuestionsDraft.splice(Number(b.dataset.qi), 1);
          renderPreviewEditor();
        }));
        prev.querySelectorAll('.lms-edit-prompt').forEach((inp) => inp.addEventListener('input', () => {
          parsedQuestionsDraft[Number(inp.dataset.qi)].prompt = inp.value;
        }));
        prev.querySelectorAll('.lms-edit-opts').forEach((inp) => inp.addEventListener('input', () => {
          parsedQuestionsDraft[Number(inp.dataset.qi)].options = inp.value.split('|').map((x) => x.trim()).filter(Boolean);
        }));
        prev.querySelectorAll('.lms-edit-ans').forEach((inp) => inp.addEventListener('input', () => {
          parsedQuestionsDraft[Number(inp.dataset.qi)].answer = inp.value.trim();
        }));
        document.getElementById('lms-publish-btn')?.addEventListener('click', async () => {
          const titleVal = document.getElementById('lms-ass-title')?.value?.trim() || 'Bài kiểm tra lớp học';
          const minsVal = Number(document.getElementById('lms-ass-mins')?.value || 15);
          if (!parsedQuestionsDraft.length) return toast('Cần ít nhất 1 câu hỏi để xuất bản.', 'warning');
          try {
            await window.OmniAPI.post('/api/lms/assessments/publish', {
              classroom_id: classId,
              title: titleVal,
              time_limit_mins: minsVal,
              questions: parsedQuestionsDraft,
            });
            window.OmniSFX?.play('success');
            toast('Đã xuất bản bài kiểm tra lên lớp!', 'success');
            loadClassroomDetail(classId);
          } catch (err) {
            toast(`Lỗi xuất bản: ${err.message}`, 'error');
          }
        });
      };

      document.getElementById('lms-upload-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const file = document.getElementById('lms-ass-file')?.files?.[0];
        if (!file) return;
        const btn = document.getElementById('lms-parse-btn');
        if (btn) { btn.disabled = true; btn.textContent = 'Đang phân tích đề...'; }
        const fd = new FormData();
        fd.append('file', file);
        try {
          const parsed = await window.OmniAPI.upload('/api/lms/assessments/parse-preview', fd);
          parsedQuestionsDraft = parsed.questions || [];
          window.OmniSFX?.play('click');
          renderPreviewEditor();
          toast(`Đã phân tích ${parsedQuestionsDraft.length} câu — bạn có thể chỉnh sửa trước khi xuất bản!`, 'success');
        } catch (err) {
          toast(`Lỗi đọc tệp đề: ${err.message}`, 'error');
        } finally {
          if (btn) { btn.disabled = false; btn.textContent = '🔍 Phân tích & Xem trước đề'; }
        }
      });

      pane.querySelectorAll('.lms-take-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
          try {
            const detail = await window.OmniAPI.get(`/api/lms/assessments/${btn.dataset.aid}`);
            activeAssessment = detail.assessment || detail;
            renderAntiCheatRunner(document.getElementById('social-subview'));
          } catch (err) {
            toast(err.message, 'error');
          }
        });
      });

      renderLucide();
    } catch (err) {
      pane.innerHTML = `<div class="p-4 text-xs text-rose-400">Lỗi tải chi tiết lớp: ${escapeHtml(err.message)}</div>`;
    }
  }

  function handleVisibilityCheat() {
    if (document.hidden) {
      antiCheatTabSwitches++;
      const badge = document.getElementById('lms-cheat-count');
      if (badge) badge.textContent = String(antiCheatTabSwitches);
      toast(`⚠️ Cảnh báo chống gian lận: Phát hiện rời tab (${antiCheatTabSwitches} lần)`, 'warning');
    }
  }

  function removeAntiCheatListeners() {
    window.isExamLocked = false;
    if (antiCheatBound) {
      document.removeEventListener('visibilitychange', handleVisibilityCheat);
      antiCheatBound = false;
    }
  }

  function renderAntiCheatRunner(host) {
    if (!host || !activeAssessment) return;
    antiCheatTabSwitches = 0;
    removeAntiCheatListeners();
    window.isExamLocked = true;
    document.addEventListener('visibilitychange', handleVisibilityCheat);
    antiCheatBound = true;

    const questions = parseJsonSafe(activeAssessment.questions || activeAssessment.questions_json, []);
    let remSec = (Number(activeAssessment.time_limit_mins) || 15) * 60;
    if (lmsTimerInt) clearInterval(lmsTimerInt);

    host.innerHTML = `
      <div class="glass-card p-6 max-w-3xl mx-auto space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
          <div>
            <button id="lms-exit-exam" class="text-xs font-bold text-theme-muted hover:text-theme-primary mb-1">← Quay lại lớp học</button>
            <h2 class="text-lg font-extrabold text-theme-primary">${escapeHtml(activeAssessment.title)}</h2>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-3 py-1.5 rounded-xl bg-rose-500/15 text-rose-400 border border-rose-500/30 text-xs font-bold whitespace-nowrap">
              👁️ Rời tab: <strong id="lms-cheat-count">0</strong>
            </span>
            <span id="lms-exam-timer" class="px-3 py-1.5 rounded-xl bg-amber-500/15 text-amber-400 font-mono text-xs font-extrabold">${formatDuration(remSec)}</span>
          </div>
        </div>

        <div class="space-y-4">
          ${questions.map((q, idx) => {
            const qid = String(q.id || idx + 1);
            const opts = q.options || q.choices || [];
            return `
              <div class="p-4 rounded-2xl surface-subtle space-y-2">
                <div class="text-sm font-bold text-theme-primary">${idx + 1}. ${escapeHtml(q.question || q.prompt || '')}</div>
                ${opts.length ? `
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    ${opts.map((opt) => `
                      <label class="flex items-center gap-2 p-2.5 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] cursor-pointer text-xs text-theme-secondary">
                        <input type="radio" name="lms_q_${escapeHtml(qid)}" value="${escapeHtml(String(opt))}" class="accent-indigo-600" />
                        <span>${escapeHtml(String(opt))}</span>
                      </label>
                    `).join('')}
                  </div>
                ` : `<input type="text" name="lms_q_${escapeHtml(qid)}" placeholder="Nhập đáp án..." class="studio-input w-full px-3 py-2 text-xs" />`}
              </div>
            `;
          }).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Đề thi chưa có câu hỏi trắc nghiệm.</div>`}
        </div>

        <div id="lms-submit-result"></div>

        <div class="flex justify-end">
          <button id="lms-submit-exam-btn" class="btn-primary-gradient px-6 py-2.5 text-xs sm:text-sm">Nộp Bài Kiểm Tra</button>
        </div>
      </div>
    `;

    lmsTimerInt = setInterval(() => {
      if (remSec > 0) remSec--;
      const el = document.getElementById('lms-exam-timer');
      if (el) el.textContent = formatDuration(remSec);
    }, 1000);

    document.getElementById('lms-exit-exam')?.addEventListener('click', () => {
      activeAssessment = null;
      if (lmsTimerInt) clearInterval(lmsTimerInt);
      removeAntiCheatListeners();
      renderLmsTab();
    });

    document.getElementById('lms-submit-exam-btn')?.addEventListener('click', async () => {
      const answers = {};
      questions.forEach((q, idx) => {
        const qid = String(q.id || idx + 1);
        const r = host.querySelector(`input[name="lms_q_${CSS.escape(qid)}"]:checked`);
        const t = host.querySelector(`input[type="text"][name="lms_q_${CSS.escape(qid)}"]`);
        answers[qid] = r ? r.value : (t ? t.value : '');
      });
      try {
        const res = await window.OmniAPI.post(`/api/lms/assessments/${activeAssessment.id}/submit`, {
          answers,
          tab_switches: antiCheatTabSwitches,
        });
        if (lmsTimerInt) clearInterval(lmsTimerInt);
        removeAntiCheatListeners();
        window.OmniSFX?.play('levelup');
        confetti();
        const box = document.getElementById('lms-submit-result');
        if (box) {
          box.innerHTML = `
            <div class="p-4 rounded-2xl border border-emerald-500/40 bg-emerald-500/10 text-sm font-bold text-emerald-400">
              Đã nộp bài! Điểm: ${res.score ?? 0}/${res.max_score ?? questions.length} • Số lần rời tab ghi nhận: ${antiCheatTabSwitches}
            </div>
          `;
        }
        toast('Đã nộp bài thi LMS thành công!', 'success');
      } catch (err) {
        toast(`Lỗi nộp bài LMS: ${err.message}`, 'error');
      }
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

  async function launchBattleWithCountdown() {
    const stage = document.getElementById('bt-arena-stage');
    if (!stage) return startOfflineBattleFallback();
    for (const num of ['3', '2', '1', 'CHIẾN!']) {
      stage.innerHTML = `
        <div class="p-10 rounded-2xl bg-console text-white text-center space-y-2">
          <div class="text-xs font-mono uppercase tracking-widest text-indigo-400">ARENA VS COUNTDOWN</div>
          <div class="text-5xl font-extrabold tracking-tight animate-bounce">${num}</div>
        </div>
      `;
      await new Promise((r) => setTimeout(r, 450));
    }
    return startOfflineBattleFallback();
  }

  function pingPresence(viewKey) {
    window.OmniAPI?.post?.('/api/lms/presence/ping', { view: viewKey || 'dashboard' }).catch(() => {});
  }

  window.OmniSocialLMS = {
    initPresenceSocket,
    renderSocialView,
    renderBattleOnly,
    renderClassroomOnly,
    switchClassTab,
    cleanupSocialSockets,
    pingPresence,
  };
})();
