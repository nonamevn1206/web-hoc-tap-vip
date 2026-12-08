---
name: zopa-mascot-animation
description: Volumetric 3D Zopa dolphin GLB pipeline, WebGL disposal, 2D official cutout governance, and exam-silence discipline skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: companion-3d
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Mascot Animation (Coding-Agent Skill)

> Scope distinction: Coding-agent mascot/3D pipeline workflow in `.agents/skills/`.

## Key Paths
- `frontend_next/src/components/ZopaMascot3D.tsx`, `ZopaCompanion.tsx`, `frontend_next/public/assets/zopa/zopa_dolphin_3d.glb`
- `frontend_next/public/assets/brand/zopa-official-avatar.png`, `docs/v24_reports/MASCOT_LICENSE_MANIFEST.json`

## Execution Workflow
1. Preserve the official Pixar-style baby dolphin character model (`zopa_dolphin_3d.glb`) and animated node rigs (`EyelidL`, `EyelidR`, `JawGroup`, `FinL`, `FinR`, `TailGroup`).
2. Keep companion completely silent/hidden during active exams (`ListeningRoom`, `SpeakingRoom`, `ReadingWritingRoom`) and fullscreen games (`GamePlayerHost`).
3. Dispose Three.js geometries, materials, and renderers cleanly on unmount to prevent WebGL memory leaks.

## Safety & Security Guardrails
- Never reintroduce rejected Quaternius monster assets or mark `OWNER_ACCEPTED=1` without explicit owner sign-off.

## Acceptance Criteria
- WebGL renders cleanly with `0` console errors and `0` leaked canvases across navigation checks.
