"""
Stage a clean, secret-free Hugging Face Spaces Docker bundle from E:/Zopalish_ULTRA
into E:/Zopalish_ULTRA/.cache/hf_space_stage (without uploading or pushing).

Usage:
  python scripts/prepare_hf_space_bundle.py --dry-run
  python scripts/prepare_hf_space_bundle.py
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HF_TEMPLATE_DIR = ROOT / "deploy" / "huggingface"
DEFAULT_STAGE_DIR = ROOT / ".cache" / "hf_space_stage"

REQUIRED_DIRS = [
    "backend",
    "ZopaCrawl",
    "ZopaSpeech",
    "docs",
    "web_portal",
]

REQUIRED_FILES = [
    "requirements.txt",
    "data/omni_english.db",
    "data/aptis_practice.sqlite",
    "data/ultra_exam_bank.sqlite",
    "data/vocab_vi_overlay.sqlite.gz",
    "data/ultra_curriculum.sqlite",
    "data/resource_registry.sqlite",
    "data/knowledge_engine.sqlite",
]

HF_ROOT_TEMPLATES = [
    "Dockerfile",
    "README.md",
    ".gitattributes",
]

SKIP_DIR_NAMES = {
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".venv",
    "node_modules",
    "backups",
    "raw_audio",
    "audio_cache",
    "originals",
    "real-media",
}

SKIP_DIR_PREFIXES = (
    "screenshots_",
    "recordings_",
)

FORBIDDEN_FILE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "dev_jwt_secret.key",
    "users.db",
    "omni_users.db",
}


def should_skip_dir(name: str) -> bool:
    if name in SKIP_DIR_NAMES:
        return True
    return any(name.startswith(p) for p in SKIP_DIR_PREFIXES)


def is_forbidden_file(name: str) -> bool:
    low = name.lower()
    if low in FORBIDDEN_FILE_NAMES:
        return True
    if low.startswith(".env") and low != ".env.production.example":
        return True
    if low.endswith((".pyc", ".pyo", ".key", ".pem", ".log", ".tmp")):
        return True
    return False


def collect_plan() -> tuple[list[tuple[Path, str]], list[str]]:
    entries: list[tuple[Path, str]] = []
    missing: list[str] = []

    for tpl in HF_ROOT_TEMPLATES:
        p = HF_TEMPLATE_DIR / tpl
        if not p.is_file():
            missing.append(f"deploy/huggingface/{tpl}")
        else:
            entries.append((p, tpl))

    for rel in REQUIRED_FILES:
        p = ROOT / rel
        if not p.is_file():
            missing.append(rel)
        else:
            entries.append((p, rel))

    for drel in REQUIRED_DIRS:
        base = ROOT / drel
        if not base.is_dir():
            missing.append(f"{drel}/")
            continue
        for cur_root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if not should_skip_dir(d))
            for fn in sorted(files):
                if is_forbidden_file(fn):
                    continue
                src = Path(cur_root) / fn
                rel_out = src.relative_to(ROOT).as_posix()
                entries.append((src, rel_out))

    return entries, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare clean Hugging Face Spaces bundle.")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print bundle stats without writing files.")
    parser.add_argument("--out", type=Path, default=DEFAULT_STAGE_DIR, help="Output staging directory.")
    args = parser.parse_args()

    entries, missing = collect_plan()
    if missing:
        print("MISSING REQUIRED FILES/DIRS:", missing, file=sys.stderr)
        return 1

    total_bytes = sum(src.stat().st_size for src, _ in entries)
    leaked = [rel for _, rel in entries if is_forbidden_file(Path(rel).name)]
    if leaked:
        print("SECURITY CHECK FAILED — secret/forbidden files in stage:", leaked, file=sys.stderr)
        return 2

    if not args.dry_run:
        out_dir: Path = args.out.resolve()
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for src, rel in entries:
            dst = out_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    mode = "DRY_RUN" if args.dry_run else "STAGED"
    print(f"HF_SPACE_{mode}_OK: files={len(entries)}, total_mb={total_bytes / (1024 * 1024):.2f}, out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
