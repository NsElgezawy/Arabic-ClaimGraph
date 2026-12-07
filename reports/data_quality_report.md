# Data Quality Report

Hard-invalid records are quarantined; uncertain records are kept and flagged. No source file was modified.

## Severity summary
| Severity | Issue records |
|---|---|
| low | 4 |
| info | 4 |
| medium | 2 |
| high | 2 |

Total issue records: 12. Quarantine candidates: 0.

## V1 issues
| Issue | Severity | Count | Detail | Examples |
|---|---|---|---|---|
| threads_without_comments_V1_threads | medium | 2 | Threads with no surviving comments. | 1wyx8bf; 1xiiq7r |
| script_label_mismatch_V1_comments | low | 19 | Recomputed script label differs from stored label (threshold rounding). |  |
| duplicate_body_in_thread_V1_comments | info | 230 | Repeated comment text within the same thread (distinct comment IDs; often short replies). |  |
| negative_score_retained_V1_comments | info | 2380 | Negative-score comments retained by design. |  |

## V2 issues
| Issue | Severity | Count | Detail | Examples |
|---|---|---|---|---|
| comment_year_vs_created_year_V2_comments | medium | 1398 | Comment 'year' differs from its created_utc year (comments crossing a year boundary). |  |
| ar_ratio_mismatch_V2_comments | low | 13 | Stored ar_ratio differs from recomputed value by > 0.01. |  |
| script_label_mismatch_V2_comments | low | 20 | Recomputed script label differs from stored label (threshold rounding). |  |
| duplicate_body_in_thread_V2_comments | info | 280 | Repeated comment text within the same thread (distinct comment IDs; often short replies). |  |
| negative_score_retained_V2_comments | info | 1927 | Negative-score comments retained by design. |  |

## Cross-version consistency
| Issue | Severity | Count | Detail | Examples |
|---|---|---|---|---|
| cross_version_shared_comments | high | 16199 | Comment IDs present in both V1 and V2. |  |
| cross_version_shared_threads | high | 401 | Thread IDs present in both V1 and V2. Merging versions would leak the same thread across splits; versions are kept sepa… |  |
| cross_version_body_conflicts | low | 7 | Same comment ID has different body text across versions (whitespace around redacted mentions). | 19sddf7nnnsp1; 19thdgfsqbbmt; 19thtr4jj5uox; fw939ls; hrha36f |

| Metric | Value |
|---|---|
| Shared threads | 401 |
| Shared comment IDs | 16199 |
| Title conflicts | 0 |
| Body conflicts | 7 |
| Parent conflicts | 0 |
| Depth conflicts | 0 |

Body-conflict comment IDs: `19sddf7nnnsp1`, `19thdgfsqbbmt`, `19thtr4jj5uox`, `fw939ls`, `hrha36f`, `keu4jkj`, `nuxrtfo`

## CSV vs JSONL consistency
Thread and comment fields were compared record-by-record between the flat CSV and the nested canonical JSONL, treating JSON `null` and CSV empty strings as equivalent. Mismatches are listed above; the only null/empty differences are `flair` (42 in V1, 64 in V2), which are the same nulls encoded differently and therefore not a real inconsistency.

## Quarantine
| Version | Quarantine rows | Reasons |
|---|---|---|
| V1 | 0 | {} |
| V2 | 0 | {} |

Files: `data/quarantine/V1_invalid_records.csv`, `data/quarantine/V2_invalid_records.csv`, plus `data/quarantine/README.md`. See the quarantine README for the exact rules.

## Notable findings
- No missing required fields, duplicate IDs, malformed CSV rows, malformed JSONL lines, unknown thread references, circular trees or Arabic encoding corruption were found.
- V2 comment `year` equals the thread year, not the comment creation year; 1,398 comments were posted after New Year's Eve and therefore have a different `created_utc` year. A derived `comment_year` column was added in `data/processed/` without altering the original.
- Negative-score comments (2,380 in V1, 1,927 in V2) are retained by design, as requested.
- Repeated comment text within a thread (230 in V1, 280 in V2) involves distinct comment IDs and is retained.
- Seven shared comment IDs have body text that differs across versions only by whitespace around the `[user]` redaction.
