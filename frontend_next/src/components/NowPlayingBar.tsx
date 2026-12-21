import React, { useEffect, useState } from 'react';
import {
  subscribeAudioState,
  zopaAudio,
  type AudioPlaybackState,
  type MediaKind,
} from '../lib/audio';
import { melodyPlayer, type MelodyPlaybackState } from '../lib/melodyPlayer';
import { GlassMiniPlayer } from './glass';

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
    label: 'Hướng dẫn',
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
    <GlassMiniPlayer
      title={mediaTitle}
      subtitle={
        isAudioActive
          ? `${formatMediaTime(audioState.currentTime)} / ${
              audioState.duration > 0 ? formatMediaTime(audioState.duration) : '--:--'
            }`
          : `Nhịp ${melodyState.currentBeat.toFixed(0)}/${melodyState.totalBeats.toFixed(0)}`
      }
      badgeText={kindMeta.label}
      isPlaying={isPlaying}
      isLoading={isLoading}
      currentTime={curVal}
      duration={maxVal}
      volume={volume}
      onTogglePlay={handleTogglePlayPause}
      onSeek={handleSeek}
      onVolumeChange={handleVolumeChange}
      onStop={handleClose}
    />
  );
};

export default NowPlayingBar;
