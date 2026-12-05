/* ==========================================================================
   TypeBlaster — Adapted from github.com/lijoraj-p-r/TypeBlaster (MIT License)
   Commit: aee1e70d818715000464ae47d8c47ec42b7c0a39
   Zopalish Edition:
   - Procedural WebAudio SFX via window.ZopaSFX (no MP3/WAV dependencies)
   - CEFR Vocab Pack & Host Telemetry via window.ZopaAdapter
   - Top 48px safe HUD zone + clean target dock + mobile touch keyboard
   ========================================================================== */
"use strict";

const CONFIG = {
    canvas: null,
    ctx: null,
    width: 820,
    height: 520,
    topSafeY: 50,
    enemyBaseSpeed: 36, // pixels per second (delta-time driven)
    enemySpeedMultiplier: 1.0,
    spawnRate: 2100, // ms
    maxEnemies: 5,
    lives: 3,
    score: 0,
    wave: 1,
    combo: 0,
    maxCombo: 0,
    wordsCompleted: 0,
    charsCorrect: 0,
    charsTyped: 0,
    runStartMs: 0,
    pausedMs: 0,
    pauseStartedAt: 0,
    gameState: "start", // "start" | "playing" | "paused" | "gameover"
    lastSpawn: 0,
    lastFrameMs: 0,
    activeEnemy: null,
    typedText: "",
    stars: [],
    lasers: [],
};

const player = {
    x: 0,
    y: 0,
    width: 40,
    height: 30,
    color: "#38bdf8",
};

const enemies = [];
const explosions = [];
const particles = [];

function init() {
    CONFIG.canvas = document.getElementById("gameCanvas");
    CONFIG.ctx = CONFIG.canvas.getContext("2d");

    resizeCanvas();
    window.addEventListener("resize", resizeCanvas);

    createStars();
    updateHighScoreUI();
    updateCefrUI();
    buildTouchKeyboard();

    document.getElementById("startButton").addEventListener("click", () => {
        window.ZopaSFX?.unlock();
        window.ZopaSFX?.click();
        startGame();
    });
    document.getElementById("restartButton").addEventListener("click", () => {
        window.ZopaSFX?.unlock();
        window.ZopaSFX?.click();
        startGame();
    });
    document.getElementById("resumeButton")?.addEventListener("click", () => {
        window.ZopaSFX?.unlock();
        window.ZopaSFX?.click();
        resumeGame();
    });
    document.getElementById("pauseRestartButton")?.addEventListener("click", () => {
        window.ZopaSFX?.unlock();
        window.ZopaSFX?.click();
        startGame();
    });

    const kbToggle = document.getElementById("kbToggleBtn");
    const kbEl = document.getElementById("touchKeyboard");
    if (kbToggle && kbEl) {
        const isTouchDevice =
            "ontouchstart" in window || (navigator.maxTouchPoints || 0) > 0;
        if (isTouchDevice) {
            kbEl.classList.remove("hidden");
            kbToggle.textContent = "⌨ Ẩn phím";
        }
        kbToggle.addEventListener("click", () => {
            kbEl.classList.toggle("hidden");
            const visible = !kbEl.classList.contains("hidden");
            kbToggle.textContent = visible ? "⌨ Ẩn phím" : "⌨ Bàn phím";
            resizeCanvas();
        });
    }

    document.addEventListener("keydown", handleKeyPress);

    if (window.ZopaAdapter) {
        window.ZopaAdapter.registerHandlers({
            onPause: pauseGame,
            onResume: resumeGame,
            onRestart: startGame,
            onCefrChanged: updateCefrUI,
            onHighScoreLoaded: updateHighScoreUI,
        });
        window.ZopaAdapter.emitReady();
    }

    CONFIG.lastFrameMs = performance.now();
    requestAnimationFrame(gameLoop);
}

