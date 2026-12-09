import { zopaBus } from './zopaBus';

class ZolaSoundEngine {
  private audioEl: HTMLAudioElement | null = null;
  private unlocked = false;
  private localEnabled = false; // Muted by default until user gesture/opt-in

  public unlock(): void {
    this.unlocked = true;
  }

  public isEnabled(): boolean {
    const snap = zopaBus.getState();
    return Boolean(this.localEnabled && snap.settings.soundEnabled && !snap.strictExam);
  }

  public setEnabled(enabled: boolean): void {
    this.localEnabled = enabled;
    if (enabled) {
      this.unlock();
    } else {
      this.stop();
    }
  }

  public stop(): void {
    if (this.audioEl) {
      try {
        this.audioEl.pause();
        this.audioEl.currentTime = 0;
      } catch {
        // ignore audio stop errors
      }
    }
  }

  public playCue(cueName: string | null): void {
    if (!cueName || typeof window === 'undefined' || !this.unlocked) return;
    const snap = zopaBus.getState();
    // Hard silence during strict exams, active lesson audio playback, or mic listening
    if (snap.strictExam || snap.audioPlaying || snap.aiState === 'listening') {
      this.stop();
      return;
    }
    if (!this.isEnabled()) return;

    this.stop();
    const audio = new Audio();
    const canOgg = Boolean(audio.canPlayType && audio.canPlayType('audio/ogg; codecs="vorbis"'));
    const ext = canOgg ? 'ogg' : 'm4a';
    audio.src = `/assets/zola/audio/${cueName}.${ext}`;
    audio.volume = 0.42;
    this.audioEl = audio;
    void audio.play().catch(() => {
      // Autoplay/browser policy rejection handled silently
    });
  }
}

export const zolaSoundEngine = new ZolaSoundEngine();
