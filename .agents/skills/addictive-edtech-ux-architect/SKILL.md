---
name: addictive-edtech-ux-architect
description: Design and build high-engagement EdTech web portals combining Brilliant.org interactive simulations, Duolingo quest progression, Apple/Raycast glassmorphism, and Dual Aurora Midnight / Clean Daylight themes without build bloat.
---

# Addictive EdTech UX Architect

Build learning portals that pull learners forward through interactive intuition, tactile audio-visual feedback, and frictionless navigation.
Never ship dry multi-tab admin tables, textbook walls of text, overlapping pills, or dead placeholder controls.

## 1. Visual Design System & Dual-Theme Architecture

### Dual-Theme Tokens (`localStorage` persisted, 1-click toggle)
- **Aurora Midnight (Default):**
  - Deep canvas `#070B14` to `#0B0F19` with subtle radial aurora glows (`indigo`, `emerald`, `cyan`).
  - Frosted glass cards: `rgba(22, 28, 45, 0.72)`, `backdrop-filter: blur(20px)`, `1px solid rgba(255, 255, 255, 0.08)`.
  - Luminous hover borders (`rgba(99, 102, 241, 0.45)`) and soft emerald/cyan focus rings.
- **Clean Daylight:**
  - Warm alabaster canvas `#F8FAFC` with crisp elevated white cards (`#FFFFFF`, `border: 1px solid #E2E8F0`).
  - Soft ambient card elevation (`0 8px 30px rgba(15, 23, 42, 0.05)`) and high-contrast slate `#0F172A` copy.
  - Royal indigo `#4F46E5` and emerald `#059669` primary accents.
- **Semantic CSS Variables:**
  - Define `--bg-canvas`, `--bg-card`, `--bg-elevated`, `--text-primary`, `--text-muted`, and `--border-subtle` on `:root` and `[data-theme="light"]`.
  - Guarantee **WCAG AA contrast** (`>= 4.5:1` body text, `>= 3:1` headings and UI controls) in both themes.
  - Persist theme choice in `localStorage` (`omni_theme`) and apply immediately on boot to prevent flash-of-wrong-theme.

### Typography, Spacing & Bento Grid Layout
- Pair `Plus Jakarta Sans` (UI and Vietnamese mentoring copy) with `JetBrains Mono` (IPA phonetics, code, timers, shortcuts, telemetry).
- Enforce `whitespace-nowrap` on every navbar item, filter pill, status chip, and action badge so labels never wrap awkwardly onto two lines.
- Use a collapsible fixed-width left sidebar (`248px`) on desktop with a responsive slide-over drawer on mobile (`< 1024px`).
- Compose dashboards as clean Bento grids (`grid-cols-12`, `gap-5` / `gap-6`) with one unmistakable hero CTA card surrounded by live telemetry.
- Reserve generous internal padding (`p-5` / `p-6`) and `1.5–1.65` line height so dense study rooms remain calm and legible.

### Zero-Bloat Frontend Stack
- Use Tailwind Play CDN + modular vanilla ES scripts (`js/*.js`) + Lucide Icons CDN + Chart.js CDN when no bundler is required.
- Avoid `node_modules` bloat for fast local/FastAPI-served EdTech portals; validate every `.js` module with `node --check`.
- Never rely on missing Lucide icon names such as `data-lucide="youtube"`; use `play-circle`, `video`, or inline `<svg>` instead.

## 2. Raycast Command Palette & Contextual Learning Micro-UX

### Global `Ctrl+K` / `Cmd+K` Spotlight & Click-Any-Word Popover
- Query the live backend FTS5 search endpoint (`< 50 ms`) with debounced `fetch` and keyboard navigation (`ArrowUp`, `ArrowDown`, `Enter`, `Escape`).
- Make passage, transcript, and model-essay words clickable (`.word-clickable`) to open an instant dictionary popover without breaking reading flow.
- Surface rich phonetic scaffolding inside every popover and search card:
  - UK & US `/IPA/` transcriptions.
  - Color-coded syllable splits (`in·ter·na·tion·al`) and `phonics_breakdown` tags.
  - 3 instant audio buttons: UK voice, US voice, and slow separated syllable voice (`-35%` rate).
  - 1-click `+ SRS` deck save with immediate visual and audio confirmation.

### Duolingo-Grade Progression, Streaks & Synthesized SFX
- Open on a Command & Quest Hub displaying:
  - Daily streak flame, XP total, level progress ring, and due SRS review count.
  - One high-contrast **Resume Today's Mission** button pointing directly to the learner's active unit.
