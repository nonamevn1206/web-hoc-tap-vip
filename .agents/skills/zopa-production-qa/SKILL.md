---
name: zopa-production-qa
description: Pre-release full-stack build, Chromium E2E, CI gate parity, Render health verification, and honest release reporting skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: release-qa
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Production QA (Coding-Agent Skill)

> Scope distinction: Coding-agent release & verification guide in `.agents/skills/`.

## Key Paths
- `.github/workflows/ci.yml`, `RELEASE_REPORT.md`, `scripts/qa_v25_8_final_glass_and_games.py`, `scripts/test_v26_1_nemotron_and_skills.py`

## Execution Workflow
1. Run frontend `npx tsc --noEmit && npm run build` and `scripts/check_frontend_budget.py`.
2. Execute headless Chrome CDP visual + interactive verification and inspect screenshots via `read_file`.
3. Run all backend security, AI router, gamehub, exam audio, and release-gate scripts in CI parity.
4. Report exact observed results transparently — keep `OWNER_ACCEPTED=0`, `ANDROID_PHYSICAL_DEVICE=NOT_TESTED` unless physically verified.

## Safety & Security Guardrails
- Never report PASS from stale caches or mock runs without re-running after the final edit.

## Acceptance Criteria
- Zero test failures across `.github/workflows/ci.yml` suites and HTTP `200` verification on `https://zopalish.id.vn/`.
