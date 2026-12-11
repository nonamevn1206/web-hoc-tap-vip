import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { Loader2, Sparkles } from 'lucide-react';
import { AppErrorBoundary } from './components/AppErrorBoundary';
import type { AuthModalMode } from './components/AuthModal';
import { Layout } from './components/Layout';
import { apiGet, apiPost, clearAuthSession, getAuthToken, getCachedAuthUser, getRefreshToken, setAuthSession, subscribeUnauthorized, touchSessionActivity, tryRefreshSession } from './lib/api';
import { zopaAudio } from './lib/audio';
import { loadWithRetry } from './lib/chunkRecovery';
import { RouteTransitionWrapper } from './lib/motion';
import { zopaBus } from './lib/zopaBus';
import { initZopaUpdate, subscribeOtaStatus } from './lib/zopaUpdate';
import { HomePage } from './pages/HomePage';
import type { AuthState, NavRouteId, PreferredAccent, ThemeMode, UserProfile } from './types';

function lazyPage<P extends object>(
  loader: () => Promise<Record<string, unknown>>,
  namedKey: string
): React.LazyExoticComponent<React.ComponentType<P>> {
  return lazy(async () => {
    const mod = await loadWithRetry(loader);
    if (!mod) {
      throw new Error(`Failed to fetch dynamically imported module: ${namedKey}`);
    }
    const Comp = (mod.default || mod[namedKey]) as React.ComponentType<P> | undefined;
    if (!Comp) {
      throw new Error(`Missing component export: ${namedKey}`);
    }
    return { default: Comp };
  });
}

const AuthModal = lazyPage<{
  open: boolean;
  initialMode?: AuthModalMode;
  googleOAuthEnabled?: boolean;
  hasActiveUser?: boolean;
  isGuest?: boolean;
  onAuthSuccess: (payload: {
    user: UserProfile;
    authState: AuthState;
    hasGuestProgress?: boolean;
    message?: string;
  }) => void;
  onContinueAsGuest: () => void;
  onClose: () => void;
}>(() => import('./components/AuthModal'), 'AuthModal');

const SearchModal = lazyPage<{
  open: boolean;
  onClose: () => void;
  preferredAccent: PreferredAccent;
}>(() => import('./components/SearchModal'), 'SearchModal');

const ZopaCompanion = lazyPage<Record<string, unknown>>(
  () => import('./components/ZopaCompanion'),
  'ZopaCompanion'
);

const ProfileSettingsPage = lazyPage<{
  initialTab?: 'profile' | 'notebook' | 'achievements' | 'settings';
  user: UserProfile | null;
  authState?: AuthState;
  googleOAuthEnabled?: boolean;
  theme: ThemeMode;
  onToggleTheme: () => void;
  accent: PreferredAccent;
  onToggleAccent: () => void;
  onAuthChanged: () => void;
  onLogout?: () => void;
  onEnterGuest?: () => void;
  onAuthSuccess?: (payload: {
    user: UserProfile;
    authState: AuthState;
    hasGuestProgress?: boolean;
    message?: string;
  }) => void;
}>(() => import('./pages/ProfileSettingsPage'), 'ProfileSettingsPage');

