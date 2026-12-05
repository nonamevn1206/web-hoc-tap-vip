# ZOPALISH V19.2 — REMAINING BLOCKERS COMPLETION REPORT (`17.0.0-master`)

- **OWNER_ACCEPTED:** `0` (Production 3D mascot preserved untouched pending owner review & approval of V19.2 candidate renders + preview video)
- **Service URL:** `https://zopalish.id.vn/`
- **GitHub Repository:** `https://github.com/nonamevn1206/web-hoc-tap-vip`
- **Release Branch (`release/soft-aurora-zopa`) Code Commits:**
  - `b0d04efd18b18e3e01840fb33f40be581f019568` (V19.2 core: exams audit + 66 Aptis fixes, listening audio endpoint, 4 PD vocals, Classroom LLM telemetry, Blender pipeline)
  - `abcd26d138a83e7af9c7732920ed54dfe9290360` (Linux Edge-TTS timeout + `_synthesize_gtts_http` fallback hotfix)
  - `11fd70c19f857798faa9d981f5ed5c317f8bdd59` (`Layout.tsx` 1024px topbar compaction + `MusicStudioPage.tsx` `local_audio_url` forwarding fix)
- **Production Branch (`main`) Merge Commits:** `6f72db6a404b0d0f20722f8b5306d5c6d24cdbb6`, `b4c06395b8eb2fac809ce5e68b5e78eaa50b79ef`, `a5cee5ffac0f96c84f79bd58be10e5a3897638e3`
- **Health Endpoint (`https://zopalish.id.vn/health`):** `200 OK` -> `version: "17.0.0-master"`, `build_id: "LIQUID-GLASS-RELEASE-20261205-r1"`, `release_tag: "ZOPALISH-V19.2-20261205"`, `cloud_backend: "turso"`, `monetization_enabled: false`
- **Android Debug APK (`E:\Zopalish_ULTRA\Zopalish-Android.apk`):** `7,039,246` bytes (`SHA256=8ECED07819B47F19E9FF4D7C6A56BB5EEB0EA0DEFF9671EB4EBB8D0DF0E6F767`; `MainActivity.kt` `DEFAULT_SERVER_URL = "https://zopalish.id.vn/"`)

## V19.2 Verification Summary (Incremental Over V19.1)

1. **Mascot 3D Pipeline (Staging Only — Awaiting Owner Review):**
   - Installed official Blender `4.2.9 LTS` portable (`E:\Zopalish_Tools\blender-4.2.9-windows-x64\blender.exe`) and open-source Image-to-3D `TripoSR` (`E:\Zopalish_Tools\TripoSR`, CUDA `2.5.1+cu121` on RTX 3050, ran cleanly at `28,857` verts).
   - Built sculpted Pixar-grade Zopa `.glb` in Blender (`E:\Zopalish_ULTRA\scripts\build_zopa_v19_2_blender.py`, `BLENDER_BUILD_EXIT=0`): `E:\Zopalish_ULTRA\assets_staging\zopa_v19_2_candidate.glb` (`7,786,452` bytes, `10` bones, `6` NLA clips, `5` accessories), `E:\Zopalish_ULTRA\assets_staging\zopa_v19_2_preview.mp4` (`368,819` bytes), and `5` studio renders in `E:\Zopalish_ULTRA\assets_staging\renders\`.

2. **Exams Deep Audit, 66 Reading Repair & Live Listening Audio:**
   - Genuinely rebuilt all `66` `incomplete_needs_stimulus` Aptis Reading sets with unique `people`, `paragraphs`, `headings`, and `21` items across Parts 1–4 (`GET /api/exams/200387` -> `200 OK`, `21` questions), quarantined `19` truly broken legacy sets, verified `97/97` exam images on disk (`MISSING_IMAGES: 0`), and audited verified counts (`IELTS: 291`, `TOEIC: 306`, `APTIS: 352`, `CAMBRIDGE: 115`; plus `63` `SCHOOL` sets in `omni_english.db`).
   - Implemented transcript-matched `GET /api/exams/listening-audio/{exam_id}` (`X-Exam-Audio-Matched: transcript`) with Linux Edge-TTS timeout + `_synthesize_gtts_http` fallback. Live `https://zopalish.id.vn` returned `200 OK audio/mpeg` on exam `12` (`206,928` B), exam `216` (`161,712` B), and exam `200001` (`206,928` B).

