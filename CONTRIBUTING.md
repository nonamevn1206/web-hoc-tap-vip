# Contributing to Zopalish

Thank you for helping improve Zopalish — a free, open-source, zero-PII English learning platform.

## 1. Workflow

1. Fork this repository and create a feature or fix branch from `main` (e.g. `feat/short-name` or `fix/short-name`).
2. Keep pull requests focused and minimal. Do not mix unrelated formatting or build artifacts with functional changes.
3. Ensure all required local checks pass before opening a pull request.
4. Open a PR using the repository pull request template and describe how you verified your changes.

## 2. Local Development Setup

- **Python:** `3.11+` (`3.12` recommended in CI). Install dependencies with `pip install -r requirements.txt` and decompress `data/vocab_vi_overlay.sqlite.gz`.
- **Frontend:** Node.js `20+`. Inside `frontend_next/`, run `npm ci --no-audit --no-fund`.
- **Android (optional):** Java 17 + Gradle 8.13 (`android_app/`).

## 3. Mandatory Checks Before Opening a PR

```bash
# 1. Secret, PII, .gitignore & rights scanner (must exit 0)
python scripts/scan_repo_secrets_and_rights.py

# 2. Backend & companion engine syntax + unit tests
python -m compileall -q -f backend ZopaCrawl/zopacrawl ZopaSpeech/zopaspeech
python -m unittest discover -s ZopaCrawl/tests -v
python -m unittest discover -s ZopaSpeech/tests -v

# 3. Frontend typecheck, build & <= 250 KiB initial JS gzip budget
cd frontend_next && npx tsc --noEmit && npm run build && cd ..
python scripts/check_frontend_budget.py
```

## 4. Non-Negotiable Repository Rules

- **Zero-PII & No Secrets:** Never commit API keys, tokens, `.env` files, personal emails, phone numbers, real learner data, or owner screenshots. Use RFC 2606 domains (`@example.com`, `@example.org`) in any synthetic fixture.
- **Clean Licensing & Copyright:** Do not add commercial textbooks, copyrighted exam banks, or copyleft-incompatible assets/games (e.g. GPL-3.0 code inside the frontend bundle). Every new third-party library, game, image, or dataset must include its exact license and attribution in [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) / [`docs/DEPENDENCY_LICENSE_SBOM.md`](docs/DEPENDENCY_LICENSE_SBOM.md).
- **Non-Commercial & Child Safety:** Do not enable monetization, third-party OAuth, public voice chat, or unmoderated social feeds by default.

## 5. License of Contributions

By submitting a pull request or contribution to this repository, you agree that your contribution will be licensed under the project's [MIT License](LICENSE).
