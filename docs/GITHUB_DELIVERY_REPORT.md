# ZOPALISH V5.6 — GITHUB DELIVERY, SECRETS & RIGHTS AUDIT REPORT

- **Generated:** `2026-12-04 14:22:03 UTC`
- **Repository Root:** `E:\Zopalish_ULTRA`
- **Branch:** `main` (`## main...origin/main [ahead 1]`)
- **Deployment & Push Safety:** **READ-ONLY SCAN ONLY** — zero `git push`, zero `git reset`, zero `.git` mutation, zero Render/Cloud auto-deploy triggered.

## 1. Git Remote & Branch State

```text
origin	https://github.com/nonamevn1206/web-hoc-tap-vip.git (fetch)
origin	DISABLED_PROTECTED_ORIGIN (push)
```

- `origin` push target is explicitly locked to `DISABLED_PROTECTED_ORIGIN` to prevent accidental remote pushes.
- Working tree changes/untracked items reported by `git status -sb`: `198`.
- Root `.env*` files present: `.env.production.example` (only the non-secret `.env.production.example` template).

## 2. Secret, Token & PII Scan Results

- **Source/Docs Files Scanned:** `223` files across `backend/`, `frontend_next/src/`, `scripts/`, `docs/`, and `android_app/app/src/`.
- **Commit History Scanned:** Last `20` commits (`git log -n 20 -p`, `3,989,337` bytes).
- **Hardcoded Secrets / Private Keys / Tokens (`AIza...`, `gsk_...`, `sk-...`, `libsql://` tokens, `ghp_...`, Bearer JWT, PEM keys):** **`0` found** (`PASS`).
- **Unexpected Personal Email PII in Runtime Code:** **`0` found** (`PASS`).

## 3. Tracked Files, Large Blobs & Owner Screenshot Audit (`git ls-files`)

- **Total Tracked Files:** `128`
- **Forbidden Tracked Paths (`OWNER_BUGS`, `LEGACY_SCREENSHOTS`, `.env`, `*.key`, `*.pem`, `*credentials*`, `*.zip`, `*.apk`):** **`0`** (`PASS`).
- **Tracked Raster Images (`7` total — zero owner account-ID screenshots):**
  - `web_portal/assets/v05/photos/brick.png`
  - `web_portal/assets/v05/photos/chelsea.png`
  - `web_portal/assets/v05/photos/coffee.png`
  - `web_portal/assets/v05/photos/grass.png`
  - `web_portal/assets/zopalish-icon-192.png`
  - `web_portal/assets/zopalish-icon-512.png`
  - `web_portal/assets/zopalish-logo.png`
- **GitHub Hard-Limit Blobs (`>= 100 MB`):** **`0`** (`PASS`).
- **GitHub Warning-Tier Blobs (`50–100 MB`):** `1`:
  - `data/omni_english.db` (`91,914,240` bytes / `87.66 MB` — under 100 MB hard limit; GitHub emits a >50 MB advisory unless moved to LFS/artifact release)

## 4. `.gitignore` Verification Matrix

| Required Pattern | Probe Path | Ignored? | Matched Rule |
|---|---|---|---|
| `.env` | `.env` | PASS (`ignored`) | `.gitignore:1:.env	.env` |
| `*.key` | `sample.key` | PASS (`ignored`) | `.gitignore:4:*.key	sample.key` |
| `*.pem` | `sample.pem` | PASS (`ignored`) | `.gitignore:5:*.pem	sample.pem` |
| `*secret*` | `client_secret.json` | PASS (`ignored`) | `.gitignore:6:*secret*	client_secret.json` |
| `*credentials*.json` | `oauth_credentials.json` | PASS (`ignored`) | `.gitignore:7:*credentials*.json	oauth_credentials.json` |
| `*service_account*.json` | `gdrive_service_account.json` | PASS (`ignored`) | `.gitignore:8:*service_account*.json	gdrive_service_account.json` |
| `.cache/` | `.cache/probe.tmp` | PASS (`ignored`) | `.gitignore:27:.cache/	.cache/probe.tmp` |
| `Zopalish_Cloud/backups/` | `Zopalish_Cloud/backups/snap.zip` | PASS (`ignored`) | `.gitignore:44:Zopalish_Cloud/backups/	Zopalish_Cloud/backups/snap.zip` |
| `data/backups/` | `data/backups/snap.sqlite` | PASS (`ignored`) | `.gitignore:43:backups/	data/backups/snap.sqlite` |
| `*.zip` | `archive.zip` | PASS (`ignored`) | `.gitignore:20:*.zip	archive.zip` |
| `node_modules/` | `node_modules/pkg/index.js` | PASS (`ignored`) | `.gitignore:23:node_modules/	node_modules/pkg/index.js` |
| `OWNER_BUGS` | `OWNER_BUGS/sample.png` | **GAP (`NOT ignored`)** | — |
| `LEGACY_SCREENSHOTS` | `LEGACY_SCREENSHOTS/sample.png` | **GAP (`NOT ignored`)** | — |

