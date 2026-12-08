---
name: zopa-liquid-glass
description: Optical Liquid Glass CSS/SVG Fresnel rim, 60-120fps rAF drag lens kinematics, 5-tab mobile bottom nav, and zero-blur #exams guardrail skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: ui-liquid-glass
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Liquid Glass (Coding-Agent Skill)

> Scope distinction: Coding-agent UI engineering workflow in `.agents/skills/`.

## Key Paths
- `frontend_next/src/components/glass/ZopaGlassInteractive.tsx`, `ZopaGlassOpticsPrimitives.tsx`, `zopaGlassOptics.ts`
- `frontend_next/src/index.css`, `frontend_next/src/components/Layout.tsx`, `scripts/qa_v25_8_final_glass_and_games.py`

## Execution Workflow
1. Render crystal-clear lens interior with specular/iridescent Fresnel rim (`GlassLens`) and synchronized optical magnification (`rAF` transform — zero React re-renders during drag).
2. Enforce exact 5 bottom tabs (`Trang chủ`, `Học tập`, `Thư viện`, `Luyện thi`, `Cá nhân`) on mobile with `center_delta_px <= 1.5` and `overflowPx === 0`.
3. Keep `backdrop-filter: blur` count strictly `0` inside `#exams <main>`.
4. Visually inspect Light, Dark, and mid-drag Chrome CDP screenshots after changes.

## Safety & Security Guardrails
- Never bypass accessibility labels (`aria-selected`, `role="tablist"`), reduced-motion preferences, or visual inspection.

## Acceptance Criteria
- `LIQUID_GLASS_OPTICAL_QA.json` and `ANDROID_GESTURE_QA.json` pass with real visual inspection.
