# Third-Party Licenses & Attributions

Zopalish's original source code is licensed under the [MIT License](LICENSE). Bundled third-party libraries, HTML5 games, and open datasets retain their respective upstream licenses listed below.

For the full Python, npm, Android Gradle, and media file inventory, see:
- [`docs/DEPENDENCY_LICENSE_SBOM.md`](docs/DEPENDENCY_LICENSE_SBOM.md)
- [`LICENSES_AND_DEPENDENCIES.md`](LICENSES_AND_DEPENDENCIES.md)
- [`docs/v24_reports/GAME_LICENSE_MANIFEST.json`](docs/v24_reports/GAME_LICENSE_MANIFEST.json)

---

## 1. Bundled HTML5 Games (19 Verified Games)

All bundled games live in `frontend_next/public/games/` (with a matching `LICENSE` file in each folder) and run inside a sandboxed opaque-origin iframe.

| Game ID | Genre | Author / Maintainer | Upstream / Source | Commit / Tag | License |
|---|---|---|---|---|---|
| `hellshard` | Action Roguelite | JAYNUS & OpenGameArt CC0 (Ansimuz) | <https://github.com/JaynusHUB/hellshard> | `3385d9c84c13d977c6b842c57d917939cd1e1677` | MIT (Code) + CC0 Art |
| `infernal_ascent` | Action RPG | John VonDrashek | <https://github.com/JohnVonDrashek/dungeon-crawler-now> | `c64ee3c6247eafd9f0efa09403b111a6925232c7` | MIT |
| `embervale` | Interactive Story | Nicholas Aryel Ferreira | <https://github.com/NicholasAryelFerreira/embervale> | `4f6f53f4f847118ba58e478e5edb0ba930d048ec` | MIT |
| `rapscallion` | Card Battle | ilhamnurdin99 | <https://github.com/ilhamnurdin99/dungeon-cards> | `cb8d7c71867abd35c5f47381d7cea5539309b408` | MIT |
| `hexgl` | 3D Sci-Fi Racing | Thibaut Despoulain (BKcore) | <https://github.com/BKcore/HexGL> | `6addc95a2fce3bf05f4d751823cc054c61a16d68` | MIT |
| `server_survival` | 3D Cloud Defense | pshenok & Contributors | <https://github.com/pshenok/server-survival> | `b248804ec9169e99c5b50c2ae5cda52ef20b6666` | MIT |
| `astray` | 3D Marble Maze | Rye Terrell (wwwtyro) | <https://github.com/wwwtyro/Astray> | `d3c4f61f2cbbe35752fbfa205f85a41d7f9fe0f0` | Unlicense (Public Domain) |
| `tower_bloxx` | City Tower Arcade | iamkun & Contributors | <https://github.com/iamkun/tower_game> | `c6fa84afe179b661fa71cf7cc8788d0c47ca2875` | MIT |
| `radius_raid` | Neon Space Shooter | Jack Rugile | <https://github.com/jackrugile/radius-raid-js13k> | `361ab5166570cfc8a29a4fc15c9afba566117b66` | MIT |
| `chess_ai` | Board Strategy | Lauri Hartikka | <https://github.com/lhartikk/simple-chess-ai> | `665606d574ba83a7f958121bd7c58903f162f902` | Apache-2.0 |
| `puzzle_2048` | Tile Strategy | Gabriele Cirulli | <https://github.com/gabrielecirulli/2048> | `478b6ec346e3787f589e4af751378d06ded4cbbc` | MIT |
| `t_rex_runner` | Dino Runner | Wayou & Chromium Authors | <https://github.com/wayou/t-rex-runner> | `wayou-trex-bsd3` | BSD-3-Clause |
| `javascript_tetris` | Classic Block Stack | Jake Gordon | <https://github.com/jakesgordon/javascript-tetris> | `jakesgordon-tetris-mit` | MIT |
| `retro_highway` | Retro Racing | Jake Gordon | <https://github.com/jakesgordon/javascript-racer> | `jakesgordon-racer-mit` | MIT |
| `tower_platformer` | Tower Platformer | Jake Gordon | <https://github.com/jakesgordon/javascript-tower-platformer> | `jakesgordon-tower-mit` | MIT |
| `zopa_sky_voyage` | Word-Gate Flyer | Zopalish Studio | <https://github.com/nonamevn1206/web-hoc-tap-vip> | `zopalish-v25-8-native` | MIT (Project-owned) |
| `zopa_wordle_quest` | 5-Letter Word Puzzle | Zopalish Studio | <https://github.com/nonamevn1206/web-hoc-tap-vip> | `zopalish-v25-8-native` | MIT (Project-owned) |
| `zopa_match3_reef` | Match-3 Puzzle | Zopalish Studio | <https://github.com/nonamevn1206/web-hoc-tap-vip> | `zopalish-v25-8-native` | MIT (Project-owned) |
| `zopa_bubble_words` | Arcade Bubble | Zopalish Studio | <https://github.com/nonamevn1206/web-hoc-tap-vip> | `zopalish-v25-8-native` | MIT (Project-owned) |

