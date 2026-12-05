import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight,
  BookmarkPlus,
  Check,
  Command,
  Compass,
  Loader2,
  PlusCircle,
  Search,
  Volume2,
  X,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import type { PreferredAccent, VocabSearchItem } from '../types';
import { ALL_NAV_ITEMS, NAV_GROUPS, type NavItemConfig } from './Layout';

interface SearchModalProps {
  open: boolean;
  onClose: () => void;
  preferredAccent: PreferredAccent;
  onNavigate?: (route: any, hashQuery?: string) => void;
}

const SUBNAV_EVENT = 'zopa:subnav';

function normalizeVi(text: string): string {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd');
}

export const SearchModal: React.FC<SearchModalProps> = ({
  open,
  onClose,
  preferredAccent,
  onNavigate,
}) => {
  const [query, setQuery] = useState('');
  const [cefr, setCefr] = useState('');
  const [results, setResults] = useState<VocabSearchItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedIds, setSavedIds] = useState<Record<number, boolean>>({});
  const [srsIds, setSrsIds] = useState<Record<number, boolean>>({});
  const [selectedCmdIdx, setSelectedCmdIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setSelectedCmdIdx(0);
    const t = setTimeout(() => inputRef.current?.focus(), 40);
    return () => clearTimeout(t);
  }, [open]);

  const matchingCommands = useMemo(() => {
    const qNorm = normalizeVi(query.trim());
    if (!qNorm) {
      return ALL_NAV_ITEMS.filter((item) =>
        [
          'home-zopa',
          'exam-ielts',
          'exam-toeic',
          'prac-vocab',
          'prac-srs',
          'me-ai-tutor',
          'me-roadmap',
          'lib-video',
        ].includes(item.id)
      );
    }

    return ALL_NAV_ITEMS.filter((item) => {
      const parentTitle =
        NAV_GROUPS.find((g) => g.items.some((x) => x.id === item.id))?.title || '';
      const haystack = normalizeVi(
        [item.label, item.shortLabel, item.desc || '', parentTitle, ...(item.keywords || [])].join(' ')
      );
      return haystack.includes(qNorm);
    }).slice(0, 8);
  }, [query]);

  useEffect(() => {
    setSelectedCmdIdx(0);
  }, [matchingCommands.length, query]);

  useEffect(() => {
    if (!open) return;
    const qTrim = query.trim();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({ limit: '14' });
        if (qTrim) params.set('q', qTrim);
        if (cefr) params.set('cefr', cefr);
        const data = await apiGet<{ items?: VocabSearchItem[]; results?: VocabSearchItem[] }>(
          `/api/search?${params.toString()}`
        );
        setResults(data.results || data.items || []);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Lỗi tìm kiếm từ vựng.');
      } finally {
        setLoading(false);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [open, query, cefr]);

  const runCommand = (item: NavItemConfig) => {
    onClose();
    if (onNavigate) {
      onNavigate(item.route, item.hashQuery);
    } else if (typeof window !== 'undefined') {
      const qStr = item.hashQuery
        ? item.hashQuery.startsWith('?')
          ? item.hashQuery
          : `?${item.hashQuery}`
        : '';
      window.location.hash = `#${item.route}${qStr}`;
    }

    if (typeof window !== 'undefined') {
      window.dispatchEvent(
        new CustomEvent(SUBNAV_EVENT, {
          detail: {
            id: item.id,
            route: item.route,
            hashQuery: item.hashQuery,
            subTab: item.subTab,
          },
        })
      );
      if (item.anchorId) {
        window.setTimeout(() => {
          document.getElementById(item.anchorId!)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 90);
      }
    }
  };

  if (!open) return null;

  const handleSaveNote = async (item: VocabSearchItem) => {
    try {
      await apiPost('/api/notes', {
        word_or_title: item.word,
        content: [item.ipa ? `[${item.ipa}]` : '', item.meaning_vi || item.definition_en || '', item.example_en || '']
          .filter(Boolean)
          .join(' — '),
        tags: item.cefr ? `vocab,${item.cefr}` : 'vocab',
      });
      setSavedIds((prev) => ({ ...prev, [item.id]: true }));
    } catch {
      // Ignore silent toast
    }
  };

  const handleAddSrs = async (item: VocabSearchItem) => {
    try {
      await apiPost('/api/srs/add', {
        word: item.word,
        meaning_vi: item.meaning_vi || item.definition_en || '',
        ipa: item.ipa || item.ipa_uk || '',
        example_en: item.example_en || '',
      });
      setSrsIds((prev) => ({ ...prev, [item.id]: true }));
    } catch {
      // Ignore silent toast
    }
  };

  const handleInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (matchingCommands.length === 0) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedCmdIdx((prev) => (prev + 1) % matchingCommands.length);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedCmdIdx((prev) => (prev - 1 + matchingCommands.length) % matchingCommands.length);
    } else if (e.key === 'Enter' && query.trim().length > 0) {
      const target = matchingCommands[selectedCmdIdx];
      if (target) {
        e.preventDefault();
        runCommand(target);
      }
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/50 px-3 pt-10 backdrop-blur-md sm:pt-16"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Bảng lệnh nhanh & Tra cứu từ điển"
    >
      <div
        className="aurora-glass-popover w-full max-w-2xl overflow-hidden rounded-3xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Raycast-style Search & Command Input */}
        <div className="flex items-center gap-3 border-b border-slate-200/70 px-4 py-3.5 dark:border-slate-700/70">
          <Search className="h-5 w-5 shrink-0 text-indigo-500" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleInputKeyDown}
            placeholder="Đi tới phân hệ (IELTS, Zopa, SRS, Ngữ pháp...) hoặc tra từ vựng..."
            className="w-full bg-transparent text-sm font-medium text-[#202C49] placeholder:text-[#52607D]/70 focus:outline-none dark:text-slate-100 dark:placeholder:text-slate-400"
          />
          <select
            value={cefr}
            onChange={(e) => setCefr(e.target.value)}
            aria-label="Lọc theo cấp độ CEFR"
            className="rounded-xl border border-slate-200/80 bg-white/80 px-2.5 py-1 text-xs font-bold text-[#202C49] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <option value="">Mọi CEFR</option>
            {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => (
              <option key={lvl} value={lvl}>
                {lvl}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            aria-label="Đóng bảng tìm kiếm"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="zopa-scrollbar max-h-[68vh] space-y-4 overflow-y-auto p-3.5">
          {/* Section 1: Quick Navigation Commands */}
          {matchingCommands.length > 0 && (
            <div>
              <div className="mb-1.5 flex items-center justify-between px-1.5">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#52607D] dark:text-slate-400">
                  <Compass className="h-3.5 w-3.5 text-indigo-500" />
                  Đi tới nhanh
                </span>
                <span className="hidden items-center gap-1 text-[10px] font-medium text-[#52607D] sm:inline-flex dark:text-slate-400">
                  <Command className="h-3 w-3" /> ↑↓ chọn · Enter mở
                </span>
              </div>

              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {matchingCommands.map((item, idx) => {
                  const Icon = item.icon;
                  const groupTitle =
                    NAV_GROUPS.find((g) => g.items.some((x) => x.id === item.id))?.title || '';
                  const isHighlighted = idx === selectedCmdIdx;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => runCommand(item)}
                      onMouseEnter={() => setSelectedCmdIdx(idx)}
                      className={`flex items-center justify-between gap-2.5 rounded-2xl border px-3 py-2 text-left transition-colors ${
                        isHighlighted
                          ? 'border-indigo-300 bg-indigo-50/90 dark:border-indigo-500/50 dark:bg-indigo-500/20'
                          : 'border-slate-200/70 bg-white/70 hover:border-indigo-200 dark:border-slate-800 dark:bg-slate-800/50'
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-2.5">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-slate-200/60 dark:bg-slate-900 dark:ring-slate-700">
                          <Icon className={`h-4 w-4 ${item.accentClass}`} />
                        </div>
                        <div className="min-w-0">
                          <p className="truncate text-xs font-extrabold text-[#202C49] dark:text-white">
                            {item.label}
                          </p>
                          <p className="truncate text-[10px] text-[#52607D] dark:text-slate-400">
                            {groupTitle}
                          </p>
                        </div>
                      </div>
                      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Section 2: 261k+ Dictionary Results */}
          <div>
            <div className="mb-1.5 flex items-center justify-between px-1.5">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#52607D] dark:text-slate-400">
                Từ điển hơn 261.000 từ
              </span>
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />}
            </div>

            {loading && results.length === 0 && (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#52607D] dark:text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
                <span>Đang tra cứu từ vựng...</span>
              </div>
            )}

            {!loading && error && (
              <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                {error}
              </div>
            )}

            {!loading && !error && results.length === 0 && (
              <div className="py-6 text-center text-xs text-[#52607D] dark:text-slate-400">
                Không tìm thấy từ vựng phù hợp. Thử nhập từ khóa khác.
              </div>
            )}

            {results.length > 0 && (
              <div className="space-y-2">
                {results.map((item) => (
                  <div
                    key={item.id}
                    className="surface-paper rounded-2xl p-3 transition-colors hover:border-indigo-300 dark:hover:border-indigo-500"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-base font-bold text-[#202C49] dark:text-white">
                            {item.word}
                          </span>
                          {(item.ipa || item.ipa_uk || item.ipa_us) && (
                            <span className="font-mono text-xs text-indigo-600 dark:text-indigo-400">
                              /{item.ipa || item.ipa_uk || item.ipa_us}/
                            </span>
                          )}
                          {item.pos && (
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                              {item.pos}
                            </span>
                          )}
                          {item.cefr && (
                            <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-900/60 dark:text-indigo-300">
                              {item.cefr}
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-sm font-medium text-[#202C49]/90 dark:text-slate-200">
                          {item.meaning_vi || item.definition_en || 'Chưa có giải nghĩa'}
                        </p>
                        {item.example_en && (
                          <p className="mt-1 text-xs italic text-[#52607D] dark:text-slate-400">
                            “{item.example_en}”
                          </p>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => zopaAudio.playWord(item.word, preferredAccent)}
                          className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-[#202C49] hover:border-indigo-300 hover:text-indigo-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                          title={`Nghe phát âm (${preferredAccent})`}
                        >
                          <Volume2 className="h-3.5 w-3.5 text-indigo-500" />
                          <span>{preferredAccent}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleAddSrs(item)}
                          disabled={!!srsIds[item.id]}
                          className="inline-flex items-center gap-1 rounded-xl border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100 disabled:opacity-60 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                          title="Thêm vào bộ thẻ SRS"
                        >
                          {srsIds[item.id] ? (
                            <Check className="h-3.5 w-3.5" />
                          ) : (
                            <PlusCircle className="h-3.5 w-3.5" />
                          )}
                          <span>{srsIds[item.id] ? 'Đã thêm SRS' : 'SRS'}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSaveNote(item)}
                          disabled={!!savedIds[item.id]}
                          className="inline-flex items-center gap-1 rounded-xl border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-700 hover:bg-amber-100 disabled:opacity-60 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                          title="Lưu vào Sổ tay học tập"
                        >
                          {savedIds[item.id] ? (
                            <Check className="h-3.5 w-3.5" />
                          ) : (
                            <BookmarkPlus className="h-3.5 w-3.5" />
                          )}
                          <span>{savedIds[item.id] ? 'Đã lưu' : 'Sổ tay'}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
