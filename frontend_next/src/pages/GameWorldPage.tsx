import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Archive,
  Award,
  CheckCircle2,
  Compass,
  Gamepad2,
  Hammer,
  Headphones,
  Keyboard,
  Layers,
  Loader2,
  Maximize2,
  MessageSquare,
  Minimize2,
  Palette,
  Pause,
  Play,
  Puzzle,
  Rocket,
  RotateCcw,
  Save,
  Search,
  Shield,
  Sparkles,
  Star,
  Swords,
  Trophy,
  Volume2,
  VolumeX,
  Zap,
} from 'lucide-react';
import { apiGet, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus } from '../lib/zopaBus';
import type { LifeScenario, MiniGameId } from '../games/MiniGamesHub';
import {
  OSS_GAME_SPECS,
  SandboxedGameHost,
  type OssGameId,
} from '../games/SandboxedGameHost';
import type { OdysseyQuest } from '../games/WordOdysseyCanvas';
import { ZopalishArcadeQuest, type ArcadeGameMode } from '../games/ZopalishArcadeQuest';
import type { PreferredAccent } from '../types';

const PhaserLexiconHollow = lazy(() => import('../games/PhaserLexiconHollow'));
const PhaserAetherVillage = lazy(() => import('../games/PhaserAetherVillage'));
const WordOdysseyCanvas = lazy(() =>
  import('../games/WordOdysseyCanvas').then((m) => ({ default: m.WordOdysseyCanvas }))
);
const TypingRushCanvas = lazy(() =>
  import('../games/TypingRushCanvas').then((m) => ({ default: m.TypingRushCanvas }))
);
const SentenceArchitectGame = lazy(() =>
  import('../games/SentenceArchitectGame').then((m) => ({ default: m.SentenceArchitectGame }))
);
const MiniGamesHub = lazy(() =>
  import('../games/MiniGamesHub').then((m) => ({ default: m.MiniGamesHub }))
);

type ActiveGameId =
  | 'hub'
  | 'lexicon_hollow'
  | 'aether_village'
  | OssGameId
  | ArcadeGameMode
  | 'odyssey'
  | 'typing_rush'
  | 'sentence_builder'
  | MiniGameId;

type LibraryCategory =
  | 'ALL'
  | 'FAVORITES'
  | 'RPG'
  | 'TYPING'
  | 'PUZZLE'
  | 'ADVENTURE'
  | 'LISTENING'
  | 'SIMULATION'
  | 'CHILDREN'
  | 'MULTIPLAYER';

type AgeFilter = 'ALL' | 'Preschool' | 'Primary' | 'Teen' | 'Adult';
type SkillFilter = 'ALL' | 'Vocabulary' | 'Grammar' | 'Listening' | 'Spelling' | 'Speaking' | 'Typing';

interface GameStatEntry {
  best_score?: number;
  plays?: number;
  max_combo?: number;
  last_score?: number;
  last_accuracy?: number;
  updated_at?: string;
}

interface GameCatalogItem {
  id: Exclude<ActiveGameId, 'hub'> | 'arena';
  title: string;
  subtitle: string;
  categories: Array<Exclude<LibraryCategory, 'ALL' | 'FAVORITES'>>;
  categoryLabel: string;
  skills: Array<Exclude<SkillFilter, 'ALL'>>;
  desc: string;
  art: string;
  cefrLevels: string[];
  cefrLabel: string;
  ageGroups: Array<Exclude<AgeFilter, 'ALL'>>;
  ageLabel: string;
  ctaStyle: string;
  iconBg: string;
  icon: React.ComponentType<{ className?: string }>;
  isExternalRoute?: boolean;
  isLegacyPrototype?: boolean;
  sourceLabel?: string;
  badgeSvg?: string;
}

const ALL_CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

const AGE_FILTERS: Array<{ id: AgeFilter; label: string }> = [
  { id: 'ALL', label: 'Tất cả độ tuổi' },
  { id: 'Preschool', label: 'Preschool (3–6)' },
  { id: 'Primary', label: 'Primary (6–11)' },
  { id: 'Teen', label: 'Teen (11–18)' },
  { id: 'Adult', label: 'Adult / Luyện thi' },
];

const SKILL_FILTERS: Array<{ id: SkillFilter; label: string }> = [
  { id: 'ALL', label: 'Mọi kỹ năng' },
  { id: 'Vocabulary', label: 'Từ vựng' },
  { id: 'Grammar', label: 'Ngữ pháp' },
  { id: 'Listening', label: 'Nghe' },
  { id: 'Spelling', label: 'Chính tả & Phonics' },
  { id: 'Speaking', label: 'Giao tiếp' },
  { id: 'Typing', label: 'Tốc độ gõ' },
];

const CATEGORIES: Array<{ id: LibraryCategory; label: string }> = [
  { id: 'ALL', label: 'Tất cả thư viện' },
  { id: 'FAVORITES', label: 'Yêu thích' },
  { id: 'RPG', label: 'RPG' },
  { id: 'TYPING', label: 'Typing' },
  { id: 'PUZZLE', label: 'Puzzle' },
  { id: 'ADVENTURE', label: 'Adventure' },
  { id: 'LISTENING', label: 'Listening' },
  { id: 'SIMULATION', label: 'Simulation' },
  { id: 'CHILDREN', label: 'Children' },
  { id: 'MULTIPLAYER', label: 'Multiplayer' },
];

