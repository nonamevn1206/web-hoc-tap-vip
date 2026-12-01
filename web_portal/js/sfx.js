/* ==========================================================================
   OmniEnglish AI — 0 KB WebAudio SFX Synthesizer (window.OmniSFX)
   Harmonic chimes, tactile 3D card flip, combo x1–x4 fanfare, soft typo thud
   ========================================================================== */
(function () {
  'use strict';

  const STORAGE_KEY = 'omni_sfx_muted';
  let audioCtx = null;
  let muted = localStorage.getItem(STORAGE_KEY) === '1';

  function getCtx() {
    if (!audioCtx && (window.AudioContext || window.webkitAudioContext)) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      audioCtx = new Ctx();
    }
    if (audioCtx && audioCtx.state === 'suspended') {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function scheduleTone(freq, duration, type = 'sine', gainVal = 0.08, delay = 0, freqEnd = null) {
    if (muted) return;
    const ctx = getCtx();
    if (!ctx) return;

    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (freqEnd !== null) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), now + duration);
    }

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(gainVal, now + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + duration + 0.03);
  }

  function playTactileClick(pitch = 620) {
    if (muted) return;
    const ctx = getCtx();
    if (!ctx) return;
    const now = ctx.currentTime;

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(pitch, now);
    osc.frequency.exponentialRampToValueAtTime(160, now + 0.045);

    gain.gain.setValueAtTime(0.06, now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.05);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.055);
  }

  const OmniSFX = {
    isMuted() {
      return muted;
    },

    setMuted(val) {
      muted = Boolean(val);
      localStorage.setItem(STORAGE_KEY, muted ? '1' : '0');
      if (window.OmniState) window.OmniState.sfxMuted = muted;
      return muted;
    },

    toggleMute() {
      const next = this.setMuted(!muted);
      if (!next) this.play('click');
      return next;
    },

    play(kind, comboLevel = 1) {
      if (muted) return;
      try {
        if (kind === 'click') {
          playTactileClick(580);
        } else if (kind === 'flip') {
          // Tactile 3D card whoosh + subtle snap
          playTactileClick(460);
          scheduleTone(540, 0.075, 'sine', 0.045, 0.025, 760);
        } else if (kind === 'success' || kind === 'chime') {
          // Warm harmonic triad chime (C5 -> E5 -> G5)
          scheduleTone(523.25, 0.16, 'sine', 0.075, 0);
          scheduleTone(659.25, 0.18, 'triangle', 0.065, 0.065);
          scheduleTone(783.99, 0.24, 'sine', 0.08, 0.13);
        } else if (kind === 'combo') {
          const lvl = Math.min(4, Math.max(1, Number(comboLevel) || 1));
          const chords = {
            1: [523.25, 659.25, 783.99],
            2: [587.33, 739.99, 880.0],
            3: [659.25, 830.61, 987.77, 1174.66],
            4: [783.99, 987.77, 1174.66, 1567.98],
          };
          (chords[lvl] || chords[2]).forEach((f, idx) => {
            scheduleTone(f, 0.2, idx % 2 === 0 ? 'sine' : 'triangle', 0.075, idx * 0.065);
          });
        } else if (kind === 'error' || kind === 'thud') {
          // Soft low thud (gentle, non-jarring) on typos/mistakes
          scheduleTone(165, 0.14, 'sine', 0.085, 0, 82);
          scheduleTone(124, 0.16, 'triangle', 0.055, 0.04, 68);
        } else if (kind === 'levelup') {
          [523.25, 659.25, 783.99, 1046.5, 1318.51].forEach((f, idx) => {
            scheduleTone(f, 0.22, 'triangle', 0.075, idx * 0.08);
          });
        }
      } catch (_) {}
    },

    combo(level = 2) {
      this.play('combo', level);
    },

    thud() {
      this.play('thud');
    },
  };

  window.OmniSFX = OmniSFX;
})();
