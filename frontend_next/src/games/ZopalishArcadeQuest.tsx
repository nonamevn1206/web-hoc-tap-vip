import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Headphones,
  Keyboard,
  Layers,
  Loader2,
  Plus,
  Puzzle,
  RotateCcw,
  Sparkles,
  Trophy,
  Volume2,
  Zap,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { zopaBus, type ZopaExpressionState } from '../lib/zopaBus';
const ZopaMascot3D = React.lazy(() => import('../components/ZopaMascot3D'));
import type { PreferredAccent } from '../types';
import { playGameSfx } from './WordOdysseyCanvas';
import './zopalishArcade.css';

export type ArcadeGameMode =
  | 'arcade_memory'
  | 'arcade_sentence'
  | 'arcade_spelling'
  | 'arcade_listening';

interface ArcadeQuestProps {
  initialMode: ArcadeGameMode;
  cefr: string;
  accent: PreferredAccent;
  sfxEnabled: boolean;
  reducedMotion: boolean;
  onBackToHub: () => void;
  onStatsUpdated: () => void;
}

interface ArcadeVocabItem {
  id?: number | string;
  word: string;
  meaning_vi: string;
  ipa?: string;
  cefr?: string;
  example?: string;
}

interface ArcadeSentenceItem {
  id?: number | string;
  sentence_en: string;
  meaning_vi: string;
  tokens: string[];
  answer_tokens: string[];
  cefr?: string;
}

interface MemoryCardItem {
  uid: string;
  pairKey: string;
  word: string;
  label: string;
  kind: 'en' | 'vi';
  ipa?: string;
}

interface WalletState {
  stars: number;
  gems: number;
  shields: number;
  rounds_won: number;
}

const FALLBACK_WORDS: ArcadeVocabItem[] = [
  { id: 'f1', word: 'apple', meaning_vi: 'quả táo', ipa: '/ˈæp.əl/', cefr: 'A1' },
  { id: 'f2', word: 'river', meaning_vi: 'dòng sông', ipa: '/ˈrɪv.ər/', cefr: 'A1' },
  { id: 'f3', word: 'cloud', meaning_vi: 'đám mây', ipa: '/klaʊd/', cefr: 'A1' },
  { id: 'f4', word: 'garden', meaning_vi: 'khu vườn', ipa: '/ˈɡɑː.dən/', cefr: 'A1' },
  { id: 'f5', word: 'rabbit', meaning_vi: 'con thỏ', ipa: '/ˈræb.ɪt/', cefr: 'A1' },
  { id: 'f6', word: 'window', meaning_vi: 'cửa sổ', ipa: '/ˈwɪn.dəʊ/', cefr: 'A1' },
  { id: 'f7', word: 'pencil', meaning_vi: 'bút chì', ipa: '/ˈpen.səl/', cefr: 'A1' },
  { id: 'f8', word: 'train', meaning_vi: 'tàu hỏa', ipa: '/treɪn/', cefr: 'A1' },
  { id: 'f9', word: 'flower', meaning_vi: 'bông hoa', ipa: '/ˈflaʊ.ər/', cefr: 'A1' },
  { id: 'f10', word: 'bread', meaning_vi: 'bánh mì', ipa: '/bred/', cefr: 'A1' },
  { id: 'f11', word: 'moon', meaning_vi: 'mặt trăng', ipa: '/muːn/', cefr: 'A1' },
  { id: 'f12', word: 'bird', meaning_vi: 'con chim', ipa: '/bɜːd/', cefr: 'A1' },
];

const FALLBACK_SENTENCES: ArcadeSentenceItem[] = [
  {
    id: 'fs1',
    sentence_en: 'She reads a book in the sunlit library.',
    meaning_vi: 'Cô ấy đọc sách trong thư viện ngập nắng.',
    answer_tokens: ['She', 'reads', 'a', 'book', 'in', 'the', 'sunlit', 'library.'],
    tokens: ['book', 'She', 'sunlit', 'in', 'reads', 'the', 'a', 'library.'],
    cefr: 'A2',
  },
  {
    id: 'fs2',
    sentence_en: 'Dolphins swim together across the calm ocean.',
    meaning_vi: 'Những chú cá heo bơi cùng nhau qua đại dương yên bình.',
    answer_tokens: ['Dolphins', 'swim', 'together', 'across', 'the', 'calm', 'ocean.'],
    tokens: ['ocean.', 'Dolphins', 'the', 'swim', 'across', 'calm', 'together'],
    cefr: 'A2',
  },
  {
    id: 'fs3',
    sentence_en: 'They practice English every morning before breakfast.',
    meaning_vi: 'Họ luyện tiếng Anh mỗi sáng trước bữa sáng.',
    answer_tokens: ['They', 'practice', 'English', 'every', 'morning', 'before', 'breakfast.'],
    tokens: ['morning', 'They', 'breakfast.', 'English', 'practice', 'before', 'every'],
    cefr: 'A2',
  },
  {
    id: 'fs4',
    sentence_en: 'Learning new words makes every story clearer.',
    meaning_vi: 'Học từ mới giúp mỗi câu chuyện trở nên rõ ràng hơn.',
    answer_tokens: ['Learning', 'new', 'words', 'makes', 'every', 'story', 'clearer.'],
    tokens: ['story', 'Learning', 'clearer.', 'words', 'new', 'every', 'makes'],
    cefr: 'B1',
  },
];

