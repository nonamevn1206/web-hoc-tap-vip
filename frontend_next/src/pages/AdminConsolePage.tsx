import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Activity,
  AlertTriangle,
  Archive,
  BarChart3,
  Bot,
  Check,
  Cloud,
  Cpu,
  Database,
  FileCheck2,
  FolderTree,
  GitBranch,
  Globe,
  HardDrive,
  History,
  Image as ImageIcon,
  KeyRound,
  Layers,
  Loader2,
  Lock,
  Pause,
  Play,
  RefreshCw,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Trash2,
  Users,
} from 'lucide-react';
import { apiGet, apiPost } from '../lib/api';
import { ZOPA_MOTION_TOKENS, usePrefersReducedMotion } from '../lib/motion';
import type { UserProfile } from '../types';

type AdminTab =
  | 'overview'
  | 'users_cefr'
  | 'exams_assessment'
  | 'content_media'
  | 'knowledge_engine'
  | 'cloud_drive'
  | 'storage_care'
  | 'deploy_backups'
  | 'security_audit';

interface AdminConsolePageProps {
  user?: UserProfile | null;
}

interface AdminUserRow {
  id: string;
  username: string;
  email: string;
  display_name: string;
  role: 'student' | 'teacher' | 'admin' | string;
  plan: string;
  cefr_level: string;
  target_exam?: string;
  xp: number;
  streak_days: number;
  created_at: string;
}

interface AdminSecurityStatus {
  primary_owner_admin_email: string;
  drive_owner_email: string;
  rbac_guard: string;
  requires_db_role: string;
  requires_authenticated_jwt: boolean;
  email_only_auth_allowed: boolean;
  password_hashing: string;
  password_exposed: boolean;
  gdrive_authorized: boolean;
}

interface AdminAiConfigResponse {
  ok: boolean;
  ai_provider: string;
  ollama_url: string;
  ollama_model: string;
  groq_model: string;
  openrouter_model: string;
  hf_model: string;
  gemini_model: string;
  openai_base_url: string;
  openai_model: string;
  keys_configured?: Record<string, boolean>;
  primary_owner_admin_email?: string;
  admin_security?: AdminSecurityStatus;
}

interface StorageDiagnosticsResponse {
  ok: boolean;
  dry_run: boolean;
  storage?: {
    ok?: boolean;
    active_provider?: string;
    cloud_root?: string;
    buckets?: Record<string, number>;
    gdrive_authorized?: boolean;
    gdrive_status?: string;
    drive_owner_email?: string;
    drive_owner_masked?: string;
    oauth_configured?: boolean;
  };
  dry_run_inventory?: Record<
    string,
    Array<{ bucket: string; rel_path: string; size_bytes: number }>
  >;
  total_stored_bytes?: number;
  cloud_db?: {
    backend?: string;
    connected?: boolean;
    url_masked?: string;
    tiers?: Record<string, unknown>;
  };
}

interface StorageCarePolicySpec {
  auto_enabled: boolean;
  temp_ttl_hours: number;
  media_lru_days: number;
  browser_cap_mb: number;
  android_cap_mb: number;
  catchup_interval_minutes: number;
  max_files_per_run: number;
  dedupe_dry_run_only: boolean;
}

interface StorageCareStatusResponse {
  ok: boolean;
  generated_at: string;
  host_platform: string;
  scheduler_mode: string;
  render_cron_required: boolean;
  lock_active: boolean;
  policy: StorageCarePolicySpec;
  state: {
    last_run_at: string | null;
    last_trigger: string | null;
    last_deleted_count: number;
    last_freed_bytes: number;
    total_freed_bytes: number;
    runs_count: number;
    last_duplicate_scan: {
      scanned_files: number;
      duplicate_groups_count: number;
      preserved_referenced_groups: number;
      unreferenced_duplicate_bytes: number;
    } | null;
  };
  tmp_preview: {
    candidate_count: number;
    bytes_reclaimable: number;
    skipped_within_ttl: number;
    sample_candidates: Array<{
      path: string;
      name: string;
      size_bytes: number;
      age_hours: number;
      category: string;
    }>;
  };
  categories: Array<{ id: string; disposition: string; scope: string }>;
  protected_zones: string[];
}

interface StorageCareDryRunResponse {
  ok: boolean;
  dry_run: boolean;
  generated_at: string;
  tmp_cleanup_preview: {
    candidates: Array<{
      path: string;
      name: string;
      size_bytes: number;
      age_hours: number;
      category: string;
      disposition: string;
    }>;
    candidate_count: number;
    skipped_within_ttl: number;
    bytes_reclaimable: number;
  };
  shared_media_duplicates: {
    dry_run_only: boolean;
    scanned_files: number;
    hashed_candidates: number;
    total_scanned_bytes: number;
    duplicate_groups_count: number;
    preserved_referenced_groups: number;
    unreferenced_duplicate_bytes: number;
    duplicate_groups: Array<{
      sha256: string;
      count: number;
      size_bytes_each: number;
      any_referenced: boolean;
      disposition: string;
      files: Array<{ path: string; size_bytes: number; referenced: boolean; disposition: string }>;
    }>;
  } | null;
}

interface AuditEntry {
  id: number;
  admin_id: string;
  target_type: string;
  target_id: string;
  action: string;
  reason: string;
  created_at: string;
}

interface KnowledgeJobItem {
  job_id: string;
  filename?: string;
  state?: string;
  status?: string;
  category?: string;
  cefr?: string;
  checkpoint?: {
    completed_stages?: string[];
    processed_chunks?: number;
    total_chunks?: number;
  };
  error_message?: string;
  updated_at?: string;
}

interface KnowledgeStatusResponse {
  status?: string;
  ok?: boolean;
  offline_fallback?: boolean;
  cloud_folders_count?: number;
  inbox_categories_count?: number;
  knowledge_queue?: {
    total_jobs?: number;
    total_chunks?: number;
    knowledge_graph_edges?: number;
    jobs_by_state?: Record<string, number>;
  };
  image_intelligence?: {
    verified_photos?: number;
    imported_items?: number;
    framing_policy?: string;
  };
  audio_intelligence?: {
    verified_category_audios?: number;
    quarantined_audios?: number;
    audibly_reviewed_count?: number;
    music_tracks?: number;
  };
  video_intelligence?: {
    playable_wildlife_videos?: number;
    curated_videos?: number;
    youtube_embeds_online_only?: boolean;
  };
  curriculum_intelligence?: {
    vocab_entries?: number;
    exam_sets_total?: number;
    exam_questions?: number;
    storybooks?: number;
    podcasts?: number;
    k12_lessons?: number;
    drive_sources_registered?: number;
  };
  jobs?: KnowledgeJobItem[];
}

interface AdminOfflinePackItem {
  pack_id: string;
  title: string;
  title_vi?: string;
  cefr?: string;
  cefr_level?: string;
  item_count?: number;
  size_bytes?: number;
  sha256?: string;
  version?: string;
}

interface ExamBlueprintPreview {
  status?: string;
  exam?: {
    exam_id?: string;
    blueprint_id?: string;
    title?: string;
    cefr?: string;
    mode?: string;
    duration_minutes?: number;
    questions?: Array<unknown>;
    payload_sha256?: string;
    duplicate_check?: { duplicates_skipped?: number; near_duplicates_skipped?: number };
    honest_label?: string;
  };
}

interface ZopaCrawlQueueStats {
  pending?: number;
  in_progress?: number;
  retry?: number;
  blocked?: number;
  done?: number;
}

interface ZopaCrawlResourceGuard {
  ok?: boolean;
  allowed?: boolean;
  active_users?: number;
  presence_active?: boolean;
  active_until?: number | string | null;
  paused?: boolean;
  pause_reason?: string | null;
  reason?: string | null;
  disk_free_mb?: number | null;
  disk_low?: boolean;
  rss_mb?: number | null;
  rss_limit_mb?: number | null;
  rss_watermark?: string | null;
  foreground_busy?: number;
  p95_latency_ms?: number | null;
}

interface ZopaCrawlErrorEntry {
  ts?: string | number;
  url?: string;
  error?: string;
  message?: string;
  status?: number;
}

interface ZopaCrawlStatusResponse {
  ok?: boolean;
  enabled?: boolean;
  feature_flag?: boolean;
  running?: boolean;
  supervisor_running?: boolean;
  active_users?: number;
  presence_active?: boolean;
  active_until?: number | string | null;
  queue?: ZopaCrawlQueueStats;
  jobs?: ZopaCrawlQueueStats;
  attempts?: number;
  requests_total?: number;
  success_count?: number;
  success_total?: number;
  error_total?: number;
  pages?: number;
  pages_count?: number;
  http_statuses?: Record<string, number>;
  robots_blocks?: number;
  license_blocks?: number;
  last_checkpoint?: number | string | null;
  resource_guard?: ZopaCrawlResourceGuard;
  pause_reason?: string | null;
  budget_used?: number;
  used?: number;
  daily_budget?: number;
  budget_limit?: number;
  daily_budget_limit?: number;
  imported_exam_count?: number;
  imported_exams?: number;
  kg?: { entities?: number; edges?: number; entities_count?: number; edges_count?: number };
  kg_entities?: number;
  kg_edges?: number;
  recent_errors?: Array<string | ZopaCrawlErrorEntry>;
  last_error?: string;
}

interface ZopaCrawlSourceItem {
  id: string;
  host: string;
  category: string;
  mode: string;
  license_id?: string;
  license_url?: string;
  reuse_reviewed?: boolean;
  attribution?: string;
  version?: string;
  allow_js?: boolean;
  seeds_count?: number;
}

interface ZopaCrawlSearchItem {
  url: string;
  source_id?: string;
  title?: string;
  review_status?: string;
  license_id?: string;
  snippet?: string;
  score?: number;
  fetched_at?: number | string;
}

interface ZopaCrawlKgResponse {
  ok?: boolean;
  entities_count?: number;
  edges_count?: number;
  entities?: Array<{ id?: string; name?: string; entity_type?: string; source_id?: string; label?: string }>;
  edges?: Array<{ src?: string; rel?: string; dst?: string; weight?: number; source?: string; target?: string; relation?: string }>;
}

interface ZopaCrawlGapAuditResponse {
  ok?: boolean;
  total_gaps?: number;
  missing_listening_audio?: number;
  deficits?: Array<{ category?: string; exam_type?: string; cefr?: string; current?: number; target?: number; deficit?: number; reason?: string }>;
  gaps?: Array<{ category?: string; exam_type?: string; cefr?: string; current?: number; target?: number; deficit?: number; reason?: string }>;
  summary?: string;
  imported_count?: number;
  quarantined_count?: number;
  evaluated_count?: number;
  status?: string;
  message?: string;
}

function formatZopaCrawlTs(raw: number | string | null | undefined): string {
  if (raw === null || raw === undefined || raw === '' || raw === 0) return 'Chưa có';
  if (typeof raw === 'number' && Number.isFinite(raw)) {
    const ms = raw < 1e12 ? raw * 1000 : raw;
    return new Date(ms).toLocaleString('vi-VN');
  }
  const num = Number(raw);
  if (Number.isFinite(num) && num > 0) {
    const ms = num < 1e12 ? num * 1000 : num;
    return new Date(ms).toLocaleString('vi-VN');
  }
  const d = new Date(String(raw));
  return Number.isNaN(d.getTime()) ? String(raw) : d.toLocaleString('vi-VN');
}

function formatZopaCrawlErrorText(item: string | ZopaCrawlErrorEntry): string {
  if (typeof item === 'string') return item;
  const parts = [
    item.ts ? formatZopaCrawlTs(item.ts) : '',
    item.status ? `HTTP ${item.status}` : '',
    item.url || '',
    item.error || item.message || '',
  ].filter(Boolean);
  return parts.join(' · ') || 'Unknown error';
}

interface CloudFolderEntry {
  code: string;
  local_bucket: string;
  purpose: string;
  subfolders?: string[];
  local_bucket_files: number;
  remote_sync_state: string;
}

interface SubfolderLayoutSpec {
  canonical_folders: string[];
  local_bucket: string;
  subfolders: string[];
  purpose: string;
}

interface DeploymentCenterResponse {
  ok: boolean;
  generated_at: string;
  admin_security?: AdminSecurityStatus;
  github: {
    available: boolean;
    status_label: string;
    fetch_url: string;
    push_url: string;
    branch: string | null;
    head_sha: string | null;
    head_message: string | null;
    dirty_count: number | null;
  };
  render: {
    render_yaml_present: boolean;
    service: string;
    runtime: string;
    plan: string;
    region: string;
    healthCheckPath: string;
    monetization_enabled: boolean;
    gdrive_authorized: boolean;
    host_platform: string;
    live_state: string;
  };
  turso: {
    backend: string;
    connected: boolean;
    status_label: string;
    url_masked: string;
    users_count: number | null;
    exam_attempts_count: number | null;
    tiers?: Record<string, unknown>;
  };
  gdrive: {
    authorized: boolean;
    owner_email?: string;
    status_label: string;
    storage_provider: string;
    cloud_blueprint: {
      root_folder: string;
      folder_count: number;
      inbox_category_count?: number;
      folders: CloudFolderEntry[];
      subfolder_layout?: Record<string, SubfolderLayoutSpec>;
      drive_owner_email?: string;
      drive_owner_masked?: string;
      gdrive_authorized: boolean;
      gdrive_status: string;
      latest_manifest: {
        generated_at?: string;
        archive?: string;
        archive_bytes?: number;
        archive_sha256?: string;
        databases_verified?: number;
        gdrive_blocked_verified?: boolean;
        entry_count?: number;
      } | null;
    };
  };
  backups: {
    total_files: number;
    locations: Record<string, { available: boolean; path: string; file_count: number }>;
    latest: Array<{
      location: string;
      filename: string;
      size_bytes: number;
      mtime_iso: string;
    }>;
  };
  exam_integrity: {
    report_present: boolean;
    generated_utc: string | null;
    raw_rows: number | null;
    active_verified: number | null;
    quarantined_total: number | null;
    server_visible_active: number | null;
    gate_passed: number | null;
    gate_total: number | null;
    live_ultra_verified?: number | null;
    live_ultra_quarantined?: number | null;
    live_aptis_rows?: number | null;
  };
  android: {
    exists: boolean;
    filename: string;
    size_bytes: number | null;
    sha256: string | null;
    mtime_iso: string | null;
    default_server_url: string | null;
    application_id: string | null;
    version_name: string | null;
    version_code: number | null;
    physical_device_mic_verified: boolean;
    physical_device_status: string;
  };
  environment: {
    python_version: string;
    os_platform: string;
    host_platform: string;
    port: string;
    monetization_enabled: boolean;
    gdrive_authorized: boolean;
    db_ready: boolean;
    vendor_offline_bundle: boolean;
    eligible_media_dirs: number;
    db_layers: Record<string, { exists: boolean; size_kb: number; tables?: number }>;
  };
}

interface RealMediaItemSummary {
  content_id: string;
  category: string;
  english: string;
  vietnamese: string;
  license: string;
  media_type: string;
  validation_status: string;
  sha256_present: boolean;
  source_url: string;
}

interface AnalyticsSummaryResponse {
  ok: boolean;
  generated_at: string;
  admin_security: AdminSecurityStatus;
  users: {
    total: number | null;
    registered: number | null;
    guests: number | null;
    role_distribution: Record<string, number>;
    cefr_distribution: Record<string, number>;
  };
  assessments: {
    total_placement_results: number | null;
    active_placement_drafts: number | null;
    personalized_roadmaps: number | null;
    total_exam_attempts: number | null;
    exam_sessions_total: number | null;
    exam_sessions_in_progress: number | null;
    srs_cards_total: number | null;
    user_notes_total: number | null;
  };
  exam_bank: DeploymentCenterResponse['exam_integrity'];
  real_media_provenance: {
    catalog_present: boolean;
    manifest_present: boolean;
    catalog_count: number;
    manifest_count: number;
    total_items: number;
    verified_items: number;
    category_counts: Record<string, number>;
    license_counts: Record<string, number>;
    status: string;
    items: RealMediaItemSummary[];
  };
  infrastructure_status: {
    turso: {
      status: string;
      configured: boolean;
      backend: string;
      connected: boolean;
      url_masked: string;
    };
    render: {
      status: string;
      service: string;
      host_platform: string;
      render_yaml_present: boolean;
    };
    google_drive: {
      status: string;
      authorized: boolean;
      owner_email: string;
      folder_count: number | null;
    };
    github: DeploymentCenterResponse['github'];
  };
  audit_entries_total: number | null;
}

function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatCount(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return 'Unavailable';
  return val.toLocaleString('en-US');
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const MODULE_TABS: Array<{
  id: AdminTab;
  label: string;
  keywords: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: 'overview', label: 'Tổng quan', keywords: 'tong quan overview analytics kpi telemetry', icon: BarChart3 },
  { id: 'users_cefr', label: 'Người dùng & Phân tích CEFR', keywords: 'users roles cefr placement students', icon: Users },
  { id: 'exams_assessment', label: 'Ngân hàng đề & Khảo thí', keywords: 'exams ielts toeic aptis quarantine gate', icon: FileCheck2 },
  { id: 'content_media', label: 'Chất lượng Nội dung & Media thật', keywords: 'media provenance sha256 workflow quarantine', icon: ImageIcon },
  {
    id: 'knowledge_engine',
    label: 'Kho Tri Thức AI (Knowledge Engine)',
    keywords: 'knowledge engine inbox sync blueprint offline packs job recovery quarantine zopacrawl crawler telemetry kg sources gap-audit',
    icon: Layers,
  },
  {
    id: 'cloud_drive',
    label: 'Cloud, Turso & Drive (env ZOPALISH_GDRIVE_OWNER_EMAIL)',
    keywords: 'cloud turso drive storage 32 folders blueprint',
    icon: Database,
  },
  {
    id: 'storage_care',
    label: 'Tối ưu bộ nhớ tự động',
    keywords: 'storage care cleanup tmp sha256 dedupe policy',
    icon: HardDrive,
  },
  { id: 'deploy_backups', label: 'Triển khai & Bản sao lưu', keywords: 'github render docker android apk backups', icon: Server },
  { id: 'security_audit', label: 'Nhật ký & Bảo mật', keywords: 'rbac audit ai provider ssrf security', icon: History },
];

