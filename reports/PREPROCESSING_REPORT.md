# Arabic ClaimGraph — Preprocessing Report

Generated from the executed notebook `notebooks/Arabic_ClaimGraph_Preprocessing.ipynb`.
Statistics source: `data/processed/statistics.json` and `data/modeling/split_summary.json`.
Execution timestamp (UTC): 2026-12-15T03:07:18+00:00.

## 1. Summary

Preprocessing is complete and reproducible. The raw file is unchanged, `target` has been removed from every processed and modeling artifact, exact duplicates have been removed, near-duplicates are retained and flagged, and leakage-safe grouped splits have been created.

- Raw records: **6,826** across **340** unique main posts and **212** targets.
- Retained processed replies: **6,811** after removing **15** exact duplicate rows.
- Model-ready replies: **6,803**; **8** rows excluded because the normalized reply is empty (all were `comment`).
- Model-ready labels: **support 2,617**, **deny 1,896**, **comment 2,290**.
- Validation: **66/66** automated checks passed.
- No model has been trained and no manual annotation was created.

## 2. Input and immutability

| Item | Value |
|---|---|
| Raw file | `x_dataset.csv` |
| Raw rows | 6,826 |
| Raw columns | 15 |
| SHA-256 | `9dd77fcb8e4790b7df34aae37786dbe8d11a3603c4658a80647b1723ee1d71e6` |
| Raw file modified | No; hash and shape verified before and after the run |

The raw file is treated as read-only input. All outputs are written under `data/`, `reports/`, and `notebooks/`.

## 3. Environment

| Component | Version |
|---|---|
| Python | 3.11.9 |
| pandas | 3.0.2 |
| numpy | 2.4.4 |
| scikit-learn | 1.8.0 |
| matplotlib | 3.10.8 |
| seaborn | 0.13.2 |
| Jupyter kernel | `python3` |

## 4. Raw data audit

| Check | Result |
|---|---|
| Unique `id` values | 6,826 |
| Unique main posts | 340 |
| Unique targets | 212 |
| Unique main/target pairs | 340 |
| Main posts with exactly one target | 340 / 340 |
| Rows with target span in post text | 6,730 |
| Rows without target span | 96 |
| Posts with target span | 338 |
| Posts without target span | 2 |
| Annotator vote count | 2 votes: 3,757 rows; 3 votes: 3,069 rows |
| Annotator vote ties | 0 |
| Majority equals vote mode | 6,826 / 6,826 |
| Rows with a nonstandard annotator vote | 78 |
| Nonstandard votes | `not claim` 42, `query` 26, `repeated` 10 |

Each main post maps to exactly one target. Removing `target` therefore creates no new duplicate keys.

## 5. Cleaning and normalization

Original post and reply text are preserved in `post_text` and `reply_text`. Cleaned and normalized variants are stored separately.

- Cleaning removes HTML/span tags, URLs, mentions, and emoji/symbol noise while preserving Arabic letters, diacritics, and digits.
- Normalization is more aggressive and is used only for duplicate detection and features, not for loss of the original text.
- Empty after light cleaning: 0 posts, 0 replies.
- Empty after normalization: 0 posts, 8 replies.
- Remaining span tags after cleaning: 0.
- Remaining URLs, mentions, or emojis after normalization: 0.

## 6. Label integrity

| Label | Raw count | Processed count | Model-ready count |
|---|---:|---:|---:|
| support | 2,628 | 2,617 | 2,617 |
| deny | 1,898 | 1,896 | 1,896 |
| comment | 2,300 | 2,298 | 2,290 |
| **Total** | **6,826** | **6,811** | **6,803** |

- Mapping: `support = 0`, `deny = 1`, `comment = 2`.
- `majority` equals the mode of the available per-annotator votes for every row.
- No ties were found.
- Nonstandard minority votes (`not claim`, `repeated`, `query`) never determine `majority`.
- `label` and `majority` are consistent.

## 7. Target removal and duplicate policy

`target` was dropped from the working data before duplicate handling and is absent from every processed and modeling artifact. The target entity itself is not stored in the modeling tables, although its surface form may remain inside the original post text.

### Exact duplicates

- Duplicate key: `(post_id, cleaned reply text, majority)`.
- Exact duplicate groups: **13**.
- Rows in those groups: **28**.
- Rows removed: **15**.
- Conflicting-label exact duplicate groups: **0**.

### Near-duplicates

Aggressive normalization can collapse distinct raw replies. These rows are retained and flagged rather than removed.

| Scope | Groups | Rows | Conflicting-label groups |
|---|---:|---:|---:|
| Within post, normalized | 70 | 168 | 2 (5 rows) |
| Cross-post, exact cleaned reply | 8 | 16 | 1 |
| Cross-post, normalized | 124 | 356 | 14 |