function shuffleArray<T>(items: T[]): T[] {
  const arr = [...items];
  for (let i = arr.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

const MODE_TABS: Array<{
  id: ArcadeGameMode;
  label: string;
  shortDesc: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: 'arcade_memory', label: 'Memory Match', shortDesc: 'Ghép cặp thẻ 3D Anh–Việt', icon: Layers },
  { id: 'arcade_sentence', label: 'Sentence Builder', shortDesc: 'Xếp thẻ thành câu chuẩn', icon: Puzzle },
  { id: 'arcade_spelling', label: 'Spelling Quest', shortDesc: 'Rèn chính tả & phát âm', icon: Keyboard },
  { id: 'arcade_listening', label: 'Listening Lab', shortDesc: 'Nghe chuẩn & bắt đúng từ', icon: Headphones },
];

export const ZopalishArcadeQuest: React.FC<ArcadeQuestProps> = ({
  initialMode,
  cefr,
  accent,
  sfxEnabled,
  reducedMotion,
  onBackToHub,
  onStatsUpdated,
}) => {
  const [mode, setMode] = useState<ArcadeGameMode>(initialMode);
  const [loading, setLoading] = useState<boolean>(true);
  const [score, setScore] = useState<number>(0);
  const [combo, setCombo] = useState<number>(0);
  const [maxCombo, setMaxCombo] = useState<number>(0);
  const [correctCount, setCorrectCount] = useState<number>(0);
  const [totalAttempts, setTotalAttempts] = useState<number>(0);
  const [roundIdx, setRoundIdx] = useState<number>(0);
  const [feedback, setFeedback] = useState<{ tone: 'ok' | 'bad' | 'info'; text: string }>({
    tone: 'info',
    text: 'Chọn thẻ hoặc đáp án đúng để nhận XP, Sao và Đá quý!',
  });
  const [zopaMood, setZopaMood] = useState<ZopaExpressionState>('curious');
  const [wallet, setWallet] = useState<WalletState>({ stars: 0, gems: 0, shields: 1, rounds_won: 0 });
  const [rewardBanner, setRewardBanner] = useState<{
    xpEarned: number;
    bestScore: number;
    isNewRecord: boolean;
    level?: number;
    totalXp?: number;
  } | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [addedSrs, setAddedSrs] = useState<Record<string, boolean>>({});
  const startTimeRef = useRef<number>(Date.now());
  const sfxCtxRef = useRef<AudioContext | null>(null);

  const emitSfx = useCallback(
    (kind: 'key' | 'hit' | 'combo' | 'miss' | 'victory') => {
      playGameSfx(sfxEnabled, kind, sfxCtxRef);
    },
    [sfxEnabled]
  );

  // Mode datasets
  const [vocabItems, setVocabItems] = useState<ArcadeVocabItem[]>(FALLBACK_WORDS);
  const [sentenceItems, setSentenceItems] = useState<ArcadeSentenceItem[]>(FALLBACK_SENTENCES);

  // Memory state (4 pairs = 8 cards per wave)
  const [memoryCards, setMemoryCards] = useState<MemoryCardItem[]>([]);
  const [flippedUids, setFlippedUids] = useState<string[]>([]);
  const [matchedPairs, setMatchedPairs] = useState<string[]>([]);
  const [memoryLock, setMemoryLock] = useState<boolean>(false);
  const [shakeUid, setShakeUid] = useState<string | null>(null);

  // Sentence Builder state
  const [selectedWordIndices, setSelectedWordIndices] = useState<number[]>([]);
  const [sentenceShake, setSentenceShake] = useState<boolean>(false);

  // Spelling Quest state
  const [letterPool, setLetterPool] = useState<string[]>([]);
  const [chosenLetterIndices, setChosenLetterIndices] = useState<number[]>([]);
  const [spellingInput, setSpellingInput] = useState<string>('');
  const [spellingShake, setSpellingShake] = useState<boolean>(false);

  // Listening Lab state
  const [listeningChoices, setListeningChoices] = useState<ArcadeVocabItem[]>([]);
  const [listeningLocked, setListeningLocked] = useState<boolean>(false);
  const [roundFinished, setRoundFinished] = useState<boolean>(false);
  const roundAttemptIdRef = useRef<string>(`arc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`);

  const loadWalletAndRound = useCallback(
    async (targetMode: ArcadeGameMode) => {
      roundAttemptIdRef.current = `arc_${targetMode}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
      setLoading(true);
      setRoundFinished(false);
      setRewardBanner(null);
      startTimeRef.current = Date.now();
      setScore(0);
      setCombo(0);
      setMaxCombo(0);
      setCorrectCount(0);
      setTotalAttempts(0);
      setRoundIdx(0);
      setZopaMood(targetMode === 'arcade_listening' ? 'listening' : 'curious');

      try {
        const [roundRes, saveRes] = await Promise.all([
          apiGet<{ items?: any[] }>(
            `/api/games/round?mode=${encodeURIComponent(targetMode)}&cefr=${encodeURIComponent(cefr)}&count=8`
          ).catch(() => null),
          apiGet<{ found?: boolean; state?: Partial<WalletState> }>(
            `/api/games/save/zopalish_arcade_wallet`
          ).catch(() => null),
        ]);

        if (saveRes?.found && saveRes.state) {
          setWallet({
            stars: Number(saveRes.state.stars || 0),
            gems: Number(saveRes.state.gems || 0),
            shields: Math.max(1, Number(saveRes.state.shields || 1)),
            rounds_won: Number(saveRes.state.rounds_won || 0),
          });
        }

        const rawItems = Array.isArray(roundRes?.items) ? roundRes.items : [];
        if (targetMode === 'arcade_sentence') {
          const parsed: ArcadeSentenceItem[] = rawItems
            .filter((it) => typeof it?.sentence_en === 'string' && Array.isArray(it?.answer_tokens))
            .slice(0, 6);
          setSentenceItems(parsed.length >= 2 ? parsed : FALLBACK_SENTENCES);
        } else {
          const parsedWords: ArcadeVocabItem[] = rawItems
            .map((it) => ({
              id: it?.id,
              word: String(it?.word || it?.audio_word || it?.answer || '').trim(),
              meaning_vi: String(it?.meaning_vi || it?.answer || '').trim(),
              ipa: String(it?.ipa || '').trim(),
              cefr: String(it?.cefr || 'A1').trim(),
              example: String(it?.example || it?.hint_sentence || '').trim(),
            }))
            .filter((w) => w.word && w.meaning_vi && w.word.toLowerCase() !== w.meaning_vi.toLowerCase());
          setVocabItems(parsedWords.length >= 4 ? parsedWords : FALLBACK_WORDS);
        }
      } finally {
        setLoading(false);
      }
    },
    [cefr]
  );

  useEffect(() => {
    void loadWalletAndRound(mode);
    return () => zopaAudio.stopAll();
  }, [loadWalletAndRound, mode]);

  // Setup step when roundIdx or dataset changes
  useEffect(() => {
    if (loading) return;
    if (mode === 'arcade_memory') {
      const pairPool = shuffleArray(vocabItems).slice(0, 4);
      const cards: MemoryCardItem[] = shuffleArray(
        pairPool.flatMap((item, idx) => [
          {
            uid: `en_${idx}_${item.word}`,
            pairKey: item.word.toLowerCase(),
            word: item.word,
            label: item.word,
            kind: 'en' as const,
            ipa: item.ipa,
          },
          {
            uid: `vi_${idx}_${item.word}`,
            pairKey: item.word.toLowerCase(),
            word: item.word,
            label: item.meaning_vi,
            kind: 'vi' as const,
          },
        ])
      );
      setMemoryCards(cards);
      setFlippedUids([]);
      setMatchedPairs([]);
      setMemoryLock(false);
      setFeedback({ tone: 'info', text: 'Lật từng cặp thẻ Tiếng Anh & Tiếng Việt khớp nghĩa!' });
    } else if (mode === 'arcade_sentence') {
      const cur = sentenceItems[roundIdx % sentenceItems.length];
      setSelectedWordIndices([]);
      setSentenceShake(false);
      setFeedback({
        tone: 'info',
        text: cur?.meaning_vi
          ? `Nghĩa cần ghép: "${cur.meaning_vi}"`
          : 'Sắp xếp các thẻ từ thành câu tiếng Anh hoàn chỉnh.',
      });
    } else if (mode === 'arcade_spelling') {
      const target = vocabItems[roundIdx % vocabItems.length] || FALLBACK_WORDS[0];
      const chars = target.word.replace(/\s+/g, '').split('');
      setLetterPool(shuffleArray(chars));
      setChosenLetterIndices([]);
      setSpellingInput('');
      setSpellingShake(false);
      setFeedback({
        tone: 'info',
        text: `Nghĩa: "${target.meaning_vi}"${target.ipa ? ` · IPA: ${target.ipa}` : ''}`,
      });
    } else if (mode === 'arcade_listening') {
      const target = vocabItems[roundIdx % vocabItems.length] || FALLBACK_WORDS[0];
      const distractors = shuffleArray(
        vocabItems.filter((w) => w.word.toLowerCase() !== target.word.toLowerCase())
      ).slice(0, 3);
      setListeningChoices(shuffleArray([target, ...distractors]));
      setListeningLocked(false);
      setFeedback({ tone: 'info', text: 'Nhấn Nghe phát âm và chọn từ vựng chính xác!' });
    }
  }, [loading, mode, roundIdx, sentenceItems, vocabItems]);

  const speakWordSafe = (word: string, rate = 1.0) => {
    void zopaAudio.playWord(word, accent, rate).catch(() => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(word);
        u.lang = accent === 'US' ? 'en-US' : 'en-GB';
        u.rate = rate;
        window.speechSynthesis.speak(u);
      }
    });
  };

  const persistCompletion = async (finalScore: number, finalCorrect: number, finalTotal: number, bestCombo: number) => {
    if (submitting || roundFinished) return;
    setRoundFinished(true);
    setSubmitting(true);
    setZopaMood('celebrating');
    emitSfx('victory');

    const earnedStars = 1 + (bestCombo >= 3 ? 1 : 0);
    const earnedGems = Math.max(1, Math.floor(finalCorrect / 2));
    const nextWallet: WalletState = {
      stars: wallet.stars + earnedStars,
      gems: wallet.gems + earnedGems,
      shields: wallet.shields + (bestCombo >= 4 ? 1 : 0),
      rounds_won: wallet.rounds_won + 1,
    };
    setWallet(nextWallet);

    const durSec = Math.max(8, Math.round((Date.now() - startTimeRef.current) / 1000));
    try {
      const [res] = await Promise.all([
        apiPost<{
          ok?: boolean;
          xp_earned?: number;
          best_score?: number;
          is_new_record?: boolean;
          profile?: { level?: number; xp?: number };
        }>('/api/games/complete', {
          mode,
          score: finalScore,
          correct: Math.max(1, finalCorrect),
          total: Math.max(1, finalTotal),
          max_combo: bestCombo,
          cefr,
          duration_sec: durSec,
          attempt_id: roundAttemptIdRef.current,
        }),
        apiPut('/api/games/save/zopalish_arcade_wallet', {
          high_score: nextWallet.stars + nextWallet.gems * 2,
          state: nextWallet,
        }).catch(() => null),
        apiPut(`/api/games/save/${mode}`, {
          high_score: finalScore,
          state: { last_score: finalScore, stars: nextWallet.stars, gems: nextWallet.gems },
        }).catch(() => null),
      ]);
      setRewardBanner({
        xpEarned: Number(res?.xp_earned || 25),
        bestScore: Number(res?.best_score || finalScore),
        isNewRecord: Boolean(res?.is_new_record),
        level: res?.profile?.level,
        totalXp: res?.profile?.xp,
      });
      zopaBus.emitEvent('celebrating', { mode, score: finalScore });
      onStatsUpdated();
    } catch {
      setRewardBanner({
        xpEarned: 25,
        bestScore: finalScore,
        isNewRecord: true,
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveWordToSrs = async (item: ArcadeVocabItem) => {
    const k = item.word.toLowerCase();
    try {
      await apiPost('/api/srs/add', {
        word: item.word,
        vocab_id: typeof item.id === 'number' ? item.id : undefined,
      });
      setAddedSrs((prev) => ({ ...prev, [k]: true }));
      zopaBus.emitEvent('discovering', { word: item.word });
    } catch {
      // ignore duplicate or network issue gracefully
    }
  };

  /* ---- Handlers per Arcade Mode ---- */
  const handleMemoryCardClick = (card: MemoryCardItem) => {
    if (memoryLock || roundFinished) return;
    if (matchedPairs.includes(card.pairKey) || flippedUids.includes(card.uid)) return;
    emitSfx('key');

    const nextFlipped = [...flippedUids, card.uid];
    setFlippedUids(nextFlipped);

    if (nextFlipped.length < 2) return;

    const firstCard = memoryCards.find((c) => c.uid === nextFlipped[0]);
    if (!firstCard) return;

    const nextTotal = totalAttempts + 1;
    setTotalAttempts(nextTotal);

    if (firstCard.pairKey === card.pairKey) {
      const nextCombo = combo + 1;
      const nextMax = Math.max(maxCombo, nextCombo);
      const pts = 25 + nextCombo * 5;
      const nextScore = score + pts;
      const nextCorrect = correctCount + 1;
      const nextMatched = [...matchedPairs, card.pairKey];

      setCombo(nextCombo);
      setMaxCombo(nextMax);
      setScore(nextScore);
      setCorrectCount(nextCorrect);
      setMatchedPairs(nextMatched);
      setFlippedUids([]);
      setZopaMood('happy');
      emitSfx(nextCombo >= 2 ? 'combo' : 'hit');
      speakWordSafe(card.word, 1.0);
      setFeedback({ tone: 'ok', text: `Khớp chuẩn "${card.word}"! +${pts} điểm (Combo x${nextCombo})` });

      if (nextMatched.length === 4) {
        void persistCompletion(nextScore, nextCorrect, nextTotal, nextMax);
      }
    } else {
      setMemoryLock(true);
      setCombo(0);
      setShakeUid(card.uid);
      setZopaMood('encouraging');
      emitSfx('miss');
      setFeedback({ tone: 'bad', text: 'Chưa khớp cặp! Ghi nhớ vị trí và thử tiếp nhé.' });
      window.setTimeout(() => {
        setFlippedUids([]);
        setShakeUid(null);
        setMemoryLock(false);
        setZopaMood('curious');
      }, 720);
    }
  };

  const activeSentence = sentenceItems[roundIdx % sentenceItems.length] || FALLBACK_SENTENCES[0];
  const handleSentenceTileClick = (poolIndex: number) => {
    if (roundFinished || selectedWordIndices.includes(poolIndex)) return;
    emitSfx('key');
    const nextSel = [...selectedWordIndices, poolIndex];
    setSelectedWordIndices(nextSel);

    if (nextSel.length === activeSentence.answer_tokens.length) {
      const built = nextSel.map((i) => activeSentence.tokens[i]).join(' ').trim();
      const target = activeSentence.answer_tokens.join(' ').trim();
      const nextTotal = totalAttempts + 1;
      setTotalAttempts(nextTotal);
      if (built.toLowerCase() === target.toLowerCase()) {
        const nextCombo = combo + 1;
        const nextMax = Math.max(maxCombo, nextCombo);
        const pts = 30 + nextCombo * 6;
        const nextScore = score + pts;
        const nextCorrect = correctCount + 1;
        setCombo(nextCombo);
        setMaxCombo(nextMax);
        setScore(nextScore);
        setCorrectCount(nextCorrect);
        setZopaMood('happy');
        emitSfx('hit');
        speakWordSafe(activeSentence.sentence_en, 0.95);
        setFeedback({ tone: 'ok', text: `Xuất sắc! "${activeSentence.sentence_en}" (+${pts} điểm)` });

        if (nextCorrect >= 4) {
          void persistCompletion(nextScore, nextCorrect, nextTotal, nextMax);
        } else {
          window.setTimeout(() => setRoundIdx((r) => r + 1), 950);
        }
      } else {
        setCombo(0);
        setSentenceShake(true);
        setZopaMood('encouraging');
        emitSfx('miss');
        setFeedback({ tone: 'bad', text: 'Thứ tự từ chưa chuẩn — nhấn lại hoặc Xoá để xếp tiếp!' });
        window.setTimeout(() => {
          setSelectedWordIndices([]);
          setSentenceShake(false);
        }, 550);
      }
    }
  };

  const activeSpellingWord = vocabItems[roundIdx % vocabItems.length] || FALLBACK_WORDS[0];
  const verifySpellingAnswer = (attempt: string) => {
    const cleanTarget = activeSpellingWord.word.replace(/\s+/g, '').toLowerCase();
    const cleanAttempt = attempt.replace(/\s+/g, '').toLowerCase();
    if (!cleanAttempt) return;
    const nextTotal = totalAttempts + 1;
    setTotalAttempts(nextTotal);

    if (cleanAttempt === cleanTarget) {
      const nextCombo = combo + 1;
      const nextMax = Math.max(maxCombo, nextCombo);
      const pts = 30 + nextCombo * 5;
      const nextScore = score + pts;
      const nextCorrect = correctCount + 1;
      setCombo(nextCombo);
      setMaxCombo(nextMax);
      setScore(nextScore);
      setCorrectCount(nextCorrect);
      setZopaMood('happy');
      emitSfx('hit');
      speakWordSafe(activeSpellingWord.word, 1.0);
      setFeedback({ tone: 'ok', text: `Chính xác "${activeSpellingWord.word}"! +${pts} điểm` });

      if (nextCorrect >= 4) {
        void persistCompletion(nextScore, nextCorrect, nextTotal, nextMax);
      } else {
        window.setTimeout(() => setRoundIdx((r) => r + 1), 800);
      }
    } else {
      setCombo(0);
      setSpellingShake(true);
      setZopaMood('encouraging');
      emitSfx('miss');
      setFeedback({ tone: 'bad', text: `Chưa đúng chính tả! Gợi ý chữ đầu: "${activeSpellingWord.word.slice(0, 2)}..."` });
      window.setTimeout(() => {
        setChosenLetterIndices([]);
        setSpellingInput('');
        setSpellingShake(false);
      }, 650);
    }
  };

  const handleSpellingTileClick = (idx: number) => {
    if (roundFinished || chosenLetterIndices.includes(idx)) return;
    emitSfx('key');
    const next = [...chosenLetterIndices, idx];
    setChosenLetterIndices(next);
    const formed = next.map((i) => letterPool[i]).join('');
    setSpellingInput(formed);
    if (next.length === letterPool.length) {
      verifySpellingAnswer(formed);
    }
  };

  const activeListeningWord = vocabItems[roundIdx % vocabItems.length] || FALLBACK_WORDS[0];
  const handleListeningChoice = (picked: ArcadeVocabItem) => {
    if (listeningLocked || roundFinished) return;
    const nextTotal = totalAttempts + 1;
    setTotalAttempts(nextTotal);

    if (picked.word.toLowerCase() === activeListeningWord.word.toLowerCase()) {
      setListeningLocked(true);
      const nextCombo = combo + 1;
      const nextMax = Math.max(maxCombo, nextCombo);
      const pts = 25 + nextCombo * 5;
      const nextScore = score + pts;
      const nextCorrect = correctCount + 1;
      setCombo(nextCombo);
      setMaxCombo(nextMax);
      setScore(nextScore);
      setCorrectCount(nextCorrect);
      setZopaMood('happy');
      emitSfx('hit');
      setFeedback({
        tone: 'ok',
        text: `Chuẩn xác "${activeListeningWord.word}" (${activeListeningWord.meaning_vi})! +${pts} điểm`,
      });
      if (nextCorrect >= 5) {
        void persistCompletion(nextScore, nextCorrect, nextTotal, nextMax);
      } else {
        window.setTimeout(() => setRoundIdx((r) => r + 1), 750);
      }
    } else {
      setCombo(0);
      setZopaMood('encouraging');
      emitSfx('miss');
      setFeedback({ tone: 'bad', text: 'Nghe kỹ lại phát âm và chọn lại từ đúng nhé!' });
    }
  };

  const srsReviewWords = useMemo(() => {
    if (mode === 'arcade_sentence') {
      const tokens = sentenceItems.slice(0, 4).flatMap((s) =>
        s.answer_tokens
          .map((t) => t.replace(/[^A-Za-z]/g, ''))
          .filter((t) => t.length >= 5)
      );
      const unique = Array.from(new Set(tokens.map((w) => w.toLowerCase()))).slice(0, 4);
      return unique.map((w) => ({ word: w, meaning_vi: 'Từ trong câu đã ghép' }));
    }
    return vocabItems.slice(0, 4);
  }, [mode, sentenceItems, vocabItems]);

  return (
    <section
      data-testid="zopalish-arcade-stage"
      className="z-arcade-stage overflow-hidden border border-white/15 p-4 sm:p-6 space-y-5"
    >
      {/* Top Arcade Header + Drive Collectibles HUD */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/20"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Thư viện</span>
          </button>
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[0.2em] text-teal-300">
              ZOPALISH LEARNING ARCADE · TURSO SYNCED
            </p>
            <h2 className="text-lg sm:text-xl font-black text-white">
              {MODE_TABS.find((t) => t.id === mode)?.label} · CEFR {cefr}
            </h2>
          </div>
        </div>

        {/* Verified Drive Collectible Badges + Live Score */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300/35 bg-amber-500/15 px-3 py-1 text-xs font-extrabold text-amber-200">
            <img src="/assets/arcade/star.svg" alt="Sao" className="h-4 w-4 rounded z-float" />
            <span>{wallet.stars} Sao</span>
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-300/35 bg-teal-500/15 px-3 py-1 text-xs font-extrabold text-teal-200">
            <img src="/assets/arcade/gem.svg" alt="Đá quý" className="h-4 w-4 rounded" />
            <span>{wallet.gems} Gem</span>
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-300/35 bg-indigo-500/20 px-3 py-1 text-xs font-extrabold text-indigo-200">
            <img src="/assets/arcade/shield.svg" alt="Khiên chuỗi" className="h-4 w-4 rounded" />
            <span>{wallet.shields} Khiên</span>
          </span>
          <span
            data-testid="arcade-live-score"
            className="inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-amber-400 to-orange-400 px-3.5 py-1 text-xs font-black text-slate-950 shadow-md"
          >
            <Zap className="h-3.5 w-3.5" />
            <span>{score} điểm · Combo x{combo}</span>
          </span>
        </div>
      </div>

      {/* 4-Mode Switcher Pills */}
      <nav aria-label="4 chế độ Zopalish Arcade" className="grid grid-cols-2 lg:grid-cols-4 gap-2">
        {MODE_TABS.map((t) => {
          const Icon = t.icon;
          const active = mode === t.id;
          return (
            <button
              key={t.id}
              type="button"
              data-testid={`arcade-tab-${t.id}`}
              onClick={() => setMode(t.id)}
              className={`z-lift flex items-center gap-2.5 rounded-2xl border px-3 py-2.5 text-left transition ${
                active
                  ? 'border-teal-300/80 bg-gradient-to-r from-teal-400/25 via-indigo-500/25 to-violet-500/25 text-white z-glow'
                  : 'border-white/10 bg-white/5 text-slate-300 hover:bg-white/10 hover:text-white'
              }`}
            >
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                  active ? 'bg-teal-400 text-slate-950' : 'bg-white/10 text-teal-300'
                }`}
              >
                <Icon className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <div className="truncate text-xs font-extrabold">{t.label}</div>
                <div className="truncate text-[10px] opacity-75">{t.shortDesc}</div>
              </div>
            </button>
          );
        })}
      </nav>

      {/* Main Arena + Interactive Zopa Character */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-9 space-y-4">
          {loading ? (
            <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-white/10 bg-slate-900/50 py-16">
              <Loader2 className="h-7 w-7 animate-spin text-teal-300" />
              <p className="text-xs font-semibold text-slate-300">Đang tải dữ liệu học tập từ Zopalish...</p>
            </div>
          ) : roundFinished ? (
            /* Animated Reward & Turso Persistence Completion Panel */
            <div
              data-testid="arcade-reward-panel"
              className="z-enter rounded-3xl border border-teal-300/40 bg-gradient-to-br from-emerald-950/70 via-slate-900/90 to-indigo-950/80 p-6 space-y-5 shadow-2xl"
            >
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <img
                    src="/assets/arcade/star.svg"
                    alt="Chiến thắng"
                    className={`h-14 w-14 rounded-2xl ${reducedMotion ? '' : 'z-reward-pulse'}`}
                  />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-xl font-black text-white">Hoàn thành chặng Arcade!</h3>
                      {rewardBanner?.isNewRecord && (
                        <span className="rounded-full bg-amber-400 px-2.5 py-0.5 text-[11px] font-black text-slate-950">
                          KỶ LỤC MỚI!
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-teal-200">
                      Điểm: <strong>{score}</strong> · Chính xác: <strong>{correctCount}/{Math.max(1, totalAttempts)}</strong> · Max Combo: <strong>x{maxCombo}</strong>
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <div className="rounded-2xl border border-amber-300/35 bg-amber-500/20 px-4 py-2 text-center">
                    <div className="text-[10px] font-bold uppercase text-amber-200">Thưởng XP</div>
                    <div className="text-lg font-black text-amber-300">+{rewardBanner?.xpEarned ?? 25} XP</div>
                  </div>
                  {rewardBanner?.level && (
                    <div className="rounded-2xl border border-indigo-300/35 bg-indigo-500/20 px-4 py-2 text-center">
                      <div className="text-[10px] font-bold uppercase text-indigo-200">Level {rewardBanner.level}</div>
                      <div className="text-lg font-black text-white">{rewardBanner.totalXp ?? 0} XP</div>
                    </div>
                  )}
                </div>
              </div>

              {/* Save Played Words to SRS Directly */}
              {srsReviewWords.length > 0 && (
                <div className="rounded-2xl border border-white/10 bg-white/5 p-4 space-y-2.5">
                  <div className="flex items-center gap-2 text-xs font-extrabold text-teal-200">
                    <BookOpen className="h-4 w-4" />
                    <span>Lưu nhanh từ trong lượt chơi vào bộ thẻ SRS:</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {srsReviewWords.map((w) => {
                      const saved = Boolean(addedSrs[w.word.toLowerCase()]);
                      return (
                        <button
                          key={w.word}
                          type="button"
                          data-testid={`arcade-add-srs-${w.word.toLowerCase()}`}
                          onClick={() => void handleSaveWordToSrs(w)}
                          className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                            saved
                              ? 'bg-emerald-500/25 text-emerald-200 border border-emerald-400/40'
                              : 'bg-indigo-600 text-white hover:bg-indigo-500'
                          }`}
                        >
                          {saved ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
                          <span>{w.word}</span>
                          {w.meaning_vi && <span className="opacity-80">({w.meaning_vi})</span>}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  data-testid="arcade-play-again-btn"
                  onClick={() => void loadWalletAndRound(mode)}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-teal-400 to-cyan-400 px-5 py-2.5 text-xs font-black text-slate-950 shadow-lg hover:brightness-110"
                >
                  <RotateCcw className="h-4 w-4" />
                  <span>Chơi chặng mới</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const idx = MODE_TABS.findIndex((t) => t.id === mode);
                    const next = MODE_TABS[(idx + 1) % MODE_TABS.length];
                    setMode(next.id);
                  }}
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-xs font-bold text-white hover:bg-white/20"
                >
                  <Sparkles className="h-4 w-4 text-amber-300" />
                  <span>Chơi chế độ tiếp theo</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="rounded-3xl border border-white/15 bg-slate-900/55 p-4 sm:p-5 space-y-4 shadow-xl backdrop-blur-md">
              {/* MODE 1: MEMORY MATCH (3D Card Flip Grid) */}
              {mode === 'arcade_memory' && (
                <div className="space-y-4">
                  <div className="flex items-center justify-between text-xs font-bold text-slate-300">
                    <span>Đã ghép: {matchedPairs.length}/4 cặp</span>
                    <span className="text-teal-300">Bấm thẻ để lật 3D & nghe phát âm</span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {memoryCards.map((card) => {
                      const isMatched = matchedPairs.includes(card.pairKey);
                      const isFlipped = isMatched || flippedUids.includes(card.uid);
                      const isShaking = shakeUid === card.uid;
                      return (
                        <button
                          key={card.uid}
                          type="button"
                          data-testid={`arcade-memory-card-${card.uid}`}
                          onClick={() => handleMemoryCardClick(card)}
                          className={`z-card-3d-wrap h-28 sm:h-32 w-full rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-300 ${
                            isShaking ? 'z-shake' : ''
                          }`}
                        >
                          <div className={`z-card-3d-inner ${isFlipped ? 'is-flipped' : ''}`}>
                            {/* Front face (hidden value) */}
                            <div className="z-card-face z-lift flex flex-col items-center justify-center gap-1.5 rounded-2xl border border-white/20 bg-gradient-to-br from-slate-800 via-indigo-950/90 to-slate-900 shadow-lg">
                              <img src="/assets/arcade/gem.svg" alt="" className="h-7 w-7 opacity-90" />
                              <span className="text-[11px] font-extrabold tracking-widest text-teal-200/90">
                                ZOPA
                              </span>
                            </div>
                            {/* Back face (revealed word/meaning) */}
                            <div
                              className={`z-card-face z-card-face-back flex flex-col items-center justify-center rounded-2xl border p-2 text-center shadow-lg ${
                                isMatched
                                  ? 'border-emerald-300 bg-gradient-to-br from-emerald-600/80 to-teal-800/90 text-white z-pop'
                                  : card.kind === 'en'
                                    ? 'border-sky-300/70 bg-gradient-to-br from-sky-900/90 to-indigo-950 text-white'
                                    : 'border-amber-300/70 bg-gradient-to-br from-amber-900/80 to-slate-900 text-amber-100'
                              }`}
                            >
                              <span className="text-[10px] font-bold uppercase tracking-wider opacity-75">
                                {card.kind === 'en' ? 'English' : 'Tiếng Việt'}
                              </span>
                              <span className="mt-1 line-clamp-2 text-sm sm:text-base font-extrabold leading-snug">
                                {card.label}
                              </span>
                              {card.ipa && <span className="mt-0.5 font-mono text-[10px] text-sky-200">{card.ipa}</span>}
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* MODE 2: SENTENCE BUILDER */}
              {mode === 'arcade_sentence' && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold text-slate-300">
                    <span>Câu {correctCount + 1} / 4 · Gồm {activeSentence.answer_tokens.length} từ</span>
                    <button
                      type="button"
                      onClick={() => setSelectedWordIndices([])}
                      className="rounded-lg border border-white/20 bg-white/10 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-white/20"
                    >
                      Xoá lựa chọn
                    </button>
                  </div>

                  {/* Answer tray */}
                  <div
                    className={`min-h-[68px] flex flex-wrap items-center gap-2 rounded-2xl border border-teal-300/35 bg-slate-950/60 p-3 ${
                      sentenceShake ? 'z-shake' : ''
                    }`}
                  >
                    {selectedWordIndices.length === 0 ? (
                      <span className="text-xs italic text-slate-400">
                        Bấm lần lượt các thẻ từ bên dưới để ghép thành câu...
                      </span>
                    ) : (
                      selectedWordIndices.map((poolIdx, pos) => (
                        <button
                          key={`${poolIdx}_${pos}`}
                          type="button"
                          onClick={() =>
                            setSelectedWordIndices((prev) => prev.filter((_, idx) => idx !== pos))
                          }
                          className="z-pop rounded-xl bg-gradient-to-r from-teal-400 to-cyan-400 px-3 py-1.5 text-sm font-extrabold text-slate-950 shadow"
                        >
                          {activeSentence.tokens[poolIdx]}
                        </button>
                      ))
                    )}
                  </div>

                  {/* Word tile pool */}
                  <div className="flex flex-wrap gap-2">
                    {activeSentence.tokens.map((tok, i) => {
                      const used = selectedWordIndices.includes(i);
                      return (
                        <button
                          key={`${tok}_${i}`}
                          type="button"
                          disabled={used}
                          data-testid={`arcade-sentence-tile-${i}`}
                          onClick={() => handleSentenceTileClick(i)}
                          className={`z-lift rounded-xl border px-3.5 py-2 text-sm font-bold transition ${
                            used
                              ? 'border-white/5 bg-white/5 text-slate-600 opacity-40'
                              : 'border-white/20 bg-white/10 text-white hover:border-teal-300 hover:bg-indigo-600/40'
                          }`}
                        >
                          {tok}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* MODE 3: SPELLING QUEST */}
              {mode === 'arcade_spelling' && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-bold uppercase tracking-wider text-amber-300">
                        Từ {correctCount + 1} / 4 · CEFR {activeSpellingWord.cefr || cefr}
                      </span>
                      <h3 className="mt-0.5 text-xl font-black text-white">
                        {activeSpellingWord.meaning_vi}
                      </h3>
                      {activeSpellingWord.ipa && (
                        <p className="font-mono text-xs text-teal-200">{activeSpellingWord.ipa}</p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => speakWordSafe(activeSpellingWord.word, 0.9)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-500"
                    >
                      <Volume2 className="h-4 w-4" />
                      <span>Nghe gợi ý</span>
                    </button>
                  </div>

                  <div className={`flex flex-wrap gap-2 ${spellingShake ? 'z-shake' : ''}`}>
                    {letterPool.map((ch, idx) => {
                      const used = chosenLetterIndices.includes(idx);
                      return (
                        <button
                          key={`${ch}_${idx}`}
                          type="button"
                          disabled={used}
                          data-testid={`arcade-letter-tile-${idx}`}
                          onClick={() => handleSpellingTileClick(idx)}
                          className={`z-lift h-11 min-w-[42px] rounded-xl border text-base font-black uppercase transition ${
                            used
                              ? 'border-white/10 bg-white/5 text-slate-600 opacity-40'
                              : 'border-teal-300/45 bg-slate-800 text-teal-200 hover:bg-teal-500/25'
                          }`}
                        >
                          {ch}
                        </button>
                      );
                    })}
                  </div>

                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      verifySpellingAnswer(spellingInput);
                    }}
                    className="flex flex-wrap gap-2"
                  >
                    <input
                      type="text"
                      data-testid="arcade-spelling-input"
                      value={spellingInput}
                      onChange={(e) => setSpellingInput(e.target.value)}
                      placeholder="Hoặc gõ trực tiếp đáp án tại đây..."
                      className="min-w-[200px] flex-1 rounded-xl border border-white/20 bg-slate-950/70 px-3.5 py-2.5 text-sm font-bold text-white outline-none focus:border-teal-300"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        setChosenLetterIndices([]);
                        setSpellingInput('');
                      }}
                      className="rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs font-bold text-white"
                    >
                      Xoá
                    </button>
                    <button
                      type="submit"
                      data-testid="arcade-spelling-submit"
                      className="rounded-xl bg-gradient-to-r from-teal-400 to-cyan-400 px-4 py-2 text-xs font-black text-slate-950"
                    >
                      Kiểm tra
                    </button>
                  </form>
                </div>
              )}

              {/* MODE 4: LISTENING LAB */}
              {mode === 'arcade_listening' && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sky-300/25 bg-sky-950/40 p-4">
                    <div>
                      <span className="text-[11px] font-bold uppercase tracking-wider text-sky-300">
                        Câu nghe {correctCount + 1} / 5
                      </span>
                      <p className="mt-1 text-sm font-bold text-white">
                        Nghe âm chuẩn &amp; chọn từ tiếng Anh khớp nhất
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        data-testid="arcade-listen-play"
                        onClick={() => speakWordSafe(activeListeningWord.word, 1.0)}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-teal-400 to-cyan-400 px-4 py-2 text-xs font-black text-slate-950 shadow-lg"
                      >
                        <Volume2 className="h-4 w-4" />
                        <span>Nghe chuẩn ({accent})</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => speakWordSafe(activeListeningWord.word, 0.72)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs font-bold text-white hover:bg-white/20"
                      >
                        <span>0.7x Chậm</span>
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {listeningChoices.map((ch, i) => (
                      <button
                        key={`${ch.word}_${i}`}
                        type="button"
                        data-testid={`arcade-listening-choice-${i}`}
                        onClick={() => handleListeningChoice(ch)}
                        className="z-lift flex items-center justify-between rounded-2xl border border-white/20 bg-white/10 p-4 text-left hover:border-teal-300 hover:bg-indigo-600/35"
                      >
                        <div>
                          <div className="text-base font-extrabold text-white">{ch.word}</div>
                          {ch.ipa && <div className="font-mono text-[11px] text-sky-200">{ch.ipa}</div>}
                        </div>
                        <span className="rounded-lg bg-white/10 px-2 py-1 text-[10px] font-bold text-slate-300">
                          {ch.cefr || cefr}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Live Feedback Bar */}
              <div
                role="status"
                aria-live="polite"
                className={`rounded-2xl border px-4 py-2.5 text-xs font-bold ${
                  feedback.tone === 'ok'
                    ? 'border-emerald-400/50 bg-emerald-500/20 text-emerald-200'
                    : feedback.tone === 'bad'
                      ? 'border-rose-400/50 bg-rose-500/20 text-rose-200'
                      : 'border-white/15 bg-white/5 text-slate-200'
                }`}
              >
                {feedback.text}
              </div>
            </div>
          )}
        </div>

        {/* Right Side Companion Character & Trophy Card */}
        <aside className="lg:col-span-3 space-y-3 rounded-3xl border border-white/15 bg-white/5 p-4 text-center backdrop-blur-md">
          <div className="mx-auto flex h-28 w-28 items-center justify-center overflow-hidden rounded-full bg-gradient-to-br from-cyan-400/25 via-indigo-500/25 to-violet-500/25 ring-1 ring-white/25">
            <React.Suspense
              fallback={
                <img
                  src="/assets/brand/zopa-official-avatar.png"
                  alt="Zopa đồng hành Arcade"
                  className="h-20 w-20 object-contain"
                />
              }
            >
              <ZopaMascot3D
                modelId="robot"
                expression={zopaMood}
                compact
                reducedMotion={reducedMotion}
                className="h-full w-full"
              />
            </React.Suspense>
          </div>
          <div>
            <p className="text-xs font-extrabold text-white">Zopa đồng hành Arcade</p>
            <p className="mt-0.5 text-[11px] text-slate-300">
              {zopaMood === 'celebrating'
                ? 'Tuyệt đỉnh! XP đã cộng thẳng vào hồ sơ Turso!'
                : zopaMood === 'happy'
                  ? 'Tuyệt lắm! Giữ vững chuỗi combo nhé!'
                  : zopaMood === 'encouraging'
                    ? 'Không sao đâu, làm lại thật chắc nhé!'
                    : 'Mỗi vòng hoàn thành sẽ thưởng Sao, Gem & XP!'}
            </p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-slate-950/50 p-3 text-left text-[11px] space-y-1.5">
            <div className="flex items-center justify-between text-slate-300">
              <span>Chính xác lượt này:</span>
              <span className="font-mono font-bold text-teal-300">
                {totalAttempts > 0 ? Math.round((correctCount / totalAttempts) * 100) : 100}%
              </span>
            </div>
            <div className="flex items-center justify-between text-slate-300">
              <span>Tổng chặng thắng:</span>
              <span className="font-mono font-bold text-amber-300 flex items-center gap-1">
                <Trophy className="h-3 w-3" /> {wallet.rounds_won}
              </span>
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
};

export default ZopalishArcadeQuest;
