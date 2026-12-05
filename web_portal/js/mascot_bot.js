/* ==========================================================================
   OmniEnglish AI V14 — LUMIX Stationary Zero-Latency Bilingual Voice Entity
   - Strictly stationary bottom-right (zero roaming over text, zero chat popup)
   - Zero window.speechSynthesis (100% Neural MP3 RAM WebAudio)
   - 10 pre-decoded RAM AudioBuffer micro-reactions (0ms ack on speech end)
   - 900ms silence endpointing + parallel clause TTS prefetch + gapless queue
   - Full Barge-in, <200ms 14-route voice nav, beat-sync, 3x combo stardust,
     >20s hesitation nudge (disabled in exam), high-five & Anti-Cheat Proctor
   ========================================================================== */
(function () {
  'use strict';

  const HOST_SIZE = 128;
  const GREETING_TEXT = 'Chào bạn! Mình là Lumix từ Zopalish. Bạn muốn luyện gì hôm nay?';
  const GREETING_URL = `/api/audio/stream?text=${encodeURIComponent(GREETING_TEXT)}&accent=VI&rate=%2B14%25`;
  const PROCTOR_REFUSAL_TEXT = 'Ê đang trong phòng thi nghiêm túc nha, tui làm giám thị chứ hỏng nhắc bài đâu! Cứ chọn theo phán đoán rồi nộp bài xong tui mổ xẻ từng câu cho!';
  const PROCTOR_URL = `/api/audio/stream?text=${encodeURIComponent(PROCTOR_REFUSAL_TEXT)}&accent=VI&rate=%2B14%25`;
  const CHEAT_ASK_RE = /(đáp án|chọn\s*(gì|nào|a|b|c|d)|câu\s*\d+|nghĩa\s*(là\s*)?gì|dịch\s*(giúp|hộ|câu|từ)|gợi ý|mẹo làm câu|hint|answer|which option|translate|what does .* mean)/i;

  const MICRO_REACTIONS = [
    { text: 'Ừm...', accent: 'VI' },
    { text: 'Nghe nè!', accent: 'VI' },
    { text: 'Để xem nào...', accent: 'VI' },
    { text: 'Chờ xíu nha!', accent: 'VI' },
    { text: 'Got it!', accent: 'US' },
    { text: 'Right away!', accent: 'US' },
    { text: 'Hay lắm!', accent: 'VI' },
    { text: 'Chuẩn luôn!', accent: 'VI' },
    { text: 'Oke nè!', accent: 'VI' },
    { text: 'Tuyệt vời!', accent: 'VI' },
  ];

  const VOICE_ROUTE_RULES = [
    { re: /(mầm non|trẻ em|tiểu học|thcs|thpt|lớp\s*\d+|k12|global success)/i, route: 'k12', reply: 'Mở ngay Góc Mầm non và K12 nè!' },
    { re: /(tài liệu|đề cương|bí kíp|study guide)/i, route: 'study-guides', reply: 'Đây là Kho Tài liệu và Đề cương trọng tâm.' },
    { re: /(phòng thi|thi thử|ielts|toeic|aptis|thptqg)/i, route: 'exams', reply: 'Đưa bạn vào Phòng thi thật ngay!' },
    { re: /(sửa câu|nâng band|chấm bài|red pen)/i, route: 'ai-clinic', reply: 'Mở Xưởng Sửa câu AI Red-Pen ngay.' },
    { re: /(video|youtube|chép chính tả)/i, route: 'youtube', reply: 'Mở Luyện Video YouTube nha!' },
    { re: /(phát âm|khẩu hình|ipa|âm tiết)/i, route: 'ipa', reply: 'Vào Phòng 44 âm IPA chuẩn bản xứ nè.' },
    { re: /(nhạc|us-uk|bài hát|karaoke|lyrics)/i, route: 'music', reply: 'Bật ngay Studio Nhạc US-UK!' },
    { re: /(truyện|gutenberg|đọc sách)/i, route: 'stories', reply: 'Mở Thư viện Truyện song ngữ nhé.' },
    { re: /(podcast|bbc|voa|ted)/i, route: 'podcasts', reply: 'Vào Podcast chuẩn bản ngữ nè.' },
    { re: /(từ vựng|thẻ srs|ôn tập|flashcard|261)/i, route: 'vocab', reply: 'Vào Kho Từ vựng và Ôn thẻ ngay!' },
    { re: /(đấu|1v1|thách đấu|arena)/i, route: 'battle', reply: 'Vào Đấu trường 1v1 thôi nào!' },
    { re: /(lớp học|classroom|điểm danh)/i, route: 'classroom', reply: 'Mở Lớp học trực tuyến nhé!' },
    { re: /(gói|thành viên|nâng cấp|pro|promax|vietqr)/i, route: 'pricing', reply: 'Xem các Gói thành viên Zopalish nha.' },
    { re: /(tổng quan|trang chủ|home|dashboard)/i, route: 'dashboard', reply: 'Quay về Tổng quan ngay!' },
  ];

  let hostEl = null;
  let coreEl = null;
  let canvasEl = null;
  let ctx2d = null;
  let whisperEl = null;
  let srsBtnEl = null;
  let whisperTimer = null;

  let mood = 'idle'; // idle | listening | thinking | speaking | combo | gibberish | highfive
  let voiceActive = false;
  let musicBeatActive = false;
  let recognition = null;
  let history = [];
  let streamAbortCtrl = null;
  let lastActionAt = Date.now();
  let hesitationNotified = false;
  let stardust = [];

  // WebAudio graph + RAM caches
  let audioCtx = null;
  let analyser = null;
  let freqData = null;
  let currentSource = null;
  let greetingDecoded = null;
  let proctorDecoded = null;
  let microReactionBuffers = [];
  let prewarmStarted = false;
  let playbackGeneration = 0;
  let orbPulseUntil = 0;

  function triggerOrbPulse(ms = 460) {
    orbPulseUntil = performance.now() + ms;
  }

  function ensureAudioGraph() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!audioCtx) {
      audioCtx = new AC();
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.78;
      analyser.connect(audioCtx.destination);
      freqData = new Uint8Array(analyser.frequencyBinCount);
    }
    if (audioCtx.state === 'suspended') {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  async function decodeToRamBuffer(url) {
    const ac = ensureAudioGraph();
    if (!ac) return null;
    try {
      const r = await fetch(url);
      if (!r.ok) return null;
      const ab = await r.arrayBuffer();
      return await ac.decodeAudioData(ab);
    } catch (_) {
      return null;
    }
  }

  function prewarmAudioBuffers() {
    if (prewarmStarted) return;
    prewarmStarted = true;
    decodeToRamBuffer(GREETING_URL).then((b) => { if (b) greetingDecoded = b; });
    decodeToRamBuffer(PROCTOR_URL).then((b) => { if (b) proctorDecoded = b; });
    Promise.all(
      MICRO_REACTIONS.map((m) =>
        decodeToRamBuffer(`/api/audio/stream?text=${encodeURIComponent(m.text)}&accent=${m.accent}&rate=%2B14%25`)
      )
    ).then((arr) => {
      microReactionBuffers = arr.filter(Boolean);
    });
  }

  function playDecodedImmediate(decoded, gen) {
    const ac = ensureAudioGraph();
    if (!ac || !decoded || gen !== playbackGeneration) return Promise.resolve();
    return new Promise((resolve) => {
      try {
        const src = ac.createBufferSource();
        src.buffer = decoded;
        src.connect(analyser);
        currentSource = src;
        src.onended = () => {
          if (currentSource === src) currentSource = null;
          resolve();
        };
        src.start(0);
      } catch (_) {
        resolve();
      }
    });
  }

  function playInstantMicroAck(gen) {
    if (!microReactionBuffers.length) return;
    const buf = microReactionBuffers[Math.floor(Math.random() * microReactionBuffers.length)];
    if (!buf) return;
    const ac = ensureAudioGraph();
    if (!ac || gen !== playbackGeneration) return;
    try {
      const src = ac.createBufferSource();
      src.buffer = buf;
      src.connect(analyser);
      currentSource = src;
      src.onended = () => { if (currentSource === src) currentSource = null; };
      src.start(0);
    } catch (_) {}
  }

  function showWhisper(text, ms = 2600) {
    if (!whisperEl || !text) return;
    whisperEl.textContent = String(text);
    whisperEl.classList.add('visible');
    if (whisperTimer) clearTimeout(whisperTimer);
    if (ms > 0) {
      whisperTimer = setTimeout(() => whisperEl?.classList.remove('visible'), ms);
    }
  }

  function setMood(newMood = 'idle', whisperText = '', durationMs = 2600) {
    mood = String(newMood || 'idle');
    if (whisperText) showWhisper(whisperText, durationMs);
  }

  function spawnStardust(count = 16, gold = true) {
    for (let i = 0; i < count; i += 1) {
      const ang = (Math.PI * 2 * i) / count + Math.random() * 0.4;
      const spd = 1.1 + Math.random() * 2.2;
      stardust.push({
        x: HOST_SIZE / 2,
        y: HOST_SIZE / 2,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 0.6,
        life: 1,
        color: gold ? (i % 2 ? '#FBBF24' : '#34D399') : '#38BDF8',
      });
    }
  }

  function celebrateCombo(streak = 3) {
    if (window.isExamLocked) return;
    mood = 'combo';
    spawnStardust(22, true);
    showWhisper(`Combo ${streak}x xuất sắc!`, 2600);
    window.OmniSFX?.play?.('success');
    setTimeout(() => { if (!voiceActive && mood === 'combo') mood = 'idle'; }, 2400);
  }

  function highFive(msg = 'Hoàn thành bài xuất sắc!') {
    mood = 'highfive';
    spawnStardust(26, false);
    showWhisper(msg, 3200);
    window.OmniSFX?.play?.('success');
    setTimeout(() => { if (!voiceActive && mood === 'highfive') mood = 'idle'; }, 2800);
  }

  function setMusicBeat(active) {
    musicBeatActive = Boolean(active);
    if (musicBeatActive && !voiceActive) {
      showWhisper('Đang bắt nhịp US-UK ✨', 1800);
    }
  }

  async function checkEntryGreetingAndSRS() {
    if (sessionStorage.getItem('omni_lumix_greeted')) return;
    sessionStorage.setItem('omni_lumix_greeted', '1');
    try {
      const data = await window.OmniAPI?.get?.('/api/srs/due?limit=5');
      const due = Number(data?.due_count || data?.cards?.length || 0);
      if (due > 0 && hostEl) {
        if (!srsBtnEl) {
          srsBtnEl = document.createElement('button');
          srsBtnEl.type = 'button';
          srsBtnEl.className = 'lumix-srs-pill';
          srsBtnEl.textContent = `Đến giờ ôn tập (${due} thẻ)!`;
          srsBtnEl.addEventListener('click', () => {
            srsBtnEl.remove();
            srsBtnEl = null;
            window.OmniRouter?.go?.('vocab');
          });
          hostEl.appendChild(srsBtnEl);
          setTimeout(() => { srsBtnEl?.remove(); srsBtnEl = null; }, 12000);
        }
      } else {
        showWhisper('Chào bạn! Chạm Lumix để luyện nói', 3000);
      }
    } catch (_) {
      showWhisper('Chào bạn! Chạm Lumix để luyện nói', 2600);
    }
  }

  function getActiveContext() {
    const view = window.OmniState?.activeView || 'dashboard';
    let title = '';
    const activeSec = document.querySelector('.ws-panel.ws-active');
    if (activeSec) {
      const h = activeSec.querySelector('h1, h2, h3');
      if (h) title = h.textContent.trim().slice(0, 140);
    }
    const upg = document.getElementById('upgrade-input');
    if (view === 'ai-clinic' && upg && upg.value.trim()) {
      title = upg.value.trim().slice(0, 180);
    }
    return { view, title, exam_locked: Boolean(window.isExamLocked) };
  }

  function stopVoiceAudioOnly() {
    playbackGeneration += 1;
    if (currentSource) {
      try { currentSource.stop(); } catch (_) {}
      currentSource = null;
    }
  }

  function bargeInStopAudio() {
    stopVoiceAudioOnly();
    if (streamAbortCtrl) {
      try { streamAbortCtrl.abort(); } catch (_) {}
      streamAbortCtrl = null;
    }
  }

  function stopVoiceSession(silent = false) {
    voiceActive = false;
    bargeInStopAudio();
    if (recognition) {
      try { recognition.onend = null; recognition.stop(); } catch (_) {}
      recognition = null;
    }
    mood = 'idle';
    if (!silent) showWhisper('Đã tắt Micro Lumix', 1400);
  }

  async function fetchSegmentBuffer(text, lang, signal) {
    const accent = lang === 'vi' ? 'VI' : 'US';
    const url = `/api/audio/stream?text=${encodeURIComponent(text)}&accent=${accent}&rate=%2B14%25`;
    try {
      const resp = await fetch(url, signal ? { signal } : undefined);
      if (!resp.ok) return null;
      return await resp.arrayBuffer();
    } catch (_) {
      return null;
    }
  }

  function matchLocalVoiceRoute(transcript) {
    for (const rule of VOICE_ROUTE_RULES) {
      if (rule.route === 'pricing' && !window.MONETIZATION_ENABLED) continue;
      if (rule.re.test(transcript)) return rule;
    }
    return null;
  }

  async function askLumixVoice(transcript) {
    if (!transcript || !voiceActive) return;
    bargeInStopAudio();
    const gen = playbackGeneration;
    const locked = Boolean(window.isExamLocked);

    if (locked && CHEAT_ASK_RE.test(transcript)) {
      mood = 'gibberish';
      triggerOrbPulse(420);
      showWhisper(PROCTOR_REFUSAL_TEXT, 3200);
      if (proctorDecoded) {
        await playDecodedImmediate(proctorDecoded, gen);
      } else {
        const ab = await fetchSegmentBuffer(PROCTOR_REFUSAL_TEXT, 'vi');
        const ac = ensureAudioGraph();
        if (ab && ac && gen === playbackGeneration) {
          try { await playDecodedImmediate(await ac.decodeAudioData(ab), gen); } catch (_) {}
        }
      }
      if (gen === playbackGeneration && voiceActive) startListeningCycle();
      return;
    }

    // <200ms local voice routing across all 14 routes (when not locked in exam)
    if (!locked && /(mở|vào|chuyển|đi tới|xem|bật|quay về)/i.test(transcript)) {
      const hit = matchLocalVoiceRoute(transcript);
      if (hit) {
        mood = 'speaking';
        triggerOrbPulse(420);
        showWhisper(hit.reply, 2000);
        window.OmniRouter?.go?.(hit.route);
        const ab = await fetchSegmentBuffer(hit.reply, 'vi');
        const ac = ensureAudioGraph();
        if (ab && ac && gen === playbackGeneration) {
          try { await playDecodedImmediate(await ac.decodeAudioData(ab), gen); } catch (_) {}
        }
        if (gen === playbackGeneration && voiceActive) startListeningCycle();
        return;
      }
    }

    // 0ms instant micro-reaction ack + orb pulse while LLM streams first clause
    triggerOrbPulse(480);
    playInstantMicroAck(gen);
    mood = 'thinking';
    showWhisper(locked ? '⚡ Giám thị đang phản hồi...' : '⚡ Lumix đang trả lời...', 0);

    const ctrl = new AbortController();
    streamAbortCtrl = ctrl;
    const audioPromiseQueue = [];
    let streamDone = false;
    let fullReply = '';
    let queueWake = null;
    const wakeQueue = () => {
      if (queueWake) {
        const fn = queueWake;
        queueWake = null;
        fn();
      }
    };

    const pumpAudio = (async () => {
      const ac = ensureAudioGraph();
      while ((audioPromiseQueue.length > 0 || !streamDone) && gen === playbackGeneration && voiceActive) {
        if (audioPromiseQueue.length === 0) {
          await new Promise((r) => { queueWake = r; });
          continue;
        }
        const entry = audioPromiseQueue.shift();
        const rawBuf = await entry.bufPromise;
        if (!rawBuf || gen !== playbackGeneration || !voiceActive) continue;
        mood = 'speaking';
        showWhisper(entry.segment, 0);
        if (ac) {
          try {
            const decoded = await ac.decodeAudioData(rawBuf.slice(0));
            await playDecodedImmediate(decoded, gen);
          } catch (_) {}
        }
      }
    })();

    try {
      const resp = await fetch('/api/ai/mascot-voice-stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: transcript,
          exam_locked: locked,
          context: getActiveContext(),
          history: history.slice(-6),
        }),
        signal: ctrl.signal,
      });

      if (resp.ok && resp.body) {
        const reader = resp.body.getReader();
        const dec = new TextDecoder();
        let leftover = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          leftover += dec.decode(value, { stream: true });
          const lines = leftover.split('\n');
          leftover = lines.pop() || '';
          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) continue;
            try {
              const ev = JSON.parse(trimmed);
              if (ev.segment) {
                // Parallel prefetch TTS the millisecond clause arrives & wake pump immediately
                audioPromiseQueue.push({
                  segment: ev.segment,
                  lang: ev.lang || 'vi',
                  bufPromise: fetchSegmentBuffer(ev.segment, ev.lang || 'vi', ctrl.signal),
                });
                wakeQueue();
              }
              if (ev.done && ev.full_text) fullReply = ev.full_text;
            } catch (_) {}
          }
        }
      }
    } catch (_) {
      // Barge-in abort or transient failure
    } finally {
      if (streamAbortCtrl === ctrl) streamAbortCtrl = null;
      streamDone = true;
      wakeQueue();
    }

    await pumpAudio;
    if (gen === playbackGeneration && voiceActive) {
      if (fullReply) {
        history.push({ role: 'user', content: transcript });
        history.push({ role: 'assistant', content: fullReply });
        if (history.length > 10) history = history.slice(-10);
      }
      startListeningCycle();
    }
  }

  function startListeningCycle() {
    if (!voiceActive) return;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      mood = 'idle';
      showWhisper('Cần Chrome/Edge để dùng Micro trực tiếp', 3200);
      return;
    }
    try {
      if (recognition) {
        recognition.onend = null;
        recognition.stop();
      }
    } catch (_) {}

    const rec = new SR();
    rec.lang = 'vi-VN';
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    rec.continuous = true;

    let finalTranscript = '';
    let latestInterim = '';
    let silenceTimer = null;
    let submitted = false;
    mood = 'listening';
    showWhisper('LUMIX đang nghe (bạn cứ nói tự nhiên)...', 0);

    const finalizeSpeech = () => {
      if (submitted) return;
      const said = (finalTranscript || latestInterim).trim();
      if (said.length < 2) return;
      submitted = true;
      if (silenceTimer) clearTimeout(silenceTimer);
      try { rec.onend = null; rec.stop(); } catch (_) {}
      triggerOrbPulse(480);
      mood = 'thinking';
      showWhisper(window.isExamLocked ? '⚡ Giám thị đang phản hồi...' : '⚡ Đang xử lý tức thì...', 0);
      askLumixVoice(said);
    };

    rec.onresult = (e) => {
      // Full Barge-in if user starts speaking while audio plays or stream is in-flight
      if (currentSource || streamAbortCtrl) bargeInStopAudio();
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finalTranscript += ` ${t}`;
        else interim += t;
      }
      latestInterim = interim;
      const preview = (finalTranscript || interim).trim();
      if (preview) {
        showWhisper(preview, 0);
        if (silenceTimer) clearTimeout(silenceTimer);
        silenceTimer = setTimeout(finalizeSpeech, 900);
      }
    };

    rec.onerror = (ev) => {
      if (!voiceActive) return;
      if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
        stopVoiceSession(true);
        showWhisper('Vui lòng cấp quyền Micro cho trình duyệt', 2800);
      }
    };

    rec.onend = () => {
      if (!voiceActive || submitted) return;
      const said = (finalTranscript || latestInterim).trim();
      if (said.length >= 2) {
        finalizeSpeech();
      } else {
        setTimeout(() => {
          if (voiceActive && mood === 'listening') startListeningCycle();
        }, 250);
      }
    };

    recognition = rec;
    try {
      rec.start();
    } catch (_) {}
  }

  async function toggleVoiceMode() {
    prewarmAudioBuffers();
    // Barge-in: if currently speaking, interrupt and jump straight to listening
    if (voiceActive && (mood === 'speaking' || mood === 'thinking' || currentSource)) {
      bargeInStopAudio();
      startListeningCycle();
      return;
    }
    if (voiceActive) {
      stopVoiceSession(false);
      return;
    }

    voiceActive = true;
    playbackGeneration += 1;
    const gen = playbackGeneration;
    ensureAudioGraph();
    mood = 'speaking';
    showWhisper(GREETING_TEXT, 0);

    try {
      if (greetingDecoded) {
        await playDecodedImmediate(greetingDecoded, gen);
      } else {
        const ab = await fetchSegmentBuffer(GREETING_TEXT, 'vi');
        const ac = ensureAudioGraph();
        if (ab && ac && gen === playbackGeneration && voiceActive) {
          const decoded = await ac.decodeAudioData(ab);
          greetingDecoded = decoded;
          await playDecodedImmediate(decoded, gen);
        }
      }
    } catch (_) {}

    if (gen === playbackGeneration && voiceActive) {
      startListeningCycle();
    }
  }

  function renderOrbCanvas(now) {
    if (!ctx2d || !canvasEl) return;
    const size = HOST_SIZE;
    const cx = size / 2;
    const cy = size / 2;
    ctx2d.clearRect(0, 0, size, size);

    // Subtle GPU float inside stationary frame + hesitation lean
    const practiceViews = ['exams', 'k12', 'vocab', 'ai-clinic', 'youtube', 'battle'];
    const idleSec = (Date.now() - lastActionAt) / 1000;
    const curView = window.OmniState?.activeView || 'dashboard';
    const isHesitating = !window.isExamLocked && !voiceActive && idleSec > 20 && practiceViews.includes(curView);
    if (isHesitating && !hesitationNotified) {
      hesitationNotified = true;
      showWhisper('Cần gợi ý nhẹ câu này không nè?', 3800);
    }

    let amp = 0;
    if (analyser && freqData && (mood === 'speaking' || mood === 'listening')) {
      analyser.getByteFrequencyData(freqData);
      let sum = 0;
      for (let i = 0; i < 16; i += 1) sum += freqData[i];
      amp = Math.min(1, sum / (16 * 155));
    }
    if (musicBeatActive && !voiceActive) {
      amp = Math.max(amp, 0.25 + 0.22 * Math.abs(Math.sin(now * 0.009)));
    } else if (mood === 'listening') {
      amp = Math.max(amp, 0.2 + 0.14 * Math.sin(now * 0.008));
    } else if (mood === 'thinking') {
      amp = Math.max(amp, 0.3 + 0.12 * Math.cos(now * 0.012));
    }
    if (now < orbPulseUntil) {
      const pulseFrac = Math.max(0, (orbPulseUntil - now) / 480);
      amp = Math.max(amp, 0.38 + 0.45 * pulseFrac);
    }

    const baseR = 25 + amp * 5.5 + (isHesitating ? 2 : 0);
    const t = now * 0.0014;

    let pal = window.isExamLocked
      ? ['#F59E0B', '#FB7185', '#FBBF24', '#F43F5E']
      : musicBeatActive
        ? ['#EC4899', '#38BDF8', '#10B981', '#A855F7']
        : ['#38BDF8', '#818CF8', '#2DD4BF', '#C084FC'];
    if (mood === 'listening') pal = ['#2DD4BF', '#06B6D4', '#38BDF8', '#67E8F9'];
    else if (mood === 'speaking') pal = ['#60A5FA', '#C084FC', '#F472B6', '#38BDF8'];
    else if (mood === 'thinking') pal = ['#818CF8', '#A855F7', '#38BDF8', '#6366F1'];
    else if (mood === 'combo' || mood === 'highfive') pal = ['#34D399', '#FBBF24', '#38BDF8', '#10B981'];
    else if (mood === 'gibberish') pal = ['#FB7185', '#F43F5E', '#A855F7', '#FDA4AF'];

    const haloGrad = ctx2d.createRadialGradient(cx, cy, baseR * 0.4, cx, cy, baseR * 2.2);
    haloGrad.addColorStop(0, `${pal[0]}55`);
    haloGrad.addColorStop(0.55, `${pal[3]}22`);
    haloGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx2d.fillStyle = haloGrad;
    ctx2d.beginPath();
    ctx2d.arc(cx, cy, baseR * 2.2, 0, Math.PI * 2);
    ctx2d.fill();

    if (voiceActive || musicBeatActive || amp > 0.08) {
      const rings = (mood === 'speaking' || musicBeatActive) ? 2 : 1;
      for (let rIdx = 0; rIdx < rings; rIdx += 1) {
        const ringR = baseR + 8 + rIdx * 7 + amp * 9;
        ctx2d.beginPath();
        for (let a = 0; a <= Math.PI * 2 + 0.05; a += 0.16) {
          const bin = freqData ? (freqData[Math.floor((a / (Math.PI * 2)) * 16) % 16] / 255) : 0;
          const wave = Math.sin(a * 4 + t * (rIdx ? -4 : 3.5)) * (2.2 + amp * 5 + bin * 5);
          const rr = ringR + wave;
          const px = cx + Math.cos(a) * rr;
          const py = cy + Math.sin(a) * rr;
          if (a === 0) ctx2d.moveTo(px, py);
          else ctx2d.lineTo(px, py);
        }
        ctx2d.closePath();
        ctx2d.strokeStyle = rIdx === 0 ? `${pal[0]}CC` : `${pal[1]}88`;
        ctx2d.lineWidth = rIdx === 0 ? 1.8 : 1.2;
        ctx2d.stroke();
      }
    }

    ctx2d.save();
    ctx2d.beginPath();
    ctx2d.arc(cx, cy, baseR, 0, Math.PI * 2);
    const coreGrad = ctx2d.createRadialGradient(cx - 8, cy - 10, 4, cx, cy, baseR);
    coreGrad.addColorStop(0, '#1E293B');
    coreGrad.addColorStop(0.65, '#0B1020');
    coreGrad.addColorStop(1, '#050814');
    ctx2d.fillStyle = coreGrad;
    ctx2d.fill();
    ctx2d.clip();

    ctx2d.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 4; i += 1) {
      const speedMul = mood === 'thinking' ? 2.4 : (mood === 'speaking' ? 1.7 : 0.9);
      const ang = t * speedMul + i * 1.57;
      const rx = cx + Math.cos(ang * 1.3) * (baseR * 0.42);
      const ry = cy + Math.sin(ang * 0.9 + i) * (baseR * 0.42);
      const blobR = baseR * (0.72 + amp * 0.25);
      const g = ctx2d.createRadialGradient(rx, ry, 1, rx, ry, blobR);
      g.addColorStop(0, `${pal[i]}CC`);
      g.addColorStop(0.55, `${pal[(i + 1) % 4]}55`);
      g.addColorStop(1, 'rgba(0,0,0,0)');
      ctx2d.fillStyle = g;
      ctx2d.beginPath();
      ctx2d.arc(rx, ry, blobR, 0, Math.PI * 2);
      ctx2d.fill();
    }

    ctx2d.globalCompositeOperation = 'source-over';
    const spec = ctx2d.createLinearGradient(cx - baseR, cy - baseR, cx + baseR, cy + baseR);
    spec.addColorStop(0, 'rgba(255,255,255,0.46)');
    spec.addColorStop(0.35, 'rgba(255,255,255,0.06)');
    spec.addColorStop(1, 'rgba(255,255,255,0)');
    ctx2d.fillStyle = spec;
    ctx2d.beginPath();
    ctx2d.ellipse(cx - 5, cy - 9, baseR * 0.68, baseR * 0.42, -0.45, 0, Math.PI * 2);
    ctx2d.fill();
    ctx2d.restore();

    ctx2d.beginPath();
    ctx2d.arc(cx, cy, baseR, 0, Math.PI * 2);
    ctx2d.strokeStyle = voiceActive ? 'rgba(255,255,255,0.65)' : 'rgba(255,255,255,0.34)';
    ctx2d.lineWidth = 1.25;
    ctx2d.stroke();

    // Celebratory stardust particles
    if (stardust.length) {
      for (let i = stardust.length - 1; i >= 0; i -= 1) {
        const p = stardust[i];
        p.x += p.vx;
        p.y += p.vy;
        p.life -= 0.025;
        if (p.life <= 0) {
          stardust.splice(i, 1);
          continue;
        }
        ctx2d.globalAlpha = p.life;
        ctx2d.fillStyle = p.color;
        ctx2d.beginPath();
        ctx2d.arc(p.x, p.y, 2.3, 0, Math.PI * 2);
        ctx2d.fill();
      }
      ctx2d.globalAlpha = 1;
    }

    if (hostEl) {
      const bob = Math.sin(now * 0.0024) * 3.5;
      const leanX = isHesitating ? -5 : 0;
      hostEl.style.transform = `translate3d(${leanX}px, ${bob.toFixed(1)}px, 0)`;
    }
  }

  function loop(now) {
    renderOrbCanvas(now);
    window.requestAnimationFrame(loop);
  }

  let chatDockOpen = false;
  let chatMessagesEl = null;
  let chatDockEl = null;

  function appendChatBubble(role, text) {
    if (!chatMessagesEl || !text) return;
    const row = document.createElement('div');
    row.className = role === 'user'
      ? 'ml-6 px-3 py-2 rounded-2xl rounded-br-sm bg-indigo-600 text-white text-xs leading-relaxed'
      : 'mr-4 px-3 py-2 rounded-2xl rounded-bl-sm bg-white/10 text-slate-100 text-xs leading-relaxed border border-white/10';
    row.textContent = text;
    chatMessagesEl.appendChild(row);
    while (chatMessagesEl.children.length > 24) {
      chatMessagesEl.removeChild(chatMessagesEl.firstChild);
    }
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
  }

  async function askLumixText(promptText) {
    const q = String(promptText || '').trim();
    if (!q) return;
    lastActionAt = Date.now();
    hesitationNotified = false;
    appendChatBubble('user', q);

    const locked = Boolean(window.isExamLocked);
    if (locked && CHEAT_ASK_RE.test(q)) {
      mood = 'gibberish';
      triggerOrbPulse(420);
      showWhisper(PROCTOR_REFUSAL_TEXT, 3400);
      appendChatBubble('assistant', `🔒 Giám thị thi: ${PROCTOR_REFUSAL_TEXT}`);
      if (proctorDecoded) {
        playbackGeneration += 1;
        playDecodedImmediate(proctorDecoded, playbackGeneration);
      }
      return;
    }

    if (!locked && /(mở|vào|chuyển|đi tới|xem|bật|quay về)/i.test(q)) {
      const hit = matchLocalVoiceRoute(q);
      if (hit) {
        mood = 'speaking';
        triggerOrbPulse(380);
        showWhisper(hit.reply, 2000);
        appendChatBubble('assistant', hit.reply);
        window.OmniRouter?.go?.(hit.route);
        return;
      }
    }

    mood = 'thinking';
    triggerOrbPulse(460);
    let reply = '';
    try {
      const resp = await fetch('/api/ai/mascot-voice-stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: q,
          exam_locked: locked,
          context: getActiveContext(),
          history: history.slice(-6),
        }),
      });
      if (resp.ok && resp.body) {
        const reader = resp.body.getReader();
        const dec = new TextDecoder();
        let leftover = '';
        const parts = [];
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          leftover += dec.decode(value, { stream: true });
          const lines = leftover.split('\n');
          leftover = lines.pop() || '';
          for (const line of lines) {
            const t = line.trim();
            if (!t) continue;
            try {
              const ev = JSON.parse(t);
              if (ev.segment) parts.push(ev.segment);
              if (ev.done && ev.full_text) reply = ev.full_text;
            } catch (_) {}
          }
        }
        if (!reply && parts.length) reply = parts.join(' ');
      }
    } catch (_) {}

    if (!reply) {
      reply = locked
        ? 'Đang ở chế độ Giám thị phòng thi — hãy tập trung hoàn thành bài thi nhé!'
        : 'Lumix đã nhận câu hỏi. Bạn có thể nói trực tiếp hoặc hỏi rõ hơn về từ vựng, ngữ pháp nhé!';
    }
    mood = 'speaking';
    appendChatBubble('assistant', reply);
    showWhisper(reply.slice(0, 120), 3200);
    history.push({ role: 'user', content: q });
    history.push({ role: 'assistant', content: reply });
    if (history.length > 10) history = history.slice(-10);

    // Speak crisp rate +14% summary if audio unlocked & short
    if (!window.OmniState?.sfxMuted) {
      const shortSpoken = reply.slice(0, 180);
      const ab = await fetchSegmentBuffer(shortSpoken, 'vi');
      const ac = ensureAudioGraph();
      if (ab && ac) {
        try {
          playbackGeneration += 1;
          await playDecodedImmediate(await ac.decodeAudioData(ab), playbackGeneration);
        } catch (_) {}
      }
    }
    if (!voiceActive) mood = 'idle';
  }

  function createOrbDOM() {
    if (document.getElementById('lumix-orb-host')) return;

    const host = document.createElement('div');
    host.id = 'lumix-orb-host';
    host.className = 'lumix-orb-host';

    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const canvas = document.createElement('canvas');
    canvas.width = HOST_SIZE * dpr;
    canvas.height = HOST_SIZE * dpr;
    canvas.style.width = `${HOST_SIZE}px`;
    canvas.style.height = `${HOST_SIZE}px`;
    canvas.style.pointerEvents = 'none';

    const core = document.createElement('button');
    core.id = 'lumix-orb-core';
    core.type = 'button';
    core.className = 'lumix-orb-core';
    core.setAttribute('aria-label', 'LUMIX AI Voice Assistant — Chạm để nói chuyện trực tiếp');
    core.setAttribute('title', 'Chạm 1 lần để trò chuyện giọng nói với LUMIX');

    const whisper = document.createElement('div');
    whisper.id = 'lumix-whisper';
    whisper.className = 'lumix-whisper';

    const chatBtn = document.createElement('button');
    chatBtn.id = 'lumix-chat-toggle';
    chatBtn.type = 'button';
    chatBtn.className = 'lumix-chat-toggle';
    chatBtn.title = 'Nhắn tin hỏi LUMIX';
    chatBtn.setAttribute('aria-label', 'Mở khung chat LUMIX');
    chatBtn.textContent = '💬';

    const dock = document.createElement('div');
    dock.id = 'lumix-text-dock';
    dock.className = 'lumix-text-dock hidden';
    dock.innerHTML = `
      <div class="px-3.5 py-2.5 bg-white/5 border-b border-white/10 flex items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-cyan-400"></span>
          <span class="text-xs font-bold tracking-tight">LUMIX Dual-Mode AI</span>
        </div>
        <button type="button" id="lumix-chat-close" class="text-xs text-slate-300 hover:text-white px-1.5">✕</button>
      </div>
      <div id="lumix-chat-messages" class="p-3 max-h-56 overflow-y-auto space-y-2">
        <div class="mr-4 px-3 py-2 rounded-2xl rounded-bl-sm bg-white/10 text-slate-100 text-xs leading-relaxed border border-white/10">
          Chào bạn! Bạn có thể <b>chạm Orb để nói (&lt;150ms)</b> hoặc <b>gõ câu hỏi</b> ngay tại đây.
        </div>
      </div>
      <form id="lumix-chat-form" class="p-2.5 border-t border-white/10 flex items-center gap-1.5 bg-black/25">
        <input id="lumix-chat-input" type="text" placeholder="Hỏi LUMIX (từ vựng, ngữ pháp, lộ trình)..." class="flex-1 bg-white/10 border border-white/15 rounded-xl px-2.5 py-1.5 text-xs text-white placeholder-slate-400 outline-none focus:border-cyan-400" />
        <button type="submit" class="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold">Gửi</button>
      </form>
    `;

    host.appendChild(canvas);
    host.appendChild(core);
    host.appendChild(chatBtn);
    host.appendChild(dock);
    host.appendChild(whisper);
    document.body.appendChild(host);

    hostEl = host;
    canvasEl = canvas;
    coreEl = core;
    whisperEl = whisper;
    chatDockEl = dock;
    chatMessagesEl = dock.querySelector('#lumix-chat-messages');
    ctx2d = canvas.getContext('2d');
    if (ctx2d) ctx2d.scale(dpr, dpr);

    chatBtn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      prewarmAudioBuffers();
      chatDockOpen = !chatDockOpen;
      dock.classList.toggle('hidden', !chatDockOpen);
      if (chatDockOpen) dock.querySelector('#lumix-chat-input')?.focus();
    });
    dock.querySelector('#lumix-chat-close')?.addEventListener('click', () => {
      chatDockOpen = false;
      dock.classList.add('hidden');
    });
    dock.querySelector('#lumix-chat-form')?.addEventListener('submit', (ev) => {
      ev.preventDefault();
      const inp = dock.querySelector('#lumix-chat-input');
      const txt = inp?.value?.trim();
      if (!txt) return;
      inp.value = '';
      askLumixText(txt);
    });

    core.addEventListener('pointerenter', () => {
      prewarmAudioBuffers();
      if (!voiceActive) showWhisper('Chạm để nói chuyện với Lumix ✨', 1600);
    });
    core.addEventListener('click', () => {
      lastActionAt = Date.now();
      hesitationNotified = false;
      toggleVoiceMode();
    });

    const resetIdle = () => {
      lastActionAt = Date.now();
      hesitationNotified = false;
    };
    window.addEventListener('pointerdown', resetIdle, { passive: true });
    window.addEventListener('keydown', (e) => {
      resetIdle();
      if (e.key === 'Escape' && voiceActive) stopVoiceSession(false);
    });
  }

  function init() {
    createOrbDOM();
    window.requestAnimationFrame(loop);
    setTimeout(checkEntryGreetingAndSRS, 900);
  }

  window.OmniMascot = {
    init,
    setMood,
    toggleVoiceMode,
    stopVoiceSession,
    setMusicBeat,
    celebrateCombo,
    highFive,
    askText: askLumixText,
  };
})();
