# Database Licenses & GPL-3.0 Corresponding Source Notice

This directory contains SQLite databases shipped with **Zopalish** (`https://github.com/nonamevn1206/web-hoc-tap-vip`). Each file retains its own data license and provenance metadata. Core Zopalish application code (`backend/`, `frontend_next/src/`, `cloudflare/`, `android_app/`, `scripts/`) is licensed separately under the root **[MIT License](../LICENSE)**.

---

## Inventory of `data/` SQLite Databases

| File | Contents | License / Provenance | Redistribution Notes |
|---|---|---|---|
| `vocab_vi_overlay.sqlite.gz` | Vietnamese lexicon overlay (`173,761` grouped senses & `vocab_vi_repairs` sourced from OVDP / Free Vietnamese Dictionary Project `anhviet.txt`) | **GPL-3.0-only** ([`../LICENSES/GPL-3.0-only.txt`](../LICENSES/GPL-3.0-only.txt)) | Strictly isolated as a separate read-only data file (`source_license='GPL-3.0'` preserved per row). **Not** linked into the frontend bundle or core MIT source code. |
| `omni_english.db` | Core English vocabulary (`261,470` entries), grammar modules, IPA, study guides, Public Domain Project Gutenberg storybooks (`56` `pg-*` works) + `20` original Zopalish stories, `83` BBC Learning English public RSS episode links/summaries, `2,950` YouTube video metadata pointers, and `90` `music_tracks` (`8` PD/Original Karaoke + `82` commercial YouTube-embed-only entries with **lyrics redacted**). | **Mixed: Original / Public Domain / Embed Metadata Only** | Commercial song lyrics are purged (`lines: []`, `review_state='rights_redacted_commercial'`). BBC podcast audio streams directly from official BBC URLs. |
| `ultra_curriculum.sqlite` | Preschool phonics/themes, K-12 units, sentence transformations, grammar drills, Writing Academy, `12` original curated stories, `30` verified video transcripts | **Zopalish Original / CC BY-SA references** | Educational curriculum authored for free, non-commercial study. |
| `ultra_exam_bank.sqlite` | `1,032` simulated practice exam sets (IELTS / TOEIC / Cambridge style) | **Original Practice / Simulated** | **Not** official ETS/IDP/Cambridge leaked papers. Clearly labeled as simulated practice in UI and API. |
| `aptis_practice.sqlite` | `32` simulated Aptis ESOL General practice sets | **Original Practice / Simulated** | **Not** official British Council exam papers. |
| `resource_registry.sqlite` | Metadata-only provenance catalog (`resource_sources`, `resource_items`, `resource_import_runs`) | **Metadata Only (`rights_unverified` items held at `publication_eligible = 0`)** | No third-party copyrighted documents are republished from this registry. |

---

## GPL-3.0 Corresponding Source Notice (`vocab_vi_overlay.sqlite.gz`)

In accordance with Sections 4–6 of the **GNU General Public License, Version 3.0** ([`../LICENSES/GPL-3.0-only.txt`](../LICENSES/GPL-3.0-only.txt)):

1. **Upstream Data Source:** The Open Vietnamese Dictionary Project (OVDP / *Free Vietnamese Dictionary Project*) — English–Vietnamese dictionary file `anhviet.txt` (originally distributed under **GNU GPL**).
2. **License Text Included:** Full verbatim GPL-3.0 text is bundled in [`../LICENSES/GPL-3.0-only.txt`](../LICENSES/GPL-3.0-only.txt).
3. **Isolation:** `vocab_vi_overlay.sqlite.gz` is loaded only at runtime by the backend as a read-only SQLite overlay (`PRAGMA query_only = ON`). It is never bundled into the React frontend (`frontend_next/dist/`), the Android APK source, or any proprietary binary.
4. **Inspection & Rebuild:** The SQLite schema and rows are directly inspectable with standard `sqlite3` CLI (`gunzip -kf data/vocab_vi_overlay.sqlite.gz && sqlite3 data/vocab_vi_overlay.sqlite ".schema"`). Any downstream redistributor modifying or redistributing this overlay file must retain the GPL-3.0 notice and per-row `source_license='GPL-3.0'` attribution.
5. **Corresponding Source Request / Removal:** To request archival import scripts or report any licensing concern, contact `legal@zopalish.id.vn` or open a private report via GitHub Security Advisories (24–72 hour SLA).
