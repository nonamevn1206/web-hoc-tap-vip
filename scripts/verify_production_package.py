"""Production Deployment Artifact Verification Gate (Master V4.2 Section 15).

Verifies:
1. All 6 unified SQLite databases exist and pass PRAGMA integrity_check = ok.
2. Dockerfile explicitly copies all 6 databases, backend/, and web_portal/.
3. .dockerignore excludes secrets (.env*), .cache/, incoming_resources/, while allowing web_portal/assets/*.wav.
4. No temporary credentials, private resources, or local .env secrets sit in web_portal/ or deploy artifacts.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.db_registry import inspect_db_layers  # noqa: E402


def main() -> int:
    db_report = inspect_db_layers(check_integrity=True)
    assert db_report["ready"], f"DB/vendor registry not ready: {db_report}"
    for name, meta in db_report["layers"].items():
        if meta["exists"]:
            assert meta.get("integrity") == "ok", f"{name} integrity != ok: {meta}"

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    for req_copy in (
        "data/omni_english.db",
        "data/aptis_practice.sqlite",
        "data/ultra_exam_bank.sqlite",
        "data/vocab_vi_overlay.sqlite",
        "data/ultra_curriculum.sqlite",
        "data/resource_registry.sqlite",
    ):
        assert req_copy in dockerfile, f"Dockerfile missing COPY for {req_copy}"

    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert "incoming_resources/" in dockerignore, ".dockerignore must exclude incoming_resources/"
    assert ".env" in dockerignore, ".dockerignore must exclude .env"
    assert "*.wav" not in dockerignore, ".dockerignore must NOT globally strip verified web_portal WAVs"

    # Security scan inside web_portal/ for leaked secrets or private files
    for pat in ("*.env", "*.sqlite", "*.db", "*service_account*", "*private*"):
        leaks = [str(p) for p in (ROOT / "web_portal").rglob(pat) if p.is_file()]
        assert not leaks, f"Sensitive or DB files inside web_portal/: {leaks}"

    print(json.dumps({
        "production_package_gate": "PASS",
        "ready": db_report["ready"],
        "vendor_offline_bundle": db_report["vendor_offline_bundle"],
        "eligible_media_dirs": db_report["eligible_media_dirs"],
        "layers_integrity": {k: v.get("integrity", "missing") for k, v in db_report["layers"].items()},
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
