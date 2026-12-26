## Summary
Briefly describe what this PR changes and why.

## Type of Change
- [ ] Bug fix
- [ ] Feature / UX improvement
- [ ] Performance / build / CI improvement
- [ ] Documentation / license / compliance

## Verification & Quality Checklist
- [ ] `python scripts/scan_repo_secrets_and_rights.py` passes (0 secrets, 0 unexpected PII emails, 0 forbidden files).
- [ ] Relevant backend/engine unit tests pass (`ZopaCrawl`, `ZopaSpeech`, or affected scripts).
- [ ] If frontend changed: `npx tsc --noEmit`, `npm run build`, and `python scripts/check_frontend_budget.py` pass (`<= 250 KiB` initial JS gzip).
- [ ] Zero-PII preserved (synthetic fixtures use RFC 2606 `@example.com` / `@example.org` only).
- [ ] Any new third-party dependency, game, or dataset has its license documented in `THIRD_PARTY_LICENSES.md` / `docs/DEPENDENCY_LICENSE_SBOM.md`.
- [ ] Contributions are licensed under the repository's [MIT License](LICENSE).
