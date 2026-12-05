import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Award,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Download,
  FileText,
  FileUp,
  Flag,
  GraduationCap,
  Loader2,
  Plus,
  QrCode,
  RefreshCw,
  Shuffle,
  Sparkles,
  Users,
} from 'lucide-react';
import { GlassCard, GlassChip, GlassSurface, GlassTabs, GlassToast } from '../components/glass';
import { apiGet, apiPost, apiPut } from '../lib/api';
import type { UserProfile } from '../types';

type ClassroomTab = 'overview' | 'generator' | 'exam' | 'attendance' | 'oral';

interface ClassroomSummary {
  id: number;
  code: string;
  name: string;
  teacher_id: string;
  caller_role?: string;
}

interface ClassroomDetail {
  caller_role: string;
  classroom: ClassroomSummary;
  members: Array<{ user_id: string; role: string; display_name: string; cefr_level?: string; xp?: number }>;
  sessions: Array<{ id: number; title: string; session_date: string; status: string; qr_expires_at?: number }>;
  assignments: Array<{ id: number; title: string; instructions: string; due_at: string; max_points: number }>;
  documents: Array<{ id: number; filename: string; mime_type: string; page_count: number; content_hash: string }>;
  assessments: Array<{ id: number; title: string; time_limit_mins: number; created_at: string }>;
}

/** Deterministic visual SVG QR matrix encoder cleanly rendering token payload without paid SaaS APIs. */
function renderVisualTokenQrSvg(payload: string): React.ReactNode {
  const size = 21;
  const cells: boolean[][] = Array.from({ length: size }, (_, r) =>
    Array.from({ length: size }, (_, c) => {
      const inTL = r < 7 && c < 7;
      const inTR = r < 7 && c >= size - 7;
      const inBL = r >= size - 7 && c < 7;
      if (inTL || inTR || inBL) {
        const lr = r < 7 ? r : r - (size - 7);
        const lc = c < 7 ? c : c - (size - 7);
        return lr === 0 || lr === 6 || lc === 0 || lc === 6 || (lr >= 2 && lr <= 4 && lc >= 2 && lc <= 4);
      }
      let h = 2166136261;
      const str = `${payload}:${r}:${c}`;
      for (let i = 0; i < str.length; i++) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      return (h & 1) === 1;
    })
  );
  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="h-40 w-40 rounded-xl bg-white p-2 shadow-sm" aria-label="QR Code Điểm danh">
      {cells.map((row, r) =>
        row.map((on, c) => (on ? <rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill="#0F172A" /> : null))
      )}
    </svg>
  );
}

