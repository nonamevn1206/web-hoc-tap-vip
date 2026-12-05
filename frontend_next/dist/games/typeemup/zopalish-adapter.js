/* ==========================================================================
   TypeEmUp — Zopalish CEFR Vocab Adapter & Sandbox Bridge
   Zero external network requests, zero cookies, strict postMessage schema.
   ========================================================================== */
"use strict";

(function initZopaTypeEmUpAdapter() {
  const FALLBACK_PACK = {
    A1: [
      { word: "apple", vi: "quả táo", ipa: "/ˈæp.əl/", pos: "n", cefr: "A1" },
      { word: "star", vi: "ngôi sao", ipa: "/stɑːr/", pos: "n", cefr: "A1" },
      { word: "moon", vi: "mặt trăng", ipa: "/muːn/", pos: "n", cefr: "A1" },
      { word: "ship", vi: "con tàu", ipa: "/ʃɪp/", pos: "n", cefr: "A1" },
      { word: "light", vi: "ánh sáng", ipa: "/laɪt/", pos: "n", cefr: "A1" },
      { word: "cloud", vi: "đám mây", ipa: "/klaʊd/", pos: "n", cefr: "A1" },
      { word: "dream", vi: "giấc mơ", ipa: "/driːm/", pos: "n", cefr: "A1" },
      { word: "smile", vi: "mỉm cười", ipa: "/smaɪl/", pos: "v", cefr: "A1" },
      { word: "train", vi: "tàu hỏa", ipa: "/treɪn/", pos: "n", cefr: "A1" },
      { word: "river", vi: "dòng sông", ipa: "/ˈrɪv.ər/", pos: "n", cefr: "A1" },
    ],
    A2: [
      { word: "planet", vi: "hành tinh", ipa: "/ˈplæn.ɪt/", pos: "n", cefr: "A2" },
      { word: "bridge", vi: "cây cầu", ipa: "/brɪdʒ/", pos: "n", cefr: "A2" },
      { word: "energy", vi: "năng lượng", ipa: "/ˈen.ə.dʒi/", pos: "n", cefr: "A2" },
      { word: "rocket", vi: "tên lửa", ipa: "/ˈrɒk.ɪt/", pos: "n", cefr: "A2" },
      { word: "forest", vi: "khu rừng", ipa: "/ˈfɒr.ɪst/", pos: "n", cefr: "A2" },
      { word: "signal", vi: "tín hiệu", ipa: "/ˈsɪɡ.nəl/", pos: "n", cefr: "A2" },
      { word: "shield", vi: "lá chắn", ipa: "/ʃiːld/", pos: "n", cefr: "A2" },
      { word: "bright", vi: "sáng rực", ipa: "/braɪt/", pos: "adj", cefr: "A2" },
      { word: "island", vi: "hòn đảo", ipa: "/ˈaɪ.lənd/", pos: "n", cefr: "A2" },
      { word: "flight", vi: "chuyến bay", ipa: "/flaɪt/", pos: "n", cefr: "A2" },
    ],
    B1: [
      { word: "horizon", vi: "đường chân trời", ipa: "/həˈraɪ.zən/", pos: "n", cefr: "B1" },
      { word: "achieve", vi: "đạt được", ipa: "/əˈtʃiːv/", pos: "v", cefr: "B1" },
      { word: "courage", vi: "lòng dũng cảm", ipa: "/ˈkʌr.ɪdʒ/", pos: "n", cefr: "B1" },
      { word: "discover", vi: "khám phá", ipa: "/dɪˈskʌv.ər/", pos: "v", cefr: "B1" },
      { word: "journey", vi: "hành trình", ipa: "/ˈdʒɜː.ni/", pos: "n", cefr: "B1" },
      { word: "protect", vi: "bảo vệ", ipa: "/prəˈtekt/", pos: "v", cefr: "B1" },
      { word: "balance", vi: "cân bằng", ipa: "/ˈbæl.əns/", pos: "n", cefr: "B1" },
      { word: "mission", vi: "sứ mệnh", ipa: "/ˈmɪʃ.ən/", pos: "n", cefr: "B1" },
      { word: "captain", vi: "thuyền trưởng", ipa: "/ˈkæp.tɪn/", pos: "n", cefr: "B1" },
      { word: "gravity", vi: "trọng lực", ipa: "/ˈɡræv.ə.ti/", pos: "n", cefr: "B1" },
    ],
    B2: [
      { word: "accurate", vi: "chính xác", ipa: "/ˈæk.jə.rət/", pos: "adj", cefr: "B2" },
      { word: "velocity", vi: "vận tốc", ipa: "/vəˈlɒs.ə.ti/", pos: "n", cefr: "B2" },
      { word: "momentum", vi: "động lượng", ipa: "/məˈmen.təm/", pos: "n", cefr: "B2" },
      { word: "strategy", vi: "chiến lược", ipa: "/ˈstræt.ə.dʒi/", pos: "n", cefr: "B2" },
      { word: "navigate", vi: "điều hướng", ipa: "/ˈnæv.ɪ.ɡeɪt/", pos: "v", cefr: "B2" },
      { word: "spectrum", vi: "quang phổ", ipa: "/ˈspek.trəm/", pos: "n", cefr: "B2" },
      { word: "boundary", vi: "ranh giới", ipa: "/ˈbaʊn.dri/", pos: "n", cefr: "B2" },
      { word: "generate", vi: "tạo ra", ipa: "/ˈdʒen.ə.reɪt/", pos: "v", cefr: "B2" },
    ],
    C1: [
      { word: "resilient", vi: "kiên cường", ipa: "/rɪˈzɪl.i.ənt/", pos: "adj", cefr: "C1" },
      { word: "coherent", vi: "mạch lạc", ipa: "/kəʊˈhɪə.rənt/", pos: "adj", cefr: "C1" },
      { word: "catalyst", vi: "chất xúc tác", ipa: "/ˈkæt.əl.ɪst/", pos: "n", cefr: "C1" },
      { word: "synthesis", vi: "sự tổng hợp", ipa: "/ˈsɪn.θə.sɪs/", pos: "n", cefr: "C1" },
      { word: "precision", vi: "độ chuẩn xác", ipa: "/prɪˈsɪʒ.ən/", pos: "n", cefr: "C1" },
      { word: "trajectory", vi: "quỹ đạo", ipa: "/trəˈdʒek.tər.i/", pos: "n", cefr: "C1" },
    ],
    C2: [
      { word: "ephemeral", vi: "ngắn ngủi, phù du", ipa: "/ɪˈfem.ər.əl/", pos: "adj", cefr: "C2" },
      { word: "ubiquitous", vi: "khắp mọi nơi", ipa: "/juːˈbɪk.wɪ.təs/", pos: "adj", cefr: "C2" },
      { word: "paradigm", vi: "hệ quy chiếu", ipa: "/ˈpær.ə.daɪm/", pos: "n", cefr: "C2" },
      { word: "equanimity", vi: "sự bình tĩnh", ipa: "/ˌek.wəˈnɪm.ə.ti/", pos: "n", cefr: "C2" },
    ],
  };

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
    if (!/^[a-z]{2,15}$/.test(rawWord)) return null;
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
            gameId: "typeemup",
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
          if (parsed.length > 0) customWords = parsed;
        }
        if (typeof msg.highScore === "number" && Number.isFinite(msg.highScore) && msg.highScore >= 0) {
          highScore = Math.max(highScore, Math.floor(msg.highScore));
          handlers.onHighScoreLoaded?.(highScore);
        }
        if (typeof msg.muted === "boolean") {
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
          if (parsed.length > 0) customWords = parsed;
        }
        handlers.onCefrChanged?.(currentCefr);
        handlers.onWordsUpdated?.(getActivePool());
        break;
      }
      case "ZOPA_PAUSE":
        handlers.onPause?.();
        break;
      case "ZOPA_RESUME":
        handlers.onResume?.();
        break;
      case "ZOPA_RESTART":
        handlers.onRestart?.();
        break;
      case "ZOPA_MUTE":
        handlers.onMuteChanged?.(Boolean(msg.muted));
        break;
      default:
        break;
    }
  }

  window.addEventListener("message", handleParentMessage);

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
    pickWordEntry(round, excludeSet, isBoss) {
      const pool = getActivePool();
      const maxLen = isBoss ? 15 : Math.min(14, 5 + Math.floor((round || 1) * 1.2));
      const minLen = isBoss ? 6 : (round || 1) >= 4 ? 4 : 3;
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
      emitToHost("ZOPA_GAME_READY", { gameId: "typeemup" });
    },
    emitWord(entry, wave, combo, correct) {
      if (!entry) return;
      emitToHost("ZOPA_EVENT_WORD", {
        word: entry.word,
        vi: entry.vi,
        ipa: entry.ipa,
        pos: entry.pos,
        cefr: entry.cefr,
        wave,
        combo,
        correct: typeof correct === "boolean" ? correct : true,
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
