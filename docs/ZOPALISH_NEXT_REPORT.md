# Zopalish V5.3 — Zopalish Next Verification Report

- **Target Release:** `V5.3-20261204-r1` (`Zopalish Next` React + TypeScript + Vite SPA + FastAPI Unified Backend)
- **Backend URL:** `http://127.0.0.1:8089` (`build_id: V5.3-20261204-r1`, `MONETIZATION_ENABLED=false`)
- **Zopalish Next URL:** `http://127.0.0.1:8090` (proxying `/api` & `/assets` to `127.0.0.1:8089`)
- **Legacy Port 8088:** Untouched

---

## 1. Automated Verification Matrix

| Suite / Gate | Command | Result | Key Metrics Observed |
|---|---|---|---|
| **TypeScript & Vite Production Build** | `npx tsc --noEmit` & `npm run build` (`frontend_next`) | **PASS (0 errors)** | `dist/index.html` built cleanly (`1,277 B`) with `base: './'` |
| **V5.3 Next Acceptance** | `scripts/test_v53_next_acceptance.py` | **PASS (8 / 8)** | `build_id=V5.3-20261204-r1`, CORS `http://127.0.0.1:8090` (`Allow-Credentials=true`), Aptis `300160` & `400132` normalized (`4` recordings each, all HTTP 200), TOEIC Part 1 unique photos (`15`: 2, `214`: 6) & Part 2 `23` (`30` Qs, `0` photos), `14/14` `/assets/v53-art/*.jpg` HTTP 200, UK/US TTS (`24,624 B` / `23,328 B`) & word audio (`8,358 B` / `8,695 B`), `exam_sessions` + `game_saves` guest isolation, `:8090` `#root` + `/api/*` & `/assets/v53-art/*` proxy |
| **`:8089/next/` Subpath Mount** | `GET http://127.0.0.1:8089/next/` | **PASS (HTTP 200)** | HTML (`#root`) + `./assets/index-*.js` (`231,300 B`, HTTP 200) + `./assets/index-*.css` (`69,618 B`, HTTP 200) |
| **V5.2 Regression Gates A–L** | `scripts/test_v52_regression_gates.py` | **PASS (12 / 12)** | `143` Part 1 photo Qs checked (`0` mismatches), `28` unique `omni_english.db` Part 1 photos (`0` duplicates), `235` Part 2 Qs (`3` options, `0` photos), `25` quarantined IDs returning `404`, `180` Sentence Builder prompts clean, Grade 1 Unit 1 intact, `82` Music tracks, `12/12` verified stories, guest isolation |
| **V5.0 Owner Acceptance** | `scripts/test_v50_acceptance.py` | **PASS (exit 0)** | `120` Sentence Builder prompts, `4` Odyssey quests, `4` Life scenarios, `124` DB sentences, `12` verified stories, TOEIC `15` & `214`, `game_saves` isolation |
| **V4.7 Owner Acceptance** | `scripts/test_v47_owner_acceptance.py` | **PASS (exit 0)** | Aptis CEFR (`A1:5, A2:5, B1:5, B2:150`), Cambridge Part 7 storyboards, YouTube SSRF & oEmbed guard, `/api/k12/curriculum` (`27.7 ms`), `8` game modes |
| **Educational Quality Gate** | `scripts/educational_quality_gate.py --strict` | **PASS (exit 0)** | `190/190` K12 units clean (`0` critical), `60/60` grammar modules, `124/124` game sentences, `12/12` verified stories |
| **TTS Audio Suite** | `scripts/test_v47_tts_audio.py` | **PASS (17 / 17)** | Word + sentence UK/US/VI/stream probes valid MP3/WAV (`>= 5,850 B`), warm cache `2.2–3.1 ms` |
| **Multi-User Isolation Suite** | `scripts/test_v47_multiuser_isolation.py` | **PASS (exit 0)** | Guest `g_*` cookie isolation, anti-spoof `client_uid`, concurrent exam attempts, HTTP `403` cross-user block, SRS isolation |
| **Production Package Gate** | `scripts/verify_production_package.py` | **PASS (exit 0)** | `6/6` SQLite DBs `integrity_check = ok`, `vendor_offline_bundle = true`, `12` eligible media dirs, `0` leaked secrets |
| **Audio & Media Integrity Audit** | `scripts/audit_v53_audio_and_features.py` | **PASS (exit 0)** | `211/211` disk audio files valid (`47.25 MB`), `14/14` `v53-art` JPGs, `228/228` active Listening/Mixed exams normalized, `129/129` static exam audio URLs HTTP 200 |
| **Static Syntax Verification** | `py_compile` & `node --check` | **PASS (exit 0)** | `33/33` `backend/*.py` clean; `27/27` `web_portal/js/*.js` + `sw.js` clean |

---

## 2. Live Headless Chromium CDP Findings (`http://127.0.0.1:8090`)

- **All 21 Routes Rendered Cleanly:** `#home`, `#roadmap`, `#preschool`, `#k12`, `#vocab_grammar`, `#pronunciation`, `#writing`, `#ielts`, `#toeic`, `#aptis`, `#cambridge`, `#music`, `#video`, `#stories`, `#podcasts`, `#games`, `#arena`, `#ai_tutor`, `#notebook`, `#achievements`, `#settings` all mounted inside `#root` with **0** `console.error`, **0** uncaught `Runtime.exceptionThrown`, and **0** HTTP 4xx/5xx responses.
- **Aptis Suite 09 Listening (`id=300160`):** Verified `ListeningRoom` renders `4` normalized recordings (`Track 1/4`, `0/2` play counter, `Part 1..4` tabs, speed controls `0.8x–1.25x`) — resolving the legacy blank left-pane crash.
- **TOEIC Part 1 & Part 2:** Verified `Thi thật (Strict)` / `Luyện tập (Practice)` toggle, real CC0 photographs (`office_meeting.jpg`, `cargo_harbor.jpg`), and `0` repetitive `[Ẩn chữ theo quy chế IIG]` placeholders.
- **Illustrated Story Reader & Game World:** Verified `story_willow_lantern.jpg` (`1264 px` wide) + bilingual paragraphs + comprehension quiz, and `Word Odyssey RPG` `<canvas>` (`760x340`, measured `58 FPS`).
- **Dark Theme Toggle:** Confirmed toggling theme adds `.dark` class onto `<html>`.

---

## 3. Known Caveats & Non-Blocking Findings

1. **Hardware / External Dependencies:** Physical microphone capture (`SpeakingRoom` `MediaRecorder`, `MusicStudio` `SpeechRecognition` shadowing) and live `GROQ_API_KEY` LLM grading remain `UNVERIFIED` / `PARTIAL` in the offline headless isolated preview (local deterministic fallbacks remain operational).
2. **Final Owner Acceptance:** Pending owner interactive walkthrough on `http://127.0.0.1:8090` and `http://127.0.0.1:8089` before production deployment.
