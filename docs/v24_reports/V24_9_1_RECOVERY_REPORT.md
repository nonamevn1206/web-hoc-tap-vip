# ZOPALISH MASTER V24.9 & V24.9.1 — MEDIA CLOCK, TRANSCRIPT, OAUTH, ANDROID & MASCOT RECOVERY REPORT

- **Release Tag:** `ZOPALISH-V24.9.1-20261207`
- **Build ID:** `ZOPALISH-V24.9.1-20261207-media-lock`
- **OWNER_ACCEPTED:** `0` *(3D mascot replacement kept behind staging preview toggle; default stage renders approved 2D `/assets/brand/zopa-official-avatar.png` until explicit owner approval)*
- **Production URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`

---

## 1. Root Causes Diagnosed (E05 – E09)

1. **E06 — Preschool Wrong Lyrics, `0%` Fallback Badge & Sentence-0 Lock (`PreschoolWorldPage.tsx`):**
   - `preschoolSongToTrackDetail()` unconditionally injected the 4-line `"Brother John"` WebAudio `lyrics_timed` array (`00:00–00:18`) into YouTube mode (`chxQb4YRC2U`, *Are You Sleeping, Baby Bear?*, `113.92s`), left `coverage_ratio` undefined (`0%`), highlighted sentence `0` at `IDLE 00:00`, and left `activeLineIdx === -1` across the remaining `105s` while singing Baby Bear (`10.298s..113.925s`).
2. **E06 — Media Clock, YT Iframe Lifecycle & `ListeningRoom` Pause Reset (`mediaController.ts`, `SharedMusicVideoStudio.tsx`, `VideoPodcastPage.tsx`, `ListeningRoom.tsx`):**
   - `YT.Player` omitted `origin: window.location.origin` and `onPlaybackRateChange`, remounted on callback dependency churn, and ran an unbounded `rAF` timer loop.
   - `ZopaSpeech/classifier.py` merged `♪` song cues into 15s blocks and failed to separate sound cues like `(chimes)` / `(gentle music)` into `instrumental_gaps`.
   - `ListeningRoom.tsx` called `zopaAudio.stopAll()` on Pause, resetting `currentTime` to `0` instead of calling `el.pause()` / `el.play()`.
3. **E08 — Google OAuth `401 invalid_client` (`server.py`, `App.tsx`, `MainActivity.kt`):**
   - Production `/api/auth/google/start` redirected to a corrupted `client_id` value (`://...googleusercontent.com`). Added strict `_is_valid_google_client_id()`, masked diagnostics at `/api/auth/oauth/health`, clean `?oauth_error=` banner in `App.tsx`, and Android `CustomTabsIntent` + `zopalish://auth` deep-link handling. Live Google Sign-In remains **`BLOCKED`** until a valid Google Cloud Web Client ID and Client Secret are configured in Render env vars.
4. **E07 — Mobile Top-Bar Crowding & Android Edge-to-Edge (`Layout.tsx`, `HomePage.tsx`, `ZopaCompanion.tsx`, `MainActivity.kt`):**
   - On `360–390px` viewports, secondary header controls (`Bell`, `Accent`, `Theme`) truncated `"Trang chủ"` to `"T..."`, while floating `ZopaCompanion` overlapped mobile content/nav. Moved secondary actions into the mobile drawer sheet on `< 640px`, added `env(safe-area-inset-top)`, upgraded bottom nav to Liquid Glass capsule, hid floating Zopa `< 1024px`, and added `ViewCompat.setOnApplyWindowInsetsListener` (`systemBars | displayCutout | ime`) in `MainActivity.kt` (`versionCode = 4`, `versionName = "2.2.0"`).
5. **E05 — Mascot Quality Lock (`ZopaRoomPage.tsx`, `MASCOT_SHORTLIST_V24_9.json`):**
   - Legacy `Dolphin.glb` remains deleted (`404` on `/assets/zopa/glb/Dolphin.glb`). `ZopaRoomPage.tsx` now defaults to the approved 2D stage (`[data-testid="zopa-approved-2d-stage"]`) with 3D staged behind explicit `"Xem trước 3D (Staging — chờ duyệt)"`.
6. **E09 — Swarm Discipline:**
   - Zero new Swarm spawned; legacy V24.3/V24.6 state remained closed cleanly.

---

## 2. Modified Files Summary

