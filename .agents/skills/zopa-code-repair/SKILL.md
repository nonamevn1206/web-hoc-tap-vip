---
name: zopa-code-repair
description: Coding-agent workflow for diagnosing and repairing TypeScript, Python, SQLite, or WebView bugs in Zopalish without deleting user data or weakening tests.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: core-engineering
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Code Repair (Coding-Agent Skill)

> Scope distinction: This is an offline/IDE coding-agent skill in `.agents/skills/`. It is NOT a website user-facing runtime skill (see `backend/zopa_runtime_skills.py`).

## Key Paths
- Backend entrypoints: `backend/server.py`, `backend/ai_engine.py`, `backend/nemotron_router.py`
- Frontend source: `frontend_next/src/`

## Execution Workflow
1. Reproduce the failure locally via focused unit or HTTP TestClient tests before editing.
2. Locate exact lines with `Select-String` / `rg -n`; read only relevant slices cleanly.
3. Patch minimally at the root cause; preserve docstrings and existing contracts.
4. Re-run `npx tsc --noEmit`, Python `compileall`, and targeted verification scripts.

## Safety & Security Guardrails
- Never read `.env`, private keys, or raw user credentials.
- Never drop SQLite tables, overwrite production DBs, or relax CI/security assertions.

## Acceptance Criteria
- Clean typecheck/compile and passing regression suite with zero skipped checks.
