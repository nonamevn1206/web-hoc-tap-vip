# ZOLA Saola 3D GLB Asset Report

- **Output GLB:** `art/zola-studio/exports/3d/zola_saola_3d.glb` & `frontend_next/public/assets/zola/zola_saola_3d.glb`
- **Format:** glTF 2.0 binary (`.glb`)
- **Size:** `798,924` bytes (`~780 KiB`)
- **Geometry & Rig Hierarchy:** `19,830` vertices, `33` hierarchical articulated nodes (`Root -> BodyGroup -> TorsoSkin, NeckGroup -> HeadGroup (NoseN, MouthN, JawGroup, EyeL, EyeR, EyelidL, EyelidR, EarL, EarR, HornL, HornR), ScarfGroup (ScarfBodyN, GoldLeafClasp, ScarfTail), TailGroup, LegFL, LegFR, LegBL, LegBR` + toggleable `BeachBall`, `BookProp`).
- **Generator:** `scripts/build_zola_3d_glb.py` (original pure-Python spline-lofted anatomical glTF 2.0 sculptor matching Concept A Forest Scholar).
- **Neural Space Attempt:** Tested `TencentARC/InstantMesh` (`zola_saola_3d_raw.glb`, `828,296 bytes`, vertex-colored single mesh) — visual WebGL inspection showed washed-out coat color and 0 rig bones, so replaced runtime asset with articulated 33-node `zola_saola_3d.glb`.
- **WebGL Verification (`art/zola-studio/qa/zola_3d_qa.json`):** Verified on Three.js WebGL `<canvas data-zopa-mascot-canvas="zola_saola_glb_3d">` across all 4 angles (`zola_3d_3q.png`, `zola_3d_front.png`, `zola_3d_side.png`, `zola_3d_back.png`) + `Dance` animation (`zola_3d_dance.png`), HTTP `200`, `0` console/page errors.
- **Note on `.blend`:** Blender is not installed on this Windows host, so `.blend` source is unavailable while the runtime `.glb` binary is generated deterministically from `scripts/build_zola_3d_glb.py`.
