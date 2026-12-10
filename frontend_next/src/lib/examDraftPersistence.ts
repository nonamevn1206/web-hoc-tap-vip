/** Shared synchronous, user-scoped exam draft, timer, and attemptId persistence helper. */

export interface ExamDraftPayload {
  attemptId: string;
  answers: Record<string, string>;
  flagged: Record<string, boolean>;
  reorderState?: Record<string, string[]>;
  activeQuestionIdx?: number;
  activePartKey?: string;
  remainingSec?: number;
  elapsedSec?: number;
  updatedAt: number;
  tabId: string;
}

const USER_STORAGE_KEY = 'omni_auth_user';
const TAB_SESSION_KEY = 'zopa_exam_tab_id';

export function getTabInstanceId(): string {
  if (typeof window === 'undefined') return 'ssr';
  try {
    let tid = window.sessionStorage.getItem(TAB_SESSION_KEY);
    if (!tid) {
      tid = `tab_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
      window.sessionStorage.setItem(TAB_SESSION_KEY, tid);
    }
    return tid;
  } catch {
    return 'tab_default';
  }
}

export function getExamUserScope(): string {
  if (typeof window === 'undefined') return 'guest';
  try {
    const raw = window.localStorage.getItem(USER_STORAGE_KEY);
    if (!raw) return 'guest';
    const parsed = JSON.parse(raw) as { id?: number | string; user_id?: string | number; email?: string };
    const id = parsed?.id ?? parsed?.user_id;
    if (id !== undefined && id !== null && String(id).trim() !== '') {
      return `u${String(id).replace(/[^A-Za-z0-9_-]/g, '')}`;
    }
  } catch {
    // ignore malformed auth cache
  }
  return 'guest';
}

export function makeExamDraftKey(room: 'rw' | 'ls' | 'sp', examId: number | string): string {
  return `zopa_exam_draft_${room}_${getExamUserScope()}_${examId}`;
}

export function makeLegacyExamDraftKey(room: 'rw' | 'ls' | 'sp', examId: number | string): string {
  return `zopa_exam_draft_${room}_${examId}`;
}

export function generateAttemptId(): string {
  return `att_cli_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

export function loadExamDraft(key: string, legacyKey?: string): ExamDraftPayload | null {
  if (typeof window === 'undefined') return null;
  for (const candidate of [key, legacyKey]) {
    if (!candidate) continue;
    try {
      const raw = window.localStorage.getItem(candidate);
      if (!raw) continue;
      const parsed = JSON.parse(raw) as Partial<ExamDraftPayload>;
      if (parsed && typeof parsed === 'object') {
        return {
          attemptId: typeof parsed.attemptId === 'string' && parsed.attemptId ? parsed.attemptId : generateAttemptId(),
          answers: parsed.answers && typeof parsed.answers === 'object' ? parsed.answers : {},
          flagged: parsed.flagged && typeof parsed.flagged === 'object' ? parsed.flagged : {},
          reorderState:
            parsed.reorderState && typeof parsed.reorderState === 'object' ? parsed.reorderState : undefined,
          activeQuestionIdx: typeof parsed.activeQuestionIdx === 'number' ? parsed.activeQuestionIdx : undefined,
          activePartKey: typeof parsed.activePartKey === 'string' ? parsed.activePartKey : undefined,
          remainingSec:
            typeof parsed.remainingSec === 'number' && Number.isFinite(parsed.remainingSec)
              ? Math.max(0, Math.round(parsed.remainingSec))
              : undefined,
          elapsedSec:
            typeof parsed.elapsedSec === 'number' && Number.isFinite(parsed.elapsedSec)
              ? Math.max(0, Math.round(parsed.elapsedSec))
              : undefined,
          updatedAt: typeof parsed.updatedAt === 'number' ? parsed.updatedAt : Date.now(),
          tabId: typeof parsed.tabId === 'string' ? parsed.tabId : '',
        };
      }
    } catch {
      // ignore corrupted draft payload
    }
  }
  return null;
}

export function saveExamDraftSync(key: string, data: Omit<ExamDraftPayload, 'updatedAt' | 'tabId'>): string {
  const hhmm = (() => {
    const now = new Date();
    return `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  })();
  if (typeof window === 'undefined') return hhmm;
  try {
    const payload: ExamDraftPayload = {
      ...data,
      updatedAt: Date.now(),
      tabId: getTabInstanceId(),
    };
    window.localStorage.setItem(key, JSON.stringify(payload));
  } catch {
    // ignore storage quota errors
  }
  return hhmm;
}

export function clearExamDraft(key: string, legacyKey?: string): void {
  if (typeof window === 'undefined') return;
  for (const candidate of [key, legacyKey]) {
    if (!candidate) continue;
    try {
      window.localStorage.removeItem(candidate);
    } catch {
      // ignore
    }
  }
}
