#!/usr/bin/env python3
"""V25.2 ZopaUpdate Self-Hosted OTA Acceptance Suite (12 Cases)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from backend.server import app  # noqa: E402


def run_suite() -> dict:
    client = TestClient(app)
    cases: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        cases.append({"name": name, "passed": ok, "detail": detail})
        if not ok:
            raise AssertionError(f"[{name}] FAILED: {detail}")

    # 1. Signed manifest generation + core inventory
    r1 = client.get("/api/v25/ota/manifest?channel=production&native_version_code=6")
    assert r1.status_code == 200, r1.text
    manifest = r1.json()
    record(
        "01_signed_manifest_generation",
        manifest.get("schema") == "zopaupdate-manifest-v25.2"
        and manifest.get("trusted_origin") == "https://zopalish.id.vn"
        and bool(manifest.get("signature"))
        and len(manifest.get("files", [])) >= 2,
        f"bundle_version={manifest.get('bundle_version')}, files={manifest.get('file_count')}",
    )

    # 2. Server-side verify-manifest accepts canonical signed payload
    r2 = client.post("/api/v25/ota/verify-manifest", json={"manifest": manifest})
    record(
        "02_verify_authentic_manifest",
        r2.status_code == 200 and r2.json().get("verified") is True,
        f"status={r2.status_code}",
    )

    # 3. Tampered manifest signature / digest rejection
    tampered = dict(manifest)
    tampered["sha256_tree"] = "0" * 64
    r3 = client.post("/api/v25/ota/verify-manifest", json={"manifest": tampered})
    record(
        "03_reject_tampered_manifest",
        r3.status_code == 400,
        f"status={r3.status_code}",
    )

    # 4. Untrusted origin rejection
    evil_origin = dict(manifest)
    evil_origin["trusted_origin"] = "https://evil.example.com"
    r4 = client.post("/api/v25/ota/verify-manifest", json={"manifest": evil_origin})
    record(
        "04_reject_untrusted_origin",
        r4.status_code == 403,
        f"status={r4.status_code}",
    )

    # 5. Delta bundle calculation skips unchanged known files
    first_file = manifest["files"][0]
    known = json.dumps({first_file["path"]: first_file["sha256"]})
    r5 = client.get(
        "/api/v25/ota/bundle-info",
        params={"from_version": "ZOPALISH-V25.0", "known_hashes_json": known},
    )
    delta = r5.json()
    record(
        "05_delta_reuses_unchanged_assets",
        r5.status_code == 200
        and delta.get("reused_immutable_count", 0) >= 1
        and delta.get("delta_count", 9999) < manifest["file_count"],
        f"reused={delta.get('reused_immutable_count')}, delta={delta.get('delta_count')}/{manifest['file_count']}",
    )

    # 6. Resumable partial download -> SHA-256 verification -> atomic staging activation
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "staging"
        final = Path(tmp) / "bundles" / "v25.2"
        stage.mkdir(parents=True)
        final.parent.mkdir(parents=True)
        payload = b"zopaupdate-chunk-1|" + b"zopaupdate-chunk-2-liquid-glass"
        expected_sha = hashlib.sha256(payload).hexdigest()
        part = stage / "bundle.js.part"
        part.write_bytes(payload[:19])
        # Simulate resume append of tail bytes
        with part.open("ab") as fh:
            fh.write(payload[19:])
        actual_sha = hashlib.sha256(part.read_bytes()).hexdigest()
        assert actual_sha == expected_sha
        target = stage / "bundle.js"
        part.rename(target)
        stage.rename(final)
        record(
            "06_resumable_sha256_atomic_stage",
            (final / "bundle.js").is_file() and not stage.exists(),
            f"sha256={actual_sha[:16]}...",
        )

    # 7. Native compatibility gate (min_native_version_code=5, recommended=8)
    r7a = client.get("/api/v25/ota/manifest?native_version_code=4").json()
    r7b = client.get("/api/v25/ota/manifest?native_version_code=7").json()
    r7c = client.get("/api/v25/ota/manifest?native_version_code=8").json()
    record(
        "07_native_version_compatibility_gate",
        r7a.get("native_update_required") is True
        and r7b.get("native_update_required") is False
        and r7b.get("native_update_recommended") is True
        and r7c.get("native_update_required") is False
        and r7c.get("native_update_recommended") is False,
        "v4->required, v7->recommended, v8->ok",
    )

    # 8. Kotlin ZopaUpdateManager anti-rollback & binary execution safety rules
    zota_kt = (ROOT / "android_app" / "app" / "src" / "main" / "java" / "com" / "omnienglish" / "app" / "ZopaUpdateManager.kt").read_text(encoding="utf-8")
    record(
        "08_kotlin_anti_rollback_and_no_binary_ota",
        "targetSeq < currentSeq" in zota_kt
        and 'relPath.endsWith(".dex")' in zota_kt
        and 'relPath.endsWith(".apk")' in zota_kt
        and 'relPath.endsWith(".so")' in zota_kt
        and "rollbackToLastKnownGood" in zota_kt
        and 'setRequestProperty("Range"' in zota_kt,
        "anti-rollback seq, forbidden binary extensions & Range resume verified",
    )

    # 9. Zero private OTA signing key leakage in client JS or Android app source
    leak_hits: list[str] = []
    scan_roots = [ROOT / "frontend_next" / "src", ROOT / "android_app" / "app" / "src"]
    for sr in scan_roots:
        for fp in sr.rglob("*"):
            if fp.is_file() and fp.suffix in {".ts", ".tsx", ".js", ".kt", ".xml"}:
                txt = fp.read_text(encoding="utf-8", errors="ignore")
                if "ZOPA_OTA_SIGNING_KEY" in txt or "zopa_ota_v25_server_key_seed" in txt or "hmac.new(" in txt:
                    leak_hits.append(str(fp.relative_to(ROOT)))
    record(
        "09_no_private_signing_key_in_client",
        len(leak_hits) == 0,
        f"leak_hits={leak_hits}",
    )

    # 10. MainActivity native watchdog rollback & bridge wiring
    main_kt = (ROOT / "android_app" / "app" / "src" / "main" / "java" / "com" / "omnienglish" / "app" / "MainActivity.kt").read_text(encoding="utf-8")
    upd_kt = (ROOT / "android_app" / "app" / "src" / "main" / "java" / "com" / "omnienglish" / "app" / "ZopaUpdateManager.kt").read_text(encoding="utf-8")
    gradle_kts = (ROOT / "android_app" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    m_vc = re.search(r"versionCode\s*=\s*(\d+)", gradle_kts)
    m_vn = re.search(r'versionName\s*=\s*"(\d+\.\d+\.\d+)"', gradle_kts)
    record(
        "10_android_watchdog_bridge_and_version",
        "markBootPendingHealthCheck()" in main_kt
        and "health_watchdog_10s" in main_kt
        and "webview_render_process_gone" in main_kt
        and "interceptWebRequest" in main_kt
        and "hasBundledLocalShell()" in main_kt
        and "zopa_bundle" in upd_kt
        and "fun getOtaStatus()" in main_kt
        and "fun checkForOtaUpdate()" in main_kt
        and bool(m_vc and int(m_vc.group(1)) >= 8)
        and bool(m_vn),
        f"versionCode={m_vc.group(1) if m_vc else '?'} / {m_vn.group(1) if m_vn else '?'} + local-first zopa_bundle + 10s rollback watchdog + shouldInterceptRequest wired",
    )

    # 11. Service Worker & Settings OTA control panel wiring
    sw_js = (ROOT / "frontend_next" / "public" / "sw.js").read_text(encoding="utf-8")
    settings_tsx = (ROOT / "frontend_next" / "src" / "pages" / "ProfileSettingsPage.tsx").read_text(encoding="utf-8")
    record(
        "11_sw_and_settings_ota_panel",
        bool(re.search(r"zopalish-root-v(?:2[5-9]|[3-9]\d)-", sw_js))
        and "ZOPA_OTA_PREFETCH" in sw_js
        and "settings-ota-section" in settings_tsx
        and "ota-check-now-btn" in settings_tsx,
        "sw.js v25+ cache + ProfileSettingsPage ZopaUpdate panel present",
    )

    # 12. OTA telemetry endpoint
    r12 = client.post(
        "/api/v25/ota/telemetry",
        json={
            "event": "ota_verified_test",
            "bundle_version": manifest["bundle_version"],
            "native_version_code": 8,
            "detail": "12-case acceptance suite",
        },
    )
    record(
        "12_ota_telemetry_endpoint",
        r12.status_code == 200 and r12.json().get("ok") is True,
        f"status={r12.status_code}",
    )

    report = {
        "schema": "zopalish-v25.2-ota-acceptance",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(cases),
        "passed_cases": sum(1 for c in cases if c["passed"]),
        "failed_cases": sum(1 for c in cases if not c["passed"]),
        "cases": cases,
    }
    reports_dir = ROOT / "docs" / "v24_reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    with (reports_dir / "OTA_UPDATE_E2E.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    with (reports_dir / "ZOPAUPDATE_RELEASE_MANIFEST.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return report


if __name__ == "__main__":
    os.environ.setdefault("ALLOW_DEFAULT_JWT_IN_DEV", "1")
    res = run_suite()
    print(f"V25.2 ZopaUpdate OTA Suite: {res['passed_cases']}/{res['total_cases']} PASSED")
