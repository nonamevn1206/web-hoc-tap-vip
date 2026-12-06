import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Backpack,
  BookOpen,
  CheckCircle2,
  Compass,
  Flame,
  Heart,
  HelpCircle,
  MessageCircle,
  Pause,
  Play,
  RotateCcw,
  Save,
  ScrollText,
  Shield,
  Sparkles,
  Swords,
  Volume2,
  VolumeX,
  Wind,
} from 'lucide-react';
import { loadGameState, saveGameState, submitGameXp } from './pixelGameData';

interface PhaserAetherVillageProps {
  cefr: string;
  sfxEnabled: boolean;
  onBackToHub: () => void;
  onStatsUpdated: () => void;
}

export interface QuestProgress {
  q1_well_riddle: 'not_started' | 'seek_clues' | 'ready_turn_in' | 'completed';
  q2_bakery_synthesis: 'not_started' | 'gather_ingredients' | 'ready_turn_in' | 'completed';
  q3_forest_guard: 'not_started' | 'clear_crossing' | 'ready_turn_in' | 'completed';
  q4_dungeon_cipher: 'not_started' | 'explore_ruins' | 'ready_turn_in' | 'completed';
  herbsCollected: number;
  honeyCollected: boolean;
  monstersDefeated: number;
  wardenDefeated: boolean;
  cluesDiscovered: string[];
}

export interface VillageSaveState {
  hp: number;
  maxHp: number;
  gold: number;
  score: number;
  inventory: string[];
  equippedWeapon: string;
  equippedRelic: string;
  unlockedSkills: string[];
  quests: QuestProgress;
  openedPickups: string[];
  playerX: number;
  playerY: number;
}

interface DialogueChoice {
  label: string;
  onChoose: () => void;
}

interface SynthesisChallenge {
  promptEn: string;
  hintVi: string;
  placeholder: string;
  acceptedAnswers: string[];
  discoveredClues: string[];
  onSolved: (answer: string) => void;
}

interface DialogueNode {
  speaker: string;
  role: string;
  textEn: string;
  hintVi: string;
  options: DialogueChoice[];
  synthesis?: SynthesisChallenge;
}

const DEFAULT_QUESTS: QuestProgress = {
  q1_well_riddle: 'not_started',
  q2_bakery_synthesis: 'not_started',
  q3_forest_guard: 'not_started',
  q4_dungeon_cipher: 'not_started',
  herbsCollected: 0,
  honeyCollected: false,
  monstersDefeated: 0,
  wardenDefeated: false,
  cluesDiscovered: [],
};

function normalizeAnswer(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ');
}

