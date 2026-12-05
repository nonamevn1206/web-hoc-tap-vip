/* ==========================================================================
   Memory Safari — Zopalish Preschool Audio Cue & Sandbox Bridge
   Zero external network requests, zero cookies, strict postMessage schema.
   ========================================================================== */
"use strict";

(function initZopaMemoryAdapter() {
  var SAFARI_CARDS = [
    { word: "apple", vi: "Quả táo", ipa: "/ˈæp.əl/", phoneme: "/æ/", svg: "/assets/v5-preschool/apple.svg" },
    { word: "ball", vi: "Quả bóng", ipa: "/bɔːl/", phoneme: "/b/", svg: "/assets/v5-preschool/ball.svg" },
    { word: "cat", vi: "Chú mèo", ipa: "/kæt/", phoneme: "/k/", svg: "/assets/v5-preschool/cat.svg" },
    { word: "dog", vi: "Chú chó", ipa: "/dɒɡ/", phoneme: "/d/", svg: "/assets/v5-preschool/dog.svg" },
    { word: "duck", vi: "Chú vịt", ipa: "/dʌk/", phoneme: "/d/", svg: "/assets/v5-preschool/duck.svg" },
    { word: "elephant", vi: "Chú voi", ipa: "/ˈel.ɪ.fənt/", phoneme: "/e/", svg: "/assets/v5-preschool/elephant.svg" },
    { word: "fish", vi: "Chú cá", ipa: "/fɪʃ/", phoneme: "/f/", svg: "/assets/v5-preschool/fish.svg" },
    { word: "lion", vi: "Sư tử", ipa: "/ˈlaɪ.ən/", phoneme: "/l/", svg: "/assets/v5-preschool/lion.svg" },
    { word: "moon", vi: "Mặt trăng", ipa: "/muːn/", phoneme: "/m/", svg: "/assets/v5-preschool/moon.svg" },
    { word: "sun", vi: "Mặt trời", ipa: "/sʌn/", phoneme: "/s/", svg: "/assets/v5-preschool/sun.svg" },
    { word: "tiger", vi: "Chú hổ", ipa: "/ˈtaɪ.ɡər/", phoneme: "/t/", svg: "/assets/v5-preschool/tiger.svg" },
    { word: "whale", vi: "Cá voi", ipa: "/weɪl/", phoneme: "/w/", svg: "/assets/v5-preschool/whale.svg" },
  ];

  var highScore = 0;
  var handlers = {
    onPause: null,
    onResume: null,
    onRestart: null,
    onMuteChanged: null,
  };

  function emitToHost(type, payload) {
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(
          {
            source: "zopalish-game",
            gameId: "memory_safari",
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
        if (typeof msg.highScore === "number" && Number.isFinite(msg.highScore)) {
          highScore = Math.max(highScore, Math.floor(msg.highScore));
        }
        if (typeof msg.muted === "boolean" && handlers.onMuteChanged) {
          handlers.onMuteChanged(msg.muted);
        }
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

  window.ZopaMemoryAdapter = {
    cards: SAFARI_CARDS,
    registerHandlers: function (next) {
      for (var k in next) {
        if (Object.prototype.hasOwnProperty.call(next, k)) handlers[k] = next[k];
      }
    },
    getHighScore: function () { return highScore; },
    setHighScore: function (v) {
      if (typeof v === "number" && Number.isFinite(v)) highScore = Math.max(highScore, Math.floor(v));
    },
    emitReady: function () {
      emitToHost("ZOPA_GAME_READY", { gameId: "memory_safari" });
    },
    playWordCue: function (word, slow) {
      emitToHost("ZOPA_PLAY_WORD", { word: word, rate: slow ? 0.72 : 1.0 });
    },
    emitWord: function (entry, correct) {
      if (!entry) return;
      emitToHost("ZOPA_EVENT_WORD", {
        word: entry.word,
        vi: entry.vi,
        ipa: entry.ipa,
        pos: "noun",
        cefr: "A1",
        correct: Boolean(correct),
      });
    },
    emitRun: function (stats) {
      emitToHost("ZOPA_EVENT_RUN", Object.assign({ cefr: "A1" }, stats || {}));
    },
  };
})();
