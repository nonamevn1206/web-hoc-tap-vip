import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import {
  BookOpen,
  Camera,
  Compass,
  Edit3,
  Heart,
  Moon,
  Music2,
  Palette,
  RotateCcw,
  RotateCw,
  Sparkles,
  Video,
  Volume2,
  X,
} from 'lucide-react';
import {
  createZopaDolphinRig3D,
  normalizeZopaAccessoryId,
  type Zopa3DPoseExpression,
  type ZopaRig3DInstance,
} from '../lib/zopa3dModel';
import { ZOPA_MOTION_TOKENS } from '../lib/motion';
import type { ZopaRigExpression } from './ZopaDolphinRig';
import type {
  ZopaAccessoryId,
  ZopaIntensity,
  ZopaRoomThemeId,
} from '../lib/zopaBus';

export interface AquariumRoomThemeConfig {
  id: ZopaRoomThemeId;
  name: string;
  subtitle: string;
  artworkUrl: string;
  fallbackUrl: string;
  stageClass: string;
  pillClass: string;
  scrimClass: string;
  rayColor: string;
  causticColor: string;
  kelpPalette: [string, string];
  fishPalette: string[];
  moteColor: string;
  gradientStops: [string, string, string];
  fogHex: number;
  skyTopHex: number;
  skyBottomHex: number;
  sandHex: number;
  shaftHex: number;
  ambientHex: number;
  rimHex: number;
}

export const AQUARIUM_ROOM_THEMES: AquariumRoomThemeConfig[] = [
  {
    id: 'aurora_lagoon',
    name: 'Aurora Lagoon',
    subtitle: 'Đầm phá cực quang ngọc lam',
    artworkUrl: '/assets/zopa/aurora_lagoon.jpg',
    fallbackUrl: '/assets/zopa/aurora_ocean_universe.jpg',
    stageClass: 'bg-gradient-to-b from-cyan-900/90 via-teal-950/90 to-sky-950',
    pillClass: 'from-teal-500 to-cyan-500',
    scrimClass: 'from-slate-950/40 via-cyan-950/15 to-slate-950/60',
    rayColor: 'rgba(103, 232, 249, 0.16)',
    causticColor: 'rgba(94, 234, 212, 0.22)',
    kelpPalette: ['rgba(13, 148, 136, 0.45)', 'rgba(45, 212, 191, 0.55)'],
    fishPalette: ['#38BDF8', '#2DD4BF', '#FBBF24', '#F472B6', '#A7F3D0'],
    moteColor: 'rgba(165, 243, 252, 0.85)',
    gradientStops: ['#0c4a6e', '#042f2e', '#082f49'],
    fogHex: 0x06374b,
    skyTopHex: 0x0b4f6c,
    skyBottomHex: 0x042638,
    sandHex: 0x164e63,
    shaftHex: 0x5eead4,
    ambientHex: 0xa5f3fc,
    rimHex: 0x38ddf0,
  },
  {
    id: 'coral_library',
    name: 'Coral Library',
    subtitle: 'Thư viện san hô ấm áp',
    artworkUrl: '/assets/zopa/coral_library.jpg',
    fallbackUrl: '/assets/zopa/aurora_ocean_universe.jpg',
    stageClass: 'bg-gradient-to-b from-rose-950/85 via-amber-950/75 to-indigo-950',
    pillClass: 'from-rose-500 to-amber-500',
    scrimClass: 'from-slate-950/40 via-rose-950/15 to-slate-950/60',
    rayColor: 'rgba(253, 224, 71, 0.14)',
    causticColor: 'rgba(251, 191, 36, 0.20)',
    kelpPalette: ['rgba(244, 63, 94, 0.36)', 'rgba(20, 184, 166, 0.48)'],
    fishPalette: ['#FB7185', '#FBBF24', '#38BDF8', '#FDA4AF', '#34D399'],
    moteColor: 'rgba(254, 240, 138, 0.85)',
    gradientStops: ['#4c0519', '#451a03', '#1e1b4b'],
    fogHex: 0x163853,
    skyTopHex: 0x1e4c6e,
    skyBottomHex: 0x0d2137,
    sandHex: 0x2b4a5e,
    shaftHex: 0xfde68a,
    ambientHex: 0xfef3c7,
    rimHex: 0xfb7185,
  },
  {
    id: 'starlight_cove',
    name: 'Starlight Cove',
    subtitle: 'Vịnh ánh sao tĩnh lặng',
    artworkUrl: '/assets/zopa/starlight_cove.jpg',
    fallbackUrl: '/assets/zopa/aurora_ocean_universe.jpg',
    stageClass: 'bg-gradient-to-b from-indigo-950/90 via-slate-900 to-sky-950',
    pillClass: 'from-indigo-500 to-violet-500',
    scrimClass: 'from-slate-950/45 via-indigo-950/20 to-slate-950/65',
    rayColor: 'rgba(165, 180, 252, 0.15)',
    causticColor: 'rgba(196, 181, 253, 0.20)',
    kelpPalette: ['rgba(79, 70, 229, 0.42)', 'rgba(56, 189, 248, 0.48)'],
    fishPalette: ['#818CF8', '#C084FC', '#38BDF8', '#E0E7FF', '#2DD4BF'],
    moteColor: 'rgba(224, 231, 255, 0.90)',
    gradientStops: ['#1e1b4b', '#0f172a', '#0c4a6e'],
    fogHex: 0x0f1942,
    skyTopHex: 0x1e1b4b,
    skyBottomHex: 0x091029,
    sandHex: 0x1e2952,
    shaftHex: 0xa5b4fc,
    ambientHex: 0xc7d2fe,
    rimHex: 0x818cf8,
  },
];

interface ReadingSpark {
  word: string;
  phonetic: string;
  meaningVi: string;
  exampleEn: string;
  tipVi: string;
}

const READING_SPARKS: ReadingSpark[] = [
  {
    word: 'Bioluminescent',
    phonetic: '/ˌbaɪ.oʊˌluː.mɪˈnes.ənt/',
    meaningVi: 'Phát quang sinh học',
    exampleEn: 'Bioluminescent plankton lights up the starlight cove.',
    tipVi: 'Gốc "bio" (sự sống) + "luminesce" (phát sáng dịu).',
  },
  {
    word: 'Serene',
    phonetic: '/səˈriːn/',
    meaningVi: 'Thanh bình, tĩnh lặng',
    exampleEn: 'Zopa glides across the serene coral sanctuary.',
    tipVi: 'Dùng khi miêu tả không gian học tập nhẹ nhàng, không áp lực.',
  },
  {
    word: 'Resilience',
    phonetic: '/rɪˈzɪl.jəns/',
    meaningVi: 'Sự bền bỉ, kiên cường nhẹ nhàng',
    exampleEn: 'Gentle daily practice builds lasting resilience.',
    tipVi: 'Mỗi ngày tiến một bước nhỏ chính là sức bền vững vàng.',
  },
  {
    word: 'Sanctuary',
    phonetic: '/ˈsæŋk.tʃu.er.i/',
    meaningVi: 'Thánh địa bình yên, nơi trú ẩn an toàn',
    exampleEn: 'Welcome to your underwater learning sanctuary.',
    tipVi: 'Từ khóa cho không gian riêng tư, thư giãn và tập trung.',
  },
];

export type AquariumActionEventType = 'pet' | 'bubble_pop' | 'story_read' | 'music_listen';
export type CameraPresetKey = 'front' | 'side' | 'rear' | 'three-quarter';

const CAMERA_PRESETS: Record<
  CameraPresetKey,
  { label: string; pos: [number, number, number]; target: [number, number, number] }
> = {
  front: { label: 'Chính diện', pos: [0, 0.58, 6.25], target: [0, 0.05, 0] },
  side: { label: 'Nghiêng', pos: [6.15, 0.68, 0.15], target: [0, 0.05, 0] },
  rear: { label: 'Phía sau', pos: [0, 0.85, -6.15], target: [0, 0.05, 0] },
  'three-quarter': { label: '3/4', pos: [4.1, 1.18, 4.9], target: [0, 0.05, 0] },
};

export interface ZopaAquariumWorldProps {
  nickname: string;
  expression: ZopaRigExpression;
  accessory: ZopaAccessoryId | string;
  roomTheme: ZopaRoomThemeId;
  intensity: ZopaIntensity;
  reducedMotion: boolean;
  soundEnabled: boolean;
  bubblesEnabled: boolean;
  busy?: boolean;
  editingName: boolean;
  nicknameDraft: string;
  expressionLabel: string;
  statusNote: string | null;
  onNicknameDraftChange: (val: string) => void;
  onStartEditName: () => void;
  onSaveNickname: (e: React.FormEvent) => void;
  onSelectRoomTheme: (themeId: ZopaRoomThemeId) => void;
  onExpressionChange: (expr: ZopaRigExpression) => void;
  onStatusNoteChange: (note: string) => void;
  onCompanionEvent: (
    eventType: AquariumActionEventType,
    mood: ZopaRigExpression,
    message: string
  ) => void;
}

type AudioCueKind = 'sparkle' | 'pop' | 'ocean_chord' | 'book_chime' | 'sleep_lull';
type DolphinSoundContext = 'greeting' | 'petting' | 'bubble_play' | 'celebration' | 'manual';

function playSanctuaryAudio(kind: AudioCueKind, enabled: boolean): void {
  if (!enabled || typeof window === 'undefined') return;
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;

    const scheduleTone = (
      freqStart: number,
      freqEnd: number,
      startOffset: number,
      duration: number,
      peakGain: number,
      type: OscillatorType
    ) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, now + startOffset);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(freqEnd, now + startOffset + duration);
      }
      gain.gain.setValueAtTime(0.0001, now + startOffset);
      gain.gain.linearRampToValueAtTime(peakGain, now + startOffset + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0008, now + startOffset + duration);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + startOffset);
      osc.stop(now + startOffset + duration + 0.02);
    };

    if (kind === 'pop') {
      scheduleTone(460, 980, 0, 0.1, 0.055, 'sine');
    } else if (kind === 'sparkle') {
      scheduleTone(587.33, 587.33, 0, 0.16, 0.038, 'triangle');
      scheduleTone(880, 880, 0.07, 0.18, 0.038, 'sine');
      scheduleTone(1174.66, 1174.66, 0.14, 0.24, 0.032, 'sine');
    } else if (kind === 'book_chime') {
      scheduleTone(523.25, 523.25, 0, 0.18, 0.038, 'sine');
      scheduleTone(659.25, 659.25, 0.09, 0.24, 0.038, 'triangle');
    } else if (kind === 'sleep_lull') {
      scheduleTone(523.25, 493.88, 0, 0.24, 0.032, 'sine');
      scheduleTone(392.0, 392.0, 0.14, 0.3, 0.028, 'sine');
    } else {
      const chord = [261.63, 329.63, 392.0, 493.88, 587.33];
      chord.forEach((f, idx) => {
        scheduleTone(f, f, idx * 0.07, 0.55 - idx * 0.04, 0.03, 'sine');
      });
    }

    window.setTimeout(() => {
      ctx.close().catch(() => {});
    }, 900);
  } catch {
    // Ignore autoplay / AudioContext restrictions
  }
}

