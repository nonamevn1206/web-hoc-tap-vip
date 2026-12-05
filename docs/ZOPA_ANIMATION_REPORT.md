# Zopalish — True Real-Time 3D Zopa Character & Living Underwater World Report

- **Date:** `2026-12-05`
- **Core 3D Rig & Model:** [`zopa3dModel.ts`](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/zopa3dModel.ts) + [`zopa_dolphin_rigged.glb`](file:///E:/Zopalish_ULTRA/frontend_next/public/assets/zopa/models/zopa_dolphin_rigged.glb) (`1,363,404` B)
- **Character Component:** [`frontend_next/src/components/ZopaDolphinRig.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaDolphinRig.tsx) (`data-zopa-rig="threejs-webgl-3d"`)
- **Underwater World:** [`frontend_next/src/components/ZopaAquariumWorld.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaAquariumWorld.tsx), [`frontend_next/src/pages/ZopaRoomPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ZopaRoomPage.tsx)
- **Detailed Model & License Specs:** [`docs/ZOPA_3D_MODEL_REPORT.md`](file:///E:/Zopalish_ULTRA/docs/ZOPA_3D_MODEL_REPORT.md), [`docs/ZOPA_ASSET_LICENSE_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/ZOPA_ASSET_LICENSE_MANIFEST.json)
- **Floating Assistant & Home:** [`frontend_next/src/components/ZopaCompanion.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaCompanion.tsx), [`frontend_next/src/pages/HomePage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/HomePage.tsx)

---

## 1. Pixar-Inspired Catmull-Rom `SkinnedMesh` (Three.js r187) & CC0 GLB World

- Upgraded Zopa from the earlier parametric mesh (`4,560` body triangles) to a high-density **Catmull-Rom spline volumetric `THREE.SkinnedMesh`** (`8,620` triangles, `97` total meshes, `9` skeleton bones, `3` morph targets: cheek-puff smile, jaw drop, curious brow) exported cleanly to [`zopa_dolphin_rigged.glb`](file:///E:/Zopalish_ULTRA/frontend_next/public/assets/zopa/models/zopa_dolphin_rigged.glb) (`1,363,404` bytes). Blender (`blender`) is not installed on this workstation (`MISSING`); honest disclosure and round-trip `GLTFLoader` verification are documented in [`docs/ZOPA_3D_MODEL_REPORT.md`](file:///E:/Zopalish_ULTRA/docs/ZOPA_3D_MODEL_REPORT.md).
- Replaced all previous primitive cone/ellipsoid fish and primitive cube book/rock props in [`ZopaAquariumWorld.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaAquariumWorld.tsx) with **`GLTFLoader` + `SkeletonUtils.clone` + `THREE.AnimationMixer`** instances of `28` CC0 1.0 Quaternius `.glb` models (`Clownfish`, `BlueTang`, `ButterflyFish`, `YellowTang`, `MandarinFish`, `MoorishIdol`, `RoyalGramma`, `Puffer`, `CoralGrouper`, `Manta_ray`, `Bookshelf`, `Book_Open`, `Book2`, `Book3`, `Chest_gold`, `Rock_1..3`, `Plant_1..3`, `Crystal1..3`, `Crown`, `Star`, `Potion1_Filled`).

---

## 2. 360° Camera Presets, Skeletal Motion & Multi-Clip Dolphin Bioacoustics

- **Explicit Camera Angle Presets & Orbit Controls:** Added 4 explicit camera preset buttons (`data-zopa-camera="front|side|rear|three-quarter"`) with smooth damped interpolation alongside `OrbitControls` drag, `data-zopa-action="rotate-360"`, and `data-zopa-action="reset-camera"`.
- **9-Bone Skeletal Swimming & Facial Expressions:** Continuous sinusoidal spine/peduncle/fluke wave propagation, banking 3D depth turns, blinking 3D eyelids, gaze-tracking pupils, happy crescent squints, open-mouth smile/speaking animation, and `23` expressions.
- **3D Wardrobe Miniature WebGL Previews:** [`ZopaRoomPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ZopaRoomPage.tsx) renders all 10 wardrobe items (`none` + 9 multi-part 3D accessories) via a shared offscreen Three.js `WebGLRenderer` onto `<canvas data-zopa-thumb="3d-webgl">` elements.
- **Contextual Multi-Clip Dolphin Bioacoustics:** Consumes `/api/media/dolphin-sounds` cleanly across petting, bubble play, celebration, greeting, and the manual `Tiếng cá heo thật` button with cooldown and `soundEnabled` volume/mute guards (never synthetic oscillator dolphin whistles).
- **Resource & Lifecycle Hygiene:** `preserveDrawingBuffer: true` for live 5s `captureStream(30)` WebM export, offscreen `IntersectionObserver` + `document.hidden` RAF pause, `reducedMotion` freeze support, and full `.dispose()` cleanup across geometries, materials, textures, and `AnimationMixer` instances.
