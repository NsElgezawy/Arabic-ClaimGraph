# Arabic ClaimGraph

Automated claim extraction and claim-graph construction for Arabic online discussions, built on the ExaASC-derived Twitter dataset.

This repository currently contains the **preprocessing stage**. No modeling, annotation, or graph construction has been run yet. The core constraint is **no manual annotation**.

## Status

| Stage | Status |
|---|---|
| Dataset preparation | Complete |
| Claim extraction | Planned |
| Relation / stance detection | Planned |
| Semantic grouping | Planned |
| Claim graph construction | Planned |
| Grounded generation | Planned |

## Dataset

- Raw input: `x_dataset.csv` (immutable input), 6,826 reply records, 15 columns.
- 340 unique main posts and 212 unique targets.
- Existing labels: `support` (2,628), `deny` (1,898), `comment` (2,300) before deduplication.
- `majority` is the mode of the per-annotator votes; no ties were found.
- `target` was removed from all working and modeling artifacts. Target words may still appear inside original post text.

Raw SHA-256:

```
9dd77fcb8e4790b7df34aae37786dbe8d11a3603c4658a80647b1723ee1d71e6
```

## Repository layout

```
x_dataset.csv                  # immutable raw data
notebooks/
  Arabic_ClaimGraph_Preprocessing.ipynb   # consolidated, executed pipeline
  twitter_pipeline.ipynb                  # original notebook (preserved)
  twitter_pipeline_version2.ipynb         # original notebook (preserved)
  twitter_pipeline_version3.ipynb         # original notebook (preserved)
  df_comments.ipynb                       # original notebook (preserved)
data/
  processed/                   # posts, retained replies, annotations, removed duplicates, statistics
  modeling/                    # features, labels, grouped splits, text corpus, split summary
reports/
  PREPROCESSING_REPORT.md      # detailed preprocessing report
  figures/                     # generated charts
docs/
  Arabic_ClaimGraph_PRD_v0.3.docx   # updated PRD
  Arabic_ClaimGraph_PRD_v0.2.docx   # previous PRD (preserved)
```

## Requirements

- Python 3.11+
- pandas, numpy, scikit-learn, matplotlib, seaborn, nbformat, jupyter
- A registered Jupyter kernel named `python3`

The notebook records the versions used for the current artifacts.

## Run preprocessing

From the project root:

```powershell
jupyter nbconvert --to notebook --execute --inplace `
  --ExecutePreprocessor.timeout=900 `
  --ExecutePreprocessor.kernel_name=python3 `
  "notebooks\Arabic_ClaimGraph_Preprocessing.ipynb"
```

Or open the notebook and run all cells:

```powershell
jupyter notebook "notebooks\Arabic_ClaimGraph_Preprocessing.ipynb"
```

## Outputs

Processed data (`data/processed/`):

- `posts.csv` — 340 unique main posts.
- `replies_processed.csv` — 6,811 retained replies.
- `replies_annotations.csv` — per-reply annotator votes and agreement for all 6,826 raw replies (including exact duplicates later removed).
- `duplicates_removed.csv` — 15 removed exact duplicates.
- `statistics.json` — audit, distributions, and validation results.

Modeling data (`data/modeling/`):

- `stance_features.csv` — 6,803 feature rows.
- `stance_labels.csv` — 6,803 labels (`support=0`, `deny=1`, `comment=2`).
- `stance_splits.csv` — grouped train/validation/test assignment.
- `text_corpus.csv` — unlabeled reply corpus.
- `split_summary.json` — split composition and leakage audit.

None of the processed or modeling files contain `target` or `stance_target_*` columns.

## Splits

- 70/15/15 grouped by main post.
- Posts sharing exact cleaned reply text are merged into one split group.
- Selected seed: 57, chosen deterministically from 0–199 to reduce row-share and class imbalance.

| Split | Rows | Posts | Support | Deny | Comment |
|---|---:|---:|---:|---:|---:|
| train | 4,749 | 240 | 1,858 | 1,298 | 1,593 |
| validation | 1,083 | 50 | 377 | 348 | 358 |
| test | 971 | 50 | 382 | 250 | 339 |

Exact cleaned replies never cross splits. Residual normalized near-duplicate leakage is quantified in `split_summary.json` (58 groups / 187 rows).

## Validation

The notebook reloads every artifact from disk and runs 66 checks. The current run passed **66/66**. Validation covers raw-file immutability, target-column absence, ID/key integrity, label consistency, partition arithmetic, text round-trips, and split leakage.

See `reports/PREPROCESSING_REPORT.md` for the full report and `reports/figures/` for plots.

## Constraints and limitations

- **No manual annotation** is permitted.
- `majority` labels are target-dependent stance labels, not generic sentiment or claim-relation ground truth.
- Removing `target` limits the context available for interpreting existing labels.
- Residual normalized near-duplicate leakage across splits must be considered when evaluating models.
- Eight replies with empty normalized text were excluded (all `comment`).
- Raw data must remain unchanged; verify it with SHA-256 before and after runs.
