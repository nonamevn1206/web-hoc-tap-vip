# ZOPALISH ULTRA — MULTIMEDIA FINAL AUDIT (Aurora Upgrade)

**Scope:** Long-Form Illustrated Story Library (`StoryLibraryPage.tsx` + `scripts/expand_story_library_complete.py`), Apple Music Lyrics Studio (`MusicStudioPage.tsx`), and Video & Podcast Studio (`VideoPodcastPage.tsx`).

---

## 1. Verified Multimedia Content Inventory (SQLite & Disk Snapshot)

| Module | Source Table(s) | Verified Count | Total Words / Lines | Breakdown & Honest Status |
|---|---|---:|---:|---|
| **Story Library (Total)** | `ultra_curriculum.sqlite.v5_verified_stories` + `omni_english.db.storybooks` | **88** | **603,645 words** | `12` curated V5 bilingual stories (`1,939w`, untouched for strict quality gate) + `76` upgraded/expanded works in `storybooks` (`601,706w`). |
| **Story Artwork** | `web_portal/assets/story-covers/` + `web_portal/assets/v53-art/` | **76 SVGs** + **7 JPGs** | — | `19` unique 3:4 book cover SVGs + `57` 16:10 multi-scene chapter SVGs (`3` scenes per theme; `Walden` mapped to woodland cabin/pond/forest scenes — zero clock artwork). |
| **Music Studio** | `omni_english.db.music_tracks` | **82 tracks** | **3,205 lyric lines** | `1/82` (`ed-sheeran-perfect` *"Perfect"*) is **`verified_reference`**; `81/82` are **`auto_normalized_needs_review`** (timing boundaries repaired cleanly with `0` short lines `<900ms` and `0` overlaps). |
| **Video Studio** | `omni_english.db.videos` + `ultra_curriculum.sqlite.verified_video_transcripts` | **2,950 videos** | **42 pre-populated** + **30 cached metadata** | `42/2,950` have pre-populated `has_transcript = 1`; `30` catalog entries have fast cached metadata in `verified_video_transcripts`; remaining entries use live caption extraction or honest manual subtitle paste fallback. |
| **Podcast Studio** | `omni_english.db.podcasts` | **83 episodes** | — | All `83` episodes loaded via `/api/immersion/podcasts` with RSS native `<audio>` when available + Neural UK/US turn-by-turn TTS playback. |

### Story Library Breakdown by Category (`omni_english.db.storybooks`, 76 works)

| Category | Works | Total Words |
|---|---:|---:|
| Classic Novels | 16 | 190,161 |
| Fantasy & Adventure | 12 | 96,976 |
| Detective & Mystery | 10 | 132,508 |
| Preschool | 8 | 646 |
| Sci-Fi & Gothic | 7 | 83,769 |
| A2 Short Stories | 7 | 4,292 |
| A1 Graded Readers | 6 | 1,294 |
| Philosophy & Literature | 5 | 70,279 |
| Fables & Fairy Tales | 5 | 21,781 |

### Story Library Breakdown by CEFR (`omni_english.db.storybooks`, 76 works)

| CEFR | Works | Total Words |
|---|---:|---:|
| A1 (incl. Preschool + A1 Readers) | 14 | 1,940 |
| A2 | 7 | 4,292 |
| B1 | 9 | 34,616 |
| B2 | 22 | 200,946 |
| C1 | 20 | 295,700 |
| C2 | 4 | 64,212 |

*(Plus `12` intact `v5_verified_stories` across `A1–C1`, `1,939` words -> **88 total stories / 603,645 total words**.)*

---

## 2. Long-Form Story Reader & Artwork Integrity (`StoryLibraryPage.tsx`)

