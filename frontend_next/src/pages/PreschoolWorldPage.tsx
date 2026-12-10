import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Baby,
  BookOpen,
  Camera,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eraser,
  ExternalLink,
  Film,
  Gamepad2,
  Headphones,
  Music,
  Pause,
  Pencil,
  Play,
  Puzzle,
  RotateCcw,
  Shapes,
  Sparkles,
  ShieldCheck,
  Volume2,
  Youtube,
} from 'lucide-react';
import { useLearnerPreferences } from '../components/Layout';
import { RealMediaExplorer } from '../components/RealMediaExplorer';
import {
  SharedMusicVideoStudio,
  type InstrumentalGap,
  type LyricLine,
  type MusicTrackDetail,
} from '../components/SharedMusicVideoStudio';
import type { MediaTimingStatus } from '../lib/mediaController';
import { apiGet } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import {
  melodyPlayer,
  type MelodyPlaybackState,
  type MelodySong,
} from '../lib/melodyPlayer';
import {
  BoundedConfetti,
  HoverLift,
  usePrefersReducedMotion,
} from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';

const TAB_SPRING = { type: 'spring' as const, stiffness: 460, damping: 36, mass: 0.8 };

const LiquidTabPill: React.FC<{
  layoutId: string;
  reducedMotion: boolean;
  className: string;
}> = ({ layoutId, reducedMotion, className }) => {
  if (reducedMotion) {
    return <span aria-hidden="true" className={className} />;
  }
  return (
    <motion.span
      layoutId={layoutId}
      aria-hidden="true"
      className={className}
      transition={TAB_SPRING}
    />
  );
};

/* -------------------------------------------------------------------------- */
/* Types                                                                      */
/* -------------------------------------------------------------------------- */

type AgeBand = '3-4' | '4-5' | '5-6';
type PreschoolTab =
  | 'phonics'
  | 'tracing'
  | 'cvc_drills'
  | 'stories'
  | 'songs'
  | 'videos'
  | 'playground'
  | 'real_media';

type PhonicsSourceMode = 'theme' | 'alphabet52';
type AlphabetCaseFilter = 'all52' | 'upper' | 'lower';

interface PreschoolThemeItem {
  id: number;
  slug: string;
  theme_num: number;
  age_band: AgeBand;
  title_en: string;
  title_vi: string;
  subtitle_vi: string;
  phonics_focus: string;
  cover_svg: string;
  word_count: number;
  lesson_count: number;
  story_count: number;
}

interface PreschoolVocabItem {
  id: number;
  theme_id: number;
  theme_slug: string;
  age_band: AgeBand;
  word: string;
  ipa: string;
  pos: string;
  meaning_vi: string;
  phonics_letter: string;
  phonics_sound: string;
  example_en: string;
  example_vi: string;
  svg_asset: string;
  visual_type: string;
  inline_svg: string;
}

interface PreschoolLessonItem {
  id: number;
  slug: string;
  theme_slug: string;
  age_band: AgeBand;
  lesson_num: number;
  lesson_type: string;
  title_en: string;
  title_vi: string;
  objective_vi: string;
  target_words: string[];
  phonics_letter: string;
  activity_steps: string[];
  duration_mins: number;
}

interface PreschoolExerciseItem {
  id: number;
  lesson_id: number;
  theme_slug: string;
  age_band: AgeBand;
  exercise_type: string;
  prompt_en: string;
  prompt_vi: string;
  audio_text: string;
  target_word: string;
  svg_asset: string;
  options: string[];
  answer: string;
  explanation_vi: string;
}

interface PreschoolStoryItem {
  slug: string;
  theme_slug: string;
  age_band: AgeBand;
  title_en: string;
  title_vi: string;
  word_count: number;
  full_text_en: string;
  full_text_vi: string;
  audio_url?: string;
  lines: Array<{ en: string; vi: string }>;
  cover_svg: string;
  vocab_highlights: string[];
  comprehension_qa: Array<{ q: string; options: string[]; ans: number }>;
}

interface PreschoolSongItem extends MelodySong {
  age_band: AgeBand;
  category: 'nursery_rhyme' | 'phonics_song' | 'counting_action' | string;
  cover_svg: string;
  media_mode?: 'vocal_youtube' | 'webaudio_instrumental' | string;
  vocal_youtube_id?: string;
  vocal_channel?: string;
  vocal_title?: string;
  vocal_theme?: string;
  sync_status?: string;
  lyrics_youtube?: LyricLine[];
  instrumental_gaps?: InstrumentalGap[];
  youtube_duration_sec?: number;
  timing_status?: MediaTimingStatus;
  review_state?: string;
  timing_source?: string;
  recording_version?: string;
  coverage_ratio?: number;
}

interface VideoScene {
  title: string;
  caption_en: string;
  caption_vi: string;
  svg: string;
  speak_text: string;
  duration_sec: number;
}

interface PreschoolVideoItem {
  slug: string;
  theme_slug: string;
  age_band: AgeBand;
  video_kind: 'catalog_reference' | 'interactive_video_lesson' | string;
  youtube_id: string;
  thumbnail_url: string;
  cover_svg: string;
  title_en: string;
  title_vi: string;
  channel_name: string;
  duration_sec: number;
  cefr: string;
  scenes: VideoScene[];
}

interface PreschoolActivityItem {
  slug: string;
  age_band: AgeBand;
  activity_type: string;
  title_en: string;
  title_vi: string;
  desc_vi: string;
  cover_svg: string;
  target_tab: string;
  config: Record<string, unknown>;
}

interface PreschoolCatalog {
  counts: Record<string, number>;
  svg_count: number;
  themes: PreschoolThemeItem[];
  vocab: PreschoolVocabItem[];
  lessons: PreschoolLessonItem[];
  exercises: PreschoolExerciseItem[];
  stories: PreschoolStoryItem[];
  songs: PreschoolSongItem[];
  videos: PreschoolVideoItem[];
  activities: PreschoolActivityItem[];
}

/* -------------------------------------------------------------------------- */
/* Constants & Age Pathways                                                   */
/* -------------------------------------------------------------------------- */

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const AGE_PATHWAYS: Array<{
  id: AgeBand;
  age: string;
  title: string;
  subtitle: string;
  focusLabel: string;
  defaultTab: PreschoolTab;
}> = [
  {
    id: '3-4',
    age: '3–4 tuổi',
    title: 'Làm quen âm & hình ảnh',
    subtitle: 'Nghe chậm 0.65x, nhận diện tranh ngữ nghĩa, đếm 1–20 & bài hát thiếu nhi',
    focusLabel: 'Nghe – Chạm hình – Đếm số',
    defaultTab: 'phonics',
  },
  {
    id: '4-5',
    age: '4–5 tuổi',
    title: '52 chữ cái & Phonics',
    subtitle: 'Phân biệt Tên chữ cái ↔ Âm vị Phonics ↔ Từ minh họa A–Z / a–z & truyện tranh',
    focusLabel: '52 mặt chữ – Phonics – Truyện ngắn',
    defaultTab: 'phonics',
  },
  {
    id: '5-6',
    age: '5–6 tuổi',
    title: 'Ghép vần CVC & Viết nét',
    subtitle: 'Tập tô đủ 52 chữ theo thứ tự nét 1-2-3, ghép/tách âm CVC & luyện bài tập',
    focusLabel: 'Tô nét 52 chữ – Ghép vần CVC',
    defaultTab: 'tracing',
  },
];

/* -------------------------------------------------------------------------- */
/* 26 Letters Phonics Metadata + 52 Uppercase/Lowercase Stroke Paths          */
/* -------------------------------------------------------------------------- */

interface LetterPhonicsEntry {
  upper: string;
  lower: string;
  sound: string;
  cue: string;
  exampleWord: string;
  exampleIpa: string;
  exampleVi: string;
  svgFile: string;
}

const ALPHABET_PHONICS: LetterPhonicsEntry[] = [
  { upper: 'A', lower: 'a', sound: '/æ/', cue: 'a as in apple', exampleWord: 'Apple', exampleIpa: '/ˈæpl/', exampleVi: 'quả táo', svgFile: 'apple.svg' },
  { upper: 'B', lower: 'b', sound: '/b/', cue: 'buh as in ball', exampleWord: 'Ball', exampleIpa: '/bɔːl/', exampleVi: 'quả bóng', svgFile: 'ball.svg' },
  { upper: 'C', lower: 'c', sound: '/k/', cue: 'kuh as in cat', exampleWord: 'Cat', exampleIpa: '/kæt/', exampleVi: 'con mèo', svgFile: 'cat.svg' },
  { upper: 'D', lower: 'd', sound: '/d/', cue: 'duh as in dog', exampleWord: 'Dog', exampleIpa: '/dɒɡ/', exampleVi: 'con chó', svgFile: 'dog.svg' },
  { upper: 'E', lower: 'e', sound: '/e/', cue: 'eh as in elephant', exampleWord: 'Elephant', exampleIpa: '/ˈelɪfənt/', exampleVi: 'con voi', svgFile: 'elephant.svg' },
  { upper: 'F', lower: 'f', sound: '/f/', cue: 'fuh as in fish', exampleWord: 'Fish', exampleIpa: '/fɪʃ/', exampleVi: 'con cá', svgFile: 'fish.svg' },
  { upper: 'G', lower: 'g', sound: '/ɡ/', cue: 'guh as in goat', exampleWord: 'Goat', exampleIpa: '/ɡəʊt/', exampleVi: 'con dê', svgFile: 'goat.svg' },
  { upper: 'H', lower: 'h', sound: '/h/', cue: 'huh as in hat', exampleWord: 'Hat', exampleIpa: '/hæt/', exampleVi: 'cái mũ', svgFile: 'hat.svg' },
  { upper: 'I', lower: 'i', sound: '/ɪ/', cue: 'ih as in igloo', exampleWord: 'Igloo', exampleIpa: '/ˈɪɡluː/', exampleVi: 'lều tuyết', svgFile: 'igloo.svg' },
  { upper: 'J', lower: 'j', sound: '/dʒ/', cue: 'juh as in jam', exampleWord: 'Jam', exampleIpa: '/dʒæm/', exampleVi: 'mứt dâu', svgFile: 'jam.svg' },
  { upper: 'K', lower: 'k', sound: '/k/', cue: 'kuh as in kite', exampleWord: 'Kite', exampleIpa: '/kaɪt/', exampleVi: 'con diều', svgFile: 'kite.svg' },
  { upper: 'L', lower: 'l', sound: '/l/', cue: 'luh as in lion', exampleWord: 'Lion', exampleIpa: '/ˈlaɪən/', exampleVi: 'sư tử', svgFile: 'lion.svg' },
  { upper: 'M', lower: 'm', sound: '/m/', cue: 'muh as in moon', exampleWord: 'Moon', exampleIpa: '/muːn/', exampleVi: 'mặt trăng', svgFile: 'moon.svg' },
  { upper: 'N', lower: 'n', sound: '/n/', cue: 'nuh as in nest', exampleWord: 'Nest', exampleIpa: '/nest/', exampleVi: 'tổ chim', svgFile: 'nest.svg' },
  { upper: 'O', lower: 'o', sound: '/ɒ/', cue: 'oh as in octopus', exampleWord: 'Octopus', exampleIpa: '/ˈɒktəpəs/', exampleVi: 'bạch tuộc', svgFile: 'octopus.svg' },
  { upper: 'P', lower: 'p', sound: '/p/', cue: 'puh as in pig', exampleWord: 'Pig', exampleIpa: '/pɪɡ/', exampleVi: 'con heo', svgFile: 'pig.svg' },
  { upper: 'Q', lower: 'q', sound: '/kw/', cue: 'kwuh as in queen', exampleWord: 'Queen', exampleIpa: '/kwiːn/', exampleVi: 'nữ hoàng', svgFile: 'queen.svg' },
  { upper: 'R', lower: 'r', sound: '/r/', cue: 'ruh as in rabbit', exampleWord: 'Rabbit', exampleIpa: '/ˈræbɪt/', exampleVi: 'con thỏ', svgFile: 'rabbit.svg' },
  { upper: 'S', lower: 's', sound: '/s/', cue: 'sss as in sun', exampleWord: 'Sun', exampleIpa: '/sʌn/', exampleVi: 'mặt trời', svgFile: 'sun.svg' },
  { upper: 'T', lower: 't', sound: '/t/', cue: 'tuh as in tiger', exampleWord: 'Tiger', exampleIpa: '/ˈtaɪɡə(r)/', exampleVi: 'con hổ', svgFile: 'tiger.svg' },
  { upper: 'U', lower: 'u', sound: '/ʌ/', cue: 'uh as in umbrella', exampleWord: 'Umbrella', exampleIpa: '/ʌmˈbrelə/', exampleVi: 'cái ô / dù', svgFile: 'umbrella.svg' },
  { upper: 'V', lower: 'v', sound: '/v/', cue: 'vuh as in van', exampleWord: 'Van', exampleIpa: '/væn/', exampleVi: 'xe tải nhỏ', svgFile: 'van.svg' },
  { upper: 'W', lower: 'w', sound: '/w/', cue: 'wuh as in whale', exampleWord: 'Whale', exampleIpa: '/weɪl/', exampleVi: 'cá voi', svgFile: 'whale.svg' },
  { upper: 'X', lower: 'x', sound: '/ks/', cue: 'ks as in xylophone', exampleWord: 'Xylophone', exampleIpa: '/ˈzaɪləfəʊn/', exampleVi: 'đàn gỗ', svgFile: 'xylophone.svg' },
  { upper: 'Y', lower: 'y', sound: '/j/', cue: 'yuh as in yak', exampleWord: 'Yak', exampleIpa: '/jæk/', exampleVi: 'bò Tây Tạng', svgFile: 'yak.svg' },
  { upper: 'Z', lower: 'z', sound: '/z/', cue: 'zzz as in zebra', exampleWord: 'Zebra', exampleIpa: '/ˈzebrə/', exampleVi: 'ngựa vằn', svgFile: 'zebra.svg' },
];

const PHONICS_BY_UPPER: Record<string, LetterPhonicsEntry> = Object.fromEntries(
  ALPHABET_PHONICS.map((e) => [e.upper, e])
);

const ALL_52_FORMS: string[] = [
  ...ALPHABET_PHONICS.map((e) => e.upper),
  ...ALPHABET_PHONICS.map((e) => e.lower),
];

