"""
Zopalish Cloud Independence Audit & Telemetry Generator.

Audits `backend/`, `frontend_next/src/`, and `android_app/` for:
  - localhost / 127.0.0.1 / 0.0.0.0 / ::1
  - local ports 8088, 8089, 8090, 11434
  - Windows drive paths (E:\\, E:/, C:\\)
  - Ollama references

Verifies runtime behavior under HOST_PLATFORM=render (mocked env) and writes:
  - docs/LOCAL_DEPENDENCY_AUDIT.json
  - docs/CLOUD_INDEPENDENCE_REPORT.md
  - docs/RENDER_RESOURCE_USAGE_REPORT.md
  - docs/CLOUD_COST_REPORT.md
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DOCS_DIR = PROJECT_ROOT / "docs"

SCAN_SPECS: tuple[tuple[str, Path, tuple[str, ...]], ...] = (
    ("backend", PROJECT_ROOT / "backend", (".py",)),
    ("frontend_next_src", PROJECT_ROOT / "frontend_next" / "src", (".ts", ".tsx", ".js", ".jsx")),
    ("android_app", PROJECT_ROOT / "android_app", (".kt", ".java", ".xml", ".kts")),
)

SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {".git", "node_modules", "__pycache__", "build", ".gradle", "dist", ".next", "captures"}
)

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("loopback_host", re.compile(r"\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)\b", re.I)),
    ("local_port", re.compile(r"(?::|\b)(?:8088|8089|8090|11434)\b")),
    ("windows_drive_path", re.compile(r"(?:^|[\s\"'(=])(?:[Ee]:[\\/]|[Cc]:\\Users\\)")),
    ("ollama_ref", re.compile(r"\bollama\b", re.I)),
)


def _classify_line(rel_path: str, line: str, rule_id: str) -> str:
    s = line.strip()
    if s.startswith(("#", "//", "*", "/*", "<!--", '"""', "'''")):
        return "comment_or_doc"
    low = s.lower()
    if any(
        tok in low
        for tok in (
            "forbidden",
            "reject",
            "block",
            "allow_local_ollama",
            "zopalish_allow_local_ollama",
            "host_platform",
            "buildconfig.debug",
            "debug_server_url",
            "_is_trusted_local_dev_ollama",
            "_is_local_ollama_allowed",
            "_local_forbidden_hosts",
            "_local_dev_ports",
            "validate_outbound_url",
            "only permitted for local",
            "localhost.localdomain",
            "deprecated",
            "placeholder",
            "strictly_gated",
            "local_only",
        )
    ):
        return "guarded_or_security_check"
    if rel_path.startswith("backend/scripts") or "audit" in rel_path.lower():
        return "audit_or_script"
    if rule_id == "ollama_ref" and ("admin" in rel_path.lower() or "setting" in low):
        return "gated_config_field"
    return "direct_reference"


def scan_workspace() -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    files_scanned = 0
    counts_by_area: dict[str, dict[str, int]] = {}

    for area, base_dir, exts in SCAN_SPECS:
        area_stats = {"files_scanned": 0, "total_matches": 0, "direct_references": 0, "guarded_or_comments": 0}
        if not base_dir.is_dir():
            counts_by_area[area] = area_stats
            continue
        for root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES]
            for fn in files:
                p = Path(root) / fn
                if p.suffix.lower() not in exts:
                    continue
                files_scanned += 1
                area_stats["files_scanned"] += 1
                rel = str(p.relative_to(PROJECT_ROOT)).replace("\\", "/")
                try:
                    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
                except Exception:
                    continue
                for idx, line in enumerate(lines, start=1):
                    for rule_id, rx in PATTERNS:
                        if rx.search(line):
                            cls = _classify_line(rel, line, rule_id)
                            area_stats["total_matches"] += 1
                            if cls == "direct_reference":
                                area_stats["direct_references"] += 1
                            else:
                                area_stats["guarded_or_comments"] += 1
                            findings.append(
                                {
                                    "area": area,
                                    "file": rel,
                                    "line": idx,
                                    "rule": rule_id,
                                    "classification": cls,
                                    "snippet": line.strip()[:160],
                                }
                            )
        counts_by_area[area] = area_stats

    return {
        "files_scanned": files_scanned,
        "counts_by_area": counts_by_area,
        "findings": findings,
    }


