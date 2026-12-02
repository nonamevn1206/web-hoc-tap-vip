/* ==========================================================================
   OmniEnglish AI V12 — LUMIX Autonomous Roaming Liquid-Light Prism Orb
   - Zero chat window / zero popup drawer / zero text box
   - 60fps Canvas silk plasma ribbons + WebAudio AnalyserNode frequency rings
   - Autonomous Bézier margin patrol (cursor & input dodge + full drag support)
   - 1-Tap Direct Hands-Free Bilingual Voice (RAM Greeting -> Mic -> Groq Stream -> VI/EN TTS)
   ========================================================================== */
(function () {
  'use strict';

  const HOST_SIZE = 136;
  const CORE_RADIUS = 34; // 68px hit core
  const GREETING_TEXT = 'Chào bạn! Mình là Lumix. Bạn muốn luyện gì hôm nay?';
  const GREETING_URL = `/api/audio/tts?text=${encodeURIComponent(GREETING_TEXT)}&accent=VI&rate=%2B0%25`;

  let hostEl = null;
  let coreEl = null;
  let canvasEl = null;
  let ctx2d = null;
  let whisperEl = null;
  let whisperTimer = null;

  let mood = 'idle'; // idle | listening | thinking | speaking | combo | gibberish
  let voiceActive = false;
  let recognition = null;
  let history = [];
  let streamAbortCtrl = null;

  // WebAudio real-time frequency analyser + pre-warmed AudioBuffer
  let audioCtx = null;
  let analyser = null;
  let freqData = null;
  let currentSource = null;
  let greetingBufferPromise = null;
  let playbackGeneration = 0;

  // Autonomous Bézier roaming + spring physics
  let posX = 0;
  let posY = 0;
  let startX = 0;
  let startY = 0;
  let cp1X = 0;
  let cp1Y = 0;
  let cp2X = 0;
  let cp2Y = 0;
  let targetX = 0;
  let targetY = 0;
  let bezierT = 1;
  let bezierSpeed = 0.0022;
  let pauseUntil = 0;
  let isDragging = false;
  let dragStartDist = 0;
  let dragOffsetX = 0;
  let dragOffsetY = 0;
  let pointerX = -9999;
  let pointerY = -9999;
  let hoverCore = false;
  let rafId = null;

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

  function prewarmGreeting() {
    if (greetingBufferPromise) return;
    greetingBufferPromise = fetch(GREETING_URL)
      .then((r) => (r.ok ? r.arrayBuffer() : null))
      .catch(() => null);
  }

  function clampCoords(x, y) {
    const minX = 10;
    const minY = 66;
    const maxX = Math.max(minX + 10, window.innerWidth - HOST_SIZE - 10);
    const maxY = Math.max(minY + 10, window.innerHeight - HOST_SIZE - (window.innerWidth < 768 ? 78 : 14));
    return [
      Math.max(minX, Math.min(maxX, x)),
      Math.max(minY, Math.min(maxY, y)),
    ];
  }

  function pickNextWaypoint(reason = 'patrol') {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const rightCol = Math.max(16, w - HOST_SIZE - 18);
    const leftSafe = w >= 1024 ? 260 : 14;
    const midBottom = Math.max(80, h - HOST_SIZE - (w < 768 ? 84 : 24));
    const candidates = [
      [rightCol, midBottom],
      [rightCol, Math.round(h * 0.42)],
      [rightCol, 86],
      [Math.round(w * 0.82) - HOST_SIZE / 2, midBottom],
      [leftSafe, midBottom],
      [leftSafe, Math.round(h * 0.62)],
    ];

    // If user is on an active question or prompt card, curiously peek near right margin beside it
    const activeCard = document.querySelector('.exam-q-card:hover, #upgrade-input:focus, #ws-music:not(.hidden) #music-active-line');
    if (activeCard && reason === 'patrol' && Math.random() < 0.45) {
      const rect = activeCard.getBoundingClientRect();
      candidates.unshift([
        Math.min(rightCol, Math.max(leftSafe, rect.right - 26)),
        Math.max(76, Math.min(midBottom, rect.top + 10)),
      ]);
    }

    let chosen = candidates[Math.floor(Math.random() * candidates.length)];
    for (let i = 0; i < candidates.length; i += 1) {
      const c = candidates[Math.floor(Math.random() * candidates.length)];
      const dx = c[0] - posX;
      const dy = c[1] - posY;
      if (Math.hypot(dx, dy) > 110) {
        chosen = c;
        break;
      }
    }

    const [tx, ty] = clampCoords(chosen[0], chosen[1]);
    startX = posX;
    startY = posY;
    targetX = tx;
    targetY = ty;
    const jitterA = (Math.random() - 0.5) * 140;
    const jitterB = (Math.random() - 0.5) * 140;
    cp1X = startX + (targetX - startX) * 0.33 + jitterA;
    cp1Y = startY + (targetY - startY) * 0.33 - jitterB;
    cp2X = startX + (targetX - startX) * 0.66 - jitterA;
    cp2Y = startY + (targetY - startY) * 0.66 + jitterB;
    bezierT = 0;
    bezierSpeed = reason === 'dodge' ? 0.016 : 0.0021;
  }

  function evalCubicBezier(p0, p1, p2, p3, t) {
    const u = 1 - t;
    return (
      u * u * u * p0 +
      3 * u * u * t * p1 +
      3 * u * t * t * p2 +
      t * t * t * p3
    );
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

  function getActiveContext() {
    const view = window.OmniState?.activeView || 'dashboard';
    let title = '';
    const activeSec = document.querySelector('.ws-panel:not(.hidden)');
    if (activeSec) {
      const h = activeSec.querySelector('h1, h2, h3');
      if (h) title = h.textContent.trim().slice(0, 140);
    }
    const upg = document.getElementById('upgrade-input');
    if (view === 'ai-clinic' && upg && upg.value.trim()) {
      title = upg.value.trim().slice(0, 180);
    }
    return { view, title };
  }

  function stopVoiceAudioOnly() {
    playbackGeneration += 1;
    if (currentSource) {
      try { currentSource.stop(); } catch (_) {}
      currentSource = null;
    }
  }

  function stopVoiceSession(silent = false) {
    voiceActive = false;
    stopVoiceAudioOnly();
    if (streamAbortCtrl) {
      try { streamAbortCtrl.abort(); } catch (_) {}
      streamAbortCtrl = null;
    }
    if (recognition) {
      try { recognition.onend = null; recognition.stop(); } catch (_) {}
      recognition = null;
    }
    mood = 'idle';
    if (!silent) showWhisper('Chế độ bay tự do', 1500);
  }

  async function playAudioBytes(arrayBuf, gen) {
    const ac = ensureAudioGraph();
    if (!ac || gen !== playbackGeneration || !voiceActive) return;
    try {
      const decoded = await ac.decodeAudioData(arrayBuf.slice(0));
      if (gen !== playbackGeneration || !voiceActive) return;
      await new Promise((resolve) => {
        const src = ac.createBufferSource();
        src.buffer = decoded;
        src.connect(analyser);
        currentSource = src;
        src.onended = () => {
          if (currentSource === src) currentSource = null;
          resolve();
        };
        src.start(0);
      });
    } catch (_) {
      // Fallback HTMLAudio if decodeAudioData cannot parse buffer
    }
  }

  async function fetchAndPlaySegment(text, lang, gen) {
    if (!text || gen !== playbackGeneration || !voiceActive) return;
    const accent = lang === 'vi' ? 'VI' : 'US';
    const url = `/api/audio/tts?text=${encodeURIComponent(text)}&accent=${accent}&rate=%2B0%25`;
    try {
      const resp = await fetch(url);
      if (!resp.ok) return;
      const buf = await resp.arrayBuffer();
      await playAudioBytes(buf, gen);
    } catch (_) {}
  }

  async function askLumixVoice(transcript) {
    if (!transcript || !voiceActive) return;
    const gen = playbackGeneration;
    mood = 'thinking';
    showWhisper('Đang suy nghĩ...', 0);

    streamAbortCtrl = new AbortController();
    const segQueue = [];
    let streamDone = false;
    let fullReply = '';

    const pumpAudio = (async () => {
      while ((segQueue.length > 0 || !streamDone) && gen === playbackGeneration && voiceActive) {
        if (segQueue.length === 0) {
          await new Promise((r) => setTimeout(r, 35));
          continue;
        }
        const item = segQueue.shift();
        mood = 'speaking';
        showWhisper(item.segment, 0);
        await fetchAndPlaySegment(item.segment, item.lang, gen);
      }
    })();

    try {
      const resp = await fetch('/api/ai/mascot-voice-stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: transcript,
          context: getActiveContext(),
          history: history.slice(-6),
        }),
        signal: streamAbortCtrl.signal,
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
                segQueue.push({ segment: ev.segment, lang: ev.lang || 'vi' });
              }
              if (ev.done && ev.full_text) fullReply = ev.full_text;
            } catch (_) {}
          }
        }
      }
    } catch (_) {
      // Aborted or transient network issue
    } finally {
      streamDone = true;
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
      showWhisper('Cần Chrome/Edge để bật Mic trực tiếp', 3200);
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
    rec.continuous = false;

    let finalTranscript = '';
    mood = 'listening';
    showWhisper('LUMIX đang nghe bạn...', 0);

    rec.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finalTranscript += ` ${t}`;
        else interim += t;
      }
      const preview = (finalTranscript || interim).trim();
      if (preview) showWhisper(preview, 0);
    };

    rec.onerror = (ev) => {
      if (!voiceActive) return;
      if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
        stopVoiceSession(true);
        showWhisper('Vui lòng cấp quyền Micro', 2800);
      }
    };

    rec.onend = () => {
      if (!voiceActive) return;
      const said = finalTranscript.trim();
      if (said.length >= 2) {
        askLumixVoice(said);
      } else {
        // Silent pause -> gently stay ready in Voice Listening mode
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
      let rawBuf = greetingBufferPromise ? await greetingBufferPromise : null;
      if (!rawBuf) {
        const r = await fetch(GREETING_URL);
        if (r.ok) rawBuf = await r.arrayBuffer();
      }
      if (rawBuf && gen === playbackGeneration && voiceActive) {
        await playAudioBytes(rawBuf, gen);
      }
    } catch (_) {}

    if (gen === playbackGeneration && voiceActive) {
      startListeningCycle();
    }
  }

  function updatePhysics(now) {
    if (!isDragging) {
      // Cursor & focused input avoidance while silent roaming
      if (!voiceActive && now > pauseUntil) {
        const centerX = posX + HOST_SIZE / 2;
        const centerY = posY + HOST_SIZE / 2;
        if (!hoverCore && Math.hypot(pointerX - centerX, pointerY - centerY) < 92) {
          pickNextWaypoint('dodge');
        } else if (bezierT >= 1) {
          pauseUntil = now + 2200 + Math.random() * 2400;
          pickNextWaypoint('patrol');
        }
      }

      if (bezierT < 1 && now >= pauseUntil) {
        bezierT = Math.min(1, bezierT + bezierSpeed);
        const eased = bezierT < 0.5
          ? 2 * bezierT * bezierT
          : 1 - Math.pow(-2 * bezierT + 2, 2) / 2;
        posX = evalCubicBezier(startX, cp1X, cp2X, targetX, eased);
        posY = evalCubicBezier(startY, cp1Y, cp2Y, targetY, eased);
      }
    }

    if (hostEl) {
      const bob = isDragging ? 0 : Math.sin(now * 0.0026) * 4.5;
      hostEl.style.transform = `translate3d(${posX.toFixed(1)}px, ${(posY + bob).toFixed(1)}px, 0)`;
    }
  }

  function renderOrbCanvas(now) {
    if (!ctx2d || !canvasEl) return;
    const size = HOST_SIZE;
    const cx = size / 2;
    const cy = size / 2;
    ctx2d.clearRect(0, 0, size, size);

    // Measure live WebAudio energy [0..1]
    let amp = 0;
    if (analyser && freqData && (mood === 'speaking' || mood === 'listening')) {
      analyser.getByteFrequencyData(freqData);
      let sum = 0;
      for (let i = 0; i < 16; i += 1) sum += freqData[i];
      amp = Math.min(1, sum / (16 * 155));
    }
    if (mood === 'listening') {
      amp = Math.max(amp, 0.22 + 0.14 * Math.sin(now * 0.008));
    } else if (mood === 'thinking') {
      amp = Math.max(amp, 0.32 + 0.12 * Math.cos(now * 0.012));
    }

    const baseR = 25 + amp * 5.5 + (hoverCore ? 2 : 0);
    const t = now * 0.0014;

    // Color palette by state (Apple-Siri / Jarvis luminous prism)
    let pal = ['#38BDF8', '#818CF8', '#2DD4BF', '#C084FC'];
    if (mood === 'listening') pal = ['#2DD4BF', '#06B6D4', '#38BDF8', '#67E8F9'];
    else if (mood === 'speaking') pal = ['#60A5FA', '#C084FC', '#F472B6', '#38BDF8'];
    else if (mood === 'thinking') pal = ['#818CF8', '#A855F7', '#38BDF8', '#6366F1'];
    else if (mood === 'combo') pal = ['#34D399', '#FBBF24', '#38BDF8', '#10B981'];
    else if (mood === 'gibberish') pal = ['#FB7185', '#F43F5E', '#A855F7', '#FDA4AF'];

    // Outer ambient aura halo
    const haloGrad = ctx2d.createRadialGradient(cx, cy, baseR * 0.4, cx, cy, baseR * 2.25);
    haloGrad.addColorStop(0, `${pal[0]}55`);
    haloGrad.addColorStop(0.55, `${pal[3]}22`);
    haloGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx2d.fillStyle = haloGrad;
    ctx2d.beginPath();
    ctx2d.arc(cx, cy, baseR * 2.25, 0, Math.PI * 2);
    ctx2d.fill();

    // Audio-reactive outer frequency ring(s)
    if (voiceActive || amp > 0.08) {
      const rings = mood === 'speaking' ? 2 : 1;
      for (let rIdx = 0; rIdx < rings; rIdx += 1) {
        const ringR = baseR + 9 + rIdx * 8 + amp * 10;
        ctx2d.save();
        ctx2d.beginPath();
        for (let a = 0; a <= Math.PI * 2 + 0.05; a += 0.14) {
          const bin = freqData ? (freqData[Math.floor((a / (Math.PI * 2)) * 16) % 16] / 255) : 0;
          const wave = Math.sin(a * 4 + t * (rIdx ? -4 : 3.5)) * (2.5 + amp * 5 + bin * 6);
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
        ctx2d.restore();
      }
    }

    // Core dark glass sphere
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

    // Silk plasma ribbons inside sphere (additive blending)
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

    // Specular prism highlight arc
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

    // Rim refraction border
    ctx2d.beginPath();
    ctx2d.arc(cx, cy, baseR, 0, Math.PI * 2);
    ctx2d.strokeStyle = voiceActive ? 'rgba(255,255,255,0.65)' : 'rgba(255,255,255,0.34)';
    ctx2d.lineWidth = 1.25;
    ctx2d.stroke();
  }

  function loop(now) {
    updatePhysics(now);
    renderOrbCanvas(now);
    rafId = window.requestAnimationFrame(loop);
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

    host.appendChild(canvas);
    host.appendChild(core);
    host.appendChild(whisper);
    document.body.appendChild(host);

    hostEl = host;
    canvasEl = canvas;
    coreEl = core;
    whisperEl = whisper;
    ctx2d = canvas.getContext('2d');
    if (ctx2d) ctx2d.scale(dpr, dpr);

    // Initial safe bottom-right coordinates
    const [ix, iy] = clampCoords(window.innerWidth - HOST_SIZE - 16, window.innerHeight - HOST_SIZE - (window.innerWidth < 768 ? 84 : 24));
    posX = ix;
    posY = iy;
    targetX = ix;
    targetY = iy;
    bezierT = 1;
    pauseUntil = performance.now() + 2000;

    // Drag & 1-Tap Voice toggle
    let startPtrX = 0;
    let startPtrY = 0;
    core.addEventListener('pointerenter', () => { hoverCore = true; if (!voiceActive) showWhisper('Chạm để nói chuyện ✨', 1400); });
    core.addEventListener('pointerleave', () => { hoverCore = false; });

    core.addEventListener('pointerdown', (e) => {
      isDragging = true;
      dragStartDist = 0;
      startPtrX = e.clientX;
      startPtrY = e.clientY;
      dragOffsetX = e.clientX - posX;
      dragOffsetY = e.clientY - posY;
      core.setPointerCapture?.(e.pointerId);
    });

    window.addEventListener('pointermove', (e) => {
      pointerX = e.clientX;
      pointerY = e.clientY;
      if (!isDragging) return;
      const dist = Math.hypot(e.clientX - startPtrX, e.clientY - startPtrY);
      dragStartDist = Math.max(dragStartDist, dist);
      const [nx, ny] = clampCoords(e.clientX - dragOffsetX, e.clientY - dragOffsetY);
      posX = nx;
      posY = ny;
      targetX = nx;
      targetY = ny;
      bezierT = 1;
    }, { passive: true });

    window.addEventListener('pointerup', (e) => {
      if (!isDragging) return;
      isDragging = false;
      core.releasePointerCapture?.(e.pointerId);
      if (dragStartDist <= 6) {
        toggleVoiceMode();
      } else {
        pauseUntil = performance.now() + 3000;
      }
    });

    window.addEventListener('resize', () => {
      const [cx2, cy2] = clampCoords(posX, posY);
      posX = cx2;
      posY = cy2;
      targetX = cx2;
      targetY = cy2;
    });

    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && voiceActive) {
        stopVoiceSession(false);
      }
    });
  }

  function init() {
    createOrbDOM();
    prewarmGreeting();
    if (!rafId) rafId = window.requestAnimationFrame(loop);
  }

  window.OmniMascot = {
    init,
    setMood,
    toggleVoiceMode,
    stopVoiceSession,
  };
})();
