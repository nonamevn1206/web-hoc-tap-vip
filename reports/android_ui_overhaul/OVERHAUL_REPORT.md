# ZOPALISH V25.1 / V25.2 — LIQUID GLASS, ZOPAUPDATE OTA & ANDROID MOBILE-FIRST OVERHAUL REPORT

- **Release Tag:** `ZOPALISH-V25.2-20261207` (`build_id: "ZOPALISH-V25.2-20261207-liquid-ota-mobile"`)
- **Android Wrapper Target:** `v2.4.0` (`versionCode = 6`, `applicationId = com.omnienglish.app`)
- **Service Worker Cache:** `zopalish-root-v25-2`
- **OWNER_ACCEPTED:** `0`
- **ANDROID_PHYSICAL_DEVICE:** `NOT_TESTED`
- **OAUTH_E08:** `BLOCKED` (Render Google OAuth Cloud Console env vars)

## 1. Source-First Liquid Glass Optics & Gestures (`V25.1`)

- **Audited References (`docs/v24_reports/ZOPAGLASS_RENDERER_BENCHMARK.json`):**
  - Adopted localized Inigo Quilez signed-distance rounded box (`sdRoundedBox`) + Ken Perlin `smootherstep` displacement PNG + 3-channel RGB `feDisplacementMap` chromatic dispersion (`kucukkanat/liquid-glass` MIT pattern) in `frontend_next/src/components/glass/zopaGlassOptics.ts`.
  - Rejected full-screen WebGL2 / vgpu renderers (`Glass-HQ`, `StarKnightt`) on Android WebView to preserve battery & WebGL context headroom alongside Three.js / Phaser.
  - Native `ZopaUpdateManager.kt` references `Cap-go/capacitor-updater` (MPL-2.0) lifecycle and pairs with Apple-style HIG refraction (`0xysh`, `shayann07`).
- **16-Primitive ZopaGlass Library:** `GlassSurface`, `GlassLens`, `GlassScrollEdge`, `GlassNavigation`, `GlassToolbar`, `GlassSearch`, `GlassButton`, `GlassTransition`, `GlassTabBar`, `GlassSegmentedControl`, `GlassSlider`, `GlassSwitch`, `GlassBottomSheet`, `GlassContextMenu`, `GlassPopover`, `GlassMiniPlayer` (`frontend_next/src/components/glass/`).
- **Verified Chrome CDP Optics & Motion (`docs/v24_reports/LIQUID_GLASS_MOTION_PARITY.json`):**
  - `svgDisplacementFilters`: `3` active SVG `<feDisplacementMap>` pipelines on `#home`.
  - `liquidSurfaces`: `3` active Liquid Glass surfaces.
  - `frame_timing` (39 rAF frames during scroll): `avg_frame_ms = 6.94 ms`, `p95_frame_ms = 7.1 ms`, `estimated_fps = 144.1 FPS`.
  - Interactive pointer-capture `GlassTabBar` drag gesture (`60.8px -> 204.0px`) navigated `#home -> #ielts` immediately upon release without requiring a second click (`docs/v24_reports/ANDROID_GESTURE_E2E.json`).

## 2. Mobile-First Android UI/UX Overhaul

- **P0 IELTS / TOEIC / Aptis / Cambridge Exam Player (`ReadingWritingRoom.tsx`, `ListeningRoom.tsx`, `ExamQuestionNavigatorSheet.tsx`, `ExamAcademyPage.tsx`):**
  - Replaced stacked cramped mobile split with two-tab `GlassSegmentedControl` (`Bài đọc` | `Câu hỏi`) dedicating `624px` vertical viewport (`scrollHeight: 3525px`) on `393x851`, preserving independent `scrollTop` (`180 -> 180` across tab toggles).
  - Replaced desktop question button wall with compact 1-row bottom navigator (`Câu 1/40 · 0 làm`, `←`, `→`, `Nộp bài`) opening draggable auto-column `GlassBottomSheet` (`Bảng câu hỏi`).
  - Added mobile vertical exam cards (`< md`) on `ExamAcademyPage.tsx` eliminating horizontal table scrolling; preserved `0` `backdrop-filter: blur(...)` inside `#exams <main>`.