function resizeCanvas() {
    const stage = document.getElementById("canvasStage");
    const rect = stage ? stage.getBoundingClientRect() : null;
    const availW = rect && rect.width > 120 ? rect.width : window.innerWidth - 20;
    const availH = rect && rect.height > 120 ? rect.height : window.innerHeight - 120;

    CONFIG.width = Math.max(320, Math.min(860, Math.floor(availW)));
    CONFIG.height = Math.max(260, Math.min(560, Math.floor(availH)));

    CONFIG.canvas.width = CONFIG.width;
    CONFIG.canvas.height = CONFIG.height;

    player.x = CONFIG.width / 2 - player.width / 2;
    player.y = CONFIG.height - player.height - 16;

    if (CONFIG.stars.length === 0) {
        createStars();
    }
}

function createStars() {
    CONFIG.stars = [];
    for (let i = 0; i < 90; i++) {
        CONFIG.stars.push({
            x: Math.random() * CONFIG.width,
            y: Math.random() * CONFIG.height,
            size: 0.7 + Math.random() * 1.6,
            speed: 24 + Math.random() * 64,
        });
    }
}

function buildTouchKeyboard() {
    const kb = document.getElementById("touchKeyboard");
    if (!kb) return;
    const rows = [
        ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
        ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
        ["TAB", "z", "x", "c", "v", "b", "n", "m", "DEL"],
    ];
    kb.innerHTML = "";
    rows.forEach((row) => {
        const rowEl = document.createElement("div");
        rowEl.className = "kbRow";
        row.forEach((key) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "kbKey" + (key.length > 1 ? " wide" : "");
            btn.textContent = key === "TAB" ? "⇄ Đổi" : key === "DEL" ? "⌫ Xóa" : key.toUpperCase();
            btn.addEventListener("pointerdown", (e) => {
                e.preventDefault();
                window.ZopaSFX?.unlock();
                if (key === "TAB") {
                    cycleTargetEnemy();
                } else if (key === "DEL") {
                    processCharacterInput("Backspace");
                } else {
                    processCharacterInput(key);
                }
            });
            rowEl.appendChild(btn);
        });
        kb.appendChild(rowEl);
    });
}

function startGame() {
    CONFIG.gameState = "playing";
    CONFIG.score = 0;
    CONFIG.wave = 1;
    CONFIG.lives = 3;
    CONFIG.combo = 0;
    CONFIG.maxCombo = 0;
    CONFIG.wordsCompleted = 0;
    CONFIG.charsCorrect = 0;
    CONFIG.charsTyped = 0;
    CONFIG.runStartMs = performance.now();
    CONFIG.pausedMs = 0;
    CONFIG.pauseStartedAt = 0;
    CONFIG.lastSpawn = performance.now() - 1200;
    CONFIG.enemySpeedMultiplier = 1.0;
    CONFIG.spawnRate = 2100;
    CONFIG.maxEnemies = 5;
    CONFIG.typedText = "";
    CONFIG.activeEnemy = null;

    enemies.length = 0;
    explosions.length = 0;
    particles.length = 0;
    CONFIG.lasers.length = 0;

    document.getElementById("startScreen").classList.add("hidden");
    document.getElementById("pauseScreen").classList.add("hidden");
    document.getElementById("gameOverScreen").classList.add("hidden");
    document.getElementById("gameUI").classList.remove("hidden");
    document.getElementById("targetDock").classList.remove("hidden");

    resizeCanvas();
    updateUI();
    spawnEnemy();
    CONFIG.canvas.focus();
}

function pauseGame() {
    if (CONFIG.gameState !== "playing") return;
    CONFIG.gameState = "paused";
    CONFIG.pauseStartedAt = performance.now();
    document.getElementById("pauseScreen").classList.remove("hidden");
}

function resumeGame() {
    if (CONFIG.gameState !== "paused") return;
    if (CONFIG.pauseStartedAt > 0) {
        const pausedDelta = performance.now() - CONFIG.pauseStartedAt;
        CONFIG.pausedMs += pausedDelta;
        CONFIG.lastSpawn += pausedDelta;
        CONFIG.pauseStartedAt = 0;
    }
    CONFIG.gameState = "playing";
    document.getElementById("pauseScreen").classList.add("hidden");
    CONFIG.canvas.focus();
}

