import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Armchair,
  ArrowLeft,
  ArrowRight,
  Award,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  DoorOpen,
  FileText,
  Film,
  Globe2,
  GraduationCap,
  Headphones,
  Home,
  Laptop,
  Layers,
  ListChecks,
  Microscope,
  Music,
  Sparkles,
  Utensils,
  Volume2,
} from 'lucide-react';
import { useAgeProfile, useLearnerPreferences } from '../components/Layout';
import { RealMediaExplorer, type RealMediaItem } from '../components/RealMediaExplorer';
import { apiGet } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { AnimatedTabUnderline, HoverLift } from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';

/* -------------------------------------------------------------------------- */
/* Types                                                                      */
/* -------------------------------------------------------------------------- */

interface K12UnitSummary {
  id: number;
  slug: string;
  stage: string;
  grade_num: number;
  grade_label: string;
  unit_num: number;
  cefr: string;
  title: string;
  title_vi: string;
  badge?: string;
  vocab_count?: number;
  grammar_count?: number;
  quiz_count?: number;
  vocab?: Array<{ word: string; ipa?: string; vi?: string; emoji?: string }>;
}

interface K12VocabItem {
  word: string;
  ipa?: string;
  pos?: string;
  meaning_vi?: string;
  vi?: string;
  emoji?: string;
  example_en?: string;
  example_vi?: string;
}

interface K12GrammarItem {
  title_vi: string;
  formula: string;
  rules_vi: string;
  traps_vi: string;
  examples?: string[];
}

interface K12QuizItem {
  id?: string | number;
  q_type?: string;
  prompt?: string;
  q?: string;
  options?: string[];
  answer?: string;
  ans?: number;
  hint_vi?: string;
  explanation_vi?: string;
  explain_vi?: string;
  exp_vi?: string;
  audio_word?: string;
}

type CollocationItem = string | { phrase?: string; meaning_vi?: string; example?: string };

interface K12StudyDoc {
  objectives?: Array<string | { text?: string; title?: string }>;
  phonics_or_focus?: string;
  phonics_chant?: string;
  summary_vi?: string;
  topic_overview_vi?: string;
  key_collocations?: CollocationItem[];
  communication_dialogue?:
    | Array<{ speaker?: string; line?: string; en?: string; text?: string; vi?: string }>
    | string;
  writing_guide?: string;
  exam_tips_vi?: string;
  [key: string]: unknown;
}

interface K12UnitDetail extends K12UnitSummary {
  vocab?: K12VocabItem[];
  grammar?: K12GrammarItem[];
  quiz?: K12QuizItem[];
  reading?: { title?: string; text?: string; translation_vi?: string };
  listening?: { title?: string; audio_url?: string; script?: string; transcript?: string };
  speaking?: { prompt?: string; sample?: string };
  study_doc?: K12StudyDoc;
  sections?: {
    phonics?: { letter?: string; sound?: string; chant?: string };
    chant?: string;
    patterns?: Array<{ pattern?: string; example?: string; note_vi?: string }>;
    study_doc?: K12StudyDoc;
    [key: string]: unknown;
  };
}

interface SemesterSummary {
  id: number;
  slug: string;
  grade_num: number;
  grade_label: string;
  semester_code: string;
  semester_label: string;
  cefr: string;
  title_vi: string;
  summary_vi: string;
  grammar_count: number;
  word_form_count: number;
  question_count: number;
}

interface SemesterDetail {
  slug: string;
  grade_num: number;
  grade_label: string;
  semester_label: string;
  cefr: string;
  title_vi: string;
  summary_vi: string;
  grammar_table: Array<{
    topic?: string;
    formula?: string;
    usage_vi?: string;
    signal_words?: string;
    example_en?: string;
    trap_vi?: string;
  }>;
  word_forms: Array<{
    base?: string;
    ipa?: string;
    pos?: string;
    noun?: string;
    verb?: string;
    adj?: string;
    adv?: string;
    meaning_vi?: string;
  }>;
  questions: K12QuizItem[];
}

interface CoverageMatrixRow {
  id: string;
  grade_order: number;
  grade_label: string;
  curriculum: string;
  semester: string;
  unit_count: number;
  lesson_count: number;
  skills: string[];
  assessment_status: string;
}

interface RevisionPack {
  id: string;
  grade: number;
  semester: string;
  curriculum: string;
  title: string;
  units: Array<{ unit?: string; title?: string; focus?: string }>;
  vocab: Array<{ word?: string; ipa?: string; vi?: string }>;
  grammar: Array<{ title?: string; formula?: string; note_vi?: string }>;
  midterm_quiz: K12QuizItem[];
  final_quiz: K12QuizItem[];
}

type TopFilterMode = 'primary' | 'secondary' | 'highschool' | 'cefr' | 'revision' | 'academic' | 'real_media';
type PrimaryStep = 'phonics' | 'vocab' | 'dialogue' | 'practice';
type SecondaryStep = 'objectives' | 'vocab' | 'grammar' | 'reading_listening' | 'checkup';

interface UnitEducationalVideo {
  youtube_id: string;
  title_vi: string;
  channel: string;
}

interface AcademicSubjectMedia {
  id: string;
  subject: string;
  subject_vi: string;
  cefr: string;
  youtube_id: string;
  channel: string;
  title: string;
  knowledge_domain: string;
}

const ACADEMIC_16_SUBJECTS: AcademicSubjectMedia[] = [
  { id: 'acad-cs', subject: 'Computer Science', subject_vi: 'Khoa học Máy tính & Thuật toán', cefr: 'B2', youtube_id: 'ybe6EGe_wjo', channel: 'freeCodeCamp.org', title: 'Data Structures and Algorithms in Python', knowledge_domain: 'Technology' },
  { id: 'acad-ai', subject: 'Artificial Intelligence', subject_vi: 'Trí tuệ Nhân tạo & Mạng nơ-ron', cefr: 'C1', youtube_id: 'aircAruvnKk', channel: '3Blue1Brown', title: 'But what is a neural network? | Deep learning chapter 1', knowledge_domain: 'Technology' },
  { id: 'acad-telecom', subject: 'Telecommunications', subject_vi: 'Viễn thông, Mạng máy tính & 5G', cefr: 'B2', youtube_id: '3QhU9jd03a0', channel: 'CrashCourse', title: 'Computer Networks: Crash Course Computer Science #28', knowledge_domain: 'Technology & Telecommunications' },
  { id: 'acad-physics', subject: 'Physics', subject_vi: 'Vật lý Hiện đại & Lượng tử', cefr: 'C1', youtube_id: 'KfODG5REyss', channel: 'Veritasium', title: 'Quantum Physics Explained', knowledge_domain: 'Science' },
  { id: 'acad-math', subject: 'Mathematics', subject_vi: 'Toán học & Giải tích', cefr: 'B2', youtube_id: 'G23Jx0kPCSI', channel: 'Numberphile', title: 'The Real Story of Calculus', knowledge_domain: 'Science' },
  { id: 'acad-economics', subject: 'Economics', subject_vi: 'Kinh tế học & Cơ chế thị trường', cefr: 'B2', youtube_id: 'PHe0bXAIuk0', channel: 'Principles by Ray Dalio', title: 'How The Economic Machine Works', knowledge_domain: 'Economics' },
  { id: 'acad-biology', subject: 'Human Biology', subject_vi: 'Sinh học Người & Tiến hóa', cefr: 'B1+', youtube_id: 'XX7PdJIGiCw', channel: 'Veritasium', title: 'The Most Controversial Idea In Biology', knowledge_domain: 'Human Biology' },
  { id: 'acad-chemistry', subject: 'Chemistry', subject_vi: 'Hóa học Cơ bản & Nguyên tử', cefr: 'B2', youtube_id: 'FSyAehMdpyI', channel: 'CrashCourse', title: 'The Nucleus: Crash Course Chemistry #1', knowledge_domain: 'Science' },
  { id: 'acad-neuro', subject: 'Neuroscience', subject_vi: 'Khoa học Thần kinh & Trí nhớ', cefr: 'B2', youtube_id: 'qPix_X-9t7E', channel: 'CrashCourse', title: 'The Nervous System, Part 1', knowledge_domain: 'The Brain & Neuroscience' },
  { id: 'acad-nutrition', subject: 'Food & Nutrition', subject_vi: 'Dinh dưỡng & Hệ vi sinh', cefr: 'B1+', youtube_id: '1sISguPDlhY', channel: 'TED-Ed', title: 'How the food you eat affects your gut', knowledge_domain: 'Food & Nutrition' },
  { id: 'acad-psych', subject: 'Psychology', subject_vi: 'Tâm lý học Nhận thức', cefr: 'B2', youtube_id: 'vo4pMVb0R6M', channel: 'CrashCourse', title: 'Intro to Psychology: Crash Course #1', knowledge_domain: 'Psychology' },
  { id: 'acad-business', subject: 'Business & Supply Chain', subject_vi: 'Kinh doanh & Chuỗi cung ứng', cefr: 'B2', youtube_id: 'y_EjCSz1aBo', channel: 'TED', title: 'How to Fix Broken Supply Chains', knowledge_domain: 'Business' },
  { id: 'acad-management', subject: 'Management & Leadership', subject_vi: 'Quản trị & An toàn Tâm lý', cefr: 'B2', youtube_id: 'LhoLuui9gX8', channel: 'TEDx Talks', title: 'Building a psychologically safe workplace', knowledge_domain: 'Management' },
  { id: 'acad-art', subject: 'Art & Design', subject_vi: 'Nghệ thuật & Tư duy Thiết kế', cefr: 'B1+', youtube_id: '9neybpOvjaQ', channel: 'The Art Assignment', title: 'How to Critique Art & Design', knowledge_domain: 'Art & Design' },
  { id: 'acad-philosophy', subject: 'Philosophy & Ethics', subject_vi: 'Triết học & Đạo đức Công nghệ', cefr: 'B2', youtube_id: '1A_CAkYt3GY', channel: 'CrashCourse', title: 'What is Philosophy?: Crash Course #1', knowledge_domain: 'Philosophy & Ethics' },
  { id: 'acad-environment', subject: 'Environment & Politics', subject_vi: 'Môi trường, Đô thị & Chính sách công', cefr: 'B2', youtube_id: 'ipVxxxqwBQw', channel: 'Kurzgesagt – In a Nutshell', title: 'Who Is Responsible For Climate Change?', knowledge_domain: 'Environment & Sustainability' },
];

