# Zopalish V5.3 — Audio & Media Integrity Report

- **Audit Mode**: `in_process_TestClient`
- **Backend Build ID**: `AURORA-FINAL-20261204-r1`
- **CORS `http://127.0.0.1:8090` Check**: `Allow-Origin=http://127.0.0.1:8090`, `Allow-Credentials=true`
- **Broken Local Audio Files**: `0`

## 1. Disk Audio & V5.3 Art Inventory
- Local audio files under `web_portal/assets/`: **211 / 211** valid (`>= 1 KB`, readable MP3/WAV headers, total **47.25 MB**), broken: **0**
- Studio illustrations under `web_portal/assets/v53-art/`: **14 / 14** present and valid
- `v5_verified_stories` (`data/ultra_curriculum.sqlite`): **12 / 12** stories mapped to verified `/assets/v53-art/story_*.jpg` files

## 2. Database Audio Audit
| Database | Exam Sets | Quarantined (JSON) | Listening/Mixed Sets | Unique Local Audio URLs | Valid Files | Broken Files | Audio-less Listening |
|---|---:|---:|---:|---:|---:|---:|---:|
| `omni_english.db` | 314 | 11 | 45 (45 TTS-transcript) | 0 | 0 | 0 | 0 |
| `ultra_exam_bank.sqlite` | 1032 | 0 | 439 | 124 | 124 | 0 | 0 |
| `aptis_practice.sqlite` | 32 | 0 | 3 | 64 | 64 | 0 | 0 |

### Supplementary Tables (`omni_english.db`)
- `music_tracks`: **82** tracks (`with_youtube_id=82`, `with_lyrics=82`)
- `podcasts`: **83** episodes (`with_youtube_id=83`, `with_transcript=83`)
- `vocab`: **261470** entries (`audio_uk_url=70`, `audio_us_url=5`; dynamic `/api/audio/word/{word}` synthesizes + caches UK/US speech for all 261k+ words)
- `v05_media`: **25** verified items (`audio_valid=21`, `audio_broken=0`)
- `listening_items` table present: `False`
- Quarantine records: `content_quarantine=11`, `v05_quarantine=1`

### Note on `aptis_practice.sqlite` Listening Sets
- All 3 Listening sets (`id=536`, `id=537`, `id=100026`) have verified local audio files on disk (`1` MP3 on `536`, `20` MP3/WAV recordings on `537`, `1` WAV on `100026`). Previously `id=537` had `content.audio_url=None` because tracks lived solely in `content.recordings`; `_normalize_exam_listening_media` now exposes both `content.recordings` and `content.audio_url` across all sets.

## 3. Listening API Normalization & Live TTS/Word Probes
- Active exams in `/api/exams`: **686** total, **228** Listening/Mixed
- Listening/Mixed sets normalized with matching `content.recordings` & `question.task`: **228 / 228** (`failures=0`)
- Static exam audio URLs verified HTTP 200 + valid audio header: **129** valid, **0** bad
- `Aptis Authentic Suite 09 · Listening` (`id=300160`): `recordings=4`, `max_plays=2`
- `Aptis V4.3 Suite 09 · Neural Listening` (`id=400132`): `recordings=4`
- `POST /api/exams/merged` (`[12, 13]`): `recordings=2`
- Verified stories API (`/api/immersion/stories`): **12 / 12** returning `/assets/v53-art/*.jpg`

| Probe | Accent | HTTP Status | Result | Source |
|---|---|---:|---|---|
| `/api/audio/word/schedule` | UK | 200 | mp3:8358 | `disk-cache` |
| `/api/audio/word/schedule` | US | 200 | mp3:8695 | `disk-cache` |
| `/api/audio/word/accommodation` | UK | 200 | mp3:10993 | `disk-cache` |
| `/api/audio/word/accommodation` | US | 200 | mp3:10656 | `disk-cache` |
| `/api/audio/tts` | UK | 200 | mp3:19872 | `disk-cache` |
| `/api/audio/tts` | US | 200 | mp3:18864 | `disk-cache` |
