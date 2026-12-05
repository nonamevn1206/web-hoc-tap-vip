/* ==========================================================================
   Word Sokoban — Zopalish Grammar Pack & Sandbox Bridge
   Zero external network requests, zero cookies, strict postMessage schema.
   ========================================================================== */
"use strict";

(function initZopaSokobanAdapter() {
  var FALLBACK_BANK = {
    N: [
      { word: "bridge", vi: "cây cầu", ipa: "/brɪdʒ/", pos: "N", cefr: "A2" },
      { word: "horizon", vi: "đường chân trời", ipa: "/həˈraɪ.zən/", pos: "N", cefr: "B1" },
      { word: "castle", vi: "lâu đài", ipa: "/ˈkɑː.səl/", pos: "N", cefr: "A2" },
      { word: "compass", vi: "la bàn", ipa: "/ˈkʌm.pəs/", pos: "N", cefr: "B1" },
      { word: "library", vi: "thư viện", ipa: "/ˈlaɪ.brər.i/", pos: "N", cefr: "A1" },
      { word: "lantern", vi: "đèn lồng", ipa: "/ˈlæn.tən/", pos: "N", cefr: "B1" },
    ],
    V: [
      { word: "explore", vi: "khám phá", ipa: "/ɪkˈsplɔːr/", pos: "V", cefr: "A2" },
      { word: "unlock", vi: "mở khóa", ipa: "/ʌnˈlɒk/", pos: "V", cefr: "B1" },
      { word: "achieve", vi: "đạt được", ipa: "/əˈtʃiːv/", pos: "V", cefr: "B1" },
      { word: "protect", vi: "bảo vệ", ipa: "/prəˈtekt/", pos: "V", cefr: "B1" },
      { word: "navigate", vi: "điều hướng", ipa: "/ˈnæv.ɪ.ɡeɪt/", pos: "V", cefr: "B2" },
      { word: "build", vi: "xây dựng", ipa: "/bɪld/", pos: "V", cefr: "A1" },
    ],
    ADJ: [
      { word: "ancient", vi: "cổ xưa", ipa: "/ˈeɪn.ʃənt/", pos: "ADJ", cefr: "B1" },
      { word: "bright", vi: "tươi sáng", ipa: "/braɪt/", pos: "ADJ", cefr: "A2" },
      { word: "brave", vi: "dũng cảm", ipa: "/breɪv/", pos: "ADJ", cefr: "A2" },
      { word: "coherent", vi: "mạch lạc", ipa: "/kəʊˈhɪə.rənt/", pos: "ADJ", cefr: "C1" },
      { word: "silent", vi: "yên tĩnh", ipa: "/ˈsaɪ.lənt/", pos: "ADJ", cefr: "A2" },
    ],
    ADV: [
      { word: "swiftly", vi: "nhanh chóng", ipa: "/ˈswɪft.li/", pos: "ADV", cefr: "B2" },
      { word: "carefully", vi: "cẩn thận", ipa: "/ˈkeə.fəl.i/", pos: "ADV", cefr: "A2" },
      { word: "always", vi: "luôn luôn", ipa: "/ˈɔːl.weɪz/", pos: "ADV", cefr: "A1" },
      { word: "calmly", vi: "bình tĩnh", ipa: "/ˈkɑːm.li/", pos: "ADV", cefr: "B1" },
    ],
    PREP: [
      { word: "across", vi: "băng qua", ipa: "/əˈkrɒs/", pos: "PREP", cefr: "A2" },
      { word: "beyond", vi: "vượt ra ngoài", ipa: "/bɪˈjɒnd/", pos: "PREP", cefr: "B1" },
      { word: "between", vi: "ở giữa", ipa: "/bɪˈtwiːn/", pos: "PREP", cefr: "A1" },
      { word: "through", vi: "xuyên qua", ipa: "/θruː/", pos: "PREP", cefr: "A2" },
    ],
  };

  var currentCefr = "ALL";
  var highScore = 0;
  var customByPos = { N: [], V: [], ADJ: [], ADV: [], PREP: [] };
  var handlers = {
    onPause: null,
    onResume: null,
    onRestart: null,
    onCefrChanged: null,
    onWordsUpdated: null,
    onMuteChanged: null,
  };

  function normalizePos(rawPos) {
    var p = String(rawPos || "").toLowerCase().trim();
    if (!p) return "";
    if (p === "n" || p.indexOf("noun") >= 0) return "N";
    if (p === "v" || p.indexOf("verb") >= 0) return "V";
    if (p === "adj" || p.indexOf("adj") >= 0) return "ADJ";
    if (p === "adv" || p.indexOf("adv") >= 0) return "ADV";
    if (p === "prep" || p.indexOf("prep") >= 0) return "PREP";
    return "";
  }

  function ingestWords(list) {
    var buckets = { N: [], V: [], ADJ: [], ADV: [], PREP: [] };
    for (var i = 0; i < list.length; i++) {
      var item = list[i];
      if (!item || typeof item !== "object") continue;
      var w = String(item.word || "").trim().toLowerCase();
      if (!/^[a-z]{2,14}$/.test(w)) continue;
      var pos = normalizePos(item.pos);
      if (!pos) continue;
      buckets[pos].push({
        word: w,
        vi: String(item.vi || item.meaning_vi || item.answer || "").trim().slice(0, 64),
        ipa: String(item.ipa || "").trim().slice(0, 40),
        pos: pos,
        cefr: String(item.cefr || currentCefr || "B1").trim().toUpperCase(),
      });
    }
    customByPos = buckets;
  }

  function emitToHost(type, payload) {
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(
          {
            source: "zopalish-game",
            gameId: "word_sokoban",
            type: type,
            payload: payload || {},
          },
          "*"
        );
      }
    } catch (_) {}
  }

  window.addEventListener("message", function (event) {
    if (window.parent && window.parent !== window && event.source !== window.parent) return;
    var msg = event.data;
    if (!msg || typeof msg !== "object" || typeof msg.type !== "string") return;
    switch (msg.type) {
      case "ZOPA_INIT_PACK":
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          currentCefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) ingestWords(msg.words);
        if (typeof msg.highScore === "number" && Number.isFinite(msg.highScore)) {
          highScore = Math.max(highScore, Math.floor(msg.highScore));
        }
        if (typeof msg.muted === "boolean" && handlers.onMuteChanged) {
          handlers.onMuteChanged(msg.muted);
        }
        if (handlers.onCefrChanged) handlers.onCefrChanged(currentCefr);
        if (handlers.onWordsUpdated) handlers.onWordsUpdated();
        break;
      case "ZOPA_SET_CEFR":
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          currentCefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) ingestWords(msg.words);
        if (handlers.onCefrChanged) handlers.onCefrChanged(currentCefr);
        if (handlers.onWordsUpdated) handlers.onWordsUpdated();
        break;
      case "ZOPA_PAUSE":
        if (handlers.onPause) handlers.onPause();
        break;
      case "ZOPA_RESUME":
        if (handlers.onResume) handlers.onResume();
        break;
      case "ZOPA_RESTART":
        if (handlers.onRestart) handlers.onRestart();
        break;
      case "ZOPA_MUTE":
        if (handlers.onMuteChanged) handlers.onMuteChanged(Boolean(msg.muted));
        break;
      default:
        break;
    }
  });

  window.ZopaAdapter = {
    registerHandlers: function (next) {
      for (var k in next) {
        if (Object.prototype.hasOwnProperty.call(next, k)) {
          handlers[k] = next[k];
        }
      }
    },
    pickForPos: function (pos, usedWords) {
      var list = (customByPos[pos] && customByPos[pos].length > 0)
        ? customByPos[pos]
        : (FALLBACK_BANK[pos] || FALLBACK_BANK.N);
      var filtered = list.filter(function (item) {
        return !usedWords || !usedWords[item.word];
      });
      var pool = filtered.length > 0 ? filtered : list;
      return pool[Math.floor(Math.random() * pool.length)];
    },
    getCefr: function () { return currentCefr; },
    getHighScore: function () { return highScore; },
    setHighScore: function (v) {
      if (typeof v === "number" && Number.isFinite(v)) {
        highScore = Math.max(highScore, Math.floor(v));
      }
    },
    emitReady: function () {
      emitToHost("ZOPA_GAME_READY", { gameId: "word_sokoban" });
    },
    emitWord: function (entry, correct) {
      if (!entry) return;
      emitToHost("ZOPA_EVENT_WORD", {
        word: entry.word,
        vi: entry.vi,
        ipa: entry.ipa,
        pos: entry.pos,
        cefr: entry.cefr,
        correct: Boolean(correct),
      });
    },
    emitRun: function (stats) {
      emitToHost("ZOPA_EVENT_RUN", Object.assign({ cefr: currentCefr }, stats || {}));
    },
  };
})();
