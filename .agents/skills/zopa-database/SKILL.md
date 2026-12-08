---
name: zopa-database
description: SQLite & Turso LibSQL schema migration, 6-layer DB integrity, FTS5 retrieval, and index optimization skill for Zopalish.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: database
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Database (Coding-Agent Skill)

> Scope distinction: Coding-agent database engineering guide in `.agents/skills/`.

## Key Paths
- `backend/cloud_user_db.py`, `backend/db_registry.py`, `data/*.sqlite*`, `data/*.db`

## Execution Workflow
1. Run `PRAGMA integrity_check` across all 6 Zopalish DB layers (`omni_english.db`, `aptis_practice.sqlite`, `ultra_exam_bank.sqlite`, `vocab_vi_overlay.sqlite`, `ultra_curriculum.sqlite`, `resource_registry.sqlite`).
2. Add additive `ALTER TABLE` schema migrations via `_ensure_schema_migrations` rather than dropping tables.
3. Verify FTS5 and indexed lookup paths via `EXPLAIN QUERY PLAN`.

## Safety & Security Guardrails
- Never delete learner XP, session history, or error journals; use isolated temp DBs in tests (`OMNI_USER_DB_PATH`).

## Acceptance Criteria
- All 6 SQLite DBs report `('ok',)` under `PRAGMA integrity_check`.
