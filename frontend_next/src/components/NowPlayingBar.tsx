import React, { useEffect, useState } from 'react';
import { Loader2, Pause, Play, Square, Volume2, VolumeX, X } from 'lucide-react';
import {
  subscribeAudioState,
  zopaAudio,
  type AudioPlaybackState,
  type MediaKind,
} from '../lib/audio';
import { melodyPlayer, type MelodyPlaybackState } from '../lib/melodyPlayer';

const MEDIA_KIND_META: Record<MediaKind, { label: string; badgeClass: string }> = {
  pronunciation: {
    label: 'Phát âm',
    badgeClass: 'bg-indigo-500/15 text-indigo-700 dark:bg-indigo-400/20 dark:text-indigo-200',
  },
  natural_sound: {
    label: 'Âm thanh thật',
    badgeClass: 'bg-teal-500/15 text-teal-700 dark:bg-teal-400/20 dark:text-teal-200',
  },
  music: {
    label: 'Âm nhạc',
    badgeClass: 'bg-amber-500/15 text-amber-800 dark:bg-amber-400/20 dark:text-amber-200',
  },
  video: {
    label: 'Video',
    badgeClass: 'bg-rose-500/15 text-rose-700 dark:bg-rose-400/20 dark:text-rose-200',
  },
  story: {
    label: 'Truyện kể',
    badgeClass: 'bg-emerald-500/15 text-emerald-700 dark:bg-emerald-400/20 dark:text-emerald-200',
  },
  companion: {
    label: 'Zopa',
    badgeClass: 'bg-cyan-500/15 text-cyan-700 dark:bg-cyan-400/20 dark:text-cyan-200',
  },
};

