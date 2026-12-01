---
name: aaa-game-studio-architect
description: Architect Unreal Engine 5 and Godot 4 games with custom shaders, deterministic physics, authentic Vietnamese world-building, and locked 60+ FPS performance on 4GB VRAM hardware stored on drive E:/.
---

# AAA Game Studio Architect

Engineer atmospheric, responsive games in Unreal Engine 5 (C++20) and Godot 4 (GDScript/C++/component architecture) that maintain a **locked 60+ FPS (`<= 16.6 ms` frame budget)** on **4 GB VRAM GPUs**, with all heavy workspaces and asset pipelines anchored on drive `E:/`.

## 1. Drive E:/ Storage & Token-Safe Repo Hygiene

### Zero C:/ Bloat Discipline
- Anchor engine installations, Derived Data Cache (DDC), shader caches, raw `.blend`/`.fbx`/`.wav`/`.exr` assets, and packaged builds strictly on `E:/`.
- Standardize directory layout: `E:/Games/<Project>/`, `E:/UE5_DDC/`, `E:/GodotProjects/`, and `E:/ArtSource/`.
- Keep `C:/` free for OS stability, compiler toolchains, and fast IDE responsiveness.
- Separate raw art source files (`ArtSource/`) from engine-imported runtime assets so packaged builds stay lean and reproducible.

### Mandatory Ignore Shields
- Block heavy binary artifacts and caches in `.gitignore`, `.antigravityignore`, and `.geminiignore`:
  - Unreal Engine: `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, `Build/`, `*.pak`, `*.uasset`, `*.umap`.
  - Godot 4: `.godot/`, `.import/`, `builds/`, `export_presets.cfg` secrets.
  - Raw Media: `*.blend`, `*.fbx`, `*.glb`, `*.wav`, `*.mp3`, `*.png`, `*.tga`, `*.exr`, `*.psd`.
- Keep clean text source (`Source/`, `scripts/`, `shaders/`, `Config/`, `.tscn` / `.tres` when modular) concise for fast review.

## 2. 4 GB VRAM & Locked 60+ FPS Rendering Budget

### Memory & Texture Streaming Discipline
- Keep total active VRAM working set `<= 3.4 GB`, preserving at least `600 MB` OS/driver headroom on 4 GB cards.
- Cap texture streaming pool to `1200–1800 MB` (`r.Streaming.PoolSize=1500` in UE5) and enforce mipmap streaming on all environment surfaces.
- Use BC7 (albedo/color), BC5 (normal maps), BC4 (grayscale masks) on desktop or ASTC on mobile; never ship uncompressed RGBA8 hero textures in runtime builds.
- Pack **ORM maps** (`R = Ambient Occlusion`, `G = Roughness`, `B = Metallic`) into one 3-channel texture to cut sampler lookups and VRAM footprint by 66%.
- Disable expensive hardware raytracing and heavy Lumen GI on 4 GB presets; favor baked static lightmaps, reflection probes, and cheap directional + sky fill lighting.

### Draw Calls, Culling & LOD Pipeline
- Maintain `< 1,200` draw calls and `< 1.5M` rendered triangles per frame at 1080p medium-high presets.
- Enforce `LOD0 -> LOD1 -> LOD2 -> LOD3/Cull` chains on every prop and character, plus HLOD merging for distant silhouettes.
- Use hardware instancing (`HISM` in UE5 / `MultiMeshInstance3D` in Godot 4) for bamboo groves, roof tiles, grass tufts, stone pavers, and lanterns.
- Enable frustum culling, occlusion culling, and distance fade-out on small clutter props (`< 25m`).
- Minimize translucent overdraw by replacing large alpha-blended foliage cards with alpha-tested (`MASKED`) materials and tight silhouette geometry.

### Custom HLSL / GLSL (GDShader) Playbook
- Keep fragment/pixel shaders branch-light: avoid dynamic loops and dependent texture reads on hot surfaces.
- Use vertex colors + world-space triplanar noise to blend moss, soot, and monsoon rain wetness across modular walls without authoring unique textures per building.
- Implement high-impact, low-cost atmospheric effects:
  - Fresnel rim lighting (`pow(1.0 - max(dot(N, V), 0.0), rim_power)`) for character and prop readability in dim alleys.
  - Scrolling dual-normal puddle ripples and dynamic roughness modulation during rain transitions.
  - Cheap vertex wind sway (`sin(TIME * speed + world_pos.x * 0.5)`) weighted by vertex color alpha for banners, foliage, and hanging lanterns.
  - Screen-space or depth-based height fog gradients instead of expensive raymarched volumetric clouds.

## 3. Deterministic Antigravity Physics & Gameplay Systems

### Fixed-Timestep Simulation & Visual Interpolation
- Step gameplay physics, antigravity impulse volumes, and collision sweeps on a deterministic fixed tick (`60 Hz` or `120 Hz`, `_physics_process` / `AsyncPhysicsTick`).
- Interpolate visual meshes between previous and current physics transforms so motion remains silky on 60 Hz, 120 Hz, and 144 Hz displays.
- Decouple simulation state from render nodes so gravity fields, projectile arcs, and damage math can be tested headlessly.

### Allocation-Free Hot Paths & Component Architecture
- Pre-allocate object pools for projectiles, shattered debris, hit sparks, decals, and spatial audio emitters—never spawn/free hundreds of objects per second in combat.
- Partition broadphase queries using spatial grids, physics collision bitmasks, or BVH triggers (`O(1)`–`O(k)` per check).
- **UE5 C++ Rules:**
  - Maintain `UPROPERTY()` GC safety and use `TWeakObjectPtr` for non-owning actor references.
  - Stream heavy assets asynchronously via `FStreamableManager::RequestAsyncLoad`.
  - Instrument hot loops with `DECLARE_CYCLE_STAT` and avoid `GetAllActorsOfClass` during gameplay ticks.
- **Godot 4 Rules:**
  - Favor composition (`HealthComponent`, `AntigravityFieldComponent`, `HitboxComponent`) over deep inheritance trees.
  - Statically type every variable and function signature (`var velocity: Vector3`, `func apply_lift(dt: float) -> void`).
  - Cache child references once via `@onready` and connect signals cleanly without per-frame `get_node()` lookups.

### Responsive Controls & Tactile Game Feel ("Juice")
- Implement input buffering (`100–140 ms`) and ledge coyote time (`100 ms`) on movement, dashes, and parries.
- Layer subtle hitstop (`35–60 ms`), trauma-decayed camera shake, speed-reactive FOV shifts, and velocity-scaled spatial foley.

## 4. Authentic Vietnamese Historical & Rural World-Building

### Modular Architectural Kits & Material Palette
- Author snap-grid modular kits (`2m` / `4m` units) that recombine cleanly across villages, citadels, and mountain shrines:
  - *Ngói âm dương* (yin-yang clay roof tiles) with chipped-edge LODs.
  - Weathered yellow-ochre and ivory lime-plaster walls with damp monsoon base staining.
  - Carved *gỗ lim* (ironwood) pillars, mossy stone temple steps, and woven bamboo bridges.
- Anchor color harmony in lacquerware crimson (`#9E1B1E`), aged bronze, moss jade, and warm paper-lantern amber (`#F59E0B`) contrasting misty monsoon slate-greens.

