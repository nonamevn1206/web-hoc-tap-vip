/* Word Sokoban — Adapted from MIT taniarascia/sokoban (c) 2021 Tania Rascia */
"use strict";

(function () {
  var POS_META = {
    N: { label: "NOUN", nameVi: "Danh từ", fill: "#0ea5e9", stroke: "#bae6fd", ped: "#0369a1" },
    V: { label: "VERB", nameVi: "Động từ", fill: "#f43f5e", stroke: "#fecdd3", ped: "#be123c" },
    ADJ: { label: "ADJ", nameVi: "Tính từ", fill: "#f59e0b", stroke: "#fde68a", ped: "#b45309" },
    ADV: { label: "ADV", nameVi: "Trạng từ", fill: "#a855f7", stroke: "#e9d5ff", ped: "#7e22ce" },
    PREP: { label: "PREP", nameVi: "Giới từ", fill: "#10b981", stroke: "#a7f3d0", ped: "#047857" },
  };

  var CHAR_TO_POS = {
    N: "N", V: "V", A: "ADJ", R: "ADV", P: "PREP",
    n: "N", v: "V", a: "ADJ", r: "ADV", p: "PREP",
  };

  var ROOMS = [
    {
      name: "Room 1: Hall of Nouns & Verbs",
      grid: [
        "#########",
        "#..n..v.#",
        "#.N...V.#",
        "#...@...#",
        "#.......#",
        "####D####",
      ],
    },
    {
      name: "Room 2: Adjective Alcove",
      grid: [
        "#########",
        "#n..a..v#",
        "#.......#",
        "#.N.A.V.#",
        "#...@...#",
        "####D####",
      ],
    },
    {
      name: "Room 3: Twin Corridors",
      grid: [
        "##########",
        "#n.#..a.v#",
        "#..#.....#",
        "#.N..A..V#",
        "#..#..@..#",
        "#........#",
        "#####D####",
      ],
    },
    {
      name: "Room 4: Adverb Vault",
      grid: [
        "###########",
        "#..n...v..#",
        "#..N...V..#",
        "#....@....#",
        "#..A...R..#",
        "#..a...r..#",
        "#####D#####",
      ],
    },
    {
      name: "Room 5: Grand Grammar Sanctum",
      grid: [
        "###########",
        "#n...#...v#",
        "#.N..#..V.#",
        "#....@....#",
        "#.A..#..P.#",
        "#a...#...p#",
        "#####D#####",
      ],
    },
  ];

  /* ---- Procedural WebAudio SFX (Zero External Audio Files) ---- */
  var audioCtx = null;
  var isMuted = false;

  function playSfx(kind) {
    if (isMuted) return;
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
        step: [320, 360, 0.04, "sine", 0.03],
        push: [220, 280, 0.07, "triangle", 0.06],
        match: [523.25, 783.99, 0.16, "triangle", 0.09],
        mismatch: [210, 150, 0.14, "sawtooth", 0.06],
        unlock: [587.33, 1046.5, 0.25, "sine", 0.1],
        victory: [523.25, 1174.66, 0.35, "triangle", 0.11],
      };
      var p = presets[kind] || presets.step;
      osc.type = p[3];
      osc.frequency.setValueAtTime(p[0], now);
      osc.frequency.exponentialRampToValueAtTime(p[1], now + p[2]);
      gain.gain.setValueAtTime(p[4], now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + p[2]);
      osc.start(now);
      osc.stop(now + p[2] + 0.02);
    } catch (_) {}
  }

  /* ---- Game State ---- */
  var canvas = null;
  var ctx = null;
  var roomIdx = 0;
  var moves = 0;
  var totalMoves = 0;
  var score = 0;
  var wordsMatched = 0;
  var paused = false;
  var gameFinished = false;
  var startTime = Date.now();
  var facing = "down";
  var undoStack = [];
  var state = null;
  var lastMatchedKey = {};

  function cloneState(s) {
    return {
      rows: s.rows,
      cols: s.cols,
      walls: s.walls,
      door: s.door,
      pedestals: s.pedestals,
      player: { x: s.player.x, y: s.player.y },
      crates: s.crates.map(function (c) {
        return { id: c.id, x: c.x, y: c.y, pos: c.pos, entry: c.entry };
      }),
    };
  }

  function loadRoom(index) {
    roomIdx = index;
    var roomDef = ROOMS[roomIdx];
    var grid = roomDef.grid;
    var rows = grid.length;
    var cols = grid[0].length;
    var walls = {};
    var pedestals = [];
    var crates = [];
    var player = { x: 1, y: 1 };
    var door = { x: Math.floor(cols / 2), y: rows - 1 };
    var usedWords = {};

    for (var y = 0; y < rows; y++) {
      for (var x = 0; x < cols; x++) {
        var ch = grid[y][x];
        if (ch === "#") {
          walls[x + "," + y] = true;
        } else if (ch === "@") {
          player = { x: x, y: y };
        } else if (ch === "D") {
          door = { x: x, y: y };
        } else if ("nvarp".indexOf(ch) >= 0) {
          pedestals.push({ x: x, y: y, pos: CHAR_TO_POS[ch] });
        } else if ("NVARP".indexOf(ch) >= 0) {
          var pos = CHAR_TO_POS[ch];
          var entry = window.ZopaAdapter ? window.ZopaAdapter.pickForPos(pos, usedWords) : { word: pos.toLowerCase(), vi: "", ipa: "", pos: pos };
          if (entry && entry.word) usedWords[entry.word] = true;
          crates.push({
            id: "c_" + crates.length,
            x: x,
            y: y,
            pos: pos,
            entry: entry,
          });
        }
      }
    }

    state = {
      rows: rows,
      cols: cols,
      walls: walls,
      door: door,
      pedestals: pedestals,
      player: player,
      crates: crates,
    };
    undoStack = [];
    moves = 0;
    lastMatchedKey = {};
    facing = "down";
    setStatus("Đẩy các thùng từ vựng vào đúng bệ từ loại để mở khóa cổng!");
    hideOverlays();
    updateHud();
    render();
  }

  function isRoomUnlocked() {
    if (!state) return false;
    for (var i = 0; i < state.pedestals.length; i++) {
      var ped = state.pedestals[i];
      var crate = findCrateAt(ped.x, ped.y);
      if (!crate || crate.pos !== ped.pos) return false;
    }
    return state.pedestals.length > 0;
  }

  function countMatched() {
    if (!state) return 0;
    var count = 0;
    for (var i = 0; i < state.pedestals.length; i++) {
      var ped = state.pedestals[i];
      var crate = findCrateAt(ped.x, ped.y);
      if (crate && crate.pos === ped.pos) count++;
    }
    return count;
  }

  function findCrateAt(x, y) {
    for (var i = 0; i < state.crates.length; i++) {
      if (state.crates[i].x === x && state.crates[i].y === y) return state.crates[i];
    }
    return null;
  }

  function findPedestalAt(x, y) {
    for (var i = 0; i < state.pedestals.length; i++) {
      if (state.pedestals[i].x === x && state.pedestals[i].y === y) return state.pedestals[i];
    }
    return null;
  }

  function setStatus(msg) {
    var el = document.getElementById("statusBanner");
    if (el) el.textContent = msg;
  }

  function hideOverlays() {
    document.getElementById("pauseOverlay")?.classList.add("hidden");
    document.getElementById("victoryOverlay")?.classList.add("hidden");
    document.getElementById("roomClearOverlay")?.classList.add("hidden");
  }

  function updateHud() {
    var roomLabel = document.getElementById("roomLabel");
    var movesLabel = document.getElementById("movesLabel");
    var scoreLabel = document.getElementById("scoreLabel");
    var matchedLabel = document.getElementById("matchedLabel");
    var legend = document.getElementById("crateLegend");
    var doorBadge = document.getElementById("doorBadge");

    if (roomLabel) roomLabel.textContent = "ROOM: " + (roomIdx + 1) + "/" + ROOMS.length;
    if (movesLabel) movesLabel.textContent = "MOVES: " + moves;
    if (scoreLabel) scoreLabel.textContent = "SCORE: " + score;
    var matched = countMatched();
    var totalPeds = state ? state.pedestals.length : 0;
    if (matchedLabel) matchedLabel.textContent = "MATCHED: " + matched + "/" + totalPeds;

    var unlocked = isRoomUnlocked();
    if (doorBadge) {
      doorBadge.textContent = unlocked ? "GATE: UNLOCKED (Bước vào cổng!)" : "GATE: LOCKED";
      doorBadge.style.color = unlocked ? "#34d399" : "#fcd34d";
    }

    if (legend && state) {
      legend.innerHTML = "";
      state.crates.forEach(function (c) {
        var ped = findPedestalAt(c.x, c.y);
        var ok = ped && ped.pos === c.pos;
        var row = document.createElement("div");
        row.className = "crate-row" + (ok ? " matched" : "");
        var meta = POS_META[c.pos] || POS_META.N;
        row.innerHTML =
          '<div><strong>' + c.entry.word + '</strong> <span style="color:#94a3b8;font-size:11px;">' + (c.entry.vi || "") + '</span></div>' +
          '<span class="pos-pill pos-' + c.pos + '">' + meta.label + '</span>';
        legend.appendChild(row);
      });
    }
  }

  function tryMove(dx, dy) {
    if (paused || gameFinished || !state) return;
    if (dx === 1) facing = "right";
    else if (dx === -1) facing = "left";
    else if (dy === -1) facing = "up";
    else if (dy === 1) facing = "down";

    var nx = state.player.x + dx;
    var ny = state.player.y + dy;

    if (state.walls[nx + "," + ny]) {
      render();
      return;
    }

    // Check Dungeon Door
    if (nx === state.door.x && ny === state.door.y) {
      if (isRoomUnlocked()) {
        playSfx("victory");
        advanceRoom();
      } else {
        playSfx("mismatch");
        setStatus("Cổng đang khóa! Hãy đẩy đủ thùng vào đúng bệ từ loại trước.");
      }
      return;
    }

    var crate = findCrateAt(nx, ny);
    if (crate) {
      var bx = nx + dx;
      var by = ny + dy;
      if (state.walls[bx + "," + by] || (bx === state.door.x && by === state.door.y) || findCrateAt(bx, by)) {
        playSfx("mismatch");
        render();
        return;
      }

      undoStack.push({
        snapshot: cloneState(state),
        moves: moves,
        score: score,
      });

      crate.x = bx;
      crate.y = by;
      state.player.x = nx;
      state.player.y = ny;
      moves++;
      totalMoves++;

      var ped = findPedestalAt(bx, by);
      if (ped) {
        if (ped.pos === crate.pos) {
          var key = roomIdx + ":" + crate.id;
          if (!lastMatchedKey[key]) {
            lastMatchedKey[key] = true;
            score += 60;
            wordsMatched++;
          }
          playSfx("match");
          setStatus("✅ Khớp chuẩn! \"" + crate.entry.word + "\" (" + POS_META[crate.pos].nameVi + ") — " + (crate.entry.vi || ""));
          window.ZopaAdapter?.emitWord(crate.entry, true);
          if (isRoomUnlocked()) {
            playSfx("unlock");
            setStatus("🔓 Cổng hầm ngục đã mở! Hãy bước vào cổng sáng phía dưới!");
          }
        } else {
          playSfx("mismatch");
          setStatus("⚠️ Chưa khớp: \"" + crate.entry.word + "\" là " + POS_META[crate.pos].label + ", bệ này cần " + POS_META[ped.pos].label + "!");
          window.ZopaAdapter?.emitWord(crate.entry, false);
        }
      } else {
        playSfx("push");
      }
    } else {
      undoStack.push({
        snapshot: cloneState(state),
        moves: moves,
        score: score,
      });
      state.player.x = nx;
      state.player.y = ny;
      moves++;
      totalMoves++;
      playSfx("step");
    }

    updateHud();
    render();
  }

  function undoMove() {
    if (paused || gameFinished || undoStack.length === 0) return;
    var prev = undoStack.pop();
    state = prev.snapshot;
    moves = prev.moves;
    score = prev.score;
    playSfx("step");
    setStatus("Đã hoàn tác bước vừa rồi.");
    updateHud();
    render();
  }

  function advanceRoom() {
    var roomBonus = Math.max(40, 140 - moves * 2);
    score += roomBonus;
    window.ZopaAdapter?.setHighScore(Math.max(window.ZopaAdapter.getHighScore(), score));

    if (roomIdx + 1 >= ROOMS.length) {
      gameFinished = true;
      var durationSec = Math.max(5, Math.round((Date.now() - startTime) / 1000));
      window.ZopaAdapter?.emitRun({
        score: score,
        bestScore: Math.max(window.ZopaAdapter.getHighScore(), score),
        accuracy: 100,
        wave: ROOMS.length,
        wordsCompleted: wordsMatched,
        maxCombo: ROOMS.length,
        durationSec: durationSec,
        reason: "victory",
      });
      var ov = document.getElementById("victoryOverlay");
      var vStats = document.getElementById("victoryStats");
      if (vStats) {
        vStats.textContent = "Tổng điểm: " + score + " • Tổng bước: " + totalMoves + " • Đã giải " + ROOMS.length + " phòng!";
      }
      if (ov) ov.classList.remove("hidden");
    } else {
      window.ZopaAdapter?.emitRun({
        score: score,
        bestScore: Math.max(window.ZopaAdapter.getHighScore(), score),
        accuracy: 100,
        wave: roomIdx + 1,
        wordsCompleted: wordsMatched,
        maxCombo: roomIdx + 1,
        durationSec: Math.max(1, Math.round((Date.now() - startTime) / 1000)),
        reason: "depth_clear",
      });
      var rc = document.getElementById("roomClearOverlay");
      var rText = document.getElementById("roomClearText");
      if (rText) {
        rText.textContent = "Phòng " + (roomIdx + 1) + " hoàn tất (+ " + roomBonus + " điểm thưởng)!";
      }
      if (rc) rc.classList.remove("hidden");
    }
    updateHud();
  }

  function render() {
    if (!ctx || !canvas || !state) return;
    var tile = Math.floor(Math.min(canvas.width / state.cols, canvas.height / state.rows));
    var offX = Math.floor((canvas.width - tile * state.cols) / 2);
    var offY = Math.floor((canvas.height - tile * state.rows) / 2);

    ctx.fillStyle = "#090f1d";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    var unlocked = isRoomUnlocked();

    // Floor & Walls & Pedestals & Door
    for (var y = 0; y < state.rows; y++) {
      for (var x = 0; x < state.cols; x++) {
        var px = offX + x * tile;
        var py = offY + y * tile;

        if (state.walls[x + "," + y]) {
          ctx.fillStyle = "#1e293b";
          ctx.fillRect(px, py, tile, tile);
          ctx.fillStyle = "#334155";
          ctx.fillRect(px + 2, py + 2, tile - 4, tile - 6);
          ctx.strokeStyle = "#0f172a";
          ctx.lineWidth = 2;
          ctx.strokeRect(px + 1, py + 1, tile - 2, tile - 2);
        } else {
          // Stone tile floor
          ctx.fillStyle = (x + y) % 2 === 0 ? "#0f172a" : "#131c31";
          ctx.fillRect(px, py, tile, tile);
          ctx.strokeStyle = "rgba(148, 163, 184, 0.08)";
          ctx.lineWidth = 1;
          ctx.strokeRect(px, py, tile, tile);
        }

        if (x === state.door.x && y === state.door.y) {
          ctx.fillStyle = unlocked ? "#065f46" : "#451a03";
          ctx.fillRect(px + 3, py + 3, tile - 6, tile - 6);
          ctx.strokeStyle = unlocked ? "#34d399" : "#f59e0b";
          ctx.lineWidth = 3;
          ctx.strokeRect(px + 4, py + 4, tile - 8, tile - 8);
          ctx.fillStyle = unlocked ? "#a7f3d0" : "#fde68a";
          ctx.font = "bold " + Math.max(10, Math.floor(tile * 0.2)) + "px ui-monospace, monospace";
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(unlocked ? "OPEN" : "LOCK", px + tile / 2, py + tile / 2);
        }

        var ped = findPedestalAt(x, y);
        if (ped) {
          var meta = POS_META[ped.pos] || POS_META.N;
          ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
          ctx.strokeStyle = meta.fill;
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          ctx.roundRect(px + 6, py + 6, tile - 12, tile - 12, 8);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = meta.stroke;
          ctx.font = "bold " + Math.max(10, Math.floor(tile * 0.21)) + "px ui-monospace, monospace";
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(meta.label, px + tile / 2, py + tile / 2);
        }
      }
    }

    // Crates
    state.crates.forEach(function (c) {
      var px = offX + c.x * tile;
      var py = offY + c.y * tile;
      var ped = findPedestalAt(c.x, c.y);
      var matched = ped && ped.pos === c.pos;
      var wrongPed = ped && ped.pos !== c.pos;
      var meta = POS_META[c.pos] || POS_META.N;

      ctx.fillStyle = matched ? "#065f46" : wrongPed ? "#7f1d1d" : "#1e293b";
      ctx.strokeStyle = matched ? "#34d399" : wrongPed ? "#fb7185" : meta.fill;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.roundRect(px + 5, py + 5, tile - 10, tile - 10, 10);
      ctx.fill();
      ctx.stroke();

      // Crate word label
      ctx.fillStyle = "#f8fafc";
      var wFont = Math.max(10, Math.min(14, Math.floor(tile * 0.21)));
      ctx.font = "800 " + wFont + "px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      var wordTxt = c.entry.word.length > 9 ? c.entry.word.slice(0, 8) + "…" : c.entry.word;
      ctx.fillText(wordTxt, px + tile / 2, py + tile * 0.41);

      // POS tag
      ctx.fillStyle = meta.stroke;
      ctx.font = "bold " + Math.max(9, Math.floor(tile * 0.16)) + "px ui-monospace, monospace";
      ctx.fillText("[" + meta.label + "]", px + tile / 2, py + tile * 0.69);
    });

    // Player Explorer Avatar
    var ex = offX + state.player.x * tile + tile / 2;
    var ey = offY + state.player.y * tile + tile / 2;
    var rad = Math.max(12, Math.floor(tile * 0.32));
    ctx.fillStyle = "#38bdf8";
    ctx.strokeStyle = "#e0f2fe";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(ex, ey, rad, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Directional eyes
    var ox = facing === "left" ? -4 : facing === "right" ? 4 : 0;
    var oy = facing === "up" ? -4 : facing === "down" ? 3 : 0;
    ctx.fillStyle = "#0f172a";
    ctx.beginPath();
    ctx.arc(ex - 4 + ox, ey - 1 + oy, 2.6, 0, Math.PI * 2);
    ctx.arc(ex + 4 + ox, ey - 1 + oy, 2.6, 0, Math.PI * 2);
    ctx.fill();
  }

  document.addEventListener("DOMContentLoaded", function () {
    canvas = document.getElementById("boardCanvas");
    ctx = canvas ? canvas.getContext("2d") : null;

    var cefrBadge = document.getElementById("cefrBadge");
    var muteBtn = document.getElementById("muteBtn");

    function refreshMuteUi() {
      if (muteBtn) muteBtn.textContent = isMuted ? "🔇 Muted" : "🔊 SFX";
    }

    document.getElementById("undoBtn")?.addEventListener("click", undoMove);
    document.getElementById("resetBtn")?.addEventListener("click", function () {
      loadRoom(roomIdx);
    });
    document.getElementById("muteBtn")?.addEventListener("click", function () {
      isMuted = !isMuted;
      refreshMuteUi();
    });
    document.getElementById("resumeBtn")?.addEventListener("click", function () {
      paused = false;
      hideOverlays();
    });
    document.getElementById("nextRoomBtn")?.addEventListener("click", function () {
      loadRoom(roomIdx + 1);
    });
    document.getElementById("playAgainBtn")?.addEventListener("click", function () {
      score = 0;
      totalMoves = 0;
      wordsMatched = 0;
      gameFinished = false;
      startTime = Date.now();
      loadRoom(0);
    });

    // D-pad buttons
    document.getElementById("dpadUp")?.addEventListener("click", function () { tryMove(0, -1); });
    document.getElementById("dpadDown")?.addEventListener("click", function () { tryMove(0, 1); });
    document.getElementById("dpadLeft")?.addEventListener("click", function () { tryMove(-1, 0); });
    document.getElementById("dpadRight")?.addEventListener("click", function () { tryMove(1, 0); });

    document.addEventListener("keydown", function (e) {
      if (e.isComposing) return;
      var k = e.key;
      if (k === "ArrowUp" || k === "w" || k === "W") { e.preventDefault(); tryMove(0, -1); }
      else if (k === "ArrowDown" || k === "s" || k === "S") { e.preventDefault(); tryMove(0, 1); }
      else if (k === "ArrowLeft" || k === "a" || k === "A") { e.preventDefault(); tryMove(-1, 0); }
      else if (k === "ArrowRight" || k === "d" || k === "D") { e.preventDefault(); tryMove(1, 0); }
      else if (k === "z" || k === "Z") { e.preventDefault(); undoMove(); }
      else if (k === "r" || k === "R") { e.preventDefault(); loadRoom(roomIdx); }
      else if (k === "Escape") {
        e.preventDefault();
        paused = !paused;
        if (paused) document.getElementById("pauseOverlay")?.classList.remove("hidden");
        else hideOverlays();
      }
    });

    if (window.ZopaAdapter) {
      window.ZopaAdapter.registerHandlers({
        onPause: function () {
          paused = true;
          document.getElementById("pauseOverlay")?.classList.remove("hidden");
        },
        onResume: function () {
          paused = false;
          hideOverlays();
        },
        onRestart: function () {
          score = 0;
          totalMoves = 0;
          wordsMatched = 0;
          gameFinished = false;
          startTime = Date.now();
          loadRoom(0);
        },
        onCefrChanged: function (c) {
          if (cefrBadge) cefrBadge.textContent = "CEFR " + c;
        },
        onWordsUpdated: function () {
          loadRoom(roomIdx);
        },
        onMuteChanged: function (m) {
          isMuted = Boolean(m);
          refreshMuteUi();
        },
      });
      window.ZopaAdapter.emitReady();
    }

    refreshMuteUi();
    loadRoom(0);
  });
})();