- Render multi-day bootcamps and grammar tracks as connected milestone nodes (completed checkmarks, pulsing active node, topic-filtered unlocks).
- Implement a 0 KB WebAudio SFX synthesizer (`window.OmniSFX`) with a persistent mute toggle:
  - Warm harmonic major chime on correct answers and lesson completions.
  - Crisp tactile click on 3D flashcard flips (`Space` / click).
  - Escalating combo fanfare (`x1` -> `x2` -> `x3` -> `x4`) + lightweight canvas confetti on streaks.
  - Soft low-frequency thud (never a harsh buzzer) on typos or missed spellings.

## 3. Brilliant.org Interactive Canvas & 4-Step Mastery Loops

### High-DPI Interactive `<canvas>` Simulations & Waveforms
- Scale every `<canvas>` backing buffer by `window.devicePixelRatio` so lines, IPA articulatory curves, and WebAudio pitch waveforms stay razor-sharp.
- Bind interactive controls (sliders, Play/Pause, Reset, playback speed `0.65x`–`1.25x`) directly to `requestAnimationFrame` state.
- Read live CSS variables via `getComputedStyle(document.documentElement)` inside canvas renderers so gridlines and labels adapt to Midnight and Daylight themes.
- Provide clear numeric readouts beside animated graphics (e.g., WPM rate, pitch similarity %, stress syllable index).

### 4-Step Mastery Loop
1. **Visual Intuition:** Interactive articulatory SVG diagram, live mic pitch waveform, or animated simulation.
2. **Guided Deconstruction:** Color-coded sentence anatomy, syllable/phonics highlighting, or 30%/70% Cloze template reconstruction.
3. **Tactile Recall:** 3D spring-flip flashcards (`<= 3` concise lines per face) with keyboard shortcuts (`Tab` replay audio, `Space` flip, `1-4` SM-2 grade).
4. **Arena & Diagnostics:** Timed practice with Emerald/Amber/Rose diff feedback, combo multipliers, and automatic logging to weak-topic drills.

## 4. Audio-First Language Lab & Split-Screen Exam Room Patterns

### IPA, Phonics & Spelling Arena UX
- Organize the 44 IPA phonemes cleanly into Monophthongs (12), Diphthongs (8), and Consonants (24).
- Clicking any phoneme symbol plays neural `/api/audio/tts`, updates the SVG tongue/lip diagram, and reveals Vietnamese mouth-placement cues + clickable Minimal Pairs.
- In Spelling Arena, play UK/US audio + show Vietnamese meaning, reveal letter slots + phonetic chunk hints on demand, and auto-enqueue missed words into SRS.

### Split-Screen CBT Exam & YouTube Studio UX
- Keep reading passages and Task 1 SVG charts on a resizable left pane and questions/editor on the right pane.
- Support `Tab` quick sentence replay in Dictation, live LCS Emerald/Amber/Rose word diffing, and side-by-side self-recording vs native playback in Shadowing.
- Surface live Word Counter, countdown timer, and highlighter markers cleanly without horizontal scroll.

## 5. Zero-Dead-Control & Mandatory Playwright Visual Audit

### Functional Completeness Gate
- Every tab, sidebar item, filter pill, audio button, mic recorder, timer, and submit button must invoke a real backend endpoint or deterministic local engine.
- Ban `Coming soon`, dummy 5-item hardcoded arrays, or silent no-op click handlers.
- Ensure zero uncaught browser console errors and zero `404`/`500` network responses on initial load and primary flows.

### Playwright Visual & Responsive Audit Checklist
1. Boot the live server and inspect rendered pages with Playwright across **Desktop (`1440x900`)** and **Mobile (`390x844`)**.
2. Toggle between **Aurora Midnight** and **Clean Daylight** and confirm readable text/badge contrast in both modes.
3. Assert zero horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`) on every view.
4. Assert zero overlapping sidebar/navbar items and intact `whitespace-nowrap` badges.
5. Verify `<canvas>` and `<svg>` charts render with non-zero bounding boxes and real database-backed counts.
6. Verify `Ctrl+K` Spotlight opens, queries live results, plays audio, and closes cleanly with `Escape`.
7. Run `node --check` on every `.js` file in `web_portal/js/` after the final edit.

## 6. Reference Token & Canvas Snippets

```css
:root {
  --bg-canvas: #0B0F19;
  --bg-card: rgba(22, 28, 45, 0.72);
  --text-primary: #F8FAFC;
  --text-muted: #94A3B8;
  --border-subtle: rgba(255, 255, 255, 0.08);
}
[data-theme="light"] {
  --bg-canvas: #F8FAFC;
  --bg-card: #FFFFFF;
  --text-primary: #0F172A;
  --text-muted: #475569;
  --border-subtle: #E2E8F0;
}
```

- Always wrap interactive pills in `inline-flex items-center gap-1.5 whitespace-nowrap`.
- Keep transition durations crisp (`150ms–220ms cubic-bezier(0.22, 1, 0.36, 1)`).
- Respect `prefers-reduced-motion: reduce` on confetti, pulse rings, and 3D card flips.
