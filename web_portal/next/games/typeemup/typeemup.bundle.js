(() => {
  // public/games/typeemup/player.js
  var Player = class {
    constructor(canvas) {
      this.canvas = canvas;
      this.width = 60;
      this.height = 42;
      this.x = Math.max(0, canvas.width / 2 - this.width / 2);
      this.y = Math.max(40, canvas.height - this.height - 26);
      this.maxHealth = 100;
      this.health = this.maxHealth;
    }
    draw(ctx) {
      ctx.save();
      const cx = this.x + this.width / 2;
      const pulse = 0.75 + Math.sin(Date.now() * 0.014) * 0.25;
      ctx.fillStyle = `rgba(56, 189, 248, ${0.7 * pulse})`;
      ctx.beginPath();
      ctx.moveTo(cx - 9, this.y + this.height - 2);
      ctx.lineTo(cx, this.y + this.height + 10 + pulse * 6);
      ctx.lineTo(cx + 9, this.y + this.height - 2);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = "#0284c7";
      ctx.strokeStyle = "#bae6fd";
      ctx.lineWidth = 2;
      ctx.shadowBlur = 14;
      ctx.shadowColor = "rgba(56, 189, 248, 0.55)";
      ctx.beginPath();
      ctx.moveTo(cx, this.y);
      ctx.lineTo(this.x + this.width, this.y + this.height);
      ctx.lineTo(cx, this.y + this.height - 10);
      ctx.lineTo(this.x, this.y + this.height);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#e0f2fe";
      ctx.beginPath();
      ctx.arc(cx, this.y + this.height * 0.48, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      this.drawHealthBar(ctx);
    }
    drawHealthBar(ctx) {
      const barWidth = 96;
      const barHeight = 7;
      const barX = this.x + this.width / 2 - barWidth / 2;
      const barY = this.y + this.height + 12;
      ctx.fillStyle = "rgba(148, 163, 184, 0.25)";
      ctx.fillRect(barX, barY, barWidth, barHeight);
      const pct = Math.max(0, this.health / this.maxHealth);
      ctx.fillStyle = pct > 0.6 ? "#38bdf8" : pct > 0.3 ? "#fbbf24" : "#f43f5e";
      ctx.fillRect(barX, barY, barWidth * pct, barHeight);
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 1;
      ctx.strokeRect(barX, barY, barWidth, barHeight);
    }
    takeDamage(amount) {
      this.health = Math.max(0, this.health - amount);
      return this.health <= 0;
    }
    reset() {
      this.health = this.maxHealth;
    }
    shoot(targetX, targetY, targetEnemy = null) {
      return {
        x: this.x + this.width / 2,
        y: this.y,
        targetX,
        targetY,
        targetEnemy,
        speed: 12
      };
    }
  };

  // public/games/typeemup/enemy.js
  var Enemy = class {
    constructor(x, y, entry, speed, isBoss = false) {
      this.x = x;
      this.y = y;
      const normalized = typeof entry === "string" ? { word: entry, vi: "", ipa: "", pos: "", cefr: "B1" } : entry;
      this.entry = normalized;
      this.word = normalized.word;
      this.speed = speed;
      this.isBoss = isBoss;
      this.width = isBoss ? 120 : 44;
      this.height = isBoss ? 78 : 32;
      this.typedChars = 0;
      this.active = false;
      if (isBoss) {
        this.maxHealth = 5;
        this.health = this.maxHealth;
      }
    }
    update() {
      this.y += this.speed;
    }
    draw(ctx) {
      ctx.save();
      const baseColor = this.isBoss ? "#be123c" : "#1d4ed8";
      const highlightColor = this.isBoss ? "#fda4af" : "#93c5fd";
      const activeBaseColor = "#d97706";
      const activeHighlightColor = "#fde68a";
      ctx.fillStyle = this.active ? activeBaseColor : baseColor;
      ctx.strokeStyle = this.active ? activeHighlightColor : highlightColor;
      ctx.lineWidth = this.isBoss ? 2.5 : 2;
      ctx.shadowBlur = this.active ? 20 : 10;
      ctx.shadowColor = this.active ? "rgba(253, 230, 138, 0.7)" : this.isBoss ? "rgba(244, 63, 94, 0.55)" : "rgba(147, 197, 253, 0.45)";
      if (this.isBoss) {
        ctx.beginPath();
        ctx.moveTo(this.x + this.width / 2, this.y + this.height);
        ctx.lineTo(this.x, this.y + this.height / 3);
        ctx.lineTo(this.x + this.width / 4, this.y);
        ctx.lineTo(this.x + this.width * 0.75, this.y);
        ctx.lineTo(this.x + this.width, this.y + this.height / 3);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(this.x, this.y + this.height / 3);
        ctx.lineTo(this.x - 18, this.y + this.height / 2);
        ctx.lineTo(this.x, this.y + this.height / 2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(this.x + this.width, this.y + this.height / 3);
        ctx.lineTo(this.x + this.width + 18, this.y + this.height / 2);
        ctx.lineTo(this.x + this.width, this.y + this.height / 2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = this.active ? activeHighlightColor : highlightColor;
        ctx.beginPath();
        ctx.arc(this.x + this.width / 2, this.y + this.height / 2, 11, 0, Math.PI * 2);
        ctx.fill();
      } else {
        ctx.beginPath();
        ctx.moveTo(this.x + this.width / 2, this.y + this.height);
        ctx.lineTo(this.x, this.y);
        ctx.lineTo(this.x + this.width, this.y);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = this.active ? activeHighlightColor : highlightColor;
        ctx.beginPath();
        ctx.arc(this.x + this.width / 2, this.y + this.height * 0.34, 5, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
      if (this.isBoss) {
        this.drawBossHealthBar(ctx);
      }
      this.drawWord(ctx);
    }
    drawBossHealthBar(ctx) {
      const barWidth = this.width;
      const barHeight = 6;
      const barX = this.x;
      const barY = this.y + this.height + 6;
      ctx.fillStyle = "rgba(248, 113, 113, 0.22)";
      ctx.fillRect(barX, barY, barWidth, barHeight);
      const pct = Math.max(0, this.health / this.maxHealth);
      ctx.fillStyle = "#f43f5e";
      ctx.fillRect(barX, barY, barWidth * pct, barHeight);
      ctx.strokeStyle = "#fda4af";
      ctx.lineWidth = 1;
      ctx.strokeRect(barX, barY, barWidth, barHeight);
      ctx.save();
      ctx.font = "bold 10px monospace";
      ctx.fillStyle = "#fda4af";
      ctx.textAlign = "center";
      ctx.fillText(`BOSS ${this.health}/${this.maxHealth}`, this.x + this.width / 2, barY + barHeight + 11);
      ctx.restore();
    }
    drawWord(ctx) {
      ctx.save();
      ctx.font = this.isBoss ? "bold 18px monospace" : "bold 15px monospace";
      ctx.textBaseline = "middle";
      const wordY = this.isBoss ? this.y + this.height + 32 : this.y + this.height + 16;
      const fullWidth = ctx.measureText(this.word).width;
      const pillW = fullWidth + 16;
      const pillH = this.isBoss ? 26 : 22;
      const centerX = this.x + this.width / 2;
      ctx.fillStyle = this.active ? "rgba(30, 41, 59, 0.94)" : "rgba(9, 13, 22, 0.88)";
      ctx.strokeStyle = this.active ? "#fbbf24" : this.isBoss ? "#fb7185" : "rgba(125, 211, 252, 0.45)";
      ctx.lineWidth = this.active ? 1.8 : 1;
      ctx.beginPath();
      ctx.roundRect(centerX - pillW / 2, wordY - pillH / 2, pillW, pillH, 6);
      ctx.fill();
      ctx.stroke();
      const startX = centerX - fullWidth / 2;
      ctx.textAlign = "left";
      if (this.typedChars > 0) {
        const typedText = this.word.substring(0, this.typedChars);
        ctx.fillStyle = "#4ade80";
        ctx.fillText(typedText, startX, wordY);
      }
      if (this.typedChars < this.word.length) {
        const remainingText = this.word.substring(this.typedChars);
        const typedWidth = this.typedChars > 0 ? ctx.measureText(this.word.substring(0, this.typedChars)).width : 0;
        ctx.fillStyle = this.isBoss ? "#fecdd3" : "#e0f2fe";
        ctx.fillText(remainingText, startX + typedWidth, wordY);
      }
      ctx.restore();
    }
    isComplete() {
      return this.typedChars >= this.word.length;
    }
    hasReachedBottom(canvasHeight) {
      return this.y + this.height >= canvasHeight - 24;
    }
    takeDamage() {
      if (this.isBoss) {
        this.health -= 1;
        return this.health <= 0;
      }
      return true;
    }
    resetWord(newEntry) {
      const normalized = typeof newEntry === "string" ? { word: newEntry, vi: "", ipa: "", pos: "", cefr: "B1" } : newEntry;
      this.entry = normalized;
      this.word = normalized.word;
      this.typedChars = 0;
      this.active = false;
    }
  };
  function getRandomWordEntry(round = 1, excludedWords = [], isBoss = false) {
    if (window.ZopaAdapter && typeof window.ZopaAdapter.pickWordEntry === "function") {
      const excludeSet = new Set(excludedWords);
      return window.ZopaAdapter.pickWordEntry(round, excludeSet, isBoss);
    }
    return { word: "galaxy", vi: "thi\xEAn h\xE0", ipa: "/\u02C8\u0261\xE6l.\u0259k.si/", pos: "n", cefr: "B1" };
  }

  // public/games/typeemup/game.js
  var Game = class {
    constructor(canvas, audioManager2, hooks = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.audioManager = audioManager2;
      this.hooks = hooks;
      this.resizeCanvas();
      this._resizeHandler = () => this.resizeCanvas();
      window.addEventListener("resize", this._resizeHandler);
      this.player = new Player(this.canvas);
      this.enemies = [];
      this.bullets = [];
      this.particles = [];
      this.stars = [];
      this.lockOnIndicators = [];
      this.initStars();
      this.starSpeedMultiplier = 0;
      this.starAccelerating = false;
      this.round = 1;
      this.score = 0;
      this.enemiesDestroyed = 0;
      this.totalWordsCompleted = 0;
      this.combo = 0;
      this.maxCombo = 0;
      this.defeatedBosses = [];
      this.enemiesPerRound = 5;
      this.enemiesSpawned = 0;
      this.spawnTimer = 0;
      this.spawnInterval = 135;
      this.gameState = "start";
      this.pausedFromState = "playing";
      this.activeEnemy = null;
      this.isBossRound = false;
      this.bossEnemy = null;
      this.roundCompleting = false;
      this.roundTimeoutId = null;
      this.usedWordsThisRound = /* @__PURE__ */ new Set();
      this.roundStartTime = Date.now();
      this.totalCharactersTyped = 0;
      this.correctCharactersTyped = 0;
      this.gameStartTime = Date.now();
      this.overallCharactersTyped = 0;
      this.overallCorrectCharactersTyped = 0;
      this.shakeAmount = 0;
      this.shakeDuration = 0;
      this.flashAlpha = 0;
      this.flashColor = "#ffffff";
      this.animationId = null;
      this.gridFrame = 0;
    }
    resizeCanvas() {
      const oldWidth = this.canvas.width;
      const oldHeight = this.canvas.height;
      const rect = this.canvas.getBoundingClientRect();
      if (rect.width < 40 || rect.height < 40) return;
      this.canvas.width = Math.floor(rect.width);
      this.canvas.height = Math.floor(rect.height);
      if (this.player && oldWidth > 0 && oldHeight > 0) {
        const xRatio = this.canvas.width / oldWidth;
        this.player.x = Math.max(12, Math.min(this.canvas.width - this.player.width - 12, this.player.x * xRatio));
        this.player.y = Math.max(40, this.canvas.height - this.player.height - 26);
      }
      if (this.enemies && oldWidth > 0 && oldHeight > 0) {
        const xRatio = this.canvas.width / oldWidth;
        const yRatio = this.canvas.height / oldHeight;
        this.enemies.forEach((enemy) => {
          enemy.x = Math.max(16, Math.min(this.canvas.width - enemy.width - 16, enemy.x * xRatio));
          enemy.y = enemy.y * yRatio;
        });
      }
      this.initStars();
    }
    initStars() {
      this.stars = [];
      for (let i = 0; i < 90; i++) {
        this.stars.push({
          x: Math.random() * this.canvas.width,
          y: Math.random() * this.canvas.height,
          size: Math.random() * 2 + 0.6,
          baseSpeed: Math.random() * 2.8 + 0.8,
          opacity: Math.random() * 0.55 + 0.25
        });
      }
    }
    start() {
      this.gameLoop();
    }
    gameLoop() {
      this.update();
      this.draw();
      this.animationId = requestAnimationFrame(() => this.gameLoop());
    }
    pause() {
      if (this.gameState === "playing") {
        this.pausedFromState = "playing";
        this.gameState = "paused";
        document.getElementById("pauseOverlay")?.classList.remove("hidden");
      }
    }
    resume() {
      if (this.gameState === "paused") {
        this.gameState = this.pausedFromState || "playing";
        document.getElementById("pauseOverlay")?.classList.add("hidden");
      }
    }
    update() {
      if (this.gameState === "paused") return;
      this.updateStars();
      if (this.gameState !== "playing") return;
      if (this.starAccelerating && this.starSpeedMultiplier < 2.2) {
        this.starSpeedMultiplier += 8e-3;
      }
      if (this.shakeDuration > 0) {
        this.shakeDuration--;
        if (this.shakeDuration === 0) this.shakeAmount = 0;
      }
      if (this.flashAlpha > 0) {
        this.flashAlpha = Math.max(0, this.flashAlpha - 0.05);
      }
      if (!this.isBossRound) {
        this.spawnTimer++;
        if (this.enemiesSpawned < this.enemiesPerRound && this.spawnTimer >= this.spawnInterval) {
          this.spawnEnemy();
          this.spawnTimer = 0;
        }
      }
      for (let i = this.enemies.length - 1; i >= 0; i--) {
        const enemy = this.enemies[i];
        enemy.update();
        if (enemy.hasReachedBottom(this.canvas.height)) {
          this.enemies.splice(i, 1);
          const damage = enemy.isBoss ? 25 : 15;
          const gameOver = this.player.takeDamage(damage);
          this.combo = 0;
          this.updateHud();
          this.audioManager.playExplosion();
          if (this.activeEnemy === enemy) {
            this.activeEnemy = null;
            this.hooks.onTargetChange?.(null);
          }
          if (enemy.isBoss) {
            this.bossEnemy = null;
          }
          if (gameOver) {
            this.endGame();
            return;
          }
        }
      }
      for (let i = this.bullets.length - 1; i >= 0; i--) {
        const bullet = this.bullets[i];
        if (bullet.targetEnemy && this.enemies.includes(bullet.targetEnemy)) {
          bullet.targetX = bullet.targetEnemy.x + bullet.targetEnemy.width / 2;
          bullet.targetY = bullet.targetEnemy.y + bullet.targetEnemy.height / 2;
        }
        const dx = bullet.targetX - bullet.x;
        const dy = bullet.targetY - bullet.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < bullet.speed) {
          if (bullet.targetEnemy && this.enemies.includes(bullet.targetEnemy)) {
            const enemy = bullet.targetEnemy;
            this.createExplosion(enemy.x + enemy.width / 2, enemy.y + enemy.height / 2, enemy.isBoss);
            this.audioManager.playExplosion();
            this.hitEnemy(enemy);
            if (this.activeEnemy === enemy) {
              this.activeEnemy = null;
              this.hooks.onTargetChange?.(null);
            }
          }
          this.bullets.splice(i, 1);
        } else {
          bullet.x += dx / dist * bullet.speed;
          bullet.y += dy / dist * bullet.speed;
        }
      }
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.x += p.vx;
        p.y += p.vy;
        p.life--;
        p.alpha = p.life / p.maxLife;
        if (p.life <= 0) this.particles.splice(i, 1);
      }
      for (let i = this.lockOnIndicators.length - 1; i >= 0; i--) {
        const ind = this.lockOnIndicators[i];
        if (!ind.enemy || !this.enemies.includes(ind.enemy)) {
          if (!ind.destroying) {
            ind.destroying = true;
            ind.destroyProgress = 0;
          }
          ind.destroyProgress += 0.06;
          ind.rotation += 0.06;
          if (ind.destroyProgress >= 1) {
            this.lockOnIndicators.splice(i, 1);
          }
          continue;
        }
        if (ind.progress < 0.4) ind.progress += 0.025;
        ind.rotation += 0.03;
        if (ind.progress >= 0.4) {
          const tp = ind.enemy.typedChars / Math.max(1, ind.enemy.word.length);
          const targetOffset = 58 - 42 * tp;
          ind.currentOffset += (targetOffset - ind.currentOffset) * 0.16;
        }
      }
      if (this.isBossRound) {
        if (this.bossEnemy === null && this.enemies.length === 0 && !this.roundCompleting) {
          this.roundCompleting = true;
          this.starAccelerating = false;
          this.roundTimeoutId = setTimeout(() => {
            this.completeRound();
            this.roundCompleting = false;
          }, 1100);
        }
      } else if (this.enemiesSpawned >= this.enemiesPerRound && this.enemies.length === 0 && !this.roundCompleting) {
        this.roundCompleting = true;
        this.starAccelerating = false;
        this.roundTimeoutId = setTimeout(() => {
          this.completeRound();
          this.roundCompleting = false;
        }, 1100);
      }
    }
    draw() {
      this.ctx.fillStyle = "#090d16";
      this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
      this.drawStars();
      this.ctx.save();
      if (this.shakeAmount > 0) {
        const sx = (Math.random() - 0.5) * this.shakeAmount;
        const sy = (Math.random() - 0.5) * this.shakeAmount;
        this.ctx.translate(sx, sy);
      }
      this.drawGrid();
      if (this.gameState === "start") {
        this.drawStartScreen();
        this.ctx.restore();
        return;
      }
      if (this.particles.length > 0) {
        this.ctx.save();
        for (const p of this.particles) {
          this.ctx.globalAlpha = p.alpha;
          this.ctx.fillStyle = p.color;
          this.ctx.fillRect(p.x, p.y, p.size, p.size);
        }
        this.ctx.restore();
      }
      for (const b of this.bullets) {
        this.ctx.save();
        this.ctx.fillStyle = "#38bdf8";
        this.ctx.shadowBlur = 12;
        this.ctx.shadowColor = "#38bdf8";
        this.ctx.beginPath();
        this.ctx.arc(b.x, b.y, 4, 0, Math.PI * 2);
        this.ctx.fill();
        this.ctx.restore();
      }
      for (const enemy of this.enemies) {
        enemy.draw(this.ctx);
      }
      this.drawLockOnIndicators();
      this.player.draw(this.ctx);
      if (this.flashAlpha > 0) {
        this.ctx.save();
        this.ctx.globalAlpha = this.flashAlpha;
        this.ctx.fillStyle = this.flashColor;
        this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
        this.ctx.restore();
      }
      this.ctx.restore();
    }
    updateStars() {
      if (!this.starAccelerating && this.starSpeedMultiplier > 0) {
        this.starSpeedMultiplier = Math.max(0, this.starSpeedMultiplier - 0.025);
      }
      const mult = this.gameState === "start" ? 0.35 : this.starSpeedMultiplier;
      for (const s of this.stars) {
        s.y += s.baseSpeed * mult;
        if (s.y > this.canvas.height) {
          s.y = 0;
          s.x = Math.random() * this.canvas.width;
        }
      }
    }
    drawStars() {
      this.ctx.save();
      for (const s of this.stars) {
        this.ctx.globalAlpha = s.opacity;
        this.ctx.fillStyle = "#e0f2fe";
        this.ctx.fillRect(s.x, s.y, s.size, s.size);
      }
      this.ctx.restore();
    }
    drawGrid() {
      this.ctx.save();
      this.ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
      this.ctx.lineWidth = 1;
      for (let x = 0; x < this.canvas.width; x += 48) {
        this.ctx.beginPath();
        this.ctx.moveTo(x, 0);
        this.ctx.lineTo(x, this.canvas.height);
        this.ctx.stroke();
      }
      for (let y = 0; y < this.canvas.height; y += 48) {
        this.ctx.beginPath();
        this.ctx.moveTo(0, y);
        this.ctx.lineTo(this.canvas.width, y);
        this.ctx.stroke();
      }
      this.ctx.restore();
    }
    drawStartScreen() {
      this.ctx.save();
      this.ctx.textAlign = "center";
      this.ctx.font = "bold 40px monospace";
      this.ctx.fillStyle = "#e0f2fe";
      this.ctx.shadowBlur = 18;
      this.ctx.shadowColor = "rgba(56, 189, 248, 0.7)";
      this.ctx.fillText("TYPEEMUP", this.canvas.width / 2, this.canvas.height / 2 - 48);
      this.ctx.font = "bold 16px monospace";
      this.ctx.fillStyle = "#7dd3fc";
      this.ctx.shadowBlur = 8;
      this.ctx.fillText("LOCK-ON SPACE TYPING SHOOTER \u2022 CEFR VOCAB", this.canvas.width / 2, this.canvas.height / 2 - 12);
      const pulse = 0.55 + Math.sin(Date.now() / 280) * 0.45;
      this.ctx.globalAlpha = pulse;
      this.ctx.font = "bold 20px monospace";
      this.ctx.fillStyle = "#38bdf8";
      this.ctx.fillText("NH\u1EA4N SPACE HO\u1EB6C B\u1EA4M V\xC0O \u0110\xC2Y \u0110\u1EC2 B\u1EAET \u0110\u1EA6U", this.canvas.width / 2, this.canvas.height / 2 + 44);
      this.ctx.restore();
    }
    spawnEnemy() {
      const margin = Math.min(130, Math.max(70, this.canvas.width * 0.14));
      const usableW = Math.max(60, this.canvas.width - margin * 2);
      const x = margin + Math.random() * usableW;
      const y = -45;
      const baseSpeed = 0.3 + Math.min(this.round - 1, 20) * 0.025;
      const speed = baseSpeed + Math.random() * 0.08;
      const excluded = Array.from(this.usedWordsThisRound);
      const entry = getRandomWordEntry(this.round, excluded, false);
      this.usedWordsThisRound.add(entry.word);
      const enemy = new Enemy(x, y, entry, speed, false);
      this.enemies.push(enemy);
      this.enemiesSpawned++;
    }
    spawnBoss() {
      const x = Math.max(24, this.canvas.width / 2 - 60);
      const y = -90;
      const speed = 0.18;
      const excluded = Array.from(this.usedWordsThisRound);
      const entry = getRandomWordEntry(this.round, excluded, true);
      this.usedWordsThisRound.add(entry.word);
      const boss = new Enemy(x, y, entry, speed, true);
      this.enemies.push(boss);
      this.bossEnemy = boss;
      this.enemiesSpawned = 1;
    }
    shootEnemy(enemy) {
      const bullet = this.player.shoot(
        enemy.x + enemy.width / 2,
        enemy.y + enemy.height / 2,
        enemy
      );
      this.bullets.push(bullet);
      this.audioManager.playShoot();
      enemy.active = false;
      if (this.activeEnemy === enemy) {
        this.activeEnemy = null;
      }
      this.hooks.onTargetChange?.(null);
    }
    hitEnemy(enemy) {
      const destroyed = enemy.takeDamage();
      this.totalWordsCompleted++;
      this.combo++;
      this.maxCombo = Math.max(this.maxCombo, this.combo);
      window.ZopaAdapter?.emitWord(enemy.entry, this.round, this.combo);
      if (destroyed) {
        const idx = this.enemies.indexOf(enemy);
        if (idx > -1) this.enemies.splice(idx, 1);
        const points = enemy.word.length * 10 * (enemy.isBoss ? 2 : 1);
        this.score += points;
        this.enemiesDestroyed++;
        if (enemy.isBoss) {
          this.defeatedBosses.push(`Wave ${this.round} Boss`);
          this.bossEnemy = null;
          this.emitProgress("boss_slain");
        }
        this.updateHud();
      } else {
        const excluded = Array.from(this.usedWordsThisRound);
        const nextEntry = getRandomWordEntry(this.round, excluded, true);
        this.usedWordsThisRound.add(nextEntry.word);
        enemy.resetWord(nextEntry);
        this.removeLockOnIndicator(enemy);
      }
    }
    createExplosion(x, y, isBoss = false) {
      const colors = ["#38bdf8", "#f472b6", "#fbbf24", "#e0f2fe"];
      const count = isBoss ? 28 : 16;
      for (let i = 0; i < count; i++) {
        const ang = Math.PI * 2 * i / count;
        const spd = (isBoss ? 3.2 : 2) + Math.random() * 3;
        this.particles.push({
          x,
          y,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd,
          size: (isBoss ? 3.5 : 2.2) + Math.random() * 2.5,
          color: colors[i % colors.length],
          life: 28 + Math.random() * 18,
          maxLife: 46,
          alpha: 1
        });
      }
      if (isBoss) {
        this.triggerShake(10, 14);
        this.triggerFlash("#fb7185", 0.25);
      } else {
        this.triggerShake(5, 8);
        this.triggerFlash("#38bdf8", 0.14);
      }
    }
    createLockOnIndicator(enemy) {
      this.lockOnIndicators.push({
        enemy,
        progress: 0,
        rotation: 0,
        currentOffset: 58
      });
      this.audioManager.playClick();
    }
    removeLockOnIndicator(enemy) {
      this.lockOnIndicators = this.lockOnIndicators.filter((ind) => ind.enemy !== enemy);
    }
    drawLockOnIndicators() {
      if (!this.lockOnIndicators.length) return;
      this.ctx.save();
      for (const ind of this.lockOnIndicators) {
        if (ind.destroying) {
          if (!ind.lastX) {
            ind.lastX = ind.enemy ? ind.enemy.x + ind.enemy.width / 2 : 0;
            ind.lastY = ind.enemy ? ind.enemy.y + ind.enemy.height / 2 : 0;
          }
          const spread = ind.currentOffset + ind.destroyProgress * 70;
          const op = (1 - ind.destroyProgress) * 0.85;
          this.drawBracketRing(ind.lastX, ind.lastY, spread, ind.rotation, `rgba(251, 113, 133, ${op})`);
          continue;
        }
        if (!ind.enemy) continue;
        const ex = ind.enemy.x + ind.enemy.width / 2;
        const ey = ind.enemy.y + ind.enemy.height / 2;
        const px = this.player.x + this.player.width / 2;
        const py = this.player.y + this.player.height / 2;
        const cx = ind.progress < 0.4 ? px + (ex - px) * (ind.progress / 0.4) : ex;
        const cy = ind.progress < 0.4 ? py + (ey - py) * (ind.progress / 0.4) : ey;
        const offset = ind.progress < 0.4 ? 58 : ind.currentOffset;
        this.drawBracketRing(cx, cy, offset, ind.rotation, "rgba(251, 191, 36, 0.92)");
      }
      this.ctx.restore();
    }
    drawBracketRing(cx, cy, offset, rot, color) {
      const size = 14;
      this.ctx.save();
      this.ctx.strokeStyle = color;
      this.ctx.lineWidth = 2.2;
      this.ctx.translate(cx, cy);
      this.ctx.rotate(rot);
      const corners = [
        [-offset, -offset, 1, 1],
        [offset, -offset, -1, 1],
        [-offset, offset, 1, -1],
        [offset, offset, -1, -1]
      ];
      for (const [x, y, sx, sy] of corners) {
        this.ctx.beginPath();
        this.ctx.moveTo(x - sx * size, y);
        this.ctx.lineTo(x, y);
        this.ctx.lineTo(x, y - sy * size);
        this.ctx.stroke();
      }
      this.ctx.restore();
    }
    triggerShake(amount, duration) {
      this.shakeAmount = amount;
      this.shakeDuration = duration;
    }
    triggerFlash(color, intensity) {
      this.flashColor = color;
      this.flashAlpha = intensity;
    }
    getLiveStats() {
      const mins = Math.max(0.05, (Date.now() - this.gameStartTime) / 6e4);
      const wpm = Math.round(this.overallCorrectCharactersTyped / 5 / mins);
      const acc = this.overallCharactersTyped > 0 ? Math.round(this.overallCorrectCharactersTyped / this.overallCharactersTyped * 100) : 100;
      const durationSec = Math.max(1, Math.round((Date.now() - this.gameStartTime) / 1e3));
      return { wpm, accuracy: acc, durationSec };
    }
    emitProgress(reason) {
      const { wpm, accuracy, durationSec } = this.getLiveStats();
      const best = Math.max(this.score, window.ZopaAdapter?.getHighScore?.() || 0);
      window.ZopaAdapter?.setHighScore(best);
      window.ZopaAdapter?.emitRun({
        reason,
        score: this.score,
        bestScore: best,
        wpm,
        accuracy,
        wave: this.round,
        wordsCompleted: this.totalWordsCompleted,
        maxCombo: this.maxCombo,
        durationSec,
        defeatedBosses: this.defeatedBosses
      });
    }
    completeRound() {
      this.gameState = "roundComplete";
      this.audioManager.playWaveClear();
      const roundMins = Math.max(0.05, (Date.now() - this.roundStartTime) / 6e4);
      const wpm = Math.round(this.correctCharactersTyped / 5 / roundMins);
      const accuracy = this.totalCharactersTyped > 0 ? Math.round(this.correctCharactersTyped / this.totalCharactersTyped * 100) : 100;
      const secs = (Date.now() - this.roundStartTime) / 1e3;
      const timeMult = secs < 15 ? 3 : secs < 30 ? 2 : secs < 45 ? 1.5 : secs < 60 ? 1.25 : 1;
      const accMult = accuracy < 70 ? 0.25 : accuracy < 80 ? 0.5 : accuracy < 90 ? 0.75 : accuracy < 95 ? 0.9 : 1;
      const basePoints = this.isBossRound ? 500 : this.enemiesDestroyed * 100;
      const timeBonus = Math.round(basePoints * (timeMult - 1));
      const totalBeforeAcc = basePoints + timeBonus;
      const accPenalty = Math.round(totalBeforeAcc * (1 - accMult));
      const finalPoints = Math.round(totalBeforeAcc * accMult);
      this.score += finalPoints;
      this.updateHud();
      this.emitProgress("round_complete");
      document.getElementById("roundComplete")?.classList.remove("hidden");
      const roundScoreEl = document.getElementById("roundScore");
      if (roundScoreEl) roundScoreEl.textContent = `SCORE: ${this.score}`;
      const roundStatsEl = document.getElementById("roundStats");
      if (roundStatsEl) {
        roundStatsEl.textContent = `ENEMIES: ${this.enemiesDestroyed} | HULL: ${this.player.health}% | WPM: ${wpm} | ACCURACY: ${accuracy}%`;
      }
      const roundBonusEl = document.getElementById("roundBonus");
      if (roundBonusEl) {
        let html = "";
        if (timeBonus > 0) html += `<span class="time-bonus">TIME BONUS: +${timeBonus} (${timeMult}x)</span>`;
        if (accPenalty > 0) html += `<span class="accuracy-penalty">ACCURACY PENALTY: -${accPenalty} (${accMult}x)</span>`;
        roundBonusEl.innerHTML = html;
      }
    }
    nextRound() {
      this.round++;
      this.starAccelerating = true;
      this.isBossRound = this.round % 5 === 0;
      this.usedWordsThisRound.clear();
      this.enemiesSpawned = 0;
      this.enemiesDestroyed = 0;
      this.spawnTimer = 0;
      this.spawnInterval = Math.max(75, 135 - this.round * 3);
      if (this.isBossRound) {
        this.enemiesPerRound = 1;
        this.spawnBoss();
      } else {
        this.enemiesPerRound = Math.min(5 + Math.floor(this.round / 5), 12);
      }
      this.roundStartTime = Date.now();
      this.totalCharactersTyped = 0;
      this.correctCharactersTyped = 0;
      this.gameState = "playing";
      document.getElementById("roundComplete")?.classList.add("hidden");
      this.updateHud();
    }
    endGame() {
      this.gameState = "gameOver";
      this.audioManager.stopMusic();
      this.starAccelerating = false;
      const { wpm, accuracy } = this.getLiveStats();
      this.emitProgress("gameover");
      document.getElementById("gameOver")?.classList.remove("hidden");
      const fs = document.getElementById("finalScore");
      if (fs) fs.textContent = `FINAL SCORE: ${this.score}`;
      const fstats = document.getElementById("finalStats");
      if (fstats) fstats.textContent = `ROUND: ${this.round} | WPM: ${wpm} | ACCURACY: ${accuracy}%`;
    }
    restart() {
      if (this.roundTimeoutId) clearTimeout(this.roundTimeoutId);
      this.roundCompleting = false;
      this.round = 1;
      this.score = 0;
      this.enemiesDestroyed = 0;
      this.totalWordsCompleted = 0;
      this.combo = 0;
      this.maxCombo = 0;
      this.defeatedBosses = [];
      this.enemiesPerRound = 5;
      this.enemiesSpawned = 0;
      this.spawnTimer = 0;
      this.spawnInterval = 135;
      this.enemies = [];
      this.bullets = [];
      this.particles = [];
      this.lockOnIndicators = [];
      this.activeEnemy = null;
      this.hooks.onTargetChange?.(null);
      this.starSpeedMultiplier = 0;
      this.starAccelerating = true;
      this.isBossRound = false;
      this.bossEnemy = null;
      this.usedWordsThisRound.clear();
      this.roundStartTime = Date.now();
      this.totalCharactersTyped = 0;
      this.correctCharactersTyped = 0;
      this.gameStartTime = Date.now();
      this.overallCharactersTyped = 0;
      this.overallCorrectCharactersTyped = 0;
      this.player.reset();
      this.gameState = "playing";
      this.audioManager.startMusic();
      document.getElementById("gameOver")?.classList.add("hidden");
      document.getElementById("roundComplete")?.classList.add("hidden");
      document.getElementById("pauseOverlay")?.classList.add("hidden");
      this.updateHud();
    }
    updateHud() {
      const { wpm, accuracy } = this.getLiveStats();
      const rEl = document.getElementById("round");
      if (rEl) rEl.textContent = this.isBossRound ? `ROUND: ${this.round} [BOSS]` : `ROUND: ${this.round}`;
      const sEl = document.getElementById("score");
      if (sEl) sEl.textContent = `SCORE: ${this.score}`;
      const wEl = document.getElementById("wpm");
      if (wEl) wEl.textContent = `WPM: ${wpm}`;
      const aEl = document.getElementById("accuracy");
      if (aEl) aEl.textContent = `ACC: ${accuracy}%`;
      const hEl = document.getElementById("health");
      if (hEl) hEl.textContent = `HULL: ${this.player.health}%`;
    }
    trackTyping(isCorrect) {
      this.totalCharactersTyped++;
      this.overallCharactersTyped++;
      if (isCorrect) {
        this.correctCharactersTyped++;
        this.overallCorrectCharactersTyped++;
      } else {
        this.combo = 0;
      }
      this.updateHud();
    }
    startGame() {
      if (this.gameState === "start") {
        this.gameState = "playing";
        this.roundStartTime = Date.now();
        this.gameStartTime = Date.now();
        this.starSpeedMultiplier = 0;
        this.starAccelerating = true;
        this.audioManager.startMusic();
        this.updateHud();
      }
    }
    stop() {
      if (this.animationId) cancelAnimationFrame(this.animationId);
      if (this.roundTimeoutId) clearTimeout(this.roundTimeoutId);
      window.removeEventListener("resize", this._resizeHandler);
    }
  };

  // public/games/typeemup/audio.js
  var AudioManager = class {
    constructor() {
      this.audioState = "sfx";
      this.audioContext = null;
      this.musicPlaying = false;
    }
    ensureContext() {
      if (this.audioState === "off") return null;
      if (!this.audioContext) {
        try {
          const AC = window.AudioContext || window.webkitAudioContext;
          if (AC) this.audioContext = new AC();
        } catch (_) {
          this.audioContext = null;
        }
      }
      if (this.audioContext && this.audioContext.state === "suspended") {
        this.audioContext.resume().catch(() => {
        });
      }
      return this.audioContext;
    }
    playTone(startFreq, endFreq, duration, waveType = "triangle", volume = 0.06) {
      if (this.audioState === "off") return;
      const ctx = this.ensureContext();
      if (!ctx) return;
      try {
        const now = ctx.currentTime;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = waveType;
        osc.frequency.setValueAtTime(startFreq, now);
        if (endFreq && endFreq > 20) {
          osc.frequency.exponentialRampToValueAtTime(endFreq, now + duration);
        }
        gain.gain.setValueAtTime(volume, now);
        gain.gain.exponentialRampToValueAtTime(1e-4, now + duration);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now);
        osc.stop(now + duration + 0.02);
      } catch (_) {
      }
    }
    playExplosion() {
      this.playTone(210, 46, 0.19, "sawtooth", 0.08);
      this.playTone(430, 120, 0.12, "triangle", 0.04);
    }
    playClick() {
      this.playTone(680, 820, 0.038, "sine", 0.035);
    }
    playShoot() {
      this.playTone(840, 320, 0.08, "triangle", 0.055);
    }
    playError() {
      this.playTone(190, 115, 0.11, "sawtooth", 0.045);
    }
    playWaveClear() {
      this.playTone(440, 587, 0.1, "triangle", 0.05);
      setTimeout(() => this.playTone(587, 784, 0.1, "triangle", 0.05), 85);
      setTimeout(() => this.playTone(784, 1046, 0.16, "triangle", 0.06), 170);
    }
    startMusic() {
      this.musicPlaying = true;
    }
    stopMusic() {
      this.musicPlaying = false;
    }
    setMuted(muted) {
      this.audioState = muted ? "off" : "sfx";
      return this.audioState;
    }
    toggle() {
      this.audioState = this.audioState === "off" ? "sfx" : "off";
      return this.audioState;
    }
    getState() {
      return this.audioState;
    }
  };

  // public/games/typeemup/main.js
  var game = null;
  var audioManager = null;
  function renderTargetGloss(entry) {
    const box = document.getElementById("targetGloss");
    if (!box) return;
    if (!entry) {
      box.classList.add("hidden");
      return;
    }
    box.classList.remove("hidden");
    document.getElementById("glossWord").textContent = entry.word || "";
    document.getElementById("glossIpa").textContent = entry.ipa || "";
    const posEl = document.getElementById("glossPos");
    if (entry.pos) {
      posEl.textContent = entry.pos;
      posEl.classList.remove("hidden");
    } else {
      posEl.classList.add("hidden");
    }
    document.getElementById("glossVi").textContent = entry.vi ? `\u2192 ${entry.vi}` : "";
  }
  document.addEventListener("DOMContentLoaded", () => {
    const canvas = document.getElementById("gameCanvas");
    const wordInput = document.getElementById("wordInput");
    const audioToggle = document.getElementById("audioToggle");
    const audioIcon = document.getElementById("audioIcon");
    const cefrBadge = document.getElementById("cefrBadge");
    const unlockBtn = document.getElementById("unlockTargetBtn");
    audioManager = new AudioManager();
    game = new Game(canvas, audioManager, {
      onTargetChange: (entry) => renderTargetGloss(entry)
    });
    game.start();
    wordInput.focus();
    let previousInput = "";
    let isComposing = false;
    function clearLock() {
      if (game.activeEnemy) {
        game.removeLockOnIndicator(game.activeEnemy);
        game.activeEnemy.active = false;
        game.activeEnemy.typedChars = 0;
        game.activeEnemy = null;
      }
      wordInput.value = "";
      previousInput = "";
      renderTargetGloss(null);
    }
    function processInputValue(rawValue) {
      if (game.gameState !== "playing") {
        wordInput.value = "";
        previousInput = "";
        return;
      }
      const inputValue = rawValue.toLowerCase().replace(/[^a-z]/g, "");
      if (inputValue !== rawValue.toLowerCase()) {
        wordInput.value = inputValue;
      }
      if (inputValue.length === 0) {
        clearLock();
        return;
      }
      const isTyping = inputValue.length > previousInput.length;
      if (isTyping) audioManager.playClick();
      if (game.activeEnemy) {
        const word = game.activeEnemy.word.toLowerCase();
        if (word.startsWith(inputValue)) {
          game.activeEnemy.typedChars = inputValue.length;
          if (isTyping) game.trackTyping(true);
          if (inputValue === word) {
            game.shootEnemy(game.activeEnemy);
            wordInput.value = "";
            previousInput = "";
            return;
          }
        } else {
          let switched = false;
          for (const enemy of game.enemies) {
            if (enemy !== game.activeEnemy && enemy.word.toLowerCase().startsWith(inputValue)) {
              game.removeLockOnIndicator(game.activeEnemy);
              game.activeEnemy.active = false;
              game.activeEnemy.typedChars = 0;
              enemy.active = true;
              enemy.typedChars = inputValue.length;
              game.activeEnemy = enemy;
              game.createLockOnIndicator(enemy);
              renderTargetGloss(enemy.entry);
              if (isTyping) game.trackTyping(true);
              switched = true;
              if (inputValue === enemy.word.toLowerCase()) {
                game.shootEnemy(enemy);
                wordInput.value = "";
                previousInput = "";
                return;
              }
              break;
            }
          }
          if (!switched) {
            if (isTyping) {
              game.trackTyping(false);
              audioManager.playError();
              window.ZopaAdapter?.emitWord(game.activeEnemy.entry, game.round, 0, false);
            }
            clearLock();
            return;
          }
        }
      } else {
        let found = false;
        for (const enemy of game.enemies) {
          if (enemy.word.toLowerCase().startsWith(inputValue)) {
            enemy.active = true;
            enemy.typedChars = inputValue.length;
            game.activeEnemy = enemy;
            game.createLockOnIndicator(enemy);
            renderTargetGloss(enemy.entry);
            if (isTyping) game.trackTyping(true);
            found = true;
            if (inputValue === enemy.word.toLowerCase()) {
              game.shootEnemy(enemy);
              wordInput.value = "";
              previousInput = "";
              return;
            }
            break;
          }
        }
        if (!found) {
          if (isTyping) {
            game.trackTyping(false);
            audioManager.playError();
          }
          wordInput.value = "";
          previousInput = "";
          return;
        }
      }
      previousInput = inputValue;
    }
    wordInput.addEventListener("compositionstart", () => {
      isComposing = true;
    });
    wordInput.addEventListener("compositionend", (e) => {
      isComposing = false;
      processInputValue(e.target.value);
    });
    wordInput.addEventListener("input", (e) => {
      if (isComposing || e.isComposing) return;
      processInputValue(e.target.value);
    });
    canvas.addEventListener("click", () => {
      if (game.gameState === "start") {
        game.startGame();
      }
      wordInput.focus();
    });
    unlockBtn?.addEventListener("click", () => {
      clearLock();
      wordInput.focus();
    });
    const mobileKb = document.getElementById("mobileKb");
    const toggleMobileKbBtn = document.getElementById("toggleMobileKbBtn");
    const isCoarsePointer = typeof window.matchMedia === "function" && window.matchMedia("(pointer: coarse)").matches;
    if (isCoarsePointer && mobileKb) {
      mobileKb.classList.remove("hidden");
    }
    toggleMobileKbBtn?.addEventListener("click", () => {
      mobileKb?.classList.toggle("hidden");
      wordInput.focus();
    });
    mobileKb?.addEventListener("click", (e) => {
      const btn = e.target instanceof Element ? e.target.closest("button[data-key], button[data-action]") : null;
      if (!btn) return;
      const action = btn.getAttribute("data-action");
      const keyChar = btn.getAttribute("data-key");
      if (action === "start") {
        if (game.gameState === "start") game.startGame();
        else if (game.gameState === "roundComplete") {
          clearLock();
          game.nextRound();
        } else if (game.gameState === "gameOver") {
          clearLock();
          game.restart();
        }
        return;
      }
      if (action === "backspace") {
        wordInput.value = wordInput.value.slice(0, -1);
        processInputValue(wordInput.value);
        return;
      }
      if (keyChar) {
        if (game.gameState === "start") game.startGame();
        wordInput.value = (wordInput.value || "") + keyChar;
        processInputValue(wordInput.value);
      }
    });
    document.getElementById("resumeBtn")?.addEventListener("click", () => {
      game.resume();
      wordInput.focus();
    });
    document.getElementById("restartFromPauseBtn")?.addEventListener("click", () => {
      clearLock();
      game.restart();
      wordInput.focus();
    });
    document.getElementById("restartBtn")?.addEventListener("click", () => {
      clearLock();
      game.restart();
      wordInput.focus();
    });
    document.getElementById("nextRoundBtn")?.addEventListener("click", () => {
      clearLock();
      game.nextRound();
      wordInput.focus();
    });
    document.addEventListener("keydown", (e) => {
      if (e.isComposing || e.key === "Process") return;
      if (e.key === "Escape") {
        e.preventDefault();
        if (game.gameState === "playing") game.pause();
        else if (game.gameState === "paused") {
          game.resume();
          wordInput.focus();
        }
        return;
      }
      if (e.key === "Tab" && game.gameState === "playing") {
        e.preventDefault();
        clearLock();
        wordInput.focus();
        return;
      }
      if (e.code === "Space") {
        if (game.gameState === "start") {
          e.preventDefault();
          game.startGame();
          wordInput.focus();
        } else if (game.gameState === "roundComplete") {
          e.preventDefault();
          clearLock();
          game.nextRound();
          wordInput.focus();
        } else if (game.gameState === "gameOver") {
          e.preventDefault();
          clearLock();
          game.restart();
          wordInput.focus();
        }
      }
    });
    function updateAudioIcon() {
      const st = audioManager.getState();
      if (st === "off") {
        audioToggle.classList.add("muted");
        audioIcon.textContent = "\u{1F507} MUTE";
      } else {
        audioToggle.classList.remove("muted");
        audioIcon.textContent = "\u{1F50A} SFX";
      }
    }
    audioToggle.addEventListener("click", () => {
      audioManager.toggle();
      updateAudioIcon();
      wordInput.focus();
    });
    updateAudioIcon();
    if (window.ZopaAdapter) {
      window.ZopaAdapter.registerHandlers({
        onPause: () => game.pause(),
        onResume: () => {
          game.resume();
          wordInput.focus();
        },
        onRestart: () => {
          clearLock();
          game.restart();
          wordInput.focus();
        },
        onCefrChanged: (nextCefr) => {
          if (cefrBadge) cefrBadge.textContent = `CEFR ${nextCefr}`;
        },
        onMuteChanged: (muted) => {
          audioManager.setMuted(muted);
          updateAudioIcon();
        }
      });
      window.ZopaAdapter.emitReady();
    }
  });
  window.addEventListener("beforeunload", () => {
    if (game) game.stop();
  });
})();
