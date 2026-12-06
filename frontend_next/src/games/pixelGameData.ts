import { apiGet, apiPost, apiPut } from '../lib/api';

export interface CluePuzzle {
  id: string;
  title: string;
  clueText: string;
  prompt: string;
  options: string[];
  answer: string;
  hintVi: string;
  cefr: string;
}

export interface WeaponDef {
  id: 'broadsword' | 'twinblade' | 'grimoire';
  name: string;
  subtitle: string;
  meleeDamage: number;
  rangedDamage: number;
  attackCooldownMs: number;
  rangedCooldownMs: number;
  rangePx: number;
  tint: number;
}

export const HOLLOW_WEAPONS: Record<WeaponDef['id'], WeaponDef> = {
  broadsword: {
    id: 'broadsword',
    name: 'Silver Broadsword',
    subtitle: 'Cân bằng · Chém rộng & Combo 3 đòn',
    meleeDamage: 24,
    rangedDamage: 18,
    attackCooldownMs: 320,
    rangedCooldownMs: 850,
    rangePx: 74,
    tint: 0xffffff,
  },
  twinblade: {
    id: 'twinblade',
    name: 'Obsidian Twinblade',
    subtitle: 'Tốc độ cao · Combo dồn sát thương',
    meleeDamage: 20,
    rangedDamage: 16,
    attackCooldownMs: 210,
    rangedCooldownMs: 750,
    rangePx: 68,
    tint: 0x7dd3fc,
  },
  grimoire: {
    id: 'grimoire',
    name: 'Aether Grimoire',
    subtitle: 'Phép tầm xa mạnh · Tia năng lượng xuyên',
    meleeDamage: 18,
    rangedDamage: 32,
    attackCooldownMs: 340,
    rangedCooldownMs: 480,
    rangePx: 66,
    tint: 0xf472b6,
  },
};

export interface RelicDef {
  id: 'vanguard_crest' | 'swift_boots' | 'scholars_sigil';
  name: string;
  effect: string;
}

export const HOLLOW_RELICS: Record<RelicDef['id'], RelicDef> = {
  vanguard_crest: {
    id: 'vanguard_crest',
    name: 'Vanguard Crest',
    effect: '+1 Max HP & Hồi phục 2 HP',
  },
  swift_boots: {
    id: 'swift_boots',
    name: 'Swift Boots',
    effect: '+18% Tốc độ chạy & Giảm hồi Dash',
  },
  scholars_sigil: {
    id: 'scholars_sigil',
    name: "Scholar's Sigil",
    effect: '+30% Sát thương đòn đánh & Phép',
  },
};

export const HOLLOW_CLUE_BANK: CluePuzzle[] = [
  {
    id: 'clue_resilient',
    title: 'Stone Tablet of Persistence',
    clueText: '"Though the frost shattered the outer gate, the watchtower remained ______ against centuries of storms."',
    prompt: 'Choose the best word to unseal the rune:',
    options: ['resilient', 'fragile', 'temporary', 'hesitant'],
    answer: 'resilient',
    hintVi: 'Kiên cường, có khả năng chống chịu bền bỉ trước nghịch cảnh.',
    cefr: 'B2',
  },
  {
    id: 'clue_illuminate',
    title: 'Lantern Keeper Inscription',
    clueText: '"Only the silver flame can ______ the hidden inscriptions carved beneath the crypt."',
    prompt: 'Select the matching verb:',
    options: ['illuminate', 'conceal', 'abandon', 'neglect'],
    answer: 'illuminate',
    hintVi: 'Chiếu sáng, soi rọi làm rõ điều ẩn giấu.',
    cefr: 'B1',
  },
  {
    id: 'clue_elusive',
    title: 'Whispering Woods Pedestal',
    clueText: '"The phantom stag was so ______ that even the sharpest hunters could never track its trail."',
    prompt: 'Complete the hunter log:',
    options: ['elusive', 'obvious', 'clumsy', 'predictable'],
    answer: 'elusive',
    hintVi: 'Thoắt ẩn thoắt hiện, khó nắm bắt hoặc khó lần theo dấu vết.',
    cefr: 'C1',
  },
  {
    id: 'clue_mitigate',
    title: 'Alchemist Apothecary Note',
    clueText: '"Drinking elderberry tonic will ______ the venom before it reaches your heart."',
    prompt: 'Select the accurate academic verb:',
    options: ['mitigate', 'aggravate', 'provoke', 'multiply'],
    answer: 'mitigate',
    hintVi: 'Làm dịu đi, giảm nhẹ mức độ nghiêm trọng.',
    cefr: 'B2',
  },
  {
    id: 'clue_sanctuary',
    title: 'Catacomb Ward Gate',
    clueText: '"Travelers sought ______ inside the vaulted abbey when the midnight blizzard struck."',
    prompt: 'Unlock the frozen ward:',
    options: ['sanctuary', 'peril', 'hostility', 'chaos'],
    answer: 'sanctuary',
    hintVi: 'Nơi trú ẩn an toàn, thánh đường bảo vệ.',
    cefr: 'B2',
  },
  {
    id: 'clue_decipher',
    title: 'Archivist Seal',
    clueText: '"Without the scholar’s lexicon, no mortal could ______ the ancient vampire’s cipher."',
    prompt: 'Choose the exact verb:',
    options: ['decipher', 'erase', 'forbid', 'distort'],
    answer: 'decipher',
    hintVi: 'Giải mã chữ viết cổ hoặc thông điệp bí ẩn.',
    cefr: 'B2',
  },
  {
    id: 'clue_perseverance',
    title: 'Knight’s Oath',
    clueText: '"Victory in the Hollow demands steady ______ rather than reckless haste."',
    prompt: 'Complete the oath:',
    options: ['perseverance', 'negligence', 'surrender', 'impulse'],
    answer: 'perseverance',
    hintVi: 'Sự kiên trì bền bỉ đến cùng.',
    cefr: 'B1',
  },
  {
    id: 'clue_ambiguous',
    title: 'Oracle Mirror',
    clueText: '"The oracle’s warning was deliberately ______, leaving two possible paths open."',
    prompt: 'Choose the precise adjective:',
    options: ['ambiguous', 'explicit', 'certain', 'transparent'],
    answer: 'ambiguous',
    hintVi: 'Mơ hồ, có thể hiểu theo nhiều nghĩa.',
    cefr: 'C1',
  },
];

