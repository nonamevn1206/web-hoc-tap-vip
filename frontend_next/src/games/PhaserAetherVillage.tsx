import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Backpack,
  CheckCircle2,
  Compass,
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
} from 'lucide-react';
import { loadGameState, saveGameState, submitGameXp } from './pixelGameData';

interface PhaserAetherVillageProps {
  cefr: string;
  sfxEnabled: boolean;
  onBackToHub: () => void;
  onStatsUpdated: () => void;
}

export interface QuestProgress {
  q1_chronicle: 'not_started' | 'find_page' | 'return_elder' | 'completed';
  q2_recipe: 'not_started' | 'gather_herbs' | 'return_clara' | 'completed';
  q3_crossing: 'not_started' | 'defeat_monsters' | 'return_thorne' | 'completed';
  herbsCollected: number;
  monstersDefeated: number;
}

export interface VillageSaveState {
  hp: number;
  maxHp: number;
  gold: number;
  score: number;
  inventory: string[];
  equippedWeapon: string;
  equippedRelic: string;
  quests: QuestProgress;
  playerX: number;
  playerY: number;
}

interface DialogueOption {
  label: string;
  nextNode?: string;
  correct?: boolean;
  rewardText?: string;
  onChoose?: () => void;
}

interface DialogueNode {
  speaker: string;
  role: string;
  textEn: string;
  hintVi: string;
  options: DialogueOption[];
}

const DEFAULT_QUESTS: QuestProgress = {
  q1_chronicle: 'not_started',
  q2_recipe: 'not_started',
  q3_crossing: 'not_started',
  herbsCollected: 0,
  monstersDefeated: 0,
};