- **Authentic Public-Domain Long-Form Extraction (`scripts/expand_story_library_complete.py`):**
  - Parsed all `56` classic works from verified Project Gutenberg / GITenberg texts cached in `.cache/gutenberg_texts/`, stripping Gutenberg headers/footers, `Produced by...`, drop-cap pipes, and Table of Contents metadata.
  - Split each work along genuine chapter boundaries (e.g. *Walden*: `12` chapters, `17,148` words; *The Adventures of Sherlock Holmes*: `12` stories, `18,058` words; *Twenty Thousand Leagues under the Seas*: `10` chapters, `10,400` words; *Alice's Adventures in Wonderland*: `5` chapters, `4,248` words; *Anne of Green Gables*: `5` chapters, `4,015` words).
  - Expanded `6` `A1 Graded Readers` (`202–240w` each), added `8` illustrated `Preschool` stories (`76–88w` each), and added `6` original `A2 Short Stories` (`500–569w` each) alongside `Aesop's Fables` (`1,298w`).
- **Reader Experience & Zopa Integration:**
  - Crisp `--surface-paper` reading canvas (`backdrop-filter: none`) with Light / Sepia / Dark paper modes, `60ch / 70ch / 82ch` line width, and `S / M / L / XL` typography.
  - **Page-Turn animation mode** (3D-perspective slide honoring `usePrefersReducedMotion()`), **Continuous Scroll mode**, **Fullscreen reading**, **Sentence View**, **Bookmarks**, **Bilingual toggle**, and **Comprehension Quiz**.
  - **Raycast-style Dictionary Popover:** queries `/api/dictionary/word/{word}` (with `/api/vocab/lookup/{word}` fallback) for IPA UK/US, POS, CEFR, meanings, examples, UK/US audio playback, `+ SRS`, and Notebook save.
  - **Zopa & Audio Sync:** sets `zopaBus.setModuleContext('stories')`, emits `'story_read'` and `'answer_correct'` / `'answer_incorrect'`, syncs `zopaBus.setAudioPlaying(...)`, and registers `'story-library'` with `zopaAudio.registerExternalStopper`.

---

## 3. Apple Music Studio (`MusicStudioPage.tsx`)

- **Soft Aurora Glass Chrome & Stage:** Aurora glass top header and track selector strip; animated ambient stage artwork strictly gated to `isPlaying && !reducedMotion`.
- **5 Learning & Calibration Modes:**
  1. `Karaoke & Hát cùng` (`karaoke` + `Sing-Along` focus banner)
  2. `Điền từ` (`gapfill`)
  3. `Chép chính tả` (`dictation` with line playback, 0.75x slow neural TTS, reveal toggle, and LCS word-diff scoring)
  4. `Phát âm` (`shadow` with UK/US model toggle, live SpeechRecognition accuracy percentage, and mic pronunciation practice)
  5. `Căn chỉnh nhịp` (`calibrate` with 50-step Undo/Redo, Before/After Audition, Split/Merge, and persistent DB save)
- **Non-Overlapping Audio & Zopa Sync:** registers `'music-studio'` with `zopaAudio.registerExternalStopper`, sets `zopaBus.setModuleContext('music')`, syncs `zopaBus.setAudioPlaying(isPlaying)`, and emits `'music_listen'` / `'answer_correct'`.

---

## 4. Video & Podcast Studio (`VideoPodcastPage.tsx`)

- **Soft Aurora Glass Filters & High-Contrast Dark Theater Stage:** Aurora glass filter pills (`Tất cả CEFR`, `UK / US / AUS`, `#topic` tags) paired with the dark theater stage.
- **Graceful `transcript_unavailable` Handling:** catches missing transcripts and offline/rate-limited responses cleanly with HTTP 200 or safe local fallback, keeping the YouTube video player usable and offering manual English sentence paste without unhandled promise rejections.
- **Shadowing Comparison & Session History:** consent-gated `MediaRecorder` + WebAudio level meter with side-by-side playback speed selector (`0.75x`, `1.0x`, `1.25x`) comparing Native Audio vs Learner Recording, `.webm` download export, and real in-session recording history (cleanly revoking Blob URLs on exit).
- **Non-Overlapping Audio:** registers both `'video-studio'` and `'podcast-studio'` with `zopaAudio.registerExternalStopper` and syncs `zopaBus.setModuleContext` & `zopaBus.setAudioPlaying`.