const LETTER_STROKES_52: Record<string, string[]> = {
  A: ['M 50 16 L 24 84', 'M 50 16 L 76 84', 'M 32 60 L 68 60'],
  B: ['M 28 16 L 28 84', 'M 28 16 L 56 16 Q 74 16 74 32 Q 74 48 54 48 L 28 48', 'M 28 48 L 58 48 Q 78 48 78 66 Q 78 84 56 84 L 28 84'],
  C: ['M 74 28 Q 54 12 34 24 Q 18 36 18 50 Q 18 68 34 78 Q 54 88 74 72'],
  D: ['M 28 16 L 28 84', 'M 28 16 L 50 16 Q 78 16 78 50 Q 78 84 50 84 L 28 84'],
  E: ['M 30 16 L 30 84', 'M 30 16 L 72 16', 'M 30 50 L 64 50', 'M 30 84 L 74 84'],
  F: ['M 30 16 L 30 84', 'M 30 16 L 74 16', 'M 30 50 L 64 50'],
  G: ['M 74 28 Q 54 12 34 24 Q 18 36 18 50 Q 18 68 34 78 Q 56 88 74 72 L 74 52 L 52 52'],
  H: ['M 26 16 L 26 84', 'M 74 16 L 74 84', 'M 26 50 L 74 50'],
  I: ['M 36 16 L 64 16', 'M 50 16 L 50 84', 'M 36 84 L 64 84'],
  J: ['M 38 16 L 68 16', 'M 62 16 L 62 66 Q 62 84 44 84 Q 28 84 26 70'],
  K: ['M 28 16 L 28 84', 'M 72 16 L 28 54', 'M 44 42 L 74 84'],
  L: ['M 30 16 L 30 84', 'M 30 84 L 74 84'],
  M: ['M 20 84 L 24 16', 'M 24 16 L 50 62', 'M 50 62 L 76 16', 'M 76 16 L 80 84'],
  N: ['M 26 84 L 26 16', 'M 26 16 L 74 84', 'M 74 84 L 74 16'],
  O: ['M 50 16 Q 22 16 22 50 Q 22 84 50 84 Q 78 84 78 50 Q 78 16 50 16'],
  P: ['M 28 16 L 28 84', 'M 28 16 L 56 16 Q 76 16 76 34 Q 76 52 56 52 L 28 52'],
  Q: ['M 50 16 Q 22 16 22 50 Q 22 84 50 84 Q 78 84 78 50 Q 78 16 50 16', 'M 56 64 L 78 86'],
  R: ['M 28 16 L 28 84', 'M 28 16 L 56 16 Q 74 16 74 34 Q 74 50 56 50 L 28 50', 'M 48 50 L 74 84'],
  S: ['M 70 26 Q 52 12 34 22 Q 22 32 34 44 Q 50 52 66 58 Q 78 68 66 78 Q 48 88 28 74'],
  T: ['M 20 16 L 80 16', 'M 50 16 L 50 84'],
  U: ['M 26 16 L 26 60 Q 26 84 50 84 Q 74 84 74 60 L 74 16'],
  V: ['M 22 16 L 50 84', 'M 78 16 L 50 84'],
  W: ['M 16 16 L 32 84', 'M 32 84 L 50 38', 'M 50 38 L 68 84', 'M 68 84 L 84 16'],
  X: ['M 24 16 L 76 84', 'M 76 16 L 24 84'],
  Y: ['M 24 16 L 50 52', 'M 76 16 L 50 52', 'M 50 52 L 50 84'],
  Z: ['M 24 16 L 76 16', 'M 76 16 L 24 84', 'M 24 84 L 76 84'],
  a: ['M 64 46 Q 48 36 34 46 Q 24 58 34 74 Q 48 84 66 72', 'M 68 40 L 68 82'],
  b: ['M 32 16 L 32 82', 'M 32 52 Q 46 38 62 44 Q 74 52 72 66 Q 68 82 50 82 Q 36 82 32 70'],
  c: ['M 68 48 Q 52 36 36 46 Q 24 58 36 74 Q 52 84 68 72'],
  d: ['M 68 48 Q 52 36 36 46 Q 24 58 36 74 Q 52 84 68 72', 'M 68 16 L 68 82'],
  e: ['M 28 60 L 72 60 Q 72 40 50 40 Q 28 40 28 62 Q 28 82 52 82 Q 66 82 72 74'],
  f: ['M 66 24 Q 54 14 44 24 L 44 82', 'M 30 44 L 62 44'],
  g: ['M 66 46 Q 50 36 34 46 Q 24 58 34 72 Q 50 80 66 70', 'M 68 40 L 68 78 Q 68 94 48 94 Q 34 94 28 86'],
  h: ['M 32 16 L 32 82', 'M 32 54 Q 44 40 58 42 Q 70 44 70 60 L 70 82'],
  i: ['M 50 40 L 50 82', 'M 50 24 L 50 28'],
  j: ['M 56 40 L 56 78 Q 56 94 40 94 Q 30 94 26 86', 'M 56 24 L 56 28'],
  k: ['M 32 16 L 32 82', 'M 68 42 L 34 62', 'M 46 54 L 70 82'],
  l: ['M 50 16 L 50 82'],
  m: ['M 20 42 L 20 82', 'M 20 52 Q 32 38 44 44 Q 50 48 50 62 L 50 82', 'M 50 52 Q 62 38 74 44 Q 80 48 80 62 L 80 82'],
  n: ['M 30 42 L 30 82', 'M 30 52 Q 44 38 60 42 Q 70 46 70 60 L 70 82'],
  o: ['M 50 40 Q 28 40 28 61 Q 28 82 50 82 Q 72 82 72 61 Q 72 40 50 40'],
  p: ['M 32 40 L 32 94', 'M 32 50 Q 46 38 62 44 Q 74 52 72 66 Q 68 80 50 80 Q 36 80 32 70'],
  q: ['M 68 48 Q 52 38 36 46 Q 26 58 36 72 Q 52 82 68 70', 'M 68 40 L 68 94'],
  r: ['M 34 40 L 34 82', 'M 34 54 Q 46 38 66 42'],
  s: ['M 66 46 Q 52 36 36 44 Q 28 52 40 58 Q 56 62 66 68 Q 70 78 54 82 Q 38 84 30 74'],
  t: ['M 48 20 L 48 74 Q 48 84 62 82', 'M 32 42 L 66 42'],
  u: ['M 30 40 L 30 66 Q 30 82 50 82 Q 68 82 68 66', 'M 68 40 L 68 82'],
  v: ['M 28 40 L 50 82', 'M 72 40 L 50 82'],
  w: ['M 20 40 L 35 82', 'M 35 82 L 50 48', 'M 50 48 L 65 82', 'M 65 82 L 80 40'],
  x: ['M 30 40 L 70 82', 'M 70 40 L 30 82'],
  y: ['M 30 40 L 50 76', 'M 70 40 L 44 94'],
  z: ['M 30 40 L 70 40', 'M 70 40 L 30 82', 'M 30 82 L 70 82'],
};

interface StrokePt {
  x: number;
  y: number;
}

function parseStrokePath(d: string, samplesPerSeg = 14) {
  const tokens = d.match(/[MLQ]|-?\d+(?:\.\d+)?/g) || [];
  const points: StrokePt[] = [];
  let cx = 50;
  let cy = 50;
  let i = 0;

  while (i < tokens.length) {
    const cmd = tokens[i];
    if (cmd === 'M') {
      cx = parseFloat(tokens[i + 1] || '50');
      cy = parseFloat(tokens[i + 2] || '50');
      points.push({ x: cx, y: cy });
      i += 3;
    } else if (cmd === 'L') {
      const nx = parseFloat(tokens[i + 1] || '50');
      const ny = parseFloat(tokens[i + 2] || '50');
      for (let s = 1; s <= samplesPerSeg; s++) {
        const t = s / samplesPerSeg;
        points.push({ x: cx + (nx - cx) * t, y: cy + (ny - cy) * t });
      }
      cx = nx;
      cy = ny;
      i += 3;
    } else if (cmd === 'Q') {
      const qx = parseFloat(tokens[i + 1] || '50');
      const qy = parseFloat(tokens[i + 2] || '50');
      const nx = parseFloat(tokens[i + 3] || '50');
      const ny = parseFloat(tokens[i + 4] || '50');
      for (let s = 1; s <= samplesPerSeg; s++) {
        const t = s / samplesPerSeg;
        const omt = 1 - t;
        points.push({
          x: omt * omt * cx + 2 * omt * t * qx + t * t * nx,
          y: omt * omt * cy + 2 * omt * t * qy + t * t * ny,
        });
      }
      cx = nx;
      cy = ny;
      i += 5;
    } else {
      i += 1;
    }
  }

  let length = 0;
  for (let k = 1; k < points.length; k++) {
    length += Math.hypot(points[k].x - points[k - 1].x, points[k].y - points[k - 1].y);
  }
  const start = points[0] || { x: 50, y: 50 };
  return { d, points, length: Math.max(10, length), start };
}

function evaluateTraceCoverage(letter: string, drawnPts: StrokePt[]) {
  if (drawnPts.length < 6) {
    return { coveragePct: 0, passed: false };
  }
  const checkpoints = (LETTER_STROKES_52[letter] || []).flatMap((d) => parseStrokePath(d, 14).points);
  if (!checkpoints.length) return { coveragePct: 0, passed: false };

  let covered = 0;
  for (const cp of checkpoints) {
    if (drawnPts.some((dp) => Math.hypot(dp.x - cp.x, dp.y - cp.y) <= 11.5)) {
      covered += 1;
    }
  }
  let onPath = 0;
  for (const dp of drawnPts) {
    if (checkpoints.some((cp) => Math.hypot(dp.x - cp.x, dp.y - cp.y) <= 16.5)) {
      onPath += 1;
    }
  }
  const coverage = covered / checkpoints.length;
  const onPathRatio = onPath / drawnPts.length;
  return {
    coveragePct: Math.round(coverage * 100),
    passed: coverage >= 0.52 && onPathRatio >= 0.42,
  };
}

/* -------------------------------------------------------------------------- */
/* CVC Words & Direct Semantic Visual Renderer (ZERO random fallback!)        */
/* -------------------------------------------------------------------------- */

interface CvcWordItem {
  word: string;
  parts: [string, string, string];
  ipaParts: [string, string, string];
  ipa: string;
  vi: string;
  svg: string;
}

const CVC_WORDS: CvcWordItem[] = [
  { word: 'cat', parts: ['c', 'a', 't'], ipaParts: ['/k/', '/æ/', '/t/'], ipa: '/kæt/', vi: 'con mèo', svg: '/assets/v5-preschool/cat.svg' },
  { word: 'hat', parts: ['h', 'a', 't'], ipaParts: ['/h/', '/æ/', '/t/'], ipa: '/hæt/', vi: 'cái mũ', svg: '/assets/v5-preschool/hat.svg' },
  { word: 'dog', parts: ['d', 'o', 'g'], ipaParts: ['/d/', '/ɒ/', '/ɡ/'], ipa: '/dɒɡ/', vi: 'con chó', svg: '/assets/v5-preschool/dog.svg' },
  { word: 'pig', parts: ['p', 'i', 'g'], ipaParts: ['/p/', '/ɪ/', '/ɡ/'], ipa: '/pɪɡ/', vi: 'con heo', svg: '/assets/v5-preschool/pig.svg' },
  { word: 'sun', parts: ['s', 'u', 'n'], ipaParts: ['/s/', '/ʌ/', '/n/'], ipa: '/sʌn/', vi: 'mặt trời', svg: '/assets/v5-preschool/sun.svg' },
  { word: 'van', parts: ['v', 'a', 'n'], ipaParts: ['/v/', '/æ/', '/n/'], ipa: '/væn/', vi: 'xe tải nhỏ', svg: '/assets/v5-preschool/van.svg' },
  { word: 'jam', parts: ['j', 'a', 'm'], ipaParts: ['/dʒ/', '/æ/', '/m/'], ipa: '/dʒæm/', vi: 'mứt ngọt', svg: '/assets/v5-preschool/jam.svg' },
  { word: 'bus', parts: ['b', 'u', 's'], ipaParts: ['/b/', '/ʌ/', '/s/'], ipa: '/bʌs/', vi: 'xe buýt', svg: '/assets/v5-preschool/bus.svg' },
  { word: 'bed', parts: ['b', 'e', 'd'], ipaParts: ['/b/', '/e/', '/d/'], ipa: '/bed/', vi: 'cái giường', svg: '/assets/v5-preschool/bed.svg' },
  { word: 'fox', parts: ['f', 'o', 'x'], ipaParts: ['/f/', '/ɒ/', '/ks/'], ipa: '/fɒks/', vi: 'con cáo', svg: '/assets/v5-preschool/fox.svg' },
];

const EXACT_SVG_FILE_BY_WORD: Record<string, string> = Object.fromEntries(
  ALPHABET_PHONICS.map((e) => [e.exampleWord.toLowerCase(), `/assets/v5-preschool/${e.svgFile}`])
);

