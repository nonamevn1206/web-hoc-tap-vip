import * as THREE from 'three';
import { buildPixarDolphinRig, type PixarDolphinPose } from './pixarDolphinBuilder';
import type { ZopaAccessoryId, ZopaIntensity } from './zopaBus';

export type Zopa3DPoseExpression =
  | 'idle'
  | 'swimming'
  | 'greeting'
  | 'floating'
  | 'blinking'
  | 'looking_around'
  | 'following_cursor'
  | 'happy'
  | 'excited'
  | 'curious'
  | 'thinking'
  | 'confused'
  | 'sleeping'
  | 'waking_up'
  | 'reading'
  | 'listening'
  | 'speaking'
  | 'celebrating'
  | 'encouraging'
  | 'dancing'
  | 'playing'
  | 'discovering'
  | 'leveling_up'
  | 'sleepy'
  | 'petted'
  | 'waving'
  | 'proud'
  | 'shy';

export interface ZopaBonesMap {
  root: THREE.Bone;
  spine1: THREE.Bone;
  headBone: THREE.Bone;
  spine2: THREE.Bone;
  peduncle: THREE.Bone;
  tailFluke: THREE.Bone;
  flipperL: THREE.Bone;
  flipperR: THREE.Bone;
  dorsal: THREE.Bone;
}

export interface ZopaRig3DInstance {
  rootGroup: THREE.Group;
  skinnedMesh: THREE.SkinnedMesh;
  skeleton: THREE.Skeleton;
  bones: ZopaBonesMap;
  eyeLeftGroup: THREE.Group;
  eyeRightGroup: THREE.Group;
  pupilLeft: THREE.Mesh;
  pupilRight: THREE.Mesh;
  upperLidLeft: THREE.Mesh;
  upperLidRight: THREE.Mesh;
  lowerLidLeft: THREE.Mesh;
  lowerLidRight: THREE.Mesh;
  smileMesh: THREE.Mesh;
  openMouthMesh: THREE.Group;
  cheekLeft: THREE.Mesh;
  cheekRight: THREE.Mesh;
  accessories: Record<string, THREE.Object3D>;
  bookProp: THREE.Group;
  triangleCount: number;
  meshCount: number;
  boneCount: number;
  setAccessory: (accessoryId: string, forceHeadphones?: boolean, showBook?: boolean) => void;
  updateAnimation: (params: {
    timeSec: number;
    expression: Zopa3DPoseExpression;
    intensity: ZopaIntensity;
    swimSpeed: number;
    blinkAmount: number;
    gazeX: number;
    gazeY: number;
    reducedMotion: boolean;
  }) => void;
  dispose: () => void;
}

/**
 * Creates a plump rounded 3D star mesh for the starfish wand thumbnail accessory.
 */
function createStarGeometry(outerR: number, innerR: number, depth: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? outerR : innerR;
    const ang = (i * Math.PI) / 5 - Math.PI / 2;
    const x = Math.cos(ang) * r;
    const y = Math.sin(ang) * r;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: depth * 0.45,
    bevelSize: depth * 0.35,
    bevelSegments: 3,
  });
  geom.center();
  return geom;
}

/**
 * Creates a sculpted Z-emblem badge for the Aurora Headphones earcups.
 */
function createZBadgeGroup(mat: THREE.Material): THREE.Group {
  const g = new THREE.Group();
  const topBar = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.01, 0.01), mat);
  topBar.position.set(0, 0.018, 0);
  const diag = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.01, 0.01), mat);
  diag.rotation.z = 0.76;
  const botBar = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.01, 0.01), mat);
  botBar.position.set(0, -0.018, 0);
  g.add(topBar, diag, botBar);
  return g;
}

/**
 * Builds a single standalone accessory group (used both on Zopa's rig and for real 3D Wardrobe thumbnails).
 */
