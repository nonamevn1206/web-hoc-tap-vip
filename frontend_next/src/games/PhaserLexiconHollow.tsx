import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Flame,
  Heart,
  KeyRound,
  Pause,
  Play,
  RotateCcw,
  Save,
  Shield,
  Sparkles,
  Swords,
  Volume2,
  VolumeX,
  Wind,
} from 'lucide-react';
import {
  HOLLOW_CLUE_BANK,
  HOLLOW_RELICS,
  HOLLOW_WEAPONS,
  fetchDynamicClues,
  hashSeed,
  loadGameState,
  mulberry32,
  saveGameState,
  submitGameXp,
  type CluePuzzle,
  type RelicDef,
  type WeaponDef,
} from './pixelGameData';

interface PhaserLexiconHollowProps {
  cefr: string;
  sfxEnabled: boolean;
  onBackToHub: () => void;
  onStatsUpdated: () => void;
}

interface HudSnapshot {
  hp: number;
  maxHp: number;
  biomeIndex: number;
  biomeName: string;
  score: number;
  combo: number;
  maxCombo: number;
  hasKey: boolean;
  weaponId: WeaponDef['id'];
  relics: RelicDef['id'][];
  enemiesLeft: number;
  bossHp: number | null;
  bossMaxHp: number | null;
  bossPhase: number;
  nearInteractable: string | null;
  banner: string | null;
  status: 'playing' | 'paused' | 'dead' | 'victory';
}

interface SavedHollowRun {
  seed: string;
  biomeIndex: number;
  hp: number;
  maxHp: number;
  score: number;
  maxCombo: number;
  weaponId: WeaponDef['id'];
  relics: RelicDef['id'][];
  cluesSolved: number;
}

const BIOMES = [
  { id: 'cemetery', name: 'Whispering Cemetery', subtitle: 'Biome 1 · Nghĩa trang sương mù' },
  { id: 'woods', name: 'Hollow Woods', subtitle: 'Biome 2 · Khu rừng cổ thụ' },
  { id: 'corridors', name: 'Frozen Catacombs', subtitle: 'Biome 3 · Hành lang băng giá' },
  { id: 'sanctum', name: 'Crimson Sanctum', subtitle: 'Boss Arena · Thánh đường Ma cà rồng' },
];