### Atmosphere & Diegetic Storytelling
- Combine height-based exponential fog, GPU firefly/rain-splash particles, and distant karst mountain silhouettes for dramatic depth without polygon bloat.
- Convey gameplay state diegetically (flickering altar lanterns, wind-chime audio tension, wet stone footprints) instead of cluttering the HUD.

## 5. Mandatory Profiling & Build Verification

1. **Frame-Time & VRAM Gate:**
   - Profile every playable milestone with UE5 (`stat unit`, `stat gpu`, `stat memory`, `r.DumpGPU`) or Godot 4 Profiler / Visual Profiler.
   - Verify hard targets: `Frame <= 16.6 ms`, `CPU/Game <= 8 ms`, `GPU <= 14 ms`, `VRAM <= 3.5 GB`, and zero shader-compilation hitching.
2. **Compile & Scene Smoke Verification:**
   - Compile C++ targets cleanly with zero ignored warnings (`-Wall -Wextra` / UnrealBuildTool clean pass).
   - Verify physics invariants, object pools, and scene loading headlessly before sign-off.

## 6. Reference Shader & Physics Tick Pattern

```glsl
// Godot 4 GDShader: cheap Fresnel rim + wind sway for 4GB VRAM budgets
shader_type spatial;
uniform vec4 rim_color : source_color = vec4(0.96, 0.62, 0.04, 1.0);
uniform float rim_power : hint_range(1.0, 6.0) = 3.0;
void vertex() {
    float sway = sin(TIME * 2.2 + VERTEX.x * 0.7 + VERTEX.z * 0.5) * 0.04;
    VERTEX.x += sway * COLOR.r;
}
void fragment() {
    float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
    EMISSION += rim_color.rgb * fresnel * 0.65;
}
```

### Vietnamese Environment Asset Checklist
- [ ] Roof tiles, walls, pillars, and foliage packed into modular `2m / 4m` prefabs.
- [ ] All hero/environment textures compressed (`BC7`/`BC5`/`BC4`) with ORM channel packing.
- [ ] Dynamic actors and foliage use `HISM` / `MultiMeshInstance3D` instancing.
- [ ] Fixed physics tick (`60 Hz` / `120 Hz`) decoupled from visual frame interpolation.
- [ ] Frame budget verified on 4 GB VRAM preset (`<= 16.6 ms`, `< 1,200` draw calls).
