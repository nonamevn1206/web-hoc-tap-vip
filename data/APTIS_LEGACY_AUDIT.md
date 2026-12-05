# Aptis Legacy & Practice Audit Report

- Legacy `.cache/v09/curriculum.db` Aptis forms: `45` (strict valid: `44`, broken: `1`)
- Verified `data/aptis_practice.sqlite` Aptis forms: `6`
- Issue Summary: `{"legacy_not_in_practice_override": 40, "q7_duplicate_prompt_options": 1, "practice_q7_duplicate_prompt_options": 1}`

| Source | ID | Slug | Skill | Qs | Format | Issues |
|---|---|---|---|---|---|---|
| curriculum_db | 27 | `aptis-grammar-core-50` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 28 | `aptis-vocab-precision-50` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 29 | `aptis-reading-cohesion-25` | reading | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 30 | `aptis-listening-inference-25` | listening | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 31 | `aptis-writing-club-forum` | writing | 0 | `` | legacy_not_in_practice_override |
| curriculum_db | 32 | `aptis-speaking-compare-opinion` | speaking | 0 | `` | legacy_not_in_practice_override |
| curriculum_db | 164 | `aptis-mega-gv-01` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 165 | `aptis-mega-gv-02` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 166 | `aptis-mega-gv-03` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 167 | `aptis-mega-gv-04` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 168 | `aptis-mega-gv-05` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 169 | `aptis-mega-gv-06` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 170 | `aptis-mega-read-01` | reading | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 171 | `aptis-mega-read-02` | reading | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 172 | `aptis-mega-read-03` | reading | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 173 | `aptis-mega-read-04` | reading | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 174 | `aptis-mega-listen-01` | listening | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 175 | `aptis-mega-listen-02` | listening | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 176 | `aptis-mega-listen-03` | listening | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 177 | `aptis-mega-listen-04` | listening | 25 | `` | legacy_not_in_practice_override |
| curriculum_db | 178 | `aptis-mega-writing-01` | writing | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 179 | `aptis-mega-writing-02` | writing | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 180 | `aptis-mega-speaking-03` | speaking | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 181 | `aptis-mega-speaking-04` | speaking | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 231 | `aptis-official-gv-1` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 232 | `aptis-official-reading-1` | reading | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 233 | `aptis-official-writing-1` | writing | 5 | `` | legacy_not_in_practice_override |
| curriculum_db | 234 | `aptis-official-speaking-1` | speaking | 4 | `` | legacy_not_in_practice_override |
| curriculum_db | 235 | `aptis-official-gv-2` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 236 | `aptis-official-reading-2` | reading | 20 | `` | legacy_not_in_practice_override |
| curriculum_db | 237 | `aptis-official-writing-2` | writing | 5 | `` | legacy_not_in_practice_override |
| curriculum_db | 238 | `aptis-official-speaking-2` | speaking | 4 | `` | legacy_not_in_practice_override |
| curriculum_db | 377 | `aptis-hf-gv-core-02` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 378 | `aptis-hf-gv-adv-03` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 379 | `aptis-hf-gv-master-04` | grammar_vocab | 50 | `` | legacy_not_in_practice_override |
| curriculum_db | 380 | `aptis-hf-read-pack-05` | reading | 45 | `` | legacy_not_in_practice_override |
| curriculum_db | 381 | `aptis-hf-read-pack-06` | reading | 45 | `` | legacy_not_in_practice_override |
| curriculum_db | 382 | `aptis-hf-read-starter-07` | reading | 35 | `` | legacy_not_in_practice_override |
| curriculum_db | 383 | `aptis-hf-list-pack-08` | listening | 45 | `` | legacy_not_in_practice_override |
| curriculum_db | 384 | `aptis-hf-list-pack-09` | listening | 40 | `` | legacy_not_in_practice_override |
| curriculum_db | 533 | `zopalish-aptis-writing-repair-club` | writing | 11 | `aptis_writing_fields` | OK |
| curriculum_db | 534 | `zopalish-aptis-core-01` | grammar_vocab | 50 | `aptis_core_groups` | OK |
| curriculum_db | 535 | `zopalish-aptis-reading-tool-library` | reading | 21 | `aptis_reading_parts` | q7_duplicate_prompt_options |
| curriculum_db | 536 | `aptis-v05-listening-information-1` | listening | 1 | `aptis_audio_drill` | OK |
| curriculum_db | 537 | `zopalish-aptis-listening-community` | listening | 25 | `aptis_listening_component` | OK |
| aptis_practice_sqlite | 533 | `zopalish-aptis-writing-repair-club` | writing | 11 | `aptis_writing_fields` | OK |
| aptis_practice_sqlite | 534 | `zopalish-aptis-core-01` | grammar_vocab | 50 | `aptis_core_groups` | OK |
| aptis_practice_sqlite | 535 | `zopalish-aptis-reading-tool-library` | reading | 21 | `aptis_reading_parts` | q7_duplicate_prompt_options |
| aptis_practice_sqlite | 536 | `aptis-v05-listening-information-1` | listening | 1 | `aptis_audio_drill` | OK |
| aptis_practice_sqlite | 537 | `zopalish-aptis-listening-community` | listening | 25 | `aptis_listening_component` | OK |
| aptis_practice_sqlite | 538 | `zopalish-aptis-speaking-shared-spaces` | speaking | 10 | `aptis_recorded_speaking` | OK |
