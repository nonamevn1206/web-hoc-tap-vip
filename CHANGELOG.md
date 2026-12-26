# Changelog

All notable changes to **Zopalish** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [27.0.0] - 2026-12-26

### Added
- Canonical OSI **[MIT License](LICENSE)**, [`NOTICE`](NOTICE), [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md), [`GOVERNANCE.md`](GOVERNANCE.md), [`SUPPORT.md`](SUPPORT.md), [`CITATION.cff`](CITATION.cff), [`CHANGELOG.md`](CHANGELOG.md), and [`data/README_LICENSES.md`](data/README_LICENSES.md).
- Full verbatim license archive in [`LICENSES/`](LICENSES/) (`MIT`, `GPL-3.0-only`, `Apache-2.0`, `BSD-3-Clause`, `ISC`, `Unlicense`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`).
- Community health files: [`CONTRIBUTING.md`](CONTRIBUTING.md), verbatim Contributor Covenant v2.1 [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md), [`SECURITY.md`](SECURITY.md), `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md`, [`.github/CODEOWNERS`](.github/CODEOWNERS), and [`.github/dependabot.yml`](.github/dependabot.yml).
- MIT `LICENSE` files added to all 4 native Zopalish games (`zopa-bubble-words`, `zopa-match3-reef`, `zopa-sky-voyage`, `zopa-wordle-quest`) so 19/19 bundled game folders include explicit license files.
- Automated OSS & copyright CI gate [`scripts/verify_oss_compliance.py`](scripts/verify_oss_compliance.py) wired into [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

### Changed
- **Copyright Cleanup:** Redacted lyrics from all 82 commercial pop entries in `data/omni_english.db` (`music_tracks`), retaining official YouTube embed metadata only (`review_state='rights_redacted_commercial'`, `license_type='commercial_embed_only'`, `lines: []`) and ran `VACUUM` to purge freed SQLite pages. Retained full synced lyrics exclusively for the 8 verified Public Domain / Zopalish Original tracks.
- **UI & Motion:** Completed AIN Korea Sapphire / macOS Tahoe porcelain rail & dock redesign, mascot-free brand chrome, iOS 26 mobile Liquid Glass tab bar & scroll edges, and GPU-tuned motion transitions.
- **CI/E2E Alignment:** Replaced synthetic emails in `backend/smart_exam_discovery.py` with RFC 2606 `@example.org` / `@example.com` addresses; aligned `scripts/ci_e2e_chromium.py` with mascot-free SVG brand logo, compact iOS 26 header WCAG 2.2 AA touch targets, `KID_SAFE` default filter check, and `12+` age-gate confirmation dialog.
- **Legal SBOM Links:** Normalized `docs/DEPENDENCY_LICENSE_SBOM.md` links to portable repository-relative paths and updated `DATA_SOURCES.md` to match current database counts.

### Fixed
- `backend/server.py` (`_open_ro_conn`): Moved `PRAGMA temp_store = MEMORY`, `cache_size`, and `mmap_size` before `CREATE TEMP VIEW exam_sets` so SQLite does not drop the view covering `aptis_practice.sqlite` and `ultra_exam_bank.sqlite`.
- `backend/auto_storage_care.py`: Prioritized transient cache directories ahead of bulk TTS/OCR folders during cleanup candidate scanning.
- Aligned Zero-PII tests (`test_v24_3_zopacrawl.py`, `test_v24_9_media_and_oauth.py`, `test_storage_care_preservation.py`, `test_v16_music_sync.py`).

## [26.3.0] - 2026-12-08
- Added Guided Writing Studio (17 interactive IELTS Task 1 & Task 2 templates), IndexedDB draft persistence, Nemotron free-tier AI router with circuit breakers, runtime AI skills registry, and Cloudflare Workers edge parity.

## [25.8.0] - 2026-12-07
- Shipped local-first instant Android startup (zero Render cold-start splash), ZopaUpdate signed OTA manifest verification, Liquid Glass optical navigation, and unified media synchronization.

## [25.0.0] - 2026-12-07
- Retired legacy unverified games; shipped 19 verified MIT / Apache-2.0 / BSD-3-Clause / Unlicense HTML5 & native educational games inside opaque-origin sandboxed iframes with anti-cheat release gate.

## [24.9.0] - 2026-12-06
- Rebuilt Unified Media Clock, exact recording alignment, Zero-PII defaults (`ALLOW_THIRD_PARTY_OAUTH=false`, `ZOPACRAWL_ENABLED=0`, `MONETIZATION_ENABLED=false`), and automated secret/PII/rights CI scanning.
