# ZOLA Mascot Integration Guide

## Feature Flag & Safe Activation
ZOLA is strictly gated behind a feature flag so the default Zopalish dolphin mascot (`zopa`) remains untouched unless explicitly opted in:

- **URL Preview Flag (works with hash routes or query string):**
  - Enable ZOLA: `?mascot=zola` or `#/?mascot=zola`
  - Revert to default Zopa: `?mascot=zopa` or `#/?mascot=zopa`
- **Persistent Local Toggle (`localStorage`):**
  - Key: `zopa_mascot_variant` (`"zola"` | `"zopa"`, default `"zopa"`)
  - In-UI discreet switch: Open the companion quick menu panel -> click `Mascot: Zopa -> Xem thử ZOLA` (`data-zopa-action="toggle-mascot-variant"`).

## Runtime Architecture (`frontend_next/src/`)
- `components/ZopaCompanion.tsx`: Lazy-loads `ZolaMascot.tsx` with `React.lazy` only when `mascotVariant === 'zola'`. Default bundle excludes ZOLA assets and sound logic from initial JS execution when inactive.
- `components/ZolaMascot.tsx`: Renders verified WebP sprites/poses/animated clips from `/assets/zola/`, falls back to `/assets/zola/zola_minimal_icon.svg` on asset load failure, pauses when offscreen (`IntersectionObserver`) or hidden (`visibilitychange`), and honors `prefers-reduced-motion`.
- `lib/zolaStateMachine.ts`: Deterministic priority resolver (`reduced_motion > app_background > exam_mode > speaking_started > listening_started > lesson_complete > streak_earned > correct > wrong > onboarding > tap > idle`) with 350 ms tap debounce.
- `lib/zolaSoundEngine.ts`: Muted by default, requires explicit user opt-in + gesture unlock, serves OGG Vorbis with M4A AAC fallback, and automatically silences during strict exam mode, active lesson audio playback, or microphone listening.

## Asset Payload Budget
- Runtime public folder: `frontend_next/public/assets/zola/`
- Startup mascot candidate: `zola_master_256.webp` (`8,494 B`) + `zola_minimal_icon.svg` (`3,022 B`) = `11,516 B` (`11.2 KiB`, well under `300 KiB` target).
- Non-active expressions, poses, animated clips, and audio cues load only on demand.

## Exam Mode & Accessibility Compliance
- Hidden (`return null`) during `strictExam === true`, `companion` route, or `visible === false`.
- Compact `72x72` non-overlapping corner placement on viewports `< 1024px` (`bottom: 84px; right: 12px`) when previewing ZOLA on mobile, keeping `>= 44x44px` tap targets.
- Android native WebView / APK runtime parity has **NOT** been verified (`NOT_TESTED`, no physical Android device or emulator attached). Keep feature flag off in production until owner sign-off and Android real-device verification complete.

## Rollback Plan
1. Remove `?mascot=zola` or run `localStorage.removeItem('zopa_mascot_variant')` in DevTools.
2. Restore pre-integration snapshot from `art/zola-studio/source/backup_snapshots/ZopaCompanion.tsx` if needed and rebuild `frontend_next`.
3. Optionally delete `frontend_next/public/assets/zola/`, `frontend_next/src/components/ZolaMascot.tsx`, `frontend_next/src/lib/zolaStateMachine.ts`, and `frontend_next/src/lib/zolaSoundEngine.ts`.