const SemanticVocabVisual: React.FC<{
  word: string;
  svgAsset?: string;
  inlineSvg?: string;
  className?: string;
}> = ({ word, svgAsset, inlineSvg, className = 'h-40 w-40' }) => {
  const clean = word.trim().toLowerCase();
  const resolvedAsset =
    svgAsset ||
    EXACT_SVG_FILE_BY_WORD[clean] ||
    (clean === 'elephant' ? '/assets/v5-preschool/elephant.svg' : '');

  if (resolvedAsset) {
    return (
      <img
        src={resolvedAsset}
        alt={word}
        className={`${className} rounded-2xl bg-white p-2 object-contain shadow-sm`}
      />
    );
  }

  if (inlineSvg && inlineSvg.includes('<svg')) {
    return (
      <div
        className={`${className} overflow-hidden rounded-2xl border border-slate-200 bg-white p-1.5 shadow-sm`}
        aria-label={word}
        dangerouslySetInnerHTML={{ __html: inlineSvg }}
      />
    );
  }

  const firstUpper = word.trim().slice(0, 1).toUpperCase() || 'A';
  const entry = PHONICS_BY_UPPER[firstUpper];
  return (
    <div
      className={`${className} flex flex-col items-center justify-center gap-1.5 rounded-2xl border-2 border-teal-200 bg-gradient-to-br from-teal-50 to-sky-100 p-3 text-teal-900 shadow-sm`}
      aria-label={`Phonics card ${word}`}
    >
      <span className="text-4xl font-extrabold">
        {firstUpper}
        {firstUpper.toLowerCase()}
      </span>
      <span className="rounded-full bg-white/90 px-2.5 py-0.5 font-mono text-xs font-bold">
        {entry ? entry.sound : `/${firstUpper.toLowerCase()}/`}
      </span>
      <span className="text-xs font-extrabold">{word}</span>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Animated SVG Stroke-Order Demonstration                                    */
/* -------------------------------------------------------------------------- */

const StrokeOrderDemoSvg: React.FC<{
  letter: string;
  playKey: number;
  reducedMotion: boolean;
}> = ({ letter, playKey, reducedMotion }) => {
  const strokes = useMemo(
    () => (LETTER_STROKES_52[letter] || []).map((d) => parseStrokePath(d)),
    [letter]
  );

  return (
    <div className="surface-paper relative overflow-hidden rounded-3xl p-3 shadow-sm">
      <style>{`
        @keyframes zopaStrokeDraw {
          from { stroke-dashoffset: var(--stroke-len); }
          to { stroke-dashoffset: 0; }
        }
      `}</style>
      <svg
        key={`${letter}-${playKey}`}
        viewBox="0 0 100 100"
        className="mx-auto h-52 w-52 sm:h-60 sm:w-60"
        role="img"
        aria-label={`Minh họa thứ tự nét viết chữ ${letter}`}
      >
        <defs>
          <marker
            id="zopa-arrow"
            viewBox="0 0 10 10"
            refX="7"
            refY="5"
            markerWidth="4.2"
            markerHeight="4.2"
            orient="auto-start-reverse"
          >
            <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#f59e0b" />
          </marker>
        </defs>
        <line x1="6" y1="16" x2="94" y2="16" stroke="#cbd5e1" strokeWidth="0.7" />
        <line x1="6" y1="50" x2="94" y2="50" stroke="#fbbf24" strokeWidth="0.9" strokeDasharray="3 3" />
        <line x1="6" y1="82" x2="94" y2="82" stroke="#cbd5e1" strokeWidth="0.7" />
        {strokes.map((st, idx) => (
          <path
            key={`ghost-${idx}`}
            d={st.d}
            fill="none"
            stroke="#e2e8f0"
            strokeWidth="7"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        ))}
        {strokes.map((st, idx) => {
          const len = Math.ceil(st.length + 12);
          return (
            <path
              key={`anim-${idx}`}
              d={st.d}
              fill="none"
              stroke="#0d9488"
              strokeWidth="5.2"
              strokeLinecap="round"
              strokeLinejoin="round"
              markerEnd="url(#zopa-arrow)"
              style={
                reducedMotion
                  ? undefined
                  : ({
                      '--stroke-len': `${len}`,
                      strokeDasharray: `${len}`,
                      strokeDashoffset: `${len}`,
                      animation: `zopaStrokeDraw 0.65s ease-out ${idx * 0.65}s forwards`,
                    } as React.CSSProperties)
              }
            />
          );
        })}
        {strokes.map((st, idx) => (
          <g key={`dot-${idx}`}>
            <circle cx={st.start.x} cy={st.start.y} r="5.6" fill="#4f46e5" stroke="#ffffff" strokeWidth="1.2" />
            <text
              x={st.start.x}
              y={st.start.y + 0.5}
              textAnchor="middle"
              dominantBaseline="central"
              fontSize="6.4"
              fontWeight="800"
              fill="#ffffff"
            >
              {idx + 1}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Main PreschoolWorldPage                                                    */
/* -------------------------------------------------------------------------- */

const XYLOPHONE_KEYS = [
  { note: 'C4', label: 'C · Do', color: 'bg-rose-500 text-white' },
  { note: 'D4', label: 'D · Re', color: 'bg-orange-500 text-white' },
  { note: 'E4', label: 'E · Mi', color: 'bg-amber-400 text-slate-900' },
  { note: 'F4', label: 'F · Fa', color: 'bg-emerald-500 text-white' },
  { note: 'G4', label: 'G · Sol', color: 'bg-teal-500 text-white' },
  { note: 'A4', label: 'A · La', color: 'bg-sky-500 text-white' },
  { note: 'B4', label: 'B · Si', color: 'bg-indigo-500 text-white' },
  { note: 'C5', label: 'C5 · Do', color: 'bg-purple-500 text-white' },
];

function preschoolSongToTrackDetail(song: PreschoolSongItem): MusicTrackDetail {
  const bpm = Number(song.bpm) > 0 ? Number(song.bpm) : 108;
  const beatDurSec = 60 / bpm;
  const totalBeats = Number(song.total_beats) || 32;
  const hasYoutube = Boolean(String(song.vocal_youtube_id || '').trim());
  const durationSec = hasYoutube && Number(song.youtube_duration_sec) > 0
    ? Math.round(Number(song.youtube_duration_sec))
    : Math.max(20, Math.round(totalBeats * beatDurSec));

  const webaudioLyrics: LyricLine[] = (song.lyrics_timed || []).map((ln) => {
    const startMs = Math.max(0, Math.round(Number(ln.startBeat || 0) * beatDurSec * 1000));
    const endMs = Math.max(startMs + 400, Math.round(Number(ln.endBeat || 0) * beatDurSec * 1000));
    return {
      start_ms: startMs,
      end_ms: endMs,
      start: Number((startMs / 1000).toFixed(3)),
      end: Number((endMs / 1000).toFixed(3)),
      en: String(ln.text || ''),
      vi: String(ln.vi || ''),
    };
  });

  // Never mix WebAudio Brother John beat-grid lines into YouTube vocal video recordings!
  const defaultLyrics: LyricLine[] = hasYoutube
    ? Array.isArray(song.lyrics_youtube)
      ? song.lyrics_youtube
      : []
    : webaudioLyrics;

  let savedOffset = 0;
  let savedReviewState =
    song.review_state ||
    (hasYoutube
      ? defaultLyrics.length > 0
        ? 'verified_youtube_captions'
        : 'missing_youtube_captions'
      : 'verified_pd_original');
  let savedTimingSource =
    song.timing_source ||
    (hasYoutube
      ? 'youtube_captions'
      : 'beat_grid_webaudio_v16');
  let savedLyrics: MusicTrackDetail['lyrics'] = defaultLyrics;

  if (!hasYoutube) {
    try {
      const raw = localStorage.getItem(`zopa_song_calib_${song.slug}`);
      if (raw) {
        const parsed = JSON.parse(raw) as {
          global_offset_ms?: number;
          review_state?: string;
          timing_source?: string;
          lyrics?: MusicTrackDetail['lyrics'];
        };
        if (typeof parsed.global_offset_ms === 'number') savedOffset = parsed.global_offset_ms;
        if (parsed.review_state) savedReviewState = parsed.review_state;
        if (parsed.timing_source) savedTimingSource = parsed.timing_source;
        if (Array.isArray(parsed.lyrics) && parsed.lyrics.length > 0) savedLyrics = parsed.lyrics;
      }
    } catch {
      // ignore storage errors
    }
  }

  return {
    id: -Math.abs(song.slug.split('').reduce((acc, ch) => acc * 31 + ch.charCodeAt(0), 7) || 1),
    slug: song.slug,
    title: song.title_en,
    artist: song.vocal_channel || (hasYoutube ? 'Kids Vocal Video' : 'WebAudio Instrumental'),
    genre: song.category || 'Kids Song',
    cefr: 'Pre-A1',
    youtube_id: String(song.vocal_youtube_id || '').trim(),
    duration_sec: durationSec,
    lyrics: savedLyrics,
    global_offset_ms: savedOffset,
    timing_source: savedTimingSource,
    review_state: savedReviewState,
    timing_status: song.timing_status || (savedLyrics.length > 0 ? 'VERIFIED_SYNCED' : 'MISSING_TRANSCRIPT'),
    coverage_ratio: typeof song.coverage_ratio === 'number' ? song.coverage_ratio : savedLyrics.length > 0 ? 1 : 0,
    recording_identity: {
      provider: hasYoutube ? 'youtube' : 'webaudio',
      provider_id: song.vocal_youtube_id || song.slug,
      duration_sec: durationSec,
      edition: song.recording_version || (hasYoutube ? 'kids_vocal_video' : 'webaudio_accompaniment'),
    },
    instrumental_gaps: Array.isArray(song.instrumental_gaps) ? song.instrumental_gaps : [],
  };
}

export const PreschoolWorldPage: React.FC = () => {
  const { accent } = useLearnerPreferences();
  const reducedMotion = usePrefersReducedMotion();

  const [catalog, setCatalog] = useState<PreschoolCatalog | null>(null);
  const [loading, setLoading] = useState(true);

  const [ageBand, setAgeBand] = useState<AgeBand>('4-5');
  const [showAllThemes, setShowAllThemes] = useState(false);
  const [activeTab, setActiveTab] = useState<PreschoolTab>('phonics');
  const [selectedThemeSlug, setSelectedThemeSlug] = useState<string>('theme-13-wild-animals');

  // Phonics & 52-letter explorer
  const [phonicsSource, setPhonicsSource] = useState<PhonicsSourceMode>('alphabet52');
  const [alphaCase, setAlphaCase] = useState<AlphabetCaseFilter>('all52');
  const [activeLetterIdx, setActiveLetterIdx] = useState(4); // E -> Elephant (/assets/v5-preschool/elephant.svg)
  const [cardIdx, setCardIdx] = useState(0);
  const [heardWords, setHeardWords] = useState<Record<string, boolean>>({});

  // Tracing (52 letters)
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const inkRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);
  const lastPtRef = useRef<StrokePt | null>(null);
  const drawnNormPtsRef = useRef<StrokePt[]>([]);

  const [traceCaseFilter, setTraceCaseFilter] = useState<AlphabetCaseFilter>('all52');
  const [traceForm, setTraceForm] = useState<string>('A');
  const [demoPlayKey, setDemoPlayKey] = useState(0);
  const [hasDrawn, setHasDrawn] = useState(false);
  const [tracedDone, setTracedDone] = useState<Record<string, boolean>>({});
  const [traceFeedback, setTraceFeedback] = useState<{
    kind: 'idle' | 'empty' | 'encourage' | 'success';
    message: string;
  }>({ kind: 'idle', message: '' });
  const [confettiActive, setConfettiActive] = useState(false);

  // CVC + Counting + Lesson/Exercise Drills
  const [drillSubTab, setDrillSubTab] = useState<'lessons_drills' | 'cvc' | 'counting'>('lessons_drills');
  const [selectedLessonId, setSelectedLessonId] = useState<number>(1);
  const [exerciseIdx, setExerciseIdx] = useState(0);
  const [exerciseChoice, setExerciseChoice] = useState<string>('');
  const [exerciseChecked, setExerciseChecked] = useState<boolean | null>(null);
  const [completedLessons, setCompletedLessons] = useState<Record<number, boolean>>({});

  const [cvcIdx, setCvcIdx] = useState(0);
  const [cvcMode, setCvcMode] = useState<'blend' | 'segment'>('blend');
  const [blendStep, setBlendStep] = useState(0);
  const [segmentPicked, setSegmentPicked] = useState<string[]>([]);
  const [countNum, setCountNum] = useState(5);

  // Stories (105)
  const [storyIdx, setStoryIdx] = useState(0);
  const [storyLineIdx, setStoryLineIdx] = useState(-1);
  const storyAudioRef = useRef<HTMLAudioElement | null>(null);
  const [qaPicked, setQaPicked] = useState<Record<number, number>>({});
  const [storiesRead, setStoriesRead] = useState<Record<string, boolean>>({});

  // Songs (52 WebAudio + verified vocal children's music videos)
  const [songCategoryFilter, setSongCategoryFilter] = useState<'all' | 'vocal' | 'instrumental' | 'nursery_rhyme' | 'phonics_song' | 'counting_action'>('all');
  const [selectedSongSlug, setSelectedSongSlug] = useState<string>('song-01-twinkle');
  const [calibratedSongs, setCalibratedSongs] = useState<Record<string, MusicTrackDetail>>({});
  const [melodyState, setMelodyState] = useState<MelodyPlaybackState>(() => melodyPlayer.getState());

  // Videos (104 curated child-safe interactive lessons & verified YouTube references)
  const [selectedVideoSlug, setSelectedVideoSlug] = useState<string>('video-phonics-e');
  const [videoSceneIdx, setVideoSceneIdx] = useState(0);
  const [videoAutoPlay, setVideoAutoPlay] = useState(false);
  const [videoKindFilter, setVideoKindFilter] = useState<'all' | 'youtube' | 'interactive'>('all');
  const [videoStageView, setVideoStageView] = useState<'youtube' | 'slides'>('youtube');

  // Playground (22 activities + Phonics Cards + Sound Hunt + Xylophone)
  const [activePlaygroundMode, setActivePlaygroundMode] = useState<'phonics_cards' | 'sound_hunt' | 'xylophone' | 'catalog'>('phonics_cards');
  const [memoryCards, setMemoryCards] = useState<Array<{ uid: string; word: string; svg: string; matched: boolean }>>([]);
  const [flippedIndices, setFlippedIndices] = useState<number[]>([]);
  const [memoryMoves, setMemoryMoves] = useState(0);
  const [huntIdx, setHuntIdx] = useState(0);
  const [huntFeedback, setHuntFeedback] = useState<'idle' | 'correct' | 'retry'>('idle');

  // Set Zopa context & load full catalog
  useEffect(() => {
    zopaBus.setModuleContext('preschool');
    zopaBus.emitEvent('discovering', { module: 'preschool' });

    const unsubMelody = melodyPlayer.subscribe(setMelodyState);

    let alive = true;
    (async () => {
      setLoading(true);
      try {
        const res = await fetch('/assets/v5-preschool/preschool_catalog.json', { cache: 'no-cache' });
        if (res.ok) {
          const data = (await res.json()) as PreschoolCatalog;
          if (alive && data?.themes?.length) {
            setCatalog(data);
            setSelectedThemeSlug(data.themes.find((t) => t.age_band === '4-5')?.slug || data.themes[0].slug);
            setLoading(false);
            return;
          }
        }
      } catch {
        // Fallback below
      }
      try {
        await apiGet<{ lessons?: unknown[] }>('/api/k12/curriculum?stage=preschool&grade=0');
      } catch {
        // Offline safe
      } finally {
        if (alive) setLoading(false);
      }
    })();

    return () => {
      alive = false;
      unsubMelody();
      melodyPlayer.stop();
      zopaAudio.stopAll();
    };
  }, []);

  // Build Memory Safari deck from verified semantic SVGs
  const resetMemoryDeck = useCallback(() => {
    const pool = [
      { word: 'Apple', svg: '/assets/v5-preschool/apple.svg' },
      { word: 'Elephant', svg: '/assets/v5-preschool/elephant.svg' },
      { word: 'Dolphin', svg: '/assets/v5-preschool/dolphin.svg' },
      { word: 'Lion', svg: '/assets/v5-preschool/lion.svg' },
      { word: 'Butterfly', svg: '/assets/v5-preschool/butterfly.svg' },
      { word: 'Rocket', svg: '/assets/v5-preschool/rocket.svg' },
    ];
    const deck = [...pool, ...pool]
      .map((item, idx) => ({ ...item, uid: `${item.word}-${idx}`, matched: false }))
      .sort(() => Math.random() - 0.5);
    setMemoryCards(deck);
    setFlippedIndices([]);
    setMemoryMoves(0);
  }, []);

  useEffect(() => {
    resetMemoryDeck();
  }, [resetMemoryDeck]);

  // Derived filtered collections
  const themes = useMemo(() => catalog?.themes || [], [catalog]);
  const visibleThemes = useMemo(
    () => (showAllThemes ? themes : themes.filter((t) => t.age_band === ageBand)),
    [themes, showAllThemes, ageBand]
  );

  const activeTheme = useMemo(
    () => themes.find((t) => t.slug === selectedThemeSlug) || visibleThemes[0] || themes[0],
    [themes, selectedThemeSlug, visibleThemes]
  );

  const themeVocab = useMemo(() => {
    if (!catalog || !activeTheme) return [];
    return catalog.vocab.filter((v) => v.theme_slug === activeTheme.slug);
  }, [catalog, activeTheme]);

  const activeVocabCard = themeVocab[cardIdx] || themeVocab[0];
  const activeAlphaEntry = ALPHABET_PHONICS[activeLetterIdx] || ALPHABET_PHONICS[4];

  const ageLessons = useMemo(
    () => (catalog?.lessons || []).filter((l) => l.age_band === ageBand),
    [catalog, ageBand]
  );
  const activeLesson = useMemo(
    () => ageLessons.find((l) => l.id === selectedLessonId) || ageLessons[0],
    [ageLessons, selectedLessonId]
  );
  const lessonExercises = useMemo(() => {
    if (!catalog || !activeLesson) return [];
    return catalog.exercises.filter((e) => e.lesson_id === activeLesson.id);
  }, [catalog, activeLesson]);
  const activeExercise = lessonExercises[exerciseIdx] || lessonExercises[0];

  const vocabByWord = useMemo(() => {
    const map = new Map<string, PreschoolVocabItem>();
    for (const v of catalog?.vocab || []) {
      map.set(v.word.toLowerCase(), v);
    }
    return map;
  }, [catalog]);

  const ageStories = useMemo(
    () => (catalog?.stories || []).filter((s) => showAllThemes || s.age_band === ageBand),
    [catalog, showAllThemes, ageBand]
  );
  const activeStory = ageStories[storyIdx % Math.max(1, ageStories.length)];

  const visibleSongs = useMemo(() => {
    const all = catalog?.songs || [];
    if (songCategoryFilter === 'all') return all;
    if (songCategoryFilter === 'vocal') return all.filter((s) => Boolean(s.vocal_youtube_id?.trim()));
    if (songCategoryFilter === 'instrumental') return all.filter((s) => !s.vocal_youtube_id?.trim());
    return all.filter((s) => s.category === songCategoryFilter);
  }, [catalog, songCategoryFilter]);
  const activeSong = useMemo(
    () => (catalog?.songs || []).find((s) => s.slug === selectedSongSlug) || visibleSongs[0],
    [catalog, selectedSongSlug, visibleSongs]
  );

  const activeSongTrack = useMemo(() => {
    if (!activeSong) return null;
    return calibratedSongs[activeSong.slug] || preschoolSongToTrackDetail(activeSong);
  }, [activeSong, calibratedSongs]);

  const [songRepeatMode, setSongRepeatMode] = useState<'off' | 'one' | 'all'>('off');

  const handleCycleSongRepeat = useCallback(() => {
    setSongRepeatMode((m) => (m === 'off' ? 'all' : m === 'all' ? 'one' : 'off'));
  }, []);

  const handleStepSong = useCallback(
    (delta: number) => {
      if (!visibleSongs.length) return;
      const idx = visibleSongs.findIndex((s) => s.slug === (activeSong?.slug || selectedSongSlug));
      const nextIdx = idx < 0 ? 0 : (idx + delta + visibleSongs.length) % visibleSongs.length;
      melodyPlayer.stop();
      zopaAudio.stopAll();
      setSelectedSongSlug(visibleSongs[nextIdx].slug);
    },
    [visibleSongs, activeSong, selectedSongSlug]
  );

  const baseAgeVideos = useMemo(
    () => (catalog?.videos || []).filter((v) => showAllThemes || v.age_band === ageBand),
    [catalog, showAllThemes, ageBand]
  );
  const visibleVideos = useMemo(() => {
    if (videoKindFilter === 'youtube') {
      return baseAgeVideos.filter((v) => Boolean(v.youtube_id?.trim()));
    }
    if (videoKindFilter === 'interactive') {
      return baseAgeVideos.filter((v) => !v.youtube_id?.trim());
    }
    return baseAgeVideos;
  }, [baseAgeVideos, videoKindFilter]);
  const activeVideo = useMemo(
    () =>
      visibleVideos.find((v) => v.slug === selectedVideoSlug) ||
      visibleVideos[0] ||
      baseAgeVideos[0] ||
      catalog?.videos?.[0],
    [visibleVideos, selectedVideoSlug, baseAgeVideos, catalog]
  );

  useEffect(() => {
    setVideoStageView(activeVideo?.youtube_id?.trim() ? 'youtube' : 'slides');
  }, [activeVideo?.slug, activeVideo?.youtube_id]);

  const activitiesList = useMemo(() => catalog?.activities || [], [catalog]);

  // Video storyboard auto-advance driven strictly by TTS completion (never cuts sentences prematurely)
  useEffect(() => {
    if (activeTab !== 'videos' || !videoAutoPlay || !activeVideo?.scenes?.length) return;
    let cancelled = false;
    let fallbackTimer: number | null = null;
    const scene = activeVideo.scenes[videoSceneIdx % activeVideo.scenes.length];
    const totalScenes = activeVideo.scenes.length;

    const advanceSlide = () => {
      if (cancelled) return;
      setVideoSceneIdx((prev) => {
        const next = prev + 1;
        if (next >= totalScenes) {
          setVideoAutoPlay(false);
          zopaBus.emitEvent('lesson_complete', { video: activeVideo.slug });
          return 0;
        }
        return next;
      });
    };

    const cleanSpeak = String(scene?.speak_text || '').trim().slice(0, 780);
    if (cleanSpeak) {
      const rateParam = '-22%';
      const ttsUrl = `/api/audio/tts?text=${encodeURIComponent(cleanSpeak)}&accent=${encodeURIComponent(accent)}&rate=${encodeURIComponent(rateParam)}`;
      void zopaAudio.playUrl(ttsUrl, {
        rate: 1.0,
        mediaTitle: scene?.title || activeVideo.title_en,
        mediaKind: 'video',
        onEnd: () => {
          if (!cancelled) {
            fallbackTimer = window.setTimeout(advanceSlide, 350);
          }
        },
        onError: () => {
          if (!cancelled) {
            fallbackTimer = window.setTimeout(advanceSlide, Math.max(3500, (scene?.duration_sec || 4) * 1000));
          }
        },
      });
    } else {
      fallbackTimer = window.setTimeout(advanceSlide, Math.max(3500, (scene?.duration_sec || 4) * 1000));
    }

    return () => {
      cancelled = true;
      if (fallbackTimer !== null) window.clearTimeout(fallbackTimer);
      zopaAudio.stopAll();
    };
  }, [activeTab, videoAutoPlay, videoSceneIdx, activeVideo, accent]);

  // Tracing canvas setup
  const clearTrace = useCallback(() => {
    const ink = inkRef.current;
    if (ink) ink.getContext('2d')?.clearRect(0, 0, ink.width, ink.height);
    drawnNormPtsRef.current = [];
    setHasDrawn(false);
    setTraceFeedback({ kind: 'idle', message: '' });
  }, []);

  useEffect(() => {
    if (activeTab !== 'tracing') return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    if (!inkRef.current) {
      inkRef.current = document.createElement('canvas');
      inkRef.current.width = canvas.width;
      inkRef.current.height = canvas.height;
    }
    clearTrace();
  }, [activeTab, traceForm, clearTrace]);

  useEffect(() => {
    if (activeTab !== 'tracing') return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const strokes = (LETTER_STROKES_52[traceForm] || []).map((d) => parseStrokePath(d, 14));
    let rafId = 0;

    const render = () => {
      const w = canvas.width;
      const h = canvas.height;
      const scale = Math.min(w, h) / 100;
      const ox = (w - 100 * scale) / 2;
      const oy = (h - 100 * scale) / 2;

      ctx.fillStyle = '#fffbeb';
      ctx.fillRect(0, 0, w, h);

      ctx.strokeStyle = '#fde68a';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(0, oy + 16 * scale);
      ctx.lineTo(w, oy + 16 * scale);
      ctx.moveTo(0, oy + 82 * scale);
      ctx.lineTo(w, oy + 82 * scale);
      ctx.stroke();

      ctx.strokeStyle = '#fcd34d';
      ctx.lineWidth = 2;
      ctx.setLineDash([8, 8]);
      ctx.beginPath();
      ctx.moveTo(0, oy + 50 * scale);
      ctx.lineTo(w, oy + 50 * scale);
      ctx.stroke();
      ctx.setLineDash([]);

      for (const st of strokes) {
        if (!st.points.length) continue;
        ctx.strokeStyle = 'rgba(20, 184, 166, 0.22)';
        ctx.lineWidth = 22;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.beginPath();
        ctx.moveTo(ox + st.points[0].x * scale, oy + st.points[0].y * scale);
        for (let i = 1; i < st.points.length; i++) {
          ctx.lineTo(ox + st.points[i].x * scale, oy + st.points[i].y * scale);
        }
        ctx.stroke();

        ctx.strokeStyle = 'rgba(13, 148, 136, 0.55)';
        ctx.lineWidth = 2.5;
        ctx.setLineDash([6, 6]);
        ctx.beginPath();
        ctx.moveTo(ox + st.points[0].x * scale, oy + st.points[0].y * scale);
        for (let i = 1; i < st.points.length; i++) {
          ctx.lineTo(ox + st.points[i].x * scale, oy + st.points[i].y * scale);
        }
        ctx.stroke();
        ctx.setLineDash([]);
      }

      if (inkRef.current) ctx.drawImage(inkRef.current, 0, 0);

      strokes.forEach((st, idx) => {
        const sx = ox + st.start.x * scale;
        const sy = oy + st.start.y * scale;
        ctx.fillStyle = '#4f46e5';
        ctx.beginPath();
        ctx.arc(sx, sy, 12, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 12px system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(idx + 1), sx, sy + 0.5);
      });

      rafId = window.requestAnimationFrame(render);
    };

    rafId = window.requestAnimationFrame(render);
    return () => window.cancelAnimationFrame(rafId);
  }, [activeTab, traceForm]);

  const getCanvasPt = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = canvasRef.current!;
    const r = c.getBoundingClientRect();
    const px = {
      x: (e.clientX - r.left) * (c.width / r.width),
      y: (e.clientY - r.top) * (c.height / r.height),
    };
    const scale = Math.min(c.width, c.height) / 100;
    const ox = (c.width - 100 * scale) / 2;
    const oy = (c.height - 100 * scale) / 2;
    return {
      px,
      norm: { x: (px.x - ox) / scale, y: (px.y - oy) / scale },
    };
  };

  const speakLetterName = (ch: string) => {
    void zopaAudio.playTts(`The letter ${ch.toUpperCase()}`, accent, 0.65);
  };

  const speakPhonicsSound = (ch: string, word: string) => {
    const mapped = PHONICS_BY_UPPER[ch.toUpperCase()];
    const phrase = mapped ? `${mapped.cue}, ${word}` : word;
    void zopaAudio.playTts(phrase, accent, 0.65);
  };

  const handleCheckTrace = () => {
    if (!hasDrawn || drawnNormPtsRef.current.length < 6) {
      setTraceFeedback({
        kind: 'empty',
        message: 'Bé hãy dùng ngón tay hoặc chuột tô theo các nét 1, 2, 3 trước nhé!',
      });
      return;
    }
    const res = evaluateTraceCoverage(traceForm, drawnNormPtsRef.current);
    if (res.passed) {
      setTracedDone((prev) => ({ ...prev, [traceForm]: true }));
      setTraceFeedback({
        kind: 'success',
        message: `Tuyệt vời! Bé đã tô chuẩn ${res.coveragePct}% nét chữ "${traceForm}"!`,
      });
      setConfettiActive(true);
      speakLetterName(traceForm);
      zopaBus.emitEvent('answer_correct', { activity: 'letter_trace', letter: traceForm });
    } else {
      setTraceFeedback({
        kind: 'encourage',
        message: `Bé đã tô được ${res.coveragePct}% nét chữ — thử tô kín hết đường nét đứt từ chấm số 1 nhé!`,
      });
      zopaBus.emitEvent('answer_incorrect', { activity: 'letter_trace', letter: traceForm });
    }
  };

  const visibleTraceForms = useMemo(() => {
    if (traceCaseFilter === 'upper') return ALPHABET_PHONICS.map((e) => e.upper);
    if (traceCaseFilter === 'lower') return ALPHABET_PHONICS.map((e) => e.lower);
    return ALL_52_FORMS;
  }, [traceCaseFilter]);

  // Memory Safari flip handler
  const handleMemoryFlip = (idx: number) => {
    if (flippedIndices.length >= 2) return;
    if (flippedIndices.includes(idx) || memoryCards[idx]?.matched) return;

    const card = memoryCards[idx];
    void zopaAudio.playWord(card.word, accent, 0.75);
    const nextFlipped = [...flippedIndices, idx];
    setFlippedIndices(nextFlipped);

    if (nextFlipped.length === 2) {
      setMemoryMoves((m) => m + 1);
      const [a, b] = nextFlipped;
      if (memoryCards[a].word === memoryCards[b].word) {
        const updated = memoryCards.map((c, i) =>
          i === a || i === b ? { ...c, matched: true } : c
        );
        setMemoryCards(updated);
        setFlippedIndices([]);
        zopaBus.emitEvent('answer_correct', { game: 'preschool_phonics_cards', word: card.word });
        if (updated.every((c) => c.matched)) {
          zopaBus.emitEvent('lesson_complete', { game: 'preschool_phonics_cards' });
        }
      } else {
        zopaBus.emitEvent('answer_incorrect', { game: 'preschool_phonics_cards' });
        window.setTimeout(() => setFlippedIndices([]), 780);
      }
    }
  };

  const activeCvc = CVC_WORDS[cvcIdx] || CVC_WORDS[0];
  const scrambledCvcParts = useMemo(() => {
    const [a, b, c] = activeCvc.parts;
    return cvcIdx % 2 === 0 ? [b, c, a] : [c, a, b];
  }, [activeCvc, cvcIdx]);

  // Sound Hunt pool from current theme vocab
  const huntPool = themeVocab.length >= 3 ? themeVocab : catalog?.vocab.slice(0, 12) || [];
  const huntTarget = huntPool[huntIdx % Math.max(1, huntPool.length)];
  const huntChoices = useMemo(() => {
    if (!huntPool.length) return [];
    const base = huntIdx % huntPool.length;
    const picks: PreschoolVocabItem[] = [huntPool[base]];
    for (let off = 1; off < huntPool.length && picks.length < 3; off++) {
      picks.push(huntPool[(base + off) % huntPool.length]);
    }
    const shift = huntIdx % picks.length;
    return [...picks.slice(shift), ...picks.slice(0, shift)];
  }, [huntPool, huntIdx]);

  const activeTrackMeta = AGE_PATHWAYS.find((t) => t.id === ageBand) || AGE_PATHWAYS[1];
  const tracedCount = Object.values(tracedDone).filter(Boolean).length;
  const heardCount = Object.values(heardWords).filter(Boolean).length;

  const NAV_TABS: Array<{
    id: PreschoolTab;
    label: string;
    sub: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    { id: 'phonics', label: '52 Chữ & Từ vựng', sub: `${themes.length || 32} chủ đề`, icon: Headphones },
    { id: 'tracing', label: 'Tập viết 52 nét', sub: 'A–Z & a–z', icon: Pencil },
    { id: 'cvc_drills', label: 'Bài học & CVC', sub: `${catalog?.exercises.length || 1122} bài tập`, icon: Puzzle },
    { id: 'stories', label: 'Truyện tranh', sub: `${catalog?.stories.length || 105} truyện`, icon: BookOpen },
    { id: 'songs', label: 'Hộp nhạc', sub: `${catalog?.songs.length || 52} bài hát`, icon: Music },
    { id: 'videos', label: 'Góc Video', sub: `${catalog?.videos.length || 104} bài`, icon: Film },
    { id: 'playground', label: 'Sân chơi', sub: `${catalog?.activities.length || 22} trò chơi`, icon: Gamepad2 },
    { id: 'real_media', label: 'Động vật & Âm thanh thật', sub: 'Ảnh + tiếng thật', icon: Camera },
  ];

  return (
    <div className="w-full max-w-full space-y-6 overflow-x-hidden">
      {/* Soft Aurora + Khan Academy Kids Welcome Hero */}
      <section className="aurora-glass overflow-hidden rounded-3xl p-6 sm:p-8">
        <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            <div className="inline-flex flex-wrap items-center gap-2 rounded-full bg-teal-600/12 px-3.5 py-1.5 text-xs font-extrabold text-teal-800 dark:bg-teal-400/15 dark:text-teal-200">
              <Baby className="h-4 w-4 text-teal-600 dark:text-teal-300" />
              <span>
                Little Explorers (3–6 tuổi) · {themes.length || 32} Chủ đề · {catalog?.vocab.length || 564} Từ minh họa · Không tính giờ
              </span>
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
              Thế Giới Mầm Non Little Explorers
            </h1>
            <div className="inline-flex items-center gap-2 rounded-xl border border-emerald-200/80 bg-emerald-50/75 px-3 py-1.5 text-[11px] font-bold text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
              <span>Khu vực Mầm non · Học cùng phụ huynh/người giám hộ · Không thu thập thông tin cá nhân của trẻ em.</span>
            </div>
            <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              Học cùng Sao La <strong>ZOLA</strong> với tranh minh họa chuẩn ngữ nghĩa, giọng đọc chậm{' '}
              <strong>0.65x</strong> phân biệt <strong>Tên chữ cái</strong> và <strong>Âm vị Phonics</strong>, tập tô đủ{' '}
              <strong>52 mặt chữ A–Z / a–z</strong>, <strong>105 truyện kể minh họa (TTS chậm)</strong>,{' '}
              <strong>bài hát thiếu nhi có giọng hát thật</strong> và <strong>giai điệu Karaoke WebAudio</strong>.
            </p>
            <div className="flex flex-wrap gap-2 pt-1 text-xs font-extrabold">
              <span className="aurora-glass-pill px-3.5 py-1.5 text-teal-800 dark:text-teal-200">
                Đã nghe: {heardCount} từ
              </span>
              <span className="aurora-glass-pill px-3.5 py-1.5 text-indigo-800 dark:text-indigo-200">
                Đã tập tô: {tracedCount}/52 nét chữ
              </span>
              <span className="aurora-glass-pill px-3.5 py-1.5 text-amber-800 dark:text-amber-200">
                Truyện đã đọc: {Object.keys(storiesRead).length}/{catalog?.stories.length || 105}
              </span>
              <span className="aurora-glass-pill px-3.5 py-1.5 text-emerald-800 dark:text-emerald-200">
                Bài hoàn thành: {Object.keys(completedLessons).length}/{catalog?.lessons.length || 156}
              </span>
            </div>
          </div>

          <div className="surface-paper overflow-hidden rounded-3xl p-2 lg:col-span-5">
            <img
              src="/assets/v53-art/game_little_explorers.jpg"
              alt="Little Explorers Preschool"
              className="h-44 w-full rounded-2xl object-cover lg:h-52"
            />
          </div>
        </div>
      </section>

      {/* 3 Age Pathways (3–4, 4–5, 5–6 tuổi) */}
      <section className="aurora-glass space-y-3 rounded-3xl p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Chọn lộ trình theo độ tuổi (3 Age Pathways)
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-teal-600/12 px-3 py-1 text-xs font-bold text-teal-800 dark:text-teal-200">
              Trọng tâm: {activeTrackMeta.focusLabel}
            </span>
            <button
              type="button"
              onClick={() => setShowAllThemes((v) => !v)}
              className={`aurora-glass-pill px-3 py-1 text-xs font-extrabold ${FOCUS_RING} ${
                showAllThemes ? 'text-indigo-700 dark:text-indigo-300' : 'text-slate-700 dark:text-slate-200'
              }`}
            >
              {showAllThemes ? 'Đang hiện tất cả 32 chủ đề' : 'Lọc theo độ tuổi'}
            </button>
          </div>
        </div>

        <div role="tablist" aria-label="Lộ trình độ tuổi Mầm non" className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {AGE_PATHWAYS.map((item) => {
            const active = ageBand === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  zopaAudio.stopAll();
                  setAgeBand(item.id);
                  setActiveTab(item.defaultTab);
                  const firstTheme = themes.find((t) => t.age_band === item.id);
                  if (firstTheme) {
                    setSelectedThemeSlug(firstTheme.slug);
                    setCardIdx(0);
                  }
                  setStoryIdx(0);
                  zopaBus.emitEvent('discovering', { ageBand: item.id });
                }}
                className={`relative flex min-h-[76px] flex-col justify-between rounded-2xl border p-4 text-left transition-colors ${FOCUS_RING} ${
                  active
                    ? 'border-teal-500/60 text-teal-950 dark:border-teal-400/60 dark:text-teal-50'
                    : 'border-white/50 bg-white/55 text-slate-700 hover:border-teal-300 dark:border-slate-700/60 dark:bg-slate-900/50 dark:text-slate-200'
                }`}
              >
                {active && (
                  <LiquidTabPill
                    layoutId="preschool-age-liquid-pill"
                    reducedMotion={reducedMotion}
                    className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-teal-500/70 bg-white/90 shadow-[inset_0_1px_0_rgba(255,255,255,0.95),0_8px_20px_rgba(13,148,136,0.14)] backdrop-blur-md dark:border-teal-400/70 dark:bg-slate-900/90"
                  />
                )}
                <div className="relative z-10 flex items-center justify-between gap-2">
                  <span className="rounded-full bg-teal-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                    {item.age}
                  </span>
                  <span className="text-xs font-extrabold">{item.title}</span>
                </div>
                <p className="relative z-10 mt-1.5 text-xs text-slate-600 dark:text-slate-300">{item.subtitle}</p>
              </button>
            );
          })}
        </div>
      </section>

      {/* Soft Aurora Glass Navigation Tabs */}
      <nav aria-label="Các khu vực học Mầm non" className="aurora-glass sticky top-[72px] z-20 rounded-3xl p-2.5">
        <div role="tablist" className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-8">
          {NAV_TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  if (tab.id !== 'songs') melodyPlayer.stop();
                  zopaAudio.stopAll();
                  setActiveTab(tab.id);
                  zopaBus.emitEvent('discovering', { tab: tab.id });
                }}
                className={`relative flex min-h-[60px] items-center gap-2.5 rounded-2xl px-3 py-2 text-left transition-colors ${FOCUS_RING} ${
                  active
                    ? 'text-white'
                    : 'bg-white/65 text-slate-700 hover:bg-white dark:bg-slate-900/55 dark:text-slate-200 dark:hover:bg-slate-800'
                }`}
              >
                {active && (
                  <LiquidTabPill
                    layoutId="preschool-tab-liquid-pill"
                    reducedMotion={reducedMotion}
                    className="pointer-events-none absolute inset-0 rounded-2xl border border-white/40 bg-gradient-to-r from-teal-600 to-indigo-600 shadow-[inset_0_1px_0_rgba(255,255,255,0.45),0_6px_18px_rgba(13,148,136,0.28)]"
                  />
                )}
                <Icon className="relative z-10 h-5 w-5 shrink-0" />
                <div className="relative z-10 min-w-0">
                  <div className="truncate text-xs font-extrabold">{tab.label}</div>
                  <div className={`truncate text-[10px] ${active ? 'text-teal-50' : 'text-slate-500 dark:text-slate-400'}`}>
                    {tab.sub}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </nav>

      {loading && (
        <div className="surface-paper rounded-3xl p-8 text-center text-sm font-bold text-slate-500">
          Đang mở kho học liệu Mầm non (32 chủ đề · 564 từ · 105 truyện · 52 bài hát)...
        </div>
      )}

      {/* ================================================================== */}
      {/* TAB 1: 52 LETTERS + 32 THEMES VOCABULARY EXPLORER                  */}
      {/* ================================================================== */}
      {!loading && activeTab === 'phonics' && (
        <div className="space-y-5">
          {/* Theme selector chips */}
          <section className="aurora-glass space-y-3 rounded-3xl p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Chủ đề khám phá ({visibleThemes.length}/{themes.length} chủ đề)
              </span>
              <span className="text-xs font-bold text-teal-700 dark:text-teal-300">
                {activeTheme?.title_vi} · {activeTheme?.phonics_focus}
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {visibleThemes.map((t) => {
                const isSelected = activeTheme?.slug === t.slug && phonicsSource === 'theme';
                return (
                  <button
                    key={t.slug}
                    type="button"
                    onClick={() => {
                      setPhonicsSource('theme');
                      setSelectedThemeSlug(t.slug);
                      setCardIdx(0);
                      zopaBus.emitEvent('discovering', { theme: t.slug });
                    }}
                    className={`min-h-[42px] rounded-2xl px-3.5 py-1.5 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      isSelected
                        ? 'bg-teal-600 text-white shadow-sm'
                        : 'bg-white/80 text-slate-700 hover:bg-teal-50 dark:bg-slate-800/80 dark:text-slate-200'
                    }`}
                  >
                    {t.theme_num}. {t.title_vi} ({t.word_count})
                  </button>
                );
              })}
            </div>
          </section>

          {/* Main Phonics & Illustrated Word Stage */}
          <section className="surface-paper mx-auto max-w-5xl space-y-6 rounded-3xl p-6 sm:p-8 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="text-xs font-extrabold uppercase tracking-wider text-teal-600 dark:text-teal-400">
                  {phonicsSource === 'theme'
                    ? `${activeTheme?.title_vi || 'Chủ đề'} · Từ ${cardIdx + 1}/${Math.max(1, themeVocab.length)}`
                    : `Bảng chữ cái 52 mặt (26 Hoa + 26 Thường) · Chữ ${activeAlphaEntry.upper} / ${activeAlphaEntry.lower}`}
                </span>
                <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                  Phân biệt Tên chữ cái ↔ Âm vị Phonics ↔ Từ minh họa
                </h2>
              </div>
              <div className="inline-flex flex-wrap gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/80 dark:bg-slate-800/70">
                <button
                  type="button"
                  onClick={() => setPhonicsSource('alphabet52')}
                  className={`relative min-h-[40px] rounded-xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                    phonicsSource === 'alphabet52'
                      ? 'text-white'
                      : 'text-slate-700 hover:text-indigo-700 dark:text-slate-200'
                  }`}
                >
                  {phonicsSource === 'alphabet52' && (
                    <LiquidTabPill
                      layoutId="preschool-phonics-source-pill"
                      reducedMotion={reducedMotion}
                      className="pointer-events-none absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-600 to-sky-600 shadow-sm"
                    />
                  )}
                  <span className="relative z-10">Full 52 chữ A–Z / a–z</span>
                </button>
                <button
                  type="button"
                  onClick={() => setPhonicsSource('theme')}
                  className={`relative min-h-[40px] rounded-xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                    phonicsSource === 'theme'
                      ? 'text-white'
                      : 'text-slate-700 hover:text-teal-700 dark:text-slate-200'
                  }`}
                >
                  {phonicsSource === 'theme' && (
                    <LiquidTabPill
                      layoutId="preschool-phonics-source-pill"
                      reducedMotion={reducedMotion}
                      className="pointer-events-none absolute inset-0 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 shadow-sm"
                    />
                  )}
                  <span className="relative z-10">Từ theo chủ đề ({themeVocab.length})</span>
                </button>
              </div>
            </div>

            {phonicsSource === 'alphabet52' && (
              <div className="space-y-3 rounded-2xl border border-indigo-100 bg-indigo-50/50 p-4 dark:border-indigo-900/50 dark:bg-indigo-950/20">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-extrabold text-indigo-800 dark:text-indigo-200">
                    Chọn bất kỳ trong 26 cặp chữ cái (52 mặt chữ Hoa &amp; Thường):
                  </span>
                  <div className="flex gap-1.5">
                    {(
                      [
                        { id: 'all52', label: '52 mặt (Aa–Zz)' },
                        { id: 'upper', label: '26 Hoa (A–Z)' },
                        { id: 'lower', label: '26 Thường (a–z)' },
                      ] as const
                    ).map((f) => (
                      <button
                        key={f.id}
                        type="button"
                        onClick={() => setAlphaCase(f.id)}
                        className={`rounded-lg px-2.5 py-1 text-[11px] font-extrabold ${FOCUS_RING} ${
                          alphaCase === f.id
                            ? 'bg-indigo-600 text-white'
                            : 'bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-6 gap-2 sm:grid-cols-9 md:grid-cols-13">
                  {ALPHABET_PHONICS.map((entry, idx) => {
                    const selected = idx === activeLetterIdx;
                    const label =
                      alphaCase === 'upper'
                        ? entry.upper
                        : alphaCase === 'lower'
                        ? entry.lower
                        : `${entry.upper}${entry.lower}`;
                    return (
                      <button
                        key={entry.upper}
                        type="button"
                        onClick={() => {
                          setActiveLetterIdx(idx);
                          speakPhonicsSound(entry.upper, entry.exampleWord);
                        }}
                        className={`min-h-[46px] rounded-xl text-sm font-extrabold transition-colors ${FOCUS_RING} ${
                          selected
                            ? 'bg-teal-600 text-white shadow-sm'
                            : 'bg-white text-slate-800 hover:bg-teal-50 dark:bg-slate-800 dark:text-slate-100'
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {(() => {
              const displayWord =
                phonicsSource === 'alphabet52'
                  ? activeAlphaEntry.exampleWord
                  : activeVocabCard?.word || activeAlphaEntry.exampleWord;
              const displayIpa =
                phonicsSource === 'alphabet52'
                  ? activeAlphaEntry.exampleIpa
                  : activeVocabCard?.ipa || '';
              const displayVi =
                phonicsSource === 'alphabet52'
                  ? activeAlphaEntry.exampleVi
                  : activeVocabCard?.meaning_vi || '';
              const displayUpper =
                phonicsSource === 'alphabet52'
                  ? activeAlphaEntry.upper
                  : activeVocabCard?.phonics_letter || 'A';
              const displayLower = displayUpper.toLowerCase();
              const displaySound =
                phonicsSource === 'alphabet52'
                  ? activeAlphaEntry.sound
                  : activeVocabCard?.phonics_sound || PHONICS_BY_UPPER[displayUpper]?.sound || '/a/';
              const displaySvg =
                phonicsSource === 'alphabet52'
                  ? `/assets/v5-preschool/${activeAlphaEntry.svgFile}`
                  : activeVocabCard?.svg_asset || '';
              const displayInlineSvg =
                phonicsSource === 'alphabet52' ? '' : activeVocabCard?.inline_svg || '';
              const displayExampleEn =
                phonicsSource === 'theme' ? activeVocabCard?.example_en : '';
              const displayExampleVi =
                phonicsSource === 'theme' ? activeVocabCard?.example_vi : '';

              return (
                <div className="grid grid-cols-1 items-center gap-6 md:grid-cols-12">
                  <HoverLift className="flex flex-col items-center justify-center rounded-3xl border-2 border-amber-200 bg-amber-50/70 p-6 md:col-span-5 dark:border-amber-900/50 dark:bg-amber-950/20">
                    <SemanticVocabVisual
                      word={displayWord}
                      svgAsset={displaySvg}
                      inlineSvg={displayInlineSvg}
                      className="h-44 w-44"
                    />
                    <div className="mt-4 text-center">
                      <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                        {displayWord}
                      </div>
                      {displayIpa && (
                        <div className="mt-1 font-mono text-sm font-bold text-indigo-600 dark:text-indigo-400">
                          {displayIpa}
                        </div>
                      )}
                      {displayVi && (
                        <div className="mt-1 text-base font-bold text-emerald-700 dark:text-emerald-300">
                          {displayVi}
                        </div>
                      )}
                    </div>
                  </HoverLift>

                  <div className="space-y-4 md:col-span-7">
                    <div className="rounded-2xl border border-sky-200 bg-sky-50/70 p-4 dark:border-sky-900/60 dark:bg-sky-950/30">
                      <p className="text-xs font-semibold text-sky-900 dark:text-sky-200">
                        Phân biệt 3 bước: <strong>1. Tên chữ cái</strong> ({displayUpper} / {displayLower}) →{' '}
                        <strong>2. Âm vị Phonics</strong> ({displaySound}) → <strong>3. Từ minh họa</strong> ({displayWord}).
                      </p>
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <button
                        type="button"
                        onClick={() => {
                          speakLetterName(displayUpper);
                          setHeardWords((p) => ({ ...p, [displayWord]: true }));
                        }}
                        className={`zopa-btn-press flex min-h-[72px] items-center gap-3 rounded-2xl border-2 border-indigo-200 bg-indigo-50 px-4 py-3 text-left hover:border-indigo-400 dark:border-indigo-800 dark:bg-indigo-950/40 ${FOCUS_RING}`}
                      >
                        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-indigo-600 text-lg font-extrabold text-white">
                          {displayUpper}
                          {displayLower}
                        </div>
                        <div>
                          <div className="text-[11px] font-bold uppercase text-indigo-600 dark:text-indigo-300">
                            Tên chữ cái (0.65x)
                          </div>
                          <div className="text-base font-extrabold text-slate-900 dark:text-white">
                            Letter {displayUpper}
                          </div>
                        </div>
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          speakPhonicsSound(displayUpper, displayWord);
                          setHeardWords((p) => ({ ...p, [displayWord]: true }));
                        }}
                        className={`zopa-btn-press flex min-h-[72px] items-center gap-3 rounded-2xl border-2 border-teal-200 bg-teal-50 px-4 py-3 text-left hover:border-teal-400 dark:border-teal-800 dark:bg-teal-950/40 ${FOCUS_RING}`}
                      >
                        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-teal-600 font-mono text-lg font-extrabold text-white">
                          {displaySound}
                        </div>
                        <div>
                          <div className="text-[11px] font-bold uppercase text-teal-700 dark:text-teal-300">
                            Âm vị Phonics (0.65x)
                          </div>
                          <div className="text-base font-extrabold text-slate-900 dark:text-white">
                            Âm {displaySound}
                          </div>
                        </div>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <button
                        type="button"
                        onClick={() => {
                          void zopaAudio.playWord(displayWord, accent, 0.65);
                          setHeardWords((p) => ({ ...p, [displayWord]: true }));
                        }}
                        className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl bg-teal-600 px-4 py-3 text-base font-extrabold text-white shadow-sm hover:bg-teal-700 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-5 w-5" />
                        <span>Nghe từ chậm 0.65x</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          void zopaAudio.playWord(displayWord, accent, 1.0);
                          setHeardWords((p) => ({ ...p, [displayWord]: true }));
                        }}
                        className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl border-2 border-slate-200 bg-slate-50 px-4 py-3 text-base font-extrabold text-slate-800 hover:border-teal-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-5 w-5 text-indigo-500" />
                        <span>Nghe chuẩn ({accent})</span>
                      </button>
                    </div>

                    {displayExampleEn && (
                      <div className="flex items-center justify-between gap-3 rounded-2xl bg-slate-50 p-3.5 text-sm dark:bg-slate-800/60">
                        <div>
                          <div className="font-bold text-slate-900 dark:text-white">"{displayExampleEn}"</div>
                          {displayExampleVi && (
                            <div className="text-xs text-slate-500 dark:text-slate-400">{displayExampleVi}</div>
                          )}
                        </div>
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playTts(displayExampleEn, accent, 0.75)}
                          className={`shrink-0 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                        >
                          Nghe câu
                        </button>
                      </div>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-amber-50/70 p-3.5 text-sm font-semibold text-slate-700 dark:bg-amber-950/20 dark:text-slate-200">
                      <span>
                        {displayUpper} is for {displayWord}! ({displaySound})
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          setTraceForm(displayUpper);
                          setActiveTab('tracing');
                        }}
                        className={`rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                      >
                        Tập tô chữ {displayUpper}/{displayLower} →
                      </button>
                    </div>
                  </div>
                </div>
              );
            })()}

            {phonicsSource === 'theme' && themeVocab.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
                <button
                  type="button"
                  disabled={cardIdx === 0}
                  onClick={() => setCardIdx((i) => Math.max(0, i - 1))}
                  className={`min-h-[56px] rounded-2xl border border-slate-200 bg-slate-50 px-5 text-sm font-extrabold text-slate-700 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                >
                  ← Từ trước
                </button>
                <div className="flex flex-wrap justify-center gap-1.5">
                  {themeVocab.map((v, idx) => (
                    <button
                      key={v.word}
                      type="button"
                      onClick={() => setCardIdx(idx)}
                      className={`h-10 rounded-xl px-3 text-xs font-extrabold ${FOCUS_RING} ${
                        idx === cardIdx
                          ? 'bg-teal-600 text-white'
                          : heardWords[v.word]
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      {v.word}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    if (cardIdx + 1 < themeVocab.length) {
                      setCardIdx((i) => i + 1);
                    } else {
                      setActiveTab('tracing');
                    }
                  }}
                  className={`min-h-[56px] rounded-2xl bg-indigo-600 px-5 text-sm font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                >
                  {cardIdx + 1 < themeVocab.length ? 'Từ tiếp theo →' : 'Sang Tập viết →'}
                </button>
              </div>
            )}
          </section>
        </div>
      )}

      {/* ================================================================== */}
      {/* TAB 2: FULL 52-LETTER STROKE ORDER + PATH-COVERAGE TRACING         */}
      {/* ================================================================== */}
      {!loading && activeTab === 'tracing' && (
        <section className="surface-paper mx-auto max-w-5xl space-y-5 rounded-3xl p-6 sm:p-8 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="text-xs font-extrabold uppercase tracking-wider text-teal-600 dark:text-teal-400">
                Bảng chữ cái đầy đủ 52 mặt chữ (26 Hoa A–Z + 26 Thường a–z) · Đã tô {tracedCount}/52
              </span>
              <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                Tập viết nét chữ: <span className="text-teal-600 dark:text-teal-400">{traceForm}</span> (
                {traceForm === traceForm.toUpperCase() ? 'Chữ hoa' : 'Chữ thường'})
              </h2>
            </div>
            <div className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/80 dark:bg-slate-800/70">
              {(
                [
                  { id: 'all52', label: 'Tất cả 52 chữ' },
                  { id: 'upper', label: '26 Chữ hoa (A–Z)' },
                  { id: 'lower', label: '26 Chữ thường (a–z)' },
                ] as const
              ).map((tab) => {
                const active = traceCaseFilter === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setTraceCaseFilter(tab.id)}
                    className={`relative min-h-[38px] rounded-xl px-3.5 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-teal-700 dark:text-slate-200'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="preschool-trace-case-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-7 gap-1.5 sm:grid-cols-13">
            {visibleTraceForms.map((ch) => {
              const active = traceForm === ch;
              const done = tracedDone[ch];
              return (
                <button
                  key={ch}
                  type="button"
                  onClick={() => {
                    setTraceForm(ch);
                    setDemoPlayKey((k) => k + 1);
                    speakLetterName(ch);
                  }}
                  aria-label={`Chọn tập viết chữ ${ch}`}
                  className={`min-h-[44px] rounded-xl text-base font-extrabold transition-colors ${FOCUS_RING} ${
                    active
                      ? 'bg-teal-600 text-white shadow-sm'
                      : done
                      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                      : 'bg-slate-100 text-slate-700 hover:bg-teal-50 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  {ch}
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  1. Xem thứ tự nét mẫu ({(LETTER_STROKES_52[traceForm] || []).length} nét)
                </span>
                <button
                  type="button"
                  onClick={() => setDemoPlayKey((k) => k + 1)}
                  className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-50 px-3 py-1.5 text-xs font-extrabold text-indigo-700 hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-200 ${FOCUS_RING}`}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Xem lại nét
                </button>
              </div>
              <StrokeOrderDemoSvg letter={traceForm} playKey={demoPlayKey} reducedMotion={reducedMotion} />
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Bắt đầu từ chấm tròn <strong>1, 2, 3</strong> và kéo theo chiều <strong>mũi tên màu cam</strong>.
              </p>
            </div>

            <div className="space-y-3 lg:col-span-7">
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  2. Tô chữ bằng ngón tay / chuột / bút cảm ứng
                </span>
                {tracedDone[traceForm] && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold text-emerald-800">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Đã hoàn thành
                  </span>
                )}
              </div>

              <div className="relative overflow-hidden rounded-3xl border-2 border-amber-300 bg-amber-50">
                <canvas
                  ref={canvasRef}
                  width={520}
                  height={280}
                  onPointerDown={(e) => {
                    e.currentTarget.setPointerCapture(e.pointerId);
                    const { px, norm } = getCanvasPt(e);
                    drawingRef.current = true;
                    lastPtRef.current = px;
                    drawnNormPtsRef.current.push(norm);
                    setHasDrawn(true);
                    setTraceFeedback({ kind: 'idle', message: '' });
                  }}
                  onPointerMove={(e) => {
                    if (!drawingRef.current || !lastPtRef.current || !inkRef.current) return;
                    const { px, norm } = getCanvasPt(e);
                    const ictx = inkRef.current.getContext('2d');
                    if (ictx) {
                      ictx.strokeStyle = '#0f766e';
                      ictx.lineWidth = 14;
                      ictx.lineCap = 'round';
                      ictx.beginPath();
                      ictx.moveTo(lastPtRef.current.x, lastPtRef.current.y);
                      ictx.lineTo(px.x, px.y);
                      ictx.stroke();
                    }
                    lastPtRef.current = px;
                    drawnNormPtsRef.current.push(norm);
                  }}
                  onPointerUp={(e) => {
                    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
                      e.currentTarget.releasePointerCapture(e.pointerId);
                    }
                    drawingRef.current = false;
                    lastPtRef.current = null;
                  }}
                  onPointerCancel={() => {
                    drawingRef.current = false;
                    lastPtRef.current = null;
                  }}
                  className="block h-auto w-full cursor-crosshair touch-none"
                />
                <div className="pointer-events-none absolute right-4 top-3">
                  <BoundedConfetti
                    active={confettiActive}
                    label={`Hoàn thành chữ ${traceForm}`}
                    onComplete={() => setConfettiActive(false)}
                  />
                </div>
              </div>

              {traceFeedback.kind !== 'idle' && (
                <div
                  role="status"
                  className={`rounded-2xl p-3.5 text-sm font-bold ${
                    traceFeedback.kind === 'success'
                      ? 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                      : 'bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-200'
                  }`}
                >
                  {traceFeedback.message}
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <button
              type="button"
              onClick={() => speakLetterName(traceForm)}
              className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl bg-indigo-50 px-4 text-sm font-extrabold text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200 ${FOCUS_RING}`}
            >
              <Volume2 className="h-5 w-5" />
              <span>Nghe chữ {traceForm}</span>
            </button>
            <button
              type="button"
              onClick={clearTrace}
              className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl bg-slate-100 px-4 text-sm font-extrabold text-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
            >
              <Eraser className="h-5 w-5" />
              <span>Tẩy viết lại</span>
            </button>
            <button
              type="button"
              onClick={handleCheckTrace}
              className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl bg-teal-600 px-4 text-sm font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
            >
              <Sparkles className="h-5 w-5" />
              <span>Kiểm tra nét chữ</span>
            </button>
            <button
              type="button"
              onClick={() => {
                const idx = visibleTraceForms.indexOf(traceForm);
                const next = visibleTraceForms[(idx + 1) % visibleTraceForms.length] || 'A';
                setTraceForm(next);
                setDemoPlayKey((k) => k + 1);
                speakLetterName(next);
              }}
              className={`zopa-btn-press flex min-h-[72px] items-center justify-center gap-2 rounded-2xl bg-amber-500 px-4 text-sm font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
            >
              <span>Chữ tiếp theo →</span>
            </button>
          </div>
        </section>
      )}

      {/* ================================================================== */}
      {/* TAB 3: 156 LESSONS + 1,122 EXERCISES + CVC BLENDING + COUNTING     */}
      {/* ================================================================== */}
      {!loading && activeTab === 'cvc_drills' && (
        <section className="surface-paper mx-auto max-w-5xl space-y-6 rounded-3xl p-6 sm:p-8 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="text-xs font-extrabold uppercase tracking-wider text-teal-600 dark:text-teal-400">
                {activeTrackMeta.age} · {ageLessons.length} Bài học &amp; Ghép vần CVC &amp; Đếm số
              </span>
              <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                {drillSubTab === 'lessons_drills'
                  ? `Bài học có hướng dẫn & Luyện tập (${catalog?.exercises.length || 1122} bài tập)`
                  : drillSubTab === 'cvc'
                  ? 'Ghép vần CVC (Blending & Segmenting)'
                  : 'Đếm số vui nhộn 1–20'}
              </h2>
            </div>
            <div className="inline-flex flex-wrap gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/80 dark:bg-slate-800/70">
              {(
                [
                  { id: 'lessons_drills', label: `Bài học (${ageLessons.length})` },
                  { id: 'cvc', label: 'Ghép vần CVC' },
                  { id: 'counting', label: 'Đếm số 1–20' },
                ] as const
              ).map((sub) => {
                const active = drillSubTab === sub.id;
                return (
                  <button
                    key={sub.id}
                    type="button"
                    onClick={() => setDrillSubTab(sub.id)}
                    className={`relative min-h-[40px] rounded-xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-teal-700 dark:text-slate-200'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="preschool-drill-subtab-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{sub.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {drillSubTab === 'lessons_drills' && activeLesson && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="space-y-2 lg:col-span-4">
                <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Danh sách 52 bài học ({activeTrackMeta.age})
                </div>
                <div className="max-h-[460px] space-y-1.5 overflow-y-auto pr-1">
                  {ageLessons.map((les) => {
                    const active = activeLesson.id === les.id;
                    const done = completedLessons[les.id];
                    return (
                      <button
                        key={les.id}
                        type="button"
                        onClick={() => {
                          setSelectedLessonId(les.id);
                          setExerciseIdx(0);
                          setExerciseChoice('');
                          setExerciseChecked(null);
                        }}
                        className={`flex w-full items-center justify-between gap-2 rounded-xl border p-3 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                          active
                            ? 'border-teal-600 bg-teal-50 text-teal-900 dark:bg-teal-950/50 dark:text-teal-100'
                            : 'border-slate-200 bg-white hover:border-teal-300 dark:border-slate-700 dark:bg-slate-900'
                        }`}
                      >
                        <span className="truncate">{les.title_vi}</span>
                        {done && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-4 lg:col-span-8">
                <div className="rounded-2xl border border-teal-200 bg-teal-50/70 p-4 dark:border-teal-900/50 dark:bg-teal-950/20">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full bg-teal-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                      Bài {activeLesson.lesson_num}/52 · ~{activeLesson.duration_mins} phút
                    </span>
                    <span className="font-mono text-xs font-bold text-indigo-700 dark:text-indigo-300">
                      Chữ trọng tâm: {activeLesson.phonics_letter}
                    </span>
                  </div>
                  <h3 className="mt-2 text-base font-extrabold text-slate-900 dark:text-white">
                    {activeLesson.title_vi}
                  </h3>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{activeLesson.objective_vi}</p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {activeLesson.target_words.map((tw) => (
                      <button
                        key={tw}
                        type="button"
                        onClick={() => void zopaAudio.playWord(tw, accent, 0.7)}
                        className={`inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-extrabold text-teal-800 shadow-sm dark:bg-slate-800 dark:text-teal-200 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                        {tw}
                      </button>
                    ))}
                  </div>
                </div>

                {activeExercise && (
                  <div className="space-y-4 rounded-3xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-900">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded-full bg-indigo-50 px-3 py-1 font-mono text-[11px] font-bold uppercase text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                        {activeExercise.exercise_type} · Câu {exerciseIdx + 1}/{lessonExercises.length}
                      </span>
                      <button
                        type="button"
                        onClick={() => void zopaAudio.playTts(activeExercise.audio_text, accent, 0.7)}
                        className={`inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-teal-600 px-4 text-xs font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-4 w-4" />
                        Nghe gợi ý (0.7x)
                      </button>
                    </div>

                    <div className="flex flex-col items-center gap-4 sm:flex-row">
                      {(activeExercise.exercise_type === 'picture_match' ||
                        activeExercise.exercise_type === 'phonics_initial') && (
                        <SemanticVocabVisual
                          word={activeExercise.target_word}
                          svgAsset={activeExercise.svg_asset}
                          inlineSvg={vocabByWord.get(activeExercise.target_word.toLowerCase())?.inline_svg}
                          className="h-28 w-28 shrink-0"
                        />
                      )}
                      <div>
                        <p className="text-base font-extrabold text-slate-900 dark:text-white">
                          {activeExercise.prompt_en}
                        </p>
                        <p className="mt-1 text-xs font-semibold text-slate-500 dark:text-slate-400">
                          {activeExercise.prompt_vi}
                        </p>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      {activeExercise.options.map((opt, oi) => {
                        const matchedVocab = vocabByWord.get(opt.toLowerCase());
                        const isSelected = exerciseChoice === opt;
                        const isRight = exerciseChecked !== null && opt === activeExercise.answer;
                        return (
                          <button
                            key={`${opt}-${oi}`}
                            type="button"
                            onClick={() => {
                              setExerciseChoice(opt);
                              const ok = opt === activeExercise.answer;
                              setExerciseChecked(ok);
                              if (ok) {
                                zopaBus.emitEvent('answer_correct', {
                                  exerciseId: activeExercise.id,
                                  type: activeExercise.exercise_type,
                                });
                                void zopaAudio.playWord(activeExercise.target_word, accent, 0.75);
                                if (exerciseIdx === lessonExercises.length - 1) {
                                  setCompletedLessons((prev) => ({ ...prev, [activeLesson.id]: true }));
                                  zopaBus.emitEvent('lesson_complete', { lessonId: activeLesson.id });
                                }
                              } else {
                                zopaBus.emitEvent('answer_incorrect', { exerciseId: activeExercise.id });
                              }
                            }}
                            className={`zopa-btn-press flex min-h-[84px] flex-col items-center justify-center gap-2 rounded-2xl border-2 p-3 text-center transition-colors ${FOCUS_RING} ${
                              isRight
                                ? 'border-emerald-500 bg-emerald-50 text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200'
                                : isSelected && exerciseChecked === false
                                ? 'border-amber-400 bg-amber-50 text-amber-900'
                                : 'border-slate-200 bg-slate-50 hover:border-teal-400 dark:border-slate-700 dark:bg-slate-800'
                            }`}
                          >
                            {activeExercise.exercise_type === 'sound_pick' && matchedVocab && (
                              <SemanticVocabVisual
                                word={matchedVocab.word}
                                svgAsset={matchedVocab.svg_asset}
                                inlineSvg={matchedVocab.inline_svg}
                                className="h-20 w-20"
                              />
                            )}
                            <span className="text-sm font-extrabold">{opt}</span>
                          </button>
                        );
                      })}
                    </div>

                    {exerciseChecked !== null && (
                      <div
                        className={`flex flex-wrap items-center justify-between gap-2 rounded-2xl p-3.5 text-xs font-bold ${
                          exerciseChecked
                            ? 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                            : 'bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-200'
                        }`}
                      >
                        <span>
                          {exerciseChecked
                            ? `Tuyệt vời! ${activeExercise.explanation_vi}`
                            : 'Thử lắng nghe lại và chọn đáp án khác nhé!'}
                        </span>
                        {exerciseIdx + 1 < lessonExercises.length && (
                          <button
                            type="button"
                            onClick={() => {
                              setExerciseIdx((i) => i + 1);
                              setExerciseChoice('');
                              setExerciseChecked(null);
                            }}
                            className={`rounded-xl bg-teal-600 px-3.5 py-1.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                          >
                            Câu tiếp theo →
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {drillSubTab === 'cvc' && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1.5">
                  {CVC_WORDS.map((item, i) => (
                    <button
                      key={item.word}
                      type="button"
                      onClick={() => {
                        setCvcIdx(i);
                        setBlendStep(0);
                        setSegmentPicked([]);
                      }}
                      className={`min-h-[44px] rounded-xl px-3.5 text-xs font-extrabold ${FOCUS_RING} ${
                        i === cvcIdx
                          ? 'bg-teal-600 text-white'
                          : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      {item.word}
                    </button>
                  ))}
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setCvcMode('blend');
                      setBlendStep(0);
                    }}
                    className={`rounded-xl px-3 py-1.5 text-xs font-extrabold ${FOCUS_RING} ${
                      cvcMode === 'blend' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800'
                    }`}
                  >
                    Ghép âm (Blend)
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCvcMode('segment');
                      setSegmentPicked([]);
                    }}
                    className={`rounded-xl px-3 py-1.5 text-xs font-extrabold ${FOCUS_RING} ${
                      cvcMode === 'segment' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800'
                    }`}
                  >
                    Tách âm (Segment)
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 items-center gap-6 md:grid-cols-12">
                <div className="flex flex-col items-center rounded-3xl border-2 border-amber-200 bg-amber-50/70 p-5 md:col-span-5 dark:border-amber-900/50 dark:bg-amber-950/20">
                  <SemanticVocabVisual word={activeCvc.word} svgAsset={activeCvc.svg} className="h-36 w-36" />
                  <div className="mt-3 text-center">
                    <div className="text-2xl font-extrabold text-slate-900 dark:text-white">{activeCvc.word}</div>
                    <div className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">{activeCvc.ipa}</div>
                    <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300">{activeCvc.vi}</div>
                  </div>
                </div>

                {cvcMode === 'blend' ? (
                  <div className="space-y-4 md:col-span-7">
                    <div className="grid grid-cols-3 gap-3">
                      {activeCvc.parts.map((ch, idx) => (
                        <button
                          key={`${ch}-${idx}`}
                          type="button"
                          onClick={() => {
                            setBlendStep((s) => Math.max(s, idx + 1));
                            speakPhonicsSound(ch, activeCvc.word);
                          }}
                          className={`flex min-h-[84px] flex-col items-center justify-center rounded-2xl border-2 ${FOCUS_RING} ${
                            blendStep > idx
                              ? 'border-teal-500 bg-teal-50 text-teal-900 dark:bg-teal-950/50 dark:text-teal-100'
                              : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800'
                          }`}
                        >
                          <span className="text-3xl font-extrabold">{ch}</span>
                          <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                            {activeCvc.ipaParts[idx]}
                          </span>
                        </button>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setBlendStep(3);
                        void zopaAudio.playTts(`${activeCvc.parts.join('... ')}, ${activeCvc.word}!`, accent, 0.7);
                        zopaBus.emitEvent('answer_correct', { activity: 'cvc_blend', word: activeCvc.word });
                      }}
                      className={`zopa-btn-press flex min-h-[72px] w-full items-center justify-center gap-2 rounded-2xl bg-teal-600 px-6 text-base font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                    >
                      <Volume2 className="h-5 w-5" />
                      <span>
                        Ghép vần: {activeCvc.parts.join(' + ')} → {activeCvc.word}
                      </span>
                    </button>
                  </div>
                ) : (
                  <div className="space-y-4 md:col-span-7">
                    <div className="grid grid-cols-3 gap-3">
                      {[0, 1, 2].map((slot) => (
                        <div
                          key={slot}
                          className="flex min-h-[72px] items-center justify-center rounded-2xl border-2 border-dashed border-teal-400 bg-teal-50/40 text-2xl font-extrabold text-teal-800 dark:text-teal-200"
                        >
                          {segmentPicked[slot] || '?'}
                        </div>
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-3">
                      {scrambledCvcParts.map((tok, i) => (
                        <button
                          key={`${tok}-${i}`}
                          type="button"
                          onClick={() => {
                            if (segmentPicked.length >= 3) return;
                            const next = [...segmentPicked, tok];
                            setSegmentPicked(next);
                            speakPhonicsSound(tok, activeCvc.word);
                            if (next.length === 3) {
                              zopaBus.emitEvent(
                                next.join('') === activeCvc.word ? 'answer_correct' : 'answer_incorrect',
                                { activity: 'cvc_segment', word: activeCvc.word }
                              );
                            }
                          }}
                          className={`min-h-[72px] min-w-[72px] rounded-2xl border-2 border-indigo-200 bg-indigo-50 text-2xl font-extrabold text-indigo-800 ${FOCUS_RING}`}
                        >
                          {tok}
                        </button>
                      ))}
                      <button
                        type="button"
                        onClick={() => setSegmentPicked([])}
                        className={`min-h-[72px] rounded-2xl bg-slate-100 px-5 text-xs font-extrabold text-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                      >
                        Xếp lại
                      </button>
                    </div>
                    {segmentPicked.length === 3 && (
                      <div
                        className={`rounded-2xl p-3 text-sm font-bold ${
                          segmentPicked.join('') === activeCvc.word
                            ? 'bg-emerald-50 text-emerald-800'
                            : 'bg-amber-50 text-amber-800'
                        }`}
                      >
                        {segmentPicked.join('') === activeCvc.word
                          ? `Chuẩn rồi! ${activeCvc.parts.join(' · ')} = ${activeCvc.word}`
                          : `Bé nghe lại từ "${activeCvc.word}" và xếp lại 3 âm nhé!`}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {drillSubTab === 'counting' && (
            <div className="space-y-5">
              <div className="flex flex-wrap gap-2">
                {Array.from({ length: 20 }, (_, i) => i + 1).map((num) => (
                  <button
                    key={num}
                    type="button"
                    onClick={() => {
                      setCountNum(num);
                      void zopaAudio.playTts(`${num}`, accent, 0.7);
                    }}
                    className={`min-h-[50px] min-w-[50px] rounded-2xl text-lg font-extrabold ${FOCUS_RING} ${
                      countNum === num
                        ? 'bg-amber-500 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-100'
                    }`}
                  >
                    {num}
                  </button>
                ))}
              </div>
              <div className="rounded-3xl border-2 border-amber-200 bg-amber-50/70 p-6 text-center dark:border-amber-900/50 dark:bg-amber-950/20">
                <div className="mb-3 text-4xl font-extrabold text-amber-700 dark:text-amber-300">
                  {countNum} {countNum === 1 ? 'star' : 'stars'}
                </div>
                <div className="flex flex-wrap justify-center gap-2.5 py-3">
                  {Array.from({ length: countNum }, (_, i) => (
                    <img
                      key={i}
                      src="/assets/v5-preschool/star.svg"
                      alt={`Star ${i + 1}`}
                      className="h-14 w-14 rounded-2xl bg-white p-1 shadow-sm"
                    />
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const words = [
                      'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
                      'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen', 'twenty',
                    ];
                    void zopaAudio.playTts(words.slice(0, countNum).join(', '), accent, 0.72);
                  }}
                  className={`mt-4 inline-flex min-h-[72px] items-center gap-2 rounded-2xl bg-teal-600 px-8 text-base font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-5 w-5" />
                  <span>Đếm cùng bé: 1 → {countNum}</span>
                </button>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ================================================================== */}
      {/* TAB 4: 105 ILLUSTRATED BILINGUAL STORIES                           */}
      {/* ================================================================== */}
      {!loading && activeTab === 'stories' && activeStory && (
        <section className="mx-auto grid max-w-6xl grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="aurora-glass space-y-3 rounded-3xl p-4 lg:col-span-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Thư viện {ageStories.length} Truyện tranh
              </span>
              <span className="text-xs font-bold text-teal-700 dark:text-teal-300">
                {storyIdx + 1}/{ageStories.length}
              </span>
            </div>
            <div className="max-h-[480px] space-y-1.5 overflow-y-auto pr-1">
              {ageStories.map((st, idx) => (
                <button
                  key={st.slug}
                  type="button"
                  onClick={() => {
                    setStoryIdx(idx);
                    setStoryLineIdx(-1);
                    setQaPicked({});
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-2xl border p-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                    idx === storyIdx % ageStories.length
                      ? 'border-teal-600 bg-white text-teal-900 shadow-sm dark:bg-slate-900 dark:text-teal-100'
                      : 'border-white/50 bg-white/60 text-slate-700 hover:bg-white dark:border-slate-700/60 dark:bg-slate-800/70 dark:text-slate-200'
                  }`}
                >
                  <img src={st.cover_svg} alt={st.title_en} className="h-10 w-12 shrink-0 rounded-lg bg-white object-contain p-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate">{st.title_vi}</div>
                    <div className="truncate text-[10px] font-normal text-slate-500">
                      {st.word_count} từ · {st.age_band} tuổi
                    </div>
                  </div>
                  {storiesRead[st.slug] && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />}
                </button>
              ))}
            </div>
          </div>

          <div className="surface-paper space-y-5 rounded-3xl p-6 lg:col-span-8 shadow-sm">
            {(() => {
              const hasRealStoryAudio = Boolean(activeStory.audio_url?.trim());
              return (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full bg-indigo-500/12 px-3 py-0.5 text-[11px] font-extrabold text-indigo-800 dark:bg-indigo-400/15 dark:text-indigo-200">
                          {hasRealStoryAudio
                            ? 'Truyện kể minh họa · Âm thanh thu âm thực tế'
                            : 'Truyện kể minh họa · Giọng đọc TTS chậm'}
                        </span>
                        <span className="text-xs font-extrabold uppercase tracking-wider text-teal-600 dark:text-teal-400">
                          {activeStory.word_count} từ · Độ tuổi {activeStory.age_band}
                        </span>
                      </div>
                      <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                        {activeStory.title_vi}
                      </h2>
                      <p className="text-xs font-semibold text-slate-500">{activeStory.title_en}</p>
                    </div>
                    {hasRealStoryAudio ? (
                      <audio
                        key={activeStory.slug}
                        ref={storyAudioRef}
                        controls
                        src={activeStory.audio_url}
                        onTimeUpdate={(e) => {
                          const el = e.currentTarget;
                          const dur = Number.isFinite(el.duration) && el.duration > 0 ? el.duration : 0;
                          const lines = activeStory.lines || [];
                          if (dur <= 0 || !lines.length) return;
                          const weights = lines.map((l) => Math.max(10, String(l.en || '').length));
                          const total = weights.reduce((a, b) => a + b, 0) || 1;
                          const ratio = (el.currentTime || 0) / dur;
                          let acc = 0;
                          let matched = 0;
                          for (let i = 0; i < weights.length; i++) {
                            acc += weights[i];
                            if (ratio <= acc / total || i === weights.length - 1) {
                              matched = i;
                              break;
                            }
                          }
                          setStoryLineIdx((prev) => (prev === matched ? prev : matched));
                        }}
                        onSeeked={(e) => {
                          const el = e.currentTarget;
                          const dur = Number.isFinite(el.duration) && el.duration > 0 ? el.duration : 0;
                          const lines = activeStory.lines || [];
                          if (dur <= 0 || !lines.length) return;
                          const weights = lines.map((l) => Math.max(10, String(l.en || '').length));
                          const total = weights.reduce((a, b) => a + b, 0) || 1;
                          const ratio = (el.currentTime || 0) / dur;
                          let acc = 0;
                          for (let i = 0; i < weights.length; i++) {
                            acc += weights[i];
                            if (ratio <= acc / total || i === weights.length - 1) {
                              setStoryLineIdx(i);
                              break;
                            }
                          }
                        }}
                        onEnded={() => {
                          setStoryLineIdx(-1);
                          setStoriesRead((prev) => ({ ...prev, [activeStory.slug]: true }));
                          zopaBus.emitEvent('story_read', { story: activeStory.slug });
                        }}
                        className="h-10 max-w-xs rounded-xl"
                      />
                    ) : (
                      <button
                        type="button"
                        onClick={() => {
                          void zopaAudio.playTts(activeStory.full_text_en, accent, 0.78);
                          setStoriesRead((prev) => ({ ...prev, [activeStory.slug]: true }));
                          zopaBus.emitEvent('story_read', { story: activeStory.slug });
                        }}
                        className={`inline-flex min-h-[52px] items-center gap-2 rounded-2xl bg-teal-600 px-5 text-xs font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                      >
                        <Volume2 className="h-4 w-4" />
                        Nghe kể toàn bộ truyện (TTS chậm 0.78x)
                      </button>
                    )}
                  </div>
                </>
              );
            })()}

            <div className="flex flex-col items-center gap-4 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 sm:flex-row dark:border-amber-900/50 dark:bg-amber-950/20">
              <img
                src={activeStory.cover_svg}
                alt={activeStory.title_en}
                className="h-28 w-44 shrink-0 rounded-2xl bg-white object-contain p-2 shadow-sm"
              />
              <div className="flex flex-wrap gap-1.5">
                {activeStory.vocab_highlights.map((vw) => (
                  <button
                    key={vw}
                    type="button"
                    onClick={() => void zopaAudio.playWord(vw, accent, 0.7)}
                    className={`inline-flex items-center gap-1 rounded-xl bg-white px-3 py-1.5 text-xs font-extrabold text-teal-800 shadow-sm dark:bg-slate-800 dark:text-teal-200 ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    {vw}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2.5">
              {activeStory.lines.map((ln, li) => (
                <div
                  key={li}
                  className={`flex items-start justify-between gap-3 rounded-2xl p-3.5 text-sm transition-colors ${
                    li === storyLineIdx
                      ? 'border border-teal-500 bg-teal-50/90 dark:bg-teal-950/40'
                      : 'bg-slate-50 dark:bg-slate-800/60'
                  }`}
                >
                  <div>
                    <div className="font-bold text-slate-900 dark:text-white">{ln.en}</div>
                    <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{ln.vi}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void zopaAudio.playTts(ln.en, accent, 0.75)}
                    className={`shrink-0 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white ${FOCUS_RING}`}
                  >
                    Nghe
                  </button>
                </div>
              ))}
            </div>

            {activeStory.comprehension_qa?.length > 0 && (
              <div className="space-y-2.5 border-t border-slate-200 pt-4 dark:border-slate-800">
                <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Câu hỏi vui sau khi nghe truyện
                </div>
                {activeStory.comprehension_qa.map((qa, qi) => (
                  <div key={qi} className="rounded-2xl bg-slate-50 p-3.5 text-xs dark:bg-slate-800/50">
                    <div className="mb-2 font-extrabold text-slate-900 dark:text-white">{qa.q}</div>
                    <div className="flex flex-wrap gap-2">
                      {qa.options.map((opt, oi) => {
                        const picked = qaPicked[qi] === oi;
                        const isAns = qa.ans === oi;
                        return (
                          <button
                            key={oi}
                            type="button"
                            onClick={() => {
                              setQaPicked((p) => ({ ...p, [qi]: oi }));
                              setStoriesRead((prev) => ({ ...prev, [activeStory.slug]: true }));
                              zopaBus.emitEvent(isAns ? 'answer_correct' : 'answer_incorrect', {
                                story: activeStory.slug,
                              });
                            }}
                            className={`min-h-[42px] rounded-xl border px-3.5 py-1.5 font-bold ${FOCUS_RING} ${
                              picked
                                ? isAns
                                  ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                                  : 'border-amber-400 bg-amber-50 text-amber-800'
                                : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                            }`}
                          >
                            {opt}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={() => {
                  setStoryIdx((i) => (i - 1 + ageStories.length) % ageStories.length);
                  setStoryLineIdx(-1);
                  setQaPicked({});
                }}
                className={`inline-flex items-center gap-1 rounded-xl bg-slate-100 px-4 py-2 text-xs font-extrabold dark:bg-slate-800 ${FOCUS_RING}`}
              >
                <ChevronLeft className="h-4 w-4" />
                Truyện trước
              </button>
              <button
                type="button"
                onClick={() => {
                  setStoryIdx((i) => (i + 1) % ageStories.length);
                  setStoryLineIdx(-1);
                  setQaPicked({});
                }}
                className={`inline-flex items-center gap-1 rounded-xl bg-teal-600 px-4 py-2 text-xs font-extrabold text-white ${FOCUS_RING}`}
              >
                Truyện tiếp theo
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </section>
      )}

      {/* ================================================================== */}
      {/* TAB 5: EXACT LIQUID GLASS MUSIC STUDIO (VOCAL VIDEO + WEBAUDIO)    */}
      {/* ================================================================== */}
      {!loading && activeTab === 'songs' && activeSong && activeSongTrack && (
        <section className="mx-auto w-full max-w-[1380px] space-y-4">
          <div className="aurora-glass space-y-3 rounded-3xl p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-extrabold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                    Hộp nhạc thiếu nhi ({visibleSongs.length} bài)
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-extrabold text-amber-800 dark:text-amber-200">
                    Tách bạch Video có giọng hát thật &amp; Nhạc đệm WebAudio
                  </span>
                </div>
              </div>

              <div className="inline-flex flex-wrap gap-1 rounded-xl border border-white/60 bg-white/55 p-1 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-900/55">
                {(
                  [
                    { id: 'all', label: 'Tất cả' },
                    { id: 'vocal', label: 'Giọng hát thật' },
                    { id: 'instrumental', label: 'Nhạc đệm WebAudio' },
                    { id: 'nursery_rhyme', label: 'Đồng dao' },
                    { id: 'phonics_song', label: 'Phonics A–Z' },
                    { id: 'counting_action', label: 'Đếm & Vận động' },
                  ] as const
                ).map((f) => {
                  const active = songCategoryFilter === f.id;
                  return (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setSongCategoryFilter(f.id)}
                      className={`relative rounded-lg px-2.5 py-1 text-[11px] font-extrabold transition-colors ${FOCUS_RING} ${
                        active
                          ? 'text-white'
                          : 'text-slate-700 hover:text-amber-700 dark:text-slate-200'
                      }`}
                    >
                      {active && (
                        <LiquidTabPill
                          layoutId="preschool-song-cat-pill"
                          reducedMotion={reducedMotion}
                          className="pointer-events-none absolute inset-0 rounded-lg bg-amber-500 shadow-sm"
                        />
                      )}
                      <span className="relative z-10">{f.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="zopa-scrollbar flex gap-2 overflow-x-auto pb-1">
              {visibleSongs.map((s) => {
                const isSelected = activeSong.slug === s.slug;
                const isPlayingThis = melodyState.status === 'playing' && melodyState.songSlug === s.slug;
                const hasVocal = Boolean(s.vocal_youtube_id?.trim());
                return (
                  <button
                    key={s.slug}
                    type="button"
                    onClick={() => {
                      melodyPlayer.stop();
                      zopaAudio.stopAll();
                      setSelectedSongSlug(s.slug);
                    }}
                    className={`flex min-w-[220px] max-w-[250px] shrink-0 items-center gap-2.5 rounded-2xl border p-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      isSelected
                        ? 'border-amber-500 bg-white text-amber-950 shadow-sm dark:bg-slate-900 dark:text-amber-100'
                        : 'border-white/50 bg-white/65 text-slate-700 hover:bg-white dark:border-slate-700/60 dark:bg-slate-800/70 dark:text-slate-200'
                    }`}
                  >
                    <img
                      src={s.cover_svg}
                      alt={s.title_en}
                      className="h-10 w-10 shrink-0 rounded-lg bg-white object-contain p-0.5"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1">
                        <span className="truncate">{s.title_vi}</span>
                      </div>
                      <div className="mt-0.5 flex items-center gap-1.5 font-mono text-[10px] font-normal text-slate-500">
                        <span
                          className={`shrink-0 rounded-full px-1.5 py-0.5 font-sans text-[9px] font-extrabold ${
                            hasVocal
                              ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                              : 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300'
                          }`}
                        >
                          {hasVocal ? 'Video Giọng hát' : 'WebAudio'}
                        </span>
                        <span className="truncate">{s.bpm} BPM</span>
                      </div>
                    </div>
                    {isPlayingThis && <Music className="h-4 w-4 shrink-0 animate-pulse text-amber-500" />}
                  </button>
                );
              })}
            </div>
          </div>

          <SharedMusicVideoStudio
            activeTrack={activeSongTrack}
            variant="preschool"
            melodySong={activeSong}
            allowVinylMode={false}
            stopperId="preschool-music-studio"
            onPrevTrack={() => handleStepSong(-1)}
            onNextTrack={() => handleStepSong(1)}
            hasPrevTrack={visibleSongs.length > 1}
            hasNextTrack={visibleSongs.length > 1}
            repeatMode={songRepeatMode}
            onToggleRepeatMode={handleCycleSongRepeat}
            onTrackUpdated={(merged) =>
              setCalibratedSongs((prev) => ({ ...prev, [merged.slug]: merged }))
            }
          />
        </section>
      )}

      {/* ================================================================== */}
      {/* TAB 6: 104 CHILD-SAFE VIDEO & INTERACTIVE SLIDE LESSONS            */}
      {/* ================================================================== */}
      {!loading && activeTab === 'videos' && activeVideo && (
        <section className="mx-auto max-w-5xl space-y-6">
          {(() => {
            const hasYoutube = Boolean(activeVideo.youtube_id?.trim());
            const scenes = activeVideo.scenes || [];
            const sc = scenes[videoSceneIdx % Math.max(1, scenes.length)];
            const showYoutubeStage = hasYoutube && videoStageView === 'youtube';

            return (
              <div className="surface-paper space-y-5 rounded-3xl p-5 sm:p-8 shadow-sm">
                {/* Centered Stage Header with Truthful Media Classification */}
                <div className="flex flex-col items-center justify-between gap-3 text-center sm:flex-row sm:text-left">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                      {hasYoutube ? (
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/15 px-3 py-1 text-xs font-extrabold text-rose-700 dark:text-rose-300">
                          <Youtube className="h-3.5 w-3.5" />
                          Video YouTube thực tế
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-500/15 px-3 py-1 text-xs font-extrabold text-teal-800 dark:text-teal-200">
                          <Film className="h-3.5 w-3.5" />
                          Bài học minh họa tương tác (Slide kể chuyện)
                        </span>
                      )}
                      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                        {activeVideo.channel_name} · {activeVideo.cefr}
                      </span>
                    </div>
                    <h2 className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
                      {activeVideo.title_vi}
                    </h2>
                    <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                      {activeVideo.title_en}
                    </p>
                  </div>

                  {hasYoutube && scenes.length > 0 && (
                    <div className="inline-flex items-center gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 backdrop-blur-sm dark:border-slate-700/80 dark:bg-slate-800/80">
                      <button
                        type="button"
                        onClick={() => {
                          setVideoAutoPlay(false);
                          setVideoStageView('youtube');
                        }}
                        className={`relative rounded-xl px-3.5 py-2 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                          videoStageView === 'youtube'
                            ? 'text-white'
                            : 'text-slate-700 dark:text-slate-200'
                        }`}
                      >
                        {videoStageView === 'youtube' && (
                          <LiquidTabPill
                            layoutId="preschool-video-stage-pill"
                            reducedMotion={reducedMotion}
                            className="pointer-events-none absolute inset-0 rounded-xl bg-rose-600 shadow-sm"
                          />
                        )}
                        <span className="relative z-10">Video YouTube thực tế</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setVideoStageView('slides')}
                        className={`relative rounded-xl px-3.5 py-2 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                          videoStageView === 'slides'
                            ? 'text-white'
                            : 'text-slate-700 dark:text-slate-200'
                        }`}
                      >
                        {videoStageView === 'slides' && (
                          <LiquidTabPill
                            layoutId="preschool-video-stage-pill"
                            reducedMotion={reducedMotion}
                            className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                          />
                        )}
                        <span className="relative z-10">Slide kể chuyện ({scenes.length})</span>
                      </button>
                    </div>
                  )}
                </div>

                {/* Large Centered Player-Focused Stage */}
                <div className="mx-auto w-full max-w-4xl">
                  {showYoutubeStage ? (
                    <div className="aspect-video w-full overflow-hidden rounded-3xl border-2 border-rose-200 bg-slate-950 shadow-lg dark:border-rose-900/60">
                      <iframe
                        title={activeVideo.title_vi}
                        src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(activeVideo.youtube_id)}?rel=0&modestbranding=1`}
                        className="h-full w-full"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowFullScreen
                      />
                    </div>
                  ) : sc ? (
                    <div className="flex min-h-[340px] w-full flex-col items-center justify-center gap-5 rounded-3xl border-2 border-teal-200 bg-gradient-to-br from-teal-50 via-sky-50 to-amber-50 p-6 text-center shadow-inner sm:min-h-[420px] sm:p-10 dark:border-teal-900 dark:from-slate-900 dark:via-teal-950/60 dark:to-slate-900">
                      <span className="rounded-full bg-white/95 px-4 py-1.5 text-xs font-extrabold text-teal-800 shadow-sm dark:bg-slate-800 dark:text-teal-200">
                        Bài học minh họa tương tác · Cảnh {(videoSceneIdx % scenes.length) + 1}/{scenes.length} · {sc.title}
                      </span>
                      <img
                        src={sc.svg || activeVideo.cover_svg}
                        alt={sc.title}
                        className="h-52 w-72 rounded-3xl bg-white object-contain p-4 shadow-md sm:h-64 sm:w-96"
                      />
                      <div className="max-w-2xl space-y-1.5">
                        <p className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
                          {sc.caption_en}
                        </p>
                        <p className="text-sm font-bold text-emerald-700 sm:text-base dark:text-emerald-300">
                          {sc.caption_vi}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div className="flex min-h-[320px] flex-col items-center justify-center gap-4 rounded-3xl border-2 border-slate-200 bg-slate-50 p-8 text-center dark:border-slate-700 dark:bg-slate-800/50">
                      <img
                        src={activeVideo.cover_svg}
                        alt={activeVideo.title_en}
                        className="h-44 w-64 rounded-2xl bg-white object-contain p-3 shadow-sm"
                      />
                      <p className="text-sm font-bold text-slate-600 dark:text-slate-300">
                        Bài học minh họa tương tác đang sẵn sàng.
                      </p>
                    </div>
                  )}
                </div>

                {/* Child-Friendly Controls Directly Below the Player Stage */}
                <div className="mx-auto flex max-w-4xl flex-col items-center gap-4">
                  <div className="flex flex-wrap items-center justify-center gap-3">
                    {scenes.length > 0 && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setVideoAutoPlay(false);
                            setVideoStageView('slides');
                            setVideoSceneIdx((i) => (i - 1 + scenes.length) % scenes.length);
                          }}
                          className={`zopa-btn-press inline-flex min-h-[52px] items-center gap-1.5 rounded-2xl border-2 border-slate-200 bg-slate-50 px-5 text-sm font-extrabold text-slate-700 hover:border-teal-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                        >
                          <ChevronLeft className="h-5 w-5" />
                          Cảnh trước
                        </button>

                        <button
                          type="button"
                          onClick={() => {
                            setVideoStageView('slides');
                            setVideoAutoPlay((p) => !p);
                          }}
                          className={`zopa-btn-press inline-flex min-h-[52px] items-center gap-2 rounded-2xl px-6 text-sm font-extrabold text-white shadow-sm ${FOCUS_RING} ${
                            videoAutoPlay ? 'bg-amber-500 hover:bg-amber-600' : 'bg-teal-600 hover:bg-teal-700'
                          }`}
                        >
                          {videoAutoPlay ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5" />}
                          {videoAutoPlay ? 'Tạm dừng Slide' : 'Phát Slide kể chuyện'}
                        </button>

                        {sc && (
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playTts(sc.speak_text, accent, 0.78)}
                            className={`zopa-btn-press inline-flex min-h-[52px] items-center gap-2 rounded-2xl bg-indigo-600 px-5 text-sm font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-5 w-5" />
                            Nghe thuyết minh chậm (0.78x)
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={() => {
                            setVideoAutoPlay(false);
                            setVideoStageView('slides');
                            setVideoSceneIdx((i) => (i + 1) % scenes.length);
                          }}
                          className={`zopa-btn-press inline-flex min-h-[52px] items-center gap-1.5 rounded-2xl border-2 border-slate-200 bg-slate-50 px-5 text-sm font-extrabold text-slate-700 hover:border-teal-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                        >
                          Cảnh tiếp theo
                          <ChevronRight className="h-5 w-5" />
                        </button>
                      </>
                    )}

                    {hasYoutube && (
                      <span className="inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 text-xs font-extrabold text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
                        <ShieldCheck className="h-4 w-4" />
                        Chế độ trẻ em · Khóa liên kết YouTube bên ngoài
                      </span>
                    )}
                  </div>

                  {scenes.length > 0 && (
                    <div className="grid w-full grid-cols-2 gap-2 sm:grid-cols-4">
                      {scenes.map((item, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => {
                            setVideoAutoPlay(false);
                            setVideoStageView('slides');
                            setVideoSceneIdx(idx);
                            void zopaAudio.playTts(item.speak_text, accent, 0.78);
                          }}
                          className={`rounded-2xl border p-2.5 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                            idx === videoSceneIdx % scenes.length && !showYoutubeStage
                              ? 'border-teal-600 bg-teal-50 text-teal-900 dark:bg-teal-950/40 dark:text-teal-100'
                              : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                          }`}
                        >
                          <div className="truncate">Cảnh {idx + 1}: {item.title}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })()}

          {/* Video & Interactive Slide Catalog Below the Centered Stage */}
          <div className="aurora-glass space-y-4 rounded-3xl p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Kho Video &amp; Bài học tương tác ({visibleVideos.length}/{baseAgeVideos.length} bài trong độ tuổi)
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400">
                  Phân loại minh bạch giữa Video YouTube thực tế và Bài học minh họa tương tác (Slide kể chuyện).
                </p>
              </div>
              <div className="inline-flex flex-wrap gap-1 rounded-2xl border border-white/60 bg-white/55 p-1 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-900/55">
                {(
                  [
                    { id: 'all', label: 'Tất cả' },
                    { id: 'youtube', label: 'Video YouTube thực tế' },
                    { id: 'interactive', label: 'Slide minh họa tương tác' },
                  ] as const
                ).map((f) => {
                  const active = videoKindFilter === f.id;
                  return (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setVideoKindFilter(f.id)}
                      className={`relative rounded-xl px-3 py-1.5 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                        active ? 'text-white' : 'text-slate-700 dark:text-slate-200'
                      }`}
                    >
                      {active && (
                        <LiquidTabPill
                          layoutId="preschool-video-kind-pill"
                          reducedMotion={reducedMotion}
                          className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                        />
                      )}
                      <span className="relative z-10">{f.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid max-h-[380px] grid-cols-1 gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
              {visibleVideos.map((v) => {
                const isYt = Boolean(v.youtube_id?.trim());
                const isSelected = activeVideo.slug === v.slug;
                return (
                  <button
                    key={v.slug}
                    type="button"
                    onClick={() => {
                      setVideoAutoPlay(false);
                      setSelectedVideoSlug(v.slug);
                      setVideoSceneIdx(0);
                      setVideoStageView(isYt ? 'youtube' : 'slides');
                    }}
                    className={`flex w-full items-center gap-3 rounded-2xl border p-3 text-left text-xs font-bold transition-colors ${FOCUS_RING} ${
                      isSelected
                        ? 'border-teal-600 bg-white text-teal-950 shadow-sm dark:bg-slate-900 dark:text-teal-50'
                        : 'border-white/50 bg-white/65 text-slate-700 hover:bg-white dark:border-slate-700/60 dark:bg-slate-800/70 dark:text-slate-200'
                    }`}
                  >
                    <img
                      src={v.cover_svg}
                      alt={v.title_en}
                      className="h-12 w-14 shrink-0 rounded-xl bg-white object-contain p-1 shadow-xs"
                    />
                    <div className="min-w-0 flex-1 space-y-1">
                      <span
                        className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                          isYt
                            ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                            : 'bg-teal-500/15 text-teal-800 dark:text-teal-300'
                        }`}
                      >
                        {isYt ? 'Video YouTube thực tế' : 'Slide minh họa tương tác'}
                      </span>
                      <div className="truncate text-slate-900 dark:text-white">{v.title_vi}</div>
                      <div className="truncate text-[10px] font-normal text-slate-500">
                        {v.channel_name} · {v.cefr}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </section>
      )}

      {/* ================================================================== */}
      {/* TAB 7: 22 INTERACTIVE PRESCHOOL ACTIVITIES + MEMORY SAFARI         */}
      {/* ================================================================== */}
      {!loading && activeTab === 'playground' && (
        <div className="space-y-6">
          <section className="aurora-glass flex flex-wrap items-center justify-between gap-3 rounded-3xl p-4">
            <div className="inline-flex flex-wrap gap-1.5 rounded-2xl border border-white/60 bg-white/55 p-1.5 backdrop-blur-sm dark:border-slate-700/60 dark:bg-slate-900/55">
              {(
                [
                  { id: 'phonics_cards', label: '1. Lật thẻ Phonics & Hình' },
                  { id: 'sound_hunt', label: '2. Nghe & Chạm hình' },
                  { id: 'xylophone', label: '3. Đàn gỗ Xylophone 8 nốt' },
                  { id: 'catalog', label: `4. Tất cả ${activitiesList.length || 22} Hoạt động` },
                ] as const
              ).map((m) => {
                const active = activePlaygroundMode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setActivePlaygroundMode(m.id)}
                    className={`relative min-h-[42px] rounded-xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'text-slate-700 hover:text-teal-700 dark:text-slate-200'
                    }`}
                  >
                    {active && (
                      <LiquidTabPill
                        layoutId="preschool-playground-mode-pill"
                        reducedMotion={reducedMotion}
                        className="pointer-events-none absolute inset-0 rounded-xl bg-teal-600 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{m.label}</span>
                  </button>
                );
              })}
            </div>
            <span className="text-xs font-bold text-slate-600 dark:text-slate-300">
              Chơi nhẹ nhàng · Không áp lực thời gian
            </span>
          </section>

          {activePlaygroundMode === 'phonics_cards' && (
            <section className="surface-paper mx-auto max-w-4xl space-y-5 rounded-3xl p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                    Memory Safari · Lật thẻ ghép cặp hình ảnh
                  </h2>
                  <p className="text-xs text-slate-500">
                    Chạm hai thẻ giống nhau để nghe phát âm và mở khóa cặp tranh ({memoryMoves} lượt lật).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={resetMemoryDeck}
                  className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-amber-500 px-4 text-xs font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                >
                  <RotateCcw className="h-4 w-4" />
                  Xáo bài mới
                </button>
              </div>

              <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
                {memoryCards.map((card, idx) => {
                  const isOpen = card.matched || flippedIndices.includes(idx);
                  return (
                    <button
                      key={card.uid}
                      type="button"
                      onClick={() => handleMemoryFlip(idx)}
                      className={`zopa-btn-press flex min-h-[126px] flex-col items-center justify-center gap-2 rounded-2xl border-2 p-3 transition-colors ${FOCUS_RING} ${
                        card.matched
                          ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30'
                          : isOpen
                          ? 'border-teal-500 bg-white dark:bg-slate-800'
                          : 'border-indigo-200 bg-gradient-to-br from-teal-500 to-indigo-500 text-white'
                      }`}
                    >
                      {isOpen ? (
                        <>
                          <img src={card.svg} alt={card.word} className="h-16 w-20 rounded-xl bg-white object-contain p-1" />
                          <span className="text-xs font-extrabold text-slate-800 dark:text-white">{card.word}</span>
                        </>
                      ) : (
                        <Shapes className="h-8 w-8 opacity-90" />
                      )}
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {activePlaygroundMode === 'sound_hunt' && huntTarget && (
            <section className="surface-paper mx-auto max-w-4xl space-y-5 rounded-3xl p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                    Săn âm thanh · Bé nghe thấy từ nào?
                  </h2>
                  <p className="text-xs text-slate-500">Chủ đề: {activeTheme?.title_vi}</p>
                </div>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(huntTarget.word, accent, 0.65)}
                  className={`inline-flex min-h-[64px] items-center gap-2 rounded-2xl bg-teal-600 px-6 text-sm font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-5 w-5" />
                  Nghe lại (0.65x)
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                {huntChoices.map((ch) => (
                  <button
                    key={ch.word}
                    type="button"
                    onClick={() => {
                      if (ch.word === huntTarget.word) {
                        setHuntFeedback('correct');
                        void zopaAudio.playWord(ch.word, accent, 0.8);
                        zopaBus.emitEvent('answer_correct', { activity: 'sound_hunt', word: ch.word });
                      } else {
                        setHuntFeedback('retry');
                        void zopaAudio.playWord(huntTarget.word, accent, 0.65);
                        zopaBus.emitEvent('answer_incorrect', { activity: 'sound_hunt' });
                      }
                    }}
                    className={`zopa-btn-press flex min-h-[200px] flex-col items-center justify-center gap-3 rounded-3xl border-2 p-4 ${FOCUS_RING} ${
                      huntFeedback === 'correct' && ch.word === huntTarget.word
                        ? 'border-emerald-500 bg-emerald-50'
                        : 'border-slate-200 bg-slate-50/70 hover:border-teal-400 dark:border-slate-700 dark:bg-slate-800/50'
                    }`}
                  >
                    <SemanticVocabVisual
                      word={ch.word}
                      svgAsset={ch.svg_asset}
                      inlineSvg={ch.inline_svg}
                      className="h-28 w-28"
                    />
                    <span className="text-base font-extrabold text-slate-900 dark:text-white">{ch.word}</span>
                    <span className="text-xs text-slate-500">{ch.meaning_vi}</span>
                  </button>
                ))}
              </div>

              {huntFeedback === 'correct' && (
                <div className="flex items-center justify-between rounded-2xl bg-emerald-50 p-4 text-sm font-bold text-emerald-800">
                  <span>Tuyệt vời! Bé đã chọn đúng "{huntTarget.word}".</span>
                  <button
                    type="button"
                    onClick={() => {
                      const next = huntIdx + 1;
                      setHuntIdx(next);
                      setHuntFeedback('idle');
                      const nw = huntPool[next % huntPool.length]?.word;
                      if (nw) void zopaAudio.playWord(nw, accent, 0.65);
                    }}
                    className={`rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white ${FOCUS_RING}`}
                  >
                    Hình tiếp theo →
                  </button>
                </div>
              )}
            </section>
          )}

          {activePlaygroundMode === 'xylophone' && (
            <section className="surface-paper mx-auto max-w-4xl space-y-5 rounded-3xl p-6 shadow-sm">
              <div>
                <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                  Đàn gỗ Xylophone 8 nốt nhạc (WebAudio Thực thụ)
                </h2>
                <p className="text-xs text-slate-500">
                  Chạm vào từng thanh màu để tạo giai điệu Do–Re–Mi–Fa–Sol–La–Si–Do cùng Zopa!
                </p>
              </div>
              <div className="grid grid-cols-4 gap-3 sm:grid-cols-8">
                {XYLOPHONE_KEYS.map((k, idx) => (
                  <button
                    key={k.note}
                    type="button"
                    onClick={() => {
                      melodyPlayer.playSingleNote(k.note, 0.55);
                      zopaBus.emitEvent('music_listen', { note: k.note });
                    }}
                    style={{ minHeight: `${180 - idx * 8}px` }}
                    className={`zopa-btn-press flex flex-col items-center justify-end rounded-2xl p-3 font-extrabold shadow-md ${k.color} ${FOCUS_RING}`}
                  >
                    <span className="text-sm">{k.label}</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          {activePlaygroundMode === 'catalog' && (
            <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {activitiesList.map((act) => (
                <HoverLift key={act.slug} className="rounded-3xl">
                  <div className="surface-paper flex h-full flex-col justify-between gap-3 rounded-3xl p-5 shadow-sm">
                    <div className="flex items-start gap-3">
                      <img
                        src={act.cover_svg}
                        alt={act.title_en}
                        className="h-14 w-16 shrink-0 rounded-xl bg-amber-50 object-contain p-1"
                      />
                      <div>
                        <span className="rounded-full bg-teal-500/15 px-2.5 py-0.5 text-[10px] font-extrabold text-teal-800 dark:text-teal-300">
                          {act.age_band} tuổi
                        </span>
                        <h3 className="mt-1 text-sm font-extrabold text-slate-900 dark:text-white">
                          {act.title_vi}
                        </h3>
                        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{act.desc_vi}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        zopaBus.emitEvent('discovering', { activity: act.slug });
                        if (act.target_tab === 'phonics' || act.target_tab === 'tracing' || act.target_tab === 'stories' || act.target_tab === 'songs') {
                          setActiveTab(act.target_tab as PreschoolTab);
                        } else if (act.target_tab === 'cvc_counting') {
                          setActiveTab('cvc_drills');
                          setDrillSubTab(act.activity_type === 'counting_stars' ? 'counting' : 'cvc');
                        } else if (act.activity_type === 'memory_safari') {
                          setActivePlaygroundMode('phonics_cards');
                        } else if (act.activity_type === 'rhythm_xylophone') {
                          setActivePlaygroundMode('xylophone');
                        } else {
                          if (typeof act.config?.theme === 'string') {
                            setSelectedThemeSlug(act.config.theme);
                          }
                          setActivePlaygroundMode('sound_hunt');
                        }
                      }}
                      className={`min-h-[44px] w-full rounded-xl bg-teal-600 px-4 text-xs font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                    >
                      Chơi ngay →
                    </button>
                  </div>
                </HoverLift>
              ))}
            </section>
          )}
        </div>
      )}

      {/* ================================================================== */}
      {/* TAB 8: VERIFIED REAL WILDLIFE & ENVIRONMENTAL MEDIA                */}
      {/* ================================================================== */}
      {!loading && activeTab === 'real_media' && (
        <RealMediaExplorer variant="preschool" />
      )}
    </div>
  );
};

export default PreschoolWorldPage;
