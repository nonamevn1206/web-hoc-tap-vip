---
name: zopa-security
description: Security, secret scanning, RBAC enforcement, SSRF prevention, PII redaction, and prompt-injection defense skill for Zopalish.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: security
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Security (Coding-Agent Skill)

> Scope distinction: Coding-agent security review workflow (distinct from runtime `source_verification` skill).

## Key Paths
- `scripts/scan_repo_secrets_and_rights.py`, `backend/nemotron_router.py`, `backend/zopa_runtime_skills.py`

## Execution Workflow
1. Enforce anonymous `401` and student `403` on all `/api/admin/*` and privileged `/api/v26/guard/*` or `/api/v26/knowledge/*` endpoints.
2. Verify zero API keys/secrets in `frontend_next/`, `android_app/`, git diffs, or logs.
3. Audit external URL handlers (`ZopaCrawl`) against private/loopback/metadata IPs (`127.0.0.1`, `169.254.169.254`, `10.x`, `192.168.x`).
4. Run `python scripts/scan_repo_secrets_and_rights.py` before every commit.

## Safety & Security Guardrails
- Never commit `.env`, `.key`, `.pem`, or bypass RBAC/auth checks.

## Acceptance Criteria
- `scan_repo_secrets_and_rights.py` passes with 0 secret/PII/forbidden tracked findings.