Columns `near_dup_group_id`, `near_dup_group_size`, `is_near_duplicate`, and `near_dup_conflict` make these cases auditable.

## 8. Processed datasets

| File | Rows | Contents |
|---|---:|---|
| `data/processed/posts.csv` | 340 | One row per unique main post; original, cleaned, and normalized post text. |
| `data/processed/replies_processed.csv` | 6,811 | One row per retained reply; keys, text, labels, annotation provenance, duplicate flags, readiness flags. |
| `data/processed/replies_annotations.csv` | 6,826 | Per-reply annotator votes and agreement for all raw replies, including exact duplicates later removed. |
| `data/processed/duplicates_removed.csv` | 15 | Removed exact duplicates with the retained duplicate ID and reason. |
| `data/processed/statistics.json` | — | Machine-readable audit and validation results. |

None of these files contain `target` or `stance_target_*` columns.

## 9. Modeling datasets and splits

| File | Rows | Contents |
|---|---:|---|
| `data/modeling/stance_features.csv` | 6,803 | Join keys and text features only. |
| `data/modeling/stance_labels.csv` | 6,803 | `id`, numeric `label_id`, and `label_name`. |
| `data/modeling/stance_splits.csv` | 6,803 | `id`, `post_id`, `split_group_id`, `split`. |
| `data/modeling/text_corpus.csv` | 6,803 | Unlabeled reply corpus for extraction, matching, and clustering. |
| `data/modeling/split_summary.json` | — | Split composition and leakage audit. |

Feature and corpus files forbid `majority`, label columns, and `target`.

### Split design

Splits are 70/15/15 and grouped by main post. Posts sharing the same **exact cleaned reply text** are merged into one connected split group, so exact duplicate replies cannot cross splits. The split seed is selected deterministically from seeds 0–199 by minimizing row-share and class-distribution imbalance (`3 * row_fraction_error + class_distribution_error`). Selected seed: **57**.

| Split | Rows | Posts | Groups | Support | Deny | Comment |
|---|---:|---:|---:|---:|---:|---:|
| train | 4,749 | 240 | 233 | 1,858 (39.12%) | 1,298 (27.33%) | 1,593 (33.54%) |
| validation | 1,083 | 50 | 50 | 377 (34.81%) | 348 (32.13%) | 358 (33.06%) |
| test | 971 | 50 | 50 | 382 (39.34%) | 250 (25.75%) | 339 (34.91%) |

### Leakage checks

| Check | Result |
|---|---|
| Post in multiple splits | 0 |
| Split group in multiple splits | 0 |
| Exact cleaned reply in multiple splits | 0 |
| Normalized reply groups spanning splits | 58 groups / 187 rows |

The last row is known residual lexical near-duplicate leakage after aggressive normalization. It is retained, quantified, and must be considered when interpreting evaluation results.

## 10. Validation

The notebook reloads every exported artifact from disk and runs **66 checks** covering:

- raw SHA-256, row count, and column count;
- target and annotator-column absence in every output;
- unique IDs and key integrity;
- complete accounting of raw IDs into retained or removed partitions;
- label mapping and consistency with processed data;
- feature/label/split/corpus ID equality;
- text round-trip for original post and reply text;
- post-level reply-count arithmetic;
- split completeness, class presence, and group disjointness;
- exact cleaned reply non-leakage;
- JSON reloadability and consistency.

Result: **66/66 passed**.

## 11. Known limitations

- `majority` labels are **target-dependent stance labels**, not generic sentiment or claim-relation ground truth. Removing `target` limits the context available for interpreting them.
- Target surface forms may remain inside original post text even though the target column is removed.
- Residual normalized near-duplicate leakage remains across splits (58 groups / 187 rows).
- Eight replies with empty normalized text are excluded; all were `comment`.
- No model has been trained yet. Downstream metrics are therefore not available.
- No manual annotation was used or created.

## 12. Reproduction

From the project root:

```powershell
jupyter nbconvert --to notebook --execute --inplace `
  --ExecutePreprocessor.timeout=900 `
  --ExecutePreprocessor.kernel_name=python3 `
  "notebooks\Arabic_ClaimGraph_Preprocessing.ipynb"
```

The notebook writes all artifacts and ends with the validation summary. A successful run reports `all_passed: true` and `66/66` checks in `data/processed/statistics.json`.

## 13. Artifact inventory

```
data/processed/
  posts.csv
  replies_processed.csv
  replies_annotations.csv
  duplicates_removed.csv
  statistics.json
data/modeling/
  stance_features.csv
  stance_labels.csv
  stance_splits.csv
  text_corpus.csv
  split_summary.json
reports/
  PREPROCESSING_REPORT.md
  figures/
    label_distribution.png
    replies_per_post.png
    annotator_coverage.png
    split_label_distribution.png
notebooks/
  Arabic_ClaimGraph_Preprocessing.ipynb
```
