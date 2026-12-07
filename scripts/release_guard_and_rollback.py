"""
Zopalish CI/CD Quality Gate, Post-Deploy Production Verifier & Safe Non-Destructive Rollback Helper.

Modes:
  - verify-prod: Polls production /health & /health/ready + Turso backend + V24 endpoints + assets + Range 206.
  - check-ci:    Verifies GitHub Actions "Zopalish CI" passed for a given commit SHA before promotion/release.
  - rollback-plan: Prints or executes safe non-destructive `git revert --no-edit <bad_sha>` (never force-pushes
                   and never deletes user/Turso data).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent


def verify_prod(base_url: str, expected_tag: str | None, retries: int, interval: int) -> int:
    base = base_url.rstrip("/")
    last_err = ""
    hj: dict[str, Any] = {}
    hrj: dict[str, Any] = {}

    for attempt in range(1, max(1, retries) + 1):
        try:
            with httpx.Client(base_url=base, timeout=20.0, follow_redirects=True) as client:
                h = client.get("/health")
                hr = client.get("/health/ready")
                if h.status_code != 200 or hr.status_code != 200:
                    last_err = f"attempt {attempt}: /health={h.status_code}, /health/ready={hr.status_code}"
                    raise RuntimeError(last_err)
                hj = h.json()
                hrj = hr.json()
                if hj.get("status") != "ok" or hrj.get("ready") is not True:
                    last_err = f"attempt {attempt}: unready health payload {hj} / {hrj}"
                    raise RuntimeError(last_err)
                if expected_tag and hj.get("release_tag") != expected_tag:
                    last_err = f"attempt {attempt}: release_tag={hj.get('release_tag')!r} != {expected_tag!r}"
                    raise RuntimeError(last_err)

                assert hj.get("cloud_backend") == "turso", f"Expected cloud_backend=turso, got {hj}"
                assert hj.get("monetization_enabled") is False, hj

                for path in (
                    "/assets/brand/zopa-official-avatar.png",
                    "/assets/brand/zopa-official-cutout.png",
                    "/games/NEW_GAME_MANIFEST.json",
                    "/games/hellshard/index.html",
                    "/api/v25/gamehub/catalog",
                    "/api/v17/cefr/matrix",
                    "/api/media/animal-sounds/audit",
                    "/api/v24/animal-sounds/audit",
                ):
                    r = client.get(path)
                    assert r.status_code == 200, f"GET {path} -> {r.status_code}"

                for retired in ("/games/neverwell-moor/index.html", "/games/gothicvania-cemetery/index.html"):
                    r_ret = client.get(retired)
                    assert r_ret.status_code in (404, 410), f"Legacy game still active {retired}: {r_ret.status_code}"

                rng = client.get(
                    "/assets/music_vocals/schumann_heink_danny_boy_1917.ogg",
                    headers={"Range": "bytes=0-1023"},
                )
                assert rng.status_code == 206 and len(rng.content) == 1024, f"Range -> {rng.status_code}"

                cr = client.get("/api/v17/classrooms")
                assert cr.status_code == 401, f"Unauth classroom -> {cr.status_code}"

                vs = client.post(
                    "/api/v24/visit-signal",
                    json={"route": "/home", "source": "post_deploy_guard"},
                )
                assert vs.status_code == 202, f"visit-signal -> {vs.status_code}"

                print(
                    json.dumps(
                        {
                            "ok": True,
                            "attempt": attempt,
                            "base_url": base,
                            "release_tag": hj.get("release_tag"),
                            "build_id": hj.get("build_id"),
                            "cloud_backend": hj.get("cloud_backend"),
                            "layers_verified": len(hrj.get("layers") or {}),
                        },
                        indent=2,
                    )
                )
                return 0
        except Exception as exc:
            last_err = str(exc)
            print(f"[verify-prod] waiting ({attempt}/{retries}): {last_err}", file=sys.stderr)
            if attempt < retries:
                time.sleep(interval)

    print(f"FAIL: Production verification failed: {last_err}", file=sys.stderr)
    return 1


def check_ci(repo: str, sha: str, workflow_name: str = "Zopalish CI") -> int:
    url = f"https://api.github.com/repos/{repo}/actions/runs?head_sha={sha}&per_page=20"
    req = urllib.request.Request(url, headers={"User-Agent": "zopalish-release-guard"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            runs = json.loads(resp.read().decode("utf-8")).get("workflow_runs") or []
    except urllib.error.URLError as exc:
        print(f"FAIL: Could not query GitHub Actions API: {exc}", file=sys.stderr)
        return 1

    matching = [r for r in runs if r.get("name") == workflow_name]
    if not matching:
        print(f"FAIL: No '{workflow_name}' run found for SHA {sha}", file=sys.stderr)
        return 1

    latest = matching[0]
    summary = {
        "run_id": latest.get("id"),
        "run_number": latest.get("run_number"),
        "status": latest.get("status"),
        "conclusion": latest.get("conclusion"),
        "html_url": latest.get("html_url"),
    }
    print(json.dumps(summary, indent=2))
    if latest.get("status") != "completed" or latest.get("conclusion") != "success":
        print("FAIL: Quality gate blocked — CI has not passed.", file=sys.stderr)
        return 1
    return 0


def rollback_plan(bad_sha: str, execute: bool) -> int:
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", f"{bad_sha}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        print(f"FAIL: Invalid commit SHA: {bad_sha}", file=sys.stderr)
        return 1
    resolved = proc.stdout.strip()
    parent_check = subprocess.run(
        ["git", "-C", str(ROOT), "rev-list", "--parents", "-n", "1", resolved],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip().split()
    is_merge = len(parent_check) > 2
    cmd = ["git", "-C", str(ROOT), "revert", "--no-edit"]
    if is_merge:
        cmd.extend(["-m", "1"])
    cmd.append(resolved)

    print(json.dumps({"safe_revert_cmd": " ".join(cmd), "is_merge": is_merge, "force_push": False}, indent=2))
    if execute:
        res = subprocess.run(cmd, check=False)
        return res.returncode
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Zopalish release quality gate & rollback guard")
    parser.add_argument("--mode", required=True, choices=["verify-prod", "check-ci", "rollback-plan"])
    parser.add_argument("--base-url", default="https://zopalish.id.vn")
    parser.add_argument("--expected-tag", default=None)
    parser.add_argument("--retries", type=int, default=12)
    parser.add_argument("--interval", type=int, default=15)
    parser.add_argument("--repo", default="nonamevn1206/web-hoc-tap-vip")
    parser.add_argument("--sha", default="")
    parser.add_argument("--bad-sha", default="")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    if args.mode == "verify-prod":
        return verify_prod(args.base_url, args.expected_tag, args.retries, args.interval)
    if args.mode == "check-ci":
        if not args.sha:
            print("--sha is required for check-ci", file=sys.stderr)
            return 2
        return check_ci(args.repo, args.sha)
    if not args.bad_sha:
        print("--bad-sha is required for rollback-plan", file=sys.stderr)
        return 2
    return rollback_plan(args.bad_sha, args.execute)


if __name__ == "__main__":
    raise SystemExit(main())