interface InteractiveBubble {
  id: number;
  xPct: number;
  yPct: number;
  size: number;
  speed: number;
}

interface FloatingHeart {
  id: number;
  xPct: number;
  yPct: number;
  kind: 'heart' | 'note';
}

interface DolphinSoundItem {
  content_id?: string;
  title?: string;
  english?: string;
  vietnamese?: string;
  sound_type?: string;
  audio_url?: string;
  license?: string;
  attribution?: string;
  creator?: string;
}

function createInteractiveBubbles(): InteractiveBubble[] {
  return [
    { id: 1, xPct: 16, yPct: 68, size: 30, speed: 5.5 },
    { id: 2, xPct: 34, yPct: 48, size: 24, speed: 6.4 },
    { id: 3, xPct: 64, yPct: 62, size: 32, speed: 5.0 },
    { id: 4, xPct: 82, yPct: 42, size: 26, speed: 6.1 },
  ];
}

/**
 * Generates a procedural seamless underwater caustic canvas texture for the 3D seabed.
 */
function createCausticTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.fillStyle = '#0c4a6e';
    ctx.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 48; i++) {
      const x = (i * 73) % 256;
      const y = (i * 137) % 256;
      const r = 18 + (i % 5) * 9;
      const g = ctx.createRadialGradient(x, y, 2, x, y, r);
      g.addColorStop(0, 'rgba(165, 243, 252, 0.28)');
      g.addColorStop(0.55, 'rgba(56, 221, 240, 0.09)');
      g.addColorStop(1, 'rgba(12, 74, 110, 0)');
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(4, 4);
  return tex;
}

/**
 * Normalizes a loaded GLTF scene to a target max dimension, resting its base at y=0 (or centered).
 */
function normalizeGLTFModel(
  root: THREE.Object3D,
  targetSize: number,
  alignBaseY = false
): THREE.Group {
  const wrapper = new THREE.Group();
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);

  const maxDim = Math.max(size.x, size.y, size.z) || 1;
  const scale = targetSize / maxDim;
  root.scale.multiplyScalar(scale);

  root.position.set(
    -center.x * scale,
    alignBaseY ? -box.min.y * scale : -center.y * scale,
    -center.z * scale
  );
  wrapper.add(root);
  return wrapper;
}

function disposeObject3DResources(root: THREE.Object3D): void {
  const geometries = new Set<THREE.BufferGeometry>();
  const materials = new Set<THREE.Material>();
  const textures = new Set<THREE.Texture>();

  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (mesh.geometry) geometries.add(mesh.geometry);
    const mats = Array.isArray(mesh.material)
      ? mesh.material
      : mesh.material
      ? [mesh.material]
      : [];
    mats.forEach((mat) => {
      materials.add(mat);
      const std = mat as THREE.MeshStandardMaterial;
      if (std.map) textures.add(std.map);
      if (std.normalMap) textures.add(std.normalMap);
      if (std.roughnessMap) textures.add(std.roughnessMap);
      if (std.emissiveMap) textures.add(std.emissiveMap);
    });
  });

  geometries.forEach((g) => g.dispose());
  textures.forEach((t) => t.dispose());
  materials.forEach((m) => m.dispose());
}

/**
 * Builds the 3D Giant Glowing Iridescent Pearl Clam Shell (conch object).
 */
function buildPearlClam3D(): {
  group: THREE.Group;
  upperValve: THREE.Group;
  pearl: THREE.Mesh;
  pearlLight: THREE.PointLight;
} {
  const group = new THREE.Group();
  group.name = 'aquarium_conch_group';

  const shellMat = new THREE.MeshPhysicalMaterial({
    color: '#FBCFE8',
    emissive: '#9D174D',
    emissiveIntensity: 0.14,
    roughness: 0.22,
    clearcoat: 0.85,
    iridescence: 0.55,
  });

  // Lower sculpted fluted clam valve
  const lowerValve = new THREE.Mesh(
    new THREE.SphereGeometry(0.44, 28, 16, 0, Math.PI * 2, Math.PI * 0.52, Math.PI * 0.48),
    shellMat
  );
  lowerValve.scale.set(1.20, 0.58, 1.06);
  lowerValve.position.y = 0.08;
  group.add(lowerValve);

  // Upper hinged fluted clam valve
  const upperValve = new THREE.Group();
  upperValve.position.set(-0.22, 0.14, 0);
  const upperDome = new THREE.Mesh(
    new THREE.SphereGeometry(0.43, 28, 16, 0, Math.PI * 2, 0, Math.PI * 0.48),
    shellMat
  );
  upperDome.scale.set(1.16, 0.56, 1.04);
  upperDome.position.set(0.22, 0, 0);
  upperValve.add(upperDome);
  upperValve.rotation.z = 0.66;
  group.add(upperValve);

  // Luminous Pearl Sphere
  const pearl = new THREE.Mesh(
    new THREE.SphereGeometry(0.165, 26, 20),
    new THREE.MeshPhysicalMaterial({
      color: '#F8FAFC',
      emissive: '#67E8F9',
      emissiveIntensity: 0.72,
      roughness: 0.06,
      clearcoat: 1.0,
      iridescence: 0.45,
    })
  );
  pearl.position.set(0.05, 0.19, 0);
  group.add(pearl);

  const pearlLight = new THREE.PointLight('#67E8F9', 2.0, 3.6);
  pearlLight.position.set(0.05, 0.34, 0.12);
  group.add(pearlLight);

  return { group, upperValve, pearl, pearlLight };
}

/**
 * Builds the 3D Coral Library Arch frame & Constellation Globe;
 * real CC0 Quaternius Bookshelf.glb, Book_Open.glb, Book2.glb, Book3.glb, Potion1_Filled.glb
 * are mounted inside via GLTFLoader.
 */
function buildCoralLibraryAnchor3D(): {
  group: THREE.Group;
  constellation: THREE.Mesh;
  shelfMount: THREE.Group;
} {
  const group = new THREE.Group();
  group.name = 'aquarium_book_group';

  const coralMat = new THREE.MeshPhysicalMaterial({
    color: '#FB7185',
    roughness: 0.52,
    clearcoat: 0.25,
  });

  // Circular Coral/Wood Library Portal Frame matching reference aesthetic
  const arch = new THREE.Mesh(
    new THREE.TorusGeometry(0.86, 0.085, 16, 40, Math.PI * 1.15),
    coralMat
  );
  arch.rotation.z = -Math.PI * 0.075;
  arch.position.set(0, 0.48, -0.06);
  group.add(arch);

  const shelfMount = new THREE.Group();
  shelfMount.name = 'library_glb_mount';
  group.add(shelfMount);

  // Hovering Glowing Constellation Sphere above library
  const constellation = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.16, 1),
    new THREE.MeshStandardMaterial({
      color: '#FDE68A',
      emissive: '#F59E0B',
      emissiveIntensity: 0.8,
      wireframe: true,
    })
  );
  constellation.position.set(-0.48, 0.95, 0.38);
  group.add(constellation);

  const bookGlow = new THREE.PointLight('#FBBF24', 1.65, 3.4);
  bookGlow.position.set(0, 0.85, 0.35);
  group.add(bookGlow);

  return { group, constellation, shelfMount };
}

/**
 * Builds the 3D Starlight Sea-Lantern Nook anchor (enhanced with CC0 Crystal & Star GLBs).
 */
function buildLanternNook3D(): {
  group: THREE.Group;
  lanternBulb: THREE.Mesh;
  lanternLight: THREE.PointLight;
  propMount: THREE.Group;
} {
  const group = new THREE.Group();
  group.name = 'aquarium_nook_group';

  const stoneMat = new THREE.MeshStandardMaterial({ color: '#312E81', roughness: 0.72 });
  const alcove = new THREE.Mesh(
    new THREE.TorusGeometry(0.62, 0.11, 14, 30, Math.PI),
    stoneMat
  );
  alcove.position.y = 0.08;
  group.add(alcove);

  const cushion = new THREE.Mesh(
    new THREE.CylinderGeometry(0.42, 0.46, 0.11, 24),
    new THREE.MeshPhysicalMaterial({ color: '#6366F1', roughness: 0.48, clearcoat: 0.25 })
  );
  cushion.position.y = 0.04;
  group.add(cushion);

  const lanternBulb = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.14, 1),
    new THREE.MeshStandardMaterial({
      color: '#FEF3C7',
      emissive: '#FBBF24',
      emissiveIntensity: 0.92,
      roughness: 0.18,
    })
  );
  lanternBulb.position.set(0, 0.56, 0.08);
  group.add(lanternBulb);

  const lanternLight = new THREE.PointLight('#FDE68A', 1.65, 3.8);
  lanternLight.position.set(0, 0.56, 0.18);
  group.add(lanternLight);

  const propMount = new THREE.Group();
  propMount.name = 'nook_glb_mount';
  group.add(propMount);

  return { group, lanternBulb, lanternLight, propMount };
}

interface AnimatedFishInstance {
  pivot: THREE.Group;
  mixer: THREE.AnimationMixer | null;
  radiusX: number;
  radiusZ: number;
  baseY: number;
  speed: number;
  phase: number;
}

