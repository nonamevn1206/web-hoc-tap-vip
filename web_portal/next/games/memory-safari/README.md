# Little Explorers Memory Safari

Adapted from MIT `mmenavas/memory-game` (`7da33da0286588f5a4770a8f6ddab7ea20f28090`).
All unverified raster fruit images (`images/fruits/*.jpg`, `images/gear.png`) were stripped and replaced with verified Zopalish `/assets/v5-preschool/*.svg` illustrations.
Audio cues are delegated to the host via `postMessage` (`ZOPA_PLAY_WORD`) -> `zopaAudio.playWord(...)` under strict `media-src 'none'` + `sandbox="allow-scripts"`.
