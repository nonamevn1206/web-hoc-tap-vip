---
name: zopa-android
description: Android WebView shell, local-first zopa_bundle syncing, ZopaUpdate OTA verification, APK packaging, and 15-day session persistence skill.
license: MIT AND CC-BY-4.0
metadata:
  version: 26.1.0
  scope: coding-agent
  zopalish_module: android
  requires_ci_gate: true
  allow_secret_access: false
  allow_destructive_commands: false
---

# Zopa Android (Coding-Agent Skill)

> Scope distinction: Coding-agent Android wrapper skill in `.agents/skills/`.

## Key Paths
- `android_app/app/build.gradle.kts`, `android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt`, `ZopaUpdateManager.kt`, `scripts/sync_android_local_bundle.py`, `scripts/test_v25_2_ota.py`

## Execution Workflow
1. Rebuild `frontend_next/dist` and run `python scripts/sync_android_local_bundle.py` to keep `zopa_bundle/` lean (`<= 12 MB`).
2. Keep `versionCode`, `versionName`, `RECOMMENDED_NATIVE_VERSION_CODE`, and CI Gradle release tags synchronized.
3. Verify `ZopaUpdateManager.interceptWebRequest()` checks atomic OTA first and APK `zopa_bundle/` second, never allowing `.dex`/`.apk`/`.so` OTA paths.
4. Clearly mark `ANDROID_PHYSICAL_DEVICE=NOT_TESTED` unless tested on physical hardware.

## Safety & Security Guardrails
- Never embed backend API keys inside APK assets or Kotlin sources.

## Acceptance Criteria
- `scripts/test_v25_2_ota.py` 12/12 PASS and CI `android-build-check` produces debug APK cleanly.
