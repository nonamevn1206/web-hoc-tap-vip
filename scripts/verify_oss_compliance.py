"""
Zopalish Automated Open-Source & Copyright Compliance Gate.

Runs locally and in CI (.github/workflows/ci.yml) to verify:
1. Canonical 21-line OSI MIT LICENSE in repo root.
2. Required OSS governance, legal, citation, and Dependabot files exist.
3. Full verbatim license texts exist in LICENSES/ (9 required texts, each > 500 B).
4. Every bundled HTML5 game folder in frontend_next/public/games/ has a LICENSE
   file, and excluded GPL games (hextris, clumsy_bird) are absent.
5. data/omni_english.db music_tracks stores ZERO lyrics for non-PD/non-original
   commercial tracks, and retains >= 8 verified PD/Original tracks.
6. Media provenance manifests contain ZERO NC, ND, or All-Rights-Reserved entries.
7. backend/server.py keeps Zero-PII & legal defaults disabled/safe by default.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_DOCS = [
    "README.md",
    "LICENSE",
    "NOTICE",
    "THIRD_PARTY_LICENSES.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "GOVERNANCE.md",
    "CHANGELOG.md",
    "SUPPORT.md",
    "CITATION.cff",
    "DATA_SOURCES.md",
    "data/README_LICENSES.md",
    ".github/CODEOWNERS",
    ".github/dependabot.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
]

REQUIRED_LICENSE_TEXTS = [
    "MIT.txt",
    "GPL-3.0-only.txt",
    "Apache-2.0.txt",
    "BSD-3-Clause.txt",
    "ISC.txt",
    "Unlicense.txt",
    "CC0-1.0.txt",
    "CC-BY-4.0.txt",
    "CC-BY-SA-4.0.txt",
]

EXCLUDED_GPL_GAMES = {"hextris", "clumsy_bird", "clumsy-bird"}
FORBIDDEN_LICENSE_RE = re.compile(r"(\bCC\s+BY(?:-SA)?-N[CD]\b|\bNC\b|\bND\b|all rights reserved)", re.I)


def fail(errors: list[str], msg: str) -> None:
    errors.append(msg)


def check_root_license(errors: list[str]) -> None:
    lic = ROOT / "LICENSE"
    if not lic.is_file():
        fail(errors, "Missing root LICENSE file")
        return
    lines = lic.read_text(encoding="utf-8").splitlines()
    if len(lines) != 21 or lines[0].strip() != "MIT License":
        fail(errors, f"Root LICENSE must be canonical 21-line OSI MIT text (got {len(lines)} lines, first={lines[0]!r})")


def check_required_docs(errors: list[str]) -> None:
    for rel in REQUIRED_DOCS:
        p = ROOT / rel
        if not p.is_file() or p.stat().st_size == 0:
            fail(errors, f"Missing or empty required OSS file: {rel}")


def check_licenses_dir(errors: list[str]) -> None:
    lic_dir = ROOT / "LICENSES"
    if not lic_dir.is_dir():
        fail(errors, "Missing LICENSES/ directory")
        return
    for name in REQUIRED_LICENSE_TEXTS:
        p = lic_dir / name
        if not p.is_file() or p.stat().st_size <= 500:
            size = p.stat().st_size if p.is_file() else 0
            fail(errors, f"Missing or truncated LICENSES/{name} ({size} bytes)")


def check_games(errors: list[str]) -> int:
    games_dir = ROOT / "frontend_next" / "public" / "games"
    if not games_dir.is_dir():
        fail(errors, "Missing frontend_next/public/games/")
        return 0
    checked = 0
    for entry in sorted(games_dir.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name.lower() in EXCLUDED_GPL_GAMES:
            fail(errors, f"Excluded GPL game directory present: {entry.name}")
            continue
        lic_candidates = [
            f for f in entry.iterdir()
            if f.is_file() and f.name.lower() in ("license", "license.txt", "license.md", "copying", "copying.txt")
        ]
        if not lic_candidates or max(f.stat().st_size for f in lic_candidates) == 0:
            fail(errors, f"Missing LICENSE file inside game folder: {entry.name}")
        for stale in ("package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml"):
            if (entry / stale).exists():
                fail(errors, f"Unused upstream dev manifest {stale} inside static game folder: {entry.name}")
        checked += 1
    if checked < 19:
        fail(errors, f"Expected >= 19 licensed game folders, found {checked}")
    return checked


def check_music_copyright(errors: list[str]) -> tuple[int, int]:
    db_path = ROOT / "data" / "omni_english.db"
    if not db_path.is_file():
        fail(errors, "Missing data/omni_english.db")
        return (0, 0)
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT id, title, lyrics_json FROM music_tracks").fetchall()
    finally:
        conn.close()
    safe_count = 0
    redacted_count = 0
    for tid, title, lj in rows:
        obj = json.loads(lj) if lj else {}
        if not isinstance(obj, dict):
            fail(errors, f"music_tracks id={tid} ({title}) has non-object lyrics_json")
            continue
        lic = str(obj.get("license_type") or (obj.get("recording_identity") or {}).get("license_type") or "").strip().lower()
        lines = obj.get("lines") or []
        if lic in ("original_zopalish", "public_domain"):
            safe_count += 1
        else:
            if len(lines) > 0:
                fail(errors, f"Non-PD/Original music_tracks id={tid} ({title}, lic={lic!r}) still stores {len(lines)} lyrics lines!")
            redacted_count += 1
    if safe_count < 8:
        fail(errors, f"Expected >= 8 PD/Original music tracks, found {safe_count}")
    return (safe_count, redacted_count)


def _iter_license_strings(obj: object) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = k.lower()
            if ("license" in kl or "licence" in kl) and isinstance(v, str):
                out.append(v)
            elif kl == "license_distribution" and isinstance(v, dict):
                out.extend(str(lk) for lk in v.keys())
            else:
                out.extend(_iter_license_strings(v))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_iter_license_strings(item))
    return out


def check_media_manifests(errors: list[str]) -> int:
    manifests = [
        ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json",
        ROOT / "web_portal" / "assets" / "v43-photos" / "photos_manifest.json",
    ]
    checked = 0
    for mp in manifests:
        if not mp.is_file():
            fail(errors, f"Missing media provenance manifest: {mp.relative_to(ROOT)}")
            continue
        data = json.loads(mp.read_text(encoding="utf-8"))
        for s in _iter_license_strings(data):
            if FORBIDDEN_LICENSE_RE.search(s):
                fail(errors, f"Forbidden non-OSS/NC/ND license string {s!r} in {mp.relative_to(ROOT)}")
        checked += 1
    return checked


def check_zero_pii_defaults(errors: list[str]) -> None:
    srv = ROOT / "backend" / "server.py"
    if not srv.is_file():
        fail(errors, "Missing backend/server.py")
        return
    txt = srv.read_text(encoding="utf-8", errors="ignore")
    required_flags = [
        "ALLOW_THIRD_PARTY_OAUTH",
        "ALLOW_PUBLIC_SOCIAL_FEATURES",
        "ALLOW_YTDLP_SCRAPING",
        "MONETIZATION_ENABLED",
    ]
    for flag in required_flags:
        if flag not in txt:
            fail(errors, f"Zero-PII/legal flag missing from backend/server.py: {flag}")
        if re.search(rf'os\.getenv\(\s*"{flag}"\s*,\s*"(?:1|true|yes)"\s*\)', txt, re.I):
            fail(errors, f"Flag {flag} must default OFF in backend/server.py")


def main() -> int:
    errors: list[str] = []
    check_root_license(errors)
    check_required_docs(errors)
    check_licenses_dir(errors)
    games_checked = check_games(errors)
    safe_tracks, redacted_tracks = check_music_copyright(errors)
    manifests_checked = check_media_manifests(errors)
    check_zero_pii_defaults(errors)

    report = {
        "ok": len(errors) == 0,
        "required_docs": len(REQUIRED_DOCS),
        "license_texts": len(REQUIRED_LICENSE_TEXTS),
        "licensed_games": games_checked,
        "music_pd_original": safe_tracks,
        "music_commercial_redacted": redacted_tracks,
        "media_manifests_checked": manifests_checked,
        "errors": errors,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
