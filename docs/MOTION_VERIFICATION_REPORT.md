# ZOPALISH — MOTION & VISUAL SYSTEM VERIFICATION REPORT (WORKSTREAM 1)

Date: `2026-12-04`
Scope: `frontend_next/src/index.css`, `frontend_next/src/lib/motion.ts`, `frontend_next/src/components/Layout.tsx`, `frontend_next/src/pages/HomePage.tsx`, `frontend_next/src/pages/RoadmapPage.tsx`

---

## 1. Visual Elevation & Theme Tokens (`frontend_next/src/index.css`)

Both Light (`#f8fafc` canvas / `#ffffff` surface) and Dark (`#0b1120` canvas / `#131c31` surface) themes define dedicated multi-layered soft elevation tokens with zero muddy pure-black shadows and zero neon rainbow borders:

| Token | Light Mode (`:root`) | Dark Mode (`.dark`) | Purpose |
| :--- | :--- | :--- | :--- |
| `--zopa-bg` | `#f8fafc` | `#0b1120` | Primary viewport canvas |
| `--zopa-surface` | `#ffffff` | `#131c31` | Card & shell surface |
| `--zopa-surface-elevated` | `#ffffff` | `#18233d` | Hero / elevated focus cards |
| `--shadow-card` | `0 1px 2px rgba(15,23,42,0.04), 0 4px 12px -2px rgba(15,23,42,0.06)` | `inset 0 1px 0 rgba(255,255,255,0.05), 0 2px 8px -2px rgba(2,6,23,0.42), 0 8px 20px -6px rgba(2,6,23,0.32)` | Standard resting card depth (`M-023`) |
| `--shadow-card-hover` | `0 4px 10px -2px rgba(15,23,42,0.06), 0 14px 28px -6px rgba(79,70,229,0.12)` | `inset 0 1px 0 rgba(255,255,255,0.09), 0 6px 16px -4px rgba(2,6,23,0.5), 0 16px 32px -8px rgba(99,102,241,0.18)` | Hover/focus lift depth (`M-024`) |
| `--shadow-elevated` | `0 2px 6px rgba(15,23,42,0.05), 0 12px 30px -6px rgba(15,23,42,0.09)` | `inset 0 1px 0 rgba(255,255,255,0.06), 0 2px 6px rgba(2,6,23,0.38), 0 12px 28px -6px rgba(2,6,23,0.48)` | Hero CTA & floating headers |
| `--shadow-floating` | `0 8px 20px -4px rgba(15,23,42,0.1), 0 24px 48px -12px rgba(15,23,42,0.15)` | `inset 0 1px 0 rgba(255,255,255,0.08), 0 6px 14px rgba(2,6,23,0.45), 0 22px 44px -10px rgba(2,6,23,0.62)` | Modals, popovers, drawers |
| Motion durations | `--dur-micro: 160ms`, `--dur-nav: 240ms`, `--dur-reveal: 460ms` | Same | Aligned with Contract Section C (`120–220ms` / `180–320ms` / `350–650ms`) |

Typography rules enforce `line-height: 1.55` on body and `line-height: 1.28` on headings (`h1..h4`) so Vietnamese diacritics (`ắ`, `ộ`, `ử`, `ễ`) are never vertically clipped.

---

## 2. Reduced Motion Investigation & Fix (`Layout.tsx`, `src/index.css`, `src/lib/motion.ts`)

### Observed Issue
1. In the previous `Layout.tsx`, `getStoredReducedMotion()` returned `window.matchMedia('(prefers-reduced-motion: reduce)').matches` directly when `localStorage.getItem('zopa_next_reduced_motion')` was unset, and the topbar rendered an ambiguous `'Giảm động'` button without explaining whether reduced motion came from the learner's preference or the OS accessibility setting.
2. Additionally, Framer Motion components were not wrapped in `<MotionConfig reducedMotion={...}>` synced to the React preference context.