const CC0_FISH_SPECS: Array<{ file: string; size: number; speed: number; baseY: number; rx: number; rz: number }> = [
  { file: 'Clownfish.glb', size: 0.42, speed: 0.34, baseY: 0.55, rx: 2.35, rz: 1.55 },
  { file: 'BlueTang.glb', size: 0.48, speed: -0.31, baseY: 0.72, rx: 2.65, rz: 1.75 },
  { file: 'ButterflyFish.glb', size: 0.44, speed: 0.29, baseY: 0.18, rx: 2.15, rz: 1.45 },
  { file: 'YellowTang.glb', size: 0.46, speed: -0.36, baseY: -0.25, rx: 2.55, rz: 1.65 },
  { file: 'MandarinFish.glb', size: 0.40, speed: 0.27, baseY: -0.55, rx: 1.95, rz: 1.35 },
  { file: 'MoorishIdol.glb', size: 0.50, speed: -0.26, baseY: 0.88, rx: 2.85, rz: 1.85 },
  { file: 'RoyalGramma.glb', size: 0.38, speed: 0.39, baseY: 0.05, rx: 2.40, rz: 1.50 },
  { file: 'Puffer.glb', size: 0.44, speed: -0.22, baseY: -0.40, rx: 2.75, rz: 1.70 },
  { file: 'CoralGrouper.glb', size: 0.52, speed: 0.24, baseY: -0.68, rx: 3.05, rz: 1.95 },
  { file: 'Clownfish.glb', size: 0.36, speed: -0.38, baseY: 0.42, rx: 1.85, rz: 1.25 },
  { file: 'BlueTang.glb', size: 0.42, speed: 0.33, baseY: 0.96, rx: 2.95, rz: 1.60 },
  { file: 'Manta_ray.glb', size: 1.38, speed: 0.14, baseY: 1.32, rx: 3.60, rz: 2.20 },
];

