# ZOLA Studio Kit — Execution Status

- **Character:** ZOLA — Saola (*Pseudoryx nghetinhensis*), Concept A Forest Scholar
- **3D GLB Status:** **SHIPPED & VERIFIED IN WEBGL** — `frontend_next/public/assets/zola/zola_saola_3d.glb` (`798,924 bytes`, `19,830` vertices, `33` articulated rig nodes) generated via `scripts/build_zola_3d_glb.py` and visually verified across all 4 Three.js camera angles (`Góc 3/4`, `Chính diện`, `Nghiêng`, `Phía sau`) + `Dance`.
- **Web Default Integration:** Live on `/`, `/#companion` (`ZopaMascot3D.tsx` + `ZopaRoomPage.tsx`), navbar/PWA icons (`favicon`, `icon-192`, `icon-512`), and Android launcher mipmaps (`mipmap-mdpi..xxxhdpi`) + synced `zopa_bundle` (`146` files, `6.86 MB`).
- **Build & Budget:** `PASS` (`npx tsc --noEmit`, `vite build`, `check_frontend_budget.py` initial JS gzip `158,419 B <= 256,000 B`).
- **Android Runtime Hardware Verification:** `NOT_TESTED` (No physical Android device or emulator connected on host; APK compiled on CI via `.github/workflows/ci.yml`).