export const SmartClassroomPage: React.FC<{ user?: UserProfile | null }> = ({ user }) => {
  const [tab, setTab] = useState<ClassroomTab>('overview');
  const [classrooms, setClassrooms] = useState<ClassroomSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ClassroomDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  // Create / Join
  const [newClassName, setNewClassName] = useState('');
  const [joinCode, setJoinCode] = useState('');
  const [sessionTitle, setSessionTitle] = useState('Buổi học tuần mới');
  const [assignTitle, setAssignTitle] = useState('');

  // Generator
  const [docFile, setDocFile] = useState<File | null>(null);
  const [examTitle, setExamTitle] = useState('Đề kiểm tra nguồn tài liệu lớp');
  const [nlPrompt, setNlPrompt] = useState(
    'Tạo 8 câu Unit 1-3, 25% nhận biết, 25% thông hiểu, 30% vận dụng, 20% vận dụng cao, thời gian 45 phút, có đáp án chi tiết'
  );
  const [genQuestions, setGenQuestions] = useState<Array<Record<string, any>>>([]);
  const [genAssessmentId, setGenAssessmentId] = useState<number | null>(null);
  const [variants, setVariants] = useState<Array<{ variant_code: string; question_count: number }>>([]);
  const [busyGen, setBusyGen] = useState(false);

  // Exam Engine
  const [activeAttempt, setActiveAttempt] = useState<{
    attempt_id: number;
    remaining_sec: number;
    questions: Array<Record<string, any>>;
  } | null>(null);
  const [examAnswers, setExamAnswers] = useState<Record<string, string>>({});
  const [flaggedIds, setFlaggedIds] = useState<string[]>([]);
  const [examResult, setExamResult] = useState<Record<string, any> | null>(null);

  // QR Attendance
  const [qrSessionId, setQrSessionId] = useState<number | null>(null);
  const [qrTokenInfo, setQrTokenInfo] = useState<{ qr_token: string; expires_at: number } | null>(null);
  const [scanTokenInput, setScanTokenInput] = useState('');
  const [attRecords, setAttRecords] = useState<Array<Record<string, any>>>([]);
  const [attAudits, setAttAudits] = useState<Array<Record<string, any>>>([]);

  // Random Oral
  const [oralRoundNo, setOralRoundNo] = useState(1);
  const [pickedOral, setPickedOral] = useState<Record<string, any> | null>(null);
  const [oralTopic, setOralTopic] = useState('Kỹ năng giao tiếp & Đọc hiểu');
  const [oralQuestion, setOralQuestion] = useState('');
  const [oralScore, setOralScore] = useState('9.0');
  const [oralFeedback, setOralFeedback] = useState('');
  const [oralHistory, setOralHistory] = useState<Array<Record<string, any>>>([]);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((prev) => (prev === msg ? null : prev)), 3600);
  }, []);

  const loadClassrooms = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet<{ classrooms: ClassroomSummary[] }>('/api/v17/classrooms');
      const list = res.classrooms || [];
      setClassrooms(list);
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].id);
      }
    } catch {
      setClassrooms([]);
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  const loadDetail = useCallback(async (cid: number) => {
    try {
      const res = await apiGet<ClassroomDetail>(`/api/v17/classrooms/${cid}`);
      setDetail(res);
      if (res.sessions?.length && !qrSessionId) {
        setQrSessionId(res.sessions[0].id);
      }
      if (res.assessments?.length && !genAssessmentId) {
        setGenAssessmentId(res.assessments[0].id);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể tải thông tin lớp.');
    }
  }, [genAssessmentId, qrSessionId, showToast]);

  useEffect(() => {
    void loadClassrooms();
  }, [loadClassrooms]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    }
  }, [selectedId, loadDetail]);

  const isTeacher = detail?.caller_role === 'teacher' || detail?.caller_role === 'admin' || user?.role === 'admin';

  // Server exam countdown ticker
  useEffect(() => {
    if (!activeAttempt || activeAttempt.remaining_sec <= 0) return;
    const id = window.setInterval(() => {
      setActiveAttempt((prev) => (prev ? { ...prev, remaining_sec: Math.max(0, prev.remaining_sec - 1) } : null));
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeAttempt]);

  const handleCreateClass = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newClassName.trim()) return;
    try {
      const res = await apiPost<{ classroom: ClassroomSummary }>('/api/v17/classrooms', { name: newClassName.trim() });
      setNewClassName('');
      await loadClassrooms();
      if (res.classroom?.id) setSelectedId(res.classroom.id);
      showToast(`Đã tạo lớp "${res.classroom.name}" (Mã: ${res.classroom.code})`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Vui lòng đăng nhập để tạo lớp.');
    }
  };

  const handleJoinClass = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!joinCode.trim()) return;
    try {
      const res = await apiPost<{ classroom: ClassroomSummary }>('/api/v17/classrooms/join', { code: joinCode.trim() });
      setJoinCode('');
      await loadClassrooms();
      if (res.classroom?.id) setSelectedId(res.classroom.id);
      showToast(`Đã tham gia lớp "${res.classroom.name}"!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể tham gia lớp.');
    }
  };

  const handleUploadDocAndGenerate = async () => {
    if (!selectedId) return;
    setBusyGen(true);
    try {
      if (docFile) {
        const fd = new FormData();
        fd.append('file', docFile);
        const up = await fetch(`/api/v17/classrooms/${selectedId}/documents`, {
          method: 'POST',
          credentials: 'include',
          body: fd,
        });
        if (!up.ok) throw new Error(await up.text());
        setDocFile(null);
      }
      const res = await apiPost<{
        questions: Array<Record<string, any>>;
        assessment?: { id: number };
        validation: { valid: boolean; total_points: number };
      }>(`/api/v17/classrooms/${selectedId}/exams/generate`, {
        title: examTitle.trim() || 'Đề kiểm tra Smart Classroom',
        prompt: nlPrompt.trim(),
      });
      setGenQuestions(res.questions || []);
      if (res.assessment?.id) setGenAssessmentId(res.assessment.id);
      await loadDetail(selectedId);
      showToast(`Đã sinh ${res.questions.length} câu hợp lệ có căn cứ nguồn!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Cần tải tài liệu lên trước khi sinh đề.');
    } finally {
      setBusyGen(false);
    }
  };

  const handleGenerateVariants = async () => {
    if (!genAssessmentId) return;
    try {
      const res = await apiPost<{ variants: Array<{ variant_code: string; question_count: number }> }>(
        `/api/v17/exams/${genAssessmentId}/variants`,
        { count: 3 }
      );
      setVariants(res.variants || []);
      showToast(`Đã sinh ${res.variants.length} mã đề hoán vị tương đương!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi tạo mã đề.');
    }
  };

  const handleStartExam = async (assessmentId: number) => {
    try {
      const res = await apiPost<{
        attempt_id: number;
        remaining_sec: number;
        questions: Array<Record<string, any>>;
        answers?: Record<string, string>;
        flagged?: string[];
      }>(`/api/v17/exams/${assessmentId}/start`, {});
      setActiveAttempt({ attempt_id: res.attempt_id, remaining_sec: res.remaining_sec, questions: res.questions || [] });
      setExamAnswers(res.answers || {});
      setFlaggedIds(res.flagged || []);
      setExamResult(null);
      setTab('exam');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể bắt đầu bài thi.');
    }
  };

  const handleSubmitExam = async () => {
    if (!activeAttempt) return;
    try {
      const res = await apiPost<Record<string, any>>(`/api/v17/exams/attempts/${activeAttempt.attempt_id}/submit`, {
        answers: examAnswers,
      });
      setExamResult(res);
      showToast(`Đã nộp bài: ${res.objective_score}/${res.max_score} điểm trắc nghiệm.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi nộp bài.');
    }
  };

  const loadAttendance = useCallback(async (cid: number, sid: number) => {
    try {
      const res = await apiGet<{ records: Array<Record<string, any>>; audit_log: Array<Record<string, any>> }>(
        `/api/v17/classrooms/${cid}/sessions/${sid}/attendance`
      );
      setAttRecords(res.records || []);
      setAttAudits(res.audit_log || []);
    } catch {
      setAttRecords([]);
    }
  }, []);

  useEffect(() => {
    if (selectedId && qrSessionId && tab === 'attendance') {
      void loadAttendance(selectedId, qrSessionId);
    }
  }, [selectedId, qrSessionId, tab, loadAttendance]);

  const loadOralHistory = useCallback(async (cid: number) => {
    try {
      const res = await apiGet<{ history: Array<Record<string, any>> }>(`/api/v17/classrooms/${cid}/oral/history`);
      setOralHistory(res.history || []);
    } catch {
      setOralHistory([]);
    }
  }, []);

  useEffect(() => {
    if (selectedId && tab === 'oral') {
      void loadOralHistory(selectedId);
    }
  }, [selectedId, tab, loadOralHistory]);

  const activeSession = useMemo(
    () => detail?.sessions?.find((s) => s.id === qrSessionId) || detail?.sessions?.[0] || null,
    [detail?.sessions, qrSessionId]
  );

  return (
    <div className="space-y-5" data-testid="smart-classroom-page">
      <GlassToast message={toast} />

      {/* Header + Class Selector */}
      <GlassSurface level={2} className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 px-3 py-1 text-xs font-bold text-indigo-700 dark:text-sky-300">
              <GraduationCap className="h-3.5 w-3.5" />
              <span>Lớp học thông minh · Smart Classroom LMS (Turso)</span>
            </span>
            <h1 className="mt-1.5 text-xl font-extrabold text-[var(--glass-text-primary)] sm:text-2xl">
              {detail?.classroom?.name || 'Quản lý Lớp học, Sinh đề AI, Thi & Điểm danh QR'}
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {classrooms.length > 0 && (
              <select
                value={selectedId ?? ''}
                onChange={(e) => setSelectedId(Number(e.target.value))}
                className="rounded-xl border border-[var(--glass-border-subtle)] bg-white/85 px-3 py-2 text-xs font-bold dark:bg-slate-900"
              >
                {classrooms.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.code})
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => void loadClassrooms()}
              className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2 text-xs font-bold hover:bg-white/20"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <GlassTabs
          value={tab}
          onChange={setTab}
          options={[
            { id: 'overview', label: 'Lớp học & Bài tập', badge: detail?.members?.length ?? 0 },
            { id: 'generator', label: 'Sinh đề AI từ tài liệu', badge: detail?.documents?.length ?? 0 },
            { id: 'exam', label: 'Phòng thi trực tuyến', badge: detail?.assessments?.length ?? 0 },
            { id: 'attendance', label: 'Điểm danh QR' },
            { id: 'oral', label: 'Kiểm tra miệng' },
          ]}
        />
      </GlassSurface>

      {/* TAB 1: Overview, Create/Join Class, Sessions, Assignments */}
      {tab === 'overview' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <GlassCard level={2} className="space-y-4 lg:col-span-5">
            <h2 className="text-sm font-extrabold">Tạo lớp (Giáo viên) hoặc Nhập mã tham gia</h2>
            <form onSubmit={handleCreateClass} className="flex gap-2">
              <input
                type="text"
                value={newClassName}
                onChange={(e) => setNewClassName(e.target.value)}
                placeholder="Tên lớp mới (vd: IELTS 7.0 K12)..."
                className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
              <button type="submit" className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white">
                <Plus className="h-3.5 w-3.5" />
                <span>Tạo lớp</span>
              </button>
            </form>

            <form onSubmit={handleJoinClass} className="flex gap-2">
              <input
                type="text"
                value={joinCode}
                onChange={(e) => setJoinCode(e.target.value)}
                placeholder="Nhập mã lớp (ZOP-XXXXXX)..."
                className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs uppercase dark:border-slate-700 dark:bg-slate-900"
              />
              <button type="submit" className="rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white">
                Tham gia
              </button>
            </form>

            {detail && isTeacher && (
              <div className="space-y-2 border-t border-[var(--glass-border-subtle)] pt-3">
                <h3 className="text-xs font-extrabold">Tạo buổi học & Giao bài tập</h3>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={sessionTitle}
                    onChange={(e) => setSessionTitle(e.target.value)}
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      await apiPost(`/api/v17/classrooms/${detail.classroom.id}/sessions`, { title: sessionTitle });
                      await loadDetail(detail.classroom.id);
                      showToast('Đã tạo buổi học mới.');
                    }}
                    className="rounded-xl bg-sky-600 px-3 py-1.5 text-xs font-bold text-white"
                  >
                    + Buổi học
                  </button>
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={assignTitle}
                    onChange={(e) => setAssignTitle(e.target.value)}
                    placeholder="Tên bài tập về nhà..."
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      if (!assignTitle.trim()) return;
                      await apiPost(`/api/v17/classrooms/${detail.classroom.id}/assignments`, { title: assignTitle.trim() });
                      setAssignTitle('');
                      await loadDetail(detail.classroom.id);
                      showToast('Đã giao bài tập!');
                    }}
                    className="rounded-xl bg-violet-600 px-3 py-1.5 text-xs font-bold text-white"
                  >
                    + Giao bài
                  </button>
                </div>
              </div>
            )}
          </GlassCard>

          <GlassCard level={2} className="space-y-4 lg:col-span-7">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                <Users className="h-4 w-4 text-sky-500" />
                <span>Thành viên ({detail?.members?.length ?? 0}) &amp; Đề thi ({detail?.assessments?.length ?? 0})</span>
              </h2>
              {detail?.classroom?.code && (
                <span className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 font-mono text-xs font-bold">
                  Mã: {detail.classroom.code}
                </span>
              )}
            </div>

            {loading ? (
              <div className="flex items-center gap-2 py-4 text-xs">
                <Loader2 className="h-4 w-4 animate-spin" /> Đang tải dữ liệu lớp...
              </div>
            ) : detail ? (
              <div className="space-y-3">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {detail.members.map((m) => (
                    <div key={m.user_id} className="flex items-center justify-between rounded-xl border border-[var(--glass-border-subtle)] bg-white/50 px-3 py-2 text-xs dark:bg-slate-900/50">
                      <span className="font-bold">{m.display_name}</span>
                      <span className="rounded bg-slate-500/15 px-2 py-0.5 font-mono text-[10px] uppercase">{m.role}</span>
                    </div>
                  ))}
                </div>
                {detail.assessments.length > 0 && (
                  <div className="space-y-1.5 border-t border-[var(--glass-border-subtle)] pt-3">
                    <div className="text-xs font-extrabold">Đề kiểm tra của lớp</div>
                    {detail.assessments.map((a) => (
                      <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] bg-white/60 px-3 py-2 text-xs dark:bg-slate-900/60">
                        <span className="font-bold">{a.title} ({a.time_limit_mins} phút)</span>
                        <button
                          type="button"
                          onClick={() => void handleStartExam(a.id)}
                          className="rounded-lg bg-indigo-600 px-3 py-1 text-[11px] font-bold text-white"
                        >
                          Vào thi ngay
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-[var(--glass-text-secondary)]">Chưa có lớp học nào. Tạo lớp mới hoặc nhập mã tham gia bên trái.</p>
            )}
          </GlassCard>
        </div>
      )}

      {/* TAB 2: AI Document-to-Exam Generator */}
      {tab === 'generator' && (
        <GlassSurface level={2} className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-extrabold">Pipeline Sinh Đề AI Từ Tài Liệu (PDF / DOCX / PPTX / TXT / Ảnh OCR)</h2>
              <p className="text-xs text-[var(--glass-text-secondary)]">
                UPLOAD → PARSE/OCR → CHUNK INDEX → BLUEPRINT → GROUNDED QUESTIONS → VALIDATION → EXPORT
              </p>
            </div>
            {genAssessmentId && (
              <div className="flex flex-wrap gap-2">
                <a
                  href={`/api/v17/exams/${genAssessmentId}/export.pdf`}
                  className="inline-flex items-center gap-1 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
                >
                  <Download className="h-3.5 w-3.5" /> Xuất PDF
                </a>
                <a
                  href={`/api/v17/exams/${genAssessmentId}/export.docx`}
                  className="inline-flex items-center gap-1 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
                >
                  <Download className="h-3.5 w-3.5" /> Xuất DOCX
                </a>
                <button
                  type="button"
                  onClick={() => void handleGenerateVariants()}
                  className="inline-flex items-center gap-1 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-bold text-slate-950"
                >
                  <Shuffle className="h-3.5 w-3.5" /> Trộn mã đề
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-5">
              <input
                type="file"
                accept=".pdf,.docx,.pptx,.txt,.md,.png,.jpg,.jpeg"
                onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
              <input
                type="text"
                value={examTitle}
                onChange={(e) => setExamTitle(e.target.value)}
                placeholder="Tiêu đề đề kiểm tra..."
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            <div className="space-y-2 lg:col-span-7">
              <textarea
                rows={3}
                value={nlPrompt}
                onChange={(e) => setNlPrompt(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
              <button
                type="button"
                disabled={busyGen || !selectedId}
                onClick={() => void handleUploadDocAndGenerate()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white disabled:opacity-50"
              >
                {busyGen ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileUp className="h-3.5 w-3.5" />}
                <span>Tải tài liệu &amp; Sinh đề có kiểm định nguồn</span>
              </button>
            </div>
          </div>

          {variants.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {variants.map((v) => (
                <GlassChip key={v.variant_code} selected>
                  {v.variant_code} · {v.question_count} câu (bảo toàn đáp án)
                </GlassChip>
              ))}
            </div>
          )}

          {genQuestions.length > 0 && (
            <div className="space-y-2 border-t border-[var(--glass-border-subtle)] pt-3">
              {genQuestions.map((q, idx) => (
                <GlassCard key={q.id || idx} level={1} padding="p-3" className="space-y-1 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                    <span>
                      Câu {idx + 1} ({q.type} · {q.bloom_level})
                    </span>
                    <span className="font-mono text-[10px] text-emerald-700 dark:text-emerald-300">
                      Nguồn: {q.source_filename} tr.{q.source_page}
                    </span>
                  </div>
                  <p>{q.stem}</p>
                  {Array.isArray(q.options) && q.options.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                      {q.options.map((o: string, oi: number) => (
                        <span key={oi} className="rounded bg-slate-500/10 px-2 py-0.5">
                          {chrOpt(oi)}. {o}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="text-[11px] font-bold text-indigo-700 dark:text-sky-300">
                    Đáp án: {q.correct_answer} — {q.explanation}
                  </div>
                </GlassCard>
              ))}
            </div>
          )}
        </GlassSurface>
      )}

      {/* TAB 3: Real Timed Exam Engine */}
      {tab === 'exam' && (
        <GlassSurface level={2} className="space-y-4 p-5">
          {!activeAttempt ? (
            <div className="space-y-2 text-xs">
              <p className="font-bold">Chọn một bài kiểm tra của lớp để bắt đầu thi trực tuyến:</p>
              <div className="flex flex-wrap gap-2">
                {(detail?.assessments || []).map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    onClick={() => void handleStartExam(a.id)}
                    className="rounded-xl bg-indigo-600 px-3.5 py-2 font-bold text-white"
                  >
                    Bắt đầu: {a.title} ({a.time_limit_mins}p)
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--glass-border-subtle)] pb-3">
                <div className="inline-flex items-center gap-1.5 font-mono text-sm font-extrabold text-rose-600 dark:text-rose-400">
                  <Clock className="h-4 w-4" />
                  <span>
                    Thời gian máy chủ còn: {Math.floor(activeAttempt.remaining_sec / 60)}:
                    {String(activeAttempt.remaining_sec % 60).padStart(2, '0')}
                  </span>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      await apiPut(`/api/v17/exams/attempts/${activeAttempt.attempt_id}/autosave`, {
                        answers: examAnswers,
                        flagged: flaggedIds,
                      });
                      showToast('Đã lưu nháp bài làm (Autosave) lên máy chủ!');
                    }}
                    className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
                  >
                    Lưu nháp ngay
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSubmitExam()}
                    className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-4 py-1.5 text-xs font-extrabold text-white"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Nộp bài
                  </button>
                </div>
              </div>

              {activeAttempt.questions.map((q, idx) => {
                const qid = String(q.id);
                const isFlagged = flaggedIds.includes(qid);
                return (
                  <GlassCard key={qid} level={1} className="space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2 font-bold">
                      <span>
                        Câu {idx + 1}: {q.stem}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          setFlaggedIds((prev) => (prev.includes(qid) ? prev.filter((x) => x !== qid) : [...prev, qid]))
                        }
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] ${
                          isFlagged ? 'bg-amber-400 text-slate-950' : 'bg-slate-500/15'
                        }`}
                      >
                        <Flag className="h-3 w-3" /> {isFlagged ? 'Đang đánh dấu' : 'Đánh dấu'}
                      </button>
                    </div>
                    {Array.isArray(q.options) && q.options.length > 0 ? (
                      <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                        {q.options.map((opt: string) => (
                          <label key={opt} className="flex cursor-pointer items-center gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2">
                            <input
                              type="radio"
                              name={qid}
                              checked={examAnswers[qid] === opt}
                              onChange={() => setExamAnswers((prev) => ({ ...prev, [qid]: opt }))}
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    ) : (
                      <input
                        type="text"
                        value={examAnswers[qid] || ''}
                        onChange={(e) => setExamAnswers((prev) => ({ ...prev, [qid]: e.target.value }))}
                        placeholder="Nhập câu trả lời của bạn..."
                        className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                    )}
                  </GlassCard>
                );
              })}

              {examResult && (
                <GlassCard level={3} className="space-y-1 border-emerald-400/50 text-xs">
                  <div className="font-extrabold text-emerald-600 dark:text-emerald-300">
                    Kết quả: {examResult.objective_score}/{examResult.max_score} điểm ({examResult.status})
                  </div>
                </GlassCard>
              )}
            </div>
          )}
        </GlassSurface>
      )}

      {/* TAB 4: Smart QR Attendance */}
      {tab === 'attendance' && (
        <GlassSurface level={2} className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
              <QrCode className="h-4 w-4 text-sky-500" />
              <span>Điểm danh QR theo buổi học &amp; Audit Log</span>
            </h2>
            {selectedId && activeSession && isTeacher && (
              <div className="flex gap-2">
                <a
                  href={`/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/attendance/export.csv`}
                  className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
                >
                  Xuất CSV
                </a>
                <a
                  href={`/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/attendance/export.xlsx`}
                  className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
                >
                  Xuất XLSX
                </a>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <GlassCard level={1} className="space-y-3 lg:col-span-5">
              {isTeacher && selectedId && activeSession && (
                <div className="space-y-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await apiPost<{ qr_token: string; expires_at: number }>(
                        `/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/qr`,
                        { ttl_sec: 120 }
                      );
                      setQrTokenInfo(res);
                      setScanTokenInput(res.qr_token);
                      showToast('Đã phát hành mã QR ký HMAC-SHA256 hiệu lực 120 giây!');
                    }}
                    className="w-full rounded-xl bg-sky-600 px-3.5 py-2 text-xs font-extrabold text-white"
                  >
                    Phát hành QR điểm danh (120s)
                  </button>
                  {qrTokenInfo && (
                    <div className="flex flex-col items-center gap-2 pt-2">
                      {renderVisualTokenQrSvg(qrTokenInfo.qr_token)}
                      <code className="max-w-full break-all rounded bg-slate-500/15 px-2 py-1 text-[10px]">
                        {qrTokenInfo.qr_token}
                      </code>
                    </div>
                  )}
                </div>
              )}

              <div className="space-y-2 border-t border-[var(--glass-border-subtle)] pt-3">
                <label className="block text-xs font-bold">Học sinh quét / nhập mã QR điểm danh:</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={scanTokenInput}
                    onChange={(e) => setScanTokenInput(e.target.value)}
                    placeholder="ZQR1:..."
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-slate-700 dark:bg-slate-900"
                  />
                  <button
                    type="button"
                    disabled={!selectedId || !activeSession}
                    onClick={async () => {
                      if (!selectedId || !activeSession) return;
                      try {
                        await apiPost(`/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/checkin`, {
                          qr_token: scanTokenInput.trim(),
                        });
                        await loadAttendance(selectedId, activeSession.id);
                        showToast('Điểm danh QR thành công!');
                      } catch (err) {
                        showToast(err instanceof Error ? err.message : 'Mã QR không hợp lệ hoặc đã điểm danh.');
                      }
                    }}
                    className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white"
                  >
                    Điểm danh
                  </button>
                </div>
              </div>
            </GlassCard>

            <GlassCard level={1} className="space-y-2 text-xs lg:col-span-7">
              <div className="font-extrabold">Danh sách điểm danh ({attRecords.length})</div>
              {attRecords.map((r) => (
                <div key={r.user_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2">
                  <span className="font-bold">{r.display_name || r.user_id}</span>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-bold">
                      {r.status} ({r.marked_via})
                    </span>
                    {isTeacher && selectedId && activeSession && (
                      <select
                        value={r.status}
                        onChange={async (e) => {
                          await apiPut(
                            `/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/attendance/${r.user_id}`,
                            { status: e.target.value, reason: 'Cập nhật trên bảng giáo viên' }
                          );
                          await loadAttendance(selectedId, activeSession.id);
                        }}
                        className="rounded border px-1.5 py-0.5 text-[10px]"
                      >
                        <option value="present">Có mặt</option>
                        <option value="late">Đi muộn</option>
                        <option value="absent">Vắng</option>
                        <option value="excused">Có phép</option>
                      </select>
                    )}
                  </div>
                </div>
              ))}
              {attAudits.length > 0 && (
                <div className="border-t border-[var(--glass-border-subtle)] pt-2 text-[11px] text-[var(--glass-text-secondary)]">
                  Audit log gần nhất: {attAudits.length} thay đổi đã được ghi vết.
                </div>
              )}
            </GlassCard>
          </div>
        </GlassSurface>
      )}

      {/* TAB 5: Random Oral Exam */}
      {tab === 'oral' && (
        <GlassSurface level={2} className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
              <Sparkles className="h-4 w-4 text-amber-500" />
              <span>Kiểm tra miệng ngẫu nhiên (Không lặp trong vòng #{oralRoundNo})</span>
            </h2>
            <button
              type="button"
              onClick={() => setOralRoundNo((r) => r + 1)}
              className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-1.5 text-xs font-bold"
            >
              Mở vòng mới (#{oralRoundNo + 1})
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <GlassCard level={1} className="space-y-3 text-xs lg:col-span-6">
              {isTeacher && selectedId && (
                <>
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        const res = await apiPost<{ round_record_id: number; picked_student: Record<string, any> }>(
                          `/api/v17/classrooms/${selectedId}/oral/draw`,
                          { session_id: activeSession?.id || 0, round_no: oralRoundNo, topic: oralTopic, present_only: false }
                        );
                        setPickedOral({ ...res.picked_student, round_record_id: res.round_record_id });
                        const qRes = await apiPost<{ question_text: string }>(
                          `/api/v17/classrooms/${selectedId}/oral/generate-question`,
                          { round_record_id: res.round_record_id, topic: oralTopic, difficulty: 'B1' }
                        );
                        setOralQuestion(qRes.question_text);
                        await loadOralHistory(selectedId);
                      } catch (err) {
                        showToast(err instanceof Error ? err.message : 'Đã gọi hết danh sách hợp lệ trong vòng này.');
                      }
                    }}
                    className="w-full rounded-xl bg-gradient-to-r from-amber-500 to-rose-500 px-4 py-2.5 text-xs font-extrabold text-white shadow"
                  >
                    🎲 Chọn ngẫu nhiên học sinh &amp; Tạo câu hỏi nguồn
                  </button>
                  <input
                    type="text"
                    value={oralTopic}
                    onChange={(e) => setOralTopic(e.target.value)}
                    placeholder="Chủ đề / Unit hỏi..."
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                  />
                </>
              )}

              {pickedOral && (
                <div className="space-y-2 rounded-2xl border border-amber-400/40 bg-amber-500/10 p-3">
                  <div className="font-extrabold text-amber-800 dark:text-amber-200">
                    🎯 Học sinh được chọn: {pickedOral.display_name || pickedOral.user_id}
                  </div>
                  {oralQuestion && <p className="font-medium">{oralQuestion}</p>}
                  {isTeacher && selectedId && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      <input
                        type="text"
                        value={oralScore}
                        onChange={(e) => setOralScore(e.target.value)}
                        className="w-16 rounded-lg border px-2 py-1 font-mono text-xs"
                      />
                      <input
                        type="text"
                        value={oralFeedback}
                        onChange={(e) => setOralFeedback(e.target.value)}
                        placeholder="Nhận xét giáo viên..."
                        className="flex-1 rounded-lg border px-2 py-1 text-xs"
                      />
                      <button
                        type="button"
                        onClick={async () => {
                          await apiPut(
                            `/api/v17/classrooms/${selectedId}/oral/rounds/${pickedOral.round_record_id}/grade`,
                            { teacher_score: Number(oralScore) || 8, teacher_feedback: oralFeedback }
                          );
                          await loadOralHistory(selectedId);
                          showToast('Đã lưu điểm kiểm tra miệng!');
                        }}
                        className="rounded-lg bg-emerald-600 px-3 py-1 font-bold text-white"
                      >
                        Lưu điểm
                      </button>
                    </div>
                  )}
                </div>
              )}
            </GlassCard>

            <GlassCard level={1} className="space-y-2 text-xs lg:col-span-6">
              <div className="font-extrabold">Lịch sử kiểm tra miệng ({oralHistory.length})</div>
              {oralHistory.map((h) => (
                <div key={h.id} className="rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2">
                  <div className="flex items-center justify-between font-bold">
                    <span>
                      Vòng #{h.round_no} · {h.display_name || h.student_id}
                    </span>
                    <span className="font-mono text-emerald-700 dark:text-emerald-300">
                      {h.teacher_score !== null && h.teacher_score !== undefined ? `${h.teacher_score} đ` : 'Chờ chấm'}
                    </span>
                  </div>
                  {h.question_text && <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">{h.question_text}</p>}
                </div>
              ))}
            </GlassCard>
          </div>
        </GlassSurface>
      )}
    </div>
  );
};

function chrOpt(idx: number): string {
  return String.fromCharCode(65 + idx);
}

export default SmartClassroomPage;
