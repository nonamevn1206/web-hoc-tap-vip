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
  let activeBattleRoom = 'arena-1';
  let battleState = { players: [], question: null, round: 0, total: 10, timer: 12, finished: false };
  let battleTimerInt = null;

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

  function cleanupSocialSockets() {
    if (voiceWs) { try { voiceWs.close(); } catch (_) {} voiceWs = null; }
    if (battleWs) { try { battleWs.close(); } catch (_) {} battleWs = null; }
    if (voiceSr) { try { voiceSr.stop(); } catch (_) {} voiceSr = null; }
    if (battleTimerInt) { clearInterval(battleTimerInt); battleTimerInt = null; }
    if (lmsTimerInt) { clearInterval(lmsTimerInt); lmsTimerInt = null; }
    removeAntiCheatListeners();
    voiceTalking = false;
  }

  async function renderSocialView(subTab = null) {
    if (subTab && ['live', 'battle', 'community', 'lms'].includes(subTab)) {
      activeTab = subTab;
    }
    const container = document.getElementById('view-social');
    if (!container) return;

    cleanupSocialSockets();

    container.innerHTML = `
      <div class="glass-card p-6 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 mb-2 whitespace-nowrap">
              <span class="ws-dot online"></span>
              <span>Live WebSocket • Cộng đồng & Lớp học LMS</span>
            </span>
            <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">Phòng Học Live, Đấu Trường 1v1, Cộng Đồng & LMS</h1>
            <p class="text-xs sm:text-sm text-theme-muted mt-1">Luyện nói Push-to-Talk cùng bạn học, đấu từ vựng thời gian thực, chia sẻ sổ tay và thi chống gian lận LMS.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button class="soc-tab-btn pill-tab ${activeTab === 'live' ? 'active' : ''}" data-tab="live">🎙️ Phòng Voice Live</button>
            <button class="soc-tab-btn pill-tab ${activeTab === 'battle' ? 'active' : ''}" data-tab="battle">⚔️ Đấu trường 1v1</button>
            <button class="soc-tab-btn pill-tab ${activeTab === 'community' ? 'active' : ''}" data-tab="community">💬 Cộng đồng & Sổ tay</button>
            <button class="soc-tab-btn pill-tab ${activeTab === 'lms' ? 'active' : ''}" data-tab="lms">🏫 Lớp học LMS</button>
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
    const host = document.getElementById('social-subview');
    if (!host) return;

    host.innerHTML = `
      <div class="glass-card p-6 max-w-4xl mx-auto space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border-glass)]">
          <div>
            <h2 class="text-lg sm:text-xl font-extrabold text-theme-primary">⚔️ Đấu Trường Từ Vựng Trực Tuyến 1v1 / Nhóm</h2>
            <p class="text-xs text-theme-muted mt-0.5">Nhập mã phòng giống bạn bè để thi tốc độ phản xạ từ vựng đồng thời qua WebSocket.</p>
          </div>
          <div class="flex items-center gap-2">
            <input id="bt-room-input" type="text" value="${escapeHtml(activeBattleRoom)}" placeholder="Mã phòng (vd: arena-1)" class="studio-input px-3 py-1.5 text-xs font-mono w-36" />
            <button id="bt-connect-btn" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">Vào Đấu trường</button>
          </div>
        </div>

        <div id="bt-arena-stage" class="space-y-4">
          <div class="p-8 text-center text-sm text-theme-muted">Bấm "Vào Đấu trường" để kết nối phòng thi đấu <code class="font-mono">${escapeHtml(activeBattleRoom)}</code>.</div>
        </div>
      </div>
    `;

    document.getElementById('bt-connect-btn')?.addEventListener('click', () => {
      activeBattleRoom = document.getElementById('bt-room-input')?.value?.trim() || 'arena-1';
      connectBattleRoom(activeBattleRoom);
    });

    connectBattleRoom(activeBattleRoom);
  }

  function connectBattleRoom(roomId) {
    if (battleWs) { try { battleWs.close(); } catch (_) {} }
    if (battleTimerInt) { clearInterval(battleTimerInt); battleTimerInt = null; }

    battleState = { players: [], question: null, round: 0, total: 10, timer: 12, finished: false };
    const stage = document.getElementById('bt-arena-stage');
    if (stage) stage.innerHTML = `<div class="p-6 text-center text-xs text-theme-muted">Đang kết nối WS /ws/battle/${escapeHtml(roomId)}...</div>`;

    try {
      battleWs = new WebSocket(wsUrl(`/ws/battle/${encodeURIComponent(roomId)}`));
      battleWs.onopen = () => {
        drawBattleStage();
      };
      battleWs.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.players || msg.leaderboard || msg.scoreboard || msg.scores) {
            battleState.players = msg.players || msg.leaderboard || msg.scoreboard || Object.entries(msg.scores || {}).map(([name, score]) => ({ name, score }));
          }
          if (msg.type === 'question' && msg.question) {
            battleState.question = msg.question;
            battleState.index = Number(msg.index ?? 0);
            battleState.round = Number(msg.index ?? 0) + 1;
            battleState.total = msg.total || 8;
            battleState.timer = msg.seconds || msg.timer || 12;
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
            if (battleTimerInt) clearInterval(battleTimerInt);
            confetti();
            window.OmniSFX?.play('levelup');
          }
          drawBattleStage();
        } catch (_) {}
      };
      battleWs.onerror = () => {
        startOfflineBattleFallback();
      };
    } catch (_) {
      startOfflineBattleFallback();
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
    try {
      const res = await window.OmniAPI.get('/api/vocab/arena');
      const qs = Array.isArray(res) ? res : (res.questions || res.items || []);
      let idx = 0;
      let myScore = 0;
      let botScore = 0;

      const renderSoloRound = () => {
        if (idx >= Math.min(8, qs.length)) {
          battleState.finished = true;
          battleState.players = [
            { name: 'Bạn', score: myScore },
            { name: 'AI Challenger', score: botScore },
          ];
          drawBattleStage();
          return;
        }
        battleState.question = qs[idx];
        battleState.round = idx + 1;
        battleState.total = Math.min(8, qs.length);
        battleState.players = [
          { name: 'Bạn', score: myScore },
          { name: 'AI Challenger', score: botScore },
        ];
        drawBattleStage((chosenOpt) => {
          const q = qs[idx];
          const corr = q.answer ?? q.correct_option ?? (q.options || [])[q.correct_index];
          if (String(chosenOpt) === String(corr)) {
            myScore += 15;
            window.OmniSFX?.play('combo', 2);
          } else {
            window.OmniSFX?.play('error');
          }
          if (Math.random() > 0.35) botScore += 10;
          idx++;
          setTimeout(renderSoloRound, 450);
        });
      };
      renderSoloRound();
    } catch (_) {}
  }

  function drawBattleStage(localAnswerHandler = null) {
    const stage = document.getElementById('bt-arena-stage');
    if (!stage) return;

    const playersHtml = (battleState.players || [])
      .slice()
      .sort((a, b) => Number(b.score || 0) - Number(a.score || 0))
      .map((p, i) => `
        <div class="px-3 py-2 rounded-xl surface-subtle flex items-center justify-between gap-2 text-xs">
          <span class="font-bold text-theme-primary">${i === 0 ? '🥇' : i === 1 ? '🥈' : '🎯'} ${escapeHtml(p.name || p.username || 'Player')}</span>
          <span class="font-mono font-extrabold text-indigo-400">${p.score || 0} pts</span>
        </div>
      `).join('');

    if (battleState.finished) {
      stage.innerHTML = `
        <div class="p-6 rounded-2xl surface-subtle text-center space-y-4">
          <div class="text-4xl">🏆</div>
          <h3 class="text-xl font-extrabold text-theme-primary">Kết Thúc Trận Đấu!</h3>
          <div class="max-w-sm mx-auto space-y-2">${playersHtml}</div>
          <button id="bt-restart-btn" class="btn-primary-gradient px-5 py-2 text-xs">Đấu trận mới</button>
        </div>
      `;
      document.getElementById('bt-restart-btn')?.addEventListener('click', () => {
        if (battleWs && battleWs.readyState === WebSocket.OPEN) {
          battleWs.send(JSON.stringify({ type: 'start' }));
        } else {
          startOfflineBattleFallback();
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
            <div class="text-sm font-bold text-theme-primary">Phòng đấu sẵn sàng!</div>
            <div class="flex flex-wrap justify-center gap-2">
              <button id="bt-start-ws-btn" class="btn-primary-gradient px-5 py-2.5 text-xs">Bắt đầu Trận Đấu Live</button>
              <button id="bt-start-bot-btn" class="px-4 py-2.5 rounded-xl surface-subtle text-xs font-bold text-theme-primary">Đấu nhanh với AI Bot</button>
            </div>
          </div>
        </div>
      `;
      document.getElementById('bt-start-ws-btn')?.addEventListener('click', () => {
        if (battleWs && battleWs.readyState === WebSocket.OPEN) {
          battleWs.send(JSON.stringify({ type: 'start' }));
        } else {
          startOfflineBattleFallback();
        }
      });
      document.getElementById('bt-start-bot-btn')?.addEventListener('click', startOfflineBattleFallback);
      return;
    }

    const opts = q.options || q.choices || [];
    stage.innerHTML = `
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

      pane.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
          <div>
            <div class="text-xs font-mono text-indigo-400">Mã mời lớp: <strong>${escapeHtml(cls.code || '')}</strong> • ${members.length} thành viên</div>
            <h3 class="text-lg font-extrabold text-theme-primary">${escapeHtml(cls.name)}</h3>
          </div>
          <button id="lms-csv-btn" class="px-3.5 py-2 rounded-xl bg-emerald-500/15 text-emerald-400 border border-emerald-500/35 text-xs font-bold hover:bg-emerald-500/25 whitespace-nowrap">
            ⬇ Tải Bảng Điểm (.CSV)
          </button>
        </div>

        <!-- Upload Assessment (.docx/.csv/.txt) -->
        <form id="lms-upload-form" class="p-4 rounded-2xl surface-subtle space-y-2.5">
          <div class="text-xs font-extrabold text-theme-primary">📤 Giáo viên tải đề thi lên lớp (.docx, .csv, .txt)</div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input id="lms-ass-title" type="text" required placeholder="Tên bài kiểm tra (vd: Đề 15 phút Unit 4)" class="studio-input px-3 py-2 text-xs sm:col-span-2" />
            <input id="lms-ass-mins" type="number" min="5" max="120" value="15" class="studio-input px-3 py-2 text-xs font-mono" title="Thời gian làm bài (phút)" />
          </div>
          <div class="flex flex-col sm:flex-row gap-2 items-stretch sm:items-center">
            <input id="lms-ass-file" type="file" accept=".docx,.csv,.txt" required class="studio-input flex-1 p-1.5 text-xs" />
            <button type="submit" class="btn-primary-gradient px-4 py-2 text-xs whitespace-nowrap">Tải đề & Xuất bản</button>
          </div>
        </form>

        <!-- Assessments List -->
        <div class="space-y-2.5">
          <div class="text-xs font-bold uppercase tracking-wider text-theme-muted">Bài kiểm tra trong lớp (${assessments.length})</div>
          ${assessments.map((a) => `
            <div class="p-3.5 rounded-xl surface-subtle flex flex-wrap items-center justify-between gap-3">
              <div>
                <div class="text-sm font-bold text-theme-primary">${escapeHtml(a.title)}</div>
                <div class="text-[11px] font-mono text-theme-muted">${a.time_limit_mins || 15} phút • Chống gian lận Tab-Switch</div>
              </div>
              <button class="lms-take-btn btn-primary-gradient px-4 py-1.5 text-xs whitespace-nowrap" data-aid="${a.id}">Làm bài thi →</button>
            </div>
          `).join('') || `<div class="p-6 text-center text-xs text-theme-muted">Chưa có bài kiểm tra nào trong lớp này.</div>`}
        </div>
      `;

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

      document.getElementById('lms-upload-form')?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const file = document.getElementById('lms-ass-file')?.files?.[0];
        if (!file) return;
        const fd = new FormData();
        fd.append('classroom_id', String(classId));
        fd.append('title', document.getElementById('lms-ass-title').value.trim());
        fd.append('time_limit_mins', document.getElementById('lms-ass-mins').value || '15');
        fd.append('file', file);
        try {
          await window.OmniAPI.upload('/api/lms/assessments/upload', fd);
          window.OmniSFX?.play('success');
          toast('Đã tải đề kiểm tra lên lớp!', 'success');
          loadClassroomDetail(classId);
        } catch (err) {
          toast(`Lỗi upload đề: ${err.message}`, 'error');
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
    if (antiCheatBound) {
      document.removeEventListener('visibilitychange', handleVisibilityCheat);
      antiCheatBound = false;
    }
  }

  function renderAntiCheatRunner(host) {
    if (!host || !activeAssessment) return;
    antiCheatTabSwitches = 0;
    removeAntiCheatListeners();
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

  window.OmniSocialLMS = {
    initPresenceSocket,
    renderSocialView,
    cleanupSocialSockets,
  };
})();
