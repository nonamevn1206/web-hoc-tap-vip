import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Award,
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  ExternalLink,
  Film,
  Headphones,
  Heart,
  Image as ImageIcon,
  Info,
  Loader2,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  Square,
  StickyNote,
  Volume2,
  VolumeX,
  Waves,
  X,
  ZoomIn,
} from 'lucide-react';
import { useLearnerPreferences } from './Layout';
import { apiGet, apiPost } from '../lib/api';
import {
  subscribeAudioState,
  zopaAudio,
  type AudioPlaybackState,
} from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';

export type RealMediaCategory =
  | 'all'
  | 'dolphin'
  | 'animals'
  | 'environment'
  | 'nature'
  | 'transportation'
  | 'household'
  | 'school_study'
  | 'musical_instruments'
  | 'sports'
  | 'workplace_academic';

export interface RealMediaItem {
  content_id: string;
  category: string;
  subcategory?: string;
  english: string;
  vietnamese: string;
  ipa: string;
  description_vi?: string;
  image_url: string;
  audio_url: string;
  source_url: string;
  image_source_url?: string;
  audio_source_url?: string;
  creator: string;
  image_creator?: string;
  audio_creator?: string;
  license: string;
  image_license?: string;
  audio_license?: string;
  attribution: string;
  sha256: string;
  media_type: string;
  validation_status: string;
  // Optional enriched fields from expanded wildlife/environment catalog
  has_audio?: boolean;
  audio_verification_status?: string;
  audio_trim_method?: string;
  audibly_reviewed?: boolean;
  has_vocalization?: boolean;
  missing_media_reason?: string;
  vocalization_type?: string;
  sound_type?: string;
  trimmed_duration_sec?: number;
  audio_duration_sec?: number;
  duration_sec?: number;
  youtube_id?: string;
  video_id?: string;
  video_url?: string;
  video_embed_url?: string;
  video_author?: string;
  video_start_sec?: number;
  video_end_sec?: number;
  has_video?: boolean;
  video_title?: string;
  video_channel?: string;
  cefr?: string;
  age_group?: string;
  age_band?: string;
  transcript?: string;
  transcript_vi?: string;
}

interface CoverageSummaryResponse {
  imported_items?: number;
  verified_category_audios?: number;
  quarantined_audios?: number;
  playable_videos?: number;
  audibly_reviewed_count?: number;
  rms_trimmed_count?: number;
}

interface RealLibraryResponse {
  status: string;
  category: string;
  total: number;
  page?: number;
  limit?: number;
  total_pages?: number;
  counts?: Record<string, number>;
  source?: string;
  items: RealMediaItem[];
}

export interface RealMediaExplorerProps {
  variant?: 'preschool' | 'k12';
  defaultCategory?: RealMediaCategory;
  title?: string;
  subtitle?: string;
}

const FAVORITES_STORAGE_KEY = 'zopa_media_favorites_v1';
const NOTES_STORAGE_KEY = 'zopa_media_notes_v1';

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

type UiCategoryKey =
  | 'all'
  | 'animals'
  | 'nature'
  | 'transportation'
  | 'household'
  | 'school_study'
  | 'musical_instruments'
  | 'sports'
  | 'workplace_academic';

const UI_CATEGORY_PILLS: Array<{ id: UiCategoryKey; label: string }> = [
  { id: 'all', label: 'Tất cả' },
  { id: 'animals', label: 'Động vật' },
  { id: 'nature', label: 'Thiên nhiên' },
  { id: 'transportation', label: 'Phương tiện' },
  { id: 'household', label: 'Gia đình & Nhà cửa' },
  { id: 'school_study', label: 'Trường học' },
  { id: 'musical_instruments', label: 'Nhạc cụ' },
  { id: 'sports', label: 'Thể thao' },
  { id: 'workplace_academic', label: 'Học thuật' },
];

const SUBCATEGORY_LABEL_VI: Record<string, string> = {
  domestic: 'Thú nuôi',
  farm: 'Nông trại',
  wild_mammals: 'Thú hoang dã',
  marine_mammals: 'Cá heo & Thú biển',
  dolphin: 'Cá heo & Đại dương',
  birds: 'Chim',
  reptiles: 'Bò sát',
  amphibians: 'Lưỡng cư',
  insects: 'Côn trùng',
  fish_marine: 'Cá & Hải sản',
  nature: 'Thiên nhiên & Thời tiết',
  transportation: 'Phương tiện giao thông',
  household: 'Gia đình & Nhà cửa',
  cooking_daily: 'Bếp & Đời sống',
  school_study: 'Trường học',
  musical_instruments: 'Nhạc cụ',
  sports: 'Thể thao',
  workplace_academic: 'Công việc & Học thuật',
  animals: 'Động vật',
  environment: 'Âm thanh môi trường',
};

const KNOWN_VOCALIZATION_TYPES: Record<string, string> = {
  dog: 'Bark',
  cat: 'Meow',
  elephant: 'Trumpet',
  dolphin: 'Whistle & Clicks',
  orca: 'Pod Calls',
  lion: 'Roar',
  horse: 'Neigh',
  cow: 'Moo',
  duck: 'Quack',
  owl: 'Hoot',
  bird: 'Chirp',
  frog: 'Croak / Ribbit',
  rain: 'Rainfall',
  thunder: 'Thunderclap',
  ocean: 'Ocean Waves',
  waves: 'Ocean Waves',
  train: 'Locomotive Horn',
  guitar: 'Acoustic Guitar',
  'school bell': 'School Bell',
  bell: 'Bell Ring',
};

function resolveUiCategory(item: RealMediaItem): Exclude<UiCategoryKey, 'all'> {
  const cat = String(item.category || '').toLowerCase();
  const sub = String(item.subcategory || '').toLowerCase();
  const cid = String(item.content_id || '').toLowerCase();
  const eng = String(item.english || '').toLowerCase();

  if (
    cat === 'animals' ||
    cat === 'dolphin' ||
    sub === 'marine_mammals' ||
    sub === 'domestic' ||
    sub === 'farm' ||
    sub === 'wild_mammals' ||
    sub === 'birds' ||
    sub === 'reptiles' ||
    sub === 'amphibians' ||
    sub === 'insects' ||
    sub === 'fish_marine'
  ) {
    if (cid.includes('ocean_ambience') || eng === 'ocean') return 'nature';
    return 'animals';
  }
  if (cat === 'transportation' || sub === 'transportation' || cid.includes('train') || eng.includes('train') || eng.includes('bus') || eng.includes('car')) {
    return 'transportation';
  }
  if (cat === 'household' || sub === 'household' || sub === 'cooking_daily') {
    return 'household';
  }
  if (cat === 'school_study' || sub === 'school_study' || cid.includes('school') || eng.includes('school')) {
    return 'school_study';
  }
  if (cat === 'musical_instruments' || sub === 'musical_instruments' || cid.includes('guitar') || cid.includes('piano') || eng.includes('guitar') || eng.includes('piano')) {
    return 'musical_instruments';
  }
  if (cat === 'sports' || sub === 'sports') {
    return 'sports';
  }
  if (cat === 'workplace_academic' || sub === 'workplace_academic') {
    return 'workplace_academic';
  }
  return 'nature';
}

function resolveInitialUiCategory(def?: RealMediaCategory): UiCategoryKey {
  if (!def || def === 'all') return 'all';
  if (def === 'dolphin' || def === 'animals') return 'animals';
  if (def === 'environment') return 'nature';
  return def as UiCategoryKey;
}

function resolveSubcategoryKey(item: RealMediaItem): string {
  if (item.subcategory && item.subcategory.trim()) {
    return item.subcategory.trim().toLowerCase();
  }
  const cid = String(item.content_id || '').toLowerCase();
  if (item.category === 'dolphin' && !cid.includes('ocean_ambience')) return 'marine_mammals';
  return resolveUiCategory(item);
}

