import type { ExamSummary } from '../types';

export interface StaticStorySummary {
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

let examsCatalogPromise: Promise<ExamSummary[]> | null = null;
let storiesCatalogPromise: Promise<StaticStorySummary[]> | null = null;

export function loadStaticExamsCatalog(): Promise<ExamSummary[]> {
  if (typeof window === 'undefined') return Promise.resolve([]);
  if (!examsCatalogPromise) {
    examsCatalogPromise = fetch('/assets/catalog/exams_catalog.json', { cache: 'force-cache' })
      .then(async (res) => {
        if (!res.ok) return [];
        const data = (await res.json()) as { exams?: ExamSummary[] };
        return Array.isArray(data?.exams) ? data.exams : [];
      })
      .catch(() => []);
  }
  return examsCatalogPromise;
}

export function loadStaticStoriesCatalog(): Promise<StaticStorySummary[]> {
  if (typeof window === 'undefined') return Promise.resolve([]);
  if (!storiesCatalogPromise) {
    storiesCatalogPromise = fetch('/assets/catalog/stories_catalog.json', { cache: 'force-cache' })
      .then(async (res) => {
        if (!res.ok) return [];
        const data = (await res.json()) as { stories?: StaticStorySummary[] };
        return Array.isArray(data?.stories) ? data.stories : [];
      })
      .catch(() => []);
  }
  return storiesCatalogPromise;
}
