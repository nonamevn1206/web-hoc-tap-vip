import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Layout } from './components/Layout';
import { SearchModal } from './components/SearchModal';
import { ZopaCompanion } from './components/ZopaCompanion';
import { apiGet } from './lib/api';
import { zopaAudio } from './lib/audio';
import { RouteTransitionWrapper } from './lib/motion';
import { zopaBus } from './lib/zopaBus';
import { HomePage } from './pages/HomePage';
import { ProfileSettingsPage } from './pages/ProfileSettingsPage';
import { RoadmapPage } from './pages/RoadmapPage';
import type { NavRouteId, PreferredAccent, ThemeMode, UserProfile } from './types';

function lazyPage<P extends object>(
  loader: () => Promise<Record<string, unknown>>,
  namedKey: string
): React.LazyExoticComponent<React.ComponentType<P>> {
  return lazy(async () => {
    const mod = await loader();
    const Comp = (mod.default || mod[namedKey]) as React.ComponentType<P>;
    return { default: Comp };
  });
}

const ExamAcademyPage = lazyPage<{ examType: 'IELTS' | 'TOEIC' | 'APTIS' | 'CAMBRIDGE' }>(
  () => import('./pages/ExamAcademyPage'),
  'ExamAcademyPage'
);
const StoryLibraryPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/StoryLibraryPage'),
  'StoryLibraryPage'
);
const MusicStudioPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/MusicStudioPage'),
  'MusicStudioPage'
);
const VideoPodcastPage = lazyPage<{ mode: 'video' | 'podcast' }>(
  () => import('./pages/VideoPodcastPage'),
  'VideoPodcastPage'
);
const PronunciationStudioPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/PronunciationStudioPage'),
  'PronunciationStudioPage'
);
const GameWorldPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/GameWorldPage'),
  'GameWorldPage'
);
const PreschoolWorldPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/PreschoolWorldPage'),
  'PreschoolWorldPage'
);
const K12AcademyPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/K12AcademyPage'),
  'K12AcademyPage'
);
const VocabGrammarPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/VocabGrammarPage'),
  'VocabGrammarPage'
);
const WritingAiTutorPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/WritingAiTutorPage'),
  'WritingAiTutorPage'
);
const ArenaPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/ArenaPage'),
  'ArenaPage'
);
const ZopaRoomPage = lazyPage<Record<string, unknown>>(
  () => import('./pages/ZopaRoomPage'),
  'ZopaRoomPage'
);
const AdminConsolePage = lazyPage<{ user?: UserProfile | null }>(
  () => import('./pages/AdminConsolePage'),
  'AdminConsolePage'
);

const HASH_ALIASES: Record<string, NavRouteId> = {
  home: 'home',
  dashboard: 'home',
  roadmap: 'roadmap',
  placement: 'roadmap',
  preschool: 'preschool',
  k12: 'k12',
  vocab_grammar: 'vocab_grammar',
  vocab: 'vocab_grammar',
  grammar: 'vocab_grammar',
  'study-guides': 'vocab_grammar',
  pronunciation: 'pronunciation',
  ipa: 'pronunciation',
  writing: 'writing',
  'writing-academy': 'writing',
  transformations: 'writing',
  error_journal: 'writing',
  esp: 'writing',
  knowledge: 'writing',
  ielts: 'ielts',
  exams: 'ielts',
  toeic: 'toeic',
  aptis: 'aptis',
  cambridge: 'cambridge',
  music: 'music',
  video: 'video',
  dictation: 'video',
  shadowing: 'video',
  youtube: 'video',
  stories: 'stories',
  podcasts: 'podcasts',
  games: 'games',
  games_rpg: 'games',
  games_typing: 'games',
  games_puzzle: 'games',
  games_life: 'games',
  arena: 'arena',
  battle: 'arena',
  ai_tutor: 'ai_tutor',
  'ai-tutor': 'ai_tutor',
  'ai-clinic': 'ai_tutor',
  companion: 'companion',
  zopa: 'companion',
  notebook: 'notebook',
  classroom: 'notebook',
  achievements: 'achievements',
  progress: 'achievements',
  settings: 'settings',
  profile: 'settings',
  admin: 'admin',
};