export function hashSeed(seedStr: string): number {
  let h = 2166136261;
  for (let i = 0; i < seedStr.length; i++) {
    h ^= seedStr.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export async function fetchDynamicClues(cefr: string, fallback: CluePuzzle[]): Promise<CluePuzzle[]> {
  try {
    const res = await apiGet<{
      items?: Array<{
        id?: string;
        word?: string;
        prompt?: string;
        options?: string[];
        answer?: string;
        meaning_vi?: string;
        cefr?: string;
      }>;
    }>(`/api/games/round?mode=vocab_blitz&cefr=${encodeURIComponent(cefr || 'ALL')}&count=6`);
    const items = Array.isArray(res?.items) ? res.items : [];
    const converted: CluePuzzle[] = items
      .filter((it) => it.word && Array.isArray(it.options) && it.options.length >= 3 && it.answer)
      .map((it, idx) => ({
        id: `dyn_${it.id || idx}`,
        title: `Lexicon Inscription (${it.cefr || 'CEFR'})`,
        clueText: it.prompt || `Decipher the meaning of "${it.word}" to unlock the shard.`,
        prompt: `Which matches "${it.word}"?`,
        options: it.options!.slice(0, 4),
        answer: it.answer!,
        hintVi: it.meaning_vi || 'Chọn nghĩa hoặc từ vựng phù hợp nhất với ngữ cảnh.',
        cefr: it.cefr || 'B1',
      }));
    if (converted.length >= 3) {
      return [...fallback.slice(0, 4), ...converted];
    }
  } catch {
    // offline or fallback safely
  }
  return fallback;
}

export async function submitGameXp(params: {
  mode: string;
  score: number;
  correct: number;
  total: number;
  maxCombo: number;
  durationSec: number;
  cefr: string;
  attemptId?: string;
}): Promise<{ xp_earned?: number; best_score?: number; deduplicated?: boolean } | null> {
  try {
    const res = await apiPost<{ ok?: boolean; xp_earned?: number; best_score?: number; deduplicated?: boolean }>(
      '/api/games/complete',
      {
        mode: params.mode,
        score: Math.max(0, Math.round(params.score)),
        correct: Math.max(0, Math.round(params.correct)),
        total: Math.max(1, Math.round(params.total)),
        max_combo: Math.max(0, Math.round(params.maxCombo)),
        duration_sec: Math.max(5, Math.round(params.durationSec)),
        cefr: params.cefr || 'ALL',
        attempt_id: params.attemptId || `${params.mode}_${Date.now()}`,
      }
    );
    return res;
  } catch {
    return null;
  }
}

export async function saveGameState(
  gameId: string,
  highScore: number,
  state: Record<string, unknown>
): Promise<boolean> {
  try {
    localStorage.setItem(`zopa_pixel_save_${gameId}`, JSON.stringify({ highScore, state, savedAt: Date.now() }));
  } catch {
    // ignore storage errors
  }
  try {
    await apiPut(`/api/games/save/${encodeURIComponent(gameId)}`, {
      high_score: Math.max(0, Math.round(highScore)),
      state,
    });
    return true;
  } catch {
    return false;
  }
}

export async function loadGameState<T = Record<string, unknown>>(
  gameId: string
): Promise<{ found: boolean; highScore: number; state: T | null }> {
  try {
    const res = await apiGet<{ found?: boolean; high_score?: number; state?: T }>(
      `/api/games/save/${encodeURIComponent(gameId)}`
    );
    if (res?.found && res.state) {
      return { found: true, highScore: Number(res.high_score || 0), state: res.state };
    }
  } catch {
    // fallback to localStorage
  }
  try {
    const raw = localStorage.getItem(`zopa_pixel_save_${gameId}`);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { found: true, highScore: Number(parsed.highScore || 0), state: parsed.state as T };
    }
  } catch {
    // ignore
  }
  return { found: false, highScore: 0, state: null };
}
