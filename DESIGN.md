# Zopalish Design System & Interface Guide (`DESIGN.md`)

## 1. Original Identity & Module Differentiation

Zopalish pairs an editorial clarity-first study studio with quiet, distraction-free examination rooms:
- **Homepage & Dashboard:** Editorial typography, single primary CTA per decision, live study progress (never fabricated stats).
- **Preschool & K12 World:** Warm illustrated cards, larger touch targets (`>= 44px`), spoken audio hints, and clear Grade -> Semester -> Unit progression.
- **Exam Libraries & Rooms (IELTS, TOEIC, Aptis, Cambridge, THPTQG):** Structured two-pane CBT workspaces, tabular countdowns, review flags, resizable reading panes, and static distraction-free surfaces.
- **Writing Academy & Sentence Transformation:** Stepwise progression with expandable theory directly above each question, stable inputs, equivalent-answer highlights, and mistake notebooks.
- **Knowledge English & Multimedia (Stories, Podcasts, IPA):** Reading-friendly measure (`Newsreader` + `Plus Jakarta Sans`), inline SVG concept diagrams, and synchronized audio controls.

## 2. Color Tokens (Daylight & Dark Aurora)

Defined in `web_portal/css/studio.css`:
- **Daylight:** Canvas `#FFFFFF`, subtle surface `#F7F8FA`, ink `#0F1115`, secondary ink `#374151`, indigo accent `#4F46E5`, cyan focus/active `#0284C7`, semantic emerald (`#10B981`) and rose (`#F43F5E`).
- **Dark Aurora:** Deep canvas `#070B14`, elevated surface `#111827`, light ink `#F8FAFC`, muted `#94A3B8`, crisp hairline borders `rgba(255,255,255,0.09)`.
- **Exam Contrast & Aptis Header:** Reserve `#2E0E59` / Aptis purple header exclusively for orientation inside Aptis ESOL exam rooms.
- Always pair status colors with explicit text labels or icons (never rely on color alone).

## 3. Typography, Spacing & Components

- **Type Stack:** `Plus Jakarta Sans` (UI controls and body copy starting at `1rem` / `1.5` line height), `Newsreader` (editorial passages), `JetBrains Mono` (tabular countdowns, IPA, word counters).
- **Spacing Scale:** `.25rem`, `.5rem`, `.75rem`, `1rem`, `1.5rem` steps; avoid oversized vertical gaps or repetitive decorative cards.
- **Buttons & Cards:** One primary `.btn-primary-gradient` action per panel; secondary actions use `.pill-tab` or `.surface-subtle`.
- **Forms & Filters:** `.exam-library-filters` groups learner-facing filters (System, Variant, Skill, Media, Status, Duration, Sort, Unclassified CEFR) with visible labels, live matching totals, and an explicit Reset control whenever results are empty.
- **Footer:** `.zopalish-footer` groups navigation links by learner task (`Luyện thi & Khảo thí`, `Kỹ năng & Phổ thông`, `Zopalish Studio`) and automatically hides during `body.exam-lockdown-active`.

## 4. Responsive Breakpoints, Motion & Accessibility

- **Breakpoints:** Desktop (`>= 1024px` sidebar + 2-pane split CBT), Tablet (`768px–1023px`), Mobile (`<= 768px` stacked single-column exam panes, 5-tab mobile nav, `min-height: 44px` tap targets).
- **Motion Rules:** Purposeful micro-transitions only; strictly enforce `@media (prefers-reduced-motion: reduce)` globally (`animation-duration: .01ms`, `transition-duration: .01ms`). Exam rooms remain static.
- **Accessibility:** Semantic headings/landmarks/native `<button>`s, `:focus-visible` `3px solid #6366f1` outline, keyboard-accessible split resizer (`role="separator"`), and `aria-live` restraint on countdowns.
- **Loading, Error & Empty States:** Always describe pending activity, keep error messages next to the failed action with retry, preserve learner inputs across failures/reloads, and display an actionable reset on empty filter sets.

## 5. Design References Inspected

- [Refero Styles](https://styles.refero.design/) — token & component taxonomy
- [Scroll Shaders](https://scrollshaders.com/) — atmospheric backdrop restraint (disabled inside exam rooms)
- [CTA Gallery](https://cta.gallery/) — clear action hierarchy
- [Footer Design](https://footer.design/) — task-grouped footer structure
- [Scrolltide](https://scrolltide.co/) — noted as inaccessible during review

## 6. Master V4.2 Visual & UX Enhancements (`studio.css`, `zopalish-v33`)

- **Home Overview AI Weak-Skill Diagnostics (`#ai-diagnostics-panel`):** Fetches `/api/ai/diagnostics` alongside `/api/analytics/dashboard` to display real per-skill accuracy bars, top weak topics, overdue SM-2 SRS card counts, and clickable deep links into target modules.
- **Exam Provenance & Completeness Pills (`exams.js`):** Exam cards explicitly surface `Full Exam`, `Skill Component`, or `Part Drill` alongside authentic media provenance tags (`SAPI Speech` in cyan, `CC0 Photo` in emerald). Zero SVG substitutes for photographs.
- **Honest Vocabulary Verification Tier Badges (`vocab_srs.js`):** Each repaired vocabulary entry renders an unambiguous provenance pill mapped from `verification_tier`: `Curated` (emerald), `Open Dict` (blue), `Auto Lemma` (indigo), or `Draft` (amber).
- **Game Arcade XP Milestone Strip (`game_arcade.js`):** Live level progress bar synced with user XP (`curXp % 250`) above the 8-mode catalog.
- **Mobile & Android WebView Clearance:** Responsive Lumix orb sizing (`92px` container, `right: 14px; bottom: 14px` desktop, `76px` mobile offset) and horizontal quick-strip clearance prevent overlapping circular shortcuts (`desktop_dashboard`, `desktop_k12`, `mobile_dashboard` visually inspected).

## 7. Master V4.3 Visual & Curriculum Additions (`zopalish-v34`)

- **4-Step Interactive Learning Journey (`#ws-overview`):** Replaces isolated hero entrypoints with guided Step 1–4 navigation (`Chẩn đoán -> 104 Units K12 & SRS -> Phòng thi 4 Hệ thống -> Game & Chứng chỉ`).
- **Full Preschool–K12 Interactive Unit Studio (`ultra_studios.js`):** Supports Band/Grade `0..12` + `HK1 / HK2` toggle -> `8` structured units per grade (`104` total) featuring inline SVG scenes, UK/US TTS vocabulary flashcards, grammar rules, IPA tips, playable Neural Audio transcripts, 4-skill workspace, and live XP-graded quizzes.
- **Exam Media Badges (`exams.js`):** Distinguishes `Neural UK/US` (`synthesized_speech_neural_edge`) alongside `SAPI Speech` (`synthesized_speech_sapi`) and `CC0 Photo` cards while keeping active exam rooms distraction-free.


