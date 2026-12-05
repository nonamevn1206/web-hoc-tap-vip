# ZOPALISH — True Real-Time Three.js WebGL 3D Zopa Model & CC0 GLB World Report

- **Updated Date (UTC):** `2026-12-05`
- **Primary Architecture:** Real-Time Three.js (`three` r187) High-Density Catmull-Rom `THREE.SkinnedMesh` + 9-Bone `THREE.Skeleton` + 3 Morph Targets + CC0 Quaternius `.glb` Ecosystem (`GLTFLoader` + `THREE.AnimationMixer`)
- **Core Files:**
  - Procedural Pixar-Style Sculpt, Morph Targets & 9-Bone Rig: [zopa3dModel.ts](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/zopa3dModel.ts)
  - Shared Interactive 3D Character Rig: [ZopaDolphinRig.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaDolphinRig.tsx)
  - Living 3D Sanctuary & GLTF World: [ZopaAquariumWorld.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaAquariumWorld.tsx)
  - 60/40 Companion Room & 3D Wardrobe Thumbnails: [ZopaRoomPage.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ZopaRoomPage.tsx)
  - GLB Binary Exporter: [export_zopa_glb.mjs](file:///E:/Zopalish_ULTRA/scripts/export_zopa_glb.mjs)
  - CC0 Asset Acquisition & Validation Script: [acquire_cc0_3d_assets.py](file:///E:/Zopalish_ULTRA/scripts/acquire_cc0_3d_assets.py)
  - CC0 License & SHA-256 Manifest: [ZOPA_ASSET_LICENSE_MANIFEST.json](file:///E:/Zopalish_ULTRA/docs/ZOPA_ASSET_LICENSE_MANIFEST.json)

---

## 1. Honest Blender Disclosure & Zopa Rig Specifications

- **Blender Availability Disclosure:** Blender (`blender` CLI / GUI) is **not installed** on this workstation (`blender=MISSING`). Rather than shipping flat 2D sprites or disconnected primitive blocks, Zopa is sculpted directly in Three.js (`three` r187) using `THREE.CatmullRomCurve3` surface profiles (`64` longitudinal × `44` radial rings plus organic flared dorsal/pectoral/fluke surfaces) into a continuous `THREE.SkinnedMesh` and exported via `GLTFExporter` into a verified binary `.glb` (`glTF` v2 header).
- **Verified Rigged Character `.glb` Artifacts:**
  - [`frontend_next/public/assets/zopa/models/zopa_dolphin_rigged.glb`](file:///E:/Zopalish_ULTRA/frontend_next/public/assets/zopa/models/zopa_dolphin_rigged.glb) — `1,363,404` bytes (`SHA-256: 3f4b0177db028ce7efaaaef2ef18081bf18a9d3f984d5485b5e0576fc1a9cab5`)
  - [`web_portal/assets/zopa/models/zopa_dolphin_rigged.glb`](file:///E:/Zopalish_ULTRA/web_portal/assets/zopa/models/zopa_dolphin_rigged.glb) — `1,363,404` bytes (byte-identical parity verified)
- **Geometry, Skeleton, Morphs & Materials:**
  - **Main Skinned Body & Attached Fins:** `8,620` triangles across the continuous Catmull-Rom `SkinnedMesh` (`97` total meshes across body, eyes, catchlights, eyelids, blush cheeks, mouth cavity/tongue, and 9 multi-part bone-attached accessories).
  - **9-Bone Skeletal Rig (`BONE_INDEX`):** `root`, `spine1`, `headBone`, `spine2`, `peduncle`, `tailFluke`, `flipperL`, `flipperR`, `dorsal`.
  - **3 Morph Targets (`morphAttributes.position`):** Cheek puff & smile lift, lower-jaw happy drop, and curious brow lift blended smoothly across all `23` Zopa expressions (`idle`, `swimming`, `greeting`, `floating`, `blinking`, `looking_around`, `following_cursor`, `happy`, `excited`, `curious`, `thinking`, `confused`, `sleeping`, `waking_up`, `reading`, `listening`, `speaking`, `celebrating`, `encouraging`, `dancing`, `playing`, `discovering`, `leveling_up`, plus extended rig poses `sleepy`, `petted`, `waving`, `proud`, `shy`).
  - **Surface Materiality:** Smooth vertex-colored cerulean-to-aqua dorsal gradient feathered into a creamy pearl-white belly and warm coral cheek blush, paired in the browser with procedural `512×512` micro-roughness & micro-bump `CanvasTexture` maps on `MeshPhysicalMaterial` (`clearcoat: 0.72`, `sheen: 0.35`, `iridescence: 0.12`).
  - **Articulated Pixar-Style Face:** Glossy dark sapphire eyes with twin white specular catchlights, curved 3D upper/lower eyelids for blinking & happy crescent squint, gaze-tracking pupils, curved smile arch, and sculpted open-mouth cavity with pink tongue.
  - **9 Multi-Part Bone-Attached 3D Accessories (+ `none` & `bookProp`):** `aurora_headphones` (purple/indigo band, translucent visor, `Z` badges & star charms), `reading_glasses`, `diving_goggles`, `explorer_hat` (with compass badge), `aurora_scarf` (Catmull-Rom draped tubes + pearl clasp), `pearl_shell` (7-rib fluted scallop fan + pearl), `scholar_ribbon` (`scholar_bow`), `star_wand` (`starfish_wand` with smiling 3D star), `pearl_crown`, and `bookProp`.
  - **Real 3D Wardrobe Previews:** `ZopaRoomPage.tsx` renders miniature WebGL `<canvas data-zopa-thumb="3d-webgl">` previews using a single shared offscreen `THREE.WebGLRenderer` directly from `buildDetailedAccessoryMesh` / `createZopaDolphinRig3D` (zero emoji/SVG placeholders).

---

## 2. Acquired CC0 1.0 Quaternius `.glb` World Assets (`28` Models, `2,027,972` Bytes)

Downloaded and validated (`glTF` v2 header, `> 1 KB`, SHA-256 verified, mirrored identically into `frontend_next/public/assets/zopa/glb/` and `web_portal/assets/zopa/glb/`):
- **Animated Fish & Marine Life (`10` active + `1` reference):** `Clownfish.glb`, `BlueTang.glb`, `ButterflyFish.glb`, `YellowTang.glb`, `MandarinFish.glb`, `MoorishIdol.glb`, `RoyalGramma.glb`, `Puffer.glb`, `CoralGrouper.glb`, `Manta_ray.glb`, plus `Dolphin.glb` (reference inspection).
- **Underwater Library & Treasure (`7`):** `Bookshelf.glb`, `Book_Open.glb`, `Book2.glb`, `Book3.glb`, `Chest_gold.glb`, `Crown.glb`, `Potion1_Filled.glb`.
- **Terrain, Flora & Crystals (`10`):** `Rock_1.glb`, `Rock_2.glb`, `Rock_3.glb`, `Plant_1.glb`, `Plant_2.glb`, `Plant_3.glb`, `Crystal1.glb`, `Crystal2.glb`, `Crystal3.glb`, `Star.glb`.

---

## 3. Verification Status

- `E:\OmniEnglish_AI\.venv\Scripts\python.exe E:\Zopalish_ULTRA\scripts\acquire_cc0_3d_assets.py` -> **PASS** (`28` CC0 GLBs, `2,027,972` bytes).
- `node E:\Zopalish_ULTRA\scripts\export_zopa_glb.mjs` -> **PASS** (`1,363,404` bytes, `8,620` triangles, `97` meshes, `9` bones, `3` morph targets verified via `GLTFLoader` round-trip).
- `cd E:\Zopalish_ULTRA\frontend_next && npx tsc --noEmit` -> **PASS** (`exit 0`).