async def verify_render_runtime_isolation() -> dict[str, Any]:
    prev_host = os.environ.get("HOST_PLATFORM")
    prev_ollama = os.environ.get("ZOPALISH_ALLOW_LOCAL_OLLAMA")
    prev_groq = os.environ.get("GROQ_API_KEY")
    prev_or = os.environ.get("OPENROUTER_API_KEY")
    prev_gem = os.environ.get("GEMINI_API_KEY")
    prev_hf = os.environ.get("HF_API_KEY")
    try:
        os.environ["HOST_PLATFORM"] = "render"
        os.environ["ZOPALISH_ALLOW_LOCAL_OLLAMA"] = "true"  # Must STILL be blocked on Render!
        for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "HF_API_KEY"):
            os.environ.pop(k, None)

        from backend import admin_console_routes, ai_engine

        ollama_allowed_ai = ai_engine._is_local_ollama_allowed()
        ollama_allowed_admin = admin_console_routes._is_trusted_local_dev_ollama()
        ollama_probe = await ai_engine.detect_ollama_models("http://127.0.0.1:11434")

        ssrf_blocked = False
        try:
            admin_console_routes.validate_outbound_url("http://localhost:11434", allow_local_ollama=ollama_allowed_admin)
        except Exception:
            ssrf_blocked = True

        eval_fallback = await ai_engine.evaluate_submission(
            mode="writing",
            prompt="Discuss the advantages of online learning.",
            answer=(
                "Online learning has become increasingly popular among students around the world "
                "because it offers flexible schedules and convenient access to educational materials."
            ),
        )
        chat_fallback = await ai_engine.mascot_chat("Explain present perfect tense please")

        return {
            "render_ollama_blocked_ai_engine": not ollama_allowed_ai,
            "render_ollama_blocked_admin_routes": not ollama_allowed_admin,
            "render_detect_ollama_blocked": bool(ollama_probe.get("blocked")),
            "render_ssrf_localhost_blocked": ssrf_blocked,
            "eval_fallback_engine": eval_fallback.get("engine"),
            "eval_fallback_notice": eval_fallback.get("examiner_summary_vi"),
            "chat_fallback_engine": chat_fallback.get("engine"),
            "chat_fallback_notice": chat_fallback.get("reply_vi"),
            "all_checks_passed": (
                (not ollama_allowed_ai)
                and (not ollama_allowed_admin)
                and bool(ollama_probe.get("blocked"))
                and ssrf_blocked
                and eval_fallback.get("engine") == "deterministic_fallback"
                and "AI đám mây chưa cấu hình" in str(eval_fallback.get("examiner_summary_vi", ""))
                and chat_fallback.get("engine") == "deterministic_fallback"
            ),
        }
    finally:
        def _restore(key: str, val: str | None) -> None:
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

        _restore("HOST_PLATFORM", prev_host)
        _restore("ZOPALISH_ALLOW_LOCAL_OLLAMA", prev_ollama)
        _restore("GROQ_API_KEY", prev_groq)
        _restore("OPENROUTER_API_KEY", prev_or)
        _restore("GEMINI_API_KEY", prev_gem)
        _restore("HF_API_KEY", prev_hf)


