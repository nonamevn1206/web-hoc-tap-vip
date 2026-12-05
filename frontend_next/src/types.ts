export type NavRouteId =
  | 'home'
  | 'roadmap'
  | 'preschool'
  | 'k12'
  | 'vocab_grammar'
  | 'pronunciation'
  | 'writing'
  | 'ielts'
  | 'toeic'
  | 'aptis'
  | 'cambridge'
  | 'music'
  | 'video'
  | 'stories'
  | 'podcasts'
  | 'games'
  | 'arena'
  | 'ai_tutor'
  | 'companion'
  | 'classroom'
  | 'notebook'
  | 'achievements'
  | 'settings'
  | 'admin';

export type PreferredAccent = 'UK' | 'US';
export type ThemeMode = 'light' | 'dark';

export type SpeakingPhase =
  | 'READY'
  | 'PREPARING'
  | 'RECORDING'
  | 'PROCESSING'
  | 'REVIEW'
  | 'COMPLETED'
  | 'ERROR';

export type AuthState = 'SIGNED_OUT' | 'GUEST' | 'AUTHENTICATED_USER' | 'ADMIN';

export interface UserProfile {
  id: string;
  username: string;
  email?: string;
  display_name: string;
  role?: string;
  plan?: string;
  cefr_level?: string;
  target_exam?: string;
  streak_days?: number;
  xp?: number;
  level?: number;
  total_minutes?: number;
  last_study_date?: string;
  avatar_url?: string;
  is_guest?: boolean;
  auth_state?: AuthState;
}

export interface AudioRecording {
  id: string | number;
  task?: string | number;
  part?: string | number;
  number?: string | number;
  title?: string;
  url: string;
  speaker?: string;
  text?: string;
  duration_sec?: number;
  max_plays?: number;
}

export interface ExamQuestion {
  id: string | number;
  number?: number;
  part?: number | string;
  part_code?: string;
  task?: string | number;
  type?: string;
  question_type?: string;
  prompt?: string;
  question?: string;
  stem?: string;
  options?: string[];
  choices?: string[];
  answer?: string | number;
  answer_index?: number;
  correct_answer?: string;
  explanation_vi?: string;
  explanation?: string;
  audio_url?: string;
  image_url?: string;
  image_urls?: string[];
  scene_label?: string;
  hide_text_until_answered?: boolean;
  transcript?: string;
  prep_sec?: number;
  response_sec?: number;
  speak_sec?: number;
  sample_answer?: string;
  rubric?: string;
  word_limit?: number;
  [key: string]: unknown;
}

export interface ExamContent {
  renderer?: string;
  variant?: string;
  exam_variant?: string;
  part?: string | number;
  part_code?: string;
  topic?: string;
  target_level?: string;
  max_plays?: number;
  audio_url?: string;
  recordings?: AudioRecording[];
  transcript?: Array<{
    id?: string | number;
    part?: string | number;
    task?: string | number;
    speaker?: string;
    audio_url?: string;
    text?: string;
  }>;
  passage?: string;
  passages?: Array<{
    id?: string | number;
    title?: string;
    subtitle?: string;
    text?: string;
    paragraphs?: string[];
    image_url?: string;
  }>;
  instructions?: string;
  instructions_vi?: string;
  prompts?: unknown[];
  tasks?: unknown[];
  [key: string]: unknown;
}

export interface ExamSummary {
  id: number;
  slug: string;
  exam_type: string;
  skill: string;
  title: string;
  subtitle_vi?: string;
  duration_mins: number;
  difficulty_label?: string;
  cefr?: string;
  question_count?: number;
  has_audio?: boolean;
  has_image?: boolean;
  completeness_tier?: string;
  variant?: string;
  part?: string | number;
  part_code?: string;
  target_level?: string;
  [key: string]: unknown;
}

export interface ExamDetail extends ExamSummary {
  content: ExamContent;
  questions: ExamQuestion[];
}

