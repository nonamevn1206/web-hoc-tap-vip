import { loadStaticExamsCatalog, loadStaticStoriesCatalog } from './staticCatalog';
import type { NavRouteId } from '../types';

export const ROUTE_LOADERS = {
  profileSettings: () => import('../pages/ProfileSettingsPage') as Promise<Record<string, unknown>>,
  roadmap: () => import('../pages/RoadmapPage') as Promise<Record<string, unknown>>,
  examAcademy: () => import('../pages/ExamAcademyPage') as Promise<Record<string, unknown>>,
  storyLibrary: () => import('../pages/StoryLibraryPage') as Promise<Record<string, unknown>>,
  musicStudio: () => import('../pages/MusicStudioPage') as Promise<Record<string, unknown>>,
  videoPodcast: () => import('../pages/VideoPodcastPage') as Promise<Record<string, unknown>>,
  pronunciation: () => import('../pages/PronunciationStudioPage') as Promise<Record<string, unknown>>,
  gameWorld: () => import('../pages/GameWorldPage') as Promise<Record<string, unknown>>,
  preschool: () => import('../pages/PreschoolWorldPage') as Promise<Record<string, unknown>>,
  k12: () => import('../pages/K12AcademyPage') as Promise<Record<string, unknown>>,
  vocabGrammar: () => import('../pages/VocabGrammarPage') as Promise<Record<string, unknown>>,
  writingAiTutor: () => import('../pages/WritingAiTutorPage') as Promise<Record<string, unknown>>,
  arena: () => import('../pages/ArenaPage') as Promise<Record<string, unknown>>,
  zopaRoom: () => import('../pages/ZopaRoomPage') as Promise<Record<string, unknown>>,
  adminConsole: () => import('../pages/AdminConsolePage') as Promise<Record<string, unknown>>,
  smartClassroom: () => import('../pages/SmartClassroomPage') as Promise<Record<string, unknown>>,
} as const;

const ROUTE_TO_LOADER: Partial<Record<NavRouteId, () => Promise<Record<string, unknown>>>> = {
  roadmap: ROUTE_LOADERS.roadmap,
  preschool: ROUTE_LOADERS.preschool,
  k12: ROUTE_LOADERS.k12,
  vocab_grammar: ROUTE_LOADERS.vocabGrammar,
  pronunciation: ROUTE_LOADERS.pronunciation,
  writing: ROUTE_LOADERS.writingAiTutor,
  ai_tutor: ROUTE_LOADERS.writingAiTutor,
  ielts: ROUTE_LOADERS.examAcademy,
  toeic: ROUTE_LOADERS.examAcademy,
  aptis: ROUTE_LOADERS.examAcademy,
  cambridge: ROUTE_LOADERS.examAcademy,
  music: ROUTE_LOADERS.musicStudio,
  video: ROUTE_LOADERS.videoPodcast,
  podcasts: ROUTE_LOADERS.videoPodcast,
  stories: ROUTE_LOADERS.storyLibrary,
  games: ROUTE_LOADERS.gameWorld,
  arena: ROUTE_LOADERS.arena,
  companion: ROUTE_LOADERS.zopaRoom,
  classroom: ROUTE_LOADERS.smartClassroom,
  notebook: ROUTE_LOADERS.profileSettings,
  achievements: ROUTE_LOADERS.profileSettings,
  settings: ROUTE_LOADERS.profileSettings,
  admin: ROUTE_LOADERS.adminConsole,
};

const prefetchedRoutes = new Set<string>();
let idlePrefetchScheduled = false;

function isSaveDataEnabled(): boolean {
  try {
    const nav = navigator as Navigator & { connection?: { saveData?: boolean } };
    return Boolean(nav.connection?.saveData);
  } catch {
    return false;
  }
}

export function prefetchRoute(route: NavRouteId | string): void {
  if (typeof window === 'undefined' || isSaveDataEnabled()) return;
  const r = route as NavRouteId;
  if (prefetchedRoutes.has(r)) return;
  prefetchedRoutes.add(r);

  const loader = ROUTE_TO_LOADER[r];
  if (loader) {
    void loader().catch(() => {
      prefetchedRoutes.delete(r);
    });
  }
  if (r === 'ielts' || r === 'toeic' || r === 'aptis' || r === 'cambridge') {
    void loadStaticExamsCatalog();
  } else if (r === 'stories') {
    void loadStaticStoriesCatalog();
  }
}

export function scheduleIdleRoutePrefetch(): void {
  if (typeof window === 'undefined' || idlePrefetchScheduled || isSaveDataEnabled()) return;
  idlePrefetchScheduled = true;

  const runWarmup = () => {
    const hot: NavRouteId[] = ['ielts', 'stories', 'pronunciation', 'vocab_grammar'];
    hot.forEach((r) => prefetchRoute(r));
  };

  const win = window as Window & {
    requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number;
  };
  if (typeof win.requestIdleCallback === 'function') {
    window.setTimeout(() => {
      win.requestIdleCallback?.(runWarmup, { timeout: 2000 });
    }, 1800);
  } else {
    window.setTimeout(runWarmup, 2500);
  }
}