function resolveVocalizationLabel(item: RealMediaItem): string {
  if (item.vocalization_type?.trim()) return item.vocalization_type.trim();
  if (item.sound_type?.trim()) return item.sound_type.trim();
  const cid = String(item.content_id || '').trim().toLowerCase();
  const eng = String(item.english || '').trim().toLowerCase();
  if (cid.includes('dolphin_clicks') || eng.includes('echolocation')) return 'Clicks';
  if (cid.includes('dolphin_whistle') || eng.includes('whistle')) return 'Whistle';
  for (const [k, label] of Object.entries(KNOWN_VOCALIZATION_TYPES)) {
    const rx = new RegExp(`\\b${k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
    if (rx.test(eng)) return label;
  }
  return resolveUiCategory(item) === 'animals' ? 'Natural Call' : 'Ambient Sound';
}

function resolveVideoId(item: RealMediaItem | null): string {
  if (!item) return '';
  const direct = String(item.youtube_id || item.video_id || '').trim();
  if (direct) return direct;
  const url = String(item.video_embed_url || item.video_url || '').trim();
  if (!url) return '';
  const m = url.match(/(?:embed\/|[?&]v=|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : '';
}

function resolveVideoEmbedSrc(item: RealMediaItem, videoId: string): string {
  const params = new URLSearchParams({ rel: '0', modestbranding: '1' });
  if (typeof item.video_start_sec === 'number' && item.video_start_sec > 0) {
    params.set('start', String(Math.floor(item.video_start_sec)));
  }
  if (typeof item.video_end_sec === 'number' && item.video_end_sec > (item.video_start_sec || 0)) {
    params.set('end', String(Math.floor(item.video_end_sec)));
  }
  return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(videoId)}?${params.toString()}`;
}

function isQuarantinedAudio(item: RealMediaItem | null): boolean {
  if (!item) return false;
  return item.audio_verification_status === 'quarantined_semantic_mismatch';
}

function isDolphinBioItem(item: RealMediaItem): boolean {
  const cid = String(item.content_id || '').toLowerCase();
  const eng = String(item.english || '').toLowerCase();
  const cat = String(item.category || '').toLowerCase();
  const sub = String(item.subcategory || '').toLowerCase();
  if (
    cid === 'dolphin_ocean_ambience' ||
    cid.includes('ocean_ambience') ||
    eng.includes('ocean ambience')
  ) {
    return false;
  }
  if (cat === 'environment' || sub === 'nature') return false;
  return cat === 'dolphin' || sub === 'marine_mammals' || cid.startsWith('dolphin_');
}

function hasPlayableAudio(item: RealMediaItem | null): boolean {
  if (!item) return false;
  if (item.has_audio === false || item.has_vocalization === false) return false;
  if (isQuarantinedAudio(item)) return false;
  return Boolean(item.audio_url && item.audio_url.trim());
}

function formatDuration(sec?: number): string {
  if (typeof sec !== 'number' || !Number.isFinite(sec) || sec <= 0) return '';
  return `${sec.toFixed(1)}s`;
}

function shuffleItems<T>(arr: T[]): T[] {
  const copy = [...arr];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export const RealMediaExplorer: React.FC<RealMediaExplorerProps> = ({
  variant = 'preschool',
  defaultCategory = 'all',
  title,
  subtitle,
}) => {
  const { accent } = useLearnerPreferences();
  const isPreschool = variant === 'preschool';

  const [items, setItems] = useState<RealMediaItem[]>([]);
  const [dolphinSpotlights, setDolphinSpotlights] = useState<RealMediaItem[]>([]);
  const [coverageSummary, setCoverageSummary] = useState<CoverageSummaryResponse | null>(null);
  const [lightboxItem, setLightboxItem] = useState<RealMediaItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Filters & Pagination
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<UiCategoryKey>(() =>
    resolveInitialUiCategory(defaultCategory)
  );
  const [selectedSubcategory, setSelectedSubcategory] = useState<string>('all');
  const [selectedCefr, setSelectedCefr] = useState<string>('all');
  const [selectedAge, setSelectedAge] = useState<string>('all');
  const [mediaTypeFilter, setMediaTypeFilter] = useState<'all' | 'photo' | 'audio' | 'video'>('all');
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<24 | 36>(24);

  const [mode, setMode] = useState<'explore' | 'quiz'>('explore');
  const [activeId, setActiveId] = useState<string>('');
  const [stageView, setStageView] = useState<'photo' | 'video'>('photo');
  const [showAttributionDrawer, setShowAttributionDrawer] = useState(false);

  // Favorites & Notes persistence
  const [favoriteIds, setFavoriteIds] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(FAVORITES_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch {
      return [];
    }
  });

  const [notesById, setNotesById] = useState<Record<string, string>>(() => {
    try {
      const raw = localStorage.getItem(NOTES_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as Record<string, string>) : {};
    } catch {
      return {};
    }
  });
  const [noteDraft, setNoteDraft] = useState('');
  const [noteStatus, setNoteStatus] = useState<string | null>(null);

  // Reactive Audio State strictly from real <audio> events
  const [audioState, setAudioState] = useState<AudioPlaybackState>(() => zopaAudio.getState());
  const [lastAttemptedUrl, setLastAttemptedUrl] = useState<string>('');
  const [heardRealIds, setHeardRealIds] = useState<Record<string, boolean>>({});

  // Listening Discrimination Quiz state ("Nghe âm thanh -> Chọn hình đúng")
  const [quizPoolCategory, setQuizPoolCategory] = useState<'all' | 'animals' | 'environment'>('all');
  const [quizRound, setQuizRound] = useState(0);
  const [quizScore, setQuizScore] = useState(0);
  const [quizAttempts, setQuizAttempts] = useState(0);
  const [quizChoiceId, setQuizChoiceId] = useState<string | null>(null);
  const [quizOptions, setQuizOptions] = useState<RealMediaItem[]>([]);
  const [quizTarget, setQuizTarget] = useState<RealMediaItem | null>(null);

  useEffect(() => {
    const unsub = subscribeAudioState((st) => setAudioState(st));
    return () => {
      unsub();
      zopaAudio.stopAll();
    };
  }, []);

  const fetchMedia = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const params = new URLSearchParams({ category: 'all', page: '1', limit: '100' });
      let libRes: RealLibraryResponse;
      try {
        libRes = await apiGet<RealLibraryResponse>(`/api/media/real-library?${params.toString()}`);
      } catch {
        libRes = await apiGet<RealLibraryResponse>('/api/media/real-library?category=all');
      }

      let loaded = Array.isArray(libRes?.items) ? [...libRes.items] : [];
      const totalPages = Math.max(1, Number(libRes?.total_pages || 1));
      if (totalPages > 1) {
        const restCalls: Array<Promise<RealLibraryResponse>> = [];
        for (let p = 2; p <= Math.min(totalPages, 16); p += 1) {
          const nextParams = new URLSearchParams({
            category: 'all',
            page: String(p),
            limit: String(libRes.limit || 100),
          });
          restCalls.push(
            apiGet<RealLibraryResponse>(`/api/media/real-library?${nextParams.toString()}`).catch(
              () => ({ status: 'ok', category: 'all', total: 0, items: [] })
            )
          );
        }
        const pages = await Promise.all(restCalls);
        const seen = new Set(loaded.map((i) => i.content_id));
        for (const pg of pages) {
          for (const it of pg.items || []) {
            if (!seen.has(it.content_id)) {
              seen.add(it.content_id);
              loaded.push(it);
            }
          }
        }
      }

      const [dolphinRes, summaryRes] = await Promise.all([
        apiGet<{ items?: RealMediaItem[] }>('/api/media/dolphin-sounds').catch(() => ({ items: [] })),
        apiGet<CoverageSummaryResponse>('/api/media/coverage-summary').catch(() => null),
      ]);

      setItems(loaded);
      setCoverageSummary(summaryRes);
      const rawDolphinItems =
        Array.isArray(dolphinRes?.items) && dolphinRes.items.length > 0
          ? dolphinRes.items
          : loaded.filter((i) => i.category === 'dolphin' || i.subcategory === 'marine_mammals');
      setDolphinSpotlights(rawDolphinItems.filter(isDolphinBioItem));

      if (loaded.length > 0) {
        setActiveId((prev) =>
          prev && loaded.some((x) => x.content_id === prev) ? prev : loaded[0].content_id
        );
      }
    } catch (err) {
      setLoadError(
        err instanceof Error
          ? err.message
          : 'Không thể tải thư viện ảnh, video và âm thanh thật.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!lightboxItem) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setLightboxItem(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [lightboxItem]);

  useEffect(() => {
    void fetchMedia();
  }, [fetchMedia]);

  // Optional live server-side search query sync when searching if catalog is paginated
  const uiCategoryCounts = useMemo(() => {
    const map: Record<UiCategoryKey, number> = {
      all: items.length,
      animals: 0,
      nature: 0,
      transportation: 0,
      household: 0,
      school_study: 0,
      musical_instruments: 0,
      sports: 0,
      workplace_academic: 0,
    };
    for (const item of items) {
      const key = resolveUiCategory(item);
      map[key] += 1;
    }
    return map;
  }, [items]);

  const availableSubcategories = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of items) {
      if (selectedCategory !== 'all' && resolveUiCategory(item) !== selectedCategory) continue;
      const sk = resolveSubcategoryKey(item);
      counts.set(sk, (counts.get(sk) || 0) + 1);
    }
    return Array.from(counts.entries())
      .map(([id, count]) => ({
        id,
        label: SUBCATEGORY_LABEL_VI[id] || id,
        count,
      }))
      .sort((a, b) => b.count - a.count);
  }, [items, selectedCategory]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (selectedCategory !== 'all' && resolveUiCategory(item) !== selectedCategory) return false;
      if (selectedSubcategory !== 'all' && resolveSubcategoryKey(item) !== selectedSubcategory) return false;
      if (selectedCefr !== 'all') {
        const itemCefr = String(item.cefr || 'A1').toUpperCase();
        if (itemCefr !== selectedCefr.toUpperCase()) return false;
      }
      if (selectedAge !== 'all') {
        const itemAge = String(item.age_group || item.age_band || (resolveUiCategory(item) === 'workplace_academic' ? 'adult' : 'preschool')).toLowerCase();
        if (!itemAge.includes(selectedAge.toLowerCase())) return false;
      }
      if (mediaTypeFilter === 'photo' && !item.image_url) return false;
      if (mediaTypeFilter === 'audio' && !hasPlayableAudio(item)) return false;
      if (mediaTypeFilter === 'video' && !resolveVideoId(item)) return false;
      if (favoritesOnly && !favoriteIds.includes(item.content_id)) return false;
      if (q) {
        const hay = `${item.english} ${item.vietnamese} ${item.ipa} ${item.description_vi || ''} ${item.subcategory || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    items,
    searchQuery,
    selectedCategory,
    selectedSubcategory,
    selectedCefr,
    selectedAge,
    mediaTypeFilter,
    favoritesOnly,
    favoriteIds,
  ]);

  useEffect(() => {
    setPage(1);
  }, [searchQuery, selectedCategory, selectedSubcategory, selectedCefr, selectedAge, mediaTypeFilter, favoritesOnly, pageSize]);

  const totalPages = Math.max(1, Math.ceil(filteredItems.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedItems = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return filteredItems.slice(start, start + pageSize);
  }, [filteredItems, safePage, pageSize]);

  const activeItem = useMemo(() => {
    return (
      filteredItems.find((i) => i.content_id === activeId) ||
      pagedItems[0] ||
      items.find((i) => i.content_id === activeId) ||
      items[0] ||
      null
    );
  }, [filteredItems, pagedItems, items, activeId]);

  useEffect(() => {
    if (!activeItem) return;
    setNoteDraft(notesById[activeItem.content_id] || '');
    setNoteStatus(null);
    if (!resolveVideoId(activeItem) && stageView === 'video') {
      setStageView('photo');
    }
  }, [activeItem?.content_id, notesById, stageView]);

  const quizCandidates = useMemo(() => {
    const audioReady = items.filter((i) => hasPlayableAudio(i));
    if (quizPoolCategory === 'animals') {
      return audioReady.filter((i) => resolveUiCategory(i) === 'animals');
    }
    if (quizPoolCategory === 'environment') {
      return audioReady.filter((i) => resolveUiCategory(i) !== 'animals');
    }
    return audioReady;
  }, [items, quizPoolCategory]);

  const buildQuizQuestion = useCallback((pool: RealMediaItem[], excludeId?: string) => {
    if (pool.length < 2) {
      setQuizTarget(null);
      setQuizOptions([]);
      return;
    }
    const eligible =
      excludeId && pool.length > 2 ? pool.filter((x) => x.content_id !== excludeId) : pool;
    const target = eligible[Math.floor(Math.random() * eligible.length)];
    const distractors = shuffleItems(
      pool.filter((x) => x.content_id !== target.content_id)
    ).slice(0, 3);
    setQuizTarget(target);
    setQuizOptions(shuffleItems([target, ...distractors]));
    setQuizChoiceId(null);
  }, []);

  useEffect(() => {
    if (mode === 'quiz' && quizCandidates.length >= 2) {
      buildQuizQuestion(quizCandidates);
    }
  }, [mode, quizCandidates, buildQuizQuestion]);

  const handleToggleFavorite = useCallback((contentId: string) => {
    setFavoriteIds((prev) => {
      const next = prev.includes(contentId)
        ? prev.filter((x) => x !== contentId)
        : [contentId, ...prev];
      try {
        localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore storage quota errors
      }
      return next;
    });
  }, []);

  const handleSaveNote = useCallback(
    async (item: RealMediaItem) => {
      const trimmed = noteDraft.trim();
      const nextMap = { ...notesById };
      if (trimmed) nextMap[item.content_id] = trimmed;
      else delete nextMap[item.content_id];
      setNotesById(nextMap);
      try {
        localStorage.setItem(NOTES_STORAGE_KEY, JSON.stringify(nextMap));
      } catch {
        // ignore
      }
      if (trimmed) {
        try {
          await apiPost('/api/notes', {
            word_or_title: `${item.english} (${item.vietnamese})`,
            content: `${item.ipa} — ${trimmed}`,
            tags: 'real-media',
          });
          setNoteStatus('Đã lưu vào Sổ tay!');
        } catch {
          setNoteStatus('Đã lưu ghi chú cục bộ!');
        }
      } else {
        setNoteStatus('Đã xóa ghi chú.');
      }
    },
    [noteDraft, notesById]
  );

  const handlePlayWord = useCallback(
    async (item: RealMediaItem, targetAccent: 'UK' | 'US', rate = 1.0) => {
      setLastAttemptedUrl('');
      await zopaAudio.playWord(item.english, targetAccent, rate);
      zopaBus.emitEvent('discovering', { realMediaWord: item.english });
    },
    []
  );

  const handlePlayRealSound = useCallback(async (item: RealMediaItem) => {
    if (!hasPlayableAudio(item)) return;
    const current = zopaAudio.getState();
    if (current.playing && current.currentUrl === item.audio_url) {
      zopaAudio.pause();
      return;
    }
    if (current.status === 'paused' && current.currentUrl === item.audio_url) {
      await zopaAudio.resume();
      return;
    }
    setLastAttemptedUrl(item.audio_url);
    setHeardRealIds((prev) => ({ ...prev, [item.content_id]: true }));
    await zopaAudio.playUrl(item.audio_url, {
      mediaTitle: `${item.english} (${resolveVocalizationLabel(item)})`,
      mediaKind: 'natural_sound',
    });
    zopaBus.emitEvent('discovering', { realMediaSound: item.content_id });
  }, []);

  const handleQuizPick = useCallback(
    (picked: RealMediaItem) => {
      if (!quizTarget || quizChoiceId) return;
      setQuizChoiceId(picked.content_id);
      setQuizAttempts((n) => n + 1);
      if (picked.content_id === quizTarget.content_id) {
        setQuizScore((s) => s + 1);
        zopaBus.emitEvent('correct_answer', { quiz: 'real_media', item: quizTarget.english });
      }
    },
    [quizTarget, quizChoiceId]
  );

  const handleNextQuiz = useCallback(() => {
    const prevId = quizTarget?.content_id;
    setQuizRound((r) => r + 1);
    buildQuizQuestion(quizCandidates, prevId);
  }, [quizTarget, quizCandidates, buildQuizQuestion]);

  const heardCount = Object.values(heardRealIds).filter(Boolean).length;

  // Truthful coverage counters with graceful fallback to client counts
  const clientVerifiedAudios = useMemo(() => items.filter(hasPlayableAudio).length, [items]);
  const clientPlayableVideos = useMemo(
    () => items.filter((i) => Boolean(resolveVideoId(i))).length,
    [items]
  );
  const clientQuarantinedAudios = useMemo(
    () => items.filter((i) => isQuarantinedAudio(i)).length,
    [items]
  );
  const clientNoAudioCount = useMemo(
    () => items.filter((i) => !hasPlayableAudio(i)).length,
    [items]
  );

  const importedCount = coverageSummary?.imported_items ?? items.length;
  const verifiedCategoryAudios = coverageSummary?.verified_category_audios ?? clientVerifiedAudios;
  const audiblyReviewedCount = coverageSummary?.audibly_reviewed_count ?? 0;
  const rmsUnreviewedCount =
    coverageSummary?.rms_trimmed_count ??
    Math.max(0, verifiedCategoryAudios - audiblyReviewedCount);
  const playableVideosCount = coverageSummary?.playable_videos ?? clientPlayableVideos;
  const quarantinedAudiosCount = coverageSummary?.quarantined_audios ?? clientQuarantinedAudios;
  const quarantinedOrNoAudioCount = Math.max(clientNoAudioCount, quarantinedAudiosCount);

  const isBrowsingDolphin =
    selectedSubcategory === 'marine_mammals' ||
    selectedSubcategory === 'dolphin' ||
    searchQuery.trim().toLowerCase().includes('dolphin') ||
    searchQuery.trim().toLowerCase().includes('cá heo');
  const hasActiveFilter =
    selectedCategory !== 'all' ||
    selectedSubcategory !== 'all' ||
    searchQuery.trim() !== '' ||
    favoritesOnly;
  const showDolphinBanner = dolphinSpotlights.length > 0 && (!hasActiveFilter || isBrowsingDolphin);

  const activeVideoId = resolveVideoId(activeItem);
  const activeHasAudio = hasPlayableAudio(activeItem);
  const activeIsQuarantined = isQuarantinedAudio(activeItem);
  const isPlayingActiveAudio =
    Boolean(activeItem?.audio_url) &&
    audioState.playing &&
    audioState.currentUrl === activeItem?.audio_url;
  const isLoadingActiveAudio =
    Boolean(activeItem?.audio_url) &&
    audioState.loading &&
    audioState.currentUrl === activeItem?.audio_url;
  const isPausedActiveAudio =
    Boolean(activeItem?.audio_url) &&
    audioState.status === 'paused' &&
    audioState.currentUrl === activeItem?.audio_url;
  const isErrorActiveAudio =
    Boolean(activeItem?.audio_url) &&
    audioState.status === 'error' &&
    lastAttemptedUrl === activeItem?.audio_url;

  return (
    <div className="w-full max-w-full space-y-5 overflow-x-hidden">
      {/* Full-Width Explorer Header + Mode Switch */}
      <section className="aurora-glass w-full rounded-3xl p-4 sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 space-y-1.5">
            <div className="inline-flex flex-wrap items-center gap-2 rounded-full bg-teal-600/12 px-3 py-1 text-xs font-extrabold text-teal-800 dark:bg-teal-400/15 dark:text-teal-200">
              <ShieldCheck className="h-4 w-4 shrink-0 text-teal-600 dark:text-teal-300" />
              <span>
                Kho Ảnh thật · Âm thanh tự nhiên · Video học liệu (CC0 / Public Domain / CC BY)
              </span>
            </div>
            <h2 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl dark:text-white">
              {title ||
                (isPreschool
                  ? 'Khám phá Động vật, Thiên nhiên & Âm thanh Thật'
                  : 'Kho Học Liệu Ảnh Thật, Âm Thanh Tự Nhiên & Video Thực Tế')}
            </h2>
            <p className="text-xs leading-relaxed text-slate-600 sm:text-sm dark:text-slate-300">
              {subtitle ||
                'Không gian toàn màn hình: ảnh chụp thực tế tách bạch rõ với phát âm UK/US/Chậm, âm thanh tự nhiên (không dùng TTS cho tiếng động vật), và video học liệu.'}
            </p>
            <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px] font-extrabold">
              <span className="aurora-glass-pill px-2.5 py-1 text-slate-800 dark:text-slate-100">
                Đã nhập: {importedCount}
              </span>
              <span className="aurora-glass-pill px-2.5 py-1 text-teal-800 dark:text-teal-200">
                Âm thanh xác minh danh mục: {verifiedCategoryAudios}
              </span>
              <span className="aurora-glass-pill px-2.5 py-1 text-amber-800 dark:text-amber-200">
                Tự cắt RMS (chưa nghe kiểm tra thủ công): {rmsUnreviewedCount}
              </span>
              <span className="aurora-glass-pill px-2.5 py-1 text-indigo-800 dark:text-indigo-200">
                Có Video: {playableVideosCount}
              </span>
              <span className="aurora-glass-pill px-2.5 py-1 text-rose-700 dark:text-rose-200">
                Đã cách ly / chưa có âm thanh: {quarantinedOrNoAudioCount}
              </span>
              <span className="aurora-glass-pill px-2.5 py-1 text-emerald-800 dark:text-emerald-200">
                Đã nghe: {heardCount} · Yêu thích: {favoriteIds.length}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                zopaAudio.stopAll();
                setMode('explore');
              }}
              className={`min-h-[44px] rounded-2xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                mode === 'explore'
                  ? 'bg-gradient-to-r from-teal-600 to-indigo-600 text-white shadow-sm'
                  : 'bg-white/80 text-slate-700 hover:bg-white dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              Khám phá đa phương thức
            </button>
            <button
              type="button"
              onClick={() => {
                zopaAudio.stopAll();
                setMode('quiz');
              }}
              className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl px-4 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                mode === 'quiz'
                  ? 'bg-gradient-to-r from-amber-500 to-orange-500 text-white shadow-sm'
                  : 'bg-white/80 text-slate-700 hover:bg-white dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              <Sparkles className="h-4 w-4" />
              Nghe → Chọn hình
            </button>
          </div>
        </div>
      </section>

      {loading && (
        <div className="surface-paper flex items-center justify-center gap-2 rounded-3xl p-10 text-sm font-bold text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-teal-600" />
          <span>Đang tải thư viện ảnh thật, âm thanh thật và video kiểm chứng...</span>
        </div>
      )}

      {!loading && loadError && (
        <div className="surface-paper flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-rose-200 p-5 text-sm text-rose-700 dark:border-rose-800 dark:text-rose-300">
          <span>{loadError}</span>
          <button
            type="button"
            onClick={() => void fetchMedia()}
            className={`inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-extrabold text-white ${FOCUS_RING}`}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Thử lại
          </button>
        </div>
      )}

      {!loading && !loadError && items.length === 0 && (
        <div className="surface-paper rounded-3xl p-8 text-center text-sm text-slate-500">
          Chưa có tệp media thật nào trong danh mục.
        </div>
      )}

      {/* ==================================================================== */}
      {/* MODE 1: FULL-WIDTH EXPLORER + SPLIT ACTIVE DETAIL STAGE              */}
      {/* ==================================================================== */}
      {!loading && !loadError && items.length > 0 && mode === 'explore' && (
        <div className="w-full space-y-5">
          {/* Full-Width Search & Filter Bar */}
          <section className="surface-paper w-full space-y-3 rounded-3xl p-4 sm:p-5 shadow-sm">
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-12">
              {/* Search Bar */}
              <div className="relative lg:col-span-4">
                <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Tìm từ tiếng Anh, nghĩa Việt, loài..."
                  className={`min-h-[42px] w-full rounded-2xl border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs font-semibold text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white ${FOCUS_RING}`}
                />
              </div>

              {/* Subcategory / Species Dropdown */}
              <div className="lg:col-span-2">
                <select
                  aria-label="Lọc theo nhóm loài hoặc chủ đề"
                  value={selectedSubcategory}
                  onChange={(e) => setSelectedSubcategory(e.target.value)}
                  className={`min-h-[42px] w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                >
                  <option value="all">Tất cả nhóm ({filteredItems.length})</option>
                  {availableSubcategories.map((sub) => (
                    <option key={sub.id} value={sub.id}>
                      {sub.label} ({sub.count})
                    </option>
                  ))}
                </select>
              </div>

              {/* CEFR Filter */}
              <div className="lg:col-span-2">
                <select
                  aria-label="Lọc theo trình độ CEFR"
                  value={selectedCefr}
                  onChange={(e) => setSelectedCefr(e.target.value)}
                  className={`min-h-[42px] w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                >
                  <option value="all">Mọi CEFR</option>
                  <option value="Pre-A1">Pre-A1</option>
                  <option value="A1">A1</option>
                  <option value="A2">A2</option>
                  <option value="B1">B1</option>
                  <option value="B2">B2</option>
                </select>
              </div>

              {/* Age Filter */}
              <div className="lg:col-span-2">
                <select
                  aria-label="Lọc theo độ tuổi"
                  value={selectedAge}
                  onChange={(e) => setSelectedAge(e.target.value)}
                  className={`min-h-[42px] w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                >
                  <option value="all">Mọi độ tuổi</option>
                  <option value="preschool">Mầm non (3–6)</option>
                  <option value="primary">Tiểu học (6–10)</option>
                  <option value="secondary">THCS–THPT</option>
                  <option value="adult">Học thuật / Pro</option>
                </select>
              </div>

              {/* Media Type + Favorites */}
              <div className="flex items-center gap-2 lg:col-span-2">
                <select
                  aria-label="Lọc theo loại media"
                  value={mediaTypeFilter}
                  onChange={(e) =>
                    setMediaTypeFilter(e.target.value as 'all' | 'photo' | 'audio' | 'video')
                  }
                  className={`min-h-[42px] min-w-0 flex-1 rounded-2xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                >
                  <option value="all">Tất cả Media</option>
                  <option value="photo">Ảnh thật</option>
                  <option value="audio">Âm thanh thật</option>
                  <option value="video">Có Video</option>
                </select>
                <button
                  type="button"
                  onClick={() => setFavoritesOnly((v) => !v)}
                  aria-pressed={favoritesOnly}
                  title="Chỉ xem mục đã yêu thích"
                  className={`inline-flex min-h-[42px] shrink-0 items-center gap-1 rounded-2xl border px-3 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                    favoritesOnly
                      ? 'border-rose-500 bg-rose-500 text-white'
                      : 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  <Heart className={`h-3.5 w-3.5 ${favoritesOnly ? 'fill-current' : ''}`} />
                  <span className="hidden sm:inline">{favoriteIds.length}</span>
                </button>
              </div>
            </div>

            {/* Category Pills */}
            <div className="flex flex-wrap items-center gap-1.5">
              {UI_CATEGORY_PILLS.map((cat) => {
                const active = selectedCategory === cat.id;
                const count = uiCategoryCounts[cat.id] || 0;
                return (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => {
                      setSelectedCategory(cat.id);
                      setSelectedSubcategory('all');
                    }}
                    className={`min-h-[36px] rounded-full px-3.5 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'bg-teal-600 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-700 hover:bg-teal-50 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {cat.label} ({count})
                  </button>
                );
              })}
            </div>
          </section>

          {/* Dolphin & Marine Bioacoustics Highlight Strip (hidden when filtering outside dolphin/marine_mammals) */}
          {showDolphinBanner && (
            <section className="surface-paper w-full rounded-3xl border border-cyan-200/80 p-3.5 dark:border-cyan-800/50">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5">
                <div className="flex items-center gap-2">
                  <Waves className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-900 dark:text-white">
                    Cá heo &amp; Âm thanh Đại dương Thật (Không dùng TTS)
                  </h3>
                </div>
                <span className="rounded-full bg-cyan-500/12 px-2.5 py-0.5 text-[11px] font-bold text-cyan-800 dark:text-cyan-200">
                  {dolphinSpotlights.length} bản ghi sinh học biển
                </span>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {dolphinSpotlights.slice(0, 6).map((d) => {
                  const canPlayD = hasPlayableAudio(d);
                  const playingD = canPlayD && audioState.playing && audioState.currentUrl === d.audio_url;
                  const loadingD = canPlayD && audioState.loading && audioState.currentUrl === d.audio_url;
                  return (
                    <div
                      key={d.content_id}
                      onClick={() => {
                        setActiveId(d.content_id);
                        setStageView('photo');
                      }}
                      className={`flex cursor-pointer items-center justify-between gap-2 rounded-2xl border p-2 transition-colors ${
                        activeItem?.content_id === d.content_id
                          ? 'border-cyan-500 bg-cyan-50/90 dark:bg-cyan-950/40'
                          : 'border-transparent bg-cyan-50/50 hover:border-cyan-300 dark:bg-slate-800/70'
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <img
                          src={d.image_url}
                          alt={d.english}
                          className="h-11 w-11 shrink-0 rounded-xl object-cover object-[center_20%]"
                        />
                        <div className="min-w-0">
                          <div className="truncate text-xs font-extrabold text-slate-900 dark:text-white">
                            {d.english} · {d.vietnamese}
                          </div>
                          <div className="truncate text-[10px] text-slate-500 dark:text-slate-400">
                            {resolveVocalizationLabel(d)} · {d.audio_license || d.image_license || d.license}
                          </div>
                        </div>
                      </div>
                      {canPlayD ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setActiveId(d.content_id);
                            void handlePlayRealSound(d);
                          }}
                          className={`inline-flex min-h-[34px] shrink-0 items-center gap-1 rounded-xl px-2.5 text-[11px] font-extrabold text-white ${FOCUS_RING} ${
                            playingD ? 'bg-rose-600' : 'bg-cyan-600 hover:bg-cyan-700'
                          }`}
                        >
                          {loadingD ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : playingD ? (
                            <Pause className="h-3.5 w-3.5" />
                          ) : (
                            <Play className="h-3.5 w-3.5" />
                          )}
                          <span>{loadingD ? 'Tải' : playingD ? 'Dừng' : 'Nghe'}</span>
                        </button>
                      ) : (
                        <span className="shrink-0 rounded-lg bg-slate-200 px-2 py-1 text-[10px] font-bold text-slate-600 dark:bg-slate-700 dark:text-slate-300">
                          Cách ly
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* MAIN FULL-WIDTH SPLIT WORKSPACE: LEFT CATALOG GRID + RIGHT SPLIT ACTIVE DETAIL STAGE */}
          <div className="grid w-full grid-cols-1 items-start gap-4 xl:grid-cols-12">
            {/* LEFT PANEL: Paginated Grid Browser */}
            <section className="surface-paper flex min-w-0 flex-col justify-between space-y-3 rounded-3xl p-3.5 sm:p-4 shadow-sm xl:col-span-5">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                    Danh sách ({filteredItems.length} mục)
                  </span>
                  <div className="flex items-center gap-1.5 text-[11px] font-bold">
                    <span className="text-slate-500">Hiển thị:</span>
                    {([24, 36] as const).map((sz) => (
                      <button
                        key={sz}
                        type="button"
                        onClick={() => setPageSize(sz)}
                        className={`rounded-lg px-2 py-1 font-mono ${FOCUS_RING} ${
                          pageSize === sz
                            ? 'bg-teal-600 text-white'
                            : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                        }`}
                      >
                        {sz}
                      </button>
                    ))}
                  </div>
                </div>

                {pagedItems.length === 0 ? (
                  <div className="rounded-2xl bg-slate-50 p-8 text-center text-xs font-semibold text-slate-500 dark:bg-slate-800/60">
                    Không tìm thấy mục nào phù hợp bộ lọc hiện tại.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-2">
                    {pagedItems.map((item) => {
                      const isActive = activeItem?.content_id === item.content_id;
                      const isFav = favoriteIds.includes(item.content_id);
                      const hasAud = hasPlayableAudio(item);
                      const hasVid = Boolean(resolveVideoId(item));
                      const playingThis =
                        audioState.playing && audioState.currentUrl === item.audio_url;

                      return (
                        <div
                          key={item.content_id}
                          role="button"
                          tabIndex={0}
                          onClick={() => {
                            setActiveId(item.content_id);
                            setStageView('photo');
                          }}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              setActiveId(item.content_id);
                              setStageView('photo');
                            }
                          }}
                          className={`group relative flex cursor-pointer flex-col overflow-hidden rounded-2xl border-2 text-left transition-all ${FOCUS_RING} ${
                            isActive
                              ? 'border-teal-500 bg-teal-50/40 shadow-md dark:border-teal-400 dark:bg-teal-950/30'
                              : 'border-slate-200/80 bg-white hover:border-teal-300 dark:border-slate-700/80 dark:bg-slate-900/60'
                          }`}
                        >
                          <div className="relative h-24 w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
                            <img
                              src={item.image_url}
                              alt={`${item.english} — ${item.vietnamese}`}
                              loading="lazy"
                              className="h-full w-full object-cover object-[center_20%] transition-transform duration-300 group-hover:scale-105"
                            />
                            <button
                              type="button"
                              aria-label={`Yêu thích ${item.english}`}
                              onClick={(e) => {
                                e.stopPropagation();
                                handleToggleFavorite(item.content_id);
                              }}
                              className={`absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-slate-900/65 text-white backdrop-blur-sm hover:bg-rose-600 ${FOCUS_RING}`}
                            >
                              <Heart
                                className={`h-3.5 w-3.5 ${isFav ? 'fill-rose-400 text-rose-400' : ''}`}
                              />
                            </button>
                            <div className="absolute bottom-1.5 left-1.5 flex flex-wrap gap-1">
                              {hasAud ? (
                                <span
                                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-extrabold text-white backdrop-blur-sm ${
                                    playingThis ? 'bg-rose-600/90' : 'bg-slate-900/75'
                                  }`}
                                >
                                  <Headphones className="h-2.5 w-2.5" />
                                  {resolveVocalizationLabel(item)}
                                </span>
                              ) : isQuarantinedAudio(item) ? (
                                <span className="inline-flex items-center gap-1 rounded-full bg-amber-900/85 px-2 py-0.5 text-[10px] font-bold text-amber-100">
                                  <VolumeX className="h-2.5 w-2.5" />
                                  Âm thanh cách ly
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 rounded-full bg-slate-800/80 px-2 py-0.5 text-[10px] font-bold text-slate-200">
                                  <VolumeX className="h-2.5 w-2.5" />
                                  Không tiếng kêu
                                </span>
                              )}
                              {hasVid && (
                                <span className="inline-flex items-center gap-0.5 rounded-full bg-indigo-600/90 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                  <Film className="h-2.5 w-2.5" />
                                  Video
                                </span>
                              )}
                            </div>
                          </div>
                          <div className="p-2">
                            <div className="truncate text-sm font-extrabold text-slate-900 dark:text-white">
                              {item.english}
                            </div>
                            <div className="truncate text-[11px] font-semibold text-teal-700 dark:text-teal-300">
                              {item.vietnamese}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Clean Pagination Controls */}
              {totalPages > 1 && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3 text-xs dark:border-slate-700">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className={`inline-flex min-h-[36px] items-center gap-1 rounded-xl border border-slate-200 px-3 font-bold disabled:opacity-40 dark:border-slate-700 ${FOCUS_RING}`}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Trước
                  </button>
                  <span className="font-mono font-bold text-slate-600 dark:text-slate-300">
                    Trang {safePage} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className={`inline-flex min-h-[36px] items-center gap-1 rounded-xl border border-slate-200 px-3 font-bold disabled:opacity-40 dark:border-slate-700 ${FOCUS_RING}`}
                  >
                    Sau
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
            </section>

            {/* RIGHT PANEL: DESKTOP SPLIT ACTIVE DETAIL STAGE (LEFT Media, RIGHT Learning Controls) */}
            <section className="surface-paper min-w-0 rounded-3xl p-4 sm:p-5 shadow-sm xl:col-span-7">
              {activeItem ? (
                <div className="grid grid-cols-1 items-start gap-4 md:grid-cols-12">
                  {/* STAGE LEFT: High-Res Photo OR Playable Video + Transparent License Pills */}
                  <div className="min-w-0 space-y-2.5 md:col-span-7">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs font-extrabold dark:border-slate-700 dark:bg-slate-800">
                        <button
                          type="button"
                          onClick={() => setStageView('photo')}
                          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${FOCUS_RING} ${
                            stageView === 'photo'
                              ? 'bg-teal-600 text-white shadow-xs'
                              : 'text-slate-700 dark:text-slate-200'
                          }`}
                        >
                          <ImageIcon className="h-3.5 w-3.5" />
                          Ảnh thật
                        </button>
                        {activeVideoId ? (
                          <button
                            type="button"
                            onClick={() => setStageView('video')}
                            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${FOCUS_RING} ${
                              stageView === 'video'
                                ? 'bg-indigo-600 text-white shadow-xs'
                                : 'text-slate-700 dark:text-slate-200'
                            }`}
                          >
                            <Film className="h-3.5 w-3.5" />
                            Xem video
                          </button>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-semibold text-slate-400">
                            <Film className="h-3.5 w-3.5" />
                            Chưa có video
                          </span>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-1 text-[10px] font-extrabold text-emerald-800 dark:text-emerald-200">
                          <ShieldCheck className="h-3 w-3" />
                          Ảnh: {activeItem.image_license || activeItem.license}
                        </span>
                        {(activeHasAudio || activeItem.audio_license) && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/15 px-2.5 py-1 text-[10px] font-extrabold text-sky-800 dark:text-sky-200">
                            <Headphones className="h-3 w-3" />
                            Âm thanh: {activeItem.audio_license || activeItem.license}
                          </span>
                        )}
                      </div>
                    </div>

                    {stageView === 'video' && activeVideoId ? (
                      <div className="aspect-video w-full overflow-hidden rounded-2xl border border-indigo-200 bg-slate-950 shadow-md dark:border-indigo-900">
                        <iframe
                          title={activeItem.video_title || activeItem.english}
                          src={resolveVideoEmbedSrc(activeItem, activeVideoId)}
                          className="h-full w-full"
                          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                          allowFullScreen
                        />
                      </div>
                    ) : (
                      <div className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-800">
                        <img
                          src={activeItem.image_url}
                          alt={`${activeItem.english} — ${activeItem.vietnamese}`}
                          onClick={() => setLightboxItem(activeItem)}
                          className="aspect-[16/11] w-full cursor-zoom-in object-cover object-[center_20%]"
                        />
                        <span className="absolute bottom-3 left-3 rounded-full bg-slate-900/75 px-3 py-1 text-[11px] font-extrabold text-white backdrop-blur-sm">
                          {SUBCATEGORY_LABEL_VI[resolveSubcategoryKey(activeItem)] || activeItem.category}
                        </span>
                        <button
                          type="button"
                          onClick={() => setLightboxItem(activeItem)}
                          aria-label={`Phóng to ảnh ${activeItem.english}`}
                          className={`absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-full bg-slate-900/75 px-2.5 py-1 text-[11px] font-extrabold text-white backdrop-blur-sm hover:bg-teal-600 ${FOCUS_RING}`}
                        >
                          <ZoomIn className="h-3.5 w-3.5" />
                          <span>Phóng to</span>
                        </button>
                      </div>
                    )}

                    {/* Separate Image & Audio License / Attribution Pill */}
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-slate-50 px-3.5 py-2 text-[11px] text-slate-600 dark:bg-slate-800/70 dark:text-slate-300">
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <div className="truncate">
                          <strong>Ảnh:</strong> {activeItem.image_creator || activeItem.creator} ({activeItem.image_license || activeItem.license})
                        </div>
                        {(activeHasAudio || activeItem.audio_license) && (
                          <div className="truncate">
                            <strong>Âm thanh:</strong> {activeItem.audio_creator || activeItem.creator} ({activeItem.audio_license || activeItem.license})
                          </div>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowAttributionDrawer((v) => !v)}
                        aria-expanded={showAttributionDrawer}
                        className={`inline-flex shrink-0 items-center gap-1 font-extrabold text-indigo-600 hover:underline dark:text-indigo-300 ${FOCUS_RING}`}
                      >
                        <span>Nguồn &amp; Transcript</span>
                        {showAttributionDrawer ? (
                          <ChevronUp className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronDown className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>

                    {showAttributionDrawer && (
                      <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/80 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                        <div className="font-bold text-slate-800 dark:text-slate-100">
                          Chi tiết xác thực &amp; Ghi công nguồn mở
                        </div>
                        <p className="text-[11px] leading-relaxed text-slate-600 dark:text-slate-300">
                          {activeItem.attribution}
                        </p>
                        {activeItem.sha256 && (
                          <div className="truncate font-mono text-[10px] text-slate-500">
                            SHA-256: {activeItem.sha256}
                          </div>
                        )}
                        {(activeItem.transcript || activeItem.transcript_vi) && (
                          <div className="space-y-1 border-t border-slate-200 pt-2 dark:border-slate-700">
                            <div className="font-bold text-slate-700 dark:text-slate-200">Transcript</div>
                            {activeItem.transcript && <p className="text-[11px]">{activeItem.transcript}</p>}
                            {activeItem.transcript_vi && (
                              <p className="text-[11px] italic text-slate-500">{activeItem.transcript_vi}</p>
                            )}
                          </div>
                        )}
                        {!isPreschool && activeItem.source_url && (
                          <a
                            href={activeItem.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 font-extrabold text-indigo-600 hover:underline dark:text-indigo-300"
                          >
                            Xem hồ sơ Wikimedia Commons <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    )}
                  </div>

                  {/* STAGE RIGHT: Word, Vietnamese Meaning, IPA, Separated Controls, Bookmark & Notes */}
                  <div className="min-w-0 space-y-3 md:col-span-5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="text-2xl font-black tracking-tight text-slate-900 sm:text-3xl dark:text-white">
                          {activeItem.english}
                        </h3>
                        <div className="mt-0.5 font-mono text-sm font-bold text-indigo-600 dark:text-indigo-300">
                          {activeItem.ipa}
                        </div>
                        <div className="mt-0.5 text-base font-extrabold text-teal-700 dark:text-teal-300">
                          {activeItem.vietnamese}
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => handleToggleFavorite(activeItem.content_id)}
                        aria-label="Lưu vào yêu thích"
                        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl border transition-colors ${FOCUS_RING} ${
                          favoriteIds.includes(activeItem.content_id)
                            ? 'border-rose-400 bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-300'
                            : 'border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                        }`}
                      >
                        {favoriteIds.includes(activeItem.content_id) ? (
                          <BookmarkCheck className="h-5 w-5" />
                        ) : (
                          <Bookmark className="h-5 w-5" />
                        )}
                      </button>
                    </div>

                    {activeItem.description_vi && (
                      <p className="rounded-2xl bg-slate-50 p-2.5 text-xs leading-relaxed text-slate-600 dark:bg-slate-800/70 dark:text-slate-300">
                        {activeItem.description_vi}
                      </p>
                    )}

                    {/* Separated Pronunciation Controls: Phát âm UK / Phát âm US / Phát âm chậm */}
                    <div className="space-y-1.5">
                      <div className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                        Phát âm từ vựng tiếng Anh
                      </div>
                      <div className="grid grid-cols-3 gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handlePlayWord(activeItem, 'UK', 1.0)}
                          className={`inline-flex min-h-[40px] items-center justify-center gap-1 rounded-xl bg-indigo-600 px-2 text-[11px] font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-3.5 w-3.5 shrink-0" />
                          <span>Phát âm UK</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handlePlayWord(activeItem, 'US', 1.0)}
                          className={`inline-flex min-h-[40px] items-center justify-center gap-1 rounded-xl bg-sky-600 px-2 text-[11px] font-extrabold text-white hover:bg-sky-700 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-3.5 w-3.5 shrink-0" />
                          <span>Phát âm US</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handlePlayWord(activeItem, accent, 0.7)}
                          className={`inline-flex min-h-[40px] items-center justify-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50 px-2 text-[11px] font-extrabold text-indigo-800 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-3.5 w-3.5 shrink-0" />
                          <span>Phát âm chậm</span>
                        </button>
                      </div>
                    </div>

                    {/* Separated Authentic Real Sound + Stop + Watch Video Controls */}
                    <div className="space-y-2 rounded-2xl border border-teal-200/80 bg-teal-50/50 p-3 dark:border-teal-800/60 dark:bg-teal-950/25">
                      <div className="flex items-center justify-between gap-2 text-[11px] font-extrabold text-teal-800 dark:text-teal-200">
                        <span className="inline-flex items-center gap-1">
                          <Headphones className="h-3.5 w-3.5" />
                          Âm thanh tự nhiên &amp; Video
                        </span>
                        {activeHasAudio && (
                          <span className="font-mono text-[10px]">
                            {resolveVocalizationLabel(activeItem)}
                            {(activeItem.audio_duration_sec || activeItem.trimmed_duration_sec || activeItem.duration_sec)
                              ? ` · ${formatDuration(activeItem.audio_duration_sec || activeItem.trimmed_duration_sec || activeItem.duration_sec)}`
                              : ''}
                          </span>
                        )}
                      </div>

                      {activeHasAudio ? (
                        <div className="space-y-2">
                          <div className="flex flex-wrap gap-1.5">
                            <button
                              type="button"
                              onClick={() => void handlePlayRealSound(activeItem)}
                              className={`inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-xl px-3 text-xs font-extrabold text-white transition-colors ${FOCUS_RING} ${
                                isPlayingActiveAudio
                                  ? 'bg-amber-600 hover:bg-amber-700'
                                  : 'bg-teal-600 hover:bg-teal-700'
                              }`}
                            >
                              {isLoadingActiveAudio ? (
                                <>
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                  <span>Đang tải...</span>
                                </>
                              ) : isPlayingActiveAudio ? (
                                <>
                                  <Pause className="h-4 w-4" />
                                  <span>Tạm dừng</span>
                                </>
                              ) : isPausedActiveAudio ? (
                                <>
                                  <Play className="h-4 w-4" />
                                  <span>Tiếp tục</span>
                                </>
                              ) : (
                                <>
                                  <Headphones className="h-4 w-4" />
                                  <span>Nghe tiếng thật</span>
                                </>
                              )}
                            </button>

                            <button
                              type="button"
                              onClick={() => zopaAudio.stopAll()}
                              className={`inline-flex min-h-[42px] items-center justify-center gap-1 rounded-xl bg-rose-600 px-3 text-xs font-extrabold text-white hover:bg-rose-700 ${FOCUS_RING}`}
                              title="Dừng ngay mọi âm thanh"
                            >
                              <Square className="h-3.5 w-3.5 fill-current" />
                              <span>Dừng</span>
                            </button>

                            {activeVideoId && (
                              <button
                                type="button"
                                onClick={() => setStageView((v) => (v === 'video' ? 'photo' : 'video'))}
                                className={`inline-flex min-h-[42px] items-center justify-center gap-1 rounded-xl bg-indigo-600 px-3 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                              >
                                <Film className="h-3.5 w-3.5" />
                                <span>{stageView === 'video' ? 'Xem ảnh' : 'Xem video'}</span>
                              </button>
                            )}
                          </div>

                          {(isPlayingActiveAudio || isPausedActiveAudio) && audioState.duration > 0 && (
                            <div className="space-y-1">
                              <input
                                type="range"
                                aria-label="Tiến độ âm thanh"
                                min={0}
                                max={audioState.duration}
                                step={0.1}
                                value={Math.min(audioState.currentTime, audioState.duration)}
                                onChange={(e) => zopaAudio.seek(parseFloat(e.target.value))}
                                className="h-1.5 w-full accent-teal-600"
                              />
                              <div className="flex items-center justify-between font-mono text-[10px] text-slate-500">
                                <span>
                                  {audioState.currentTime.toFixed(1)}s / {audioState.duration.toFixed(1)}s
                                </span>
                                <button
                                  type="button"
                                  onClick={() => void zopaAudio.replay()}
                                  className="inline-flex items-center gap-1 font-bold text-teal-700 hover:underline dark:text-teal-300"
                                >
                                  <RotateCcw className="h-3 w-3" />
                                  Nghe lại
                                </button>
                              </div>
                            </div>
                          )}

                          {isErrorActiveAudio && (
                            <div className="flex items-center justify-between gap-2 rounded-xl bg-rose-50 px-3 py-2 text-[11px] font-bold text-rose-700 dark:bg-rose-950/50 dark:text-rose-200">
                              <span>{audioState.error || 'Lỗi phát âm thanh.'}</span>
                              <button
                                type="button"
                                onClick={() => void zopaAudio.retry()}
                                className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1 text-[10px] text-white"
                              >
                                <RefreshCw className="h-3 w-3" />
                                Thử lại
                              </button>
                            </div>
                          )}
                        </div>
                      ) : (
                        <div className="space-y-2">
                          <div className="rounded-xl border border-dashed border-amber-300 bg-white/85 px-3 py-2 text-center text-xs font-bold text-slate-600 dark:border-amber-800/70 dark:bg-slate-900/50 dark:text-slate-300">
                            {activeIsQuarantined
                              ? 'Âm thanh đã bị cách ly do sai lệch ngữ nghĩa — tạm khóa phát để đảm bảo chính xác.'
                              : activeItem.missing_media_reason || 'Mục này chưa có bản ghi âm thanh thật.'}
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <button
                              type="button"
                              onClick={() => zopaAudio.stopAll()}
                              className={`inline-flex min-h-[38px] items-center justify-center gap-1 rounded-xl bg-rose-600 px-3 text-xs font-extrabold text-white hover:bg-rose-700 ${FOCUS_RING}`}
                            >
                              <Square className="h-3.5 w-3.5 fill-current" />
                              <span>Dừng</span>
                            </button>
                            {activeVideoId && (
                              <button
                                type="button"
                                onClick={() => setStageView((v) => (v === 'video' ? 'photo' : 'video'))}
                                className={`inline-flex min-h-[38px] flex-1 items-center justify-center gap-1 rounded-xl bg-indigo-600 px-3 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                              >
                                <Film className="h-3.5 w-3.5" />
                                <span>{stageView === 'video' ? 'Xem ảnh' : 'Xem video'}</span>
                              </button>
                            )}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Quick Bookmark & Personal Note */}
                    <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-800/50">
                      <div className="flex items-center justify-between text-[11px] font-extrabold text-slate-600 dark:text-slate-300">
                        <span className="inline-flex items-center gap-1">
                          <StickyNote className="h-3.5 w-3.5 text-amber-500" />
                          Ghi chú từ vựng nhanh
                        </span>
                        {noteStatus && (
                          <span className="text-emerald-600 dark:text-emerald-400">{noteStatus}</span>
                        )}
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={noteDraft}
                          onChange={(e) => setNoteDraft(e.target.value)}
                          placeholder="Ghi mẹo nhớ từ hoặc phát âm..."
                          className={`min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white ${FOCUS_RING}`}
                        />
                        <button
                          type="button"
                          onClick={() => void handleSaveNote(activeItem)}
                          className={`shrink-0 rounded-xl bg-amber-500 px-3 py-2 text-xs font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                        >
                          Lưu
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="py-12 text-center text-sm text-slate-500">
                  Chọn một thẻ bên trái để khám phá ảnh thật, video và âm thanh tự nhiên.
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* MODE 2: LISTENING DISCRIMINATION QUIZ ("Nghe -> Chọn hình")          */}
      {/* ==================================================================== */}
      {!loading && !loadError && items.length > 0 && mode === 'quiz' && (
        <section className="surface-paper w-full space-y-5 rounded-3xl p-5 sm:p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-3 py-1 text-xs font-extrabold text-amber-800 dark:text-amber-200">
                <Award className="h-3.5 w-3.5" />
                Trò chơi thính giác: Nghe âm thanh thật → Chọn hình đúng
              </span>
              <h3 className="mt-2 text-lg font-extrabold text-slate-900 dark:text-white">
                Nhận diện động vật &amp; âm thanh tự nhiên
              </h3>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs font-extrabold">
              <span className="rounded-full bg-emerald-500/15 px-3 py-1.5 text-emerald-700 dark:text-emerald-300">
                Đúng: {quizScore}/{quizAttempts}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1.5 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                Lượt #{quizRound + 1}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                { id: 'all', label: 'Tất cả âm thanh' },
                { id: 'animals', label: 'Chỉ Động vật & Cá heo' },
                { id: 'environment', label: 'Chỉ Thiên nhiên & Môi trường' },
              ] as const
            ).map((pool) => (
              <button
                key={pool.id}
                type="button"
                onClick={() => {
                  zopaAudio.stopAll();
                  setQuizPoolCategory(pool.id);
                }}
                className={`rounded-full px-3.5 py-1.5 text-xs font-extrabold ${FOCUS_RING} ${
                  quizPoolCategory === pool.id
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {pool.label}
              </button>
            ))}
          </div>

          {quizTarget ? (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-gradient-to-r from-teal-50 to-indigo-50 p-4 dark:from-slate-800/90 dark:to-slate-800">
                <div className="space-y-1">
                  <div className="text-xs font-extrabold uppercase tracking-wider text-teal-700 dark:text-teal-300">
                    Bước 1 · Nhấn nghe âm thanh thật
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Lắng nghe bản ghi âm thật từ tự nhiên rồi chọn 1 trong 4 bức ảnh bên dưới.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handlePlayRealSound(quizTarget)}
                  className={`inline-flex min-h-[48px] items-center gap-2 rounded-2xl px-5 text-sm font-extrabold text-white shadow-sm ${FOCUS_RING} ${
                    audioState.playing && audioState.currentUrl === quizTarget.audio_url
                      ? 'bg-rose-600 hover:bg-rose-700'
                      : 'bg-teal-600 hover:bg-teal-700'
                  }`}
                >
                  {audioState.loading && audioState.currentUrl === quizTarget.audio_url ? (
                    <Loader2 className="h-5 w-5 animate-spin" />
                  ) : audioState.playing && audioState.currentUrl === quizTarget.audio_url ? (
                    <Pause className="h-5 w-5" />
                  ) : (
                    <Headphones className="h-5 w-5" />
                  )}
                  <span>
                    {audioState.loading && audioState.currentUrl === quizTarget.audio_url
                      ? 'Đang tải...'
                      : audioState.playing && audioState.currentUrl === quizTarget.audio_url
                      ? 'Dừng âm thanh'
                      : 'Nghe âm thanh thật'}
                  </span>
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {quizOptions.map((opt) => {
                  const isPicked = quizChoiceId === opt.content_id;
                  const isCorrect = opt.content_id === quizTarget.content_id;
                  const revealed = quizChoiceId !== null;

                  let ringCls = 'border-slate-200 hover:border-teal-400 dark:border-slate-700';
                  if (revealed && isCorrect) {
                    ringCls =
                      'border-emerald-500 ring-2 ring-emerald-400/50 bg-emerald-50/40 dark:bg-emerald-900/20';
                  } else if (revealed && isPicked && !isCorrect) {
                    ringCls =
                      'border-rose-500 ring-2 ring-rose-400/50 bg-rose-50/40 dark:bg-rose-900/20';
                  }

                  return (
                    <button
                      key={opt.content_id}
                      type="button"
                      disabled={revealed}
                      onClick={() => handleQuizPick(opt)}
                      className={`group overflow-hidden rounded-3xl border-2 text-left transition-all ${FOCUS_RING} ${ringCls}`}
                    >
                      <div className="relative h-40 w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
                        <img
                          src={opt.image_url}
                          alt={opt.english}
                          className="h-full w-full object-cover object-[center_20%] transition-transform duration-300 group-hover:scale-105"
                        />
                        {revealed && isCorrect && (
                          <span className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-extrabold text-white">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Đúng
                          </span>
                        )}
                      </div>
                      <div className="p-3.5">
                        <div className="text-sm font-extrabold text-slate-900 dark:text-white">
                          {opt.english}
                        </div>
                        <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                          {opt.vietnamese}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>

              {quizChoiceId && (
                <div
                  className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4 ${
                    quizChoiceId === quizTarget.content_id
                      ? 'bg-emerald-50 text-emerald-900 dark:bg-emerald-900/25 dark:text-emerald-200'
                      : 'bg-amber-50 text-amber-900 dark:bg-amber-900/25 dark:text-amber-200'
                  }`}
                >
                  <div className="space-y-1 text-xs sm:text-sm">
                    <div className="font-extrabold">
                      {quizChoiceId === quizTarget.content_id
                        ? `Tuyệt vời! Đó chính là ${quizTarget.english} (${quizTarget.vietnamese}).`
                        : `Gần đúng rồi! Âm thanh vừa phát là ${quizTarget.english} (${quizTarget.vietnamese}) — ${quizTarget.ipa}.`}
                    </div>
                    <div className="text-[11px] opacity-80">
                      Bản quyền ảnh: {quizTarget.image_creator || quizTarget.creator} ({quizTarget.image_license || quizTarget.license}) · Bản quyền âm thanh: {quizTarget.audio_creator || quizTarget.creator} ({quizTarget.audio_license || quizTarget.license})
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => void handlePlayWord(quizTarget, accent, 0.8)}
                      className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                    >
                      <Volume2 className="h-4 w-4" />
                      Nghe từ "{quizTarget.english}"
                    </button>
                    <button
                      type="button"
                      onClick={handleNextQuiz}
                      className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-slate-900 px-4 text-xs font-extrabold text-white dark:bg-teal-600 ${FOCUS_RING}`}
                    >
                      Câu tiếp theo →
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="py-8 text-center text-sm text-slate-500">
              Cần ít nhất 2 mục có âm thanh thật trong nhóm này để tạo câu hỏi.
            </div>
          )}
        </section>
      )}
      {/* Full-Image Preview Lightbox Modal */}
      {lightboxItem && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Xem ảnh đầy đủ: ${lightboxItem.english}`}
          onClick={() => setLightboxItem(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-4 backdrop-blur-md"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="relative flex max-h-[92vh] w-full max-w-4xl flex-col gap-3 rounded-3xl border border-white/15 bg-slate-900/95 p-4 text-white shadow-2xl"
          >
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="truncate text-lg font-extrabold">
                  {lightboxItem.english} · {lightboxItem.vietnamese}
                </h3>
                <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-300">
                  <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 font-bold text-emerald-200">
                    Ảnh: {lightboxItem.image_license || lightboxItem.license}
                  </span>
                  {(hasPlayableAudio(lightboxItem) || lightboxItem.audio_license) && (
                    <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 font-bold text-sky-200">
                      Âm thanh: {lightboxItem.audio_license || lightboxItem.license}
                    </span>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setLightboxItem(null)}
                aria-label="Đóng ảnh phóng to"
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/15 text-white hover:bg-white/25 ${FOCUS_RING}`}
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex flex-1 items-center justify-center overflow-hidden rounded-2xl bg-black/50 p-2">
              <img
                src={lightboxItem.image_url}
                alt={`${lightboxItem.english} — ${lightboxItem.vietnamese}`}
                className="max-h-[75vh] w-auto max-w-full rounded-xl object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default RealMediaExplorer;
