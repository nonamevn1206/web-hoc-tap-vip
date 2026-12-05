/* Memory Safari — Adapted from MIT mmenavas/memory-game (c) 2017 Maximo Mena */
"use strict";

(function () {
  var STAGES = [
    { id: 0, label: "3×2 Dễ", rows: 2, cols: 3, pairs: 3 },
    { id: 1, label: "4×3 Vừa", rows: 3, cols: 4, pairs: 6 },
    { id: 2, label: "4×4 Khám phá", rows: 4, cols: 4, pairs: 8 },
  ];

  var audioCtx = null;
  var muted = false;
  var paused = false;
  var stageIdx = 0;
  var pairStyle = "picture"; // "picture" | "phonics"
  var deck = [];
  var selected = [];
  var locked = false;
  var attempts = 0;
  var matchedPairs = 0;
  var stars = 0;
  var score = 0;
  var startTime = Date.now();

  function playChime(kind) {
    if (muted) return;
    try {
      if (!audioCtx) {
        var Ctor = window.AudioContext || window.webkitAudioContext;
        if (Ctor) audioCtx = new Ctor();
      }
      if (!audioCtx) return;
      if (audioCtx.state === "suspended") audioCtx.resume().catch(function () {});
      var now = audioCtx.currentTime;
      var osc = audioCtx.createOscillator();
      var gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      var presets = {
        flip: [440, 540, 0.06, "sine", 0.04],
        match: [523.25, 783.99, 0.18, "triangle", 0.08],
        tryAgain: [300, 260, 0.12, "sine", 0.04],
        win: [523.25, 1046.5, 0.32, "triangle", 0.1],
      };
      var p = presets[kind] || presets.flip;
      osc.type = p[3];
      osc.frequency.setValueAtTime(p[0], now);
      osc.frequency.exponentialRampToValueAtTime(p[1], now + p[2]);
      gain.gain.setValueAtTime(p[4], now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + p[2]);
      osc.start(now);
      osc.stop(now + p[2] + 0.02);
    } catch (_) {}
  }

  function shuffle(arr) {
    var copy = arr.slice();
    for (var i = copy.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = copy[i];
      copy[i] = copy[j];
      copy[j] = tmp;
    }
    return copy;
  }

  function buildDeck() {
    var st = STAGES[stageIdx];
    var allCards = window.ZopaMemoryAdapter ? window.ZopaMemoryAdapter.cards : [];
    var chosen = shuffle(allCards).slice(0, st.pairs);
    var built = [];
    chosen.forEach(function (item, i) {
      built.push({
        uid: "a_" + i,
        word: item.word,
        entry: item,
        faceType: "picture",
        revealed: false,
        matched: false,
      });
      built.push({
        uid: "b_" + i,
        word: item.word,
        entry: item,
        faceType: pairStyle === "phonics" ? "word" : "picture",
        revealed: false,
        matched: false,
      });
    });
    deck = shuffle(built);
    selected = [];
    locked = false;
    attempts = 0;
    matchedPairs = 0;
    startTime = Date.now();
    document.getElementById("winBanner")?.classList.add("hidden");
    setCue("Bé hãy lật 2 thẻ giống nhau và nghe từ tiếng Anh nhé!");
    renderBoard();
    updateStats();
  }

  function setCue(text) {
    var el = document.getElementById("cueText");
    if (el) el.textContent = text;
  }

  function updateStats() {
    var st = STAGES[stageIdx];
    var elPairs = document.getElementById("pairsText");
    var elStars = document.getElementById("starsText");
    var elMoves = document.getElementById("movesText");
    if (elPairs) elPairs.textContent = "Cặp ghép: " + matchedPairs + "/" + st.pairs;
    if (elStars) elStars.textContent = "⭐ Sao: " + stars + " • Điểm: " + score;
    if (elMoves) elMoves.textContent = "Lượt lật: " + attempts;
  }

  function renderBoard() {
    var board = document.getElementById("memoryBoard");
    if (!board) return;
    var st = STAGES[stageIdx];
    board.className = "board cols-" + st.cols;
    board.innerHTML = "";

    deck.forEach(function (card, index) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "card" + (card.revealed ? " flipped" : "") + (card.matched ? " matched" : "");
      btn.setAttribute("aria-label", card.revealed || card.matched ? card.entry.word : "Thẻ úp");

      var frontHtml = "";
      if (card.faceType === "word") {
        frontHtml =
          '<div class="card-phonics-badge">' + card.entry.word.charAt(0).toUpperCase() + card.entry.word.charAt(0) + '</div>' +
          '<div class="card-word">' + card.entry.word.toUpperCase() + '</div>' +
          '<div class="card-ipa">' + card.entry.phoneme + ' • ' + card.entry.ipa + '</div>' +
          '<div class="card-vi">' + card.entry.vi + '</div>';
      } else {
        frontHtml =
          '<img src="' + card.entry.svg + '" alt="' + card.entry.word + '">' +
          '<div class="card-word">' + card.entry.word.charAt(0).toUpperCase() + card.entry.word.slice(1) + '</div>' +
          '<div class="card-vi">' + card.entry.vi + '</div>';
      }

      btn.innerHTML =
        '<div class="card-inner">' +
        '<div class="card-face card-back"><div class="card-back-circle">?</div></div>' +
        '<div class="card-face card-front">' + frontHtml + '</div>' +
        '</div>';

      btn.addEventListener("click", function () {
        onFlipCard(index);
      });
      board.appendChild(btn);
    });
  }

  function onFlipCard(index) {
    if (paused || locked) return;
    var card = deck[index];
    if (!card || card.revealed || card.matched) return;

    card.revealed = true;
    selected.push(index);
    playChime("flip");
    window.ZopaMemoryAdapter?.playWordCue(card.entry.word, true);
    setCue("🔊 " + card.entry.word.toUpperCase() + " (" + card.entry.vi + ") " + card.entry.ipa);
    renderBoard();

    if (selected.length === 2) {
      attempts++;
      var first = deck[selected[0]];
      var second = deck[selected[1]];
      if (first.word === second.word) {
        first.matched = true;
        second.matched = true;
        matchedPairs++;
        stars++;
        score += 45;
        selected = [];
        playChime("match");
        window.ZopaMemoryAdapter?.emitWord(first.entry, true);
        setCue("🎉 Tuyệt vời! Bé ghép đúng cặp \"" + first.entry.word + "\"!");
        updateStats();
        renderBoard();

        var st = STAGES[stageIdx];
        if (matchedPairs === st.pairs) {
          playChime("win");
          var accuracy = Math.max(50, Math.min(100, Math.round((st.pairs / Math.max(1, attempts)) * 100)));
          var best = Math.max(score, window.ZopaMemoryAdapter ? window.ZopaMemoryAdapter.getHighScore() : 0);
          window.ZopaMemoryAdapter?.setHighScore(best);
          window.ZopaMemoryAdapter?.emitRun({
            score: score,
            bestScore: best,
            accuracy: accuracy,
            wave: stageIdx + 1,
            wordsCompleted: matchedPairs,
            maxCombo: matchedPairs,
            durationSec: Math.max(5, Math.round((Date.now() - startTime) / 1000)),
            reason: "victory",
          });
          var winBanner = document.getElementById("winBanner");
          var winMsg = document.getElementById("winMsg");
          if (winMsg) {
            winMsg.textContent = "🌟 Bé hoàn thành bàn " + st.label + " với " + attempts + " lượt lật!";
          }
          if (winBanner) winBanner.classList.remove("hidden");
        }
      } else {
        locked = true;
        playChime("tryAgain");
        setCue("Chưa giống nhau rồi, bé nhớ vị trí thẻ và thử lại nhé!");
        updateStats();
        window.setTimeout(function () {
          first.revealed = false;
          second.revealed = false;
          selected = [];
          locked = false;
          renderBoard();
        }, 850);
      }
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var stageBtns = document.querySelectorAll("[data-stage]");
    var styleBtns = document.querySelectorAll("[data-pairstyle]");
    var muteBtn = document.getElementById("muteBtn");

    function refreshMute() {
      if (muteBtn) muteBtn.textContent = muted ? "🔇 Tắt tiếng" : "🔊 Âm thanh";
    }

    stageBtns.forEach(function (b) {
      b.addEventListener("click", function () {
        stageIdx = Number(b.getAttribute("data-stage")) || 0;
        stageBtns.forEach(function (x) { x.classList.toggle("active", x === b); });
        buildDeck();
      });
    });

    styleBtns.forEach(function (b) {
      b.addEventListener("click", function () {
        pairStyle = b.getAttribute("data-pairstyle") === "phonics" ? "phonics" : "picture";
        styleBtns.forEach(function (x) { x.classList.toggle("active", x === b); });
        buildDeck();
      });
    });

    document.getElementById("restartBtn")?.addEventListener("click", buildDeck);
    document.getElementById("nextStageBtn")?.addEventListener("click", function () {
      stageIdx = (stageIdx + 1) % STAGES.length;
      stageBtns.forEach(function (x) {
        x.classList.toggle("active", Number(x.getAttribute("data-stage")) === stageIdx);
      });
      buildDeck();
    });
    muteBtn?.addEventListener("click", function () {
      muted = !muted;
      refreshMute();
    });

    if (window.ZopaMemoryAdapter) {
      window.ZopaMemoryAdapter.registerHandlers({
        onPause: function () { paused = true; },
        onResume: function () { paused = false; },
        onRestart: function () {
          score = 0;
          stars = 0;
          buildDeck();
        },
        onMuteChanged: function (m) {
          muted = Boolean(m);
          refreshMute();
        },
      });
      window.ZopaMemoryAdapter.emitReady();
    }

    refreshMute();
    buildDeck();
  });
})();
