# Zopalish V5.6 — Music P0 Timing Audit & Repair Report

- **Audited At (UTC):** `2026-12-04T12:43:33.780220+00:00`
- **Backup File:** `data/backups/music_tracks_pre_v56.json` (`created_new`)
- **Total Tracks Audited & Normalized:** `82`
- **Total Lyric Lines Normalized:** `3205`
- **Instrumental Gaps (> 8,000 ms) Detected:** `130`
- **Invariant Failures (`0 <= start_ms < end_ms <= duration_sec * 1000`):** `0`

## Review State Breakdown (Honest Classification)

| Review State | Timing Source | Track Count | Notes |
|---|---|---:|---|
| `verified_reference` | `manual_calibrated_v56` | 1 | Manually verified against stream clock (`Perfect` id=1) |
| `auto_normalized_needs_review` | `lrc_imported_end_normalized` | 81 | Monotonic `end_ms` synthesized; stream offset unverified |

## Verified Reference Track(s)

- **#1 Perfect — Ed Sheeran** (`youtube_id=kPhpHvnnn0Q`, `duration=263s`): Line 1 starts at `2800 ms` (`2.80s`), ends `9950 ms`; final line ends `245730 ms`; `global_offset_ms=0` (shifted `-17720 ms` from MV 20.52s intro to align with 04:23 official lyric stream).

## Pre-Repair Findings & Anomalies

- Pre-repair tracks lacking `end` / `end_ms`: **82 / 82**
- Track #1 (`Perfect`, `kPhpHvnnn0Q`, `263s`): previously used MV timestamps starting at `20.52s` (~17.7s late).
- Track #52 (Smells Like Teen Spirit, hTWKbfoikeg, dur=278s): clamped 3 line(s) extending beyond duration_sec=278s; marked `auto_normalized_needs_review`.

## Known Precision Limits & Honest Capabilities

- **YouTube IFrame API Polling Precision (~200–250 ms):** `YT.Player.getCurrentTime()` updates asynchronously across the iframe postMessage bridge with ~200–250 ms quantization/jitter. Using `requestAnimationFrame` against the player's own clock prevents cumulative timer drift, but sub-100 ms precision is not claimed for YouTube playback.
- **Word-Level Timing (`has_word_timing: false`):** None of the 82 tracks have genuine per-word `words_ms` timestamps yet. Word-level karaoke highlight is disabled unless `words_ms` is present (clean line-level Apple Music Lyrics presentation is used instead).
- **Unverified Tracks:** The 81 `auto_normalized_needs_review` tracks have guaranteed monotonic `0 <= start_ms < end_ms <= duration_sec * 1000`, but may have recording/edition intro offsets until calibrated via the Calibration Editor (`PUT /api/immersion/music/{track_id}/timing`).
