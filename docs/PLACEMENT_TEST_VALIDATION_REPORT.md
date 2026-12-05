# Zopalish — Placement Test Validation Report

- **Date:** `2026-12-05`
- **Build ID:** `LIQUID-GLASS-RELEASE-20261205-r1`
- **Backend Engine:** [`backend/placement_adaptive.py`](file:///E:/Zopalish_ULTRA/backend/placement_adaptive.py), [`backend/placement_4skill.py`](file:///E:/Zopalish_ULTRA/backend/placement_4skill.py), [`backend/cloud_user_db.py`](file:///E:/Zopalish_ULTRA/backend/cloud_user_db.py), [`backend/server.py`](file:///E:/Zopalish_ULTRA/backend/server.py)
- **Frontend UI:** [`frontend_next/src/components/PlacementTestStudio.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/components/PlacementTestStudio.tsx)

---

## 1. Unassessed Learner Honesty & 6 Entry Points

- **Eliminated Fictional `B1` Default:** [`backend/cloud_user_db.py`](file:///E:/Zopalish_ULTRA/backend/cloud_user_db.py) sets `cefr_level TEXT NOT NULL DEFAULT ''` for newly provisioned accounts and guests (`merge_cloud_sync` preserves assessed state when non-empty).
- **Empty State Display:** Across [`HomePage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/HomePage.tsx), [`RoadmapPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/RoadmapPage.tsx), and [`ProfileSettingsPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ProfileSettingsPage.tsx), unassessed learners render **`Chưa đánh giá trình độ`** until an assessment completes.
- **Verified Entry Points:**
  1. New-user onboarding card on Home (with explicit `"Bỏ qua lúc này"` skip persisted per browser).
  2. Home Dashboard & Progress CEFR summary card.
  3. Study Roadmap (`#roadmap?tab=placement`) and sidebar `"Kiểm tra trình độ"`.
  4. Personal Profile & Achievements tabs ([`ProfileSettingsPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/ProfileSettingsPage.tsx)).
  5. AI Tutor header CTA ([`WritingAiTutorPage.tsx`](file:///E:/Zopalish_ULTRA/frontend_next/src/pages/WritingAiTutorPage.tsx)).

---

## 2. Three Assessment Pathways & Adaptive CEFR Engine

| Pathway | Mechanism & API | Evaluated Scope | Safeguards |
|---|---|---|---|
| **1. Đánh giá nhanh thích ứng (5–10 phút)** | `POST /api/placement/adaptive/{start,answer,finish}` | `42` validated bank items (`Pre-A1..C2`, separated from mock exams) across `Vocabulary`, `Grammar`, `Reading`, `Listening` (`/api/audio/tts`) | Transparent rule-based up/down difficulty stepping; zero answer reveal before finish; short-quiz ceiling **`B2`** (never infers `C2` from short quiz); `Writing` & `Speaking` explicitly marked `Chưa đánh giá`; honest confidence & non-certification notice |
| **2. Đánh giá toàn diện (30–45 phút)** | `GET /api/placement/full-4skills`, `POST /api/placement/full-4skills/submit`, `GET/POST /api/placement/draft` | `Listening` (12Q neural audio), `Reading` (18Q), `Writing` (2 tasks + live word count), `Speaking` (3 prompts + mic prep/fallback) | Backend + `localStorage` autosave & resume, explicit submission confirmation, zero answer spoilers, focus mode minimizes floating companion animations during testing |
| **3. Đánh giá cá nhân hóa / Mầm non** | `POST /api/placement/adaptive/start` or `POST /api/placement/preschool/submit` | 11 learner goals/age profiles (`Mầm non`, `Tiểu học`, `THCS`, `THPT`, `Đại học`, `Tổng quát`, `IELTS`, `TOEIC`, `Aptis`, `Cambridge`, `ESP`) | `Mầm non` renders `6` visual emoji + `0.65x` audio activities with no timer pressure and **`certified_cefr=False`** (`"Làm quen mầm non — không phải chứng chỉ CEFR"`) |

---

## 3. Diagnostic Report, Validation & Test Evidence

- **Bank Integrity Gate:** `placement_adaptive.validate_question_bank()` verified `ok=True`, `adaptive_total=42`, `preschool_total=6`, `0` duplicate IDs or prompts, valid CEFR & skill tags.
- **API & Multi-User Isolation (`scripts/test_placement_personalized_roadmap.py`):** **EXIT 0** — verified unassessed registration (`cefr_level == ''`), adaptive difficulty stepping, short-quiz `B2` ceiling, preschool non-CEFR persistence, full 4-skill draft autosave/resume, chronological `/api/placement/history`, and strict two-user isolation (`User A` data invisible to `User B`).
- **Live Chromium QA (`c36d1d2f` on `:8090` & `:8089/next/`):** **0 console/page errors**; verified 12-question adaptive run (`0` spoilers), SVG 6-skill chart (`placement_report_chart_verified.png`), Preschool readiness report (`placement_preschool_verified.png`), Comprehensive 4-tab autosave (`1/12` progress update + Micro prep button), `#settings` and `#ai_tutor` entry links. **Limitation:** Sandbox `webview_browser` disallowed clearing `zopa_sid` cookies directly, so fresh anonymous `#home` unassessed state (`cefr_level == ''`) is verified via `test_placement_personalized_roadmap.py` + `HomePage.tsx` code review rather than fresh-cookie Chromium boot.