const RoadmapPage = lazyPage<{
  onNavigate: (route: any, hashQuery?: string) => void;
  onProfileRefresh?: () => void;
}>(() => import('./pages/RoadmapPage'), 'RoadmapPage');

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
const SmartClassroomPage = lazyPage<{ user?: UserProfile | null }>(
  () => import('./pages/SmartClassroomPage'),
  'SmartClassroomPage'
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
  'zopa-ai': 'ai_tutor',
  classroom: 'classroom',
  'smart-classroom': 'classroom',
  lms: 'classroom',
  gaming: 'games',
  cefr: 'roadmap',
  notebook: 'notebook',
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
  const [user, setUser] = useState<UserProfile | null>(() => {
    const cached = getCachedAuthUser<UserProfile>();
    return cached && getAuthToken() ? cached : null;
  });
  const [authState, setAuthState] = useState<AuthState>(() => {
    const cached = getCachedAuthUser<UserProfile>();
    if (!cached || !getAuthToken()) return 'SIGNED_OUT';
    if (cached.is_guest) return 'GUEST';
    return cached.role === 'admin' ? 'ADMIN' : 'AUTHENTICATED_USER';
  });
  const [googleOAuthEnabled, setGoogleOAuthEnabled] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState<AuthModalMode>('login');
  const [guestMigrationPrompt, setGuestMigrationPrompt] = useState(false);
  const [migratingGuest, setMigratingGuest] = useState(false);

  const loadUser = useCallback(() => {
    apiGet<{
      auth_state?: AuthState;
      user: UserProfile | null;
      is_guest?: boolean;
      google_oauth_enabled?: boolean;
    }>('/api/auth/me')
      .then(async (res) => {
        if (typeof res?.google_oauth_enabled === 'boolean') {
          setGoogleOAuthEnabled(res.google_oauth_enabled);
        }
        const resolvedState: AuthState =
          res?.auth_state ||
          (!res?.user
            ? 'SIGNED_OUT'
            : res.is_guest
              ? 'GUEST'
              : res.user.role === 'admin'
                ? 'ADMIN'
                : 'AUTHENTICATED_USER');
        setAuthState(resolvedState);
        if (resolvedState === 'SIGNED_OUT' || !res?.user) {
          if (getRefreshToken()) {
            const refreshed = await tryRefreshSession();
            if (refreshed) {
              const retryMe = await apiGet<{
                auth_state?: AuthState;
                user: UserProfile | null;
                is_guest?: boolean;
              }>('/api/auth/me', { ttlMs: 0 });
              if (retryMe?.user) {
                const rs: AuthState =
                  retryMe.auth_state || (retryMe.user.role === 'admin' ? 'ADMIN' : 'AUTHENTICATED_USER');
                setAuthState(rs);
                setUser({ ...retryMe.user, is_guest: false, auth_state: rs });
                return;
              }
            }
          }
          setUser(null);
          clearAuthSession();
          return;
        }
        touchSessionActivity();
        setUser({
          ...res.user,
          is_guest: resolvedState === 'GUEST',
          auth_state: resolvedState,
        });
      })
      .catch(() => {
        // Keep current user state if offline
      });
  }, []);

  const [oauthNotice, setOauthNotice] = useState<string | null>(null);
  const [otaBanner, setOtaBanner] = useState<string | null>(null);

  useEffect(() => {
    const stopOta = initZopaUpdate();
    const unsubOta = subscribeOtaStatus((snap) => {
      if (snap.status === 'staged' || (snap.status === 'rollback' && snap.detailMessage)) {
        setOtaBanner(snap.detailMessage);
      }
    });
    return () => {
      unsubOta();
      stopOta();
    };
  }, []);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      try {
        const searchParams = new URLSearchParams(window.location.search || '');
        const oauthToken = searchParams.get('oauth_token');
        const oauthErr = searchParams.get('oauth_error');
        if (oauthToken) {
          setAuthSession(oauthToken, undefined, true);
          searchParams.delete('oauth_token');
          const qs = searchParams.toString();
          const cleanUrl = window.location.pathname + (qs ? `?${qs}` : '') + (window.location.hash || '');
          window.history.replaceState({}, '', cleanUrl);
        } else if (oauthErr) {
          setOauthNotice(
            oauthErr === 'google_client_misconfigured' || oauthErr === 'google_not_configured'
              ? 'Đăng nhập Google đang tạm bảo trì cấu hình Client ID trên máy chủ. Bạn có thể đăng nhập bằng Email/Mật khẩu hoặc chế độ Học thử.'
              : `Đăng nhập Google không thành công (${oauthErr}). Vui lòng dùng tài khoản Zopalish hoặc Học thử.`
          );
          searchParams.delete('oauth_error');
          const qs = searchParams.toString();
          const cleanUrl = window.location.pathname + (qs ? `?${qs}` : '') + (window.location.hash || '');
          window.history.replaceState({}, '', cleanUrl);
        }
      } catch {
        // ignore URL parse error
      }
    }
    loadUser();
  }, [loadUser]);

  useEffect(() => {
    return subscribeUnauthorized(() => {
      setUser(null);
      setAuthState('SIGNED_OUT');
    });
  }, []);

  // V24 Visit-Gated Cloud AI: fire one non-blocking idle signal after app shell mounts
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const win = window as unknown as {
      __zopaV24VisitSignaled?: boolean;
      requestIdleCallback?: (cb: () => void, opts?: { timeout?: number }) => number;
      cancelIdleCallback?: (id: number) => void;
    };
    if (win.__zopaV24VisitSignaled) return;
    const ctrl = new AbortController();
    let timerId: number | null = null;
    let idleId: number | null = null;

    const sendVisitSignal = () => {
      if (win.__zopaV24VisitSignaled) return;
      win.__zopaV24VisitSignaled = true;
      void apiPost(
        '/api/v24/visit-signal',
        {
          route: parseRouteFromHash(),
          source: 'app_shell_idle',
        },
        { signal: ctrl.signal }
      ).catch(() => {
        // Non-blocking: ignore offline or rate-limited responses silently
      });
    };

    if (typeof win.requestIdleCallback === 'function') {
      idleId = win.requestIdleCallback(sendVisitSignal, { timeout: 1500 });
    } else {
      timerId = window.setTimeout(sendVisitSignal, 1500);
    }

    return () => {
      ctrl.abort();
      if (idleId !== null && typeof win.cancelIdleCallback === 'function') {
        win.cancelIdleCallback(idleId);
      }
      if (timerId !== null) {
        window.clearTimeout(timerId);
      }
    };
  }, []);

  const openAuthModal = useCallback((mode: AuthModalMode = 'login') => {
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      await apiPost('/api/auth/logout', {});
    } catch {
      // Clear local session even if server unreachable
    }
    clearAuthSession();
    setUser(null);
    setAuthState('SIGNED_OUT');
    setGuestMigrationPrompt(false);
    window.dispatchEvent(new CustomEvent('zopa:auth-changed', { detail: { authState: 'SIGNED_OUT' } }));
  }, []);

  const handleEnterGuest = useCallback(async () => {
    clearAuthSession();
    try {
      const res = await apiPost<{ user: UserProfile; auth_state?: AuthState }>('/api/auth/guest', {});
      setUser({
        ...res.user,
        is_guest: true,
        display_name: 'Khách — Chưa đăng nhập',
        username: '',
        auth_state: 'GUEST',
      });
      setAuthState('GUEST');
      setAuthModalOpen(false);
      window.dispatchEvent(new CustomEvent('zopa:auth-changed', { detail: { authState: 'GUEST' } }));
    } catch {
      // Fallback to /api/auth/me check
      loadUser();
    }
  }, [loadUser]);

  const handleAuthSuccess = useCallback(
    (payload: {
      user: UserProfile;
      authState: AuthState;
      hasGuestProgress?: boolean;
      message?: string;
    }) => {
      setUser(payload.user);
      setAuthState(payload.authState);
      setAuthModalOpen(false);
      if (payload.hasGuestProgress && payload.authState !== 'GUEST') {
        setGuestMigrationPrompt(true);
      }
      loadUser();
      window.dispatchEvent(
        new CustomEvent('zopa:auth-changed', { detail: { authState: payload.authState } })
      );
    },
    [loadUser]
  );

  const handleMigrateGuestProgress = useCallback(async () => {
    if (migratingGuest) return;
    setMigratingGuest(true);
    try {
      await apiPost('/api/auth/migrate-guest', { mode: 'merge' });
      setGuestMigrationPrompt(false);
      loadUser();
    } catch {
      setGuestMigrationPrompt(false);
    } finally {
      setMigratingGuest(false);
    }
  }, [loadUser, migratingGuest]);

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
        return (
          <HomePage
            onNavigate={navigate}
            user={user}
            authState={authState}
            onOpenAuth={openAuthModal}
            onEnterGuest={handleEnterGuest}
          />
        );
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
      case 'classroom':
        return <SmartClassroomPage user={user} />;
      case 'notebook':
        return (
          <ProfileSettingsPage
            initialTab="notebook"
            user={user}
            authState={authState}
            googleOAuthEnabled={googleOAuthEnabled}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
            onLogout={handleLogout}
            onEnterGuest={handleEnterGuest}
            onAuthSuccess={handleAuthSuccess}
          />
        );
      case 'achievements':
        return (
          <ProfileSettingsPage
            initialTab="achievements"
            user={user}
            authState={authState}
            googleOAuthEnabled={googleOAuthEnabled}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
            onLogout={handleLogout}
            onEnterGuest={handleEnterGuest}
            onAuthSuccess={handleAuthSuccess}
          />
        );
      case 'settings':
        return (
          <ProfileSettingsPage
            initialTab="settings"
            user={user}
            authState={authState}
            googleOAuthEnabled={googleOAuthEnabled}
            theme={theme}
            onToggleTheme={toggleTheme}
            accent={accent}
            onToggleAccent={toggleAccent}
            onAuthChanged={loadUser}
            onLogout={handleLogout}
            onEnterGuest={handleEnterGuest}
            onAuthSuccess={handleAuthSuccess}
          />
        );
      case 'admin':
        return <AdminConsolePage user={user} />;
      default:
        return (
          <HomePage
            onNavigate={navigate}
            user={user}
            authState={authState}
            onOpenAuth={openAuthModal}
            onEnterGuest={handleEnterGuest}
          />
        );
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
        authState={authState}
        onOpenAuth={openAuthModal}
        onLogout={handleLogout}
        onEnterGuest={handleEnterGuest}
      >
        {otaBanner && (
          <div
            role="status"
            data-testid="zopa-ota-toast"
            className="zopa-liquid-surface mb-3 flex items-center justify-between gap-2 rounded-2xl px-4 py-2.5 text-xs font-bold"
          >
            <span>{otaBanner}</span>
            <button
              type="button"
              onClick={() => setOtaBanner(null)}
              className="rounded-lg border border-slate-300/60 px-2.5 py-1 text-[11px] font-bold"
            >
              Đóng
            </button>
          </div>
        )}
        {oauthNotice && (
          <div
            role="status"
            className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/90 px-4 py-3 text-xs font-semibold text-amber-900 shadow-sm dark:border-amber-700/60 dark:bg-amber-950/70 dark:text-amber-100"
          >
            <span>{oauthNotice}</span>
            <button
              type="button"
              onClick={() => setOauthNotice(null)}
              className="rounded-lg border border-amber-300 px-2.5 py-1 text-[11px] font-bold hover:bg-amber-100 dark:border-amber-700 dark:hover:bg-amber-900/50"
            >
              Đóng
            </button>
          </div>
        )}
        {guestMigrationPrompt && authState !== 'SIGNED_OUT' && authState !== 'GUEST' && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/90 px-4 py-3 text-xs shadow-sm backdrop-blur-md dark:border-indigo-700/60 dark:bg-indigo-950/70">
            <div className="flex items-center gap-2 font-semibold text-indigo-900 dark:text-indigo-100">
              <Sparkles className="h-4 w-4 text-indigo-600 dark:text-indigo-300" />
              <span>
                Phát hiện dữ liệu học thử trên trình duyệt này. Bạn có muốn gộp vào tài khoản hiện tại không?
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={migratingGuest}
                onClick={handleMigrateGuestProgress}
                className="rounded-xl bg-indigo-600 px-3 py-1.5 font-bold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {migratingGuest ? 'Đang gộp...' : 'Đồng bộ từ chế độ Khách'}
              </button>
              <button
                type="button"
                onClick={() => setGuestMigrationPrompt(false)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300"
              >
                Giữ nguyên
              </button>
            </div>
          </div>
        )}

        <AppErrorBoundary scope="route" resetKey={route} onGoHome={() => navigate('home')}>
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
        </AppErrorBoundary>

        {searchOpen && (
          <AppErrorBoundary scope="widget" silent>
            <Suspense fallback={null}>
              <SearchModal
                open={searchOpen}
                onClose={() => setSearchOpen(false)}
                preferredAccent={accent}
              />
            </Suspense>
          </AppErrorBoundary>
        )}
      </Layout>
      {authModalOpen && (
        <AppErrorBoundary scope="widget" silent>
          <Suspense fallback={null}>
            <AuthModal
              open={authModalOpen}
              initialMode={authModalMode}
              googleOAuthEnabled={googleOAuthEnabled}
              hasActiveUser={Boolean(user && authState !== 'SIGNED_OUT')}
              isGuest={authState === 'GUEST'}
              onAuthSuccess={handleAuthSuccess}
              onContinueAsGuest={handleEnterGuest}
              onClose={() => setAuthModalOpen(false)}
            />
          </Suspense>
        </AppErrorBoundary>
      )}
      <AppErrorBoundary scope="widget" silent>
        <Suspense fallback={null}>
          <ZopaCompanion />
        </Suspense>
      </AppErrorBoundary>
    </div>
  );
};

export default App;