function computeStats() {
    const activeMs = Math.max(
        1000,
        performance.now() - CONFIG.runStartMs - CONFIG.pausedMs
    );
    const minutes = activeMs / 60000;
    const wpm = Math.round(CONFIG.charsCorrect / 5 / Math.max(0.05, minutes));
    const accuracy =
        CONFIG.charsTyped > 0
            ? Math.round((CONFIG.charsCorrect / CONFIG.charsTyped) * 100)
            : 100;
    return {
        wpm: Number.isFinite(wpm) ? wpm : 0,
        accuracy: Math.max(0, Math.min(100, accuracy)),
        durationSec: Math.round(activeMs / 1000),
    };
}

function gameOver() {
    CONFIG.gameState = "gameover";
    const { wpm, accuracy, durationSec } = computeStats();

    const prevBest = window.ZopaAdapter ? window.ZopaAdapter.getHighScore() : 0;
    const isNewHighScore = CONFIG.score > prevBest && CONFIG.score > 0;
    if (isNewHighScore && window.ZopaAdapter) {
        window.ZopaAdapter.setHighScore(CONFIG.score);
    }
    const bestScore = Math.max(prevBest, CONFIG.score);
    updateHighScoreUI();

    document.getElementById("newHighScore").classList.toggle("hidden", !isNewHighScore);
    document.getElementById("finalScore").textContent = `Điểm: ${CONFIG.score}`;
    const summaryEl = document.getElementById("runSummary");
    if (summaryEl) {
        summaryEl.textContent = `Wave ${CONFIG.wave} · ${CONFIG.wordsCompleted} từ · ${wpm} WPM · Chính xác ${accuracy}% · Max Combo x${CONFIG.maxCombo}`;
    }

    document.getElementById("gameOverScreen").classList.remove("hidden");
    document.getElementById("gameUI").classList.add("hidden");
    document.getElementById("targetDock").classList.add("hidden");

    window.ZopaAdapter?.emitRun({
        gameId: "typeblaster",
        score: CONFIG.score,
        bestScore,
        wave: CONFIG.wave,
        wordsCompleted: CONFIG.wordsCompleted,
        accuracy,
        wpm,
        maxCombo: CONFIG.maxCombo,
        durationSec,
        reason: "gameover",
    });
}

function gameLoop(now) {
    const dt = Math.min(0.05, Math.max(0.001, (now - CONFIG.lastFrameMs) / 1000));
    CONFIG.lastFrameMs = now;

    if (CONFIG.gameState === "playing") {
        update(now, dt);
    }
    render();
    requestAnimationFrame(gameLoop);
}

