# Preschool, Story Library, K12 & Academic Media Audit

Generated at: `2026-12-05T03:59:36.464490+00:00`

## 1. Executive Summary (Verified Live via YouTube oEmbed & SQLite Audits)

| Domain | Records Audited | Verified Playable / Enriched | Honest Media Separation |
|---|---:|---:|---|
| Preschool Themes & Vocab (`ultra_curriculum.sqlite`) | 32 themes / 564 words | 564 illustrated SVG/inline cards | Ages 3–4, 4–5, 5–6 pathways |
| Preschool Videos (`preschool_videos`) | 104 total | 20 child-safe YouTube (`youtube-nocookie.com`) + 84 interactive slide lessons | Replaced adult `Daily English Conversation` clips; ZERO outbound YouTube links |
| Preschool Songs (`preschool_songs`) | 52 total | 25 genuine vocal YouTube songs + 27 WebAudio instrumental melodies | Strict separation: WebAudio melodies are NEVER labeled as vocal songs or `Verified Sync` |
| Stories (`v5_verified_stories` + `storybooks` + `preschool_stories`) | 193 total (12 + 76 + 105) | 10 stories with live-oEmbed verified adapted/read-aloud video | `Watch` tab enabled ONLY for verified stories; others honestly show `"Chưa có video chuyển thể chính thức"` |
| K12 Curriculum (`k12_verified_units`) | 190 total | Primary (1–5): 92 · Secondary (6–9): 48 · Highschool (10–12): 30 | Primary units aligned with kid-safe media only; zero university lectures inside Primary |
| Academic & Specialized Subjects (`ACADEMIC_MEDIA_COVERAGE.csv`) | 16 subjects (incl. CS, AI, Telecom, Physics, Math, Economics) | 16/16 live-oEmbed verified lectures | Served only in Secondary/Highschool/Academic track (`knowledge_topics`: 12) |
| Omni English Media Catalog (`omni_english.db`) | 2950 videos · 83 podcasts · 66 study guides | Audited cleanly | Used for K12/Academic alignment |
| Real Wildlife & Environment Library (`real_media_catalog.json`) | 19 verified items | Categories: `{"dolphin": 3, "animals": 10, "environment": 6}` | Served via `/api/media/real-library` |

## 2. Preschool 9-Theme Vocal & Educational Video Verification (`youtube-nocookie.com`)

All 20 `video-cat-*` entries in `preschool_videos` were replaced with live-oEmbed HTTP 200 verified child-safe videos covering:
- **Alphabet**: `kDdg2M1_EuE` (Super Simple Songs), `75p-N9YKqNo` (KidsTV123)
- **Phonics**: `BELlZKpi1Zs` (KidsTV123), `hq3yfQnllfQ` (ChuChu TV), `oDVAhDyHZaA` (Jack Hartmann CVC)
- **Counting**: `DR-cfDsHCGA`, `D0Ajq682yrA` (The Singing Walrus), `pZw9veQ76fo` (Super Simple Songs)
- **Animals**: `_6HzoUcx3eo` (Super Simple Songs), `t99ULJjCsaM` (KidsTV123), `XqZsoesa55w` (Pinkfong)
- **Colors/Shapes**: `zxIpA5nF_LY`, `TJhfl5vdxp4` (Super Simple Songs)
- **Weather**: `rD6FRDd9Hew`, `LFrKYjrIDs8` (Super Simple Songs)
- **Daily Routines**: `eUXkj6j6Ezw` (Dream English Kids), `wCio_xVlgQ0` (Super Simple Songs)
- **Action Songs**: `fPMjnlTEZwU` (Super Simple Songs), `h4eueDYPTIg` (ChuChu TV)
- **Nursery Rhymes**: `yCjJyiqpAuU` (Super Simple Songs)

## 3. Detailed CSV Reports
- [PRESCHOOL_SONG_SYNC_REPORT.csv](file:///E:/Zopalish_ULTRA/docs/PRESCHOOL_SONG_SYNC_REPORT.csv)
- [STORY_MULTIMEDIA_COVERAGE.csv](file:///E:/Zopalish_ULTRA/docs/STORY_MULTIMEDIA_COVERAGE.csv)
- [ACADEMIC_MEDIA_COVERAGE.csv](file:///E:/Zopalish_ULTRA/docs/ACADEMIC_MEDIA_COVERAGE.csv)
