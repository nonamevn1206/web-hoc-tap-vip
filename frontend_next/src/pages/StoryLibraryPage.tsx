import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlignJustify,
  Bookmark,
  BookmarkPlus,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Columns2,
  Film,
  Headphones,
  Languages,
  Loader2,
  Maximize2,
  Minimize2,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  Plus,
  ScrollText,
  Search,
  Sparkles,
  Square,
  StickyNote,
  Trash2,
  Type,
  Volume2,
  X,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { subscribeAudioState, zopaAudio, type AudioPlaybackState } from '../lib/audio';
import { ReadingScrollBar, usePrefersReducedMotion, ZOPA_MOTION_TOKENS } from '../lib/motion';
import { loadStaticStoriesCatalog } from '../lib/staticCatalog';
import { GlassBottomSheet, GlassChip, GlassSurface, useSwipeNavigation } from '../components/glass';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';

interface StoryVocabHighlight {
  word: string;
  ipa?: string;
  pos?: string;
  meaning_vi?: string;
}

interface StoryChapter {
  chapter?: number;
  title?: string;
  scene_svg?: string;
  artwork_url?: string;
  en?: string;
  vi?: string;
  edition?: string;
  vocab_highlights?: StoryVocabHighlight[];
  quiz?: {
    question_vi?: string;
    options?: string[];
    answer_idx?: number;
    explanation_vi?: string;
  };
}

interface StorySummary {
  id: number;
  slug: string;
  title: string;
  title_vi?: string;
  cefr: string;
  category?: string;
  cover_emoji?: string;
  summary_vi?: string;
  word_count?: number;
  chapter_count?: number;
  artwork_url?: string;
  verified_v5?: boolean;
}

interface StoryDetail extends StorySummary {
  chapters: StoryChapter[];
}

interface DictionarySense {
  pos?: string;
  ipa_uk?: string;
  ipa_us?: string;
  meaning_vi?: string;
  meaning_en?: string;
  example?: string;
}

interface LookupWordInfo {
  word: string;
  ipa?: string;
  ipa_uk?: string;
  ipa_us?: string;
  pos?: string;
  pos_list?: string[];
  cefr?: string;
  meaning_vi?: string;
  meaning_en?: string;
  definition_en?: string;
  example?: string;
  senses?: DictionarySense[];
  collocations?: string[];
  in_srs?: number;
}

interface StoryBookmark {
  storyId: number;
  storyTitle: string;
  chapterIdx: number;
  chapterTitle: string;
  pageIdx: number;
  savedAt: string;
}

type ReadingWidth = '60ch' | '70ch' | '82ch';
type ReadingFontSize = 'S' | 'M' | 'L' | 'XL';
type ReadingTheme = 'light' | 'sepia' | 'dark';
type ReadingLayoutMode = 'page' | 'scroll';
type StoryStageMode = 'read' | 'listen' | 'watch';
type LibraryShelfTab = 'all' | 'novels' | 'multichapter' | 'illustrated' | 'saved';
type StorySortOrder = 'default' | 'words_desc' | 'words_asc' | 'title_asc';
type WordMasteryLevel = 1 | 2 | 3 | 4 | 'known';

interface VerifiedStoryVideo {
  youtube_id: string;
  title: string;
  channel: string;
  kind: string;
}

const VERIFIED_STORY_VIDEOS: Record<string, VerifiedStoryVideo> = {
  'pg-11-alice-s-adventures-in-wonderland': {
    youtube_id: 'xIS2JcvekeQ',
    title: 'Learn English with Alice in Wonderland',
    channel: 'Learn English With TV Series',
    kind: 'Adapted Video Lesson',
  },
  'pg-1661-the-adventures-of-sherlock-holmes': {
    youtube_id: 'cQHkFnBZQhM',
    title: 'Learn English with Young Sherlock',
    channel: 'Learn English With TV Series',
    kind: 'Adapted Video Lesson',
  },
  'pg-16-peter-pan': {
    youtube_id: 'TjpZj6GK3L4',
    title: 'Peter Pan Story in English',
    channel: 'Fairy Tales and Stories for Kids',
    kind: 'Animated Read-Aloud',
  },
  'pg-55-the-wonderful-wizard-of-oz': {
    youtube_id: 'v4EzVo1poUs',
    title: 'The Wonderful Wizard of Oz Story in English',
    channel: 'Fairy Tales and Stories for Kids',
    kind: 'Animated Read-Aloud',
  },
  'pg-46-a-christmas-carol': {
    youtube_id: 'KEIhYN_70EI',
    title: 'A Christmas Carol Story in English',
    channel: 'Fairy Tales and Stories for Kids',
    kind: 'Animated Read-Aloud',
  },
  'pg-120-treasure-island': {
    youtube_id: 'XUSFe5g2lW4',
    title: 'The Treasure Island Story in English',
    channel: 'Story Time',
    kind: 'Animated Read-Aloud',
  },
  'pg-11339-aesop-s-fables-jones-translation': {
    youtube_id: 'BF3bXji-J7I',
    title: "Aesop's Fables: The Fox and the Crow (UK English)",
    channel: 'The Fable Cottage',
    kind: 'Illustrated Read-Aloud',
  },
  'pg-2591-grimms-fairy-tales': {
    youtube_id: 'LDMWJCrDVMI',
    title: "Little Red Riding Hood (Grimms' Fairy Tales)",
    channel: 'Gigglebox',
    kind: 'Animated Read-Aloud',
  },
  'pg-1597-hans-christian-andersen-s-fairy-tales': {
    youtube_id: 'X4o5_8cEAHs',
    title: 'The Ugly Duckling (Hans Christian Andersen)',
    channel: 'Gigglebox',
    kind: 'Animated Read-Aloud',
  },
  'pg-902-the-happy-prince-and-other-tales': {
    youtube_id: '8_--YApHF10',
    title: 'The Happy Prince by Oscar Wilde (Audiobook)',
    channel: 'Classic Audiobooks with Ellie',
    kind: 'Read-Aloud Audiobook Video',
  },
};

const FONT_SIZE_CLASSES: Record<ReadingFontSize, string> = {
  S: 'text-[16px] leading-[1.8]',
  M: 'text-[18px] leading-[1.88]',
  L: 'text-[20px] leading-[1.92]',
  XL: 'text-[22px] leading-[1.95]',
};

const WIDTH_CLASSES: Record<ReadingWidth, string> = {
  '60ch': 'max-w-[60ch]',
  '70ch': 'max-w-[70ch]',
  '82ch': 'max-w-[82ch]',
};

const PAPER_THEME_STYLES: Record<
  ReadingTheme,
  { style: React.CSSProperties; text: string; muted: string; border: string }
> = {
  light: {
    style: { backgroundColor: 'var(--surface-paper, #FFFFFF)', backdropFilter: 'none' },
    text: 'text-[#202C49] dark:text-slate-100',
    muted: 'text-slate-500 dark:text-slate-400',
    border: 'border-slate-200 dark:border-slate-700/70',
  },
  sepia: {
    style: { backgroundColor: '#FBF5E9', backdropFilter: 'none' },
    text: 'text-[#3B2F22]',
    muted: 'text-[#7B6752]',
    border: 'border-[#E6D7BE]',
  },
  dark: {
    style: { backgroundColor: '#131C31', backdropFilter: 'none' },
    text: 'text-slate-100',
    muted: 'text-slate-400',
    border: 'border-slate-700/80',
  },
};

function resolveThemeSlug(slug: string, category = ''): string {
  const s = slug.toLowerCase();
  if (s.includes('walden')) return 'walden';
  if (s.includes('sherlock') || s.includes('scarlet') || s.includes('baskerville') || s.includes('sign-of-the-four')) {
    return 'sherlock';
  }
  if (s.includes('alice') || s.includes('looking-glass')) return 'alice';
  if (s.includes('anne-of-green')) return 'anne';
  if (s.includes('treasure-island')) return 'treasure';
  if (s.includes('twenty-thousand') || s.includes('centre-of-the-earth')) return 'nautilus';
  if (s.includes('wizard-of-oz')) return 'oz';
  if (s.includes('peter-pan')) return 'peterpan';
  if (s.includes('jungle-book') || s.includes('call-of-the-wild') || s.includes('white-fang')) return 'jungle';
  if (s.includes('christmas-carol')) return 'christmas';
  if (s.includes('time-machine') || s.includes('invisible-man') || s.includes('war-of-the-worlds') || s.includes('space-and-time')) {
    return 'timemachine';
  }
  if (s.includes('dracula') || s.includes('frankenstein') || s.includes('dorian') || s.includes('jekyll') || s.includes('poe') || s.includes('screw')) {
    return 'gothic';
  }
  if (
    s.includes('pride') ||
    s.includes('emma') ||
    s.includes('jane-eyre') ||
    s.includes('wuthering') ||
    s.includes('little-women') ||
    s.includes('secret-garden') ||
    s.includes('great-expectations') ||
    s.includes('yellow-wallpaper')
  ) {
    return 'austen';
  }
  if (s.includes('meditations') || s.includes('republic') || s.includes('leviathan') || s.includes('leaves-of-grass')) {
    return 'philosophy';
  }
  if (s.includes('eighty-days') || s.includes('robinson') || s.includes('gulliver')) return 'aroundworld';
  if (s.includes('preschool')) return 'preschool';
  if (s.includes('a1-story') || category.toLowerCase().includes('a1')) return 'a1';
  if (s.includes('a2-story')) return 'a2';
  return 'fables';
}