function update(now, dt) {
    CONFIG.stars.forEach((star) => {
        star.y += star.speed * dt;
        if (star.y > CONFIG.height) {
            star.y = 0;
            star.x = Math.random() * CONFIG.width;
        }
    });

    if (now - CONFIG.lastSpawn > CONFIG.spawnRate && enemies.length < CONFIG.maxEnemies) {
        spawnEnemy();
        CONFIG.lastSpawn = now;
    }

    for (let i = enemies.length - 1; i >= 0; i--) {
        const enemy = enemies[i];
        enemy.y += enemy.speed * dt;
        if (enemy.y + enemy.height >= player.y + 8) {
            enemies.splice(i, 1);
            CONFIG.lives -= 1;
            CONFIG.combo = 0;
            window.ZopaSFX?.error();
            if (CONFIG.activeEnemy === enemy) {
                CONFIG.activeEnemy = null;
                CONFIG.typedText = "";
            }
            if (CONFIG.lives <= 0) {
                gameOver();
                return;
            }
            updateUI();
        }
    }

    for (let i = CONFIG.lasers.length - 1; i >= 0; i--) {
        CONFIG.lasers[i].life -= dt;
        if (CONFIG.lasers[i].life <= 0) {
            CONFIG.lasers.splice(i, 1);
        }
    }

    for (let i = explosions.length - 1; i >= 0; i--) {
        explosions[i].life -= dt * 60;
        if (explosions[i].life <= 0) {
            explosions.splice(i, 1);
        }
    }

    for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i];
        p.x += p.vx * dt * 60;
        p.y += p.vy * dt * 60;
        p.life -= dt * 60;
        if (p.life <= 0) {
            particles.splice(i, 1);
        }
    }

    if (enemies.length > 0 && !CONFIG.activeEnemy) {
        CONFIG.activeEnemy = enemies.reduce((closest, enemy) =>
            enemy.y > closest.y ? enemy : closest
        );
    }

    const newWave = Math.floor(CONFIG.score / 450) + 1;
    if (newWave > CONFIG.wave) {
        CONFIG.wave = newWave;
        CONFIG.enemySpeedMultiplier = Math.min(2.6, 1.0 + (CONFIG.wave - 1) * 0.16);
        CONFIG.spawnRate = Math.max(850, 2100 - (CONFIG.wave - 1) * 115);
        CONFIG.maxEnemies = Math.min(9, 5 + Math.floor((CONFIG.wave - 1) / 2));
        window.ZopaSFX?.wave();
        const stats = computeStats();
        window.ZopaAdapter?.emitRun({
            gameId: "typeblaster",
            score: CONFIG.score,
            bestScore: Math.max(window.ZopaAdapter.getHighScore(), CONFIG.score),
            wave: CONFIG.wave,
            wordsCompleted: CONFIG.wordsCompleted,
            accuracy: stats.accuracy,
            wpm: stats.wpm,
            maxCombo: CONFIG.maxCombo,
            durationSec: stats.durationSec,
            reason: "wave",
        });
    }

    updateUI();
}

function spawnEnemy() {
    const activeWords = new Set(enemies.map((e) => e.word));
    const entry = window.ZopaAdapter
        ? window.ZopaAdapter.pickWordEntry(CONFIG.wave, activeWords)
        : { word: "galaxy", vi: "thiên hà", ipa: "/ˈɡæl.ək.si/", pos: "n", cefr: "B1" };

    const marginX = 76;
    const spanX = Math.max(40, CONFIG.width - marginX * 2);
    const speed =
        (CONFIG.enemyBaseSpeed + Math.random() * 12) * CONFIG.enemySpeedMultiplier;

    enemies.push({
        x: marginX + Math.random() * spanX - 25,
        y: CONFIG.topSafeY + 6,
        width: 48,
        height: 28,
        word: entry.word,
        vi: entry.vi || "",
        ipa: entry.ipa || "",
        pos: entry.pos || "",
        cefr: entry.cefr || "B1",
        typed: "",
        speed,
        color: getEnemyColor(CONFIG.wave),
    });
}

function getEnemyColor(wave) {
    if (wave <= 2) return "#fb7185";
    if (wave <= 4) return "#fb923c";
    if (wave <= 6) return "#ec4899";
    return "#a855f7";
}

function cycleTargetEnemy() {
    if (CONFIG.gameState !== "playing" || enemies.length <= 1) return;
    const sorted = [...enemies].sort((a, b) => b.y - a.y);
    const idx = sorted.indexOf(CONFIG.activeEnemy);
    const next = sorted[(idx + 1) % sorted.length];
    if (CONFIG.activeEnemy) {
        CONFIG.activeEnemy.typed = "";
    }
    CONFIG.activeEnemy = next;
    CONFIG.typedText = "";
    window.ZopaSFX?.click();
    updateActiveWordDisplay();
}

function handleKeyPress(event) {
    if (event.key === "Escape") {
        if (CONFIG.gameState === "playing") {
            pauseGame();
        } else if (CONFIG.gameState === "paused") {
            resumeGame();
        }
        return;
    }

    if (CONFIG.gameState === "start" && event.key === "Enter") {
        window.ZopaSFX?.unlock();
        startGame();
        return;
    }

    if (CONFIG.gameState !== "playing") return;

    if (event.key === "Tab") {
        event.preventDefault();
        cycleTargetEnemy();
        return;
    }

    if (event.key.length > 1 && event.key !== "Backspace") return;
    if (/^[a-zA-Z]$/.test(event.key) || event.key === "Backspace") {
        event.preventDefault();
    }
    window.ZopaSFX?.unlock();
    processCharacterInput(event.key);
}

