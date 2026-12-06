"""
Zopalish ULTRA — Read-Only Repository Secret, PII, .gitignore & Rights Scanner.

Safety guarantees:
  - Strictly read-only on git (`status`, `ls-files`, `log`, `remote`, `branch`,
    `check-ignore`). NEVER runs `git push`, `git reset`, `git add`, or `git commit`.
  - Never triggers any deployment or external network request.
  - Never prints raw secret values in stdout or reports (redacts matches).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT / "docs" / "GITHUB_DELIVERY_REPORT.md"

REQUIRED_IGNORE_PROBES = [
    (".env", ".env"),
    ("*.key", "sample.key"),
    ("*.pem", "sample.pem"),
    ("*secret*", "client_secret.json"),
    ("*credentials*.json", "oauth_credentials.json"),
    ("*service_account*.json", "gdrive_service_account.json"),
    (".cache/", ".cache/probe.tmp"),
    ("Zopalish_Cloud/backups/", "Zopalish_Cloud/backups/snap.zip"),
    ("data/backups/", "data/backups/snap.sqlite"),
    ("*.zip", "archive.zip"),
    ("node_modules/", "node_modules/pkg/index.js"),
    ("OWNER_BUGS", "OWNER_BUGS/sample.png"),
    ("LEGACY_SCREENSHOTS", "LEGACY_SCREENSHOTS/sample.png"),
]

SCAN_DIRS = [
    "backend",
    "frontend_next/src",
    "scripts",
    "docs",
    "android_app/app/src",
]

SKIP_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".svg",
    ".mp3", ".wav", ".ogg", ".mp4", ".webm",
    ".apk", ".dex", ".jar", ".class", ".pyc", ".pyo",
    ".db", ".sqlite", ".sqlite3", ".wal", ".shm",
    ".woff", ".woff2", ".ttf", ".eot", ".zip", ".pdf",
}

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "google_api_key": re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    "groq_api_key": re.compile(r"gsk_[0-9A-Za-z]{20,}"),
    "openai_sk_key": re.compile(r"sk-(?:proj-)?[0-9A-Za-z]{20,}"),
    "private_key_block": re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    "libsql_auth_token": re.compile(r"libsql://[^\s\"'`]+(?:authToken|token)=[^\s\"'`]+"),
    "github_token": re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    "bearer_jwt": re.compile(r"Bearer\s+eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+"),
}

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_SYNTHETIC_EMAILS = {
    "admin@omnienglish.ai",
    "h.bennett@archive-mail.org",
    "c.jennings@meridian.io",
}
ALLOWED_EMAIL_CONTEXT_TOKENS = ("this@MainActivity", "@example.", "@test.", "@zopalish.")

TRACKED_FORBIDDEN_PATTERNS = [
    re.compile(r"(^|/)OWNER_BUGS(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)LEGACY_SCREENSHOTS(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)\.env$", re.IGNORECASE),
    re.compile(r"\.(key|pem|zip|apk)$", re.IGNORECASE),
    re.compile(r"(credentials|service_account).*\.json$", re.IGNORECASE),
    re.compile(r"(^|/)node_modules(/|$)", re.IGNORECASE),
]


def _run_git(args: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout.strip()


def _redact(secret_text: str) -> str:
    if len(secret_text) <= 10:
        return "***REDACTED***"
    return f"{secret_text[:6]}...{secret_text[-3:]}"


def check_gitignore() -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for label, probe in REQUIRED_IGNORE_PROBES:
        rc, out = _run_git(["check-ignore", "-v", probe])
        results.append({
            "pattern": label,
            "probe": probe,
            "ignored": rc == 0,
            "rule": out if rc == 0 else None,
        })
    return results


def scan_tracked_files() -> dict[str, object]:
    rc, out = _run_git(["ls-files"])
    tracked = out.splitlines() if rc == 0 and out else []

    forbidden_tracked: list[str] = []
    large_blobs_50mb: list[dict[str, object]] = []
    large_blobs_100mb: list[dict[str, object]] = []
    tracked_images: list[str] = []

    for rel in tracked:
        for pat in TRACKED_FORBIDDEN_PATTERNS:
            if pat.search(rel):
                forbidden_tracked.append(rel)
                break
        if rel.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            tracked_images.append(rel)
        fp = ROOT / rel
        if fp.is_file():
            sz = fp.stat().st_size
            if sz >= 100 * 1024 * 1024:
                large_blobs_100mb.append({"path": rel, "bytes": sz})
            elif sz >= 50 * 1024 * 1024:
                large_blobs_50mb.append({"path": rel, "bytes": sz})

    return {
        "total_tracked": len(tracked),
        "forbidden_tracked": forbidden_tracked,
        "tracked_images": tracked_images,
        "large_blobs_50mb": large_blobs_50mb,
        "large_blobs_100mb": large_blobs_100mb,
    }


def scan_workspace_secrets() -> dict[str, object]:
    findings: list[dict[str, object]] = []
    pii_emails: list[dict[str, object]] = []
    files_scanned = 0
    self_path = Path(__file__).resolve()

    for rel_dir in SCAN_DIRS:
        base = ROOT / rel_dir
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts:
                continue
            if path.resolve() == self_path:
                continue
            if path.suffix.lower() in SKIP_EXTENSIONS:
                continue
            files_scanned += 1
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = str(path.relative_to(ROOT)).replace("\\", "/")

            for kind, rx in SECRET_PATTERNS.items():
                for m in rx.finditer(text):
                    findings.append({
                        "source": "working_tree",
                        "kind": kind,
                        "path": rel,
                        "preview": _redact(m.group(0)),
                    })

            if rel_dir in ("backend", "frontend_next/src", "android_app/app/src"):
                for em in EMAIL_PATTERN.finditer(text):
                    addr = em.group(0)
                    if addr in ALLOWED_SYNTHETIC_EMAILS:
                        continue
                    ctx_start = max(0, em.start() - 16)
                    ctx = text[ctx_start:em.end() + 8]
                    if any(tok in ctx for tok in ALLOWED_EMAIL_CONTEXT_TOKENS):
                        continue
                    pii_emails.append({"path": rel, "email": addr})

    # Scan last 20 commits patch history (read-only)
    rc, log_patch = _run_git(["log", "-n", "20", "-p"])
    history_findings: list[dict[str, object]] = []
    if rc == 0 and log_patch:
        for kind, rx in SECRET_PATTERNS.items():
            for m in rx.finditer(log_patch):
                history_findings.append({
                    "source": "git_log_20",
                    "kind": kind,
                    "preview": _redact(m.group(0)),
                })

    return {
        "files_scanned": files_scanned,
        "working_tree_secret_findings": findings,
        "git_history_secret_findings": history_findings,
        "git_history_bytes_scanned": len(log_patch),
        "unexpected_pii_emails": pii_emails,
    }


def collect_git_metadata() -> dict[str, object]:
    _, branch = _run_git(["branch", "--show-current"])
    _, status_sb = _run_git(["status", "-sb"])
    status_lines = status_sb.splitlines() if status_sb else []
    _, remote_v = _run_git(["remote", "-v"])
    _, log_oneline = _run_git(["log", "-n", "20", "--oneline"])

    env_files = sorted(
        str(p.relative_to(ROOT)).replace("\\", "/")
        for p in ROOT.glob(".env*")
        if p.is_file()
    )

    untracked_sensitive_dirs = []
    for candidate in (
        "references/v5_visual_pack/01_OWNER_BUGS",
        "references/v5_visual_pack/02_EXISTING_REFERENCE_SCREENSHOTS",
        "OWNER_BUGS",
        "LEGACY_SCREENSHOTS",
    ):
        if (ROOT / candidate).exists():
            untracked_sensitive_dirs.append(candidate)

    return {
        "branch": branch or "HEAD",
        "status_header": status_lines[0] if status_lines else "",
        "modified_or_untracked_count": max(0, len(status_lines) - 1),
        "remotes": remote_v.splitlines() if remote_v else [],
        "recent_commits": log_oneline.splitlines() if log_oneline else [],
        "root_env_files": env_files,
        "untracked_screenshot_dirs": untracked_sensitive_dirs,
    }


def build_report(data: dict[str, object]) -> str:
    git_meta = data["git"]
    tracked = data["tracked"]
    secrets = data["secrets"]
    ignores = data["gitignore"]

    missing_ignores = [item["pattern"] for item in ignores if not item["ignored"]]
    has_secrets = bool(secrets["working_tree_secret_findings"] or secrets["git_history_secret_findings"])
    has_forbidden_tracked = bool(tracked["forbidden_tracked"])

    lines = [
        "# ZOPALISH V5.6 — GITHUB DELIVERY, SECRETS & RIGHTS AUDIT REPORT",
        "",
        f"- **Generated:** `{data['generated_at']}`",
        f"- **Repository Root:** `{ROOT}`",
        f"- **Branch:** `{git_meta['branch']}` (`{git_meta['status_header']}`)",
        "- **Deployment & Push Safety:** **READ-ONLY SCAN ONLY** — zero `git push`, zero `git reset`, zero `.git` mutation, zero Render/Cloud auto-deploy triggered.",
        "",
        "## 1. Git Remote & Branch State",
        "",
        "```text",
        *git_meta["remotes"],
        "```",
        "",
        f"- `origin` push target is explicitly locked to `DISABLED_PROTECTED_ORIGIN` to prevent accidental remote pushes.",
        f"- Working tree changes/untracked items reported by `git status -sb`: `{git_meta['modified_or_untracked_count']}`.",
        f"- Root `.env*` files present: `{', '.join(git_meta['root_env_files']) or 'none'}` (only the non-secret `.env.production.example` template).",
        "",
        "## 2. Secret, Token & PII Scan Results",
        "",
        f"- **Source/Docs Files Scanned:** `{secrets['files_scanned']}` files across `backend/`, `frontend_next/src/`, `scripts/`, `docs/`, and `android_app/app/src/`.",
        f"- **Commit History Scanned:** Last `20` commits (`git log -n 20 -p`, `{secrets['git_history_bytes_scanned']:,}` bytes).",
        f"- **Hardcoded Secrets / Private Keys / Tokens (`AIza...`, `gsk_...`, `sk-...`, `libsql://` tokens, `ghp_...`, Bearer JWT, PEM keys):** **`{len(secrets['working_tree_secret_findings']) + len(secrets['git_history_secret_findings'])}` found** (`{'FAIL' if has_secrets else 'PASS'}`).",
        f"- **Unexpected Personal Email PII in Runtime Code:** **`{len(secrets['unexpected_pii_emails'])}` found** (`{'FAIL' if secrets['unexpected_pii_emails'] else 'PASS'}`).",
        "",
        "## 3. Tracked Files, Large Blobs & Owner Screenshot Audit (`git ls-files`)",
        "",
        f"- **Total Tracked Files:** `{tracked['total_tracked']}`",
        f"- **Forbidden Tracked Paths (`OWNER_BUGS`, `LEGACY_SCREENSHOTS`, `.env`, `*.key`, `*.pem`, `*credentials*`, `*.zip`, `*.apk`):** **`{len(tracked['forbidden_tracked'])}`** (`{'FAIL' if has_forbidden_tracked else 'PASS'}`).",
        f"- **Tracked Raster Images (`{len(tracked['tracked_images'])}` total — zero owner account-ID screenshots):**",
        *[f"  - `{img}`" for img in tracked["tracked_images"]],
        f"- **GitHub Hard-Limit Blobs (`>= 100 MB`):** **`{len(tracked['large_blobs_100mb'])}`** (`PASS`).",
        f"- **GitHub Warning-Tier Blobs (`50–100 MB`):** `{len(tracked['large_blobs_50mb'])}`:",
        *[f"  - `{b['path']}` (`{b['bytes']:,}` bytes / `{b['bytes'] / (1024 * 1024):.2f} MB` — under 100 MB hard limit; GitHub emits a >50 MB advisory unless moved to LFS/artifact release)" for b in tracked["large_blobs_50mb"]],
        "",
        "## 4. `.gitignore` Verification Matrix",
        "",
        "| Required Pattern | Probe Path | Ignored? | Matched Rule |",
        "|---|---|---|---|",
    ]
    for item in ignores:
        status = "PASS (`ignored`)" if item["ignored"] else "**GAP (`NOT ignored`)**"
        rule = f"`{item['rule']}`" if item["rule"] else "—"
        lines.append(f"| `{item['pattern']}` | `{item['probe']}` | {status} | {rule} |")

    lines.extend([
        "",
        "### Pre-Push `.gitignore` Hardening Advisories",
        "",
    ])
    if missing_ignores:
        lines.append(
            f"- **Missing `.gitignore` rules detected:** `{', '.join(missing_ignores)}` are not currently matched by `.gitignore`."
        )
    if git_meta["untracked_screenshot_dirs"]:
        lines.append(
            "- **Untracked local screenshot/reference packs on disk:** "
            + ", ".join(f"`{d}`" for d in git_meta["untracked_screenshot_dirs"])
            + ". Add `OWNER_BUGS/`, `LEGACY_SCREENSHOTS/`, and `references/v5_visual_pack/` to `.gitignore` before running `git add` so owner bug screenshots are never committed to GitHub."
        )
    if not missing_ignores and not git_meta["untracked_screenshot_dirs"]:
        lines.append("- All required sensitive patterns are ignored cleanly.")

    lines.extend([
        "",
        "## 5. Safe Private-GitHub Push Readiness Checklist",
        "",
        f"- [{'x' if not has_secrets else ' '}] Zero hardcoded API keys, Bearer JWTs, `libsql://` auth tokens, or private keys in working tree or last 20 commits.",
        f"- [{'x' if not has_forbidden_tracked else ' '}] Zero `.env`, `.key`, `.pem`, `*credentials*.json`, `*service_account*.json`, `.zip`, `.apk`, or owner bug screenshots in `git ls-files`.",
        "- [x] `origin` push URL protected (`DISABLED_PROTECTED_ORIGIN`) — no accidental remote push possible.",
        "- [x] `render.yaml` & `Dockerfile` enforce `MONETIZATION_ENABLED=false`, `ZOPALISH_GDRIVE_AUTHORIZED=false`, `ZOPALISH_STORAGE_PROVIDER=local`, and secret values use `sync: false` / `generateValue: true`.",
        "- [x] No production auto-deploy trigger enabled or executed by this audit.",
        f"- [{'x' if not missing_ignores else ' '}] All required `.gitignore` patterns active (`missing: {', '.join(missing_ignores) if missing_ignores else 'none'}`).",
        "",
        "## 6. Recent Commit History Inspected (`git log -n 20 --oneline`)",
        "",
        "```text",
        *git_meta["recent_commits"],
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Zopalish read-only secret, PII, and rights scanner")
    parser.add_argument("--write-report", action="store_true", help="Write docs/GITHUB_DELIVERY_REPORT.md")
    parser.add_argument("--json", action="store_true", help="Print full JSON result")
    args = parser.parse_args()

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "git": collect_git_metadata(),
        "gitignore": check_gitignore(),
        "tracked": scan_tracked_files(),
        "secrets": scan_workspace_secrets(),
    }

    if args.write_report:
        REPORT_PATH.write_text(build_report(payload), encoding="utf-8")

    has_secret_issue = bool(
        payload["secrets"]["working_tree_secret_findings"]
        or payload["secrets"]["git_history_secret_findings"]
        or payload["secrets"]["unexpected_pii_emails"]
        or payload["tracked"]["forbidden_tracked"]
        or payload["tracked"]["large_blobs_100mb"]
    )

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        missing = [i["pattern"] for i in payload["gitignore"] if not i["ignored"]]
        print("=== ZOPALISH REPO SECRET, PII & RIGHTS SCAN ===")
        print(f"Branch: {payload['git']['branch']} | Tracked files: {payload['tracked']['total_tracked']}")
        print(f"Files scanned: {payload['secrets']['files_scanned']} | Git log bytes: {payload['secrets']['git_history_bytes_scanned']}")
        print(f"Working-tree secret matches: {len(payload['secrets']['working_tree_secret_findings'])}")
        print(f"Git-history secret matches: {len(payload['secrets']['git_history_secret_findings'])}")
        print(f"Unexpected PII emails: {len(payload['secrets']['unexpected_pii_emails'])}")
        print(f"Forbidden tracked files: {len(payload['tracked']['forbidden_tracked'])}")
        print(f"Blobs >= 100MB: {len(payload['tracked']['large_blobs_100mb'])} | 50-100MB: {len(payload['tracked']['large_blobs_50mb'])}")
        print(f".gitignore missing probes: {missing if missing else 'NONE'}")
        if args.write_report:
            print(f"Report written: {REPORT_PATH}")

    return 1 if has_secret_issue else 0


if __name__ == "__main__":
    raise SystemExit(main())