- **Frontend Media & UI:** `frontend_next/src/lib/mediaController.ts`, `frontend_next/src/components/SharedMusicVideoStudio.tsx`, `frontend_next/src/pages/VideoPodcastPage.tsx`, `frontend_next/src/components/ListeningRoom.tsx`, `frontend_next/src/pages/PreschoolWorldPage.tsx`, `frontend_next/src/components/Layout.tsx`, `frontend_next/src/pages/HomePage.tsx`, `frontend_next/src/components/ZopaCompanion.tsx`, `frontend_next/src/pages/ZopaRoomPage.tsx`, `frontend_next/src/App.tsx`, `frontend_next/public/sw.js` (`zopalish-root-v24-9-1`), `frontend_next/dist/*`.
- **Backend & ZopaSpeech:** `backend/server.py`, `backend/zopaspeech_engine.py`, `ZopaSpeech/zopaspeech/classifier.py`, `ZopaSpeech/zopaspeech/asr.py`, `web_portal/assets/v5-preschool/preschool_catalog.json`.
- **Android Wrapper:** `android_app/app/build.gradle.kts`, `android_app/app/src/main/AndroidManifest.xml`, `android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt`.
- **Scripts & Reports:** `scripts/repair_preschool_media_v24_9.py`, `scripts/audit_and_recover_media_coverage.py`, `scripts/test_v24_9_media_and_oauth.py`, `scripts/qa_v24_9_real_playback.py`, `docs/v24_reports/MEDIA_COVERAGE_AUDIT.json`, `docs/v24_reports/MEDIA_SYNC_E2E_REPORT.json`, `docs/v24_reports/BUG_REGISTER.json`, `docs/v24_reports/AUDIT_ROUTE_MATRIX.csv`, `docs/v24_reports/MASCOT_SHORTLIST_V24_9.json`.

---

## 3. 10-Status Media Coverage Audit (`MEDIA_COVERAGE_AUDIT.json`)

| Collection | Total | `VERIFIED_SYNCED` | `REAL_TRANSCRIPT_UNALIGNED` | `PARTIAL_TRANSCRIPT` | `MISSING_TRANSCRIPT` | `WRONG_RECORDING` | `QUARANTINED` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `videos` | 2,950 | 42 | 0 | 0 | 2,908 | 0 | 0 |
| `music_tracks` | 90 | 81 | 0 | 9 | 0 | 0 | 0 |
| `podcasts` | 83 | 0 | 83 | 0 | 0 | 0 | 0 |
| `media_reels` | 36 | 36 | 0 | 0 | 0 | 0 | 0 |
| `preschool_catalog` | 156 | 146 | 0 | 0 | 8 | 2 | 0 |
| `listening_exams` | 292 | 228 | 0 | 0 | 0 | 0 | 64 |
| **Overall** | **3,607** | **533** | **83** | **9** | **2,916** | **2** | **64** |

- `placeholder_detected`: **`0`** (`INVALID_TIMESTAMP: 0`, `BROKEN_MEDIA: 0`, `RIGHTS_BLOCKED: 0`, `RESOURCE_BLOCKED: 0`).
- **Preschool Vocal Recovery (`repair_preschool_media_v24_9.py`):** `22/25` vocal YouTube songs verified (`13/20` story/learning videos verified); `song-05-are-you-sleeping` (`chxQb4YRC2U`) recovered with `14` authentic Baby Bear cues (`10298..113925 ms`, `cov=0.54`, `4` instrumental gaps, zero `"Brother John"` in `lyrics_youtube`). Compilations `song-13-itsy-bitsy` (`TbKI-jjpPx8`) and `song-16-humpty` (`0n_J2z-ILXo`) honestly flagged `WRONG_RECORDING`.
- **YouTube Rate-Limit Disclosure:** After extracting `45` preschool caption tracks cleanly, `youtube_transcript_api` returned `IpBlocked` when probing `50` additional `omni_english.db` IDs; per no-fabrication policy, those `2,908` videos remain explicitly classified `MISSING_TRANSCRIPT`.

---

## 4. Real Chrome CDP Playback, UI & Regression Verification

Verified via `E:\OmniEnglish_AI\.venv\Scripts\python.exe scripts/qa_v24_9_real_playback.py` against fresh production Vite bundle (`initial_js_gzip_bytes = 147,498 B <= 256,000 B`):

1. **Preschool Baby Bear (`/#preschool`, `chxQb4YRC2U`):**
   - Sync badge: `"✓ Đồng bộ chuẩn (54%)"` (`SYNCED_LIVE`, zero `0%` fallback).
   - Lyrics: `14` cues, `hasBabyBear: true`, `hasBrotherJohn: false`, `idleActiveIdx: -1` at `IDLE 00:00`.
   - Real YouTube playback samples: `3602ms (idx -1)` -> `12106ms (idx 0)` -> `16101ms (idx 1)` -> `21153ms (idx 2)`.
   - 10s Pause Freeze: `21706ms -> 21706ms` (`idx 2 -> 2`). Resume: `25224ms`.
   - Direct YouTube iframe click: `PAUSED -> PLAYING`.
   - Seeks: `42s -> 44013ms (idx 5)`, `65s -> 66211ms (idx -1 instrumental gap)`, `92s -> 93391ms (idx 9)`, `108s -> 109736ms (idx 13)`. Speed `1.25x` verified (`rate_125: 1.25`).
   - Screencast captured (`40` PNG frames + `qa_v24_9_baby_bear_playback.webm` `98,457 B` + `qa_v24_9_baby_bear_playing.png`).
2. **Video Studio (`/#video`, `aircAruvnKk`):**
   - Opened `"But what is a neural network? | Deep learning chapter 1"` (`252` lines), `ms: 5687`, `idx: 0`, `PLAYING`; Pause froze clock `5851ms -> 5851ms` (`qa_v24_9_video_studio.png`).