function processCharacterInput(key) {
    if (CONFIG.gameState !== "playing") return;

    if (key === "Backspace") {
        if (CONFIG.typedText.length > 0) {
            CONFIG.typedText = CONFIG.typedText.slice(0, -1);
            if (CONFIG.activeEnemy) {
                CONFIG.activeEnemy.typed = CONFIG.typedText;
            }
            updateActiveWordDisplay();
        }
        return;
    }

    const char = String(key).toLowerCase();
    if (!/^[a-z]$/.test(char)) return;

    // If no active target or nothing typed yet and another ship matches first char, auto-lock closest matching ship
    if (!CONFIG.activeEnemy || CONFIG.typedText.length === 0) {
        const curExpected = CONFIG.activeEnemy
            ? CONFIG.activeEnemy.word[0]?.toLowerCase()
            : null;
        if (curExpected !== char) {
            const matching = enemies
                .filter((e) => e.word[0]?.toLowerCase() === char)
                .sort((a, b) => b.y - a.y);
            if (matching.length > 0) {
                if (CONFIG.activeEnemy) CONFIG.activeEnemy.typed = "";
                CONFIG.activeEnemy = matching[0];
            }
        }
    }

    if (!CONFIG.activeEnemy) return;

    CONFIG.charsTyped += 1;
    const expectedChar = CONFIG.activeEnemy.word[CONFIG.typedText.length]?.toLowerCase();

    if (char === expectedChar) {
        CONFIG.charsCorrect += 1;
        CONFIG.typedText += char;
        CONFIG.activeEnemy.typed = CONFIG.typedText;

        // Fire laser beam visual & synth
        CONFIG.lasers.push({
            x1: player.x + player.width / 2,
            y1: player.y,
            x2: CONFIG.activeEnemy.x + CONFIG.activeEnemy.width / 2,
            y2: CONFIG.activeEnemy.y + CONFIG.activeEnemy.height,
            life: 0.11,
        });
        window.ZopaSFX?.laser();

        if (CONFIG.typedText.toLowerCase() === CONFIG.activeEnemy.word.toLowerCase()) {
            destroyEnemy(CONFIG.activeEnemy);
        }
    } else {
        CONFIG.combo = 0;
        CONFIG.typedText = "";
        if (CONFIG.activeEnemy) {
            CONFIG.activeEnemy.typed = "";
        }
        window.ZopaSFX?.error();
    }

    updateActiveWordDisplay();
}

function destroyEnemy(enemy) {
    const index = enemies.indexOf(enemy);
    if (index === -1) return;
    enemies.splice(index, 1);

    createExplosion(enemy.x + enemy.width / 2, enemy.y + enemy.height / 2);
    window.ZopaSFX?.explosion();

    CONFIG.wordsCompleted += 1;
    CONFIG.combo += 1;
    CONFIG.maxCombo = Math.max(CONFIG.maxCombo, CONFIG.combo);
    CONFIG.score += enemy.word.length * 10 * CONFIG.wave + Math.min(50, CONFIG.combo * 5);

    window.ZopaAdapter?.emitWord(enemy, CONFIG.wave, CONFIG.combo);

    CONFIG.typedText = "";
    CONFIG.activeEnemy = null;
    updateUI();
}

function createExplosion(x, y) {
    explosions.push({
        x,
        y,
        radius: 0,
        maxRadius: 42,
        life: 20,
        color: "#fde047",
    });

    for (let i = 0; i < 16; i++) {
        particles.push({
            x,
            y,
            vx: (Math.random() - 0.5) * 7,
            vy: (Math.random() - 0.5) * 7,
            life: 28,
            color: ["#fde047", "#fb7185", "#38bdf8"][Math.floor(Math.random() * 3)],
        });
    }
}

