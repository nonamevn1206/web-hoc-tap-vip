import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Plus, Search } from 'lucide-react';
import {
  formatMmSs,
  normalizeRawLines,
  SharedMusicVideoStudio,
  type InstrumentalGap,
  type LyricLine,
  type MusicTrackDetail,
  type MusicTrackSummary,
  type RecordingIdentity,
} from '../components/SharedMusicVideoStudio';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';

const GENRES = ['ALL', 'Pop', 'Ballad', 'Rock', 'R&B', 'Indie', 'EDM', 'Acoustic', 'Soul'];

export const MusicStudioPage: React.FC = () => {
  const [tracks, setTracks] = useState<MusicTrackSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [genre, setGenre] = useState('ALL');
  const [cefr, setCefr] = useState('');
  const [query, setQuery] = useState('');
  const [activeTrack, setActiveTrack] = useState<MusicTrackDetail | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [importUrl, setImportUrl] = useState('');
  const [importing, setImporting] = useState(false);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => setToastMsg((prev) => (prev === msg ? null : prev)), 3600);
  }, []);

  const fetchTrackDetail = useCallback(async (id: number): Promise<MusicTrackDetail> => {
    try {
      const timing = await apiGet<{
        track_id: number;
        slug: string;
        title: string;
        artist: string;
        genre: string;
        cefr: string;
        youtube_id: string;
        duration_sec: number;
        recording_identity: RecordingIdentity;
        global_offset_ms: number;
        sync_offset_sec: number;
        timing_source: string;
        review_state: string;
        instrumental_gaps: InstrumentalGap[];
        lines: LyricLine[];
      }>(`/api/immersion/music/${id}/timing`);
      return {
        id: timing.track_id,
        slug: timing.slug,
        title: timing.title,
        artist: timing.artist,
        genre: timing.genre,
        cefr: timing.cefr,
        youtube_id: timing.youtube_id,
        duration_sec: timing.duration_sec,
        recording_identity: timing.recording_identity,
        global_offset_ms: timing.global_offset_ms,
        sync_offset_sec: timing.sync_offset_sec,
        timing_source: timing.timing_source,
        review_state: timing.review_state,
        instrumental_gaps: timing.instrumental_gaps || [],
        lyrics: normalizeRawLines(timing.lines || [], timing.duration_sec),
      };
    } catch {
      const res = await apiGet<{
        track: MusicTrackSummary & { lyrics: Array<Partial<LyricLine>>; sync_offset_sec?: number };
      }>(`/api/music/tracks/${id}`);
      const tr = res.track;
      const gOff = Math.round(Number(tr.sync_offset_sec || 0) * 1000);
      return {
        ...tr,
        global_offset_ms: gOff,
        timing_source: 'lrc_imported_end_normalized',
        review_state: 'auto_normalized_needs_review',
        recording_identity: {
          provider: 'youtube',
          provider_id: tr.youtube_id,
          duration_sec: tr.duration_sec,
          edition: 'official_audio_sync',
        },
        instrumental_gaps: [],
        lyrics: normalizeRawLines(tr.lyrics || [], tr.duration_sec),
      };
    }
  }, []);

  const loadTracks = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (genre !== 'ALL') params.set('genre', genre);
      if (cefr) params.set('cefr', cefr);
      if (query.trim()) params.set('q', query.trim());
      const res = await apiGet<{ tracks?: MusicTrackSummary[] }>(`/api/music/tracks?${params.toString()}`);
      const list = res.tracks || [];
      setTracks(list);
      if (list.length > 0 && !activeTrack) {
        const detail = await fetchTrackDetail(list[0].id);
        setActiveTrack(detail);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi tải danh sách bài hát.');
    } finally {
      setLoading(false);
    }
  }, [genre, cefr, query, activeTrack, fetchTrackDetail, showToast]);

  useEffect(() => {
    const t = window.setTimeout(() => void loadTracks(), 150);
    return () => window.clearTimeout(t);
  }, [loadTracks]);

  useEffect(() => {
    zopaBus.setModuleContext('music');
    return () => {
      zopaBus.setAudioPlaying(false);
      zopaAudio.stopAll();
    };
  }, []);

  const selectTrack = async (id: number) => {
    zopaAudio.stopAll();
    try {
      const detail = await fetchTrackDetail(id);
      setActiveTrack(detail);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể tải lời bài hát.');
    }
  };

  const handleImportSong = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importUrl.trim()) return;
    setImporting(true);
    try {
      const res = await apiPost<{ track: MusicTrackSummary & { lyrics: Array<Partial<LyricLine>> } }>('/api/music/import', {
        url: importUrl.trim(),
      });
      const tr = res.track;
      const detail: MusicTrackDetail = {
        ...tr,
        global_offset_ms: 0,
        timing_source: 'lrc_imported_end_normalized',
        review_state: 'auto_normalized_needs_review',
        recording_identity: {
          provider: 'youtube',
          provider_id: tr.youtube_id,
          duration_sec: tr.duration_sec,
          edition: 'official_audio_sync',
        },
        instrumental_gaps: [],
        lyrics: normalizeRawLines(tr.lyrics || [], tr.duration_sec),
      };
      zopaAudio.stopAll();
      setActiveTrack(detail);
      setImportUrl('');
      showToast(`Đã nhập bài hát "${detail.title}"!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi nhập link YouTube.');
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header + Import */}
      <div className="aurora-glass flex flex-col justify-between gap-4 rounded-3xl p-5 xl:flex-row xl:items-center">
        <div>
          <span className="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-fuchsia-500/15 px-3 py-1 text-xs font-bold text-fuchsia-700 dark:text-fuchsia-300">
            🎵 Apple Music Lyrics Studio · Đồng bộ nhịp thực tế
          </span>
          <h1 className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
            Học Tiếng Anh Qua Nhạc US-UK
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Đồng bộ lời theo thời gian thực, Karaoke &amp; Hát cùng lời, Điền từ, Nghe chép chính tả, Luyện phát âm &amp; Căn chỉnh nhịp.
          </p>
        </div>

        <form onSubmit={handleImportSong} className="flex w-full gap-2 xl:w-[440px]">
          <input
            type="text"
            value={importUrl}
            onChange={(e) => setImportUrl(e.target.value)}
            placeholder="Dán link YouTube bài hát muốn học..."
            className="flex-1 rounded-xl border border-slate-200 bg-white/85 px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />
          <button
            type="submit"
            disabled={importing}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            <span>Nhập nhạc</span>
          </button>
        </form>
      </div>

      {toastMsg && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-bold text-indigo-800 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200"
        >
          {toastMsg}
        </div>
      )}

      {/* Compact Horizontal Track Strip / Selector */}
      <div className="aurora-glass space-y-3 rounded-3xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1">
            {GENRES.map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => setGenre(g)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-bold transition ${
                  genre === g
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {g === 'ALL' ? 'Tất cả' : g}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={cefr}
              onChange={(e) => setCefr(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="">Mọi CEFR</option>
              {['A1', 'A2', 'B1', 'B2', 'C1'].map((l) => (
                <option key={l} value={l}>
                  {l}
                </option>
              ))}
            </select>
            <div className="relative w-52">
              <Search className="pointer-events-none absolute left-3 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Tìm tên bài hát, ca sĩ..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
            <span className="font-mono text-[11px] text-slate-400">{tracks.length} bài</span>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-4 text-xs text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-500" />
            Đang tải danh sách bài hát...
          </div>
        ) : (
          <div className="zopa-scrollbar flex gap-2 overflow-x-auto pb-1">
            {tracks.map((tr) => {
              const act = activeTrack?.id === tr.id;
              return (
                <button
                  key={tr.id}
                  type="button"
                  onClick={() => void selectTrack(tr.id)}
                  className={`min-w-[195px] max-w-[215px] shrink-0 rounded-xl border p-2.5 text-left transition ${
                    act
                      ? 'border-indigo-500 bg-indigo-50/90 shadow-sm dark:bg-indigo-950/60'
                      : 'border-slate-200/80 bg-slate-50/60 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-800/40'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="truncate text-xs font-extrabold text-slate-900 dark:text-white">{tr.title}</span>
                    <span className="rounded bg-indigo-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {tr.cefr}
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                    <span className="truncate">{tr.artist}</span>
                    <span className="font-mono">{formatMmSs(tr.duration_sec)}</span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Shared Liquid Glass Split-Screen Music Studio */}
      <SharedMusicVideoStudio
        activeTrack={activeTrack}
        variant="adult"
        allowVinylMode={true}
        stopperId="music-studio"
        onTrackUpdated={(merged) => setActiveTrack(merged)}
        onToast={showToast}
      />
    </div>
  );
};

export default MusicStudioPage;
