# Zopalish

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live App](https://img.shields.io/badge/Live-zopalish.id.vn-1463e8)](https://zopalish.id.vn)
[![CI](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/workflows/ci.yml/badge.svg)](https://github.com/nonamevn1206/web-hoc-tap-vip/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab.svg)](requirements.txt)
[![React 18 + TypeScript](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TS-087ea4.svg)](frontend_next/package.json)
[![Android WebView](https://img.shields.io/badge/Android-Local--First%20%2B%20OTA-3ddc84.svg)](android_app/README_ANDROID.md)

**Zopalish** is a free, non-commercial, **zero-PII**, open-source English learning platform built for Vietnamese learners from preschool and K-12 through university and international certification exams.

> **Nền tảng tự học tiếng Anh miễn phí, phi thương mại, mã nguồn mở (MIT) và không thu thập dữ liệu cá nhân (Zero-PII)** — hỗ trợ Web, Cloudflare Workers Edge và ứng dụng Android local-first kèm OTA.

---

## Key Features

- **Structured Learning Paths (CEFR Pre-A1 – C2):** Adaptive placement diagnostic, 30–180 day study roadmap, K-12 curriculum, preschool phonics, and spaced-repetition flashcards (SM-2 SRS).
- **Exam Simulation & Practice Rooms:** Independent, original simulation banks structured around IELTS (Academic & General Training), TOEIC (L&R / S&W), Aptis ESOL General, and Cambridge English formats — with strict vs. practice mode separation.
- **Guided Writing & AI Tutor:** Interactive sentence-by-sentence writing studio, multi-provider free-tier AI routing (with circuit breakers & zero paid overage), grammar checker, and client/server OCR study tools.
- **Pronunciation, Audio & Immersion Media:** 44-sound IPA lab, unified media clock for synced transcripts/lyrics, bilingual illustrated stories, and podcast/music study studios.
- **19 Sandboxed Educational Games:** Curated MIT / Apache-2.0 / BSD-3-Clause / Unlicense HTML5 games (plus 4 original Zopalish native games) isolated inside opaque-origin `sandbox="allow-scripts"` iframes.
- **Companion Engines:**
  - **`ZopaCrawl`** — bounded educational source crawler, semantic search, knowledge graph, and stdio MCP server (disabled by default in production).
  - **`ZopaSpeech`** — durable speech/subtitle extraction, alignment, and pronunciation engine.
- **Local-First Android Wrapper & OTA:** Kotlin WebView shell with instant local bundle startup, signed manifest SHA-256 OTA updates, automatic rollback, and offline study support.
- **Fluid Crystal UI:** Adaptive Sapphire Liquid Glass design system (`desktop` & `iOS 26`-inspired mobile navigation) with strict-exam distraction-free mode and reduced-motion/transparency safeguards.

---

## Repository Architecture

| Path | Description | License |
|---|---|---|
| [`backend/`](backend/) | FastAPI server, exam engines, SRS, Smart Classroom, AI router, legal & takedown APIs | MIT |
| [`frontend_next/`](frontend_next/) | React 18, TypeScript, Vite, Tailwind CSS SPA + 19 sandboxed games (`public/games/`) | MIT (games: see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md)) |
| [`cloudflare/`](cloudflare/) | Cloudflare Workers edge proxy & static asset delivery (`worker.ts`, `wrangler.jsonc`) | MIT |
| [`android_app/`](android_app/) | Kotlin Android WebView shell, background audio service, local bundle & ZopaUpdate OTA | MIT |
| [`ZopaCrawl/`](ZopaCrawl/) | Educational source discovery, search, KG & MCP server package | MIT ([`ZopaCrawl/LICENSE`](ZopaCrawl/LICENSE)) |
| [`ZopaSpeech/`](ZopaSpeech/) | Speech/subtitle alignment & pronunciation engine package | MIT ([`ZopaSpeech/LICENSE`](ZopaSpeech/LICENSE)) |
| [`scripts/`](scripts/) | Verification suites, budget gates, OTA sync, and secret/PII/rights scanner | MIT |
| [`docs/`](docs/) | Architecture notes, SBOM, license registries, and verification reports | MIT |

---

## Quick Start

### 1. Backend (FastAPI + Python 3.12+)

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r requirements.txt
gunzip -kf data/vocab_vi_overlay.sqlite.gz
uvicorn backend.server:app --host 127.0.0.1 --port 8089 --reload
```

Verify readiness at `http://127.0.0.1:8089/health/ready`.

### 2. Frontend (`frontend_next/`)

```bash
cd frontend_next
npm ci
npm run dev      # Local dev server
npm run build    # Type-check + production bundle (dist/)
```

### 3. Docker Parity Check

```bash
docker build -t zopalish .
docker run -p 127.0.0.1:8080:8080 zopalish
```

### 4. Tests & Quality Gates

```bash
python scripts/scan_repo_secrets_and_rights.py
python -m unittest discover -s ZopaCrawl/tests -v
python -m unittest discover -s ZopaSpeech/tests -v
python scripts/check_frontend_budget.py
```

---

## Privacy, Zero-PII & Security

Zopalish is engineered around **data minimization (Zero-PII)**:

- No phone numbers, emails, national IDs, real names, or home addresses are collected or stored.
- Third-party OAuth (`ALLOW_THIRD_PARTY_OAUTH`), public social/voice rooms (`ALLOW_PUBLIC_SOCIAL_FEATURES`), `yt-dlp` scraping (`ALLOW_YTDLP_SCRAPING`), and `ZopaCrawl` (`ZOPACRAWL_ENABLED`) are **disabled by default**.
- Account & progress deletion (`DELETE /api/auth/me`) and Notice & Takedown reporting (`POST /api/legal/reports`, 24–72h SLA) are built into the platform.
- Every CI run executes [`scripts/scan_repo_secrets_and_rights.py`](scripts/scan_repo_secrets_and_rights.py) to block secrets, tokens, and personal emails.

See [`SECURITY.md`](SECURITY.md) for vulnerability reporting and [`TUAN_THU_PHAP_LUAT_VN.md`](TUAN_THU_PHAP_LUAT_VN.md) for the Vietnamese legal compliance checklist.

---

## Contributing & Governance

Contributions, bug reports, curriculum improvements, and license audits are welcome! Please review:
- [`CONTRIBUTING.md`](CONTRIBUTING.md)
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
- [`GOVERNANCE.md`](GOVERNANCE.md)
- [`SUPPORT.md`](SUPPORT.md)
- [`CHANGELOG.md`](CHANGELOG.md)
- [`CITATION.cff`](CITATION.cff)

---

## License & Third-Party Notices

- **Original Zopalish source code:** Licensed under the **[MIT License](LICENSE)** — Copyright (c) 2026 `nonamevn1206` (Zopalish Contributors).
- **Full verbatim license texts:** [`LICENSES/`](LICENSES/) (`MIT`, `Apache-2.0`, `BSD-3-Clause`, `ISC`, `Unlicense`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `GPL-3.0-only`).
- **Database licenses & GPL-3.0 overlay notice:** [`data/README_LICENSES.md`](data/README_LICENSES.md).
- **Third-party notices & trademark disclaimers:** See [`NOTICE`](NOTICE), [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md), and [`docs/DEPENDENCY_LICENSE_SBOM.md`](docs/DEPENDENCY_LICENSE_SBOM.md).
- *IELTS®, TOEIC®, ETS®, Aptis®, British Council®, and Cambridge English® are trademarks of their respective owners. Zopalish is an independent, free, non-commercial educational project.*