function render() {
    const ctx = CONFIG.ctx;
    ctx.fillStyle = "#040714";
    ctx.fillRect(0, 0, CONFIG.width, CONFIG.height);

    // Subtle top HUD safe band divider
    ctx.fillStyle = "rgba(15, 23, 42, 0.55)";
    ctx.fillRect(0, 0, CONFIG.width, CONFIG.topSafeY);
    ctx.strokeStyle = "rgba(56, 189, 248, 0.18)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, CONFIG.topSafeY);
    ctx.lineTo(CONFIG.width, CONFIG.topSafeY);
    ctx.stroke();

    // Starfield
    ctx.fillStyle = "#e2e8f0";
    CONFIG.stars.forEach((star) => {
        ctx.beginPath();
        ctx.arc(star.x, star.y, star.size, 0, Math.PI * 2);
        ctx.fill();
    });

    if (CONFIG.gameState !== "playing" && CONFIG.gameState !== "paused") return;

    // Lasers
    CONFIG.lasers.forEach((l) => {
        ctx.strokeStyle = "#38bdf8";
        ctx.lineWidth = 3;
        ctx.globalAlpha = Math.max(0.2, l.life / 0.11);
        ctx.beginPath();
        ctx.moveTo(l.x1, l.y1);
        ctx.lineTo(l.x2, l.y2);
        ctx.stroke();
        ctx.globalAlpha = 1;
    });

    // Player ship
    drawShip(player.x, player.y, player.width, player.height, player.color, true, false);

    // Enemy ships + clean word pills
    enemies.forEach((enemy) => {
        const isTarget = enemy === CONFIG.activeEnemy;
        drawShip(enemy.x, enemy.y, enemy.width, enemy.height, enemy.color, false, isTarget);

        const word = enemy.word;
        const typed = enemy.typed || "";
        const remaining = word.slice(typed.length);

        ctx.font = "bold 14px ui-monospace, SFMono-Regular, Menlo, monospace";
        const fullW = ctx.measureText(word).width + 18;
        const cx = Math.max(fullW / 2 + 6, Math.min(CONFIG.width - fullW / 2 - 6, enemy.x + enemy.width / 2));
        const labelY = Math.max(CONFIG.topSafeY + 20, enemy.y - 8);

        ctx.fillStyle = isTarget ? "rgba(15, 23, 42, 0.94)" : "rgba(15, 23, 42, 0.78)";
        ctx.strokeStyle = isTarget ? "#38bdf8" : "rgba(148, 163, 184, 0.35)";
        ctx.lineWidth = isTarget ? 1.8 : 1;
        roundRect(ctx, cx - fullW / 2, labelY - 17, fullW, 22, 6);
        ctx.fill();
        ctx.stroke();

        ctx.textAlign = "left";
        const textStartX = cx - ctx.measureText(word).width / 2;
        if (typed.length > 0) {
            ctx.fillStyle = "#38bdf8";
            ctx.fillText(typed, textStartX, labelY - 1);
        }
        if (remaining.length > 0) {
            ctx.fillStyle = "#f8fafc";
            const typedW = ctx.measureText(typed).width;
            ctx.fillText(remaining, textStartX + typedW, labelY - 1);
        }
    });

    // Explosions
    explosions.forEach((explosion) => {
        const progress = Math.max(0, Math.min(1, 1 - explosion.life / 20));
        explosion.radius = explosion.maxRadius * progress;
        ctx.fillStyle = explosion.color;
        ctx.globalAlpha = Math.max(0, 1 - progress);
        ctx.beginPath();
        ctx.arc(explosion.x, explosion.y, explosion.radius, 0, Math.PI * 2);
        ctx.fill();
        ctx.globalAlpha = 1;
    });

    // Particles
    particles.forEach((particle) => {
        ctx.fillStyle = particle.color;
        ctx.globalAlpha = Math.max(0, particle.life / 28);
        ctx.fillRect(particle.x, particle.y, 3, 3);
        ctx.globalAlpha = 1;
    });
}

function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
}