export const PhaserLexiconHollow: React.FC<PhaserLexiconHollowProps> = ({
  cefr,
  sfxEnabled,
  onBackToHub,
  onStatsUpdated,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const phaserGameRef = useRef<import('phaser').Game | null>(null);
  const bridgeRef = useRef<{
    setPaused: (p: boolean) => void;
    setTouchInput: (key: 'left' | 'right' | 'jump' | 'attack' | 'ranged' | 'dash' | 'interact', down: boolean) => void;
    resolvePuzzle: (shrineId: string, correct: boolean, rewardWeapon?: WeaponDef['id'], rewardRelic?: RelicDef['id']) => void;
    switchWeapon: (id: WeaponDef['id']) => void;
    restartBiome: (biomeIdx: number, seedStr: string, carry?: Partial<SavedHollowRun>) => void;
  } | null>(null);

  const [seedStr, setSeedStr] = useState('HOLLOW-2026');
  const [clues, setClues] = useState<CluePuzzle[]>(HOLLOW_CLUE_BANK);
  const [activePuzzle, setActivePuzzle] = useState<{
    shrineId: string;
    puzzle: CluePuzzle;
    grantsKey: boolean;
    rewardWeapon?: WeaponDef['id'];
    rewardRelic?: RelicDef['id'];
  } | null>(null);
  const [puzzleFeedback, setPuzzleFeedback] = useState<{ ok: boolean; msg: string } | null>(null);
  const [muted, setMuted] = useState(!sfxEnabled);
  const [saveMsg, setSaveMsg] = useState('');
  const [xpNotice, setXpNotice] = useState('');
  const [savedRun, setSavedRun] = useState<SavedHollowRun | null>(null);
  const startTimeRef = useRef<number>(Date.now());
  const cluesSolvedRef = useRef<number>(0);
  const submittedRef = useRef<boolean>(false);

  const [hud, setHud] = useState<HudSnapshot>({
    hp: 5,
    maxHp: 5,
    biomeIndex: 0,
    biomeName: BIOMES[0].name,
    score: 0,
    combo: 0,
    maxCombo: 0,
    hasKey: false,
    weaponId: 'broadsword',
    relics: [],
    enemiesLeft: 0,
    bossHp: null,
    bossMaxHp: null,
    bossPhase: 1,
    nearInteractable: null,
    banner: null,
    status: 'playing',
  });

  useEffect(() => {
    void fetchDynamicClues(cefr, HOLLOW_CLUE_BANK).then(setClues);
    void loadGameState<SavedHollowRun>('lexicon_hollow').then((res) => {
      if (res.found && res.state && typeof res.state.biomeIndex === 'number') {
        setSavedRun(res.state);
      }
    });
  }, [cefr]);

  // Tiny WebAudio SFX helper (zero external audio dependencies)
  const audioCtxRef = useRef<AudioContext | null>(null);
  const playSfx = useCallback(
    (kind: 'slash' | 'bolt' | 'hit' | 'hurt' | 'dash' | 'unlock' | 'boss') => {
      if (muted) return;
      try {
        const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (!audioCtxRef.current) audioCtxRef.current = new Ctx();
        const ctx = audioCtxRef.current;
        if (ctx.state === 'suspended') void ctx.resume();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const now = ctx.currentTime;
        const cfg: Record<typeof kind, [OscillatorType, number, number, number]> = {
          slash: ['triangle', 420, 140, 0.08],
          bolt: ['sine', 780, 320, 0.12],
          hit: ['square', 240, 90, 0.09],
          hurt: ['sawtooth', 160, 70, 0.16],
          dash: ['sine', 300, 620, 0.09],
          unlock: ['triangle', 520, 880, 0.22],
          boss: ['sawtooth', 140, 55, 0.28],
        };
        const [type, f1, f2, dur] = cfg[kind];
        osc.type = type;
        osc.frequency.setValueAtTime(f1, now);
        osc.frequency.exponentialRampToValueAtTime(f2, now + dur);
        gain.gain.setValueAtTime(0.08, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now);
        osc.stop(now + dur);
      } catch {
        // ignore audio context errors
      }
    },
    [muted]
  );

  const playSfxRef = useRef(playSfx);
  playSfxRef.current = playSfx;
  const cluesRef = useRef(clues);
  cluesRef.current = clues;

  const submitFinalRun = useCallback(
    async (finalScore: number, maxCombo: number, won: boolean) => {
      if (submittedRef.current) return;
      submittedRef.current = true;
      const durationSec = Math.max(10, Math.round((Date.now() - startTimeRef.current) / 1000));
      const res = await submitGameXp({
        mode: 'lexicon_hollow',
        score: finalScore,
        correct: Math.max(1, cluesSolvedRef.current + (won ? 5 : 1)),
        total: Math.max(4, cluesSolvedRef.current + 5),
        maxCombo,
        durationSec,
        cefr,
      });
      if (res?.xp_earned) {
        setXpNotice(`+${res.xp_earned} XP đã đồng bộ về hồ sơ!`);
        onStatsUpdated();
      }
    },
    [cefr, onStatsUpdated]
  );

  const submitFinalRunRef = useRef(submitFinalRun);
  submitFinalRunRef.current = submitFinalRun;

  useEffect(() => {
    let destroyed = false;
    let gameInstance: import('phaser').Game | null = null;

    const bootPhaser = async () => {
      const PhaserMod = await import('phaser');
      const Phaser = PhaserMod.default || PhaserMod;
      if (destroyed || !hostRef.current) return;

      const W = 800;
      const H = 450;
      const WORLD_W = 1920;

      class HollowScene extends Phaser.Scene {
        private hero!: Phaser.Physics.Arcade.Sprite;
        private platforms!: Phaser.Physics.Arcade.StaticGroup;
        private enemies!: Phaser.Physics.Arcade.Group;
        private heroProjectiles!: Phaser.Physics.Arcade.Group;
        private enemyProjectiles!: Phaser.Physics.Arcade.Group;
        private interactables: Array<{
          id: string;
          kind: 'shrine' | 'door' | 'potion';
          sprite: Phaser.GameObjects.Image;
          x: number;
          y: number;
          used: boolean;
          grantsKey: boolean;
          rewardWeapon?: WeaponDef['id'];
          rewardRelic?: RelicDef['id'];
        }> = [];

        private boss: Phaser.Physics.Arcade.Sprite | null = null;
        private bossState = {
          hp: 260,
          maxHp: 260,
          phase: 1,
          aiTimer: 0,
          attacking: false,
          facing: -1,
          telegraphIcon: null as Phaser.GameObjects.Text | null,
        };

        private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
        private keys!: Record<string, Phaser.Input.Keyboard.Key>;
        private touch = {
          left: false,
          right: false,
          jump: false,
          attack: false,
          ranged: false,
          dash: false,
          interact: false,
        };

        private state = {
          biomeIndex: 0,
          seedStr: 'HOLLOW-2026',
          hp: 5,
          maxHp: 5,
          score: 0,
          combo: 0,
          maxCombo: 0,
          hasKey: false,
          weaponId: 'broadsword' as WeaponDef['id'],
          relics: [] as RelicDef['id'][],
          invulnUntil: 0,
          attackUntil: 0,
          nextAttackAt: 0,
          nextRangedAt: 0,
          dashUntil: 0,
          nextDashAt: 0,
          comboStep: 0,
          paused: false,
          dead: false,
          victory: false,
          banner: 'Whispering Cemetery' as string | null,
          bannerUntil: 0,
          facing: 1,
        };

        private bgLayers: Array<{ img: Phaser.GameObjects.TileSprite; factor: number }> = [];
        private torchGroup: Phaser.GameObjects.Sprite[] = [];
        private jumpsLeft = 2;
        private coyoteUntil = 0;
        private hitstopActive = false;
        private bossSummoned = false;

        constructor() {
          super({ key: 'HollowScene' });
        }

        preload() {
          const base = '/assets/pixel_games/hollow';
          // Hero spritesheets (160x90)
          this.load.spritesheet('hero_idle', `${base}/hero/hero-idle.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_run', `${base}/hero/hero-run.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_jump', `${base}/hero/hero-jump.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_attack', `${base}/hero/hero-attack.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_air_attack', `${base}/hero/hero-air-attack.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_crouch', `${base}/hero/hero-crouch.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_hurt', `${base}/hero/hero-hurt.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_death', `${base}/hero/hero-death.png`, { frameWidth: 160, frameHeight: 90 });
          this.load.spritesheet('hero_special', `${base}/hero/hero-special.png`, { frameWidth: 160, frameHeight: 90 });

          // Boss Vampire spritesheets (55x60)
          this.load.spritesheet('boss_idle', `${base}/boss/vampire-idle.png`, { frameWidth: 55, frameHeight: 60 });
          this.load.spritesheet('boss_walk', `${base}/boss/vampire-walk.png`, { frameWidth: 55, frameHeight: 60 });
          this.load.spritesheet('boss_run', `${base}/boss/vampire-run.png`, { frameWidth: 55, frameHeight: 60 });
          this.load.spritesheet('boss_attack', `${base}/boss/vampire-attack.png`, { frameWidth: 55, frameHeight: 60 });
          this.load.spritesheet('boss_hurt', `${base}/boss/vampire-hurt.png`, { frameWidth: 55, frameHeight: 60 });

          // Enemies & FX
          for (let i = 1; i <= 4; i++) {
            this.load.image(`ghost_${i}`, `${base}/enemies/ghost-${i}.png`);
            this.load.image(`gato_${i}`, `${base}/enemies/hell-gato-${i}.png`);
          }
          for (let i = 1; i <= 8; i++) {
            this.load.image(`skel_${i}`, `${base}/enemies/skeleton-${i}.png`);
          }
          for (let i = 1; i <= 5; i++) {
            this.load.image(`edie_${i}`, `${base}/fx/enemy-death-${i}.png`);
          }

          // Biomes
          this.load.image('cem_bg', `${base}/biomes/cemetery/background.png`);
          this.load.image('cem_mnt', `${base}/biomes/cemetery/mountains.png`);
          this.load.image('cem_grave', `${base}/biomes/cemetery/graveyard.png`);
          this.load.image('cem_tileset', `${base}/biomes/cemetery/tileset.png`);
          this.load.image('cem_statue', `${base}/biomes/cemetery/statue.png`);
          this.load.image('cem_stone', `${base}/biomes/cemetery/stone-1.png`);
          this.load.image('cem_tree', `${base}/biomes/cemetery/tree-1.png`);

          this.load.image('woods_back', `${base}/biomes/woods/back.png`);
          this.load.image('woods_far', `${base}/biomes/woods/far.png`);
          this.load.image('woods_mid', `${base}/biomes/woods/middle.png`);
          this.load.image('woods_near', `${base}/biomes/woods/near.png`);
          this.load.image('woods_tileset', `${base}/biomes/woods/tileset.png`);
          this.load.image('woods_tomb', `${base}/biomes/woods/tomb.png`);
          this.load.image('woods_tree', `${base}/biomes/woods/tree.png`);

          this.load.image('corr_back', `${base}/biomes/corridors/back.png`);
          this.load.image('corr_far', `${base}/biomes/corridors/far.png`);
          this.load.image('corr_mid', `${base}/biomes/corridors/middle.png`);
          this.load.image('corr_near', `${base}/biomes/corridors/near.png`);
          this.load.image('corr_tileset', `${base}/biomes/corridors/tileset.png`);
          this.load.spritesheet('corr_torch', `${base}/biomes/corridors/torch-sheet.png`, {
            frameWidth: 32,
            frameHeight: 32,
          });

          // Verified CC0 icons for chests/keys/potions/projectiles
          this.load.image('icon_chest_closed', '/assets/pixel_games/village/tiny_dungeon/tile_0089.png');
          this.load.image('icon_chest_open', '/assets/pixel_games/village/tiny_dungeon/tile_0090.png');
          this.load.image('icon_potion', '/assets/pixel_games/village/tiny_dungeon/tile_0115.png');
          this.load.image('icon_relic', '/assets/pixel_games/village/tiny_dungeon/tile_0117.png');
          this.load.image('icon_door', '/assets/pixel_games/village/tiny_town/tile_0085.png');
          this.load.image('icon_door_open', '/assets/pixel_games/village/tiny_town/tile_0089.png');
        }

        create() {
          // Crop crisp bordered platform & ground sub-textures from verified CC0 tilesets
          this.textures.get('cem_tileset').add('cem_ground', 0, 64, 48, 64, 48);
          this.textures.get('cem_tileset').add('cem_plat_l', 0, 304, 32, 16, 32);
          this.textures.get('cem_tileset').add('cem_plat_m', 0, 320, 32, 64, 32);
          this.textures.get('cem_tileset').add('cem_plat_r', 0, 384, 32, 16, 32);
          this.textures.get('cem_tileset').add('cem_pillar', 0, 224, 48, 32, 64);

          this.textures.get('woods_tileset').add('woods_ground', 0, 0, 0, 128, 32);
          this.textures.get('woods_tileset').add('woods_plat_l', 0, 0, 64, 32, 32);
          this.textures.get('woods_tileset').add('woods_plat_m', 0, 48, 64, 16, 32);
          this.textures.get('woods_tileset').add('woods_plat_r', 0, 80, 64, 32, 32);

          this.textures.get('corr_tileset').add('corr_ground', 0, 0, 0, 48, 42);
          this.textures.get('corr_tileset').add('corr_plat', 0, 0, 0, 48, 28);
          this.textures.get('corr_torch').add('spark_px', 0, 14, 14, 4, 4);

          if (!this.textures.exists('hollow_glow')) {
            const gTex = this.textures.createCanvas('hollow_glow', 64, 64);
            if (gTex) {
              const ctx = gTex.getContext();
              const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 32);
              grad.addColorStop(0, 'rgba(255, 195, 100, 0.8)');
              grad.addColorStop(0.5, 'rgba(255, 130, 50, 0.25)');
              grad.addColorStop(1, 'rgba(255, 90, 20, 0)');
              ctx.fillStyle = grad;
              ctx.fillRect(0, 0, 64, 64);
              gTex.refresh();
            }
          }

          this.createAnimations();

          this.cursors = this.input.keyboard!.createCursorKeys();
          this.keys = {
            a: this.input.keyboard!.addKey('A', false),
            d: this.input.keyboard!.addKey('D', false),
            w: this.input.keyboard!.addKey('W', false),
            s: this.input.keyboard!.addKey('S', false),
            j: this.input.keyboard!.addKey('J', false),
            z: this.input.keyboard!.addKey('Z', false),
            k: this.input.keyboard!.addKey('K', false),
            x: this.input.keyboard!.addKey('X', false),
            l: this.input.keyboard!.addKey('L', false),
            e: this.input.keyboard!.addKey('E', false),
            space: this.input.keyboard!.addKey('SPACE', false),
            shift: this.input.keyboard!.addKey('SHIFT', false),
          };

          this.buildBiome(0, seedStr);

          bridgeRef.current = {
            setPaused: (p: boolean) => {
              this.state.paused = p;
              this.physics.world.isPaused = p;
              if (this.input.keyboard) {
                this.input.keyboard.enabled = !p;
              }
              this.syncHud();
            },
            setTouchInput: (k, down) => {
              this.touch[k] = down;
            },
            resolvePuzzle: (shrineId, correct, rewardWeapon, rewardRelic) => {
              this.state.paused = false;
              this.physics.world.isPaused = false;
              if (this.input.keyboard) this.input.keyboard.enabled = true;
              const item = this.interactables.find((it) => it.id === shrineId);
              if (!item) return;
              if (correct) {
                item.used = true;
                item.sprite.setTexture('icon_chest_open');
                if (item.grantsKey) {
                  this.state.hasKey = true;
                }
                if (rewardWeapon) {
                  this.state.weaponId = rewardWeapon;
                }
                if (rewardRelic && !this.state.relics.includes(rewardRelic)) {
                  this.state.relics.push(rewardRelic);
                  if (rewardRelic === 'vanguard_crest') {
                    this.state.maxHp += 1;
                    this.state.hp = Math.min(this.state.maxHp, this.state.hp + 2);
                  }
                }
                this.state.score += 120;
                cluesSolvedRef.current += 1;
                playSfxRef.current('unlock');
                this.showBanner(
                  item.grantsKey
                    ? 'Rune Key Acquired! Reach the Sealed Gate!'
                    : rewardWeapon
                      ? `Equipped ${HOLLOW_WEAPONS[rewardWeapon].name}!`
                      : 'Relic Activated!'
                );
              } else {
                this.state.hp = Math.max(1, this.state.hp - 1);
                playSfxRef.current('hurt');
                this.showBanner('Wrong Rune — Try the Shrine Again');
              }
              this.syncHud();
            },
            switchWeapon: (id) => {
              this.state.weaponId = id;
              this.showBanner(`Equipped: ${HOLLOW_WEAPONS[id].name}`);
              this.syncHud();
            },
            restartBiome: (bIdx, newSeed, carry) => {
              this.state.biomeIndex = bIdx;
              this.state.seedStr = newSeed;
              this.state.dead = false;
              this.state.victory = false;
              this.state.paused = false;
              this.physics.world.isPaused = false;
              if (carry) {
                this.state.hp = carry.hp ?? 5;
                this.state.maxHp = carry.maxHp ?? 5;
                this.state.score = carry.score ?? 0;
                this.state.maxCombo = carry.maxCombo ?? 0;
                this.state.weaponId = carry.weaponId ?? 'broadsword';
                this.state.relics = carry.relics ? [...carry.relics] : [];
              } else {
                this.state.hp = 5;
                this.state.maxHp = 5;
                this.state.score = 0;
                this.state.combo = 0;
                this.state.maxCombo = 0;
                this.state.weaponId = 'broadsword';
                this.state.relics = [];
              }
              this.buildBiome(bIdx, newSeed);
            },
          };
        }

        private createAnimations() {
          if (!this.anims.exists('h_idle')) {
            this.anims.create({ key: 'h_idle', frames: this.anims.generateFrameNumbers('hero_idle'), frameRate: 7, repeat: -1 });
            this.anims.create({ key: 'h_run', frames: this.anims.generateFrameNumbers('hero_run'), frameRate: 11, repeat: -1 });
            this.anims.create({ key: 'h_jump', frames: this.anims.generateFrameNumbers('hero_jump'), frameRate: 9, repeat: 0 });
            this.anims.create({ key: 'h_attack', frames: this.anims.generateFrameNumbers('hero_attack'), frameRate: 16, repeat: 0 });
            this.anims.create({ key: 'h_air_attack', frames: this.anims.generateFrameNumbers('hero_air_attack'), frameRate: 16, repeat: 0 });
            this.anims.create({ key: 'h_crouch', frames: this.anims.generateFrameNumbers('hero_crouch'), frameRate: 6, repeat: 0 });
            this.anims.create({ key: 'h_hurt', frames: this.anims.generateFrameNumbers('hero_hurt'), frameRate: 8, repeat: 0 });
            this.anims.create({ key: 'h_death', frames: this.anims.generateFrameNumbers('hero_death'), frameRate: 9, repeat: 0 });
            this.anims.create({
              key: 'h_special',
              frames: this.anims.generateFrameNumbers('hero_special', { start: 0, end: 8 }),
              frameRate: 18,
              repeat: 0,
            });
            this.anims.create({ key: 'torch_burn', frames: this.anims.generateFrameNumbers('corr_torch'), frameRate: 9, repeat: -1 });
            this.anims.create({ key: 'v_idle', frames: this.anims.generateFrameNumbers('boss_idle'), frameRate: 8, repeat: -1 });
            this.anims.create({ key: 'v_walk', frames: this.anims.generateFrameNumbers('boss_walk'), frameRate: 9, repeat: -1 });
            this.anims.create({ key: 'v_run', frames: this.anims.generateFrameNumbers('boss_run'), frameRate: 12, repeat: -1 });
            this.anims.create({ key: 'v_attack', frames: this.anims.generateFrameNumbers('boss_attack'), frameRate: 11, repeat: 0 });
            this.anims.create({ key: 'v_hurt', frames: this.anims.generateFrameNumbers('boss_hurt'), frameRate: 8, repeat: 0 });

            this.anims.create({
              key: 'e_ghost',
              frames: [1, 2, 3, 4].map((i) => ({ key: `ghost_${i}` })),
              frameRate: 7,
              repeat: -1,
            });
            this.anims.create({
              key: 'e_gato',
              frames: [1, 2, 3, 4].map((i) => ({ key: `gato_${i}` })),
              frameRate: 9,
              repeat: -1,
            });
            this.anims.create({
              key: 'e_skel',
              frames: [1, 2, 3, 4, 5, 6, 7, 8].map((i) => ({ key: `skel_${i}` })),
              frameRate: 10,
              repeat: -1,
            });
            this.anims.create({
              key: 'fx_edie',
              frames: [1, 2, 3, 4, 5].map((i) => ({ key: `edie_${i}` })),
              frameRate: 12,
              repeat: 0,
            });
          }
        }

        private clearLevel() {
          this.children.removeAll(true);
          this.bgLayers = [];
          this.torchGroup = [];
          this.interactables = [];
          this.boss = null;
          this.bossState.telegraphIcon = null;
        }

        private buildBiome(biomeIndex: number, seedString: string) {
          this.clearLevel();
          this.state.biomeIndex = biomeIndex;
          this.state.hasKey = biomeIndex === 3; // Boss room unlocks upon defeating Vampire Boss
          this.bossSummoned = false;
          this.jumpsLeft = 2;
          const isBossRoom = biomeIndex === 3;
          const roomWidth = isBossRoom ? 980 : WORLD_W;

          this.physics.world.setBounds(0, 0, roomWidth, H);
          this.cameras.main.setBounds(0, 0, roomWidth, H);

          const rng = mulberry32(hashSeed(`${seedString}:biome_${biomeIndex}`));

          // Seamless 2x integer-scaled Parallax backgrounds per biome (224px -> 448px)
          if (biomeIndex === 0) {
            this.addParallax('cem_bg', 0, 0, W, H, 0.05, 2.02);
            this.addParallax('cem_mnt', 0, H - 300, W, 300, 0.18, 1.7);
            this.addParallax('cem_grave', 0, H - 220, W, 200, 0.36, 1.65);
          } else if (biomeIndex === 1) {
            this.addParallax('woods_back', 0, 0, W, H, 0.06, 2.02);
            this.addParallax('woods_far', 0, 0, W, H, 0.16, 2.02);
            this.addParallax('woods_mid', 0, 0, W, H, 0.32, 2.02);
            this.addParallax('woods_near', 0, 0, W, H, 0.48, 2.02);
          } else {
            this.addParallax('corr_back', 0, 0, W, H, 0.08, 2.02);
            this.addParallax('corr_far', 0, 0, W, H, 0.18, 2.02);
            this.addParallax('corr_mid', 0, 0, W, H, 0.32, 2.02);
            this.addParallax('corr_near', 0, 0, W, H, 0.45, 2.02);
          }

          // Ground floor using real pixel-art tileset TileSprite + StaticBody collider
          this.platforms = this.physics.add.staticGroup();
          const groundTex =
            biomeIndex === 0
              ? { key: 'cem_tileset', frame: 'cem_ground' }
              : biomeIndex === 1
                ? { key: 'woods_tileset', frame: 'woods_ground' }
                : { key: 'corr_tileset', frame: 'corr_ground' };

          const groundY = H - 36;
          this.add
            .tileSprite(roomWidth / 2, H - 21, roomWidth, 42, groundTex.key, groundTex.frame)
            .setDepth(2);
          const groundCollider = this.add.zone(roomWidth / 2, groundY + 18, roomWidth, 36);
          this.physics.add.existing(groundCollider, true);
          this.platforms.add(groundCollider);

          // Decorative pixel-art props & Warm Torch / Firefly Atmosphere
          for (let px = 140; px < roomWidth - 160; px += 220 + Math.floor(rng() * 80)) {
            if (biomeIndex === 0) {
              const propKey = rng() > 0.55 ? 'cem_tree' : rng() > 0.3 ? 'cem_statue' : 'cem_stone';
              this.add.image(px, groundY, propKey).setOrigin(0.5, 1).setScale(1.35).setDepth(1).setAlpha(0.92);
              const ff = this.add.circle(px, groundY - 60 - rng() * 90, 2.5, 0x93c5fd, 0.75).setDepth(3);
              this.tweens.add({ targets: ff, y: ff.y - 22, alpha: 0.15, duration: 1500, yoyo: true, repeat: -1 });
            } else if (biomeIndex === 1) {
              const propKey = rng() > 0.45 ? 'woods_tree' : 'woods_tomb';
              this.add.image(px, groundY, propKey).setOrigin(0.5, 1).setScale(1.15).setDepth(1).setAlpha(0.92);
              const ff = this.add.circle(px, groundY - 50 - rng() * 110, 2.5, 0xfde047, 0.8).setDepth(3);
              this.tweens.add({ targets: ff, x: ff.x + 18, alpha: 0.2, duration: 1300, yoyo: true, repeat: -1 });
            } else {
              if (rng() > 0.45) {
                this.add.image(px - 32, groundY, 'cem_tileset', 'cem_pillar').setOrigin(0.5, 1).setScale(1.5).setDepth(1).setAlpha(0.75);
              }
              const t = this.add.sprite(px, groundY - 54, 'corr_torch').setScale(1.6).setDepth(1);
              t.play('torch_burn');
              this.torchGroup.push(t);
              const glow = this.add
                .image(px, groundY - 58, 'hollow_glow')
                .setScale(2.4)
                .setBlendMode(Phaser.BlendModes.ADD)
                .setAlpha(0.58)
                .setDepth(2);
              this.tweens.add({
                targets: glow,
                scale: 2.05,
                alpha: 0.35,
                duration: 420 + Math.floor(rng() * 260),
                yoyo: true,
                repeat: -1,
              });
            }
          }

          // Seeded elevated bordered pixel platforms
          const platConfigs = isBossRoom
            ? [
                { x: 210, y: 295, w: 144 },
                { x: 760, y: 295, w: 144 },
              ]
            : [
                { x: 340, y: 315, w: 144 },
                { x: 640, y: 245 + Math.floor(rng() * 35), w: 160 },
                { x: 960, y: 300 - Math.floor(rng() * 30), w: 160 },
                { x: 1290, y: 235 + Math.floor(rng() * 35), w: 160 },
                { x: 1580, y: 310, w: 144 },
              ];

          for (const pc of platConfigs) {
            if (biomeIndex === 0) {
              const capW = 16;
              const midW = Math.max(32, pc.w - capW * 2);
              this.add.image(pc.x - midW / 2 - capW / 2, pc.y, 'cem_tileset', 'cem_plat_l').setDepth(2);
              this.add.tileSprite(pc.x, pc.y, midW, 32, 'cem_tileset', 'cem_plat_m').setDepth(2);
              this.add.image(pc.x + midW / 2 + capW / 2, pc.y, 'cem_tileset', 'cem_plat_r').setDepth(2);
            } else if (biomeIndex === 1) {
              const capW = 32;
              const midW = Math.max(16, pc.w - capW * 2);
              this.add.image(pc.x - midW / 2 - capW / 2, pc.y, 'woods_tileset', 'woods_plat_l').setDepth(2);
              this.add.tileSprite(pc.x, pc.y, midW, 32, 'woods_tileset', 'woods_plat_m').setDepth(2);
              this.add.image(pc.x + midW / 2 + capW / 2, pc.y, 'woods_tileset', 'woods_plat_r').setDepth(2);
            } else {
              this.add.tileSprite(pc.x, pc.y, pc.w, 28, 'corr_tileset', 'corr_plat').setDepth(2);
            }
            const pZone = this.add.zone(pc.x, pc.y - 2, pc.w, 22);
            this.physics.add.existing(pZone, true);
            this.platforms.add(pZone);
          }

          // Hero setup
          this.hero = this.physics.add.sprite(96, groundY - 10, 'hero_idle');
          this.hero.setOrigin(0.5, 1).setScale(1.35).setDepth(6).setCollideWorldBounds(true);
          const hb = this.hero.body as Phaser.Physics.Arcade.Body;
          hb.setSize(28, 44).setOffset(66, 46);
          this.hero.play('h_idle');

          this.cameras.main.startFollow(this.hero, true, 0.12, 0.12);
          this.physics.add.collider(this.hero, this.platforms);

          this.heroProjectiles = this.physics.add.group({ allowGravity: false });
          this.enemyProjectiles = this.physics.add.group({ allowGravity: false });
          this.enemies = this.physics.add.group();

          // Shrines (English Clue Locks + Weapon/Relic Upgrades) & Sealed Door
          if (!isBossRoom) {
            const weaponChoices: WeaponDef['id'][] = ['twinblade', 'grimoire', 'broadsword'];
            const relicChoices: RelicDef['id'][] = ['vanguard_crest', 'swift_boots', 'scholars_sigil'];

            const shrine1 = this.add
              .image(640, platConfigs[1].y - 14, 'icon_chest_closed')
              .setOrigin(0.5, 1)
              .setScale(2.2)
              .setDepth(4);
            this.interactables.push({
              id: `shrine_${biomeIndex}_1`,
              kind: 'shrine',
              sprite: shrine1,
              x: shrine1.x,
              y: shrine1.y,
              used: false,
              grantsKey: false,
              rewardWeapon: weaponChoices[biomeIndex % weaponChoices.length],
              rewardRelic: relicChoices[biomeIndex % relicChoices.length],
            });

            const shrine2 = this.add
              .image(1460, groundY, 'icon_chest_closed')
              .setOrigin(0.5, 1)
              .setScale(2.4)
              .setDepth(4);
            this.interactables.push({
              id: `shrine_${biomeIndex}_key`,
              kind: 'shrine',
              sprite: shrine2,
              x: shrine2.x,
              y: shrine2.y,
              used: false,
              grantsKey: true,
            });

            const potion = this.add
              .image(960, platConfigs[2].y - 14, 'icon_potion')
              .setOrigin(0.5, 1)
              .setScale(2.0)
              .setDepth(4);
            this.interactables.push({
              id: `potion_${biomeIndex}`,
              kind: 'potion',
              sprite: potion,
              x: potion.x,
              y: potion.y,
              used: false,
              grantsKey: false,
            });

            const door = this.add
              .image(roomWidth - 82, groundY, 'icon_door')
              .setOrigin(0.5, 1)
              .setScale(3.6)
              .setDepth(4);
            this.interactables.push({
              id: `door_${biomeIndex}`,
              kind: 'door',
              sprite: door,
              x: door.x,
              y: door.y,
              used: false,
              grantsKey: false,
            });

            // Spawn 3 distinct enemy types across biome
            const enemySpecs: Array<{ kind: 'skel' | 'ghost' | 'gato'; x: number; y: number }> = [
              { kind: 'skel', x: 430, y: groundY },
              { kind: 'gato', x: 780, y: groundY },
              { kind: 'ghost', x: 650, y: 170 },
              { kind: 'skel', x: 1120, y: groundY },
              { kind: 'ghost', x: 1290, y: 165 },
              { kind: 'gato', x: 1620, y: groundY },
            ];
            for (const sp of enemySpecs) {
              this.spawnEnemy(sp.kind, sp.x + Math.floor((rng() - 0.5) * 40), sp.y);
            }
          } else {
            // Spawn 2-Phase Vampire Boss
            this.spawnBoss(roomWidth - 180, groundY);
          }

          this.physics.add.collider(this.enemies, this.platforms);
          this.physics.add.overlap(this.hero, this.enemies, (_h, e) => {
            this.damageHero(1, (e as Phaser.Physics.Arcade.Sprite).x);
          });
          this.physics.add.overlap(this.hero, this.enemyProjectiles, (_h, p) => {
            p.destroy();
            this.damageHero(1, this.hero.x + 20);
          });
          this.physics.add.overlap(this.heroProjectiles, this.enemies, (proj, enemy) => {
            const p = proj as Phaser.Physics.Arcade.Image;
            const e = enemy as Phaser.Physics.Arcade.Sprite;
            if (!p.getData('pierce')) p.destroy();
            const dmg = Math.round(HOLLOW_WEAPONS[this.state.weaponId].rangedDamage * this.getDmgMult());
            this.hitEnemy(e, dmg, p.x);
          });

          if (this.boss) {
            this.physics.add.collider(this.boss, this.platforms);
            this.physics.add.overlap(this.hero, this.boss, () => {
              this.damageHero(1, this.boss!.x);
            });
            this.physics.add.overlap(this.heroProjectiles, this.boss, (proj) => {
              const p = proj as Phaser.Physics.Arcade.Image;
              if (!p.getData('pierce')) p.destroy();
              const dmg = Math.round(HOLLOW_WEAPONS[this.state.weaponId].rangedDamage * this.getDmgMult());
              this.hitBoss(dmg);
            });
          }

          this.showBanner(`${BIOMES[biomeIndex].name}`);
          this.syncHud();
        }

        private addParallax(key: string, x: number, y: number, w: number, h: number, factor: number, scale = 1) {
          const ts = this.add
            .tileSprite(x + w / 2, y + h / 2, w, h, key)
            .setTileScale(scale, scale)
            .setScrollFactor(0)
            .setDepth(0);
          this.bgLayers.push({ img: ts, factor });
        }

        private triggerHitstop(ms = 48) {
          if (this.hitstopActive || this.state.paused) return;
          this.hitstopActive = true;
          this.physics.world.pause();
          this.anims.pauseAll();
          window.setTimeout(() => {
            this.hitstopActive = false;
            if (!this.state.paused && this.scene.isActive()) {
              this.physics.world.resume();
              this.anims.resumeAll();
            }
          }, ms);
        }

        private spawnEnemy(kind: 'skel' | 'ghost' | 'gato', x: number, y: number) {
          const tex = kind === 'skel' ? 'skel_1' : kind === 'ghost' ? 'ghost_1' : 'gato_1';
          const sp = this.enemies.create(x, y, tex) as Phaser.Physics.Arcade.Sprite;
          sp.setOrigin(0.5, 1).setDepth(5);
          const body = sp.body as Phaser.Physics.Arcade.Body;
          if (kind === 'ghost') {
            sp.setScale(1.25);
            body.setAllowGravity(false);
            body.setSize(28, 52);
            sp.play('e_ghost');
          } else if (kind === 'gato') {
            sp.setScale(1.1);
            body.setSize(68, 38).setOffset(14, 15);
            sp.play('e_gato');
          } else {
            sp.setScale(1.35);
            body.setSize(28, 44).setOffset(8, 8);
            sp.play('e_skel');
          }
          sp.setData('kind', kind);
          sp.setData('hp', kind === 'gato' ? 50 : kind === 'skel' ? 60 : 40);
          sp.setData('baseY', y);
          sp.setData('dir', -1);
          sp.setData('aiState', 'patrol');
          sp.setData('nextAction', this.time.now + 1200);
          sp.setCollideWorldBounds(true);

          const tele = this.add
            .text(x, y - 62, '!', {
              fontFamily: 'monospace',
              fontSize: '18px',
              fontStyle: 'bold',
              color: '#facc15',
            })
            .setOrigin(0.5)
            .setVisible(false)
            .setDepth(9);
          sp.setData('tele', tele);
        }

        private spawnBoss(x: number, y: number) {
          const b = this.physics.add.sprite(x, y, 'boss_idle');
          b.setOrigin(0.5, 1).setScale(2.0).setDepth(5).setCollideWorldBounds(true);
          (b.body as Phaser.Physics.Arcade.Body).setSize(34, 52).setOffset(10, 8);
          b.play('v_idle');
          this.boss = b;
          this.bossState = {
            hp: 280,
            maxHp: 280,
            phase: 1,
            aiTimer: this.time.now + 1200,
            attacking: false,
            facing: -1,
            telegraphIcon: this.add
              .text(x, y - 125, '!', {
                fontFamily: 'monospace',
                fontSize: '22px',
                fontStyle: 'bold',
                color: '#fb7185',
              })
              .setOrigin(0.5)
              .setVisible(false)
              .setDepth(9),
          };
          playSfxRef.current('boss');
        }

        private getDmgMult(): number {
          return this.state.relics.includes('scholars_sigil') ? 1.3 : 1.0;
        }

        private showBanner(msg: string) {
          this.state.banner = msg;
          this.state.bannerUntil = this.time.now + 2600;
        }

        private emitHitSparks(x: number, y: number, tint: number) {
          const emitter = this.add.particles(x, y, 'corr_torch', {
            frame: 'spark_px',
            speed: { min: 60, max: 190 },
            angle: { min: 0, max: 360 },
            scale: { start: 1.8, end: 0 },
            lifespan: 280,
            quantity: 10,
            tint,
            emitting: false,
          });
          emitter.setDepth(10);
          emitter.explode(10);
          this.time.delayedCall(350, () => emitter.destroy());
        }

        private floatDamage(x: number, y: number, amt: number, color = '#fde047') {
          const t = this.add
            .text(x, y - 40, `-${amt}`, {
              fontFamily: 'monospace',
              fontSize: '14px',
              fontStyle: 'bold',
              color,
            })
            .setOrigin(0.5)
            .setDepth(12);
          this.tweens.add({
            targets: t,
            y: y - 76,
            alpha: 0,
            duration: 520,
            onComplete: () => t.destroy(),
          });
        }

        private hitEnemy(enemy: Phaser.Physics.Arcade.Sprite, dmg: number, fromX: number, heavy = false) {
          if (!enemy.active) return;
          const hp = Number(enemy.getData('hp') || 0) - dmg;
          enemy.setData('hp', hp);
          enemy.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
          this.time.delayedCall(90, () => {
            if (enemy.active) enemy.clearTint();
          });
          const body = enemy.body as Phaser.Physics.Arcade.Body;
          body.setVelocityX(enemy.x >= fromX ? (heavy ? 210 : 135) : (heavy ? -210 : -135));
          this.emitHitSparks(enemy.x, enemy.y - 24, heavy ? 0xfb7185 : 0xfacc15);
          this.floatDamage(enemy.x, enemy.y, dmg, heavy ? '#fb7185' : '#fde047');
          this.cameras.main.shake(heavy ? 110 : 70, heavy ? 0.007 : 0.004);
          if (heavy || hp <= 0) this.triggerHitstop(heavy ? 52 : 38);
          playSfxRef.current('hit');

          this.state.combo += 1;
          this.state.maxCombo = Math.max(this.state.maxCombo, this.state.combo);

          if (hp <= 0) {
            const tele = enemy.getData('tele') as Phaser.GameObjects.Text | undefined;
            tele?.destroy();
            const fx = this.add.sprite(enemy.x, enemy.y, 'edie_1').setOrigin(0.5, 1).setScale(1.4).setDepth(8);
            fx.play('fx_edie');
            fx.once('animationcomplete', () => fx.destroy());
            enemy.destroy();
            this.state.score += 65 + Math.min(40, this.state.combo * 5);
            this.syncHud();
          }
        }

        private hitBoss(dmg: number) {
          if (!this.boss || !this.boss.active) return;
          this.bossState.hp = Math.max(0, this.bossState.hp - dmg);
          this.boss.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
          this.time.delayedCall(90, () => {
            if (this.boss?.active) {
              this.boss.clearTint();
              if (this.bossState.phase === 2) this.boss.setTint(0xfca5a5);
            }
          });
          this.emitHitSparks(this.boss.x, this.boss.y - 45, 0xf43f5e);
          this.floatDamage(this.boss.x, this.boss.y - 25, dmg, '#fb7185');
          this.cameras.main.shake(95, 0.0065);
          this.triggerHitstop(42);
          playSfxRef.current('hit');

          this.state.combo += 1;
          this.state.maxCombo = Math.max(this.state.maxCombo, this.state.combo);

          if (this.bossState.phase === 1 && this.bossState.hp <= this.bossState.maxHp * 0.5 && this.bossState.hp > 0) {
            this.bossState.phase = 2;
            this.boss.setTint(0xfca5a5);
            this.cameras.main.shake(260, 0.012);
            this.showBanner('Phase 2: Lord Malakor Enrages!');
            playSfxRef.current('boss');
            if (!this.bossSummoned && this.enemies.countActive(true) === 0) {
              this.bossSummoned = true;
              this.spawnEnemy('ghost', this.boss.x > 490 ? 220 : 760, 210);
            }
          }

          if (this.bossState.hp <= 0) {
            this.bossState.telegraphIcon?.destroy();
            const fx = this.add.sprite(this.boss.x, this.boss.y, 'edie_1').setOrigin(0.5, 1).setScale(2.5).setDepth(8);
            fx.play('fx_edie');
            this.boss.destroy();
            this.boss = null;
            this.state.score += 500;
            this.state.victory = true;
            this.showBanner('VICTORY! The Hollow Lexicon is Restored!');
            playSfxRef.current('unlock');
            void submitFinalRunRef.current(this.state.score, this.state.maxCombo, true);
          }
          this.syncHud();
        }

        private damageHero(amt: number, sourceX: number) {
          if (this.state.dead || this.state.victory) return;
          if (this.time.now < this.state.invulnUntil) return;
          this.state.hp = Math.max(0, this.state.hp - amt);
          this.state.combo = 0;
          this.state.invulnUntil = this.time.now + 1100;
          this.cameras.main.shake(150, 0.01);
          playSfxRef.current('hurt');

          const body = this.hero.body as Phaser.Physics.Arcade.Body;
          body.setVelocityY(-220);
          body.setVelocityX(this.hero.x >= sourceX ? 210 : -210);
          this.hero.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
          this.time.delayedCall(120, () => {
            if (this.hero.active) this.hero.clearTint();
          });

          if (this.state.hp <= 0) {
            this.state.dead = true;
            body.setVelocityX(0);
            this.hero.play('h_death');
            this.showBanner('You Have Fallen in the Hollow...');
            void submitFinalRunRef.current(this.state.score, this.state.maxCombo, false);
          }
          this.syncHud();
        }

        private performMelee() {
          const wDef = HOLLOW_WEAPONS[this.state.weaponId];
          if (this.time.now < this.state.nextAttackAt) return;
          this.state.nextAttackAt = this.time.now + wDef.attackCooldownMs;
          this.state.attackUntil = this.time.now + 240;
          this.state.comboStep = (this.state.comboStep + 1) % 3;
          const isFinisher = this.state.comboStep === 2;

          const body = this.hero.body as Phaser.Physics.Arcade.Body;
          if (!body.blocked.down) {
            this.hero.play('h_air_attack', true);
          } else {
            this.hero.play(isFinisher ? 'h_special' : 'h_attack', true);
          }
          playSfxRef.current('slash');

          const reach = wDef.rangePx + (isFinisher ? 20 : 0);
          const hitX = this.hero.x + this.state.facing * (reach * 0.65);
          const hitY = this.hero.y - 30;
          const dmg = Math.round(
            (wDef.meleeDamage + this.state.comboStep * 6) * (isFinisher ? 1.35 : 1.0) * this.getDmgMult()
          );

          this.enemies.getChildren().forEach((obj) => {
            const e = obj as Phaser.Physics.Arcade.Sprite;
            if (e.active && Phaser.Math.Distance.Between(hitX, hitY, e.x, e.y - 24) <= reach) {
              this.hitEnemy(e, dmg, this.hero.x, isFinisher);
            }
          });
          if (this.boss && this.boss.active && Phaser.Math.Distance.Between(hitX, hitY, this.boss.x, this.boss.y - 45) <= reach + 24) {
            this.hitBoss(dmg);
          }
        }

        private performRanged() {
          const wDef = HOLLOW_WEAPONS[this.state.weaponId];
          if (this.time.now < this.state.nextRangedAt) return;
          this.state.nextRangedAt = this.time.now + wDef.rangedCooldownMs;
          this.state.attackUntil = this.time.now + 220;
          this.hero.play('h_special', true);
          playSfxRef.current('bolt');

          const proj = this.heroProjectiles.create(
            this.hero.x + this.state.facing * 26,
            this.hero.y - 32,
            'icon_relic'
          ) as Phaser.Physics.Arcade.Image;
          proj.setScale(1.3).setTint(wDef.tint).setDepth(7);
          proj.setData('pierce', this.state.weaponId === 'grimoire');
          const pb = proj.body as Phaser.Physics.Arcade.Body;
          pb.setVelocityX(this.state.facing * 430);
          this.time.delayedCall(1200, () => {
            if (proj.active) proj.destroy();
          });
        }

        private performDash() {
          if (this.time.now < this.state.nextDashAt) return;
          const cd = this.state.relics.includes('swift_boots') ? 550 : 800;
          this.state.nextDashAt = this.time.now + cd;
          this.state.dashUntil = this.time.now + 190;
          this.state.invulnUntil = Math.max(this.state.invulnUntil, this.time.now + 230);
          playSfxRef.current('dash');
          this.hero.play('h_crouch', true);
          const body = this.hero.body as Phaser.Physics.Arcade.Body;
          body.setVelocityX(this.state.facing * 450);
          this.emitHitSparks(this.hero.x, this.hero.y - 16, 0x38bdf8);
          for (const delay of [0, 55, 110]) {
            this.time.delayedCall(delay, () => {
              if (!this.hero.active) return;
              const ghost = this.add
                .sprite(this.hero.x, this.hero.y, 'hero_crouch', 0)
                .setOrigin(0.5, 1)
                .setScale(1.35)
                .setFlipX(this.state.facing < 0)
                .setTint(0x38bdf8)
                .setAlpha(0.45)
                .setDepth(5);
              this.tweens.add({ targets: ghost, alpha: 0, duration: 180, onComplete: () => ghost.destroy() });
            });
          }
        }

        private tryInteract() {
          const near = this.interactables.find(
            (it) => !it.used && Phaser.Math.Distance.Between(this.hero.x, this.hero.y, it.x, it.y) < 76
          );
          if (!near) return;
          if (near.kind === 'potion') {
            near.used = true;
            near.sprite.setVisible(false);
            this.state.hp = Math.min(this.state.maxHp, this.state.hp + 2);
            playSfxRef.current('unlock');
            this.showBanner('+2 HP Restored!');
            this.syncHud();
            return;
          }
          if (near.kind === 'door') {
            if (!this.state.hasKey) {
              this.showBanner('Door Sealed — Solve the Key Shrine First!');
              playSfxRef.current('hurt');
              this.syncHud();
              return;
            }
            near.used = true;
            near.sprite.setTexture('icon_door_open');
            playSfxRef.current('unlock');
            const nextBiome = this.state.biomeIndex + 1;
            if (nextBiome < BIOMES.length) {
              this.state.score += 180;
              void saveGameState('lexicon_hollow', this.state.score, {
                seed: this.state.seedStr,
                biomeIndex: nextBiome,
                hp: this.state.hp,
                maxHp: this.state.maxHp,
                score: this.state.score,
                maxCombo: this.state.maxCombo,
                weaponId: this.state.weaponId,
                relics: this.state.relics,
                cluesSolved: cluesSolvedRef.current,
              });
              this.buildBiome(nextBiome, this.state.seedStr);
            }
            return;
          }
          if (near.kind === 'shrine') {
            this.state.paused = true;
            this.physics.world.isPaused = true;
            if (this.input.keyboard) this.input.keyboard.enabled = false;
            const bank = cluesRef.current;
            const puz = bank[(this.state.biomeIndex * 2 + (near.grantsKey ? 1 : 0)) % bank.length];
            setPuzzleFeedback(null);
            setActivePuzzle({
              shrineId: near.id,
              puzzle: puz,
              grantsKey: near.grantsKey,
              rewardWeapon: near.rewardWeapon,
              rewardRelic: near.rewardRelic,
            });
            this.syncHud();
          }
        }

        update(time: number) {
          if (this.state.paused || this.state.dead || this.state.victory) return;
          if (document.activeElement?.tagName === 'INPUT') return;

          // Scroll parallax
          const camX = this.cameras.main.scrollX;
          for (const bl of this.bgLayers) {
            bl.img.tilePositionX = camX * bl.factor;
          }

          // Hero i-frames flicker
          if (time < this.state.invulnUntil) {
            this.hero.setAlpha(Math.floor(time / 60) % 2 === 0 ? 0.45 : 1);
          } else {
            this.hero.setAlpha(1);
          }

          const body = this.hero.body as Phaser.Physics.Arcade.Body;
          if (body.blocked.down) {
            this.jumpsLeft = 2;
            this.coyoteUntil = time + 110;
          }
          const speedMult = this.state.relics.includes('swift_boots') ? 1.18 : 1.0;
          const moveSpeed = 210 * speedMult;

          if (time >= this.state.dashUntil) {
            const left = this.cursors.left.isDown || this.keys.a.isDown || this.touch.left;
            const right = this.cursors.right.isDown || this.keys.d.isDown || this.touch.right;
            if (left && !right) {
              body.setVelocityX(-moveSpeed);
              this.state.facing = -1;
              this.hero.setFlipX(true);
            } else if (right && !left) {
              body.setVelocityX(moveSpeed);
              this.state.facing = 1;
              this.hero.setFlipX(false);
            } else {
              body.setVelocityX(0);
            }

            const jumpPressed =
              Phaser.Input.Keyboard.JustDown(this.cursors.up) ||
              Phaser.Input.Keyboard.JustDown(this.keys.w) ||
              Phaser.Input.Keyboard.JustDown(this.keys.space) ||
              this.touch.jump;
            if (jumpPressed) {
              this.touch.jump = false;
              if (body.blocked.down || time <= this.coyoteUntil) {
                body.setVelocityY(-435);
                this.jumpsLeft = 1;
                this.coyoteUntil = 0;
              } else if (this.jumpsLeft > 0) {
                body.setVelocityY(-395);
                this.jumpsLeft -= 1;
                this.emitHitSparks(this.hero.x, this.hero.y - 6, 0xbae6fd);
                playSfxRef.current('dash');
              }
            }
          }

          if (Phaser.Input.Keyboard.JustDown(this.keys.j) || Phaser.Input.Keyboard.JustDown(this.keys.z) || this.touch.attack) {
            this.touch.attack = false;
            this.performMelee();
          }
          if (Phaser.Input.Keyboard.JustDown(this.keys.k) || Phaser.Input.Keyboard.JustDown(this.keys.x) || this.touch.ranged) {
            this.touch.ranged = false;
            this.performRanged();
          }
          if (Phaser.Input.Keyboard.JustDown(this.keys.shift) || Phaser.Input.Keyboard.JustDown(this.keys.l) || this.touch.dash) {
            this.touch.dash = false;
            this.performDash();
          }
          if (Phaser.Input.Keyboard.JustDown(this.keys.e) || this.touch.interact) {
            this.touch.interact = false;
            this.tryInteract();
          }

          // Hero Animation state
          if (time >= this.state.attackUntil && time >= this.state.dashUntil) {
            if (!body.blocked.down) {
              if (this.hero.anims.currentAnim?.key !== 'h_jump') this.hero.play('h_jump', true);
            } else if (Math.abs(body.velocity.x) > 10) {
              this.hero.play('h_run', true);
            } else {
              this.hero.play('h_idle', true);
            }
          }

          // Enemy AI + Telegraphs
          this.enemies.getChildren().forEach((obj) => {
            const e = obj as Phaser.Physics.Arcade.Sprite;
            if (!e.active) return;
            const kind = String(e.getData('kind'));
            const eb = e.body as Phaser.Physics.Arcade.Body;
            const dist = Phaser.Math.Distance.Between(e.x, e.y, this.hero.x, this.hero.y);
            const tele = e.getData('tele') as Phaser.GameObjects.Text | undefined;
            if (tele) tele.setPosition(e.x, e.y - 60);

            if (kind === 'ghost') {
              const baseY = Number(e.getData('baseY') || 180);
              e.y = baseY + Math.sin(time * 0.004 + e.x * 0.02) * 18;
              e.setFlipX(this.hero.x < e.x);
              if (dist < 380 && time > Number(e.getData('nextAction'))) {
                e.setData('nextAction', time + 2600);
                if (tele) tele.setVisible(true);
                this.time.delayedCall(450, () => {
                  if (tele) tele.setVisible(false);
                  if (!e.active || this.state.paused) return;
                  const orb = this.enemyProjectiles.create(e.x, e.y - 26, 'icon_potion') as Phaser.Physics.Arcade.Image;
                  orb.setScale(1.1).setTint(0xc084fc).setDepth(7);
                  this.physics.moveToObject(orb, this.hero, 185);
                  this.time.delayedCall(2200, () => {
                    if (orb.active) orb.destroy();
                  });
                });
              }
            } else {
              // Skeleton / Hell-Gato patrol + telegraphed lunge
              const dir = Number(e.getData('dir') || -1);
              if (dist < 250 && time > Number(e.getData('nextAction'))) {
                e.setData('nextAction', time + (kind === 'gato' ? 1900 : 2300));
                eb.setVelocityX(0);
                if (tele) tele.setVisible(true);
                const lungeDir = this.hero.x >= e.x ? 1 : -1;
                e.setFlipX(lungeDir > 0);
                this.time.delayedCall(380, () => {
                  if (tele) tele.setVisible(false);
                  if (e.active && !this.state.paused) {
                    (e.body as Phaser.Physics.Arcade.Body).setVelocityX(lungeDir * (kind === 'gato' ? 240 : 175));
                  }
                });
              } else if (Math.abs(eb.velocity.x) < 15) {
                const nextDir = eb.blocked.left ? 1 : eb.blocked.right ? -1 : dir;
                e.setData('dir', nextDir);
                eb.setVelocityX(nextDir * (kind === 'gato' ? 95 : 65));
                e.setFlipX(nextDir > 0);
              }
            }
          });

          // 2-Phase Vampire Boss AI
          if (this.boss && this.boss.active) {
            const bb = this.boss.body as Phaser.Physics.Arcade.Body;
            const dir = this.hero.x >= this.boss.x ? 1 : -1;
            this.boss.setFlipX(dir < 0);
            if (this.bossState.telegraphIcon) {
              this.bossState.telegraphIcon.setPosition(this.boss.x, this.boss.y - 126);
            }

            if (time > this.bossState.aiTimer && !this.bossState.attacking) {
              const cd = this.bossState.phase === 2 ? 1450 : 2100;
              this.bossState.aiTimer = time + cd;
              this.bossState.attacking = true;
              bb.setVelocityX(0);
              this.bossState.telegraphIcon?.setVisible(true);
              this.boss.play('v_attack', true);

              this.time.delayedCall(420, () => {
                this.bossState.telegraphIcon?.setVisible(false);
                if (!this.boss || !this.boss.active || this.state.paused) return;
                const d = this.hero.x >= this.boss.x ? 1 : -1;
                (this.boss.body as Phaser.Physics.Arcade.Body).setVelocityX(d * (this.bossState.phase === 2 ? 320 : 230));
                if (this.bossState.phase === 2) {
                  for (const vy of [-60, 0, 60]) {
                    const orb = this.enemyProjectiles.create(this.boss.x, this.boss.y - 50, 'icon_potion') as Phaser.Physics.Arcade.Image;
                    orb.setScale(1.3).setTint(0xf43f5e).setDepth(7);
                    (orb.body as Phaser.Physics.Arcade.Body).setVelocity(d * 240, vy);
                    this.time.delayedCall(2200, () => {
                      if (orb.active) orb.destroy();
                    });
                  }
                }
                this.time.delayedCall(450, () => {
                  this.bossState.attacking = false;
                  if (this.boss?.active) this.boss.play('v_walk', true);
                });
              });
            } else if (!this.bossState.attacking) {
              bb.setVelocityX(dir * (this.bossState.phase === 2 ? 95 : 65));
              if (this.boss.anims.currentAnim?.key !== 'v_walk') this.boss.play('v_walk', true);
            }
          }

          if (this.state.banner && time > this.state.bannerUntil) {
            this.state.banner = null;
          }

          if (Math.floor(time / 120) !== Math.floor((time - 16) / 120)) {
            this.syncHud();
          }
        }

        private syncHud() {
          const near = this.interactables.find(
            (it) => !it.used && Phaser.Math.Distance.Between(this.hero.x, this.hero.y, it.x, it.y) < 76
          );
          const nearLabel = near
            ? near.kind === 'door'
              ? this.state.hasKey
                ? '[E] Enter Sealed Gate'
                : 'Locked Gate (Find Key Shrine)'
              : near.kind === 'potion'
                ? '[E] Drink Healing Potion'
                : near.grantsKey
                  ? '[E] Unseal Rune Key Shrine'
                  : '[E] Inspect Loot Shrine'
            : null;

          setHud({
            hp: this.state.hp,
            maxHp: this.state.maxHp,
            biomeIndex: this.state.biomeIndex,
            biomeName: BIOMES[this.state.biomeIndex]?.name || 'The Hollow',
            score: this.state.score,
            combo: this.state.combo,
            maxCombo: this.state.maxCombo,
            hasKey: this.state.hasKey,
            weaponId: this.state.weaponId,
            relics: [...this.state.relics],
            enemiesLeft: this.enemies ? this.enemies.countActive(true) : 0,
            bossHp: this.boss?.active ? this.bossState.hp : null,
            bossMaxHp: this.boss?.active ? this.bossState.maxHp : null,
            bossPhase: this.bossState.phase,
            nearInteractable: nearLabel,
            banner: this.state.banner,
            status: this.state.dead
              ? 'dead'
              : this.state.victory
                ? 'victory'
                : this.state.paused
                  ? 'paused'
                  : 'playing',
          });
        }
      }

      gameInstance = new Phaser.Game({
        type: Phaser.AUTO,
        parent: hostRef.current,
        width: W,
        height: H,
        pixelArt: true,
        roundPixels: true,
        backgroundColor: '#090d16',
        scale: {
          mode: Phaser.Scale.FIT,
          autoCenter: Phaser.Scale.CENTER_BOTH,
        },
        physics: {
          default: 'arcade',
          arcade: {
            gravity: { x: 0, y: 980 },
            debug: false,
          },
        },
        scene: [HollowScene],
      });
      phaserGameRef.current = gameInstance;
    };

    void bootPhaser();

    const onVisibility = () => {
      if (document.hidden && bridgeRef.current) {
        bridgeRef.current.setPaused(true);
      }
    };
    document.addEventListener('visibilitychange', onVisibility);

    return () => {
      destroyed = true;
      document.removeEventListener('visibilitychange', onVisibility);
      bridgeRef.current = null;
      if (gameInstance) {
        gameInstance.destroy(true);
      }
      phaserGameRef.current = null;
      audioCtxRef.current?.close().catch(() => {});
      audioCtxRef.current = null;
    };
  }, []);

  const handleAnswerPuzzle = (opt: string) => {
    if (!activePuzzle) return;
    const ok = opt.toLowerCase() === activePuzzle.puzzle.answer.toLowerCase();
    if (ok) {
      setPuzzleFeedback({ ok: true, msg: 'Chính xác! Cổ ngữ đã được giải mã.' });
      const target = activePuzzle;
      window.setTimeout(() => {
        setActivePuzzle(null);
        bridgeRef.current?.resolvePuzzle(target.shrineId, true, target.rewardWeapon, target.rewardRelic);
      }, 650);
    } else {
      setPuzzleFeedback({
        ok: false,
        msg: `Chưa đúng! Gợi ý: ${activePuzzle.puzzle.hintVi}`,
      });
    }
  };

  return (
    <div className="space-y-3" data-testid="lexicon-hollow-game">
      {/* Top Action Bar */}
      <div className="aurora-glass flex flex-wrap items-center justify-between gap-2 rounded-2xl p-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white/80 px-3 py-1.5 font-bold hover:bg-white dark:bg-slate-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Thư viện
          </button>
          <span className="rounded-full bg-indigo-500/15 px-3 py-1 font-extrabold text-indigo-700 dark:text-sky-300">
            Lexicon: The Hollow · {hud.biomeName}
          </span>
          <div className="flex items-center gap-1 rounded-xl border border-slate-300/60 bg-white/70 px-2 py-1 dark:border-slate-700 dark:bg-slate-900">
            <span className="text-[10px] font-bold text-slate-500">Seed:</span>
            <input
              type="text"
              value={seedStr}
              onChange={(e) => setSeedStr(e.target.value.toUpperCase().slice(0, 16))}
              className="w-24 bg-transparent font-mono text-[11px] font-bold focus:outline-none"
            />
            <button
              type="button"
              onClick={() => {
                submittedRef.current = false;
                startTimeRef.current = Date.now();
                bridgeRef.current?.restartBiome(0, seedStr);
              }}
              className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-bold text-white"
            >
              Chơi Seed
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {savedRun && (
            <button
              type="button"
              onClick={() => {
                submittedRef.current = false;
                setSeedStr(savedRun.seed || 'HOLLOW-2026');
                bridgeRef.current?.restartBiome(savedRun.biomeIndex, savedRun.seed || 'HOLLOW-2026', savedRun);
                setSaveMsg(`Đã nạp Checkpoint Biome ${savedRun.biomeIndex + 1}!`);
              }}
              className="inline-flex items-center gap-1 rounded-xl bg-amber-500 px-3 py-1.5 font-bold text-slate-950"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Nạp Checkpoint (B{savedRun.biomeIndex + 1})
            </button>
          )}
          <button
            type="button"
            onClick={async () => {
              const payload: SavedHollowRun = {
                seed: seedStr,
                biomeIndex: hud.biomeIndex,
                hp: hud.hp,
                maxHp: hud.maxHp,
                score: hud.score,
                maxCombo: hud.maxCombo,
                weaponId: hud.weaponId,
                relics: hud.relics,
                cluesSolved: cluesSolvedRef.current,
              };
              await saveGameState('lexicon_hollow', hud.score, payload as unknown as Record<string, unknown>);
              setSavedRun(payload);
              setSaveMsg('Đã lưu Checkpoint!');
              window.setTimeout(() => setSaveMsg(''), 2500);
            }}
            className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 font-bold text-white"
          >
            <Save className="h-3.5 w-3.5" /> Lưu
          </button>
          <button
            type="button"
            onClick={() => bridgeRef.current?.setPaused(hud.status !== 'paused')}
            className="inline-flex items-center gap-1 rounded-xl bg-white/80 px-3 py-1.5 font-bold dark:bg-slate-800"
          >
            {hud.status === 'paused' ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {hud.status === 'paused' ? 'Tiếp tục' : 'Tạm dừng'}
          </button>
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            className="rounded-xl bg-white/80 p-1.5 dark:bg-slate-800"
            aria-label="Toggle SFX"
          >
            {muted ? <VolumeX className="h-4 w-4 text-slate-400" /> : <Volume2 className="h-4 w-4 text-emerald-500" />}
          </button>
        </div>
      </div>

      {saveMsg && <div className="text-xs font-bold text-emerald-500">{saveMsg}</div>}
      {xpNotice && <div className="text-xs font-extrabold text-amber-400">{xpNotice}</div>}

      {/* Phaser Canvas Stage + Overlaid Pixel HUD */}
      <div className="relative mx-auto overflow-hidden rounded-2xl border border-slate-700/80 bg-slate-950 shadow-2xl">
        {/* Top HUD Overlay */}
        <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex flex-wrap items-start justify-between gap-2 p-3">
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center gap-1.5 rounded-xl bg-slate-950/80 px-2.5 py-1.5 backdrop-blur-sm">
              {Array.from({ length: hud.maxHp }).map((_, i) => (
                <Heart
                  key={i}
                  className={`h-4 w-4 ${i < hud.hp ? 'fill-rose-500 text-rose-500' : 'text-slate-600'}`}
                />
              ))}
              <span className="ml-2 font-mono text-xs font-bold text-amber-300">SCORE {hud.score}</span>
              {hud.combo > 1 && (
                <span className="ml-1 rounded bg-amber-500/25 px-1.5 py-0.5 font-mono text-[10px] font-extrabold text-amber-300">
                  {hud.combo}x COMBO
                </span>
              )}
            </div>

            <div className="pointer-events-auto flex flex-wrap items-center gap-1.5">
              {(Object.keys(HOLLOW_WEAPONS) as WeaponDef['id'][]).map((wid) => (
                <button
                  key={wid}
                  type="button"
                  onClick={() => bridgeRef.current?.switchWeapon(wid)}
                  className={`rounded-lg px-2 py-0.5 text-[10px] font-extrabold transition ${
                    hud.weaponId === wid
                      ? 'bg-indigo-600 text-white shadow'
                      : 'bg-slate-950/75 text-slate-300 hover:bg-slate-800'
                  }`}
                >
                  {HOLLOW_WEAPONS[wid].name}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-col items-end gap-1.5">
            <div className="flex items-center gap-2 rounded-xl bg-slate-950/80 px-3 py-1.5 text-[11px] font-bold text-slate-200 backdrop-blur-sm">
              <span className={hud.hasKey ? 'text-emerald-400' : 'text-amber-300'}>
                <KeyRound className="mr-1 inline h-3.5 w-3.5" />
                {hud.hasKey ? 'Rune Key Ready' : 'Key Missing'}
              </span>
              {hud.relics.length > 0 && (
                <span className="text-sky-300">
                  · {hud.relics.map((r) => HOLLOW_RELICS[r].name).join(', ')}
                </span>
              )}
            </div>
            {hud.bossHp !== null && hud.bossMaxHp !== null && (
              <div className="w-56 rounded-xl bg-slate-950/85 p-2">
                <div className="mb-1 flex justify-between text-[10px] font-extrabold text-rose-300">
                  <span>LORD MALAKOR · PHASE {hud.bossPhase}</span>
                  <span>
                    {hud.bossHp}/{hud.bossMaxHp}
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full bg-gradient-to-r from-rose-600 to-amber-500 transition-all"
                    style={{ width: `${Math.max(0, (hud.bossHp / hud.bossMaxHp) * 100)}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Center Banner / Interaction Prompt */}
        {hud.banner && (
          <div className="pointer-events-none absolute inset-x-0 top-16 z-10 flex justify-center">
            <div className="rounded-full border border-amber-400/50 bg-slate-950/85 px-4 py-1 text-xs font-extrabold tracking-wide text-amber-200 shadow-lg">
              {hud.banner}
            </div>
          </div>
        )}
        {hud.nearInteractable && !activePuzzle && (
          <div className="pointer-events-none absolute inset-x-0 bottom-4 z-10 flex justify-center">
            <div className="rounded-xl border border-sky-400/50 bg-slate-950/90 px-3.5 py-1.5 text-xs font-extrabold text-sky-200 shadow-lg">
              {hud.nearInteractable}
            </div>
          </div>
        )}

        {/* Phaser Mount Container */}
        <div ref={hostRef} className="aspect-[16/9] w-full [&>canvas]:mx-auto [&>canvas]:block" style={{ imageRendering: 'pixelated' }} />

        {/* English Inscription Shrine Modal */}
        {activePuzzle && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
            <div className="w-full max-w-md space-y-3 rounded-2xl border border-amber-400/40 bg-slate-900 p-5 text-slate-100 shadow-2xl">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-extrabold text-amber-300">
                  <BookOpen className="h-4 w-4" /> {activePuzzle.puzzle.title}
                </span>
                <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono text-[10px] text-indigo-300">
                  CEFR {activePuzzle.puzzle.cefr}
                </span>
              </div>
              <p className="rounded-xl bg-slate-950/70 p-3 text-xs italic leading-relaxed text-amber-100">
                {activePuzzle.puzzle.clueText}
              </p>
              <div className="text-xs font-bold">{activePuzzle.puzzle.prompt}</div>
              <div className="grid grid-cols-2 gap-2">
                {activePuzzle.puzzle.options.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => handleAnswerPuzzle(opt)}
                    className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-bold hover:border-amber-400 hover:bg-slate-700"
                  >
                    {opt}
                  </button>
                ))}
              </div>
              {puzzleFeedback && (
                <div
                  className={`rounded-xl px-3 py-2 text-xs font-bold ${
                    puzzleFeedback.ok ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'
                  }`}
                >
                  {puzzleFeedback.msg}
                </div>
              )}
              <button
                type="button"
                onClick={() => {
                  const sid = activePuzzle.shrineId;
                  setActivePuzzle(null);
                  bridgeRef.current?.resolvePuzzle(sid, false);
                }}
                className="text-[11px] text-slate-400 underline"
              >
                Rút lui (mất 1 HP)
              </button>
            </div>
          </div>
        )}

        {/* Pause / Death / Victory Overlays */}
        {(hud.status === 'dead' || hud.status === 'victory' || hud.status === 'paused') && !activePuzzle && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm">
            <div className="w-full max-w-sm space-y-3 rounded-2xl border border-slate-700 bg-slate-900 p-5 text-center text-slate-100 shadow-2xl">
              <h3 className="text-lg font-black">
                {hud.status === 'victory'
                  ? 'Chiến thắng Thánh Đường!'
                  : hud.status === 'dead'
                    ? 'Hiệp sĩ đã gục ngã'
                    : 'Tạm dừng trận đấu'}
              </h3>
              <p className="text-xs text-slate-300">
                Điểm: <strong className="text-amber-300">{hud.score}</strong> · Combo tối đa:{' '}
                <strong className="text-sky-300">{hud.maxCombo}x</strong>
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-1">
                {hud.status === 'paused' && (
                  <button
                    type="button"
                    onClick={() => bridgeRef.current?.setPaused(false)}
                    className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white"
                  >
                    Tiếp tục
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    submittedRef.current = false;
                    startTimeRef.current = Date.now();
                    bridgeRef.current?.restartBiome(0, seedStr);
                  }}
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-extrabold text-white"
                >
                  Chơi lại từ đầu
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Responsive Keyboard + Touch Controls Strip */}
      <div className="aurora-glass flex flex-wrap items-center justify-between gap-3 rounded-2xl p-3 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('left', true)}
            onPointerUp={() => bridgeRef.current?.setTouchInput('left', false)}
            onPointerLeave={() => bridgeRef.current?.setTouchInput('left', false)}
            className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white active:bg-indigo-600"
            aria-label="Move Left"
          >
            <ArrowLeft className="h-5 w-5" />
          </button>
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('right', true)}
            onPointerUp={() => bridgeRef.current?.setTouchInput('right', false)}
            onPointerLeave={() => bridgeRef.current?.setTouchInput('right', false)}
            className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white active:bg-indigo-600"
            aria-label="Move Right"
          >
            <ArrowRight className="h-5 w-5" />
          </button>
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('jump', true)}
            onPointerUp={() => bridgeRef.current?.setTouchInput('jump', false)}
            className="flex h-11 items-center gap-1 rounded-xl bg-sky-600 px-3 font-bold text-white active:bg-sky-500"
          >
            <ArrowUp className="h-4 w-4" /> Nhảy
          </button>
        </div>

        <div className="hidden text-[11px] text-[var(--glass-text-secondary)] md:block">
          Phím: <strong>A/D</strong> Di chuyển · <strong>W/Space</strong> Nhảy · <strong>J/Z</strong> Chém Combo ·{' '}
          <strong>K/X</strong> Phép · <strong>Shift/L</strong> Dash · <strong>E</strong> Tương tác
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('attack', true)}
            className="flex h-11 items-center gap-1 rounded-xl bg-rose-600 px-3 font-bold text-white active:bg-rose-500"
          >
            <Swords className="h-4 w-4" /> Chém
          </button>
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('ranged', true)}
            className="flex h-11 items-center gap-1 rounded-xl bg-violet-600 px-3 font-bold text-white active:bg-violet-500"
          >
            <Flame className="h-4 w-4" /> Phép
          </button>
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('dash', true)}
            className="flex h-11 items-center gap-1 rounded-xl bg-amber-500 px-3 font-bold text-slate-950 active:bg-amber-400"
          >
            <Wind className="h-4 w-4" /> Dash
          </button>
          <button
            type="button"
            onPointerDown={() => bridgeRef.current?.setTouchInput('interact', true)}
            className="flex h-11 items-center gap-1 rounded-xl bg-emerald-600 px-3 font-bold text-white active:bg-emerald-500"
          >
            <Sparkles className="h-4 w-4" /> Mở (E)
          </button>
        </div>
      </div>
    </div>
  );
};

export default PhaserLexiconHollow;
