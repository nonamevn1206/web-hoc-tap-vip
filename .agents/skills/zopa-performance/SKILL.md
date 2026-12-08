---
name: zopa-performance
description: End-to-end latency, JS bundle budget, GZip compression, SWR cache, and SQLite query plan optimization checklist for Zopalish.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: performance
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Performance (Coding-Agent Skill)

> Scope distinction: Coding-agent skill in `.agents/skills/` (distinct from website runtime skills).

## Key Paths
- `scripts/check_frontend_budget.py`, `frontend_next/src/lib/api.ts`, `backend/server.py`, `backend/zopa_guard.py`

## Execution Workflow
1. Measure initial JS gzip (`<= 256,000 B` in `check_frontend_budget.py`), cold/warm startup ms, and API `p95`.
2. Ensure heavy routes (`three`, `phaser`, `ocr`, studios) remain lazy-loaded.
3. Verify `GZipMiddleware`, SWR cache bounds, `EXPLAIN QUERY PLAN` index usage, and zero idle background spam.

## Safety & Security Guardrails
- Never generate fake keep-alive traffic against production Render instances.

## Acceptance Criteria
- `check_frontend_budget.py` `ok: true` and `initial_js_gzip_bytes <= 256000`.