export const PhaserAetherVillage: React.FC<PhaserAetherVillageProps> = ({
  cefr,
  sfxEnabled,
  onBackToHub,
  onStatsUpdated,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const bridgeRef = useRef<{
    setPaused: (p: boolean) => void;
    setTouch: (k: 'left' | 'right' | 'up' | 'down' | 'attack' | 'interact', v: boolean) => void;
    teleportOrReload: (st: VillageSaveState) => void;
    triggerAttackBoost: (hasAetherBlade: boolean) => void;
  } | null>(null);

  const [hp, setHp] = useState(6);
  const [maxHp, setMaxHp] = useState(6);
  const [gold, setGold] = useState(30);
  const [score, setScore] = useState(0);
  const [zoneName, setZoneName] = useState('Aether Village Square');
  const [nearPrompt, setNearPrompt] = useState<string | null>(null);
  const [inventory, setInventory] = useState<string[]>(['Wooden Staff']);
  const [equippedWeapon, setEquippedWeapon] = useState('Wooden Staff');
  const [equippedRelic, setEquippedRelic] = useState('None');
  const [quests, setQuests] = useState<QuestProgress>(DEFAULT_QUESTS);
  const [paused, setPaused] = useState(false);
  const [muted, setMuted] = useState(!sfxEnabled);
  const [showViHint, setShowViHint] = useState(true);
  const [showBag, setShowBag] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');
  const [xpNotice, setXpNotice] = useState('');
  const [savedExists, setSavedExists] = useState<VillageSaveState | null>(null);
  const [dialogue, setDialogue] = useState<DialogueNode | null>(null);

  const questsRef = useRef(quests);
  questsRef.current = quests;
  const invRef = useRef(inventory);
  invRef.current = inventory;
  const playerPosRef = useRef({ x: 320, y: 420 });
  const startTimeRef = useRef(Date.now());
  const syncedQuestsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    void loadGameState<VillageSaveState>('aether_village').then((res) => {
      if (res.found && res.state && res.state.quests) {
        setSavedExists(res.state);
      }
    });
  }, []);

  const syncQuestXp = useCallback(
    async (questKey: string, bonusScore: number) => {
      if (syncedQuestsRef.current.has(questKey)) return;
      syncedQuestsRef.current.add(questKey);
      const completedCount = [
        questsRef.current.q1_chronicle === 'completed',
        questsRef.current.q2_recipe === 'completed',
        questsRef.current.q3_crossing === 'completed',
      ].filter(Boolean).length;
      const res = await submitGameXp({
        mode: 'aether_village',
        score: bonusScore,
        correct: Math.max(1, completedCount),
        total: 3,
        maxCombo: Math.max(1, questsRef.current.monstersDefeated),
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

  const openNpcDialogue = useCallback((npcId: string) => {
    bridgeRef.current?.setPaused(true);
    setPaused(true);
    const q = questsRef.current;

    if (npcId === 'elder') {
      if (q.q1_chronicle === 'not_started') {
        setDialogue({
          speaker: 'Elder Aldric',
          role: 'Village Archivist',
          textEn:
            '"Welcome, young traveler! A page from our Village Chronicle blew into the Eastern Wilds. Could you help recover it?"',
          hintVi: 'Chào nhà lữ hành! Một trang sử làng đã bay vào Rừng Đông. Bạn có thể giúp tìm lại không?',
          options: [
            {
              label: '"Of course! Where should I look first?"',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q1_chronicle: 'find_page' }));
                setInventory((prev) => (prev.includes('Ancient Map') ? prev : [...prev, 'Ancient Map']));
                setScore((s) => s + 50);
                setDialogue({
                  speaker: 'Elder Aldric',
                  role: 'Village Archivist',
                  textEn:
                    '"Bless you! Take this Ancient Map. Cross the east fence into the Wild Zone and open the glowing Rune Chest."',
                  hintVi: 'Hãy cầm Bản đồ Cổ này, băng qua hàng rào phía Đông vào Khu Hoang Dã và mở Rương Cổ Ngữ.',
                  options: [{ label: '"I am on my way!"', onChoose: () => closeDialogue() }],
                });
              },
            },
            {
              label: '"Sorry, I am busy right now."',
              onChoose: () => closeDialogue(),
            },
          ],
        });
      } else if (q.q1_chronicle === 'find_page') {
        setDialogue({
          speaker: 'Elder Aldric',
          role: 'Village Archivist',
          textEn: '"Have you found the Chronicle Page in the Eastern Wild Chest yet?"',
          hintVi: 'Bạn đã tìm thấy Trang Sử Làng trong Rương ở Khu Hoang Dã phía Đông chưa?',
          options: [{ label: '"Still searching—I will check the East Ruins."', onChoose: () => closeDialogue() }],
        });
      } else if (q.q1_chronicle === 'return_elder') {
        setDialogue({
          speaker: 'Elder Aldric',
          role: 'Village Archivist',
          textEn:
            '"Splendid! Look at the missing verb in the Chronicle: \'Wisdom will always ______ ignorance.\' Which word fits?"',
          hintVi: 'Tuyệt vời! Hãy chọn động từ tiếng Anh phù hợp: "Trí tuệ sẽ luôn vượt qua / chiến thắng sự thiếu hiểu biết."',
          options: [
            {
              label: 'overcome',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q1_chronicle: 'completed' }));
                setInventory((prev) => (prev.includes("Scholar's Lantern") ? prev : [...prev, "Scholar's Lantern"]));
                setEquippedRelic("Scholar's Lantern");
                setGold((g) => g + 120);
                setScore((s) => {
                  const next = s + 220;
                  void syncQuestXp('q1_chronicle', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Elder Aldric',
                  role: 'Village Archivist',
                  textEn: '"Exactly right! Accept this Scholar\'s Lantern and 120 Gold with our gratitude."',
                  hintVi: 'Chính xác! Hãy nhận Đèn Lồng Học Giả và 120 Vàng thay lời cảm ơn của cả làng.',
                  options: [{ label: '"Thank you, Elder!"', onChoose: () => closeDialogue() }],
                });
              },
            },
            {
              label: 'hesitate',
              onChoose: () =>
                setDialogue((d) =>
                  d
                    ? {
                        ...d,
                        textEn: '"Not quite—\'hesitate\' means to pause in doubt. Try the word meaning conquer or defeat!"',
                        hintVi: 'Chưa đúng — hãy chọn từ mang nghĩa "vượt qua / chinh phục".',
                      }
                    : null
                ),
            },
          ],
        });
      } else {
        setDialogue({
          speaker: 'Elder Aldric',
          role: 'Village Archivist',
          textEn: '"Our Village Chronicle shines brightly once more thanks to your dedication!"',
          hintVi: 'Cuốn sử làng đã tỏa sáng trở lại nhờ sự kiên trì của bạn!',
          options: [{ label: '"Glad to help!"', onChoose: () => closeDialogue() }],
        });
      }
      return;
    }

    if (npcId === 'clara') {
      if (q.q2_recipe === 'not_started') {
        setDialogue({
          speaker: 'Baker Clara',
          role: 'Village Bakery',
          textEn:
            '"Good morning! I am baking honey loaves for the festival, but I ran out of Wild Herbs. Could you gather 2 herbs in the East Wilds?"',
          hintVi: 'Chào buổi sáng! Tôi đang nướng bánh mật ong nhưng hết Thảo Mộc Rừng rồi. Bạn hái giúp 2 bụi ở Khu Hoang Dã nhé?',
          options: [
            {
              label: '"I would be happy to gather 2 Wild Herbs for you."',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q2_recipe: 'gather_herbs' }));
                closeDialogue();
              },
            },
            { label: '"Maybe later."', onChoose: () => closeDialogue() },
          ],
        });
      } else if (q.q2_recipe === 'gather_herbs' && q.herbsCollected < 2) {
        setDialogue({
          speaker: 'Baker Clara',
          role: 'Village Bakery',
          textEn: `"You have ${q.herbsCollected}/2 Wild Herbs so far. Look for the glowing red-capped herbs beyond the east fence!"`,
          hintVi: `Bạn mới có ${q.herbsCollected}/2 Thảo Mộc. Hãy tìm các lọ/cây thảo mộc đỏ ở phía Đông nhé!`,
          options: [{ label: '"On it!"', onChoose: () => closeDialogue() }],
        });
      } else if (q.q2_recipe !== 'completed') {
        setDialogue({
          speaker: 'Baker Clara',
          role: 'Village Bakery',
          textEn:
            '"Fresh herbs! Quick question before I bake: when asking politely in a café, which phrase sounds most natural?"',
          hintVi: 'Cảm ơn nhé! Khi gọi món lịch sự ở tiệm bánh/quán cà phê, câu nào tự nhiên nhất?',
          options: [
            {
              label: '"Could I please have a warm loaf of bread?"',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q2_recipe: 'completed' }));
                setInventory((prev) => (prev.includes("Traveler's Bread") ? prev : [...prev, "Traveler's Bread"]));
                setGold((g) => g + 100);
                setScore((s) => {
                  const next = s + 200;
                  void syncQuestXp('q2_recipe', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Baker Clara',
                  role: 'Village Bakery',
                  textEn: '"Polite and clear! Take this Traveler\'s Bread (heals HP in your bag) and 100 Gold!"',
                  hintVi: 'Rất lịch sự và chuẩn xác! Nhận Bánh Mì Lữ Hành (hồi máu trong Túi đồ) và 100 Vàng nhé!',
                  options: [{ label: '"Delicious, thank you!"', onChoose: () => closeDialogue() }],
                });
              },
            },
            {
              label: '"Give me bread immediately."',
              onChoose: () =>
                setDialogue((d) =>
                  d
                    ? {
                        ...d,
                        textEn: '"Oh! That sounds a bit demanding. Try starting with \'Could I please...\'!"',
                        hintVi: 'Câu đó hơi cộc lốc! Hãy thử dùng mẫu câu lịch sự "Could I please...".',
                      }
                    : null
                ),
            },
          ],
        });
      } else {
        setDialogue({
          speaker: 'Baker Clara',
          role: 'Village Bakery',
          textEn: '"The festival loaves smell wonderful! Stop by anytime you need provisions."',
          hintVi: 'Bánh lễ hội thơm nức mũi rồi! Ghé tiệm bất cứ lúc nào cần tiếp tế nhé.',
          options: [{ label: '"See you around, Clara!"', onChoose: () => closeDialogue() }],
        });
      }
      return;
    }

    if (npcId === 'thorne') {
      if (q.q3_crossing === 'not_started') {
        setDialogue({
          speaker: 'Captain Thorne',
          role: 'East Gate Warden',
          textEn:
            '"Halt, adventurer! Wild slimes and bats have overrun the East Crossing. Press [Space] or [J] to swing your weapon and clear 3 monsters!"',
          hintVi: 'Khoan đã! Slime và Dơi đang tràn vào Cổng Đông. Nhấn [Space] hoặc [J] để vung vũ khí hạ 3 quái vật nhé!',
          options: [
            {
              label: '"Count on me. I will secure the East Crossing."',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q3_crossing: 'defeat_monsters' }));
                closeDialogue();
              },
            },
            { label: '"I need to prepare first."', onChoose: () => closeDialogue() },
          ],
        });
      } else if (q.q3_crossing === 'defeat_monsters' && q.monstersDefeated < 3) {
        setDialogue({
          speaker: 'Captain Thorne',
          role: 'East Gate Warden',
          textEn: `"Status report: ${q.monstersDefeated}/3 wild monsters cleared. Stay sharp out there!"`,
          hintVi: `Tiến độ: đã hạ ${q.monstersDefeated}/3 quái vật ở Khu Hoang Dã. Cẩn thận nhé!`,
          options: [{ label: '"Back to patrol!"', onChoose: () => closeDialogue() }],
        });
      } else if (q.q3_crossing !== 'completed') {
        setDialogue({
          speaker: 'Captain Thorne',
          role: 'East Gate Warden',
          textEn:
            '"Impressive swordsmanship! Final tactical check: what does \'reinforce the perimeter\' mean?"',
          hintVi: 'Kiếm thuật rất tốt! Câu hỏi chiến thuật cuối: "reinforce the perimeter" nghĩa là gì?',
          options: [
            {
              label: 'Strengthen the outer defense boundary',
              correct: true,
              onChoose: () => {
                setQuests((prev) => ({ ...prev, q3_crossing: 'completed' }));
                setInventory((prev) =>
                  Array.from(new Set([...prev, 'Aether Blade', 'Sanctum Crest']))
                );
                setEquippedWeapon('Aether Blade');
                setMaxHp((m) => m + 2);
                setHp((h) => h + 2);
                setGold((g) => g + 180);
                bridgeRef.current?.triggerAttackBoost(true);
                setScore((s) => {
                  const next = s + 280;
                  void syncQuestXp('q3_crossing', next);
                  return next;
                });
                setDialogue({
                  speaker: 'Captain Thorne',
                  role: 'East Gate Warden',
                  textEn:
                    '"Spoken like a true commander! Take the Aether Blade and Sanctum Crest (+2 Max HP)!"',
                  hintVi: 'Chuẩn phong thái chỉ huy! Hãy nhận Kiếm Aether và Huy hiệu Thánh Đường (+2 Máu tối đa)!',
                  options: [{ label: '"For Aether Village!"', onChoose: () => closeDialogue() }],
                });
              },
            },
            {
              label: 'Abandon the gate completely',
              onChoose: () =>
                setDialogue((d) =>
                  d
                    ? {
                        ...d,
                        textEn: '"Negative! \'Reinforce\' means strengthen, not abandon."',
                        hintVi: 'Sai rồi! "Reinforce" nghĩa là củng cố, tăng cường.',
                      }
                    : null
                ),
            },
          ],
        });
      } else {
        setDialogue({
          speaker: 'Captain Thorne',
          role: 'East Gate Warden',
          textEn: '"The East Crossing is secure thanks to your courage!"',
          hintVi: 'Cổng Đông đã hoàn toàn an toàn nhờ lòng dũng cảm của bạn!',
          options: [{ label: '"At ease, Captain."', onChoose: () => closeDialogue() }],
        });
      }
      return;
    }

    // Merchant Finn
    setDialogue({
      speaker: 'Merchant Finn',
      role: 'Traveling Outfitter',
      textEn:
        '"Looking for supplies? You can buy a Healing Potion for 40 Gold, or practice an English idiom for a free tip!"',
      hintVi: 'Cần tiếp tế không? Bạn có thể mua Bình Máu giá 40 Vàng, hoặc giải thử thành ngữ để nhận mẹo!',
      options: [
        {
          label: 'Buy Healing Potion (40 Gold)',
          onChoose: () => {
            if (gold >= 40) {
              setGold((g) => g - 40);
              setHp((h) => Math.min(maxHp, h + 3));
              setInventory((prev) => [...prev, 'Healing Potion']);
              closeDialogue();
            } else {
              setDialogue((d) =>
                d ? { ...d, textEn: '"Not enough Gold yet! Complete villager quests to earn Gold."' } : null
              );
            }
          },
        },
        { label: '"Just browsing, thanks!"', onChoose: () => closeDialogue() },
      ],
    });
  }, [gold, maxHp, syncQuestXp]);

  const closeDialogue = () => {
    setDialogue(null);
    setPaused(false);
    bridgeRef.current?.setPaused(false);
  };

  const openNpcDialogueRef = useRef(openNpcDialogue);
  openNpcDialogueRef.current = openNpcDialogue;

  useEffect(() => {
    let destroyed = false;
    let gameInstance: import('phaser').Game | null = null;

    const boot = async () => {
      const PhaserMod = await import('phaser');
      const Phaser = PhaserMod.default || PhaserMod;
      if (destroyed || !hostRef.current) return;

      const TILE = 48;
      const COLS = 28;
      const ROWS = 18;
      const WORLD_W = COLS * TILE;
      const WORLD_H = ROWS * TILE;

      class VillageScene extends Phaser.Scene {
        private player!: Phaser.Physics.Arcade.Sprite;
        private obstacles!: Phaser.Physics.Arcade.StaticGroup;
        private monsters!: Phaser.Physics.Arcade.Group;
        private pickups: Array<{ id: string; kind: 'herb' | 'chest'; sprite: Phaser.GameObjects.Image; x: number; y: number; used: boolean }> = [];
        private npcs: Array<{ id: string; label: string; sprite: Phaser.GameObjects.Sprite; x: number; y: number }> = [];
        private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
        private keys!: Record<string, Phaser.Input.Keyboard.Key>;
        private touch = { left: false, right: false, up: false, down: false, attack: false, interact: false };
        private paused = false;
        private facing: 'left' | 'right' = 'right';
        private nextAttackAt = 0;
        private hasAetherBlade = false;
        private invulnUntil = 0;

        constructor() {
          super({ key: 'VillageScene' });
        }

        preload() {
          const tt = '/assets/pixel_games/village/tiny_town';
          const td = '/assets/pixel_games/village/tiny_dungeon';
          const np = '/assets/pixel_games/village/npcs';
          const pr = '/assets/pixel_games/village/props';

          // Tiny Town ground/path/tree/fence tiles
          for (const tid of ['0000', '0001', '0002', '0004', '0005', '0013', '0025', '0043', '0044', '0045']) {
            this.load.image(`tt_${tid}`, `${tt}/tile_${tid}.png`);
          }
          // Tiny Dungeon wild floor/chest/herbs/monsters/weapons
          for (const tid of ['0048', '0049', '0089', '0090', '0108', '0115', '0117', '0122']) {
            this.load.image(`td_${tid}`, `${td}/tile_${tid}.png`);
          }
          // GothicVania Town houses & props
          this.load.image('house_a', `${pr}/house-a.png`);
          this.load.image('house_b', `${pr}/house-b.png`);
          this.load.image('house_c', `${pr}/house-c.png`);
          this.load.image('church', `${pr}/church.png`);
          this.load.image('well', `${pr}/well.png`);
          this.load.image('sign', `${pr}/sign.png`);
          this.load.image('lamp', `${pr}/street-lamp.png`);
          this.load.image('barrel', `${pr}/barrel.png`);
          this.load.image('crate', `${pr}/crate.png`);

          // Animated NPC & Hero spritesheets
          this.load.spritesheet('hat_idle', `${np}/hat-man-idle.png`, { frameWidth: 39, frameHeight: 52 });
          this.load.spritesheet('hat_walk', `${np}/hat-man-walk.png`, { frameWidth: 39, frameHeight: 52 });
          this.load.spritesheet('old_idle', `${np}/oldman-idle.png`, { frameWidth: 34, frameHeight: 42 });
          this.load.spritesheet('woman_idle', `${np}/woman-idle.png`, { frameWidth: 37, frameHeight: 46 });
          this.load.spritesheet('beard_idle', `${np}/bearded-idle.png`, { frameWidth: 40, frameHeight: 47 });
        }

        create() {
          this.physics.world.setBounds(0, 0, WORLD_W, WORLD_H);
          this.cameras.main.setBounds(0, 0, WORLD_W, WORLD_H);

          if (!this.anims.exists('p_idle')) {
            this.anims.create({ key: 'p_idle', frames: this.anims.generateFrameNumbers('hat_idle'), frameRate: 6, repeat: -1 });
            this.anims.create({ key: 'p_walk', frames: this.anims.generateFrameNumbers('hat_walk'), frameRate: 10, repeat: -1 });
            this.anims.create({ key: 'npc_old', frames: this.anims.generateFrameNumbers('old_idle'), frameRate: 6, repeat: -1 });
            this.anims.create({ key: 'npc_woman', frames: this.anims.generateFrameNumbers('woman_idle'), frameRate: 6, repeat: -1 });
            this.anims.create({ key: 'npc_beard', frames: this.anims.generateFrameNumbers('beard_idle'), frameRate: 6, repeat: -1 });
          }

          this.obstacles = this.physics.add.staticGroup();

          // Ground grid: Cols 0..17 Aether Village, Cols 18..27 Wild Zone
          for (let r = 0; r < ROWS; r++) {
            for (let c = 0; c < COLS; c++) {
              const cx = c * TILE + TILE / 2;
              const cy = r * TILE + TILE / 2;
              const isRoad = (r === 8 || r === 9) && c >= 2 && c <= 24 || (c === 8 && r >= 4 && r <= 14);
              const isWild = c >= 18;
              let key = 'tt_0000';
              if (isWild) {
                key = isRoad ? 'td_0049' : (r + c) % 3 === 0 ? 'td_0048' : 'tt_0001';
              } else if (isRoad) {
                key = (r + c) % 2 === 0 ? 'tt_0025' : 'tt_0013';
              } else {
                key = (r * 7 + c * 3) % 11 === 0 ? 'tt_0002' : (r + c) % 5 === 0 ? 'tt_0001' : 'tt_0000';
              }
              this.add.image(cx, cy, key).setDisplaySize(TILE, TILE).setDepth(0);
            }
          }

          // Village Houses & Props + Obstacles
          const addProp = (key: string, x: number, y: number, scale: number, colliderW: number, colliderH: number) => {
            this.add.image(x, y, key).setOrigin(0.5, 1).setScale(scale).setDepth(3);
            const z = this.add.zone(x, y - colliderH / 2, colliderW, colliderH);
            this.physics.add.existing(z, true);
            this.obstacles.add(z);
          };

          addProp('house_a', 210, 310, 0.85, 110, 70);
          addProp('house_b', 560, 290, 0.78, 120, 70);
          addProp('church', 240, 730, 0.65, 140, 70);
          addProp('house_c', 590, 730, 0.8, 125, 65);
          addProp('well', 410, 460, 1.0, 44, 34);
          this.add.image(465, 420, 'sign').setOrigin(0.5, 1).setScale(1.0).setDepth(3);
          this.add.image(760, 360, 'lamp').setOrigin(0.5, 1).setScale(0.9).setDepth(3);
          this.add.image(760, 495, 'lamp').setOrigin(0.5, 1).setScale(0.9).setDepth(3);

          // Border & Wild Zone Fence with Gate opening at rows 8..9
          for (let r = 1; r < ROWS - 1; r++) {
            if (r === 8 || r === 9) continue;
            const fx = 17 * TILE + TILE / 2;
            const fy = r * TILE + TILE / 2;
            const fenceKey = r % 3 === 0 ? 'tt_0004' : 'tt_0044';
            this.add.image(fx, fy, fenceKey).setDisplaySize(TILE, TILE).setDepth(2);
            const fz = this.add.zone(fx, fy, TILE - 8, TILE - 8);
            this.physics.add.existing(fz, true);
            this.obstacles.add(fz);
          }

          // Perimeter trees
          for (let c = 0; c < COLS; c++) {
            for (const r of [0, ROWS - 1]) {
              const tx = c * TILE + TILE / 2;
              const ty = r * TILE + TILE / 2;
              this.add.image(tx, ty, c % 2 === 0 ? 'tt_0004' : 'tt_0005').setDisplaySize(TILE, TILE).setDepth(2);
              const tz = this.add.zone(tx, ty, TILE, TILE);
              this.physics.add.existing(tz, true);
              this.obstacles.add(tz);
            }
          }

          // NPCs
          const spawnNpc = (id: string, label: string, key: string, anim: string, x: number, y: number, tint = 0xffffff) => {
            const sp = this.add.sprite(x, y, key).setOrigin(0.5, 1).setScale(1.15).setDepth(5).setTint(tint);
            sp.play(anim);
            this.add
              .text(x, y - 58, label, {
                fontFamily: 'sans-serif',
                fontSize: '11px',
                fontStyle: 'bold',
                color: '#fef08a',
                backgroundColor: '#0f172acc',
                padding: { x: 5, y: 2 },
              })
              .setOrigin(0.5)
              .setDepth(8);
            this.npcs.push({ id, label, sprite: sp, x, y });
          };

          spawnNpc('elder', 'Elder Aldric', 'old_idle', 'npc_old', 350, 415);
          spawnNpc('clara', 'Baker Clara', 'woman_idle', 'npc_woman', 560, 340);
          spawnNpc('thorne', 'Capt. Thorne', 'beard_idle', 'npc_beard', 790, 415);
          spawnNpc('finn', 'Merchant Finn', 'hat_idle', 'p_idle', 455, 515, 0x93c5fd);

          // Wild Zone Pickups: 2 Herbs + 1 Rune Chest
          const herb1 = this.add.image(20 * TILE, 5 * TILE, 'td_0115').setDisplaySize(32, 32).setDepth(4);
          const herb2 = this.add.image(24 * TILE, 13 * TILE, 'td_0115').setDisplaySize(32, 32).setDepth(4);
          const chest = this.add.image(25 * TILE, 8.5 * TILE, 'td_0089').setDisplaySize(38, 38).setDepth(4);
          this.pickups.push(
            { id: 'herb_1', kind: 'herb', sprite: herb1, x: herb1.x, y: herb1.y, used: false },
            { id: 'herb_2', kind: 'herb', sprite: herb2, x: herb2.x, y: herb2.y, used: false },
            { id: 'chest_1', kind: 'chest', sprite: chest, x: chest.x, y: chest.y, used: false }
          );

          // Wild Zone Monsters (Slimes & Bats)
          this.monsters = this.physics.add.group();
          const mSpecs = [
            { key: 'td_0108', x: 20 * TILE, y: 8 * TILE, hp: 40 },
            { key: 'td_0122', x: 22 * TILE, y: 11 * TILE, hp: 45 },
            { key: 'td_0108', x: 23 * TILE, y: 6 * TILE, hp: 40 },
            { key: 'td_0122', x: 25 * TILE, y: 12 * TILE, hp: 50 },
          ];
          for (const ms of mSpecs) {
            const m = this.monsters.create(ms.x, ms.y, ms.key) as Phaser.Physics.Arcade.Sprite;
            m.setDisplaySize(38, 38).setDepth(5).setCollideWorldBounds(true);
            m.setData('hp', ms.hp);
            m.setData('dirX', 65);
            m.setData('dirY', 45);
          }

          // Player
          this.player = this.physics.add.sprite(310, 440, 'hat_idle');
          this.player.setOrigin(0.5, 1).setScale(1.15).setDepth(6).setCollideWorldBounds(true);
          (this.player.body as Phaser.Physics.Arcade.Body).setSize(24, 24).setOffset(7, 26);
          this.player.play('p_idle');
          this.cameras.main.startFollow(this.player, true, 0.14, 0.14);

          this.physics.add.collider(this.player, this.obstacles);
          this.physics.add.collider(this.monsters, this.obstacles);
          this.physics.add.overlap(this.player, this.monsters, () => {
            if (this.time.now < this.invulnUntil) return;
            this.invulnUntil = this.time.now + 1000;
            this.cameras.main.shake(120, 0.008);
            setHp((h) => Math.max(1, h - 1));
          });

          this.cursors = this.input.keyboard!.createCursorKeys();
          this.keys = {
            w: this.input.keyboard!.addKey('W'),
            a: this.input.keyboard!.addKey('A'),
            s: this.input.keyboard!.addKey('S'),
            d: this.input.keyboard!.addKey('D'),
            e: this.input.keyboard!.addKey('E'),
            j: this.input.keyboard!.addKey('J'),
            space: this.input.keyboard!.addKey('SPACE'),
          };

          bridgeRef.current = {
            setPaused: (p) => {
              this.paused = p;
              this.physics.world.isPaused = p;
            },
            setTouch: (k, v) => {
              this.touch[k] = v;
            },
            teleportOrReload: (st) => {
              this.player.setPosition(st.playerX || 310, st.playerY || 440);
              this.hasAetherBlade = st.equippedWeapon === 'Aether Blade';
            },
            triggerAttackBoost: (hasBlade) => {
              this.hasAetherBlade = hasBlade;
            },
          };
        }

        private doAttack(time: number) {
          if (time < this.nextAttackAt) return;
          this.nextAttackAt = time + 320;
          const dir = this.facing === 'right' ? 1 : -1;
          const slash = this.add
            .image(this.player.x + dir * 32, this.player.y - 22, 'td_0117')
            .setDisplaySize(32, 32)
            .setDepth(7)
            .setTint(this.hasAetherBlade ? 0x38bdf8 : 0xffffff);
          this.tweens.add({
            targets: slash,
            angle: dir * 90,
            alpha: 0,
            duration: 210,
            onComplete: () => slash.destroy(),
          });

          const dmg = this.hasAetherBlade ? 45 : 25;
          this.monsters.getChildren().forEach((obj) => {
            const m = obj as Phaser.Physics.Arcade.Sprite;
            if (m.active && Phaser.Math.Distance.Between(this.player.x, this.player.y - 20, m.x, m.y) < 78) {
              const hp = Number(m.getData('hp') || 0) - dmg;
              m.setData('hp', hp);
              m.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
              this.time.delayedCall(90, () => {
                if (m.active) m.clearTint();
              });
              if (hp <= 0) {
                m.destroy();
                setScore((s) => s + 60);
                setQuests((prev) => ({
                  ...prev,
                  monstersDefeated: prev.monstersDefeated + 1,
                  q3_crossing:
                    prev.q3_crossing === 'defeat_monsters' && prev.monstersDefeated + 1 >= 3
                      ? 'return_thorne'
                      : prev.q3_crossing,
                }));
              }
            }
          });
        }

        private doInteract() {
          const nearNpc = this.npcs.find((n) => Phaser.Math.Distance.Between(this.player.x, this.player.y, n.x, n.y) < 70);
          if (nearNpc) {
            openNpcDialogueRef.current(nearNpc.id);
            return;
          }
          const nearPick = this.pickups.find(
            (p) => !p.used && Phaser.Math.Distance.Between(this.player.x, this.player.y - 16, p.x, p.y) < 64
          );
          if (nearPick) {
            nearPick.used = true;
            if (nearPick.kind === 'herb') {
              nearPick.sprite.setVisible(false);
              setInventory((prev) => [...prev, 'Wild Herb']);
              setScore((s) => s + 40);
              setQuests((prev) => ({
                ...prev,
                herbsCollected: prev.herbsCollected + 1,
                q2_recipe:
                  prev.q2_recipe === 'gather_herbs' && prev.herbsCollected + 1 >= 2 ? 'return_clara' : prev.q2_recipe,
              }));
            } else if (nearPick.kind === 'chest') {
              nearPick.sprite.setTexture('td_0090');
              setInventory((prev) => (prev.includes('Chronicle Page') ? prev : [...prev, 'Chronicle Page']));
              setGold((g) => g + 60);
              setScore((s) => s + 100);
              setQuests((prev) => ({
                ...prev,
                q1_chronicle: prev.q1_chronicle === 'find_page' ? 'return_elder' : prev.q1_chronicle,
              }));
            }
          }
        }

        update(time: number) {
          if (this.paused) return;
          const body = this.player.body as Phaser.Physics.Arcade.Body;
          let vx = 0;
          let vy = 0;
          const spd = 175;
          if (this.cursors.left.isDown || this.keys.a.isDown || this.touch.left) vx -= spd;
          if (this.cursors.right.isDown || this.keys.d.isDown || this.touch.right) vx += spd;
          if (this.cursors.up.isDown || this.keys.w.isDown || this.touch.up) vy -= spd;
          if (this.cursors.down.isDown || this.keys.s.isDown || this.touch.down) vy += spd;
          if (vx !== 0 && vy !== 0) {
            vx *= 0.707;
            vy *= 0.707;
          }
          body.setVelocity(vx, vy);
          if (vx < 0) {
            this.facing = 'left';
            this.player.setFlipX(true);
          } else if (vx > 0) {
            this.facing = 'right';
            this.player.setFlipX(false);
          }
          if (vx !== 0 || vy !== 0) {
            this.player.play('p_walk', true);
          } else {
            this.player.play('p_idle', true);
          }

          playerPosRef.current = { x: Math.round(this.player.x), y: Math.round(this.player.y) };

          if (Phaser.Input.Keyboard.JustDown(this.keys.space) || Phaser.Input.Keyboard.JustDown(this.keys.j) || this.touch.attack) {
            this.touch.attack = false;
            this.doAttack(time);
          }
          if (Phaser.Input.Keyboard.JustDown(this.keys.e) || this.touch.interact) {
            this.touch.interact = false;
            this.doInteract();
          }

          // Wild monsters wander & chase slightly
          this.monsters.getChildren().forEach((obj) => {
            const m = obj as Phaser.Physics.Arcade.Sprite;
            if (!m.active) return;
            const mb = m.body as Phaser.Physics.Arcade.Body;
            const dist = Phaser.Math.Distance.Between(m.x, m.y, this.player.x, this.player.y);
            if (dist < 220 && this.player.x > 17 * TILE) {
              this.physics.moveToObject(m, this.player, 68);
            } else {
              if (mb.blocked.left || mb.blocked.right) m.setData('dirX', -Number(m.getData('dirX')));
              if (mb.blocked.up || mb.blocked.down) m.setData('dirY', -Number(m.getData('dirY')));
              mb.setVelocity(Number(m.getData('dirX')), Number(m.getData('dirY')));
            }
          });

          if (Math.floor(time / 160) !== Math.floor((time - 16) / 160)) {
            setZoneName(this.player.x >= 18 * TILE ? 'Whispering Wild Zone' : 'Aether Village Square');
            const npc = this.npcs.find((n) => Phaser.Math.Distance.Between(this.player.x, this.player.y, n.x, n.y) < 70);
            const pick = this.pickups.find(
              (p) => !p.used && Phaser.Math.Distance.Between(this.player.x, this.player.y - 16, p.x, p.y) < 64
            );
            setNearPrompt(
              npc ? `[E] Talk to ${npc.label}` : pick ? `[E] ${pick.kind === 'chest' ? 'Open Rune Chest' : 'Gather Wild Herb'}` : null
            );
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
        backgroundColor: '#132018',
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
  }, []);

  const handleSave = async () => {
    const payload: VillageSaveState = {
      hp,
      maxHp,
      gold,
      score,
      inventory,
      equippedWeapon,
      equippedRelic,
      quests,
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
    setInventory(savedExists.inventory || ['Wooden Staff']);
    setEquippedWeapon(savedExists.equippedWeapon || 'Wooden Staff');
    setEquippedRelic(savedExists.equippedRelic || 'None');
    setQuests(savedExists.quests || DEFAULT_QUESTS);
    bridgeRef.current?.teleportOrReload(savedExists);
    setSaveMsg('Đã nạp dữ liệu đã lưu!');
    window.setTimeout(() => setSaveMsg(''), 2500);
  };

  const completedCount = [
    quests.q1_chronicle === 'completed',
    quests.q2_recipe === 'completed',
    quests.q3_crossing === 'completed',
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
          <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex flex-wrap items-center justify-between gap-2 p-2.5">
            <div className="flex items-center gap-2 rounded-xl bg-slate-950/80 px-3 py-1.5 text-xs text-white backdrop-blur-sm">
              <Heart className="h-4 w-4 fill-rose-500 text-rose-500" />
              <span className="font-mono font-bold">
                {hp}/{maxHp}
              </span>
              <span className="text-amber-300">· {gold} Gold</span>
              <span className="text-sky-300">· {score} pts</span>
            </div>
            <div className="rounded-xl bg-slate-950/80 px-3 py-1.5 text-[11px] font-bold text-emerald-300">
              Nhiệm vụ: {completedCount}/3 hoàn thành
            </div>
          </div>

          {nearPrompt && !dialogue && (
            <div className="pointer-events-none absolute inset-x-0 bottom-4 z-10 flex justify-center">
              <div className="rounded-xl border border-emerald-400/50 bg-slate-950/90 px-3.5 py-1.5 text-xs font-extrabold text-emerald-200">
                {nearPrompt}
              </div>
            </div>
          )}

          <div ref={hostRef} className="aspect-[16/9] w-full [&>canvas]:mx-auto [&>canvas]:block" style={{ imageRendering: 'pixelated' }} />

          {/* Branching English Dialogue Overlay */}
          {dialogue && (
            <div className="absolute inset-0 z-20 flex items-end justify-center bg-slate-950/60 p-4">
              <div className="w-full max-w-2xl space-y-3 rounded-2xl border border-emerald-400/40 bg-slate-900 p-4 text-slate-100 shadow-2xl">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <MessageCircle className="h-4 w-4 text-emerald-400" />
                    <span className="text-sm font-black text-emerald-300">{dialogue.speaker}</span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">{dialogue.role}</span>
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

                <div className="space-y-1.5 pt-1">
                  {dialogue.options.map((opt, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => opt.onChoose?.()}
                      className="w-full rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-left text-xs font-bold hover:border-emerald-400 hover:bg-slate-700"
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Inventory & Equipment Drawer */}
          {showBag && (
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm">
              <div className="w-full max-w-md space-y-3 rounded-2xl border border-indigo-400/40 bg-slate-900 p-4 text-xs text-slate-100">
                <div className="flex items-center justify-between font-extrabold">
                  <span className="flex items-center gap-1.5 text-sm">
                    <Backpack className="h-4 w-4 text-indigo-400" /> Túi đồ &amp; Trang bị
                  </span>
                  <button type="button" onClick={() => setShowBag(false)} className="rounded bg-slate-800 px-2 py-1">
                    Đóng
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-950/70 p-2.5">
                  <div>
                    <div className="text-[10px] text-slate-400">Vũ khí đang dùng</div>
                    <div className="font-bold text-sky-300">{equippedWeapon}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Thánh vật</div>
                    <div className="font-bold text-amber-300">{equippedRelic}</div>
                  </div>
                </div>
                <div className="space-y-1.5 max-h-48 overflow-y-auto">
                  {inventory.map((item, i) => (
                    <div key={`${item}-${i}`} className="flex items-center justify-between rounded-lg bg-slate-800 px-3 py-1.5">
                      <span className="font-bold">{item}</span>
                      {(item === 'Wooden Staff' || item === 'Aether Blade') && (
                        <button
                          type="button"
                          onClick={() => {
                            setEquippedWeapon(item);
                            bridgeRef.current?.triggerAttackBoost(item === 'Aether Blade');
                          }}
                          className="rounded bg-indigo-600 px-2 py-0.5 text-[10px] font-bold text-white"
                        >
                          {equippedWeapon === item ? 'Đang trang bị' : 'Trang bị'}
                        </button>
                      )}
                      {(item === "Traveler's Bread" || item === 'Healing Potion') && (
                        <button
                          type="button"
                          onClick={() => {
                            setHp((h) => Math.min(maxHp, h + 3));
                            setInventory((prev) => prev.filter((_, idx) => idx !== i));
                          }}
                          className="rounded bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white"
                        >
                          Dùng (+3 HP)
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Quest Journal & Controls */}
        <div className="aurora-glass space-y-3 rounded-2xl p-4 text-xs lg:col-span-3">
          <div className="flex items-center gap-1.5 font-extrabold">
            <ScrollText className="h-4 w-4 text-amber-500" />
            <span>Nhật ký Nhiệm vụ ({completedCount}/3)</span>
          </div>

          <div className="space-y-2">
            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2.5">
              <div className="flex items-center justify-between font-bold">
                <span>1. The Lost Chronicle</span>
                {quests.q1_chronicle === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q1_chronicle === 'not_started'
                  ? 'Nói chuyện với Elder Aldric ở Quảng trường.'
                  : quests.q1_chronicle === 'find_page'
                    ? 'Sang Khu Hoang Dã mở Rương Cổ Ngữ.'
                    : quests.q1_chronicle === 'return_elder'
                      ? 'Mang Trang Sử về gặp Elder Aldric.'
                      : 'Hoàn thành! Nhận Scholar’s Lantern.'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2.5">
              <div className="flex items-center justify-between font-bold">
                <span>2. Baker Clara’s Recipe</span>
                {quests.q2_recipe === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q2_recipe === 'not_started'
                  ? 'Gặp Baker Clara gần tiệm bánh.'
                  : quests.q2_recipe === 'gather_herbs'
                    ? `Hái Thảo Mộc ở Khu Hoang Dã (${quests.herbsCollected}/2).`
                    : quests.q2_recipe === 'return_clara'
                      ? 'Quay lại giao Thảo Mộc cho Clara.'
                      : 'Hoàn thành! Nhận Traveler’s Bread.'}
              </p>
            </div>

            <div className="rounded-xl border border-[var(--glass-border-subtle)] p-2.5">
              <div className="flex items-center justify-between font-bold">
                <span>3. East Crossing Guard</span>
                {quests.q3_crossing === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--glass-text-secondary)]">
                {quests.q3_crossing === 'not_started'
                  ? 'Gặp Captain Thorne ở Cổng Đông.'
                  : quests.q3_crossing === 'defeat_monsters'
                    ? `Dẹp quái ở Khu Hoang Dã (${quests.monstersDefeated}/3).`
                    : quests.q3_crossing === 'return_thorne'
                      ? 'Báo cáo kết quả cho Captain Thorne.'
                      : 'Hoàn thành! Nhận Aether Blade.'}
              </p>
            </div>
          </div>

          <div className="border-t border-[var(--glass-border-subtle)] pt-2 text-[11px] text-[var(--glass-text-secondary)]">
            <strong>Điều khiển:</strong> WASD / Phím mũi tên di chuyển · <strong>E</strong> Nói chuyện / Nhặt đồ ·{' '}
            <strong>Space / J</strong> Đánh quái.
          </div>

          {/* Compact Touch Pad */}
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
            <div className="flex flex-col gap-1.5">
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('interact', true)}
                className="flex h-9 items-center gap-1 rounded-lg bg-emerald-600 px-3 font-bold text-white"
              >
                <Sparkles className="h-3.5 w-3.5" /> Nói / Mở (E)
              </button>
              <button
                type="button"
                onPointerDown={() => bridgeRef.current?.setTouch('attack', true)}
                className="flex h-9 items-center gap-1 rounded-lg bg-rose-600 px-3 font-bold text-white"
              >
                <Swords className="h-3.5 w-3.5" /> Đánh (J)
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PhaserAetherVillage;
