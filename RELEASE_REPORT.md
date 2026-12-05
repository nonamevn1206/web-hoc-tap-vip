# ZOPALISH V19.1 — INCREMENTAL REPAIR & COMPLETION REPORT (`17.0.0-master`)

- **OWNER_ACCEPTED:** `0`
- **Service URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Release Branch (`release/soft-aurora-zopa`) Code Commits:** `d560d34c59c9a005194b122c4bee967a1f1f7549` (V19.1 core), `781a4c3b548479df597554c9591c383849647a82` (WebAudio FFT AnalyserNode fix)
- **Production Branch (`main`) Merge Commits:** `fd3dc5a527ee94549e773b46043c9d5d92b3e9a9`, `8dd0c568cc461573072d489a8dc3e71bd2b99e53`
- **Health Endpoint (`https://zopalish.id.vn/health`):** `200 OK` -> `version: "17.0.0-master"`, `build_id: "LIQUID-GLASS-RELEASE-20261205-r1"`, `release_tag: "ZOPALISH-V19.1-20261205"`, `cloud_backend: "turso"`, `monetization_enabled: false`
- **Android Debug APK (`Zopalish-Android.apk`):** `7,039,246` bytes (`GRADLE_EXIT=0`, SHA-256 `8ECED07819B47F19E9FF4D7C6A56BB5EEB0EA0DEFF9671EB4EBB8D0DF0E6F767`)

## V19.1 Incremental Changes & Verification Summary
- **Official Zopa Mascot Branding:** Replaced Web logo (`ZopalishLogo.tsx`), favicon (`favicon-32.png`, `favicon.ico`), PWA manifest icons (`icon-192.png`, `icon-512.png`), and Android launcher mipmaps (`mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher*.png`, `AndroidManifest.xml`) from the official concept artwork without modifying user avatars or unverified 3D canvas geometry.
- **Real Liquid Glass Audio Visualizer:** Added 16-band WebAudio `AnalyserNode` (`fftSize=512` in `melodyPlayer.ts`, `MediaElementAudioSourceNode` for local `vinyl` audio in `LiquidAudioVisualizer.tsx`). Cross-origin YouTube/TTS tracks display an explicit honest non-FFT notice (`[data-liquid-visualizer="unsupported-cross-origin"]`) instead of fake animation.
- **Exam Bank Repair & CEFR Honesty:** Repaired open-ended rubrics (`18` `APTIS writing/speaking` DB rows + `1,353` embedded open-ended prompts across `omni_english.db`, `ultra_exam_bank.sqlite`, `aptis_practice.sqlite`), flagged `66` incomplete Reading sets in `ultra_exam_bank.sqlite` as `incomplete_needs_stimulus`, and excluded quarantined/incomplete sets in `/api/v17/cefr/matrix` (`IELTS: 309`, `TOEIC: 306`, `APTIS: 287`, `CAMBRIDGE: 116`).
- **Smart Classroom & AI Tutor Upgrades:** Added cloud-LLM grounded exam generation (`generate_grounded_exam_questions_ai` with doc-ID validation + deterministic offline fallback returning `generation_engine`) and sanitized multi-turn `history` support in `ai_engine.tutor_answer` (`/api/ai/tutor`).
- **Automated & Live Checks:** `tsc -b && vite build` (`NPM_BUILD_EXIT=0`), `9/9` Python regression/eval/security suites (`TOTAL_FAILED=0`, `0` secrets/PII), `verify_live_prod_delta.py` (`LIVE_VERIFY_EXIT=0`), and live Chromium QA on `https://zopalish.id.vn/` (reacting 16-band FFT verified across frames, honest YouTube notice, CEFR counts, Smart Classroom load).
- **Remaining Blocker (`3D Mascot .glb`):** Blender is not installed (`C:\Program Files\Blender Foundation` missing) and external Image-to-3D `.glb` generators are blocked behind interactive login/CAPTCHA/payment; existing production 3D dolphin remains preserved untouched until owner supplies/approves a real `.glb`.
- **Google Drive Sync (Sanitized Assets & Reports Only):** Synced inside confirmed root `15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL` (`IMAGES`: `1dKiDQNr8N9KD4qj9xQ31SlgJ6UbDYh9R`, `IMPORT_EXPORT`: `12m3yyzrfAO6uv6v_5V_dzYdkKDCedUTm`). Zero student PII, grades, credentials, or user databases uploaded.
