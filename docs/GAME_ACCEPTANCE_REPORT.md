# ZOPALISH V5.0 — GAME ACCEPTANCE REPORT

Verified: `2026-12-04 16:50:22` against live `http://127.0.0.1:8089`

| Check | Outcome | Observed Evidence |
|---|---|---|
| Pure English Sentence Builder/Architect | **PASS** | `test_v50_acceptance.py` sampled `120` items across `ALL, A1, A2, B1, B2, C1`: `0` Vietnamese diacritics, `0` `->`, `0` `|`, `0` `Unit ` strings. |
| Odyssey RPG Canvas & Boss Flow | **PASS** | Live browser subagent verified `<canvas id="od-canvas">` rendered with `#gw-fps-badge` measuring `99–102 FPS`, opening Boss battle `ĐÒN ĐÁNH 1/5`. |
| Typing Rush Keyboard Play & WPM | **PASS** | Live browser keyboard input updated `#tr-score` to `460` (`9 WPM`, `100%` accuracy, `x26` combo). UX note: clicking `#tr-mobile-input` directly focuses input while clicking `#tr-canvas` alone relies on blur/non-input focus. |
| Sentence Architect Tile & Assembly | **PASS** | Live browser confirmed `#sa-bank` rendered pure English tokens (`Please`, `date`, `write`, `notebook`, ...) with interactive placement into `#sa-dropzone`. |
| Per-User Game Save Isolation | **PASS** | Guest session A (`high_score: 450`, `USER_ALPHA`) and session B (`high_score: 120`, `USER_BETA`) remained strictly isolated in `game_saves`. |
| Arena Bot Transparency | **PASS** | `web_portal/js/social_lms.js` explicitly labels simulated opponent as `🤖 AI Practice Bot (Mô phỏng)`. |
