import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Award,
  BookOpen,
  Check,
  CheckCircle2,
  ClipboardCheck,
  ClipboardList,
  Clock,
  Copy,
  Cpu,
  Download,
  Eye,
  EyeOff,
  FileText,
  FileUp,
  Flag,
  FolderOpen,
  GraduationCap,
  Loader2,
  Lock,
  Plus,
  QrCode,
  RefreshCw,
  Shuffle,
  Sparkles,
  UploadCloud,
  Users,
  X,
} from 'lucide-react';
import {
  GlassButton,
  GlassCard,
  GlassChip,
  GlassNavItem,
  GlassSidebar,
  GlassSurface,
  GlassTabs,
  GlassToast,
} from '../components/glass';
import { apiGet, apiPost, apiPut, getAuthToken } from '../lib/api';
import type { UserProfile } from '../types';

type ClassroomTab =
  | 'overview'
  | 'assignments'
  | 'generator'
  | 'exam'
  | 'members'
  | 'gradebook'
  | 'attendance'
  | 'oral';

interface ClassroomSummary {
  id: number;
  code: string;
  name: string;
  teacher_id: string;
  caller_role?: string;
}

interface ClassroomAssessment {
  id: number;
  title: string;
  time_limit_mins: number;
  created_at: string;
  answers_published?: boolean;
  rubric_max?: number;
}

interface ClassroomAttemptSummary {
  id: number;
  assessment_id: number;
  status: string;
  objective_score: number;
  teacher_score?: number | null;
  max_score: number;
  started_at: string;
  submitted_at?: string;
}

interface ClassroomDetail {
  caller_role: string;
  classroom: ClassroomSummary;
  members: Array<{
    user_id: string;
    role: string;
    display_name: string;
    cefr_level?: string;
    xp?: number;
    joined_at?: string;
  }>;
  sessions: Array<{ id: number; title: string; session_date: string; status: string; qr_expires_at?: number }>;
  assignments: Array<{
    id: number;
    title: string;
    instructions: string;
    due_at: string;
    max_points: number;
    assessment_id?: number;
  }>;
  documents: Array<{
    id: number;
    filename: string;
    mime_type: string;
    page_count: number;
    content_hash: string;
    created_at?: string;
  }>;
  assessments: ClassroomAssessment[];
  my_attempts?: ClassroomAttemptSummary[];
}

interface GradebookData {
  caller_role: string;
  exam_attempts: Array<{
    attempt_id: number;
    assessment_id: number;
    assessment_title: string;
    user_id: string;
    display_name: string;
    status: string;
    objective_score: number;
    teacher_score: number | null;
    max_score: number;
    submitted_at: string;
  }>;
  oral_grades: Array<{
    id: number;
    user_id: string;
    display_name: string;
    round_no: number;
    topic: string;
    teacher_score: number | null;
    teacher_feedback: string;
    created_at: string;
  }>;
  attendance_summary: Array<{
    user_id: string;
    display_name: string;
    status: string;
    cnt: number;
  }>;
}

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

function chrOpt(idx: number): string {
  return String.fromCharCode(65 + idx);
}

