/* TypeEmUp Player Ship — MIT License (c) 2025 Michael Binder, adapted for Zopalish */
export class Player {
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

        // Thruster flame
        ctx.fillStyle = `rgba(56, 189, 248, ${0.7 * pulse})`;
        ctx.beginPath();
        ctx.moveTo(cx - 9, this.y + this.height - 2);
        ctx.lineTo(cx, this.y + this.height + 10 + pulse * 6);
        ctx.lineTo(cx + 9, this.y + this.height - 2);
        ctx.closePath();
        ctx.fill();

        // Main hull
        ctx.fillStyle = '#0284c7';
        ctx.strokeStyle = '#bae6fd';
        ctx.lineWidth = 2;
        ctx.shadowBlur = 14;
        ctx.shadowColor = 'rgba(56, 189, 248, 0.55)';

        ctx.beginPath();
        ctx.moveTo(cx, this.y);
        ctx.lineTo(this.x + this.width, this.y + this.height);
        ctx.lineTo(cx, this.y + this.height - 10);
        ctx.lineTo(this.x, this.y + this.height);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();

        // Cockpit
        ctx.fillStyle = '#e0f2fe';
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

        ctx.fillStyle = 'rgba(148, 163, 184, 0.25)';
        ctx.fillRect(barX, barY, barWidth, barHeight);

        const pct = Math.max(0, this.health / this.maxHealth);
        ctx.fillStyle = pct > 0.6 ? '#38bdf8' : pct > 0.3 ? '#fbbf24' : '#f43f5e';
        ctx.fillRect(barX, barY, barWidth * pct, barHeight);

        ctx.strokeStyle = '#94a3b8';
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
            speed: 12,
        };
    }
}