export const ZopaAquariumWorld: React.FC<ZopaAquariumWorldProps> = ({
  nickname,
  expression,
  accessory,
  roomTheme,
  intensity,
  reducedMotion,
  soundEnabled,
  bubblesEnabled,
  busy = false,
  editingName,
  nicknameDraft,
  expressionLabel,
  statusNote,
  onNicknameDraftChange,
  onStartEditName,
  onSaveNickname,
  onSelectRoomTheme,
  onExpressionChange,
  onStatusNoteChange,
  onCompanionEvent,
}) => {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const webglCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const activeTheme = useMemo(
    () => AQUARIUM_ROOM_THEMES.find((t) => t.id === roomTheme) || AQUARIUM_ROOM_THEMES[0],
    [roomTheme]
  );

  const [webglReady, setWebglReady] = useState(true);
  const [autoRotate360, setAutoRotate360] = useState(false);
  const [activeCameraPreset, setActiveCameraPreset] = useState<CameraPresetKey | null>('front');
  const [showBookProp, setShowBookProp] = useState(expression === 'reading');
  const [readingSparkIdx, setReadingSparkIdx] = useState<number | null>(null);
  const [isSleepingAtNook, setIsSleepingAtNook] = useState(expression === 'sleeping');
  const [hoveredObject, setHoveredObject] = useState<'book' | 'conch' | 'nook' | 'zopa' | null>(null);
  const [floatingHearts, setFloatingHearts] = useState<FloatingHeart[]>([]);
  const [interactiveBubbles, setInteractiveBubbles] = useState<InteractiveBubble[]>(() =>
    createInteractiveBubbles()
  );
  const [dolphinSoundBusy, setDolphinSoundBusy] = useState(false);

  const [recordState, setRecordState] = useState<'idle' | 'recording' | 'saved' | 'unsupported'>('idle');
  const [recordSecondsLeft, setRecordSecondsLeft] = useState<number>(5);
  const recorderCleanupRef = useRef<(() => void) | null>(null);

  // Hidden telemetry span refs
  const bodyTeleRef = useRef<HTMLSpanElement | null>(null);
  const tailTeleRef = useRef<HTMLSpanElement | null>(null);
  const flipperLeftTeleRef = useRef<HTMLSpanElement | null>(null);
  const flipperRightTeleRef = useRef<HTMLSpanElement | null>(null);
  const eyesTeleRef = useRef<HTMLSpanElement | null>(null);

  const propsRef = useRef({
    expression,
    accessory,
    intensity,
    reducedMotion,
    bubblesEnabled,
    showBookProp,
    activeTheme,
    autoRotate360,
  });
  propsRef.current = {
    expression,
    accessory,
    intensity,
    reducedMotion,
    bubblesEnabled,
    showBookProp,
    activeTheme,
    autoRotate360,
  };

  const swimRef = useRef<{
    pos: THREE.Vector3;
    vel: THREE.Vector3;
    yaw: number;
    pitch: number;
    roll: number;
    swimSpeed: number;
    figure8T: number;
    target: {
      pos: THREE.Vector3;
      mode: 'water' | 'book' | 'conch' | 'nook';
      holdUntil: number;
    } | null;
    nextBlinkAt: number;
    blinkTimer: number;
    isBlinking: boolean;
    blinkAmount: number;
  }>({
    pos: new THREE.Vector3(0, 0.25, 0.2),
    vel: new THREE.Vector3(0, 0, 0),
    yaw: -0.34,
    pitch: 0,
    roll: 0,
    swimSpeed: 0.95,
    figure8T: 0,
    target: null,
    nextBlinkAt: 3.1,
    blinkTimer: 0,
    isBlinking: false,
    blinkAmount: 0,
  });

  const controlsRef = useRef<OrbitControls | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const cameraTransitionRef = useRef<{
    pos: THREE.Vector3;
    target: THREE.Vector3;
    active: boolean;
  }>({
    pos: new THREE.Vector3(0, 0.58, 6.25),
    target: new THREE.Vector3(0, 0.05, 0),
    active: false,
  });

  const dolphinClipsCacheRef = useRef<DolphinSoundItem[]>([]);
  const dolphinAudioRef = useRef<HTMLAudioElement | null>(null);
  const dolphinLastPlayedRef = useRef<number>(0);
  const dolphinClipIndexRef = useRef<number>(0);

  const isVisibleRef = useRef(true);
  const isDocHiddenRef = useRef(typeof document !== 'undefined' ? document.hidden : false);

  useEffect(() => {
    setIsSleepingAtNook(expression === 'sleeping');
    setShowBookProp(expression === 'reading');
  }, [expression]);

  // Preload verified dolphin sound metadata cleanly
  useEffect(() => {
    let cancelled = false;
    fetch('/api/media/dolphin-sounds', { credentials: 'include' })
      .then((resp) => (resp.ok ? resp.json() : null))
      .then((data: { sounds?: DolphinSoundItem[]; items?: DolphinSoundItem[] } | null) => {
        if (cancelled || !data) return;
        const list = (data.sounds || data.items || []).filter((it) => Boolean(it.audio_url));
        if (list.length > 0) {
          dolphinClipsCacheRef.current = list;
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const spawnFloatingParticle = useCallback(
    (xPct: number, yPct: number, kind: 'heart' | 'note', count = 3) => {
      const now = Date.now();
      const created: FloatingHeart[] = Array.from({ length: count }, (_, idx) => ({
        id: now + idx + Math.random(),
        xPct: Math.min(88, Math.max(12, xPct + (idx - 1) * 5)),
        yPct: Math.min(82, Math.max(18, yPct - idx * 4)),
        kind,
      }));
      setFloatingHearts((prev) => [...prev.slice(-8), ...created]);
      window.setTimeout(() => {
        const ids = new Set(created.map((c) => c.id));
        setFloatingHearts((prev) => prev.filter((item) => !ids.has(item.id)));
      }, 1500);
    },
    []
  );

  // Multi-clip authentic dolphin bioacoustic playback with cooldown & mute guard
  const triggerDolphinBioacousticClip = useCallback(
    async (context: DolphinSoundContext, explicitButton = false) => {
      if (!soundEnabled && !explicitButton) return;
      const now = Date.now();
      const cooldown = explicitButton ? 1100 : 2200;
      if (now - dolphinLastPlayedRef.current < cooldown) return;
      if (explicitButton && dolphinSoundBusy) return;

      dolphinLastPlayedRef.current = now;
      if (explicitButton) setDolphinSoundBusy(true);

      try {
        let list = dolphinClipsCacheRef.current;
        if (list.length === 0) {
          const resp = await fetch('/api/media/dolphin-sounds', { credentials: 'include' });
          if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
          const data = (await resp.json()) as {
            sounds?: DolphinSoundItem[];
            items?: DolphinSoundItem[];
          };
          list = (data.sounds || data.items || []).filter((it) => Boolean(it.audio_url));
          dolphinClipsCacheRef.current = list;
        }

        if (list.length === 0) {
          if (explicitButton) {
            onStatusNoteChange(
              'Chưa có tệp âm thanh cá heo thật được xác minh trên máy chủ — không phát âm thanh giả lập.'
            );
          }
          return;
        }

        // Match clip by contextual sound_type/keywords when available, otherwise rotate cleanly
        const keywordMap: Record<DolphinSoundContext, string[]> = {
          greeting: ['whistle', 'greeting', 'bottlenose', 'chatter'],
          petting: ['whistle', 'happy', 'chatter', 'chirp'],
          bubble_play: ['click', 'echolocation', 'play', 'bubble'],
          celebration: ['whistle', 'chorus', 'pod', 'celebrat'],
          manual: [],
        };
        const kws = keywordMap[context];
        const matching = kws.length
          ? list.filter((item) => {
              const hay = `${item.sound_type || ''} ${item.english || ''} ${item.title || ''}`.toLowerCase();
              return kws.some((k) => hay.includes(k));
            })
          : [];
        const pool = matching.length > 0 ? matching : list;
        const chosen = pool[dolphinClipIndexRef.current % pool.length];
        dolphinClipIndexRef.current += 1;

        if (dolphinAudioRef.current) {
          dolphinAudioRef.current.pause();
          dolphinAudioRef.current = null;
        }
        const audio = new Audio(chosen.audio_url);
        audio.volume = soundEnabled ? (explicitButton ? 0.78 : 0.48) : 0.22;
        dolphinAudioRef.current = audio;

        if (explicitButton) {
          onExpressionChange('speaking');
          spawnFloatingParticle(50, 40, 'note', 3);
          const label = chosen.english || chosen.title || 'Bottlenose dolphin vocalization';
          const credit = chosen.license ? ` (${chosen.license})` : '';
          onStatusNoteChange(`Đang phát tiếng cá heo thật: ${label}${credit}`);
          audio.onended = () => {
            onExpressionChange('happy');
          };
        }
        await audio.play();
      } catch {
        if (explicitButton) {
          onStatusNoteChange(
            'Âm thanh cá heo thật hiện không khả dụng khi ngoại tuyến — không thay thế bằng âm thanh giả lập.'
          );
        }
      } finally {
        if (explicitButton) setDolphinSoundBusy(false);
      }
    },
    [dolphinSoundBusy, onExpressionChange, onStatusNoteChange, soundEnabled, spawnFloatingParticle]
  );

  // Action handlers shared by both 3D Raycast clicks & accessible HUD buttons
  const triggerPetZopa = useCallback(() => {
    setIsSleepingAtNook(false);
    setShowBookProp(false);
    playSanctuaryAudio('sparkle', soundEnabled);
    void triggerDolphinBioacousticClip('petting', false);
    spawnFloatingParticle(50, 44, 'heart', 4);
    onCompanionEvent(
      'pet',
      'happy',
      `${nickname} rất vui khi được bạn vuốt ve! (+2 XP, +6 Thân thiết)`
    );
  }, [nickname, onCompanionEvent, soundEnabled, spawnFloatingParticle, triggerDolphinBioacousticClip]);

  const triggerCoralBook = useCallback(() => {
    setIsSleepingAtNook(false);
    setShowBookProp(true);
    const nextIdx = readingSparkIdx === null ? 0 : (readingSparkIdx + 1) % READING_SPARKS.length;
    setReadingSparkIdx(nextIdx);
    playSanctuaryAudio('book_chime', soundEnabled);

    swimRef.current.target = {
      pos: new THREE.Vector3(1.55, -0.22, 0.35),
      mode: 'book',
      holdUntil: performance.now() + 9000,
    };

    onCompanionEvent(
      'story_read',
      'reading',
      `${nickname} đã bơi tới Thư Viện San Hô 3D và mở một tia sáng từ vựng!`
    );
  }, [nickname, onCompanionEvent, readingSparkIdx, soundEnabled]);

  const triggerPearlConch = useCallback(() => {
    setIsSleepingAtNook(false);
    setShowBookProp(false);
    setReadingSparkIdx(null);
    playSanctuaryAudio('ocean_chord', soundEnabled);
    void triggerDolphinBioacousticClip('celebration', false);
    spawnFloatingParticle(24, 66, 'note', 4);

    swimRef.current.target = {
      pos: new THREE.Vector3(-1.55, -0.25, 0.32),
      mode: 'conch',
      holdUntil: performance.now() + 7000,
    };

    onCompanionEvent(
      'music_listen',
      'dancing',
      `Ốc Ngọc Trai phát hợp âm đại dương êm dịu — ${nickname} đang nhún nhảy!`
    );
  }, [nickname, onCompanionEvent, soundEnabled, spawnFloatingParticle, triggerDolphinBioacousticClip]);

  const triggerLanternNook = useCallback(() => {
    setShowBookProp(false);
    setReadingSparkIdx(null);

    if (isSleepingAtNook) {
      setIsSleepingAtNook(false);
      playSanctuaryAudio('sparkle', soundEnabled);
      void triggerDolphinBioacousticClip('greeting', false);
      swimRef.current.target = {
        pos: new THREE.Vector3(0, 0.25, 0.2),
        mode: 'water',
        holdUntil: performance.now() + 2000,
      };
      onExpressionChange('waking_up');
      onStatusNoteChange(`${nickname} vừa thức giấc thật khoan khoái bên ánh sao biển!`);
      return;
    }

    setIsSleepingAtNook(true);
    playSanctuaryAudio('sleep_lull', soundEnabled);
    swimRef.current.target = {
      pos: new THREE.Vector3(0.0, -0.58, -1.25),
      mode: 'nook',
      holdUntil: performance.now() + 60000,
    };
    onExpressionChange('sleeping');
    onStatusNoteChange(`${nickname} đang cuộn mình ngủ yên bên Góc Đèn Sao Biển (Zzz).`);
  }, [
    isSleepingAtNook,
    nickname,
    onExpressionChange,
    onStatusNoteChange,
    soundEnabled,
    triggerDolphinBioacousticClip,
  ]);

  const handlersRef = useRef({
    triggerPetZopa,
    triggerCoralBook,
    triggerPearlConch,
    triggerLanternNook,
    onExpressionChange,
    onStatusNoteChange,
    nickname,
  });
  handlersRef.current = {
    triggerPetZopa,
    triggerCoralBook,
    triggerPearlConch,
    triggerLanternNook,
    onExpressionChange,
    onStatusNoteChange,
    nickname,
  };

  const handlePlayRealDolphinSound = (e: React.MouseEvent) => {
    e.stopPropagation();
    void triggerDolphinBioacousticClip('manual', true);
  };

  const handleSelectCameraPreset = (e: React.MouseEvent, preset: CameraPresetKey) => {
    e.stopPropagation();
    const cfg = CAMERA_PRESETS[preset];
    setAutoRotate360(false);
    setActiveCameraPreset(preset);

    if (reducedMotion && cameraRef.current && controlsRef.current) {
      cameraRef.current.position.set(...cfg.pos);
      controlsRef.current.target.set(...cfg.target);
      controlsRef.current.autoRotate = false;
      controlsRef.current.update();
      cameraTransitionRef.current.active = false;
    } else {
      cameraTransitionRef.current.pos.set(...cfg.pos);
      cameraTransitionRef.current.target.set(...cfg.target);
      cameraTransitionRef.current.active = true;
    }
    onStatusNoteChange(`Đã chuyển góc máy 3D: ${cfg.label}.`);
  };

  const handleResetCamera = (e: React.MouseEvent) => {
    handleSelectCameraPreset(e, 'front');
    onStatusNoteChange('Đã đặt lại góc nhìn chuẩn 3D.');
  };

  const handleToggle360 = (e: React.MouseEvent) => {
    e.stopPropagation();
    const next = !autoRotate360;
    setAutoRotate360(next);
    if (next) {
      cameraTransitionRef.current.active = false;
      setActiveCameraPreset(null);
    }
    onStatusNoteChange(
      next ? 'Đang xoay toàn cảnh 360° quanh Zopa trong thủy cung 3D!' : 'Đã tạm dừng xoay 360°.'
    );
  };

  // Build & run full Three.js WebGL 3D Underwater Aquarium Scene with CC0 Quaternius GLBs
  useEffect(() => {
    const stage = stageRef.current;
    const canvas = webglCanvasRef.current;
    if (!stage || !canvas) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        alpha: false,
        preserveDrawingBuffer: true,
        powerPreference: 'high-performance',
      });
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.08;
      setWebglReady(true);
    } catch {
      setWebglReady(false);
      return;
    }

    let sceneDisposed = false;
    const scene = new THREE.Scene();
    const initTheme = propsRef.current.activeTheme;
    scene.background = new THREE.Color(initTheme.fogHex);
    scene.fog = new THREE.FogExp2(initTheme.fogHex, 0.082);

    const rect = stage.getBoundingClientRect();
    const w0 = Math.max(320, rect.width || 680);
    const h0 = Math.max(360, rect.height || 540);
    const camera = new THREE.PerspectiveCamera(44, w0 / h0, 0.1, 45);
    camera.position.set(0, 0.58, 6.25);
    cameraRef.current = camera;

    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.065;
    controls.enablePan = false;
    controls.minDistance = 3.0;
    controls.maxDistance = 10.5;
    controls.minPolarAngle = 0.38;
    controls.maxPolarAngle = Math.PI * 0.56;
    controls.target.set(0, 0.05, 0);
    controls.autoRotateSpeed = 2.4;
    controlsRef.current = controls;

    // Stop camera preset transition if user grabs OrbitControls manually
    const onControlStart = () => {
      cameraTransitionRef.current.active = false;
    };
    controls.addEventListener('start', onControlStart);

    // Underwater Lighting
    const hemiLight = new THREE.HemisphereLight(initTheme.ambientHex, 0x06293d, 1.45);
    scene.add(hemiLight);

    const sunDir = new THREE.DirectionalLight(0xfffef5, 1.85);
    sunDir.position.set(2.5, 5.5, 3.2);
    scene.add(sunDir);

    const rimDir = new THREE.DirectionalLight(initTheme.rimHex, 1.3);
    rimDir.position.set(-3.2, 2.2, -3.5);
    scene.add(rimDir);

    // Caustic Seabed Plane
    const causticTex = createCausticTexture();
    const seabedMat = new THREE.MeshStandardMaterial({
      color: initTheme.sandHex,
      map: causticTex,
      roughness: 0.80,
      metalness: 0.05,
    });
    const seabed = new THREE.Mesh(new THREE.CircleGeometry(14, 48), seabedMat);
    seabed.rotation.x = -Math.PI / 2;
    seabed.position.y = -1.68;
    seabed.name = 'aquarium_seabed';
    scene.add(seabed);

    // Volumetric Translucent Light Shafts
    const shafts: THREE.Mesh[] = [];
    const shaftMat = new THREE.MeshBasicMaterial({
      color: initTheme.shaftHex,
      transparent: true,
      opacity: 0.09,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    for (let i = 0; i < 5; i++) {
      const cone = new THREE.Mesh(
        new THREE.ConeGeometry(1.15 + (i % 2) * 0.4, 7.5, 16, 1, true),
        shaftMat
      );
      cone.position.set(-3.2 + i * 1.6, 1.8, -1.8 + (i % 3) * 0.9);
      cone.rotation.z = -0.22;
      scene.add(cone);
      shafts.push(cone);
    }

    // Interactive 3D Environmental Anchors
    const clamObj = buildPearlClam3D();
    clamObj.group.position.set(-2.45, -1.35, -0.2);
    scene.add(clamObj.group);

    const bookObj = buildCoralLibraryAnchor3D();
    bookObj.group.position.set(2.45, -1.68, -0.25);
    bookObj.group.rotation.y = -0.38;
    scene.add(bookObj.group);

    const nookObj = buildLanternNook3D();
    nookObj.group.position.set(0, -1.62, -2.15);
    scene.add(nookObj.group);

    // GLTF-Loaded CC0 Quaternius Assets Group (tracked for clean disposal)
    const gltfPropsGroup = new THREE.Group();
    gltfPropsGroup.name = 'cc0_quaternius_props';
    scene.add(gltfPropsGroup);

    const animatedFish: AnimatedFishInstance[] = [];
    const swayingPlants: Array<{ obj: THREE.Object3D; phase: number; baseRotZ: number }> = [];
    const gltfLoader = new GLTFLoader();
    const gltfCache = new Map<string, Promise<GLTF>>();

    const loadGLTF = (filename: string): Promise<GLTF> => {
      const existing = gltfCache.get(filename);
      if (existing) return existing;
      const p = gltfLoader.loadAsync(`/assets/zopa/glb/${filename}`);
      gltfCache.set(filename, p);
      return p;
    };

    // 1. Load CC0 Quaternius Fish School + AnimationMixers
    CC0_FISH_SPECS.forEach((spec, idx) => {
      loadGLTF(spec.file)
        .then((gltf) => {
          if (sceneDisposed) return;
          const clonedScene = SkeletonUtils.clone(gltf.scene);
          const normalized = normalizeGLTFModel(clonedScene, spec.size, false);
          const pivot = new THREE.Group();
          pivot.name = `cc0_fish_${spec.file}_${idx}`;
          pivot.add(normalized);
          gltfPropsGroup.add(pivot);

          let mixer: THREE.AnimationMixer | null = null;
          if (gltf.animations && gltf.animations.length > 0) {
            mixer = new THREE.AnimationMixer(clonedScene);
            const swimClip =
              gltf.animations.find((c) => /Swimming_Normal|Armature\|Swim/i.test(c.name)) ||
              gltf.animations[0];
            const action = mixer.clipAction(swimClip);
            action.timeScale = 0.85 + (idx % 4) * 0.12;
            action.play();
            mixer.update((idx * 0.37) % 1.5);
          }

          animatedFish.push({
            pivot,
            mixer,
            radiusX: spec.rx,
            radiusZ: spec.rz,
            baseY: spec.baseY,
            speed: spec.speed,
            phase: idx * 0.72,
          });
        })
        .catch(() => {
          // Non-fatal if an individual GLB fails offline
        });
    });

    // 2. Load CC0 Quaternius Underwater Library Props (Bookshelf, Book_Open, Book2, Book3, Potion)
    const loadLibraryAssets = async () => {
      const specs: Array<{
        file: string;
        size: number;
        pos: [number, number, number];
        rotY: number;
      }> = [
        { file: 'Bookshelf.glb', size: 1.38, pos: [0, 0.02, -0.14], rotY: 0 },
        { file: 'Book_Open.glb', size: 0.42, pos: [-0.46, 0.22, 0.44], rotY: 0.32 },
        { file: 'Book2.glb', size: 0.32, pos: [0.44, 0.02, 0.38], rotY: -0.25 },
        { file: 'Book3.glb', size: 0.30, pos: [0.46, 0.16, 0.38], rotY: 0.15 },
        { file: 'Potion1_Filled.glb', size: 0.24, pos: [-0.62, 0.02, 0.26], rotY: 0.2 },
      ];
      for (const s of specs) {
        try {
          const gltf = await loadGLTF(s.file);
          if (sceneDisposed) return;
          const clone = gltf.scene.clone(true);
          const norm = normalizeGLTFModel(clone, s.size, true);
          norm.position.set(...s.pos);
          norm.rotation.y = s.rotY;
          bookObj.shelfMount.add(norm);
        } catch {
          // Skip missing offline asset
        }
      }
    };
    void loadLibraryAssets();

    // 3. Load CC0 Quaternius Rocks, Aquatic Plants, Crystals, Treasure Chest, Crown & Star
    const loadEnvironmentAndProps = async () => {
      const rockPlacements: Array<{ file: string; size: number; pos: [number, number, number]; rotY: number }> = [
        { file: 'Rock_1.glb', size: 1.05, pos: [-2.48, -1.72, -0.22], rotY: 0.4 },
        { file: 'Rock_2.glb', size: 0.85, pos: [-3.25, -1.72, -1.10], rotY: 1.2 },
        { file: 'Rock_3.glb', size: 0.95, pos: [3.25, -1.72, -1.25], rotY: -0.7 },
        { file: 'Rock_1.glb', size: 0.72, pos: [1.65, -1.70, -1.85], rotY: 2.1 },
        { file: 'Rock_2.glb', size: 0.78, pos: [-1.25, -1.70, -2.35], rotY: 0.8 },
      ];
      for (const r of rockPlacements) {
        try {
          const gltf = await loadGLTF(r.file);
          if (sceneDisposed) return;
          const norm = normalizeGLTFModel(gltf.scene.clone(true), r.size, true);
          norm.position.set(...r.pos);
          norm.rotation.y = r.rotY;
          gltfPropsGroup.add(norm);
        } catch {
          // Ignore offline asset
        }
      }

      const plantPlacements: Array<{ file: string; size: number; pos: [number, number, number]; rotY: number }> = [
        { file: 'Plant_1.glb', size: 0.92, pos: [-3.45, -1.70, -1.55], rotY: 0.3 },
        { file: 'Plant_2.glb', size: 1.15, pos: [-3.05, -1.70, -2.05], rotY: 1.1 },
        { file: 'Plant_3.glb', size: 0.98, pos: [3.45, -1.70, -1.45], rotY: -0.6 },
        { file: 'Plant_1.glb', size: 0.86, pos: [2.95, -1.70, -2.25], rotY: 2.0 },
        { file: 'Plant_2.glb', size: 1.08, pos: [-1.45, -1.70, -2.75], rotY: 0.5 },
        { file: 'Plant_3.glb', size: 1.02, pos: [1.35, -1.70, -2.65], rotY: -1.2 },
      ];
      for (let i = 0; i < plantPlacements.length; i++) {
        const pl = plantPlacements[i];
        try {
          const gltf = await loadGLTF(pl.file);
          if (sceneDisposed) return;
          const norm = normalizeGLTFModel(gltf.scene.clone(true), pl.size, true);
          norm.position.set(...pl.pos);
          norm.rotation.y = pl.rotY;
          gltfPropsGroup.add(norm);
          swayingPlants.push({ obj: norm, phase: i * 0.9, baseRotZ: (i % 2 === 0 ? 1 : -1) * 0.04 });
        } catch {
          // Ignore offline asset
        }
      }

      // Glowing Crystals + Star + Treasure Chest
      const accentSpecs: Array<{
        file: string;
        size: number;
        pos: [number, number, number];
        rotY: number;
        emissiveHex?: number;
        parent?: THREE.Object3D;
      }> = [
        { file: 'Crystal1.glb', size: 0.62, pos: [-0.72, 0.02, 0.22], rotY: 0.4, emissiveHex: 0x38bdf8, parent: nookObj.propMount },
        { file: 'Crystal2.glb', size: 0.58, pos: [0.74, 0.02, 0.20], rotY: -0.5, emissiveHex: 0xa78bfa, parent: nookObj.propMount },
        { file: 'Crystal3.glb', size: 0.52, pos: [-2.85, -1.68, 0.52], rotY: 0.9, emissiveHex: 0x2dd4bf },
        { file: 'Star.glb', size: 0.28, pos: [0, 0.78, 0.08], rotY: 0.15, emissiveHex: 0xfbbf24, parent: nookObj.propMount },
        { file: 'Chest_gold.glb', size: 0.68, pos: [-1.35, -1.68, 1.05], rotY: 0.55 },
        { file: 'Crown.glb', size: 0.26, pos: [-1.35, -1.22, 1.05], rotY: 0.25 },
      ];
      for (const ac of accentSpecs) {
        try {
          const gltf = await loadGLTF(ac.file);
          if (sceneDisposed) return;
          const clone = gltf.scene.clone(true);
          if (ac.emissiveHex) {
            clone.traverse((child) => {
              const mesh = child as THREE.Mesh;
              if (mesh.isMesh && mesh.material) {
                const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
                mat.emissive = new THREE.Color(ac.emissiveHex);
                mat.emissiveIntensity = 0.55;
                mesh.material = mat;
              }
            });
          }
          const norm = normalizeGLTFModel(clone, ac.size, true);
          norm.position.set(...ac.pos);
          norm.rotation.y = ac.rotY;
          (ac.parent || gltfPropsGroup).add(norm);
        } catch {
          // Ignore offline asset
        }
      }
    };
    void loadEnvironmentAndProps();

    // 3D Rising Bubbles
    const bubbleMat = new THREE.MeshPhysicalMaterial({
      color: '#E0F2FE',
      transparent: true,
      opacity: 0.55,
      roughness: 0.05,
      clearcoat: 1.0,
    });
    const bubbles3D: Array<{
      mesh: THREE.Mesh;
      speed: number;
      baseX: number;
      baseZ: number;
      phase: number;
    }> = [];
    for (let i = 0; i < 24; i++) {
      const b = new THREE.Mesh(
        new THREE.SphereGeometry(0.038 + (i % 3) * 0.022, 12, 10),
        bubbleMat
      );
      const bx = -3.4 + ((i * 1.37) % 6.8);
      const bz = -2.4 + ((i * 0.93) % 4.6);
      b.position.set(bx, -1.5 + ((i * 0.41) % 3.8), bz);
      scene.add(b);
      bubbles3D.push({
        mesh: b,
        speed: 0.35 + (i % 4) * 0.14,
        baseX: bx,
        baseZ: bz,
        phase: i * 0.8,
      });
    }

    // Luminescent Marine Particles (Points)
    const particleCount = 120;
    const particlePos = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      particlePos[i * 3] = (Math.random() - 0.5) * 10;
      particlePos[i * 3 + 1] = -1.5 + Math.random() * 4.5;
      particlePos[i * 3 + 2] = (Math.random() - 0.5) * 7.5;
    }
    const particleGeom = new THREE.BufferGeometry();
    particleGeom.setAttribute('position', new THREE.BufferAttribute(particlePos, 3));
    const particleMat = new THREE.PointsMaterial({
      color: '#A5F3FC',
      size: 0.055,
      transparent: true,
      opacity: 0.72,
      blending: THREE.AdditiveBlending,
    });
    const particles = new THREE.Points(particleGeom, particleMat);
    scene.add(particles);

    // Real Volumetric Pixar-Style 9-Bone Zopa Dolphin inside the 3D World!
    const zopaRig: ZopaRig3DInstance = createZopaDolphinRig3D();
    zopaRig.rootGroup.scale.setScalar(1.06);
    scene.add(zopaRig.rootGroup);

    // Raycaster for 3D clicking on Dolphin / Coral Library / Pearl Clam / Sea-Lantern Nook / Seabed
    const raycaster = new THREE.Raycaster();
    const pointerDownPos = { x: 0, y: 0 };

    const onPointerDown = (e: PointerEvent) => {
      pointerDownPos.x = e.clientX;
      pointerDownPos.y = e.clientY;
    };

    const onPointerUp = (e: PointerEvent) => {
      const moved = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
      if (moved > 7) return;

      const r = canvas.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) return;
      const ndc = new THREE.Vector2(
        ((e.clientX - r.left) / r.width) * 2 - 1,
        -((e.clientY - r.top) / r.height) * 2 + 1
      );
      raycaster.setFromCamera(ndc, camera);

      const h = handlersRef.current;
      if (raycaster.intersectObject(zopaRig.rootGroup, true).length > 0) {
        h.triggerPetZopa();
        return;
      }
      if (raycaster.intersectObject(clamObj.group, true).length > 0) {
        h.triggerPearlConch();
        return;
      }
      if (raycaster.intersectObject(bookObj.group, true).length > 0) {
        h.triggerCoralBook();
        return;
      }
      if (raycaster.intersectObject(nookObj.group, true).length > 0) {
        h.triggerLanternNook();
        return;
      }

      const waterHits = raycaster.intersectObject(seabed, false);
      if (waterHits.length > 0) {
        const pt = waterHits[0].point;
        const clampedX = Math.max(-2.6, Math.min(2.6, pt.x));
        const clampedZ = Math.max(-1.8, Math.min(1.8, pt.z));
        swimRef.current.target = {
          pos: new THREE.Vector3(clampedX, 0.25, clampedZ),
          mode: 'water',
          holdUntil: performance.now() + 2600,
        };
        setIsSleepingAtNook(false);
        setShowBookProp(false);
        setReadingSparkIdx(null);
        h.onExpressionChange('swimming');
        h.onStatusNoteChange(`${h.nickname} đang bơi 3D tới vị trí bạn vừa chạm!`);
      }
    };

    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointerup', onPointerUp);

    let rafId = 0;
    let lastMs = performance.now();
    let elapsed = 0;

    const tick = (nowMs: number) => {
      if (isDocHiddenRef.current || !isVisibleRef.current) {
        rafId = 0;
        return;
      }

      const dt = Math.min(0.05, Math.max(0.001, (nowMs - lastMs) / 1000));
      lastMs = nowMs;

      const p = propsRef.current;
      const sw = swimRef.current;
      const th = p.activeTheme;

      if (scene.fog instanceof THREE.FogExp2) {
        scene.fog.color.lerp(new THREE.Color(th.fogHex), 0.08);
        (scene.background as THREE.Color).lerp(new THREE.Color(th.fogHex), 0.08);
      }
      seabedMat.color.lerp(new THREE.Color(th.sandHex), 0.08);
      hemiLight.color.lerp(new THREE.Color(th.ambientHex), 0.08);
      rimDir.color.lerp(new THREE.Color(th.rimHex), 0.08);
      shaftMat.color.lerp(new THREE.Color(th.shaftHex), 0.08);

      const curRect = stage.getBoundingClientRect();
      const cw = Math.max(300, Math.round(curRect.width));
      const ch = Math.max(320, Math.round(curRect.height));
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)) {
        renderer?.setPixelRatio(dpr);
        renderer?.setSize(cw, ch, false);
        camera.aspect = cw / ch;
        camera.updateProjectionMatrix();
      }

      // Smooth camera preset interpolation
      const camTrans = cameraTransitionRef.current;
      if (camTrans.active) {
        const k = 1 - Math.exp(-dt * 6.5);
        camera.position.lerp(camTrans.pos, k);
        controls.target.lerp(camTrans.target, k);
        if (
          camera.position.distanceTo(camTrans.pos) < 0.03 &&
          controls.target.distanceTo(camTrans.target) < 0.02
        ) {
          camera.position.copy(camTrans.pos);
          controls.target.copy(camTrans.target);
          camTrans.active = false;
        }
      }

      controls.autoRotate = p.autoRotate360 && !p.reducedMotion;
      controls.update();

      if (!p.reducedMotion) {
        elapsed += dt;
        causticTex.offset.x = (elapsed * 0.03) % 1;
        causticTex.offset.y = (elapsed * 0.02) % 1;

        sw.blinkTimer += dt;
        if (!sw.isBlinking && sw.blinkTimer >= sw.nextBlinkAt) {
          sw.isBlinking = true;
          sw.blinkTimer = 0;
        }
        if (sw.isBlinking) {
          if (sw.blinkTimer < 0.17) {
            sw.blinkAmount = Math.sin((sw.blinkTimer / 0.17) * Math.PI);
          } else {
            sw.isBlinking = false;
            sw.blinkTimer = 0;
            sw.blinkAmount = 0;
            sw.nextBlinkAt = 3.1 + Math.random() * 1.4;
          }
        } else {
          sw.blinkAmount = p.expression === 'blinking' ? 1 : 0;
        }

        const iMul =
          p.intensity === 'gentle'
            ? 0.65
            : p.intensity === 'lively' || p.intensity === 'playful'
            ? 1.3
            : 1.0;

        if (sw.target && performance.now() > sw.target.holdUntil) {
          sw.target = null;
        }

        const goal = new THREE.Vector3();
        if (sw.target) {
          goal.copy(sw.target.pos);
        } else if (p.expression === 'sleeping') {
          goal.set(0, -0.58, -1.25);
        } else {
          sw.figure8T += dt * 0.45 * iMul;
          goal.set(
            Math.sin(sw.figure8T) * 1.35,
            0.25 + Math.sin(sw.figure8T * 2) * 0.28,
            Math.cos(sw.figure8T * 0.7) * 0.65
          );
        }

        const diff = goal.clone().sub(sw.pos);
        const dist = diff.length();
        if (dist > 0.04) {
          const desired = diff.normalize().multiplyScalar(Math.min(1.8 * iMul, dist * 1.6));
          sw.vel.lerp(desired, 1 - Math.exp(-dt * 4.2));
        } else {
          sw.vel.multiplyScalar(Math.exp(-dt * 5.0));
        }
        sw.pos.addScaledVector(sw.vel, dt);

        const speedMag = sw.vel.length();
        sw.swimSpeed +=
          (Math.min(2.2, Math.max(0.65, 0.8 + speedMag * 0.7)) - sw.swimSpeed) *
          (1 - Math.exp(-dt * 4));

        if (speedMag > 0.08) {
          const desiredYaw = Math.atan2(-sw.vel.z, sw.vel.x);
          let deltaYaw = desiredYaw - sw.yaw;
          while (deltaYaw > Math.PI) deltaYaw -= Math.PI * 2;
          while (deltaYaw < -Math.PI) deltaYaw += Math.PI * 2;
          sw.yaw += deltaYaw * (1 - Math.exp(-dt * 4.5));
          sw.roll +=
            (Math.max(-0.22, Math.min(0.22, -deltaYaw * 0.4)) - sw.roll) *
            (1 - Math.exp(-dt * 5));
        } else {
          sw.roll *= Math.exp(-dt * 4);
        }

        // Animate CC0 Quaternius fish school + skeletal AnimationMixers
        for (const f of animatedFish) {
          const ft = elapsed * f.speed + f.phase;
          const nx = Math.cos(ft) * f.radiusX;
          const nz = Math.sin(ft) * f.radiusZ;
          const ny = f.baseY + Math.sin(ft * 2.1) * 0.14;
          const vx = -Math.sin(ft) * f.radiusX * f.speed;
          const vz = Math.cos(ft) * f.radiusZ * f.speed;
          f.pivot.position.set(nx, ny, nz);
          // Quaternius fish models face +Z locally
          f.pivot.rotation.y = Math.atan2(vx, vz);
          f.mixer?.update(dt);
        }

        // Gentle underwater sway for CC0 aquatic plants
        for (const sp of swayingPlants) {
          sp.obj.rotation.z = sp.baseRotZ + Math.sin(elapsed * 1.4 + sp.phase) * 0.07;
        }

        for (const b of bubbles3D) {
          b.mesh.visible = p.bubblesEnabled;
          if (p.bubblesEnabled) {
            b.mesh.position.y += b.speed * dt;
            b.mesh.position.x = b.baseX + Math.sin(elapsed * 1.6 + b.phase) * 0.08;
            if (b.mesh.position.y > 2.4) {
              b.mesh.position.y = -1.55;
            }
          }
        }

        bookObj.constellation.rotation.y = elapsed * 0.65;
        bookObj.constellation.position.y = 0.95 + Math.sin(elapsed * 1.8) * 0.05;
        clamObj.upperValve.rotation.z =
          p.expression === 'dancing'
            ? 0.66 + Math.sin(elapsed * 4.5) * 0.16
            : 0.66 + Math.sin(elapsed * 1.3) * 0.05;
        clamObj.pearlLight.intensity = 1.7 + Math.sin(elapsed * 2.4) * 0.45;
        nookObj.lanternLight.intensity = 1.5 + Math.sin(elapsed * 2.0) * 0.3;
        particles.rotation.y = elapsed * 0.03;
      }

      zopaRig.setAccessory(
        normalizeZopaAccessoryId(p.accessory),
        false,
        p.showBookProp || p.expression === 'reading'
      );
      zopaRig.updateAnimation({
        timeSec: elapsed,
        expression: p.expression as Zopa3DPoseExpression,
        intensity: p.intensity,
        swimSpeed: sw.swimSpeed,
        blinkAmount: sw.blinkAmount,
        gazeX: 0,
        gazeY: 0,
        reducedMotion: p.reducedMotion,
      });

      zopaRig.rootGroup.position.copy(sw.pos);
      zopaRig.rootGroup.rotation.set(sw.roll, sw.yaw, sw.pitch);

      if (bodyTeleRef.current) {
        bodyTeleRef.current.style.transform = `translate3d(${(sw.pos.x * 20).toFixed(2)}px, ${(sw.pos.y * 20).toFixed(2)}px, 0) rotateY(${(sw.yaw * 57.3).toFixed(1)}deg)`;
      }
      if (tailTeleRef.current) {
        tailTeleRef.current.style.transform = `rotate(${(zopaRig.bones.tailFluke.rotation.y * 57.3).toFixed(2)}deg)`;
      }
      if (flipperLeftTeleRef.current) {
        flipperLeftTeleRef.current.style.transform = `rotate(${(zopaRig.bones.flipperL.rotation.x * 57.3).toFixed(2)}deg)`;
      }
      if (flipperRightTeleRef.current) {
        flipperRightTeleRef.current.style.transform = `rotate(${(zopaRig.bones.flipperR.rotation.x * 57.3).toFixed(2)}deg)`;
      }
      if (eyesTeleRef.current) {
        eyesTeleRef.current.style.transform = `scaleY(${(1 - sw.blinkAmount * 0.85).toFixed(3)})`;
      }

      renderer?.render(scene, camera);
      if (!p.reducedMotion || camTrans.active) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        rafId = 0;
      }
    };

    const startLoop = () => {
      if (rafId) return;
      lastMs = performance.now();
      rafId = window.requestAnimationFrame(tick);
    };

    const stopLoop = () => {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
      }
    };

    const handleVis = () => {
      isDocHiddenRef.current = document.hidden;
      if (document.hidden) stopLoop();
      else startLoop();
    };
    document.addEventListener('visibilitychange', handleVis);

    let observer: IntersectionObserver | null = null;
    if (typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(
        (entries) => {
          isVisibleRef.current = entries.some((entry) => entry.isIntersecting);
          if (isVisibleRef.current) startLoop();
          else stopLoop();
        },
        { threshold: 0.02 }
      );
      observer.observe(stage);
    }

    startLoop();

    return () => {
      sceneDisposed = true;
      stopLoop();
      controls.removeEventListener('start', onControlStart);
      canvas.removeEventListener('pointerdown', onPointerDown);
      canvas.removeEventListener('pointerup', onPointerUp);
      document.removeEventListener('visibilitychange', handleVis);
      observer?.disconnect();
      controls.dispose();
      animatedFish.forEach((f) => f.mixer?.stopAllAction());
      zopaRig.dispose();
      disposeObject3DResources(gltfPropsGroup);
      disposeObject3DResources(bookObj.group);
      disposeObject3DResources(clamObj.group);
      disposeObject3DResources(nookObj.group);
      causticTex.dispose();
      particleGeom.dispose();
      particleMat.dispose();
      seabedMat.dispose();
      shaftMat.dispose();
      bubbleMat.dispose();
      renderer?.dispose();
    };
  }, []);

  // Re-trigger single render when reducedMotion changes or presets update while paused
  useEffect(() => {
    if (!reducedMotion || !cameraRef.current || !controlsRef.current) return;
    controlsRef.current.update();
  }, [reducedMotion, activeCameraPreset, roomTheme, accessory, expression]);

  // Interactive clickable bubbles loop
  useEffect(() => {
    if (!bubblesEnabled || reducedMotion) return;
    const interval = window.setInterval(() => {
      if (isDocHiddenRef.current || !isVisibleRef.current) return;
      setInteractiveBubbles((prev) =>
        prev.map((b) => {
          const nextY = b.yPct - b.speed * 0.08;
          if (nextY < 14) {
            return {
              ...b,
              yPct: 84,
              xPct: 14 + ((b.id * 19 + Math.floor(Math.random() * 25)) % 72),
            };
          }
          return { ...b, yPct: nextY };
        })
      );
    }, 65);
    return () => window.clearInterval(interval);
  }, [bubblesEnabled, reducedMotion]);

  useEffect(() => {
    return () => {
      recorderCleanupRef.current?.();
      if (dolphinAudioRef.current) {
        dolphinAudioRef.current.pause();
        dolphinAudioRef.current = null;
      }
    };
  }, []);

  const handlePopBubble = (e: React.MouseEvent, bubble: InteractiveBubble) => {
    e.stopPropagation();
    playSanctuaryAudio('pop', soundEnabled);
    void triggerDolphinBioacousticClip('bubble_play', false);
    setInteractiveBubbles((prev) =>
      prev.map((item) =>
        item.id === bubble.id
          ? {
              ...item,
              yPct: 84,
              xPct: 16 + ((item.id * 23 + Math.floor(Math.random() * 30)) % 68),
            }
          : item
      )
    );
    onCompanionEvent('bubble_pop', 'playing', 'Bụp! Bóng nước vỡ rồi (+3 XP, +4 Thân thiết)!');
  };

  // Live 5s WebM Capture directly from the 3D WebGL canvas (zero taint)
  const handleRecordWebM = () => {
    if (recordState === 'recording') return;
    const webglCanvas = webglCanvasRef.current;
    if (
      !webglCanvas ||
      typeof MediaRecorder === 'undefined' ||
      !HTMLCanvasElement.prototype.captureStream
    ) {
      setRecordState('unsupported');
      onStatusNoteChange('Trình duyệt hiện tại chưa hỗ trợ quay WebM trực tiếp.');
      window.setTimeout(() => setRecordState('idle'), 3000);
      return;
    }

    const mimeType =
      ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find((t) =>
        MediaRecorder.isTypeSupported(t)
      ) || 'video/webm';

    let stream: MediaStream;
    let recorder: MediaRecorder;
    try {
      stream = webglCanvas.captureStream(30);
      recorder = new MediaRecorder(stream, { mimeType, videoBitsPerSecond: 2_600_000 });
    } catch {
      setRecordState('unsupported');
      return;
    }

    const chunks: Blob[] = [];
    recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) chunks.push(ev.data);
    };

    let countdownTimer = 0;
    let stopTimer = 0;

    const cleanup = () => {
      window.clearInterval(countdownTimer);
      window.clearTimeout(stopTimer);
      stream.getTracks().forEach((tr) => tr.stop());
    };
    recorderCleanupRef.current = cleanup;

    recorder.onstop = () => {
      cleanup();
      if (chunks.length > 0) {
        const blob = new Blob(chunks, { type: mimeType });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = 'zopa_3d_world_recording.webm';
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 4000);
        setRecordState('saved');
        onStatusNoteChange('Đã lưu video WebM 5 giây thế giới thủy cung 3D của Zopa!');
        window.setTimeout(() => setRecordState('idle'), 3500);
      } else {
        setRecordState('idle');
      }
    };

    setRecordState('recording');
    setRecordSecondsLeft(5);
    recorder.start(250);

    let remaining = 5;
    countdownTimer = window.setInterval(() => {
      remaining = Math.max(1, remaining - 1);
      setRecordSecondsLeft(remaining);
    }, 1000);

    stopTimer = window.setTimeout(() => {
      if (recorder.state !== 'inactive') {
        recorder.stop();
      }
    }, 5000);
  };

  const activeReadingSpark =
    readingSparkIdx !== null ? READING_SPARKS[readingSparkIdx] : null;

  return (
    <div className="liquid-glass-card flex flex-col justify-between overflow-hidden rounded-3xl p-0">
      {/* Main 3D WebGL Underwater Sanctuary Viewport */}
      <div
        ref={stageRef}
        data-zopa-actor="dolphin"
        data-zopa-rig="threejs-webgl-3d"
        data-zopa-expression={expression}
        className={`relative flex min-h-[460px] flex-1 select-none flex-col justify-between overflow-hidden p-3.5 sm:p-4 lg:h-[580px] ${activeTheme.stageClass}`}
      >
        {/* Fullscreen Interactive Three.js 3D Scene Canvas */}
        <canvas
          ref={webglCanvasRef}
          data-zopa-canvas="true"
          data-zopa-webgl={webglReady ? 'true' : 'false'}
          data-zopa-aquarium="threejs-3d"
          aria-label={`Thế giới thủy cung 3D của ${nickname} — kéo để xoay 360 độ`}
          className="absolute inset-0 h-full w-full cursor-grab active:cursor-grabbing"
        />

        {!webglReady && (
          <img
            src={activeTheme.artworkUrl}
            alt={activeTheme.name}
            className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-80"
          />
        )}

        {/* Hidden telemetry markers synchronized with live 3D bones */}
        <div aria-hidden="true" className="sr-only">
          <span ref={bodyTeleRef} data-zopa-part="body" />
          <span ref={tailTeleRef} data-zopa-part="tail" />
          <span ref={flipperLeftTeleRef} data-zopa-part="flipper-left" />
          <span ref={flipperRightTeleRef} data-zopa-part="flipper-right" />
          <span ref={eyesTeleRef} data-zopa-part="eyes" />
        </div>

        {/* Interactive Overlay Bubbles & Floating Hearts/Notes */}
        <div className="pointer-events-none absolute inset-0 z-10">
          {bubblesEnabled &&
            interactiveBubbles.map((bubble) => (
              <button
                key={bubble.id}
                type="button"
                data-zopa-action="bubble"
                aria-label="Chạm vỡ bóng nước nhận XP"
                onClick={(e) => handlePopBubble(e, bubble)}
                style={{
                  left: `${bubble.xPct}%`,
                  top: `${bubble.yPct}%`,
                  width: `${bubble.size}px`,
                  height: `${bubble.size}px`,
                  transform: 'translate(-50%, -50%)',
                }}
                className="pointer-events-auto absolute flex items-center justify-center rounded-full border border-sky-200/75 bg-gradient-to-br from-white/35 via-sky-200/20 to-teal-300/25 shadow-[inset_0_2px_6px_rgba(255,255,255,0.65),0_4px_12px_rgba(56,189,248,0.2)] backdrop-blur-[1px] transition-transform hover:scale-110 active:scale-90"
              >
                <span className="pointer-events-none absolute left-[22%] top-[18%] h-[26%] w-[26%] rounded-full bg-white/80" />
              </button>
            ))}

          <AnimatePresence>
            {floatingHearts.map((item) => (
              <motion.div
                key={item.id}
                initial={{ opacity: 0, y: 6, scale: 0.7 }}
                animate={{ opacity: [0, 1, 0], y: -38, scale: [0.85, 1.15, 0.95] }}
                exit={{ opacity: 0 }}
                transition={{ duration: 1.35, ease: 'easeOut' }}
                style={{ left: `${item.xPct}%`, top: `${item.yPct}%` }}
                className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2"
              >
                {item.kind === 'heart' ? (
                  <Heart className="h-5 w-5 fill-rose-400 text-rose-300 drop-shadow" />
                ) : (
                  <Music2 className="h-5 w-5 text-cyan-200 drop-shadow" />
                )}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>

        {/* Top HUD Bar: Room Theme Pills + Camera Angle Presets + 360° Orbit + Reset + WebM Recorder + Rename */}
        <div
          data-zopa-hud="top"
          className="relative z-30 flex w-full flex-col gap-2"
        >
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <div className="liquid-glass-pill inline-flex flex-wrap items-center gap-1 p-1">
              {AQUARIUM_ROOM_THEMES.map((rt) => {
                const isActive = roomTheme === rt.id;
                return (
                  <button
                    key={rt.id}
                    type="button"
                    disabled={busy}
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectRoomTheme(rt.id);
                    }}
                    className={`relative inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold transition-colors ${
                      isActive
                        ? 'text-white'
                        : 'text-slate-700 hover:text-slate-950 dark:text-slate-200 dark:hover:text-white'
                    }`}
                  >
                    {isActive && (
                      <motion.span
                        layoutId="zopa-room-theme-pill"
                        transition={
                          reducedMotion
                            ? { duration: 0 }
                            : ZOPA_MOTION_TOKENS.spring.liquidPill
                        }
                        className={`absolute inset-0 rounded-full bg-gradient-to-r ${rt.pillClass} shadow-sm`}
                      />
                    )}
                    <Palette className="relative z-10 h-3 w-3" />
                    <span className="relative z-10">{rt.name}</span>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                data-zopa-action="rotate-360"
                onClick={handleToggle360}
                className={`liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-bold transition-all ${
                  autoRotate360
                    ? 'bg-cyan-500/25 text-cyan-900 ring-1 ring-cyan-400 dark:text-cyan-200'
                    : 'text-slate-700 hover:brightness-105 dark:text-slate-100'
                }`}
              >
                <RotateCw className={`h-3 w-3 ${autoRotate360 ? 'animate-spin' : ''}`} />
                <span>Xoay 360°</span>
              </button>

              <button
                type="button"
                data-zopa-action="reset-camera"
                onClick={handleResetCamera}
                className="liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:brightness-105 dark:text-slate-100"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Đặt lại góc nhìn</span>
              </button>

              <button
                type="button"
                data-zopa-action="record-clip"
                disabled={recordState === 'recording'}
                onClick={(e) => {
                  e.stopPropagation();
                  handleRecordWebM();
                }}
                className={`liquid-glass-pill inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-bold transition-all ${
                  recordState === 'recording'
                    ? 'text-rose-600 dark:text-rose-300'
                    : recordState === 'saved'
                    ? 'text-emerald-700 dark:text-emerald-300'
                    : 'text-slate-700 hover:brightness-105 dark:text-slate-100'
                }`}
              >
                <Video
                  className={`h-3 w-3 ${
                    recordState === 'recording'
                      ? 'animate-pulse text-rose-500'
                      : 'text-cyan-600 dark:text-cyan-300'
                  }`}
                />
                <span>
                  {recordState === 'recording'
                    ? `Đang quay ${recordSecondsLeft}s`
                    : recordState === 'saved'
                    ? 'Đã lưu WebM'
                    : recordState === 'unsupported'
                    ? 'Chưa hỗ trợ WebM'
                    : 'Quay clip 5s · WebM'}
                </span>
              </button>

              {editingName ? (
                <form
                  onSubmit={onSaveNickname}
                  onClick={(e) => e.stopPropagation()}
                  className="flex items-center gap-1.5"
                >
                  <input
                    type="text"
                    maxLength={32}
                    value={nicknameDraft}
                    onChange={(e) => onNicknameDraftChange(e.target.value)}
                    className="w-24 rounded-xl border border-teal-300 bg-white/95 px-2 py-1 text-xs font-bold text-slate-800 dark:border-teal-700 dark:bg-slate-900 dark:text-white"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-xl bg-teal-600 px-2.5 py-1 text-xs font-bold text-white"
                  >
                    Lưu
                  </button>
                </form>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onStartEditName();
                  }}
                  className="liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:brightness-105 dark:text-slate-100"
                >
                  <Edit3 className="h-3 w-3 text-teal-600 dark:text-teal-300" />
                  <span>Đổi tên</span>
                </button>
              )}
            </div>
          </div>

          {/* 4 Explicit Camera Angle Preset Buttons */}
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="liquid-glass-pill inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-bold text-slate-600 dark:text-slate-300">
              <Camera className="h-3 w-3 text-cyan-500" />
              <span>Góc máy 3D:</span>
            </span>
            {(Object.keys(CAMERA_PRESETS) as CameraPresetKey[]).map((key) => {
              const isSelected = activeCameraPreset === key && !autoRotate360;
              return (
                <button
                  key={key}
                  type="button"
                  data-zopa-camera={key}
                  onClick={(e) => handleSelectCameraPreset(e, key)}
                  className={`liquid-glass-pill px-2.5 py-0.5 text-[10px] font-bold transition-all ${
                    isSelected
                      ? 'bg-teal-500/25 text-teal-900 ring-1 ring-teal-400 dark:text-cyan-200'
                      : 'text-slate-700 hover:brightness-105 dark:text-slate-200'
                  }`}
                >
                  {CAMERA_PRESETS[key].label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Bilingual Reading Spark Popover (when 3D Coral Library is clicked) */}
        <AnimatePresence>
          {activeReadingSpark && (
            <motion.div
              data-zopa-hud="reading-popover"
              initial={{ opacity: 0, y: 10, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.96 }}
              transition={{ duration: reducedMotion ? 0 : 0.22 }}
              onClick={(e) => e.stopPropagation()}
              className="liquid-glass-surface absolute left-4 top-24 z-30 w-72 max-w-[calc(100%-2rem)] rounded-2xl p-3.5 text-left shadow-xl"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-extrabold text-amber-700 dark:text-amber-300">
                  <BookOpen className="h-3 w-3" />
                  <span>Coral Vocab Spark</span>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setReadingSparkIdx(null);
                    setShowBookProp(false);
                  }}
                  aria-label="Đóng thẻ từ vựng"
                  className="rounded-lg p-1 text-slate-500 hover:bg-slate-200/60 hover:text-slate-800 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-sm font-extrabold text-slate-900 dark:text-white">
                  {activeReadingSpark.word}
                </span>
                <span className="font-mono text-[10px] text-slate-500 dark:text-slate-300">
                  {activeReadingSpark.phonetic}
                </span>
              </div>
              <p className="mt-0.5 text-xs font-bold text-teal-700 dark:text-teal-300">
                {activeReadingSpark.meaningVi}
              </p>
              <p className="mt-1 text-[11px] italic text-slate-600 dark:text-slate-300">
                “{activeReadingSpark.exampleEn}”
              </p>
              <p className="mt-1 text-[10px] text-slate-500 dark:text-slate-400">
                {activeReadingSpark.tipVi}
              </p>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Bottom HUD: Accessible 3D Object Quick-Triggers + Live Mood + Gentle Care Pills */}
        <div
          data-zopa-hud="bottom"
          className="relative z-30 flex w-full flex-col gap-2"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                data-aquarium-object="conch"
                onClick={(e) => {
                  e.stopPropagation();
                  triggerPearlConch();
                }}
                onMouseEnter={() => setHoveredObject('conch')}
                onMouseLeave={() => setHoveredObject(null)}
                className={`liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[10px] font-bold transition-all ${
                  hoveredObject === 'conch' || expression === 'dancing'
                    ? 'ring-1 ring-cyan-300 text-cyan-900 dark:text-cyan-200'
                    : 'text-slate-700 dark:text-slate-100'
                }`}
              >
                <Compass className="h-3 w-3 text-cyan-500" />
                <span>Ốc Ngọc Trai 3D</span>
              </button>

              <button
                type="button"
                data-aquarium-object="book"
                onClick={(e) => {
                  e.stopPropagation();
                  triggerCoralBook();
                }}
                onMouseEnter={() => setHoveredObject('book')}
                onMouseLeave={() => setHoveredObject(null)}
                className={`liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[10px] font-bold transition-all ${
                  hoveredObject === 'book' || expression === 'reading'
                    ? 'ring-1 ring-amber-300 text-amber-900 dark:text-amber-200'
                    : 'text-slate-700 dark:text-slate-100'
                }`}
              >
                <BookOpen className="h-3 w-3 text-amber-500" />
                <span>Giá Sách San Hô 3D</span>
              </button>

              <button
                type="button"
                data-aquarium-object="nook"
                onClick={(e) => {
                  e.stopPropagation();
                  triggerLanternNook();
                }}
                onMouseEnter={() => setHoveredObject('nook')}
                onMouseLeave={() => setHoveredObject(null)}
                className={`liquid-glass-pill inline-flex items-center gap-1 px-2.5 py-1 text-[10px] font-bold transition-all ${
                  hoveredObject === 'nook' || isSleepingAtNook
                    ? 'ring-1 ring-indigo-300 text-indigo-900 dark:text-indigo-200'
                    : 'text-slate-700 dark:text-slate-100'
                }`}
              >
                <Moon className="h-3 w-3 text-indigo-400" />
                <span>{isSleepingAtNook ? 'Đánh thức Zopa' : 'Góc Đèn Sao 3D'}</span>
              </button>
            </div>

            <div className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1 text-[11px] font-bold text-slate-800 dark:text-slate-100">
              <span className="text-slate-500 dark:text-slate-300">Kéo xoay 3D</span>
              <span aria-hidden="true">·</span>
              <span>
                Biểu cảm:{' '}
                <span className="text-teal-700 dark:text-cyan-300">{expressionLabel}</span>
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                disabled={busy}
                onClick={(e) => {
                  e.stopPropagation();
                  triggerPetZopa();
                }}
                className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-bold text-rose-600 hover:brightness-105 dark:text-rose-300"
              >
                <Heart className="h-3.5 w-3.5 fill-rose-400" />
                <span>Vuốt ve</span>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={(e) => {
                  e.stopPropagation();
                  playSanctuaryAudio('pop', soundEnabled);
                  void triggerDolphinBioacousticClip('bubble_play', false);
                  onCompanionEvent(
                    'bubble_pop',
                    'playing',
                    'Bấm bóng nước vui nhộn! (+3 XP, +4 Thân thiết)'
                  );
                }}
                className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-bold text-sky-700 hover:brightness-105 dark:text-sky-300"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>Chơi bóng nước</span>
              </button>
              <button
                type="button"
                data-zopa-action="dolphin-sound"
                disabled={dolphinSoundBusy}
                onClick={handlePlayRealDolphinSound}
                className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-bold text-cyan-700 hover:brightness-105 dark:text-cyan-300"
              >
                <Volume2 className="h-3.5 w-3.5" />
                <span>Tiếng cá heo thật</span>
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  playSanctuaryAudio('sparkle', soundEnabled);
                  void triggerDolphinBioacousticClip('greeting', false);
                  onExpressionChange('encouraging');
                  onStatusNoteChange(
                    `${nickname}: "Mỗi ngày một chút thôi cũng đã rất đáng quý rồi!"`
                  );
                }}
                className="liquid-glass-pill inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-bold text-teal-700 hover:brightness-105 dark:text-teal-300"
              >
                <span>Lời cổ vũ</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Status Telemetry Ribbon */}
      {statusNote && (
        <div className="border-t border-slate-200/80 bg-teal-50/85 px-4 py-2 text-xs font-semibold text-teal-800 dark:border-slate-800 dark:bg-teal-950/50 dark:text-teal-200">
          {statusNote}
        </div>
      )}
    </div>
  );
};

export default ZopaAquariumWorld;
