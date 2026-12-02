/* ==========================================================================
   OmniEnglish AI V12 — Dedicated US-UK Music & Bilingual Karaoke Studio
   Modes:
     (A) Chill Stream & Synced Bilingual Karaoke (Clickable words -> Cambridge Audio)
     (B) Lyrics Gap-Fill Game (Interactive blank completion with instant scoring)
     (C) Sing / Shadow Along (Live Mic SpeechRecognition accuracy meter)
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, formatDuration, toast, renderLucide } = window.OmniUI;

  let allTracks = [];
  let activeGenre = '';
  let activeCefr = window.OmniState?.globalCefr || '';
  let cefrOverridden = false;
  let searchQuery = '';
  let activeTrack = null;
  let activeMode = 'karaoke'; // karaoke | gapfill | shadow
  let activeLineIdx = -1;
  let loopLineIdx = -1;

  let ytPlayer = null;
  let vinylAudio = null;
  let vinylActx = null;
  let vinylAnalyser = null;
  let vinylVizRaf = null;
  let vinylModeActive = false;
  let syncTimer = null;
  let syncOffsetSec = 0;
  let gapChecked = false;
  let shadowRec = null;
  let shadowActiveIdx = -1;
  let fallbackTriedIds = new Set();
  let neuralKaraokeActive = false;

  const GENRES = ['ALL', 'Pop', 'Ballad', 'Rock', 'R&B', 'Indie', 'EDM', 'Acoustic', 'Soul', 'Classic Rock', 'Movie OST'];

  function stopPlayback() {
    neuralKaraokeActive = false;
    vinylModeActive = false;
    window.OmniMascot?.setMusicBeat?.(false);
    window.OmniTTS?.stop?.();
    if (syncTimer) {
      clearInterval(syncTimer);
      syncTimer = null;
    }
    if (vinylVizRaf) {
      cancelAnimationFrame(vinylVizRaf);
      vinylVizRaf = null;
    }
    if (vinylAudio) {
      try { vinylAudio.pause(); vinylAudio.src = ''; } catch (_) {}
      vinylAudio = null;
    }
    if (ytPlayer && typeof ytPlayer.pauseVideo === 'function') {
      try { ytPlayer.pauseVideo(); } catch (_) {}
    }
    if (shadowRec) {
      try { shadowRec.stop(); } catch (_) {}
      shadowRec = null;
    }
    loopLineIdx = -1;
  }

  function ensureYtApiReady(cb) {
    if (window.YT && window.YT.Player) {
      cb();
      return;
    }
    if (!document.getElementById('yt-iframe-api-script')) {
      const s = document.createElement('script');
      s.id = 'yt-iframe-api-script';
      s.src = 'https://www.youtube.com/iframe_api';
      document.head.appendChild(s);
    }
    const prev = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      if (typeof prev === 'function') {
        try { prev(); } catch (_) {}
      }
      cb();
    };
    setTimeout(() => {
      if (window.YT && window.YT.Player) cb();
    }, 900);
  }

  function activateNeuralKaraokeFallback(slot) {
    if (!activeTrack || !slot) return;
    neuralKaraokeActive = true;
    const lyrics = activeTrack.lyrics || [];
    slot.innerHTML = `
      <div class="w-full h-full flex flex-col items-center justify-center p-5 text-center bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white space-y-3">
        <div class="text-xs font-mono uppercase tracking-wider text-sky-300">Chế độ Audio Karaoke Thông Minh</div>
        <div class="text-base font-bold">${escapeHtml(activeTrack.title)} — ${escapeHtml(activeTrack.artist)}</div>
        <button id="music-neural-play-btn" class="px-4 py-2 rounded-full bg-white text-carbon text-xs font-semibold hover:bg-white/90">▶ Phát Karaoke Đọc Chuẩn</button>
      </div>
    `;
    const playSeq = (idx) => {
      if (!neuralKaraokeActive || idx >= lyrics.length) return;
      activeLineIdx = idx;
      highlightLyricLine(idx);
      window.OmniTTS.playNeuralTts(lyrics[idx].en, 'US', '+0%', () => {
        if (neuralKaraokeActive) playSeq(idx + 1);
      }, lyrics[idx].en);
    };
    document.getElementById('music-neural-play-btn')?.addEventListener('click', () => playSeq(Math.max(0, activeLineIdx)));
  }

  async function activateVinylAudioPlayer(slot) {
    if (!activeTrack || !slot) return;
    stopPlayback();
    vinylModeActive = true;
    const ytId = activeTrack.youtube_id || '';
    const q = `yt_id=${encodeURIComponent(ytId)}&title=${encodeURIComponent(activeTrack.title || '')}&artist=${encodeURIComponent(activeTrack.artist || '')}`;
    let artwork = ytId ? `https://i.ytimg.com/vi/${ytId}/hqdefault.jpg` : '';
    let hasStream = false;
    try {
      const m = await window.OmniAPI.get(`/api/music/meta?${q}`);
      if (m.artwork) artwork = m.artwork;
      hasStream = Boolean(m.has_audio);
    } catch (_) {}

    if (!hasStream) {
      activateNeuralKaraokeFallback(slot);
      return;
    }

    slot.innerHTML = `
      <div class="w-full h-full relative flex flex-col justify-between p-4 text-white overflow-hidden" style="background: radial-gradient(circle at 25% 20%, rgba(99,102,241,0.45), rgba(15,17,21,0.96) 72%);">
        <div class="flex items-center gap-3.5 z-10">
          <div id="music-vinyl-disc" class="w-20 h-20 rounded-full shrink-0 border-4 border-white/20 shadow-2xl relative flex items-center justify-center overflow-hidden vinyl-disc-idle" style="background:#0B0E17;">
            <img src="${escapeHtml(artwork)}" alt="${escapeHtml(activeTrack.title)}" class="w-full h-full object-cover opacity-90" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" />
            <div class="absolute w-5 h-5 rounded-full bg-slate-950 border-2 border-white/70"></div>
          </div>
          <div class="min-w-0 flex-1">
            <div class="text-[10px] font-mono uppercase tracking-wider text-sky-300">Apple Liquid Vinyl Stream</div>
            <div class="text-sm font-bold truncate">${escapeHtml(activeTrack.title)}</div>
            <div class="text-xs text-white/70 truncate">${escapeHtml(activeTrack.artist)}</div>
          </div>
          <button id="music-vinyl-play-btn" class="w-11 h-11 rounded-full bg-white text-carbon font-bold text-sm flex items-center justify-center shadow-lg hover:scale-105 transition shrink-0">▶</button>
        </div>
        <canvas id="music-vinyl-viz" class="w-full h-14 rounded-xl bg-black/25 z-10"></canvas>
        <div class="flex items-center gap-2 text-[11px] font-mono z-10">
          <span id="music-vinyl-cur">00:00</span>
          <input id="music-vinyl-seek" type="range" min="0" max="100" value="0" class="flex-1 accent-sky-400 cursor-pointer" />
          <span id="music-vinyl-dur">${formatDuration(activeTrack.duration_sec || 200)}</span>
        </div>
      </div>
    `;

    const audio = new Audio(`/api/music/audio-stream?${q}`);
    audio.crossOrigin = 'anonymous';
    audio.preload = 'metadata';
    vinylAudio = audio;

    const disc = document.getElementById('music-vinyl-disc');
    const playBtn = document.getElementById('music-vinyl-play-btn');
    const seekEl = document.getElementById('music-vinyl-seek');
    const curEl = document.getElementById('music-vinyl-cur');
    const durEl = document.getElementById('music-vinyl-dur');

    const setupViz = () => {
      if (vinylAnalyser) return;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        vinylActx = vinylActx || new AC();
        if (vinylActx.state === 'suspended') vinylActx.resume();
        const src = vinylActx.createMediaElementSource(audio);
        vinylAnalyser = vinylActx.createAnalyser();
        vinylAnalyser.fftSize = 64;
        src.connect(vinylAnalyser);
        vinylAnalyser.connect(vinylActx.destination);
      } catch (_) {}
    };

    const drawViz = () => {
      const cv = document.getElementById('music-vinyl-viz');
      if (cv && vinylModeActive) {
        const ctx = cv.getContext('2d');
        const w = cv.clientWidth || 320;
        const h = cv.clientHeight || 56;
        if (cv.width !== w) cv.width = w;
        if (cv.height !== h) cv.height = h;
        ctx.clearRect(0, 0, w, h);
        const bins = vinylAnalyser ? new Uint8Array(vinylAnalyser.frequencyBinCount) : null;
        if (bins && vinylAnalyser) vinylAnalyser.getByteFrequencyData(bins);
        const count = 28;
        const bw = (w - 16) / count;
        const playing = !audio.paused;
        for (let i = 0; i < count; i++) {
          const val = bins && playing ? (bins[i % bins.length] / 255) : (playing ? (0.3 + 0.35 * Math.sin(Date.now() * 0.006 + i)) : 0.08);
          const bh = Math.max(4, val * (h - 8));
          ctx.fillStyle = i % 2 === 0 ? 'rgba(56, 189, 248, 0.85)' : 'rgba(129, 140, 248, 0.85)';
          ctx.fillRect(8 + i * bw, h - bh - 4, Math.max(2, bw - 3), bh);
        }
      }
      if (vinylModeActive) vinylVizRaf = requestAnimationFrame(drawViz);
    };
    drawViz();

    const togglePlay = () => {
      setupViz();
      if (audio.paused) {
        audio.play().catch(() => activateNeuralKaraokeFallback(slot));
      } else {
        audio.pause();
      }
    };
    playBtn?.addEventListener('click', togglePlay);
    audio.addEventListener('play', () => {
      if (playBtn) playBtn.textContent = '❚❚';
      disc?.classList.add('vinyl-spinning');
      window.OmniMascot?.setMusicBeat?.(true);
    });
    audio.addEventListener('pause', () => {
      if (playBtn) playBtn.textContent = '▶';
      disc?.classList.remove('vinyl-spinning');
      window.OmniMascot?.setMusicBeat?.(false);
    });
    audio.addEventListener('error', () => activateNeuralKaraokeFallback(slot));
    audio.addEventListener('loadedmetadata', () => {
      if (durEl && Number.isFinite(audio.duration)) durEl.textContent = formatDuration(audio.duration);
    });
    audio.addEventListener('timeupdate', () => {
      const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : (activeTrack.duration_sec || 200);
      if (curEl) curEl.textContent = formatDuration(audio.currentTime);
      if (seekEl) seekEl.value = String(Math.round((audio.currentTime / dur) * 100));
    });
    seekEl?.addEventListener('input', () => {
      const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : (activeTrack.duration_sec || 200);
      audio.currentTime = (Number(seekEl.value) / 100) * dur;
    });
    startLyricSync();
    audio.play().catch(() => {});
  }

  async function handleMusicEmbedError(slot, failedId) {
    if (!activeTrack) return;
    toast('YouTube chặn nhúng — chuyển sang Đĩa Than Liquid Vinyl!', 'info');
    await activateVinylAudioPlayer(slot);
  }

  function mountPlayer(youtubeId, resetFallback = true) {
    const slot = document.getElementById('music-yt-slot');
    if (!slot || !youtubeId) return;
    stopPlayback();
    if (resetFallback) fallbackTriedIds = new Set([youtubeId]);

    const mountId = `music-yt-frame-${Date.now()}`;
    slot.innerHTML = `<div id="${mountId}" class="w-full h-full"></div>`;

    const initNow = () => {
      if (!document.getElementById(mountId)) return;
      try {
        ytPlayer = new window.YT.Player(mountId, {
          videoId: youtubeId,
          width: '100%',
          height: '100%',
          playerVars: { rel: 0, modestbranding: 1, playsinline: 1, enablejsapi: 1 },
          events: {
            onReady: () => startLyricSync(),
            onStateChange: (e) => {
              const st = Number(e?.data);
              window.OmniMascot?.setMusicBeat?.(st === 1);
            },
            onError: (e) => {
              const code = Number(e?.data);
              if ([2, 5, 100, 101, 150].includes(code)) {
                handleMusicEmbedError(slot, youtubeId);
              }
            },
          },
        });
      } catch (_) {
        slot.innerHTML = `<iframe class="w-full h-full" src="https://www.youtube-nocookie.com/embed/${escapeHtml(youtubeId)}?rel=0" title="Music Player" allowfullscreen></iframe>`;
      }
    };

    ensureYtApiReady(initNow);
    startLyricSync();
  }

  function getActivePlaybackTime() {
    if (vinylModeActive && vinylAudio) return Number(vinylAudio.currentTime || 0) + syncOffsetSec;
    if (ytPlayer && typeof ytPlayer.getCurrentTime === 'function') {
      try { return Number(ytPlayer.getCurrentTime() || 0) + syncOffsetSec; } catch (_) {}
    }
    return 0;
  }

  function startLyricSync() {
    if (syncTimer) clearInterval(syncTimer);
    syncTimer = setInterval(() => {
      if (!activeTrack) return;
      if (!vinylModeActive && (!ytPlayer || typeof ytPlayer.getCurrentTime !== 'function')) return;
      const t = getActivePlaybackTime();

      const lyrics = activeTrack.lyrics || [];
      if (!lyrics.length) return;

      if (loopLineIdx >= 0 && lyrics[loopLineIdx]) {
        const curStart = Number(lyrics[loopLineIdx].start || 0);
        const nextStart = lyrics[loopLineIdx + 1] ? Number(lyrics[loopLineIdx + 1].start || curStart + 18) : curStart + 18;
        if (t >= nextStart - 0.35) {
          const seekTarget = Math.max(0, curStart - syncOffsetSec - 0.3);
          if (vinylModeActive && vinylAudio) vinylAudio.currentTime = seekTarget;
          else try { ytPlayer.seekTo(seekTarget, true); } catch (_) {}
        }
      }

      let foundIdx = -1;
      for (let i = 0; i < lyrics.length; i += 1) {
        if (t >= Number(lyrics[i].start || 0) - 0.35) foundIdx = i;
      }
      if (foundIdx !== activeLineIdx) {
        activeLineIdx = foundIdx;
        highlightLyricLine(foundIdx);
      }
    }, 90);
  }

  function highlightLyricLine(idx) {
    document.querySelectorAll('.music-lyric-row').forEach((el) => {
      const isAct = Number(el.dataset.idx) === idx;
      el.classList.toggle('bg-blue-500/10', isAct);
      el.classList.toggle('border-blue-500/40', isAct);
      el.classList.toggle('shadow-sm', isAct);
      if (isAct) {
        el.id = 'music-active-line';
        el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      } else if (el.id === 'music-active-line') {
        el.removeAttribute('id');
      }
    });
  }

  function seekToLine(idx) {
    const lyrics = activeTrack?.lyrics || [];
    const item = lyrics[idx];
    if (!item) return;
    activeLineIdx = idx;
    highlightLyricLine(idx);
    const seekTarget = Math.max(0, Number(item.start || 0) - syncOffsetSec);
    if (vinylModeActive && vinylAudio) {
      vinylAudio.currentTime = seekTarget;
      vinylAudio.play().catch(() => {});
    } else if (ytPlayer && typeof ytPlayer.seekTo === 'function') {
      try {
        ytPlayer.seekTo(seekTarget, true);
        ytPlayer.playVideo?.();
      } catch (_) {}
    }
  }

  function buildGapTarget(line) {
    const phrase = String(line.key_phrase || '').trim();
    const tokens = phrase ? phrase.split(/\s+/).filter(Boolean) : [];
    let target = tokens.length ? tokens[tokens.length - 1].replace(/[^A-Za-z']/g, '') : '';
    if (!target || target.length < 3) {
      const words = String(line.en || '').match(/[A-Za-z]{4,}/g) || [];
      target = words[Math.floor(words.length / 2)] || '';
    }
    return target;
  }

  function renderLyricsModeBody() {
    const body = document.getElementById('music-mode-body');
    if (!body || !activeTrack) return;
    const lyrics = activeTrack.lyrics || [];

    if (activeMode === 'karaoke') {
      body.innerHTML = `
        <div class="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
          ${lyrics.map((ln, idx) => `
            <div class="music-lyric-row p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)] transition-all cursor-pointer ${idx === activeLineIdx ? 'bg-blue-500/10 border-blue-500/40' : ''}" data-idx="${idx}">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0 flex-1 space-y-1">
                  <div class="flex items-center gap-2 flex-wrap">
                    <button class="music-seek-btn font-mono text-[11px] px-2 py-0.5 rounded-full bg-[var(--bg-elevated-solid)] hairline-border text-blue-600" data-idx="${idx}">▶ ${formatDuration(ln.start)}</button>
                    ${ln.key_phrase ? `<span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-fuchsia-500/10 text-fuchsia-600">✨ ${escapeHtml(ln.key_phrase)}</span>` : ''}
                  </div>
                  <div class="text-sm sm:text-base font-semibold text-theme-primary leading-relaxed">${wrapClickableWords(ln.en)}</div>
                  ${ln.vi ? `<div class="text-xs text-theme-muted leading-relaxed">${escapeHtml(ln.vi)}</div>` : ''}
                </div>
                <div class="flex items-center gap-1 shrink-0">
                  <button class="music-tts-slow-btn p-1.5 rounded-lg surface-subtle hover:border-carbon text-xs" data-idx="${idx}" title="Nghe đọc chậm từng từ">🐢</button>
                  <button class="music-loop-btn p-1.5 rounded-lg ${loopLineIdx === idx ? 'bg-carbon text-white' : 'surface-subtle text-theme-muted'} text-xs" data-idx="${idx}" title="Lặp lại câu này">🔁</button>
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      `;

      body.querySelectorAll('.music-seek-btn').forEach((b) => b.addEventListener('click', (e) => {
        e.stopPropagation();
        seekToLine(Number(b.dataset.idx));
      }));
      body.querySelectorAll('.music-tts-slow-btn').forEach((b) => b.addEventListener('click', (e) => {
        e.stopPropagation();
        const ln = lyrics[Number(b.dataset.idx)];
        if (ln) window.OmniTTS.playNeuralTts(ln.en, 'US', '-25%', null, ln.en);
      }));
      body.querySelectorAll('.music-loop-btn').forEach((b) => b.addEventListener('click', (e) => {
        e.stopPropagation();
        const idx = Number(b.dataset.idx);
        loopLineIdx = loopLineIdx === idx ? -1 : idx;
        if (loopLineIdx >= 0) seekToLine(idx);
        renderLyricsModeBody();
      }));
    } else if (activeMode === 'gapfill') {
      gapChecked = false;
      body.innerHTML = `
        <div class="space-y-3">
          <div class="flex items-center justify-between gap-2 text-xs text-theme-muted">
            <span>Bấm ▶ nghe nhạc và điền các từ còn thiếu trong lời bài hát:</span>
            <button id="music-gap-check-btn" class="px-4 py-1.5 rounded-full bg-carbon text-white text-xs font-semibold hover:bg-black/85">Chấm điểm điền từ</button>
          </div>
          <div id="music-gap-score" class="hidden p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs font-bold text-emerald-600"></div>
          <div class="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
            ${lyrics.map((ln, idx) => {
              const target = buildGapTarget(ln);
              const re = target ? new RegExp(`\\b(${target})\\b`, 'i') : null;
              const safeHtml = re
                ? escapeHtml(ln.en).replace(re, `<input type="text" data-answer="${escapeHtml(target)}" placeholder="..." class="music-gap-inp inline-block w-28 mx-1 px-2 py-0.5 rounded-lg bg-[var(--bg-elevated-solid)] border border-[var(--border-strong)] font-mono text-xs text-center text-theme-primary focus:outline-none focus:border-blue-500" />`)
                : escapeHtml(ln.en);
              return `
                <div class="music-lyric-row p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)]" data-idx="${idx}">
                  <div class="flex items-center gap-2 mb-1.5">
                    <button class="music-seek-btn font-mono text-[11px] px-2 py-0.5 rounded-full bg-[var(--bg-elevated-solid)] hairline-border text-blue-600" data-idx="${idx}">▶ ${formatDuration(ln.start)}</button>
                    <span class="text-[11px] text-theme-muted">${escapeHtml(ln.vi || '')}</span>
                  </div>
                  <div class="text-sm font-medium text-theme-primary leading-loose">${safeHtml}</div>
                </div>
              `;
            }).join('')}
          </div>
        </div>
      `;

      body.querySelectorAll('.music-seek-btn').forEach((b) => b.addEventListener('click', () => seekToLine(Number(b.dataset.idx))));
      document.getElementById('music-gap-check-btn')?.addEventListener('click', () => {
        const inputs = [...body.querySelectorAll('.music-gap-inp')];
        if (!inputs.length) return;
        let okCount = 0;
        inputs.forEach((inp) => {
          const ans = (inp.dataset.answer || '').trim().toLowerCase();
          const got = (inp.value || '').trim().toLowerCase();
          const isOk = got === ans;
          if (isOk) okCount += 1;
          inp.classList.remove('border-emerald-500', 'bg-emerald-500/10', 'border-rose-500', 'bg-rose-500/10');
          inp.classList.add(isOk ? 'border-emerald-500' : 'border-rose-500', isOk ? 'bg-emerald-500/10' : 'bg-rose-500/10');
          if (!isOk) inp.title = `Đáp án đúng: ${ans}`;
        });
        const pct = Math.round((okCount / inputs.length) * 100);
        const sc = document.getElementById('music-gap-score');
        if (sc) {
          sc.classList.remove('hidden');
          sc.textContent = `Kết quả: ${okCount}/${inputs.length} từ chính xác (${pct}%)`;
        }
        window.OmniSFX?.play?.(pct >= 70 ? 'success' : 'click');
        gapChecked = true;
      });
    } else if (activeMode === 'shadow') {
      body.innerHTML = `
        <div class="space-y-3">
          <div class="text-xs text-theme-muted">Chọn một câu bất kỳ, nghe giọng mẫu rồi nhấn Mic hát/nhại theo (Shadowing):</div>
          <div class="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
            ${lyrics.map((ln, idx) => `
              <div class="music-lyric-row p-3.5 rounded-2xl surface-subtle border border-[var(--border-glass)] space-y-2" data-idx="${idx}">
                <div class="flex items-start justify-between gap-3">
                  <div class="text-sm font-semibold text-theme-primary leading-relaxed">${wrapClickableWords(ln.en)}</div>
                  <div class="flex items-center gap-1.5 shrink-0">
                    <button class="music-shadow-ref px-2.5 py-1 rounded-full surface-subtle text-[11px] font-bold" data-idx="${idx}">🔊 Mẫu</button>
                    <button class="music-shadow-mic px-3 py-1 rounded-full ${shadowActiveIdx === idx ? 'bg-rose-600 text-white' : 'bg-carbon text-white'} text-[11px] font-semibold" data-idx="${idx}">${shadowActiveIdx === idx ? '⏹ Đang nghe...' : '🎤 Hát theo'}</button>
                  </div>
                </div>
                <div id="music-shadow-res-${idx}" class="hidden text-xs font-mono"></div>
              </div>
            `).join('')}
          </div>
        </div>
      `;

      body.querySelectorAll('.music-shadow-ref').forEach((b) => b.addEventListener('click', () => {
        const ln = lyrics[Number(b.dataset.idx)];
        if (ln) window.OmniTTS.playNeuralTts(ln.en, 'US', '+0%', null, ln.en);
      }));

      body.querySelectorAll('.music-shadow-mic').forEach((b) => b.addEventListener('click', () => {
        const idx = Number(b.dataset.idx);
        const ln = lyrics[idx];
        if (!ln) return;
        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SR) {
          toast('Trình duyệt này chưa hỗ trợ SpeechRecognition (nên dùng Chrome/Edge).', 'info');
          return;
        }
        if (shadowRec) {
          try { shadowRec.stop(); } catch (_) {}
          shadowRec = null;
          shadowActiveIdx = -1;
          renderLyricsModeBody();
          return;
        }
        shadowActiveIdx = idx;
        renderLyricsModeBody();
        const rec = new SR();
        rec.lang = 'en-US';
        rec.interimResults = false;
        let transcript = '';
        rec.onresult = (e) => {
          transcript = e.results?.[0]?.[0]?.transcript || '';
        };
        rec.onend = () => {
          shadowRec = null;
          shadowActiveIdx = -1;
          renderLyricsModeBody();
          const outEl = document.getElementById(`music-shadow-res-${idx}`);
          if (outEl) {
            const targetWords = ln.en.toLowerCase().match(/[a-z']+/g) || [];
            const gotWords = new Set((transcript.toLowerCase().match(/[a-z']+/g) || []));
            const hits = targetWords.filter((w) => gotWords.has(w)).length;
            const pct = targetWords.length ? Math.round((hits / targetWords.length) * 100) : 0;
            outEl.classList.remove('hidden');
            outEl.className = `text-xs font-mono ${pct >= 65 ? 'text-emerald-600' : 'text-amber-600'}`;
            outEl.textContent = transcript
              ? `Khớp ${pct}% • Bạn hát: "${transcript}"`
              : 'Chưa nhận được giọng rõ — hãy bấm Mic và hát lại sát micro hơn nhé.';
          }
        };
        shadowRec = rec;
        try { rec.start(); } catch (_) {}
      }));
    }
    renderLucide();
  }

  function renderActivePlayerSection() {
    const box = document.getElementById('music-player-stage');
    if (!box || !activeTrack) return;

    box.innerHTML = `
      <div class="glass-card p-4 sm:p-6 border border-[var(--border-glass)] space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="min-w-0">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="badge-cefr ${cefrClass(activeTrack.cefr)}">${escapeHtml(activeTrack.cefr || 'B1')}</span>
              <span class="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-fuchsia-500/10 text-fuchsia-600 font-semibold">${escapeHtml(activeTrack.genre)}</span>
              <span class="text-[11px] font-mono text-theme-muted">${escapeHtml(activeTrack.artist)}</span>
            </div>
            <h3 class="text-lg sm:text-xl font-bold text-theme-primary mt-1 truncate">${escapeHtml(activeTrack.title)}</h3>
          </div>
          <div class="flex items-center gap-1.5">
            <button type="button" id="music-vinyl-switch-btn" class="px-3 py-1.5 rounded-full surface-subtle hairline-border text-xs font-semibold text-theme-primary hover:border-carbon">💿 Đĩa Than Vinyl</button>
            <select id="music-speed-sel" class="studio-input px-2.5 py-1.5 text-xs font-mono">
              <option value="0.75">0.75x Chậm</option>
              <option value="0.9">0.90x Vừa</option>
              <option value="1" selected>1.00x Chuẩn</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div class="lg:col-span-5 space-y-3">
            <div class="relative z-0 aspect-video w-full rounded-2xl overflow-hidden bg-black border border-[var(--border-glass)] shadow-md">
              <div id="music-yt-slot" class="w-full h-full"></div>
            </div>
            <div class="liquid-pill-group flex-wrap gap-1">
              <button class="music-mode-tab liquid-pill-btn px-3 py-1.5 rounded-full text-xs font-semibold ${activeMode === 'karaoke' ? 'is-active' : 'text-theme-muted'}" data-mode="karaoke">🎧 Chill &amp; Karaoke</button>
              <button class="music-mode-tab liquid-pill-btn px-3 py-1.5 rounded-full text-xs font-semibold ${activeMode === 'gapfill' ? 'is-active' : 'text-theme-muted'}" data-mode="gapfill">✍️ Điền Từ Lỗ Trống</button>
              <button class="music-mode-tab liquid-pill-btn px-3 py-1.5 rounded-full text-xs font-semibold ${activeMode === 'shadow' ? 'is-active' : 'text-theme-muted'}" data-mode="shadow">🎤 Hát Theo</button>
            </div>
            <div class="flex items-center justify-between gap-2 px-3 py-2 rounded-xl surface-subtle hairline-border text-[11px] font-mono">
              <span class="text-theme-muted">Khớp nhịp lời: <strong id="music-sync-offset-val" class="text-theme-primary">${syncOffsetSec >= 0 ? '+' : ''}${syncOffsetSec.toFixed(1)}s</strong></span>
              <div class="flex items-center gap-1">
                <button type="button" id="music-sync-minus" class="px-2 py-0.5 rounded-lg bg-[var(--bg-elevated-solid)] hairline-border hover:border-carbon">-0.5s</button>
                <button type="button" id="music-sync-reset" class="px-2 py-0.5 rounded-lg bg-[var(--bg-elevated-solid)] hairline-border hover:border-carbon">0s</button>
                <button type="button" id="music-sync-plus" class="px-2 py-0.5 rounded-lg bg-[var(--bg-elevated-solid)] hairline-border hover:border-carbon">+0.5s</button>
              </div>
            </div>
          </div>

          <div class="lg:col-span-7">
            <div id="music-mode-body"></div>
          </div>
        </div>
      </div>
    `;

    mountPlayer(activeTrack.youtube_id);
    renderLyricsModeBody();

    document.getElementById('music-vinyl-switch-btn')?.addEventListener('click', () => {
      const slot = document.getElementById('music-yt-slot');
      if (slot) activateVinylAudioPlayer(slot);
    });
    document.getElementById('music-speed-sel')?.addEventListener('change', (e) => {
      const r = Number(e.target.value || 1);
      if (vinylAudio) vinylAudio.playbackRate = r;
      if (ytPlayer && typeof ytPlayer.setPlaybackRate === 'function') {
        try { ytPlayer.setPlaybackRate(r); } catch (_) {}
      }
    });

    const updateSyncUi = (delta) => {
      syncOffsetSec = delta === null ? 0 : Math.round((syncOffsetSec + delta) * 10) / 10;
      const el = document.getElementById('music-sync-offset-val');
      if (el) el.textContent = `${syncOffsetSec >= 0 ? '+' : ''}${syncOffsetSec.toFixed(1)}s`;
    };
    document.getElementById('music-sync-minus')?.addEventListener('click', () => updateSyncUi(-0.5));
    document.getElementById('music-sync-plus')?.addEventListener('click', () => updateSyncUi(0.5));
    document.getElementById('music-sync-reset')?.addEventListener('click', () => updateSyncUi(null));

    window.OmniUI.mountLiquidPills?.(box);
    box.querySelectorAll('.music-mode-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeMode = btn.dataset.mode || 'karaoke';
        box.querySelectorAll('.music-mode-tab').forEach((b) => {
          const act = b.dataset.mode === activeMode;
          b.className = `music-mode-tab liquid-pill-btn px-3 py-1.5 rounded-full text-xs font-semibold ${act ? 'is-active' : 'text-theme-muted'}`;
        });
        window.OmniUI.mountLiquidPills?.(box);
        renderLyricsModeBody();
      });
    });
  }

  async function selectTrack(trackId) {
    try {
      const res = await window.OmniAPI.get(`/api/music/tracks/${trackId}`);
      if (res && res.track) {
        activeTrack = res.track;
        syncOffsetSec = Number(res.track.sync_offset_sec || 0);
        activeLineIdx = -1;
        loopLineIdx = -1;
        renderActivePlayerSection();
        document.getElementById('music-player-stage')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    } catch (err) {
      toast(err.message || 'Không tải được bài hát', 'error');
    }
  }

  async function fetchAndRenderTracks() {
    const grid = document.getElementById('music-track-grid');
    if (grid) {
      grid.innerHTML = `<div class="col-span-full p-6 text-center text-xs text-theme-muted">Đang lọc bài hát...</div>`;
    }
    try {
      const params = new URLSearchParams();
      if (activeCefr) params.set('cefr', activeCefr);
      if (activeGenre && activeGenre !== 'ALL') params.set('genre', activeGenre);
      if (searchQuery) params.set('q', searchQuery);
      const qs = params.toString();
      const res = await window.OmniAPI.get(`/api/music/tracks${qs ? `?${qs}` : ''}`);
      allTracks = res.tracks || res.items || (Array.isArray(res) ? res : []);
      renderTrackGrid();
    } catch (err) {
      if (grid) {
        grid.innerHTML = `<div class="col-span-full p-6 glass-card text-sm text-rose-600">Lỗi tải kho nhạc: ${escapeHtml(err.message)}</div>`;
      }
    }
  }

  function renderTrackGrid() {
    const grid = document.getElementById('music-track-grid');
    if (!grid) return;

    const countEl = document.getElementById('music-track-count');
    if (countEl) countEl.textContent = `${allTracks.length} bài hát`;
    const totalLabelEl = document.querySelector('#music-glass-filter .glass-cefr-total');
    if (totalLabelEl) totalLabelEl.textContent = `${allTracks.length} bài hát`;

    if (!allTracks.length) {
      grid.innerHTML = `<div class="col-span-full p-8 text-center text-sm text-theme-muted">Không tìm thấy bài hát phù hợp. Hãy thử trình độ, thể loại hoặc dán link YouTube MV phía trên!</div>`;
      return;
    }

    grid.innerHTML = allTracks.map((t) => `
      <button class="music-card text-left p-3.5 rounded-2xl glass-card hairline-border hover:border-carbon transition-all flex items-start gap-3 ${activeTrack && Number(activeTrack.id) === Number(t.id) ? 'ring-2 ring-blue-500/40' : ''}" data-id="${t.id}">
        <div class="w-20 h-14 rounded-xl shrink-0 overflow-hidden bg-gradient-to-br from-indigo-500/20 to-fuchsia-500/20 flex items-center justify-center relative">
          <img src="https://i.ytimg.com/vi/${escapeHtml(t.youtube_id)}/hqdefault.jpg" alt="${escapeHtml(t.title)}" loading="lazy" onerror="window.OmniUI?.svgImgFallback?.(this, this.alt)" class="w-full h-full object-cover" />
        </div>
        <div class="min-w-0 flex-1">
          <div class="flex items-center justify-between gap-1.5">
            <span class="text-[10px] font-mono font-bold text-fuchsia-600 uppercase">${escapeHtml(t.genre)}</span>
            <span class="badge-cefr ${cefrClass(t.cefr)} text-[10px]">${escapeHtml(t.cefr || 'B1')}</span>
          </div>
          <div class="text-sm font-bold text-theme-primary truncate mt-0.5">${escapeHtml(t.title)}</div>
          <div class="text-xs text-theme-muted truncate">${escapeHtml(t.artist)} · ${formatDuration(t.duration_sec)}</div>
        </div>
      </button>
    `).join('');

    grid.querySelectorAll('.music-card').forEach((btn) => {
      btn.addEventListener('click', () => selectTrack(Number(btn.dataset.id)));
    });
  }

  async function renderMusicStudio() {
    const host = document.getElementById('view-music');
    if (!host) return;
    if (!cefrOverridden) {
      activeCefr = window.OmniState?.globalCefr || '';
    }

    const genreSelectHtml = `
      <select id="music-genre-select" class="studio-input px-3 py-1.5 text-xs rounded-full font-semibold" aria-label="Lọc theo thể loại nhạc">
        <option value="" ${!activeGenre ? 'selected' : ''}>Tất cả thể loại</option>
        ${GENRES.filter((g) => g !== 'ALL').map((g) => `<option value="${escapeHtml(g)}" ${activeGenre === g ? 'selected' : ''}>${escapeHtml(g)}</option>`).join('')}
      </select>
    `;

    host.innerHTML = `
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div class="font-mono text-[11px] uppercase tracking-wider text-theme-muted">Acoustic Immersion · Song Ngữ Anh-Việt</div>
          <h2 class="text-2xl sm:text-3xl font-semibold text-theme-primary tracking-[-0.03em]">
            Nghe Nhạc US-UK &amp; Học Qua Bài Hát
          </h2>
          <p class="text-xs sm:text-sm text-theme-muted mt-1">
            Chạm vào bất kỳ từ nào trong lời bài hát để nghe phát âm chuẩn Cambridge UK/US và lưu SRS.
          </p>
        </div>
        <span id="music-track-count" class="font-mono text-xs px-3 py-1 rounded-full surface-subtle hairline-border text-theme-muted">${allTracks.length} bài hát</span>
      </div>

      <!-- Import Custom YouTube Song -->
      <div class="glass-card p-3.5 sm:p-4 border border-[var(--border-glass)] flex flex-col sm:flex-row gap-2.5">
        <input id="music-import-url" type="text" placeholder="Dán link YouTube MV US-UK bất kỳ (vd: https://youtu.be/2Vv-BfVoq4g) để tạo Karaoke song ngữ..." class="studio-input flex-1 px-3.5 py-2 text-xs sm:text-sm" />
        <button id="music-import-btn" class="px-5 py-2 rounded-full bg-carbon text-white text-xs font-semibold hover:bg-black/85 whitespace-nowrap shrink-0">+ Nạp MV YouTube</button>
      </div>

      <!-- Active Player Stage -->
      <div id="music-player-stage"></div>

      <!-- Sticky Glass CEFR + Genre + Search Filter -->
      ${window.OmniUI.renderGlassCefrFilterBar({
        id: 'music-glass-filter',
        activeCefr,
        extraControlsHtml: genreSelectHtml,
        searchValue: searchQuery,
        searchPlaceholder: 'Tìm tên bài hát, ca sĩ...',
        totalLabel: `${allTracks.length} bài hát`,
      })}

      <div id="music-track-grid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3"></div>
    `;

    window.OmniUI.bindGlassCefrFilterBar(host, {
      onCefrChange: (lvl) => {
        activeCefr = lvl;
        cefrOverridden = true;
        fetchAndRenderTracks();
      },
      onSearchChange: (q) => {
        searchQuery = q;
        fetchAndRenderTracks();
      },
    });

    document.getElementById('music-genre-select')?.addEventListener('change', (e) => {
      activeGenre = e.target.value || '';
      fetchAndRenderTracks();
    });

    document.getElementById('music-import-btn')?.addEventListener('click', async () => {
      const inp = document.getElementById('music-import-url');
      const btn = document.getElementById('music-import-btn');
      const url = (inp?.value || '').trim();
      if (!url) return toast('Hãy dán link YouTube MV cần phát.', 'info');
      if (btn) { btn.disabled = true; btn.textContent = 'Đang xử lý...'; }
      try {
        const res = await window.OmniAPI.post('/api/music/import', { url });
        if (res && res.track) {
          activeTrack = res.track;
          renderActivePlayerSection();
          toast(`Đã nạp "${res.track.title}" vào Studio!`, 'success');
          await fetchAndRenderTracks();
        }
      } catch (err) {
        toast(err.message || 'Không nạp được link YouTube.', 'error');
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = '+ Nạp MV YouTube'; }
      }
    });

    await fetchAndRenderTracks();
    if (!activeTrack && allTracks.length) {
      await selectTrack(allTracks[0].id);
    } else if (activeTrack) {
      renderActivePlayerSection();
    }
    renderLucide();
  }

  window.addEventListener('zopalish:cefr-change', (e) => {
    activeCefr = e?.detail?.cefr || '';
    cefrOverridden = false;
    if (window.OmniState?.activeView === 'music') {
      renderMusicStudio();
    }
  });

  window.OmniMusic = {
    renderMusicStudio,
    stopPlayback,
    selectTrack,
  };
})();
