/* TypeEmUp Enemy & Boss Ship — MIT License (c) 2025 Michael Binder, adapted for Zopalish CEFR */
export class Enemy {
    constructor(x, y, entry, speed, isBoss = false) {
        this.x = x;
        this.y = y;
        const normalized = typeof entry === 'string'
            ? { word: entry, vi: '', ipa: '', pos: '', cefr: 'B1' }
            : entry;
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

        const baseColor = this.isBoss ? '#be123c' : '#1d4ed8';
        const highlightColor = this.isBoss ? '#fda4af' : '#93c5fd';
        const activeBaseColor = '#d97706';
        const activeHighlightColor = '#fde68a';

        ctx.fillStyle = this.active ? activeBaseColor : baseColor;
        ctx.strokeStyle = this.active ? activeHighlightColor : highlightColor;
        ctx.lineWidth = this.isBoss ? 2.5 : 2;
        ctx.shadowBlur = this.active ? 20 : 10;
        ctx.shadowColor = this.active
            ? 'rgba(253, 230, 138, 0.7)'
            : this.isBoss
            ? 'rgba(244, 63, 94, 0.55)'
            : 'rgba(147, 197, 253, 0.45)';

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

            // Left & right wings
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

        ctx.fillStyle = 'rgba(248, 113, 113, 0.22)';
        ctx.fillRect(barX, barY, barWidth, barHeight);

        const pct = Math.max(0, this.health / this.maxHealth);
        ctx.fillStyle = '#f43f5e';
        ctx.fillRect(barX, barY, barWidth * pct, barHeight);

        ctx.strokeStyle = '#fda4af';
        ctx.lineWidth = 1;
        ctx.strokeRect(barX, barY, barWidth, barHeight);

        ctx.save();
        ctx.font = 'bold 10px monospace';
        ctx.fillStyle = '#fda4af';
        ctx.textAlign = 'center';
        ctx.fillText(`BOSS ${this.health}/${this.maxHealth}`, this.x + this.width / 2, barY + barHeight + 11);
        ctx.restore();
    }

    drawWord(ctx) {
        ctx.save();
        ctx.font = this.isBoss ? 'bold 18px monospace' : 'bold 15px monospace';
        ctx.textBaseline = 'middle';

        const wordY = this.isBoss ? this.y + this.height + 32 : this.y + this.height + 16;
        const fullWidth = ctx.measureText(this.word).width;
        const pillW = fullWidth + 16;
        const pillH = this.isBoss ? 26 : 22;
        const centerX = this.x + this.width / 2;

        // Crisp dark pill behind word for legibility over starfield
        ctx.fillStyle = this.active ? 'rgba(30, 41, 59, 0.94)' : 'rgba(9, 13, 22, 0.88)';
        ctx.strokeStyle = this.active ? '#fbbf24' : this.isBoss ? '#fb7185' : 'rgba(125, 211, 252, 0.45)';
        ctx.lineWidth = this.active ? 1.8 : 1;
        ctx.beginPath();
        ctx.roundRect(centerX - pillW / 2, wordY - pillH / 2, pillW, pillH, 6);
        ctx.fill();
        ctx.stroke();

        const startX = centerX - fullWidth / 2;
        ctx.textAlign = 'left';

        if (this.typedChars > 0) {
            const typedText = this.word.substring(0, this.typedChars);
            ctx.fillStyle = '#4ade80';
            ctx.fillText(typedText, startX, wordY);
        }

        if (this.typedChars < this.word.length) {
            const remainingText = this.word.substring(this.typedChars);
            const typedWidth = this.typedChars > 0
                ? ctx.measureText(this.word.substring(0, this.typedChars)).width
                : 0;
            ctx.fillStyle = this.isBoss ? '#fecdd3' : '#e0f2fe';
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
        const normalized = typeof newEntry === 'string'
            ? { word: newEntry, vi: '', ipa: '', pos: '', cefr: 'B1' }
            : newEntry;
        this.entry = normalized;
        this.word = normalized.word;
        this.typedChars = 0;
        this.active = false;
    }
}

export function getRandomWordEntry(round = 1, excludedWords = [], isBoss = false) {
    if (window.ZopaAdapter && typeof window.ZopaAdapter.pickWordEntry === 'function') {
        const excludeSet = new Set(excludedWords);
        return window.ZopaAdapter.pickWordEntry(round, excludeSet, isBoss);
    }
    return { word: 'galaxy', vi: 'thiên hà', ipa: '/ˈɡæl.ək.si/', pos: 'n', cefr: 'B1' };
}
