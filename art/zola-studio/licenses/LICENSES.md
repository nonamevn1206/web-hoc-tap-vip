# ZOLA Studio Kit — Asset Provenance & Licenses

## 1. Visual Reference Photos (Scratch-Only, Not Redistributed to Runtime)
All photographic references used strictly for anatomical study during visual research (`scratch/zola_refs/`, `imported_to_runtime: false`):
- `R01_wikimedia_saola.png`: Saola (*Pseudoryx nghetinhensis*), Silviculture Research Institute / Wikimedia Commons archival photograph — used strictly for non-commercial reference inspection (horn sweep, white facial markings, dark dorsal stripe).
- `R02_wwf_face.jpg` & `R03_wwf_side.jpg`: WWF Vietnam / Saola Working Group field trap reference photographs — study reference only; NOT bundled into website, APK, or gallery exports.

## 2. Original Generated 2D Mascot & UI Assets (`art/zola-studio/`)
- Concepts (`concepts/concept_a_forest_scholar.png`, `concept_b_explorer.png`), Locked Master (`bible/master_reference.png`), 4-View Turnaround (`bible/model_sheet_turnaround.png`), Master alpha cutouts (`exports/2d/master/*`), 16 expressions (`exports/2d/expressions/*`), 11 poses (`exports/2d/poses/*`), 12 die-cut stickers (`exports/2d/stickers/*`), Icons (`exports/2d/icons/*`), Concept C vector emblem (`exports/2d/icons/zola_minimal_icon.svg`), and 10 multi-frame animated WebP/APNG clips & strips (`exports/animation/*`):
- Generated specifically for the Zopalish ZOLA mascot workspace via Antigravity `image-generator` and deterministic `ffmpeg` compositor pipelines.
- Commercial / IP status: Original project artwork for Zopalish Studio evaluation; `owner_approval_required_for_release: true` before production rollout. Zero third-party proprietary mascot clones (no Duo / Supercell / Disney IP).

## 3. Original Synthetic Studio Audio (`art/zola-studio/exports/audio/`)
- Generator script: `art/zola-studio/source/generate_zola_audio_studio.py` using pure Python math synthesis (`48 kHz`, `16-bit PCM WAV`) + `ffmpeg` dual-codec encoding (`OGG Vorbis` + `M4A AAC-LC`).
- All 14 audio cues carry explicit metadata: `"synthetic": true`, `"real_animal_recording": false`, `"origin": "original_synthetic_dsp"`, `"license": "CC0-1.0 / Project-Owned Original Synthesis"`.
- Zero unverified web-scraped WAVs, zero external SFX packs.

## 4. 3D Assets (`art/zola-studio/exports/3d/`)
- Status: **BLOCKED** — Blender and `gltf-transform` are not installed on host (`art/zola-studio/exports/3d/BLOCKED_3D_REPORT.md`). No placeholder or downloaded unverified `.glb`/`.fbx` files were fabricated.
