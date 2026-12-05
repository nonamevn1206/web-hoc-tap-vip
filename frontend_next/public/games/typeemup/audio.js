/* ==========================================================================
   TypeEmUp — Zopalish Procedural WebAudio SFX (Replaces unverified MP3/WAV)
   MIT Code Adapted for Zopalish SandboxedGameHost
   ========================================================================== */
export class AudioManager {
    constructor() {
        // States: 'sfx' (default crisp WebAudio SFX) or 'off' (muted)
        this.audioState = 'sfx';
        this.audioContext = null;
        this.musicPlaying = false;
    }

    ensureContext() {
        if (this.audioState === 'off') return null;
        if (!this.audioContext) {
            try {
                const AC = window.AudioContext || window.webkitAudioContext;
                if (AC) this.audioContext = new AC();
            } catch (_) {
                this.audioContext = null;
            }
        }
        if (this.audioContext && this.audioContext.state === 'suspended') {
            this.audioContext.resume().catch(() => {});
        }
        return this.audioContext;
    }

    playTone(startFreq, endFreq, duration, waveType = 'triangle', volume = 0.06) {
        if (this.audioState === 'off') return;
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
            gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.start(now);
            osc.stop(now + duration + 0.02);
        } catch (_) {
            // ignore WebAudio errors
        }
    }

    playExplosion() {
        this.playTone(210, 46, 0.19, 'sawtooth', 0.08);
        this.playTone(430, 120, 0.12, 'triangle', 0.04);
    }

    playClick() {
        this.playTone(680, 820, 0.038, 'sine', 0.035);
    }

    playShoot() {
        this.playTone(840, 320, 0.08, 'triangle', 0.055);
    }

    playError() {
        this.playTone(190, 115, 0.11, 'sawtooth', 0.045);
    }

    playWaveClear() {
        this.playTone(440, 587, 0.1, 'triangle', 0.05);
        setTimeout(() => this.playTone(587, 784, 0.1, 'triangle', 0.05), 85);
        setTimeout(() => this.playTone(784, 1046, 0.16, 'triangle', 0.06), 170);
    }

    startMusic() {
        this.musicPlaying = true;
    }

    stopMusic() {
        this.musicPlaying = false;
    }

    setMuted(muted) {
        this.audioState = muted ? 'off' : 'sfx';
        return this.audioState;
    }

    toggle() {
        this.audioState = this.audioState === 'off' ? 'sfx' : 'off';
        return this.audioState;
    }

    getState() {
        return this.audioState;
    }
}