### Implemented Fix
- `getStoredReducedMotion()` now strictly reads the explicit learner setting (`localStorage` key `zopa_next_reduced_motion`), defaulting to `'false'` (Normal / Full Motion) on initial load so animations are preserved cleanly unless explicitly enabled or mandated by OS accessibility settings.
- `Layout.tsx` listens reactively to `window.matchMedia('(prefers-reduced-motion: reduce)')` (`osPrefersReduced`) and computes `effectiveReducedMotion = reducedMotion || osPrefersReduced`.
- `useLearnerPreferences()` now exposes `{ reducedMotion, effectiveReducedMotion, osPrefersReduced, setReducedMotion }` so both the header control and `ProfileSettingsPage` can explain and toggle motion transparently.
- `Layout.tsx` wraps children in `<MotionConfig reducedMotion={effectiveReducedMotion ? 'always' : 'user'}>` and syncs `html.zopa-reduced-motion` + `data-motion-mode="full|reduced"`.
- Topbar displays clear state labels: `Chuyển động: Đầy đủ` vs `Giảm chuyển động` (with tooltip indicating OS override when applicable).

---

## 3. 7-Group Navigation Architecture (`Layout.tsx`)

Reorganized `NAV_GROUPS` into 7 clean Vietnamese sections (zero version tags or inflated item counts):
1. `Hành trình học tập`: `Trang chủ`, `Lộ trình học tập`, `Tiến độ cá nhân`
2. `Học viện Tiếng Anh`: `Thế giới mầm non`, `Học viện K12`, `Từ vựng`, `Ngữ pháp`, `Phát âm`, `Học viện Writing`, `Viết lại câu`, `Tiếng Anh chuyên ngành`, `Tiếng Anh tri thức`
3. `Trung tâm Khảo thí`: `IELTS`, `TOEIC`, `Aptis`, `Cambridge English`
4. `Học nhập vai`: `Music Studio`, `Video Studio`, `Dictation`, `Shadowing`, `Thư viện truyện`, `Podcast`
5. `Thế giới trò chơi`: `Khám phá trò chơi`, `Phiêu lưu RPG`, `Typing`, `Puzzle`, `English Life`, `Đấu trường`
6. `Không gian cá nhân`: `AI Tutor`, `Sổ tay từ vựng`, `Nhật ký lỗi`, `Thành tích`, `Hồ sơ`, `Cài đặt`
7. `Quản trị (Admin)`: rendered **only** when `currentUser && !currentUser.is_guest && currentUser.role === 'admin'` (verified against `user` prop and `/api/auth/me`), routing to `admin`.

All non-admin sub-items route through valid `NavRouteId` targets (`onNavigate(item.route)`) plus a `zopa:subnav` event, eliminating dead `window.location.hash` routes. Mobile drawer supports `Escape` close + focus restoration (`M-020`), and root layout enforces `overflow-x-clip` (`0` horizontal overflow target at `360px`–`1920px`).

---

## 4. Motion Catalog Mapping (`M-001..M-053`)

Legend:
- `IMPLEMENTED_WS1`: Implemented directly in Workstream 1 (`index.css`, `motion.ts`, `Layout.tsx`, `HomePage.tsx`, `RoadmapPage.tsx`).
- `DELEGATED_OTHER_WS`: Owned by parallel feature workstreams (Media, Exams, Games, Dictionary/Reader).

