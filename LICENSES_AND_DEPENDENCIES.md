# Zopalish Licenses & Dependencies Inventory (Master V4.2)

## Open-Licensed Lexical & Multimedia Datasets

| Resource / Asset | Location | License | Attribution / Requirement |
|---|---|---|---|
| OVDP TudienAnhViet (`anhviet.txt`, `103,586` headwords) | `.cache/lexical_sources/anhviet.txt` -> `data/vocab_vi_overlay.sqlite` | **GPL-3.0** | Free Software Foundation GPL-3.0; `source_license='GPL-3.0'` preserved per row; automatic open-dictionary matches remain tagged separately from human verification. |
| Tailwind CSS Browser Bundle (`tailwindcss.js`) | `web_portal/vendor/tailwindcss.js` | **MIT** | Tailwind Labs Inc. |
| Lucide Icons (`lucide.min.js`) | `web_portal/vendor/lucide.min.js` | **ISC** | Lucide Contributors |
| Chart.js v4.4.4 (`chart.umd.min.js`) | `web_portal/vendor/chart.umd.min.js` | **MIT** | Chart.js Contributors |
| Practice Photographs (`coffee.png`, `chelsea.png`, `brick.png`, `grass.png`) | `web_portal/assets/v05/photos/` | **CC0-1.0** | Credited in `web_portal/assets/master-practice/photos.json` (scikit-image / CC0Textures / linolafett). |
| V4.3 Real Scene Photographs (`36` photos across workplace, academic, transport & community settings) | `web_portal/assets/v43-photos/*.jpg` / `.png` | **CC0 / Public Domain / CC-BY** | Acquired via Wikimedia Commons & Openverse APIs (`license_ok` filter rejecting NC/ND); full per-photo creator, license & `source_url` recorded in `web_portal/assets/v43-photos/photos_manifest.json`. |
| Astronaut Practice Photograph (`astronaut.png`) | `web_portal/assets/master-practice/astronaut.png` | **Public Domain (NASA)** | Credited in `web_portal/assets/master-practice/photos.json`. |
| V4.3 Microsoft Edge Neural Speech Tracks (`80` UK/US/AU English MP3s) | `web_portal/assets/v43-speech/*.mp3` | **Synthetic Neural Speech** | Synthesized via `edge_tts` (`en-GB-SoniaNeural`, `en-GB-RyanNeural`, `en-US-JennyNeural`, `en-US-GuyNeural`, `en-AU-NatashaNeural`), explicitly labeled `audio_provenance="synthesized_speech_neural_edge"` in `web_portal/assets/v43-speech/speech_manifest.json`. |
| Windows SAPI Synthesized Speech Recordings | `web_portal/assets/v42-speech/*.wav`, `web_portal/assets/toeic-speaking/*.wav`, `web_portal/assets/cambridge-speaking/*.wav`, `web_portal/assets/aptis-audio/` | **Original / Synthetic Speech** | Explicitly labeled `audio_provenance="synthesized_speech_sapi"` (Microsoft System.Speech); never misrepresented as official exam audio. |
| Project Gutenberg Literary Classics (storybooks) | `data/omni_english.db` (`immersion_stories`) | **Public Domain** | Attribution preserved per story record. |
| Rights-Unverified Drive & Private Audio Staging | `data/resource_registry.sqlite`, `.cache/private-audio-v2/`, `incoming_resources/` | **`rights_unverified`** | Held strictly at `publication_eligible = 0`; excluded from `Dockerfile` and public routes; `Teacher Trần Đức Lâm` attribution preserved on `SRC-04..SRC-07`. |

## Python Runtime Dependencies (`requirements.txt`)
- `fastapi`, `uvicorn`, `pydantic`, `httpx`, `aiosqlite`, `websockets`, `python-multipart`, `python-dotenv`, `edge-tts`, `requests`.
