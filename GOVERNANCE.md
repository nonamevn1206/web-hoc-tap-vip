# Governance

**Zopalish** is an open-source, free, non-commercial, zero-PII English learning platform maintained under a **Benevolent Maintainer** model to keep reviews, security, and copyright compliance fast and consistent.

## Maintainers

| Role | GitHub Handle | Responsibilities |
|---|---|---|
| Primary Maintainer | [`@nonamevn1206`](https://github.com/nonamevn1206) | Architecture, releases, CI/CD, security triage, copyright & legal compliance |

Code ownership is enforced in [`.github/CODEOWNERS`](.github/CODEOWNERS).

## Contribution & Decision Process

1. **Proposals & Bugs:** Open an issue using the templates in [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) or start a thread in GitHub Discussions.
2. **Pull Requests:** Fork the repository, open a PR against `main` using [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md), and ensure all automated CI gates pass:
   - `Backend, Security & DB Integrity` (including `scan_repo_secrets_and_rights.py` & `verify_oss_compliance.py`)
   - `Frontend Typecheck, Build & Performance Budget` (`<= 250 KiB` initial JS)
   - `Render Dockerfile Build & Runtime Readiness Parity`
   - `Android Wrapper Debug Build & Endpoint Check`
   - `Real Chromium E2E Gate (UI, Media, Games & RBAC)`
   - `Release Quality Gate`
3. **Code Review:** All PRs require maintainer review and green CI before merging. Contributions must respect Zero-PII defaults and include clear copyright/license provenance for any new asset or dataset.

## Release Lifecycle

- Semantic Versioning (`vMAJOR.MINOR.PATCH`) tagged on `main` only after `Release Quality Gate` passes.
- Releases ship with summarized notes in [`CHANGELOG.md`](CHANGELOG.md), automated Android debug APK artifacts, and SHA-256 signed OTA manifests (`ZopaUpdate`).
- Production deployments run `Post-Deploy Guard & Safe Rollback` automatically after CI completion.

## Copyright, Licensing & Notice-and-Takedown Policy

- Original code is licensed under the **[MIT License](LICENSE)**.
- Third-party software, games, and datasets retain their upstream licenses documented in [`NOTICE`](NOTICE), [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md), [`LICENSES/`](LICENSES/), and [`data/README_LICENSES.md`](data/README_LICENSES.md).
- Any credible copyright, trademark, PII, or child-safety report sent to `legal@zopalish.id.vn` or `POST /api/legal/reports` is acknowledged and triaged within **24–72 hours**, with offending assets quarantined or removed immediately if verified.

## AI-Assisted Maintenance Disclosure

Zopalish uses transparent AI coding workflows (including automated test triage, documentation auditing, and static compliance checks) strictly under human maintainer review. No unreviewed automated commits are pushed to production, and no personal learner data is sent to external AI providers by default.