async function downloadAuthenticatedFile(url: string, filename: string): Promise<void> {
  const headers = new Headers();
  const token = getAuthToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(url, { credentials: 'include', headers });
  if (!res.ok) {
    let msg = `Không thể tải xuống (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = String(data.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(objUrl), 1500);
}

export const SmartClassroomPage: React.FC<{ user?: UserProfile | null }> = ({ user }) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [tab, setTab] = useState<ClassroomTab>('overview');
  const [classrooms, setClassrooms] = useState<ClassroomSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ClassroomDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [copiedCode, setCopiedCode] = useState(false);

  // Create / Join / Session / Assignment
  const [newClassName, setNewClassName] = useState('');
  const [joinCode, setJoinCode] = useState('');
  const [sessionTitle, setSessionTitle] = useState('Buổi học tuần mới');
  const [assignTitle, setAssignTitle] = useState('');
  const [assignInstructions, setAssignInstructions] = useState('');
  const [assignDueAt, setAssignDueAt] = useState('');
  const [assignMaxPoints, setAssignMaxPoints] = useState('10');

  // Documents & Exam Generator (64MB Streaming Chunked Upload & Range Selector)
  const [docFile, setDocFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadJob, setUploadJob] = useState<{
    job_id: string;
    stage: string;
    status: string;
    bytes_received: number;
    total_bytes: number;
    speed_mbps: number;
    processed_pages: number;
    total_pages: number;
    cache_hit?: boolean;
    error_message?: string;
    chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
  } | null>(null);
  const uploadAbortRef = useRef<AbortController | null>(null);
  const [pageStart, setPageStart] = useState<string>('');
  const [pageEnd, setPageEnd] = useState<string>('');
  const [chapterTitle, setChapterTitle] = useState<string>('');
  const [docPreview, setDocPreview] = useState<{
    filename: string;
    extracted_text: string;
    page_count: number;
    chunks: Array<{ chunk_idx: number; page: number; text: string }>;
    chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
  } | null>(null);
  const [examTitle, setExamTitle] = useState('Đề kiểm tra nguồn tài liệu lớp');
  const [nlPrompt, setNlPrompt] = useState(
    'Tạo 8 câu Unit 1-3, 25% nhận biết, 25% thông hiểu, 30% vận dụng, 20% vận dụng cao, thời gian 45 phút, có đáp án chi tiết'
  );
  const [publishAnswersOnCreate, setPublishAnswersOnCreate] = useState(false);
  const [genQuestions, setGenQuestions] = useState<Array<Record<string, any>>>([]);
  const [genMeta, setGenMeta] = useState<{
    generation_engine?: string;
    ai_provider?: string;
    cloud_llm_question_count?: number;
    fallback_reason?: string | null;
  } | null>(null);
  const [genAssessmentId, setGenAssessmentId] = useState<number | null>(null);
  const [variants, setVariants] = useState<Array<{ variant_code: string; question_count: number }>>([]);
  const [busyGen, setBusyGen] = useState(false);

  // Exam Engine
  const [activeAttempt, setActiveAttempt] = useState<{
    attempt_id: number;
    assessment_id?: number;
    remaining_sec: number;
    questions: Array<Record<string, any>>;
  } | null>(null);
  const [examAnswers, setExamAnswers] = useState<Record<string, string>>({});
  const [flaggedIds, setFlaggedIds] = useState<string[]>([]);
  const [examResult, setExamResult] = useState<Record<string, any> | null>(null);
  const [teacherPreview, setTeacherPreview] = useState<{
    assessment: ClassroomAssessment;
    questions: Array<Record<string, any>>;
  } | null>(null);

  // Gradebook
  const [gradebook, setGradebook] = useState<GradebookData | null>(null);
  const [gradingDrafts, setGradingDrafts] = useState<Record<number, { score: string; feedback: string }>>({});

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
  const [oralDifficulty, setOralDifficulty] = useState('B1');
  const [oralPriorAnswer, setOralPriorAnswer] = useState('');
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
    setAuthRequired(false);
    try {
      const res = await apiGet<{ classrooms: ClassroomSummary[] }>('/api/v17/classrooms');
      const list = res.classrooms || [];
      setClassrooms(list);
      setSelectedId((prev) => (prev && list.some((c) => c.id === prev) ? prev : list[0]?.id ?? null));
    } catch (err) {
      const msg = err instanceof Error ? err.message : '';
      if (msg.includes('401') || msg.toLowerCase().includes('đăng nhập')) {
        setAuthRequired(true);
      }
      setClassrooms([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDetail = useCallback(
    async (cid: number) => {
      try {
        const res = await apiGet<ClassroomDetail>(`/api/v17/classrooms/${cid}`);
        setDetail(res);
        if (res.sessions?.length) {
          setQrSessionId((prev) => (prev && res.sessions.some((s) => s.id === prev) ? prev : res.sessions[0].id));
        } else {
          setQrSessionId(null);
        }
        if (res.assessments?.length) {
          setGenAssessmentId((prev) => (prev && res.assessments.some((a) => a.id === prev) ? prev : res.assessments[0].id));
        }
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Không thể tải thông tin lớp.');
      }
    },
    [showToast]
  );

  useEffect(() => {
    void loadClassrooms();
  }, [loadClassrooms]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    } else {
      setDetail(null);
    }
  }, [selectedId, loadDetail]);

  const isTeacher = detail?.caller_role === 'teacher' || detail?.caller_role === 'admin' || user?.role === 'admin';

  // Server exam countdown ticker
  useEffect(() => {
    if (!activeAttempt || activeAttempt.remaining_sec <= 0 || examResult) return;
    const id = window.setInterval(() => {
      setActiveAttempt((prev) => (prev ? { ...prev, remaining_sec: Math.max(0, prev.remaining_sec - 1) } : null));
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeAttempt, examResult]);

  // Periodic background autosave every 30s while exam is active
  useEffect(() => {
    if (!activeAttempt || examResult) return;
    const id = window.setInterval(() => {
      void apiPut(`/api/v17/exams/attempts/${activeAttempt.attempt_id}/autosave`, {
        answers: examAnswers,
        flagged: flaggedIds,
      }).catch(() => {});
    }, 30000);
    return () => window.clearInterval(id);
  }, [activeAttempt, examAnswers, examResult, flaggedIds]);

  const handleCopyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(true);
      showToast(`Đã sao chép mã lớp ${code}`);
      window.setTimeout(() => setCopiedCode(false), 2000);
    } catch {
      showToast(`Mã lớp: ${code}`);
    }
  };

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

  const CHUNK_SIZE_BYTES = 2 * 1024 * 1024;
  const MAX_CLASSROOM_UPLOAD_BYTES = 64 * 1024 * 1024;

  const pollClassroomJobUntilDone = async (classroomId: number, jobId: string, totalBytes: number) => {
    for (let attempt = 0; attempt < 240; attempt += 1) {
      if (uploadAbortRef.current?.signal.aborted) {
        return null;
      }
      const res = await apiGet<{
        job: {
          job_id: string;
          stage: string;
          status: string;
          progress_pct: number;
          bytes_received: number;
          total_bytes: number;
          processed_pages: number;
          total_pages: number;
          cache_hit?: boolean;
          error_message?: string;
          document_id?: number;
          chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
        };
      }>(`/api/v17/classrooms/${classroomId}/documents/jobs/${encodeURIComponent(jobId)}`);
      const j = res.job;
      setUploadProgress(Math.max(40, Math.round(j.progress_pct || 45)));
      setUploadJob((prev) => ({
        job_id: j.job_id,
        stage: j.stage,
        status: j.status,
        bytes_received: j.bytes_received || totalBytes,
        total_bytes: j.total_bytes || totalBytes,
        speed_mbps: prev?.speed_mbps || 0,
        processed_pages: j.processed_pages || 0,
        total_pages: j.total_pages || 0,
        cache_hit: Boolean(j.cache_hit),
        error_message: j.error_message || '',
        chapters: j.chapters || [],
      }));
      if (j.status === 'completed') {
        return j;
      }
      if (j.status === 'failed' || j.status === 'cancelled') {
        throw new Error(j.error_message || (j.status === 'cancelled' ? 'Tác vụ đã bị huỷ.' : 'Xử lý tài liệu thất bại.'));
      }
      await new Promise((r) => window.setTimeout(r, 250));
    }
    throw new Error('Quá thời gian xử lý tài liệu.');
  };

  const uploadSingleDocument = async (file: File, resumeJob?: { job_id: string; receivedChunks?: number[] }) => {
    if (!selectedId) return null;
    if (file.size > MAX_CLASSROOM_UPLOAD_BYTES) {
      throw new Error('Tệp vượt quá giới hạn tối đa 64 MB.');
    }
    const ctrl = new AbortController();
    uploadAbortRef.current = ctrl;
    const headers = new Headers();
    const token = getAuthToken();
    if (token) headers.set('Authorization', `Bearer ${token}`);

    let jobId = resumeJob?.job_id || '';
    let doneChunks = new Set<number>(resumeJob?.receivedChunks || []);
    if (!jobId) {
      const initRes = await apiPost<{
        job: { job_id: string; stage: string; status: string; total_bytes: number; received_chunks: number[] };
      }>(`/api/v17/classrooms/${selectedId}/documents/upload/init`, {
        filename: file.name,
        total_bytes: file.size,
        mime_type: file.type || '',
        chunk_size: CHUNK_SIZE_BYTES,
        page_start: pageStart ? Number(pageStart) : undefined,
        page_end: pageEnd ? Number(pageEnd) : undefined,
        chapter_title: chapterTitle.trim() || undefined,
      });
      jobId = initRes.job.job_id;
      doneChunks = new Set(initRes.job.received_chunks || []);
    }

    const totalChunks = Math.max(1, Math.ceil(file.size / CHUNK_SIZE_BYTES));
    const startedAt = performance.now();
    let sessionSentBytes = 0;

    setUploadProgress(0);
    setUploadJob({
      job_id: jobId,
      stage: 'UPLOAD',
      status: 'uploading',
      bytes_received: 0,
      total_bytes: file.size,
      speed_mbps: 0,
      processed_pages: 0,
      total_pages: 0,
    });

    for (let idx = 0; idx < totalChunks; idx += 1) {
      if (ctrl.signal.aborted) {
        return null;
      }
      if (doneChunks.has(idx)) continue;
      const start = idx * CHUNK_SIZE_BYTES;
      const end = Math.min(file.size, start + CHUNK_SIZE_BYTES);
      const sliceBlob = file.slice(start, end);
      let putRes: Response;
      try {
        putRes = await fetch(
          `/api/v17/classrooms/${selectedId}/documents/upload/${encodeURIComponent(jobId)}/chunk?chunk_index=${idx}&offset=${start}`,
          {
            method: 'PUT',
            credentials: 'include',
            headers,
            body: sliceBlob,
            signal: ctrl.signal,
          }
        );
      } catch (err) {
        if (ctrl.signal.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
          return null;
        }
        throw err;
      }
      if (!putRes.ok) {
        let msg = `Lỗi tải chunk #${idx + 1} (${putRes.status})`;
        try {
          const j = await putRes.json();
          if (j?.detail) msg = String(j.detail);
        } catch {
          // ignore
        }
        throw new Error(msg);
      }
      const chunkData = (await putRes.json()) as { job: { bytes_received: number } };
      sessionSentBytes += end - start;
      const elapsedSec = Math.max(0.05, (performance.now() - startedAt) / 1000);
      const speedMBps = sessionSentBytes / (1024 * 1024) / elapsedSec;
      const bytesNow = chunkData.job?.bytes_received ?? end;
      const uploadPct = Math.round((bytesNow / Math.max(1, file.size)) * 40);
      setUploadProgress(uploadPct);
      setUploadJob((prev) =>
        prev
          ? {
              ...prev,
              stage: 'UPLOAD',
              status: 'uploading',
              bytes_received: bytesNow,
              speed_mbps: speedMBps,
            }
          : prev
      );
    }

    await apiPost(`/api/v17/classrooms/${selectedId}/documents/upload/${encodeURIComponent(jobId)}/complete`, {});
    const finishedJob = await pollClassroomJobUntilDone(selectedId, jobId, file.size);
    if (!finishedJob) {
      return null;
    }
    setUploadProgress(100);
    setDocFile(null);
    await loadDetail(selectedId);
    showToast(
      `Đã tải "${file.name}" (${finishedJob.total_pages || 1} trang${finishedJob.cache_hit ? ' · Cache SHA-256' : ''}).`
    );
    window.setTimeout(() => setUploadProgress(null), 1000);
    return finishedJob;
  };

  const handleCancelUploadJob = async () => {
    uploadAbortRef.current?.abort();
    if (selectedId && uploadJob?.job_id) {
      try {
        await apiPost(`/api/v17/classrooms/${selectedId}/documents/jobs/${encodeURIComponent(uploadJob.job_id)}/cancel`, {});
      } catch {
        // ignore
      }
      setUploadJob((prev) => (prev ? { ...prev, stage: 'CANCELLED', status: 'cancelled', error_message: '' } : null));
    }
    setUploadProgress(null);
    showToast('Đã huỷ tải lên — có thể bấm Thử lại / Tiếp tục.');
  };

  const handleRetryUploadJob = async () => {
    if (!selectedId || !uploadJob?.job_id) return;
    try {
      const retryRes = await apiPost<{
        job: { job_id: string; status: string; stage: string; received_chunks: number[]; total_bytes: number };
      }>(`/api/v17/classrooms/${selectedId}/documents/jobs/${encodeURIComponent(uploadJob.job_id)}/retry`, {});
      if (retryRes.job.status === 'uploading' && docFile) {
        await uploadSingleDocument(docFile, {
          job_id: retryRes.job.job_id,
          receivedChunks: retryRes.job.received_chunks,
        });
      } else {
        await pollClassroomJobUntilDone(selectedId, retryRes.job.job_id, retryRes.job.total_bytes || 1);
        await loadDetail(selectedId);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể thử lại tác vụ.');
    }
  };

  const handleUploadDocAndGenerate = async () => {
    if (!selectedId) return;
    setBusyGen(true);
    try {
      let activeJobId = uploadJob?.job_id;
      if (docFile) {
        const doneJob = await uploadSingleDocument(docFile);
        if (!doneJob) {
          return;
        }
        if (doneJob.job_id) activeJobId = doneJob.job_id;
      }
      const res = await apiPost<{
        questions: Array<Record<string, any>>;
        assessment?: { id: number };
        generation_engine?: string;
        ai_provider?: string;
        cloud_llm_question_count?: number;
        fallback_reason?: string | null;
        validation: { valid: boolean; total_points: number };
      }>(`/api/v17/classrooms/${selectedId}/exams/generate`, {
        title: examTitle.trim() || 'Đề kiểm tra Lớp học thông minh',
        prompt: nlPrompt.trim(),
        publish_answers: publishAnswersOnCreate,
        page_start: pageStart ? Number(pageStart) : undefined,
        page_end: pageEnd ? Number(pageEnd) : undefined,
        chapter_title: chapterTitle.trim() || undefined,
        job_id: activeJobId || undefined,
      });
      setGenQuestions(res.questions || []);
      setGenMeta({
        generation_engine: res.generation_engine,
        ai_provider: res.ai_provider,
        cloud_llm_question_count: res.cloud_llm_question_count,
        fallback_reason: res.fallback_reason,
      });
      if (res.assessment?.id) setGenAssessmentId(res.assessment.id);
      await loadDetail(selectedId);
      showToast(`Đã sinh ${res.questions.length} câu hợp lệ có căn cứ nguồn!`);
    } catch (err) {
      setUploadProgress(null);
      showToast(err instanceof Error ? err.message : 'Cần tải tài liệu lên trước khi sinh đề.');
    } finally {
      setBusyGen(false);
    }
  };

  const handlePreviewDocument = async (docId: number) => {
    if (!selectedId) return;
    try {
      const res = await apiGet<{
        document: { filename: string; extracted_text: string; page_count: number };
        chunks: Array<{ chunk_idx: number; page: number; text: string }>;
        chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
      }>(`/api/v17/classrooms/${selectedId}/documents/${docId}`);
      setDocPreview({
        filename: res.document.filename,
        extracted_text: res.document.extracted_text,
        page_count: res.document.page_count,
        chunks: res.chunks || [],
        chapters: res.chapters || [],
      });
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể xem trước tài liệu.');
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

  const handleTogglePublishAnswers = async (assessmentId: number, nextPublished: boolean) => {
    if (!selectedId) return;
    try {
      await apiPost(`/api/v17/exams/${assessmentId}/publish-answers`, { published: nextPublished });
      await loadDetail(selectedId);
      if (teacherPreview?.assessment.id === assessmentId) {
        setTeacherPreview((prev) =>
          prev ? { ...prev, assessment: { ...prev.assessment, answers_published: nextPublished } } : null
        );
      }
      showToast(nextPublished ? 'Đã công bố đáp án cho học viên đã nộp bài.' : 'Đã ẩn đáp án đề thi.');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể cập nhật trạng thái đáp án.');
    }
  };

  const handleOpenTeacherPreview = async (assessmentId: number) => {
    try {
      const res = await apiGet<{
        assessment: ClassroomAssessment;
        questions: Array<Record<string, any>>;
      }>(`/api/v17/exams/${assessmentId}/teacher-preview`);
      setTeacherPreview({ assessment: res.assessment, questions: res.questions || [] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể mở bản xem giáo viên.');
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
      setActiveAttempt({
        attempt_id: res.attempt_id,
        assessment_id: assessmentId,
        remaining_sec: res.remaining_sec,
        questions: res.questions || [],
      });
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
      if (selectedId) void loadDetail(selectedId);
      showToast(`Đã nộp bài: ${res.objective_score}/${res.max_score} điểm trắc nghiệm.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Lỗi nộp bài.');
    }
  };

  const loadGradebook = useCallback(async (cid: number) => {
    try {
      const res = await apiGet<GradebookData>(`/api/v17/classrooms/${cid}/gradebook`);
      setGradebook(res);
    } catch {
      setGradebook(null);
    }
  }, []);

  useEffect(() => {
    if (selectedId && tab === 'gradebook') {
      void loadGradebook(selectedId);
    }
  }, [selectedId, tab, loadGradebook]);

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

  const isCloudLlmEngine =
    genMeta?.generation_engine === 'cloud_llm_grounded' || genMeta?.generation_engine === 'cloud_llm_partial';

  return (
    <div className="space-y-4" data-testid="smart-classroom-page">
      <GlassToast message={toast} />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* LEFT CONTEXTUAL LINEAR CLASS SWITCHER */}
        <GlassSidebar className="space-y-4 p-4 lg:col-span-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-600 dark:text-sky-300">
                <GraduationCap className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-xs font-extrabold tracking-tight text-[var(--glass-text-primary)]">
                  Lớp học thông minh
                </h2>
                <p className="text-[10px] text-[var(--glass-text-secondary)]">
                  {classrooms.length} lớp đang tham gia
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void loadClassrooms()}
              aria-label="Làm mới danh sách lớp"
              className="rounded-lg border border-[var(--glass-border-subtle)] p-1.5 text-xs hover:bg-white/20"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          {authRequired ? (
            <div className="rounded-2xl border border-amber-400/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200">
              <div className="flex items-center gap-1.5 font-extrabold">
                <Lock className="h-3.5 w-3.5" /> Cần đăng nhập tài khoản
              </div>
              <p className="mt-1 text-[11px] opacity-90">
                Vui lòng đăng nhập tài khoản giáo viên hoặc học viên để quản lý lớp, làm bài thi và điểm danh QR.
              </p>
            </div>
          ) : (
            <div className="space-y-1.5">
              {classrooms.length === 0 && !loading && (
                <p className="rounded-xl border border-dashed border-[var(--glass-border-subtle)] p-3 text-[11px] text-[var(--glass-text-secondary)]">
                  Chưa có lớp học nào. Tạo lớp mới hoặc nhập mã lớp bên dưới.
                </p>
              )}
              {classrooms.map((c) => {
                const isActive = selectedId === c.id;
                return (
                  <GlassNavItem
                    key={c.id}
                    active={isActive}
                    onClick={() => {
                      setSelectedId(c.id);
                      setActiveAttempt(null);
                      setExamResult(null);
                    }}
                    icon={<BookOpen className="h-3.5 w-3.5" />}
                  >
                    <div className="flex items-center justify-between gap-1.5">
                      <span className="truncate">{c.name}</span>
                      <span className="rounded bg-black/15 px-1.5 py-0.5 font-mono text-[9px] uppercase">
                        {c.caller_role === 'teacher' ? 'GV' : 'HV'}
                      </span>
                    </div>
                  </GlassNavItem>
                );
              })}
            </div>
          )}

          <div className="space-y-2.5 border-t border-[var(--glass-border-subtle)] pt-3">
            <form onSubmit={handleCreateClass} className="space-y-1.5">
              <label className="block text-[10px] font-extrabold uppercase tracking-wider text-[var(--glass-text-secondary)]">
                Tạo lớp mới (Giáo viên)
              </label>
              <div className="flex gap-1.5">
                <input
                  type="text"
                  value={newClassName}
                  onChange={(e) => setNewClassName(e.target.value)}
                  placeholder="Tên lớp (vd: IELTS 7.0)..."
                  className="min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                />
                <GlassButton type="submit" variant="primary" size="sm">
                  <Plus className="h-3.5 w-3.5" />
                </GlassButton>
              </div>
            </form>

            <form onSubmit={handleJoinClass} className="space-y-1.5">
              <label className="block text-[10px] font-extrabold uppercase tracking-wider text-[var(--glass-text-secondary)]">
                Tham gia bằng mã lớp
              </label>
              <div className="flex gap-1.5">
                <input
                  type="text"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value)}
                  placeholder="ZOP-XXXXXX"
                  className="min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs uppercase dark:border-slate-700 dark:bg-slate-900"
                />
                <GlassButton type="submit" variant="secondary" size="sm">
                  Vào
                </GlassButton>
              </div>
            </form>
          </div>
        </GlassSidebar>

        {/* RIGHT LINEAR WORKSPACE */}
        <div className="space-y-4 lg:col-span-9">
          {/* Header & 8-tab navigation */}
          <GlassSurface level={2} className="space-y-3 p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:text-sky-300">
                    {isTeacher ? 'Chế độ Giáo viên' : 'Chế độ Học viên'}
                  </span>
                  {detail?.classroom?.code && (
                    <button
                      type="button"
                      onClick={() => void handleCopyCode(detail.classroom.code)}
                      className="inline-flex items-center gap-1 rounded-full border border-[var(--glass-border-subtle)] px-2.5 py-0.5 font-mono text-[11px] font-bold hover:bg-white/20"
                    >
                      {copiedCode ? <Check className="h-3 w-3 text-emerald-500" /> : <Copy className="h-3 w-3" />}
                      <span>{detail.classroom.code}</span>
                    </button>
                  )}
                </div>
                <h1 className="mt-1 text-lg font-extrabold text-[var(--glass-text-primary)] sm:text-2xl">
                  {detail?.classroom?.name || 'Không gian Lớp học thông minh'}
                </h1>
              </div>
            </div>

            <GlassTabs
              value={tab}
              onChange={setTab}
              options={[
                { id: 'overview', label: 'Tổng quan' },
                { id: 'assignments', label: 'Bài tập', badge: detail?.assignments?.length ?? 0 },
                { id: 'generator', label: 'Tài liệu & sinh đề', badge: detail?.documents?.length ?? 0 },
                { id: 'exam', label: 'Kỳ thi', badge: detail?.assessments?.length ?? 0 },
                { id: 'members', label: 'Thành viên', badge: detail?.members?.length ?? 0 },
                { id: 'gradebook', label: 'Sổ điểm' },
                { id: 'attendance', label: 'Điểm danh QR', badge: detail?.sessions?.length ?? 0 },
                { id: 'oral', label: 'Kiểm tra miệng' },
              ]}
            />
          </GlassSurface>

          {/* TAB 1: Tổng quan */}
          {tab === 'overview' && (
            <div className="space-y-4">
              {detail ? (
                <>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <GlassCard level={1} padding="p-4">
                      <div className="text-[11px] font-bold text-[var(--glass-text-secondary)]">Thành viên</div>
                      <div className="mt-1 text-2xl font-black">{detail.members.length}</div>
                    </GlassCard>
                    <GlassCard level={1} padding="p-4">
                      <div className="text-[11px] font-bold text-[var(--glass-text-secondary)]">Bài tập</div>
                      <div className="mt-1 text-2xl font-black">{detail.assignments.length}</div>
                    </GlassCard>
                    <GlassCard level={1} padding="p-4">
                      <div className="text-[11px] font-bold text-[var(--glass-text-secondary)]">Tài liệu nguồn</div>
                      <div className="mt-1 text-2xl font-black">{detail.documents.length}</div>
                    </GlassCard>
                    <GlassCard level={1} padding="p-4">
                      <div className="text-[11px] font-bold text-[var(--glass-text-secondary)]">Đề kiểm tra</div>
                      <div className="mt-1 text-2xl font-black">{detail.assessments.length}</div>
                    </GlassCard>
                  </div>

                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <GlassCard level={2} className="space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-sm font-extrabold">Buổi học gần đây</h3>
                        <GlassButton size="sm" onClick={() => setTab('attendance')}>
                          Mở điểm danh QR
                        </GlassButton>
                      </div>
                      {isTeacher && (
                        <div className="flex gap-2">
                          <input
                            type="text"
                            value={sessionTitle}
                            onChange={(e) => setSessionTitle(e.target.value)}
                            placeholder="Tên buổi học mới..."
                            className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                          />
                          <GlassButton
                            variant="primary"
                            size="sm"
                            onClick={async () => {
                              if (!sessionTitle.trim()) return;
                              await apiPost(`/api/v17/classrooms/${detail.classroom.id}/sessions`, {
                                title: sessionTitle.trim(),
                              });
                              await loadDetail(detail.classroom.id);
                              showToast('Đã tạo buổi học mới.');
                            }}
                          >
                            + Buổi học
                          </GlassButton>
                        </div>
                      )}
                      <div className="space-y-1.5">
                        {detail.sessions.length === 0 ? (
                          <p className="text-xs text-[var(--glass-text-secondary)]">Chưa có buổi học nào.</p>
                        ) : (
                          detail.sessions.slice(0, 5).map((s) => (
                            <div
                              key={s.id}
                              className="flex items-center justify-between rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2 text-xs"
                            >
                              <span className="font-bold">{s.title}</span>
                              <span className="font-mono text-[11px] text-[var(--glass-text-secondary)]">{s.session_date}</span>
                            </div>
                          ))
                        )}
                      </div>
                    </GlassCard>

                    <GlassCard level={2} className="space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-sm font-extrabold">Đề kiểm tra sẵn sàng</h3>
                        {isTeacher && (
                          <GlassButton size="sm" onClick={() => setTab('generator')}>
                            Sinh đề mới
                          </GlassButton>
                        )}
                      </div>
                      {detail.assessments.length === 0 ? (
                        <p className="text-xs text-[var(--glass-text-secondary)]">
                          Chưa có đề kiểm tra. Giáo viên có thể tải tài liệu lên để sinh đề ngay.
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {detail.assessments.slice(0, 5).map((a) => (
                            <div
                              key={a.id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2 text-xs"
                            >
                              <div>
                                <div className="font-bold">{a.title}</div>
                                <div className="text-[11px] text-[var(--glass-text-secondary)]">
                                  {a.time_limit_mins} phút · Thang {a.rubric_max ?? 10} điểm
                                </div>
                              </div>
                              <GlassButton variant="primary" size="sm" onClick={() => void handleStartExam(a.id)}>
                                Vào thi
                              </GlassButton>
                            </div>
                          ))}
                        </div>
                      )}
                    </GlassCard>
                  </div>
                </>
              ) : (
                <GlassCard level={2} className="py-10 text-center text-xs text-[var(--glass-text-secondary)]">
                  Chọn một lớp học ở thanh bên trái hoặc tạo / tham gia lớp mới để bắt đầu.
                </GlassCard>
              )}
            </div>
          )}

          {/* TAB 2: Bài tập */}
          {tab === 'assignments' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-sm font-extrabold">
                  <ClipboardList className="h-4 w-4 text-indigo-500" />
                  <span>Bài tập &amp; Nhiệm vụ học tập</span>
                </h2>
              </div>

              {detail && isTeacher && (
                <GlassCard level={1} className="space-y-3">
                  <div className="text-xs font-extrabold">Giao bài tập mới</div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <input
                      type="text"
                      value={assignTitle}
                      onChange={(e) => setAssignTitle(e.target.value)}
                      placeholder="Tiêu đề bài tập..."
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs sm:col-span-2 dark:border-slate-700 dark:bg-slate-900"
                    />
                    <input
                      type="text"
                      value={assignDueAt}
                      onChange={(e) => setAssignDueAt(e.target.value)}
                      placeholder="Hạn nộp (vd: 2026-12-20)"
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      value={assignInstructions}
                      onChange={(e) => setAssignInstructions(e.target.value)}
                      placeholder="Hướng dẫn chi tiết cho học viên..."
                      className="min-w-[220px] flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                    />
                    <input
                      type="number"
                      min={1}
                      max={100}
                      value={assignMaxPoints}
                      onChange={(e) => setAssignMaxPoints(e.target.value)}
                      className="w-24 rounded-xl border border-slate-200 bg-white px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
                      title="Thang điểm"
                    />
                    <GlassButton
                      variant="primary"
                      onClick={async () => {
                        if (!assignTitle.trim()) return;
                        await apiPost(`/api/v17/classrooms/${detail.classroom.id}/assignments`, {
                          title: assignTitle.trim(),
                          instructions: assignInstructions.trim(),
                          due_at: assignDueAt.trim(),
                          max_points: Number(assignMaxPoints) || 10,
                        });
                        setAssignTitle('');
                        setAssignInstructions('');
                        setAssignDueAt('');
                        await loadDetail(detail.classroom.id);
                        showToast('Đã giao bài tập mới!');
                      }}
                    >
                      <Plus className="h-3.5 w-3.5" /> Giao bài
                    </GlassButton>
                  </div>
                </GlassCard>
              )}

              <div className="space-y-2">
                {!detail?.assignments?.length ? (
                  <p className="text-xs text-[var(--glass-text-secondary)]">Chưa có bài tập nào được giao trong lớp này.</p>
                ) : (
                  detail.assignments.map((asg) => (
                    <GlassCard key={asg.id} level={1} padding="p-4" className="flex flex-wrap items-center justify-between gap-3">
                      <div className="space-y-1">
                        <div className="text-sm font-extrabold">{asg.title}</div>
                        {asg.instructions && (
                          <p className="text-xs text-[var(--glass-text-secondary)]">{asg.instructions}</p>
                        )}
                      </div>
                      <div className="flex items-center gap-2 text-xs">
                        {asg.due_at && (
                          <span className="rounded-lg bg-slate-500/10 px-2.5 py-1 font-mono text-[11px]">
                            Hạn: {asg.due_at}
                          </span>
                        )}
                        <span className="rounded-lg bg-indigo-500/15 px-2.5 py-1 font-mono text-[11px] font-bold text-indigo-700 dark:text-sky-300">
                          {asg.max_points} điểm
                        </span>
                      </div>
                    </GlassCard>
                  ))
                )}
              </div>
            </GlassSurface>
          )}

          {/* TAB 3: Tài liệu & sinh đề */}
          {tab === 'generator' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-extrabold">Kho Tài liệu Lớp &amp; Sinh đề từ nguồn</h2>
                  <p className="text-xs text-[var(--glass-text-secondary)]">
                    Hỗ trợ PDF, DOCX, PPTX, TXT/MD và ảnh chụp bài học (kiểm tra chữ ký tệp &amp; trích dẫn trang nguồn).
                  </p>
                </div>
                {genAssessmentId && (
                  <div className="flex flex-wrap gap-2">
                    <GlassButton
                      size="sm"
                      onClick={() =>
                        void downloadAuthenticatedFile(
                          `/api/v17/exams/${genAssessmentId}/export.pdf`,
                          `exam_${genAssessmentId}.pdf`
                        ).catch((e) => showToast(e.message))
                      }
                    >
                      <Download className="h-3.5 w-3.5" /> Xuất PDF
                    </GlassButton>
                    <GlassButton
                      size="sm"
                      onClick={() =>
                        void downloadAuthenticatedFile(
                          `/api/v17/exams/${genAssessmentId}/export.docx`,
                          `exam_${genAssessmentId}.docx`
                        ).catch((e) => showToast(e.message))
                      }
                    >
                      <Download className="h-3.5 w-3.5" /> Xuất DOCX
                    </GlassButton>
                    {isTeacher && (
                      <GlassButton size="sm" variant="primary" onClick={() => void handleGenerateVariants()}>
                        <Shuffle className="h-3.5 w-3.5" /> Trộn mã đề
                      </GlassButton>
                    )}
                  </div>
                )}
              </div>

              {isTeacher && (
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                  {/* Drag & Drop File Upload Zone */}
                  <div className="space-y-2 lg:col-span-5">
                    <div
                      onDragOver={(e) => {
                        e.preventDefault();
                        setIsDragging(true);
                      }}
                      onDragLeave={() => setIsDragging(false)}
                      onDrop={(e) => {
                        e.preventDefault();
                        setIsDragging(false);
                        const dropped = e.dataTransfer.files?.[0];
                        if (dropped) setDocFile(dropped);
                      }}
                      onClick={() => fileInputRef.current?.click()}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
                      }}
                      className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-5 text-center transition ${
                        isDragging
                          ? 'border-indigo-500 bg-indigo-500/10'
                          : 'border-[var(--glass-border-subtle)] hover:border-indigo-400/70'
                      }`}
                    >
                      <UploadCloud className="h-7 w-7 text-indigo-500" />
                      <div className="mt-2 text-xs font-extrabold">
                        {docFile ? docFile.name : 'Kéo thả tài liệu vào đây hoặc bấm để chọn'}
                      </div>
                      <div className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                        {docFile
                          ? `${(docFile.size / (1024 * 1024)).toFixed(2)} MB · Tải phân mảnh 2 MB`
                          : 'PDF, DOCX, PPTX, TXT, PNG/JPG (tối đa 64 MB · hỗ trợ PDF 36MB+)'}
                      </div>
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept=".pdf,.docx,.pptx,.txt,.md,.png,.jpg,.jpeg,.webp"
                        onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                        className="hidden"
                      />
                    </div>

                    {(uploadProgress !== null || uploadJob) && (
                      <div className="space-y-1.5 rounded-xl border border-indigo-200/70 bg-indigo-50/40 p-2.5 text-[11px] dark:border-indigo-800/60 dark:bg-indigo-950/30">
                        <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                          <span>
                            Giai đoạn: <span className="text-indigo-600 dark:text-indigo-300">{uploadJob?.stage || 'UPLOAD'}</span>
                            {uploadJob?.cache_hit && ' · Khớp cache SHA-256'}
                          </span>
                          <span className="font-mono">
                            {uploadProgress ?? (uploadJob?.status === 'completed' ? 100 : 0)}%
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-[var(--glass-text-secondary)] font-mono">
                          <span>
                            {((uploadJob?.bytes_received || 0) / (1024 * 1024)).toFixed(2)} /{' '}
                            {((uploadJob?.total_bytes || 0) / (1024 * 1024)).toFixed(2)} MB
                            {(uploadJob?.speed_mbps || 0) > 0 ? ` · ${uploadJob!.speed_mbps.toFixed(2)} MB/s` : ''}
                          </span>
                          {(uploadJob?.total_pages || 0) > 0 && (
                            <span>
                              Trang: {uploadJob?.processed_pages || 0}/{uploadJob?.total_pages || 0}
                            </span>
                          )}
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-500/20">
                          <div
                            className="h-full bg-indigo-600 transition-all duration-200"
                            style={{ width: `${uploadProgress ?? (uploadJob?.status === 'completed' ? 100 : 0)}%` }}
                          />
                        </div>
                        <div className="flex flex-wrap gap-1 pt-0.5">
                          {(['UPLOAD', 'VALIDATE', 'EXTRACT', 'OCR', 'INDEX', 'COMPLETE'] as const).map((st) => (
                            <span
                              key={st}
                              className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                                uploadJob?.stage === st
                                  ? 'bg-indigo-600 text-white'
                                  : 'bg-white/70 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
                              }`}
                            >
                              {st}
                            </span>
                          ))}
                        </div>
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          {(uploadJob?.status === 'uploading' || uploadJob?.status === 'processing') && (
                            <button
                              type="button"
                              onClick={() => void handleCancelUploadJob()}
                              className="rounded-lg border border-rose-300 bg-rose-50 px-2.5 py-1 text-[10px] font-bold text-rose-700 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
                            >
                              Huỷ tải lên
                            </button>
                          )}
                          {(uploadJob?.status === 'cancelled' || uploadJob?.status === 'failed') && (
                            <button
                              type="button"
                              onClick={() => void handleRetryUploadJob()}
                              className="rounded-lg border border-indigo-300 bg-indigo-50 px-2.5 py-1 text-[10px] font-bold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-200"
                            >
                              Thử lại / Tiếp tục
                            </button>
                          )}
                        </div>
                        {uploadJob?.error_message && (
                          <div className="text-[10px] font-semibold text-rose-600 dark:text-rose-400">
                            {uploadJob.error_message}
                          </div>
                        )}
                      </div>
                    )}

                    {docFile && (
                      <GlassButton
                        size="sm"
                        className="w-full"
                        onClick={() =>
                          void uploadSingleDocument(docFile).catch((err) =>
                            showToast(err instanceof Error ? err.message : 'Lỗi tải lên tệp.')
                          )
                        }
                      >
                        <FileUp className="h-3.5 w-3.5" /> Chỉ tải tài liệu lên kho lớp
                      </GlassButton>
                    )}

                    <input
                      type="text"
                      value={examTitle}
                      onChange={(e) => setExamTitle(e.target.value)}
                      placeholder="Tiêu đề đề kiểm tra..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                    />
                  </div>

                  {/* Prompt + Generate */}
                  <div className="space-y-2.5 lg:col-span-7">
                    <textarea
                      rows={4}
                      value={nlPrompt}
                      onChange={(e) => setNlPrompt(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-700 dark:bg-slate-900"
                      placeholder="Ví dụ: Tạo 10 câu Unit 1-2, 30% nhận biết, 40% thông hiểu, 30% vận dụng, 30 phút..."
                    />
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                      <input
                        type="number"
                        min={1}
                        value={pageStart}
                        onChange={(e) => setPageStart(e.target.value)}
                        placeholder="Từ trang (vd: 1)"
                        className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                      <input
                        type="number"
                        min={1}
                        value={pageEnd}
                        onChange={(e) => setPageEnd(e.target.value)}
                        placeholder="Đến trang (vd: 10)"
                        className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                      <input
                        type="text"
                        value={chapterTitle}
                        onChange={(e) => setChapterTitle(e.target.value)}
                        placeholder="Tên chương / Unit (tùy chọn)"
                        className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                    </div>
                    {(uploadJob?.chapters?.length || docPreview?.chapters?.length) ? (
                      <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                        <span className="font-bold text-[var(--glass-text-secondary)]">Chọn nhanh chương:</span>
                        {(uploadJob?.chapters?.length ? uploadJob.chapters : docPreview?.chapters || []).map((ch, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => {
                              setChapterTitle(ch.chapter_title);
                              setPageStart(String(ch.page_start));
                              setPageEnd(String(ch.page_end));
                            }}
                            className="rounded-full border border-indigo-300 bg-indigo-50 px-2.5 py-0.5 font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-200"
                          >
                            {ch.chapter_title} (tr.{ch.page_start}–{ch.page_end})
                          </button>
                        ))}
                      </div>
                    ) : null}
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold">
                        <input
                          type="checkbox"
                          checked={publishAnswersOnCreate}
                          onChange={(e) => setPublishAnswersOnCreate(e.target.checked)}
                          className="rounded accent-indigo-600"
                        />
                        <span>Công bố đáp án ngay sau khi học viên nộp bài</span>
                      </label>
                      <GlassButton
                        variant="primary"
                        disabled={busyGen || !selectedId}
                        onClick={() => void handleUploadDocAndGenerate()}
                      >
                        {busyGen ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                        <span>{docFile ? 'Tải tài liệu & Sinh đề' : 'Sinh đề từ tài liệu đã lưu'}</span>
                      </GlassButton>
                    </div>
                  </div>
                </div>
              )}

              {/* Uploaded Classroom Documents List */}
              {detail?.documents && detail.documents.length > 0 && (
                <div className="space-y-2 border-t border-[var(--glass-border-subtle)] pt-3">
                  <div className="text-xs font-extrabold">Tài liệu đã lưu trong lớp ({detail.documents.length})</div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {detail.documents.map((doc) => (
                      <div
                        key={doc.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="truncate font-bold">{doc.filename}</div>
                          <div className="text-[10px] text-[var(--glass-text-secondary)]">
                            {doc.page_count} trang · {doc.mime_type}
                          </div>
                        </div>
                        <GlassButton size="sm" onClick={() => void handlePreviewDocument(doc.id)}>
                          <Eye className="h-3.5 w-3.5" /> Xem
                        </GlassButton>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Document Preview Drawer */}
              {docPreview && (
                <GlassCard level={3} className="space-y-2 border-indigo-400/50 text-xs">
                  <div className="flex items-center justify-between">
                    <div className="font-extrabold">
                      Xem trước: {docPreview.filename} ({docPreview.page_count} trang)
                    </div>
                    <button type="button" onClick={() => setDocPreview(null)} className="rounded p-1 hover:bg-black/10">
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  <p className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-xl bg-black/5 p-3 text-[11px] dark:bg-white/5">
                    {docPreview.extracted_text.slice(0, 1200)}
                  </p>
                </GlassCard>
              )}

              {/* AI Engine Badge + Variants */}
              {genMeta && (
                <div className="flex flex-wrap items-center gap-2 border-t border-[var(--glass-border-subtle)] pt-3">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-extrabold ${
                      isCloudLlmEngine
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                        : 'bg-amber-500/15 text-amber-800 dark:text-amber-300'
                    }`}
                  >
                    <Cpu className="h-3.5 w-3.5" />
                    {isCloudLlmEngine
                      ? `AI Cloud LLM (${genMeta.ai_provider || 'cloud'}) · ${genMeta.cloud_llm_question_count ?? 0} câu`
                      : `Chế độ Dự phòng chuẩn hóa từ nguồn (${genMeta.ai_provider || 'local'})`}
                  </span>
                  {genMeta.fallback_reason && (
                    <span className="text-[11px] text-[var(--glass-text-secondary)]">
                      Lý do dự phòng: {genMeta.fallback_reason}
                    </span>
                  )}
                </div>
              )}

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
                          Câu {idx + 1} ({q.type} · {q.bloom_level} · {q.points}đ)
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

          {/* TAB 4: Kỳ thi */}
          {tab === 'exam' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              {!activeAttempt ? (
                <div className="space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-extrabold">Danh sách Kỳ thi trực tuyến</h2>
                  </div>
                  {!detail?.assessments?.length ? (
                    <p className="text-[var(--glass-text-secondary)]">Lớp chưa có đề kiểm tra nào.</p>
                  ) : (
                    <div className="space-y-2">
                      {detail.assessments.map((a) => {
                        const myAtt = detail.my_attempts?.find((at) => at.assessment_id === a.id);
                        return (
                          <GlassCard
                            key={a.id}
                            level={1}
                            padding="p-4"
                            className="flex flex-wrap items-center justify-between gap-3"
                          >
                            <div className="space-y-1">
                              <div className="text-sm font-extrabold">{a.title}</div>
                              <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--glass-text-secondary)]">
                                <span>Thời gian: {a.time_limit_mins} phút</span>
                                <span>· Thang điểm tối đa: {a.rubric_max ?? 10}</span>
                                <span>
                                  · Đáp án: {a.answers_published ? 'Đã công bố' : 'Đang giữ kín'}
                                </span>
                                {myAtt && (
                                  <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono font-bold text-emerald-700 dark:text-emerald-300">
                                    {myAtt.status === 'in_progress'
                                      ? 'Đang làm dở'
                                      : `Đã nộp · ${myAtt.objective_score}/${myAtt.max_score}`}
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="flex flex-wrap items-center gap-2">
                              {isTeacher && (
                                <>
                                  <GlassButton size="sm" onClick={() => void handleOpenTeacherPreview(a.id)}>
                                    <FileText className="h-3.5 w-3.5" /> Xem đề
                                  </GlassButton>
                                  <GlassButton
                                    size="sm"
                                    onClick={() => void handleTogglePublishAnswers(a.id, !a.answers_published)}
                                  >
                                    {a.answers_published ? (
                                      <>
                                        <EyeOff className="h-3.5 w-3.5" /> Ẩn đáp án
                                      </>
                                    ) : (
                                      <>
                                        <Eye className="h-3.5 w-3.5" /> Công bố đáp án
                                      </>
                                    )}
                                  </GlassButton>
                                </>
                              )}
                              <GlassButton variant="primary" size="sm" onClick={() => void handleStartExam(a.id)}>
                                {myAtt?.status === 'in_progress' ? 'Tiếp tục làm bài' : 'Bắt đầu làm bài'}
                              </GlassButton>
                            </div>
                          </GlassCard>
                        );
                      })}
                    </div>
                  )}

                  {teacherPreview && (
                    <GlassCard level={3} className="space-y-3 border-indigo-400/50">
                      <div className="flex items-center justify-between">
                        <div className="text-sm font-extrabold">
                          Bản giáo viên: {teacherPreview.assessment.title}
                        </div>
                        <button type="button" onClick={() => setTeacherPreview(null)} className="rounded p-1 hover:bg-black/10">
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                      <div className="space-y-2">
                        {teacherPreview.questions.map((q, idx) => (
                          <div key={q.id || idx} className="rounded-xl border border-[var(--glass-border-subtle)] p-2.5 text-xs">
                            <div className="font-bold">
                              Câu {idx + 1} ({q.points}đ): {q.stem}
                            </div>
                            <div className="mt-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                              Đáp án: {q.correct_answer}
                            </div>
                          </div>
                        ))}
                      </div>
                    </GlassCard>
                  )}
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--glass-border-subtle)] pb-3">
                    <div className="inline-flex items-center gap-1.5 font-mono text-sm font-extrabold text-rose-600 dark:text-rose-400">
                      <Clock className="h-4 w-4" />
                      <span>
                        Đồng hồ máy chủ còn: {Math.floor(activeAttempt.remaining_sec / 60)}:
                        {String(activeAttempt.remaining_sec % 60).padStart(2, '0')}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <GlassButton
                        size="sm"
                        onClick={() => {
                          setActiveAttempt(null);
                          setExamResult(null);
                        }}
                      >
                        Thoát danh sách
                      </GlassButton>
                      {!examResult && (
                        <>
                          <GlassButton
                            size="sm"
                            onClick={async () => {
                              try {
                                await apiPut(`/api/v17/exams/attempts/${activeAttempt.attempt_id}/autosave`, {
                                  answers: examAnswers,
                                  flagged: flaggedIds,
                                });
                                showToast('Đã lưu nháp bài làm lên máy chủ!');
                              } catch (err) {
                                showToast(err instanceof Error ? err.message : 'Không thể lưu nháp.');
                              }
                            }}
                          >
                            Lưu nháp ngay
                          </GlassButton>
                          <GlassButton variant="primary" size="sm" onClick={() => void handleSubmitExam()}>
                            <CheckCircle2 className="h-3.5 w-3.5" /> Nộp bài
                          </GlassButton>
                        </>
                      )}
                    </div>
                  </div>

                  {activeAttempt.questions.map((q, idx) => {
                    const qid = String(q.id);
                    const isFlagged = flaggedIds.includes(qid);
                    const resItem = Array.isArray(examResult?.results)
                      ? examResult.results.find((r: Record<string, any>) => String(r.id) === qid)
                      : null;
                    return (
                      <GlassCard key={qid} level={1} className="space-y-2 text-xs">
                        <div className="flex items-center justify-between gap-2 font-bold">
                          <span>
                            Câu {idx + 1} ({q.points}đ): {q.stem}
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
                              <label
                                key={opt}
                                className="flex cursor-pointer items-center gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2"
                              >
                                <input
                                  type="radio"
                                  name={qid}
                                  disabled={Boolean(examResult)}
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
                            disabled={Boolean(examResult)}
                            value={examAnswers[qid] || ''}
                            onChange={(e) => setExamAnswers((prev) => ({ ...prev, [qid]: e.target.value }))}
                            placeholder="Nhập câu trả lời của bạn..."
                            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                          />
                        )}
                        {resItem && resItem.correct_answer && (
                          <div className="rounded-lg bg-emerald-500/10 px-2.5 py-1.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                            Đáp án: {resItem.correct_answer} {resItem.explanation ? `— ${resItem.explanation}` : ''}
                          </div>
                        )}
                      </GlassCard>
                    );
                  })}

                  {examResult && (
                    <GlassCard level={3} className="space-y-1 border-emerald-400/50 text-xs">
                      <div className="font-extrabold text-emerald-600 dark:text-emerald-300">
                        Kết quả: {examResult.objective_score}/{examResult.max_score} điểm ({examResult.status})
                      </div>
                      {!examResult.answers_published && (
                        <p className="text-[11px] text-[var(--glass-text-secondary)]">
                          Đáp án chi tiết đang được giữ kín cho đến khi giáo viên công bố kết quả toàn lớp.
                        </p>
                      )}
                    </GlassCard>
                  )}
                </div>
              )}
            </GlassSurface>
          )}

          {/* TAB 5: Thành viên */}
          {tab === 'members' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                  <Users className="h-4 w-4 text-sky-500" />
                  <span>Thành viên lớp ({detail?.members?.length ?? 0})</span>
                </h2>
                {detail?.classroom?.code && (
                  <GlassButton size="sm" onClick={() => void handleCopyCode(detail.classroom.code)}>
                    <Copy className="h-3.5 w-3.5" /> Mã mời: {detail.classroom.code}
                  </GlassButton>
                )}
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {(detail?.members || []).map((m) => (
                  <GlassCard key={m.user_id} level={1} padding="p-3" className="flex items-center justify-between text-xs">
                    <div>
                      <div className="font-extrabold">{m.display_name}</div>
                      <div className="text-[11px] text-[var(--glass-text-secondary)]">
                        Trình độ: {m.cefr_level || 'A1'} · {m.xp ?? 0} XP
                      </div>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase ${
                        m.role === 'teacher'
                          ? 'bg-indigo-500/15 text-indigo-700 dark:text-sky-300'
                          : 'bg-slate-500/15 text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      {m.role === 'teacher' ? 'Giáo viên' : 'Học viên'}
                    </span>
                  </GlassCard>
                ))}
              </div>
            </GlassSurface>
          )}

          {/* TAB 6: Sổ điểm */}
          {tab === 'gradebook' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                  <Award className="h-4 w-4 text-amber-500" />
                  <span>Sổ điểm &amp; Theo dõi tiến độ</span>
                </h2>
                {selectedId && (
                  <GlassButton size="sm" onClick={() => void loadGradebook(selectedId)}>
                    <RefreshCw className="h-3.5 w-3.5" /> Cập nhật
                  </GlassButton>
                )}
              </div>

              <div className="space-y-2">
                <h3 className="text-xs font-extrabold">Điểm bài thi</h3>
                {!gradebook?.exam_attempts?.length ? (
                  <p className="text-xs text-[var(--glass-text-secondary)]">Chưa có lượt nộp bài thi nào.</p>
                ) : (
                  gradebook.exam_attempts.map((att) => {
                    const draft = gradingDrafts[att.attempt_id] || {
                      score: String(att.teacher_score ?? att.objective_score ?? 0),
                      feedback: '',
                    };
                    return (
                      <GlassCard key={att.attempt_id} level={1} padding="p-3" className="space-y-2 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <span className="font-extrabold">{att.display_name}</span>
                            <span className="text-[var(--glass-text-secondary)]"> · {att.assessment_title}</span>
                          </div>
                          <div className="flex items-center gap-2 font-mono">
                            <span>
                              Trắc nghiệm: <strong>{att.objective_score}</strong>/{att.max_score}
                            </span>
                            {att.teacher_score !== null && att.teacher_score !== undefined && (
                              <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-bold text-emerald-700 dark:text-emerald-300">
                                Tổng chốt: {att.teacher_score}/{att.max_score}
                              </span>
                            )}
                          </div>
                        </div>
                        {isTeacher && (
                          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--glass-border-subtle)] pt-2">
                            <input
                              type="number"
                              step="0.25"
                              min={0}
                              max={att.max_score || 10}
                              value={draft.score}
                              onChange={(e) =>
                                setGradingDrafts((prev) => ({
                                  ...prev,
                                  [att.attempt_id]: { ...draft, score: e.target.value },
                                }))
                              }
                              className="w-20 rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
                            />
                            <input
                              type="text"
                              value={draft.feedback}
                              onChange={(e) =>
                                setGradingDrafts((prev) => ({
                                  ...prev,
                                  [att.attempt_id]: { ...draft, feedback: e.target.value },
                                }))
                              }
                              placeholder="Nhận xét giáo viên..."
                              className="min-w-[160px] flex-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-900"
                            />
                            <GlassButton
                              size="sm"
                              variant="primary"
                              onClick={async () => {
                                await apiPost(`/api/v17/exams/attempts/${att.attempt_id}/teacher-grade`, {
                                  teacher_score: Number(draft.score),
                                  teacher_feedback: draft.feedback,
                                });
                                if (selectedId) await loadGradebook(selectedId);
                                showToast('Đã lưu điểm tổng kết!');
                              }}
                            >
                              Chấm điểm
                            </GlassButton>
                          </div>
                        )}
                      </GlassCard>
                    );
                  })
                )}
              </div>

              <div className="space-y-2 border-t border-[var(--glass-border-subtle)] pt-3">
                <h3 className="text-xs font-extrabold">Điểm kiểm tra miệng ({gradebook?.oral_grades?.length ?? 0})</h3>
                {gradebook?.oral_grades?.map((o) => (
                  <div
                    key={o.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2 text-xs"
                  >
                    <span>
                      <strong>{o.display_name}</strong> · Vòng #{o.round_no} ({o.topic})
                    </span>
                    <span className="font-mono font-bold text-emerald-700 dark:text-emerald-300">
                      {o.teacher_score !== null && o.teacher_score !== undefined ? `${o.teacher_score}/10` : 'Chưa chấm'}
                    </span>
                  </div>
                ))}
              </div>
            </GlassSurface>
          )}

          {/* TAB 7: Điểm danh QR */}
          {tab === 'attendance' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                    <QrCode className="h-4 w-4 text-sky-500" />
                    <span>Điểm danh QR theo buổi học</span>
                  </h2>
                  {detail?.sessions && detail.sessions.length > 0 && (
                    <select
                      value={activeSession?.id ?? ''}
                      onChange={(e) => setQrSessionId(Number(e.target.value))}
                      className="rounded-xl border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
                    >
                      {detail.sessions.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.title} ({s.session_date})
                        </option>
                      ))}
                    </select>
                  )}
                </div>
                {selectedId && activeSession && isTeacher && (
                  <div className="flex gap-2">
                    <GlassButton
                      size="sm"
                      onClick={() =>
                        void downloadAuthenticatedFile(
                          `/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/attendance/export.csv`,
                          `attendance_${selectedId}_${activeSession.id}.csv`
                        ).catch((e) => showToast(e.message))
                      }
                    >
                      <Download className="h-3.5 w-3.5" /> Xuất CSV
                    </GlassButton>
                    <GlassButton
                      size="sm"
                      onClick={() =>
                        void downloadAuthenticatedFile(
                          `/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/attendance/export.xlsx`,
                          `attendance_${selectedId}_${activeSession.id}.xlsx`
                        ).catch((e) => showToast(e.message))
                      }
                    >
                      <Download className="h-3.5 w-3.5" /> Xuất XLSX
                    </GlassButton>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                <GlassCard level={1} className="space-y-3 lg:col-span-5">
                  {isTeacher && selectedId && activeSession && (
                    <div className="space-y-2">
                      <GlassButton
                        variant="primary"
                        className="w-full"
                        onClick={async () => {
                          const res = await apiPost<{ qr_token: string; expires_at: number }>(
                            `/api/v17/classrooms/${selectedId}/sessions/${activeSession.id}/qr`,
                            { ttl_sec: 120 }
                          );
                          setQrTokenInfo(res);
                          setScanTokenInput(res.qr_token);
                          showToast('Đã phát hành mã QR ký bảo mật hiệu lực 120 giây!');
                        }}
                      >
                        <QrCode className="h-3.5 w-3.5" /> Phát hành QR điểm danh (120s)
                      </GlassButton>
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
                    <label className="block text-xs font-bold">Học viên quét / nhập mã QR điểm danh:</label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={scanTokenInput}
                        onChange={(e) => setScanTokenInput(e.target.value)}
                        placeholder="ZQR1:..."
                        className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-slate-700 dark:bg-slate-900"
                      />
                      <GlassButton
                        variant="primary"
                        size="sm"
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
                      >
                        <ClipboardCheck className="h-3.5 w-3.5" /> Điểm danh
                      </GlassButton>
                    </div>
                  </div>
                </GlassCard>

                <GlassCard level={1} className="space-y-2 text-xs lg:col-span-7">
                  <div className="font-extrabold">Danh sách điểm danh ({attRecords.length})</div>
                  {attRecords.map((r) => (
                    <div
                      key={r.user_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--glass-border-subtle)] px-3 py-2"
                    >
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
                            className="rounded border bg-white px-1.5 py-0.5 text-[10px] dark:bg-slate-900"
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
                      Nhật ký kiểm toán: {attAudits.length} thay đổi đã được ghi vết.
                    </div>
                  )}
                </GlassCard>
              </div>
            </GlassSurface>
          )}

          {/* TAB 8: Kiểm tra miệng */}
          {tab === 'oral' && (
            <GlassSurface level={2} className="space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                  <Sparkles className="h-4 w-4 text-amber-500" />
                  <span>Kiểm tra miệng ngẫu nhiên (Không lặp trong vòng #{oralRoundNo})</span>
                </h2>
                <GlassButton size="sm" onClick={() => setOralRoundNo((r) => r + 1)}>
                  Mở vòng mới (#{oralRoundNo + 1})
                </GlassButton>
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                <GlassCard level={1} className="space-y-3 text-xs lg:col-span-6">
                  {isTeacher && selectedId && (
                    <>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={oralTopic}
                          onChange={(e) => setOralTopic(e.target.value)}
                          placeholder="Chủ đề / Unit hỏi..."
                          className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                        />
                        <select
                          value={oralDifficulty}
                          onChange={(e) => setOralDifficulty(e.target.value)}
                          className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold dark:border-slate-700 dark:bg-slate-900"
                        >
                          <option value="A2">A2</option>
                          <option value="B1">B1</option>
                          <option value="B2">B2</option>
                          <option value="C1">C1</option>
                        </select>
                      </div>
                      <GlassButton
                        variant="primary"
                        className="w-full"
                        onClick={async () => {
                          try {
                            const res = await apiPost<{ round_record_id: number; picked_student: Record<string, any> }>(
                              `/api/v17/classrooms/${selectedId}/oral/draw`,
                              {
                                session_id: activeSession?.id || 0,
                                round_no: oralRoundNo,
                                topic: oralTopic,
                                present_only: false,
                              }
                            );
                            setPickedOral({ ...res.picked_student, round_record_id: res.round_record_id });
                            const qRes = await apiPost<{ question_text: string }>(
                              `/api/v17/classrooms/${selectedId}/oral/generate-question`,
                              {
                                round_record_id: res.round_record_id,
                                topic: oralTopic,
                                difficulty: oralDifficulty,
                              }
                            );
                            setOralQuestion(qRes.question_text);
                            await loadOralHistory(selectedId);
                          } catch (err) {
                            showToast(err instanceof Error ? err.message : 'Đã gọi hết danh sách hợp lệ trong vòng này.');
                          }
                        }}
                      >
                        <Shuffle className="h-3.5 w-3.5" /> Chọn ngẫu nhiên học sinh &amp; Tạo câu hỏi nguồn
                      </GlassButton>
                    </>
                  )}

                  {pickedOral && (
                    <div className="space-y-2 rounded-2xl border border-amber-400/40 bg-amber-500/10 p-3">
                      <div className="font-extrabold text-amber-800 dark:text-amber-200">
                        Học sinh được chọn: {pickedOral.display_name || pickedOral.user_id}
                      </div>
                      {oralQuestion && <p className="font-medium">{oralQuestion}</p>}
                      {isTeacher && selectedId && (
                        <>
                          <div className="flex gap-2">
                            <input
                              type="text"
                              value={oralPriorAnswer}
                              onChange={(e) => setOralPriorAnswer(e.target.value)}
                              placeholder="Ý học sinh vừa trả lời (để sinh câu hỏi nối tiếp)..."
                              className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-900"
                            />
                            <GlassButton
                              size="sm"
                              onClick={async () => {
                                if (!oralPriorAnswer.trim()) return;
                                const qRes = await apiPost<{ question_text: string }>(
                                  `/api/v17/classrooms/${selectedId}/oral/generate-question`,
                                  {
                                    round_record_id: pickedOral.round_record_id,
                                    topic: oralTopic,
                                    difficulty: oralDifficulty,
                                    prior_answer: oralPriorAnswer.trim(),
                                  }
                                );
                                setOralQuestion(qRes.question_text);
                              }}
                            >
                              Hỏi nối tiếp
                            </GlassButton>
                          </div>
                          <div className="flex flex-wrap gap-2 pt-1">
                            <input
                              type="number"
                              step="0.5"
                              min={0}
                              max={10}
                              value={oralScore}
                              onChange={(e) => setOralScore(e.target.value)}
                              className="w-16 rounded-lg border border-slate-200 bg-white px-2 py-1 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
                            />
                            <input
                              type="text"
                              value={oralFeedback}
                              onChange={(e) => setOralFeedback(e.target.value)}
                              placeholder="Nhận xét giáo viên..."
                              className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-900"
                            />
                            <GlassButton
                              size="sm"
                              variant="primary"
                              onClick={async () => {
                                await apiPut(
                                  `/api/v17/classrooms/${selectedId}/oral/rounds/${pickedOral.round_record_id}/grade`,
                                  { teacher_score: Number(oralScore) || 8, teacher_feedback: oralFeedback }
                                );
                                await loadOralHistory(selectedId);
                                showToast('Đã lưu điểm kiểm tra miệng!');
                              }}
                            >
                              Lưu điểm
                            </GlassButton>
                          </div>
                        </>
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
                          {h.teacher_score !== null && h.teacher_score !== undefined ? `${h.teacher_score}/10 đ` : 'Chờ chấm'}
                        </span>
                      </div>
                      {h.question_text && (
                        <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">{h.question_text}</p>
                      )}
                    </div>
                  ))}
                </GlassCard>
              </div>
            </GlassSurface>
          )}
        </div>
      </div>
    </div>
  );
};

export default SmartClassroomPage;