const GAME_CATALOG: GameCatalogItem[] = [
  {
    id: 'neverwell_moor',
    title: 'Neverwell Moor: Pixel RPG World',
    subtitle: 'Original Liberated Pixel Cup Action RPG • Village, Bridge, Forest & Cave',
    categories: ['RPG', 'ADVENTURE'],
    categoryLabel: 'Real Open-Source RPG',
    skills: ['Speaking', 'Vocabulary', 'Grammar'],
    desc: 'Game nhập vai Pixel nguyên bản (MIT + CC-BY-SA-3.0): thế giới làng Neverwell, sông cầu gỗ, đồng cỏ, hang động, chiến đấu & nhiệm vụ tiếng Anh tương tác theo ngữ cảnh.',
    art: '/games/neverwell-moor/resources/img/logo.png',
    badgeSvg: '/assets/arcade/gem.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2'],
    cefrLabel: 'A1–B2',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-emerald-600 hover:bg-emerald-500 text-white',
    iconBg: 'bg-emerald-500/20 text-emerald-600 dark:text-emerald-300',
    icon: Compass,
    sourceLabel: 'nm-prototype (MIT + CC-BY-SA)',
  },
  {
    id: 'gothicvania_cemetery',
    title: 'Gothicvania Cemetery',
    subtitle: 'Original Ansimuz Pixel Action Platformer • Combat, Enemies & 3 Stages',
    categories: ['RPG', 'ADVENTURE'],
    categoryLabel: 'Real Open-Source Action',
    skills: ['Vocabulary', 'Grammar'],
    desc: 'Game hành động đi cảnh Pixel nguyên bản (MIT + Ansimuz CC0): nhân vật kiếm sĩ, mây trăng parallax, chiến đấu với quái vật, 3 màn chơi và nhiệm vụ từ vựng CEFR.',
    art: '/assets/pixel_games/hollow/biomes/cemetery/graveyard.png',
    badgeSvg: '/assets/arcade/star.svg',
    cefrLevels: ['A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A2–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-rose-600 hover:bg-rose-500 text-white',
    iconBg: 'bg-rose-500/20 text-rose-600 dark:text-rose-300',
    icon: Swords,
    sourceLabel: 'legacy-games (MIT + CC0)',
  },
  {
    id: 'lexicon_hollow',
    title: 'Lexicon: The Hollow',
    subtitle: 'Phaser 3 Pixel Action Roguelite • 3 Biomes & 2-Phase Boss',
    categories: ['RPG', 'ADVENTURE'],
    categoryLabel: 'Pixel Roguelite • Action',
    skills: ['Vocabulary', 'Grammar'],
    desc: 'Hành động Roguelite đồ họa Pixel CC0: 3 quần xã sinh thái parallax, combo cận chiến/phép thuật, 3 loại quái, Boss Vampire 2 giai đoạn và giải mã cổ ngữ mở khóa cửa.',
    art: '/assets/pixel_games/hollow/biomes/cemetery/graveyard.png',
    badgeSvg: '/assets/arcade/star.svg',
    cefrLevels: ['A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A2–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-rose-600 hover:bg-rose-500 text-white',
    iconBg: 'bg-rose-500/20 text-rose-600 dark:text-rose-300',
    icon: Swords,
    sourceLabel: 'Phaser 3 · CC0 GothicVania',
  },
  {
    id: 'aether_village',
    title: 'Aether Village Chronicles',
    subtitle: 'Phaser 3 16x16 CC0 Pixel RPG • 4-Zone World & Clue Synthesis',
    categories: ['RPG', 'ADVENTURE', 'SIMULATION'],
    categoryLabel: 'Pixel RPG • Dialogue',
    skills: ['Speaking', 'Vocabulary', 'Grammar'],
    desc: 'Nhập vai thám hiểm ngôi làng Pixel CC0 đồng nhất (Quảng trường, Sông & Cầu gỗ, Rừng Thì Thầm, Cổng Hầm Ngục): hội thoại tiếng Anh phân nhánh, 4 nhiệm vụ tìm vật phẩm & tổng hợp manh mối, kỹ năng chiến đấu và lưu/nạp tiến độ.',
    art: '/assets/pixel_games/village/aether_village_cover.png',
    badgeSvg: '/assets/arcade/gem.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2'],
    cefrLabel: 'A1–B2',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-emerald-600 hover:bg-emerald-500 text-white',
    iconBg: 'bg-emerald-500/20 text-emerald-600 dark:text-emerald-300',
    icon: Compass,
    sourceLabel: 'Phaser 3 · CC0 Kenney Pixel Pack',
  },
  {
    id: 'arcade_memory',
    title: 'Arcade Memory Match 3D',
    subtitle: 'Bilingual 3D Flip Cards • Combo & SRS Sync',
    categories: ['PUZZLE', 'CHILDREN'],
    categoryLabel: 'Arcade • Puzzle',
    skills: ['Vocabulary', 'Listening'],
    desc: 'Lật cặp thẻ Anh – Việt 3D phát sáng, nghe phát âm chuẩn khi ghép đúng, nhận Sao/Đá quý và lưu trực tiếp vào thẻ SRS.',
    art: '/assets/v53-art/game_word_odyssey.jpg',
    badgeSvg: '/assets/arcade/gem.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2'],
    cefrLabel: 'A1–B2',
    ageGroups: ['Preschool', 'Primary', 'Teen', 'Adult'],
    ageLabel: 'Mọi lứa tuổi',
    ctaStyle: 'bg-teal-600 hover:bg-teal-500 text-white',
    iconBg: 'bg-teal-500/20 text-teal-600 dark:text-teal-300',
    icon: Layers,
    sourceLabel: 'Zopalish Arcade Cloud',
  },
  {
    id: 'arcade_sentence',
    title: 'Arcade Sentence Builder',
    subtitle: 'Tactile Word-Tile Quest • Verified Corpus',
    categories: ['PUZZLE'],
    categoryLabel: 'Arcade • Grammar',
    skills: ['Grammar', 'Vocabulary'],
    desc: 'Ghép nhanh các thẻ từ tiếng Anh từ kho câu chuẩn A1–C1 theo nghĩa Việt, nghe đọc cả câu và đồng bộ điểm lên hệ thống.',
    art: '/assets/v53-art/game_sentence_architect.jpg',
    badgeSvg: '/assets/arcade/shield.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-indigo-600 hover:bg-indigo-500 text-white',
    iconBg: 'bg-indigo-500/20 text-indigo-600 dark:text-indigo-300',
    icon: Puzzle,
    sourceLabel: 'Zopalish Arcade Cloud',
  },
  {
    id: 'arcade_spelling',
    title: 'Arcade Spelling Quest',
    subtitle: 'Anvil Letter Tiles & Keyboard Mode',
    categories: ['TYPING', 'PUZZLE'],
    categoryLabel: 'Arcade • Spelling',
    skills: ['Spelling', 'Vocabulary'],
    desc: 'Rèn chính tả qua nghĩa Việt, IPA và chữ cái ghép thẻ hoặc gõ bàn phím trực tiếp kèm Khiên bảo vệ chuỗi thắng.',
    art: '/assets/v53-art/game_spelling_kingdom.jpg',
    badgeSvg: '/assets/arcade/star.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-amber-600 hover:bg-amber-500 text-white',
    iconBg: 'bg-amber-500/20 text-amber-600 dark:text-amber-300',
    icon: Keyboard,
    sourceLabel: 'Zopalish Arcade Cloud',
  },
  {
    id: 'arcade_listening',
    title: 'Arcade Listening Lab',
    subtitle: 'UK/US Audio Recognition & 0.7x Mode',
    categories: ['LISTENING', 'CHILDREN'],
    categoryLabel: 'Arcade • Listening',
    skills: ['Listening', 'Vocabulary'],
    desc: 'Nghe phát âm chuẩn UK/US kèm chế độ chậm 0.7x để nhận diện từ vựng chính xác, mở khóa thành tựu và đồng bộ XP.',
    art: '/assets/v53-art/game_listening_sonar.jpg',
    badgeSvg: '/assets/arcade/gem.svg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Preschool', 'Primary', 'Teen', 'Adult'],
    ageLabel: 'Mọi lứa tuổi',
    ctaStyle: 'bg-sky-600 hover:bg-sky-500 text-white',
    iconBg: 'bg-sky-500/20 text-sky-600 dark:text-sky-300',
    icon: Headphones,
    sourceLabel: 'Zopalish Arcade Cloud',
  },
  {
    id: 'odyssey',
    title: 'Word Odyssey RPG (Legacy Canvas)',
    subtitle: 'Legacy Canvas • Đã thay thế bởi Lexicon: The Hollow & Aether Village',
    categories: ['RPG', 'ADVENTURE'],
    categoryLabel: 'RPG • Adventure',
    skills: ['Vocabulary', 'Listening'],
    desc: 'Bản Canvas cũ được lưu trữ nhằm bảo toàn điểm số lịch sử của học viên.',
    art: '/assets/v53-art/game_word_odyssey.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Compass,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'word_sokoban',
    title: 'Word Sokoban: Grammar Dungeon',
    subtitle: 'Push Word Crates onto POS Pedestals • 5 Rooms',
    categories: ['PUZZLE', 'ADVENTURE'],
    categoryLabel: 'Puzzle • Adventure',
    skills: ['Grammar', 'Vocabulary'],
    desc: 'Đẩy các thùng từ vựng tiếng Anh vào đúng bệ từ loại (NOUN, VERB, ADJ, ADV, PREP) để mở khóa cổng hầm ngục qua 5 phòng thử thách.',
    art: OSS_GAME_SPECS.word_sokoban.coverSrc,
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
    cefrLabel: 'A1–C2',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-teal-600 hover:bg-teal-500 text-white',
    iconBg: 'bg-teal-500/20 text-teal-600 dark:text-teal-300',
    icon: Puzzle,
    sourceLabel: 'Sokoban (MIT • Sandboxed)',
  },
  {
    id: 'typeemup',
    title: 'TypeEmUp: Space Typing Shooter',
    subtitle: 'Lock-On Wave Combat & Boss Battles',
    categories: ['TYPING'],
    categoryLabel: 'Typing',
    skills: ['Typing', 'Vocabulary'],
    desc: 'Khóa mục tiêu bằng khung xoay động, bắn hạ phi đội địch theo sóng, chiến đấu Boss mỗi 5 vòng kèm bàn phím chạm di động & từ vựng CEFR.',
    art: OSS_GAME_SPECS.typeemup.coverSrc,
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
    cefrLabel: 'A1–C2',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-sky-600 hover:bg-sky-500 text-white',
    iconBg: 'bg-sky-500/20 text-sky-600 dark:text-sky-300',
    icon: Keyboard,
    sourceLabel: 'TypeEmUp (MIT • Sandboxed)',
  },
  {
    id: 'memory_safari',
    title: 'Little Explorers Memory Safari',
    subtitle: 'Child-Safe Flip-Card & Phonics Adventure',
    categories: ['CHILDREN', 'PUZZLE'],
    categoryLabel: 'Children • Puzzle',
    skills: ['Spelling', 'Vocabulary', 'Listening'],
    desc: 'Trò chơi lật thẻ an toàn cho trẻ nhỏ với 12 hình minh họa chuẩn và phát âm tiếng Anh chậm rõ nét khi mở thẻ.',
    art: OSS_GAME_SPECS.memory_safari.coverSrc,
    cefrLevels: ['A1'],
    cefrLabel: 'Pre-A1 / A1',
    ageGroups: ['Preschool', 'Primary'],
    ageLabel: 'Preschool & Primary',
    ctaStyle: 'bg-amber-600 hover:bg-amber-500 text-white',
    iconBg: 'bg-amber-500/20 text-amber-600 dark:text-amber-300',
    icon: Sparkles,
    sourceLabel: 'Memory Safari (MIT • Sandboxed)',
  },
  {
    id: 'typing_rush',
    title: 'Typing Rush Starfighter (Legacy Canvas)',
    subtitle: 'Legacy Canvas • Bảo toàn điểm lịch sử',
    categories: ['TYPING'],
    categoryLabel: 'Typing',
    skills: ['Typing', 'Grammar'],
    desc: 'Bản Canvas cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_typing_rush.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Rocket,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'sentence_builder',
    title: 'Sentence Architect (Legacy Canvas)',
    subtitle: 'Legacy Canvas • Bảo toàn điểm lịch sử',
    categories: ['PUZZLE'],
    categoryLabel: 'Puzzle',
    skills: ['Grammar'],
    desc: 'Bản Canvas cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_sentence_architect.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Puzzle,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'spelling_kingdom',
    title: 'Spelling Kingdom Castle (Legacy)',
    subtitle: 'Legacy Mini-Game • Bảo toàn điểm lịch sử',
    categories: ['PUZZLE'],
    categoryLabel: 'Puzzle',
    skills: ['Spelling', 'Listening'],
    desc: 'Bản mini-game cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_spelling_kingdom.jpg',
    cefrLevels: ['A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A2–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Hammer,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'english_life',
    title: 'English Life Simulator (Legacy)',
    subtitle: 'Legacy Mini-Game • Đã nâng cấp lên Aether Village Chronicles',
    categories: ['SIMULATION', 'ADVENTURE'],
    categoryLabel: 'Simulation',
    skills: ['Speaking', 'Vocabulary'],
    desc: 'Bản hội thoại cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_english_life.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2'],
    cefrLabel: 'A1–B2',
    ageGroups: ['Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: MessageSquare,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'listening_adventure',
    title: 'Listening Sonar Bathysphere (Legacy)',
    subtitle: 'Legacy Canvas • Bảo toàn điểm lịch sử',
    categories: ['LISTENING', 'ADVENTURE'],
    categoryLabel: 'Listening • Adventure',
    skills: ['Listening', 'Vocabulary'],
    desc: 'Bản Canvas cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_listening_sonar.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1'],
    cefrLabel: 'A1–C1',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Headphones,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'little_explorers',
    title: 'Little Explorers Lab (Legacy)',
    subtitle: 'Legacy Mini-Game • Bảo toàn điểm lịch sử',
    categories: ['CHILDREN'],
    categoryLabel: 'Children',
    skills: ['Spelling', 'Vocabulary'],
    desc: 'Bản mini-game cũ được lưu trữ nhằm bảo toàn điểm số lịch sử.',
    art: '/assets/v53-art/game_little_explorers.jpg',
    cefrLevels: ['A1'],
    cefrLabel: 'Pre-A1 / A1',
    ageGroups: ['Preschool', 'Primary'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Palette,
    isLegacyPrototype: true,
    sourceLabel: 'Legacy Archive',
  },
  {
    id: 'arena',
    title: '1v1 Vocab Arena',
    subtitle: 'Real-Time 2-Player Room & AI Bot Practice',
    categories: ['MULTIPLAYER'],
    categoryLabel: 'Multiplayer',
    skills: ['Vocabulary', 'Speaking'],
    desc: 'Ghép trận nhanh hoặc đấu trực tiếp 2 người chơi qua mã phòng 6 ký tự (WebSocket thời gian thực) hoặc luyện tập riêng với AI Practice Bot.',
    art: '/assets/v53-art/game_arena.jpg',
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
    cefrLabel: 'A1–C2',
    ageGroups: ['Primary', 'Teen', 'Adult'],
    ageLabel: 'Primary – Adult',
    ctaStyle: 'bg-rose-600 hover:bg-rose-500 text-white',
    iconBg: 'bg-rose-500/20 text-rose-600 dark:text-rose-300',
    icon: Swords,
    isExternalRoute: true,
    sourceLabel: 'Zopalish Live Arena',
  },
  // Legacy / Archived prototypes: hidden by default behind explicit Archive toggle
  {
    id: 'typeblaster',
    title: 'TypeBlaster (Archived Prototype)',
    subtitle: 'Legacy Prototype • Đã loại khỏi danh mục đề xuất',
    categories: ['TYPING'],
    categoryLabel: 'Typing',
    skills: ['Typing'],
    desc: 'Bản thử nghiệm cũ đã được thay thế bởi TypeEmUp & Typing Rush Starfighter. Giữ lại để bảo toàn dữ liệu lưu cũ.',
    art: OSS_GAME_SPECS.typeblaster.coverSrc,
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
    cefrLabel: 'A1–C2',
    ageGroups: ['Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Keyboard,
    isLegacyPrototype: true,
    sourceLabel: 'Archived Prototype',
  },
  {
    id: 'blob_knight',
    title: 'Blob Knight (Archived Prototype)',
    subtitle: 'Legacy Prototype • Đã loại khỏi danh mục đề xuất',
    categories: ['RPG'],
    categoryLabel: 'RPG',
    skills: ['Vocabulary'],
    desc: 'Bản thử nghiệm cũ đã được thay thế bởi Word Odyssey RPG & Word Sokoban. Giữ lại để bảo toàn dữ liệu lưu cũ.',
    art: OSS_GAME_SPECS.blob_knight.coverSrc,
    cefrLevels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
    cefrLabel: 'A1–C2',
    ageGroups: ['Teen', 'Adult'],
    ageLabel: 'Archived',
    ctaStyle: 'bg-slate-700 hover:bg-slate-600 text-white',
    iconBg: 'bg-slate-700 text-slate-300',
    icon: Shield,
    isLegacyPrototype: true,
    sourceLabel: 'Archived Prototype',
  },
];

function getStoredAccent(): PreferredAccent {
  try {
    return localStorage.getItem('zopa_next_accent') === 'US' ? 'US' : 'UK';
  } catch {
    return 'UK';
  }
}

function loadFavorites(): string[] {
  try {
    const raw = localStorage.getItem('zopa_game_favorites');
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.map(String) : ['lexicon_hollow', 'aether_village', 'word_sokoban'];
  } catch {
    return ['lexicon_hollow', 'aether_village', 'word_sokoban'];
  }
}

const CoverImage: React.FC<{
  src: string;
  alt: string;
  gameId: string;
  className?: string;
}> = ({ src, alt, gameId, className = '' }) => {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (failed) {
    return (
      <div
        className={`w-full h-full flex flex-col items-center justify-center p-4 text-center bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-sky-200 ${className}`}
      >
        <Headphones className="w-10 h-10 mb-2 text-sky-400" />
        <span className="text-xs font-extrabold">{alt}</span>
        <span className="text-[10px] font-mono text-slate-400 mt-1">{gameId}</span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setFailed(true)}
      className={className}
      loading="lazy"
    />
  );
};

export const GameWorldPage: React.FC = () => {
  const activeStageRef = useRef<HTMLDivElement | null>(null);
  const [activeMode, setActiveMode] = useState<ActiveGameId>('hub');
  const [stageKey, setStageKey] = useState(1);
  const [stagePaused, setStagePaused] = useState(false);
  const [stageSaveMsg, setStageSaveMsg] = useState('');
  const [spotlightId, setSpotlightId] = useState<GameCatalogItem['id']>('lexicon_hollow');
  const [category, setCategory] = useState<LibraryCategory>('ALL');
  const [ageFilter, setAgeFilter] = useState<AgeFilter>('ALL');
  const [skillFilter, setSkillFilter] = useState<SkillFilter>('ALL');
  const [cefr, setCefr] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [showLegacy, setShowLegacy] = useState(false);
  const [favorites, setFavorites] = useState<string[]>(() => loadFavorites());
  const [sfxEnabled, setSfxEnabled] = useState<boolean>(true);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [reducedMotion, setReducedMotion] = useState<boolean>(() =>
    typeof window !== 'undefined' &&
    Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)
  );

  const [quests, setQuests] = useState<OdysseyQuest[]>([]);
  const [lifeScenarios, setLifeScenarios] = useState<LifeScenario[]>([]);
  const [stats, setStats] = useState<Record<string, GameStatEntry>>({});
  const [saveScores, setSaveScores] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState<boolean>(true);

  const accent = getStoredAccent();

  const toggleFavorite = useCallback((gid: string) => {
    setFavorites((prev) => {
      const next = prev.includes(gid) ? prev.filter((x) => x !== gid) : [...prev, gid];
      try {
        localStorage.setItem('zopa_game_favorites', JSON.stringify(next));
      } catch {
        // ignore
      }
      void apiPut('/api/games/save/library_favorites', {
        high_score: next.length,
        state: { favorites: next },
      }).catch(() => {});
      return next;
    });
  }, []);

  const loadGameWorldData = useCallback(async () => {
    try {
      const [wd, st, favSave] = await Promise.all([
        apiGet<{
          quests?: OdysseyQuest[];
          life_scenarios?: LifeScenario[];
        }>('/api/games/world-data'),
        apiGet<{ stats?: Record<string, GameStatEntry> }>('/api/games/stats'),
        apiGet<{ found?: boolean; state?: { favorites?: string[] } }>('/api/games/save/library_favorites').catch(
          () => null
        ),
      ]);
      setQuests(Array.isArray(wd?.quests) ? wd.quests : []);
      setLifeScenarios(Array.isArray(wd?.life_scenarios) ? wd.life_scenarios : []);
      setStats(st?.stats || {});
      if (favSave?.found && Array.isArray(favSave.state?.favorites)) {
        const synced = favSave.state.favorites.map(String);
        setFavorites(synced);
        try {
          localStorage.setItem('zopa_game_favorites', JSON.stringify(synced));
        } catch {
          // ignore
        }
      }

      const saveIds = [
        'lexicon_hollow',
        'aether_village',
        'arcade_memory',
        'arcade_sentence',
        'arcade_spelling',
        'arcade_listening',
        'zopalish_arcade_wallet',
        'typeemup',
        'word_sokoban',
        'memory_safari',
        'typeblaster',
        'blob_knight',
        'odyssey',
        'typing_rush',
        'sentence_builder',
        'little_explorers',
        'spelling_kingdom',
        'english_life',
        'listening_adventure',
      ];
      const saveResults = await Promise.allSettled(
        saveIds.map((gid) => apiGet<{ game_id: string; high_score?: number }>(`/api/games/save/${gid}`))
      );
      const nextSaves: Record<string, number> = {};
      saveResults.forEach((r, i) => {
        if (r.status === 'fulfilled' && r.value) {
          nextSaves[saveIds[i]] = Number(r.value.high_score || 0);
        }
      });
      setSaveScores(nextSaves);
    } catch {
      // keep fallback state
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    zopaBus.setModuleContext('games');
    void loadGameWorldData();
    return () => zopaAudio.stopAll();
  }, [loadGameWorldData]);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);

  const getGameMetrics = useCallback(
    (gid: string) => {
      const st = stats[gid] || {};
      const best = Math.max(Number(st.best_score || 0), Number(saveScores[gid] || 0));
      const plays = Number(st.plays || 0);
      const lastAcc = Number(st.last_accuracy || 0);
      return { best, plays, lastAcc };
    },
    [saveScores, stats]
  );

  const visibleCatalog = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return GAME_CATALOG.filter((item) => {
      if (item.isLegacyPrototype && !showLegacy) return false;
      if (category === 'FAVORITES' && !favorites.includes(item.id)) return false;
      if (category !== 'ALL' && category !== 'FAVORITES' && !item.categories.includes(category)) return false;
      if (ageFilter !== 'ALL' && !item.ageGroups.includes(ageFilter)) return false;
      if (skillFilter !== 'ALL' && !item.skills.includes(skillFilter)) return false;
      if (cefr !== 'ALL' && !item.cefrLevels.includes(cefr)) return false;
      if (
        q &&
        !item.title.toLowerCase().includes(q) &&
        !item.subtitle.toLowerCase().includes(q) &&
        !item.categoryLabel.toLowerCase().includes(q) &&
        !item.desc.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [ageFilter, category, cefr, favorites, searchQuery, showLegacy, skillFilter]);

  const recentGames = useMemo(() => {
    return GAME_CATALOG.filter((item) => {
      if (item.isLegacyPrototype && !showLegacy) return false;
      const m = getGameMetrics(item.id);
      return m.best > 0 || m.plays > 0;
    });
  }, [getGameMetrics, showLegacy]);

  const spotlightGame = useMemo(() => {
    const found = visibleCatalog.find((g) => g.id === spotlightId);
    return found || visibleCatalog[0] || GAME_CATALOG[0];
  }, [spotlightId, visibleCatalog]);

  const achievements = useMemo(() => {
    const totalPlaysCount = Object.values(stats).reduce((sum, s) => sum + Number(s.plays || 0), 0);
    const maxScoreAll = Math.max(
      0,
      ...Object.values(stats).map((s) => Number(s.best_score || 0)),
      ...Object.values(saveScores)
    );
    return [
      {
        id: 'first_quest',
        title: 'Khởi hành Game World',
        desc: 'Hoàn thành ít nhất 1 lượt chơi bất kỳ',
        unlocked: totalPlaysCount >= 1 || maxScoreAll > 0,
      },
      {
        id: 'sokoban_scholar',
        title: 'Giải mã Word Sokoban',
        desc: 'Đạt điểm trong Word Sokoban: Grammar Dungeon',
        unlocked: getGameMetrics('word_sokoban').best > 0,
      },
      {
        id: 'safari_explorer',
        title: 'Nhà thám hiểm Memory Safari',
        desc: 'Hoàn thành bàn ghép thẻ trong Memory Safari',
        unlocked: getGameMetrics('memory_safari').best > 0,
      },
      {
        id: 'high_scorer',
        title: 'Bậc thầy 200+ điểm',
        desc: 'Đạt mốc 200+ điểm ở bất kỳ tựa game nào',
        unlocked: maxScoreAll >= 200,
      },
      {
        id: 'arcade_first_win',
        title: 'Nhà chinh phục Zopalish Arcade',
        desc: 'Hoàn thành ít nhất 1 chế độ trong Zopalish Arcade',
        unlocked:
          getGameMetrics('arcade_memory').plays > 0 ||
          getGameMetrics('arcade_sentence').plays > 0 ||
          getGameMetrics('arcade_spelling').plays > 0 ||
          getGameMetrics('arcade_listening').plays > 0,
      },
      {
        id: 'arcade_all_four',
        title: 'Tứ Trụ Arcade Master',
        desc: 'Chiến thắng cả 4 chế độ Memory, Sentence, Spelling & Listening',
        unlocked:
          getGameMetrics('arcade_memory').best > 0 &&
          getGameMetrics('arcade_sentence').best > 0 &&
          getGameMetrics('arcade_spelling').best > 0 &&
          getGameMetrics('arcade_listening').best > 0,
      },
      {
        id: 'arcade_collector',
        title: 'Sưu tầm Sao & Đá quý Arcade',
        desc: 'Tích luỹ kho báu Sao & Đá quý từ các lượt chơi Arcade',
        unlocked: Number(saveScores['zopalish_arcade_wallet'] || 0) >= 3,
      },
    ];
  }, [getGameMetrics, saveScores, stats]);

  const launchGame = (item: GameCatalogItem) => {
    if (item.isExternalRoute) {
      window.location.hash = '#arena';
      return;
    }
    setStagePaused(false);
    setStageSaveMsg('');
    setActiveMode(item.id as ActiveGameId);
  };

  const toggleReactFullscreen = async () => {
    try {
      if (!document.fullscreenElement && activeStageRef.current) {
        await activeStageRef.current.requestFullscreen();
      } else if (document.fullscreenElement) {
        await document.exitFullscreen();
      }
    } catch {
      // ignore
    }
  };

  const handleManualSaveReactStage = async () => {
    if (activeMode === 'hub') return;
    try {
      const m = getGameMetrics(activeMode);
      await apiPut(`/api/games/save/${encodeURIComponent(activeMode)}`, {
        high_score: m.best,
        state: { cefr, savedAt: new Date().toISOString() },
      });
      setStageSaveMsg('Đã lưu tiến độ');
      window.setTimeout(() => setStageSaveMsg(''), 2200);
    } catch {
      setStageSaveMsg('Không thể lưu lúc này');
    }
  };

  /* ---- Active Phaser 3 Pixel-Art Flagship Views (Dynamic Lazy-Loaded) ---- */
  if (activeMode === 'lexicon_hollow') {
    return (
      <Suspense
        fallback={
          <div className="aurora-glass flex items-center justify-center gap-2 rounded-3xl p-12 text-xs font-bold">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
            <span>Đang nạp động cơ Pixel-Art Phaser 3 (Lexicon: The Hollow)...</span>
          </div>
        }
      >
        <PhaserLexiconHollow
          cefr={cefr}
          sfxEnabled={sfxEnabled}
          onBackToHub={() => {
            zopaAudio.stopAll();
            setActiveMode('hub');
          }}
          onStatsUpdated={() => void loadGameWorldData()}
        />
      </Suspense>
    );
  }

  if (activeMode === 'aether_village') {
    return (
      <Suspense
        fallback={
          <div className="aurora-glass flex items-center justify-center gap-2 rounded-3xl p-12 text-xs font-bold">
            <Loader2 className="h-5 w-5 animate-spin text-emerald-500" />
            <span>Đang nạp động cơ Pixel-Art Phaser 3 (Aether Village Chronicles)...</span>
          </div>
        }
      >
        <PhaserAetherVillage
          cefr={cefr}
          sfxEnabled={sfxEnabled}
          onBackToHub={() => {
            zopaAudio.stopAll();
            setActiveMode('hub');
          }}
          onStatsUpdated={() => void loadGameWorldData()}
        />
      </Suspense>
    );
  }

  /* ---- Active Sandboxed OSS Game Views ---- */
  if (
    activeMode === 'neverwell_moor' ||
    activeMode === 'gothicvania_cemetery' ||
    activeMode === 'typeemup' ||
    activeMode === 'word_sokoban' ||
    activeMode === 'memory_safari' ||
    activeMode === 'typeblaster' ||
    activeMode === 'blob_knight'
  ) {
    return (
      <SandboxedGameHost
        gameId={activeMode}
        initialCefr={cefr}
        initialMuted={!sfxEnabled}
        accent={accent}
        onBackToHub={() => setActiveMode('hub')}
        onStatsUpdated={() => void loadGameWorldData()}
      />
    );
  }

  /* ---- Active React Flagship Game Views with Pause/Resume/Restart/Save/Exit ---- */
  if (activeMode !== 'hub') {
    return (
      <div ref={activeStageRef} className="space-y-3">
        <div className="aurora-glass rounded-2xl p-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                zopaAudio.stopAll();
                setActiveMode('hub');
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/80 dark:bg-slate-800 text-xs font-bold hover:bg-white transition"
            >
              Thoát về Thư viện
            </button>
            <button
              type="button"
              onClick={() => {
                setStagePaused((p) => !p);
                window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
              }}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white/80 dark:bg-slate-800 text-xs font-bold"
            >
              {stagePaused ? <Play className="w-3.5 h-3.5 text-emerald-500" /> : <Pause className="w-3.5 h-3.5 text-sky-500" />}
              {stagePaused ? 'Tiếp tục' : 'Tạm dừng'}
            </button>
            <button
              type="button"
              onClick={() => {
                setStagePaused(false);
                setStageKey((k) => k + 1);
              }}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white/80 dark:bg-slate-800 text-xs font-bold"
            >
              <RotateCcw className="w-3.5 h-3.5 text-amber-500" />
              Chơi lại
            </button>
            <button
              type="button"
              onClick={() => void handleManualSaveReactStage()}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-600 text-white text-xs font-bold"
            >
              <Save className="w-3.5 h-3.5" />
              Lưu
            </button>
            {stageSaveMsg && (
              <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-600 dark:text-emerald-400">
                <CheckCircle2 className="w-3.5 h-3.5" />
                {stageSaveMsg}
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={() => void toggleReactFullscreen()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 text-slate-100 border border-slate-700 text-xs font-bold hover:bg-slate-800"
          >
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            {isFullscreen ? 'Thu gọn' : 'Toàn màn hình'}
          </button>
        </div>

        <div key={`${activeMode}-${stageKey}`}>
          <Suspense
            fallback={
              <div className="aurora-glass flex items-center justify-center gap-2 rounded-3xl p-10 text-xs font-bold">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
                <span>Đang mở trò chơi...</span>
              </div>
            }
          >
            {(activeMode === 'arcade_memory' ||
              activeMode === 'arcade_sentence' ||
              activeMode === 'arcade_spelling' ||
              activeMode === 'arcade_listening') && (
              <ZopalishArcadeQuest
                initialMode={activeMode}
                cefr={cefr}
                accent={accent}
                sfxEnabled={sfxEnabled}
                reducedMotion={reducedMotion}
                onBackToHub={() => setActiveMode('hub')}
                onStatsUpdated={() => void loadGameWorldData()}
              />
            )}
            {activeMode === 'odyssey' && (
              <WordOdysseyCanvas
                quests={quests}
                cefr={cefr}
                accent={accent}
                sfxEnabled={sfxEnabled}
                reducedMotion={reducedMotion}
                onBackToHub={() => setActiveMode('hub')}
                onStatsUpdated={() => void loadGameWorldData()}
              />
            )}
            {activeMode === 'typing_rush' && (
              <TypingRushCanvas
                cefr={cefr}
                accent={accent}
                sfxEnabled={sfxEnabled}
                reducedMotion={reducedMotion}
                onBackToHub={() => setActiveMode('hub')}
                onStatsUpdated={() => void loadGameWorldData()}
              />
            )}
            {activeMode === 'sentence_builder' && (
              <SentenceArchitectGame
                cefr={cefr}
                accent={accent}
                sfxEnabled={sfxEnabled}
                reducedMotion={reducedMotion}
                onBackToHub={() => setActiveMode('hub')}
                onStatsUpdated={() => void loadGameWorldData()}
              />
            )}
            {(activeMode === 'little_explorers' ||
              activeMode === 'spelling_kingdom' ||
              activeMode === 'english_life' ||
              activeMode === 'listening_adventure') && (
              <MiniGamesHub
                initialMode={activeMode}
                cefr={cefr}
                accent={accent}
                sfxEnabled={sfxEnabled}
                reducedMotion={reducedMotion}
                lifeScenarios={lifeScenarios}
                onBackToHub={() => setActiveMode('hub')}
                onStatsUpdated={() => void loadGameWorldData()}
              />
            )}
          </Suspense>
        </div>
      </div>
    );
  }

  const spotMetrics = getGameMetrics(spotlightGame.id);
  const SpotIcon = spotlightGame.icon;
  const totalPlays = Object.values(stats).reduce((sum, s) => sum + Number(s.plays || 0), 0);
  const bestOverall = Math.max(
    0,
    ...Object.values(stats).map((s) => Number(s.best_score || 0)),
    ...Object.values(saveScores)
  );

  return (
    <div className="aurora-glass rounded-3xl overflow-hidden shadow-xl">
      <div className="flex flex-col lg:flex-row min-h-[720px]">
        {/* STEAM-STYLE SOFT AURORA LEFT LIBRARY RAIL */}
        <aside className="w-full lg:w-72 shrink-0 bg-white/55 dark:bg-slate-900/65 border-b lg:border-b-0 lg:border-r border-slate-200/70 dark:border-slate-800/80 flex flex-col">
          <div className="p-4 border-b border-slate-200/70 dark:border-slate-800/80 space-y-3">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-indigo-500/15 border border-indigo-400/40 text-indigo-600 dark:text-indigo-300 flex items-center justify-center">
                <Gamepad2 className="w-5 h-5" />
              </div>
              <div>
                <h1 className="text-sm font-black tracking-tight">THƯ VIỆN TRÒ CHƠI</h1>
                <div className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                  {visibleCatalog.length} tựa game • {totalPlays} lượt
                </div>
              </div>
            </div>

            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm theo tên game..."
                className="w-full rounded-xl bg-white/80 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 pl-8 pr-3 py-1.5 text-xs focus:outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          {/* Favorites + Categories */}
          <div className="p-2.5 border-b border-slate-200/70 dark:border-slate-800/80 space-y-1">
            <div className="px-2 py-1 text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Bộ sưu tập &amp; Thể loại
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-1 gap-1">
              {CATEGORIES.map((cat) => {
                const active = category === cat.id;
                return (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => setCategory(cat.id)}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl text-xs font-semibold transition ${
                      active
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-white/5'
                    }`}
                  >
                    <span className="inline-flex items-center gap-1.5 truncate">
                      {cat.id === 'FAVORITES' && <Star className="w-3.5 h-3.5 text-amber-400 fill-amber-400" />}
                      {cat.label}
                    </span>
                    {cat.id === 'FAVORITES' && (
                      <span className="text-[10px] font-mono opacity-80">{favorites.length}</span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Quick Select List */}
          <div className="flex-1 overflow-y-auto p-2 space-y-1 max-h-64 lg:max-h-[340px]">
            <div className="px-2 py-1 text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Danh sách nhanh
            </div>
            {visibleCatalog.map((item) => {
              const Icon = item.icon;
              const selected = spotlightGame.id === item.id;
              const isFav = favorites.includes(item.id);
              const m = getGameMetrics(item.id);
              return (
                <div
                  key={item.id}
                  onClick={() => setSpotlightId(item.id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      setSpotlightId(item.id);
                    }
                  }}
                  className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl text-left text-xs cursor-pointer transition ${
                    selected
                      ? 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-200 border border-indigo-400/40'
                      : 'text-slate-700 dark:text-slate-300 hover:bg-white/50 dark:hover:bg-white/5'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Icon className="w-3.5 h-3.5 shrink-0 text-indigo-500 dark:text-sky-300" />
                    <span className="truncate font-semibold">{item.title}</span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {m.best > 0 && (
                      <span className="text-[10px] font-mono text-amber-600 dark:text-amber-300">{m.best}</span>
                    )}
                    <button
                      type="button"
                      aria-label={isFav ? 'Bỏ yêu thích' : 'Thêm vào yêu thích'}
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleFavorite(item.id);
                      }}
                      className="p-0.5 rounded hover:bg-black/5 dark:hover:bg-white/10"
                    >
                      <Star
                        className={`w-3 h-3 ${
                          isFav ? 'text-amber-400 fill-amber-400' : 'text-slate-400'
                        }`}
                      />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Explicit Default-OFF Legacy/Archived Prototypes Toggle */}
          <div className="p-3 border-t border-slate-200/70 dark:border-slate-800/80">
            <label className="flex items-center justify-between gap-2 cursor-pointer text-[11px] text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200">
              <span className="inline-flex items-center gap-1.5">
                <Archive className="w-3.5 h-3.5" />
                Legacy / Archived Prototypes
              </span>
              <input
                type="checkbox"
                checked={showLegacy}
                onChange={(e) => setShowLegacy(e.target.checked)}
                className="accent-indigo-600 rounded"
              />
            </label>
          </div>
        </aside>

        {/* RIGHT MAIN SHOWCASE + SHELVES */}
        <div className="flex-1 p-4 sm:p-6 space-y-6 overflow-x-hidden">
          {/* Independent Age + CEFR + Skill Filters + Audio/Motion Controls */}
          <section className="space-y-2.5 pb-4 border-b border-slate-200/70 dark:border-slate-800">
            <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-bold text-slate-500 mr-1">Độ tuổi:</span>
                {AGE_FILTERS.map((ag) => (
                  <button
                    key={ag.id}
                    type="button"
                    onClick={() => setAgeFilter(ag.id)}
                    className={`px-2.5 py-1 rounded-full text-[11px] font-bold transition ${
                      ageFilter === ag.id
                        ? 'bg-sky-600 text-white'
                        : 'bg-white/75 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                    }`}
                  >
                    {ag.label}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <span className="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 text-[11px] font-mono font-bold">
                  <Trophy className="w-3.5 h-3.5 inline mr-1" />
                  Kỷ lục: {bestOverall}
                </span>
                <button
                  type="button"
                  onClick={() => setSfxEnabled((v) => !v)}
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold ${
                    sfxEnabled
                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                      : 'bg-white/75 dark:bg-slate-800 text-slate-500'
                  }`}
                >
                  {sfxEnabled ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
                  SFX
                </button>
                <button
                  type="button"
                  onClick={() => setReducedMotion((v) => !v)}
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold ${
                    reducedMotion
                      ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                      : 'bg-sky-500/15 text-sky-700 dark:text-sky-300'
                  }`}
                >
                  {reducedMotion ? <Sparkles className="w-3.5 h-3.5" /> : <Zap className="w-3.5 h-3.5" />}
                  {reducedMotion ? 'Giảm động' : 'Đầy đủ'}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1">
                <span className="text-[11px] font-bold text-slate-500 mr-1">CEFR:</span>
                {['ALL', ...ALL_CEFR_LEVELS].map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setCefr(lvl)}
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold transition ${
                      cefr === lvl
                        ? 'bg-indigo-600 text-white'
                        : 'bg-white/75 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                    }`}
                  >
                    {lvl === 'ALL' ? 'Tất cả' : lvl}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-1">
                <span className="text-[11px] font-bold text-slate-500 mr-1">Kỹ năng:</span>
                {SKILL_FILTERS.map((sk) => (
                  <button
                    key={sk.id}
                    type="button"
                    onClick={() => setSkillFilter(sk.id)}
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold transition ${
                      skillFilter === sk.id
                        ? 'bg-violet-600 text-white'
                        : 'bg-white/75 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                    }`}
                  >
                    {sk.label}
                  </button>
                ))}
              </div>
            </div>
          </section>

          {/* Featured Hero Showcase */}
          <section className="surface-paper rounded-2xl overflow-hidden border border-slate-200/80 dark:border-slate-800 shadow-lg">
            <div className="grid grid-cols-1 xl:grid-cols-12">
              <div className="xl:col-span-5 relative min-h-[220px] sm:min-h-[250px] bg-slate-950 overflow-hidden">
                <CoverImage
                  src={spotlightGame.art}
                  alt={spotlightGame.title}
                  gameId={spotlightGame.id}
                  className="w-full h-full object-cover"
                />
                <div className="absolute inset-0 bg-gradient-to-t xl:bg-gradient-to-r from-slate-950/80 via-slate-950/20 to-transparent" />
                <span className="absolute top-3 left-3 px-2.5 py-1 rounded-full bg-slate-950/85 border border-white/15 text-[10px] font-bold uppercase tracking-wider text-sky-300">
                  {spotlightGame.categoryLabel}
                </span>
              </div>

              <div className="xl:col-span-7 p-5 flex flex-col justify-between gap-4">
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${spotlightGame.iconBg}`}>
                        <SpotIcon className="w-5 h-5" />
                      </div>
                      <div>
                        <h2 className="text-xl sm:text-2xl font-black">{spotlightGame.title}</h2>
                        <p className="text-xs text-slate-500 dark:text-slate-400">{spotlightGame.subtitle}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleFavorite(spotlightGame.id)}
                      className="p-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700"
                      title="Yêu thích"
                    >
                      <Star
                        className={`w-4 h-4 ${
                          favorites.includes(spotlightGame.id)
                            ? 'text-amber-400 fill-amber-400'
                            : 'text-slate-400'
                        }`}
                      />
                    </button>
                  </div>

                  <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">{spotlightGame.desc}</p>

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="px-2.5 py-1 rounded-lg bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 font-mono font-bold">
                      CEFR {spotlightGame.cefrLabel}
                    </span>
                    <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      {spotlightGame.ageLabel}
                    </span>
                    <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono">
                      Best: <strong className="text-amber-600 dark:text-amber-300">{spotMetrics.best}</strong>
                    </span>
                    <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono">
                      Đã chơi: <strong className="text-emerald-600 dark:text-emerald-300">{spotMetrics.plays}</strong> lượt
                    </span>
                    {spotMetrics.lastAcc > 0 && (
                      <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono">
                        Chính xác: <strong className="text-sky-600 dark:text-sky-300">{spotMetrics.lastAcc}%</strong>
                      </span>
                    )}
                    {spotlightGame.sourceLabel && (
                      <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500 text-[11px]">
                        {spotlightGame.sourceLabel}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-200/70 dark:border-slate-800">
                  <button
                    type="button"
                    onClick={() => launchGame(spotlightGame)}
                    className={`inline-flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-extrabold shadow-md transition ${spotlightGame.ctaStyle}`}
                  >
                    <Play className="w-4 h-4 fill-current" />
                    {spotMetrics.plays > 0 ? 'TIẾP TỤC CHƠI' : 'CHƠI NGAY'}
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* Recently Played / Continue Playing Shelf */}
          {recentGames.length > 0 && (
            <section className="space-y-3">
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Tiếp tục chơi / Đã lưu gần đây
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
                {recentGames.slice(0, 3).map((item) => {
                  const m = getGameMetrics(item.id);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => launchGame(item)}
                      className="surface-paper flex items-center gap-3 p-2.5 rounded-xl border border-slate-200/80 dark:border-slate-800 hover:border-indigo-400 text-left transition"
                    >
                      <CoverImage
                        src={item.art}
                        alt={item.title}
                        gameId={item.id}
                        className="w-12 h-16 rounded-lg object-cover shrink-0 bg-slate-950"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-extrabold truncate">{item.title}</div>
                        <div className="text-[11px] font-mono text-amber-600 dark:text-amber-300 mt-0.5">
                          Best: {m.best} • {m.plays} lượt
                        </div>
                      </div>
                      <Play className="w-4 h-4 text-indigo-500 shrink-0 mr-1" />
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {/* Steam 2:3 Vertical Game Cover Shelf */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Thư viện trò chơi ({visibleCatalog.length})
              </h3>
              {loading && <span className="text-xs text-slate-400">Đang đồng bộ...</span>}
            </div>

            {visibleCatalog.length === 0 ? (
              <div className="surface-paper p-8 rounded-2xl border border-slate-200/80 dark:border-slate-800 text-center space-y-2">
                <p className="text-sm text-slate-500">Không có tựa game nào khớp bộ lọc hiện tại.</p>
                <button
                  type="button"
                  onClick={() => {
                    setCategory('ALL');
                    setAgeFilter('ALL');
                    setSkillFilter('ALL');
                    setCefr('ALL');
                    setSearchQuery('');
                  }}
                  className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-bold"
                >
                  Xóa bộ lọc
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-4">
                {visibleCatalog.map((card) => {
                  const m = getGameMetrics(card.id);
                  const selected = spotlightGame.id === card.id;
                  return (
                    <article
                      key={card.id}
                      onClick={() => setSpotlightId(card.id)}
                      className={`group surface-paper rounded-2xl overflow-hidden border transition-all duration-200 cursor-pointer flex flex-col hover:-translate-y-1 hover:shadow-xl ${
                        selected
                          ? 'border-indigo-500 ring-2 ring-indigo-500/35'
                          : 'border-slate-200/80 dark:border-slate-800'
                      }`}
                    >
                      <div className="relative aspect-[2/3] w-full overflow-hidden bg-slate-950">
                        <CoverImage
                          src={card.art}
                          alt={card.title}
                          gameId={card.id}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                        />
                        <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-slate-950/95 via-slate-950/45 to-transparent" />
                        <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full bg-slate-950/80 text-[10px] font-bold text-sky-300">
                          {card.categoryLabel}
                        </span>
                        {card.badgeSvg && (
                          <img
                            src={card.badgeSvg}
                            alt=""
                            className="absolute top-2 right-2 h-7 w-7 rounded-lg shadow-md ring-1 ring-white/40"
                          />
                        )}
                        <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-black/75 text-[10px] font-mono text-slate-200">
                          {card.cefrLabel}
                        </span>
                        {card.isLegacyPrototype && (
                          <span className="absolute top-2 right-2 px-1.5 py-0.5 rounded bg-amber-600/90 text-[9px] font-extrabold text-white">
                            ARCHIVED
                          </span>
                        )}
                      </div>

                      <div className="p-3 flex-1 flex flex-col justify-between gap-2.5">
                        <div>
                          <h4 className="text-xs sm:text-sm font-extrabold leading-snug line-clamp-1">
                            {card.title}
                          </h4>
                          <p className="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-1 mt-0.5">
                            {card.ageLabel}
                          </p>
                        </div>

                        <div className="flex items-center justify-between text-[10px] font-mono text-slate-500 dark:text-slate-400">
                          <span>Best: {m.best}</span>
                          <span>{m.plays} lượt</span>
                        </div>

                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            launchGame(card);
                          }}
                          className={`w-full py-2 rounded-xl text-xs font-extrabold transition ${card.ctaStyle}`}
                        >
                          CHƠI NGAY →
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {/* Personal Game Achievements */}
          <section className="space-y-3 pt-2 border-t border-slate-200/70 dark:border-slate-800">
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
              <Award className="w-4 h-4 text-amber-500" />
              Thành tựu cá nhân ({achievements.filter((a) => a.unlocked).length}/{achievements.length})
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
              {achievements.map((ach) => (
                <div
                  key={ach.id}
                  className={`p-3 rounded-xl border flex items-start gap-2.5 ${
                    ach.unlocked
                      ? 'surface-paper border-emerald-400/50'
                      : 'bg-white/40 dark:bg-slate-900/40 border-slate-200/60 dark:border-slate-800 opacity-70'
                  }`}
                >
                  <div
                    className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                      ach.unlocked
                        ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300'
                        : 'bg-slate-200 dark:bg-slate-800 text-slate-400'
                    }`}
                  >
                    <Trophy className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-extrabold truncate">{ach.title}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 leading-snug">{ach.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

export default GameWorldPage;
