# Security Policy

## Supported Branches

Security and privacy fixes are actively maintained on:

| Branch | Supported | Notes |
|---|---|---|
| `main` | Yes | Production branch (`https://zopalish.id.vn`) |
| `release/soft-aurora-zopa` | Yes | Active staging & release branch |
| Older snapshots / tags | No | Please upgrade to `main` |

## Reporting a Vulnerability (Private Disclosure)

**Please do NOT open a public GitHub issue for security vulnerabilities, credential leaks, child-safety issues, or copyright/PII concerns.**

Report privately using either channel:

1. **GitHub Security Advisories:** Use the **Security → Report a vulnerability** tab on <https://github.com/nonamevn1206/web-hoc-tap-vip/security/advisories>.
2. **Direct Contact:** Email `legal@zopalish.id.vn` with a concise summary, reproduction steps, and affected component/URL.

**Response SLA:** Acknowledgment within **24–72 hours**, followed by triage and fix verification.

## Built-In Security & Privacy Guarantees

- **Zero-PII Architecture:** Registration rejects emails/phone numbers as usernames; third-party OAuth is disabled by default (`ALLOW_THIRD_PARTY_OAUTH=false`); learner data deletion is available via `DELETE /api/auth/me`.
- **Sandboxed Third-Party Games:** All HTML5 games run inside opaque-origin iframes (`sandbox="allow-scripts"`, no `allow-same-origin`) with strict CSP and validated `postMessage` schemas.
- **Automated CI Gate:** [`scripts/scan_repo_secrets_and_rights.py`](scripts/scan_repo_secrets_and_rights.py) runs on every push and PR in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) to verify zero secrets, zero forbidden tracked files, clean `.gitignore` rules, and zero unexpected email PII.
- **Default-Safe Flags:** `MONETIZATION_ENABLED=false`, `ALLOW_PUBLIC_SOCIAL_FEATURES=false`, `ALLOW_YTDLP_SCRAPING=false`, and `ZOPACRAWL_ENABLED=0` by default.
