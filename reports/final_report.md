# Arabic ClaimGraph - Final Data Audit Report

## Executive summary

| Version | Threads | Comments | Top-level | Replies | Max depth |
|---|---|---|---|---|---|
| V1 | 763 | 33924 | 12986 | 20938 | 30 |
| V2 | 871 | 31414 | 12263 | 19151 | 30 |

Annotation sheet: 400 threads, 0 labeled. V1 and V2 overlap on 401 threads and 16199 comment IDs.

## Readiness assessment
| Scope | Verdict |
|---|---|
| Corpus / data integrity | READY WITH WARNINGS |
| Supervised ML training | NOT READY |
| Overall | NOT READY |

The corpus itself is internally consistent and safe to use for annotation sampling and unsupervised work. The project's supervised models are **not** ready because the annotation sheet contains zero labels and only one empty template exists, so neither training labels nor inter-annotator agreement can be produced yet.

## 1. Actual counts
- V1: 763 threads, 33924 comments (12986 top-level, 20938 replies), 11145 distinct commenters, max depth 30.
- V2: 871 threads, 31414 comments (12263 top-level, 19151 replies), 11683 distinct commenters, max depth 30.
- V1 has 2 threads without comments (1wyx8bf, 1xiiq7r); V2 has 0.
- All documented headline counts match the computed values.

## 2. Data quality issues and severity
| Severity | Count |
|---|---|
| low | 4 |
| info | 4 |
| medium | 2 |
| high | 2 |

- No critical data-quality defects: no missing required fields, no duplicate IDs, no malformed CSV/JSONL, no unknown thread references, no cycles, no encoding corruption.
- V2 comment `year` is the thread year, not the comment year (1,398 comments cross a year boundary); a derived `comment_year` was added.
- 19 (V1) and 20 (V2) stored script labels differ from a recomputed label at the 20%/80% threshold, and 13 V2 `ar_ratio` values differ by >0.01. These are threshold-rounding artefacts, not corruption.
- 42 (V1) / 64 (V2) missing `flair` values are legitimate nulls.

## 3. Duplicates and orphans
- Duplicate thread IDs: 0. Duplicate comment IDs: 0.
- Exact duplicate titles: 0 (V1) / 0 (V2).
- Orphan comments (missing upstream parent): 278 in V1 (125 threads), 412 in V2 (128 threads).
- Unreachable comments (orphan subtrees): 417 (V1), 598 (V2).
- Depth is unverifiable for those orphan subtrees (417 V1 / 598 V2); it is flagged, not guessed.
- Shared across versions: 401 threads, 16199 comment IDs.

## 4. Arabic and English distribution
- V1 comments (recomputed): {'arabic': 27411, 'english': 5500, 'mixed': 847, 'none': 166}; Arabizi-suspected: 1112; non-linguistic: 166.
- V2 comments (recomputed): {'arabic': 22692, 'english': 7563, 'mixed': 962, 'none': 197}; Arabizi-suspected: 1384; non-linguistic: 197.

Latin-only comments are retained intentionally as code-switching material. Arabizi is flagged heuristically and never translated or removed.

## 5. Annotation validation
- 400 unique threads, all present in V2; 4578 excerpt comment references, 0 missing, 0 depth mismatches.
- All unit, type, irony, stance, dialect and key-point columns are empty, so there are no labels to validate and no agreement to compute.
- `code_switching` uses 0/1 in the sheet and False/True in the corpus; normalised in the derived annotation copy.
- The sheet has no relation-label or claim-group columns; only unit type, stance, irony, thread dialect and key points are defined by the guide, so no such labels were invented.

## 6. Cross-file consistency
- CSV and JSONL agree record-for-record on IDs, text, parents, depths, scores and timestamps. The only apparent differences are null vs empty `flair` encodings.
- Seven shared comment IDs differ between V1 and V2 only by whitespace around `[user]`.
- V2 thread features (`max_depth`, `thread_ar_ratio`, `depth_hist`, `words`) are internally consistent with the comments; `depth_hist` aggregates depth >= 5 into `d5`.

## 7. Data leakage risks
- V1 and V2 are overlapping releases (401 shared threads, 16199 shared comment IDs). They are kept in separate split files and must not be merged without deduplication.
- Splits are thread-level, so no comment from the same thread can appear in two splits; overlap checks are all zero.
- The annotation partition is provisional because labels are empty.

## 8. Cleaning actions performed
- V1: kept 33924 comments and 763 threads; quarantined 0 comments and 0 threads (0 quarantine rows).
- V2: kept 31414 comments and 871 threads; quarantined 0 comments and 0 threads (0 quarantine rows).
- Added derived text fields (normalised text, recomputed script/language, Arabic ratio, Arabizi flag) alongside the untouched original text.
- Added tree flags (missing parent, unverifiable depth, unreachable) without changing any ID or relationship.
- Rebuilt nested clean JSONL preserving original IDs, parent links and raw bodies.
- Original files under `data/V1/` and `data/V2/` were never modified; verified copies are in `data/raw/`.

## 9. Remaining issues requiring human review
1. **Fill the annotation sheet.** All 400 threads need labels from two independent annotators before any supervised modelling or agreement analysis.
2. **Confirm V2 `year` semantics.** Decide whether `year` should mean thread year (current) or comment creation year; `comment_year` is available in `data/processed/`.
3. **Confirm the orphan policy.** Missing-parent comments are kept and flagged; confirm that preserving them with unverifiable depth is acceptable.
4. **Confirm version policy.** Decide whether V1 and V2 are analysed separately (recommended) or deduplicated before merging.
5. **Confirm code-switching encoding.** The sheet uses 0/1; the normalised copy uses booleans.
6. **Resolve the 7 cross-version whitespace body differences** if a single canonical text is required.
7. **Decide how to treat the 2 empty V1 threads** (`1xiiq7r`, `1wyx8bf`) and the script-threshold mismatches.

## Outputs
| Path | Contents |
|---|---|
| data/raw/ | Verified copies of original files (never modified) |
| data/processed/ | Parsed tables with derived fields, orphan records, statistics |
| data/clean/ | Clean per-version comments, threads and nested JSONL |
| data/annotations/ | Normalised annotation sheet |
| data/splits/ | Thread-level corpus and provisional annotation splits |
| data/quarantine/ | Hard-invalid records with explicit reasons |
| reports/ | This report plus inventory, quality, tree, annotation and ML reports |
| reports/figures/ | PNG statistics charts |

Reproduce with `python scripts/run_data_audit.py` (seed `42`).