function drawShip(x, y, width, height, color, isPlayer, isTarget) {
    const ctx = CONFIG.ctx;
    ctx.fillStyle = color;

    if (isPlayer) {
        ctx.beginPath();
        ctx.moveTo(x + width / 2, y);
        ctx.lineTo(x, y + height);
        ctx.lineTo(x + width, y + height);
        ctx.closePath();
        ctx.shadowBlur = 12;
        ctx.shadowColor = color;
        ctx.fill();
        ctx.shadowBlur = 0;
    } else {
        if (isTarget) {
            ctx.strokeStyle = "#38bdf8";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(x + width / 2, y + height / 2, width * 0.68, 0, Math.PI * 2);
            ctx.stroke();
        }
        ctx.beginPath();
        ctx.moveTo(x + width / 2, y + height);
        ctx.lineTo(x, y);
        ctx.lineTo(x + width, y);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = isTarget ? "#38bdf8" : "#e2e8f0";
        ctx.lineWidth = 1.6;
        ctx.stroke();
    }
}

function updateUI() {
    const { wpm, accuracy } = computeStats();
    document.getElementById("scoreDisplay").textContent = String(CONFIG.score);
    document.getElementById("waveDisplay").textContent = String(CONFIG.wave);
    document.getElementById("livesDisplay").textContent = String(CONFIG.lives);
    const wpmEl = document.getElementById("wpmDisplay");
    const accEl = document.getElementById("accDisplay");
    if (wpmEl) wpmEl.textContent = String(wpm);
    if (accEl) accEl.textContent = `${accuracy}%`;
    updateActiveWordDisplay();
}

function updateCefrUI() {
    const cefr = window.ZopaAdapter ? window.ZopaAdapter.getCefr() : "ALL";
    const label = cefr === "ALL" ? "A1–C2" : cefr;
    const badge = document.getElementById("cefrDisplay");
    const startBadge = document.getElementById("startCefrPill");
    if (badge) badge.textContent = label;
    if (startBadge) startBadge.textContent = `CEFR Pack: ${label}`;
}

function updateHighScoreUI() {
    const best = window.ZopaAdapter ? window.ZopaAdapter.getHighScore() : 0;
    const el = document.getElementById("highScoreDisplay");
    if (el) {
        el.textContent = best > 0 ? `Kỷ lục cá nhân: ${best}` : "Sẵn sàng lập kỷ lục đầu tiên";
    }
}

function updateActiveWordDisplay() {
    const activeWordEl = document.getElementById("activeWord");
    const ipaEl = document.getElementById("targetIpa");
    const posEl = document.getElementById("targetPos");
    const viEl = document.getElementById("targetVi");

    if (!CONFIG.activeEnemy) {
        activeWordEl.innerHTML = '<span style="color: #64748b; font-size: 0.95rem;">Đang chờ mục tiêu...</span>';
        if (ipaEl) ipaEl.textContent = "";
        if (posEl) { posEl.textContent = ""; posEl.style.display = "none"; }
        if (viEl) viEl.textContent = "Nhấn Tab để đổi tàu mục tiêu";
        return;
    }

    const word = CONFIG.activeEnemy.word;
    const typed = CONFIG.typedText || "";
    const remaining = word.slice(typed.length);

    activeWordEl.innerHTML = "";
    if (typed.length > 0) {
        const s1 = document.createElement("span");
        s1.className = "typed";
        s1.textContent = typed;
        activeWordEl.appendChild(s1);
    }
    if (remaining.length > 0) {
        const s2 = document.createElement("span");
        s2.className = "remaining";
        s2.textContent = remaining;
        activeWordEl.appendChild(s2);
    }

    if (ipaEl) ipaEl.textContent = CONFIG.activeEnemy.ipa || "";
    if (posEl) {
        posEl.textContent = CONFIG.activeEnemy.pos || CONFIG.activeEnemy.cefr || "";
        posEl.style.display = posEl.textContent ? "inline-block" : "none";
    }
    if (viEl) {
        viEl.textContent = CONFIG.activeEnemy.vi || "Gõ chính xác từ tiếng Anh";
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
} else {
    init();
}