- **Navigation, Media, Stories & Home (`Layout.tsx`, `NowPlayingBar.tsx`, `StoryLibraryPage.tsx`, `HomePage.tsx`):**
  - Floating compact top `GlassNavigation`, `GlassScrollEdge`, pointer-draggable `GlassTabBar` + circular `GlassSearch`, and draggable `GlassBottomSheet` mobile menu.
  - `StoryLibraryPage` shelf & category chips converted to single-row horizontal scroll strips (`shelf: 5 buttons, 1 row`; `categories: 22 buttons, 1 row`; `0px` horizontal overflow) with CEFR/Sort controls inside `GlassBottomSheet`.
  - `HomePage` tightened hero above the fold (`home-continue-learning-btn` visible immediately on `393x851`) with official Zopa 2D cutout `/assets/brand/zopa-official-cutout.png`.

## 3. Responsive Matrix & Evidence (`docs/v24_reports/MOBILE_LAYOUT_REGRESSION.json`)

- **12 Viewports (`30` route checks):** `320x640`, `360x800`, `375x812`, `393x851`, `412x915`, `430x932`, `480x854`, `600x960`, `768x1024`, `1024x1366`, `1440x900`, plus landscape `844x390` — `0` overflow violations (`<= 1px`), `0` console errors, `0` HTTP 5xx, all `header` buttons `>= 44x44` on mobile.
- **Font Accessibility (`393x851`):** `100%`, `125%`, `150%`, `200%` font scales — `0px` horizontal overflow across all 4 scales.
- **Frontend Bundle Budget (`scripts/check_frontend_budget.py`):** `initial_js_gzip_bytes = 154,370 B <= 256,000 B` (`0` heavy `three`/`phaser`/`ocr` chunks on `#home`).
- **Captured Visual Screenshots (`reports/android_ui_overhaul/screenshots/` & `docs/v24_reports/LIQUID_GLASS_VISUAL_COMPARISON/`):**
  - `mobile_home_light.png`, `mobile_home_dark.png`, `mobile_landscape_844x390.png`
  - `mobile_stories_shelf.png`, `mobile_stories_filter_sheet.png`
  - `mobile_exam_passage.png`, `mobile_exam_qnav_sheet.png`, `mobile_settings_ota.png`
- **Gesture Recording Manifest (`docs/v24_reports/ANDROID_REAL_GESTURE_VIDEO/MANIFEST.json`):** `258` frames, `188,818 B`, `sha256: 52f9d8bf6b6eec671d8ad3c419ffd46fce9fc14976de0bffbee6a5ed96a5ef2f` (stored outside git under Antigravity artifacts).

## 4. ZopaUpdate Self-Hosted Automatic OTA (`V25.2`)

- **Backend (`backend/zopa_ota_routes.py`):** `/api/v25/ota/manifest`, `/bundle-info` (delta SHA-256 skip), `/verify-manifest` (server-side HMAC-SHA256), `/telemetry`.
- **Web + Service Worker (`frontend_next/src/lib/zopaUpdate.ts`, `public/sw.js`, `ProfileSettingsPage.tsx`, `App.tsx`):** Automatic background check, busy-flow pause (`zopa:ota-busy` during active exams/media), non-intrusive reload toast, full Settings OTA status card (`Native app version`, `Web bundle version`, `Production version`, `Update status`, `Update channel`, `Automatic update`, `Wi-Fi-only large updates`).
- **Android Native Shell (`ZopaUpdateManager.kt`, `MainActivity.kt`, `build.gradle.kts`):** Resumable HTTP Range downloader, strict `https://zopalish.id.vn` origin pinning, `.dex`/`.apk`/`.so` rejection, per-file SHA-256 + atomic bundle swap, `shouldInterceptRequest` asset serving, 10-second boot health watchdog + `onRenderProcessGone` automatic rollback to `last_known_good`.
- **OTA Test Suite (`scripts/test_v25_2_ota.py` -> `docs/v24_reports/OTA_UPDATE_E2E.json`):** `12/12 PASSED`.