| ID | Effect | Status | Implementation Location / Owner |
| :--- | :--- | :--- | :--- |
| `M-001` | Split reveal | `IMPLEMENTED_WS1` | `SplitRevealHeading` in `src/lib/motion.ts`; used in `HomePage.tsx` & `RoadmapPage.tsx` |
| `M-002` | Blur to sharp | `IMPLEMENTED_WS1` | `SplitRevealHeading` one-time word entrance (`blur(4px) -> 0px`) with reduced-motion static fallback |
| `M-003` | Animated underline | `IMPLEMENTED_WS1` | `AnimatedTabUnderline` (Framer Motion `layoutId`) in `src/lib/motion.ts`, `HomePage.tsx`, `RoadmapPage.tsx` |
| `M-004` | Typewriter | `DELEGATED_OTHER_WS` | Optional onboarding demo only (never on questions/inputs) |
| `M-005` | Gradient accent | `IMPLEMENTED_WS1` | `ReadingScrollBar` & subtle calm hero accent (`M-027`); no constant neon rainbow |
| `M-006` | Word highlight | `DELEGATED_OTHER_WS` | `MusicStudioPage.tsx` / `VideoPodcastPage.tsx` / `StoryLibraryPage.tsx` |
| `M-007` | Word fill | `DELEGATED_OTHER_WS` | `MusicStudioPage.tsx` (only when verified `words_ms` exists; line fallback) |
| `M-008` | Inline correction | `DELEGATED_OTHER_WS` | `WritingAiTutorPage.tsx` / `VideoPodcastPage.tsx` |
| `M-009` | Vocabulary popover | `DELEGATED_OTHER_WS` | `VideoPodcastPage.tsx` / `StoryLibraryPage.tsx` / `VocabGrammarPage.tsx` |
| `M-010` | Number tick | `IMPLEMENTED_WS1` | `CountUpNumber` in `src/lib/motion.ts` using real `/api/dashboard` & `/api/roadmap` counts only |
| `M-011` | Route transition | `IMPLEMENTED_WS1` | `RouteTransitionWrapper` (`opacity` + `8px` translate, `200ms`) in `Layout.tsx` |
| `M-012` | Shared element | `IMPLEMENTED_WS1` | Shared `layoutId` tab/indicator primitives in `src/lib/motion.ts` |
| `M-013` | Stagger cards | `IMPLEMENTED_WS1` | Capped stagger delays (`<= 280ms`) on `ScrollRevealBlock` in `HomePage.tsx` & `RoadmapPage.tsx` |
| `M-014` | Scroll reveal | `IMPLEMENTED_WS1` | `ScrollRevealBlock` (`IntersectionObserver` once + timeout safety fallback) |
| `M-015` | Scroll progress | `IMPLEMENTED_WS1` | `ReadingScrollBar` (`scroll` + `resize` listeners) docked under header in `Layout.tsx` |
| `M-016` | Sticky section nav | `IMPLEMENTED_WS1` | Sticky sidebar & topbar in `Layout.tsx` |
| `M-017` | Parallax | `DELEGATED_OTHER_WS` | Disabled on reduced motion / kept calm on study flows |
| `M-018` | Sidebar expand | `IMPLEMENTED_WS1` | Collapsible 7-group sidebar accordions & mobile drawer in `Layout.tsx` |
| `M-019` | Tabs indicator | `IMPLEMENTED_WS1` | `AnimatedTabUnderline` on Age Profile tabs (`HomePage.tsx`) and Week Filter tabs (`RoadmapPage.tsx`) |
| `M-020` | Modal and sheet | `IMPLEMENTED_WS1` | Mobile navigation drawer (`role="dialog"`, `Escape` close, focus restoration) in `Layout.tsx` |
| `M-021` | Accordion | `IMPLEMENTED_WS1` | `AccordionContent` on Busuu learning timeline chapters in `HomePage.tsx` |
| `M-022` | Theme change | `IMPLEMENTED_WS1` | Smooth `--dur-nav` surface/border transitions across Light/Dark in `src/index.css` |
| `M-023` | Soft layered elevation | `IMPLEMENTED_WS1` | `--shadow-card`, `--shadow-card-hover`, `--shadow-elevated`, `--shadow-floating` in `src/index.css` |
| `M-024` | Hover lift | `IMPLEMENTED_WS1` | `HoverLift` & `.zopa-card-interactive` (`translateY(-3px)`, `@media (hover: hover)` + `:focus-within`) |
| `M-025` | Image zoom | `DELEGATED_OTHER_WS` | Game Hub & Story Library cover cards |
| `M-026` | Press feedback | `IMPLEMENTED_WS1` | `.zopa-btn-press` (`scale(0.97)` over `100ms`) on primary/nav/tab buttons |
| `M-027` | Spotlight | `IMPLEMENTED_WS1` | Single calm radial highlight on Primary "Tiếp tục bài học" Hero card (`HomePage.tsx`) |
| `M-028` | Glass / translucency | `IMPLEMENTED_WS1` | Localized `backdrop-blur-md` with opaque fallback on sticky shell header/sidebar in `Layout.tsx` |
| `M-029` | Skeleton shimmer | `IMPLEMENTED_WS1` | `.zopa-skeleton` shimmer shown only during pending `/api/dashboard` fetch in `HomePage.tsx` |
| `M-030` | Toast / retry | `IMPLEMENTED_WS1` | Accessible error banners on failed `/api/dashboard` & `/api/roadmap` requests |
| `M-031` | Focus halo | `IMPLEMENTED_WS1` | `FOCUS_RING` & `.zopa-focus-ring` visible `focus-visible` outline across all controls |
| `M-032` | Drag reorder | `DELEGATED_OTHER_WS` | `SentenceArchitectGame.tsx` |
| `M-033` | SRS card flip | `DELEGATED_OTHER_WS` | `VocabGrammarPage.tsx` |
| `M-034` | Progress fill | `IMPLEMENTED_WS1` | Animated `transition-[width]` progress bars on CEFR, SRS, Roadmap & Busuu chapters |
| `M-035` | Path unlock | `DELEGATED_OTHER_WS` | `PreschoolWorldPage.tsx` / `K12AcademyPage.tsx` |
| `M-036` | Mascot state | `DELEGATED_OTHER_WS` | `PreschoolWorldPage.tsx` |
| `M-037` | Stroke tracing | `DELEGATED_OTHER_WS` | `PreschoolWorldPage.tsx` |
| `M-038` | Correct response | `IMPLEMENTED_WS1` | Daily quest & roadmap completion checkmark transitions (`HomePage.tsx`, `RoadmapPage.tsx`) |
| `M-039` | Incorrect response | `DELEGATED_OTHER_WS` | Practice/Exam/Writing pages (child-safe non-punitive feedback) |
| `M-040` | Achievement celebration | `IMPLEMENTED_WS1` | `BoundedConfetti` (`<= 650ms`, `role="status"`) triggered only on earned day completion in `RoadmapPage.tsx` |
| `M-041` | Chart transition | `IMPLEMENTED_WS1` | Real 7-day heatmap activity pills & CEFR bar in `HomePage.tsx` (zero fabricated metrics) |
| `M-042` | Audio meter | `DELEGATED_OTHER_WS` | `SpeakingRoom.tsx` / `VideoPodcastPage.tsx` / `PronunciationStudioPage.tsx` |
| `M-043` | Player dock | `DELEGATED_OTHER_WS` | `MusicStudioPage.tsx` / `StoryLibraryPage.tsx` |
| `M-044` | Waveform regions | `DELEGATED_OTHER_WS` | `MusicStudioPage.tsx` |
| `M-045` | Lyric focus | `DELEGATED_OTHER_WS` | `MusicStudioPage.tsx` |
| `M-046` | Sprite animation | `DELEGATED_OTHER_WS` | `WordOdysseyCanvas.tsx` |
| `M-047` | Camera follow | `DELEGATED_OTHER_WS` | `WordOdysseyCanvas.tsx` |
| `M-048` | Particle hit | `DELEGATED_OTHER_WS` | `TypingRushCanvas.tsx` / `MiniGamesHub.tsx` |
| `M-049` | World layers | `DELEGATED_OTHER_WS` | `WordOdysseyCanvas.tsx` |
| `M-050` | Level transition | `DELEGATED_OTHER_WS` | `GameWorldPage.tsx` / canvas games |
| `M-051` | HUD feedback | `DELEGATED_OTHER_WS` | `GameWorldPage.tsx` / `ArenaPage.tsx` |
| `M-052` | Puzzle construction | `DELEGATED_OTHER_WS` | `SentenceArchitectGame.tsx` |
| `M-053` | Audio cues | `DELEGATED_OTHER_WS` | `MiniGamesHub.tsx` / `PreschoolWorldPage.tsx` |

---

## 5. Static & Verification Checks

- `npx tsc --noEmit` executed in `E:\Zopalish_ULTRA\frontend_next` after all edits: **passed with exit code 0** (0 errors).
- Runtime Playwright/Chromium visual & responsive checks (`360px`, `390px`, `768px`, `1024px`, `1440px`, `1920px`), keyboard navigation, and live frame-time profiling are pending final coordinator integration (`App.tsx` + `types.ts` merge and `vite build`).