function resolveStageUnitVideo(unit: K12UnitDetail): UnitEducationalVideo {
  const hay = `${unit.title} ${unit.title_vi} ${(unit.vocab || []).map((v) => v.word).join(' ')}`.toLowerCase();
  if (unit.grade_num >= 0 && unit.grade_num <= 5) {
    // Strictly child-safe ESL/Primary videos — NEVER university lectures in Primary units!
    if (/animal|zoo|pet|farm|wildlife|bird|cat|dog|elephant/.test(hay)) {
      return { youtube_id: 'IOVZ8YRTV34', title_vi: 'Từ vựng Động vật Tiếng Anh Tiểu học', channel: 'Fun Kids English' };
    }
    if (/school|class|book|pen|teacher|bag|friend/.test(hay)) {
      return { youtube_id: 'hjFaqDNUVFo', title_vi: 'Đồ dùng học tập & Trường học', channel: 'Fun Kids English' };
    }
    if (/food|fruit|drink|eat|apple|lunch|kitchen/.test(hay)) {
      return { youtube_id: 'HAinuR8WfXA', title_vi: 'Từ vựng Đồ ăn & Thức uống cho Tiểu học', channel: 'Fun Kids English' };
    }
    if (/weather|rain|sun|season|sky/.test(hay)) {
      return { youtube_id: 'rD6FRDd9Hew', title_vi: 'Thời tiết & Bốn mùa', channel: 'Super Simple Songs' };
    }
    if (/morning|day|time|routine|home|family/.test(hay)) {
      return { youtube_id: 'eUXkj6j6Ezw', title_vi: 'Sinh hoạt hàng ngày của bé', channel: 'Dream English Kids' };
    }
    return { youtube_id: 'BELlZKpi1Zs', title_vi: 'Phonics & Phát âm cơ bản (Tiểu học)', channel: 'KidsTV123' };
  }
  // Secondary / Highschool (Grades 6-12): BBC Learning English & curated educational videos
  if (/passive|bị động/.test(hay)) {
    return { youtube_id: '7GSrQ4DX8gY', title_vi: 'Ngữ pháp: Câu bị động (BBC Learning English)', channel: 'BBC Learning English' };
  }
  if (/condition|điều kiện/.test(hay)) {
    return { youtube_id: 'RGmKMInQZG8', title_vi: 'Ngữ pháp: Câu điều kiện (BBC Learning English)', channel: 'BBC Learning English' };
  }
  if (/environment|green|climate|nature|energy|pollution/.test(hay)) {
    return { youtube_id: 'ipVxxxqwBQw', title_vi: 'Môi trường & Biến đổi khí hậu (Phụ đề học thuật)', channel: 'Kurzgesagt – In a Nutshell' };
  }
  if (/tech|robot|ai|network|computer|internet|future/.test(hay)) {
    return { youtube_id: '3QhU9jd03a0', title_vi: 'Mạng máy tính & Công nghệ số', channel: 'CrashCourse' };
  }
  if (unit.grade_num >= 10) {
    return { youtube_id: 'Xbv4IIqwW-4', title_vi: 'Thảo luận học thuật 6 Minute English (THPT)', channel: 'BBC Learning English' };
  }
  return { youtube_id: 'jwmKjgwlMk8', title_vi: 'Ngữ pháp giao tiếp 6 Minute Grammar (THCS)', channel: 'BBC Learning English' };
}

/* -------------------------------------------------------------------------- */
/* Helpers & CEFR Metadata                                                    */
/* -------------------------------------------------------------------------- */

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const TOP_PILLS: Array<{ id: TopFilterMode; label: string; grades: number[] }> = [
  { id: 'primary', label: 'Tiểu học', grades: [1, 2, 3, 4, 5] },
  { id: 'secondary', label: 'THCS', grades: [6, 7, 8, 9] },
  { id: 'highschool', label: 'THPT', grades: [10, 11, 12] },
  { id: 'cefr', label: 'Lộ trình CEFR Pre-A1–C2', grades: [] },
  { id: 'revision', label: 'Ôn tập & Kiểm tra giữa kỳ/cuối kỳ', grades: [] },
  { id: 'academic', label: 'Học thuật & Chuyên ngành (16 môn)', grades: [] },
  { id: 'real_media', label: 'Ảnh & Âm thanh thật', grades: [] },
];

const CEFR_BANDS = [
  {
    level: 'Pre-A1',
    title: 'Khởi động Mầm non (3–6 tuổi)',
    grades: 'Mầm non · 32 chủ đề · 52 mặt chữ',
    desc: 'Làm quen âm vị Phonics, nhận diện màu sắc, số đếm và câu ngắn hàng ngày.',
    color: 'from-teal-500 to-emerald-500',
    targetHash: '#preschool',
  },
  {
    level: 'A1',
    title: 'Tiểu học (Lớp 1–5 · Global Success)',
    grades: 'Lớp 1, 2, 3, 4, 5',
    desc: 'Xây nền từ vựng cốt lõi, phát âm chuẩn, mẫu câu giao tiếp lớp học và đọc hiểu ngắn.',
    color: 'from-amber-500 to-orange-500',
    gradeJump: 1,
    stageJump: 'primary' as TopFilterMode,
  },
  {
    level: 'A2',
    title: 'THCS Nền tảng (Lớp 6–7)',
    grades: 'Lớp 6, 7',
    desc: 'Thì cơ bản, so sánh, hội thoại đời sống, viết đoạn ngắn và nghe hiểu theo chủ đề.',
    color: 'from-sky-500 to-indigo-500',
    gradeJump: 6,
    stageJump: 'secondary' as TopFilterMode,
  },
  {
    level: 'B1',
    title: 'THCS & THPT Trung cấp (Lớp 8–11)',
    grades: 'Lớp 8, 9, 10, 11',
    desc: 'Mệnh đề quan hệ, câu điều kiện, bị động, đọc luận và luyện thi vào lớp 10.',
    color: 'from-indigo-500 to-violet-500',
    gradeJump: 9,
    stageJump: 'secondary' as TopFilterMode,
  },
  {
    level: 'B2',
    title: 'THPT Nâng cao & Tốt nghiệp (Lớp 12)',
    grades: 'Lớp 12 · THPT Quốc gia',
    desc: 'Ngữ pháp học thuật, collocations, đọc hiểu phân tích và đề ôn thi THPT.',
    color: 'from-purple-500 to-pink-500',
    gradeJump: 12,
    stageJump: 'highschool' as TopFilterMode,
  },
  {
    level: 'C1–C2',
    title: 'Học thuật & Chuyên sâu',
    grades: 'Mở rộng Tư duy & Viết luận',
    desc: 'Chuyển đổi câu nâng cao, tiếng Anh chuyên ngành và kỹ năng học thuật chuẩn quốc tế.',
    color: 'from-slate-700 to-indigo-700',
    targetHash: '#ai_tutor',
  },
];

const SKILL_LABEL_VI: Record<string, string> = {
  phonics: 'Phonics',
  vocab: 'Từ vựng',
  grammar: 'Ngữ pháp',
  listening: 'Nghe hiểu',
  speaking: 'Nói',
  reading: 'Đọc hiểu',
  writing: 'Viết',
  midterm: 'Giữa kỳ',
  final: 'Cuối kỳ',
  transformations: 'Biến đổi câu',
  mock_exams: 'Đề luyện tập',
};

function sanitizeLearnerText(raw: unknown): string {
  const s = String(raw || '').trim();
  if (!s) return '';
  return s
    .replace(/\s*·?\s*Verified\s*V?\d+(?:\.\d+)?/gi, '')
    .replace(/\bV\d+\.\d+\b/gi, '')
    .replace(/Core K12 DB \+ outlines/gi, 'Giáo trình chuẩn Global Success')
    .replace(/108 SCHOOL exams active/gi, 'Bộ đề ôn tập THPT')
    .replace(/Neural TTS/gi, 'Giọng đọc tự nhiên')
    .replace(/S1 Revision/gi, 'Ôn tập Học kỳ 1')
    .trim();
}

function asReadableText(v: unknown): string {
  if (typeof v === 'string' || typeof v === 'number') return String(v);
  if (v && typeof v === 'object') {
    const rec = v as Record<string, unknown>;
    return String(rec.phrase || rec.text || rec.line || rec.en || rec.title || rec.base || '');
  }
  return '';
}

function formatCollocationChip(c: CollocationItem): { phrase: string; meaning?: string } {
  if (typeof c === 'string') return { phrase: c };
  if (c && typeof c === 'object') {
    return {
      phrase: String(c.phrase || c.example || ''),
      meaning: c.meaning_vi ? String(c.meaning_vi) : undefined,
    };
  }
  return { phrase: '' };
}

function resolveK12RealMedia(
  word: string,
  byWord: Map<string, RealMediaItem>
): RealMediaItem | undefined {
  const raw = String(word || '').trim().toLowerCase();
  if (!raw) return undefined;
  const cleaned = raw.replace(/^(a|an|the)\s+/i, '').replace(/[^a-z0-9\s-]/g, '').trim();
  const candidates = [
    raw,
    cleaned,
    cleaned.replace(/ies$/, 'y'),
    cleaned.replace(/es$/, ''),
    cleaned.replace(/s$/, ''),
  ];
  for (const cand of candidates) {
    if (cand && byWord.has(cand)) return byWord.get(cand);
  }
  return undefined;
}