export const PhaserAetherVillage: React.FC<PhaserAetherVillageProps> = ({
  cefr,
  sfxEnabled,
  onBackToHub,
  onStatsUpdated,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const bridgeRef = useRef<{
    setPaused: (p: boolean) => void;
    setTouch: (
      k: 'left' | 'right' | 'up' | 'down' | 'attack' | 'skill' | 'dash' | 'interact',
      v: boolean
    ) => void;
    teleportOrReload: (st: VillageSaveState) => void;
    syncLoadout: (weapon: string, hasSwiftBoots: boolean, hasNova: boolean) => void;
  } | null>(null);

  const [hp, setHp] = useState(8);
  const [maxHp, setMaxHp] = useState(8);
  const [gold, setGold] = useState(45);
  const [score, setScore] = useState(0);
  const [zoneName, setZoneName] = useState('Aether Town Square');
  const [nearPrompt, setNearPrompt] = useState<string | null>(null);
  const [inventory, setInventory] = useState<string[]>(['Oak Staff']);
  const [equippedWeapon, setEquippedWeapon] = useState('Oak Staff');
  const [equippedRelic, setEquippedRelic] = useState('None');
  const [unlockedSkills, setUnlockedSkills] = useState<string[]>(['Slash', 'Wind Dash']);
  const [skillCd, setSkillCd] = useState({ dash: 0, nova: 0 });
  const [quests, setQuests] = useState<QuestProgress>(DEFAULT_QUESTS);
  const [openedPickups, setOpenedPickups] = useState<string[]>([]);
  const [paused, setPaused] = useState(false);
  const [muted, setMuted] = useState(!sfxEnabled);
  const [showViHint, setShowViHint] = useState(true);
  const [showBag, setShowBag] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');
  const [xpNotice, setXpNotice] = useState('');
  const [worldBanner, setWorldBanner] = useState<string | null>(null);
  const [savedExists, setSavedExists] = useState<VillageSaveState | null>(null);
  const [dialogue, setDialogue] = useState<DialogueNode | null>(null);
  const [synthInput, setSynthInput] = useState('');
  const [synthError, setSynthError] = useState('');

  const questsRef = useRef(quests);
  questsRef.current = quests;
  const invRef = useRef(inventory);
  invRef.current = inventory;
  const skillsRef = useRef(unlockedSkills);
  skillsRef.current = unlockedSkills;
  const openedRef = useRef(openedPickups);
  openedRef.current = openedPickups;
  const playerPosRef = useRef({ x: 368, y: 336 });
  const startTimeRef = useRef(Date.now());
  const syncedQuestsRef = useRef<Set<string>>(new Set());

  const audioCtxRef = useRef<AudioContext | null>(null);
  const playSfx = useCallback(
    (kind: 'slash' | 'nova' | 'hit' | 'hurt' | 'pickup' | 'quest' | 'dash') => {
      if (muted) return;
      try {
        const Ctx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (!audioCtxRef.current) audioCtxRef.current = new Ctx();
        const ctx = audioCtxRef.current;
        if (ctx.state === 'suspended') void ctx.resume();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const now = ctx.currentTime;
        const cfg: Record<typeof kind, [OscillatorType, number, number, number]> = {
          slash: ['triangle', 420, 160, 0.08],
          nova: ['sine', 280, 760, 0.18],
          hit: ['square', 240, 100, 0.08],
          hurt: ['sawtooth', 160, 70, 0.14],
          pickup: ['triangle', 520, 820, 0.14],
          quest: ['triangle', 440, 880, 0.24],
          dash: ['sine', 300, 600, 0.08],
        };
        const [type, f1, f2, dur] = cfg[kind];
        osc.type = type;
        osc.frequency.setValueAtTime(f1, now);
        osc.frequency.exponentialRampToValueAtTime(f2, now + dur);
        gain.gain.setValueAtTime(0.06, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now);
        osc.stop(now + dur);
      } catch {
        // ignore audio errors
      }
    },
    [muted]
  );
  const playSfxRef = useRef(playSfx);
  playSfxRef.current = playSfx;

  useEffect(() => {
    void loadGameState<VillageSaveState>('aether_village').then((res) => {
      if (res.found && res.state && res.state.quests) {
        setSavedExists(res.state);
      }
    });
    return () => {
      audioCtxRef.current?.close().catch(() => {});
      audioCtxRef.current = null;
    };
  }, []);

  const showToastBanner = useCallback((msg: string) => {
    setWorldBanner(msg);
    window.setTimeout(() => setWorldBanner((cur) => (cur === msg ? null : cur)), 3200);
  }, []);

  const syncQuestXp = useCallback(
    async (questKey: string, bonusScore: number) => {
      if (syncedQuestsRef.current.has(questKey)) return;
      syncedQuestsRef.current.add(questKey);
      const q = questsRef.current;
      const completedCount = [
        q.q1_well_riddle === 'completed',
        q.q2_bakery_synthesis === 'completed',
        q.q3_forest_guard === 'completed',
        q.q4_dungeon_cipher === 'completed',
      ].filter(Boolean).length;
      const res = await submitGameXp({
        mode: 'aether_village',
        score: bonusScore,
        correct: Math.max(1, completedCount),
        total: 4,
        maxCombo: Math.max(1, q.monstersDefeated),
        durationSec: Math.max(15, Math.round((Date.now() - startTimeRef.current) / 1000)),
        cefr,
        attemptId: `aether_${questKey}_${Math.floor(Date.now() / 60000)}`,
      });
      if (res?.xp_earned) {
        setXpNotice(`+${res.xp_earned} XP đồng bộ thành công!`);
        onStatsUpdated();
        window.setTimeout(() => setXpNotice(''), 3500);
      }
    },
    [cefr, onStatsUpdated]
  );

  const closeDialogue = useCallback(() => {
    setDialogue(null);
    setSynthInput('');
    setSynthError('');
    setPaused(false);
    bridgeRef.current?.setPaused(false);
  }, []);

  const addClue = useCallback((clue: string) => {
    setQuests((prev) =>
      prev.cluesDiscovered.includes(clue)
        ? prev
        : { ...prev, cluesDiscovered: [...prev.cluesDiscovered, clue] }
    );
  }, []);

  const openInteractDialogue = useCallback(
    (targetId: string) => {
      bridgeRef.current?.setPaused(true);
      setPaused(true);
      setSynthInput('');
      setSynthError('');
      const q = questsRef.current;

      // World clue plaques & shrines
      if (targetId === 'plaque_fountain') {
        addClue('Fountain Plaque: "I have a bed yet never sleep; I run yet never walk."');
        setQuests((prev) => ({
          ...prev,
          q1_well_riddle: prev.q1_well_riddle === 'seek_clues' ? 'ready_turn_in' : prev.q1_well_riddle,
        }));
        playSfxRef.current('pickup');
        setDialogue({
          speaker: 'Fountain Stone Plaque',
          role: 'Town Square Clue',
          textEn:
            'Carved in silver letters: "I have a bed, yet I never sleep. I have a mouth, yet I never speak. I run to the east, yet I never walk."',
          hintVi:
            'Ghi chú manh mối: "Tôi có lòng (bed), có cửa (mouth), và luôn chảy (run) nhưng chẳng bao giờ ngủ hay đi bộ." -> Hãy tìm từ tiếng Anh chỉ dòng chảy này!',
          options: [{ label: 'Record clue in Journal', onChoose: closeDialogue }],
        });
        return;
      }

      if (targetId === 'rune_left') {
        addClue('Left Rune: prefix "re-" (again) + "store" (keep safe) = bring back to glory');
        playSfxRef.current('pickup');
        setDialogue({
          speaker: 'Mossy Stone Rune (West)',
          role: 'Dungeon Lore Clue',
          textEn:
            '"Part I of the Gate Cipher: Combine prefix \'re-\' (again) with \'store\' (keep safe) to name the act of bringing the village back to glory."',
          hintVi: 'Manh mối 1: Ghép tiền tố "re-" + "store" thành động từ tiếng Anh mang nghĩa "khôi phục".',
          options: [{ label: 'Note word-part clue', onChoose: closeDialogue }],
        });
        return;
      }

      if (targetId === 'rune_right') {
        addClue('Right Rune: "A sacred place of safety and refuge" (9 letters, starts with S)');
        playSfxRef.current('pickup');
        setDialogue({
          speaker: 'Mossy Stone Rune (East)',
          role: 'Dungeon Lore Clue',
          textEn:
            '"Part II of the Gate Cipher: A sacred place of safety and refuge for weary travelers (begins with S..., ends with ...y)."',
          hintVi: 'Manh mối 2: Danh từ tiếng Anh nghĩa là "thánh đường / nơi trú ẩn an toàn" (bắt đầu bằng S, kết thúc bằng y).',
          options: [{ label: 'Note refuge clue', onChoose: closeDialogue }],
        });
        return;
      }

      // NPC 1: Elder Aldric (Quest 1: Well Riddle Synthesis)
      if (targetId === 'elder') {
        if (q.q1_well_riddle === 'not_started') {
          setDialogue({
            speaker: 'Elder Aldric',
            role: 'Village Archivist',
            textEn:
              '"Greetings, traveler! Our Town Square Fountain bears a forgotten riddle. Read the Fountain Plaque right beside the well, and check the Riverside Chest east of here, then bring me the one-word English answer!"',
            hintVi:
              'Chào bạn! Bia đá cạnh Giếng Phun Nước có khắc một câu đố cổ. Hãy đọc bia đá đó (và tìm thêm manh mối ở Rương ven sông), rồi ghép đáp án 1 từ tiếng Anh về cho ta!',
            options: [
              {
                label: '"I will inspect the Fountain Plaque and solve it!"',
                onChoose: () => {
                  setQuests((prev) => ({ ...prev, q1_well_riddle: 'seek_clues' }));
                  setInventory((prev) => (prev.includes('Archivist Ledger') ? prev : [...prev, 'Archivist Ledger']));
                  setScore((s) => s + 40);
                  closeDialogue();
                },
              },
              { label: '"Let me look around first."', onChoose: closeDialogue },
            ],
          });
        } else if (q.q1_well_riddle === 'seek_clues' && !q.cluesDiscovered.some((c) => c.includes('Fountain Plaque'))) {
          setDialogue({
            speaker: 'Elder Aldric',
            role: 'Village Archivist',
            textEn:
              '"Walk up to the Fountain Plaque just beside the shimmering Town Square well and press [E] to read the riddle inscription!"',
            hintVi: 'Hãy lại gần tấm bia gỗ/đá ngay cạnh Giếng Phun Nước ở Quảng Trường và nhấn [E] để đọc manh mối nhé.',
            options: [{ label: '"Heading to the fountain now!"', onChoose: closeDialogue }],
          });
        } else if (q.q1_well_riddle !== 'completed') {
          setDialogue({
            speaker: 'Elder Aldric',
            role: 'Village Archivist',
            textEn:
              '"You have read the Fountain Plaque! Synthesize the clues in your ledger: what flows past our Wooden Bridge with a bed, a mouth, yet never sleeps?"',
            hintVi: 'Từ các manh mối bạn đã thu thập ("bed", "mouth", "runs east"), hãy gõ 1 từ tiếng Anh chính xác!',
            options: [],
            synthesis: {
              promptEn: 'Type the 1-word English answer from the Fountain clues:',
              hintVi: 'Gợi ý: Dòng sông trong tiếng Anh (5 chữ cái, r _ _ _ r).',
              placeholder: 'Type English word (e.g. ...)',
              acceptedAnswers: ['river', 'a river', 'the river'],
              discoveredClues: q.cluesDiscovered.filter((c) => c.includes('Fountain') || c.includes('Riverside')),
              onSolved: () => {
                playSfxRef.current('quest');
                setQuests((prev) => ({ ...prev, q1_well_riddle: 'completed' }));
                setInventory((prev) =>
                  prev.includes("Scholar's Lantern") ? prev : [...prev, "Scholar's Lantern"]
                );
                setEquippedRelic("Scholar's Lantern");
                setGold((g) => g + 120);
                setScore((s) => {
                  const next = s + 240;
                  void syncQuestXp('q1_well_riddle', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Elder Aldric',
                  role: 'Village Archivist',
                  textEn:
                    '"Brilliant synthesis! \'River\' unlocks the first Chronicle Seal. Take this Scholar\'s Lantern and 120 Gold!"',
                  hintVi: 'Tổng hợp manh mối xuất sắc! "River" đã mở phong ấn thứ nhất. Hãy nhận Đèn Lồng Học Giả và 120 Vàng!',
                  options: [{ label: '"Thank you, Elder!"', onChoose: closeDialogue }],
                });
              },
            },
          });
        } else {
          setDialogue({
            speaker: 'Elder Aldric',
            role: 'Village Archivist',
            textEn: '"The Silverbrook River sings clearly now. Seek Scholar Lyra across the bridge if you dare enter the Dungeon Ruins!"',
            hintVi: 'Dòng sông Silverbrook đã thông suốt. Hãy qua cầu gặp Học giả Lyra nếu bạn muốn khám phá Cổng Hầm Ngục!',
            options: [{ label: '"Safe travels, Elder."', onChoose: closeDialogue }],
          });
        }
        return;
      }

      // NPC 2: Baker Clara (Quest 2: Ingredient Discovery + Compound Clue Synthesis)
      if (targetId === 'clara') {
        if (q.q2_bakery_synthesis === 'not_started') {
          setDialogue({
            speaker: 'Baker Clara',
            role: 'Honey Bakery',
            textEn:
              '"Good morning! I need 2 Wild Mint Herbs and 1 Golden Honey Jar from the Whispering Forest east of the Wooden Bridge to finish my festival recipe."',
            hintVi:
              'Chào buổi sáng! Tôi cần 2 nhánh Thảo Mộc Bạc Hà và 1 Hũ Mật Ong Vàng ở Khu Rừng Thì Thầm phía đông Cầu Gỗ để làm bánh lễ hội.',
            options: [
              {
                label: '"I will cross the bridge and gather the herbs and honey!"',
                onChoose: () => {
                  setQuests((prev) => ({ ...prev, q2_bakery_synthesis: 'gather_ingredients' }));
                  closeDialogue();
                },
              },
              { label: '"Maybe later."', onChoose: closeDialogue },
            ],
          });
        } else if (
          q.q2_bakery_synthesis === 'gather_ingredients' &&
          (q.herbsCollected < 2 || !q.honeyCollected)
        ) {
          setDialogue({
            speaker: 'Baker Clara',
            role: 'Honey Bakery',
            textEn: `"Progress: ${q.herbsCollected}/2 Wild Mint Herbs and ${q.honeyCollected ? '1/1' : '0/1'} Golden Honey Jar. Look beyond the Wooden Bridge in the Whispering Forest!"`,
            hintVi: `Tiến độ: ${q.herbsCollected}/2 Thảo mộc & ${q.honeyCollected ? '1/1' : '0/1'} Hũ Mật Ong. Hãy băng qua Cầu Gỗ sang Khu Rừng phía Đông nhé!`,
            options: [{ label: '"Back to foraging!"', onChoose: closeDialogue }],
          });
        } else if (q.q2_bakery_synthesis !== 'completed') {
          setDialogue({
            speaker: 'Baker Clara',
            role: 'Honey Bakery',
            textEn:
              '"Wonderful! Look at the two ingredient labels you discovered in the forest. Complete my recipe card by typing the two ingredients separated by \'and\'!"',
            hintVi: 'Tuyệt vời! Dựa trên 2 nguyên liệu bạn đã tìm thấy, hãy gõ 2 từ tiếng Anh nối bằng "and" (ví dụ: "... and ...").',
            options: [],
            synthesis: {
              promptEn: 'Complete the recipe line: "Bake the loaf with ______ and ______."',
              hintVi: 'Gợi ý: Mật ong (honey) và bạc hà (mint) — gõ "honey and mint".',
              placeholder: 'e.g. ... and ...',
              acceptedAnswers: ['honey and mint', 'mint and honey', 'honey, mint', 'mint, honey'],
              discoveredClues: q.cluesDiscovered.filter((c) => c.includes('Herb') || c.includes('Honey')),
              onSolved: () => {
                playSfxRef.current('quest');
                setQuests((prev) => ({ ...prev, q2_bakery_synthesis: 'completed' }));
                setInventory((prev) =>
                  prev.includes("Traveler's Honey Loaf") ? prev : [...prev, "Traveler's Honey Loaf"]
                );
                setGold((g) => g + 110);
                setScore((s) => {
                  const next = s + 220;
                  void syncQuestXp('q2_bakery_synthesis', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Baker Clara',
                  role: 'Honey Bakery',
                  textEn:
                    '"Warm honey-mint loaves are ready! Take this Traveler\'s Honey Loaf (heals +4 HP in your bag) and 110 Gold!"',
                  hintVi: 'Bánh mật ong bạc hà đã chín! Nhận Bánh Mì Mật Ong (hồi +4 HP trong Túi đồ) và 110 Vàng nhé!',
                  options: [{ label: '"Smells delicious, Clara!"', onChoose: closeDialogue }],
                });
              },
            },
          });
        } else {
          setDialogue({
            speaker: 'Baker Clara',
            role: 'Honey Bakery',
            textEn: '"The festival tables are full thanks to you! Drop by whenever you need a warm loaf."',
            hintVi: 'Bàn tiệc lễ hội đã đầy ắp bánh thơm nhờ bạn đấy!',
            options: [{ label: '"See you soon!"', onChoose: closeDialogue }],
          });
        }
        return;
      }

      // NPC 3: Captain Thorne (Quest 3: Bridge Guard + Field Report Synthesis)
      if (targetId === 'thorne') {
        if (q.q3_forest_guard === 'not_started') {
          setDialogue({
            speaker: 'Captain Thorne',
            role: 'Bridge Garrison',
            textEn:
              '"Hold, adventurer! Slimes and Spiders are creeping across Silverbrook Bridge. Press [Space] or [J] to slash, defeat 4 monsters in the Whispering Forest, and recover my Dispatch Scroll!"',
            hintVi:
              'Khoan đã! Slime và Nhện rừng đang áp sát Cầu Silverbrook. Nhấn [Space] hoặc [J] để vung kiếm hạ 4 quái vật ở Rừng Thì Thầm và thu hồi Cuộn Mật Thư!',
            options: [
              {
                label: '"I will clear the forest crossing right away!"',
                onChoose: () => {
                  setQuests((prev) => ({ ...prev, q3_forest_guard: 'clear_crossing' }));
                  closeDialogue();
                },
              },
              { label: '"I need to gear up first."', onChoose: closeDialogue },
            ],
          });
        } else if (
          q.q3_forest_guard === 'clear_crossing' &&
          (q.monstersDefeated < 4 || !invRef.current.includes('Dispatch Scroll'))
        ) {
          setDialogue({
            speaker: 'Captain Thorne',
            role: 'Bridge Garrison',
            textEn: `"Field check: ${Math.min(4, q.monstersDefeated)}/4 forest monsters defeated · Dispatch Scroll: ${invRef.current.includes('Dispatch Scroll') ? 'Recovered' : 'Missing (check Forest Camp chest)'}."`,
            hintVi: `Tiến độ: đã hạ ${Math.min(4, q.monstersDefeated)}/4 quái · Cuộn Mật Thư: ${invRef.current.includes('Dispatch Scroll') ? 'Đã có' : 'Chưa tìm thấy (kiểm tra rương trại rừng)'}.`,
            options: [{ label: '"Back on patrol!"', onChoose: closeDialogue }],
          });
        } else if (q.q3_forest_guard !== 'completed') {
          setDialogue({
            speaker: 'Captain Thorne',
            role: 'Bridge Garrison',
            textEn:
              '"You cleared the trail and recovered the Dispatch Scroll! Decode the tactical command: what verb means \'to make a defense line stronger\' (from our garrison banner: re + in + force)?"',
            hintVi: 'Tuyệt lắm! Giải mã từ chiến thuật trên Cuộn Mật Thư: động từ tiếng Anh nghĩa là "tăng cường / củng cố" (re + in + force).',
            options: [],
            synthesis: {
              promptEn: 'Type the tactical English verb (re + in + force):',
              hintVi: 'Gợi ý: Động từ ghép gồm 9 chữ cái bắt đầu bằng "reinf...".',
              placeholder: 'Type decoded verb...',
              acceptedAnswers: ['reinforce', 'strengthen', 'fortify'],
              discoveredClues: q.cluesDiscovered.filter((c) => c.includes('Dispatch')),
              onSolved: () => {
                playSfxRef.current('quest');
                setQuests((prev) => ({ ...prev, q3_forest_guard: 'completed' }));
                setInventory((prev) =>
                  Array.from(new Set([...prev, 'Aether Blade', 'Sanctum Crest']))
                );
                setEquippedWeapon('Aether Blade');
                setMaxHp((m) => m + 2);
                setHp((h) => h + 2);
                setGold((g) => g + 160);
                bridgeRef.current?.syncLoadout(
                  'Aether Blade',
                  invRef.current.includes('Swift Boots'),
                  skillsRef.current.includes('Arcane Nova')
                );
                setScore((s) => {
                  const next = s + 280;
                  void syncQuestXp('q3_forest_guard', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Captain Thorne',
                  role: 'Bridge Garrison',
                  textEn:
                    '"Decoded cleanly! Equip the Aether Blade (+bonus damage) and Sanctum Crest (+2 Max HP)!"',
                  hintVi: 'Giải mã chuẩn xác! Nhận Kiếm Aether (+sát thương) và Huy hiệu Thánh Đường (+2 Máu tối đa)!',
                  options: [{ label: '"Honor to serve, Captain!"', onChoose: closeDialogue }],
                });
              },
            },
          });
        } else {
          setDialogue({
            speaker: 'Captain Thorne',
            role: 'Bridge Garrison',
            textEn: '"The Wooden Bridge is safe under your watch. Good luck at the Dungeon Courtyard!"',
            hintVi: 'Cầu Gỗ đã an toàn dưới sự bảo vệ của bạn!',
            options: [{ label: '"At ease, Captain."', onChoose: closeDialogue }],
          });
        }
        return;
      }

      // NPC 4: Scholar Lyra (Quest 4: Dungeon Ruins & Two-Rune Synthesis)
      if (targetId === 'lyra') {
        if (q.q4_dungeon_cipher === 'not_started') {
          setDialogue({
            speaker: 'Scholar Lyra',
            role: 'Ruins Expeditionist',
            textEn:
              '"The Ancient Dungeon Archway ahead is sealed by a two-word cipher! Inspect both Stone Runes flanking the gate, defeat the Cyclops Warden guarding the ruins, and return to synthesize the cipher!"',
            hintVi:
              'Cổng Hầm Ngục phía trước bị khóa bởi mật mã 2 từ! Hãy đọc cả 2 Bia Cổ Ngữ hai bên cổng, đánh bại Thủ Vệ Cyclops trong sân tàn tích, rồi quay lại ghép mật mã!',
            options: [
              {
                label: '"I will inspect both runes and defeat the Warden!"',
                onChoose: () => {
                  setQuests((prev) => ({ ...prev, q4_dungeon_cipher: 'explore_ruins' }));
                  closeDialogue();
                },
              },
              { label: '"Let me prepare first."', onChoose: closeDialogue },
            ],
          });
        } else if (
          q.q4_dungeon_cipher === 'explore_ruins' &&
          (!q.wardenDefeated ||
            !q.cluesDiscovered.some((c) => c.includes('Left Rune')) ||
            !q.cluesDiscovered.some((c) => c.includes('Right Rune')))
        ) {
          const hasLeft = q.cluesDiscovered.some((c) => c.includes('Left Rune'));
          const hasRight = q.cluesDiscovered.some((c) => c.includes('Right Rune'));
          setDialogue({
            speaker: 'Scholar Lyra',
            role: 'Ruins Expeditionist',
            textEn: `"Expedition checklist · Left Rune: ${hasLeft ? 'Read' : 'Unread'} · Right Rune: ${hasRight ? 'Read' : 'Unread'} · Cyclops Warden: ${q.wardenDefeated ? 'Defeated' : 'Active in Dungeon Courtyard'}."`,
            hintVi: `Tiến độ: Bia Trái (${hasLeft ? 'Đã đọc' : 'Chưa đọc'}) · Bia Phải (${hasRight ? 'Đã đọc' : 'Chưa đọc'}) · Cyclops (${q.wardenDefeated ? 'Đã hạ' : 'Đang canh cổng'}).`,
            options: [{ label: '"Into the courtyard!"', onChoose: closeDialogue }],
          });
        } else if (q.q4_dungeon_cipher !== 'completed') {
          setDialogue({
            speaker: 'Scholar Lyra',
            role: 'Ruins Expeditionist',
            textEn:
              '"You defeated the Warden and read both Stone Runes! Combine Part I (re + store) and Part II (sacred refuge) into the 2-word Grand Cipher:"',
            hintVi: 'Bạn đã hạ Thủ Vệ và đọc cả 2 Bia Cổ Ngữ! Hãy ghép từ Phần 1 (re+store) và Phần 2 (thánh đường S...) thành cụm 2 từ tiếng Anh:',
            options: [],
            synthesis: {
              promptEn: 'Synthesize the 2-word English Grand Cipher:',
              hintVi: 'Gợi ý: "khôi phục thánh đường" = restore + sanctuary.',
              placeholder: 'Type 2 words (e.g. ... ...)',
              acceptedAnswers: ['restore sanctuary', 'restore the sanctuary'],
              discoveredClues: q.cluesDiscovered.filter((c) => c.includes('Rune')),
              onSolved: () => {
                playSfxRef.current('quest');
                setQuests((prev) => ({ ...prev, q4_dungeon_cipher: 'completed' }));
                setInventory((prev) =>
                  prev.includes('Arcane Grimoire') ? prev : [...prev, 'Arcane Grimoire']
                );
                setUnlockedSkills((prev) =>
                  prev.includes('Arcane Nova') ? prev : [...prev, 'Arcane Nova']
                );
                setGold((g) => g + 220);
                bridgeRef.current?.syncLoadout(
                  equippedWeapon,
                  invRef.current.includes('Swift Boots'),
                  true
                );
                setScore((s) => {
                  const next = s + 400;
                  void syncQuestXp('q4_dungeon_cipher', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Scholar Lyra',
                  role: 'Ruins Expeditionist',
                  textEn:
                    '"The Ancient Gate resonates! You unlocked the Arcane Grimoire and the [F / K] Arcane Nova skill, plus 220 Gold!"',
                  hintVi: 'Cổng Cổ Đại đã mở! Bạn nhận Sách Phép Arcane Grimoire và kỹ năng [F / K] Arcane Nova cùng 220 Vàng!',
                  options: [{ label: '"Aether Village is saved!"', onChoose: closeDialogue }],
                });
              },
            },
          });
        } else {
          setDialogue({
            speaker: 'Scholar Lyra',
            role: 'Ruins Expeditionist',
            textEn: '"The Dungeon Cipher is restored! Try unleashing Arcane Nova [F / K] against any remaining monsters."',
            hintVi: 'Mật mã Hầm Ngục đã được khôi phục! Hãy thử kỹ năng Arcane Nova [F / K] nhé.',
            options: [{ label: '"Thank you, Lyra!"', onChoose: closeDialogue }],
          });
        }
        return;
      }

      // NPC 5: Merchant Finn
      setDialogue({
        speaker: 'Merchant Finn',
        role: 'Market Outfitter',
        textEn:
          '"Welcome to my market stall! Need a Healing Potion (40 Gold) or Swift Boots (+25% walk speed, 90 Gold)? Or solve my merchant idiom for a free 35 Gold bonus!"',
        hintVi:
          'Chào mừng đến sạp hàng! Mua Bình Máu (40 Vàng), Giày Lướt Gió (+25% tốc độ, 90 Vàng), hoặc giải câu thành ngữ để nhận thưởng 35 Vàng!',
        options: [
          {
            label: 'Buy Healing Potion (40 Gold)',
            onChoose: () => {
              if (gold >= 40) {
                playSfxRef.current('pickup');
                setGold((g) => g - 40);
                setInventory((prev) => [...prev, 'Healing Potion']);
                closeDialogue();
              } else {
                setDialogue((d) =>
                  d ? { ...d, textEn: '"Not enough Gold! Complete villager quests or open chests first."' } : null
                );
              }
            },
          },
          {
            label: invRef.current.includes('Swift Boots')
              ? 'Swift Boots (Already Owned)'
              : 'Buy Swift Boots (90 Gold · +25% Speed)',
            onChoose: () => {
              if (invRef.current.includes('Swift Boots')) {
                closeDialogue();
                return;
              }
              if (gold >= 90) {
                playSfxRef.current('quest');
                setGold((g) => g - 90);
                setInventory((prev) => [...prev, 'Swift Boots']);
                bridgeRef.current?.syncLoadout(
                  equippedWeapon,
                  true,
                  skillsRef.current.includes('Arcane Nova')
                );
                closeDialogue();
              } else {
                setDialogue((d) =>
                  d ? { ...d, textEn: '"You need 90 Gold for Swift Boots!"' } : null
                );
              }
            },
          },
          { label: '"Just browsing, thanks!"', onChoose: closeDialogue },
        ],
      });
    },
    [addClue, closeDialogue, equippedWeapon, gold, syncQuestXp]
  );

  const openInteractRef = useRef(openInteractDialogue);
  openInteractRef.current = openInteractDialogue;

  useEffect(() => {
    let destroyed = false;
    let gameInstance: import('phaser').Game | null = null;

    const boot = async () => {
      const PhaserMod = await import('phaser');
      const Phaser = PhaserMod.default || PhaserMod;
      if (destroyed || !hostRef.current) return;

      const TILE = 32; // Exact 2x integer scale of 16x16 CC0 Kenney tiles
      const COLS = 44;
      const ROWS = 26;
      const WORLD_W = COLS * TILE; // 1408
      const WORLD_H = ROWS * TILE; // 832

      class VillageScene extends Phaser.Scene {
        private player!: Phaser.Physics.Arcade.Sprite;
        private playerShadow!: Phaser.GameObjects.Ellipse;
        private obstacles!: Phaser.Physics.Arcade.StaticGroup;
        private monsters!: Phaser.Physics.Arcade.Group;
        private pickups: Array<{
          id: string;
          kind: 'herb' | 'honey' | 'chest_river' | 'chest_dispatch' | 'chest_vault' | 'plaque' | 'rune_left' | 'rune_right';
          sprite: Phaser.GameObjects.Image;
          x: number;
          y: number;
          used: boolean;
        }> = [];
        private npcs: Array<{
          id: string;
          label: string;
          sprite: Phaser.GameObjects.Sprite;
          badge: Phaser.GameObjects.Text;
          baseY: number;
          x: number;
          y: number;
        }> = [];
        private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
        private keys!: Record<string, Phaser.Input.Keyboard.Key>;
        private touch = {
          left: false,
          right: false,
          up: false,
          down: false,
          attack: false,
          skill: false,
          dash: false,
          interact: false,
        };
        private paused = false;
        private facingX = 1;
        private facingY = 0;
        private nextAttackAt = 0;
        private nextDashAt = 0;
        private dashUntil = 0;
        private nextNovaAt = 0;
        private invulnUntil = 0;
        private hasAetherBlade = false;
        private hasSwiftBoots = false;
        private hasNova = false;

        constructor() {
          super({ key: 'VillageScene' });
        }

        preload() {
          const tt = '/assets/pixel_games/village/tiny_town';
          const td = '/assets/pixel_games/village/tiny_dungeon';
          const ru = '/assets/pixel_games/village/rpg_urban';

          // Tiny Town cohesive 16x16 tiles
          const ttIds = [
            '0000', '0001', '0002', '0003', '0004', '0005',
            '0006', '0007', '0008', '0009', '0010', '0011',
            '0012', '0013', '0014', '0015', '0016', '0017',
            '0018', '0019', '0020', '0021', '0022', '0023',
            '0024', '0025', '0026', '0027', '0028', '0029',
            '0030', '0031', '0032', '0033', '0034', '0035',
            '0036', '0037', '0038', '0039', '0040', '0041', '0042', '0043',
            '0044', '0045', '0046', '0047',
            '0048', '0049', '0050', '0051', '0052', '0053', '0054', '0055',
            '0056', '0057', '0058', '0059',
            '0060', '0061', '0062', '0063', '0064', '0065', '0066', '0067',
            '0068', '0069', '0070', '0071',
            '0072', '0073', '0074', '0075', '0076', '0077', '0078', '0079',
            '0080', '0081', '0082', '0083', '0084', '0085', '0086', '0087', '0088', '0089', '0090', '0091',
            '0093', '0094', '0095',
            '0096', '0097', '0098', '0104', '0106', '0107', '0108', '0109', '0110',
            '0111', '0112', '0113', '0114', '0120', '0121', '0122', '0123', '0124', '0126', '0131',
          ];
          for (const tid of ttIds) {
            this.load.image(`tt_${tid}`, `${tt}/tile_${tid}.png`);
          }

          // Tiny Dungeon cohesive 16x16 characters, monsters, props & dungeon tiles
          const tdIds = [
            '0000', '0001', '0012', '0014', '0024', '0029', '0036', '0037', '0038', '0040', '0042', '0048', '0049',
            '0057', '0058', '0059', '0063', '0064', '0065', '0066', '0075', '0082',
            '0084', '0089', '0090', '0091', '0097', '0098', '0099', '0100', '0107', '0108', '0109', '0111', '0112',
            '0113', '0114', '0115', '0116', '0120', '0121', '0122', '0129', '0130',
          ];
          for (const tid of tdIds) {
            this.load.image(`td_${tid}`, `${td}/tile_${tid}.png`);
          }

          // Curated Kenney RPG Urban Pack river, wooden bridge & market stalls (CC0 1.0)
          const ruIds = ['0169', '0171', '0196', '0197', '0198', '0199', '0225', '0276', '0277', '0301', '0304', '0381', '0382', '0383', '0384'];
          for (const tid of ruIds) {
            this.load.image(`ru_${tid}`, `${ru}/tile_${tid}.png`);
          }
        }

        private putTile(key: string, c: number, r: number, depth = 0) {
          return this.add
            .image(c * TILE + TILE / 2, r * TILE + TILE / 2, key)
            .setDisplaySize(TILE, TILE)
            .setDepth(depth);
        }

        private addSolidBox(c: number, r: number, wTiles = 1, hTiles = 1) {
          const z = this.add.zone(
            (c + wTiles / 2) * TILE,
            (r + hTiles / 2) * TILE,
            wTiles * TILE - 2,
            hTiles * TILE - 2
          );
          this.physics.add.existing(z, true);
          this.obstacles.add(z);
        }

        private buildCottage(
          startC: number,
          startR: number,
          widthTiles: number,
          roofTheme: 'slate' | 'terracotta',
          wallTheme: 'timber' | 'stone'
        ) {
          // 3 rows tall: row0 roof top + chimney, row1 roof eaves, row2 front wall + door + window
          const rTop = roofTheme === 'slate' ? ['0048', '0049', '0050', '0051'] : ['0052', '0053', '0054', '0055'];
          const rBot = roofTheme === 'slate' ? ['0060', '0061', '0062'] : ['0064', '0065', '0066'];
          const wLeft = wallTheme === 'timber' ? '0072' : '0076';
          const wMid = wallTheme === 'timber' ? '0073' : '0077';
          const wRight = wallTheme === 'timber' ? '0075' : '0079';
          const wDoor = wallTheme === 'timber' ? '0085' : '0089';
          const wWin = wallTheme === 'timber' ? '0084' : '0088';

          for (let i = 0; i < widthTiles; i++) {
            const c = startC + i;
            const isLeft = i === 0;
            const isRight = i === widthTiles - 1;
            const topKey = isLeft ? rTop[0] : isRight ? rTop[2] : i === 1 ? rTop[3] : rTop[1];
            const botKey = isLeft ? rBot[0] : isRight ? rBot[2] : rBot[1];
            const wallKey = isLeft ? wLeft : isRight ? wRight : i === 1 ? wDoor : i === 2 ? wWin : wMid;

            this.putTile(`tt_${topKey}`, c, startR, 3);
            this.putTile(`tt_${botKey}`, c, startR + 1, 3);
            this.putTile(`tt_${wallKey}`, c, startR + 2, 3);

            // Emit rising chimney smoke from chimney tile (i === 1)
            if (i === 1) {
              const cx = c * TILE + TILE / 2;
              const cy = startR * TILE + 6;
              this.time.addEvent({
                delay: 950,
                loop: true,
                callback: () => {
                  if (this.paused) return;
                  const puff = this.add.circle(cx + Phaser.Math.Between(-3, 3), cy, 4, 0xe2e8f0, 0.55).setDepth(10);
                  this.tweens.add({
                    targets: puff,
                    y: cy - 34,
                    x: cx + Phaser.Math.Between(6, 14),
                    scale: 2.1,
                    alpha: 0,
                    duration: 1800,
                    onComplete: () => puff.destroy(),
                  });
                },
              });
            }
          }
          this.addSolidBox(startC, startR, widthTiles, 3);
        }

        private buildForestCanopy(startC: number, startR: number, autumn = false) {
          const ids = autumn
            ? [
                ['0009', '0010', '0011'],
                ['0021', '0022', '0023'],
                ['0033', '0034', '0035'],
              ]
            : [
                ['0006', '0007', '0008'],
                ['0018', '0019', '0020'],
                ['0030', '0031', '0032'],
              ];
          for (let dr = 0; dr < 3; dr++) {
            for (let dc = 0; dc < 3; dc++) {
              this.putTile(`tt_${ids[dr][dc]}`, startC + dc, startR + dr, 3);
            }
          }
          this.addSolidBox(startC, startR + 1, 3, 2);
        }

        private createSoftGlowTex() {
          if (this.textures.exists('soft_glow')) return;
          const tex = this.textures.createCanvas('soft_glow', 64, 64);
          if (!tex) return;
          const ctx = tex.getContext();
          const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 32);
          grad.addColorStop(0, 'rgba(255, 220, 140, 0.75)');
          grad.addColorStop(0.5, 'rgba(255, 190, 90, 0.25)');
          grad.addColorStop(1, 'rgba(255, 180, 60, 0)');
          ctx.fillStyle = grad;
          ctx.fillRect(0, 0, 64, 64);
          tex.refresh();
        }

        create() {
          this.physics.world.setBounds(0, 0, WORLD_W, WORLD_H);
          this.cameras.main.setBounds(0, 0, WORLD_W, WORLD_H);
          this.obstacles = this.physics.add.staticGroup();
          this.createSoftGlowTex();

          // 1. Organic Grass + Dungeon Ground Base (ZERO checkerboard!)
          const hash2D = (c: number, r: number) => {
            const n = Math.sin(c * 12.9898 + r * 78.233) * 43758.5453;
            return n - Math.floor(n);
          };

          for (let r = 0; r < ROWS; r++) {
            for (let c = 0; c < COLS; c++) {
              const rnd = hash2D(c, r);
              let baseKey = 'tt_0000';
              if (c >= 35) {
                // Dungeon Courtyard earth & mossy ruin ground
                baseKey = rnd > 0.84 ? 'td_0024' : rnd > 0.65 ? 'td_0012' : rnd > 0.35 ? 'td_0000' : 'td_0001';
              } else if (c >= 23) {
                // Whispering Forest darker organic patches
                baseKey = rnd > 0.86 ? 'tt_0002' : rnd > 0.56 ? 'tt_0001' : rnd > 0.45 ? 'tt_0043' : 'tt_0000';
              } else {
                // Lush Town grass with organic flower clusters & occasional tufts
                baseKey = rnd > 0.89 ? 'tt_0002' : rnd > 0.68 ? 'tt_0001' : rnd > 0.62 ? 'tt_0043' : 'tt_0000';
              }
              this.putTile(baseKey, c, r, 0);
            }
          }

          // 2. Auto-tiled Dirt Paths connecting Town Square -> Cottages -> Wooden Bridge -> Forest -> Dungeon Gate
          const pathGrid: boolean[][] = Array.from({ length: ROWS }, () => Array(COLS).fill(false));
          const paintPath = (c1: number, r1: number, c2: number, r2: number) => {
            for (let r = Math.min(r1, r2); r <= Math.max(r1, r2); r++) {
              for (let c = Math.min(c1, c2); c <= Math.max(c1, c2); c++) {
                if (r >= 0 && r < ROWS && c >= 0 && c < COLS) pathGrid[r][c] = true;
              }
            }
          };

          // Main East-West avenue from Town Square through Bridge to Dungeon Courtyard
          paintPath(5, 11, 38, 12);
          // Cottage & Garrison spurs
          paintPath(5, 6, 7, 11);
          paintPath(12, 6, 14, 11);
          paintPath(5, 13, 7, 18);
          // Forest North & South trails
          paintPath(26, 5, 28, 20);
          paintPath(28, 5, 32, 6);
          paintPath(28, 19, 34, 20);
          // Dungeon Courtyard approach
          paintPath(35, 10, 38, 14);

          const isP = (c: number, r: number) => c >= 0 && c < COLS && r >= 0 && r < ROWS && pathGrid[r][c];
          for (let r = 0; r < ROWS; r++) {
            for (let c = 0; c < COLS; c++) {
              if (!pathGrid[r][c]) continue;
              // Skip river cols (20..22) and Town Square plaza cols (7..15, 7..13)
              if (c >= 20 && c <= 22) continue;
              if (c >= 8 && c <= 14 && r >= 7 && r <= 13) continue;
              const n = isP(c, r - 1);
              const s = isP(c, r + 1);
              const w = isP(c - 1, r);
              const e = isP(c + 1, r);

              let tid = '0025';
              if (!n && !w) tid = '0012';
              else if (!n && !e) tid = '0014';
              else if (!s && !w) tid = '0036';
              else if (!s && !e) tid = '0038';
              else if (!n) tid = '0013';
              else if (!s) tid = '0037';
              else if (!w) tid = '0024';
              else if (!e) tid = '0026';
              else {
                // Inner corner checks
                if (!isP(c - 1, r - 1)) tid = '0042';
                else if (!isP(c + 1, r - 1)) tid = '0041';
                else if (!isP(c - 1, r + 1)) tid = '0040';
                else if (!isP(c + 1, r + 1)) tid = '0039';
              }
              this.putTile(c >= 35 ? `td_${tid === '0025' ? '0048' : '0049'}` : `tt_${tid}`, c, r, 1);
            }
          }

          // 3. Cobbled Town Square Courtyard (Cols 8..14, Rows 7..13) with proper edge/corner stone borders & open gates
          for (let r = 7; r <= 13; r++) {
            for (let c = 8; c <= 14; c++) {
              const isGate = (r === 11 || r === 12) && (c === 8 || c === 14);
              let tid = '0109';
              if (r === 7) tid = c === 8 ? '0096' : c === 14 ? '0098' : '0097';
              else if (r === 13) tid = c === 8 ? '0120' : c === 14 ? '0122' : '0121';
              else if (c === 8 && !isGate) tid = '0108';
              else if (c === 14 && !isGate) tid = '0110';
              else if ((r + c) % 5 === 0) tid = '0109';
              this.putTile(`tt_${tid}`, c, r, 1);
            }
          }

          // Fountain / Water Well centerpiece at (11, 9) + Signpost Plaque at (10, 9)
          this.putTile('tt_0104', 11, 9, 3);
          this.addSolidBox(11, 9, 1, 1);
          const fountainSparkle = this.add.circle(11 * TILE + 16, 9 * TILE + 16, 3, 0xbae6fd, 0.85).setDepth(5);
          this.tweens.add({
            targets: fountainSparkle,
            alpha: 0.2,
            scale: 1.7,
            duration: 950,
            yoyo: true,
            repeat: -1,
          });

          const plaqueSprite = this.putTile('tt_0083', 10, 9, 3);
          this.addSolidBox(10, 9, 1, 1);
          this.pickups.push({
            id: 'plaque_fountain',
            kind: 'plaque',
            sprite: plaqueSprite,
            x: plaqueSprite.x,
            y: plaqueSprite.y,
            used: false,
          });

          // Town Square Benches & Market Stalls
          this.putTile('ru_0381', 9, 8, 2);
          this.putTile('ru_0381', 13, 8, 2);
          this.putTile('ru_0276', 15, 7, 3);
          this.putTile('ru_0277', 16, 7, 3);
          this.addSolidBox(15, 7, 2, 1);

          // 4. Multi-Tile Cottages (Archivist, Bakery, Garrison)
          this.buildCottage(4, 3, 4, 'slate', 'timber');       // Archivist Cottage
          this.buildCottage(11, 3, 4, 'terracotta', 'stone'); // Honey Bakery
          this.buildCottage(4, 18, 4, 'slate', 'stone');      // Guard Garrison
          this.putTile('tt_0095', 9, 19, 3); // Archery target
          this.putTile('tt_0106', 9, 20, 3); // Logs
          this.addSolidBox(9, 19, 1, 2);

          // Fenced Flower Garden (Cols 12..16, Rows 16..19)
          for (let c = 12; c <= 16; c++) {
            for (let r = 16; r <= 19; r++) {
              const isEdge = c === 12 || c === 16 || r === 16 || r === 19;
              if (isEdge) {
                if (r === 16 && c === 14) continue; // garden entrance
                const fKey =
                  r === 16 && c === 12
                    ? '0044'
                    : r === 16 && c === 16
                      ? '0046'
                      : r === 19 && c === 12
                        ? '0068'
                        : r === 19 && c === 16
                          ? '0070'
                          : r === 16 || r === 19
                            ? '0045'
                            : '0059';
                this.putTile(`tt_${fKey}`, c, r, 3);
                this.addSolidBox(c, r, 1, 1);
              } else {
                this.putTile((c + r) % 2 === 0 ? 'tt_0002' : 'tt_0029', c, r, 1);
              }
            }
          }

          // 5. Silverbrook River (Cols 20..22) + Wooden Bridge (Rows 11..12) + Water Shimmer
          for (let r = 1; r < ROWS - 1; r++) {
            const isBridge = r === 11 || r === 12;
            for (let c = 20; c <= 22; c++) {
              const wKey = c === 20 ? 'ru_0197' : c === 22 ? 'ru_0199' : 'ru_0198';
              this.putTile(wKey, c, r, 1);
              if (isBridge) {
                const plank = c === 20 ? 'ru_0382' : c === 22 ? 'ru_0384' : 'ru_0383';
                this.putTile(plank, c, r, 2);
                if (r === 11) {
                  this.putTile('tt_0081', c, r - 1, 3); // top bridge rail
                }
              } else {
                this.addSolidBox(c, r, 1, 1);
                if ((r * 3 + c) % 4 === 0) {
                  const shimmer = this.add
                    .rectangle(c * TILE + 16, r * TILE + 16, 10, 3, 0xe0f2fe, 0.55)
                    .setDepth(2);
                  this.tweens.add({
                    targets: shimmer,
                    x: shimmer.x + 6,
                    alpha: 0.15,
                    duration: 1200 + (r % 3) * 250,
                    yoyo: true,
                    repeat: -1,
                  });
                }
              }
            }
          }
          // Bridge bank edges
          this.putTile('tt_0081', 20, 13, 3);
          this.putTile('tt_0081', 21, 13, 3);
          this.putTile('tt_0081', 22, 13, 3);
          this.addSolidBox(20, 10, 3, 1);
          this.addSolidBox(20, 13, 3, 1);

          // 6. Lantern Street Lamps with Warm Radial Glow
          const lampSpots = [
            [7, 10],
            [15, 10],
            [19, 10],
            [23, 10],
            [34, 10],
          ];
          for (const [lc, lr] of lampSpots) {
            this.putTile('ru_0169', lc, lr - 1, 4);
            this.putTile('ru_0196', lc, lr, 4);
            this.addSolidBox(lc, lr, 1, 1);
            const glow = this.add
              .image(lc * TILE + 16, (lr - 1) * TILE + 12, 'soft_glow')
              .setScale(1.8)
              .setBlendMode(Phaser.BlendModes.ADD)
              .setAlpha(0.5)
              .setDepth(8);
            this.tweens.add({
              targets: glow,
              alpha: 0.28,
              scale: 1.55,
              duration: 1100 + lc * 30,
              yoyo: true,
              repeat: -1,
            });
          }

          // 7. Perimeter Trees & Whispering Forest Multi-Tile Canopies
          for (let c = 0; c < COLS; c++) {
            this.putTile(c % 3 === 0 ? 'tt_0016' : 'tt_0004', c, 0, 3);
            this.putTile(c % 3 === 0 ? 'tt_0015' : 'tt_0028', c, ROWS - 1, 3);
            this.addSolidBox(c, 0, 1, 1);
            this.addSolidBox(c, ROWS - 1, 1, 1);
          }
          for (let r = 1; r < ROWS - 1; r++) {
            this.putTile(r % 2 === 0 ? 'tt_0004' : 'tt_0003', 0, r, 3);
            this.putTile(r % 2 === 0 ? 'tt_0028' : 'tt_0027', COLS - 1, r, 3);
            this.addSolidBox(0, r, 1, 1);
            this.addSolidBox(COLS - 1, r, 1, 1);
          }

          this.buildForestCanopy(24, 2, false);
          this.buildForestCanopy(30, 2, true);
          this.buildForestCanopy(24, 15, true);
          this.buildForestCanopy(30, 14, false);
          for (const [tc, tr, tk] of [
            [18, 3, 'tt_0016'],
            [18, 6, 'tt_0005'],
            [18, 16, 'tt_0015'],
            [29, 9, 'tt_0004'],
            [33, 8, 'tt_0028'],
            [32, 22, 'tt_0005'],
          ] as Array<[number, number, string]>) {
            this.putTile(tk, tc, tr, 3);
            this.addSolidBox(tc, tr, 1, 1);
          }

          // Whispering Forest Fireflies
          for (let i = 0; i < 16; i++) {
            const fx = Phaser.Math.Between(24 * TILE, 35 * TILE);
            const fy = Phaser.Math.Between(3 * TILE, 22 * TILE);
            const ff = this.add.circle(fx, fy, 2.5, 0xfef08a, 0.85).setDepth(9);
            this.tweens.add({
              targets: ff,
              x: fx + Phaser.Math.Between(-24, 24),
              y: fy + Phaser.Math.Between(-20, 20),
              alpha: 0.15,
              duration: 1600 + (i % 5) * 350,
              yoyo: true,
              repeat: -1,
            });
          }

          // 8. Ancient Dungeon Courtyard & 2-Tile Grand Stone Gate (Cols 35..42)
          for (let c = 36; c <= 41; c++) {
            this.putTile('td_0040', c, 4, 2);
            this.putTile('td_0040', c, 21, 2);
            this.addSolidBox(c, 4, 1, 1);
            this.addSolidBox(c, 21, 1, 1);
          }
          // Grand 2-tile Dungeon Entrance Archway at (39..40, 7..8)
          this.putTile('tt_0111', 39, 7, 3);
          this.putTile('tt_0112', 40, 7, 3);
          this.putTile('tt_0123', 39, 8, 3);
          this.putTile('tt_0124', 40, 8, 3);
          this.addSolidBox(39, 7, 2, 2);

          // Left & Right Lore Runes flanking the Dungeon Archway
          const runeLeft = this.putTile('td_0064', 37, 8, 3);
          this.addSolidBox(37, 8, 1, 1);
          const runeRight = this.putTile('td_0065', 42, 8, 3);
          this.addSolidBox(42, 8, 1, 1);
          this.pickups.push(
            { id: 'rune_left', kind: 'rune_left', sprite: runeLeft, x: runeLeft.x, y: runeLeft.y, used: false },
            { id: 'rune_right', kind: 'rune_right', sprite: runeRight, x: runeRight.x, y: runeRight.y, used: false }
          );

          // 9. Cohesive 16x16 Tiny Dungeon NPCs
          const spawnNpc = (
            id: string,
            label: string,
            key: string,
            c: number,
            r: number,
            badgeText = '!'
          ) => {
            const x = c * TILE + TILE / 2;
            const y = r * TILE + TILE / 2;
            this.add.ellipse(x, y + 12, 20, 7, 0x000000, 0.3).setDepth(4);
            const sp = this.add.sprite(x, y, key).setDisplaySize(30, 30).setDepth(5);
            this.tweens.add({
              targets: sp,
              y: y - 2,
              duration: 720,
              yoyo: true,
              repeat: -1,
              ease: 'Sine.easeInOut',
            });
            this.add
              .text(x, y - 24, label, {
                fontFamily: 'sans-serif',
                fontSize: '10px',
                fontStyle: 'bold',
                color: '#fef08a',
                backgroundColor: '#0f172acc',
                padding: { x: 4, y: 1 },
              })
              .setOrigin(0.5)
              .setDepth(8);
            const badge = this.add
              .text(x, y - 38, badgeText, {
                fontFamily: 'monospace',
                fontSize: '13px',
                fontStyle: 'bold',
                color: '#fbbf24',
              })
              .setOrigin(0.5)
              .setDepth(9);
            this.npcs.push({ id, label, sprite: sp, badge, baseY: y, x, y });
          };

          spawnNpc('elder', 'Elder Aldric', 'td_0084', 10, 11);
          spawnNpc('clara', 'Baker Clara', 'td_0099', 13, 7);
          spawnNpc('thorne', 'Capt. Thorne', 'td_0097', 18, 12);
          spawnNpc('finn', 'Merchant Finn', 'td_0111', 15, 9, '$');
          spawnNpc('lyra', 'Scholar Lyra', 'td_0100', 34, 12);

          // 10. Discoverable Herbs, Honey, Clue Chests & Grand Vault Chest
          const addPickup = (
            id: string,
            kind: VillageScene['pickups'][number]['kind'],
            tex: string,
            c: number,
            r: number
          ) => {
            const x = c * TILE + TILE / 2;
            const y = r * TILE + TILE / 2;
            const sp = this.add.image(x, y, tex).setDisplaySize(28, 28).setDepth(4);
            this.tweens.add({
              targets: sp,
              y: y - 3,
              duration: 900,
              yoyo: true,
              repeat: -1,
            });
            this.pickups.push({ id, kind, sprite: sp, x, y, used: false });
          };

          addPickup('chest_river', 'chest_river', 'td_0089', 23, 5);
          addPickup('herb_1', 'herb', 'td_0114', 27, 4);
          addPickup('herb_2', 'herb', 'td_0114', 32, 18);
          addPickup('honey_1', 'honey', 'td_0113', 28, 21);
          addPickup('chest_dispatch', 'chest_dispatch', 'td_0089', 31, 6);
          addPickup('chest_vault', 'chest_vault', 'td_0089', 41, 16);

          // 11. Animated Tiny Dungeon Monsters (Slimes, Spiders, Bats, Ghosts, Cyclops Warden)
          this.monsters = this.physics.add.group();
          const mSpecs: Array<{
            id: string;
            key: string;
            c: number;
            r: number;
            hp: number;
            spd: number;
            scale: number;
            isWarden?: boolean;
          }> = [
            { id: 'slime_1', key: 'td_0108', c: 25, r: 10, hp: 50, spd: 58, scale: 30 },
            { id: 'spider_1', key: 'td_0122', c: 28, r: 7, hp: 60, spd: 72, scale: 30 },
            { id: 'bat_1', key: 'td_0120', c: 29, r: 16, hp: 45, spd: 82, scale: 30 },
            { id: 'slime_2', key: 'td_0108', c: 32, r: 13, hp: 55, spd: 62, scale: 30 },
            { id: 'ghost_1', key: 'td_0121', c: 37, r: 12, hp: 75, spd: 68, scale: 32 },
            { id: 'warden_1', key: 'td_0109', c: 40, r: 14, hp: 140, spd: 78, scale: 42, isWarden: true },
          ];
          for (const ms of mSpecs) {
            const m = this.monsters.create(
              ms.c * TILE + TILE / 2,
              ms.r * TILE + TILE / 2,
              ms.key
            ) as Phaser.Physics.Arcade.Sprite;
            m.setDisplaySize(ms.scale, ms.scale).setDepth(5).setCollideWorldBounds(true);
            (m.body as Phaser.Physics.Arcade.Body).setSize(12, 12).setOffset(2, 2);
            m.setData('hp', ms.hp);
            m.setData('spd', ms.spd);
            m.setData('isWarden', Boolean(ms.isWarden));
            m.setData('dirX', ms.spd);
            m.setData('dirY', ms.spd * 0.6);
            this.tweens.add({
              targets: m,
              scaleY: m.scaleY * 1.1,
              duration: 420,
              yoyo: true,
              repeat: -1,
            });
          }

          // 12. Cohesive Hero Knight (td_0098) + Shadow + Smooth Camera Follow
          this.playerShadow = this.add.ellipse(368, 348, 22, 8, 0x000000, 0.35).setDepth(5);
          this.player = this.physics.add.sprite(368, 336, 'td_0098');
          this.player.setDisplaySize(30, 30).setDepth(6).setCollideWorldBounds(true);
          (this.player.body as Phaser.Physics.Arcade.Body).setSize(11, 11).setOffset(2.5, 4);
          this.cameras.main.startFollow(this.player, true, 0.14, 0.14);

          this.physics.add.collider(this.player, this.obstacles);
          this.physics.add.collider(this.monsters, this.obstacles);
          this.physics.add.overlap(this.player, this.monsters, (_p, mObj) => {
            if (this.time.now < this.invulnUntil || this.time.now < this.dashUntil) return;
            this.invulnUntil = this.time.now + 950;
            this.cameras.main.shake(120, 0.008);
            playSfxRef.current('hurt');
            const m = mObj as Phaser.Physics.Arcade.Sprite;
            const dmg = m.getData('isWarden') ? 2 : 1;
            setHp((h) => {
              const next = h - dmg;
              if (next <= 0) {
                // Safe respawn at Town Square Fountain
                this.player.setPosition(368, 368);
                showToastBanner('Hiệp sĩ đã hồi sinh tại Quảng Trường!');
                return 6;
              }
              return next;
            });
          });

          this.cursors = this.input.keyboard!.createCursorKeys();
          this.keys = {
            w: this.input.keyboard!.addKey('W', false),
            a: this.input.keyboard!.addKey('A', false),
            s: this.input.keyboard!.addKey('S', false),
            d: this.input.keyboard!.addKey('D', false),
            e: this.input.keyboard!.addKey('E', false),
            f: this.input.keyboard!.addKey('F', false),
            j: this.input.keyboard!.addKey('J', false),
            k: this.input.keyboard!.addKey('K', false),
            l: this.input.keyboard!.addKey('L', false),
            space: this.input.keyboard!.addKey('SPACE', false),
            shift: this.input.keyboard!.addKey('SHIFT', false),
          };

          bridgeRef.current = {
            setPaused: (p) => {
              this.paused = p;
              this.physics.world.isPaused = p;
              if (this.input.keyboard) {
                this.input.keyboard.enabled = !p;
              }
            },
            setTouch: (k, v) => {
              this.touch[k] = v;
            },
            teleportOrReload: (st) => {
              this.player.setPosition(st.playerX || 368, st.playerY || 336);
              this.hasAetherBlade = st.equippedWeapon === 'Aether Blade';
              this.hasSwiftBoots = (st.inventory || []).includes('Swift Boots');
              this.hasNova = (st.unlockedSkills || []).includes('Arcane Nova');
              for (const pid of st.openedPickups || []) {
                const pk = this.pickups.find((p) => p.id === pid);
                if (pk) {
                  pk.used = true;
                  if (pk.kind.startsWith('chest')) pk.sprite.setTexture('td_0091');
                  else pk.sprite.setVisible(false);
                }
              }
            },
            syncLoadout: (weapon, swift, nova) => {
              this.hasAetherBlade = weapon === 'Aether Blade';
              this.hasSwiftBoots = swift;
              this.hasNova = nova;
            },
          };
        }

        private damageMonster(m: Phaser.Physics.Arcade.Sprite, dmg: number) {
          const nextHp = Number(m.getData('hp') || 0) - dmg;
          m.setData('hp', nextHp);
          m.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
          this.time.delayedCall(90, () => {
            if (m.active) m.clearTint();
          });
          playSfxRef.current('hit');
          const txt = this.add
            .text(m.x, m.y - 18, `-${dmg}`, {
              fontFamily: 'monospace',
              fontSize: '12px',
              fontStyle: 'bold',
              color: '#fde047',
            })
            .setOrigin(0.5)
            .setDepth(12);
          this.tweens.add({
            targets: txt,
            y: m.y - 42,
            alpha: 0,
            duration: 420,
            onComplete: () => txt.destroy(),
          });

          if (nextHp <= 0) {
            const isWarden = Boolean(m.getData('isWarden'));
            m.destroy();
            setScore((s) => s + (isWarden ? 180 : 65));
            setGold((g) => g + (isWarden ? 60 : 15));
            setQuests((prev) => {
              const nextDefeated = prev.monstersDefeated + 1;
              return {
                ...prev,
                monstersDefeated: nextDefeated,
                wardenDefeated: prev.wardenDefeated || isWarden,
                q3_forest_guard:
                  prev.q3_forest_guard === 'clear_crossing' &&
                  nextDefeated >= 4 &&
                  invRef.current.includes('Dispatch Scroll')
                    ? 'ready_turn_in'
                    : prev.q3_forest_guard,
              };
            });
            if (isWarden) showToastBanner('Đã hạ gục Cyclops Warden! Đọc 2 Bia Cổ Ngữ hoặc quay lại gặp Lyra!');
          }
        }

        private doAttack(time: number) {
          if (time < this.nextAttackAt) return;
          this.nextAttackAt = time + 290;
          playSfxRef.current('slash');
          const slash = this.add
            .image(this.player.x + this.facingX * 24, this.player.y + this.facingY * 24, 'td_0107')
            .setDisplaySize(28, 28)
            .setDepth(7)
            .setTint(this.hasAetherBlade ? 0x38bdf8 : 0xffffff);
          this.tweens.add({
            targets: slash,
            angle: (this.facingX >= 0 ? 1 : -1) * 110,
            alpha: 0,
            duration: 180,
            onComplete: () => slash.destroy(),
          });

          const dmg = this.hasAetherBlade ? 42 : 24;
          this.monsters.getChildren().forEach((obj) => {
            const m = obj as Phaser.Physics.Arcade.Sprite;
            if (m.active && Phaser.Math.Distance.Between(this.player.x, this.player.y, m.x, m.y) < 62) {
              this.damageMonster(m, dmg);
            }
          });
        }

        private doNova(time: number) {
          if (!this.hasNova || time < this.nextNovaAt) return;
          this.nextNovaAt = time + 3500;
          playSfxRef.current('nova');
          this.cameras.main.shake(110, 0.006);
          const ring = this.add.circle(this.player.x, this.player.y, 14, 0xa855f7, 0.45).setDepth(8);
          this.tweens.add({
            targets: ring,
            scale: 5.2,
            alpha: 0,
            duration: 360,
            onComplete: () => ring.destroy(),
          });
          this.monsters.getChildren().forEach((obj) => {
            const m = obj as Phaser.Physics.Arcade.Sprite;
            if (m.active && Phaser.Math.Distance.Between(this.player.x, this.player.y, m.x, m.y) < 105) {
              this.damageMonster(m, 55);
            }
          });
        }

        private doDash(time: number) {
          if (time < this.nextDashAt) return;
          this.nextDashAt = time + 1400;
          this.dashUntil = time + 170;
          playSfxRef.current('dash');
          const body = this.player.body as Phaser.Physics.Arcade.Body;
          const dx = this.facingX === 0 && this.facingY === 0 ? 1 : this.facingX;
          body.setVelocity(dx * 390, this.facingY * 390);
          const ghost = this.add.image(this.player.x, this.player.y, 'td_0098').setDisplaySize(30, 30).setAlpha(0.5).setTint(0x38bdf8).setDepth(5);
          this.tweens.add({ targets: ghost, alpha: 0, duration: 220, onComplete: () => ghost.destroy() });
        }

        private doInteract() {
          const nearNpc = this.npcs.find(
            (n) => Phaser.Math.Distance.Between(this.player.x, this.player.y, n.x, n.y) < 54
          );
          if (nearNpc) {
            openInteractRef.current(nearNpc.id);
            return;
          }

          const nearPick = this.pickups.find(
            (p) => !p.used && Phaser.Math.Distance.Between(this.player.x, this.player.y, p.x, p.y) < 50
          );
          if (!nearPick) return;

          if (nearPick.kind === 'plaque' || nearPick.kind === 'rune_left' || nearPick.kind === 'rune_right') {
            openInteractRef.current(nearPick.id);
            return;
          }

          nearPick.used = true;
          setOpenedPickups((prev) => (prev.includes(nearPick.id) ? prev : [...prev, nearPick.id]));
          playSfxRef.current('pickup');

          if (nearPick.kind === 'herb') {
            nearPick.sprite.setVisible(false);
            setInventory((prev) => [...prev, 'Wild Mint Herb']);
            setScore((s) => s + 45);
            addClue('Wild Mint Herb: "Fragrant green forest leaf used in festival loaves."');
            setQuests((prev) => {
              const nh = prev.herbsCollected + 1;
              return {
                ...prev,
                herbsCollected: nh,
                q2_bakery_synthesis:
                  prev.q2_bakery_synthesis === 'gather_ingredients' && nh >= 2 && prev.honeyCollected
                    ? 'ready_turn_in'
                    : prev.q2_bakery_synthesis,
              };
            });
            showToastBanner('Nhặt được Wild Mint Herb!');
          } else if (nearPick.kind === 'honey') {
            nearPick.sprite.setVisible(false);
            setInventory((prev) => [...prev, 'Golden Honey Jar']);
            setScore((s) => s + 55);
            addClue('Golden Honey Jar: "Sweet golden nectar gathered in the Whispering Forest."');
            setQuests((prev) => ({
              ...prev,
              honeyCollected: true,
              q2_bakery_synthesis:
                prev.q2_bakery_synthesis === 'gather_ingredients' && prev.herbsCollected >= 2
                  ? 'ready_turn_in'
                  : prev.q2_bakery_synthesis,
            }));
            showToastBanner('Nhặt được Golden Honey Jar!');
          } else if (nearPick.kind === 'chest_river') {
            nearPick.sprite.setTexture('td_0091');
            setInventory((prev) => (prev.includes('Riverside Note') ? prev : [...prev, 'Riverside Note']));
            setGold((g) => g + 50);
            setScore((s) => s + 80);
            addClue('Riverside Chest Note: "It flows eastward past the Wooden Bridge."');
            showToastBanner('Mở Rương Ven Sông: +50 Gold & Manh mối!');
          } else if (nearPick.kind === 'chest_dispatch') {
            nearPick.sprite.setTexture('td_0091');
            setInventory((prev) => (prev.includes('Dispatch Scroll') ? prev : [...prev, 'Dispatch Scroll']));
            setGold((g) => g + 45);
            setScore((s) => s + 90);
            addClue('Dispatch Scroll: "Order: RE-IN-FORCE the bridge perimeter immediately."');
            setQuests((prev) => ({
              ...prev,
              q3_forest_guard:
                prev.q3_forest_guard === 'clear_crossing' && prev.monstersDefeated >= 4
                  ? 'ready_turn_in'
                  : prev.q3_forest_guard,
            }));
            showToastBanner('Thu hồi Dispatch Scroll & +45 Gold!');
          } else if (nearPick.kind === 'chest_vault') {
            nearPick.sprite.setTexture('td_0091');
            setInventory((prev) => (prev.includes('Healing Potion') ? prev : [...prev, 'Healing Potion']));
            setGold((g) => g + 100);
            setScore((s) => s + 140);
            showToastBanner('Mở Rương Thánh Đường: +100 Gold & Healing Potion!');
          }
        }

        update(time: number) {
          if (this.paused) return;
          if (document.activeElement?.tagName === 'INPUT') return;
          const body = this.player.body as Phaser.Physics.Arcade.Body;
          if (time >= this.dashUntil) {
            let vx = 0;
            let vy = 0;
            const spd = this.hasSwiftBoots ? 215 : 170;
            if (this.cursors.left.isDown || this.keys.a.isDown || this.touch.left) vx -= spd;
            if (this.cursors.right.isDown || this.keys.d.isDown || this.touch.right) vx += spd;
            if (this.cursors.up.isDown || this.keys.w.isDown || this.touch.up) vy -= spd;
            if (this.cursors.down.isDown || this.keys.s.isDown || this.touch.down) vy += spd;
            if (vx !== 0 && vy !== 0) {
              vx *= 0.707;
              vy *= 0.707;
            }
            body.setVelocity(vx, vy);
            if (vx !== 0 || vy !== 0) {
              this.facingX = vx === 0 ? 0 : Math.sign(vx);
              this.facingY = vy === 0 ? 0 : Math.sign(vy);
              if (vx < 0) this.player.setFlipX(true);
              else if (vx > 0) this.player.setFlipX(false);
              this.player.setAngle(Math.sin(time * 0.02) * 5);
            } else {
              this.player.setAngle(0);
            }
          }
          this.playerShadow.setPosition(this.player.x, this.player.y + 12);
          playerPosRef.current = { x: Math.round(this.player.x), y: Math.round(this.player.y) };

          if (
            Phaser.Input.Keyboard.JustDown(this.keys.space) ||
            Phaser.Input.Keyboard.JustDown(this.keys.j) ||
            this.touch.attack
          ) {
            this.touch.attack = false;
            this.doAttack(time);
          }
          if (
            Phaser.Input.Keyboard.JustDown(this.keys.f) ||
            Phaser.Input.Keyboard.JustDown(this.keys.k) ||
            this.touch.skill
          ) {
            this.touch.skill = false;
            this.doNova(time);
          }
          if (
            Phaser.Input.Keyboard.JustDown(this.keys.shift) ||
            Phaser.Input.Keyboard.JustDown(this.keys.l) ||
            this.touch.dash
          ) {
            this.touch.dash = false;
            this.doDash(time);
          }
          if (Phaser.Input.Keyboard.JustDown(this.keys.e) || this.touch.interact) {
            this.touch.interact = false;
            this.doInteract();
          }

          // Monsters patrol & chase inside Forest / Dungeon zones
          this.monsters.getChildren().forEach((obj) => {
            const m = obj as Phaser.Physics.Arcade.Sprite;
            if (!m.active) return;
            const mb = m.body as Phaser.Physics.Arcade.Body;
            const spd = Number(m.getData('spd') || 60);
            const dist = Phaser.Math.Distance.Between(m.x, m.y, this.player.x, this.player.y);
            if (dist < 185 && this.player.x > 22 * TILE) {
              this.physics.moveToObject(m, this.player, spd);
            } else {
              if (mb.blocked.left || mb.blocked.right) m.setData('dirX', -Number(m.getData('dirX')));
              if (mb.blocked.up || mb.blocked.down) m.setData('dirY', -Number(m.getData('dirY')));
              mb.setVelocity(Number(m.getData('dirX')), Number(m.getData('dirY')));
            }
          });

          if (Math.floor(time / 160) !== Math.floor((time - 16) / 160)) {
            const col = this.player.x / TILE;
            setZoneName(
              col >= 35
                ? 'Ancient Dungeon Courtyard'
                : col >= 23
                  ? 'Whispering Forest Trail'
                  : col >= 19.5
                    ? 'Silverbrook Bridge'
                    : 'Aether Town Square'
            );
            setSkillCd({
              dash: Math.max(0, Math.ceil((this.nextDashAt - time) / 100) / 10),
              nova: Math.max(0, Math.ceil((this.nextNovaAt - time) / 100) / 10),
            });
            const npc = this.npcs.find(
              (n) => Phaser.Math.Distance.Between(this.player.x, this.player.y, n.x, n.y) < 54
            );
            const pick = this.pickups.find(
              (p) => !p.used && Phaser.Math.Distance.Between(this.player.x, this.player.y, p.x, p.y) < 50
            );
            const pickLabel =
              pick?.kind === 'plaque'
                ? 'Read Fountain Plaque'
                : pick?.kind === 'rune_left' || pick?.kind === 'rune_right'
                  ? 'Inspect Stone Rune'
                  : pick?.kind === 'herb'
                    ? 'Gather Wild Mint Herb'
                    : pick?.kind === 'honey'
                      ? 'Collect Golden Honey Jar'
                      : 'Open Treasure Chest';
            setNearPrompt(npc ? `[E] Talk to ${npc.label}` : pick ? `[E] ${pickLabel}` : null);
          }
        }
      }

      gameInstance = new Phaser.Game({
        type: Phaser.AUTO,
        parent: hostRef.current,
        width: 800,
        height: 450,
        pixelArt: true,
        roundPixels: true,
        backgroundColor: '#1b2e22',
        scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
        physics: { default: 'arcade', arcade: { gravity: { x: 0, y: 0 }, debug: false } },
        scene: [VillageScene],
      });
    };

    void boot();

    const onVisibility = () => {
      if (document.hidden && bridgeRef.current) {
        bridgeRef.current.setPaused(true);
        setPaused(true);
      }
    };
    document.addEventListener('visibilitychange', onVisibility);

    return () => {
      destroyed = true;
      document.removeEventListener('visibilitychange', onVisibility);
      bridgeRef.current = null;
      if (gameInstance) gameInstance.destroy(true);
    };
  }, [addClue, showToastBanner]);

  const handleSave = async () => {
    const payload: VillageSaveState = {
      hp,
      maxHp,
      gold,
      score,
      inventory,
      equippedWeapon,
      equippedRelic,
      unlockedSkills,
      quests,
      openedPickups,
      playerX: playerPosRef.current.x,
      playerY: playerPosRef.current.y,
    };
    await saveGameState('aether_village', score, payload as unknown as Record<string, unknown>);
    setSavedExists(payload);
    setSaveMsg('Đã lưu hành trình Aether Village!');
    window.setTimeout(() => setSaveMsg(''), 2500);
  };

  const handleLoad = () => {
    if (!savedExists) return;
    setHp(savedExists.hp);
    setMaxHp(savedExists.maxHp);
    setGold(savedExists.gold);
    setScore(savedExists.score);
    setInventory(savedExists.inventory || ['Oak Staff']);
    setEquippedWeapon(savedExists.equippedWeapon || 'Oak Staff');
    setEquippedRelic(savedExists.equippedRelic || 'None');
    setUnlockedSkills(savedExists.unlockedSkills || ['Slash', 'Wind Dash']);
    setQuests(savedExists.quests || DEFAULT_QUESTS);
    setOpenedPickups(savedExists.openedPickups || []);
    bridgeRef.current?.teleportOrReload(savedExists);
    setSaveMsg('Đã nạp dữ liệu đã lưu!');
    window.setTimeout(() => setSaveMsg(''), 2500);
  };

  const handleSynthesisSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!dialogue?.synthesis) return;
    const norm = normalizeAnswer(synthInput);
    const ok = dialogue.synthesis.acceptedAnswers.some((ans) => normalizeAnswer(ans) === norm);
    if (ok) {
      setSynthError('');
      dialogue.synthesis.onSolved(norm);
    } else {
      setSynthError('Chưa khớp manh mối! Hãy đọc kỹ gợi ý và các manh mối đã thu thập bên dưới.');
    }
  };

  const completedCount = [
    quests.q1_well_riddle === 'completed',
    quests.q2_bakery_synthesis === 'completed',
    quests.q3_forest_guard === 'completed',
    quests.q4_dungeon_cipher === 'completed',
  ].filter(Boolean).length;

  return (
    <div className="space-y-3" data-testid="aether-village-game">
      <div className="aurora-glass flex flex-wrap items-center justify-between gap-2 rounded-2xl p-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white/80 px-3 py-1.5 font-bold hover:bg-white dark:bg-slate-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Thư viện
          </button>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-3 py-1 font-extrabold text-emerald-700 dark:text-emerald-300">
            <Compass className="h-3.5 w-3.5" /> Aether Village Chronicles · {zoneName}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowBag((b) => !b)}
            className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 font-bold text-white"
          >
            <Backpack className="h-3.5 w-3.5" /> Túi đồ ({inventory.length})
          </button>
          {savedExists && (
            <button
              type="button"
              onClick={handleLoad}
              className="inline-flex items-center gap-1 rounded-xl bg-amber-500 px-3 py-1.5 font-bold text-slate-950"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Nạp bản lưu
            </button>
          )}
          <button
            type="button"
            onClick={() => void handleSave()}
            className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 font-bold text-white"
          >
            <Save className="h-3.5 w-3.5" /> Lưu
          </button>
          <button
            type="button"
            onClick={() => {
              const next = !paused;
              setPaused(next);
              bridgeRef.current?.setPaused(next);
            }}
            className="inline-flex items-center gap-1 rounded-xl bg-white/80 px-3 py-1.5 font-bold dark:bg-slate-800"
          >
            {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {paused ? 'Tiếp tục' : 'Tạm dừng'}
          </button>
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            className="rounded-xl bg-white/80 p-1.5 dark:bg-slate-800"
          >
            {muted ? <VolumeX className="h-4 w-4 text-slate-400" /> : <Volume2 className="h-4 w-4 text-emerald-500" />}
          </button>
        </div>
      </div>

      {saveMsg && <div className="text-xs font-bold text-emerald-500">{saveMsg}</div>}
      {xpNotice && <div className="text-xs font-extrabold text-amber-400">{xpNotice}</div>}

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        {/* Phaser Viewport */}
        <div className="relative overflow-hidden rounded-2xl border border-slate-700/80 bg-slate-950 shadow-2xl lg:col-span-9">
          {/* Top Status + Skills HUD */}
          <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex flex-wrap items-center justify-between gap-2 p-2.5">
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-950/85 px-3 py-1.5 text-xs text-white backdrop-blur-sm">
              <Heart className="h-4 w-4 fill-rose-500 text-rose-500" />
              <span className="font-mono font-bold">
                {hp}/{maxHp}
              </span>
              <span className="text-amber-300">· {gold} Gold</span>
              <span className="text-sky-300">· {score} pts</span>
              <span className="hidden sm:inline text-emerald-300">· {equippedWeapon}</span>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="rounded-lg bg-slate-950/85 px-2.5 py-1 text-[10px] font-bold text-sky-300">
                <Wind className="mr-1 inline h-3 w-3" />
                Dash {skillCd.dash > 0 ? `${skillCd.dash}s` : 'Ready'}
              </span>
              <span
                className={`rounded-lg bg-slate-950/85 px-2.5 py-1 text-[10px] font-bold ${
                  unlockedSkills.includes('Arcane Nova') ? 'text-purple-300' : 'text-slate-500'
                }`}
              >
                <Flame className="mr-1 inline h-3 w-3" />
                Nova {unlockedSkills.includes('Arcane Nova') ? (skillCd.nova > 0 ? `${skillCd.nova}s` : 'Ready') : 'Locked'}
              </span>
              <span className="rounded-xl bg-slate-950/85 px-3 py-1 text-[11px] font-bold text-emerald-300">
                Nhiệm vụ: {completedCount}/4
              </span>
            </div>
          </div>

          {worldBanner && (
            <div className="pointer-events-none absolute inset-x-0 top-14 z-10 flex justify-center">
              <div className="rounded-full border border-amber-400/50 bg-slate-950/90 px-4 py-1 text-xs font-extrabold text-amber-200 shadow-lg">
                {worldBanner}
              </div>
            </div>
          )}

          {nearPrompt && !dialogue && (
            <div className="pointer-events-none absolute inset-x-0 bottom-4 z-10 flex justify-center">
              <div className="rounded-xl border border-emerald-400/50 bg-slate-950/90 px-3.5 py-1.5 text-xs font-extrabold text-emerald-200">
                {nearPrompt}
              </div>
            </div>
          )}

          <div
            ref={hostRef}
            className="aspect-[16/9] w-full [&>canvas]:mx-auto [&>canvas]:block"
            style={{ imageRendering: 'pixelated' }}
          />

          {/* Branching Dialogue & English Clue Synthesis Modal */}
          {dialogue && (
            <div className="absolute inset-0 z-20 flex items-end justify-center bg-slate-950/65 p-4">
              <div className="w-full max-w-2xl space-y-3 rounded-2xl border border-emerald-400/40 bg-slate-900 p-4 text-slate-100 shadow-2xl">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <MessageCircle className="h-4 w-4 text-emerald-400" />
                    <span className="text-sm font-black text-emerald-300">{dialogue.speaker}</span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                      {dialogue.role}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowViHint((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-[10px] font-bold text-amber-300"
                  >
                    <HelpCircle className="h-3 w-3" /> {showViHint ? 'Ẩn gợi ý VI' : 'Hiện gợi ý VI'}
                  </button>
                </div>

                <p className="text-xs leading-relaxed text-white sm:text-sm">{dialogue.textEn}</p>
                {showViHint && (
                  <p className="rounded-xl bg-slate-950/70 px-3 py-1.5 text-[11px] text-amber-200/90">
                    Gợi ý VI: {dialogue.hintVi}
                  </p>
                )}

                {dialogue.synthesis && (
                  <form onSubmit={handleSynthesisSubmit} className="space-y-2.5 rounded-xl border border-indigo-400/35 bg-slate-950/75 p-3">
                    <div className="flex items-center gap-1.5 text-xs font-extrabold text-sky-300">
                      <BookOpen className="h-3.5 w-3.5" />
                      <span>{dialogue.synthesis.promptEn}</span>
                    </div>
                    {dialogue.synthesis.discoveredClues.length > 0 && (
                      <div className="space-y-1 rounded-lg bg-slate-900/80 p-2 text-[11px] text-emerald-200">
                        <div className="font-bold text-emerald-400">Manh mối đã thu thập:</div>
                        {dialogue.synthesis.discoveredClues.map((c, idx) => (
                          <div key={idx}>• {c}</div>
                        ))}
                      </div>
                    )}
                    {showViHint && (
                      <div className="text-[11px] text-amber-300">{dialogue.synthesis.hintVi}</div>
                    )}
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={synthInput}
                        onChange={(e) => setSynthInput(e.target.value)}
                        placeholder={dialogue.synthesis.placeholder}
                        autoFocus
                        className="flex-1 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-bold text-white focus:border-emerald-400 focus:outline-none"
                      />
                      <button
                        type="submit"
                        className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-emerald-500"
                      >
                        Giải mã
                      </button>
                      <button
                        type="button"
                        onClick={closeDialogue}
                        className="rounded-xl bg-slate-800 px-3 py-2 text-xs font-bold text-slate-300"
                      >
                        Đóng
                      </button>
                    </div>
                    {synthError && <div className="text-[11px] font-bold text-rose-400">{synthError}</div>}
                  </form>
                )}

                {dialogue.options.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    {dialogue.options.map((opt, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => opt.onChoose()}
                        className="w-full rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-left text-xs font-bold hover:border-emerald-400 hover:bg-slate-700"
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Inventory, Equipment & Clues Drawer */}
          {showBag && (
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm">
              <div className="w-full max-w-md space-y-3 rounded-2xl border border-indigo-400/40 bg-slate-900 p-4 text-xs text-slate-100">
                <div className="flex items-center justify-between font-extrabold">
                  <span className="flex items-center gap-1.5 text-sm">
                    <Backpack className="h-4 w-4 text-indigo-400" /> Túi đồ, Trang bị &amp; Kỹ năng
                  </span>
                  <button type="button" onClick={() => setShowBag(false)} className="rounded bg-slate-800 px-2 py-1">
                    Đóng
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-950/70 p-2.5">
                  <div>
                    <div className="text-[10px] text-slate-400">Vũ khí</div>
                    <div className="font-bold text-sky-300">{equippedWeapon}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Thánh vật</div>
                    <div className="font-bold text-amber-300">{equippedRelic}</div>
                  </div>
                </div>
                <div className="max-h-44 space-y-1.5 overflow-y-auto">
                  {inventory.map((item, i) => (
                    <div key={`${item}-${i}`} className="flex items-center justify-between rounded-lg bg-slate-800 px-3 py-1.5">
                      <span className="font-bold">{item}</span>
                      {(item === 'Oak Staff' || item === 'Aether Blade') && (
                        <button
                          type="button"
                          onClick={() => {
                            setEquippedWeapon(item);
                            bridgeRef.current?.syncLoadout(
                              item,
                              inventory.includes('Swift Boots'),
                              unlockedSkills.includes('Arcane Nova')
                            );
                          }}
                          className="rounded bg-indigo-600 px-2 py-0.5 text-[10px] font-bold text-white"
                        >
                          {equippedWeapon === item ? 'Đang dùng' : 'Trang bị'}
                        </button>
                      )}
                      {(item === "Traveler's Honey Loaf" || item === 'Healing Potion') && (
                        <button
                          type="button"
                          onClick={() => {
                            setHp((h) => Math.min(maxHp, h + (item.includes('Loaf') ? 4 : 3)));
                            setInventory((prev) => prev.filter((_, idx) => idx !== i));
                          }}
                          className="rounded bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white"
                        >
                          Dùng (+HP)
                        </button>
                      )}
                    </div>
                  ))}
                </div>
                {quests.cluesDiscovered.length > 0 && (
                  <div className="space-y-1 rounded-xl bg-slate-950/70 p-2.5 text-[11px] text-emerald-200">
                    <div className="font-bold text-emerald-400">Sổ Manh Mối ({quests.cluesDiscovered.length}):</div>
                    <div className="max-h-24 space-y-1 overflow-y-auto">
                      {quests.cluesDiscovered.map((c, idx) => (
                        <div key={idx}>• {c}</div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Quest Journal & Controls */}
        <div className="aurora-glass space-y-3 rounded-2xl p-4 text-xs lg:col-span-3">
          <div className="flex items-center gap-1.5 font-extrabold">
            <ScrollText className="h-4 w-4 text-amber-500" />
            <span>Nhật ký Nhiệm vụ ({completedCount}/4)</span>
          </div>

          <div className="space-y-2">
            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2">
              <div className="flex items-center justify-between font-bold">
                <span>1. Fountain Riddle</span>
                {quests.q1_well_riddle === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q1_well_riddle === 'not_started'
                  ? 'Gặp Elder Aldric ở Quảng Trường.'
                  : quests.q1_well_riddle === 'seek_clues'
                    ? 'Đọc Bia Đá cạnh Giếng nước & Rương ven sông.'
                    : quests.q1_well_riddle === 'ready_turn_in'
                      ? 'Quay lại giải mã câu đố với Elder Aldric.'
                      : 'Hoàn thành! Nhận Scholar’s Lantern.'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2">
              <div className="flex items-center justify-between font-bold">
                <span>2. Clara’s Honey Loaf</span>
                {quests.q2_bakery_synthesis === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q2_bakery_synthesis === 'not_started'
                  ? 'Gặp Baker Clara ở Tiệm Bánh.'
                  : quests.q2_bakery_synthesis === 'gather_ingredients'
                    ? `Thảo mộc: ${quests.herbsCollected}/2 · Mật ong: ${quests.honeyCollected ? '1/1' : '0/1'} (Rừng Đông).`
                    : quests.q2_bakery_synthesis === 'ready_turn_in'
                      ? 'Gặp Clara để ghép công thức tiếng Anh.'
                      : 'Hoàn thành! Nhận Honey Loaf.'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2">
              <div className="flex items-center justify-between font-bold">
                <span>3. Bridge Guard</span>
                {quests.q3_forest_guard === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q3_forest_guard === 'not_started'
                  ? 'Gặp Captain Thorne gần Cầu Gỗ.'
                  : quests.q3_forest_guard === 'clear_crossing'
                    ? `Quái: ${Math.min(4, quests.monstersDefeated)}/4 · Scroll: ${inventory.includes('Dispatch Scroll') ? 'Có' : 'Tìm ở Trại Rừng'}.`
                    : quests.q3_forest_guard === 'ready_turn_in'
                      ? 'Giải mã mật thư với Captain Thorne.'
                      : 'Hoàn thành! Nhận Aether Blade.'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2">
              <div className="flex items-center justify-between font-bold">
                <span>4. Dungeon Cipher</span>
                {quests.q4_dungeon_cipher === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q4_dungeon_cipher === 'not_started'
                  ? 'Qua Cầu Gỗ gặp Scholar Lyra.'
                  : quests.q4_dungeon_cipher === 'explore_ruins'
                    ? `Hạ Cyclops (${quests.wardenDefeated ? 'Xong' : 'Chưa'}) & đọc 2 Bia Cổ Ngữ.`
                    : quests.q4_dungeon_cipher === 'ready_turn_in'
                      ? 'Ghép mật mã 2 từ cùng Scholar Lyra.'
                      : 'Hoàn thành! Mở khóa Arcane Nova.'}
              </p>
            </div>
          </div>

          <div className="border-t border-[var(--glass-border-subtle)] pt-2 text-[11px] text-[var(--glass-text-secondary)]">
            <strong>Phím:</strong> WASD/Mũi tên · <strong>E</strong> Tương tác · <strong>Space/J</strong> Chém ·{' '}
            <strong>Shift/L</strong> Dash · <strong>F/K</strong> Nova.
          </div>

          {/* Touch D-Pad + Combat Action Pad */}
          <div className="flex items-center justify-between gap-2 pt-1">
            <div className="grid grid-cols-3 gap-1">
              <div />
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('up', true)}
                onPointerUp={() => bridgeRef.current?.setTouch('up', false)}
                onPointerLeave={() => bridgeRef.current?.setTouch('up', false)}
                className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
              <div />
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('left', true)}
                onPointerUp={() => bridgeRef.current?.setTouch('left', false)}
                onPointerLeave={() => bridgeRef.current?.setTouch('left', false)}
                className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('down', true)}
                onPointerUp={() => bridgeRef.current?.setTouch('down', false)}
                onPointerLeave={() => bridgeRef.current?.setTouch('down', false)}
                className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white"
              >
                <ArrowDown className="h-4 w-4" />
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('right', true)}
                onPointerUp={() => bridgeRef.current?.setTouch('right', false)}
                onPointerLeave={() => bridgeRef.current?.setTouch('right', false)}
                className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white"
              >
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('interact', true)}
                className="flex h-10 items-center justify-center gap-1 rounded-xl bg-emerald-600 px-2.5 font-bold text-white"
              >
                <Sparkles className="h-3.5 w-3.5" /> Mở (E)
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('attack', true)}
                className="flex h-10 items-center justify-center gap-1 rounded-xl bg-rose-600 px-2.5 font-bold text-white"
              >
                <Swords className="h-3.5 w-3.5" /> Chém
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('dash', true)}
                className="flex h-10 items-center justify-center gap-1 rounded-xl bg-amber-500 px-2.5 font-bold text-slate-950"
              >
                <Shield className="h-3.5 w-3.5" /> Dash
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('skill', true)}
                className="flex h-10 items-center justify-center gap-1 rounded-xl bg-purple-600 px-2.5 font-bold text-white"
              >
                <Flame className="h-3.5 w-3.5" /> Nova
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PhaserAetherVillage;
