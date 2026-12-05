# Audit of 18 Flagged Legacy Exam Sets (`data/omni_english.db`)

- Total Audited: `18`
- Verdict Breakdown: `{'quarantine_recommended_superseded': 12, 'legitimate_short_stem_format': 1, 'quarantine_recommended_low_diversity': 5}`
- Recommended Legacy Filter Exclusion IDs: `[178, 179, 180, 181, 216, 217, 218, 219, 220, 367, 368, 369, 370, 376, 377, 378, 379]`

| ID | Slug | Exam | Questions | Unique Skeletons | Verdict | Rationale |
|---|---|---|---|---|---|---|
| 178 | `aptis-mega-writing-01` | APTIS | 20 | 4 | **quarantine_recommended_superseded** | Repetitive legacy boilerplate superseded by verified V4.2/V4.3 authentic suites. |
| 179 | `aptis-mega-writing-02` | APTIS | 20 | 4 | **quarantine_recommended_superseded** | Repetitive legacy boilerplate superseded by verified V4.2/V4.3 authentic suites. |
| 180 | `aptis-mega-speaking-03` | APTIS | 20 | 4 | **quarantine_recommended_superseded** | Repetitive legacy boilerplate superseded by verified V4.2/V4.3 authentic suites. |
| 181 | `aptis-mega-speaking-04` | APTIS | 20 | 4 | **quarantine_recommended_superseded** | Repetitive legacy boilerplate superseded by verified V4.2/V4.3 authentic suites. |
| 215 | `ets-2025-part2` | TOEIC | 25 | 1 | **legitimate_short_stem_format** | ETS Part 2 standardized question-response stem ('Mark your answer') with distinct option groups. |
| 216 | `ets-2025-part3` | TOEIC | 39 | 9 | **quarantine_recommended_low_diversity** | 7 distinct option sets across 39 items; canonical Part stem reused per ETS section rubric. |
| 217 | `ets-2025-part4` | TOEIC | 30 | 6 | **quarantine_recommended_low_diversity** | 4 distinct option sets across 30 items; canonical Part stem reused per ETS section rubric. |
| 218 | `ets-2025-part5` | TOEIC | 30 | 6 | **quarantine_recommended_low_diversity** | 6 distinct option sets across 30 items; canonical Part stem reused per ETS section rubric. |
| 219 | `ets-2025-part6` | TOEIC | 16 | 1 | **quarantine_recommended_low_diversity** | 2 distinct option sets across 16 items; canonical Part stem reused per ETS section rubric. |
| 220 | `ets-2025-part7` | TOEIC | 54 | 4 | **quarantine_recommended_low_diversity** | 4 distinct option sets across 54 items; canonical Part stem reused per ETS section rubric. |
| 367 | `toeic-hf-p12-pack-01` | TOEIC | 50 | 2 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 368 | `toeic-hf-p12-pack-02` | TOEIC | 50 | 2 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 369 | `toeic-hf-p56-pack-03` | TOEIC | 50 | 10 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 370 | `toeic-hf-p56-pack-04` | TOEIC | 50 | 10 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 376 | `toeic-hf-foundation-pack-10` | TOEIC | 44 | 2 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 377 | `aptis-hf-gv-core-02` | APTIS | 50 | 10 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 378 | `aptis-hf-gv-adv-03` | APTIS | 50 | 10 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
| 379 | `aptis-hf-gv-master-04` | APTIS | 50 | 10 | **quarantine_recommended_superseded** | Low intra-row semantic diversity boilerplate pack superseded by V4.2/V4.3 sets. |