const K12VocabVisual: React.FC<{
  word: string;
  pos?: string;
  matchedReal?: RealMediaItem;
}> = ({ word, pos, matchedReal }) => {
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [matchedReal?.image_url, word]);

  if (matchedReal?.image_url && !imgFailed) {
    const lowerWord = word.toLowerCase();
    const objectPos =
      matchedReal.category === 'animals' || /animal|dolphin|bird|mammal/i.test(matchedReal.subcategory || '')
        ? 'object-[center_20%]'
        : /\b(desk|table)\b/.test(lowerWord)
        ? 'object-[center_78%]'
        : 'object-center';
    return (
      <div className="relative h-28 w-full overflow-hidden rounded-xl bg-slate-100 dark:bg-slate-800">
        <img
          src={matchedReal.image_url}
          alt={word}
          loading="lazy"
          onError={() => setImgFailed(true)}
          className={`h-full w-full object-cover ${objectPos}`}
        />
        <span className="absolute bottom-1.5 right-1.5 rounded-full bg-slate-900/70 px-2 py-0.5 text-[9px] font-bold text-white backdrop-blur-sm">
          Ảnh thật
        </span>
      </div>
    );
  }

  const lower = word.toLowerCase();
  let Icon = BookOpen;
  let gradient = 'from-indigo-50 via-sky-50 to-teal-50 text-indigo-700 border-indigo-200/70 dark:from-indigo-950/60 dark:via-slate-900 dark:to-teal-950/50 dark:text-indigo-200 dark:border-indigo-800/60';

  if (/\b(desk|table|chair|bench|furniture|seat|board)\b/.test(lower)) {
    Icon = Armchair;
    gradient = 'from-amber-50 via-orange-50 to-yellow-50 text-amber-800 border-amber-200/80 dark:from-amber-950/50 dark:to-slate-900 dark:text-amber-200 dark:border-amber-800/60';
  } else if (/\b(door|window|gate|house|home|room|kitchen|bedroom|living)\b/.test(lower)) {
    Icon = /\b(door|gate)\b/.test(lower) ? DoorOpen : Home;
    gradient = 'from-teal-50 via-emerald-50 to-cyan-50 text-teal-800 border-teal-200/80 dark:from-teal-950/50 dark:to-slate-900 dark:text-teal-200 dark:border-teal-800/60';
  } else if (/\b(music|song|sing|guitar|piano|drum|dance)\b/.test(lower)) {
    Icon = Music;
    gradient = 'from-fuchsia-50 via-pink-50 to-rose-50 text-fuchsia-800 border-fuchsia-200/80 dark:from-fuchsia-950/50 dark:to-slate-900 dark:text-fuchsia-200 dark:border-fuchsia-800/60';
  } else if (/\b(computer|laptop|tech|internet|robot|phone|app|digital|data)\b/.test(lower)) {
    Icon = Laptop;
    gradient = 'from-sky-50 via-cyan-50 to-indigo-50 text-sky-800 border-sky-200/80 dark:from-sky-950/50 dark:to-slate-900 dark:text-sky-200 dark:border-sky-800/60';
  } else if (/\b(food|eat|apple|rice|bread|milk|water|fruit|breakfast|lunch|dinner)\b/.test(lower)) {
    Icon = Utensils;
    gradient = 'from-rose-50 via-amber-50 to-orange-50 text-rose-800 border-rose-200/80 dark:from-rose-950/50 dark:to-slate-900 dark:text-rose-200 dark:border-rose-800/60';
  } else if (/\b(earth|world|nature|weather|rain|sun|tree|planet|city|country|travel|environment)\b/.test(lower)) {
    Icon = Globe2;
    gradient = 'from-emerald-50 via-teal-50 to-sky-50 text-emerald-800 border-emerald-200/80 dark:from-emerald-950/50 dark:to-slate-900 dark:text-emerald-200 dark:border-emerald-800/60';
  } else if (/\b(school|class|study|learn|exam|teacher|student|lesson|university)\b/.test(lower)) {
    Icon = GraduationCap;
  }

  return (
    <div
      className={`flex h-24 w-full items-center justify-between rounded-xl border bg-gradient-to-br px-4 py-3 ${gradient}`}
      aria-label={`Minh họa từ ${word}`}
    >
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/85 shadow-xs dark:bg-slate-800/85">
          <Icon className="h-6 w-6" />
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-black tracking-tight">{word}</div>
          <div className="text-[10px] font-bold uppercase opacity-75">
            {pos || 'Vocabulary'}
          </div>
        </div>
      </div>
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/70 font-mono text-xs font-black dark:bg-slate-800/70">
        {word.slice(0, 1).toUpperCase()}
      </span>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Main K12AcademyPage Component                                              */
/* -------------------------------------------------------------------------- */

export const K12AcademyPage: React.FC = () => {
  const [ageProfile] = useAgeProfile();
  const { accent } = useLearnerPreferences();

  const [filterMode, setFilterMode] = useState<TopFilterMode>(() => {
    if (ageProfile === 'primary') return 'primary';
    if (String(ageProfile) === 'highschool' || ageProfile === 'adult') return 'highschool';
    return 'secondary';
  });
  const [grade, setGrade] = useState<number>(() => {
    if (ageProfile === 'primary') return 1;
    if (String(ageProfile) === 'highschool' || ageProfile === 'adult') return 10;
    return 6;
  });
  const [semesterFilter, setSemesterFilter] = useState<'all' | 'hk1' | 'hk2'>('all');

  const [lessons, setLessons] = useState<K12UnitSummary[]>([]);
  const [totalUnits, setTotalUnits] = useState<number>(170);
  const [semesters, setSemesters] = useState<SemesterSummary[]>([]);
  const [allSemesters, setAllSemesters] = useState<SemesterSummary[]>([]);
  const [coverageMatrix, setCoverageMatrix] = useState<CoverageMatrixRow[]>([]);
  const [revisionPacks, setRevisionPacks] = useState<RevisionPack[]>([]);
  const [loading, setLoading] = useState(true);

  const [activeLesson, setActiveLesson] = useState<K12UnitDetail | null>(null);
  const [loadingLesson, setLoadingLesson] = useState(false);
  const [completedUnits, setCompletedUnits] = useState<Record<string, boolean>>({});

  // Primary (Grades 1–5): 4-step guided flow
  const [primaryStep, setPrimaryStep] = useState<PrimaryStep>('phonics');
  const [primaryQuizIdx, setPrimaryQuizIdx] = useState(0);

  // Secondary/Highschool (Grades 6–12): 5-step syllabus
  const [secondaryStep, setSecondaryStep] = useState<SecondaryStep>('objectives');
  const [checkedObjectives, setCheckedObjectives] = useState<Record<string, boolean>>({});

  // Shared quiz state
  const [quizAnswers, setQuizAnswers] = useState<Record<number, string>>({});
  const [quizChecked, setQuizChecked] = useState<Record<number, boolean>>({});
  const [unscramblePicked, setUnscramblePicked] = useState<Record<number, string[]>>({});

  // Revision view state
  const [revGrade, setRevGrade] = useState<number>(6);
  const [activeSemesterDetail, setActiveSemesterDetail] = useState<SemesterDetail | null>(null);
  const [activePackTab, setActivePackTab] = useState<'midterm' | 'final'>('midterm');
  const [revAnswers, setRevAnswers] = useState<Record<string, string>>({});
  const [revChecked, setRevChecked] = useState<Record<string, boolean>>({});

  // Aligned real media + Academic 16 subjects state
  const [realMediaItems, setRealMediaItems] = useState<RealMediaItem[]>([]);
  const [selectedAcademicId, setSelectedAcademicId] = useState<string>(ACADEMIC_16_SUBJECTS[0].id);
  const [knowledgeTopics, setKnowledgeTopics] = useState<Array<{
    id: string;
    domain: string;
    title: string;
    title_vi: string;
    cefr: string;
    summary_vi?: string;
    vocab?: Array<{ word?: string; ipa?: string; vi?: string }>;
  }>>([]);

  useEffect(() => {
    zopaBus.setModuleContext('k12');

    apiGet<{ total?: number }>('/api/k12/curriculum')
      .then((r) => {
        if (typeof r?.total === 'number' && r.total > 0) setTotalUnits(r.total);
      })
      .catch(() => {});

    apiGet<{ coverage_matrix?: CoverageMatrixRow[]; packs?: RevisionPack[] }>('/api/ultra/k12-revision')
      .then((res) => {
        if (Array.isArray(res?.coverage_matrix)) setCoverageMatrix(res.coverage_matrix);
        if (Array.isArray(res?.packs)) setRevisionPacks(res.packs);
      })
      .catch(() => {});

    apiGet<{ semesters?: SemesterSummary[] }>('/api/k12/semesters')
      .then((res) => {
        if (Array.isArray(res?.semesters)) setAllSemesters(res.semesters);
      })
      .catch(() => {});

    (async () => {
      try {
        const first = await apiGet<{
          items?: RealMediaItem[];
          total_pages?: number;
          limit?: number;
        }>('/api/media/real-library?category=all&page=1&limit=100');
        const loaded = Array.isArray(first?.items) ? [...first.items] : [];
        const totalPages = Math.max(1, Number(first?.total_pages || 1));
        if (totalPages > 1) {
          const rest = await Promise.all(
            Array.from({ length: Math.min(totalPages, 16) - 1 }, (_, i) =>
              apiGet<{ items?: RealMediaItem[] }>(
                `/api/media/real-library?category=all&page=${i + 2}&limit=${first.limit || 100}`
              ).catch(() => ({ items: [] }))
            )
          );
          const seen = new Set(loaded.map((it) => it.content_id));
          for (const pg of rest) {
            for (const it of pg.items || []) {
              if (!seen.has(it.content_id)) {
                seen.add(it.content_id);
                loaded.push(it);
              }
            }
          }
        }
        setRealMediaItems(loaded);
      } catch {
        // ignore offline real-library error
      }
    })();

    apiGet<{ topics?: Array<{ id: string; domain: string; title: string; title_vi: string; cefr: string; summary_vi?: string; vocab?: Array<{ word?: string; ipa?: string; vi?: string }> }> }>('/api/ultra/knowledge')
      .then((res) => {
        if (Array.isArray(res?.topics)) setKnowledgeTopics(res.topics);
      })
      .catch(() => {});

    return () => zopaAudio.stopAll();
  }, []);

  const realMediaByWord = useMemo(() => {
    const map = new Map<string, RealMediaItem>();
    for (const item of realMediaItems) {
      const key = String(item.english || '').trim().toLowerCase();
      if (key && !map.has(key)) map.set(key, item);
      const cid = String(item.content_id || '').trim().toLowerCase();
      if (cid === 'env_school_desk' && !map.has('desk')) map.set('desk', item);
      if (cid === 'env_household_door' && !map.has('door')) map.set('door', item);
      const lastToken = cid.split('_').pop();
      if (lastToken && lastToken.length >= 3 && !map.has(lastToken)) {
        map.set(lastToken, item);
      }
    }
    return map;
  }, [realMediaItems]);

  const loadCurriculum = useCallback(async (mode: TopFilterMode, gr: number) => {
    if (mode === 'cefr' || mode === 'revision' || mode === 'academic' || mode === 'real_media') {
      setLoading(false);
      return;
    }
    setLoading(true);
    setActiveLesson(null);
    try {
      const [curRes, semRes] = await Promise.all([
        apiGet<{ lessons?: K12UnitSummary[] }>(
          `/api/k12/curriculum?stage=${encodeURIComponent(mode)}&grade=${gr}`
        ),
        apiGet<{ semesters?: SemesterSummary[] }>(`/api/k12/semesters?grade=${gr}`).catch(() => ({
          semesters: [],
        })),
      ]);
      setLessons(Array.isArray(curRes?.lessons) ? curRes.lessons : []);
      setSemesters(Array.isArray(semRes?.semesters) ? semRes.semesters : []);
    } catch {
      setLessons([]);
      setSemesters([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCurriculum(filterMode, grade);
  }, [filterMode, grade, loadCurriculum]);

  const openLesson = useCallback(async (slug: string) => {
    setLoadingLesson(true);
    setQuizAnswers({});
    setQuizChecked({});
    setUnscramblePicked({});
    setPrimaryStep('phonics');
    setPrimaryQuizIdx(0);
    setSecondaryStep('objectives');
    setCheckedObjectives({});
    try {
      const res = await apiGet<{ lesson?: K12UnitDetail }>(
        `/api/k12/lesson/${encodeURIComponent(slug)}`
      );
      if (res?.lesson) {
        setActiveLesson(res.lesson);
        zopaBus.emitEvent('discovering', { unit: slug });
      }
    } catch {
      // keep list
    } finally {
      setLoadingLesson(false);
    }
  }, []);

  const openSemesterGuide = useCallback(async (slug: string) => {
    try {
      const d = await apiGet<{ semester?: SemesterDetail }>(
        `/api/k12/semesters/${encodeURIComponent(slug)}`
      );
      if (d?.semester) {
        setActiveSemesterDetail(d.semester);
        setRevAnswers({});
        setRevChecked({});
        zopaBus.emitEvent('discovering', { semester: slug });
      }
    } catch {
      // ignore error
    }
  }, []);

  const activePill = TOP_PILLS.find((p) => p.id === filterMode) || TOP_PILLS[0];

  const filteredLessons = useMemo(() => {
    if (semesterFilter === 'all' || lessons.length === 0) return lessons;
    const mid = Math.ceil(lessons.length / 2);
    return semesterFilter === 'hk1' ? lessons.slice(0, mid) : lessons.slice(mid);
  }, [lessons, semesterFilter]);

  const isPrimaryUnit = useMemo(() => {
    if (!activeLesson) return false;
    return activeLesson.grade_num >= 0 && activeLesson.grade_num <= 5;
  }, [activeLesson]);

  const handleQuizCheck = (qi: number, userAnswer: string, expected: string) => {
    setQuizChecked((prev) => ({ ...prev, [qi]: true }));
    const ok = userAnswer.trim().toLowerCase() === expected.trim().toLowerCase();
    zopaBus.emitEvent(ok ? 'answer_correct' : 'answer_incorrect', {
      unit: activeLesson?.slug,
      questionIndex: qi,
    });
  };

  const renderQuizQuestion = (q: K12QuizItem, qi: number) => {
    const qtype = String(q.q_type || 'mcq').toLowerCase();
    const opts = q.options || [];
    const expected =
      q.answer !== undefined ? String(q.answer) : String(opts[q.ans ?? 0] || '');
    const isChecked = quizChecked[qi];
    const userVal =
      qtype === 'unscramble' ? (unscramblePicked[qi] || []).join(' ') : quizAnswers[qi] || '';
    const isCorrect = userVal.trim().toLowerCase() === expected.trim().toLowerCase();

    return (
      <div key={qi} className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
        <div className="flex items-start justify-between gap-2">
          <div className="text-sm font-bold text-slate-900 dark:text-white">
            {qi + 1}. {q.prompt || q.q}
          </div>
          <span className="shrink-0 rounded-full bg-indigo-500/10 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-indigo-600 dark:text-indigo-300">
            {qtype === 'mcq' ? 'Trắc nghiệm' : qtype === 'unscramble' ? 'Xếp câu' : 'Điền từ'}
          </span>
        </div>

        {q.audio_word && (
          <button
            type="button"
            onClick={() => void zopaAudio.playWord(q.audio_word || '', accent, 0.85)}
            className={`inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white ${FOCUS_RING}`}
          >
            <Volume2 className="h-3.5 w-3.5" />
            Nghe từ mẫu
          </button>
        )}

        {qtype === 'unscramble' ? (
          <div className="space-y-2.5">
            <div className="flex min-h-[44px] flex-wrap gap-1.5 rounded-xl border border-dashed border-indigo-400 p-2.5">
              {(unscramblePicked[qi] || []).map((tok, ti) => (
                <span key={ti} className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-bold text-white">
                  {tok}
                </span>
              ))}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {opts.map((tok, ti) => (
                <button
                  key={ti}
                  type="button"
                  onClick={() =>
                    setUnscramblePicked((prev) => ({ ...prev, [qi]: [...(prev[qi] || []), tok] }))
                  }
                  className={`rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold dark:bg-slate-800 ${FOCUS_RING}`}
                >
                  {tok}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setUnscramblePicked((prev) => ({ ...prev, [qi]: [] }))}
                className={`rounded-lg bg-slate-200 px-3 py-1.5 text-xs font-bold dark:bg-slate-700 ${FOCUS_RING}`}
              >
                Xóa xếp lại
              </button>
              <button
                type="button"
                onClick={() => handleQuizCheck(qi, (unscramblePicked[qi] || []).join(' '), expected)}
                className={`rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white ${FOCUS_RING}`}
              >
                Kiểm tra
              </button>
            </div>
          </div>
        ) : opts.length > 0 && !['fill', 'word_form', 'missing_letter'].includes(qtype) ? (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {opts.map((opt, oi) => (
              <button
                key={oi}
                type="button"
                onClick={() => {
                  setQuizAnswers((prev) => ({ ...prev, [qi]: opt }));
                  handleQuizCheck(qi, opt, expected);
                }}
                className={`min-h-[48px] rounded-xl border p-3 text-left text-xs font-semibold transition-colors ${FOCUS_RING} ${
                  quizAnswers[qi] === opt
                    ? 'border-indigo-600 bg-indigo-500/10 text-indigo-800 dark:text-indigo-200'
                    : 'border-slate-200 bg-slate-50 hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-800/60'
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        ) : (
          <div className="flex gap-2">
            <input
              type="text"
              value={quizAnswers[qi] || ''}
              onChange={(e) => setQuizAnswers((prev) => ({ ...prev, [qi]: e.target.value }))}
              placeholder="Nhập đáp án..."
              className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <button
              type="button"
              onClick={() => handleQuizCheck(qi, quizAnswers[qi] || '', expected)}
              className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white ${FOCUS_RING}`}
            >
              Kiểm tra
            </button>
          </div>
        )}

        {isChecked && (
          <div
            className={`rounded-xl p-3 text-xs ${
              isCorrect
                ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
            }`}
          >
            <div className="flex items-center gap-1 font-bold">
              <CheckCircle2 className="h-4 w-4" />
              {isCorrect ? 'Chính xác!' : `Đáp án đúng: ${expected}`}
            </div>
            {(q.explanation_vi || q.explain_vi || q.exp_vi) && (
              <div className="mt-1 opacity-90">{q.explanation_vi || q.explain_vi || q.exp_vi}</div>
            )}
          </div>
        )}
      </div>
    );
  };

  /* ------------------------------------------------------------------------ */
  /* Active Unit Detail View (Primary 4-Step or Secondary/Highschool 5-Step)  */
  /* ------------------------------------------------------------------------ */
  if (activeLesson) {
    const studyDoc: K12StudyDoc = (activeLesson.study_doc ||
      activeLesson.sections?.study_doc ||
      {}) as K12StudyDoc;
    const phonics = activeLesson.sections?.phonics;
    const vocab = activeLesson.vocab || [];
    const grammar = activeLesson.grammar || [];
    const reading = activeLesson.reading || {};
    const listening = activeLesson.listening || {};
    const quizzes = activeLesson.quiz || [];

    if (isPrimaryUnit) {
      const steps: Array<{ id: PrimaryStep; label: string }> = [
        { id: 'phonics', label: '1. Chữ cái & Phonics' },
        { id: 'vocab', label: `2. Từ vựng (${vocab.length})` },
        { id: 'dialogue', label: '3. Đọc & Nghe' },
        { id: 'practice', label: `4. Thực hành (${quizzes.length})` },
      ];
      const stepIdx = steps.findIndex((s) => s.id === primaryStep);
      const pct = Math.round(((stepIdx + 1) / steps.length) * 100);
      const activeQuiz = quizzes[primaryQuizIdx];

      return (
        <div className="space-y-5">
          <div className="aurora-glass sticky top-[72px] z-20 space-y-4 rounded-3xl p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    zopaAudio.stopAll();
                    setActiveLesson(null);
                  }}
                  className={`aurora-glass-pill inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold ${FOCUS_RING}`}
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  Chọn Unit khác
                </button>
                <div>
                  <div className="font-mono text-[11px] font-bold uppercase text-amber-700 dark:text-amber-300">
                    {activeLesson.grade_label} · Unit {activeLesson.unit_num} · {activeLesson.cefr}
                  </div>
                  <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
                    {activeLesson.title_vi || activeLesson.title}
                  </h1>
                </div>
              </div>
              <div className="w-40 space-y-1">
                <div className="flex justify-between font-mono text-[11px] font-bold text-slate-600 dark:text-slate-300">
                  <span>Tiến độ bài</span>
                  <span>{pct}%</span>
                </div>
                <div className="h-2.5 overflow-hidden rounded-full bg-white/70 dark:bg-slate-800">
                  <div
                    className="h-full rounded-full bg-amber-500 transition-[width] duration-300"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            </div>

            <div role="tablist" aria-label="Các bước học Tiểu học" className="flex flex-wrap gap-2 border-t border-white/40 pt-3 dark:border-slate-700/60">
              {steps.map((s) => {
                const active = primaryStep === s.id;
                return (
                  <button
                    key={s.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setPrimaryStep(s.id)}
                    className={`relative min-h-[44px] rounded-2xl px-4 py-2 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'bg-white/70 text-slate-700 hover:bg-white dark:bg-slate-800/80 dark:text-slate-200'
                    }`}
                  >
                    {active && (
                      <AnimatedTabUnderline
                        layoutId="k12-primary-step-tab"
                        className="absolute inset-0 rounded-2xl bg-amber-500 shadow-sm"
                      />
                    )}
                    <span className="relative z-10">{s.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {primaryStep === 'phonics' && (
            <div className="surface-paper mx-auto max-w-3xl space-y-5 rounded-3xl p-6 sm:p-8 shadow-sm">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-xs font-extrabold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                <Sparkles className="h-3.5 w-3.5" />
                Hoạt động 1 · Nghe âm &amp; Nhắc lại
              </div>
              <h2 className="text-2xl font-extrabold">
                {phonics?.letter ? `Chữ cái ${phonics.letter}` : activeLesson.title}
                {phonics?.sound ? ` · Âm vị ${phonics.sound}` : ''}
              </h2>
              {phonics?.chant && (
                <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-5 text-base font-bold text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
                  {phonics.chant}
                </div>
              )}
              {studyDoc.phonics_or_focus && (
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  {String(studyDoc.phonics_or_focus)}
                </p>
              )}
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={() =>
                    void zopaAudio.playTts(phonics?.chant || activeLesson.title, accent, 0.85)
                  }
                  className={`inline-flex min-h-[56px] items-center gap-2 rounded-2xl bg-indigo-600 px-6 text-sm font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                >
                  <Volume2 className="h-5 w-5" />
                  Nghe mẫu chậm (0.85x)
                </button>
                <button
                  type="button"
                  onClick={() => setPrimaryStep('vocab')}
                  className={`inline-flex min-h-[56px] items-center gap-2 rounded-2xl bg-amber-500 px-6 text-sm font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                >
                  <span>Sang Từ vựng minh họa</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {primaryStep === 'vocab' && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {vocab.map((v, i) => {
                  const matchedReal = resolveK12RealMedia(v.word, realMediaByWord);
                  const canPlayReal = Boolean(
                    matchedReal?.audio_url &&
                      matchedReal.has_audio !== false &&
                      matchedReal.has_vocalization !== false &&
                      matchedReal.audio_verification_status !== 'quarantined_semantic_mismatch'
                  );
                  return (
                    <div key={`${v.word}_${i}`} className="surface-paper flex flex-col justify-between gap-3 rounded-2xl p-5 shadow-sm">
                      <div className="space-y-2">
                        <K12VocabVisual word={v.word} pos={v.pos} matchedReal={matchedReal} />
                        <div className="flex items-center justify-between">
                          <span className="rounded-lg bg-amber-100 px-2.5 py-0.5 text-xs font-extrabold text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                            {v.pos || 'word'}
                          </span>
                          {v.ipa && (
                            <span className="font-mono text-xs text-indigo-600 dark:text-indigo-400">
                              {v.ipa}
                            </span>
                          )}
                        </div>
                        <div className="text-xl font-extrabold text-slate-900 dark:text-white">{v.word}</div>
                        <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300">
                          {v.meaning_vi || v.vi}
                        </div>
                        {v.example_en && (
                          <div className="text-xs italic text-slate-500">"{v.example_en}"</div>
                        )}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => void zopaAudio.playWord(v.word, accent, 0.85)}
                          className={`inline-flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-3 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-4 w-4" />
                          Phát âm ({accent})
                        </button>
                        {canPlayReal && matchedReal && (
                          <button
                            type="button"
                            onClick={() =>
                              void zopaAudio.playUrl(matchedReal.audio_url, {
                                mediaTitle: `${v.word} (Âm thanh thật)`,
                                mediaKind: 'natural_sound',
                              })
                            }
                            className={`inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-2xl bg-teal-600 px-3 text-xs font-extrabold text-white hover:bg-teal-700 ${FOCUS_RING}`}
                          >
                            <Headphones className="h-4 w-4" />
                            Tiếng thật
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setPrimaryStep('dialogue')}
                  className={`inline-flex min-h-[52px] items-center gap-2 rounded-2xl bg-amber-500 px-6 text-sm font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                >
                  <span>Sang Đọc &amp; Nghe</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {primaryStep === 'dialogue' && (
            <div className="surface-paper mx-auto max-w-3xl space-y-4 rounded-3xl p-6 shadow-sm">
              <h2 className="flex items-center gap-2 text-lg font-extrabold">
                <BookOpen className="h-5 w-5 text-emerald-500" />
                {reading.title || listening.title || 'Câu chuyện & Nghe hội thoại'}
              </h2>
              {(reading.text || listening.script || listening.transcript) && (
                <>
                  <button
                    type="button"
                    onClick={() =>
                      void zopaAudio.playTts(
                        reading.text || listening.script || listening.transcript || '',
                        accent,
                        0.9
                      )
                    }
                    className={`inline-flex min-h-[48px] items-center gap-2 rounded-2xl bg-indigo-600 px-5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-4 w-4" />
                    Nghe đọc toàn bài ({accent})
                  </button>
                  <div className="rounded-2xl bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-line dark:bg-slate-800/70">
                    {reading.text || listening.script || listening.transcript}
                  </div>
                </>
              )}
              {reading.translation_vi && (
                <div className="rounded-2xl bg-emerald-500/10 p-4 text-xs leading-relaxed">
                  <strong>Nghĩa tiếng Việt:</strong> {reading.translation_vi}
                </div>
              )}
              {grammar.length > 0 && (
                <div className="space-y-1 rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 text-xs dark:border-indigo-900 dark:bg-indigo-950/30">
                  <div className="font-extrabold text-indigo-700 dark:text-indigo-300">
                    Mẫu câu ghi nhớ: {grammar[0].title_vi}
                  </div>
                  <div className="font-mono font-bold">{grammar[0].formula}</div>
                  <div>{grammar[0].rules_vi}</div>
                </div>
              )}
              {(() => {
                const unitVid = resolveStageUnitVideo(activeLesson);
                return (
                  <div className="space-y-2 rounded-2xl border border-amber-200 bg-amber-50/50 p-4 dark:border-amber-900/50 dark:bg-amber-950/20">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-extrabold text-amber-800 dark:text-amber-200">
                      <span className="inline-flex items-center gap-1.5">
                        <Film className="h-4 w-4" />
                        Video minh họa phù hợp Tiểu học: {unitVid.title_vi}
                      </span>
                      <span className="text-[11px] font-bold opacity-80">{unitVid.channel}</span>
                    </div>
                    <div className="aspect-video w-full overflow-hidden rounded-2xl bg-slate-950">
                      <iframe
                        title={unitVid.title_vi}
                        src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(unitVid.youtube_id)}?rel=0&modestbranding=1`}
                        className="h-full w-full"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowFullScreen
                      />
                    </div>
                  </div>
                );
              })()}
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setPrimaryStep('practice')}
                  className={`inline-flex min-h-[52px] items-center gap-2 rounded-2xl bg-amber-500 px-6 text-sm font-extrabold text-white hover:bg-amber-600 ${FOCUS_RING}`}
                >
                  <span>Sang Thực hành ngắn</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {primaryStep === 'practice' && (
            <div className="mx-auto max-w-3xl space-y-4">
              {activeQuiz ? (
                <>
                  <div className="flex items-center justify-between text-xs font-bold text-slate-600 dark:text-slate-300">
                    <span>
                      Câu hỏi {primaryQuizIdx + 1} / {quizzes.length}
                    </span>
                    <div className="flex gap-1.5">
                      {quizzes.map((_, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => setPrimaryQuizIdx(idx)}
                          className={`h-8 w-8 rounded-lg font-mono text-xs font-bold ${FOCUS_RING} ${
                            idx === primaryQuizIdx
                              ? 'bg-amber-500 text-white'
                              : quizChecked[idx]
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-white text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                          }`}
                        >
                          {idx + 1}
                        </button>
                      ))}
                    </div>
                  </div>
                  {renderQuizQuestion(activeQuiz, primaryQuizIdx)}
                  <div className="flex justify-between">
                    <button
                      type="button"
                      disabled={primaryQuizIdx === 0}
                      onClick={() => setPrimaryQuizIdx((i) => Math.max(0, i - 1))}
                      className={`min-h-[48px] rounded-xl bg-slate-100 px-5 text-xs font-extrabold disabled:opacity-40 dark:bg-slate-800 ${FOCUS_RING}`}
                    >
                      ← Câu trước
                    </button>
                    {primaryQuizIdx < quizzes.length - 1 ? (
                      <button
                        type="button"
                        onClick={() => setPrimaryQuizIdx((i) => Math.min(quizzes.length - 1, i + 1))}
                        className={`min-h-[48px] rounded-xl bg-indigo-600 px-5 text-xs font-extrabold text-white ${FOCUS_RING}`}
                      >
                        Câu tiếp theo →
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => {
                          setCompletedUnits((p) => ({ ...p, [activeLesson.slug]: true }));
                          zopaBus.emitEvent('lesson_complete', { unit: activeLesson.slug });
                          zopaAudio.stopAll();
                          setActiveLesson(null);
                        }}
                        className={`min-h-[48px] rounded-xl bg-emerald-600 px-5 text-xs font-extrabold text-white hover:bg-emerald-700 ${FOCUS_RING}`}
                      >
                        Hoàn thành Unit ✓
                      </button>
                    )}
                  </div>
                </>
              ) : (
                <div className="surface-paper rounded-2xl p-6 text-sm text-slate-500">
                  Unit này chưa có câu hỏi trắc nghiệm bổ sung.
                </div>
              )}
            </div>
          )}
        </div>
      );
    }

    // GRADES 6–12 (SECONDARY / HIGHSCHOOL)
    const syllabusSteps: Array<{
      id: SecondaryStep;
      label: string;
      icon: React.ComponentType<{ className?: string }>;
    }> = [
      { id: 'objectives', label: '1. Mục tiêu Unit', icon: ListChecks },
      { id: 'vocab', label: `2. Từ vựng (${vocab.length})`, icon: Layers },
      { id: 'grammar', label: `3. Ngữ pháp (${grammar.length})`, icon: FileText },
      { id: 'reading_listening', label: '4. Hội thoại, Đọc & Nghe', icon: Headphones },
      { id: 'checkup', label: `5. Kiểm tra (${quizzes.length})`, icon: ClipboardCheck },
    ];
    const objList = Array.isArray(studyDoc.objectives) ? studyDoc.objectives : [];
    const dialogueList = Array.isArray(studyDoc.communication_dialogue)
      ? studyDoc.communication_dialogue
      : [];

    return (
      <div className="w-full max-w-full space-y-5 overflow-x-hidden">
        <div className="aurora-glass sticky top-[72px] z-20 space-y-4 rounded-3xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => {
                  zopaAudio.stopAll();
                  setActiveLesson(null);
                }}
                className={`aurora-glass-pill inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold ${FOCUS_RING}`}
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Danh sách Units
              </button>
              <div>
                <div className="font-mono text-[11px] font-bold uppercase text-indigo-600 dark:text-indigo-400">
                  {activeLesson.grade_label} · Unit {activeLesson.unit_num} · {activeLesson.cefr}
                </div>
                <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
                  {activeLesson.title_vi || activeLesson.title}
                </h1>
                <p className="text-xs text-slate-500">{activeLesson.title}</p>
              </div>
            </div>
            <span className="aurora-glass-pill px-3.5 py-1 text-xs font-bold text-indigo-700 dark:text-indigo-200">
              {sanitizeLearnerText(activeLesson.badge) || 'Global Success'}
            </span>
          </div>

          <div role="tablist" aria-label="Các bước học THCS và THPT" className="flex flex-wrap gap-2 border-t border-white/40 pt-3 dark:border-slate-700/60">
            {syllabusSteps.map((s) => {
              const Icon = s.icon;
              const active = secondaryStep === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setSecondaryStep(s.id)}
                  className={`relative inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                    active
                      ? 'text-white'
                      : 'bg-white/70 text-slate-700 hover:bg-white dark:bg-slate-800/80 dark:text-slate-200'
                  }`}
                >
                  {active && (
                    <AnimatedTabUnderline
                      layoutId="k12-secondary-step-tab"
                      className="absolute inset-0 rounded-xl bg-indigo-600 shadow-sm"
                    />
                  )}
                  <Icon className="relative z-10 h-3.5 w-3.5" />
                  <span className="relative z-10">{s.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {secondaryStep === 'objectives' && (
          <div className="surface-paper space-y-5 rounded-3xl p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                Mục tiêu &amp; Trọng tâm Unit {activeLesson.unit_num}
              </h2>
              <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                {Object.values(checkedObjectives).filter(Boolean).length}/{objList.length || 1} mục tiêu
              </span>
            </div>

            {studyDoc.topic_overview_vi && (
              <p className="rounded-2xl bg-slate-50 p-4 text-sm leading-relaxed text-slate-700 dark:bg-slate-800/70 dark:text-slate-200">
                {String(studyDoc.topic_overview_vi)}
              </p>
            )}

            {objList.length > 0 ? (
              <div className="space-y-2">
                {objList.map((obj, idx) => {
                  const key = `obj_${idx}`;
                  const checked = !!checkedObjectives[key];
                  return (
                    <label
                      key={key}
                      className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200/80 bg-white p-3.5 text-sm hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-900"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setCheckedObjectives((prev) => ({ ...prev, [key]: !prev[key] }))
                        }
                        className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span className={checked ? 'line-through text-slate-400' : 'font-medium'}>
                        {asReadableText(obj)}
                      </span>
                    </label>
                  );
                })}
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                Nắm vững từ vựng, cấu trúc ngữ pháp và hoàn thành phần kiểm tra cuối Unit.
              </p>
            )}

            {Array.isArray(studyDoc.key_collocations) && studyDoc.key_collocations.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Cụm từ trọng tâm (Collocations)
                </h3>
                <div className="flex flex-wrap gap-2">
                  {studyDoc.key_collocations.map((c, idx) => {
                    const chip = formatCollocationChip(c);
                    if (!chip.phrase) return null;
                    return (
                      <span
                        key={idx}
                        className="rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-200"
                      >
                        {chip.phrase}
                        {chip.meaning ? (
                          <span className="ml-1.5 font-normal text-indigo-600/80 dark:text-indigo-300/80">
                            · {chip.meaning}
                          </span>
                        ) : null}
                      </span>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setSecondaryStep('vocab')}
                className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
              >
                <span>Bước tiếp: Từ vựng ({vocab.length})</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {secondaryStep === 'vocab' && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
              {vocab.map((v, i) => {
                const matchedReal = resolveK12RealMedia(v.word, realMediaByWord);
                return (
                  <div key={`${v.word}_${i}`} className="surface-paper flex flex-col justify-between gap-2.5 rounded-2xl p-4 shadow-sm">
                    <div className="space-y-2">
                      <K12VocabVisual word={v.word} pos={v.pos} matchedReal={matchedReal} />
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-base font-extrabold text-slate-900 dark:text-white">{v.word}</span>
                        {v.pos && (
                          <span className="font-mono text-[10px] font-bold text-indigo-600 dark:text-indigo-400">
                            {v.pos}
                          </span>
                        )}
                      </div>
                      {v.ipa && <div className="font-mono text-xs text-slate-500">{v.ipa}</div>}
                      <div className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        {v.meaning_vi || v.vi}
                      </div>
                      {v.example_en && (
                        <div className="text-xs italic text-slate-500">"{v.example_en}"</div>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => void zopaAudio.playWord(v.word, accent, 1.0)}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-500/10 py-2 text-xs font-bold text-indigo-600 hover:bg-indigo-500/20 dark:text-indigo-300 ${FOCUS_RING}`}
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      Nghe ({accent})
                    </button>
                  </div>
                );
              })}
            </div>
            <div className="flex justify-between">
              <button
                type="button"
                onClick={() => setSecondaryStep('objectives')}
                className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
              >
                ← Mục tiêu Unit
              </button>
              <button
                type="button"
                onClick={() => setSecondaryStep('grammar')}
                className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
              >
                <span>Bước tiếp: Ngữ pháp</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {secondaryStep === 'grammar' && (
          <div className="space-y-4">
            {(grammar.length
              ? grammar
              : [
                  {
                    title_vi: 'Ngữ pháp trọng tâm Unit',
                    formula: 'S + V + O',
                    rules_vi: 'Áp dụng đúng cấu trúc trong ngữ cảnh SGK Global Success.',
                    traps_vi: 'Chú ý chia thì động từ và số ít/nhiều.',
                    examples: reading.text ? [reading.text] : [],
                  },
                ]
            ).map((gr, idx) => (
              <div key={idx} className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
                <h3 className="text-base font-extrabold text-indigo-700 dark:text-indigo-300">
                  {gr.title_vi}
                </h3>
                <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/10 p-3 font-mono text-xs font-bold sm:text-sm">
                  Công thức: {gr.formula}
                </div>
                <p className="text-xs text-slate-700 sm:text-sm dark:text-slate-300">
                  <strong>Cách dùng:</strong>{' '}
                  {gr.rules_vi || String((gr as unknown as Record<string, unknown>).explanation_vi || '')}
                </p>
                {gr.traps_vi && (
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-300">
                    <strong>Lưu ý hay gặp:</strong> {gr.traps_vi}
                  </div>
                )}
                {(gr.examples || []).length > 0 && (
                  <div className="space-y-1.5">
                    {(gr.examples || []).map((ex, ei) => {
                      const exText = asReadableText(ex);
                      return (
                        <div key={ei} className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 p-2.5 text-xs dark:bg-slate-800/70">
                          <span>{exText}</span>
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playTts(exText, accent, 1.0)}
                            className={`shrink-0 rounded-full bg-indigo-600 px-3 py-1 text-[11px] font-bold text-white ${FOCUS_RING}`}
                          >
                            Nghe
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
            <div className="flex justify-between">
              <button
                type="button"
                onClick={() => setSecondaryStep('vocab')}
                className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
              >
                ← Từ vựng
              </button>
              <button
                type="button"
                onClick={() => setSecondaryStep('reading_listening')}
                className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
              >
                <span>Bước tiếp: Hội thoại, Đọc &amp; Nghe</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {secondaryStep === 'reading_listening' && (
          <div className="space-y-4">
            {dialogueList.length > 0 && (
              <div className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
                <h2 className="text-base font-extrabold">Hội thoại giao tiếp (Dialogue)</h2>
                <div className="space-y-2">
                  {dialogueList.map((d, di) => {
                    const line = d.line || d.en || d.text || '';
                    return (
                      <div key={di} className="flex items-start justify-between gap-3 rounded-xl bg-slate-50 p-3 text-xs sm:text-sm dark:bg-slate-800/70">
                        <div>
                          {d.speaker && (
                            <span className="mr-2 font-extrabold text-indigo-600 dark:text-indigo-400">
                              {d.speaker}:
                            </span>
                          )}
                          <span>{line}</span>
                          {d.vi && <p className="mt-0.5 text-xs text-slate-500">{d.vi}</p>}
                        </div>
                        {line && (
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playTts(line, accent, 1.0)}
                            className={`shrink-0 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white ${FOCUS_RING}`}
                          >
                            Nghe
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="flex items-center gap-2 text-base font-extrabold">
                    <BookOpen className="h-4 w-4 text-emerald-500" />
                    {reading.title || 'Bài đọc hiểu Unit'}
                  </h2>
                  {reading.text && (
                    <button
                      type="button"
                      onClick={() => void zopaAudio.playTts(reading.text || '', accent, 1.0)}
                      className={`inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white ${FOCUS_RING}`}
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      Đọc bài
                    </button>
                  )}
                </div>
                <div className="rounded-2xl bg-slate-50 p-4 font-serif text-sm leading-relaxed whitespace-pre-line dark:bg-slate-800/70">
                  {reading.text || 'Chưa có bài đọc riêng cho Unit này.'}
                </div>
                {reading.translation_vi && (
                  <div className="rounded-2xl bg-emerald-500/10 p-3.5 text-xs leading-relaxed">
                    <strong>Dịch nghĩa tham khảo:</strong> {reading.translation_vi}
                  </div>
                )}
              </div>

              <div className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
                <h2 className="flex items-center gap-2 text-base font-extrabold">
                  <Headphones className="h-4 w-4 text-sky-500" />
                  {listening.title || 'Luyện nghe Unit'}
                </h2>
                {listening.audio_url ? (
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => void zopaAudio.playUrl(listening.audio_url || '')}
                      className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white ${FOCUS_RING}`}
                    >
                      Phát Audio
                    </button>
                    <button
                      type="button"
                      onClick={() => void zopaAudio.playUrl(listening.audio_url || '', { rate: 0.75 })}
                      className={`rounded-xl bg-cyan-500/15 px-4 py-2 text-xs font-bold text-cyan-700 dark:text-cyan-300 ${FOCUS_RING}`}
                    >
                      Nghe chậm 0.75x
                    </button>
                  </div>
                ) : listening.script || listening.transcript ? (
                  <button
                    type="button"
                    onClick={() =>
                      void zopaAudio.playTts(listening.script || listening.transcript || '', accent, 1.0)
                    }
                    className={`rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white ${FOCUS_RING}`}
                  >
                    Nghe đọc bài nghe ({accent})
                  </button>
                ) : null}

                {(listening.script || listening.transcript) && (
                  <div className="rounded-2xl bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-line dark:bg-slate-800/70">
                    {listening.script || listening.transcript}
                  </div>
                )}

                {studyDoc.exam_tips_vi && (
                  <div className="rounded-xl bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-300">
                    <strong>Ghi chú ôn thi:</strong> {String(studyDoc.exam_tips_vi)}
                  </div>
                )}
              </div>
            </div>

            {(() => {
              const unitVid = resolveStageUnitVideo(activeLesson);
              return (
                <div className="surface-paper space-y-3 rounded-2xl p-5 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="flex items-center gap-2 text-base font-extrabold text-slate-900 dark:text-white">
                      <Film className="h-4 w-4 text-indigo-500" />
                      Video học liệu theo chủ đề Unit: {unitVid.title_vi}
                    </h3>
                    <span className="rounded-full bg-indigo-500/12 px-3 py-1 text-[11px] font-bold text-indigo-700 dark:text-indigo-300">
                      {unitVid.channel}
                    </span>
                  </div>
                  <div className="aspect-video w-full max-w-3xl overflow-hidden rounded-2xl bg-slate-950">
                    <iframe
                      title={unitVid.title_vi}
                      src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(unitVid.youtube_id)}?rel=0&modestbranding=1`}
                      className="h-full w-full"
                      allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                      allowFullScreen
                    />
                  </div>
                </div>
              );
            })()}

            <div className="flex justify-between">
              <button
                type="button"
                onClick={() => setSecondaryStep('grammar')}
                className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
              >
                ← Ngữ pháp
              </button>
              <button
                type="button"
                onClick={() => setSecondaryStep('checkup')}
                className={`inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-extrabold text-white ${FOCUS_RING}`}
              >
                <span>Bước cuối: Kiểm tra nhanh ({quizzes.length})</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {secondaryStep === 'checkup' && (
          <div className="space-y-4">
            {quizzes.map((q, qi) => renderQuizQuestion(q, qi))}
            <div className="flex justify-between">
              <button
                type="button"
                onClick={() => setSecondaryStep('reading_listening')}
                className={`rounded-xl bg-slate-100 px-4 py-2 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
              >
                ← Hội thoại &amp; Đọc
              </button>
              <button
                type="button"
                onClick={() => {
                  setCompletedUnits((p) => ({ ...p, [activeLesson.slug]: true }));
                  zopaBus.emitEvent('lesson_complete', { unit: activeLesson.slug });
                  zopaAudio.stopAll();
                  setActiveLesson(null);
                }}
                className={`rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-extrabold text-white hover:bg-emerald-700 ${FOCUS_RING}`}
              >
                Hoàn tất Unit &amp; Quay lại danh sách ✓
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }

  /* ------------------------------------------------------------------------ */
  /* Main K12 Academy Hub (Soft Aurora Glass Filter Pills)                    */
  /* ------------------------------------------------------------------------ */
  const revSemestersForGrade = allSemesters.filter((s) => s.grade_num === revGrade);
  const revPackForGrade = revisionPacks.find((p) => p.grade === revGrade);

  return (
    <div className="w-full max-w-full space-y-6 overflow-x-hidden">
      <section className="aurora-glass space-y-3 rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-indigo-500/12 px-3 py-1 text-xs font-extrabold text-indigo-700 dark:text-indigo-200">
              <GraduationCap className="h-3.5 w-3.5" />
              Global Success Lớp 1 → Lớp 12 · {totalUnits} Units · Chuẩn khung CEFR
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
              Học Viện Phổ Thông K12 &amp; Lộ Trình CEFR
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Theo sát chương trình Bộ GD&amp;ĐT theo từng Khối lớp, Học kỳ 1–2, Mục tiêu Unit, Kỹ năng Nghe–Nói–Đọc–Viết và Đề ôn tập Giữa kỳ / Cuối kỳ.
            </p>
          </div>
          <a
            href="#preschool"
            className={`aurora-glass-pill inline-flex items-center gap-1.5 px-4 py-2 text-xs font-extrabold text-teal-700 dark:text-teal-200 ${FOCUS_RING}`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            Mầm non (3–6 tuổi) →
          </a>
        </div>
      </section>

      {/* Soft Aurora Glass Filter Pills */}
      <nav aria-label="Bộ lọc K12 và CEFR" className="aurora-glass sticky top-[72px] z-20 space-y-3 rounded-3xl p-4">
        <div role="tablist" aria-label="Cấp học và chuyên mục K12" className="flex flex-wrap gap-2">
          {TOP_PILLS.map((pill) => {
            const active = filterMode === pill.id;
            return (
              <button
                key={pill.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setFilterMode(pill.id);
                  if (pill.grades.length > 0) {
                    setGrade(pill.grades[0]);
                  }
                }}
                className={`relative rounded-full px-4 py-2 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                  active
                    ? 'text-white'
                    : 'bg-white/75 text-slate-700 hover:bg-white dark:bg-slate-800/80 dark:text-slate-200'
                }`}
              >
                {active && (
                  <AnimatedTabUnderline
                    layoutId="k12-aurora-filter-pill"
                    className="absolute inset-0 rounded-full bg-gradient-to-r from-indigo-600 to-violet-600 shadow-sm"
                  />
                )}
                <span className="relative z-10">{pill.label}</span>
              </button>
            );
          })}
        </div>

        {activePill.grades.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/40 pt-3 dark:border-slate-700/60">
            <div className="flex flex-wrap items-center gap-2">
              <span className="mr-1 font-mono text-[11px] font-bold uppercase text-slate-500">Chọn lớp:</span>
              {activePill.grades.map((g) => {
                const active = grade === g;
                return (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setGrade(g)}
                    className={`relative rounded-full px-3.5 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                      active
                        ? 'text-white'
                        : 'bg-white/75 text-slate-700 hover:bg-indigo-50 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {active && (
                      <AnimatedTabUnderline
                        layoutId="k12-grade-tab"
                        className="absolute inset-0 rounded-full bg-indigo-600"
                      />
                    )}
                    <span className="relative z-10">Lớp {g}</span>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-1.5">
              {(
                [
                  { id: 'all', label: 'Cả năm' },
                  { id: 'hk1', label: 'Học kỳ 1' },
                  { id: 'hk2', label: 'Học kỳ 2' },
                ] as const
              ).map((sem) => (
                <button
                  key={sem.id}
                  type="button"
                  onClick={() => setSemesterFilter(sem.id)}
                  className={`rounded-full px-3 py-1 text-[11px] font-bold ${FOCUS_RING} ${
                    semesterFilter === sem.id
                      ? 'bg-slate-900 text-white dark:bg-indigo-500'
                      : 'bg-white/70 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {sem.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </nav>

      {/* ================================================================== */}
      {/* VIEW A: LỘ TRÌNH CEFR PRE-A1 -> C2                                 */}
      {/* ================================================================== */}
      {filterMode === 'cefr' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {CEFR_BANDS.map((band) => (
              <HoverLift key={band.level} className="rounded-3xl">
                <div className="surface-paper flex h-full flex-col justify-between gap-4 rounded-3xl p-5 shadow-sm">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className={`rounded-full bg-gradient-to-r px-3 py-1 text-xs font-extrabold text-white ${band.color}`}>
                        CEFR {band.level}
                      </span>
                      <Compass className="h-4 w-4 text-indigo-500" />
                    </div>
                    <h2 className="text-base font-extrabold text-slate-900 dark:text-white">{band.title}</h2>
                    <div className="text-xs font-bold text-indigo-600 dark:text-indigo-300">{band.grades}</div>
                    <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">{band.desc}</p>
                  </div>
                  {band.targetHash ? (
                    <a
                      href={band.targetHash}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                    >
                      Khám phá ngay →
                    </a>
                  ) : (
                    <button
                      type="button"
                      onClick={() => {
                        if (band.stageJump && band.gradeJump) {
                          setFilterMode(band.stageJump);
                          setGrade(band.gradeJump);
                        }
                      }}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                    >
                      Mở chương trình Lớp {band.gradeJump} →
                    </button>
                  )}
                </div>
              </HoverLift>
            ))}
          </div>

          {coverageMatrix.length > 0 && (
            <section className="surface-paper space-y-4 rounded-3xl p-6 shadow-sm">
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                Bản đồ Kỹ năng &amp; Chương trình Lớp 1–12
              </h2>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {coverageMatrix.map((row) => (
                  <button
                    key={row.id}
                    type="button"
                    onClick={() => {
                      const mode: TopFilterMode =
                        row.grade_order <= 5 ? 'primary' : row.grade_order <= 9 ? 'secondary' : 'highschool';
                      setFilterMode(mode);
                      setGrade(row.grade_order);
                    }}
                    className={`rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-left transition-colors hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800/60 ${FOCUS_RING}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-extrabold text-slate-900 dark:text-white">
                        {row.grade_label}
                      </span>
                      <span className="font-mono text-[11px] font-bold text-indigo-600 dark:text-indigo-300">
                        {row.unit_count} Units · {row.lesson_count} bài
                      </span>
                    </div>
                    <div className="mt-1 text-xs font-semibold text-slate-600 dark:text-slate-300">
                      {sanitizeLearnerText(row.curriculum)} · {row.semester}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {(row.skills || []).map((sk) => (
                        <span
                          key={sk}
                          className="rounded-md bg-white px-2 py-0.5 text-[10px] font-bold text-slate-600 shadow-sm dark:bg-slate-900 dark:text-slate-300"
                        >
                          {SKILL_LABEL_VI[sk] || sk}
                        </span>
                      ))}
                    </div>
                  </button>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* ================================================================== */}
      {/* VIEW B: ÔN TẬP & KIỂM TRA GIỮA KỲ / CUỐI KỲ                        */}
      {/* ================================================================== */}
      {filterMode === 'revision' && (
        <div className="space-y-5">
          <section className="surface-paper space-y-4 rounded-3xl p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 text-lg font-extrabold text-slate-900 dark:text-white">
                <Award className="h-5 w-5 text-amber-500" />
                Chọn lớp ôn tập Giữa kỳ &amp; Cuối kỳ (Lớp 1–12)
              </h2>
              <div className="flex flex-wrap gap-1.5">
                {Array.from({ length: 12 }, (_, i) => i + 1).map((g) => (
                  <button
                    key={g}
                    type="button"
                    onClick={() => {
                      setRevGrade(g);
                      setActiveSemesterDetail(null);
                      setRevAnswers({});
                      setRevChecked({});
                    }}
                    className={`rounded-full px-3 py-1 text-xs font-bold ${FOCUS_RING} ${
                      revGrade === g
                        ? 'bg-indigo-600 text-white'
                        : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    Lớp {g}
                  </button>
                ))}
              </div>
            </div>

            {revSemestersForGrade.length > 0 && (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {revSemestersForGrade.map((sem) => (
                  <div
                    key={sem.slug}
                    className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-700 dark:bg-slate-800/60"
                  >
                    <div>
                      <div className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                        {sem.semester_label} · {sem.cefr}
                      </div>
                      <div className="text-sm font-extrabold text-slate-900 dark:text-white">{sem.title_vi}</div>
                      <div className="text-xs text-slate-500">
                        {sem.grammar_count} ngữ pháp · {sem.word_form_count} dạng từ · {sem.question_count} câu hỏi
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => void openSemesterGuide(sem.slug)}
                      className={`shrink-0 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                    >
                      Mở đề cương →
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Interactive Semester Guide Detail */}
          {activeSemesterDetail && (
            <section className="surface-paper space-y-5 rounded-3xl p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-300">
                    {activeSemesterDetail.grade_label} · {activeSemesterDetail.semester_label} · {activeSemesterDetail.cefr}
                  </span>
                  <h3 className="text-xl font-extrabold text-slate-900 dark:text-white">
                    {activeSemesterDetail.title_vi}
                  </h3>
                  <p className="text-xs text-slate-500">{activeSemesterDetail.summary_vi}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveSemesterDetail(null)}
                  className={`rounded-xl bg-slate-100 px-3.5 py-1.5 text-xs font-bold dark:bg-slate-800 ${FOCUS_RING}`}
                >
                  Đóng đề cương
                </button>
              </div>

              {activeSemesterDetail.grammar_table?.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                    Ngữ pháp trọng tâm
                  </h4>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {activeSemesterDetail.grammar_table.map((g, idx) => (
                      <div key={idx} className="rounded-2xl border border-indigo-100 bg-indigo-50/40 p-4 text-xs dark:border-indigo-900/60 dark:bg-indigo-950/20">
                        <div className="font-extrabold text-indigo-800 dark:text-indigo-200">{g.topic}</div>
                        <div className="mt-1 font-mono font-bold">{g.formula}</div>
                        <div className="mt-1 text-slate-600 dark:text-slate-300">{g.usage_vi}</div>
                        {g.example_en && <div className="mt-1 italic text-slate-500">VD: {g.example_en}</div>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeSemesterDetail.questions?.length > 0 && (
                <div className="space-y-3">
                  <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                    Luyện tập kiểm tra ({activeSemesterDetail.questions.length} câu)
                  </h4>
                  {activeSemesterDetail.questions.slice(0, 10).map((q, qi) => {
                    const key = `sem-${qi}`;
                    const expected = String(q.answer || '');
                    const picked = revAnswers[key] || '';
                    const checked = revChecked[key];
                    const ok = picked.trim().toLowerCase() === expected.trim().toLowerCase();
                    return (
                      <div key={key} className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                        <div className="font-bold text-slate-900 dark:text-white">{q.prompt}</div>
                        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {(q.options || []).map((opt, oi) => (
                            <button
                              key={oi}
                              type="button"
                              onClick={() => {
                                setRevAnswers((p) => ({ ...p, [key]: opt }));
                                setRevChecked((p) => ({ ...p, [key]: true }));
                                const right = opt.trim().toLowerCase() === expected.trim().toLowerCase();
                                zopaBus.emitEvent(right ? 'answer_correct' : 'answer_incorrect', {
                                  semester: activeSemesterDetail.slug,
                                });
                              }}
                              className={`rounded-xl border p-2.5 text-left font-semibold ${FOCUS_RING} ${
                                picked === opt
                                  ? 'border-indigo-600 bg-indigo-50 text-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200'
                                  : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                              }`}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                        {checked && (
                          <div className={`mt-2 rounded-lg p-2 font-bold ${ok ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                            {ok ? 'Chính xác!' : `Đáp án đúng: ${expected}`} {q.explanation_vi ? `· ${q.explanation_vi}` : ''}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          )}

          {/* Grades 2-5 Midterm & Final Practice Pack */}
          {revPackForGrade && (
            <section className="surface-paper space-y-4 rounded-3xl p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">
                    {revPackForGrade.title}
                  </h3>
                  <p className="text-xs text-slate-500">Bài kiểm tra Giữa kỳ &amp; Cuối kỳ tương tác</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setActivePackTab('midterm')}
                    className={`rounded-xl px-4 py-2 text-xs font-extrabold ${FOCUS_RING} ${
                      activePackTab === 'midterm' ? 'bg-amber-500 text-white' : 'bg-slate-100 dark:bg-slate-800'
                    }`}
                  >
                    Giữa kỳ ({revPackForGrade.midterm_quiz.length} câu)
                  </button>
                  <button
                    type="button"
                    onClick={() => setActivePackTab('final')}
                    className={`rounded-xl px-4 py-2 text-xs font-extrabold ${FOCUS_RING} ${
                      activePackTab === 'final' ? 'bg-indigo-600 text-white' : 'bg-slate-100 dark:bg-slate-800'
                    }`}
                  >
                    Cuối kỳ ({revPackForGrade.final_quiz.length} câu)
                  </button>
                </div>
              </div>

              <div className="space-y-3">
                {(activePackTab === 'midterm' ? revPackForGrade.midterm_quiz : revPackForGrade.final_quiz).map(
                  (q, qi) => {
                    const key = `pack-${activePackTab}-${qi}`;
                    const expected = String(q.answer || '');
                    const picked = revAnswers[key] || '';
                    const checked = revChecked[key];
                    const ok = picked.trim().toLowerCase() === expected.trim().toLowerCase();
                    return (
                      <div key={key} className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-xs dark:border-slate-700 dark:bg-slate-800/60">
                        <div className="font-bold text-slate-900 dark:text-white">
                          {qi + 1}. {q.q || q.prompt}
                        </div>
                        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {(q.options || []).map((opt, oi) => (
                            <button
                              key={oi}
                              type="button"
                              onClick={() => {
                                setRevAnswers((p) => ({ ...p, [key]: opt }));
                                setRevChecked((p) => ({ ...p, [key]: true }));
                                const right = opt.trim().toLowerCase() === expected.trim().toLowerCase();
                                zopaBus.emitEvent(right ? 'answer_correct' : 'answer_incorrect', {
                                  pack: revPackForGrade.id,
                                });
                              }}
                              className={`rounded-xl border p-2.5 text-left font-semibold ${FOCUS_RING} ${
                                picked === opt
                                  ? 'border-indigo-600 bg-indigo-50 text-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200'
                                  : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900'
                              }`}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                        {checked && (
                          <div className={`mt-2 rounded-lg p-2 font-bold ${ok ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                            {ok ? 'Chính xác!' : `Đáp án đúng: ${expected}`} {q.exp_vi ? `· ${q.exp_vi}` : ''}
                          </div>
                        )}
                      </div>
                    );
                  }
                )}
              </div>
            </section>
          )}
        </div>
      )}

      {/* ================================================================== */}
      {/* VIEW C: GRADE UNITS GRID (TIỂU HỌC / THCS / THPT)                  */}
      {/* ================================================================== */}
      {(filterMode === 'primary' || filterMode === 'secondary' || filterMode === 'highschool') && (
        <>
          {loading || loadingLesson ? (
            <div className="surface-paper rounded-3xl p-8 text-center text-sm text-slate-500">
              {loadingLesson ? 'Đang mở nội dung Unit...' : 'Đang tải danh sách Units K12...'}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {filteredLessons.map((les) => (
                <HoverLift key={les.slug} className="rounded-3xl">
                  <button
                    type="button"
                    onClick={() => void openLesson(les.slug)}
                    className={`surface-paper flex h-full w-full flex-col justify-between space-y-3 rounded-3xl p-5 text-left shadow-sm transition-colors hover:border-indigo-500 ${FOCUS_RING}`}
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded-full bg-indigo-500/12 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:text-indigo-300">
                          {les.grade_label} · Unit {les.unit_num}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {completedUnits[les.slug] && (
                            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                          )}
                          <span className="font-mono text-[11px] font-bold text-slate-500">{les.cefr}</span>
                        </div>
                      </div>
                      <h3 className="text-base font-extrabold leading-snug text-slate-900 dark:text-white">
                        {les.title_vi || les.title}
                      </h3>
                      <p className="font-mono text-xs text-slate-500">{les.title}</p>
                      {Array.isArray(les.vocab) && les.vocab.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {les.vocab.slice(0, 4).map((v, i) => (
                            <span
                              key={i}
                              className="inline-flex items-center rounded-lg bg-slate-100 px-2 py-0.5 text-[11px] font-semibold dark:bg-slate-800"
                            >
                              {v.word}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center justify-between border-t border-slate-200 pt-2 font-mono text-[11px] text-slate-500 dark:border-slate-800">
                      <span>
                        {les.vocab_count || 0} từ · {les.quiz_count || 0} câu
                      </span>
                      <span className="font-bold text-indigo-600 dark:text-indigo-400">Vào học →</span>
                    </div>
                  </button>
                </HoverLift>
              ))}
            </div>
          )}

          {semesters.length > 0 && (
            <section className="surface-paper space-y-3 rounded-3xl p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
                  Đề cương Ôn tập Học kỳ Lớp {grade} ({semesters.length})
                </h2>
                <button
                  type="button"
                  onClick={() => {
                    setRevGrade(grade);
                    setFilterMode('revision');
                  }}
                  className={`text-xs font-extrabold text-indigo-600 hover:underline dark:text-indigo-300 ${FOCUS_RING}`}
                >
                  Mở trung tâm Ôn thi →
                </button>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {semesters.map((sem) => (
                  <div
                    key={sem.slug}
                    className="flex items-center justify-between gap-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-800/70"
                  >
                    <div>
                      <div className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                        {sem.semester_label} · {sem.cefr}
                      </div>
                      <div className="text-sm font-bold text-slate-900 dark:text-white">{sem.title_vi}</div>
                      <div className="text-[11px] text-slate-500">
                        {sem.grammar_count} ngữ pháp · {sem.question_count} câu ôn tập
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setRevGrade(grade);
                        setFilterMode('revision');
                        void openSemesterGuide(sem.slug);
                      }}
                      className={`shrink-0 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white ${FOCUS_RING}`}
                    >
                      Ôn tập →
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {/* ================================================================== */}
      {/* VIEW C-2: ACADEMIC & SPECIALIZED SUBJECTS (16 SUBJECTS, NON-PRIMARY) */}
      {/* ================================================================== */}
      {filterMode === 'academic' && (() => {
        const activeSub =
          ACADEMIC_16_SUBJECTS.find((s) => s.id === selectedAcademicId) || ACADEMIC_16_SUBJECTS[0];
        const linkedTopic = knowledgeTopics.find(
          (k) =>
            k.domain.toLowerCase().includes(activeSub.knowledge_domain.toLowerCase()) ||
            activeSub.knowledge_domain.toLowerCase().includes(k.domain.toLowerCase())
        );

        return (
          <div className="space-y-5">
            <section className="aurora-glass space-y-2 rounded-3xl p-5">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 px-3 py-1 text-xs font-extrabold text-indigo-700 dark:text-indigo-200">
                <Microscope className="h-3.5 w-3.5" />
                16 Chuyên ngành Học thuật &amp; ESP (THPT / Đại học — Tách biệt khỏi Tiểu học)
              </div>
              <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                Kho Bài giảng &amp; Thuật ngữ Chuyên ngành Quốc tế
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                Bao gồm Khoa học Máy tính (CS), AI, Viễn thông (Telecom), Vật lý, Toán học, Kinh tế học, Sinh học, Hóa học, Thần kinh học, Dinh dưỡng, Tâm lý, Kinh doanh, Quản trị, Thiết kế, Triết học và Môi trường.
              </p>
            </section>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="surface-paper space-y-2 rounded-3xl p-4 lg:col-span-5 shadow-sm">
                <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Danh sách 16 chuyên ngành ({ACADEMIC_16_SUBJECTS.length})
                </div>
                <div className="grid max-h-[520px] grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-1">
                  {ACADEMIC_16_SUBJECTS.map((sub, idx) => {
                    const active = sub.id === activeSub.id;
                    return (
                      <button
                        key={sub.id}
                        type="button"
                        onClick={() => setSelectedAcademicId(sub.id)}
                        className={`flex w-full items-center justify-between gap-2 rounded-2xl border p-3 text-left text-xs transition-colors ${FOCUS_RING} ${
                          active
                            ? 'border-indigo-600 bg-indigo-50 text-indigo-950 dark:bg-indigo-950/50 dark:text-indigo-50'
                            : 'border-slate-200 bg-white hover:border-indigo-300 dark:border-slate-700 dark:bg-slate-900'
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="font-extrabold truncate">
                            {idx + 1}. {sub.subject}
                          </div>
                          <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                            {sub.subject_vi} · {sub.channel}
                          </div>
                        </div>
                        <span className="shrink-0 rounded-full bg-indigo-500/12 px-2 py-0.5 font-mono text-[10px] font-extrabold text-indigo-700 dark:text-indigo-300">
                          {sub.cefr}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="surface-paper space-y-4 rounded-3xl p-5 sm:p-6 lg:col-span-7 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="rounded-full bg-indigo-500/15 px-3 py-1 font-mono text-[11px] font-extrabold text-indigo-700 dark:text-indigo-300">
                      CEFR {activeSub.cefr} · {activeSub.channel}
                    </span>
                    <h3 className="mt-2 text-xl font-extrabold text-slate-900 dark:text-white">
                      {activeSub.subject} — {activeSub.subject_vi}
                    </h3>
                    <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                      {activeSub.title}
                    </p>
                  </div>
                </div>

                <div className="aspect-video w-full overflow-hidden rounded-2xl border border-indigo-200 bg-slate-950 shadow-md dark:border-indigo-900">
                  <iframe
                    title={activeSub.title}
                    src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(activeSub.youtube_id)}?rel=0&modestbranding=1`}
                    className="h-full w-full"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                </div>

                {linkedTopic && (
                  <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-700 dark:bg-slate-800/60">
                    <div className="text-xs font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-300">
                      Học liệu ESP liên kết: {linkedTopic.title_vi}
                    </div>
                    {linkedTopic.summary_vi && (
                      <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                        {linkedTopic.summary_vi}
                      </p>
                    )}
                    {Array.isArray(linkedTopic.vocab) && linkedTopic.vocab.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {linkedTopic.vocab.slice(0, 8).map((kv, kvi) => (
                          <button
                            key={kvi}
                            type="button"
                            onClick={() => void zopaAudio.playWord(kv.word || '', accent, 1.0)}
                            className={`inline-flex items-center gap-1 rounded-xl bg-white px-2.5 py-1 text-[11px] font-bold text-slate-800 shadow-xs hover:border-indigo-400 dark:bg-slate-900 dark:text-slate-100 ${FOCUS_RING}`}
                          >
                            <Volume2 className="h-3 w-3 text-indigo-500" />
                            <span>{kv.word}</span>
                            {kv.vi && <span className="text-slate-400">· {kv.vi}</span>}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })()}

      {/* ================================================================== */}
      {/* VIEW D: ENRICHMENT — REAL WILDLIFE & ENVIRONMENTAL MEDIA           */}
      {/* ================================================================== */}
      {filterMode === 'real_media' ? (
        <RealMediaExplorer
          variant="k12"
          title="Chuyên mục Mở rộng K12: Từ vựng Ảnh thật & Âm thanh Tự nhiên"
          subtitle="Mở rộng vốn từ vựng sinh học, thiên nhiên và đời sống cho học sinh K12 với ảnh chụp thực tế và bản ghi âm gốc có kiểm chứng bản quyền."
        />
      ) : (
        <section className="aurora-glass flex flex-wrap items-center justify-between gap-4 rounded-3xl p-5">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-teal-500/12 px-3 py-1 text-[11px] font-extrabold text-teal-800 dark:text-teal-200">
              <Headphones className="h-3.5 w-3.5" />
              Mở rộng Đa phương thức (Wikimedia Commons Verified)
            </div>
            <h2 className="text-base font-extrabold text-slate-900 dark:text-white">
              Luyện nghe &amp; nhận diện từ vựng qua Ảnh thật và Âm thanh tự nhiên
            </h2>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Khám phá bộ ảnh chụp động vật, cá heo đại dương và âm thanh môi trường thật kèm trắc nghiệm phân biệt thính giác.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              zopaAudio.stopAll();
              setFilterMode('real_media');
            }}
            className={`shrink-0 rounded-2xl bg-gradient-to-r from-teal-600 to-indigo-600 px-4 py-2.5 text-xs font-extrabold text-white shadow-sm hover:opacity-95 ${FOCUS_RING}`}
          >
            Mở kho Ảnh &amp; Âm thanh thật →
          </button>
        </section>
      )}
    </div>
  );
};

export default K12AcademyPage;