export function buildDetailedAccessoryMesh(accessoryId: string): THREE.Group {
  const clean = normalizeZopaAccessoryId(accessoryId);

  const matAuroraScarf = new THREE.MeshPhysicalMaterial({
    color: '#2DD4BF',
    emissive: '#0F766E',
    emissiveIntensity: 0.25,
    roughness: 0.38,
    clearcoat: 0.28,
  });
  const matAuroraViolet = new THREE.MeshPhysicalMaterial({
    color: '#8B5CF6',
    emissive: '#4C1D95',
    emissiveIntensity: 0.24,
    roughness: 0.34,
    clearcoat: 0.35,
  });
  const matGold = new THREE.MeshStandardMaterial({
    color: '#FBBF24',
    metalness: 0.72,
    roughness: 0.22,
  });
  const matPearl = new THREE.MeshPhysicalMaterial({
    color: '#F8FAFC',
    emissive: '#BAE6FD',
    emissiveIntensity: 0.22,
    roughness: 0.12,
    clearcoat: 1.0,
    iridescence: 0.35,
  });
  const matDarkIndigo = new THREE.MeshPhysicalMaterial({
    color: '#312E81',
    roughness: 0.24,
    clearcoat: 0.65,
  });
  const matCyanGlow = new THREE.MeshStandardMaterial({
    color: '#38BDF8',
    emissive: '#22D3EE',
    emissiveIntensity: 0.9,
    roughness: 0.18,
  });

  if (clean === 'aurora_scarf') {
    const scarfGroup = new THREE.Group();
    scarfGroup.name = 'acc_aurora_scarf';
    const neckPts = [
      new THREE.Vector3(0.24, 0.04, 0.32),
      new THREE.Vector3(0.20, 0.32, 0.0),
      new THREE.Vector3(0.24, 0.04, -0.32),
      new THREE.Vector3(0.29, -0.25, 0.0),
      new THREE.Vector3(0.24, 0.04, 0.32),
    ];
    const collarCurve = new THREE.CatmullRomCurve3(neckPts, true);
    const collar = new THREE.Mesh(
      new THREE.TubeGeometry(collarCurve, 44, 0.052, 14, true),
      matAuroraScarf
    );
    scarfGroup.add(collar);

    const trimCurve = new THREE.CatmullRomCurve3(
      neckPts.map((p) => p.clone().multiplyScalar(1.03)),
      true
    );
    const trim = new THREE.Mesh(
      new THREE.TubeGeometry(trimCurve, 36, 0.018, 10, true),
      matAuroraViolet
    );
    scarfGroup.add(trim);

    // Flowing ribbon tails draped across chest
    const tailCurve1 = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.28, -0.22, 0.08),
      new THREE.Vector3(0.20, -0.32, 0.18),
      new THREE.Vector3(0.08, -0.37, 0.24),
    ]);
    const tail1 = new THREE.Mesh(new THREE.TubeGeometry(tailCurve1, 18, 0.036, 10, false), matAuroraViolet);
    scarfGroup.add(tail1);

    const tailCurve2 = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.29, -0.23, -0.06),
      new THREE.Vector3(0.21, -0.33, -0.15),
      new THREE.Vector3(0.11, -0.38, -0.20),
    ]);
    const tail2 = new THREE.Mesh(new THREE.TubeGeometry(tailCurve2, 18, 0.032, 10, false), matAuroraScarf);
    scarfGroup.add(tail2);

    const clasp = new THREE.Mesh(new THREE.SphereGeometry(0.034, 14, 12), matPearl);
    clasp.position.set(0.32, -0.24, 0.0);
    scarfGroup.add(clasp);
    return scarfGroup;
  }

  if (clean === 'pearl_shell') {
    const shellGroup = new THREE.Group();
    shellGroup.name = 'acc_pearl_shell';
    const shellMat = new THREE.MeshPhysicalMaterial({
      color: '#FDE68A',
      emissive: '#F59E0B',
      emissiveIntensity: 0.08,
      roughness: 0.24,
      clearcoat: 0.68,
    });
    // Fluted 7-rib scallop fan
    for (let i = -3; i <= 3; i++) {
      const rib = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.008, 0.15, 10), shellMat);
      rib.position.set(0, Math.cos(i * 0.22) * 0.04, Math.sin(i * 0.24) * 0.065);
      rib.rotation.x = i * 0.24;
      rib.rotation.z = 0.18;
      shellGroup.add(rib);
    }
    const hinge = new THREE.Mesh(new THREE.TorusGeometry(0.032, 0.012, 10, 18), matGold);
    hinge.position.set(0, -0.04, 0);
    hinge.rotation.y = Math.PI / 2;
    shellGroup.add(hinge);

    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.046, 18, 14), matPearl);
    pearl.position.set(0.026, 0.015, 0);
    shellGroup.add(pearl);
    shellGroup.position.set(0.34, -0.25, 0);
    shellGroup.rotation.set(0, 0, -0.42);
    return shellGroup;
  }

  if (clean === 'reading_glasses') {
    const glassesGroup = new THREE.Group();
    glassesGroup.name = 'acc_reading_glasses';
    const lensMat = new THREE.MeshPhysicalMaterial({
      color: '#E0F2FE',
      transparent: true,
      opacity: 0.36,
      roughness: 0.06,
      clearcoat: 1.0,
    });
    for (const side of [-1, 1] as const) {
      const rim = new THREE.Mesh(new THREE.TorusGeometry(0.088, 0.012, 12, 28), matGold);
      rim.position.set(0.35, 0.042, side * 0.225);
      rim.rotation.y = side * -0.48 + Math.PI / 2;
      glassesGroup.add(rim);

      const lens = new THREE.Mesh(new THREE.CircleGeometry(0.084, 24), lensMat);
      lens.position.copy(rim.position);
      lens.rotation.copy(rim.rotation);
      glassesGroup.add(lens);

      const hinge = new THREE.Mesh(new THREE.SphereGeometry(0.015, 10, 8), matGold);
      hinge.position.set(0.31, 0.055, side * 0.285);
      glassesGroup.add(hinge);

      const templeCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.31, 0.055, side * 0.285),
        new THREE.Vector3(0.18, 0.065, side * 0.32),
        new THREE.Vector3(0.04, 0.04, side * 0.31),
      ]);
      const temple = new THREE.Mesh(new THREE.TubeGeometry(templeCurve, 12, 0.008, 8, false), matGold);
      glassesGroup.add(temple);
    }
    const bridge = new THREE.Mesh(
      new THREE.TorusGeometry(0.125, 0.009, 8, 18, Math.PI * 0.72),
      matGold
    );
    bridge.position.set(0.41, 0.058, 0);
    bridge.rotation.set(Math.PI / 2, -0.32, Math.PI * 0.14);
    glassesGroup.add(bridge);
    return glassesGroup;
  }

  if (clean === 'aurora_headphones') {
    const hpGroup = new THREE.Group();
    hpGroup.name = 'acc_aurora_headphones';

    // Sleek Pixar purple-indigo arched headband matching reference
    const band = new THREE.Mesh(
      new THREE.TorusGeometry(0.34, 0.032, 14, 38, Math.PI * 1.08),
      matAuroraViolet
    );
    band.position.set(0.10, 0.07, 0);
    band.rotation.set(0, Math.PI / 2, -0.26);
    hpGroup.add(band);

    const bandGlow = new THREE.Mesh(
      new THREE.TorusGeometry(0.354, 0.011, 10, 34, Math.PI * 1.02),
      matCyanGlow
    );
    bandGlow.position.copy(band.position);
    bandGlow.rotation.copy(band.rotation);
    hpGroup.add(bandGlow);

    // Cute translucent aurora visor lip on forehead band
    const visor = new THREE.Mesh(
      new THREE.TorusGeometry(0.28, 0.022, 10, 28, Math.PI * 0.65),
      new THREE.MeshPhysicalMaterial({
        color: '#A5F3FC',
        emissive: '#38BDF8',
        emissiveIntensity: 0.35,
        transparent: true,
        opacity: 0.68,
        roughness: 0.1,
        clearcoat: 1.0,
      })
    );
    visor.position.set(0.22, 0.25, 0);
    visor.rotation.set(Math.PI / 2, 0.38, -Math.PI * 0.325);
    hpGroup.add(visor);

    for (const side of [-1, 1] as const) {
      const cushion = new THREE.Mesh(
        new THREE.TorusGeometry(0.088, 0.028, 12, 24),
        matDarkIndigo
      );
      cushion.position.set(0.10, 0.02, side * 0.315);
      hpGroup.add(cushion);

      const cup = new THREE.Mesh(
        new THREE.CylinderGeometry(0.102, 0.095, 0.068, 24),
        matAuroraViolet
      );
      cup.position.set(0.10, 0.02, side * 0.342);
      cup.rotation.x = Math.PI / 2;
      hpGroup.add(cup);

      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.078, 0.012, 10, 26), matCyanGlow);
      ring.position.set(0.10, 0.02, side * 0.378);
      hpGroup.add(ring);

      const zBadge = createZBadgeGroup(matCyanGlow);
      zBadge.position.set(0.10, 0.02, side * 0.382);
      zBadge.rotation.y = side > 0 ? Math.PI / 2 : -Math.PI / 2;
      hpGroup.add(zBadge);

      // Tiny golden star charm on top of earcup (reference detail)
      const starCharm = new THREE.Mesh(createStarGeometry(0.036, 0.017, 0.014), matGold);
      starCharm.position.set(0.12, 0.125, side * 0.345);
      starCharm.rotation.y = side * 0.3;
      hpGroup.add(starCharm);
    }
    return hpGroup;
  }

  if (clean === 'explorer_hat') {
    const hatGroup = new THREE.Group();
    hatGroup.name = 'acc_explorer_hat';
    const hatMat = new THREE.MeshStandardMaterial({ color: '#FDE68A', roughness: 0.62 });
    const hatBandMat = new THREE.MeshStandardMaterial({ color: '#0D9488', roughness: 0.42 });

    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.30, 0.32, 0.024, 32), hatMat);
    brim.scale.set(1.14, 1, 0.96);
    hatGroup.add(brim);

    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.185, 0.145, 28), hatMat);
    crown.position.y = 0.075;
    hatGroup.add(crown);

    const domeTop = new THREE.Mesh(
      new THREE.SphereGeometry(0.145, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5),
      hatMat
    );
    domeTop.position.y = 0.145;
    domeTop.scale.set(1, 0.45, 1);
    hatGroup.add(domeTop);

    const ribbon = new THREE.Mesh(new THREE.CylinderGeometry(0.188, 0.188, 0.034, 28), hatBandMat);
    ribbon.position.y = 0.030;
    hatGroup.add(ribbon);

    const compassBadge = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.014, 16), matGold);
    compassBadge.position.set(0.188, 0.034, 0);
    compassBadge.rotation.z = Math.PI / 2;
    hatGroup.add(compassBadge);

    hatGroup.position.set(0.10, 0.355, 0);
    hatGroup.rotation.set(0, 0, -0.14);
    return hatGroup;
  }

  if (clean === 'diving_goggles') {
    const goggleGroup = new THREE.Group();
    goggleGroup.name = 'acc_diving_goggles';
    const goggleFrameMat = new THREE.MeshPhysicalMaterial({
      color: '#0891B2',
      roughness: 0.22,
      clearcoat: 0.78,
    });
    const goggleLensMat = new THREE.MeshPhysicalMaterial({
      color: '#67E8F9',
      transparent: true,
      opacity: 0.65,
      roughness: 0.08,
      clearcoat: 1.0,
    });
    const strap = new THREE.Mesh(
      new THREE.TorusGeometry(0.305, 0.018, 12, 34),
      new THREE.MeshStandardMaterial({ color: '#0E7490', roughness: 0.48 })
    );
    strap.rotation.set(Math.PI / 2, 0.26, 0);
    strap.position.set(-0.08, -0.02, 0);
    goggleGroup.add(strap);

    for (const side of [-1, 1] as const) {
      const bezel = new THREE.Mesh(
        new THREE.TorusGeometry(0.068, 0.016, 10, 22),
        goggleFrameMat
      );
      bezel.position.set(0.20, 0.02, side * 0.095);
      bezel.rotation.y = side * -0.32 + Math.PI / 2;
      bezel.scale.set(1.22, 0.88, 1);
      goggleGroup.add(bezel);

      const glass = new THREE.Mesh(new THREE.CircleGeometry(0.064, 20), goggleLensMat);
      glass.position.copy(bezel.position);
      glass.rotation.copy(bezel.rotation);
      glass.scale.copy(bezel.scale);
      goggleGroup.add(glass);
    }

    // Mini snorkel tube on right side
    const snorkelCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.08, -0.04, 0.29),
      new THREE.Vector3(0.03, 0.08, 0.30),
      new THREE.Vector3(0.01, 0.24, 0.28),
    ]);
    const snorkel = new THREE.Mesh(
      new THREE.TubeGeometry(snorkelCurve, 14, 0.016, 10, false),
      new THREE.MeshStandardMaterial({ color: '#FB7185', roughness: 0.35 })
    );
    goggleGroup.add(snorkel);

    goggleGroup.position.set(0.14, 0.29, 0);
    goggleGroup.rotation.set(0, 0, -0.32);
    return goggleGroup;
  }

  if (clean === 'scholar_ribbon') {
    const bowGroup = new THREE.Group();
    bowGroup.name = 'acc_scholar_ribbon';
    const bowMat = new THREE.MeshPhysicalMaterial({
      color: '#4F46E5',
      roughness: 0.30,
      clearcoat: 0.38,
    });
    const bowEdgeMat = new THREE.MeshStandardMaterial({ color: '#818CF8', roughness: 0.35 });

    for (const side of [-1, 1] as const) {
      const loop = new THREE.Mesh(new THREE.TorusGeometry(0.056, 0.026, 12, 22), bowMat);
      loop.position.set(0, 0.008, side * 0.068);
      loop.rotation.y = Math.PI / 2;
      loop.scale.set(1.28, 0.78, 0.55);
      bowGroup.add(loop);

      const tail = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.095, 0.034), bowEdgeMat);
      tail.position.set(0, -0.058, side * 0.034);
      tail.rotation.x = side * 0.32;
      bowGroup.add(tail);
    }
    const knot = new THREE.Mesh(new THREE.SphereGeometry(0.034, 14, 12), matGold);
    knot.scale.set(0.85, 1.0, 1.05);
    bowGroup.add(knot);
    bowGroup.position.set(0.34, -0.24, 0);
    bowGroup.rotation.set(0, 0, -0.38);
    return bowGroup;
  }

  if (clean === 'star_wand') {
    const wandGroup = new THREE.Group();
    wandGroup.name = 'acc_star_wand';
    const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.012, 0.45, 12), matGold);
    rod.position.set(0.13, 0.06, 0);
    rod.rotation.z = -0.55;
    wandGroup.add(rod);

    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.025, 0.008, 8, 16), matCyanGlow);
    collar.position.set(0.22, 0.19, 0);
    collar.rotation.z = -0.55;
    wandGroup.add(collar);

    const starMat = new THREE.MeshPhysicalMaterial({
      color: '#FDE047',
      emissive: '#F59E0B',
      emissiveIntensity: 0.62,
      roughness: 0.20,
      clearcoat: 0.6,
    });
    const star = new THREE.Mesh(createStarGeometry(0.115, 0.052, 0.036), starMat);
    star.position.set(0.25, 0.25, 0);
    star.rotation.y = 0.45;
    wandGroup.add(star);

    const starEyeMat = new THREE.MeshBasicMaterial({ color: '#451A03' });
    for (const s of [-1, 1] as const) {
      const se = new THREE.Mesh(new THREE.SphereGeometry(0.01, 8, 8), starEyeMat);
      se.position.set(0.25 + s * 0.022, 0.26, 0.035);
      wandGroup.add(se);
    }

    wandGroup.position.set(0.02, -0.14, 0.24);
    return wandGroup;
  }

  if (clean === 'pearl_crown') {
    const crownGroup = new THREE.Group();
    crownGroup.name = 'acc_pearl_crown';
    const crownBase = new THREE.Mesh(new THREE.TorusGeometry(0.135, 0.022, 12, 28), matGold);
    crownBase.rotation.x = Math.PI / 2;
    crownGroup.add(crownBase);

    for (let i = 0; i < 6; i++) {
      const ang = (i / 6) * Math.PI * 2;
      const height = i === 0 ? 0.125 : 0.095;
      const spike = new THREE.Mesh(new THREE.ConeGeometry(0.028, height, 10), matGold);
      spike.position.set(Math.cos(ang) * 0.13, height * 0.5, Math.sin(ang) * 0.13);
      crownGroup.add(spike);

      const gem = new THREE.Mesh(
        new THREE.SphereGeometry(i === 0 ? 0.028 : 0.021, 14, 12),
        i % 2 === 0
          ? matPearl
          : new THREE.MeshPhysicalMaterial({ color: '#FB7185', roughness: 0.15, clearcoat: 0.9 })
      );
      gem.position.set(Math.cos(ang) * 0.13, height + 0.008, Math.sin(ang) * 0.13);
      crownGroup.add(gem);
    }
    crownGroup.position.set(0.11, 0.35, 0);
    crownGroup.rotation.set(0, 0, -0.16);
    return crownGroup;
  }

  // Fallback / 'none': small iridescent pearl charm preview
  const emptyGroup = new THREE.Group();
  const miniSphere = new THREE.Mesh(new THREE.SphereGeometry(0.12, 20, 16), matPearl);
  emptyGroup.add(miniSphere);
  return emptyGroup;
}