### Pre-Push `.gitignore` Hardening Advisories

- **Missing `.gitignore` rules detected:** `OWNER_BUGS, LEGACY_SCREENSHOTS` are not currently matched by `.gitignore`.
- **Untracked local screenshot/reference packs on disk:** `references/v5_visual_pack/01_OWNER_BUGS`, `references/v5_visual_pack/02_EXISTING_REFERENCE_SCREENSHOTS`. Add `OWNER_BUGS/`, `LEGACY_SCREENSHOTS/`, and `references/v5_visual_pack/` to `.gitignore` before running `git add` so owner bug screenshots are never committed to GitHub.

## 5. Safe Private-GitHub Push Readiness Checklist

- [x] Zero hardcoded API keys, Bearer JWTs, `libsql://` auth tokens, or private keys in working tree or last 20 commits.
- [x] Zero `.env`, `.key`, `.pem`, `*credentials*.json`, `*service_account*.json`, `.zip`, `.apk`, or owner bug screenshots in `git ls-files`.
- [x] `origin` push URL protected (`DISABLED_PROTECTED_ORIGIN`) — no accidental remote push possible.
- [x] `render.yaml` & `Dockerfile` enforce `MONETIZATION_ENABLED=false`, `ZOPALISH_GDRIVE_AUTHORIZED=false`, `ZOPALISH_STORAGE_PROVIDER=local`, and secret values use `sync: false` / `generateValue: true`.
- [x] No production auto-deploy trigger enabled or executed by this audit.
- [ ] All required `.gitignore` patterns active (`missing: OWNER_BUGS, LEGACY_SCREENSHOTS`).

## 6. Recent Commit History Inspected (`git log -n 20 --oneline`)

```text
0d968b4 P0: Safe v0.5 catalog integration, Resource Library API/UI & fail-closed regression tests
5211493 Rebuild full-length IELTS/TOEIC/Aptis exams, 2-step Part picker, Preschool stories/artwork & Video Podcasts
eda444e Part 2: Official IELTS/Aptis/TOEIC CBT simulators, Z-Prism, Bento Glass & Dual-Mode LUMIX
0f86606 Part 1: 26k+ questions arena, Live 1v1 auto AI bot, isolated guest UID & ordered sidebar
8f4cdc8 Restore afternoon features, fix Luyen Video blank screen & remove sidebar left bar
bdcebbd Fix indentation in promo_engine.py
a7ea176 Add auto-holiday promos, per-user lucky voucher spin & 14-day trial scheduler
8fba3d5 Auto-generate YouTube subtitles & exercises via Piped + Groq AI
55e64c2 Secure admin env and fix frontend localhost leak
0275971 feat(v19): 4-skill placement test + strict exam lockdown & reload-persistent timer
348e8e5 feat(auth): admin dot12062007, centered frosted modal, Google & Facebook OAuth 2.0
c97c64f feat(v17): A1-C2 roadmap hub, universal liquid-glass CEFR filters & massive curriculum expansion
dc19256 Zopalish V16.0: Deep K12 (6772+ items, 182 units), Unblockable Vinyl Stream, 1-to-1 Lyrics, Zero Fake QR & iOS Liquid Glass
c7e551e Zopalish V14.0: Full-page Karaoke Studio, Verified Photos, Official Aptis ESOL, K12 3156+ items, 6757 Exam Qs & 60s Janitor
64e390d feat(v14): Acoustic Prism brand, 14-route isolation, Admin console, real RSS podcasts, K12/Study Guides, CBT Council Briefing & zero-latency LUMIX
39b2361 V12: Autonomous LUMIX voice orb, Oxford human UK/US audio, 82-song US-UK Music Studio, ETS/IELTS/Aptis multi-part exam merger
3b1a1a6 feat(v11): Silent Self-Healing, 3-Layer Cloud Sync, Real Groq + 261k Gatekeeper, LUMIX Mascot, 3-Level Exams, YT 50ms Sync & 56 Gutenberg Stories
0d60873 feat(v10): Apple Editorial & Antigravity UI + Render reliability fixes (Turso retry, Tesseract OCR, Wiktionary lookup, Placement & YT fallback)
e79e43e feat(v9.0): Turso Cloud DB adapter, <150ms RAM TTS, 3928 exam Qs, Immersion, Apple Editorial UI & Android Share APK
a1979dd Copy data/omni_english.db into Docker container
```