function resolveEditorialRasterArt(story: StorySummary): string | null {
  const slug = String(story.slug || '').toLowerCase();
  const title = String(story.title || '').toLowerCase();
  const cat = String(story.category || '').toLowerCase();

  // Brand-new visually verified AI editorial covers
  if (
    slug.includes('urban-rooftop-greenhouse') ||
    slug.includes('secret-garden') ||
    slug.includes('a1-story-06') ||
    slug.includes('mosses-from-an-old-manse') ||
    slug.includes('wind-in-the-willows') ||
    title.includes('glass garden') ||
    title.includes('secret garden')
  ) {
    return '/assets/story-covers/glass_garden_cover.jpg';
  }
  if (
    slug.includes('sherlock') ||
    slug.includes('study-in-scarlet') ||
    slug.includes('baskerville') ||
    slug.includes('sign-of-the-four') ||
    slug.includes('jekyll') ||
    slug.includes('turn-of-the-screw') ||
    slug.includes('edgar-allan-poe') ||
    slug.includes('dracula') ||
    slug.includes('frankenstein') ||
    title.includes('sherlock')
  ) {
    return '/assets/story-covers/sherlock_cover.jpg';
  }
  if (
    slug.includes('alice') ||
    slug.includes('looking-glass') ||
    slug.includes('wizard-of-oz') ||
    slug.includes('peter-pan') ||
    slug.includes('happy-prince') ||
    slug.includes('andersen') ||
    slug.includes('grimm') ||
    slug.includes('just-so-stories') ||
    slug.includes('aesop') ||
    title.includes('wonderland')
  ) {
    return '/assets/story-covers/alice_wonderland_cover.jpg';
  }
  if (
    slug.includes('treasure-island') ||
    slug.includes('robinson-crusoe') ||
    slug.includes('gulliver') ||
    slug.includes('eighty-days') ||
    slug.includes('twenty-thousand-leagues') ||
    slug.includes('centre-of-the-earth') ||
    slug.includes('huckleberry') ||
    slug.includes('tom-sawyer') ||
    title.includes('treasure island')
  ) {
    return '/assets/story-covers/treasure_island_cover.jpg';
  }
  if (
    slug.includes('anne-of-green') ||
    slug.includes('little-women') ||
    slug.includes('emma') ||
    slug.includes('pride-and-prejudice') ||
    slug.includes('jane-eyre') ||
    slug.includes('wuthering-heights') ||
    slug.includes('great-expectations') ||
    slug.includes('tales-of-space-and-time') ||
    title.includes('anne of green gables')
  ) {
    return '/assets/story-covers/anne_green_gables_cover.jpg';
  }
  if (
    slug.includes('community-library') ||
    slug.includes('civic-architecture') ||
    slug.includes('silent-maps') ||
    slug.includes('a1-story-01') ||
    slug.includes('meditations') ||
    slug.includes('republic') ||
    slug.includes('leviathan') ||
    slug.includes('leaves-of-grass') ||
    slug.includes('gift-of-the-magi') ||
    slug.includes('dorian-gray') ||
    slug.includes('yellow-wallpaper') ||
    title.includes('library')
  ) {
    return '/assets/story-covers/starlight_library_cover.jpg';
  }
  if (
    slug.startsWith('preschool-') ||
    cat === 'preschool' ||
    slug.includes('jungle-book') ||
    slug.includes('call-of-the-wild') ||
    slug.includes('white-fang')
  ) {
    return '/assets/v5-preschool/preschool_meadow_friends.jpg';
  }

  // Verified v53 editorial raster artwork
  if (slug.includes('walden')) return '/assets/v53-art/story_walden.jpg';
  if (slug.includes('willow') || slug.includes('christmas-carol') || slug.includes('lantern-boats')) {
    return '/assets/v53-art/story_willow_lantern.jpg';
  }
  if (slug.includes('bamboo-kite') || slug.includes('pollinators') || slug.includes('a1-story-02') || slug.includes('a1-story-05')) {
    return '/assets/v53-art/story_bamboo_kite.jpg';
  }
  if (slug.includes('bookshop') || slug.includes('violin-restorer') || slug.includes('a1-story-03') || slug.includes('a1-story-04') || slug.includes('bicycle-shop')) {
    return '/assets/v53-art/story_rainy_bookshop.jpg';
  }
  if (slug.includes('harbor-compass') || slug.includes('lighthouse-cat')) {
    return '/assets/v53-art/story_harbor_compass.jpg';
  }
  if (slug.includes('clocktower') || slug.includes('clockmaker') || slug.includes('time-machine') || slug.includes('invisible-man') || slug.includes('war-of-the-worlds')) {
    return '/assets/v53-art/story_clocktower.jpg';
  }
  if (slug.includes('observatory') || slug.includes('night-train') || slug.includes('kyoto-postcard')) {
    return '/assets/v53-art/story_observatory.jpg';
  }

  return null;
}

function resolveStoryFallbackSvg(story: StorySummary): string {
  const slug = String(story.slug || '').toLowerCase();
  const theme = resolveThemeSlug(slug, story.category || '');
  return `/assets/story-covers/${theme}_cover.svg`;
}

function resolveStoryCover(story: StorySummary): string {
  const editorial = resolveEditorialRasterArt(story);
  if (editorial) return editorial;
  const slug = String(story.slug || '').toLowerCase();
  if (story.artwork_url && /\.(jpg|jpeg|png|webp|svg)$/i.test(story.artwork_url)) {
    const isClock = slug.includes('clock') || slug.includes('time-machine');
    if (isClock || !story.artwork_url.toLowerCase().includes('clock')) {
      return story.artwork_url;
    }
  }
  return resolveStoryFallbackSvg(story);
}

const CHAPTER_RASTER_CYCLE: string[] = [
  '/assets/story-covers/starlight_library_cover.jpg',
  '/assets/v53-art/story_observatory.jpg',
  '/assets/v53-art/story_harbor_compass.jpg',
  '/assets/v53-art/story_rainy_bookshop.jpg',
  '/assets/v53-art/story_willow_lantern.jpg',
  '/assets/v53-art/story_clocktower.jpg',
];

function resolveChapterArtwork(story: StorySummary, chapter?: StoryChapter): string {
  const chNum = Math.max(1, Number(chapter?.chapter || 1));
  const chArt = chapter?.artwork_url || chapter?.scene_svg;
  // Prefer high-resolution raster artwork if chapter already specifies a raster image
  if (chArt && /\.(jpg|jpeg|png|webp)$/i.test(chArt)) {
    return chArt;
  }
  const editorial = resolveEditorialRasterArt(story);
  if (editorial) {
    if (chNum === 1) return editorial;
    const slug = String(story.slug || '').toLowerCase();
    if (slug.includes('sherlock') || slug.includes('mystery') || slug.includes('dracula')) {
      return chNum % 2 === 1 ? editorial : '/assets/v53-art/story_clocktower.jpg';
    }
    if (slug.includes('treasure') || slug.includes('crusoe') || slug.includes('eighty-days') || slug.includes('leagues')) {
      return chNum % 2 === 1 ? editorial : '/assets/v53-art/story_harbor_compass.jpg';
    }
    if (slug.includes('alice') || slug.includes('oz') || slug.includes('peter-pan')) {
      return chNum % 2 === 1 ? editorial : '/assets/v53-art/story_willow_lantern.jpg';
    }
    if (slug.includes('anne') || slug.includes('garden') || slug.includes('little-women')) {
      return chNum % 2 === 1 ? editorial : '/assets/story-covers/glass_garden_cover.jpg';
    }
    return chNum % 2 === 1 ? editorial : CHAPTER_RASTER_CYCLE[(chNum - 1) % CHAPTER_RASTER_CYCLE.length];
  }
  const slug = String(story.slug || '').toLowerCase();
  const isClock = slug.includes('clock') || slug.includes('time-machine');
  if (chArt && /\.(jpg|jpeg|png|webp|svg)$/i.test(chArt)) {
    if (isClock || !chArt.toLowerCase().includes('clock')) return chArt;
  }
  const theme = resolveThemeSlug(slug, story.category || '');
  return `/assets/story-covers/${theme}_scene_${((chNum - 1) % 3) + 1}.svg`;
}

function handleStoryImgError(
  e: React.SyntheticEvent<HTMLImageElement>,
  primaryFallback: string
): void {
  const img = e.currentTarget;
  const step = img.dataset.fallbackStep || '0';
  if (step === '0') {
    img.dataset.fallbackStep = '1';
    if (img.src !== primaryFallback) {
      img.src = primaryFallback;
      return;
    }
  }
  if (step !== '2') {
    img.dataset.fallbackStep = '2';
    img.src = '/assets/story-covers/starlight_library_cover.jpg';
  }
}

function resolveEditionBadge(story: StorySummary, chapter?: StoryChapter): 'Original' | 'Adapted' | 'Abridged' {
  if (chapter?.edition === 'Original' || chapter?.edition === 'Adapted' || chapter?.edition === 'Abridged') {
    return chapter.edition;
  }
  const slug = String(story.slug || '').toLowerCase();
  const wc = Number(story.word_count || 0);
  if (story.verified_v5 || slug.startsWith('preschool-') || slug.startsWith('a1-story-') || slug.startsWith('a2-story-')) {
    return 'Original';
  }
  if (wc >= 13000 || slug.includes('christmas-carol') || slug.includes('call-of-the-wild') || slug.includes('yellow-wallpaper')) {
    return 'Original';
  }
  if (story.cefr === 'B1') return 'Adapted';
  return 'Abridged';
}