function formatMediaTime(sec: number): string {
  const safe = Math.max(0, Number.isFinite(sec) ? sec : 0);
  if (safe < 60 && safe > 0 && safe < 10) {
    return `${safe.toFixed(1)}s`;
  }
  const total = Math.floor(safe);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export interface NowPlayingBarProps {
  strictExam?: boolean;
}

export const NowPlayingBar: React.FC<NowPlayingBarProps> = ({ strictExam = false }) => {
  const [audioState, setAudioState] = useState<AudioPlaybackState>(() => zopaAudio.getState());
  const [melodyState, setMelodyState] = useState<MelodyPlaybackState>(() => melodyPlayer.getState());
  const [melodyVol, setMelodyVol] = useState<number>(() => melodyPlayer.getVolume());
  const [prevVol, setPrevVol] = useState<number>(1.0);
  const [dismissedToken, setDismissedToken] = useState<string>('');

  useEffect(() => {
    const unsubAudio = subscribeAudioState((st) => setAudioState(st));
    const unsubMelody = melodyPlayer.subscribe((ms) => setMelodyState(ms));
    return () => {
      unsubAudio();
      unsubMelody();
    };
  }, []);

  if (strictExam) return null;

  const isAudioActive =
    audioState.status === 'playing' ||
    audioState.status === 'loading' ||
    audioState.status === 'paused';
  const isMelodyActive =
    !isAudioActive && (melodyState.status === 'playing' || melodyState.status === 'paused');

  if (!isAudioActive && !isMelodyActive) {
    return null;
  }

  const activeSessionKey = isAudioActive
    ? `a:${audioState.sessionToken}:${audioState.currentUrl}`
    : `m:${melodyState.songSlug}`;

  if (dismissedToken && dismissedToken === activeSessionKey) {
    return null;
  }

  const mediaTitle = isAudioActive
    ? audioState.mediaTitle || 'Âm thanh đang phát'
    : melodyState.songTitle || 'Nhạc đệm WebAudio';
  const mediaKind: MediaKind = isAudioActive
    ? audioState.mediaKind || 'natural_sound'
    : 'music';
  const kindMeta = MEDIA_KIND_META[mediaKind] || MEDIA_KIND_META.natural_sound;

  const isPlaying = isAudioActive ? audioState.playing : melodyState.status === 'playing';
  const isLoading = isAudioActive ? audioState.loading : false;

  const curVal = isAudioActive ? audioState.currentTime : melodyState.currentBeat;
  const maxVal = isAudioActive
    ? Math.max(0.1, audioState.duration)
    : Math.max(1, melodyState.totalBeats);
  const volume = isAudioActive ? audioState.volume : melodyVol;

  const handleTogglePlayPause = () => {
    if (isAudioActive) {
      if (audioState.playing) zopaAudio.pause();
      else void zopaAudio.resume();
    } else if (isMelodyActive) {
      if (melodyState.status === 'playing') melodyPlayer.pause();
      else melodyPlayer.resume();
    }
  };

  const handleImmediateStop = () => {
    melodyPlayer.stop();
    zopaAudio.stopAll();
    setDismissedToken('');
  };

  const handleSeek = (val: number) => {
    if (isAudioActive) {
      zopaAudio.seek(val);
    } else if (isMelodyActive) {
      melodyPlayer.seekBeat(val);
    }
  };

  const handleVolumeChange = (next: number) => {
    if (next > 0) setPrevVol(next);
    if (isAudioActive) {
      zopaAudio.setVolume(next);
    } else {
      setMelodyVol(next);
      melodyPlayer.setVolume(next);
    }
  };

  const handleToggleMute = () => {
    if (volume > 0) {
      setPrevVol(volume);
      handleVolumeChange(0);
    } else {
      handleVolumeChange(prevVol > 0 ? prevVol : 0.85);
    }
  };

  const handleClose = () => {
    setDismissedToken(activeSessionKey);
    melodyPlayer.stop();
    zopaAudio.stopAll();
  };

  return (
    <div
      role="region"
      aria-label="Thanh điều khiển phát media"
      data-now-playing-bar="true"
      className="pointer-events-none fixed inset-x-3 bottom-[76px] z-[42] flex justify-center lg:bottom-4"
    >
      <div className="aurora-glass-popover pointer-events-auto flex w-full max-w-[540px] flex-col gap-1.5 rounded-2xl border border-slate-200/85 px-3 py-2 shadow-xl backdrop-blur-xl dark:border-slate-700/80">
        <div className="flex items-center justify-between gap-2">
          {/* Kind badge + Title */}
          <div className="flex min-w-0 flex-1 items-center gap-2">
            <span
              className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-extrabold ${kindMeta.badgeClass}`}
            >
              {kindMeta.label}
            </span>
            <span className="truncate text-xs font-extrabold text-[#202C49] dark:text-white">
              {mediaTitle}
            </span>
          </div>

          {/* Transport: Play/Pause, Immediate Dừng (Stop), Volume, Close */}
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={handleTogglePlayPause}
              aria-label={isPlaying ? 'Tạm dừng' : 'Tiếp tục phát'}
              title={isPlaying ? 'Tạm dừng' : 'Phát'}
              className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-indigo-600 text-white shadow-xs transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              {isLoading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : isPlaying ? (
                <Pause className="h-3.5 w-3.5" />
              ) : (
                <Play className="ml-0.5 h-3.5 w-3.5" />
              )}
            </button>

            <button
              type="button"
              onClick={handleImmediateStop}
              aria-label="Dừng phát ngay lập tức"
              title="Dừng ngay lập tức"
              className="inline-flex h-7 items-center gap-1 rounded-full bg-rose-600 px-2.5 text-[11px] font-extrabold text-white shadow-xs transition-colors hover:bg-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500"
            >
              <Square className="h-3 w-3 fill-current" />
              <span>Dừng</span>
            </button>

            <div className="hidden items-center gap-1 sm:flex">
              <button
                type="button"
                onClick={handleToggleMute}
                aria-label={volume === 0 ? 'Bật âm lượng' : 'Tắt tiếng'}
                title={volume === 0 ? 'Bật âm lượng' : 'Tắt tiếng'}
                className="inline-flex h-7 w-7 items-center justify-center rounded-full text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                {volume === 0 ? (
                  <VolumeX className="h-3.5 w-3.5 text-rose-500" />
                ) : (
                  <Volume2 className="h-3.5 w-3.5 text-indigo-500 dark:text-indigo-300" />
                )}
              </button>
              <input
                type="range"
                aria-label="Âm lượng trình phát"
                min={0}
                max={1}
                step={0.05}
                value={volume}
                onChange={(e) => handleVolumeChange(parseFloat(e.target.value))}
                className="h-1 w-14 cursor-pointer accent-indigo-600"
              />
            </div>

            <button
              type="button"
              onClick={handleClose}
              aria-label="Đóng thanh phát"
              title="Đóng"
              className="inline-flex h-7 w-7 items-center justify-center rounded-full text-slate-500 hover:bg-slate-200/70 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Live Progress Bar + CurrentTime / Duration */}
        <div className="flex items-center gap-2">
          <input
            type="range"
            aria-label="Tiến độ phát"
            min={0}
            max={maxVal}
            step={isAudioActive ? 0.1 : 0.5}
            value={Math.min(maxVal, curVal)}
            onChange={(e) => handleSeek(parseFloat(e.target.value))}
            className="h-1.5 flex-1 cursor-pointer accent-teal-600"
          />
          <span className="shrink-0 font-mono text-[10px] font-bold text-slate-600 dark:text-slate-300">
            {isAudioActive
              ? `${formatMediaTime(audioState.currentTime)} / ${
                  audioState.duration > 0 ? formatMediaTime(audioState.duration) : '--:--'
                }`
              : `Nhịp ${melodyState.currentBeat.toFixed(0)}/${melodyState.totalBeats.toFixed(0)}`}
          </span>
        </div>
      </div>
    </div>
  );
};

export default NowPlayingBar;