3. **Music / Video Real PD Vocals & Live Sync QA:**
   - Seeded `4` legal Public Domain real-human-vocal recordings (`90` total tracks, `9` `VERIFIED_SYNCED`): `America the Beautiful (Choral Vocal)` (`112s`), `Auld Lang Syne (Real Acoustic Vocal)` (`182s`), `Danny Boy (1917 Historic Vocal)` (`217s`), `Over There (1918 Archival Vocal)` (`178s`). All 4 verified `200 OK` (`>500KB`) on live prod.
   - Live Chromium QA (`Playwright`): `"America the Beautiful (Choral Vocal)"` played full `112,520 ms` track (`adapter: vinyl`, `16`-bar `[data-liquid-visualizer="live-fft"]` active), forward seek (`32,500 ms` -> `activeLineIdx: 3`) & backward seek (`14,500 ms` -> `activeLineIdx: 1`) reported `errMs: 0` (`p50ErrMs: 0, p95ErrMs: 0, maxErrMs: 0`), and near-end seek (`111,000 ms`) settled cleanly at `112,520 ms` (`paused`). `"Shape of You"` (`adapter: youtube`) reported `durationMs: 263,241`, `errMs: 0`, `maxErrMs: 0`.

4. **Classroom & Cloud AI Live Production Verification:**
   - Live script `verify_live_v19_2_classroom_and_ai.py` (`CLASSROOM_E2E_EXIT=0`): Teacher & Student auth, create class (`classroom_id: 8`), join, upload 2 docs, 2 multi-prompt AI exam generations returning `generation_engine: "cloud_llm_partial"`, `ai_provider: "Groq (openai/gpt-oss-20b)"`, `3/6` & `4/10` Cloud LLM questions with deterministic backfill (`distinct_source_docs: 2`), exam start/autosave/submit (`objective_score: 10.02`) + teacher grade (`9.8`), QR check-in, oral draw + score (`9.2`).
   - Live Chromium `#classroom` QA: registered Teacher (`Ms. Linh Teacher QA`), created `V19.2 Live Chromium QA Class` (`ZOP-297F36`), verified topbar bounding boxes at `1024x900` (`navRect: [378..551]`, `searchRect: [627..699]`, `overlapNavSearch: false`, `gapPx: 76`) and `1440x900` (`overlapNavSearch: false`, `gapPx: 8`).

5. **Google Drive Sync (Official Root `15Fk8kW16QzOkBsgxHjcy4PHkcj6fZIEL` Only):**
   - `IMAGES` (`1dKiDQNr8N9KD4qj9xQ31SlgJ6UbDYh9R`): `zopa_front.png` (`1srAP4LkQ7UGTcld-CqpoFH0hoju9VptF`), `zopa_side.png` (`1AEQOdqvrDKRx7SXVYu1bxyTbBaMVP9Vh`), `zopa_back.png` (`1OFuGNNQugn7Tc01J0jDk8yf-uaF0brZV`), `zopa_3quarter.png` (`1FWPc4oJXqVKJb9zB_VAlJOK5c5_8X61D`), `zopa_accessories_showcase.png` (`1jT1nHld9WjdRYnWoOqzveVRBQpT11XBk`).
   - `ANIMATIONS` (`1zjBVzehLon8FOT4bHUsENC9M1uVTXF9S`): `zopa_v19_2_candidate.glb` (`1O9ImJbJed_77_9aaZcAYYWIMnWGfzj3C`), `zopa_v19_2_preview.mp4` (`1mzx7Hyftivcrk_vG466g_Fb8xzpMUhqr`).
   - `IMPORT_EXPORT` (`12m3yyzrfAO6uv6v_5V_dzYdkKDCedUTm`): `RELEASE_REPORT.md` (`1I20OoLbv3vzN66e1UtKCqF6DEhT-VLdp`).
