---
name: zopa-media-sync
description: ZopaSpeech subtitle parsing, YouTube/HTML5 media clock stall recovery, preschool lyric alignment, and audio HTTP Range streaming skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: media-engine
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Media Sync (Coding-Agent Skill)

> Scope distinction: Coding-agent media engineering guide in `.agents/skills/` (distinct from runtime `audio_alignment` skill).

## Key Paths
- `frontend_next/src/lib/mediaController.ts`, `ZopaSpeech/zopaspeech/`, `backend/zopaspeech_engine.py`, `backend/exam_audio_engine.py`

## Execution Workflow
1. Enforce `O(log N)` binary search subtitle tracking in `mediaController.ts` with `<= 250ms` smoothing and stall recovery (never regressing to cue 0 on `0ms` idle polls).
2. Parse real SRT/VTT/LRC/JSON3 cues via `ZopaSpeech`; reject fake untimed timestamps or placeholder stubs.
3. Stream audio with clean HTTP `206 Partial Content` / `Accept-Ranges: bytes` / `ETag`.

## Safety & Security Guardrails
- Never invent or hallucinate song lyrics or untimed cues to inflate transcript coverage numbers.

## Acceptance Criteria
- `python -m unittest discover -s ZopaSpeech/tests -v` and `scripts/test_v24_9_media_and_oauth.py` PASS.
