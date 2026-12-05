# Zopalish — Animation & Visual Shell Verification Report

- **Date:** `2026-12-05`
- **Scope:**
  - [Layout.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/Layout.tsx)
  - [HomePage.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/HomePage.tsx)
  - [index.css](file:///E:/Zopalish_ULTRA/frontend_next/src/index.css)
  - [motion.ts](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/motion.ts)
  - [AuroraBackground.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/AuroraBackground.tsx)

---

## 1. Visual Material & Soft Aurora Glass Token System (`src/index.css`)

Both **Soft Aurora Light** and **Dark Midnight Obsidian** preserve crisp reading contrast while framing the workspace with layered elevation and translucent glass surfaces:

| Surface / Token | Light Mode (`:root`) | Dark Mode (`.dark`) | Usage |
| :--- | :--- | :--- | :--- |
| Primary Canvas (`--zopa-bg`) | `#F5F7FC` (Pearl) | `#0F172A` (Obsidian) | Viewport backdrop |
| Aurora Palette Accents | `#DFDAFA`, `#C9E3FA`, `#CDEDE0`, `#F5DCE8` | `#202C49`, `#162038`, `#122830`, `#271C3A` | Ambient Aurora gradients (`AuroraBackground.tsx`) |
| Primary Ink (`--zopa-text`) | `#202C49` | `#F1F5F9` | High-contrast body & heading ink |
| Glass Sidebar (`.aurora-glass-sidebar`) | `rgba(255,255,255,0.68)` + `blur(20px)` | `rgba(22,32,56,0.72)` + `blur(20px)` | Desktop collapsible left sidebar (`256px` / `76px`) |
| Floating Top Pill (`.aurora-glass-pill`) | `rgba(255,255,255,0.76)` + `blur(20px)` | `rgba(22,32,56,0.80)` + `blur(20px)` | Compact top bar, mobile dock, distraction-free restore pill |
| Popovers & Flyouts (`.aurora-glass-popover`) | `rgba(255,255,255,0.92)` + `blur(24px)` | `rgba(22,32,56,0.94)` + `blur(24px)` | Compact sidebar flyouts, Notifications, Age switcher, Mobile sheet |
| Paper Reading Surface (`.surface-paper`) | `#FFFFFF` (`backdrop-filter: none`) | `#182238` (`backdrop-filter: none`) | Passages, exam prompts, and quest rows |

Fallbacks for browsers without `backdrop-filter` (`@supports not (...)`) and `html[data-strict-exam='true']` force solid opaque surfaces (`--surface-paper`) with zero glass blur.

---

## 2. Shell Transitions & Workspace Ergonomics (`Layout.tsx`)

### 2.1 Desktop Collapsible Left Sidebar (`lg+` >= 1024px)
- **Width Transition:** Smooth `transition-[width] duration-200 ease-out` between Expanded (`256px`) and Compact Icon-Only (`76px`), persisted in `localStorage` (`zopa_sidebar_collapsed_v1`).
- **9 Vietnamese Learner Groups:**
  1. `Trang chủ` (`home`)
  2. `Lộ trình học tập` (`preschool`, `k12`, `writing?tab=esp`, `roadmap`)
  3. `Học viện tiếng Anh` (`vocab_grammar?tab=dict`, `pronunciation`, `vocab_grammar?tab=grammar`, `writing?tab=academy`)
  4. `Phòng luyện tập` (`vocab_grammar?tab=srs`, `video?mode=dictation`, `video?mode=shadowing`)
  5. `Thư viện` (`stories`, `music`, `video?mode=watch`, `podcasts`)
  6. `Trung tâm khảo thí` (`ielts`, `toeic`, `aptis`, `cambridge`)
  7. `Thế giới trò chơi` (`games`, `arena`)
  8. `AI Tutor` (`ai_tutor`, `companion`)
  9. `Không gian cá nhân` (`settings`, `notebook`, `achievements`)
  - Plus `Quản trị hệ thống` (`admin`) rendered **only** when `isAdmin === true`.
- **Compact Mode Flyout:** Hovering or clicking a compact icon group displays a floating `.aurora-glass-popover` menu to the right (`left-full ml-2.5`) with full Vietnamese labels and descriptions.
- **Distraction-Free Mode (`zopa_distraction_free_v1`):** Toggled via top bar button, sidebar footer button, or `Ctrl+\` / `Cmd+\`. Hides the left sidebar while exposing a compact floating restore pill (`Hiện thanh bên · Ctrl+\`).
- **Strict Exam Mode (`data-strict-exam='true'`):** Automatically hides the sidebar, top bar, mobile dock, and distraction-free pill.

### 2.2 Compact Non-Duplicated Top Bar
- Zero duplication of sidebar navigation links.
- Contains only: Sidebar collapse/restore toggle (`lg+`), Mobile drawer trigger (`< lg`), Contextual Back + `Group › Current Page` breadcrumb (with `#aptis` accurately resolved to `Aptis ESOL`), Global Search (`Ctrl+K` / `Cmd+K`), Distraction-Free toggle, interactive Notifications popover (derived from `/api/dashboard` SRS due count, daily quests, roadmap resume, and streak), Reduced Motion toggle, UK/US Accent toggle, Light/Dark Theme toggle, Age-Profile quick switcher, and User Profile button.

---

## 3. CSS & Framer Motion Primitives (`src/lib/motion.ts` & `src/pages/HomePage.tsx`)

- **Motion Tokens (`ZOPA_MOTION_TOKENS`):**
  - `micro: 0.16s`, `nav: 0.24s`, `reveal: 0.44s`, `celebrate: 0.6s`
  - Easing: `outQuart: [0.22, 1, 0.36, 1]`, `inOut: [0.4, 0, 0.2, 1]`
  - Springs: `tab` (`stiffness: 460, damping: 36, mass: 0.8`), `lift` (`stiffness: 360, damping: 28`)
- **HomePage Motion Components:**
  - `WordStagger` on main heading (safe static fallback on reduced motion)
  - `MaskReveal` on Continue Learning title
  - `HighlightSweep` on greeting pill
  - `AnimatedTabUnderline` (`layoutId="home-age-tab-pill"`) on Age Profile selector
  - `ScrollRevealBlock` with `IntersectionObserver` once + 450ms safety fallback
  - `HoverLift` (`translateY(-3px)`, gated by `@media (hover: hover)` and `:focus-within`)
  - `AccordionContent` on sequential learning path chapters
  - `AnimatedSkillRing` + `CountUpNumber` using real `/api/dashboard` telemetry only
  - `RouteTransitionWrapper` on page transitions and `ReadingScrollBar` under the top bar

---

## 4. Reduced Motion Contract

The reduced-motion contract is enforced across **3 synchronized layers**:

1. **Preference State (`Layout.tsx`):**
   - `getStoredReducedMotion()` reads `zopa_next_reduced_motion` (`false` default).
   - `osPrefersReduced` subscribes to `window.matchMedia('(prefers-reduced-motion: reduce)')`.
   - `effectiveReducedMotion = reducedMotion || osPrefersReduced`.
   - Syncs `<html class="zopa-reduced-motion" data-reduced-motion="true|false" data-motion-mode="reduced|full">`.
2. **Framer Motion (`<MotionConfig>` + `usePrefersReducedMotion`):**
   - `Layout.tsx` wraps the entire shell in `<MotionConfig reducedMotion={effectiveReducedMotion ? 'always' : 'user'}>`.
   - Every primitive in `src/lib/motion.ts` checks `usePrefersReducedMotion()` and renders static non-animated DOM nodes when `true`.
   - `Layout.tsx` disables the sidebar `transition-[width]` class when `effectiveReducedMotion` is `true`.
3. **CSS Global Override (`src/index.css`):**
   - Both `html.zopa-reduced-motion *` and `@media (prefers-reduced-motion: reduce)` enforce `animation-duration: 0.01ms !important`, `animation-iteration-count: 1 !important`, `transition-duration: 0.01ms !important`, and `scroll-behavior: auto !important`.

---

## 5. Static Build & Live Chromium Multi-Viewport / Multi-Frame Verification

- **TypeScript & Vite Build (`npm run build` in `E:\Zopalish_ULTRA\frontend_next`):** Passed after final edits (`1,968` modules, `exit code 0`, synced to `web_portal/next/`).
- **Live Browser Evidence (`d6bb6673` verified by `BROWSER_HOST_FACTS`, `0` console/page errors across `http://127.0.0.1:8090`, `http://localhost:8090`, `http://127.0.0.1:8089/next/`):**
  - **Collapsible Desktop Left Sidebar + Compact Top Bar:**
    - `1024x768`: `sidebarBox={x:0,y:0,w:256,h:768}`, `headerBox={x:256,y:0,w:752.8,h:73}`, `headerButtonOverlaps=0`, `fitsViewportWidth=true`.
    - `1440x900`: `sidebarBox={x:0,y:0,w:256,h:900}`, `headerBox={x:256,y:0,w:1168.8,h:73}`, `headerButtonOverlaps=0`, `fitsViewportWidth=true`.
    - `1920x1080`: `sidebarBox={x:0,y:0,w:256,h:1080}`, `headerBox={x:256,y:0,w:1648.8,h:73}`, `headerButtonOverlaps=0`, `fitsViewportWidth=true`.
    - Collapse/reload persistence verified: `256px` -> `76px` (persisted `afterReloadWidth: 76px`) -> `256px`.
    - Distraction-Free toggle verified (`body[data-focus]="true"`, sidebar hidden & restored cleanly); `#aptis` breadcrumb accurate; Notifications popover & `Ctrl+K` verified; Dark Mode verified.
  - **Responsive Mobile & Tablet (`0px` horizontal overflow):**
    - `360x800`: `htmlWidth=344.8`, `fitsViewport=true`, bottom navigation visible.
    - `390x844`: `htmlWidth=375.2`, `fitsViewport=true`, slide-over 9-group drawer opens & closes cleanly.
    - `768x1024`: `htmlWidth=752.8`, `fitsViewport=true`, bottom navigation visible.
  - **Living, Unclipped Zopa Dolphin Companion (Multi-Frame Transform Deltas):**
    - Bounding rect (`[data-testid="zopa-companion-widget"]`) `unclipped: true` (`left:204, top:333, right:340, bottom:465, width:136, height:132`) across `390x844`, `768x1024`, `1440x900`, `1920x1080`.
    - Sequential live DOM computed `transform` deltas at `1440x900` (`expression="floating"`):
      - `body`: `t0: translateX(1.188px) translateY(3.064px) scaleY(1.017) rotate(2.376deg)` -> `t1 (+1.07s): translateX(-1.122px) translateY(-3.867px) scaleY(0.994) rotate(-2.245deg)` -> `t2 (+1.69s): translateX(-0.756px) translateY(-2.767px) scaleY(0.997) rotate(-1.511deg)`
      - `tail`: `t0: rotate(14.67deg)` -> `t1: rotate(-12.95deg)` -> `t2: rotate(15.99deg)`
      - `flipper-left`: `t0: rotate(10.96deg)` -> `t1: rotate(-8.52deg)` -> `t2: rotate(-0.04deg)`
      - `flipper-right`: `t0: rotate(-7.71deg)` -> `t1: rotate(10.28deg)` -> `t2: rotate(-0.72deg)`
    - Bubble pop (`bubblePopped: true`), hover/pet (`expression="happy"`), Compact Peek dock/restore (`92x56px` <-> `136x132px`), Strict Exam hiding (`zopaCountInStrict: 0`) verified.
  - **Canvas FPS Telemetry:** Word Odyssey live engine HUD measured **`39 fps (đo thực tế)`** in Chromium headless/webview mode.
  - **Live Zopa Toggle & Clean Exit Transition Re-Verification (Post-Rebuild):** After moving `<AnimatePresence>` bubble `repeat: Infinity` out of top-level `transition` and updating `touchAction`, Chromium re-test (`d6bb6673` follow-up) confirmed unchecking `#3 (bubblesEnabled)` and `#5 (draggingEnabled)` dropped `[data-zopa-action="bubble"]` count to **`0`**, set `data-zopa-bubbles-enabled="false"` / `data-zopa-dragging-enabled="false"` and `touch-action: auto`, and cleanly restored `none` when re-enabled.
  - **Archived Screenshots:** [screenshots_overhaul/](file:///E:/Zopalish_ULTRA/docs/screenshots_overhaul) (`63` PNG frames).

---

## 6. Liquid Glass Release Live Chromium Verification (`LIQUID-GLASS-RELEASE-20261205-r1`)

Verified live via Chromium (`b3123e75`, `BROWSER_HOST_FACTS` confirmed across `http://127.0.0.1:8090`, `http://localhost:8090`, `http://127.0.0.1:8089/next/`, `0` console errors, `0` uncaught page errors):

- **Sliding Liquid Glass Pills (`layoutId`):**
  - `[data-liquid-pill="sidebar-active-liquid-pill"]`: glided from `#home` (`x=10, y=68, w=235.2, h=37.6`) to `#vocab_grammar?tab=grammar` (`x=32.8, y=367.6, w=212.4, h=28`).
  - `[data-liquid-pill="home-age-tab-pill"]`: glided from `Đại học & Luyện thi` (`x=1226.21, y=156.13, w=140.99, h=28`) to `Mầm non` (`x=971.09, y=156.07, w=84.56, h=28`).
- **Top Bar & Responsive Safety (`0` header overlap, `0px` horizontal overflow):**
  - `1024x768`, `1440x900`, `1920x1080`: `headerButtonOverlaps=0`.
  - `360x800` (`maxRight=344.8`), `390x844` (`maxRight=375.2`), `768x1024` (`maxRight=752.8`).
  - Reduced Motion toggle verified (`data-reduced-motion="false"` -> `"true"` -> `"false"`).
- **Video Shadowing 5-Row Vertical Layout (`1440x900`):**
  - Row 1 (`y=93.0, w=1024`), Row 2 YouTube Player (`y=213.8, w=1024, h=576.7`), Row 3 Control Toolbar (`y=806.5, w=1024`), Row 4 Active Subtitle/Practice (`y=911.3, w=1024`), Row 5 Transcript Tabs (`y=1098.1, w=1024`). Anti-leak masking confirmed on `Fill in the Blanks` & `Dictation`; collapsible drawer verified.
- **IPA 44-Phoneme Chart Placement (`1440x900`):**
  - `[data-ipa-section="chart-top"]` (`y=350.4, w=1120.8`) verified strictly above `[data-ipa-section="workspace"]` (`y=839.35, w=1120.8`); `/ʃ/` Sagittal SVG rendered `79` `<path>` elements (`91` shapes).
- **Dimensional Zopa Dolphin Multi-Frame Transforms (`+450ms` interval, `unclipped: true` at `1440x900` & `390x844`):**
  - `1440x900`: `body` `translateX(1.56px) translateY(4.03px) scaleX(1.012) scaleY(1.017) rotate(3.11deg) skewX(0.83deg)` -> `translateX(-1.65px) translateY(-5.60px) scaleX(0.996) scaleY(0.992) rotate(-3.31deg) skewX(-0.88deg)`; `tail` `rotate(-18.16deg)` -> `rotate(12.65deg)`; `flipper-left` `rotate(9.05deg)` -> `rotate(-12.09deg)`; `flipper-right` `rotate(-6.39deg)` -> `rotate(13.66deg)`.
  - Strict Exam hiding verified (`zopaInExamCount=0`, `zopaPartsInExam=0`).
- **Release Screenshots Archived:** [screenshots_liquid_release/](file:///E:/Zopalish_ULTRA/docs/screenshots_liquid_release).

---

## 7. Volumetric Pixar-3D Zopa Companion & Living Underwater World (`ZopaDolphinRig` + `ZopaAquariumWorld`)

Verified live in Chromium (`35d21bb0` & `c36d1d2f` across `http://127.0.0.1:8090` and `http://127.0.0.1:8089/next/`, `0` console errors, `0` React render-phase warnings, `0` uncaught page errors):

- **Pixar-3D Character Sprites + 28-Slice Skeletal Wave-Mesh Rig ([ZopaDolphinRig.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaDolphinRig.tsx)):**
  - Replaced flat geometric vectors with **6 alpha-matted `512x512` studio Pixar-3D transparent RGBA sprites** (`/assets/zopa/sprites/zopa_3d_{idle,happy,curious,reading,sleeping,dancing}.png`, all loaded HTTP `200`) animated on Retina HiDPI `<canvas data-zopa-canvas="true">` with `data-zopa-rig="pixar-3d-skeletal-mesh"`.
  - Real-time 28-slice horizontal skeletal wave deformation, smooth yaw turning (`facing`), breathing, animated translucent blink eyelids, cursor-tracking eye glints, smooth state crossfading, `source-atop` underwater caustics, and optional non-obscuring accessories.
- **Living Underwater Sanctuary ([ZopaAquariumWorld.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ZopaAquariumWorld.tsx) + [ZopaRoomPage.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ZopaRoomPage.tsx)):**
  - Preserves owner-approved sanctuary artwork (`coral_library.jpg`, `aurora_lagoon.jpg`, `starlight_cove.jpg`) layered with moving light rays, caustics, swaying kelp, swimming reef fish, particles, interactive click-to-swim water ripples, and three interactive objects (`Giá Sách San Hô` -> `"Biểu cảm: Đọc sách"`, `Ốc Xà Cừ` -> `"Biểu cảm: Nhún nhảy"`, `Góc Đèn Sao` -> `"Biểu cảm: Ngủ yên"` / `"Thức giấc"`).
  - Mobile `390x844` `#companion` maintains clean vertical clearance (`y=302.9..366.0` vs `[data-zopa-hud="bottom"]` `y=387.6..456.9`), with `0px` horizontal overflow (`375.2px`).
- **Live Screen Recording & Archived Evidence ([recordings_zopa_living/](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living)):**
  - Captured fresh composite 5-second WebM of the Pixar-3D Zopa rig via live button `[data-zopa-action="record-clip"]`: [zopa_living_world_recording.webm](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/zopa_living_world_recording.webm) (`1,120,887` bytes, verified EBML header `1A45DFA3`).
  - Verified screenshots: [zopa_companion_desktop_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/zopa_companion_desktop_verified.png), [zopa_companion_mobile_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/zopa_companion_mobile_verified.png), [placement_report_chart_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/placement_report_chart_verified.png), [placement_preschool_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/placement_preschool_verified.png), [roadmap_40d_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/roadmap_40d_verified.png), and [zopa_companion_8089_parity.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/zopa_companion_8089_parity.png).

---

## 8. True Three.js WebGL 3D Zopa, Video Left/Right Split & Real Wildlife Media QA (`faed07fb`)

Verified live in Chromium (`faed07fb`, `BROWSER_HOST_FACTS` confirmed across `http://127.0.0.1:8090` and `http://127.0.0.1:8089/next/`):

- **Three.js WebGL 3D Rig & 60/40 Room Split (`1440x900` & `390x844`):**
  - `[data-zopa-rig="threejs-webgl-3d"]` count = `1`, `<canvas data-zopa-canvas="true" data-zopa-webgl="true">` (`1142x575` internal canvas), `0` `<img>` nodes inside rig.
  - Desktop 60/40 split strictly side-by-side (`left x=280, w=654.33 <= right x=954.33, w=461.66`).
  - `Xoay 360°` (`rotate-360`) + orbital drag verified volumetric 3D thickness from front/side/3-4 angles, `Khăn Aurora` visible around neck, `/api/media/dolphin-sounds` (`200`) + `/assets/real-media/dolphin/dolphin_bottlenose.wav` (`206`), and live 5s WebM exported ([zopa_3d_world_recording.webm](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/zopa_3d_world_recording.webm), `337,205` B, EBML `1A45DFA3`).
  - Post-fix reload (`handleToggle360`) verified **`0` React console errors** and **`0` uncaught `pageerror`s**; mobile `390x844` verified `375.2px` width (`0px` overflow); `8089/next/#companion` parity verified (`0` console errors).
- **Video Studio Left-Player / Right-Learning (`1440x900` & `390x844`):**
  - `[data-video-pane="left-player"]` (`x=280, w=656`) strictly left of `[data-video-pane="right-learning"]` (`x=952, w=464`); clicking `Chép chính tả` switched immediately inside `LiquidSegmentedControl` without page scroll; mobile `390x844` measured `0px` horizontal overflow. *(Note: third-party YouTube iframe logged browser `Permissions policy violation: compute-pressure` notice inside Chromium.)*
- **Verified Preschool Wildlife Media & SVG Brand (`#preschool`):**
  - All `23` card images rendered HTTP `200`; adversarial dog skeleton & dolphin-labeled-as-orca thumbnails replaced with Wikimedia Commons live Golden Retriever (`animal_dog.jpeg`, `CC BY 2.0`, `977,940` B) and breaching Orcas (`dolphin_orca.jpeg`, `Public domain`, `234,095` B), re-verified HTTP `200` + `0` console errors on both `:8090` and `:8089/next/`. Custom `<svg width="32" height="32" viewBox="0 0 64 64">` Zopalish logo verified in sidebar.
- **Archived Screenshots ([recordings_zopa_living/](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living)):** `zopa_3d_companion_desktop_verified.png`, `zopa_3d_rotate_360_verified.png`, `video_studio_left_right_verified.png`, `zopa_3d_mobile_verified.png`, `zopa_3d_8089_parity_verified.png`, and `preschool_real_media_verified.png`.
