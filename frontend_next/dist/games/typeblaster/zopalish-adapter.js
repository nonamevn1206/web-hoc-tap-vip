/* ==========================================================================
   TypeBlaster — Zopalish CEFR Vocab Adapter & Procedural WebAudio Synth
   Zero external assets, zero cookies/fetch, strict postMessage validation.
   ========================================================================== */
"use strict";

(function initZopaTypeBlasterAdapter() {
  const FALLBACK_PACK = {
    A1: [
      { word: "apple", vi: "quả táo", ipa: "/ˈæp.əl/", pos: "n", cefr: "A1" },
      { word: "book", vi: "quyển sách", ipa: "/bʊk/", pos: "n", cefr: "A1" },
      { word: "cloud", vi: "đám mây", ipa: "/klaʊd/", pos: "n", cefr: "A1" },
      { word: "drink", vi: "uống", ipa: "/drɪŋk/", pos: "v", cefr: "A1" },
      { word: "friend", vi: "bạn bè", ipa: "/frend/", pos: "n", cefr: "A1" },
      { word: "happy", vi: "vui vẻ", ipa: "/ˈhæp.i/", pos: "adj", cefr: "A1" },
      { word: "light", vi: "ánh sáng", ipa: "/laɪt/", pos: "n", cefr: "A1" },
      { word: "music", vi: "âm nhạc", ipa: "/ˈmjuː.zɪk/", pos: "n", cefr: "A1" },
      { word: "river", vi: "dòng sông", ipa: "/ˈrɪv.ər/", pos: "n", cefr: "A1" },
      { word: "smile", vi: "mỉm cười", ipa: "/smaɪl/", pos: "v", cefr: "A1" },
      { word: "train", vi: "tàu hỏa", ipa: "/treɪn/", pos: "n", cefr: "A1" },
      { word: "water", vi: "nước", ipa: "/ˈwɔː.tər/", pos: "n", cefr: "A1" },
    ],
    A2: [
      { word: "bridge", vi: "cây cầu", ipa: "/brɪdʒ/", pos: "n", cefr: "A2" },
      { word: "camera", vi: "máy ảnh", ipa: "/ˈkæm.rə/", pos: "n", cefr: "A2" },
      { word: "danger", vi: "nguy hiểm", ipa: "/ˈdeɪn.dʒər/", pos: "n", cefr: "A2" },
      { word: "energy", vi: "năng lượng", ipa: "/ˈen.ə.dʒi/", pos: "n", cefr: "A2" },
      { word: "forest", vi: "khu rừng", ipa: "/ˈfɒr.ɪst/", pos: "n", cefr: "A2" },
      { word: "island", vi: "hòn đảo", ipa: "/ˈaɪ.lənd/", pos: "n", cefr: "A2" },
      { word: "planet", vi: "hành tinh", ipa: "/ˈplæn.ɪt/", pos: "n", cefr: "A2" },
      { word: "reason", vi: "lý do", ipa: "/ˈriː.zən/", pos: "n", cefr: "A2" },
      { word: "silver", vi: "màu bạc", ipa: "/ˈsɪl.vər/", pos: "n", cefr: "A2" },
      { word: "ticket", vi: "vé", ipa: "/ˈtɪk.ɪt/", pos: "n", cefr: "A2" },
    ],
    B1: [
      { word: "achieve", vi: "đạt được", ipa: "/əˈtʃiːv/", pos: "v", cefr: "B1" },
      { word: "balance", vi: "cân bằng", ipa: "/ˈbæl.əns/", pos: "n", cefr: "B1" },
      { word: "courage", vi: "lòng dũng cảm", ipa: "/ˈkʌr.ɪdʒ/", pos: "n", cefr: "B1" },
      { word: "discover", vi: "khám phá", ipa: "/dɪˈskʌv.ər/", pos: "v", cefr: "B1" },
      { word: "horizon", vi: "đường chân trời", ipa: "/həˈraɪ.zən/", pos: "n", cefr: "B1" },
      { word: "improve", vi: "cải thiện", ipa: "/ɪmˈpruːv/", pos: "v", cefr: "B1" },
      { word: "journey", vi: "hành trình", ipa: "/ˈdʒɜː.ni/", pos: "n", cefr: "B1" },
      { word: "protect", vi: "bảo vệ", ipa: "/prəˈtekt/", pos: "v", cefr: "B1" },
      { word: "shelter", vi: "nơi trú ẩn", ipa: "/ˈʃel.tər/", pos: "n", cefr: "B1" },
      { word: "whisper", vi: "thì thầm", ipa: "/ˈwɪs.pər/", pos: "v", cefr: "B1" },
    ],
    B2: [
      { word: "accurate", vi: "chính xác", ipa: "/ˈæk.jə.rət/", pos: "adj", cefr: "B2" },
      { word: "boundary", vi: "ranh giới", ipa: "/ˈbaʊn.dri/", pos: "n", cefr: "B2" },
      { word: "distinct", vi: "khác biệt rõ", ipa: "/dɪˈstɪŋkt/", pos: "adj", cefr: "B2" },
      { word: "emphasis", vi: "sự nhấn mạnh", ipa: "/ˈem.fə.sɪs/", pos: "n", cefr: "B2" },
      { word: "generate", vi: "tạo ra", ipa: "/ˈdʒen.ə.reɪt/", pos: "v", cefr: "B2" },
      { word: "momentum", vi: "động lực", ipa: "/məˈmen.təm/", pos: "n", cefr: "B2" },
      { word: "preserve", vi: "bảo tồn", ipa: "/prɪˈzɜːv/", pos: "v", cefr: "B2" },
      { word: "strategy", vi: "chiến lược", ipa: "/ˈstræt.ə.dʒi/", pos: "n", cefr: "B2" },
      { word: "velocity", vi: "vận tốc", ipa: "/vəˈlɒs.ə.ti/", pos: "n", cefr: "B2" },
    ],
    C1: [
      { word: "catalyst", vi: "chất xúc tác", ipa: "/ˈkæt.əl.ɪst/", pos: "n", cefr: "C1" },
      { word: "coherent", vi: "mạch lạc", ipa: "/kəʊˈhɪə.rənt/", pos: "adj", cefr: "C1" },
      { word: "eloquent", vi: "hùng hồn", ipa: "/ˈel.ə.kwənt/", pos: "adj", cefr: "C1" },
      { word: "resilient", vi: "kiên cường", ipa: "/rɪˈzɪl.i.ənt/", pos: "adj", cefr: "C1" },
      { word: "synthesis", vi: "sự tổng hợp", ipa: "/ˈsɪn.θə.sɪs/", pos: "n", cefr: "C1" },
      { word: "transient", vi: "thoáng qua", ipa: "/ˈtræn.zi.ənt/", pos: "adj", cefr: "C1" },
    ],
    C2: [
      { word: "ephemeral", vi: "phù du, ngắn ngủi", ipa: "/ɪˈfem.ər.əl/", pos: "adj", cefr: "C2" },
      { word: "paradigm", vi: "hệ quy chiếu", ipa: "/ˈpær.ə.daɪm/", pos: "n", cefr: "C2" },
      { word: "ubiquitous", vi: "khắp mọi nơi", ipa: "/juːˈbɪk.wɪ.təs/", pos: "adj", cefr: "C2" },
      { word: "veracity", vi: "tính xác thực", ipa: "/vəˈræs.ə.ti/", pos: "n", cefr: "C2" },
    ],
  };

  /* ---- Procedural WebAudio SFX (replaces unverified MP3/WAV) ---- */
  const ZopaSFX = (() => {
    let ctx = null;
    let muted = false;

    function getCtx() {
      if (muted) return null;
      if (!ctx) {
        try {
          const AC = window.AudioContext || window.webkitAudioContext;
          if (AC) ctx = new AC();
        } catch (_) {
          ctx = null;
        }
      }
      if (ctx && ctx.state === "suspended") {
        ctx.resume().catch(() => {});
      }
      return ctx;
    }

    function tone(freq, dur, type, vol, endFreq) {
      const a = getCtx();
      if (!a || muted) return;
      try {
        const now = a.currentTime;
        const osc = a.createOscillator();
        const gain = a.createGain();
        osc.type = type || "triangle";
        osc.frequency.setValueAtTime(freq, now);
        if (endFreq && endFreq > 20) {
          osc.frequency.exponentialRampToValueAtTime(endFreq, now + dur);
        }
        gain.gain.setValueAtTime(vol || 0.06, now);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
        osc.connect(gain);
        gain.connect(a.destination);
        osc.start(now);
        osc.stop(now + dur + 0.02);
      } catch (_) {}
    }

    return {
      unlock: getCtx,
      setMuted(next) {
        muted = Boolean(next);
      },
      isMuted() {
        return muted;
      },
      laser() {
        tone(760, 0.07, "triangle", 0.05, 360);
      },
      hit() {
        tone(520, 0.05, "sine", 0.04, 780);
      },
      error() {
        tone(180, 0.11, "sawtooth", 0.05, 110);
      },
      explosion() {
        tone(220, 0.18, "sawtooth", 0.08, 48);
        tone(440, 0.12, "triangle", 0.04, 140);
      },
      wave() {
        tone(440, 0.1, "triangle", 0.05, 587);
        setTimeout(() => tone(587, 0.1, "triangle", 0.05, 784), 90);
        setTimeout(() => tone(784, 0.16, "triangle", 0.06, 988), 180);
      },
      click() {
        tone(620, 0.04, "sine", 0.03, 720);
      },
    };
  })();

  /* ---- Adapter State ---- */
  let currentCefr = "ALL";
  let highScore = 0;
  let customWords = [];
  const handlers = {
    onPause: null,
    onResume: null,
    onRestart: null,
    onCefrChanged: null,
    onWordsUpdated: null,
    onHighScoreLoaded: null,
    onMuteChanged: null,
  };

  function sanitizeWordEntry(item) {
    if (!item || typeof item !== "object") return null;
    const rawWord = String(item.word || "").trim().toLowerCase();
    // Only clean alphabetic typing targets (3..14 chars) so typing remains crisp
    if (!/^[a-z]{2,14}$/.test(rawWord)) return null;
    return {
      word: rawWord,
      vi: String(item.vi || item.meaning_vi || item.answer || "").trim().slice(0, 80),
      ipa: String(item.ipa || item.ipa_us || item.ipa_uk || "").trim().slice(0, 48),
      pos: String(item.pos || "").trim().slice(0, 16),
      cefr: String(item.cefr || currentCefr || "B1").trim().toUpperCase().slice(0, 6),
    };
  }

  function getActivePool() {
    if (customWords.length > 0) {
      if (currentCefr === "ALL") return customWords;
      const filtered = customWords.filter((w) => w.cefr === currentCefr);
      if (filtered.length >= 6) return filtered;
      return customWords;
    }
    if (currentCefr === "ALL") {
      return Object.values(FALLBACK_PACK).flat();
    }
    return FALLBACK_PACK[currentCefr] || Object.values(FALLBACK_PACK).flat();
  }

  function emitToHost(type, payload) {
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(
          {
            source: "zopalish-game",
            gameId: "typeblaster",
            type,
            payload: payload || {},
          },
          "*"
        );
      }
    } catch (_) {}
  }

  function handleParentMessage(event) {
    if (window.parent && window.parent !== window && event.source !== window.parent) {
      return;
    }
    const msg = event.data;
    if (!msg || typeof msg !== "object" || typeof msg.type !== "string") {
      return;
    }

    switch (msg.type) {
      case "ZOPA_INIT_PACK": {
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          currentCefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) {
          const parsed = msg.words.map(sanitizeWordEntry).filter(Boolean);
          if (parsed.length > 0) {
            customWords = parsed;
          }
        }
        if (typeof msg.highScore === "number" && Number.isFinite(msg.highScore) && msg.highScore >= 0) {
          highScore = Math.max(highScore, Math.floor(msg.highScore));
          handlers.onHighScoreLoaded?.(highScore);
        }
        if (typeof msg.muted === "boolean") {
          ZopaSFX.setMuted(msg.muted);
          handlers.onMuteChanged?.(msg.muted);
        }
        handlers.onCefrChanged?.(currentCefr);
        handlers.onWordsUpdated?.(getActivePool());
        break;
      }
      case "ZOPA_SET_CEFR": {
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          currentCefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) {
          const parsed = msg.words.map(sanitizeWordEntry).filter(Boolean);
          if (parsed.length > 0) {
            customWords = parsed;
          }
        }
        handlers.onCefrChanged?.(currentCefr);
        handlers.onWordsUpdated?.(getActivePool());
        break;
      }
      case "ZOPA_PAUSE": {
        handlers.onPause?.();
        break;
      }
      case "ZOPA_RESUME": {
        handlers.onResume?.();
        break;
      }
      case "ZOPA_RESTART": {
        handlers.onRestart?.();
        break;
      }
      case "ZOPA_MUTE": {
        const nextMuted = Boolean(msg.muted);
        ZopaSFX.setMuted(nextMuted);
        handlers.onMuteChanged?.(nextMuted);
        break;
      }
      default:
        break;
    }
  }

  window.addEventListener("message", handleParentMessage);

  window.ZopaSFX = ZopaSFX;
  window.ZopaAdapter = {
    registerHandlers(next) {
      Object.assign(handlers, next || {});
    },
    getCefr() {
      return currentCefr;
    },
    getHighScore() {
      return highScore;
    },
    setHighScore(val) {
      if (typeof val === "number" && Number.isFinite(val)) {
        highScore = Math.max(highScore, Math.floor(val));
      }
    },
    getPool() {
      return getActivePool();
    },
    pickWordEntry(wave, excludeSet) {
      const pool = getActivePool();
      const maxLen = Math.min(14, 5 + Math.floor((wave || 1) * 1.4));
      const minLen = (wave || 1) >= 4 ? 4 : 2;
      let candidates = pool.filter(
        (item) =>
          item.word.length >= minLen &&
          item.word.length <= maxLen &&
          (!excludeSet || !excludeSet.has(item.word))
      );
      if (candidates.length === 0) {
        candidates = pool.filter((item) => !excludeSet || !excludeSet.has(item.word));
      }
      if (candidates.length === 0) {
        candidates = pool;
      }
      return candidates[Math.floor(Math.random() * candidates.length)];
    },
    emitReady() {
      emitToHost("ZOPA_GAME_READY", { gameId: "typeblaster" });
    },
    emitWord(entry, wave, combo) {
      emitToHost("ZOPA_EVENT_WORD", {
        word: entry.word,
        vi: entry.vi,
        ipa: entry.ipa,
        pos: entry.pos,
        cefr: entry.cefr,
        wave,
        combo,
      });
    },
    emitRun(runStats) {
      emitToHost("ZOPA_EVENT_RUN", {
        cefr: currentCefr,
        ...runStats,
      });
    },
  };
})();
