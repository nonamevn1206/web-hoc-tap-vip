---
name: zopa-root-cause-analysis
description: Structured root-cause diagnosis workflow tracing Zopalish UI, FastAPI, WebSocket, YouTube/audio, and Android WebView defects to exact state/code failures.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: diagnostics
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Root Cause Analysis (Coding-Agent Skill)

> Scope distinction: Coding-agent investigation guide in `.agents/skills/`. Runtime user/admin diagnostics live in `backend/zopa_guard.py`.

## Key Paths
- `backend/zopa_guard.py`, `backend/self_healing.py`, `frontend_next/src/lib/mediaController.ts`

## Execution Workflow
1. Capture exact observable symptom (HTTP status, DOM state, Chrome console error, timing trace).
2. Read the caller, network boundary, and state mutator side-by-side.
3. Separate symptoms from primary defects before writing a patch.
4. Verify with a deterministic regression test proving failure before fix and pass after fix.

## Safety & Security Guardrails
- Read-only telemetry only; never probe external unauthorized origins or bypass RBAC.

## Acceptance Criteria
- Root cause documented with file/symbol evidence and verified post-fix check.
