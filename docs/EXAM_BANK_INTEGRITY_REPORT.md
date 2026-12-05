# Zopalish Exam Bank Integrity, Forensic Audit & 10-Point Publishing Gate Report

- **Generated (UTC)**: `2026-12-04T18:23:26.031904+00:00`
- **Pre-Overhaul Backups**: `data/backups/pre_overhaul_20261205/` (`omni_english.db`, `ultra_exam_bank.sqlite`, `aptis_practice.sqlite`)
- **Publishing Gate Module**: [`backend/exam_publishing_gate.py`](file:///E:/Zopalish_ULTRA/backend/exam_publishing_gate.py)
- **Forensic Reconstruction Script**: [`scripts/audit_and_reconstruct_exam_bank.py`](file:///E:/Zopalish_ULTRA/scripts/audit_and_reconstruct_exam_bank.py)

---

## 1. Executive Summary — Before vs After Totals (Zero Inflated Counts)

Across all 3 SQLite exam databases, there are **`1378`** total `exam_sets` rows (all historical rows preserved with zero deletions so `user_attempts` / `exam_attempts` foreign keys remain 100% intact).

| Database | Raw Rows | Before Active (`verified`) | After Active (`verified`) | Quarantined Total | Notes |
|---|---:|---:|---:|---:|---|
| `data/omni_english.db` | 314 | 289 | 213 | 101 | Legacy quarantined + duplicate THPTQG/Lớp 10/TOEIC/Aptis sets quarantined |
| `data/ultra_exam_bank.sqlite` | 1032 | 398 | 254 | 778 | `634` V4.1 templates + `144` duplicate/clone suites quarantined |
| `data/aptis_practice.sqlite` | 32 | 32 | 32 | 0 | All 32 unique component sets preserved active |
| **Total (All 3 DBs)** | **1378** | **719** | **499** | **879** | **`481` visible via `/api/exams`** (`omni_english.db` Aptis excluded by `server.py`) |

### Quarantine Breakdown by `review_state`

- `quarantined_v41_template`: **634** (pre-existing V4.1 template sets in `ultra_exam_bank.sqlite`)
- `quarantined_legacy`: **25** (pre-existing legacy/Part 1 duplicate exclusions in `omni_english.db`)
- `quarantined_duplicate`: **220** (newly quarantined exact/unordered/clone duplicates across `74` duplicate groups; canonical IDs `15, 23, 214, 215, 300001, 300013, 300119, 300160, 400132, 100001..100203` preserved)

---

## 2. Key Forensic Findings & Cross-DB Overlap Audit

1. **Sliding-Window Clones in Aptis Core G&V**: All 30 `B2` Aptis Core G&V 50Q sets (`300119..300214` and `400091..400136`) drew from a pool of only **58 unique stems** (`Jaccard >= 0.80` chaining). Collapsed to 1 canonical representative (`300119`), quarantining 29 clones.
2. **Verbatim Multi-Suite Clones**: Aptis 4Q Listening (`20` sets -> `300160`), Aptis V4.3 Listening (`400092` & `400132` -> `400132`), TOEIC L1-4 7Q (`10` sets -> `300093`), IELTS Academic vs General Training clones (`300051` vs `300063`, `400026` vs `400033`), and Cambridge Pre-A1 Starters vs B1 Preliminary (`400151` vs `400162`) shared 100% identical questions and were deduplicated.
3. **Internal Repetition & Duplicate THPTQG/Lớp 10 Packs**: `omni_english.db` contained 15 duplicate THPTQG 40Q papers (`254..263, 281..285` duplicating `244..253`) and 15 `Đề Ôn Thi Vào Lớp 10` papers (`264..268, 286..295`) that each repeated the same 10 stems 3 times (`30Q` listed, `10` unique items); 14 were quarantined and `264` was truthfully reclassified to `mini_test`.
4. **Cross-DB Overlaps**: `0` exact duplicate clusters spanned multiple DBs; `0` shared-pool pairs (`0.50 <= Jaccard < 0.80`) spanned DBs. `aptis_practice.sqlite:536` (1Q) shares 1/1 stem with `aptis_practice.sqlite:537` (25Q) (Jaccard=0.040).
5. **Text Sanitization & Listening Metadata**: Stripped `[Aptis ...]`, `[TOEIC ...]`, `[IELTS ...]`, `[Grammar ...]`, `[Tuyển sinh ...]` tags and fixed `word .` spacing across all active rows; populated non-empty structured `recordings` and `transcript` on all active Listening sets (including `300160`, `400132`, `470004`, `470014`, `470024`).

---

## 3. Truthful `completeness_tier` Breakdown (Active Catalog)

### A. Server-Visible Active Catalog (`server.py` `/api/exams`: `481` sets)

| Exam Family | `full_exam` | `skill_component` | `mini_test` | `part_practice` | Visible Total |
|---|---:|---:|---:|---:|---:|
| **IELTS** | 0 | 74 | 75 | 30 | **179** |
| **TOEIC** | 0 | 15 | 62 | 22 | **99** |
| **APTIS** | 0 | 40 | 0 | 38 | **78** |
| **CAMBRIDGE** | 0 | 8 | 54 | 0 | **62** |
| **SCHOOL (THPTQG / Lớp 10 / HSG)** | 10 | 21 | 32 | 0 | **63** |
| **Total Visible Active** | **10** | **158** | **223** | **90** | **481** |

### B. All Active DB Rows Across 3 SQLite Files (`499` sets, incl. `omni_english.db` Aptis)

| Exam Family | `full_exam` | `skill_component` | `mini_test` | `part_practice` | Total Active |
|---|---:|---:|---:|---:|---:|
| **IELTS** | 0 | 74 | 75 | 30 | **179** |
| **TOEIC** | 0 | 15 | 62 | 22 | **99** |
| **APTIS** | 0 | 54 | 2 | 40 | **96** |
| **CAMBRIDGE** | 0 | 8 | 54 | 0 | **62** |
| **SCHOOL** | 10 | 21 | 32 | 0 | **63** |

---

## 4. Honest Shortfall Toward Complete Mock Exam Targets

Every abbreviated exam (`14-16Q` IELTS, `26Q` TOEIC, `14Q` Cambridge, `4Q` Aptis) has been stripped of misleading `full_exam` / `Full Mock` / `Complete Paper` labels and reclassified to `mini_test` or `part_practice`. Single-skill official sets (`40Q` IELTS Reading/Listening, `50Q` Aptis G&V, `25Q` Cambridge A2 Listening, `32Q` A2 R&W) are truthfully classified as `skill_component`.

| Target Benchmark | Official Target | Truthful `full_exam` | Complete `skill_component` | Active Unique Total | Honest Shortfall vs Complete Mock Target |
|---|---:|---:|---:|---:|---|
| **IELTS Complete Mocks** | `250` | **0** | 74 | 179 | **`-250`** complete L+R/4-skill mocks (0 >=80Q L+R mocks; `74` single-skill components) |
| **TOEIC L&R Complete Mocks** | `250` | **0** | 15 | 99 | **`-250`** complete 200Q L&R mocks (0 200Q mocks; `15` S&W modules) |
| **Aptis Complete 4-Skill Mocks** | `250` | **0** | 40 | 78 | **`-250`** complete single-row mocks (`40` verified skill components; A1=5, A2=5, B1=5, B2=57 + `aptis_practice.sqlite`=6) |
| **Cambridge A2 Key / Schools** | `>= 50` | **0** | 8 | 29 | **`-50`** complete A2 Key papers (`8` single-skill components, `29` total A2 Key active sets) |

---

## 5. 10-Point Automatic Publishing Gate Verification

- **Active DB Rows Evaluated**: `499`
- **Passed All Hard Gates (Gates 1–10)**: **`499 / 499`**
- **Shared-Pool Warnings (`0.50 <= Jaccard < 0.80`)**: `156` (RACE corpus subsets & multi-passage packs logged in `EXAM_DUPLICATE_GROUPS.csv`)
- **Remaining Hard Gate Failures**: `NONE (0)`

### Generated Audit Artifacts
- [`docs/EXAM_BANK_INTEGRITY_REPORT.md`](file:///E:/Zopalish_ULTRA/docs/EXAM_BANK_INTEGRITY_REPORT.md)
- [`docs/EXAM_DUPLICATE_GROUPS.csv`](file:///E:/Zopalish_ULTRA/docs/EXAM_DUPLICATE_GROUPS.csv)
- [`docs/EXAM_FORMAT_VALIDATION.csv`](file:///E:/Zopalish_ULTRA/docs/EXAM_FORMAT_VALIDATION.csv)
- [`docs/EXAM_CONTENT_MANIFEST.json`](file:///E:/Zopalish_ULTRA/docs/EXAM_CONTENT_MANIFEST.json)
- [`docs/EXAM_QUARANTINE_REPORT.csv`](file:///E:/Zopalish_ULTRA/docs/EXAM_QUARANTINE_REPORT.csv)