export function createZopaDolphinRig3D(): ZopaRig3DInstance {
  const rootGroup = new THREE.Group();
  rootGroup.name = 'ZopaDolphinRoot';

  const pixar = buildPixarDolphinRig('high');
  pixar.rootGroup.rotation.y = Math.PI / 2;
  pixar.rootGroup.scale.setScalar(1.06);
  rootGroup.add(pixar.rootGroup);

  const stubBone = (name: string) => {
    const b = new THREE.Bone();
    b.name = name;
    return b;
  };
  const bones: ZopaBonesMap = {
    root: stubBone('root'),
    spine1: stubBone('spine1'),
    headBone: stubBone('headBone'),
    spine2: stubBone('spine2'),
    peduncle: stubBone('peduncle'),
    tailFluke: stubBone('tailFluke'),
    flipperL: stubBone('flipperL'),
    flipperR: stubBone('flipperR'),
    dorsal: stubBone('dorsal'),
  };
  const boneList = [
    bones.root,
    bones.spine1,
    bones.headBone,
    bones.spine2,
    bones.peduncle,
    bones.tailFluke,
    bones.flipperL,
    bones.flipperR,
    bones.dorsal,
  ];
  const skeleton = new THREE.Skeleton(boneList);
  const stubMat = new THREE.MeshBasicMaterial();
  const skinnedMesh = new THREE.SkinnedMesh(new THREE.BufferGeometry(), stubMat);
  skinnedMesh.visible = false;
  const bookProp = new THREE.Group();
  bookProp.visible = false;
  const dummyMesh = new THREE.Mesh();
  const cheekLeft = new THREE.Mesh();
  const cheekRight = new THREE.Mesh();

  let flipTimer = 0;

  const setAccessory = (accessoryId: string, forceHeadphones = false, showBook = false) => {
    const clean = normalizeZopaAccessoryId(accessoryId);
    pixar.applyAccessories({
      accessoryId: forceHeadphones ? 'headphones' : clean,
      showBook,
    });
  };

  setAccessory('headphones', false, false);

  const updateAnimation: ZopaRig3DInstance['updateAnimation'] = ({
    timeSec,
    expression,
    intensity,
    swimSpeed,
    blinkAmount,
    gazeX,
    gazeY,
    reducedMotion,
  }) => {
    let pose: PixarDolphinPose = 'idle';
    if (expression === 'sleeping' || expression === 'sleepy') pose = 'sleep';
    else if (expression === 'waving' || expression === 'greeting' || expression === 'happy' || expression === 'petted') pose = 'wave';
    else if (expression === 'celebrating' || expression === 'dancing' || expression === 'leveling_up' || expression === 'excited') {
      flipTimer = (timeSec * 0.85) % (Math.PI * 2);
      pose = 'flip';
    } else if (expression === 'playing') pose = 'playBall';
    else if (expression === 'curious' || expression === 'thinking' || expression === 'reading' || expression === 'listening' || expression === 'discovering') pose = 'thinking';

    const mappedIntensity: 'soft' | 'normal' | 'playful' =
      intensity === 'gentle' ? 'soft' : intensity === 'lively' ? 'playful' : 'normal';

    pixar.update({
      timeSec,
      pose,
      intensity: mappedIntensity,
      swimSpeed,
      blinkAmount,
      gazeX,
      gazeY,
      reducedMotion,
      flipAngle: pose === 'flip' ? flipTimer : 0,
    });

    bones.tailFluke.rotation.y = pixar.tailTipJoint.rotation.y;
    bones.flipperL.rotation.x = pixar.flipperL.rotation.x;
    bones.flipperR.rotation.x = pixar.flipperR.rotation.x;
  };

  return {
    rootGroup,
    skinnedMesh,
    skeleton,
    bones,
    eyeLeftGroup: pixar.eyeLeft.group,
    eyeRightGroup: pixar.eyeRight.group,
    pupilLeft: pixar.eyeLeft.pupil,
    pupilRight: pixar.eyeRight.pupil,
    upperLidLeft: pixar.eyeLeft.lid,
    upperLidRight: pixar.eyeRight.lid,
    lowerLidLeft: dummyMesh,
    lowerLidRight: dummyMesh,
    smileMesh: pixar.smileMesh,
    openMouthMesh: pixar.openMouth,
    cheekLeft,
    cheekRight,
    accessories: pixar.accessories,
    bookProp,
    triangleCount: pixar.triangleCount,
    meshCount: pixar.meshCount,
    boneCount: boneList.length,
    setAccessory,
    updateAnimation,
    dispose: () => {
      pixar.dispose();
      skinnedMesh.geometry.dispose();
      stubMat.dispose();
      skeleton.dispose();
    },
  };
}

export function normalizeZopaAccessoryId(id: string | ZopaAccessoryId | undefined): string {
  const clean = String(id || 'none').trim();
  if (clean === 'aurora_headphones') return 'headphones';
  if (clean === 'pearl_crown') return 'crown';
  if (clean === 'coral_goggles') return 'diving_goggles';
  if (clean === 'scholar_bow') return 'scholar_ribbon';
  if (clean === 'starfish_wand') return 'star_wand';
  return clean;
}
