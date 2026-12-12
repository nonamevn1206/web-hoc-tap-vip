import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Worker } from 'tesseract.js';
import {
  AlertCircle,
  BookOpen,
  Camera,
  CheckCircle2,
  Clipboard,
  Crop,
  Download,
  FileSearch,
  FlipHorizontal,
  Layers,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Search,
  Sliders,
  Sparkles,
  Square,
  Trash2,
  Upload,
  Volume2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { apiGet, apiPost, getAuthToken } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import type { PreferredAccent } from '../types';

export interface OcrMatchedVocab {
  id?: number | null;
  vocab_id?: number;
  word: string;
  original_form?: string;
  base_form?: string;
  match_type?: string;
  ipa_uk?: string;
  ipa_us?: string;
  meaning_vi?: string;
  meaning_en?: string;
  definition_en?: string;
  cefr?: string;
  pos?: string;
  example?: string;
  example_en?: string;
  collocations?: string[];
  matched_surface?: string;
  lemma_note?: string;
  context_sentence?: string;
  is_phrasal?: boolean;
  in_srs?: number | boolean;
}

interface OcrScanApiResponse {
  extracted_text?: string;
  ocr_engine?: string;
  ocr_mode?: string;
  ocr_status?: string;
  ocr_error?: string;
  notice_vi?: string;
  matched_vocab?: OcrMatchedVocab[];
  summary?: {
    total_tokens?: number;
    unique_candidates?: number;
    matched_count?: number;
    phrasal_count?: number;
  };
}

interface DocumentAnalysisResult {
  summary_vi?: string;
  sentence_count?: number;
  word_count?: number;
  paragraphs?: string[];
  detected_questions?: string[];
  grammar_structures?: string[];
  key_topics?: string[];
  practice_prompts?: Array<{
    id?: string;
    prompt?: string;
    answer?: string;
    meaning_vi?: string;
  }>;
}

interface QueuedImageItem {
  id: string;
  name: string;
  blob: Blob;
  previewUrl: string;
  width: number;
  height: number;
}

type OcrStageId =
  | 'idle'
  | 'loading_image'
  | 'initializing_ocr'
  | 'preprocessing'
  | 'recognizing'
  | 'analyzing_vocab'
  | 'matching_dict'
  | 'done'
  | 'error'
  | 'cancelled';

type DrillMode = 'none' | 'quiz' | 'fill' | 'spelling';

interface OcrScannerWorkspaceProps {
  accent: PreferredAccent;
  addedWords: Record<string, boolean>;
  onAddWord: (word: string, vocabId?: number) => Promise<void> | void;
  onOpenWord: (entry: any) => void;
}

const OCR_CACHE_NAME = 'zopa-offline-ocr-models';
const TESSDATA_URLS: Record<'eng' | 'vie', string> = {
  eng: 'https://cdn.jsdelivr.net/npm/@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz',
  vie: 'https://cdn.jsdelivr.net/npm/@tesseract.js-data/vie/4.0.0_best_int/vie.traineddata.gz',
};

const STAGE_ORDER: Array<{ id: OcrStageId; label: string }> = [
  { id: 'loading_image', label: 'Đang tải ảnh' },
  { id: 'initializing_ocr', label: 'Đang khởi tạo OCR' },
  { id: 'preprocessing', label: 'Đang xử lý hình ảnh' },
  { id: 'recognizing', label: 'Đang nhận diện văn bản' },
  { id: 'analyzing_vocab', label: 'Đang phân tích từ vựng' },
  { id: 'matching_dict', label: 'Đang đối chiếu từ điển' },
  { id: 'done', label: 'Hoàn thành' },
];

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const OcrScannerWorkspace: React.FC<OcrScannerWorkspaceProps> = ({
  accent,
  addedWords,
  onAddWord,
  onOpenWord,
}) => {
  // Image queue & preview state
  const [queue, setQueue] = useState<QueuedImageItem[]>([]);
  const [activeImageId, setActiveImageId] = useState<string>('');
  const [rotationDeg, setRotationDeg] = useState<number>(0);
  const [zoomScale, setZoomScale] = useState<number>(1);
  const [highContrast, setHighContrast] = useState<boolean>(false);
  const [cropEnabled, setCropEnabled] = useState<boolean>(false);
  const [cropMarginPct, setCropMarginPct] = useState<number>(8);
  const [isDragOver, setIsDragOver] = useState<boolean>(false);

  // Camera state & refs
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const previewCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const workerRef = useRef<Worker | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [camActive, setCamActive] = useState<boolean>(false);
  const [facingMode, setFacingMode] = useState<'environment' | 'user'>('environment');
  const [cameraError, setCameraError] = useState<string | null>(null);

  // Offline OCR language packs
  const [ocrLangChoice, setOcrLangChoice] = useState<'eng' | 'eng+vie'>('eng+vie');
  const [packStatus, setPackStatus] = useState<Record<'eng' | 'vie', { cached: boolean; bytes: number; busy: boolean }>>({
    eng: { cached: false, bytes: 0, busy: false },
    vie: { cached: false, bytes: 0, busy: false },
  });

  // Recognition & vocab results
  const [stage, setStage] = useState<OcrStageId>('idle');
  const [progressPct, setProgressPct] = useState<number>(0);
  const [statusDetail, setStatusDetail] = useState<string>('');
  const [ocrError, setOcrError] = useState<string | null>(null);
  const [recognizedText, setRecognizedText] = useState<string>('');
  const [confidence, setConfidence] = useState<number | null>(null);
  const [matchedVocab, setMatchedVocab] = useState<OcrMatchedVocab[]>([]);
  const [vocabFilter, setVocabFilter] = useState<string>('');
  const [vocabCefrFilter, setVocabCefrFilter] = useState<string>('');
  const [speakingWord, setSpeakingWord] = useState<string | null>(null);

  // Practice drills & document analysis
  const [drillMode, setDrillMode] = useState<DrillMode>('none');
  const [drillIdx, setDrillIdx] = useState<number>(0);
  const [drillAnswer, setDrillAnswer] = useState<string>('');
  const [drillFeedback, setDrillFeedback] = useState<{ ok: boolean; msg: string } | null>(null);
  const [docAnalysis, setDocAnalysis] = useState<DocumentAnalysisResult | null>(null);
  const [docLoading, setDocLoading] = useState<boolean>(false);
  const [copyToast, setCopyToast] = useState<string | null>(null);

  // 64MB Streaming Document Upload & Job State
  const [selectedDocFile, setSelectedDocFile] = useState<File | null>(null);
  const [docJob, setDocJob] = useState<{
    job_id: string;
    stage: string;
    status: string;
    progress_pct: number;
    bytes_received: number;
    total_bytes: number;
    speed_mbps: number;
    processed_pages: number;
    total_pages: number;
    ocr_pages: number;
    native_pages: number;
    cache_hit?: boolean;
    received_chunks?: number[];
    chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
    error_message?: string;
  } | null>(null);
  const [docUploadBusy, setDocUploadBusy] = useState<boolean>(false);
  const [pageStart, setPageStart] = useState<string>('');
  const [pageEnd, setPageEnd] = useState<string>('');
  const [chapterTitle, setChapterTitle] = useState<string>('');
  const docAbortRef = useRef<AbortController | null>(null);

  const activeItem = useMemo(
    () => queue.find((it) => it.id === activeImageId) || queue[0] || null,
    [queue, activeImageId]
  );

  // Refresh offline OCR model cache status
  const refreshOfflinePackStatus = useCallback(async () => {
    if (typeof window === 'undefined' || !('caches' in window)) return;
    try {
      const cache = await window.caches.open(OCR_CACHE_NAME);
      const next: Record<'eng' | 'vie', { cached: boolean; bytes: number; busy: boolean }> = {
        eng: { cached: false, bytes: 0, busy: false },
        vie: { cached: false, bytes: 0, busy: false },
      };
      for (const lang of ['eng', 'vie'] as const) {
        const res = await cache.match(TESSDATA_URLS[lang]);
        if (res) {
          const buf = await res.clone().arrayBuffer();
          next[lang] = { cached: true, bytes: buf.byteLength, busy: false };
        }
      }
      setPackStatus(next);
    } catch {
      // Cache Storage optional in private browsing
    }
  }, []);

  useEffect(() => {
    void refreshOfflinePackStatus();
  }, [refreshOfflinePackStatus]);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCamActive(false);
  }, []);

  // Cleanup camera stream, worker & speech on unmount
  useEffect(() => {
    return () => {
      stopCamera();
      abortRef.current?.abort();
      if (workerRef.current) {
        void workerRef.current.terminate();
        workerRef.current = null;
      }
      zopaAudio.stopAll();
    };
  }, [stopCamera]);

  const startCamera = useCallback(
    async (modeOverride?: 'environment' | 'user') => {
      const nextMode = modeOverride || facingMode;
      setCameraError(null);
      stopCamera();
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error('Trình duyệt không hỗ trợ Camera trực tiếp.');
        }
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: nextMode },
        });
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
        setCamActive(true);
      } catch (err) {
        setCameraError(
          err instanceof Error ? err.message : 'Không thể truy cập camera. Hãy thử tải ảnh từ thiết bị.'
        );
      }
    },
    [facingMode, stopCamera]
  );

  // Render active image + rotation/crop/contrast onto preview canvas
  const renderProcessedCanvas = useCallback(
    async (item: QueuedImageItem, targetCanvas?: HTMLCanvasElement | null): Promise<HTMLCanvasElement> => {
      const canvas = targetCanvas || document.createElement('canvas');
      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = () => reject(new Error('Không thể giải mã tệp ảnh.'));
        el.src = item.previewUrl;
      });

      const margin = cropEnabled ? Math.min(30, Math.max(0, cropMarginPct)) / 100 : 0;
      const sx = Math.round(img.naturalWidth * margin);
      const sy = Math.round(img.naturalHeight * margin);
      const sw = Math.max(16, Math.round(img.naturalWidth * (1 - margin * 2)));
      const sh = Math.max(16, Math.round(img.naturalHeight * (1 - margin * 2)));

      const normRot = ((rotationDeg % 360) + 360) % 360;
      const swapDims = normRot === 90 || normRot === 270;
      const outW = swapDims ? sh : sw;
      const outH = swapDims ? sw : sh;

      canvas.width = outW;
      canvas.height = outH;
      const ctx = canvas.getContext('2d');
      if (!ctx) return canvas;

      ctx.save();
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, outW, outH);
      ctx.translate(outW / 2, outH / 2);
      ctx.rotate((normRot * Math.PI) / 180);
      if (highContrast) {
        ctx.filter = 'grayscale(100%) contrast(155%) brightness(108%)';
      } else {
        ctx.filter = 'none';
      }
      ctx.drawImage(img, sx, sy, sw, sh, -sw / 2, -sh / 2, sw, sh);
      ctx.restore();
      return canvas;
    },
    [cropEnabled, cropMarginPct, highContrast, rotationDeg]
  );

  useEffect(() => {
    if (!activeItem || !previewCanvasRef.current) return;
    void renderProcessedCanvas(activeItem, previewCanvasRef.current).catch(() => {});
  }, [activeItem, renderProcessedCanvas]);

  const handleFilesSelected = useCallback(
    async (files: FileList | File[]) => {
      const accepted: QueuedImageItem[] = [];
      let pickedDoc: File | null = null;
      for (const file of Array.from(files)) {
        const lowName = (file.name || '').toLowerCase();
        if (
          lowName.endsWith('.pdf') ||
          lowName.endsWith('.docx') ||
          lowName.endsWith('.pptx') ||
          lowName.endsWith('.txt') ||
          lowName.endsWith('.md') ||
          file.type === 'application/pdf'
        ) {
          pickedDoc = file;
          continue;
        }
        if (!file.type.startsWith('image/')) continue;
        const url = URL.createObjectURL(file);
        try {
          const dims = await new Promise<{ w: number; h: number }>((resolve, reject) => {
            const img = new Image();
            img.onload = () => resolve({ w: img.naturalWidth, h: img.naturalHeight });
            img.onerror = () => reject(new Error('Ảnh không hợp lệ'));
            img.src = url;
          });
          accepted.push({
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
            name: file.name || 'ocr-image.png',
            blob: file,
            previewUrl: url,
            width: dims.w,
            height: dims.h,
          });
        } catch {
          URL.revokeObjectURL(url);
        }
      }
      if (pickedDoc) {
        if (pickedDoc.size > 64 * 1024 * 1024) {
          setOcrError('Tài liệu vượt quá giới hạn tối đa 64 MB.');
        } else {
          setOcrError(null);
          setSelectedDocFile(pickedDoc);
        }
      }
      if (accepted.length === 0 && !pickedDoc) {
        setOcrError('Vui lòng chọn ảnh (PNG/JPG/WebP) hoặc tài liệu PDF/DOCX/PPTX/TXT (tối đa 64 MB).');
        return;
      }
      if (accepted.length > 0) {
        setOcrError(null);
        setQueue((prev) => [...prev, ...accepted]);
        setActiveImageId(accepted[0].id);
        setRotationDeg(0);
        setZoomScale(1);
      }
    },
    []
  );

  // Support clipboard paste while workspace is mounted
  useEffect(() => {
    const onPaste = (ev: ClipboardEvent) => {
      const items = ev.clipboardData?.items;
      if (!items) return;
      const imageFiles: File[] = [];
      for (const item of Array.from(items)) {
        if (item.type.startsWith('image/')) {
          const f = item.getAsFile();
          if (f) imageFiles.push(f);
        }
      }
      if (imageFiles.length > 0) {
        ev.preventDefault();
        void handleFilesSelected(imageFiles);
      }
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  }, [handleFilesSelected]);

  const captureFromCamera = useCallback(async () => {
    const v = videoRef.current;
    if (!v || !v.videoWidth || !v.videoHeight) return;
    const cap = document.createElement('canvas');
    cap.width = v.videoWidth;
    cap.height = v.videoHeight;
    const ctx = cap.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(v, 0, 0);
    const blob = await new Promise<Blob | null>((resolve) => cap.toBlob(resolve, 'image/jpeg', 0.92));
    if (blob) {
      const f = new File([blob], `camera-${Date.now()}.jpg`, { type: 'image/jpeg' });
      await handleFilesSelected([f]);
      stopCamera();
    }
  }, [handleFilesSelected, stopCamera]);

  const removeQueueItem = (id: string) => {
    setQueue((prev) => {
      const target = prev.find((x) => x.id === id);
      if (target) URL.revokeObjectURL(target.previewUrl);
      const next = prev.filter((x) => x.id !== id);
      if (activeImageId === id) {
        setActiveImageId(next[0]?.id || '');
      }
      return next;
    });
  };

  const downloadOfflinePack = async (lang: 'eng' | 'vie') => {
    if (typeof window === 'undefined' || !('caches' in window)) return;
    setPackStatus((prev) => ({ ...prev, [lang]: { ...prev[lang], busy: true } }));
    try {
      const res = await fetch(TESSDATA_URLS[lang]);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const buf = await res.clone().arrayBuffer();
      const cache = await window.caches.open(OCR_CACHE_NAME);
      await cache.put(TESSDATA_URLS[lang], res);
      setPackStatus((prev) => ({
        ...prev,
        [lang]: { cached: true, bytes: buf.byteLength, busy: false },
      }));
    } catch {
      setPackStatus((prev) => ({ ...prev, [lang]: { ...prev[lang], busy: false } }));
      setOcrError(`Không thể tải gói ngôn ngữ OCR '${lang}'. Hãy kiểm tra kết nối mạng.`);
    }
  };

  const clearOfflinePacks = async () => {
    if (typeof window === 'undefined' || !('caches' in window)) return;
    await window.caches.delete(OCR_CACHE_NAME);
    await refreshOfflinePackStatus();
  };

  const cancelCurrentScan = async () => {
    abortRef.current?.abort();
    if (workerRef.current) {
      try {
        await workerRef.current.terminate();
      } catch {
        // ignore
      }
      workerRef.current = null;
    }
    setStage('cancelled');
    setStatusDetail('Đã huỷ lượt quét.');
  };

  // Match text against backend vocabulary analyzer & SQLite DB
  const matchTextWithDictionary = useCallback(
    async (textToAnalyze: string, processedBlob?: Blob | null) => {
      setStage('analyzing_vocab');
      setProgressPct(82);
      setStatusDetail('Đang tách cụm động từ & từ gốc...');

      const ctrl = new AbortController();
      abortRef.current = ctrl;

      const fd = new FormData();
      if (processedBlob) {
        fd.append('file', processedBlob, activeItem?.name || 'scan.png');
      }
      if (textToAnalyze.trim()) {
        fd.append('extracted_text', textToAnalyze.trim());
      }

      setStage('matching_dict');
      setProgressPct(92);
      setStatusDetail('Đang đối chiếu với từ điển Zopalish...');

      const res = await apiPost<OcrScanApiResponse>('/api/ocr/scan', fd);
      if (ctrl.signal.aborted) return;

      const finalText = (res.extracted_text || textToAnalyze).trim();
      if (finalText) setRecognizedText(finalText);
      setMatchedVocab(Array.isArray(res.matched_vocab) ? res.matched_vocab : []);
      setStage('done');
      setProgressPct(100);
      setStatusDetail(
        res.notice_vi || `Hoàn tất: khớp ${(res.matched_vocab || []).length} từ vựng & cụm từ.`
      );
      setDrillMode('none');
      setDocAnalysis(null);
    },
    [activeItem?.name]
  );

  // Full genuine image -> Tesseract.js -> backend vocabulary & lemma pipeline
  const runOcrScan = async (itemOverride?: QueuedImageItem) => {
    const target = itemOverride || activeItem;
    if (!target) {
      setOcrError('Hãy chụp hoặc tải lên ít nhất 1 hình ảnh trước khi quét.');
      return;
    }
    setOcrError(null);
    setStage('loading_image');
    setProgressPct(8);
    setStatusDetail('Đang nạp ảnh gốc...');

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      const processedCanvas = await renderProcessedCanvas(target);
      if (ctrl.signal.aborted) return;

      setStage('preprocessing');
      setProgressPct(18);
      setStatusDetail('Đang chuẩn hoá góc xoay, cắt vùng & độ tương phản...');

      const processedBlob = await new Promise<Blob | null>((resolve) =>
        processedCanvas.toBlob(resolve, 'image/png')
      );
      if (!processedBlob) throw new Error('Không thể chuẩn bị dữ liệu ảnh để nhận diện.');
      if (ctrl.signal.aborted) return;

      setStage('initializing_ocr');
      setProgressPct(25);
      setStatusDetail(`Đang khởi tạo bộ nhận diện OCR (${ocrLangChoice})...`);

      let extracted = '';
      let tessConf: number | null = null;

      try {
        const { createWorker } = await import('tesseract.js');
        const worker = await createWorker(ocrLangChoice, 1, {
          logger: (m) => {
            if (ctrl.signal.aborted) return;
            if (m.status === 'recognizing text') {
              setStage('recognizing');
              setProgressPct(Math.round(35 + (m.progress || 0) * 42));
              setStatusDetail(`Đang nhận diện từng dòng (${Math.round((m.progress || 0) * 100)}%)...`);
            } else if (m.status?.includes('loading') || m.status?.includes('initializing')) {
              setStage('initializing_ocr');
              setProgressPct(Math.max(25, Math.round(25 + (m.progress || 0) * 10)));
            }
          },
        });
        workerRef.current = worker;
        if (ctrl.signal.aborted) {
          await worker.terminate();
          workerRef.current = null;
          return;
        }
        setStage('recognizing');
        const out = await worker.recognize(processedCanvas);
        extracted = (out?.data?.text || '').trim();
        tessConf = typeof out?.data?.confidence === 'number' ? Math.round(out.data.confidence) : null;
        await worker.terminate();
        workerRef.current = null;
      } catch (tessErr) {
        if (ctrl.signal.aborted) return;
        // Fallback: try English-only or let server-side tesseract CLI handle processedBlob
        if (ocrLangChoice === 'eng+vie') {
          try {
            const { createWorker } = await import('tesseract.js');
            const w2 = await createWorker('eng');
            workerRef.current = w2;
            const out2 = await w2.recognize(processedCanvas);
            extracted = (out2?.data?.text || '').trim();
            tessConf =
              typeof out2?.data?.confidence === 'number' ? Math.round(out2.data.confidence) : null;
            await w2.terminate();
            workerRef.current = null;
          } catch {
            // Will let backend tesseract handle processedBlob if available
          }
        }
        if (!extracted && tessErr instanceof Error) {
          setStatusDetail('Đang chuyển qua bộ nhận diện máy chủ...');
        }
      }

      if (ctrl.signal.aborted) return;
      if (extracted) {
        setRecognizedText(extracted);
      }
      setConfidence(tessConf);

      await matchTextWithDictionary(extracted, processedBlob);
    } catch (err) {
      if (ctrl.signal.aborted) return;
      setStage('error');
      setOcrError(err instanceof Error ? err.message : 'Quét OCR không thành công.');
    }
  };

  const runTextReanalyze = async () => {
    if (!recognizedText.trim()) {
      setOcrError('Chưa có văn bản để phân tích từ vựng.');
      return;
    }
    setOcrError(null);
    try {
      await matchTextWithDictionary(recognizedText, null);
    } catch (err) {
      setStage('error');
      setOcrError(err instanceof Error ? err.message : 'Không thể phân tích lại văn bản.');
    }
  };

  const OCR_CHUNK_SIZE = 2 * 1024 * 1024;

  const pollScannerJobUntilDone = async (jobId: string, totalBytes: number) => {
    for (let i = 0; i < 240; i += 1) {
      if (docAbortRef.current?.signal.aborted) {
        throw new Error('Đã huỷ tác vụ quét tài liệu.');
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
          ocr_pages: number;
          native_pages: number;
          cache_hit?: boolean;
          extracted_text?: string;
          chapters?: Array<{ chapter_title: string; page_start: number; page_end: number }>;
          error_message?: string;
        };
        matched_vocab?: OcrMatchedVocab[];
      }>(`/api/ocr/jobs/${encodeURIComponent(jobId)}`);
      const j = res.job;
      setProgressPct(Math.max(40, Math.round(j.progress_pct || 45)));
      setStatusDetail(`Giai đoạn ${j.stage} · Trang ${j.processed_pages || 0}/${j.total_pages || 0}`);
      setDocJob((prev) => ({
        job_id: j.job_id,
        stage: j.stage,
        status: j.status,
        progress_pct: j.progress_pct || 45,
        bytes_received: j.bytes_received || totalBytes,
        total_bytes: j.total_bytes || totalBytes,
        speed_mbps: prev?.speed_mbps || 0,
        processed_pages: j.processed_pages || 0,
        total_pages: j.total_pages || 0,
        ocr_pages: j.ocr_pages || 0,
        native_pages: j.native_pages || 0,
        cache_hit: Boolean(j.cache_hit),
        chapters: j.chapters || [],
        error_message: j.error_message || '',
      }));
      if (j.status === 'completed') {
        if (j.extracted_text) setRecognizedText(j.extracted_text);
        if (Array.isArray(res.matched_vocab)) setMatchedVocab(res.matched_vocab);
        setStage('done');
        setProgressPct(100);
        setStatusDetail(
          `Hoàn tất ${j.total_pages || 1} trang (native: ${j.native_pages || 0}, OCR: ${j.ocr_pages || 0}${
            j.cache_hit ? ' · Cache SHA-256' : ''
          }).`
        );
        return j;
      }
      if (j.status === 'failed' || j.status === 'cancelled') {
        throw new Error(j.error_message || 'Tác vụ OCR tài liệu đã dừng.');
      }
      await new Promise((r) => window.setTimeout(r, 250));
    }
    throw new Error('Quá thời gian xử lý tài liệu.');
  };

  const runChunkedDocumentOcr = async (fileOverride?: File, resumeJob?: { job_id: string; received_chunks?: number[] }) => {
    const file = fileOverride || selectedDocFile;
    if (!file) return;
    if (file.size > 64 * 1024 * 1024) {
      setOcrError('Tài liệu vượt quá giới hạn tối đa 64 MB.');
      return;
    }
    const ctrl = new AbortController();
    docAbortRef.current = ctrl;
    setDocUploadBusy(true);
    setOcrError(null);
    setStage('loading_image');
    setProgressPct(0);

    try {
      const headers = new Headers();
      const token = getAuthToken();
      if (token) headers.set('Authorization', `Bearer ${token}`);

      let jobId = resumeJob?.job_id || '';
      let doneChunks = new Set<number>(resumeJob?.received_chunks || []);
      if (!jobId) {
        const initRes = await apiPost<{
          job: { job_id: string; received_chunks: number[]; total_bytes: number };
        }>('/api/ocr/jobs/init', {
          filename: file.name,
          total_bytes: file.size,
          mime_type: file.type || '',
          chunk_size: OCR_CHUNK_SIZE,
          page_start: pageStart ? Number(pageStart) : undefined,
          page_end: pageEnd ? Number(pageEnd) : undefined,
          chapter_title: chapterTitle.trim() || undefined,
        });
        jobId = initRes.job.job_id;
        doneChunks = new Set(initRes.job.received_chunks || []);
      }

      const totalChunks = Math.max(1, Math.ceil(file.size / OCR_CHUNK_SIZE));
      const startedAt = performance.now();
      let sentNow = 0;

      setDocJob({
        job_id: jobId,
        stage: 'UPLOAD',
        status: 'uploading',
        progress_pct: 0,
        bytes_received: 0,
        total_bytes: file.size,
        speed_mbps: 0,
        processed_pages: 0,
        total_pages: 0,
        ocr_pages: 0,
        native_pages: 0,
      });

      for (let idx = 0; idx < totalChunks; idx += 1) {
        if (ctrl.signal.aborted) return;
        if (doneChunks.has(idx)) continue;
        const start = idx * OCR_CHUNK_SIZE;
        const end = Math.min(file.size, start + OCR_CHUNK_SIZE);
        let putRes: Response;
        try {
          putRes = await fetch(
            `/api/ocr/jobs/${encodeURIComponent(jobId)}/chunk?chunk_index=${idx}&offset=${start}`,
            {
              method: 'PUT',
              credentials: 'include',
              headers,
              body: file.slice(start, end),
              signal: ctrl.signal,
            }
          );
        } catch (err) {
          if (ctrl.signal.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
            return;
          }
          throw err;
        }
        if (!putRes.ok) {
          throw new Error(`Lỗi tải phân mảnh #${idx + 1} (${putRes.status})`);
        }
        const chunkPayload = (await putRes.json()) as { job: { bytes_received: number } };
        sentNow += end - start;
        const elapsed = Math.max(0.05, (performance.now() - startedAt) / 1000);
        const speedMBps = sentNow / (1024 * 1024) / elapsed;
        const recv = chunkPayload.job?.bytes_received ?? end;
        const pct = Math.round((recv / Math.max(1, file.size)) * 40);
        setProgressPct(pct);
        setStatusDetail(
          `Đang tải ${(recv / (1024 * 1024)).toFixed(2)} / ${(file.size / (1024 * 1024)).toFixed(2)} MB (${speedMBps.toFixed(2)} MB/s)`
        );
        setDocJob((prev) =>
          prev
            ? {
                ...prev,
                stage: 'UPLOAD',
                status: 'uploading',
                progress_pct: pct,
                bytes_received: recv,
                speed_mbps: speedMBps,
              }
            : prev
        );
      }

      await apiPost(`/api/ocr/jobs/${encodeURIComponent(jobId)}/complete`, {});
      await pollScannerJobUntilDone(jobId, file.size);
    } catch (err) {
      if (!ctrl.signal.aborted) {
        setStage('error');
        setOcrError(err instanceof Error ? err.message : 'Lỗi tải lên hoặc OCR tài liệu.');
      }
    } finally {
      setDocUploadBusy(false);
    }
  };

  const cancelDocumentJob = async () => {
    docAbortRef.current?.abort();
    if (docJob?.job_id) {
      try {
        await apiPost(`/api/ocr/jobs/${encodeURIComponent(docJob.job_id)}/cancel`, {});
      } catch {
        // ignore
      }
      setDocJob((prev) => (prev ? { ...prev, stage: 'CANCELLED', status: 'cancelled' } : null));
    }
    setDocUploadBusy(false);
    setStage('cancelled');
    setStatusDetail('Đã huỷ tải lên & xử lý tài liệu.');
  };

  const retryDocumentJob = async () => {
    if (!docJob?.job_id) return;
    setDocUploadBusy(true);
    setOcrError(null);
    try {
      const res = await apiPost<{
        job: { job_id: string; status: string; received_chunks: number[]; total_bytes: number };
      }>(`/api/ocr/jobs/${encodeURIComponent(docJob.job_id)}/retry`, {});
      if (res.job.status === 'uploading' && selectedDocFile) {
        await runChunkedDocumentOcr(selectedDocFile, {
          job_id: res.job.job_id,
          received_chunks: res.job.received_chunks,
        });
      } else {
        await pollScannerJobUntilDone(res.job.job_id, res.job.total_bytes || 1);
      }
    } catch (err) {
      setOcrError(err instanceof Error ? err.message : 'Không thể tiếp tục tác vụ.');
    } finally {
      setDocUploadBusy(false);
    }
  };

  const runDocumentStructureAnalysis = async () => {
    if ((!recognizedText.trim() && !docJob?.job_id) || docLoading) return;
    setDocLoading(true);
    try {
      const res = await apiPost<DocumentAnalysisResult & { matched_vocab?: OcrMatchedVocab[] }>(
        '/api/ocr/analyze-document',
        {
          text: recognizedText.trim(),
          job_id: docJob?.job_id || undefined,
          page_start: pageStart ? Number(pageStart) : undefined,
          page_end: pageEnd ? Number(pageEnd) : undefined,
          chapter_title: chapterTitle.trim() || undefined,
        }
      );
      setDocAnalysis(res);
      if (Array.isArray(res.matched_vocab) && res.matched_vocab.length > 0) {
        setMatchedVocab(res.matched_vocab);
      }
    } catch (err) {
      setOcrError(err instanceof Error ? err.message : 'Không thể phân tích cấu trúc tài liệu.');
    } finally {
      setDocLoading(false);
    }
  };

  const playOrStopWord = (word: string) => {
    if (speakingWord === word) {
      zopaAudio.stopAll();
      setSpeakingWord(null);
      return;
    }
    setSpeakingWord(word);
    void zopaAudio
      .playWord(word, accent, 1.0)
      .catch(() => {})
      .finally(() => setSpeakingWord((cur) => (cur === word ? null : cur)));
  };

  const filteredVocab = useMemo(() => {
    const q = vocabFilter.trim().toLowerCase();
    return matchedVocab.filter((item) => {
      if (vocabCefrFilter && (item.cefr || '').toUpperCase() !== vocabCefrFilter) return false;
      if (!q) return true;
      return (
        item.word.toLowerCase().includes(q) ||
        (item.matched_surface || '').toLowerCase().includes(q) ||
        (item.meaning_vi || '').toLowerCase().includes(q)
      );
    });
  }, [matchedVocab, vocabFilter, vocabCefrFilter]);

  const activeDrillWord = filteredVocab[drillIdx % Math.max(1, filteredVocab.length)] || null;
  const quizChoices = useMemo(() => {
    if (!activeDrillWord || filteredVocab.length < 2) return [];
    const others = filteredVocab
      .filter((w) => w.word !== activeDrillWord.word && (w.meaning_vi || w.definition_en))
      .slice(0, 3);
    const pool = [activeDrillWord, ...others];
    // Deterministic sort by character length & hash to avoid jitter during typing
    return pool.sort((a, b) => a.word.localeCompare(b.word));
  }, [activeDrillWord, filteredVocab]);

  const checkDrillAnswer = (candidate: string) => {
    if (!activeDrillWord) return;
    if (drillMode === 'quiz') {
      const ok = candidate === activeDrillWord.word;
      setDrillFeedback({
        ok,
        msg: ok
          ? `Chính xác! "${activeDrillWord.word}" = ${activeDrillWord.meaning_vi || activeDrillWord.definition_en}`
          : `Chưa đúng. Đáp án đúng là "${activeDrillWord.word}".`,
      });
    } else {
      const ok = candidate.trim().toLowerCase() === activeDrillWord.word.toLowerCase();
      setDrillFeedback({
        ok,
        msg: ok
          ? `Tuyệt vời! Bạn gõ đúng "${activeDrillWord.word}".`
          : `Đáp án là "${activeDrillWord.word}". Hãy thử lại nhé!`,
      });
    }
  };

  const copyRecognizedText = async () => {
    if (!recognizedText.trim()) return;
    try {
      await navigator.clipboard.writeText(recognizedText);
      setCopyToast('Đã sao chép văn bản!');
      window.setTimeout(() => setCopyToast(null), 2000);
    } catch {
      setCopyToast('Không thể truy cập clipboard.');
    }
  };

  const exportCsvVocab = () => {
    if (matchedVocab.length === 0) return;
    const escape = (v: string) => `"${String(v || '').replace(/"/g, '""')}"`;
    const rows = [
      ['word', 'matched_surface', 'pos', 'cefr', 'ipa_uk', 'meaning_vi', 'context_sentence'].join(','),
      ...matchedVocab.map((m) =>
        [
          escape(m.word),
          escape(m.matched_surface || m.word),
          escape(m.pos || ''),
          escape(m.cefr || ''),
          escape(m.ipa_uk || m.ipa_us || ''),
          escape(m.meaning_vi || ''),
          escape(m.context_sentence || m.example || ''),
        ].join(',')
      ),
    ];
    const blob = new Blob(['\ufeff' + rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `zopalish-ocr-vocab-${Date.now()}.csv`;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  };

  const clearResults = () => {
    zopaAudio.stopAll();
    setRecognizedText('');
    setConfidence(null);
    setMatchedVocab([]);
    setDocAnalysis(null);
    setDrillMode('none');
    setStage('idle');
    setProgressPct(0);
    setStatusDetail('');
    setOcrError(null);
  };

  const isBusy = ['loading_image', 'initializing_ocr', 'preprocessing', 'recognizing', 'analyzing_vocab', 'matching_dict'].includes(stage);

  return (
    <section data-testid="ocr-workspace" className="space-y-4">
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* LEFT PANE: Image Input, Preview & Preprocessing Tools */}
        <div className="zopa-card space-y-4 p-4 sm:p-5 xl:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                Quét tài liệu & Hình ảnh thông minh
              </h2>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Hỗ trợ PNG/JPG/WebP &amp; PDF/DOCX/PPTX lên tới 64 MB (tải phân mảnh 2 MB) · Dán Ctrl+V · Camera
              </p>
            </div>

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Ngôn ngữ nhận diện OCR"
                value={ocrLangChoice}
                onChange={(e) => setOcrLangChoice(e.target.value as 'eng' | 'eng+vie')}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <option value="eng+vie">Anh + Việt</option>
                <option value="eng">Chỉ Tiếng Anh</option>
              </select>
            </div>
          </div>

          {/* Camera & Upload Controls */}
          <p className="rounded-xl border border-amber-200/80 bg-amber-50/80 px-3 py-1.5 text-[11px] font-medium text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
            Lưu ý riêng tư: Chỉ tải tài liệu học tiếng Anh. Không tải ảnh CCCD, giấy tờ cá nhân, SĐT hoặc email.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-2 text-xs font-bold text-white shadow-sm hover:bg-indigo-700"
            >
              <Upload className="h-3.5 w-3.5" />
              <span>Tải ảnh / PDF (64 MB)</span>
            </button>
            <input
              ref={fileInputRef}
              data-testid="ocr-file-input"
              type="file"
              multiple
              accept="image/png,image/jpeg,image/jpg,image/webp,.pdf,.docx,.pptx,.txt,.md"
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  void handleFilesSelected(e.target.files);
                }
                e.currentTarget.value = '';
              }}
              className="hidden"
            />
            {!camActive ? (
              <button
                type="button"
                onClick={() => void startCamera()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <Camera className="h-3.5 w-3.5 text-indigo-500" />
                <span>Bật Camera</span>
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => void captureFromCamera()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                >
                  <Camera className="h-3.5 w-3.5" />
                  <span>Chụp trang</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const next = facingMode === 'environment' ? 'user' : 'environment';
                    setFacingMode(next);
                    void startCamera(next);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <FlipHorizontal className="h-3.5 w-3.5" />
                  <span>Đổi cam</span>
                </button>
                <button
                  type="button"
                  onClick={stopCamera}
                  className="inline-flex items-center gap-1 rounded-xl border border-rose-200 bg-rose-50 px-2.5 py-2 text-xs font-bold text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300"
                >
                  <X className="h-3.5 w-3.5" />
                  <span>Tắt</span>
                </button>
              </>
            )}
          </div>

          {cameraError && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
              {cameraError}
            </p>
          )}

          {/* Camera Live View */}
          <div className={camActive ? 'overflow-hidden rounded-2xl border border-slate-200 bg-slate-950 dark:border-slate-700' : 'hidden'}>
            <video ref={videoRef} autoPlay playsInline muted className="h-56 w-full object-cover" />
          </div>

          {/* Dropzone / Instant Decoded Canvas Preview */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragOver(true);
            }}
            onDragLeave={() => setIsDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragOver(false);
              if (e.dataTransfer.files?.length) {
                void handleFilesSelected(e.dataTransfer.files);
              }
            }}
            className={`relative flex min-h-[250px] flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed transition ${
              isDragOver
                ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                : 'border-slate-300/90 bg-slate-100/75 dark:border-slate-700 dark:bg-slate-900/60'
            }`}
          >
            {activeItem ? (
              <div className="relative flex w-full flex-col items-center p-2">
                <div className="max-h-[340px] w-full overflow-auto rounded-xl bg-slate-950/5 p-1 text-center dark:bg-slate-950/40">
                  <canvas
                    ref={previewCanvasRef}
                    data-testid="ocr-preview-canvas"
                    style={{ transform: `scale(${zoomScale})`, transformOrigin: 'center center' }}
                    className="mx-auto max-h-[310px] w-auto max-w-full rounded-lg object-contain shadow-sm transition-transform"
                  />
                </div>
                <div className="mt-2 flex w-full flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-500 dark:text-slate-400">
                  <span className="truncate font-semibold">
                    {activeItem.name} · {activeItem.width}×{activeItem.height}px
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="font-bold text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      Thay ảnh
                    </button>
                    <button
                      type="button"
                      onClick={() => removeQueueItem(activeItem.id)}
                      className="font-bold text-rose-600 hover:underline dark:text-rose-400"
                    >
                      Xoá ảnh
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-2 p-6 text-center">
                <Clipboard className="mx-auto h-8 w-8 text-indigo-500/80" />
                <p className="text-sm font-bold text-slate-700 dark:text-slate-200">
                  Kéo thả ảnh, dán từ Ctrl+V hoặc chọn tệp
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Xem trước ngay lập tức sau khi nạp — ảnh gốc luôn được giữ nguyên để chỉnh sửa
                </p>
              </div>
            )}
          </div>

          {/* Multi-Image Queue */}
          {queue.length > 1 && (
            <div className="flex gap-2 overflow-x-auto pb-1">
              {queue.map((qItem, idx) => (
                <div
                  key={qItem.id}
                  onClick={() => setActiveImageId(qItem.id)}
                  className={`relative shrink-0 cursor-pointer overflow-hidden rounded-xl border-2 p-0.5 transition ${
                    qItem.id === activeItem?.id
                      ? 'border-indigo-500 shadow-sm'
                      : 'border-transparent opacity-75 hover:opacity-100'
                  }`}
                >
                  <img
                    src={qItem.previewUrl}
                    alt={`Trang ${idx + 1}`}
                    className="h-14 w-14 rounded-lg object-cover"
                  />
                  <button
                    type="button"
                    aria-label="Xoá ảnh khỏi hàng đợi"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeQueueItem(qItem.id);
                    }}
                    className="absolute right-0.5 top-0.5 rounded-full bg-slate-900/75 p-0.5 text-white"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Preprocessing Controls: Rotate, Crop, Zoom, Contrast, Reset */}
          {activeItem && (
            <div className="space-y-2.5 rounded-2xl border border-slate-200/80 bg-white/75 p-3 dark:border-slate-700/80 dark:bg-slate-800/60">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setRotationDeg((d) => d - 90)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <RotateCcw className="h-3 w-3" />
                  <span>-90°</span>
                </button>
                <button
                  type="button"
                  onClick={() => setRotationDeg((d) => d + 90)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <RotateCw className="h-3 w-3" />
                  <span>+90°</span>
                </button>
                <button
                  type="button"
                  onClick={() => setCropEnabled((v) => !v)}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-bold ${
                    cropEnabled
                      ? 'border-indigo-500 bg-indigo-600 text-white'
                      : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  <Crop className="h-3 w-3" />
                  <span>Cắt viền</span>
                </button>
                <button
                  type="button"
                  onClick={() => setHighContrast((v) => !v)}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-bold ${
                    highContrast
                      ? 'border-teal-600 bg-teal-600 text-white'
                      : 'border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  <Sliders className="h-3 w-3" />
                  <span>Tăng tương phản</span>
                </button>
                <button
                  type="button"
                  onClick={() => setZoomScale((z) => Math.max(0.6, Number((z - 0.15).toFixed(2))))}
                  aria-label="Thu nhỏ"
                  className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setZoomScale((z) => Math.min(2, Number((z + 0.15).toFixed(2))))}
                  aria-label="Phóng to"
                  className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setRotationDeg(0);
                    setZoomScale(1);
                    setCropEnabled(false);
                    setHighContrast(false);
                  }}
                  className="ml-auto text-[11px] font-bold text-slate-500 hover:text-indigo-600 dark:text-slate-400"
                >
                  Ảnh gốc
                </button>
              </div>

              {cropEnabled && (
                <label className="flex items-center gap-2 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                  <span>Cắt mép: {cropMarginPct}%</span>
                  <input
                    type="range"
                    min={2}
                    max={25}
                    value={cropMarginPct}
                    onChange={(e) => setCropMarginPct(Number(e.target.value))}
                    className="flex-1 accent-indigo-600"
                  />
                </label>
              )}
            </div>
          )}

          {/* 64MB Streaming Document Card (when PDF/DOCX/PPTX selected) */}
          {selectedDocFile && (
            <div className="space-y-2.5 rounded-2xl border border-indigo-200/80 bg-indigo-50/50 p-3 text-xs dark:border-indigo-800/60 dark:bg-indigo-950/30">
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate font-extrabold text-slate-900 dark:text-white">
                    {selectedDocFile.name}
                  </div>
                  <div className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                    {(selectedDocFile.size / (1024 * 1024)).toFixed(2)} MB · Streaming chunk 2 MB
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedDocFile(null);
                    setDocJob(null);
                  }}
                  className="rounded p-1 text-slate-500 hover:bg-black/10"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <input
                  type="number"
                  min={1}
                  value={pageStart}
                  onChange={(e) => setPageStart(e.target.value)}
                  placeholder="Từ trang"
                  className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800"
                />
                <input
                  type="number"
                  min={1}
                  value={pageEnd}
                  onChange={(e) => setPageEnd(e.target.value)}
                  placeholder="Đến trang"
                  className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800"
                />
                <input
                  type="text"
                  value={chapterTitle}
                  onChange={(e) => setChapterTitle(e.target.value)}
                  placeholder="Chương / Unit"
                  className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={docUploadBusy}
                  onClick={() => void runChunkedDocumentOcr()}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-2 text-xs font-extrabold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {docUploadBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                  <span>Tải &amp; OCR Tài liệu (Streaming)</span>
                </button>
                {docUploadBusy && (
                  <button
                    type="button"
                    onClick={() => void cancelDocumentJob()}
                    className="rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-bold text-rose-700 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
                  >
                    Huỷ
                  </button>
                )}
                {(docJob?.status === 'cancelled' || docJob?.status === 'failed') && !docUploadBusy && (
                  <button
                    type="button"
                    onClick={() => void retryDocumentJob()}
                    className="rounded-xl border border-indigo-300 bg-white px-3 py-2 text-xs font-bold text-indigo-700 dark:border-indigo-700 dark:bg-slate-800 dark:text-indigo-200"
                  >
                    Thử lại / Tiếp tục
                  </button>
                )}
              </div>
              {docJob && (
                <div className="space-y-1 text-[10px]">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                    <span>
                      {(docJob.bytes_received / (1024 * 1024)).toFixed(2)} / {(docJob.total_bytes / (1024 * 1024)).toFixed(2)} MB
                      {docJob.speed_mbps > 0 ? ` · ${docJob.speed_mbps.toFixed(2)} MB/s` : ''}
                    </span>
                    <span>
                      {docJob.stage}
                      {docJob.total_pages > 0 ? ` · Trang ${docJob.processed_pages}/${docJob.total_pages}` : ''}
                      {docJob.cache_hit ? ' · Cache SHA-256' : ''}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {(['UPLOAD', 'VALIDATE', 'EXTRACT', 'OCR', 'INDEX', 'COMPLETE'] as const).map((st) => (
                      <span
                        key={st}
                        className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                          docJob.stage === st
                            ? 'bg-indigo-600 text-white'
                            : 'bg-white/80 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
                        }`}
                      >
                        {st}
                      </span>
                    ))}
                  </div>
                  {docJob.chapters && docJob.chapters.length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1">
                      {docJob.chapters.map((ch, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => {
                            setChapterTitle(ch.chapter_title);
                            setPageStart(String(ch.page_start));
                            setPageEnd(String(ch.page_end));
                          }}
                          className="rounded-full border border-indigo-300 bg-white px-2 py-0.5 font-semibold text-indigo-700 dark:border-indigo-700 dark:bg-slate-800 dark:text-indigo-200"
                        >
                          {ch.chapter_title} ({ch.page_start}–{ch.page_end})
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Primary Scan / Cancel Actions */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              data-testid="ocr-start-scan-btn"
              disabled={!activeItem || isBusy}
              onClick={() => void runOcrScan()}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-xs font-extrabold text-white shadow-sm hover:brightness-110 disabled:opacity-50"
            >
              {isBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              <span>{recognizedText ? 'Quét lại ảnh này' : 'Bắt đầu nhận diện OCR'}</span>
            </button>

            {isBusy && (
              <button
                type="button"
                onClick={() => void cancelCurrentScan()}
                className="inline-flex items-center gap-1 rounded-xl border border-rose-300 bg-rose-50 px-3 py-2.5 text-xs font-bold text-rose-700 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
              >
                <Square className="h-3.5 w-3.5" />
                <span>Huỷ</span>
              </button>
            )}
          </div>

          {/* Offline OCR Language Pack Status */}
          <div className="rounded-2xl border border-slate-200/80 bg-slate-50/85 p-3 text-[11px] dark:border-slate-700/70 dark:bg-slate-900/50">
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-slate-700 dark:text-slate-200">
                Gói ngôn ngữ OCR ngoại tuyến
              </span>
              {(packStatus.eng.cached || packStatus.vie.cached) && (
                <button
                  type="button"
                  onClick={() => void clearOfflinePacks()}
                  className="font-semibold text-rose-600 hover:underline dark:text-rose-400"
                >
                  Xoá gói ngoại tuyến
                </button>
              )}
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              {(['eng', 'vie'] as const).map((lang) => {
                const st = packStatus[lang];
                return (
                  <button
                    key={lang}
                    type="button"
                    disabled={st.busy}
                    onClick={() => void downloadOfflinePack(lang)}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-bold ${
                      st.cached
                        ? 'border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300'
                        : 'border-slate-200 bg-white text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {st.busy ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : st.cached ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <Download className="h-3 w-3" />
                    )}
                    <span>
                      {lang.toUpperCase()}{' '}
                      {st.cached ? `(${formatBytes(st.bytes)})` : 'Tải về Offline'}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT PANE: Real Progress Stages, Recognized Text, Matched Vocab, Drills & Doc Analysis */}
        <div className="zopa-card flex flex-col space-y-4 p-4 sm:p-5 xl:col-span-7">
          {/* Multi-stage progress bar */}
          {(stage !== 'idle' || statusDetail) && (
            <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/60 p-3.5 dark:border-indigo-800/60 dark:bg-indigo-950/40">
              <div className="flex items-center justify-between gap-2 text-xs font-bold text-indigo-900 dark:text-indigo-200">
                <span>{statusDetail || 'Đang xử lý...'}</span>
                <span className="font-mono">{progressPct}%</span>
              </div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-indigo-200/70 dark:bg-indigo-900/70">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-indigo-600 to-teal-500 transition-all duration-200"
                  style={{ width: `${Math.max(4, progressPct)}%` }}
                />
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {STAGE_ORDER.map((s) => {
                  const curIdx = STAGE_ORDER.findIndex((x) => x.id === stage);
                  const thisIdx = STAGE_ORDER.findIndex((x) => x.id === s.id);
                  const active = s.id === stage;
                  const passed = stage === 'done' || (curIdx > thisIdx && curIdx !== -1);
                  return (
                    <span
                      key={s.id}
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        active
                          ? 'bg-indigo-600 text-white'
                          : passed
                            ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300'
                            : 'bg-white/70 text-slate-500 dark:bg-slate-800/80 dark:text-slate-400'
                      }`}
                    >
                      {s.label}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {ocrError && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {ocrError}
              </span>
              {activeItem && (
                <button
                  type="button"
                  onClick={() => void runOcrScan()}
                  className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1 font-bold text-white"
                >
                  <RefreshCw className="h-3 w-3" />
                  <span>Thử lại</span>
                </button>
              )}
            </div>
          )}

          {/* Panel A: Recognized Text (Editable) */}
          <div className="space-y-2 rounded-2xl border border-slate-200/80 bg-white/80 p-3.5 dark:border-slate-700/80 dark:bg-slate-900/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileSearch className="h-4 w-4 text-indigo-500" />
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Văn bản nhận diện
                </h3>
                {confidence !== null && (
                  <span className="rounded-full bg-teal-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-teal-700 dark:text-teal-300">
                    Độ tin cậy {confidence}%
                  </span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {copyToast && (
                  <span className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400">
                    {copyToast}
                  </span>
                )}
                <button
                  type="button"
                  disabled={!recognizedText.trim()}
                  onClick={() => void copyRecognizedText()}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:border-indigo-300 disabled:opacity-45 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  Sao chép
                </button>
                <button
                  type="button"
                  disabled={!recognizedText.trim() || isBusy}
                  onClick={() => void runTextReanalyze()}
                  className="rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-45"
                >
                  Phân tích từ vựng
                </button>
                <button
                  type="button"
                  disabled={!recognizedText.trim() && matchedVocab.length === 0}
                  onClick={clearResults}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-bold text-rose-600 disabled:opacity-45 dark:border-slate-700 dark:bg-slate-800 dark:text-rose-400"
                >
                  <Trash2 className="h-3 w-3" />
                  <span>Xoá</span>
                </button>
              </div>
            </div>

            <textarea
              data-testid="ocr-extracted-text"
              rows={4}
              value={recognizedText}
              onChange={(e) => setRecognizedText(e.target.value)}
              placeholder="Văn bản nhận diện thực tế từ ảnh sẽ hiển thị ở đây — bạn có thể chỉnh sửa trước khi phân tích lại..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/90 p-3 text-sm leading-relaxed text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-800/85 dark:text-slate-100"
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <button
                type="button"
                disabled={!recognizedText.trim() || docLoading}
                onClick={() => void runDocumentStructureAnalysis()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-700 hover:bg-violet-100 disabled:opacity-45 dark:border-violet-800 dark:bg-violet-950/50 dark:text-violet-300"
              >
                {docLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Layers className="h-3.5 w-3.5" />}
                <span>Phân tích cấu trúc tài liệu (Tuỳ chọn)</span>
              </button>

              {matchedVocab.length > 0 && (
                <button
                  type="button"
                  onClick={exportCsvVocab}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <Download className="h-3.5 w-3.5 text-teal-600" />
                  <span>Xuất CSV ({matchedVocab.length})</span>
                </button>
              )}
            </div>
          </div>

          {/* Panel B: Optional Document Structure Analysis */}
          {docAnalysis && (
            <div className="space-y-2.5 rounded-2xl border border-violet-200/80 bg-violet-50/65 p-3.5 text-xs dark:border-violet-800/70 dark:bg-violet-950/35">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-extrabold text-violet-900 dark:text-violet-200">
                  Phân tích cấu trúc tài liệu (riêng tư)
                </span>
                <span className="rounded-full bg-violet-600 px-2.5 py-0.5 font-mono text-[10px] font-bold text-white">
                  {docAnalysis.sentence_count || 0} câu · {docAnalysis.word_count || 0} từ ·{' '}
                  {docAnalysis.paragraphs?.length || 1} đoạn
                </span>
              </div>
              {docAnalysis.summary_vi && (
                <p className="font-semibold text-slate-700 dark:text-slate-200">
                  {docAnalysis.summary_vi}
                </p>
              )}
              {Array.isArray(docAnalysis.grammar_structures) &&
                docAnalysis.grammar_structures.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {docAnalysis.grammar_structures.map((g, i) => (
                      <span
                        key={i}
                        className="rounded-full bg-violet-600/15 px-2.5 py-0.5 text-[11px] font-bold text-violet-800 dark:text-violet-200"
                      >
                        {g}
                      </span>
                    ))}
                  </div>
                )}
              {Array.isArray(docAnalysis.detected_questions) &&
                docAnalysis.detected_questions.length > 0 && (
                  <div className="max-h-36 space-y-1.5 overflow-y-auto pt-1">
                    {docAnalysis.detected_questions.map((qText, i) => (
                      <div
                        key={i}
                        className="rounded-xl bg-white/80 p-2 font-medium text-slate-800 dark:bg-slate-900/60 dark:text-slate-200"
                      >
                        Câu hỏi {i + 1}: {qText}
                      </div>
                    ))}
                  </div>
                )}
            </div>
          )}

          {/* Panel C: Matched Vocabulary Cards (Separated from OCR Text) */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-teal-600 dark:text-teal-400" />
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Từ vựng & Cụm từ khớp từ điển ({filteredVocab.length})
                </h3>
              </div>

              {matchedVocab.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setDrillIdx(0);
                      setDrillAnswer('');
                      setDrillFeedback(null);
                      setDrillMode((m) => (m === 'quiz' ? 'none' : 'quiz'));
                    }}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                      drillMode === 'quiz'
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    Quiz nhanh
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setDrillIdx(0);
                      setDrillAnswer('');
                      setDrillFeedback(null);
                      setDrillMode((m) => (m === 'fill' ? 'none' : 'fill'));
                    }}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                      drillMode === 'fill'
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    Điền từ
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setDrillIdx(0);
                      setDrillAnswer('');
                      setDrillFeedback(null);
                      setDrillMode((m) => (m === 'spelling' ? 'none' : 'spelling'));
                    }}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                      drillMode === 'spelling'
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    Gõ chính tả
                  </button>
                </div>
              )}
            </div>

            {matchedVocab.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative min-w-[180px] flex-1">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                  <input
                    type="text"
                    value={vocabFilter}
                    onChange={(e) => setVocabFilter(e.target.value)}
                    placeholder="Lọc theo từ hoặc nghĩa..."
                    className="w-full rounded-xl border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <select
                  aria-label="Lọc CEFR"
                  value={vocabCefrFilter}
                  onChange={(e) => setVocabCefrFilter(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="">Mọi cấp độ</option>
                  {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) => (
                    <option key={lvl} value={lvl}>
                      {lvl}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Quick Interactive Practice Drills */}
            {drillMode !== 'none' && activeDrillWord && (
              <div className="space-y-3 rounded-2xl border border-teal-200 bg-teal-50/70 p-4 dark:border-teal-800 dark:bg-teal-950/35">
                <div className="flex items-center justify-between text-xs font-extrabold text-teal-900 dark:text-teal-200">
                  <span>
                    Luyện tập từ ảnh ({(drillIdx % filteredVocab.length) + 1}/{filteredVocab.length})
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setDrillIdx((i) => i + 1);
                      setDrillAnswer('');
                      setDrillFeedback(null);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2.5 py-1 text-[11px] font-bold text-white"
                  >
                    <Play className="h-3 w-3" />
                    <span>Câu tiếp</span>
                  </button>
                </div>

                {drillMode === 'quiz' && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                      Từ nào có nghĩa: <span className="font-extrabold">{activeDrillWord.meaning_vi || activeDrillWord.definition_en}</span>?
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {quizChoices.map((ch) => (
                        <button
                          key={ch.word}
                          type="button"
                          onClick={() => checkDrillAnswer(ch.word)}
                          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-xs font-bold hover:border-teal-500 dark:border-slate-700 dark:bg-slate-800"
                        >
                          {ch.word}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {drillMode === 'fill' && (
                  <div className="space-y-2">
                    <p className="text-xs text-slate-700 dark:text-slate-200">
                      Điền từ phù hợp ({activeDrillWord.meaning_vi || activeDrillWord.pos}):{' '}
                      <span className="font-semibold italic">
                        {(activeDrillWord.context_sentence || activeDrillWord.example || `I learned "${activeDrillWord.word}" today.`).replace(
                          new RegExp(activeDrillWord.word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'ig'),
                          '_____'
                        )}
                      </span>
                    </p>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={drillAnswer}
                        onChange={(e) => setDrillAnswer(e.target.value)}
                        placeholder="Gõ từ còn thiếu..."
                        className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                      />
                      <button
                        type="button"
                        onClick={() => checkDrillAnswer(drillAnswer)}
                        className="rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-bold text-white"
                      >
                        Kiểm tra
                      </button>
                    </div>
                  </div>
                )}

                {drillMode === 'spelling' && (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => playOrStopWord(activeDrillWord.word)}
                        className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white"
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                        <span>Nghe & Gõ chính tả</span>
                      </button>
                      <span className="text-xs text-slate-600 dark:text-slate-300">
                        Nghĩa: {activeDrillWord.meaning_vi || activeDrillWord.definition_en}
                      </span>
                    </div>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={drillAnswer}
                        onChange={(e) => setDrillAnswer(e.target.value)}
                        placeholder="Gõ lại từ vừa nghe..."
                        className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                      />
                      <button
                        type="button"
                        onClick={() => checkDrillAnswer(drillAnswer)}
                        className="rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-bold text-white"
                      >
                        Kiểm tra
                      </button>
                    </div>
                  </div>
                )}

                {drillFeedback && (
                  <p
                    className={`text-xs font-bold ${
                      drillFeedback.ok
                        ? 'text-emerald-700 dark:text-emerald-300'
                        : 'text-rose-600 dark:text-rose-300'
                    }`}
                  >
                    {drillFeedback.msg}
                  </p>
                )}
              </div>
            )}

            {filteredVocab.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300/80 p-6 text-center text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400">
                {matchedVocab.length === 0
                  ? 'Hãy tải hoặc chụp một trang sách/tài liệu tiếng Anh rồi bấm "Bắt đầu nhận diện OCR" để trích xuất từ vựng thực tế.'
                  : 'Không có từ nào khớp bộ lọc hiện tại.'}
              </div>
            ) : (
              <div data-testid="ocr-vocab-cards" className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {filteredVocab.map((m) => {
                  const saved = Boolean(addedWords[m.word.toLowerCase()] || m.in_srs);
                  const isPlaying = speakingWord === m.word;
                  const isPhrasal = Boolean(
                    m.is_phrasal || m.match_type === 'phrasal_verb_or_collocation'
                  );
                  const origForm = m.original_form || m.matched_surface;
                  const lemmaNote =
                    m.lemma_note ||
                    (origForm && origForm.toLowerCase() !== m.word.toLowerCase()
                      ? `Từ gốc của "${origForm}"`
                      : '');
                  const defEn = m.meaning_en || m.definition_en || '';
                  const vocabRowId = m.vocab_id ?? (typeof m.id === 'number' ? m.id : undefined);
                  return (
                    <div
                      key={m.word}
                      className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white/85 p-3.5 shadow-sm transition hover:border-indigo-300 dark:border-slate-700/80 dark:bg-slate-800/75"
                    >
                      <div className="space-y-1.5">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <button
                              type="button"
                              onClick={() => onOpenWord(m)}
                              className="text-left text-base font-extrabold text-indigo-700 hover:underline dark:text-sky-300"
                            >
                              {m.word}
                            </button>
                            <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                              {m.pos && (
                                <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-semibold text-slate-600 dark:bg-slate-700 dark:text-slate-300">
                                  {m.pos}
                                </span>
                              )}
                              {m.cefr && (
                                <span className="rounded-md bg-indigo-500/15 px-1.5 py-0.5 font-mono font-bold text-indigo-700 dark:text-indigo-300">
                                  {m.cefr}
                                </span>
                              )}
                              {isPhrasal && (
                                <span className="rounded-md bg-amber-500/15 px-1.5 py-0.5 font-bold text-amber-700 dark:text-amber-300">
                                  Cụm động từ
                                </span>
                              )}
                              {(m.ipa_uk || m.ipa_us) && (
                                <span className="font-mono text-slate-500 dark:text-slate-400">
                                  {accent === 'US' ? m.ipa_us || m.ipa_uk : m.ipa_uk || m.ipa_us}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex shrink-0 items-center gap-1">
                            <button
                              type="button"
                              aria-label={isPlaying ? 'Dừng phát âm' : `Phát âm ${m.word}`}
                              onClick={() => playOrStopWord(m.word)}
                              className={`inline-flex h-7 items-center gap-1 rounded-lg px-2 text-[11px] font-bold ${
                                isPlaying
                                  ? 'bg-rose-600 text-white'
                                  : 'bg-slate-100 text-slate-700 hover:bg-indigo-100 dark:bg-slate-700 dark:text-slate-200'
                              }`}
                            >
                              {isPlaying ? <Square className="h-3 w-3" /> : <Volume2 className="h-3 w-3" />}
                              <span>{isPlaying ? 'Dừng' : 'Nghe'}</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => void onAddWord(m.word, vocabRowId)}
                              className={`inline-flex h-7 items-center gap-1 rounded-lg px-2 text-[11px] font-bold ${
                                saved
                                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                                  : 'bg-indigo-600 text-white hover:bg-indigo-700'
                              }`}
                            >
                              {saved ? <CheckCircle2 className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                              <span>{saved ? 'Đã lưu' : '+SRS'}</span>
                            </button>
                            <button
                              type="button"
                              aria-label={`Ẩn từ ${m.word}`}
                              onClick={() =>
                                setMatchedVocab((prev) => prev.filter((item) => item.word !== m.word))
                              }
                              className="rounded-lg p-1 text-slate-400 hover:text-rose-600"
                            >
                              <X className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>

                        {lemmaNote && (
                          <p className="text-[11px] font-semibold text-teal-700 dark:text-teal-300">
                            {lemmaNote}
                          </p>
                        )}
                        <p className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                          {m.meaning_vi || defEn || 'Xem chi tiết trong từ điển'}
                        </p>
                        {defEn && m.meaning_vi && (
                          <p className="line-clamp-2 text-[11px] text-slate-500 dark:text-slate-400">
                            {defEn}
                          </p>
                        )}
                        {m.context_sentence && (
                          <p className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] italic text-slate-600 dark:bg-slate-900/60 dark:text-slate-300">
                            “{m.context_sentence}”
                          </p>
                        )}
                        {m.collocations && m.collocations.length > 0 && (
                          <p className="text-[10px] text-slate-500 dark:text-slate-400">
                            Collocations: {m.collocations.slice(0, 3).join(' · ')}
                          </p>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
};

export default OcrScannerWorkspace;