export interface DashboardData {
  profile: UserProfile;
  cloud_status?: { backend?: string; connected?: boolean; mode?: string };
  daily_quests?: Array<{
    id: string;
    title_vi: string;
    progress: number;
    target: number;
    done: boolean;
    xp: number;
  }>;
  quests_completed?: number;
  srs_summary?: {
    due_count: number;
    learning: number;
    reviewing: number;
    mastered: number;
    total_cards: number;
  };
  track_summary?: {
    grammar_done: number;
    writing_done: number;
    speaking_done: number;
    rl_done: number;
  };
  total_videos?: number;
  heatmap?: Array<{
    date: string;
    minutes: number;
    cards: number;
    xp: number;
    level: number;
  }>;
  roadmap?: RoadmapDay[];
  roadmap_completed?: number;
  featured_youtube?: Array<{
    id: number;
    video_id: string;
    title: string;
    channel_name?: string;
    thumbnail_url?: string;
    cefr?: string;
    duration_sec?: number;
    sentence_count?: number;
  }>;
  exam_attempts?: Array<{
    id?: number;
    exam_id?: number;
    exam_title?: string;
    exam_type?: string;
    score_raw?: number | null;
    max_score?: number | null;
    score_converted?: string | number | null;
    created_at?: string;
  }>;
  weak_topics?: Array<{
    topic: string;
    miss_count: number;
    total_attempts: number;
  }>;
  counts?: Record<string, number>;
  quick_resume?: {
    youtube?: { id: number; video_id: string; title: string; cefr?: string } | null;
    roadmap_day?: RoadmapDay | null;
    grammar?: { id: number; slug: string; cefr: string; title_vi: string } | null;
  };
}

export interface RoadmapDay {
  day_number: number;
  week?: number;
  title_vi: string;
  subtitle_vi?: string;
  focus_skill?: string;
  cefr?: string;
  tasks_json?: string;
  completed: number;
  completed_at?: string | null;
  estimated_minutes?: number;
  target_route?: string;
  target_query?: string;
  priority_badge?: string;
  zopa_tip_vi?: string;
  is_personalized?: boolean;
}

export interface PersonalizedRoadmapConfig {
  cefr_level: string;
  target_exam: string;
  daily_minutes: number;
  weakest_skill: string;
  age_group?: string;
  plan_days?: number;
  is_assessed?: boolean;
  next_cefr_target?: string;
  weakest_skill_vi?: string;
  goal_label_vi?: string;
  learning_signals?: {
    srs_due_count?: number;
    srs_mastered_count?: number;
    srs_total_cards?: number;
    weak_topics?: Array<{ tag?: string; topic?: string; label_vi?: string; miss_count?: number; total_attempts?: number }>;
    top_weak_topic?: string;
    writing_errors_unresolved?: number;
    writing_errors_total?: number;
    [key: string]: unknown;
  };
  updated_at?: string;
}

export interface PlacementSkillEstimate {
  score?: number;
  total?: number;
  band?: number | null;
  cefr?: string | null;
  status?: 'assessed' | 'unassessed' | string;
  accuracy?: number;
  word_count?: number;
  feedback_vi?: string;
  label_vi?: string;
}

export type PlacementCommonErrorItem =
  | string
  | {
      tag?: string;
      label_vi?: string;
      count?: number;
    };

export interface PlacementRecord {
  id?: string;
  mode: string;
  pathway?: string;
  age_group?: string;
  goal?: string;
  cefr_level: string;
  overall_cefr?: string;
  display_cefr?: string;
  certified_cefr?: boolean;
  readiness_badge?: string;
  overall_band?: number | null;
  toeic_estimate?: number | null;
  score?: number | null;
  total?: number | null;
  weakest_skill?: string;
  weakest_skill_vi?: string;
  recommendation_vi?: string;
  limitations_vi?: string;
  confidence?: 'low' | 'medium' | 'high' | string;
  confidence_vi?: string;
  evidence_summary_vi?: string;
  strengths?: string[];
  weaknesses?: string[];
  common_errors?: PlacementCommonErrorItem[];
  skills?: Record<string, PlacementSkillEstimate>;
  completed_at?: string;
}

export interface VocabSearchItem {
  id: number;
  word: string;
  ipa?: string;
  ipa_uk?: string;
  ipa_us?: string;
  pos?: string;
  meaning_vi?: string;
  definition_en?: string;
  example_en?: string;
  example_vi?: string;
  cefr?: string;
  tags?: string;
}

export interface NoteItem {
  id: number;
  word_or_title: string;
  content: string;
  tags: string;
  updated_at: string;
}