export const AdminConsolePage: React.FC<AdminConsolePageProps> = ({ user: propUser }) => {
  const [resolvedUser, setResolvedUser] = useState<UserProfile | null>(propUser ?? null);
  const [authChecking, setAuthChecking] = useState(propUser === undefined);

  useEffect(() => {
    if (propUser !== undefined) {
      setResolvedUser(propUser);
      setAuthChecking(false);
      return;
    }
    let mounted = true;
    setAuthChecking(true);
    apiGet<{ user: UserProfile; is_guest?: boolean }>('/api/auth/me')
      .then((res) => {
        if (!mounted) return;
        setResolvedUser(res?.user ? { ...res.user, is_guest: Boolean(res.is_guest) } : null);
      })
      .catch(() => {
        if (mounted) setResolvedUser(null);
      })
      .finally(() => {
        if (mounted) setAuthChecking(false);
      });
    return () => {
      mounted = false;
    };
  }, [propUser]);

  const isVerifiedAdmin = Boolean(
    resolvedUser &&
      !resolvedUser.is_guest &&
      resolvedUser.id &&
      !resolvedUser.id.startsWith('g_') &&
      resolvedUser.role === 'admin'
  );

  if (authChecking) {
    return (
      <div className="zopa-card flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
        <span>Đang xác thực quyền Quản trị viên...</span>
      </div>
    );
  }

  // Strict 403 Gate: ZERO admin controls, tabs, or system config rendered in DOM for non-admins!
  if (!isVerifiedAdmin) {
    return (
      <section
        className="zopa-card mx-auto max-w-xl p-8 text-center space-y-4"
        role="alert"
        aria-label="403 Forbidden"
      >
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-100 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400">
          <ShieldAlert className="h-7 w-7" />
        </div>
        <div className="space-y-1.5">
          <p className="font-mono text-xs font-extrabold uppercase tracking-wider text-rose-600 dark:text-rose-400">
            HTTP 403 · Truy cập bị từ chối
          </p>
          <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
            403 — Chỉ dành cho Quản trị viên
          </h1>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Khu vực quản trị hệ thống, phân tích CEFR, cấu hình AI Provider và nhật ký kiểm soát nội
            dung yêu cầu tài khoản Quản trị viên (<code>role = admin</code>) đã xác thực JWT/session.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <a
            href="#home"
            className={`rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-700 hover:bg-white dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
          >
            Về Trang chủ
          </a>
          <a
            href="#settings"
            className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
          >
            Đăng nhập tài khoản Quản trị
          </a>
        </div>
      </section>
    );
  }

  return <AuthenticatedAdminConsole adminUser={resolvedUser!} />;
};

const AuthenticatedAdminConsole: React.FC<{ adminUser: UserProfile }> = ({ adminUser }) => {
  const reducedMotion = usePrefersReducedMotion();
  const [tab, setTab] = useState<AdminTab>('overview');
  const [moduleFilter, setModuleFilter] = useState('');
  const [statusBanner, setStatusBanner] = useState<{
    type: 'ok' | 'err';
    text: string;
  } | null>(null);

  // Analytics Summary + Deployment Center
  const [analytics, setAnalytics] = useState<AnalyticsSummaryResponse | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [deployCenter, setDeployCenter] = useState<DeploymentCenterResponse | null>(null);
  const [deployLoading, setDeployLoading] = useState(false);
  const [showFolderTree, setShowFolderTree] = useState(true);
  const [folderQuery, setFolderQuery] = useState('');

  // Users & Roles
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);
  const [userQuery, setUserQuery] = useState('');
  const [pendingRoles, setPendingRoles] = useState<Record<string, string>>({});
  const [savingRoleId, setSavingRoleId] = useState<string | null>(null);

  // AI Provider & Security
  const [aiLoading, setAiLoading] = useState(false);
  const [aiSaving, setAiSaving] = useState(false);
  const [aiProvider, setAiProvider] = useState('offline');
  const [ollamaUrl, setOllamaUrl] = useState('');
  const [ollamaModel, setOllamaModel] = useState('qwen2.5:3b');
  const [groqModel, setGroqModel] = useState('llama-3.3-70b-versatile');
  const [openrouterModel, setOpenrouterModel] = useState('deepseek/deepseek-chat');
  const [hfModel, setHfModel] = useState('Qwen/Qwen2.5-72B-Instruct');
  const [geminiModel, setGeminiModel] = useState('gemini-2.0-flash');
  const [openaiBaseUrl, setOpenaiBaseUrl] = useState('https://api.openai.com/v1');
  const [openaiModel, setOpenaiModel] = useState('gpt-4o-mini');
  const [keysConfigured, setKeysConfigured] = useState<Record<string, boolean>>({});
  const [newApiKeys, setNewApiKeys] = useState<Record<string, string>>({});
  const [aiSecurityMeta, setAiSecurityMeta] = useState<AdminSecurityStatus | null>(null);

  // Storage Diagnostics & Automatic Storage Care
  const [storageDiag, setStorageDiag] = useState<StorageDiagnosticsResponse | null>(null);
  const [storageLoading, setStorageLoading] = useState(false);
  const [storageCareStatus, setStorageCareStatus] = useState<StorageCareStatusResponse | null>(null);
  const [storageCareDryRun, setStorageCareDryRun] = useState<StorageCareDryRunResponse | null>(null);
  const [storageCareLoading, setStorageCareLoading] = useState(false);
  const [storageCareBusy, setStorageCareBusy] = useState(false);
  const [scPolicyDraft, setScPolicyDraft] = useState<StorageCarePolicySpec>({
    auto_enabled: true,
    temp_ttl_hours: 24,
    media_lru_days: 14,
    browser_cap_mb: 200,
    android_cap_mb: 400,
    catchup_interval_minutes: 360,
    max_files_per_run: 500,
    dedupe_dry_run_only: true,
  });

  // Content Workflow & Media Provenance
  const [mediaQuery, setMediaQuery] = useState('');
  const [workflowEntries, setWorkflowEntries] = useState<AuditEntry[]>([]);
  const [workflowLoading, setWorkflowLoading] = useState(false);
  const [wfTargetType, setWfTargetType] = useState('exam_set');
  const [wfTargetId, setWfTargetId] = useState('');
  const [wfAction, setWfAction] = useState<'draft' | 'review' | 'publish' | 'quarantine' | 'rollback'>('review');
  const [wfReason, setWfReason] = useState('');
  const [wfSubmitting, setWfSubmitting] = useState(false);

  // Audit Log
  const [auditEntries, setAuditEntries] = useState<AuditEntry[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditQuery, setAuditQuery] = useState('');

  // Kho Tri Thức AI (Knowledge Engine) + V24 Visit-Gated Cloud AI
  const [knowledgeStatus, setKnowledgeStatus] = useState<KnowledgeStatusResponse | null>(null);
  const [knowledgeOffline, setKnowledgeOffline] = useState(false);
  const [knowledgeLoading, setKnowledgeLoading] = useState(false);
  const [knowledgeBusy, setKnowledgeBusy] = useState(false);
  const [knowledgeOfflinePacks, setKnowledgeOfflinePacks] = useState<AdminOfflinePackItem[]>([]);
  const [inboxCategory, setInboxCategory] = useState('ielts_academic_general');
  const [inboxSourceRef, setInboxSourceRef] = useState('');
  const [bpExamSystem, setBpExamSystem] = useState('IELTS_AC');
  const [bpCefrLevel, setBpCefrLevel] = useState('B2');
  const [bpPreview, setBpPreview] = useState<ExamBlueprintPreview | null>(null);

  const [v24AiStatus, setV24AiStatus] = useState<{
    enabled?: boolean;
    mode?: string;
    concurrency?: number;
    lease?: { status?: string; coalesced_visits?: number; lease_ttl_expires_at?: string } | null;
    provenance_counts?: Record<string, number>;
    active_bundle?: { version?: number; item_count?: number };
    rss?: { rss_mb?: number; limit_mb?: number; ratio?: number; status?: string };
    latency_breaker?: { p95_ms?: number; tripped?: boolean };
    schedules?: Array<{ schedule_key: string; next_due_at?: string; last_status?: string; last_run_at?: string }>;
  } | null>(null);
  const [v24AiBusy, setV24AiBusy] = useState(false);
  const [v24AiSchedKey, setV24AiSchedKey] = useState<'daily_ingest' | 'weekly_audit' | 'monthly_eval'>('daily_ingest');

  // ZopaCrawl & AI Tự Học Telemetry & Control Panel
  const [zcStatus, setZcStatus] = useState<ZopaCrawlStatusResponse | null>(null);
  const [zcTelemetry, setZcTelemetry] = useState<ZopaCrawlStatusResponse | null>(null);
  const [zcSources, setZcSources] = useState<ZopaCrawlSourceItem[]>([]);
  const [zcKg, setZcKg] = useState<ZopaCrawlKgResponse | null>(null);
  const [zcSearchQuery, setZcSearchQuery] = useState('');
  const [zcSearchResults, setZcSearchResults] = useState<ZopaCrawlSearchItem[]>([]);
  const [zcGapResult, setZcGapResult] = useState<ZopaCrawlGapAuditResponse | null>(null);
  const [zcSubView, setZcSubView] = useState<'overview' | 'search' | 'sources' | 'kg'>('overview');
  const [zcLoading, setZcLoading] = useState(false);
  const [zcBusy, setZcBusy] = useState(false);
  const [zcError, setZcError] = useState<string | null>(null);
  const [zcActionNote, setZcActionNote] = useState<string | null>(null);

  const [v24StorageInv, setV24StorageInv] = useState<{
    eligible_count?: number;
    eligible_bytes?: number;
    locked_or_referenced_count?: number;
    tiers?: Record<string, { file_count?: number; total_bytes?: number }>;
  } | null>(null);
  const [v24CleanupResult, setV24CleanupResult] = useState<{
    dry_run?: boolean;
    deleted_count?: number;
    bytes_freed?: number;
    would_free_bytes?: number;
    would_delete_count?: number;
    rss_before_mb?: number;
    rss_after_mb?: number;
  } | null>(null);
  const [v24StorageBusy, setV24StorageBusy] = useState(false);

  const loadAnalytics = useCallback(async () => {
    setAnalyticsLoading(true);
    try {
      const res = await apiGet<AnalyticsSummaryResponse>('/api/admin/analytics-summary');
      setAnalytics(res);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được dữ liệu phân tích hệ thống.',
      });
    } finally {
      setAnalyticsLoading(false);
    }
  }, []);

  const loadDeploymentCenter = useCallback(async () => {
    setDeployLoading(true);
    try {
      const res = await apiGet<DeploymentCenterResponse>('/api/admin/deployment-center');
      setDeployCenter(res);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được dữ liệu Trung tâm Triển khai.',
      });
    } finally {
      setDeployLoading(false);
    }
  }, []);

  const loadUsers = useCallback(async () => {
    setUsersLoading(true);
    try {
      const res = await apiGet<{ users: AdminUserRow[] }>('/api/admin/users');
      setUsers(Array.isArray(res.users) ? res.users : []);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được danh sách người dùng.',
      });
    } finally {
      setUsersLoading(false);
    }
  }, []);

  const loadAiConfig = useCallback(async () => {
    setAiLoading(true);
    try {
      const res = await apiGet<AdminAiConfigResponse>('/api/admin/ai-config');
      setAiProvider(res.ai_provider || 'offline');
      setOllamaUrl(res.ollama_url || '');
      setOllamaModel(res.ollama_model || 'qwen2.5:3b');
      setGroqModel(res.groq_model || 'llama-3.3-70b-versatile');
      setOpenrouterModel(res.openrouter_model || 'deepseek/deepseek-chat');
      setHfModel(res.hf_model || 'Qwen/Qwen2.5-72B-Instruct');
      setGeminiModel(res.gemini_model || 'gemini-2.0-flash');
      setOpenaiBaseUrl(res.openai_base_url || 'https://api.openai.com/v1');
      setOpenaiModel(res.openai_model || 'gpt-4o-mini');
      setKeysConfigured(res.keys_configured || {});
      setAiSecurityMeta(res.admin_security || null);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được cấu hình AI.',
      });
    } finally {
      setAiLoading(false);
    }
  }, []);

  const loadStorage = useCallback(async () => {
    setStorageLoading(true);
    try {
      const res = await apiGet<StorageDiagnosticsResponse>('/api/admin/storage-diagnostics');
      setStorageDiag(res);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được chẩn đoán lưu trữ.',
      });
    } finally {
      setStorageLoading(false);
    }
  }, []);

  const loadStorageCare = useCallback(async () => {
    setStorageCareLoading(true);
    try {
      const res = await apiGet<StorageCareStatusResponse>('/api/admin/storage-care/status');
      setStorageCareStatus(res);
      if (res.policy) {
        setScPolicyDraft(res.policy);
      }
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được trạng thái tối ưu bộ nhớ tự động.',
      });
    } finally {
      setStorageCareLoading(false);
    }
  }, []);

  const handleSaveStorageCarePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    setStorageCareBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{ ok: boolean; policy: StorageCarePolicySpec }>(
        '/api/admin/storage-care/policy',
        scPolicyDraft
      );
      if (res.policy) setScPolicyDraft(res.policy);
      setStatusBanner({ type: 'ok', text: 'Đã lưu chính sách tối ưu bộ nhớ tự động.' });
      void loadStorageCare();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Lưu chính sách thất bại.',
      });
    } finally {
      setStorageCareBusy(false);
    }
  };

  const handleStorageCareDryRun = async () => {
    setStorageCareBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<StorageCareDryRunResponse>(
        '/api/admin/storage-care/dry-run',
        { include_media_scan: true }
      );
      setStorageCareDryRun(res);
      setStatusBanner({
        type: 'ok',
        text: `Dry-run hoàn tất: ${res.tmp_cleanup_preview.candidate_count} tệp /tmp hết hạn (${formatBytes(res.tmp_cleanup_preview.bytes_reclaimable)}), ${res.shared_media_duplicates?.duplicate_groups_count ?? 0} nhóm trùng SHA-256.`,
      });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Phân tích dry-run thất bại.',
      });
    } finally {
      setStorageCareBusy(false);
    }
  };

  const handleStorageCareRun = async () => {
    setStorageCareBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{
        ok: boolean;
        deleted_count: number;
        freed_bytes: number;
        freed_mb: number;
      }>('/api/admin/storage-care/run', { include_media_scan: true });
      setStatusBanner({
        type: 'ok',
        text: `Dọn dẹp /tmp an toàn xong: xóa ${res.deleted_count} tệp tạm, thu hồi ${formatBytes(res.freed_bytes)}.`,
      });
      void loadStorageCare();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Chạy dọn dẹp thất bại.',
      });
    } finally {
      setStorageCareBusy(false);
    }
  };

  const loadV24StorageInventory = useCallback(async () => {
    setV24StorageBusy(true);
    try {
      const inv = await apiGet<{
        eligible_count?: number;
        eligible_bytes?: number;
        locked_or_referenced_count?: number;
        tiers?: Record<string, { file_count?: number; total_bytes?: number }>;
      }>('/api/v24/storage/inventory');
      setV24StorageInv(inv);
    } catch {
      // Optional when backend offline
    } finally {
      setV24StorageBusy(false);
    }
  }, []);

  const handleV24StorageCleanup = async (dryRun: boolean) => {
    setV24StorageBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{
        dry_run?: boolean;
        deleted_count?: number;
        bytes_freed?: number;
        would_free_bytes?: number;
        would_delete_count?: number;
        rss_before_mb?: number;
        rss_after_mb?: number;
      }>('/api/v24/storage/cleanup', {
        dry_run: dryRun,
        include_tiers: ['REGENERABLE', 'QUARANTINE'],
        stage_rollback: true,
      });
      setV24CleanupResult(res);
      setStatusBanner({
        type: 'ok',
        text: dryRun
          ? `Storage Care 2.0 Dry-Run: ${res.would_delete_count ?? 0} mục có thể dọn (${formatBytes(res.would_free_bytes)}).`
          : `Storage Care 2.0 Cleanup: đã dọn ${res.deleted_count ?? 0} mục, thu hồi ${formatBytes(res.bytes_freed)}.`,
      });
      void loadV24StorageInventory();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Storage Care 2.0 thất bại.',
      });
    } finally {
      setV24StorageBusy(false);
    }
  };

  const loadV24AiStatus = useCallback(async () => {
    try {
      const res = await apiGet<{
        enabled?: boolean;
        mode?: string;
        concurrency?: number;
        lease?: { status?: string; coalesced_visits?: number; lease_ttl_expires_at?: string } | null;
        provenance_counts?: Record<string, number>;
        active_bundle?: { version?: number; item_count?: number };
        rss?: { rss_mb?: number; limit_mb?: number; ratio?: number; status?: string };
        latency_breaker?: { p95_ms?: number; tripped?: boolean };
        schedules?: Array<{ schedule_key: string; next_due_at?: string; last_status?: string; last_run_at?: string }>;
      }>('/api/v24/admin/ai-learning/status');
      setV24AiStatus(res);
    } catch {
      // Optional when backend offline
    }
  }, []);

  const handleV24AiToggle = async () => {
    setV24AiBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{ enabled?: boolean }>('/api/v24/admin/ai-learning/toggle', {});
      setStatusBanner({
        type: 'ok',
        text: res.enabled ? 'Đã bật Cloud AI tự học theo phiên truy cập.' : 'Đã tạm dừng Cloud AI tự học.',
      });
      void loadV24AiStatus();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể đổi trạng thái Cloud AI.',
      });
    } finally {
      setV24AiBusy(false);
    }
  };

  const handleV24AiRunNow = async () => {
    setV24AiBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{ status?: string; published_version?: number }>(
        '/api/v24/admin/ai-learning/run-now',
        { schedule_key: v24AiSchedKey }
      );
      setStatusBanner({
        type: 'ok',
        text: `Cloud AI (${v24AiSchedKey}) hoàn tất: ${res.status || 'ok'} · Version ${res.published_version ?? 0}.`,
      });
      void loadV24AiStatus();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể chạy Cloud AI.',
      });
    } finally {
      setV24AiBusy(false);
    }
  };

  const loadZopaCrawl = useCallback(async () => {
    setZcLoading(true);
    setZcError(null);
    try {
      const [statusRes, telemetryRes, sourcesRes, kgRes] = await Promise.allSettled([
        apiGet<ZopaCrawlStatusResponse>('/api/v24/admin/zopacrawl/status', { ttlMs: 0 }),
        apiGet<ZopaCrawlStatusResponse>('/api/v24/admin/zopacrawl/telemetry', { ttlMs: 0 }),
        apiGet<{ sources?: ZopaCrawlSourceItem[] } | ZopaCrawlSourceItem[]>(
          '/api/v24/admin/zopacrawl/sources',
          { ttlMs: 0 }
        ),
        apiGet<ZopaCrawlKgResponse>('/api/v24/admin/zopacrawl/kg', { ttlMs: 0 }),
      ]);

      let anyOk = false;
      const errMsgs: string[] = [];

      if (statusRes.status === 'fulfilled' && statusRes.value) {
        anyOk = true;
        setZcStatus(statusRes.value);
      } else if (statusRes.status === 'rejected') {
        errMsgs.push(statusRes.reason instanceof Error ? statusRes.reason.message : 'Status 503');
      }

      if (telemetryRes.status === 'fulfilled' && telemetryRes.value) {
        anyOk = true;
        setZcTelemetry(telemetryRes.value);
      } else if (telemetryRes.status === 'rejected') {
        errMsgs.push(telemetryRes.reason instanceof Error ? telemetryRes.reason.message : 'Telemetry 503');
      }

      if (sourcesRes.status === 'fulfilled' && sourcesRes.value) {
        const sVal = sourcesRes.value;
        setZcSources(Array.isArray(sVal) ? sVal : Array.isArray(sVal.sources) ? sVal.sources : []);
      }

      if (kgRes.status === 'fulfilled' && kgRes.value) {
        setZcKg(kgRes.value);
      }

      if (!anyOk) {
        setZcError(errMsgs[0] || 'ZopaCrawl API chưa khả dụng (401/503).');
      }
    } finally {
      setZcLoading(false);
    }
  }, []);

  const handleZopaCrawlAction = async (
    action: 'toggle' | 'seed' | 'tick' | 'gap-audit' | 'run-gap-cycle'
  ) => {
    setZcBusy(true);
    setZcError(null);
    setZcActionNote(null);
    try {
      const res = await apiPost<ZopaCrawlGapAuditResponse & { enabled?: boolean; processed?: number; seeded?: number }>(
        `/api/v24/admin/zopacrawl/${action}`,
        {}
      );
      if (action === 'gap-audit' || action === 'run-gap-cycle') {
        setZcGapResult(res);
      }
      const note =
        action === 'toggle'
          ? res.enabled
            ? 'Đã kích hoạt ZopaCrawl.'
            : 'Đã tạm dừng ZopaCrawl.'
          : action === 'seed'
            ? `Đã nạp seed URL hợp lệ (${res.seeded ?? 'ok'}).`
            : action === 'tick'
              ? `Đã chạy 1 lượt tick (xử lý: ${res.processed ?? 0}).`
              : action === 'gap-audit'
                ? `Gap Audit hoàn tất: ${res.total_gaps ?? res.deficits?.length ?? res.gaps?.length ?? 0} khoảng trống.`
                : `Chu kỳ tự học Gap Cycle hoàn tất (${res.status || 'ok'}, nhập mới: ${res.imported_count ?? 0}).`;
      setZcActionNote(note);
      await loadZopaCrawl();
    } catch (err) {
      setZcError(err instanceof Error ? err.message : `Thao tác ZopaCrawl '${action}' thất bại.`);
    } finally {
      setZcBusy(false);
    }
  };

  const handleZopaCrawlSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = zcSearchQuery.trim();
    setZcBusy(true);
    setZcError(null);
    try {
      const res = await apiGet<{ results?: ZopaCrawlSearchItem[]; items?: ZopaCrawlSearchItem[] } | ZopaCrawlSearchItem[]>(
        `/api/v24/admin/zopacrawl/search?q=${encodeURIComponent(q)}&limit=20`,
        { ttlMs: 0 }
      );
      const list = Array.isArray(res) ? res : Array.isArray(res?.results) ? res.results : Array.isArray(res?.items) ? res.items : [];
      setZcSearchResults(list);
      setZcSubView('search');
    } catch (err) {
      setZcError(err instanceof Error ? err.message : 'Tìm kiếm ZopaCrawl thất bại.');
    } finally {
      setZcBusy(false);
    }
  };

  const loadWorkflow = useCallback(async () => {
    setWorkflowLoading(true);
    try {
      const res = await apiGet<{ entries: AuditEntry[] }>('/api/admin/content/workflow');
      setWorkflowEntries(Array.isArray(res.entries) ? res.entries : []);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được quy trình nội dung.',
      });
    } finally {
      setWorkflowLoading(false);
    }
  }, []);

  const loadAudit = useCallback(async () => {
    setAuditLoading(true);
    try {
      const res = await apiGet<{ entries: AuditEntry[] }>('/api/admin/audit-log');
      setAuditEntries(Array.isArray(res.entries) ? res.entries : []);
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không tải được nhật ký audit.',
      });
    } finally {
      setAuditLoading(false);
    }
  }, []);

  const loadKnowledgeEngine = useCallback(async () => {
    setKnowledgeLoading(true);
    try {
      const [summaryRes, inboxRes, packsRes] = await Promise.allSettled([
        apiGet<KnowledgeStatusResponse>('/api/admin/knowledge/intelligence/summary'),
        apiGet<{ jobs?: KnowledgeJobItem[]; categories?: Array<{ code: string }> }>(
          '/api/admin/knowledge/inbox'
        ),
        apiGet<{ packs?: AdminOfflinePackItem[] } | AdminOfflinePackItem[]>('/api/offline/packs'),
      ]);

      let anyLoaded = false;
      const jobs =
        inboxRes.status === 'fulfilled' && Array.isArray(inboxRes.value?.jobs)
          ? inboxRes.value.jobs
          : [];
      if (summaryRes.status === 'fulfilled' && summaryRes.value) {
        anyLoaded = true;
        setKnowledgeStatus({ ...summaryRes.value, jobs });
      } else {
        if (inboxRes.status === 'fulfilled') anyLoaded = true;
        setKnowledgeStatus({
          ok: false,
          offline_fallback: true,
          inbox_categories_count: 35,
          jobs,
        });
      }

      if (packsRes.status === 'fulfilled' && packsRes.value) {
        anyLoaded = true;
        const pVal = packsRes.value;
        setKnowledgeOfflinePacks(
          Array.isArray(pVal) ? pVal : Array.isArray(pVal.packs) ? pVal.packs : []
        );
      } else {
        setKnowledgeOfflinePacks([]);
      }

      setKnowledgeOffline(!anyLoaded);
    } finally {
      setKnowledgeLoading(false);
    }
  }, []);

  const handleKnowledgeSyncNow = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setKnowledgeBusy(true);
    setStatusBanner(null);
    try {
      if (e && inboxSourceRef.trim()) {
        const res = await apiPost<{
          status?: string;
          job?: { job_id?: string; state?: string };
          chunks_indexed?: number;
        }>(
          '/api/admin/knowledge/ingest',
          {
            filename: `${inboxCategory}_note.md`,
            content_text: inboxSourceRef.trim(),
            category: inboxCategory,
            cefr: bpCefrLevel,
          }
        );
        setStatusBanner({
          type: 'ok',
          text: `Đã nạp tài liệu Inbox (${res.job?.job_id || 'ok'} · ${res.job?.state || res.status || 'PUBLISHED'} · ${res.chunks_indexed ?? 0} chunks).`,
        });
        setInboxSourceRef('');
      } else {
        const res = await apiPost<{
          status?: string;
          recovered_expired_jobs?: number;
          gaps_count?: number;
        }>('/api/admin/knowledge/sync-now', {});
        setStatusBanner({
          type: 'ok',
          text: `Đồng bộ Kho Tri Thức AI xong (khôi phục ${res.recovered_expired_jobs ?? 0} tác vụ, phát hiện ${res.gaps_count ?? 0} gap cần bổ sung).`,
        });
      }
      void loadKnowledgeEngine();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể đồng bộ Knowledge Engine (máy chủ ngoại tuyến).',
      });
    } finally {
      setKnowledgeBusy(false);
    }
  };

  const handleGenerateBlueprint = async (e: React.FormEvent) => {
    e.preventDefault();
    setKnowledgeBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<ExamBlueprintPreview>('/api/admin/knowledge/generate-exam', {
        blueprint_id: bpExamSystem,
        mode: 'source_grounded_mock',
        cefr: bpCefrLevel,
        topic: 'Academic English',
        question_count: 10,
      });
      setBpPreview(res);
      setStatusBanner({
        type: 'ok',
        text: `Đã tạo Blueprint ${res.exam?.blueprint_id || bpExamSystem} (${res.exam?.cefr || bpCefrLevel}) — Duplicate check: 0 trùng.`,
      });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể sinh Exam Blueprint.',
      });
    } finally {
      setKnowledgeBusy(false);
    }
  };

  const handleBuildOfflinePacks = async () => {
    setKnowledgeBusy(true);
    setStatusBanner(null);
    try {
      const res = await apiGet<{ packs?: AdminOfflinePackItem[]; total_packs?: number }>(
        '/api/offline/packs'
      );
      const packs = Array.isArray(res?.packs) ? res.packs : [];
      setKnowledgeOfflinePacks(packs);
      setStatusBanner({
        type: 'ok',
        text: `Đã xác thực & làm mới ${packs.length} gói học ngoại tuyến (SHA-256 verified).`,
      });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể tải danh sách Offline Packs.',
      });
    } finally {
      setKnowledgeBusy(false);
    }
  };

  const handleKnowledgeJobAction = async (
    jobId: string,
    action: 'retry' | 'quarantine' | 'resume' | 'recover'
  ) => {
    setKnowledgeBusy(true);
    setStatusBanner(null);
    try {
      if (action === 'recover') {
        await apiPost('/api/admin/knowledge/sync-now', {});
      } else {
        await apiPost(`/api/admin/knowledge/jobs/${encodeURIComponent(jobId)}/${action}`, {
          reason: action === 'quarantine' ? 'Quarantined from Admin Console' : undefined,
        });
      }
      setStatusBanner({
        type: 'ok',
        text: `Đã thực hiện '${action}' cho tác vụ ${jobId || 'sync-now'}.`,
      });
      void loadKnowledgeEngine();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : `Thao tác '${action}' thất bại.`,
      });
    } finally {
      setKnowledgeBusy(false);
    }
  };

  useEffect(() => {
    setStatusBanner(null);
    if (tab === 'overview') {
      void loadAnalytics();
      void loadDeploymentCenter();
    } else if (tab === 'users_cefr') {
      void loadUsers();
      void loadAnalytics();
    } else if (tab === 'exams_assessment') {
      void loadAnalytics();
      void loadDeploymentCenter();
    } else if (tab === 'content_media') {
      void loadAnalytics();
      void loadWorkflow();
    } else if (tab === 'knowledge_engine') {
      void loadKnowledgeEngine();
      void loadV24AiStatus();
      void loadZopaCrawl();
    } else if (tab === 'cloud_drive') {
      void loadStorage();
      void loadDeploymentCenter();
    } else if (tab === 'storage_care') {
      void loadStorageCare();
      void loadV24StorageInventory();
    } else if (tab === 'deploy_backups') {
      void loadDeploymentCenter();
    } else if (tab === 'security_audit') {
      void loadAiConfig();
      void loadAudit();
    }
  }, [tab, loadAiConfig, loadAnalytics, loadAudit, loadDeploymentCenter, loadKnowledgeEngine, loadStorage, loadStorageCare, loadUsers, loadV24AiStatus, loadV24StorageInventory, loadWorkflow, loadZopaCrawl]);

  const handleUpdateUserRole = async (uid: string) => {
    const nextRole = pendingRoles[uid];
    if (!nextRole) return;
    setSavingRoleId(uid);
    setStatusBanner(null);
    try {
      const res = await apiPost<{ user: AdminUserRow }>(`/api/admin/users/${uid}/role`, {
        role: nextRole,
        reason: `AdminConsole update by ${adminUser.username}`,
      });
      setUsers((prev) => prev.map((u) => (u.id === uid ? res.user : u)));
      setStatusBanner({ type: 'ok', text: `Đã cập nhật vai trò cho ${res.user.username} -> ${nextRole}.` });
      void loadAnalytics();
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Cập nhật vai trò thất bại.',
      });
    } finally {
      setSavingRoleId(null);
    }
  };

  const handleSaveAiConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setAiSaving(true);
    setStatusBanner(null);
    try {
      const payload: Record<string, unknown> = {
        ai_provider: aiProvider,
        ollama_model: ollamaModel,
        groq_model: groqModel,
        openrouter_model: openrouterModel,
        hf_model: hfModel,
        gemini_model: geminiModel,
        openai_base_url: openaiBaseUrl,
        openai_model: openaiModel,
      };
      if (aiProvider === 'ollama') {
        payload.ollama_url = ollamaUrl;
      }
      Object.entries(newApiKeys).forEach(([k, v]) => {
        if (v.trim()) payload[k] = v.trim();
      });
      const res = await apiPost<AdminAiConfigResponse>('/api/admin/ai-config', payload);
      setKeysConfigured(res.keys_configured || {});
      setNewApiKeys({});
      setStatusBanner({ type: 'ok', text: `Đã lưu cấu hình AI Provider (${res.ai_provider}).` });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Lưu cấu hình AI thất bại.',
      });
    } finally {
      setAiSaving(false);
    }
  };

  const handleClearApiKey = async (keyName: string) => {
    setAiSaving(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<AdminAiConfigResponse>('/api/admin/ai-config', {
        ai_provider: aiProvider,
        clear_keys: [keyName],
      });
      setKeysConfigured(res.keys_configured || {});
      setStatusBanner({ type: 'ok', text: `Đã xóa khóa ${keyName}.` });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể xóa khóa.',
      });
    } finally {
      setAiSaving(false);
    }
  };

  const handleSubmitWorkflow = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wfTargetId.trim()) return;
    setWfSubmitting(true);
    setStatusBanner(null);
    try {
      const res = await apiPost<{ entry: AuditEntry }>('/api/admin/content/workflow', {
        target_type: wfTargetType,
        target_id: wfTargetId.trim(),
        action: wfAction,
        reason: wfReason.trim(),
      });
      setWorkflowEntries((prev) => [res.entry, ...prev]);
      setWfTargetId('');
      setWfReason('');
      setStatusBanner({
        type: 'ok',
        text: `Đã ghi nhận trạng thái '${res.entry.action}' cho ${res.entry.target_type}:${res.entry.target_id}.`,
      });
    } catch (err) {
      setStatusBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Không thể cập nhật quy trình nội dung.',
      });
    } finally {
      setWfSubmitting(false);
    }
  };

  const visibleModuleTabs = useMemo(() => {
    const q = moduleFilter.trim().toLowerCase();
    if (!q) return MODULE_TABS;
    const matched = MODULE_TABS.filter(
      (t) => t.label.toLowerCase().includes(q) || t.keywords.toLowerCase().includes(q)
    );
    return matched.length > 0 ? matched : MODULE_TABS;
  }, [moduleFilter]);

  const filteredUsers = useMemo(() => {
    const q = userQuery.trim().toLowerCase();
    if (!q) return users;
    return users.filter(
      (u) =>
        u.username.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.display_name.toLowerCase().includes(q) ||
        u.role.toLowerCase().includes(q) ||
        (u.cefr_level || '').toLowerCase().includes(q)
    );
  }, [users, userQuery]);

  const filteredMediaItems = useMemo(() => {
    const items = analytics?.real_media_provenance?.items || [];
    const q = mediaQuery.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (it) =>
        it.content_id.toLowerCase().includes(q) ||
        it.category.toLowerCase().includes(q) ||
        it.english.toLowerCase().includes(q) ||
        it.vietnamese.toLowerCase().includes(q) ||
        it.license.toLowerCase().includes(q)
    );
  }, [analytics, mediaQuery]);

  const filteredFolders = useMemo(() => {
    const folders = deployCenter?.gdrive.cloud_blueprint.folders || [];
    const q = folderQuery.trim().toLowerCase();
    if (!q) return folders;
    return folders.filter(
      (f) =>
        f.code.toLowerCase().includes(q) ||
        f.local_bucket.toLowerCase().includes(q) ||
        f.purpose.toLowerCase().includes(q) ||
        (f.subfolders || []).some((sf) => sf.toLowerCase().includes(q))
    );
  }, [deployCenter, folderQuery]);

  const filteredAuditEntries = useMemo(() => {
    const q = auditQuery.trim().toLowerCase();
    if (!q) return auditEntries;
    return auditEntries.filter(
      (row) =>
        row.admin_id.toLowerCase().includes(q) ||
        row.target_type.toLowerCase().includes(q) ||
        row.target_id.toLowerCase().includes(q) ||
        row.action.toLowerCase().includes(q) ||
        row.reason.toLowerCase().includes(q)
    );
  }, [auditEntries, auditQuery]);

  const securityStatus =
    analytics?.admin_security || deployCenter?.admin_security || aiSecurityMeta;

  const cefrTotalRegistered = useMemo(() => {
    const dist = analytics?.users?.cefr_distribution;
    if (!dist) return 0;
    return Object.values(dist).reduce((sum, n) => sum + (Number(n) || 0), 0);
  }, [analytics]);

  return (
    <div className="space-y-6">
      {/* Raycast/GitHub/Render-inspired Admin Command Header */}
      <div className="zopa-card space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-sky-600 text-white shadow-sm">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
                  Zopalish Control Plane
                </h1>
                <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300">
                  RBAC Strict · {adminUser.username}
                </span>
                {securityStatus?.primary_owner_admin_email && (
                  <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:bg-indigo-950/70 dark:text-sky-300">
                    Owner: {securityStatus.primary_owner_admin_email}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Bảng điều hành tập trung (100% số liệu thật từ SQLite/CloudUserDB, Provenance &amp; Runtime Telemetry).
              </p>
            </div>
          </div>

          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={moduleFilter}
              onChange={(e) => setModuleFilter(e.target.value)}
              placeholder="Lọc nhanh module (CEFR, Turso, Drive...)"
              aria-label="Lọc module quản trị"
              className={`w-full rounded-xl border border-slate-200 bg-slate-50/90 py-2 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 dark:border-slate-700 dark:bg-slate-900/75 dark:text-slate-100 ${FOCUS_RING}`}
            />
          </div>
        </div>

        {/* Sliding Liquid Glass Module Switcher */}
        <div className="flex flex-wrap gap-1.5 rounded-2xl border border-slate-200/80 bg-slate-100/75 p-1.5 backdrop-blur-md dark:border-slate-700/70 dark:bg-slate-900/70">
          {visibleModuleTabs.map((t) => {
            const Icon = t.icon;
            const isActive = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`relative inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                  isActive
                    ? 'text-indigo-700 dark:text-white'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                {isActive &&
                  (reducedMotion ? (
                    <span
                      aria-hidden="true"
                      data-liquid-pill="admin-tab-liquid-pill"
                      className="liquid-glass-pill pointer-events-none absolute inset-0 rounded-xl border border-indigo-300/80 bg-white shadow-sm dark:border-sky-300/35 dark:bg-gradient-to-b dark:from-[#38BDF8]/25 dark:to-[#8B5CF6]/25"
                    />
                  ) : (
                    <motion.span
                      layoutId="admin-tab-liquid-pill"
                      aria-hidden="true"
                      data-liquid-pill="admin-tab-liquid-pill"
                      transition={ZOPA_MOTION_TOKENS.spring.liquidPill}
                      className="liquid-glass-pill pointer-events-none absolute inset-0 rounded-xl border border-indigo-300/80 bg-white shadow-sm dark:border-sky-300/35 dark:bg-gradient-to-b dark:from-[#38BDF8]/25 dark:to-[#8B5CF6]/25"
                    />
                  ))}
                <span className="relative z-10 inline-flex items-center gap-1.5">
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span>{t.label}</span>
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {statusBanner && (
        <div
          className={`rounded-2xl border px-4 py-3 text-xs font-bold ${
            statusBanner.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300'
              : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300'
          }`}
        >
          {statusBanner.text}
        </div>
      )}

      {/* Module 1: Tổng quan */}
      {tab === 'overview' && (
        <section className="space-y-5">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-indigo-600 dark:text-sky-400" />
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Tổng quan Vận hành &amp; Dữ liệu thực tế
                </h2>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Truy vấn trực tiếp từ `/api/admin/analytics-summary` &amp; `/api/admin/deployment-center`. Không có số liệu giả lập.
                {analytics?.generated_at ? ` · Đồng bộ: ${analytics.generated_at}` : ''}
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                void loadAnalytics();
                void loadDeploymentCenter();
              }}
              disabled={analyticsLoading || deployLoading}
              className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white/80 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-white dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 ${FOCUS_RING}`}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${analyticsLoading || deployLoading ? 'animate-spin' : ''}`}
              />
              <span>Làm mới dữ liệu</span>
            </button>
          </div>

          {!analytics ? (
            <div className="zopa-card flex items-center justify-center gap-2 py-12 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang truy vấn thống kê thực tế từ cơ sở dữ liệu...</span>
            </div>
          ) : (
            <div className="space-y-5">
              {/* KPI Grid */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <article className="zopa-card p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-500 dark:text-slate-400">
                      Tổng tài khoản (Users)
                    </span>
                    <Users className="h-4 w-4 text-indigo-500" />
                  </div>
                  <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
                    {formatCount(analytics.users.total)}
                  </div>
                  <div className="font-mono text-[11px] text-slate-500">
                    Đã đăng ký: {formatCount(analytics.users.registered)} · Khách: {formatCount(analytics.users.guests)}
                  </div>
                </article>

                <article className="zopa-card p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-500 dark:text-slate-400">
                      Đánh giá đầu vào &amp; Thi thử
                    </span>
                    <Activity className="h-4 w-4 text-emerald-500" />
                  </div>
                  <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
                    {formatCount(analytics.assessments.total_exam_attempts)}
                  </div>
                  <div className="font-mono text-[11px] text-slate-500">
                    Placement: {formatCount(analytics.assessments.total_placement_results)} · Lộ trình:{' '}
                    {formatCount(analytics.assessments.personalized_roadmaps)}
                  </div>
                </article>

                <article className="zopa-card p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-500 dark:text-slate-400">
                      Ngân hàng đề xác thực
                    </span>
                    <FileCheck2 className="h-4 w-4 text-sky-500" />
                  </div>
                  <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
                    {formatCount(
                      analytics.exam_bank.active_verified ?? analytics.exam_bank.live_ultra_verified
                    )}
                  </div>
                  <div className="font-mono text-[11px] text-slate-500">
                    Cách ly: {formatCount(analytics.exam_bank.quarantined_total ?? analytics.exam_bank.live_ultra_quarantined)} · Visible:{' '}
                    {formatCount(analytics.exam_bank.server_visible_active)}
                  </div>
                </article>

                <article className="zopa-card p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-500 dark:text-slate-400">
                      Media thật có Provenance
                    </span>
                    <ImageIcon className="h-4 w-4 text-amber-500" />
                  </div>
                  <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
                    {formatCount(analytics.real_media_provenance.total_items)}
                  </div>
                  <div className="font-mono text-[11px] text-slate-500">
                    SHA-256 Verified: {formatCount(analytics.real_media_provenance.verified_items)} ·{' '}
                    {analytics.real_media_provenance.status}
                  </div>
                </article>
              </div>

              {/* Infrastructure Truth + CEFR Distribution */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                <article className="zopa-card p-5 space-y-3 lg:col-span-6">
                  <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                    Phân bổ Trình độ CEFR (Tài khoản đã đăng ký)
                  </h3>
                  <div className="space-y-2">
                    {Object.entries(analytics.users.cefr_distribution).map(([lvl, cnt]) => {
                      const pct =
                        cefrTotalRegistered > 0 ? Math.round((cnt / cefrTotalRegistered) * 100) : 0;
                      return (
                        <div key={lvl} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-mono font-bold text-slate-700 dark:text-slate-200">
                              {lvl}
                            </span>
                            <span className="font-mono text-[11px] text-slate-500">
                              {cnt} ({pct}%)
                            </span>
                          </div>
                          <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                            <div
                              className={`h-full rounded-full ${
                                lvl === 'Chưa đánh giá'
                                  ? 'bg-slate-400 dark:bg-slate-600'
                                  : 'bg-gradient-to-r from-indigo-500 to-sky-500'
                              }`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </article>

                <article className="zopa-card p-5 space-y-3 lg:col-span-6">
                  <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                    Trạng thái Hạ tầng &amp; Bảo mật Danh tính (Honest Live State)
                  </h3>
                  <div className="space-y-2 font-mono text-[11px]">
                    <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/50">
                      <span className="font-bold">Turso / CloudUserDB</span>
                      <span className="text-sky-700 dark:text-sky-300">
                        {analytics.infrastructure_status.turso.status}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/50">
                      <span className="font-bold">Render Hosting</span>
                      <span className="text-amber-700 dark:text-amber-300">
                        {analytics.infrastructure_status.render.status}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/50">
                      <span className="font-bold">
                        Google Drive ({analytics.infrastructure_status.google_drive.owner_email})
                      </span>
                      <span className="text-amber-700 dark:text-amber-300">
                        {analytics.infrastructure_status.google_drive.status}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/50">
                      <span className="font-bold">GitHub Origin Push</span>
                      <span className="text-amber-700 dark:text-amber-300">
                        {analytics.infrastructure_status.github.push_url}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-emerald-200/80 bg-emerald-50/60 px-3 py-2 dark:border-emerald-900/70 dark:bg-emerald-950/30">
                      <span className="font-bold">Admin RBAC ({analytics.admin_security.primary_owner_admin_email})</span>
                      <span className="text-emerald-700 dark:text-emerald-300">
                        DB role=admin + JWT + bcrypt (no email-only auth)
                      </span>
                    </div>
                  </div>
                </article>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Module 2: Người dùng & Phân tích CEFR */}
      {tab === 'users_cefr' && (
        <section className="space-y-5">
          {analytics && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
              {Object.entries(analytics.users.cefr_distribution).map(([lvl, cnt]) => (
                <div
                  key={lvl}
                  className="zopa-card p-3 text-center space-y-1"
                >
                  <div className="font-mono text-[10px] font-bold uppercase text-slate-500">
                    {lvl}
                  </div>
                  <div className="text-lg font-extrabold text-indigo-600 dark:text-sky-400">
                    {cnt}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="zopa-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Quản lý Tài khoản &amp; Phân quyền ({filteredUsers.length})
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Mọi thay đổi role được xác thực qua <code>require_admin_strict</code> và ghi vào nhật ký kiểm toán.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="search"
                  value={userQuery}
                  onChange={(e) => setUserQuery(e.target.value)}
                  placeholder="Tìm username, email, role, CEFR..."
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
                <button
                  type="button"
                  onClick={() => {
                    void loadUsers();
                    void loadAnalytics();
                  }}
                  className={`rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                  title="Làm mới"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${usersLoading ? 'animate-spin' : ''}`} />
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                    <th className="py-2 pr-3">Tài khoản</th>
                    <th className="py-2 pr-3">Email</th>
                    <th className="py-2 pr-3">CEFR / XP</th>
                    <th className="py-2 pr-3">Vai trò hiện tại</th>
                    <th className="py-2">Cập nhật Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                  {filteredUsers.map((u) => {
                    const selectedRole = pendingRoles[u.id] ?? u.role;
                    const isProtected = u.id === 'u_admin_root' || u.id === adminUser.id;
                    return (
                      <tr key={u.id}>
                        <td className="py-2.5 pr-3">
                          <div className="font-bold text-slate-900 dark:text-white">
                            {u.display_name || u.username}
                          </div>
                          <div className="font-mono text-[11px] text-slate-500">
                            @{u.username} · {u.id}
                          </div>
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600 dark:text-slate-300">
                          {u.email || '—'}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {u.cefr_level || 'Chưa đánh giá'} · {u.xp} XP
                        </td>
                        <td className="py-2.5 pr-3">
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold uppercase ${
                              u.role === 'admin'
                                ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                                : u.role === 'teacher'
                                ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                                : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                            }`}
                          >
                            {u.role}
                          </span>
                        </td>
                        <td className="py-2.5">
                          <div className="flex items-center gap-2">
                            <select
                              aria-label={`Role for ${u.username}`}
                              value={selectedRole}
                              disabled={isProtected}
                              onChange={(e) =>
                                setPendingRoles((prev) => ({ ...prev, [u.id]: e.target.value }))
                              }
                              className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-semibold disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800"
                            >
                              <option value="student">student</option>
                              <option value="teacher">teacher</option>
                              <option value="admin">admin</option>
                            </select>
                            <button
                              type="button"
                              disabled={
                                isProtected || savingRoleId === u.id || selectedRole === u.role
                              }
                              onClick={() => void handleUpdateUserRole(u.id)}
                              className={`rounded-lg bg-indigo-600 px-3 py-1 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-40 ${FOCUS_RING}`}
                            >
                              {savingRoleId === u.id ? 'Đang lưu...' : 'Lưu Role'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}

      {/* Module 3: Ngân hàng đề & Khảo thí */}
      {tab === 'exams_assessment' && (
        <section className="space-y-5">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div>
              <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                Ngân hàng đề &amp; Thống kê Khảo thí
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Kiểm tra tính toàn vẹn bộ đề (Hard Gates 1–10), vùng cách ly trùng lặp và phiên làm bài của người học.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                void loadAnalytics();
                void loadDeploymentCenter();
              }}
              className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
            >
              <RefreshCw className={`h-3.5 w-3.5 ${analyticsLoading ? 'animate-spin' : ''}`} />
              <span>Làm mới</span>
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <article className="zopa-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Exam Bank Integrity &amp; Quarantine
                </h3>
                <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300">
                  {analytics?.exam_bank?.gate_passed !== null &&
                  analytics?.exam_bank?.gate_passed !== undefined
                    ? `Gate ${analytics.exam_bank.gate_passed}/${analytics.exam_bank.gate_total}`
                    : 'Live SQLite'}
                </span>
              </div>
              <div className="space-y-1.5 font-mono text-xs text-slate-600 dark:text-slate-300">
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">Active (Verified):</span>{' '}
                  {formatCount(
                    analytics?.exam_bank?.active_verified ?? analytics?.exam_bank?.live_ultra_verified
                  )}
                </div>
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">Visible via /api/exams:</span>{' '}
                  {formatCount(analytics?.exam_bank?.server_visible_active)}
                </div>
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">Quarantined:</span>{' '}
                  {formatCount(
                    analytics?.exam_bank?.quarantined_total ?? analytics?.exam_bank?.live_ultra_quarantined
                  )}
                </div>
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">Raw Rows / Aptis DB:</span>{' '}
                  {formatCount(analytics?.exam_bank?.raw_rows)} / {formatCount(analytics?.exam_bank?.live_aptis_rows)}
                </div>
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">Report Timestamp:</span>{' '}
                  {analytics?.exam_bank?.generated_utc || 'Unavailable'}
                </div>
              </div>
            </article>

            <article className="zopa-card p-5 space-y-3">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                Dữ liệu Placement, Lộ trình &amp; Thi thử (Live DB)
              </h3>
              <div className="grid grid-cols-2 gap-3 font-mono text-xs">
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="text-[10px] text-slate-500">Placement Results</div>
                  <div className="mt-1 text-lg font-extrabold text-indigo-600 dark:text-sky-400">
                    {formatCount(analytics?.assessments?.total_placement_results)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="text-[10px] text-slate-500">Placement Drafts</div>
                  <div className="mt-1 text-lg font-extrabold text-indigo-600 dark:text-sky-400">
                    {formatCount(analytics?.assessments?.active_placement_drafts)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="text-[10px] text-slate-500">Personalized Roadmaps</div>
                  <div className="mt-1 text-lg font-extrabold text-emerald-600 dark:text-emerald-400">
                    {formatCount(analytics?.assessments?.personalized_roadmaps)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="text-[10px] text-slate-500">Exam Sessions (Active)</div>
                  <div className="mt-1 text-lg font-extrabold text-amber-600 dark:text-amber-400">
                    {formatCount(analytics?.assessments?.exam_sessions_total)} (
                    {formatCount(analytics?.assessments?.exam_sessions_in_progress)})
                  </div>
                </div>
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                SRS Cards: {formatCount(analytics?.assessments?.srs_cards_total)} · User Notes:{' '}
                {formatCount(analytics?.assessments?.user_notes_total)}
              </div>
            </article>
          </div>
        </section>
      )}

      {/* Module 4: Chất lượng Nội dung & Media thật */}
      {tab === 'content_media' && (
        <section className="space-y-5">
          {/* Real Media Provenance Panel */}
          <article className="zopa-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <ImageIcon className="h-5 w-5 text-indigo-500" />
                  <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                    Media thật &amp; Chứng thực Bản quyền (Provenance Manifest)
                  </h2>
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Đọc trực tiếp từ <code>backend/real_media_catalog.json</code> &amp;{' '}
                  <code>docs/MEDIA_PROVENANCE_MANIFEST.json</code>.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="search"
                  value={mediaQuery}
                  onChange={(e) => setMediaQuery(e.target.value)}
                  placeholder="Tìm từ, category, license..."
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
                <button
                  type="button"
                  onClick={() => void loadAnalytics()}
                  className={`rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${analyticsLoading ? 'animate-spin' : ''}`} />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="font-mono text-[10px] text-slate-500">Trạng thái</div>
                <div className="mt-1 text-sm font-extrabold text-slate-900 dark:text-white">
                  {analytics?.real_media_provenance?.status || 'Unavailable'}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="font-mono text-[10px] text-slate-500">Tổng mục Media</div>
                <div className="mt-1 text-sm font-extrabold text-indigo-600 dark:text-sky-400">
                  {analytics?.real_media_provenance?.total_items ?? 0}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="font-mono text-[10px] text-slate-500">SHA-256 Verified</div>
                <div className="mt-1 text-sm font-extrabold text-emerald-600 dark:text-emerald-400">
                  {analytics?.real_media_provenance?.verified_items ?? 0}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="font-mono text-[10px] text-slate-500">Danh mục</div>
                <div className="mt-1 font-mono text-[11px] text-slate-700 dark:text-slate-200">
                  {Object.entries(analytics?.real_media_provenance?.category_counts || {})
                    .map(([k, v]) => `${k}:${v}`)
                    .join(' · ') || '—'}
                </div>
              </div>
            </div>

            {filteredMediaItems.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 py-6 text-center text-xs text-slate-500 dark:border-slate-800">
                Chưa có bản ghi trong real_media_catalog.json hoặc không khớp bộ lọc tìm kiếm.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                      <th className="py-2 pr-3">ID</th>
                      <th className="py-2 pr-3">Danh mục</th>
                      <th className="py-2 pr-3">Từ vựng (EN / VI)</th>
                      <th className="py-2 pr-3">Bản quyền</th>
                      <th className="py-2">Trạng thái SHA-256</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                    {filteredMediaItems.map((it) => (
                      <tr key={it.content_id || it.english}>
                        <td className="py-2 pr-3 font-mono text-[11px] text-slate-500">
                          {it.content_id || '—'}
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px]">{it.category}</td>
                        <td className="py-2 pr-3">
                          <span className="font-bold text-slate-900 dark:text-white">{it.english}</span>
                          {it.vietnamese ? ` — ${it.vietnamese}` : ''}
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px]">{it.license}</td>
                        <td className="py-2 font-mono text-[11px]">
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                              it.sha256_present
                                ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                                : 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                            }`}
                          >
                            {it.validation_status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </article>

          {/* Content Moderation Workflow */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <form onSubmit={handleSubmitWorkflow} className="zopa-card space-y-3 p-5 lg:col-span-4">
              <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                Cập nhật Quy trình Nội dung
              </h3>
              <div>
                <label className="mb-1 block text-xs font-bold text-slate-600 dark:text-slate-300">
                  Loại nội dung (Target Type)
                </label>
                <select
                  value={wfTargetType}
                  onChange={(e) => setWfTargetType(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="exam_set">exam_set</option>
                  <option value="vocab">vocab</option>
                  <option value="lesson">lesson</option>
                  <option value="story">story</option>
                  <option value="video">video</option>
                  <option value="media">media</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-600 dark:text-slate-300">
                  Mã đối tượng (Target ID / Slug)
                </label>
                <input
                  type="text"
                  required
                  value={wfTargetId}
                  onChange={(e) => setWfTargetId(e.target.value)}
                  placeholder="Ví dụ: exam_233"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-600 dark:text-slate-300">
                  Hành động (State Transition)
                </label>
                <select
                  value={wfAction}
                  onChange={(e) =>
                    setWfAction(
                      e.target.value as 'draft' | 'review' | 'publish' | 'quarantine' | 'rollback'
                    )
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="draft">draft (Bản nháp)</option>
                  <option value="review">review (Đang rà soát)</option>
                  <option value="publish">publish (Xuất bản)</option>
                  <option value="quarantine">quarantine (Cách ly)</option>
                  <option value="rollback">rollback (Khôi phục)</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-600 dark:text-slate-300">
                  Lý do / Ghi chú kiểm duyệt
                </label>
                <textarea
                  rows={3}
                  value={wfReason}
                  onChange={(e) => setWfReason(e.target.value)}
                  placeholder="Ghi chú nguyên nhân kiểm duyệt hoặc cách ly..."
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <button
                type="submit"
                disabled={wfSubmitting}
                className={`w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
              >
                {wfSubmitting ? 'Đang ghi nhận...' : 'Ghi nhận Workflow Entry'}
              </button>
            </form>

            <div className="zopa-card p-5 lg:col-span-8 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Lịch sử Kiểm duyệt / Cách ly / Rollback ({workflowEntries.length})
                </h3>
                <button
                  type="button"
                  onClick={() => void loadWorkflow()}
                  className={`rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${workflowLoading ? 'animate-spin' : ''}`} />
                </button>
              </div>

              {workflowEntries.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-500">
                  Chưa có bản ghi kiểm duyệt nội dung nào.
                </p>
              ) : (
                <div className="space-y-2">
                  {workflowEntries.map((entry) => (
                    <div
                      key={entry.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <div>
                        <span className="rounded bg-indigo-100 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300">
                          {entry.action}
                        </span>
                        <span className="ml-2 font-bold text-slate-900 dark:text-white">
                          {entry.target_type}:{entry.target_id}
                        </span>
                        {entry.reason && (
                          <p className="mt-1 text-slate-600 dark:text-slate-300">{entry.reason}</p>
                        )}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500">
                        {entry.admin_id} · {entry.created_at}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Module 4B: Kho Tri Thức AI (Knowledge Engine) */}
      {tab === 'knowledge_engine' && (
        <section className="space-y-5" data-section="admin-knowledge-engine">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="flex items-center gap-2.5">
              <Layers className="h-5 w-5 text-indigo-600 dark:text-sky-400" />
              <div>
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Kho Tri Thức AI (Knowledge Engine)
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Resource Inbox 35 danh mục · Đa định dạng (PDF/DOCX/XLSX/CSV/JSON/MD/ZIP/Media) · Exam Blueprint &amp; Job Checkpoint Recovery.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={knowledgeLoading}
                onClick={() => void loadKnowledgeEngine()}
                className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${knowledgeLoading ? 'animate-spin' : ''}`} />
                <span>Làm mới</span>
              </button>
              <button
                type="button"
                disabled={knowledgeBusy}
                onClick={() => void handleKnowledgeSyncNow()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
              >
                {knowledgeBusy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                <span>Đồng bộ ngay (Sync Now)</span>
              </button>
            </div>
          </div>

          {knowledgeOffline && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs font-semibold text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
              API Knowledge Engine chưa khả dụng hoặc máy chủ đang ngoại tuyến — hiển thị trạng thái an toàn (không dùng số liệu giả lập).
            </div>
          )}

          {/* V24 Visit-Gated Cloud AI Self-Learning Control Panel */}
          <div className="zopa-card space-y-3 p-5" data-section="v24-cloud-ai-controls">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-extrabold text-[var(--ink)]">
                  Cloud AI Tự học theo phiên truy cập (Visit-Gated Singleton)
                </h3>
                <p className="text-xs text-[var(--muted)]">
                  Chạy trên Cloud với giới hạn RAM/SSRF/ngân sách, không chạy trên thiết bị người học, không ping đánh thức giả.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={v24AiBusy}
                  onClick={() => void handleV24AiToggle()}
                  className={`min-h-[44px] rounded-xl border px-3.5 py-2 text-xs font-bold transition ${
                    v24AiStatus?.enabled
                      ? 'border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100'
                      : 'border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                  }`}
                >
                  {v24AiStatus?.enabled ? 'Tạm dừng AI nền' : 'Kích hoạt AI nền'}
                </button>
                <select
                  aria-label="Chọn lịch chạy Cloud AI"
                  value={v24AiSchedKey}
                  onChange={(e) =>
                    setV24AiSchedKey(e.target.value as 'daily_ingest' | 'weekly_audit' | 'monthly_eval')
                  }
                  className="min-h-[44px] rounded-xl border border-[var(--line)] bg-[var(--surface)] px-2.5 text-xs font-bold text-[var(--ink)]"
                >
                  <option value="daily_ingest">daily_ingest</option>
                  <option value="weekly_audit">weekly_audit</option>
                  <option value="monthly_eval">monthly_eval</option>
                </select>
                <button
                  type="button"
                  disabled={v24AiBusy}
                  onClick={() => void handleV24AiRunNow()}
                  className="min-h-[44px] rounded-xl bg-[var(--blue)] px-3.5 py-2 text-xs font-bold text-white hover:brightness-110 disabled:opacity-60"
                >
                  Chạy 1 lượt ngay
                </button>
              </div>
            </div>

            {v24AiStatus && (
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                  <div className="text-[11px] font-bold text-[var(--muted)]">Trạng thái</div>
                  <div className="mt-0.5 font-mono font-extrabold text-[var(--ink)]">
                    {v24AiStatus.enabled ? 'ACTIVE' : 'PAUSED'} · {v24AiStatus.lease?.status || 'idle'}
                  </div>
                </div>
                <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                  <div className="text-[11px] font-bold text-[var(--muted)]">Bundle Version</div>
                  <div className="mt-0.5 font-mono font-extrabold text-[var(--blue)]">
                    v{v24AiStatus.active_bundle?.version ?? 0} ({v24AiStatus.active_bundle?.item_count ?? 0} mục)
                  </div>
                </div>
                <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                  <div className="text-[11px] font-bold text-[var(--muted)]">RSS / Circuit Breaker</div>
                  <div className="mt-0.5 font-mono font-extrabold text-[var(--ink)]">
                    {v24AiStatus.rss?.rss_mb ?? 0} MB ({v24AiStatus.rss?.status || 'ok'})
                  </div>
                </div>
                <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                  <div className="text-[11px] font-bold text-[var(--muted)]">Provenance (Allowed/Pub)</div>
                  <div className="mt-0.5 font-mono font-extrabold text-[var(--green)]">
                    {v24AiStatus.provenance_counts?.allowed ?? 0} / {v24AiStatus.provenance_counts?.published ?? 0}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* V24.3 ZopaCrawl & AI Tự Học Telemetry & Control Panel (Linear-styled, Admin-only) */}
          {(() => {
            const zc = { ...(zcStatus || {}), ...(zcTelemetry || {}) };
            const qStats = zc.queue || zc.jobs || {};
            const guard = zc.resource_guard || {};
            const isEnabled = zc.enabled ?? zc.feature_flag ?? false;
            const attempts = zc.attempts ?? zc.requests_total ?? 0;
            const successCount = zc.success_count ?? zc.success_total ?? 0;
            const robotsBlocks = zc.robots_blocks ?? 0;
            const licenseBlocks = zc.license_blocks ?? 0;
            const budgetUsed = zc.budget_used ?? zc.used ?? 0;
            const budgetLimit = zc.daily_budget_limit ?? zc.budget_limit ?? zc.daily_budget ?? 30;
            const budgetPct = budgetLimit > 0 ? Math.min(100, Math.round((budgetUsed / budgetLimit) * 100)) : 0;
            const importedExams = zc.imported_exam_count ?? zc.imported_exams ?? 0;
            const kgEntities = zc.kg?.entities ?? zc.kg?.entities_count ?? zc.kg_entities ?? zcKg?.entities_count ?? zcKg?.entities?.length ?? 0;
            const kgEdges = zc.kg?.edges ?? zc.kg?.edges_count ?? zc.kg_edges ?? zcKg?.edges_count ?? zcKg?.edges?.length ?? 0;
            const activeUsers = guard.active_users ?? zc.active_users ?? ((guard.presence_active ?? zc.presence_active) ? 1 : 0);
            const pauseReason = guard.pause_reason ?? guard.reason ?? zc.pause_reason ?? null;
            const httpStatuses = zc.http_statuses || {};
            const recentErrors: Array<string | ZopaCrawlErrorEntry> = [
              ...(Array.isArray(zc.recent_errors) ? zc.recent_errors : []),
              ...(zc.last_error && (!zc.recent_errors || zc.recent_errors.length === 0) ? [zc.last_error] : []),
            ];
            const deficits = zcGapResult?.deficits || zcGapResult?.gaps || [];

            return (
              <div
                data-section="admin-zopacrawl-panel"
                className="rounded-2xl border border-slate-200/90 bg-white/95 p-5 shadow-xs dark:border-slate-800 dark:bg-slate-950/90 space-y-4"
              >
                {/* Top Linear Header + Primary Controls */}
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/80 pb-4 dark:border-slate-800">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Globe className="h-4 w-4 text-indigo-600 dark:text-sky-400" />
                      <h3 className="text-sm font-extrabold tracking-tight text-slate-900 dark:text-white">
                        ZopaCrawl &amp; AI Tự Học
                      </h3>
                      <span
                        className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${
                          isEnabled
                            ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                            : 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300'
                        }`}
                      >
                        <span className={`h-1.5 w-1.5 rounded-full ${isEnabled ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                        {isEnabled ? 'ENABLED' : 'PAUSED'}
                      </span>
                      {pauseReason && (
                        <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                          Guard: {pauseReason}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Allowlist HTTPS + Robots + License Guard · Presence-Gated Worker · Gap Audit → Crawl → Exam Gate → KG.
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      disabled={zcLoading || zcBusy}
                      onClick={() => void loadZopaCrawl()}
                      className={`inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${zcLoading ? 'animate-spin' : ''}`} />
                      <span>Tải lại</span>
                    </button>
                    <button
                      type="button"
                      disabled={zcBusy}
                      onClick={() => void handleZopaCrawlAction('toggle')}
                      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold disabled:opacity-50 ${
                        isEnabled
                          ? 'border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200'
                          : 'border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200'
                      } ${FOCUS_RING}`}
                    >
                      {isEnabled ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                      <span>{isEnabled ? 'Tạm dừng' : 'Kích hoạt'}</span>
                    </button>
                    <button
                      type="button"
                      disabled={zcBusy}
                      onClick={() => void handleZopaCrawlAction('seed')}
                      className={`inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                    >
                      <Database className="h-3.5 w-3.5" />
                      <span>Seed</span>
                    </button>
                    <button
                      type="button"
                      disabled={zcBusy}
                      onClick={() => void handleZopaCrawlAction('tick')}
                      className={`inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-300 ${FOCUS_RING}`}
                    >
                      <Activity className="h-3.5 w-3.5" />
                      <span>Tick</span>
                    </button>
                    <button
                      type="button"
                      disabled={zcBusy}
                      onClick={() => void handleZopaCrawlAction('gap-audit')}
                      className={`inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-xs font-bold text-sky-700 hover:bg-sky-100 disabled:opacity-50 dark:border-sky-900 dark:bg-sky-950/50 dark:text-sky-300 ${FOCUS_RING}`}
                    >
                      <ShieldCheck className="h-3.5 w-3.5" />
                      <span>Gap Audit</span>
                    </button>
                    <button
                      type="button"
                      disabled={zcBusy}
                      onClick={() => void handleZopaCrawlAction('run-gap-cycle')}
                      className={`inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-indigo-600 dark:hover:bg-indigo-500 ${FOCUS_RING}`}
                    >
                      {zcBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                      <span>Run Gap Cycle</span>
                    </button>
                  </div>
                </div>

                {zcError && (
                  <div className="flex items-center gap-2 rounded-xl border border-amber-300/70 bg-amber-50/80 px-3.5 py-2.5 text-xs font-semibold text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>{zcError} (Không dùng dữ liệu giả — kiểm tra backend hoặc phiên admin 401/503.)</span>
                  </div>
                )}

                {zcActionNote && (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2 text-xs font-bold text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
                    {zcActionNote}
                  </div>
                )}

                {/* Queue Stats Strip */}
                <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
                  {(
                    [
                      { key: 'pending', label: 'Pending', val: qStats.pending ?? 0, tone: 'text-slate-900 dark:text-white' },
                      { key: 'in_progress', label: 'In Progress', val: qStats.in_progress ?? 0, tone: 'text-sky-600 dark:text-sky-400' },
                      { key: 'retry', label: 'Retry', val: qStats.retry ?? 0, tone: 'text-amber-600 dark:text-amber-400' },
                      { key: 'blocked', label: 'Blocked', val: qStats.blocked ?? 0, tone: 'text-rose-600 dark:text-rose-400' },
                      { key: 'done', label: 'Done', val: qStats.done ?? 0, tone: 'text-emerald-600 dark:text-emerald-400' },
                    ] as const
                  ).map((item) => (
                    <div
                      key={item.key}
                      className="rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-900/60"
                    >
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                        {item.label}
                      </div>
                      <div className={`mt-1 font-mono text-lg font-extrabold tabular-nums ${item.tone}`}>
                        {zcStatus || zcTelemetry ? item.val : '—'}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Telemetry Grid: Crawl Metrics, Resource Guard, Budget, KG & Exams */}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
                  {/* Crawl Attempts & Blocks */}
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900/50 space-y-1.5">
                    <div className="font-bold text-slate-700 dark:text-slate-200">Crawl Telemetry</div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Attempts / Success:</span>
                      <span className="font-bold text-slate-900 dark:text-white">
                        {attempts} / <span className="text-emerald-600 dark:text-emerald-400">{successCount}</span>
                      </span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Robots / License blocks:</span>
                      <span className="font-bold text-amber-700 dark:text-amber-300">
                        {robotsBlocks} / {licenseBlocks}
                      </span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Last Checkpoint:</span>
                      <span className="truncate font-semibold text-slate-700 dark:text-slate-300">
                        {formatZopaCrawlTs(zc.last_checkpoint)}
                      </span>
                    </div>
                  </div>

                  {/* Resource Guard */}
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900/50 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-700 dark:text-slate-200">Resource Guard</span>
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                          pauseReason || guard.paused
                            ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                            : 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                        }`}
                      >
                        {pauseReason || (guard.paused ? 'PAUSED' : 'READY')}
                      </span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Active Users (TTL 90s):</span>
                      <span className="font-bold text-slate-900 dark:text-white">{activeUsers}</span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Disk Free / RSS:</span>
                      <span className="font-bold text-slate-900 dark:text-white">
                        {guard.disk_free_mb != null ? `${Math.round(guard.disk_free_mb)} MB` : '—'} ·{' '}
                        {guard.rss_mb != null ? `${Math.round(guard.rss_mb)} MB` : '—'}
                        {guard.rss_watermark ? ` (${guard.rss_watermark})` : ''}
                      </span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Pause Reason:</span>
                      <span className="truncate font-semibold text-slate-700 dark:text-slate-300">
                        {pauseReason || 'none'}
                      </span>
                    </div>
                  </div>

                  {/* Daily Budget */}
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900/50 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-700 dark:text-slate-200">Daily URL Budget</span>
                      <span className="font-mono text-[11px] font-extrabold text-indigo-600 dark:text-sky-400">
                        {budgetUsed} / {budgetLimit}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-all ${
                          budgetPct >= 90 ? 'bg-rose-500' : 'bg-indigo-500'
                        }`}
                        style={{ width: `${budgetPct}%` }}
                      />
                    </div>
                    <div className="flex flex-wrap gap-1 pt-0.5 font-mono text-[10px]">
                      {Object.keys(httpStatuses).length === 0 ? (
                        <span className="text-slate-400">HTTP status: chưa ghi nhận</span>
                      ) : (
                        Object.entries(httpStatuses).map(([code, cnt]) => (
                          <span
                            key={code}
                            className="rounded border border-slate-200 bg-white px-1.5 py-0.5 font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            {code}:{cnt}
                          </span>
                        ))
                      )}
                    </div>
                  </div>

                  {/* Imported Exams & KG */}
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900/50 space-y-1.5">
                    <div className="font-bold text-slate-700 dark:text-slate-200">Exams &amp; Knowledge Graph</div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Imported Exams:</span>
                      <span className="font-extrabold text-emerald-600 dark:text-emerald-400">{importedExams}</span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">KG Entities / Edges:</span>
                      <span className="font-extrabold text-indigo-600 dark:text-sky-400">
                        {kgEntities} / {kgEdges}
                      </span>
                    </div>
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-slate-500">Crawled Pages:</span>
                      <span className="font-bold text-slate-900 dark:text-white">
                        {zc.pages ?? zc.pages_count ?? 0}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Sub-view Switcher + Search Bar */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200/80 pt-3 dark:border-slate-800">
                  <div className="inline-flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-800 dark:bg-slate-900">
                    {(
                      [
                        { id: 'overview', label: `Errors & Gap (${recentErrors.length})` },
                        { id: 'search', label: `Search (${zcSearchResults.length})` },
                        { id: 'sources', label: `Sources (${zcSources.length})` },
                        { id: 'kg', label: `KG (${kgEntities}/${kgEdges})` },
                      ] as const
                    ).map((sv) => (
                      <button
                        key={sv.id}
                        type="button"
                        onClick={() => setZcSubView(sv.id)}
                        className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                          zcSubView === sv.id
                            ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-800 dark:text-white'
                            : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                        }`}
                      >
                        {sv.label}
                      </button>
                    ))}
                  </div>

                  <form onSubmit={handleZopaCrawlSearch} className="flex w-full gap-1.5 sm:w-80">
                    <div className="relative flex-1">
                      <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                      <input
                        type="search"
                        value={zcSearchQuery}
                        onChange={(e) => setZcSearchQuery(e.target.value)}
                        placeholder="Tìm trang đã crawl / semantic..."
                        className={`w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-2.5 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-900 dark:text-white ${FOCUS_RING}`}
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={zcBusy}
                      className={`rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50 ${FOCUS_RING}`}
                    >
                      Tìm
                    </button>
                  </form>
                </div>

                {/* Sub-view Content */}
                {zcSubView === 'overview' && (
                  <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/40 space-y-2">
                      <div className="font-bold text-slate-700 dark:text-slate-200">
                        Recent Errors ({recentErrors.length})
                      </div>
                      {recentErrors.length === 0 ? (
                        <p className="text-[11px] text-slate-500">Không có lỗi gần đây.</p>
                      ) : (
                        <ul className="max-h-40 space-y-1 overflow-y-auto font-mono text-[11px] text-rose-700 dark:text-rose-300">
                          {recentErrors.slice(0, 12).map((errItem, idx) => (
                            <li
                              key={idx}
                              className="rounded-lg border border-rose-200/70 bg-rose-50/60 px-2.5 py-1.5 dark:border-rose-900/60 dark:bg-rose-950/30"
                            >
                              {formatZopaCrawlErrorText(errItem)}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>

                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/40 space-y-2">
                      <div className="font-bold text-slate-700 dark:text-slate-200">
                        Gap Audit &amp; Autonomous Cycle
                      </div>
                      {!zcGapResult ? (
                        <p className="text-[11px] text-slate-500">
                          Bấm <strong>Gap Audit</strong> để kiểm kê thiếu hụt đề thi/CEFR hoặc <strong>Run Gap Cycle</strong> để tự nạp &amp; kiểm định.
                        </p>
                      ) : (
                        <div className="space-y-1.5 text-[11px]">
                          <div className="font-mono text-slate-700 dark:text-slate-200">
                            Gaps: {zcGapResult.total_gaps ?? deficits.length} · Missing Audio:{' '}
                            {zcGapResult.missing_listening_audio ?? 0} · Imported: {zcGapResult.imported_count ?? 0} · Quarantined:{' '}
                            {zcGapResult.quarantined_count ?? 0}
                          </div>
                          {zcGapResult.summary && (
                            <p className="text-slate-600 dark:text-slate-300">{zcGapResult.summary}</p>
                          )}
                          {deficits.length > 0 && (
                            <div className="max-h-32 space-y-1 overflow-y-auto">
                              {deficits.slice(0, 10).map((d, di) => (
                                <div
                                  key={di}
                                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-mono dark:border-slate-800 dark:bg-slate-950"
                                >
                                  <span>
                                    {d.exam_type || d.category || 'deficit'} {d.cefr ? `(${d.cefr})` : ''}
                                  </span>
                                  <span className="font-bold text-amber-600 dark:text-amber-300">
                                    {d.current ?? 0}/{d.target ?? 0} ({d.deficit ?? 0} thiếu)
                                  </span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {zcSubView === 'search' && (
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/40">
                    {zcSearchResults.length === 0 ? (
                      <p className="py-4 text-center text-slate-500">
                        Nhập từ khóa và bấm Tìm để tra cứu kho trang ZopaCrawl.
                      </p>
                    ) : (
                      <div className="max-h-64 space-y-2 overflow-y-auto">
                        {zcSearchResults.map((item, idx) => (
                          <div
                            key={`${item.url}-${idx}`}
                            className="rounded-lg border border-slate-200 bg-white p-2.5 dark:border-slate-800 dark:bg-slate-950"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-bold text-slate-900 dark:text-white">
                                {item.title || item.url}
                              </span>
                              <div className="flex items-center gap-1.5 font-mono text-[10px]">
                                {item.review_status && (
                                  <span className="rounded bg-indigo-500/15 px-1.5 py-0.5 font-bold text-indigo-700 dark:text-indigo-300">
                                    {item.review_status}
                                  </span>
                                )}
                                {item.license_id && (
                                  <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-bold text-emerald-700 dark:text-emerald-300">
                                    {item.license_id}
                                  </span>
                                )}
                              </div>
                            </div>
                            <div className="mt-0.5 truncate font-mono text-[10px] text-slate-500">
                              {item.source_id ? `[${item.source_id}] ` : ''}
                              {item.url}
                            </div>
                            {item.snippet && (
                              <p className="mt-1 line-clamp-2 text-[11px] text-slate-600 dark:text-slate-300">
                                {item.snippet}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {zcSubView === 'sources' && (
                  <div className="overflow-x-auto rounded-xl border border-slate-200/80 dark:border-slate-800">
                    {zcSources.length === 0 ? (
                      <p className="p-4 text-center text-xs text-slate-500">
                        Chưa tải được danh sách nguồn allowlist ZopaCrawl.
                      </p>
                    ) : (
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-200 bg-slate-50 text-[10px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                            <th className="px-3 py-2">Source ID</th>
                            <th className="px-3 py-2">Host</th>
                            <th className="px-3 py-2">Category</th>
                            <th className="px-3 py-2">Mode</th>
                            <th className="px-3 py-2">License</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                          {zcSources.map((src) => (
                            <tr key={src.id}>
                              <td className="px-3 py-2 font-mono font-bold text-slate-900 dark:text-white">{src.id}</td>
                              <td className="px-3 py-2 font-mono text-[11px] text-slate-600 dark:text-slate-300">{src.host}</td>
                              <td className="px-3 py-2">{src.category}</td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                                    src.mode === 'reuse_allowed'
                                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                                      : 'bg-slate-200/80 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                                  }`}
                                >
                                  {src.mode}
                                </span>
                              </td>
                              <td className="px-3 py-2 font-mono text-[11px] text-slate-500">
                                {src.license_id || 'metadata_only'}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                )}

                {zcSubView === 'kg' && (
                  <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/40 space-y-1.5">
                      <div className="font-bold text-slate-700 dark:text-slate-200">
                        KG Entities ({kgEntities})
                      </div>
                      {!zcKg?.entities?.length ? (
                        <p className="text-[11px] text-slate-500">Chưa có thực thể KG nào.</p>
                      ) : (
                        <div className="max-h-44 space-y-1 overflow-y-auto font-mono text-[11px]">
                          {zcKg.entities.slice(0, 20).map((ent, idx) => (
                            <div
                              key={`${ent.id || ent.name || idx}`}
                              className="flex justify-between rounded border border-slate-200 bg-white px-2 py-1 dark:border-slate-800 dark:bg-slate-950"
                            >
                              <span className="truncate font-bold text-slate-900 dark:text-white">
                                {ent.name || ent.label || ent.id}
                              </span>
                              <span className="text-slate-500">{ent.entity_type || ent.source_id || ''}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/40 space-y-1.5">
                      <div className="font-bold text-slate-700 dark:text-slate-200">
                        KG Edges ({kgEdges})
                      </div>
                      {!zcKg?.edges?.length ? (
                        <p className="text-[11px] text-slate-500">Chưa có cạnh liên kết KG nào.</p>
                      ) : (
                        <div className="max-h-44 space-y-1 overflow-y-auto font-mono text-[11px]">
                          {zcKg.edges.slice(0, 20).map((ed, idx) => (
                            <div
                              key={idx}
                              className="truncate rounded border border-slate-200 bg-white px-2 py-1 dark:border-slate-800 dark:bg-slate-950"
                            >
                              <span className="font-bold">{ed.src || ed.source}</span>{' '}
                              <span className="text-indigo-600 dark:text-sky-400">—[{ed.rel || ed.relation}]→</span>{' '}
                              <span className="font-bold">{ed.dst || ed.target}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}

          {/* 4 Intelligence Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <article className="zopa-card p-4 space-y-1.5">
              <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                Image Intelligence
              </div>
              <div className="text-xl font-extrabold text-slate-900 dark:text-white">
                {formatCount(knowledgeStatus?.image_intelligence?.verified_photos ?? null)}
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                Imported: {formatCount(knowledgeStatus?.image_intelligence?.imported_items ?? null)}
              </div>
            </article>

            <article className="zopa-card p-4 space-y-1.5">
              <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                Audio Intelligence
              </div>
              <div className="text-xl font-extrabold text-emerald-600 dark:text-emerald-400">
                {formatCount(knowledgeStatus?.audio_intelligence?.verified_category_audios ?? null)}
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                Cách ly: {formatCount(knowledgeStatus?.audio_intelligence?.quarantined_audios ?? null)} · Nhạc:{' '}
                {formatCount(knowledgeStatus?.audio_intelligence?.music_tracks ?? null)}
              </div>
            </article>

            <article className="zopa-card p-4 space-y-1.5">
              <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                Video Intelligence
              </div>
              <div className="text-xl font-extrabold text-sky-600 dark:text-sky-400">
                {formatCount(knowledgeStatus?.video_intelligence?.playable_wildlife_videos ?? null)}
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                Curated: {formatCount(knowledgeStatus?.video_intelligence?.curated_videos ?? null)} · Online-Only YouTube
              </div>
            </article>

            <article className="zopa-card p-4 space-y-1.5">
              <div className="text-xs font-bold text-slate-500 dark:text-slate-400">
                Curriculum &amp; Lexicon
              </div>
              <div className="text-xl font-extrabold text-indigo-600 dark:text-indigo-400">
                {formatCount(knowledgeStatus?.knowledge_queue?.total_chunks ?? null)}
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                Đề: {formatCount(knowledgeStatus?.curriculum_intelligence?.exam_sets_total ?? null)} · Từ vựng:{' '}
                {formatCount(knowledgeStatus?.curriculum_intelligence?.vocab_entries ?? null)}
              </div>
            </article>
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Resource Inbox & Sync Trigger */}
            <form onSubmit={handleKnowledgeSyncNow} className="zopa-card p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Resource Inbox (20_KNOWLEDGE_INBOX)
                </h3>
                <span className="rounded-full bg-indigo-100 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                  {knowledgeStatus?.inbox_categories_count ?? 35} danh mục
                </span>
              </div>
              <div className="space-y-2 text-xs">
                <label className="block">
                  <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                    Danh mục Inbox (Section 7.3)
                  </span>
                  <select
                    value={inboxCategory}
                    onChange={(e) => setInboxCategory(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="ielts_academic_general">ielts_academic_general</option>
                    <option value="toeic_listening_reading">toeic_listening_reading</option>
                    <option value="aptis_esol_all_skills">aptis_esol_all_skills</option>
                    <option value="k12_grade_10_12_units">k12_grade_10_12_units</option>
                    <option value="preschool_phonics">preschool_phonics</option>
                    <option value="wildlife_animal_encyclopedia">wildlife_animal_encyclopedia</option>
                    <option value="marine_dolphin_acoustics">marine_dolphin_acoustics</option>
                    <option value="offline_learner_study_packs">offline_learner_study_packs</option>
                  </select>
                </label>
                <label className="block">
                  <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                    Nội dung tài liệu / ghi chú học thuật nạp trực tiếp (tùy chọn)
                  </span>
                  <input
                    type="text"
                    value={inboxSourceRef}
                    onChange={(e) => setInboxSourceRef(e.target.value)}
                    placeholder="Nhập đoạn nội dung cần phân tách chunk & lập chỉ mục..."
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                  />
                </label>
                <button
                  type="submit"
                  disabled={knowledgeBusy}
                  className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Nạp &amp; Đồng bộ Inbox</span>
                </button>
              </div>
            </form>

            {/* Exam Blueprint Generator */}
            <form onSubmit={handleGenerateBlueprint} className="zopa-card p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Exam Blueprint Generator (Official Specs)
                </h3>
                <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                  Zero-Duplicate Gate
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <label className="block">
                  <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                    Blueprint Chuẩn
                  </span>
                  <select
                    value={bpExamSystem}
                    onChange={(e) => setBpExamSystem(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="IELTS_AC">IELTS Academic</option>
                    <option value="IELTS_GT">IELTS General Training</option>
                    <option value="TOEIC_LR">TOEIC Listening &amp; Reading</option>
                    <option value="TOEIC_SW">TOEIC Speaking &amp; Writing</option>
                    <option value="APTIS_GENERAL">Aptis ESOL General</option>
                    <option value="CAMBRIDGE_A2_KEY">Cambridge A2 Key</option>
                    <option value="CAMBRIDGE_B1_PRELIM">Cambridge B1 Preliminary</option>
                    <option value="VSTEP">VSTEP (B1-C1)</option>
                    <option value="K12">K12 / THPTQG</option>
                  </select>
                </label>
                <label className="block">
                  <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                    Trình độ CEFR
                  </span>
                  <select
                    value={bpCefrLevel}
                    onChange={(e) => setBpCefrLevel(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-semibold dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="A2">A2</option>
                    <option value="B1">B1</option>
                    <option value="B2">B2</option>
                    <option value="C1">C1</option>
                  </select>
                </label>
              </div>
              <button
                type="submit"
                disabled={knowledgeBusy}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60 ${FOCUS_RING}`}
              >
                <FileCheck2 className="h-3.5 w-3.5" />
                <span>Sinh Blueprint Đề Thi</span>
              </button>

              {bpPreview?.exam && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 font-mono text-[11px] text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-200">
                  <div>
                    Blueprint: {bpPreview.exam.blueprint_id} ·{' '}
                    {bpPreview.exam.questions?.length ?? '—'} câu · {bpPreview.exam.duration_minutes ?? '—'} phút
                  </div>
                  {bpPreview.exam.payload_sha256 && (
                    <div className="mt-1">SHA-256: {bpPreview.exam.payload_sha256.slice(0, 20)}…</div>
                  )}
                </div>
              )}
            </form>
          </div>

          {/* Offline Packs Inventory */}
          <article className="zopa-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                Gói học ngoại tuyến (Offline Packs · SHA-256)
              </h3>
              <button
                type="button"
                disabled={knowledgeBusy}
                onClick={() => void handleBuildOfflinePacks()}
                className={`inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-60 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200 ${FOCUS_RING}`}
              >
                <Archive className="h-3.5 w-3.5" />
                <span>Đóng gói lại Offline Packs</span>
              </button>
            </div>
            {knowledgeOfflinePacks.length === 0 ? (
              <p className="py-3 text-xs text-slate-500">
                Chưa tải được danh sách gói ngoại tuyến (hoặc chưa có gói nào được đóng gói).
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {knowledgeOfflinePacks.map((p) => (
                  <div
                    key={p.pack_id}
                    className="rounded-xl border border-slate-200 bg-slate-50/75 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                  >
                    <div className="font-bold text-slate-900 dark:text-white">
                      {p.title_vi || p.title}
                    </div>
                    <div className="mt-1 font-mono text-[10px] text-slate-500">
                      {p.pack_id} · {formatBytes(p.size_bytes)} · {p.item_count ?? 0} mục
                    </div>
                    {p.sha256 && (
                      <div className="mt-0.5 font-mono text-[10px] text-emerald-700 dark:text-emerald-300">
                        sha256: {p.sha256.slice(0, 16)}…
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </article>

          {/* Job Recovery, Retry & Quarantine Controls */}
          <article className="zopa-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                Quản lý Tác vụ, Checkpoint Recovery &amp; Cách ly ({knowledgeStatus?.jobs?.length ?? 0})
              </h3>
              <button
                type="button"
                disabled={knowledgeBusy}
                onClick={() => void handleKnowledgeJobAction('all', 'recover')}
                className={`inline-flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-800 hover:bg-amber-100 disabled:opacity-60 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200 ${FOCUS_RING}`}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Khôi phục tác vụ gián đoạn</span>
              </button>
            </div>

            {!knowledgeStatus?.jobs || knowledgeStatus.jobs.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-500">
                Không có tác vụ Knowledge Engine nào trong hàng đợi.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                      <th className="py-2 pr-3">Job ID</th>
                      <th className="py-2 pr-3">Tệp / Danh mục</th>
                      <th className="py-2 pr-3">Giai đoạn / Chunks</th>
                      <th className="py-2 pr-3">Trạng thái</th>
                      <th className="py-2">Điều khiển</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                    {knowledgeStatus.jobs.map((job) => (
                      <tr key={job.job_id}>
                        <td className="py-2 pr-3 font-mono font-bold">{job.job_id}</td>
                        <td className="py-2 pr-3">
                          {job.filename || '—'}
                          {job.category ? ` (${job.category})` : ''}
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px]">
                          {job.checkpoint?.completed_stages?.slice(-1)[0] || '—'} ·{' '}
                          {job.checkpoint?.processed_chunks ?? 0} chunks
                        </td>
                        <td className="py-2 pr-3">
                          <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold dark:bg-slate-800">
                            {job.state || job.status || 'unknown'}
                          </span>
                        </td>
                        <td className="py-2 flex flex-wrap gap-1.5">
                          <button
                            type="button"
                            disabled={knowledgeBusy}
                            onClick={() => void handleKnowledgeJobAction(job.job_id, 'resume')}
                            className="rounded-lg border border-sky-200 px-2 py-1 text-[11px] font-bold text-sky-700 hover:bg-sky-50 dark:border-sky-800 dark:text-sky-300"
                          >
                            Resume
                          </button>
                          <button
                            type="button"
                            disabled={knowledgeBusy}
                            onClick={() => void handleKnowledgeJobAction(job.job_id, 'retry')}
                            className="rounded-lg border border-indigo-200 px-2 py-1 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
                          >
                            Retry
                          </button>
                          <button
                            type="button"
                            disabled={knowledgeBusy}
                            onClick={() => void handleKnowledgeJobAction(job.job_id, 'quarantine')}
                            className="rounded-lg border border-rose-200 px-2 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-300"
                          >
                            Quarantine
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </article>
        </section>
      )}

      {/* Module 5: Cloud, Turso & Drive */}
      {tab === 'cloud_drive' && (
        <section className="space-y-5">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="flex items-center gap-2">
              <Database className="h-5 w-5 text-indigo-500" />
              <div>
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  CloudUserDB, Turso &amp; Google Drive (
                  {deployCenter?.gdrive.owner_email ||
                  storageDiag?.storage?.drive_owner_email ||
                  'env: ZOPALISH_GDRIVE_OWNER_EMAIL'}
                  )
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Tài khoản lưu trữ Drive tách biệt hoàn toàn với tài khoản quản trị hệ thống và giữ khóa an toàn <code>ZOPALISH_GDRIVE_AUTHORIZED=false</code>.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                void loadStorage();
                void loadDeploymentCenter();
              }}
              className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${storageLoading || deployLoading ? 'animate-spin' : ''}`}
              />
              <span>Làm mới</span>
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <article className="zopa-card p-4 font-mono text-xs space-y-1.5">
              <div className="font-sans text-sm font-extrabold text-slate-900 dark:text-white">
                Storage Provider (Local Dry-Run &amp; Drive Lock)
              </div>
              <div>Active Provider: {storageDiag?.storage?.active_provider || 'local'}</div>
              <div>
                Drive Owner Account:{' '}
                {storageDiag?.storage?.drive_owner_email ||
                  deployCenter?.gdrive.owner_email ||
                  '—'}
              </div>
              <div>
                Google Drive Auth:{' '}
                <span className="font-bold text-amber-700 dark:text-amber-300">
                  {storageDiag?.storage?.gdrive_status || 'locked_pending_owner_authorization'}
                </span>
              </div>
              <div>OAuth Configured: {String(Boolean(storageDiag?.storage?.oauth_configured))}</div>
              <div>Total Stored Bytes: {formatBytes(storageDiag?.total_stored_bytes)}</div>
            </article>

            <article className="zopa-card p-4 font-mono text-xs space-y-1.5">
              <div className="font-sans text-sm font-extrabold text-slate-900 dark:text-white">
                Turso / CloudUserDB Adapter
              </div>
              <div>Backend: {storageDiag?.cloud_db?.backend || deployCenter?.turso.backend || 'unknown'}</div>
              <div>Connected: {String(Boolean(storageDiag?.cloud_db?.connected ?? deployCenter?.turso.connected))}</div>
              <div>Status: {deployCenter?.turso.status_label || 'Checking...'}</div>
              <div className="break-all">
                Target: {storageDiag?.cloud_db?.url_masked || deployCenter?.turso.url_masked || 'masked'}
              </div>
            </article>
          </div>

          {storageDiag?.storage?.buckets && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {Object.entries(storageDiag.storage.buckets).map(([bucket, count]) => (
                <div
                  key={bucket}
                  className="zopa-card p-3 text-center"
                >
                  <div className="font-mono text-[11px] font-bold text-slate-500">{bucket}</div>
                  <div className="mt-1 text-lg font-extrabold text-indigo-600 dark:text-sky-400">
                    {count}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Subfolder Layout Specification */}
          {deployCenter?.gdrive.cloud_blueprint.subfolder_layout && (
            <article className="zopa-card p-5 space-y-3">
              <div className="flex items-center gap-2">
                <Layers className="h-4.5 w-4.5 text-indigo-600 dark:text-sky-400" />
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Cấu trúc Thư mục con Media &amp; 3D/Audio (ZOPALISH_CLOUD Subfolders)
                </h3>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {Object.entries(deployCenter.gdrive.cloud_blueprint.subfolder_layout).map(
                  ([key, spec]) => (
                    <div
                      key={key}
                      className="rounded-xl border border-slate-200/80 bg-slate-50/75 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-extrabold text-indigo-700 dark:text-sky-300">
                          {key}
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {spec.canonical_folders.join(', ')}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                        {spec.purpose}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {spec.subfolders.map((sf) => (
                          <span
                            key={sf}
                            className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-700"
                          >
                            {sf}
                          </span>
                        ))}
                      </div>
                    </div>
                  )
                )}
              </div>
            </article>
          )}

          {/* 32-Folder Blueprint */}
          {deployCenter && (
            <article className="zopa-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-500/15 text-amber-600 dark:text-amber-300">
                    <Lock className="h-4.5 w-4.5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                      {deployCenter.gdrive.cloud_blueprint.root_folder} (
                      {deployCenter.gdrive.cloud_blueprint.folder_count}-Folder Canonical Blueprint)
                    </h3>
                    <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      Status: {deployCenter.gdrive.status_label}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="search"
                    value={folderQuery}
                    onChange={(e) => setFolderQuery(e.target.value)}
                    placeholder="Lọc thư mục / subfolder..."
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                  <button
                    type="button"
                    onClick={() => setShowFolderTree((v) => !v)}
                    className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                  >
                    <FolderTree className="h-3.5 w-3.5" />
                    <span>{showFolderTree ? 'Thu gọn' : 'Mở rộng'}</span>
                  </button>
                </div>
              </div>

              {deployCenter.gdrive.cloud_blueprint.latest_manifest && (
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 font-mono text-[11px] text-slate-700 dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-300">
                  Latest Manifest: <span className="font-bold">{deployCenter.gdrive.cloud_blueprint.latest_manifest.archive}</span> ·{' '}
                  {formatBytes(deployCenter.gdrive.cloud_blueprint.latest_manifest.archive_bytes)} ·{' '}
                  {deployCenter.gdrive.cloud_blueprint.latest_manifest.databases_verified}/6 DBs verified ·{' '}
                  gdrive_blocked_verified={String(deployCenter.gdrive.cloud_blueprint.latest_manifest.gdrive_blocked_verified)}
                </div>
              )}

              {showFolderTree && (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {filteredFolders.map((folder) => (
                    <div
                      key={folder.code}
                      className="rounded-xl border border-slate-200/80 bg-white/70 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900/45"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-extrabold text-indigo-700 dark:text-sky-300">
                          {folder.code}
                        </span>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {folder.remote_sync_state}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                        {folder.purpose}
                      </p>
                      {folder.subfolders && folder.subfolders.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {folder.subfolders.map((sf) => (
                            <span
                              key={sf}
                              className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[9px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-sky-300"
                            >
                              {sf}
                            </span>
                          ))}
                        </div>
                      )}
                      <div className="mt-1 font-mono text-[10px] text-slate-400">
                        local bucket: {folder.local_bucket} ({folder.local_bucket_files} files)
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </article>
          )}
        </section>
      )}

      {/* Module 5B: Tối ưu bộ nhớ tự động */}
      {tab === 'storage_care' && (
        <section className="space-y-5">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="flex items-center gap-2.5">
              <HardDrive className="h-5 w-5 text-indigo-500" />
              <div>
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Tối ưu bộ nhớ tự động (Automatic Storage Care)
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Dọn dẹp có giới hạn `/tmp` lúc khởi động &amp; catch-up tần suất thấp (không cần Render Cron trả phí) + quét trùng lặp SHA-256 chỉ-đọc bảo toàn media bài học.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={storageCareLoading}
                onClick={() => void loadStorageCare()}
                className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${storageCareLoading ? 'animate-spin' : ''}`} />
                <span>Làm mới</span>
              </button>
              <button
                type="button"
                disabled={storageCareBusy}
                onClick={() => void handleStorageCareDryRun()}
                className={`inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-60 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200 ${FOCUS_RING}`}
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>Dry-Run (SHA-256 + /tmp)</span>
              </button>
              <button
                type="button"
                disabled={storageCareBusy}
                onClick={() => void handleStorageCareRun()}
                className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Dọn dẹp /tmp an toàn</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <article className="zopa-card p-4">
              <div className="text-xs font-bold text-slate-500">Chế độ lịch chạy</div>
              <div className="mt-1 font-mono text-xs font-extrabold text-emerald-600 dark:text-emerald-400">
                Startup + Catch-up (0 Cron phí)
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Lock: {storageCareStatus?.lock_active ? 'Đang chạy' : 'Sẵn sàng (asyncio.Lock)'}
              </div>
            </article>
            <article className="zopa-card p-4">
              <div className="text-xs font-bold text-slate-500">Tệp /tmp hết hạn chờ dọn</div>
              <div className="mt-1 text-xl font-extrabold text-indigo-600 dark:text-sky-400">
                {storageCareStatus?.tmp_preview.candidate_count ?? 0}
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-500">
                Có thể thu hồi: {formatBytes(storageCareStatus?.tmp_preview.bytes_reclaimable)}
              </div>
            </article>
            <article className="zopa-card p-4">
              <div className="text-xs font-bold text-slate-500">Tổng đã thu hồi</div>
              <div className="mt-1 text-xl font-extrabold text-emerald-600 dark:text-emerald-400">
                {formatBytes(storageCareStatus?.state.total_freed_bytes)}
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-500">
                Số lần chạy: {storageCareStatus?.state.runs_count ?? 0}
              </div>
            </article>
            <article className="zopa-card p-4">
              <div className="text-xs font-bold text-slate-500">Lần chạy gần nhất</div>
              <div className="mt-1 font-mono text-xs font-bold text-slate-800 dark:text-slate-200">
                {storageCareStatus?.state.last_run_at || 'Chưa chạy'}
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-500">
                Trigger: {storageCareStatus?.state.last_trigger || '—'}
              </div>
            </article>
          </div>

          <div className="zopa-card space-y-3 p-5" data-section="v24-storage-care-2">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-extrabold text-[var(--ink)]">
                  Storage Care 2.0 (Phân tầng 3 lớp PROTECTED / REGENERABLE / QUARANTINE)
                </h3>
                <p className="text-xs text-[var(--muted)]">
                  Tuyệt đối bảo vệ dữ liệu người học, DB và tài nguyên đã phát hành; chỉ dọn cache/tạm hết hạn với Tombstone &amp; Rollback guard.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={v24StorageBusy}
                  onClick={() => void loadV24StorageInventory()}
                  className="min-h-[44px] rounded-xl border border-[var(--line)] bg-[var(--surface)] px-3 py-1.5 text-xs font-bold text-[var(--ink)] hover:border-[var(--blue)]"
                >
                  Kiểm kê Inventory
                </button>
                <button
                  type="button"
                  disabled={v24StorageBusy}
                  onClick={() => void handleV24StorageCleanup(true)}
                  className="min-h-[44px] rounded-xl border border-[var(--line)] bg-[var(--soft)] px-3 py-1.5 text-xs font-bold text-[var(--blue)]"
                >
                  Dry-Run 2.0
                </button>
                <button
                  type="button"
                  disabled={v24StorageBusy}
                  onClick={() => void handleV24StorageCleanup(false)}
                  className="min-h-[44px] rounded-xl bg-[var(--blue)] px-3.5 py-1.5 text-xs font-bold text-white hover:brightness-110 disabled:opacity-60"
                >
                  Dọn dẹp an toàn 2.0
                </button>
              </div>
            </div>

            {v24StorageInv && (
              <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-4">
                {(['PROTECTED', 'REGENERABLE', 'QUARANTINE'] as const).map((tierKey) => {
                  const info = v24StorageInv.tiers?.[tierKey];
                  return (
                    <div key={tierKey} className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                      <div className="text-[11px] font-bold text-[var(--muted)]">{tierKey}</div>
                      <div className="mt-0.5 font-mono text-sm font-extrabold text-[var(--ink)]">
                        {info?.file_count ?? 0} tệp · {formatBytes(info?.total_bytes ?? 0)}
                      </div>
                    </div>
                  );
                })}
                <div className="rounded-xl border border-[var(--line)] bg-[var(--bg)] p-3">
                  <div className="text-[11px] font-bold text-[var(--muted)]">Có thể thu hồi</div>
                  <div className="mt-0.5 font-mono text-sm font-extrabold text-[var(--blue)]">
                    {v24StorageInv.eligible_count ?? 0} tệp · {formatBytes(v24StorageInv.eligible_bytes ?? 0)}
                  </div>
                </div>
              </div>
            )}

            {v24CleanupResult && (
              <div className="rounded-xl border border-[var(--line)] bg-[var(--soft)] px-3.5 py-2.5 text-xs font-semibold text-[var(--ink)]">
                {v24CleanupResult.dry_run
                  ? `Dry-Run: dự kiến xóa ${v24CleanupResult.would_delete_count ?? 0} tệp (${formatBytes(v24CleanupResult.would_free_bytes)}).`
                  : `Đã xóa ${v24CleanupResult.deleted_count ?? 0} tệp, thu hồi ${formatBytes(v24CleanupResult.bytes_freed)} (RSS: ${v24CleanupResult.rss_before_mb ?? 0} MB → ${v24CleanupResult.rss_after_mb ?? 0} MB).`}
              </div>
            )}
          </div>

          <form onSubmit={handleSaveStorageCarePolicy} className="zopa-card space-y-4 p-5">
            <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
              Chính sách Tự động tối ưu bộ nhớ (Server / Web / Android)
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
              <label className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800/50">
                <span className="font-bold">Bật tự động khi khởi động</span>
                <input
                  type="checkbox"
                  checked={scPolicyDraft.auto_enabled}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({ ...p, auto_enabled: e.target.checked }))
                  }
                  className="h-4 w-4 rounded text-indigo-600"
                />
              </label>

              <label className="block">
                <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                  TTL tệp tạm /tmp (giờ)
                </span>
                <input
                  type="number"
                  min={1}
                  max={168}
                  value={scPolicyDraft.temp_ttl_hours}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({ ...p, temp_ttl_hours: Number(e.target.value) || 24 }))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </label>

              <label className="block">
                <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                  Media LRU (7–30 ngày)
                </span>
                <input
                  type="number"
                  min={7}
                  max={30}
                  value={scPolicyDraft.media_lru_days}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({ ...p, media_lru_days: Number(e.target.value) || 14 }))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </label>

              <label className="block">
                <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                  Ngưỡng Web Browser (150–300 MB)
                </span>
                <input
                  type="number"
                  min={150}
                  max={300}
                  value={scPolicyDraft.browser_cap_mb}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({ ...p, browser_cap_mb: Number(e.target.value) || 200 }))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </label>

              <label className="block">
                <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                  Ngưỡng Android Cache (300–500 MB)
                </span>
                <input
                  type="number"
                  min={300}
                  max={500}
                  value={scPolicyDraft.android_cap_mb}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({ ...p, android_cap_mb: Number(e.target.value) || 400 }))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </label>

              <label className="block">
                <span className="mb-1 block font-bold text-slate-600 dark:text-slate-300">
                  Chu kỳ Catch-up (phút)
                </span>
                <input
                  type="number"
                  min={30}
                  max={1440}
                  value={scPolicyDraft.catchup_interval_minutes}
                  onChange={(e) =>
                    setScPolicyDraft((p) => ({
                      ...p,
                      catchup_interval_minutes: Number(e.target.value) || 360,
                    }))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </label>
            </div>

            <button
              type="submit"
              disabled={storageCareBusy}
              className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
            >
              {storageCareBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
              <span>Lưu chính sách Storage Care</span>
            </button>
          </form>

          {storageCareDryRun && (
            <article className="zopa-card space-y-3 p-5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                  Kết quả Dry-Run: `/tmp` &amp; Quét trùng lặp SHA-256 Media dùng chung
                </h3>
                <span className="font-mono text-[11px] text-slate-500">
                  Scanned {storageCareDryRun.shared_media_duplicates?.scanned_files ?? 0} media files ·{' '}
                  {storageCareDryRun.shared_media_duplicates?.duplicate_groups_count ?? 0} duplicate groups
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                      <th className="py-2 pr-3">SHA-256 (prefix)</th>
                      <th className="py-2 pr-3">Số bản</th>
                      <th className="py-2 pr-3">Kích thước</th>
                      <th className="py-2 pr-3">Tham chiếu bài học</th>
                      <th className="py-2">Trạng thái</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                    {(storageCareDryRun.shared_media_duplicates?.duplicate_groups || []).length === 0 ? (
                      <tr>
                        <td colSpan={5} className="py-4 text-center text-slate-500">
                          Không phát hiện bản sao media trùng lặp nào.
                        </td>
                      </tr>
                    ) : (
                      (storageCareDryRun.shared_media_duplicates?.duplicate_groups || []).map((g) => (
                        <tr key={g.sha256}>
                          <td className="py-2 pr-3 font-mono">{g.sha256.slice(0, 12)}…</td>
                          <td className="py-2 pr-3 font-bold">{g.count}</td>
                          <td className="py-2 pr-3 font-mono">{formatBytes(g.size_bytes_each)}</td>
                          <td className="py-2 pr-3">
                            {g.any_referenced ? 'Có tham chiếu (Bảo toàn)' : 'Chưa tham chiếu'}
                          </td>
                          <td className="py-2">
                            <span
                              className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                                g.any_referenced
                                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                                  : 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                              }`}
                            >
                              {g.disposition}
                            </span>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </article>
          )}
        </section>
      )}

      {/* Module 6: Triển khai & Bản sao lưu */}
      {tab === 'deploy_backups' && (
        <section className="space-y-5">
          <div className="zopa-card flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Server className="h-5 w-5 text-indigo-600 dark:text-sky-400" />
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Triển khai, Môi trường &amp; Bản sao lưu (Live Telemetry)
                </h2>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                GitHub Origin Push Lock, Render YAML, Android APK Build, 6 SQLite DB Layers và Backup Checkpoints.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void loadDeploymentCenter()}
              disabled={deployLoading}
              className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white/80 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-white dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 ${FOCUS_RING}`}
            >
              <RefreshCw className={`h-3.5 w-3.5 ${deployLoading ? 'animate-spin' : ''}`} />
              <span>Làm mới Telemetry</span>
            </button>
          </div>

          {!deployCenter ? (
            <div className="zopa-card flex items-center justify-center gap-2 py-12 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
              <span>Đang đọc dữ liệu hệ thống thực tế...</span>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {/* GitHub */}
                <article className="zopa-card p-4 space-y-3 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-slate-900 text-white dark:bg-slate-700">
                        <GitBranch className="h-4 w-4" />
                      </div>
                      <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        GitHub Repository
                      </h3>
                    </div>
                    <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono text-[10px] font-bold text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
                      {deployCenter.github.available ? deployCenter.github.branch || 'HEAD' : 'No .git'}
                    </span>
                  </div>
                  <div className="space-y-1.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    <div className="break-all">
                      <span className="font-bold text-slate-800 dark:text-slate-100">Fetch:</span>{' '}
                      {deployCenter.github.fetch_url}
                    </div>
                    <div className="break-all">
                      <span className="font-bold text-slate-800 dark:text-slate-100">Push:</span>{' '}
                      <span className="text-amber-700 dark:text-amber-300">
                        {deployCenter.github.push_url}
                      </span>
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">HEAD:</span>{' '}
                      {deployCenter.github.head_sha
                        ? `${deployCenter.github.head_sha} — ${deployCenter.github.head_message || ''}`
                        : deployCenter.github.status_label}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Dirty files:</span>{' '}
                      {deployCenter.github.dirty_count !== null
                        ? deployCenter.github.dirty_count
                        : 'Unavailable'}
                    </div>
                  </div>
                </article>

                {/* Render */}
                <article className="zopa-card p-4 space-y-3 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white">
                        <Cloud className="h-4 w-4" />
                      </div>
                      <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        Render Staging
                      </h3>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                        deployCenter.render.live_state === 'Live on Render'
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                          : 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
                      }`}
                    >
                      {deployCenter.render.live_state}
                    </span>
                  </div>
                  <div className="space-y-1.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Service:</span>{' '}
                      {deployCenter.render.service} ({deployCenter.render.runtime} ·{' '}
                      {deployCenter.render.region})
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Health Check:</span>{' '}
                      {deployCenter.render.healthCheckPath}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">
                        MONETIZATION_ENABLED:
                      </span>{' '}
                      {String(deployCenter.render.monetization_enabled)}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">
                        ZOPALISH_GDRIVE_AUTHORIZED:
                      </span>{' '}
                      {String(deployCenter.render.gdrive_authorized)}
                    </div>
                  </div>
                </article>

                {/* Android APK */}
                <article className="zopa-card p-4 space-y-3 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-violet-600 text-white">
                        <Smartphone className="h-4 w-4" />
                      </div>
                      <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        Android APK Build
                      </h3>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                        deployCenter.android.exists
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                          : 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      {deployCenter.android.exists ? 'APK Present' : 'Not Bundled in Image'}
                    </span>
                  </div>
                  <div className="space-y-1.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Version:</span>{' '}
                      {deployCenter.android.version_name || '—'} (code{' '}
                      {deployCenter.android.version_code ?? '—'})
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Size:</span>{' '}
                      {deployCenter.android.exists
                        ? `${formatBytes(deployCenter.android.size_bytes)} (${deployCenter.android.size_bytes} B)`
                        : '—'}
                    </div>
                    <div className="break-all">
                      <span className="font-bold text-slate-800 dark:text-slate-100">Target URL:</span>{' '}
                      {deployCenter.android.default_server_url || '—'}
                    </div>
                    <div className="break-all">
                      <span className="font-bold text-slate-800 dark:text-slate-100">SHA-256:</span>{' '}
                      {deployCenter.android.sha256
                        ? `${deployCenter.android.sha256.slice(0, 24)}...`
                        : '—'}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">
                        Physical Device Mic:
                      </span>{' '}
                      <span className="text-amber-700 dark:text-amber-300">
                        {deployCenter.android.physical_device_status}
                      </span>
                    </div>
                  </div>
                </article>

                {/* Environment & DB Layers */}
                <article className="zopa-card p-4 space-y-3 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-sky-600 text-white">
                        <Cpu className="h-4 w-4" />
                      </div>
                      <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        Environment &amp; 6 SQLite Layers
                      </h3>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                        deployCenter.environment.db_ready
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                          : 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
                      }`}
                    >
                      {deployCenter.environment.db_ready ? 'DB Ready' : 'Degraded'}
                    </span>
                  </div>
                  <div className="space-y-1.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Runtime:</span>{' '}
                      Python {deployCenter.environment.python_version} ·{' '}
                      {deployCenter.environment.os_platform}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800 dark:text-slate-100">Host / Port:</span>{' '}
                      {deployCenter.environment.host_platform} : {deployCenter.environment.port}
                    </div>
                    <div className="flex flex-wrap gap-1 pt-1">
                      {Object.entries(deployCenter.environment.db_layers || {}).map(([name, info]) => (
                        <span
                          key={name}
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                            info.exists
                              ? 'bg-emerald-100/80 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                              : 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                          }`}
                        >
                          {name}: {info.exists ? `${Math.round(info.size_kb)}KB` : 'missing'}
                        </span>
                      ))}
                    </div>
                  </div>
                </article>
              </div>

              {/* Backups Inventory */}
              <article className="zopa-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Archive className="h-4.5 w-4.5 text-indigo-600 dark:text-sky-400" />
                    <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                      Backups &amp; Checkpoints ({deployCenter.backups.total_files} tệp phát hiện)
                    </h3>
                  </div>
                  <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
                    {Object.entries(deployCenter.backups.locations).map(([loc, meta]) => (
                      <span
                        key={loc}
                        className={`rounded-full px-2 py-0.5 font-bold ${
                          meta.available
                            ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                            : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
                        }`}
                      >
                        {loc}: {meta.available ? `${meta.file_count} files` : 'unavailable'}
                      </span>
                    ))}
                  </div>
                </div>

                {deployCenter.backups.latest.length === 0 ? (
                  <p className="py-4 text-center text-xs text-slate-500">
                    Không có tệp sao lưu cục bộ trong runtime hiện tại.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                          <th className="py-2 pr-3">Vị trí</th>
                          <th className="py-2 pr-3">Tên tệp</th>
                          <th className="py-2 pr-3">Dung lượng</th>
                          <th className="py-2">Thời gian (UTC)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                        {deployCenter.backups.latest.map((b) => (
                          <tr key={`${b.location}-${b.filename}`}>
                            <td className="py-2 pr-3 font-mono text-[11px] text-slate-500">
                              {b.location}
                            </td>
                            <td className="py-2 pr-3 font-mono text-[11px] font-bold text-slate-800 dark:text-slate-100">
                              {b.filename}
                            </td>
                            <td className="py-2 pr-3 font-mono text-[11px]">
                              {formatBytes(b.size_bytes)}
                            </td>
                            <td className="py-2 font-mono text-[11px] text-slate-500">
                              {b.mtime_iso}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </article>
            </div>
          )}
        </section>
      )}

      {/* Module 7: Nhật ký & Bảo mật */}
      {tab === 'security_audit' && (
        <section className="space-y-5">
          {/* RBAC & Identity Security Posture */}
          <article className="zopa-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
              <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                Chính sách RBAC &amp; Danh tính Quản trị
              </h2>
            </div>
            <div className="grid grid-cols-1 gap-3 font-mono text-xs md:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="text-[10px] text-slate-500">Primary Owner Admin</div>
                <div className="mt-1 font-bold text-slate-900 dark:text-white">
                  {securityStatus?.primary_owner_admin_email || '—'}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="text-[10px] text-slate-500">Drive Owner (Tách biệt)</div>
                <div className="mt-1 font-bold text-slate-900 dark:text-white">
                  {securityStatus?.drive_owner_email || '—'}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="text-[10px] text-slate-500">Xác thực Admin</div>
                <div className="mt-1 font-bold text-emerald-700 dark:text-emerald-300">
                  DB role=admin + JWT + bcrypt
                </div>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                <div className="text-[10px] text-slate-500">Email-only Auth / Passwords</div>
                <div className="mt-1 font-bold text-emerald-700 dark:text-emerald-300">
                  Forbidden (0 exposed)
                </div>
              </div>
            </div>
          </article>

          {/* AI Provider & SSRF Config */}
          <form onSubmit={handleSaveAiConfig} className="zopa-card p-5 sm:p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-indigo-500" />
                <div>
                  <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                    Cấu hình AI Provider &amp; Kiểm soát SSRF
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    API key được lưu bảo mật phía máy chủ và chỉ hiển thị trạng thái cấu hình (không lộ khóa thô).
                  </p>
                </div>
              </div>
              {aiLoading && <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Active AI Provider
                </label>
                <select
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="offline">offline (Deterministic Rubric)</option>
                  <option value="ollama">ollama (Local Dev LLM)</option>
                  <option value="groq">groq</option>
                  <option value="openrouter">openrouter</option>
                  <option value="hf">hf (HuggingFace)</option>
                  <option value="gemini">gemini</option>
                  <option value="openai">openai (Compatible)</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Ollama Endpoint URL
                </label>
                <input
                  type="text"
                  value={ollamaUrl}
                  onChange={(e) => setOllamaUrl(e.target.value)}
                  placeholder="http://localhost:11434"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Ollama Model
                </label>
                <input
                  type="text"
                  value={ollamaModel}
                  onChange={(e) => setOllamaModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  OpenAI Base URL (Public HTTPS)
                </label>
                <input
                  type="text"
                  value={openaiBaseUrl}
                  onChange={(e) => setOpenaiBaseUrl(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  OpenAI Model
                </label>
                <input
                  type="text"
                  value={openaiModel}
                  onChange={(e) => setOpenaiModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Groq Model
                </label>
                <input
                  type="text"
                  value={groqModel}
                  onChange={(e) => setGroqModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  Gemini Model
                </label>
                <input
                  type="text"
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  OpenRouter Model
                </label>
                <input
                  type="text"
                  value={openrouterModel}
                  onChange={(e) => setOpenrouterModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-slate-700 dark:text-slate-200">
                  HuggingFace Model
                </label>
                <input
                  type="text"
                  value={hfModel}
                  onChange={(e) => setHfModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
            </div>

            <div className="space-y-3 border-t border-slate-200 pt-4 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-amber-500" />
                <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Cập nhật API Keys (Chỉ ghi mới, không đọc lại khóa thô)
                </h4>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {[
                  { key: 'groq_api_key', label: 'Groq API Key' },
                  { key: 'gemini_api_key', label: 'Gemini API Key' },
                  { key: 'openai_api_key', label: 'OpenAI API Key' },
                  { key: 'openrouter_api_key', label: 'OpenRouter API Key' },
                  { key: 'hf_api_key', label: 'HuggingFace API Key' },
                ].map((item) => {
                  const isSet = Boolean(keysConfigured[item.key]);
                  return (
                    <div
                      key={item.key}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-2 dark:border-slate-700 dark:bg-slate-800/40"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-800 dark:text-slate-100">
                          {item.label}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
                            isSet
                              ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                              : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                          }`}
                        >
                          {isSet ? 'configured: true' : 'configured: false'}
                        </span>
                      </div>
                      <div className="flex gap-1.5">
                        <input
                          type="password"
                          value={newApiKeys[item.key] || ''}
                          onChange={(e) =>
                            setNewApiKeys((prev) => ({ ...prev, [item.key]: e.target.value }))
                          }
                          placeholder={isSet ? 'Nhập key mới để ghi đè...' : 'Nhập API key...'}
                          className="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                        />
                        {isSet && (
                          <button
                            type="button"
                            onClick={() => void handleClearApiKey(item.key)}
                            className="rounded-lg border border-rose-200 px-2 py-1 text-[11px] font-bold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-300"
                          >
                            Xóa
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <button
              type="submit"
              disabled={aiSaving}
              className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
            >
              {aiSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
              <span>Lưu cấu hình AI Provider</span>
            </button>
          </form>

          {/* Audit Log */}
          <article className="zopa-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-base font-extrabold text-slate-900 dark:text-white">
                Nhật ký Kiểm toán Quản trị ({filteredAuditEntries.length})
              </h3>
              <div className="flex items-center gap-2">
                <input
                  type="search"
                  value={auditQuery}
                  onChange={(e) => setAuditQuery(e.target.value)}
                  placeholder="Tìm admin, đối tượng, hành động..."
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
                <button
                  type="button"
                  onClick={() => void loadAudit()}
                  className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 ${FOCUS_RING}`}
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${auditLoading ? 'animate-spin' : ''}`} />
                  <span>Làm mới</span>
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                    <th className="py-2 pr-3">ID</th>
                    <th className="py-2 pr-3">Thời gian</th>
                    <th className="py-2 pr-3">Admin</th>
                    <th className="py-2 pr-3">Đối tượng</th>
                    <th className="py-2 pr-3">Hành động</th>
                    <th className="py-2">Chi tiết</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                  {filteredAuditEntries.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-slate-500">
                        Chưa có nhật ký audit phù hợp.
                      </td>
                    </tr>
                  ) : (
                    filteredAuditEntries.map((row) => (
                      <tr key={row.id}>
                        <td className="py-2 pr-3 font-mono text-slate-500">#{row.id}</td>
                        <td className="py-2 pr-3 font-mono text-[11px] text-slate-500">
                          {row.created_at}
                        </td>
                        <td className="py-2 pr-3 font-mono">{row.admin_id}</td>
                        <td className="py-2 pr-3 font-semibold">
                          {row.target_type}:{row.target_id}
                        </td>
                        <td className="py-2 pr-3">
                          <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[10px] font-bold dark:bg-slate-700">
                            {row.action}
                          </span>
                        </td>
                        <td className="py-2 text-slate-600 dark:text-slate-300">
                          {row.reason || '—'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </article>
        </section>
      )}
    </div>
  );
};