3. **Listening Room (`/#exams`, IELTS Listening Section 1):**
   - Strict Mode enforced: `strict_has_transcript_toggle: false`, `strict_lock_visible: true`.
   - True Pause/Resume without reset: `00:04` before pause -> `00:04` after `2.5s` pause -> `00:07` after `3.0s` resume (`qa_v24_9_listening_room.png`).
4. **Mobile Viewports (`390x844` & `360x800`):**
   - `390x844` `#home`: `"Trang chủ & Tổng quan"`, `zopaOverlayPresent: false`, `overflowPx: 0` (`qa_v24_9_mobile_390_home.png`).
   - `360x800` `#classroom`: `"Không gian lớp học"`, `zopaOverlayPresent: false`, `overflowPx: 0` (`qa_v24_9_mobile_360_classroom.png`).
5. **Mascot 2D Gate (`/#companion`):**
   - `has2dStage: true`, `hasCanvas3d: false` (`qa_v24_9_mascot_2d_default.png`).
6. **Backend, Unit & Security Gates (all exit `0`):**
   - `npx tsc --noEmit && npm run build` PASS (`15.77s`), `check_frontend_budget.py` PASS (`147,498 B`).
   - `python -m compileall -q -f backend ZopaCrawl/zopacrawl ZopaSpeech/zopaspeech` PASS.
   - `python -m unittest discover -s ZopaSpeech/tests -v`: `4/4 OK`.
   - `scripts/test_v24_6_zopaspeech.py` PASS, `scripts/test_v24_6_gamehub.py` PASS (`xp_after_quest: 25`), `scripts/test_v24_9_media_and_oauth.py` PASS (`5/5` suites, `228` listening exams audited, `0` placeholders).
   - `scripts/scan_repo_secrets_and_rights.py` PASS (`0` working-tree secrets, `0` history secrets, `0` PII emails, `0` forbidden tracked files).

---

## 5. Honest Remaining Blockers & Limits

- **E08 Google OAuth (`PARTIAL` -> `BLOCKED` live):** Code validation and `/api/auth/oauth/health` diagnostics are active; live Google login stays blocked until valid Google Cloud Web Client ID & Secret are set in Render env vars.
- **Android Physical Device (`NOT_TESTED`):** `MainActivity.kt` insets + `CustomTabsIntent` deep-link fixes compile under GitHub Actions `android-build-check`; physical Android emulator/hardware runtime verification is `NOT_TESTED` locally (`ANDROID_HOME` unset).
- **2,908 Video Transcripts (`MISSING_TRANSCRIPT`):** Left accurately marked instead of synthesized due to YouTube `IpBlocked` throttling.
- **Mascot 3D (`OWNER_ACCEPTED=0`):** Remains behind staging toggle pending owner review of `MASCOT_SHORTLIST_V24_9.json`.

---

## 6. Verified Commits, CI Runs & Live Production Checks (`https://zopalish.id.vn/`)

- **Git Commits:**
  - `release/soft-aurora-zopa`: `de8ce64f487fefe581c9ef2a8ee0797700644948`
  - `main` (`--no-ff` merge): `eaa4461b66b2d1b1bdba00c7b8e1d95de9ea7766`
- **GitHub Actions Runs:**
  - `47750996599` (`release/soft-aurora-zopa @ de8ce64`): all jobs `completed successfully`
  - `47751020332` (`main @ eaa4461`): all jobs `completed successfully`
  - `47751412240` (`Post-Deploy Guard & Safe Rollback @ eaa4461`): `completed successfully`
- **Live Render Production Verification (`https://zopalish.id.vn/`):**
  - `GET /health` -> `200 OK` (`version: "17.0.0-master"`, `build_id: "ZOPALISH-V24.9.1-20261207-media-lock"`, `release_tag: "ZOPALISH-V24.9.1-20261207"`, `cloud_backend: "turso"`)
  - `GET /api/auth/oauth/health` -> `200 OK` (`google_configured: true`, `google_client_id_valid: false`, `google_oauth_enabled: false`, `error: "invalid_google_client_id_format"`)
  - `GET /api/zopaspeech/audit` -> `200 OK` (`videos_total: 2950`, `videos_with_real_transcript: 42`, `placeholder_detected: 0`, `coverage_statuses.VERIFIED_SYNCED: 533`, `MISSING_TRANSCRIPT: 2916`, `QUARANTINED: 64`)
  - `GET /assets/zopa/glb/Dolphin.glb` -> `404`
  - Live Chrome CDP on `https://zopalish.id.vn/`:
    - `/#preschool` -> `Are You Sleeping, Baby Bear?` (`chxQb4YRC2U`): `badge: "✓ Đồng bộ chuẩn (54%)"`, `lineCount: 14`, `hasBabyBear: true`, `hasBrotherJohn: false`, `idleIdx: -1`, `playing_17s: {ms: 16614, idx: 1, state: "PLAYING"}`
    - `/#companion`: `has2dStage: true`, `hasCanvas3d: false`
    - `/#home` (`390x844`): `title: "Trang chủ & Tổng quan"`, `overflowPx: 0`, `zopaOverlay: false`