function parseRouteFromHash(): NavRouteId {
  const raw = (window.location.hash || '').replace(/^#\/?/, '').trim().toLowerCase();
  if (!raw) return 'home';
  const base = raw.split('?')[0];
  return HASH_ALIASES[base] || 'home';
}

export const App: React.FC = () => {
  const [route, setRoute] = useState<NavRouteId>(() => parseRouteFromHash());
  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      return localStorage.getItem('zopa_next_theme') === 'dark' ? 'dark' : 'light';
    } catch {
      return 'light';
    }
  });
  const [accent, setAccent] = useState<PreferredAccent>(() => {
    try {
      return localStorage.getItem('zopa_next_accent') === 'US' ? 'US' : 'UK';
    } catch {
      return 'UK';
    }
  });
  const [searchOpen, setSearchOpen] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(null);

  const loadUser = useCallback(() => {
    apiGet<{ user: UserProfile; is_guest?: boolean }>('/api/auth/me')
      .then((res) => {
        if (res?.user) {
          setUser({ ...res.user, is_guest: Boolean(res.is_guest) });
        }
      })
      .catch(() => {
        // Keep current user state if offline
      });
  }, []);

  useEffect(() => {
    loadUser();
  }, [loadUser]);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    try {
      localStorage.setItem('zopa_next_theme', theme);
    } catch {
      // ignore
    }
  }, [theme]);

  useEffect(() => {
    try {
      localStorage.setItem('zopa_next_accent', accent);
    } catch {
      // ignore
    }
  }, [accent]);

  useEffect(() => {
    const onHash = () => {
      zopaAudio.stopAll();
      setRoute(parseRouteFromHash());
      window.dispatchEvent(new CustomEvent('zopa:subnav', { detail: { hash: window.location.hash } }));
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  useEffect(() => {
    const mod = route === 'ai_tutor' ? 'ai-tutor' : route === 'vocab_grammar' ? 'vocab' : route;
    zopaBus.setModuleContext(mod);
    if (!['ielts', 'toeic', 'aptis', 'cambridge'].includes(route)) {
      zopaBus.setStrictExam(false);
    }
    if (!['music', 'video', 'podcasts'].includes(route)) {
      zopaBus.setAudioPlaying(false);
    }
  }, [route]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      } else if (e.key === 'Escape' && searchOpen) {
        setSearchOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [searchOpen]);

  const navigate = useCallback((next: NavRouteId, hashQuery?: string) => {
    zopaAudio.stopAll();
    const mapped = HASH_ALIASES[String(next).toLowerCase()] || next;
    setRoute(mapped);
    const cleanQ = hashQuery ? (hashQuery.startsWith('?') ? hashQuery : `?${hashQuery}`) : '';
    const nextHash = `#${mapped}${cleanQ}`;
    if (window.location.hash !== nextHash) {
      window.location.hash = nextHash;
    } else if (cleanQ) {
      window.dispatchEvent(new CustomEvent('zopa:subnav', { detail: { hash: nextHash } }));
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const toggleAccent = useCallback(() => {
    setAccent((prev) => (prev === 'UK' ? 'US' : 'UK'));
  }, []);

  const renderPage = () => {
    switch (route) {
      case 'home':
        return <HomePage onNavigate={navigate} user={user} />;
      case 'roadmap':
        return <RoadmapPage onNavigate={navigate} onProfileRefresh={loadUser} />;
      case 'preschool':
        return <PreschoolWorldPage />;
      case 'k12':
        return <K12AcademyPage />;
      case 'vocab_grammar':
        return <VocabGrammarPage />;
      case 'pronunciation':
        return <PronunciationStudioPage />;
      case 'writing':
        return <WritingAiTutorPage key="writing" />;
      case 'ai_tutor':
        return <WritingAiTutorPage key="ai_tutor" />;
      case 'ielts':
        return <ExamAcademyPage key="IELTS" examType="IELTS" />;
      case 'toeic':
        return <ExamAcademyPage key="TOEIC" examType="TOEIC" />;
      case 'aptis':
        return <ExamAcademyPage key="APTIS" examType="APTIS" />;
      case 'cambridge':
        return <ExamAcademyPage key="CAMBRIDGE" examType="CAMBRIDGE" />;
      case 'music':
        return <MusicStudioPage />;
      case 'video':
        return <VideoPodcastPage key="video" mode="video" />;
      case 'podcasts':
        return <VideoPodcastPage key="podcast" mode="podcast" />;
      case 'stories':
        return <StoryLibraryPage />;
      case 'games':
        return <GameWorldPage />;
      case 'arena':
        return <ArenaPage />;
      case 'companion':
        return <ZopaRoomPage />;
      case 'notebook':
        return (
          <ProfileSettingsPage
            initialTab="notebook"
            user={user}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
          />
        );
      case 'achievements':
        return (
          <ProfileSettingsPage
            initialTab="achievements"
            user={user}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
          />
        );
      case 'settings':
        return (
          <ProfileSettingsPage
            initialTab="settings"
            user={user}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
          />
        );
      case 'admin':
        return <AdminConsolePage user={user} />;
      default:
        return <HomePage onNavigate={navigate} user={user} />;
    }
  };

  return (
    <div className="relative min-h-screen">
      <Layout
        activeRoute={route}
        onNavigate={navigate}
        theme={theme}
        onToggleTheme={toggleTheme}
        accent={accent}
        onToggleAccent={toggleAccent}
        onOpenSearch={() => setSearchOpen(true)}
        user={user}
      >
        <Suspense
          fallback={
            <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-500 dark:text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
              <span>Đang tải phân hệ...</span>
            </div>
          }
        >
          <RouteTransitionWrapper routeKey={route}>{renderPage()}</RouteTransitionWrapper>
        </Suspense>

        <SearchModal
          open={searchOpen}
          onClose={() => setSearchOpen(false)}
          preferredAccent={accent}
        />
      </Layout>
      <ZopaCompanion />
    </div>
  );
};

export default App;