function cleanStoryText(raw: string): string {
  return String(raw || '')
    .replace(/\bPage\s+[A-Za-z0-9\s,'\-]{2,45}\s+\d+\b/gi, ' ')
    .replace(/Project Gutenberg(?:'s)?[^\n]{0,120}/gi, ' ')
    .replace(/\*\*\*\s*(?:START|END)\s+OF[^\n]*/gi, ' ')
    .replace(/^\s*\|+/gm, '')
    .trim();
}

function readShelfFromHash(): LibraryShelfTab | null {
  if (typeof window === 'undefined') return null;
  const qPart = (window.location.hash || '').split('?')[1] || '';
  if (!qPart) return null;
  const params = new URLSearchParams(qPart);
  const cat = (params.get('cat') || '').toLowerCase();
  if (cat === 'illustrated') return 'illustrated';
  if (cat === 'books' || cat === 'novels') return 'novels';
  if (cat === 'multichapter') return 'multichapter';
  if (cat === 'saved') return 'saved';
  return null;
}

export const StoryLibraryPage: React.FC = () => {
  const reducedMotion = usePrefersReducedMotion();

  const [stories, setStories] = useState<StorySummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [tab, setTab] = useState<LibraryShelfTab>(() => readShelfFromHash() || 'all');
  const [sortOrder, setSortOrder] = useState<StorySortOrder>('default');
  const [filterSheetOpen, setFilterSheetOpen] = useState(false);
  const [cefr, setCefr] = useState('');
  const [category, setCategory] = useState('');
  const [query, setQuery] = useState('');

  const chapterSwipeHandlers = useSwipeNavigation({
    onSwipeLeft: () => {
      if (!activeStory) return;
      const total = activeStory.chapters?.length || 1;
      setChapterIdx((c) => Math.min(total - 1, c + 1));
      setPageIdx(0);
    },
    onSwipeRight: () => {
      if (!activeStory) return;
      setChapterIdx((c) => Math.max(0, c - 1));
      setPageIdx(0);
    },
  });

  const [savedIds, setSavedIds] = useState<number[]>(() => {
    try {
      const raw = localStorage.getItem('zopa_next_saved_stories');
      return raw ? (JSON.parse(raw) as number[]) : [];
    } catch {
      return [];
    }
  });

  const [bookmarks, setBookmarks] = useState<StoryBookmark[]>(() => {
    try {
      const raw = localStorage.getItem('zopa_story_bookmarks_v1');
      return raw ? (JSON.parse(raw) as StoryBookmark[]) : [];
    } catch {
      return [];
    }
  });

  const [activeStory, setActiveStory] = useState<StoryDetail | null>(null);
  const [openingId, setOpeningId] = useState<number | null>(null);
  const [chapterIdx, setChapterIdx] = useState(0);
  const [pageIdx, setPageIdx] = useState(0);
  const [pageTurnDir, setPageTurnDir] = useState<1 | -1>(1);
  const [layoutMode, setLayoutMode] = useState<ReadingLayoutMode>('page');
  const [storyStageMode, setStoryStageMode] = useState<StoryStageMode>('read');
  const [narrationSpeed, setNarrationSpeed] = useState<number>(1.0);
  const [audioState, setAudioState] = useState<AudioPlaybackState>(() => zopaAudio.getState());
  const [storyNotes, setStoryNotes] = useState<Record<string, string>>(() => {
    try {
      const raw = localStorage.getItem('zopa_story_notes_v1');
      return raw ? (JSON.parse(raw) as Record<string, string>) : {};
    } catch {
      return {};
    }
  });
  const [storyNoteDraft, setStoryNoteDraft] = useState('');
  const [fullscreen, setFullscreen] = useState(false);
  const [sidePanelOpen, setSidePanelOpen] = useState(true);

  const [showVi, setShowVi] = useState(true);
  const [sentenceView, setSentenceView] = useState(false);
  const [sentenceCursor, setSentenceCursor] = useState(0);
  const [accent, setAccent] = useState<PreferredAccent>('UK');
  const [activeSentIdx, setActiveSentIdx] = useState<number>(-1);
  const [isNarrating, setIsNarrating] = useState(false);

  const [showAaMenu, setShowAaMenu] = useState(false);
  const [readingWidth, setReadingWidth] = useState<ReadingWidth>(() => {
    try {
      const v = localStorage.getItem('zopa_reader_width') as ReadingWidth | null;
      return v === '60ch' || v === '70ch' || v === '82ch' ? v : '70ch';
    } catch {
      return '70ch';
    }
  });
  const [fontSize, setFontSize] = useState<ReadingFontSize>(() => {
    try {
      const v = localStorage.getItem('zopa_reader_fontsize') as ReadingFontSize | null;
      return v === 'S' || v === 'M' || v === 'L' || v === 'XL' ? v : 'M';
    } catch {
      return 'M';
    }
  });
  const [readingTheme, setReadingTheme] = useState<ReadingTheme>(() => {
    try {
      const v = localStorage.getItem('zopa_reader_theme') as ReadingTheme | null;
      return v === 'light' || v === 'sepia' || v === 'dark' ? v : 'light';
    } catch {
      return 'light';
    }
  });

  const [lookupWord, setLookupWord] = useState<LookupWordInfo | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupContext, setLookupContext] = useState('');
  const [popoverAnchor, setPopoverAnchor] = useState<{ top: number; left: number } | null>(null);
  const [wordMasteryMap, setWordMasteryMap] = useState<Record<string, WordMasteryLevel>>(() => {
    try {
      const raw = localStorage.getItem('zopa_lingq_word_mastery');
      return raw ? (JSON.parse(raw) as Record<string, WordMasteryLevel>) : {};
    } catch {
      return {};
    }
  });
  const [savingNote, setSavingNote] = useState(false);
  const [savingSrs, setSavingSrs] = useState(false);

  const [quizChoice, setQuizChoice] = useState<string | null>(null);
  const [xpToast, setXpToast] = useState<string | null>(null);

  const narratingRef = useRef(false);
  const readerScrollRef = useRef<HTMLDivElement | null>(null);

  const showToastMsg = useCallback((msg: string) => {
    setXpToast(msg);
    window.setTimeout(() => setXpToast((prev) => (prev === msg ? null : prev)), 3500);
  }, []);

  const stopNarration = useCallback(() => {
    narratingRef.current = false;
    setIsNarrating(false);
    setActiveSentIdx(-1);
    zopaBus.setAudioPlaying(false);
    zopaAudio.stopAll();
  }, []);

  // Zopa context + external audio stopper registration + hash query listener
  useEffect(() => {
    zopaBus.setModuleContext('stories');
    const unsubAudio = subscribeAudioState((st) => setAudioState(st));
    const unreg = zopaAudio.registerExternalStopper('story-library', () => {
      narratingRef.current = false;
      setIsNarrating(false);
      setActiveSentIdx(-1);
      zopaBus.setAudioPlaying(false);
    });
    const onHash = () => {
      const nextShelf = readShelfFromHash();
      if (nextShelf) setTab(nextShelf);
    };
    window.addEventListener('hashchange', onHash);
    return () => {
      unsubAudio();
      unreg();
      window.removeEventListener('hashchange', onHash);
      narratingRef.current = false;
      zopaBus.setAudioPlaying(false);
      zopaAudio.stopAll();
    };
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem('zopa_reader_width', readingWidth);
      localStorage.setItem('zopa_reader_fontsize', fontSize);
      localStorage.setItem('zopa_reader_theme', readingTheme);
    } catch {
      // ignore
    }
  }, [readingWidth, fontSize, readingTheme]);

  const setWordMastery = useCallback((word: string, level: WordMasteryLevel | null) => {
    const key = word.trim().toLowerCase();
    if (!key) return;
    setWordMasteryMap((prev) => {
      const next = { ...prev };
      if (level === null) delete next[key];
      else next[key] = level;
      try {
        localStorage.setItem('zopa_lingq_word_mastery', JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  // Load all stories across paginated backend pages with instant local snapshot seed
  const loadStories = useCallback(async () => {
    setError(null);
    let liveLoaded = false;
    let staticHydrated = false;
    const cefrUpper = cefr.trim().toUpperCase();
    const catLower = category.trim().toLowerCase();
    const qLower = query.trim().toLowerCase();

    void loadStaticStoriesCatalog().then((catalog) => {
      if (liveLoaded || !catalog.length) return;
      const filtered = catalog.filter((s) => {
        if (cefrUpper && String(s.cefr || '').toUpperCase() !== cefrUpper) return false;
        if (catLower && !String(s.category || '').toLowerCase().includes(catLower)) return false;
        if (qLower && !`${s.title || ''} ${s.title_vi || ''} ${s.summary_vi || ''}`.toLowerCase().includes(qLower)) {
          return false;
        }
        return true;
      });
      staticHydrated = true;
      setStories(filtered);
      setLoading(false);
    });

    try {
      const baseParams = new URLSearchParams({ limit: '100', page: '1' });
      if (cefr) baseParams.set('cefr', cefr);
      if (category) baseParams.set('category', category);
      if (query.trim()) baseParams.set('q', query.trim());

      const first = await apiGet<{
        stories?: StorySummary[];
        items?: StorySummary[];
        total_pages?: number;
      }>(`/api/immersion/stories?${baseParams.toString()}`);
      const pageOne = [...(first.stories || first.items || [])];
      liveLoaded = true;
      setStories(pageOne);
      setLoading(false);

      const pages = Math.max(1, Number(first.total_pages || 1));
      if (pages > 1) {
        const restPromises = [];
        for (let p = 2; p <= Math.min(pages, 4); p++) {
          const nextParams = new URLSearchParams(baseParams);
          nextParams.set('page', String(p));
          restPromises.push(
            apiGet<{ stories?: StorySummary[]; items?: StorySummary[] }>(
              `/api/immersion/stories?${nextParams.toString()}`
            )
          );
        }
        const restRes = await Promise.all(restPromises);
        let merged = [...pageOne];
        restRes.forEach((r) => {
          merged = merged.concat(r.stories || r.items || []);
        });
        setStories(merged);
      }
    } catch (err) {
      if (!staticHydrated) {
        setError(err instanceof Error ? err.message : 'Không thể tải thư viện truyện.');
      }
    } finally {
      setLoading(false);
    }
  }, [cefr, category, query]);

  useEffect(() => {
    if (!query.trim()) {
      void loadStories();
      return;
    }
    const t = window.setTimeout(() => void loadStories(), 120);
    return () => window.clearTimeout(t);
  }, [loadStories, query]);

  const categories = useMemo(() => {
    const set = new Set<string>();
    stories.forEach((s) => {
      if (s.category) set.add(s.category);
    });
    return Array.from(set).sort();
  }, [stories]);

  const displayedStories = useMemo(() => {
    let list = stories;
    if (tab === 'saved') {
      list = stories.filter((s) => savedIds.includes(s.id));
    } else if (tab === 'novels') {
      list = stories.filter(
        (s) =>
          !s.verified_v5 &&
          s.category !== 'Preschool' &&
          s.category !== 'A1 Graded Readers' &&
          Number(s.word_count || 0) >= 1200
      );
    } else if (tab === 'multichapter') {
      list = stories.filter(
        (s) =>
          Number(s.chapter_count || 0) >= 3 ||
          Boolean(s.verified_v5) ||
          Number(s.word_count || 0) >= 440
      );
    } else if (tab === 'illustrated') {
      list = stories.filter(
        (s) =>
          Boolean(s.verified_v5) ||
          s.category === 'Preschool' ||
          s.category === 'A1 Graded Readers' ||
          s.category === 'A2 Short Stories' ||
          Number(s.word_count || 0) <= 1500
      );
    }

    if (sortOrder === 'words_desc') {
      return [...list].sort((a, b) => Number(b.word_count || 0) - Number(a.word_count || 0));
    }
    if (sortOrder === 'words_asc') {
      return [...list].sort((a, b) => Number(a.word_count || 0) - Number(b.word_count || 0));
    }
    if (sortOrder === 'title_asc') {
      return [...list].sort((a, b) => String(a.title || '').localeCompare(String(b.title || '')));
    }
    return list;
  }, [stories, tab, savedIds, sortOrder]);

  const toggleSaveStory = (id: number) => {
    setSavedIds((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      try {
        localStorage.setItem('zopa_next_saved_stories', JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const currentChapter = activeStory?.chapters?.[chapterIdx] || activeStory?.chapters?.[0];

  // Clean paragraph units for prose reading & narration
  const paragraphs = useMemo(() => {
    const enRaw = cleanStoryText(currentChapter?.en || activeStory?.summary_vi || '');
    const viRaw = String(currentChapter?.vi || '');
    const enBlocks = enRaw
      .split(/\n\s*\n+/)
      .map((s) => s.trim())
      .filter(Boolean);
    const viBlocks = viRaw
      .split(/\n\s*\n+/)
      .map((s) => s.trim())
      .filter(Boolean);

    // If chapter has only 1 big block (e.g. A1/Preschool), split cleanly by sentences
    if (enBlocks.length <= 1) {
      const enSents = enRaw
        .split(/\n+|(?<=[.!?])\s+(?=[A-Z"'])/)
        .map((s) => s.trim())
        .filter(Boolean);
      const viSents = viRaw
        .split(/\n+|(?<=[.!?])\s+/)
        .map((s) => s.trim())
        .filter(Boolean);
      return enSents.map((en, idx) => ({
        en,
        vi: viSents[idx] || (idx === 0 && viSents.length === 1 ? viSents[0] : ''),
      }));
    }

    return enBlocks.map((en, idx) => ({
      en,
      vi: viBlocks[idx] || (idx === 0 && viBlocks.length === 1 ? viBlocks[0] : ''),
    }));
  }, [currentChapter, activeStory]);

  // Split chapter paragraphs into balanced pages for Page-Turn animation mode
  const bookPages = useMemo(() => {
    if (!paragraphs.length) return [[]];
    const targetWordsPerPage = fontSize === 'XL' ? 180 : fontSize === 'L' ? 220 : 270;
    const pages: Array<Array<{ en: string; vi: string; globalIdx: number }>> = [];
    let cur: Array<{ en: string; vi: string; globalIdx: number }> = [];
    let wc = 0;

    paragraphs.forEach((p, idx) => {
      const pw = p.en.split(/\s+/).length;
      if (cur.length > 0 && (wc + pw > targetWordsPerPage || cur.length >= 5)) {
        pages.push(cur);
        cur = [];
        wc = 0;
      }
      cur.push({ ...p, globalIdx: idx });
      wc += pw;
    });
    if (cur.length > 0) pages.push(cur);
    return pages;
  }, [paragraphs, fontSize]);

  const safePageIdx = Math.min(pageIdx, Math.max(0, bookPages.length - 1));

  const goToPage = useCallback(
    (nextIdx: number) => {
      const clamped = Math.max(0, Math.min(bookPages.length - 1, nextIdx));
      if (clamped === safePageIdx) return;
      setPageTurnDir(clamped > safePageIdx ? 1 : -1);
      setPageIdx(clamped);
      if (readerScrollRef.current) readerScrollRef.current.scrollTop = 0;
    },
    [bookPages.length, safePageIdx]
  );

  // Escape & arrow shortcuts for reader
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (lookupWord || lookupLoading) {
          setLookupWord(null);
          setPopoverAnchor(null);
        } else if (showAaMenu) {
          setShowAaMenu(false);
        } else if (fullscreen) {
          setFullscreen(false);
        }
        return;
      }
      if (!activeStory || layoutMode !== 'page' || sentenceView) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.key === 'ArrowRight') goToPage(safePageIdx + 1);
      if (e.key === 'ArrowLeft') goToPage(safePageIdx - 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [activeStory, fullscreen, goToPage, layoutMode, lookupLoading, lookupWord, safePageIdx, sentenceView, showAaMenu]);

  const openStory = async (story: StorySummary, jumpChapter = 0, jumpPage = 0) => {
    setOpeningId(story.id);
    setError(null);
    stopNarration();
    setSentenceCursor(0);
    setQuizChoice(null);
    setLookupWord(null);
    setPopoverAnchor(null);
    try {
      const res = await apiGet<{ story: StoryDetail }>(`/api/immersion/stories/${story.id}`);
      setActiveStory(res.story);
      setStoryStageMode('read');
      setStoryNoteDraft(storyNotes[String(res.story.id)] || '');
      setChapterIdx(jumpChapter);
      setPageIdx(jumpPage);
      zopaBus.emitEvent('story_read', { storyId: story.id, title: story.title });
      void apiPost('/api/companion/event', {
        event_type: 'story_read',
        meta: { story_id: story.id, title: story.title },
      }).catch(() => {});
      window.scrollTo({ top: 0, behavior: reducedMotion ? 'auto' : 'smooth' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể mở nội dung truyện.');
    } finally {
      setOpeningId(null);
    }
  };

  const handleToggleBookmark = () => {
    if (!activeStory) return;
    const exists = bookmarks.some(
      (b) => b.storyId === activeStory.id && b.chapterIdx === chapterIdx && b.pageIdx === safePageIdx
    );
    let next: StoryBookmark[];
    if (exists) {
      next = bookmarks.filter(
        (b) => !(b.storyId === activeStory.id && b.chapterIdx === chapterIdx && b.pageIdx === safePageIdx)
      );
      showToastMsg('Đã xóa dấu trang này.');
    } else {
      const bm: StoryBookmark = {
        storyId: activeStory.id,
        storyTitle: activeStory.title,
        chapterIdx,
        chapterTitle: currentChapter?.title || `Chương ${chapterIdx + 1}`,
        pageIdx: safePageIdx,
        savedAt: new Date().toLocaleDateString('vi-VN'),
      };
      next = [bm, ...bookmarks.filter((b) => b.storyId !== activeStory.id || b.chapterIdx !== chapterIdx)].slice(0, 24);
      showToastMsg(`Đã đánh dấu Chương ${chapterIdx + 1} · Trang ${safePageIdx + 1}!`);
    }
    setBookmarks(next);
    try {
      localStorage.setItem('zopa_story_bookmarks_v1', JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const quizData = useMemo(() => {
    if (!currentChapter) return null;
    if (currentChapter.quiz && Array.isArray(currentChapter.quiz.options) && currentChapter.quiz.options.length >= 2) {
      const ansIdx = Number(currentChapter.quiz.answer_idx || 0);
      return {
        prompt: currentChapter.quiz.question_vi || 'Câu hỏi đọc hiểu chương này:',
        options: currentChapter.quiz.options.slice(0, 3).map((text, idx) => ({
          text: String(text),
          ok: idx === ansIdx,
        })),
        explanation: currentChapter.quiz.explanation_vi || 'Chính xác! Tiếp tục phát huy nhé.',
      };
    }
    const firstEn = paragraphs[0]?.en || '';
    const words = firstEn.match(/[A-Za-z]{5,}/g) || [];
    const targetWord = words[0] || 'journey';
    const distractors = ['harbor', 'compass', 'library', 'meadow', 'lantern']
      .filter((w) => w.toLowerCase() !== targetWord.toLowerCase())
      .slice(0, 2);
    const opts = [
      { text: targetWord, ok: true },
      { text: distractors[0], ok: false },
      { text: distractors[1], ok: false },
    ].sort((a, b) => a.text.localeCompare(b.text));
    return {
      prompt: 'Từ khóa xuất hiện trong phần mở đầu của đoạn truyện trên là:',
      options: opts,
      explanation: `Chính xác! Từ "${targetWord}" xuất hiện ngay trong phần mở đầu chương truyện.`,
    };
  }, [currentChapter, paragraphs]);

  const playNarrationFrom = async (startIdx: number) => {
    if (!paragraphs.length) return;
    narratingRef.current = true;
    setIsNarrating(true);
    zopaBus.setAudioPlaying(true);

    const playStep = async (idx: number) => {
      if (!narratingRef.current || idx >= paragraphs.length) {
        narratingRef.current = false;
        setIsNarrating(false);
        setActiveSentIdx(-1);
        zopaBus.setAudioPlaying(false);
        return;
      }
      setActiveSentIdx(idx);
      setSentenceCursor(idx);
      const text = paragraphs[idx].en.slice(0, 760);
      const deltaPct = Math.round((narrationSpeed - 1.0) * 100);
      const rateParam = `${deltaPct >= 0 ? '+' : ''}${Math.max(-40, Math.min(40, deltaPct))}%`;
      const url = `/api/audio/tts?text=${encodeURIComponent(text)}&accent=${accent}&rate=${encodeURIComponent(rateParam)}`;
      await zopaAudio.playUrl(url, {
        onEnd: () => {
          if (narratingRef.current) {
            void playStep(idx + 1);
          }
        },
        onError: () => {
          narratingRef.current = false;
          setIsNarrating(false);
          zopaBus.setAudioPlaying(false);
        },
      });
    };

    await playStep(Math.max(0, startIdx));
  };

  // Raycast-style Dictionary Popover via /api/dictionary/word/{word} (with /api/vocab/lookup fallback)
  const handleWordLookup = async (
    rawTok: string,
    sentenceText: string,
    targetEl?: HTMLElement | null
  ) => {
    const clean = rawTok.replace(/[^A-Za-z'-]/g, '').replace(/^'+|'+$/g, '');
    if (!clean || clean.length < 2) return;
    const key = clean.toLowerCase();

    if (targetEl && typeof window !== 'undefined') {
      const rect = targetEl.getBoundingClientRect();
      const popW = 344;
      const popH = 330;
      const left = Math.min(window.innerWidth - popW - 12, Math.max(12, rect.left));
      const placeBelow = rect.bottom + popH + 16 < window.innerHeight;
      const top = placeBelow ? rect.bottom + 8 : Math.max(12, rect.top - popH - 8);
      setPopoverAnchor({ top, left });
    }

    setLookupContext(sentenceText);
    setLookupLoading(true);
    if (!wordMasteryMap[key]) setWordMastery(key, 1);
    void zopaAudio.playWord(clean, accent);

    try {
      let info: LookupWordInfo;
      try {
        info = await apiGet<LookupWordInfo>(`/api/dictionary/word/${encodeURIComponent(key)}`);
      } catch {
        info = await apiGet<LookupWordInfo>(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      }
      setLookupWord({ ...info, word: info.word || clean });
      if (info.in_srs && (!wordMasteryMap[key] || wordMasteryMap[key] === 1)) {
        setWordMastery(key, 3);
      }
    } catch {
      setLookupWord({ word: clean, meaning_vi: 'Đã phát âm từ vựng.' });
    } finally {
      setLookupLoading(false);
    }
  };

  const handleSaveToNotebook = async () => {
    if (!lookupWord) return;
    setSavingNote(true);
    try {
      const content = [
        lookupWord.ipa_uk || lookupWord.ipa ? `/${lookupWord.ipa_uk || lookupWord.ipa}/` : '',
        lookupWord.pos ? `(${lookupWord.pos})` : '',
        lookupWord.meaning_vi || lookupWord.meaning_en || lookupWord.definition_en || '',
        lookupContext ? `Ngữ cảnh: "${lookupContext.slice(0, 140)}"` : '',
      ]
        .filter(Boolean)
        .join(' — ');
      await apiPost('/api/notes', {
        word_or_title: lookupWord.word,
        content,
        tags: 'story-vocab',
      });
      const key = lookupWord.word.toLowerCase();
      if (!wordMasteryMap[key] || wordMasteryMap[key] === 1) setWordMastery(key, 2);
      showToastMsg(`Đã lưu "${lookupWord.word}" vào Sổ tay!`);
    } catch (err) {
      showToastMsg(err instanceof Error ? err.message : 'Lỗi lưu vào Sổ tay.');
    } finally {
      setSavingNote(false);
    }
  };

  const handleAddToSrs = async () => {
    if (!lookupWord) return;
    setSavingSrs(true);
    try {
      await apiPost('/api/srs/add', { word: lookupWord.word });
      setWordMastery(lookupWord.word.toLowerCase(), 3);
      setLookupWord((prev) => (prev ? { ...prev, in_srs: 1 } : null));
      showToastMsg(`Đã thêm "${lookupWord.word}" vào bộ thẻ SRS!`);
    } catch (err) {
      showToastMsg(err instanceof Error ? err.message : 'Lỗi thêm vào SRS.');
    } finally {
      setSavingSrs(false);
    }
  };

  const handleMarkChapterDone = async () => {
    try {
      await apiPost('/api/study/log', { skill: 'story_reading', minutes_spent: 5, xp_earned: 15 });
      zopaBus.emitEvent('story_read', { storyId: activeStory?.id, completed: true });
      void apiPost('/api/companion/event', {
        event_type: 'story_read',
        meta: { story_id: activeStory?.id, chapter: chapterIdx + 1, completed: true },
      }).catch(() => {});
      showToastMsg('Đã ghi nhận hoàn thành đọc chương truyện! +15 XP');
    } catch {
      showToastMsg('Đã đánh dấu đã đọc chương này!');
    }
  };

  const handleQuizAnswer = (opt: { text: string; ok: boolean }) => {
    setQuizChoice(opt.text);
    if (opt.ok) {
      zopaBus.emitEvent('answer_correct', { source: 'story_quiz' });
      void apiPost('/api/companion/event', {
        event_type: 'answer_correct',
        meta: { source: 'story_quiz', story_id: activeStory?.id },
      }).catch(() => {});
    } else {
      zopaBus.emitEvent('answer_incorrect', { source: 'story_quiz' });
    }
  };

  const renderInteractiveParagraph = (p: { en: string; vi: string }, idx: number) => {
    const isActive = idx === activeSentIdx;
    const themeStyle = PAPER_THEME_STYLES[readingTheme];
    return (
      <div
        key={idx}
        onClick={() => void playNarrationFrom(idx)}
        className={`cursor-pointer rounded-2xl px-4 py-3 transition ${
          isActive
            ? readingTheme === 'dark'
              ? 'bg-indigo-950/70 ring-1 ring-indigo-400/70'
              : 'bg-sky-50 ring-1 ring-sky-300'
            : readingTheme === 'dark'
              ? 'hover:bg-slate-800/40'
              : 'hover:bg-slate-900/[0.03]'
        }`}
      >
        <p className={`reader-editorial font-serif ${FONT_SIZE_CLASSES[fontSize]} ${themeStyle.text}`}>
          {p.en.split(/(\s+)/).map((tok, ti) => {
            if (/^\s+$/.test(tok)) return tok;
            const cleanKey = tok.replace(/[^A-Za-z'-]/g, '').toLowerCase();
            const mastery = cleanKey ? wordMasteryMap[cleanKey] : undefined;
            const isSelected = lookupWord?.word?.toLowerCase() === cleanKey && cleanKey.length > 0;

            const tokenColor = isSelected
              ? 'bg-indigo-600 text-white rounded px-1'
              : mastery === 1
                ? 'bg-sky-400/20 rounded px-0.5'
                : mastery === 2 || mastery === 3
                  ? 'bg-amber-300/35 rounded px-0.5'
                  : mastery === 4 || mastery === 'known'
                    ? 'rounded px-0.5 underline decoration-emerald-500/40 decoration-dotted underline-offset-4'
                    : 'rounded px-0.5 hover:bg-indigo-500/15';

            return (
              <span
                key={ti}
                onClick={(e) => {
                  e.stopPropagation();
                  void handleWordLookup(tok, p.en, e.currentTarget);
                }}
                className={`transition-colors ${tokenColor}`}
                title="Chạm để tra từ điển & lưu SRS"
              >
                {tok}
              </span>
            );
          })}
        </p>
        {showVi && p.vi && (
          <p className={`mt-2 text-sm italic leading-relaxed ${themeStyle.muted}`}>{p.vi}</p>
        )}
      </div>
    );
  };

  const handleSaveStoryNote = async () => {
    if (!activeStory) return;
    const key = String(activeStory.id);
    const trimmed = storyNoteDraft.trim();
    const next = { ...storyNotes };
    if (trimmed) next[key] = trimmed;
    else delete next[key];
    setStoryNotes(next);
    try {
      localStorage.setItem('zopa_story_notes_v1', JSON.stringify(next));
    } catch {
      // ignore
    }
    if (trimmed) {
      try {
        await apiPost('/api/notes', {
          word_or_title: `${activeStory.title} (Chương ${chapterIdx + 1})`,
          content: trimmed,
          tags: 'story-note',
        });
        showToastMsg('Đã lưu ghi chú truyện vào Sổ tay!');
      } catch {
        showToastMsg('Đã lưu ghi chú truyện cục bộ!');
      }
    } else {
      showToastMsg('Đã xóa ghi chú truyện.');
    }
  };

  /* ========================================================================
     ACTIVE STORY READER (Craft Crisp Paper + Page-Turn + Scroll + Fullscreen)
     ======================================================================== */
  if (activeStory) {
    const chapters = activeStory.chapters || [];
    const artwork = resolveChapterArtwork(activeStory, currentChapter);
    const verifiedVideo = VERIFIED_STORY_VIDEOS[String(activeStory.slug || '').toLowerCase()] || null;
    const isSaved = savedIds.includes(activeStory.id);
    const isBookmarkedHere = bookmarks.some(
      (b) => b.storyId === activeStory.id && b.chapterIdx === chapterIdx && b.pageIdx === safePageIdx
    );
    const activeThemeStyle = PAPER_THEME_STYLES[readingTheme];
    const currentWordKey = lookupWord?.word?.toLowerCase() || '';
    const currentWordMastery = currentWordKey ? wordMasteryMap[currentWordKey] : undefined;
    const edition = resolveEditionBadge(activeStory, currentChapter);

    const readerCanvas = (
      <div
        ref={readerScrollRef}
        style={activeThemeStyle.style}
        className={`surface-paper zopa-scrollbar rounded-3xl border p-6 sm:p-10 shadow-sm ${activeThemeStyle.border} ${
          fullscreen
            ? 'max-h-[78vh] overflow-y-auto'
            : `${sidePanelOpen ? 'lg:col-span-8' : 'lg:col-span-12'} lg:max-h-[78vh] lg:overflow-y-auto`
        }`}
      >
        <div className={`mx-auto space-y-6 ${WIDTH_CLASSES[readingWidth]}`}>
          {/* Chapter Header */}
          <div className={`flex flex-wrap items-center justify-between gap-2 border-b pb-4 ${activeThemeStyle.border}`}>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className={`font-serif text-xl font-bold ${activeThemeStyle.text}`}>
                  Chương {currentChapter?.chapter || chapterIdx + 1}: {currentChapter?.title || activeStory.title}
                </h2>
                <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:text-indigo-300">
                  {edition}
                </span>
              </div>
              <p className={`mt-1 text-xs ${activeThemeStyle.muted}`}>
                {chapters.length} chương · {activeStory.word_count ? `${activeStory.word_count.toLocaleString()} từ` : ''} · Chạm bất kỳ từ nào để mở từ điển ({accent}) · Bấm đoạn văn để nghe đọc mẫu.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleMarkChapterDone()}
              className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
            >
              ✓ Hoàn thành (+15 XP)
            </button>
          </div>

          {chapters.length > 1 && (
            <div className="liquid-glass-pill inline-flex max-w-full flex-wrap items-center gap-1 p-1">
              {chapters.map((ch, idx) => {
                const isActiveCh = idx === chapterIdx;
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => {
                      stopNarration();
                      setChapterIdx(idx);
                      setPageIdx(0);
                      setSentenceCursor(0);
                      setQuizChoice(null);
                      setLookupWord(null);
                      setPopoverAnchor(null);
                      if (readerScrollRef.current) readerScrollRef.current.scrollTop = 0;
                    }}
                    className={`relative rounded-full px-3 py-1 text-xs font-bold transition-colors ${
                      isActiveCh
                        ? 'text-white'
                        : 'text-slate-600 hover:text-slate-950 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {isActiveCh && (
                      <motion.span
                        layoutId="story-chapter-liquid-pill"
                        transition={
                          reducedMotion
                            ? { duration: 0 }
                            : ZOPA_MOTION_TOKENS.spring.liquidPill
                        }
                        className="absolute inset-0 rounded-full bg-[#1761e6] shadow-sm"
                      />
                    )}
                    <span className="relative z-10">Chương {ch.chapter || idx + 1}</span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Read / Listen / Watch Integrated Mode Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-slate-100/70 p-2 dark:border-slate-700 dark:bg-slate-800/60">
            <div role="tablist" aria-label="Chế độ Đọc Nghe Xem truyện" className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                role="tab"
                aria-selected={storyStageMode === 'read'}
                onClick={() => setStoryStageMode('read')}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
                  storyStageMode === 'read'
                    ? 'bg-indigo-600 text-white shadow-xs'
                    : 'bg-white/80 text-slate-700 hover:bg-white dark:bg-slate-900 dark:text-slate-200'
                }`}
              >
                <BookOpen className="h-3.5 w-3.5" />
                <span>Đọc (Read)</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={storyStageMode === 'listen'}
                onClick={() => setStoryStageMode('listen')}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
                  storyStageMode === 'listen'
                    ? 'bg-teal-600 text-white shadow-xs'
                    : 'bg-white/80 text-slate-700 hover:bg-white dark:bg-slate-900 dark:text-slate-200'
                }`}
              >
                <Headphones className="h-3.5 w-3.5" />
                <span>Nghe (Listen)</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={storyStageMode === 'watch'}
                disabled={!verifiedVideo}
                onClick={() => {
                  if (!verifiedVideo) return;
                  stopNarration();
                  setStoryStageMode('watch');
                }}
                title={
                  verifiedVideo
                    ? `${verifiedVideo.kind}: ${verifiedVideo.title}`
                    : 'Chưa có video chuyển thể chính thức'
                }
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
                  storyStageMode === 'watch'
                    ? 'bg-rose-600 text-white shadow-xs'
                    : verifiedVideo
                      ? 'bg-white/80 text-slate-700 hover:bg-white dark:bg-slate-900 dark:text-slate-200'
                      : 'cursor-not-allowed bg-slate-200/70 text-slate-400 dark:bg-slate-900/40 dark:text-slate-500'
                }`}
              >
                <Film className="h-3.5 w-3.5" />
                <span>Xem Video (Watch)</span>
              </button>
            </div>
            {!verifiedVideo ? (
              <span className="rounded-full bg-slate-200/80 px-3 py-1 text-[11px] font-bold text-slate-600 dark:bg-slate-700/70 dark:text-slate-300">
                Chưa có video chuyển thể chính thức
              </span>
            ) : (
              <span className="rounded-full bg-rose-500/12 px-3 py-1 text-[11px] font-bold text-rose-700 dark:text-rose-300">
                {verifiedVideo.kind} · {verifiedVideo.channel}
              </span>
            )}
          </div>

          {storyStageMode === 'watch' && verifiedVideo ? (
            <div className="space-y-4">
              <div className="aspect-video w-full overflow-hidden rounded-2xl border border-rose-200 bg-slate-950 shadow-md dark:border-rose-900/60">
                <iframe
                  title={verifiedVideo.title}
                  src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(verifiedVideo.youtube_id)}?rel=0&modestbranding=1`}
                  className="h-full w-full"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                  allowFullScreen
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-rose-50/70 p-4 text-xs dark:bg-rose-950/30">
                <div>
                  <div className="font-extrabold text-slate-900 dark:text-white">{verifiedVideo.title}</div>
                  <div className="text-slate-500 dark:text-slate-300">
                    Kênh: {verifiedVideo.channel} · Loại: {verifiedVideo.kind} (Đã xác thực YouTube oEmbed)
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setStoryStageMode('read')}
                  className="rounded-xl bg-indigo-600 px-3.5 py-2 font-extrabold text-white hover:bg-indigo-700"
                >
                  Đọc song song toàn văn →
                </button>
              </div>
            </div>
          ) : storyStageMode === 'listen' ? (
            <div className="space-y-4">
              <div className="rounded-2xl border border-teal-200 bg-teal-50/70 p-4 space-y-3 dark:border-teal-900/60 dark:bg-teal-950/30">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-xs font-extrabold uppercase tracking-wider text-teal-700 dark:text-teal-300">
                      Trình nghe kể truyện tương tác ({accent})
                    </div>
                    <div className="text-xs text-slate-600 dark:text-slate-300">
                      Đoạn {activeSentIdx >= 0 ? activeSentIdx + 1 : 1}/{Math.max(1, paragraphs.length)} ·{' '}
                      {audioState.loading
                        ? 'Đang tải giọng đọc...'
                        : isNarrating && audioState.playing
                          ? 'Đang kể chuyện'
                          : 'Sẵn sàng phát'}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {[0.75, 0.9, 1.0, 1.15].map((spd) => (
                      <button
                        key={spd}
                        type="button"
                        onClick={() => setNarrationSpeed(spd)}
                        className={`rounded-lg px-2.5 py-1 font-mono text-xs font-bold ${
                          narrationSpeed === spd
                            ? 'bg-teal-600 text-white'
                            : 'bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {spd}x
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => {
                        if (isNarrating) stopNarration();
                        else void playNarrationFrom(Math.max(0, activeSentIdx >= 0 ? activeSentIdx : 0));
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-teal-700"
                    >
                      {isNarrating ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                      <span>{isNarrating ? 'Dừng nghe' : 'Nghe từ đoạn này'}</span>
                    </button>
                  </div>
                </div>
                {audioState.error && (
                  <div className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-bold text-rose-700">
                    {audioState.error}
                  </div>
                )}
              </div>
              <div className="space-y-2.5">
                {paragraphs.map((p, idx) => renderInteractiveParagraph(p, idx))}
              </div>
            </div>
          ) : sentenceView && paragraphs.length > 0 ? (
            <div className="space-y-5 py-4">
              <div className="flex items-center justify-between font-mono text-xs text-slate-400">
                <span>
                  Từng câu · {sentenceCursor + 1}/{paragraphs.length}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={sentenceCursor === 0}
                    onClick={() => setSentenceCursor((c) => Math.max(0, c - 1))}
                    className="rounded-lg border border-slate-300/60 px-2.5 py-1 font-bold disabled:opacity-40"
                  >
                    <ChevronLeft className="inline h-3.5 w-3.5" /> Trước
                  </button>
                  <button
                    type="button"
                    disabled={sentenceCursor >= paragraphs.length - 1}
                    onClick={() => setSentenceCursor((c) => Math.min(paragraphs.length - 1, c + 1))}
                    className="rounded-lg border border-slate-300/60 px-2.5 py-1 font-bold disabled:opacity-40"
                  >
                    Sau <ChevronRight className="inline h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
              {renderInteractiveParagraph(paragraphs[sentenceCursor] || paragraphs[0], sentenceCursor)}
            </div>
          ) : layoutMode === 'page' ? (
            <div className="space-y-5">
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={`${chapterIdx}-${safePageIdx}`}
                  initial={
                    reducedMotion
                      ? false
                      : { opacity: 0, x: pageTurnDir > 0 ? 28 : -28, rotateY: pageTurnDir > 0 ? 4 : -4 }
                  }
                  animate={{ opacity: 1, x: 0, rotateY: 0 }}
                  exit={
                    reducedMotion
                      ? undefined
                      : { opacity: 0, x: pageTurnDir > 0 ? -24 : 24, rotateY: pageTurnDir > 0 ? -4 : 4 }
                  }
                  transition={{ duration: reducedMotion ? 0 : 0.24, ease: [0.22, 1, 0.36, 1] }}
                  style={{ transformPerspective: 1000 }}
                  className="space-y-4 min-h-[280px]"
                >
                  {(bookPages[safePageIdx] || []).map((item) =>
                    renderInteractiveParagraph({ en: item.en, vi: item.vi }, item.globalIdx)
                  )}
                </motion.div>
              </AnimatePresence>

              {/* Page-Turn Footer Controls */}
              <div className={`flex items-center justify-between border-t pt-4 text-xs ${activeThemeStyle.border}`}>
                <button
                  type="button"
                  disabled={safePageIdx === 0 && chapterIdx === 0}
                  onClick={() => {
                    if (safePageIdx > 0) goToPage(safePageIdx - 1);
                    else if (chapterIdx > 0) {
                      setChapterIdx(chapterIdx - 1);
                      setPageIdx(0);
                    }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300/70 px-3.5 py-2 font-bold disabled:opacity-35 hover:border-indigo-400"
                >
                  <ChevronLeft className="h-4 w-4" />
                  <span>Trang trước</span>
                </button>

                <span className={`font-mono font-bold ${activeThemeStyle.muted}`}>
                  Trang {safePageIdx + 1} / {bookPages.length}
                </span>

                <button
                  type="button"
                  disabled={safePageIdx >= bookPages.length - 1 && chapterIdx >= chapters.length - 1}
                  onClick={() => {
                    if (safePageIdx < bookPages.length - 1) goToPage(safePageIdx + 1);
                    else if (chapterIdx < chapters.length - 1) {
                      setChapterIdx(chapterIdx + 1);
                      setPageIdx(0);
                    }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 font-bold text-white disabled:opacity-35 hover:bg-indigo-700"
                >
                  <span>{safePageIdx >= bookPages.length - 1 && chapterIdx < chapters.length - 1 ? 'Chương sau' : 'Trang sau'}</span>
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {paragraphs.map((p, idx) => renderInteractiveParagraph(p, idx))}
            </div>
          )}
        </div>
      </div>
    );

    const topBar = (
      <div className="aurora-glass sticky top-2 z-20 overflow-hidden rounded-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => {
                if (fullscreen) {
                  setFullscreen(false);
                } else {
                  stopNarration();
                  setLookupWord(null);
                  setPopoverAnchor(null);
                  setActiveStory(null);
                }
              }}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-slate-200/80 bg-white/80 text-slate-700 hover:bg-white dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              aria-label={fullscreen ? 'Thu gọn trình đọc' : 'Đóng trình đọc truyện'}
            >
              {fullscreen ? <Minimize2 className="h-4 w-4" /> : <X className="h-4 w-4" />}
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="truncate font-serif text-base font-bold text-slate-900 sm:text-lg dark:text-white">
                  {activeStory.title}
                </h1>
                <span className="shrink-0 rounded-md bg-indigo-100 px-2 py-0.5 font-mono text-[11px] font-extrabold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                  {activeStory.cefr || 'B1'}
                </span>
              </div>
              {activeStory.title_vi && (
                <p className="truncate text-xs text-slate-500 dark:text-slate-400">{activeStory.title_vi}</p>
              )}
            </div>
          </div>

          <div className="relative flex flex-wrap items-center gap-1.5">
            {/* Page-Turn vs Continuous Scroll Mode */}
            <div className="inline-flex rounded-xl border border-slate-200/80 bg-white/70 p-0.5 text-[11px] font-bold dark:border-slate-700 dark:bg-slate-800/80">
              <button
                type="button"
                onClick={() => setLayoutMode('page')}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
                  layoutMode === 'page' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                <Columns2 className="h-3.5 w-3.5" />
                <span>Lật trang</span>
              </button>
              <button
                type="button"
                onClick={() => setLayoutMode('scroll')}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
                  layoutMode === 'scroll' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                <ScrollText className="h-3.5 w-3.5" />
                <span>Cuộn</span>
              </button>
            </div>

            {/* Aa Typography Menu */}
            <button
              type="button"
              onClick={() => setShowAaMenu((p) => !p)}
              aria-expanded={showAaMenu}
              className={`inline-flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                showAaMenu
                  ? 'border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300'
                  : 'border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              <Type className="h-3.5 w-3.5" />
              <span>Aa</span>
            </button>

            {showAaMenu && (
              <div
                role="dialog"
                aria-label="Cài đặt hiển thị đọc truyện"
                className="aurora-glass-popover absolute right-0 top-11 z-40 w-72 rounded-2xl p-4 text-xs space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="font-extrabold text-slate-800 dark:text-white">Tùy chỉnh trang đọc</span>
                  <button type="button" onClick={() => setShowAaMenu(false)} className="text-slate-400 hover:text-slate-700">
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Giấy đọc</span>
                  <div className="grid grid-cols-3 gap-1.5">
                    {(
                      [
                        { id: 'light', label: 'Sáng', cls: 'bg-white text-slate-900 border-slate-300' },
                        { id: 'sepia', label: 'Sepia', cls: 'bg-[#FBF5E9] text-[#3B2F22] border-[#D7C4A5]' },
                        { id: 'dark', label: 'Tối', cls: 'bg-[#131C31] text-slate-100 border-slate-700' },
                      ] as const
                    ).map((t) => (
                      <button
                        key={t.id}
                        type="button"
                        onClick={() => setReadingTheme(t.id)}
                        className={`rounded-lg border px-2 py-1.5 font-bold transition ${t.cls} ${
                          readingTheme === t.id ? 'ring-2 ring-indigo-500' : ''
                        }`}
                      >
                        {t.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Cỡ chữ</span>
                  <div className="grid grid-cols-4 gap-1.5">
                    {(['S', 'M', 'L', 'XL'] as const).map((sz) => (
                      <button
                        key={sz}
                        type="button"
                        onClick={() => setFontSize(sz)}
                        className={`min-h-[44px] rounded-lg border px-2 py-1 font-bold ${
                          fontSize === sz
                            ? 'border-[#1761e6] bg-[#1761e6] text-white'
                            : 'border-[var(--line)] bg-[var(--bg)] text-[var(--ink)]'
                        }`}
                      >
                        {sz}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Độ rộng dòng</span>
                  <div className="grid grid-cols-3 gap-1.5">
                    {(['60ch', '70ch', '82ch'] as const).map((w) => (
                      <button
                        key={w}
                        type="button"
                        onClick={() => setReadingWidth(w)}
                        className={`rounded-lg border px-2 py-1 font-mono font-bold ${
                          readingWidth === w
                            ? 'border-indigo-500 bg-indigo-600 text-white'
                            : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {w}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowVi((prev) => !prev)}
              className={`inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                showVi
                  ? 'bg-blue-600 text-white shadow-sm hover:bg-blue-700'
                  : 'border border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              <Languages className="h-3.5 w-3.5" />
              <span>{showVi ? 'Ẩn dịch' : 'Hiện dịch'}</span>
            </button>

            <button
              type="button"
              onClick={handleToggleBookmark}
              className={`inline-flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                isBookmarkedHere
                  ? 'border-indigo-400 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300'
                  : 'border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
              title="Đánh dấu trang đang đọc"
            >
              <BookmarkPlus className="h-3.5 w-3.5" />
              <span>Dấu trang</span>
            </button>

            <button
              type="button"
              onClick={() => toggleSaveStory(activeStory.id)}
              className={`inline-flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                isSaved
                  ? 'border-amber-400 bg-amber-50 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300'
                  : 'border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              <Bookmark className={`h-3.5 w-3.5 ${isSaved ? 'fill-current' : ''}`} />
              <span>{isSaved ? 'Đã lưu' : 'Lưu'}</span>
            </button>

            {!fullscreen && (
              <button
                type="button"
                onClick={() => setSidePanelOpen((prev) => !prev)}
                className="hidden lg:inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white/80 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                title={sidePanelOpen ? 'Thu gọn bảng minh họa & từ vựng' : 'Mở bảng minh họa & từ vựng'}
                aria-label={sidePanelOpen ? 'Thu gọn bảng phụ' : 'Mở bảng phụ'}
              >
                {sidePanelOpen ? <PanelRightClose className="h-3.5 w-3.5" /> : <PanelRightOpen className="h-3.5 w-3.5" />}
                <span>{sidePanelOpen ? 'Ẩn bảng phụ' : 'Bảng phụ'}</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setFullscreen((f) => !f)}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white/80 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              aria-label={fullscreen ? 'Thu gọn toàn màn hình' : 'Đọc toàn màn hình'}
            >
              {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
        <ReadingScrollBar targetRef={readerScrollRef} />
      </div>
    );

    const wordPopover = (lookupWord || lookupLoading) && (
      <div
        role="dialog"
        aria-label="Từ điển thông minh"
        style={
          popoverAnchor
            ? { top: `${popoverAnchor.top}px`, left: `${popoverAnchor.left}px` }
            : { bottom: '5.5rem', right: '1.5rem' }
        }
        className="aurora-glass-popover fixed z-50 w-[344px] max-w-[calc(100vw-24px)] rounded-2xl p-4 text-xs shadow-2xl"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            {lookupWord && (
              <button
                type="button"
                onClick={() => void zopaAudio.playWord(lookupWord.word, accent)}
                className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-indigo-600 hover:bg-indigo-100 dark:bg-indigo-950 dark:text-indigo-300"
                aria-label="Phát âm từ"
              >
                <Volume2 className="h-3.5 w-3.5" />
              </button>
            )}
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="truncate text-base font-extrabold text-slate-900 dark:text-white">
                  {lookupWord?.word || 'Đang tra từ...'}
                </span>
                {lookupWord?.pos && (
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {lookupWord.pos}
                  </span>
                )}
                {lookupWord?.cefr && (
                  <span className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-600 dark:bg-indigo-950 dark:text-indigo-300">
                    {lookupWord.cefr}
                  </span>
                )}
              </div>
              {(lookupWord?.ipa_uk || lookupWord?.ipa_us || lookupWord?.ipa) && (
                <div className="font-mono text-[11px] text-indigo-600 dark:text-indigo-300">
                  {lookupWord.ipa_uk ? `UK /${lookupWord.ipa_uk}/` : `/${lookupWord.ipa}/`}
                  {lookupWord.ipa_us && lookupWord.ipa_us !== lookupWord.ipa_uk ? ` · US /${lookupWord.ipa_us}/` : ''}
                </div>
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setLookupWord(null);
              setPopoverAnchor(null);
            }}
            className="rounded-lg p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
            aria-label="Đóng từ điển (Esc)"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {lookupLoading ? (
          <div className="flex items-center justify-center gap-2 py-5 text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
            <span>Đang tra từ điển...</span>
          </div>
        ) : (
          lookupWord && (
            <div className="mt-3 space-y-3">
              <div className="rounded-xl border border-slate-200/80 bg-white/85 p-2.5 space-y-1 dark:border-slate-700 dark:bg-slate-900/85">
                <p className="font-semibold text-slate-900 dark:text-white">
                  {lookupWord.meaning_vi || lookupWord.meaning_en || lookupWord.definition_en || 'Chưa có nghĩa'}
                </p>
                {lookupWord.meaning_vi && (lookupWord.meaning_en || lookupWord.definition_en) && (
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    {lookupWord.meaning_en || lookupWord.definition_en}
                  </p>
                )}
                {lookupWord.example && (
                  <p className="pt-1 text-[11px] italic text-indigo-600 dark:text-indigo-300">
                    “{lookupWord.example}”
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(lookupWord.word, 'UK')}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-bold text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  🇬🇧 UK
                </button>
                <button
                  type="button"
                  onClick={() => void zopaAudio.playWord(lookupWord.word, 'US')}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-bold text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  🇺🇸 US
                </button>
                <button
                  type="button"
                  disabled={savingNote}
                  onClick={() => void handleSaveToNotebook()}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <BookmarkPlus className="h-3 w-3" />
                  <span>Note</span>
                </button>
                <button
                  type="button"
                  disabled={savingSrs}
                  onClick={() => void handleAddToSrs()}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Plus className="h-3 w-3" />
                  <span>{lookupWord.in_srs ? 'Trong SRS' : '+ SRS'}</span>
                </button>
              </div>

              <div className="flex items-center justify-between gap-1 border-t border-slate-200/80 pt-2.5 dark:border-slate-800">
                <button
                  type="button"
                  onClick={() => setWordMastery(lookupWord.word, null)}
                  className="flex h-8 w-8 items-center justify-center rounded-full border border-slate-200 text-slate-500 hover:border-rose-400 hover:text-rose-600 dark:border-slate-700"
                  title="Xóa đánh dấu từ"
                  aria-label="Xóa đánh dấu từ"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>

                {([1, 2, 3, 4] as const).map((lvl) => {
                  const active = currentWordMastery === lvl;
                  return (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => setWordMastery(lookupWord.word, lvl)}
                      className={`flex h-8 w-8 items-center justify-center rounded-full border font-mono text-xs font-extrabold transition ${
                        active
                          ? lvl === 1
                            ? 'border-sky-500 bg-sky-500 text-white'
                            : lvl <= 3
                              ? 'border-amber-500 bg-amber-400 text-slate-950'
                              : 'border-emerald-500 bg-emerald-500 text-white'
                          : 'border-slate-200 text-slate-600 hover:border-indigo-400 dark:border-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {lvl}
                    </button>
                  );
                })}

                <button
                  type="button"
                  onClick={() => setWordMastery(lookupWord.word, 'known')}
                  className={`flex h-8 w-8 items-center justify-center rounded-full border transition ${
                    currentWordMastery === 'known'
                      ? 'border-emerald-500 bg-emerald-500 text-white'
                      : 'border-emerald-400/70 text-emerald-600 hover:bg-emerald-50 dark:text-emerald-400'
                  }`}
                  title="Đã biết"
                  aria-label="Đã biết"
                >
                  <Check className="h-4 w-4" />
                </button>
              </div>
            </div>
          )
        )}
      </div>
    );

    const bottomDock = (
      <div className="pointer-events-none fixed inset-x-0 bottom-4 z-40 flex items-center justify-between px-4 sm:px-8">
        <div className="aurora-glass-pill pointer-events-auto flex items-center gap-2 p-1.5 pr-3">
          <button
            type="button"
            onClick={() => {
              if (isNarrating) stopNarration();
              else void playNarrationFrom(Math.max(0, activeSentIdx >= 0 ? activeSentIdx : sentenceCursor));
            }}
            className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-900 text-white shadow hover:scale-105 transition dark:bg-white dark:text-slate-900"
            aria-label={isNarrating ? 'Tạm dừng đọc truyện' : 'Nghe đọc truyện'}
          >
            {isNarrating ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 ml-0.5" />}
          </button>
          {isNarrating && (
            <button
              type="button"
              onClick={stopNarration}
              className="flex h-8 w-8 items-center justify-center rounded-full bg-rose-50 text-rose-600 hover:bg-rose-100 dark:bg-rose-950/60 dark:text-rose-300"
              aria-label="Dừng hẳn"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </button>
          )}
          <div className="inline-flex rounded-full bg-slate-100/80 p-0.5 text-[11px] font-bold dark:bg-slate-800">
            {(['UK', 'US'] as const).map((acc) => (
              <button
                key={acc}
                type="button"
                onClick={() => setAccent(acc)}
                className={`rounded-full px-2 py-0.5 ${
                  accent === acc ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                {acc}
              </button>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setSentenceView((v) => !v)}
          className={`pointer-events-auto inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold shadow-lg transition ${
            sentenceView
              ? 'border-indigo-600 bg-indigo-600 text-white'
              : 'aurora-glass-pill text-slate-700 hover:border-indigo-400 dark:text-slate-200'
          }`}
        >
          <AlignJustify className="h-3.5 w-3.5" />
          <span>{sentenceView ? 'Chế độ trang' : 'Đọc từng câu'}</span>
        </button>

        <div className="aurora-glass-pill hidden sm:flex pointer-events-auto items-center gap-1.5 px-3 py-1.5 text-[11px] font-mono font-bold text-slate-600 dark:text-slate-300">
          <Headphones className="h-3.5 w-3.5 text-indigo-500" />
          <span>{Object.keys(wordMasteryMap).length} từ đã lưu</span>
        </div>
      </div>
    );

    if (fullscreen) {
      return (
        <div className="fixed inset-0 z-40 flex flex-col gap-4 overflow-y-auto bg-[var(--zopa-bg)] p-4 pb-24 sm:p-6">
          <div className="mx-auto w-full max-w-4xl space-y-4">
            {topBar}
            {xpToast && (
              <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-bold text-emerald-700">
                {xpToast}
              </div>
            )}
            {readerCanvas}
          </div>
          {wordPopover}
          {bottomDock}
        </div>
      );
    }

    return (
      <div
        className="w-full max-w-full space-y-4 overflow-x-hidden pb-28"
        {...chapterSwipeHandlers}
      >
        {topBar}

        {xpToast && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
          >
            {xpToast}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {readerCanvas}

          {/* RIGHT COMPANION RAIL: Scene Illustration + Vocab Highlights + Quiz + Bookmarks */}
          {sidePanelOpen && (
          <div className="space-y-4 lg:col-span-4">
            <div className="surface-paper overflow-hidden rounded-2xl p-2.5 shadow-xs">
              <img
                src={artwork}
                alt={currentChapter?.title || activeStory.title}
                loading="lazy"
                onError={(e) => handleStoryImgError(e, resolveStoryFallbackSvg(activeStory))}
                className="aspect-[16/10] w-full rounded-xl object-cover"
              />
              <div className="flex items-center justify-between px-2 pt-2 text-[11px] text-slate-500 dark:text-slate-400">
                <span>Minh họa chương {currentChapter?.chapter || chapterIdx + 1}/{chapters.length}</span>
                <div className="flex items-center gap-1.5 font-bold">
                  <span className="rounded bg-sky-400/20 px-1.5 py-0.5 text-sky-700 dark:text-sky-300">Mới</span>
                  <span className="rounded bg-amber-300/35 px-1.5 py-0.5 text-amber-800 dark:text-amber-300">Học</span>
                  <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-emerald-700 dark:text-emerald-300">Thuộc</span>
                </div>
              </div>
            </div>

            {Array.isArray(currentChapter?.vocab_highlights) && currentChapter.vocab_highlights.length > 0 && (
              <div className="surface-paper space-y-2 rounded-2xl p-4 text-xs shadow-xs">
                <div className="flex items-center gap-1.5 font-extrabold text-slate-900 dark:text-white">
                  <BookOpen className="h-4 w-4 text-indigo-500" />
                  <span>Từ vựng nổi bật trong chương</span>
                </div>
                <div className="space-y-1.5">
                  {currentChapter.vocab_highlights.map((vh) => (
                    <button
                      key={vh.word}
                      type="button"
                      onClick={(e) => void handleWordLookup(vh.word, currentChapter.en || '', e.currentTarget)}
                      className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-1.5 text-left transition hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800/70"
                    >
                      <div className="min-w-0">
                        <span className="font-bold text-indigo-700 dark:text-indigo-300">{vh.word}</span>
                        {vh.ipa && <span className="ml-1.5 font-mono text-[10px] text-slate-400">{vh.ipa}</span>}
                        {vh.pos && <span className="ml-1.5 text-[10px] italic text-slate-400">({vh.pos})</span>}
                      </div>
                      {vh.meaning_vi && (
                        <span className="truncate text-[11px] font-medium text-slate-700 dark:text-slate-200">
                          {vh.meaning_vi}
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {quizData && (
              <div className="aurora-glass space-y-2.5 rounded-2xl p-4 text-xs">
                <div className="flex items-center gap-1.5 font-extrabold text-slate-900 dark:text-white">
                  <Sparkles className="h-4 w-4 text-amber-500" />
                  <span>Đọc hiểu chương {currentChapter?.chapter || chapterIdx + 1}</span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{quizData.prompt}</p>
                <div className="flex flex-wrap gap-2">
                  {quizData.options.map((opt) => {
                    const picked = quizChoice === opt.text;
                    return (
                      <button
                        key={opt.text}
                        type="button"
                        onClick={() => handleQuizAnswer(opt)}
                        className={`rounded-xl border px-3 py-1.5 font-bold transition ${
                          picked
                            ? opt.ok
                              ? 'border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                              : 'border-rose-500 bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                            : 'border-slate-200 bg-white/80 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {opt.text}
                      </button>
                    );
                  })}
                </div>
                {quizChoice && (
                  <div
                    className={`flex items-start gap-1.5 font-semibold ${
                      quizData.options.find((o) => o.text === quizChoice)?.ok
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : 'text-rose-600 dark:text-rose-400'
                    }`}
                  >
                    {quizData.options.find((o) => o.text === quizChoice)?.ok ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    ) : (
                      <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    )}
                    <span>
                      {quizData.options.find((o) => o.text === quizChoice)?.ok
                        ? quizData.explanation
                        : 'Chưa chính xác — hãy đọc lại phần mở đầu chương bên trái nhé.'}
                    </span>
                  </div>
                )}
              </div>
            )}

            {bookmarks.length > 0 && (
              <div className="aurora-glass space-y-2 rounded-2xl p-4 text-xs">
                <div className="font-extrabold text-slate-900 dark:text-white">Dấu trang của bạn</div>
                <div className="space-y-1.5 max-h-40 overflow-y-auto zopa-scrollbar">
                  {bookmarks.slice(0, 6).map((bm, i) => (
                    <button
                      key={`${bm.storyId}-${bm.chapterIdx}-${i}`}
                      type="button"
                      onClick={() => {
                        if (bm.storyId === activeStory.id) {
                          setChapterIdx(bm.chapterIdx);
                          setPageIdx(bm.pageIdx);
                        } else {
                          const target = stories.find((s) => s.id === bm.storyId);
                          if (target) void openStory(target, bm.chapterIdx, bm.pageIdx);
                        }
                      }}
                      className="flex w-full items-center justify-between rounded-xl border border-slate-200/80 bg-white/75 px-3 py-1.5 text-left hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800/70"
                    >
                      <span className="truncate font-semibold text-slate-800 dark:text-slate-100">
                        {bm.storyTitle} · Ch.{bm.chapterIdx + 1}
                      </span>
                      <span className="font-mono text-[10px] text-indigo-600 dark:text-indigo-300">
                        Tr.{bm.pageIdx + 1}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Personal Story Notes Box */}
            <div className="surface-paper space-y-2 rounded-2xl p-4 text-xs shadow-xs">
              <div className="flex items-center gap-1.5 font-extrabold text-slate-900 dark:text-white">
                <StickyNote className="h-4 w-4 text-amber-500" />
                <span>Ghi chú truyện của bạn</span>
              </div>
              <textarea
                rows={3}
                value={storyNoteDraft}
                onChange={(e) => setStoryNoteDraft(e.target.value)}
                placeholder="Ghi lại ý chính, câu hay hoặc từ mới trong truyện..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => void handleSaveStoryNote()}
                  className="rounded-xl bg-amber-500 px-3.5 py-1.5 font-extrabold text-white hover:bg-amber-600"
                >
                  Lưu ghi chú
                </button>
              </div>
            </div>
          </div>
          )}
        </div>

        {wordPopover}
        {bottomDock}
      </div>
    );
  }

  /* ========================================================================
     LIBRARY COVER GRID VIEW
     ======================================================================== */
  return (
    <div className="w-full max-w-full space-y-4 overflow-x-hidden">
      <GlassSurface level={2} rounded="rounded-2xl" className="space-y-2.5 p-3 sm:p-4">
        {/* Compact Search + Filter Bottom Sheet Trigger */}
        <div className="flex items-center gap-2">
          <div className="relative min-w-0 flex-1">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm truyện song ngữ, tác phẩm..."
              className="min-h-[44px] w-full rounded-xl border border-slate-200/80 bg-white/85 py-2 pl-9 pr-3 text-xs font-medium text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
          <GlassChip
            selected={filterSheetOpen || Boolean(cefr || sortOrder !== 'default')}
            data-testid="stories-filter-sheet-btn"
            onClick={() => setFilterSheetOpen(true)}
            aria-label="Mở bộ lọc truyện"
            className="min-h-[44px] shrink-0 px-3.5"
          >
            Bộ lọc{cefr || sortOrder !== 'default' ? ' •' : ''}
          </GlassChip>
        </div>

        {/* Single-row horizontal swipeable Shelves (NEVER wraps to multiple lines) */}
        <div
          data-testid="stories-shelf-strip"
          className="zopa-scroll-x no-scrollbar items-center gap-1.5 pb-0.5"
        >
          {(
            [
              { id: 'all' as const, label: `Tất cả (${stories.length})`, icon: <BookOpen className="h-3.5 w-3.5" /> },
              { id: 'novels' as const, label: 'Tiểu thuyết', icon: <Columns2 className="h-3.5 w-3.5" /> },
              { id: 'multichapter' as const, label: 'Nhiều chương', icon: <ScrollText className="h-3.5 w-3.5" /> },
              { id: 'illustrated' as const, label: 'Tranh minh họa', icon: <Sparkles className="h-3.5 w-3.5" /> },
              { id: 'saved' as const, label: `Đã lưu (${savedIds.length})`, icon: <Bookmark className="h-3.5 w-3.5" /> },
            ]
          ).map((item) => {
            const isActiveTab = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`relative inline-flex min-h-[40px] items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-extrabold whitespace-nowrap transition-colors ${
                  isActiveTab
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'border border-slate-200/80 bg-white/75 text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* Single-row horizontal swipeable Categories (NEVER wraps lines) */}
        {categories.length > 0 && (
          <div
            data-testid="stories-category-strip"
            className="zopa-scroll-x no-scrollbar items-center gap-1.5 pt-0.5"
          >
            <button
              type="button"
              onClick={() => setCategory('')}
              className={`min-h-[38px] rounded-full px-3 py-1 text-xs font-bold whitespace-nowrap transition ${
                category === ''
                  ? 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
                  : 'border border-slate-200/80 bg-white/75 text-slate-600 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              Mọi chủ đề
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`min-h-[38px] rounded-full px-3 py-1 text-xs font-bold whitespace-nowrap transition ${
                  category === cat
                    ? 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
                    : 'border border-slate-200/80 bg-white/75 text-slate-600 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        )}
      </GlassSurface>

      {/* Glass Bottom Sheet Filter Drawer */}
      <GlassBottomSheet
        open={filterSheetOpen}
        title="Bộ lọc & Sắp xếp truyện"
        onClose={() => setFilterSheetOpen(false)}
      >
        <div className="space-y-4">
          <div className="space-y-2">
            <span className="block text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
              Trình độ CEFR
            </span>
            <div className="flex flex-wrap gap-2">
              {['', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => (
                <button
                  key={lvl || 'all'}
                  type="button"
                  onClick={() => setCefr(lvl)}
                  className={`min-h-[44px] rounded-full px-4 text-xs font-bold transition ${
                    cefr === lvl
                      ? 'bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900'
                      : 'border border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  {lvl || 'Mọi trình độ'}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <span className="block text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
              Sắp xếp
            </span>
            <div className="flex flex-wrap gap-2">
              {(
                [
                  { id: 'default' as const, label: 'Mặc định' },
                  { id: 'words_desc' as const, label: 'Nhiều từ nhất' },
                  { id: 'words_asc' as const, label: 'Ngắn → Dài' },
                  { id: 'title_asc' as const, label: 'Tên A–Z' },
                ]
              ).map((srt) => (
                <button
                  key={srt.id}
                  type="button"
                  onClick={() => setSortOrder(srt.id)}
                  className={`min-h-[44px] rounded-full px-4 text-xs font-bold transition ${
                    sortOrder === srt.id
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'border border-slate-200 bg-white/80 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  {srt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => {
                setCefr('');
                setCategory('');
                setSortOrder('default');
              }}
              className="min-h-[44px] rounded-xl border border-slate-300 px-4 text-xs font-bold"
            >
              Đặt lại
            </button>
            <button
              type="button"
              onClick={() => setFilterSheetOpen(false)}
              className="min-h-[44px] rounded-xl bg-indigo-600 px-5 text-xs font-extrabold text-white"
            >
              Áp dụng ({displayedStories.length})
            </button>
          </div>
        </div>
      </GlassBottomSheet>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="aurora-glass flex items-center justify-center gap-2 rounded-3xl py-16 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
          <span>Đang tải thư viện sách &amp; truyện minh họa...</span>
        </div>
      ) : displayedStories.length === 0 ? (
        <div className="aurora-glass rounded-3xl py-14 text-center text-sm text-slate-500 dark:text-slate-400">
          Không tìm thấy truyện phù hợp với bộ lọc hiện tại.
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {displayedStories.map((story) => {
            const art = resolveStoryCover(story);
            const isOpening = openingId === story.id;
            const edition = resolveEditionBadge(story);
            const chapLabel =
              typeof story.chapter_count === 'number' && story.chapter_count > 0
                ? `${story.chapter_count} chương`
                : story.verified_v5 || Number(story.word_count || 0) >= 440
                  ? 'Đa chương'
                  : '';
            return (
              <button
                key={story.id}
                type="button"
                onClick={() => void openStory(story)}
                disabled={isOpening}
                className="surface-paper zopa-card-interactive group flex flex-col overflow-hidden rounded-2xl text-left shadow-xs hover:border-indigo-300"
              >
                <div className="relative aspect-[3/4] w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
                  <img
                    src={art}
                    alt={story.title}
                    loading="lazy"
                    onError={(e) => handleStoryImgError(e, resolveStoryFallbackSvg(story))}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                  />
                  <span className="absolute left-2 top-2 rounded-md bg-white/95 px-2 py-0.5 font-mono text-[10px] font-extrabold text-indigo-700 shadow">
                    {story.category === 'Preschool' ? 'Mầm non' : story.cefr || 'B1'}
                  </span>
                </div>
                <div className="flex flex-1 flex-col justify-between p-3">
                  <div>
                    <h3 className="line-clamp-2 font-serif text-sm font-bold leading-snug text-slate-900 dark:text-white">
                      {story.title}
                    </h3>
                    {story.title_vi && (
                      <p className="mt-0.5 line-clamp-1 text-[11px] text-slate-500 dark:text-slate-400">
                        {story.title_vi}
                      </p>
                    )}
                  </div>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-1 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                    <span className="truncate">{story.category || edition}</span>
                    <span className="inline-flex items-center gap-1 shrink-0 font-semibold text-slate-700 dark:text-slate-300">
                      <Volume2 className="h-3 w-3 text-indigo-500" />
                      {VERIFIED_STORY_VIDEOS[String(story.slug || '').toLowerCase()] ? 'Video · ' : ''}
                      {[chapLabel, story.word_count ? `${story.word_count.toLocaleString()} từ` : ''].filter(Boolean).join(' · ')}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default StoryLibraryPage;