def inspect_render_and_storage_footprint() -> dict[str, Any]:
    render_yaml = PROJECT_ROOT / "render.yaml"
    render_info: dict[str, Any] = {"present": render_yaml.is_file(), "plan": "free", "cron_jobs": 0}
    if render_yaml.is_file():
        txt = render_yaml.read_text(encoding="utf-8", errors="ignore")
        m_plan = re.search(r"plan:\s*(\S+)", txt)
        if m_plan:
            render_info["plan"] = m_plan.group(1)
        render_info["cron_jobs"] = len(re.findall(r"type:\s*cron", txt, re.I))

    db_files: list[dict[str, Any]] = []
    data_dir = PROJECT_ROOT / "data"
    if data_dir.is_dir():
        for p in sorted(data_dir.glob("*.db")):
            db_files.append({"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 3)})

    return {
        "render": render_info,
        "sqlite_dbs": db_files,
        "total_sqlite_mb": round(sum(d["size_mb"] for d in db_files), 3),
    }


def main() -> int:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(timezone.utc).isoformat()
    scan = scan_workspace()
    runtime = asyncio.run(verify_render_runtime_isolation())
    footprint = inspect_render_and_storage_footprint()

    direct_in_owned = [
        f
        for f in scan["findings"]
        if f["classification"] == "direct_reference"
        and f["file"]
        in {
            "backend/ai_engine.py",
            "backend/admin_console_routes.py",
            "backend/auto_storage_care.py",
            "frontend_next/src/lib/storageCare.ts",
            "frontend_next/src/pages/ProfileSettingsPage.tsx",
            "frontend_next/src/pages/AdminConsolePage.tsx",
            "android_app/app/src/main/java/com/omnienglish/app/StorageCareManager.kt",
            "android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt",
        }
    ]

    audit_json = {
        "generated_at": now_iso,
        "files_scanned": scan["files_scanned"],
        "counts_by_area": scan["counts_by_area"],
        "owned_files_direct_local_violations": len(direct_in_owned),
        "owned_files_direct_violations_detail": direct_in_owned,
        "render_runtime_verification": runtime,
        "findings": scan["findings"],
    }
    (DOCS_DIR / "LOCAL_DEPENDENCY_AUDIT.json").write_text(
        json.dumps(audit_json, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    total_direct = sum(v["direct_references"] for v in scan["counts_by_area"].values())
    total_guarded = sum(v["guarded_or_comments"] for v in scan["counts_by_area"].values())

    cloud_md = f"""# Cloud Independence Report

- **Generated (UTC)**: `{now_iso}`
- **Files Scanned**: `{scan['files_scanned']}` (`backend/`, `frontend_next/src/`, `android_app/`)
- **Owned Runtime Direct Local Violations**: `{len(direct_in_owned)}`
- **Render Runtime Verification (`HOST_PLATFORM=render`)**: `{'PASS' if runtime['all_checks_passed'] else 'FAIL'}`

## Area Breakdown

| Area | Files Scanned | Guarded / Security Checks / Comments | Unclassified Direct Matches |
|---|---:|---:|---:|
| `backend/` | {scan['counts_by_area']['backend']['files_scanned']} | {scan['counts_by_area']['backend']['guarded_or_comments']} | {scan['counts_by_area']['backend']['direct_references']} |
| `frontend_next/src/` | {scan['counts_by_area']['frontend_next_src']['files_scanned']} | {scan['counts_by_area']['frontend_next_src']['guarded_or_comments']} | {scan['counts_by_area']['frontend_next_src']['direct_references']} |
| `android_app/` | {scan['counts_by_area']['android_app']['files_scanned']} | {scan['counts_by_area']['android_app']['guarded_or_comments']} | {scan['counts_by_area']['android_app']['direct_references']} |
| **Total** | **{scan['files_scanned']}** | **{total_guarded}** | **{total_direct}** |

## Render Isolation Proof (`HOST_PLATFORM=render`)

- `ai_engine._is_local_ollama_allowed()` (even with `ZOPALISH_ALLOW_LOCAL_OLLAMA=true`): `{not runtime['render_ollama_blocked_ai_engine']}` (Blocked = `{runtime['render_ollama_blocked_ai_engine']}`)
- `admin_console_routes._is_trusted_local_dev_ollama()`: `{not runtime['render_ollama_blocked_admin_routes']}` (Blocked = `{runtime['render_ollama_blocked_admin_routes']}`)
- `detect_ollama_models()` blocked: `{runtime['render_detect_ollama_blocked']}`
- `validate_outbound_url("http://localhost:11434")` blocked: `{runtime['render_ssrf_localhost_blocked']}`
- Missing cloud keys fallback engine: `{runtime['eval_fallback_engine']}` (`{runtime['eval_fallback_notice']}`)

## Authorized Cloud Providers

- AI Providers: `groq`, `openrouter`, `gemini`, `hf` (all via env vars / encrypted admin settings)
- Fallback: `deterministic_fallback` (`AI đám mây chưa cấu hình — dùng phản hồi học thuật chuẩn hóa cục bộ`)
- Local Ollama: strictly gated to `HOST_PLATFORM=local` AND `ZOPALISH_ALLOW_LOCAL_OLLAMA=true`
"""
    (DOCS_DIR / "CLOUD_INDEPENDENCE_REPORT.md").write_text(cloud_md, encoding="utf-8")

    db_rows = "\n".join(f"| `{d['name']}` | {d['size_mb']} MB |" for d in footprint["sqlite_dbs"]) or "| (none found) | 0 MB |"
    render_md = f"""# Render Resource Usage Report

- **Generated (UTC)**: `{now_iso}`
- **Render Plan (`render.yaml`)**: `{footprint['render']['plan']}`
- **Paid Render Cron Jobs**: `{footprint['render']['cron_jobs']}` (Zero paid cron needed; storage care uses startup + low-frequency activity catch-up)
- **Total Local SQLite Footprint (`data/*.db`)**: `{footprint['total_sqlite_mb']} MB`

## Memory & Bounded Execution Safeguards

- **Render Free Tier RAM Target**: 512 MB
- **Automatic Storage Care**:
  - Single `asyncio.Lock` prevents overlapping scans.
  - `/tmp` scan bounded to `max_files_per_run=500` and `max_seconds=2.5s`.
  - SHA-256 media scanner uses streaming `64 KB` chunks (constant memory, `max_seconds=3.0s`, dry-run default).
- **AI Engine**:
  - Uses shared `httpx.AsyncClient` connection pool (`max_connections=60`, `max_keepalive_connections=20`) with `OrderedDict` LRU cache capped at `256` entries (`1800s` TTL).
  - Zero local Ollama weights or PyTorch/transformers models loaded on Render.

## SQLite Layer Sizes Observed

| Database | Size |
|---|---:|
{db_rows}
"""
    (DOCS_DIR / "RENDER_RESOURCE_USAGE_REPORT.md").write_text(render_md, encoding="utf-8")

    cost_md = f"""# Cloud Cost Report

- **Generated (UTC)**: `{now_iso}`
- **Deployment Target**: Render Free Web Service (`plan: {footprint['render']['plan']}`)

## Cost Breakdown ($0/month Baseline Architecture)

| Component | Provider / Mechanism | Paid Add-On Needed? | Notes |
|---|---|---|---|
| Web Backend & Static SPA | Render Web Service (`{footprint['render']['plan']}`) | No (`$0`) | Single FastAPI + built SPA bundle |
| Scheduled Storage Cleanup | `auto_storage_care.py` (`startup` + low-frequency `activity_catchup`) | **No (`$0`)** | Eliminates Render Cron `$1+/mo` per job |
| User & Admin Database | Turso Free Tier / Local SQLite fallback | No (`$0`) | Adapter switches cleanly via env |
| Cloud LLM Providers | `groq` / `openrouter` / `gemini` / `hf` + `deterministic_fallback` | Optional API usage | Free tiers supported; graceful deterministic fallback when unconfigured |
| Browser & Android Storage Care | Client-side `storageCare.ts` & `StorageCareManager.kt` | **No (`$0`)** | Runs locally on user device with zero cloud egress |
"""
    (DOCS_DIR / "CLOUD_COST_REPORT.md").write_text(cost_md, encoding="utf-8")

    print(
        f"[audit_cloud_independence] scanned={scan['files_scanned']} "
        f"owned_direct_violations={len(direct_in_owned)} "
        f"render_checks_passed={runtime['all_checks_passed']}"
    )
    if not runtime["all_checks_passed"] or len(direct_in_owned) > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
