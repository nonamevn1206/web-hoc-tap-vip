# Zopalish — Personalized Study Roadmap Test Report

- **Date:** `2026-12-05`
- **Backend Engine:** [`backend/personalized_roadmap.py`](file:///E:/Zopalish_ULTRA/backend/personalized_roadmap.py), [`backend/server.py`](file:///E:/Zopalish_ULTRA/backend/server.py)
- **Frontend Page:** [`frontend_next/src/pages/RoadmapPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/RoadmapPage.tsx)

---

## 1. Architecture & Real Learning Signal Integration

- **Multi-Horizon Selectable Plans (`plan_days`):**
  - `30` ngày nền tảng (Foundation)
  - `40` ngày tăng tốc (Intensive Practice)
  - `90` ngày bứt phá (Improvement)
  - `180` ngày dài hạn (Long-Term Mastery milestones)
  - Custom duration (`14` to `180` days)
- **Personalization Inputs:** Combines Placement proficiency (`cefr_level` + unassessed detection), `weakest_skill`, `target_exam` (`IELTS`, `TOEIC`, `APTIS`, `CAMBRIDGE`, `THPTQG`, `COMMUNICATION`), `age_group` (`preschool`, `primary`, `secondary`, `adult`), `daily_minutes` (`15 / 30 / 45 / 60`), and live `collect_user_learning_signals()` (`weak_topics`, `srs_cards` due & mastered retention counts, `writing_error_journal`).
- **Real Module Links Only:** Every day points exclusively to existing Zopalish modules (`video`, `pronunciation`, `vocab_grammar`, `writing`, `stories`, `ielts`, `toeic`, `aptis`, `cambridge`, `k12`, `preschool`, `ai_tutor`).
- **Per-User Persistence (SQLite / Postgres / Turso Compatible):** Stored per user inside `user_progress` (`kind='roadmap_plan'`, `kind='placement_result'`, `kind='placement_history'`, `kind='roadmap'`) with zero breaking schema migrations.

---

## 2. Verified Test & Browser Evidence

- **Backend Integration & Isolation (`scripts/test_placement_personalized_roadmap.py`):** **EXIT 0**
  - Verified quick & 4-skill placement updates feed directly into customized roadmaps.
  - Verified selectable `40`-day and `90`-day plan generation, custom minutes (`45`), independent goal updates (`POST /api/roadmap/personalized`), real `learning_signals` summary, per-day completion toggles up to `180`, and zero leakage between `User A` and `User B`.
- **Live Chromium QA (`c36d1d2f` at `1440x900` & `390x844`):** **0 console/page errors**
  - Verified all 5 plan duration selectors (`30`, `40`, `90`, `180`, `Tùy chỉnh`).
  - Selected `40 ngày tăng tốc`, saved plan, confirmed `Lộ trình học cá nhân hóa (40 ngày)` (`0 / 40 ngày`), custom day cards with priority badges & Zopa tips, `Lịch sử đánh giá trình độ gần đây`, and **`0px` horizontal overflow** on `390x844` (`width=375.2px`).
  - Screenshot archived: [roadmap_40d_verified.png](file:///E:/Zopalish_ULTRA/docs/recordings_zopa_living/roadmap_40d_verified.png).