### Explicitly Excluded Copyleft Games
- `hextris` — **GPL-3.0** (excluded due to copyleft incompatibility)
- `clumsy_bird` — **GPL-3.0** (excluded due to copyleft incompatibility)

---

## 2. Open Lexical, Literary & Media Datasets

| Dataset / Asset | Location | License | Notes |
|---|---|---|---|
| OVDP TudienAnhViet (`anhviet.txt`) | `data/vocab_vi_overlay.sqlite.gz` | **GPL-3.0** | Stored strictly as a separate read-only SQLite data overlay with per-row `source_license='GPL-3.0'`; not linked into core code or the frontend bundle. |
| Project Gutenberg Literary Classics | `data/omni_english.db` (`immersion_stories`) | **Public Domain** | Attribution preserved per story record. |
| Wikimedia Open Knowledge References | Simple English Wikipedia, Wiktionary, Wikiversity, Wikibooks | **CC BY-SA 4.0** | Educational reference attribution preserved in app legal notices (`LegalComplianceModal.tsx`). |
| V4.3 Real Scene Photographs (36 images) | `web_portal/assets/v43-photos/` | **CC0 / Public Domain / CC BY / CC BY-SA** | Creator, license, `source_url`, and SHA-256 recorded in `web_portal/assets/v43-photos/photos_manifest.json`. NC/ND licenses excluded. |
| Practice Photographs (`v05`, `master-practice`) | `web_portal/assets/v05/`, `web_portal/assets/master-practice/` | **CC0-1.0 / Public Domain (NASA)** | Credited in `web_portal/assets/master-practice/photos.json`. |
| Synthetic Speech Audio (`v43-speech`, `v42-speech`, `aptis-audio`, etc.) | `web_portal/assets/*-speech/` | **Synthetic Neural / SAPI TTS** | Explicitly labeled `synthesized_speech_neural_edge` / `synthesized_speech_sapi`; never misrepresented as official exam audio. |

---

## 3. Software Dependencies (SBOM)

See [`docs/DEPENDENCY_LICENSE_SBOM.md`](docs/DEPENDENCY_LICENSE_SBOM.md) for the complete versioned table of:
- **Python backend (`requirements.txt`):** MIT, BSD-3-Clause, Apache-2.0, Unlicense (`yt-dlp`, optional/default-disabled), LGPL-3.0-only AND MIT (`edge-tts`).
- **Frontend (`frontend_next/package.json`):** MIT, ISC, Apache-2.0 (`react`, `react-dom`, `framer-motion`, `lucide-react`, `three`, `phaser`, `tesseract.js`, `vite`, `tailwindcss`, `typescript`).
- **Android (`android_app/app/build.gradle.kts`):** Apache-2.0 (`androidx.*`, `com.google.android.material`).
