---
name: zopa-exam-audit
description: Exam bank integrity verification across IELTS, TOEIC, Aptis ESOL, Cambridge, K12, audio completeness, and pre-publish gating skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: exam-integrity
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Exam Audit (Coding-Agent Skill)

> Scope distinction: Coding-agent exam DB audit guide in `.agents/skills/` (distinct from runtime `exam_structure_validator` skill).

## Key Paths
- `backend/exam_publishing_gate.py`, `backend/exam_audio_engine.py`, `backend/exam_blueprint_engine.py`, `scripts/test_v25_5_exam_audio.py`

## Execution Workflow
1. Audit Aptis (50 Grammar/Vocab, 4-part Listening max 2 plays, 4-part Reading/Writing/Speaking with Part 2 & Part 3 contrasting photos), IELTS, TOEIC, and Cambridge sets.
2. Verify audio files decode cleanly and image paths resolve with HTTP `200` (zero placeholders).
3. Quarantine malformed items instead of serving broken questions to learners.

## Safety & Security Guardrails
- Never lower minimum question thresholds or publish unverified generated exams without passing `exam_publishing_gate`.

## Acceptance Criteria
- `scripts/test_v25_5_exam_audio.py` and `scripts/test_v24_3_exams_storage_classroom.py` PASS.
